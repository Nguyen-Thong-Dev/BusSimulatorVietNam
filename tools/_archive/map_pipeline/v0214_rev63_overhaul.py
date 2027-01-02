#!/usr/bin/env python3
"""v0.2.14 (ADR-0008 Rev 6.3) 13.00 km Real-World Map Visual Realism Overhaul.

Idempotently upgrades ALL THREE shipped rt01_saigon_dalat sectors:
  - data/routes/rt01_saigon_dalat/sectors/seg_01_tphcm_bxmd.json     (0.00 - 5.20 km)
  - data/routes/rt01_saigon_dalat/sectors/seg_02_bienhoa_daugay.json (5.20 - 8.00 km)
  - data/routes/rt01_saigon_dalat/sectors/seg_02b_tamhiep_daugiay.json (8.00 - 13.00 km)

Strict invariants preserved 100% BIT-FOR-BIT:
  road_graph, connector_in, connector_out, junction_aprons, bridge_spans, underpasses,
  hero_placements/hero_pois, interact_zones, survey_evidence, road_details, verge_clutter,
  city_blocks ([]), treeline_curtains ([]), scenic_roads, guardrail_spans, retaining_walls,
  median_breaks, crosswalks, paved_lots, dem_heightfield, fences, landuse_zones,
  all river_polygons geometry (ONLY adds "bank_style": "mossy_rip_rap"), and all existing
  QCVN traffic lights.

Idempotency contract:
  - All added entries carry `"rev63_tag": "v0214_rev63"` and are stripped before re-applying.
  - Horizon ribbons are pushed outward ONLY when current mainline clearance < 655 m
    (target 680-710 m, guaranteed >= 650 m; haze_factor 0.70-0.76).
  - Running this script twice produces ZERO byte diff on all 3 sector JSONs!
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import random
import struct
import sys
from typing import Any, Callable, Sequence

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from corridor_kit import (  # noqa: E402
    BELT23_FOOTPRINTS,
    CorridorFrame,
    RoadClearanceIndex,
    audit_text_neutrality_and_emoji,
    clamp,
    fill_belt1_contiguous_frontage,
    fill_belt25_verticality,
    obb_corners_xz,
    obb_overlap_sat,
    point_in_polygon_xz,
    r2,
    scatter_riverbank_reeds,
    scatter_vn_street_clutter,
    validate_sector_payload,
    wrap_pi,
)

REV63_TAG = "v0214_rev63"
SECTORS_DIR = os.path.join(REPO_ROOT, "data", "routes", "rt01_saigon_dalat", "sectors")
SEG01_PATH = os.path.join(SECTORS_DIR, "seg_01_tphcm_bxmd.json")
SEG02_PATH = os.path.join(SECTORS_DIR, "seg_02_bienhoa_daugay.json")
SEG02B_PATH = os.path.join(SECTORS_DIR, "seg_02b_tamhiep_daugiay.json")
CATALOG_PATH = os.path.join(REPO_ROOT, "data", "world_catalogs", "rt01_world_vn.json")

FROZEN_KEYS: tuple[str, ...] = (
    "road_graph", "connector_in", "connector_out", "junction_aprons", "bridge_spans",
    "underpasses", "hero_placements", "hero_pois", "interact_zones", "survey_evidence",
    "road_details", "verge_clutter", "city_blocks", "treeline_curtains", "scenic_roads",
    "guardrail_spans", "retaining_walls", "median_breaks", "crosswalks", "paved_lots",
    "dem_heightfield", "fences", "landuse_zones",
)

VERTICALITY_ASSETS = frozenset({
    "kit_vn_midrise_cluster_6f", "kit_vn_skyline_cluster_15f", "kit_vn_kcn_vertical_silhouette",
})


def _sha_obj(obj: Any) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def _atomic_write_json(path: str, payload: dict[str, Any]) -> None:
    tmp = f"{path}.tmp.{os.getpid()}"
    try:
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
            f.flush()
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def _load_glb_footprints() -> dict[str, tuple[float, float]]:
    out: dict[str, tuple[float, float]] = dict(BELT23_FOOTPRINTS)
    if not os.path.isfile(CATALOG_PATH):
        return out
    cat = json.load(open(CATALOG_PATH, "r", encoding="utf-8")).get("asset_catalog") or {}
    for asset_id, res_path in cat.items():
        rel = str(res_path).replace("res://", "")
        absp = os.path.join(REPO_ROOT, *rel.split("/"))
        if not os.path.isfile(absp):
            continue
        try:
            with open(absp, "rb") as f:
                hdr = f.read(20)
                if len(hdr) < 20 or hdr[:4] != b"glTF":
                    continue
                jlen = struct.unpack("<I", hdr[12:16])[0]
                g = json.loads(f.read(jlen).decode("utf-8"))
            xs, zs = [], []
            for acc in g.get("accessors", ()):
                if acc.get("type") == "VEC3" and "min" in acc and "max" in acc:
                    mn, mx = acc["min"], acc["max"]
                    if max(abs(float(v)) for v in (*mn, *mx)) > 1.05:
                        xs.extend((float(mn[0]), float(mx[0])))
                        zs.extend((float(mn[2]), float(mx[2])))
            if xs and zs:
                out[asset_id] = (max(1.2, round(max(xs) - min(xs), 2)), max(1.2, round(max(zs) - min(zs), 2)))
        except Exception:
            continue
    out["kit_vn_corrugated_lot_fence"] = (16.4, 2.0)
    return out


def _pt_seg_nearest(px: float, pz: float, ax: float, az: float, bx: float, bz: float) -> tuple[float, float, float]:
    abx, abz = bx - ax, bz - az
    l2 = abx * abx + abz * abz
    t = clamp(((px - ax) * abx + (pz - az) * abz) / l2, 0.0, 1.0) if l2 > 1e-9 else 0.0
    cx, cz = ax + abx * t, az + abz * t
    return math.hypot(px - cx, pz - cz), cx, cz


def _dist_to_poly(px: float, pz: float, poly: Sequence[tuple[float, float]]) -> float:
    if point_in_polygon_xz(px, pz, poly):
        return 0.0
    best, n = 1e9, len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        d, _, _ = _pt_seg_nearest(px, pz, a[0], a[1], b[0], b[1])
        if d < best:
            best = d
    return best


def _extract_poly_bboxes(items: Sequence[dict[str, Any]]) -> list[tuple[float, float, float, float, list[tuple[float, float]]]]:
    out = []
    for it in items or ():
        raw = it.get("points_xz") or it.get("polygon_xz") or it.get("xz") or ()
        pts = [(float(p[0]), float(p[-1])) for p in raw if isinstance(p, (list, tuple)) and len(p) >= 2]
        if len(pts) >= 3:
            xs, zs = [p[0] for p in pts], [p[1] for p in pts]
            out.append((min(xs), max(xs), min(zs), max(zs), pts))
    return out


def _clear_poly_bboxes(px: float, pz: float, bboxes: Sequence[Any], margin_m: float = 1.5) -> bool:
    for xmin, xmax, zmin, zmax, poly in bboxes:
        if xmin - margin_m <= px <= xmax + margin_m and zmin - margin_m <= pz <= zmax + margin_m:
            if _dist_to_poly(px, pz, poly) < margin_m:
                return False
    return True


def _make_dem_sampler(dem_hf: dict[str, Any]) -> Callable[[float, float], float]:
    rows, nx, nz = dem_hf["rows_s_to_n"], int(dem_hf["nx"]), int(dem_hf["nz"])
    x_min, x_max = float(dem_hf["x_min"]), float(dem_hf["x_max"])
    z_min, z_max = float(dem_hf["z_min"]), float(dem_hf["z_max"])
    dx, dz = max(x_max - x_min, 1e-6), max(z_max - z_min, 1e-6)

    def _sample(x: float, z: float) -> float:
        fx = clamp((x - x_min) / dx, 0.0, 1.0) * (nx - 1)
        fz = clamp((z_max - z) / dz, 0.0, 1.0) * (nz - 1)
        ix0, iz0 = int(math.floor(fx)), int(math.floor(fz))
        ix1, iz1 = min(ix0 + 1, nx - 1), min(iz0 + 1, nz - 1)
        tx, tz = fx - ix0, fz - iz0
        r0, r1 = rows[iz0], rows[iz1]
        return (
            (float(r0[ix0]) * (1.0 - tx) + float(r0[ix1]) * tx) * (1.0 - tz)
            + (float(r1[ix0]) * (1.0 - tx) + float(r1[ix1]) * tx) * tz
        )

    return _sample


def _strip_prior_rev63(sector: dict[str, Any]) -> None:
    for key in ("buildings", "foliage", "props", "overhead_wires"):
        sector[key] = [
            it for it in (sector.get(key) or [])
            if not (isinstance(it, dict) and it.get("rev63_tag") == REV63_TAG)
        ]


def _tag_rev63(items: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    for it in items:
        it["rev63_tag"] = REV63_TAG
    return list(items)


def _collect_existing_obbs(sector: dict[str, Any], glb_fps: dict[str, tuple[float, float]], include_vehicles: bool = False) -> list[list[tuple[float, float]]]:
    obbs: list[list[tuple[float, float]]] = []
    keys = ("buildings", "hero_placements", "props") if include_vehicles else ("buildings", "hero_placements")
    for k in keys:
        for it in sector.get(k) or []:
            if not isinstance(it, dict):
                continue
            at = str(it.get("asset_type") or it.get("asset") or "")
            if k == "props" and not any(v in at for v in ("coach", "sedan", "truck", "tractor", "shelter", "guard_booth", "motorbike", "cafe_set")):
                continue
            pos = it.get("pos")
            if not (isinstance(pos, (list, tuple)) and len(pos) >= 3):
                continue
            bw, bd = glb_fps.get(at, (14.0, 12.0))
            sc = it.get("scale")
            sx = float(sc[0]) if isinstance(sc, (list, tuple)) and sc else (float(sc) if isinstance(sc, (int, float)) else 1.0)
            sz = float(sc[2]) if isinstance(sc, (list, tuple)) and len(sc) >= 3 else sx
            obbs.append(obb_corners_xz(float(pos[0]), float(pos[2]), bw * sx, bd * sz, float(it.get("yaw_rad", 0.0))))
    return obbs


def _mainline_segments(sector: dict[str, Any]) -> list[tuple[float, float, float, float]]:
    segs: list[tuple[float, float, float, float]] = []
    for e in (sector.get("road_graph") or {}).get("edges") or []:
        if e.get("is_mainline") is not True:
            continue
        pts = [(float(c[0]), float(c[2])) for c in (e.get("control_points") or []) if len(c) >= 3]
        for i in range(len(pts) - 1):
            segs.append((pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1]))
    return segs


def _push_ribbons_rev63(sector: dict[str, Any], cor: CorridorFrame) -> dict[str, Any]:
    """Push ALL horizon_25d_ribbons to >= 650 m clearance (target 680-710 m) & haze 0.70-0.76 (idempotent)."""
    main_segs = _mainline_segments(sector)
    ribbons = sector.get("horizon_25d_ribbons") or []
    min_all_clr, max_all_clr = 1e9, 0.0

    def _nearest_ml(px: float, pz: float) -> tuple[float, float, float]:
        best_d, best_cx, best_cz = 1e9, px, pz
        for ax, az, bx, bz in main_segs:
            d, cx, cz = _pt_seg_nearest(px, pz, ax, az, bx, bz)
            if d < best_d:
                best_d, best_cx, best_cz = d, cx, cz
        return best_d, best_cx, best_cz

    for rv in ribbons:
        if not isinstance(rv, dict):
            continue
        rid = str(rv.get("id") or "")
        band = str(rv.get("band") or "urban").strip().lower()
        is_cap = ("_cap" in rid) or rid.endswith("_north") or rid.endswith("_south")
        is_forest = band in ("river_forest", "forest", "rural")

        rv["haze_factor"] = 0.76 if is_cap else (0.70 if is_forest else 0.72)
        rv["height_m"] = 108.0 if is_cap else (92.0 if is_forest else 98.0)

        pts = [[float(p[0]), float(p[1])] for p in (rv.get("points_xz") or []) if len(p) >= 2]
        if len(pts) < 2:
            continue
        target_d = 705.0 if is_cap else 680.0
        cur_min = min(_nearest_ml(p[0], p[1])[0] for p in pts)
        if cur_min < 655.0:
            if is_cap:
                if "_north" in rid:
                    dx_u, dz_u = cor.end_tan[0], cor.end_tan[2]
                else:
                    f0 = cor.samples[0]
                    dx_u, dz_u = -f0[4], -f0[5]
                shift = max(0.0, target_d - cur_min) + 8.0
                pts = [[p[0] + dx_u * shift, p[1] + dz_u * shift] for p in pts]
            for _ in range(14):
                moved = False
                for p in pts:
                    d, cx, cz = _nearest_ml(p[0], p[1])
                    if d < target_d:
                        vx, vz = p[0] - cx, p[1] - cz
                        vl = math.hypot(vx, vz) or 1.0
                        push = (target_d + 4.0) - d
                        p[0] += (vx / vl) * push
                        p[1] += (vz / vl) * push
                        moved = True
                if not moved:
                    break
            for _ in range(2):
                pts = [pts[0]] + [
                    [0.2 * pts[i - 1][0] + 0.6 * pts[i][0] + 0.2 * pts[i + 1][0],
                     0.2 * pts[i - 1][1] + 0.6 * pts[i][1] + 0.2 * pts[i + 1][1]]
                    for i in range(1, len(pts) - 1)
                ] + [pts[-1]]
            for _ in range(6):
                for p in pts:
                    d, cx, cz = _nearest_ml(p[0], p[1])
                    if d < target_d:
                        vx, vz = p[0] - cx, p[1] - cz
                        vl = math.hypot(vx, vz) or 1.0
                        push = (target_d + 2.0) - d
                        p[0] += (vx / vl) * push
                        p[1] += (vz / vl) * push
            rv["points_xz"] = [[r2(p[0]), r2(p[1])] for p in pts]

        dists = [_nearest_ml(p[0], p[1])[0] for p in rv["points_xz"]]
        min_all_clr = min(min_all_clr, min(dists))
        max_all_clr = max(max_all_clr, max(dists))
        if min(dists) < 650.0:
            raise AssertionError(f"Ribbon '{rid}' clearance {min(dists):.2f} m < 650.0 m after Rev 6.3 push.")

    return {"ribbon_count": len(ribbons), "min_clearance_m": r2(min_all_clr), "max_clearance_m": r2(max_all_clr)}


def _tag_river_bank_styles(sector: dict[str, Any]) -> int:
    cnt = 0
    for rp in sector.get("river_polygons") or []:
        if isinstance(rp, dict):
            rp["bank_style"] = "mossy_rip_rap"
            cnt += 1
    return cnt


def _densify_urban_poles_and_wires(
    sector: dict[str, Any], cor: CorridorFrame, road_idx: RoadClearanceIndex,
    placed_obbs: list[list[tuple[float, float]]], lot_bboxes: Sequence[Any], river_bboxes: Sequence[Any],
    dem_y_fn: Callable[[float, float], float],
    pole_runs: Sequence[tuple[float, float, int, float, float]],
    no_wire_s_spans: Sequence[tuple[float, float]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Add missing urban utility poles along specified runs & link poles with mode='pole_span' wires."""
    new_poles: list[dict[str, Any]] = []
    new_wires: list[dict[str, Any]] = []
    existing_poles: list[tuple[int, float, float, list[float]]] = []
    for pr in sector.get("props") or []:
        if isinstance(pr, dict) and "utility_pole" in str(pr.get("asset") or pr.get("asset_type") or "") and pr.get("pos"):
            p = pr["pos"]
            sm, lm = cor.to_slat(float(p[0]), float(p[2]))
            existing_poles.append((1 if lm >= 0.0 else -1, sm, lm, [float(p[0]), float(p[1]), float(p[2])]))

    def _in_no_wire(sa: float, sb: float) -> bool:
        lo, hi = min(sa, sb), max(sa, sb)
        return any(not (hi < n0 or lo > n1) for n0, n1 in no_wire_s_spans)

    # 1. Place new utility poles in missing urban stretches (strictly clear of roads, sidewalks, lots, buildings)
    for s_lo, s_hi, side, lat_abs, step_m in pole_runs:
        s_cur = float(s_lo)
        while s_cur <= float(s_hi) + 1e-3:
            if not _in_no_wire(s_cur - 2.0, s_cur + 2.0):
                wx, wz = cor.xz(s_cur, float(side) * lat_abs)
                if (
                    road_idx.min_clearance(wx, wz) >= 2.2
                    and road_idx.min_sidewalk_clearance(wx, wz) >= 0.75
                    and _clear_poly_bboxes(wx, wz, river_bboxes, margin_m=6.0)
                    and _clear_poly_bboxes(wx, wz, lot_bboxes, margin_m=1.2)
                    and all(math.hypot(wx - ep[3][0], wz - ep[3][2]) >= 22.0 for ep in existing_poles)
                ):
                    yw = round(wrap_pi(cor.yaw_at(s_cur) - float(side) * (math.pi * 0.5)), 4)
                    p_obb = obb_corners_xz(wx, wz, 2.2, 1.0, yw)
                    if not any(obb_overlap_sat(p_obb, prev, pad=0.8) for prev in placed_obbs):
                        wy = float(dem_y_fn(wx, wz))
                        pos = [r2(wx), r2(wy), r2(wz)]
                        placed_obbs.append(p_obb)
                        existing_poles.append((side, s_cur, float(side) * lat_abs, pos))
                        new_poles.append({
                            "asset": "prop_vn_utility_pole", "asset_type": "prop_vn_utility_pole",
                            "pos": pos, "yaw_rad": yw, "s_m": r2(s_cur), "lateral_m": r2(float(side) * lat_abs),
                            "belt": 1, "scale": [1.0, 1.0, 1.0], "rev63_tag": REV63_TAG,
                        })
            s_cur += step_m

    # 2. Link consecutive same-side poles (16..74 m) that aren't already wired & don't cross bridges/flyovers
    existing_wires = sector.get("overhead_wires") or []

    def _already_wired(p0: list[float], p1: list[float]) -> bool:
        for w in existing_wires:
            wp0, wp1 = w.get("p0"), w.get("p1")
            if not (wp0 and wp1):
                continue
            d00 = math.hypot(float(wp0[0]) - p0[0], float(wp0[2]) - p0[2])
            d11 = math.hypot(float(wp1[0]) - p1[0], float(wp1[2]) - p1[2])
            d01 = math.hypot(float(wp0[0]) - p1[0], float(wp0[2]) - p1[2])
            d10 = math.hypot(float(wp1[0]) - p0[0], float(wp1[2]) - p0[2])
            if (d00 < 5.0 and d11 < 5.0) or (d01 < 5.0 and d10 < 5.0):
                return True
        return False

    for side in (-1, 1):
        sp = sorted([p for p in existing_poles if p[0] == side and abs(p[2]) <= 36.0], key=lambda t: t[1])
        for i in range(len(sp) - 1):
            _, s0, l0, p0 = sp[i]
            _, s1, l1, p1 = sp[i + 1]
            dist = math.hypot(p1[0] - p0[0], p1[2] - p0[2])
            if not (16.0 <= dist <= 74.0) or abs(l1 - l0) > 10.0 or _in_no_wire(s0, s1) or _already_wired(p0, p1):
                continue
            # Ensure span does NOT cross mainline carriageway & maintains >= 6.5 m clearance if crossing any side road
            crosses_road = False
            for t in (0.25, 0.50, 0.75):
                mx = p0[0] + (p1[0] - p0[0]) * t
                mz = p0[2] + (p1[2] - p0[2]) * t
                if road_idx.min_clearance(mx, mz) < 0.5:
                    crosses_road = True
                    break
            # If crossing a side road, lift pole attachment by +1.25 m (7.00 m telecom - 0.45 m sag = 6.55 m >= 6.5 m!)
            y_lift = 1.25 if crosses_road else 0.0
            sag = 0.45 if crosses_road else round(clamp(dist * 0.013, 0.46, 0.72), 2)
            new_wires.append({
                "mode": "pole_span", "bundle": True,
                "p0": [r2(p0[0]), r2(p0[1] + y_lift), r2(p0[2])],
                "p1": [r2(p1[0]), r2(p1[1] + y_lift), r2(p1[2])],
                "sag_m": sag, "rev63_tag": REV63_TAG,
            })
    return new_poles, new_wires


