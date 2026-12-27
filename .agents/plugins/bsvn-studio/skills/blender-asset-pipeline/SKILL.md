---
name: blender-asset-pipeline
description: >-
  Standard operating procedure for creating, importing, PBR-tuning, rigging,
  UV-templating custom bus liveries, TOE3 modular/trim-sheet/spherical-normal
  foliage production, optimizing, and verifying 3D GLB assets in Blender 5.3 MCP
  for Godot 4.7.2 (iOS Metal & Android Vulkan/GLES3). Use whenever art-blender-lead
  builds sleeper buses, interiors, traffic vehicles, or Vietnam props.
---

# Blender 5.3 MCP -> Godot 4.7.2 Vehicle & TOE3 World Asset Pipeline SOP (`ADR-0008 Rev 6.0`)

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

## Step 3: TOE3 Regional Trim-Sheet, Modular Kit & Spherical-Normal Foliage (`ADR-0008 Rev 6.0`)
1. **70–80% Kit Reuse & Regional Trim-Sheets (`seg_02+`):**
   - Reuse existing `assets/world_vn/` PBR atlases & `152`-GLB library. Never create per-building unique textures!
   - Build variety via **Modular Kit pieces** (`assets/world_vn/modular/kit_toe3_*`: walls, gable roofs, awnings, balconies) + neutral white `COLOR_0=(1,1,1,1)` vertex colors (`toe3_kit_utils.set_vertex_color`) so `SectorAssetBatcher.gd` applies `0 byte` MultiMesh `tint_rgb` per instance.
   - Only author new bespoke GLBs for iconic **Hero Landmarks** and regional modular kits, with at most **1–2 Regional Trim-Sheets per biome** plus the shared `256x256` `assets/world_vn/textures/vn_detail_micro_normal.png` (`~0.08 MB` VRAM).
   - Export all world GLBs via `toe3_kit_utils.export_toe3_glb()` enforcing strictly external relative `../textures/*` URIs (never embedded image binaries!), `doubleSided=false` on opaque meshes, `Y = 0.0` ground-seating, and `COLOR_0` preservation.
2. **TOE3 Foliage Standard (`tools/blender/world_vn/toe3_kit_utils.py`):**
   - Share at most **1–2 Foliage Atlases** (`vn_foliage_atlas_rgba.png`).
   - **Mandatory Spherical / Radial Normals:** Run `apply_spherical_normals(obj, blend=0.88, upward_bias=0.22)` (`mesh.normals_split_custom_set(...)` — Blender 5.3 native) on every tree/shrub crown so sunlight creates smooth rounded 3D shading instead of flat card planes. `verify_world_vn_assets.py` enforces `>= 85%` radial outward alignment (`dot >= 0.65`) in the binary glTF `NORMAL` accessor.
   - **Tight Alpha-Cutout Leaf Cards:** Use `build_tight_leaf_card_verts()` (8-vert/6-tri cropped octagons trimming `~22%` empty alpha corners) to minimize mobile GPU overdraw.
   - **Foliage Material & Mipmap Safety:** Patch glTF JSON to `alphaMode = "MASK"`, `alphaCutoff = 0.45`, `doubleSided = true` (never `BLEND`); pre-fill `alpha == 0` pixels with forest green `(44, 82, 34)` before 18-pass edge dilation; bake neutral white `COLOR_0=(1,1,1,1)` for `0 byte` MultiMesh foliage `tint_rgb` variation (`[0.72..1.18]`).

## Step 4: PBR Calibration, Texture Encoding & Godot 4.7.2 Import
1. Calibrate PBR per `docs/studio/ART_BIBLE.md` (`Metallic = 0.0` on stucco/concrete/masonry/glass, matte roughness `0.82-0.93`, glossy automotive clearcoat `0.18-0.28`).
2. Encoding: **Lossless PNG** for alpha textures, livery UV templates, and linear maps (`normal`, `orm`, `emissive`); **ICC-free baseline JPEG** (`quality=88, subsampling=0`) for opaque sRGB albedos. Keep `compress/mode=2, high_quality=false` (ETC2 `4.82 bpp`, `0 ms` mobile CPU transcode — empirically verified optimal vs ASTC 4x4 `+64.8%` size/VRAM in `ADR-0008 Rev 6.0`).
3. Blender 5.3 bundled Python has NO Pillow (`PIL`) — use `bpy.data.images` + NumPy inside Blender, system `python` for Pillow.
4. Render Cycles QA sheets strictly into `_staging/world_vn_qa/` (never `assets/`) and inspect via `read_file`.
5. Run Godot import via `tools/ci/run_godot_guarded.ps1` (`--editor --quit --audio-driver Dummy --rendering-driver vulkan --rendering-method mobile`), **immediately run `git checkout -- project.godot`**, verify `compress/mode=2` on textures and `meshes/generate_lods=false` on every foliage `.glb.import`, and run `verify_world_vn_assets.py` (`100% PASS`).
