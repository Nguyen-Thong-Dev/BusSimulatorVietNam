#!/usr/bin/env python3
"""Seamless v2 map geometry ([MAP_SEAM]) and v0.2.27 3D OBB spatial zero-clip/zero-float
([REV67_ZERO_FLOAT_CLIP]) checks."""

import math
import os
import sys

VALID_APRON_MATERIALS = {"asphalt", "concrete", "yard_concrete"}


def _seam_catmull3(p0, p1, p2, p3, t: float):
    t2 = t * t
    t3 = t2 * t
    return (
        0.5 * ((2.0 * p1[0]) + (-p0[0] + p2[0]) * t + (2.0 * p0[0] - 5.0 * p1[0] + 4.0 * p2[0] - p3[0]) * t2 + (-p0[0] + 3.0 * p1[0] - 3.0 * p2[0] + p3[0]) * t3),
        0.5 * ((2.0 * p1[1]) + (-p0[1] + p2[1]) * t + (2.0 * p0[1] - 5.0 * p1[1] + 4.0 * p2[1] - p3[1]) * t2 + (-p0[1] + 3.0 * p1[1] - 3.0 * p2[1] + p3[1]) * t3),
        0.5 * ((2.0 * p1[2]) + (-p0[2] + p2[2]) * t + (2.0 * p0[2] - 5.0 * p1[2] + 4.0 * p2[2] - p3[2]) * t2 + (-p0[2] + 3.0 * p1[2] - 3.0 * p2[2] + p3[2]) * t3),
    )


def _seam_catmull3_tan(p0, p1, p2, p3, t: float):
    t2 = t * t
    return (
        0.5 * ((-p0[0] + p2[0]) + (4.0 * p0[0] - 10.0 * p1[0] + 8.0 * p2[0] - 2.0 * p3[0]) * t + (-3.0 * p0[0] + 9.0 * p1[0] - 9.0 * p2[0] + 3.0 * p3[0]) * t2),
        0.5 * ((-p0[1] + p2[1]) + (4.0 * p0[1] - 10.0 * p1[1] + 8.0 * p2[1] - 2.0 * p3[1]) * t + (-3.0 * p0[1] + 9.0 * p1[1] - 9.0 * p2[1] + 3.0 * p3[1]) * t2),
        0.5 * ((-p0[2] + p2[2]) + (4.0 * p0[2] - 10.0 * p1[2] + 8.0 * p2[2] - 2.0 * p3[2]) * t + (-3.0 * p0[2] + 9.0 * p1[2] - 9.0 * p2[2] + 3.0 * p3[2]) * t2),
    )


