# Game Design Document (GDD) — Bus Simulator Viet Nam

## 1. High-Concept & Creative Pillars
**Bus Simulator Viet Nam** is a commercial mobile Vietnamese sleeper bus (`xe khach giuong nam`) driving simulator inspired by the beloved feel and community accessibility of *Bus Simulator Indonesia* (Maleo), crafted specifically around **authentic Vietnamese sleeper coaches, highways, mountain passes, mixed motorbike traffic, BOT tolls, rest stops, and custom community bus liveries (`skin nha xe`)**.

### Core Pillars
1. **Authentic Vietnamese Sleeper Bus Feel:** Drive 12.2-meter double-deck sleeper coaches (`40 giuong` & `24 phong VIP Limousine`) with true heavy weight transfer, air suspension, mountain-pass engine retarder braking, working mirrors, animated hydraulic doors, and iconic multi-tone Vietnamese air horns (`coi hoi ngan`).
2. **Living Vietnamese Roads & Traffic:** Experience recognizable Vietnamese roadways (QL1A, QL20 Deo Bao Loc, Mien Tay, Deo Hai Van), QCVN 41:2019 signage, BOT toll plazas, bustling bus terminals (`Ben xe`), roadside `Tram dung chan`, and lively mixed motorbike/car/truck traffic.
3. **BUSSID-Grade Community Livery & Garage Freedom:** Import custom PNG skins (`skin nha xe`) easily from device storage, customize interior sleeper LED strips, curtains, horn tones, and build your Vietnamese transport fleet.
4. **Effortless Mobile-First Controls (iOS + Android):** Instant comfort across 3 steering options (On-Screen Wheel, Left/Right Buttons, Tilt Gyro), crisp cockpit/chase/reverse cameras, 60 FPS target on mid-range phones, and 100% offline single-player core.

---

## 2. Core Gameplay Loop
1. **Garage & Route Prep:** Select sleeper bus, apply custom PNG livery / accessories, refuel/repair, choose route (`Ben xe A -> Ben xe B`) and departure time/weather.
2. **Terminal Boarding:** Pull into departure bay, open hydraulic doors, board Vietnamese passengers (ticket income in VND scaled by bus class & route distance).
3. **Highway & Mountain Pass Driving:** Manage heavy bus momentum, obey speed limits/red lights, signal & honk cleanly around motorbikes, pay BOT toll stations, stop at `Tram dung chan` for fuel/passenger break, and use engine retarder on steep passes.
4. **Destination & Progression:** Park cleanly in arrival bay, receive VND payout + safety/comfort rating bonus (minus fines/fuel/damage), unlock VIP sleeper coaches, accessories, and new Vietnam regions.

---

## 3. Target Fleet (Legally Original VN Sleeper Archetypes)
- **`vn_sleeper_40` (Starter):** Classic 12.2m 40-berth Vietnamese sleeper coach (380 HP, 3-row double-deck sleeper interior, full community livery UV).
- **`vn_limousine_24` (Mid-Tier):** 24-cabin VIP Limousine sleeper coach (425 HP, curtained private sleeper pods, warm ambient LED strips, upgraded air suspension).
- *(Stage B expansions: 34-berth luxury sleeper, 29-seat provincial coach `xe khach 29 cho`, high-deck 45-seat tourist coach).*

---

## 4. Two-Phase Commercialization Plan (`ADR-0006`)
- **Stage 1 — Market Test (SideStore `.ipa` + Android `.apk`):** 100% free playable vertical slice (`v0.4.0`) to validate driving feel, retention, device performance, and community skin-sharing appeal.
- **Stage 2 — Commercial Launch (Apple App Store & Google Play):**
  - Fair free-to-play model: optional rewarded video ads (extra VND bonus / free roadside tow / quick repair) + clean one-time IAPs ("Remove Forced Ads", VIP Limousine Early Unlock, Premium Horn/Accessory Packs) — **never paywall core routes or basic custom PNG livery imports**.
  - Strictly compliant with Apple App Store Review Guidelines (ATT prompt if personalized ads, Restore Purchases button, Sign in with Apple if cloud save added) and Google Play Policies (Data Safety, Billing v7+, 64-bit `arm64-v8a` AAB).

---

## 5. `v0.1.0` Core Driving Sandbox (Founder-Locked Vertical Spec)
Before scaling traffic AI, passenger economy, or full provincial maps (`ADR-0001`), `v0.1.0` focuses 100% on perfecting the physical driving sensation of a 12.2-meter Vietnamese sleeper bus inside an immediately playable, self-contained **4.54 km closed proving ground loop** (`rt00_test_corridor`).

