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

## 5. High-Craft Unibody & BUSSID (Maleo) Quality Standard (`v0.1.5+`, Mandatory)
- **Zero Box-Stacking Rule (Founder Mandate):** Playable vehicles MUST NOT look like disconnected boxes/prisms stacked together. Exterior shells MUST be built as a continuous sculpted automotive unibody with smooth compound curves (aerodynamic nose rake, rounded A-pillars, crowned roof transition, sculpted rear spoiler), true circular cut wheel arches with deep wheel wells & rubber mudflaps, recessed panel seams, integrated Bi-LED headlight housings with DRL strips, flush curved automotive glazing, and smooth contoured aerodynamic swan-neck mirror arms.
- **Weighted Normals & Automotive Surface Flow:** Smooth shading with controlled bevels, weighted face normals, and clean PBR roughness/normal maps so sunlight and sunset reflections flow smoothly across every curve without faceting or pinching.
- **High-Craft 1P Cockpit Standard:** Continuous wrap-around molded dashboard (textured matte automotive grain + swappable glossy walnut wood / woven carbon trim inlay `mat_dash_trim`), sculpted 4-spoke leather steering wheel with wide upper window guaranteeing **0% occlusion of `Dash_LCD_Surface` and analog Speed/RPM dials at 0 deg neutral**, dual animated steering-column stalks (`Stalk_Left`, `Stalk_Right`), floor pedals (`Pedal_Gas`, `Pedal_Brake`), 8 backlit symbol-labeled automotive rocker switches (`Btn_*`), louvered AC vents, curved chrome entry grab rail, bolstered air-ride driver seat, and a cleanly integrated frosted sliding glass rear partition.
- **Modular Attachment Sockets (`Socket_*`):** Base coach stays `~32,000 - 38,000` tris (`<= 44,000` tris combined with all active modular attachments, `<= 12` material slots on base chassis, `< 8 MB` total GLB + module payload) so multiple coach generations and variants scale cleanly on mobile.

## 6. Hero Mobihome 20-VIP Sleeper Platform Standard (`v0.1.6+`)
Promoted in `v0.1.6` (`BSVN-016`) as the studio's official production flagship (`assets/models/buses/vn_sleeper_40.glb` + `assets/models/buses/modules/mod_cabin_20vip.glb`), replacing the legacy v0.1.5 procedural shell while preserving `assets/models/buses/staging/` as a non-exported Founder reference archive (`export_presets.cfg` `exclude_filter`).

### 6.1 Hero Coach Geometry, Material & Draw-Call Budgets
- **Base Coach (`vn_sleeper_40.glb`):**
  - Dimensions: `2.51m W x 3.60m H x 12.22m L` (`Z: -6.04m..+6.18m`), tires flush on `Y = 0.0`, forward `-Z`.
  - Triangle Budget: `41,000 - 52,000` tris (production build `~47,200` tris, `< 4.5 MB` GLB, `<= 15` materials).
  - Direct-Sightline Hero Steering Wheel (`SteeringWheel`): `3,500 - 5,600` tris (`~4,700` tris), factory straight-ahead 4-spoke dish with illuminated multifunction thumb pods, chrome U-bezel, neutral VietBus diamond crest (zero real trademarks), and `512x512` lossless PNG stitched-leather normal map (`mat_swheel_leather`).
  - Seamless OEM Cockpit (`Cockpit_Interior` + `Dash_Trim_Inlay`): continuous sculpted curved dashboard with weighted normals, `512x512` lossless PNG soft-touch vinyl normal map (`mat_interior_dash`), baked-AO swappable Wood (`mobihome_dash_trim_wood.jpg`) / 2x2 twill Carbon (`mobihome_dash_trim_carbon.jpg`, calibrated `mean_srgb` in `[0.32..0.44]`) trim, flush 8-switch walnut surround bezel, OEM `22.0 C AUTO A/C` climate panel, ribbed anti-slip rubber cab floor (`mat_cab_floor`), and contoured overhead header + passenger-cabin rearview mirror.
  - Commanding 1P Perspective (`Anchor_CockpitEye` at `(-0.68, 2.28, -4.24)`, `Pitch = -8.0 deg`, `FOV = 62.0 deg`): strictly `> 0 px` LCD/gauge clearance above steering wheel rim, `0` eye-cone obstructions, both `MirrorSurface_L/R` (`doubleSided=false`) inside `1280x720`, and `8/8` `Btn_*` switches inside `[700..980] x [440..600]`.
  - Iconic Vietnamese Night Accent Lighting (`mat_vn_led_glow`): multi-color roof-eave, waist, lower-skirt amber markers, and underbody LED strips (`emissiveStrength >= 2.2`, zero flare locators, zero rear-spoiler poke-through, zero luggage livery text overlap).
