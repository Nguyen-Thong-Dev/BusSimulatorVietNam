#!/usr/bin/env python3
"""Repository tree scan (0-Emoji, JSON, GLB, UID, VRAM PoT, GDScript line ceilings)
and required studio paths, project.godot boot/shader settings, and base registries."""

import json
import os
import re

from audit.common import (
    COMPRESS_MODE2_RE,
    EMOJI_RE,
    FORBIDDEN_DLC_EXTS,
    FORBIDDEN_SECRET_EXTS,
    IMPORT_UID_RE,
    SKIP_DIRS,
    SOURCE_FILE_RE,
    TEXT_EXTS,
    _read_image_dims,
)
from audit.i18n_and_docs import (
    GDSCRIPT_HARD_LINES,
    GDSCRIPT_SOFT_LINES,
    GRANDFATHERED_LINE_CAPS,
)

REQUIRED_STUDIO_PATHS = (
    "project.godot",
    "export_presets.cfg",
    "AGENTS.md",
    "ROADMAP.md",
    "dlc_manifest.json",
    "core/EventBus.gd",
    "core/GameConstants.gd",
    "core/DataCatalog.gd",
    "core/registry/BusRegistry.gd",
    "core/registry/RouteRegistry.gd",
    "core/registry/ContentRegistry.gd",
    "core/ProfileState.gd",
    "core/DLCManager.gd",
    "core/dlc/DlcManifestLoader.gd",
    "core/dlc/DlcVerifier.gd",
    "core/dlc/DlcPackMounter.gd",
    "core/dlc/DlcDownloader.gd",
    "core/Localization.gd",
    "data/locales/vi.json",
    "data/locales/en.json",
    "core/UISfx.gd",
    "core/MenuBgm.gd",
    "scenes/BootSplash.tscn",
    "scenes/BootSplash.gd",
    "scenes/MainMenu.tscn",
    "scenes/MainMenu.gd",
    "scenes/Main.tscn",
    "scenes/Main.gd",
    "scenes/main/MainWorldSession.gd",
    "scenes/main/MainModalCoordinator.gd",
    "scenes/main/MainRescueAndTrip.gd",
    "assets/routes_baked/rt00_test_corridor.scn",
    "tools/pipeline/bake_route_cache.gd",
    "tools/pipeline/verify_bus_asset.py",
    "tools/pipeline/build_dlc_packs.py",
    "tools/pipeline/generate_ui_skins_and_icons.py",
    "data/buses.json",
    "data/routes.json",
    "data/economy.json",
    "data/world_catalogs/base_props.json",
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
    "assets/textures/ui/hud_pedal_brake.png",
    "assets/textures/ui/hud_pedal_gas.png",
    "assets/textures/ui/hud_icons_atlas.png",
    "assets/fonts/ChakraPetch-Bold.ttf",
    "assets/fonts/BeVietnamPro-SemiBold.ttf",
    "assets/audio/bgm_menu_empire.ogg",
    "assets/audio/bgm_menu_pulse.ogg",
    "assets/audio/bgm_menu_terminal.ogg",
    "gameplay/VehiclePhysics.gd",
    "gameplay/BusController.gd",
    "gameplay/CockpitAnimator.gd",
    "gameplay/CameraRig.gd",
    "gameplay/camera/CameraCockpit1P.gd",
    "gameplay/camera/CameraExteriorModes.gd",
    "gameplay/camera/CameraMirrorRig.gd",
    "world/AudioManager.gd",
    "ui/GameTheme.gd",
    "ui/ToggleSwitch.gd",
    "ui/PauseMenu.gd",
    "ui/DrivingHUD.gd",
    "ui/hud/HudSeatMirrorPanel.gd",
    "ui/TelemetryOverlay.gd",
    "tests/audit/test_wave0_studio_boot.gd",
    "tests/audit/test_wave1_v0112_bluesky_physics.gd",
    "tests/audit/test_wave2_v0113_toe3_graphics.gd",
    "tests/audit/test_wave3_v0115_heavy_physics.gd",
    "tests/audit/test_wave4_v0116_ui_overhaul.gd",
    "tests/smoke/test_core_smoke.gd",
    "tests/domains/test_dlc_registry.gd",
    "tests/domains/test_architecture_facades.gd",
    "tests/domains/test_ui_v0118_mobile_redesign.gd",
    "tests/domains/test_v0119_camera_physics_ui.gd",
    "tests/domains/test_v0120_cockpit_realism.gd",
    "docs/studio/PROJECT_STATE.md",
    "docs/studio/ARCHITECTURE_MAP.md",
    "docs/studio/MAP_PRODUCTION_STANDARD.md",
    "docs/studio/STUDIO_CHARTER.md",
    "docs/studio/TECH_CONTRACTS.md",
    "docs/studio/contracts/core_events.md",
    "docs/studio/contracts/vehicle_physics.md",
    "docs/studio/contracts/world_routes.md",
    "docs/studio/contracts/ui_av.md",
    "docs/studio/contracts/dlc_store.md",
    "docs/studio/SPRINT_BOARD.md",
    "docs/studio/BUG_LEDGER.md",
    "docs/studio/ARCHIVE/CHANGELOG_v0.1.md",
    "docs/studio/DECISIONS/0007-modular-architecture-sharded-waves-living-context.md",
    "docs/studio/DECISIONS/0008-real-world-vietnam-map-architecture.md",
    ".agents/plugins/bsvn-studio/plugin.json",
    ".agents/plugins/bsvn-studio/skills/vietnam-map-production/SKILL.md",
    ".agents/plugins/bsvn-studio/hooks/pre_tool_guard.py",
    ".agents/plugins/bsvn-studio/hooks/session_start.py",
    "tools/ci/run_godot_guarded.ps1",
    "tools/ci/run_tests.py",
    "tools/studio/cleanup_staging.py",
    "tools/studio/workflows/wave_dispatch.py",
    "tools/README.md",
)

