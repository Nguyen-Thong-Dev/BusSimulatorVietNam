#!/usr/bin/env python3
"""Static Audit, 0-Emoji Gate, Asset-Only DLC Gate, Commercial Secret Check,
3-Tier Mobile Size Traffic Light, GDScript Line Ceilings, Living Context Freshness
& VI/EN Localization Parity Audit for Bus Simulator Viet Nam (ADR-0007).
"""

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

# ADR-0007 GDScript Modularity Line Ceilings
GDSCRIPT_SOFT_LINES = 500
GDSCRIPT_HARD_LINES = 800
# All 9 v0.1.16 legacy monoliths were refactored into Thin Facades (<400 L) + domain
# submodules in v0.1.17. Zero grandfathered monoliths remain.
GRANDFATHERED_LINE_CAPS = {}

# ADR-0007 Living Context Active SSOT Max Byte Size (40 KB < 46 KB single-read cap)
MAX_ACTIVE_SSOT_BYTES = 40960

# ADR-0002 + ADR-0007 Three-Tier Mobile Size Traffic Light
SIZE_GREEN_MAX_MB = 100.0
SIZE_AMBER_MAX_MB = 125.0
SIZE_HARD_FAIL_MB = 150.0
EXPORTED_ASSETS_HARD_FAIL_MB = 115.0
RUNTIME_OVERHEAD_EST_MB = 25.0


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


def _check_localization_parity(loc_path: str, errors: list) -> tuple:
    """Verify every STRINGS key in core/Localization.gd has both non-empty 'vi' and 'en' values,
    and LOADING_TIPS_VI / LOADING_TIPS_EN match in count."""
    if not os.path.isfile(loc_path):
        errors.append("[I18N] Missing core/Localization.gd")
        return 0, 0
    try:
        with open(loc_path, "r", encoding="utf-8") as f:
            text = f.read()
    except OSError as exc:
        errors.append(f"[I18N] Failed reading core/Localization.gd: {exc}")
        return 0, 0

    m_block = re.search(r"const\s+STRINGS\s*:\s*Dictionary\s*=\s*\{(.*?)\n\}\s*\n", text, re.DOTALL)
    if not m_block:
        errors.append("[I18N] Could not locate 'const STRINGS: Dictionary' in core/Localization.gd")
        return 0, 0

    body = m_block.group(1)
    entry_re = re.compile(r'"([^"]+)"\s*:\s*\{(.*?)\}', re.DOTALL)
    vi_re = re.compile(r'"vi"\s*:\s*"((?:[^"\\]|\\.)*)"')
    en_re = re.compile(r'"en"\s*:\s*"((?:[^"\\]|\\.)*)"')
    key_count = 0
    seen_keys = set()

    for em in entry_re.finditer(body):
        k = em.group(1)
        val_body = em.group(2)
        key_count += 1
        if k in seen_keys:
            errors.append(f"[I18N] Duplicate Localization key '{k}' in core/Localization.gd")
        seen_keys.add(k)
        mv = vi_re.search(val_body)
        me = en_re.search(val_body)
        if not mv or not mv.group(1).strip():
            errors.append(f"[I18N] Localization key '{k}' missing non-empty 'vi' string")
        if not me or not me.group(1).strip():
            errors.append(f"[I18N] Localization key '{k}' missing non-empty 'en' string")

    if key_count == 0:
        errors.append("[I18N] No localization keys parsed in core/Localization.gd")

    m_tips_vi = re.search(r"const\s+LOADING_TIPS_VI\s*:\s*Array\[String\]\s*=\s*\[(.*?)\]", text, re.DOTALL)
    m_tips_en = re.search(r"const\s+LOADING_TIPS_EN\s*:\s*Array\[String\]\s*=\s*\[(.*?)\]", text, re.DOTALL)
    tips_vi = len(re.findall(r'"(?:[^"\\]|\\.)+"', m_tips_vi.group(1))) if m_tips_vi else 0
    tips_en = len(re.findall(r'"(?:[^"\\]|\\.)+"', m_tips_en.group(1))) if m_tips_en else 0
    if tips_vi == 0 or tips_vi != tips_en:
        errors.append(
            f"[I18N] Loading tips VI/EN count mismatch in core/Localization.gd (vi={tips_vi}, en={tips_en})"
        )

    return key_count, tips_vi


