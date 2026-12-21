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
IMPORT_UID_RE = re.compile(r'^uid="(uid://[^"]+)"', re.MULTILINE)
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
    import_uid_count = 0
    seen_import_uids = {}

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

            if (
                lower.startswith("assets/")
                and lower.endswith(".import")
                and not lower.startswith("assets/models/buses/staging/")
            ):
                try:
                    with open(fpath, "r", encoding="utf-8") as imp_f:
                        imp_text = imp_f.read()
                    for uid_match in IMPORT_UID_RE.finditer(imp_text):
                        uid_val = uid_match.group(1)
                        import_uid_count += 1
                        if uid_val in seen_import_uids and seen_import_uids[uid_val] != rel:
                            errors.append(
                                f"[UID] Duplicate .import UID {uid_val} across {seen_import_uids[uid_val]} and {rel}"
                            )
                        else:
                            seen_import_uids[uid_val] = rel
                except Exception as exc:
                    errors.append(f"[IMPORT] Failed reading {rel}: {exc}")

            if lower.endswith(TEXT_EXTS):
                scanned += 1
                try:
                    with open(fpath, "r", encoding="utf-8") as tf:
                        text = tf.read()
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
        "scenes/BootSplash.tscn",
        "scenes/BootSplash.gd",
        "scenes/Main.tscn",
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

    proj_path = os.path.join(REPO_ROOT, "project.godot")
    if os.path.isfile(proj_path):
        try:
            with open(proj_path, "r", encoding="utf-8") as pf:
                proj_lines = {
                    ln.strip()
                    for ln in pf.read().splitlines()
                    if ln.strip() and not ln.lstrip().startswith(";")
                }
            required_project_settings = [
                'run/main_scene="res://scenes/BootSplash.tscn"',
                'rendering_device/driver.ios="vulkan"',
                "anti_aliasing/quality/msaa_3d=0",
                "textures/vram_compression/import_etc2_astc=true",
            ]
            for req_setting in required_project_settings:
                if req_setting not in proj_lines:
                    errors.append(
                        f"[IOS_BOOT] project.godot missing required iOS boot-safety setting: {req_setting}"
                    )
        except OSError as exc:
            errors.append(f"[IOS_BOOT] Failed reading project.godot: {exc}")

    print(
        f"[AUDIT] Scanned {scanned} text/code/config files "
        f"({json_count} JSON validated, {glb_count} GLB verified, {import_uid_count} .import UIDs checked)."
    )
    if errors:
        for err in errors:
            print(f"[FAIL] {err}")
        print(f"[FAIL] Static Audit FAILED ({len(errors)} error(s)).")
        return 1

    print("[PASS] Static Audit, 0-Emoji Gate, Asset-Only DLC & Secret Check PASSED (0 errors).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
