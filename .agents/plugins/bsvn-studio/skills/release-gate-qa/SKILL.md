---
name: release-gate-qa
description: >-
  Executes the mandatory 4-pillar independent Release Gate QA (qa-code-auditor,
  qa-gameplay-tester, qa-scenario-playtester, and qa-visual-world-inspector per
  ADR-0005 Rev 2) under 100% Mobile-Only Runtime (Android & iOS), static/shader/
  package/GLES3/Live Vulkan visual & raycast verification (ADR-0004), Living
  Context Freshness & Rule Consistency verification (ADR-0007 + ADR-0008 Rev
  6.6), SideStore/APK/Store release checks, and ledger updates for Bus Simulator
  Viet Nam. Use before any vX.Y.Z tag or release.
---

# Release Gate QA, Living Context Sync & Multi-Platform Publishing SOP (`ADR-0008 Rev 6.6`)

No version may be marked `DONE` or tagged `vX.Y.Z` without **all four** strictly read-only QA subagents (`qa-code-auditor`, `qa-gameplay-tester`, `qa-scenario-playtester`, and `qa-visual-world-inspector`) returning `PASS` or `PASS_WITH_P2` (`0` open `P0` and `0` open `P1`), AND full Living Context Freshness & Rule Consistency compliance (`ADR-0007` + `ADR-0008 Rev 6.6`). Bus Simulator Viet Nam runs **100% Mobile-Only (Android & iOS)**: full 4-Pillar verification is mandatory on every map, art, shader, render, physics, or UI release (optional `quick_visual_mode` in `release_gate.py` is reserved strictly for pure backend/CI commits with zero visual/map/shader/UI diff). Defer ALL numeric Draw Call, Primitives, VRAM, shadow, raycast, audio, and polycount ceilings strictly to **`core/GameConstants.gd`** (`MAP_STANDARD_REV`), and cross-check live disk/asset/DLC/`.pck`/`_staging/` telemetry injected by **`session_start.py`**.

## Step 1: Automated Baseline & Static Gates (Producer)
Run inside `C:\BusSimulatorVietNam` (Windows PowerShell 5.1; invoke `run_godot_guarded.ps1` directly with `-ProjectPath`, `-TimeoutSec`, `-GodotArgs @(...)`, and ALWAYS pass `NotificationTimeoutSeconds: 120`-`300`):
1. `python -B tools/ci/static_audit.py` -> must exit `0`:
   - `0` errors, `0` emojis, `0` signing secrets, `0` code inside `assets/packs/`, `[AUDIO_DSP]` & `shader_and_mobile_guard.py` clean
   - **3-Tier Base Size Traffic Light:** check exported Base `assets/` (excluding DLC-offloaded `export_presets.cfg` paths) & estimated `.ipa`/`.apk` MB (`GREEN < 100`, `AMBER 100-124`, `RED >= 125` requires `.pck` offload, `>= 150` HARD FAIL)
   - **GDScript Line Ceilings:** `scenes/Main.gd <= GameConstants.MAIN_FACADE_MAX_LINES` (`400` L), Thin Facades `< 400` L, submodules `<= 500` soft / `<= 800` hard lines
   - **Context Freshness, Zero-Drift & Rule Consistency Gate:** `PROJECT_STATE.md`, `ROADMAP.md`, `dlc_manifest.json` match `project.godot` version; active SSOT docs `< 40 KB` (proactively archive `Tier-1 > 14 KB`, `BUG_LEDGER > 22 KB`, `SPRINT_BOARD > 30 KB`); zero stale active standard, retired cap, or hardcoded dynamic telemetry drift across governance rules/agents/skills/hooks vs `core/GameConstants.gd`; `core/Localization.gd` 100% VI/EN parity.
2. `python -B tools/qa/qa_package_shader_audit.py` -> `0` shader portability, Zero-PC-Branch, or Android/iOS package/manifest errors.
3. `python -B tools/studio/test_studio_guards.py` -> `100% PASS`.
4. Godot import gate:
   `& 'C:\BusSimulatorVietNam\tools\ci\run_godot_guarded.ps1' -ProjectPath 'C:\BusSimulatorVietNam' -TimeoutSec 120 -GodotArgs @('--headless','--import','--quit')`
   -> verify `0` errors, `0` `invalid UID` warnings, and unchanged `project.godot` version.
