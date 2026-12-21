# Sprint Board — Bus Simulator Viet Nam Studio

> **Current Version:** `v0.1.5` (High-Craft Modular Sleeper Bus Platform — **RELEASED / UNANIMOUS 3-PILLAR QA PASS**)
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
- **`BSVN-020` (`v0.2.0`):** Ready for Founder kickoff after playtesting `v0.1.5` High-Craft Modular Coach on SideStore `.ipa` & Android `.apk`.

---

## In Progress
*(Empty — `v0.1.5` closed out cleanly.)*

---

## In QA
*(Empty — `0` open `P0`, `0` open `P1`, `0` open `P2`.)*

---

## Done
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