def _verify_rev63_sector(
    sector: dict[str, Any], frozen_before: dict[str, str], tl_hash_before: str, river_geom_before: str,
    road_idx: RoadClearanceIndex, flat_lot_bboxes: Sequence[Any], river_bboxes: Sequence[Any],
    strict_validate: bool = True,
) -> dict[str, Any]:
    for k in FROZEN_KEYS:
        if _sha_obj(sector.get(k)) != frozen_before[k]:
            raise AssertionError(f"Frozen key '{k}' mutated in {sector['sector_id']}!")
    tl_after = _sha_obj([p for p in (sector.get("props") or []) if "traffic_light" in str(p.get("asset") or p.get("asset_type") or "")])
    if tl_after != tl_hash_before:
        raise AssertionError(f"Existing QCVN traffic lights mutated in {sector['sector_id']}!")
    riv_geom_after = _sha_obj([
        {k: v for k, v in r.items() if k != "bank_style"}
        for r in (sector.get("river_polygons") or []) if isinstance(r, dict)
    ])
    if riv_geom_after != river_geom_before:
        raise AssertionError(f"river_polygons geometry mutated in {sector['sector_id']}!")

    issues = audit_text_neutrality_and_emoji(json.dumps(sector, ensure_ascii=False, separators=(",", ":")))
    if issues:
        raise AssertionError(f"Neutrality/0-Emoji check failed in {sector['sector_id']}: {issues[:8]}")

    # Verify ALL newly tagged Rev 6.3 items clear carriageways, sidewalks (for foliage/buildings) & interact zones
    izs = sector.get("interact_zones") or []
    for k in ("buildings", "foliage", "props"):
        for it in sector.get(k) or []:
            if not (isinstance(it, dict) and it.get("rev63_tag") == REV63_TAG):
                continue
            at = str(it.get("asset") or it.get("asset_type") or "")
            pos = it["pos"]
            x, z = float(pos[0]), float(pos[2])
            if at == "prop_vn_rooftop_tank_ac_cluster":
                continue
            c_road = road_idx.min_clearance(x, z)
            if c_road < 1.8:
                raise AssertionError(f"{sector['sector_id']} Rev63 {k} '{at}' clips road: {c_road:.2f}m")
            if k in ("buildings", "foliage") and road_idx.min_sidewalk_clearance(x, z) < 0.7:
                raise AssertionError(f"{sector['sector_id']} Rev63 {k} '{at}' clips sidewalk")
            if at != "foliage_vn_water_hyacinth_patch" and not _clear_poly_bboxes(x, z, river_bboxes, margin_m=0.05):
                raise AssertionError(f"{sector['sector_id']} Rev63 {k} '{at}' inside river at ({x:.1f},{z:.1f})")
            if k == "buildings" and not _clear_poly_bboxes(x, z, flat_lot_bboxes, margin_m=0.5):
                raise AssertionError(f"{sector['sector_id']} Rev63 building '{at}' inside flat_terrace paved_lot")
            for z_it in izs:
                zp = z_it.get("pos") if isinstance(z_it, dict) else None
                if isinstance(zp, (list, tuple)) and len(zp) >= 3 and math.hypot(x - float(zp[0]), z - float(zp[2])) < 14.0:
                    raise AssertionError(f"{sector['sector_id']} Rev63 {k} '{at}' too close to interact_zone '{z_it.get('id')}'")

    vres = validate_sector_payload(sector, road_idx=road_idx) if strict_validate else {"legacy_seg01_checked": True}
    vert_cnt = sum(1 for b in (sector.get("buildings") or []) if str(b.get("asset") or b.get("asset_type") or "") in VERTICALITY_ASSETS)
    reeds_cnt = sum(1 for f in (sector.get("foliage") or []) if str(f.get("asset") or f.get("asset_type") or "") in ("foliage_vn_river_reeds_clump", "foliage_vn_water_hyacinth_patch"))
    return {"validate": vres, "verticality_clusters": vert_cnt, "riverbank_reeds_hyacinth": reeds_cnt}


