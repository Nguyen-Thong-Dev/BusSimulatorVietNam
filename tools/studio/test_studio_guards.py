#!/usr/bin/env python3
"""Automated self-test suite for Bus Simulator Viet Nam Studio guards (ADR-0003 & ADR-0008 Rev 5.2..Rev 6.5)."""

import hashlib
import importlib.util
import json
import math
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import wave
import zlib

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
GUARD_PY = os.path.join(REPO_ROOT, ".agents", "plugins", "bsvn-studio", "hooks", "pre_tool_guard.py")
BOOT_PY = os.path.join(REPO_ROOT, ".agents", "plugins", "bsvn-studio", "hooks", "session_start.py")
WRAPPER_PS1 = os.path.join(REPO_ROOT, "tools", "ci", "run_godot_guarded.ps1")
STATIC_AUDIT_PY = os.path.join(REPO_ROOT, "tools", "ci", "static_audit.py")
BUILD_DLC_PY = os.path.join(REPO_ROOT, "tools", "pipeline", "build_dlc_packs.py")
VERIFY_WORLD_VN_PY = os.path.join(REPO_ROOT, "tools", "blender", "world_vn", "verify_world_vn_assets.py")
RUN_TESTS_PY = os.path.join(REPO_ROOT, "tools", "ci", "run_tests.py")
POLE_WIRE_OVERHAUL_PY = os.path.join(REPO_ROOT, "tools", "map_pipeline", "v0218_pole_wire_overhaul.py")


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


