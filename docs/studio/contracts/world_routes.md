# Contract 3 — World Streaming, Pre-Baked Routes, World PBR Shaders & Traffic Hooks

> **Active Version:** `0.2.23` | **Owners:** `eng-world-traffic`, `ld-route-designer`, `art-blender-lead`

---

## 1. Route Manifest & Geometry Data Contract (`data/routes.json`, `data/routes/*.json`)
Every route JSON (e.g. `res://data/routes/rt00_test_corridor.json`) conforms to:
- `id`: unique route ID (`"rt00_test_corridor"`, `"rt01_saigon_dalat"`, ...)
- `is_closed_loop`: `bool`
- `total_length_m`: `float` (`4536.85` for `rt00_test_corridor`)
- `control_points`: Array of `{ "x": float, "y": float, "z": float, "width_m": float, "bank_deg": float, "zone": String }` forming a smooth non-self-intersecting Catmull-Rom spline.
- `surface_features`: Array of `"speed_bump" | "washboard" | "asymmetric_pothole"` perturbations (`s_start`, `s_end`, `amplitude_m`, `wavelength_m`, `side`) applied 1:1 to both visual mesh vertices and `ConcavePolygonShape3D` collision faces.
- `zones`: Dictionary keyed by zone ID (`"yard"`, `"bumps"`, `"mountain"`, `"highway"`) with `{ "label_vi": String, "s_m": float, "lateral_offset_m": float, "speed_limit_kmh": int }` (`30/50/50/80` for `rt00_test_corridor`, falling back to `GameConstants.ZONE_SPEED_LIMITS_KMH`).
- `pois` (`v0.1.23`, optional — auto-synthesized from `zones` if absent in DLC routes): Array of `{ "id": String, "kind": "terminal"|"fuel"|"bot"|"pass"|"hazard", "label_vi": String, "label_en": String, "s_m": float, "x": float, "z": float, "zone_id": String }` rendered by `HudFullRouteMap.gd`.
- `props`: Array of roadside QCVN 41:2019 signs, guardrails, chevrons, convex mirrors, slalom cones, lamp posts, and tropical foliage (`alphaMode=MASK`).
- **DLC Readiness (`v0.1.17+`):** Optional `"dlc_pack_id": String` and `"baked_cache_path": String` in `data/routes.json` so `DataCatalog` + `DLCManager` resolve expansion routes cleanly from mounted `.pck` packs.

---

## 2. Pre-Baked 16-Subchunk Binary Route Cache (`world/RoadBuilder.gd`, `tools/pipeline/bake_route_cache.gd`)
- `tools/pipeline/bake_route_cache.gd` pre-bakes routes into `res://assets/routes_baked/<route_id>.scn` (`rt00_test_corridor.scn` = `2.32 MB`, mounts in `~255-346 ms` vs `2,053 ms` procedural build).
- **Indexed Surfaces & Collision:** Uses `SurfaceTool.index()` before `generate_normals()`/`generate_tangents()`, paired with exact 1:1 `ConcavePolygonShape3D` road collision and shared prop `Shape3D` colliders (`LAYER_ROAD_TERRAIN` / `LAYER_STATIC_PROPS`).
- **Headless MultiMesh Persistence (`BUG-V0111-P1-001` Invariant):** Because `--headless` (`RenderingServerDummy`) zeroes `multimesh_get_buffer()` during `ResourceSaver.save()`, `RoadBuilder` builds explicit 12-float `3x4` row-major `PackedFloat32Array` buffers and world `AABB`s on CPU, stores `"bsvn_mm_buffer"` + `"bsvn_mm_aabb"` metadata on every `MultiMeshInstance3D`, and restores them in `_rebind_baked_world_tree()`.
- **16 Spatial Sub-Chunks (`4` per zone):** Zero-seam (`0.000mm`) visual partitioning (`3..6/16` visible per frame) preserving `RoadSurface_yard`, `RoadSurface_highway`, and `Zone_<zone>` node naming, paired with hardware `visibility_range_end` (`180-320m` props/curbs/markings, `520m` road/terrain, `0m` horizon) and `O(1)` local-cursor `get_nearest_route_progress()`.

---

## 3. Four-Zone Edge Geometry, World PBR Textures & Anti-Tiling Shaders
- **4-Zone Mountable Edges (`LAYER_ROAD_TERRAIN`, `13cm` 45-deg beveled curbs, zero wheel snags):**
  - `yard`: weathered concrete apron + `13cm` black-white curb + `2.4m` Terrazzo sidewalk clear of lamps (`+-13.8m`).
  - `highway`: anti-tiled asphalt + weathered Jersey concrete median + `13cm` outer curb & verge.
  - `bumps`: provincial asphalt + packed red-laterite/gravel shoulder blending into tropical olive grass.
  - `mountain`: asphalt + uphill concrete drainage gutter + red-laterite shoulder + 3-layer granite/laterite rock cliff (`inside_curve_fade` preventing inner-hairpin rock spurs per `BUG-V010-014`).
- **World PBR Texture Pack (`res://assets/textures/world/`, `14` textures, VRAM `compress/mode=2` square PoT + `mipmaps/generate=true` + `compress/normal_map=1` on normals):**
  - Asphalt: `asphalt_albedo.jpg`, `asphalt_normal.png`, `asphalt_rough_puddle.png` (`R=roughness, G=puddle, B=wear`).
  - Yard/Sidewalk/Curb: `yard_concrete_{albedo.jpg,normal.png}`, `sidewalk_terrazzo_{albedo.jpg,normal.png}`, `curb_concrete_albedo.jpg`.
  - Terrain/Cliffs: `grass_tropical_albedo.jpg` (desaturated olive), `dirt_laterite_albedo.jpg`, `rock_cliff_{albedo.jpg,normal.png}`, `terrain_detail_normal.png`.
