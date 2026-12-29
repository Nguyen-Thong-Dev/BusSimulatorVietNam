# ADR-0008: Real-World Vietnam Map Architecture, Stage A Fishbone Geo Pipeline, TOE3 Asset/DLC, PBR Normal, Hybrid 3D Vehicle & Engine-Enforced Realism Standard (`v0.2.x` — Rev 6.5)

- **Date:** 2026-12-29 (Original: 2026-12-25)
- **Status:** Accepted (Founder-Locked — **Revision 6.5**)
- **Supersedes / Extends:** Extends `ADR-0001`, `ADR-0002`, `ADR-0004`, `ADR-0005`, `ADR-0006`, `ADR-0007`. Historical Revisions 1–4 (`v0.2.0`–`v0.2.1` clean-slate evolution) are archived in `docs/studio/ARCHIVE/ADR0008_REV1_REV4_HISTORY.md`.

---

## Context
Through `v0.2.5` (Build `31`), the Real-World Map Engine v2 (`world/map/`, 15 modules `<= 500` L) and the complete `5.20 km` `seg_01_tphcm_bxmd` vertical slice (`Ben xe Mien Dong Moi` -> `Xa Lo Ha Noi` -> `Cau Song Dong Nai` -> `Cau Vuot & Vong Xoay Nga Tu Vung Tau` -> `QL.1A / KCN Bien Hoa`, `147` GLBs + `55` PBRs, seamless terrain/junctions, mobile night-lighting optimization, `232-263 DC <= 270`, `<= 290k` 1P Prims, `<= 230 MB` VRAM) are shipped and QA-verified.

Scaling `rt01_saigon_dalat` across `seg_02 -> seg_09` (`~32.8 km` total to `TP. Da Lat`) revealed two scaling bottlenecks:
1. **Geo Scouting Precision (`seg_02+`):** Legacy `fetch_real_geo.py` filtered out local side-roads/alleys, relied on `z17` imagery and sparse OSM `building=*` coverage, and lacked side-road Fishbone Street View scouting & automated `v0.2.4` surface classification.
2. **Asset & DLC Payload Bloat:** Creating `+25-30` bespoke GLBs and `6-10` new PBR maps per km while packing PC `.s3tc.ctex`, raw `.jpg/.png`, and raw `.glb` sources inflated `pack_rt01_saigon_dalat.pck` to `61.66 MB` for just `5.20 km`.

**Revision 6.0** resolves both bottlenecks permanently before `seg_02` (`v0.2.7`) starts.

---

## Core Inherited Invariants (Revisions 5, 5.1 & 5.2 — Permanently Active)

1. **Zero Retro Boxes & Zero Pillow Cartoon Facades (CI-Enforced):** `"city_blocks": []` and `"treeline_curtains": []` in every sector JSON. All base substrates derive from photorealistic PBR sheets (`Nano Banana` 1-at-a-time + `Poly Haven CC0`, stored strictly in gitignored `_staging/world_vn_pbr_src/` — `0 B` in `assets/`).
2. **3-Belt Deep Corridor (`~150 m` Each Flank):** Belt 1 (`0 - 40 m` ultra-detail frontage, zero adjacent duplicates), Belt 2 (`40 - 95 m` secondary residential/industrial rows, connected side-road loops, tropical groves), Belt 3 (`95 - 160 m` ultra-low-poly clusters `<= 220` tris, hill groves `<= 320` tris, skyline towers) + 2-layer `Horizon25DBackdrop`.
3. **Strict Political & Commercial IP Neutrality (Mandatory Stage 3+ & `seg_02+`, CI-Enforced):**
   - **ZERO Political / Government / Party / Military / Religious Elements** (`UBND`, flags, banners, slogans, police/military bases).
   - **ZERO Real Copyrighted Commercial Brands or Store/Petrol/Port Names.** Use 100% natural original Vietnamese names + neutral QCVN 41:2019 signage.
