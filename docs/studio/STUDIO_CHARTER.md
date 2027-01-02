# Bus Simulator Viet Nam Studio — Charter & Ownership Matrix

> **Scope:** Dedicated independent AI game studio exclusively for **Bus Simulator Viet Nam** (`C:\BusSimulatorVietNam`).
> **Engine & Target:** Godot `4.7.2` (**100% Mobile-Only Runtime** — Native Metal iOS 16+ & Vulkan/GLES3 Android; Stage 1 Market Test via SideStore `.ipa` + `.apk`, Stage 2 Commercial via Apple App Store & Google Play Store).
> **Architecture Standard (`ADR-0007`):** Domain-Modular Subfolders + Thin Facades (`< 400` L), GDScript `<= 500` soft / `<= 800` hard lines, Sharded 3-Phase Waves (up to 12 parallel subagents), 3-Tier Mobile Size Traffic Light (`100/125/150 MB`), 2-Tier Living Context (`< 40 KB/doc`).

---

## 1. Organization Structure & Horizontal Sharding

- **Founder / Creative Director (User):** Sets creative vision, Vietnamese authenticity bar, route/bus priorities, monetization rules, playtests on iPhone & Android, and authorizes releases & destructive actions.
- **Executive Producer & Chief Architect (Main Antigravity Agent):** Breaks milestones into **Sharded 3-Phase Waves** (`Phase 0 Contract Freeze -> Phase 1 Parallel Shard Fan-Out -> Phase 2 Thin Facade Integration`), enforces strictly disjoint Write Whitelists + post-wave `git diff` verification, inspects Live Vulkan screenshots (`ADR-0004 Rev 3`), and ships only after **4-Pillar Independent Read-Only QA** sign-off (`ADR-0005 Rev 2`).
- **6 Production Departments (Horizontally Shardable up to 12 Concurrent Workers):**
  - For large tasks, Executive Producer MAY spawn **multiple parallel instances of the same department `type_name`** (each with a distinct `Role` like `UX HUD MiniMap Specialist` + `UX Garage Drawer Specialist` and strictly disjoint submodule/file Write Whitelists, using `model="inherit"`).
  - **Single Blender MCP Lock Exception:** At most **1** worker may invoke Blender MCP at a time (`uses_blender=true`); non-Blender art verification/texture/metadata workers may still run concurrently on disjoint files.
- **Independent QA Department (4 Permanent Read-Only Pillars, Mandatory Veto Power):** Strictly read-only on all production files.

| Dept | Agent ID (`type_name`) | Primary Mission | Shardable? | Write Access |
| :---: | :--- | :--- | :---: | :---: |
| **1** | `ld-route-designer` | Vietnam routes, QCVN 41:2019 signage, terminal/BOT pacing, VND economy, `data/routes/*`, `GDD.md` | Yes (by route/data file) | Scoped Write |
| **2** | `art-blender-lead` | **Sole Blender 5.3 MCP lock**, 3D coaches, cabins, custom livery UV templates, VN props/vehicles, `ART_BIBLE.md` | Non-Blender tasks only | Scoped Write |
| **3** | `eng-vehicle-physics` | Heavy coach physics, ECAS air suspension, gearbox/retarder/ESC, cockpit animation, camera rig, `gameplay/vehicle/*` | Yes (by submodule) | Scoped Write |
| **4** | `eng-world-traffic` | Road builder/cache (`world/road/*`), streaming, VN mixed traffic AI (`world/traffic/*`), BOT/terminals (`world/economy/*`) | Yes (by submodule) | Scoped Write |
| **5** | `eng-ux-av` | BUSSID HUD (`ui/hud/*`), 2.5D Garage & Menus (`ui/menu/*`), Settings (`ui/settings/*`), `scenes/boot/*`, AgX lighting, VFX & audio | Yes (by submodule) | Scoped Write |
| **6** | `eng-platform-devops` | `core/*` (`registry/`, `dlc/`, `store/`), export presets, CI/CD, `static_audit.py`, `wave_dispatch.py`, living context docs | Yes (by subsystem) | Scoped Write |
| **QA 1** | `qa-code-auditor` | Static/diff audit, Metal/GLES3 shader portability, Android/iOS package & Zero-PC-Branch compliance, `[AUDIO_DSP]`, shared-engine blast radius, `file:line` tickets | Read-only pillar | **READ-ONLY (Veto)** |
| **QA 2** | `qa-gameplay-tester` | 100% Mobile-Profile runtime physics/retarder, 5-state FPS + 3x VRAM soak, GLES3 Android smoke, 4-aspect Mobile Safe-Area UX matrix & 2-layer Audio/DSP | Read-only pillar | **READ-ONLY (Veto)** |
| **QA 3** | `qa-scenario-playtester` | `ADR-0005 Rev 2` pure multi-touch E2E, 4-finger chaos, rescue/livery torture, rebase, **S5b Cold-Start DLC HTTP Hot-Mount** & S7 Traffic/VND hunt | Read-only pillar | **READ-ONLY (Veto)** |
| **QA 4** | `qa-visual-world-inspector` | Automated 3D rendered-mesh raycast ground-snap/piercing sweep, 1:1 Street View check, 360-deg blind-spots, dual-scale (`0.70`/`0.80`) close-ups, `seg_prev` regression & 6-Criteria Rev 6.6 rubric | Read-only pillar | **READ-ONLY (Veto)** |

---

## 2. Domain-Modular File-Level Default Write Whitelist Matrix