- **Modular 20-VIP Private Sleeper Cabin (`modules/mod_cabin_20vip.glb` mounted at `Socket_CabinInterior` `(0,0,0)`):**
  - 5 instanced bay nodes (`VIP_Bay_0..4`) sharing 1 glTF prototype mesh (`Proto_VIP_Bay_4Rooms`) = 20 enclosed honey-walnut private rooms (2 sides x 2 decks x 5 bays) + continuous sealed suede ceiling (`doubleSided=true`), woven corridor carpet with champagne-gold runner LEDs, chrome upper-bunk ladders, and rear `WC / NO SMOKING` door.
  - Budget: `18,000 - 26,000` rendered tris (`~5,090` unique tris, `<= 6` materials, `< 1.5 MB` GLB).
  - Zero-Clipping Invariant: pleated velvet curtains stop `>= 4.0 cm` above quilted mattresses, chrome ladders maintain `>= 3.0 cm` horizontal clearance from lower beds, mattresses stay inset `>= 2.0 cm` inside chamfered walnut privacy walls, and entire cabin stays strictly inside exterior shell AABB.
- **Swappable Exterior Modules (`modules/mod_*.glb`):**
  - All 8 exterior modules (`mod_grille_chrome`, `mod_grille_sport`, `mod_sun_visor`, `mod_led_board`, `mod_rim_alcoa_front/rear`, `mod_rim_standard_front/rear`) strictly `< 1,800` tris each, contoured directly to the Mobihome nose, upper windshield brow (zero 1P road obstruction at `FOV = 62`), and passenger dash curvature.
  - Combined active coach + 20-VIP cabin + active exterior modules strictly `<= 80,000` rendered tris, holding Live Forward Mobile Vulkan Peak Draw Calls strictly `< 220` DC (well under studio `350` DC cap) at 60 FPS.

### 6.2 `v0.1.6` Mobihome Custom Livery BUSSID UV Contract (`2048x2048` PNG)
- Material slot `livery_body` preserves the exact orthographic Mobihome body-shell UV layout (verified non-flipped V against `vn_sleeper_40_template.png` and `vn_sleeper_40_default.png`, `2048x2048` lossless PNG):
  - **LEFT FLANK (`HONG TRAI`), RIGHT FLANK (`HONG PHAI`), FRONT FASCIA (`MAT TRUOC`), REAR PANEL (`MAT SAU`), ROOF (`NOC XE`), and FRONT PLUG DOOR (`CUA TRUOC`)** with clean panel labels and thin wireframe guides on `assets/textures/liveries/vn_sleeper_40_template.png`.
  - Default bundled livery (`assets/textures/liveries/vn_sleeper_40_default.png`) uses original royal crimson + pearl white + champagne-gold `VIETBUS VIP 20` styling with zero real-world operator or OEM trademarks (`ADR-0006`).
- Reproducible `v0.1.6` builders & verifiers in `tools/blender/`: `generate_mobihome_staging_textures.py`, `generate_mobihome_interior_trims.py`, `convert_ets2_mobihome.py`, `build_mobihome_modules.py`, `verify_assets.py`, `verify_mobihome_staging.py`.

---