4. **QCVN 41:2019 Traffic Lights Strictly BEFORE (`TRUOC`) Intersections (CI-Enforced):** Near side beside white stop line (`arm_dot >= 0.999`, `led_dot >= 0.999`); clean `median_breaks` across crosswalks.
5. **Seamless Terrain, Junctions, Sealed Bridges & Mobile Performance (`v0.2.4` + `v0.2.5`):** `[MAP_SEAM]` `0` road overlaps (`<= 25 mm` step), curved `junction_aprons`, explicit boolean `flat_terrace` on all `paved_lots`, `0` DEM pokes, sealed abutments/MSE walls (`1.30 m` containment), `seg_01` `medium` target `<= 270 DC` (`< 350` hard) / `<= 290k` (`<= 360k` hard) 1P Prims / `<= 230 MB` VRAM, `0` self-culling on Near/Med, `0` leaks, and 5-state mobile night-lighting invariants (`SunMoonLight` shadow OFF at night, `<= 1` central Bi-LED `SpotLight3D`, `mirror_lights == 0`, streetlamp cap `Low 1 / Med 2 / High 3`, isolated cabin lights).
6. **Live Functional POIs & Safe `_staging/` Archival:** Drive-through colliders & DEM pads on Fuel/Repair/Rest/BOT POIs. Never commit `_staging/` to git or `assets/`; only prune raw Street View after segment `DONE` + explicit Founder approval (`staging_archived: true`), ALWAYS keeping `docs/studio/blueprints/*.md`, `_staging/geo/*_real_geo.json`, and `_staging/world_vn_pbr_src/`.

---

## Revision 6.0 Mandate (2026-12-27 — `v0.2.6` Build `32`, Binding From `seg_02` Onward)

### Pillar A — Full Stage A Geographic Scouting Pipeline (`tools/map_pipeline/` + `scouting_v6/`)
1. **100% Full OSM Side-Roads & Barriers (`±180 m` Corridor):**
   - `fetch_real_geo.py` (`schema_version: 2`, segment-agnostic CLI) queries ALL OSM `highway` classes (`motorway|trunk|primary|secondary|tertiary|residential|unclassified|living_street|service|track|*_link`) + `barrier=wall|fence` + `landuse`/`natural`, preserving `lanes`, `width`, `surface`, `oneway`, `junction`, `bridge`, `layer`, `embankment`, `cutting`.
   - Emits metric `(x, z)`, DEM `y_dem`, `(s_m, lat_m)`, `scenic_kind`, and `drivable_candidate` in `side_roads_full` and `barriers_full`.
2. **Multi-Source Real Building Footprints (Belt 1 `0-40 m` & Belt 2 `40-100 m`):**
   - `tools/map_pipeline/scouting_v6/building_footprints.py` (pure Python stdlib + NumPy, zero `duckdb`/`pyarrow`) fuses **OSM `building=*`** (primary, wins all overlaps) with **Overture Maps Buildings** (direct PMTiles v3 / MVT protobuf HTTP-Range stream + Esri ArcGIS FeatureServer fallback) and **Microsoft GlobalMLBuildingFootprints** (level-9 quadkey `.csv.gz` cached in `_staging/geo/footprints_cache/`), falling back cleanly to OSM-only if external APIs are unreachable.
   - Emits `cx`, `cz`, `s_m`, `lat_m`, `length_m`, `width_m`, exact **`yaw_rad`**, `area_m2`, `est_floors`, `category` (`residential|shophouse|industrial|commercial`), `belt` (`1|2`), and `polygon_xz` for 1:1 building placement.
3. **`z18 / z19` Orthophoto Metric Sheet & Ground Surface Classifier (`_staging/geo/` ONLY — `ADR-0006`):**
   - `fetch_city_satellite_osm.py` (segment-agnostic) downloads Esri World Imagery **`z18`** (`~0.58 m/px`) across full `±180 m` corridor + targeted **`z19`** (`~0.29 m/px`, `260 m x 260 m`) close-ups at major junctions, bridges, BOT plazas, or `--z19-focus`.
   - `scouting_v6/orthophoto_metric.py` renders `_staging/geo/satellite/metric_<seg>_<km>.png` overlaying `50 m` station ticks, `±20m / ±40m / ±95m / ±150m` corridor bands, color-coded OSM side-roads + snapped joins, and solid OSM vs dashed Overture/MS footprints + yaw orientation ticks.
   - `scouting_v6/ground_surface_classifier.py` applies road-centerline auto white-balance + OSM `landuse` + Belt-1 setback analysis to emit reviewable `v0.2.4`-schema proposals (`_staging/geo/<seg>_<km>_surface_proposals.json`: `concrete_forecourt`, `brick_apron`, `asphalt_yard`, explicit boolean `flat_terrace`, `red_soil`, `grass`, `orchard`, `water`, `confidence`) plus `_staging/geo/satellite/surface_<seg>_<km>.png`.
