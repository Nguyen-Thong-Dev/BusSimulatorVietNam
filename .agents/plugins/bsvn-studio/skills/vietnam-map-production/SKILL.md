---
name: vietnam-map-production
description: Authoritative step-by-step SOP for building real-world Vietnamese highways, cities, landmarks, interactive Fuel/Repair/BOT POIs, and 3-Belt 165m TOE3-optimized scenery 1 km at a time in Bus Simulator Viet Nam (ADR-0008 Rev 6.3). Use whenever designing, scouting, modeling, assembling, baking, or auditing any km/sector of v0.2.x real-world maps.
---

# Vietnam Real-World Map Production SOP (`ADR-0008 Rev 6.3` — Founder-Locked Standard)

Follow this exact procedure for **every `1.0 km` stage** of `rt01_saigon_dalat` (`seg_02` -> `seg_09`) and future real-world Vietnam routes so geographic precision, Fishbone Street View rigor, Rev 6.1-6.3 architectural/road-edge/riverbank realism, Belt-1 shadows on `medium`, contiguous VN frontage, 3D verticality, soft `>= 600 m` horizon blending, TOE3 reuse, neutrality, Mobile-Only DLC hygiene, and 60 FPS budgets stay 100% consistent.

## 0. Fast-Boot Context Read (MANDATORY Before Starting Any Km)
1. Read `docs/studio/MAP_PRODUCTION_STANDARD.md` — check **Live Per-Km Progress & `connector_out` Handoff Table** for exact `s_m`, `pos`, `tangent`, `yaw_rad`, `profile`, `width_m`, and **`196`-GLB / `64`-PBR** core catalog (`v0.2.14` Rev 6.3 baseline).
2. Read `docs/studio/DECISIONS/0008-real-world-vietnam-map-architecture.md` and `docs/studio/PROJECT_STATE.md`.
3. Run `python -B tools/ci/static_audit.py` to confirm `GREEN < 100 MB` Base mobile size and `0` errors.

## 1. Non-Negotiable Visual, TOE3, Depth, Riverbank & Horizon Invariants (CI-Enforced)
- **ZERO Retro Boxes & ZERO Pillow Cartoon Facades:** `"city_blocks": []` and `"treeline_curtains": []`. Base PBRs come strictly from `Nano Banana` (1 subagent at a time) + `Poly Haven CC0` (`_staging/world_vn_pbr_src/` — `0 B` in `assets/`).
- **3-Belt Deep Corridor (`~165 m`), Belt-1 Shadows on `medium`, Contiguous Frontage, Riverbanks, 3D Verticality & `>= 600 m` Soft Horizon (`ADR-0008 Rev 6.3`):**
  - **Belt 1 (`0 - 45 m`, Live Shadows ON on `medium` & `high`):** Pair contiguous 20-24 m shophouse rows (`kit_vn_shophouse_row_3u_a/b`, `kit_vn_shophouse_row_4u_low`) with VN street chaos props (`prop_vn_sidewalk_clutter_pots`, `prop_vn_sidewalk_awning_stall`, `prop_vn_rooftop_tank_ac_cluster`, `prop_vn_yard_guard_booth_cones`), live POIs, fences, bus stops, poles & wires. **ZERO identical un-tinted adjacent building GLBs.** `SectorAssetBatcher.gd` splits `bsvn_belt_tier == 1` (`belt <= 1` or `|lat| <= 46 m`, shadow ON on `medium` & `high`) vs `belt_tier >= 2` (OFF).
  - **Weathered `paved_lots` & Ground Contact AO (`+0 DC`):** `UrbanGroundLotMesher.gd` encodes `COLOR.a = 0.15` along concrete lot perimeters (`vn_road_asphalt.gdshader` renders 4.5 m slabs, oil/tire grime, cracks & edge moss on `medium` & `high`). `BuildingPlinthMesher.gd` emits deepened Contact AO (`AO_COLLAR_FLARE_M = 0.45`, `AO_COLLAR_HEIGHT_M = 0.22`) including terminal walls without blocking BOT/fuel/repair clearances.
  - **3-Layer Riverbanks (`[REV63_RIVERBANK]` CI-Enforced):** Every `river_polygons` entry MUST set `bank_style` (`mossy_rip_rap`, `concrete_seawall`, or `none`) -> `RiverbankRevetmentBuilder.gd` builds stone rip-rap/seawall embankments (`+1 DC`, `SHADOW_OFF`) + **`>= 4` riverbank reeds/hyacinth** (`foliage_vn_river_reeds_clump`, `foliage_vn_water_hyacinth_patch`) + wave-rippled bank canopy reflection in `vn_river_water.gdshader` (`0` SubViewports).
  - **Belt 2-3 Sightlines & 3D 5-18F Verticality (`[REV63_VERTICALITY]` CI-Enforced):** Snap Belt 2 (`40 - 95 m`) to footprints & `yaw_rad`, run `corridor_kit.fill_belt23_sightlines` (`>= 35/km` + `>= max(6, int(km*5))` `landuse_zones`), AND place **`>= 4` 3D verticality clusters/sector** (`kit_vn_midrise_cluster_6f`, `kit_vn_skyline_cluster_15f`, `kit_vn_kcn_vertical_silhouette`, `kit_vn_highrise_tower`, `kit_vn_highrise_bienhoa_grey` at `110 - 340 m`, `VIS 750 - 900 m`, `SHADOW_OFF`).
  - **Open-Lot Horizon Breakers:** Lift outer DEM **`+4..12 m`** strictly outside **`|lat| >= 115 m`**, layer 2 staggered forest/bamboo belts (`95 - 170 m`), paint `+0 DC` micro-landuse patches (`laterite_dirt`, `dry_meadow`, `gravel_yard`), and place `25 - 85 m` fences/shrubs/pylons.
  - **Soft `Horizon25DBackdrop` (`[REV62_HORIZON]` Rev 6.3):** Push `HorizonMidRibbon` **`>= 600 m`** (`650 - 750 m` target, `AUTO_RIBBON_MARGIN_M = 680 m`) with **`haze_factor >= 0.65`** (`0.68 - 0.78` target), top silhouette feather & bottom foot melt; enforce physical albedo (`sRGB <= 0.85`), crisp sunlight (`Day sun=2.30 / sky_c=0.48 / shadow_op=0.94`) & `medium` PSSM `100 m` / `shadow_blur = 0.95 >= 0.85`.
