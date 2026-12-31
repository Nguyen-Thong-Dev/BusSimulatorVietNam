# Real-World Vietnam Map Production Standard (`v0.2.x` — `ADR-0008 Rev 6.6` FINAL LOCK)

> **Tier-1 Map SSOT (`< 9 KB`):** Read with `.agents/plugins/bsvn-studio/skills/vietnam-map-production/SKILL.md` before any map task. Canonical standard: **`ADR-0008 Rev 6.6`** (`GameConstants.MAP_STANDARD_REV = "6.6"`). Numeric caps live in `core/GameConstants.gd`.

---

## 1. Locked Real-World Map Standard (`ADR-0008 Rev 6.6`)

1. **Stage A Geo + Fishbone + Vertical Profile Lock (Hard-Gated):**
   - Run `fetch_real_geo.py` (`schema_version: 2`, `±180 m` OSM side-roads, fused footprints, `max_join_dy_m = 0.000 m`) & `fetch_city_satellite_osm.py` (Esri `z18`/`z19` + `metric_*.png`) in `_staging/geo/` (`0 B` in `assets/`).
   - Archive **`>= 25-30+` Street View photos/km (`>= 800x500 px`, `8-12` stops, Left/Right `>= 8`, opp `>= 4`, Fishbone `side_road >= 2` or note `>= 20` chars)** via `scouting_v6/archive_streetview.py`; author `docs/studio/blueprints/<seg>_<km>_streetview_blueprint.md` (`>= 3 KB`) + `survey_evidence` (`>= 8` unique SHA-256).
2. **ZERO Retro Boxes & PBR Provenance (CI):** `"city_blocks": []`, `"treeline_curtains": []`; PBRs strictly from `Nano Banana` (1 subagent at a time) + `Poly Haven CC0`.
3. **3-Belt (`~165 m`), Belt-1 Shadows, Riverbanks, 3D Verticality & Auto-Clamped Horizon:**
   - **Belt 1 (`0-45 m`, Shadows ON `medium`/`high`):** Contiguous `20-24 m` open-front VN shophouses + street props, `0` identical un-tinted neighbors, drive-through POIs (`bsvn_belt_tier == 1` shadow ON, `>= 2` OFF). `UrbanGroundLotMesher` `COLOR.a` grime + `BuildingPlinthMesher` AO; `RoadGraph.is_point_on_flat_terrace()` exempts drivable flat terraces.
   - **Riverbanks & Verticality:** Explicit `bank_style` (`RiverbankRevetmentBuilder` + `>= 4` reeds/hyacinth + shoreline water reflection); snap Belt 2 (`40-95 m`) to footprints, `fill_belt23_sightlines` (`>= 35/km` + `>= max(6, int(km*5))` `landuse_zones`), `>= 4` 3D verticality clusters/sector (`110-340 m`, `VIS 750-900 m`), outer DEM berms `|lat| >= 115 m`, `build_open_lot_horizon_breakers`; `Horizon25DBackdrop` auto-clamps `haze [0.65..0.90]`, pushes ribbons `>= 650 m`, uses forest-only `HorizonFarRing360` on rural/lake/pass sectors, and `SectorStreamer` altitude-tracks `FarRing360` (`Y > 75 m`).
4. **Anti-Crumpled PBR Normals & Smooth LOD0 Vehicles:**
   - Bilateral wall normals (`mean_slope <= 0.08`, ban raw `strength > 1.0`), `UV2`-gated `vn_detail_micro_normal <= 0.05`, `compress/high_quality=true` on ALL `*_normal.png.import`, anti-stretch UVs (`>= 7 m` walls); `SectorAssetSanitizer` auto-clamps wall `normal_scale <= 0.45` (stone/bark `<= 0.65`) & `vcol=false` on tires/glass/chrome/lights/plates.
   - `7` shared Base `v0.3.0`-ready traffic GLBs (`assets/models/traffic/`, smooth curved LOD0 `2,800-7,200` tris, shared `1024` Auto Atlas, `Body`+`Wheel_*`, `-Z`, `generate_lods=true`, parked `vis_range 120/200/380 m`); DLC machinery/barges `>= 1,200` tris.
