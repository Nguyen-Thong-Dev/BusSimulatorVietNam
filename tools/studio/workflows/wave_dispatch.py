"""Reusable Antigravity run_workflow: Disjoint-Whitelist Parallel Wave Dispatch (Bus Simulator Viet Nam)."""

wave_name = str(args.get("wave_name") or "BSVN Studio Wave")
tasks = args.get("tasks") or []

if not isinstance(tasks, list) or not (1 <= len(tasks) <= 10):
    raise ValueError(f"tasks must contain 1..10 items; got {len(tasks) if isinstance(tasks, list) else type(tasks).__name__}")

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


phase(f"{wave_name}: Preflight Whitelist & Blender Lock Check")
blender_holders = []
normalized_lists = []
for idx, t in enumerate(tasks):
    role = str(t.get("role") or f"Worker-{idx + 1}")
    tname = str(t.get("type_name") or "self")
    if tname not in ALLOWED_TYPES:
        raise ValueError(f"Task '{role}' has unsupported type_name '{tname}'")
    if tname == "art-blender-lead" or bool(t.get("uses_blender", False)):
        blender_holders.append(role)
    wl = t.get("write_whitelist") or []
    if not isinstance(wl, list):
        raise ValueError(f"Task '{role}' write_whitelist must be a list")
    normalized_lists.append((role, [_norm(p) for p in wl]))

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

log(f"Preflight PASSED: {len(tasks)} disjoint worker(s), blender_holders={blender_holders}")

WORKER_SCHEMA = {
    "type": "object",
    "properties": {
        "status": {"type": "string", "enum": ["DONE", "BLOCKED"]},
        "files_changed": {"type": "array", "items": {"type": "string"}},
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
        f"You are executing '{wave_name}' at C:\\BusSimulatorVietNam.\n"
        f"STRICT WRITE WHITELIST (do NOT modify any file outside this list):\n{wl_block}\n\n"
        f"TASK:\n{t.get('prompt', '')}\n\n"
        "Enforce 0-Emoji Gate, ADR-0003 guarded Godot execution, and return strict JSON via finish."
    )


phase(f"{wave_name}: Parallel Execution ({len(tasks)} worker(s))")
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

finish({"wave_name": wave_name, "results": results})
