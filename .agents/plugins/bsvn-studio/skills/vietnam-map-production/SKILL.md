---
name: vietnam-map-production
description: Authoritative step-by-step SOP for building real-world Vietnamese highways, cities, landmarks, interactive Fuel/Repair/BOT POIs, and 3-Belt 150m TOE3-optimized scenery 1 km at a time in Bus Simulator Viet Nam (ADR-0008 Rev 6.1). Use whenever designing, scouting, modeling, assembling, baking, or auditing any km/sector of v0.2.x real-world maps.
---

# Vietnam Real-World Map Production SOP (`ADR-0008 Rev 6.1` — Founder-Locked Standard)

Follow this exact procedure for **every `1.0 km` stage** of `rt01_saigon_dalat` (`seg_02` -> `seg_09`) and all future real-world Vietnam routes so geographic precision, Fishbone Street View rigor, Rev 6.1 architectural/road-edge realism, TOE3 asset reuse, political/IP neutrality, Mobile-Only DLC hygiene, and mobile 60 FPS budgets remain 100% consistent across sessions.

## 0. Fast-Boot Context Read (MANDATORY Before Starting Any Km)
1. Read `docs/studio/MAP_PRODUCTION_STANDARD.md` — check the **Live Per-Km Progress & `connector_out` Handoff Table** for exact `s_m`, `pos`, `tangent`, `yaw_rad`, `profile`, `width_m`, and the `169`-GLB / `59`-PBR core catalog (`v0.2.8` baseline).
2. Read `docs/studio/DECISIONS/0008-real-world-vietnam-map-architecture.md` (`Rev 6.1`) and `docs/studio/PROJECT_STATE.md`.
3. Run `python -B tools/ci/static_audit.py` to confirm `GREEN < 100 MB` Base mobile size and `0` errors.

## 1. Non-Negotiable Visual, TOE3 & Architectural Invariants (CI-Enforced)
- **ZERO Retro Boxes & ZERO Pillow Cartoon Facades:** `"city_blocks": []` and `"treeline_curtains": []` in every sector JSON. Base PBR substrates MUST come from photorealistic sources (`Nano Banana` strictly 1 subagent at a time + `Poly Haven CC0`, raw sheets in gitignored `_staging/world_vn_pbr_src/` — `0 B` in `assets/`).
- **3-Belt Deep Corridor (`~150 m` Each Flank):**
  - **Belt 1 (`0 - 40 m`):** Ultra-detail Street-View frontage, live POIs, fences, bus stops, poles & wires. **ZERO identical un-tinted building GLBs side-by-side.**
  - **Belt 2 (`40 - 95 m`):** Full 3D secondary blocks snapped to real Overture/OSM footprints & `yaw_rad`, connected side-road loops, tropical groves.
  - **Belt 3 (`95 - 160 m`):** Ultra-low-poly clusters (`<= 220` tris), woodland groves (`<= 320` tris), skyline towers, plus 2-layer `Horizon25DBackdrop`.
- **TOE3 Regional Trim-Sheet, Architectural Realism & 70-80% Reuse (`ADR-0008 Rev 6.1` — `seg_02+`):**
  - Reuse **70-80%** of the existing `169`-GLB & `59`-PBR core library (`assets/world_vn/`). Organic Mobile-Only `.pck` growth is permitted whenever regional landmarks, modular kits, or trim-sheets elevate realism (`< 1.8 GiB` hard cap; Base `< 100 MB GREEN`).
  - All `stage >= 8` architectural/hero/modular GLBs MUST apply **`bake_vertex_ao_and_dirt()`** (`0.0-0.8 m` foot dirt `0.62 -> 1.00` + crevice AO in `COLOR_0`, CI-verified), **`apply_bevel_weighted_normals()`** (1-seg Bevel + native Weighted Normals), **3D Recessed Windows (`12-18 cm` + frame/sill + reflective sky glass `roughness <= 0.12`, CI `<= 0.16`, separated from matte plaster `>= 0.80`)**, and metric Trim-Sheet UVs. Organic props/clutter may use the **Hybrid Organic Asset Pipeline** (`search_assets` CC0 + `generate_3d` -> Blender Decimate/Retopo/Bake Normal+AO+Spherical Normals, strict `ADR-0006` neutrality).
