# Studio Tooling Index (`tools/`) — Bus Simulator Viet Nam

> **Purpose (`ADR-0007` + `ADR-0008 Rev 6.6`):** Separates **Active Core Reusable Tools**, **Active Per-Sector Builders**, and **Historical One-Off Builders**. Never import Historical One-Off scripts for new sectors (`seg_05+`) or overhauls (`BSVN-045`).

---

## 1. Active Core Reusable Tools & Libraries

| Area | Path | Responsibility |
| :--- | :--- | :--- |
| **CI & Guards** | `tools/ci/static_audit.py` | Master static gate: 0-Emoji, JSON/GLB/UID/VRAM PoT, Thin Facades, SSOT Freshness, Mobile Size Light, Rev 6.0-6.6 gates, VI/EN parity. |
| **CI & Guards** | `tools/ci/run_tests.py` | Tiered headless Godot runner (`--tier smoke|changed|domains|all`, `--shard` parallel sharding across `41` suites) w/ git-diff impact map. |
| **CI & Guards** | `tools/ci/run_godot_guarded.ps1` | Mandatory Windows Godot wrapper (`ADR-0003`: `-TimeoutSec`, child-PID cleanup, fatal/leak parser). |
| **Studio QA** | `tools/studio/test_studio_guards.py` | Guard regression tests (`103/103`) for `pre_tool_guard.py`, `session_start.py`, and `static_audit.py`. |
| **Studio QA** | `tools/studio/test_corridor_kit.py` | Unit tests (`43/43`) for `corridor_kit/*` geometry, clearance, scenery, packaging, and `run_tests.py --shard`. |
| **Studio Ops** | `tools/studio/cleanup_staging.py` | Dry-run-safe `_staging/` cleanup & archival utility (prunes stale QA/temp artifacts without touching blueprints). |
| **Studio Ops** | `tools/studio/workflows/{wave_dispatch,release_gate}.py` | Post-wave `git diff` Write-Whitelist auditor & 3-pillar release-gate helper. |
| **Packaging** | `tools/pipeline/build_dlc_packs.py` | Asset-Only `.pck` builder & validator (`--build-route-pck`, `--mode mobile|desktop-qa`, `--verify-mobile-only`, 1 MiB SHA-256). |
| **Packaging** | `tools/pipeline/build_rt01_dlc_pck.gd` | Godot `PCKPacker` worker invoked by `build_dlc_packs.py` to strip PC `.s3tc`/raw `.glb`/raw textures. |
| **Packaging** | `tools/pipeline/bake_route_cache.gd` | Pre-bakes `rt00` and `rt01` sectors into runtime `.scn` files (`bsvn_mm_buffer` preserved under `--headless`). |
| **Base Assets** | `tools/pipeline/{verify_bus_asset,generate_ui_skins_and_icons}.py` | Verifies `vn_bluesky_45.glb`/2K livery alignment; builds 26 UI skins & 40-icon `hud_icons_atlas.png`. |
| **Geo Scouting** | `tools/map_pipeline/{fetch_real_geo,fetch_city_satellite_osm}.py` | Stage A OSM+DEM (`schema_version: 2`, `dy=0.000 m`) and Esri `z18`/`z19` + `metric_*.png` generators (`_staging/geo/`). |
| **Geo Scouting** | `tools/map_pipeline/scouting_v6/*` | `archive_streetview.py` (SHA-256 archiver), `building_footprints.py`, `ground_surface_classifier.py`, `orthophoto_metric.py`. |
| **Corridor Kit** | `tools/map_pipeline/corridor_kit/*` | Reusable `geometry.py`, `clearance.py`, `scenery.py` (`fill_belt23_sightlines`, `build_open_lot_horizon_breakers`, `build_synced_pole_wire_run`), `packaging.py`. |
| **Map Audits** | `tools/map_pipeline/v0218_pole_wire_overhaul.py` | Cross-sector pole/wire/lamp auditor & fixer (8 checks incl. Check #8 `BadLampDir` `[LAMP_ARM_ORIENTATION]`). |
| **Blender Kit** | `tools/blender/world_vn/{toe3_kit_utils,glb_common}.py` | Shared Blender 5.3 bevel, Vertex AO bake, bilateral normal, UV & glTF export utilities (`ADR-0008 Rev 6.6`). |
| **Blender QA** | `tools/blender/world_vn/{verify_world_vn_assets,configure_godot_imports,render_qa_sheets}.py` | Enforces PBR/VRAM/AO/normal/vehicle gates, batch `.import` rules (`compress/mode=2`, `high_quality=true`), and Cycles QA sheets. |
| **Audio** | `tools/audio/generate_{bus_sfx,coach_audio,menu_bgm,ui_sfx}.py`, `menu_bgm_synth.py` | Offline WAV/OGG mastering and Menu BGM synth (`0` runtime dependencies). |

---

## 2. Active Per-Sector & Overhaul Builders

| Scope | Paths | Notes |
| :--- | :--- | :--- |
| **`seg_01 - seg_02b` Overhaul (`v0.2.25`)** | `tools/map_pipeline/v0225_seg01_02_rev66_overhaul.py`, `tools/blender/world_vn/build_v0225_stage21_urban_kcn_kit.py` | Deterministic `BSVN-045` Rev 6.6 overhaul (`Km 0.00 - 13.00`, preserving `n_ml_5200..n_ml_13000`) & Stage-21 Urban/KCN GLB kit (`+4` GLBs -> `244`). |
| **`seg_02` & `seg_02b`** | `tools/map_pipeline/seg_02_bienhoa/*`, `seg_02b_tamhiep/*`, `tools/blender/world_vn/seg_02/*` | Sectors 2-3 (`Km 5.20 - 13.00`); source sector builders upgraded by `v0225_seg01_02_rev66_overhaul.py`. |
| **`seg_03` (`QL.20`)** | `tools/map_pipeline/seg_03_ql20/*`, `tools/blender/world_vn/build_seg03_km01..03_*_kit.py` | Sector 4 (`Km 13.00 - 17.52`: Kiệm Tân, Cầu La Ngà, Đá Ba Chồng, TT. Định Quán). |
| **`seg_04` (`Tân Phú - Đèo Chuối`)** | `tools/map_pipeline/seg_04_tanphu/*`, `tools/blender/world_vn/{build_seg04_*,build_stage19b_*,build_v0224_*,compile_ql20_*,compile_stage20_*,compile_v0224_*}.py` | Sector 5 (`Km 17.52 - 22.92`) + Stage-20 Mountain Pass & Terrain/Foliage/Macro-Jungle kit (`v0.2.21 - v0.2.24`). |
| **Base Traffic Fleet** | `tools/blender/traffic/build_v0223_traffic_lod0_vehicles.py`, `tools/blender/world_vn/upgrade_v0223_parallax_and_foliage_ao.py` | Active Rev 6.6 smooth curved LOD0 builders for the `7` Base Traffic GLBs (`v0.3.0`-ready) & parallax/foliage AO. |

---

## 3. Historical One-Off Builders (Do Not Import For New Sectors)

Preserved strictly for provenance; superseded by `corridor_kit/`, `toe3_kit_utils.py`, and Rev 6.6 pipelines:
- **Legacy `seg_01` Map Scripts (`tools/map_pipeline/`):** `build_seg01_*.py`, `extend_seg01_geo_to_km52.py`, `render_blueprint_*.py`, `v022_seg01_upgrade/*`, `v024_seg01_seamless/*`, `v0210_rev62_belt23_overhaul.py`, `v0214_rev63_overhaul.py`, `v0215_rev64_overhaul.py`.
- **Legacy World VN Blender Scripts (`tools/blender/world_vn/`):** `build_all_world_vn.py`, `build_city_kit_{v2,rev3}.py`, `build_km01..05_photoreal_kit.py`, `compile_km02..05_pbr_textures.py`, `compile_pbr_textures_v2.py`, `build_v022_*`, `build_v026_*`, `build_v0210_*`, `build_v0214_*`, `build_v0215_*`, `build_vn_*`, `fix_v0215_*`, `generate_world_vn_textures.py`, `render_horizon_25d_atlas.py`.
- **Legacy Vehicle / Prop / Pipeline Scripts:** `tools/blender/{bluesky_45/*, cockpit_v2/*, build_vn_props.py, traffic/build_v0215_base_traffic_vehicles.py}`, `tools/pipeline/{build_v017_*,render_v017_*,verify_v017_*,calibrate_v0128_*,generate_v025_*,generate_v0223_*}.py`.