## 7. `v0.1.7` Photographic Tropical World & Sky Standard (Pillars 1 & 2)
- **Balanced Vietnam Tropical Color Grading (BUSSID Atmosphere + Modern PBR):**
  - **Skyboxes (`assets/textures/sky/sky_vn_{day,sunset,night}.jpg`):** `2048x1024` seamless equirectangular panoramas with genuine sunlit tropical cumulus clouds (Day), warm golden-amber backlit clouds (Sunset), and readable cobalt-blue moonlit clouds + subtle stars (Night). Lower hemisphere smoothly fades into atmospheric horizon mist matching `Environment.fog_light_color`.
  - **Terminal Concrete (`yard`):** Bright warm-grey weathered concrete slabs (`mean_luma ~ 0.50-0.58`) with subtle expansion joints and light rubber/oil aging.
  - **Highway & Pass Asphalt (`bumps`, `mountain`, `highway`):** Mid-grey weathered Vietnamese basalt asphalt (`mean_luma ~ 0.36-0.44`) with dual-scale anti-tiling, subtle longitudinal wheel-track darkening, aggregate Normal Map, weathered lane paint (`0.86-0.90` max luma, never neon paper-white), and wet puddle roughness drop (`0.08-0.14`) during `wetness > 0`.
  - **Curbs & Sidewalks:** Authentic `13cm` beveled black-and-white painted Southeast Asian concrete curbs (`curb_concrete_albedo.jpg`) with grime/wear + Vietnamese square grooved Terrazzo sidewalk tiles (`sidewalk_terrazzo_albedo.jpg`).
  - **3-Layer Terrain & Cut-Bank Cliffs:** Desaturated natural tropical olive grass (`grass_tropical_albedo.jpg`, HSV saturation strictly `<= 0.48`, zero neon lime), compacted red-ochre laterite & gravel road shoulders (`dirt_laterite_albedo.jpg`), and fractured Central Highlands granite/laterite cut-bank rock faces (`rock_cliff_albedo.jpg` + `rock_cliff_normal.png`, zero synthetic sine-wave horizontal stripes).
- **Vehicle Grounding & Reflections:**
  - Soft baked `bus_contact_ao.png` quad beneath chassis (`Y = +0.028m`) + zone/time-synced `ReflectionProbe` (`enable_shadows = false`) reflected cleanly across automotive clearcoat paint & panoramic coach windows.
- **Reproducible `v0.1.7` Pipeline:** `tools/pipeline/build_v017_world_textures.py` + `tools/pipeline/verify_v017_textures.py` (all textures validated for seamless wrap, normal map encoding, zero ICC profiles, and `ADR-0004` luminance floors/ceilings).

---

## 8. `v0.1.8` Hero Sleeper Bus, Dual-UV 1P Cockpit & Curved 20-VIP Limousine Overhaul (Pillar 3)
- **Dual-UV 1P Cockpit (`TEXCOORD_0` High-Texel Detail + `TEXCOORD_1` Non-Overlapping `cockpit_ao_uv2.png`):**
  - `Cockpit_Interior` (`mat_interior_dash`), `Dash_Trim_Inlay` (`mat_dash_trim`), and `SteeringWheel` (`mat_swheel_leather`) export `TEXCOORD_0` (`~6.0 - 7.5 repeats/m` seamless metric projection: `2.6 mm` 2x2 twill carbon fiber tows on `mobihome_dash_trim_carbon.jpg`, fine burled walnut on `mobihome_dash_trim_wood.jpg`, cellular micro-pebble vinyl on `dash_vinyl_charcoal_tile.jpg` + `dash_vinyl_normal.png`, and stitched Nappa leather on `swheel_leather_tile.jpg` + `swheel_leather_normal.png`) paired with `TEXCOORD_1` (`cockpit_ao_uv2.png`, `1024x1024` lossless PNG with deep `[0.12..1.00]` crevice contrast via glTF `"occlusionTexture"` `texCoord: 1`).
  - Zero floating orphan cockpit media triangles; smooth weighted-normal A-pillars (`ratio >= 0.48`), front headliner (`ratio >= 0.35`), co-driver jump seat (`ratio >= 0.55`), and `GearLever` accordion boot (`ratio >= 0.65`); 3D circular bevel gauge bezels + 6-dial cluster (`mobihome_dash_gauges.png` with Speed, RPM, Fuel, Temp, Air 1, Air 2) with `>= +12.0 px` LCD-above-wheel clearance; low-profile DIN rocker switches (`Btn_*`), left-side 3D auxiliary DIN switch caps, upper Vietnamese pleated valance (`Y >= 2.86m`, strictly inside `inner_brow_z`), warm 20-VIP corridor cabin-mirror reflection (`cabin_rearview_reflection.jpg`), and animated `ParkingBrakeLever` (`+28 deg` around local `+X`).
