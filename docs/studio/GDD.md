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
