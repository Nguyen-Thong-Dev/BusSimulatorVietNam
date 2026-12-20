# ADR-0003: 3-Tier Anti-Hang Guard & Watchdog Self-Rescue Architecture

- **Date:** 2026-12-20
- **Status:** Accepted

## Context
Long-running headless Godot suites, PowerShell stdin prompts, or stalled subagent child processes can silently wedge autonomous sprint execution.

## Decision
Enforce a permanent 3-tier anti-hang architecture from day one:
1. **Tier 1 (Fail-Fast Wrapper & PreToolUse Hook):** `tools/ci/run_godot_guarded.ps1` has zero `Mandatory=$true` stdin prompts, auto-defaults `-ProjectPath` to repo root, exits `2` in `< 1s` on missing `-GodotArgs`, enforces `-TimeoutSec`, and catches Godot script/crash/Vulkan errors. `.agents/plugins/bsvn-studio/hooks/pre_tool_guard.py` mechanically denies bare Godot invocations, malformed `run_godot_guarded.ps1` calls, interactive stdin commands (`Read-Host`, `pause`, `cmd /k`, `choice`), and heavy commands missing `NotificationTimeoutSeconds` (`1`-`900`).
2. **Tier 2 (Producer Watchdog & Surgical Rescue):** Producer arms `schedule(DurationSeconds=480, TimerCondition="any")` on every Wave or QA dispatch. On timeout, Producer inspects `transcript.jsonl`, child PIDs, and task logs, surgically killing hung child PIDs first before replacing wedged workers.
3. **Tier 3 (Universal Agent Discipline):** All 9 studio agents enforce `NotificationTimeoutSeconds` (`120`-`300`) and self-terminate hung tasks via `manage_task(Action="kill")`.
