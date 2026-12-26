---
name: vietnam-map-production
description: Authoritative step-by-step SOP for building real-world Vietnamese highways, cities, landmarks, interactive Fuel/Repair POIs, and 3-Belt 150m photorealistic scenery 1 km at a time in Bus Simulator Viet Nam (ADR-0008 Rev 5.2). Use whenever designing, scouting, modeling, assembling, baking, or auditing any km/sector of v0.2.x real-world maps.
---

# Vietnam Real-World Map Production SOP (`ADR-0008 Rev 5.2` — Founder-Locked Standard)

Follow this exact procedure for **every `1.0 km` stage** of `rt01_saigon_dalat` (`seg_01` -> `seg_09`) and all future real-world Vietnam routes so visual quality, real-world field survey rigor, road geometry, political/IP neutrality, and mobile 60 FPS budgets remain 100% consistent across sessions and fresh chat tabs.

## 0. Fast-Boot Context Read (MANDATORY Before Starting Any Km)
1. Read `docs/studio/MAP_PRODUCTION_STANDARD.md` — check the **Live Per-Km Progress & `connector_out` Handoff Table** to get the exact starting station (`s_m`, world `pos`, `tangent`, `yaw_rad`, `profile`, `width_m`), existing `80+` GLB catalog, and next target km.
2. Read `docs/studio/DECISIONS/0008-real-world-vietnam-map-architecture.md` (Rev 4, Rev 5, Rev 5.1 & Rev 5.2) and `docs/studio/PROJECT_STATE.md`.
3. Verify current mobile asset payload via `python -B tools/ci/static_audit.py` (`GREEN < 100 MB` | `AMBER 100-124 MB` | `RED >= 125 MB` mandatory Asset-Only `.pck` offload per `ADR-0002`).

## 1. Non-Negotiable Visual & Architectural Invariants (CI-Enforced)
- **ZERO Retro Boxes & ZERO Cardboard Walls:** Every sector JSON MUST have `"city_blocks": []` and `"treeline_curtains": []`. Never emit stretched 6-face procedural house cubes or flat tree walls.
- **ZERO Pillow Cartoon Facades:** All architectural, metal, concrete, tile, asphalt, brick, and foliage substrates MUST come from photorealistic PBR sources (1-at-a-time **Nano Banana** flat orthographic 2x2 sheets + **Poly Haven CC0** photogrammetry scans with real `nor_gl` & `arm`, stored strictly in gitignored `_staging/world_vn_pbr_src/` — **0 B** in `assets/`). Python/Pillow is restricted strictly to normal/ORM derivation, foliage edge-dilation, and crisp Vietnamese lettering blended onto weathered metal substrates.
- **3-Belt Deep Corridor (`~150 m` Each Flank):**
  - **Belt 1 (`0 - 40 m` from road edge):** Ultra-detail Street-View-accurate 3D landmarks, shopfronts, petrol stations, repair bays, dealerships, machinery yards, fences, bus stops, billboards, utility poles & sagging wires. **ZERO adjacent duplicate building GLBs in Belt 1!**
  - **Belt 2 (`40 - 95 m`):** Full 3D secondary residential rows, industrial factories/warehouses, connected paved side roads/loops, and dense tropical tree groves.
  - **Belt 3 (`95 - 160 m`):** Ultra-low-poly sculpted architectural clusters (`kit_vn_belt3_cluster_urban.glb`, `<= 220` tris), fused multi-tree tropical woodland groves (`forest_vn_hill_grove.glb`, `<= 320` tris), high-rise towers, and construction tower cranes.
