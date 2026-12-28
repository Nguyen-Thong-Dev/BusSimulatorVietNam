#!/usr/bin/env python3
"""Automated self-test suite for Bus Simulator Viet Nam Studio guards (ADR-0003 & ADR-0008 Rev 5.2 / Rev 6.1)."""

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
BUILD_DLC_PY = os.path.join(REPO_ROOT, "tools", "pipeline", "build_dlc_packs.py")
VERIFY_WORLD_VN_PY = os.path.join(REPO_ROOT, "tools", "blender", "world_vn", "verify_world_vn_assets.py")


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


def _make_valid_blueprint_text(
    include_gps: bool = True,
    include_right: bool = True,
    include_fishbone: bool = True,
    include_vpl: bool = True,
    seg_label: str = "seg_02_km01",
) -> str:
    gps_block = (
        "| Stop 1 | 10.90123 | 106.84123 | Left (NW) industrial yard | "
        + ("Right (SE) river wharf |\n" if include_right else "Side A only |\n")
        + "| Stop 2 | 10.90245 | 106.84255 | Left (NW) shophouse row | "
        + ("Right (SE) bridge approach |\n" if include_right else "Side A only |\n")
    )
    if not include_gps:
        gps_block = "| Stop 1 | s=0m | Left (NW) yard | Right (SE) wharf |\n"
    rev6_sections = ""
    if include_fishbone:
        rev6_sections += "\n## Fishbone Side-Road Survey (Duong nhanh Belt 2)\n- side_road_01: East entrance 90m.\n"
    if include_vpl:
        rev6_sections += "\n## Vertical Profile Lock (Trac doc)\n- Max join dy <= 0.001 m.\n"
    header = (
        f"# Stage 1 Master Street-View Blueprint: {seg_label}\n\n"
        "| Stop | Lat | Lon | Left Flank (Trai) | "
        + ("Right Flank (Phai) |\n" if include_right else "Notes |\n")
        + "| :---: | :---: | :---: | :--- | :--- |\n"
        + gps_block
        + rev6_sections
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


def _load_build_dlc():
    spec = importlib.util.spec_from_file_location("bsvn_build_dlc", BUILD_DLC_PY)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _load_verify_world_vn():
    spec = importlib.util.spec_from_file_location("bsvn_verify_world_vn", VERIFY_WORLD_VN_PY)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _make_synthetic_color0_gltf(
    colors_rgba: list,
    component_type: int = 5126,
    mat_name: str = "mat_wall_plaster",
    roughness: float = 0.85,
) -> tuple:
    """Build a minimal in-memory glTF dict + binary buffer for verify_baked_vertex_ao & glass unit tests."""
    chunks = []
    for r, g, b, a in colors_rgba:
        if component_type == 5121:
            chunks.append(struct.pack("<BBBB", int(round(r * 255)), int(round(g * 255)), int(round(b * 255)), int(round(a * 255))))
        elif component_type == 5123:
            chunks.append(struct.pack("<HHHH", int(round(r * 65535)), int(round(g * 65535)), int(round(b * 65535)), int(round(a * 65535))))
        else:
            chunks.append(struct.pack("<ffff", float(r), float(g), float(b), float(a)))
    bin_data = b"".join(chunks)
    gltf = {
        "asset": {"version": "2.0"},
        "buffers": [{"byteLength": len(bin_data)}],
        "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": len(bin_data)}],
        "accessors": [
            {
                "bufferView": 0,
                "byteOffset": 0,
                "componentType": component_type,
                "count": len(colors_rgba),
                "type": "VEC4",
                "normalized": component_type != 5126,
            }
        ],
        "materials": [
            {
                "name": mat_name,
                "pbrMetallicRoughness": {"roughnessFactor": roughness, "metallicFactor": 0.0},
            }
        ],
        "meshes": [
            {
                "primitives": [
                    {"attributes": {"COLOR_0": 0}, "material": 0}
                ]
            }
        ],
    }
    return gltf, bin_data


