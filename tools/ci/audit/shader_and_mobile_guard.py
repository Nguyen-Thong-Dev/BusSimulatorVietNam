#!/usr/bin/env python3
"""Shader Portability, Mobile-Only Compliance & Shared-Engine Blast Radius Guards (ADR-0008 Rev 6.6).

  - check_shader_portability     ([SHADER_PORTABILITY]) : Adreno/GLES3 pow() guard, >60 km periodic
    sin(dot)*>=1000 hash ban, monotonic smoothstep, and Mobile Metal/GLES3 sampler/varying caps.
  - check_mobile_only_compliance ([MOBILE_ONLY_GUARD])  : Bans PC desktop feature checks & unapproved
    OS.has_feature("mobile"), enforces iOS/Android export_presets.cfg, local .pck SHA-256 & apps.json.
  - detect_shared_engine_blast_radius                   : Pure helper flagging cross-sector regression
    targets when shared map/render engine scripts change.
"""

import json
import os
import re

from audit.common import REPO_ROOT, _extract_seg_num, _sha256_file, _strip_gd_comment

SHADER_MAX_SAMPLERS = 12
SHADER_MAX_VARYINGS = 12
APPS_JSON_EXPECTED_BUNDLE_ID = "com.bsvnstudio.bussimulatorvietnam"
APPS_JSON_MAX_SIZE_BYTES = 150 * 1024 * 1024
MOBILE_RUNTIME_DIRS = ("core", "gameplay", "scenes", "ui", "world")
MOBILE_FEATURE_ALLOWLIST = frozenset({"core/GameConstants.gd", "core/MobileSafeArea.gd"})
SHARED_ENGINE_BLAST_SCRIPTS = frozenset({
    "DemTerrainMesher.gd", "SectorAssetSanitizer.gd", "SectorBuilder.gd", "MountainPassMesher.gd",
    "Horizon25DBackdrop.gd", "RoadsideVergeScatter.gd", "EnvSkyPresets.gd", "EnvQualityAA.gd",
    "EnvironmentLighting.gd", "SectorShaderBinder.gd", "SectorStreamer.gd",
})
SHARED_ENGINE_BLAST_PREFIXES = (
    "world/map/", "shaders/", "assets/world_vn/", "data/world_catalogs/",
)

_BLOCK_COMMENT_RE = re.compile(r"/\*.*?\*/", re.DOTALL)
_SAMPLER_DECL_RE = re.compile(r"\buniform\s+[iu]?sampler(?:2D|Cube|2DArray|3D)\b")
_VARYING_DECL_RE = re.compile(r"^\s*varying\b", re.MULTILINE)
_HINT_RANGE_RE = re.compile(r"\buniform\s+\w+\s+(\w+)\s*:\s*hint_range\s*\(\s*([-+]?[0-9]*\.?[0-9]+(?:[eE][-+]?[0-9]+)?)")
_LEGACY_HASH_RES = (
    re.compile(r"\bsin\s*\(\s*dot\s*\([^)]*,\s*vec2\s*\([^)]*\)\s*\)\s*\)\s*\*\s*([0-9]+(?:\.[0-9]+)?)"),
    re.compile(r"([0-9]+(?:\.[0-9]+)?)\s*\*\s*sin\s*\(\s*dot\s*\([^)]*,\s*vec2\s*\([^)]*\)\s*\)\s*\)"),
    re.compile(r"\bfract\s*\(\s*sin\s*\([^;\n]*\)\s*\*\s*([0-9]+(?:\.[0-9]+)?)\s*\)"),
)
_FUNC_HEADER_RE = re.compile(r"\b(?:void|float|int|bool|vec[234]|mat[234])\s+(\w+)\s*\(([^)]*)\)\s*\{")
_ASSIGN_RE = re.compile(r"(?:^|[;\n])\s*(?:(?:const|highp|mediump|lowp)\s+)?(?:(?:float|vec[234])\s+)?(\w+)\s*=\s*([^;]+);")
_FLOAT_LIT_RE = re.compile(r"^[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?$")
_VEC_LIT_RE = re.compile(r"^vec[234]\s*\((.*)\)$")
_PC_FEATURE_RE = re.compile(r"""OS\s*\.\s*has_feature\s*\(\s*["'](pc|windows|macos|linux|x86|x86_64)["']\s*\)""")
_MOBILE_FEATURE_RE = re.compile(r"""OS\s*\.\s*has_feature\s*\(\s*["']mobile["']\s*\)""")
_FORBIDDEN_PC_TOKENS = (
    ("SCALING_3D_MODE_FSR", re.compile(r"\bSCALING_3D_MODE_FSR\b")),
    ("forward_plus", re.compile(r"\bforward_plus\b")),
)


