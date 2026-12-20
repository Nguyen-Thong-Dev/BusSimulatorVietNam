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

Output contract (Antigravity PreToolUse):
- Exit 0 and print strict camelCase JSON on stdout:
  {"decision": "allow"} | {"decision": "deny", "reason": "..."} | {"decision": "ask", "reason": "..."}
"""

import json
import os
import re
import sys


REPO_ROOT = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..", "..", "..")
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
