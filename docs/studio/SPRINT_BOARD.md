# Sprint Board — Bus Simulator Viet Nam Studio

> **Current Version:** `v0.1.7` (Graphics Overhaul Pillars 1 & 2 — **SIGNED OFF / UNANIMOUS 3-PILLAR QA PASS**)
> **Active Focus:** **Stage A — Core Sleeper Bus Driving & Market Test Foundation (`v0.1.0` -> `v0.4.0`, SideStore `.ipa` + Android `.apk`)** per `ADR-0001` & `ADR-0006`.

---

## Backlog — Stage A: Core Foundation & Market Test (ACTIVE PRIORITY)
| ID | Milestone | Summary | Lead Dept | Supporting Depts |
| :--- | :---: | :--- | :--- | :--- |
| `BSVN-020` | `v0.2.0` | Vietnamese Mixed Traffic AI (motorbikes/cars/trucks), Traffic Lights, BOT Toll Gate, Terminal Boarding/Alighting & VND Economy | `eng-world-traffic` | `ld-route-designer`, `art-blender-lead`, `eng-ux-av` |
| `BSVN-030` | `v0.3.0` | 3D Garage, Full 40-Berth Double-Deck Interior + LED/Curtains, BUSSID-Style Custom PNG Livery Importer UI (`user://liveries/`), Multi-Tone VN Air Horns (`coi hoi ngan`) & Rain/Fog Weather | `eng-ux-av` | `art-blender-lead`, `eng-platform-devops` |
| `BSVN-040` | `v0.4.0` | Signature Route `rt01_saigon_dalat` (QL20 Deo Bao Loc - Da Lat) + Full Market Test Release on iOS SideStore `.ipa` & Android `.apk` | `ld-route-designer` | All + 3-Pillar Read-Only QA |

---

## Backlog — Stage B: Commercial Scale & App Store / Google Play (DEFERRED until Stage A Core Sign-Off)
| ID | Milestone | Summary | Lead Dept | Supporting Depts |
| :--- | :---: | :--- | :--- | :--- |
| `BSVN-100` | `v1.0.0` | Commercial `StoreService` (StoreKit 2 iOS + Google Play Billing Android + Optional Rewarded Ads), Privacy/ATT/Data-Safety Compliance, Signed App Store `.ipa` & Google Play `.aab` | `eng-platform-devops` | `eng-ux-av`, All 3 QA Pillars |
| `BSVN-110` | `v1.0.0+` | Modular Asset-Only `.pck` Vietnam Expansion Routes (Mien Tay `rt02`, Deo Hai Van `rt03`, Bac-Nam `rt04`) + VIP Limousine Fleet | `ld-route-designer` | `art-blender-lead`, `eng-world-traffic` |

---

## Ready
- **`BSVN-020` (`v0.2.0`):** Ready for execution (Vietnamese Mixed Traffic AI, Traffic Lights, BOT Toll Gate, Terminal Boarding/Alighting & VND Economy) or optional Graphics Pillars 3-5 per Founder priority.

---

## In Progress
*(Empty — `BSVN-017` signed off and moved to Done.)*

---

## In QA
*(Empty — `BSVN-017` received unanimous 3-Pillar Read-Only QA sign-off.)*

---

