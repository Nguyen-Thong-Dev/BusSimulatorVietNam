# Bus Simulator Viet Nam — Workspace Rules (`C:\BusSimulatorVietNam`)

Dedicated independent AI game studio workspace for **Bus Simulator Viet Nam** — an authentic Vietnamese coach & sleeper bus (`xe khach / xe giuong nam`) simulator built on **Godot `4.7.2`** (**100% Mobile-Only Runtime**: Metal iOS & Vulkan/GLES3 Android). Ignore discontinued or unrelated game folders.

- **Stage A (Market Test — `ADR-0001`/`ADR-0006`):** Perfect core architecture, physics, cockpit, real-world `rt01`, traffic AI, economy, and test builds via unsigned iOS `.ipa` (SideStore) + Android `.apk` (`arm64-v8a`) + optional Asset-Only Mobile-Only `.pck` DLC.
- **Stage B (Commercial Launch):** Apple App Store (`.ipa`, StoreKit 2) & Google Play Store (`.aab`, Play Billing) with modular Vietnam route packs (`rt02..rt04`).

## 1. Roles, Sharded Parallelism & Plugin (`ADR-0007`)
- **Founder:** Approves vision, priorities, monetization, device playtests, public releases, and destructive actions.
- **Executive Producer:** Orchestrates **Sharded 3-Phase Waves** (`Phase 0 Contract Freeze -> Phase 1 Parallel Shard Fan-Out up to 12 subagents, model="inherit", disjoint Write Whitelists -> Phase 2 Thin Facade Integration & Post-Wave git-diff Audit`). Never ships without unanimous 4-Pillar Read-Only QA sign-off.
- **Permanent Agents (`.agents/plugins/bsvn-studio/agents/`):**
  - **6 Production Departments (shardable):** `ld-route-designer`, `art-blender-lead`, `eng-vehicle-physics`, `eng-world-traffic`, `eng-ux-av`, `eng-platform-devops`. Concurrent instances of a department require distinct roles and disjoint Write Whitelists; **Blender MCP stays single-lock (`<= 1` holder, `art-blender-lead` only; never `bpy.ops.wm.read_factory_settings()`)**.
  - **4 Read-Only QA Pillars (`P0`/`P1` veto):** `qa-code-auditor`, `qa-gameplay-tester`, `qa-scenario-playtester`, `qa-visual-world-inspector`.
- **5 SOP Skills (`.agents/plugins/bsvn-studio/skills/`):** `studio-boot`, `sprint-wave`, `release-gate-qa`, `blender-asset-pipeline`, `vietnam-map-production`.

## 2. Two-Tier Living Context & Proactive Archival (`ADR-0007`)
- **Tier 1 — Fast Boot (Read FIRST, `< 15 KB/file`, proactive archive `> 14 KB`):**
  - `docs/studio/PROJECT_STATE.md` — Active version, Base size vs Traffic Light, shipped baseline, open P2s, next milestone.
  - `docs/studio/ARCHITECTURE_MAP.md` — Domain-Modular map, Thin Facades, Content Registry, Staging Hygiene, Test Tiering.
  - `docs/studio/MAP_PRODUCTION_STANDARD.md` — Authoritative `ADR-0008 Rev 6.6` real-world map standard, live progress roll-up, locked `connector_out` table.
- **Tier 2 — On-Demand (`< 35 KB/file`; proactive archive `BUG_LEDGER > 22 KB`, `SPRINT_BOARD > 30 KB`; hard `< 40 KB`):** `ROADMAP.md`, `SPRINT_BOARD.md`, `BUG_LEDGER.md`, `STUDIO_CHARTER.md`, `GDD.md`, `ART_BIBLE.md`, `DECISIONS/0001..0008`, `ARCHIVE/*`, and `TECH_CONTRACTS.md` -> `docs/studio/contracts/{core_events,vehicle_physics,world_routes,ui_av,dlc_store}.md`.
- **Context Freshness (`static_audit.py`):** Sync Tier-1 docs, `ROADMAP.md`, `SPRINT_BOARD.md`, and `dlc_manifest.json` on every milestone.

## 3. Non-Negotiable Budgets & Architecture Invariants
- **Single Sources of Truth (`ADR-0008 Rev 6.6`):**
  - **`core/GameConstants.gd`:** Sole numeric SSOT for `MAP_STANDARD_REV`, Draw Calls, 1P Prims, VRAM, shadow atlas/distance/blur, night-lighting caps, PBR normal bounds, QA raycast/audio thresholds, and Traffic LOD0 poly ranges. Never duplicate numeric render caps across rules/agents/skills.
  - **`docs/studio/MAP_PRODUCTION_STANDARD.md` + skill `vietnam-map-production`:** Sole SSOT for Stage A Fishbone/`survey_evidence` SHA-256 gates, 3-Belt scenery, mountain passes, PBR/foliage/shader/ground-snap/pole-wire rules, Hybrid 3D vehicles, and neutrality.
