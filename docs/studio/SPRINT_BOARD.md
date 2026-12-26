# Sprint Board — Bus Simulator Viet Nam Studio

> **Current State:** `v0.1.27` (`BSVN-0127`) **DONE** (paused `v0.1.x` track per Founder `ADR-0008`).
> **Active Milestone (`DONE — RELEASED v0.2.2 BUILD 27 ON SIDESTORE + pack_rt01_saigon_dalat.pck`):** **`BSVN-022-SEG01-REALISM` (`v0.2.2` Full `seg_01` `5.20 km` Realism Overhaul + First Asset-Only `.pck` Route DLC, iOS Build `27` / Android `versionCode 27`)** — Unanimously signed off by 3-Pillar Read-Only QA (**`PASS` / `PASS_WITH_P2` / `PASS`**, `0` P0, `0` P1; `147/147` GLBs + `55/55` PBRs, `139` `paved_lots`, `50` `scenic_roads`, 2-layer Cycles `2.5D` Horizon, `4.4 km` horizon river, seamless curved box-girder bridges w/ `1.30 m` center containment, dual drivable under-bridge U-turns `>= 2.02 m` fence clearance, Living ICD Tan Van Port, Grand `59 m` 360-deg `Vong Xoay Nga Tu Vung Tau`, `18/18` BEFORE lights, `50/50` SHA-256 `survey_evidence`; Base `assets = 31.45 MB` **`GREEN`** + **`pack_rt01_saigon_dalat.pck`** `61.01 MB`; Live Vulkan `331 DC` @ `720p` / `340 DC` @ `1560x720`, `331.8k/333.4k <= 360k` Prims, `207.9/216.4 MB <= 230 MB` VRAM, `3x` loop `0.00 MB` drift, `0` self-culling, `0` leaks, `19/19` Headless CI `274/274`, `5/5` Python gates!). Released to SideStore Build `27` + Android APK + GitHub Releases `.pck` (`_staging/` preserved for Founder iPhone test).
> **Size Policy (`ADR-0007`):** Keep this board strictly `< 35 KB` (`< 40 KB` CI cap). Older Done history lives in `docs/studio/ARCHIVE/CHANGELOG_v0.1.md`.

---

## Backlog — Stage A: Real-World Vietnam Map (`v0.2.x`), Traffic/Economy (`v0.3.x`) & Market Test
| ID | Milestone | Summary | Lead Dept | Supporting Depts |
| :--- | :---: | :--- | :--- | :--- |
| `BSVN-020` | `v0.2.0` | **Real-World Map Engine v2 + `seg_01` (`rt01_saigon_dalat`, `ADR-0008`):** Hybrid Road Graph, Async 3-Sector Streaming + Origin Safety, OSM+DEM Python Pipeline, Forward Mobile Water & 4-Layer Terrain Shaders, Foundational Shared-Atlas VN Kit, Field POI Triggers & `seg_01` (`Ben xe Mien Dong Moi` -> `Xa Lo Ha Noi` & Urban Fuel -> `Cau Song Dong Nai`, `4.55 km` 1:1) | `eng-world-traffic` | `ld-route-designer`, `art-blender-lead`, `eng-ux-av`, `eng-platform-devops` |
| `BSVN-022..029` | `v0.2.2 - v0.2.9` | **Sequential Modular `rt01_saigon_dalat` Sectors (`seg_02` -> `seg_09`, `~32.8 km` total):** `seg_02` CT01+BOT+Dau Giay (from `n_ml_5200`), `seg_03` QL20+Cau La Nga+Da Ba Chong, `seg_04` Tan Phu+Madagui+Deo Chuoi, `seg_05` Deo Bao Loc (1:1/1:2 DEM), `seg_06` TP. Bao Loc+Tea Hills, `seg_07` Di Linh+Duc Trong, `seg_08` Deo Prenn, `seg_09` TP. Da Lat+BX Lien Tinh (100% 2-Gate Founder SOP per segment; auto-offload to Asset-Only `.pck` at Amber/Red `100-125 MB`) | `ld-route-designer` | `art-blender-lead`, `eng-world-traffic`, `eng-ux-av` |
| `BSVN-030` | `v0.3.0` | Vietnamese Mixed Traffic AI (`world/traffic/`: motorbikes/cars/trucks + traffic lights consuming `v0.2.x` `RoadGraph`), Terminal Passenger Boarding/Alighting (`45` seat anchors) & Full VND Economy (`world/economy/`) | `eng-world-traffic` | `ld-route-designer`, `art-blender-lead`, `eng-ux-av` |
| `BSVN-040` | `v0.4.0` | Full 3D Garage & Fleet Expansion (`vn_limousine_24` VIP Sleeper via Content Registry), Community PNG Livery Manager UI, Dynamic Rain/Fog Weather & Public Market Test Release on iOS SideStore `.ipa` & Android `.apk` | `eng-ux-av` | All Depts + 3-Pillar Read-Only QA |

