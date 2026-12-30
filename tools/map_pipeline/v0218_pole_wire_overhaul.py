#!/usr/bin/env python3
"""v0.2.18 (ADR-0008 Rev 6.5) Utility Pole & Overhead Wire Synchronization Overhaul + 8-Check Auditor.

Idempotently audits and repairs utility poles (`prop_vn_utility_pole`) and `overhead_wires`
across ALL FIVE rt01_saigon_dalat sectors:
  - data/routes/rt01_saigon_dalat/sectors/seg_01_tphcm_bxmd.json       (0.00 - 5.20 km)
  - data/routes/rt01_saigon_dalat/sectors/seg_02_bienhoa_daugay.json   (5.20 - 8.00 km)
  - data/routes/rt01_saigon_dalat/sectors/seg_02b_tamhiep_daugiay.json (8.00 - 13.00 km)
  - data/routes/rt01_saigon_dalat/sectors/seg_03_ql20_langa.json       (13.00 - 17.52 km)
  - data/routes/rt01_saigon_dalat/sectors/seg_04_tanphu_madagui.json   (17.52 - 20.76 km)

Enforces 0/0/0/0/0/0/0/0 across all 8 invariants on every sector:
  1. Orphan utility poles (0 connected wires) == 0
  2. Orphan utility wire ends (> 1.5 m XZ from any pole, or non-p0/p1 format) == 0
  3. Misrotated poles (cross-arm local +X not perpendicular to wire, |cos| > 0.25) == 0
  4. Non-pole_span or height-mismatched wire ends (|wire_y - pole_y| > 0.05 m) == 0
  5. Poles stuck to streetlamps (< 1.8 m XZ) == 0
  6. Poles inside true-AABB building/hero OBBs == 0
  7. Utility wire spans intersecting true-AABB building/hero OBBs == 0
  8. Misoriented curved/bridge streetlamps (`BadLampDir`, arm -X dot <= 0.70 against roadway) == 0

Preserves EVERY non-pole/non-wire frozen key bit-for-bit, EVERY non-utility-pole prop
bit-for-bit, and high-voltage 28 m steel lattice pylon transmission lines (`bundle: false`)
untouched. Re-running produces ZERO byte diff (100% idempotent).
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import json
import math
import os
import sys
from typing import Any, Callable, Sequence

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from corridor_kit import (  # noqa: E402
    CorridorFrame,
    RoadClearanceIndex,
    audit_text_neutrality_and_emoji,
    obb_corners_xz,
    obb_overlap_sat,
    r2,
    segment_intersects_poly_xz,
    wrap_pi,
)
import v0215_rev64_overhaul as v0215  # noqa: E402

SECTORS_DIR = os.path.join(REPO_ROOT, "data", "routes", "rt01_saigon_dalat", "sectors")

SECTOR_SPECS: tuple[tuple[str, str], ...] = (
    (os.path.join(SECTORS_DIR, "seg_01_tphcm_bxmd.json"), "n_ml_5200"),
    (os.path.join(SECTORS_DIR, "seg_02_bienhoa_daugay.json"), "n_ml_8000"),
    (os.path.join(SECTORS_DIR, "seg_02b_tamhiep_daugiay.json"), "n_ml_13000"),
    (os.path.join(SECTORS_DIR, "seg_03_ql20_langa.json"), "n_ml_17520"),
    (os.path.join(SECTORS_DIR, "seg_04_tanphu_madagui.json"), "n_ml_20760"),
)

LAMP_KEYWORDS: tuple[str, ...] = ("lamp_single_curved", "lamp_y_arm", "street_lamp")
LAMP_ARM_ORIENTATION_ASSETS: frozenset[str] = frozenset({
    "prop_vn_lamp_single_curved",
    "prop_vn_bridge_lamp_single",
})
LAMP_ARM_MIN_DOT = 0.70
LAMP_ARM_MEDIAN_SKIP_M = 1.0
LAMP_ARM_GRADE_TOL_M = 3.5
LAMP_ARM_CURB_PROXIMITY_M = 4.5
POLE_OBB_SIZE_M = 0.70
MAX_POLE_MATCH_DIST_M = 2.50
AUDIT_POLE_MATCH_DIST_M = 1.50
AUDIT_MAX_COS = 0.25
AUDIT_MAX_Y_DIFF_M = 0.05
AUDIT_MIN_LAMP_GAP_M = 1.80
REPAIR_MIN_LAMP_GAP_M = 2.20
REPAIR_MIN_ROAD_GAP_M = 1.30
REPAIR_POLE_BLDG_PAD_M = 0.70
REPAIR_SPAN_BLDG_PAD_M = 0.35
AUDIT_SPAN_BLDG_PAD_M = 0.05
MAX_SPAN_M = 68.0
MIN_SPAN_M = 8.0


def _sha_obj(obj: Any) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def _is_compact_json_file(path: str) -> bool:
    try:
        with open(path, "r", encoding="utf-8") as f:
            first = f.readline()
            second = f.readline()
        return len(first) > 200 and not second.strip()
    except OSError:
        return False


def _atomic_write_json_preserve_style(path: str, payload: dict[str, Any], compact: bool) -> bool:
    if compact:
        content = json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n"
    else:
        content = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    if os.path.isfile(path):
        with open(path, "r", encoding="utf-8") as existing:
            if existing.read() == content:
                return False
    tmp = f"{path}.tmp.{os.getpid()}"
    try:
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            f.write(content)
            f.flush()
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    return True


def _is_utility_pole(item: Any) -> bool:
    return isinstance(item, dict) and "utility_pole" in v0215._get_asset_type(item)


def _is_streetlamp(item: Any) -> bool:
    if not isinstance(item, dict):
        return False
    at = v0215._get_asset_type(item)
    return any(k in at for k in LAMP_KEYWORDS)


def _is_hv_pylon(item: Any) -> bool:
    return isinstance(item, dict) and "hv_lattice_pylon" in v0215._get_asset_type(item)


def _is_hv_pylon_wire(w: Any, hv_pylons: Sequence[tuple[float, float, float]]) -> bool:
    """Identify 28 m steel lattice pylon transmission lines (bundle=False, >=12 m above pylon base)."""
    if not isinstance(w, dict) or w.get("bundle") is not False:
        return False
    p0, p1 = w.get("p0"), w.get("p1")
    if not (isinstance(p0, (list, tuple)) and len(p0) >= 3 and isinstance(p1, (list, tuple)) and len(p1) >= 3):
        return False
    if not hv_pylons:
        return False
    for pt in (p0, p1):
        px, py, pz = float(pt[0]), float(pt[1]), float(pt[2])
        if not any(math.hypot(px - hx, pz - hz) <= 5.0 and py >= hy + 12.0 for hx, hy, hz in hv_pylons):
            return False
    return True


def _build_sector_context(
    sector: dict[str, Any], aabbs: dict[str, tuple[float, float, float, float]],
) -> dict[str, Any]:
    edges = (sector.get("road_graph") or {}).get("edges") or []
    aprons = sector.get("junction_aprons") or []
    scenic = sector.get("scenic_roads") or []
    ml_cps = [e["control_points"] for e in edges if e.get("is_mainline") is True]
    corridor = CorridorFrame.from_control_points(float(sector["s_start_m"]), ml_cps, lambda _s: 10.0)
    road_idx_drv = RoadClearanceIndex(edges, [], aprons)
    road_idx_full = RoadClearanceIndex(edges, scenic, aprons)
    dem_y_fn, dem_bbox = v0215._make_dem_sampler(sector["dem_heightfield"])
    bldg_obbs = v0215._collect_static_building_obbs(sector, aabbs)

    props = sector.get("props") or []
    lamps: list[tuple[float, float]] = []
    hv_pylons: list[tuple[float, float, float]] = []
    for pr in props:
        if not isinstance(pr, dict):
            continue
        pos = pr.get("pos")
        if not (isinstance(pos, (list, tuple)) and len(pos) >= 3):
            continue
        if _is_streetlamp(pr):
            lamps.append((float(pos[0]), float(pos[2])))
        elif _is_hv_pylon(pr):
            hv_pylons.append((float(pos[0]), float(pos[1]), float(pos[2])))

    return {
        "corridor": corridor,
        "road_idx_drv": road_idx_drv,
        "road_idx_full": road_idx_full,
        "dem_y_fn": dem_y_fn,
        "dem_bbox": dem_bbox,
        "bldg_obbs": bldg_obbs,
        "lamps": lamps,
        "hv_pylons": hv_pylons,
    }


def _pole_bldg_dist(
    px: float, pz: float, bldg_obbs: Sequence[tuple[str, float, float, list[tuple[float, float]]]],
) -> tuple[float, str]:
    p_obb = obb_corners_xz(px, pz, POLE_OBB_SIZE_M, POLE_OBB_SIZE_M, 0.0)
    return v0215._min_bldg_dist(p_obb, px, pz, bldg_obbs)


def _span_hits_any_bldg(
    x0: float, z0: float, x1: float, z1: float,
    bldg_obbs: Sequence[tuple[str, float, float, list[tuple[float, float]]]],
    pad: float,
) -> str | None:
    mx, mz = 0.5 * (x0 + x1), 0.5 * (z0 + z1)
    reach = 0.5 * math.hypot(x1 - x0, z1 - z0) + 65.0 + pad
    for lbl, bx, bz, bobb in bldg_obbs:
        if math.hypot(mx - bx, mz - bz) > reach:
            continue
        if segment_intersects_poly_xz(x0, z0, x1, z1, bobb, pad=pad):
            return lbl
    return None


def _min_lamp_dist(px: float, pz: float, lamps: Sequence[tuple[float, float]]) -> float:
    return min((math.hypot(px - lx, pz - lz) for lx, lz in lamps), default=1e9)


def _pole_cross_arm_max_cos(
    yaw_rad: float, px: float, pz: float, nbr_coords: Sequence[tuple[float, float]],
) -> float:
    lx, lz = math.cos(yaw_rad), -math.sin(yaw_rad)
    worst = 0.0
    for nx, nz in nbr_coords:
        dx, dz = nx - px, nz - pz
        ln = math.hypot(dx, dz)
        if ln < 1e-6:
            continue
        c = abs(lx * (dx / ln) + lz * (dz / ln))
        if c > worst:
            worst = c
    return worst


def _compute_pole_yaw(
    px: float, pz: float, nbr_coords: Sequence[tuple[float, float]], fallback_yaw: float = 0.0,
) -> float:
    if not nbr_coords:
        return round(wrap_pi(fallback_yaw), 4)
    if len(nbr_coords) == 1:
        dx, dz = nbr_coords[0][0] - px, nbr_coords[0][1] - pz
        ln = math.hypot(dx, dz) or 1.0
        ux, uz = dx / ln, dz / ln
        return round(wrap_pi(math.atan2(-ux, -uz)), 4)

    # Pick the pair of incident unit vectors with the most opposite directions (main through-run)
    units: list[tuple[float, float]] = []
    for nx, nz in nbr_coords:
        dx, dz = nx - px, nz - pz
        ln = math.hypot(dx, dz)
        if ln > 1e-6:
            units.append((dx / ln, dz / ln))
    if not units:
        return round(wrap_pi(fallback_yaw), 4)
    best_pair = (0, 1)
    best_dot = 2.0
    for i in range(len(units)):
        for j in range(i + 1, len(units)):
            d = units[i][0] * units[j][0] + units[i][1] * units[j][1]
            if d < best_dot:
                best_dot = d
                best_pair = (i, j)
    u0, u1 = units[best_pair[0]], units[best_pair[1]]
    # Tangent runs from u0 -> pole -> u1, i.e. (-u0) + u1
    tx, tz = u1[0] - u0[0], u1[1] - u0[1]
    tl = math.hypot(tx, tz)
    if tl > 1e-6:
        ux, uz = tx / tl, tz / tl
    else:
        ux, uz = u1[0], u1[1]
    return round(wrap_pi(math.atan2(-ux, -uz)), 4)


def _collect_lamp_road_polylines(sector: dict[str, Any]) -> list[list[tuple[float, float, float, float]]]:
    """Collect road polylines from road_graph.edges and scenic_roads as lists of (x, y, z, width_m)."""
    polys: list[list[tuple[float, float, float, float]]] = []
    edges = (sector.get("road_graph") or {}).get("edges") or []
    for e in edges:
        if not isinstance(e, dict):
            continue
        cps = e.get("control_points") or []
        def_w = max(float(e.get("width_m", 12.0)), 4.0)
        pts: list[tuple[float, float, float, float]] = []
        for c in cps:
            if isinstance(c, (list, tuple)) and len(c) >= 3:
                w = float(c[4]) if len(c) >= 5 else def_w
                pts.append((float(c[0]), float(c[1]), float(c[2]), max(w, 4.0)))
        if len(pts) >= 2:
            polys.append(pts)

    for sr in sector.get("scenic_roads") or []:
        if not isinstance(sr, dict):
            continue
        cps = sr.get("points_xyz") or sr.get("control_points") or []
        w = max(float(sr.get("width_m", 8.0)), 4.0)
        pts = []
        for c in cps:
            if isinstance(c, (list, tuple)) and len(c) >= 3:
                pts.append((float(c[0]), float(c[1]), float(c[2]), w))
        if len(pts) >= 2:
            polys.append(pts)
    return polys


def _closest_point_on_polyline(
    px: float, pz: float, pts: Sequence[tuple[float, float, float, float]],
) -> tuple[float, float, float, float, float] | None:
    best_d2 = 1e30
    best: tuple[float, float, float, float, float] | None = None
    for i in range(len(pts) - 1):
        a = pts[i]
        b = pts[i + 1]
        abx = b[0] - a[0]
        abz = b[2] - a[2]
        l2 = abx * abx + abz * abz
        if l2 < 1e-12:
            t = 0.0
        else:
            t = ((px - a[0]) * abx + (pz - a[2]) * abz) / l2
            if t < 0.0:
                t = 0.0
            elif t > 1.0:
                t = 1.0
        qx = a[0] + abx * t
        qz = a[2] + abz * t
        dx = qx - px
        dz = qz - pz
        d2 = dx * dx + dz * dz
        if d2 < best_d2:
            best_d2 = d2
            qy = a[1] + (b[1] - a[1]) * t
            hw = 0.5 * (a[3] + (b[3] - a[3]) * t)
            best = (math.sqrt(d2), qx, qy, qz, hw)
    return best


def _audit_lamp_arm_orientations(sector: dict[str, Any]) -> list[dict[str, Any]]:
    """Check #8 (BadLampDir): detect curved/bridge streetlamps whose local -X arm points away from road (dot <= 0.70)."""
    props = sector.get("props") or []
    if not isinstance(props, list) or not props:
        return []
    polys = _collect_lamp_road_polylines(sector)
    if not polys:
        return []

    bad: list[dict[str, Any]] = []
    for p in props:
        if not isinstance(p, dict):
            continue
        atype = str(p.get("asset_type") or p.get("asset") or p.get("prop_type") or "").strip().lower()
        if atype not in LAMP_ARM_ORIENTATION_ASSETS:
            continue
        pos = p.get("pos")
        if not (isinstance(pos, (list, tuple)) and len(pos) >= 3):
            continue
        px, py, pz = float(pos[0]), float(pos[1]), float(pos[2])
        if p.get("yaw_rad") is not None:
            yaw_rad = float(p["yaw_rad"])
        elif p.get("yaw_deg") is not None:
            yaw_rad = math.radians(float(p["yaw_deg"]))
        else:
            yaw_rad = 0.0
        ax = -math.cos(yaw_rad)
        az = math.sin(yaw_rad)

        same_grade: list[tuple[float, float, float, float]] = []
        any_grade: list[tuple[float, float, float, float]] = []
        for pts in polys:
            res = _closest_point_on_polyline(px, pz, pts)
            if res is None:
                continue
            d, qx, qy, qz, hw = res
            clr = max(0.0, d - hw)
            entry = (clr, d, qx, qz)
            any_grade.append(entry)
            if abs(py - qy) <= LAMP_ARM_GRADE_TOL_M:
                same_grade.append(entry)

        pool = same_grade if same_grade else any_grade
        if not pool:
            continue
        pool.sort(key=lambda item: (item[0], item[1]))
        if pool[0][1] < LAMP_ARM_MEDIAN_SKIP_M:
            continue

        curb_cands = [
            item for item in pool
            if item[0] <= LAMP_ARM_CURB_PROXIMITY_M and item[1] >= LAMP_ARM_MEDIAN_SKIP_M
        ]
        if not curb_cands:
            curb_cands = [pool[0]]

        best_dot = -2.0
        for _, d, qx, qz in curb_cands:
            dot = (ax * (qx - px) + az * (qz - pz)) / d
            if dot > best_dot:
                best_dot = dot

        if best_dot <= LAMP_ARM_MIN_DOT:
            bad.append({
                "asset": atype,
                "s_m": p.get("s_m"),
                "yaw_rad": yaw_rad,
                "dot": best_dot,
            })
    return bad