- **Articulated Door Hardware & Curved 20-VIP Limousine Cabin (`mod_cabin_20vip.glb`):**
  - `Door_Front_Arm` mounts a twin-tube pneumatic pantograph swing-plug hinge arm at `(1.06, 0.72, -5.48)` reaching `(1.21, 0.90, -5.16)` (rotating around `+Y` synchronously with `Door_Front`).
  - `mod_cabin_20vip.glb` (`20,000 - 28,000` rendered tris, `5` instanced `VIP_Bay_0..4` sharing `1` mesh, `<= 6` materials) replaces flat 90-deg boxes with curved Warm Cream-Ivory ABS Composite pod shells accented by rounded 3D Honey-Walnut doorway arches, satin-champagne curtain rails + tied-back pleated velvet curtains, ladders, wall TVs, champagne-gold cove LEDs, and a sculpted Cockpit-to-Cabin Half-Bulkhead Partition at `Z = -3.73m` (`|X| in [0.30..1.13]`, open center aisle).
- **Exterior Craft, Twin-Tier "Rabbit-Ear" Mirrors, Vulcanized Tires & Livery-Independent Body AO/Normal:**
  - Ceramic-frit borders + 3D rubber gaskets + glossy dark `glass_tinted` (`roughness = 0.04, alpha = 0.78`), multi-chamber Bi-LED dual projector cups + boomerang DRLs + recessed lower fog lamps, dual-arm pantograph wipers, and contrast OEM Pearl-White/Satin-Silver Roof AC unit.
  - Authentic Vietnamese Twin-Tier "Rabbit-Ear" (`Guong Tai Tho`) flat-blade twin-arm mirrors (`ratio >= 0.42` contoured maroon hood, upper live `MirrorSurface_L/R` + lower wide-angle convex lens + `Mirror_R` front crossover blind-spot convex mirror).
  - Dedicated `mat_tire_rubber` (`tire_coach_albedo.jpg` `mean_srgb ~ 0.10` + `tire_coach_normal.png` 4-groove radial tread & `VIETBUS RADIAL 295/80R22.5` relief), baked `rim_alcoa_ao.png` on all 4 `mod_rim_*.glb` modules, and livery-independent `bus_body_ao.png` + `bus_body_seams_normal.png` (`scale = 0.65`) on `livery_body` + 6 bottom-sill luggage paddle latches (`Y = 0.42m`).
- **Budgets & Reproducible Builders:** Base `vn_sleeper_40.glb` `<= 62,000` tris (`<= 16` materials, `< 5.5 MB`), combined active coach + cabin + modules `<= 92,000` tris, built via `tools/blender/build_v018_hero_bus_textures.py`, `tools/blender/build_v018_hero_bus.py`, and `tools/blender/verify_assets.py`.

---

## 9. `v0.1.28` Crisp Sunlit TOE3 Lighting, Road Surface, World PBR & 1P Windshield Standard
- **Atmosphere & 3 Time-of-Day Skies (`render_v017_skyboxes.py`, `world/env/EnvSkyPresets.gd`):**
  - `sky_vn_day.jpg`: Deep cerulean zenith grading to clear pale sky-blue low horizon (`up_sat ~ 0.50`, `~33%` sculpted cumulus, zero silvery-grey horizon fog wall), paired with high key-to-fill sunlight (`sun_energy 2.15`, `ambient 0.28`, `fog_aerial_perspective 0.42`, `fog_density 0.00026`, `PSSM 2-splits 106 m`).
  - `sky_vn_sunset.jpg`: Golden-hour sunset (`up_sat ~ 0.54`, `sun_energy 1.95`, `ambient 0.50`, `shadow_opacity 0.80`) maintaining `< 5%` shadow crush.
  - `sky_vn_night.jpg`: Deep urban midnight-navy (`luma ~ 0.09`, 1px pinpoint stars ONLY, `sun_energy 0.28`, `ambient 0.30`) so Bi-LED headlights, illuminated QCVN signs, and city windows pop cleanly while dark asphalt edges stay readable.
