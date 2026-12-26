# Segment Blueprint #01-Rev3 — Hyper-Real Street-View Living City (`seg_01_tphcm_bxmd`, `v0.2.0`)

> **Governance:** `ADR-0008 Rev 3` | **Status:** APPROVED UNDER FOUNDER `/goal` (Merged into `v0.2.0`)
> **Real-World Sources Combined:** Real Street-Level & Aerial Photography (`_staging/geo/streetview/sv_ref_01..12.png`, `0 B` in `assets/`), Esri World Imagery (`80` z16 + `84` z17 tiles in `_staging/geo/satellite/`), Full OSM Overpass (`385` buildings, `259` side-roads, `177` landuse, `39` Metro Line 1 ways, `34` signals, `40` bus stops), AWS Terrarium 30m DEM.

---

## 1. Real Street-View Visual Findings Applied (`>= 70%` Corridor Fidelity)
1. **Ben xe Mien Dong Moi (`sv_ref_01, 03, 05, 07, 10`):**
   - Pure-white airport-style main terminal building with full-height gridded glass curtain wall, bold royal-blue `BEN XE MIEN DONG Moi` roof fascia lettering, roof skylight waffle grid, slim glass entrance canopy, landscaped green median islands with trimmed trees & red-gold ornamental shrubs right in front of the apron, covered steel-pillar passenger boarding bays (`CUA 1..CUA 8`) with herringbone bay lines (`vach xuong ca`), steel entry/exit portal gate arch (`hero_bxmd_gate.glb`, `>= 6.2 m` clear height x `>= 14.0 m` clear width), and full concrete-base + dark-blue steel picket perimeter fence (`bxmd_fence`) wrapping the compound!
2. **Ga Suoi Tien & Xa Lo Ha Noi (`sv_ref_06, 11`):**
   - Dense continuous leafy shade tree avenues framing BOTH sides of the boulevard + center median, concrete lane dividers with double white edge lines, overhead curved pedestrian overpass connecting from Ga Suoi Tien across Xa Lo Ha Noi, dense multi-colored sea of packed Vietnamese townhouses (`red terracotta`, `blue tin`, `silver tin`, `yellow/mint/cream/white` facades, awnings, vertical shop signs, stainless rooftop water tanks) on the West side, and massive blue-white arched industrial factories on the East side.
3. **Open-Median Crosswalks & Live Countdown Traffic Lights (`QCVN 41:2019`):**
   - Concrete Jersey median breaks cleanly (`+-10.0 m`, tapered yellow-black QCVN end-caps, zero barrier collision inside intersection) at every crosswalk and signalized junction so zebra stripes, stop lines, directional lane arrows, and yellow hatched box junctions span unobstructed across the road.
   - Cantilevered traffic lights (`prop_vn_traffic_light.glb`) run real cycling `GREEN 25s -> YELLOW 3s -> RED 22s` lenses + glowing 2-digit 7-segment LED countdown digits (`25..01`) via zero-SubViewport `shaders/vn_traffic_countdown.gdshader` with staggered per-intersection phase offsets (`INSTANCE_CUSTOM.r`).
4. **Connected Interlinked Side-Road Loops & Roadside Bus Repair Garage (`Gara O To Binh An`):**
   - **West Connected Loop (`sr_kdc710_w` <-> `sr_loop_gara_collector_w` <-> `sr_binh_an_ind_w`):** `~640 m` drivable parallel street behind Xa Lo Ha Noi connecting two mainline junctions cleanly back to Xa Lo Ha Noi, hosting bespoke drive-through **`hero_vn_repair_garage.glb`** (`GARA O TO TAN VAN - SUA CHUA XE KHACH`, `9.2 m` wide x `5.8 m` tall clear bay) + live **`RepairBayTrigger`** (`100%` coach repair in-world!).
   - **East Connected Loop (`sr_binh_thang_e` <-> `sr_loop_tanvan_icd_e` <-> `sr_tan_van_icd_e`):** Drivable industrial collector loop passing factories, compound walls, and the `165`-stack ICD Tan Van container yard before rejoining Xa Lo Ha Noi ahead of Cau Dong Nai.
   - **East-Bank Bien Hoa Loop (`sr_bien_hoa_e` <-> `sr_loop_bien_hoa_e`):** Urban collector street looping back to the East-bank turnaround / highway return.
   - Remaining outer sector-edge stubs keep verified 3-barrier VN roadwork walls (`SCEN-v0.2.0-P1-07`).
5. **Continuous VN Utility Poles & Overhead Power/Telecom Wire Bundles (`sv_ref_09`):**
   - Centrifugal concrete poles upgraded with double cross-arms, insulators, and rolled black telecom fiber coils, connected pole-to-pole along the entire urban corridor & side-road loops by 3 sagging medium-voltage wires + 1 thick black sagging telecom cable bundle (`StreetDetailMesher.gd`, `250 m` 2D tiles, `SHADOW_CASTING_SETTING_OFF`).
6. **Dense Layered Streetscape & Building Diversity:**
   - `6` distinct Ring 1 building kits (`shophouse_row_a/b/c`, `corner_building`, `factory_compound`, `apartment_midrise`) + `4` individual shophouses + per-instance MultiMesh facade tinting + `prop_vn_sidewalk_life` clusters (umbrellas, tables, utility cabinets, bollards, street signs) + industrial/residential perimeter compound walls framing yards logically behind widened `3.2 m` sidewalks!

---

## 2. Mobile Budget Envelope (Strictly Enforced)
- **Live Forward Mobile Vulkan Draw Calls:** `< 350` (target `175 - 245`)
- **Live 1P Primitives:** `<= 280,000` (`0` frame breaches across full live drive!)
- **Direct `1280x720` VRAM:** `<= 210.0 MB` (`0.00 MB` scene-loop drift, `0` leaks)
- **World VN Asset Kit (`assets/world_vn/`):** `30` GLBs + `19` Square PoT textures (`<= 5.50 MB` disk, `<= 10.50 MB` VRAM)
- **Base Mobile Size:** Strictly **GREEN (`< 100 MB`)** (`~40-44 MB` exported `assets/` = `est_base ~ 65-69 MB GREEN`).