- **Cinema-Grade Anti-Repetition (`+25 - 30` New Bespoke 3D GLBs per `1 km`):**
  - Model almost every major roadside frontage block, landmark, factory, yard, gate, and shop row as its own bespoke Blender 5.3 3D GLB (real recessed windows/doors, 3D balconies/railings, sloped awnings, pitched terracotta/Thai/corrugated roofs, AC condensers, Inox tanks, parked machinery/trucks).
  - Share `2 - 4` compact Square PoT VRAM PBR atlases across each 1 km's new GLBs (`<= 5.5 MB` new VRAM per km) so silhouettes are 100% unique without blowing GPU VRAM.
  - **STRICT Political & Commercial IP Neutrality (`ADR-0008 Rev 5.1` — MANDATORY FROM STAGE 3 ONWARD, CI-Enforced):**
    - **ZERO Political / Government / Party / Military / Religious Elements:** NEVER include political buildings (`UBND`, Party offices, police stations, military barracks, propaganda arches/banners), national/party flags, red banners, political slogans, or religious/sensitive symbols anywhere on the route, signage, billboards, or 3D models. Omit real-world political zones cleanly or substitute everyday neutral Vietnamese civil residences, shops, green parks, or trees.
    - **ZERO Real Copyrighted Brands or Real Store/Petrol/Port Names:** NEVER copy real-world commercial brand names, logos, trademarked fuel chains (`Petrolimex`, `PVOIL`, `Saigon Petro`, `COMECO`, `Shell`, etc.), shipping lines (`Gemadept`, `Maersk`, `MSC`, etc.), vehicle/tire/oil/drink brands (`Castrol`, `Red Bull`, `Thaco`, `Hyundai`, `Maxxis`, `J&T Express`, etc.), or real business/factory names from Street View! Always name every gas station, port, garage, shop, eatery, warehouse, and billboard with **100% natural, everyday original Vietnamese names** (e.g., `Tram Xang Dau Nam Dong`, `Bai Container Tan Phuc`, `Cang Hang Hoa Ben Song`, `Gara Co Khi Minh Tam`, `Mam Vo Xe Tai Hoa Binh`, `Com Binh Dan Dong Que`, neutral QCVN geography & road-safety signs). Keep authentic Vietnamese architectural silhouettes and everyday street colors while keeping every brand/name 100% original and commercial-safe (`ADR-0006`).
- **QCVN 41:2019 Traffic Lights STRICTLY BEFORE (`TRUOC`) Every Signalized Intersection:**
  - Every `prop_vn_traffic_light` MUST sit on the approaching near side right beside the white stop line (`s_signal = s_junction - 16..20 m` for northbound `+s`; `s_signal = s_junction + 16..20 m` for southbound `-s`) with `-X` cantilever arm reaching inward over approaching lanes (`arm_dot >= 0.999`) and `+Z` 7-seg LED countdown lenses facing squarely into oncoming drivers (`led_dot >= 0.999`) — **NEVER behind the intersection!**
  - Every crosswalk across a divided boulevard MUST open a clean median break (`median_breaks`) so concrete medians never slice through zebra stripes.
- **Live Functional POIs & Connected Side Roads:**
  - Real roadside fuel stations (`FuelPadTrigger`), repair garages (`RepairBayTrigger`), terminals (`RestBayTrigger`), and future BOT toll plazas (`BotLaneTrigger`) MUST have drivable paved ingress/egress aprons or connected side-road loops AND strictly overhead-open drive-through hero colliders (`SectorAssetBatcher.gd`) + flattened DEM hero pads (`DemTerrainMesher.gd`).
- **Mobile 60 FPS Performance Budgets (`ADR-0008 Rev 5`):**
  - Live Forward Mobile Vulkan (`1280x720` & `19.5:9` `1560x720`):
    - **Draw Calls:** `< 350` (target `140 - 270`)
    - **1P Primitives:** `<= 330,000` (`GameConstants.MAX_PRIMITIVES_1P_WORLD_V2`)
    - **Direct VRAM:** `<= 230 MB` (`GameConstants.MAX_VRAM_720P_WORLD_V2_MB`)
    - **Spatial Chunking:** `SUBCHUNK_SPAN_M = 100.0` m in `SectorAssetBatcher.gd`
    - **RoadNetwork Self-Culling:** `0` failures on both `Near (0.72x)` and `Medium (1.0x)`
    - **Luminance:** Day & Sunset `< 5%` crushed black (`< 0.03` luma)
    - **Leaks:** `0` ObjectDB / Resource / Orphan node leaks

## 2. Exact 6-Stage Per-Km Execution Workflow

