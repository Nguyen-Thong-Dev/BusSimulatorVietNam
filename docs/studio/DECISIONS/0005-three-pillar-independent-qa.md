# ADR-0005: Independent Read-Only QA Gate (3-Pillar -> 4-Pillar Rev 2)

- **Date:** 2026-12-20
- **Status:** Accepted (Amended Rev 2: 4-Pillar Independent Read-Only QA Gate & 100% Mobile-Only Unification)

## Context
Self-testing by production engineers and happy-path unit probes routinely miss subtle state races, multi-finger touch conflicts, physics traps, shader/package incompatibilities on mobile GPUs, 3D ground-snap/piercing anomalies, and save/livery/DLC edge cases.

## Original Decision (Rev 1 — 3 Pillars)
Initially established binding `PASS` / `PASS_WITH_P2` sign-off (`0` open `P0`, `0` open `P1`) from 3 read-only QA pillars (`qa-code-auditor`, `qa-gameplay-tester`, `qa-scenario-playtester`). As real-world Vietnam map sectors scaled under `ADR-0008 Rev 6.6`, overloading Pillar 2 with both mobile runtime technical benchmarks (FPS/VRAM/GLES3/UI/Audio) AND deep 3D world/Street View/close-up art audits diluted both disciplines.

## Rev 2 Addendum (4-Pillar Independent Read-Only QA Gate & 100% Mobile-Only Unification)
Effective immediately, every version release gate requires unanimous binding `PASS` or `PASS_WITH_P2` sign-off (`0` open `P0`, `0` open `P1`) from **all four strictly read-only independent QA pillars** (each holding full release veto power), executed under **100% Mobile-Only Runtime (Android & iOS)** with ALL numeric limits deferred strictly to **`core/GameConstants.gd`**:

1. **`qa-code-auditor` (Pillar 1 — Source, Shader & Mobile Package Auditor):**
   - Line-by-line diff, `static_audit.py`, contract/leak/Thin-Facade/Rule-Consistency/Zero-Drift audit.
   - Runs `tools/qa/qa_package_shader_audit.py` + `tools/ci/audit/shader_and_mobile_guard.py`: Metal iOS & Adreno/Mali GLES3 shader portability (`pow(0)`, float32 `> 60 km` hash, monotonic `smoothstep`, sampler/varying caps), Android (`INTERNET`/`ACCESS_NETWORK_STATE`, `arm64-v8a`) & iOS (`arm64`, `min_ios_version >= 16.0`, privacy strings, `7/7` empty signing placeholders), `apps.json`, `dlc_manifest.json` SHA-256/bytes, 100% Mobile-Only Asset-Only `.pck`, and `[AUDIO_DSP]` static guard.
   - **Zero-PC-Branch Guard:** Bans any new desktop graphics, export, or input branch outside `GameConstants.allow_dev_desktop_input()`.
   - **Shared-Engine Blast Radius Reporting:** Flags exact previous adjacent sector(s) (`seg_prev`) requiring regression inspection by Pillar 4 whenever shared world/shader/asset files change.
2. **`qa-gameplay-tester` (Pillar 2 — Mobile Runtime Technical QA):**
   - Runs reusable `tools/qa/qa_mobile_perf_ui_audio.gd` strictly under **100% Mobile Profile** (`medium`, `0.70` scale, `1024` shadow, `160x320` `/3` mirrors).
   - Verifies driving physics, mountain-pass retarder/thermal hold, pause freeze, touch/gyro controls, uncapped VSync-OFF 5-state FPS & Night-Lighting Gate + **Multi-Sector VRAM Creep Soak (`3x Route <-> Garage`)** vs `core/GameConstants.gd` (`0` orphans, `0` self-culling).
   - Runs **GLES3 Android Compatibility Smoke** (`--rendering-driver opengl3 --rendering-method gl_compatibility`: `0` shader/crash/leak errors).
   - Runs **4-Aspect Mobile Safe-Area UX Matrix** (`19.5:9` iPhone `1560x720`, `20:9` Android `1600x720`, `16:9` `1280x720`, `4:3` iPad `1024x768` x `VI`/`EN` x `hud_scale` `1.00`/`1.30` + FullMap `0.6x`/`1.8x`; dual `read_file` PNG inspection with Executive Producer).
   - Runs **2-Layer Audio & DSP Verification** (`[AUDIO_DSP]` + Live WASAPI / Dummy fallback: peak `<= GameConstants.QA_AUDIO_PEAK_MAX_DB`, RPM sweep, 3 VN horns, rain, `1580 Hz` 1P LPF, Pause `< -55 dB`, `MenuBgm` `0` leaks).
3. **`qa-scenario-playtester` (Pillar 3 — Adversarial Scenario Playtester):**
   - Runs reusable mobile-touch driver `tools/qa/qa_scenario_driver.gd` (100% `InputEventScreenTouch`/`Drag` + `DEVICE_ID_EMULATION` + VM anti-auto-pause) and `tools/qa/run_cold_start_dlc_test.py` across **Suites S1..S7**: no-cheat end-to-end route drive, 4-finger mobile touch fuzzing, crash/tow/livery torture loop, road-seam/mountain-pass/origin-rebase/terminal anti-stuck sweep, 4-profile save/offline/DLC matrix, **S5b Cold-Start DLC HTTP Hot-Mount** into `rt01` without restart, anomaly PNG/repro capture, and **S7 (`v0.3.0+` Ready) Traffic AI Deadlock (`< 0.2 m/s` > 12 s) & VND Economy Exploit Hunt**.
4. **`qa-visual-world-inspector` (Pillar 4 — 3D World Integrity, Street View Fidelity & Visual Art QA):**
   - Runs reusable `tools/qa/qa_world_raycast_audit.gd` on Live Forward Mobile Vulkan: 100% placed props/foliage/poles/buildings raycast vs rendered `DemNearTerrain` + `DemFarVistaSkirt` + `lot_grid` (`P1 BLOCK` on float `> GameConstants.QA_WORLD_RAYCAST_FLOAT_P1_M`, foliage piercing paved lot/asphalt, or slope/retaining-wall gap `> GameConstants.QA_WORLD_RAYCAST_SLOPE_GAP_P1_M`).
   - Performs 1:1 Street View field comparison (`_staging/geo/streetview_*`), 360-deg blind-spot hunt, dual-scale (`medium 0.70` + `high 0.80`/`1.00`) Rev 6.6 sunlit wall/vehicle close-ups, mandatory 2 `seg_prev` regression shots on shared changes, luminance + LUT/Highland Mist harmony + ADR-0006 neutrality, and the **6-Criteria Rev 6.6 Visual Realism Rubric**, with mandatory dual `read_file` sign-off alongside Executive Producer (`ADR-0004 Rev 3`).

### Scope & Workflow Integration
- Orchestrated in parallel by `tools/studio/workflows/release_gate.py` and `.agents/plugins/bsvn-studio/skills/release-gate-qa/SKILL.md`.
- **Full 4-Pillar verification** is mandatory on every map, art, shader, rendering, physics, or UI release. Optional `quick_visual_mode=True` is reserved strictly for pure backend/CI commits with zero visual/map/shader/UI diff (and automatically escalates if any visual file changed).
- Filename `0005-three-pillar-independent-qa.md` is intentionally preserved so historical ADR links remain unbroken.
