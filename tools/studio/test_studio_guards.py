#!/usr/bin/env python3
"""Automated self-test suite for Bus Simulator Viet Nam Studio guards (ADR-0003 & ADR-0008 Rev 5.2)."""

import hashlib
import importlib.util
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
GUARD_PY = os.path.join(REPO_ROOT, ".agents", "plugins", "bsvn-studio", "hooks", "pre_tool_guard.py")
BOOT_PY = os.path.join(REPO_ROOT, ".agents", "plugins", "bsvn-studio", "hooks", "session_start.py")
WRAPPER_PS1 = os.path.join(REPO_ROOT, "tools", "ci", "run_godot_guarded.ps1")
STATIC_AUDIT_PY = os.path.join(REPO_ROOT, "tools", "ci", "static_audit.py")


def run_hook(payload: dict, repo_root_override: str = None) -> dict:
    env = os.environ.copy()
    if repo_root_override:
        env["BSVN_REPO_ROOT"] = repo_root_override
    else:
        env.pop("BSVN_REPO_ROOT", None)
    proc = subprocess.run(
        [sys.executable, GUARD_PY],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        timeout=15,
        env=env,
    )
    assert proc.returncode == 0, f"Hook exited {proc.returncode}: {proc.stderr}"
    return json.loads(proc.stdout)


