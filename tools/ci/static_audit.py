#!/usr/bin/env python3
"""Thin Facade (< 400 L) for Bus Simulator Viet Nam Static Audit (ADR-0007 + ADR-0008 Rev 6.6).

Delegates all domain checks to modular packages under tools/ci/audit/ (each <= 500 L):
  - common.py            : shared constants, image dim reader, GLB header & comment utilities
  - repo_scan.py         : 0-Emoji, JSON, GLB, UID, VRAM PoT, GDScript lines, required paths/boot
  - assets_and_vram.py   : Rev 6.4/6.6 PBR Normal & 7 Base Traffic GLB contract gates
  - dlc_and_export.py    : 3-Tier Mobile Size Traffic Light, Asset-Only DLC policy, export_presets.cfg
  - i18n_and_docs.py     : JSON Localization parity, Context Freshness, Thin Facades
  - rule_consistency.py  : ADR-0008 Rev 6.6 Rule Consistency Gate synced to core/GameConstants.gd
  - map_survey.py        : Stage A survey_evidence & SHA-256 anti-spoofing gate
  - map_lamps.py         : Rev 6.5 [LAMP_ARM_ORIENTATION] curved/bridge streetlamp gate
  - map_spatial.py       : [MAP_SEAM] & [REV67_ZERO_FLOAT_CLIP] spatial checks
  - map_rev66.py         : zero retro boxes, Rev 6.1..6.6 map standard, neutrality & imports
  - sector_vram_guard.py : Per-Sector & Adjacent-Pair VRAM Footprint Guard + Top 5 culprits
  - zero_drift.py        : 2-Layer Zero-Drift CI Lock (plugin rules + live studio docs)
  - shader_and_mobile_guard.py : Adreno/Metal shader portability, Mobile-Only & blast-radius guards
  - audio_dsp_guard.py   : Pure-Python/numpy WAV DSP & Ogg Vorbis container integrity guard
"""

import os
import sys

_CI_DIR = os.path.dirname(os.path.abspath(__file__))
if _CI_DIR not in sys.path:
    sys.path.insert(0, _CI_DIR)

from audit.assets_and_vram import (  # noqa: E402, F401
    REV64_REQUIRED_TRAFFIC_GLBS,
    _check_rev64_pbr_normal_gate,
    _check_rev64_vehicle_quality_gate,
    _scan_pbr_compiler_derive_normal,
)
from audit.common import (  # noqa: E402, F401
    COMPRESS_MODE2_RE,
    EMOJI_RE,
    FORBIDDEN_DLC_EXTS,
    FORBIDDEN_SECRET_EXTS,
    IMPORT_UID_RE,
    JPEG_SOF_MARKERS,
    REPO_ROOT,
    SKIP_DIRS,
    SOURCE_FILE_RE,
    TEXT_EXTS,
    _extract_seg_num,
    _read_image_dims,
    _sha256_file,
    _strip_gd_comment,
    _strip_gd_comments,
    read_glb_json_chunk,
    read_json_file,
    read_project_version,
)
from audit.dlc_and_export import (  # noqa: E402, F401
    DLC_OFFLOADED_HARD_FAIL_MB,
    EXPORTED_ASSETS_HARD_FAIL_MB,
    RUNTIME_OVERHEAD_EST_MB,
    SIZE_AMBER_MAX_MB,
    SIZE_GREEN_MAX_MB,
    SIZE_HARD_FAIL_MB,
    _check_android_export_permissions,
    _check_mobile_size_budget,
    _check_world_catalogs_and_dlc_policy,
    _is_dlc_offloaded_asset,
    _read_export_exclude_filters,
    check_export_presets_file,
)
from audit.i18n_and_docs import (  # noqa: E402, F401
    CORE_THIN_FACADE_MAX_LINES,
    CORE_THIN_FACADE_SCRIPTS,
    GDSCRIPT_HARD_LINES,
    GDSCRIPT_SOFT_LINES,
    GRANDFATHERED_LINE_CAPS,
    I18N_MIN_KEYS,
    MAIN_FACADE_MAX_LINES,
    MAX_ACTIVE_SSOT_BYTES,
    SSOT_PROACTIVE_WARN_CAPS,
    _check_context_freshness,
    _check_localization_parity,
    _check_thin_facades,
)
from audit.map_lamps import (  # noqa: E402, F401
    LAMP_ARM_CURB_PROXIMITY_M,
    LAMP_ARM_GRADE_TOL_M,
    LAMP_ARM_MEDIAN_SKIP_M,
    LAMP_ARM_MIN_DOT,
    LAMP_ARM_ORIENTATION_ASSETS,
    _audit_lamp_arm_orientations,
    _check_lamp_arm_orientation,
)
from audit.map_rev66 import (  # noqa: E402, F401
    REV62_BELT23_BLDG_EXACT,
    REV62_BELT23_BLDG_PREFIXES,
    REV62_BELT23_GROVE_EXACT,
    REV62_BELT23_MIN_PER_KM,
    REV63_RIVERBANK_FOLIAGE_ASSETS,
    REV63_RIVERBANK_MIN_FOLIAGE,
    REV63_RIVERBANK_VALID_STYLES,
    REV63_VERTICALITY_ASSETS,
    REV63_VERTICALITY_MIN_CLUSTERS,
    _check_real_map_standard,
    _check_rev62_belt23_depth,
    _check_rev63_riverbank,
    _check_rev63_verticality,
)
from audit.map_spatial import (  # noqa: E402, F401
    VALID_APRON_MATERIALS,
    _check_rev67_zero_float_clip,
    _check_seamless_v2_geometry,
)
from audit.map_survey import _check_survey_evidence  # noqa: E402, F401
from audit.repo_scan import (  # noqa: E402, F401
    check_required_paths_and_registries,
    scan_repo_tree,
)
from audit.rule_consistency import (  # noqa: E402, F401
    _check_rule_consistency_gate,
    _parse_game_constants_budget,
)
from audit.sector_vram_guard import (  # noqa: E402, F401
    PAIR_VRAM_FAIL_MB,
    PAIR_VRAM_WARN_MB,
    SECTOR_VRAM_FAIL_MB,
    SECTOR_VRAM_WARN_MB,
    check_sector_vram_footprints,
)
from audit.audio_dsp_guard import (  # noqa: E402, F401
    AUDIO_SAMPLE_RATE_MAX,
    AUDIO_SAMPLE_RATE_MIN,
    OGG_MAX_CHANNELS,
    OGG_MIN_CHANNELS,
    OGG_MIN_DURATION_SEC,
    WAV_LOOP_MAX_WRAP_STEP,
    WAV_MAX_DC_OFFSET,
    WAV_MAX_PEAK_DBFS,
    WAV_MIN_DURATION_SEC,
    WAV_MIN_RMS_DBFS,
    check_audio_dsp,
    parse_audio_references,
)
from audit.shader_and_mobile_guard import (  # noqa: E402, F401
    APPS_JSON_EXPECTED_BUNDLE_ID,
    APPS_JSON_MAX_SIZE_BYTES,
    MOBILE_FEATURE_ALLOWLIST,
    SHADER_MAX_SAMPLERS,
    SHADER_MAX_VARYINGS,
    SHARED_ENGINE_BLAST_SCRIPTS,
    check_mobile_only_compliance,
    check_shader_portability,
    detect_shared_engine_blast_radius,
)
from audit.zero_drift import (  # noqa: E402, F401
    check_zero_drift,
    check_zero_drift_docs,
    check_zero_drift_plugin,
    measure_live_disk_truth,
)


