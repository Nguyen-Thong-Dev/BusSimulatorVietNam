---
name: studio-boot
description: >-
  Initializes a new Bus Simulator Viet Nam Studio session at C:\BusSimulatorVietNam.
  Use at the start of every new conversation or sprint to synchronize git state,
  2-tier living context, mobile size budget, active backlog, and open bugs before
  assigning work to agents.
---

# Studio Session Boot SOP (`ADR-0007` 2-Tier Fast Boot)

Use this runbook whenever opening a fresh conversation or resuming work on `C:\BusSimulatorVietNam`.

## Steps

1. **Confirm Workspace & Repo Hygiene:**
   - Verify commands run against `C:\BusSimulatorVietNam`.
   - Run `git -C C:\BusSimulatorVietNam status --short` and `git -C C:\BusSimulatorVietNam log -n 5 --oneline`.
   - If the active workspace is not `C:\BusSimulatorVietNam`, remind the Founder to open it (`File -> Open Folder -> C:\BusSimulatorVietNam`) so `.agents/plugins/bsvn-studio/` and `AGENTS.md` auto-load.
2. **Load Tier-1 Fast-Boot Context in Parallel (`< 15 KB` each — Zero Truncation):**
   - `C:\BusSimulatorVietNam\docs\studio\PROJECT_STATE.md` (live version, `.ipa`/`assets/` MB vs `100/125/150 MB` traffic light, shipped features, debt, next priority)
   - `C:\BusSimulatorVietNam\docs\studio\ARCHITECTURE_MAP.md` (folder map, Thin Facade split plan, Content Registry & test tiers)
   - `C:\BusSimulatorVietNam\AGENTS.md`
   - `C:\BusSimulatorVietNam\docs\studio\SPRINT_BOARD.md`
   - `C:\BusSimulatorVietNam\docs\studio\BUG_LEDGER.md`
3. **Load Only Relevant Tier-2 Sharded Contracts (Progressive Disclosure, `< 35 KB` each):**
   - Contract index -> `docs/studio/TECH_CONTRACTS.md`
   - Autoloads/EventBus/ProfileState/Registry -> `docs/studio/contracts/core_events.md`
   - Coach GLB/PBR/Physics/Camera -> `docs/studio/contracts/vehicle_physics.md`
   - Routes/RoadBuilder/Shaders/Traffic -> `docs/studio/contracts/world_routes.md`
   - Renderer/AgX/Audio/BootSplash/Menu/HUD -> `docs/studio/contracts/ui_av.md`
   - 3-Tier Size Triggers/DLC `.pck`/Store -> `docs/studio/contracts/dlc_store.md`
   - Creative vision / art specs / ownership -> `GDD.md`, `ART_BIBLE.md`, `STUDIO_CHARTER.md`, `ROADMAP.md`, `DECISIONS/`
   - Historical `v0.0.0..v0.1.15` records -> `docs/studio/ARCHIVE/CHANGELOG_v0.1.md`
4. **Report Concise Readiness Brief (Vietnamese):**
   - Current branch, commit, version (`project.godot`), working tree status, and mobile size vs `100/125/150 MB` traffic light.
   - Any open `P0`/`P1` items in `BUG_LEDGER.md`.
   - Active/next sprint focus from `PROJECT_STATE.md` / `SPRINT_BOARD.md`, ready to execute `/plan`, `/grill-me`, or `/goal`.