def _check_mobile_size_budget(errors: list, warnings: list) -> dict:
    assets_dir = os.path.join(REPO_ROOT, "assets")
    exported_bytes = 0
    staging_bytes = 0
    if os.path.isdir(assets_dir):
        for root, dirs, files in os.walk(assets_dir):
            rel_root = os.path.relpath(root, REPO_ROOT).replace("\\", "/").lower()
            is_packs = rel_root == "assets/packs" or rel_root.startswith("assets/packs/")
            is_staging = rel_root == "assets/models/buses/staging" or rel_root.startswith(
                "assets/models/buses/staging/"
            )
            # Flag any NEW staging/qa_renders folders placed inside assets/ outside grandfathered legacy path
            if not is_staging and (
                rel_root.endswith("/qa_renders")
                or "/qa_renders/" in rel_root
                or (rel_root.endswith("/staging") and rel_root != "assets/models/buses/staging")
            ):
                errors.append(
                    f"[STAGING_HYGIENE] Forbidden QA render/staging directory inside assets/: {rel_root} (ADR-0007)"
                )
            for fn in files:
                if fn.endswith(".import") or fn == ".gdignore":
                    continue
                fp = os.path.join(root, fn)
                try:
                    sz = os.path.getsize(fp)
                except OSError:
                    continue
                if is_packs:
                    continue
                if is_staging:
                    staging_bytes += sz
                else:
                    exported_bytes += sz

    exported_mb = exported_bytes / (1024.0 * 1024.0)
    staging_mb = staging_bytes / (1024.0 * 1024.0)

    last_ipa_mb = None
    apps_path = os.path.join(REPO_ROOT, "apps.json")
    if os.path.isfile(apps_path):
        try:
            with open(apps_path, "r", encoding="utf-8") as af:
                apps_data = json.load(af)
            apps = apps_data.get("apps") or []
            if apps and isinstance(apps[0].get("size"), (int, float)):
                last_ipa_mb = float(apps[0]["size"]) / (1024.0 * 1024.0)
        except Exception:
            pass

    est_base_mb = max(last_ipa_mb if last_ipa_mb is not None else 0.0, exported_mb + RUNTIME_OVERHEAD_EST_MB)
    if est_base_mb >= SIZE_HARD_FAIL_MB or exported_mb >= EXPORTED_ASSETS_HARD_FAIL_MB:
        tier = "HARD_FAIL"
        errors.append(
            f"[SIZE_BUDGET] Estimated Base mobile package {est_base_mb:.2f} MB (assets={exported_mb:.2f} MB) "
            f"breaches 150 MB hard cap (ADR-0002). Offload routes/fleets to Asset-Only .pck in assets/packs/."
        )
    elif est_base_mb >= SIZE_AMBER_MAX_MB:
        tier = "RED_OFFLOAD_DLC"
        warnings.append(
            f"[SIZE_BUDGET] RED tier ({est_base_mb:.2f} MB >= 125 MB): mandatory Asset-Only .pck DLC offload required "
            "before adding further base assets (ADR-0007)."
        )
    elif est_base_mb >= SIZE_GREEN_MAX_MB:
        tier = "AMBER_PLAN_DLC"
        warnings.append(
            f"[SIZE_BUDGET] AMBER tier ({est_base_mb:.2f} MB >= 100 MB): plan Asset-Only .pck split for upcoming routes/coaches."
        )
    else:
        tier = "GREEN"

    if staging_bytes > 0:
        errors.append(
            f"[STAGING_HYGIENE] Non-empty staging payload ({staging_mb:.2f} MB) found inside "
            "assets/models/buses/staging/ (ADR-0007: relocate raw Blender/QA files to gitignored _staging/)."
        )

    return {
        "exported_mb": exported_mb,
        "staging_mb": staging_mb,
        "last_ipa_mb": last_ipa_mb,
        "est_base_mb": est_base_mb,
        "tier": tier,
    }


