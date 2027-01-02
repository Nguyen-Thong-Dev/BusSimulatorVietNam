# Contract 3 — World Streaming, Pre-Baked Routes, World PBR Shaders & Traffic Hooks

> **Active Version:** `0.2.28` (`ADR-0008 Rev 6.6`) | **Owners:** `eng-world-traffic`, `ld-route-designer`, `art-blender-lead`
> **Historical Sections 5-9 (`v0.2.2 - v0.2.14`):** Archived in `docs/studio/ARCHIVE/CONTRACT_WORLD_ROUTES_v0.2.2_v0.2.14.md` per `ADR-0007`.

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

*(Sections 5-9 covering `v0.2.2` Map Engine v2, `v0.2.4` Seamless Unified Terrain/Junctions, `v0.2.9` Floating-Origin Rebase & World Catalogs, `v0.2.11` Sunken Underpass, and `v0.2.14` Rev 6.3 Visual Realism are archived in `docs/studio/ARCHIVE/CONTRACT_WORLD_ROUTES_v0.2.2_v0.2.14.md`.)*

---

## 10. PBR Normal Quality, Hybrid 3D Vehicles & Machinery Contract (Introduced `v0.2.15` — Active under `ADR-0008 Rev 6.6`)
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
  - `SectorAssetBatcher.gd` supports `tint_rgb` for parked vehicle MultiMeshes (skipping glass/rubber/chrome/lights via `_is_vcol_skip_mat`), uses `vis_range` `120 m` (small vehicles/bikes) / `200 m` (trucks/coaches) / `380 m` (cranes/barges), and holds `medium` sectors within `GameConstants.gd` Rev 6.6 budgets (`<= 305 DC` med / `< 350` hard, `<= 335k` Prims med / `<= 360k` hard, `<= 260 MB` soft / `<= 300 MB` hard VRAM). Note: Base `traffic_vn_*.glb` models were further upgraded to smooth curved LOD0 (`2,800 - 7,200` tris) + shared `1024` Auto PBR Atlas in Section 12 (`v0.2.23`, `Rev 6.6`).
- **Thin Facade `scenes/Main.gd` (`<= 400` L Hard Cap):**
  - `scenes/Main.gd` stays `<= 400` lines, delegating to `scenes/main/{MainRescueAndTrip,MainWorldSession,MainModalCoordinator}.gd` (`<= 500` L each) with 100% public API preservation. All future `v0.3.0` Traffic AI & Economy glue enters `scenes/main/` + `world/traffic/` + `world/economy/`.

---

## 11. Engine-Enforced Realism, Mobile Foliage Shader & Synchronized Pole-Wire Contract (Introduced `v0.2.18` — Active under `ADR-0008 Rev 6.6`)
- **Mobile Foliage Shader (`res://shaders/vn_foliage_mobile.gdshader`, Base, prewarmed in `ShaderPrewarmer.gd`):**
  - Uniforms: `albedo_tex` (`source_color, filter_linear_mipmap`), `albedo_tint` (`vec4`), `alpha_scissor_threshold` (`float = 0.28`), `roughness_val` (`float = 0.84` per `v0.2.24`), `backlight_strength` (`float = 0.16` per `v0.2.24`), `hemisphere_up_blend` (`float = 0.28` per `v0.2.24`), `wind_strength` (`0.0` `low`, `0.65` `medium`, `1.0` `high`), `wind_speed` (`1.45`), `wind_height_start` (`0.35`), `wind_height_scale` (`6.0`), plus canopy Height AO (`v0.2.24`).
  - Automatically bound onto all alpha-scissor foliage surfaces by `SectorAssetSanitizer.gd` (`385 L`, `RoadsideVergeScatter.gd`), keyed by resource name prefix `"mat_vn_foliage_live_"` so `SectorStreamer.gd` updates `wind_strength` live on quality changes across baked `.scn` sectors (`+0 DC`, `+0 MB VRAM`, `0` orphan leaks).
- **Modular Engine Sanitizer (`world/map/SectorAssetSanitizer.gd` `385 L`):**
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

---

