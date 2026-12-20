# Regression Bug Ledger — Bus Simulator Viet Nam Studio

> **Purpose:** Permanent memory of every `P0`, `P1`, and notable `P2` defect, its root cause, and the automated regression check that prevents it from returning.
> All 3 independent read-only QA agents (`qa-code-auditor`, `qa-gameplay-tester`, `qa-scenario-playtester`) MUST cross-check this ledger on every release gate.

---

## Open Defects
*(0 open `P0`, 0 open `P1`, 2 minor non-blocking `P2` polish items carried into `v0.2.0`.)*

| ID | Sev | Found In | Owner | Summary | Status |
| :--- | :---: | :--- | :--- | :--- | :---: |
| `BUG-V010-P2-A` | `P2` | `v0.1.0-qa2` | `eng-ux-av` | Further `DrivingHUD` 2D batch optimization (currently `~189` DC; active driving `278-324 < 350` hard cap at `60 FPS`, reclaim `~80-100` DC ahead of `v0.2.0` traffic) | DEFERRED_V020 |
| `BUG-V010-P2-B` | `P2` | `v0.1.0-qa2` | `art-blender-lead` | At `0 deg` neutral steering wheel angle in 1P, top rim marker slightly overlaps upper ~30% of `"000"` speed digits on `Dash_LCD_Surface` | DEFERRED_V020 |

---

## Resolved & Regression-Guarded Defects

