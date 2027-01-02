#!/usr/bin/env python3
"""Localization JSON Parity, Living Context Freshness & Thin Facades Audits."""

import json
import os
import re

from audit.common import EMOJI_RE, REPO_ROOT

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

I18N_MIN_KEYS = 400


def _check_legacy_gd_localization(text: str, errors: list) -> tuple:
    """Backwards-compatibility parser for legacy sandbox tests using inline const STRINGS."""
    m_block = re.search(
        r"const\s+STRINGS\s*:\s*Dictionary\s*=\s*\{(.*?)\n\}\s*\n", text, re.DOTALL
    )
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


def _infer_repo_root_from_loc(loc_path: str) -> str:
    abs_loc = os.path.abspath(loc_path)
    parent = os.path.dirname(abs_loc)
    if os.path.basename(parent).lower() == "core":
        return os.path.dirname(parent)
    return parent


def _check_localization_parity(
    loc_path: str,
    errors: list,
    repo_root: str = None,
    min_keys: int = I18N_MIN_KEYS,
) -> tuple:
    """Verify Thin Loader core/Localization.gd (<400 L) and 100% VI/EN parity in data/locales/{vi,en}.json."""
    if not os.path.isfile(loc_path):
        errors.append("[I18N] Missing core/Localization.gd")
        return 0, 0
    try:
        with open(loc_path, "r", encoding="utf-8") as f:
            loc_text = f.read()
    except OSError as exc:
        errors.append(f"[I18N] Failed reading core/Localization.gd: {exc}")
        return 0, 0

    root_dir = repo_root if repo_root is not None else _infer_repo_root_from_loc(loc_path)
    locales_dir = os.path.join(root_dir, "data", "locales")
    vi_path = os.path.join(locales_dir, "vi.json")
    en_path = os.path.join(locales_dir, "en.json")

    if (
        not os.path.isdir(locales_dir)
        and re.search(r"const\s+STRINGS\s*:\s*Dictionary\s*=", loc_text)
    ):
        return _check_legacy_gd_localization(loc_text, errors)

    loc_lines = len(loc_text.splitlines())
    if loc_lines >= CORE_THIN_FACADE_MAX_LINES:
        errors.append(
            f"[I18N] core/Localization.gd has {loc_lines} lines (>= {CORE_THIN_FACADE_MAX_LINES} cap; "
            "must remain a Thin JSON Loader delegating to data/locales/{vi,en}.json)."
        )

    parsed = {}
    for lang, fp in (("vi", vi_path), ("en", en_path)):
        rel = f"data/locales/{lang}.json"
        if not os.path.isfile(fp):
            errors.append(f"[I18N] Missing required locale file: {rel}")
            continue
        try:
            with open(fp, "r", encoding="utf-8") as lf:
                raw_txt = lf.read()
        except OSError as exc:
            errors.append(f"[I18N] Failed reading {rel}: {exc}")
            continue

        emoji_hits = EMOJI_RE.findall(raw_txt)
        if emoji_hits:
            codes = ", ".join(sorted({f"U+{ord(c):04X}" for c in emoji_hits})[:6])
            errors.append(f"[I18N] Forbidden emoji glyph(s) [{codes}] in {rel}")

        try:
            data = json.loads(raw_txt)
        except Exception as exc:
            errors.append(f"[I18N] Invalid JSON in {rel}: {exc}")
            continue

        if not isinstance(data, dict):
            errors.append(f"[I18N] {rel} root must be a JSON object")
            continue
        declared_lang = data.get("lang")
        if declared_lang is not None and str(declared_lang).strip().lower() != lang:
            errors.append(f"[I18N] {rel} 'lang' field mismatch: expected '{lang}', got {declared_lang!r}")
        if not isinstance(data.get("strings"), dict):
            errors.append(f"[I18N] {rel} missing required 'strings' JSON object")
            continue
        if not isinstance(data.get("loading_tips"), list):
            errors.append(f"[I18N] {rel} missing required 'loading_tips' JSON array")
            continue
        parsed[lang] = data

    if "vi" not in parsed or "en" not in parsed:
        return 0, 0

    vi_strings = parsed["vi"]["strings"]
    en_strings = parsed["en"]["strings"]
    vi_keys = set(vi_strings.keys())
    en_keys = set(en_strings.keys())

    missing_in_en = sorted(vi_keys - en_keys)
    missing_in_vi = sorted(en_keys - vi_keys)
    if missing_in_en:
        preview = ", ".join(missing_in_en[:8])
        errors.append(
            f"[I18N] data/locales/en.json missing {len(missing_in_en)} key(s) present in vi.json: {preview}"
        )
    if missing_in_vi:
        preview = ", ".join(missing_in_vi[:8])
        errors.append(
            f"[I18N] data/locales/vi.json missing {len(missing_in_vi)} key(s) present in en.json: {preview}"
        )

    for lang, smap in (("vi", vi_strings), ("en", en_strings)):
        bad_vals = [
            k for k, v in sorted(smap.items())
            if not isinstance(v, str) or not v.strip()
        ]
        if bad_vals:
            preview = ", ".join(bad_vals[:8])
            errors.append(
                f"[I18N] data/locales/{lang}.json has {len(bad_vals)} empty/non-string value(s): {preview}"
            )

    matched_keys = len(vi_keys & en_keys)
    if matched_keys < min_keys:
        errors.append(
            f"[I18N] Locale key count {matched_keys} < {min_keys} minimum across data/locales/{{vi,en}}.json"
        )

    vi_tips = parsed["vi"]["loading_tips"]
    en_tips = parsed["en"]["loading_tips"]
    if len(vi_tips) < 1 or len(vi_tips) != len(en_tips):
        errors.append(
            f"[I18N] Loading tips VI/EN count mismatch in data/locales/{{vi,en}}.json "
            f"(vi={len(vi_tips)}, en={len(en_tips)})"
        )
    for lang, tips in (("vi", vi_tips), ("en", en_tips)):
        for idx, item in enumerate(tips):
            if not isinstance(item, str) or not item.strip():
                errors.append(f"[I18N] data/locales/{lang}.json loading_tips[{idx}] must be a non-empty string")

    return matched_keys, min(len(vi_tips), len(en_tips))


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
