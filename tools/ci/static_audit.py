#!/usr/bin/env python3
"""Static Audit, 0-Emoji Gate, Asset-Only DLC Gate, Commercial Secret Check,
3-Tier Mobile Size Traffic Light, GDScript Line Ceilings, Living Context Freshness
& VI/EN Localization Parity Audit for Bus Simulator Viet Nam (ADR-0007).
"""

import fnmatch
import hashlib
import json
import math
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
SSOT_PROACTIVE_WARN_CAPS = {
    "docs/studio/PROJECT_STATE.md": 14336,
    "docs/studio/ARCHITECTURE_MAP.md": 14336,
    "docs/studio/MAP_PRODUCTION_STANDARD.md": 14336,
    "docs/studio/BUG_LEDGER.md": 22528,
    "docs/studio/SPRINT_BOARD.md": 30720,
}

# ADR-0007 + ADR-0008 Rev 6.4 Thin Facade Line Ceilings
MAIN_FACADE_MAX_LINES = 400
CORE_THIN_FACADE_MAX_LINES = 400
CORE_THIN_FACADE_SCRIPTS = (
    "scenes/Main.gd",
    "scenes/MainMenu.gd",
    "scenes/BootSplash.gd",
    "gameplay/CameraRig.gd",
    "gameplay/BusController.gd",
    "gameplay/VehiclePhysics.gd",
    "ui/DrivingHUD.gd",
    "ui/PauseMenu.gd",
    "ui/SettingsModal.gd",
    "world/EnvironmentLighting.gd",
    "world/RoadBuilder.gd",
    "world/WorldStreamer.gd",
    "world/AudioManager.gd",
    "core/DataCatalog.gd",
    "core/DLCManager.gd",
)

# ADR-0008 Rev 6.4 Hybrid 3D Base Traffic GLB Contract
REV64_REQUIRED_TRAFFIC_GLBS = (
    "traffic_vn_motorbike.glb",
    "traffic_vn_sedan.glb",
    "traffic_vn_suv_pickup.glb",
    "traffic_vn_box_truck.glb",
    "traffic_vn_flatbed_truck.glb",
    "traffic_vn_container_tractor.glb",
    "traffic_vn_coach_45.glb",
)

# ADR-0002 + ADR-0007 Three-Tier Mobile Size Traffic Light
SIZE_GREEN_MAX_MB = 100.0
SIZE_AMBER_MAX_MB = 125.0
SIZE_HARD_FAIL_MB = 150.0
EXPORTED_ASSETS_HARD_FAIL_MB = 115.0
DLC_OFFLOADED_HARD_FAIL_MB = 1800.0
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


def _read_export_exclude_filters(export_presets_path: str) -> list:
    """Read comma-separated exclude_filter glob lists from every preset in export_presets.cfg."""
    preset_filters = []
    if not os.path.isfile(export_presets_path):
        return preset_filters
    try:
        with open(export_presets_path, "r", encoding="utf-8") as epf:
            for raw_ln in epf:
                m = re.match(r'^exclude_filter="([^"]*)"$', raw_ln.strip())
                if not m:
                    continue
                pats = [p.strip().replace("\\", "/").lower() for p in m.group(1).split(",") if p.strip()]
                preset_filters.append(pats)
    except OSError:
        return []
    return preset_filters


def _is_dlc_offloaded_asset(rel_fp_lower: str, preset_filters: list) -> bool:
    """Return True if an asset path is excluded from Base export across all mobile presets."""
    if not preset_filters:
        return False
    return all(
        any(fnmatch.fnmatchcase(rel_fp_lower, pat) for pat in pats)
        for pats in preset_filters
    )


def _check_mobile_size_budget(errors: list, warnings: list) -> dict:
    assets_dir = os.path.join(REPO_ROOT, "assets")
    preset_filters = _read_export_exclude_filters(os.path.join(REPO_ROOT, "export_presets.cfg"))
    exported_bytes = 0
    dlc_offloaded_bytes = 0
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
                    continue
                rel_fp_lower = f"{rel_root}/{fn.lower()}"
                if _is_dlc_offloaded_asset(rel_fp_lower, preset_filters):
                    dlc_offloaded_bytes += sz
                else:
                    exported_bytes += sz

    exported_mb = exported_bytes / (1024.0 * 1024.0)
    dlc_offloaded_mb = dlc_offloaded_bytes / (1024.0 * 1024.0)
    staging_mb = staging_bytes / (1024.0 * 1024.0)

    if dlc_offloaded_mb >= DLC_OFFLOADED_HARD_FAIL_MB:
        errors.append(
            f"[SIZE_BUDGET] DLC-offloaded assets {dlc_offloaded_mb:.2f} MB >= "
            f"{DLC_OFFLOADED_HARD_FAIL_MB:.0f} MB hard cap (ADR-0002). Split into multiple <1.8 GiB .pck packs."
        )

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
        "dlc_offloaded_mb": dlc_offloaded_mb,
        "staging_mb": staging_mb,
        "last_ipa_mb": last_ipa_mb,
        "est_base_mb": est_base_mb,
        "tier": tier,
    }


def _check_context_freshness(
    project_version: str,
    errors: list,
    warnings: list = None,
    repo_root: str = REPO_ROOT,
) -> int:
    """Enforce ADR-0007 Living Context Freshness: active SSOT docs < 40 KB, version-synced & [SSOT_BUDGET] warnings."""
    ssot_docs = [
        "AGENTS.md",
        "ROADMAP.md",
        "docs/studio/PROJECT_STATE.md",
        "docs/studio/ARCHITECTURE_MAP.md",
        "docs/studio/MAP_PRODUCTION_STANDARD.md",
        "docs/studio/TECH_CONTRACTS.md",
        "docs/studio/SPRINT_BOARD.md",
        "docs/studio/BUG_LEDGER.md",
        "docs/studio/STUDIO_CHARTER.md",
        "docs/studio/GDD.md",
        "docs/studio/ART_BIBLE.md",
        ".agents/plugins/bsvn-studio/skills/vietnam-map-production/SKILL.md",
    ]
    contracts_dir = os.path.join(repo_root, "docs", "studio", "contracts")
    if os.path.isdir(contracts_dir):
        for fn in sorted(os.listdir(contracts_dir)):
            if fn.endswith(".md"):
                ssot_docs.append(f"docs/studio/contracts/{fn}")

    checked_docs = 0
    for rel in ssot_docs:
        ap = os.path.join(repo_root, *rel.split("/"))
        if not os.path.isfile(ap):
            continue
        checked_docs += 1
        sz = os.path.getsize(ap)
        if sz > MAX_ACTIVE_SSOT_BYTES:
            errors.append(
                f"[CONTEXT_SIZE] Active SSOT doc '{rel}' is {sz} bytes (> {MAX_ACTIVE_SSOT_BYTES} B / 40 KB cap). "
                "Shard or archive old history into docs/studio/ARCHIVE/ (ADR-0007)."
            )
        elif warnings is not None and rel in SSOT_PROACTIVE_WARN_CAPS and sz > SSOT_PROACTIVE_WARN_CAPS[rel]:
            cap_b = SSOT_PROACTIVE_WARN_CAPS[rel]
            warnings.append(
                f"[SSOT_BUDGET] Active SSOT doc '{rel}' is {sz} B ({sz/1024.0:.1f} KB > {cap_b // 1024} KB proactive archive threshold). "
                "Archive older history into docs/studio/ARCHIVE/ (ADR-0007 / Rev 6.4)."
            )

    if project_version:
        ps_path = os.path.join(repo_root, "docs", "studio", "PROJECT_STATE.md")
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

        rm_path = os.path.join(repo_root, "ROADMAP.md")
        if os.path.isfile(rm_path):
            with open(rm_path, "r", encoding="utf-8") as f:
                rm_text = f.read()
            m = re.search(r"Active Version:\s*`([^`]+)`", rm_text)
            if not m or m.group(1).strip() != project_version:
                found_v = m.group(1).strip() if m else "missing"
                errors.append(
                    f"[CONTEXT_SYNC] ROADMAP.md Active Version ({found_v}) != project.godot ({project_version})"
                )

        dlc_path = os.path.join(repo_root, "dlc_manifest.json")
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


def _check_thin_facades(errors: list, repo_root: str = REPO_ROOT) -> int:
    """Enforce ADR-0007 + ADR-0008 Rev 6.4 [THIN_FACADE] Hard CI Fail (Main.gd <= 400 L, core facades < 400 L)."""
    checked = 0
    for rel in CORE_THIN_FACADE_SCRIPTS:
        ap = os.path.join(repo_root, *rel.split("/"))
        if not os.path.isfile(ap):
            if rel == "scenes/Main.gd":
                errors.append("[THIN_FACADE] Missing required Thin Facade script: scenes/Main.gd")
            continue
        checked += 1
        try:
            with open(ap, "r", encoding="utf-8") as f:
                lcnt = len(f.read().splitlines())
        except OSError as exc:
            errors.append(f"[THIN_FACADE] Failed reading {rel}: {exc}")
            continue
        if rel == "scenes/Main.gd":
            if lcnt > MAIN_FACADE_MAX_LINES:
                errors.append(
                    f"[THIN_FACADE] scenes/Main.gd has {lcnt} lines (> {MAIN_FACADE_MAX_LINES} hard ceiling; "
                    "keep Main.gd <= 400 L and delegate to scenes/main/* per ADR-0008 Rev 6.4)."
                )
        elif lcnt >= CORE_THIN_FACADE_MAX_LINES:
            errors.append(
                f"[THIN_FACADE] Core Thin Facade '{rel}' has {lcnt} lines (>= {CORE_THIN_FACADE_MAX_LINES} cap; "
                "extract domain logic into submodules per ADR-0007)."
            )
    return checked


def _split_top_level_args(arg_str: str) -> list:
    parts = []
    depth = 0
    in_q = ""
    esc = False
    start = 0
    for i, ch in enumerate(arg_str):
        if esc:
            esc = False
            continue
        if in_q:
            if ch == "\\":
                esc = True
            elif ch == in_q:
                in_q = ""
            continue
        if ch in ("'", '"'):
            in_q = ch
        elif ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth = max(0, depth - 1)
        elif ch == "," and depth == 0:
            parts.append(arg_str[start:i].strip())
            start = i + 1
    tail = arg_str[start:].strip()
    if tail:
        parts.append(tail)
    return parts


def _scan_pbr_compiler_derive_normal(py_text: str, rel: str, errors: list) -> None:
    """Reject active non-comment calls to derive_normal_from_albedo(..., strength > 1.0)."""
    clean_lines = [_strip_gd_comment(ln) for ln in py_text.splitlines()]
    clean_code = "\n".join(clean_lines)
    pat = re.compile(r"\bderive_normal_from_albedo\s*\(")
    for m in pat.finditer(clean_code):
        prefix = clean_code[max(0, m.start() - 16):m.start()]
        is_def = bool(re.search(r"\bdef\s+$", prefix))
        # Extract balanced parenthesis body
        i = m.end()
        depth = 1
        in_q = ""
        esc = False
        while i < len(clean_code) and depth > 0:
            ch = clean_code[i]
            if esc:
                esc = False
            elif in_q:
                if ch == "\\":
                    esc = True
                elif ch == in_q:
                    in_q = ""
            else:
                if ch in ("'", '"'):
                    in_q = ch
                elif ch == "(":
                    depth += 1
                elif ch == ")":
                    depth -= 1
            i += 1
        inner = clean_code[m.end():max(m.end(), i - 1)]
        lno = clean_code[:m.start()].count("\n") + 1

        if is_def:
            m_def = re.search(r"\bstrength\s*(?::\s*float)?\s*=\s*([-+]?\d+(?:\.\d+)?)", inner)
            if m_def and float(m_def.group(1)) > 1.0:
                errors.append(
                    f"[REV64_PBR_NORMAL] {rel}:{lno} def derive_normal_from_albedo default strength={m_def.group(1)} > 1.0 "
                    "(ADR-0008 Rev 6.4 bans raw high-strength luminance normals)"
                )
            continue

        m_kw = re.search(r"\bstrength\s*=\s*([-+]?\d+(?:\.\d+)?)", inner)
        if m_kw and float(m_kw.group(1)) > 1.0:
            errors.append(
                f"[REV64_PBR_NORMAL] {rel}:{lno} active call derive_normal_from_albedo(..., strength={m_kw.group(1)}) > 1.0 "
                "(ADR-0008 Rev 6.4 bans raw high-strength luminance normals)"
            )
            continue
        args = _split_top_level_args(inner)
        if len(args) >= 3:
            m_pos = re.match(r"^([-+]?\d+(?:\.\d+)?)$", args[2])
            if m_pos and float(m_pos.group(1)) > 1.0:
                errors.append(
                    f"[REV64_PBR_NORMAL] {rel}:{lno} active call derive_normal_from_albedo(..., {m_pos.group(1)}) strength > 1.0 "
                    "(ADR-0008 Rev 6.4 bans raw high-strength luminance normals)"
                )