- **3-Tier Base Size Traffic Light (`ADR-0002`/`ADR-0007`):** `GREEN (< 100 MB)` | `AMBER (100-124 MB)` plan split | `RED (125-149 MB)` mandatory `.pck` offload | `HARD FAIL (>= 150 MB)` CI blocks build. Base ALWAYS stays 100% offline playable.
- **Asset-Only `.pck` DLC:** `< 1.8 GiB`/pack, `64 KiB` streaming + `1 MiB` SHA-256 + atomic rename, Mobile-Only (`--verify-mobile-only`), zero `.gd`/`.gdshader`/`.py`/binaries inside `assets/packs/`.
- **Thin Facades & Line Ceilings (`ADR-0007`):** Entry scripts stay Thin Facades (`< 400` L; `scenes/Main.gd <= 400` L locked via `GameConstants.MAIN_FACADE_MAX_LINES`, putting `v0.3.0+` Traffic/Economy in `scenes/main/`, `world/traffic/`, `world/economy/`). Submodules target `<= 500` soft / `<= 800` hard lines (`0` grandfathered monoliths).
- **Data-Driven Content Registry:** Register buses, routes, traffic, props, and locales via JSON (`data/*.json`, `data/world_catalogs/*.json`) + assets/`.pck`.
- **Staging Hygiene & Test Tiering:** Zero `.blend` drafts or QA renders inside `assets/`. Keep `_staging/` lean via `tools/studio/cleanup_staging.py` (warn `> 650 MB`; prune approved captures with `staging_archived: true`). Tier tests into `tests/smoke/` (`< 60s`), `tests/domains/`, and sharded CI (`tools/ci/run_tests.py --shard`).
- **0-Emoji Gate & Runtime Hygiene:** Ban `[\U0001F300-\U0001FAFF\u2600-\u27BF\u2300-\u23FF\u25A0-\u25FF\uFE0F]` across all code, JSON, shaders, scenes, configs, and docs (use `ui/VectorIconDrawer.gd`). Enforce `0` leaks, `0` Godot import/UID/script errors, `0` Near/Med self-culling, Zero-PC-Branch compliance outside `GameConstants.allow_dev_desktop_input()`, and 100% VI/EN parity.
- **Guarded Godot & Watchdog (`ADR-0003`):** Invoke Godot only via `tools/ci/run_godot_guarded.ps1` (`-ProjectPath`, `-TimeoutSec`, `-GodotArgs @(...)`, PowerShell 5.1 `;` chaining) with `NotificationTimeoutSeconds` (`120`-`300`), zero stdin prompts, and a `480s` `schedule` Watchdog (`TimerCondition: "any"`) on every `invoke_subagent` dispatch.
- **4-Pillar QA & Live Mobile Gate (`ADR-0004`/`ADR-0005 Rev 2`):** Never mark `DONE` or tag `vX.Y.Z` without unanimous 4-Pillar sign-off (full 4-pillar on map/art/shader/render/UI releases; optional `quick_visual_mode` only on pure backend/CI commits): Metal/GLES3 shader & package audit, 5-state FPS + VRAM soak + GLES3 smoke + 4-aspect UI + WASAPI/DSP audio, mobile-touch scenario + Cold-Start DLC Hot-Mount, 3D raycast + Street View 1:1 + dual-scale (`0.70`/`0.80`) close-ups + `seg_prev` regressions, and `read_file` PNG inspection by **both QA (`qa-visual-world-inspector` / `qa-gameplay-tester`) and Executive Producer**.
- **Commercial IP & Store Compliance (`ADR-0006`):** Original brand-free, politically neutral bundled assets (community PNG skins via `user://liveries/`); zero committed signing keys (`7/7` empty placeholders in `export_presets.cfg`).

## 4. Release & Commit Rules
- Do not push, tag `vX.Y.Z`, or publish releases unless requested by the Founder.
- Conventional commits (`feat(vX.Y.Z):`, `fix(...):`, `refactor(...):`, `chore(studio):`, `docs(...):`); reusable workflows in `tools/studio/workflows/{wave_dispatch,release_gate}.py`.
