# Sprint Board — Bus Simulator Viet Nam Studio

> **Current State:** `v0.1.18` (`BSVN-0118`) **DONE** — unanimous Round 2 3-Pillar Read-Only QA Sign-Off (`PASS` / `PASS` / `PASS_WITH_P2`; Commercial Sculpted Mobile UI/UX Pro Redesign, 26 9-Slice Skins, Banana-3 Pedals, 40-Icon HD Atlas, `ToggleSwitch`, `ProfileState.hud_scale` & Mobile Thumb Ergonomics).
> **Next Up:** **`BSVN-020` (`v0.2.0`)** — Vietnamese Mixed Traffic AI (motorbikes/cars/trucks), Traffic Lights, BOT Toll Gates, Terminal Passenger Boarding & VND Economy.
> **Size Policy (`ADR-0007`):** Keep this board strictly `< 35 KB` (`< 40 KB` CI cap). Older Done history lives in `docs/studio/ARCHIVE/CHANGELOG_v0.1.md`.

---

## Backlog — Stage A: Core Gameplay & Market Test (ACTIVE PRIORITY)
| ID | Milestone | Summary | Lead Dept | Supporting Depts |
| :--- | :---: | :--- | :--- | :--- |
| `BSVN-020` | `v0.2.0` | Vietnamese Mixed Traffic AI (`world/traffic/`: motorbikes/cars/trucks), Traffic Lights, BOT Toll Gates, Terminal Passenger Boarding/Alighting (`45` seat anchors) & VND Economy (`world/economy/`) | `eng-world-traffic` | `ld-route-designer`, `art-blender-lead`, `eng-ux-av` |
| `BSVN-030` | `v0.3.0` | Full 3D Garage & Fleet Expansion (`vn_limousine_24` VIP Sleeper via Content Registry), Community PNG Livery Manager UI, Multi-Tone VN Air Horns & Dynamic Rain/Fog Weather | `eng-ux-av` | `art-blender-lead`, `eng-vehicle-physics`, `eng-platform-devops` |
| `BSVN-040` | `v0.4.0` | Signature Route `rt01_saigon_dalat` (QL20 Bao Loc Pass - Da Lat, Asset-Only `.pck` DLC) + Public Market Test Release on iOS SideStore `.ipa` & Android `.apk` | `ld-route-designer` | All Depts + 3-Pillar Read-Only QA |

---

## Backlog — Stage B: Commercial Scale & App Store / Google Play (DEFERRED until Stage A Sign-Off)
| ID | Milestone | Summary | Lead Dept | Supporting Depts |
| :--- | :---: | :--- | :--- | :--- |
| `BSVN-100` | `v1.0.0` | Commercial `StoreService` (`core/store/`: StoreKit 2 iOS + Google Play Billing Android + Optional Rewarded Ads), Privacy/ATT/Data-Safety Compliance, Signed App Store `.ipa` & Google Play `.aab` | `eng-platform-devops` | `eng-ux-av`, All 3 QA Pillars |
| `BSVN-110` | `v1.0.0+` | Modular Asset-Only `.pck` Vietnam Expansion Routes (Mien Tay `rt02`, Deo Hai Van `rt03`, Bac-Nam `rt04`) + Expansion Fleet Packs | `ld-route-designer` | `art-blender-lead`, `eng-world-traffic` |

---

## Ready
- **`BSVN-020` (`v0.2.0`):** Vietnamese Mixed Traffic AI, Traffic Lights, BOT Toll Gates, Terminal Boarding & VND Economy (plus quick closure of `v0.1.17` `P2` polish items `AUDIT-V0117-P2-01/03` & `SCEN-v0.1.17-P2-01/02`). Ready for Sharded 3-Phase Wave dispatch across `world/traffic/`, `world/economy/`, `data/`, and `ui/`.

---

## In Progress
*(Empty — `BSVN-0118` / `v0.1.18` shipped & signed off by all 3 independent QA pillars; ready for `BSVN-020`.)*

---

## In QA
*(Empty — `BSVN-0118` moved to Done with unanimous Round 2 3-Pillar Read-Only QA Sign-Off.)*

---