def _strip_shader_comments(text: str) -> str:
    no_block = _BLOCK_COMMENT_RE.sub(lambda m: "\n" * m.group(0).count("\n"), text)
    return "\n".join(ln.split("//", 1)[0] for ln in no_block.splitlines())


def _find_matching(text: str, open_idx: int, open_ch: str, close_ch: str) -> int:
    depth = 0
    for idx in range(open_idx, len(text)):
        depth += (text[idx] == open_ch) - (text[idx] == close_ch)
        if depth == 0:
            return idx
    return -1


def _split_args(args_str: str) -> list:
    parts, depth, start = [], 0, 0
    for idx, ch in enumerate(args_str):
        depth = max(0, depth + (ch == "(") - (ch == ")"))
        if ch == "," and depth == 0:
            parts.append(args_str[start:idx].strip())
            start = idx + 1
    tail = args_str[start:].strip()
    if tail or parts:
        parts.append(tail)
    return parts


def _iter_func_calls(text: str, func_name: str):
    for m in re.finditer(rf"\b{re.escape(func_name)}\s*\(", text):
        oi = m.end() - 1
        ci = _find_matching(text, oi, "(", ")")
        if ci > oi:
            yield text.count("\n", 0, m.start()) + 1, m.start(), _split_args(text[oi + 1 : ci])


def _unwrap_parens(expr: str) -> str:
    s = expr.strip()
    while s.startswith("(") and s.endswith(")") and _find_matching(s, 0, "(", ")") == len(s) - 1:
        s = s[1:-1].strip()
    return s


def _parse_numeric_bounds(expr: str):
    s = _unwrap_parens(expr)
    if _FLOAT_LIT_RE.match(s):
        v = float(s)
        return (v, v)
    vm = _VEC_LIT_RE.match(s)
    if not vm:
        return None
    vals = []
    for p in _split_args(vm.group(1)):
        pb = _parse_numeric_bounds(p)
        if pb is None:
            return None
        vals.extend(pb)
    return (min(vals), max(vals)) if vals else None


def _extract_functions(clean_text: str) -> list:
    funcs = []
    for m in _FUNC_HEADER_RE.finditer(clean_text):
        raw_p = m.group(2).strip()
        params = [p.split()[-1] for p in _split_args(raw_p) if p.split()] if raw_p and raw_p != "void" else []
        ob = m.end() - 1
        cb = _find_matching(clean_text, ob, "{", "}")
        if cb > ob:
            funcs.append((m.group(1), params, m.start(), ob, cb, clean_text[ob + 1 : cb]))
    return funcs


def _classify_expr(expr: str, var_bounds: dict, pos_uniforms: set) -> str:
    s = _unwrap_parens(expr)
    if not s:
        return "unknown"
    nb = _parse_numeric_bounds(s)
    if nb is not None:
        return "pos" if nb[0] > 0.0 else (("unit" if nb[1] <= 1.0 else "nonneg") if nb[0] >= 0.0 else "unknown")
    if s in pos_uniforms:
        return "pos"
    if s in var_bounds:
        return var_bounds[s]

    vm = _VEC_LIT_RE.match(s)
    if vm:
        cl = [_classify_expr(a, var_bounds, pos_uniforms) for a in _split_args(vm.group(1))]
        if cl and all(c == "pos" for c in cl):
            return "pos"
        if cl and all(c in ("pos", "unit", "nonneg") for c in cl):
            return "nonneg"

    mc = re.match(r"^(\w+)\s*\((.*)\)$", s, re.DOTALL)
    if mc:
        cn, args = mc.group(1), _split_args(mc.group(2))
        if cn == "max" and len(args) == 2:
            bds = [_parse_numeric_bounds(a) for a in args]
            if any(b and b[0] > 0.0 for b in bds):
                return "pos"
            if any(b and b[0] >= 0.0 for b in bds):
                return "nonneg"
        elif cn == "clamp" and len(args) == 3:
            blo, bhi = _parse_numeric_bounds(args[1]), _parse_numeric_bounds(args[2])
            if blo and blo[0] > 0.0:
                return "pos"
            if blo and blo[0] >= 0.0:
                return "unit" if (bhi and bhi[1] <= 1.0) else "nonneg"
        elif cn == "smoothstep" and len(args) == 3:
            return "unit"
        elif cn in ("abs", "length", "distance"):
            return "nonneg"

    if re.match(r"^texture(?:Lod)?\s*\(.*\)\.[rgba]{1,4}$", s):
        return "unit"
    if re.match(r"^\w+\.[rgba]{1,4}$", s) and var_bounds.get(s.split(".", 1)[0]) in ("unit", "pos", "nonneg"):
        return var_bounds[s.split(".", 1)[0]]
    ms = re.match(r"^(?:1(?:\.0+)?|vec[234]\(\s*1(?:\.0+)?\s*\))\s*-\s*(.+)$", s)
    if ms and _classify_expr(ms.group(1), var_bounds, pos_uniforms) == "unit":
        return "unit"
    return "unknown"


