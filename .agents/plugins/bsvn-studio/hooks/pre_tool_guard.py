#!/usr/bin/env python3
"""PreToolUse mechanical safety & anti-hang guard for Bus Simulator Viet Nam Studio.

Enforces:
1. Blender MCP guard: denies bpy.ops.wm.read_factory_settings() (drops addon).
2. Godot timeout & syntax guard:
   - Denies direct Godot execution bypassing run_godot_guarded.ps1.
   - Denies run_godot_guarded.ps1 calls missing -GodotArgs or -TimeoutSec.
3. Anti-hang stdin guard: denies interactive stdin-blocking commands
   (Read-Host, standalone pause, cmd /k, standalone choice).
4. Long-command NotificationTimeoutSeconds guard: requires NotificationTimeoutSeconds
   in [1, 900] when executing heavy/long scripts (run_godot_guarded.ps1,
   build_dlc_packs.py, build_android_apk.py, generate_audio_assets.py).
5. Destructive git guard: asks confirmation before force-push, hard reset, or git clean -f.
6. 0-Emoji Gate: denies forbidden emoji/dingbat glyphs in repo code/data/docs writes.
7. Asset-Only DLC Gate: denies code/script/binary files inside assets/packs/.
8. Signing Secret Gate: denies writing Apple/Android signing secrets (.keystore/.jks/.p12/.mobileprovision) inside repo.
9. Stage A Real-World Field Survey Gate (ADR-0008 Rev 5.2 for seg_01; Rev 6.0 for seg_02+):
   before allowing write/edit on any v0.2.x map production script (compile_*km*.py, build_*km*.py, build_seg*_km*.py),
   verifies on disk:
   (a) Blueprint in docs/studio/blueprints/ (>= 3 KB, Stop table, real GPS coords, both Left/Right flanks;
       for seg_02+: also Fishbone/Side-Road and Vertical Profile Lock markers);
   (b) Real Street View dir in _staging/geo/streetview_* with >= 25 valid images (>= 800x500 px);
   (c) Real DEM/OSM JSON (_staging/geo/*_real_geo.json; for seg_02+: or *scouting*.json with non-empty
       side_roads_full & building_footprints) and satellite imagery (z17 for seg_01; z18 + metric_*.png for seg_02+).

Output contract (Antigravity PreToolUse):
- Exit 0 and print strict camelCase JSON on stdout:
  {"decision": "allow"} | {"decision": "deny", "reason": "..."} | {"decision": "ask", "reason": "..."}
"""

import json
import os
import re
import struct
import sys


REPO_ROOT = os.path.abspath(
    os.environ.get("BSVN_REPO_ROOT")
    or os.path.join(os.path.dirname(__file__), "..", "..", "..", "..")
)
NORM_REPO = os.path.normcase(os.path.normpath(REPO_ROOT))

EMOJI_RE = re.compile(
    r"[\U0001F300-\U0001FAFF\u2600-\u27BF\u2300-\u23FF\u25A0-\u25FF\uFE0F]"
)

EMOJI_CHECK_EXTS = (
    ".gd",
    ".json",
    ".gdshader",
    ".tscn",
    ".tres",
    ".md",
    ".cfg",
    ".yml",
    ".yaml",
    ".ps1",
)

FORBIDDEN_DLC_EXTS = (
    ".gd",
    ".gdc",
    ".gde",
    ".gdshader",
    ".gdextension",
    ".cs",
    ".dylib",
    ".so",
    ".dll",
    ".exe",
    ".py",
    ".sh",
    ".ps1",
)

FORBIDDEN_SECRET_EXTS = (
    ".keystore",
    ".jks",
    ".p12",
    ".mobileprovision",
)

GODOT_BIN_RE = re.compile(
    r"""(?ix)
    (?:^|[;&|\r\n]\s*|\bcall\s+|&\s*)
    ['"]?
    (?:[A-Za-z]:[\\/][^'"\s;&|]*[\\/])?
    godot(?:_v[^'"\s;&|]*|\d)?(?:\.exe)?
    ['"]?
    (?:\s|$|[;&|])
    """
)
GODOT_SAFE_CMD_RE = re.compile(
    r"(?i)(run_godot_guarded\.ps1|--version|Select-String|Get-Process|Get-CimInstance|Stop-Process|taskkill|git\s+commit|git\s+log|git\s+tag|Test-Path)"
)