REQUIRED_PROJECT_SETTINGS = (
    'run/main_scene="res://scenes/BootSplash.tscn"',
    "worker_pool/max_threads=32",
    'rendering_device/driver.ios="metal"',
    'rendering_device/driver.android="vulkan"',
    "anti_aliasing/quality/msaa_3d=1",
    "textures/vram_compression/import_etc2_astc=true",
    "textures/default_filters/anisotropic_filtering_level=3",
    "reflections/reflection_atlas/reflection_size=256",
    "reflections/reflection_atlas/reflection_count=4",
    "lights_and_shadows/positional_shadow/atlas_size=0",
    "lights_and_shadows/positional_shadow/atlas_size.mobile=0",
    "lights_and_shadows/directional_shadow/size.mobile=1024",
)

REQUIRED_SHADER_GLOBALS = (
    "bsvn_hl_pos={",
    "bsvn_hl_fwd={",
    "bsvn_hl_right={",
    "bsvn_hl_params={",
    "bsvn_night_factor={",
    "bsvn_graphics_tier={",
    "bsvn_world_origin_offset={",
)


def scan_repo_tree(repo_root: str, errors: list, warnings: list) -> dict:
    """Walk the repo tree verifying secrets, DLC asset-only, GLB magic, .import UIDs/VRAM PoT,
    UTF-8, 0-Emoji, JSON validity, and GDScript line ceilings."""
    scanned = 0
    json_count = 0
    glb_count = 0
    import_uid_count = 0
    vram_tex_checked = 0
    gd_checked = 0
    seen_import_uids = {}

    for root, dirs, files in os.walk(repo_root):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for fname in files:
            fpath = os.path.join(root, fname)
            rel = os.path.relpath(fpath, repo_root).replace("\\", "/")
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
                        src_abs = os.path.join(repo_root, *src_rel.split("/"))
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

                if (
                    lower.endswith(".gd")
                    and not lower.startswith("tests/audit/test_wave")
                    and not lower.startswith("addons/")
                ):
                    gd_checked += 1
                    line_count = len(text.splitlines())
                    if rel in GRANDFATHERED_LINE_CAPS:
                        cap = GRANDFATHERED_LINE_CAPS[rel]
                        if line_count > cap:
                            errors.append(
                                f"[GD_LINES] Grandfathered monolith '{rel}' grew to {line_count} lines "
                                f"(ratchet cap {cap}). Extract logic into domain submodule (ADR-0007)."
                            )
                    elif line_count > GDSCRIPT_HARD_LINES:
                        errors.append(
                            f"[GD_LINES] '{rel}' has {line_count} lines (> {GDSCRIPT_HARD_LINES} hard cap). "
                            "Split into focused domain submodules <= 500 lines (ADR-0007)."
                        )
                    elif line_count > GDSCRIPT_SOFT_LINES:
                        warnings.append(
                            f"[GD_LINES] '{rel}' has {line_count} lines (> {GDSCRIPT_SOFT_LINES} soft target; hard cap {GDSCRIPT_HARD_LINES})."
                        )

    return {
        "scanned": scanned,
        "json_count": json_count,
        "glb_count": glb_count,
        "import_uid_count": import_uid_count,
        "vram_tex_checked": vram_tex_checked,
        "gd_checked": gd_checked,
    }


