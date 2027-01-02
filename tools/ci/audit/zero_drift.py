#!/usr/bin/env python3
"""2-Layer Zero-Drift CI Lock:
- Layer 1 ([ZERO_DRIFT_PLUGIN]): Bans drifting dynamic asset/telemetry counts in plugin agents/skills.
- Layer 2 ([ZERO_DRIFT_DOC]): Cross-checks live sections of Tier-1 docs & dlc_store.md against disk truth,
  cleanly exempting historical shipped release rows/notes.
"""

import json
import os
import re

from audit.common import REPO_ROOT, read_project_version

DEFAULT_WORLD_POOL_CAP_MB = 64.0
PCK_MB_TOLERANCE = 0.15
POOL_CAP_MB_TOLERANCE = 0.15

LIVE_DOC_REL_PATHS = (
    "docs/studio/PROJECT_STATE.md",
    "docs/studio/ARCHITECTURE_MAP.md",
    "docs/studio/MAP_PRODUCTION_STANDARD.md",
    "docs/studio/contracts/dlc_store.md",
)

# Layer 1 — Plugin Zero-Drift regexes
PLUGIN_GLB_COUNT_RE = re.compile(
    r"(?:`|\b)(?:1\d\d|2\d\d|3\d\d)`?\s*(?:-\s*)?(?:World\s+VN\s+)?GLBs?\b",
    re.IGNORECASE,
)
PLUGIN_PBR_COUNT_RE = re.compile(
    r"(?:`|\b)(?:[5-9]\d|1\d\d)(?:/(?:[5-9]\d|1\d\d))?`?\s*(?:World\s+VN\s+)?PBR(?:\s+maps?|s)?\b",
    re.IGNORECASE,
)
PLUGIN_RATIO_RE = re.compile(r"(?<![/\d])`?(\d{2,3})/(\d{2,3})`?(?![/\d])")
PLUGIN_FOLIAGE_CTX_RE = re.compile(r"\b(?:foliage|vertex\s+ao|ao)\b", re.IGNORECASE)
PLUGIN_PREWARM_CTX_RE = re.compile(r"\bShaderPrewarmer\b", re.IGNORECASE)
PLUGIN_PREWARM_PAREN_RE = re.compile(r"\bShaderPrewarmer\s*\(\s*\d{2,3}\s*\)", re.IGNORECASE)
PLUGIN_KNOWN_MB_LITERAL_RE = re.compile(
    r"\b(?:44\.08|47\.25|74\.50|76\.53|79\.33|84\.74)\b"
)
PLUGIN_PCK_OR_POOL_MB_RE = re.compile(
    r"(?:(?:pack_rt\d+|\.pck)\b[^.\n]{0,40}?\b\d{2,3}\.\d{1,2}\s*MB\b"
    r"|\b\d{2,3}\.\d{1,2}\s*MB\b[^.\n]{0,25}?(?:pack_rt\d+|\.pck|World\s+VN\s+(?:PBR|VRAM|disk)))",
    re.IGNORECASE,
)

# Layer 2 — Live Docs Cross-Check regexes
SEMVER_RE = re.compile(r"\bv?(\d+)\.(\d+)\.(\d+)(?:\s*[-\u2013]\s*(\d+))?\b", re.IGNORECASE)
DOC_ACTIVE_VER_RE = re.compile(r"\*\*Active\s+Version:\*\*\s*`([^`]+)`", re.IGNORECASE)
DOC_EXPLICIT_HIST_RE = re.compile(
    r"(?:\bprior\s+(?:published|shipped|to)\b|\bshipped\s+baseline\b|\bhistorical\b|"
    r"\bARCHIVE/|\bCHANGELOG_|\bsuperseded\b|\bretired\b|\braised\s+from\b|"
    r"\bupgraded\s+from\b|\bv0\.1\.)",
    re.IGNORECASE,
)
DOC_CURRENT_CLAIM_RE = re.compile(
    r"(?:\bcurrent\b|\*\*Active\s+Version:\*\*|\*\*Latest\s+Completed\b|^\s*-\s*Pool:)",
    re.IGNORECASE,
)