5. Run Core Smoke (`tests/smoke/`), Domain Suites (`tests/domains/`), and active `tests/audit/` via sharded CI (`python -B tools/ci/run_tests.py --shard ...` + latest suite on Live Forward Mobile Vulkan) confirming `0` failures and `0` orphan/ObjectDB leaks.

## Step 2: Parallel 4-Pillar Independent QA, Mandatory Live Visual Gate (`ADR-0004` + `ADR-0005 Rev 2`) & Watchdog
Launch via `tools/studio/workflows/release_gate.py` or invoke all four read-only QA subagents in parallel via `invoke_subagent`:
- **`qa-code-auditor` (Pillar 1 — Source, Shader & Mobile Package Auditor):** Audits `git diff`, `static_audit.py`, `tools/qa/qa_package_shader_audit.py` + `shader_and_mobile_guard.py` (Metal iOS + Adreno/Mali GLES3 `pow(0)`/`> 60 km` float32/monotonic `smoothstep`/sampler-varying caps), Android (`INTERNET`/`ACCESS_NETWORK_STATE`, `arm64-v8a`) & iOS (`arm64`, `min_ios_version >= 16.0`, privacy strings, `7/7` empty signing placeholders), `apps.json`, `dlc_manifest.json` SHA-256/bytes, 100% Mobile-Only Asset-Only `.pck`, `[AUDIO_DSP]`, **Zero-PC-Branch Guard** (ban desktop graphics/export/input outside `GameConstants.allow_dev_desktop_input()`), sharded contracts, leaks, Rule Consistency, and emits the **Shared-Engine Blast Radius** list specifying required `seg_prev` regression sectors for Pillar 4.
- **`qa-gameplay-tester` (Pillar 2 — Mobile Runtime Technical QA):** Runs `tools/qa/qa_mobile_perf_ui_audio.gd` under **100% Mobile Profile** (`medium`, `0.70`, `1024` shadow, `160x320` `/3` mirrors): verifies driving physics/mountain-pass retarder/pause/touch/gyro, uncapped VSync-OFF 5-state FPS & night-lighting optimization gate + **Multi-Sector VRAM Creep Soak (`3x Route <-> Garage`)** strictly within `core/GameConstants.gd` (`0` orphans, `0` self-culling), **GLES3 Android Compatibility Smoke** (`--rendering-driver opengl3 --rendering-method gl_compatibility`, `0` shader/crash/leak errors), **4-Aspect Mobile Safe-Area UX Matrix** (`19.5:9` iPhone, `20:9` Android, `16:9`, `4:3` x `VI`/`EN` x `hud_scale` `1.00`/`1.30` + FullMap `0.6x`/`1.8x` — `0` overlaps/overflows, PNGs inspected via `read_file`), and **2-Layer Audio & DSP** (`[AUDIO_DSP]` + Live WASAPI / Dummy fallback: peak `<= GameConstants.QA_AUDIO_PEAK_MAX_DB`, RPM sweep, 3 VN horns, rain, `1580 Hz` 1P LPF, Pause `< -55 dB`, `MenuBgm` `0` leaks).
- **`qa-scenario-playtester` (Pillar 3 — Adversarial Scenario Playtester):** Runs `tools/qa/qa_scenario_driver.gd` (100% multi-touch `InputEventScreenTouch`/`Drag` + `DEVICE_ID_EMULATION` + built-in VM anti-auto-pause) + `tools/qa/run_cold_start_dlc_test.py` across Suites **S1..S7** (true route drive, 4-finger fuzzing, crash/tow/terrace-rescue/livery loop, road-seam/pass/origin-rebase anti-stuck sweep, 4-profile save/offline/DLC matrix, **S5b Cold-Start DLC HTTP Hot-Mount** without restart, anomaly PNG/repro dumps, and **S7 Traffic AI Deadlock & VND Economy Exploit Hunt**).
- **`qa-visual-world-inspector` (Pillar 4 — 3D World Integrity, Street View Fidelity & Visual Art QA):** Runs `tools/qa/qa_world_raycast_audit.gd` on Live Forward Mobile Vulkan: 100% placed props/foliage/poles/buildings raycast vs `DemNearTerrain` + `DemFarVistaSkirt` + `lot_grid` (`P1 BLOCK` on float `> GameConstants.QA_WORLD_RAYCAST_FLOAT_P1_M`, foliage piercing paved lot/asphalt, or terrain/wall gap `> GameConstants.QA_WORLD_RAYCAST_SLOPE_GAP_P1_M`), **1:1 Street View field comparison** (`_staging/geo/streetview_*`), 360-deg blind-spot hunt, **dual-scale Rev 6.6 close-ups** (`medium 0.70` + `high 0.80`/`1.00`), **mandatory 2 `seg_prev` regression shots** on shared engine/map changes, **6-Criteria Rev 6.6 Visual Realism Rubric**, luminance/LUT/Highland Mist harmony, and `ADR-0006` neutrality.
- **Mandatory Dual `read_file` Visual Sign-Off (`ADR-0004`):** `qa-visual-world-inspector` (world/art/Street View/close-ups) AND `qa-gameplay-tester` (4-aspect UI/HUD) MUST inspect every captured PNG via `read_file`, AND **Executive Producer MUST ALSO inspect EVERY captured PNG via `read_file` before sign-off.**
- **Mandatory Producer Watchdog Timer (`ADR-0003`):** Immediately arm `schedule(DurationSeconds=480, TimerCondition="any")` alongside QA dispatch and apply the 8-minute rescue protocol if triggered.

