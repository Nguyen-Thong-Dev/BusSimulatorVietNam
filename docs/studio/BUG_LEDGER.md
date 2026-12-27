# Regression Bug Ledger — Bus Simulator Viet Nam Studio

> **Purpose:** Permanent memory of every active defect and recent (`v0.2.5+`) regression guard (`< 20 KB` active cap per `ADR-0007`). Historical resolved rows are archived in `docs/studio/ARCHIVE/BUG_LEDGER_v0.1.*.md` and `docs/studio/ARCHIVE/BUG_LEDGER_v0.2.0_v0.2.4.md`.
> All 3 independent read-only QA agents (`qa-code-auditor`, `qa-gameplay-tester`, `qa-scenario-playtester`) MUST cross-check this ledger on every release gate.

---

## Open Defects
*(0 open `P0`, 0 open `P1`, 26 non-blocking `P2` items — `v0.2.6` Build `32` `BSVN-026-PIPELINE-TOE3-DLC` released after Unanimous 3-Pillar Read-Only QA: `PASS_WITH_P2` / `PASS_WITH_P2` / `PASS_WITH_P2`.)*

| ID | Sev | Found In | Owner | Summary | Status |
| :--- | :---: | :--- | :--- | :--- | :---: |
| `AUDIT-V026-P2-01` / `BUG-V026-P2-01` | `P2` | `v0.2.6-qa1` | `eng-world-traffic` | In `SectorAssetBatcher.gd:456-458`, `uv2_scale` is a no-op under `DETAIL_UV_1` on textured `kit_toe3_*` facades, creating subtle macro-closeup micro-normal ripple on glass panes (`seg_01` unaffected; fix in `v0.2.7` by tiling via `uv1` or excluding glass surfaces) | OPEN |
| `AUDIT-V026-P2-02` | `P2` | `v0.2.6-qa1` | `ld-route-designer` | `tools/map_pipeline/scouting_v6/__init__.py:28-64` `sanitize_geo_label()` runs neutrality regexes without NFKD Vietnamese diacritic folding (`seg_02_km01` pilot has `0` leaks; harden before `seg_02` build) | OPEN |
| `AUDIT-V026-P2-03` | `P2` | `v0.2.6-qa1` | `eng-platform-devops` | Minor stale stdout/step labels in `.github/workflows/qa-headless.yml:47-107` (`[1/22]..[21/22]`), `tools/ci/static_audit.py:1490` (`ADR-0008 Rev 5`), and `tests/domains/test_dlc_registry.gd:349` (`v0.2.3`) | OPEN |
| `SCEN-v0.2.6-P2-01` | `P2` | `v0.2.6-qa1` | `eng-platform-devops` | `.agents/plugins/bsvn-studio/hooks/pre_tool_guard.py:155-160` `MAP_STAGE_SCRIPT_RE` matches flat `tools/map_pipeline/*.py` paths only; add `(?:[^/]+/)*` for nested `seg_02+` subfolder builders in `v0.2.7` | OPEN |
| `BUG-V025-P2-01` | `P2` | `v0.2.5-qa1` | `eng-world-traffic` | At `bxmd_moi` apron spawn facing parked coaches & terminal gate, `medium` Day/Sunset reaches `292.8k-304.7k` (well below `360k` hard cap, drops to `215.2k-221.1k` at night; all mainline hotspots `<= 290k`); optional parked-coach LOD polish | OPEN |
| `SCEN-v0.2.5-P2-02` | `P2` | `v0.2.5-qa1` | `eng-ux-av` | Live `NIGHT -> DAY` preset switch triggers a 1-frame desktop Vulkan Sky cubemap rebake staging transient (`235.5 MB` frame 0 -> settles to `208.8 MB`, `0.00 MB` drift, `0` leaks) | OPEN |
| `AUDIT-V025-P2-01` | `P2` | `v0.2.5-qa1` | `eng-ux-av` / `eng-world-traffic` | Residual 3 harmless inline comment strings (`SectorLampPoolBuilder.gd:5`, `BusMaterialCalibrator.gd:197`, `test_wave2` print string) | OPEN |
| `BUG-V024-P2-01` | `P2` | `v0.2.4-qa1` | `eng-world-traffic` | Direct-sun underside box-girder concrete face of `Cau Song Dong Nai` reads medium-dark shadow grey (`0%` skybox void, lifted `0.58 -> 0.68`) | OPEN |
| `BUG-V022-P2-02` | `P2` | `v0.2.2-qa1` | `eng-world-traffic` / `art-blender-lead` | From high aerial elevation (`+44 m`) over Km 02, pale misty `HorizonMidRibbon` shows light-grey contrast over darker olive DEM grass (clean at normal 1P/3P height) | OPEN |
| `BUG-V021-P2-02` | `P2` | `v0.2.1-qa1` | `art-blender-lead` / `ld-route-designer` | Minor thin roof-awning strip on `kit_vn_bienhoa_commercial_2f_corner` & peripheral Stage 1-2 off-corridor Belt 2-3 DEM slope seating polish | OPEN |
| `SCEN-v0.2.1-P2-02` | `P2` | `v0.2.1-qa1` | `eng-ux-av` | At `1.8x` zoom panned mid-route on `HudFullRouteMap`, 4 closely spaced Km 4.8-5.2 POI labels clamp along the top edge (`by=6.0`) and overlap horizontally | OPEN |
| `AUDIT-V020-R2-P2-02` | `P2` | `v0.2.0-qa2` | `eng-world-traffic` | `FieldInteractController` trigger positions will need `origin_offset` rebase adjustment when `rt01` exceeds `8,000 m` in `seg_02+` (`0` impact on `5.2 km` `seg_01`) | OPEN |
| `AUDIT-V020-R3-P2-05` | `P2` | `v0.2.0-r3qa2` | `art-blender-lead` / `eng-ux-av` | Legacy offline generator `tools/blender/world_vn/generate_world_vn_textures.py` stores pre-Rev-3 dims for 7 secondary maps if regenerated from scratch (`0` runtime impact) | OPEN |
| `BUG-V020-GC-P2-01` | `P2` | `v0.2.0-gc1` | `ld-route-designer` | Minor off-road industrial-zone cosmetic spacing polish at one distant Ring 2 yard outside the drivable highway envelope | OPEN |
| `BUG-V020-R2-P2-03` | `P2` | `v0.2.0-qa2` | `art-blender-lead` | `kit_vn_shophouse_*` side/back walls in `vn_buildings_atlas_albedo.jpg` show crisp but minimal window detail in oblique views | OPEN |
| `BUG-V020-R2-P2-04` | `P2` | `v0.2.0-qa2` | `eng-ux-av` | On `HudFullRouteMap` zoomed fully out (`0.6x`), `"Cau Song Dong Nai (453m)"` POI label slightly touches adjacent `"Bo Dong Dong Nai"` marker dot | OPEN |
| `BUG-V0125-P2-01` / `SCEN-v0.1.25-P2-02` | `P2` | `v0.1.25-qa1` | `eng-ux-av` | Full-bleed clear `BootSplash` renders at `33 DC` (vs `<= 18 DC` target; `33 << 350` hard cap, pure-2D `0` leaks) due to unbatched `outline_size=4` across 6 `Label` nodes | OPEN |
| `AUDIT-V0125-P2-02` | `P2` | `v0.1.25-qa1` | `eng-ux-av` | On `1560x720` with non-zero iOS bottom safe-area (`>= 21 px`), `steer_position == "right"`, and max `hud_scale == 1.30`, right row 2 grazes `turn_y` by `3 px` | OPEN |
| `SCEN-v0.1.25-P2-01` | `P2` | `v0.1.25-qa1` | `eng-ux-av` | On `1560x720` Left-Hand Steer at max `hud_scale == 1.30`, `rect_brake.grow(8.0)` touch slop intercepts 3D `Btn_Retarder` tap (`95/96` passthrough; visual overlap `0%`) | OPEN |
| `SCEN-v0.1.25-P2-03` | `P2` | `v0.1.25-qa1` | `eng-platform-devops` | Godot 4 lacks `unload_resource_pack()`, so same-session mount -> immediate delete retains deleted `.pck` entry in-memory until restart (`0` crash) | OPEN |
| `BUG-V017-P2-01` | `P2` | `v0.1.7-qa1` | `eng-platform-devops` | Godot 4.7.2 Forward Mobile Vulkan logs `WARNING: 7 RIDs of type "Texture"` at `rendering_device.cpp:8900` on `SceneTree.quit()` (`0` orphan/ObjectDB leaks) | OPEN |
| `BUG-V0112-P2-01` | `P2` | `v0.1.12-qa1` | `art-blender-lead` / `eng-vehicle-physics` | At resting `COCKPIT_1P` (`FOV 52, Pitch -14`), upper `SteeringWheel` rim occludes `40-80 km/h`, `15-20 x100 RPM`, and top LCD header | OPEN |
| `SCEN-v0.1.13-P2-01` | `P2` | `v0.1.13-qa1` | `eng-vehicle-physics` | Uncompressed `2048x2048` `RGBA8` `user://liveries/*.png` upload briefly spikes Vulkan 720p staging VRAM (`+45.3 MB`, returning cleanly with `0.00 MB` leak) | OPEN |
| `SCEN-v0.1.18-P2-03` | `P2` | `v0.1.18-qa1` | `eng-platform-devops` / `eng-ux-av` | Full-session desktop High `1280x720` Vulkan VMA peak stays `208.6-216.6 MB` (`0` leaks; direct `Main.tscn` stays `<= 210 MB`) | OPEN |
| `BUG-V0120-P2-01` | `P2` | `v0.1.20-qa1` | `art-blender-lead` | Minor close-up polygon ridge right of gauge binnacle and low-poly bevel faceting on `Seat_Driver` lower cushion in macro close-ups | OPEN |
| `SCEN-v0.1.22-P2-02` | `P2` | `v0.1.22-qa1` | `eng-world-traffic` / `eng-vehicle-physics` | Combining optional `RightPipMirror` + `ReverseCam` (`214.6 MB`) or multi-zone Far (`620 m`) teleports (`230.1 MB`) transiently exceeds `210 MB` (`0.00 MB` drift, `0` leaks) | OPEN |