## Done
- **`BSVN-017` (`v0.1.7` — 2026-12-21) — Graphics Overhaul Pillars 1 & 2 (Unanimous 3-Pillar Independent QA Sign-Off):**
  - **Pillar 1 — Volumetric Sky, Tropical Atmosphere, Reflections & Contact AO:** Added 3 seamless `2048x1024` equirectangular volumetric cloud skyboxes (`assets/textures/sky/sky_vn_{day,sunset,night}.jpg`) driven by `shaders/vn_tropical_sky.gdshader` (slow cloud drift, sun/moon disc, horizon haze blend, wet overcast response), balanced Vietnamese tropical ACES grading in `world/EnvironmentLighting.gd` (with 1-frame `Sky` radiance refresh pulse eliminating Sunset-to-Night aerial pink bleed), corridor-wide static `UPDATE_ONCE` `BusEnvReflectionProbe` (`3200x220x3200`, `enable_shadows = false`), ground-hugging `ContactShadowAO` quad + clearcoat/glass reflection tuning preserved across `apply_custom_livery()` in `gameplay/BusController.gd`, and zero-scroll 3-tab `SettingsModal.gd` (`TAB_GRAPHICS = 2`, `"DO HOA & MOI TRUONG"` controlling Quality `low/medium/high`, Weather `dry/wet_after_rain`, and Time `day/sunset/night`).
  - **Pillar 2 — Anti-Tile Wet Road Shader, 4-Zone Mountable Curbs & 3-Layer Splat Terrain:** Authored 14 seamless photographic-grade PBR world textures (`5.57 MB` total across `18/18` verified assets; all `14/14` `.import` files configured with `compress/mode=2`, `mipmaps/generate=true`, and `compress/normal_map=1` on normal maps), dual-scale anti-tile + wet puddle Fresnel reflection shader (`shaders/vn_road_asphalt.gdshader`), GPU 3-layer vertex-splatted terrain shader (`shaders/vn_terrain_splat.gdshader`: laterite soil / desaturated olive grass `sat=0.367` / fractured highland rock cliff), and authentic 4-zone edge geometry in `world/RoadBuilder.gd` (`49` World DC): weathered concrete yard slabs + `13cm` 45-degree beveled mountable black-white curbs + `2.4m` Vietnamese Terrazzo sidewalk (`yard`), weathered Jersey concrete median + `13cm` beveled curb (`highway`), red-laterite verges (`bumps`), and uphill concrete drainage gutter + granite/laterite cliffs (`mountain`), all safely on `LAYER_ROAD_TERRAIN`.
  - **Round 1 Defect Resolution & Asset Hardening:** Closed `BUG-V017-001` (`P0`: eliminated runtime `ReflectionProbe` `UPDATE_ALWAYS` toggling causing Forward Mobile Vulkan `MSAA_2X` TDR/pink scanlines), `BUG-V017-002` (`P1`: upgraded `prop_palm_tree.glb` frond leaflet alpha to `53.8%`, `alphaCutoff=0.22`, `meshes/generate_lods=false`, `mipmaps/limit=3` + runtime `_reinforce_palm_tree_mesh()` so distant canopies remain lush `15m-220m+`), `AUDIT-V017-P2-01` (mipmap/VRAM `.import` compression + zero `RGB8 -> RGBA8` conversion warnings), and `AUDIT-V017-P2-02` (`WorldStreamer._on_weather_changed` `"wet_after_rain"` fallback `0.85`). Logged non-blocking `BUG-V017-P2-01` (`P2`: 7 Godot 4.7.2 Vulkan Texture RID shutdown warnings on `SceneTree.quit()`, `0` ObjectDB/orphan leaks).
  - **Unanimous 3-Pillar Read-Only QA Sign-Off (`ADR-0004` + `ADR-0005`):**
    - Pillar 1 (`qa-code-auditor`): **`PASS`** (`0` P0, `0` P1, `0` P2; `static_audit.py` 0 errors, `test_studio_guards.py` `15/15`, `verify_v017_textures.py` `18/18` `5.57 MB`, Wave 0-4 `--verbose` Dummy `90/90 PASS`, `0` ObjectDB/Resource leaks; exported `assets/` = `11.84 MB << 150 MB`, `7/7` CI placeholders intact).
    - Pillar 2 (`qa-gameplay-tester`): **`PASS_WITH_P2`** (`0` P0, `0` P1; Round 2 `21/21` consecutive Live Forward Mobile Vulkan captures spotless at `59-60 FPS`, `140-194` DC `<< 350`, Day/Sunset `clipped <= 0.03% < 1.5%`, Day 1P `crushed <= 0.33% < 5.0%`, `0` orphan leaks, continuous `92.2m` yard + `175.2m` highway drives spotless; all 19 Round 2 + 4 Pillar 3 PNGs inspected via `read_file` by both QA and Executive Producer).
    - Pillar 3 (`qa-scenario-playtester`): **`PASS_WITH_P2`** (`0` P0, `0` P1; all 6 no-cheat Live Forward Mobile Vulkan suites PASS without `--accurate-breadcrumbs`, `2,496.2 m` driven across all 4 zones + `s=4536.85->0m` loop wrap, `34` mountable 13cm curb/Terrazzo/gutter crossings with `0` sinks/snags, `0` `VK_ERROR_DEVICE_LOST`, `0%` frame corruption, Peak `221/350` DC, `orphan_delta = 0`).