## Done (Recent Releases — Full `v0.0.0`..`v0.1.15` History in `docs/studio/ARCHIVE/CHANGELOG_v0.1.md`)
- **`BSVN-0118` (`v0.1.18` — 2026-12-24) — Commercial Sculpted Mobile UI/UX Pro Redesign, 26 9-Slice Skins, Banana-3 Brushed-Aluminum Pedals, 40-Icon HD Atlas, `ToggleSwitch` & `hud_scale` Ergonomics (Unanimous Round 2 3-Pillar Independent QA Sign-Off):**
  - **Sculpted Satin-Glass Visual System (`assets/textures/ui/` + `ui/GameTheme.gd` `378` L + `ui/ToggleSwitch.gd` `136` L):** Replaced flat `StyleBoxFlat` / harsh orange borders with `26` 4x-supersampled 9-slice satin-metal skins (`assets/textures/ui/skins/*.png`, `compress/mode=0`), `40`-slot solid-fill HD Retina Icon Atlas (`hud_icons_atlas.png`, `1024x640`, `1` DC), Banana-3 brushed-aluminum Brake & Gas pedals (`hud_pedal_brake.png`, `hud_pedal_gas.png`, zero `"PHANH"/"GA"` text), animated `ToggleSwitch` controls, and persistent `ProfileState.hud_scale` (`0.80..1.30`, `152` VI/EN keys).
  - **Mobile-First Ergonomics (`19.5:9` `1560x720` & `16:9` `1280x720`):** Upgraded `MainMenu` full-height sidebar (`88.1%` H, HD left icons + right `"SẮP RA MẮT"` pills) & `64px` full-bleed TopBar (`69` DC), DLC multi-bus safe `GarageCustomizeDrawer`, roomy zero-scroll `SettingsModal` (`860x596` / `792x576`, live `HUD Scale` slider) & `PauseMenu` (`520x476`), frosted `TelemetryOverlay`, and thumb-ergonomic `DrivingHUD` (`+45-60%` mobile scale, horizontal `D / R + A/M` above pedals, `More (...)` 6-disc utility drawer, auto-surfacing crimson tipped-bus Rescue, auto-fit warning banners, `0.00%` Left Mirror & `0/8` 1P switch overlap across `0.80..1.30`).
  - **Domain Regression & CI (`tests/domains/test_ui_v0118_mobile_redesign.gd`):** Added `14/14` domain suite wired into `.github/workflows/qa-headless.yml` (`9/9` CI suites = `155/155 PASS`, `static_audit.py` `0` errors across `162` files / `77` GDScripts / `15` SSOT docs `< 40 KB`, `test_studio_guards.py` `17/17`, `verify_bus_asset.py` `26/26`, `18.10 MB GREEN`).
  - **Unanimous Round 2 3-Pillar Read-Only QA Sign-Off (`ADR-0004` + `ADR-0005`):**
    - Pillar 1 (`qa-code-auditor`): **`PASS`** (`0` P0, `0` P1, `0` Pillar 1 P2; Round 1 `AUDIT-V0118-P1-01` double-rendered pedal & `AUDIT-V0118-P2-01..04` all verified CLOSED; all Thin Facades `< 400` L, `0` ObjectDB/Resource/Orphan leaks).
    - Pillar 2 (`qa-gameplay-tester`, Live Forward Mobile Vulkan): **`PASS`** (`0` P0, `0` P1, `0` P2; `BootSplash` `18` DC `57/57` shaders `0` cold misses, `MainMenu` `69-75` DC `< 80`, `Main` 1P `101-109` avg DC / `DrivingHUD 23-28 <= 32` DC, `141k-174k <= 280k` Prims, `184.52-188.65 <= 210 MB` 720p VRAM, `0.00%` Left Mirror & `0/8` 1P switch overlap across `1280x720` & `1560x720` up to `hud_scale=1.30`, `0` leaks; `21/21` R1+R2 PNGs inspected via `read_file` by both QA and Executive Producer).
    - Pillar 3 (`qa-scenario-playtester`, Live Forward Mobile Vulkan): **`PASS_WITH_P2`** (`0` P0, `0` P1; all `6/6` no-cheat suites PASS, `1,139.4 m` driven, `70` fuzz cycles / `6,696` real touch inputs, tipped-bus Rescue auto-surface verified, `3x` `MainMenu<->Main` transitions `+0.13 MB` VRAM drift, `0` leaks; `7/7` PNGs inspected by both QA and Executive Producer; `SCEN-v0.1.18-P2-01..02` closed in Round 2).