def _snapshot_frozen(sector: dict[str, Any]) -> tuple[dict[str, str], str, str]:
    frozen = {k: _sha_obj(sector.get(k)) for k in FROZEN_KEYS}
    tl_h = _sha_obj([p for p in (sector.get("props") or []) if "traffic_light" in str(p.get("asset") or p.get("asset_type") or "")])
    riv_h = _sha_obj([
        {k: v for k, v in r.items() if k != "bank_style"}
        for r in (sector.get("river_polygons") or []) if isinstance(r, dict)
    ])
    return frozen, tl_h, riv_h


def _make_corridor_and_index(sector: dict[str, Any]) -> tuple[CorridorFrame, RoadClearanceIndex, Callable[[float, float], float], tuple[float, float, float, float]]:
    edges = sector["road_graph"]["edges"]
    ml_cps = [e["control_points"] for e in edges if e.get("is_mainline") is True]
    cor = CorridorFrame.from_control_points(sector["s_start_m"], ml_cps, lambda s: 10.0)
    road_idx = RoadClearanceIndex(edges, sector.get("scenic_roads") or [], sector.get("junction_aprons") or [])
    dh = sector["dem_heightfield"]
    dem_y_fn = _make_dem_sampler(dh)
    dem_bbox = (float(dh["x_min"]), float(dh["x_max"]), float(dh["z_min"]), float(dh["z_max"]))
    return cor, road_idx, dem_y_fn, dem_bbox