- **Forward Mobile World Shaders (`res://shaders/`):**
  - `vn_road_asphalt.gdshader`: dual-scale macro/micro anti-tiling active on BOTH `medium` (`quality_tier >= 1`) and `high` (`2`), dry `roughness 0.75-0.88`, `normal_strength 0.50-0.55`, dynamic `wetness` `[0.0..1.0]` puddle reflections (`+0` extra DC).
  - `vn_terrain_splat.gdshader`: GPU 3-layer vertex-color splat (`R=laterite`, `G=olive grass`, `B=rock cliff`) with multi-scale anti-tiling on `medium` & `high`.
- **Foliage Rule (`BUG-V017-002`):** `prop_palm_tree.glb` uses `alphaMode=MASK` (`alphaCutoff=0.22`), `meshes/generate_lods=false`, `mipmaps/limit=3`, and `_reinforce_palm_tree_mesh()` so distant canopies stay lush `15-220m+`.

---

## 4. Frozen Runtime APIs & `v0.3.0` Traffic / Economy Extension Hooks
- **`RoadBuilder` (`world/RoadBuilder.gd`, Thin Facade -> `world/road/*`):** `build_route(route_id)`, `set_graphics_quality(quality)`, `set_wetness(wetness)`, `get_wetness()`, `get_nearest_route_progress(world_pos)`, `sample_spline_frame(s_m)`, `get_clear_lane_transform(s_m, lateral_m)`.
- **`WorldStreamer` (`world/WorldStreamer.gd`):** Streams active route (legacy `rt00` 16-subchunk mode + `v0.2.0` Async 3-Sector mode via `world/map/SectorStreamer.gd`), tracks player zone & wetness (`"wet_after_rain"` defaults to `0.85` when intensity `<= 0.0` per `AUDIT-V017-P2-02`), feeds `Main.gd` zone IDs for `VehiclePhysics.set_road_zone_id()`, and exposes route polyline to `DrivingHUD` 2D Mini-Map & `HudFullRouteMap`.
- **`v0.3.0` Extension Hooks & Locked Pooling Budgets (`world/traffic/`, `world/economy/`, locked in `v0.2.9`):**
  - `TrafficManager`, `MotorbikeAI`, `VehicleAI`, `TrafficLights` consume `RoadGraph` directional lane centerlines + physics layers `LAYER_TRAFFIC_VEHICLE` (`1<<3`) and `LAYER_MOTORBIKE_AI` (`1<<4`) while strictly honoring `GameConstants` pooling & spatial-streaming ceilings: `TRAFFIC_MAX_POOLED_VEHICLES = 18`, `TRAFFIC_MAX_POOLED_MOTORBIKES = 28`, `TRAFFIC_SPAWN_RADIUS_M = 240.0`, `TRAFFIC_DESPAWN_RADIUS_M = 300.0`, `TRAFFIC_MAX_DRAW_CALLS = 24`, `TRAFFIC_AI_TICK_HZ = 20.0` (zero per-frame spawn/free allocations; subscribe to `EventBus.world_origin_rebased(delta, total_offset)`).
  - `TerminalBoarding`, `EconomyManager` consume `world/interact/` POI trigger zones (`LAYER_TOLL_AND_GATE`, `LAYER_INTERACT_TRIGGER`), `BusController.get_passenger_seat_anchors()`, `PASSENGER_MAX_POOLED_ACTORS = 24`, and `EventBus` economy signals (`toll_paid`, `passengers_boarded`, `route_completed`).

---

## 5. `v0.2.2` Real-World Map Engine v2 Contract (`ADR-0008 Rev 5.2`, `rt01_saigon_dalat` `5.20 km` `seg_01` Realism Overhaul + Asset-Only `.pck` DLC)
- **Dual-Mode & Asset-Only `.pck` Delivery:** Legacy Base route (`rt00_test_corridor`, `format_version = 1`) stays in Base `data/routes.json` (100% offline playable, `31.45 MB` `assets/` GREEN). Multi-sector real-world routes (`format_version = 2`, `data/route_manifests/rt01_saigon_dalat.json` + `data/routes/rt01_saigon_dalat/*` + `assets/routes_baked/rt01_saigon_dalat/*` + `assets/world_vn/*`) ship inside **`pack_rt01_saigon_dalat.pck`** (`61.01 MB`, `665` files, `0` code/shaders/binaries) and mount through `world/map/` submodules (`11` modules all `<= 500` L) behind `WorldStreamer` / `RoadBuilder` facades (`< 400` L each).
- **Hybrid Road Graph Schema (`world/map/RoadGraph.gd`):**
  - `nodes`: Array of `{ "id": String, "pos": [x, y, z], "kind": "waypoint"|"junction"|"roundabout"|"terminal"|"fuel"|"rest"|"bot"|"turnaround", "sector_id": String }`.
  - `edges`: Array of `{ "id": String, "from": String, "to": String, "profile": "express_6lane"|"frontage_2lane"|"urban_4lane"|"highway_4lane"|"ql20_2lane"|"pass_2lane"|"bridge_4lane"|"ramp_1lane"|"plaza_apron"|"side_road"|"turnaround_loop", "lanes_fwd": int, "lanes_rev": int, "width_m": float, "speed_limit_kmh": int, "control_points": [[x,y,z,bank_deg], ...], "bridge": bool, "is_mainline": bool }`.
  - `connector_out` / `sector_connectors`: Exact shared boundary `(node_id, edge_id, s_m, pos, tangent, yaw_rad, profile, width_m)` enforcing `0.000 mm` seam continuity (`seg_01` -> `seg_02`: `n_ml_5200`, `s = 5,200.0 m`, `[3762.94, 9.2, -3189.51]`, `yaw_rad = -0.8116`).
- **Async 3-Sector Streaming & Precision Guard (`world/map/SectorStreamer.gd`):**
  - Each sector bakes to an independent binary scene `res://assets/routes_baked/<route_id>/<sector_id>.scn` (`5.60 MB`, `1,128/1,128` valid MultiMeshes; `bsvn_mm_buffer` metadata invariant preserved).
  - Streams `[current - 1, current, current + 1]` via `ResourceLoader.load_threaded_request`, keeping at most `3` sectors instantiated in memory and freeing distant sectors cleanly (`0.00 MB` VRAM drift, `0` ObjectDB/Resource leaks).
  - Applies chunk-local/floating-origin precision guard whenever route extents exceed `8,000 m` from world origin.
