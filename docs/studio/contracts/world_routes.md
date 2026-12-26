# Contract 3 — World Streaming, Pre-Baked Routes, World PBR Shaders & Traffic Hooks

> **Active Version:** `0.2.0` | **Owners:** `eng-world-traffic`, `ld-route-designer`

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

## 5. `v0.2.0` Real-World Map Engine v2 Contract (`ADR-0008`, `rt01_saigon_dalat`)
- **Dual-Mode Compatibility:** Legacy single-loop routes (`rt00_test_corridor`, `format_version = 1`) continue working untouched. Multi-sector real-world routes (`format_version = 2`, e.g., `data/routes/rt01_saigon_dalat/route_manifest.json` + `sectors/seg_XX_*.json`) mount through `world/map/` submodules behind the existing `WorldStreamer` / `RoadBuilder` facades (`< 400` L each).
- **Hybrid Road Graph Schema (`world/map/RoadGraph.gd`):**
  - `nodes`: Array of `{ "id": String, "pos": [x, y, z], "kind": "waypoint"|"junction"|"roundabout"|"terminal"|"fuel"|"rest"|"bot"|"turnaround", "sector_id": String }`.
  - `edges`: Array of `{ "id": String, "from": String, "to": String, "profile": "urban_4lane"|"highway_4lane"|"ql20_2lane"|"pass_2lane"|"bridge_4lane"|"ramp_1lane"|"plaza_apron"|"side_road", "lanes_fwd": int, "lanes_rev": int, "width_m": float, "speed_limit_kmh": int, "control_points": [[x,y,z,bank_deg], ...], "bridge": bool, "is_mainline": bool }`.
  - `sector_connectors`: Exact shared boundary `(position, tangent, elevation, road_profile)` between `seg_XX` end and `seg_(XX+1)` start enforcing `0.000 mm` seam continuity.
- **Async 3-Sector Streaming & Precision Guard (`world/map/SectorStreamer.gd`):**
  - Each sector bakes to an independent binary scene `res://assets/routes_baked/<route_id>/<sector_id>.scn` (`bsvn_mm_buffer` metadata invariant preserved).
  - Streams `[current - 1, current, current + 1]` via `ResourceLoader.load_threaded_request`, keeping at most `3` sectors instantiated in memory and freeing distant sectors cleanly (`0.00 MB` VRAM drift, `0` ObjectDB/Resource leaks).
  - Applies chunk-local/floating-origin precision guard whenever route extents exceed `8,000 m` from world origin.
