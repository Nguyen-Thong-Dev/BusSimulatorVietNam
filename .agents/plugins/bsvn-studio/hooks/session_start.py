#!/usr/bin/env python3
"""SessionStart hook for Bus Simulator Viet Nam Studio (ADR-0007 2-Tier Fast Boot).

Emits strict camelCase protojson matching Antigravity SessionStart contract.
Always exits 0 so a broken environment never blocks conversation startup.
"""

import fnmatch
import json
import os
import re
import subprocess
import sys


REPO_ROOT = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..", "..", "..")
)


def _read_version() -> str:
    pg = os.path.join(REPO_ROOT, "project.godot")
    if not os.path.isfile(pg):
        return "unknown"
    try:
        with open(pg, "r", encoding="utf-8") as f:
            for line in f:
                m = re.match(r'^config/version="([^"]+)"', line.strip())
                if m:
                    return m.group(1)
    except OSError:
        pass
    return "unknown"


def _read_git_summary() -> str:
    try:
        branch = subprocess.check_output(
            ["git", "-C", REPO_ROOT, "branch", "--show-current"],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=3,
        ).strip()
        sha = subprocess.check_output(
            ["git", "-C", REPO_ROOT, "rev-parse", "--short", "HEAD"],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=3,
        ).strip()
        status = subprocess.check_output(
            ["git", "-C", REPO_ROOT, "status", "--short"],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=3,
        ).splitlines()
        dirty = f"{len(status)} dirty" if status else "clean"
        return f"{branch or 'detached'}@{sha} ({dirty})"
    except Exception:
        return "git=uninit"


def _read_export_exclude_filters() -> list:
    ep_path = os.path.join(REPO_ROOT, "export_presets.cfg")
    preset_filters = []
    if not os.path.isfile(ep_path):
        return preset_filters
    try:
        with open(ep_path, "r", encoding="utf-8") as f:
            for raw_ln in f:
                m = re.match(r'^exclude_filter="([^"]*)"$', raw_ln.strip())
                if not m:
                    continue
                pats = [
                    p.strip().replace("\\", "/").lower()
                    for p in m.group(1).split(",")
                    if p.strip()
                ]
                preset_filters.append(pats)
    except OSError:
        return []
    return preset_filters


def _is_dlc_offloaded_asset(rel_fp_lower: str, preset_filters: list) -> bool:
    if not preset_filters:
        return False
    return all(
        any(fnmatch.fnmatchcase(rel_fp_lower, pat) for pat in pats)
        for pats in preset_filters
    )