- **`BSVN-0117` (`v0.1.17` — 2026-12-24) — Domain-Modular Thin Facade Refactor, 100% Data-Driven Content Registry, Real Asset-Only `.pck` `DLCManager` + Builder, Asset Staging Hygiene & Domain-Tiered Regression Suites (`ADR-0007`, Unanimous Round 1 3-Pillar Independent QA Sign-Off):**
  - **Zero-Monolith Thin Facade Architecture (`GRANDFATHERED_LINE_CAPS = {}`):** Refactored all 9 oversized scripts into Thin Facades (`RoadBuilder` `4,016->331`, `DrivingHUD` `3,603->356`, `MainMenu` `2,950->359`, `VehiclePhysics` `1,958->386`, `SettingsModal` `1,914->392`, `BusController` `1,682->392`, `BootSplash` `1,507->369`, `CockpitAnimator` `928->491`, `TelemetryOverlay` `801->497`) + `47` focused domain submodules (`0` circular preloads, `<= 689` L max, `0` behavioral regressions) via 10 parallel sharded subagents.
  - **100% Data-Driven Content Registry (`core/registry/*`, `core/DataCatalog.gd` `98` L):** `BusRegistry`, `RouteRegistry`, `ContentRegistry` load JSON manifests + mounted `.pck` overlays dynamically, auto-refreshing via `EventBus.dlc_pack_status_changed(MOUNTED)`. Wired into `BootSplash`, `MainMenu`, `RoadBuilder`, and `static_audit.py`.
  - **Real Asset-Only `.pck` `DLCManager` (`core/dlc/*`, `core/DLCManager.gd` `256` L) & `tools/pipeline/build_dlc_packs.py`:** `64 KiB` streaming download, `1 MiB` chunked `SHA-256`, `< 1.8 GiB` cap, `1.25x` free-space check, rollback-safe atomic rename, `load_resource_pack(..., false)` non-shadowing mount, and deterministic PCK v2 packer enforcing the 13-extension Asset-Only gate.
  - **Asset Staging Hygiene & Domain-Tiered Test Suites:** Relocated `71.94 MB` (`94` files, SHA-256 verified) from `assets/models/buses/staging/bluesky_45/` -> gitignored `_staging/bluesky_45/` (`_staging/.gdignore` + `export_presets.cfg` exclusion; `0 B` staging bloat in `assets/`). Added `tests/smoke/test_core_smoke.gd` (`14/14`, `230 ms`), `tests/domains/test_dlc_registry.gd` (`13/13`), `tests/domains/test_architecture_facades.gd` (`20/20`) wired into `.github/workflows/qa-headless.yml` (`8/8` suites = `141/141 PASS`), dynamic evergreen version assertions across `test_wave2..4`, and dynamic `BootSplash` version subtitle (`v0.1.17`, build `14`).
  - **Unanimous Round 1 3-Pillar Read-Only QA Sign-Off (`ADR-0004` + `ADR-0005`):**
    - Pillar 1 (`qa-code-auditor`): **`PASS_WITH_P2`** (`0` P0, `0` P1; `static_audit.py` 0 errors across `159` files / `75` GDScripts / `15` SSOT docs `< 40 KB` / `147` VI/EN keys, `verify_bus_asset.py` `26/26`, `build_dlc_packs.py --validate-only` PASS, `test_studio_guards.py` `17/17`, `--verbose` 0 ObjectDB/Resource/Orphan leaks, `17.85 MB` `assets/`, `DLC_TIER=GREEN`, `7/7` empty signing placeholders).
    - Pillar 2 (`qa-gameplay-tester`, Live Forward Mobile Vulkan): **`PASS`** (`0` P0, `0` P1, `0` new P2; `BootSplash` `18` DC `57/57` shaders `0` cold misses, `MainMenu` `75` DC `< 80`, `Main` 1P `77-102` DC / Peak `125 << 350` DC, `176k <= 280k` Prims, `199.74 <= 210 MB` VRAM, `0.00%` Left Mirror overlap & `0/8` 1P switch overlap across 12 configs, `0` leaks; all `22/22` PNGs inspected via `read_file` by both QA and Executive Producer).
    - Pillar 3 (`qa-scenario-playtester`, Live Forward Mobile Vulkan): **`PASS_WITH_P2`** (`0` P0, `0` P1; all 6 no-cheat suites PASS, `4,205.6 m` continuous real driving across 4 zones, `23,750` touch inputs, `3/3` `MainMenu <-> Main` transitions `0.00 MB` drift, live real `PCKPacker` `.pck` mounted & dynamically surfacing `< QA Express 50 >` in 3D Garage, Peak `139/350` DC, `orphan_delta = 0`; all `16/16` PNGs inspected via `read_file` by both QA and Executive Producer).
- **`BSVN-0116` (`v0.1.16` — 2026-12-24) — Commercial BUSSID UI/UX Overhaul, 2.5D Garage Main Menu Hub, Banana-3 Key-Art Loading Slideshow, Bilingual VI/EN Localization, Tactile UI SFX & BUSSID DrivingHUD with 2D Mini-Map (Unanimous 3-Pillar Independent QA `PASS`):**
  - Replaced 100% of generic AI UI with Industrial Charcoal + Warm Amber (`#F08200`) game chrome (`ui/GameTheme.gd`), bundled SIL OFL Vietnamese fonts (`ChakraPetch` + `BeVietnamPro`), added bilingual VI/EN `Localization` & 5 leak-free tactile `UISfx` WAVs, 6 Banana-3 art assets, `BootSplash` 3-slide Ken Burns loader (`18` DC), `MainMenu` 2.5D Hybrid Garage (`75` DC), shared 5-tab `SettingsModal`, dedicated `PauseMenu`, and BUSSID `DrivingHUD` with live 2D Mini-Map + Eye-Slash mode (`0` P0/P1/P2, `39.38 MB` SideStore `.ipa`).