4. **Fishbone Multi-Axis Street View Survey ("Xuong Ca") & Vertical Profile Lock:**
   - Retain `>= 25-30+` real Mapillary captures/km (`>= 800x500 px`, `8-12` stops, dual-flank Left/Right `>= 8` each, opposite direction `>= 4`).
   - **Mandatory Fishbone Penetration (`seg_02+`):** At every major T/X junction, side road, and Belt-2 collector with Mapillary coverage, the scout MUST penetrate **`50 - 150 m`** inside the branch (`>= 2-3` stops per branch), recording `side_road_captures` & `belt2_axis_captures` in `survey_evidence` (or documenting `side_road_survey_note` `>= 20` chars on rural/mountain pass segments lacking Mapillary side-road coverage).
   - **Vertical Profile Lock:** Combine AWS Terrarium 30m DEM + OSM `bridge`/`layer`/`embankment`/`cutting` + 2-way Street View slope cross-check BEFORE 3D assembly, locking every side-road junction join strictly to **`max_join_dy_m = 0.000 m`**.
5. **Automated `seg_02+` Guard & Static Audit Enforcement (`pre_tool_guard.py` + `static_audit.py`):**
   - 100% backward compatible for `seg_01`.
   - For `seg_02+`, mechanically requires `z18` + `metric_<seg>_<km>.png`, enriched geo JSON (`side_roads_full` + `building_footprints`), Blueprint Fishbone + Vertical Profile Lock sections, `geo_scouting_ref`, Fishbone captures (`>= 2`) or `side_road_survey_note` (`>= 20` chars), and `vertical_profile_lock` (`max_join_dy_m <= 0.001 m`).

### Pillar B — TOE3 Lightweight 3D, Texture/PBR & Spherical-Normal Foliage Standard (`seg_02+`)
1. **Regional Trim-Sheet + Modular Kit + 70–80% Core Reuse (Supersedes Rigid `+25-30 GLBs/km` on `seg_02+`):**
   - From `seg_02` onward, **reuse 70–80%** of the existing `147+` core GLB & PBR library (`assets/world_vn/`). Generate facade, roof, workshop, and neighborhood variety via **Modular Kit assembly** (`assets/world_vn/modular/kit_toe3_*`) combined with **`0 byte` MultiMesh Vertex Color `tint_rgb`** (`SectorAssetBatcher.gd`) instead of creating `6-10` new redundant PBR sheets per km.
   - Model new bespoke GLBs for iconic **Hero Landmarks** (`Nga Tu Bon Nuoc`, `Tam Hiep`, `Amata`, `Tram BOT`, `Cau La Nga`, `Da Ba Chong`, `Deo Bao Loc`, `Doi che`, `Deo Prenn`, `TP. Da Lat`, etc.) plus regional modular pieces and regional trim-sheets whenever additional detail elevates scenery realism.
2. **Shared `256x256` Micro-Detail Normal (`vn_detail_micro_normal.png`, `~0.08 MB` VRAM):**
   - Bind via `SectorAssetBatcher.apply_shared_detail_normal()` (`detail_enabled = true`, `DETAIL_UV_1`) on opaque modular/building `StandardMaterial3D` surfaces to add close-up stucco/concrete crispness without upscaling albedo sheets.
3. **TOE3 Foliage Standard in Blender 5.3 (`tools/blender/world_vn/toe3_kit_utils.py`):**
   - Share at most **1–2 Foliage Atlases** across all lowland/midland/highland vegetation (`vn_foliage_atlas_rgba.png`, `+0` new atlases unless adding a distinct biome like Da Lat pine).
   - **Mandatory Spherical/Radial Normals (`apply_spherical_normals`):** Bake outward radial split custom normals onto every foliage crown (`>= 85%` crown verts with `dot >= 0.65`, verified in binary glTF by `verify_world_vn_assets.py`) so sunlight shades canopies as soft round volumes rather than flat cards.
   - **Tight Alpha-Cutout Leaf Cards (`build_tight_leaf_card_verts`):** Use cropped hexagonal/octagonal cards trimming `~22%` empty alpha corners to cut mobile GPU overdraw; keep `alphaMode=MASK` (`0.45`), `doubleSided=true`, `meshes/generate_lods=false`, and forest-green `(44, 82, 34)` alpha-0 pre-fill + 18-pass dilation.
   - **`0 byte` Per-Tree Color Variation:** Bake neutral white `COLOR_0 = (1,1,1,1)` in Blender and vary deep-forest/olive/sunlit-lime hues per tree instance via `tint_rgb` (`[0.72..1.18]`) in `SectorAssetBatcher.gd`.

