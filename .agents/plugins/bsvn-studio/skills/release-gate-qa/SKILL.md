---
name: release-gate-qa
description: >-
  Executes the mandatory 3-pillar independent Release Gate QA (qa-code-auditor,
  qa-gameplay-tester, and qa-scenario-playtester per ADR-0005), static/headless/
  Live Vulkan visual verification (ADR-0004), Living Context Freshness & Rule
  Consistency verification (ADR-0007 + ADR-0008 Rev 6.6), SideStore/APK/Store
  release checks, and ledger updates for Bus Simulator Viet Nam. Use before any
  vX.Y.Z tag or release.
---

# Release Gate QA, Living Context Sync & Multi-Platform Publishing SOP (`ADR-0008 Rev 6.6`)

No version may be marked `DONE` or tagged `vX.Y.Z` without **all three** read-only QA subagents (`qa-code-auditor`, `qa-gameplay-tester`, and `qa-scenario-playtester`) returning `PASS` or `PASS_WITH_P2` (`0` open `P0` and `0` open `P1`), AND full Living Context Freshness & Rule Consistency compliance (`ADR-0007` + `ADR-0008 Rev 6.6`). Defer ALL numeric Draw Call, Primitives, VRAM, shadow, and polycount ceilings strictly to **`core/GameConstants.gd`** (`MAP_STANDARD_REV`), and cross-check live disk/asset/DLC/`.pck`/`_staging/` telemetry injected by **`session_start.py`**.

## Step 1: Automated Baseline & Static Gates (Producer)
Run inside `C:\BusSimulatorVietNam` (Windows PowerShell 5.1; invoke `run_godot_guarded.ps1` directly with `-ProjectPath`, `-TimeoutSec`, `-GodotArgs @(...)`, and ALWAYS pass `NotificationTimeoutSeconds: 120`-`300`):
1. `python -B tools/ci/static_audit.py` -> must exit `0`:
   - `0` errors, `0` emojis, `0` signing secrets, `0` code inside `assets/packs/`
   - **3-Tier Base Size Traffic Light:** check exported Base `assets/` (excluding DLC-offloaded `export_presets.cfg` paths) & estimated `.ipa`/`.apk` MB (`GREEN < 100`, `AMBER 100-124`, `RED >= 125` requires `.pck` offload, `>= 150` HARD FAIL)
   - **GDScript Line Ceilings:** `scenes/Main.gd <= GameConstants.MAIN_FACADE_MAX_LINES` (`400` L), Thin Facades `< 400` L, submodules `<= 500` soft / `<= 800` hard lines
   - **Context Freshness & Rule Consistency Gate:** `PROJECT_STATE.md`, `ROADMAP.md`, `dlc_manifest.json` match `project.godot` version; active SSOT docs `< 40 KB` (proactively archive `Tier-1 > 14 KB`, `BUG_LEDGER > 22 KB`, `SPRINT_BOARD > 30 KB`); zero stale active standard or retired cap drift across governance rules/agents/skills/hooks vs `core/GameConstants.gd`; `core/Localization.gd` 100% VI/EN parity.
2. `python -B tools/studio/test_studio_guards.py` -> `100% PASS`.
3. Godot import gate:
   `& 'C:\BusSimulatorVietNam\tools\ci\run_godot_guarded.ps1' -ProjectPath 'C:\BusSimulatorVietNam' -TimeoutSec 120 -GodotArgs @('--headless','--import','--quit')`
   -> verify `0` errors, `0` `invalid UID` warnings, and unchanged `project.godot` version.
4. Run Core Smoke (`tests/smoke/`), Domain Suites (`tests/domains/`), and active `tests/audit/` via sharded CI (`python -B tools/ci/run_tests.py --shard ...` + latest suite on Live Forward Mobile Vulkan) confirming `0` failures and `0` orphan/ObjectDB leaks.