- **Stage A Evidence & Photorealistic Asset Kit (`assets/world_vn/` — `ADR-0008 Rev 5.2`):**
  - `survey_evidence`: Required per-km provenance object inside every v2 sector JSON (`km01..km05` = `50` verified real `SHA-256` Street View digests, `>= 25` dual-flank/dual-direction captures `>= 800x500` per km, z17 satellite refs, 30m DEM range, git Blueprint `>= 3 KB`, `staging_archived` flag) enforced in real time by `pre_tool_guard.py` and in CI by `static_audit.py`.
  - `shaders/vn_terrain_splat_4l.gdshader`, `shaders/vn_river_water.gdshader` (`0` reflection SubViewports), `shaders/vn_traffic_countdown.gdshader` (`GREEN 25s -> YELLOW 3s -> RED 22s`, `0` SubViewports, `"bsvn_mm_custom"` metadata), `shaders/vn_horizon_25d.gdshader` (`2` DC unshaded alpha-scissor 2.5D horizon with Day/Sunset/Night haze & glowing night windows, `71` total warmed shaders).
  - **Shared Photorealistic World VN Kit (`assets/world_vn/`, `147` Blender 5.3 GLBs + `55` Square PoT VRAM PBR textures incl. `vn_horizon_25d_albedo.png`, `16.40 MB` disk / `~28.83 MB` est VRAM, verified 100% by `verify_world_vn_assets.py`):**
    - `43` bespoke Heroes, `56` Buildings/Industrial/Living-Port/Belt-3 clusters (incl. `kit_vn_alley_shophouse_row_a/b`, `kit_vn_belt2_neighborhood_block`, `kit_vn_port_container_canyon_5h`, `kit_vn_port_weighbridge_booth`), `11` `alphaMode=MASK` foliage GLBs (`meshes/generate_lods=false`), and `37` VN street/sidewalk/port/bridge props (incl. `prop_vn_underbridge_clearance_sign`, `prop_vn_port_quay_bollard_fender`, `prop_vn_port_trailer_convoy`; `100%` Stage 3-5 Brand-Free & Political-Free).
    - `SectorAssetCatalog.gd` (`355` L) centralizes all `147` GLB paths, `48` hero aliases, `29` DEM hero pads, VIS range overrides, and drive-through/overhead-open collider specs; `SectorAssetBatcher.gd` (`475` L) batches into `100 m` 2D spatial tiles (`SUBCHUNK_SPAN_M = 100.0`) with mirror-layer separation; `UrbanGroundLotMesher.gd` (`379` L) emits unified `260 m` 5-layer `paved_lots` & `scenic_roads`; `Horizon25DBackdrop.gd` (`346` L) emits `HorizonMidRibbon` + camera-tracking `1,350 m` `HorizonFarRing360`; `RiverBridgeBuilder.gd` (`439` L) emits smooth curved box-girders, curved parapets, sealed abutments & `1.30 m` vertical center-divider containment colliders.
  - **Locked Real-World Map v2 Budgets (`GameConstants.gd`):** `DC < 350` (both `1280x720` & `1560x720`), `1P Prims <= 360,000` (`MAX_PRIMITIVES_1P_WORLD_V2`), `Direct VRAM <= 230 MB` (`MAX_VRAM_720P_WORLD_V2_MB`), `0` `city_blocks`, `0` `treeline_curtains`, `100%` BEFORE-intersection QCVN traffic lights.
- **Field POI Interactivity (`world/interact/` & `EventBus`):**
  - `FieldInteractController.gd` (owns `FuelPadTrigger`, `RepairBayTrigger`, `RestBayTrigger`, `BotLaneTrigger`, `TurnaroundZone`; emits `EventBus.field_interact_available(active, info)` & `EventBus.field_interact_completed(trigger_id, kind, summary)`; listens to `EventBus.field_interact_requested(trigger_id, kind)`).
  - Exact frozen `info` dict keys: `{ "trigger_id": String, "kind": "fuel"|"repair"|"rest"|"bot"|"turnaround", "label_vi": String, "label_en": String, "action_vi": String, "action_en": String, "can_trigger": bool, "hint_vi": String, "hint_en": String }`.
  - `FuelPadTrigger`: when speed `<= 2.5 km/h` and parking brake ON -> allows live in-world diesel refuel (`ProfileState` fuel synced to `1.0`, VND cost deducted in realism mode if affordable or free fallback, pump feedback).
  - `RepairBayTrigger` (`ADR-0008 Rev 3`): when speed `<= 2.5 km/h` and parking brake ON inside a Gara bay -> allows live in-world coach repair (`VehiclePhysics` & `ProfileState` integrity synced to `1.0`, VND repair fee deducted if affordable or emergency-safe free fallback, service toast).
  - `RestBayTrigger`: when speed `<= 2.5 km/h` and parking brake ON -> allows bay check-in + advance time of day (`+6h` through `EnvironmentLighting`) & quick rest recovery.
  - `BotLaneTrigger`: approaching at `<= 35 km/h` smoothly lifts 3D barrier arm & emits `EventBus.toll_paid` + ETC beep.
  - `TurnaroundZone`: guides driver smoothly around `R >= 18 m` turnaround loop at active frontier sector end.
