---
name: blender-asset-pipeline
description: >-
  Standard operating procedure for creating, importing, PBR-tuning, rigging,
  UV-templating custom bus liveries, optimizing, and verifying 3D GLB assets in
  Blender 5.3 MCP for Godot 4.7.2 (iOS Metal & Android Vulkan/GLES3). Use whenever
  art-blender-lead builds sleeper buses, interiors, traffic vehicles, or Vietnam props.
---

# Blender 5.3 MCP -> Godot 4.7.2 Vehicle & World Asset Pipeline SOP

Only **`art-blender-lead`** may operate Blender MCP (single-lock resource — never run two Blender MCP sessions concurrently).

## Step 1: Preflight & Clean Scene
1. Call `blender:get_addon_status` first if sourcing external references (`polyhaven`, `sketchfab`).
2. **NEVER** call `bpy.ops.wm.read_factory_settings()` (drops MCP addon connection; blocked mechanically by `pre_tool_guard.py`).
3. Clear the scene by deleting `bpy.data.objects` (`MESH`, `EMPTY`, `ARMATURE`, etc.) and purging unused data-blocks individually.

## Step 2: Sleeper Bus & Custom Livery UV Standards
1. **Real-World Metric Scale & Axes:** Standard Vietnamese sleeper bus `12.18m L x 2.50m W x 3.58m H`; forward axis normalized to Godot `-Z`, wheels resting flush at `Y = 0.0`.
2. **BUSSID-Style Custom Livery UV Layout:** Keep outer painted body panels on a dedicated material slot (`livery_body`) with clean non-overlapping orthographic side/front/rear/roof UV islands on a `2048x2048` template PNG (`assets/textures/liveries/<bus_id>_template.png`), so players can paint and import custom Vietnamese bus-company skins cleanly without UV stretching.
3. **Interactive Node Hierarchy:** Name animated vehicle/cockpit sub-meshes cleanly (`Wheel_FL`, `Wheel_FR`, `Wheel_RL`, `Wheel_RR`, `SteeringWheel`, `Wiper_L`, `Wiper_R`, `Door_Front`, `Door_Mid`, `Mirror_L`, `Mirror_R`, `Needle_Speed`, `Needle_RPM`, `GearLever`).
4. **Commercial IP Safety (`ADR-0006`):** Model authentic Vietnamese coach aesthetics with **original branding** (zero unlicensed real manufacturer or bus operator logos in base repo assets).

## Step 3: PBR Calibration, Foliage Alpha & Texture Encoding
1. Calibrate PBR per `docs/studio/ART_BIBLE.md`: glossy automotive clearcoat paint (`roughness 0.18-0.28`, `metallic 0.15-0.35`), dark rubber tires (`roughness 0.82-0.90`), matte road asphalt (`roughness 0.78-0.92`), interior leather/fabric sleeper berths (`roughness 0.65-0.85`), transparent tinted glass with readable night cockpit visibility.
2. Foliage alpha: Blender 4.2+ removed `mat.blend_method = "CLIP"` — patch exported glTF JSON so leaf/palm/branch materials enforce `alphaMode = "MASK"` and `doubleSided = true` (never `BLEND`), with NumPy alpha-edge dilation to eliminate dark halos.
3. Encoding: **Lossless PNG** for all alpha textures, livery UV templates, and linear non-color maps (`normal`, `roughness`, `metallic`, `orm`, `ao`, `bump`); **ICC-free baseline JPEG** (`quality=88, subsampling=0`) for opaque sRGB world/prop albedos.
4. Blender 5.3 bundled Python has NO Pillow (`PIL`) — use `bpy.data.images` + NumPy inside Blender, system `python` for Pillow.

## Step 4: Inspect & Re-Import
1. Verify silhouettes, wheel clearance, cockpit sightlines, and PBR renders via Blender `look(mode="camera", shading="rendered")`.
2. Delete unused extracted sidecar textures before re-importing.
3. Run Godot `--headless --import --quit` via `tools/ci/run_godot_guarded.ps1` (`0` errors, `0` invalid UID warnings).
4. Inspect Live Forward Mobile Vulkan screenshots via `read_file` (`ADR-0004`) and confirm Base `.ipa` / `.apk` stays `< 150 MB` and Draw Calls `< 350`.