- **Road Surface, Weathered Markings & Matte Urban PBR (`build_v017_world_textures.py`, `shaders/vn_road_{asphalt,markings}.gdshader`):**
  - Highway asphalt uses dark compacted basalt bitumen (`asphalt_albedo.jpg` `luma ~ 0.234`, `asphalt_normal.png` `strength 4.2`) with procedural lane wheel-track rutting/sheen, `< 28 m` micro-aggregate normal, and high-contrast mirror wet puddles (`wetness > 0`).
  - Road markings render via tangent-free world-space `vn_road_markings.gdshader` (asphalt grit wear, wet darkening, night retro-reflectivity, `+0` extra VRAM). Curbs, sidewalks, terracotta pavers, gravel, gutters, and medians stay matte (`roughness 0.87..0.92`, `metallic_specular 0.21..0.23`); guardrails use brushed galvanized steel (`metallic 0.68`, `roughness 0.42`).
- **World VN ORM Calibration & Reflective Water (`tools/pipeline/calibrate_v0128_world_vn_pbr.py`, `shaders/vn_river_water.gdshader`):**
  - All `10` architectural `assets/world_vn/textures/*_orm.png` sheets strictly enforce `Metallic(B) = 0.00` on plaster, stucco, masonry, concrete, brick, clay tile, wood, and dielectric glass (`Roughness(G) 0.82..0.93` matte walls vs `0.09..0.14` curtain/window glass, multi-scale crevice `AO(R)` mean `0.80..0.84`).
  - River water renders with glossy Fresnel sky reflection (`roughness 0.04..0.14`, dual scrolling ripple normals).
- **1P Cockpit Fill, 1P Curved Windshield FX & Studio Garage IBL (`shaders/vn_windshield_fx.gdshader`, `ui/menu/Garage3DTurntable.gd`):**
  - `mat_cpv2_*` stays 100% untouched; shadowless `CockpitDayFillLight` (`VISUAL_LAYER_COCKPIT`) prevents 1P dashboard shadow crush; `WindshieldFxOverlay` (`60` inner front glass tris, `VISUAL_LAYER_COCKPIT`, `0` DC in 3P/Mirrors) adds subtle dry Fresnel and procedural rain droplets/streaks cleared inside the Crossed-X wiper arc; `Garage3DTurntable` mounts a procedural Studio Hangar `Sky` (`BG_CLEAR_COLOR` transparent backdrop intact, `< 80 DC`, `< 1.5%` clip).

---

## 10. `v0.2.10` Physical Albedo, Natural Softness & Belt 2-3 Depth Standard (`ADR-0008 Rev 6.2`, Permanent Mandatory Gate)
Applies permanently to **ALL** future 3D assets built by the studio — sleeper coaches, interiors, modular/hero buildings, street props, Belt 2-3 foliage/fences, and **`v0.3.0+` Vietnamese AI traffic vehicles** (motorbikes, sedans, trucks, buses):