DESTRUCTIVE_GIT_RE = re.compile(
    r"(?i)\bgit\b[^\r\n;|&]*\b(push\b[^\r\n;|&]*(--force|-f)\b|reset\s+--hard\b|clean\s+-[a-z]*f)"
)

NON_EXEC_PREFIX_RE = re.compile(
    r"""(?ix)
    ^(?:
        git\s+(?:add|commit|diff|log|show|status|tag|checkout|restore|blame)\b |
        Select-String\b |
        Get-Content\b |
        Get-Item\b |
        Get-ChildItem\b |
        Test-Path\b |
        Write-Host\b |
        echo\b |
        python3?\s+(?:-[A-Za-z]+\s+)*-m\s+py_compile\b
    )
    """
)

RUN_GODOT_EXEC_RE = re.compile(
    r"""(?ix)
    (?:
        ^\s*(?:\$[A-Za-z_][A-Za-z0-9_]*\s*=\s*)?(?:&\s*|\.\s*)?['"]?(?:[^\r\n;|&'"\s]*[\\/])?run_godot_guarded\.ps1['"]?(?:\s|$) |
        ^\s*(?:\$[A-Za-z_][A-Za-z0-9_]*\s*=\s*)?(?:powershell|pwsh)(?:\.exe)?\b[^\r\n;|&]*-File\s+['"]?(?:[^\r\n;|&'"\s]*[\\/])?run_godot_guarded\.ps1['"]?(?:\s|$)
    )
    """
)
HAS_GODOT_ARGS_RE = re.compile(r"(?i)(?:^|\s)-GodotArgs(?:\s|$|:)")
HAS_TIMEOUT_SEC_RE = re.compile(r"(?i)(?:^|\s)-TimeoutSec(?:\s|$|:)")

READ_HOST_RE = re.compile(r"(?i)(?:^|[\s=(|;&{])Read-Host(?:\s|$|[;&|)}])")
STANDALONE_PAUSE_RE = re.compile(r"(?i)^\s*pause(?:\s*$)")
CMD_SLASH_K_RE = re.compile(r"(?i)\bcmd(?:\.exe)?\b[^\r\n;|&]*(?:\s|/)/k(?:\s|$)")
STANDALONE_CHOICE_RE = re.compile(r"(?i)^\s*choice(?:\.exe)?(?:\s|$)")

HEAVY_PY_EXEC_RE = re.compile(
    r"""(?ix)
    ^\s*(?:\$[A-Za-z_][A-Za-z0-9_]*\s*=\s*)?(?:&\s*)?['"]?(?:[^\r\n;|&'"\s]*[\\/])?(?:python3?|py)(?:\.exe)?['"]?\s+
    (?:-[A-Za-z0-9.]+\s+)*
    ['"]?(?:[^\r\n;|&'"\s]*[\\/])?
    (build_dlc_packs\.py|build_android_apk\.py|generate_audio_assets\.py)
    ['"]?(?:\s|$)
    """
)
MIN_NOTIFICATION_TIMEOUT_SEC = 1
MAX_NOTIFICATION_TIMEOUT_SEC = 900

