#!/usr/bin/env python3
"""Static Audit, 0-Emoji Gate, Asset-Only DLC Gate & Commercial Secret Check for Bus Simulator Viet Nam."""

import json
import os
import re
import struct
import sys

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
EMOJI_RE = re.compile(
    r"[\U0001F300-\U0001FAFF\u2600-\u27BF\u2300-\u23FF\u25A0-\u25FF\uFE0F]"
)
IMPORT_UID_RE = re.compile(r'^uid="(uid://[^"]+)"', re.MULTILINE)
COMPRESS_MODE2_RE = re.compile(r"^compress/mode=2\s*$", re.MULTILINE)
SOURCE_FILE_RE = re.compile(r'^source_file="res://([^"]+)"', re.MULTILINE)
JPEG_SOF_MARKERS = {
    0xC0, 0xC1, 0xC2, 0xC3,
    0xC5, 0xC6, 0xC7,
    0xC9, 0xCA, 0xCB,
    0xCD, 0xCE, 0xCF,
}
TEXT_EXTS = (".gd", ".json", ".gdshader", ".tscn", ".tres", ".md", ".cfg", ".yml", ".yaml", ".ps1", ".py")
FORBIDDEN_DLC_EXTS = (
    ".gd", ".gdc", ".gde", ".gdshader", ".gdextension", ".cs",
    ".dylib", ".so", ".dll", ".exe", ".py", ".sh", ".ps1",
)
FORBIDDEN_SECRET_EXTS = (".keystore", ".jks", ".p12", ".mobileprovision")
SKIP_DIRS = {".git", ".godot", "__pycache__", "_staging", "build", "dist"}


def _read_image_dims(abs_path: str):
    ext = os.path.splitext(abs_path)[1].lower()
    if ext == ".png":
        with open(abs_path, "rb") as f:
            hdr = f.read(24)
        if len(hdr) >= 24 and hdr[:8] == b"\x89PNG\r\n\x1a\n" and hdr[12:16] == b"IHDR":
            width, height = struct.unpack(">II", hdr[16:24])
            return width, height
        return None
    if ext in (".jpg", ".jpeg"):
        with open(abs_path, "rb") as f:
            if f.read(2) != b"\xff\xd8":
                return None
            while True:
                b = f.read(1)
                if not b:
                    return None
                if b != b"\xff":
                    continue
                while b == b"\xff":
                    b = f.read(1)
                if not b:
                    return None
                marker = b[0]
                if marker in (0xD8, 0xD9, 0x01) or (0xD0 <= marker <= 0xD7):
                    continue
                seg_len_bytes = f.read(2)
                if len(seg_len_bytes) < 2:
                    return None
                seg_len = struct.unpack(">H", seg_len_bytes)[0]
                if seg_len < 2:
                    return None
                if marker in JPEG_SOF_MARKERS:
                    sof = f.read(5)
                    if len(sof) < 5:
                        return None
                    _, height, width = struct.unpack(">BHH", sof)
                    return width, height
                f.seek(seg_len - 2, os.SEEK_CUR)
    return None