- **Five-Layer Mobile World Shaders & Assets (`assets/world_vn/`):**
  - `shaders/vn_terrain_splat_4l.gdshader`: 4-layer near DEM terrain (`COLOR.r`=laterite, `COLOR.g`=tropical grass, `COLOR.b`=granite rock, `COLOR.a`=concrete/gravel shoulder) with dual-scale anti-tiling & `wetness` uniform.
  - `shaders/vn_river_water.gdshader`: Forward Mobile dual-normal scrolling water, Fresnel sky reflection, `COLOR.rgb` river tint (alluvial silt vs highland turquoise), `COLOR.a` shoreline foam, `wetness` / `night_factor` uniforms, strictly `0` reflection SubViewports.
  - `shaders/vn_traffic_countdown.gdshader` (`ADR-0008 Rev 3`): Zero-SubViewport Forward Mobile shader rendering real cycling VN `GREEN 25s -> YELLOW 3s -> RED 22s` signal lenses (`UV.x in [0.0..0.42]`) + crisp 2-digit 7-segment LED countdown timer (`UV.x in [0.46..1.0]`) driven by `TIME` + per-instance `INSTANCE_CUSTOM.r` phase offset (persisted via `"bsvn_mm_custom"` metadata).
  - Exact `v0.2.0` Rev 3 Hyper-Real Street-View Blender 5.3 Asset Filenames (`assets/world_vn/`, `31` GLBs + `19` square PoT VRAM textures, `<= 5.50 MB` disk / `<= 7.50 MB` VRAM, `alphaMode=MASK` foliage, `0` unlicensed trademarks):
    - `assets/world_vn/landmarks/hero_bxmd_moi_terminal.glb` (street-view accurate white-and-glass airport-style Ben xe Mien Dong Moi terminal hall + roof skylight grid + covered steel-pillar passenger boarding bays `CUA 1..CUA 8` + waiting benches + route boards, origin at front-center base `Y=0`, open front apron)
    - `assets/world_vn/landmarks/hero_bxmd_gate.glb` (`CONG BEN XE MIEN DONG MOI` steel-truss entry/exit portal arch, `clear_H >= 6.2 m`, `clear_W >= 14.0 m`, twin security guardhouses at `|X| >= 7.8 m`, raised boom arms, bollards)
    - `assets/world_vn/landmarks/hero_vn_repair_garage.glb` (`GARA O TO BINH AN - SUA CHUA XE KHACH` open drive-through heavy coach repair hall, `clear_W >= 9.2 m` (`|X| <= 4.6 m`), `clear_H >= 5.85 m`, VN signboard, tire stacks, tool racks, workshop LED bays, floor service pit markings)
    - `assets/world_vn/landmarks/hero_metro_suoi_tien.glb` (`M1 | GA BEN XE SUOI TIEN` elevated curved-roof Metro Line 1 station, `88 m x 19 m`, T-piers at `Z = [-34, -17, 0, +17, +34]`)
    - `assets/world_vn/landmarks/hero_pedestrian_overpass.glb` (`34 m` clear-span curved steel-arch pedestrian overpass, `6.35 m` vertical clearance, outer stair towers at `|X| = 16.0 m`, night emissive accents)
    - `assets/world_vn/landmarks/hero_vn_gas_station.glb` (`VN-OIL / XANG DAU VIET NAM` red-amber canopy `5.2 m` clear height, 2 double-sided diesel islands, kiosk, price totem, night emissive lights)
    - `assets/world_vn/landmarks/hero_bridge_dong_nai_module.glb` (modular `75.5 m` prestressed concrete girder span x 6 = `453 m`, `20.0 m` deck width, flared river piers, galvanized VN steel railings, bridge lamps)
    - `assets/world_vn/landmarks/hero_gantry_qcvn.glb` (overhead steel QCVN highway portal gantry `>= 5.8 m` vertical clearance, blue/green directional sign boards)
    - `assets/world_vn/buildings/kit_vn_shophouse_a..d.glb`, `kit_vn_warehouse_suburban.glb`, `kit_vn_shophouse_row_a.glb`, `kit_vn_shophouse_row_b.glb`, `kit_vn_shophouse_row_c.glb`, `kit_vn_corner_building.glb`, `kit_vn_factory_compound.glb`, `kit_vn_apartment_midrise.glb` (sharing `vn_buildings_atlas_{albedo.jpg (1024),normal.png (512),orm.png (512),emissive.png (512)}` + `vn_buildings_variety_{albedo.jpg (1024),emissive.png (512)}`, rooftop stainless water tanks, awnings & vertical signs)
    - `assets/world_vn/foliage/tree_vn_urban_shade.glb`, `tree_vn_banana_cluster.glb`, `shrub_vn_roadside.glb` + `assets/world_vn/textures/vn_treeline_curtain_rgba.png` (`512`, `alphaMode=MASK`, `doubleSided=true`, zero `BLEND`)
    - `assets/world_vn/props/prop_vn_utility_pole.glb` (double cross-arms, insulators, rolled black telecom fiber coil), `prop_vn_roadwork_barrier.glb`, `prop_vn_traffic_light.glb` (`arm_clear = 5.38 m`, dual surface w/ live countdown shader Material 1), `prop_vn_bus_shelter.glb`, `prop_vn_billboard.glb`, `prop_vn_median_lamp.glb`, `prop_vn_parked_coach.glb`, `prop_vn_parked_street.glb`, `prop_vn_sidewalk_life.glb` (cafe umbrella/tables, utility cabinet, bollards, street sign) sharing `vn_street_props_atlas_{albedo.jpg (512),emissive.png (256)}`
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