def check_required_paths_and_registries(repo_root: str, errors: list) -> str:
    """Verify required studio files, project.godot iOS boot/shader settings, and base registries."""
    for rp in REQUIRED_STUDIO_PATHS:
        if not os.path.isfile(os.path.join(repo_root, *rp.split("/"))):
            errors.append(f"[MISSING] Required studio/project file absent: {rp}")

    project_version = ""
    proj_path = os.path.join(repo_root, "project.godot")
    if os.path.isfile(proj_path):
        try:
            with open(proj_path, "r", encoding="utf-8") as pf:
                raw_lines = pf.read().splitlines()
            proj_lines = {
                ln.strip()
                for ln in raw_lines
                if ln.strip() and not ln.lstrip().startswith(";")
            }
            for ln in raw_lines:
                mv = re.match(r'^config/version="([^"]+)"', ln.strip())
                if mv:
                    project_version = mv.group(1)
                    break
            for req_setting in REQUIRED_PROJECT_SETTINGS:
                if req_setting not in proj_lines:
                    errors.append(
                        f"[IOS_BOOT] project.godot missing required iOS boot-safety setting: {req_setting}"
                    )
            for req_sg in REQUIRED_SHADER_GLOBALS:
                if req_sg not in proj_lines:
                    errors.append(
                        f"[REV66_SHADER_GLOBALS] project.godot missing required global shader uniform: {req_sg[:-2]}"
                    )
        except OSError as exc:
            errors.append(f"[IOS_BOOT] Failed reading project.godot: {exc}")

    buses_json = os.path.join(repo_root, "data", "buses.json")
    if os.path.isfile(buses_json):
        try:
            bdata = json.load(open(buses_json, "r", encoding="utf-8"))
            for b in bdata.get("buses") or []:
                if not isinstance(b, dict) or b.get("dlc_pack_id"):
                    continue
                for k in ("glb_path", "default_livery_path", "template_livery_path", "contact_ao_path"):
                    rp_val = str(b.get(k) or "")
                    if rp_val.startswith("res://"):
                        rel_asset = rp_val[len("res://"):]
                        if not os.path.isfile(os.path.join(repo_root, *rel_asset.split("/"))):
                            errors.append(f"[REGISTRY] Bus '{b.get('id')}' missing {k}: {rp_val}")
        except Exception as exc:
            errors.append(f"[REGISTRY] Failed verifying data/buses.json: {exc}")

    routes_json = os.path.join(repo_root, "data", "routes.json")
    if os.path.isfile(routes_json):
        try:
            rdata = json.load(open(routes_json, "r", encoding="utf-8"))
            for rt in rdata.get("routes") or []:
                if not isinstance(rt, dict) or rt.get("dlc_pack_id"):
                    continue
                dp_val = str(rt.get("detail_path") or "")
                if dp_val.startswith("res://"):
                    rel_detail = dp_val[len("res://"):]
                    if not os.path.isfile(os.path.join(repo_root, *rel_detail.split("/"))):
                        errors.append(f"[REGISTRY] Route '{rt.get('id')}' missing detail_path: {dp_val}")
        except Exception as exc:
            errors.append(f"[REGISTRY] Failed verifying data/routes.json: {exc}")

    return project_version