## 13. `v0.2.24` Reusable Mountain Pass Engine (`pass_2lane`) & Highland Mist Contract (`ADR-0008 Rev 6.6`)
- **Asymmetric Mountain Pass Mesher (`world/map/MountainPassMesher.gd`, `<= 350` L, reusable across Đèo Chuối / Đèo Bảo Lộc / Đèo Prenn):**
  - Triggered per edge via `pass_sides` (`-1` Left uphill / `+1` Right uphill) or sector `mountain_pass_spans: [{edge_id, s_start_m, s_end_m, uphill_side}]`.
  - **Taluy Âm (downhill chasm side):** Galvanized W-beam guardrail + red/white delineators + `1.15 m` `LAYER_STATIC_PROPS` barrier collision + `-5.0 m` battered concrete retaining wall skirt merged in `md_c` (`+0` DC).
  - **Taluy Dương (uphill rock-cut side):** `1.00 m` mountable concrete V-drain gutter (`0.20 m` lip -> `-0.22 m` channel -> `+0.08 m` outer rim, `LAYER_ROAD_TERRAIN`) + `0.95 m` solid battered concrete toe wall with sealed back skirt (`LAYER_STATIC_PROPS`, NO guardrail blocking rock cliffs).
  - **QCVN Rumble Strips:** Sector `rumble_strips: [{edge_id, s_m, bars, spacing_m, bar_len_m, side}]` emitted into `RoadMarkings_QCVN` (`+0` DC).
- **Bank- & Pass-Aware Terrain Stamping, Altitude-Tracking Horizon & Flat-Terrace Off-Road Exemption:**
  - `DemTerrainMesher.gd` (`500 L`) bit-flags `pass_2lane` edges (`| 4` in `_gnd_elev`), widens stamp margin (`+2.4 m`) and drops shoulder DEM (`-0.30 m` -> `road_y - 0.38 m`) across ALL `pass_2lane` segments (banked OR straight, eliminating `-0.22 m` V-drain pokes), tracks banked cross-slope (`_gnd_ry`), and softens steep-rock vertex splat onset (`0.58`) on `"green"` forested slopes while staying 100% bit-identical on flat roads.
  - `SectorStreamer.gd` (`498 L`) tracks camera altitude on `HorizonFarRing360` (`maxf(0.0, fp.y - 75.0)`), staying `0.0` on lowland sectors and smoothly framing mountain passes up to Đà Lạt (`1,500 m`).
  - `RoadGraph.is_point_on_flat_terrace(world_xz)` + `MainWorldSession.compute_offroad_dist_m()` return `0.0 m` on drivable `flat_terrace: true` `paved_lots` (closing `SCEN-v0.2.14-P2-01`).
- **Highland Altitude Mist (`world/EnvironmentLighting.gd` + `world/env/EnvSkyPresets.gd`):**
  - `set_player_altitude_m(altitude_m, force)` modulates Forward Mobile exponential fog cleanly via `smoothstep(130.0, 235.0, altitude_m)` (`0.0` at `Y <= 130 m` -> 100% lowland bit-identical; `0` Volumetric Fog, `0` Mirror Fog, `0` DC/VRAM).
- **Stage-20 Mountain Pass Kit & Terrain/Foliage Overhaul (`+11` GLBs, `+3` PBRs -> `240` World VN GLBs, `76` PBRs `44.08 <= 48.00 MB` VRAM, `32/32` 100% foliage `COLOR_0` AO):**
  - `kit_vn_pass_rock_cut_cliff` (`vn_granite_triplanar`), `kit_vn_pass_gabion_retaining_wall`, `prop_vn_pass_convex_mirror`, `prop_vn_pass_chevron_sign` (Right), `prop_vn_pass_chevron_sign_left` (Left), `prop_vn_pass_slope_sign_set`, `foliage_vn_wild_banana_slope_clump` (`vn_foliage_mobile`), `forest_vn_macro_jungle_carpet` (`42x36 m`, `252` tris, deep `COLOR_0` AO + dark grounded skirt, `vis_range=520 m`, mirror-culled), `shrub_vn_pass_verge_ferns_strip` (`9.5x2.6 m`, `180` tris, `1 DC`, `vis_range=145 m`), `hero_deochuoi_summit_viewpoint`, `hero_deochuoi_escape_ramp_portal`.
  - Replaced all 3 procedural terrain base PBRs (`assets/textures/world/{dirt_laterite,grass_tropical,rock_cliff}_albedo.jpg` `1024` + `HQ` normals) & upgraded `vn_foliage_atlas_rgba.png` (`2048` micro-leaf rainforest boughs, `+0 MB` VRAM); upgraded `vn_terrain_splat_4l.gdshader` (`289 L`, non-periodic ALU hash fBm, Medium 1-step rotated anti-tiling, slope-adaptive UV, ALU highland forest-floor & distant canopy relief) + `vn_foliage_mobile.gdshader` (`72 L`, Height AO, `hemisphere_up_blend=0.28`, `backlight=0.16`, `roughness=0.84`) + `SectorAssetSanitizer.gd` (`385 L`, `3.2 m` slope snap cap for `>= 28 m` carpets).

