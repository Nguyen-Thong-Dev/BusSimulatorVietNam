"""Reusable Antigravity run_workflow: Sharded 3-Phase Parallel Wave Dispatch (ADR-0007, up to 12 workers)."""

import re

REPO = r"C:\BusSimulatorVietNam"
wave_name = str(args.get("wave_name") or "BSVN Studio Sharded Wave")
tasks = args.get("tasks") or []

if not isinstance(tasks, list) or not (1 <= len(tasks) <= 12):
    raise ValueError(
        f"tasks must contain 1..12 items (ADR-0007 sharded limit); "
        f"got {len(tasks) if isinstance(tasks, list) else type(tasks).__name__}"
    )

ALLOWED_TYPES = {
    "ld-route-designer",
    "art-blender-lead",
    "eng-vehicle-physics",
    "eng-world-traffic",
    "eng-ux-av",
    "eng-platform-devops",
    "qa-code-auditor",
    "qa-gameplay-tester",
    "qa-scenario-playtester",
    "self",
}


def _norm(p: str) -> str:
    s = str(p).strip().replace("\\", "/").lstrip("./")
    if s.endswith("/**"):
        s = s[:-2]
    if s.endswith("/*"):
        s = s[:-1]
    return s.lower()


def _overlaps(a: str, b: str) -> bool:
    if not a or not b:
        return True
    if a == b:
        return True
    if a.endswith("/") and b.startswith(a):
        return True
    if b.endswith("/") and a.startswith(b):
        return True
    return False


def _matches_any(rel_path: str, wl_norms: list) -> bool:
    np = _norm(rel_path)
    for w in wl_norms:
        if not w:
            continue
        if np == w:
            return True
        if w.endswith("/") and np.startswith(w):
            return True
    return False


def _parse_porcelain_paths(raw_output: str) -> set:
    paths = set()
    for line in str(raw_output or "").splitlines():
        if len(line) < 4:
            continue
        m = re.match(r"^[ MADRCU?!]{2}\s+(.+)$", line)
        if not m:
            continue
        entry = m.group(1).strip()
        if " -> " in entry:
            entry = entry.split(" -> ", 1)[1].strip()
        entry = entry.strip('"').replace("\\", "/")
        if entry:
            paths.add(entry)
    return paths


phase(f"{wave_name}: Preflight Disjoint Whitelist, Sharding & Blender Lock Check")
blender_holders = []
normalized_lists = []
all_allowed_norms = []
seen_roles = set()

for idx, t in enumerate(tasks):
    role = str(t.get("role") or f"Worker-{idx + 1}").strip()
    if role in seen_roles:
        raise ValueError(f"Duplicate worker role '{role}'; assign distinct Role titles when sharding a department.")
    seen_roles.add(role)

    tname = str(t.get("type_name") or "self")
    if tname not in ALLOWED_TYPES:
        raise ValueError(f"Task '{role}' has unsupported type_name '{tname}'")

    # Single Blender MCP lock: art-blender-lead defaults to uses_blender=True unless explicitly opted out for non-Blender tasks
    uses_blender = t.get("uses_blender")
    if uses_blender is None:
        uses_blender = (tname == "art-blender-lead")
    if bool(uses_blender):
        blender_holders.append(role)

    wl = t.get("write_whitelist") or []
    if not isinstance(wl, list) or not wl:
        raise ValueError(f"Task '{role}' must declare a non-empty write_whitelist list")
    norms = [_norm(p) for p in wl]
    normalized_lists.append((role, norms))
    all_allowed_norms.extend(norms)

if len(blender_holders) > 1:
    raise ValueError(f"Single Blender MCP lock violated by: {blender_holders}")

for i in range(len(normalized_lists)):
    r1, l1 = normalized_lists[i]
    for j in range(i + 1, len(normalized_lists)):
        r2, l2 = normalized_lists[j]
        for p1 in l1:
            for p2 in l2:
                if _overlaps(p1, p2):
                    raise ValueError(f"Overlapping Write Whitelist between '{r1}' ({p1}) and '{r2}' ({p2})")

