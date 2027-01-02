---
name: blender-asset-pipeline
description: >-
  Standard operating procedure for creating, importing, PBR-tuning, rigging,
  UV-templating custom bus liveries, TOE3 modular/trim-sheet/beveled/recessed/
  vertex-AO architecture, 2K CC0 EXR HDRIs, photo-real 1024 terrain PBRs, 2048
  dense micro-leaf foliage with 100% Vertex AO, macro jungle pass kits, bilateral
  anti-crumpled PBR normals, smooth curved LOD0 traffic GLBs, Hybrid 3D machinery
  and vessels, and verifying 3D GLB assets in Blender 5.3 MCP for Godot 4.7.2
  (ADR-0008 Rev 6.6). Use whenever art-blender-lead builds sleeper buses, interiors,
  traffic vehicles, terrain/foliage PBRs, or Vietnam props.
---

# Blender 5.3 MCP -> Godot 4.7.2 Vehicle & TOE3 World Asset Pipeline SOP (`ADR-0008 Rev 6.6`)

Only **`art-blender-lead`** may operate Blender MCP (single-lock resource — never run two Blender MCP sessions concurrently). Defer all numeric Draw Call, VRAM, Primitives, normal-slope, and polycount limits to **`core/GameConstants.gd`** (`MAP_STANDARD_REV`) and **`docs/studio/MAP_PRODUCTION_STANDARD.md`**, and read live GLB, PBR, VRAM vs cap, and foliage AO counts from **`session_start.py`** and **`verify_world_vn_assets.py`**.

## Step 1: Preflight & Clean Scene
1. Call `blender:get_addon_status` first if sourcing external CC0 references (`polyhaven`, `sketchfab`).
2. **NEVER** call `bpy.ops.wm.read_factory_settings()` (drops MCP addon connection; blocked mechanically by `pre_tool_guard.py`).
3. Use `tools/blender/world_vn/toe3_kit_utils.py:clear_blender_scene()` to remove `MESH`/`EMPTY`/`ARMATURE` objects and orphan data-blocks safely.

## Step 2: Sleeper Bus & Custom Livery UV Standards
1. **Real-World Metric Scale & Axes:** Standard Vietnamese sleeper bus `12.18m L x 2.50m W x 3.58m H`; forward axis normalized to Godot `-Z`, wheels resting flush at `Y = 0.0`.
2. **BUSSID-Style Custom Livery UV Layout:** Keep outer painted body panels on a dedicated material slot (`livery_body`) with clean non-overlapping orthographic side/front/rear/roof UV islands on a `2048x2048` template PNG (`assets/textures/liveries/<bus_id>_template.png`).
3. **Interactive Node Hierarchy:** Name animated vehicle/cockpit sub-meshes cleanly (`Wheel_FL..RR`, `SteeringWheel`, `Wiper_L/R`, `Door_Front/Mid`, `Mirror_L/R`, `Needle_Speed/RPM`, `GearLever`).
4. **Commercial IP & Neutrality (`ADR-0006` + `ADR-0008 Rev 6.6`):** Zero unlicensed real brands, zero political/government/military/religious/flag elements.

## Step 3: TOE3 Architecture, HDRIs, Photo-Real Terrain, Dense Micro-Leaf Foliage & Macro Jungle Kits (`ADR-0008 Rev 6.6`)
1. **70-80% Kit Reuse & Modular Trim-Sheets:**
   - Reuse the existing `assets/world_vn/` library (check live GLB, PBR, VRAM vs cap, and foliage AO counts injected by `session_start.py`, plus `verify_world_vn_assets.py` and `docs/studio/MAP_PRODUCTION_STANDARD.md`). Avoid redundant per-building textures while permitting organic `.pck` growth whenever regional landmarks or kits elevate realism (`< 1.8 GiB` `.pck`, Base `< 100 MB GREEN`).
   - Build variety via **Modular Kit pieces** (`assets/world_vn/modular/kit_toe3_*`), Belt 2-3 depth kits, shared `vn_detail_micro_normal.png` (`UV2`-gated only), and **`0 byte` MultiMesh Vertex Color `tint_rgb`** (`SectorAssetBatcher.gd`), using true metric Trim-Sheet UVs.
   - Export all world GLBs via `toe3_kit_utils.export_toe3_glb()` enforcing strictly external relative `../textures/*` URIs (never embedded image binaries), `doubleSided=false` on opaque meshes, `Y = 0.0` ground-seating, and `COLOR_0` preservation.