### Pillar C — Mobile-Only Asset-Only DLC `.pck` Packaging & Empirical Godot `4.7.2` Compression Lock
1. **Mobile-Only Default vs `--mode desktop-qa` (`tools/pipeline/build_rt01_dlc_pck.gd` & `build_dlc_packs.py`):**
   - Production Mobile-Only `.pck` (`--mode mobile`, default) strips PC-only `.s3tc.ctex` / `.bptc.ctex`, raw `assets/world_vn/textures/*.{jpg,png}`, and raw `.glb` sources whenever valid sibling `.import` + `.godot/imported/*.scn` / mobile `.ctex` targets exist.
   - Verified on `rt01_saigon_dalat` (`152` GLBs, `56` PBRs, `seg_01` `5.20 km`): shrinks `pack_rt01_saigon_dalat.pck` from **`61.66 MB -> 27.64 MB` (`-55.2%`)** while preserving `100%` Asset-Only Gate, `0%` sharpness loss, and `--verify-mobile-only` CI verification.
   - **Flexible Organic `.pck` Quality Policy (Founder-Locked):** Mobile-Only `.pck` eliminates PC/raw bloat (`-55%`) and TOE3 reuses 70–80% of core kits intelligently, **however `.pck` size is NOT artificially frozen at ~28 MB — it is explicitly allowed to grow organically whenever additional regional detail, landmarks, modular kits, or trim-sheets elevate scenery realism** (hard caps stay `< 1.8 GiB` per `.pck` and Base `< 100 MB GREEN`).
   - Desktop QA companion (`--mode desktop-qa` -> `pack_rt01_saigon_dalat_desktop_qa.pck`) stays available for standalone PC testing.
2. **Empirical Godot `4.7.2` Texture Compression Lock (Measured Across All `55` World VN Textures):**
   - `compress/mode=2, high_quality=false` (**ETC2**, `RGB8` 4 bpp / `RG11` & `RGBA8` 8 bpp): **`17.50 MB`** disk & runtime VRAM (`4.82 bpp` avg, **`0 ms`** CPU transcode) -> **LOCKED PRODUCTION DEFAULT**.
   - `compress/mode=2, high_quality=true` (**ASTC 4x4** — Godot `4.7.2` exposes no ASTC `6x6`/`8x8` toggle in `.import`): `28.84 MB` (`+64.8%` larger disk & VRAM, 8 bpp uniform) -> **NOT used globally** (optional zero-cost tie only on 8 bpp RGBA/normal maps).
   - `compress/mode=4` (**BasisU UASTC+RDO 1.0**): `14.05 MB` disk (`-3.46 MB`), but transcodes to 8 bpp ASTC 4x4 on mobile (**`+11.33 MB` runtime VRAM** + CPU load stall) -> **deferred unless CDN download size ever outweighs mobile VRAM headroom**.

---

## Revision 6.1 Mandate (2026-12-27 — `v0.2.7`, Architectural Realism, Road-Edge Softening & Hybrid Organic Assets)

### Pillar D — Blender 5.3 Architectural Realism & Hybrid Organic Asset Pipeline (`stage >= 8` & `seg_02+`)
1. **Baked Vertex AO & Ground Dirt (`bake_vertex_ao_and_dirt()`):** All `stage >= 8` architectural, hero, and modular GLBs MUST bake `0.0-0.8 m` foot dirt (`0.62 -> 1.00`) plus crevice/eave AO into `COLOR_0` (`verify_world_vn_assets.py:verify_baked_vertex_ao()` enforces `span >= 0.08` & `min_luma <= 0.82`; flat `(1,1,1)` white meshes FAIL; legacy `stage 1..7` GLBs remain 100% exempt).
2. **Beveled Silhouettes & Weighted Normals (`apply_bevel_weighted_normals()`):** Apply 1-segment Bevel (`1.5-4 cm`) + Blender 5.3 native Weighted Normals on columns, arches, eaves, and walls so sunlight highlights crisp architectural edges rather than harsh 90-degree CG boxes.
3. **3D Recessed Windows, Reflective Sky Glass & Metric Trim-Sheet UVs:** Build real `12-18 cm` recessed window cutouts (`build_recessed_window_cutout()`) with 3D frames/sills and assign a dedicated sky-reflective glass material (`make_reflective_glass_mat()`, `roughness <= 0.12`, CI cap `<= 0.16` via `verify_reflective_glass_materials()`) strictly separated from matte plaster/concrete (`roughness >= 0.80`).
4. **Hybrid Organic Asset Pipeline (Strict `ADR-0006` Compliance):** Organic props, foliage trunks, boulders, and street clutter may seed from `blender:search_assets` (CC0 ONLY) or `blender:generate_3d`, followed by mandatory Blender 5.3 Decimate/Retopo -> Bake Normal + AO (`COLOR_0`) + Spherical Normals -> 0-brand / 0-political verification.

