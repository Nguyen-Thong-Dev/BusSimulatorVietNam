#!/usr/bin/env python3
"""Tiered Godot Headless CI Test Runner & Smart Impact Mapper (ADR-0007 / v0.2.9).

Pure Python stdlib runner supporting:
  --tier smoke    : Fast Core Smoke Suite only (< 60s).
  --tier changed  : Smart path-to-suite impact mapping via git diff or --files.
  --tier domains  : All domain + historical audit suites (excluding smoke).
  --tier all      : Full canonical suite (smoke + domains).

On Windows (without --godot-bin), delegates every Godot run to
tools/ci/run_godot_guarded.ps1 (ADR-0003 timeout & leak guard).
On Linux/macOS (or with explicit --godot-bin), runs Godot directly with
subprocess timeout and identical fatal-error / leak detection.
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
GUARDED_GODOT_PS1 = os.path.join(REPO_ROOT, "tools", "ci", "run_godot_guarded.ps1")

SMOKE_SUITE = "tests/smoke/test_core_smoke.gd"

# Strict canonical order for all domain + audit suites (including 44th Mobile-Only & UI Matrix suite).
CANONICAL_DOMAIN_SUITES = (
    "tests/domains/test_dlc_registry.gd",
    "tests/domains/test_architecture_facades.gd",
    "tests/audit/test_wave0_studio_boot.gd",
    "tests/audit/test_wave1_v0112_bluesky_physics.gd",
    "tests/audit/test_wave2_v0113_toe3_graphics.gd",
    "tests/audit/test_wave3_v0115_heavy_physics.gd",
    "tests/audit/test_wave4_v0116_ui_overhaul.gd",
    "tests/domains/test_ui_v0118_mobile_redesign.gd",
    "tests/domains/test_v0119_camera_physics_ui.gd",
    "tests/domains/test_v0120_cockpit_realism.gd",
    "tests/domains/test_v0121_core_driving_lifecycle.gd",
    "tests/domains/test_v0122_settings_daynight_dlc.gd",
    "tests/domains/test_v0123_onboarding_photo_map.gd",
    "tests/domains/test_v0124_audio_overhaul.gd",
    "tests/domains/test_v0125_ui_streamline.gd",
    "tests/domains/test_v0126_menu_bgm.gd",
    "tests/domains/test_v0127_cockpit_hud_ergonomics.gd",
    "tests/domains/test_v020_real_map_seg01.gd",
    "tests/domains/test_v0128_toe3_graphics_pbr.gd",
    "tests/domains/test_v024_seamless_terrain_junctions.gd",
    "tests/domains/test_v025_mobile_perf_lighting.gd",
    "tests/domains/test_v026_toe3_dlc_pipeline.gd",
    "tests/domains/test_seg02_km01_multisector.gd",
    "tests/domains/test_seg02_km02_bon_nuoc.gd",
    "tests/domains/test_v029_scaling_architecture.gd",
    "tests/domains/test_seg02b_km03_tam_hiep.gd",
    "tests/domains/test_seg02b_km04_amata.gd",
    "tests/domains/test_seg02b_km05_dau_giay.gd",
    "tests/domains/test_v0214_visual_realism_rev63.gd",
    "tests/domains/test_v0215_rev64_pbr_vehicles.gd",
    "tests/domains/test_seg03_km01_kiemtan.gd",
    "tests/domains/test_seg03_km02_langa.gd",
    "tests/domains/test_v0218_engine_realism_rev65.gd",
    "tests/domains/test_seg03_km03_dabachong.gd",
    "tests/domains/test_v0220_dabachong_geology_overhaul.gd",
    "tests/domains/test_seg04_km01_tanphu.gd",
    "tests/domains/test_seg04_km02_madagui.gd",
    "tests/domains/test_v0223_graphics_overhaul_rev66.gd",
    "tests/domains/test_seg04_km03_deochuoi.gd",
    "tests/domains/test_v0225_seg01_02_rev66_overhaul.gd",
    "tests/domains/test_v0227_sa01_03_depth_overhaul.gd",
    "tests/domains/test_seg05_km01_baoloc_foot.gd",
    "tests/domains/test_mobile_only_and_ui_matrix.gd",
)

SUITE_LABELS = {
    "tests/smoke/test_core_smoke.gd": "Core Smoke Suite (ADR-0007 Fast Tier)",
    "tests/domains/test_dlc_registry.gd": "Domain: DLC Manager & Content Registry",
    "tests/domains/test_architecture_facades.gd": "Domain: Thin Facade Architecture Parity",
    "tests/audit/test_wave0_studio_boot.gd": "Wave 0: Studio Boot Smoke Gate",
    "tests/audit/test_wave1_v0112_bluesky_physics.gd": "Wave 1: v0.1.12 BlueSky 45 Physics & Cockpit",
    "tests/audit/test_wave2_v0113_toe3_graphics.gd": "Wave 2: v0.1.13 TOE3 Graphics",
    "tests/audit/test_wave3_v0115_heavy_physics.gd": "Wave 3: v0.1.15 Heavy-Coach Physics & ECAS",
    "tests/audit/test_wave4_v0116_ui_overhaul.gd": "Wave 4: v0.1.16 BUSSID UI & Bilingual",
    "tests/domains/test_ui_v0118_mobile_redesign.gd": "Domain: v0.1.18 Mobile UI/UX Pro Redesign",
    "tests/domains/test_v0119_camera_physics_ui.gd": "Domain: v0.1.19 Camera, Seat/Mirrors & Physics",
    "tests/domains/test_v0120_cockpit_realism.gd": "Domain: v0.1.20 Cockpit Realism PBR",
    "tests/domains/test_v0121_core_driving_lifecycle.gd": "Domain: v0.1.21 Core Driving & Lifecycle",
    "tests/domains/test_v0122_settings_daynight_dlc.gd": "Domain: v0.1.22 Settings, Day/Night & DLC UI",
    "tests/domains/test_v0123_onboarding_photo_map.gd": "Domain: v0.1.23 Onboarding, Photo & Full Map",
    "tests/domains/test_v0124_audio_overhaul.gd": "Domain: v0.1.24 Audio Overhaul v4",
    "tests/domains/test_v0125_ui_streamline.gd": "Domain: v0.1.25 UI/UX Streamline",
    "tests/domains/test_v0126_menu_bgm.gd": "Domain: v0.1.26 Electronic Menu BGM",
    "tests/domains/test_v0127_cockpit_hud_ergonomics.gd": "Domain: v0.1.27 Cockpit/HUD Ergonomics",
    "tests/domains/test_v020_real_map_seg01.gd": "Domain: v0.2.0 Real-World Map Engine v2 & seg_01",
    "tests/domains/test_v0128_toe3_graphics_pbr.gd": "Domain: v0.1.28 TOE3 Graphics & World PBR",
    "tests/domains/test_v024_seamless_terrain_junctions.gd": "Domain: v0.2.4 Seamless Terrain & Junctions",
    "tests/domains/test_v025_mobile_perf_lighting.gd": "Domain: v0.2.5 Mobile FPS & Night Lighting",
    "tests/domains/test_v026_toe3_dlc_pipeline.gd": "Domain: v0.2.6 TOE3 Modular Kit & Mobile-Only DLC",
    "tests/domains/test_seg02_km01_multisector.gd": "Domain: v0.2.7 Multi-Sector rt01 seg_02 Km 01",
    "tests/domains/test_seg02_km02_bon_nuoc.gd": "Domain: v0.2.8 seg_02 Km 02 Nga Tu Bon Nuoc",
    "tests/domains/test_v029_scaling_architecture.gd": "Domain: v0.2.9 Scaling Architecture, Floating-Origin & World Catalogs",
    "tests/domains/test_seg02b_km03_tam_hiep.gd": "Domain: v0.2.11 seg_02b Km 03 Ham Chui & Vong Xoay Tam Hiep",
    "tests/domains/test_seg02b_km04_amata.gd": "Domain: v0.2.12 seg_02b Km 04 Nga Tu Amata & Cong KCN Amata",
    "tests/domains/test_seg02b_km05_dau_giay.gd": "Domain: v0.2.13 seg_02b Km 05 BOT Trang Bom & Nga Tu Dau Giay -> QL.20",
    "tests/domains/test_v0214_visual_realism_rev63.gd": "Domain: v0.2.14 ADR-0008 Rev 6.3 Visual Realism, Belt-1 Shadows & Riverbanks",
    "tests/domains/test_v0215_rev64_pbr_vehicles.gd": "Domain: v0.2.15 ADR-0008 Rev 6.4 PBR Normals, Hybrid 3D Vehicles & Thin Facade",
    "tests/domains/test_seg03_km01_kiemtan.gd": "Domain: v0.2.16 seg_03_ql20_langa Km 01 QL.20 Rung Cao Su -> Pho Cho Kiem Tan",
    "tests/domains/test_seg03_km02_langa.gd": "Domain: v0.2.17 seg_03_ql20_langa Km 02 Pho Cho La Nga -> Cau La Nga & Lang Be Ho Tri An",
    "tests/domains/test_v0218_engine_realism_rev65.gd": "Domain: v0.2.18 ADR-0008 Rev 6.5 Engine-Enforced Realism, Foliage Shader & Look-Dev Gate",
    "tests/domains/test_seg03_km03_dabachong.gd": "Domain: v0.2.19 seg_03_ql20_langa Km 03 Da Ba Chong & TT. Dinh Quan + 5/5 P2 Guards",
    "tests/domains/test_v0220_dabachong_geology_overhaul.gd": "Domain: v0.2.20 BSVN-040 Da Ba Chong Geological & Triplanar Rock Realism Overhaul",
    "tests/domains/test_seg04_km01_tanphu.gd": "Domain: v0.2.21 BSVN-041 seg_04_tanphu_madagui Km 01 Vuon Trai Cay & TT. Tan Phu (19.10 km)",
    "tests/domains/test_seg04_km02_madagui.gd": "Domain: v0.2.22 BSVN-042 seg_04_tanphu_madagui Km 02 Ranh Gioi Lam Dong & Madagui (20.76 km)",
    "tests/domains/test_v0223_graphics_overhaul_rev66.gd": "Domain: v0.2.23 BSVN-043 ADR-0008 Rev 6.6 6-Pillar Comprehensive Graphics Overhaul",
    "tests/domains/test_seg04_km03_deochuoi.gd": "Domain: v0.2.24 BSVN-044 seg_04_tanphu_madagui Km 03 Deo Chuoi Mountain Pass (22.92 km)",
    "tests/domains/test_v0225_seg01_02_rev66_overhaul.gd": "Domain: v0.2.25 BSVN-045 seg_01-seg_02b ADR-0008 Rev 6.6 Realism Overhaul (0.00-13.00 km)",
    "tests/domains/test_v0227_sa01_03_depth_overhaul.gd": "Domain: v0.2.27 BSVN-046 SA_01..03 Universal Ground-Snap, Zero-Clip & 3-Layer Depth Overhaul",
    "tests/domains/test_seg05_km01_baoloc_foot.gd": "Domain: v0.2.28 BSVN-047 seg_05_deo_baoloc Km 01 TT. Da M'ri -> Cau Da M'Re -> Chan Deo Bao Loc (24.58 km)",
    "tests/domains/test_mobile_only_and_ui_matrix.gd": "Domain: 100% Mobile-Only Runtime, MobileSafeArea & 4-Aspect UI Matrix",
}

MAP_SCALING_SUITES = (
    "tests/domains/test_v020_real_map_seg01.gd",
    "tests/domains/test_v024_seamless_terrain_junctions.gd",
    "tests/domains/test_v025_mobile_perf_lighting.gd",
    "tests/domains/test_v026_toe3_dlc_pipeline.gd",
    "tests/domains/test_seg02_km01_multisector.gd",
    "tests/domains/test_seg02_km02_bon_nuoc.gd",
    "tests/domains/test_v029_scaling_architecture.gd",
    "tests/domains/test_seg02b_km03_tam_hiep.gd",
    "tests/domains/test_seg02b_km04_amata.gd",
    "tests/domains/test_seg02b_km05_dau_giay.gd",
    "tests/domains/test_v0214_visual_realism_rev63.gd",
    "tests/domains/test_v0215_rev64_pbr_vehicles.gd",
    "tests/domains/test_seg03_km01_kiemtan.gd",
    "tests/domains/test_seg03_km02_langa.gd",
    "tests/domains/test_v0218_engine_realism_rev65.gd",
    "tests/domains/test_seg03_km03_dabachong.gd",
    "tests/domains/test_v0220_dabachong_geology_overhaul.gd",
    "tests/domains/test_seg04_km01_tanphu.gd",
    "tests/domains/test_seg04_km02_madagui.gd",
    "tests/domains/test_v0223_graphics_overhaul_rev66.gd",
    "tests/domains/test_seg04_km03_deochuoi.gd",
    "tests/domains/test_v0225_seg01_02_rev66_overhaul.gd",
    "tests/domains/test_v0227_sa01_03_depth_overhaul.gd",
    "tests/domains/test_seg05_km01_baoloc_foot.gd",
    "tests/domains/test_architecture_facades.gd",
)

ROAD_LEGACY_SUITES = (
    "tests/audit/test_wave2_v0113_toe3_graphics.gd",
    "tests/domains/test_v0128_toe3_graphics_pbr.gd",
    "tests/domains/test_v020_real_map_seg01.gd",
    "tests/domains/test_v024_seamless_terrain_junctions.gd",
    "tests/domains/test_v025_mobile_perf_lighting.gd",
    "tests/domains/test_v029_scaling_architecture.gd",
    "tests/domains/test_v0214_visual_realism_rev63.gd",
    "tests/domains/test_v0215_rev64_pbr_vehicles.gd",
    "tests/domains/test_v0223_graphics_overhaul_rev66.gd",
    "tests/domains/test_architecture_facades.gd",
)

GAMEPLAY_SUITES = (
    "tests/audit/test_wave1_v0112_bluesky_physics.gd",
    "tests/audit/test_wave3_v0115_heavy_physics.gd",
    "tests/domains/test_v0119_camera_physics_ui.gd",
    "tests/domains/test_v0120_cockpit_realism.gd",
    "tests/domains/test_v0121_core_driving_lifecycle.gd",
    "tests/domains/test_v0127_cockpit_hud_ergonomics.gd",
    "tests/domains/test_v029_scaling_architecture.gd",
    "tests/domains/test_v0223_graphics_overhaul_rev66.gd",
    "tests/domains/test_mobile_only_and_ui_matrix.gd",
    "tests/domains/test_architecture_facades.gd",
)

UI_SUITES = (
    "tests/audit/test_wave4_v0116_ui_overhaul.gd",
    "tests/domains/test_ui_v0118_mobile_redesign.gd",
    "tests/domains/test_v0119_camera_physics_ui.gd",
    "tests/domains/test_v0122_settings_daynight_dlc.gd",
    "tests/domains/test_v0123_onboarding_photo_map.gd",
    "tests/domains/test_v0125_ui_streamline.gd",
    "tests/domains/test_v0127_cockpit_hud_ergonomics.gd",
    "tests/domains/test_v029_scaling_architecture.gd",
    "tests/domains/test_v0218_engine_realism_rev65.gd",
    "tests/domains/test_mobile_only_and_ui_matrix.gd",
    "tests/domains/test_architecture_facades.gd",
)

AUDIO_SUITES = (
    "tests/domains/test_v0124_audio_overhaul.gd",
    "tests/domains/test_v0126_menu_bgm.gd",
    "tests/domains/test_v0127_cockpit_hud_ergonomics.gd",
    "tests/domains/test_architecture_facades.gd",
)

ENV_LIGHTING_SUITES = (
    "tests/audit/test_wave2_v0113_toe3_graphics.gd",
    "tests/domains/test_v0122_settings_daynight_dlc.gd",
    "tests/domains/test_v0128_toe3_graphics_pbr.gd",
    "tests/domains/test_v025_mobile_perf_lighting.gd",
    "tests/domains/test_v0214_visual_realism_rev63.gd",
    "tests/domains/test_v0218_engine_realism_rev65.gd",
    "tests/domains/test_v0223_graphics_overhaul_rev66.gd",
    "tests/domains/test_seg04_km03_deochuoi.gd",
    "tests/domains/test_v0225_seg01_02_rev66_overhaul.gd",
    "tests/domains/test_v0227_sa01_03_depth_overhaul.gd",
    "tests/domains/test_seg05_km01_baoloc_foot.gd",
    "tests/domains/test_mobile_only_and_ui_matrix.gd",
    "tests/domains/test_architecture_facades.gd",
)

DLC_DATA_SUITES = (
    "tests/domains/test_dlc_registry.gd",
    "tests/domains/test_v0122_settings_daynight_dlc.gd",
    "tests/domains/test_v026_toe3_dlc_pipeline.gd",
    "tests/domains/test_v029_scaling_architecture.gd",
)

HIGH_BLAST_EXACT = {
    "project.godot",
    "export_presets.cfg",
    "scenes/main.gd",
    "scenes/main.tscn",
    "scenes/bootsplash.gd",
    "scenes/bootsplash.tscn",
}

HIGH_BLAST_PREFIXES = (
    "core/",
    "shaders/",
    "docs/studio/contracts/",
    "scenes/boot/",
    "scenes/main/",
)

SMOKE_ONLY_PREFIXES = (
    "tools/map_pipeline/",
    "tools/blender/",
    "tools/audio/",
    "tools/studio/",
    "tools/ci/",
    "docs/",
    ".agents/",
    ".github/",
)

FATAL_GODOT_RE = re.compile(
    r"(SCRIPT ERROR:|Parse Error:|Failed to load script|CrashHandlerException|"
    r"Vulkan device was lost|ObjectDB instances were leaked|resources still in use at exit)"
)


def _norm_path(raw: str) -> str:
    p = (raw or "").strip().replace("\\", "/")
    while p.startswith("./"):
        p = p[2:]
    if p.lower().startswith("res://"):
        p = p[6:]
    return p.lstrip("/")


def _file_exists(rel_posix: str, repo_root: str = REPO_ROOT) -> bool:
    return os.path.isfile(os.path.join(repo_root, *rel_posix.split("/")))


def get_available_suites(repo_root: str = REPO_ROOT) -> dict:
    """Return existing smoke, domain, and combined suites in strict canonical order."""
    smoke = [SMOKE_SUITE] if _file_exists(SMOKE_SUITE, repo_root) else []
    domains = []
    seen = set(smoke)

    for rel in CANONICAL_DOMAIN_SUITES:
        if rel not in seen and _file_exists(rel, repo_root):
            domains.append(rel)
            seen.add(rel)

    # Auto-discover any future tests/domains/*.gd or tests/audit/test_wave*.gd not yet listed.
    for sub_dir, prefix in (("tests/domains", ""), ("tests/audit", "test_wave")):
        abs_dir = os.path.join(repo_root, *sub_dir.split("/"))
        if not os.path.isdir(abs_dir):
            continue
        for fn in sorted(os.listdir(abs_dir)):
            if not fn.endswith(".gd"):
                continue
            if prefix and not fn.startswith(prefix):
                continue
            rel = f"{sub_dir}/{fn}"
            if rel not in seen:
                domains.append(rel)
                seen.add(rel)

    return {
        "smoke": smoke,
        "domains": domains,
        "all": smoke + domains,
    }


def _git_lines(args: list, repo_root: str) -> tuple:
    try:
        proc = subprocess.run(
            ["git"] + args,
            cwd=repo_root,
            capture_output=True,
            text=True,
            check=False,
            timeout=20,
        )
    except Exception:
        return False, []
    if proc.returncode != 0:
        return False, []
    lines = [_norm_path(ln) for ln in proc.stdout.splitlines() if ln.strip()]
    return True, lines


def detect_changed_files(base_ref: str = "origin/main", repo_root: str = REPO_ROOT) -> tuple:
    """Detect changed repository files relative to base_ref (fallback HEAD~1).
    Returns (files_list_or_None, resolved_ref_or_reason)."""
    candidates = []
    if base_ref:
        candidates.append(base_ref)
    if "HEAD~1" not in candidates:
        candidates.append("HEAD~1")

    collected = []
    seen = set()
    used_ref = ""
    diff_ok = False

    for ref in candidates:
        ok, lines = _git_lines(["diff", "--name-only", f"{ref}...HEAD"], repo_root)
        if not ok:
            ok, lines = _git_lines(["diff", "--name-only", ref, "HEAD"], repo_root)
        if ok:
            diff_ok = True
            used_ref = ref
            for f in lines:
                if f not in seen:
                    seen.add(f)
                    collected.append(f)
            break

    if not diff_ok:
        return None, "git_diff_unavailable"

    # Also include local staged/unstaged changes if running on a dirty dev tree.
    for extra_args in (["diff", "--name-only"], ["diff", "--cached", "--name-only"]):
        ok, lines = _git_lines(extra_args, repo_root)
        if ok:
            for f in lines:
                if f not in seen:
                    seen.add(f)
                    collected.append(f)

    return collected, used_ref


def map_changed_files_to_suites(changed_files, available: dict, repo_root: str = REPO_ROOT) -> tuple:
    """Map a list of changed paths to an ordered list of existing test suites.
    Returns (selected_suites, reasons)."""
    all_suites = available["all"]
    smoke_suites = available["smoke"]
    all_set = set(all_suites)

    if changed_files is None:
        return list(all_suites), ["fallback:all(git_diff_unavailable)"]

    norm_files = [_norm_path(f) for f in changed_files if _norm_path(f)]
    if not norm_files:
        return list(smoke_suites), ["empty_change_set:smoke"]

    selected_set = set(smoke_suites)
    extra_tests = []
    reasons = []

    for rel in norm_files:
        low = rel.lower()

        # 1. High blast radius -> select ALL suites immediately.
        if low in HIGH_BLAST_EXACT or any(low.startswith(p) for p in HIGH_BLAST_PREFIXES):
            return list(all_suites), [f"high_blast:{rel}"]

        # 2. Specific test file -> run that exact test + smoke.
        if low.startswith("tests/") and low.endswith(".gd"):
            if rel in all_set:
                selected_set.add(rel)
                reasons.append(f"test_file:{rel}")
            elif _file_exists(rel, repo_root):
                if rel not in extra_tests:
                    extra_tests.append(rel)
                reasons.append(f"test_file_extra:{rel}")
            continue

        # 3. Map, Base Traffic & scaling domain (ADR-0008 / v0.2.9 / Rev 6.4).
        if (
            low.startswith("world/map/")
            or low.startswith("data/world_catalogs/")
            or low.startswith("world/interact/")
            or low.startswith("data/routes/rt01")
            or low.startswith("data/route_manifests/")
            or low.startswith("assets/world_vn")
            or low.startswith("assets/models/traffic/")
            or low.startswith("assets/routes_baked/rt01")
            or low == "world/worldstreamer.gd"
        ):
            for s in MAP_SCALING_SUITES:
                if s in all_set:
                    selected_set.add(s)
            reasons.append(f"map_scaling:{rel}")
            continue

        # 3b. seg_03_ql20 / Da Ba Chong geological & pipeline builders -> Km 03 + v0.2.20 geology suites.
        if (
            "seg_03_ql20/" in low
            or ("dabachong" in low and not low.startswith("docs/"))
        ):
            for s in (
                "tests/domains/test_seg03_km03_dabachong.gd",
                "tests/domains/test_v0220_dabachong_geology_overhaul.gd",
            ):
                if s in all_set:
                    selected_set.add(s)
            reasons.append(f"dabachong_geology:{rel}")
            continue

        # 3c. seg_04_tanphu / Tan Phu, Madagui & Deo Chuoi Km 01-03 pipeline & asset builders -> Suites 37-38, 40.
        if (
            "seg_04_tanphu/" in low
            or (("tanphu" in low or "madagui" in low or "deochuoi" in low) and not low.startswith("docs/"))
        ):
            for s in (
                "tests/domains/test_seg04_km01_tanphu.gd",
                "tests/domains/test_seg04_km02_madagui.gd",
                "tests/domains/test_seg04_km03_deochuoi.gd",
            ):
                if s in all_set:
                    selected_set.add(s)
            reasons.append(f"seg04_tanphu_madagui_deochuoi:{rel}")
            continue

        # 3d. v0.2.25-v0.2.27 seg_01..seg_03 overhaul & Stage-21/22 builders -> Suites 41-42.
        if (
            not low.startswith("docs/")
            and any(
                tok in low
                for tok in (
                    "seg_01",
                    "seg_02",
                    "seg_02b",
                    "seg_03",
                    "v0225",
                    "v0227",
                    "stage21",
                    "belt23_depth",
                    "spatial_solver",
                    "vn_terrain_splat",
                    "vn_horizon_25d",
                    "riverbridgebuilder",
                    "sectorassetsanitizer",
                )
            )
        ):
            for s_ov in (
                "tests/domains/test_v0225_seg01_02_rev66_overhaul.gd",
                "tests/domains/test_v0227_sa01_03_depth_overhaul.gd",
            ):
                if s_ov in all_set:
                    selected_set.add(s_ov)
            reasons.append(f"v0225_v0227_sa01_03_overhaul:{rel}")
            continue

        # 4. Legacy road / rt00 domain.
        if (
            low.startswith("world/road/")
            or low == "world/roadbuilder.gd"
            or low.startswith("data/routes/rt00")
            or low.startswith("assets/routes_baked/rt00")
        ):
            for s in ROAD_LEGACY_SUITES:
                if s in all_set:
                    selected_set.add(s)
            reasons.append(f"road_legacy:{rel}")
            continue

        # 5. Gameplay (physics, cockpit, camera, bus).
        if low.startswith("gameplay/") or low.startswith("assets/models/buses/"):
            for s in GAMEPLAY_SUITES:
                if s in all_set:
                    selected_set.add(s)
            reasons.append(f"gameplay:{rel}")
            continue

        # 6. UI & MainMenu.
        if low.startswith("ui/") or low.startswith("scenes/mainmenu"):
            for s in UI_SUITES:
                if s in all_set:
                    selected_set.add(s)
            reasons.append(f"ui:{rel}")
            continue

        # 7. Audio.
        if low.startswith("world/audio/") or low == "world/audiomanager.gd" or low.startswith("assets/audio/"):
            for s in AUDIO_SUITES:
                if s in all_set:
                    selected_set.add(s)
            reasons.append(f"audio:{rel}")
            continue

        # 8. Environment / lighting.
        if low.startswith("world/env/") or low == "world/environmentlighting.gd":
            for s in ENV_LIGHTING_SUITES:
                if s in all_set:
                    selected_set.add(s)
            reasons.append(f"env_lighting:{rel}")
            continue

        # 9. DLC manifest / pack builder / core content catalogs.
        if (
            low in ("dlc_manifest.json", "data/buses.json", "data/routes.json", "data/economy.json")
            or low.startswith("tools/pipeline/build_")
        ):
            for s in DLC_DATA_SUITES:
                if s in all_set:
                    selected_set.add(s)
            reasons.append(f"dlc_data:{rel}")
            continue

        # 10. Tools / map pipeline / docs / metadata only -> fast smoke only.
        if (
            any(low.startswith(p) for p in SMOKE_ONLY_PREFIXES)
            or low.endswith(".md")
            or low in (".gitignore", "apps.json")
        ):
            reasons.append(f"smoke_only:{rel}")
            continue

        # 11. Any other unmapped runtime script/scene -> smoke + facade parity.
        if low.endswith((".gd", ".tscn", ".tres")):
            if "tests/domains/test_architecture_facades.gd" in all_set:
                selected_set.add("tests/domains/test_architecture_facades.gd")
            reasons.append(f"other_runtime:{rel}")
        else:
            reasons.append(f"smoke_default:{rel}")

    ordered = [s for s in all_suites if s in selected_set]
    for extra in extra_tests:
        if extra not in ordered:
            ordered.append(extra)
    return ordered, reasons


def select_suites(
    tier: str,
    base_ref: str = "origin/main",
    explicit_files=None,
    repo_root: str = REPO_ROOT,
) -> dict:
    """Resolve the exact ordered suite list for a given tier."""
    available = get_available_suites(repo_root)
    if tier == "smoke":
        return {
            "tier": tier,
            "base_ref": "",
            "changed_files": [],
            "reasons": ["tier:smoke"],
            "suites": list(available["smoke"]),
        }
    if tier == "domains":
        return {
            "tier": tier,
            "base_ref": "",
            "changed_files": [],
            "reasons": ["tier:domains"],
            "suites": list(available["domains"]),
        }
    if tier == "all":
        return {
            "tier": tier,
            "base_ref": "",
            "changed_files": [],
            "reasons": ["tier:all"],
            "suites": list(available["all"]),
        }

    # tier == "changed"
    if explicit_files is not None:
        changed_files = explicit_files
        resolved_ref = "explicit:--files"
    else:
        changed_files, resolved_ref = detect_changed_files(base_ref=base_ref, repo_root=repo_root)

    selected, reasons = map_changed_files_to_suites(changed_files, available, repo_root=repo_root)
    return {
        "tier": tier,
        "base_ref": resolved_ref,
        "changed_files": changed_files if changed_files is not None else [],
        "reasons": reasons,
        "suites": selected,
    }


def _ps_quote(val: str) -> str:
    return "'" + val.replace("'", "''") + "'"


def _resolve_godot_bin(explicit_bin: str) -> str:
    if explicit_bin:
        return explicit_bin
    env_bin = os.environ.get("GODOT_BIN", "").strip()
    if env_bin:
        return env_bin
    linux_default = "/tmp/godot/Godot_v4.7.2-stable_linux.x86_64"
    if os.path.isfile(linux_default):
        return linux_default
    for name in ("godot4", "godot"):
        found = shutil.which(name)
        if found:
            return found
    return ""


def run_suite(
    suite_rel: str,
    godot_bin: str = "",
    timeout_sec: int = 120,
    repo_root: str = REPO_ROOT,
) -> dict:
    """Execute one Godot headless test script with timeout and leak/error guards."""
    res_script = f"res://{suite_rel}"
    t0 = time.monotonic()
    heavy_min = 240 if suite_rel.endswith("test_wave3_v0115_heavy_physics.gd") else (
        180 if suite_rel.endswith("test_wave1_v0112_bluesky_physics.gd") else 0
    )
    timeout_sec = max(int(timeout_sec), heavy_min)

    if not godot_bin and os.name == "nt":
        if not os.path.isfile(GUARDED_GODOT_PS1):
            return {
                "suite": suite_rel,
                "ok": False,
                "returncode": 2,
                "elapsed_sec": 0.0,
                "error": f"Missing guarded runner: {GUARDED_GODOT_PS1}",
            }
        ps_expr = (
            f"& {_ps_quote(GUARDED_GODOT_PS1)} "
            f"-ProjectPath {_ps_quote(repo_root)} "
            f"-TimeoutSec {int(timeout_sec)} "
            f"-GodotArgs @('--headless','--audio-driver','Dummy','--script',{_ps_quote(res_script)})"
        )
        cmd = [
            "powershell",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-Command",
            ps_expr,
        ]
        try:
            proc = subprocess.run(
                cmd,
                cwd=repo_root,
                capture_output=True,
                text=True,
                check=False,
                timeout=int(timeout_sec) + 30,
            )
            elapsed = round(time.monotonic() - t0, 2)
            out_text = (proc.stdout or "") + ("\n" + proc.stderr if proc.stderr else "")
            ok = proc.returncode == 0
            return {
                "suite": suite_rel,
                "ok": ok,
                "returncode": proc.returncode,
                "elapsed_sec": elapsed,
                "output": out_text.strip(),
            }
        except subprocess.TimeoutExpired:
            return {
                "suite": suite_rel,
                "ok": False,
                "returncode": 124,
                "elapsed_sec": round(time.monotonic() - t0, 2),
                "output": f"[TIMEOUT] Suite exceeded {timeout_sec}s: {suite_rel}",
            }

    resolved_bin = _resolve_godot_bin(godot_bin)
    if not resolved_bin:
        return {
            "suite": suite_rel,
            "ok": False,
            "returncode": 2,
            "elapsed_sec": 0.0,
            "output": "[ERROR] Godot binary not found (pass --godot-bin or set GODOT_BIN).",
        }

    cmd = [
        resolved_bin,
        "--headless",
        "--audio-driver",
        "Dummy",
        "--path",
        repo_root,
        "--script",
        res_script,
    ]
    try:
        proc = subprocess.run(
            cmd,
            cwd=repo_root,
            capture_output=True,
            text=True,
            check=False,
            timeout=int(timeout_sec),
        )
        elapsed = round(time.monotonic() - t0, 2)
        combined = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
        code = proc.returncode
        if code == 0 and FATAL_GODOT_RE.search(combined):
            code = 1
        return {
            "suite": suite_rel,
            "ok": code == 0,
            "returncode": code,
            "elapsed_sec": elapsed,
            "output": combined,
        }
    except subprocess.TimeoutExpired:
        return {
            "suite": suite_rel,
            "ok": False,
            "returncode": 124,
            "elapsed_sec": round(time.monotonic() - t0, 2),
            "output": f"[TIMEOUT] Godot exceeded {timeout_sec}s for {suite_rel}",
        }


def _parse_files_arg(raw_files) -> list:
    if raw_files is None:
        return None
    out = []
    for item in raw_files:
        for tok in str(item).split(","):
            norm = _norm_path(tok)
            if norm:
                out.append(norm)
    return out


def parse_shard_spec(raw: str) -> tuple:
    """Parse '--shard I/N' (1-indexed, 1 <= I <= N). Returns (shard_index, shard_total)."""
    spec = (raw or "").strip()
    m = re.match(r"^(\d+)\s*/\s*(\d+)$", spec)
    if not m:
        raise ValueError(f"Expected shard format 'I/N' (e.g. 1/4), got {raw!r}")
    shard_index = int(m.group(1))
    shard_total = int(m.group(2))
    if shard_total < 1 or shard_index < 1 or shard_index > shard_total:
        raise ValueError(
            f"Shard index out of range: {shard_index}/{shard_total} (requires 1 <= I <= N, N >= 1)"
        )
    return shard_index, shard_total


def shard_suites(suites: list, shard_index: int, shard_total: int) -> list:
    """Partition suites across shard_total shards using balanced round-robin (1-indexed)."""
    if shard_total < 1 or shard_index < 1 or shard_index > shard_total:
        raise ValueError(
            f"Invalid shard slice {shard_index}/{shard_total} (requires 1 <= shard_index <= shard_total)"
        )
    return [s for i, s in enumerate(suites) if (i % shard_total) == (shard_index - 1)]


def parse_args(argv: list) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Tiered Godot 4.7.2 Headless CI Test Runner for Bus Simulator Viet Nam."
    )
    parser.add_argument(
        "--tier",
        choices=("smoke", "changed", "domains", "all"),
        default="smoke",
        help="Test tier to execute (smoke|changed|domains|all; default: smoke)",
    )
    parser.add_argument(
        "--base-ref",
        default="origin/main",
        help="Git base ref for --tier changed diff (default: origin/main, fallback: HEAD~1)",
    )
    parser.add_argument(
        "--files",
        nargs="*",
        default=None,
        help="Explicit changed-file list (space or comma separated) for deterministic --tier changed runs",
    )
    parser.add_argument(
        "--shard",
        default="",
        help="Optional parallel CI shard slice 'I/N' (1-indexed, e.g. 1/4..4/4)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print selected suites without executing Godot",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON summary to stdout",
    )
    parser.add_argument(
        "--godot-bin",
        default="",
        help="Path to Godot binary (on Windows defaults to tools/ci/run_godot_guarded.ps1)",
    )
    parser.add_argument(
        "--timeout-sec",
        type=int,
        default=120,
        help="Per-suite timeout in seconds (default: 120)",
    )
    return parser.parse_args(argv)


def main(argv: list = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    if args.timeout_sec <= 0:
        print(f"[FAIL] --timeout-sec must be > 0 (got {args.timeout_sec})", file=sys.stderr)
        return 2

    shard_index = 1
    shard_total = 1
    shard_label = ""
    if args.shard:
        try:
            shard_index, shard_total = parse_shard_spec(args.shard)
        except ValueError as exc:
            print(f"[FAIL] Invalid --shard: {exc}", file=sys.stderr)
            return 2
        shard_label = f"{shard_index}/{shard_total}"

    explicit_files = _parse_files_arg(args.files)
    plan = select_suites(
        tier=args.tier,
        base_ref=args.base_ref,
        explicit_files=explicit_files,
        repo_root=REPO_ROOT,
    )
    all_selected = plan["suites"]
    suites = shard_suites(all_selected, shard_index, shard_total) if args.shard else list(all_selected)

    if args.dry_run:
        payload = {
            "dry_run": True,
            "tier": plan["tier"],
            "base_ref": plan["base_ref"],
            "changed_files": plan["changed_files"],
            "reasons": plan["reasons"],
            "shard": shard_label,
            "shard_index": shard_index,
            "shard_total": shard_total,
            "total_suite_count": len(all_selected),
            "suite_count": len(suites),
            "suites": suites,
        }
        if args.json:
            print(json.dumps(payload, indent=2))
        else:
            shard_part = f" shard={shard_label} (total={len(all_selected)})" if shard_label else ""
            print(
                f"[DRY-RUN] tier={plan['tier']} base_ref={plan['base_ref'] or 'n/a'}{shard_part} "
                f"selected={len(suites)} suite(s)"
            )
            for idx, s in enumerate(suites, 1):
                lbl = SUITE_LABELS.get(s, s)
                print(f"  [{idx}/{len(suites)}] {s} -- {lbl}")
            sum_shard = f" shard={shard_label}" if shard_label else ""
            print(f"SUMMARY: dry_run=true tier={plan['tier']}{sum_shard} suites={len(suites)}")
        return 0

    if not all_selected:
        print(f"[FAIL] No test suites found for tier '{plan['tier']}'.")
        return 1

    if not suites and shard_label:
        if args.json:
            print(json.dumps({
                "dry_run": False,
                "tier": plan["tier"],
                "base_ref": plan["base_ref"],
                "shard": shard_label,
                "shard_index": shard_index,
                "shard_total": shard_total,
                "total_suite_count": len(all_selected),
                "suite_count": 0,
                "passed": 0,
                "failed": 0,
                "elapsed_sec": 0.0,
                "results": [],
            }, indent=2))
        else:
            print(f"[PASS] Shard {shard_label} has 0 assigned suites (total={len(all_selected)}); nothing to run.")
            print(f"SUMMARY: tier={plan['tier']} shard={shard_label} passed=0/0 failed=0 elapsed=0.00s")
        return 0

    t_start = time.monotonic()
    results = []
    passed = 0
    failed = 0

    if not args.json:
        shard_part = f", shard={shard_label} of {len(all_selected)}" if shard_label else ""
        print(
            f"[RUNNER] Executing tier={plan['tier']} ({len(suites)} suite(s){shard_part}, "
            f"timeout={args.timeout_sec}s)"
        )

    for idx, suite_rel in enumerate(suites, 1):
        lbl = SUITE_LABELS.get(suite_rel, suite_rel)
        if not args.json:
            print(f"\n[{idx}/{len(suites)}] Running {suite_rel} ({lbl})...")
        res = run_suite(
            suite_rel=suite_rel,
            godot_bin=args.godot_bin,
            timeout_sec=args.timeout_sec,
            repo_root=REPO_ROOT,
        )
        results.append({
            "suite": res["suite"],
            "ok": res["ok"],
            "returncode": res["returncode"],
            "elapsed_sec": res["elapsed_sec"],
        })
        if res["ok"]:
            passed += 1
            if not args.json:
                print(f"  [PASS] {suite_rel} ({res['elapsed_sec']:.2f}s)")
        else:
            failed += 1
            if not args.json:
                print(f"  [FAIL] {suite_rel} (rc={res['returncode']}, {res['elapsed_sec']:.2f}s)")
                if res.get("output"):
                    for line in res["output"].splitlines()[-40:]:
                        print(f"    | {line}")

    total_elapsed = round(time.monotonic() - t_start, 2)
    if args.json:
        print(json.dumps({
            "dry_run": False,
            "tier": plan["tier"],
            "base_ref": plan["base_ref"],
            "shard": shard_label,
            "shard_index": shard_index,
            "shard_total": shard_total,
            "total_suite_count": len(all_selected),
            "suite_count": len(suites),
            "passed": passed,
            "failed": failed,
            "elapsed_sec": total_elapsed,
            "results": results,
        }, indent=2))
    else:
        sum_shard = f" shard={shard_label}" if shard_label else ""
        print(
            f"\nSUMMARY: tier={plan['tier']}{sum_shard} passed={passed}/{len(suites)} "
            f"failed={failed} elapsed={total_elapsed:.2f}s"
        )
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