def _seam_sample_edge_3d(edge: dict, step_m: float = 3.0) -> list:
    """Sample a road edge along RoadGraph.gd Catmull-Rom (LUT_SUBSTEPS=6) into (x,y,z,tx,tz,rx,rz,hw) tuples."""
    raw_cps = edge.get("control_points") or []
    def_w = max(float(edge.get("width_m", 16.0)), 4.0)
    cp_pos = []
    cp_w = []
    for cp in raw_cps:
        if isinstance(cp, (list, tuple)) and len(cp) >= 3:
            cp_pos.append((float(cp[0]), float(cp[1]), float(cp[2])))
            cp_w.append(float(cp[4]) if len(cp) >= 5 else def_w)
    if len(cp_pos) < 2:
        return []

    substeps = 6
    ls = []
    lpos = []
    lfwd = []
    lw = []
    acc_s = 0.0
    prev_p = cp_pos[0]
    seg_cnt = len(cp_pos) - 1
    for seg in range(seg_cnt):
        p0 = cp_pos[max(seg - 1, 0)]
        p1 = cp_pos[seg]
        p2 = cp_pos[min(seg + 1, len(cp_pos) - 1)]
        p3 = cp_pos[min(seg + 2, len(cp_pos) - 1)]
        n_sub = substeps if seg < seg_cnt - 1 else (substeps + 1)
        for sub in range(n_sub):
            t = sub / float(substeps)
            pt = _seam_catmull3(p0, p1, p2, p3, t)
            tv = _seam_catmull3_tan(p0, p1, p2, p3, t)
            tlen = math.sqrt(tv[0] * tv[0] + tv[1] * tv[1] + tv[2] * tv[2])
            if tlen < 1e-6:
                tv = (p2[0] - p1[0], p2[1] - p1[1], p2[2] - p1[2])
                tlen = math.sqrt(tv[0] * tv[0] + tv[1] * tv[1] + tv[2] * tv[2])
            fwd = (tv[0] / tlen, tv[1] / tlen, tv[2] / tlen) if tlen > 1e-8 else (0.0, 0.0, -1.0)
            if lpos:
                acc_s += math.sqrt((pt[0] - prev_p[0]) ** 2 + (pt[1] - prev_p[1]) ** 2 + (pt[2] - prev_p[2]) ** 2)
            prev_p = pt
            ls.append(acc_s)
            lpos.append(pt)
            lfwd.append(fwd)
            lw.append(cp_w[seg] + (cp_w[seg + 1] - cp_w[seg]) * t)

    if acc_s < 1e-4 or len(ls) < 2:
        return []
    n_seg = max(1, int(math.ceil(acc_s / max(step_m, 0.5))))
    out = []
    lo_hint = 0
    last_idx = len(ls) - 2
    for k in range(n_seg + 1):
        sq = acc_s * (k / float(n_seg))
        while lo_hint < last_idx and ls[lo_hint + 1] < sq:
            lo_hint += 1
        ds = max(ls[lo_hint + 1] - ls[lo_hint], 1e-6)
        t = max(0.0, min(1.0, (sq - ls[lo_hint]) / ds))
        a, b = lpos[lo_hint], lpos[lo_hint + 1]
        fa, fb = lfwd[lo_hint], lfwd[lo_hint + 1]
        fx = fa[0] + (fb[0] - fa[0]) * t
        fz = fa[2] + (fb[2] - fa[2]) * t
        fl = math.hypot(fx, fz)
        tx, tz = (fx / fl, fz / fl) if fl > 1e-8 else (0.0, -1.0)
        rx, rz = (-tz, tx)
        w = lw[lo_hint] + (lw[lo_hint + 1] - lw[lo_hint]) * t
        out.append((
            a[0] + (b[0] - a[0]) * t,
            a[1] + (b[1] - a[1]) * t,
            a[2] + (b[2] - a[2]) * t,
            tx, tz, rx, rz, w * 0.5,
        ))
    return out