### Pillar E — Roadside Scenery, Dual-Mode Road-Edge Softening & Locked `seg_02+` Mobile Budgets
1. **TOE3 Roadside Verge Grass/Weed Scatter (`RoadsideVergeScatter.gd`):** Dedicated `512x512` `vn_verge_grass_atlas_rgba.png` (`~0.17 MB` ETC2, `alpha_dilated`) + `3` TOE3 grass/weed tuft GLBs (`grass_vn_toe3_verge_tuft_a/b`, `shrub_vn_toe3_verge_weed_c`, spherical normals, `meshes/generate_lods=false` on ALL `stage >= 8` foliage `.glb.import`). `RoadsideVergeScatter.gd` bakes `<= 2-4 DC` non-colliding, shadowless MultiMeshes on `VISUAL_LAYER_WORLD_DETAIL` (full on `seg_02+`, conservative on `seg_01`, `0` asphalt intrusion). `static_audit.py` enforces mandatory `"verge_clutter"` (or `>= 10` verge tufts) on every `seg_02+` sector JSON (`seg_01` exempt).
2. **Dual-Mode Road-Edge Weathering & Ground Contact Depth:** `vn_road_asphalt.gdshader` reads inverted vertex `COLOR.a` (`raw_edge = 1.0 - COLOR.a`: `COLOR.a = 1.00` clean interior/bridges/plazas/legacy `rt00`; `0.55` -> `raw_edge 0.45` urban curbed gutter grime `0.3-0.6 m`; `0.05` -> `raw_edge 0.95` open shoulder laterite/gravel transition `0.8-1.4 m`); `BuildingPlinthMesher.gd` emits Ground Contact AO Skirts; vegetation uses **3-tier organic variation** (`scale 0.85..1.18`, `tilt 1-4 deg`, random yaw, `tint_rgb [0.72..1.18]`).
3. **Locked Live Vulkan `medium` Performance & Visual QA Gates (Superseded by Rev 6.3-6.4 Ceilings Below):** Baseline Rev 6.1 established `seg_01 <= 270 DC / <= 290k` Prims and `seg_02+ <= 290 DC / <= 310k` Prims (`< 350 DC` / `<= 360k` hard ceiling, `<= 230 MB` VRAM, `0` leaks, `0` self-culling), with Pillar 2 (`qa-gameplay-tester`) grading beveled highlights, ground contact depth, 3D recessed glass, and soft road-edge transitions via `read_file`.

---

## Revisions 6.2 & 6.3 Summary (2026-12-28 — `v0.2.10` & `v0.2.14`, Permanently Locked)

- **Revision 6.2 (`v0.2.10` Look-Dev, Physical Albedo & Belt 2-3 Depth):** Shared per-owner `16x16x16` RGB8 `EnvColorLut` 3D LUT (`G=0.000` shadow lift -> `0` cockpit green cast across Driving & Garage 3D), Physical Albedo cap (`sRGB <= 0.85`, no pure white, no neon grass `mean HSV sat <= 0.62`, matte roughness `>= 0.45`), Belt 2-3 bamboo/fence kit (`+0 B` VRAM), outer DEM horizon berms strictly outside `|lat| >= 115 m`, and `[REV62_HORIZON]` / `[REV62_BELT23]` / `[LOOKDEV_INVARIANT]` CI gates.
- **Revision 6.3 (`v0.2.14` Visual Realism Overhaul):** Real-time Belt-1 roadside shadows on `medium` (`bsvn_belt_tier == 1`, `medium` PSSM `100 m`, `shadow_blur = 0.95 >= 0.85`), crisp Day (`sun 2.30 / sky_c 0.48 / amb 0.26 / op 0.94`) & Sunset (`2.25 / 0.45 / 0.90`) keeping `SSAO=false` & 5-state Night invariants, contiguous 20-24 m shophouse rows + VN street chaos props, weathered `paved_lots` concrete shader (`COLOR.a = 0.15`), deepened Contact AO collars, 3-layer riverbanks (`[REV63_RIVERBANK]`: `RiverbankRevetmentBuilder.gd` arc-length stone rip-rap + `>= 4` reeds/hyacinth + wave-rippled shoreline canopy reflection), `>= 4` 3D 5-18F verticality clusters/sector (`[REV63_VERTICALITY]`), `HorizonMidRibbon >= 600 m` / `haze_factor >= 0.65`, and 4-frame cross-sector Vulkan GPU retire window (`<= 230 MB` VRAM every frame).