def _build_stage_a_sandbox(
    root: str,
    seg_id: str = "seg_02",
    km_id: str = "km01",
    bp_mode: str = "valid",
    img_count: int = 26,
    img_w: int = 1024,
    img_h: int = 640,
    include_dem: bool = True,
    include_rev6_geo_keys: bool = True,
    include_z17: bool = False,
    include_z18: bool = True,
    include_metric: bool = True,
    include_fishbone_bp: bool = True,
    include_vpl_bp: bool = True,
) -> list:
    """Populate a temporary sandbox repo with configurable Stage A survey artifacts.
    Returns list of (filename, sha256, flank) for created Street View PNGs."""
    bp_dir = os.path.join(root, "docs", "studio", "blueprints")
    os.makedirs(bp_dir, exist_ok=True)
    bp_path = os.path.join(bp_dir, f"{seg_id}_{km_id}_streetview_blueprint.md")
    if bp_mode == "valid":
        open(bp_path, "w", encoding="utf-8").write(
            _make_valid_blueprint_text(
                True, True, include_fishbone=include_fishbone_bp, include_vpl=include_vpl_bp, seg_label=f"{seg_id}_{km_id}"
            )
        )
    elif bp_mode == "no_gps":
        open(bp_path, "w", encoding="utf-8").write(
            _make_valid_blueprint_text(
                False, True, include_fishbone=include_fishbone_bp, include_vpl=include_vpl_bp, seg_label=f"{seg_id}_{km_id}"
            )
        )
    elif bp_mode == "no_right":
        open(bp_path, "w", encoding="utf-8").write(
            _make_valid_blueprint_text(
                True, False, include_fishbone=include_fishbone_bp, include_vpl=include_vpl_bp, seg_label=f"{seg_id}_{km_id}"
            )
        )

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
        geo_obj = {"pad": "x" * 1200, "dem_grid": {"elev_min_m": 2.0, "elev_max_m": 35.0}}
        if include_rev6_geo_keys:
            geo_obj["side_roads_full"] = [{"id": "sr_01", "name": "Duong nhanh 1", "points": [[0, 0], [50, 0]]}]
            geo_obj["building_footprints"] = [{"id": "b_01", "polygon": [[10, 10], [20, 10], [20, 20], [10, 20]]}]
        open(dem_p, "w", encoding="utf-8").write(json.dumps(geo_obj))

    sat_dir = os.path.join(root, "_staging", "geo", "satellite")
    if include_z17:
        sat_p = os.path.join(sat_dir, f"{seg_id}_esri_z17_z1.jpg")
        os.makedirs(sat_dir, exist_ok=True)
        with open(sat_p, "wb") as f:
            f.write(b"\xff\xd8\xff\xe0" + b"\x00" * 5000 + b"\xff\xd9")

    if include_z18:
        sat18_p = os.path.join(sat_dir, f"{seg_id}_esri_z18_{km_id}.jpg")
        os.makedirs(sat_dir, exist_ok=True)
        with open(sat18_p, "wb") as f:
            f.write(b"\xff\xd8\xff\xe0" + b"\x00" * 5000 + b"\xff\xd9")

    if include_metric:
        metric_p = os.path.join(sat_dir, f"metric_{seg_id}_{km_id}.png")
        os.makedirs(sat_dir, exist_ok=True)
        _write_fake_png(metric_p, 1024, 1024, f"metric_{seg_id}_{km_id}_" + "m" * 4500)

    return samples


