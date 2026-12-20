# Art Bible — Bus Simulator Viet Nam

## 1. Visual Direction
Authentic, sun-warmed, lived-in **modern Vietnam road atmosphere** — clear, crisp, mobile-OLED readable across sunny daylight, highland mist (Da Lat / Hai Van), tropical monsoon rain, and dramatic night highway driving with realistic warm/xenon bus headlights and glowing cabin LEDs.

## 2. Mobile PBR & Geometry Budgets
- **Live Forward Mobile Draw Calls:** Strictly `< 350` (target `160-280`).
- **Hero Sleeper Bus (`12.18m x 2.50m x 3.58m`):**
  - Exterior + interactive 1P cockpit + visible sleeper cabin combined target: `28,000 - 45,000` triangles (`<= 12` material slots, merged static trims, dedicated `livery_body` UV slot).
  - Real-world metric scale, Godot forward `-Z`, tires flush at `Y = 0.0`.
- **Custom Livery UV Contract (`skin nha xe`):**
  - `2048x2048` non-overlapping orthographic UV islands (Left Side, Right Side, Front Fascia, Rear Panel, Roof) with clear margin bleed so community painters can edit templates cleanly in any phone/PC image editor.
- **PBR Calibration Ranges:**
  - Automotive clearcoat bus paint: `metallic 0.15-0.35`, `roughness 0.18-0.28`
  - Asphalt highway surface: `metallic 0.0`, `roughness 0.78-0.92` (drops to `0.25-0.40` dynamically in rain)
  - Rubber tires: `metallic 0.0`, `roughness 0.82-0.90`
  - Interior dashboard matte plastic & sleeper fabric: `metallic 0.0`, `roughness 0.65-0.85`
  - Foliage (`cay dua`, `cay phuong`, `thong Da Lat`, roadside shrubs): **strictly `alphaMode = "MASK"`, `doubleSided = true`** (never `BLEND`), with alpha-edge dilation.

## 3. Texture Encoding & Lighting Readability (`ADR-0004`)
- **Lossless PNG:** All alpha textures, custom livery UV templates, UI icons, and linear non-color maps (`normal`, `roughness`, `metallic`, `orm`, `ao`).
- **ICC-free Baseline JPEG (`quality=88, subsampling=0`):** Opaque sRGB world/building/prop albedos.
- **Luminance Readability Targets (Live Forward Mobile Vulkan `1280x720`):**
  - Daylight / Overcast / Fog / Garage: `clipped > 0.98` strictly `< 1.5%`, `crushed < 0.06` `< 5.0%`, `mean_luma ~ 0.42-0.56`.
  - Night Driving: crisp road lane markings, reflective QCVN road signs, warm headlight throw (`>= 65m` forward readability), glowing dashboard gauges, zero pitch-black unreadable voids.
- **Commercial IP Rule (`ADR-0006`):** Zero copyrighted real-world bus company logos or vehicle brand emblems inside repository assets.

## 4. `vn_sleeper_40` Custom Livery UV Atlas Standard (`2048x2048`, `140 px/m`)
Material slot `livery_body` uses a 1:1 orthographic non-overlapping layout (top-down image pixel coordinates, 10px safety bleed, zero mirrored text):
- **LEFT SIDE (Driver Side, Front `-Z` at left):** `x=[172..1877], y=[24..525]` (`1705 x 501 px`)
- **RIGHT SIDE (Door Side, Rear `+Z` at left, Front `-Z` at right):** `x=[172..1877], y=[557..1058]` (`1705 x 501 px`)
- **ROOF PANEL (Front `-Z` at left):** `x=[172..1877], y=[1090..1440]` (`1705 x 350 px`)
- **FRONT FASCIA:** `x=[220..570], y=[1476..1977]` (`350 x 501 px`)
- **REAR PANEL:** `x=[680..1030], y=[1476..1977]` (`350 x 501 px`)
- **ROOF AC POD:** `x=[1140..1520], y=[1476..1780]` (`380 x 304 px`)

Reproducible Blender 5.3 builders live in `tools/blender/` (`generate_textures.py`, `build_vn_sleeper_40.py`, `build_vn_props.py`, `verify_assets.py`).

