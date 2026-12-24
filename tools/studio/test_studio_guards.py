#!/usr/bin/env python3
"""Automated self-test suite for Bus Simulator Viet Nam Studio guards (ADR-0003)."""

import json
import os
import subprocess
import sys

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
GUARD_PY = os.path.join(REPO_ROOT, ".agents", "plugins", "bsvn-studio", "hooks", "pre_tool_guard.py")
BOOT_PY = os.path.join(REPO_ROOT, ".agents", "plugins", "bsvn-studio", "hooks", "session_start.py")
WRAPPER_PS1 = os.path.join(REPO_ROOT, "tools", "ci", "run_godot_guarded.ps1")


def run_hook(payload: dict) -> dict:
    proc = subprocess.run(
        [sys.executable, GUARD_PY],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert proc.returncode == 0, f"Hook exited {proc.returncode}: {proc.stderr}"
    return json.loads(proc.stdout)


def main() -> int:
    passed = 0
    failed = 0

    def check(label: str, cond: bool, detail: str = "") -> None:
        nonlocal passed, failed
        if cond:
            passed += 1
            print(f"  [PASS] {label}")
        else:
            failed += 1
            print(f"  [FAIL] {label} :: {detail}")

    print("=== BUS SIMULATOR VIET NAM STUDIO GUARD SELF-TEST ===")

    # 1. SessionStart boot hook returns valid protojson
    boot = subprocess.run(
        [sys.executable, BOOT_PY],
        input=json.dumps({"workspacePaths": [REPO_ROOT]}),
        capture_output=True,
        text=True,
        timeout=15,
    )
    boot_json = json.loads(boot.stdout) if boot.returncode == 0 and boot.stdout.strip() else {}
    msg = boot_json.get("injectSteps", [{}])[0].get("systemMessage", {}).get("systemMessage", "")
    check("SessionStart hook active for Bus Simulator Viet Nam", "Bus Simulator Viet Nam Studio active" in msg, msg)
    check("SessionStart hook reports DLC_TIER traffic light", "DLC_TIER=" in msg, msg)
    check("SessionStart hook surfaces Tier-1 PROJECT_STATE.md", "PROJECT_STATE.md" in msg, msg)

    # 2. PreToolUse guard tests
    cases = [
        (
            "Deny Blender read_factory_settings",
            {"toolCall": {"name": "execute_blender_code", "args": {"code": "bpy.ops.wm.read_factory_settings()"}}},
            "deny",
        ),
        (
            "Deny bare Godot execution",
            {"toolCall": {"name": "run_command", "args": {"CommandLine": "Godot_v4.7.2-stable_win64_console.exe --headless"}}},
            "deny",
        ),
        (
            "Deny run_godot_guarded.ps1 missing -GodotArgs",
            {"toolCall": {"name": "run_command", "args": {"CommandLine": "& tools/ci/run_godot_guarded.ps1 -TimeoutSec 60", "NotificationTimeoutSeconds": 120}}},
            "deny",
        ),
        (
            "Deny run_godot_guarded.ps1 missing -TimeoutSec",
            {"toolCall": {"name": "run_command", "args": {"CommandLine": "& tools/ci/run_godot_guarded.ps1 -GodotArgs @('--version')", "NotificationTimeoutSeconds": 120}}},
            "deny",
        ),
        (
            "Deny run_godot_guarded.ps1 missing NotificationTimeoutSeconds",
            {"toolCall": {"name": "run_command", "args": {"CommandLine": "& tools/ci/run_godot_guarded.ps1 -TimeoutSec 60 -GodotArgs @('--version')"}}},
            "deny",
        ),
        (
            "Allow well-formed run_godot_guarded.ps1",
            {"toolCall": {"name": "run_command", "args": {"CommandLine": "& tools/ci/run_godot_guarded.ps1 -ProjectPath 'C:\\BusSimulatorVietNam' -TimeoutSec 60 -GodotArgs @('--version')", "NotificationTimeoutSeconds": 120}}},
            "allow",
        ),
        (
            "Deny interactive Read-Host",
            {"toolCall": {"name": "run_command", "args": {"CommandLine": "$x = Read-Host 'Name'"}}},
            "deny",
        ),
        (
            "Deny interactive standalone pause",
            {"toolCall": {"name": "run_command", "args": {"CommandLine": "pause"}}},
            "deny",
        ),
        (
            "Ask confirmation on destructive git reset --hard",
            {"toolCall": {"name": "run_command", "args": {"CommandLine": "git reset --hard HEAD~1"}}},
            "ask",
        ),
        (
            "Deny 0-Emoji write inside repo",
            {"toolCall": {"name": "write_file", "args": {"Path": os.path.join(REPO_ROOT, "core", "Test.gd"), "Content": "# \U0001F68C bus"}}},
            "deny",
        ),
        (
            "Deny script inside Asset-Only assets/packs/",
            {"toolCall": {"name": "write_file", "args": {"Path": os.path.join(REPO_ROOT, "assets", "packs", "pack_rt01", "hack.gd"), "Content": "extends Node"}}},
            "deny",
        ),
        (
            "Deny commercial signing secret (.keystore) inside repo",
            {"toolCall": {"name": "write_file", "args": {"Path": os.path.join(REPO_ROOT, "release.keystore"), "Content": "secret"}}},
            "deny",
        ),
        (
            "Allow clean GDScript write inside repo",
            {"toolCall": {"name": "write_file", "args": {"Path": os.path.join(REPO_ROOT, "gameplay", "BusController.gd"), "Content": "extends VehicleBody3D\n"}}},
            "allow",
        ),
    ]
    for label, payload, expected in cases:
        res = run_hook(payload)
        check(label, res.get("decision") == expected, f"got={res}")

    # 3. Wrapper fail-fast check (missing -GodotArgs -> exit 2 in < 3s)
    p_fail = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", WRAPPER_PS1, "-TimeoutSec", "15"],
        capture_output=True,
        text=True,
        timeout=15,
    )
    check("run_godot_guarded.ps1 missing -GodotArgs exits 2 immediately", p_fail.returncode == 2, f"rc={p_fail.returncode}")

    print(f"=== STUDIO GUARD SUMMARY: PASSED={passed} FAILED={failed} ===")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
