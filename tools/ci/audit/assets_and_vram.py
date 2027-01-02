#!/usr/bin/env python3
"""ADR-0008 Rev 6.4/6.6 PBR Normal ([REV64_PBR_NORMAL]) & Base Traffic GLB ([REV64_VEHICLE_QUALITY]) Gates."""

import json
import os
import re

from audit.common import (
    REPO_ROOT,
    _strip_gd_comment,
    _strip_gd_comments,
    is_archived_tool_rel,
)

# ADR-0008 Rev 6.4 Hybrid 3D Base Traffic GLB Contract
REV64_REQUIRED_TRAFFIC_GLBS = (
    "traffic_vn_motorbike.glb",
    "traffic_vn_sedan.glb",
    "traffic_vn_suv_pickup.glb",
    "traffic_vn_box_truck.glb",
    "traffic_vn_flatbed_truck.glb",
    "traffic_vn_container_tractor.glb",
    "traffic_vn_coach_45.glb",
)


def _split_top_level_args(arg_str: str) -> list:
    parts = []
    depth = 0
    in_q = ""
    esc = False
    start = 0
    for i, ch in enumerate(arg_str):
        if esc:
            esc = False
            continue
        if in_q:
            if ch == "\\":
                esc = True
            elif ch == in_q:
                in_q = ""
            continue
        if ch in ("'", '"'):
            in_q = ch
        elif ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth = max(0, depth - 1)
        elif ch == "," and depth == 0:
            parts.append(arg_str[start:i].strip())
            start = i + 1
    tail = arg_str[start:].strip()
    if tail:
        parts.append(tail)
    return parts


def _scan_pbr_compiler_derive_normal(py_text: str, rel: str, errors: list) -> None:
    """Reject active non-comment calls to derive_normal_from_albedo(..., strength > 1.0)."""
    clean_lines = [_strip_gd_comment(ln) for ln in py_text.splitlines()]
    clean_code = "\n".join(clean_lines)
    pat = re.compile(r"\bderive_normal_from_albedo\s*\(")
    for m in pat.finditer(clean_code):
        prefix = clean_code[max(0, m.start() - 16):m.start()]
        is_def = bool(re.search(r"\bdef\s+$", prefix))
        i = m.end()
        depth = 1
        in_q = ""
        esc = False
        while i < len(clean_code) and depth > 0:
            ch = clean_code[i]
            if esc:
                esc = False
            elif in_q:
                if ch == "\\":
                    esc = True
                elif ch == in_q:
                    in_q = ""
            else:
                if ch in ("'", '"'):
                    in_q = ch
                elif ch == "(":
                    depth += 1
                elif ch == ")":
                    depth -= 1
            i += 1
        inner = clean_code[m.end():max(m.end(), i - 1)]
        lno = clean_code[:m.start()].count("\n") + 1

        if is_def:
            m_def = re.search(r"\bstrength\s*(?::\s*float)?\s*=\s*([-+]?\d+(?:\.\d+)?)", inner)
            if m_def and float(m_def.group(1)) > 1.0:
                errors.append(
                    f"[REV64_PBR_NORMAL] {rel}:{lno} def derive_normal_from_albedo default strength={m_def.group(1)} > 1.0 "
                    "(ADR-0008 Rev 6.4 bans raw high-strength luminance normals)"
                )
            continue

        m_kw = re.search(r"\bstrength\s*=\s*([-+]?\d+(?:\.\d+)?)", inner)
        if m_kw and float(m_kw.group(1)) > 1.0:
            errors.append(
                f"[REV64_PBR_NORMAL] {rel}:{lno} active call derive_normal_from_albedo(..., strength={m_kw.group(1)}) > 1.0 "
                "(ADR-0008 Rev 6.4 bans raw high-strength luminance normals)"
            )
            continue
        args = _split_top_level_args(inner)
        if len(args) >= 3:
            m_pos = re.match(r"^([-+]?\d+(?:\.\d+)?)$", args[2])
            if m_pos and float(m_pos.group(1)) > 1.0:
                errors.append(
                    f"[REV64_PBR_NORMAL] {rel}:{lno} active call derive_normal_from_albedo(..., {m_pos.group(1)}) strength > 1.0 "
                    "(ADR-0008 Rev 6.4 bans raw high-strength luminance normals)"
                )


