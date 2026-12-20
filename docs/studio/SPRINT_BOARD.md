# Sprint Board — Bus Simulator Viet Nam Studio

> **Current Version:** `v0.0.0` (Clean Studio Bootstrap — Reset Ready for Fresh Kickoff)
> **Active Focus:** **Stage A — Core Sleeper Bus Driving & Market Test Foundation (`v0.1.0` -> `v0.4.0`, SideStore `.ipa` + Android `.apk`)** per `ADR-0001` & `ADR-0006`.

---

## Backlog — Stage A: Core Foundation & Market Test (ACTIVE PRIORITY)
| ID | Milestone | Summary | Lead Dept | Supporting Depts |
| :--- | :---: | :--- | :--- | :--- |
| `BSVN-010` | `v0.1.0` | Core 12.2m Sleeper Bus (`vn_sleeper_40`) GLB + 1P Cockpit + Heavy Vehicle Physics (`P/R/N/D`, Retarder, Air Brake) + 3-Mode Mobile Controls + `rt00_test_corridor` + Wave 1 QA | `eng-vehicle-physics` | `art-blender-lead`, `eng-world-traffic`, `eng-ux-av`, `eng-platform-devops` |
| `BSVN-020` | `v0.2.0` | Vietnamese Mixed Traffic AI (motorbikes/cars/trucks), Traffic Lights, BOT Toll Gate, Terminal Boarding/Alighting & VND Economy | `eng-world-traffic` | `ld-route-designer`, `art-blender-lead`, `eng-ux-av` |
| `BSVN-030` | `v0.3.0` | 3D Garage, BUSSID-Style Custom PNG Livery Importer (`user://liveries/`), Diesel RPM + VN Multi-Tone Air Horns (`coi hoi ngan`) & Day/Night/Rain Weather | `eng-ux-av` | `art-blender-lead`, `eng-platform-devops` |
| `BSVN-040` | `v0.4.0` | Signature Route `rt01_saigon_dalat` (QL20 Deo Bao Loc - Da Lat) + Automated CI Builds for SideStore `.ipa` & Android `.apk` Market Test Release | `ld-route-designer` | All + 3-Pillar Read-Only QA |

---

## Backlog — Stage B: Commercial Scale & App Store / Google Play (DEFERRED until Market Test Sign-Off)
| ID | Milestone | Summary | Lead Dept | Supporting Depts |
| :--- | :---: | :--- | :--- | :--- |
| `BSVN-100` | `v1.0.0` | Commercial `StoreService` (StoreKit 2 iOS + Google Play Billing Android + Optional Rewarded Ads), Privacy/ATT/Data-Safety Compliance, Signed App Store `.ipa` & Google Play `.aab` | `eng-platform-devops` | `eng-ux-av`, All 3 QA Pillars |
| `BSVN-110` | `v1.0.0+` | Modular Asset-Only `.pck` Vietnam Expansion Routes (Mien Tay `rt02`, Deo Hai Van `rt03`, Bac-Nam `rt04`) + VIP Limousine Fleet | `ld-route-designer` | `art-blender-lead`, `eng-world-traffic` |

---

## Ready
- **`BSVN-010` (`v0.1.0`):** Ready for `/grill-me` or `/plan` with Founder to lock exact v0.1.0 sleeper bus driving feel, cockpit layout, and test corridor specs before dispatching Wave 1!

---

## In Progress
*(Empty — Studio initialized cleanly.)*

---

## In QA
*(Empty — `0` open `P0`/`P1`.)*

---

## Done
- **`BSVN-STD-001` (2026-12-20) — Independent Bus Simulator Viet Nam Studio Bootstrap (`C:\BusSimulatorVietNam`):**
  - Created standalone Godot `4.7.2` Forward Mobile workspace (`project.godot`, `core/*` autoloads, `scenes/Main.tscn`, `data/{buses,routes,economy}.json`).
  - Installed dedicated `.agents/plugins/bsvn-studio/` plugin (9 permanent agents: 6 production depts + 3 read-only veto QA gatekeepers; 4 SOP skills; `session_start.py` & `pre_tool_guard.py` mechanical safety/anti-hang/secret hooks).
  - Authored full SSOT (`ROADMAP.md`, `AGENTS.md`, `STUDIO_CHARTER.md`, `TECH_CONTRACTS.md`, `GDD.md`, `ART_BIBLE.md`, `SPRINT_BOARD.md`, `BUG_LEDGER.md`, `ADR-0001..0006`), `tools/ci/` guards, and `tools/studio/` workflows.
