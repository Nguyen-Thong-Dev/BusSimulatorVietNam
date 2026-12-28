---
name: vietnam-map-production
description: Authoritative step-by-step SOP for building real-world Vietnamese highways, cities, landmarks, interactive Fuel/Repair/BOT POIs, and 3-Belt 165m TOE3-optimized scenery 1 km at a time in Bus Simulator Viet Nam (ADR-0008 Rev 6.2). Use whenever designing, scouting, modeling, assembling, baking, or auditing any km/sector of v0.2.x real-world maps.
---

# Vietnam Real-World Map Production SOP (`ADR-0008 Rev 6.2` — Founder-Locked Standard)

Follow this exact procedure for **every `1.0 km` stage** of `rt01_saigon_dalat` (`seg_02` -> `seg_09`) and all future real-world Vietnam routes so geographic precision, Fishbone Street View rigor, Rev 6.1 architectural/road-edge realism, Rev 6.2 Belt 2-3 sightline & natural horizon blending, TOE3 asset reuse, neutrality, Mobile-Only DLC hygiene, and 60 FPS budgets stay 100% consistent.

## 0. Fast-Boot Context Read (MANDATORY Before Starting Any Km)
1. Read `docs/studio/MAP_PRODUCTION_STANDARD.md` — check the **Live Per-Km Progress & `connector_out` Handoff Table** for exact `s_m`, `pos`, `tangent`, `yaw_rad`, `profile`, `width_m`, and the `171`-GLB / `59`-PBR core catalog (`v0.2.10` Rev 6.2 baseline).
2. Read `docs/studio/DECISIONS/0008-real-world-vietnam-map-architecture.md` and `docs/studio/PROJECT_STATE.md`.
3. Run `python -B tools/ci/static_audit.py` to confirm `GREEN < 100 MB` Base mobile size and `0` errors.

## 1. Non-Negotiable Visual, TOE3, Depth & Horizon Invariants (CI-Enforced)
- **ZERO Retro Boxes & ZERO Pillow Cartoon Facades:** `"city_blocks": []` and `"treeline_curtains": []`. Base PBRs come strictly from `Nano Banana` (1 subagent at a time) + `Poly Haven CC0` (raw sheets in `_staging/world_vn_pbr_src/` — `0 B` in `assets/`).
- **3-Belt Deep Corridor (`~165 m`), Belt 2-3 Sightline Blocking & Natural Horizon Breaking (`ADR-0008 Rev 6.2`):**
  - **Belt 1 (`0 - 40 m`):** Street-View frontage, live POIs, fences, bus stops, poles & wires. **ZERO identical un-tinted building GLBs side-by-side.**
  - **Urban/KCN Belt 2-3 Sightline Blocking (`corridor_kit.fill_belt23_sightlines`):** Snap Belt 2 (`40 - 95 m`) to real Overture/OSM footprints & `yaw_rad`, then fill lateral gaps across Belt 2 & Belt 3 (`95 - 165 m`) with staggered MultiMesh clusters (`kit_vn_belt2_neighborhood_block`, `kit_vn_belt3_cluster_urban`, `kit_vn_belt3_kcn_industrial_cluster`, `forest_vn_hill_grove`, `forest_vn_bamboo_grove`, `kit_vn_riverbank_treeline_grove`, `0` road/river/OBB overlap) so `45-deg` oblique sightlines NEVER expose cardboard 2.5D ribbon feet.
  - **Open Lots / Rural / Riverbank / Pass Natural Horizon Breaking (`build_open_lot_horizon_breakers` + `make_natural_horizon_berm_fn`):** Lift outer DEM **`+4..12 m`** strictly outside **`|lat| >= 115 m`** (`0.0 m` inside `< 115 m`, `0` road/Belt 1-2 pokes), layer 2 staggered 3D forest/bamboo belts (`95 - 170 m`), paint `+0 DC` micro-landuse patches (`laterite_dirt`, `dry_meadow`, `gravel_yard`) breaking flat lawns, and place `25 - 85 m` grounding props (`kit_vn_corrugated_lot_fence`, `kit_vn_aggregate_yard_fence`, wild shrubs, `prop_vn_hv_lattice_pylon`, `prop_vn_telecom_tower_lattice`).
  - **Soft `Horizon25DBackdrop` Blending (`Rev 6.2`):** Keep `HorizonMidRibbon` **`>= 400 m`** with **`haze_factor >= 0.55`**; enforce physical albedo (`sRGB <= 0.85`), weathered ivory markings & soft `shadow_blur >= 1.25`.