2. **Architectural Realism, Physical Albedo & Shader-Ready UVs (CI-Enforced):**
   - **Physical Albedo & Natural Softness:** Strictly forbid pure white (`sRGB > 0.85` / untextured linear `> 0.70`) on paint, walls, signs, curbs, poles, and vehicle shells; lock realistic white to **`sRGB 0.72 - 0.84`** with subtle warm/dusty tint. Forbid neon high-saturation grass/foliage (`mean HSV saturation <= 0.62`). Mandate matte roughness variation (`>= 0.45` non-glass matte) and Baked Vertex AO (`verify_world_vn_assets.py`).
   - **Baked Vertex AO & Ground Dirt (`bake_vertex_ao_and_dirt()`):** Bake `0.0-0.8 m` foot dirt gradient (`0.62 -> 1.00`) + eave/crevice AO into `COLOR_0` (`span >= 0.08`, `min_luma <= 0.82`).
   - **Beveled Silhouettes & Weighted Normals (`apply_bevel_weighted_normals()`):** Apply 1-segment Bevel (`1.5-4 cm`) + Blender 5.3 native Weighted Normals on columns, cornices, walls, and arches.
   - **3D Recessed Windows, Weathered Walls & Parallax Interiors:** Model real `12-18 cm` recessed window frames/sills with sky-reflective glass (`roughness <= 0.12`, CI `<= 0.16`) separated from matte plaster (`>= 0.80`), authored cleanly for `vn_arch_weathered_mobile` and `vn_parallax_interior` (4 VN room atlas variants) plus `vn_granite_triplanar` for highland rock/cliff heroes.
3. **2K CC0 `.exr` HDRIs & Photo-Real `1024` Terrain PBRs:**
   - Author/maintain `2K` (`2048x1024`) CC0 `.exr` HDRIs in `assets/hdri/` for Day/Sunset/Night Forward Mobile `AT_CUBEMAP_PASS` skies.
   - Compile photo-real `1024x1024` terrain PBRs (`compress/high_quality=true` normals, `0` procedural polka-dots) for Tay Nguyen red basalt laterite clay (with erosion rills), Poly Haven CC0 mossy tropical grass, and weathered highland granite.
4. **Dense Micro-Leaf Foliage (`2048`), `100%` Foliage Vertex AO & Mountain-Pass Macro Cover (`vn_foliage_mobile.gdshader`):**
   - Share the `2048x2048` dense micro-leaf rainforest foliage atlas (`0.00%` alpha halo; pre-fill `alpha == 0` pixels with forest green before 18-pass edge dilation) + `vn_verge_grass_atlas_rgba.png` + `vn_rev63_river_reeds_rgba.png`.
   - **Mobile Foliage Standard (Retiring Legacy Spherical Normals):** Use tight cropped leaf cards (`build_tight_leaf_card_verts()`), patch glTF to `alphaMode = "MASK"`, `alphaCutoff = 0.45`, `doubleSided = true` (never `BLEND`), set **`meshes/generate_lods=false`** on ALL foliage `.glb.import`, and bake **`COLOR_0` Vertex AO on `100%` of foliage GLBs** (verified live via `session_start.py` and `verify_world_vn_assets.py`) so `shaders/vn_foliage_mobile.gdshader` delivers crisp Height AO + hemisphere/backlight shading on natural multi-tier spreading canopies.
   - **Mountain-Pass Macro Jungle Kits:** Maintain low-tri slope-hugging cover pieces (`forest_vn_macro_jungle_carpet` `42x36 m` blanket and `shrub_vn_pass_verge_ferns_strip`) for dense pass slopes without excessive draw calls.
5. **Hybrid Organic Asset Workflow (Strict `ADR-0006` Compliance):**
   - Optionally seed complex organic clutter/rocks via `blender:search_assets` (CC0 Poly Haven / vetted open assets ONLY) or `blender:generate_3d`, then ALWAYS run a Blender 5.3 mobile pass: Decimate/Retopo -> Bake Normal + `COLOR_0` AO onto shared trim-sheets -> verify **0 real brands & 0 political/religious/flag elements**.

