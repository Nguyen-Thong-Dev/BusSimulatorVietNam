# ADR-0007: Domain-Modular Architecture, Sharded Multi-Subagent Waves, 3-Tier DLC Triggers & Living 2-Tier Context

- **Date:** 2026-12-24
- **Status:** Accepted
- **Supersedes / Extends:** Extends `ADR-0001`, `ADR-0002`, `ADR-0003`, `ADR-0005`, `ADR-0006`

---

## Context
At `v0.1.16`, Bus Simulator Viet Nam has validated its core heavy-coach physics, AgX graphics, and commercial BUSSID-grade UI/UX (`39.38 MB` SideStore `.ipa`, `17.92 MB` exported `assets/`). However, preparing for long-term commercial growth (mixed VN traffic, BOT tolls, passenger economy, multiple sleeper/VIP coaches, North-South Vietnam highway routes, and App Store + Google Play distribution) exposed 4 scaling bottlenecks:
1. Seven GDScript monoliths (`RoadBuilder.gd` 4,016 lines, `DrivingHUD.gd` 3,603 lines, `MainMenu.gd` 2,950 lines, `VehiclePhysics.gd` 1,958 lines, `SettingsModal.gd` 1,914 lines, `BusController.gd` 1,682 lines, `BootSplash.gd` 1,507 lines) prevent multiple subagents from working in parallel within a department and increase regression blast radius.
2. Core context files (`TECH_CONTRACTS.md` 69.6 KB, `SPRINT_BOARD.md` 53.6 KB) already exceed the `46 KB` single-read limit, causing context truncation and drift (`GDD.md` & `dlc_manifest.json` lagged behind `v0.1.16`).
3. `core/DLCManager.gd` is still a 14-line stub with no `.pck` builder or automated size warning tiers before hitting the `150 MB` mobile ceiling, while `assets/models/buses/staging/` stores `71.94 MB` (`58.8 MB` QA renders) inside `assets/`.
4. Adding new buses, routes, traffic vehicles, or languages still touches multiple core scripts and monolithic `test_wave*.gd` files.

---

## Decision

### 1. Two-Stage Rollout (Zero Regression Risk)
- **Stage 1 (Studio Governance & CI Foundation, on `v0.1.16`):** Upgrade rules, sharded-wave orchestration, 2-tier living context, target architecture blueprint, `ROADMAP.md`, and automated CI guards (`static_audit.py`, `wave_dispatch.py`, `session_start.py`, global skill `bus-sim-vn-context`).
- **Stage 2 (Dedicated Architecture Milestone `v0.1.17`, before `v0.2.0`):** Refactor the 7 monoliths into Domain-Modular submodules behind Thin Facades, introduce 100% Data-Driven Content Registries, implement real `DLCManager` + `tools/pipeline/build_dlc_packs.py`, relocate `staging/` archive out of `assets/`, tier the regression test suite by domain, and pass full 3-Pillar Read-Only QA (`ADR-0004` + `ADR-0005`).

### 2. Domain-Modular + Thin Facade Architecture & GDScript Line Ceilings
- Keep top-level entry scripts (`BusController.gd`, `DrivingHUD.gd`, `RoadBuilder.gd`, `MainMenu.gd`, `SettingsModal.gd`, `VehiclePhysics.gd`, `BootSplash.gd`) as **Thin Facades (`< 400` lines)** preserving existing scene paths and test compatibility.
- Move feature implementations into focused domain subfolders: `gameplay/vehicle/`, `world/road/`, `world/traffic/`, `world/economy/`, `ui/hud/`, `ui/menu/`, `ui/settings/`, `core/dlc/`, `core/registry/`, `scenes/boot/`.
- **GDScript Size Ceiling (Enforced in `static_audit.py`):** Soft target `<= 500` lines, hard cap `<= 800` lines for all new and refactored scripts. The 7 existing `v0.1.16` monoliths are explicitly grandfathered with a sunset deadline of `v0.1.17`.