---

## Recently Resolved & Regression-Guarded Defects (`v0.2.5+` — Prior Archives in `docs/studio/ARCHIVE/BUG_LEDGER_*.md`)

| ID | Sev | Found In | Owner | Root Cause | Fix & Permanent Regression Guard | Status |
| :--- | :---: | :--- | :--- | :--- | :--- | :---: |
| `AUDIT-V026-P2-04` | `P2` | `v0.2.6-qa1` | Producer | `docs/studio/ARCHITECTURE_MAP.md` reached `15.38 KB` (+392 B over Tier-1 `< 15 KB` soft target; well under `40 KB` hard CI cap) | Compacted historical `v0.1.17` monolith table (`< 15.0 KB` verified by `static_audit.py`) | CLOSED |
| `AUDIT-V0128-P2-01..03` | `P2` | `v0.1.28-qa1` | `eng-ux-av` / Producer | Unchecked `atan(dl.y, dl.x + 0.0001)` in `vn_windshield_fx.gdshader`, 3 stale comments, and `ui_av.md` at `39.9 KB` near `40 KiB` CI ceiling | Added `(rl > 1e-4)`/`(rr > 1e-4)` guards (`test_v025` Check 6), fixed comments, archived historical sections (`ui_av.md` trimmed to `22.5 KB`) | CLOSED |
| `BUG-V025-P1-01` | `P1` | `v0.2.5-qa1` | `eng-world-traffic` | `LampRoadGlowPools` `14 m` world-axis quads centered on bridge lamp poles overhung `5-7 m` outside `Cau Song Dong Nai` parapets over the river | Aligned quads to road frame and clamped bridge pools strictly inside parapet rails (`96/96` bridge vertices `<= 10.451 m`, `0 m` overhang) | CLOSED |
| `BUG-V025-P1-02` | `P1` | `v0.2.5-qa1` | `eng-vehicle-physics` | `HeadlightBeamsMesh` (`CULL_DISABLED` + `BLEND_MODE_ADD`) stacked 4 additive walls into an opaque flat milky wedge in 3P night views | Authored lightweight volumetric Fresnel shader `shaders/vn_headlight_beam.gdshader` (`cull_back`, 16-seg non-overlapping twin cones, `75/75` warmed, `test_v025` Check 3/6) | CLOSED |
| `BUG-V025-P1-03` | `P1` | `v0.2.5-qa1` | `eng-ux-av` / `eng-world-traffic` | `test_v025_mobile_perf_lighting.gd` Check 7 hit `230.9 MB > 230 MB` on explicit `1280x720` due to prior standalone VMA fragmentation & 4x Day/Night ping-pong | Moved standalone Check 4/6 after `Main.tscn` teardown & batched Day then Night (`8/8 PASS`, `peak_vram = 204.2 MB <= 230 MB`, `0` orphans) | CLOSED |
| `AUDIT-V025-P2-02` / `SCEN-v0.2.5-P2-01` | `P2` | `v0.2.5-qa1` | `eng-world-traffic` | `lamp_road_glow.png.import` had `mipmaps/generate=false`; `WorldStreamer._on_time_preset_requested(SUNSET)` hardcoded `nf=0.55` vs `17.33h` `nf=0.165` | Enabled mipmaps + repacked `.pck`, delegated preset handler to `_on_time_of_day_changed(preset_hour)` (`17.33/21.50/9.75`) | CLOSED |
