---
name: vietnam-map-production
description: Authoritative step-by-step SOP for building real-world Vietnamese highways, cities, landmarks, interactive Fuel/Repair/BOT POIs, and 3-Belt 150m TOE3-optimized scenery 1 km at a time in Bus Simulator Viet Nam (ADR-0008 Rev 6.0). Use whenever designing, scouting, modeling, assembling, baking, or auditing any km/sector of v0.2.x real-world maps.
---

# Vietnam Real-World Map Production SOP (`ADR-0008 Rev 6.0` — Founder-Locked Standard)

Follow this exact procedure for **every `1.0 km` stage** of `rt01_saigon_dalat` (`seg_02` -> `seg_09`) and all future real-world Vietnam routes so geographic precision, Fishbone Street View rigor, TOE3 asset reuse, political/IP neutrality, Mobile-Only DLC size, and mobile 60 FPS budgets remain 100% consistent across sessions.

## 0. Fast-Boot Context Read (MANDATORY Before Starting Any Km)
1. Read `docs/studio/MAP_PRODUCTION_STANDARD.md` — check the **Live Per-Km Progress & `connector_out` Handoff Table** for exact `s_m`, `pos`, `tangent`, `yaw_rad`, `profile`, `width_m`, and the `152`-GLB core catalog.
2. Read `docs/studio/DECISIONS/0008-real-world-vietnam-map-architecture.md` (`Rev 6.0`) and `docs/studio/PROJECT_STATE.md`.
3. Run `python -B tools/ci/static_audit.py` to confirm `GREEN < 100 MB` Base mobile size and `0` errors.

## 1. Non-Negotiable Visual, TOE3 & Architectural Invariants (CI-Enforced)
- **ZERO Retro Boxes & ZERO Pillow Cartoon Facades:** `"city_blocks": []` and `"treeline_curtains": []` in every sector JSON. Base PBR substrates MUST come from photorealistic sources (`Nano Banana` strictly 1 subagent at a time + `Poly Haven CC0` stored strictly in gitignored `_staging/world_vn_pbr_src/` — `0 B` in `assets/`).
- **3-Belt Deep Corridor (`~150 m` Each Flank):**
  - **Belt 1 (`0 - 40 m`):** Ultra-detail Street-View frontage, live POIs, fences, bus stops, poles & wires. **ZERO identical un-tinted building GLBs placed side-by-side.**
  - **Belt 2 (`40 - 95 m`):** Full 3D secondary residential/industrial blocks snapped to real Overture/OSM footprints & `yaw_rad`, connected side-road loops, tropical groves.
  - **Belt 3 (`95 - 160 m`):** Ultra-low-poly clusters (`<= 220` tris), woodland groves (`<= 320` tris), high-rise towers, plus 2-layer `Horizon25DBackdrop`.
- **TOE3 Regional Trim-Sheet + Modular Kit + 70–80% Reuse (`ADR-0008 Rev 6.0` — `seg_02+`):**
  - Reuse **70–80%** of the existing `152`-GLB & `56`-PBR core library (`assets/world_vn/`).
  - Create building/roof/shop variety via **Modular Kit assembly** (`assets/world_vn/modular/kit_toe3_*`) + **`0 byte` MultiMesh Vertex Color `tint_rgb`** (`SectorAssetBatcher.gd`) + shared `256x256` `vn_detail_micro_normal.png` (`~0.08 MB` VRAM) — DO NOT create `6-10` new PBR maps per km!
  - Model new bespoke GLBs strictly for iconic **Hero Landmarks** (`Tram BOT`, `Cau La Nga`, `Da Ba Chong`, `Deo Bao Loc`, `Doi che`, `Deo Prenn`, `TP. Da Lat`, etc.) and regional modular pieces, with at most **1–2 Regional Trim-Sheets per biome**.
- **TOE3 Foliage Standard (`tools/blender/world_vn/toe3_kit_utils.py`):**
  - Share at most `1-2` Foliage Atlases (`vn_foliage_atlas_rgba.png`), pre-fill `alpha == 0` with `(44, 82, 34)` + 18-pass dilation, disable `meshes/generate_lods=false` on every foliage `.glb.import`.
  - Apply **Spherical/Radial Normals** (`apply_spherical_normals()`, `>= 85%` crown verts `dot >= 0.65`) + **tight octagonal/hexagonal leaf cards** (`-22%` empty alpha overdraw) + neutral white `COLOR_0=(1,1,1,1)` for **`0 byte` per-tree `tint_rgb` variation (`[0.72..1.18]`)** in `SectorAssetBatcher.gd`.
