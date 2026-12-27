# ADR-0008: Real-World Vietnam Map Architecture, Stage A Fishbone Geo Pipeline & TOE3 Asset/DLC Standard (`v0.2.x` — Rev 6.0)

- **Date:** 2026-12-27 (Original: 2026-12-25)
- **Status:** Accepted (Founder-Locked — **Revision 6.0**)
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
   - From `seg_02` onward, **reuse 70–80%** of the existing `147+` core GLB & PBR library (`assets/world_vn/`). Generate facade, roof, workshop, and neighborhood variety via **Modular Kit assembly** (`assets/world_vn/modular/kit_toe3_*`) combined with **`0 byte` MultiMesh Vertex Color `tint_rgb`** (`SectorAssetBatcher.gd`) instead of creating `6-10` new PBR sheets per km.
   - Model new bespoke GLBs strictly for iconic **Hero Landmarks** (`Tram BOT`, `Cau La Nga`, `Da Ba Chong`, `Deo Bao Loc`, `Doi che`, `Deo Prenn`, `TP. Da Lat`, etc.) plus targeted regional modular pieces (`~3-10` new GLBs per km/biome as genuinely needed) and at most **1–2 Regional Trim-Sheets per biome** (e.g., highland basalt cliff, pine forest, Da Lat architecture).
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
   - Desktop QA companion (`--mode desktop-qa` -> `pack_rt01_saigon_dalat_desktop_qa.pck`) stays available for standalone PC testing.
2. **Empirical Godot `4.7.2` Texture Compression Lock (Measured Across All `55` World VN Textures):**
   - `compress/mode=2, high_quality=false` (**ETC2**, `RGB8` 4 bpp / `RG11` & `RGBA8` 8 bpp): **`17.50 MB`** disk & runtime VRAM (`4.82 bpp` avg, **`0 ms`** CPU transcode) -> **LOCKED PRODUCTION DEFAULT**.
   - `compress/mode=2, high_quality=true` (**ASTC 4x4** — Godot `4.7.2` exposes no ASTC `6x6`/`8x8` toggle in `.import`): `28.84 MB` (`+64.8%` larger disk & VRAM, 8 bpp uniform) -> **NOT used globally** (optional zero-cost tie only on 8 bpp RGBA/normal maps).
   - `compress/mode=4` (**BasisU UASTC+RDO 1.0**): `14.05 MB` disk (`-3.46 MB`), but transcodes to 8 bpp ASTC 4x4 on mobile (**`+11.33 MB` runtime VRAM** + CPU load stall) -> **deferred unless CDN download size ever outweighs mobile VRAM headroom**.
