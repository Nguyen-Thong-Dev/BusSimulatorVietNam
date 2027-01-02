#!/usr/bin/env python3
"""Automated Binary GLB, Clearance, Foliage MASK, Baked Vertex AO,
Reflective Glass, Rev 6.2 Physical Albedo, Rev 6.4/6.5/6.6 PBR Normals, Smooth LOD0 Traffic Vehicles & Square PoT Texture Verifier
for Bus Simulator Viet Nam (`assets/world_vn/` + `assets/models/traffic/`).

Authority: ADR-0008 Rev 4..Rev 6.6 (Studio v2 Data-Driven Spec + 64.00 MB Pool Ceilings).
Verifies ALL expected Square PoT PBR textures (<= 64.00 MB VRAM pool), ALL World VN GLBs (total assets/world_vn/ <= 64.00 MB disk pool),
ALL shared Automotive PBR Atlas textures (`vn_traffic_auto_atlas_*`), and ALL Smooth LOD0 Base Traffic GLBs in
`assets/models/traffic/`, using declarative asset definitions in `tools/blender/world_vn/asset_spec.json` and
modular checkers under `tools/blender/world_vn/verify_checks/`.
Live Vulkan runtime render budgets remain strictly SSOT in `core/GameConstants.gd`.
Runs cleanly in system Python + Pillow (zero Blender dependency). Exit code 0 = 100% PASS.
"""

import json
import os
import sys

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)

try:
    from PIL import Image
except ImportError:
    Image = None

from verify_checks import (
    DEFAULT_SPEC_PATH,
    build_compat_views,
    check_jpeg_baseline_no_icc,
    count_tris_and_aabb,
    count_tris_and_world_aabb,
    get_default_spec,
    load_asset_spec,
    measure_normal_mean_slope,
    parse_glb,
    read_accessor_color_rgb,
    read_accessor_vec2,
    read_accessor_vec3,
    verify_alpha_dilated_rgba,
    verify_baked_vertex_ao,
    verify_glb_clearance,
    verify_physical_albedo_and_softness,
    verify_reflective_glass_materials,
    verify_rev64_machinery_glb,
    verify_rev64_normal_maps,
    verify_rev64_traffic_glb,
    verify_rev66_traffic_atlas,
    verify_traffic_suite,
    verify_world_glbs,
    verify_world_textures,
)

REPO_ROOT = os.path.abspath(os.path.join(_SCRIPT_DIR, "..", "..", ".."))
WORLD_DIR = os.path.join(REPO_ROOT, "assets", "world_vn")
TEX_DIR = os.path.join(WORLD_DIR, "textures")
TRAFFIC_DIR = os.path.join(REPO_ROOT, "assets", "models", "traffic")
SPEC_PATH = DEFAULT_SPEC_PATH

# Pool ceilings (ADR-0008 Rev 6.6 Studio v2 Pool 64.00 MB; synced with asset_spec.json)
REV66_WORLD_TEX_VRAM_CAP_MB = 64.00
REV66_WORLD_DISK_CAP_MB = 64.00

ASSET_SPEC = get_default_spec()
_VIEWS = build_compat_views(ASSET_SPEC)
CAPS = _VIEWS["caps"]

REV66_WORLD_TEX_VRAM_CAP_MB = float(CAPS["world_tex_vram_cap_mb"])
REV66_WORLD_DISK_CAP_MB = float(CAPS["world_disk_cap_mb"])

REV64_ARCH_NORMAL_MAPS = _VIEWS["arch_normal_maps"]
REV64_ARCH_MEAN_SLOPE_MAX = float(CAPS["arch_mean_slope_max"])
REV64_MICRO_MEAN_SLOPE_MAX = float(CAPS["micro_mean_slope_max"])

