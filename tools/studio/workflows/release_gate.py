"""Reusable Antigravity run_workflow: 4-Pillar Independent Release Gate QA (Bus Simulator Viet Nam)."""

REPO = r"C:\BusSimulatorVietNam"
target_version = str(args.get("target_version") or "next")
base_ref = str(args.get("base_ref") or "HEAD")
scratch_dir = str(args.get("scratch_dir") or "")
quick_visual_mode = bool(args.get("quick_visual_mode") or False)

TICKET_SCHEMA = {
    "type": "object",
    "properties": {
        "id": {"type": "string"},
        "severity": {"type": "string", "enum": ["P0", "P1", "P2"]},
        "location": {"type": "string"},
        "owner": {"type": "string"},
        "summary": {"type": "string"},
        "repro_or_fix": {"type": "string"},
    },
    "required": ["id", "severity", "location", "owner", "summary", "repro_or_fix"],
}

QA_REPORT_SCHEMA = {
    "type": "object",
    "properties": {
        "verdict": {"type": "string", "enum": ["PASS", "PASS_WITH_P2", "BLOCK"]},
        "summary": {"type": "string"},
        "metrics": {"type": "object"},
        "tickets": {"type": "array", "items": TICKET_SCHEMA},
        "evidence": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["verdict", "summary", "tickets", "evidence"],
}

phase(f"Phase 1: Automated Static, Shader/Package & Import Baseline ({target_version})")
baseline_cmd = (
    f"$r = '{REPO}'; "
    "python -B \"$r\\tools\\ci\\static_audit.py\"; "
    "Write-Host \"STATIC_EXIT=$LASTEXITCODE\"; "
    "if (Test-Path \"$r\\tools\\qa\\qa_package_shader_audit.py\") { "
    "python -B \"$r\\tools\\qa\\qa_package_shader_audit.py\"; "
    "Write-Host \"PKG_SHADER_EXIT=$LASTEXITCODE\" }; "
    "$runner = \"$r\\tools\\ci\\run_godot_guarded.ps1\"; "
    "& $runner -ProjectPath $r -TimeoutSec 120 -GodotArgs @('--headless','--import','--quit'); "
    "Write-Host \"IMPORT_EXIT=$LASTEXITCODE\""
)
baseline_out = await call_tool(
    "run_command",
    CommandLine=baseline_cmd,
    WaitMsBeforeAsync=10000,
    NotificationTimeoutSeconds=180,
    toolSummary="Run BSVN static, shader/package and import baseline",
)
log("Baseline output (tail):", baseline_out[-2000:])

mode_label = "Quick-Visual (Backend/CI Only)" if quick_visual_mode else "Full 4-Pillar Mobile-Only"
phase(f"Phase 2: Parallel 4-Pillar Independent QA — {mode_label} ({target_version})")
scratch_note = (
    f"Write temporary probe scripts or PNG captures strictly inside: {scratch_dir}"
    if scratch_dir
    else "Write temporary scripts/PNGs strictly inside your assigned scratch directory, never inside the repo."
)

code_prompt = (
    f"Perform a full read-only Pillar 1 Release Gate audit for Bus Simulator Viet Nam {target_version} at {REPO} "
    f"(inspect git diff against {base_ref}). Read core/GameConstants.gd (sole numeric SSOT), "
    "docs/studio/{PROJECT_STATE,ARCHITECTURE_MAP,MAP_PRODUCTION_STANDARD}.md, docs/studio/contracts/*.md, and BUG_LEDGER.md first. "
    "Run `python -B tools/ci/static_audit.py` and `python -B tools/qa/qa_package_shader_audit.py` (plus shader_and_mobile_guard.py): "
    "verify Metal iOS & Adreno/Mali GLES3 shader portability (pow(0), >60km float32 hash, monotonic smoothstep, sampler/varying caps), "
    "Android/iOS export permissions/min_ios>=16.0/privacy/apps.json/dlc_manifest.json SHA-256/bytes, 100% Mobile-Only Asset-Only .pck, "
    "[AUDIO_DSP] static guard, Zero-PC-Branch Guard outside GameConstants.allow_dev_desktop_input(), leaks, input routing, "
    "GDScript 500/800 & Thin Facade <=400L ceilings, Context Freshness, Rule Consistency, VI/EN parity, and report Shared-Engine Blast Radius "
    "(required seg_prev regressions for Pillar 4). NEVER modify any file in the repo. Return strict JSON via finish."
)

gameplay_prompt = (
    f"Perform a full read-only Pillar 2 Mobile Runtime Technical QA (ADR-0004 + ADR-0005 Rev 2) for Bus Simulator Viet Nam {target_version} at {REPO}. "
    "Read core/GameConstants.gd first and defer ALL Draw Call, 1P Prims, VRAM, shadow, night-lighting, and audio limits strictly to core/GameConstants.gd SSOT. "
    "Invoke Godot strictly via tools/ci/run_godot_guarded.ps1 running reusable harness tools/qa/qa_mobile_perf_ui_audio.gd under 100% Mobile Profile "
    "(medium, 0.70 scale, 1024 shadow, 160x320 /3 mirrors): verify driving physics/mountain-pass retarder/pause/touch/gyro, uncapped VSync-OFF 5-state FPS & "
    "Night-Lighting Optimization Gate + Multi-Sector VRAM Creep Soak (sequential sectors + 3x Route<->Garage loop, 0 orphans), "
    "GLES3 Android Compatibility Smoke (--rendering-driver opengl3 --rendering-method gl_compatibility: 0 shader/crash/leak errors), "
    "4-Aspect Mobile Safe-Area UX Matrix (19.5:9 iPhone 1560x720, 20:9 Android 1600x720, 16:9 1280x720, 4:3 iPad 1024x768 x VI/EN x hud_scale 1.00/1.30 + FullMap 0.6x/1.8x, "
    "inspect EVERY UI PNG via read_file), and 2-Layer Audio/DSP ([AUDIO_DSP] + Live WASAPI / Dummy fallback <= GameConstants.QA_AUDIO_PEAK_MAX_DB, RPM sweep, "
    "3 VN horns, rain, 1580 Hz 1P LPF, Pause <-55 dB, MenuBgm 0 leaks). "
    f"{scratch_note} NEVER modify any production file. Return strict JSON via finish."
)

scenario_prompt = (
    f"Perform a full read-only Pillar 3 Exploratory & Adversarial Scenario Playtest (ADR-0005 Rev 2) for Bus Simulator Viet Nam {target_version} at {REPO}. "
    "Read core/GameConstants.gd (SSOT) first. Invoke Godot via tools/ci/run_godot_guarded.ps1 on Live Forward Mobile Vulkan using reusable mobile-touch driver "
    "tools/qa/qa_scenario_driver.gd (100% InputEventScreenTouch/Drag + DEVICE_ID_EMULATION + VM anti-auto-pause) and tools/qa/run_cold_start_dlc_test.py. "
    "Run Suites S1..S7 (true no-cheat route drive, 4-finger mobile touch fuzzing, crash/tow/livery torture loop, road-seam/mountain-pass/origin-rebase/terminal "
    "anti-stuck sweep, 4-profile save/offline/DLC matrix, S5b Cold-Start DLC HTTP Hot-Mount into rt01 without restart, S6 anomaly PNGs inspected via read_file, "
    "and S7 Traffic AI deadlock <0.2 m/s >12s & VND economy exploit hunt). Back up & restore user:// files on exit. "
    f"{scratch_note} NEVER modify any production file. Return strict JSON via finish."
)

if quick_visual_mode:
    visual_prompt = (
        f"Perform a read-only Pillar 4 Quick-Visual Sanity Gate (quick_visual_mode=True, pure backend/CI check) for Bus Simulator Viet Nam {target_version} at {REPO} "
        f"(inspect git diff against {base_ref}). First verify ZERO map, art, shader, rendering, lighting, vehicle, or UI assets changed; "
        "if ANY visual/map/shader/UI file changed, AUTOMATICALLY escalate to the FULL Pillar 4 inspection (100% raycast sweep, Street View 1:1, dual-scale close-ups, "
        "seg_prev regressions, and 6-Criteria Rev 6.6 Rubric via tools/qa/qa_world_raycast_audit.gd). Otherwise run a quick Live Forward Mobile Vulkan boot + raycast sanity "
        "check via tools/ci/run_godot_guarded.ps1 against core/GameConstants.gd thresholds and inspect captured PNG(s) via read_file. "
        f"{scratch_note} NEVER modify any production file. Return strict JSON via finish."
    )
else:
    visual_prompt = (
        f"Perform a full read-only Pillar 4 3D World Integrity, Street View Fidelity & Visual Art QA (ADR-0004 + ADR-0005 Rev 2 + ADR-0008 Rev 6.6) "
        f"for Bus Simulator Viet Nam {target_version} at {REPO} (inspect git diff against {base_ref}). Read core/GameConstants.gd (sole numeric SSOT) and "
        "docs/studio/{PROJECT_STATE,ARCHITECTURE_MAP,MAP_PRODUCTION_STANDARD}.md first. Invoke Godot via tools/ci/run_godot_guarded.ps1 on Live Forward Mobile Vulkan "
        "running reusable harness tools/qa/qa_world_raycast_audit.gd: execute 100% placed props/foliage/poles/buildings raycast vs DemNearTerrain/DemFarVistaSkirt/lot_grid "
        "(P1 BLOCK on float > GameConstants.QA_WORLD_RAYCAST_FLOAT_P1_M, foliage piercing paved lot/asphalt, or terrain/wall foot gap > GameConstants.QA_WORLD_RAYCAST_SLOPE_GAP_P1_M); "
        "perform 1:1 Street View field comparison against _staging/geo/streetview_* via read_file; execute 360-deg blind-spot hunt & dual-scale Rev 6.6 sunlit wall/vehicle "
        "close-ups at BOTH mobile medium (0.70) AND high (0.80)/1.00; capture mandatory 2 seg_prev regression viewpoints whenever shared engine/map assets changed; "
        "grade all 6 Criteria of the Rev 6.6 Visual Realism Rubric + luminance + LUT/Highland Mist harmony + ADR-0006 neutrality; inspect EVERY PNG via read_file and list "
        "exact absolute paths for Executive Producer dual inspection. "
        f"{scratch_note} NEVER modify any production file. Return strict JSON via finish."
    )

qa_jobs = [
    ("qa-code-auditor", f"Pillar 1 Code & Mobile Package QA ({target_version})", code_prompt),
    ("qa-gameplay-tester", f"Pillar 2 Mobile Runtime Technical QA ({target_version})", gameplay_prompt),
    ("qa-scenario-playtester", f"Pillar 3 Adversarial Scenario QA ({target_version})", scenario_prompt),
    ("qa-visual-world-inspector", f"Pillar 4 Visual World Inspector QA ({target_version})", visual_prompt),
]

code_report, gameplay_report, scenario_report, visual_report = await parallel(
    qa_jobs,
    lambda item: agent(
        prompt=item[2],
        schema=QA_REPORT_SCHEMA,
        role=item[1],
        type_name=item[0],
        workspace="inherit",
    ),
)

phase("Phase 3: 4-Pillar Gate Verdict")
all_tickets = (
    (code_report.get("tickets") or [])
    + (gameplay_report.get("tickets") or [])
    + (scenario_report.get("tickets") or [])
    + (visual_report.get("tickets") or [])
)
blocking = [t for t in all_tickets if t.get("severity") in ("P0", "P1")]
verdicts = [
    code_report.get("verdict"),
    gameplay_report.get("verdict"),
    scenario_report.get("verdict"),
    visual_report.get("verdict"),
]
overall = "BLOCK" if (blocking or "BLOCK" in verdicts) else ("PASS_WITH_P2" if all_tickets else "PASS")

finish({
    "target_version": target_version,
    "quick_visual_mode": quick_visual_mode,
    "overall_verdict": overall,
    "blocking_count": len(blocking),
    "code_audit": code_report,
    "live_gameplay": gameplay_report,
    "scenario_playtest": scenario_report,
    "visual_world_inspector": visual_report,
})