5. **70-80% Kit Reuse, Rev 6.6 Shaders, Auto-Snap, Pole-Wires, Lamps & Mountain Pass Engine:**
   - Pool: `244` World VN + `7` Base Traffic + `76` PBRs (`<= 48 MB` VRAM / `<= 48 MB` disk). Buildings bake Vertex AO (`span >= 0.08`, `min_luma <= 0.82`), Bevel+Weighted Normals, recessed windows, albedo `<= 0.85`, auto-bound `vn_arch_weathered_mobile` + `vn_parallax_interior` (`bsvn_world_origin_offset`). All `32/32` alpha-scissor foliage GLBs bake `COLOR_0` AO + bind `vn_foliage_mobile.gdshader` (`2048` micro-leaf atlas, `generate_lods=false`).
   - `SectorAssetSanitizer` snaps trees/forests/poles/lamps/signs to `flat_terrace`/DEM (`2.2/3.2 m` slope cap); `StreetDetailMesher` snaps `pole_span`; `[LAMP_ARM_ORIENTATION]` enforces `dot > 0.70`; `MountainPassMesher` (`pass_2lane`) builds Taluy Âm/Dương + rumbles w/ bank-aware `DemTerrainMesher` & Highland Mist (`Y > 130 m`). Check `project.godot` version after `--import`/`--editor`.
6. **Neutrality, QCVN Lights & Canonical Rev 6.6 Vulkan Budgets (`core/GameConstants.gd`):**
   - ZERO political/religious/flags/real brands; QCVN lights BEFORE intersections (`arm_dot/led_dot >= 0.999`); `SSAO/SSIL/SDFGI/VolFog=false`, `2K` `.exr` HDRIs, Aniso `8x`, 3D LUT, PSSM `100 m` / `blur 0.95`.
   - **Budgets:** `<= 305 DC / <= 335k med (360k hard) / <= 260 MB soft (300 MB hard)` (`high <= 400 DC / <= 360k / 2048 sh`), `0` self-cull, `0` leaks, 5-state night invariants, Mobile-Only `.pck`, Base `< 100 MB GREEN`, `Main.gd <= 400 L`.

---

## 2. Live Progress Roll-Up & Exact `connector_out` Handoff Table (`rt01_saigon_dalat`)

> **LOCKED COORDINATES:** Prior `v0.2.0-v0.2.13` km logs live in `docs/studio/ARCHIVE/MAP_PROGRESS_v0.2.0_v0.2.13.md`. NEVER alter any locked `connector_out` coordinate below.