def _check_rev64_pbr_normal_gate(errors: list, repo_root: str = REPO_ROOT) -> dict:
    """Enforce ADR-0008 Rev 6.4 [REV64_PBR_NORMAL] Hard CI Fail across imports, SectorAssetBatcher & PBR compilers."""
    hq_imports = 0
    for scan_dir in (
        os.path.join(repo_root, "assets", "world_vn", "textures"),
        os.path.join(repo_root, "assets", "models", "traffic"),
    ):
        if not os.path.isdir(scan_dir):
            continue
        for root_dir, dirnames, filenames in os.walk(scan_dir):
            dirnames.sort()
            for fn in sorted(filenames):
                if not fn.endswith("_normal.png.import"):
                    continue
                hq_imports += 1
                fp = os.path.join(root_dir, fn)
                rel = os.path.relpath(fp, repo_root).replace("\\", "/")
                try:
                    txt = open(fp, "r", encoding="utf-8").read()
                except OSError as exc:
                    errors.append(f"[REV64_PBR_NORMAL] Failed reading {rel}: {exc}")
                    continue
                if "compress/high_quality=true" not in txt:
                    errors.append(
                        f"[REV64_PBR_NORMAL] Normal map import missing compress/high_quality=true: {rel} (ADR-0008 Rev 6.4)"
                    )

    batcher_path = os.path.join(repo_root, "world", "map", "SectorAssetBatcher.gd")
    if not os.path.isfile(batcher_path):
        errors.append("[REV64_PBR_NORMAL] Missing world/map/SectorAssetBatcher.gd for UV2 detail-normal gate check")
    else:
        try:
            b_code = _strip_gd_comments(open(batcher_path, "r", encoding="utf-8").read())
            if "ARRAY_FORMAT_TEX_UV2" not in b_code:
                errors.append(
                    "[REV64_PBR_NORMAL] world/map/SectorAssetBatcher.gd must gate detail_normal using ARRAY_FORMAT_TEX_UV2 "
                    "(ADR-0008 Rev 6.4 forbids detail_normal on UV1-only textured atlases)"
                )
        except OSError as exc:
            errors.append(f"[REV64_PBR_NORMAL] Failed reading world/map/SectorAssetBatcher.gd: {exc}")

    compilers_checked = 0
    wvn_tools = os.path.join(repo_root, "tools", "blender", "world_vn")
    if os.path.isdir(wvn_tools):
        for fn in sorted(os.listdir(wvn_tools)):
            if fn == "compile_pbr_textures_v2.py" or re.match(r"^compile_km0\d+_pbr_textures\.py$", fn):
                compilers_checked += 1
                fp = os.path.join(wvn_tools, fn)
                rel = os.path.relpath(fp, repo_root).replace("\\", "/")
                try:
                    _scan_pbr_compiler_derive_normal(open(fp, "r", encoding="utf-8").read(), rel, errors)
                except OSError as exc:
                    errors.append(f"[REV64_PBR_NORMAL] Failed reading {rel}: {exc}")

    return {"hq_imports": hq_imports, "compilers": compilers_checked}


def _check_rev64_vehicle_quality_gate(errors: list, repo_root: str = REPO_ROOT) -> dict:
    """Enforce ADR-0008 Rev 6.4 [REV64_VEHICLE_QUALITY] Hard CI Fail on 7 Base Traffic GLBs, imports & base_props.json."""
    traffic_dir = os.path.join(repo_root, "assets", "models", "traffic")
    valid_glbs = 0
    imports_checked = 0

    for fname in REV64_REQUIRED_TRAFFIC_GLBS:
        fp = os.path.join(traffic_dir, fname)
        rel = f"assets/models/traffic/{fname}"
        if not os.path.isfile(fp):
            errors.append(f"[REV64_VEHICLE_QUALITY] Missing required Base traffic GLB: {rel}")
            continue
        try:
            with open(fp, "rb") as bf:
                magic = bf.read(4)
            if magic != b"glTF":
                errors.append(f"[REV64_VEHICLE_QUALITY] Invalid glTF magic header in {rel}")
            else:
                valid_glbs += 1
        except OSError as exc:
            errors.append(f"[REV64_VEHICLE_QUALITY] Failed reading {rel}: {exc}")

    if os.path.isdir(traffic_dir):
        for fn in sorted(os.listdir(traffic_dir)):
            if not fn.endswith(".glb.import"):
                continue
            imports_checked += 1
            imp_fp = os.path.join(traffic_dir, fn)
            rel = f"assets/models/traffic/{fn}"
            try:
                imp_txt = open(imp_fp, "r", encoding="utf-8").read()
            except OSError as exc:
                errors.append(f"[REV64_VEHICLE_QUALITY] Failed reading {rel}: {exc}")
                continue
            if "meshes/generate_lods=true" not in imp_txt:
                errors.append(
                    f"[REV64_VEHICLE_QUALITY] Traffic GLB import must set meshes/generate_lods=true: {rel}"
                )

    bp_path = os.path.join(repo_root, "data", "world_catalogs", "base_props.json")
    registered = 0
    if not os.path.isfile(bp_path):
        errors.append("[REV64_VEHICLE_QUALITY] Missing data/world_catalogs/base_props.json")
    else:
        try:
            bp_data = json.load(open(bp_path, "r", encoding="utf-8"))
            acat = bp_data.get("asset_catalog") if isinstance(bp_data, dict) else None
            if not isinstance(acat, dict):
                errors.append("[REV64_VEHICLE_QUALITY] data/world_catalogs/base_props.json missing asset_catalog object")
            else:
                for fname in REV64_REQUIRED_TRAFFIC_GLBS:
                    stem = fname[:-4]
                    expected_res = f"res://assets/models/traffic/{fname}"
                    val = str(acat.get(stem) or "").strip()
                    if val != expected_res:
                        errors.append(
                            f"[REV64_VEHICLE_QUALITY] base_props.json asset_catalog['{stem}']={val!r} != {expected_res!r}"
                        )
                    else:
                        registered += 1
        except Exception as exc:
            errors.append(f"[REV64_VEHICLE_QUALITY] Failed parsing data/world_catalogs/base_props.json: {exc}")

    return {"valid_glbs": valid_glbs, "imports_checked": imports_checked, "registered": registered}


SHA256_HEX_RE = re.compile(r"^[0-9a-f]{64}$")
MAP_GPS_LAT_RE = re.compile(r"\b(?:[89]|1\d|2[0-4])\.\d{3,6}\b")
MAP_GPS_LON_RE = re.compile(r"\b10[2-9]\.\d{3,6}\b")
MAP_STOP_RE = re.compile(r"(?i)\bstop\s*\d+\b")
MAP_FLANK_L_RE = re.compile(r"(?i)(?:\bleft\b|\bnw\b|bên trái|\btrái\b|tây bắc|lề trái)")
MAP_FLANK_R_RE = re.compile(r"(?i)(?:\bright\b|\bse\b|bên phải|\bphải\b|đông nam|lề phải)")
SEG_NUM_RE = re.compile(r"(?i)seg_?(\d+)")


def _extract_seg_num(sector_id: str, rel: str = "") -> int:
    """Extract numeric segment index (seg_01 -> 1, seg_02 -> 2; 0 if absent)."""
    for candidate in (sector_id, os.path.basename(rel or "")):
        if not candidate:
            continue
        m = SEG_NUM_RE.search(str(candidate))
        if m:
            return int(m.group(1))
    return 0