# Stage A Field Survey Gate (ADR-0008 Rev 5.2 for seg_01; Rev 6.0 for seg_02+)
MAP_STAGE_SCRIPT_RE = re.compile(
    r"^(?:tools/blender/world_vn|tools/map_pipeline)/(?:[^/]+/)*"
    r"(?:compile|build|assemble|generate)_(?:[^/]*?[_-])?"
    r"(?P<km>km_?\d+)(?=$|[^0-9])[^/]*\.py$",
    re.IGNORECASE,
)
MIN_BLUEPRINT_BYTES = 3072
MIN_STREETVIEW_IMAGES = 25
MIN_STREETVIEW_W = 800
MIN_STREETVIEW_H = 500
GPS_LAT_RE = re.compile(r"\b(?:[89]|1\d|2[0-4])\.\d{3,6}\b")
GPS_LON_RE = re.compile(r"\b10[2-9]\.\d{3,6}\b")
STOP_MARKER_RE = re.compile(r"(?i)\bstop\s*\d+\b")
FLANK_LEFT_RE = re.compile(r"(?i)(?:\bleft\b|\bnw\b|bên trái|\btrái\b|tây bắc|lề trái)")
FLANK_RIGHT_RE = re.compile(r"(?i)(?:\bright\b|\bse\b|bên phải|\bphải\b|đông nam|lề phải)")
FISHBONE_MARKER_RE = re.compile(
    r"(?i)(?:fishbone|xương cá|xuong ca|side_road|đường nhánh|duong nhanh)"
)
VERTICAL_PROFILE_LOCK_RE = re.compile(r"(?i)(?:vertical profile lock|trắc dọc|trac doc)")
SEG_IN_NAME_RE = re.compile(r"(?i)seg_?(\d+)")

GODOT_EXAMPLE_PS51 = (
    "& 'C:\\BusSimulatorVietNam\\tools\\ci\\run_godot_guarded.ps1' "
    "-ProjectPath 'C:\\BusSimulatorVietNam' -TimeoutSec 120 "
    "-GodotArgs @('--headless','--audio-driver','Dummy','--script','res://tests/audit/test_wave1_boot.gd')"
)


def _emit(decision: str, reason: str = "") -> int:
    obj = {"decision": decision}
    if reason:
        obj["reason"] = reason
    sys.stdout.write(json.dumps(obj, ensure_ascii=True))
    return 0


def _rel_in_repo(path_str: str):
    if not path_str:
        return None
    try:
        abs_p = os.path.normcase(os.path.normpath(os.path.abspath(path_str)))
    except Exception:
        return None
    if abs_p == NORM_REPO:
        return ""
    prefix = NORM_REPO + os.sep
    if abs_p.startswith(prefix):
        return abs_p[len(prefix) :].replace("\\", "/")
    return None


def _split_ps_statements(cmd: str) -> list:
    return [seg.strip() for seg in re.split(r"[;|\r\n]+", cmd) if seg.strip()]


def _check_blender(tool_name: str, args: dict):
    code = ""
    if tool_name == "execute_blender_code":
        code = str(args.get("code") or "")
    elif tool_name == "call_mcp_tool":
        server = str(args.get("ServerName") or "").lower()
        tname = str(args.get("ToolName") or "")
        inner = args.get("Arguments") or {}
        if server == "blender" and tname == "execute_blender_code" and isinstance(inner, dict):
            code = str(inner.get("code") or "")
    if code and "read_factory_settings" in code:
        return (
            "deny",
            "Blocked by Bus Simulator Viet Nam Studio guard: never call bpy.ops.wm.read_factory_settings() "
            "inside Blender MCP (it drops the addon connection). Remove MESH/EMPTY/ARMATURE objects instead.",
        )
    return None


def _check_notification_timeout(args: dict, task_label: str):
    nts = args.get("NotificationTimeoutSeconds")
    valid = (
        isinstance(nts, (int, float))
        and not isinstance(nts, bool)
        and MIN_NOTIFICATION_TIMEOUT_SEC <= nts <= MAX_NOTIFICATION_TIMEOUT_SEC
    )
    if not valid:
        return (
            "deny",
            f"Blocked by Bus Simulator Viet Nam Studio anti-hang guard: running heavy/long task '{task_label}' "
            "requires NotificationTimeoutSeconds set between 1 and 900 (recommended: 120-300) "
            "so the runtime wakes the agent automatically if the background command stalls.",
        )
    return None