---

## Revision 6.4 Mandate (2026-12-28 — `v0.2.15` Build `41`, Permanent Studio Lock)

### Pillar F — Anti-Crumpled-Paper Architectural PBR Normals (`[REV64_PBR_NORMAL]`, CI-Enforced)
1. **Ban Raw Albedo Luminance Derivative Normals (`strength > 1.0`):** Raw Sobel/Scharr luminance conversion on painted stucco/plaster photos converts paint blotches, rain streaks, and JPEG grain into lumpy "crumpled paper" relief under oblique sunlight. All architectural `*_normal.png` maps MUST pass through **bilateral / edge-aware filtering (`strength 0.6 - 0.9`, `mean_slope <= 0.08`)** that flattens surface stains/grain and preserves only crisp architectural grooves, window reveals, mortar seams, and corrugated metal ribs.
2. **Architectural `normalTexture.scale` Hard Cap:** Enforce **`normalTexture.scale <= 0.45`** on architectural plaster and painted walls (`0.25 - 0.40` plaster/paint walls, `0.45 - 0.55` corrugated roofs/brick; natural stone/bark exempted up to `0.65`).
3. **Subtle `UV2`-Gated Micro-Detail Normal:** Keep `vn_detail_micro_normal.png` soft (**`mean_slope <= 0.05`**) and **FORBID** attaching `detail_normal` (`SectorAssetBatcher.apply_shared_detail_normal()`) to any atlas-mapped (`albedo_texture != null`) surface lacking `UV2` (`TEXCOORD_1`) so a `256x256` micro-normal NEVER stretches 1:1 across a whole building facade.
4. **High-Quality Normal Map Compression (`compress/high_quality=true`):** Override the global `high_quality=false` ETC2 default strictly for tangent-space normal maps: ALL `*_normal.png.import` files in `assets/world_vn/textures/` and `assets/models/traffic/` MUST set **`compress/high_quality=true`** to eliminate 4x4 ETC2 oblique-sun block artifacts.
5. **Large-Wall Anti-Stretch UV Audit:** Audit all large architectural walls (**`>= 7 m`** wide) against stretched `< 256 px` atlas patches; remap wide walls onto metric UVs or clean subdivided architectural panels.

### Pillar G — Hybrid 3D Vehicles, Heavy Machinery & Vessels (`[REV64_VEHICLE_QUALITY]`, CI-Enforced)
1. **Ban `200 - 500` Tri BMesh Box Vehicles/Machinery/Barges Forever:** Every road vehicle, construction machine, port crane, and river barge MUST be built as **Hybrid 3D (`1,200 - 3,800` tris/mesh; target `1,500 - 3,500` tris; multi-bike parked row `2,000 - 3,200` tris; compound yards `<= 7,500` tris)** with Smooth/Weighted Normals and **`meshes/generate_lods=true`** in `.glb.import`.
2. **Strict Vehicle/Machinery PBR Material Isolation:** **FORBID** vehicles, heavy machinery, cranes, and vessels from reusing building/concrete/industrial wall atlases (`mat_km02_industrial`, `mat_km03_port_logistics`, `mat_facades_*`, etc.) or architectural wall normal maps (`normal_scale <= 0.15` or `0.0` on painted bodies). Mandate dedicated automotive/marine PBR materials:
   - Glossy body paint (`roughness 0.20 - 0.38`, `COLOR_0` white for `0 byte` MultiMesh `tint_rgb` color variation),
   - Dark sky-reflective glass (`roughness <= 0.12`),
   - Matte rubber tires (`roughness >= 0.80`),
   - Chrome/metallic trim, emissive headlights/taillights, and original brand-free Vietnamese white/yellow license plates (`ADR-0006`).