def main() -> int:
    errors = []
    scanned = 0
    json_count = 0
    glb_count = 0
    import_uid_count = 0
    vram_tex_checked = 0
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

            if lower.endswith(".import") and not lower.startswith("assets/models/buses/staging/"):
                try:
                    with open(fpath, "r", encoding="utf-8") as imp_f:
                        imp_text = imp_f.read()
                    if lower.startswith("assets/"):
                        for uid_match in IMPORT_UID_RE.finditer(imp_text):
                            uid_val = uid_match.group(1)
                            import_uid_count += 1
                            if uid_val in seen_import_uids and seen_import_uids[uid_val] != rel:
                                errors.append(
                                    f"[UID] Duplicate .import UID {uid_val} across {seen_import_uids[uid_val]} and {rel}"
                                )
                            else:
                                seen_import_uids[uid_val] = rel
                    if COMPRESS_MODE2_RE.search(imp_text):
                        src_match = SOURCE_FILE_RE.search(imp_text)
                        src_rel = src_match.group(1) if src_match else rel[:-7]
                        src_ext = os.path.splitext(src_rel)[1].lower()
                        src_abs = os.path.join(REPO_ROOT, *src_rel.split("/"))
                        if os.path.isfile(src_abs) and src_ext in (".png", ".jpg", ".jpeg"):
                            vram_tex_checked += 1
                            dims = _read_image_dims(src_abs)
                            if dims is None:
                                errors.append(
                                    f"[VRAM_TEX] Unreadable PNG/JPEG header for compress/mode=2 texture {src_rel} ({rel})"
                                )
                            elif dims[0] != dims[1]:
                                errors.append(
                                    f"[VRAM_TEX] Non-square compress/mode=2 (.etc2.ctex) texture {src_rel} "
                                    f"({dims[0]}x{dims[1]}) in {rel}; must be square or use compress/mode=0"
                                )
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
        "export_presets.cfg",
        "AGENTS.md",
        "ROADMAP.md",
        "core/EventBus.gd",
        "core/GameConstants.gd",
        "core/DataCatalog.gd",
        "core/ProfileState.gd",
        "core/DLCManager.gd",
        "core/Localization.gd",
        "core/UISfx.gd",
        "scenes/BootSplash.tscn",
        "scenes/BootSplash.gd",
        "scenes/MainMenu.tscn",
        "scenes/MainMenu.gd",
        "scenes/Main.tscn",
        "assets/routes_baked/rt00_test_corridor.scn",
        "tools/pipeline/bake_route_cache.gd",
        "tools/pipeline/verify_bus_asset.py",
        "data/buses.json",
        "data/routes.json",
        "data/economy.json",
        "assets/models/buses/vn_bluesky_45.glb",
        "assets/models/buses/staging/.gdignore",
        "assets/textures/liveries/vn_bluesky_45_default.png",
        "assets/textures/liveries/vn_bluesky_45_template.png",
        "assets/textures/vehicles/bus_contact_ao.png",
        "assets/textures/loading/loading_01_da_lat.jpg",
        "assets/textures/loading/loading_02_mien_tay_sunset.jpg",
        "assets/textures/loading/loading_03_highway_night.jpg",
        "assets/textures/ui/garage_25d_backdrop.jpg",
        "assets/textures/ui/bsvn_emblem_logo.png",
        "assets/textures/ui/hud_steering_wheel.png",
        "assets/fonts/ChakraPetch-Bold.ttf",
        "assets/fonts/BeVietnamPro-SemiBold.ttf",
        "gameplay/VehiclePhysics.gd",
        "gameplay/BusController.gd",
        "gameplay/CockpitAnimator.gd",
        "gameplay/CameraRig.gd",
        "world/AudioManager.gd",
        "ui/GameTheme.gd",
        "ui/PauseMenu.gd",
        "ui/DrivingHUD.gd",
        "ui/TelemetryOverlay.gd",
        "tests/audit/test_wave0_studio_boot.gd",
        "tests/audit/test_wave1_v0112_bluesky_physics.gd",
        "tests/audit/test_wave2_v0113_toe3_graphics.gd",
        "tests/audit/test_wave3_v0115_heavy_physics.gd",
        "tests/audit/test_wave4_v0116_ui_overhaul.gd",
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

    export_presets_path = os.path.join(REPO_ROOT, "export_presets.cfg")
    if os.path.isfile(export_presets_path):
        try:
            with open(export_presets_path, "r", encoding="utf-8") as epf:
                ep_lines = [ln.strip() for ln in epf.read().splitlines() if ln.strip()]
            staging_excl_count = sum(
                1
                for ln in ep_lines
                if ln.startswith("exclude_filter=") and "assets/models/buses/staging/*" in ln
            )
            if staging_excl_count < 2:
                errors.append(
                    f"[EXPORT_PRESETS] Expected 'assets/models/buses/staging/*' in both iOS & Android "
                    f"exclude_filter lines (>=2), found {staging_excl_count}"
                )
            required_empty_signing = [
                'application/app_store_team_id=""',
                'keystore/debug=""',
                'keystore/debug_user=""',
                'keystore/debug_password=""',
                'keystore/release=""',
                'keystore/release_user=""',
                'keystore/release_password=""',
            ]
            for req_empty in required_empty_signing:
                key_prefix = req_empty.split("=", 1)[0] + "="
                matching = [ln for ln in ep_lines if ln.startswith(key_prefix)]
                if len(matching) != 1 or matching[0] != req_empty:
                    errors.append(
                        f"[EXPORT_PRESETS] Signing credential placeholder mismatch for {key_prefix} "
                        f"(expected exact 1 empty occurrence '{req_empty}', found {matching})"
                    )
        except OSError as exc:
            errors.append(f"[EXPORT_PRESETS] Failed reading export_presets.cfg: {exc}")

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
                "worker_pool/max_threads=32",
                'rendering_device/driver.ios="metal"',
                'rendering_device/driver.android="vulkan"',
                "anti_aliasing/quality/msaa_3d=1",
                "textures/vram_compression/import_etc2_astc=true",
                "reflections/reflection_atlas/reflection_size=256",
                "reflections/reflection_atlas/reflection_count=4",
                "lights_and_shadows/positional_shadow/atlas_size=0",
                "lights_and_shadows/positional_shadow/atlas_size.mobile=0",
                "lights_and_shadows/directional_shadow/size.mobile=1024",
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
        f"({json_count} JSON validated, {glb_count} GLB verified, "
        f"{import_uid_count} .import UIDs checked, {vram_tex_checked} VRAM textures verified)."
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
