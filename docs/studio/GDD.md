# Game Design Document (GDD) — Bus Simulator Viet Nam

> **Active Sync (`v0.1.16`):** Flagship starter coach is `vn_bluesky_45` (**BlueSky 45 Touring**, 45-seat commercial-clean coach). Sleeper/VIP sleeper coaches (`vn_limousine_24`, `vn_sleeper_40`) join via the Data-Driven Content Registry (`v0.1.17+`) and Fleet Expansion (`v0.3.0+`).

## 1. High-Concept & Creative Pillars
**Bus Simulator Viet Nam** is a commercial mobile Vietnamese coach & sleeper bus (`xe khach / xe giuong nam`) driving simulator inspired by the feel and community accessibility of *Bus Simulator Indonesia* (Maleo) and *Truckers of Europe 3*, crafted around **authentic Vietnamese intercity coaches, highways, mountain passes, mixed motorbike traffic, BOT tolls, rest stops, and custom community bus liveries (`skin nha xe`)**.

### Core Pillars
1. **Authentic Heavy Vietnamese Coach Feel:** Drive `12.2m` (`12.8t - 17.2t`) intercity touring and double-deck sleeper coaches with realistic turbo-diesel inertia, polytropic ECAS 6-bellows air suspension, mountain-pass engine retarder braking, working mirrors, articulated pantograph doors, 6 luggage hatches, and iconic multi-tone Vietnamese air horns (`coi hoi ngan`).
2. **Living Vietnamese Roads & Traffic:** Experience recognizable Vietnamese roadways (QL1A, QL20 Bao Loc Pass, Mekong Delta, Hai Van Pass), QCVN 41:2019 signage, BOT toll plazas, bustling bus terminals (`Ben xe`), roadside `Tram dung chan`, and lively mixed motorbike/car/truck traffic.
3. **BUSSID-Grade Community Livery & Garage Freedom:** Import custom `2048x2048` PNG skins (`skin nha xe`) easily from `user://liveries/`, inspect coaches on a live 3D 360-degree Garage turntable, customize interiors/accessories/horn tones, and grow your Vietnamese transport fleet.
4. **Effortless Mobile-First Controls (iOS + Android):** Instant comfort across 3 steering options (Realistic Wheel, Left/Right Arrows, Tilt Gyro) with Left/Right steering mirror, 5 cameras, 2D live route Mini-Map, Clean/Ghost HUD mode, bilingual Vietnamese/English UI, 60 FPS target, and 100% offline-playable Base core.

---

## 2. Core Gameplay Loop
1. **2.5D Garage Hub & Route Prep (`v0.1.16` Shipped, Expanding `v0.2+`):** Select coach, apply custom PNG livery / payload / lights / doors on the live 3D turntable, choose route, departure zone, time of day, and road surface.
2. **Terminal Boarding (`v0.2.0`):** Pull into departure bay, engage ECAS kneeling & pantograph door, board up to 45 Vietnamese passengers into physical seat anchors (ticket income in VND scaled by bus class & route distance).
3. **Highway & Mountain Pass Driving (`v0.1.0 - v0.1.16` Shipped; Traffic/BOT `v0.2.0`):** Manage heavy coach momentum, obey speed limits/traffic lights, navigate mixed motorbikes, pay BOT tolls, stop at `Tram dung chan`, and hold steep mountain descents with the 3-stage Retarder.
4. **Destination & Fleet Progression (`v0.2.0+`):** Park cleanly in arrival bay, receive VND payout + safety/comfort bonus (minus fines/fuel/damage), unlock VIP Limousine sleeper coaches, accessories, and Asset-Only `.pck` Vietnam expansion regions.

---

## 3. Target Fleet (100% Legally Original VN Coach Archetypes — `ADR-0006`)
- **`vn_bluesky_45` (Active Starter — Shipped `v0.1.12`):** `BlueSky 45 Touring (BS-120S)` — 12.18m 45-seat intercity coach (`BS-D950` `375 HP / 1,800 Nm`, `BS-6MT` 6-speed RWD, `12.8t - 17.2t` dynamic mass, ECAS 6-bellows air ride + Kneeling, pantograph door + 6 luggage bays, full 2K BUSSID livery UV).
- **`vn_limousine_24` (Planned `v0.3.0+`):** 24-cabin VIP Limousine double-deck sleeper coach (`425 HP`, curtained private sleeper pods, warm ambient corridor LEDs, upgraded air suspension).
- **`vn_sleeper_40` / Provincial Expansions (Stage B `.pck` Fleet Packs):** Classic 40-berth double-deck sleeper coach and 29-seat provincial coach (`xe khach 29 cho`), added purely via Content Registry JSON + `.pck` without core code edits.

---

## 4. Two-Phase Distribution & Modular `.pck` Scaling (`ADR-0002` + `ADR-0006` + `ADR-0007`)
- **Stage A — Market Test (`v0.1.x` - `v0.9.x`):** 100% free playable iOS SideStore `.ipa` + Android `.apk` (`< 150 MB` Base, 3-Tier Traffic Light `100/125/150 MB`). Major expansion routes (`rt01_saigon_dalat`+) and extra fleets offload cleanly into Asset-Only `.pck` packs via GitHub Releases/CDN while Base stays 100% offline playable.
- **Stage B — Commercial Launch (`v1.0.0+`):** Apple App Store (`.ipa`, StoreKit 2, ODR/CDN) & Google Play (`.aab`, Play Billing, Play Asset Delivery/CDN). Fair free-to-play model (optional rewarded ads + clean IAPs; never paywall core driving or custom PNG livery imports; zero unlicensed trademarks).

---

## 5. Active Proving Ground Loop (`rt00_test_corridor` — `4.54 km`)
A smooth, non-self-intersecting `4,536.85m` closed Catmull-Rom corridor pre-baked into 16 spatial sub-chunks (`assets/routes_baked/rt00_test_corridor.scn`):
1. **Zone 1 — `yard` (`0..550m`, `San Ben Xe`):** Flat concrete apron with `13cm` mountable curbs, `2.4m` Terrazzo sidewalk, terminal canopy, slalom cones, and reverse parking bay (`Lui Chuong`).
2. **Zone 2 — `bumps` (`550..1650m`, `Duong Loi Lom`):** Two-lane provincial road with 1:1 visual/collision speed bumps, long-wave washboard asphalt, and staggered asymmetric potholes testing ECAS air suspension.
3. **Zone 3 — `mountain` (`1650..3200m`, `Doc Deo 10%`):** `~9%` climb to `50m` summit overlook, then `10%` descent through 3 tight `R = 21m` switchback hairpins with QCVN 41:2019 warnings, W-beam guardrails, chevrons, convex mirrors, and highland cliffs.
4. **Zone 4 — `highway` (`3200..4537m`, `Quoc Lo 4 Lan`):** Divided 4-lane National Highway with `1.10 km` straightaway (`105-110 km/h` top speed & `38m` bridge expansion joints) looping back into the Yard.