- **3-Ring Living City & Street-View Detail Sector Data Extension (`ADR-0008 Rev 2 + Rev 3` — Optional Sector JSON Fields):**
  - `landuse_zones`: Array of `{ "kind": "urban"|"industrial"|"green"|"water", "polygon_xz": [[x, z], ...] }` driving `DemTerrainMesher` urban concrete/paved splat (`COLOR.a`) vs tropical grass (`COLOR.g`).
  - `city_blocks` (`world/map/CityBlockMesher.gd`): Array of real OSM footprint extrusions `{ "x": float, "z": float, "w": float, "d": float, "h": float, "yaw_rad": float, "kind": "residential"|"industrial"|"commercial"|"highrise"|"container", "roof_tint": int, "s_m": float }` baked into `220 m` **2D spatial tiles** (`"t%d_%d"`, `VIS_RING2_M = 295 m`) for Ring 2 / ICD containers and `550 m` chunks (`VIS_RING3_M = 1350 m`) for Ring 3 high-rise skyline (`SHADOW_CASTING_SETTING_OFF`, incl. rooftop stainless water tanks & pastel VN palette).
  - `treeline_curtains`: Array of `{ "points_xz": [[x, z], ...], "height_m": float, "biome": "lowland"|"riverside"|"highland", "s_m": float }` rendered as continuous `alphaMode=MASK` foliage horizon walls (`400 m` chunks, `VIS_TREELINE_M = 1150 m`).
  - `metro_viaduct`: Optional `{ "points_xyz": [[x, y, z], ...], "deck_width_m": float, "pier_step_m": float, "station": { "pos": [x, y, z], "yaw_rad": float, "length_m": float } }` for elevated transit corridors (`VIS_VIADUCT_M = 720 m`, e.g., Metro Line 1 & Ga Suoi Tien along Xa Lo Ha Noi).
  - `crosswalks`, `median_breaks` & `median_planters`: Optional intersection zebra markings (with stop-lines), explicit median break spans (`+-10.5..18 m` open tapered concrete breaks so medians NEVER block crosswalks or side-road turns), and segmented natural boulevard median shrub beds (`180 m` 2D spatial road tiles, `VIS_RANGE_PLANTERS_M = 305 m`, `+0` extra collider cost).
  - `overhead_wires` (`world/map/StreetDetailMesher.gd`): Array of `{ "p0": [x,y,z], "p1": [x,y,z], "sag_m": float, "bundle": bool }` connecting consecutive utility poles with 3 medium-voltage wires + 1 thick sagging black VN telecom cable bundle (`160 m` 2D tiles, `4`-seg catenary, `VIS = 225 m`, `SHADOW_CASTING_SETTING_OFF`).
  - `fences` (`world/map/StreetDetailMesher.gd`): Array of `{ "kind": "bxmd_fence"|"industrial_wall"|"residential_wall", "points_xz": [[x,z], ...], "height_m": float, "collidable": bool }` framing terminal compounds, factories, repair garages, and residential yards logically instead of bare houses on open ground.
  - `road_details` (`world/map/StreetDetailMesher.gd`): Optional `{ "lane_arrows": [...], "box_junctions": [...], "bay_markings": [...], "storm_grates": [...] }` baking painted directional arrows, yellow hatched box junctions, herringbone terminal bus bays, and roadside storm grates (`SHADOW_CASTING_SETTING_OFF`, `0` extra colliders).

---

## 6. `v0.2.4` Seamless Unified Terrain, Zero-Overlap Junctions, Sealed Bridges & Plinths Contract (`seam_audit_version = 2`)
- **Unified Surface Field (`world/map/DemTerrainMesher.gd` `500` L):** `prepare()` runs once before `_build_road_network`; exposes `sample_base_terrain_y(x, z)` and `get_water_y_m()`. Applies `_apply_river_carve` FIRST so roads, flat port quays, hero pads, scenic roads (`-0.08 m`), and `junction_aprons` (`-0.14 m`, `6 m` taper) override riverbank depressions (preventing waterfront sink). Uses adaptive `8 m` near-road / `16 m` outer DEM with `0` collision holes (`DemNearTerrainCollision`) and no competing shoulder aprons.
- **Conforming Paved Lots vs Flat Terraces (`world/map/UrbanGroundLotMesher.gd` `437` L):** Every `paved_lots` entry carries an explicit boolean `"flat_terrace"` (`static_audit.py` `[MAP_SEAM]` enforced). Default `false` subdivides triangles (`<= 12 m` longest-edge bisection) conforming cleanly `+0.085 m` above the Unified Surface Field; `true` builds level slabs (plazas, port quays, fuel/repair bays) with deep vertical skirts (`skirt_m >= 5.0 m` on river quays) and `1:1` `UrbanFlatTerraceCollision` (`LAYER_ROAD_TERRAIN`).
- **Zero-Overlap Curved Junctions & Automatic MSE Approaches (`world/map/RoadJunctionMesher.gd` `360` L + `world/map/SectorBuilder.gd` `492` L):**
  - `junction_aprons`: Array of `{ "id": String, "material": "asphalt"|"concrete"|"yard_concrete", "polygon_xyz": [[x,y,z], ...], "curb_arcs": [...], "markings": [...] }` baked into `480 m` chunks + `1:1` `RoadJunctionCollision` (`LAYER_ROAD_TERRAIN`); `SectorBuilder.gd` suppresses outer white stripes & straight curbs/barriers cleanly across same-grade branch openings & aprons (`absf(oth["road_y"] - mp.y) < 1.20`).
  - `ElevatedApproachMSE`: Automatically encloses every non-bridge road segment where `road_y - sample_base_terrain_y > 0.45 m` with precast concrete retaining walls (`-3.5 m` embed), solid bottom soffits, end diaphragms, and `ElevatedApproachMSECollision` (`LAYER_STATIC_PROPS`, incl. `1.30 m` vertical deck-edge containment wall).
- **Zero-Void Sealed Bridge Abutments (`world/map/RiverBridgeBuilder.gd` `491` L):** Emits closed trapezoidal box-girder start/end diaphragm caps, massive `8.5 m`-long 6-face solid concrete abutments with world-scaled metric UVs (`0.22/m`), and `10.5 m` 6-face wing-walls (auto `0 deg` U-return beside urban frontage roads, `32 deg` flare on riverbanks) overlapping MSE walls (`0%` reverse-angle skybox void).
- **Batched Concrete Building Foundation Plinths (`world/map/BuildingPlinthMesher.gd` `168` L + `SectorAssetBatcher.gd` `498` L):** Automatically generates `480 m` tiled concrete foundation skirts (`-1.20 m` below uphill/downhill floor, `VISUAL_LAYER_COCKPIT`, `bsvn_mat_key = "median"`, `+0` VRAM, `0` physics cost, skipping drive-through canopies/gantries) sealing all sloped buildings.
- **Permanent CI & Runtime Regression Gates:** `tools/ci/static_audit.py` (`_check_seamless_v2_geometry` `[MAP_SEAM]` — `0` same-grade road overlaps, `<= 25 mm` apron step, explicit `flat_terrace` booleans, unit-tested in `tools/studio/test_studio_guards.py` `37/37`) + `tests/domains/test_v024_seamless_terrain_junctions.gd` (`6/6` checks, `[21/21]` in `.github/workflows/qa-headless.yml`).