- **TOE3 Regional Trim-Sheet, Architectural Realism & 70-80% Reuse (`ADR-0008 Rev 6.1/6.2` — `seg_02+`):**
  - Reuse **70-80%** of the `171`-GLB & `59`-PBR core library (incl. Rev 6.2 `forest_vn_bamboo_grove` + `kit_vn_corrugated_lot_fence`). Organic `.pck` growth is permitted whenever regional landmarks, modular kits, or trim-sheets elevate realism (`< 1.8 GiB` cap; Base `< 100 MB GREEN`).
  - All `stage >= 8` architectural/hero/modular GLBs MUST apply `bake_vertex_ao_and_dirt()` (`0.0-0.8 m` dirt `0.62 -> 1.00` + crevice AO in `COLOR_0`), `apply_bevel_weighted_normals()` (1-seg Bevel + Weighted Normals), **3D Recessed Windows (`12-18 cm` + frame/sill + reflective glass `roughness <= 0.12`, CI `<= 0.16`, matte plaster `>= 0.80`)**, metric Trim-Sheet UVs, and Hybrid Organic Pipeline (`search_assets` CC0 + `generate_3d` -> Decimate/Retopo/Bake Normal+AO+Spherical Normals, 0-brand/0-political).
- **TOE3 Foliage & Roadside Edge-Softening (`ADR-0008 Rev 6.1`):**
  - Share `vn_foliage_atlas_rgba.png` + `512x512` `vn_verge_grass_atlas_rgba.png` (`~0.17 MB` ETC2, alpha-dilated) + 3 tuft GLBs (`grass_vn_toe3_verge_tuft_a/b`, `shrub_vn_toe3_verge_weed_c`) with Spherical Normals (`>= 85%@0.65`) + tight leaf cards + `meshes/generate_lods=false` on `stage >= 8` foliage `.glb.import`.
  - **Mandatory `verge_clutter` on `seg_02+` (CI):** Emit `"verge_clutter": {"enabled": true, "types": [...]}` (`RoadsideVergeScatter.gd`, `<= 2-4 DC`, `0` asphalt intrusion), inverted `COLOR.a` road-edge wear (`0.55` curbed vs `0.05` open shoulder), Ground Contact AO Skirts (`BuildingPlinthMesher.gd`), and **3-tier foliage** (`scale 0.85..1.18`, `tilt 1-4 deg`, random yaw, `tint_rgb [0.72..1.18]`).
- **STRICT Political & Commercial IP Neutrality (CI):** ZERO political/government/party/military/religious elements or flags; ZERO real brands/store/petrol/port names. Original VN names + neutral QCVN 41:2019 signs only.
- **QCVN 41:2019 Traffic Lights STRICTLY BEFORE (`TRUOC`) Intersections (CI):** Near side beside stop line (`arm_dot >= 0.999`, `led_dot >= 0.999`); clean `median_breaks` across crosswalks.
- **Mobile 60 FPS, Night Lighting & `[MAP_SEAM]` Budgets (`ADR-0008 Rev 6.2`):**
  - **Live Vulkan `medium` Targets:** `seg_01` Rev 6.2 **`<= 270 DC` / `<= 305k` 1P Prims**, `seg_02+` **`<= 290 DC` / `<= 310k` 1P Prims** (`< 350 DC` / `<= 360k` hard cap, `high <= 400 DC`, `VRAM <= 230 MB`), `0` self-culling Near/Med, `0` `[MAP_SEAM]` (`0` overlaps, `<= 25 mm` step, explicit boolean `flat_terrace`), `0` leaks, 5-state night-lighting invariants, and `A/A/A/A/A` 5-criteria visual QA.

## 2. Exact 6-Stage Per-Km Execution Workflow (`ADR-0008 Rev 6.2`)

### Stage A — Automated Geo Pipeline (`z18`/`z19`, Footprints, Surface Classifier) + Fishbone Street View + Vertical Profile Lock (HARD-GATED BY `pre_tool_guard.py`)
1. Run `python -B tools/map_pipeline/fetch_real_geo.py --seg <seg_id> --km <km_tag>` to generate `_staging/geo/<seg_id>_real_geo.json` (`schema_version: 2`, `±180 m` OSM side-roads & barriers, fused OSM + Overture PMTiles v3 + MS ML Belt 1/2 footprints with `yaw_rad`, `vertical_profile_lock` `max_join_dy_m = 0.000 m`).
2. Run `python -B tools/map_pipeline/fetch_city_satellite_osm.py --seg <seg_id> --km <km_tag>` for Esri **`z18`** corridor + targeted **`z19`** close-ups in `_staging/geo/satellite/` (`0 B` in `assets/` — `ADR-0006`) + `metric_<seg>_<km>.png`, `surface_<seg>_<km>.png`, and `_staging/geo/<seg>_<km>_surface_proposals.json`.
3. Dispatch `browser` subagent (Model `"flash"`) to capture **`>= 25 - 30+` real Mapillary 360-deg photos/km (`>= 800x500 px`, `8 - 12` stops)** covering Left/Right flanks (`>= 8` each) AND opposite direction (`>= 4`). **Fishbone ("Xuong Ca") Mandate (`seg_02+`):** turn **`50 - 150 m`** into every major T/X side road & Belt-2 collector (`>= 2-3` stops/branch), then archive into `_staging/geo/streetview_<seg>_<km>/` via `tools/map_pipeline/scouting_v6/archive_streetview.py`.