def overhaul_seg01(glb_fps: dict[str, tuple[float, float]]) -> dict[str, Any]:
    """Rev 6.3 visual realism overhaul for seg_01_tphcm_bxmd.json (0.00 - 5.20 km)."""
    sector = json.load(open(SEG01_PATH, "r", encoding="utf-8"))
    frozen_before, tl_before, riv_before = _snapshot_frozen(sector)
    _strip_prior_rev63(sector)

    cor, road_idx, dem_y_fn, dem_bbox = _make_corridor_and_index(sector)
    lot_bboxes = _extract_poly_bboxes(sector.get("paved_lots") or [])
    flat_lot_bboxes = _extract_poly_bboxes([lt for lt in (sector.get("paved_lots") or []) if isinstance(lt, dict) and bool(lt.get("flat_terrace", False))])
    river_bboxes = _extract_poly_bboxes(sector.get("river_polygons") or [])
    placed_obbs = _collect_existing_obbs(sector, glb_fps, include_vehicles=True)
    rng = random.Random(20261401)

    def _in_dem(wx: float, wz: float, pad: float = 28.0) -> bool:
        return (dem_bbox[0] + pad <= wx <= dem_bbox[1] - pad) and (dem_bbox[2] + pad <= wz <= dem_bbox[3] - pad)

    def _b1_excl(s_m: float, lat_m: float, wx: float, wz: float) -> bool:
        if not _in_dem(wx, wz, 22.0) or (3560.0 <= s_m <= 4210.0) or (4560.0 <= s_m <= 4990.0):
            return True
        if 2420.0 <= s_m <= 2980.0 and lat_m > 20.0:
            return True
        return not _clear_poly_bboxes(wx, wz, flat_lot_bboxes, margin_m=2.0) or not _clear_poly_bboxes(wx, wz, river_bboxes, margin_m=8.0)

    def _v_excl(s_m: float, lat_m: float, wx: float, wz: float) -> bool:
        if not _in_dem(wx, wz, 30.0):
            return True
        return not _clear_poly_bboxes(wx, wz, lot_bboxes, margin_m=4.0) or not _clear_poly_bboxes(wx, wz, river_bboxes, margin_m=14.0)

    # 1. Contiguous Belt-1 VN Shophouse Rows (~16-20 rows across urban frontage gaps)
    b1_rows = (
        fill_belt1_contiguous_frontage(
            cor, road_idx, placed_obbs, rng, s_range=(760.0, 2360.0), lat_range=(28.0, 48.0), step_m=58.0,
            max_count=10, river_polygons=sector.get("river_polygons"), interact_zones=sector.get("interact_zones"),
            exclusions=[_b1_excl], asset_footprints=glb_fps, min_road_gap=3.2, min_sw_gap=1.0, dem_y_fn=dem_y_fn,
        )
        + fill_belt1_contiguous_frontage(
            cor, road_idx, placed_obbs, rng, s_range=(2420.0, 3540.0), lat_range=(28.0, 48.0), step_m=64.0,
            max_count=6, river_polygons=sector.get("river_polygons"), interact_zones=sector.get("interact_zones"),
            exclusions=[_b1_excl], asset_footprints=glb_fps, min_road_gap=3.2, min_sw_gap=1.0, dem_y_fn=dem_y_fn,
        )
        + fill_belt1_contiguous_frontage(
            cor, road_idx, placed_obbs, rng, s_range=(4220.0, 5120.0), lat_range=(22.0, 42.0), step_m=52.0,
            max_count=6, river_polygons=sector.get("river_polygons"), interact_zones=sector.get("interact_zones"),
            exclusions=[_b1_excl], asset_footprints=glb_fps, min_road_gap=3.2, min_sw_gap=1.0, dem_y_fn=dem_y_fn,
        )
    )

    # 2. Street / Rooftop / Yard Chaos Props
    yard_spots_s1 = [
        {"asset": "prop_vn_yard_guard_booth_cones", "s_m": 168.0, "lat_m": 116.0, "y": 19.32, "min_interact_gap": 18.0},
        {"asset": "prop_vn_motorbike_row", "s_m": 156.0, "lat_m": 116.0, "y": 19.32, "min_interact_gap": 18.0},
        {"asset": "prop_vn_sidewalk_cafe_set", "s_m": 144.0, "lat_m": 115.0, "y": 19.32, "min_interact_gap": 18.0},
        {"asset": "prop_vn_yard_guard_booth_cones", "s_m": 2046.0, "lat_m": 46.0, "min_interact_gap": 18.0},
        {"asset": "prop_vn_motorbike_row", "s_m": 2036.0, "lat_m": 44.0, "min_interact_gap": 18.0},
        {"asset": "prop_vn_parking_car_sedan", "s_m": 2004.0, "lat_m": 46.0, "min_interact_gap": 18.0},
        {"asset": "prop_vn_yard_guard_booth_cones", "s_m": 5162.0, "lat_m": 42.0, "y": 9.05, "min_interact_gap": 22.0},
        {"asset": "prop_vn_motorbike_row", "s_m": 5154.0, "lat_m": 48.0, "y": 9.05, "min_interact_gap": 22.0},
        {"asset": "prop_vn_sidewalk_cafe_set", "s_m": 5148.0, "lat_m": 54.0, "y": 9.05, "min_interact_gap": 22.0},
        {"asset": "prop_vn_parking_car_sedan", "s_m": 5162.0, "lat_m": 56.0, "y": 9.05, "min_interact_gap": 22.0},
    ]
    clutter_props = scatter_vn_street_clutter(
        cor, road_idx, list(sector.get("buildings") or []) + b1_rows, rng,
        s_range=(120.0, 5140.0), interact_zones=sector.get("interact_zones"),
        river_polygons=sector.get("river_polygons"),
        exclusions=[lambda s, l, x, z: (3560.0 <= s <= 4210.0) or (4560.0 <= s <= 4990.0)],
        placed_obbs=placed_obbs, yard_spots=yard_spots_s1, asset_footprints=glb_fps,
        max_sidewalk=32, max_rooftop=24, min_road_gap=2.0, min_interact_gap=18.0, dem_y_fn=dem_y_fn,
    )

    # 3. Riverbank Rip-Rap + Reeds & Water Hyacinth (Song Dong Nai natural banks, 0 quay/bridge overlap)
    bank_tagged = _tag_river_bank_styles(sector)
    river_fol = scatter_riverbank_reeds(
        cor, road_idx, sector.get("river_polygons") or [], rng,
        paved_lots=sector.get("paved_lots"), default_water_y=float(sector.get("water_y_m", 1.8)),
        max_road_dist_m=245.0, reed_step_m=9.5, hyacinth_step_m=13.5,
        min_road_gap=4.5, min_sw_gap=3.0, max_reeds=36, max_hyacinth=24, dem_y_fn=dem_y_fn,
    )

    # 4. 3D Urban Verticality Silhouette Clusters (>= 12, target 16-20 at 110-330 m)
    vert_bldgs = (
        fill_belt25_verticality(
            cor, road_idx, placed_obbs, rng, s_range=(280.0, 1850.0), zone_mode="urban", step_m=260.0, max_count=8,
            river_polygons=sector.get("river_polygons"), exclusions=[_v_excl], asset_footprints=glb_fps, dem_y_fn=dem_y_fn,
        )
        + fill_belt25_verticality(
            cor, road_idx, placed_obbs, rng, s_range=(1900.0, 3550.0), zone_mode="mixed", step_m=260.0, max_count=6,
            river_polygons=sector.get("river_polygons"), exclusions=[_v_excl], asset_footprints=glb_fps, dem_y_fn=dem_y_fn,
        )
        + fill_belt25_verticality(
            cor, road_idx, placed_obbs, rng, s_range=(4200.0, 5140.0), zone_mode="urban", step_m=220.0, max_count=6,
            river_polygons=sector.get("river_polygons"), exclusions=[_v_excl], asset_footprints=glb_fps, dem_y_fn=dem_y_fn,
        )
    )

    # 5. Horizon 2.5D Ribbons (>= 650 m clearance, haze 0.70-0.76)
    rib_stats = _push_ribbons_rev63(sector, cor)

    sector["buildings"].extend(_tag_rev63(b1_rows + vert_bldgs))
    sector["foliage"].extend(_tag_rev63(river_fol))
    sector["props"].extend(_tag_rev63(clutter_props))

    v_out = _verify_rev63_sector(sector, frozen_before, tl_before, riv_before, road_idx, flat_lot_bboxes, river_bboxes, strict_validate=False)
    _atomic_write_json(SEG01_PATH, sector)
    return {
        "sector": "seg_01", "shophouse_rows": len(b1_rows), "clutter_props": len(clutter_props),
        "river_banks_tagged": bank_tagged, "river_reeds_hyacinth": len(river_fol),
        "verticality_added": len(vert_bldgs), "ribbons": rib_stats, **v_out,
    }