def _check_run_command(args: dict):
    cmd = str(args.get("CommandLine") or "")
    if not cmd:
        return None

    if DESTRUCTIVE_GIT_RE.search(cmd):
        return (
            "ask",
            "Bus Simulator Viet Nam Studio guard: destructive git command detected "
            "(force-push, reset --hard, or git clean -f). Confirm before executing.",
        )

    statements = _split_ps_statements(cmd)
    heavy_task_detected = None

    for seg in statements:
        seg_inner = re.sub(
            r"^\s*(?:foreach\s*\([^)]*\)\s*\{|if\s*\([^)]*\)\s*\{|else\s*\{|try\s*\{)\s*",
            "",
            seg,
            flags=re.IGNORECASE,
        ).strip()
        seg_inner = seg_inner.rstrip("}").strip()
        if not seg_inner:
            continue

        is_non_exec = bool(NON_EXEC_PREFIX_RE.search(seg_inner))

        if not is_non_exec:
            if READ_HOST_RE.search(seg_inner):
                return (
                    "deny",
                    "Blocked by BSVN Studio anti-hang guard: interactive 'Read-Host' waits on stdin "
                    "and hangs headless agent shells. Pass explicit non-interactive parameters instead.",
                )
            if STANDALONE_PAUSE_RE.search(seg_inner):
                return (
                    "deny",
                    "Blocked by BSVN Studio anti-hang guard: interactive 'pause' waits on stdin "
                    "and hangs agent shells. Remove 'pause' from commands.",
                )
            if CMD_SLASH_K_RE.search(seg_inner):
                return (
                    "deny",
                    "Blocked by BSVN Studio anti-hang guard: 'cmd /k' leaves an interactive shell open "
                    "forever. Use 'cmd /c' or direct PowerShell commands instead.",
                )
            if STANDALONE_CHOICE_RE.search(seg_inner):
                return (
                    "deny",
                    "Blocked by BSVN Studio anti-hang guard: interactive 'choice' waits on stdin "
                    "and hangs agent shells. Use non-interactive PowerShell logic instead.",
                )

        if not is_non_exec and RUN_GODOT_EXEC_RE.search(seg_inner):
            heavy_task_detected = heavy_task_detected or "run_godot_guarded.ps1"
            missing = []
            if not HAS_GODOT_ARGS_RE.search(seg_inner):
                missing.append("-GodotArgs")
            if not HAS_TIMEOUT_SEC_RE.search(seg_inner):
                missing.append("-TimeoutSec")
            if missing:
                return (
                    "deny",
                    f"Blocked by BSVN Studio anti-hang guard: run_godot_guarded.ps1 invocation is missing "
                    f"{' and '.join(missing)}. PowerShell 5.1 standard syntax: {GODOT_EXAMPLE_PS51}",
                )

        if not is_non_exec:
            m_heavy = HEAVY_PY_EXEC_RE.search(seg_inner)
            if m_heavy:
                heavy_task_detected = heavy_task_detected or m_heavy.group(1)

    if "run_godot_guarded.ps1" not in cmd:
        for seg in re.split(r"[;&|\r\n]+", cmd):
            seg_s = seg.strip()
            if not seg_s:
                continue
            if GODOT_SAFE_CMD_RE.search(seg_s):
                continue
            if GODOT_BIN_RE.search(seg_s):
                return (
                    "deny",
                    "Blocked by BSVN Studio guard: invoke Godot via "
                    "C:\\BusSimulatorVietNam\\tools\\ci\\run_godot_guarded.ps1 with -TimeoutSec "
                    "so hung Godot processes are terminated cleanly.",
                )
            if re.search(r"(?i)Start-Process[^\r\n;|&]*godot", seg_s):
                return (
                    "deny",
                    "Blocked by BSVN Studio guard: invoke Godot via "
                    "tools/ci/run_godot_guarded.ps1 with -TimeoutSec instead of raw Start-Process.",
                )

    if heavy_task_detected is not None:
        nts_verdict = _check_notification_timeout(args, heavy_task_detected)
        if nts_verdict is not None:
            return nts_verdict

    return None