### Stage A — Real Street View (2-Direction / Dual-Flank) + Satellite + DEM Reconnaissance (HARD-GATED BY `pre_tool_guard.py`)
1. Compute exact GPS `(lat, lon)` waypoints every `50 - 100 m` along the target 1 km from `_staging/geo/<seg>_real_geo.json`.
2. Dispatch `browser` subagent (Model `"flash"`) to capture **`>= 25 - 30+` real 2024–2026 Mapillary Street View photos/km (`>= 800x500 px`) across `8 - 12` stops** covering **BOTH Left & Right flanks (`>= 8` captures each)** AND **opposite direction / opposite-lane captures (`>= 4`)**: whenever concrete medians, trucks, or trees occlude the far side from one carriageway, the scout **MUST switch to the opposite lane or reverse direction** before authoring the Blueprint! Archive PNGs strictly into gitignored `_staging/geo/streetview_<km>/` (**never** inside `assets/`).
3. Visually inspect the captured Street View photos AND Esri z17 satellite tiles (`_staging/geo/satellite/*z17*`) via `read_file`.
4. Write `docs/studio/blueprints/<seg>_<km>_streetview_blueprint.md` (`>= 3 KB`, containing real decimal Vietnam GPS coordinates, Markdown Stop table, explicit Left/Right flank plans, 25–30 new bespoke GLBs, 3-Belt flanks, BEFORE-intersection signals, and live POIs). **Real-time `pre_tool_guard.py` automatically DENIES writing any PBR, Blender 3D, or corridor builder script until all Stage A artifacts exist and pass validation!**

### Stage B — Photorealistic PBR Compilation
1. Generate `2 - 3` flat orthographic 2x2 PBR albedo sheets via `image-generator` **strictly 1 subagent at a time** (never launch multiple `image-generator` calls simultaneously — prevents HTTP 503 capacity errors!). Inspect each via `read_file` and archive raw outputs in `_staging/world_vn_pbr_src/`.
2. Compile Square Power-of-Two VRAM maps (`1024` albedo JPG, `512` OpenGL normal PNG, `256` ORM PNG, `256` emissive PNG) into `assets/world_vn/textures/` using `tools/blender/world_vn/compile_<km>_pbr_textures.py`.
3. **Foliage Anti-Magenta Mipmap Rule:** If editing any alpha-masked foliage atlas, ALWAYS pre-fill ALL `alpha == 0` pixels with deep tropical forest green `(44, 82, 34)` BEFORE running 18-pass color edge dilation so GPU mipmaps never bleed magenta at distance!
4. Visually inspect every compiled signage atlas via `read_file` to verify crisp Vietnamese diacritics and zero tile bleed.

### Stage C — Parallel Shard Wave: 3D Blender 5.3 Kit + Engine Updates
- **Shard 1 (`art-blender-lead` — Sole Blender 5.3 MCP Lock):**
  - Write `tools/blender/world_vn/build_<km>_photoreal_kit.py` (never call `bpy.ops.wm.read_factory_settings()`; use external relative `../textures/*.{jpg,png}` URIs; ground-seat `Y = 0.0`; opaque `doubleSided=false`; foliage `alphaMode=MASK` `doubleSided=true`; keep Belt 3 clusters `<= 220` tris & woodland groves `<= 320` tris).
  - Update `tools/blender/world_vn/verify_world_vn_assets.py` to validate ALL cumulative GLBs & textures (`100% PASS`).
  - Render Cycles QA contact sheets into `_staging/world_vn_qa/` and inspect via `read_file`.
  - Import new GLBs/textures into Godot 4.7.2 via `run_godot_guarded.ps1` (`--editor --quit --audio-driver Dummy --rendering-driver vulkan --rendering-method mobile`), **IMMEDIATELY run `git checkout -- project.godot`** (Godot editor quit rewrites `project.godot`!), set `meshes/generate_lods=false` on every foliage `.glb.import`, and re-run the quick import + `git checkout -- project.godot`.
- **Shard 2 (`eng-world-traffic` — Disjoint Whitelist, ALL files `<= 500` lines):**
  - Register all new GLBs, hero aliases & DEM pad rules in `world/map/SectorAssetCatalog.gd`, add overhead-open drive-through colliders & hero night lamps in `world/map/SectorAssetBatcher.gd` (zero colliders on Belt 3 / hill groves / cranes / barges), and add any new Street-View fence styles in `world/map/StreetDetailMesher.gd`.
  - Add any new zone speed limits in `core/GameConstants.gd`.