def audit_sector(
    sector: dict[str, Any], aabbs: dict[str, tuple[float, float, float, float]],
    ctx: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run the 8-column Rev 6.5 pole/wire + lamp-arm orientation audit on one sector payload."""
    c = ctx if ctx is not None else _build_sector_context(sector, aabbs)
    props = sector.get("props") or []
    wires = sector.get("overhead_wires") or []
    bldg_obbs = c["bldg_obbs"]
    lamps = c["lamps"]
    hv_pylons = c["hv_pylons"]

    poles: list[tuple[int, dict[str, Any], float, float, float, float]] = []
    for idx, pr in enumerate(props):
        if _is_utility_pole(pr) and isinstance(pr.get("pos"), (list, tuple)) and len(pr["pos"]) >= 3:
            pos = pr["pos"]
            poles.append((idx, pr, float(pos[0]), float(pos[1]), float(pos[2]), float(pr.get("yaw_rad", 0.0))))

    hv_wire_count = 0
    pole_wire_count = 0
    pole_nbrs: dict[int, list[tuple[float, float]]] = {pi: [] for pi in range(len(poles))}
    orphan_wire_ends = 0
    bad_mode_or_y = 0
    wires_hit_bldg = 0

    for w in wires:
        if not isinstance(w, dict):
            continue
        if _is_hv_pylon_wire(w, hv_pylons):
            hv_wire_count += 1
            continue
        pole_wire_count += 1
        p0, p1 = w.get("p0"), w.get("p1")
        if not (isinstance(p0, (list, tuple)) and len(p0) >= 3 and isinstance(p1, (list, tuple)) and len(p1) >= 3):
            orphan_wire_ends += 2
            bad_mode_or_y += 1
            continue
        x0, y0, z0 = float(p0[0]), float(p0[1]), float(p0[2])
        x1, y1, z1 = float(p1[0]), float(p1[1]), float(p1[2])
        m0 = min(((math.hypot(x0 - px, z0 - pz), pi) for pi, (_, _, px, _, pz, _) in enumerate(poles)), default=(1e9, -1))
        m1 = min(((math.hypot(x1 - px, z1 - pz), pi) for pi, (_, _, px, _, pz, _) in enumerate(poles)), default=(1e9, -1))
        if m0[0] > AUDIT_POLE_MATCH_DIST_M:
            orphan_wire_ends += 1
        else:
            pole_nbrs[m0[1]].append((x1, z1))
        if m1[0] > AUDIT_POLE_MATCH_DIST_M:
            orphan_wire_ends += 1
        else:
            pole_nbrs[m1[1]].append((x0, z0))

        mode = str(w.get("mode", "")).strip().lower()
        y_bad = (
            (m0[0] <= AUDIT_POLE_MATCH_DIST_M and abs(y0 - poles[m0[1]][3]) > AUDIT_MAX_Y_DIFF_M)
            or (m1[0] <= AUDIT_POLE_MATCH_DIST_M and abs(y1 - poles[m1[1]][3]) > AUDIT_MAX_Y_DIFF_M)
        )
        if mode != "pole_span" or w.get("bundle") is not True or y_bad:
            bad_mode_or_y += 1
        if _span_hits_any_bldg(x0, z0, x1, z1, bldg_obbs, pad=AUDIT_SPAN_BLDG_PAD_M) is not None:
            wires_hit_bldg += 1

    orphan_poles = 0
    misrot_poles = 0
    lamp_hits = 0
    poles_in_bldg = 0
    for pi, (_, _, px, _, pz, yaw) in enumerate(poles):
        nbrs = pole_nbrs[pi]
        if not nbrs:
            orphan_poles += 1
        elif _pole_cross_arm_max_cos(yaw, px, pz, nbrs) > AUDIT_MAX_COS:
            misrot_poles += 1
        if _min_lamp_dist(px, pz, lamps) < AUDIT_MIN_LAMP_GAP_M:
            lamp_hits += 1
        db, _ = _pole_bldg_dist(px, pz, bldg_obbs)
        if db < 0.0:
            poles_in_bldg += 1

    bad_lamp_dir = len(_audit_lamp_arm_orientations(sector))

    total_issues = (
        orphan_poles + orphan_wire_ends + misrot_poles + bad_mode_or_y
        + lamp_hits + poles_in_bldg + wires_hit_bldg + bad_lamp_dir
    )
    return {
        "sector_id": str(sector.get("sector_id", "")),
        "poles": len(poles),
        "pole_wires": pole_wire_count,
        "hv_wires": hv_wire_count,
        "orphan_poles": orphan_poles,
        "orphan_wire_ends": orphan_wire_ends,
        "misrot_poles": misrot_poles,
        "bad_mode_or_y": bad_mode_or_y,
        "lamp_hits": lamp_hits,
        "poles_in_bldg": poles_in_bldg,
        "wires_hit_bldg": wires_hit_bldg,
        "bad_lamp_dir": bad_lamp_dir,
        "total_issues": total_issues,
    }


def _check_pole_bends_ok(
    node_idx: int,
    cand_xz: tuple[float, float],
    pos_map: dict[int, tuple[float, float, float]],
    adj: dict[int, set[int]],
    max_cos: float = 0.22,
) -> bool:
    """Verify neither node_idx nor its immediate neighbors exceed cross-arm bend limit."""
    def _xz(k: int) -> tuple[float, float]:
        return cand_xz if k == node_idx else (pos_map[k][0], pos_map[k][2])

    for u in (node_idx, *adj[node_idx]):
        nbrs = [_xz(v) for v in adj[u]]
        if not nbrs:
            continue
        ux, uz = _xz(u)
        yw = _compute_pole_yaw(ux, uz, nbrs)
        if _pole_cross_arm_max_cos(yw, ux, uz, nbrs) > max_cos:
            return False
    return True


def _update_pole_dict_pose(
    pr: dict[str, Any], nx: float, ny: float, nz: float, corridor: CorridorFrame,
) -> None:
    pr["pos"] = [r2(nx), r2(ny), r2(nz)]
    sm, lm = corridor.to_slat(nx, nz)
    if "s_m" in pr:
        pr["s_m"] = r2(sm)
    if "lateral_m" in pr:
        pr["lateral_m"] = r2(lm)


def repair_sector(
    path: str,
    expected_connector_out_id: str,
    aabbs: dict[str, tuple[float, float, float, float]],
    dry_run: bool = False,
) -> dict[str, Any]:
    """Deterministically & idempotently repair utility poles & overhead_wires in one sector JSON."""
    compact = _is_compact_json_file(path)
    sector = json.load(open(path, "r", encoding="utf-8"))
    sector_id = str(sector["sector_id"])

    # Snapshot every non-pole/non-wire top-level key & every non-utility-pole prop bit-for-bit!
    frozen_before = {
        k: _sha_obj(v) for k, v in sector.items() if k not in ("props", "overhead_wires")
    }
    non_pole_props_before = _sha_obj([
        it for it in (sector.get("props") or []) if not _is_utility_pole(it)
    ])

    ctx = _build_sector_context(sector, aabbs)
    before_audit = audit_sector(sector, aabbs, ctx)

    corridor: CorridorFrame = ctx["corridor"]
    road_idx_drv: RoadClearanceIndex = ctx["road_idx_drv"]
    dem_y_fn: Callable[[float, float], float] = ctx["dem_y_fn"]
    bldg_obbs = ctx["bldg_obbs"]
    lamps: list[tuple[float, float]] = ctx["lamps"]
    hv_pylons: list[tuple[float, float, float]] = ctx["hv_pylons"]

    # If the sector is ALREADY 100% pole/wire clean (e.g. freshly generated seg_03), skip pole mutation cleanly!
    before_pole_issues = before_audit["total_issues"] - before_audit["bad_lamp_dir"]
    if before_pole_issues == 0:
        return {
            "sector_id": sector_id,
            "before": before_audit,
            "after": before_audit,
            "changed": False,
            "actions": [],
        }

    props: list[Any] = list(sector.get("props") or [])
    wires_raw: list[Any] = list(sector.get("overhead_wires") or [])
    actions: list[str] = []

    # Collect utility poles indexed 0..N-1 alongside their original index in props
    pole_orig_indices: list[int] = []
    pole_dicts: list[dict[str, Any]] = []
    pos_map: dict[int, tuple[float, float, float]] = {}
    for orig_i, pr in enumerate(props):
        if _is_utility_pole(pr) and isinstance(pr.get("pos"), (list, tuple)) and len(pr["pos"]) >= 3:
            pi = len(pole_dicts)
            pole_orig_indices.append(orig_i)
            pole_dicts.append(pr)
            pos_map[pi] = (float(pr["pos"][0]), float(pr["pos"][1]), float(pr["pos"][2]))

    # Step 1: Separate HV pylon transmission lines & expand pole spans into graph edges
    hv_wires: list[dict[str, Any]] = []
    raw_spans: list[tuple[list[float], list[float], float, str | None]] = []
    for w in wires_raw:
        if not isinstance(w, dict):
            continue
        if _is_hv_pylon_wire(w, hv_pylons):
            hv_wires.append(w)
            continue
        sag = float(w.get("sag_m", 0.70))
        km_tag = str(w["km_tag"]) if w.get("km_tag") else None
        if "poles_xyz" in w and isinstance(w["poles_xyz"], list) and len(w["poles_xyz"]) >= 2:
            pts = w["poles_xyz"]
            for k in range(len(pts) - 1):
                raw_spans.append((pts[k], pts[k + 1], sag, km_tag))
            actions.append(f"expanded legacy poles_xyz ({len(pts) - 1} spans)")
        elif isinstance(w.get("p0"), (list, tuple)) and len(w["p0"]) >= 3 and isinstance(w.get("p1"), (list, tuple)) and len(w["p1"]) >= 3:
            raw_spans.append((list(w["p0"]), list(w["p1"]), sag, km_tag))

    adj: dict[int, set[int]] = {pi: set() for pi in range(len(pole_dicts))}
    edge_meta: dict[tuple[int, int], dict[str, Any]] = {}
    dropped_orphan_wires = 0

    def _ekey(a: int, b: int) -> tuple[int, int]:
        return (a, b) if a < b else (b, a)

    def _add_edge(a: int, b: int, sag_m: float = 0.70, km_tag: str | None = None) -> None:
        if a == b:
            return
        ek = _ekey(a, b)
        if ek not in edge_meta:
            adj[a].add(b)
            adj[b].add(a)
            edge_meta[ek] = {"sag_m": round(float(sag_m), 2), "km_tag": km_tag}

    def _remove_edge(a: int, b: int) -> None:
        ek = _ekey(a, b)
        if ek in edge_meta:
            del edge_meta[ek]
        adj[a].discard(b)
        adj[b].discard(a)

    for p0, p1, sag, km_tag in raw_spans:
        x0, z0 = float(p0[0]), float(p0[2])
        x1, z1 = float(p1[0]), float(p1[2])
        m0 = min(((math.hypot(x0 - pos_map[pi][0], z0 - pos_map[pi][2]), pi) for pi in pos_map), default=(1e9, -1))
        m1 = min(((math.hypot(x1 - pos_map[pi][0], z1 - pos_map[pi][2]), pi) for pi in pos_map), default=(1e9, -1))
        if m0[0] > MAX_POLE_MATCH_DIST_M or m1[0] > MAX_POLE_MATCH_DIST_M or m0[1] == m1[1]:
            dropped_orphan_wires += 1
            continue
        _add_edge(m0[1], m1[1], sag_m=sag, km_tag=km_tag)

    if dropped_orphan_wires:
        actions.append(f"dropped {dropped_orphan_wires} orphan wire span(s)")

    # Step 2: Connect collinear degree-0 side-road pole chains (e.g. seg_01 Nga Tu Vung Tau side roads)
    deg0 = [pi for pi in range(len(pole_dicts)) if not adj[pi]]
    if len(deg0) >= 2:
        # Build candidate undirected pairs among degree-0 poles with similar yaw, clear of roads & buildings
        cand_pairs: list[tuple[float, int, int]] = []
        for idx_a in range(len(deg0)):
            a = deg0[idx_a]
            ax, _, az = pos_map[a]
            ya = float(pole_dicts[a].get("yaw_rad", 0.0))
            for idx_b in range(idx_a + 1, len(deg0)):
                b = deg0[idx_b]
                bx, _, bz = pos_map[b]
                d = math.hypot(bx - ax, bz - az)
                if not (12.0 <= d <= MAX_SPAN_M):
                    continue
                yb = float(pole_dicts[b].get("yaw_rad", 0.0))
                if abs(wrap_pi(ya - yb)) > 0.25 and abs(wrap_pi(ya - yb - math.pi)) > 0.25:
                    continue
                # Must not cross any drivable carriageway (5 interior samples)
                if any(
                    road_idx_drv.min_clearance(ax + (bx - ax) * t, az + (bz - az) * t) < 0.8
                    for t in (0.15, 0.35, 0.50, 0.65, 0.85)
                ):
                    continue
                if _span_hits_any_bldg(ax, az, bx, bz, bldg_obbs, pad=REPAIR_SPAN_BLDG_PAD_M) is not None:
                    continue
                cand_pairs.append((d, a, b))
        cand_pairs.sort()
        chain_added = 0
        for _, a, b in cand_pairs:
            if len(adj[a]) >= 2 or len(adj[b]) >= 2:
                continue
            # Ensure adding (a, b) keeps linear chain (collinear if deg==1)
            ok_col = True
            for u, v in ((a, b), (b, a)):
                if len(adj[u]) == 1:
                    prev = next(iter(adj[u]))
                    ux, _, uz = pos_map[u]
                    px, _, pz = pos_map[prev]
                    vx, _, vz = pos_map[v]
                    v0x, v0z = ux - px, uz - pz
                    v1x, v1z = vx - ux, vz - uz
                    l0, l1 = math.hypot(v0x, v0z) or 1.0, math.hypot(v1x, v1z) or 1.0
                    if (v0x * v1x + v0z * v1z) / (l0 * l1) < 0.92:
                        ok_col = False
                        break
            if ok_col:
                km_t = pole_dicts[a].get("km_tag") or pole_dicts[b].get("km_tag")
                _add_edge(a, b, sag_m=0.68, km_tag=str(km_t) if km_t else None)
                chain_added += 1
        if chain_added:
            actions.append(f"connected {chain_added} collinear orphan pole span(s)")

    # Step 3: Resolve pole-lamp collisions (< 2.0 m) by nudging along wire axis
    lamp_fixes = 0
    for pi in range(len(pole_dicts)):
        px, py, pz = pos_map[pi]
        if _min_lamp_dist(px, pz, lamps) >= 2.0:
            continue
        nbrs = [(pos_map[nb][0], pos_map[nb][2]) for nb in sorted(adj[pi])]
        if nbrs:
            yw_w = _compute_pole_yaw(px, pz, nbrs)
            ux, uz = -math.sin(yw_w), -math.cos(yw_w)
        else:
            sm_p, _ = corridor.to_slat(px, pz)
            _, _, _, ux, uz, _, _ = corridor.frame_at(sm_p)
        moved = False
        for delta_d in (2.5, -2.5, 3.5, -3.5, 4.5, -4.5, 6.0, -6.0):
            nx, nz = px + ux * delta_d, pz + uz * delta_d
            if _min_lamp_dist(nx, nz, lamps) < REPAIR_MIN_LAMP_GAP_M:
                continue
            if road_idx_drv.min_clearance(nx, nz) < 1.2:
                continue
            db, _ = _pole_bldg_dist(nx, nz, bldg_obbs)
            if db < REPAIR_POLE_BLDG_PAD_M:
                continue
            spans_ok = True
            for nb in adj[pi]:
                bx, _, bz = pos_map[nb]
                d_nb = math.hypot(nx - bx, nz - bz)
                if not (MIN_SPAN_M <= d_nb <= MAX_SPAN_M):
                    spans_ok = False
                    break
                if _span_hits_any_bldg(nx, nz, bx, bz, bldg_obbs, pad=REPAIR_SPAN_BLDG_PAD_M) is not None:
                    spans_ok = False
                    break
            if spans_ok:
                ny_dem = float(dem_y_fn(nx, nz))
                ny = ny_dem if abs(ny_dem - py) <= 1.0 else py
                pos_map[pi] = (r2(nx), r2(ny), r2(nz))
                _update_pole_dict_pose(pole_dicts[pi], nx, ny, nz, corridor)
                lamp_fixes += 1
                moved = True
                break
        if not moved:
            for nb in list(adj[pi]):
                _remove_edge(pi, nb)
    if lamp_fixes:
        actions.append(f"nudged {lamp_fixes} lamp-colliding pole(s) clear (>= {REPAIR_MIN_LAMP_GAP_M:.1f} m)")

    # Step 4A: Whole-run relocation for runs running through a shophouse row (e.g. seg_02 s=5240..6136 lat=-23)
    visited: set[int] = set()
    components: list[list[int]] = []
    for pi in range(len(pole_dicts)):
        if pi in visited or not adj[pi]:
            continue
        comp: list[int] = []
        q: collections.deque[int] = collections.deque([pi])
        visited.add(pi)
        while q:
            u = q.popleft()
            comp.append(u)
            for v in sorted(adj[u]):
                if v not in visited:
                    visited.add(v)
                    q.append(v)
        components.append(sorted(comp))

    for comp in components:
        comp_set = set(comp)
        comp_edges = [ek for ek in edge_meta if ek[0] in comp_set and ek[1] in comp_set]
        bad_poles = sum(1 for u in comp if _pole_bldg_dist(pos_map[u][0], pos_map[u][2], bldg_obbs)[0] < 0.1)
        bad_spans = sum(
            1 for a, b in comp_edges
            if _span_hits_any_bldg(pos_map[a][0], pos_map[a][2], pos_map[b][0], pos_map[b][2], bldg_obbs, pad=0.1) is not None
        )
        if bad_poles < 2 and bad_spans < 3:
            continue
        slats = {u: corridor.to_slat(pos_map[u][0], pos_map[u][2]) for u in comp}
        signs = {1 if lv >= 0.0 else -1 for _, lv in slats.values()}
        if len(signs) != 1:
            continue
        side_sgn = float(next(iter(signs)))
        for tgt_abs_lat in (14.5, 14.0, 15.0, 13.5, 15.5, 16.0, 13.0):
            cand_pos: dict[int, tuple[float, float, float]] = {}
            all_ok = True
            for u in comp:
                sm_u, _ = slats[u]
                nx, nz = corridor.xz(sm_u, side_sgn * tgt_abs_lat)
                if (
                    road_idx_drv.min_clearance(nx, nz) < REPAIR_MIN_ROAD_GAP_M
                    or _min_lamp_dist(nx, nz, lamps) < REPAIR_MIN_LAMP_GAP_M
                    or _pole_bldg_dist(nx, nz, bldg_obbs)[0] < REPAIR_POLE_BLDG_PAD_M
                ):
                    all_ok = False
                    break
                cand_pos[u] = (r2(nx), r2(float(dem_y_fn(nx, nz))), r2(nz))
            if not all_ok:
                continue
            for a, b in comp_edges:
                ax, _, az = cand_pos[a]
                bx, _, bz = cand_pos[b]
                d = math.hypot(bx - ax, bz - az)
                if not (MIN_SPAN_M <= d <= MAX_SPAN_M) or _span_hits_any_bldg(ax, az, bx, bz, bldg_obbs, pad=REPAIR_SPAN_BLDG_PAD_M) is not None:
                    all_ok = False
                    break
            if all_ok:
                for u in comp:
                    nx, ny, nz = cand_pos[u]
                    pos_map[u] = (nx, ny, nz)
                    _update_pole_dict_pose(pole_dicts[u], nx, ny, nz, corridor)
                s_lo = min(slats[u][0] for u in comp)
                s_hi = max(slats[u][0] for u in comp)
                actions.append(f"relocated {len(comp)}-pole run s={s_lo:.0f}..{s_hi:.0f} to lat={side_sgn * tgt_abs_lat:+.1f}m")
                break

    # Step 4B: Relocate individual poles inside buildings & poles flanking building-crossing spans
    def _try_shift_pole_lat(u: int, d_abs_lat: float) -> tuple[float, float, float] | None:
        ux, uy, uz = pos_map[u]
        sm_u, lm_u = corridor.to_slat(ux, uz)
        sgn = 1.0 if lm_u >= 0.0 else -1.0
        new_abs = max(0.0, abs(lm_u) + d_abs_lat)
        nx, nz = corridor.xz(sm_u, sgn * new_abs)
        if road_idx_drv.min_clearance(nx, nz) < REPAIR_MIN_ROAD_GAP_M:
            return None
        if _min_lamp_dist(nx, nz, lamps) < REPAIR_MIN_LAMP_GAP_M:
            return None
        if _pole_bldg_dist(nx, nz, bldg_obbs)[0] < REPAIR_POLE_BLDG_PAD_M:
            return None
        ny_dem = float(dem_y_fn(nx, nz))
        ny = ny_dem if abs(ny_dem - uy) <= 1.5 else uy
        return (r2(nx), r2(ny), r2(nz))

    def _incident_spans_ok(u: int, cand_xz: tuple[float, float], override_map: dict[int, tuple[float, float]] | None = None) -> bool:
        cx, cz = cand_xz
        for nb in adj[u]:
            bx, bz = override_map[nb] if (override_map and nb in override_map) else (pos_map[nb][0], pos_map[nb][2])
            d = math.hypot(cx - bx, cz - bz)
            if not (MIN_SPAN_M <= d <= MAX_SPAN_M):
                return False
            if _span_hits_any_bldg(cx, cz, bx, bz, bldg_obbs, pad=REPAIR_SPAN_BLDG_PAD_M) is not None:
                return False
        return True

    pole_relocs = 0
    for u in range(len(pole_dicts)):
        if not adj[u]:
            continue
        ux, _, uz = pos_map[u]
        if _pole_bldg_dist(ux, uz, bldg_obbs)[0] >= 0.15:
            continue
        fixed = False
        for d_lat in (-1.0, -1.5, -2.0, -2.5, -3.0, -3.5, -4.0, -4.5, -5.0, 1.0, 2.0):
            cand = _try_shift_pole_lat(u, d_lat)
            if cand is None:
                continue
            if _incident_spans_ok(u, (cand[0], cand[2])) and _check_pole_bends_ok(u, (cand[0], cand[2]), pos_map, adj):
                pos_map[u] = cand
                _update_pole_dict_pose(pole_dicts[u], cand[0], cand[1], cand[2], corridor)
                pole_relocs += 1
                fixed = True
                break
        if not fixed:
            # Try shifting u + its neighbors together if single shift caused span hit
            nbrs = sorted(adj[u])
            for d_lat in (-1.5, -2.0, -2.5, -3.0, -3.5, -4.0):
                grp = [u, *nbrs]
                cands = {k: _try_shift_pole_lat(k, d_lat) for k in grp}
                if any(v is None for v in cands.values()):
                    continue
                ovr_xz = {k: (v[0], v[2]) for k, v in cands.items() if v is not None}
                if all(_incident_spans_ok(k, ovr_xz[k], ovr_xz) for k in grp):
                    temp_map = dict(pos_map)
                    for k, v in cands.items():
                        if v is not None:
                            temp_map[k] = v
                    if all(_check_pole_bends_ok(k, ovr_xz[k], temp_map, adj) for k in grp):
                        for k, v in cands.items():
                            if v is not None:
                                pos_map[k] = v
                                _update_pole_dict_pose(pole_dicts[k], v[0], v[1], v[2], corridor)
                        pole_relocs += len(grp)
                        fixed = True
                        break
        if not fixed:
            for nb in list(adj[u]):
                _remove_edge(u, nb)
    if pole_relocs:
        actions.append(f"relocated {pole_relocs} building-colliding pole(s) roadward")

    # Step 4C: Clear any remaining building-crossing spans by shifting endpoints roadward, else breaking span
    span_shifts = 0
    span_breaks = 0
    for ek in sorted(list(edge_meta.keys())):
        if ek not in edge_meta:
            continue
        a, b = ek
        ax, _, az = pos_map[a]
        bx, _, bz = pos_map[b]
        if _span_hits_any_bldg(ax, az, bx, bz, bldg_obbs, pad=AUDIT_SPAN_BLDG_PAD_M) is None:
            continue
        cleared = False
        # Try shifting both endpoints roadward first (keeps line straight!), then single endpoints
        for grp in ((a, b), (a,), (b,)):
            for d_lat in (-1.0, -1.5, -2.0, -2.5, -3.0, -3.5, -4.0, -4.5):
                cands = {k: _try_shift_pole_lat(k, d_lat) for k in grp}
                if any(v is None for v in cands.values()):
                    continue
                ovr_xz = {k: (v[0], v[2]) for k, v in cands.items() if v is not None}
                if not all(_incident_spans_ok(k, ovr_xz[k], ovr_xz) for k in grp):
                    continue
                temp_map = dict(pos_map)
                for k, v in cands.items():
                    if v is not None:
                        temp_map[k] = v
                if all(_check_pole_bends_ok(k, ovr_xz[k], temp_map, adj) for k in grp):
                    for k, v in cands.items():
                        if v is not None:
                            pos_map[k] = v
                            _update_pole_dict_pose(pole_dicts[k], v[0], v[1], v[2], corridor)
                    span_shifts += 1
                    cleared = True
                    break
            if cleared:
                break
        if not cleared:
            _remove_edge(a, b)
            span_breaks += 1
    if span_shifts:
        actions.append(f"shifted {span_shifts} building-crossing span(s) clear")
    if span_breaks:
        actions.append(f"broke {span_breaks} unresolvable building-crossing span(s)")

    # Step 5: Prune invalid-length/colliding edges & sharp bends, then drop all degree-0 orphan poles
    for ek in sorted(list(edge_meta.keys())):
        a, b = ek
        ax, _, az = pos_map[a]
        bx, _, bz = pos_map[b]
        d = math.hypot(bx - ax, bz - az)
        if not (MIN_SPAN_M <= d <= MAX_SPAN_M + 0.5) or _span_hits_any_bldg(ax, az, bx, bz, bldg_obbs, pad=AUDIT_SPAN_BLDG_PAD_M) is not None:
            _remove_edge(a, b)

    # Check for any sharp bend > AUDIT_MAX_COS and break offending edge if any
    for u in range(len(pole_dicts)):
        while len(adj[u]) >= 2:
            ux, _, uz = pos_map[u]
            nbrs = [(pos_map[v][0], pos_map[v][2]) for v in sorted(adj[u])]
            yw = _compute_pole_yaw(ux, uz, nbrs)
            if _pole_cross_arm_max_cos(yw, ux, uz, nbrs) <= AUDIT_MAX_COS:
                break
            # Drop edge to longest neighbor
            worst_v = max(sorted(adj[u]), key=lambda v: math.hypot(pos_map[v][0] - ux, pos_map[v][2] - uz))
            _remove_edge(u, worst_v)

    kept_poles: set[int] = {pi for pi in range(len(pole_dicts)) if adj[pi]}
    dropped_orphan_poles = len(pole_dicts) - len(kept_poles)
    if dropped_orphan_poles:
        actions.append(f"dropped {dropped_orphan_poles} isolated orphan pole(s)")

    # Step 6: Align EVERY kept pole's yaw_rad strictly to atan2(-ux, -uz) of its connected wire(s)
    for pi in sorted(kept_poles):
        px, py, pz = pos_map[pi]
        nbrs = [(pos_map[v][0], pos_map[v][2]) for v in sorted(adj[pi])]
        new_yaw = _compute_pole_yaw(px, pz, nbrs, float(pole_dicts[pi].get("yaw_rad", 0.0)))
        pole_dicts[pi]["pos"] = [r2(px), r2(py), r2(pz)]
        pole_dicts[pi]["yaw_rad"] = new_yaw
        if "yaw_deg" in pole_dicts[pi]:
            pole_dicts[pi]["yaw_deg"] = r2(math.degrees(new_yaw))

    # Rebuild props list preserving every non-utility-pole prop in exact order
    dropped_orig_indices = {pole_orig_indices[pi] for pi in range(len(pole_dicts)) if pi not in kept_poles}
    new_props = [it for idx, it in enumerate(props) if idx not in dropped_orig_indices]

    # Rebuild overhead_wires: untouched HV pylon lines + exact pole-base pole_span entries
    new_pole_wires: list[dict[str, Any]] = []
    for a, b in sorted(
        edge_meta.keys(),
        key=lambda ek: (
            min(float(pole_dicts[ek[0]].get("s_m", 0.0)), float(pole_dicts[ek[1]].get("s_m", 0.0))),
            pos_map[ek[0]][0],
            pos_map[ek[0]][2],
            pos_map[ek[1]][0],
            pos_map[ek[1]][2],
        ),
    ):
        if a not in kept_poles or b not in kept_poles:
            continue
        pa_pos = pole_dicts[a]["pos"]
        pb_pos = pole_dicts[b]["pos"]
        w_out: dict[str, Any] = {
            "p0": [pa_pos[0], pa_pos[1], pa_pos[2]],
            "p1": [pb_pos[0], pb_pos[1], pb_pos[2]],
            "mode": "pole_span",
            "sag_m": edge_meta[(a, b)]["sag_m"],
            "bundle": True,
        }
        if edge_meta[(a, b)].get("km_tag"):
            w_out["km_tag"] = edge_meta[(a, b)]["km_tag"]
        new_pole_wires.append(w_out)

    sector["props"] = new_props
    sector["overhead_wires"] = hv_wires + new_pole_wires

    # === STRICT SELF-VERIFICATION ===
    for k, prev_h in frozen_before.items():
        if _sha_obj(sector.get(k)) != prev_h:
            raise AssertionError(f"Frozen key '{k}' mutated in {sector_id}!")
    non_pole_props_after = _sha_obj([it for it in sector["props"] if not _is_utility_pole(it)])
    if non_pole_props_after != non_pole_props_before:
        raise AssertionError(f"Non-utility-pole props mutated in {sector_id}!")
    if (sector.get("connector_out") or {}).get("node_id") != expected_connector_out_id:
        raise AssertionError(f"connector_out mismatch in {sector_id}!")
    neutral_issues = audit_text_neutrality_and_emoji(json.dumps(sector["overhead_wires"], ensure_ascii=False))
    if neutral_issues:
        raise AssertionError(f"Neutrality/0-Emoji failure in {sector_id}: {neutral_issues}")

    after_audit = audit_sector(sector, aabbs, ctx)
    after_pole_issues = after_audit["total_issues"] - after_audit["bad_lamp_dir"]
    if after_pole_issues != 0:
        raise AssertionError(f"Repair left residual pole/wire issues in {sector_id}: {after_audit}")

    written = False
    if not dry_run:
        written = _atomic_write_json_preserve_style(path, sector, compact=compact)

    return {
        "sector_id": sector_id,
        "before": before_audit,
        "after": after_audit,
        "changed": written,
        "actions": actions,
    }


def _print_audit_table(rows: Sequence[dict[str, Any]], title: str) -> None:
    print(f"\n=== {title} ===")
    hdr = (
        f"{'Sector':<26} | {'Poles':>5} | {'Wires':>5} | {'HV':>2} | "
        f"{'OrphP':>5} | {'OrphW':>5} | {'MisRot':>6} | {'BadMY':>5} | "
        f"{'Lamp':>4} | {'PInB':>4} | {'WInB':>4} | {'BadLampDir':>10}"
    )
    print(hdr)
    print("-" * len(hdr))
    tot = collections.Counter()
    for r in rows:
        print(
            f"{r['sector_id']:<26} | {r['poles']:>5} | {r['pole_wires']:>5} | {r['hv_wires']:>2} | "
            f"{r['orphan_poles']:>5} | {r['orphan_wire_ends']:>5} | {r['misrot_poles']:>6} | {r['bad_mode_or_y']:>5} | "
            f"{r['lamp_hits']:>4} | {r['poles_in_bldg']:>4} | {r['wires_hit_bldg']:>4} | {r['bad_lamp_dir']:>10}"
        )
        for k in (
            "poles", "pole_wires", "hv_wires", "orphan_poles", "orphan_wire_ends",
            "misrot_poles", "bad_mode_or_y", "lamp_hits", "poles_in_bldg", "wires_hit_bldg", "bad_lamp_dir",
        ):
            tot[k] += int(r[k])
    print("-" * len(hdr))
    print(
        f"{'TOTAL':<26} | {tot['poles']:>5} | {tot['pole_wires']:>5} | {tot['hv_wires']:>2} | "
        f"{tot['orphan_poles']:>5} | {tot['orphan_wire_ends']:>5} | {tot['misrot_poles']:>6} | {tot['bad_mode_or_y']:>5} | "
        f"{tot['lamp_hits']:>4} | {tot['poles_in_bldg']:>4} | {tot['wires_hit_bldg']:>4} | {tot['bad_lamp_dir']:>10}"
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="v0.2.18 Rev 6.5 utility pole & wire synchronization overhaul.")
    parser.add_argument("--audit-only", "--verify", dest="audit_only", action="store_true", help="Audit all sectors without modifying files.")
    parser.add_argument("--dry-run", action="store_true", help="Run repair & verification in memory without writing.")
    parser.add_argument("--verify-idempotent", action="store_true", help="Run repair twice and assert ZERO byte diff on Run 2.")
    args = parser.parse_args(list(argv) if argv is not None else None)

    aabbs = v0215.load_catalog_true_aabbs()

    if args.audit_only:
        rows = []
        for path, _ in SECTOR_SPECS:
            if not os.path.isfile(path):
                continue
            sector = json.load(open(path, "r", encoding="utf-8"))
            rows.append(audit_sector(sector, aabbs))
        _print_audit_table(rows, f"v0.2.18 POLE, WIRE & LAMP 8-CHECK AUDIT (ALL {len(rows)} SECTORS)")
        bad = sum(r["total_issues"] for r in rows)
        print(f"\n[AUDIT] total_issues={bad} ({'PASS 0/0/0/0/0/0/0/0' if bad == 0 else 'FAIL'})")
        return 0 if bad == 0 else 1

    results = [repair_sector(path, conn_id, aabbs, dry_run=args.dry_run) for path, conn_id in SECTOR_SPECS]
    _print_audit_table([r["before"] for r in results], "BEFORE REPAIR")
    _print_audit_table([r["after"] for r in results], "AFTER REPAIR")
    for r in results:
        print(f"  [{r['sector_id']}] written={r['changed']} actions={r['actions']}")

    if args.verify_idempotent and not args.dry_run:
        r2_res = [repair_sector(path, conn_id, aabbs, dry_run=False) for path, conn_id in SECTOR_SPECS]
        for r2_it in r2_res:
            if r2_it["changed"] or (r2_it["after"]["total_issues"] - r2_it["after"]["bad_lamp_dir"]) != 0:
                raise AssertionError(f"Idempotency check FAILED on {r2_it['sector_id']}: changed={r2_it['changed']}")
        print(f"\n[IDEMPOTENCY] Run 2 produced ZERO byte diff across all {len(r2_res)} sectors.")

    return 0 if sum(r["after"]["total_issues"] for r in results) == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