- **TOE3 Architectural Realism & 70-80% Reuse (`ADR-0008 Rev 6.1-6.3`, `seg_02+`):**
  - Reuse **70-80%** of **`196`-GLB & `64`-PBR** core library (`<= 36 MB` VRAM / `<= 38 MB` disk; organic `.pck` growth `< 1.8 GiB`, Base `< 100 MB GREEN`).
  - All `stage >= 8` architectural/hero/modular GLBs MUST apply `bake_vertex_ao_and_dirt()` (`COLOR_0` `0.62 -> 1.00`), `apply_bevel_weighted_normals()`, **3D Recessed Windows (`12-18 cm`, reflective glass `<= 0.12`, CI `<= 0.16`, matte plaster `>= 0.80`)**, metric Trim-Sheet UVs, and Hybrid Organic Pipeline (0-brand/0-political).
- **TOE3 Foliage & Roadside Edge-Softening (`Rev 6.1-6.3`):**
  - Share `vn_foliage_atlas_rgba.png` + `vn_verge_grass_atlas_rgba.png` + `vn_rev63_river_reeds_rgba.png` (alpha-dilated) + 3 tuft GLBs + 2 riverbank reeds/hyacinth GLBs with Spherical Normals (`>= 85%@0.65`) + `meshes/generate_lods=false` on ALL `stage >= 8` foliage `.glb.import`.
  - **Mandatory `verge_clutter` on `seg_02+` (CI):** `"verge_clutter": {"enabled": true, "types": [...]}` (`RoadsideVergeScatter.gd`, `<= 2-4 DC`), inverted `COLOR.a` road-edge wear (`0.55` curbed vs `0.05` open), Contact AO Skirts, and 3-tier foliage (`scale 0.85..1.18`, `tilt 1-4 deg`, `tint_rgb [0.72..1.18]`).