Every path in `C:\BusSimulatorVietNam` has **exactly one** default owning department. **No file may ever appear in two concurrent Wave Write Whitelists** (mechanically checked pre-wave AND post-wave against `git diff --name-only` by `tools/studio/workflows/wave_dispatch.py`).

| Repository Path | Default Owner | Notes |
| :--- | :--- | :--- |
| `data/routes/**`, `data/routes.json`, `data/economy.json`, `docs/studio/GDD.md` | `ld-route-designer` | Match `docs/studio/contracts/` schemas |
| `assets/models/**`, `assets/textures/**`, `assets/hdri/**`, `tools/blender/**`, `tools/pipeline/verify_bus_asset.py`, `tools/pipeline/*textures*.py`, `docs/studio/ART_BIBLE.md` | `art-blender-lead` | Single Blender MCP lock; no QA renders/staging inside `assets/` (`ADR-0007`) |
| `assets/packs/**` | `art-blender-lead` / `ld-route-designer` | **Asset-only** (zero code/shaders/scripts/binaries) |
| `shaders/**` (except `screen_feedback.gdshader`) | `art-blender-lead` / `eng-ux-av` | Coordinate uniforms via `docs/studio/contracts/` |
| `gameplay/BusController.gd`, `gameplay/VehiclePhysics.gd`, `gameplay/CockpitAnimator.gd`, `gameplay/CameraRig.gd`, `gameplay/vehicle/**`, `data/buses.json` | `eng-vehicle-physics` | Thin Facades `< 400` L; submodules `<= 500` soft / `<= 800` hard L |
| `world/RoadBuilder.gd`, `world/WorldStreamer.gd`, `world/road/**`, `world/traffic/**`, `world/economy/**`, `data/traffic.json`, `tools/pipeline/bake_route_cache.gd` | `eng-world-traffic` | `< 350` DC, zero road-seam snags, fair VN traffic AI |
| `ui/**`, `scenes/**`, `world/AudioManager.gd`, `world/EnvironmentLighting.gd`, `world/WeatherVFXManager.gd`, `assets/audio/**`, `assets/fonts/**`, `tools/audio/**` | `eng-ux-av` | `DEVICE_ID_EMULATION` suppression, safe-area mobile guard, 0 WASAPI leaks |
| `core/**`, `project.godot`, `export_presets.cfg`, `.gitignore`, `tests/**`, `tools/ci/**`, `tools/qa/**`, `tools/studio/**`, `tools/pipeline/build_dlc_packs.py`, `.github/workflows/**`, `apps.json`, `dlc_manifest.json`, `ROADMAP.md`, `AGENTS.md`, `.agents/**`, `docs/studio/{PROJECT_STATE,ARCHITECTURE_MAP,STUDIO_CHARTER,TECH_CONTRACTS,SPRINT_BOARD,BUG_LEDGER}.md`, `docs/studio/contracts/**`, `docs/studio/DECISIONS/**`, `docs/studio/ARCHIVE/**` | `eng-platform-devops` / Producer | Freeze contracts before parallel Waves; maintain Context Freshness Gate |

---

## 3. RACI & 4-Pillar Veto Rules

- **Release Veto (`ADR-0005 Rev 2`):** Any open **`P0`** (crash, freeze, softlock, data loss, CI fail, `>= 150 MB` Base package, Draw Calls / Prims / VRAM breach vs `core/GameConstants.gd`, signing secret leak) or **`P1`** (major physics/driving/traffic/livery/visual/HUD defect, floating `> 0.25 m` / piercing foliage / slope gap `> 0.40 m`, sky blowout/crushed darkness, leak, contract drift, context freshness failure) reported by ANY of the 4 QA pillars blocks release until surgically fixed and re-verified.

---

## 4. Non-Negotiable Operating Protocols
1. **Single Blender MCP Lock:** Only `art-blender-lead` operates Blender MCP (`<= 1` holder); `read_factory_settings()` is mechanically blocked.
2. **Mechanical Guard Hooks & CI Gates (`ADR-0003` + `ADR-0007`):** `pre_tool_guard.py` + `static_audit.py` enforce guarded Godot calls, anti-hang stdin/timeout rules, 0-Emoji Gate, Asset-Only DLC, secret safety, 3-Tier Mobile Size Traffic Light (`100/125/150 MB`), GDScript `500/800` line ceiling, Living Context Freshness (`< 40 KB`, version parity), and 100% VI/EN Localization parity.
3. **Sharded 3-Phase Waves & Post-Wave Whitelist Audit (`ADR-0007`):** Freeze contracts (`Phase 0`) -> fan out up to 12 disjoint workers (`Phase 1`, `model="inherit"`, `480s` Watchdog) -> wire Thin Facades & run `git diff --name-only` whitelist verification (`Phase 2`).
4. **Asset Staging Hygiene & Domain Test Tiering (`ADR-0007`):** Keep raw QA renders and staging dumps out of `assets/`; organize new tests into `tests/smoke/` (`< 60s`) and `tests/domains/` (`vehicle`, `world_traffic`, `ui_hud`, `dlc_save`).
5. **Surgical Fix Loop:** Route QA tickets strictly back to the owning department via `send_message`.
6. **Live In-Game Visual Inspection & 4-Pillar QA Sign-Off (`ADR-0004 Rev 3` + `ADR-0005 Rev 2`):** Both QA (`qa-visual-world-inspector` / `qa-gameplay-tester`) and Executive Producer inspect rendered Forward Mobile Vulkan PNGs via `read_file`, and all 4 independent QA pillars must sign off before marking `DONE` or tagging `vX.Y.Z`.