def _check_context_freshness(project_version: str, errors: list) -> int:
    """Enforce ADR-0007 Living Context Freshness: active SSOT docs < 40 KB and version-synced."""
    ssot_docs = [
        "AGENTS.md",
        "ROADMAP.md",
        "docs/studio/PROJECT_STATE.md",
        "docs/studio/ARCHITECTURE_MAP.md",
        "docs/studio/TECH_CONTRACTS.md",
        "docs/studio/SPRINT_BOARD.md",
        "docs/studio/BUG_LEDGER.md",
        "docs/studio/STUDIO_CHARTER.md",
        "docs/studio/GDD.md",
        "docs/studio/ART_BIBLE.md",
    ]
    contracts_dir = os.path.join(REPO_ROOT, "docs", "studio", "contracts")
    if os.path.isdir(contracts_dir):
        for fn in sorted(os.listdir(contracts_dir)):
            if fn.endswith(".md"):
                ssot_docs.append(f"docs/studio/contracts/{fn}")

    checked_docs = 0
    for rel in ssot_docs:
        ap = os.path.join(REPO_ROOT, *rel.split("/"))
        if not os.path.isfile(ap):
            continue
        checked_docs += 1
        sz = os.path.getsize(ap)
        if sz > MAX_ACTIVE_SSOT_BYTES:
            errors.append(
                f"[CONTEXT_SIZE] Active SSOT doc '{rel}' is {sz} bytes (> {MAX_ACTIVE_SSOT_BYTES} B / 40 KB cap). "
                "Shard or archive old history into docs/studio/ARCHIVE/ (ADR-0007)."
            )

    if project_version:
        ps_path = os.path.join(REPO_ROOT, "docs", "studio", "PROJECT_STATE.md")
        if os.path.isfile(ps_path):
            with open(ps_path, "r", encoding="utf-8") as f:
                ps_text = f.read()
            m = re.search(r"\*\*Active Version:\*\*\s*`([^`]+)`", ps_text)
            if not m or m.group(1).strip() != project_version:
                found_v = m.group(1).strip() if m else "missing"
                errors.append(
                    f"[CONTEXT_SYNC] docs/studio/PROJECT_STATE.md Active Version ({found_v}) "
                    f"!= project.godot ({project_version})"
                )

        rm_path = os.path.join(REPO_ROOT, "ROADMAP.md")
        if os.path.isfile(rm_path):
            with open(rm_path, "r", encoding="utf-8") as f:
                rm_text = f.read()
            m = re.search(r"Active Version:\s*`([^`]+)`", rm_text)
            if not m or m.group(1).strip() != project_version:
                found_v = m.group(1).strip() if m else "missing"
                errors.append(
                    f"[CONTEXT_SYNC] ROADMAP.md Active Version ({found_v}) != project.godot ({project_version})"
                )

        dlc_path = os.path.join(REPO_ROOT, "dlc_manifest.json")
        if os.path.isfile(dlc_path):
            try:
                with open(dlc_path, "r", encoding="utf-8") as f:
                    dlc_data = json.load(f)
                base_ver = str(dlc_data.get("base_version") or "").strip()
                if base_ver != project_version:
                    errors.append(
                        f"[CONTEXT_SYNC] dlc_manifest.json base_version ({base_ver}) "
                        f"!= project.godot ({project_version})"
                    )
            except Exception as exc:
                errors.append(f"[CONTEXT_SYNC] Failed parsing dlc_manifest.json: {exc}")

    return checked_docs