- **TOE3 Foliage & Roadside Edge-Softening Standard (`ADR-0008 Rev 6.1`):**
  - Share `vn_foliage_atlas_rgba.png` (trees) + `512x512` `vn_verge_grass_atlas_rgba.png` (`~0.17 MB` ETC2, alpha-dilated) + 3 TOE3 grass/weed tuft GLBs (`grass_vn_toe3_verge_tuft_a/b`, `shrub_vn_toe3_verge_weed_c`), all with **Spherical/Radial Normals** (`>= 85%` `dot >= 0.65`) + tight octagonal leaf cards + `meshes/generate_lods=false` on every `stage >= 8` foliage `.glb.import`.
  - **Mandatory `verge_clutter` on `seg_02+` (CI-enforced):** Emit `"verge_clutter": {"enabled": true, "types": [...]}` (or `>= 10` tufts) so `RoadsideVergeScatter.gd` bakes `<= 2-4 DC` non-colliding, shadowless grass/weed MultiMeshes (`VISUAL_LAYER_WORLD_DETAIL`, `0` asphalt intrusion). Combine with `COLOR.a` dual-mode road-edge weathering (`0.55` urban curbed gutter vs `0.05` open shoulder laterite/gravel), Ground Contact AO Skirts (`BuildingPlinthMesher.gd`), and **3-tier organic foliage variation** (`scale 0.85..1.18`, `tilt 1-4 deg`, random yaw, `tint_rgb [0.72..1.18]`).
- **STRICT Political & Commercial IP Neutrality (CI-Enforced):** ZERO political/government/party/military/religious elements or flags; ZERO real copyrighted brands or real store/petrol/port names. Use 100% original everyday VN names + neutral QCVN 41:2019 signs.
- **QCVN 41:2019 Traffic Lights STRICTLY BEFORE (`TRUOC`) Intersections (CI-Enforced):** Near side beside white stop line (`arm_dot >= 0.999`, `led_dot >= 0.999`); clean `median_breaks` across crosswalks.
- **Mobile 60 FPS, Night Lighting & `[MAP_SEAM]` Budgets (`ADR-0008 Rev 6.1`):**
  - **Live Vulkan `medium` Targets:** `seg_01` **`<= 270 DC` / `<= 290k` 1P Prims**, `seg_02+` **`<= 290 DC` / `<= 310k` 1P Prims** (`< 350 DC` / `<= 360k` hard cap, `high <= 400 DC`, `VRAM <= 230 MB`), `0` self-culling Near/Med, `0` `[MAP_SEAM]` errors (`0` road overlaps, `<= 25 mm` step, explicit boolean `flat_terrace` on all `paved_lots`), `0` leaks, and full 5-state night-lighting invariants (`SunMoonLight` shadow OFF at night, `<= 1` central Bi-LED, `mirror_lights == 0`, streetlamp cap `1/2/3`, isolated cabin lights).

## 2. Exact 6-Stage Per-Km Execution Workflow (`ADR-0008 Rev 6.1`)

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
  - Model targeted Hero Landmarks, regional modular pieces (`COLOR_0` AO/dirt, 1-seg Bevels + Weighted Normals, 3D Recessed Windows + reflective glass `<= 0.12`), and hybrid organic clutter while reusing 70-80% of the `169`-GLB core library.
  - Import via `run_godot_guarded.ps1` (`--editor --quit`), **IMMEDIATELY run `git checkout -- project.godot`**, ensure `compress/mode=2` on textures & `meshes/generate_lods=false` on ALL `stage >= 8` foliage `.glb.import`, then run `verify_world_vn_assets.py` (`169` GLBs + `59` PBRs baseline, `verify_baked_vertex_ao`, `verify_reflective_glass_materials`, `100% PASS`) and inspect Cycles QA sheets via `read_file`.
