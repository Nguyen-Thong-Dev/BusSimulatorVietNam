---
name: vietnam-map-production
description: >-
  Authoritative step-by-step SOP for building real-world Vietnamese highways,
  cities, mountain passes, landmarks, interactive Fuel/Repair/BOT POIs, bilateral
  PBR normals, smooth LOD0 vehicles/machinery/vessels, engine-enforced foliage/
  ground-snap/pole-wires, macro jungle cover, and 3-Belt 165m TOE3 scenery 1 km
  at a time in Bus Simulator Viet Nam (ADR-0008 Rev 6.6). Use whenever designing,
  scouting, modeling, assembling, baking, or auditing any km/sector of v0.2.x maps.
---

# Vietnam Real-World Map Production SOP (`ADR-0008 Rev 6.6` — Founder-Locked Standard)

Follow this exact procedure for **every `1.0 km` stage** of `rt01_saigon_dalat` (`seg_02` -> `seg_09`) and future real-world Vietnam routes. **Single Sources of Truth:** defer ALL numeric Forward Mobile Draw Call, Primitives, VRAM, shadow, normal-slope, and polycount ceilings to **`core/GameConstants.gd`** (`MAP_STANDARD_REV`), check **`docs/studio/MAP_PRODUCTION_STANDARD.md`** for exact `connector_out` handoff coordinates, and read live World VN GLB / PBR / VRAM / foliage AO / `.pck` / `_staging/` telemetry injected by **`session_start.py`** (and verified by **`verify_world_vn_assets.py`**).

## 0. Fast-Boot Context Read (MANDATORY Before Starting Any Km)
1. Read `docs/studio/MAP_PRODUCTION_STANDARD.md` — check **Live Progress Roll-Up & Exact `connector_out` Handoff Table** (`s_m`, `pos`, `tangent`, `yaw_rad`, `profile`, `width_m`) and review live shared asset catalog telemetry injected by `session_start.py` (World VN GLBs, Base smooth LOD0 Traffic GLBs, PBR count & VRAM vs cap, foliage AO ratio).
2. Read `core/GameConstants.gd` (numeric ceilings), `docs/studio/PROJECT_STATE.md`, and `docs/studio/DECISIONS/0008-real-world-vietnam-map-architecture.md`.
3. Run `python -B tools/ci/static_audit.py` to confirm `GREEN < 100 MB` Base mobile size and `0` errors.

## 1. Non-Negotiable Visual, Mountain-Pass, Engine-Enforced & Budget Invariants (`ADR-0008 Rev 6.6`)
- **ZERO Retro Boxes & ZERO Cartoon Facades (CI):** `"city_blocks": []` and `"treeline_curtains": []`. Base PBRs come strictly from `Nano Banana` (1 subagent at a time) + `Poly Haven CC0` (`_staging/world_vn_pbr_src/` — `0 B` in `assets/`).
- **3-Belt Deep Corridor (`~165 m`), Belt-1 Shadows, Riverbanks, 3D Verticality & Horizon:**
  - **Belt 1 (`0-45 m`, Live Shadows ON on `medium` & `high`):** Pair contiguous 20-24 m shophouse rows (`kit_vn_shophouse_row_*`) with VN street chaos props, live POIs, fences, bus stops, poles & wires (`bsvn_belt_tier == 1` shadow ON, `>= 2` OFF). ZERO identical un-tinted adjacent building GLBs.
  - **Weathered `paved_lots` & Contact AO (`+0 DC`):** `UrbanGroundLotMesher.gd` encodes `COLOR.a = 0.15` edge grime; `BuildingPlinthMesher.gd` emits Contact AO collars without blocking drive-through POIs.
  - **3-Layer Riverbanks (`[REV63_RIVERBANK]` CI):** Every `river_polygons` entry sets `bank_style` (`mossy_rip_rap|concrete_seawall|none`) -> `RiverbankRevetmentBuilder.gd` embankments + `>= 4` reeds/hyacinth + shoreline water reflection in `vn_river_water.gdshader`.
  - **Belt 2-3 Depth, Verticality (`[REV63_VERTICALITY]` CI) & Soft Horizon:** Snap Belt 2 (`40-95 m`) to footprints, run `corridor_kit.fill_belt23_sightlines` (`>= 35/km` + `>= max(6, int(km*5))` `landuse_zones`), place `>= 4` 3D verticality clusters/sector (`110-340 m`, `VIS 750-900 m`, `SHADOW_OFF`), lift outer DEM berms `+4..12 m` strictly outside `|lat| >= 115 m`, and call `build_open_lot_horizon_breakers()`. `Horizon25DBackdrop.gd` auto-clamps `haze_factor [0.65..0.90]`, pushes explicit ribbons `>= 650 m`, and uses altitude-tracking forest-only `HorizonFarRing360` (`SectorStreamer.gd`, `far_ring_band: "forest"`) on rural/lake/mountain-pass sectors.