- **No Pure White (`sRGB <= 0.85` Hard Cap):** Strictly forbid harsh pure white (`sRGB > 0.85`, untextured linear `baseColorFactor > 0.70`) on exterior paint, plaster/concrete walls, road markings, QCVN sign backgrounds, curbs, utility poles, and vehicle body shells. Lock realistic Vietnamese daylight white strictly to **`sRGB 0.72 - 0.84`** with subtle warm, dusty, or sun-weathered tint so `AgX` daylight highlights never clip or look like synthetic CG plastic.
- **No Neon Foliage or Grass:** Strictly forbid hyper-saturated neon/lime greens on roadside grass, verge tufts, bamboo groves, shrubs, and tree canopies (`effective mean HSV saturation <= 0.62`, no harsh green-dominant `baseColorFactor`). Use natural weathered Vietnamese tropical olive-green, sun-warmed bamboo ochre-green, and dusty deep understory greens, leaving upper canopy vertices softly neutral so `0 byte` MultiMesh `tint_rgb` (`[0.72..1.18]`) provides organic regional variety.
- **Mandatory Surface Softness, Wear & Grounded Contact AO:** Every new asset MUST combine:
  1. **Roughness Variation & Micro-Dust/Wear:** Avoid flat uniform roughness or glossy plastic sheen on dielectric surfaces (non-glass matte world materials strictly `roughnessFactor >= 0.45`; plaster/concrete `0.82 - 0.93`; weathered corrugated zinc/painted metal `0.48 - 0.68`; dedicated sky-reflective glazing strictly separated at `roughness <= 0.12`).
  2. **Baked Vertex AO Contact Grime (`COLOR_0`):** Bake `0.0 - 0.8 m` ground splash/foot dirt (`0.62 -> 1.00`, warm earthy tint) and crevice occlusion (`span >= 0.08`, `min_luma <= 0.82`) directly into `COLOR_0` (+0 B texture VRAM) so walls, fences, poles, foliage bases, and vehicle wheel arches/underbodies ground firmly into terrain and asphalt.
  3. **Beveled Silhouettes & Spherical Canopy Normals:** Apply `apply_bevel_weighted_normals()` on architectural/structural edges and `apply_spherical_normals()` (`>= 85%` `dot >= 0.65`) + tight octagonal leaf cards (`build_tight_leaf_card_verts`) on foliage clusters.
- **CI-Enforced Rev 6.2 Gate & Ultra-Light Belt 2-3 Depth Kit:**
  - `tools/blender/world_vn/verify_world_vn_assets.py` enforces `verify_physical_albedo_and_softness()` on all `stage >= 10` GLBs (`baseColorFactor` max linear `<= 0.86` textured / `<= 0.70` untextured, effective `p95 sRGB <= 0.85`, non-neon foliage saturation, matte roughness floor `>= 0.45`).
  - Belt 2-3 depth assets (`forest_vn_bamboo_grove.glb` `<= 240` tris, `kit_vn_corrugated_lot_fence.glb` `<= 220` tris, `0` physics colliders, built via `tools/blender/world_vn/build_v0210_rev62_belt23_kit.py`) reuse existing `assets/world_vn/textures/` via external `../textures/` URIs (`+0 B` texture VRAM).

---

## 11. `v0.2.15` Anti-Crumpled-Paper PBR Normals & Hybrid 3D Vehicles, Heavy Machinery & Vessels Standard (`ADR-0008 Rev 6.4`, Permanent Mandatory Gate)
Applies permanently to **ALL** architectural PBR sheets, world GLBs, static parked vehicles, `v0.3.0+` AI traffic vehicles, construction machinery, port cranes, and river vessels across Base (`assets/models/traffic/`) and Route DLC packs (`assets/world_vn/`):

### 11.1 Anti-Crumpled-Paper Architectural PBR Normals (`[REV64_PBR_NORMAL]`, CI-Enforced)
- **Ban Raw Albedo Luminance Derivative Normals (`strength > 1.0`):** Never run naive high-strength Sobel/Scharr conversion on painted plaster, stucco, or photo-sourced wall atlases (paint stains, rain streaks, and JPEG grain turn into lumpy "crumpled paper" shading under oblique sunlight). Compile ALL architectural `*_normal.png` maps with **bilateral / edge-aware noise suppression (`strength 0.6 - 0.9`, `mean_slope <= 0.08`)** that flattens surface blotches while preserving sharp architectural grooves, window reveals, panel seams, and metal ribs.
- **Material `normalTexture.scale` Ceilings:**
  - Architectural plaster / painted / stucco walls: **`0.25 - 0.40`** (hard CI cap **`<= 0.45`**).
  - Corrugated zinc roofs / brick masonry: **`0.45 - 0.55`**.
  - Natural fractured stone / rip-rap / tree bark: up to **`0.65`**.
  - Painted vehicle / machinery / barge hulls: **`<= 0.15`** (or `0.0`, clean panel bevels & smooth normals).
