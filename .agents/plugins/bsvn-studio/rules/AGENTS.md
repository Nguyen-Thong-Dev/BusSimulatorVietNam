# Bus Simulator Viet Nam Studio Plugin (Active)

Dedicated independent workspace: **`C:\BusSimulatorVietNam`** (Godot `4.7.2`, 100% Mobile-Only — Metal iOS & Vulkan/GLES3 Android). Ignore discontinued or unrelated game folders.

- **SSOT:** Follow `AGENTS.md` for workspace governance, **`core/GameConstants.gd`** for `MAP_STANDARD_REV` (`ADR-0008 Rev 6.6`) and all numeric mobile/render/QA budgets, and **`docs/studio/MAP_PRODUCTION_STANDARD.md`** for real-world map rules.
- **Tier-1 Fast-Boot (`ADR-0007`):** Read `docs/studio/{PROJECT_STATE,ARCHITECTURE_MAP,MAP_PRODUCTION_STANDARD}.md` first; load Tier-2 ops/contracts on demand. Load skill `vietnam-map-production` before any `v0.2.x` map km task.
- **Sharded Waves & Blender Lock:** Freeze contracts first, fan out disjoint parallel workers (`model="inherit"`), then integrate Thin Facades and audit `git diff`. Only `art-blender-lead` holds the Blender MCP lock (never `bpy.ops.wm.read_factory_settings()`).
- **4-Pillar Read-Only QA Veto (`ADR-0004`/`ADR-0005 Rev 2`):** Never mark a version `DONE` or tag `vX.Y.Z` without unanimous sign-off from `qa-code-auditor`, `qa-gameplay-tester`, `qa-scenario-playtester`, and `qa-visual-world-inspector`, including Live Mobile PNG inspection via `read_file` by QA and Producer.
- **Anti-Hang, 0-Emoji & DLC (`ADR-0002`/`ADR-0003`):** Invoke Godot only via `tools/ci/run_godot_guarded.ps1` (`-ProjectPath`, `-TimeoutSec`, `-GodotArgs @(...)`, `NotificationTimeoutSeconds`) + `480s` Watchdog on subagent dispatches. Enforce 0-Emoji and keep `assets/packs/` strictly asset-only while Base stays offline playable.