| Sector / Release | Range | Landmarks & State | Status | Exact `connector_out` Handoff (Locked) |
| :---: | :---: | :--- | :---: | :--- |
| **`seg_01` (`v0.2.1-6`)** | `0.00-5.20 km` | `BX Mien Dong Moi -> XLHN -> Cau Dong Nai (453m) -> KCN Bien Hoa`; `7` POIs | DONE | `n_ml_5200` (`ml_ql1a_kcn_bienhoa`, `s=5200.0`, `[3762.94, 9.2, -3189.51]`, `yaw=-0.8116`) |
| **`seg_02` (`v0.2.7-10`)** | `5.20-8.00 km` | `QL.1A KCN Bien Hoa -> Nga Tu Bon Nuoc`; Bevel/AO, `>8 km` Rebase, 3D LUT | DONE | `n_ml_8000` (`ml_ql1a_bh_km02`, `s=8000.0`, `[5611.784, 16.2, -5244.295]`, `yaw=-0.2117`, `express_6lane`) |
| **`seg_02b` (`v0.2.11-15`)** | `8.00-13.00 km` | `BX Dong Nai -> Tam Hiep -> Amata -> BOT Trang Bom (45k) -> Dau Giay`; Belt-1 sh, bilateral normals, `7` Base Traffic GLBs, `Main.gd <= 400 L` | DONE | `n_ml_9650` (`[5892.731, 14.6, -6870.078]`, `yaw=-0.1507`); `n_ml_11250` (`[6801.66, 27.0, -8142.425]`, `yaw=-0.8689`); **`n_ml_13000`** (`ml_ql20_km05_north`, `s=13000.0`, **`[7840.203, 39.0, -8986.945]`**, `tangent: [-0.2425, 0.0, -0.9701]`, **`yaw_rad: 0.245`**, `express_6lane`, `22.6 m`) |
| **`seg_03` (`v0.2.16-20`)** | `13.00-17.52 km` | `QL.20` Kiệm Tân (Fuel) -> Cầu La Ngà 310m + Làng Bè (Rest) -> Đá Ba Chồng (`vn_granite_triplanar`) + TT. Định Quán (Repair); `vn_foliage_mobile` + `SectorAssetSanitizer` | DONE | `n_ml_14380` (`[7749.188, 59.0, -10354.232]`, `yaw=0.1`); `n_ml_15900` (`ml_ql20_s03_langa_north`, `s=15900.0`, `[8181.071, 54.0, -11799.301]`, `yaw_rad: -0.22`, `ql20_2lane`, `13.0 m`); **`n_ml_17520`** (`ml_ql20_s03_dinhquan_north`, `s=17520.0`, **`[8800.391, 63.8, -13290.694]`**, `tangent: [0.4439, 0.0, -0.8961]`, **`yaw_rad: -0.46`**, `ql20_2lane`, `13.0 m`) |
| **`seg_04` Km 01-02 (`v0.2.21-23`)** | `17.52-20.76 km` | TT. Tân Phú & Mađaguôi Stage-19B town overhaul, `187/187` lamps fixed, LIVE Fuel+Rest, `v0.2.23` 6-Pillar Rev 6.6 Overhaul | DONE | **`n_ml_19100`** (`ml_ql20_s04_tanphu_north`, `s=19100.0`, **`[9701.636, 68.5, -14578.556]`**, `tangent: [0.6853, 0.0, -0.7283]`, **`yaw_rad: -0.755`**, `ql20_2lane`, `13.0 m`); `n_ml_20760` (`ml_ql20_s04_madagui_hub`, `s=20760.0`, `[10932.836, 78.5, -15672.803]`, `yaw_rad: -1.025`, `ql20_2lane`, `13.0 m`) |
| **`seg_04` Km 03 (`v0.2.24` B50)** | `20.76-22.92 km` | Đèo Chuối (`+161.5 m`, `10.13%`), `MountainPassMesher`, `1024` photo terrain + `2048` foliage + `32/32` AO, `762` carpets, `Cầu Cạn`, Escape Ramp, LIVE Rest, Mist, `.pck 74.50 MB` (`226 DC / 328.1k / 248.3 MB`) | DONE | **`n_ml_22920`** (`ml_ql20_s04_deochuoi_exit`, `s=22920.0`, **`[11992.345, 235.5, -16922.212]`**, `tangent: [0.6257, 0.0, -0.7801]`, **`yaw_rad: -0.676`**, `ql20_2lane`, `13.0 m`) |
| **`BSVN-045` (`v0.2.25` B51)** | `0.00-13.00 km` | **`seg_01 - seg_02b` Rev 6.6 Overhaul:** `+4` Stage-21 Urban/KCN GLBs (`244`), `13` upgraded GLBs, dense foliage/LU (`116/72/124`), float32 `hash21`, `aerial_elev`, soffit/abutment, `.pck 76.53 MB` (`653` files, `275 DC / 328.5k / 247.6 MB`) | **DONE** | Preserves locked `n_ml_5200..n_ml_13000` (`err=0.000 m`, 3/3 QA PASS) |
| **`BSVN-046` (`v0.2.26`)** | `22.92+ km` | `seg_05_deo_baoloc`: TT. Đạ M'ri -> Đèo Bảo Lộc (`MountainPassMesher`, Mist & Stage-20 Kit) | QUEUED | Stitch flush (`dy=0.000 m`) onto **`n_ml_22920`** (`[11992.345, 235.5, -16922.212]`, `yaw_rad: -0.676`) |

---

## 3. Shared World Kit & Engine Inventory (`tools/README.md` for Full Index)
- **Pipeline:** `fetch_real_geo.py`, `fetch_city_satellite_osm.py`, `scouting_v6/*`, `corridor_kit/*`, `v0218_pole_wire_overhaul.py`, `toe3_kit_utils.py`, `glb_common.py`, `verify_world_vn_assets.py`, `configure_godot_imports.py`, `build_dlc_packs.py`, `build_rt01_dlc_pck.gd`, `bake_route_cache.gd`.
- **Map Engine (`world/map/`, `21` modules `<= 500 L`):** `RoadGraph`, `DemTerrainMesher`, `RoadJunctionMesher`, `MountainPassMesher`, `RiverBridgeBuilder`, `RiverbankRevetmentBuilder`, `UnderpassBuilder`, `UrbanGroundLotMesher`, `BuildingPlinthMesher`, `Horizon25DBackdrop`, `CityBlockMesher`, `StreetDetailMesher`, `SectorAssetCatalog`, `SectorAssetSanitizer`, `SectorShaderBinder`, `SectorAssetBatcher`, `RoadsideVergeScatter`, `SectorStaticMerger`, `SectorLampPoolBuilder`, `SectorBuilder`, `SectorStreamer`.