### Stage D — Continuous Corridor Assembly & Bake (`ld-route-designer`)
1. Remove the previous km's temporary turnaround barriers at `connector_out` and extend `build_<seg>_<km>.py` continuously to the new endpoint, placing the new temporary turnaround loop (`min_R >= 18.0 m`), 5 roadwork barriers, and exact `connector_out`.
2. Embed complete **`survey_evidence`** per km inside the sector JSON (`blueprint_path`, `streetview_dir`, `streetview_stops >= 8`, `streetview_captures >= 25`, `dual_flank_verified: true`, `flank_left_captures >= 8`, `flank_right_captures >= 8`, `opposite_dir_captures >= 4`, **`>= 8` real SHA-256 digests** in `streetview_sha256_samples`, `z17` `satellite_refs`, `dem_source`, `staging_archived: false` while active — verified byte-for-byte on local disk by `static_audit.py`!).
3. Enforce strict 2D SAT zero-overlap checks, road clearance checks (`>= 1.5 m`), zero Belt 1 adjacent duplicates, and exact `arm_dot >= 0.999` / `led_dot >= 0.999` BEFORE-intersection traffic light math.
4. Update `data/routes.json`, `route_manifest.json` (`4` evenly spaced `selectable: true` FreeDrive quick-spawn zones), and `core/Localization.gd` (100% VI/EN key parity, 0 emojis).
5. Bake via `run_godot_guarded.ps1` running `res://tools/pipeline/bake_route_cache.gd -- --route <route_id>` (`0` errors, `100%` valid MultiMeshes, `orphan_delta = 0`).

### Stage E — Live Forward Mobile Vulkan Visual & CI Verification
1. Update `tests/domains/test_v020_real_map_seg01.gd` (or segment domain test) to verify all live POIs (refuel, repair, rest, turnaround), grounding, zones, and Live Vulkan `DC < 350` & `1P Prims <= 330k`.
2. Run a 20+ shot Live Forward Mobile Vulkan probe (`1280x720` + `19.5:9` `1560x720`, Day + Sunset + Night, `RoadNetwork` self-culling on `Near 0.72x` & `Medium 1.0x`, `VRAM <= 230 MB`, `0` leaks).
3. Visually inspect **EVERY** captured Live Vulkan PNG via `read_file` and fix any floating prop, clipping, plain back-wall, or framing issue before proceeding.
4. Run all `5/5` Python gates (`static_audit.py`, `test_studio_guards.py`, `verify_world_vn_assets.py`, `verify_bus_asset.py`, `build_dlc_packs.py --validate-only`) + all `19/19` Headless Godot CI suites (`FAILED = 0`).

### Stage F — Living Context Sync, Founder Side-by-Side Review & Safe `_staging/` Cleanup
1. Update the **Live Per-Km Progress & `connector_out` Handoff Table** in `docs/studio/MAP_PRODUCTION_STANDARD.md` plus `PROJECT_STATE.md`, `ARCHITECTURE_MAP.md`, and `SPRINT_BOARD.md`.
2. Copy matched real Street View PNGs + Live Vulkan PNGs + Cycles QA sheets into the conversation artifact directory and publish a **Side-by-Side Real Street View vs In-Game Live Vulkan Showcase** (`UserFacing: true`, `RequestFeedback: true`).
3. **DO NOT commit, tag, or push to SideStore mid-segment** — wait for Founder visual sign-off on each 1 km and run full 3-Pillar Read-Only QA + single SideStore/APK release once the complete segment is approved.
4. **Safe `_staging/` Archival & Disk Cleanup (ONLY After Segment `DONE` + Explicit Founder Approval):**
   - Never delete raw Street View photos while a segment is still WIP (`staging_archived: false`).
   - Only AFTER the full segment passes 3-Pillar QA, is approved `DONE` by the Founder, AND the Founder explicitly confirms cleanup: delete temporary Vulkan/Cycles renders (`_staging/km*_vulkan_shots/`, `_staging/world_vn_qa/`), compress/archive or prune raw `_staging/geo/streetview_*` captures, and flip `"staging_archived": true` in that segment's `survey_evidence` entries (`static_audit.py` continues verifying Blueprints & SHA-256 metadata without failing on pruned `_staging/`).
   - **ALWAYS PRESERVE:** `docs/studio/blueprints/*.md`, `_staging/geo/*_real_geo.json`, and `_staging/world_vn_pbr_src/`!
