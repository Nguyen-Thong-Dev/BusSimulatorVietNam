---
name: studio-boot
description: >-
  Initializes a new Bus Simulator Viet Nam Studio session at C:\BusSimulatorVietNam.
  Use at the start of every new conversation or sprint to synchronize git state,
  active backlog, open bugs, and hard mobile budgets before assigning work to agents.
---

# Studio Session Boot SOP

Use this runbook whenever opening a fresh conversation or resuming work on `C:\BusSimulatorVietNam`.

## Steps

1. **Confirm Workspace & Repo Hygiene:**
   - Verify commands run against `C:\BusSimulatorVietNam`.
   - Run `git -C C:\BusSimulatorVietNam status --short` and `git -C C:\BusSimulatorVietNam log -n 5 --oneline`.
   - If the active workspace is not `C:\BusSimulatorVietNam`, remind the Founder to open it (`File -> Open Folder -> C:\BusSimulatorVietNam`) so `.agents/plugins/bsvn-studio/` and `AGENTS.md` auto-load.
2. **Load Single Source of Truth (SSOT) in Parallel:**
   - `C:\BusSimulatorVietNam\AGENTS.md`
   - `C:\BusSimulatorVietNam\docs\studio\SPRINT_BOARD.md`
   - `C:\BusSimulatorVietNam\docs\studio\BUG_LEDGER.md`
   - `C:\BusSimulatorVietNam\ROADMAP.md`
3. **Load Only Relevant Deep Docs (Progressive Disclosure):**
   - Contracts/signals/layers -> `docs/studio/TECH_CONTRACTS.md`
   - 3D buses/sleeper interiors/livery UV/PBR -> `docs/studio/ART_BIBLE.md`
   - Driving feel/routes/economy/monetization -> `docs/studio/GDD.md`
   - File ownership / RACI -> `docs/studio/STUDIO_CHARTER.md`
4. **Report Concise Readiness Brief (Vietnamese):**
   - Current branch, commit, version (`project.godot`), and working tree status.
   - Any open `P0`/`P1` items in `BUG_LEDGER.md`.
   - Active/next sprint focus from `SPRINT_BOARD.md`, ready to execute `/plan`, `/grill-me`, or `/goal`.
