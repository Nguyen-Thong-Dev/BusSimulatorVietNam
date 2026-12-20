---
name: release-gate-qa
description: >-
  Executes the mandatory 3-pillar independent Release Gate QA (qa-code-auditor,
  qa-gameplay-tester, and qa-scenario-playtester per ADR-0005), static/headless/
  Live Vulkan visual verification (ADR-0004), SideStore/APK/Store release checks,
  and ledger updates for Bus Simulator Viet Nam. Use before any vX.Y.Z tag or release.
---

# Release Gate QA & Multi-Platform Publishing SOP

No version may be marked `DONE` or tagged `vX.Y.Z` without **all three** read-only QA subagents (`qa-code-auditor`, `qa-gameplay-tester`, and `qa-scenario-playtester`) returning `PASS` or `PASS_WITH_P2` (`0` open `P0` and `0` open `P1`).

## Step 1: Automated Baseline (Producer)
Run inside `C:\BusSimulatorVietNam` (Windows PowerShell 5.1; invoke `run_godot_guarded.ps1` directly with `-ProjectPath`, `-TimeoutSec`, `-GodotArgs @(...)`, and ALWAYS pass `NotificationTimeoutSeconds: 120`-`300`):
1. `python tools/ci/static_audit.py` -> must exit `0` (`0` errors, `0` emojis, `0` secrets).
2. Godot import gate:
   `& 'C:\BusSimulatorVietNam\tools\ci\run_godot_guarded.ps1' -ProjectPath 'C:\BusSimulatorVietNam' -TimeoutSec 120 -GodotArgs @('--headless','--import','--quit')`
   -> verify `0` errors and `0` `invalid UID` warnings.
3. Run all `tests/audit/test_wave*.gd` headless (plus latest wave in Live Forward Mobile Vulkan) confirming `0` failed and `0` orphan leaks.

## Step 2: Parallel 3-Pillar Independent QA, Mandatory Live Visual Gate (`ADR-0004`) & Watchdog
Launch via `tools/studio/workflows/release_gate.py` or invoke all three read-only QA subagents in parallel via `invoke_subagent`:
- **`qa-code-auditor` (Pillar 1):** Audits `git diff`, static audit, contracts, leaks, iOS/Android input routing, Forward Mobile Metal/Vulkan shader safety, Asset-Only `.pck` rules, and commercial store compliance (`ADR-0006`).
- **`qa-gameplay-tester` (Pillar 2 — `ADR-0004`):** Boots the real game in Live Forward Mobile Vulkan (`--rendering-driver vulkan --rendering-method mobile`), verifies driving physics/braking/traffic/livery, records peak Draw Calls (`< 350`) and orphan delta (`0`), captures `1280x720` (+ `19.5:9` for UI) screenshots across Garage, Cockpit 1P/Mirrors, Chase 3P, Day/Rain/Night, computes luminance readability metrics (`crushed < 0.06`, `clipped > 0.98`), and inspects EVERY PNG via `read_file`. **Executive Producer MUST ALSO directly open and inspect every screenshot via `read_file` before sign-off.**
- **`qa-scenario-playtester` (Pillar 3 — `ADR-0005`):** Executes all 6 no-cheat exploratory/adversarial suites on Live Forward Mobile Vulkan (true route drive, chaotic 4-finger touch fuzzing, crash/tow/livery torture loop, road-seam/mountain-pass/terminal anti-stuck sweep, 4-profile save/offline/DLC matrix, anomaly PNG & repro logs).
- **Mandatory Producer Watchdog Timer (`ADR-0003`):** Immediately arm `schedule(DurationSeconds=480, TimerCondition="any")` alongside QA dispatch and apply the 8-minute rescue protocol if triggered.

## Step 3: Surgical Fix Loop & Ledger
- If ANY of the 3 QA pillars returns `BLOCK`, log every `P0`/`P1` ticket in `docs/studio/BUG_LEDGER.md`.
- Dispatch surgical fixes to the exact owning department via `send_message`, re-run tests, and re-submit to the blocking QA agent(s) until `0` open `P0`/`P1`.
- Update `docs/studio/BUG_LEDGER.md`, `docs/studio/SPRINT_BOARD.md`, `ROADMAP.md`, and `project.godot` version.

## Step 4: Release & Live Distribution Verification (When Approved)
1. Confirm `git status` has zero stray scratch files, zero signing secrets, and zero scripts inside `assets/packs/`.
2. Commit cleanly on `main`, create annotated tag `vX.Y.Z`, and push `origin main` + `origin vX.Y.Z` (only when Founder requests release).
3. Monitor GitHub Actions via `schedule` timers (never shell `sleep`):
   - `Headless QA & 0-Emoji Verification` (`completed / success`)
   - **Stage 1 (Market Test):** `Build iOS Unsigned IPA (SideStore)` + `Build Android APK (arm64-v8a)` (`completed / success`, both `< 150 MB`, live HTTP `200` byte-verified!).
   - **Stage 2 (Commercial):** Signed App Store `.ipa` (TestFlight / App Store Connect) & Google Play `.aab` (Internal / Production track) validation.
4. Sync any CI feed commit (`apps.json` / `dlc_manifest.json`) locally via `git pull --ff-only origin main`.
