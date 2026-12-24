# Technical Contracts — Master Index (`v0.1.17`)

> **Rule (`ADR-0007`):** Freeze and update the relevant domain contract under `docs/studio/contracts/` **BEFORE** dispatching any parallel Sharded Wave that touches signals, physics layers, schemas, UI/AV APIs, or DLC packs.
> All active contract files stay strictly `< 35 KB` so any agent reads them in full without truncation.

---

## Domain Contract Directory (`docs/studio/contracts/`)

| Domain File | Owning Dept(s) | Scope Covered |
| :--- | :--- | :--- |
| [core_events.md](./contracts/core_events.md) | `eng-platform-devops` | 7 Autoloads, 3D Physics & Visual Render Layers/Masks, Enums, Budgets, `EventBus` Signals, `ProfileState` (`SAVE_VERSION = 3`) & OTA cache purge, `Localization` & `UISfx`, Pause/Input/Safety Invariants, Content Registry (`v0.1.17+`) |
| [vehicle_physics.md](./contracts/vehicle_physics.md) | `eng-vehicle-physics`, `art-blender-lead` | Flagship `vn_bluesky_45` (`BlueSky 45 Touring`) GLB/sockets/MultiMesh/BUSSID 2K livery/neutral PBR, `data/buses.json` realistic specs, `v0.1.15` Heavy-Coach ECAS/ESC/Road Micro-Profile physics, `VehiclePhysics` / `BusController` / `CameraRig` / `CockpitAnimator` APIs |
| [world_routes.md](./contracts/world_routes.md) | `eng-world-traffic`, `ld-route-designer` | Route JSON schema (`rt00_test_corridor`), 4-zone curb/sidewalk geometry, pre-baked 16-subchunk `.scn` route cache (`bsvn_mm_buffer`), World PBR textures & anti-tiling shaders, `RoadBuilder` / `WorldStreamer` APIs, `v0.2.0` Traffic/BOT hooks |
| [ui_av.md](./contracts/ui_av.md) | `eng-ux-av`, `eng-platform-devops` | Forward Mobile renderer/drivers/4-mode AA, `AgX` lighting & neutral `AT_CUBEMAP_PASS` sky, `EnvironmentLighting` & mirror env, `AudioManager` 12 WAVs + 3 Horns, `BootSplash` Banana-3 slideshow & 57-shader pre-warmer, `MainMenu` 2.5D Garage, 5-tab `SettingsModal`, `PauseMenu`, `DrivingHUD` + 2D Mini-Map, `TelemetryOverlay` |
| [dlc_store.md](./contracts/dlc_store.md) | `eng-platform-devops`, `ld-route-designer` | 3-Tier Mobile Size Traffic Light (`100/125/150 MB`), Asset-Only `.pck` DLC protocol (`64 KiB` stream, `1 MiB` SHA-256, zero code), `DLCManager` (`v0.1.17`), `dlc_manifest.json`, `build_dlc_packs.py`, Content-Granular pack boundaries, Stage B `StoreService` placeholder |

---

## Non-Negotiable Cross-Cutting Invariants
- **Base Package Budget:** `< 150 MB` CI hard fail (3-Tier Traffic Light: `< 100 MB` Green / `100-124 MB` Amber / `>= 125 MB` Red mandatory `.pck` offload).
- **Performance Ceiling:** Live Forward Mobile Vulkan/Metal `< 350` Draw Calls, `<= 280k` 1P primitives, `<= 210 MB` 720p desktop Vulkan VRAM, `0` ObjectDB/Resource/Orphan leaks.
- **Code Modularity (`ADR-0007`):** New & refactored `.gd` scripts `<= 500` soft / `<= 800` hard lines behind Thin Facades (`< 400` lines).
- **Zero-Emoji & Secret Gates:** Zero forbidden Unicode emoji/dingbats anywhere; `7/7` empty signing credential placeholders in `export_presets.cfg`; zero code/shaders/binaries inside `assets/packs/`.
- **Square-Only Mobile VRAM:** All `compress/mode=2` (`.etc2.ctex`) textures strictly square power-of-two; non-square 2D/UI/cockpit textures use `compress/mode=0` lossless.
