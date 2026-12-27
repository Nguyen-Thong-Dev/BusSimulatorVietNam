"""Geometric toolkit for trimming overlapping branch ribbons cleanly outside parent carriageways
and emitting watertight 3D `junction_aprons` matching world/map/RoadJunctionMesher.gd (v0.2.4).

Core capabilities:
  - sample_edge_3d / sample_edge_frame_at_s : exact RoadGraph.gd Catmull-Rom (LUT_SUBSTEPS = 6)
  - trim_branch_against_parent              : trims start/end outside parent carriageway + 0.000 m grade lock
  - build_bell_mouth_apron                  : smooth Bezier-fillet 3D junction_apron + outward curb_arcs + markings
  - build_crossover_apron                   : flush 3D asphalt bridge across narrow parallel divider gaps
  - build_parallel_apron_splice             : trims both ends of parallel bay/loop + dual flared yard_concrete aprons
  - audit_road_overlaps                     : dense 2.0 m overlap, join-step & apron polygon validator
"""

from __future__ import annotations

import math
from typing import Any, Callable

LUT_SUBSTEPS = 6


def _clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else (hi if v > hi else v)


def _lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def _smoothstep(e0: float, e1: float, x: float) -> float:
    t = _clamp((x - e0) / max(e1 - e0, 1e-6), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _r3(v: float) -> float:
    return round(float(v), 3)


def _norm2(x: float, z: float) -> tuple[float, float]:
    l = math.hypot(x, z)
    if l < 1e-9:
        return (0.0, -1.0)
    return (x / l, z / l)


def _right_from_fwd(tx: float, tz: float) -> tuple[float, float]:
    nx, nz = _norm2(tx, tz)
    return (-nz, nx)


def _catmull3(
    p0: tuple[float, float, float],
    p1: tuple[float, float, float],
    p2: tuple[float, float, float],
    p3: tuple[float, float, float],
    t: float,
) -> tuple[float, float, float]:
    t2 = t * t
    t3 = t2 * t
    return (
        0.5 * ((2.0 * p1[0]) + (-p0[0] + p2[0]) * t + (2.0 * p0[0] - 5.0 * p1[0] + 4.0 * p2[0] - p3[0]) * t2 + (-p0[0] + 3.0 * p1[0] - 3.0 * p2[0] + p3[0]) * t3),
        0.5 * ((2.0 * p1[1]) + (-p0[1] + p2[1]) * t + (2.0 * p0[1] - 5.0 * p1[1] + 4.0 * p2[1] - p3[1]) * t2 + (-p0[1] + 3.0 * p1[1] - 3.0 * p2[1] + p3[1]) * t3),
        0.5 * ((2.0 * p1[2]) + (-p0[2] + p2[2]) * t + (2.0 * p0[2] - 5.0 * p1[2] + 4.0 * p2[2] - p3[2]) * t2 + (-p0[2] + 3.0 * p1[2] - 3.0 * p2[2] + p3[2]) * t3),
    )


def _catmull3_tan(
    p0: tuple[float, float, float],
    p1: tuple[float, float, float],
    p2: tuple[float, float, float],
    p3: tuple[float, float, float],
    t: float,
) -> tuple[float, float, float]:
    t2 = t * t
    return (
        0.5 * ((-p0[0] + p2[0]) + (4.0 * p0[0] - 10.0 * p1[0] + 8.0 * p2[0] - 2.0 * p3[0]) * t + (-3.0 * p0[0] + 9.0 * p1[0] - 9.0 * p2[0] + 3.0 * p3[0]) * t2),
        0.5 * ((-p0[1] + p2[1]) + (4.0 * p0[1] - 10.0 * p1[1] + 8.0 * p2[1] - 2.0 * p3[1]) * t + (-3.0 * p0[1] + 9.0 * p1[1] - 9.0 * p2[1] + 3.0 * p3[1]) * t2),
        0.5 * ((-p0[2] + p2[2]) + (4.0 * p0[2] - 10.0 * p1[2] + 8.0 * p2[2] - 2.0 * p3[2]) * t + (-3.0 * p0[2] + 9.0 * p1[2] - 9.0 * p2[2] + 3.0 * p3[2]) * t2),
    )


def _build_edge_lut(edge: dict) -> dict:
    """Build exact RoadGraph.gd LUT (LUT_SUBSTEPS = 6) for an edge."""
    raw_cps = edge.get("control_points") or []
    def_w = max(float(edge.get("width_m", 16.0)), 4.0)
    cp_pos: list[tuple[float, float, float]] = []
    cp_w: list[float] = []
    for cp in raw_cps:
        if isinstance(cp, (list, tuple)) and len(cp) >= 3:
            cp_pos.append((float(cp[0]), float(cp[1]), float(cp[2])))
            cp_w.append(float(cp[4]) if len(cp) >= 5 else def_w)
    if len(cp_pos) < 2:
        return {"ls": [], "lpos": [], "lfwd": [], "lw": [], "cp_s": [], "length_m": 0.0}

    seg_cnt = len(cp_pos) - 1
    ls: list[float] = []
    lpos: list[tuple[float, float, float]] = []
    lfwd: list[tuple[float, float, float]] = []
    lw: list[float] = []
    cp_s: list[float] = []
    acc_s = 0.0
    prev_p = cp_pos[0]

    for seg in range(seg_cnt):
        p0 = cp_pos[max(seg - 1, 0)]
        p1 = cp_pos[seg]
        p2 = cp_pos[min(seg + 1, len(cp_pos) - 1)]
        p3 = cp_pos[min(seg + 2, len(cp_pos) - 1)]
        n_sub = LUT_SUBSTEPS if seg < seg_cnt - 1 else (LUT_SUBSTEPS + 1)
        for sub in range(n_sub):
            t = sub / float(LUT_SUBSTEPS)
            pt = _catmull3(p0, p1, p2, p3, t)
            tv = _catmull3_tan(p0, p1, p2, p3, t)
            tlen = math.sqrt(tv[0] * tv[0] + tv[1] * tv[1] + tv[2] * tv[2])
            if tlen < 1e-6:
                tv = (p2[0] - p1[0], p2[1] - p1[1], p2[2] - p1[2])
                tlen = math.sqrt(tv[0] * tv[0] + tv[1] * tv[1] + tv[2] * tv[2])
            fwd = (tv[0] / tlen, tv[1] / tlen, tv[2] / tlen) if tlen > 1e-8 else (0.0, 0.0, -1.0)
            if lpos:
                acc_s += math.sqrt((pt[0] - prev_p[0]) ** 2 + (pt[1] - prev_p[1]) ** 2 + (pt[2] - prev_p[2]) ** 2)
            prev_p = pt
            if sub == 0:
                cp_s.append(acc_s)
            ls.append(acc_s)
            lpos.append(pt)
            lfwd.append(fwd)
            lw.append(_lerp(cp_w[seg], cp_w[seg + 1], t))
    cp_s.append(acc_s)
    return {"ls": ls, "lpos": lpos, "lfwd": lfwd, "lw": lw, "cp_s": cp_s, "length_m": acc_s}


def _sample_lut(lut: dict, s_q: float) -> tuple[float, float, float, float, float, float, float, float, float, float]:
    """Sample exact 10-tuple (x, y, z, tx, ty, tz, rx, rz, width_m, s) from an edge LUT."""
    ls = lut["ls"]
    lpos = lut["lpos"]
    lfwd = lut["lfwd"]
    lw = lut["lw"]
    tot = ls[-1]
    sq = _clamp(s_q, 0.0, tot)
    lo, hi = 0, len(ls) - 2
    while lo < hi:
        mid = (lo + hi + 1) >> 1
        if ls[mid] <= sq:
            lo = mid
        else:
            hi = mid - 1
    ds = max(ls[lo + 1] - ls[lo], 1e-6)
    t = _clamp((sq - ls[lo]) / ds, 0.0, 1.0)
    a, b = lpos[lo], lpos[lo + 1]
    fa, fb = lfwd[lo], lfwd[lo + 1]
    x = _lerp(a[0], b[0], t)
    y = _lerp(a[1], b[1], t)
    z = _lerp(a[2], b[2], t)
    fx = _lerp(fa[0], fb[0], t)
    fy = _lerp(fa[1], fb[1], t)
    fz = _lerp(fa[2], fb[2], t)
    fl = math.sqrt(fx * fx + fy * fy + fz * fz)
    if fl > 1e-8:
        tx, ty, tz = fx / fl, fy / fl, fz / fl
    else:
        tx, ty, tz = 0.0, 0.0, -1.0
    rx, rz = _right_from_fwd(tx, tz)
    w = _lerp(lw[lo], lw[lo + 1], t)
    return (x, y, z, tx, ty, tz, rx, rz, w, sq)


def sample_edge_frame_at_s(edge: dict, s_q: float) -> tuple[float, float, float, float, float, float, float, float, float, float]:
    """Sample exact RoadGraph.gd frame (x, y, z, tx, ty, tz, rx, rz, width_m, s) at local arc-length s_q."""
    lut = _build_edge_lut(edge)
    if len(lut["ls"]) < 2:
        raise ValueError(f"Edge '{edge.get('id')}' has < 2 valid control points")
    return _sample_lut(lut, s_q)


def sample_edge_3d(edge: dict, step_m: float = 1.5) -> list[tuple[float, float, float, float, float, float, float, float, float, float]]:
    """Dense 3D Catmull-Rom polyline (x, y, z, tx, ty, tz, rx, rz, width_m, s) matching RoadGraph.gd."""
    lut = _build_edge_lut(edge)
    if len(lut["ls"]) < 2:
        return []
    tot = lut["length_m"]
    if tot < 1e-4:
        return [_sample_lut(lut, 0.0)]
    n_seg = max(1, int(math.ceil(tot / max(step_m, 0.1))))
    return [_sample_lut(lut, tot * (k / float(n_seg))) for k in range(n_seg + 1)]


def _project_xz_onto_samples(
    px: float,
    pz: float,
    samples: list[tuple[float, float, float, float, float, float, float, float, float, float]],
) -> dict:
    """Project 2D point (px, pz) onto closest segment of a sampled 3D edge polyline."""
    best_d2 = 1e30
    best_res: dict | None = None
    for i in range(len(samples) - 1):
        a = samples[i]
        b = samples[i + 1]
        abx = b[0] - a[0]
        abz = b[2] - a[2]
        ab2 = abx * abx + abz * abz
        t = _clamp(((px - a[0]) * abx + (pz - a[2]) * abz) / ab2, 0.0, 1.0) if ab2 > 1e-9 else 0.0
        cx = a[0] + abx * t
        cy = a[1] + (b[1] - a[1]) * t
        cz = a[2] + abz * t
        dx = px - cx
        dz = pz - cz
        d2 = dx * dx + dz * dz
        if d2 < best_d2:
            best_d2 = d2
            tx, ty, tz = _lerp(a[3], b[3], t), _lerp(a[4], b[4], t), _lerp(a[5], b[5], t)
            tl = math.sqrt(tx * tx + ty * ty + tz * tz) or 1.0
            tx, ty, tz = tx / tl, ty / tl, tz / tl
            rx, rz = _right_from_fwd(tx, tz)
            w = _lerp(a[8], b[8], t)
            s_val = _lerp(a[9], b[9], t)
            signed_lat = dx * rx + dz * rz
            best_res = {
                "dist_m": math.sqrt(d2),
                "signed_lat": signed_lat,
                "pos": (cx, cy, cz),
                "fwd": (tx, ty, tz),
                "right": (rx, rz),
                "hw": w * 0.5,
                "s": s_val,
            }
    assert best_res is not None
    return best_res


def _ray_intersect_2d(
    ax: float, az: float, dax: float, daz: float,
    bx: float, bz: float, dbx: float, dbz: float,
) -> tuple[bool, float, float, float, float]:
    """Solve a + u*da = b + v*db in 2D XZ. Returns (ok, u, v, ix, iz)."""
    det = dax * (-dbz) - daz * (-dbx)
    if abs(det) < 1e-5:
        return (False, 0.0, 0.0, 0.0, 0.0)
    rx = bx - ax
    rz = bz - az
    u = (rx * (-dbz) - rz * (-dbx)) / det
    v = (dax * rz - daz * rx) / det
    return (True, u, v, ax + u * dax, az + u * daz)


def _ray_hit_parent_outer_edge(
    ox: float,
    oz: float,
    dx: float,
    dz: float,
    parent_lut: dict,
    parent_samples: list[tuple[float, float, float, float, float, float, float, float, float, float]],
    side_sign: float,
    hint_s: float,
) -> tuple[float, tuple[float, float, float]]:
    """Intersect ray (ox, oz) + u*(dx, dz) with parent's outer edge (center + side_sign*hw*right)."""
    s_cur = hint_s
    ndx, ndz = _norm2(dx, dz)
    for _ in range(5):
        pf = _sample_lut(parent_lut, s_cur)
        phw = pf[8] * 0.5
        ex = pf[0] + pf[6] * (side_sign * phw)
        ez = pf[2] + pf[7] * (side_sign * phw)
        ptx, ptz = _norm2(pf[3], pf[5])
        ok, u, v, ix, iz = _ray_intersect_2d(ox, oz, ndx, ndz, ex, ez, ptx, ptz)
        if not ok or abs(v) > 65.0:
            proj = _project_xz_onto_samples(ox, oz, parent_samples)
            s_cur = proj["s"]
            break
        s_next = _clamp(s_cur + v, 0.0, parent_lut["length_m"])
        if abs(s_next - s_cur) < 1e-3:
            s_cur = s_next
            break
        s_cur = s_next
    pf = _sample_lut(parent_lut, s_cur)
    phw = pf[8] * 0.5
    return s_cur, (pf[0] + pf[6] * (side_sign * phw), pf[1], pf[2] + pf[7] * (side_sign * phw))


def _rebuild_trimmed_cps(
    orig_cps: list[list[float]],
    lut: dict,
    s_trim: float,
    which_end: str,
    min_cp_gap_m: float = 3.5,
) -> list[list[float]]:
    """Slice an edge's control points cleanly at s_trim without introducing short sliver kinks."""
    cp_s = lut["cp_s"]
    tot = lut["length_m"]
    pt_trim = _sample_lut(lut, s_trim)
    trim_cp = [_r3(pt_trim[0]), _r3(pt_trim[1]), _r3(pt_trim[2]), 0.0]

    if which_end == "start":
        kept = [list(orig_cps[i]) for i in range(len(orig_cps)) if cp_s[i] > s_trim + min_cp_gap_m]
        if not kept:
            pt_end = _sample_lut(lut, tot)
            kept = [[_r3(pt_end[0]), _r3(pt_end[1]), _r3(pt_end[2]), 0.0]]
        # Insert tangent anchor if first kept CP is far away so Catmull-Rom keeps exact tangent
        first_kept_s = next((cp_s[i] for i in range(len(orig_cps)) if cp_s[i] > s_trim + min_cp_gap_m), tot)
        if first_kept_s - s_trim > 13.0 and (s_trim + 6.5) < first_kept_s - 3.5:
            pa = _sample_lut(lut, s_trim + 6.5)
            return [trim_cp, [_r3(pa[0]), _r3(pa[1]), _r3(pa[2]), 0.0]] + kept
        return [trim_cp] + kept
    else:
        kept = [list(orig_cps[i]) for i in range(len(orig_cps)) if cp_s[i] < s_trim - min_cp_gap_m]
        if not kept:
            pt_start = _sample_lut(lut, 0.0)
            kept = [[_r3(pt_start[0]), _r3(pt_start[1]), _r3(pt_start[2]), 0.0]]
        last_kept_s = next((cp_s[i] for i in range(len(orig_cps) - 1, -1, -1) if cp_s[i] < s_trim - min_cp_gap_m), 0.0)
        if s_trim - last_kept_s > 13.0 and (s_trim - 6.5) > last_kept_s + 3.5:
            pa = _sample_lut(lut, s_trim - 6.5)
            return kept + [[_r3(pa[0]), _r3(pa[1]), _r3(pa[2]), 0.0], trim_cp]
        return kept + [trim_cp]


def trim_branch_against_parent(
    branch_edge: dict,
    parent_edge: dict,
    which_end: str,
    setback_m: float = 0.15,
    match_grade_dist_m: float = 32.0,
    extra_mouth_setback_m: float = 0.0,
    keep_min_len_m: float = 10.0,
) -> dict:
    """Trim start or end of `branch_edge` cleanly outside `parent_edge` carriageway and lock Y smoothly.

    Mutates `branch_edge["control_points"]` in-place and returns exact `attach_info` for apron building.
    """
    if which_end not in ("start", "end"):
        raise ValueError(f"which_end must be 'start' or 'end', got {which_end!r}")

    parent_lut = _build_edge_lut(parent_edge)
    parent_samples = sample_edge_3d(parent_edge, step_m=1.0)
    branch_lut = _build_edge_lut(branch_edge)
    tot_b = branch_lut["length_m"]
    branch_hw = float(branch_edge["width_m"]) * 0.5

    # 1. Determine the true approach side_sign (+1 or -1 relative to parent_right) from branch interior
    side_sign = 0.0
    for frac in (0.35, 0.50, 0.25, 0.65, 0.15, 0.85):
        s_probe = (tot_b * frac) if which_end == "start" else (tot_b * (1.0 - frac))
        bf = _sample_lut(branch_lut, s_probe)
        pr = _project_xz_onto_samples(bf[0], bf[2], parent_samples)
        if abs(pr["signed_lat"]) > pr["hw"] + 3.0:
            side_sign = 1.0 if pr["signed_lat"] >= 0.0 else -1.0
            break
    if side_sign == 0.0:
        bf = _sample_lut(branch_lut, tot_b * 0.5)
        pr = _project_xz_onto_samples(bf[0], bf[2], parent_samples)
        side_sign = 1.0 if pr["signed_lat"] >= 0.0 else -1.0

    # 2. Walk from junction end inward at 0.25 m step until BOTH outer corners clear parent_hw + setback_m
    step_scan = 0.25
    n_scan = max(2, int(math.ceil(tot_b / step_scan)))
    s_clear: float | None = None
    for k in range(n_scan + 1):
        s_cur = (tot_b * (k / float(n_scan))) if which_end == "start" else (tot_b * (1.0 - k / float(n_scan)))
        bf = _sample_lut(branch_lut, s_cur)
        bx, _, bz, _, _, _, rx, rz, _, _ = bf
        ok_all = True
        for side_c in (-1.0, 0.0, 1.0):
            cx = bx + rx * (side_c * branch_hw)
            cz = bz + rz * (side_c * branch_hw)
            pr = _project_xz_onto_samples(cx, cz, parent_samples)
            if pr["signed_lat"] * side_sign < pr["hw"] + setback_m:
                ok_all = False
                break
        if ok_all:
            s_clear = s_cur
            break

    if s_clear is None:
        raise ValueError(
            f"Branch '{branch_edge['id']}' ({which_end}) never clears parent '{parent_edge['id']}'!"
        )

    # Apply optional extra mouth setback for roomy curved bell-mouth fillets
    if which_end == "start":
        s_trim = min(tot_b - keep_min_len_m, s_clear + max(0.0, extra_mouth_setback_m))
    else:
        s_trim = max(keep_min_len_m, s_clear - max(0.0, extra_mouth_setback_m))

    orig_cps = [list(c) for c in branch_edge["control_points"]]

    # 3. Rebuild control points & verify zero post-Catmull-Rom chord bulge into parent
    for _attempt in range(5):
        new_cps = _rebuild_trimmed_cps(orig_cps, branch_lut, s_trim, which_end)
        branch_edge["control_points"] = new_cps
        new_lut = _build_edge_lut(branch_edge)
        new_tot = new_lut["length_m"]
        # Check first 14 m from trimmed end
        encroached = False
        check_span = min(new_tot, 14.0)
        for j in range(29):
            d_chk = check_span * (j / 28.0)
            s_chk = d_chk if which_end == "start" else (new_tot - d_chk)
            bf = _sample_lut(new_lut, s_chk)
            for side_c in (-1.0, 0.0, 1.0):
                cx = bf[0] + bf[6] * (side_c * branch_hw)
                cz = bf[2] + bf[7] * (side_c * branch_hw)
                pr = _project_xz_onto_samples(cx, cz, parent_samples)
                if pr["signed_lat"] * side_sign < pr["hw"] + setback_m - 0.04:
                    encroached = True
                    break
            if encroached:
                break
        if not encroached:
            break
        s_trim = (s_trim + 0.50) if which_end == "start" else (s_trim - 0.50)

    # 4. Exact elevation lock to parent outer edge intersection (dy = 0.000 m!)
    new_lut = _build_edge_lut(branch_edge)
    new_tot = new_lut["length_m"]
    end_frame = _sample_lut(new_lut, 0.0 if which_end == "start" else new_tot)
    # Direction FROM trimmed branch INTO parent road:
    if which_end == "start":
        into_tx, into_ty, into_tz = -end_frame[3], -end_frame[4], -end_frame[5]
    else:
        into_tx, into_ty, into_tz = end_frame[3], end_frame[4], end_frame[5]
    into_rx, into_rz = _right_from_fwd(into_tx, into_tz)

    proj_hint = _project_xz_onto_samples(end_frame[0], end_frame[2], parent_samples)
    parent_hit_s, parent_outer_hit = _ray_hit_parent_outer_edge(
        end_frame[0], end_frame[2], into_tx, into_tz,
        parent_lut, parent_samples, side_sign, proj_hint["s"],
    )
    # Use perpendicular projection onto parent for crown elevation so skewed/diagonal mouths
    # lie strictly in the tangent plane of a sloped parent highway (zero trench, zero DEM bleed!).
    parent_proj_frame = _sample_lut(parent_lut, proj_hint["s"])
    parent_hit_frame = _sample_lut(parent_lut, parent_hit_s)
    orig_end_y = end_frame[1]
    target_end_y = parent_proj_frame[1]
    delta_y = target_end_y - orig_end_y

    if abs(delta_y) > 1e-5:
        cps = branch_edge["control_points"]
        cp_s_new = new_lut["cp_s"]
        for i in range(len(cps)):
            d_end = cp_s_new[i] if which_end == "start" else (new_tot - cp_s_new[i])
            if d_end < match_grade_dist_m:
                w_blend = 1.0 - _smoothstep(0.0, match_grade_dist_m, d_end)
                cps[i][1] = _r3(float(cps[i][1]) + delta_y * w_blend)
        # Lock endpoint exact Y
        if which_end == "start":
            cps[0][1] = _r3(target_end_y)
        else:
            cps[-1][1] = _r3(target_end_y)

    # Re-sample final exact frame after elevation lock
    final_lut = _build_edge_lut(branch_edge)
    final_tot = final_lut["length_m"]
    final_end = _sample_lut(final_lut, 0.0 if which_end == "start" else final_tot)
    if which_end == "start":
        into_tx, into_ty, into_tz = -final_end[3], -final_end[4], -final_end[5]
    else:
        into_tx, into_ty, into_tz = final_end[3], final_end[4], final_end[5]
    into_rx, into_rz = _right_from_fwd(into_tx, into_tz)

    return {
        "branch_id": str(branch_edge["id"]),
        "parent_id": str(parent_edge["id"]),
        "which_end": which_end,
        "branch_end_pos": (final_end[0], final_end[1], final_end[2]),
        "branch_fwd": (into_tx, into_ty, into_tz),
        "branch_right": (into_rx, into_rz),
        "branch_hw": branch_hw,
        "parent_hit_s": parent_hit_s,
        "parent_hit_pos": (parent_hit_frame[0], parent_hit_frame[1], parent_hit_frame[2]),
        "parent_outer_hit_pos": parent_outer_hit,
        "parent_fwd": (parent_hit_frame[3], parent_hit_frame[4], parent_hit_frame[5]),
        "parent_right": (parent_hit_frame[6], parent_hit_frame[7]),
        "parent_hw": parent_hit_frame[8] * 0.5,
        "side_sign": side_sign,
        "orig_end_y": orig_end_y,
        "target_end_y": target_end_y,
        "dy_fixed": delta_y,
    }


def _poly_signed_area_xz(pts3: list[list[float]]) -> float:
    s = 0.0
    n = len(pts3)
    for i in range(n):
        ax, az = pts3[i][0], pts3[i][2]
        bx, bz = pts3[(i + 1) % n][0], pts3[(i + 1) % n][2]
        s += ax * bz - bx * az
    return 0.5 * s


def _segs_intersect_2d(
    a: tuple[float, float], b: tuple[float, float],
    c: tuple[float, float], d: tuple[float, float],
) -> bool:
    def orient(p: tuple[float, float], q: tuple[float, float], r: tuple[float, float]) -> float:
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

    o1 = orient(a, b, c)
    o2 = orient(a, b, d)
    o3 = orient(c, d, a)
    o4 = orient(c, d, b)
    return (o1 * o2 < -1e-6) and (o3 * o4 < -1e-6)


def _polygon_is_simple_xz(pts3: list[list[float]]) -> bool:
    n = len(pts3)
    if n < 3:
        return False
    pts2 = [(p[0], p[2]) for p in pts3]
    for i in range(n):
        a, b = pts2[i], pts2[(i + 1) % n]
        for j in range(i + 2, n):
            if i == 0 and j == n - 1:
                continue
            if _segs_intersect_2d(a, b, pts2[j], pts2[(j + 1) % n]):
                return False
    return True


def _dedup_poly_xyz(pts3: list[list[float]], min_dist: float = 0.08) -> list[list[float]]:
    out: list[list[float]] = []
    for p in pts3:
        if not out or math.hypot(p[0] - out[-1][0], p[2] - out[-1][2]) >= min_dist:
            out.append([_r3(p[0]), _r3(p[1]), _r3(p[2])])
    while len(out) >= 2 and math.hypot(out[0][0] - out[-1][0], out[0][2] - out[-1][2]) < min_dist:
        out.pop()
    return out


def _sample_fillet_curve(
    b_pt: tuple[float, float, float],
    b_tan_into: tuple[float, float],
    e_pt: tuple[float, float, float],
    e_tan_toward_jct: tuple[float, float],
    parent_samples: list[tuple[float, float, float, float, float, float, float, float, float, float]],
    side_sign: float,
    n_seg: int = 6,
) -> list[list[float]]:
    """Build a smooth 3D fillet polyline from branch corner `b_pt` (t=0) to parent edge `e_pt` (t=1).

    Uses tangent-matched quadratic Bezier when the corner rays intersect cleanly on the outer side;
    falls back to G1 cubic Hermite/Bezier for shallow grazing merge angles. Guarantees every point
    stays strictly on the outer side of the parent carriageway and interpolates Y smoothly (0.000 m seam!).
    """
    nbx, nbz = _norm2(b_tan_into[0], b_tan_into[1])
    nex, nez = _norm2(e_tan_toward_jct[0], e_tan_toward_jct[1])
    chord = math.hypot(e_pt[0] - b_pt[0], e_pt[2] - b_pt[2])

    ok, u, v, qx, qz = _ray_intersect_2d(b_pt[0], b_pt[2], nbx, nbz, e_pt[0], e_pt[2], nex, nez)
    use_quad = False
    if ok and 0.15 <= u <= max(35.0, chord * 2.2) and 0.15 <= v <= max(35.0, chord * 2.2):
        pr_q = _project_xz_onto_samples(qx, qz, parent_samples)
        if pr_q["signed_lat"] * side_sign >= pr_q["hw"] - 0.12:
            use_quad = True

    def _eval_fillet_y(px: float, pz: float, t_val: float, pr_local: dict) -> float:
        if t_val <= 1e-6:
            return b_pt[1]
        if t_val >= 1.0 - 1e-6:
            return e_pt[1]
        # Exact 1/(d+0.6)^2 IDW blend matching DemTerrainMesher.gd, plus smooth edge lock
        # within 0.25 m of parent outer edge so sloped grazing merges have 0.000 m vertical step!
        d_parent = max(0.0, pr_local["signed_lat"] * side_sign - pr_local["hw"])
        d_branch = math.hypot(px - b_pt[0], pz - b_pt[2])
        wp = (1.0 - (1.0 - t_val) ** 3) / ((d_parent + 0.6) ** 2)
        wb = (1.0 - t_val ** 3) / ((d_branch + 0.6) ** 2)
        y_idw = (wp * pr_local["pos"][1] + wb * b_pt[1]) / max(wp + wb, 1e-9)
        if d_parent < 0.45 and d_branch > 0.35:
            lock_t = _smoothstep(0.24, 0.45, d_parent)
            return _lerp(pr_local["pos"][1], y_idw, lock_t)
        return y_idw

    pts: list[list[float]] = []
    if use_quad:
        for k in range(n_seg + 1):
            t = k / float(n_seg)
            omt = 1.0 - t
            px = omt * omt * b_pt[0] + 2.0 * omt * t * qx + t * t * e_pt[0]
            pz = omt * omt * b_pt[2] + 2.0 * omt * t * qz + t * t * e_pt[2]
            pr = _project_xz_onto_samples(px, pz, parent_samples)
            if 0 < k < n_seg:
                min_lat = pr["hw"] + 0.02
                if pr["signed_lat"] * side_sign < min_lat:
                    shift = min_lat - pr["signed_lat"] * side_sign
                    px += pr["right"][0] * (side_sign * shift)
                    pz += pr["right"][1] * (side_sign * shift)
                    pr = _project_xz_onto_samples(px, pz, parent_samples)
            py = _eval_fillet_y(px, pz, t, pr)
            pts.append([_r3(px), _r3(py), _r3(pz)])
    else:
        # Cubic Bezier with G1 tangents: P1 along +b_tan_into, P2 along +e_tan_toward_jct
        h = max(0.5, chord * 0.36)
        p1x, p1z = b_pt[0] + nbx * h, b_pt[2] + nbz * h
        p2x, p2z = e_pt[0] + nex * h, e_pt[2] + nez * h
        # Clamp control handles strictly outside parent carriageway
        for is_p1, (cx, cz) in ((True, (p1x, p1z)), (False, (p2x, p2z))):
            pr = _project_xz_onto_samples(cx, cz, parent_samples)
            min_lat = pr["hw"] + 0.03
            if pr["signed_lat"] * side_sign < min_lat:
                shift = min_lat - pr["signed_lat"] * side_sign
                cx += pr["right"][0] * (side_sign * shift)
                cz += pr["right"][1] * (side_sign * shift)
                if is_p1:
                    p1x, p1z = cx, cz
                else:
                    p2x, p2z = cx, cz
        for k in range(n_seg + 1):
            t = k / float(n_seg)
            omt = 1.0 - t
            px = (omt ** 3) * b_pt[0] + 3.0 * omt * omt * t * p1x + 3.0 * omt * t * t * p2x + (t ** 3) * e_pt[0]
            pz = (omt ** 3) * b_pt[2] + 3.0 * omt * omt * t * p1z + 3.0 * omt * t * t * p2z + (t ** 3) * e_pt[2]
            pr = _project_xz_onto_samples(px, pz, parent_samples)
            if 0 < k < n_seg:
                min_lat = pr["hw"] + 0.02
                if pr["signed_lat"] * side_sign < min_lat:
                    shift = min_lat - pr["signed_lat"] * side_sign
                    px += pr["right"][0] * (side_sign * shift)
                    pz += pr["right"][1] * (side_sign * shift)
                    pr = _project_xz_onto_samples(px, pz, parent_samples)
            py = _eval_fillet_y(px, pz, t, pr)
            pts.append([_r3(px), _r3(py), _r3(pz)])
    return pts


def _resolve_outward_curb_side(pts3: list[list[float]], poly_centroid_xz: tuple[float, float]) -> float:
    """Compute RoadJunctionMesher curb_arc `side` (+1.0 or -1.0) so curb & sidewalk grow OUTWARD."""
    mid_i = len(pts3) // 2
    pa = pts3[max(0, mid_i - 1)]
    pb = pts3[min(len(pts3) - 1, mid_i + 1)]
    rx, rz = _right_from_fwd(pb[0] - pa[0], pb[2] - pa[2])
    mx, mz = pts3[mid_i][0], pts3[mid_i][2]
    out_dot = rx * (mx - poly_centroid_xz[0]) + rz * (mz - poly_centroid_xz[1])
    return 1.0 if out_dot >= 0.0 else -1.0


def build_bell_mouth_apron(
    apron_id: str,
    parent_edge: dict,
    attach_info: dict,
    radius_m: float = 10.0,
    material: str = "asphalt",
    emit_curbs: bool = True,
    sidewalk_w: float = 2.6,
    gravel: bool = False,
    span_back_m: float | None = None,
    span_fwd_m: float | None = None,
    snap_parent_step_m: float = 5.0,
    s_min_clamp: float | None = None,
    s_max_clamp: float | None = None,
    emit_yield_marking: bool = True,
    fillet_segments: int = 6,
) -> dict:
    """Generate a watertight CCW 3D bell-mouth `junction_apron` dict matching RoadJunctionMesher.gd."""
    parent_lut = _build_edge_lut(parent_edge)
    parent_len = parent_lut["length_m"]
    parent_samples = sample_edge_3d(parent_edge, step_m=1.0)
    side_sign = float(attach_info["side_sign"])
    b_pos = attach_info["branch_end_pos"]
    b_fwd = attach_info["branch_fwd"]
    b_right = attach_info["branch_right"]
    b_hw = float(attach_info["branch_hw"])
    s_hit = float(attach_info["parent_hit_s"])

    # Branch mouth outer corners (at exact branch_end_pos Y -> 0.000 m seam with branch!)
    c_left = (b_pos[0] - b_right[0] * b_hw, b_pos[1], b_pos[2] - b_right[1] * b_hw)
    c_right = (b_pos[0] + b_right[0] * b_hw, b_pos[1], b_pos[2] + b_right[1] * b_hw)

    s_left, _ = _ray_hit_parent_outer_edge(
        c_left[0], c_left[2], b_fwd[0], b_fwd[2], parent_lut, parent_samples, side_sign, s_hit
    )
    s_right, _ = _ray_hit_parent_outer_edge(
        c_right[0], c_right[2], b_fwd[0], b_fwd[2], parent_lut, parent_samples, side_sign, s_hit
    )

    # Order (b_back, b_fwd_pt) along parent_s; break ties cleanly when both rays clamp to a parent endpoint
    if abs(s_left - s_right) < 0.05:
        pr_l = _project_xz_onto_samples(c_left[0], c_left[2], parent_samples)
        pr_r = _project_xz_onto_samples(c_right[0], c_right[2], parent_samples)
        lat_l = pr_l["signed_lat"] * side_sign
        lat_r = pr_r["signed_lat"] * side_sign
        if s_hit >= parent_len - 1.0:
            # At parent END: outer corner (larger lat) flares back to E_back; inner corner joins E_fwd
            pair_orders = (
                ((c_left, s_left, c_right, s_right), (c_right, s_right, c_left, s_left))
                if lat_l >= lat_r
                else ((c_right, s_right, c_left, s_left), (c_left, s_left, c_right, s_right))
            )
        else:
            pair_orders = (
                ((c_left, s_left, c_right, s_right), (c_right, s_right, c_left, s_left))
                if lat_l <= lat_r
                else ((c_right, s_right, c_left, s_left), (c_left, s_left, c_right, s_right))
            )
    elif s_left < s_right:
        pair_orders = ((c_left, s_left, c_right, s_right), (c_right, s_right, c_left, s_left))
    else:
        pair_orders = ((c_right, s_right, c_left, s_left), (c_left, s_left, c_right, s_right))

    b_back, s_proj_back, b_fwd_pt, s_proj_fwd = pair_orders[0]

    r_back = radius_m if span_back_m is None else span_back_m
    r_fwd = radius_m if span_fwd_m is None else span_fwd_m
    s_back_raw = max(0.25, s_proj_back - r_back)
    s_fwd_raw = min(parent_len - 0.25, s_proj_fwd + r_fwd)
    if s_min_clamp is not None:
        s_back_raw = max(s_back_raw, s_min_clamp)
    if s_max_clamp is not None:
        s_fwd_raw = min(s_fwd_raw, s_max_clamp)

    # Align outer curb transitions to SectorBuilder's 5.0 m curb station grid so 0 curb gaps & 0 double curbs!
    if emit_curbs and snap_parent_step_m > 0.5:
        s_back_curb = math.floor(s_back_raw / snap_parent_step_m) * snap_parent_step_m
        s_fwd_curb = math.ceil(s_fwd_raw / snap_parent_step_m) * snap_parent_step_m
        if s_min_clamp is not None and s_back_curb < s_min_clamp:
            s_back_curb = math.ceil(s_min_clamp / snap_parent_step_m) * snap_parent_step_m
        if s_max_clamp is not None and s_fwd_curb > s_max_clamp:
            s_fwd_curb = math.floor(s_max_clamp / snap_parent_step_m) * snap_parent_step_m
        s_back_curb = _clamp(s_back_curb, 0.0, parent_len)
        s_fwd_curb = _clamp(s_fwd_curb, 0.0, parent_len)
        s_back_poly = min(s_proj_back - 0.5, s_back_curb + 0.12) if s_back_curb + 0.12 < s_proj_back - 0.5 else s_back_curb + 0.12
        s_fwd_poly = max(s_proj_fwd + 0.5, s_fwd_curb - 0.12) if s_fwd_curb - 0.12 > s_proj_fwd + 0.5 else s_fwd_curb - 0.12
    else:
        s_back_curb = s_back_raw
        s_fwd_curb = s_fwd_raw
        s_back_poly = s_back_raw
        s_fwd_poly = s_fwd_raw

    if s_fwd_poly <= s_back_poly + 1.0:
        s_back_poly = max(0.25, s_hit - b_hw - 2.0)
        s_fwd_poly = min(parent_len - 0.25, s_hit + b_hw + 2.0)
        s_back_curb, s_fwd_curb = s_back_poly, s_fwd_poly

    def parent_outer_pt(sq: float) -> tuple[float, float, float, float, float]:
        pf = _sample_lut(parent_lut, sq)
        phw = pf[8] * 0.5
        return (pf[0] + pf[6] * (side_sign * phw), pf[1], pf[2] + pf[7] * (side_sign * phw), pf[3], pf[5])

    # Sample parent outer edge densely along [s_back_poly, s_fwd_poly]
    n_par = max(2, int(math.ceil((s_fwd_poly - s_back_poly) / 3.0)))
    parent_edge_pts: list[list[float]] = []
    for k in range(n_par + 1):
        sk = _lerp(s_back_poly, s_fwd_poly, k / float(n_par))
        ox, oy, oz, _, _ = parent_outer_pt(sk)
        parent_edge_pts.append([_r3(ox), _r3(oy), _r3(oz)])

    eb_x, eb_y, eb_z, eb_tx, eb_tz = parent_outer_pt(s_back_poly)
    ef_x, ef_y, ef_z, ef_tx, ef_tz = parent_outer_pt(s_fwd_poly)

    # Smooth fillet curves (try alternate corner order if grazing angle ever crosses!)
    poly_xyz: list[list[float]] = []
    back_fillet: list[list[float]] = []
    fwd_fillet: list[list[float]] = []
    for cand_back, _, cand_fwd, _ in pair_orders:
        cand_back_f = _sample_fillet_curve(
            cand_back, (b_fwd[0], b_fwd[2]),
            (eb_x, eb_y, eb_z), (eb_tx, eb_tz),
            parent_samples, side_sign, n_seg=fillet_segments,
        )
        cand_fwd_f = _sample_fillet_curve(
            cand_fwd, (b_fwd[0], b_fwd[2]),
            (ef_x, ef_y, ef_z), (-ef_tx, -ef_tz),
            parent_samples, side_sign, n_seg=fillet_segments,
        )
        raw_poly: list[list[float]] = []
        raw_poly.extend(parent_edge_pts)
        raw_poly.extend(list(reversed(cand_fwd_f))[1:])
        raw_poly.append([_r3(b_pos[0]), _r3(b_pos[1]), _r3(b_pos[2])])
        raw_poly.extend(cand_back_f[:-1])
        cand_poly = _dedup_poly_xyz(raw_poly, min_dist=0.08)
        if _poly_signed_area_xz(cand_poly) < 0.0:
            cand_poly = list(reversed(cand_poly))
        if len(cand_poly) >= 3 and _polygon_is_simple_xz(cand_poly):
            poly_xyz = cand_poly
            back_fillet = cand_back_f
            fwd_fillet = cand_fwd_f
            break

    if len(poly_xyz) < 3 or not _polygon_is_simple_xz(poly_xyz):
        raise ValueError(f"Bell-mouth apron '{apron_id}' produced degenerate/self-intersecting polygon!")

    cx_poly = sum(p[0] for p in poly_xyz) / float(len(poly_xyz))
    cz_poly = sum(p[2] for p in poly_xyz) / float(len(poly_xyz))

    # Build outward curved curb_arcs
    curb_arcs: list[dict] = []
    if emit_curbs:
        ecb_x, ecb_y, ecb_z, _, _ = parent_outer_pt(s_back_curb)
        ecf_x, ecf_y, ecf_z, _, _ = parent_outer_pt(s_fwd_curb)

        arc_back = list(reversed(back_fillet))
        if math.hypot(ecb_x - arc_back[0][0], ecb_z - arc_back[0][2]) >= 0.05:
            arc_back = [[_r3(ecb_x), _r3(ecb_y), _r3(ecb_z)]] + arc_back
        arc_fwd = list(fwd_fillet)
        if math.hypot(ecf_x - arc_fwd[-1][0], ecf_z - arc_fwd[-1][2]) >= 0.05:
            arc_fwd = arc_fwd + [[_r3(ecf_x), _r3(ecf_y), _r3(ecf_z)]]

        for arc_pts in (arc_back, arc_fwd):
            side_val = _resolve_outward_curb_side(arc_pts, (cx_poly, cz_poly))
            curb_arcs.append({
                "points_xyz": arc_pts,
                "side": side_val,
                "sidewalk_w": round(float(sidewalk_w), 2),
                "gravel": bool(gravel),
            })

    # Optional dashed white yield/merge marking along parent carriageway outer edge
    markings: list[dict] = []
    if emit_yield_marking and (s_fwd_poly - s_back_poly) >= 4.0:
        ms0 = s_back_poly + 0.6
        ms1 = s_fwd_poly - 0.6
        nm = max(2, int(math.ceil((ms1 - ms0) / 3.0)))
        m_pts: list[list[float]] = []
        for k in range(nm + 1):
            sk = _lerp(ms0, ms1, k / float(nm))
            pf = _sample_lut(parent_lut, sk)
            phw = pf[8] * 0.5 - 0.25
            mx = pf[0] + pf[6] * (side_sign * phw)
            mz = pf[2] + pf[7] * (side_sign * phw)
            m_pts.append([_r3(mx), _r3(pf[1]), _r3(mz)])
        markings.append({
            "points_xyz": m_pts,
            "color": "white",
            "width_m": 0.16,
            "dashed": True,
            "dash_m": 2.5,
            "period_m": 5.0,
        })

    return {
        "id": apron_id,
        "material": material,
        "polygon_xyz": poly_xyz,
        "curb_arcs": curb_arcs,
        "markings": markings,
    }


def build_crossover_apron(
    apron_id: str,
    edge_a: dict,
    edge_b: dict,
    s_start_a: float,
    s_end_a: float,
    side_a: float,
    side_b: float,
    material: str = "asphalt",
    emit_markings: bool = True,
    step_m: float = 4.0,
) -> dict:
    """Emit a watertight 3D flush crossover `junction_apron` bridging the exact gap between two parallel roads
    (e.g. ml_xalo_km04_west outer edge at |lat|=11.30 and song_hanh_* inner edge at |lat|=12.90).

    Follows BOTH roads' exact 3D sloped elevation at every vertex (0.000 m vertical step!), opens
    outer Jersey dividers & solid edge stripes via SectorBuilder's apron_zones, and has 0 overlap.
    """
    lut_a = _build_edge_lut(edge_a)
    lut_b = _build_edge_lut(edge_b)
    samples_b = sample_edge_3d(edge_b, step_m=1.0)
    s0 = _clamp(min(s_start_a, s_end_a), 0.1, lut_a["length_m"] - 0.1)
    s1 = _clamp(max(s_start_a, s_end_a), 0.1, lut_a["length_m"] - 0.1)
    n_sub = max(2, int(math.ceil((s1 - s0) / max(step_m, 1.5))))

    pts_a: list[list[float]] = []
    pts_b: list[list[float]] = []
    for k in range(n_sub + 1):
        sk = _lerp(s0, s1, k / float(n_sub))
        fa = _sample_lut(lut_a, sk)
        hwa = fa[8] * 0.5
        ax = fa[0] + fa[6] * (side_a * hwa)
        ay = fa[1]
        az = fa[2] + fa[7] * (side_a * hwa)
        pts_a.append([_r3(ax), _r3(ay), _r3(az)])

        pr_b = _project_xz_onto_samples(ax, az, samples_b)
        fb = _sample_lut(lut_b, pr_b["s"])
        hwb = fb[8] * 0.5
        bx = fb[0] + fb[6] * (side_b * hwb)
        by = fb[1]
        bz = fb[2] + fb[7] * (side_b * hwb)
        pts_b.append([_r3(bx), _r3(by), _r3(bz)])

    poly_xyz = _dedup_poly_xyz(pts_a + list(reversed(pts_b)), min_dist=0.06)
    if _poly_signed_area_xz(poly_xyz) < 0.0:
        poly_xyz = list(reversed(poly_xyz))
    if len(poly_xyz) < 4 or not _polygon_is_simple_xz(poly_xyz):
        raise ValueError(f"Crossover apron '{apron_id}' produced degenerate/self-intersecting polygon!")

    markings: list[dict] = []
    if emit_markings and (s1 - s0) >= 6.0:
        # Dashed white lane-change line along edge_a side (slightly inside apron so zero overlap with solid lines)
        m_pts = [
            [_r3(_lerp(pa[0], pb[0], 0.12)), _r3(_lerp(pa[1], pb[1], 0.12)), _r3(_lerp(pa[2], pb[2], 0.12))]
            for pa, pb in zip(pts_a, pts_b)
        ]
        markings.append({
            "points_xyz": m_pts,
            "color": "white",
            "width_m": 0.16,
            "dashed": True,
            "dash_m": 3.0,
            "period_m": 6.0,
        })

    return {
        "id": apron_id,
        "material": material,
        "polygon_xyz": poly_xyz,
        "curb_arcs": [],
        "markings": markings,
    }


def build_parallel_apron_splice(
    apron_id: str,
    parent_edge: dict,
    apron_edge: dict,
    material: str = "yard_concrete",
    setback_m: float = 0.20,
    match_grade_dist_m: float = 22.0,
    entry_flare_m: float = 14.0,
    exit_flare_m: float = 14.0,
    emit_curbs: bool = False,
    sidewalk_w: float = 2.2,
    gravel: bool = True,
    s_in_clamp: tuple[float | None, float | None] = (None, None),
    s_out_clamp: tuple[float | None, float | None] = (None, None),
    extra_in_setback_m: float = 0.0,
    extra_out_setback_m: float = 0.0,
) -> tuple[list[dict], dict, dict]:
    """Trim BOTH entry & exit of a parallel bay/loop edge outside `parent_edge` and emit two smooth flared aprons.

    Preserves the middle bay geometry & elevation (e.g. FUEL_PAD_POS Y=3.08, Den Hung gate apex) while
    eliminating 100% of parallel overlap and vertical step at both entry & exit joins.
    """
    att_in = trim_branch_against_parent(
        apron_edge, parent_edge, "start",
        setback_m=setback_m, match_grade_dist_m=match_grade_dist_m, extra_mouth_setback_m=extra_in_setback_m,
    )
    att_out = trim_branch_against_parent(
        apron_edge, parent_edge, "end",
        setback_m=setback_m, match_grade_dist_m=match_grade_dist_m, extra_mouth_setback_m=extra_out_setback_m,
    )

    apron_in = build_bell_mouth_apron(
        f"{apron_id}_in", parent_edge, att_in,
        radius_m=entry_flare_m,
        span_back_m=entry_flare_m,
        span_fwd_m=max(4.0, entry_flare_m * 0.45),
        material=material,
        emit_curbs=emit_curbs,
        sidewalk_w=sidewalk_w,
        gravel=gravel,
        snap_parent_step_m=0.0,
        s_min_clamp=s_in_clamp[0],
        s_max_clamp=s_in_clamp[1],
        emit_yield_marking=True,
    )
    apron_out = build_bell_mouth_apron(
        f"{apron_id}_out", parent_edge, att_out,
        radius_m=exit_flare_m,
        span_back_m=max(4.0, exit_flare_m * 0.45),
        span_fwd_m=exit_flare_m,
        material=material,
        emit_curbs=emit_curbs,
        sidewalk_w=sidewalk_w,
        gravel=gravel,
        snap_parent_step_m=0.0,
        s_min_clamp=s_out_clamp[0],
        s_max_clamp=s_out_clamp[1],
        emit_yield_marking=True,
    )
    return [apron_in, apron_out], att_in, att_out


def audit_road_overlaps(
    edges: list[dict],
    junction_aprons: list[dict] | None = None,
    s_filter_fn: Callable[[float, float], bool] | None = None,
    step_m: float = 2.0,
    intrusion_tol_m: float = 0.35,
    max_grade_band_m: float = 3.0,
    max_allowed_step_m: float = 0.025,
) -> dict:
    """Audit all non-bridge road ribbons & junction_aprons for same-grade overlaps & vertical steps.

    - Samples every non-bridge edge at `step_m` (left -hw, center 0, right +hw) and checks against
      every other non-bridge edge's interior carriageway (|perp| < other_hw - intrusion_tol_m, |dy| < 3.0 m).
    - Recognizes intentional sequential end-to-end joins (shared endpoint within 0.25 m, aligned tangents)
      and verifies their vertical seam |dy| <= max_allowed_step_m!
    - Also verifies every junction_apron is simple CCW, clears every non-bridge edge interior, and
      matches touching road elevations within <= max_allowed_step_m!
    """
    non_bridge = [e for e in edges if not bool(e.get("bridge", False))]
    sampled: dict[str, tuple[dict, float, list[tuple[float, float, float, float, float, float, float, float, float, float]]]] = {}
    CELL = 28.0
    grid: dict[tuple[int, int], list[int]] = {}
    segs: list[tuple[str, float, tuple[float, float, float], tuple[float, float, float], bool, bool]] = []

    for e in non_bridge:
        pts = sample_edge_3d(e, step_m=step_m)
        if len(pts) < 2:
            continue
        hw = float(e["width_m"]) * 0.5
        eid = str(e["id"])
        sampled[eid] = (e, hw, pts)
        n_segs_e = len(pts) - 1
        for i in range(n_segs_e):
            a = (pts[i][0], pts[i][1], pts[i][2])
            b = (pts[i + 1][0], pts[i + 1][1], pts[i + 1][2])
            idx = len(segs)
            segs.append((eid, hw, a, b, i == 0, i == n_segs_e - 1))
            x0 = int(math.floor((min(a[0], b[0]) - hw - 1.0) / CELL))
            x1 = int(math.floor((max(a[0], b[0]) + hw + 1.0) / CELL))
            z0 = int(math.floor((min(a[2], b[2]) - hw - 1.0) / CELL))
            z1 = int(math.floor((max(a[2], b[2]) + hw + 1.0) / CELL))
            for cx in range(x0, x1 + 1):
                for cz in range(z0, z1 + 1):
                    grid.setdefault((cx, cz), []).append(idx)

    # Identify intentional sequential end-to-end butt-joint pairs (aligned tangents at shared endpoint)
    seq_joins: dict[tuple[str, str], list[tuple[float, float, float]]] = {}
    join_steps: list[dict] = []
    max_step_m = 0.0
    eids = list(sampled.keys())
    for i in range(len(eids)):
        ea = eids[i]
        _, _, pa = sampled[ea]
        ends_a = [(pa[0], (-pa[0][3], -pa[0][5])), (pa[-1], (pa[-1][3], pa[-1][5]))]
        for j in range(i + 1, len(eids)):
            eb = eids[j]
            _, _, pb = sampled[eb]
            ends_b = [(pb[0], (-pb[0][3], -pb[0][5])), (pb[-1], (pb[-1][3], pb[-1][5]))]
            for fa, ta in ends_a:
                for fb, tb in ends_b:
                    d_xz = math.hypot(fa[0] - fb[0], fa[2] - fb[2])
                    if d_xz <= 0.30:
                        if s_filter_fn is not None and not s_filter_fn(fa[0], fa[2]):
                            continue
                        # Outward end tangents of a smooth sequential join point opposite (dot < -0.75)
                        dot_t = ta[0] * tb[0] + ta[1] * tb[1]
                        if dot_t < -0.75:
                            dy = abs(fa[1] - fb[1])
                            max_step_m = max(max_step_m, dy)
                            join_steps.append({"a": ea, "b": eb, "kind": "sequential_edge", "dy_m": round(dy, 4)})
                            seq_joins.setdefault((ea, eb), []).append((fa[0], fa[1], fa[2]))
                            seq_joins.setdefault((eb, ea), []).append((fb[0], fb[1], fb[2]))

    overlaps: list[dict] = []
    for eid, (e, hw, pts) in sampled.items():
        for i, pt in enumerate(pts):
            px, py, pz, _, _, _, rx, rz, _, _ = pt
            if s_filter_fn is not None and not s_filter_fn(px, pz):
                continue
            for side_c in (-1.0, 0.0, 1.0):
                qx = px + rx * (side_c * hw)
                qz = pz + rz * (side_c * hw)
                cand = grid.get((int(math.floor(qx / CELL)), int(math.floor(qz / CELL))), ())
                by_oid: dict[str, tuple[float, float, float]] = {}
                for sidx in cand:
                    oid, ohw, a, b, _, _ = segs[sidx]
                    if oid == eid:
                        continue
                    # Skip exact shared sequential butt-joint seam slice
                    jpts = seq_joins.get((eid, oid))
                    if jpts and any(math.hypot(px - jp[0], pz - jp[2]) <= 0.55 for jp in jpts):
                        continue
                    abx, abz = b[0] - a[0], b[2] - a[2]
                    l2 = abx * abx + abz * abz
                    if l2 < 1e-9:
                        continue
                    t = ((qx - a[0]) * abx + (qz - a[2]) * abz) / l2
                    if t < 0.0 or t > 1.0:
                        continue
                    cx, cy, cz = a[0] + abx * t, a[1] + (b[1] - a[1]) * t, a[2] + abz * t
                    d = math.hypot(qx - cx, qz - cz)
                    if d < ohw - intrusion_tol_m and abs(py - cy) < max_grade_band_m:
                        if oid not in by_oid or d < by_oid[oid][0]:
                            by_oid[oid] = (d, py - cy, d - ohw)
                for oid, (d, dy, pen) in by_oid.items():
                    overlaps.append({
                        "edge_a": eid,
                        "edge_b": oid,
                        "pos_xz": [round(qx, 2), round(qz, 2)],
                        "dy_m": round(dy, 3),
                        "intrusion_m": round(-pen, 3),
                    })

    # Audit junction_aprons (polygon validity, zero interior road overlap, exact vertical touch)
    apron_issues: list[dict] = []
    for ap in junction_aprons or []:
        aid = str(ap.get("id", "apron"))
        poly = ap.get("polygon_xyz") or []
        if len(poly) < 3:
            apron_issues.append({"apron_id": aid, "issue": "fewer_than_3_vertices"})
            continue
        if s_filter_fn is not None and not s_filter_fn(float(poly[0][0]), float(poly[0][2])):
            continue
        area = _poly_signed_area_xz(poly)
        if area <= 0.5:
            apron_issues.append({"apron_id": aid, "issue": f"non_ccw_or_tiny_area({area:.2f})"})
        if not _polygon_is_simple_xz(poly):
            apron_issues.append({"apron_id": aid, "issue": "self_intersecting_polygon"})
        for p in poly:
            qx, qy, qz = float(p[0]), float(p[1]), float(p[2])
            cand = grid.get((int(math.floor(qx / CELL)), int(math.floor(qz / CELL))), ())
            for sidx in cand:
                oid, ohw, a, b, is_first_seg, is_last_seg = segs[sidx]
                abx, abz = b[0] - a[0], b[2] - a[2]
                l2 = abx * abx + abz * abz
                if l2 < 1e-9:
                    continue
                t = ((qx - a[0]) * abx + (qz - a[2]) * abz) / l2
                if t < 0.0 or t > 1.0:
                    continue
                cx, cy, cz = a[0] + abx * t, a[1] + (b[1] - a[1]) * t, a[2] + abz * t
                d = math.hypot(qx - cx, qz - cz)
                # Butt-joint mouth contact on a branch's start or end cap (within 0.12 m along tangent):
                seg_l = math.sqrt(l2)
                on_start_cap = is_first_seg and (t * seg_l <= 0.12)
                on_end_cap = is_last_seg and ((1.0 - t) * seg_l <= 0.12)
                if (on_start_cap or on_end_cap) and d <= ohw + 0.25 and abs(qy - cy) < max_grade_band_m:
                    dy = abs(qy - cy)
                    max_step_m = max(max_step_m, dy)
                    if dy > max_allowed_step_m:
                        apron_issues.append({
                            "apron_id": aid,
                            "edge": oid,
                            "issue": f"mouth_seam_step_{dy:.4f}m",
                            "pos": [round(qx, 2), round(qy, 3), round(qz, 2)],
                        })
                    continue
                # Touching road outer edge (|d - ohw| <= 0.25 m): verify vertical seam!
                if abs(d - ohw) <= 0.25 and abs(qy - cy) < max_grade_band_m:
                    dy = abs(qy - cy)
                    max_step_m = max(max_step_m, dy)
                    if dy > max_allowed_step_m:
                        apron_issues.append({
                            "apron_id": aid,
                            "edge": oid,
                            "issue": f"vertical_seam_step_{dy:.4f}m",
                            "pos": [round(qx, 2), round(qy, 3), round(qz, 2)],
                        })
                # Check apron vertex does not intrude into interior of any drivable road ribbon
                if d < ohw - 0.40 and abs(qy - cy) < max_grade_band_m:
                    apron_issues.append({
                        "apron_id": aid,
                        "edge": oid,
                        "issue": f"intrudes_road_interior_{ohw - d:.2f}m",
                        "pos": [round(qx, 2), round(qy, 3), round(qz, 2)],
                    })

    return {
        "overlap_count": len(overlaps),
        "overlaps": overlaps,
        "max_step_m": round(max_step_m, 4),
        "join_steps": join_steps,
        "apron_issue_count": len(apron_issues),
        "apron_issues": apron_issues,
    }
