# Sprint Board — Bus Simulator Viet Nam Studio

> **Current State:** **`v0.2.26` Build `52` (Android DLC Download Hotfix — `BUG-V0226-P0-01`) — DONE — RELEASED 3/3 QA!** Prior release: `v0.2.25` Build `51` (`BSVN-045` `seg_01 - seg_02b` Rev 6.6 Overhaul, `DONE — RELEASED 3/3 QA`).
> **Next Queued Sprint:** **`BSVN-046` (`v0.2.27` — `seg_05_deo_baoloc` Đèo Bảo Lộc)** stitched flush (`dy=0.000 m`) onto locked `n_ml_22920`.
> **Size Policy (`ADR-0007` + `ADR-0008 Rev 6.6`):** Keep this board strictly `< 14 KB` (proactive archive warning `> 30 KB`, hard `< 40 KB` CI cap). Archived releases live in `docs/studio/ARCHIVE/CHANGELOG_v0.2.md` (`v0.2.1 - v0.2.23`) and `docs/studio/ARCHIVE/CHANGELOG_v0.1.md` (`v0.0.0 - v0.1.27`).

---

## Backlog — Stage A: Real-World Vietnam Map (`v0.2.x`), Traffic/Economy (`v0.3.x`) & Market Test
| ID | Milestone | Summary | Lead Dept | Supporting Depts |
| :--- | :---: | :--- | :--- | :--- |
| `BSVN-046..049` | `v0.2.27 - v0.2.30` | **Sequential Modular `rt01_saigon_dalat` Remaining Sectors (`seg_05` -> `seg_09`, `~32.8 km` total):** `seg_05` Đèo Bảo Lộc (`v0.2.27`, from `n_ml_22920`), `seg_06` TP. Bảo Lộc + Tea Hills (`v0.2.28`), `seg_07` Di Linh + Đức Trọng (`v0.2.29`), `seg_08-09` Đèo Prenn & TP. Đà Lạt (`v0.2.30`) in Mobile-Only `pack_rt01_saigon_dalat.pck` | `ld-route-designer` | `art-blender-lead`, `eng-world-traffic`, `eng-ux-av` |
| `BSVN-030` | `v0.3.0` | Vietnamese Mixed Traffic AI (`world/traffic/`: 7 shared Base `assets/models/traffic/` LOD0 vehicles + traffic lights consuming `RoadGraph`), Terminal Passenger Boarding/Alighting (`45` seat anchors) & Full VND Economy (`world/economy/`) | `eng-world-traffic` | `ld-route-designer`, `art-blender-lead`, `eng-ux-av` |
| `BSVN-040` | `v0.4.0` | Full 3D Garage & Fleet Expansion (`vn_limousine_24` VIP Sleeper via Content Registry), Community PNG Livery Manager UI, Dynamic Rain/Fog Weather & Public Market Test Release on iOS SideStore `.ipa` & Android `.apk` | `eng-ux-av` | All Depts + 3-Pillar Read-Only QA |

---

## Backlog — Stage B: Commercial Scale & App Store / Google Play (DEFERRED until Stage A Sign-Off)
| ID | Milestone | Summary | Lead Dept | Supporting Depts |
| :--- | :---: | :--- | :--- | :--- |
| `BSVN-100` | `v1.0.0` | Commercial `StoreService` (`core/store/`: StoreKit 2 iOS + Google Play Billing Android + Optional Rewarded Ads), Privacy/ATT/Data-Safety Compliance, Signed App Store `.ipa` & Google Play `.aab` | `eng-platform-devops` | `eng-ux-av`, All 3 QA Pillars |
| `BSVN-110` | `v1.0.0+` | Modular Asset-Only `.pck` Vietnam Expansion Routes (Mien Tay `rt02`, Deo Hai Van `rt03`, Bac-Nam `rt04`) + Expansion Fleet Packs | `ld-route-designer` | `art-blender-lead`, `eng-world-traffic` |

---

