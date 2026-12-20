#!/usr/bin/env python3
"""Static Audit, 0-Emoji Gate, Asset-Only DLC Gate & Commercial Secret Check for Bus Simulator Viet Nam."""

import json
import os
import re
import sys

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
EMOJI_RE = re.compile(
    r"[\U0001F300-\U0001FAFF\u2600-\u27BF\u2300-\u23FF\u25A0-\u25FF\uFE0F]"
)
TEXT_EXTS = (".gd", ".json", ".gdshader", ".tscn", ".tres", ".md", ".cfg", ".yml", ".yaml", ".ps1", ".py")
FORBIDDEN_DLC_EXTS = (
    ".gd", ".gdc", ".gde", ".gdshader", ".gdextension", ".cs",
    ".dylib", ".so", ".dll", ".exe", ".py", ".sh", ".ps1",
)
FORBIDDEN_SECRET_EXTS = (".keystore", ".jks", ".p12", ".mobileprovision")
SKIP_DIRS = {".git", ".godot", "__pycache__", "_staging", "build", "dist"}


def main() -> int:
    errors = []
    scanned = 0
    json_count = 0
    glb_count = 0

    for root, dirs, files in os.walk(REPO_ROOT):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for fname in files:
            fpath = os.path.join(root, fname)
            rel = os.path.relpath(fpath, REPO_ROOT).replace("\\", "/")
            lower = rel.lower()

            if any(lower.endswith(ext) for ext in FORBIDDEN_SECRET_EXTS):
                errors.append(f"[SECRET] Signing credential committed in repo: {rel}")

            if lower.startswith("assets/packs/"):
                if any(lower.endswith(ext) for ext in FORBIDDEN_DLC_EXTS):
                    errors.append(f"[DLC] Asset-Only violation inside assets/packs/: {rel}")

            if lower.endswith(".glb"):
                glb_count += 1
                try:
                    with open(fpath, "rb") as bf:
                        if bf.read(4) != b"glTF":
                            errors.append(f"[GLB] Invalid binary glTF magic header: {rel}")
                except OSError as exc:
                    errors.append(f"[GLB] Unreadable GLB {rel}: {exc}")

            if lower.endswith(TEXT_EXTS):
                scanned += 1
                try:
                    text = open(fpath, "r", encoding="utf-8").read()
                except Exception as exc:
                    errors.append(f"[UTF8] Failed reading {rel}: {exc}")
                    continue

                hits = EMOJI_RE.findall(text)
                if hits:
                    codes = ", ".join(sorted({f"U+{ord(c):04X}" for c in hits})[:6])
                    errors.append(f"[EMOJI] Forbidden glyph(s) [{codes}] in {rel}")

                if lower.endswith(".json"):
                    try:
                        json.loads(text)
                        json_count += 1
                    except Exception as exc:
                        errors.append(f"[JSON] Invalid JSON in {rel}: {exc}")

    required_paths = [
        "project.godot",
        "AGENTS.md",
        "ROADMAP.md",
        "core/EventBus.gd",
        "core/GameConstants.gd",
        "core/DataCatalog.gd",
        "core/ProfileState.gd",
        "core/DLCManager.gd",
        "data/buses.json",
        "data/routes.json",
        "data/economy.json",
        "docs/studio/STUDIO_CHARTER.md",
        "docs/studio/TECH_CONTRACTS.md",
        "docs/studio/SPRINT_BOARD.md",
        "docs/studio/BUG_LEDGER.md",
        ".agents/plugins/bsvn-studio/plugin.json",
        ".agents/plugins/bsvn-studio/hooks/pre_tool_guard.py",
        ".agents/plugins/bsvn-studio/hooks/session_start.py",
        "tools/ci/run_godot_guarded.ps1",
    ]
    for rp in required_paths:
        if not os.path.isfile(os.path.join(REPO_ROOT, rp)):
            errors.append(f"[MISSING] Required studio/project file absent: {rp}")

    print(f"[AUDIT] Scanned {scanned} text/code/config files ({json_count} JSON validated, {glb_count} GLB verified).")
    if errors:
        for err in errors:
            print(f"[FAIL] {err}")
        print(f"[FAIL] Static Audit FAILED ({len(errors)} error(s)).")
        return 1

    print("[PASS] Static Audit, 0-Emoji Gate, Asset-Only DLC & Secret Check PASSED (0 errors).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