- **`BSVN-016` (`v0.1.6` — 2026-12-21) — Official Hero 20-VIP Sleeper Coach Replacement & Staging Preservation (Unanimous 3-Pillar Independent QA Sign-Off):**
  - **Official Hero Coach Replacement (`vn_sleeper_40.glb` + `modules/mod_cabin_20vip.glb`):** Promoted approved Round 4 Hero Sleeper Coach directly into production (`47,932` base tris, `2,628.4 KB`, `15` materials, `53/53` contract nodes/sockets incl. `Anchor_CockpitEye`, `4,700`-tri Hero steering wheel with multifunction pods + PBR normal maps on dash vinyl & wheel leather, watertight A-pillar swan-neck mirror stalks & recessed mirror bezels, flush crimson visor-off roof brow, `99.8%` outward flank normals, multi-color VN night LEDs, `2048x2048` BUSSID default/template liveries) plus modular 5-bay instanced 20-VIP walnut cabin (`22,818` rendered / `5,102` unique tris, `470.8 KB`, `6` mats, zero-clip clearances `CurtVsBed +7.0cm`, `LadVsBed +6.0cm`, `BedWallInset +10.6cm`, full-length warm ceiling LED strip & rear WC door). Rebuilt all 4 front exterior modules (`mod_grille_chrome/sport`, `mod_sun_visor`, `mod_led_board`) contoured flush to the new coach nose + baked-AO Wood & 2x2 Carbon dash trim textures (`76,990 <= 80,000` combined active tris).
  - **Staging Backup Preserved & Export-Excluded:** Kept `assets/models/buses/staging/` 100% preserved & SHA-256 synced with production while excluding `assets/models/buses/staging/*` on both iOS & Android in `export_presets.cfg` (total exported mobile `assets/` = `6.76 MB << 150 MB`; exact `7/7` empty CI signing placeholders intact).
  - **Runtime & Optics Upgrades (`BusController.gd`, `CameraRig.gd`, `data/buses.json`):** Auto-mounted `Socket_CabinInterior` (`_ModCabin` on `VISUAL_LAYER_WORLD` + `get_cabin_module_node()`), upgraded `CameraRig` to commanding `Anchor_CockpitEye (-0.68, 2.28, -4.24)` / `FOV=62` / `Pitch=-8` / `near=0.06` / unobstructed `REVERSE_CAM (Z=+6.22)` / per-bus `buses.json` optics & dash trim paths, made `apply_custom_livery()` mobile `.pck` export-safe (`ResourceLoader.load` for `res://`, pre-decode JetSam OOM protection for `user://liveries/`), and added `test_wave3_v016_mobihome_20vip.gd` (`[4/4]` CI gate).
  - **Unanimous 3-Pillar Read-Only QA Sign-Off (`ADR-0004` + `ADR-0005`):**
    - Pillar 1 (`qa-code-auditor`): **`PASS`** (`0` P0, `0` P1, `0` P2; Wave 0 `9/9`, Wave 1 `29/29`, Wave 2 `21/21`, Wave 3 `13/13`, `0` ObjectDB/Resource leaks on Dummy & WASAPI; `6.76 MB` exported `assets/`).
    - Pillar 2 (`qa-gameplay-tester`): **`PASS_WITH_P2`** (`0` P0, `0` P1; Round 2 Live Vulkan `24/24 PASS`, Peak `170` DC, daytime 1P crushed blacks `1.54-2.08% < 5.0%`, `0` leaks; all 12 official + 6 diagnostic PNGs inspected via `read_file` by both QA and Executive Producer).
    - Pillar 3 (`qa-scenario-playtester`): **`PASS_WITH_P2`** (`0` P0, `0` P1; all 6 no-cheat Live Vulkan suites PASS, `4,992.2 m` driven, `906` inputs, `3/3` hairpins, `4/4` seams, `20/20` mid-drive modular swaps at `43.8 km/h`, `4/4` save migration profiles, Peak `220/350` DC, `0` leaks).
