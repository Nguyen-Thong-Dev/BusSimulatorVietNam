# Contract 3 — World Streaming, Pre-Baked Routes, World PBR Shaders & Traffic Hooks

> **Active Version:** `0.2.4` | **Owners:** `eng-world-traffic`, `ld-route-designer`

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
- **`v0.3.0` Extension Hooks (`world/traffic/`, `world/economy/`):**
  - `TrafficManager`, `MotorbikeAI`, `VehicleAI`, `TrafficLights` consume `RoadGraph` directional lane centerlines + physics layers `LAYER_TRAFFIC_VEHICLE` (`1<<3`) and `LAYER_MOTORBIKE_AI` (`1<<4`) while staying strictly under the `350` mobile Draw Call cap via `MultiMesh`/pooling.
  - `TerminalBoarding`, `EconomyManager` consume `world/interact/` POI trigger zones (`LAYER_TOLL_AND_GATE`, `LAYER_INTERACT_TRIGGER`), `BusController.get_passenger_seat_anchors()`, and `EventBus` economy signals (`toll_paid`, `passengers_boarded`, `route_completed`).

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