#### Fast-Capture Mapillary 360-deg Playbook cho `browser` subagent (Rut Stage A ~25 phut -> ~5 phut)
1. **Lock Viewport Immediately at Script Start:** `await page.setViewportSize({ width: 1280, height: 720 })` (avoids vertical crop and guarantees crisp `1024x576 >= 800x500 px` captures).
2. **Phase 1 — Batch `pKey` Harvest (`3-4` stops / 1 script):** Open `https://www.mapillary.com/app/?lat=${lat}&lng=${lng}&z=19&panos=true&dateFrom=2023-01-01` (`waitUntil: 'domcontentloaded'`), wait `2.5s`, probe-click a small offset grid around center `(640, 360)` until URL matches `pKey=(\d+)`.
3. **Phase 2 — Batch 4 Orthogonal Captures (`2-3` stops = `8-12` PNG / 1 script):**
   - Open `https://www.mapillary.com/app/?lat=${lat}&lng=${lng}&z=17&panos=true&dateFrom=2023-01-01&pKey=${pKey}&x=0.25&y=0.5&zoom=0&focus=photo`.
   - Wait for photo ready: `getByText(/Image by/i)` + `2.5s`.
   - Collapse mini-map with 1 fixed click: locate `[aria-label="Map"]` (or role `region` named `Map`); if `box.width > 100`, click `(box.x + 22, box.y + 22)` + wait `500 ms`.
   - Exact 90-deg CW horizontal drag (`+0.25` along `x`): `mouse.move(900, 360) -> mouse.down() -> mouse.move(380, 360, { steps: 10 }) -> mouse.up()` (`dx = -520 px` at `1280x720`) + wait `850 ms`.
4. **Hard Anti-Waste Rules:** **NEVER** use `ArrowRight` (does not rotate WebGL canvas) and **NEVER** make the `browser` subagent `read_file` all 80 images — only spot-check `1-2` landmark frames, then return the `pKey` list + `browser_sandbox/screenshots` path so the main agent archives via `archive_streetview.py` and inspects key frames.

4. Inspect `metric_<seg>_<km>.png`, `surface_<seg>_<km>.png`, `z19` close-ups, and key archived Street View frames via `read_file`; cross-check DEM + OSM `bridge`/`layer`/`embankment`/`cutting` against 2-way Street View slopes to lock the **Vertical Profile (`dy = 0.000 m`)**.
5. Write `docs/studio/blueprints/<seg>_<km>_streetview_blueprint.md` (`>= 3 KB`, real GPS, Stop table, Left/Right flanks, **Fishbone / Side-Road Survey**, **Vertical Profile Lock**, Hero & TOE3 reuse list). `pre_tool_guard.py` blocks writing any PBR/3D/corridor script until Stage A passes!

### Stage B — Minimal Regional PBR / Trim-Sheet Compilation (Only for New Biome or Hero Landmark)
1. Reuse existing `59` PBR maps (incl. `vn_verge_grass_atlas_rgba.png`) whenever possible (`+0` redundant textures on continuation kms!).
2. When a new biome, Hero Landmark, or regional trim-sheet elevates scenery realism (organic `.pck` growth permitted `< 1.8 GiB`): generate via `image-generator` **1 subagent at a time**, archive raw sheets in `_staging/world_vn_pbr_src/`, compile Square PoT `compress/mode=2, high_quality=false` (ETC2 `4.82 bpp`) maps into `assets/world_vn/textures/` (alpha-dilate all cutout RGBA sheets).

### Stage C — Parallel Shard Wave: Rev 6.1 Hero/Modular Blender 5.3 Assets + Engine Registration
- **Shard 1 (`art-blender-lead` — Sole Blender 5.3 MCP Lock):**
  - Use `tools/blender/world_vn/toe3_kit_utils.py` (`clear_blender_scene`, `bake_vertex_ao_and_dirt`, `apply_bevel_weighted_normals`, `build_recessed_window_cutout`, `make_reflective_glass_mat`, `apply_spherical_normals`, `build_tight_leaf_card_verts`, `export_toe3_glb`) — never call `read_factory_settings()`.
  - Model targeted Hero Landmarks, regional modular pieces (`COLOR_0` AO/dirt, 1-seg Bevels + Weighted Normals, 3D Recessed Windows + reflective glass `<= 0.12`), and hybrid organic clutter while reusing 70-80% of the `171`-GLB core library.
  - Import via `run_godot_guarded.ps1` (`--editor --quit`), **IMMEDIATELY run `git checkout -- project.godot`**, ensure `compress/mode=2` on textures & `meshes/generate_lods=false` on ALL `stage >= 8` foliage `.glb.import`, then run `verify_world_vn_assets.py` (`171` GLBs + `59` PBRs baseline, `verify_baked_vertex_ao`, `verify_reflective_glass_materials`, `100% PASS`) and inspect Cycles QA sheets via `read_file`.