- **Shard 2 (`eng-world-traffic` — Disjoint Whitelist, ALL files `<= 500` L):**
  - Register new Hero/Modular/Verge GLBs in Data-Driven `data/world_catalogs/*.json` / `SectorAssetCatalog.gd`, colliders, Ground Contact AO Skirts, and `RoadsideVergeScatter.gd` / `SectorAssetBatcher.gd` rules.

### Stage D — Modular Corridor Assembly & Bake (`ld-route-designer`)
1. **Archive & Hash Stage A Street View:** Run `python -B tools/map_pipeline/scouting_v6/archive_streetview.py --src <screenshots_dir> --dst _staging/geo/streetview_<seg>_<km> --manifest-json <manifest.json> --out-evidence-json <ev.json>` to copy/normalize captures, validate `>= 800x500 px`, dual-flank (`left/right >= 8`, `opp >= 4`), and Fishbone (`side_road >= 2` or note `>= 20` chars), and emit balanced unique `streetview_sha256_samples` + exact `survey_evidence` counts.
2. **Modular Corridor Builder (`tools/map_pipeline/corridor_kit/` — Mandatory for Km 03+):** Reuse shared helpers in `tools/map_pipeline/corridor_kit/` (`geometry`, `clearance`, `scenery`, `packaging`) instead of duplicating math/OBB/scenery/manifest code. Keep a thin orchestrator `build_<seg>_<km>.py` plus optional `build_<seg>_<km>_*.py` km-specific modules (`<= 500-700` L each) so `pre_tool_guard.py` `MAP_STAGE_SCRIPT_RE` blocks every `km03+` file until Stage A completes! Never rewrite locked `seg_01` or `seg_02` Km 01-02 scripts.
3. Stitch flush (`dy = 0.000 m`) onto previous `connector_out`, translate WGS84 footprints/side-roads via `vertical_profile_lock.connector_in_geo_offset_xz`, curate `surface_proposals.json` into `paved_lots` (explicit boolean `flat_terrace`), place Belt 1-2 buildings at real `(cx, cz, yaw_rad)` with TOE3 Modular Kits + `0 B` `tint_rgb`, enable mandatory **`verge_clutter`** (`enabled: true`, `>= 2` tuft types), apply **3-tier organic foliage variation**, and embed complete Rev 6.1 `survey_evidence` (`staging_archived: false`).
4. Bake via `run_godot_guarded.ps1` running `res://tools/pipeline/bake_route_cache.gd -- --route <route_id>` (`0` errors, `0` orphans) and repack **Mobile-Only DLC** via `python -B tools/pipeline/build_dlc_packs.py --build-route-pck <route_id> --mode mobile --update-manifest` (`--verify-mobile-only` PASS).

### Stage E & F — Live Forward Mobile Vulkan Verification, Context Sync & Founder Review
1. Run all Python gates (`static_audit.py`, `test_studio_guards.py`, `verify_world_vn_assets.py`, `verify_bus_asset.py`, `build_dlc_packs.py --verify-pck ... --verify-mobile-only`) + Headless Godot CI suites + Live Forward Mobile Vulkan visual & 5-state night-lighting probes (inspecting every PNG via `read_file`).
2. Update `MAP_PRODUCTION_STANDARD.md` (`connector_out` table), `PROJECT_STATE.md`, `ARCHITECTURE_MAP.md`, `SPRINT_BOARD.md`, and publish a Side-by-Side Showcase Artifact (`UserFacing: true`, `RequestFeedback: true`). Hold commit/tag/push until Founder sign-off & unanimous 3-Pillar Read-Only QA!