def _write_sector_fixture(
    root: str,
    survey_evidence: dict = None,
    sector_id: str = "seg_02_ct01_daugay",
    include_verge_clutter: bool = True,
    verge_clutter_override=None,
    foliage_override=None,
) -> None:
    sdir = os.path.join(root, "data", "routes", "rt01_saigon_dalat", "sectors")
    os.makedirs(sdir, exist_ok=True)
    payload = {
        "sector_id": sector_id,
        "route_id": "rt01_saigon_dalat",
        "format_version": 2,
        "stage": "stage_1_km01",
        "city_blocks": [],
        "treeline_curtains": [],
        "props": [],
    }
    if survey_evidence is not None:
        payload["survey_evidence"] = survey_evidence
    if verge_clutter_override is not None:
        payload["verge_clutter"] = verge_clutter_override
    elif include_verge_clutter and sector_id.startswith("seg_02"):
        payload["verge_clutter"] = {
            "enabled": True,
            "types": [
                "grass_vn_toe3_verge_tuft_a",
                "grass_vn_toe3_verge_tuft_b",
                "shrub_vn_toe3_verge_weed_c",
            ],
        }
    if foliage_override is not None:
        payload["foliage"] = foliage_override
    open(os.path.join(sdir, f"{sector_id}.json"), "w", encoding="utf-8").write(json.dumps(payload))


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
        (
            "Stage A Live Repo: DENY unsurveyed seg_02 km03 with locality token (build_seg02_bienhoa_km03.py)",
            {"toolCall": {"name": "write_file", "args": {"Path": os.path.join(REPO_ROOT, "tools", "map_pipeline", "seg_02_bienhoa", "build_seg02_bienhoa_km03.py"), "Content": "# km03\n"}}},
            "deny",
        ),
    ]
    if os.path.isdir(os.path.join(REPO_ROOT, "_staging", "geo")):
        cases.append((
            "Stage A Live Repo: ALLOW surveyed Stage 3 (build_seg01_km03.py)",
            {"toolCall": {"name": "edit_file", "args": {"Path": os.path.join(REPO_ROOT, "tools", "map_pipeline", "build_seg01_km03.py"), "Target": "a", "Replacement": "b"}}},
            "allow",
        ))
    if os.path.isdir(os.path.join(REPO_ROOT, "_staging", "geo", "streetview_seg_02_km01")):
        cases.append((
            "Stage A Live Repo: ALLOW surveyed seg_02 km01 with locality token (build_seg02_bienhoa_km01.py)",
            {"toolCall": {"name": "write_file", "args": {"Path": os.path.join(REPO_ROOT, "tools", "map_pipeline", "seg_02_bienhoa", "build_seg02_bienhoa_km01.py"), "Content": "# km01\n"}}},
            "allow",
        ))
    if os.path.isdir(os.path.join(REPO_ROOT, "_staging", "geo", "streetview_seg_02_km02")):
        cases.append((
            "Stage A Live Repo: ALLOW surveyed seg_02 km02 with locality token (build_seg02_bienhoa_km02.py)",
            {"toolCall": {"name": "write_file", "args": {"Path": os.path.join(REPO_ROOT, "tools", "map_pipeline", "seg_02_bienhoa", "build_seg02_bienhoa_km02.py"), "Content": "# km02\n"}}},
            "allow",
        ))
    for label, payload, expected in cases:
        res = run_hook(payload)
        check(label, res.get("decision") == expected, f"got={res}")

    # 3. Stage A PreToolUse Real-Time Blocker Sandbox Tests (ADR-0008 Rev 5.2 + Rev 6.0)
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

        # 3f. Rev 6.0 seg_02 missing z18 satellite (even when z17 present) -> DENY
        sb = os.path.join(tmp, "no_z18")
        _build_stage_a_sandbox(sb, include_z17=True, include_z18=False)
        r = run_hook({"toolCall": {"name": "write_file", "args": {"Path": os.path.join(sb, "tools", "map_pipeline", "build_seg02_km01.py"), "Content": "# x"}}}, sb)
        check("Stage A Hook (Rev 6.0): DENY seg_02 when z18 satellite missing", r.get("decision") == "deny" and "z18" in r.get("reason", ""), str(r))

        # 3g. Rev 6.0 seg_02 missing metric_*.png Orthophoto overlay -> DENY
        sb = os.path.join(tmp, "no_metric")
        _build_stage_a_sandbox(sb, include_metric=False)
        r = run_hook({"toolCall": {"name": "write_file", "args": {"Path": os.path.join(sb, "tools", "map_pipeline", "build_seg02_km01.py"), "Content": "# x"}}}, sb)
        check("Stage A Hook (Rev 6.0): DENY seg_02 when metric_*.png missing", r.get("decision") == "deny" and "metric_" in r.get("reason", ""), str(r))

        # 3h. Rev 6.0 seg_02 geo JSON missing side_roads_full / building_footprints -> DENY
        sb = os.path.join(tmp, "no_geo_keys")
        _build_stage_a_sandbox(sb, include_rev6_geo_keys=False)
        r = run_hook({"toolCall": {"name": "write_file", "args": {"Path": os.path.join(sb, "tools", "map_pipeline", "build_seg02_km01.py"), "Content": "# x"}}}, sb)
        check("Stage A Hook (Rev 6.0): DENY seg_02 when geo JSON lacks side_roads_full/building_footprints", r.get("decision") == "deny" and "side_roads_full" in r.get("reason", ""), str(r))

        # 3i. Rev 6.0 seg_02 Blueprint missing Fishbone marker -> DENY
        sb = os.path.join(tmp, "no_fishbone")
        _build_stage_a_sandbox(sb, include_fishbone_bp=False)
        r = run_hook({"toolCall": {"name": "write_file", "args": {"Path": os.path.join(sb, "tools", "map_pipeline", "build_seg02_km01.py"), "Content": "# x"}}}, sb)
        check("Stage A Hook (Rev 6.0): DENY seg_02 when Blueprint lacks Fishbone/Side-Road marker", r.get("decision") == "deny" and "Fishbone" in r.get("reason", ""), str(r))

        # 3j. Rev 6.0 seg_02 Blueprint missing Vertical Profile Lock marker -> DENY
        sb = os.path.join(tmp, "no_vpl")
        _build_stage_a_sandbox(sb, include_vpl_bp=False)
        r = run_hook({"toolCall": {"name": "write_file", "args": {"Path": os.path.join(sb, "tools", "map_pipeline", "build_seg02_km01.py"), "Content": "# x"}}}, sb)
        check("Stage A Hook (Rev 6.0): DENY seg_02 when Blueprint lacks Vertical Profile Lock marker", r.get("decision") == "deny" and "Vertical Profile Lock" in r.get("reason", ""), str(r))

        # 3k. Complete valid Rev 6.0 seg_02 Stage A -> ALLOW across PBR, Blender 3D & Corridor scripts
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
        check("Stage A Hook (Rev 6.0): ALLOW seg_02 compile/build/pipeline scripts when full Rev 6.0 Stage A exists", all_ok)

        # 3l. Legacy seg_01 backward compatibility: z17-only, no metric_, no rev6 geo keys, no Fishbone/VPL -> ALLOW
        sb = os.path.join(tmp, "legacy_seg01")
        _build_stage_a_sandbox(
            sb,
            seg_id="seg_01",
            km_id="km02",
            include_rev6_geo_keys=False,
            include_z17=True,
            include_z18=False,
            include_metric=False,
            include_fishbone_bp=False,
            include_vpl_bp=False,
        )
        r = run_hook({"toolCall": {"name": "write_file", "args": {"Path": os.path.join(sb, "tools", "map_pipeline", "build_seg01_km02.py"), "Content": "# legacy\n"}}}, sb)
        check("Stage A Hook (Rev 5.2 Compat): ALLOW legacy seg_01 with z17-only artifacts", r.get("decision") == "allow", str(r))

        # 3m. Nested subfolder paths (SCEN-v0.2.6-P2-01): DENY when Stage A artifacts missing
        sb_nested_missing = os.path.join(tmp, "nested_missing")
        _build_stage_a_sandbox(sb_nested_missing, bp_mode="missing")
        nested_cases = (
            os.path.join("tools", "map_pipeline", "seg_02_bienhoa", "build_seg02_km01.py"),
            os.path.join("tools", "map_pipeline", "seg_02_bienhoa", "build_km01.py"),
            os.path.join("tools", "blender", "world_vn", "seg_02", "build_seg02_km01_assets.py"),
            os.path.join("tools", "blender", "world_vn", "seg_02", "compile_km01_pbr.py"),
        )
        nested_deny_errs = []
        for rel_p in nested_cases:
            rr = run_hook(
                {"toolCall": {"name": "write_file", "args": {"Path": os.path.join(sb_nested_missing, rel_p), "Content": "# nested\n"}}},
                sb_nested_missing,
            )
            if rr.get("decision") != "deny" or "ADR-0008 Rev 6.0" not in rr.get("reason", ""):
                nested_deny_errs.append((rel_p, rr))
        check(
            "Stage A Hook (Rev 6.0 Nested): DENY nested seg_02 subfolder builders when Stage A missing",
            len(nested_deny_errs) == 0,
            str(nested_deny_errs),
        )

        # 3n. Nested subfolder paths: ALLOW once full Rev 6.0 Stage A artifacts exist
        sb_nested_ok = os.path.join(tmp, "valid_all")
        nested_allow_errs = []
        for rel_p in nested_cases:
            rr = run_hook(
                {"toolCall": {"name": "write_file", "args": {"Path": os.path.join(sb_nested_ok, rel_p), "Content": "# nested ok\n"}}},
                sb_nested_ok,
            )
            if rr.get("decision") != "allow":
                nested_allow_errs.append((rel_p, rr))
        check(
            "Stage A Hook (Rev 6.0 Nested): ALLOW nested seg_02 subfolder builders when full Stage A exists",
            len(nested_allow_errs) == 0,
            str(nested_allow_errs),
        )

        # 3o. Utility / scouting scripts stay unaffected (ALLOW even when Stage A artifacts missing)
        util_cases = (
            os.path.join("tools", "map_pipeline", "scouting_v6", "building_footprints.py"),
            os.path.join("tools", "map_pipeline", "scouting_v6", "build_seg02_km02_helper.py"),
            os.path.join("tools", "map_pipeline", "fetch_real_geo.py"),
            os.path.join("tools", "map_pipeline", "fetch_city_satellite_osm.py"),
            os.path.join("tools", "blender", "world_vn", "verify_seg02_km02.py"),
            os.path.join("tools", "blender", "world_vn", "toe3_kit_utils.py"),
        )
        util_errs = []
        for rel_p in util_cases:
            rr = run_hook(
                {"toolCall": {"name": "write_file", "args": {"Path": os.path.join(sb_nested_missing, rel_p), "Content": "# util\n"}}},
                sb_nested_missing,
            )
            if rr.get("decision") != "allow":
                util_errs.append((rel_p, rr))
        check(
            "Stage A Hook (Compat): ALLOW scouting_v6/fetch/verify/toe3_kit_utils even when Stage A missing",
            len(util_errs) == 0,
            str(util_errs),
        )

        # 3p. SCEN-v0.2.7-P2-01: Locality tokens between seg_NN and kmNN -> DENY unsurveyed km02/seg_03
        locality_deny_cases = (
            os.path.join("tools", "map_pipeline", "seg_02_bienhoa", "build_seg02_bienhoa_km02.py"),
            os.path.join("tools", "map_pipeline", "seg_02_bienhoa", "build_seg02_bienhoa_km_02.py"),
            os.path.join("tools", "map_pipeline", "assemble_seg_03_daugay_dinhquan_km01.py"),
            os.path.join("tools", "blender", "world_vn", "seg_02", "compile_seg02_bienhoa_km02_pbr.py"),
        )
        locality_deny_errs = []
        for rel_p in locality_deny_cases:
            rr = run_hook(
                {"toolCall": {"name": "write_file", "args": {"Path": os.path.join(sb_nested_ok, rel_p), "Content": "# locality\n"}}},
                sb_nested_ok,
            )
            if rr.get("decision") != "deny" or "ADR-0008 Rev 6.0" not in rr.get("reason", ""):
                locality_deny_errs.append((rel_p, rr))
        check(
            "Stage A Hook (Rev 6.0 Locality): DENY unsurveyed seg_02 km02 / seg_03 km01 with locality tokens",
            len(locality_deny_errs) == 0,
            str(locality_deny_errs),
        )

        # 3q. SCEN-v0.2.7-P2-01: Locality tokens between seg_NN and kmNN -> ALLOW surveyed seg_02 km01
        locality_allow_cases = (
            os.path.join("tools", "map_pipeline", "seg_02_bienhoa", "build_seg02_bienhoa_km01.py"),
            os.path.join("tools", "blender", "world_vn", "seg_02", "build_seg02_bienhoa_km01_kit.py"),
        )
        locality_allow_errs = []
        for rel_p in locality_allow_cases:
            rr = run_hook(
                {"toolCall": {"name": "write_file", "args": {"Path": os.path.join(sb_nested_ok, rel_p), "Content": "# locality ok\n"}}},
                sb_nested_ok,
            )
            if rr.get("decision") != "allow":
                locality_allow_errs.append((rel_p, rr))
        check(
            "Stage A Hook (Rev 6.0 Locality): ALLOW surveyed seg_02 km01 with locality tokens",
            len(locality_allow_errs) == 0,
            str(locality_allow_errs),
        )

    # 4. static_audit.py survey_evidence + SHA-256 Anti-Spoofing & Rev 6.0 Tests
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
                "satellite_refs": ["seg_02_esri_z18_km01.jpg", "metric_seg_02_km01.png"],
                "geo_scouting_ref": "_staging/geo/seg_02_ct01_real_geo.json",
                "side_road_captures": 4,
                "belt2_axis_captures": 2,
                "vertical_profile_lock": {"max_join_dy_m": 0.0005},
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

        # 4d. Rev 6.0 FAIL seg_02 missing z18 or metric_ in satellite_refs
        _write_sector_fixture(sb, _make_ev(satellite_refs=["seg_02_esri_z17_z1.jpg"]))
        errs = []
        sa._check_real_map_standard(errs, repo_root=sb)
        check(
            "Static Audit (Rev 6.0): FAIL seg_02 missing z18 and metric_ in satellite_refs",
            any("z18" in e for e in errs) and any("metric_" in e for e in errs),
            str(errs),
        )

        # 4e. Rev 6.0 FAIL seg_02 missing geo_scouting_ref
        _write_sector_fixture(sb, _make_ev(geo_scouting_ref=""))
        errs = []
        sa._check_real_map_standard(errs, repo_root=sb)
        check("Static Audit (Rev 6.0): FAIL seg_02 missing geo_scouting_ref", any("geo_scouting_ref" in e for e in errs), str(errs))

        # 4f. Rev 6.0 FAIL seg_02 missing both side_road_captures & side_road_survey_note
        ev_no_fb = _make_ev()
        ev_no_fb["km01"].pop("side_road_captures", None)
        ev_no_fb["km01"].pop("belt2_axis_captures", None)
        _write_sector_fixture(sb, ev_no_fb)
        errs = []
        sa._check_real_map_standard(errs, repo_root=sb)
        check("Static Audit (Rev 6.0): FAIL seg_02 missing Fishbone captures and note", any("Fishbone" in e for e in errs), str(errs))

        # 4g. Rev 6.0 FAIL seg_02 missing or out-of-tolerance vertical_profile_lock
        _write_sector_fixture(sb, _make_ev(vertical_profile_lock={"max_join_dy_m": 0.015}))
        errs = []
        sa._check_real_map_standard(errs, repo_root=sb)
        check("Static Audit (Rev 6.0): FAIL seg_02 when vertical_profile_lock dy > 0.001", any("vertical_profile_lock" in e for e in errs), str(errs))

        # 4h. Rev 6.0 PASS seg_02 with real side_road_captures >= 2 & local disk match
        _write_sector_fixture(sb, _make_ev(staging_archived=False))
        errs = []
        sa._check_real_map_standard(errs, repo_root=sb)
        check("Static Audit (Rev 6.0): PASS seg_02 with side_road_captures >= 2 & 100% local disk match", len(errs) == 0, str(errs))

        # 4i. Rev 6.0 PASS seg_02 rural fallback with side_road_survey_note (>= 20 chars) + vertical_profile_lock=True
        ev_rural = _make_ev(
            side_road_survey_note="Rural expressway section with zero Mapillary side-road coverage on km01.",
            vertical_profile_lock=True,
        )
        ev_rural["km01"].pop("side_road_captures", None)
        ev_rural["km01"].pop("belt2_axis_captures", None)
        _write_sector_fixture(sb, ev_rural)
        errs = []
        sa._check_real_map_standard(errs, repo_root=sb)
        check("Static Audit (Rev 6.0): PASS seg_02 rural fallback with side_road_survey_note >= 20 chars", len(errs) == 0, str(errs))

        # 4j. Post-segment cleanup (staging_archived=True after streetview & geo cleanup) -> PASS
        shutil.rmtree(os.path.join(sb, "_staging", "geo", "streetview_seg_02_km01"))
        os.remove(os.path.join(sb, "_staging", "geo", "seg_02_ct01_real_geo.json"))
        _write_sector_fixture(sb, _make_ev(staging_archived=True))
        errs = []
        sa._check_real_map_standard(errs, repo_root=sb)
        check("Static Audit (Rev 6.0): PASS seg_02 cleanly when staging_archived=True after cleanup", len(errs) == 0, str(errs))

        # 4k. GitHub Actions simulation (no _staging/ dir at all, staging_archived=False) -> PASS
        shutil.rmtree(os.path.join(sb, "_staging"))
        _write_sector_fixture(sb, _make_ev(staging_archived=False))
        errs = []
        sa._check_real_map_standard(errs, repo_root=sb)
        check("Static Audit (Rev 6.0): PASS seg_02 cleanly on GitHub Actions CI (no _staging/ directory)", len(errs) == 0, str(errs))

        # 4l. Legacy seg_01 backward compatibility: z17-only without Rev 6.0 fields -> PASS
        sb_legacy = os.path.join(tmp, "audit_legacy_seg01")
        s1_samples = _build_stage_a_sandbox(
            sb_legacy,
            seg_id="seg_01",
            km_id="km01",
            include_rev6_geo_keys=False,
            include_z17=True,
            include_z18=False,
            include_metric=False,
            include_fishbone_bp=False,
            include_vpl_bp=False,
        )
        s1_good = [{"file": fn, "sha256": dg, "flank": fl} for fn, dg, fl in s1_samples[:8]]
        _write_sector_fixture(
            sb_legacy,
            {
                "km01": {
                    "blueprint_path": "docs/studio/blueprints/seg_01_km01_streetview_blueprint.md",
                    "streetview_dir": "_staging/geo/streetview_seg_01_km01",
                    "streetview_stops": 10,
                    "streetview_captures": 26,
                    "dual_flank_verified": True,
                    "flank_left_captures": 8,
                    "flank_right_captures": 8,
                    "opposite_dir_captures": 6,
                    "streetview_sha256_samples": s1_good,
                    "satellite_refs": ["seg_01_esri_z17_z1.jpg"],
                    "dem_source": {"provider": "AWS Terrarium 30m DEM", "elev_min_m": 2.0, "elev_max_m": 35.0},
                    "staging_archived": False,
                }
            },
            sector_id="seg_01_tphcm_bxmd",
        )
        errs = []
        sa._check_real_map_standard(errs, repo_root=sb_legacy)
        check("Static Audit (Rev 5.2 Compat): PASS legacy seg_01 without Rev 6.0 fields", len(errs) == 0, str(errs))

        # 4m. ADR-0008 Rev 6.1: FAIL seg_02 sector missing verge_clutter & grass tufts
        _write_sector_fixture(sb, _make_ev(staging_archived=False), include_verge_clutter=False)
        errs = []
        sa._check_real_map_standard(errs, repo_root=sb)
        check(
            "Static Audit (Rev 6.1): FAIL seg_02 missing mandatory roadside verge_clutter / grass tufts",
            any("[ADR-0008 Rev 6.1]" in e and "verge_clutter" in e for e in errs),
            str(errs),
        )

        # 4n. ADR-0008 Rev 6.1: PASS seg_02 with verge_clutter enabled (>=2 types) AND fallback >=10 foliage tufts
        _write_sector_fixture(
            sb,
            _make_ev(staging_archived=False),
            verge_clutter_override={"enabled": True, "types": ["grass_vn_toe3_verge_tuft_a", "grass_vn_toe3_verge_tuft_b"]},
        )
        errs_vc = []
        sa._check_real_map_standard(errs_vc, repo_root=sb)
        _write_sector_fixture(
            sb,
            _make_ev(staging_archived=False),
            include_verge_clutter=False,
            foliage_override=[{"asset_type": "grass_vn_toe3_verge_tuft_a", "pos": [i, 0, 0]} for i in range(10)],
        )
        errs_fol = []
        sa._check_real_map_standard(errs_fol, repo_root=sb)
        check(
            "Static Audit (Rev 6.1): PASS seg_02 with verge_clutter enabled or >=10 verge grass tufts",
            len(errs_vc) == 0 and len(errs_fol) == 0,
            f"vc={errs_vc} fol={errs_fol}",
        )

        # 4o. ADR-0008 Rev 6.1 Compat: PASS legacy seg_01 without verge_clutter or grass tufts
        _write_sector_fixture(
            sb_legacy,
            {
                "km01": {
                    "blueprint_path": "docs/studio/blueprints/seg_01_km01_streetview_blueprint.md",
                    "streetview_dir": "_staging/geo/streetview_seg_01_km01",
                    "streetview_stops": 10,
                    "streetview_captures": 26,
                    "dual_flank_verified": True,
                    "flank_left_captures": 8,
                    "flank_right_captures": 8,
                    "opposite_dir_captures": 6,
                    "streetview_sha256_samples": s1_good,
                    "satellite_refs": ["seg_01_esri_z17_z1.jpg"],
                    "dem_source": {"provider": "AWS Terrarium 30m DEM", "elev_min_m": 2.0, "elev_max_m": 35.0},
                    "staging_archived": False,
                }
            },
            sector_id="seg_01_tphcm_bxmd",
            include_verge_clutter=False,
        )
        errs = []
        sa._check_real_map_standard(errs, repo_root=sb_legacy)
        check("Static Audit (Rev 6.1 Compat): PASS legacy seg_01 without verge_clutter", len(errs) == 0, str(errs))

    # 4.2. verify_world_vn_assets.py ADR-0008 Rev 6.1 Baked Vertex AO & Reflective Glass Unit Tests
    vw = _load_verify_world_vn()
    gltf_flat, bin_flat = _make_synthetic_color0_gltf([(1.0, 1.0, 1.0, 1.0)] * 8, component_type=5126)
    ao_errs_flat = []
    vw.verify_baked_vertex_ao(gltf_flat, bin_flat, "modular/test_flat.glb", ao_errs_flat)
    check(
        "World VN Verifier (Rev 6.1): FAIL baked Vertex AO on flat (1,1,1) white COLOR_0",
        any("[BAKED_AO]" in e for e in ao_errs_flat),
        str(ao_errs_flat),
    )

    ao_grad = [(0.62, 0.60, 0.58, 1.0), (0.74, 0.72, 0.70, 1.0), (0.88, 0.88, 0.88, 1.0), (1.0, 1.0, 1.0, 1.0)]
    gltf_ao_f, bin_ao_f = _make_synthetic_color0_gltf(ao_grad, component_type=5126)
    gltf_ao_u8, bin_ao_u8 = _make_synthetic_color0_gltf(ao_grad, component_type=5121)
    gltf_ao_u16, bin_ao_u16 = _make_synthetic_color0_gltf(ao_grad, component_type=5123)
    ao_errs_ok = []
    vw.verify_baked_vertex_ao(gltf_ao_f, bin_ao_f, "modular/test_ao_f32.glb", ao_errs_ok)
    vw.verify_baked_vertex_ao(gltf_ao_u8, bin_ao_u8, "modular/test_ao_u8.glb", ao_errs_ok)
    vw.verify_baked_vertex_ao(gltf_ao_u16, bin_ao_u16, "modular/test_ao_u16.glb", ao_errs_ok)
    check(
        "World VN Verifier (Rev 6.1): PASS baked Vertex AO gradient 0.62..1.00 (FLOAT, UBYTE, USHORT)",
        len(ao_errs_ok) == 0,
        str(ao_errs_ok),
    )

    gltf_high, bin_high = _make_synthetic_color0_gltf([(0.85, 0.85, 0.85, 1.0), (0.98, 0.98, 0.98, 1.0)], component_type=5126)
    ao_errs_high = []
    vw.verify_baked_vertex_ao(gltf_high, bin_high, "modular/test_high_min.glb", ao_errs_high)
    check(
        "World VN Verifier (Rev 6.1): FAIL baked Vertex AO when min luminance > 0.82",
        any("[BAKED_AO]" in e and "min luminance" in e for e in ao_errs_high),
        str(ao_errs_high),
    )

    gltf_bad_glass, _ = _make_synthetic_color0_gltf(ao_grad, mat_name="mat_window_glass", roughness=0.45)
    gltf_ok_glass, _ = _make_synthetic_color0_gltf(ao_grad, mat_name="mat_window_glass", roughness=0.10)
    g_errs_bad, g_errs_ok = [], []
    vw.verify_reflective_glass_materials(gltf_bad_glass, "modular/test_glass_bad.glb", g_errs_bad)
    vw.verify_reflective_glass_materials(gltf_ok_glass, "modular/test_glass_ok.glb", g_errs_ok)
    check(
        "World VN Verifier (Rev 6.1): FAIL glass roughness 0.45 > 0.16 & PASS reflective glass 0.10 <= 0.16",
        any("[GLASS]" in e for e in g_errs_bad) and len(g_errs_ok) == 0,
        f"bad={g_errs_bad} ok={g_errs_ok}",
    )

    # 4.5. build_dlc_packs.py --verify-mobile-only Positive & Negative Tests
    dlc = _load_build_dlc()
    with tempfile.TemporaryDirectory() as tmp:
        def _build_synthetic_pck(name: str, file_map: dict) -> str:
            entries = []
            for vpath, data in sorted(file_map.items()):
                fp = os.path.join(tmp, name + "_src", *vpath.split("/"))
                os.makedirs(os.path.dirname(fp), exist_ok=True)
                with open(fp, "wb") as f:
                    f.write(data)
                entries.append({
                    "abs_path": fp,
                    "rel_posix": vpath,
                    "virtual_path": vpath,
                    "size": len(data),
                })
            out_pck = os.path.join(tmp, f"{name}.pck")
            dlc.build_pck_v2(entries, out_pck)
            return out_pck

        clean_map = {
            "data/route_manifests/rt01_saigon_dalat.json": b'{"id":"rt01_saigon_dalat"}',
            "assets/routes_baked/rt01_saigon_dalat/seg_01.scn": b"SCN_DATA_OK",
            "assets/world_vn/buildings/kit_a.glb.import": b'[remap]\npath="res://.godot/imported/kit_a.scn"\n',
            "assets/world_vn/textures/albedo.jpg.import": b'[remap]\npath.etc2="res://.godot/imported/albedo.etc2.ctex"\n',
            ".godot/imported/kit_a.scn": b"IMPORTED_SCN_OK",
            ".godot/imported/albedo.etc2.ctex": b"GST2_ETC2_OK",
        }
        pck_clean = _build_synthetic_pck("mobile_clean", clean_map)
        ok, verrs, info = dlc.verify_pck_file(pck_clean, verify_mobile_only=True)
        check(
            "DLC Verify Mobile-Only: PASS clean mobile-only .pck (0 .s3tc, 0 raw .glb/tex)",
            ok and info.get("mobile_only_clean") is True and info["breakdown"]["mobile_ctex"]["files"] == 1,
            str(verrs),
        )

        bad_s3tc = dict(clean_map)
        bad_s3tc[".godot/imported/albedo.s3tc.ctex"] = b"GST2_S3TC_PC_ONLY"
        pck_s3tc = _build_synthetic_pck("bad_s3tc", bad_s3tc)
        ok, verrs, _ = dlc.verify_pck_file(pck_s3tc, verify_mobile_only=True)
        check(
            "DLC Verify Mobile-Only: FAIL .pck containing PC-only .s3tc.ctex",
            (not ok) and any("[VERIFY_MOBILE]" in e and "s3tc" in e.lower() for e in verrs),
            str(verrs),
        )

        bad_glb = dict(clean_map)
        bad_glb["assets/world_vn/buildings/kit_a.glb"] = b"glTF_RAW_DUPLICATE"
        pck_glb = _build_synthetic_pck("bad_glb", bad_glb)
        ok, verrs, _ = dlc.verify_pck_file(pck_glb, verify_mobile_only=True)
        check(
            "DLC Verify Mobile-Only: FAIL .pck containing raw .glb with sibling .glb.import",
            (not ok) and any("[VERIFY_MOBILE]" in e and ".glb" in e.lower() for e in verrs),
            str(verrs),
        )

        bad_tex = dict(clean_map)
        bad_tex["assets/world_vn/textures/albedo.jpg"] = b"\xff\xd8\xff\xe0RAW_JPG_DUP"
        pck_tex = _build_synthetic_pck("bad_tex", bad_tex)
        ok, verrs, _ = dlc.verify_pck_file(pck_tex, verify_mobile_only=True)
        check(
            "DLC Verify Mobile-Only: FAIL .pck containing raw world_vn texture with sibling .import",
            (not ok) and any("[VERIFY_MOBILE]" in e and "texture" in e.lower() for e in verrs),
            str(verrs),
        )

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