def _analyze_scope_vars(body_text: str, param_bounds: dict, pos_uniforms: set) -> dict:
    var_cls, assigned = dict(param_bounds), {}
    for m in _ASSIGN_RE.finditer(body_text):
        assigned.setdefault(m.group(1), []).append(m.group(2).strip())
    tex_vars = {v for v, rs in assigned.items() if all(re.match(r"^texture(?:Lod)?\s*\(", r) for r in rs)}
    for v in tex_vars:
        var_cls[v] = "unit"
    for _ in range(2):
        for vname, rs in assigned.items():
            if vname in tex_vars:
                continue
            cs = {_classify_expr(r, var_cls, pos_uniforms) for r in rs}
            if "unknown" in cs:
                var_cls.pop(vname, None)
            elif cs == {"pos"}:
                var_cls[vname] = "pos"
            elif cs.issubset({"unit", "pos"}) and all((_parse_numeric_bounds(r) or (0.0, 1.0))[1] <= 1.0 for r in rs):
                var_cls[vname] = "unit"
            else:
                var_cls[vname] = "nonneg"
    return var_cls


def _infer_param_bounds(clean_text: str, funcs: list, pos_uniforms: set) -> dict:
    out = {}
    for fname, params, hs, bs, _be, _body in funcs:
        if not params or fname in ("vertex", "fragment", "light", "sky"):
            continue
        calls = [a for _ln, pos, a in _iter_func_calls(clean_text, fname) if len(a) == len(params) and not (hs <= pos <= bs)]
        if not calls:
            continue
        pb = {}
        for idx, pname in enumerate(params):
            ac = {_classify_expr(c[idx], {}, pos_uniforms) for c in calls}
            if ac == {"pos"}:
                pb[pname] = "pos"
            elif "unknown" not in ac:
                pb[pname] = "nonneg"
        out[fname] = pb
    return out


