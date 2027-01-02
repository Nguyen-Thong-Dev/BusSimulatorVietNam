#!/usr/bin/env python3
"""ADR-0008 Rev 6.6 Rule Consistency Gate ([RULE_CONSISTENCY]) synced to core/GameConstants.gd."""

import os
import re

from audit.common import REPO_ROOT, _strip_gd_comment

RULE_PLUGIN_AGENTS_MAX_BYTES = 2048
RULE_WORKSPACE_AGENTS_MAX_BYTES = 8192
RULE_GC_CONST_RE = re.compile(
    r"^\s*const\s+([A-Z0-9_]+)\s*:\s*(String|int|float)\s*=\s*(.+?)\s*$"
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