def _sha256_file(abs_path: str) -> str:
    h = hashlib.sha256()
    with open(abs_path, "rb") as f:
        while True:
            chunk = f.read(1048576)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _check_survey_evidence(sd: dict, rel: str, repo_root: str, errors: list) -> None:
    """Enforce ADR-0008 Rev 5.2 (seg_01) & Rev 6.0 (seg_02+) field survey & SHA-256 anti-spoofing gate."""
    se = sd.get("survey_evidence")
    if not isinstance(se, dict) or not se:
        errors.append(
            f"[MAP_SURVEY] Sector {rel} missing required 'survey_evidence' dict (ADR-0008 Rev 5.2)."
        )
        return

    sector_id = str(sd.get("sector_id") or "").strip().lower()
    seg_num = _extract_seg_num(sector_id, rel)
    is_rev6 = seg_num >= 2
    stage_str = str(sd.get("stage") or "").strip().lower()
    m_km = re.search(r"km(\d+)", stage_str)
    if m_km:
        max_km = int(m_km.group(1))
        for k_idx in range(1, max_km + 1):
            req_k = f"km{k_idx:02d}"
            if req_k not in se:
                errors.append(
                    f"[MAP_SURVEY] Sector {rel} (stage={stage_str}) missing survey_evidence entry '{req_k}'."
                )

    has_local_staging = os.path.isdir(os.path.join(repo_root, "_staging", "geo"))
    sat_dir = os.path.join(repo_root, "_staging", "geo", "satellite")

    for skey, ev in sorted(se.items()):
        tag = f"{rel}[survey_evidence.{skey}]"
        if not isinstance(ev, dict):
            errors.append(f"[MAP_SURVEY] {tag} must be a JSON object.")
            continue

        # 1. Blueprint file in git (>= 3 KB, GPS coords, Stop table, dual Left/Right flanks)
        bp_rel = str(ev.get("blueprint_path") or "").replace("\\", "/").strip()
        if not bp_rel.startswith("docs/studio/blueprints/") or not bp_rel.endswith(".md") or ".." in bp_rel:
            errors.append(f"[MAP_SURVEY] {tag} invalid blueprint_path '{bp_rel}'.")
        else:
            bp_abs = os.path.join(repo_root, bp_rel)
            if not os.path.isfile(bp_abs):
                errors.append(f"[MAP_SURVEY] {tag} blueprint_path not found in repo: {bp_rel}")
            else:
                bp_bytes = os.path.getsize(bp_abs)
                if bp_bytes < 3072:
                    errors.append(f"[MAP_SURVEY] {tag} blueprint '{bp_rel}' too small ({bp_bytes} B < 3072 B).")
                try:
                    bp_txt = open(bp_abs, "r", encoding="utf-8").read()
                    if "|" not in bp_txt or not MAP_STOP_RE.search(bp_txt):
                        errors.append(f"[MAP_SURVEY] {tag} blueprint '{bp_rel}' missing Stop table.")
                    if not (MAP_GPS_LAT_RE.search(bp_txt) and MAP_GPS_LON_RE.search(bp_txt)):
                        errors.append(f"[MAP_SURVEY] {tag} blueprint '{bp_rel}' missing real decimal GPS coords.")
                    if not (MAP_FLANK_L_RE.search(bp_txt) and MAP_FLANK_R_RE.search(bp_txt)):
                        errors.append(f"[MAP_SURVEY] {tag} blueprint '{bp_rel}' missing dual-flank Left/Right coverage.")
                except OSError as exc:
                    errors.append(f"[MAP_SURVEY] {tag} failed reading blueprint '{bp_rel}': {exc}")

        # 2. Numeric survey minimums & dual-flank / dual-direction enforcement
        def _req_int(field: str, min_v: int):
            val = ev.get(field)
            if not isinstance(val, int) or isinstance(val, bool) or val < min_v:
                errors.append(f"[MAP_SURVEY] {tag} requires {field} >= {min_v} (got {val!r}).")

        _req_int("streetview_stops", 8)
        _req_int("streetview_captures", 25)
        if ev.get("dual_flank_verified") is not True:
            errors.append(f"[MAP_SURVEY] {tag} requires dual_flank_verified == true.")
        _req_int("flank_left_captures", 8)
        _req_int("flank_right_captures", 8)
        _req_int("opposite_dir_captures", 4)

        # 3. SHA-256 sample integrity (>= 8 unique files & unique 64-hex digests covering both flanks)
        samples = ev.get("streetview_sha256_samples")
        valid_samples = []
        if not isinstance(samples, list) or len(samples) < 8:
            errors.append(
                f"[MAP_SURVEY] {tag} requires >= 8 entries in streetview_sha256_samples "
                f"(got {len(samples) if isinstance(samples, list) else type(samples).__name__})."
            )
        else:
            seen_files = set()
            seen_hashes = set()
            seen_flanks = set()
            for idx, item in enumerate(samples):
                if not isinstance(item, dict):
                    errors.append(f"[MAP_SURVEY] {tag} streetview_sha256_samples[{idx}] must be an object.")
                    continue
                fname = str(item.get("file") or "").strip()
                digest = str(item.get("sha256") or "").strip().lower()
                flank = str(item.get("flank") or "").strip().lower()
                if not fname or "/" in fname or "\\" in fname or ".." in fname:
                    errors.append(f"[MAP_SURVEY] {tag} sample[{idx}] invalid filename '{fname}'.")
                    continue
                if not SHA256_HEX_RE.match(digest):
                    errors.append(f"[MAP_SURVEY] {tag} sample[{idx}] ('{fname}') invalid 64-hex sha256.")
                    continue
                seen_files.add(fname)
                seen_hashes.add(digest)
                if flank:
                    seen_flanks.add(flank)
                valid_samples.append((fname, digest))
            if len(seen_files) < 8:
                errors.append(f"[MAP_SURVEY] {tag} needs >= 8 distinct files in streetview_sha256_samples (got {len(seen_files)}).")
            if len(seen_hashes) < 8:
                errors.append(f"[MAP_SURVEY] {tag} needs >= 8 distinct sha256 digests in streetview_sha256_samples (got {len(seen_hashes)}).")
            if seen_flanks and not (("left" in seen_flanks) and ("right" in seen_flanks)):
                errors.append(f"[MAP_SURVEY] {tag} streetview_sha256_samples flanks must cover both left & right (got {sorted(seen_flanks)}).")

        # 4. Satellite refs & DEM source (Rev 5.2 z17 for seg_01; Rev 6.0 z18 + metric_ for seg_02+)
        sat_refs = ev.get("satellite_refs")
        if is_rev6:
            has_z18_ref = isinstance(sat_refs, list) and any("z18" in str(x).lower() for x in sat_refs)
            has_metric_ref = isinstance(sat_refs, list) and any(
                os.path.basename(str(x).replace("\\", "/").strip()).lower().startswith("metric_")
                for x in sat_refs
            )
            if not has_z18_ref:
                errors.append(
                    f"[MAP_SURVEY] {tag} requires satellite_refs with >= 1 z18 satellite image reference (ADR-0008 Rev 6.0)."
                )
            if not has_metric_ref:
                errors.append(
                    f"[MAP_SURVEY] {tag} requires satellite_refs with >= 1 metric_ Orthophoto overlay reference (ADR-0008 Rev 6.0)."
                )
        else:
            if not isinstance(sat_refs, list) or not sat_refs or not any("z17" in str(x).lower() for x in sat_refs):
                errors.append(f"[MAP_SURVEY] {tag} requires satellite_refs with >= 1 z17 satellite image reference.")

        dem_src = ev.get("dem_source")
        dem_ok = False
        if isinstance(dem_src, dict):
            prov = str(dem_src.get("provider") or "").strip()
            emin = dem_src.get("elev_min_m")
            emax = dem_src.get("elev_max_m")
            dem_ok = (
                bool(prov)
                and isinstance(emin, (int, float)) and not isinstance(emin, bool)
                and isinstance(emax, (int, float)) and not isinstance(emax, bool)
                and float(emax) > float(emin)
            )
        elif isinstance(dem_src, str) and "dem" in dem_src.lower() and re.search(r"-?\d+(?:\.\d+)?", dem_src):
            dem_ok = True
        if not dem_ok:
            errors.append(f"[MAP_SURVEY] {tag} requires valid dem_source (provider + elev_min_m < elev_max_m).")

        # 4b. ADR-0008 Rev 6.0 gates for seg_02+: geo_scouting_ref, Fishbone survey, vertical_profile_lock
        geo_ref = ""
        geo_ref_syntax_ok = False
        if is_rev6:
            geo_ref = str(ev.get("geo_scouting_ref") or "").replace("\\", "/").strip()
            if (
                geo_ref.startswith("_staging/geo/")
                and geo_ref.lower().endswith(".json")
                and ".." not in geo_ref
            ):
                geo_ref_syntax_ok = True
            else:
                errors.append(
                    f"[MAP_SURVEY] {tag} requires geo_scouting_ref pointing to _staging/geo/*.json (ADR-0008 Rev 6.0)."
                )

            sr_cap = ev.get("side_road_captures")
            b2_cap = ev.get("belt2_axis_captures")
            sr_note = ev.get("side_road_survey_note")
            has_fishbone_caps = (
                isinstance(sr_cap, int)
                and not isinstance(sr_cap, bool)
                and sr_cap >= 2
                and isinstance(b2_cap, int)
                and not isinstance(b2_cap, bool)
                and b2_cap >= 0
            )
            has_fishbone_note = isinstance(sr_note, str) and len(sr_note.strip()) >= 20
            if not (has_fishbone_caps or has_fishbone_note):
                errors.append(
                    f"[MAP_SURVEY] {tag} requires Fishbone Survey: either "
                    "(side_road_captures >= 2 AND belt2_axis_captures >= 0) or "
                    "non-empty side_road_survey_note (>= 20 chars) (ADR-0008 Rev 6.0)."
                )

            vpl = ev.get("vertical_profile_lock")
            vpl_ok = vpl is True
            if not vpl_ok and isinstance(vpl, dict):
                dy_v = vpl.get("max_join_dy_m")
                vpl_ok = (
                    isinstance(dy_v, (int, float))
                    and not isinstance(dy_v, bool)
                    and math.isfinite(float(dy_v))
                    and 0.0 <= float(dy_v) <= 0.001
                )
            if not vpl_ok:
                errors.append(
                    f"[MAP_SURVEY] {tag} requires vertical_profile_lock == true or "
                    "dict with 0 <= max_join_dy_m <= 0.001 (ADR-0008 Rev 6.0)."
                )

        # 5. staging_archived flag + local anti-spoofing disk verification
        archived = ev.get("staging_archived")
        if not isinstance(archived, bool):
            errors.append(f"[MAP_SURVEY] {tag} requires boolean staging_archived.")
            continue

        sv_dir_rel = str(ev.get("streetview_dir") or "").replace("\\", "/").strip()
        if not sv_dir_rel.startswith("_staging/geo/streetview") or ".." in sv_dir_rel:
            errors.append(f"[MAP_SURVEY] {tag} invalid streetview_dir '{sv_dir_rel}'.")
            continue

        if has_local_staging and not archived:
            sv_abs = os.path.join(repo_root, sv_dir_rel)
            if not os.path.isdir(sv_abs):
                errors.append(
                    f"[MAP_SURVEY] {tag} staging_archived=false on local machine but streetview_dir missing: {sv_dir_rel}"
                )
            else:
                is_legacy_seg01_km01 = (sector_id == "seg_01_tphcm_bxmd") and (skey.lower() == "km01")
                valid_img_cnt = 0
                for img_fn in os.listdir(sv_abs):
                    if not img_fn.lower().endswith((".png", ".jpg", ".jpeg")):
                        continue
                    dims = None
                    try:
                        dims = _read_image_dims(os.path.join(sv_abs, img_fn))
                    except OSError:
                        dims = None
                    if dims is None:
                        continue
                    w, h = dims
                    if (w >= 800 and h >= 500) or (is_legacy_seg01_km01 and w >= 720 and h >= 720):
                        valid_img_cnt += 1
                if valid_img_cnt < 25:
                    errors.append(
                        f"[MAP_SURVEY] {tag} local disk has only {valid_img_cnt} valid Street View images "
                        f"(>=800x500) in {sv_dir_rel}; need >= 25."
                    )
                for fname, expected_hex in valid_samples:
                    fp = os.path.join(sv_abs, fname)
                    if not os.path.isfile(fp):
                        errors.append(f"[MAP_SURVEY] {tag} SHA-256 sample missing on disk: {sv_dir_rel}/{fname}")
                        continue
                    try:
                        actual_hex = _sha256_file(fp)
                    except OSError as exc:
                        errors.append(f"[MAP_SURVEY] {tag} failed hashing {sv_dir_rel}/{fname}: {exc}")
                        continue
                    if actual_hex != expected_hex:
                        errors.append(
                            f"[MAP_SURVEY] {tag} SHA-256 MISMATCH for {sv_dir_rel}/{fname} "
                            f"(expected {expected_hex[:12]}..., disk {actual_hex[:12]}...)."
                        )

            if isinstance(sat_refs, list):
                if is_rev6 and not os.path.isdir(sat_dir):
                    errors.append(
                        f"[MAP_SURVEY] {tag} staging_archived=false on local machine but _staging/geo/satellite/ missing."
                    )
                elif os.path.isdir(sat_dir):
                    for sref in sat_refs:
                        sname = os.path.basename(str(sref).replace("\\", "/").strip())
                        if not sname:
                            continue
                        spath = os.path.join(sat_dir, sname)
                        if not os.path.isfile(spath) or os.path.getsize(spath) < 4096:
                            errors.append(f"[MAP_SURVEY] {tag} satellite_ref missing/empty on disk: _staging/geo/satellite/{sname}")

            if is_rev6 and geo_ref_syntax_ok:
                geo_abs = os.path.join(repo_root, *geo_ref.split("/"))
                if not os.path.isfile(geo_abs):
                    errors.append(
                        f"[MAP_SURVEY] {tag} geo_scouting_ref missing on disk: {geo_ref} (ADR-0008 Rev 6.0)."
                    )
                else:
                    try:
                        gdata = json.load(open(geo_abs, "r", encoding="utf-8"))
                        if not isinstance(gdata, dict):
                            errors.append(f"[MAP_SURVEY] {tag} geo_scouting_ref '{geo_ref}' must be a JSON object.")
                        else:
                            for req_gk in ("side_roads_full", "building_footprints"):
                                gval = gdata.get(req_gk)
                                if not isinstance(gval, (list, dict)) or len(gval) == 0:
                                    errors.append(
                                        f"[MAP_SURVEY] {tag} geo_scouting_ref '{geo_ref}' missing non-empty '{req_gk}' (ADR-0008 Rev 6.0)."
                                    )
                    except Exception as exc:
                        errors.append(f"[MAP_SURVEY] {tag} failed parsing geo_scouting_ref '{geo_ref}': {exc}")


VALID_APRON_MATERIALS = {"asphalt", "concrete", "yard_concrete"}


def _seam_catmull3(p0, p1, p2, p3, t: float):
    t2 = t * t
    t3 = t2 * t
    return (
        0.5 * ((2.0 * p1[0]) + (-p0[0] + p2[0]) * t + (2.0 * p0[0] - 5.0 * p1[0] + 4.0 * p2[0] - p3[0]) * t2 + (-p0[0] + 3.0 * p1[0] - 3.0 * p2[0] + p3[0]) * t3),
        0.5 * ((2.0 * p1[1]) + (-p0[1] + p2[1]) * t + (2.0 * p0[1] - 5.0 * p1[1] + 4.0 * p2[1] - p3[1]) * t2 + (-p0[1] + 3.0 * p1[1] - 3.0 * p2[1] + p3[1]) * t3),
        0.5 * ((2.0 * p1[2]) + (-p0[2] + p2[2]) * t + (2.0 * p0[2] - 5.0 * p1[2] + 4.0 * p2[2] - p3[2]) * t2 + (-p0[2] + 3.0 * p1[2] - 3.0 * p2[2] + p3[2]) * t3),
    )


def _seam_catmull3_tan(p0, p1, p2, p3, t: float):
    t2 = t * t
    return (
        0.5 * ((-p0[0] + p2[0]) + (4.0 * p0[0] - 10.0 * p1[0] + 8.0 * p2[0] - 2.0 * p3[0]) * t + (-3.0 * p0[0] + 9.0 * p1[0] - 9.0 * p2[0] + 3.0 * p3[0]) * t2),
        0.5 * ((-p0[1] + p2[1]) + (4.0 * p0[1] - 10.0 * p1[1] + 8.0 * p2[1] - 2.0 * p3[1]) * t + (-3.0 * p0[1] + 9.0 * p1[1] - 9.0 * p2[1] + 3.0 * p3[1]) * t2),
        0.5 * ((-p0[2] + p2[2]) + (4.0 * p0[2] - 10.0 * p1[2] + 8.0 * p2[2] - 2.0 * p3[2]) * t + (-3.0 * p0[2] + 9.0 * p1[2] - 9.0 * p2[2] + 3.0 * p3[2]) * t2),
    )


def _seam_sample_edge_3d(edge: dict, step_m: float = 3.0) -> list:
    """Sample a road edge along RoadGraph.gd Catmull-Rom (LUT_SUBSTEPS=6) into (x,y,z,tx,tz,rx,rz,hw) tuples."""
    raw_cps = edge.get("control_points") or []
    def_w = max(float(edge.get("width_m", 16.0)), 4.0)
    cp_pos = []
    cp_w = []
    for cp in raw_cps:
        if isinstance(cp, (list, tuple)) and len(cp) >= 3:
            cp_pos.append((float(cp[0]), float(cp[1]), float(cp[2])))
            cp_w.append(float(cp[4]) if len(cp) >= 5 else def_w)
    if len(cp_pos) < 2:
        return []

    substeps = 6
    ls = []
    lpos = []
    lfwd = []
    lw = []
    acc_s = 0.0
    prev_p = cp_pos[0]
    seg_cnt = len(cp_pos) - 1
    for seg in range(seg_cnt):
        p0 = cp_pos[max(seg - 1, 0)]
        p1 = cp_pos[seg]
        p2 = cp_pos[min(seg + 1, len(cp_pos) - 1)]
        p3 = cp_pos[min(seg + 2, len(cp_pos) - 1)]
        n_sub = substeps if seg < seg_cnt - 1 else (substeps + 1)
        for sub in range(n_sub):
            t = sub / float(substeps)
            pt = _seam_catmull3(p0, p1, p2, p3, t)
            tv = _seam_catmull3_tan(p0, p1, p2, p3, t)
            tlen = math.sqrt(tv[0] * tv[0] + tv[1] * tv[1] + tv[2] * tv[2])
            if tlen < 1e-6:
                tv = (p2[0] - p1[0], p2[1] - p1[1], p2[2] - p1[2])
                tlen = math.sqrt(tv[0] * tv[0] + tv[1] * tv[1] + tv[2] * tv[2])
            fwd = (tv[0] / tlen, tv[1] / tlen, tv[2] / tlen) if tlen > 1e-8 else (0.0, 0.0, -1.0)
            if lpos:
                acc_s += math.sqrt((pt[0] - prev_p[0]) ** 2 + (pt[1] - prev_p[1]) ** 2 + (pt[2] - prev_p[2]) ** 2)
            prev_p = pt
            ls.append(acc_s)
            lpos.append(pt)
            lfwd.append(fwd)
            lw.append(cp_w[seg] + (cp_w[seg + 1] - cp_w[seg]) * t)

    if acc_s < 1e-4 or len(ls) < 2:
        return []
    n_seg = max(1, int(math.ceil(acc_s / max(step_m, 0.5))))
    out = []
    lo_hint = 0
    last_idx = len(ls) - 2
    for k in range(n_seg + 1):
        sq = acc_s * (k / float(n_seg))
        while lo_hint < last_idx and ls[lo_hint + 1] < sq:
            lo_hint += 1
        ds = max(ls[lo_hint + 1] - ls[lo_hint], 1e-6)
        t = max(0.0, min(1.0, (sq - ls[lo_hint]) / ds))
        a, b = lpos[lo_hint], lpos[lo_hint + 1]
        fa, fb = lfwd[lo_hint], lfwd[lo_hint + 1]
        fx = fa[0] + (fb[0] - fa[0]) * t
        fz = fa[2] + (fb[2] - fa[2]) * t
        fl = math.hypot(fx, fz)
        tx, tz = (fx / fl, fz / fl) if fl > 1e-8 else (0.0, -1.0)
        rx, rz = (-tz, tx)
        w = lw[lo_hint] + (lw[lo_hint + 1] - lw[lo_hint]) * t
        out.append((
            a[0] + (b[0] - a[0]) * t,
            a[1] + (b[1] - a[1]) * t,
            a[2] + (b[2] - a[2]) * t,
            tx, tz, rx, rz, w * 0.5,
        ))
    return out