- **STRICT Political & Commercial IP Neutrality (CI-Enforced):**
  - **ZERO Political / Government / Party / Military / Religious Elements or Flags.**
  - **ZERO Real Copyrighted Brands or Real Store/Petrol/Port Names.** Use 100% original everyday Vietnamese names + neutral QCVN 41:2019 signs.
- **QCVN 41:2019 Traffic Lights STRICTLY BEFORE (`TRUOC`) Intersections (CI-Enforced):** Near side beside white stop line (`arm_dot >= 0.999`, `led_dot >= 0.999`); clean `median_breaks` across crosswalks.
- **Mobile 60 FPS, Night Lighting & `[MAP_SEAM]` Budgets:**
  - `DC < 350` hard (`med` target `<= 270`, `high <= 400`), `1P Prims <= 360k` (`med` target `<= 290k`), `VRAM <= 230 MB`, `0` self-culling on Near/Med, `0` `[MAP_SEAM]` errors (`0` road overlaps, `<= 25 mm` step, explicit boolean `flat_terrace` on all `paved_lots`), `0` leaks, and full 5-state night-lighting invariants (`SunMoonLight` shadow OFF at night, `<= 1` central Bi-LED, `mirror_lights == 0`, streetlamp cap `1/2/3`, isolated cabin lights).

## 2. Exact 6-Stage Per-Km Execution Workflow (`ADR-0008 Rev 6.0`)

### Stage A — Automated Geo Pipeline (`z18`/`z19`, Full Side-Roads, Footprints, Surface Classifier) + Fishbone Street View + Vertical Profile Lock (HARD-GATED BY `pre_tool_guard.py`)
1. Run `python -B tools/map_pipeline/fetch_real_geo.py --seg <seg_id> --km <km_tag>` to generate `_staging/geo/<seg_id>_real_geo.json` (`schema_version: 2`, full `±180 m` OSM side-roads & barriers, fused OSM + Overture PMTiles v3 + Microsoft ML Belt 1/2 building footprints with `yaw_rad`, and `vertical_profile_lock` with `max_join_dy_m = 0.000 m`).
2. Run `python -B tools/map_pipeline/fetch_city_satellite_osm.py --seg <seg_id> --km <km_tag>` to download Esri **`z18`** full corridor + targeted **`z19`** junction/bridge/BOT close-ups into `_staging/geo/satellite/` (`0 B` in `assets/` — `ADR-0006`) and auto-render `metric_<seg>_<km>.png`, `surface_<seg>_<km>.png`, and `_staging/geo/<seg>_<km>_surface_proposals.json`.
3. Dispatch `browser` subagent (Model `"flash"`) to capture **`>= 25 - 30+` real Mapillary Street View photos/km (`>= 800x500 px`, `8 - 12` stops)** covering BOTH Left/Right flanks (`>= 8` each) AND opposite direction (`>= 4`). **Fishbone ("Xuong Ca") Mandate (`seg_02+`):** at every major T/X junction, side road, and Belt-2 collector with Mapillary coverage, turn **`50 - 150 m`** into the side road (`>= 2-3` stops/branch) and archive strictly into `_staging/geo/streetview_<seg>_<km>/`.
4. Visually inspect `metric_<seg>_<km>.png`, `surface_<seg>_<km>.png`, `z19` close-ups, and Street View photos via `read_file`. Cross-check DEM + OSM `bridge`/`layer`/`embankment`/`cutting` against 2-way Street View slopes to finalize the **Vertical Profile Lock (`dy = 0.000 m`)**.
5. Write `docs/studio/blueprints/<seg>_<km>_streetview_blueprint.md` (`>= 3 KB`, real GPS, Stop table, Left/Right flanks, **Fishbone / Side-Road Survey** section, **Vertical Profile Lock** section, Hero Landmark & TOE3 reuse list). `pre_tool_guard.py` blocks writing any PBR/3D/corridor builder script until all Stage A artifacts pass!

