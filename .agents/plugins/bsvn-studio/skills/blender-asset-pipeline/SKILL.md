---
name: blender-asset-pipeline
description: >-
  Standard operating procedure for creating, importing, PBR-tuning, rigging,
  UV-templating custom bus liveries, TOE3 modular/trim-sheet/spherical-normal
  foliage, Rev 6.1-6.4 beveled/recessed/vertex-AO architecture, bilateral
  anti-crumpled-paper PBR normals, Hybrid 3D vehicles/machinery/vessels,
  hybrid organic assets, optimizing, and verifying 3D GLB assets in Blender 5.3
  MCP for Godot 4.7.2 (iOS Metal & Android Vulkan/GLES3). Use whenever
  art-blender-lead builds sleeper buses, interiors, traffic vehicles, or Vietnam props.
---

# Blender 5.3 MCP -> Godot 4.7.2 Vehicle & TOE3 World Asset Pipeline SOP (`ADR-0008 Rev 6.4`)

Only **`art-blender-lead`** may operate Blender MCP (single-lock resource — never run two Blender MCP sessions concurrently).

## Step 1: Preflight & Clean Scene
1. Call `blender:get_addon_status` first if sourcing external references (`polyhaven`, `sketchfab`).
2. **NEVER** call `bpy.ops.wm.read_factory_settings()` (drops MCP addon connection; blocked mechanically by `pre_tool_guard.py`).
3. Use `tools/blender/world_vn/toe3_kit_utils.py:clear_blender_scene()` to remove `MESH`/`EMPTY`/`ARMATURE` objects and orphan data-blocks safely.

## Step 2: Sleeper Bus & Custom Livery UV Standards
1. **Real-World Metric Scale & Axes:** Standard Vietnamese sleeper bus `12.18m L x 2.50m W x 3.58m H`; forward axis normalized to Godot `-Z`, wheels resting flush at `Y = 0.0`.
2. **BUSSID-Style Custom Livery UV Layout:** Keep outer painted body panels on a dedicated material slot (`livery_body`) with clean non-overlapping orthographic side/front/rear/roof UV islands on a `2048x2048` template PNG (`assets/textures/liveries/<bus_id>_template.png`).
3. **Interactive Node Hierarchy:** Name animated vehicle/cockpit sub-meshes cleanly (`Wheel_FL..RR`, `SteeringWheel`, `Wiper_L/R`, `Door_Front/Mid`, `Mirror_L/R`, `Needle_Speed/RPM`, `GearLever`).
4. **Commercial IP & Neutrality (`ADR-0006` + `ADR-0008`):** Zero unlicensed real brands, zero political/government/military/flag elements.

## Step 3: TOE3 Architectural Realism, Rev 6.2-6.4 Physical Albedo, Hybrid Organic Assets & Spherical-Normal Foliage (`ADR-0008 Rev 6.4`)
1. **70-80% Kit Reuse & Regional Trim-Sheets (`seg_02+`, Flexible Organic `.pck` Quality Policy):**
   - Reuse existing `assets/world_vn/` PBR atlases & `196+`-GLB library (`64` Square PoT PBRs). Avoid redundant per-building textures while permitting organic `.pck` growth whenever regional detail, hero landmarks, modular kits, or trim-sheets elevate scenery realism (`< 1.8 GiB` `.pck`, Base `< 100 MB GREEN`).
   - Build variety via **Modular Kit pieces** (`assets/world_vn/modular/kit_toe3_*`: walls, gable roofs, awnings, balconies) + Belt 2-3 depth kit (`forest_vn_bamboo_grove.glb`, `kit_vn_corrugated_lot_fence.glb`) + shared `256x256` `vn_detail_micro_normal.png` (`~0.08 MB` VRAM) + **`0 byte` MultiMesh Vertex Color `tint_rgb`** (`SectorAssetBatcher.gd`), using true metric Trim-Sheet UVs (no stretched UV boxes).
   - Export all world GLBs via `toe3_kit_utils.export_toe3_glb()` enforcing strictly external relative `../textures/*` URIs (never embedded image binaries!), `doubleSided=false` on opaque meshes, `Y = 0.0` ground-seating, and `COLOR_0` preservation.