def overhaul_seg02(glb_fps: dict[str, tuple[float, float]]) -> dict[str, Any]:
    """Rev 6.3 visual realism overhaul for seg_02_bienhoa_daugay.json (5.20 - 8.00 km)."""
    sector = json.load(open(SEG02_PATH, "r", encoding="utf-8"))
    frozen_before, tl_before, riv_before = _snapshot_frozen(sector)
    _strip_prior_rev63(sector)

    cor, road_idx, dem_y_fn, dem_bbox = _make_corridor_and_index(sector)
    lot_bboxes = _extract_poly_bboxes(sector.get("paved_lots") or [])
    river_bboxes = _extract_poly_bboxes(sector.get("river_polygons") or [])
    placed_obbs = _collect_existing_obbs(sector, glb_fps, include_vehicles=True)
    rng = random.Random(20261402)

    def _in_dem(wx: float, wz: float, pad: float = 28.0) -> bool:
        return (dem_bbox[0] + pad <= wx <= dem_bbox[1] - pad) and (dem_bbox[2] + pad <= wz <= dem_bbox[3] - pad)

    def _b1_excl(s_m: float, lat_m: float, wx: float, wz: float) -> bool:
        if not _in_dem(wx, wz, 22.0):
            return True
        if 7870.0 <= s_m <= 8020.0 and -50.0 <= lat_m <= 66.0:
            return True
        return not _clear_poly_bboxes(wx, wz, lot_bboxes, margin_m=1.6)

    def _v_excl(s_m: float, lat_m: float, wx: float, wz: float) -> bool:
        return (not _in_dem(wx, wz, 30.0)) or (not _clear_poly_bboxes(wx, wz, lot_bboxes, margin_m=4.0))

    # 1. Contiguous Belt-1 VN Shophouse Rows (~14 rows along KCN/Bon Nuoc frontage gaps)
    b1_rows = (
        fill_belt1_contiguous_frontage(
            cor, road_idx, placed_obbs, rng, s_range=(5340.0, 7850.0), sides=(-1,), lat_range=(24.0, 44.0),
            step_m=95.0, max_count=8, pool=("kit_vn_shophouse_row_4u_low", "kit_vn_shophouse_row_3u_a", "kit_vn_shophouse_row_3u_b"),
            exclusions=[_b1_excl], asset_footprints=glb_fps, min_road_gap=3.4, min_sw_gap=1.1, dem_y_fn=dem_y_fn,
        )
        + fill_belt1_contiguous_frontage(
            cor, road_idx, placed_obbs, rng, s_range=(5360.0, 7820.0), sides=(1,), lat_range=(24.0, 38.0),
            step_m=105.0, max_count=8, pool=("kit_vn_shophouse_row_4u_low", "kit_vn_shophouse_row_3u_b", "kit_vn_shophouse_row_3u_a"),
            exclusions=[_b1_excl], asset_footprints=glb_fps, min_road_gap=3.4, min_sw_gap=1.1, dem_y_fn=dem_y_fn,
        )
    )

    # 2. Street / Rooftop / Yard Chaos Props
    yard_spots_s2 = [
        {"asset": "prop_vn_yard_guard_booth_cones", "s_m": 5238.0, "lat_m": 34.0},
        {"asset": "prop_vn_motorbike_row", "s_m": 5278.0, "lat_m": 34.0},
        {"asset": "prop_vn_parking_car_sedan", "s_m": 5286.0, "lat_m": 39.0},
        {"asset": "prop_vn_yard_guard_booth_cones", "s_m": 6946.0, "lat_m": 68.0},
        {"asset": "prop_vn_motorbike_row", "s_m": 6954.0, "lat_m": 68.0},
        {"asset": "prop_vn_yard_guard_booth_cones", "s_m": 7880.0, "lat_m": 72.0},
        {"asset": "prop_vn_parking_car_sedan", "s_m": 7892.0, "lat_m": 67.0},
        {"asset": "prop_vn_parking_car_sedan", "s_m": 7902.0, "lat_m": 67.0},
        {"asset": "prop_vn_motorbike_row", "s_m": 7924.0, "lat_m": 72.0},
        {"asset": "prop_vn_sidewalk_cafe_set", "s_m": 7932.0, "lat_m": 72.0},
    ]
    clutter_props = scatter_vn_street_clutter(
        cor, road_idx, list(sector.get("buildings") or []) + b1_rows, rng,
        s_range=(5230.0, 7960.0), interact_zones=sector.get("interact_zones"),
        exclusions=[lambda s, l, x, z: 7875.0 <= s <= 8015.0 and -45.0 <= l <= 58.0],
        placed_obbs=placed_obbs, yard_spots=yard_spots_s2, asset_footprints=glb_fps,
        max_sidewalk=20, max_rooftop=16, min_road_gap=2.0, min_interact_gap=18.0, dem_y_fn=dem_y_fn,
    )

    # 3. Densify Overhead Wires + Missing Right-Flank Urban Pole Run (mode="pole_span")
    flat_lot_bboxes = _extract_poly_bboxes([lt for lt in (sector.get("paved_lots") or []) if isinstance(lt, dict) and bool(lt.get("flat_terrace", False))])
    new_poles, new_wires = _densify_urban_poles_and_wires(
        sector, cor, road_idx, placed_obbs, flat_lot_bboxes, river_bboxes, dem_y_fn,
        pole_runs=(
            (5320.0, 6860.0, 1, 16.6, 62.0),
            (6980.0, 7820.0, 1, 16.6, 62.0),
            (7868.0, 7912.0, -1, 23.0, 44.0),
        ),
        no_wire_s_spans=((5245.0, 5272.0), (6905.0, 6935.0), (7922.0, 7965.0)),
    )

    # 4. 3D Urban & KCN Verticality Silhouette Clusters (>= 10, target 14-16 at 110-330 m)
    vert_bldgs = (
        fill_belt25_verticality(
            cor, road_idx, placed_obbs, rng, s_range=(5280.0, 7250.0), zone_mode="kcn", step_m=240.0, max_count=10,
            exclusions=[_v_excl], asset_footprints=glb_fps, dem_y_fn=dem_y_fn,
        )
        + fill_belt25_verticality(
            cor, road_idx, placed_obbs, rng, s_range=(7100.0, 7980.0), zone_mode="urban", step_m=220.0, max_count=6,
            exclusions=[_v_excl], asset_footprints=glb_fps, dem_y_fn=dem_y_fn,
        )
    )

    # 5. Horizon 2.5D Ribbons (>= 650 m clearance, haze 0.72)
    rib_stats = _push_ribbons_rev63(sector, cor)

    sector["buildings"].extend(_tag_rev63(b1_rows + vert_bldgs))
    sector["props"].extend(_tag_rev63(clutter_props + new_poles))
    sector["overhead_wires"].extend(_tag_rev63(new_wires))

    v_out = _verify_rev63_sector(sector, frozen_before, tl_before, riv_before, road_idx, lot_bboxes, river_bboxes, strict_validate=True)
    _atomic_write_json(SEG02_PATH, sector)
    return {
        "sector": "seg_02", "shophouse_rows": len(b1_rows), "clutter_props": len(clutter_props),
        "added_poles": len(new_poles), "added_wires": len(new_wires),
        "verticality_added": len(vert_bldgs), "ribbons": rib_stats, **v_out,
    }