def check_shader_portability(repo_root: str = REPO_ROOT, errors: list = None, warnings: list = None) -> dict:
    """Audit shaders/**/*.gdshader for Adreno/GLES3/Metal portability and resource caps."""
    errors = [] if errors is None else errors
    warnings = [] if warnings is None else warnings
    err_before = len(errors)
    shaders_dir = os.path.join(repo_root, "shaders")
    shaders_checked = pow_checked = smoothstep_checked = max_samplers = max_varyings = 0

    if not os.path.isdir(shaders_dir):
        return {
            "shaders_checked": 0, "pow_checked": 0, "smoothstep_checked": 0,
            "max_samplers": 0, "max_varyings": 0, "shader_errors": 0,
        }
    shader_files = sorted(
        os.path.join(r, fn)
        for r, _d, fs in os.walk(shaders_dir) for fn in fs if fn.lower().endswith(".gdshader")
    )

    for fp in shader_files:
        rel = os.path.relpath(fp, repo_root).replace("\\", "/")
        shaders_checked += 1
        try:
            raw_text = open(fp, "r", encoding="utf-8").read()
        except OSError as exc:
            errors.append(f"[SHADER_PORTABILITY] Failed reading {rel}: {exc}")
            continue

        raw_lines, clean_text = raw_text.splitlines(), _strip_shader_comments(raw_text)
        pos_u = {m.group(1) for m in _HINT_RANGE_RE.finditer(clean_text) if float(m.group(2)) > 0.0}
        funcs = _extract_functions(clean_text)
        pbm = _infer_param_bounds(clean_text, funcs, pos_u)
        svars = [(bs, be, _analyze_scope_vars(body, pbm.get(fn, {}), pos_u)) for fn, _p, _hs, bs, be, body in funcs]

        for line_no, pos, args in _iter_func_calls(clean_text, "pow"):
            pow_checked += 1
            raw_ln = raw_lines[line_no - 1] if 1 <= line_no <= len(raw_lines) else ""
            if "shader-lint: ok-pow" in raw_ln or len(args) != 2:
                continue
            vm = next((m for bs, be, m in svars if bs <= pos <= be), {})
            c1, c2 = _classify_expr(args[0], vm, pos_u), _classify_expr(args[1], vm, pos_u)
            if not (c1 == "pos" or (c1 in ("unit", "nonneg") and c2 == "pos")):
                errors.append(f"[SHADER_PORTABILITY] {rel}:{line_no} Adreno/GLES3 pow() hazard: base '{args[0]}' not clamped positive.")

        flagged = set()
        for pat in _LEGACY_HASH_RES:
            for m in pat.finditer(clean_text):
                if float(m.group(1)) >= 1000.0:
                    ln = clean_text.count("\n", 0, m.start()) + 1
                    if ln not in flagged:
                        flagged.add(ln)
                        errors.append(f"[SHADER_PORTABILITY] {rel}:{ln} Legacy sin(...)*{m.group(1)} periodic hash degrades past 60 km / FP16.")

        for line_no, _pos, args in _iter_func_calls(clean_text, "smoothstep"):
            smoothstep_checked += 1
            if len(args) == 3:
                b0, b1 = _parse_numeric_bounds(args[0]), _parse_numeric_bounds(args[1])
                if b0 and b1 and b0[0] == b0[1] and b1[0] == b1[1] and b0[0] >= b1[0]:
                    errors.append(f"[SHADER_PORTABILITY] {rel}:{line_no} Non-monotonic smoothstep({args[0]}, {args[1]}, ...) (edge0 >= edge1).")

        sc, vc = len(_SAMPLER_DECL_RE.findall(clean_text)), len(_VARYING_DECL_RE.findall(clean_text))
        max_samplers, max_varyings = max(max_samplers, sc), max(max_varyings, vc)
        if sc > SHADER_MAX_SAMPLERS:
            errors.append(f"[SHADER_PORTABILITY] {rel}: declares {sc} uniform samplers > {SHADER_MAX_SAMPLERS} Mobile cap.")
        if vc > SHADER_MAX_VARYINGS:
            errors.append(f"[SHADER_PORTABILITY] {rel}: declares {vc} varying attributes > {SHADER_MAX_VARYINGS} GLES3 cap.")

    return {
        "shaders_checked": shaders_checked, "pow_checked": pow_checked,
        "smoothstep_checked": smoothstep_checked, "max_samplers": max_samplers,
        "max_varyings": max_varyings, "shader_errors": len(errors) - err_before,
    }