def _load_run_tests():
    spec = importlib.util.spec_from_file_location("bsvn_run_tests", RUN_TESTS_PY)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _load_pole_wire_overhaul():
    mp_dir = os.path.dirname(POLE_WIRE_OVERHAUL_PY)
    if mp_dir not in sys.path:
        sys.path.insert(0, mp_dir)
    spec = importlib.util.spec_from_file_location("bsvn_v0218_pole_wire_overhaul", POLE_WIRE_OVERHAUL_PY)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _make_synthetic_traffic_gltf(
    tri_count: int = 1500,
    node_names: list = None,
    paint_rough: float = 0.26,
    glass_rough: float = 0.08,
    rubber_rough: float = 0.86,
    extra_mat_name: str = "",
    wheel_ty: float = 0.35,
    wheel_r: float = 0.35,
    with_color0: bool = True,
) -> tuple:
    """Build an in-memory glTF dict + binary buffer for verify_rev64_traffic_glb unit tests."""
    if node_names is None:
        node_names = ["Body", "Wheel_FL", "Wheel_FR", "Wheel_RL", "Wheel_RR"]
    # Build tri_count triangles on Body (y in [0.4..1.5]) and 1 tri on Wheel_FL (local y=-wheel_r, node ty=wheel_ty -> world y=0.0)
    body_verts = [(0.0, 0.5, 0.0), (1.0, 0.5, 0.0), (0.0, 1.5, 0.0)]
    wheel_verts = [(0.0, -wheel_r, 0.0), (0.2, -wheel_r, 0.0), (0.0, wheel_r, 0.0)]
    body_idx = [0, 1, 2] * max(1, tri_count - 1)
    wheel_idx = [0, 1, 2]
    buf = bytearray()
    bvs = []
    accs = []

    def _add_bv(raw: bytes) -> int:
        while len(buf) % 4 != 0:
            buf.append(0)
        off = len(buf)
        buf.extend(raw)
        bvs.append({"buffer": 0, "byteOffset": off, "byteLength": len(raw)})
        return len(bvs) - 1

    def _add_vec3(pts: list) -> int:
        raw = b"".join(struct.pack("<fff", *p) for p in pts)
        bv = _add_bv(raw)
        accs.append({"bufferView": bv, "byteOffset": 0, "componentType": 5126, "count": len(pts), "type": "VEC3"})
        return len(accs) - 1

    def _add_col4(cnt: int) -> int:
        raw = b"".join(struct.pack("<ffff", 1.0, 1.0, 1.0, 1.0) for _ in range(cnt))
        bv = _add_bv(raw)
        accs.append({"bufferView": bv, "byteOffset": 0, "componentType": 5126, "count": cnt, "type": "VEC4"})
        return len(accs) - 1

    def _add_idx(inds: list) -> int:
        raw = b"".join(struct.pack("<H", i) for i in inds)
        bv = _add_bv(raw)
        accs.append({"bufferView": bv, "byteOffset": 0, "componentType": 5123, "count": len(inds), "type": "SCALAR"})
        return len(accs) - 1

    bp_acc = _add_vec3(body_verts)
    bc_acc = _add_col4(len(body_verts))
    bi_acc = _add_idx(body_idx)
    wp_acc = _add_vec3(wheel_verts)
    wc_acc = _add_col4(len(wheel_verts))
    wi_acc = _add_idx(wheel_idx)

    mats = [
        {"name": "mat_veh_paint", "pbrMetallicRoughness": {"roughnessFactor": paint_rough, "metallicFactor": 0.1}},
        {"name": "mat_veh_glass", "pbrMetallicRoughness": {"roughnessFactor": glass_rough, "metallicFactor": 0.0}},
        {"name": "mat_veh_rubber", "pbrMetallicRoughness": {"roughnessFactor": rubber_rough, "metallicFactor": 0.0}},
    ]
    if extra_mat_name:
        mats.append({"name": extra_mat_name, "pbrMetallicRoughness": {"roughnessFactor": 0.85}})

    b_attrs = {"POSITION": bp_acc}
    w_attrs = {"POSITION": wp_acc}
    if with_color0:
        b_attrs["COLOR_0"] = bc_acc
        w_attrs["COLOR_0"] = wc_acc

    nodes = []
    for nname in node_names:
        if nname == "Body":
            nodes.append({"name": nname, "mesh": 0})
        elif nname.startswith("Wheel_"):
            nodes.append({"name": nname, "mesh": 1 if nname == node_names[1] else 1, "translation": [0.0, wheel_ty, 0.0]})
        else:
            nodes.append({"name": nname})

    gltf = {
        "asset": {"version": "2.0"},
        "buffers": [{"byteLength": len(buf)}],
        "bufferViews": bvs,
        "accessors": accs,
        "materials": mats,
        "meshes": [
            {"primitives": [{"attributes": b_attrs, "indices": bi_acc, "material": 0}]},
            {"primitives": [{"attributes": w_attrs, "indices": wi_acc, "material": 2}]},
        ],
        "nodes": nodes,
    }
    return gltf, bytes(buf)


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
    road_graph_override=None,
    props_override=None,
    scenic_roads_override=None,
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
        "props": list(props_override) if props_override is not None else [],
    }
    if road_graph_override is not None:
        payload["road_graph"] = road_graph_override
    if scenic_roads_override is not None:
        payload["scenic_roads"] = scenic_roads_override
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
    boot_camel_ok = (
        isinstance(boot_json, dict)
        and list(boot_json.keys()) == ["injectSteps"]
        and isinstance(boot_json.get("injectSteps"), list)
        and len(boot_json["injectSteps"]) == 1
        and list(boot_json["injectSteps"][0].keys()) == ["systemMessage"]
        and list(boot_json["injectSteps"][0]["systemMessage"].keys()) == ["systemMessage"]
    )
    check("SessionStart hook returns valid strict camelCase protojson", boot.returncode == 0 and boot_camel_ok, str(boot_json.keys()))
    check("SessionStart hook active for Bus Simulator Viet Nam", "Bus Simulator Viet Nam Studio active" in msg, msg)
    check("SessionStart hook reports DLC_TIER traffic light", "DLC_TIER=" in msg, msg)
    check("SessionStart hook surfaces Tier-1 PROJECT_STATE.md", "PROJECT_STATE.md" in msg, msg)
    check("SessionStart hook surfaces Stage A survey_evidence gate", "survey_evidence" in msg, msg)
    check(
        "SessionStart hook has zero stale Rev 6.0 / 230 MB / 330k text",
        ("Rev 6.0" not in msg) and ("230 MB" not in msg) and ("330k" not in msg),
        msg,
    )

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
            "Stage A Live Repo: DENY unsurveyed seg_02 km99 with locality token (build_seg02_bienhoa_km99.py)",
            {"toolCall": {"name": "write_file", "args": {"Path": os.path.join(REPO_ROOT, "tools", "map_pipeline", "seg_02_bienhoa", "build_seg02_bienhoa_km99.py"), "Content": "# km99\n"}}},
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

        # 4p. ADR-0008 Rev 6.5 [LAMP_ARM_ORIENTATION]: FAIL when curved lamp at lat=+8.9m points away (dot=-1.0)
        lamp_road_graph = {
            "edges": [
                {
                    "id": "ml_ql20_test",
                    "width_m": 13.0,
                    "is_mainline": True,
                    "control_points": [[0.0, 0.0, 0.0, 0.0], [0.0, 0.0, -100.0, 0.0]],
                }
            ]
        }
        _write_sector_fixture(
            sb,
            _make_ev(staging_archived=False),
            road_graph_override=lamp_road_graph,
            props_override=[
                {
                    "asset_type": "prop_vn_lamp_single_curved",
                    "pos": [8.9, 0.0, -50.0],
                    "yaw_rad": round(math.pi, 6),
                    "s_m": 50.0,
                    "lateral_m": 8.9,
                }
            ],
        )
        errs_lamp_bad = []
        sa._check_real_map_standard(errs_lamp_bad, repo_root=sb)
        check(
            "Static Audit (Rev 6.5): FAIL [LAMP_ARM_ORIENTATION] when lamp at lat=+8.9m points away (dot=-1.0)",
            any("[LAMP_ARM_ORIENTATION]" in e and "dot=-1.000" in e for e in errs_lamp_bad),
            str(errs_lamp_bad),
        )

        # 4q. ADR-0008 Rev 6.5 [LAMP_ARM_ORIENTATION]: PASS when same lamp points inward (dot=+1.0) + median skip (<1.0m)
        _write_sector_fixture(
            sb,
            _make_ev(staging_archived=False),
            road_graph_override=lamp_road_graph,
            props_override=[
                {
                    "asset_type": "prop_vn_lamp_single_curved",
                    "pos": [8.9, 0.0, -50.0],
                    "yaw_rad": 0.0,
                    "s_m": 50.0,
                    "lateral_m": 8.9,
                },
                {
                    "asset_type": "prop_vn_lamp_single_curved",
                    "pos": [0.5, 0.0, -70.0],
                    "yaw_rad": round(math.pi, 6),
                    "s_m": 70.0,
                    "lateral_m": 0.5,
                },
            ],
        )
        errs_lamp_ok = []
        sa._check_real_map_standard(errs_lamp_ok, repo_root=sb)
        check(
            "Static Audit (Rev 6.5): PASS [LAMP_ARM_ORIENTATION] when lamp at lat=+8.9m points inward (dot=+1.0) & median skipped",
            len(errs_lamp_ok) == 0,
            str(errs_lamp_ok),
        )

        # 4r. ADR-0008 Rev 6.5 [LAMP_ARM_ORIENTATION]: Grade-aware bridge lamp over lower frontage road
        bridge_road_graph = {
            "edges": [
                {
                    "id": "ml_bridge_deck",
                    "width_m": 20.0,
                    "is_mainline": True,
                    "bridge": True,
                    "control_points": [[0.0, 12.0, 0.0, 0.0], [0.0, 12.0, -100.0, 0.0]],
                },
                {
                    "id": "sr_ground_frontage",
                    "width_m": 8.0,
                    "is_mainline": False,
                    "control_points": [[18.0, 6.0, 0.0, 0.0], [18.0, 6.0, -100.0, 0.0]],
                },
            ]
        }
        _write_sector_fixture(
            sb,
            _make_ev(staging_archived=False),
            road_graph_override=bridge_road_graph,
            props_override=[
                {
                    "asset_type": "prop_vn_bridge_lamp_single",
                    "pos": [11.25, 12.5, -50.0],
                    "yaw_rad": 0.0,
                    "s_m": 50.0,
                }
            ],
        )
        errs_br_ok = []
        sa._check_real_map_standard(errs_br_ok, repo_root=sb)
        _write_sector_fixture(
            sb,
            _make_ev(staging_archived=False),
            road_graph_override=bridge_road_graph,
            props_override=[
                {
                    "asset_type": "prop_vn_bridge_lamp_single",
                    "pos": [11.25, 12.5, -50.0],
                    "yaw_rad": round(math.pi, 6),
                    "s_m": 50.0,
                }
            ],
        )
        errs_br_bad = []
        sa._check_real_map_standard(errs_br_bad, repo_root=sb)
        check(
            "Static Audit (Rev 6.5): Grade-aware bridge lamp PASSES inward over deck & FAILS inverted ([LAMP_ARM_ORIENTATION])",
            len(errs_br_ok) == 0 and any("[LAMP_ARM_ORIENTATION]" in e for e in errs_br_bad),
            f"ok={errs_br_ok} bad={errs_br_bad}",
        )

        # 4s. v0218_pole_wire_overhaul Check #8 BadLampDir parity with static_audit
        pwo = _load_pole_wire_overhaul()
        bad_syn = pwo._audit_lamp_arm_orientations({
            "road_graph": lamp_road_graph,
            "props": [{"asset_type": "prop_vn_lamp_single_curved", "pos": [8.9, 0.0, -50.0], "yaw_rad": math.pi, "s_m": 50.0}],
        })
        ok_syn = pwo._audit_lamp_arm_orientations({
            "road_graph": lamp_road_graph,
            "props": [{"asset_type": "prop_vn_lamp_single_curved", "pos": [8.9, 0.0, -50.0], "yaw_rad": 0.0, "s_m": 50.0}],
        })
        check(
            "Pole/Wire Auditor (Rev 6.5 Check #8 BadLampDir): detects inverted lamp (1) & passes inward lamp (0)",
            len(bad_syn) == 1 and len(ok_syn) == 0,
            f"bad={bad_syn} ok={ok_syn}",
        )

    # 4.2. verify_world_vn_assets.py ADR-0008 Rev 6.1 Baked Vertex AO & Reflective Glass Unit Tests
    vw = _load_verify_world_vn()
    s20_glbs = [k for k, v in vw.EXPECTED_GLBS.items() if v.get("stage") == 20]
    s21_glbs = [k for k, v in vw.EXPECTED_GLBS.items() if v.get("stage") == 21]
    s22_glbs = [k for k, v in vw.EXPECTED_GLBS.items() if v.get("stage") == 22]
    s23_glbs = [k for k, v in vw.EXPECTED_GLBS.items() if v.get("stage") == 23]
    s24_glbs = [k for k, v in vw.EXPECTED_GLBS.items() if v.get("stage") == 24]
    check(
        "World VN Verifier (v0.2.28): registers 81 PBRs & 254 GLBs (+5 stage=20, +11 stage=21, +4 stage=22, +4 stage=23, +6 stage=24 Deo Bao Loc)",
        len(vw.EXPECTED_TEX_DIMS) == 81
        and vw.EXPECTED_TEX_DIMS.get("vn_ql20_town_signs_albedo.jpg") == 1024
        and vw.EXPECTED_TEX_DIMS.get("vn_foliage_atlas_rgba.png") == 2048
        and vw.EXPECTED_TEX_DIMS.get("vn_parallax_interiors_albedo.jpg") == 1024
        and vw.EXPECTED_TEX_DIMS.get("vn_parallax_interiors_emissive.png") == 512
        and vw.EXPECTED_TEX_DIMS.get("vn_pass_qcvn_signs_albedo.jpg") == 1024
        and vw.EXPECTED_TEX_DIMS.get("vn_pass_gabion_wall_albedo.jpg") == 512
        and vw.EXPECTED_TEX_DIMS.get("vn_pass_gabion_wall_normal.png") == 256
        and vw.EXPECTED_TEX_DIMS.get("vn_baoloc_basalt_cliff_albedo.jpg") == 1024
        and vw.EXPECTED_TEX_DIMS.get("vn_baoloc_basalt_cliff_normal.png") == 512
        and vw.EXPECTED_TEX_DIMS.get("vn_baoloc_pass_signs_albedo.jpg") == 1024
        and vw.EXPECTED_TEX_DIMS.get("vn_baoloc_mossy_bark_albedo.jpg") == 256
        and vw.EXPECTED_TEX_DIMS.get("vn_baoloc_mossy_bark_normal.png") == 256
        and len(vw.EXPECTED_GLBS) == 254
        and len(s20_glbs) == 5
        and len(s21_glbs) == 11
        and len(s22_glbs) == 4
        and len(s23_glbs) == 4
        and len(s24_glbs) == 6,
        f"tex={len(vw.EXPECTED_TEX_DIMS)} glbs={len(vw.EXPECTED_GLBS)} s20={len(s20_glbs)} s21={len(s21_glbs)} s22={len(s22_glbs)} s23={len(s23_glbs)} s24={len(s24_glbs)}",
    )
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

    # 5.5. static_audit.py ADR-0008 Rev 6.2/6.3 Belt 2-3 Depth, Verticality & Riverbank Unit Tests
    # 5.5e. [REV62_BELT23]: FAIL when a 2.0 km sector has sparse Belt 2-3 density (< 35/km)
    b23_errs_sparse = []
    sa._check_rev62_belt23_depth(
        {
            "sector_id": "seg_test_sparse",
            "seam_audit_version": 2,
            "total_length_m": 2000.0,
            "buildings": [{"asset_type": "kit_vn_belt3_kcn_industrial_cluster"} for _ in range(30)],
            "foliage": [{"asset_type": "forest_vn_hill_grove"} for _ in range(20)],
            "landuse_zones": [{"kind": "urban"} for _ in range(12)],
        },
        "test_belt23_sparse.json",
        b23_errs_sparse,
    )
    check(
        "Static Audit Rev 6.2 Belt 2-3: FAIL when 2.0 km sector has sparse Belt 2-3 density (50 < 70) ([REV62_BELT23])",
        any("[REV62_BELT23]" in e and "sparse" in e.lower() for e in b23_errs_sparse),
        str(b23_errs_sparse),
    )

    # 5.5f. [REV62_BELT23]: FAIL when a 2.0 km sector has too few landuse_zones (< max(6, int(km * 5)) = 10)
    b23_errs_lu = []
    sa._check_rev62_belt23_depth(
        {
            "sector_id": "seg_test_low_lu",
            "seam_audit_version": 2,
            "total_length_m": 2000.0,
            "buildings": [{"asset_type": "kit_vn_belt2_neighborhood_block"} for _ in range(45)],
            "foliage": [{"asset_type": "forest_vn_hill_grove"} for _ in range(35)],
            "landuse_zones": [{"kind": "urban"} for _ in range(5)],
        },
        "test_belt23_lu.json",
        b23_errs_lu,
    )
    check(
        "Static Audit Rev 6.2 Belt 2-3: FAIL when 2.0 km sector has insufficient landuse_zones (5 < 10) ([REV62_BELT23])",
        any("[REV62_BELT23]" in e and "landuse_zones" in e for e in b23_errs_lu),
        str(b23_errs_lu),
    )

    # 5.5g. [REV62_BELT23]: PASS when dense Belt 2-3 clusters + Rev 6.3 verticality clusters + groves + landuse_zones
    b23_errs_ok = []
    b23_stats = sa._check_rev62_belt23_depth(
        {
            "sector_id": "seg_test_dense",
            "seam_audit_version": 2,
            "total_length_m": 2000.0,
            "buildings": (
                [{"asset_type": "kit_vn_belt2_neighborhood_block"} for _ in range(18)]
                + [{"asset_type": "kit_vn_belt3_cluster_urban"} for _ in range(12)]
                + [{"asset_type": "kit_vn_corrugated_lot_fence"} for _ in range(6)]
                + [{"asset_type": "kit_vn_aggregate_yard_fence"} for _ in range(4)]
                + [{"asset_type": "kit_vn_midrise_cluster_6f"} for _ in range(3)]
                + [{"asset_type": "kit_vn_skyline_cluster_15f"} for _ in range(2)]
                + [{"asset_type": "kit_vn_kcn_vertical_silhouette"} for _ in range(2)]
            ),
            "foliage": (
                [{"asset_type": "forest_vn_hill_grove"} for _ in range(15)]
                + [{"asset_type": "forest_vn_bamboo_grove"} for _ in range(12)]
                + [{"asset_type": "kit_vn_riverbank_treeline_grove"} for _ in range(6)]
            ),
            "landuse_zones": [{"kind": "green"} for _ in range(12)],
        },
        "test_belt23_ok.json",
        b23_errs_ok,
    )
    check(
        "Static Audit Rev 6.3 Belt 2-3: PASS when Belt 2-3 + Rev 6.3 verticality clusters (80 >= 70) + 12 landuse_zones",
        len(b23_errs_ok) == 0 and b23_stats.get("total_depth") == 80 and b23_stats.get("bldg_depth") == 47 and b23_stats.get("landuse_zones") == 12,
        f"errs={b23_errs_ok} stats={b23_stats}",
    )

    # 5.5g2. [REV63_VERTICALITY]: FAIL when < 4 verticality clusters, PASS when >= 4
    v63_errs_low = []
    v63_cnt_low = sa._check_rev63_verticality(
        {
            "sector_id": "seg_test_flat",
            "buildings": [
                {"asset_type": "kit_vn_midrise_cluster_6f"},
                {"asset_type": "kit_vn_skyline_cluster_15f"},
                {"asset_type": "kit_vn_townhouse_a"},
            ],
        },
        "test_vert_low.json",
        v63_errs_low,
    )
    v63_errs_ok = []
    v63_cnt_ok = sa._check_rev63_verticality(
        {
            "sector_id": "seg_test_vert_ok",
            "buildings": [
                {"asset_type": "kit_vn_midrise_cluster_6f"},
                {"asset_type": "kit_vn_skyline_cluster_15f"},
                {"asset_type": "kit_vn_kcn_vertical_silhouette"},
                {"asset_type": "kit_vn_highrise_tower"},
                {"asset_type": "kit_vn_highrise_bienhoa_grey"},
            ],
        },
        "test_vert_ok.json",
        v63_errs_ok,
    )
    check(
        "Static Audit Rev 6.3 Verticality: FAIL on <4 clusters (2) & PASS on >=4 clusters (5) ([REV63_VERTICALITY])",
        v63_cnt_low == 2
        and any("[REV63_VERTICALITY]" in e for e in v63_errs_low)
        and v63_cnt_ok == 5
        and len(v63_errs_ok) == 0,
        f"low={v63_cnt_low}/{v63_errs_low} ok={v63_cnt_ok}/{v63_errs_ok}",
    )

    # 5.5g3. [REV63_RIVERBANK]: FAIL on missing/invalid bank_style or <4 reeds/hyacinth; PASS on valid bank_style + >=4 reeds or no rivers
    rb_errs_bad = []
    sa._check_rev63_riverbank(
        {
            "sector_id": "seg_test_riv_bad",
            "river_polygons": [
                {"id": "riv_untagged", "points_xz": [[0, 0], [10, 0], [10, 10]]},
                {"id": "riv_bad_style", "bank_style": "lava_wall", "points_xz": [[0, 0], [10, 0], [10, 10]]},
            ],
            "foliage": [
                {"asset_type": "foliage_vn_river_reeds_clump"},
                {"asset_type": "foliage_vn_water_hyacinth_patch"},
            ],
        },
        "test_riv_bad.json",
        rb_errs_bad,
    )
    rb_errs_ok = []
    rb_stats_ok = sa._check_rev63_riverbank(
        {
            "sector_id": "seg_test_riv_ok",
            "river_polygons": [
                {"id": "riv_natural", "bank_style": "mossy_rip_rap", "points_xz": [[0, 0], [10, 0], [10, 10]]},
                {"id": "riv_quay", "bank_style": "concrete_seawall", "points_xz": [[0, 0], [10, 0], [10, 10]]},
                {"id": "riv_open", "bank_style": "none", "points_xz": [[0, 0], [10, 0], [10, 10]]},
            ],
            "foliage": [
                {"asset_type": "foliage_vn_river_reeds_clump"},
                {"asset_type": "foliage_vn_river_reeds_clump"},
                {"asset_type": "foliage_vn_water_hyacinth_patch"},
                {"asset_type": "foliage_vn_water_hyacinth_patch"},
            ],
        },
        "test_riv_ok.json",
        rb_errs_ok,
    )
    rb_errs_empty = []
    sa._check_rev63_riverbank({"sector_id": "seg_test_no_riv", "river_polygons": []}, "test_no_riv.json", rb_errs_empty)
    check(
        "Static Audit Rev 6.3 Riverbank: FAIL missing/invalid bank_style & <4 reeds; PASS valid styles + >=4 reeds & empty rivers ([REV63_RIVERBANK])",
        len(rb_errs_bad) == 3
        and all("[REV63_RIVERBANK]" in e for e in rb_errs_bad)
        and len(rb_errs_ok) == 0
        and rb_stats_ok.get("reeds_count") == 4
        and len(rb_errs_empty) == 0,
        f"bad={rb_errs_bad} ok={rb_errs_ok} stats={rb_stats_ok} empty={rb_errs_empty}",
    )

    # 5.6. ADR-0008 Rev 6.4/6.5 Hard CI Gates Unit Tests ([REV64_PBR_NORMAL], [REV64_VEHICLE_QUALITY], [THIN_FACADE], [SSOT_BUDGET])
    # 5.6a. verify_world_vn_assets.py [REV64_PBR_NORMAL] static normal map mean_slope & HQ import
    if vw.Image is not None:
        with tempfile.TemporaryDirectory() as tmp_nrm:
            flat_im = vw.Image.new("RGB", (16, 16), (128, 128, 255))
            noisy_im = vw.Image.new("RGB", (16, 16), (180, 180, 220))
            for fn in vw.REV64_ARCH_NORMAL_MAPS:
                flat_im.save(os.path.join(tmp_nrm, fn))
                open(os.path.join(tmp_nrm, fn + ".import"), "w", encoding="utf-8").write("compress/high_quality=true\n")
            flat_im.save(os.path.join(tmp_nrm, "vn_detail_micro_normal.png"))
            open(os.path.join(tmp_nrm, "vn_detail_micro_normal.png.import"), "w", encoding="utf-8").write("compress/high_quality=true\n")

            n_errs_ok = []
            vw.verify_rev64_normal_maps(tmp_nrm, n_errs_ok)
            check(
                "World VN Verifier (Rev 6.4/6.5): PASS clean normal maps (slope<=0.08/0.05) + HQ .import",
                len(n_errs_ok) == 0,
                str(n_errs_ok),
            )

            noisy_im.save(os.path.join(tmp_nrm, "vn_facades_res_normal.png"))
            noisy_im.save(os.path.join(tmp_nrm, "vn_detail_micro_normal.png"))
            open(os.path.join(tmp_nrm, "vn_facades_com_normal.png.import"), "w", encoding="utf-8").write("compress/high_quality=false\n")
            n_errs_bad = []
            vw.verify_rev64_normal_maps(tmp_nrm, n_errs_bad)
            check(
                "World VN Verifier (Rev 6.4/6.5): FAIL noisy arch/micro normal slope & high_quality=false ([REV64_PBR_NORMAL])",
                len(n_errs_bad) == 3 and all("[REV64_PBR_NORMAL]" in e for e in n_errs_bad),
                str(n_errs_bad),
            )

    # 5.6b. verify_world_vn_assets.py [REV64_VEHICLE_QUALITY] Base traffic & machinery GLBs
    with tempfile.TemporaryDirectory() as tmp_veh:
        good_fp = os.path.join(tmp_veh, "traffic_vn_sedan.glb")
        open(good_fp + ".import", "w", encoding="utf-8").write("meshes/generate_lods=true\n")
        g_ok, b_ok = _make_synthetic_traffic_gltf(tri_count=4800)
        v_errs_ok = []
        vw.verify_rev64_traffic_glb(
            g_ok, b_ok, good_fp, "traffic_vn_sedan.glb",
            vw.EXPECTED_TRAFFIC_GLBS["traffic_vn_sedan.glb"], v_errs_ok, pre_import_mode=False,
        )
        check(
            "World VN Verifier (Rev 6.4/6.6): PASS valid Smooth LOD0 traffic GLB (4800 tris, Body+Wheels, glossy paint, LODs)",
            len(v_errs_ok) == 0,
            str(v_errs_ok),
        )

        bad_fp = os.path.join(tmp_veh, "traffic_vn_bad.glb")
        open(bad_fp + ".import", "w", encoding="utf-8").write("meshes/generate_lods=false\n")
        g_bad, b_bad = _make_synthetic_traffic_gltf(
            tri_count=400, node_names=["Body", "Wheel_FL"], paint_rough=0.80,
            glass_rough=0.45, rubber_rough=0.40, extra_mat_name="mat_km02_industrial",
        )
        v_errs_bad = []
        vw.verify_rev64_traffic_glb(
            g_bad, b_bad, bad_fp, "traffic_vn_sedan.glb",
            vw.EXPECTED_TRAFFIC_GLBS["traffic_vn_sedan.glb"], v_errs_bad, pre_import_mode=False,
        )
        check(
            "World VN Verifier (Rev 6.4): FAIL boxy traffic GLB (400 tris, missing wheels, wall atlas, bad PBR, LODs=false)",
            len(v_errs_bad) >= 6 and all("[REV64_VEHICLE_QUALITY]" in e for e in v_errs_bad),
            str(v_errs_bad),
        )

        m_errs_bad = []
        vw.verify_rev64_machinery_glb(
            {"materials": [{"name": "mat_km03_port_logistics"}], "meshes": [{"primitives": [{"attributes": {"COLOR_0": 0}}]}]},
            bad_fp, "props/prop_vn_reach_stacker_port.glb",
            {"rev64_machinery": True, "rev64_pure_machinery": True}, m_errs_bad, pre_import_mode=False,
        )
        check(
            "World VN Verifier (Rev 6.4): FAIL pure machinery GLB with wall atlas & meshes/generate_lods=false",
            len(m_errs_bad) >= 2 and all("[REV64_VEHICLE_QUALITY]" in e for e in m_errs_bad),
            str(m_errs_bad),
        )

    # 5.6c. static_audit.py [THIN_FACADE], [REV64_PBR_NORMAL], [REV64_VEHICLE_QUALITY] & [SSOT_BUDGET]
    with tempfile.TemporaryDirectory() as tmp_r64:
        # [THIN_FACADE]: Main.gd > 400 L -> FAIL; <= 400 L -> PASS
        os.makedirs(os.path.join(tmp_r64, "scenes"), exist_ok=True)
        open(os.path.join(tmp_r64, "scenes", "Main.gd"), "w", encoding="utf-8").write("extends Node\n" + "# x\n" * 410)
        tf_errs_bad = []
        sa._check_thin_facades(tf_errs_bad, repo_root=tmp_r64)
        open(os.path.join(tmp_r64, "scenes", "Main.gd"), "w", encoding="utf-8").write("extends Node\n" + "# x\n" * 350)
        tf_errs_ok = []
        sa._check_thin_facades(tf_errs_ok, repo_root=tmp_r64)
        check(
            "Static Audit (Rev 6.4): FAIL Main.gd > 400 L & PASS Main.gd <= 400 L ([THIN_FACADE])",
            any("[THIN_FACADE]" in e for e in tf_errs_bad) and len(tf_errs_ok) == 0,
            f"bad={tf_errs_bad} ok={tf_errs_ok}",
        )

        # [REV64_PBR_NORMAL]: HQ normal import + SectorAssetBatcher UV2 + derive_normal_from_albedo strength <= 1.0
        os.makedirs(os.path.join(tmp_r64, "assets", "world_vn", "textures"), exist_ok=True)
        os.makedirs(os.path.join(tmp_r64, "world", "map"), exist_ok=True)
        os.makedirs(os.path.join(tmp_r64, "tools", "blender", "world_vn"), exist_ok=True)
        open(os.path.join(tmp_r64, "assets", "world_vn", "textures", "vn_facades_res_normal.png.import"), "w", encoding="utf-8").write("compress/high_quality=false\n")
        open(os.path.join(tmp_r64, "world", "map", "SectorAssetBatcher.gd"), "w", encoding="utf-8").write("extends RefCounted\nfunc apply_shared_detail_normal(): pass\n")
        open(os.path.join(tmp_r64, "tools", "blender", "world_vn", "compile_km02_pbr_textures.py"), "w", encoding="utf-8").write("derive_normal_from_albedo(src, 512, strength=2.5)\n")
        pbr_errs_bad = []
        sa._check_rev64_pbr_normal_gate(pbr_errs_bad, repo_root=tmp_r64)

        open(os.path.join(tmp_r64, "assets", "world_vn", "textures", "vn_facades_res_normal.png.import"), "w", encoding="utf-8").write("compress/high_quality=true\n")
        open(os.path.join(tmp_r64, "world", "map", "SectorAssetBatcher.gd"), "w", encoding="utf-8").write("extends RefCounted\nvar ok = Mesh.ARRAY_FORMAT_TEX_UV2\n")
        open(os.path.join(tmp_r64, "tools", "blender", "world_vn", "compile_km02_pbr_textures.py"), "w", encoding="utf-8").write("# derive_normal_from_albedo(src, 512, strength=2.5)\nderive_normal_from_albedo(src, 512, strength=0.75)\n")
        pbr_errs_ok = []
        sa._check_rev64_pbr_normal_gate(pbr_errs_ok, repo_root=tmp_r64)
        check(
            "Static Audit (Rev 6.4): FAIL bad normal import/UV2/raw strength>1.0 & PASS compliant ([REV64_PBR_NORMAL])",
            len(pbr_errs_bad) == 3 and all("[REV64_PBR_NORMAL]" in e for e in pbr_errs_bad) and len(pbr_errs_ok) == 0,
            f"bad={pbr_errs_bad} ok={pbr_errs_ok}",
        )

        # [REV64_VEHICLE_QUALITY]: 7 Base Traffic GLBs + .import LODs + base_props.json registration
        t_dir = os.path.join(tmp_r64, "assets", "models", "traffic")
        os.makedirs(t_dir, exist_ok=True)
        os.makedirs(os.path.join(tmp_r64, "data", "world_catalogs"), exist_ok=True)
        open(os.path.join(tmp_r64, "data", "world_catalogs", "base_props.json"), "w", encoding="utf-8").write(json.dumps({"asset_catalog": {}}))
        open(os.path.join(t_dir, "traffic_vn_sedan.glb.import"), "w", encoding="utf-8").write("meshes/generate_lods=false\n")
        veh_errs_bad = []
        sa._check_rev64_vehicle_quality_gate(veh_errs_bad, repo_root=tmp_r64)

        acat_ok = {}
        for fn in sa.REV64_REQUIRED_TRAFFIC_GLBS:
            open(os.path.join(t_dir, fn), "wb").write(b"glTF\x02\x00\x00\x00")
            open(os.path.join(t_dir, fn + ".import"), "w", encoding="utf-8").write("meshes/generate_lods=true\n")
            acat_ok[fn[:-4]] = f"res://assets/models/traffic/{fn}"
        open(os.path.join(tmp_r64, "data", "world_catalogs", "base_props.json"), "w", encoding="utf-8").write(json.dumps({"asset_catalog": acat_ok}))
        veh_errs_ok = []
        sa._check_rev64_vehicle_quality_gate(veh_errs_ok, repo_root=tmp_r64)
        check(
            "Static Audit (Rev 6.4): FAIL missing traffic GLBs/LODs/base_props & PASS full 7-model contract ([REV64_VEHICLE_QUALITY])",
            len(veh_errs_bad) >= 8 and all("[REV64_VEHICLE_QUALITY]" in e for e in veh_errs_bad) and len(veh_errs_ok) == 0,
            f"bad={len(veh_errs_bad)} ok={veh_errs_ok}",
        )

        # [SSOT_BUDGET]: Non-blocking proactive archive warnings (>14KB Tier-1, >22KB BUG_LEDGER, >30KB SPRINT_BOARD)
        os.makedirs(os.path.join(tmp_r64, "docs", "studio"), exist_ok=True)
        open(os.path.join(tmp_r64, "docs", "studio", "PROJECT_STATE.md"), "w", encoding="utf-8").write("a" * 15000)
        open(os.path.join(tmp_r64, "docs", "studio", "BUG_LEDGER.md"), "w", encoding="utf-8").write("b" * 23000)
        open(os.path.join(tmp_r64, "docs", "studio", "SPRINT_BOARD.md"), "w", encoding="utf-8").write("c" * 31000)
        ssot_errs, ssot_warns = [], []
        sa._check_context_freshness("", ssot_errs, warnings=ssot_warns, repo_root=tmp_r64)
        check(
            "Static Audit (Rev 6.4): WARN [SSOT_BUDGET] non-blocking on >14KB/>22KB/>30KB SSOT docs (0 errors)",
            len(ssot_errs) == 0 and len(ssot_warns) == 3 and all("[SSOT_BUDGET]" in w for w in ssot_warns),
            f"errs={ssot_errs} warns={ssot_warns}",
        )

    # 5.6d. run_tests.py smart impact mapping for assets/models/traffic/, scenes/main/ & v0.2.18 Rev 6.5 suite
    rt = _load_run_tests()
    avail = rt.get_available_suites(REPO_ROOT)
    sel_t, _ = rt.map_changed_files_to_suites(["assets/models/traffic/traffic_vn_sedan.glb"], avail, REPO_ROOT)
    sel_m, _ = rt.map_changed_files_to_suites(["scenes/main/MainWorldSession.gd"], avail, REPO_ROOT)
    sel_r65_map, _ = rt.map_changed_files_to_suites(["world/map/SectorAssetSanitizer.gd"], avail, REPO_ROOT)
    sel_r65_env, _ = rt.map_changed_files_to_suites(["world/env/EnvSkyPresets.gd"], avail, REPO_ROOT)
    sel_r65_sh, _ = rt.map_changed_files_to_suites(["shaders/vn_foliage_mobile.gdshader"], avail, REPO_ROOT)
    check(
        "CI Runner (Rev 6.4): 31st suite test_v0215_rev64_pbr_vehicles.gd registered & impact-mapped for traffic/ and scenes/main/",
        len(avail["all"]) >= 31
        and "tests/domains/test_v0215_rev64_pbr_vehicles.gd" in sel_t
        and "tests/domains/test_v0215_rev64_pbr_vehicles.gd" in sel_m,
        f"total={len(avail['all'])} in_t={'tests/domains/test_v0215_rev64_pbr_vehicles.gd' in sel_t} in_m={'tests/domains/test_v0215_rev64_pbr_vehicles.gd' in sel_m}",
    )
    check(
        "CI Runner (Rev 6.5): 34th+35th suites registered & impact-mapped for map/env/shader",
        len(avail["all"]) >= 35
        and "tests/domains/test_v0218_engine_realism_rev65.gd" in sel_r65_map
        and "tests/domains/test_v0218_engine_realism_rev65.gd" in sel_r65_env
        and "tests/domains/test_v0218_engine_realism_rev65.gd" in sel_r65_sh
        and "tests/domains/test_seg03_km03_dabachong.gd" in avail["all"],
        f"total={len(avail['all'])} map={'tests/domains/test_v0218_engine_realism_rev65.gd' in sel_r65_map} env={'tests/domains/test_v0218_engine_realism_rev65.gd' in sel_r65_env} sh={'tests/domains/test_v0218_engine_realism_rev65.gd' in sel_r65_sh}",
    )
    sel_v220_sh, _ = rt.map_changed_files_to_suites(["shaders/vn_granite_triplanar.gdshader"], avail, REPO_ROOT)
    sel_v220_pl, _ = rt.map_changed_files_to_suites(["world/map/BuildingPlinthMesher.gd"], avail, REPO_ROOT)
    sel_v220_s3, _ = rt.map_changed_files_to_suites(["tools/map_pipeline/seg_03_ql20/build_seg03_km03.py"], avail, REPO_ROOT)
    sel_v220_db, _ = rt.map_changed_files_to_suites(["tools/blender/world_vn/build_seg03_km03_dabachong_kit.py"], avail, REPO_ROOT)
    s36 = "tests/domains/test_v0220_dabachong_geology_overhaul.gd"
    check(
        "CI Runner (v0.2.20): 36th suite test_v0220_dabachong_geology_overhaul.gd registered & impact-mapped for granite shader/map/seg_03_ql20/dabachong",
        len(avail["all"]) >= 36
        and s36 in avail["all"]
        and s36 in sel_v220_sh
        and s36 in sel_r65_map
        and s36 in sel_v220_pl
        and s36 in sel_v220_s3
        and s36 in sel_v220_db,
        f"total={len(avail['all'])} sh={s36 in sel_v220_sh} san={s36 in sel_r65_map} pl={s36 in sel_v220_pl} s3={s36 in sel_v220_s3} db={s36 in sel_v220_db}",
    )
    sel_v221_s4, _ = rt.map_changed_files_to_suites(["tools/map_pipeline/seg_04_tanphu/build_seg04_km01.py"], avail, REPO_ROOT)
    sel_v221_kit, _ = rt.map_changed_files_to_suites(["tools/blender/world_vn/build_seg04_km01_tanphu_kit.py"], avail, REPO_ROOT)
    s37 = "tests/domains/test_seg04_km01_tanphu.gd"
    check(
        "CI Runner (v0.2.21): 37th suite test_seg04_km01_tanphu.gd registered & impact-mapped for map/seg_04_tanphu/tanphu",
        len(avail["all"]) >= 37
        and s37 in avail["all"]
        and s37 in sel_r65_map
        and s37 in sel_v221_s4
        and s37 in sel_v221_kit,
        f"total={len(avail['all'])} map={s37 in sel_r65_map} s4={s37 in sel_v221_s4} kit={s37 in sel_v221_kit}",
    )
    sel_v222_s4, _ = rt.map_changed_files_to_suites(["tools/map_pipeline/seg_04_tanphu/build_seg04_km02.py"], avail, REPO_ROOT)
    sel_v222_kit, _ = rt.map_changed_files_to_suites(["tools/blender/world_vn/build_seg04_km02_madagui_kit.py"], avail, REPO_ROOT)
    s38 = "tests/domains/test_seg04_km02_madagui.gd"
    check(
        "CI Runner (v0.2.22): 38th suite test_seg04_km02_madagui.gd registered & impact-mapped for map/seg_04_tanphu/madagui",
        len(avail["all"]) >= 38
        and s38 in avail["all"]
        and s38 in sel_r65_map
        and s38 in sel_v222_s4
        and s38 in sel_v222_kit,
        f"total={len(avail['all'])} map={s38 in sel_r65_map} s4={s38 in sel_v222_s4} kit={s38 in sel_v222_kit}",
    )
    sel_v223_sh, _ = rt.map_changed_files_to_suites(["shaders/vn_arch_weathered_mobile.gdshader"], avail, REPO_ROOT)
    sel_v223_gp, _ = rt.map_changed_files_to_suites(["gameplay/vehicle/BusCockpitLookDev.gd"], avail, REPO_ROOT)
    sel_v223_rd, _ = rt.map_changed_files_to_suites(["world/road/RoadMaterialsFactory.gd"], avail, REPO_ROOT)
    s39 = "tests/domains/test_v0223_graphics_overhaul_rev66.gd"
    check(
        "CI Runner (v0.2.23): 39th suite test_v0223_graphics_overhaul_rev66.gd registered & impact-mapped for map/env/shader/gameplay/road",
        len(avail["all"]) >= 39
        and s39 in avail["all"]
        and s39 in sel_r65_map
        and s39 in sel_r65_env
        and s39 in sel_v223_sh
        and s39 in sel_v223_gp
        and s39 in sel_v223_rd,
        f"total={len(avail['all'])} map={s39 in sel_r65_map} env={s39 in sel_r65_env} sh={s39 in sel_v223_sh} gp={s39 in sel_v223_gp} rd={s39 in sel_v223_rd}",
    )
    sel_v224_s4, _ = rt.map_changed_files_to_suites(["tools/map_pipeline/seg_04_tanphu/build_seg04_km03.py"], avail, REPO_ROOT)
    sel_v224_kit, _ = rt.map_changed_files_to_suites(["tools/blender/world_vn/build_seg04_km03_deochuoi_kit.py"], avail, REPO_ROOT)
    s40 = "tests/domains/test_seg04_km03_deochuoi.gd"
    check(
        "CI Runner (v0.2.24): 40th suite test_seg04_km03_deochuoi.gd registered & impact-mapped for map/env/seg_04_tanphu/deochuoi",
        len(avail["all"]) >= 40
        and s40 in avail["all"]
        and s40 in sel_r65_map
        and s40 in sel_r65_env
        and s40 in sel_v224_s4
        and s40 in sel_v224_kit,
        f"total={len(avail['all'])} map={s40 in sel_r65_map} env={s40 in sel_r65_env} s4={s40 in sel_v224_s4} kit={s40 in sel_v224_kit}",
    )
    sel_v225_ov, _ = rt.map_changed_files_to_suites(["tools/map_pipeline/v0225_seg01_02_rev66_overhaul.py"], avail, REPO_ROOT)
    sel_v225_kit, _ = rt.map_changed_files_to_suites(["tools/blender/world_vn/build_v0225_stage21_urban_kcn_kit.py"], avail, REPO_ROOT)
    sel_v225_sh, _ = rt.map_changed_files_to_suites(["shaders/vn_terrain_splat_4l.gdshader"], avail, REPO_ROOT)
    sel_v225_hz, _ = rt.map_changed_files_to_suites(["shaders/vn_horizon_25d.gdshader"], avail, REPO_ROOT)
    sel_v225_rb, _ = rt.map_changed_files_to_suites(["world/map/RiverBridgeBuilder.gd"], avail, REPO_ROOT)
    s41 = "tests/domains/test_v0225_seg01_02_rev66_overhaul.gd"
    check(
        "CI Runner (v0.2.25): 41st suite test_v0225_seg01_02_rev66_overhaul.gd registered & impact-mapped for map/seg_01-02b/v0225/stage21/shaders/bridge",
        len(avail["all"]) >= 41
        and s41 in avail["all"]
        and s41 in sel_r65_map
        and s41 in sel_v225_ov
        and s41 in sel_v225_kit
        and s41 in sel_v225_sh
        and s41 in sel_v225_hz
        and s41 in sel_v225_rb,
        f"total={len(avail['all'])} map={s41 in sel_r65_map} ov={s41 in sel_v225_ov} kit={s41 in sel_v225_kit} sh={s41 in sel_v225_sh} hz={s41 in sel_v225_hz} rb={s41 in sel_v225_rb}",
    )
    sel_v227_ov, _ = rt.map_changed_files_to_suites(["tools/map_pipeline/v0227_sa01_03_overhaul.py"], avail, REPO_ROOT)
    sel_v227_sp, _ = rt.map_changed_files_to_suites(["tools/map_pipeline/corridor_kit/spatial_solver.py"], avail, REPO_ROOT)
    sel_v227_kit, _ = rt.map_changed_files_to_suites(["tools/blender/world_vn/build_v0227_belt23_depth_kit.py"], avail, REPO_ROOT)
    s42 = "tests/domains/test_v0227_sa01_03_depth_overhaul.gd"
    s43 = "tests/domains/test_seg05_km01_baoloc_foot.gd"
    s44 = "tests/domains/test_mobile_only_and_ui_matrix.gd"
    check(
        "CI Runner (v0.2.28): 43rd suite test_seg05_km01_baoloc_foot.gd & 42nd suite registered & impact-mapped for map/env/v0227/spatial_solver/belt23",
        len(avail["all"]) >= 44
        and s42 in avail["all"]
        and s43 in avail["all"]
        and s44 in avail["all"]
        and s42 in sel_r65_map
        and s43 in sel_r65_map
        and s42 in sel_r65_env
        and s42 in sel_v227_ov
        and s42 in sel_v227_sp
        and s42 in sel_v227_kit,
        f"total={len(avail['all'])} s42={s42 in avail['all']} s43={s43 in avail['all']} map={s43 in sel_r65_map} env={s42 in sel_r65_env} ov={s42 in sel_v227_ov} sp={s42 in sel_v227_sp} kit={s42 in sel_v227_kit}",
    )

    # 5.6b. v0.2.27 [REV67_ZERO_FLOAT_CLIP] Static Audit Synthetic PASS/FAIL Gate Test
    syn_dem = {
        "nx": 2, "nz": 2,
        "bbox_xz": {"x_min": -100.0, "x_max": 100.0, "z_min": -100.0, "z_max": 100.0},
        "rows_s_to_n": [[0.0, 0.0], [0.0, 0.0]],
    }
    syn_bad_sd = {
        "v0227_spatial_verified": True,
        "dem_heightfield": syn_dem,
        "buildings": [{"asset_type": "kit_vn_townhouse_a", "pos": [0.0, 0.0, 0.0], "yaw_rad": 0.0}],
        "props": [{"asset_type": "prop_vn_billboard_truss", "pos": [0.5, 0.0, 0.5], "yaw_rad": 0.0}],
    }
    syn_ok_sd = {
        "v0227_spatial_verified": True,
        "dem_heightfield": syn_dem,
        "buildings": [{"asset_type": "kit_vn_townhouse_a", "pos": [0.0, 0.0, 0.0], "yaw_rad": 0.0}],
        "props": [{"asset_type": "prop_vn_billboard_truss", "pos": [25.0, 0.0, 25.0], "yaw_rad": 0.0}],
    }
    r67_bad_errs: list[str] = []
    r67_ok_errs: list[str] = []
    sa._check_rev67_zero_float_clip(syn_bad_sd, "synthetic_bad.json", REPO_ROOT, r67_bad_errs)
    sa._check_rev67_zero_float_clip(syn_ok_sd, "synthetic_ok.json", REPO_ROOT, r67_ok_errs)
    check(
        "Static Audit (v0.2.27): [REV67_ZERO_FLOAT_CLIP] FAILS billboard-vs-building clip & PASSES clean spacing",
        any("[REV67_ZERO_FLOAT_CLIP]" in e for e in r67_bad_errs) and len(r67_ok_errs) == 0,
        f"bad={r67_bad_errs} ok={r67_ok_errs}",
    )

    # 5.7. ADR-0008 Rev 6.6 Rule Consistency Gate & Permanent DLC Builder Unit Tests
    with tempfile.TemporaryDirectory() as tmp_rc:
        def _seed_clean_governance_sandbox(root_dir: str) -> None:
            os.makedirs(os.path.join(root_dir, "core"), exist_ok=True)
            os.makedirs(os.path.join(root_dir, "docs", "studio", "contracts"), exist_ok=True)
            os.makedirs(os.path.join(root_dir, ".agents", "plugins", "bsvn-studio", "rules"), exist_ok=True)
            os.makedirs(os.path.join(root_dir, ".agents", "plugins", "bsvn-studio", "hooks"), exist_ok=True)
            os.makedirs(os.path.join(root_dir, ".agents", "plugins", "bsvn-studio", "agents"), exist_ok=True)
            os.makedirs(os.path.join(root_dir, ".agents", "plugins", "bsvn-studio", "skills", "vietnam-map-production"), exist_ok=True)
            os.makedirs(os.path.join(root_dir, "tools", "pipeline"), exist_ok=True)
            open(os.path.join(root_dir, "core", "GameConstants.gd"), "w", encoding="utf-8").write(
                'extends Node\n'
                'const TARGET_ENGINE_VERSION: String = "4.7.2"\n'
                'const MAP_STANDARD_REV: String = "6.6"\n'
                'const MAX_DRAW_CALLS_MOBILE: int = 350\n'
                'const TARGET_DRAW_CALLS_SEG01_MEDIUM: int = 305\n'
                'const MAX_PRIMITIVES_1P_WORLD_V2: int = 360000\n'
                'const TARGET_PRIMITIVES_1P_SEG01_MEDIUM: int = 335000\n'
                'const MAX_VRAM_720P_WORLD_V2_MB: float = 300.0\n'
                'const TARGET_VRAM_720P_MEDIUM_MB: float = 260.0\n'
            )
            open(os.path.join(root_dir, "docs", "studio", "MAP_PRODUCTION_STANDARD.md"), "w", encoding="utf-8").write(
                "# Map Production Standard (ADR-0008 Rev 6.6)\n"
                "Medium <= 305 DC / <= 335k Prims / <= 260 MB soft (<= 300 MB hard).\n"
            )
            open(os.path.join(root_dir, "AGENTS.md"), "w", encoding="utf-8").write(
                "# Workspace Rules (ADR-0008 Rev 6.6)\n"
                "- Historical layers (Rev 6.1-6.5) and rules introduced in ADR-0008 Rev 6.4 remain active.\n"
                "- Archived v0.2.x notes live in docs/studio/ARCHIVE/.\n"
                "- Budgets: <= 305 DC / <= 335k Prims (<= 360k hard) / <= 260 MB soft (<= 300 MB hard).\n"
            )
            open(os.path.join(root_dir, ".agents", "plugins", "bsvn-studio", "rules", "AGENTS.md"), "w", encoding="utf-8").write(
                "# Plugin Rules (ADR-0008 Rev 6.6)\n"
                "- Pointer-based concise rule index (< 2 KB).\n"
            )
            open(os.path.join(root_dir, ".agents", "plugins", "bsvn-studio", "hooks", "session_start.py"), "w", encoding="utf-8").write(
                'msg = "Fast-Boot (ADR-0007 + ADR-0008 Rev 6.6): <= 335k Prims, <= 260/300 MB VRAM."\n'
            )
            open(os.path.join(root_dir, ".agents", "plugins", "bsvn-studio", "agents", "qa-gameplay-tester.md"), "w", encoding="utf-8").write(
                "# QA Gameplay Tester\n"
                "Budgets: <= 305 DC, <= 335k Prims, <= 260 MB soft / <= 300 MB hard VRAM.\n"
            )
            open(os.path.join(root_dir, ".agents", "plugins", "bsvn-studio", "skills", "vietnam-map-production", "SKILL.md"), "w", encoding="utf-8").write(
                "---\ndescription: Vietnam Map SOP (ADR-0008 Rev 6.6).\n---\n"
                "# Vietnam Map SOP (ADR-0008 Rev 6.6)\n"
                "Rev 6.1-6.5 baseline + Rev 6.6 graphics.\n"
            )
            open(os.path.join(root_dir, "docs", "studio", "contracts", "ui_av.md"), "w", encoding="utf-8").write(
                "# UI & AV Contract (ADR-0008 Rev 6.6)\n"
                "- VRAM cap raised from 230 MB to 300 MB (superseded legacy pre-v0.2.23 cap).\n"
            )
            open(os.path.join(root_dir, "docs", "studio", "contracts", "world_routes.md"), "w", encoding="utf-8").write(
                "# World & Routes Contract (ADR-0008 Rev 6.6)\n"
                "- Active cap: <= 360k Prims, <= 300 MB VRAM.\n"
            )
            open(os.path.join(root_dir, "docs", "studio", "contracts", "dlc_store.md"), "w", encoding="utf-8").write(
                "# DLC & Store Contract\n> **ADRs:** ADR-0002, ADR-0006, ADR-0007, ADR-0008 Rev 6.6\n"
            )
            open(os.path.join(root_dir, "tools", "pipeline", "build_dlc_packs.py"), "w", encoding="utf-8").write(
                'DEFAULT_ORIGIN_SLUG = "Nguyen-Thong-Dev/BusSimulatorVietNam"\n'
                'rec = {"version": args.version}\n'
            )

        sb_clean = os.path.join(tmp_rc, "clean_rev66")
        _seed_clean_governance_sandbox(sb_clean)
        rc_errs_clean = []
        rc_stats = sa._check_rule_consistency_gate(rc_errs_clean, repo_root=sb_clean)
        check(
            "Rule Consistency Gate (Rev 6.6): PASS clean Rev 6.6 docs incl. historical (Rev 6.1-6.5) / introduced in Rev 6.4",
            len(rc_errs_clean) == 0 and rc_stats.get("map_standard_rev") == "6.6",
            f"errs={rc_errs_clean} stats={rc_stats}",
        )

        # Negative 1: Stale Rev 6.2 header, retired <= 230 MB VRAM & <= 330k Prims
        sb_drift = os.path.join(tmp_rc, "drift_rev62")
        _seed_clean_governance_sandbox(sb_drift)
        open(os.path.join(sb_drift, "docs", "studio", "contracts", "dlc_store.md"), "w", encoding="utf-8").write(
            "# DLC Contract\n> **ADRs:** ADR-0008 Rev 6.2\n"
        )
        open(os.path.join(sb_drift, ".agents", "plugins", "bsvn-studio", "agents", "qa-gameplay-tester.md"), "w", encoding="utf-8").write(
            "# QA Tester\nActive budget: <= 330k Prims, <= 230 MB VRAM.\n"
        )
        rc_errs_drift = []
        sa._check_rule_consistency_gate(rc_errs_drift, repo_root=sb_drift)
        check(
            "Rule Consistency Gate: FAIL stale ADR-0008 Rev 6.2 header, retired <= 230 MB VRAM & <= 330k Prims",
            any("ADR-0008 Rev 6.2" in e for e in rc_errs_drift)
            and any("230 MB" in e for e in rc_errs_drift)
            and any("330k" in e for e in rc_errs_drift)
            and all("[RULE_CONSISTENCY]" in e for e in rc_errs_drift),
            str(rc_errs_drift),
        )

        # Negative 2: Oversized rules/AGENTS.md (> 2048 B) & AGENTS.md (> 8192 B) & outdated MAP_PRODUCTION_STANDARD header
        sb_bloat = os.path.join(tmp_rc, "bloat_rules")
        _seed_clean_governance_sandbox(sb_bloat)
        open(os.path.join(sb_bloat, ".agents", "plugins", "bsvn-studio", "rules", "AGENTS.md"), "w", encoding="utf-8").write(
            "# Rules (ADR-0008 Rev 6.6)\n" + ("x" * 2200)
        )
        open(os.path.join(sb_bloat, "AGENTS.md"), "w", encoding="utf-8").write(
            "# Workspace Rules (ADR-0008 Rev 6.6)\n" + ("y" * 8400)
        )
        open(os.path.join(sb_bloat, "docs", "studio", "MAP_PRODUCTION_STANDARD.md"), "w", encoding="utf-8").write(
            "# Map Production Standard (ADR-0008 Rev 6.5)\n"
        )
        rc_errs_bloat = []
        sa._check_rule_consistency_gate(rc_errs_bloat, repo_root=sb_bloat)
        check(
            "Rule Consistency Gate: FAIL oversized rules/AGENTS.md (>2KB), AGENTS.md (>8KB) & stale MAP_PRODUCTION_STANDARD header",
            any("rules/AGENTS.md" in e and "2048" in e for e in rc_errs_bloat)
            and any("'AGENTS.md'" in e and "8192" in e for e in rc_errs_bloat)
            and any("MAP_PRODUCTION_STANDARD.md" in e for e in rc_errs_bloat),
            str(rc_errs_bloat),
        )

        # Negative 3: build_dlc_packs.py placeholder repo slug & hardcoded args.version or "0.1.0"
        sb_bad_dlc = os.path.join(tmp_rc, "bad_dlc_builder")
        _seed_clean_governance_sandbox(sb_bad_dlc)
        bad_slug = "BusSimulatorVietNam" + "/" + "BusSimulatorVietNam"
        open(os.path.join(sb_bad_dlc, "tools", "pipeline", "build_dlc_packs.py"), "w", encoding="utf-8").write(
            f'URL = "https://github.com/{bad_slug}/releases/download/v0.1.0/a.pck"\n'
            'ver = args.version or "0.1.0"\n'
        )
        rc_errs_dlc = []
        sa._check_rule_consistency_gate(rc_errs_dlc, repo_root=sb_bad_dlc)
        check(
            "Rule Consistency Gate: FAIL build_dlc_packs.py placeholder repo slug & hardcoded args.version or '0.1.0'",
            len(rc_errs_dlc) == 2 and all("[RULE_CONSISTENCY]" in e for e in rc_errs_dlc),
            str(rc_errs_dlc),
        )

        # 5.7b. build_dlc_packs.py version/slug/URL permanent fix tests
        sb_dlc = os.path.join(tmp_rc, "dlc_fix_sb")
        os.makedirs(os.path.join(sb_dlc, ".git"), exist_ok=True)
        open(os.path.join(sb_dlc, "project.godot"), "w", encoding="utf-8").write('[application]\nconfig/version="0.2.99"\n')
        open(os.path.join(sb_dlc, ".git", "config"), "w", encoding="utf-8").write(
            '[remote "origin"]\n\turl = git@github.com:Nguyen-Thong-Dev/BusSimulatorVietNam.git\n'
        )
        expected_live_ver = ""
        with open(os.path.join(REPO_ROOT, "project.godot"), "r", encoding="utf-8") as pgf:
            for pgl in pgf:
                s = pgl.strip()
                if s.startswith('config/version="') and s.endswith('"'):
                    expected_live_ver = s[len('config/version="'):-1]
                    break
        ver_live = dlc.read_project_version(REPO_ROOT)
        ver_sb = dlc.read_project_version(sb_dlc)
        ver_fallback = dlc.read_project_version(os.path.join(tmp_rc, "no_proj"))
        slug_live = dlc.read_git_origin_slug(REPO_ROOT)
        slug_ssh = dlc.read_git_origin_slug(sb_dlc)
        slug_fb = dlc.read_git_origin_slug(os.path.join(tmp_rc, "no_git"))
        check(
            "DLC Builder: read_project_version & read_git_origin_slug resolve project.godot, SSH/HTTPS & safe fallbacks",
            bool(expected_live_ver)
            and ver_live == expected_live_ver
            and ver_live != "0.1.0"
            and ver_sb == "0.2.99"
            and ver_fallback == "0.1.0"
            and slug_live == "Nguyen-Thong-Dev/BusSimulatorVietNam"
            and slug_ssh == "Nguyen-Thong-Dev/BusSimulatorVietNam"
            and slug_fb == "Nguyen-Thong-Dev/BusSimulatorVietNam",
            f"vers={ver_live}(exp={expected_live_ver})/{ver_sb}/{ver_fallback} slugs={slug_live}/{slug_ssh}/{slug_fb}",
        )

        man_p = os.path.join(sb_dlc, "dlc_manifest.json")
        fake_sha = "a" * 64
        # Initial manifest with stale v0.2.20 GitHub URL + custom CDN pack
        open(man_p, "w", encoding="utf-8").write(json.dumps({
            "schema_version": 1,
            "stage": "stage_a_market_test",
            "engine_version": "4.7.2",
            "base_version": "0.2.20",
            "asset_only": True,
            "max_pack_bytes": dlc.MAX_PACK_BYTES,
            "packs": [
                {
                    "id": "pack_rt01_saigon_dalat",
                    "kind": "route",
                    "version": "0.2.20",
                    "min_base_version": "0.2.20",
                    "bytes": 12345,
                    "sha256": fake_sha,
                    "url_stage_a": "https://github.com/Nguyen-Thong-Dev/BusSimulatorVietNam/releases/download/v0.2.20/pack_rt01_saigon_dalat.pck",
                    "url_stage_b": "",
                    "title_vi": "Tuyen 1",
                    "title_en": "Route 1",
                    "depends_on": [],
                },
                {
                    "id": "pack_fleet_cdn",
                    "kind": "fleet",
                    "version": "0.2.20",
                    "min_base_version": "0.2.20",
                    "bytes": 54321,
                    "sha256": fake_sha,
                    "url_stage_a": "https://cdn.bussimvn.example/packs/pack_fleet_cdn.pck",
                    "url_stage_b": "",
                    "title_vi": "Xe",
                    "title_en": "Fleet",
                    "depends_on": [],
                },
            ],
        }))
        updated_man = dlc.update_manifest_atomic(
            man_p,
            [
                {"id": "pack_rt01_saigon_dalat", "kind": "route", "version": "", "bytes": 22222, "sha256": fake_sha, "url_stage_a": None},
                {"id": "pack_fleet_cdn", "kind": "fleet", "version": "", "bytes": 33333, "sha256": fake_sha, "url_stage_a": None},
            ],
            repo_root=sb_dlc,
        )
        p_by_id = {p["id"]: p for p in updated_man["packs"]}
        expected_rt_url = "https://github.com/Nguyen-Thong-Dev/BusSimulatorVietNam/releases/download/v0.2.99/pack_rt01_saigon_dalat.pck"
        check(
            "DLC Builder: update_manifest_atomic resolves project.godot version (never 0.1.0), refreshes GitHub tag & preserves custom CDN",
            updated_man["base_version"] == "0.2.99"
            and p_by_id["pack_rt01_saigon_dalat"]["version"] == "0.2.99"
            and p_by_id["pack_rt01_saigon_dalat"]["min_base_version"] == "0.2.99"
            and p_by_id["pack_rt01_saigon_dalat"]["url_stage_a"] == expected_rt_url
            and p_by_id["pack_fleet_cdn"]["version"] == "0.2.99"
            and p_by_id["pack_fleet_cdn"]["url_stage_a"] == "https://cdn.bussimvn.example/packs/pack_fleet_cdn.pck",
            str(p_by_id),
        )

        # Reject bad placeholder slug in both update_manifest_atomic and validate_manifest_file
        bad_url_val = f"https://github.com/{bad_slug}/releases/download/v0.2.99/pack_rt01_saigon_dalat.pck"
        rejected_update = False
        try:
            dlc.update_manifest_atomic(
                man_p,
                [{"id": "pack_rt01_saigon_dalat", "kind": "route", "version": "0.2.99", "bytes": 22222, "sha256": fake_sha, "url_stage_a": bad_url_val}],
                repo_root=sb_dlc,
            )
        except ValueError:
            rejected_update = True
        bad_man_p = os.path.join(sb_dlc, "bad_manifest.json")
        bad_man_obj = json.loads(json.dumps(updated_man))
        bad_man_obj["packs"][0]["url_stage_a"] = bad_url_val
        open(bad_man_p, "w", encoding="utf-8").write(json.dumps(bad_man_obj))
        _, bad_man_errs = dlc.validate_manifest_file(bad_man_p)
        check(
            "DLC Builder: rejects forbidden placeholder repo slug in both update_manifest_atomic & validate_manifest_file",
            rejected_update and any("placeholder repo slug" in e for e in bad_man_errs),
            f"rejected_update={rejected_update} man_errs={bad_man_errs}",
        )

    # 5.8. Android Export Permissions Gate (v0.2.26 hotfix)
    ep_missing_inet = (
        "[preset.0.options]\npermissions/internet=true\n"
        "[preset.1.options]\nversion/code=52\npermissions/access_network_state=true\n"
    )
    ep_errs_missing = []
    sa._check_android_export_permissions(ep_missing_inet, ep_errs_missing)
    check(
        "Android Export Perms Gate: FAIL when permissions/internet=true missing from [preset.1.options]",
        len(ep_errs_missing) == 1
        and "[EXPORT_PRESETS]" in ep_errs_missing[0]
        and "permissions/internet" in ep_errs_missing[0],
        str(ep_errs_missing),
    )

    ep_false_inet = (
        "[preset.1.options]\nversion/code=52\n"
        "permissions/internet=false\n"
        "permissions/access_network_state=true\n"
    )
    ep_errs_false = []
    sa._check_android_export_permissions(ep_false_inet, ep_errs_false)
    check(
        "Android Export Perms Gate: FAIL when permissions/internet=false in [preset.1.options]",
        len(ep_errs_false) == 1
        and "[EXPORT_PRESETS]" in ep_errs_false[0]
        and "permissions/internet" in ep_errs_false[0],
        str(ep_errs_false),
    )

    ep_valid_perms = (
        "[preset.1.options]\nversion/code=52\n"
        "permissions/access_network_state=true\n"
        "permissions/internet=true\n"
    )
    ep_errs_valid = []
    sa._check_android_export_permissions(ep_valid_perms, ep_errs_valid)
    check(
        "Android Export Perms Gate: PASS when permissions/internet=true & permissions/access_network_state=true present",
        len(ep_errs_valid) == 0,
        str(ep_errs_valid),
    )

    # 5.9. Studio v2: session_start.py Live Telemetry & STAGING_WARN Sandbox Tests
    def _write_minimal_glb(path: str, image_uris: list = None, with_color0: bool = False) -> None:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        attrs = {"POSITION": 0}
        if with_color0:
            attrs["COLOR_0"] = 1
        gltf_obj = {
            "asset": {"version": "2.0"},
            "meshes": [{"primitives": [{"attributes": attrs}]}],
        }
        if image_uris:
            gltf_obj["images"] = [{"uri": u} for u in image_uris]
        jbytes = json.dumps(gltf_obj).encode("utf-8")
        while len(jbytes) % 4 != 0:
            jbytes += b" "
        total_len = 12 + 8 + len(jbytes)
        with open(path, "wb") as gf:
            gf.write(struct.pack("<4sII", b"glTF", 2, total_len))
            gf.write(struct.pack("<II", len(jbytes), 0x4E4F534A))
            gf.write(jbytes)

    with tempfile.TemporaryDirectory() as tmp_ss:
        os.makedirs(os.path.join(tmp_ss, "assets", "world_vn", "buildings"), exist_ok=True)
        os.makedirs(os.path.join(tmp_ss, "assets", "world_vn", "foliage"), exist_ok=True)
        os.makedirs(os.path.join(tmp_ss, "assets", "world_vn", "textures"), exist_ok=True)
        os.makedirs(os.path.join(tmp_ss, "assets", "models", "traffic"), exist_ok=True)
        os.makedirs(os.path.join(tmp_ss, "tools", "blender", "world_vn"), exist_ok=True)
        os.makedirs(os.path.join(tmp_ss, "data", "routes", "rt01_saigon_dalat"), exist_ok=True)
        os.makedirs(os.path.join(tmp_ss, "_staging"), exist_ok=True)
        open(os.path.join(tmp_ss, "project.godot"), "w", encoding="utf-8").write(
            '[application]\nconfig/version="0.2.99"\n'
        )
        open(os.path.join(tmp_ss, "dlc_manifest.json"), "w", encoding="utf-8").write(
            json.dumps({"packs": [{"id": "pack_rt01", "kind": "route", "bytes": 52428800}]})
        )
        open(os.path.join(tmp_ss, "tools", "blender", "world_vn", "asset_spec.json"), "w", encoding="utf-8").write(
            json.dumps({"REV66_WORLD_TEX_VRAM_CAP_MB": 64.0})
        )
        open(
            os.path.join(tmp_ss, "data", "routes", "rt01_saigon_dalat", "route_manifest.json"),
            "w",
            encoding="utf-8",
        ).write(json.dumps({"total_length_m": 12340.0, "sectors": [{"connector_out": {"s_m": 12340.0}}]}))
        _write_minimal_glb(os.path.join(tmp_ss, "assets", "world_vn", "buildings", "b1.glb"))
        _write_minimal_glb(os.path.join(tmp_ss, "assets", "world_vn", "buildings", "b2.glb"))
        _write_minimal_glb(os.path.join(tmp_ss, "assets", "world_vn", "foliage", "f1.glb"), with_color0=True)
        _write_minimal_glb(os.path.join(tmp_ss, "assets", "world_vn", "foliage", "f2.glb"), with_color0=True)
        _write_minimal_glb(os.path.join(tmp_ss, "assets", "models", "traffic", "t1.glb"))
        _write_fake_png(os.path.join(tmp_ss, "assets", "world_vn", "textures", "t_a.png"), 1024, 1024, "ta")
        _write_fake_png(os.path.join(tmp_ss, "assets", "world_vn", "textures", "t_b.png"), 1024, 1024, "tb")
        open(os.path.join(tmp_ss, "_staging", "small.bin"), "wb").write(b"0" * (2 * 1024 * 1024))

        env_ss = os.environ.copy()
        env_ss["BSVN_REPO_ROOT"] = tmp_ss
        proc_ss = subprocess.run(
            [sys.executable, BOOT_PY],
            input=json.dumps({"workspacePaths": [tmp_ss]}),
            capture_output=True,
            text=True,
            timeout=15,
            env=env_ss,
        )
        ss_json = json.loads(proc_ss.stdout) if proc_ss.returncode == 0 and proc_ss.stdout.strip() else {}
        ss_msg = ss_json.get("injectSteps", [{}])[0].get("systemMessage", {}).get("systemMessage", "")
        check(
            "SessionStart Live Telemetry (BSVN_REPO_ROOT): emits world_vn/pbr/foliage_ao/pck/staging & quiet <= 650MB",
            proc_ss.returncode == 0
            and "v0.2.99" in ss_msg
            and "pck=50.0MB" in ss_msg
            and "world_vn=4glb+1traffic" in ss_msg
            and "2pbr (~2.7/64MB VRAM)" in ss_msg
            and "foliage_ao=2/2" in ss_msg
            and "staging=2MB" in ss_msg
            and "STAGING_WARN" not in ss_msg,
            ss_msg,
        )

        # Verify STAGING_WARN threshold constant (650 MB) and trigger behavior (> threshold vs <= threshold)
        ss_spec = importlib.util.spec_from_file_location("bsvn_session_start_test", BOOT_PY)
        ss_mod = importlib.util.module_from_spec(ss_spec)
        ss_spec.loader.exec_module(ss_mod)
        default_warn_mb = ss_mod.STAGING_WARN_MB
        ss_mod.REPO_ROOT = tmp_ss
        ss_mod.STAGING_WARN_MB = 1.0
        warn_str = ss_mod._measure_staging_status()
        ss_mod.STAGING_WARN_MB = 5.0
        quiet_str = ss_mod._measure_staging_status()
        check(
            "SessionStart STAGING_WARN: default=650MB, warns when staging > threshold & quiet when <= threshold",
            default_warn_mb == 650.0
            and "STAGING_WARN=" in warn_str
            and "cleanup_staging.py" in warn_str
            and "STAGING_WARN" not in quiet_str,
            f"default={default_warn_mb} warn={warn_str!r} quiet={quiet_str!r}",
        )

    # 5.10. Studio v2: Per-Sector & Adjacent-Pair VRAM Footprint Guard Sandbox Tests
    with tempfile.TemporaryDirectory() as tmp_vram:
        os.makedirs(os.path.join(tmp_vram, "data", "world_catalogs"), exist_ok=True)
        os.makedirs(os.path.join(tmp_vram, "data", "routes", "rt_test", "sectors"), exist_ok=True)
        tex_root = os.path.join(tmp_vram, "assets", "world_vn", "textures")
        bldg_root = os.path.join(tmp_vram, "assets", "world_vn", "buildings")
        os.makedirs(tex_root, exist_ok=True)
        os.makedirs(bldg_root, exist_ok=True)

        # Each 2048x2048 PNG = 5.333332 MB VRAM (w*h*1.333333 / 1MiB)
        cat_map = {}
        for idx in range(14):
            tname = f"tex_heavy_{idx:02d}.png"
            _write_fake_png(os.path.join(tex_root, tname), 2048, 2048, f"vram_{idx}")
            aid = f"kit_test_{idx:02d}"
            grel = f"assets/world_vn/buildings/{aid}.glb"
            _write_minimal_glb(os.path.join(tmp_vram, *grel.split("/")), image_uris=[f"../textures/{tname}"])
            cat_map[aid] = f"res://{grel}"

        open(os.path.join(tmp_vram, "data", "world_catalogs", "rt_test_world_vn.json"), "w", encoding="utf-8").write(
            json.dumps({"schema_version": 1, "catalog_id": "rt_test", "asset_catalog": cat_map})
        )
        open(
            os.path.join(tmp_vram, "data", "routes", "rt_test", "route_manifest.json"),
            "w",
            encoding="utf-8",
        ).write(json.dumps({
            "id": "rt_test",
            "format_version": 2,
            "sectors": [
                {"id": "seg_a", "index": 0, "json_path": "res://data/routes/rt_test/sectors/seg_a.json"},
                {"id": "seg_b", "index": 1, "json_path": "res://data/routes/rt_test/sectors/seg_b.json"},
            ],
        }))

        def _write_vram_sectors(ids_a: list, ids_b: list) -> None:
            for sid, ids in (("seg_a", ids_a), ("seg_b", ids_b)):
                open(
                    os.path.join(tmp_vram, "data", "routes", "rt_test", "sectors", f"{sid}.json"),
                    "w",
                    encoding="utf-8",
                ).write(json.dumps({
                    "sector_id": sid,
                    "buildings": [{"asset_type": aid} for aid in ids],
                }))

        # PASS: seg_a=21.33MB (4 tex), seg_b=21.33MB (4 tex, 1 shared -> pair=37.33MB)
        _write_vram_sectors(
            [f"kit_test_{i:02d}" for i in range(0, 4)],
            [f"kit_test_{i:02d}" for i in range(3, 7)],
        )
        ve_ok, vw_ok = [], []
        vr_ok = sa.check_sector_vram_footprints(tmp_vram, ve_ok, vw_ok)
        check(
            "Sector VRAM Guard: PASS when sectors <= 44MB & pair <= 48MB (0 errs, 0 warns)",
            len(ve_ok) == 0
            and len(vw_ok) == 0
            and abs(vr_ok["max_sector_mb"] - 21.33) < 0.05
            and abs(vr_ok["max_pair_mb"] - 37.33) < 0.05,
            f"errs={ve_ok} warns={vw_ok} res={vr_ok}",
        )

        # WARN: seg_a=48.00MB (9 tex > 44, <= 50), seg_b adds 1 tex -> pair=53.33MB (> 48, <= 54)
        _write_vram_sectors(
            [f"kit_test_{i:02d}" for i in range(0, 9)],
            ["kit_test_00", "kit_test_09"],
        )
        ve_warn, vw_warn = [], []
        vr_warn = sa.check_sector_vram_footprints(tmp_vram, ve_warn, vw_warn)
        check(
            "Sector VRAM Guard: WARN > 44/48MB with Top culprits (0 hard errors)",
            len(ve_warn) == 0
            and len(vw_warn) == 2
            and all("[SECTOR_VRAM]" in w and "Top culprits:" in w for w in vw_warn)
            and vr_warn["sectors"][0]["status"] == "WARN"
            and vr_warn["pairs"][0]["status"] == "WARN",
            f"errs={ve_warn} warns={vw_warn}",
        )

        # HARD FAIL: seg_a=53.33MB (10 tex > 50), seg_b adds 1 tex -> pair=58.67MB (> 54)
        _write_vram_sectors(
            [f"kit_test_{i:02d}" for i in range(0, 10)],
            ["kit_test_00", "kit_test_10"],
        )
        ve_fail, vw_fail = [], []
        vr_fail = sa.check_sector_vram_footprints(tmp_vram, ve_fail, vw_fail)
        check(
            "Sector VRAM Guard: HARD FAIL > 50/54MB with Top culprits",
            len(ve_fail) == 2
            and all("[SECTOR_VRAM]" in e and "HARD FAIL" in e and "Top culprits:" in e for e in ve_fail)
            and vr_fail["sectors"][0]["status"] == "FAIL"
            and vr_fail["pairs"][0]["status"] == "FAIL",
            f"errs={ve_fail} warns={vw_fail}",
        )

    # 5.11. Studio v2: 2-Layer Zero-Drift CI Lock Sandbox Tests
    with tempfile.TemporaryDirectory() as tmp_zd:
        p_agents = os.path.join(tmp_zd, ".agents", "plugins", "bsvn-studio", "agents")
        p_skills = os.path.join(tmp_zd, ".agents", "plugins", "bsvn-studio", "skills", "demo-skill")
        os.makedirs(p_agents, exist_ok=True)
        os.makedirs(p_skills, exist_ok=True)

        # Layer 1 PASS: clean plugin files with architectural specs only
        open(os.path.join(p_agents, "clean.md"), "w", encoding="utf-8").write(
            "# Clean Agent\n- Maintain 7 Base Traffic GLBs, 1024 terrain PBRs, 2048 foliage atlas, 1280x720 QA.\n"
            "- GDScript <= 500/800 lines; 100% of foliage GLBs bake Vertex AO; 100% of ShaderPrewarmer entries.\n"
        )
        open(os.path.join(p_skills, "SKILL.md"), "w", encoding="utf-8").write(
            "# Clean Skill\n- Defer live GLB/PBR/VRAM/pck metrics to session_start.py.\n"
        )
        zd_l1_ok = []
        sa.check_zero_drift_plugin(tmp_zd, zd_l1_ok)
        check("Zero-Drift Layer 1 (Plugin): PASS clean plugin rules with architectural specs", len(zd_l1_ok) == 0, str(zd_l1_ok))

        # Layer 1 FAIL: hardcoded dynamic GLB/PBR/foliage AO/ShaderPrewarmer/pck MB literals
        open(os.path.join(p_agents, "drifted.md"), "w", encoding="utf-8").write(
            "# Drifted Agent\n"
            "- Pool has `254` World VN GLBs and `81` PBRs.\n"
            "- Bake `35/35` foliage AO and verify ShaderPrewarmer `86/86`.\n"
            "- Ship `pack_rt01_saigon_dalat.pck` at `84.74 MB`.\n"
        )
        zd_l1_bad = []
        sa.check_zero_drift_plugin(tmp_zd, zd_l1_bad)
        check(
            "Zero-Drift Layer 1 (Plugin): FAIL hardcoded GLB/PBR/foliage AO/ShaderPrewarmer/.pck MB ([ZERO_DRIFT_PLUGIN])",
            len(zd_l1_bad) >= 5 and all("[ZERO_DRIFT_PLUGIN]" in e for e in zd_l1_bad),
            str(zd_l1_bad),
        )

        # Layer 2: Live Docs Cross-Check vs disk truth + historical v0.2.24..v0.2.27 exemptions
        os.makedirs(os.path.join(tmp_zd, "assets", "world_vn", "buildings"), exist_ok=True)
        os.makedirs(os.path.join(tmp_zd, "assets", "world_vn", "foliage"), exist_ok=True)
        os.makedirs(os.path.join(tmp_zd, "assets", "world_vn", "textures"), exist_ok=True)
        os.makedirs(os.path.join(tmp_zd, "tools", "blender", "world_vn"), exist_ok=True)
        os.makedirs(os.path.join(tmp_zd, "docs", "studio", "contracts"), exist_ok=True)
        open(os.path.join(tmp_zd, "project.godot"), "w", encoding="utf-8").write('[application]\nconfig/version="0.2.28"\n')
        for i in range(120):
            _write_minimal_glb(os.path.join(tmp_zd, "assets", "world_vn", "buildings", f"b_{i:03d}.glb"))
        for i in range(20):
            _write_minimal_glb(os.path.join(tmp_zd, "assets", "world_vn", "foliage", f"f_{i:02d}.glb"), with_color0=True)
        for i in range(55):
            _write_fake_png(os.path.join(tmp_zd, "assets", "world_vn", "textures", f"t_{i:02d}.png"), 256, 256, f"zd_{i}")
        open(os.path.join(tmp_zd, "dlc_manifest.json"), "w", encoding="utf-8").write(
            json.dumps({"packs": [{"id": "pack_rt01_saigon_dalat", "kind": "route", "bytes": 88854632}]})
        )
        open(os.path.join(tmp_zd, "tools", "blender", "world_vn", "asset_spec.json"), "w", encoding="utf-8").write(
            json.dumps({"REV66_WORLD_TEX_VRAM_CAP_MB": 64.0})
        )

        # Layer 2 PASS: live sections match (140 GLBs, 55 PBRs, 20/20 foliage, 84.74 MB, <= 64 MB)
        # while historical v0.2.24..v0.2.27 rows & Shipped Baseline lines carry older numbers -> 0 errors!
        open(os.path.join(tmp_zd, "docs", "studio", "PROJECT_STATE.md"), "w", encoding="utf-8").write(
            "# Project State\n"
            "- **Active Version:** `0.2.28`\n"
            "- **Latest Completed (`v0.2.28`):** `140` World VN GLBs, `55` PBRs (`47.25 <= 64 MB` VRAM), `.pck 84.74 MB`.\n"
            "- **Shipped Baseline (`v0.1.0 - v0.2.27`):** historical `244` World VN GLBs, `.pck 76.53 MB` in `ARCHIVE/`.\n"
        )
        open(os.path.join(tmp_zd, "docs", "studio", "MAP_PRODUCTION_STANDARD.md"), "w", encoding="utf-8").write(
            "# Map Standard\n"
            "- Pool: `140` World VN + `7` Base Traffic + `55` PBRs (`47.25 <= 64 MB` VRAM / `37.68 <= 64 MB` disk). All `20/20` foliage GLBs.\n"
            "| **`seg_04` Km 03 (`v0.2.24` B50)** | 2 km | `32/32` foliage AO, `.pck 74.50 MB` | DONE | x |\n"
            "| **`BSVN-045` (`v0.2.25` B51)** | 13 km | `+4` GLBs (`244`), `.pck 76.53 MB` | DONE | x |\n"
            "| **`BSVN-046` (`v0.2.27` B53)** | 17 km | `248` World VN GLBs, `33/33` foliage AO, `.pck 79.33 MB` | DONE | x |\n"
            "| **`seg_05` (`v0.2.28` B54)** | 24 km | `+6` GLBs (`140`), `.pck 84.74 MB` | DONE | x |\n"
        )
        open(os.path.join(tmp_zd, "docs", "studio", "contracts", "dlc_store.md"), "w", encoding="utf-8").write(
            "# DLC Contract\n> **Active Version:** `0.2.28`\n"
            "- Coupling: `<= 64 MB` World VN PBR VRAM and `<= 64 MB` World VN disk pool.\n"
            "- Current `v0.2.28` Mobile-Only `pack_rt01_saigon_dalat.pck`: **`84.74 MB`** (`140` World VN GLBs + `55` PBRs).\n"
        )
        zd_l2_ok = []
        sa.check_zero_drift_docs(tmp_zd, zd_l2_ok, project_version="0.2.28")
        check(
            "Zero-Drift Layer 2 (Live Docs): PASS synced live docs & exempt historical v0.2.24..v0.2.27 rows",
            len(zd_l2_ok) == 0,
            str(zd_l2_ok),
        )

        # Layer 2 FAIL: stale GLB, PBR, foliage ratio, pck MB, Active Version, and pool cap in live lines
        open(os.path.join(tmp_zd, "docs", "studio", "MAP_PRODUCTION_STANDARD.md"), "w", encoding="utf-8").write(
            "# Map Standard\n"
            "- Pool: `140` World VN + `7` Base Traffic + `55` PBRs (`47.25 <= 48 MB` VRAM). All `18/18` foliage GLBs.\n"
        )
        open(os.path.join(tmp_zd, "docs", "studio", "contracts", "dlc_store.md"), "w", encoding="utf-8").write(
            "# DLC Contract\n> **Active Version:** `0.2.26`\n"
            "- Coupling: `<= 48 MB` World VN PBR VRAM.\n"
            "- Current `v0.2.25` Mobile-Only `pack_rt01_saigon_dalat.pck`: **`76.53 MB`** (`244` World VN GLBs + `76` PBRs).\n"
        )
        zd_l2_bad = []
        sa.check_zero_drift_docs(tmp_zd, zd_l2_bad, project_version="0.2.28")
        check(
            "Zero-Drift Layer 2 (Live Docs): FAIL stale Active Version, GLB, PBR, foliage, .pck MB & pool cap ([ZERO_DRIFT_DOC])",
            len(zd_l2_bad) >= 6
            and all("[ZERO_DRIFT_DOC]" in e for e in zd_l2_bad)
            and any("0.2.26" in e for e in zd_l2_bad)
            and any("244" in e for e in zd_l2_bad)
            and any("76" in e for e in zd_l2_bad)
            and any("76.53" in e for e in zd_l2_bad)
            and any("18/18" in e for e in zd_l2_bad)
            and any("<= 48 MB" in e for e in zd_l2_bad),
            str(zd_l2_bad),
        )

    # 5.12. Studio v2: JSON Localization Parity Sandbox Tests (data/locales/{vi,en}.json)
    with tempfile.TemporaryDirectory() as tmp_i18n:
        def _seed_json_locales(
            vi_map: dict,
            en_map: dict,
            vi_tips: list,
            en_tips: list,
            loc_lines: int = 20,
        ) -> str:
            os.makedirs(os.path.join(tmp_i18n, "core"), exist_ok=True)
            os.makedirs(os.path.join(tmp_i18n, "data", "locales"), exist_ok=True)
            loc_p = os.path.join(tmp_i18n, "core", "Localization.gd")
            open(loc_p, "w", encoding="utf-8").write("extends Node\n" + "# loader\n" * max(0, loc_lines - 1))
            open(os.path.join(tmp_i18n, "data", "locales", "vi.json"), "w", encoding="utf-8").write(
                json.dumps({"schema_version": 1, "lang": "vi", "strings": vi_map, "loading_tips": vi_tips}, ensure_ascii=False)
            )
            open(os.path.join(tmp_i18n, "data", "locales", "en.json"), "w", encoding="utf-8").write(
                json.dumps({"schema_version": 1, "lang": "en", "strings": en_map, "loading_tips": en_tips}, ensure_ascii=False)
            )
            return loc_p

        base_vi = {f"k_{i:03d}": f"Chuỗi {i}" for i in range(405)}
        base_en = {f"k_{i:03d}": f"String {i}" for i in range(405)}
        base_tips_vi = [f"Mẹo {i}" for i in range(4)]
        base_tips_en = [f"Tip {i}" for i in range(4)]

        loc_p = _seed_json_locales(base_vi, base_en, base_tips_vi, base_tips_en)
        i_errs_ok = []
        kc_ok, tc_ok = sa._check_localization_parity(loc_p, i_errs_ok)
        check(
            "JSON Localization Parity: PASS valid Thin Loader + 405 VI/EN keys + 4 tips",
            len(i_errs_ok) == 0 and kc_ok == 405 and tc_ok == 4,
            f"errs={i_errs_ok} kc={kc_ok} tc={tc_ok}",
        )

        # Missing key in en.json
        miss_en = dict(base_en)
        miss_en.pop("k_010")
        _seed_json_locales(base_vi, miss_en, base_tips_vi, base_tips_en)
        i_errs_miss = []
        sa._check_localization_parity(loc_p, i_errs_miss)
        check(
            "JSON Localization Parity: FAIL missing key in en.json ([I18N])",
            any("[I18N]" in e and "k_010" in e for e in i_errs_miss),
            str(i_errs_miss),
        )

        # Empty value in vi.json
        empty_vi = dict(base_vi)
        empty_vi["k_020"] = "   "
        _seed_json_locales(empty_vi, base_en, base_tips_vi, base_tips_en)
        i_errs_empty = []
        sa._check_localization_parity(loc_p, i_errs_empty)
        check(
            "JSON Localization Parity: FAIL empty value in vi.json ([I18N])",
            any("[I18N]" in e and "k_020" in e for e in i_errs_empty),
            str(i_errs_empty),
        )

        # Loading tips mismatch
        _seed_json_locales(base_vi, base_en, base_tips_vi, base_tips_en[:2])
        i_errs_tips = []
        sa._check_localization_parity(loc_p, i_errs_tips)
        check(
            "JSON Localization Parity: FAIL loading_tips count mismatch ([I18N])",
            any("[I18N]" in e and "Loading tips" in e for e in i_errs_tips),
            str(i_errs_tips),
        )

        # Emoji in en.json + bloated Localization.gd >= 400 L
        emoji_en = dict(base_en)
        emoji_en["k_030"] = "Bus \U0001F68C ready"
        _seed_json_locales(base_vi, emoji_en, base_tips_vi, base_tips_en, loc_lines=410)
        i_errs_emoji = []
        sa._check_localization_parity(loc_p, i_errs_emoji)
        check(
            "JSON Localization Parity: FAIL emoji glyph in en.json & bloated Localization.gd >= 400L",
            any("[I18N]" in e and "emoji" in e.lower() for e in i_errs_emoji)
            and any("[I18N]" in e and "410 lines" in e for e in i_errs_emoji),
            str(i_errs_emoji),
        )

    # 5.13. Shader Portability Guard Sandbox & Live Repo Tests ([SHADER_PORTABILITY])
    with tempfile.TemporaryDirectory() as tmp_sh:
        sh_dir = os.path.join(tmp_sh, "shaders")
        os.makedirs(sh_dir, exist_ok=True)

        # Positive synthetic shader: clamped pow, ok-pow escape hatch, Dave Hoskins hash, ascending smoothstep, 12 samplers/varyings
        good_sh = (
            "shader_type spatial;\n"
            + "".join(f"uniform sampler2D s_{i};\n" for i in range(12))
            + "".join(f"varying float v_{i};\n" for i in range(12))
            + "float hash21(vec2 p) {\n"
            + "  vec2 q = fract(mod(p, 2048.0) * vec2(0.1031, 0.1030));\n"
            + "  q += dot(q, q.yx + vec2(33.33));\n"
            + "  return fract((q.x + q.y) * q.x);\n"
            + "}\n"
            + "void fragment() {\n"
            + "  float a = pow(max(UV.x, 0.0001), 2.1);\n"
            + "  float b = pow(clamp(UV.y, 0.001, 1.0), 2.1);\n"
            + "  float c = pow(UV.x - 0.5, 2.1); // shader-lint: ok-pow\n"
            + "  float d = smoothstep(0.1, 0.9, UV.x);\n"
            + "  ALBEDO = vec3(a + b + c + d + hash21(UV));\n"
            + "}\n"
        )
        open(os.path.join(sh_dir, "good_mobile.gdshader"), "w", encoding="utf-8").write(good_sh)
        sh_e_ok, sh_w_ok = [], []
        sa.check_shader_portability(tmp_sh, sh_e_ok, sh_w_ok)
        check("Shader Portability Guard: PASS valid mobile shader (clamped pow, ok-pow, Dave Hoskins hash, 12/12 caps)", len(sh_e_ok) == 0, str(sh_e_ok))

        # Negative synthetic shader: unguarded pow, legacy 43758.5453 hash, inverted smoothstep, >12 samplers/varyings
        bad_sh = (
            "shader_type spatial;\n"
            + "".join(f"uniform sampler2D s_{i};\n" for i in range(13))
            + "".join(f"varying float v_{i};\n" for i in range(13))
            + "float bad_hash(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }\n"
            + "void fragment() {\n"
            + "  float x = dot(NORMAL, VIEW);\n"
            + "  float p_bad = pow(x, 2.1);\n"
            + "  float s_bad = smoothstep(1.0, 0.5, UV.x);\n"
            + "  ALBEDO = vec3(p_bad + s_bad + bad_hash(UV));\n"
            + "}\n"
        )
        open(os.path.join(sh_dir, "bad_mobile.gdshader"), "w", encoding="utf-8").write(bad_sh)
        sh_e_bad, sh_w_bad = [], []
        sa.check_shader_portability(tmp_sh, sh_e_bad, sh_w_bad)
        check(
            "Shader Portability Guard: FAIL unguarded pow(x, 2.1), legacy 43758.5453 hash, inverted smoothstep & >12 caps",
            any("[SHADER_PORTABILITY]" in e and "pow()" in e for e in sh_e_bad)
            and any("[SHADER_PORTABILITY]" in e and "43758.5453" in e for e in sh_e_bad)
            and any("[SHADER_PORTABILITY]" in e and "smoothstep(1.0, 0.5" in e for e in sh_e_bad)
            and any("[SHADER_PORTABILITY]" in e and "13 uniform samplers" in e for e in sh_e_bad)
            and any("[SHADER_PORTABILITY]" in e and "13 varying" in e for e in sh_e_bad),
            str(sh_e_bad),
        )

        # Live repo shaders check (zero false positives across all real shaders; catches vn_horizon_25d legacy hash until Phase 2 fix)
        hz_path = os.path.join(REPO_ROOT, "shaders", "vn_horizon_25d.gdshader")
        hz_has_legacy_hash = os.path.isfile(hz_path) and "43758.5453" in open(hz_path, "r", encoding="utf-8").read()
        live_sh_errs, live_sh_warns = [], []
        live_sh_stats = sa.check_shader_portability(REPO_ROOT, live_sh_errs, live_sh_warns)
        unexpected_sh_errs = (
            [e for e in live_sh_errs if "vn_horizon_25d.gdshader" not in e or "periodic hash" not in e]
            if hz_has_legacy_hash
            else live_sh_errs
        )
        check(
            "Shader Portability Guard (Live Repo): 0 false positives across all 15 real shaders",
            live_sh_stats["shaders_checked"] >= 15 and len(unexpected_sh_errs) == 0,
            f"stats={live_sh_stats} unexpected={unexpected_sh_errs}",
        )

    # 5.14. Mobile-Only Compliance Guard Sandbox Tests ([MOBILE_ONLY_GUARD])
    with tempfile.TemporaryDirectory() as tmp_mob:
        for d in ("core", "ui/menu", "world", "dist/dlc"):
            os.makedirs(os.path.join(tmp_mob, *d.split("/")), exist_ok=True)
        open(os.path.join(tmp_mob, "core", "GameConstants.gd"), "w", encoding="utf-8").write(
            'extends Node\nstatic func allow_dev_desktop_input() -> bool:\n\treturn not OS.has_feature("mobile")\n'
        )
        open(os.path.join(tmp_mob, "core", "MobileSafeArea.gd"), "w", encoding="utf-8").write(
            'extends Node\nstatic func is_mobile() -> bool:\n\treturn OS.has_feature("mobile")\n'
        )
        open(os.path.join(tmp_mob, "ui", "menu", "MenuTopBar.gd"), "w", encoding="utf-8").write(
            'extends Control\n# OS.has_feature("pc") comment ignored\nfunc f() -> bool:\n\treturn OS.has_feature("ios")\n'
        )
        good_ep = (
            '[preset.0]\nname="iOS"\nplatform="iOS"\n[preset.0.options]\narchitecture/arm64=true\n'
            'application/min_ios_version="16.0"\nprivacy/file_timestamp_access_reasons=1\n\n'
            '[preset.1]\nname="Android"\nplatform="Android"\n[preset.1.options]\n'
            'architectures/arm64-v8a=true\narchitectures/x86=false\narchitectures/x86_64=false\n'
        )
        open(os.path.join(tmp_mob, "export_presets.cfg"), "w", encoding="utf-8").write(good_ep)
        pck_bytes = b"GDPC_TEST_MOBILE_PAYLOAD_V1"
        pck_path = os.path.join(tmp_mob, "dist", "dlc", "pack_demo.pck")
        open(pck_path, "wb").write(pck_bytes)
        pck_sha = hashlib.sha256(pck_bytes).hexdigest()
        open(os.path.join(tmp_mob, "dlc_manifest.json"), "w", encoding="utf-8").write(
            json.dumps({"packs": [{"id": "pack_demo", "bytes": len(pck_bytes), "sha256": pck_sha}]})
        )
        open(os.path.join(tmp_mob, "apps.json"), "w", encoding="utf-8").write(
            json.dumps({
                "apps": [{
                    "bundleIdentifier": "com.bsvnstudio.bussimulatorvietnam",
                    "downloadURL": "https://github.com/Nguyen-Thong-Dev/BusSimulatorVietNam/releases/download/v0.2.28/app.ipa",
                    "size": 74948924,
                }]
            })
        )
        m_e_ok, m_w_ok = [], []
        m_s_ok = sa.check_mobile_only_compliance(tmp_mob, m_e_ok, m_w_ok)
        check(
            "Mobile-Only Guard: PASS allowlisted mobile feature, iOS/Android presets, valid .pck SHA-256 & apps.json",
            len(m_e_ok) == 0 and m_s_ok["pcks_verified"] == 1 and m_s_ok["apps_ok"],
            f"errs={m_e_ok} stats={m_s_ok}",
        )

        # Negative cases: PC feature, FSR, forward_plus, unapproved mobile branch, Desktop preset, bad .pck SHA-256, bad apps.json
        open(os.path.join(tmp_mob, "world", "BadMobile.gd"), "w", encoding="utf-8").write(
            'extends Node\nfunc bad():\n'
            '\tvar a = OS.has_feature("pc")\n'
            '\tvar b = Viewport.SCALING_3D_MODE_FSR\n'
            '\tvar c = "forward_plus"\n'
            '\tvar d = OS.has_feature("mobile")\n'
        )
        bad_ep = (
            good_ep
            + '\n[preset.2]\nname="Windows Desktop"\nplatform="Windows Desktop"\n[preset.2.options]\n'
        )
        open(os.path.join(tmp_mob, "export_presets.cfg"), "w", encoding="utf-8").write(bad_ep)
        open(os.path.join(tmp_mob, "dlc_manifest.json"), "w", encoding="utf-8").write(
            json.dumps({"packs": [{"id": "pack_demo", "bytes": len(pck_bytes), "sha256": "0" * 64}]})
        )
        open(os.path.join(tmp_mob, "apps.json"), "w", encoding="utf-8").write(
            json.dumps({"apps": [{"bundleIdentifier": "com.wrong.id", "downloadURL": "", "size": 160 * 1024 * 1024}]})
        )
        m_e_bad, m_w_bad = [], []
        sa.check_mobile_only_compliance(tmp_mob, m_e_bad, m_w_bad)
        check(
            "Mobile-Only Guard: FAIL PC feature, FSR, forward_plus, unapproved mobile branch, Desktop preset & bad .pck SHA-256",
            any('OS.has_feature("pc")' in e for e in m_e_bad)
            and any("SCALING_3D_MODE_FSR" in e for e in m_e_bad)
            and any("forward_plus" in e for e in m_e_bad)
            and any('Unapproved OS.has_feature("mobile")' in e for e in m_e_bad)
            and any("Windows Desktop" in e for e in m_e_bad)
            and any("SHA-256 mismatch" in e for e in m_e_bad)
            and any("bundleIdentifier" in e for e in m_e_bad),
            str(m_e_bad),
        )

    # 5.15. Audio DSP & Container Guard Sandbox & Live Repo Tests ([AUDIO_DSP])
    def _write_synth_wav(path: str, samples: list, sr: int = 22050) -> None:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        pcm = b"".join(struct.pack("<h", max(-32768, min(32767, int(round(s * 32767.0))))) for s in samples)
        with wave.open(path, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sr)
            wf.writeframes(pcm)

    def _write_audio_import(audio_dir: str, fname: str) -> None:
        open(os.path.join(audio_dir, f"{fname}.import"), "w", encoding="utf-8").write(
            f'[remap]\nuid="uid://test_{fname}"\n[deps]\nsource_file="res://assets/audio/{fname}"\n'
        )

    with tempfile.TemporaryDirectory() as tmp_aud:
        aud_dir = os.path.join(tmp_aud, "assets", "audio")
        os.makedirs(os.path.join(tmp_aud, "world"), exist_ok=True)
        os.makedirs(aud_dir, exist_ok=True)
        sr_t, n_t = 22050, 2205
        clean_sine = [0.5 * math.sin(2.0 * math.pi * 100.0 * i / sr_t) for i in range(n_t)]
        _write_synth_wav(os.path.join(aud_dir, "clean_loop.wav"), clean_sine, sr=sr_t)
        _write_audio_import(aud_dir, "clean_loop.wav")
        open(os.path.join(tmp_aud, "world", "AudioManager.gd"), "w", encoding="utf-8").write(
            'extends Node\nconst STREAM_SPECS: Array[Array] = [\n\t["clean_loop", "clean_loop.wav", true],\n]\n'
        )
        ae_ok, aw_ok = [], []
        as_ok = sa.check_audio_dsp(tmp_aud, ae_ok, aw_ok)
        check("Audio DSP Guard: PASS clean mastered looping WAV + valid .import", len(ae_ok) == 0 and as_ok["loop_wav_count"] == 1, f"errs={ae_ok} stats={as_ok}")

        # Negative WAVs + corrupt OGG
        clipped = [1.0 * math.sin(2.0 * math.pi * 100.0 * i / sr_t) for i in range(n_t)]
        _write_synth_wav(os.path.join(aud_dir, "clipped.wav"), clipped, sr=sr_t)
        bad_loop = [0.5 * math.cos(2.0 * math.pi * 0.5 * i / (n_t - 1)) for i in range(n_t)]  # +0.5 -> -0.5 wrap step = 1.0!
        _write_synth_wav(os.path.join(aud_dir, "bad_loop.wav"), bad_loop, sr=sr_t)
        _write_synth_wav(os.path.join(aud_dir, "silent.wav"), [0.0] * n_t, sr=sr_t)
        open(os.path.join(aud_dir, "corrupt.ogg"), "wb").write(b"NOT_AN_OGG_FILE_PAYLOAD_" + b"\x00" * 64)
        open(os.path.join(tmp_aud, "world", "AudioManager.gd"), "w", encoding="utf-8").write(
            'extends Node\nconst STREAM_SPECS: Array[Array] = [\n'
            '\t["clean_loop", "clean_loop.wav", true],\n'
            '\t["bad_loop", "bad_loop.wav", true],\n]\n'
        )
        _write_audio_import(aud_dir, "bad_loop.wav")
        ae_bad, aw_bad = [], []
        sa.check_audio_dsp(tmp_aud, ae_bad, aw_bad)
        check(
            "Audio DSP Guard: FAIL clipped 0.0 dBFS WAV, bad loop-seam click WAV, silent WAV & corrupt OGG",
            any("clipped.wav" in e and "clipping" in e for e in ae_bad)
            and any("bad_loop.wav" in e and "loop click" in e for e in ae_bad)
            and any("silent.wav" in e and "silent" in e for e in ae_bad)
            and any("corrupt.ogg" in e and "OggS" in e for e in ae_bad),
            str(ae_bad),
        )

        # Live repo assets/audio/ check (40 referenced files, 14 WAV + 26 OGG -> 0 errors)
        ae_live, aw_live = [], []
        as_live = sa.check_audio_dsp(REPO_ROOT, ae_live, aw_live)
        check(
            "Audio DSP Guard (Live Repo): PASS all 40 referenced real assets/audio/ WAV & OGG files (0 errors)",
            len(ae_live) == 0 and as_live["wav_count"] >= 14 and as_live["ogg_count"] >= 26 and as_live["referenced_count"] >= 40,
            f"stats={as_live} errs={ae_live}",
        )
        # Stdlib-only CI purity check (AUDIT-QAV4-P1-01): audio_dsp_guard MUST NOT import numpy!
        dsp_src = open(os.path.join(REPO_ROOT, "tools", "ci", "audit", "audio_dsp_guard.py"), "r", encoding="utf-8").read()
        p_nonp = subprocess.run(
            [
                sys.executable, "-B", "-c",
                "import sys; sys.modules['numpy']=None; sys.path.insert(0, r'tools/ci'); "
                "import static_audit; errs=[]; s=static_audit.check_audio_dsp(errors=errs); "
                "assert len(errs)==0 and s['wav_count']>=14, f'{errs} {s}'",
            ],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            timeout=15,
        )
        check(
            "Audio DSP Guard (CI Stdlib Purity): runs 0-error with numpy blocked (AUDIT-QAV4-P1-01)",
            ("import numpy" not in dsp_src) and p_nonp.returncode == 0,
            f"rc={p_nonp.returncode} err={p_nonp.stderr.strip()[:200]}",
        )

    # 5.16. Shared-Engine Blast Radius Detector Tests
    br_hit = sa.detect_shared_engine_blast_radius(
        ["world/map/DemTerrainMesher.gd", "data/routes/rt01_saigon_dalat/sectors/seg_05_deo_baoloc.json"]
    )
    br_generic = sa.detect_shared_engine_blast_radius(["world/env/EnvSkyPresets.gd"])
    br_shader = sa.detect_shared_engine_blast_radius(["shaders/vn_horizon_25d.gdshader", "world/EnvironmentLighting.gd"])
    br_clean = sa.detect_shared_engine_blast_radius(["ui/hud/HudLayout.gd", "data/locales/vi.json"])
    check(
        "Shared-Engine Blast Radius: detects DemTerrainMesher/EnvSkyPresets/shaders/EnvironmentLighting & ignores non-engine edits",
        br_hit["has_blast_radius"]
        and br_hit["triggered_scripts"] == ["DemTerrainMesher.gd"]
        and br_hit["prev_sector"] == "seg_04"
        and br_hit["prior_sectors"] == ["seg_01", "seg_02", "seg_03", "seg_04"]
        and br_generic["has_blast_radius"]
        and "seg_prev" in br_generic["required_regression_targets"]
        and br_shader["has_blast_radius"]
        and "vn_horizon_25d.gdshader" in br_shader["triggered_scripts"]
        and "EnvironmentLighting.gd" in br_shader["triggered_scripts"]
        and not br_clean["has_blast_radius"]
        and br_clean["required_regression_targets"] == [],
        f"hit={br_hit} generic={br_generic} shader={br_shader} clean={br_clean}",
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