- **Shard 2 (`eng-world-traffic` — Disjoint Whitelist, ALL files `<= 500` L):**
  - Register new Hero/Modular/Verge GLBs in Data-Driven `data/world_catalogs/*.json` / `SectorAssetCatalog.gd`, colliders, Ground Contact AO Skirts, and `RoadsideVergeScatter.gd` / `SectorAssetBatcher.gd` rules.

### Stage D — Modular Corridor Assembly & Bake (`ld-route-designer`)
1. **Archive & Hash Stage A Street View:** Run `python -B tools/map_pipeline/scouting_v6/archive_streetview.py --src <screenshots_dir> --dst _staging/geo/streetview_<seg>_<km> --manifest-json <manifest.json> --out-evidence-json <ev.json>` to copy/normalize captures, validate `>= 800x500 px`, dual-flank (`left/right >= 8`, `opp >= 4`), and Fishbone (`side_road >= 2` or note `>= 20` chars), and emit balanced unique `streetview_sha256_samples` + exact `survey_evidence` counts.
2. **Modular Corridor Builder (`tools/map_pipeline/corridor_kit/` — Mandatory for Km 03+):** Reuse `corridor_kit/{geometry,clearance,scenery,packaging}.py` instead of duplicating math/OBB/scenery/manifest code. Keep a thin orchestrator `build_<seg>_<km>.py` + `build_<seg>_<km>_*.py` helpers (`<= 500-700` L each) so `pre_tool_guard.py` `MAP_STAGE_SCRIPT_RE` guards every `km03+` file until Stage A completes. Never rewrite locked `seg_01` or `seg_02` Km 01-02 scripts.
3. **Rev 6.2 Corridor Assembly, Belt 2-3 Depth & Natural Horizon Breaking:**
   - Stitch flush (`dy = 0.000 m`) onto previous `connector_out`, translate footprints/side-roads via `connector_in_geo_offset_xz`, curate `paved_lots` (explicit boolean `flat_terrace`), place Belt 1-2 footprints with TOE3 Modular Kits + `0 B` `tint_rgb`, enable mandatory **`verge_clutter`**, apply **3-tier organic foliage variation**, and embed Rev 6.1/6.2 `survey_evidence` (`staging_archived: false`).
   - Enable soft outer DEM berms via `build_dem_heightfield(..., outer_berm_enabled=True)` or `make_natural_horizon_berm_fn()` (`+4..12 m` strictly outside `|lat| >= 115 m`, `0.0 m` inside `< 115 m`).
   - Call **`fill_belt23_sightlines()`** on urban/KCN spans (staggered `40-165 m` clusters, `0` road/river/OBB overlap) and **`build_open_lot_horizon_breakers()`** on open lots / rural / riverbank / pass zones (`95-170 m` 2-layer groves + `+0 DC` micro-landuse `laterite_dirt`/`dry_meadow`/`gravel_yard` + `25-85 m` fences/shrubs/pylons). Keep `horizon_25d_ribbons` **`>= 400 m`** & **`haze_factor >= 0.55`**.
4. Bake via `run_godot_guarded.ps1` running `res://tools/pipeline/bake_route_cache.gd -- --route <route_id>` (`0` errors, `0` orphans) and repack **Mobile-Only DLC** via `python -B tools/pipeline/build_dlc_packs.py --build-route-pck <route_id> --mode mobile --update-manifest` (`--verify-mobile-only` PASS).

### Stage E & F — Live Forward Mobile Vulkan Verification, Context Sync & Founder Review
1. Run all Python gates (`static_audit.py`, `test_studio_guards.py`, `verify_world_vn_assets.py`, `verify_bus_asset.py`, `build_dlc_packs.py --verify-pck ... --verify-mobile-only`) + Headless Godot CI suites + Live Forward Mobile Vulkan visual & 5-state night-lighting probes (inspecting every PNG via `read_file`).
2. Update `MAP_PRODUCTION_STANDARD.md` (`connector_out` table), `PROJECT_STATE.md`, `ARCHITECTURE_MAP.md`, `SPRINT_BOARD.md`, and publish a Side-by-Side Showcase Artifact (`UserFacing: true`, `RequestFeedback: true`). Hold commit/tag/push until Founder sign-off & unanimous 3-Pillar Read-Only QA!
