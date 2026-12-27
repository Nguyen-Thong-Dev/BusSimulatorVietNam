#!/usr/bin/env python3
"""SessionStart hook for Bus Simulator Viet Nam Studio (ADR-0007 2-Tier Fast Boot).

Emits strict camelCase protojson matching Antigravity SessionStart contract.
Always exits 0 so a broken environment never blocks conversation startup.
"""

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
        dirty = f"{len(status)} uncommitted change(s)" if status else "clean"
        return f"branch={branch or 'detached'}@{sha} ({dirty})"
    except Exception:
        return "git=uninitialized"


def _measure_mobile_size_status() -> str:
    assets_dir = os.path.join(REPO_ROOT, "assets")
    exported_bytes = 0
    if os.path.isdir(assets_dir):
        for root, dirs, files in os.walk(assets_dir):
            rel_root = os.path.relpath(root, REPO_ROOT).replace("\\", "/").lower()
            if rel_root.startswith("assets/packs") or rel_root.startswith("assets/models/buses/staging"):
                dirs[:] = []
                continue
            dirs[:] = [
                d
                for d in dirs
                if not (rel_root == "assets" and d.lower() == "packs")
                and not (rel_root == "assets/models/buses" and d.lower() == "staging")
            ]
            for fn in files:
                if fn.endswith(".import"):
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

    ipa_part = f", last_ipa={ipa_mb:.1f}MB" if ipa_mb is not None else ""
    return f"assets={assets_mb:.1f}MB{ipa_part} [DLC_TIER={tier} <150MB]"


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
                if in_ready and s.startswith("- "):
                    m = re.search(r"`(BSVN-[A-Za-z0-9-]+)`\s*\(`(v[0-9.]+)`\)", s)
                    if m:
                        return f" | next={m.group(1)} ({m.group(2)})"
                    return f" | next={s[2:72]}"
    except OSError:
        pass
    return ""


def _read_map_stage_status() -> str:
    mf = os.path.join(REPO_ROOT, "data", "routes", "rt01_saigon_dalat", "route_manifest.json")
    if not os.path.isfile(mf):
        return ""
    try:
        with open(mf, "r", encoding="utf-8") as f:
            data = json.load(f)
        km = float(data.get("total_length_m", 0.0)) / 1000.0
        secs = data.get("sectors") or []
        co = secs[-1].get("connector_out", {}) if secs and isinstance(secs[-1], dict) else {}
        s_out = float(co.get("s_m", km * 1000.0))
        return f" | map=rt01_saigon_dalat {km:.2f}km (connector_out s={s_out:.0f}m)"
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
        ws_note = f" Warning: active workspace differs from {REPO_ROOT}."

    version = _read_version()
    git_info = _read_git_summary()
    size_info = _measure_mobile_size_status()
    map_info = _read_map_stage_status()
    next_info = _read_next_milestone()
    msg = (
        f"[Bus Simulator Viet Nam Studio active] repo={REPO_ROOT} | version={version} | {git_info} | "
        f"{size_info}{map_info}{next_info}.{ws_note} "
        "Fast-Boot (ADR-0007 + ADR-0008 Rev 6.0): read docs/studio/PROJECT_STATE.md + docs/studio/ARCHITECTURE_MAP.md + "
        "docs/studio/MAP_PRODUCTION_STANDARD.md + AGENTS.md first (<15 KB each), then SPRINT_BOARD.md, BUG_LEDGER.md, "
        "and relevant docs/studio/contracts/*.md. For ANY v0.2.x map km task, load skill `vietnam-map-production`! "
        "Sharded 3-Phase Waves up to 12 parallel subagents (disjoint Write Whitelists, model=inherit, post-wave git-diff check); "
        "Single Blender MCP lock belongs to art-blender-lead. "
        "Hard budgets: Base IPA/APK < 150 MB (Green<100 / Amber 100-124 / Red>=125 DLC .pck offload, asset-only <1.8 GB), "
        "GDScript <=500/800 lines, Draw Calls < 350, Map v2 1P Prims <= 330k / VRAM <= 230 MB, 0 city_blocks, "
        "traffic lights STRICTLY BEFORE intersections, Stage 3+ 0 political/flags & 0 real brands (natural original VN names only), "
        "Stage A Fishbone >=25-30+ Street View + z18/z19 Metric Orthophoto + Overture/OSM footprints + Vertical Profile Lock + survey_evidence SHA-256 hard-gated by pre_tool_guard & static_audit (TOE3 70-80% reuse + Mobile-Only .pck), "
        "0-Emoji Gate, 0 leaks, 3-Pillar Read-Only QA sign-off, always invoke Godot via tools/ci/run_godot_guarded.ps1."
    )
    out = {"injectSteps": [{"systemMessage": {"systemMessage": msg}}]}
    sys.stdout.write(json.dumps(out, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