def _measure_mobile_size_status() -> str:
    assets_dir = os.path.join(REPO_ROOT, "assets")
    preset_filters = _read_export_exclude_filters()
    exported_bytes = 0
    if os.path.isdir(assets_dir):
        for root, dirs, files in os.walk(assets_dir):
            rel_root = os.path.relpath(root, REPO_ROOT).replace("\\", "/").lower()
            if (
                rel_root == "assets/packs"
                or rel_root.startswith("assets/packs/")
                or rel_root == "assets/models/buses/staging"
                or rel_root.startswith("assets/models/buses/staging/")
            ):
                dirs[:] = []
                continue
            dirs[:] = [
                d
                for d in dirs
                if not (rel_root == "assets" and d.lower() == "packs")
                and not (rel_root == "assets/models/buses" and d.lower() == "staging")
            ]
            for fn in files:
                if fn.endswith(".import") or fn == ".gdignore":
                    continue
                rel_fp_lower = f"{rel_root}/{fn.lower()}"
                if _is_dlc_offloaded_asset(rel_fp_lower, preset_filters):
                    continue
                try:
                    exported_bytes += os.path.getsize(os.path.join(root, fn))
                except OSError:
                    pass
    assets_mb = exported_bytes / (1024.0 * 1024.0)

    ipa_mb = None
    apps_path = os.path.join(REPO_ROOT, "apps.json")
    if os.path.isfile(apps_path):
        try:
            with open(apps_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            apps = data.get("apps") or []
            if apps and isinstance(apps[0].get("size"), (int, float)):
                ipa_mb = float(apps[0]["size"]) / (1024.0 * 1024.0)
        except Exception:
            pass

    est_base_mb = max(ipa_mb if ipa_mb is not None else 0.0, assets_mb + 25.0)
    if est_base_mb >= 150.0:
        tier = "HARD_FAIL"
    elif est_base_mb >= 125.0:
        tier = "RED_OFFLOAD_DLC"
    elif est_base_mb >= 100.0:
        tier = "AMBER_PLAN_DLC"
    else:
        tier = "GREEN"

    ipa_part = f", ipa={ipa_mb:.1f}MB" if ipa_mb is not None else ""
    return f"base_assets={assets_mb:.1f}MB{ipa_part} [DLC_TIER={tier} <150MB]"


def _read_game_constants_summary() -> str:
    gc_path = os.path.join(REPO_ROOT, "core", "GameConstants.gd")
    rev = "6.6"
    target_vram = 260.0
    max_vram = 300.0
    target_prims = 335000
    target_dc = 305
    if os.path.isfile(gc_path):
        try:
            with open(gc_path, "r", encoding="utf-8") as f:
                text = f.read()
            m_rev = re.search(
                r'const\s+MAP_STANDARD_REV\s*:\s*String\s*=\s*"([^"]+)"', text
            )
            if m_rev:
                rev = m_rev.group(1)
            m_tv = re.search(
                r"const\s+TARGET_VRAM_720P_MEDIUM_MB\s*:\s*float\s*=\s*([0-9.]+)", text
            )
            if m_tv:
                target_vram = float(m_tv.group(1))
            m_mv = re.search(
                r"const\s+MAX_VRAM_720P_WORLD_V2_MB\s*:\s*float\s*=\s*([0-9.]+)", text
            )
            if m_mv:
                max_vram = float(m_mv.group(1))
            m_tp = re.search(
                r"const\s+TARGET_PRIMITIVES_1P_SEG01_MEDIUM\s*:\s*int\s*=\s*([0-9]+)",
                text,
            )
            if m_tp:
                target_prims = int(m_tp.group(1))
            m_dc = re.search(
                r"const\s+TARGET_DRAW_CALLS_SEG01_MEDIUM\s*:\s*int\s*=\s*([0-9]+)",
                text,
            )
            if m_dc:
                target_dc = int(m_dc.group(1))
        except Exception:
            pass
    prims_k = target_prims // 1000
    return (
        f"Rev {rev} (med<={target_dc}DC/{prims_k}k/{target_vram:.0f}MB,"
        f" max {max_vram:.0f}MB)"
    )


def _measure_staging_mb() -> str:
    staging_dir = os.path.join(REPO_ROOT, "_staging")
    if not os.path.isdir(staging_dir):
        return ""
    total_bytes = 0
    try:
        for root, _dirs, files in os.walk(staging_dir):
            for fn in files:
                try:
                    total_bytes += os.path.getsize(os.path.join(root, fn))
                except OSError:
                    pass
    except OSError:
        return ""
    staging_mb = total_bytes / (1024.0 * 1024.0)
    if staging_mb > 800.0:
        return (
            f" | STAGING_WARN={staging_mb:.0f}MB"
            " (>800MB -> run tools/studio/cleanup_staging.py)"
        )
    return ""


def _read_next_milestone() -> str:
    board = os.path.join(REPO_ROOT, "docs", "studio", "SPRINT_BOARD.md")
    if not os.path.isfile(board):
        return ""
    try:
        with open(board, "r", encoding="utf-8") as f:
            in_ready = False
            for line in f:
                s = line.strip()
                if s.startswith("## Ready"):
                    in_ready = True
                    continue
                if in_ready and s.startswith("## "):
                    break
                if in_ready and re.match(r"^(?:[-*]|\d+\.)\s+", s):
                    m = re.search(r"`(BSVN-[A-Za-z0-9-]+)`\s*\(`(v[0-9.]+)`\)", s)
                    if m:
                        return f" | next={m.group(1)} ({m.group(2)})"
                    item = re.sub(r"^(?:[-*]|\d+\.)\s+", "", s)
                    return f" | next={item[:60]}"
    except OSError:
        pass
    return ""


def _read_map_stage_status() -> str:
    mf = os.path.join(
        REPO_ROOT, "data", "routes", "rt01_saigon_dalat", "route_manifest.json"
    )
    if not os.path.isfile(mf):
        return ""
    try:
        with open(mf, "r", encoding="utf-8") as f:
            data = json.load(f)
        km = float(data.get("total_length_m", 0.0)) / 1000.0
        secs = data.get("sectors") or []
        co = (
            secs[-1].get("connector_out", {})
            if secs and isinstance(secs[-1], dict)
            else {}
        )
        s_out = float(co.get("s_m", km * 1000.0))
        return f" | rt01 {km:.2f}km (s={s_out:.0f}m)"
    except Exception:
        return ""


def main() -> int:
    try:
        raw = sys.stdin.read()
        payload = json.loads(raw) if raw.strip() else {}
    except Exception:
        payload = {}

    workspaces = payload.get("workspacePaths") or []
    ws_note = ""
    norm_repo = os.path.normcase(os.path.normpath(REPO_ROOT))
    in_repo = any(
        os.path.normcase(os.path.normpath(str(w))) == norm_repo for w in workspaces
    )
    if workspaces and not in_repo:
        ws_note = f" Warn: workspace != {REPO_ROOT}."

    version = _read_version()
    git_info = _read_git_summary()
    size_info = _measure_mobile_size_status()
    map_info = _read_map_stage_status()
    next_info = _read_next_milestone()
    gc_info = _read_game_constants_summary()
    staging_warn = _measure_staging_mb()

    msg = (
        f"[Bus Simulator Viet Nam Studio active] v{version} | {git_info} | "
        f"{size_info}{map_info}{next_info}{staging_warn}.{ws_note} "
        f"ADR-0008 {gc_info} (SSOT: core/GameConstants.gd + MAP_PRODUCTION_STANDARD.md). "
        "Tier-1 Boot: docs/studio/{PROJECT_STATE.md,ARCHITECTURE_MAP.md,MAP_PRODUCTION_STANDARD.md}; "
        "Tier-2 on demand. Map km -> load skill vietnam-map-production (Stage A survey_evidence gated). "
        "0-Emoji, run_godot_guarded.ps1, 3-Pillar Read-Only QA."
    )
    out = {"injectSteps": [{"systemMessage": {"systemMessage": msg}}]}
    sys.stdout.write(json.dumps(out, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