---

## 7. `v0.2.9` Scaling Hardening Contract: Live Floating-Origin Rebase & Data-Driven World Catalogs
- **Live Floating-Origin Rebase (`> 8,000 m`, `GameConstants.ORIGIN_REBASE_THRESHOLD_M = 8000.0`):**
  - `SectorStreamer.check_and_rebase_origin(focus_pos)` validates `focus_pos.is_finite()`, evaluates horizontal XZ distance (`Vector2(focus_pos.x, focus_pos.z).length() > ORIGIN_REBASE_THRESHOLD_M`), shifts `_sectors_container.position += delta` (`delta = Vector3(-focus_pos.x, 0.0, -focus_pos.z)`), accumulates `route_world_offset -= delta`, updates shader `world_origin_offset` uniforms (`terrain_4l`, `river_water`, `horizon_25d`, `road_markings`, `terrain_splat`), and returns `delta`. `SectorStreamer.reset_world_origin()` cleanly resets `route_world_offset`, `_sectors_container.position`, and all shader uniforms back to `Vector3.ZERO` on trip restart or zone teleport.
  - `WorldStreamer` exposes `check_and_rebase_origin(focus_pos) -> Vector3`, `reset_world_origin() -> Vector3`, and `get_route_world_offset() -> Vector3`.
  - `Main.gd` invokes rebase in `_process()`, applying non-destructive `delta` shifts to `BusController.apply_origin_shift(delta)` -> `VehiclePhysics.apply_origin_shift(delta)` (preserving linear/angular velocity, gear, RPM, ECAS suspension via `PhysicsServer3D.body_set_state` + `CruiseAndDamage.shift_origin(delta)`), `CameraRig.apply_origin_shift(delta)`, `TripSessionTracker.shift_origin(delta)` (zero odometer jump or step drop), `FieldInteractController.set_world_origin_offset(total_offset)`, `DrivingHUD.set_world_origin_offset(total_offset)` (`HudMiniMap2D` + `HudFullRouteMap`), `_last_probe_update_pos += delta`, and emits `EventBus.world_origin_rebased(delta, total_offset)`. Both `Main.restart_trip()` and `_on_sandbox_teleport_requested()` call `_reset_world_origin_if_needed()` before querying zone spawn transforms.
- **Data-Driven World Asset Catalog (`res://data/world_catalogs/*.json` + `world/map/SectorAssetCatalog.gd`):**
  - `SectorAssetCatalog.gd` (`<= 250` L) loads and merges all `*.json` manifests under `res://data/world_catalogs/` via PCK-safe `ResourceLoader.list_directory()` (`base_props.json` in Base + per-route `rt01_world_vn.json`, `rt02_world_vn.json`, ... shipped inside each route `.pck`).
  - Exposes static cached query API (`get_asset_catalog()`, `get_hero_glb_map()`, `get_batch_glb_map()`, `get_hero_pad_rules()`, `get_building_keywords()`, `get_no_collider_keywords()`, `get_batch_skip_collider_keywords()`, `get_bridge_river_vis_keywords()`, `get_vis_range_overrides()`, `get_vis_range_hero_rules()`, `get_vis_range_batch_rules()`, `get_custom_box_colliders()`, `get_custom_cyl_colliders()`, `get_hero_aabb_box_specs()`, `get_hero_lamp_rules()`, `reload_catalogs()`, `get_loaded_catalog_paths()`) and refreshes automatically on `DataCatalog.reload_all()` / `DLC_MOUNTED`.
  - Adding `rt02..rt04` DLC packs never requires modifying Base GDScript.

---

## 8. `v0.2.11` Reusable 2-Level Sunken Underpass Contract (`world/map/UnderpassBuilder.gd`)
- **Optional Sector JSON Array (`sector_data["underpasses"]`):** Each entry specifies `{ "id": String, "edge_id": String, "s_start_m": float, "s_end_m": float, "roof_s_start_m": float, "roof_s_end_m": float, "surface_y_m": float, "clearance_m": float (>= 4.75), "width_m": float, "wall_thickness_m": float, "parapet_h_m": float, "roof_thickness_m": float, "ceiling_lights": bool }`, using `s_local` along `edge_id` (matching `bridge_spans`).
- **Watertight Geometry, Zero Dynamic Lights & DEM Carve:** `UnderpassBuilder.gd` (`393` L, `<= 3` DC, `SHADOW_CASTING_SETTING_OFF`, `0` dynamic lights) builds concrete U-trough walls (`0.35 m` inner safety curb plinth, outer open-ramp parapets + steel rails), covered roof slab (`surface_y_m - 0.02 m` top deck on `LAYER_ROAD_TERRAIN`, `>= clearance_m` soffit + QCVN yellow-black chevron portals on `LAYER_STATIC_PROPS`), and unshaded ceiling LED strips. `DemTerrainMesher.gd` (`496` L) marks sunken trough segments `_gnd_elev = 2` (zero surface funnel), skips near DEM quads inside the open/covered trough (`0` DEM pokes), and blends exterior DEM cleanly to `surface_y_m`. `SectorBuilder.gd` (`499` L) suppresses standard curbs/guardrails/outer-dividers inside trough spans.

---

