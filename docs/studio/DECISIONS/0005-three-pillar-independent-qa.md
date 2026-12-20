# ADR-0005: 3-Pillar Independent Read-Only QA Gate

- **Date:** 2026-12-20
- **Status:** Accepted

## Context
Self-testing by production engineers and happy-path unit probes routinely miss subtle state races, multi-finger touch conflicts, physics traps, and save/livery edge cases.

## Decision
Every version release gate requires binding `PASS` or `PASS_WITH_P2` sign-off (`0` open `P0`, `0` open `P1`) from **all three strictly read-only independent QA agents**, each holding full release veto power:
1. **`qa-code-auditor`:** Line-by-line diff/static/contract/shader/leak/store-compliance audit.
2. **`qa-gameplay-tester`:** Live Forward Mobile Vulkan physics, Draw Call (`< 350`), orphan leak (`0`), and `ADR-0004` visual/luminance inspection.
3. **`qa-scenario-playtester`:** 6 no-cheat exploratory & adversarial playtest suites (end-to-end route drive, 4-finger mobile touch fuzzing, crash/tow/livery torture loop, road-seam/mountain-pass/terminal anti-stuck sweep, 4-profile save/offline/DLC matrix, and anomaly PNG/repro capture).