| ID | Sev | Found In | Owner | Root Cause | Fix & Permanent Regression Guard | Status |
| :--- | :---: | :--- | :--- | :--- | :--- | :---: |
| `BUG-V010-001` | `P1` | `v0.1.0-qa1` | `eng-ux-av` | `DrivingHUD` stayed visible behind `SettingsModal` and emitted ~209 unbatched 2D DC, pushing `CHASE_3P` Pause to `368 >= 350` DC | Hide `DrivingHUD`/`TelemetryOverlay` on `SettingsModal` open + 3-pass batched `_draw()` top bar; Live Vulkan verified `134-158` DC paused, `<= 324 < 350` everywhere | CLOSED |
| `BUG-V010-002` | `P1` | `v0.1.0-qa1` | `art-blender-lead` | `Dash_Backlight` tilted opposite (`-24 deg`) punching through dials; `recalc_face_normals` flipped open gauge/needle quads backward | Rebuilt solid 3D tapered needles `8mm` proud, driver-facing `doubleSided` dial (`dot_eye=+0.998`), hollow perimeter `Dash_Backlight`; guarded by `tools/blender/verify_assets.py` & ADR-0004 | CLOSED |
| `BUG-V010-003` | `P1` | `v0.1.0-qa1` | `eng-vehicle-physics` + `art-blender-lead` | `Dash_LCD_Surface` (`0.060x0.156m` portrait) stretched `5.2x` by `256x128` landscape `DashLCDViewport` | Matched `0.100x0.140m` (`1:1.4`) quad with `Vector2i(160, 224)` vertical LCD layout; guarded by `verify_assets.py` & ADR-0004 | CLOSED |
| `BUG-V010-004` | `P1` | `v0.1.0-qa1` | `eng-vehicle-physics` + `art-blender-lead` | Default `COCKPIT_1P` (`FOV=66, pitch=0`) clipped `MirrorSurface_R` and all 8 `Btn_*` switches below frame | Calibrated 1P eye `(-0.68, 2.20, -4.18)`, pitch `-6.5 deg`, `FOV=74`, extended `Mirror_R` forward, elevated switch pod; guarded by `verify_assets.py` 1P projection checks & ADR-0004 (`8/8` live hits) | CLOSED |
| `BUG-V010-005` | `P1` | `v0.1.0-qa1` | `eng-ux-av` | `DrivingHUD._toggle_gearbox_mode_and_save()` flipped gearbox before reading `_gearbox_mode` updated synchronously via `EventBus` | Compute `next_mode` before calling `set_gearbox_mode(next_mode)`; permanently guarded in `tests/audit/test_wave1_v010_driving_sandbox.gd` | CLOSED |
| `BUG-V010-006` | `P1` | `v0.1.0-qa1` | `eng-ux-av` + `eng-platform-devops` | `AudioManager` pool reuse without `stop()` + un-drained `FADE_OUT` leaked 4-18 `AudioStreamPlaybackWAV` ObjectDB instances on exit | Call `chosen.stop()` before stream swap, headless Dummy guard, `WM_CLOSE` teardown, `0.08s` test drain, and `run_godot_guarded.ps1` hard fail on ObjectDB/resource leaks (`0` leaks verified `--verbose` on Dummy & WASAPI) | CLOSED |
| `BUG-V010-007` | `P1` | `v0.1.0-qa1` | `eng-vehicle-physics` | Gauge sweep (`0..120`, `0..-230 deg`) mismatched `0..140` `270 deg` dial; opposed `Wiper_L` swept downward into bumper | Aligned speed `0..140` & RPM `0..3000` to `135 - norm * 270 deg` + textured night emission; negated `Wiper_L` sweep angle (`-sweep_angle`) | CLOSED |
| `BUG-V010-008` | `P1` | `v0.1.0-qa1` | `eng-platform-devops` | `ProfileState.apply_from_dictionary()` threw `SCRIPT ERROR` on wrong-type JSON fields; `JSON.parse_string` logged stderr errors | Switched to `JSON.new().parse()` + typed `_safe_int/float/bool/string` helpers; permanently guarded in `tests/audit/test_wave1_v010_driving_sandbox.gd` | CLOSED |
| `BUG-V010-009` | `P1` | `v0.1.0-qa1` | `eng-vehicle-physics` + `eng-ux-av` | `rescue_upright()` probed `MASK_WHEEL_RAY` (incl. `STATIC_PROPS`) at crash `(x,z)` and dropped bus straddling concrete highway median | Added `Main.gd` clear-lane rescue transform provider (`+-3.2m` highway lane) + `LAYER_ROAD_TERRAIN`-only fallback; permanently guarded in `test_wave1_v010_driving_sandbox.gd` | CLOSED |
| `BUG-V010-010` | `P2` | `v0.1.0-qa1` | `eng-ux-av` | HUD zone label truncation, tight `(P) TAY`, pre-pause steer decay, mobile Sensor Landscape gyro axis, realtime sky updates | Widened cluster pill (`408px`), spaced `(P) PHANH TAY`, zeroed all inputs on pause, mobile `g.y` orientation-aware gyro, `Sky.PROCESS_MODE_QUALITY` | CLOSED |
| `BUG-V010-011` | `P2` | `v0.1.0-qa1` | `eng-vehicle-physics` | `apply_custom_livery()` decoded PNG before validating size/IHDR bounds and skipped saved profile livery on boot | Enforced allowed dirs, `<= 16 MB`, PNG signature + big-endian IHDR `<= 2048` pre-decode check + `_ready()` auto-apply | CLOSED |
| `BUG-V010-012` | `P2` | `v0.1.0-qa1` | `eng-world-traffic` | Inner mountain pass slopes showed minimal rock-cut strata texture (`rock_cliff_albedo.jpg`) | Added unified ascent + descent uphill cut-bank laterite-granite strata in `MountainRockCliffs` (`+0` DC) | CLOSED |
| `BUG-V010-013` | `P2` | `v0.1.0-qa1` | `eng-platform-devops` | `export_presets.cfg` lacked key-ext exclude filter; `run_godot_guarded.ps1` only killed console wrapper PID & PS5.1 Handle bug masked exit codes | Added `*.keystore,*.jks,*.p12,*.mobileprovision` exclusions; `taskkill /T /F`, `$null = $proc.Handle`, and ObjectDB leak failure guard | CLOSED |
| `BUG-V010-014` | `P1` | `v0.1.0-qa2` | `eng-world-traffic` | `inner_turn_w` rock spur + unclamped `raw_out_dist` Y drop created jagged wedge & hollow green spike inside tight mountain hairpins | Removed `inner_turn_w`, added `inside_curve_fade`, unified clamped `eff_extra_d`; verified clean across all 3 hairpins in Round 3 Live Vulkan (`ADR-0004`) | CLOSED |