### Stage B — Minimal Regional PBR / Trim-Sheet Compilation (Only When Entering a New Biome or Hero Landmark)
1. Reuse existing `56` PBR maps whenever possible (`+0` new textures on urban/highway continuation kms!).
2. Only when entering a new biome (max `1-2` Regional Trim-Sheets per biome) or bespoke Hero signage: generate via `image-generator` **1 subagent at a time**, archive raw sheets in `_staging/world_vn_pbr_src/`, compile Square PoT `compress/mode=2, high_quality=false` (ETC2 `4.82 bpp`) maps into `assets/world_vn/textures/`.

### Stage C — Parallel Shard Wave: Targeted Hero/Modular Blender 5.3 Assets + Engine Registration
- **Shard 1 (`art-blender-lead` — Sole Blender 5.3 MCP Lock):**
  - Use `tools/blender/world_vn/toe3_kit_utils.py` (`clear_blender_scene`, `apply_spherical_normals`, `build_tight_leaf_card_verts`, `set_vertex_color`, `export_toe3_glb`) — never call `read_factory_settings()`.
  - Model ONLY genuine Hero Landmarks & regional modular pieces (reuse 70–80% of existing kit!).
  - Update & run `verify_world_vn_assets.py` (`100% PASS`), render Cycles QA into `_staging/world_vn_qa/` and inspect via `read_file`.
  - Import via `run_godot_guarded.ps1` (`--editor --quit`), **IMMEDIATELY run `git checkout -- project.godot`**, ensure `compress/mode=2` on textures & `meshes/generate_lods=false` on foliage `.glb.import`.
- **Shard 2 (`eng-world-traffic` — Disjoint Whitelist, ALL files `<= 500` L):**
  - Register new Hero/Modular GLBs, colliders, pads, and VIS rules in `SectorAssetCatalog.gd` / `SectorAssetBatcher.gd`.

### Stage D — Continuous Corridor Assembly & Bake (`ld-route-designer`)
1. Stitch flush (`dy = 0.000 m`) onto previous `connector_out`, translate WGS84 scouting footprints/side-roads using `vertical_profile_lock.connector_in_geo_offset_xz`, curate high-confidence `surface_proposals.json` lots into `paved_lots` (explicit boolean `flat_terrace`), place Belt 1–2 buildings at real `(cx, cz, yaw_rad)` using TOE3 Modular Kits + `0 byte` `tint_rgb`, and place `tint_rgb` foliage greens.
2. Embed complete Rev 6.0 `survey_evidence` per km (`blueprint_path`, `streetview_dir`, `streetview_stops >= 8`, `streetview_captures >= 25`, `dual_flank_verified: true`, `flank_left/right_captures >= 8`, `opposite_dir_captures >= 4`, `>= 8` real `streetview_sha256_samples`, `satellite_refs` incl. `z18` + `metric_*.png`, `geo_scouting_ref`, `side_road_captures >= 2` + `belt2_axis_captures` OR `side_road_survey_note >= 20` chars, `vertical_profile_lock`, `dem_source`, `staging_archived: false`).
3. Bake via `run_godot_guarded.ps1` running `res://tools/pipeline/bake_route_cache.gd -- --route <route_id>` (`0` errors, `0` orphans) and repack **Mobile-Only DLC** via `python -B tools/pipeline/build_dlc_packs.py --build-route-pck <route_id> --mode mobile --update-manifest` (`--verify-mobile-only` PASS).

### Stage E & F — Live Forward Mobile Vulkan Verification, Context Sync & Founder Review
1. Run all Python gates (`static_audit.py`, `test_studio_guards.py`, `verify_world_vn_assets.py`, `verify_bus_asset.py`, `build_dlc_packs.py --verify-pck ... --verify-mobile-only`) + all Headless Godot CI suites + Live Forward Mobile Vulkan visual & 5-state night-lighting probes (inspecting every PNG via `read_file`).
2. Update `MAP_PRODUCTION_STANDARD.md` (`connector_out` table), `PROJECT_STATE.md`, `ARCHITECTURE_MAP.md`, `SPRINT_BOARD.md`, and publish a Side-by-Side Showcase Artifact (`UserFacing: true`, `RequestFeedback: true`). Hold commit/tag/push until Founder sign-off & unanimous 3-Pillar Read-Only QA!