REV64_TRAFFIC_MIN_TRIS = int(CAPS["traffic_min_tris"])
REV64_TRAFFIC_MAX_TRIS = int(CAPS["traffic_max_tris"])
REV66_TRAFFIC_BIKE_MIN_TRIS = int(CAPS["traffic_bike_min_tris"])
REV66_TRAFFIC_BIKE_MAX_TRIS = int(CAPS["traffic_bike_max_tris"])
REV66_TRAFFIC_4W_MIN_TRIS = int(CAPS["traffic_4w_min_tris"])
REV66_TRAFFIC_4W_MAX_TRIS = int(CAPS["traffic_4w_max_tris"])
REV64_PAINT_ROUGH_MIN = float(CAPS["paint_rough_min"])
REV64_PAINT_ROUGH_MAX = float(CAPS["paint_rough_max"])
REV64_PAINT_NORMAL_SCALE_MAX = float(CAPS["paint_normal_scale_max"])
REV64_VEH_GLASS_ROUGH_MAX = float(CAPS["veh_glass_rough_max"])
REV64_VEH_RUBBER_ROUGH_MIN = float(CAPS["veh_rubber_rough_min"])

REV64_FORBIDDEN_TRAFFIC_MAT_TOKENS = _VIEWS["forbidden_traffic_mat_tokens"]
REV64_FORBIDDEN_MACHINERY_MAT_TOKENS = _VIEWS["forbidden_machinery_mat_tokens"]

EXPECTED_TEX_DIMS = _VIEWS["expected_tex_dims"]
ALPHA_DILATED_TEX = _VIEWS["alpha_dilated_tex"]
EXPECTED_TRAFFIC_TEX_DIMS = _VIEWS["expected_traffic_tex_dims"]
EXPECTED_TRAFFIC_GLBS = _VIEWS["expected_traffic_glbs"]
EXPECTED_GLBS = _VIEWS["expected_glbs"]


def _check_spec_cap_sync(spec: dict, errors: list) -> None:
    caps = spec["caps"]
    top_vram = spec.get("REV66_WORLD_TEX_VRAM_CAP_MB")
    top_disk = spec.get("REV66_WORLD_DISK_CAP_MB")
    if top_vram is not None and abs(float(top_vram) - float(caps["world_tex_vram_cap_mb"])) > 1e-6:
        errors.append(
            f"[SPEC] asset_spec.json REV66_WORLD_TEX_VRAM_CAP_MB={top_vram} != caps.world_tex_vram_cap_mb={caps['world_tex_vram_cap_mb']}"
        )
    if top_disk is not None and abs(float(top_disk) - float(caps["world_disk_cap_mb"])) > 1e-6:
        errors.append(
            f"[SPEC] asset_spec.json REV66_WORLD_DISK_CAP_MB={top_disk} != caps.world_disk_cap_mb={caps['world_disk_cap_mb']}"
        )