## Step 3: Surgical Fix Loop & Mandatory Living Context Sync (`ADR-0007`)
- If ANY of the 4 QA pillars returns `BLOCK`, log every `P0`/`P1` ticket in `docs/studio/BUG_LEDGER.md`, dispatch surgical fixes to the exact owning department via `send_message`, re-run tests, and re-submit to blocking QA pillar(s) until `0` open `P0`/`P1`.
- **Mandatory Context & Ledger Update (Every Release — Zero Context Loss):**
  1. Update `docs/studio/PROJECT_STATE.md` (new version, real `.ipa`/`assets/` MB vs `100/125/150 MB`, shipped features, open P2s, next milestone).
  2. Update `docs/studio/ARCHITECTURE_MAP.md` and `docs/studio/MAP_PRODUCTION_STANDARD.md` (`connector_out` table & live counts).
  3. Update `docs/studio/BUG_LEDGER.md`, `docs/studio/SPRINT_BOARD.md` (proactively archive older Done records into `docs/studio/ARCHIVE/` whenever caps are approached), `ROADMAP.md`, `dlc_manifest.json`, and affected `docs/studio/contracts/*.md`.
  4. Re-run `python -B tools/ci/static_audit.py` to confirm Context Freshness, Zero-Drift & Rule Consistency Gates pass with `0` errors.

## Step 4: Release, Post-Approval Pruning & Live Distribution Verification (When Approved)
1. Confirm `git status` has zero stray scratch files, zero QA PNG dumps inside `assets/`, zero signing secrets, and zero scripts inside `assets/packs/`. After Founder sign-off, optionally prune approved archived raw captures from `_staging/` via `python tools/studio/cleanup_staging.py --dry-run` (`staging_archived: true`).
2. Commit cleanly on `main`, create annotated tag `vX.Y.Z`, and push `origin main` + `origin vX.Y.Z` (only when Founder requests release).
3. Monitor GitHub Actions via `schedule` timers (never shell `sleep`):
   - `Headless QA & 0-Emoji Verification` (`completed / success`)
   - **Stage 1 (Market Test):** `Build iOS Unsigned IPA (SideStore)` + `Build Android APK (arm64-v8a)` (`completed / success`, both `< 150 MB`, live HTTP `200` byte-verified).
   - **Stage 2 (Commercial):** Signed App Store `.ipa` & Google Play `.aab` validation.
4. Sync any CI feed commit (`apps.json` / `dlc_manifest.json`) locally via `git pull --ff-only origin main`.