- **`BSVN-015` (`v0.1.5` — 2026-12-21) — High-Craft Modular Sleeper Bus Platform (Unanimous 3-Pillar Independent QA PASS):**
  - **Continuous Sculpted Unibody Coach (`vn_sleeper_40.glb`):** Zero Box-Stacking BUSSID-grade rebuild in Blender 5.3 MCP (`31,892` base tris / `38,072` combined with all active modules `<= 44,500`, exact `12` materials, `1.45 MB`, `52/52` nodes & sockets): rounded aerodynamic nose, Bi-LED twin projectors + DRL, true circular cut wheel arches + deep wheel wells + mudflaps, flush curved glazing & dark-backed rear window cleanly above intact `"VIETBUS 120S"`, yellow `"51B-12040"` front & rear VN commercial plates, aerodynamic curved mirror arms, flush roof brow, and sharp-bevel doors.
  - **High-Craft 1P Cockpit:** Continuous contoured dashboard (`dash_grain_albedo.jpg` calibrated to `2.91-3.44%` daytime crushed black), swappable glossy Burled Walnut Wood & 2x2 Woven Carbon Fiber dash trim inlay (`mat_dash_trim`), sculpted 4-spoke leather steering wheel with `+22.2 px` clear margin (`0%` LCD/dial overlap), animated `Stalk_Left`/`Stalk_Right` column stalks, `Pedal_Gas`/`Pedal_Brake` floor pedals, 4 chrome AC vents, curved chrome entry grab rail, and 8 backlit ISO icon automotive rocker switches (`8/8` live 3D raycast hits).
  - **9 Modular Attachment Sockets + 8 External Swappable GLBs (`assets/models/buses/modules/`):** Live diff-only hot-swap for Chrome vs Sport Grille, aerodynamic Sun Visor + 3 amber markers, glowing `"TP.HCM - DA LAT"` LED route board, Forged Alloy vs Standard Hubcap front/rear rims, and Wood vs Carbon dash trim via 2-tab zero-scroll `SettingsModal` (`CAI DAT LAI XE` | `TUY BIEN XE (MODULAR)`), persisted safely in `ProfileState`.
  - **Ultra-Batched `DrivingHUD` (`BUG-V010-P2-A`):** Single `128x32` SDF atlas + single `RenderingServer.canvas_item_add_triangle_array` call slashed `DrivingHUD` Draw Calls `-93%` (`~189 -> 13` DC); total Live Vulkan active driving **`117-165` DC** at **`59.5-62.8 FPS`**.
  - **Unanimous 3-Pillar Read-Only QA Sign-Off (`ADR-0004` + `ADR-0005`):**
    - Pillar 1 (`qa-code-auditor`): **`PASS`** (`0` P0/P1/P2; Wave 0 `9/9`, Wave 1 `29/29`, Wave 2 `21/21`, `0` ObjectDB/Resource leaks on Dummy & WASAPI; total `assets/` `3.61 MB << 150 MB`).
    - Pillar 2 (`qa-gameplay-tester`): **`PASS`** (`0` P0/P1/P2; all 9 close-up `1280x720` & `1560x720` Round 2 Live Vulkan captures verified by both QA and Executive Producer).
    - Pillar 3 (`qa-scenario-playtester`): **`PASS`** (`0` P0/P1/P2 across all 6 adversarial Live Vulkan suites including 20x mid-drive modular swap torture at `58 km/h`).
