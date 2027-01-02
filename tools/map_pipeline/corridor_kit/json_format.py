"""Deterministic compact-per-entry JSON formatter for route manifests & sector payloads.

Formats top-level route/sector metadata cleanly across multi-line 2-space indented keys
while rendering every element of record lists (`buildings`, `props`, `foliage`,
`control_points`, `nodes`, `edges`, `paved_lots`, `landuse_zones`, `overhead_wires`,
`pois`, `rumble_strips`, `mountain_pass_spans`, `horizon_25d_ribbons`, `rows_s_to_n`,
`survey_evidence.*.streetview_sha256_samples`, etc.) and compact keyed dicts (such as
`route_manifest.json` `zones`) on one readable single line per entry.

Zero external dependencies (pure Python stdlib). 100% semantically lossless (`json.loads`
round-trip identical) with UTF-8 (`ensure_ascii=False`) and trailing LF (`\\n`).
"""

from __future__ import annotations

import json
import os
from typing import Any

_COMPACT_SEPS = (", ", ": ")
_MAX_INLINE_DICT_CHARS = 110
_MAX_INLINE_PRIM_LIST_CHARS = 110


def _dumps_compact(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=_COMPACT_SEPS)


def _is_record_list(seq: list[Any]) -> bool:
    return bool(seq) and isinstance(seq[0], (dict, list))


def _should_expand_dict(mapping: dict[str, Any], depth: int) -> bool:
    if not mapping:
        return False
    if depth == 0:
        return True
    if depth == 1:
        for val in mapping.values():
            if isinstance(val, dict) and val:
                return True
            if isinstance(val, list) and _is_record_list(val):
                return True
        return len(_dumps_compact(mapping)) > _MAX_INLINE_DICT_CHARS
    if depth == 2:
        # Expand per-km survey_evidence entries (contain streetview_sha256_samples list of dicts)
        # and small nested dict containers like road_graph.sector_connectors, while keeping
        # flat keyed items like route_manifest.zones[*] on 1 compact line each.
        if all(isinstance(val, dict) for val in mapping.values()) and len(mapping) <= 4:
            return True
        for val in mapping.values():
            if isinstance(val, list) and _is_record_list(val):
                return True
        return False
    return False


def _format_list(seq: list[Any], depth: int) -> str:
    if not seq:
        return "[]"
    indent = "  " * depth
    child_indent = "  " * (depth + 1)
    if _is_record_list(seq):
        lines = [f"{child_indent}{_dumps_compact(elem)}" for elem in seq]
        return "[\n" + ",\n".join(lines) + f"\n{indent}]"
    inline = _dumps_compact(seq)
    if len(inline) <= _MAX_INLINE_PRIM_LIST_CHARS:
        return inline
    lines = [f"{child_indent}{_dumps_compact(elem)}" for elem in seq]
    return "[\n" + ",\n".join(lines) + f"\n{indent}]"


def _format_value(value: Any, depth: int) -> str:
    if isinstance(value, dict):
        if not value:
            return "{}"
        if not _should_expand_dict(value, depth):
            return _dumps_compact(value)
        indent = "  " * depth
        child_indent = "  " * (depth + 1)
        items = [
            f"{child_indent}{json.dumps(str(k), ensure_ascii=False)}: {_format_value(v, depth + 1)}"
            for k, v in value.items()
        ]
        return "{\n" + ",\n".join(items) + f"\n{indent}}}"
    if isinstance(value, list):
        return _format_list(value, depth)
    return json.dumps(value, ensure_ascii=False)


def dump_compact_route_json(data: dict[str, Any]) -> str:
    """Serialize a route manifest or sector payload to compact-per-entry JSON with trailing LF."""
    if not isinstance(data, dict):
        raise TypeError(f"Expected dict root for route/sector JSON, got {type(data).__name__}.")
    return _format_value(data, 0) + "\n"


def write_compact_route_json(path: str, data: dict[str, Any]) -> None:
    """Atomically write compact-per-entry UTF-8 JSON (LF line endings, skips write if byte-identical)."""
    text_out = dump_compact_route_json(data)
    raw_bytes = text_out.encode("utf-8")
    if os.path.isfile(path):
        try:
            with open(path, "rb") as existing:
                if existing.read() == raw_bytes:
                    return
        except OSError:
            pass
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp_path = f"{path}.tmp.{os.getpid()}"
    try:
        with open(tmp_path, "wb") as f:
            f.write(raw_bytes)
            f.flush()
        os.replace(tmp_path, path)
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
