# ADR-0008 Historical Revisions Archive (Rev 1 through Rev 4)

> **Archived Context (`ADR-0007`):** Preserves the complete historical evolution of `ADR-0008` (Revisions 1, 2, 3, and 4 from `v0.2.0` and initial `v0.2.1` clean-slate rebuild) moved out of `docs/studio/DECISIONS/0008-real-world-vietnam-map-architecture.md` during `v0.2.6` (`ADR-0008 Rev 6.0`) to keep active ADR docs compact (`< 40 KB`). Active normative standards live in `docs/studio/DECISIONS/0008-real-world-vietnam-map-architecture.md` (`Rev 5 -> Rev 6.0`) and `docs/studio/MAP_PRODUCTION_STANDARD.md`.

---

## Revision 1 Summary (2026-12-25 — Initial 9-Pillar Real-World Vietnam Map Architecture)
- Established the `v0.2.x` roadmap pivot to flagship real-world corridor `rt01_saigon_dalat` (`~32.8 km` across 9 modular sectors: `Ben xe Mien Dong Moi` -> `Xa Lo Ha Noi` -> `Cau Song Dong Nai` -> `CT01` -> `QL20` -> `Deo Bao Loc` -> `Deo Prenn` -> `Ben xe Lien Tinh Da Lat`) while keeping `rt00_test_corridor` offline in Base and deferring Traffic AI / VND Economy to `v0.3.0+`.
- Established Hybrid Variable Scale (1:1 cities/terminals/bridges/BOT/fuel, 1:1–1:2 DEM mountain passes, smooth inter-town compression), Hybrid Road Graph (`world/map/`), real OSM Overpass + AWS Terrarium 30m DEM ingestion (`tools/map_pipeline/fetch_real_geo.py`), 5-layer mobile landscape (road/curbs, near+far DEM terrain, rivers/bridges, batched VN buildings/heroes, 3-biome `alphaMode=MASK` foliage), Async 3-Sector streaming (`prev + current + next`, `> 8 km` floating-origin precision), lightweight field POI triggers (`world/interact/`: `FuelPadTrigger`, `RepairBayTrigger`, `RestBayTrigger`, `BotLaneTrigger`, `TurnaroundZone`), and 2 Founder visual gates per segment.

## Revision 2 Summary (2026-12-26 — 3-Ring Living City & Satellite Scouting)
- Added Esri World Imagery satellite scouting strictly into gitignored `_staging/geo/satellite/` (`0 B` in `assets/` per `ADR-0006`) alongside full OSM urban vector extraction (`building=*`, `landuse=*`, `natural=*`, `railway=*`, `traffic_signals`, `bus_stop`).
- Introduced 3-Ring urban depth, authentic `seg_01` urban landmarks (Metro Line 1 viaduct, Ga Suoi Tien, ICD Tan Van, Bien Hoa skyline), and alluvial Dong Nai water + tropical emerald terrain grading.

## Revision 3 Summary (2026-12-26 — Street-View Reference, Countdown Traffic Lights & Connected Loops)
- Mandated real street-level photography in `_staging/geo/streetview/` (`>= 70%` fidelity).
- Shipped zero-SubViewport animated QCVN countdown traffic lights (`shaders/vn_traffic_countdown.gdshader`: `GREEN 25s -> YELLOW 3s -> RED 22s` + 2-digit 7-seg LED), open-median crosswalk intersections (`+-10 m` breaks), connected drivable side-road loops with drive-through `RepairBayTrigger`, and continuous sagging pole-to-pole overhead power/telecom wires (`StreetDetailMesher.gd`).

## Revision 4 Summary (2026-12-26 — Clean-Slate Per-Km Photorealistic Street-View Rebuild)
- Following Founder real-iPhone SideStore test of `v0.2.0` Build `25`, banned stretched 6-face procedural `CityBlockMesher` retro cubes (`city_blocks: []`) and flat cardboard `treeline_curtains: []` as well as Pillow-drawn flat cartoon building facades.
- Mandated 1-km incremental Street-View reconstruction with true 3D Blender 5.3 architectural depth + photorealistic PBR sheets (`Nano Banana` 1-at-a-time + `Poly Haven CC0`, `compress/mode=2` VRAM compression) and **QCVN 41:2019 traffic lights strictly BEFORE (`TRUOC`) intersections**.
- Superseded on `seg_02+` asset-count & scouting scope by **Revision 5 -> Revision 6.0** (Fishbone Survey + `z18`/`z19` Orthophoto + Multi-Source Footprints + TOE3 70–80% Reuse + Spherical-Normal Foliage + Mobile-Only `.pck` DLC).