## 9. `v0.2.14` Real-World Map Visual Realism Contract (`ADR-0008 Rev 6.3`)
- **Belt-1 Roadside Shadow Split (`world/map/{SectorAssetBatcher,SectorStreamer}.gd`):**
  - Splits shadow-eligible building MultiMeshes into `belt_tier == 1` (`belt <= 1` or `|lateral_m| <= 45 m`, tagged via `mmi.set_meta("bsvn_belt_tier", 1)`) vs `belt_tier >= 2` (`bsvn_belt_tier = 2`).
  - On BOTH **`medium`** and **`high`**, ALL Belt-1 roadside structures (`SHADOW_BELT1_KEYWORDS`: `shophouse`, `townhouse`, `house_`, `terrace`, `corner_`, `shop_`, `cafe_2f`, `eatery`, `showroom`, `kcn_factory`, `warehouse`, `garage`, `fuel_canopy`, `toll_canopy`, `port_office`, `container_stack`, `service_canopy`, `weighbridge`, `gantry_`, `bus_stop_shelter`) plus `tree_*`/`*palm*` cast real-time PSSM shadows (`100 m` on `medium`, `106 m` on `high`), while Belt 2/3 & small clutter stay strictly `SHADOW_CASTING_SETTING_OFF`.
  - Mobile `medium` soft target updated to `<= 305 DC` / `<= 325k` 1P Prims (`seg_01`/`seg_02`/`seg_02b`); hard ceilings remain strictly `< 350 DC`, `<= 360k` Prims, `<= 230 MB` 720p VRAM.
- **Boosted Ground Contact AO & Hero Wall Collars (`world/map/BuildingPlinthMesher.gd`):**
  - Widened/darkened Contact AO skirts (`AO_COLLAR_FLARE_M = 0.45`, `AO_COLLAR_HEIGHT_M = 0.22`, `COL_AO_INNER = 0.14`, `COL_AO_OUTER = 0.34`).
  - Splits `SKIP_PLINTH_BOX` vs `SKIP_AO_COLLAR` so terminal/showroom hero walls still receive ground-contact AO without ever blocking drive-through clearances.
- **Procedural Mossy Stone Riverbank Rip-Rap (`world/map/RiverBridgeBuilder.gd`):**
  - Optional `bank_style: "mossy_rip_rap" | "concrete_seawall" | "none"` on `river_polygons` (defaults to `"mossy_rip_rap"` on natural rivers/streams, skipping edges beneath `flat_terrace` quays and bridge decks). Emits `38-45 deg` sloped stone embankment skirts from `water_y - 0.65 m` to `water_y + 2.30 m` (`+1` batched DC per sector, `vn_rev63_riverbank_stone_{albedo,normal}`).
- **Paved Lots Edge Grime (`world/map/UrbanGroundLotMesher.gd`):**
  - Encodes `COLOR.a = 0.15` along outer polygon edges of `paved_lots` vs `COLOR.a = 1.0` interior so `vn_road_asphalt.gdshader` automatically renders damp edge dust/moss transitions (`+0` DC).
- **Dense Contiguous VN Frontage, River Reeds, 3D Verticality & `>= 600 m` Soft Horizon (`corridor_kit/scenery.py`, `Horizon25DBackdrop.gd`, `static_audit.py`):**
  - Contiguous 20-24 m multi-house shophouse row kits (`kit_vn_shophouse_row_*`), sidewalk/rooftop/yard chaos props (`prop_vn_sidewalk_*`, `prop_vn_rooftop_tank_ac_cluster`, `prop_vn_yard_guard_booth_cones`), riverbank reeds/hyacinth (`foliage_vn_river_reeds_clump`, `foliage_vn_water_hyacinth_patch`), and ultra-light 3D verticality clusters (`kit_vn_midrise_cluster_6f`, `kit_vn_skyline_cluster_15f`, `kit_vn_kcn_vertical_silhouette` at `110-340 m`, `VIS 750-900 m`, `SHADOW_OFF`).
  - `HorizonMidRibbon` pushed to `>= 600 m` (`650-750 m` target, `AUTO_RIBBON_MARGIN_M = 680.0`) with `haze_factor >= 0.65` (`0.68-0.78` target), enforced by `static_audit.py` (`[REV63_HORIZON]`, `[REV63_VERTICALITY]`).
  - `assets/world_vn/textures/` cap expanded cleanly from `30.00 -> 36.00 MB` (`+5` targeted PBRs -> `64` PBRs, disk `<= 38.00 MB`), while live 720p VRAM remains strictly `<= 230 MB` and Base `assets/` remains `< 100 MB GREEN`.

---

## 10. `v0.2.15` PBR Normal Quality, Hybrid 3D Vehicles & Machinery Contract (`ADR-0008 Rev 6.4`)
- **Anti-Crumpled-Paper PBR Normals (`[REV64_PBR_NORMAL]`, Hard CI Enforced):**
  - All 10 architectural `*_normal.png` maps MUST be compiled with bilateral/edge-aware noise suppression (`strength <= 0.9`, `mean_slope <= 0.08`), flattening paint blotches, rain stains, and JPEG grain while keeping only crisp architectural grooves, window reveals, and metal ribs.
  - Architectural wall GLB materials enforce `normalTexture.scale <= 0.45` (`0.25-0.40` plaster/paint walls, `0.45-0.55` corrugated roofs/brick; natural stone/bark exempted up to `0.65`).
  - `vn_detail_micro_normal.png` is kept subtle (`mean_slope <= 0.05`) and `SectorAssetBatcher.apply_shared_detail_normal()` MUST skip any atlas-mapped surface (`albedo_texture != null`) lacking `UV2` (`TEXCOORD_1`) so a `256x256` micro-normal NEVER stretches 1:1 over a full building.
  - All `*_normal.png.import` files in `assets/world_vn/textures/` and `assets/models/traffic/` MUST set `compress/high_quality=true` to eliminate 4x4 ETC2 oblique-sun block artifacts.
  - Stretched large-wall UVs (`>= 8 m` wide using `< 256 px` atlas patches, e.g. Suoi Linh corridor & Bon Nuoc warehouse `QA-V0210-P2-02`) are audited and remapped to metric UVs or clean subdivided panels.
