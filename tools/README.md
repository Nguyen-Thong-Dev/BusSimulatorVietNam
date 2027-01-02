# Studio Tooling Index (`tools/`) — Bus Simulator Viet Nam

> **Purpose (`ADR-0007` + `ADR-0008 Rev 6.6`):** Separates **Active Core Reusable Tools & Libraries**, **Active Sector & Asset Builders**, and the **Historical Archive (`tools/_archive/`)**. Active tools, CI scripts, hooks, and tests MUST NEVER import or invoke anything from `tools/_archive/`.

---

## 1. Active Core Reusable Tools & Libraries

| Area | Path | Responsibility |
| :--- | :--- | :--- |
| **CI & Guards** | `tools/ci/static_audit.py`, `tools/ci/audit/` | Master static gate & modular audit checks: 0-Emoji, JSON/GLB/UID/VRAM PoT, Thin Facades, SSOT Freshness, Zero-Drift, Mobile Size Light, Metal/GLES3 Shader & Zero-PC-Branch (`shader_and_mobile_guard.py`), Audio/DSP (`audio_dsp_guard.py`), Rev 6.6 & VI/EN parity. |
| **CI & Guards** | `tools/ci/run_tests.py` | Tiered headless Godot runner (`--tier smoke|changed|domains|all`, `--shard` parallel sharding) with git-diff impact map. |
| **CI & Guards** | `tools/ci/run_godot_guarded.ps1` | Mandatory Windows Godot wrapper (`ADR-0003`: `-TimeoutSec`, child-PID cleanup, fatal/leak parser, zero stdin prompts). |
| **Studio QA** | `tools/studio/test_studio_guards.py` | Guard regression tests for `pre_tool_guard.py`, `session_start.py`, `static_audit.py`, and `build_dlc_packs.py`. |
| **Studio QA** | `tools/studio/test_corridor_kit.py` | Unit tests for `corridor_kit/*` geometry, clearance, scenery, spatial solver, asset bounds, packaging, and `run_tests.py --shard`. |
| **4-Pillar QA** | `tools/qa/*` (`README.md`, `qa_package_shader_audit.py`, `qa_mobile_perf_ui_audio.gd`, `qa_mobile_ui_audio_probes.gd`, `qa_scenario_driver.gd`, `qa_scenario_suites.gd`, `run_cold_start_dlc_test.py`, `qa_world_raycast_audit.gd`, `qa_world_shot_catalog.gd`) | Reusable read-only 4-pillar QA harnesses (`0 B` in APK/IPA): shader/package audit, 5-state FPS + 3x VRAM soak + GLES3 + 4-aspect UI + Audio/DSP, pure multi-touch S1..S7 + Cold-Start DLC HTTP hot-mount, 3D rendered-mesh raycast sweep & dual-scale captures. |
| **Studio Ops** | `tools/studio/cleanup_staging.py` | Dry-run-safe `_staging/` cleanup & archival utility (prunes stale QA/temp artifacts without touching blueprints). |
| **Studio Ops** | `tools/studio/workflows/{wave_dispatch,release_gate}.py` | Post-wave `git diff` Write-Whitelist auditor & 4-pillar release-gate helper (`ADR-0005 Rev 2`). |
| **Packaging** | `tools/pipeline/build_dlc_packs.py` | Asset-Only `.pck` builder & validator (`--build-route-pck`, `--mode mobile|desktop-qa`, `--verify-mobile-only`, 1 MiB SHA-256). |
| **Packaging** | `tools/pipeline/build_rt01_dlc_pck.gd` | Godot `PCKPacker` worker invoked by `build_dlc_packs.py` to strip PC `.s3tc`/raw `.glb`/raw textures. |
| **Packaging** | `tools/pipeline/bake_route_cache.gd` | Pre-bakes `rt00` and `rt01` sectors into runtime `.scn` files (`bsvn_mm_buffer` preserved under `--headless`). |
| **Base Assets** | `tools/pipeline/{verify_bus_asset,generate_ui_skins_and_icons}.py` | Verifies `vn_bluesky_45.glb`/2K livery alignment; builds UI skins & `hud_icons_atlas.png`. |
| **Geo Scouting** | `tools/map_pipeline/{fetch_real_geo,fetch_city_satellite_osm}.py` | Stage A OSM+DEM (`schema_version: 2`, `dy=0.000 m`) and Esri `z18`/`z19` + `metric_*.png` generators (`_staging/geo/`). |
| **Geo Scouting** | `tools/map_pipeline/scouting_v6/*` | `archive_streetview.py` (SHA-256 archiver), `building_footprints.py`, `ground_surface_classifier.py`, `orthophoto_metric.py`. |
| **Corridor Kit** | `tools/map_pipeline/corridor_kit/*` | Reusable sector library: `geometry.py`, `clearance.py`, `scenery.py`, `packaging.py`, `json_format.py` (canonical compact route JSON writer), `asset_bounds.py` (glTF true AABB & OBB utilities), `spatial_solver.py` (zero-float/zero-clip solver & auditor). |
| **Map Audits** | `tools/map_pipeline/v0218_pole_wire_overhaul.py` | Cross-sector utility pole, overhead wire, and lamp-arm orientation auditor & repair utility (8 checks incl. Check #8 `BadLampDir`). |
| **Blender Kit** | `tools/blender/world_vn/{toe3_kit_utils,glb_common}.py` | Shared Blender 5.3 bevel, Vertex AO bake, bilateral normal, UV & glTF export utilities (`ADR-0008 Rev 6.6`). |
| **Blender QA** | `tools/blender/world_vn/{verify_world_vn_assets,configure_godot_imports,render_qa_sheets}.py`, `tools/blender/world_vn/asset_spec.json`, `tools/blender/world_vn/verify_checks/*` | Data-driven World VN verifier (`asset_spec.json` + modular `verify_checks/*`), batch `.import` configurer (`compress/mode=2`, `high_quality=true`), and Cycles QA sheet renderer. |
| **Audio** | `tools/audio/generate_{bus_sfx,coach_audio,menu_bgm,ui_sfx}.py`, `tools/audio/menu_bgm_synth.py` | Offline WAV/OGG mastering and Menu BGM synth (`0` runtime dependencies). |

---

## 2. Active Sector & Asset Builders

| Scope | Paths | Notes |
| :--- | :--- | :--- |
| **`seg_05` (`Deo Bao Loc`)** | `tools/map_pipeline/seg_05_baoloc/*` | Active mountain pass sector builders (`build_seg05_km01.py`, `build_seg05_km01_corridor.py`). |
| **Stage-23 Bao Loc Assets & PBR** | `tools/blender/world_vn/build_stage23_baoloc_assets.py`, `tools/blender/world_vn/compile_stage23_baoloc_pbr.py` | Active Blender 5.3 GLB & bilateral PBR texture builders for `seg_05` Deo Bao Loc. |
| **Base Traffic Fleet** | `tools/blender/traffic/build_v0223_traffic_lod0_vehicles.py` | Active Rev 6.6 smooth curved LOD0 builder for the `7` Base Traffic GLBs (`v0.3.0`-ready). |
| **Retained Active Compatibility Deps** | `tools/map_pipeline/v024_seg01_seamless/{__init__,junction_builder,km01_km02_seamless,unified_ground}.py`, `tools/map_pipeline/v0215_rev64_overhaul.py`, `tools/map_pipeline/v0227_sa01_03_overhaul.py` | Retained in `tools/map_pipeline/` solely because active modules (`corridor_kit`, `seg_05_baoloc`, `v0218_pole_wire_overhaul.py`, `test_corridor_kit.py`) still import helpers from them; migrate those helpers into `corridor_kit/` before archiving. |

---

## 3. Historical Archive (`tools/_archive/`)

Closed-sector (`seg_01..seg_04`) and historical (`v0.1.x..v0.2.27`) one-off builders are preserved strictly for git provenance under `tools/_archive/` mirroring their original subfolder layout:

- **`tools/_archive/blender/`:** Legacy bus/cockpit/prop/traffic builders (`build_vn_props.py`, `bluesky_45/*`, `cockpit_v2/*`, `traffic/build_v0215_base_traffic_vehicles.py`) and closed-sector World VN GLB/PBR kits (`world_vn/seg_02/*`, `world_vn/build_{all_world_vn,city_kit_*,km0*,seg03_*,seg04_*,stage19b_*,v02*,vn_*}.py`, `world_vn/compile_{km0*,pbr_textures_v2,ql20_*,stage20_*,v0224_*}.py`, `world_vn/{fix_v0215_*,generate_world_vn_textures,render_horizon_25d_atlas,upgrade_v0223_*}.py`).
- **`tools/_archive/map_pipeline/`:** Closed-sector builders & one-off overhauls (`build_seg01_*.py`, `extend_seg01_geo_to_km52.py`, `render_blueprint_*.py`, `v0210_*.py`, `v0214_*.py`, `v0225_*.py`, `seg_02_bienhoa/*`, `seg_02b_tamhiep/*`, `seg_03_ql20/*`, `seg_04_tanphu/*`, `v022_seg01_upgrade/*`, `v024_seg01_seamless/km03_km05_seamless.py`).
- **`tools/_archive/pipeline/`:** Legacy texture/skybox/atlas one-off generators (`build_v017_*.py`, `calibrate_v0128_*.py`, `generate_v025_*.py`, `generate_v0223_*.py`, `render_v017_*.py`, `verify_v017_*.py`).

**Strict Rule:** NEVER import, execute, or depend on any script inside `tools/_archive/` from active tools, CI workflows, studio hooks, or test suites. New sectors (`seg_05+`) and asset kits MUST build exclusively on `tools/map_pipeline/corridor_kit/`, `tools/map_pipeline/scouting_v6/`, and `tools/blender/world_vn/{toe3_kit_utils,glb_common}.py`.
