# Contract 3 — World Streaming, Pre-Baked Routes, World PBR Shaders & Traffic Hooks

> **Active Version:** `0.1.23` | **Owners:** `eng-world-traffic`, `ld-route-designer`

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

## 4. Frozen Runtime APIs & `v0.2.0` Traffic / Economy Extension Hooks
- **`RoadBuilder` (`world/RoadBuilder.gd`, Thin Facade -> `world/road/*` in `v0.1.17`):** `build_route(route_id)`, `set_graphics_quality(quality)`, `set_wetness(wetness)`, `get_wetness()`, `get_nearest_route_progress(world_pos)`, `sample_spline_frame(s_m)`, `get_clear_lane_transform(s_m, lateral_m)`.
- **`WorldStreamer` (`world/WorldStreamer.gd`):** Streams active route, tracks player zone & wetness (`"wet_after_rain"` defaults to `0.85` when intensity `<= 0.0` per `AUDIT-V017-P2-02`), feeds `Main.gd` zone IDs for `VehiclePhysics.set_road_zone_id()`, and exposes spline polyline to `DrivingHUD` 2D Mini-Map.
- **`v0.2.0` Extension Hooks (`world/traffic/`, `world/economy/`):**
  - `TrafficManager`, `MotorbikeAI`, `VehicleAI`, `TrafficLights` consume `RoadBuilder` lane centerlines + physics layers `LAYER_TRAFFIC_VEHICLE` (`1<<3`) and `LAYER_MOTORBIKE_AI` (`1<<4`) while staying strictly under the `350` mobile Draw Call cap via `MultiMesh`/pooling.
  - `BotTollGate`, `TerminalBoarding`, `EconomyManager` consume `LAYER_TOLL_AND_GATE` (`1<<7`), `LAYER_INTERACT_TRIGGER` (`1<<6`), `BusController.get_passenger_seat_anchors()`, and `EventBus` economy signals (`toll_paid`, `passengers_boarded`, `route_completed`).