def _seam_poly_area_and_simple(poly: list) -> tuple:
    n = len(poly)
    area = 0.0
    for i in range(n):
        ax, az = poly[i][0], poly[i][2]
        bx, bz = poly[(i + 1) % n][0], poly[(i + 1) % n][2]
        area += ax * bz - bx * az
    area *= 0.5

    def _orient(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

    pts2 = [(p[0], p[2]) for p in poly]
    for i in range(n):
        a, b = pts2[i], pts2[(i + 1) % n]
        for j in range(i + 2, n):
            if i == 0 and j == n - 1:
                continue
            c, d = pts2[j], pts2[(j + 1) % n]
            if (_orient(a, b, c) * _orient(a, b, d) < -1e-6) and (_orient(c, d, a) * _orient(c, d, b) < -1e-6):
                return area, False
    return area, True


def _check_seamless_v2_geometry(sd: dict, rel: str, errors: list) -> None:
    """Enforce v0.2.4 permanent seamless map geometry invariants (pure Python stdlib)."""
    # (a) Junction Aprons Schema
    raw_aprons = sd.get("junction_aprons")
    valid_aprons = []
    if raw_aprons is not None and not isinstance(raw_aprons, list):
        errors.append(f"[MAP_SEAM] Sector {rel} junction_aprons must be a JSON array.")
    else:
        for idx, ap in enumerate(raw_aprons or []):
            if not isinstance(ap, dict):
                errors.append(f"[MAP_SEAM] Sector {rel} junction_aprons[{idx}] must be an object.")
                continue
            aid = str(ap.get("id") or "").strip()
            if not aid:
                errors.append(f"[MAP_SEAM] Sector {rel} junction_aprons[{idx}] missing non-empty 'id'.")
                aid = f"apron_{idx}"
            mat = str(ap.get("material") or "").strip().lower()
            if mat not in VALID_APRON_MATERIALS:
                errors.append(
                    f"[MAP_SEAM] Junction apron '{aid}' in {rel} has invalid material '{mat}' "
                    f"(expected one of {sorted(VALID_APRON_MATERIALS)})."
                )
            poly_raw = ap.get("polygon_xyz")
            poly = []
            poly_ok = isinstance(poly_raw, list) and len(poly_raw) >= 3
            if poly_ok:
                for pt in poly_raw:
                    if (
                        isinstance(pt, (list, tuple))
                        and len(pt) == 3
                        and all(isinstance(c, (int, float)) and not isinstance(c, bool) and math.isfinite(float(c)) for c in pt)
                    ):
                        poly.append((float(pt[0]), float(pt[1]), float(pt[2])))
                    else:
                        poly_ok = False
                        break
            if not poly_ok:
                errors.append(f"[MAP_SEAM] Junction apron '{aid}' in {rel} requires polygon_xyz with >= 3 [x,y,z] points.")
                continue
            area, is_simple = _seam_poly_area_and_simple(poly)
            if area <= 0.5:
                errors.append(f"[MAP_SEAM] Junction apron '{aid}' in {rel} has non-CCW or tiny area ({area:.2f} m^2).")
            if not is_simple:
                errors.append(f"[MAP_SEAM] Junction apron '{aid}' in {rel} has self-intersecting polygon_xyz.")
            valid_aprons.append((aid, poly))

    # (b) Paved Lots Conformance Tagging
    raw_lots = sd.get("paved_lots")
    if raw_lots is not None and not isinstance(raw_lots, list):
        errors.append(f"[MAP_SEAM] Sector {rel} paved_lots must be a JSON array.")
    else:
        for idx, lot in enumerate(raw_lots or []):
            if not isinstance(lot, dict):
                errors.append(f"[MAP_SEAM] Sector {rel} paved_lots[{idx}] must be an object.")
                continue
            lid = str(lot.get("id") or f"lot_{idx}")
            ft = lot.get("flat_terrace")
            if not isinstance(ft, bool):
                errors.append(f"[MAP_SEAM] Paved lot '{lid}' in {rel} missing explicit boolean 'flat_terrace'.")
            elif ft is True and lot.get("skirt_m") is not None:
                sk = lot.get("skirt_m")
                if not isinstance(sk, (int, float)) or isinstance(sk, bool) or float(sk) < 0.8:
                    errors.append(
                        f"[MAP_SEAM] Flat-terrace paved lot '{lid}' in {rel} has skirt_m={sk!r} (< 0.8 m)."
                    )

    # (c) Zero Same-Grade Road Ribbon Overlaps & (d) Junction Apron Boundary Vertical-Step (<= 0.025 m)
    rg = sd.get("road_graph")
    edges = (rg.get("edges") if isinstance(rg, dict) else None) or []
    if not isinstance(edges, list) or not edges:
        return

    CELL = 28.0
    grid = {}
    segs = []
    sampled = {}
    for idx, e in enumerate(edges):
        if not isinstance(e, dict):
            continue
        eid = str(e.get("id") or f"edge_{idx}")
        pts = _seam_sample_edge_3d(e, step_m=3.0)
        if len(pts) < 2:
            continue
        is_br = bool(e.get("bridge", False))
        hw = max(float(e.get("width_m", 16.0)), 4.0) * 0.5
        sampled[eid] = (is_br, hw, pts)
        n_s = len(pts) - 1
        for i in range(n_s):
            a = (pts[i][0], pts[i][1], pts[i][2])
            b = (pts[i + 1][0], pts[i + 1][1], pts[i + 1][2])
            sidx = len(segs)
            segs.append((eid, hw, is_br, a, b, i == 0, i == n_s - 1))
            x0 = int(math.floor((min(a[0], b[0]) - hw - 1.0) / CELL))
            x1 = int(math.floor((max(a[0], b[0]) + hw + 1.0) / CELL))
            z0 = int(math.floor((min(a[2], b[2]) - hw - 1.0) / CELL))
            z1 = int(math.floor((max(a[2], b[2]) + hw + 1.0) / CELL))
            for cx in range(x0, x1 + 1):
                for cz in range(z0, z1 + 1):
                    grid.setdefault((cx, cz), []).append(sidx)

    # Identify intentional sequential end-to-end butt-joint pairs (aligned tangents at shared endpoint)
    seq_joins = {}
    eids = list(sampled.keys())
    for i in range(len(eids)):
        ea = eids[i]
        _, _, pa = sampled[ea]
        ends_a = [(pa[0], (-pa[0][3], -pa[0][4])), (pa[-1], (pa[-1][3], pa[-1][4]))]
        for j in range(i + 1, len(eids)):
            eb = eids[j]
            _, _, pb = sampled[eb]
            ends_b = [(pb[0], (-pb[0][3], -pb[0][4])), (pb[-1], (pb[-1][3], pb[-1][4]))]
            for fa, ta in ends_a:
                for fb, tb in ends_b:
                    if math.hypot(fa[0] - fb[0], fa[2] - fb[2]) <= 0.30:
                        if ta[0] * tb[0] + ta[1] * tb[1] < -0.75:
                            dy_j = abs(fa[1] - fb[1])
                            if dy_j > 0.025:
                                errors.append(
                                    f"[MAP_SEAM] Sequential road join '{ea}' <-> '{eb}' in {rel} "
                                    f"has vertical step {dy_j:.4f} m (> 0.025 m)."
                                )
                            seq_joins.setdefault((ea, eb), []).append((fa[0], fa[2]))
                            seq_joins.setdefault((eb, ea), []).append((fb[0], fb[2]))

    overlap_pairs = {}
    for eid, (ebr, hw, pts) in sampled.items():
        for px, py, pz, _, _, rx, rz, phw in pts:
            for side_c in (-1.0, 0.0, 1.0):
                qx = px + rx * (side_c * phw)
                qz = pz + rz * (side_c * phw)
                cand = grid.get((int(math.floor(qx / CELL)), int(math.floor(qz / CELL))), ())
                for sidx in cand:
                    oid, ohw, obr, a, b, _, _ = segs[sidx]
                    if oid == eid:
                        continue
                    jpts = seq_joins.get((eid, oid))
                    if jpts and any(math.hypot(px - jp[0], pz - jp[1]) <= 0.55 for jp in jpts):
                        continue
                    abx, abz = b[0] - a[0], b[2] - a[2]
                    l2 = abx * abx + abz * abz
                    if l2 < 1e-9:
                        continue
                    t = ((qx - a[0]) * abx + (qz - a[2]) * abz) / l2
                    if t < 0.0 or t > 1.0:
                        continue
                    cx, cy, cz = a[0] + abx * t, a[1] + (b[1] - a[1]) * t, a[2] + abz * t
                    d = math.hypot(qx - cx, qz - cz)
                    grade_band = 1.5 if (ebr or obr) else 1.8
                    if d < ohw - 0.35 and abs(py - cy) < grade_band:
                        pair_key = (eid, oid) if eid < oid else (oid, eid)
                        pen = ohw - d
                        if pair_key not in overlap_pairs or pen > overlap_pairs[pair_key][0]:
                            overlap_pairs[pair_key] = (pen, abs(py - cy), qx, qz)

    for (ea, eb), (pen, dy_o, ox, oz) in sorted(overlap_pairs.items())[:10]:
        errors.append(
            f"[MAP_SEAM] Same-grade road ribbon overlap '{ea}' <-> '{eb}' in {rel} "
            f"(intrusion={pen:.2f} m, dy={dy_o:.3f} m at xz=[{ox:.1f}, {oz:.1f}])."
        )
    if len(overlap_pairs) > 10:
        errors.append(
            f"[MAP_SEAM] Additional {len(overlap_pairs) - 10} overlapping road edge pair(s) in {rel}."
        )

    # (d) Junction Apron Boundary Vertical-Step (<= 0.025 m) & Interior Clearance
    reported_apron_errs = 0
    for aid, poly in valid_aprons:
        apron_step_hit = {}
        apron_intrude_hit = set()
        for qx, qy, qz in poly:
            cand = grid.get((int(math.floor(qx / CELL)), int(math.floor(qz / CELL))), ())
            for sidx in cand:
                oid, ohw, obr, a, b, fseg, lseg = segs[sidx]
                abx, abz = b[0] - a[0], b[2] - a[2]
                l2 = abx * abx + abz * abz
                if l2 < 1e-9:
                    continue
                t = ((qx - a[0]) * abx + (qz - a[2]) * abz) / l2
                if t < 0.0 or t > 1.0:
                    continue
                cx, cy, cz = a[0] + abx * t, a[1] + (b[1] - a[1]) * t, a[2] + abz * t
                d = math.hypot(qx - cx, qz - cz)
                dy = abs(qy - cy)
                if dy >= 1.0:
                    continue
                seg_l = math.sqrt(l2)
                on_cap = (fseg and t * seg_l <= 0.12) or (lseg and (1.0 - t) * seg_l <= 0.12)
                if d <= ohw + 0.35:
                    if dy > 0.025 and dy > apron_step_hit.get(oid, 0.0):
                        apron_step_hit[oid] = dy
                    if not on_cap and not obr and d < ohw - 0.40:
                        apron_intrude_hit.add((oid, round(ohw - d, 2)))
        for oid, max_dy in sorted(apron_step_hit.items()):
            reported_apron_errs += 1
            if reported_apron_errs <= 15:
                errors.append(
                    f"[MAP_SEAM] Junction apron '{aid}' has vertical boundary step {max_dy:.4f} m "
                    f"(> 0.025 m) against road edge '{oid}' in {rel}."
                )
        for oid, pen in sorted(apron_intrude_hit):
            reported_apron_errs += 1
            if reported_apron_errs <= 15:
                errors.append(
                    f"[MAP_SEAM] Junction apron '{aid}' intrudes {pen:.2f} m into road edge '{oid}' interior in {rel}."
                )


# ADR-0008 Rev 6.2..6.5 Belt 2-3 Depth, Verticality & Riverbank Constants
REV62_BELT23_BLDG_PREFIXES = (
    "kit_vn_belt2_",
    "kit_vn_belt3_",
    "kit_toe3_belt2_",
    "kit_toe3_belt3_",
)
REV62_BELT23_BLDG_EXACT = frozenset({
    "kit_vn_corrugated_lot_fence",
    "kit_vn_aggregate_yard_fence",
    "kit_vn_midrise_cluster_6f",
    "kit_vn_skyline_cluster_15f",
    "kit_vn_kcn_vertical_silhouette",
})
REV62_BELT23_GROVE_EXACT = frozenset({
    "forest_vn_hill_grove",
    "forest_vn_bamboo_grove",
    "kit_vn_riverbank_treeline_grove",
})
REV62_BELT23_MIN_PER_KM = 35.0

REV63_VERTICALITY_ASSETS = frozenset({
    "kit_vn_midrise_cluster_6f",
    "kit_vn_skyline_cluster_15f",
    "kit_vn_kcn_vertical_silhouette",
    "kit_vn_highrise_tower",
    "kit_vn_highrise_bienhoa_grey",
    "kit_vn_belt3_urban_horizon_strip",
    "kit_vn_belt3_kcn_horizon_strip",
    "forest_vn_belt3_canopy_strip",
})
REV63_VERTICALITY_MIN_CLUSTERS = 4

REV63_RIVERBANK_VALID_STYLES = frozenset({
    "mossy_rip_rap",
    "concrete_seawall",
    "none",
})
REV63_RIVERBANK_FOLIAGE_ASSETS = frozenset({
    "foliage_vn_river_reeds_clump",
    "foliage_vn_water_hyacinth_patch",
})
REV63_RIVERBANK_MIN_FOLIAGE = 4


def _check_rev62_belt23_depth(sd: dict, rel: str, errors: list) -> dict:
    """Enforce ADR-0008 Rev 6.2 Belt 2-3 sightline depth density (>=35/km) and micro-landuse breakup."""
    raw_len = sd.get("total_length_m")
    length_m = None
    if (
        isinstance(raw_len, (int, float))
        and not isinstance(raw_len, bool)
        and math.isfinite(float(raw_len))
        and float(raw_len) > 0.0
    ):
        length_m = float(raw_len)
    else:
        s0 = sd.get("s_start_m")
        s1 = sd.get("s_end_m")
        if (
            isinstance(s0, (int, float))
            and not isinstance(s0, bool)
            and isinstance(s1, (int, float))
            and not isinstance(s1, bool)
            and math.isfinite(float(s0))
            and math.isfinite(float(s1))
            and float(s1) > float(s0)
        ):
            length_m = float(s1) - float(s0)
    if length_m is None or length_m <= 0.0:
        errors.append(
            f"[REV62_BELT23] Sector {rel} missing positive total_length_m for Belt 2-3 depth audit."
        )
        return {}

    km = length_m / 1000.0
    bldg_depth = 0
    for list_key in ("buildings", "props"):
        items = sd.get(list_key)
        if not isinstance(items, list):
            continue
        for item in items:
            if not isinstance(item, dict):
                continue
            atype = str(item.get("asset_type") or item.get("asset") or "").strip().lower()
            if atype.startswith(REV62_BELT23_BLDG_PREFIXES) or atype in REV62_BELT23_BLDG_EXACT:
                bldg_depth += 1

    grove_depth = 0
    fol_items = sd.get("foliage")
    if isinstance(fol_items, list):
        for item in fol_items:
            if not isinstance(item, dict):
                continue
            atype = str(item.get("asset_type") or item.get("asset") or "").strip().lower()
            if (
                atype in REV62_BELT23_GROVE_EXACT
                or atype.startswith("forest_vn_")
                or atype.endswith("_grove")
            ):
                grove_depth += 1

    total_depth = bldg_depth + grove_depth
    min_depth = int(math.ceil(km * REV62_BELT23_MIN_PER_KM - 1e-9))
    per_km = total_depth / km
    if total_depth < min_depth:
        errors.append(
            f"[REV62_BELT23] Sector {rel} ({km:.2f} km) Belt 2-3 depth density too sparse: "
            f"{total_depth} clusters/groves ({bldg_depth} belt2/3 kits + {grove_depth} groves = "
            f"{per_km:.1f}/km < {REV62_BELT23_MIN_PER_KM:.1f}/km; need >= {min_depth})."
        )

    raw_lu = sd.get("landuse_zones")
    if raw_lu is not None and not isinstance(raw_lu, list):
        errors.append(f"[REV62_BELT23] Sector {rel} landuse_zones must be a JSON array.")
        lu_count = 0
    else:
        lu_count = len(raw_lu or [])
    min_lu = max(6, int(km * 5.0))
    if lu_count < min_lu:
        errors.append(
            f"[REV62_BELT23] Sector {rel} ({km:.2f} km) has insufficient landuse_zones for ground breakup: "
            f"{lu_count} < {min_lu} (ADR-0008 Rev 6.2 requires >= max(6, int(km * 5)))."
        )

    return {
        "km": km,
        "bldg_depth": bldg_depth,
        "grove_depth": grove_depth,
        "total_depth": total_depth,
        "min_depth": min_depth,
        "landuse_zones": lu_count,
        "min_landuse_zones": min_lu,
    }


def _check_rev63_verticality(sd: dict, rel: str, errors: list) -> int:
    """Enforce ADR-0008 Rev 6.3 3D midrise/skyline verticality (>=4 clusters/sector)."""
    count = 0
    for list_key in ("buildings", "props", "hero_placements"):
        items = sd.get(list_key)
        if not isinstance(items, list):
            continue
        for item in items:
            if not isinstance(item, dict):
                continue
            atype = str(item.get("asset_type") or item.get("asset") or item.get("kind") or "").strip().lower()
            if atype in REV63_VERTICALITY_ASSETS:
                count += 1
    if count < REV63_VERTICALITY_MIN_CLUSTERS:
        errors.append(
            f"[REV63_VERTICALITY] Sector {rel} has only {count} 3D verticality cluster(s) "
            f"(< {REV63_VERTICALITY_MIN_CLUSTERS}; ADR-0008 Rev 6.3 requires >= {REV63_VERTICALITY_MIN_CLUSTERS} "
            f"from {sorted(REV63_VERTICALITY_ASSETS)})."
        )
    return count


def _check_rev63_riverbank(sd: dict, rel: str, errors: list) -> dict:
    """Enforce ADR-0008 Rev 6.3 explicit bank_style & >=4 riverbank reeds/hyacinth on sectors with river_polygons."""
    raw_rivers = sd.get("river_polygons")
    if raw_rivers is None:
        return {"river_polygons": 0, "reeds_count": 0}
    if not isinstance(raw_rivers, list):
        errors.append(f"[REV63_RIVERBANK] Sector {rel} river_polygons must be a JSON array.")
        return {"river_polygons": 0, "reeds_count": 0}
    if not raw_rivers:
        return {"river_polygons": 0, "reeds_count": 0}

    for idx, rp in enumerate(raw_rivers):
        if not isinstance(rp, dict):
            errors.append(f"[REV63_RIVERBANK] Sector {rel} river_polygons[{idx}] must be an object.")
            continue
        rid = str(rp.get("id") or f"river_{idx}").strip()
        bstyle_raw = rp.get("bank_style")
        bstyle = bstyle_raw.strip().lower() if isinstance(bstyle_raw, str) else ""
        if not bstyle or bstyle not in REV63_RIVERBANK_VALID_STYLES:
            errors.append(
                f"[REV63_RIVERBANK] River polygon '{rid}' in {rel} missing/invalid bank_style={bstyle_raw!r} "
                f"(ADR-0008 Rev 6.3 requires one of {sorted(REV63_RIVERBANK_VALID_STYLES)})."
            )

    reeds_count = 0
    for list_key in ("foliage", "props"):
        items = sd.get(list_key)
        if not isinstance(items, list):
            continue
        for item in items:
            if not isinstance(item, dict):
                continue
            atype = str(item.get("asset_type") or item.get("asset") or "").strip().lower()
            if atype in REV63_RIVERBANK_FOLIAGE_ASSETS:
                reeds_count += 1

    if reeds_count < REV63_RIVERBANK_MIN_FOLIAGE:
        errors.append(
            f"[REV63_RIVERBANK] Sector {rel} has {len(raw_rivers)} river_polygon(s) but only {reeds_count} "
            f"riverbank reeds/hyacinth instance(s) (< {REV63_RIVERBANK_MIN_FOLIAGE}; ADR-0008 Rev 6.3 requires "
            f">= {REV63_RIVERBANK_MIN_FOLIAGE} from {sorted(REV63_RIVERBANK_FOLIAGE_ASSETS)})."
        )
    return {"river_polygons": len(raw_rivers), "reeds_count": reeds_count}


def _check_rev67_zero_float_clip(sd: dict, rel: str, repo_root: str, errors: list) -> dict:
    """Enforce v0.2.27 [REV67_ZERO_FLOAT_CLIP] 3D OBB spatial zero-clip & zero-float gate on verified sectors."""
    if sd.get("v0227_spatial_verified") is not True:
        return {}
    mp_dir = os.path.join(repo_root, "tools", "map_pipeline")
    if mp_dir not in sys.path:
        sys.path.insert(0, mp_dir)
    try:
        from corridor_kit.spatial_solver import audit_sector_spatial
    except Exception as exc:
        errors.append(f"[REV67_ZERO_FLOAT_CLIP] Could not import corridor_kit.spatial_solver: {exc}")
        return {}
    rep = audit_sector_spatial(sd, repo_root)
    cnts = rep.get("counts", {})
    strict_keys = (
        ("billboard_vs_building", "billboard/sign-vs-building clip(s)"),
        ("wire_vs_billboard", "overhead-wire-vs-billboard clip(s)"),
        ("prop_vs_building", "street-prop-vs-building clip(s)"),
        ("building_vs_building", "non-exempt building-vs-building overlap(s)"),
        ("foliage_vs_building", "foliage-vs-building penetration(s)"),
        ("rooftop_misaligned", "misaligned/floating rooftop prop(s)"),
        ("reeds_off_waterline", "off-waterline river reed clump(s)"),
        ("belt23_floating", "floating Belt 2-3 cluster(s)"),
        ("vehicles_floating", "floating parked vehicle(s)"),
    )
    for k, desc in strict_keys:
        v = int(cnts.get(k, 0))
        if v > 0:
            sample = (rep.get("issues", {}).get(k) or [{}])[0]
            errors.append(
                f"[REV67_ZERO_FLOAT_CLIP] Sector {rel} has {v} {desc} (sample={sample})."
            )
    return cnts


def _strip_gd_comment(line: str) -> str:
    in_quote = ""
    escaped = False
    for idx, ch in enumerate(line):
        if escaped:
            escaped = False
            continue
        if in_quote:
            if ch == "\\":
                escaped = True
            elif ch == in_quote:
                in_quote = ""
        else:
            if ch in ("'", '"'):
                in_quote = ch
            elif ch == "#":
                return line[:idx]
    return line


def _strip_gd_comments(text: str) -> str:
    return "\n".join(_strip_gd_comment(ln) for ln in text.splitlines())


# ADR-0008 Rev 6.5 Hard CI Gate [LAMP_ARM_ORIENTATION]
# Verified GLB fact: both prop_vn_lamp_single_curved and prop_vn_bridge_lamp_single
# extend their overhanging lamp arm along local -X. Under Godot Y-up right-handed
# rotation_y(yaw_rad), local (-1, 0, 0) maps to world (-cos(yaw_rad), sin(yaw_rad)).
LAMP_ARM_ORIENTATION_ASSETS = frozenset({
    "prop_vn_lamp_single_curved",
    "prop_vn_bridge_lamp_single",
})
LAMP_ARM_MIN_DOT = 0.70
LAMP_ARM_MEDIAN_SKIP_M = 1.0
LAMP_ARM_GRADE_TOL_M = 3.5
LAMP_ARM_CURB_PROXIMITY_M = 4.5


def _collect_lamp_road_polylines(sd: dict) -> list:
    """Collect road polylines from road_graph.edges and scenic_roads as lists of (x, y, z, width_m)."""
    polys = []
    rg = sd.get("road_graph")
    edges = (rg.get("edges") if isinstance(rg, dict) else None) or []
    for e in edges:
        if not isinstance(e, dict):
            continue
        cps = e.get("control_points") or []
        def_w = max(float(e.get("width_m", 12.0)), 4.0)
        pts = []
        for c in cps:
            if isinstance(c, (list, tuple)) and len(c) >= 3:
                w = float(c[4]) if len(c) >= 5 else def_w
                pts.append((float(c[0]), float(c[1]), float(c[2]), max(w, 4.0)))
        if len(pts) >= 2:
            polys.append(pts)

    for sr in sd.get("scenic_roads") or []:
        if not isinstance(sr, dict):
            continue
        cps = sr.get("points_xyz") or sr.get("control_points") or []
        w = max(float(sr.get("width_m", 8.0)), 4.0)
        pts = []
        for c in cps:
            if isinstance(c, (list, tuple)) and len(c) >= 3:
                pts.append((float(c[0]), float(c[1]), float(c[2]), w))
        if len(pts) >= 2:
            polys.append(pts)
    return polys


def _closest_point_on_polyline(px: float, pz: float, pts: list):
    """Project (px, pz) onto nearest segment of polyline pts -> (dist, qx, qy, qz, half_w)."""
    best_d2 = 1e30
    best = None
    for i in range(len(pts) - 1):
        a = pts[i]
        b = pts[i + 1]
        abx = b[0] - a[0]
        abz = b[2] - a[2]
        l2 = abx * abx + abz * abz
        if l2 < 1e-12:
            t = 0.0
        else:
            t = ((px - a[0]) * abx + (pz - a[2]) * abz) / l2
            if t < 0.0:
                t = 0.0
            elif t > 1.0:
                t = 1.0
        qx = a[0] + abx * t
        qz = a[2] + abz * t
        dx = qx - px
        dz = qz - pz
        d2 = dx * dx + dz * dz
        if d2 < best_d2:
            best_d2 = d2
            qy = a[1] + (b[1] - a[1]) * t
            hw = 0.5 * (a[3] + (b[3] - a[3]) * t)
            best = (math.sqrt(d2), qx, qy, qz, hw)
    return best


def _audit_lamp_arm_orientations(sd: dict) -> list:
    """Return list of misoriented curved/bridge streetlamps (dot <= 0.70 against roadway)."""
    props = sd.get("props") or []
    if not isinstance(props, list) or not props:
        return []
    polys = _collect_lamp_road_polylines(sd)
    if not polys:
        return []

    bad = []
    for p in props:
        if not isinstance(p, dict):
            continue
        atype = str(p.get("asset_type") or p.get("asset") or p.get("prop_type") or "").strip().lower()
        if atype not in LAMP_ARM_ORIENTATION_ASSETS:
            continue
        pos = p.get("pos")
        if not (isinstance(pos, (list, tuple)) and len(pos) >= 3):
            continue
        px, py, pz = float(pos[0]), float(pos[1]), float(pos[2])
        if p.get("yaw_rad") is not None:
            yaw_rad = float(p["yaw_rad"])
        elif p.get("yaw_deg") is not None:
            yaw_rad = math.radians(float(p["yaw_deg"]))
        else:
            yaw_rad = 0.0
        ax = -math.cos(yaw_rad)
        az = math.sin(yaw_rad)

        same_grade = []
        any_grade = []
        for pts in polys:
            res = _closest_point_on_polyline(px, pz, pts)
            if res is None:
                continue
            d, qx, qy, qz, hw = res
            clr = max(0.0, d - hw)
            entry = (clr, d, qx, qz)
            any_grade.append(entry)
            if abs(py - qy) <= LAMP_ARM_GRADE_TOL_M:
                same_grade.append(entry)

        pool = same_grade if same_grade else any_grade
        if not pool:
            continue
        pool.sort(key=lambda item: (item[0], item[1]))
        if pool[0][1] < LAMP_ARM_MEDIAN_SKIP_M:
            continue

        curb_cands = [
            item for item in pool
            if item[0] <= LAMP_ARM_CURB_PROXIMITY_M and item[1] >= LAMP_ARM_MEDIAN_SKIP_M
        ]
        if not curb_cands:
            curb_cands = [pool[0]]

        best_dot = -2.0
        for _, d, qx, qz in curb_cands:
            dot = (ax * (qx - px) + az * (qz - pz)) / d
            if dot > best_dot:
                best_dot = dot

        if best_dot <= LAMP_ARM_MIN_DOT:
            bad.append({
                "asset": atype,
                "s_m": p.get("s_m"),
                "yaw_rad": yaw_rad,
                "dot": best_dot,
            })
    return bad


def _check_lamp_arm_orientation(sd: dict, rel: str, errors: list) -> int:
    """Enforce ADR-0008 Rev 6.5 [LAMP_ARM_ORIENTATION] Hard CI Gate on all curved & bridge streetlamps."""
    bad = _audit_lamp_arm_orientations(sd)
    if bad:
        sample = bad[0]
        s_val = sample.get("s_m")
        s_str = (
            f"{float(s_val):.1f}"
            if isinstance(s_val, (int, float)) and not isinstance(s_val, bool)
            else "n/a"
        )
        errors.append(
            f"[LAMP_ARM_ORIENTATION] Sector {rel}: {len(bad)} streetlamp(s) point away from roadway "
            f"(dot <= {LAMP_ARM_MIN_DOT:.2f}, sample: {sample['asset']} at s={s_str} "
            f"yaw={sample['yaw_rad']:.4f} dot={sample['dot']:.3f})!"
        )
    return len(bad)


def _check_real_map_standard(errors: list, repo_root: str = REPO_ROOT) -> int:
    """Enforce ADR-0008 Rev 5.2..6.5 Real-World Vietnam Map Standard mechanically across all v2 sectors & world_vn assets."""
    checked_sectors = 0
    routes_dir = os.path.join(repo_root, "data", "routes")
    if os.path.isdir(routes_dir):
        for rname in sorted(os.listdir(routes_dir)):
            sdir = os.path.join(routes_dir, rname, "sectors")
            if not os.path.isdir(sdir):
                continue
            for fn in sorted(os.listdir(sdir)):
                if not fn.endswith(".json"):
                    continue
                sp = os.path.join(sdir, fn)
                rel = os.path.relpath(sp, repo_root).replace("\\", "/")
                checked_sectors += 1
                try:
                    with open(sp, "r", encoding="utf-8") as f:
                        sd = json.load(f)
                except Exception as exc:
                    errors.append(f"[MAP_STD] Failed parsing sector JSON {rel}: {exc}")
                    continue
                if len(sd.get("city_blocks") or []) > 0:
                    errors.append(
                        f"[MAP_STD] Retro flat city_blocks forbidden by ADR-0008 Rev 5 in {rel} "
                        f"(found {len(sd.get('city_blocks') or [])}; must be [])."
                    )
                if len(sd.get("treeline_curtains") or []) > 0:
                    errors.append(
                        f"[MAP_STD] Flat cardboard treeline_curtains forbidden by ADR-0008 Rev 5 in {rel} "
                        f"(found {len(sd.get('treeline_curtains') or [])}; must be [])."
                    )
                _check_survey_evidence(sd, rel, repo_root, errors)
                _check_lamp_arm_orientation(sd, rel, errors)
                seam_ver = int(sd.get("seam_audit_version", 0) or 0)
                if seam_ver >= 2 or bool(sd.get("junction_aprons")):
                    _check_seamless_v2_geometry(sd, rel, errors)
                if seam_ver >= 2:
                    _check_rev62_belt23_depth(sd, rel, errors)
                    _check_rev63_verticality(sd, rel, errors)
                    _check_rev63_riverbank(sd, rel, errors)
                    _check_rev67_zero_float_clip(sd, rel, repo_root, errors)
                # ADR-0008 Rev 6.1: Mandatory roadside edge-softening proof on seg_02+ (seg_01 exempt)
                sector_id = str(sd.get("sector_id") or "").strip().lower()
                seg_num = _extract_seg_num(sector_id, rel)
                if seg_num >= 2:
                    vc = sd.get("verge_clutter")
                    verge_ok = False
                    if isinstance(vc, dict) and vc.get("enabled") is True:
                        if "types" in vc:
                            verge_ok = isinstance(vc.get("types"), list) and len(vc.get("types")) >= 2
                        else:
                            verge_ok = True
                    if not verge_ok:
                        tuft_cnt = sum(
                            1
                            for f_item in (sd.get("foliage") or [])
                            if isinstance(f_item, dict)
                            and (
                                "grass_vn_" in str(f_item.get("asset_type") or f_item.get("asset") or "").lower()
                                or "verge_weed" in str(f_item.get("asset_type") or f_item.get("asset") or "").lower()
                            )
                        )
                        if tuft_cnt >= 10:
                            verge_ok = True
                    if not verge_ok:
                        errors.append(
                            f"[ADR-0008 Rev 6.1] Sector {sector_id or rel} missing mandatory roadside verge_clutter / grass tufts!"
                        )
                for p in sd.get("props") or []:
                    if not isinstance(p, dict):
                        continue
                    atype = str(p.get("asset_type") or p.get("asset") or "")
                    if "traffic_light" not in atype:
                        continue
                    adir = str(p.get("approach_dir") or "").strip().lower()
                    s_val = p.get("s_m")
                    j_val = p.get("junction_s_m")
                    if adir not in ("nb", "sb") or s_val is None or j_val is None:
                        errors.append(
                            f"[MAP_STD] Traffic light in {rel} missing BEFORE-intersection audit metadata "
                            f"(approach_dir/s_m/junction_s_m): {p}"
                        )
                    elif adir == "nb" and float(s_val) >= float(j_val):
                        errors.append(
                            f"[MAP_STD] Northbound traffic light placed AFTER intersection in {rel}: "
                            f"s_m={s_val} >= junction_s_m={j_val} (ADR-0008 Rev 5 requires BEFORE stop line)."
                        )
                    elif adir == "sb" and float(s_val) <= float(j_val):
                        errors.append(
                            f"[MAP_STD] Southbound traffic light placed AFTER intersection in {rel}: "
                            f"s_m={s_val} <= junction_s_m={j_val} (ADR-0008 Rev 5 requires BEFORE stop line)."
                        )

    # Verify all assets/world_vn/textures/*.import use compress/mode=2 (VRAM compressed)
    wtex_dir = os.path.join(repo_root, "assets", "world_vn", "textures")
    if os.path.isdir(wtex_dir):
        for fn in sorted(os.listdir(wtex_dir)):
            if not fn.endswith(".import"):
                continue
            imp_p = os.path.join(wtex_dir, fn)
            rel = os.path.relpath(imp_p, repo_root).replace("\\", "/")
            try:
                txt = open(imp_p, "r", encoding="utf-8").read()
                if not COMPRESS_MODE2_RE.search(txt):
                    errors.append(f"[MAP_STD] World VN texture missing compress/mode=2 (VRAM compressed): {rel}")
            except OSError as exc:
                errors.append(f"[MAP_STD] Failed reading {rel}: {exc}")

    # Verify all assets/world_vn/foliage/*.glb.import disable auto-LOD mesh decimation
    wfol_dir = os.path.join(repo_root, "assets", "world_vn", "foliage")
    if os.path.isdir(wfol_dir):
        for fn in sorted(os.listdir(wfol_dir)):
            if not fn.endswith(".glb.import"):
                continue
            imp_p = os.path.join(wfol_dir, fn)
            rel = os.path.relpath(imp_p, repo_root).replace("\\", "/")
            try:
                txt = open(imp_p, "r", encoding="utf-8").read()
                if "meshes/generate_lods=false" not in txt:
                    errors.append(f"[MAP_STD] World VN foliage GLB must set meshes/generate_lods=false: {rel}")
            except OSError as exc:
                errors.append(f"[MAP_STD] Failed reading {rel}: {exc}")

    # ADR-0008 Rev 5.1: Automated Stage 3+ Political & Real-Brand Neutrality Check
    neutrality_re = re.compile(
        r"\b("
        r"petrolimex|pvoil|saigon\s+petro|comeco|castrol|red\s*bull|gemadept|maersk|"
        r"thaco|hyundai|maxxis|viet[\-\s]tiep|j&t\s+express|hs\s+global|bcons|"
        r"ud\s+trucks|faw|shell\s+station|mobil\s+1|totalenergies|vinamilk|fpt\s+shop|"
        r"the\s+gioi\s+di\s+dong|bach\s+hoa\s+xanh|coca[\-\s]cola|pepsi|heineken|sabeco|"
        r"ubnd|uy\s+ban\s+nhan\s+dan|dang\s+cong\s+san|cong\s+an\s+phuong|don\s+cong\s+an|"
        r"ban\s+chi\s+huy\s+quan\s+su|doanh\s+trai\s+quan\s+doi|co\s+to\s+quoc|co\s+dang|"
        r"khau\s+hieu\s+chinh\s+tri|national\s+flag|communist\s+party|government\s+headquarters"
        r")\b",
        re.IGNORECASE,
    )
    # (a) Scan non-comment lines of Stage 3+ PBR signage compilers (compile_km03+, compile_seg02+, compile_km10+)
    wvn_tools = os.path.join(repo_root, "tools", "blender", "world_vn")
    stage3_comp_re = re.compile(r"^compile_(?:km0[3-9]|km[1-9]\d|seg0[2-9]|seg[1-9]\d).*\.py$", re.IGNORECASE)
    if os.path.isdir(wvn_tools):
        for fn in sorted(os.listdir(wvn_tools)):
            if not stage3_comp_re.match(fn):
                continue
            fp = os.path.join(wvn_tools, fn)
            rel = os.path.relpath(fp, repo_root).replace("\\", "/")
            try:
                for lno, line in enumerate(open(fp, "r", encoding="utf-8"), 1):
                    code_part = line.split("#", 1)[0]
                    m = neutrality_re.search(code_part)
                    if m:
                        errors.append(
                            f"[MAP_NEUTRALITY] Forbidden political/real-brand term '{m.group(0)}' "
                            f"in Stage 3+ PBR compiler {rel}:{lno} (ADR-0008 Rev 5.1)."
                        )
            except OSError as exc:
                errors.append(f"[MAP_NEUTRALITY] Failed reading {rel}: {exc}")

    # (b) Scan Stage 3+ route_manifest.json zones/POIs (s_m >= 2100 on seg_01, or any future route/sector)
    if os.path.isdir(routes_dir):
        for rname in sorted(os.listdir(routes_dir)):
            mfp = os.path.join(routes_dir, rname, "route_manifest.json")
            if not os.path.isfile(mfp):
                continue
            rel = os.path.relpath(mfp, repo_root).replace("\\", "/")
            try:
                mdata = json.load(open(mfp, "r", encoding="utf-8"))
            except Exception:
                continue
            for zid, zobj in (mdata.get("zones") or {}).items():
                if not isinstance(zobj, dict):
                    continue
                if rname == "rt01_saigon_dalat" and float(zobj.get("s_m", 0.0)) < 2100.0:
                    continue
                blob = f"{zid} {zobj.get('label_vi', '')} {zobj.get('label_en', '')}"
                m = neutrality_re.search(blob)
                if m:
                    errors.append(
                        f"[MAP_NEUTRALITY] Forbidden political/real-brand term '{m.group(0)}' "
                        f"in Stage 3+ zone '{zid}' of {rel} (ADR-0008 Rev 5.1)."
                    )
            for poi in mdata.get("pois") or []:
                if not isinstance(poi, dict):
                    continue
                if rname == "rt01_saigon_dalat" and float(poi.get("s_m", 0.0)) < 2100.0:
                    continue
                blob = f"{poi.get('id', '')} {poi.get('label_vi', '')} {poi.get('label_en', '')}"
                m = neutrality_re.search(blob)
                if m:
                    errors.append(
                        f"[MAP_NEUTRALITY] Forbidden political/real-brand term '{m.group(0)}' "
                        f"in Stage 3+ POI '{poi.get('id', '')}' of {rel} (ADR-0008 Rev 5.1)."
                    )

    return checked_sectors


DLC_PACK_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
DLC_ROUTE_PREFIX_RE = re.compile(r"(?:^|_)(rt\d+)(?:_|$)", re.IGNORECASE)
WORLD_CATALOG_PATH_MAPS = ("asset_catalog", "hero_glb_map", "batch_glb_map")


def _validate_catalog_res_path(val: str, rel: str, ctx: str, errors: list) -> None:
    s = val.strip()
    if not s.startswith("res://") or len(s) <= 6:
        errors.append(f"[WORLD_CATALOG] {rel} ({ctx}) must be a valid res:// asset path, got {val!r}.")
        return
    if ".." in s or "\\" in s:
        errors.append(f"[WORLD_CATALOG] {rel} ({ctx}) contains unsafe path traversal/backslash: {val!r}.")
        return
    low = s.lower()
    if any(low.endswith(ext) for ext in FORBIDDEN_DLC_EXTS):
        errors.append(f"[WORLD_CATALOG] {rel} ({ctx}) references forbidden code/shader/binary asset: {val!r}.")


def _scan_catalog_extra_paths(obj, rel: str, path_ctx: str, errors: list) -> None:
    if isinstance(obj, str):
        low = obj.strip().lower()
        if low.startswith("res://"):
            _validate_catalog_res_path(obj, rel, path_ctx, errors)
        elif low.startswith("user://"):
            errors.append(f"[WORLD_CATALOG] {rel} ({path_ctx}) cannot reference user:// path: {obj!r}.")
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            _scan_catalog_extra_paths(item, rel, f"{path_ctx}[{idx}]", errors)
    elif isinstance(obj, dict):
        for k, v in obj.items():
            _scan_catalog_extra_paths(v, rel, f"{path_ctx}.{k}", errors)


def _check_world_catalogs_and_dlc_policy(errors: list, repo_root: str = REPO_ROOT) -> int:
    """Enforce v0.2.9 Data-Driven World Catalogs, 1-Route-1-Pack DLC policy, and export exclusion."""
    catalogs_checked = 0
    wc_dir = os.path.join(repo_root, "data", "world_catalogs")
    if os.path.isdir(wc_dir):
        seen_catalog_ids = {}
        for fn in sorted(os.listdir(wc_dir)):
            if not fn.lower().endswith(".json"):
                continue
            fp = os.path.join(wc_dir, fn)
            if not os.path.isfile(fp):
                continue
            rel = os.path.relpath(fp, repo_root).replace("\\", "/")
            catalogs_checked += 1
            try:
                with open(fp, "r", encoding="utf-8") as cf:
                    data = json.load(cf)
            except Exception as exc:
                errors.append(f"[WORLD_CATALOG] Failed parsing {rel}: {exc}")
                continue
            if not isinstance(data, dict):
                errors.append(f"[WORLD_CATALOG] {rel} root JSON value must be an object.")
                continue
            sv = data.get("schema_version")
            if not isinstance(sv, int) or isinstance(sv, bool) or sv < 1:
                errors.append(f"[WORLD_CATALOG] {rel} requires integer schema_version >= 1 (got {sv!r}).")
            cid = data.get("catalog_id")
            if not isinstance(cid, str) or not cid.strip():
                errors.append(f"[WORLD_CATALOG] {rel} missing non-empty string 'catalog_id'.")
            else:
                clean_cid = cid.strip()
                if clean_cid in seen_catalog_ids:
                    errors.append(
                        f"[WORLD_CATALOG] Duplicate catalog_id '{clean_cid}' across {seen_catalog_ids[clean_cid]} and {rel}."
                    )
                else:
                    seen_catalog_ids[clean_cid] = rel

            for map_key in WORLD_CATALOG_PATH_MAPS:
                if map_key not in data:
                    continue
                mp = data.get(map_key)
                if not isinstance(mp, dict):
                    errors.append(f"[WORLD_CATALOG] {rel} '{map_key}' must be a JSON object.")
                    continue
                for ak, av in mp.items():
                    if not isinstance(ak, str) or not ak.strip():
                        errors.append(f"[WORLD_CATALOG] {rel} '{map_key}' has empty/non-string key {ak!r}.")
                    if not isinstance(av, str):
                        errors.append(f"[WORLD_CATALOG] {rel} '{map_key}.{ak}' must be a res:// string path.")
                    else:
                        _validate_catalog_res_path(av, rel, f"{map_key}.{ak}", errors)

            for k, v in data.items():
                if k in WORLD_CATALOG_PATH_MAPS:
                    continue
                _scan_catalog_extra_paths(v, rel, str(k), errors)

    # 1-route-1-pack & depends_on policy on dlc_manifest.json
    dlc_path = os.path.join(repo_root, "dlc_manifest.json")
    if os.path.isfile(dlc_path):
        try:
            with open(dlc_path, "r", encoding="utf-8") as df:
                dlc_data = json.load(df)
        except Exception as exc:
            errors.append(f"[DLC_POLICY] Failed parsing dlc_manifest.json: {exc}")
            dlc_data = None
        if isinstance(dlc_data, dict):
            packs = dlc_data.get("packs")
            if not isinstance(packs, list):
                errors.append("[DLC_POLICY] dlc_manifest.json 'packs' must be a JSON array.")
            else:
                seen_pack_ids = set()
                seen_route_ids = set()
                seen_route_keys = {}
                for idx, p in enumerate(packs):
                    if not isinstance(p, dict):
                        errors.append(f"[DLC_POLICY] dlc_manifest.json packs[{idx}] must be an object.")
                        continue
                    pid = str(p.get("id") or "").strip()
                    if not pid or not DLC_PACK_ID_RE.match(pid):
                        errors.append(f"[DLC_POLICY] dlc_manifest.json packs[{idx}] has invalid pack id {pid!r}.")
                        continue
                    if pid in seen_pack_ids:
                        errors.append(f"[DLC_POLICY] Duplicate pack id '{pid}' in dlc_manifest.json.")
                    seen_pack_ids.add(pid)
                    kind = str(p.get("kind") or "").strip().lower()
                    if kind == "route":
                        if pid in seen_route_ids:
                            errors.append(f"[DLC_POLICY] Duplicate route pack id '{pid}' in dlc_manifest.json.")
                        seen_route_ids.add(pid)
                        rm = DLC_ROUTE_PREFIX_RE.search(pid)
                        rkey = rm.group(1).lower() if rm else pid.lower()
                        if rkey in seen_route_keys and seen_route_keys[rkey] != pid:
                            errors.append(
                                f"[DLC_POLICY] 1-route-1-pack violation in dlc_manifest.json: "
                                f"route '{rkey}' has multiple packs ('{seen_route_keys[rkey]}', '{pid}')."
                            )
                        else:
                            seen_route_keys[rkey] = pid
                    if "depends_on" in p:
                        raw_deps = p.get("depends_on")
                        if not isinstance(raw_deps, list):
                            errors.append(
                                f"[DLC_POLICY] Pack '{pid}' in dlc_manifest.json has non-list depends_on: {raw_deps!r}."
                            )
                        else:
                            for dep in raw_deps:
                                if not isinstance(dep, str) or not DLC_PACK_ID_RE.match(dep):
                                    errors.append(
                                        f"[DLC_POLICY] Pack '{pid}' in dlc_manifest.json has invalid depends_on id: {dep!r}."
                                    )
                                elif dep == pid:
                                    errors.append(
                                        f"[DLC_POLICY] Pack '{pid}' in dlc_manifest.json cannot depend on itself."
                                    )

    # export_presets.cfg must exclude route world catalogs (data/world_catalogs/rt*.json) in iOS & Android
    ep_path = os.path.join(repo_root, "export_presets.cfg")
    if os.path.isfile(ep_path):
        try:
            with open(ep_path, "r", encoding="utf-8") as epf:
                ep_lines = [ln.strip() for ln in epf.read().splitlines() if ln.strip()]
            wc_excl_count = sum(
                1
                for ln in ep_lines
                if ln.startswith("exclude_filter=") and "data/world_catalogs/rt*.json" in ln
            )
            if wc_excl_count < 2:
                errors.append(
                    f"[EXPORT_PRESETS] Expected 'data/world_catalogs/rt*.json' in both iOS & Android "
                    f"exclude_filter lines (>=2), found {wc_excl_count}"
                )
        except OSError as exc:
            errors.append(f"[EXPORT_PRESETS] Failed checking world_catalogs exclude_filter: {exc}")

    return catalogs_checked


# ADR-0008 Rev 6.6 Rule Consistency & Rule Bloat Caps
RULE_PLUGIN_AGENTS_MAX_BYTES = 2048
RULE_WORKSPACE_AGENTS_MAX_BYTES = 8192
RULE_GC_CONST_RE = re.compile(
    r'^\s*const\s+([A-Z0-9_]+)\s*:\s*(String|int|float)\s*=\s*(.+?)\s*$'
)
RULE_REQUIRED_GC_KEYS = (
    "MAP_STANDARD_REV",
    "TARGET_VRAM_720P_MEDIUM_MB",
    "MAX_VRAM_720P_WORLD_V2_MB",
    "TARGET_PRIMITIVES_1P_SEG01_MEDIUM",
    "MAX_PRIMITIVES_1P_WORLD_V2",
    "TARGET_DRAW_CALLS_SEG01_MEDIUM",
    "MAX_DRAW_CALLS_MOBILE",
)
RULE_RETIRED_VRAM_RE = re.compile(
    r"(?:<=|<)\s*(?:210|230)(?:\.0)?\s*MB\b|\b(?:210|230)(?:\.0)?\s*MB\s*(?:Map\s+v2\s+)?VRAM\b",
    re.IGNORECASE,
)
RULE_RETIRED_PRIMS_RE = re.compile(
    r"(?:<=|<)\s*330k\b|\b330k\s*(?:1P\s*)?Prims\b",
    re.IGNORECASE,
)
RULE_HISTORICAL_LINE_RE = re.compile(
    r"\b(?:introduced\s+in|archived|superseded|retired|formerly|historical|"
    r"legacy\s+pre-|raised\s+from|upgraded\s+from|replaced\s+by|prior\s+to)\b",
    re.IGNORECASE,
)
RULE_ACTIVE_STD_LINE_RE = re.compile(
    r"(?:^#\s|^\s*>\s*\*\*(?:ADRs?|Standard|Active)|Fast-Boot|Founder-Locked|"
    r"Production\s+Standard|Production\s+SOP|Real-World\s+Map\s+Standard|"
    r"Map\s+Standard|Active\s+Standard|Current\s+Standard|vietnam-map-production|"
    r"Execution\s+Workflow)",
    re.IGNORECASE,
)
RULE_ADR0008_REV_RE = re.compile(
    r"ADR-0008\s+Rev\s+(\d+)\.(\d+)(?!\s*(?:[-\u2013]|\.\.))",
    re.IGNORECASE,
)
RULE_DLC_HARDCODED_VER_RE = re.compile(r'args\.version\s+or\s+["\']0\.1\.0["\']')


def _parse_rev_tuple(rev_str: str) -> tuple:
    m = re.match(r"^\s*(\d+)\.(\d+)\s*$", str(rev_str or ""))
    if not m:
        return (0, 0)
    return (int(m.group(1)), int(m.group(2)))


def _parse_game_constants_budget(repo_root: str, errors: list) -> dict:
    """Dynamically parse canonical map revision & performance budgets from core/GameConstants.gd."""
    gc_path = os.path.join(repo_root, "core", "GameConstants.gd")
    used_fallback = False
    if not os.path.isfile(gc_path):
        if os.path.abspath(repo_root) == os.path.abspath(REPO_ROOT):
            errors.append("[RULE_CONSISTENCY] Missing core/GameConstants.gd")
            return {}
        fallback_gc = os.path.join(REPO_ROOT, "core", "GameConstants.gd")
        if os.path.isfile(fallback_gc):
            gc_path = fallback_gc
            used_fallback = True
        else:
            return {}

    parsed = {}
    try:
        with open(gc_path, "r", encoding="utf-8") as f:
            for raw_line in f:
                code_line = _strip_gd_comment(raw_line).strip()
                m = RULE_GC_CONST_RE.match(code_line)
                if not m:
                    continue
                name, ctype, raw_val = m.group(1), m.group(2), m.group(3).strip()
                if name not in RULE_REQUIRED_GC_KEYS:
                    continue
                if ctype == "String":
                    ms = re.match(r'^"([^"]*)"$', raw_val)
                    if ms:
                        parsed[name] = ms.group(1).strip()
                elif ctype == "int":
                    try:
                        parsed[name] = int(raw_val)
                    except ValueError:
                        pass
                elif ctype == "float":
                    try:
                        parsed[name] = float(raw_val)
                    except ValueError:
                        pass
    except OSError as exc:
        errors.append(f"[RULE_CONSISTENCY] Failed reading core/GameConstants.gd: {exc}")
        return {}

    if not used_fallback:
        for req_k in RULE_REQUIRED_GC_KEYS:
            if req_k not in parsed or parsed[req_k] == "":
                errors.append(
                    f"[RULE_CONSISTENCY] core/GameConstants.gd missing required constant '{req_k}'"
                )
    return parsed


def _check_rule_consistency_gate(errors: list, repo_root: str = REPO_ROOT) -> dict:
    """Enforce ADR-0008 Rev 6.6 Rule Consistency Gate across studio rules, hooks, skills, contracts & DLC tooling."""
    gc = _parse_game_constants_budget(repo_root, errors)
    map_rev = str(gc.get("MAP_STANDARD_REV") or "6.6")
    map_rev_tuple = _parse_rev_tuple(map_rev)
    if map_rev_tuple == (0, 0):
        errors.append(f"[RULE_CONSISTENCY] Invalid MAP_STANDARD_REV in core/GameConstants.gd: {map_rev!r}")
        map_rev_tuple = (6, 6)

    target_vram_mb = float(gc.get("TARGET_VRAM_720P_MEDIUM_MB", 260.0))
    max_vram_mb = float(gc.get("MAX_VRAM_720P_WORLD_V2_MB", 300.0))
    target_prims_med = int(gc.get("TARGET_PRIMITIVES_1P_SEG01_MEDIUM", 335000))
    max_prims_v2 = int(gc.get("MAX_PRIMITIVES_1P_WORLD_V2", 360000))
    target_dc_med = int(gc.get("TARGET_DRAW_CALLS_SEG01_MEDIUM", 305))
    max_dc_mobile = int(gc.get("MAX_DRAW_CALLS_MOBILE", 350))

    # 1. Enforce strict rule size caps to stop rule bloat
    for rel_rule, max_bytes in (
        (".agents/plugins/bsvn-studio/rules/AGENTS.md", RULE_PLUGIN_AGENTS_MAX_BYTES),
        ("AGENTS.md", RULE_WORKSPACE_AGENTS_MAX_BYTES),
    ):
        ap = os.path.join(repo_root, *rel_rule.split("/"))
        if os.path.isfile(ap):
            sz = os.path.getsize(ap)
            if sz > max_bytes:
                errors.append(
                    f"[RULE_CONSISTENCY] '{rel_rule}' is {sz} B (> {max_bytes} B / {max_bytes // 1024} KB cap; "
                    "keep studio rule files concise and pointer-based)."
                )

    # 2. Verify docs/studio/MAP_PRODUCTION_STANDARD.md header references ADR-0008 Rev <MAP_STANDARD_REV>
    mps_rel = "docs/studio/MAP_PRODUCTION_STANDARD.md"
    mps_abs = os.path.join(repo_root, *mps_rel.split("/"))
    if os.path.isfile(mps_abs):
        try:
            with open(mps_abs, "r", encoding="utf-8") as mf:
                header_lines = mf.read().splitlines()[:10]
            header_blob = "\n".join(header_lines)
            if not re.search(rf"ADR-0008\s+Rev\s+{re.escape(map_rev)}\b", header_blob, re.IGNORECASE):
                errors.append(
                    f"[RULE_CONSISTENCY] {mps_rel} header must reference 'ADR-0008 Rev {map_rev}' "
                    "(matching GameConstants.MAP_STANDARD_REV)."
                )
        except OSError as exc:
            errors.append(f"[RULE_CONSISTENCY] Failed reading {mps_rel}: {exc}")

    # 3. Collect active governance files
    gov_files = []
    for fixed_rel in (
        "AGENTS.md",
        ".agents/plugins/bsvn-studio/rules/AGENTS.md",
        ".agents/plugins/bsvn-studio/hooks/session_start.py",
        "docs/studio/PROJECT_STATE.md",
        "docs/studio/ARCHITECTURE_MAP.md",
        "docs/studio/MAP_PRODUCTION_STANDARD.md",
        "docs/studio/contracts/ui_av.md",
        "docs/studio/contracts/world_routes.md",
        "docs/studio/contracts/dlc_store.md",
    ):
        ap = os.path.join(repo_root, *fixed_rel.split("/"))
        if os.path.isfile(ap):
            gov_files.append((fixed_rel, ap))

    agents_dir = os.path.join(repo_root, ".agents", "plugins", "bsvn-studio", "agents")
    if os.path.isdir(agents_dir):
        for fn in sorted(os.listdir(agents_dir)):
            if fn.endswith(".md"):
                ap = os.path.join(agents_dir, fn)
                if os.path.isfile(ap):
                    gov_files.append((f".agents/plugins/bsvn-studio/agents/{fn}", ap))

    skills_dir = os.path.join(repo_root, ".agents", "plugins", "bsvn-studio", "skills")
    if os.path.isdir(skills_dir):
        for sub in sorted(os.listdir(skills_dir)):
            ap = os.path.join(skills_dir, sub, "SKILL.md")
            if os.path.isfile(ap):
                gov_files.append((f".agents/plugins/bsvn-studio/skills/{sub}/SKILL.md", ap))

    check_retired_vram = max_vram_mb > 230.0
    check_retired_prims = (target_prims_med > 330000) or (max_prims_v2 > 330000)

    for rel, ap in gov_files:
        try:
            lines = open(ap, "r", encoding="utf-8").read().splitlines()
        except OSError as exc:
            errors.append(f"[RULE_CONSISTENCY] Failed reading {rel}: {exc}")
            continue
        is_session_hook = rel.endswith("/session_start.py")
        for lno, raw_line in enumerate(lines, 1):
            scan_line = _strip_gd_comment(raw_line) if is_session_hook else raw_line
            if not scan_line.strip():
                continue
            is_hist = bool(RULE_HISTORICAL_LINE_RE.search(scan_line))
            if not is_hist:
                if check_retired_vram:
                    m_vram = RULE_RETIRED_VRAM_RE.search(scan_line)
                    if m_vram:
                        errors.append(
                            f"[RULE_CONSISTENCY] {rel}:{lno} cites retired Map v2 VRAM cap '{m_vram.group(0)}' "
                            f"(GameConstants: Medium <= {target_vram_mb:.0f} MB / Hard <= {max_vram_mb:.0f} MB)."
                        )
                if check_retired_prims:
                    m_prims = RULE_RETIRED_PRIMS_RE.search(scan_line)
                    if m_prims:
                        errors.append(
                            f"[RULE_CONSISTENCY] {rel}:{lno} cites retired Map v2 Prims cap '{m_prims.group(0)}' "
                            f"(GameConstants: Medium <= {target_prims_med // 1000}k / Hard <= {max_prims_v2 // 1000}k)."
                        )

            # Check header / active standard lines for outdated ADR-0008 Rev < MAP_STANDARD_REV
            is_header_or_active = (
                is_session_hook
                or lno <= 15
                or bool(RULE_ACTIVE_STD_LINE_RE.search(scan_line))
            )
            if is_header_or_active and not is_hist:
                for m_rev in RULE_ADR0008_REV_RE.finditer(scan_line):
                    found_tuple = (int(m_rev.group(1)), int(m_rev.group(2)))
                    if found_tuple < map_rev_tuple:
                        errors.append(
                            f"[RULE_CONSISTENCY] {rel}:{lno} declares outdated 'ADR-0008 Rev {m_rev.group(1)}.{m_rev.group(2)}' "
                            f"(< GameConstants.MAP_STANDARD_REV '{map_rev}')."
                        )

    # 4. Guard tools/pipeline/build_dlc_packs.py against placeholder repo slug & hardcoded "0.1.0" fallback
    dlc_builder_rel = "tools/pipeline/build_dlc_packs.py"
    dlc_builder_abs = os.path.join(repo_root, *dlc_builder_rel.split("/"))
    if os.path.isfile(dlc_builder_abs):
        try:
            dlc_lines = open(dlc_builder_abs, "r", encoding="utf-8").read().splitlines()
            for lno, raw_line in enumerate(dlc_lines, 1):
                code_part = _strip_gd_comment(raw_line)
                if "bussimulatorvietnam/bussimulatorvietnam" in code_part.lower():
                    errors.append(
                        f"[RULE_CONSISTENCY] {dlc_builder_rel}:{lno} contains forbidden placeholder repo slug "
                        "(must resolve git origin / Nguyen-Thong-Dev/BusSimulatorVietNam)."
                    )
                if RULE_DLC_HARDCODED_VER_RE.search(code_part):
                    errors.append(
                        f"[RULE_CONSISTENCY] {dlc_builder_rel}:{lno} hardcodes 'args.version or \"0.1.0\"' "
                        "(must resolve from project.godot config/version)."
                    )
        except OSError as exc:
            errors.append(f"[RULE_CONSISTENCY] Failed reading {dlc_builder_rel}: {exc}")

    return {
        "map_standard_rev": map_rev,
        "target_vram_mb": target_vram_mb,
        "max_vram_mb": max_vram_mb,
        "target_prims_med": target_prims_med,
        "max_prims_v2": max_prims_v2,
        "target_dc_med": target_dc_med,
        "max_dc_mobile": max_dc_mobile,
        "governance_files": len(gov_files),
    }


def _check_android_export_permissions(ep_text: str, errors: list) -> None:
    """Enforce that Android [preset.1.options] explicitly enables INTERNET & ACCESS_NETWORK_STATE
    so Godot's exported AndroidManifest.xml allows HTTPS DLC downloads."""
    in_android_opts = False
    found_android_opts = False
    opts = {}
    for raw_ln in ep_text.splitlines():
        ln = raw_ln.strip()
        if not ln or ln.startswith("#") or ln.startswith(";"):
            continue
        if ln.startswith("[") and ln.endswith("]"):
            sec = ln[1:-1].strip()
            in_android_opts = (sec == "preset.1.options")
            if in_android_opts:
                found_android_opts = True
            continue
        if in_android_opts and "=" in ln:
            k, v = ln.split("=", 1)
            opts[k.strip()] = v.strip()

    if not found_android_opts:
        errors.append(
            "[EXPORT_PRESETS] Missing [preset.1.options] (Android) section in export_presets.cfg"
        )
        return

    for req_key in ("permissions/internet", "permissions/access_network_state"):
        val = opts.get(req_key)
        if val != "true":
            errors.append(
                f"[EXPORT_PRESETS] Android [preset.1.options] must set {req_key}=true "
                f"(found {val!r}); required for Android HTTPS DLC downloads"
            )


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
    ]
    for rp in required_paths:
        if not os.path.isfile(os.path.join(REPO_ROOT, *rp.split("/"))):
            errors.append(f"[MISSING] Required studio/project file absent: {rp}")

    export_presets_path = os.path.join(REPO_ROOT, "export_presets.cfg")
    if os.path.isfile(export_presets_path):
        try:
            with open(export_presets_path, "r", encoding="utf-8") as epf:
                ep_text = epf.read()
            ep_lines = [ln.strip() for ln in ep_text.splitlines() if ln.strip()]
            _check_android_export_permissions(ep_text, errors)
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
                "textures/default_filters/anisotropic_filtering_level=3",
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
            for req_sg in (
                "bsvn_hl_pos={",
                "bsvn_hl_fwd={",
                "bsvn_hl_right={",
                "bsvn_hl_params={",
                "bsvn_night_factor={",
                "bsvn_graphics_tier={",
                "bsvn_world_origin_offset={",
            ):
                if req_sg not in proj_lines:
                    errors.append(
                        f"[REV66_SHADER_GLOBALS] project.godot missing required global shader uniform: {req_sg[:-2]}"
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

    # Run ADR-0007 + ADR-0008 Rev 6.2..6.6 mechanical gates
    size_stats = _check_mobile_size_budget(errors, warnings)
    ssot_checked = _check_context_freshness(project_version, errors, warnings=warnings)
    thin_facades_checked = _check_thin_facades(errors)
    rev64_pbr_stats = _check_rev64_pbr_normal_gate(errors)
    rev64_veh_stats = _check_rev64_vehicle_quality_gate(errors)
    map_sectors_checked = _check_real_map_standard(errors)
    world_catalogs_checked = _check_world_catalogs_and_dlc_policy(errors)
    rule_stats = _check_rule_consistency_gate(errors)
    i18n_keys, i18n_tips = _check_localization_parity(
        os.path.join(REPO_ROOT, "core", "Localization.gd"), errors
    )

    ipa_str = f"{size_stats['last_ipa_mb']:.2f} MB" if size_stats["last_ipa_mb"] is not None else "n/a"
    print(
        f"[AUDIT] Scanned {scanned} text/code/config files "
        f"({json_count} JSON, {glb_count} GLB, {import_uid_count} .import UIDs, "
        f"{vram_tex_checked} VRAM textures, {gd_checked} GDScripts, {thin_facades_checked} Thin Facades <=400L, "
        f"{ssot_checked} SSOT docs <40KB, {rule_stats['governance_files']} governance files "
        f"(ADR-0008 Rev {rule_stats['map_standard_rev']} / <={rule_stats['target_vram_mb']:.0f}/{rule_stats['max_vram_mb']:.0f}MB VRAM / "
        f"<={rule_stats['target_prims_med'] // 1000}/{rule_stats['max_prims_v2'] // 1000}k Prims / "
        f"<={rule_stats['target_dc_med']}/{rule_stats['max_dc_mobile']} DC), "
        f"{map_sectors_checked} v2 map sector(s), "
        f"{rev64_pbr_stats['hq_imports']} HQ normal imports/{rev64_pbr_stats['compilers']} PBR compilers, "
        f"{rev64_veh_stats['valid_glbs']}/7 Base Traffic GLBs, "
        f"{world_catalogs_checked} world catalog(s), "
        f"{i18n_keys} VI/EN keys + {i18n_tips} tips)."
    )
    print(
        f"[SIZE] Exported Base mobile assets={size_stats['exported_mb']:.2f} MB | "
        f"DLC offloaded={size_stats['dlc_offloaded_mb']:.2f} MB (<1800 MB) | "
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
