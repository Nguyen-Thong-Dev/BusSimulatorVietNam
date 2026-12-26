# Segment Blueprint #01-Pro — `seg_01_tphcm_bxmd` (Gold Living City Vertical Slice — `ADR-0008 Rev 2`)

> **Status:** Ready for **Founder Gate 1B Approval** (`v0.2.0` Gold City Edition).
> **Real Data Sources (Stored strictly in gitignored `_staging/geo/` — 0 bytes in `assets/`):**
> - **Esri World Imagery Satellite Tiles:** Zoom-16 full corridor (`80/80` tiles, `2400x1874`) + 4 Zoom-17 district close-ups (`84/84` tiles, `1044x797` each).
> - **OSM Overpass Full Urban Extraction (`23,729` nodes, `3,551` ways, `154` POI nodes):** `385` real building footprints (`258` residential, `76` industrial, `35` commercial, `16` high-rise towers), `177` landuse/forest polygons, `259` branching side-roads/service lanes, `39` Metro Line 1 rail/viaduct ways + `3` Metro stations (`Ga Ben xe Suoi Tien`), `1` pedestrian overpass, `34` traffic signals, `40` bus stops.
> - **AWS Terrarium 30m DEM:** `30` zoom-14 tiles (`0.000 mm` stitched terrain + parabolic `Cau Song Dong Nai` arch).

---

## 1. Real Satellite + OSM Corridor Diagnosis (`4.55 km` 1:1)

| Chainage (`s_m`) | Real District (Satellite + OSM Verified) | West / Left Flank (`lat < 0`) | East / Right Flank (`lat > 0`) | Real Satellite Land-Cover |
| :--- | :--- | :--- | :--- | :--- |
| `0 - 650 m` | **Z1: Ben xe Mien Dong Moi & Ga Metro Suoi Tien** | Dense wall-to-wall residential city grid (`KDC 710`, 6+ rows) + `38 m` high-rise skyline (`Bcons Mien Dong`, `Bcons Suoi Tien`, `The East Gate`) + branching `Duong 400` / `Hoang Huu Nam` | **Ben xe Mien Dong Moi** apron w/ parked touring coaches + **Ga Ben xe Suoi Tien** & **Metro Line 1** elevated concrete viaduct curving into `Depot Long Binh` | `16.5%` urban / `83.5%` park & buffer canopy |
| `650 - 2,200 m` | **Z2: Xa Lo Ha Noi, KCN Binh An & CV Van Hoa Dan Toc** | Industrial depots (`Depot Nam Hoa II`, `KCN Det may Binh An`), dense commercial shophouses + **`VN-Oil Binh An`** (`s=1,505 m`), branching cross-streets w/ traffic signals & bus shelters | Continuous **lush dark-green tropical forest hill** (`Cong vien Lich su - Van hoa Dan toc`) + dense residential street rows near `s=650..900 m` & `s=1,900..2,200 m` | `13-22%` urban / `78-87%` deep emerald forest |
| `2,200 - 3,500 m` | **Z3: Nga Ba Tan Van & Cang Can ICD Tan Van** | Dense Binh Thang wall-to-wall urban rows, `Chung Cu Samsora` (`38 m` 3-tower skyline at `s=3,300 m`), branching `Tan Van` arterial + industrial factories | Wall-to-wall Tan Van shophouses -> massive **`Cang Can ICD Tan Van / G-Fortune`** colorful container stacks, logistics warehouses & river barges along deep olive-green **Song Dong Nai** | `40-42%` dense urban/ICD / `58%` river canopy |
| `3,500 - 4,550 m` | **Z4: Cau Song Dong Nai (`453 m`) & Bo Dong / Bien Hoa** | `Cau Song Dong Nai` -> deep olive-green river + riverside palm treeline -> `Bo Dong` QL1A gateway, `KCN Bien Hoa 1` commercial/industrial blocks & Bien Hoa skyline | **`Cang Dong Nai`** riverside container terminal & large blue/solar warehouses + **ultra-dense TP. Bien Hoa urban city grid** (`10+` deep shophouse streets) & frontier turnaround | `33-41%` dense city/port / `56-65%` river & palms |

---

## 2. 3-Ring Living City Architecture & New Assets (`ADR-0008 Rev 2`)

