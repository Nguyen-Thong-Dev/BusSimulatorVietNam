# Sprint Board — Bus Simulator Viet Nam Studio

> **Current State:** **`v0.2.24` Build `50` (`BSVN-044` — `seg_04_tanphu_madagui` Km 03 Đèo Chuối + Terrain/Foliage/Shader/Macro-Jungle Overhaul, `22.92 km`, closing Sector 5 `seg_04 = 5.40 km`) — DONE — RELEASED 3/3 QA!** Plus `chore(studio)` Spring Cleaning & Governance Sync (`ADR-0008 Rev 6.6`: SSOT slimmed `< 9 KB` Tier-1, P2 backlog triaged `33 -> 10`, `AUDIT-V025-P2-01` fixed, `tools/README.md` indexed).
> **Next Sprint:** **`BSVN-045` (`v0.2.25` — `seg_01-seg_02` Rev 6.6 Visual, Terrain, Foliage & Shophouse Overhaul)** followed by **`BSVN-046` (`v0.2.26` — `seg_05_deo_baoloc` Đèo Bảo Lộc)** stitched flush from `n_ml_22920`.
> **Size Policy (`ADR-0007` + `ADR-0008 Rev 6.6`):** Keep this board strictly `< 14 KB` (proactive archive warning `> 30 KB`, hard `< 40 KB` CI cap). Archived releases live in `docs/studio/ARCHIVE/CHANGELOG_v0.2.md` (`v0.2.1 - v0.2.23`) and `docs/studio/ARCHIVE/CHANGELOG_v0.1.md` (`v0.0.0 - v0.1.27`).

---