- **Mountain-Pass Standard (`ADR-0008 Rev 6.6` — Deo Chuoi, Deo Bao Loc & Highland Passes):**
  - **Asymmetric Pass Cross-Section (`MountainPassMesher.gd` + `DemTerrainMesher.gd`):** Use `pass_2lane` with banked cross-slopes (`0` DEM V-drain pokes), asymmetric Taluy Am (W-beam guardrail + `-5.0 m` retaining skirt) vs Taluy Duong (`1.00 m` concrete V-drain + `0.95 m` watertight toe wall), QCVN `rumble_strips`, `11R/11L` hairpin chevrons, and flush Escape Ramps + portals on steep descents.
  - **Macro Jungle Blanketing & Panoramic Vistas:** Blanket steep pass hillsides with `forest_vn_macro_jungle_carpet` (`42x36 m`, including steep-slope `pitch_rad` alignment) and verge edges with `shrub_vn_pass_verge_ferns_strip`, while carving unobstructed **Open Valley Vista cutouts** (`0` trees/carpets blocking valley views). Enable Highland Altitude Mist (`Y > 130 m`).
- **Photo-Real Terrain, Foliage (`vn_foliage_mobile`), Arch/Interior/Granite Shaders & Engine Auto-Snap:**
  - **Terrain & Foliage:** Use photo-real `1024` terrain PBRs (`HQ` normals, `0` polka-dots) + `vn_terrain_splat_4l` (non-periodic ALU hash fBm, Medium 1-step rotated anti-tiling, slope-UV, ALU highland forest-floor & distant canopy relief, lowland `Y < 42 m` untouched). Bind `shaders/vn_foliage_mobile.gdshader` (Height AO, hemisphere + backlight, wind) on ALL alpha-scissor foliage (`2048` micro-leaf atlas `0.00%` halo, `COLOR_0` AO across `100%` of foliage GLBs, `meshes/generate_lods=false`).
  - **Weathered Arch, Rebase-Safe Parallax Interiors & Granite:** Use `SectorShaderBinder.gd` (`vn_arch_weathered_mobile`, `vn_parallax_interior` 4 VN rooms synced via global `bsvn_world_origin_offset` across `> 8 km` rebases, `vn_granite_triplanar`).
  - **Auto-Snap, Synced Pole-Wires & Lamp Arm Gate:** `SectorAssetSanitizer.gd` auto-snaps trees, 4-corner `forest_*` (`-0.35 m`, steep-slope cap `2.2/3.2 m`), shrubs, poles, lamps & signs to `flat_terrace`/DEM, clamps arch `normal_scale <= GameConstants.REV64_WALL_NORMAL_SCALE_MAX`, and forces skip-mat `vcol=false`. Generate utility runs via `corridor_kit.build_synced_pole_wire_run(...)` (`StreetDetailMesher.gd` auto-snaps `pole_span` `8.35/6.05 m`) and satisfy `[LAMP_ARM_ORIENTATION]` (`dot > 0.70`). Enable `verge_clutter` on `seg_02+`.
- **Anti-Crumpled Normals (`[REV64_PBR_NORMAL]`) & Smooth LOD0 Vehicles (`[REV64_VEHICLE_QUALITY]` + `Rev 6.6`):**
  - Bilateral wall normals (`mean_slope <= GameConstants.REV64_WALL_NORMAL_MEAN_SLOPE_MAX`), `vn_detail_micro_normal.png <= REV64_DETAIL_MICRO_SLOPE_MAX` (`UV2`-gated only), `compress/high_quality=true` on ALL normal `.import` files, anti-stretch UVs on `>= 7 m` walls.
  - Reuse the `7` shared Base smooth curved LOD0 Traffic GLBs in `assets/models/traffic/` (`GameConstants.REV66_TRAFFIC_LOD0_*`, `1024` Automotive PBR Atlas, `tint_rgb`) and Hybrid 3D machinery/vessels (`GameConstants.REV64_VEHICLE_*`, ZERO building wall atlases, `meshes/generate_lods=true`, tiered parked `vis_range` `120/200/380 m`).