def _check_export_presets_mobile(repo_root: str, errors: list) -> int:
    ep_path = os.path.join(repo_root, "export_presets.cfg")
    if not os.path.isfile(ep_path):
        return 0
    sections, cur = {}, None
    try:
        for raw in open(ep_path, "r", encoding="utf-8"):
            ln = raw.strip()
            if ln.startswith("[") and ln.endswith("]"):
                cur = ln[1:-1].strip()
                sections.setdefault(cur, {})
            elif cur is not None and "=" in ln and not ln.startswith(("#", ";")):
                k, v = ln.split("=", 1)
                sections[cur][k.strip()] = v.strip()
    except OSError as exc:
        errors.append(f"[MOBILE_ONLY_GUARD] Failed reading export_presets.cfg: {exc}")
        return 0

    preset_ids = sorted(k for k in sections if re.fullmatch(r"preset\.\d+", k))
    seen = set()
    for pid in preset_ids:
        plat = sections[pid].get("platform", "").strip().strip('"')
        seen.add(plat)
        opts = sections.get(f"{pid}.options", {})
        if plat not in ("iOS", "Android"):
            errors.append(f"[MOBILE_ONLY_GUARD] export_presets.cfg [{pid}] forbidden non-mobile platform={plat!r}.")
        elif plat == "Android":
            for k, want in (("architectures/arm64-v8a", "true"), ("architectures/x86", "false"), ("architectures/x86_64", "false")):
                if opts.get(k) != want:
                    errors.append(f"[MOBILE_ONLY_GUARD] export_presets.cfg [{pid}.options] requires {k}={want} (found {opts.get(k)!r}).")
        else:
            if opts.get("architecture/arm64") != "true":
                errors.append(f"[MOBILE_ONLY_GUARD] export_presets.cfg [{pid}.options] requires architecture/arm64=true.")
            raw_v = opts.get("application/min_ios_version", "").strip().strip('"').strip("'")
            ver_t = tuple(int(x) for x in raw_v.split(".") if x.isdigit()) if all(p.isdigit() for p in raw_v.split(".") if p) else ()
            if not ver_t or ver_t < (16, 0):
                errors.append(f"[MOBILE_ONLY_GUARD] export_presets.cfg [{pid}.options] requires min_ios_version >= 16.0 (found {raw_v!r}).")
            if not any(k.startswith("privacy/") and k.endswith("_access_reasons") and v not in ("", "0", '""') for k, v in opts.items()):
                errors.append(f"[MOBILE_ONLY_GUARD] export_presets.cfg [{pid}.options] missing iOS privacy/*_access_reasons.")
    for req_p in ("iOS", "Android"):
        if preset_ids and req_p not in seen:
            errors.append(f"[MOBILE_ONLY_GUARD] export_presets.cfg missing required {req_p} preset.")
    return len(preset_ids)


def _check_dlc_and_apps_mobile(repo_root: str, errors: list) -> tuple:
    pcks_verified = 0
    dlc_path = os.path.join(repo_root, "dlc_manifest.json")
    if os.path.isfile(dlc_path):
        try:
            for pack in (json.load(open(dlc_path, "r", encoding="utf-8")).get("packs") or []):
                pid = str(pack.get("id") or "").strip() if isinstance(pack, dict) else ""
                lp = os.path.join(repo_root, "dist", "dlc", f"{pid}.pck") if pid else ""
                if not lp or not os.path.isfile(lp):
                    continue
                pcks_verified += 1
                asz, esz = os.path.getsize(lp), pack.get("bytes")
                if not isinstance(esz, int) or asz != esz:
                    errors.append(f"[MOBILE_ONLY_GUARD] dist/dlc/{pid}.pck size mismatch (disk={asz}, manifest={esz!r}).")
                asha, esha = _sha256_file(lp).lower(), str(pack.get("sha256") or "").strip().lower()
                if not esha or asha != esha:
                    errors.append(f"[MOBILE_ONLY_GUARD] dist/dlc/{pid}.pck SHA-256 mismatch (disk={asha}, manifest={esha!r}).")
        except Exception as exc:
            errors.append(f"[MOBILE_ONLY_GUARD] Failed validating dlc_manifest.json vs dist/dlc/: {exc}")

    apps_err_before = len(errors)
    apps_path = os.path.join(repo_root, "apps.json")
    if os.path.isfile(apps_path):
        try:
            alist = (json.load(open(apps_path, "r", encoding="utf-8")) or {}).get("apps")
            if not isinstance(alist, list) or not alist or not isinstance(alist[0], dict):
                errors.append("[MOBILE_ONLY_GUARD] apps.json missing valid non-empty 'apps[0]' entry.")
            else:
                a0 = alist[0]
                if a0.get("bundleIdentifier") != APPS_JSON_EXPECTED_BUNDLE_ID:
                    errors.append(f"[MOBILE_ONLY_GUARD] apps.json bundleIdentifier={a0.get('bundleIdentifier')!r} != {APPS_JSON_EXPECTED_BUNDLE_ID!r}.")
                url = a0.get("downloadURL")
                if not isinstance(url, str) or not url.strip().startswith("https://"):
                    errors.append(f"[MOBILE_ONLY_GUARD] apps.json downloadURL must be a valid https:// URL (got {url!r}).")
                sz = a0.get("size")
                if not isinstance(sz, int) or isinstance(sz, bool) or sz <= 0 or sz >= APPS_JSON_MAX_SIZE_BYTES:
                    errors.append(f"[MOBILE_ONLY_GUARD] apps.json size={sz!r} must be in (0, {APPS_JSON_MAX_SIZE_BYTES}) bytes (< 150 MiB).")
        except Exception as exc:
            errors.append(f"[MOBILE_ONLY_GUARD] Invalid apps.json: {exc}")
    return pcks_verified, len(errors) == apps_err_before