3. **Shared `v0.3.0`-Ready Base Traffic Fleet (`assets/models/traffic/`):** Store the `7` core road vehicles (`traffic_vn_motorbike.glb`, `traffic_vn_sedan.glb`, `traffic_vn_suv_pickup.glb`, `traffic_vn_box_truck.glb`, `traffic_vn_flatbed_truck.glb`, `traffic_vn_container_tractor.glb`, `traffic_vn_coach_45.glb`) inside Base (`< 100 MB GREEN`, registered in `data/world_catalogs/base_props.json`), rigged with separate `Body` + `Wheel_*` axle-pivot child nodes and `-Z` forward orientation for direct reuse in `v0.3.0` Traffic AI across `rt00` and `rt01..rt04` (eliminating duplicate static copies in `assets/world_vn/props/`).
4. **Tiered Parked `vis_range` & Locked Rev 6.4 Mobile Budgets:** Apply tiered visibility ranges on static parked MultiMeshes (`120 m` small vehicles/bikes, `200 m` trucks & coaches, `380 m` cranes & barges), holding Live Forward Mobile Vulkan `medium` targets at **`<= 305 DC` / `<= 335k` 1P Prims** (`< 350 DC` / `<= 360k` hard ceiling, `high <= 400 DC`, `<= 230 MB` VRAM, `0` leaks).

### Pillar H — Thin Facade `Main.gd <= 400 L`, Proactive SSOT Archival & Close-Up Visual QA Mandate
1. **Thin Facade `scenes/Main.gd <= 400` L Hard Cap:** Lock `scenes/Main.gd <= 400` lines (`GameConstants.MAIN_FACADE_MAX_LINES = 400`), delegating to `scenes/main/*` (`<= 500` L each). All `v0.3.0+` Traffic AI and Economy orchestration MUST live in `scenes/main/`, `world/traffic/`, and `world/economy/`.
2. **Proactive SSOT Archive Discipline:** Emit proactive archival warnings whenever Tier-1 fast-boot docs (`PROJECT_STATE`, `ARCHITECTURE_MAP`, `MAP_PRODUCTION_STANDARD`) exceed **`14 KB`**, `BUG_LEDGER.md` exceeds **`22 KB`**, or `SPRINT_BOARD.md` exceeds **`30 KB`** (retiring older history cleanly into `docs/studio/ARCHIVE/` well before the `40 KB` hard CI cap).
3. **Mandatory Close-Up Wall & Vehicle Live Vulkan Visual QA (`P1 BLOCK` Gate):** Every release's Live Forward Mobile Vulkan PNG proof set MUST include dedicated **`1280x720` oblique sunlit close-ups** of Belt-1 shophouse/warehouse walls AND parked cars/trucks/motorbikes/excavators/cranes/river barges, dual-inspected via `read_file` by BOTH `qa-gameplay-tester` and Executive Producer. Crumpled-paper walls or box-mesh vehicles trigger an **automatic `P1 BLOCK`**.

---

## Revision 6.5 Mandate (2026-12-29 — `v0.2.18` Build `44`, Engine-Enforced Realism & Light CI Lock)

**Design Principle ("Fix at the Root in Engine/Helper instead of Bloat CI"):** Any visual or geometric invariant that the Engine or map helper can enforce deterministically at build/runtime MUST live in Godot Engine / `corridor_kit`, keeping CI strictly focused on static invariants that runtime cannot repair (size budgets, Asset-Only Mobile-Only `.pck`, 7/7 empty signing keys, IP/political/emoji neutrality, `[MAP_SEAM]` road/DEM joins, `survey_evidence`, VI/EN parity, `Main.gd <= 400 L`, static normal `mean_slope <= 0.08` & `compress/high_quality=true`, foliage alpha-dilation, Hybrid 3D vehicle tris).