## Backlog — Stage A: Real-World Vietnam Map (`v0.2.x`), Traffic/Economy (`v0.3.x`) & Market Test
| ID | Milestone | Summary | Lead Dept | Supporting Depts |
| :--- | :---: | :--- | :--- | :--- |
| `BSVN-045` | `v0.2.25` | **`seg_01 - seg_02` Rev 6.6 Visual, Terrain, Foliage & Shophouse Overhaul:** Bring `seg_01_tphcm_bxmd`, `seg_02_bienhoa_daugay` & `seg_02b_tamhiep_daugiay` (`Km 0.00 - 13.00`, preserving exact `n_ml_5200..n_ml_13000`) up to `v0.2.24` Rev 6.6 fidelity (photo-real terrain, `32/32` AO foliage, open-front VN shophouses, Belt 2-3 depth) & close all `11` items in `MAP-SEG01-02-OVERHAUL-P2` | `ld-route-designer` | `art-blender-lead`, `eng-world-traffic`, `eng-ux-av` |
| `BSVN-046..049` | `v0.2.26 - v0.2.29` | **Sequential Modular `rt01_saigon_dalat` Remaining Sectors (`seg_05` -> `seg_09`, `~32.8 km` total):** `seg_05` Đèo Bảo Lộc (`v0.2.26`, from `n_ml_22920`, closing `AUDIT-V0224-R4-P2-01`), `seg_06` TP. Bảo Lộc + Tea Hills (`v0.2.27`), `seg_07` Di Linh + Đức Trọng (`v0.2.28`), `seg_08-09` Đèo Prenn & TP. Đà Lạt (`v0.2.29`) in Mobile-Only `pack_rt01_saigon_dalat.pck` | `ld-route-designer` | `art-blender-lead`, `eng-world-traffic`, `eng-ux-av` |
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
1. **`BSVN-045` (`v0.2.25`) — `seg_01-seg_02` Rev 6.6 Visual, Terrain, Foliage & Shophouse Overhaul (#1 NEXT):** Upgrade `seg_01_tphcm_bxmd`, `seg_02_bienhoa_daugay` & `seg_02b_tamhiep_daugiay` (`Km 0.00 - 13.00`, preserving locked `n_ml_5200..n_ml_13000`) to `ADR-0008 Rev 6.6` quality and close consolidated `MAP-SEG01-02-OVERHAUL-P2` (11 items itemized in `ARCHIVE/BUG_LEDGER_v0.1_v0.2_TRIAGED.md`).
2. **`BSVN-046` (`v0.2.26`) — `seg_05_deo_baoloc` Đèo Bảo Lộc:** TT. Đạ M'ri -> Đèo Bảo Lộc stitched flush (`dy=0.000 m`) onto locked `n_ml_22920` (`[11992.345, 235.5, -16922.212]`, `yaw_rad: -0.676`), reusing `MountainPassMesher.gd`, Highland Altitude Mist & Stage-20 Mountain Pass Kit (and fixing `AUDIT-V0224-R4-P2-01` `hash21` precision before `60-100 km`).

---

## In Progress
- *(Empty — `v0.2.24` Build `50` + Studio Spring Cleaning complete; ready to dispatch `BSVN-045`.)*

---

## In QA
- *(Empty!)*

---

## Done (Current `v0.2.24` Release — Prior `v0.2.1 - v0.2.23` Archived in `ARCHIVE/CHANGELOG_v0.2.md`, `v0.0.0 - v0.1.27` in `ARCHIVE/CHANGELOG_v0.1.md`)
- **`chore(studio)` (`v0.2.24` Build `50` Studio Spring Cleaning & Governance Sync — 2026-12-31):**
  - Unified all SSOT docs, contracts (`ui_av.md`, `world_routes.md`, `dlc_store.md`), and `MAP_PRODUCTION_STANDARD.md` strictly onto `ADR-0008 Rev 6.6` (`<= 305 DC / <= 335k med / <= 360k hard Prims / <= 260 MB soft / <= 300 MB hard VRAM`).
  - Slimmed Tier-1 SSOT docs (`PROJECT_STATE.md`, `ARCHITECTURE_MAP.md`, `MAP_PRODUCTION_STANDARD.md`) strictly `< 9 KB` each; archived `v0.2.16 - v0.2.23` into `ARCHIVE/CHANGELOG_v0.2.md`, `ui_av.md` Sec 6-10 into `ARCHIVE/CONTRACT_UI_AV_v0.1.27_v0.2.14.md`, and triaged `BUG_LEDGER.md` from `33 -> 10` actionable P2s (`ARCHIVE/BUG_LEDGER_v0.1_v0.2_TRIAGED.md`, fixing `AUDIT-V025-P2-01`).
  - Created `tools/README.md` separating active reusable tools, active per-sector builders, and historical one-off builders, and reordered next priority to `BSVN-045` (`seg_01-seg_02` Rev 6.6 Overhaul) -> `BSVN-046` (`seg_05` Đèo Bảo Lộc).
- **`BSVN-044` (`v0.2.24`, iOS Build `50` / Android `versionCode 50` + Mobile-Only `pack_rt01_saigon_dalat.pck` `74.50 MB` — 2026-12-31) — DONE — RELEASED 3/3 QA (`PASS_WITH_P2` / `PASS_WITH_P2` `A/A/A/A/A/A` / `PASS`, `0` P0, `0` P1):**
  - **Sector 5 Closeout `seg_04_tanphu_madagui` Km 03 (`20.76 -> 22.92 km`, `seg_04 = 5.40 km`, total `rt01 = 22.92 km`, `14` zones, `57` POIs — Đèo Chuối Mountain Pass) + Terrain/Foliage/Shader/Macro-Jungle Overhaul:** Flush stitch onto `n_ml_20760` (`dy=0.000 m`), `36` GSV 360° captures (`9` stops, `16/16` SHA-256) + Esri `z18` + `244` footprints; new reusable `world/map/MountainPassMesher.gd` (`304 L`), `DemTerrainMesher.gd` (`500 L`, `pass_2lane` + banked cross-slope, `0` V-drain pokes), `SectorStreamer.gd` (`498 L`, alt-tracking `HorizonFarRing360`) & `SectorAssetSanitizer.gd` (`385 L`, steep-slope snap + foliage Height AO); photo-real `1024` terrain PBRs (`0` polka-dots) + `2048` dense micro-leaf rainforest atlas (`+0 MB` VRAM) + upgraded `vn_terrain_splat_4l` / `vn_terrain_splat` / `vn_foliage_mobile`; `+11` Stage-20 GLBs (`240` World VN + `7` Base Traffic + `76` PBRs `44.08 <= 48.00 MB` VRAM, `32/32` 100% foliage `COLOR_0` AO), `762` carpets & `485` ferns across Km 02-03 (all 3 Open Valley Vistas panoramic); `+161.5 m` climb (`10.13%`), `Cầu Cạn` (`52 m`), flush Escape Ramp + portal, LIVE `rest_deochuoi_summit +6h`, Highland Mist (`Y>130 m`), Zone #14 `deo_chuoi`, locked `connector_out n_ml_22920`; closed `SCEN-v0.2.14-P2-01` & `AUDIT-V0223-P2-02` (`85/85` shaders); `0/0/0/0/0/0/0/0` 5-sector poles/wires/lamps (`523` poles), `5/5` `.scn` (`seg_04.scn 5.41 MB`), Mobile-Only `.pck 74.50 MB` (`645` files, `8da59c0b...`, Base `47.22 MB GREEN`), `40/40` CI, `93/93` Guards, `41/41` Kit.
  - **Unanimous 3-Pillar Read-Only QA (R6/R4):** Pillar 1 `PASS_WITH_P2` (`7/7` gates, `645/645` `.pck` MD5 parity, `32/32` foliage AO, `15/15` Thin Facades `<= 400 L`), Pillar 2 `PASS_WITH_P2` (`A/A/A/A/A/A`, `226 DC / 328.1k <= 335k Prims / 248.3 MB < 260 MB`, `15/15` night/mist invariants, `58.8-61.6 FPS`, `0` orphans), Pillar 3 `PASS` (`6/6` no-cheat suites, `3.89 km` loaded `16.94 t` drive Madagui -> Đèo Chuối -> Escape Ramp -> `+6h` Rest -> Downhill Retarder, `8,014` physics rays, `0.000 MB` drift, `>20 km` Rebase, `0` orphans).
- **Historical Archive Pointer (`v0.0.0 - v0.2.23`):** Complete logs for `v0.2.1 - v0.2.23` live in `docs/studio/ARCHIVE/CHANGELOG_v0.2.md`; `v0.0.0 - v0.1.27` live in `docs/studio/ARCHIVE/CHANGELOG_v0.1.md`.