- **Subtle `UV2`-Gated Micro-Detail Normal:** Keep `vn_detail_micro_normal.png` subtle (**`mean_slope <= 0.05`**) and **FORBID** binding `detail_normal` onto any atlas-mapped (`albedo_texture != null`) material that lacks a dedicated `UV2` (`TEXCOORD_1`) channel, preventing `256x256` micro-noise from stretching 1:1 over entire building facades.
- **High-Quality Normal Map `.import` Lock:** Set **`compress/high_quality=true`** on EVERY normal map `.import` file (`assets/world_vn/textures/*_normal.png.import` and `assets/models/traffic/*_normal.png.import`) to eliminate 4x4 ETC2 oblique-sunlight blockiness while keeping opaque sRGB albedos/ORMs at `compress/mode=2, high_quality=false` (ETC2 `4.82 bpp`).
- **Large-Wall Anti-Stretch UV Audit:** Audit all architectural walls **`>= 7 m`** wide against stretched `< 256 px` atlas crops; use true metric Trim-Sheet UVs or clean subdivided architectural panels so close-up oblique walls read crisp at `1280x720`.

### 11.2 Hybrid 3D Vehicles, Heavy Machinery & Vessels (`[REV64_VEHICLE_QUALITY]`, CI-Enforced)
- **Ban `200 - 500` Tri BMesh Box Vehicles/Machinery/Barges Forever:** Every car, motorbike, truck, coach, excavator, crane, and river barge MUST be built as **Hybrid 3D** with Smooth/Weighted Normals, sculpted contours, wheel arches/undercarriages, and **`meshes/generate_lods=true`**:
  - Individual road vehicle, crane, excavator, or river barge GLB: **`1,200 - 3,800` tris** (target **`1,500 - 3,500` tris**).
  - Multi-bike parked row (`prop_vn_motorbike_row.glb`, 3 bikes): **`2,000 - 3,200` tris** (target `2,600 - 3,000`).
  - Compound showroom / excavator / port machinery yards: **`<= 7,500` tris** combined.
- **Strict PBR Material Separation (ZERO Wall Atlases on Vehicles/Machinery/Vessels):**
  - **FORBID** vehicles, heavy machinery, cranes, and barges from reusing building/concrete/industrial wall atlases (`mat_km02_industrial`, `mat_km03_port_logistics`, `mat_facades_*`, etc.) or architectural wall normal maps.
  - Mandate dedicated automotive/industrial/marine PBR materials:
    - Glossy body / hull paint: **`roughness 0.20 - 0.38`**, `normal_scale <= 0.15` (or `0.0`), neutral `COLOR_0 = white` so MultiMesh `tint_rgb` yields `0 byte` fleet color diversity (Physical Albedo `sRGB <= 0.85`).
    - Dark sky-reflective cabin/windshield glass: **`roughness <= 0.12`** (skipped by MultiMesh `tint_rgb`).
    - Matte vulcanized rubber tires / treads: **`roughness >= 0.80`**.
    - Satin chrome / hydraulic steel trim, emissive headlights/taillights/beacons, and 100% original brand-free Vietnamese white/yellow license plates (`ADR-0006`).
- **Shared `v0.3.0`-Ready Base Traffic Fleet (`assets/models/traffic/`):**
  - The `7` core road vehicles (`traffic_vn_motorbike.glb`, `traffic_vn_sedan.glb`, `traffic_vn_suv_pickup.glb`, `traffic_vn_box_truck.glb`, `traffic_vn_flatbed_truck.glb`, `traffic_vn_container_tractor.glb`, `traffic_vn_coach_45.glb`) live in Base (`< 100 MB GREEN`), rigged with separate `Body` + `Wheel_*` axle-pivot child nodes and Godot `-Z` forward orientation for direct reuse in `v0.3.0` Traffic AI across `rt00` and `rt01..rt04`.
  - Parked world placements use tiered `vis_range` (`120 m` small vehicles/bikes, `200 m` trucks & coaches, `380 m` cranes & barges), holding Live Forward Mobile Vulkan `medium` at **`<= 335k` 1P Prims** (`<= 360k` hard ceiling).




