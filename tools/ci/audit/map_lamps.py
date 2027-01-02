#!/usr/bin/env python3
"""ADR-0008 Rev 6.5 Hard CI Gate [LAMP_ARM_ORIENTATION] for curved & bridge streetlamps."""

import math

# Verified GLB fact: both prop_vn_lamp_single_curved and prop_vn_bridge_lamp_single
# extend their overhanging lamp arm along local -X. Under Godot Y-up right-handed
# rotation_y(yaw_rad), local (-1, 0, 0) maps to world (-cos(yaw_rad), sin(yaw_rad)).
LAMP_ARM_ORIENTATION_ASSETS = frozenset({
    "prop_vn_lamp_single_curved",
    "prop_vn_bridge_lamp_single",
})
LAMP_ARM_MIN_DOT = 0.70
LAMP_ARM_MEDIAN_SKIP_M = 1.0
LAMP_ARM_GRADE_TOL_M = 3.5
LAMP_ARM_CURB_PROXIMITY_M = 4.5


def _collect_lamp_road_polylines(sd: dict) -> list:
    """Collect road polylines from road_graph.edges and scenic_roads as lists of (x, y, z, width_m)."""
    polys = []
    rg = sd.get("road_graph")
    edges = (rg.get("edges") if isinstance(rg, dict) else None) or []
    for e in edges:
        if not isinstance(e, dict):
            continue
        cps = e.get("control_points") or []
        def_w = max(float(e.get("width_m", 12.0)), 4.0)
        pts = []
        for c in cps:
            if isinstance(c, (list, tuple)) and len(c) >= 3:
                w = float(c[4]) if len(c) >= 5 else def_w
                pts.append((float(c[0]), float(c[1]), float(c[2]), max(w, 4.0)))
        if len(pts) >= 2:
            polys.append(pts)

    for sr in sd.get("scenic_roads") or []:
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


def _closest_point_on_polyline(px: float, pz: float, pts: list):
    """Project (px, pz) onto nearest segment of polyline pts -> (dist, qx, qy, qz, half_w)."""
    best_d2 = 1e30
    best = None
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


def _audit_lamp_arm_orientations(sd: dict) -> list:
    """Return list of misoriented curved/bridge streetlamps (dot <= 0.70 against roadway)."""
    props = sd.get("props") or []
    if not isinstance(props, list) or not props:
        return []
    polys = _collect_lamp_road_polylines(sd)
    if not polys:
        return []

    bad = []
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

        same_grade = []
        any_grade = []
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


def _check_lamp_arm_orientation(sd: dict, rel: str, errors: list) -> int:
    """Enforce ADR-0008 Rev 6.5 [LAMP_ARM_ORIENTATION] Hard CI Gate on all curved & bridge streetlamps."""
    bad = _audit_lamp_arm_orientations(sd)
    if bad:
        sample = bad[0]
        s_val = sample.get("s_m")
        s_str = (
            f"{float(s_val):.1f}"
            if isinstance(s_val, (int, float)) and not isinstance(s_val, bool)
            else "n/a"
        )
        errors.append(
            f"[LAMP_ARM_ORIENTATION] Sector {rel}: {len(bad)} streetlamp(s) point away from roadway "
            f"(dot <= {LAMP_ARM_MIN_DOT:.2f}, sample: {sample['asset']} at s={s_str} "
            f"yaw={sample['yaw_rad']:.4f} dot={sample['dot']:.3f})!"
        )
    return len(bad)