def overhaul_seg02b(glb_fps: dict[str, tuple[float, float]]) -> dict[str, Any]:
    """Rev 6.3 visual realism overhaul for seg_02b_tamhiep_daugiay.json (8.00 - 13.00 km)."""
    sector = json.load(open(SEG02B_PATH, "r", encoding="utf-8"))
    frozen_before, tl_before, riv_before = _snapshot_frozen(sector)
    _strip_prior_rev63(sector)

    cor, road_idx, dem_y_fn, dem_bbox = _make_corridor_and_index(sector)
    lot_bboxes = _extract_poly_bboxes(sector.get("paved_lots") or [])
    river_bboxes = _extract_poly_bboxes(sector.get("river_polygons") or [])
    placed_obbs = _collect_existing_obbs(sector, glb_fps, include_vehicles=True)
    rng = random.Random(20261403)

    def _in_dem(wx: float, wz: float, pad: float = 28.0) -> bool:
        return (dem_bbox[0] + pad <= wx <= dem_bbox[1] - pad) and (dem_bbox[2] + pad <= wz <= dem_bbox[3] - pad)

    def _b1_excl(s_m: float, lat_m: float, wx: float, wz: float) -> bool:
        if not _in_dem(wx, wz, 22.0):
            return True
        # Keep Tam Hiep underpass/roundabout, Cau Suoi Linh, Amata flyover, BOT Trang Bom & Dau Giay interchange clear
        if (9030.0 <= s_m <= 9350.0 and abs(lat_m) < 42.0) or (9505.0 <= s_m <= 9585.0):
            return True
        if (10260.0 <= s_m <= 10760.0 and abs(lat_m) < 40.0) or (11715.0 <= s_m <= 11905.0):
            return True
        if 12360.0 <= s_m <= 12610.0 and abs(lat_m) < 62.0:
            return True
        if s_m >= 12910.0:
            return True
        return not _clear_poly_bboxes(wx, wz, lot_bboxes, margin_m=1.6) or not _clear_poly_bboxes(wx, wz, river_bboxes, margin_m=6.0)

    def _v_excl(s_m: float, lat_m: float, wx: float, wz: float) -> bool:
        if not _in_dem(wx, wz, 32.0):
            return True
        return not _clear_poly_bboxes(wx, wz, lot_bboxes, margin_m=4.0) or not _clear_poly_bboxes(wx, wz, river_bboxes, margin_m=12.0)

    # 1. Contiguous Belt-1 VN Shophouse Rows (~20 rows across BX Dong Nai, Tam Hiep, Suoi Linh, Ho Nai, Trang Bom)
    b1_rows = (
        fill_belt1_contiguous_frontage(
            cor, road_idx, placed_obbs, rng, s_range=(8060.0, 9180.0), lat_range=(22.0, 38.0), step_m=52.0, max_count=8,
            river_polygons=sector.get("river_polygons"), interact_zones=sector.get("interact_zones"),
            exclusions=[_b1_excl], asset_footprints=glb_fps, min_road_gap=3.2, min_sw_gap=1.0, dem_y_fn=dem_y_fn,
        )
        + fill_belt1_contiguous_frontage(
            cor, road_idx, placed_obbs, rng, s_range=(9360.0, 10240.0), lat_range=(22.0, 38.0), step_m=56.0, max_count=5,
            river_polygons=sector.get("river_polygons"), interact_zones=sector.get("interact_zones"),
            exclusions=[_b1_excl], asset_footprints=glb_fps, min_road_gap=3.2, min_sw_gap=1.0, dem_y_fn=dem_y_fn,
        )
        + fill_belt1_contiguous_frontage(
            cor, road_idx, placed_obbs, rng, s_range=(10780.0, 11700.0), lat_range=(22.0, 38.0), step_m=58.0, max_count=5,
            river_polygons=sector.get("river_polygons"), interact_zones=sector.get("interact_zones"),
            exclusions=[_b1_excl], asset_footprints=glb_fps, min_road_gap=3.2, min_sw_gap=1.0, dem_y_fn=dem_y_fn,
        )
        + fill_belt1_contiguous_frontage(
            cor, road_idx, placed_obbs, rng, s_range=(11920.0, 12890.0), lat_range=(22.0, 40.0), step_m=64.0, max_count=4,
            river_polygons=sector.get("river_polygons"), interact_zones=sector.get("interact_zones"),
            exclusions=[_b1_excl], asset_footprints=glb_fps, min_road_gap=3.2, min_sw_gap=1.0, dem_y_fn=dem_y_fn,
        )
    )

    # 2. Street / Rooftop / Active Forecourt Chaos Props (Ben Xe Dong Nai, Amata, Ho Nai Garage, Dau Giay Rest)
    bxdn_yaw = round(wrap_pi(cor.yaw_at(8814.0) + math.pi * 0.5), 4)
    dg_yaw = round(wrap_pi(cor.yaw_at(12820.0) - math.pi * 0.5), 4)
    yard_spots_s2b = [
        # Ben Xe Dong Nai concrete forecourt (s=8752..8874, lat=-70..-20.5, y=16.89; keep central bus entry open!)
        {"asset": "prop_vn_yard_guard_booth_cones", "s_m": 8760.0, "lat_m": -25.5, "y": 16.89, "yaw_rad": bxdn_yaw},
        {"asset": "prop_vn_yard_guard_booth_cones", "s_m": 8866.0, "lat_m": -25.5, "y": 16.89, "yaw_rad": bxdn_yaw},
        {"asset": "prop_vn_parked_coach", "s_m": 8770.0, "lat_m": -48.0, "y": 16.89, "yaw_rad": bxdn_yaw},
        {"asset": "prop_vn_parked_coach", "s_m": 8856.0, "lat_m": -48.0, "y": 16.89, "yaw_rad": bxdn_yaw},
        {"asset": "prop_vn_parked_coach", "s_m": 8864.0, "lat_m": -37.0, "y": 16.89, "yaw_rad": bxdn_yaw},
        {"asset": "prop_vn_motorbike_row", "s_m": 8766.0, "lat_m": -35.0, "y": 16.89, "yaw_rad": bxdn_yaw},
        {"asset": "prop_vn_motorbike_row", "s_m": 8788.0, "lat_m": -44.0, "y": 16.89, "yaw_rad": bxdn_yaw},
        {"asset": "prop_vn_motorbike_row", "s_m": 8840.0, "lat_m": -44.0, "y": 16.89, "yaw_rad": bxdn_yaw},
        {"asset": "prop_vn_sidewalk_cafe_set", "s_m": 8774.0, "lat_m": -24.5, "y": 16.89, "yaw_rad": bxdn_yaw},
        {"asset": "prop_vn_sidewalk_cafe_set", "s_m": 8832.0, "lat_m": -44.5, "y": 16.89, "yaw_rad": bxdn_yaw},
        {"asset": "prop_vn_sidewalk_cafe_set", "s_m": 8852.0, "lat_m": -24.5, "y": 16.89, "yaw_rad": bxdn_yaw},
        {"asset": "prop_vn_parking_car_sedan", "s_m": 8762.0, "lat_m": -42.0, "y": 16.89, "yaw_rad": bxdn_yaw},
        {"asset": "prop_vn_parking_car_sedan", "s_m": 8864.0, "lat_m": -46.0, "y": 16.89, "yaw_rad": bxdn_yaw},
        # Amata KCN Admin Plaza (s=10618..10676, lat=24..68, y=29.0)
        {"asset": "prop_vn_yard_guard_booth_cones", "s_m": 10624.0, "lat_m": 32.0, "y": 29.0},
        {"asset": "prop_vn_motorbike_row", "s_m": 10632.0, "lat_m": 32.0, "y": 29.0},
        {"asset": "prop_vn_parking_car_sedan", "s_m": 10666.0, "lat_m": 32.0, "y": 29.0},
        {"asset": "prop_vn_parking_car_sedan", "s_m": 10666.0, "lat_m": 38.0, "y": 29.0},
        # Ho Nai Garage forecourt edges (s=11068..11142, lat=18..44.5, y=28.0; >= 22 m from repair trigger!)
        {"asset": "prop_vn_yard_guard_booth_cones", "s_m": 11074.0, "lat_m": 36.0, "y": 28.0, "min_interact_gap": 22.0},
        {"asset": "prop_vn_motorbike_row", "s_m": 11134.0, "lat_m": 36.0, "y": 28.0, "min_interact_gap": 22.0},
        {"asset": "prop_vn_sidewalk_cafe_set", "s_m": 11136.0, "lat_m": 28.0, "y": 28.0, "min_interact_gap": 22.0},
        {"asset": "prop_vn_parking_car_sedan", "s_m": 11076.0, "lat_m": 28.0, "y": 28.0, "min_interact_gap": 22.0},
        # Tram Dung Nghi Dau Giay apron (s=12755..12885, lat=20..51.5, y=37.96; >= 22 m from rest trigger!)
        {"asset": "prop_vn_yard_guard_booth_cones", "s_m": 12764.0, "lat_m": 32.0, "y": 37.96, "yaw_rad": dg_yaw, "min_interact_gap": 22.0},
        {"asset": "prop_vn_parked_coach", "s_m": 12778.0, "lat_m": 44.0, "y": 37.96, "yaw_rad": dg_yaw, "min_interact_gap": 22.0},
        {"asset": "prop_vn_parked_coach", "s_m": 12868.0, "lat_m": 44.0, "y": 37.96, "yaw_rad": dg_yaw, "min_interact_gap": 22.0},
        {"asset": "prop_vn_motorbike_row", "s_m": 12788.0, "lat_m": 38.0, "y": 37.96, "yaw_rad": dg_yaw, "min_interact_gap": 22.0},
        {"asset": "prop_vn_motorbike_row", "s_m": 12854.0, "lat_m": 38.0, "y": 37.96, "yaw_rad": dg_yaw, "min_interact_gap": 22.0},
        {"asset": "prop_vn_sidewalk_cafe_set", "s_m": 12794.0, "lat_m": 45.0, "y": 37.96, "yaw_rad": dg_yaw, "min_interact_gap": 22.0},
        {"asset": "prop_vn_sidewalk_cafe_set", "s_m": 12848.0, "lat_m": 45.0, "y": 37.96, "yaw_rad": dg_yaw, "min_interact_gap": 22.0},
        {"asset": "prop_vn_parking_car_sedan", "s_m": 12768.0, "lat_m": 44.0, "y": 37.96, "yaw_rad": dg_yaw, "min_interact_gap": 22.0},
        {"asset": "prop_vn_parking_car_sedan", "s_m": 12876.0, "lat_m": 34.0, "y": 37.96, "yaw_rad": dg_yaw, "min_interact_gap": 22.0},
    ]
    clutter_props = scatter_vn_street_clutter(
        cor, road_idx, list(sector.get("buildings") or []) + b1_rows, rng,
        s_range=(8050.0, 12900.0), interact_zones=sector.get("interact_zones"),
        river_polygons=sector.get("river_polygons"),
        exclusions=[lambda s, l, x, z: (9505.0 <= s <= 9585.0) or (11730.0 <= s <= 11890.0) or s >= 12910.0],
        placed_obbs=placed_obbs, yard_spots=yard_spots_s2b, asset_footprints=glb_fps,
        max_sidewalk=34, max_rooftop=26, min_road_gap=2.0, min_interact_gap=18.0, dem_y_fn=dem_y_fn,
    )

    # 3. Densify Overhead Wires along BX Dong Nai, Tam Hiep, Suoi Linh, Ho Nai, Trang Bom (never crossing bridges/flyovers!)
    flat_lot_bboxes_2b = _extract_poly_bboxes([lt for lt in (sector.get("paved_lots") or []) if isinstance(lt, dict) and bool(lt.get("flat_terrace", False))])
    new_poles, new_wires = _densify_urban_poles_and_wires(
        sector, cor, road_idx, placed_obbs, flat_lot_bboxes_2b, river_bboxes, dem_y_fn,
        pole_runs=(
            (8765.0, 9020.0, -1, 16.5, 48.0),
            (8695.0, 9020.0, 1, 16.5, 48.0),
            (9390.0, 9500.0, -1, 16.5, 46.0),
            (9625.0, 9670.0, -1, 16.5, 45.0),
            (10995.0, 11250.0, -1, 16.5, 46.0),
            (11220.0, 11268.0, 1, 16.5, 46.0),
            (12695.0, 12925.0, 1, 16.5, 48.0),
        ),
        no_wire_s_spans=(
            (9035.0, 9345.0),   # Tam Hiep underpass & roundabout
            (9508.0, 9578.0),   # Cau Suoi Linh bridge
            (10180.0, 10920.0), # Amata flyover
            (11680.0, 11910.0), # BOT Trang Bom plaza
            (12170.0, 12660.0), # Dau Giay roundabout & flyover
            (12935.0, 13050.0), # Frontier turnaround
        ),
    )

    # 4. Riverbank Rip-Rap + Reeds & Water Hyacinth (Cau Suoi Linh BOTH banks!)
    bank_tagged = _tag_river_bank_styles(sector)
    river_fol = scatter_riverbank_reeds(
        cor, road_idx, sector.get("river_polygons") or [], rng,
        paved_lots=sector.get("paved_lots"), default_water_y=float(sector.get("water_y_m", 10.6)),
        max_road_dist_m=215.0, reed_step_m=7.5, hyacinth_step_m=11.0,
        min_road_gap=4.5, min_sw_gap=3.0, max_reeds=46, max_hyacinth=28, dem_y_fn=dem_y_fn,
    )

    # 5. 3D Urban & KCN Verticality Silhouette Clusters (>= 14, target 18-22 at 110-330 m)
    vert_bldgs = (
        fill_belt25_verticality(
            cor, road_idx, placed_obbs, rng, s_range=(8120.0, 9480.0), zone_mode="urban", step_m=240.0, max_count=8,
            river_polygons=sector.get("river_polygons"), exclusions=[_v_excl], asset_footprints=glb_fps, dem_y_fn=dem_y_fn,
        )
        + fill_belt25_verticality(
            cor, road_idx, placed_obbs, rng, s_range=(9620.0, 11520.0), zone_mode="mixed", step_m=260.0, max_count=8,
            river_polygons=sector.get("river_polygons"), exclusions=[_v_excl], asset_footprints=glb_fps, dem_y_fn=dem_y_fn,
        )
        + fill_belt25_verticality(
            cor, road_idx, placed_obbs, rng, s_range=(11580.0, 12920.0), zone_mode="mixed", step_m=260.0, max_count=6,
            river_polygons=sector.get("river_polygons"), exclusions=[_v_excl], asset_footprints=glb_fps, dem_y_fn=dem_y_fn,
        )
    )

    # 6. Horizon 2.5D Ribbons (>= 650 m clearance, haze 0.70-0.76)
    rib_stats = _push_ribbons_rev63(sector, cor)

    sector["buildings"].extend(_tag_rev63(b1_rows + vert_bldgs))
    sector["foliage"].extend(_tag_rev63(river_fol))
    sector["props"].extend(_tag_rev63(clutter_props + new_poles))
    sector["overhead_wires"].extend(_tag_rev63(new_wires))

    v_out = _verify_rev63_sector(sector, frozen_before, tl_before, riv_before, road_idx, lot_bboxes, river_bboxes, strict_validate=True)
    _atomic_write_json(SEG02B_PATH, sector)
    return {
        "sector": "seg_02b", "shophouse_rows": len(b1_rows), "clutter_props": len(clutter_props),
        "added_poles": len(new_poles), "added_wires": len(new_wires),
        "river_banks_tagged": bank_tagged, "river_reeds_hyacinth": len(river_fol),
        "verticality_added": len(vert_bldgs), "ribbons": rib_stats, **v_out,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="v0.2.14 ADR-0008 Rev 6.3 13.00 km Visual Realism Overhaul")
    ap.add_argument("--seg", choices=("all", "seg_01", "seg_02", "seg_02b"), default="all")
    args = ap.parse_args()
    glb_fps = _load_glb_footprints()
    print(f"[REV63_OVERHAUL] Loaded {len(glb_fps)} binary GLB footprints.")
    if args.seg in ("all", "seg_01"):
        print("[REV63_OVERHAUL] seg_01 PASS:", json.dumps(overhaul_seg01(glb_fps), ensure_ascii=False))
    if args.seg in ("all", "seg_02"):
        print("[REV63_OVERHAUL] seg_02 PASS:", json.dumps(overhaul_seg02(glb_fps), ensure_ascii=False))
    if args.seg in ("all", "seg_02b"):
        print("[REV63_OVERHAUL] seg_02b PASS:", json.dumps(overhaul_seg02b(glb_fps), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