### Ring 1 (`0 - 30 m` — Wall-to-Wall Street Frontage & Vietnamese Street Life)
- **Merged Contiguous Shophouse Rows (`kit_vn_shophouse_row_a/b.glb`):** `4-5` joined Vietnamese `nha ong` units (`24-28 m` wide, shared `vn_buildings_atlas_*` — `+0 B` extra VRAM!) with corrugated awnings, balconies, roller shutters, and concrete perimeter walls eliminating empty dirt gaps between buildings.
- **Metro Line 1 & Pedestrian Overpass (`hero_metro_suoi_tien.glb`, `hero_pedestrian_overpass.glb`):** Authentic elevated concrete box-girder viaduct & white curved-roof **Ga Ben xe Suoi Tien** right beside `Ben xe Mien Dong Moi`, plus modern curved-steel-arch pedestrian bridge (`>= 5.8 m` clearance) spanning `Xa Lo Ha Noi`.
- **Real OSM Side-Streets (`80 - 150 m` Sightline Depth):** Add `8-10` real OSM branching cross-streets (`Hoang Huu Nam`, `Duong 400`, `Duong so 1/13/15`, `Tan Van`, `Bo Dong QL51/Bien Hoa` spurs) paved with asphalt, zebra crosswalks, traffic-light gantries (`prop_vn_traffic_light.glb`), and lined with shophouses on both sides before closing naturally with roadwork barriers at sightline depth.
- **Boulevard Street Life:** Planted green median strips + twin high-mast boulevard streetlamps (`prop_vn_median_lamp.glb`), bus shelters (`prop_vn_bus_shelter.glb`), roadside billboards (`prop_vn_billboard.glb`), and static low-poly parked coaches/cars/motorbikes (`prop_vn_parked_coach.glb` in BXMD bays, `prop_vn_parked_car_bike.glb` along shopfronts — zero physics cost!).

### Ring 2 (`30 - 160 m` — Baked OSM + Satellite-Validated Urban/Industrial Depth via `world/map/CityBlockMesher.gd`)
- New domain module **`world/map/CityBlockMesher.gd`** (`<= 450` L) consuming `city_blocks` in `seg_01_tphcm_bxmd.json`:
  - Extrudes all real OSM `building=*` footprints + satellite-validated block fill inside `KDC 710`, `Binh An`, `Tan Van`, `Cang ICD` (colorful multi-stack shipping containers!), `KCN Bien Hoa 1`, and `TP. Bien Hoa` (`~650-950` buildings & container stacks total!).
  - Merges each `350 m` corridor chunk into **1 single static `ArrayMesh` (`1` DC/chunk, `SHADOW_CASTING_SETTING_OFF`, `vis_range = 420 m`)** UV-mapped directly onto the existing `vn_buildings_atlas_*` + `vn_concrete_arch_*` textures (`+0 B` new texture VRAM!).
  - **Urban Concrete Landuse Splat:** `DemTerrainMesher.gd` reads `landuse_zones` so terrain under all `urban`/`industrial` districts automatically splats clean paved urban concrete (`COLOR.a`) instead of rural dirt!

### Ring 3 (`160 - 1,400 m` — High-Rise Skyline & Continuous Treeline Curtains)
- **High-Rise Apartment Skyline (`CityBlockMesher` skyline chunks, `vis_range = 1,250 m`):** Real `10-16` story towers at exact OSM coordinates (`Bcons Mien Dong`, `Bcons Suoi Tien`, `The East Gate`, `Chung Cu Samsora`, plus Bien Hoa gateway cluster) with emissive lit windows at night!
- **Continuous Tropical Treeline Curtains (`world/map/CityBlockMesher.gd` + `vn_treeline_curtain_rgba.png` `512x256` `alphaMode=MASK`):** Multi-layered crossed forest/palm curtain ribbons (`~40` tris per `150 m`) wrapping `Cong vien Lich su - Van hoa Dan toc`, both banks of `Song Dong Nai`, and distant corridor flanks — zero naked horizon dirt!

### Atmosphere & Color Grading (`BUG-V020-R2-P2-01` & `P2-02` Closed)
- **`shaders/vn_river_water.gdshader`:** Recalibrated to real satellite-sampled Song Dong Nai deep alluvial olive-emerald (`rgb(0.14, 0.21, 0.13)`) with controlled sky Fresnel (zero milky cyan washout).
- **`shaders/vn_terrain_splat_4l.gdshader`:** Upgraded tropical grass channel to rich emerald green + clean concrete urban lot channel (`COLOR.a`) driven by OSM `landuse_zones`.
- **`world/env/EnvSkyPresets.gd`:** Balanced subtle atmospheric depth haze (`400 - 1,400 m`) blending distant skylines & treelines naturally like ToE3/ETS2.

---

## 3. Mobile Budget Verification (`v0.2.0` Gold City Edition)

| Budget Metric | Studio Hard Cap | Current `v0.2.0` | Gold City Edition Target | Margin |
| :--- | :---: | :---: | :---: | :---: |
| **Live Vulkan Draw Calls** | `< 350` DC | `89 - 162` DC | **`155 - 235` DC** | **`> 115` DC** |
| **Live Vulkan 1P Prims** | `<= 280,000` | `136.6k - 250.0k` | **`210k - 268k`** (Ring 2/3 `SHADOW_OFF` + chunked) | **`> 12k` Prims** |
| **Direct 720p VRAM** | `<= 210.0 MB` | `185.2 - 198.6 MB` | **`190 - 204 MB`** (`+0.9 MB` max new PoT textures) | **`> 6 MB`** |
| **Mobile `assets/` Size** | `< 150 MB` (`GREEN < 100`) | `35.35 MB` (`est 60.35`) | **`~37.5 - 39.0 MB`** (`est ~63-64 MB` **GREEN**) | **`> 85 MB`** |
| **Orphan / Memory Leaks** | `0` | `0` | **`0`** | **Exact** |