- **Shared Base Traffic Vehicles (`assets/models/traffic/` — 7 Core `v0.3.0`-Ready Models in Base, `< 100 MB GREEN`):**
  - `traffic_vn_motorbike.glb`, `traffic_vn_sedan.glb`, `traffic_vn_suv_pickup.glb`, `traffic_vn_box_truck.glb`, `traffic_vn_flatbed_truck.glb`, `traffic_vn_container_tractor.glb`, `traffic_vn_coach_45.glb`.
  - Every model MUST use Hybrid 3D (`1,200 - 3,800` tris; target `1,500 - 3,500` tris), `-Z` forward convention, separate `Body` + `Wheel_*` axle-pivot child nodes for `v0.3.0` wheel rotation, `meshes/generate_lods=true`, and **dedicated automotive PBR materials** (gloss paint `roughness 0.20-0.38`, `normal_scale <= 0.15` or `0.0`, `COLOR_0` white for MultiMesh `tint_rgb` color variation; dark reflective glass `roughness <= 0.12`; matte rubber tires `roughness >= 0.80`; chrome trim; emissive headlights/taillights; brand-free VN white/yellow plates; ZERO reuse of wall/concrete/industrial building atlases).
  - Registered in `data/world_catalogs/base_props.json` (Base) and referenced cleanly by `rt01_world_vn.json` (`prop_vn_parking_car_sedan`, `prop_vn_parking_suv_pickup`, `prop_vn_parked_box_truck`, `prop_vn_parked_flatbed_truck`, `prop_vn_parked_chassis_flatbed`, `prop_vn_parked_container_tractor`, `prop_vn_port_trailer_convoy`, `prop_vn_parked_coach`) with zero duplicate static copies in `assets/world_vn/props/`.
- **DLC Heavy Machinery, Port Cranes, Embedded Yards & 3 Dong Nai River Barges (`assets/world_vn/`):**
  - `prop_vn_motorbike_row.glb` (3 parked bikes ~`2,600-3,000` tris from `traffic_vn_motorbike`), `prop_vn_reach_stacker_port.glb`, `prop_vn_tower_crane.glb`, `hero_port_jib_crane_yellow.glb`, `hero_port_jib_crane_pair.glb`, `hero_rtg_gantry_crane_orange.glb`, `kit_vn_excavator_yard_orange.glb`, `kit_vn_excavator_yard_teal.glb`, `kit_vn_truck_showroom_lot.glb`, `kit_vn_warehouse_rusty_crane.glb`, `hero_river_barge_cargo.glb`, `hero_river_crane_barge.glb`, and `hero_river_tug_barge.glb` ALL meet `>= 1,200` tris (`<= 3,800` tris/vehicle or machinery GLB; compound yards `<= 7,500` tris), `meshes/generate_lods=true`, and clean painted-steel/hydraulic/marine/glass/rubber materials (zero concrete wall normals on machinery/hulls).
- **MultiMesh Vehicle Tinting, Tiered `vis_range` & `v0.3.0` Prims Headroom:**
  - `SectorAssetBatcher.gd` supports `tint_rgb` for parked vehicle MultiMeshes (skipping glass/rubber/chrome/lights via `_is_vcol_skip_mat`), uses `vis_range` `120 m` (small vehicles/bikes) / `200 m` (trucks/coaches) / `380 m` (cranes/barges), and holds `seg_01`/`seg_02`/`seg_02b` `medium` at `<= 335k` Prims (`<= 360k` hard ceiling, `< 350 DC`, `<= 230 MB` VRAM).
- **Thin Facade `scenes/Main.gd` (`<= 400` L Hard Cap):**
  - `scenes/Main.gd` stays `<= 400` lines, delegating to `scenes/main/{MainRescueAndTrip,MainWorldSession,MainModalCoordinator}.gd` (`<= 500` L each) with 100% public API preservation. All future `v0.3.0` Traffic AI & Economy glue enters `scenes/main/` + `world/traffic/` + `world/economy/`.

---

## 11. `v0.2.18` Engine-Enforced Realism, Mobile Foliage Shader & Synchronized Pole-Wire Contract (`ADR-0008 Rev 6.5`)
- **Mobile Foliage Shader (`res://shaders/vn_foliage_mobile.gdshader`, Base, prewarmed in `ShaderPrewarmer.gd`):**
  - Uniforms: `albedo_tex` (`source_color, filter_linear_mipmap`), `albedo_tint` (`vec4`), `alpha_scissor_threshold` (`float = 0.28`), `roughness_val` (`float = 0.78`), `backlight_strength` (`float = 0.34`), `hemisphere_up_blend` (`float = 0.55`), `wind_strength` (`float = 0.65`, `0.0` on `low`, `0.65` on `medium`, `1.0` on `high`), `wind_speed` (`float = 1.45`), `wind_height_start` (`float = 0.35`), `wind_height_scale` (`float = 6.0`).
  - Automatically bound onto all alpha-scissor foliage surfaces by `SectorAssetSanitizer.gd` (and `RoadsideVergeScatter.gd`), keyed by resource name prefix `"mat_vn_foliage_live_"` so `SectorStreamer.gd` updates `wind_strength` live on quality changes across baked `.scn` sectors (`+0 DC`, `+0 MB VRAM`, `0` orphan leaks).
- **Modular Engine Sanitizer (`world/map/SectorAssetSanitizer.gd` `<= 350 L`):**
  - `resolve_snapped_ground_y(x, z, dem, paved_lots, fallback_y)` shared by both `SectorAssetSanitizer.gd` and `StreetDetailMesher.gd` (`mode == "pole_span"`).
  - `snap_instance_transform(atype, item_d, xf, maabb, rg, dem, paved_lots)`: re-snaps `tree_*`, `forest_*`/`treeline` (4 rotated footprint corners `min_y - 0.35 m`), `shrub_*`, `utility_pole`, roadside `lamp_*`/`street_lamp`, and roadside `sign_*` (excluding bridges, road medians `<= 2.6 m`, `water_hyacinth`, `river_reeds`, and `"no_ground_snap": true`).
  - `sanitize_architecture_materials(mesh, atype)` clamps wall `normal_scale <= 0.45` (stone/bark `<= 0.65`) and forces `vertex_color_use_as_albedo = false` on skip-materials.