def _seam_poly_area_and_simple(poly: list) -> tuple:
    n = len(poly)
    area = 0.0
    for i in range(n):
        ax, az = poly[i][0], poly[i][2]
        bx, bz = poly[(i + 1) % n][0], poly[(i + 1) % n][2]
        area += ax * bz - bx * az
    area *= 0.5

    def _orient(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

    pts2 = [(p[0], p[2]) for p in poly]
    for i in range(n):
        a, b = pts2[i], pts2[(i + 1) % n]
        for j in range(i + 2, n):
            if i == 0 and j == n - 1:
                continue
            c, d = pts2[j], pts2[(j + 1) % n]
            if (_orient(a, b, c) * _orient(a, b, d) < -1e-6) and (_orient(c, d, a) * _orient(c, d, b) < -1e-6):
                return area, False
    return area, True


def _check_seamless_v2_geometry(sd: dict, rel: str, errors: list) -> None:
    """Enforce v0.2.4 permanent seamless map geometry invariants (pure Python stdlib)."""
    raw_aprons = sd.get("junction_aprons")
    valid_aprons = []
    if raw_aprons is not None and not isinstance(raw_aprons, list):
        errors.append(f"[MAP_SEAM] Sector {rel} junction_aprons must be a JSON array.")
    else:
        for idx, ap in enumerate(raw_aprons or []):
            if not isinstance(ap, dict):
                errors.append(f"[MAP_SEAM] Sector {rel} junction_aprons[{idx}] must be an object.")
                continue
            aid = str(ap.get("id") or "").strip()
            if not aid:
                errors.append(f"[MAP_SEAM] Sector {rel} junction_aprons[{idx}] missing non-empty 'id'.")
                aid = f"apron_{idx}"
            mat = str(ap.get("material") or "").strip().lower()
            if mat not in VALID_APRON_MATERIALS:
                errors.append(
                    f"[MAP_SEAM] Junction apron '{aid}' in {rel} has invalid material '{mat}' "
                    f"(expected one of {sorted(VALID_APRON_MATERIALS)})."
                )
            poly_raw = ap.get("polygon_xyz")
            poly = []
            poly_ok = isinstance(poly_raw, list) and len(poly_raw) >= 3
            if poly_ok:
                for pt in poly_raw:
                    if (
                        isinstance(pt, (list, tuple))
                        and len(pt) == 3
                        and all(
                            isinstance(c, (int, float))
                            and not isinstance(c, bool)
                            and math.isfinite(float(c))
                            for c in pt
                        )
                    ):
                        poly.append((float(pt[0]), float(pt[1]), float(pt[2])))
                    else:
                        poly_ok = False
                        break
            if not poly_ok:
                errors.append(f"[MAP_SEAM] Junction apron '{aid}' in {rel} requires polygon_xyz with >= 3 [x,y,z] points.")
                continue
            area, is_simple = _seam_poly_area_and_simple(poly)
            if area <= 0.5:
                errors.append(f"[MAP_SEAM] Junction apron '{aid}' in {rel} has non-CCW or tiny area ({area:.2f} m^2).")
            if not is_simple:
                errors.append(f"[MAP_SEAM] Junction apron '{aid}' in {rel} has self-intersecting polygon_xyz.")
            valid_aprons.append((aid, poly))

    raw_lots = sd.get("paved_lots")
    if raw_lots is not None and not isinstance(raw_lots, list):
        errors.append(f"[MAP_SEAM] Sector {rel} paved_lots must be a JSON array.")
    else:
        for idx, lot in enumerate(raw_lots or []):
            if not isinstance(lot, dict):
                errors.append(f"[MAP_SEAM] Sector {rel} paved_lots[{idx}] must be an object.")
                continue
            lid = str(lot.get("id") or f"lot_{idx}")
            ft = lot.get("flat_terrace")
            if not isinstance(ft, bool):
                errors.append(f"[MAP_SEAM] Paved lot '{lid}' in {rel} missing explicit boolean 'flat_terrace'.")
            elif ft is True and lot.get("skirt_m") is not None:
                sk = lot.get("skirt_m")
                if not isinstance(sk, (int, float)) or isinstance(sk, bool) or float(sk) < 0.8:
                    errors.append(
                        f"[MAP_SEAM] Flat-terrace paved lot '{lid}' in {rel} has skirt_m={sk!r} (< 0.8 m)."
                    )

    rg = sd.get("road_graph")
    edges = (rg.get("edges") if isinstance(rg, dict) else None) or []
    if not isinstance(edges, list) or not edges:
        return

    cell = 28.0
    grid = {}
    segs = []
    sampled = {}
    for idx, e in enumerate(edges):
        if not isinstance(e, dict):
            continue
        eid = str(e.get("id") or f"edge_{idx}")
        pts = _seam_sample_edge_3d(e, step_m=3.0)
        if len(pts) < 2:
            continue
        is_br = bool(e.get("bridge", False))
        hw = max(float(e.get("width_m", 16.0)), 4.0) * 0.5
        sampled[eid] = (is_br, hw, pts)
        n_s = len(pts) - 1
        for i in range(n_s):
            a = (pts[i][0], pts[i][1], pts[i][2])
            b = (pts[i + 1][0], pts[i + 1][1], pts[i + 1][2])
            sidx = len(segs)
            segs.append((eid, hw, is_br, a, b, i == 0, i == n_s - 1))
            x0 = int(math.floor((min(a[0], b[0]) - hw - 1.0) / cell))
            x1 = int(math.floor((max(a[0], b[0]) + hw + 1.0) / cell))
            z0 = int(math.floor((min(a[2], b[2]) - hw - 1.0) / cell))
            z1 = int(math.floor((max(a[2], b[2]) + hw + 1.0) / cell))
            for cx in range(x0, x1 + 1):
                for cz in range(z0, z1 + 1):
                    grid.setdefault((cx, cz), []).append(sidx)

    seq_joins = {}
    eids = list(sampled.keys())
    for i in range(len(eids)):
        ea = eids[i]
        _, _, pa = sampled[ea]
        ends_a = [(pa[0], (-pa[0][3], -pa[0][4])), (pa[-1], (pa[-1][3], pa[-1][4]))]
        for j in range(i + 1, len(eids)):
            eb = eids[j]
            _, _, pb = sampled[eb]
            ends_b = [(pb[0], (-pb[0][3], -pb[0][4])), (pb[-1], (pb[-1][3], pb[-1][4]))]
            for fa, ta in ends_a:
                for fb, tb in ends_b:
                    if math.hypot(fa[0] - fb[0], fa[2] - fb[2]) <= 0.30:
                        if ta[0] * tb[0] + ta[1] * tb[1] < -0.75:
                            dy_j = abs(fa[1] - fb[1])
                            if dy_j > 0.025:
                                errors.append(
                                    f"[MAP_SEAM] Sequential road join '{ea}' <-> '{eb}' in {rel} "
                                    f"has vertical step {dy_j:.4f} m (> 0.025 m)."
                                )
                            seq_joins.setdefault((ea, eb), []).append((fa[0], fa[2]))
                            seq_joins.setdefault((eb, ea), []).append((fb[0], fb[2]))

    overlap_pairs = {}
    for eid, (ebr, hw, pts) in sampled.items():
        for px, py, pz, _, _, rx, rz, phw in pts:
            for side_c in (-1.0, 0.0, 1.0):
                qx = px + rx * (side_c * phw)
                qz = pz + rz * (side_c * phw)
                cand = grid.get((int(math.floor(qx / cell)), int(math.floor(qz / cell))), ())
                for sidx in cand:
                    oid, ohw, obr, a, b, _, _ = segs[sidx]
                    if oid == eid:
                        continue
                    jpts = seq_joins.get((eid, oid))
                    if jpts and any(math.hypot(px - jp[0], pz - jp[1]) <= 0.55 for jp in jpts):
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
                    grade_band = 1.5 if (ebr or obr) else 1.8
                    if d < ohw - 0.35 and abs(py - cy) < grade_band:
                        pair_key = (eid, oid) if eid < oid else (oid, eid)
                        pen = ohw - d
                        if pair_key not in overlap_pairs or pen > overlap_pairs[pair_key][0]:
                            overlap_pairs[pair_key] = (pen, abs(py - cy), qx, qz)

    for (ea, eb), (pen, dy_o, ox, oz) in sorted(overlap_pairs.items())[:10]:
        errors.append(
            f"[MAP_SEAM] Same-grade road ribbon overlap '{ea}' <-> '{eb}' in {rel} "
            f"(intrusion={pen:.2f} m, dy={dy_o:.3f} m at xz=[{ox:.1f}, {oz:.1f}])."
        )
    if len(overlap_pairs) > 10:
        errors.append(
            f"[MAP_SEAM] Additional {len(overlap_pairs) - 10} overlapping road edge pair(s) in {rel}."
        )

    reported_apron_errs = 0
    for aid, poly in valid_aprons:
        apron_step_hit = {}
        apron_intrude_hit = set()
        for qx, qy, qz in poly:
            cand = grid.get((int(math.floor(qx / cell)), int(math.floor(qz / cell))), ())
            for sidx in cand:
                oid, ohw, obr, a, b, fseg, lseg = segs[sidx]
                abx, abz = b[0] - a[0], b[2] - a[2]
                l2 = abx * abx + abz * abz
                if l2 < 1e-9:
                    continue
                t = ((qx - a[0]) * abx + (qz - a[2]) * abz) / l2
                if t < 0.0 or t > 1.0:
                    continue
                cx, cy, cz = a[0] + abx * t, a[1] + (b[1] - a[1]) * t, a[2] + abz * t
                d = math.hypot(qx - cx, qz - cz)
                dy = abs(qy - cy)
                if dy >= 1.0:
                    continue
                seg_l = math.sqrt(l2)
                on_cap = (fseg and t * seg_l <= 0.12) or (lseg and (1.0 - t) * seg_l <= 0.12)
                if d <= ohw + 0.35:
                    if dy > 0.025 and dy > apron_step_hit.get(oid, 0.0):
                        apron_step_hit[oid] = dy
                    if not on_cap and not obr and d < ohw - 0.40:
                        apron_intrude_hit.add((oid, round(ohw - d, 2)))
        for oid, max_dy in sorted(apron_step_hit.items()):
            reported_apron_errs += 1
            if reported_apron_errs <= 15:
                errors.append(
                    f"[MAP_SEAM] Junction apron '{aid}' has vertical boundary step {max_dy:.4f} m "
                    f"(> 0.025 m) against road edge '{oid}' in {rel}."
                )
        for oid, pen in sorted(apron_intrude_hit):
            reported_apron_errs += 1
            if reported_apron_errs <= 15:
                errors.append(
                    f"[MAP_SEAM] Junction apron '{aid}' intrudes {pen:.2f} m into road edge '{oid}' interior in {rel}."
                )


def _check_rev67_zero_float_clip(sd: dict, rel: str, repo_root: str, errors: list) -> dict:
    """Enforce v0.2.27 [REV67_ZERO_FLOAT_CLIP] 3D OBB spatial zero-clip & zero-float gate on verified sectors."""
    if sd.get("v0227_spatial_verified") is not True:
        return {}
    mp_dir = os.path.join(repo_root, "tools", "map_pipeline")
    if mp_dir not in sys.path:
        sys.path.insert(0, mp_dir)
    try:
        from corridor_kit.spatial_solver import audit_sector_spatial
    except Exception as exc:
        errors.append(f"[REV67_ZERO_FLOAT_CLIP] Could not import corridor_kit.spatial_solver: {exc}")
        return {}
    rep = audit_sector_spatial(sd, repo_root)
    cnts = rep.get("counts", {})
    strict_keys = (
        ("billboard_vs_building", "billboard/sign-vs-building clip(s)"),
        ("wire_vs_billboard", "overhead-wire-vs-billboard clip(s)"),
        ("prop_vs_building", "street-prop-vs-building clip(s)"),
        ("building_vs_building", "non-exempt building-vs-building overlap(s)"),
        ("foliage_vs_building", "foliage-vs-building penetration(s)"),
        ("rooftop_misaligned", "misaligned/floating rooftop prop(s)"),
        ("reeds_off_waterline", "off-waterline river reed clump(s)"),
        ("belt23_floating", "floating Belt 2-3 cluster(s)"),
        ("vehicles_floating", "floating parked vehicle(s)"),
    )
    for k, desc in strict_keys:
        v = int(cnts.get(k, 0))
        if v > 0:
            sample = (rep.get("issues", {}).get(k) or [{}])[0]
            errors.append(
                f"[REV67_ZERO_FLOAT_CLIP] Sector {rel} has {v} {desc} (sample={sample})."
            )
    return cnts