def main() -> int:
    errors = []
    warnings = []
    scanned = 0
    json_count = 0
    glb_count = 0
    import_uid_count = 0
    vram_tex_checked = 0
    gd_checked = 0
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

                # ADR-0007 GDScript Line-Count Modularity Ceiling
                if lower.endswith(".gd") and not lower.startswith("tests/audit/test_wave") and not lower.startswith("addons/"):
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

    required_paths = [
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
        "core/UISfx.gd",
        "core/MenuBgm.gd",
        "scenes/BootSplash.tscn",
        "scenes/BootSplash.gd",
        "scenes/MainMenu.tscn",
        "scenes/MainMenu.gd",
        "scenes/Main.tscn",
        "assets/routes_baked/rt00_test_corridor.scn",
        "tools/pipeline/bake_route_cache.gd",
        "tools/pipeline/verify_bus_asset.py",
        "tools/pipeline/build_dlc_packs.py",
        "tools/pipeline/generate_ui_skins_and_icons.py",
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
        ".agents/plugins/bsvn-studio/plugin.json",
        ".agents/plugins/bsvn-studio/hooks/pre_tool_guard.py",
        ".agents/plugins/bsvn-studio/hooks/session_start.py",
        "tools/ci/run_godot_guarded.ps1",
        "tools/studio/workflows/wave_dispatch.py",
    ]
    for rp in required_paths:
        if not os.path.isfile(os.path.join(REPO_ROOT, *rp.split("/"))):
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

    project_version = ""
    proj_path = os.path.join(REPO_ROOT, "project.godot")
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

    # Run ADR-0007 dynamic Data-Driven Content Registry manifest asset verification
    buses_json = os.path.join(REPO_ROOT, "data", "buses.json")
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
                        if not os.path.isfile(os.path.join(REPO_ROOT, *rel_asset.split("/"))):
                            errors.append(f"[REGISTRY] Bus '{b.get('id')}' missing {k}: {rp_val}")
        except Exception as exc:
            errors.append(f"[REGISTRY] Failed verifying data/buses.json: {exc}")

    routes_json = os.path.join(REPO_ROOT, "data", "routes.json")
    if os.path.isfile(routes_json):
        try:
            rdata = json.load(open(routes_json, "r", encoding="utf-8"))
            for rt in rdata.get("routes") or []:
                if not isinstance(rt, dict) or rt.get("dlc_pack_id"):
                    continue
                dp_val = str(rt.get("detail_path") or "")
                if dp_val.startswith("res://"):
                    rel_detail = dp_val[len("res://"):]
                    if not os.path.isfile(os.path.join(REPO_ROOT, *rel_detail.split("/"))):
                        errors.append(f"[REGISTRY] Route '{rt.get('id')}' missing detail_path: {dp_val}")
        except Exception as exc:
            errors.append(f"[REGISTRY] Failed verifying data/routes.json: {exc}")

    # Run ADR-0007 mechanical gates
    size_stats = _check_mobile_size_budget(errors, warnings)
    ssot_checked = _check_context_freshness(project_version, errors)
    i18n_keys, i18n_tips = _check_localization_parity(
        os.path.join(REPO_ROOT, "core", "Localization.gd"), errors
    )

    ipa_str = f"{size_stats['last_ipa_mb']:.2f} MB" if size_stats["last_ipa_mb"] is not None else "n/a"
    print(
        f"[AUDIT] Scanned {scanned} text/code/config files "
        f"({json_count} JSON, {glb_count} GLB, {import_uid_count} .import UIDs, "
        f"{vram_tex_checked} VRAM textures, {gd_checked} GDScripts, "
        f"{ssot_checked} SSOT docs <40KB, {i18n_keys} VI/EN keys + {i18n_tips} tips)."
    )
    print(
        f"[SIZE] Exported mobile assets={size_stats['exported_mb']:.2f} MB | "
        f"last_ipa={ipa_str} | est_base={size_stats['est_base_mb']:.2f} MB | "
        f"DLC_TIER={size_stats['tier']} (Green<100 / Amber 100-124 / Red>=125 / HardFail>=150 MB)."
    )
    for w in warnings:
        print(f"[WARN] {w}")
    if errors:
        for err in errors:
            print(f"[FAIL] {err}")
        print(f"[FAIL] Static Audit FAILED ({len(errors)} error(s)).")
        return 1

    print("[PASS] Static Audit, 0-Emoji, Asset-Only DLC, Secret, Size, Modularity, Context & I18N Gates PASSED (0 errors).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
