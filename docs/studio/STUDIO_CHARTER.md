# Bus Simulator Viet Nam Studio — Charter & Ownership Matrix

> **Scope:** Dedicated independent AI game studio exclusively for **Bus Simulator Viet Nam** (`C:\BusSimulatorVietNam`).
> **Engine & Target:** Godot `4.7.2` (Forward Mobile — Native Metal iOS 16+ & Vulkan/GLES3 Android; Stage 1 Market Test via SideStore `.ipa` + `.apk`, Stage 2 Commercial via Apple App Store & Google Play Store).

---

## 1. Organization Structure

- **Founder / Creative Director (User):** Sets creative vision, Vietnamese authenticity bar, route/bus priorities, monetization rules, playtests on iPhone & Android, and authorizes releases & destructive actions.
- **Executive Producer & Chief Architect (Main Antigravity Agent):** Breaks milestones into Sprints/Waves, freezes `TECH_CONTRACTS.md` before parallel dispatch, enforces disjoint Write Whitelists, routes surgical fixes, inspects Live Vulkan screenshots (`ADR-0004`), and ships only after **3-Pillar Read-Only QA** sign-off (`ADR-0005`).
- **6 Production Departments** (`.agents/plugins/bsvn-studio/agents/` — scalable up to 10 concurrent workers per Wave along non-overlapping files).
- **Independent QA Department (3 Permanent Read-Only Agents, Mandatory Veto Power):** Strictly read-only on all production files.

| Dept | Agent ID (`type_name`) | Primary Mission | Write Access |
| :---: | :--- | :--- | :---: |
| **1** | `ld-route-designer` | Vietnam highway routes, QCVN 41:2019 signage, terminal/BOT pacing, VND economy, `GDD.md` | Scoped Write |
| **2** | `art-blender-lead` | **Sole Blender 5.3 MCP lock**, 3D sleeper buses, double-deck cabins, custom livery UV templates, VN props/vehicles, `ART_BIBLE.md` | Scoped Write |
| **3** | `eng-vehicle-physics` | 12m heavy bus suspension/handling, gearbox + mountain retarder, cockpit animation, multi-camera rig, `data/buses.json` | Scoped Write |
| **4** | `eng-world-traffic` | Chunked highway streaming, road spline builder, VN mixed traffic AI (motorbikes/cars/trucks), BOT tolls, passenger boarding | Scoped Write |
| **5** | `eng-ux-av` | BUSSID-style mobile driving controls/HUD, Garage & custom PNG livery importer, Day/Night/Rain lighting & VFX, diesel/air-horn audio | Scoped Write |
| **6** | `eng-platform-devops` | `core/*` autoloads, `DLCManager`, `StoreService` abstraction, `export_presets.cfg` (iOS+Android), tests, CI/CD, SideStore/APK/Store feeds | Scoped Write |
| **QA 1** | `qa-code-auditor` | Static/diff audit, leaks, input routing, Metal/Vulkan shader limits, store compliance, `file:line` tickets | **READ-ONLY (Veto)** |
| **QA 2** | `qa-gameplay-tester` | Live Forward Mobile Vulkan physics/telemetry probes, Draw Calls `< 350`, `ADR-0004` screenshot & luminance readability audit | **READ-ONLY (Veto)** |
| **QA 3** | `qa-scenario-playtester` | `ADR-0005` 6 no-cheat exploratory/adversarial driving, multi-touch fuzzing, crash/livery/collision & save-matrix suites | **READ-ONLY (Veto)** |

---

## 2. File-Level Default Write Whitelist Matrix

Every path in `C:\BusSimulatorVietNam` has **exactly one** default owning department. **No file may ever appear in two concurrent Wave Write Whitelists.**