def _check_rev64_pbr_normal_gate(errors: list, repo_root: str = REPO_ROOT) -> dict:
    """Enforce ADR-0008 Rev 6.4 [REV64_PBR_NORMAL] Hard CI Fail across imports, SectorAssetBatcher & PBR compilers."""
    hq_imports = 0
    for scan_dir in (
        os.path.join(repo_root, "assets", "world_vn", "textures"),
        os.path.join(repo_root, "assets", "models", "traffic"),
    ):
        if not os.path.isdir(scan_dir):
            continue
        for root_dir, dirnames, filenames in os.walk(scan_dir):
            dirnames.sort()
            for fn in sorted(filenames):
                if not fn.endswith("_normal.png.import"):
                    continue
                hq_imports += 1
                fp = os.path.join(root_dir, fn)
                rel = os.path.relpath(fp, repo_root).replace("\\", "/")
                try:
                    txt = open(fp, "r", encoding="utf-8").read()
                except OSError as exc:
                    errors.append(f"[REV64_PBR_NORMAL] Failed reading {rel}: {exc}")
                    continue
                if "compress/high_quality=true" not in txt:
                    errors.append(
                        f"[REV64_PBR_NORMAL] Normal map import missing compress/high_quality=true: {rel} (ADR-0008 Rev 6.4)"
                    )

    batcher_path = os.path.join(repo_root, "world", "map", "SectorAssetBatcher.gd")
    if not os.path.isfile(batcher_path):
        errors.append("[REV64_PBR_NORMAL] Missing world/map/SectorAssetBatcher.gd for UV2 detail-normal gate check")
    else:
        try:
            b_code = _strip_gd_comments(open(batcher_path, "r", encoding="utf-8").read())
            if "ARRAY_FORMAT_TEX_UV2" not in b_code:
                errors.append(
                    "[REV64_PBR_NORMAL] world/map/SectorAssetBatcher.gd must gate detail_normal using ARRAY_FORMAT_TEX_UV2 "
                    "(ADR-0008 Rev 6.4 forbids detail_normal on UV1-only textured atlases)"
                )
        except OSError as exc:
            errors.append(f"[REV64_PBR_NORMAL] Failed reading world/map/SectorAssetBatcher.gd: {exc}")

    compilers_checked = 0
    wvn_tools = os.path.join(repo_root, "tools", "blender", "world_vn")
    if os.path.isdir(wvn_tools):
        for fn in sorted(os.listdir(wvn_tools)):
            if fn.startswith("compile_") and fn.endswith(".py"):
                fp = os.path.join(wvn_tools, fn)
                if not os.path.isfile(fp):
                    continue
                rel = os.path.relpath(fp, repo_root).replace("\\", "/")
                if is_archived_tool_rel(rel):
                    continue
                compilers_checked += 1
                try:
                    _scan_pbr_compiler_derive_normal(open(fp, "r", encoding="utf-8").read(), rel, errors)
                except OSError as exc:
                    errors.append(f"[REV64_PBR_NORMAL] Failed reading {rel}: {exc}")

    return {"hq_imports": hq_imports, "compilers": compilers_checked}


def _check_rev64_vehicle_quality_gate(errors: list, repo_root: str = REPO_ROOT) -> dict:
    """Enforce ADR-0008 Rev 6.4 [REV64_VEHICLE_QUALITY] Hard CI Fail on 7 Base Traffic GLBs, imports & base_props.json."""
    traffic_dir = os.path.join(repo_root, "assets", "models", "traffic")
    valid_glbs = 0
    imports_checked = 0

    for fname in REV64_REQUIRED_TRAFFIC_GLBS:
        fp = os.path.join(traffic_dir, fname)
        rel = f"assets/models/traffic/{fname}"
        if not os.path.isfile(fp):
            errors.append(f"[REV64_VEHICLE_QUALITY] Missing required Base traffic GLB: {rel}")
            continue
        try:
            with open(fp, "rb") as bf:
                magic = bf.read(4)
            if magic != b"glTF":
                errors.append(f"[REV64_VEHICLE_QUALITY] Invalid glTF magic header in {rel}")
            else:
                valid_glbs += 1
        except OSError as exc:
            errors.append(f"[REV64_VEHICLE_QUALITY] Failed reading {rel}: {exc}")

    if os.path.isdir(traffic_dir):
        for fn in sorted(os.listdir(traffic_dir)):
            if not fn.endswith(".glb.import"):
                continue
            imports_checked += 1
            imp_fp = os.path.join(traffic_dir, fn)
            rel = f"assets/models/traffic/{fn}"
            try:
                imp_txt = open(imp_fp, "r", encoding="utf-8").read()
            except OSError as exc:
                errors.append(f"[REV64_VEHICLE_QUALITY] Failed reading {rel}: {exc}")
                continue
            if "meshes/generate_lods=true" not in imp_txt:
                errors.append(
                    f"[REV64_VEHICLE_QUALITY] Traffic GLB import must set meshes/generate_lods=true: {rel}"
                )

    bp_path = os.path.join(repo_root, "data", "world_catalogs", "base_props.json")
    registered = 0
    if not os.path.isfile(bp_path):
        errors.append("[REV64_VEHICLE_QUALITY] Missing data/world_catalogs/base_props.json")
    else:
        try:
            bp_data = json.load(open(bp_path, "r", encoding="utf-8"))
            acat = bp_data.get("asset_catalog") if isinstance(bp_data, dict) else None
            if not isinstance(acat, dict):
                errors.append("[REV64_VEHICLE_QUALITY] data/world_catalogs/base_props.json missing asset_catalog object")
            else:
                for fname in REV64_REQUIRED_TRAFFIC_GLBS:
                    stem = fname[:-4]
                    expected_res = f"res://assets/models/traffic/{fname}"
                    val = str(acat.get(stem) or "").strip()
                    if val != expected_res:
                        errors.append(
                            f"[REV64_VEHICLE_QUALITY] base_props.json asset_catalog['{stem}']={val!r} != {expected_res!r}"
                        )
                    else:
                        registered += 1
        except Exception as exc:
            errors.append(f"[REV64_VEHICLE_QUALITY] Failed parsing data/world_catalogs/base_props.json: {exc}")

    return {"valid_glbs": valid_glbs, "imports_checked": imports_checked, "registered": registered}