### Pillar I — Mobile Foliage Shader (`shaders/vn_foliage_mobile.gdshader`) Replacing `[SPHERICAL]`
1. **Retire Rigid `[SPHERICAL]` CI Lock:** Forcing `>= 85%` crown vertices outward from a single sphere centroid prevented natural multi-tier spreading canopies (turning rubber trees into plastic lollipop spheres). Remove `verify_spherical_normals()` from `verify_world_vn_assets.py`.
2. **Global Mobile Foliage Shader (`+0 DC`, `+0 MB VRAM`):** Bind `res://shaders/vn_foliage_mobile.gdshader` automatically in `SectorAssetSanitizer.gd` and `RoadsideVergeScatter.gd` across ALL alpha-scissor foliage (`tree_*`, `forest_*`, `shrub_*`, `grass_*`, `foliage_vn_*`), preserving original atlas textures (`vn_foliage_atlas_rgba.png`, `vn_verge_grass_atlas_rgba.png`, `vn_rev63_river_reeds_rgba.png`) and MultiMesh `COLOR` (`tint_rgb`). Features: soft upward-blended hemisphere shading, warm sun backlight translucency (`BACKLIGHT`), and quality-tiered gentle vertex wind sway (`Low = 0.0`, `Medium = 0.65`, `High = 1.0`, base-locked via local height `smoothstep`), prewarmed in `ShaderPrewarmer.gd` and uniform-synced in `SectorStreamer.gd`.

### Pillar J — Engine Auto-Ground-Snapping, Material Sanitization & Synchronized Utility Pole-Wire Standard
1. **Modular Engine Sanitizer (`world/map/SectorAssetSanitizer.gd` `<= 350 L`, keeping `SectorAssetBatcher.gd <= 500 L`):**
   - **Smart Ground Snapping:** Automatically re-snaps `tree_*`, `forest_*` / `treeline`, `shrub_*`, `utility_pole`, and roadside streetlamps (`lamp_single_curved`, `lamp_y_arm`, `street_lamp`) + roadside signs onto `flat_terrace` concrete top Y (when inside a raised terrace) or `dem.sample_ground_y(x, z)`. Wide forest groves (`forest_*`, `treeline`) sample all 4 rotated footprint corners and seat at `min_corner_y - 0.35 m` so downhill trunks never hover on slopes. Automatically skips bridge decks/lamps, road medians, floating aquatic foliage (`water_hyacinth`, `river_reeds`), and items flagged `"no_ground_snap": true`.
   - **Runtime Material Guardrails:** Clamps architectural/building surface `normal_scale <= 0.45` (exempting stone/bark up to `0.65`) and enforces `vertex_color_use_as_albedo = false` on skip-materials (glass/rubber/chrome/lights/plates). Retires per-GLB `verify_rev64_glb_normal_scales()` from CI while keeping static texture `mean_slope <= 0.08` + `compress/high_quality=true` in CI.
2. **Synchronized Utility Poles & Overhead Wires (`StreetDetailMesher.gd` + `corridor_kit/scenery.py`):**
   - `StreetDetailMesher.gd` auto-snaps `mode == "pole_span"` endpoints `(p0.y, p1.y)` to the exact same `flat_terrace`/DEM ground elevation used by `SectorAssetSanitizer.gd`, guaranteeing 3 MV power lines stay locked on the `8.35 m` cross-arm and telecom cables on `6.05 m`.
   - Shared `corridor_kit` helper `build_synced_pole_wire_run(...)` enforces building OBB clearance, streetlamp separation (`>= 2.0 m`), perpendicular cross-arm yaw alignment (`local X` perpendicular to span), segment-vs-OBB span clearance, `mode: "pole_span"` base coordinates, and `>= 2` connected poles per run (zero orphan poles or orphan wires).

### Pillar K — Engine-Enforced Horizon & Runtime GDScript Look-Dev Gate
1. **Auto-Clamped Soft Horizon & Forest-Only Far Ring (`Horizon25DBackdrop.gd`):** Engine automatically clamps `haze_factor` to `[0.65..0.90]`, pushes explicit `horizon_25d_ribbons` points `< 650 m` from mainline outward (`>= 650 m`), and renders 100% forest hills on `HorizonFarRing360` whenever a sector's mid-ribbons are all forest/hills/river (or `"far_ring_band": "forest"`), closing `QA-V0217-P2-01` and retiring the 107-line `[REV62_HORIZON]` Python audit.
2. **Runtime GDScript Look-Dev Gate:** Retire the brittle 278-line `_check_lookdev_sources` regex parser from `static_audit.py` and replace it with direct runtime Godot assertions in `tests/domains/test_v0218_engine_realism_rev65.gd` verifying live `EnvSkyPresets`, `EnvQualityAA`, and `Garage3DTurntable` values.