## Ready
1. **`BSVN-046` (`v0.2.27`) — `seg_05_deo_baoloc` Đèo Bảo Lộc (#1 NEXT after `v0.2.26` Hotfix):** TT. Đạ M'ri -> Đèo Bảo Lộc stitched flush (`dy=0.000 m`) onto locked `n_ml_22920` (`[11992.345, 235.5, -16922.212]`, `yaw_rad: -0.676`), reusing `MountainPassMesher.gd`, Highland Altitude Mist & Stage-20 Mountain Pass Kit (float32-safe `hash21` already prepared in `v0.2.25`).

---

## In Progress
- *(Empty — `v0.2.26` Android DLC hotfix released with unanimous 3/3 Read-Only QA sign-off; `BSVN-046` `seg_05_deo_baoloc` is next in Ready.)*

---

## In QA
- *(Empty — `v0.2.26` passed all 3 independent QA pillars.)*

---

## Done (Recent Milestones — Prior `v0.2.1 - v0.2.23` Archived in `ARCHIVE/CHANGELOG_v0.2.md`, `v0.0.0 - v0.1.27` in `ARCHIVE/CHANGELOG_v0.1.md`)
- **`v0.2.26` (`BUG-V0226-P0-01`, iOS Build `52` / Android `versionCode 52` — 2027-01-01) — DONE — RELEASED 3/3 QA (`PASS_WITH_P2` / `PASS` / `PASS_WITH_P2`, `0` P0, `0` P1):**
  - Fixed P0 Android DLC download failure by explicitly enabling `permissions/internet=true` & `permissions/access_network_state=true` in `export_presets.cfg` `[preset.1.options]`, adding CI `aapt2 dump permissions` verification in `build-android-apk.yml`, `static_audit.py` Android permission gate, `test_studio_guards.py` (`106/106`), `req.accept_gzip=false` for `.pck` streams, `DLCManager.get_last_error()`, VI/EN error diagnostics in `DlcManagerDialog.gd` & `Localization.gd` (`449` keys), and `test_dlc_registry.gd` (`18/18`); verified `41/41` CI suites, Live Vulkan E2E download + mount + drive `rt01_saigon_dalat` (`80,242,712` B `v0.2.25` `.pck`, `234 DC / 294.6k Prims / 244.8 MB` fresh VRAM / `0` leaks), and `29/29` Live Vulkan captures inspected by QA and Producer.
- **`BSVN-045` (`v0.2.25`, iOS Build `51` / Android `versionCode 51` + Mobile-Only `pack_rt01_saigon_dalat.pck` `76.53 MB` — 2026-12-31) — DONE — RELEASED 3/3 QA (`PASS_WITH_P2` / `PASS` `6x A` / `PASS_WITH_P2`, `0` P0, `0` P1):**
  - **`seg_01 - seg_02b` Rev 6.6 Realism Overhaul (`Km 0.00 - 13.00`, preserving exact locked `n_ml_5200..n_ml_13000` within `0.000 m`):** `+4` Stage-21 Urban/KCN GLBs (`kit_vn_urban_shophouse_row_a/b`, `kit_vn_ql1a_highway_showroom`, `kit_vn_kcn_rev66_factory_complex` -> `244` World VN + `7` Base LOD0 Traffic GLBs + `76` PBRs `44.08 <= 48.00 MB` VRAM, `36.15 <= 48.00 MB` disk), `13` upgraded urban/KCN GLBs (`COLOR_0` AO + 4-side recessed windows) + `foliage_vn_wild_banana_slope_clump` AO lift (`0.22 -> 0.34`); deterministic 2-run 0-byte-diff `v0225_seg01_02_rev66_overhaul.py` across `seg_01` (`582` bldgs / `116` LU / `1,508` fol / `84` S21 / trailer `y=3.08`), `seg_02` (`279` bldgs / `102` B1 / `0` `wall_4m` / `72` LU / `1,021` fol / `62` S21 / `0` buffer violations), `seg_02b` (`989` bldgs / `124` LU / `1,657` fol / `63` S21 / `0` lot weeds/apron fol/km05 bougainvillea); float32-safe `hash21` in both terrain shaders, `aerial_elev` in `vn_horizon_25d`, `RiverBridgeBuilder` soffit bounce & lowered abutment cap, `DemTerrainMesher` Amata curb fix, `SectorAssetSanitizer` banana snap; `5/5` baked `.scn`, Mobile-Only `.pck 76.53 MB` (`80,242,712` B, `653/653` disk byte parity, SHA-256 `a5717319...`, Base `47.22 MB GREEN`), Suite 41 (`test_v0225_seg01_02_rev66_overhaul.gd` -> `41` CI suites, `24/24` changed-tier PASS, `103/103` Guards, `0/0/0/0/0/0/0/0` pole/wire), Live Vulkan peak `275 DC <= 305 / 328,503 Prims <= 335k / fresh 247.6 MB < 260 MB / stream 270.5 MB <= 300 MB / 0 orphans`, `6/6` adversarial suites PASS (`12.96 km` + `5.26 km` no-cheat drives `0` col / `4/4` grounded); closes `MAP-SEG01-02-OVERHAUL-P2` (`11/11`), `AUDIT-V0224-R4-P2-01` & `QA-V0224-R4-P2-01`.
- **`chore(studio)` (`v0.2.24` Build `50` Studio Spring Cleaning & Governance Sync — 2026-12-31):** Unified all SSOT docs/contracts onto `ADR-0008 Rev 6.6`, slimmed Tier-1 SSOT `< 9 KB`, triaged `BUG_LEDGER.md` `33 -> 10` (`ARCHIVE/BUG_LEDGER_v0.1_v0.2_TRIAGED.md`, fixing `AUDIT-V025-P2-01`), indexed `tools/README.md`.
- **`BSVN-044` (`v0.2.24`, iOS Build `50` / Android `versionCode 50` + Mobile-Only `pack_rt01_saigon_dalat.pck` `74.50 MB` — 2026-12-31) — DONE — RELEASED 3/3 QA (`PASS_WITH_P2` / `PASS_WITH_P2` `A/A/A/A/A/A` / `PASS`, `0` P0, `0` P1):**
  - Closed Sector 5 `seg_04_tanphu_madagui` Km 03 Đèo Chuối (`20.76 -> 22.92 km`, `seg_04 = 5.40 km`, `14` zones, `57` POIs, locked `n_ml_22920`), `MountainPassMesher.gd`, bank-aware `DemTerrainMesher.gd`, alt-tracking `HorizonFarRing360`, photo-real `1024` terrain PBRs + `2048` micro-leaf foliage (`32/32` AO), `+11` Stage-20 GLBs, `762` carpets & `485` ferns, `Cầu Cạn`, flush Escape Ramp, LIVE `rest_deochuoi_summit +6h`, Highland Mist, `85/85` prewarmed shaders, `0/0/0/0/0/0/0/0` 5-sector poles/wires/lamps (`523` poles), `40/40` CI, `226 DC / 328.1k <= 335k Prims / 248.3 MB < 260 MB` VRAM, `0` orphans.
- **Historical Archive Pointer (`v0.0.0 - v0.2.23`):** Complete logs live in `docs/studio/ARCHIVE/CHANGELOG_v0.2.md` & `ARCHIVE/CHANGELOG_v0.1.md`.
