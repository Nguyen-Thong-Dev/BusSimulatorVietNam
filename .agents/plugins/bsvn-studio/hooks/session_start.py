#!/usr/bin/env python3
"""SessionStart hook for Bus Simulator Viet Nam Studio.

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
    msg = (
        f"[Bus Simulator Viet Nam Studio active] repo={REPO_ROOT} | version={version} | {git_info}.{ws_note} "
        "Before planning or editing, read AGENTS.md and relevant docs/studio/ files "
        "(STUDIO_CHARTER.md, TECH_CONTRACTS.md, SPRINT_BOARD.md, BUG_LEDGER.md). "
        "Single Blender MCP lock belongs to art-blender-lead. "
        "Hard budgets: Base IPA/APK < 150 MB, DLC .pck < 1.8 GB (asset-only), Draw Calls < 350, "
        "0-Emoji Gate, 0 leaks, 3-Pillar Read-Only QA sign-off, always invoke Godot via tools/ci/run_godot_guarded.ps1."
    )
    out = {"injectSteps": [{"systemMessage": {"systemMessage": msg}}]}
    sys.stdout.write(json.dumps(out, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