def _format_sector_vram_line(vram_stats: dict) -> str:
    sec_rows = vram_stats.get("sectors") or []
    pair_rows = vram_stats.get("pairs") or []
    if not sec_rows:
        return "[SECTOR_VRAM] No format_version=2 sectors found."
    sec_parts = [f"{r['sector_id']}={r['vram_mb']:.2f}" for r in sec_rows]
    statuses = [r["status"] for r in sec_rows] + [p["status"] for p in pair_rows]
    overall = "FAIL" if "FAIL" in statuses else ("WARN" if "WARN" in statuses else "PASS")
    max_p_label = vram_stats.get("max_pair_label", "none")
    max_p_mb = float(vram_stats.get("max_pair_mb", 0.0))
    return (
        f"[SECTOR_VRAM] {len(sec_rows)} sector(s) (warn>{SECTOR_VRAM_WARN_MB:.0f}/fail>{SECTOR_VRAM_FAIL_MB:.0f}MB): "
        f"{', '.join(sec_parts)} MB | "
        f"max_pair={max_p_label} ({max_p_mb:.2f} MB; warn>{PAIR_VRAM_WARN_MB:.0f}/fail>{PAIR_VRAM_FAIL_MB:.0f}MB) "
        f"[{overall}, {vram_stats.get('elapsed_ms', 0.0):.1f}ms]."
    )


