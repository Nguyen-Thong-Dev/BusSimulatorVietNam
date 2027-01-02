---
name: studio-boot
description: >-
  Initializes a new Bus Simulator Viet Nam Studio session at C:\BusSimulatorVietNam.
  Use at the start of every new conversation or sprint to synchronize git state,
  2-tier living context, mobile size budget, staging hygiene, active backlog, and
  open bugs before assigning work to agents.
---

# Studio Session Boot SOP (`ADR-0007` 2-Tier Fast Boot)

Use this runbook whenever opening a fresh conversation or resuming work on `C:\BusSimulatorVietNam`.

## Steps

1. **Confirm Workspace, Git State & Staging Hygiene:**
   - Verify commands run against `C:\BusSimulatorVietNam`.
   - Run `git -C C:\BusSimulatorVietNam status --short` and `git -C C:\BusSimulatorVietNam log -n 5 --oneline`.
   - Review the live disk telemetry injected by `session_start.py` (`base_assets`, `ipa`, `pck`, `world_vn` GLBs/traffic/PBRs/VRAM, `foliage_ao`, `rt01` km, `staging`) and check the `STAGING_WARN` indicator. If `_staging/` exceeds `650 MB`, suggest running `python tools/studio/cleanup_staging.py --dry-run` to prune approved archived captures (`staging_archived: true`).
   - If the active workspace is not `C:\BusSimulatorVietNam`, remind the Founder to open it (`File -> Open Folder -> C:\BusSimulatorVietNam`) so `.agents/plugins/bsvn-studio/` and `AGENTS.md` auto-load.
2. **Load Tier-1 Fast-Boot Context ONLY (3 Studio Docs + `AGENTS.md` if needed — `< 10 KB` target / `< 15 KB` cap):**
   - `C:\BusSimulatorVietNam\docs\studio\PROJECT_STATE.md` (active version, Base size vs `100/125/150 MB` Traffic Light, shipped baseline, open P2 summary, next milestone)
   - `C:\BusSimulatorVietNam\docs\studio\ARCHITECTURE_MAP.md` (domain folder map, Thin Facades, Content Registry, test tiers)
   - `C:\BusSimulatorVietNam\docs\studio\MAP_PRODUCTION_STANDARD.md` (`ADR-0008 Rev 6.6` map standard, live progress roll-up, locked `connector_out` handoff table)
   - Read `C:\BusSimulatorVietNam\AGENTS.md` only if not already present in active workspace context.
3. **Load Tier-2 Operational & Contract Files On Demand ONLY (DO NOT eagerly read all of them on boot!):**
   - Active backlog & bug details -> `docs/studio/SPRINT_BOARD.md`, `docs/studio/BUG_LEDGER.md`, `ROADMAP.md`
   - Sharded technical contracts -> `docs/studio/TECH_CONTRACTS.md` -> `docs/studio/contracts/{core_events,vehicle_physics,world_routes,ui_av,dlc_store}.md`
   - Numeric mobile/render/map budgets SSOT -> `core/GameConstants.gd`
   - Design, art & historical archives -> `GDD.md`, `ART_BIBLE.md`, `STUDIO_CHARTER.md`, `docs/studio/DECISIONS/*`, `docs/studio/ARCHIVE/*`
   - For ANY `v0.2.x` real-world map km task, load skill `vietnam-map-production`.
4. **Report Concise Readiness Brief (Vietnamese):**
   - Branch, commit, version (`project.godot`), working tree status, Base mobile size & `.pck` vs Traffic Light (`GREEN`/`AMBER`/`RED`), live World VN asset/VRAM telemetry from `session_start.py`, and `_staging/` cleanup suggestion if `> 650 MB`.
   - Open `P0`/`P1` status from `PROJECT_STATE.md`.
   - Next priority milestone ready to execute `/plan`, `/grill-me`, or `/goal`.