---

## Backlog — Stage B: Commercial Scale & App Store / Google Play (DEFERRED until Stage A Sign-Off)
| ID | Milestone | Summary | Lead Dept | Supporting Depts |
| :--- | :---: | :--- | :--- | :--- |
| `BSVN-100` | `v1.0.0` | Commercial `StoreService` (`core/store/`: StoreKit 2 iOS + Google Play Billing Android + Optional Rewarded Ads), Privacy/ATT/Data-Safety Compliance, Signed App Store `.ipa` & Google Play `.aab` | `eng-platform-devops` | `eng-ux-av`, All 3 QA Pillars |
| `BSVN-110` | `v1.0.0+` | Modular Asset-Only `.pck` Vietnam Expansion Routes (Mien Tay `rt02`, Deo Hai Van `rt03`, Bac-Nam `rt04`) + Expansion Fleet Packs | `ld-route-designer` | `art-blender-lead`, `eng-world-traffic` |

---

## Ready
- **`BSVN-023` (`v0.2.3`):** `seg_02_ct01_daugay` (starts from `seg_01` `connector_out` `n_ml_5200` after `v0.2.2` Build `27` + `pack_rt01_saigon_dalat.pck` Founder iPhone field test).

---

## In Progress
- *(Empty — `BSVN-022-SEG01-REALISM` `v0.2.2` Build `27` shipped! Next: `BSVN-023` `seg_02_ct01_daugay` from `connector_out n_ml_5200` after Founder iPhone field test.)*

---

## In QA
- *(Empty — `BSVN-022-SEG01-REALISM` `v0.2.2` Build `27` achieved unanimous 3-Pillar Read-Only QA Sign-Off **`PASS` / `PASS_WITH_P2` / `PASS`**!)*

---

## Done (Recent `v0.2.x` Releases — Full `v0.0.0`..`v0.1.27` History in `docs/studio/ARCHIVE/CHANGELOG_v0.1.md`)
- **`BSVN-022-SEG01-REALISM` (`v0.2.2`, iOS Build `27` / Android `versionCode 27` + `pack_rt01_saigon_dalat.pck` — 2026-12-27) — Complete `seg_01` `5.20 km` Realism Overhaul (`Km 01..05` Sequential), 2-Layer Cycles 2.5D Distant Horizon, `4.4 km` Horizon River, Zero-Void Curved Bridges, Dual Drivable Under-Bridge U-Turns, Living ICD Tan Van River Port, Grand `59 m` 360-Deg Vung Tau Roundabout & First Live Asset-Only `.pck` Route DLC Split (Unanimous 3-Pillar Independent Read-Only QA Sign-Off: `PASS` / `PASS_WITH_P2` / `PASS`):**
  - **Engine, 2.5D Horizon & Asset-Only `.pck` DLC Split (`world/map/{UrbanGroundLotMesher,Horizon25DBackdrop,DemTerrainMesher,RiverBridgeBuilder,SectorAssetBatcher}.gd`, `shaders/vn_horizon_25d.gdshader`, `core/{DLCManager,DataCatalog,registry/*,dlc/*}.gd`, `tools/pipeline/build_rt01_dlc_pck.gd`):** Offloaded entire `rt01_saigon_dalat` route (`assets/world_vn/*`, `assets/routes_baked/rt01_saigon_dalat/*`, `data/routes/rt01_saigon_dalat/*`, `data/route_manifests/rt01_saigon_dalat.json`) into **`pack_rt01_saigon_dalat.pck`** (`63,978,604` B / `61.01 MB`, `665` files incl. `257` `.etc2.ctex`/`.s3tc.ctex`/`.scn`, SHA-256 `7f4552b7dcba6654214924f1292e4488a96f0c551e08c775fd2883bab38782a9`), dropping Base `assets/` from `54.82 -> 31.45 MB` **`GREEN`** (`rt00` 100% offline playable); added `DLCManager._auto_mount_installed_packs()`, `ResourceLoader.list_directory()` mounted-PCK discovery, semver non-downgrade cache guard, and Cycles-baked `1024x1024` 2-band 2.5D Horizon (`2` DC, Day/Sunset/Night haze + glowing night windows, `71` warmed shaders).
  - **Sequential 1-Km Realism Overhaul (`Km 01 -> Km 05`, `tools/map_pipeline/v022_seg01_upgrade/*`, `+14` GLBs -> `147` GLBs + `55` PBRs):** `139` continuous `paved_lots` + `50` `scenic_roads` (`hẻm` alleys, Belt-2 collectors & `220-265 m` deep continuations behind every blocked side road incl. `QL.51`, `Le Van Duyet`, `DT.743`); `4.4 km` `Song Dong Nai` carved through chunked `DemFarVistaSkirt_c*` (`0%` river-to-dirt, `0` aerial terrain holes); seamless curved box-girder `Cau Song Dong Nai` & `Cau Vuot` (`0%` underside voids, `1.30 m` vertical center-divider containment); **BOTH drivable under-bridge U-turns** (`sr_cau_dong_nai_uturn_w/e`, `min_edge_clear >= 2.02 m` globally, `4x` `4.5m` portals); **Living ICD Tan Van Port** (seawall, fenders, 5-high container canyons, cranes over barges); **Grand `59 m` 360-deg `Vong Xoay Nga Tu Vung Tau`** (`18/18` BEFORE lights, `0` brands/flags); baked `seg_01_tphcm_bxmd.scn` (`6.96 MB`, `1,419/1,419` valid MMs).
  - **Unanimous 3-Pillar Read-Only QA Sign-Off (`ADR-0004` + `ADR-0005`):**
    - Pillar 1 (`qa-code-auditor`): **`PASS`** (`0` P0, `0` P1, `0` open code/DLC/config P2; closed `AUDIT-V022-P2-01..04`; `5/5` Python gates, `19/19` CI `274/274`, `665/665` PCK MD5+SHA-256 verified, `0` leaks).
    - Pillar 2 (`qa-gameplay-tester`, Live Forward Mobile Vulkan): **`PASS_WITH_P2`** (`0` P0, `0` P1, `2` minor cosmetic P2s `BUG-V022-P2-02/03`; closed `BUG-V022-P1-01/02` & `BUG-V022-P2-01`; `test_v020` `10/10` Live Vulkan `306 DC` / `316.9k` prims, `rt01` Peak `331 DC` @ `720p` / `340 DC` @ `1560x720`, `331.8k/333.4k <= 360k` Prims, `207.93/216.43 MB <= 230 MB` VRAM, `0` self-culling across all 5 layers, `23` PNGs inspected via `read_file` by QA + Producer).
    - Pillar 3 (`qa-scenario-playtester`, Live Forward Mobile Vulkan): **`PASS`** (`0` P0, `0` P1, `0` new P2; closed `SCEN-v0.2.2-P1-01/02`; `6/6` suites PASS: `5,278.3 m` clean no-cheat drive `HP=1.000`, West `491.0 m` & East `446.0 m` U-turns `HP=1.000`, `372.1 deg` Vung Tau roundabout `HP=1.000`, bridge divider containment `min_lat=+1.87m` `4/4` grounded, `4/4` LIVE POIs, `3x MainMenu<->Main` `214.96 MB` `0.00 MB` drift, real `63,978,604` B `.pck` mount/tamper/delete, `rt00` offline base, 4-profile save matrix, `0` leaks).