def _evaluate_stage_and_pool_budgets(
    spec: dict,
    tex_res: dict,
    glb_res: dict,
    traffic_res: dict,
    errors: list,
) -> str:
    caps = spec["caps"]
    stages_cfg = spec["stages"]
    stage_stats = glb_res["stage_stats"]
    vram_cap_mb = float(caps["world_tex_vram_cap_mb"])
    disk_cap_mb = float(caps["world_disk_cap_mb"])
    glb_cap_mb = float(caps["world_glb_disk_cap_mb"])

    parts = [
        f"{len(spec['expected_world_textures'])} Textures: {tex_res['tex_bytes']/1048576:.2f} MB "
        f"(VRAM ~{tex_res['est_vram_mb']:.2f} MB <= {vram_cap_mb:.2f} MB)",
        f"{len(spec['expected_world_glbs'])} World VN GLBs: {glb_res['glb_mb']:.2f} MB ({glb_res['total_tris']:,d} tris)",
        f"{len(spec['expected_traffic_glbs'])} Base Traffic GLBs: {traffic_res['traffic_mb']:.2f} MB ({traffic_res['traffic_tris']:,d} tris)",
    ]

    for sk in sorted(stages_cfg.keys(), key=lambda k: int(k)):
        scfg = stages_cfg[sk]
        st = stage_stats.get(sk, {"bytes": 0, "tris": 0})
        st_mb = st["bytes"] / (1024.0 * 1024.0)
        st_tris = int(st["tris"])
        max_mb = float(scfg["max_mb"])
        max_tris = int(scfg["max_tris"])
        label = str(scfg["label"])
        err_label = str(scfg.get("err_label", label))
        parts.append(f"{label}: {st_mb:.2f} MB <= {max_mb:.2f} MB ({st_tris:,d} tris <= {max_tris:,d})")
        if st_tris > max_tris:
            errors.append(f"[POLY] {err_label} total {st_tris:,d} tris exceeds {max_tris:,d} cap!")
        if st_mb > max_mb:
            errors.append(f"[SIZE] {err_label} disk {st_mb:.2f} MB exceeds {max_mb:.2f} MB cap!")

    parts.append(f"TOTAL assets/world_vn/: {glb_res['total_all_mb']:.2f} MB (cap <= {disk_cap_mb:.2f} MB)")

    if glb_res["glb_mb"] > glb_cap_mb:
        errors.append(
            f"[SIZE] Total {len(spec['expected_world_glbs'])} World VN GLBs {glb_res['glb_mb']:.2f} MB exceeds {glb_cap_mb:.2f} MB cap!"
        )
    if glb_res["total_all_mb"] > disk_cap_mb:
        errors.append(
            f"[SIZE] Total assets/world_vn/ {glb_res['total_all_mb']:.2f} MB exceeds {disk_cap_mb:.2f} MB cap!"
        )

    return " | ".join(parts)


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    pre_import_mode = "--pre-import" in args
    json_mode = "--json" in args
    errors = []

    if Image is None:
        msg = "Pillow (PIL) is required to verify textures in verify_world_vn_assets.py."
        if json_mode:
            print(json.dumps({"ok": False, "errors": [msg]}, indent=2))
        else:
            print(f"[FAIL] {msg}")
        return 1

    spec = load_asset_spec(SPEC_PATH)
    _check_spec_cap_sync(spec, errors)

    tex_res = verify_world_textures(
        TEX_DIR, spec, errors, pre_import_mode=pre_import_mode, quiet=json_mode
    )
    glb_res = verify_world_glbs(
        WORLD_DIR, spec, errors, pre_import_mode=pre_import_mode, quiet=json_mode
    )
    traffic_res = verify_traffic_suite(
        TRAFFIC_DIR, spec, errors, pre_import_mode=pre_import_mode, quiet=json_mode
    )

    summary_line = _evaluate_stage_and_pool_budgets(spec, tex_res, glb_res, traffic_res, errors)

    if json_mode:
        payload = {
            "ok": len(errors) == 0,
            "standard_rev": spec.get("standard_rev", "ADR-0008 Rev 6.6"),
            "world_textures": len(spec["expected_world_textures"]),
            "world_glbs": len(spec["expected_world_glbs"]),
            "traffic_textures": len(spec["expected_traffic_textures"]),
            "traffic_glbs": len(spec["expected_traffic_glbs"]),
            "world_tex_vram_mb": round(tex_res["est_vram_mb"], 2),
            "world_tex_vram_cap_mb": float(spec["caps"]["world_tex_vram_cap_mb"]),
            "world_disk_mb": round(glb_res["total_all_mb"], 2),
            "world_disk_cap_mb": float(spec["caps"]["world_disk_cap_mb"]),
            "world_glb_mb": round(glb_res["glb_mb"], 2),
            "world_glb_tris": glb_res["total_tris"],
            "traffic_glb_mb": round(traffic_res["traffic_mb"], 2),
            "traffic_glb_tris": traffic_res["traffic_tris"],
            "summary_line": summary_line,
            "errors": errors,
        }
        print(json.dumps(payload, indent=2))
        return 0 if not errors else 1

    print("\n=== 3. Total World VN + Base Traffic Payload Summary (ADR-0008 Rev 6.6) ===")
    print("  " + summary_line)

    if errors:
        print("\n[FAIL] Verification Errors:")
        for e in errors:
            print("  -", e)
        return 1

    print(
        f"\n[PASS] ALL {len(spec['expected_world_glbs'])} WORLD VN GLBs + "
        f"{len(spec['expected_traffic_glbs'])} BASE TRAFFIC GLBs + "
        f"{len(spec['expected_world_textures'])} WORLD VN + "
        f"{len(spec['expected_traffic_textures'])} AUTO ATLAS SQUARE POT PBR TEXTURES PASSED 100% OF REV 6.6 CHECKS!"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