- **STRICT Political & Brand Neutrality (CI):** ZERO political/government/party/military/religious elements or flags; ZERO real brands. Original VN names + QCVN 41:2019 signs only.
- **QCVN Traffic Lights STRICTLY BEFORE (`TRUOC`) Intersections (CI):** Near side beside stop line (`arm_dot >= 0.999`, `led_dot >= 0.999`); clean `median_breaks`.
- **Mobile 60 FPS, Night Lighting & `[MAP_SEAM]` Budgets (`Rev 6.3`):**
  - **Live Vulkan `medium` Targets:** `seg_01`/`seg_02`/`seg_02b`/`seg_03+` **`<= 305 DC` / `<= 325k` 1P Prims** (`< 350 DC` / `<= 360k` hard cap, `high <= 400 DC`, `VRAM <= 230 MB`), `0` self-culling Near/Med, `0` `[MAP_SEAM]`, `0` leaks, 5-state night-lighting invariants (`SunMoonLight` shadow OFF at night, `0` mirror lights, streetlamp `1/2/3`, `CockpitDayFillLight == 0` at night), and `A/A/A/A/A` visual QA.

## 2. Exact 6-Stage Per-Km Execution Workflow (`ADR-0008 Rev 6.3`)

### Stage A — Geo Pipeline (`z18`/`z19`, Footprints, Surface Classifier) + Fishbone Street View + Vertical Profile Lock (HARD-GATED)
1. Run `python -B tools/map_pipeline/fetch_real_geo.py --seg <seg_id> --km <km_tag>` -> `_staging/geo/<seg_id>_real_geo.json` (`schema_version: 2`, `+/-180 m` side-roads, fused OSM + Overture + MS ML footprints, `vertical_profile_lock` `max_join_dy_m = 0.000 m`).
2. Run `python -B tools/map_pipeline/fetch_city_satellite_osm.py --seg <seg_id> --km <km_tag>` for Esri **`z18`** + targeted **`z19`** close-ups in `_staging/geo/satellite/` (`0 B` in `assets/`) + `metric_<seg>_<km>.png`, `surface_<seg>_<km>.png`, `_staging/geo/<seg>_<km>_surface_proposals.json`.
3. Dispatch `browser` subagent (Model `"flash"`) to capture **`>= 25 - 30+` Mapillary 360-deg photos/km (`>= 800x500 px`, `8 - 12` stops)** covering Left/Right (`>= 8` each) + opposite dir (`>= 4`). **Fishbone (`seg_02+`):** penetrate **`50 - 150 m`** into every major side road & Belt-2 collector (`>= 2-3` stops/branch), archive via `archive_streetview.py`.

#### Fast-Capture Mapillary 360-deg Playbook cho `browser` subagent (~5 phut/km)
1. **Lock Viewport:** `await page.setViewportSize({ width: 1280, height: 720 })` (`1024x576 >= 800x500 px`).
2. **Phase 1 — Batch `pKey` Harvest (`3-4` stops/script):** Open `https://www.mapillary.com/app/?lat=${lat}&lng=${lng}&z=19&panos=true&dateFrom=2023-01-01` (`domcontentloaded`), wait `2.5s`, probe-click around `(640, 360)` until URL matches `pKey=(\d+)`.
3. **Phase 2 — Batch 4 Orthogonal Captures (`2-3` stops = `8-12` PNG/script):**
   - Open `...&pKey=${pKey}&x=0.25&y=0.5&zoom=0&focus=photo`; wait `getByText(/Image by/i)` + `2.5s`.
   - Collapse mini-map: locate `[aria-label="Map"]` (or region `Map`); if `box.width > 100`, click `(box.x + 22, box.y + 22)` + wait `500 ms`.
   - Exact 90-deg CW drag: `mouse.move(900, 360) -> mouse.down() -> mouse.move(380, 360, { steps: 10 }) -> mouse.up()` (`dx = -520 px`) + wait `850 ms`.
4. **Anti-Waste Rules:** NEVER use `ArrowRight`; never `read_file` all 80 PNGs in the browser subagent — spot-check `1-2` frames and return `pKey`s + screenshot path.

4. Inspect `metric_<seg>_<km>.png`, `surface_<seg>_<km>.png`, `z19`, and key Street View frames via `read_file`; lock **Vertical Profile (`dy = 0.000 m`)**.
5. Write `docs/studio/blueprints/<seg>_<km>_streetview_blueprint.md` (`>= 3 KB`, GPS, Stop table, Left/Right, **Fishbone**, **Vertical Profile Lock**, Hero & TOE3 reuse list). `pre_tool_guard.py` blocks PBR/3D/corridor scripts until Stage A passes!