## Step 2: Parallel 3-Pillar Independent QA, Mandatory Live Visual Gate (`ADR-0004`) & Watchdog
Launch via `tools/studio/workflows/release_gate.py` or invoke all three read-only QA subagents in parallel via `invoke_subagent`:
- **`qa-code-auditor` (Pillar 1):** Audits `git diff`, `static_audit.py`, Rule Consistency Gate, sharded contracts (`docs/studio/contracts/*.md`), leaks, input routing, Metal/Vulkan shader safety (incl. `vn_parallax_interior` / `bsvn_world_origin_offset` rebase sync, `MountainPassMesher`, `DemTerrainMesher`, `vn_foliage_mobile`, `vn_terrain_splat_4l`, `vn_valley_mist`, `100%` of `ShaderPrewarmer` entries), Asset-Only Mobile-Only `.pck` rules, GDScript ceilings, Context Freshness, and store compliance (`ADR-0006`).
- **`qa-gameplay-tester` (Pillar 2 — `ADR-0004` + `core/GameConstants.gd` Gate):** Boots Live Forward Mobile Vulkan (`--rendering-driver vulkan --rendering-method mobile`), verifies physics/braking/mountain-pass retarder/traffic/livery, runs uncapped VSync-OFF 5-state (`Day`/`Sunset`/`Night Off`/`Night Cos`/`Night Pha + LED L2`) FPS & night-lighting optimization telemetry (verifying Night `SunMoonLight.shadow_enabled == false`, `<= 1` central Bi-LED `SpotLight3D` + global cutoff, `mirror_lights == 0` at night, pooled streetlamps per `GameConstants.MAX_POOLED_LAMPS_*` + unlit road pools, `CockpitDayFillLight == 0.0` at night, isolated cabin layers, and Draw Calls / 1P Prims / VRAM strictly within **`core/GameConstants.gd`** ceilings, `0` self-culling, `0` orphan leaks). Captures `1280x720` (+ `19.5:9` for UI) screenshots across Garage, Cockpit 1P, Chase 3P, `45-deg` Oblique Urban/Open-Lot/Mountain-Pass Open Valley Vistas, **Mandatory Close-Up Wall & Static Vehicle/Machinery/Barge oblique sunlit shots**, Post-Origin-Rebase (`> 8 km`) `vn_parallax_interior` check, Day, Rain, and Night; computes luminance readability and inspects EVERY PNG via `read_file`. **Executive Producer MUST ALSO inspect every screenshot via `read_file` before sign-off.**
- **`qa-scenario-playtester` (Pillar 3 — `ADR-0005`):** Executes all 6 no-cheat exploratory/adversarial suites on Live Forward Mobile Vulkan (true route drive, chaotic 4-finger touch fuzzing, crash/tow/terrace-rescue/livery torture loop, road-seam/mountain-pass/origin-rebase/terminal anti-stuck sweep, 4-profile save/offline/DLC matrix, anomaly PNG & repro logs).
- **Mandatory Producer Watchdog Timer (`ADR-0003`):** Immediately arm `schedule(DurationSeconds=480, TimerCondition="any")` alongside QA dispatch and apply the 8-minute rescue protocol if triggered.

## Step 3: Surgical Fix Loop & Mandatory Living Context Sync (`ADR-0007`)
- If ANY of the 3 QA pillars returns `BLOCK`, log every `P0`/`P1` ticket in `docs/studio/BUG_LEDGER.md`, dispatch surgical fixes to the exact owning department via `send_message`, re-run tests, and re-submit to blocking QA pillar(s) until `0` open `P0`/`P1`.
- **Mandatory Context & Ledger Update (Every Release — Zero Context Loss):**
  1. Update `docs/studio/PROJECT_STATE.md` (new version, real `.ipa`/`assets/` MB vs `100/125/150 MB`, shipped features, open P2s, next milestone).
  2. Update `docs/studio/ARCHITECTURE_MAP.md` and `docs/studio/MAP_PRODUCTION_STANDARD.md` (`connector_out` table & asset counts).
  3. Update `docs/studio/BUG_LEDGER.md`, `docs/studio/SPRINT_BOARD.md` (proactively archive older Done records into `docs/studio/ARCHIVE/` whenever caps are approached), `ROADMAP.md`, `dlc_manifest.json`, and affected `docs/studio/contracts/*.md`.
  4. Re-run `python -B tools/ci/static_audit.py` to confirm Context Freshness & Rule Consistency Gates pass with `0` errors.

## Step 4: Release, Post-Approval Pruning & Live Distribution Verification (When Approved)
1. Confirm `git status` has zero stray scratch files, zero QA PNG dumps inside `assets/`, zero signing secrets, and zero scripts inside `assets/packs/`. After Founder sign-off, optionally prune approved archived raw captures from `_staging/` via `python tools/studio/cleanup_staging.py --dry-run` (`staging_archived: true`).
2. Commit cleanly on `main`, create annotated tag `vX.Y.Z`, and push `origin main` + `origin vX.Y.Z` (only when Founder requests release).
3. Monitor GitHub Actions via `schedule` timers (never shell `sleep`):
   - `Headless QA & 0-Emoji Verification` (`completed / success`)
   - **Stage 1 (Market Test):** `Build iOS Unsigned IPA (SideStore)` + `Build Android APK (arm64-v8a)` (`completed / success`, both `< 150 MB`, live HTTP `200` byte-verified).
   - **Stage 2 (Commercial):** Signed App Store `.ipa` & Google Play `.aab` validation.
4. Sync any CI feed commit (`apps.json` / `dlc_manifest.json`) locally via `git pull --ff-only origin main`.
