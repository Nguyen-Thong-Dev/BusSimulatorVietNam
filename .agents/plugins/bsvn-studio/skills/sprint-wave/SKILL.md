---
name: sprint-wave
description: >-
  Orchestrates a version sprint or parallel engineering Wave across the 6 production
  departments of Bus Simulator Viet Nam Studio with strictly disjoint Write Whitelists
  and frozen contracts. Use when planning or executing multi-file features or bug-fix waves.
---

# Sprint & Parallel Wave Orchestration SOP

Run this SOP as **Executive Producer & Chief Architect** to keep parallel agents synchronized and conflict-free.

## Phase 1: Contract Freeze (Before Any Worker Edits)
1. Identify the target version/sprint, verify alignment with **ADR-0001 (Core-First Sleeper Bus Foundation -> Market Test SideStore/APK -> Commercial Scale)**, and update `docs/studio/SPRINT_BOARD.md`.
2. If any `EventBus` signal, physics layer/mask, bus/route JSON schema, livery UV slot, or DLC/Store contract changes, update `docs/studio/TECH_CONTRACTS.md` (and `core/EventBus.gd` / `core/GameConstants.gd` via `eng-platform-devops`) **first**, before parallel workers start.
3. If the version introduces a major architectural decision, add a concise ADR in `docs/studio/DECISIONS/NNNN-title.md`.
4. If new 3D bus/interior/road/prop GLBs are required, run `art-blender-lead` **first** (or in its own non-overlapping asset phase) so downstream engineers bind to verified GLBs, pivots, wheel/door node names, and livery UV templates. Only **one** agent may hold the Blender MCP lock at a time.

## Phase 2: Disjoint Write Whitelist Partitioning
1. Consult `docs/studio/STUDIO_CHARTER.md` for default department ownership.
2. Assign up to **10 parallel workers** per Wave (split a heavy department along non-overlapping files if needed).
3. Verify the **pairwise intersection of every worker's Write Whitelist is empty**. Zero files may be writable by two concurrent workers.
4. Every worker brief must specify:
   - Exact Write Whitelist (and explicit "do not touch" neighbors).
   - Relevant `TECH_CONTRACTS.md` and `BUG_LEDGER.md` invariants.
   - Concrete acceptance checks and required handoff summary.

## Phase 3: Dispatch, Watchdog & Self-Rescue (`ADR-0003`)
- For adaptive waves (2-6 workers): invoke department subagents (`ld-route-designer`, `art-blender-lead`, `eng-vehicle-physics`, `eng-world-traffic`, `eng-ux-av`, `eng-platform-devops`) in parallel using `invoke_subagent` (do NOT poll; wait for reactive wakeup).
- For manifest-driven repeatable waves: execute `tools/studio/workflows/wave_dispatch.py` via `run_workflow` (automatically rejects overlapping Write Whitelists before spawning).
- **Mandatory Producer Watchdog Timer:** Immediately alongside every `invoke_subagent` wave dispatch, arm a one-shot `schedule` watchdog (`DurationSeconds: 480`, `TimerCondition: "any"`). If any subagent responds early, the timer cancels automatically at zero token cost.
- **8-Minute Hang Diagnosis & Surgical Rescue Protocol:**
  1. Inspect each active subagent's `transcript.jsonl`, running child processes (`powershell.exe`, `Godot*.exe`, `python.exe`), and task logs (`0 bytes` or stale `> 5 minutes`).
  2. If a child process is stuck (frozen Godot or stdin hang), kill **only** that child PID (`Stop-Process -Id <PID> -Force`) so the subagent recovers cleanly with its completed edits intact.
  3. If a subagent is wedged beyond recovery, terminate only that worker via `manage_subagents(Action="kill", ConversationIds=[...])`, inspect `git status` / `git diff`, dispatch a replacement worker scoped to remaining work, and arm a fresh `480s` Watchdog.
- **Mandatory Subagent Long-Command Timeout Rule:** Every subagent running `run_godot_guarded.ps1` or heavy build/pack/audio scripts MUST pass `NotificationTimeoutSeconds` (`120`-`300`).
- Route post-QA bug fixes back to the **exact owning department** via `send_message`.

## Phase 4: Wave Exit & Board Update
1. Run `python tools/ci/static_audit.py` and guarded tests via `tools/ci/run_godot_guarded.ps1` (`-ProjectPath`, `-TimeoutSec`, `-GodotArgs @(...)`, `NotificationTimeoutSeconds`).
2. Move completed tickets on `docs/studio/SPRINT_BOARD.md` to `In QA`.
3. Hand off to `release-gate-qa` before marking any version `DONE` or tagging `vX.Y.Z`.