def _read_image_size(fpath: str):
    """Pure-stdlib PNG/JPEG image dimension reader (zero external dependencies)."""
    try:
        with open(fpath, "rb") as f:
            head = f.read(24)
            if len(head) >= 24 and head[:8] == b"\x89PNG\r\n\x1a\n" and head[12:16] == b"IHDR":
                w, h = struct.unpack(">II", head[16:24])
                return (int(w), int(h)) if w > 0 and h > 0 else None
            if len(head) >= 2 and head[:2] == b"\xff\xd8":
                f.seek(2)
                sof_markers = {
                    0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7,
                    0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF,
                }
                while True:
                    b = f.read(1)
                    if not b:
                        return None
                    while b == b"\xff":
                        b = f.read(1)
                        if not b:
                            return None
                    marker = b[0]
                    if marker in (0xD8, 0xD9, 0x01) or (0xD0 <= marker <= 0xD7):
                        continue
                    seg_len_raw = f.read(2)
                    if len(seg_len_raw) < 2:
                        return None
                    seg_len = struct.unpack(">H", seg_len_raw)[0]
                    if seg_len < 2:
                        return None
                    if marker in sof_markers:
                        sof = f.read(5)
                        if len(sof) < 5:
                            return None
                        h, w = struct.unpack(">HH", sof[1:5])
                        return (int(w), int(h)) if w > 0 and h > 0 else None
                    f.seek(seg_len - 2, 1)
    except OSError:
        return None
    return None


def _norm_seg_token(seg_raw):
    if not seg_raw:
        return None
    m = re.match(r"(?i)^seg_?(\d+)$", seg_raw)
    if not m:
        return seg_raw.lower()
    return f"seg_{int(m.group(1)):02d}"


def _norm_km_token(km_raw: str) -> str:
    if not km_raw:
        return ""
    m = re.match(r"(?i)^km_?(\d+)$", km_raw)
    if not m:
        return km_raw.lower()
    return f"km{int(m.group(1)):02d}"


def _extract_seg_num(seg_raw) -> int:
    if not seg_raw:
        return 0
    m = SEG_IN_NAME_RE.search(str(seg_raw))
    return int(m.group(1)) if m else 0


def _name_matches_optional_seg(name_lower: str, seg_num: int) -> bool:
    """Return True if name_lower either has no seg_N token or its seg_N matches seg_num."""
    if seg_num <= 0:
        return True
    m = SEG_IN_NAME_RE.search(name_lower)
    return (m is None) or (int(m.group(1)) == seg_num)


def _matches_seg_and_km(name_lower: str, seg_norm, km_norm: str) -> bool:
    if km_norm not in name_lower:
        return False
    if seg_norm is None:
        return True
    seg_compact = seg_norm.replace("_", "")
    return (seg_norm in name_lower) or (seg_compact in name_lower)


def _validate_blueprint_file(fpath: str, require_rev6: bool = False) -> list:
    issues = []
    try:
        size_b = os.path.getsize(fpath)
    except OSError:
        return ["cannot stat blueprint"]
    if size_b < MIN_BLUEPRINT_BYTES:
        issues.append(f"size {size_b} B < {MIN_BLUEPRINT_BYTES} B (3 KB)")
    try:
        text = open(fpath, "r", encoding="utf-8").read()
    except OSError:
        return ["cannot read blueprint"]
    if "|" not in text or not STOP_MARKER_RE.search(text):
        issues.append("missing Markdown Stop table ('Stop N' + '|')")
    if not (GPS_LAT_RE.search(text) and GPS_LON_RE.search(text)):
        issues.append("missing real Vietnam decimal GPS coordinates (lat + lon)")
    if not (FLANK_LEFT_RE.search(text) and FLANK_RIGHT_RE.search(text)):
        issues.append("missing explicit dual-flank Left/Right (Trai/Phai) coverage")
    if require_rev6:
        if not FISHBONE_MARKER_RE.search(text):
            issues.append(
                "missing Fishbone/Side-Road marker (fishbone|xuong ca|side_road|duong nhanh)"
            )
        if not VERTICAL_PROFILE_LOCK_RE.search(text):
            issues.append(
                "missing Vertical Profile Lock marker (vertical profile lock|trac doc)"
            )
    return issues