- **Neutrality, QCVN Lights & Mobile Budgets (`core/GameConstants.gd` SSOT):**
  - ZERO political/religious/flags & ZERO real brands; QCVN traffic lights strictly BEFORE intersections (`arm_dot/led_dot >= 0.999`); drive-through POI colliders.
  - All Live Vulkan Draw Calls, 1P Prims, 720p/19.5:9 VRAM, shadow atlas (`1024/2048`), Aniso `8x`, night-lighting invariants, and `scenes/Main.gd <= GameConstants.MAIN_FACADE_MAX_LINES` MUST pass `core/GameConstants.gd` caps with `0` `[MAP_SEAM]`, `0` self-culling, `0` leaks, and `6x A` visual QA.

## 2. Exact 6-Stage Per-Km Execution Workflow (`ADR-0008 Rev 6.6`)

### Stage A — Geo Pipeline (`z18`/`z19`, Footprints, Surface Classifier) + Fishbone Street View + Vertical Profile Lock (HARD-GATED)
1. Run `python -B tools/map_pipeline/fetch_real_geo.py --seg <seg_id> --km <km_tag>` -> `_staging/geo/<seg_id>_real_geo.json` (`schema_version: 2`, `+/-180 m` side-roads, fused OSM + Overture + MS ML footprints, `vertical_profile_lock` `max_join_dy_m = 0.000 m`).
2. Run `python -B tools/map_pipeline/fetch_city_satellite_osm.py --seg <seg_id> --km <km_tag>` for Esri `z18` + targeted `z19` close-ups in `_staging/geo/satellite/` (`0 B` in `assets/`) + `metric_<seg>_<km>.png`, `surface_<seg>_<km>.png`, `_staging/geo/<seg>_<km>_surface_proposals.json`.
3. Dispatch `browser` subagent (`model="flash"`) to capture `>= 25-30+` Street View 360-deg photos/km (`>= 800x500 px`, `8-12` stops) covering Left/Right (`>= 8` each) + opposite (`>= 4`) + **Fishbone** `50-150 m` side-road penetration (`>= 2-3` stops/branch), then archive via `archive_streetview.py`.

#### Fast-Capture Mapillary 360-deg Playbook (`browser` subagent, ~5 min/km)
1. **Lock Viewport:** `await page.setViewportSize({ width: 1280, height: 720 })`.
2. **Phase 1 — Batch `pKey` Harvest (`3-4` stops/script):** Open `https://www.mapillary.com/app/?lat=${lat}&lng=${lng}&z=19&panos=true&dateFrom=2023-01-01` (`domcontentloaded`), wait `2.5s`, probe-click around `(640, 360)` until URL matches `pKey=(\d+)`.
3. **Phase 2 — Batch 4 Orthogonal Captures (`2-3` stops = `8-12` PNG/script):**
   - Open `...&pKey=${pKey}&x=0.25&y=0.5&zoom=0&focus=photo`; wait `getByText(/Image by/i)` + `2.5s`.
   - Collapse mini-map: locate `[aria-label="Map"]`; if `box.width > 100`, click `(box.x + 22, box.y + 22)` + wait `500 ms`.
   - Exact 90-deg CW drag: `mouse.move(900, 360) -> mouse.down() -> mouse.move(380, 360, { steps: 10 }) -> mouse.up()` (`dx = -520 px`) + wait `850 ms`.
4. **Anti-Waste:** NEVER use `ArrowRight`; spot-check `1-2` frames in browser subagent and return `pKey`s + capture paths.

4. Inspect `metric_<seg>_<km>.png`, `surface_<seg>_<km>.png`, `z19`, and key Street View frames via `read_file`; lock **Vertical Profile (`dy = 0.000 m`)**.
5. Write `docs/studio/blueprints/<seg>_<km>_streetview_blueprint.md` (`>= 3 KB`, GPS, Stop table, Left/Right, **Fishbone**, **Vertical Profile Lock**, Hero & TOE3 reuse list). `pre_tool_guard.py` blocks PBR/3D/corridor scripts until Stage A passes!

### Stage B — Minimal Regional PBR / Trim-Sheet Compilation (New Biome or Hero Landmark Only)
1. Reuse existing World VN PBR maps in `assets/world_vn/textures/` (check live PBR count & VRAM vs cap via `session_start.py` and `verify_world_vn_assets.py`) whenever possible (`+0` redundant textures).
2. If a new biome/Hero requires PBRs: generate via `image-generator` **1 subagent at a time**, archive raw sheets in `_staging/world_vn_pbr_src/`, compile Square PoT `compress/mode=2, high_quality=false` (ETC2) albedos/ORMs + bilateral edge-aware normals (`compress/high_quality=true`) into `assets/world_vn/textures/`.