- **`BSVN-021-SEG01` (`v0.2.1`, iOS Build `26` / Android `versionCode 26` — 2026-12-26) — Complete `5.20 km` `seg_01` Photorealistic Street-View Corridor (`ADR-0008 Rev 5.2`), Full `453 m` `Cau Song Dong Nai`, Multi-Level `Cau Vuot & Vong Xoay Nga Tu Vung Tau`, `133` Bespoke GLBs + `54` PoT PBRs, Tier-4 Stage A `survey_evidence` Hard Gates & 100% Stage 3-5 Brand/Political Neutrality (Unanimous Round 2 3-Pillar Independent Read-Only QA Sign-Off: `PASS` / `PASS_WITH_P2` / `PASS_WITH_P2`):**
  - **5 Sequential Street-View-Verified 1-Km Stages (`km01..km05`, `build_seg01_km05.py`, `5.20 km`):** `220` real Mapillary/Street View `360`-deg photos (`>=800x500`, dual-flank + dual-direction + underpass ground), `5` z17 Esri satellite mosaics, AWS Terrarium 30m DEM (`nx=100, nz=82`), `5` git Blueprints, `50` verified real `survey_evidence` SHA-256 digests enforced live by `pre_tool_guard.py` + `static_audit.py` + `test_studio_guards.py` (`33/33 PASS`), `0` `city_blocks`, `0` `treeline_curtains`, `34` connected road edges, `16/16` BEFORE-intersection QCVN countdown traffic lights, `7` live `interact_zones`, `connector_out n_ml_5200` (`s=5,200.0 m`).
  - **Shared Photorealistic World VN Kit (`assets/world_vn/`, `133/133` GLBs + `54/54` PBRs, `14.73 MB` / `~27.50 MB` VRAM):** Baked `seg_01_tphcm_bxmd.scn` (`5.60 MB`, `1,128/1,128` valid MMs), `51.77 MB` mobile assets (`GREEN`), unanimous Round 2 3-Pillar QA (`PASS`/`PASS_WITH_P2`/`PASS_WITH_P2`, `0` P0/P1, `Main 241-271 DC`, `1P Prims <= 318.8k`, `VRAM 207.3-211.8 MB`, `0` leaks).
- *Historical milestones `v0.0.0` through `v0.1.27` archived cleanly in `docs/studio/ARCHIVE/CHANGELOG_v0.1.md`.*