def _has_non_empty_rev6_geo_keys(fpath: str) -> tuple:
    """Check whether an enriched geo JSON has non-empty side_roads_full and building_footprints."""
    try:
        data = json.load(open(fpath, "r", encoding="utf-8"))
    except Exception:
        return False, ["unparseable JSON"]
    if not isinstance(data, dict):
        return False, ["root is not a JSON object"]
    missing_keys = []
    for k in ("side_roads_full", "building_footprints"):
        val = data.get(k)
        if not isinstance(val, (list, dict)) or len(val) == 0:
            missing_keys.append(k)
    return len(missing_keys) == 0, missing_keys


def _check_map_stage_a_prereqs(rel: str):
    """Real-time Stage A Field Survey Gate (ADR-0008 Rev 5.2 for seg_01; Rev 6.0 for seg_02+)."""
    if rel.lower().startswith("tools/map_pipeline/scouting_v6/"):
        return None
    m = MAP_STAGE_SCRIPT_RE.match(rel)
    if not m:
        return None
    base_name = os.path.basename(rel)
    m_seg = SEG_IN_NAME_RE.search(base_name) or SEG_IN_NAME_RE.search(rel)
    seg_raw = f"seg_{m_seg.group(1)}" if m_seg else None
    seg_norm = _norm_seg_token(seg_raw)
    seg_num = _extract_seg_num(seg_norm)
    is_rev6 = seg_num >= 2
    km_norm = _norm_km_token(m.group("km"))
    missing = []

    # (a) Blueprint in docs/studio/blueprints/ (>= 3 KB, Stop table, real GPS, both Left/Right flanks;
    #     for seg_02+: also Fishbone/Side-Road & Vertical Profile Lock markers)
    bp_dir = os.path.join(REPO_ROOT, "docs", "studio", "blueprints")
    bp_candidates = []
    if os.path.isdir(bp_dir):
        for fn in sorted(os.listdir(bp_dir)):
            if fn.lower().endswith(".md") and _matches_seg_and_km(fn.lower(), seg_norm, km_norm):
                bp_candidates.append(os.path.join(bp_dir, fn))
    if not bp_candidates:
        missing.append(f"Blueprint matching ({seg_norm or 'seg_*'}, {km_norm}) in docs/studio/blueprints/")
    else:
        best_issues = None
        for bp_path in bp_candidates:
            iss = _validate_blueprint_file(bp_path, require_rev6=is_rev6)
            if not iss:
                best_issues = []
                break
            if best_issues is None or len(iss) < len(best_issues):
                best_issues = iss
        if best_issues:
            missing.append(f"Blueprint incomplete ({'; '.join(best_issues)})")

    # (b) Real Street View directory in _staging/geo/streetview_* (>= 25 valid images >= 800x500 px)
    geo_dir = os.path.join(REPO_ROOT, "_staging", "geo")
    sv_dirs = []
    if os.path.isdir(geo_dir):
        for entry in sorted(os.listdir(geo_dir)):
            full = os.path.join(geo_dir, entry)
            el = entry.lower()
            if not os.path.isdir(full) or not el.startswith("streetview"):
                continue
            if km_norm not in el:
                continue
            if seg_norm is not None and seg_norm != "seg_01":
                if seg_norm not in el and seg_norm.replace("_", "") not in el:
                    continue
            sv_dirs.append(full)
    if not sv_dirs:
        missing.append(f"Street View directory matching _staging/geo/streetview_*{km_norm}*")
    else:
        is_legacy_seg01_km01 = (seg_norm in (None, "seg_01")) and (km_norm == "km01")
        best_valid = -1
        best_total = 0
        for sd in sv_dirs:
            total_imgs = 0
            valid_imgs = 0
            for fn in os.listdir(sd):
                if not fn.lower().endswith((".png", ".jpg", ".jpeg")):
                    continue
                total_imgs += 1
                dims = _read_image_size(os.path.join(sd, fn))
                if dims is None:
                    continue
                w, h = dims
                if (w >= MIN_STREETVIEW_W and h >= MIN_STREETVIEW_H) or (
                    is_legacy_seg01_km01 and w >= 720 and h >= 720
                ):
                    valid_imgs += 1
            if valid_imgs > best_valid:
                best_valid = valid_imgs
                best_total = total_imgs
        if best_valid < MIN_STREETVIEW_IMAGES:
            missing.append(
                f"Street View captures too few/small ({best_valid} valid >=800x500 of {best_total} total; "
                f"need >= {MIN_STREETVIEW_IMAGES} real captures)"
            )

    # (c) DEM/OSM geo JSON & satellite imagery (Rev 5.2 for seg_01; Rev 6.0 for seg_02+)
    geo_jsons = []
    if os.path.isdir(geo_dir):
        for fn in sorted(os.listdir(geo_dir)):
            fl = fn.lower()
            if not fl.endswith(".json"):
                continue
            if is_rev6:
                is_real_geo = fl.endswith("_real_geo.json")
                is_scouting = "scouting" in fl
                if not (is_real_geo or is_scouting):
                    continue
                if is_real_geo and seg_norm is not None:
                    if seg_norm not in fl and seg_norm.replace("_", "") not in fl:
                        continue
                elif is_scouting and not _name_matches_optional_seg(fl, seg_num):
                    continue
            else:
                if not fl.endswith("_real_geo.json"):
                    continue
                if seg_norm is not None and seg_norm not in fl and seg_norm.replace("_", "") not in fl:
                    continue
            full = os.path.join(geo_dir, fn)
            if os.path.isfile(full) and os.path.getsize(full) >= 1024:
                geo_jsons.append(full)

    if not geo_jsons:
        if is_rev6:
            missing.append(
                f"Enriched geo JSON (_staging/geo/{seg_norm}*_real_geo.json or *scouting*.json)"
            )
        else:
            missing.append(f"DEM/OSM real geo JSON (_staging/geo/{seg_norm or '*'}*_real_geo.json)")
    elif is_rev6:
        rev6_geo_ok = False
        best_missing_keys = None
        for gfp in geo_jsons:
            ok_geo, mkeys = _has_non_empty_rev6_geo_keys(gfp)
            if ok_geo:
                rev6_geo_ok = True
                break
            if best_missing_keys is None or len(mkeys) < len(best_missing_keys):
                best_missing_keys = mkeys
        if not rev6_geo_ok:
            missing.append(
                "Enriched geo JSON missing non-empty keys: "
                + ", ".join(best_missing_keys or ["side_roads_full", "building_footprints"])
            )

    sat_dir = os.path.join(geo_dir, "satellite")
    if is_rev6:
        z18_found = False
        metric_found = False
        if os.path.isdir(sat_dir):
            for fn in os.listdir(sat_dir):
                fl = fn.lower()
                fp = os.path.join(sat_dir, fn)
                if not os.path.isfile(fp) or os.path.getsize(fp) < 4096:
                    continue
                if (
                    "z18" in fl
                    and fl.endswith((".jpg", ".jpeg", ".png"))
                    and _name_matches_optional_seg(fl, seg_num)
                ):
                    z18_found = True
                if (
                    fl.startswith("metric_")
                    and fl.endswith(".png")
                    and km_norm in fl
                    and _name_matches_optional_seg(fl, seg_num)
                ):
                    metric_found = True
        if not z18_found:
            missing.append("Esri z18 satellite imagery in _staging/geo/satellite/*z18*.{jpg,jpeg,png}")
        if not metric_found:
            missing.append(
                f"Orthophoto Metric Overlay in _staging/geo/satellite/metric_*{km_norm}*.png"
            )
    else:
        z17_found = False
        if os.path.isdir(sat_dir):
            for fn in os.listdir(sat_dir):
                fl = fn.lower()
                if "z17" in fl and fl.endswith((".jpg", ".jpeg", ".png")):
                    if os.path.getsize(os.path.join(sat_dir, fn)) >= 4096:
                        z17_found = True
                        break
        if not z17_found:
            missing.append("Esri z17 satellite imagery in _staging/geo/satellite/*z17*.{jpg,png}")

    if missing:
        if is_rev6:
            return (
                "deny",
                f"Blocked by Stage A Field Survey Gate (ADR-0008 Rev 6.0): cannot write/edit '{rel}' before "
                "completing Stage A real-world reconnaissance & Blueprint. Missing/invalid: "
                + " | ".join(missing)
                + ". Complete real Mapillary Street View (>=25-30+ photos >=800x500 covering both Left/Right flanks "
                "& Fishbone side roads), z18 satellite + Orthophoto Metric Overlay (metric_*.png) + enriched OSM/DEM "
                "(side_roads_full & building_footprints), and Blueprint (Fishbone + Vertical Profile Lock) first.",
            )
        return (
            "deny",
            f"Blocked by Stage A Field Survey Gate (ADR-0008 Rev 5.2): cannot write/edit '{rel}' before "
            "completing Stage A real-world reconnaissance & Blueprint. Missing/invalid: "
            + " | ".join(missing)
            + ". Complete real Mapillary Street View (>=25-30+ photos >=800x500 covering both Left/Right flanks "
            "& opposite direction where occluded), z17 satellite + DEM, and Blueprint first.",
        )
    return None