## Step 4: Anti-Crumpled PBR Normals (`[REV64_PBR_NORMAL]`) & Smooth Curved LOD0 Vehicles (`[REV64_VEHICLE_QUALITY]` + `ADR-0008 Rev 6.6`)
1. **Bilateral Architectural PBR Normals (`[REV64_PBR_NORMAL]`):**
   - Ban raw albedo luminance derivative normals (`strength > 1.0`). Compile ALL architectural `*_normal.png` maps with bilateral/edge-aware filtering (`strength 0.6-0.9`, `mean_slope <= GameConstants.REV64_WALL_NORMAL_MEAN_SLOPE_MAX`).
   - Lock wall `normalTexture.scale <= GameConstants.REV64_WALL_NORMAL_SCALE_MAX` (stone/bark up to `0.65`). Keep `vn_detail_micro_normal.png` within `GameConstants.REV64_DETAIL_MICRO_SLOPE_MAX` and FORBID attaching `detail_normal` to atlas-mapped (`albedo_texture != null`) surfaces lacking `UV2`.
   - Audit large walls (`>= 7 m` wide) against stretched `< 256 px` atlas crops; use metric UVs or subdivided architectural panels.
2. **Smooth Curved LOD0 Traffic Fleet & Hybrid 3D Machinery/Vessels (`[REV64_VEHICLE_QUALITY]` + `Rev 6.6`):**
   - **Ban `200 - 500` tri bmesh box vehicles, cranes, excavators, and barges!**
   - **Shared `v0.3.0`-Ready Base Traffic Fleet (`assets/models/traffic/`):** Maintain the `7` smooth curved LOD0 Traffic GLBs (`traffic_vn_{motorbike,sedan,suv_pickup,box_truck,flatbed_truck,container_tractor,coach_45}.glb`, polycounts strictly per `GameConstants.REV66_TRAFFIC_LOD0_MIN_TRIS..MAX_TRIS`, `Body` + `Wheel_*` pivots, `-Z` forward, `meshes/generate_lods=true`) sharing the **`1024` Automotive PBR Atlas** (`roughness` per `GameConstants.REV64_VEHICLE_PAINT_ROUGH_*`, `normal_scale <= REV64_VEHICLE_PAINT_NORMAL_SCALE_MAX`, `COLOR_0` white for `tint_rgb`, reflective glass `<= 0.12`, matte rubber `>= 0.80`, chrome trim, emissive lights, original brand-free VN plates).
   - **Heavy Machinery & Vessels:** Keep excavators, port cranes, and river barges within `GameConstants.REV64_VEHICLE_MIN_TRIS..MAX_TRIS` (`Smooth/Weighted Normals`, `meshes/generate_lods=true`) with dedicated automotive/marine PBR — **FORBID** reusing building/concrete/wall atlases on vehicles, machinery, or barges.

## Step 5: PBR Calibration, Texture Encoding & Godot 4.7.2 Import
1. Calibrate PBR per `docs/studio/ART_BIBLE.md` (`Metallic = 0.0` on stucco/concrete/masonry/glass, matte roughness `0.82-0.93`, glossy automotive clearcoat `0.18-0.28`, traffic paint per `GameConstants.gd`).
2. Encoding: **Lossless PNG** for alpha textures, livery UV templates, and linear maps (`normal`, `orm`, `emissive`); **ICC-free baseline JPEG** (`quality=88, subsampling=0`) for opaque sRGB albedos. Keep `compress/mode=2, high_quality=false` (ETC2 `4.82 bpp`) on sRGB albedos/ORMs, **AND MANDATE `compress/high_quality=true` on ALL normal map `.import` files** (`assets/world_vn/textures/*_normal.png.import`, `assets/textures/terrain/*_normal.png.import`, `assets/models/traffic/*_normal.png.import`) to prevent ETC2 blockiness under oblique sunlight.
3. Blender 5.3 bundled Python has NO Pillow (`PIL`) — use `bpy.data.images` + NumPy inside Blender, system `python` for Pillow.
4. Render Cycles QA sheets strictly into `_staging/world_vn_qa/` (never `assets/`) and inspect via `read_file`.
5. Run Godot import via `tools/ci/run_godot_guarded.ps1` (`--editor --quit --audio-driver Dummy --rendering-driver vulkan --rendering-method mobile`), **immediately verify/restore `project.godot` (`git checkout -- project.godot`)**, verify `compress/mode=2`, `compress/high_quality=true` on ALL normal `.import`s, `meshes/generate_lods=false` on foliage, `meshes/generate_lods=true` on vehicles/machinery/barges, then run `verify_world_vn_assets.py` (`100% PASS`).