def _write_fake_png(path: str, width: int, height: int, tag: str) -> str:
    """Write a minimal valid PNG header with unique payload so width/height and SHA-256 are genuine."""
    def _chunk(ctype: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(ctype + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    raw = (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", ihdr)
        + _chunk(b"tEXt", f"bsvn_tag\x00{tag}".encode("ascii"))
        + _chunk(b"IEND", b"")
    )
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(raw)
    return hashlib.sha256(raw).hexdigest()


def _make_valid_blueprint_text(include_gps: bool = True, include_right: bool = True) -> str:
    gps_block = (
        "| Stop 1 | 10.90123 | 106.84123 | Left (NW) industrial yard | "
        + ("Right (SE) river wharf |\n" if include_right else "Side A only |\n")
        + "| Stop 2 | 10.90245 | 106.84255 | Left (NW) shophouse row | "
        + ("Right (SE) bridge approach |\n" if include_right else "Side A only |\n")
    )
    if not include_gps:
        gps_block = "| Stop 1 | s=0m | Left (NW) yard | Right (SE) wharf |\n"
    header = (
        "# Stage 1 Master Street-View Blueprint: seg_02_km01\n\n"
        "| Stop | Lat | Lon | Left Flank (Trai) | "
        + ("Right Flank (Phai) |\n" if include_right else "Notes |\n")
        + "| :---: | :---: | :---: | :--- | :--- |\n"
        + gps_block
    )
    padding = "\n".join(
        f"- Stop {i}: Detailed field observation on Left (NW) "
        + ("and Right (SE) roadside geometry, QCVN traffic signs, 3-Belt depth 150 m." if include_right else "roadside geometry.")
        for i in range(1, 35)
    )
    return header + "\n" + padding + "\n"


def _load_static_audit():
    spec = importlib.util.spec_from_file_location("bsvn_static_audit", STATIC_AUDIT_PY)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _build_stage_a_sandbox(
    root: str,
    seg_id: str = "seg_02",
    km_id: str = "km01",
    bp_mode: str = "valid",
    img_count: int = 26,
    img_w: int = 1024,
    img_h: int = 640,
    include_dem: bool = True,
    include_z17: bool = True,
) -> list:
    """Populate a temporary sandbox repo with configurable Stage A survey artifacts.
    Returns list of (filename, sha256, flank) for created Street View PNGs."""
    bp_dir = os.path.join(root, "docs", "studio", "blueprints")
    os.makedirs(bp_dir, exist_ok=True)
    bp_path = os.path.join(bp_dir, f"{seg_id}_{km_id}_streetview_blueprint.md")
    if bp_mode == "valid":
        open(bp_path, "w", encoding="utf-8").write(_make_valid_blueprint_text(True, True))
    elif bp_mode == "no_gps":
        open(bp_path, "w", encoding="utf-8").write(_make_valid_blueprint_text(False, True))
    elif bp_mode == "no_right":
        open(bp_path, "w", encoding="utf-8").write(_make_valid_blueprint_text(True, False))

    sv_dir = os.path.join(root, "_staging", "geo", f"streetview_{seg_id}_{km_id}")
    os.makedirs(sv_dir, exist_ok=True)
    flanks = ["fwd", "right", "opp", "left"]
    samples = []
    for idx in range(img_count):
        fn = f"step_{idx+1:03d}_stop{(idx // 4) + 1}_{flanks[idx % 4]}.png"
        digest = _write_fake_png(os.path.join(sv_dir, fn), img_w, img_h, f"{seg_id}_{km_id}_{idx}")
        samples.append((fn, digest, flanks[idx % 4]))

    if include_dem:
        dem_p = os.path.join(root, "_staging", "geo", f"{seg_id}_ct01_real_geo.json")
        open(dem_p, "w", encoding="utf-8").write(json.dumps({"pad": "x" * 1200, "dem_grid": {"elev_min_m": 2.0, "elev_max_m": 35.0}}))

    if include_z17:
        sat_p = os.path.join(root, "_staging", "geo", "satellite", f"{seg_id}_esri_z17_z1.jpg")
        os.makedirs(os.path.dirname(sat_p), exist_ok=True)
        with open(sat_p, "wb") as f:
            f.write(b"\xff\xd8\xff\xe0" + b"\x00" * 5000 + b"\xff\xd9")

    return samples


def _write_sector_fixture(root: str, survey_evidence: dict = None) -> None:
    sdir = os.path.join(root, "data", "routes", "rt01_saigon_dalat", "sectors")
    os.makedirs(sdir, exist_ok=True)
    payload = {
        "sector_id": "seg_02_ct01_daugay",
        "route_id": "rt01_saigon_dalat",
        "format_version": 2,
        "stage": "stage_1_km01",
        "city_blocks": [],
        "treeline_curtains": [],
        "props": [],
    }
    if survey_evidence is not None:
        payload["survey_evidence"] = survey_evidence
    open(os.path.join(sdir, "seg_02_ct01_daugay.json"), "w", encoding="utf-8").write(json.dumps(payload))


def main() -> int:
    passed = 0
    failed = 0

    def check(label: str, cond: bool, detail: str = "") -> None:
        nonlocal passed, failed
        if cond:
            passed += 1
            print(f"  [PASS] {label}")
        else:
            failed += 1
            print(f"  [FAIL] {label} :: {detail}")

    print("=== BUS SIMULATOR VIET NAM STUDIO GUARD SELF-TEST ===")

    # 1. SessionStart boot hook returns valid protojson
    boot = subprocess.run(
        [sys.executable, BOOT_PY],
        input=json.dumps({"workspacePaths": [REPO_ROOT]}),
        capture_output=True,
        text=True,
        timeout=15,
    )
    boot_json = json.loads(boot.stdout) if boot.returncode == 0 and boot.stdout.strip() else {}
    msg = boot_json.get("injectSteps", [{}])[0].get("systemMessage", {}).get("systemMessage", "")
    check("SessionStart hook active for Bus Simulator Viet Nam", "Bus Simulator Viet Nam Studio active" in msg, msg)
    check("SessionStart hook reports DLC_TIER traffic light", "DLC_TIER=" in msg, msg)
    check("SessionStart hook surfaces Tier-1 PROJECT_STATE.md", "PROJECT_STATE.md" in msg, msg)
    check("SessionStart hook surfaces Stage A survey_evidence gate", "survey_evidence" in msg, msg)

    # 2. Core PreToolUse guard tests
    cases = [
        (
            "Deny Blender read_factory_settings",
            {"toolCall": {"name": "execute_blender_code", "args": {"code": "bpy.ops.wm.read_factory_settings()"}}},
            "deny",
        ),
        (
            "Deny bare Godot execution",
            {"toolCall": {"name": "run_command", "args": {"CommandLine": "Godot_v4.7.2-stable_win64_console.exe --headless"}}},
            "deny",
        ),
        (
            "Deny run_godot_guarded.ps1 missing -GodotArgs",
            {"toolCall": {"name": "run_command", "args": {"CommandLine": "& tools/ci/run_godot_guarded.ps1 -TimeoutSec 60", "NotificationTimeoutSeconds": 120}}},
            "deny",
        ),
        (
            "Deny run_godot_guarded.ps1 missing -TimeoutSec",
            {"toolCall": {"name": "run_command", "args": {"CommandLine": "& tools/ci/run_godot_guarded.ps1 -GodotArgs @('--version')", "NotificationTimeoutSeconds": 120}}},
            "deny",
        ),
        (
            "Deny run_godot_guarded.ps1 missing NotificationTimeoutSeconds",
            {"toolCall": {"name": "run_command", "args": {"CommandLine": "& tools/ci/run_godot_guarded.ps1 -TimeoutSec 60 -GodotArgs @('--version')"}}},
            "deny",
        ),
        (
            "Allow well-formed run_godot_guarded.ps1",
            {"toolCall": {"name": "run_command", "args": {"CommandLine": "& tools/ci/run_godot_guarded.ps1 -ProjectPath 'C:\\BusSimulatorVietNam' -TimeoutSec 60 -GodotArgs @('--version')", "NotificationTimeoutSeconds": 120}}},
            "allow",
        ),
        (
            "Deny interactive Read-Host",
            {"toolCall": {"name": "run_command", "args": {"CommandLine": "$x = Read-Host 'Name'"}}},
            "deny",
        ),
        (
            "Deny interactive standalone pause",
            {"toolCall": {"name": "run_command", "args": {"CommandLine": "pause"}}},
            "deny",
        ),
        (
            "Ask confirmation on destructive git reset --hard",
            {"toolCall": {"name": "run_command", "args": {"CommandLine": "git reset --hard HEAD~1"}}},
            "ask",
        ),
        (
            "Deny 0-Emoji write inside repo",
            {"toolCall": {"name": "write_file", "args": {"Path": os.path.join(REPO_ROOT, "core", "Test.gd"), "Content": "# \U0001F68C bus"}}},
            "deny",
        ),
        (
            "Deny script inside Asset-Only assets/packs/",
            {"toolCall": {"name": "write_file", "args": {"Path": os.path.join(REPO_ROOT, "assets", "packs", "pack_rt01", "hack.gd"), "Content": "extends Node"}}},
            "deny",
        ),
        (
            "Deny commercial signing secret (.keystore) inside repo",
            {"toolCall": {"name": "write_file", "args": {"Path": os.path.join(REPO_ROOT, "release.keystore"), "Content": "secret"}}},
            "deny",
        ),
        (
            "Allow clean GDScript write inside repo",
            {"toolCall": {"name": "write_file", "args": {"Path": os.path.join(REPO_ROOT, "gameplay", "BusController.gd"), "Content": "extends VehicleBody3D\n"}}},
            "allow",
        ),
        (
            "Stage A Live Repo: DENY unsurveyed Stage 99 (build_seg01_km99.py)",
            {"toolCall": {"name": "write_file", "args": {"Path": os.path.join(REPO_ROOT, "tools", "map_pipeline", "build_seg01_km99.py"), "Content": "# km99\n"}}},
            "deny",
        ),
    ]
    if os.path.isdir(os.path.join(REPO_ROOT, "_staging", "geo")):
        cases.append((
            "Stage A Live Repo: ALLOW surveyed Stage 3 (build_seg01_km03.py)",
            {"toolCall": {"name": "edit_file", "args": {"Path": os.path.join(REPO_ROOT, "tools", "map_pipeline", "build_seg01_km03.py"), "Target": "a", "Replacement": "b"}}},
            "allow",
        ))
    for label, payload, expected in cases:
        res = run_hook(payload)
        check(label, res.get("decision") == expected, f"got={res}")

    # 3. Stage A PreToolUse Real-Time Blocker Sandbox Tests (ADR-0008 Rev 5.2)
    with tempfile.TemporaryDirectory() as tmp:
        # 3a. Missing Blueprint -> DENY
        sb = os.path.join(tmp, "no_bp")
        _build_stage_a_sandbox(sb, bp_mode="missing")
        r = run_hook({"toolCall": {"name": "write_file", "args": {"Path": os.path.join(sb, "tools", "map_pipeline", "build_seg02_km01.py"), "Content": "# x"}}}, sb)
        check("Stage A Hook: DENY when Blueprint missing", r.get("decision") == "deny", str(r))

        # 3b. Blueprint missing real GPS -> DENY
        sb = os.path.join(tmp, "no_gps")
        _build_stage_a_sandbox(sb, bp_mode="no_gps")
        r = run_hook({"toolCall": {"name": "write_file", "args": {"Path": os.path.join(sb, "tools", "map_pipeline", "build_seg02_km01.py"), "Content": "# x"}}}, sb)
        check("Stage A Hook: DENY when Blueprint lacks GPS coords", r.get("decision") == "deny", str(r))

        # 3c. Blueprint missing Right flank -> DENY
        sb = os.path.join(tmp, "no_right")
        _build_stage_a_sandbox(sb, bp_mode="no_right")
        r = run_hook({"toolCall": {"name": "write_file", "args": {"Path": os.path.join(sb, "tools", "map_pipeline", "build_seg02_km01.py"), "Content": "# x"}}}, sb)
        check("Stage A Hook: DENY when Blueprint lacks dual-flank Right coverage", r.get("decision") == "deny", str(r))

        # 3d. Street View < 25 images -> DENY
        sb = os.path.join(tmp, "few_imgs")
        _build_stage_a_sandbox(sb, img_count=12)
        r = run_hook({"toolCall": {"name": "write_file", "args": {"Path": os.path.join(sb, "tools", "blender", "world_vn", "compile_seg02_km01_pbr_textures.py"), "Content": "# x"}}}, sb)
        check("Stage A Hook: DENY when Street View < 25 images", r.get("decision") == "deny", str(r))

        # 3e. Street View images too small (640x480 < 800x500) -> DENY
        sb = os.path.join(tmp, "small_imgs")
        _build_stage_a_sandbox(sb, img_count=26, img_w=640, img_h=480)
        r = run_hook({"toolCall": {"name": "write_file", "args": {"Path": os.path.join(sb, "tools", "blender", "world_vn", "build_seg02_km01_photoreal_kit.py"), "Content": "# x"}}}, sb)
        check("Stage A Hook: DENY when Street View images < 800x500", r.get("decision") == "deny", str(r))

        # 3f. Missing z17 satellite -> DENY
        sb = os.path.join(tmp, "no_z17")
        _build_stage_a_sandbox(sb, include_z17=False)
        r = run_hook({"toolCall": {"name": "write_file", "args": {"Path": os.path.join(sb, "tools", "map_pipeline", "build_seg02_km01.py"), "Content": "# x"}}}, sb)
        check("Stage A Hook: DENY when z17 satellite missing", r.get("decision") == "deny", str(r))

        # 3g. Complete valid Stage A -> ALLOW across PBR, Blender 3D & Corridor scripts
        sb = os.path.join(tmp, "valid_all")
        _build_stage_a_sandbox(sb, img_count=26, img_w=1024, img_h=640)
        all_ok = True
        for rel_p in (
            os.path.join("tools", "blender", "world_vn", "compile_seg02_km01_pbr_textures.py"),
            os.path.join("tools", "blender", "world_vn", "build_seg02_km01_photoreal_kit.py"),
            os.path.join("tools", "map_pipeline", "build_seg02_km01.py"),
        ):
            rr = run_hook({"toolCall": {"name": "write_file", "args": {"Path": os.path.join(sb, rel_p), "Content": "# valid\n"}}}, sb)
            if rr.get("decision") != "allow":
                all_ok = False
        check("Stage A Hook: ALLOW compile/build/pipeline scripts when full Stage A exists", all_ok)

    # 4. static_audit.py survey_evidence + SHA-256 Anti-Spoofing & Archival Tests (ADR-0008 Rev 5.2)
    sa = _load_static_audit()
    with tempfile.TemporaryDirectory() as tmp:
        sb = os.path.join(tmp, "audit_sb")
        samples = _build_stage_a_sandbox(sb, img_count=26, img_w=1024, img_h=640)
        good_samples = [{"file": fn, "sha256": dg, "flank": fl} for fn, dg, fl in samples[:8]]

        def _make_ev(**overrides):
            base = {
                "blueprint_path": "docs/studio/blueprints/seg_02_km01_streetview_blueprint.md",
                "streetview_dir": "_staging/geo/streetview_seg_02_km01",
                "streetview_stops": 10,
                "streetview_captures": 26,
                "dual_flank_verified": True,
                "flank_left_captures": 8,
                "flank_right_captures": 8,
                "opposite_dir_captures": 6,
                "streetview_sha256_samples": list(good_samples),
                "satellite_refs": ["seg_02_esri_z17_z1.jpg"],
                "dem_source": {"provider": "AWS Terrarium 30m DEM", "elev_min_m": 2.0, "elev_max_m": 35.0},
                "staging_archived": False,
            }
            base.update(overrides)
            return {"km01": base}

        # 4a. Missing survey_evidence -> FAIL
        _write_sector_fixture(sb, None)
        errs = []
        sa._check_real_map_standard(errs, repo_root=sb)
        check("Static Audit: FAIL when survey_evidence missing", any("[MAP_SURVEY]" in e for e in errs), str(errs))

        # 4b. Missing dual-flank / opposite-dir thresholds -> FAIL
        _write_sector_fixture(sb, _make_ev(flank_left_captures=4, opposite_dir_captures=2, dual_flank_verified=False))
        errs = []
        sa._check_real_map_standard(errs, repo_root=sb)
        check(
            "Static Audit: FAIL when dual-flank or opposite-dir < threshold",
            len(errs) >= 3 and all("[MAP_SURVEY]" in e for e in errs),
            str(errs),
        )

        # 4c. Tampered SHA-256 on local disk (staging_archived=False) -> FAIL
        bad_samples = list(good_samples)
        tampered_hex = ("0" if bad_samples[0]["sha256"][0] != "0" else "1") + bad_samples[0]["sha256"][1:]
        bad_samples[0] = {"file": bad_samples[0]["file"], "sha256": tampered_hex, "flank": bad_samples[0]["flank"]}
        _write_sector_fixture(sb, _make_ev(streetview_sha256_samples=bad_samples, staging_archived=False))
        errs = []
        sa._check_real_map_standard(errs, repo_root=sb)
        check("Static Audit: FAIL on tampered SHA-256 mismatch against local disk", any("SHA-256 MISMATCH" in e for e in errs), str(errs))

        # 4d. Full valid local evidence (staging_archived=False) -> PASS
        _write_sector_fixture(sb, _make_ev(staging_archived=False))
        errs = []
        sa._check_real_map_standard(errs, repo_root=sb)
        check("Static Audit: PASS when local _staging/ matches 100% SHA-256 & >=25 imgs", len(errs) == 0, str(errs))

        # 4e. Post-segment cleanup (streetview dir removed + staging_archived=True) -> PASS
        shutil.rmtree(os.path.join(sb, "_staging", "geo", "streetview_seg_02_km01"))
        _write_sector_fixture(sb, _make_ev(staging_archived=True))
        errs = []
        sa._check_real_map_standard(errs, repo_root=sb)
        check("Static Audit: PASS cleanly when staging_archived=True after streetview cleanup", len(errs) == 0, str(errs))

        # 4f. GitHub Actions simulation (no _staging/ dir at all, staging_archived=False) -> PASS
        shutil.rmtree(os.path.join(sb, "_staging"))
        _write_sector_fixture(sb, _make_ev(staging_archived=False))
        errs = []
        sa._check_real_map_standard(errs, repo_root=sb)
        check("Static Audit: PASS cleanly on GitHub Actions CI (no _staging/ directory)", len(errs) == 0, str(errs))

    # 5. static_audit.py v0.2.4 Seamless Map Geometry Gate Unit Tests ([MAP_SEAM])
    def _make_seamless_sector(branch_start_x: float = 8.0, apron_edge_y: float = 10.0, lots=None) -> dict:
        return {
            "sector_id": "seg_test_seamless",
            "seam_audit_version": 2,
            "road_graph": {
                "edges": [
                    {
                        "id": "e_main",
                        "width_m": 12.0,
                        "bridge": False,
                        "control_points": [[0.0, 10.0, 0.0, 0.0], [0.0, 10.0, -30.0, 0.0], [0.0, 10.0, -60.0, 0.0]],
                    },
                    {
                        "id": "e_branch",
                        "width_m": 8.0,
                        "bridge": False,
                        "control_points": [[branch_start_x, 10.0, -30.0, 0.0], [23.0, 10.0, -30.0, 0.0], [38.0, 10.0, -30.0, 0.0]],
                    },
                ],
            },
            "junction_aprons": [
                {
                    "id": "apron_branch_01",
                    "material": "asphalt",
                    "polygon_xyz": [
                        [6.0, apron_edge_y, -24.0],
                        [6.0, apron_edge_y, -36.0],
                        [8.0, 10.0, -34.0],
                        [8.0, 10.0, -26.0],
                    ],
                },
            ],
            "paved_lots": (
                lots
                if lots is not None
                else [
                    {"id": "lot_terrace", "flat_terrace": True, "skirt_m": 1.2},
                    {"id": "lot_draped", "flat_terrace": False},
                ]
            ),
        }

    # 5a. Negative 1: Two overlapping same-grade road edges -> FAIL with [MAP_SEAM]
    seam_errs = []
    sa._check_seamless_v2_geometry(_make_seamless_sector(branch_start_x=0.0), "test_overlap.json", seam_errs)
    check(
        "Static Audit Seamless: FAIL on overlapping same-grade road edges ([MAP_SEAM])",
        any("[MAP_SEAM]" in e and "overlap" in e.lower() for e in seam_errs),
        str(seam_errs),
    )

    # 5b. Negative 2: junction_apron with 0.15 m vertical step cliff -> FAIL with [MAP_SEAM]
    seam_errs = []
    sa._check_seamless_v2_geometry(_make_seamless_sector(apron_edge_y=10.15), "test_cliff.json", seam_errs)
    check(
        "Static Audit Seamless: FAIL on junction_apron 0.15m vertical step cliff ([MAP_SEAM])",
        any("[MAP_SEAM]" in e and "vertical" in e.lower() for e in seam_errs),
        str(seam_errs),
    )

    # 5c. Negative 3: paved_lot missing explicit boolean flat_terrace -> FAIL with [MAP_SEAM]
    seam_errs = []
    sa._check_seamless_v2_geometry(
        _make_seamless_sector(lots=[{"id": "lot_untagged", "skirt_m": 1.0}]),
        "test_lot.json",
        seam_errs,
    )
    check(
        "Static Audit Seamless: FAIL when paved_lot lacks explicit boolean flat_terrace ([MAP_SEAM])",
        any("[MAP_SEAM]" in e and "flat_terrace" in e for e in seam_errs),
        str(seam_errs),
    )

    # 5d. Positive 4: Valid trimmed seam_audit_version=2 sector -> PASS 0 errors
    seam_errs = []
    sa._check_seamless_v2_geometry(_make_seamless_sector(), "test_valid.json", seam_errs)
    check(
        "Static Audit Seamless: PASS valid trimmed seam_audit_version=2 sector (0 errors)",
        len(seam_errs) == 0,
        str(seam_errs),
    )

    # 6. Wrapper fail-fast check (missing -GodotArgs -> exit 2 in < 3s; Windows PowerShell host)
    if shutil.which("powershell"):
        p_fail = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", WRAPPER_PS1, "-TimeoutSec", "15"],
            capture_output=True,
            text=True,
            timeout=15,
        )
        check("run_godot_guarded.ps1 missing -GodotArgs exits 2 immediately", p_fail.returncode == 2, f"rc={p_fail.returncode}")
    else:
        check("run_godot_guarded.ps1 PowerShell check skipped cleanly on non-Windows host", True)

    print(f"=== STUDIO GUARD SUMMARY: PASSED={passed} FAILED={failed} ===")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