2. **Rev 6.1 Architectural Realism & Rev 6.2 Physical Albedo / Natural Softness Standard (CI-Enforced on ALL `stage >= 8` / `stage >= 10` GLBs AND ALL Future Coaches, Props & `v0.3.0+` AI Traffic):**
   - **Physical Albedo & No Pure White (`ADR-0008 Rev 6.2`, `stage >= 10` CI-Enforced):** Strictly forbid pure white (`sRGB > 0.85` / untextured linear `> 0.70`) on paint, walls, signs, curbs, poles, and vehicle shells; lock realistic white to **`sRGB 0.72 - 0.84`** with subtle warm/dusty tint (calibrated `baseColorFactor <= 0.86` linear on textured / `<= 0.70` untextured, effective `p95 sRGB <= 0.85`). Strictly forbid neon high-saturation grass/foliage (`mean HSV saturation <= 0.62`; weathered olive/bamboo tones only). Mandate roughness variation + micro-dust/wear (`roughnessFactor >= 0.45` on non-glass matte surfaces) + Baked Vertex AO contact grime on ALL future 3D assets (coaches, buildings, props, `v0.3.0+` AI traffic vehicles), verified mechanically by `verify_world_vn_assets.py:verify_physical_albedo_and_softness()`.
   - **Baked Vertex AO & Ground Dirt (`bake_vertex_ao_and_dirt()`):** Bake `0.0-0.8 m` foot dirt gradient (`0.62 -> 1.00`) + interior/eave crevice AO into `COLOR_0` so buildings ground firmly into terrain/plinths with zero extra texture VRAM. Verified mechanically by `verify_world_vn_assets.py:verify_baked_vertex_ao()` (`span >= 0.08`, `min_luma <= 0.82`; flat `(1,1,1)` white meshes FAIL!).
   - **Beveled Silhouettes & Weighted Normals (`apply_bevel_weighted_normals()`):** Apply 1-segment Bevel (`1.5-4 cm`) + Blender 5.3 native Weighted Normals (`Modifier WEIGHTED_NORMAL` / split custom normals) on columns, roof cornices, walls, and arches to catch crisp sunlight highlights instead of razor-sharp 90-degree CG boxes.
   - **3D Recessed Windows & Reflective Glass (`build_recessed_window_cutout()` + `make_reflective_glass_mat()`):** Model real `12-18 cm` recessed openings with 3D frames & sills and assign a dedicated sky-reflective glass material (`roughnessFactor <= 0.12`, CI cap `<= 0.16` via `verify_reflective_glass_materials()`) strictly separated from matte plaster/concrete (`roughness >= 0.80`).
3. **Hybrid Organic Asset Workflow (Organic Props, Foliage, Rocks & Street Clutter — Strict `ADR-0006` Compliance):**
   - For organic/complex hero clutter (boulders, tree trunks, street stalls, market crates, roadside rubble, regional props), optionally seed high-detail base geometry via `blender:search_assets` (CC0 Poly Haven / vetted open assets ONLY) or `blender:generate_3d`, then ALWAYS run a deterministic Blender 5.3 mobile optimization pass: **Decimate/Retopo** to strict mobile poly caps -> **Bake Normal + AO / `COLOR_0`** onto shared trim-sheets or atlas -> **Apply Spherical Normals** (if foliage) -> verify **0 real copyrighted brands & 0 political/flag/religious elements** (`ADR-0006` + `ADR-0008`).
4. **TOE3 Tree & Roadside Verge Foliage Standard (`tools/blender/world_vn/toe3_kit_utils.py`):**
   - Share core `vn_foliage_atlas_rgba.png` (`1024x1024`) for trees + dedicated `512x512` `vn_verge_grass_atlas_rgba.png` (`~0.17 MB` ETC2, `alpha_dilated`) for the 3 TOE3 roadside grass/weed tufts (`grass_vn_toe3_verge_tuft_a/b.glb`, `shrub_vn_toe3_verge_weed_c.glb`).
   - **Mandatory Spherical / Radial Normals:** Run `apply_spherical_normals(obj, blend=0.88, upward_bias=0.22)` (`mesh.normals_split_custom_set(...)` — Blender 5.3 native) on every tree/shrub/verge-tuft crown (`verify_world_vn_assets.py` enforces `>= 85%` radial alignment `dot >= 0.65`, `>= 90%@0.70` on hero trees).
   - **Tight Alpha-Cutout Leaf Cards:** Use `build_tight_leaf_card_verts()` (8-vert/6-tri cropped octagons trimming `~22%` empty alpha corners) to minimize mobile GPU overdraw.
   - **Foliage Material & Mipmap Safety:** Patch glTF JSON to `alphaMode = "MASK"`, `alphaCutoff = 0.45`, `doubleSided = true` (never `BLEND`); pre-fill `alpha == 0` pixels with forest green `(44, 82, 34)` before 18-pass edge dilation; bake neutral white `COLOR_0=(1,1,1,1)` for `0 byte` MultiMesh foliage `tint_rgb` variation (`[0.72..1.18]`). Every `stage >= 8` foliage GLB (trees + grass/weed tufts) MUST set `meshes/generate_lods=false` in `.glb.import`!