### 3. Sharded 3-Phase Parallel Wave Orchestration (Up to 12 Subagents)
- Keep the permanent 6 production departments + 3 read-only QA pillars, while enabling **dynamic horizontal sharding within the same department** (multiple concurrent subagents of the same `type_name`, each with a distinct `Role` and strictly disjoint file/subfolder Write Whitelist).
- **3-Phase Wave Pattern:**
  - `Phase 0 (Contract Freeze)`: Producer + `eng-platform-devops` lock contracts/schemas first.
  - `Phase 1 (Parallel Shard Fan-Out)`: Dispatch up to **12 concurrent workers** (`model="inherit"` by default) via `invoke_subagent` or `tools/studio/workflows/wave_dispatch.py`. Single **Blender MCP lock** remains strictly exclusive (`<= 1` Blender holder; non-Blender art tasks may run in parallel).
  - `Phase 2 (Thin Integration Glue & Post-Wave Whitelist Audit)`: Wire submodules into Thin Facades, verify `git diff --name-only` strictly matches declared Write Whitelists, and run `static_audit.py` before QA.

### 4. Three-Tier Mobile Size Triggers & Content-Granular Asset-Only `.pck` DLC
- **Automated Base Package Traffic Light (CI + `static_audit.py` + `session_start.py`):**
  - **GREEN (`< 100 MB` estimated base `.ipa`/`.apk`):** Normal development.
  - **AMBER (`100 - 124 MB`):** Early warning; plan `.pck` split for upcoming routes/coaches.
  - **RED (`125 - 149 MB`):** Mandatory offload of optional content into Asset-Only `.pck` before adding more base assets.
  - **HARD FAIL (`>= 150 MB`):** CI blocks build (`ADR-0002`).
- **Base Offline Guarantee:** Base package always ships 100% offline-playable core (all code/shaders/UI + starter coach `vn_bluesky_45` + starter route `rt00_test_corridor` + core traffic).
- **Content-Granular DLC Packs (`v0.1.17` foundation -> `v0.4.0+` rollout):** Each major expansion route (`rt01+`), expansion coach fleet pack, and optional HD audio/skin pack ships as an independent Asset-Only `.pck` (`64 KiB` streaming download, `1 MiB` chunked SHA-256 verification, atomic rename, zero code/shaders/binaries). Hosted on GitHub Releases/CDN in Stage A and mapped cleanly to Apple ODR / Google Play Asset Delivery / CDN in Stage B.

### 5. Two-Tier Living Context System (`< 40 KB/file`) & CI Freshness Gate
- **Tier 1 (Fast Boot `< 15 KB/file`):** `docs/studio/PROJECT_STATE.md` and `docs/studio/ARCHITECTURE_MAP.md`, auto-surfaced by `session_start.py` and global skill `bus-sim-vn-context`.
- **Tier 2 (Sharded Deep Contracts `< 35 KB/file`):** `docs/studio/TECH_CONTRACTS.md` becomes a concise master index pointing to `docs/studio/contracts/{core_events,vehicle_physics,world_routes,ui_av,dlc_store}.md`. Historical `Done` records live in `docs/studio/ARCHIVE/CHANGELOG_v0.1.md`, keeping `SPRINT_BOARD.md` lean.
- **Mechanical Context Freshness Gate (`static_audit.py` + `release-gate-qa`):** Fails CI if `PROJECT_STATE.md`, `ROADMAP.md`, or `dlc_manifest.json` disagree with `project.godot` version, if any active SSOT doc exceeds `40 KB`, or if `core/Localization.gd` has missing VI/EN key parity.

### 6. Data-Driven Content Registry, Asset Staging Hygiene & Domain-Tiered Regression Tests
- **Content Registry (`v0.1.17`):** Buses, routes, traffic vehicles, props, and localization packs register via JSON manifests / data catalogs so adding new content requires zero edits to `BootSplash`, `MainMenu`, `RoadBuilder`, or `static_audit.py`.
- **Asset Staging Hygiene:** Raw Blender work-in-progress exports and QA render PNG dumps (`assets/models/buses/staging/`, currently `71.94 MB`) must not accumulate inside `assets/`; relocate out of `assets/` in `v0.1.17` and store future render audits outside Git (scratch/artifact dir).
- **Domain-Tiered Regression Suites (`v0.1.17+`):** Organize automated tests into fast Core Smoke (`< 60s` per commit) plus focused Domain Suites (`vehicle`, `world_traffic`, `ui_hud`, `dlc_save`) instead of accumulating unbounded monolithic `test_wave*.gd` files.