---

## 14. `v0.2.27` Engine Universal Ground-Snap, Spatial Solver & 3-Layer Landscape Depth Contract (`BSVN-046`)
- **Universal Ground-Snap & Slope-Conforming Sanitizer (`world/map/SectorAssetSanitizer.gd`, `<= 500` L):**
  - Extends `is_ground_snapped_asset()` to ALL roadside signs (`shop_signboard_cluster`, `sign_*`, `gantry_ql1_ql51_sign`, `gantry_lane_blue`, `underbridge_clearance_sign`), billboards (`billboard_*`, `twin_billboard_*`), street clutter (`sidewalk_*`, `bus_stop_shelter`, `utility_cabinet`, `yard_guard_booth_cones`, `durian_fruit_stall`, `tree_planter_curb`, `port_quay_bollard_fender`), barriers (`roadwork_barrier`, `orange_white_barrier_row`), `traffic_light`, pylons (`hv_lattice_pylon`, `telecom_tower_lattice`), fences (`orchard_b40_fence`, `corrugated_lot_fence`, `aggregate_yard_fence`), Belt-2/3 clusters (`belt2_neighborhood_block`, `belt3_*`, `midrise_cluster`, `skyline_cluster`, `kcn_vertical_silhouette`), and `river_reeds` waterline seating.
  - Samples exact rendered surface height from BOTH `UrbanGroundLayers` / `RoadSidewalks_Brick` / `DemNearTerrain` (`lot_grid` passed from `SectorAssetBatcher.gd`) AND `paved_lots` / `DemTerrainMesher` (`fallback_y` backward compatible when `lot_grid` is empty).
  - Fixes `ELEVATED_DECK_PAD_M` (`4.2 -> 2.8`, `allow_elevated_deck = false` for all foliage, billboards, fences, and street clutter so shrubs/hedges never hover up to elevated road decks while preserving elevated sidewalk poles/lamps).
  - Applies 4-corner slope snap + gentle pitch/roll tilt (`<= 12 deg`) on wide ground-hugging shrubs/hedges/ferns/bananas/fences, trunk-root radius seating on wide single trees, and uncapped steep riverbank/hill slope drop (`<= 6.5 m`) on `forest_*`/`treeline` clusters.
- **Unified 3D Spatial Solver & CI Gate (`tools/map_pipeline/corridor_kit/spatial_solver.py` + `[REV67_ZERO_FLOAT_CLIP]`):**
  - Resolves all 3D OBB conflicts prior to bake: `0` billboard-vs-building clips, `0` overhead wire-vs-billboard intersections, `0` prop/awning/pots/pylon-vs-building clips, `0` real building-vs-building overlaps, `0` foliage-vs-building penetrations, `100%` synced rooftop tank/AC clusters, shoreline-calibrated river reeds (`|dem_y - water_y| <= 0.65 m`, `>= 4`/river), and grounded Belt-2/3 clusters & parked vehicles.