### Stage C — Parallel Shard Wave: Blender 5.3 Assets + Engine Registration
- **Shard 1 (`art-blender-lead` — Sole Blender 5.3 MCP Lock):** Follow skill `blender-asset-pipeline`. Reuse 70-80% of the existing `assets/world_vn/` GLB library (live counts via `session_start.py` and `verify_world_vn_assets.py`) + the `7` Base smooth LOD0 traffic models; author targeted Heroes/kits (`COLOR_0` AO/dirt, Bevel+Weighted Normals, 3D Recessed Windows, bilateral normals, `100%` foliage `COLOR_0` AO). Import via `run_godot_guarded.ps1` (`--editor --quit`), **immediately run `git checkout -- project.godot`**, verify `.import` flags (`compress/high_quality=true` on normals, `generate_lods=false` on foliage, `generate_lods=true` on vehicles), run `verify_world_vn_assets.py` (`100% PASS`), and inspect Cycles QA sheets via `read_file`.
- **Shard 2 (`eng-world-traffic` — Disjoint Whitelist, ALL files `<= 500` L):** Register new GLBs in `data/world_catalogs/*.json`, colliders, Contact AO, Belt-1 shadow splits, `SectorShaderBinder` / `MountainPassMesher` / `DemTerrainMesher` / `RoadsideVergeScatter` updates.

### Stage D — Modular Corridor Assembly & Bake (`ld-route-designer`)
1. **Archive & Hash Street View:** Run `archive_streetview.py --src ... --dst _staging/geo/streetview_<seg>_<km> --manifest-json ... --out-evidence-json ...`.
2. **Modular Corridor Builder (`tools/map_pipeline/corridor_kit/`):** Reuse `corridor_kit/{geometry,clearance,scenery,packaging}.py`; keep thin `build_<seg>_<km>.py` + helpers (`<= 500-700` L each).
3. **Rev 6.6 Assembly:** Stitch flush (`dy = 0.000 m`) onto previous `connector_out`, curate weathered `paved_lots` (`flat_terrace`), place Belt-1 frontage + street chaos + TOE3 kits + `tint_rgb` + Base smooth LOD0 parked vehicles, run `build_synced_pole_wire_run(...)` + `[LAMP_ARM_ORIENTATION]` (`dot > 0.70`), enable `verge_clutter`, apply 3-tier foliage & riverbanks (`[REV63_RIVERBANK]`), outer DEM berms (`|lat| >= 115 m`), `fill_belt23_sightlines()` + `build_open_lot_horizon_breakers()`, `>= 4` 3D verticality clusters (`[REV63_VERTICALITY]`), and soft `horizon_25d_ribbons` (`>= 650 m`, `haze_factor [0.65..0.90]`). For mountain passes, configure `pass_2lane`, asymmetric Taluy Am/Duong + rumbles, `11R/11L` chevrons, flush Escape Ramp, Macro Jungle Carpet + pass verge ferns, unobstructed Open Valley Vista cutouts, and Highland Mist (`Y > 130 m`).
4. Bake via `run_godot_guarded.ps1` running `res://tools/pipeline/bake_route_cache.gd -- --route <route_id>` (`0` errors, `0` orphans) and repack **Mobile-Only DLC** via `python -B tools/pipeline/build_dlc_packs.py --build-route-pck <route_id> --mode mobile --update-manifest` (`--verify-mobile-only` PASS).

### Stage E & F — Live Vulkan QA, Context Sync, Founder Review & Post-Approval Staging Pruning
1. Run Python gates (`static_audit.py`, `test_studio_guards.py`, `test_corridor_kit.py`, `verify_world_vn_assets.py`, `verify_bus_asset.py`, `build_dlc_packs.py --verify-pck ... --verify-mobile-only`) + sharded Headless CI (`tools/ci/run_tests.py --shard`) + Live Forward Mobile Vulkan visual, Close-Up Wall/Vehicle oblique sunlit `1280x720` PNG, Open Valley Vista, post-rebase interior, and 5-state night-lighting probes (inspecting every PNG via `read_file`).
2. Update `MAP_PRODUCTION_STANDARD.md` (`connector_out`), `PROJECT_STATE.md`, `ARCHITECTURE_MAP.md`, `SPRINT_BOARD.md` (proactively archiving when Tier-1 `> 14 KB`, `BUG_LEDGER > 22 KB`, or `SPRINT_BOARD > 30 KB`), and publish Side-by-Side Showcase Artifact (`UserFacing: true`, `RequestFeedback: true`). Hold commit/tag/push until Founder sign-off & unanimous 4-Pillar Read-Only QA!
3. **Post-Approval `_staging/` Pruning:** ONLY after 4-Pillar QA + Founder sign-off, set `staging_archived: true` in verified `survey_evidence` entries and run `python tools/studio/cleanup_staging.py --dry-run` (then apply when approved) to keep `_staging/` below `650 MB` (`session_start.py` `STAGING_WARN` threshold).