- **`BSVN-010` (`v0.1.0` — 2026-12-21) — Core Sleeper Bus Driving Sandbox (3-Pillar Independent QA Signed Off):**
  - **Hero 3D Coach (`vn_sleeper_40.glb`):** Modern VN Mobihome/Universe 12.2m coach built in Blender 5.3 MCP (`19,158` tris, `12` materials, `731.5 KB`), 1P cockpit with dark `0-140 km/h` & `0-30 RPM` dials + solid 3D needles + portrait `160x224` LCD + 8 clickable 3D dashboard switches + frosted rear partition + 2 hydraulic doors + opposed wipers + `2048x2048` custom livery UV template + `icon_bsvn_1024.png` + 7 VN props (`palm_tree` `alphaMode=MASK`).
  - **Heavy Sim-Realism Physics:** 15.2t `RigidBody3D` 4-corner 3-ray progressive pneumatic air suspension, ARBs, 44 deg Ackermann steering, 380 HP 6-speed diesel gearbox (`AUTO` `P/R/N/D` + `MANUAL` `M1-M6`), 10-bar air brake system with fade/recharge, 3-level mountain Retarder, parking brake on 11% slopes, real rollover + clear-lane rescue, 5 cameras (`1P` air-seat bounce + dual `256x384` alternating 30Hz 3D mirrors, `3P`, `3P Far`, `Orbit`, `Reverse`).
  - **Proving Ground Loop (`rt00_test_corridor`):** `4.54 km` closed Catmull-Rom loop (`0` self-intersections, `0.0000m` wrap seam) across 4 zones (`San Ben Xe & Lui Chuong`, `Duong Loi Lom & Giam Xoc` [6 speed bumps, washboard, asymmetric potholes], `Doc Deo 10% & Cua Tay Ao` [3 `R=21m` hairpins, W-beam guardrails, QCVN signs, convex mirrors, highland rock cliffs], `Quoc Lo 4 Lan Toc Do Cao` [1.1 km straight + concrete median]), `46` worst-case world Draw Calls, 132 MultiMesh props.
  - **Mobile HUD, Lighting, Audio & CI:** Safe-Area `19.5:9` & `16:9` BUSSID-style multi-touch HUD (3 steering modes, vertical-swipe analog pedals, 3-pass batched `_draw()`, `DEVICE_ID_EMULATION` suppression), Day/Sunset/Night lighting (`ADR-0004` compliant), 10 synthesized SFX (`0.39 MB`), `TelemetryOverlay`, `SettingsModal`, `export_presets.cfg`, `apps.json`, and `29/29` Wave 1 automated gate.
  - **3-Pillar Read-Only QA Sign-Off (`ADR-0004` + `ADR-0005`):**
    - Pillar 1 (`qa-code-auditor`): **`PASS`** (`0` P0, `0` P1, `0` P2; `0` ObjectDB/resource leaks verified `--verbose` on Dummy & WASAPI; `2.38 MB` total assets `<< 150 MB`).
    - Pillar 2 (`qa-gameplay-tester`): **`PASS_WITH_P2`** (`0` P0, `0` P1; Live Forward Mobile Vulkan `59.5-61.3 FPS`, peak DC `324 < 350`, Pause DC `134-158`, `0` orphan leaks, all 14 Round 2/3 PNGs visually verified by both QA and Executive Producer).
    - Pillar 3 (`qa-scenario-playtester`): **`PASS`** (`0` P0, `0` P1, `0` P2 across all 6 no-cheat adversarial Live Vulkan suites).
- **`BSVN-STD-001` (2026-12-20) — Independent Bus Simulator Viet Nam Studio Bootstrap (`C:\BusSimulatorVietNam`):**
  - Created standalone Godot `4.7.2` Forward Mobile workspace, `.agents/plugins/bsvn-studio/` plugin (9 permanent agents, 4 SOP skills, mechanical safety hooks), SSOT docs, CI guards, and workflows.