| Repository Path | Default Owner | Notes |
| :--- | :--- | :--- |
| `data/routes/*`, `data/routes.json`, `data/economy.json`, `docs/studio/GDD.md` | `ld-route-designer` | Match `TECH_CONTRACTS.md` schemas |
| `assets/models/**`, `assets/textures/**`, `assets/hdri/**`, `tools/blender/**`, `tools/pipeline/**`, `docs/studio/ART_BIBLE.md` | `art-blender-lead` | Single Blender MCP lock; `< 150 MB` Base |
| `assets/packs/**` | `art-blender-lead` / `ld-route-designer` | **Asset-only** (zero code/shaders/scripts/binaries) |
| `assets/shaders/**` (except `screen_feedback.gdshader`) | `art-blender-lead` | Coordinate uniforms with `eng-ux-av` / `eng-world-traffic` |
| `gameplay/BusController.gd`, `VehiclePhysics.gd`, `CockpitAnimator.gd`, `CameraRig.gd`, `BusDamageComponent.gd`, `data/buses.json` | `eng-vehicle-physics` | Heavy 12m sleeper bus feel & mountain retarder |
| `world/WorldStreamer.gd`, `RoadBuilder.gd`, `TrafficManager.gd`, `PassengerSystem.gd`, `TollAndRulesManager.gd`, `data/traffic.json` | `eng-world-traffic` | `< 350` DC, zero road-seam snags, fair VN traffic AI |
| `ui/*`, `scenes/*`, `world/AudioManager.gd`, `world/EnvironmentLighting.gd`, `world/WeatherVFXManager.gd`, `assets/shaders/screen_feedback.gdshader`, `assets/audio/*`, `tools/audio/*` | `eng-ux-av` | iOS `DEVICE_ID_EMULATION` + Android multi-touch; safe livery loader |
| `core/*`, `project.godot`, `export_presets.cfg`, `.gitignore`, `tests/audit/*`, `tools/ci/*`, `tools/studio/*`, `.github/workflows/*`, `apps.json`, `dlc_manifest.json`, `ROADMAP.md`, `AGENTS.md`, `.agents/**`, `docs/studio/{STUDIO_CHARTER,TECH_CONTRACTS,SPRINT_BOARD,BUG_LEDGER}.md`, `docs/studio/DECISIONS/*` | `eng-platform-devops` / Producer | Freeze contracts before parallel Waves |

---

## 3. RACI & 3-Pillar Veto Rules

- **Release Veto (`ADR-0005`):** Any open **`P0`** (crash, freeze, softlock, data loss, CI fail, `>= 150 MB` Base package, `>= 350` draw calls, signing secret leak) or **`P1`** (major physics/driving/traffic/livery/visual/HUD defect, sky blowout/crushed darkness, leak, contract drift) reported by ANY of the 3 QA pillars (`qa-code-auditor`, `qa-gameplay-tester`, `qa-scenario-playtester`) automatically blocks release until surgically fixed and re-verified.

---

## 4. Non-Negotiable Operating Protocols
1. **Single Blender MCP Lock:** Only `art-blender-lead` operates Blender MCP; `read_factory_settings()` is mechanically blocked.
2. **Mechanical Guard Hooks (`ADR-0003` Tier 1):** `pre_tool_guard.py` blocks bare Godot, malformed `run_godot_guarded.ps1`, interactive stdin commands, missing `NotificationTimeoutSeconds`, Blender resets, emojis, code inside `assets/packs/`, and signing secret writes.
3. **Watchdog & Self-Rescue (`ADR-0003` Tier 2 & 3):** Producer arms `schedule(DurationSeconds=480, TimerCondition="any")` on every Wave/QA dispatch and surgically rescues hung child PIDs or wedged workers.
4. **Contract-First Parallelism:** Commit `TECH_CONTRACTS.md` & `core/*` before launching parallel Waves.
5. **Surgical Fix Loop:** Route QA tickets strictly back to the owning department via `send_message`.
6. **Live In-Game Visual Inspection (`ADR-0004`):** Both `qa-gameplay-tester` and Executive Producer MUST open and visually verify rendered Forward Mobile Vulkan PNGs + luminance metrics before sign-off.
7. **3-Pillar Read-Only QA Sign-Off (`ADR-0005`):** Code Audit + Live Visual/Telemetry + Adversarial No-Cheat Scenario Playtest all required before marking `DONE` or tagging `vX.Y.Z`.
