#!/usr/bin/env python3
"""Stage A Street View Archiver & SHA-256 Survey Evidence Builder (ADR-0008 Rev 6.1).

Pure Python stdlib (zero PIL/NumPy) utility to validate, normalize/copy, and hash
Stage A Mapillary 360-deg + Fishbone captures into _staging/geo/streetview_<seg>_<km>/
and output a ready-to-paste survey_evidence JSON snippet.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import struct
import sys
from typing import Any

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
IMAGE_EXTS = (".png", ".jpg", ".jpeg")
JPEG_SOF_MARKERS = {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}
DEFAULT_FLANK_ORDER = ("fwd", "right", "opp", "left")
FLANK_ALIASES = {
    "fwd": "fwd", "forward": "fwd", "front": "fwd",
    "right": "right", "r": "right",
    "opp": "opp", "opposite": "opp", "back": "opp", "rear": "opp", "rev": "opp",
    "left": "left", "l": "left",
}
MAINLINE_STEM_RE = re.compile(r"^((?:s|stop)\d+)_(fwd|left|right|opp|v\d+)$", re.IGNORECASE)
FISHBONE_STEM_RE = re.compile(r"^(fb[a-z0-9_-]*?)_(fwd|left|right|opp|v\d+)$", re.IGNORECASE)
NAMED_FLANK_RE = re.compile(r"_(fwd|left|right|opp)$", re.IGNORECASE)
V_INDEX_RE = re.compile(r"_v(\d+)$", re.IGNORECASE)


def read_image_size(fpath: str) -> tuple[int, int] | None:
    """Pure-stdlib PNG/JPEG dimension reader matching pre_tool_guard.py / static_audit.py."""
    try:
        with open(fpath, "rb") as f:
            head = f.read(24)
            if len(head) >= 24 and head[:8] == b"\x89PNG\r\n\x1a\n" and head[12:16] == b"IHDR":
                w, h = struct.unpack(">II", head[16:24])
                return (int(w), int(h)) if w > 0 and h > 0 else None
            if len(head) < 2 or head[:2] != b"\xff\xd8":
                return None
            f.seek(2)
            while b := f.read(1):
                if b != b"\xff":
                    continue
                while b == b"\xff":
                    b = f.read(1)
                    if not b:
                        return None
                marker = b[0]
                if marker in (0xD8, 0xD9, 0x01) or (0xD0 <= marker <= 0xD7):
                    continue
                seg_len_raw = f.read(2)
                if len(seg_len_raw) < 2:
                    return None
                seg_len = struct.unpack(">H", seg_len_raw)[0]
                if seg_len < 2:
                    return None
                if marker in JPEG_SOF_MARKERS:
                    sof = f.read(5)
                    if len(sof) < 5:
                        return None
                    _, h, w = struct.unpack(">BHH", sof)
                    return (int(w), int(h)) if w > 0 and h > 0 else None
                f.seek(seg_len - 2, os.SEEK_CUR)
    except OSError:
        return None
    return None


def compute_sha256(fpath: str) -> str:
    """Compute chunked 1 MiB lowercase SHA-256 hex digest of a file."""
    h = hashlib.sha256()
    with open(fpath, "rb") as f:
        while chunk := f.read(1048576):
            h.update(chunk)
    return h.hexdigest()


def _normalize_flank(raw: Any) -> str:
    return FLANK_ALIASES.get(str(raw or "").strip().lower(), "")


def _normalize_flank_order(raw_order: Any) -> tuple[str, ...]:
    if isinstance(raw_order, (list, tuple)) and raw_order:
        cleaned = tuple(_normalize_flank(x) for x in raw_order)
        if all(cleaned):
            return cleaned
    return DEFAULT_FLANK_ORDER


def _infer_flank(dst_name: str, src_name: str, idx: int, flank_order: tuple[str, ...]) -> str:
    stems = (os.path.splitext(os.path.basename(dst_name))[0], os.path.splitext(os.path.basename(src_name))[0])
    for stem in stems:
        if m_named := NAMED_FLANK_RE.search(stem):
            return _normalize_flank(m_named.group(1))
    for stem in stems:
        if m_v := V_INDEX_RE.search(stem):
            return flank_order[int(m_v.group(1)) % len(flank_order)]
    return flank_order[idx % len(flank_order)]


def _parse_stop_filename(
    fname: str, flank_order: tuple[str, ...], belt2_prefixes: tuple[str, ...]
) -> tuple[str, str, bool, str] | None:
    """Parse (stop_id, axis, is_belt2, flank) from sNN_* or fb*_* filenames."""
    stem = os.path.splitext(os.path.basename(fname))[0]
    if m := MAINLINE_STEM_RE.match(stem):
        return m.group(1).lower(), "mainline", False, _infer_flank(stem, stem, 0, flank_order)
    if m := FISHBONE_STEM_RE.match(stem):
        stop_id = m.group(1).lower()
        is_b2 = any(stop_id.startswith(p) for p in belt2_prefixes)
        return stop_id, ("belt2" if is_b2 else "side_road"), is_b2, _infer_flank(stem, stem, 0, flank_order)
    return None


def _spread_order(items: list[dict[str, Any]], offset: int = 0) -> list[dict[str, Any]]:
    """Order items by endpoints then midpoints, shifted by offset to span distinct stops."""
    n = len(items)
    if n <= 2:
        return list(items) if offset % 2 == 0 else list(reversed(items))
    picked, seen, queue = [0, n - 1], {0, n - 1}, [(0, n - 1)]
    while queue:
        lo, hi = queue.pop(0)
        mid = (lo + hi) // 2
        if mid not in seen:
            seen.add(mid)
            picked.append(mid)
            queue.extend([(lo, mid), (mid, hi)])
    ordered = [items[i] for i in picked]
    rot = offset % n
    return ordered[rot:] + ordered[:rot]


def select_balanced_samples(
    records: list[dict[str, Any]], sample_count: int = 16
) -> list[dict[str, str]]:
    """Select up to sample_count unique files & SHA-256 digests balanced across flanks & Fishbone."""
    limit = int(sample_count)
    if limit <= 0 or not records:
        return []
    buckets: dict[tuple[str, str], list[dict[str, Any]]] = {
        (g, fl): [] for g in ("mainline", "fishbone") for fl in ("left", "right", "fwd", "opp")
    }
    for rec in sorted(records, key=lambda r: (str(r.get("stop_id", "")), str(r.get("file", "")))):
        grp = "fishbone" if str(rec.get("axis", "mainline")).lower() in ("side_road", "belt2") else "mainline"
        buckets[(grp, _normalize_flank(rec.get("flank")) or "fwd")].append(rec)

    keys = (
        ("mainline", "left"), ("mainline", "right"), ("mainline", "fwd"), ("mainline", "opp"),
        ("fishbone", "left"), ("fishbone", "right"), ("fishbone", "fwd"), ("fishbone", "opp"),
    )
    queues = [_spread_order(buckets[k], offset=(idx % 4)) for idx, k in enumerate(keys)]
    cursors, selected = [0] * len(queues), []
    seen_files: set[str] = set()
    seen_hashes: set[str] = set()

    while len(selected) < limit:
        progressed = False
        for qi, q in enumerate(queues):
            if len(selected) >= limit:
                break
            while cursors[qi] < len(q):
                rec = q[cursors[qi]]
                cursors[qi] += 1
                fname, digest = str(rec["file"]), str(rec["sha256"]).lower()
                if fname in seen_files or digest in seen_hashes:
                    continue
                seen_files.add(fname)
                seen_hashes.add(digest)
                selected.append({"file": fname, "sha256": digest, "flank": _normalize_flank(rec.get("flank")) or "fwd"})
                progressed = True
                break
        if not progressed:
            break
    return selected


def _resolve_manifest_entries(
    src_dir: str, manifest: dict[str, Any]
) -> tuple[list[dict[str, Any]], list[str]]:
    """Expand Mode A (stops) or Mode B (files / auto_detect) into normalized capture entries."""
    errors: list[str] = []
    flank_order = _normalize_flank_order(manifest.get("default_flank_order"))
    b2_prefs = tuple(str(p).strip().lower() for p in (manifest.get("belt2_prefixes") or []) if str(p).strip())
    entries: list[dict[str, Any]] = []

    def _add(stop_id: str, axis: str, b2_flag: bool, src_rel: str, dst_name: str, flank: str) -> None:
        if axis not in ("mainline", "side_road", "belt2"):
            errors.append(f"stop '{stop_id}' invalid axis '{axis}'.")
            return
        is_b2 = axis == "belt2" or b2_flag or any(stop_id.lower().startswith(p) for p in b2_prefs)
        entries.append({"stop_id": stop_id, "axis": axis, "is_belt2": is_b2, "src": src_rel, "dst": dst_name, "flank": flank})

    if isinstance(manifest.get("stops"), list):
        for s_idx, stop in enumerate(manifest["stops"]):
            if not isinstance(stop, dict):
                errors.append(f"stops[{s_idx}] must be a JSON object.")
                continue
            sid = str(stop.get("id") or f"s{s_idx + 1:02d}").strip()
            axis = str(stop.get("axis") or ("side_road" if sid.lower().startswith("fb") else "mainline")).strip().lower()
            views = stop.get("views")
            if not isinstance(views, list) or not views:
                errors.append(f"stop '{sid}' has no views.")
                continue
            for v_idx, v in enumerate(views):
                vd = {"src": v} if isinstance(v, str) else v
                if not isinstance(vd, dict) or not vd.get("src"):
                    errors.append(f"stop '{sid}' view[{v_idx}] missing 'src'.")
                    continue
                src_rel = str(vd["src"]).strip()
                ext = os.path.splitext(src_rel)[1].lower()
                dst_name = str(vd.get("dst") or f"{sid}_v{v_idx}{ext if ext in IMAGE_EXTS else '.png'}").strip()
                flank = _normalize_flank(vd.get("flank")) or _infer_flank(dst_name, src_rel, v_idx, flank_order)
                _add(sid, axis, bool(stop.get("belt2") or stop.get("is_belt2")), src_rel, dst_name, flank)
    elif isinstance(manifest.get("files"), dict) and manifest["files"]:
        for f_idx, (src_rel, spec) in enumerate(sorted(manifest["files"].items())):
            sd = {"dst": spec} if isinstance(spec, str) else (spec if isinstance(spec, dict) else {})
            dst_name = str(sd.get("dst") or os.path.basename(src_rel)).strip()
            parsed = _parse_stop_filename(dst_name, flank_order, b2_prefs) or _parse_stop_filename(src_rel, flank_order, b2_prefs)
            sid = str(sd.get("stop") or sd.get("stop_id") or (parsed[0] if parsed else f"s{f_idx + 1:02d}")).strip()
            axis = str(sd.get("axis") or (parsed[1] if parsed else ("side_road" if sid.lower().startswith("fb") else "mainline"))).strip().lower()
            flank = _normalize_flank(sd.get("flank")) or (parsed[3] if parsed else _infer_flank(dst_name, src_rel, f_idx, flank_order))
            _add(sid, axis, bool(sd.get("belt2") or sd.get("is_belt2") or (parsed and parsed[2])), str(src_rel).strip(), dst_name, flank)
    elif manifest.get("auto_detect"):
        if not os.path.isdir(src_dir):
            errors.append(f"Source directory not found: {src_dir}")
        else:
            for fn in sorted(os.listdir(src_dir)):
                if os.path.splitext(fn)[1].lower() in IMAGE_EXTS:
                    if parsed := _parse_stop_filename(fn, flank_order, b2_prefs):
                        _add(parsed[0], parsed[1], parsed[2], fn, fn, parsed[3])
    else:
        errors.append("Manifest must specify 'stops' (Mode A), 'files', or 'auto_detect': true (Mode B).")
    return entries, errors


def _format_streetview_dir(dst_dir: str) -> str:
    abs_dst = os.path.normpath(os.path.abspath(dst_dir))
    norm_repo = os.path.normcase(os.path.normpath(REPO_ROOT))
    if os.path.normcase(abs_dst).startswith(norm_repo + os.sep):
        return os.path.relpath(abs_dst, REPO_ROOT).replace("\\", "/")
    return dst_dir.replace("\\", "/")


def archive_streetview(
    src_dir: str,
    dst_dir: str,
    manifest: dict[str, Any] | str | os.PathLike[str],
    *,
    min_width: int = 800, min_height: int = 500, min_stops: int = 8,
    min_captures: int = 25, min_flank_left: int = 8, min_flank_right: int = 8,
    min_opposite: int = 4, min_side_road: int = 2, sample_count: int = 16,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Validate, copy/normalize, hash, and summarize Stage A Street View captures."""
    if isinstance(manifest, (str, os.PathLike)):
        with open(manifest, "r", encoding="utf-8") as mf:
            manifest_data = json.load(mf)
    else:
        manifest_data = manifest
    if not isinstance(manifest_data, dict):
        raise ValueError("Manifest root must be a JSON object.")

    entries, errors = _resolve_manifest_entries(src_dir, manifest_data)
    validated: list[dict[str, Any]] = []
    seen_dst: set[str] = set()

    for item in entries:
        dst_name = item["dst"]
        if not dst_name or "/" in dst_name or "\\" in dst_name or ".." in dst_name:
            errors.append(f"Invalid destination filename '{dst_name}'.")
            continue
        if dst_name.lower() in seen_dst:
            errors.append(f"Duplicate destination filename '{dst_name}'.")
            continue
        seen_dst.add(dst_name.lower())

        src_raw = item["src"]
        src_path = src_raw if os.path.isabs(src_raw) else os.path.join(src_dir, src_raw)
        if not os.path.isfile(src_path):
            errors.append(f"Missing source image: {src_path}")
            continue
        dims = read_image_size(src_path)
        if dims is None:
            errors.append(f"Invalid or corrupted PNG/JPEG image: {src_path}")
            continue
        if dims[0] < min_width or dims[1] < min_height:
            errors.append(f"Image '{src_raw}' too small ({dims[0]}x{dims[1]} < {min_width}x{min_height}).")
            continue
        validated.append({**item, "src_path": src_path, "file": dst_name, "sha256": compute_sha256(src_path)})

    stops_n = len({r["stop_id"] for r in validated})
    caps_n = len(validated)
    left_n = sum(r["flank"] == "left" for r in validated)
    right_n = sum(r["flank"] == "right" for r in validated)
    opp_n = sum(r["flank"] == "opp" for r in validated)
    sr_n = sum(r["axis"] in ("side_road", "belt2") for r in validated)
    b2_n = sum(bool(r["is_belt2"]) for r in validated)
    note = str(manifest_data.get("side_road_survey_note") or "").strip()

    for label, got, req in (
        ("stops", stops_n, min_stops), ("valid captures", caps_n, min_captures),
        ("left-flank captures", left_n, min_flank_left), ("right-flank captures", right_n, min_flank_right),
        ("opposite-direction captures", opp_n, min_opposite),
    ):
        if got < req:
            errors.append(f"Insufficient {label}: {got} < {req}.")
    if sr_n < min_side_road and len(note) < 20:
        errors.append(f"Fishbone gate failed: side_road_captures={sr_n} (< {min_side_road}) and no side_road_survey_note (>= 20 chars).")

    samples = select_balanced_samples(validated, sample_count=max(8, int(sample_count)))
    if len(samples) < 8:
        errors.append(f"Insufficient unique SHA-256 samples: {len(samples)} < 8 (check duplicate captures).")
    elif not {"left", "right"}.issubset({s["flank"] for s in samples}):
        errors.append(f"SHA-256 samples must cover both left & right flanks (got {sorted({s['flank'] for s in samples})}).")
    if errors:
        raise ValueError("Street View archive validation failed:\n  - " + "\n  - ".join(errors))

    if not dry_run:
        os.makedirs(dst_dir, exist_ok=True)
        for rec in validated:
            dst_path = os.path.join(dst_dir, rec["file"])
            if os.path.normcase(os.path.abspath(rec["src_path"])) != os.path.normcase(os.path.abspath(dst_path)):
                shutil.copy2(rec["src_path"], dst_path)

    evidence: dict[str, Any] = {
        "streetview_dir": _format_streetview_dir(dst_dir), "streetview_stops": stops_n,
        "streetview_captures": caps_n, "dual_flank_verified": True,
        "flank_left_captures": left_n, "flank_right_captures": right_n,
        "opposite_dir_captures": opp_n, "side_road_captures": sr_n,
        "belt2_axis_captures": b2_n, "streetview_sha256_samples": samples,
    }
    if note:
        evidence["side_road_survey_note"] = note
    return evidence


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Archive & validate Stage A Street View captures (ADR-0008 Rev 6.1).")
    for flag, kw in (
        ("--src", {"required": True}), ("--dst", {"required": True}), ("--manifest-json", {"required": True}),
        ("--out-evidence-json", {"default": ""}), ("--min-width", {"type": int, "default": 800}),
        ("--min-height", {"type": int, "default": 500}), ("--min-stops", {"type": int, "default": 8}),
        ("--min-captures", {"type": int, "default": 25}), ("--min-side-road", {"type": int, "default": 2}),
        ("--sample-count", {"type": int, "default": 16}), ("--dry-run", {"action": "store_true"}),
    ):
        p.add_argument(flag, **kw)
    args = p.parse_args(argv)
    try:
        evidence = archive_streetview(
            args.src, args.dst, args.manifest_json,
            min_width=args.min_width, min_height=args.min_height, min_stops=args.min_stops,
            min_captures=args.min_captures, min_side_road=args.min_side_road,
            sample_count=args.sample_count, dry_run=args.dry_run,
        )
    except (ValueError, OSError, json.JSONDecodeError) as exc:
        sys.stderr.write(f"[ERROR] {exc}\n")
        return 1
    rendered = json.dumps(evidence, ensure_ascii=False, indent=2) + "\n"
    if args.out_evidence_json:
        os.makedirs(os.path.dirname(os.path.abspath(args.out_evidence_json)) or ".", exist_ok=True)
        with open(args.out_evidence_json, "w", encoding="utf-8", newline="\n") as out_f:
            out_f.write(rendered)
    sys.stdout.write(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