def _check_file_write(args: dict):
    path_str = str(args.get("Path") or "")
    rel = _rel_in_repo(path_str)
    if rel is None:
        return None
    lower = rel.lower()

    # Signing Secret Gate (protect commercial App Store & Google Play credentials)
    if any(lower.endswith(ext) for ext in FORBIDDEN_SECRET_EXTS):
        return (
            "deny",
            f"Blocked by Commercial Secret Gate: never write signing credentials ('{rel}') inside the repository.",
        )

    # Asset-Only DLC Gate
    if lower.startswith("assets/packs/"):
        if any(lower.endswith(ext) for ext in FORBIDDEN_DLC_EXTS):
            return (
                "deny",
                f"Blocked by Asset-Only DLC Gate: '{rel}' cannot contain code, shader, script, "
                "or binary files inside assets/packs/. Keep all scripts in the Base IPA/APK.",
            )

    # Stage A Field Survey Gate (blocks map PBR/3D/corridor scripts before real-world survey + Blueprint)
    stage_a_verdict = _check_map_stage_a_prereqs(rel)
    if stage_a_verdict is not None:
        return stage_a_verdict

    # 0-Emoji Gate on text writes inside the repo
    should_check_emoji = lower.endswith(EMOJI_CHECK_EXTS) or (
        lower.startswith(("tools/ci/", ".agents/", "tools/studio/"))
        and lower.endswith(".py")
    )
    if not should_check_emoji:
        return None

    chunks = []
    if "Content" in args and args["Content"] is not None:
        chunks.append(str(args["Content"]))
    if "Replacement" in args and args["Replacement"] is not None:
        chunks.append(str(args["Replacement"]))
    edits = args.get("Edits")
    if isinstance(edits, list):
        for item in edits:
            if isinstance(item, dict) and item.get("Replacement") is not None:
                chunks.append(str(item["Replacement"]))

    for text in chunks:
        found = EMOJI_RE.findall(text)
        if found:
            codes = ", ".join(sorted({f"U+{ord(c):04X}" for c in found})[:8])
            return (
                "deny",
                f"Blocked by 0-Emoji Gate: forbidden glyph(s) [{codes}] in write to '{rel}'. "
                "Use plain ASCII/Vietnamese text or ui/VectorIconDrawer.gd icons instead.",
            )
    return None


def main() -> int:
    try:
        raw = sys.stdin.read()
        payload = json.loads(raw) if raw.strip() else {}
    except Exception:
        return _emit("allow")

    tc = payload.get("toolCall")
    if not isinstance(tc, dict):
        return _emit("allow")
    tool_name = str(tc.get("name") or "")
    args = tc.get("args")
    if not isinstance(args, dict):
        args = {}

    if tool_name.startswith("cortex_step_type_"):
        tool_name = tool_name[len("cortex_step_type_") :]

    verdict = None
    if tool_name in ("call_mcp_tool", "execute_blender_code"):
        verdict = _check_blender(tool_name, args)
    elif tool_name == "run_command":
        verdict = _check_run_command(args)
    elif tool_name in ("write_file", "edit_file"):
        verdict = _check_file_write(args)

    if verdict is not None:
        return _emit(verdict[0], verdict[1])
    return _emit("allow")


if __name__ == "__main__":
    raise SystemExit(main())
