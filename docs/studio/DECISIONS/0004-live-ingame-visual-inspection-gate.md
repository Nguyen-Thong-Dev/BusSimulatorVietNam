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