def check_mobile_only_compliance(repo_root: str = REPO_ROOT, errors: list = None, warnings: list = None) -> dict:
    """Enforce Mobile-Only runtime GDScript, export_presets.cfg, local DLC .pck SHA-256 & apps.json."""
    errors = [] if errors is None else errors
    warnings = [] if warnings is None else warnings
    err_before, gd_scanned = len(errors), 0

    for dname in MOBILE_RUNTIME_DIRS:
        dpath = os.path.join(repo_root, dname)
        if not os.path.isdir(dpath):
            continue
        for root, _dirs, files in os.walk(dpath):
            for fn in sorted(f for f in files if f.lower().endswith(".gd")):
                fp = os.path.join(root, fn)
                rel = os.path.relpath(fp, repo_root).replace("\\", "/")
                gd_scanned += 1
                try:
                    lines = open(fp, "r", encoding="utf-8").read().splitlines()
                except OSError as exc:
                    errors.append(f"[MOBILE_ONLY_GUARD] Failed reading {rel}: {exc}")
                    continue
                for idx, raw_ln in enumerate(lines, 1):
                    code = _strip_gd_comment(raw_ln)
                    if not code.strip():
                        continue
                    m_pc = _PC_FEATURE_RE.search(code)
                    if m_pc:
                        errors.append(f'[MOBILE_ONLY_GUARD] {rel}:{idx} Forbidden PC feature check OS.has_feature("{m_pc.group(1)}").')
                    for label, tre in _FORBIDDEN_PC_TOKENS:
                        if tre.search(code):
                            errors.append(f"[MOBILE_ONLY_GUARD] {rel}:{idx} Forbidden desktop token '{label}' in mobile-only code.")
                    if _MOBILE_FEATURE_RE.search(code) and rel not in MOBILE_FEATURE_ALLOWLIST:
                        errors.append(f'[MOBILE_ONLY_GUARD] {rel}:{idx} Unapproved OS.has_feature("mobile") branch (allowed only in {sorted(MOBILE_FEATURE_ALLOWLIST)}).')

    presets_checked = _check_export_presets_mobile(repo_root, errors)
    pcks_verified, apps_ok = _check_dlc_and_apps_mobile(repo_root, errors)
    return {
        "gd_scanned": gd_scanned, "presets_checked": presets_checked,
        "pcks_verified": pcks_verified, "apps_ok": apps_ok, "mobile_errors": len(errors) - err_before,
    }


def detect_shared_engine_blast_radius(changed_files: list) -> dict:
    """Detect when changed files touch shared map/render engine scripts, shaders, or world catalogs."""
    scripts, files, max_seg = set(), set(), 0
    for norm in (str(p).replace("\\", "/").strip() for p in (changed_files or []) if str(p).strip()):
        base = os.path.basename(norm)
        low = norm.lower()
        is_shared = (
            base in SHARED_ENGINE_BLAST_SCRIPTS
            or (low.startswith("shaders/") and low.endswith(".gdshader"))
            or (low.startswith("world/map/") and low.endswith(".gd"))
            or low.startswith(("assets/world_vn/", "data/world_catalogs/"))
        )
        if is_shared:
            scripts.add(base)
            files.add(norm)
        max_seg = max(max_seg, _extract_seg_num("", norm))
    if not scripts:
        return {
            "has_blast_radius": False, "triggered_scripts": [], "triggered_files": [],
            "required_regression_targets": [], "prev_sector": "", "prior_sectors": [], "scope": "none",
        }
    prior = [f"seg_{i:02d}" for i in range(1, max_seg)] if max_seg >= 2 else []
    return {
        "has_blast_radius": True, "triggered_scripts": sorted(scripts), "triggered_files": sorted(files),
        "required_regression_targets": list(prior) if prior else ["seg_prev", "seg_01..seg_prev"],
        "prev_sector": f"seg_{max_seg - 1:02d}" if max_seg >= 2 else "seg_prev",
        "prior_sectors": prior, "scope": "cross_sector_regression",
    }
