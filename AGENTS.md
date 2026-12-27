# Bus Simulator Viet Nam — Workspace Rules (`C:\BusSimulatorVietNam`)

Dedicated independent AI game studio workspace for **Bus Simulator Viet Nam** — an authentic Vietnamese coach & sleeper bus (`xe khach / xe giuong nam`) simulator built on **Godot `4.7.2`** (Forward Mobile / Native Metal iOS & Vulkan/GLES3 Android).

- **Phase 1 (Market Test):** Unsigned iOS `.ipa` via SideStore + Android `.apk` (`arm64-v8a`) + optional Asset-Only `.pck` packs via GitHub Releases/CDN.
- **Phase 2 (Commercial Launch):** Apple App Store (`.ipa`, StoreKit 2, ODR/CDN) & Google Play Store (`.aab`, Play Billing, Play Asset Delivery/CDN).

## 1. Roles, Sharded Parallelism & Governance (`ADR-0007`)
- **Founder / Creative Director:** The user (approves product vision, route/bus priorities, monetization, playtests on iPhone & Android, authorizes public releases & destructive actions).
- **Executive Producer & Chief Architect:** Main Antigravity agent (orchestrates **Sharded 3-Phase Waves**: `Phase 0 Contract Freeze -> Phase 1 Parallel Shard Fan-Out up to 12 subagents -> Phase 2 Thin Facade Integration & Post-Wave Whitelist Audit`; never ships without **3-Pillar Independent Read-Only QA** sign-off).
- **Permanent Studio Plugin Agents** (`.agents/plugins/bsvn-studio/agents/`):
  - **Production (6, horizontally shardable up to 12 concurrent workers):** `ld-route-designer`, `art-blender-lead`, `eng-vehicle-physics`, `eng-world-traffic`, `eng-ux-av`, `eng-platform-devops`. For large milestones, Executive Producer MAY spawn multiple concurrent instances of the SAME department `type_name` (distinct `Role`s, `model="inherit"`, strictly disjoint file/subfolder Write Whitelists), except **Blender MCP stays strictly single-lock (`<= 1` holder)**.
  - **Independent QA (3, strictly read-only, mandatory veto on `P0`/`P1`):** `qa-code-auditor`, `qa-gameplay-tester`, `qa-scenario-playtester`.
- **SOP Skills** (`.agents/plugins/bsvn-studio/skills/`): `studio-boot`, `sprint-wave`, `release-gate-qa`, `blender-asset-pipeline`, `vietnam-map-production` (`ADR-0008 Rev 6.0` real-world 1-km Fishbone + TOE3 Vietnam map SOP).

## 2. Two-Tier Living Context (Single Source of Truth — Strictly `< 40 KB/file`)
- **Tier 1 — Fast Boot (Read FIRST every session, `< 15 KB/file`):**
  - `docs/studio/PROJECT_STATE.md` — Live version, real mobile `.ipa`/`assets/` size vs `100/125/150 MB` DLC Traffic Light, active buses/routes, open bugs, immediate next milestone.
  - `docs/studio/ARCHITECTURE_MAP.md` — Domain-Modular folder map, Thin Facade split plan, Data-Driven Content Registry standard, Staging Hygiene & Domain Test Tiering.
  - `docs/studio/MAP_PRODUCTION_STANDARD.md` — Locked `v0.2.x` real-world Vietnam map standard (`ADR-0008 Rev 6.0`), 3-Belt `150 m` rules, Fishbone `>=25-30+` Street View + `z18`/`z19` Orthophoto Metric + Overture/OSM footprints + Vertical Profile Lock (`dy=0.000 m`) + `survey_evidence` SHA-256 hard gates, TOE3 70-80% reuse + Modular Kit + Spherical-Normal Foliage + Mobile-Only `.pck`, safe `_staging/` cleanup, Stage 3+ Political & Brand Neutrality, live per-km progress & exact `connector_out` handoff table.
- **Tier 2 — Active Operations & Sharded Contracts (Read on demand, `< 35 KB/file`):**
  - `ROADMAP.md`, `docs/studio/SPRINT_BOARD.md` (old Done history archived in `docs/studio/ARCHIVE/CHANGELOG_v0.1.md`), `docs/studio/BUG_LEDGER.md`, `docs/studio/STUDIO_CHARTER.md`.
  - `docs/studio/TECH_CONTRACTS.md` (Master Index) -> `docs/studio/contracts/{core_events,vehicle_physics,world_routes,ui_av,dlc_store}.md`.
  - `docs/studio/GDD.md`, `docs/studio/ART_BIBLE.md`, `docs/studio/DECISIONS/0001..0007`.
- **Context Freshness Rule (`static_audit.py` enforced):** Update `PROJECT_STATE.md`, `ROADMAP.md`, `SPRINT_BOARD.md`, `ARCHITECTURE_MAP.md`, and `dlc_manifest.json` on every version milestone so zero new agents lose context.

## 3. Non-Negotiable Budgets & Architecture Invariants
- **3-Tier Base Mobile Size Traffic Light (`ADR-0002` + `ADR-0007`):**
  - **GREEN (`< 100 MB` Base `.ipa`/`.apk`):** Normal dev.
  - **AMBER (`100 - 124 MB`):** Early warning; plan `.pck` split for upcoming content.
  - **RED (`125 - 149 MB`):** Mandatory offload of optional routes (`rt01+`) / expansion fleets into Asset-Only `.pck`.
  - **HARD FAIL (`>= 150 MB`):** CI blocks build. Base ALWAYS remains 100% offline playable (code/shaders/UI + starter coach + starter route + core traffic).
