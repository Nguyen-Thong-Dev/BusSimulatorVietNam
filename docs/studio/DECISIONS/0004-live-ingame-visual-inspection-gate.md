# ADR-0004: Mandatory Live In-Game Playtest & Visual Screenshot Luminance Gate

- **Date:** 2026-12-20
- **Status:** Accepted (Amended Rev 2 -> Rev 3)

## Context
Static code audits and headless tests can pass 100% while hiding severe player-facing visual defects on mobile OLED screens: crushed shadows, blown-out white skies washing out HUD text, misaligned cockpit mirrors/steering wheels, floating tires, road-seam cracks, or overlapping touch controls.

## Decision
Source-code audits and headless tests alone are **NEVER sufficient** to mark a version `DONE` or tag `vX.Y.Z`:
1. Every milestone touching rendering, vehicles, interiors/mirrors, lighting/weather, roads, traffic, or UI/HUD MUST boot the live game in **Forward Mobile Vulkan (`--rendering-driver vulkan --rendering-method mobile`)**.
2. Capture real in-game `1280x720` (and `19.5:9` mobile aspect for UI) PNGs across Garage/Livery, Cockpit 1P/Mirrors, Chase 3P, Daytime Highway, Monsoon Rain, and Night Headlights.
3. Compute objective pixel luminance metrics (`mean_luma`, `p10`, `crushed < 0.06`, `clipped > 0.98`) verifying daylight/overcast/garage frames maintain `clipped < 1.5%` and `crushed < 5.0%` while night headlights remain clearly legible.
4. **BOTH independent Visual QA AND Executive Producer** MUST directly open and visually inspect every captured PNG via `read_file` before release sign-off.

## Rev 2 Addendum (`v0.2.5` — Mandatory 5-State Mobile FPS & Night-Lighting Optimization Gate — Historical Thresholds Superseded by Rev 3 SSOT)
Every milestone touching maps, lighting, vehicles, shaders, or mirrors MUST ALSO pass `qa-gameplay-tester`'s uncapped VSync-OFF Live Forward Mobile Vulkan 5-state benchmark (`Day`, `Sunset`, `Night Off`, `Night Cos`, `Night Pha + Cabin LED L2`) verifying:
1. `SunMoonLight.shadow_enabled == false` at night (`night_factor >= 0.85`, smooth dusk/dawn transition, `ContactShadowAO` intact).
2. `<= 1` active Bi-LED headlight `SpotLight3D` (`<= 135 m`) and `mirror_lights == 0` at night (zero dynamic lights leaking into `MirrorCam_L/R`).
3. Simultaneous dynamic streetlamps capped at `Low 1 / Medium 2 / High 3` (`20-24 m`) with batched unlit warm road light pools (`0` DC by day).
4. `CockpitDayFillLight` completely OFF (`visible == false`, `energy == 0.0`) at night, and `CabinLight_Driver`/`CabinLight_Passenger` strictly isolated to `VISUAL_LAYER_COCKPIT` / `VISUAL_LAYER_CABIN` (`0` world road spill).
5. Historical `v0.2.5` baseline targets (`seg_01` `medium` `<= 270 DC` / `<= 290k` Prims) are superseded by **`core/GameConstants.gd`** SSOT per Rev 3 below; `0` self-culling on Near/Med and `0` orphan leaks remain mandatory.

## Rev 3 Addendum (4-Pillar Visual Ownership, Mobile-Only SSOT & Dual-Scale Inspection)
Aligned with `ADR-0005 Rev 2` and `ADR-0008 Rev 6.6` under **100% Mobile-Only Runtime (Android & iOS)**:
1. **Single Numeric SSOT (`core/GameConstants.gd`):** ALL numeric Draw Call, 1P Primitives, VRAM, shadow atlas/distance/blur, night-lighting, PBR normal, raycast world-integrity (`QA_WORLD_RAYCAST_FLOAT_P1_M`, `QA_WORLD_RAYCAST_SLOPE_GAP_P1_M`), audio peak (`QA_AUDIO_PEAK_MAX_DB`), and Traffic LOD0 poly ceilings are governed strictly by **`core/GameConstants.gd`** (`MAP_STANDARD_REV`). Never hardcode duplicate render budgets in QA prompts or docs.
2. **Pillar 4 (`qa-visual-world-inspector`) + Executive Producer Dual `read_file` Ownership (3D World, Street View & Art Realism):**
   - Pillar 4 runs `tools/qa/qa_world_raycast_audit.gd` on Live Forward Mobile Vulkan covering 100% placed props/foliage/poles/buildings raycast vs rendered `DemNearTerrain` + `DemFarVistaSkirt` + `lot_grid`, 1:1 Street View field comparison (`_staging/geo/streetview_*`), 360-deg blind-spot hunt, **dual-scale Rev 6.6 sunlit wall & vehicle close-ups** (`medium 0.70` player view + `high 0.80`/`1.00` micro-defect check), **mandatory 2 `seg_prev` regression viewpoints** on shared engine/map asset changes, luminance + LUT/Highland Mist harmony, ADR-0006 neutrality, and the **6-Criteria Rev 6.6 Visual Realism Rubric**.
   - **BOTH `qa-visual-world-inspector` AND Executive Producer** MUST directly open and inspect EVERY world/art/close-up/Street View PNG via `read_file` before sign-off.
3. **Pillar 2 (`qa-gameplay-tester`) Live Mobile Runtime, 4-Aspect UX, GLES3 & Audio/DSP Probes:**
   - Pillar 2 runs `tools/qa/qa_mobile_perf_ui_audio.gd` strictly under **100% Mobile Profile** (`medium`, `0.70` scale, `1024` shadow, `160x320` `/3` mirrors): 5-state uncapped FPS + night-lighting gate + **Multi-Sector VRAM Creep Soak (`3x Route <-> Garage`)**, **GLES3 Android Compatibility Smoke** (`--rendering-driver opengl3 --rendering-method gl_compatibility`), **4-Aspect Mobile Safe-Area UX Matrix** (`19.5:9` iPhone `1560x720`, `20:9` Android `1600x720`, `16:9` `1280x720`, `4:3` iPad `1024x768` x `VI`/`EN` x `hud_scale` `1.00`/`1.30` + FullMap `0.6x`/`1.8x` — with mandatory dual `read_file` inspection by BOTH `qa-gameplay-tester` AND Executive Producer), and **2-Layer Audio/DSP** (`[AUDIO_DSP]` + Live WASAPI / Dummy fallback).
4. **Release Scope Policy:** Full 4-Pillar visual & runtime inspection is mandatory on every map, art, shader, rendering, physics, or UI release; `quick_visual_mode` in `tools/studio/workflows/release_gate.py` is permitted strictly for pure backend/CI commits containing zero visual/map/shader/UI diff.