log(f"Preflight PASSED: {len(tasks)} disjoint sharded worker(s), blender_holders={blender_holders}")

# Capture pre-wave dirty git paths so post-wave audit checks only files modified/created during this Wave
pre_status_raw = await call_tool(
    "run_command",
    CommandLine=f"git -C '{REPO}' status --porcelain",
    WaitMsBeforeAsync=8000,
    toolSummary="Snapshot pre-wave git status",
)
pre_dirty = _parse_porcelain_paths(pre_status_raw)

WORKER_SCHEMA = {
    "type": "object",
    "properties": {
        "status": {"type": "string", "enum": ["DONE", "BLOCKED"]},
        "files_changed": {"type": "array", "items": {"type": "string"}},
        "line_counts": {"type": "object"},
        "summary": {"type": "string"},
        "checks_run": {"type": "array", "items": {"type": "string"}},
        "notes_or_blockers": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["status", "files_changed", "summary", "checks_run"],
}


def _build_prompt(t: dict) -> str:
    wl = t.get("write_whitelist") or []
    wl_block = "\n".join(f"- {p}" for p in wl)
    return (
        f"You are executing Sharded Wave '{wave_name}' at {REPO}.\n"
        f"STRICT WRITE WHITELIST (do NOT modify, create, or delete any file outside this list):\n{wl_block}\n\n"
        "ADR-0007 MODULARITY & QUALITY RULES:\n"
        "- Target <= 500 lines (hard cap <= 800 lines) for every new or refactored .gd file.\n"
        "- Do NOT touch Thin Facades or neighbor modules outside your Write Whitelist.\n"
        "- Enforce 0-Emoji Gate, ADR-0003 guarded Godot execution (NotificationTimeoutSeconds 120-300), and 0 leaks.\n\n"
        f"TASK:\n{t.get('prompt', '')}\n\n"
        "Return strict JSON via finish including exact files_changed, line_counts for edited .gd files, and checks_run."
    )


phase(f"{wave_name}: Phase 1 Parallel Shard Execution ({len(tasks)} worker(s), model=inherit)")
results = await parallel(
    tasks,
    lambda t: agent(
        prompt=_build_prompt(t),
        schema=WORKER_SCHEMA,
        role=str(t.get("role") or "Wave Worker"),
        type_name=str(t.get("type_name") or "self"),
        workspace="inherit",
    ),
)

phase(f"{wave_name}: Phase 2 Post-Wave Git Diff Write-Whitelist Audit")
post_status_raw = await call_tool(
    "run_command",
    CommandLine=f"git -C '{REPO}' status --porcelain",
    WaitMsBeforeAsync=8000,
    toolSummary="Audit post-wave git diff against whitelist",
)
post_dirty = _parse_porcelain_paths(post_status_raw)
newly_touched = sorted(post_dirty - pre_dirty)
unauthorized_files = [p for p in newly_touched if not _matches_any(p, all_allowed_norms)]

worker_violations = []
for (role, norms), res in zip(normalized_lists, results):
    reported = (res or {}).get("files_changed") or []
    bad = [p for p in reported if not _matches_any(p, norms)]
    if bad:
        worker_violations.append({"role": role, "out_of_whitelist_reported": bad})

whitelist_passed = (len(unauthorized_files) == 0) and (len(worker_violations) == 0)
log(
    f"Post-Wave Whitelist Audit: passed={whitelist_passed}, "
    f"newly_touched={len(newly_touched)}, unauthorized={unauthorized_files}, "
    f"worker_violations={worker_violations}"
)

finish({
    "wave_name": wave_name,
    "worker_count": len(tasks),
    "whitelist_audit": {
        "passed": whitelist_passed,
        "newly_touched_files": newly_touched,
        "unauthorized_files": unauthorized_files,
        "worker_violations": worker_violations,
    },
    "results": results,
})
