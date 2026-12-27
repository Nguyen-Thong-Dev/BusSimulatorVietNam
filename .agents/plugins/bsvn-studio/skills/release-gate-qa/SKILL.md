---
name: release-gate-qa
description: >-
  Executes the mandatory 3-pillar independent Release Gate QA (qa-code-auditor,
  qa-gameplay-tester, and qa-scenario-playtester per ADR-0005), static/headless/
  Live Vulkan visual verification (ADR-0004), Living Context Freshness verification
  (ADR-0007), SideStore/APK/Store release checks, and ledger updates for Bus
  Simulator Viet Nam. Use before any vX.Y.Z tag or release.
---

# Release Gate QA, Living Context Sync & Multi-Platform Publishing SOP

No version may be marked `DONE` or tagged `vX.Y.Z` without **all three** read-only QA subagents (`qa-code-auditor`, `qa-gameplay-tester`, and `qa-scenario-playtester`) returning `PASS` or `PASS_WITH_P2` (`0` open `P0` and `0` open `P1`), AND full Living Context Freshness compliance (`ADR-0007`).

## Step 1: Automated Baseline & Static Gates (Producer)
Run inside `C:\BusSimulatorVietNam` (Windows PowerShell 5.1; invoke `run_godot_guarded.ps1` directly with `-ProjectPath`, `-TimeoutSec`, `-GodotArgs @(...)`, and ALWAYS pass `NotificationTimeoutSeconds: 120`-`300`):
1. `python tools/ci/static_audit.py` -> must exit `0`:
   - `0` errors, `0` emojis, `0` signing secrets, `0` code inside `assets/packs/`
   - **3-Tier Base Size Traffic Light:** check reported exported `assets/` & estimated `.ipa`/`.apk` MB (`GREEN < 100`, `AMBER 100-124`, `RED >= 125` requires `.pck` offload, `>= 150` HARD FAIL)
   - **GDScript Line Ceiling:** all new/refactored scripts `<= 800` lines (target `<= 500`)
   - **Context Freshness Gate:** `PROJECT_STATE.md`, `ROADMAP.md`, `dlc_manifest.json` match `project.godot` version, all active SSOT docs `< 40 KB`, and `core/Localization.gd` has 100% VI/EN key parity.
2. `python tools/studio/test_studio_guards.py` -> `100% PASS`.
3. Godot import gate:
   `& 'C:\BusSimulatorVietNam\tools\ci\run_godot_guarded.ps1' -ProjectPath 'C:\BusSimulatorVietNam' -TimeoutSec 120 -GodotArgs @('--headless','--import','--quit')`
   -> verify `0` errors and `0` `invalid UID` warnings.
4. Run Core Smoke (`tests/smoke/`), Domain Suites (`tests/domains/`), and active `tests/audit/test_wave*.gd` headless (plus latest suite on Live Forward Mobile Vulkan) confirming `0` failures and `0` orphan/ObjectDB leaks.

## Step 2: Parallel 3-Pillar Independent QA, Mandatory Live Visual Gate (`ADR-0004`) & Watchdog
Launch via `tools/studio/workflows/release_gate.py` or invoke all three read-only QA subagents in parallel via `invoke_subagent`:
- **`qa-code-auditor` (Pillar 1):** Audits `git diff`, static audit, sharded contracts (`docs/studio/contracts/*.md`), leaks, input routing, Metal/Vulkan shader safety, Asset-Only `.pck` rules, GDScript line ceilings, Living Context Freshness, and store compliance (`ADR-0006`).
- **`qa-gameplay-tester` (Pillar 2 — `ADR-0004` + `v0.2.5` FPS/Night-Lighting Gate):** Boots Live Forward Mobile Vulkan (`--rendering-driver vulkan --rendering-method mobile`), verifies physics/braking/traffic/livery, runs uncapped VSync-OFF 5-state (`Day`/`Sunset`/`Night Off`/`Night Cos`/`Night Pha + LED L2`) FPS & lighting optimization telemetry (verifying Night `SunMoonLight.shadow_enabled == false`, `<= 1` headlight `SpotLight3D`, `mirror_lights == 0` at night, streetlamp cap `1/2/3` + unlit road pools, `CockpitDayFillLight == 0.0` at night, isolated cabin light layers, `seg_01` `medium` target `<= 270 DC` / `<= 290k` Prims vs hard caps `< 350` / `<= 360k`, `<= 230 MB` VRAM, `0` self-culling, and `0` orphan leaks), captures `1280x720` (+ `19.5:9` for UI) screenshots across Garage/Cockpit/Chase/Day/Rain/Night, computes luminance readability (`crushed < 0.06`, `clipped > 0.98`), and inspects EVERY PNG via `read_file`. **Executive Producer MUST ALSO inspect every screenshot via `read_file` before sign-off.**
- **`qa-scenario-playtester` (Pillar 3 — `ADR-0005`):** Executes all 6 no-cheat exploratory/adversarial suites on Live Forward Mobile Vulkan (true route drive, chaotic 4-finger touch fuzzing, crash/tow/livery torture loop, road-seam/mountain-pass/terminal anti-stuck sweep, 4-profile save/offline/DLC matrix, anomaly PNG & repro logs).
- **Mandatory Producer Watchdog Timer (`ADR-0003`):** Immediately arm `schedule(DurationSeconds=480, TimerCondition="any")` alongside QA dispatch and apply the 8-minute rescue protocol if triggered.

## Step 3: Surgical Fix Loop & Mandatory Living Context Sync (`ADR-0007`)
- If ANY of the 3 QA pillars returns `BLOCK`, log every `P0`/`P1` ticket in `docs/studio/BUG_LEDGER.md`, dispatch surgical fixes to the exact owning department via `send_message`, re-run tests, and re-submit to blocking QA pillar(s) until `0` open `P0`/`P1`.
- **Mandatory Context & Ledger Update (Every Release — Zero Context Loss):**
  1. Update `docs/studio/PROJECT_STATE.md` (new version, real `.ipa`/`assets/` MB vs `100/125/150 MB`, shipped features, updated debt, next milestone).
  2. Update `docs/studio/ARCHITECTURE_MAP.md` if any folder/module/facade changed.
  3. Update `docs/studio/BUG_LEDGER.md`, `docs/studio/SPRINT_BOARD.md` (archive older Done records into `docs/studio/ARCHIVE/` whenever `SPRINT_BOARD.md` exceeds `25 KB`), `ROADMAP.md`, `dlc_manifest.json`, and affected `docs/studio/contracts/*.md`.
  4. Re-run `python tools/ci/static_audit.py` to confirm Context Freshness Gate passes `0` errors.

## Step 4: Release & Live Distribution Verification (When Approved)
1. Confirm `git status` has zero stray scratch files, zero QA PNG dumps inside `assets/`, zero signing secrets, and zero scripts inside `assets/packs/`.
2. Commit cleanly on `main`, create annotated tag `vX.Y.Z`, and push `origin main` + `origin vX.Y.Z` (only when Founder requests release).
3. Monitor GitHub Actions via `schedule` timers (never shell `sleep`):
   - `Headless QA & 0-Emoji Verification` (`completed / success`)
   - **Stage 1 (Market Test):** `Build iOS Unsigned IPA (SideStore)` + `Build Android APK (arm64-v8a)` (`completed / success`, both `< 150 MB`, live HTTP `200` byte-verified!).
   - **Stage 2 (Commercial):** Signed App Store `.ipa` & Google Play `.aab` validation.
4. Sync any CI feed commit (`apps.json` / `dlc_manifest.json`) locally via `git pull --ff-only origin main`.