- **3-Layer Depth Architecture (`+4` Ultra-Light Belt 2-3 Depth Strips, `+0` New PBRs, Soft Horizon & Atmospheric Depth):**
  - Four new Belt 2-3 depth strip GLBs (`~240-390` tris each, `SHADOW_OFF`, `VISUAL_LAYER_WORLD_DETAIL` mirror-culled): `kit_vn_belt3_urban_horizon_strip` (`VIS 640 m`), `kit_vn_belt3_kcn_horizon_strip` (`VIS 660 m`), `kit_vn_belt2_town_roofline_strip` (`VIS 580 m`), and `forest_vn_belt3_canopy_strip` (`VIS 660 m`, `meshes/generate_lods=false`, `100%` foliage `COLOR_0` AO -> `248` World VN GLBs).
  - `SectorAssetBatcher.gd` (`<= 500` L): `VIS_RANGE_BUILDINGS_M = 308.0` (up from `265.0`), `VIS_RANGE_TALL_ASSET_M = 290.0` (up from `250.0`), `85.0 m` micro-prop vis range (`tree_planter_curb`, `prop_vn_sidewalk_clutter_pots`), preserving `<= 305 DC / <= 335k Prims / <= 260 MB soft (300 MB hard)` Vulkan budgets.
  - `EnvSkyPresets.gd`: Day atmospheric depth fog (`fog_density = 0.00046`, `fog_aerial_perspective = 0.56`); Sunset (`0.00044`, `0.56`).
  - **Soft organic `vn_horizon_25d_albedo.png` (no sharp boxy tower cutouts) + lowered `HorizonFarRing360` (`135-175 m`), `AUTO_RIBBON_HEIGHT_M = 68.0`, softer `vn_horizon_25d.gdshader` edge/ground dissolve, and gentle outer DEM peripheral berms (`+5..14 m` strictly outside `|lat| >= 125 m`).**

---

## 15. `v0.2.28` (`seg_05+`) World VN `64.00 MB` Pool Ceiling & Biome-Scoped Per-Sector VRAM Discipline (`Studio v2`)
- **Expanded World VN PBR & Disk Pool (`<= 64.00 MB` from `seg_05+`):** Starting from `seg_05_deo_baoloc` onward, `tools/blender/world_vn/asset_spec.json` (`verify_world_vn_assets.py`) raises `REV66_WORLD_TEX_VRAM_CAP_MB` and `REV66_WORLD_DISK_CAP_MB` from `48.00 MB` to **`64.00 MB`** to accommodate biome-specific PBRs across Đèo Bảo Lộc (`seg_05`), Đồi chè & TP. Bảo Lộc (`seg_06`), Di Linh (`seg_07`), Đèo Prenn (`seg_08`), and TP. Đà Lạt (`seg_09`).
- **Unchanged Live Vulkan Ceilings (`core/GameConstants.gd`):** Because `SectorStreamer` loads sectors independently rather than mounting the entire World VN texture pool simultaneously, runtime Forward Mobile Vulkan ceilings remain strictly locked (`<= 305` med DC, `<= 335k` med Prims, `<= 260 MB` soft / `<= 300 MB` hard VRAM, Base `< 100 MB GREEN`).
- **Biome-Scoped Texture Rule & Automated Per-Sector VRAM Guard:** Every sector (`seg_05..seg_09`) MUST reference only textures matching its regional biome (avoiding legacy Saigon/Biên Hòa `vn_facades_*`/`vn_km02..05_*` atlases on highland passes — e.g. `seg_05_deo_baoloc` trimmed `43.17 -> 25.08 MB` static / `27.92 MB` baked). Both `tools/ci/audit/sector_vram_guard.py` (`static_audit.py`) and `tools/pipeline/bake_route_cache.gd` (`[BAKE_VRAM]`) enforce **`WARN > 44 MB` / `FAIL > 50 MB`** per sector and **`WARN > 48 MB` / `FAIL > 54 MB`** per adjacent sector pair (`seg_i + seg_{i+1}`), reporting top texture-pulling culprits whenever a threshold is exceeded.
- **Compact-Per-Entry Sector & Manifest JSON (`corridor_kit/json_format.py`):** All `rt01` sector JSONs (`seg_01..seg_05`) and `route_manifest.json` use deterministic `compact-per-entry` formatting (1 entry per line for buildings/props/foliage/control_points) for readable git diffs and smaller Mobile-Only `.pck` payloads.
