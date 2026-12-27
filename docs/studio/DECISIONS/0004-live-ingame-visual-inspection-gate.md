# ADR-0004: Mandatory Live In-Game Playtest & Visual Screenshot Luminance Gate

- **Date:** 2026-12-20
- **Status:** Accepted

## Context
Static code audits and headless tests can pass 100% while hiding severe player-facing visual defects on mobile OLED screens: crushed shadows, blown-out white skies washing out HUD text, misaligned cockpit mirrors/steering wheels, floating tires, road-seam cracks, or overlapping touch controls.

## Decision
Source-code audits and headless tests alone are **NEVER sufficient** to mark a version `DONE` or tag `vX.Y.Z`:
1. Every milestone touching rendering, vehicles, interiors/mirrors, lighting/weather, roads, traffic, or UI/HUD MUST boot the live game in **Forward Mobile Vulkan (`--rendering-driver vulkan --rendering-method mobile`)**.
2. Capture real in-game `1280x720` (and `19.5:9` mobile aspect for UI) PNGs across Garage/Livery, Cockpit 1P/Mirrors, Chase 3P, Daytime Highway, Monsoon Rain, and Night Headlights.
3. Compute objective pixel luminance metrics (`mean_luma`, `p10`, `crushed < 0.06`, `clipped > 0.98`) verifying daylight/overcast/garage frames maintain `clipped < 1.5%` and `crushed < 5.0%` while night headlights remain clearly legible.
4. **BOTH `qa-gameplay-tester` AND Executive Producer** MUST directly open and visually inspect every captured PNG via `read_file` before release sign-off.

## Rev 2 Addendum (`v0.2.5` — Mandatory 5-State Mobile FPS & Night-Lighting Optimization Gate)
Every milestone touching maps, lighting, vehicles, shaders, or mirrors MUST ALSO pass `qa-gameplay-tester`'s uncapped VSync-OFF Live Forward Mobile Vulkan 5-state benchmark (`Day`, `Sunset`, `Night Off`, `Night Cos`, `Night Pha + Cabin LED L2`) verifying:
1. `SunMoonLight.shadow_enabled == false` at night (`night_factor >= 0.85`, smooth dusk/dawn transition, `ContactShadowAO` intact).
2. `<= 1` active Bi-LED headlight `SpotLight3D` (`<= 135 m`) and `mirror_lights == 0` at night (zero dynamic lights leaking into `MirrorCam_L/R`).
3. Simultaneous dynamic streetlamps capped at `Low 1 / Medium 2 / High 3` (`20-24 m`) with batched unlit warm road light pools (`0` DC by day).
4. `CockpitDayFillLight` completely OFF (`visible == false`, `energy == 0.0`) at night, and `CabinLight_Driver`/`CabinLight_Passenger` strictly isolated to `VISUAL_LAYER_COCKPIT` / `VISUAL_LAYER_CABIN` (`0` world road spill).
5. `seg_01` `medium` headroom target `<= 270 DC` (hard `< 350`) and `<= 290k` 1P Prims (hard `<= 360k`), `0` self-culling on Near/Med, and `0` orphan leaks.