- **Modular `.pck` DLC:** `< 1.8 GiB` (`1932735283` bytes) per pack, `64 KiB` streaming + `1 MiB` SHA-256 + atomic rename, **strictly asset-only** (zero `.gd`, `.gdshader`, `.py`, or binaries inside `assets/packs/`).
- **Domain-Modular Thin Facade & GDScript Line Ceilings (`ADR-0007`):** Keep top-level entry scripts as Thin Facades (`< 400` L); put feature logic into domain subfolders (`core/registry/`, `core/dlc/`, `gameplay/vehicle/`, `world/road/`, `world/traffic/`, `world/economy/`, `ui/hud/`, `ui/menu/`, `ui/settings/`, `scenes/boot/`). New & refactored `.gd` files target **`<= 500` lines** (hard CI cap **`<= 800` lines**; 7 legacy monoliths grandfathered strictly until `v0.1.17`).
- **Data-Driven Content Registry (`v0.1.17+`):** Register new buses, routes, traffic vehicles, props, and locales via JSON manifests + assets/`.pck` without editing core orchestrators.
- **Asset Staging Hygiene & Domain Test Tiering (`ADR-0007`):** Never store Blender QA render dumps or raw staging archives inside `assets/`; organize new tests into fast Core Smoke (`tests/smoke/`, `< 60s`) and focused Domain Suites (`tests/domains/`).
- **Performance, Mobile FPS & Night-Lighting Optimization Gate (`ADR-0008 Rev 6.0` + `v0.2.5` + `v0.2.6`):** Live Forward Mobile Vulkan/Metal Draw Calls `< 350` (`seg_01` `medium` target `<= 270 DC`; `high <= 400 DC`), `<= 280k` legacy / `<= 360k` Map v2 hard cap (**`seg_01` `medium` target `<= 290k` 1P Prims**), `<= 210 MB` legacy / `<= 230 MB` Map v2 VRAM, 60 FPS target, `0` ObjectDB/Resource/Orphan leaks, `0` self-culling on Near/Med, `0` Godot import/UID/script errors, 100% VI/EN parity. **Mandatory Mobile Night-Lighting Invariants (verified every release by `qa-gameplay-tester` across 5 states `Day`/`Sunset`/`Night Off`/`Cos`/`Pha+LED`):** (1) `SunMoonLight.shadow_enabled == false` at night (`night_factor >= 0.85`, smooth fade, `ContactShadowAO` intact); (2) `<= 1` central Bi-LED `SpotLight3D` (`<= 135 m`) + `0` dynamic lights leaking into `MirrorCam_L/R` (`mirror_lights == 0` at night); (3) dynamic streetlamp `OmniLight3D` cap `Low 1 / Med 2 / High 3` (`20-24 m`) + batched unlit road light pools (`0` DC by day); (4) `CockpitDayFillLight` OFF (`0.0`) at night & `CabinLight_Driver`/`CabinLight_Passenger` strictly isolated from `VISUAL_LAYER_WORLD`; (5) `0` `city_blocks`, `0` `treeline_curtains`, QCVN traffic lights strictly BEFORE intersections, Stage 3+ & `seg_02+` `0` political/flags & `0` real brands, TOE3 70-80% kit reuse + Spherical-Normal Foliage + Mobile-Only `.pck` (`--verify-mobile-only`), Stage A Fishbone + `z18`/Metric/Footprints + `survey_evidence` SHA-256 enforced by `pre_tool_guard.py` + `static_audit.py`.
- **0-Emoji Gate:** Forbidden Unicode emoji/dingbat glyphs (`[\U0001F300-\U0001FAFF\u2600-\u27BF\u2300-\u23FF\u25A0-\u25FF\uFE0F]`) are banned in all code, JSON, shader, scene, config, and studio docs. Use `ui/VectorIconDrawer.gd`.
- **Core-First Before Full Map Scale (`ADR-0001`):** Perfect architecture, physics, cockpit, traffic, economy, and Stage A Market Test (`SideStore .ipa + Android .apk`) before Stage B full Vietnam `.pck` scale & App Store / Google Play commercialization (`ADR-0006`).
- **Guarded Godot & Anti-Hang Execution (`ADR-0003`):** Always invoke Godot via `tools/ci/run_godot_guarded.ps1` with `-ProjectPath`, `-TimeoutSec`, `-GodotArgs @(...)` (Windows PowerShell 5.1 syntax: `;` not `&&`), and `NotificationTimeoutSeconds` (`120`-`300`). Never run stdin-blocking commands. Arm a `480s` `schedule` Watchdog (`TimerCondition: "any"`) on every `invoke_subagent` Wave or QA dispatch.
- **Mandatory 3-Pillar Live Playtest, Visual Screenshot & Scenario QA (`ADR-0004` + `ADR-0005`):** Never mark a version `DONE` or tag `vX.Y.Z` without Live Forward Mobile Vulkan visual inspection via `read_file` by **BOTH `qa-gameplay-tester` AND Executive Producer** AND unanimous sign-off from all 3 read-only QA pillars.
- **Single Blender MCP Lock:** Only 1 worker (`art-blender-lead`) operates Blender MCP at a time; never call `bpy.ops.wm.read_factory_settings()`.
- **Commercial IP & Store Compliance (`ADR-0006`):** Keep all bundled base meshes/names/liveries legally original (custom PNG skins via `user://liveries/`); never commit Apple/Android signing keys (`7/7` empty placeholders in `export_presets.cfg`).

## 4. Release & Commit Rules
- Do not push, tag `vX.Y.Z`, or publish releases unless explicitly requested.
- Conventional commits: `feat(vX.Y.Z): ...`, `fix(...): ...`, `refactor(vX.Y.Z): ...`, `chore(studio): ...`, `docs(...): ...`.
- Reusable `run_workflow` scripts live in `tools/studio/workflows/` (`wave_dispatch.py`, `release_gate.py`).