- **Horizon Auto-Enforcer (`world/map/Horizon25DBackdrop.gd`):**
  - Clamps `haze_factor` in `[0.65..0.90]`, pushes explicit mid-ribbon vertices closer than `650.0 m` from mainline outward radially, and selects forest-only `HorizonFarRing360` when all sector `horizon_25d_ribbons` are forest/river/hills (or `sector_data["far_ring_band"] == "forest"`).
- **Synchronized Pole-Wire Builder (`tools/map_pipeline/corridor_kit/scenery.py`):**
  - `build_synced_pole_wire_run(...)` emits synced `prop_vn_utility_pole` (`yaw_rad` cross-arm perpendicular to wire span) + `overhead_wires` (`mode: "pole_span"`, base `[x, ground_y, z]`) avoiding buildings, streetlamps (`>= 2.0 m`), and building-intersecting spans, with `>= 2` connected poles per run.
- **Remodeled Rubber Plantation & Understory Kit (`assets/world_vn/foliage/`):**
  - `tree_vn_rubber_single.glb` & `forest_vn_rubber_row_3t.glb` (multi-tier spreading crowns, 8-seg curved root-flared trunks with tiled bark UV aligned with `Y=1.15 m` tapping cup, built-in fern/grass ground skirt on `forest_vn_rubber_row_3t`) + new `shrub_vn_rubber_understory_strip.glb` (`1.0-2.5 m` roadside tropical undergrowth strip reusing `vn_foliage_atlas_rgba.png`, `+0 MB` VRAM, registered in `data/world_catalogs/rt01_world_vn.json`).

---

## 12. `v0.2.23` 6-Pillar World Realism, Parallax Interiors, LOD0 Vehicles & Height-Splat Contract (`ADR-0008 Rev 6.6`)
- **Pillar 2 — Shared Automotive PBR Atlas (`Base`) & Architectural Weathering Shader (`+0 DC`):**
  - `assets/models/traffic/vn_traffic_auto_atlas_{albedo.jpg (1024), orm.png (512), normal.png (512 HQ)}` shared by all 7 Base Traffic GLBs (original brand-free VN grilles, headlights, taillights, alloy rims, treads, door seams, underbody grime; `tint_rgb`-compatible on `mat_veh_paint`/`mat_veh_cargo_paint`).
  - `shaders/vn_arch_weathered_mobile.gdshader`: auto-bound by `SectorAssetSanitizer.gd` onto opaque wall/roof surfaces across all 229 GLBs (`Medium` & `High`; fast bypass on `Low` via `bsvn_graphics_tier`), synthesizing local-height ground damp (`VERTEX.y < 0.8 m`, elevation/rebase invariant), vertical rain streaks under sills/eaves, crisp roughness contrast (glass `0.06`, alu `0.30`, corrugated tin `0.42`, lime plaster `0.88`), and Bi-LED night cutoff reception while preserving `COLOR` Vertex AO, `tint_rgb`, `ORM`, and night `emissive`.
- **Pillar 3 — Parallax Interior Mapping (`shaders/vn_parallax_interior.gdshader`, `+0` tris):**
  - Single-pass tangent-space 3D interior room projection sampling `assets/world_vn/textures/vn_parallax_interiors_albedo.jpg` (`1024x1024` 2x2 VN shop atlas: Quán Phở, Tiệm Tạp Hóa, Quán Cà Phê, Văn Phòng/Phòng Khách) + `vn_parallax_interiors_emissive.png` (`512x512` night warm glow synced with `bsvn_night_factor`), with day Fresnel glass reflection.
  - Auto-bound via `SectorAssetSanitizer.gd` to ALL `mat_toe3_reflective_glass` windows AND dedicated ground-floor `mat_vn_shop_parallax` quads on key Belt-1 shophouse rows (`kit_vn_shophouse_row_3u_a/b`, `kit_vn_shophouse_row_4u_low`, `kit_vn_dinhquan_town_shophouse_row`, `kit_vn_ql20_shophouse_row_a/b`).
- **Pillar 4 — Smooth LOD0 Traffic Vehicles (`4.5k-7k` tris) & `2048x2048` Real-Photo Foliage + Core AO:**
  - All 7 Base `assets/models/traffic/traffic_vn_*.glb` rebuilt in Blender 5.3 to smooth curved LOD0 (`4,500-7,000` tris for 4-wheelers, `2,800-3,800` tris for `motorbike`, 24-seg circular wheels with alloy spokes & brake rotors, curved wheel arches, A/B/C pillars, dark cabin seats/dash, `Body`+`Wheel_*` `-Z` `v0.3.0` rig, `meshes/generate_lods=true` + aggressive LOD1/LOD2 via `ImporterMesh`).
  - `assets/world_vn/textures/vn_foliage_atlas_rgba.png` upgraded to `2048x2048` photoreal twig/branch cutout atlas (preserving exact UV quadrants, alpha-dilated) + deep core Vertex AO (`0.35` inner core -> `1.05` sunlit tips) baked into key shade/rubber/orchard trees. PBR pool ceiling expanded `38.00 -> 48.00 MB` in `verify_world_vn_assets.py`.
- **Pillar 5 — Height-Based Terrain Splat, Asphalt Patches/Wheel-Track Puddles & Worn Markings (`+0 VRAM`, `+0 DC`, Aniso `8x`):**
  - `shaders/vn_terrain_splat_4l.gdshader` & `vn_terrain_splat.gdshader`: Height-Based Splat Blending + `filter_linear_mipmap_anisotropic` + Bi-LED night cutoff reception.
  - `shaders/vn_road_asphalt.gdshader`: irregular dark asphalt repair patches, tar-sealed crack seams, high-contrast wheel-track mirror puddles reflecting HDRI sky, `filter_linear_mipmap_anisotropic`, and Bi-LED night cutoff reception.
  - `shaders/vn_road_markings.gdshader`: natural wheel-path paint wear/peeling, `filter_linear_mipmap_anisotropic`, and Bi-LED night cutoff reception.