def main() -> int:
    errors = []
    warnings = []

    tree_stats = scan_repo_tree(REPO_ROOT, errors, warnings)
    project_version = check_required_paths_and_registries(REPO_ROOT, errors)
    check_export_presets_file(REPO_ROOT, errors)

    size_stats = _check_mobile_size_budget(errors, warnings, repo_root=REPO_ROOT)
    ssot_checked = _check_context_freshness(
        project_version, errors, warnings=warnings, repo_root=REPO_ROOT
    )
    thin_facades_checked = _check_thin_facades(errors, repo_root=REPO_ROOT)
    rev64_pbr_stats = _check_rev64_pbr_normal_gate(errors, repo_root=REPO_ROOT)
    rev64_veh_stats = _check_rev64_vehicle_quality_gate(errors, repo_root=REPO_ROOT)
    map_sectors_checked = _check_real_map_standard(errors, repo_root=REPO_ROOT)
    world_catalogs_checked = _check_world_catalogs_and_dlc_policy(errors, repo_root=REPO_ROOT)
    rule_stats = _check_rule_consistency_gate(errors, repo_root=REPO_ROOT)
    i18n_keys, i18n_tips = _check_localization_parity(
        os.path.join(REPO_ROOT, "core", "Localization.gd"), errors, repo_root=REPO_ROOT
    )
    vram_stats = check_sector_vram_footprints(REPO_ROOT, errors, warnings)
    drift_stats = check_zero_drift(REPO_ROOT, errors, project_version=project_version)
    shader_stats = check_shader_portability(REPO_ROOT, errors, warnings)
    mobile_stats = check_mobile_only_compliance(REPO_ROOT, errors, warnings)
    audio_stats = check_audio_dsp(REPO_ROOT, errors, warnings)

    ipa_str = (
        f"{size_stats['last_ipa_mb']:.2f} MB"
        if size_stats["last_ipa_mb"] is not None
        else "n/a"
    )
    print(
        f"[AUDIT] Scanned {tree_stats['scanned']} text/code/config files "
        f"({tree_stats['json_count']} JSON, {tree_stats['glb_count']} GLB, "
        f"{tree_stats['import_uid_count']} .import UIDs, "
        f"{tree_stats['vram_tex_checked']} VRAM textures, {tree_stats['gd_checked']} GDScripts, "
        f"{thin_facades_checked} Thin Facades <=400L, {ssot_checked} SSOT docs <40KB, "
        f"{rule_stats['governance_files']} governance files "
        f"(ADR-0008 Rev {rule_stats['map_standard_rev']} / "
        f"<={rule_stats['target_vram_mb']:.0f}/{rule_stats['max_vram_mb']:.0f}MB VRAM / "
        f"<={rule_stats['target_prims_med'] // 1000}/{rule_stats['max_prims_v2'] // 1000}k Prims / "
        f"<={rule_stats['target_dc_med']}/{rule_stats['max_dc_mobile']} DC), "
        f"{map_sectors_checked} v2 map sector(s), "
        f"{rev64_pbr_stats['hq_imports']} HQ normal imports/{rev64_pbr_stats['compilers']} PBR compilers, "
        f"{rev64_veh_stats['valid_glbs']}/7 Base Traffic GLBs, "
        f"{world_catalogs_checked} world catalog(s), "
        f"{i18n_keys} VI/EN keys + {i18n_tips} tips, "
        f"zero-drift={drift_stats['plugin_files']} plugin/{drift_stats['docs_checked']} docs)."
    )
    print(
        f"[SIZE] Exported Base mobile assets={size_stats['exported_mb']:.2f} MB | "
        f"DLC offloaded={size_stats['dlc_offloaded_mb']:.2f} MB (<1800 MB) | "
        f"last_ipa={ipa_str} | est_base={size_stats['est_base_mb']:.2f} MB | "
        f"DLC_TIER={size_stats['tier']} (Green<100 / Amber 100-124 / Red>=125 / HardFail>=150 MB)."
    )
    print(_format_sector_vram_line(vram_stats))
    print(
        f"[SHADER_MOBILE] Shaders={shader_stats['shaders_checked']} "
        f"(pow={shader_stats['pow_checked']}, smoothstep={shader_stats['smoothstep_checked']}, "
        f"max_samplers={shader_stats['max_samplers']}/{SHADER_MAX_SAMPLERS}, "
        f"max_varyings={shader_stats['max_varyings']}/{SHADER_MAX_VARYINGS}, "
        f"err={shader_stats['shader_errors']}) | "
        f"MobileGuard: {mobile_stats['gd_scanned']} GD, {mobile_stats['presets_checked']} presets, "
        f"{mobile_stats['pcks_verified']} local .pck(s), apps_ok={mobile_stats['apps_ok']}, "
        f"err={mobile_stats['mobile_errors']}."
    )
    print(
        f"[AUDIO_DSP] Referenced={audio_stats['referenced_count']} | "
        f"WAV={audio_stats['wav_count']} (loop={audio_stats['loop_wav_count']}, "
        f"max_peak={audio_stats['max_wav_peak_db']:.2f}dBFS, min_rms={audio_stats['min_wav_rms_db']:.2f}dBFS, "
        f"max_dc={audio_stats['max_dc_offset']:.4f}) | "
        f"OGG={audio_stats['ogg_count']} | err={audio_stats['audio_errors']} "
        f"({audio_stats['elapsed_ms']:.1f}ms)."
    )
    for w in warnings:
        print(f"[WARN] {w}")
    if errors:
        for err in errors:
            print(f"[FAIL] {err}")
        print(f"[FAIL] Static Audit FAILED ({len(errors)} error(s)).")
        return 1

    print(
        "[PASS] Static Audit, 0-Emoji, Asset-Only DLC, Secret, Size, Modularity, "
        "Context, I18N, Sector VRAM, Zero-Drift, Shader/Mobile & Audio DSP Gates PASSED (0 errors)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