DOC_GLB_COUNT_RES = (
    re.compile(
        r"(?:`|\b)(\d{3})`?\s*World\s+VN(?:\s+GLBs?|\s*\+\s*`?\d+`?\s*(?:LOD0\s+)?Base\s+Traffic)",
        re.IGNORECASE,
    ),
    re.compile(r"\+\d+\s+(?:Stage-\S+\s+)?GLBs?\s*\(`?(\d{3})`?(?:[:,\)])", re.IGNORECASE),
)
DOC_PBR_COUNT_RE = re.compile(
    r"(?:`|\b)(\d{2,3})`?\s*(?:World\s+VN\s+)?PBRs?\b", re.IGNORECASE
)
DOC_PBR_RATIO_RE = re.compile(
    r"Stage-\S+\s+PBRs?\s*\(`?(\d{2,3})/(\d{2,3})`?", re.IGNORECASE
)
DOC_FOLIAGE_RATIO_RE = re.compile(r"(?<![/\d])`?(\d{2,3})/(\d{2,3})`?(?![/\d])")
DOC_PCK_MB_RES = (
    re.compile(
        r"pack_rt01(?:_saigon_dalat)?(?:\.pck)?[^.\n]{0,80}?(?:`|\b)(\d{2,3}\.\d{1,2})\s*MB\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"(?:`|\b)(\d{2,3}\.\d{1,2})\s*MB`?\s*(?:pack_rt01|\.pck\b)",
        re.IGNORECASE,
    ),
    re.compile(
        r"\.pck\s*`?(\d{2,3}\.\d{1,2})\s*MB\b",
        re.IGNORECASE,
    ),
)
DOC_POOL_CAP_RES = (
    re.compile(
        r"(?:<=|\u2264)\s*(\d{2,3}(?:\.\d{1,2})?)\s*MB`?\s*World\s+VN\s+(?:PBR\s+VRAM|VRAM|disk)",
        re.IGNORECASE,
    ),
    re.compile(
        r"\d{2}\.\d{1,2}\s*(?:<=|\u2264)\s*(\d{2,3}(?:\.\d{1,2})?)\s*MB`?\s*(?:VRAM|disk)\b",
        re.IGNORECASE,
    ),
)


def _parse_semver_tuple(ver_str: str):
    m = re.match(r"^\s*v?(\d+)\.(\d+)\.(\d+)\s*$", str(ver_str or ""))
    if not m:
        return None
    return (int(m.group(1)), int(m.group(2)), int(m.group(3)))


def _extract_cap_from_spec(obj):
    if not isinstance(obj, dict):
        return None
    cap_keys = (
        "REV66_WORLD_TEX_VRAM_CAP_MB",
        "world_tex_vram_cap_mb",
        "tex_vram_cap_mb",
        "vram_cap_mb",
    )
    for k in cap_keys:
        val = obj.get(k)
        if isinstance(val, (int, float)) and not isinstance(val, bool) and val > 0:
            return float(val)
    for sub_k in ("budgets", "caps", "limits", "textures", "constants"):
        sub = obj.get(sub_k)
        if isinstance(sub, dict):
            found = _extract_cap_from_spec(sub)
            if found is not None:
                return found
    return None


def _read_live_pool_cap_mb(repo_root: str) -> float:
    spec_path = os.path.join(repo_root, "tools", "blender", "world_vn", "asset_spec.json")
    if os.path.isfile(spec_path):
        try:
            cap = _extract_cap_from_spec(json.load(open(spec_path, "r", encoding="utf-8")))
            if cap is not None:
                return cap
        except Exception:
            pass

    verifier_path = os.path.join(
        repo_root, "tools", "blender", "world_vn", "verify_world_vn_assets.py"
    )
    if os.path.isfile(verifier_path):
        try:
            with open(verifier_path, "r", encoding="utf-8") as f:
                for line in f:
                    m = re.search(
                        r"\bREV66_WORLD_TEX_VRAM_CAP_MB\s*=\s*([0-9]+(?:\.[0-9]+)?)",
                        line,
                    )
                    if m:
                        return float(m.group(1))
        except OSError:
            pass
    return DEFAULT_WORLD_POOL_CAP_MB


def _count_glbs_under(base_dir: str) -> int:
    if not os.path.isdir(base_dir):
        return 0
    total = 0
    for _, _, files in os.walk(base_dir):
        for fn in files:
            if fn.lower().endswith(".glb"):
                total += 1
    return total


def measure_live_disk_truth(repo_root: str = REPO_ROOT) -> dict:
    """Measure ground-truth live asset counts, DLC .pck MB, and World VN pool cap from disk."""
    world_dir = os.path.join(repo_root, "assets", "world_vn")
    tex_dir = os.path.join(world_dir, "textures")
    fol_dir = os.path.join(world_dir, "foliage")

    live_glb_count = _count_glbs_under(world_dir)
    live_foliage_count = _count_glbs_under(fol_dir)
    live_pbr_count = 0
    if os.path.isdir(tex_dir):
        for fn in os.listdir(tex_dir):
            fp = os.path.join(tex_dir, fn)
            if os.path.isfile(fp) and fn.lower().endswith((".png", ".jpg", ".jpeg")):
                live_pbr_count += 1

    live_pck_mb = None
    dlc_path = os.path.join(repo_root, "dlc_manifest.json")
    if os.path.isfile(dlc_path):
        try:
            ddata = json.load(open(dlc_path, "r", encoding="utf-8"))
            packs = ddata.get("packs") or []
            if packs and isinstance(packs[0], dict):
                raw_b = packs[0].get("bytes")
                if isinstance(raw_b, (int, float)) and not isinstance(raw_b, bool) and raw_b > 0:
                    live_pck_mb = float(raw_b) / (1024.0 * 1024.0)
        except Exception:
            pass

    live_pool_cap_mb = _read_live_pool_cap_mb(repo_root)
    return {
        "live_glb_count": live_glb_count,
        "live_pbr_count": live_pbr_count,
        "live_foliage_count": live_foliage_count,
        "live_pck_mb": live_pck_mb,
        "live_pool_cap_mb": live_pool_cap_mb,
    }


def check_zero_drift_plugin(repo_root: str = REPO_ROOT, errors: list = None) -> int:
    """Layer 1: Hard-fail if any plugin agent or skill .md hardcodes drifting dynamic telemetry."""
    if errors is None:
        errors = []
    plugin_root = os.path.join(repo_root, ".agents", "plugins", "bsvn-studio")
    targets = []

    agents_dir = os.path.join(plugin_root, "agents")
    if os.path.isdir(agents_dir):
        for fn in sorted(os.listdir(agents_dir)):
            if fn.endswith(".md"):
                fp = os.path.join(agents_dir, fn)
                if os.path.isfile(fp):
                    targets.append((f".agents/plugins/bsvn-studio/agents/{fn}", fp))

    skills_dir = os.path.join(plugin_root, "skills")
    if os.path.isdir(skills_dir):
        for rdir, dnames, fnames in os.walk(skills_dir):
            dnames.sort()
            for fn in sorted(fnames):
                if fn.endswith(".md"):
                    fp = os.path.join(rdir, fn)
                    rel = os.path.relpath(fp, repo_root).replace("\\", "/")
                    targets.append((rel, fp))

    for rel, fp in targets:
        try:
            lines = open(fp, "r", encoding="utf-8").read().splitlines()
        except OSError as exc:
            errors.append(f"[ZERO_DRIFT_PLUGIN] Failed reading {rel}: {exc}")
            continue
        for lno, ln in enumerate(lines, 1):
            m_glb = PLUGIN_GLB_COUNT_RE.search(ln)
            if m_glb:
                errors.append(
                    f"[ZERO_DRIFT_PLUGIN] {rel}:{lno} hardcodes dynamic GLB count {m_glb.group(0)!r} "
                    "(defer live asset counts to session_start.py / verify_world_vn_assets.py)."
                )
            m_pbr = PLUGIN_PBR_COUNT_RE.search(ln)
            if m_pbr:
                errors.append(
                    f"[ZERO_DRIFT_PLUGIN] {rel}:{lno} hardcodes dynamic PBR count {m_pbr.group(0)!r} "
                    "(defer live PBR counts to session_start.py / verify_world_vn_assets.py)."
                )
            if PLUGIN_FOLIAGE_CTX_RE.search(ln):
                for mr in PLUGIN_RATIO_RE.finditer(ln):
                    a, b = int(mr.group(1)), int(mr.group(2))
                    win = ln[max(0, mr.start() - 40):min(len(ln), mr.end() + 40)]
                    if 10 <= a <= 250 and 10 <= b <= 250 and PLUGIN_FOLIAGE_CTX_RE.search(win):
                        errors.append(
                            f"[ZERO_DRIFT_PLUGIN] {rel}:{lno} hardcodes dynamic foliage/AO ratio '{a}/{b}' "
                            "(use '100% of foliage GLBs' and read live telemetry from session_start.py)."
                        )
            if PLUGIN_PREWARM_CTX_RE.search(ln):
                m_pp = PLUGIN_PREWARM_PAREN_RE.search(ln)
                if m_pp:
                    errors.append(
                        f"[ZERO_DRIFT_PLUGIN] {rel}:{lno} hardcodes dynamic ShaderPrewarmer count {m_pp.group(0)!r}."
                    )
                for mr in PLUGIN_RATIO_RE.finditer(ln):
                    a, b = int(mr.group(1)), int(mr.group(2))
                    win = ln[max(0, mr.start() - 40):min(len(ln), mr.end() + 40)]
                    if 10 <= a <= 250 and 10 <= b <= 250 and PLUGIN_PREWARM_CTX_RE.search(win):
                        errors.append(
                            f"[ZERO_DRIFT_PLUGIN] {rel}:{lno} hardcodes dynamic ShaderPrewarmer ratio '{a}/{b}'."
                        )
            m_lit = PLUGIN_KNOWN_MB_LITERAL_RE.search(ln)
            if m_lit:
                errors.append(
                    f"[ZERO_DRIFT_PLUGIN] {rel}:{lno} hardcodes dynamic measured MB literal '{m_lit.group(0)}' "
                    "(defer live .pck/VRAM telemetry to session_start.py)."
                )
            else:
                m_mb = PLUGIN_PCK_OR_POOL_MB_RE.search(ln)
                if m_mb:
                    errors.append(
                        f"[ZERO_DRIFT_PLUGIN] {rel}:{lno} hardcodes dynamic .pck/pool measurement {m_mb.group(0)!r}."
                    )

    return len(targets)


def _extract_versions_in_text(text: str) -> list:
    vers = []
    for m in SEMVER_RE.finditer(text):
        maj, mn, pt = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if m.group(4):
            pt = max(pt, int(m.group(4)))
        vers.append((maj, mn, pt))
    return vers


def _is_historical_doc_line(line: str, cur_ver_tuple) -> bool:
    stripped = line.lstrip()
    if stripped.startswith("|") and cur_ver_tuple is not None:
        cells = [c.strip() for c in stripped.split("|")]
        first_cell = cells[1] if len(cells) > 1 else ""
        cell_vers = _extract_versions_in_text(first_cell)
        if cell_vers and max(cell_vers) < cur_ver_tuple:
            return True

    if DOC_CURRENT_CLAIM_RE.search(line):
        return False

    if DOC_EXPLICIT_HIST_RE.search(line):
        return True

    if cur_ver_tuple is not None:
        line_vers = _extract_versions_in_text(line)
        if line_vers and all(v < cur_ver_tuple for v in line_vers):
            return True

    return False


def check_zero_drift_docs(
    repo_root: str = REPO_ROOT,
    errors: list = None,
    project_version: str = "",
) -> dict:
    """Layer 2: Cross-check live sections of core studio docs against live disk ground truth."""
    if errors is None:
        errors = []
    if not project_version:
        project_version = read_project_version(repo_root)
    cur_ver_tuple = _parse_semver_tuple(project_version)
    truth = measure_live_disk_truth(repo_root)

    live_glb = truth["live_glb_count"]
    live_pbr = truth["live_pbr_count"]
    live_fol = truth["live_foliage_count"]
    live_pck_mb = truth["live_pck_mb"]
    live_cap_mb = truth["live_pool_cap_mb"]

    docs_checked = 0
    for rel in LIVE_DOC_REL_PATHS:
        fp = os.path.join(repo_root, *rel.split("/"))
        if not os.path.isfile(fp):
            continue
        docs_checked += 1
        try:
            lines = open(fp, "r", encoding="utf-8").read().splitlines()
        except OSError as exc:
            errors.append(f"[ZERO_DRIFT_DOC] Failed reading {rel}: {exc}")
            continue

        in_fence = False
        for lno, ln in enumerate(lines, 1):
            if ln.lstrip().startswith("```"):
                in_fence = not in_fence
                continue
            if in_fence or not ln.strip():
                continue

            # Active Version check on non-PROJECT_STATE docs (PROJECT_STATE is checked by CONTEXT_SYNC)
            if project_version and rel != "docs/studio/PROJECT_STATE.md":
                m_av = DOC_ACTIVE_VER_RE.search(ln)
                if m_av and m_av.group(1).strip() != project_version:
                    errors.append(
                        f"[ZERO_DRIFT_DOC] {rel}:{lno} Active Version '{m_av.group(1).strip()}' "
                        f"!= project.godot '{project_version}'."
                    )

            if _is_historical_doc_line(ln, cur_ver_tuple):
                continue

            if live_glb > 0:
                seen_glb_vals = set()
                for rx in DOC_GLB_COUNT_RES:
                    for m in rx.finditer(ln):
                        val = int(m.group(1))
                        if val != live_glb and val not in seen_glb_vals:
                            seen_glb_vals.add(val)
                            errors.append(
                                f"[ZERO_DRIFT_DOC] {rel}:{lno} cites World VN GLB count {val} != live disk {live_glb}."
                            )

            if live_pbr > 0:
                seen_pbr_vals = set()
                for m in DOC_PBR_COUNT_RE.finditer(ln):
                    val = int(m.group(1))
                    if 20 <= val <= 500 and val != live_pbr and val not in seen_pbr_vals:
                        seen_pbr_vals.add(val)
                        errors.append(
                            f"[ZERO_DRIFT_DOC] {rel}:{lno} cites World VN PBR count {val} != live disk {live_pbr}."
                        )
                for m in DOC_PBR_RATIO_RE.finditer(ln):
                    a, b = int(m.group(1)), int(m.group(2))
                    if (a != live_pbr or b != live_pbr) and (a, b) not in seen_pbr_vals:
                        seen_pbr_vals.add((a, b))
                        errors.append(
                            f"[ZERO_DRIFT_DOC] {rel}:{lno} cites Stage PBR ratio {a}/{b} != live disk {live_pbr}/{live_pbr}."
                        )

            if live_fol > 0 and "foliage" in ln.lower():
                for m in DOC_FOLIAGE_RATIO_RE.finditer(ln):
                    a, b = int(m.group(1)), int(m.group(2))
                    after = ln[m.end():min(len(ln), m.end() + 12)].lstrip()
                    if re.match(r"^(?:mb|gb|kb|km|m\b|dc|prims|k\b)", after, re.IGNORECASE):
                        continue
                    win = ln[max(0, m.start() - 40):min(len(ln), m.end() + 45)].lower()
                    if "foliage" not in win and "ao" not in win:
                        continue
                    if 10 <= a <= 200 and 10 <= b <= 200:
                        if a != live_fol or b != live_fol:
                            errors.append(
                                f"[ZERO_DRIFT_DOC] {rel}:{lno} cites foliage ratio {a}/{b} != live disk {live_fol}/{live_fol}."
                            )

            if live_pck_mb is not None:
                seen_pck_vals = set()
                for rx in DOC_PCK_MB_RES:
                    for m in rx.finditer(ln):
                        val = float(m.group(1))
                        if abs(val - live_pck_mb) > PCK_MB_TOLERANCE and round(val, 2) not in seen_pck_vals:
                            seen_pck_vals.add(round(val, 2))
                            errors.append(
                                f"[ZERO_DRIFT_DOC] {rel}:{lno} cites pack_rt01 size {val:.2f} MB "
                                f"!= dlc_manifest.json {live_pck_mb:.2f} MB (tol {PCK_MB_TOLERANCE:.2f} MB)."
                            )

            if live_cap_mb > 0:
                seen_cap_vals = set()
                for rx in DOC_POOL_CAP_RES:
                    for m in rx.finditer(ln):
                        val = float(m.group(1))
                        if val < 150.0 and abs(val - live_cap_mb) > POOL_CAP_MB_TOLERANCE:
                            key = round(val, 2)
                            if key not in seen_cap_vals:
                                seen_cap_vals.add(key)
                                errors.append(
                                    f"[ZERO_DRIFT_DOC] {rel}:{lno} cites World VN pool cap <= {val:g} MB "
                                    f"!= live spec <= {live_cap_mb:g} MB."
                                )

    truth["docs_checked"] = docs_checked
    return truth


def check_zero_drift(
    repo_root: str = REPO_ROOT,
    errors: list = None,
    project_version: str = "",
) -> dict:
    """Run both Layer 1 (plugin) and Layer 2 (live docs) Zero-Drift CI Locks."""
    if errors is None:
        errors = []
    plugin_files = check_zero_drift_plugin(repo_root, errors)
    doc_stats = check_zero_drift_docs(repo_root, errors, project_version=project_version)
    doc_stats["plugin_files"] = plugin_files
    return doc_stats
