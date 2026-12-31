---
name: sprint-wave
description: >-
  Orchestrates a version sprint or Sharded 3-Phase Parallel Wave across the 6
  production departments (horizontally sharded up to 12 concurrent subagents) of
  Bus Simulator Viet Nam Studio with strictly disjoint Write Whitelists, post-wave
  git-diff whitelist auditing, and frozen contracts. Use when planning or executing
  multi-file features, modular refactors, or bug-fix waves.
---

# Sprint & Sharded 3-Phase Parallel Wave Orchestration SOP (`ADR-0007` + `ADR-0008 Rev 6.6`)

Run this SOP as **Executive Producer & Chief Architect** to split large tasks across up to **12 concurrent subagents** cleanly, fast, and conflict-free.

## Phase 0: Contract Freeze & Module Partitioning (Before Any Worker Edits)
1. Verify alignment with `ADR-0001` (Core-First), `ADR-0007` (Domain-Modular Thin Facades `<= 400` L incl. `scenes/Main.gd <= GameConstants.MAIN_FACADE_MAX_LINES`, submodules `<= 500` soft / `<= 800` hard lines), `core/GameConstants.gd` (sole numeric SSOT for `MAP_STANDARD_REV` and mobile budgets), and `docs/studio/MAP_PRODUCTION_STANDARD.md`, then update `docs/studio/SPRINT_BOARD.md`.
2. Update the relevant domain contract under `docs/studio/contracts/*.md` (and `core/EventBus.gd` / `core/GameConstants.gd` via `eng-platform-devops`) **BEFORE** launching parallel workers.
3. If introducing a major architectural rule, add an ADR in `docs/studio/DECISIONS/NNNN-title.md` and update `docs/studio/DECISIONS/README.md`.
4. If new 3D bus/interior/prop/traffic GLBs are required, run `art-blender-lead` **first** (or in a dedicated non-overlapping asset step) so engineers bind to verified GLBs, pivots, sockets, and UV templates. Only **1** worker may hold the Blender MCP lock at a time.

## Phase 1: Horizontal Sharding Fan-Out (Up to 12 Parallel Subagents)
1. Consult `docs/studio/STUDIO_CHARTER.md` and `docs/studio/ARCHITECTURE_MAP.md` for domain subfolder ownership.
2. **Horizontal Department Sharding:** When a department owns multiple independent modules or features (e.g., `ui/hud/HudMiniMap2D.gd` + `ui/menu/GarageCustomizeDrawer.gd` + `ui/settings/SettingsTabAudio.gd`, or `world/traffic/MotorbikeAI.gd` + `world/economy/BotTollGate.gd`), spawn **multiple parallel subagents sharing that department `type_name`** with distinct `Role` titles (`UX HUD MiniMap Specialist`, `UX Garage Drawer Specialist`, etc.) and **strictly disjoint file/subfolder Write Whitelists**.
3. Default model for every production & QA subagent is `model="inherit"` for uniform engineering quality.
4. Verify the **pairwise intersection of every worker's Write Whitelist is empty**. Zero files may be writable by two concurrent workers.
5. **Mandatory Worker Brief & Handoff Format:** Every worker brief must specify:
   - Exact Write Whitelist (and explicit "do not touch" Thin Facade / neighbor files).
   - Target line-count budget (`<= 500` soft / `<= 800` hard lines for new/refactored `.gd` files).
   - Relevant `core/GameConstants.gd`, `docs/studio/contracts/*.md`, `docs/studio/MAP_PRODUCTION_STANDARD.md`, and `BUG_LEDGER.md` invariants.
   - Required structured handoff: `status`, `files_changed` (must be subset of Write Whitelist), `line_counts`, `checks_run`, `summary`, `notes_or_blockers`.
6. **Dispatch & Watchdog (`ADR-0003`):**
   - For repeatable/large sharded waves (3-12 workers): prefer `tools/studio/workflows/wave_dispatch.py` via `run_workflow` (automatically enforces disjoint Write Whitelists, Single Blender MCP lock, AND runs post-wave `git diff --name-only` Whitelist Verification).
   - For adaptive waves: invoke department subagents in parallel via `invoke_subagent` (do NOT poll; wait for reactive wakeup) and **immediately arm a one-shot `schedule` Watchdog (`DurationSeconds: 480`, `TimerCondition: "any"`)**.
   - **8-Minute Hang Rescue Protocol:** Inspect `transcript.jsonl` + running child PIDs (`Godot*.exe`, `powershell.exe`, `python.exe`); kill only stuck child PIDs first (`Stop-Process -Id <PID> -Force`), or kill & replace only a wedged worker after checking `git status` / `git diff`, then re-arm a fresh `480s` Watchdog.
   - Every subagent executing `run_godot_guarded.ps1` or heavy build/pack/audio scripts MUST pass `NotificationTimeoutSeconds` (`120`-`300`).

## Phase 2: Thin Facade Integration, Post-Wave Whitelist Audit & Exit
1. **Post-Wave Whitelist Audit:** Inspect `git status --short` and `git diff --name-only` against the union of Wave Write Whitelists. Immediately revert or reconcile any unauthorized out-of-scope edits before integration.
2. **Thin Facade Integration Glue:** Wire the newly completed parallel submodules into the Thin Facades (`Main.gd`, `BusController.gd`, `DrivingHUD.gd`, `RoadBuilder.gd`, `MainMenu.gd`, `SettingsModal.gd`, `VehiclePhysics.gd`, `BootSplash.gd`, `CameraRig.gd`, keeping each Facade `< 400` L) in a single focused integration pass.
3. Run `python -B tools/ci/static_audit.py` (verifies 0-Emoji, 3-Tier Size Traffic Light, GDScript 400/500/800 line caps, Context Freshness, Rule Consistency, VI/EN parity) and guarded Godot tests via `tools/ci/run_tests.py --shard` / `tools/ci/run_godot_guarded.ps1` (`-ProjectPath`, `-TimeoutSec`, `-GodotArgs @(...)`, `NotificationTimeoutSeconds`).
4. Route post-QA bug fixes back to the **exact owning department** via `send_message`.
5. Move completed tickets on `docs/studio/SPRINT_BOARD.md` to `In QA` and hand off to `release-gate-qa`.