### 5.1 Playable Flagship Vehicle & Cockpit Systems (`vn_sleeper_40`)
- **Dimensions & Mass:** `12.18m x 2.50m x 3.58m`, `15,200 kg`, `380 HP`, top speed `105-110 km/h`, dual rear axle tires (`0.51m` radius), high-center-of-gravity air suspension with visible body roll and 1P air-suspension driver seat motion.
- **Drivetrain & Braking:** Automatic (`P/R/N/D`) & Manual gearbox toggle, 3-level engine Retarder (`0..3`) for sustained steep-grade speed control, and simulated pneumatic air-brake system (`10.0 bar` reservoir, low-air warning & brake fade below `4.5 bar`, air release exhaust audio).
- **Interactive 1P Cockpit & Mirrors:** Clickable 3D dashboard switches (`Btn_Headlights`, `Btn_HighBeam`, `Btn_Hazard`, `Btn_Wiper`, `Btn_DoorFront`, `Btn_DoorMid`, `Btn_ParkingBrake`, `Btn_Retarder`), animated steering wheel, speedometer/RPM needles, gear lever, front/mid hydraulic doors, wipers, and live dual rear-view mirror `SubViewport`s (`256x384`, 30Hz alternating refresh).
- **Mobile Controls & Sandbox Utilities:** 3 steering options (On-Screen Wheel, Left/Right Buttons, Tilt Gyro), simultaneous multi-touch vertical-swipe analog throttle/brake, 5 cameras (`COCKPIT_1P`, `CHASE_3P`, `CHASE_FAR`, `ORBIT_CINEMATIC`, `REVERSE_CAM`), Day/Sunset/Night time presets, Sandbox Zone Teleport, Roadside Rescue, and optional live telemetry overlay.

### 5.2 Closed Proving Ground Loop (`data/routes/rt00_test_corridor.json`)
A smooth, non-self-intersecting **4.54 km** (`4536.85m`) closed Catmull-Rom corridor (`min non-adjacent clearance >= 47.9m`) divided into 4 contiguous Vietnamese road test zones:
1. **Zone 1 — `yard` (`s = 0..550m`, `San Ben Xe & Lui Chuong`):** Flat (`y = 0.0m`) terminal apron (`24.0m` wide from `0..240m`, tapering smoothly to `11.0m` by `500m`). Bus spawns at `s = 55m` (`lateral = 0.0m`) beneath `terminal_canopy`, with 6 right-apron slalom cones and a left-apron reverse parking bay (`Lui Chuong`) preserving a `>= 13.7m` unobstructed central driving corridor.
2. **Zone 2 — `bumps` (`s = 550..1650m`, `Duong Loi Lom & Giam Xoc`):** `10.5m` two-lane gently rolling (`y = 0..4m`) Vietnamese provincial road containing 3 explicit 1:1 visual-and-collision suspension torture segments:
   - `speed_bump` (`s = 620..820m`, `amp = 0.10m`, `wavelength = 32m`, `width = 1.8m`, `side = "both"`): 6 crisp rubber speed bumps on a straight approach.
   - `washboard` (`s = 900..1220m`, `amp = 0.22m`, `wavelength = 16m`, `side = "both"`): long-wave undulating broken asphalt testing 15.2-ton pitch and air-spring heave.
   - `asymmetric_pothole` (`s = 1280..1580m`, `amp = 0.15m`, `wavelength = 11m`, `side = "alternating"`): staggered left/right ruts forcing out-of-phase air-spring compression and cockpit seat roll.
3. **Zone 3 — `mountain` (`s = 1650..3200m`, `Doc Deo 10% & Cua Tay Ao`):** `10.0m` mountain pass climbing steadily from `y = 4.0m` to `50.0m` (`~9.0%` grade with sweeping S-curves), cresting a flat `100m` summit overlook (`s = 2260..2360m`, `y = 50.0m`) signed with QCVN 41:2019 10% steep descent warnings, then plunging down a `10.0%` grade (`y = 50.0m -> 0.0m`) through **3 tight switchback hairpins (`R = 20.9m - 21.2m` centerline radius, `+-3.2 deg` superelevation)** guarded by roadside W-beam guardrails, outer-apex chevron boards, and Vietnamese convex road mirrors (`guong cau loi`).
4. **Zone 4 — `highway` (`s = 3200..4537m`, `Quoc Lo 4 Lan Toc Do Cao`):** Flat (`y = 0.0m`) `16.0m` divided 4-lane National Highway featuring a `1.10 km` straightaway to reach `105-110 km/h` and test full emergency air braking, sweeping seamlessly back into the `s = 0` Yard via a wide gentle `R = 90.5m` banked return curve.