### Stage B — Minimal Regional PBR / Trim-Sheet Compilation (New Biome or Hero Landmark Only)
1. Reuse existing **`64` PBR maps** (incl. `vn_verge_grass_atlas_rgba.png` & Rev 6.3 street chaos / riverbank stone / river reeds) whenever possible (`+0` redundant textures!).
2. If a new biome/Hero requires PBRs: generate via `image-generator` **1 subagent at a time**, archive raw sheets in `_staging/world_vn_pbr_src/`, compile Square PoT `compress/mode=2, high_quality=false` (ETC2 `4.82 bpp`) maps into `assets/world_vn/textures/` (alpha-dilate RGBA cutouts).

### Stage C — Parallel Shard Wave: Rev 6.1-6.3 Blender 5.3 Assets + Engine Registration
- **Shard 1 (`art-blender-lead` — Sole Blender 5.3 MCP Lock):** Use `toe3_kit_utils.py` (never call `read_factory_settings()`). Model targeted Heroes/modular pieces (`COLOR_0` AO/dirt, 1-seg Bevels, 3D Recessed Windows + reflective glass `<= 0.12`), reusing 70-80% of **`196`-GLB** library. Import via `run_godot_guarded.ps1` (`--editor --quit`), **IMMEDIATELY run `git checkout -- project.godot`**, enforce `compress/mode=2` & `meshes/generate_lods=false` on foliage, run `verify_world_vn_assets.py` (`196` GLBs + `64` PBRs, `100% PASS`), and inspect Cycles QA sheets via `read_file`.
- **Shard 2 (`eng-world-traffic` — Disjoint Whitelist, ALL files `<= 500` L):** Register new GLBs in `data/world_catalogs/*.json`, colliders, Contact AO, Belt-1 shadow rules, `RoadsideVergeScatter.gd` / `RiverbankRevetmentBuilder.gd`.

### Stage D — Modular Corridor Assembly & Bake (`ld-route-designer`)
1. **Archive & Hash Street View:** Run `archive_streetview.py --src ... --dst _staging/geo/streetview_<seg>_<km> --manifest-json ... --out-evidence-json ...`.
2. **Modular Corridor Builder (`tools/map_pipeline/corridor_kit/`):** Reuse `corridor_kit/{geometry,clearance,scenery,packaging}.py`; keep thin `build_<seg>_<km>.py` + helpers (`<= 500-700` L each).
3. **Rev 6.3 Assembly:** Stitch flush (`dy = 0.000 m`) onto previous `connector_out`, curate weathered `paved_lots` (explicit boolean `flat_terrace`), place Belt-1 contiguous shophouse rows (`kit_vn_shophouse_row_*`) + VN street chaos props + TOE3 Modular Kits + `0 B` `tint_rgb`, enable `verge_clutter`, apply 3-tier foliage, tag every `river_polygons` with `bank_style` + `>= 4` reeds/hyacinth (`[REV63_RIVERBANK]`), enable outer DEM berms (`|lat| >= 115 m`), call `fill_belt23_sightlines()` + `build_open_lot_horizon_breakers()`, place `>= 4` 3D verticality clusters (`[REV63_VERTICALITY]`), and keep `horizon_25d_ribbons` **`>= 600 m`** (`650-750 m`) & **`haze_factor >= 0.65`**.
4. Bake via `run_godot_guarded.ps1` running `res://tools/pipeline/bake_route_cache.gd -- --route <route_id>` (`0` errors, `0` orphans) and repack **Mobile-Only DLC** via `python -B tools/pipeline/build_dlc_packs.py --build-route-pck <route_id> --mode mobile --update-manifest` (`--verify-mobile-only` PASS).

### Stage E & F — Live Forward Mobile Vulkan Verification, Context Sync & Founder Review
1. Run Python gates (`static_audit.py`, `test_studio_guards.py`, `test_corridor_kit.py`, `verify_world_vn_assets.py`, `verify_bus_asset.py`, `build_dlc_packs.py --verify-pck ... --verify-mobile-only`) + Headless Godot CI suites (`[30/30]`) + Live Forward Mobile Vulkan visual & 5-state night-lighting probes (inspecting every PNG via `read_file`).
2. Update `MAP_PRODUCTION_STANDARD.md` (`connector_out`), `PROJECT_STATE.md`, `ARCHITECTURE_MAP.md`, `SPRINT_BOARD.md`, and publish Side-by-Side Showcase Artifact (`UserFacing: true`, `RequestFeedback: true`). Hold commit/tag/push until Founder sign-off & unanimous 3-Pillar Read-Only QA!
