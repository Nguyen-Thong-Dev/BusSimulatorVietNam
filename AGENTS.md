# Bus Simulator Viet Nam — Workspace Rules (`C:\BusSimulatorVietNam`)

Dedicated independent AI game studio workspace for **Bus Simulator Viet Nam** — an authentic Vietnamese sleeper bus (`xe khach giuong nam`) simulator built on **Godot `4.7.2`** (Forward Mobile / Native Metal iOS & Vulkan/GLES3 Android).

- **Phase 1 (Market Test):** Unsigned iOS `.ipa` via SideStore + Android `.apk` (`arm64-v8a`) + optional Asset-Only `.pck` packs via GitHub Releases.
- **Phase 2 (Commercial Launch):** Apple App Store (`.ipa`, StoreKit 2) & Google Play Store (`.aab`, Play Billing, Play Asset Delivery / CDN).

## 1. Roles & Governance
- **Founder / Creative Director:** The user (approves product vision, route/bus priorities, monetization, playtests on iPhone & Android, authorizes public releases & destructive actions).
- **Executive Producer & Chief Architect:** Main Antigravity agent (plans sprints/waves, freezes `TECH_CONTRACTS.md` before parallel edits, enforces strictly disjoint Write Whitelists, routes surgical fixes, never ships without **3-Pillar Independent Read-Only QA** sign-off).
- **Permanent Studio Plugin Agents** (`.agents/plugins/bsvn-studio/agents/`):
  - **Production (6):** `ld-route-designer`, `art-blender-lead`, `eng-vehicle-physics`, `eng-world-traffic`, `eng-ux-av`, `eng-platform-devops` (scale up to 10 concurrent workers per Wave if needed, never overlapping a single file).
  - **Independent QA (3, strictly read-only, mandatory veto on `P0`/`P1`):** `qa-code-auditor`, `qa-gameplay-tester`, `qa-scenario-playtester`.
- **SOP Skills** (`.agents/plugins/bsvn-studio/skills/`): `studio-boot`, `sprint-wave`, `release-gate-qa`, `blender-asset-pipeline`.

## 2. Single Source of Truth (Read On Demand)
- `ROADMAP.md` — Master version registry (`v0.1.0` Core Driving -> Market Test SideStore/APK -> `v1.0.0+` Commercial App Store & Google Play) & Vietnamese highway route dossier.
- `docs/studio/STUDIO_CHARTER.md` — Full RACI & file-level Write Whitelist ownership matrix.
- `docs/studio/TECH_CONTRACTS.md` — Frozen autoloads, physics layers/masks, enums, `EventBus` signals, livery & DLC contracts.
- `docs/studio/GDD.md` — Core driving loop, sleeper bus fleet, Vietnam routes, traffic & passenger economy, commercial monetization guardrails.
- `docs/studio/ART_BIBLE.md` — PBR ranges, bus exterior/interior polygon & bone specs, BUSSID-style custom livery UV standard, foliage `alphaMode=MASK`, texture encoding.
- `docs/studio/SPRINT_BOARD.md` — Live Kanban (`Backlog`, `Ready`, `In Progress`, `In QA`, `Done`).
- `docs/studio/BUG_LEDGER.md` — Permanent regression registry of `P0/P1/P2` defects.
- `docs/studio/DECISIONS/` — Architecture Decision Records (`ADR-0001`..`ADR-0006`).

## 3. Non-Negotiable Budgets & Invariants
- **Base Mobile Package:** Base `.ipa` (SideStore / App Store) & `.apk` / `.aab` `< 150 MB` (target `60-120 MB`, CI hard-guard `< 160 MB`, cellular-friendly under 200 MB).
- **Modular `.pck` DLC:** `< 1.8 GiB` (`1932735283` bytes) per file, **strictly asset-only** (zero `.gd`, `.gdshader`, `.py`, or binaries inside `assets/packs/`).
- **Performance:** Live Forward Mobile Vulkan/Metal Draw Calls `< 350` (target `160-280`), 60 FPS target on iPhone & mid-range Android, `0` ObjectDB/orphan leaks, `0` Godot import/UID/script errors.
- **0-Emoji Gate:** Forbidden Unicode emoji/dingbat glyphs (`[\U0001F300-\U0001FAFF\u2600-\u27BF\u2300-\u23FF\u25A0-\u25FF\uFE0F]`) are banned in all code, JSON, shader, scene, config, and studio docs. Use vector icons (`ui/VectorIconDrawer.gd`).
- **Core-First Before Full Map Scale (`ADR-0001`):** Perfect heavy sleeper bus driving feel, cockpit, mirrors, steering/pedals, traffic AI, and 1 iconic Vietnamese test corridor (`Stage A: v0.1.0-v0.9.x`, Market Test via SideStore & APK) before scaling full North-South Vietnam highway DLCs and StoreKit/Play Billing commercialization (`Stage B: v1.0.0+`).
- **Guarded Godot & Anti-Hang Execution (`ADR-0003`):** Always invoke Godot via fail-fast `tools/ci/run_godot_guarded.ps1` with `-ProjectPath`, `-TimeoutSec`, and `-GodotArgs @(...)` (Windows PowerShell 5.1 syntax: `;` not `&&`). Never run stdin-blocking commands (`Read-Host`, standalone `pause`, `cmd /k`, `choice`). Always set `NotificationTimeoutSeconds` (`120`-`300`) on heavy/long `run_command` tasks, and arm a Producer `schedule` Watchdog (`DurationSeconds: 480`, `TimerCondition: "any"`) on every `invoke_subagent` Wave or QA dispatch.
- **Mandatory 3-Pillar Live Playtest, Visual Screenshot & Scenario QA (`ADR-0004` + `ADR-0005`):** Source audits and headless tests alone are **NEVER sufficient** to mark a version `DONE` or release `vX.Y.Z`. Every milestone affecting rendering, vehicles, cockpit/mirrors, lighting/weather, roads, traffic, audio, or UI/HUD MUST boot the real game in Live Forward Mobile Vulkan (`--rendering-driver vulkan --rendering-method mobile`), capture multi-angle `1280x720` (and `19.5:9` mobile aspect) screenshots with objective luminance/readability metrics inspected via `read_file` by **BOTH `qa-gameplay-tester` AND Executive Producer**, AND pass **`qa-scenario-playtester`** across all 6 no-cheat scenario suites before tagging `vX.Y.Z`.
- **Single Blender MCP Lock:** Only `art-blender-lead` operates Blender MCP at a time; never call `bpy.ops.wm.read_factory_settings()`.
- **Commercial IP & Store Compliance (`ADR-0006`):** Keep all bundled base bus meshes/names/liveries legally original (authentic Vietnamese sleeper bus proportions without unlicensed trademark logos; support user-imported custom PNG liveries via `user://liveries/` like BUSSID). Never commit Apple/Android signing keys or ad/store secrets into Git.

## 4. Release & Commit Rules
- Do not push, tag `vX.Y.Z`, or publish releases unless explicitly requested.
- Conventional commits: `feat(vX.Y.Z): ...`, `fix(...): ...`, `chore(studio): ...`, `docs(...): ...`.
- Reusable `run_workflow` scripts live in `tools/studio/workflows/` (`wave_dispatch.py`, `release_gate.py`).