## Step 4: Anti-Crumpled-Paper PBR Normals (`[REV64_PBR_NORMAL]`) & Hybrid 3D Vehicles, Heavy Machinery & Vessels (`[REV64_VEHICLE_QUALITY]` — `ADR-0008 Rev 6.4`)
1. **Anti-Crumpled-Paper Architectural PBR Normals (`[REV64_PBR_NORMAL]`):**
   - **Ban raw albedo luminance derivative normals (`strength > 1.0`).** Compile ALL architectural `*_normal.png` maps with **bilateral / edge-aware noise suppression (`strength 0.6 - 0.9`, `mean_slope <= 0.08`)** that flattens paint blotches, rain stains, and JPEG grain while keeping only architectural grooves, window reveals, and metal ribs.
   - Lock **`normalTexture.scale <= 0.45`** on architectural plaster/painted walls (`0.25 - 0.40` walls, `0.45 - 0.55` corrugated/brick; natural stone/bark up to `0.65`).
   - Keep `vn_detail_micro_normal.png` subtle (**`mean_slope <= 0.05`**) and **FORBID** attaching `detail_normal` to atlas-mapped (`albedo_texture != null`) surfaces lacking `UV2` (`TEXCOORD_1`).
   - Audit large walls (**`>= 7 m`** wide) against stretched `< 256 px` atlas crops; remap wide walls to metric UVs or clean subdivided architectural panels.
2. **Hybrid 3D Vehicles, Heavy Machinery & Vessels (`[REV64_VEHICLE_QUALITY]`):**
   - **Ban `200 - 500` tri bmesh box vehicles, cranes, excavators, and river barges forever!** Build every road vehicle, construction machine, port crane, and vessel as **Hybrid 3D (`1,200 - 3,800` tris/mesh; target `1,500 - 3,500`; multi-bike parked row `2,000 - 3,200`; compound yards `<= 7,500` tris)** with Smooth/Weighted Normals and **`meshes/generate_lods=true`**.
   - **FORBID** vehicles/machinery/vessels from reusing building/concrete/industrial wall atlases (`mat_km02_industrial`, `mat_km03_port_logistics`, `mat_facades_*`, etc.) or architectural wall normal maps (`normal_scale <= 0.15` or `0.0` on painted bodies). Mandate dedicated glossy paint (**`roughness 0.20 - 0.38`**, `COLOR_0` white for MultiMesh `tint_rgb`), dark sky-reflective glass (**`roughness <= 0.12`**), matte rubber tires (**`roughness >= 0.80`**), chrome trim, emissive headlights/taillights, and brand-free VN white/yellow plates.
   - **Shared `v0.3.0`-Ready Base Traffic Fleet (`assets/models/traffic/`):** Maintain the `7` core road vehicles (`traffic_vn_{motorbike,sedan,suv_pickup,box_truck,flatbed_truck,container_tractor,coach_45}.glb`) in Base (`< 100 MB GREEN`), rigged with `Body` + `Wheel_*` axle pivots and `-Z` forward for direct `v0.3.0` Traffic AI reuse across `rt00` and `rt01..rt04`.

## Step 5: PBR Calibration, Texture Encoding & Godot 4.7.2 Import
1. Calibrate PBR per `docs/studio/ART_BIBLE.md` (`Metallic = 0.0` on stucco/concrete/masonry/glass, matte roughness `0.82-0.93`, glossy automotive clearcoat `0.18-0.28`, traffic vehicle paint `0.20-0.38`).
2. Encoding: **Lossless PNG** for alpha textures, livery UV templates, and linear maps (`normal`, `orm`, `emissive`); **ICC-free baseline JPEG** (`quality=88, subsampling=0`) for opaque sRGB albedos. Keep `compress/mode=2, high_quality=false` (ETC2 `4.82 bpp`, `0 ms` mobile CPU transcode) on sRGB albedos/ORMs, **AND MANDATE `compress/high_quality=true` on ALL normal map `.import` files (`assets/world_vn/textures/*_normal.png.import` and `assets/models/traffic/*_normal.png.import`)** per `ADR-0008 Rev 6.4` to prevent 4x4 ETC2 blockiness under oblique sunlight.
3. Blender 5.3 bundled Python has NO Pillow (`PIL`) — use `bpy.data.images` + NumPy inside Blender, system `python` for Pillow.
4. Render Cycles QA sheets strictly into `_staging/world_vn_qa/` (never `assets/`) and inspect via `read_file`.
5. Run Godot import via `tools/ci/run_godot_guarded.ps1` (`--editor --quit --audio-driver Dummy --rendering-driver vulkan --rendering-method mobile`), **immediately run `git checkout -- project.godot`**, verify `compress/mode=2` on textures, `compress/high_quality=true` on ALL normal `.import` files, `meshes/generate_lods=false` on foliage, and `meshes/generate_lods=true` on vehicles/machinery/barges, then run `verify_world_vn_assets.py` (`100% PASS`).
