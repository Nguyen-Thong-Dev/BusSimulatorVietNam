"""Reusable Antigravity run_workflow: 3-Pillar Independent Release Gate QA (Bus Simulator Viet Nam)."""

REPO = r"C:\BusSimulatorVietNam"
target_version = str(args.get("target_version") or "next")
base_ref = str(args.get("base_ref") or "HEAD")
scratch_dir = str(args.get("scratch_dir") or "")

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

phase(f"Phase 1: Automated Static & Import Baseline ({target_version})")
baseline_cmd = (
    f"$r = '{REPO}'; "
    "python \"$r\\tools\\ci\\static_audit.py\"; "
    "Write-Host \"STATIC_EXIT=$LASTEXITCODE\"; "
    "$runner = \"$r\\tools\\ci\\run_godot_guarded.ps1\"; "
    "& $runner -ProjectPath $r -TimeoutSec 120 -GodotArgs @('--headless','--import','--quit'); "
    "Write-Host \"IMPORT_EXIT=$LASTEXITCODE\""
)
baseline_out = await call_tool(
    "run_command",
    CommandLine=baseline_cmd,
    WaitMsBeforeAsync=10000,
    NotificationTimeoutSeconds=180,
    toolSummary="Run BSVN static audit and import gate",
)
log("Baseline output (tail):", baseline_out[-2000:])

phase(f"Phase 2: Parallel 3-Pillar Independent QA ({target_version})")
scratch_note = (
    f"Write temporary probe scripts or PNG captures strictly inside: {scratch_dir}"
    if scratch_dir
    else "Write temporary scripts/PNGs strictly inside your assigned scratch directory, never inside the repo."
)

code_prompt = (
    f"Perform a full read-only Release Gate source audit for Bus Simulator Viet Nam {target_version} at {REPO} "
    f"(inspect git diff against {base_ref}). Read docs/studio/PROJECT_STATE.md, ARCHITECTURE_MAP.md, docs/studio/contracts/*.md and BUG_LEDGER.md first. "
    "Run `python tools/ci/static_audit.py`, check leaks, input routing, shaders, GDScript 500/800 line ceilings, Context Freshness (<40KB + version sync), VI/EN parity, Asset-Only DLC, and commercial store compliance. "
    "NEVER modify any file in the repo. Return strict JSON via finish."
)
gameplay_prompt = (
    f"Perform a full read-only Live Gameplay & Visual QA (ADR-0004) for Bus Simulator Viet Nam {target_version} at {REPO}. "
    "Invoke Godot strictly via tools/ci/run_godot_guarded.ps1 on Live Forward Mobile Vulkan (--rendering-driver vulkan --rendering-method mobile). "
    "Verify driving physics, Draw Calls (< 350), orphan count (0), capture 1280x720 + 19.5:9 screenshots across Garage/Cockpit/Chase/Day/Rain/Night, "
    "compute luminance metrics, and inspect every PNG via read_file. "
    f"{scratch_note} NEVER modify any production file. Return strict JSON via finish."
)
scenario_prompt = (
    f"Perform a full read-only Exploratory & Adversarial Scenario Playtest (ADR-0005) for Bus Simulator Viet Nam {target_version} at {REPO}. "
    "Run all 6 no-cheat scenario suites on Live Forward Mobile Vulkan (true route drive, 4-finger mobile touch fuzzing, "
    "crash/tow/livery torture loop, road-seam/mountain-pass/terminal anti-stuck sweep, 4-profile save/offline/DLC matrix, anomaly PNGs). "
    f"{scratch_note} NEVER modify any production file. Return strict JSON via finish."
)

qa_jobs = [
    ("qa-code-auditor", f"Code Audit QA ({target_version})", code_prompt),
    ("qa-gameplay-tester", f"Live Gameplay QA ({target_version})", gameplay_prompt),
    ("qa-scenario-playtester", f"Scenario Playtest QA ({target_version})", scenario_prompt),
]

code_report, gameplay_report, scenario_report = await parallel(
    qa_jobs,
    lambda item: agent(
        prompt=item[2],
        schema=QA_REPORT_SCHEMA,
        role=item[1],
        type_name=item[0],
        workspace="inherit",
    ),
)

phase("Phase 3: 3-Pillar Gate Verdict")
all_tickets = (
    (code_report.get("tickets") or [])
    + (gameplay_report.get("tickets") or [])
    + (scenario_report.get("tickets") or [])
)
blocking = [t for t in all_tickets if t.get("severity") in ("P0", "P1")]
verdicts = [code_report.get("verdict"), gameplay_report.get("verdict"), scenario_report.get("verdict")]
overall = "BLOCK" if (blocking or "BLOCK" in verdicts) else ("PASS_WITH_P2" if all_tickets else "PASS")

finish({
    "target_version": target_version,
    "overall_verdict": overall,
    "blocking_count": len(blocking),
    "code_audit": code_report,
    "live_gameplay": gameplay_report,
    "scenario_playtest": scenario_report,
})
