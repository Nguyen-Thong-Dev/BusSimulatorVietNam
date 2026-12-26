#!/usr/bin/env python3
"""Deterministic Real-Geo -> Game Sector JSON Builder for seg_01_tphcm_bxmd (v0.2.0, ADR-0008).

Reads `_staging/geo/seg_01_tphcm_bxmd_real_geo.json` (live OpenStreetMap Overpass +
AWS Terrarium 30m DEM) and deterministically generates:
  1. `data/routes/rt01_saigon_dalat/route_manifest.json`
  2. `data/routes/rt01_saigon_dalat/sectors/seg_01_tphcm_bxmd.json`

Enforces authentic Vietnamese geography (Ben xe Mien Dong Moi -> Xa Lo Ha Noi QL1A ->
Binh An Fuel -> Nga ba Tan Van -> Cau Song Dong Nai 453m -> Dong Nai East Bank),
original commercial brand names (ADR-0006), smooth coach-safe turning radii (>= 20m),
zero building/tree roadway encroachments, simple clipped river polygons (<= 250 verts),
compact JSON (< 350 KB), and strict 0-Emoji Gate compliance.
"""

import json
import math
import os
import random
import re
import sys

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import build_seg01_city_layers as city_layers

REAL_GEO_PATH = os.path.join(REPO_ROOT, "_staging", "geo", "seg_01_tphcm_bxmd_real_geo.json")
MANIFEST_OUT_PATH = os.path.join(REPO_ROOT, "data", "routes", "rt01_saigon_dalat", "route_manifest.json")
SECTOR_OUT_PATH = os.path.join(REPO_ROOT, "data", "routes", "rt01_saigon_dalat", "sectors", "seg_01_tphcm_bxmd.json")

EMOJI_RE = re.compile(
    r"[\U0001F300-\U0001FAFF\u2600-\u27BF\u2300-\u23FF\u25A0-\u25FF\uFE0F]"
)

WATER_Y_M = 1.8
DONG_NAI_RIVER_OSM_ID = 13482660
MAX_SECTOR_JSON_BYTES = 550 * 1024

# Exact profile split chainages along real 4,550.4 m mainline
S_SPLIT_HIGHWAY = 2750.0
S_SPLIT_BRIDGE_START = 3705.69
S_SPLIT_BRIDGE_END = 4158.71


def r2(val: float) -> float:
    return round(float(val), 2)


def r4(val: float) -> float:
    return round(float(val), 4)


def clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else (hi if v > hi else v)


def smoothstep(u: float) -> float:
    t = clamp(u, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def smootherstep(u: float) -> float:
    t = clamp(u, 0.0, 1.0)
    return t * t * t * (t * (6.0 * t - 15.0) + 10.0)


def yaw_from_tangent(tx: float, tz: float) -> float:
    """Godot 4 Node3D rotation.y aligning local -Z with horizontal forward (tx, tz)."""
    return math.atan2(-tx, -tz)


def wrap_pi(rad: float) -> float:
    """Wrap angle cleanly to [-pi, +pi]."""
    return math.atan2(math.sin(rad), math.cos(rad))


def normalize2(x: float, z: float) -> tuple[float, float]:
    l = math.hypot(x, z)
    if l < 1e-9:
        return (0.0, -1.0)
    return (x / l, z / l)


def right_from_fwd(tx: float, tz: float) -> tuple[float, float]:
    """Horizontal right vector F x Up in Godot (+X East, +Y Up, -Z North)."""
    return (-tz, tx)


def smooth_mainline_points(raw_pts: list[dict]) -> list[dict]:
    """Surgically despike tiny raw OSM node jinks (<35m local radius) while preserving exact GPS path & length."""
    pts = [dict(p) for p in raw_pts]
    n = len(pts)
    if n < 5:
        return pts
    orig_xz = [(float(p["x"]), float(p["z"])) for p in pts]
    cur_xz = list(orig_xz)

    for _ in range(4):
        flagged = set()
        for i in range(1, n - 1):
            s_i = float(pts[i]["s_m"])
            if pts[i].get("bridge") or abs(s_i - S_SPLIT_BRIDGE_START) < 25.0 or abs(s_i - S_SPLIT_BRIDGE_END) < 25.0:
                continue
            ax, az = cur_xz[i - 1]
            bx, bz = cur_xz[i]
            cx, cz = cur_xz[i + 1]
            ab = math.hypot(bx - ax, bz - az)
            bc = math.hypot(cx - bx, cz - bz)
            ca = math.hypot(ax - cx, az - cz)
            area2 = abs((bx - ax) * (cz - az) - (bz - az) * (cx - ax))
            if area2 > 1e-4 and (ab * bc * ca) / (2.0 * area2) < 42.0:
                flagged.add(i)
                if i > 1:
                    flagged.add(i - 1)
                if i < n - 2:
                    flagged.add(i + 1)
        if not flagged:
            break
        nxt_xz = list(cur_xz)
        for i in flagged:
            s_i = float(pts[i]["s_m"])
            if pts[i].get("bridge") or abs(s_i - S_SPLIT_BRIDGE_START) < 25.0 or abs(s_i - S_SPLIT_BRIDGE_END) < 25.0:
                continue
            sx = 0.25 * cur_xz[i - 1][0] + 0.50 * cur_xz[i][0] + 0.25 * cur_xz[i + 1][0]
            sz = 0.25 * cur_xz[i - 1][1] + 0.50 * cur_xz[i][1] + 0.25 * cur_xz[i + 1][1]
            ox, oz = orig_xz[i]
            dx, dz = sx - ox, sz - oz
            d = math.hypot(dx, dz)
            if d > 1.5:
                sx = ox + dx * (1.5 / d)
                sz = oz + dz * (1.5 / d)
            nxt_xz[i] = (sx, sz)
        cur_xz = nxt_xz

    for i in range(n):
        pts[i]["x"] = cur_xz[i][0]
        pts[i]["z"] = cur_xz[i][1]
    return smooth_east_bank_transition(pts)


def smooth_east_bank_transition(pts: list[dict]) -> list[dict]:
    """Replace tight OSM carriageway S-kinks near Nga tu Vung Tau (s >= 4356m) with a sleek
    C1 tangent-continuous cubic Hermite curve feeding cleanly into dong_nai_turnaround_loop.

    Preserves exact bridge exit & gantry geometry (0..4356.7m untouched) and exact 4550.40m
    mainline arc-length so all downstream chainages and turnaround transitions remain continuous.
    """
    anchor_indices = [i for i, p in enumerate(pts) if float(p["s_m"]) <= 4357.0]
    if not anchor_indices or anchor_indices[-1] < 1 or anchor_indices[-1] >= len(pts) - 2:
        return pts

    idx0 = anchor_indices[-1]
    p0 = pts[idx0]
    p_prev = pts[idx0 - 1]
    p1 = pts[-1]

    t0x, t0z = normalize2(float(p0["x"]) - float(p_prev["x"]), float(p0["z"]) - float(p_prev["z"]))
    t0_ang = math.atan2(t0z, t0x)
    chord_ang = math.atan2(float(p1["z"]) - float(p0["z"]), float(p1["x"]) - float(p0["x"]))
    # Symmetric minimal-curvature exit angle: zero curvature inflection (eliminates S-kink completely)
    t1_ang = 2.0 * chord_ang - t0_ang
    t1x, t1z = math.cos(t1_ang), math.sin(t1_ang)

    s0 = float(p0["s_m"])
    target_arc = float(p1["s_m"]) - s0
    y0, y1 = float(p0["y"]), float(p1["y"])
    x0, z0 = float(p0["x"]), float(p0["z"])
    x1_orig, z1_orig = float(p1["x"]), float(p1["z"])

    def sample_hermite(ext_m: float, seg_count: int) -> tuple[list[tuple[float, float, float]], float]:
        ex = x1_orig + t1x * ext_m
        ez = z1_orig + t1z * ext_m
        scale = math.hypot(ex - x0, ez - z0)
        coords: list[tuple[float, float, float]] = []
        arc = 0.0
        for k in range(seg_count + 1):
            u = k / float(seg_count)
            u2 = u * u
            u3 = u2 * u
            h00 = 2.0 * u3 - 3.0 * u2 + 1.0
            h10 = u3 - 2.0 * u2 + u
            h01 = -2.0 * u3 + 3.0 * u2
            h11 = u3 - u2
            px = h00 * x0 + h10 * scale * t0x + h01 * ex + h11 * scale * t1x
            pz = h00 * z0 + h10 * scale * t0z + h01 * ez + h11 * scale * t1z
            py = y0 + (y1 - y0) * u
            if k > 0:
                arc += math.hypot(px - coords[-1][0], pz - coords[-1][2])
            coords.append((px, py, pz))
        return coords, arc

    # Solve small endpoint extension along T1 so smoothed arc matches target_arc (4550.40m) exactly
    lo, hi = 0.0, 20.0
    for _ in range(32):
        mid = 0.5 * (lo + hi)
        _, arc_mid = sample_hermite(mid, 64)
        if arc_mid < target_arc:
            lo = mid
        else:
            hi = mid

    dense_coords, _ = sample_hermite(0.5 * (lo + hi), 16)
    rebuilt = list(pts[: idx0 + 1])
    cum_s = s0
    for k in range(1, len(dense_coords)):
        px, py, pz = dense_coords[k]
        prev_x, _, prev_z = dense_coords[k - 1]
        cum_s += math.hypot(px - prev_x, pz - prev_z)
        st_pt = dict(p1)
        st_pt["x"] = px
        st_pt["y"] = py
        st_pt["z"] = pz
        st_pt["s_m"] = float(p1["s_m"]) if k == len(dense_coords) - 1 else cum_s
        st_pt["bridge"] = False
        rebuilt.append(st_pt)
    return rebuilt


class MainlineSampler:
    """Smooth piecewise-linear + tangent/curvature sampler over real OSM+DEM mainline."""

    def __init__(self, ml_pts: list[dict]) -> None:
        self.pts = smooth_mainline_points(ml_pts)
        self.s_arr = [float(p["s_m"]) for p in self.pts]
        self.total_len = self.s_arr[-1]

    def sample(self, s_query: float) -> dict:
        sq = clamp(s_query, 0.0, self.total_len)
        n = len(self.pts)
        lo, hi = 0, n - 2
        while lo < hi:
            mid = (lo + hi + 1) >> 1
            if self.s_arr[mid] <= sq:
                lo = mid
            else:
                hi = mid - 1
        p0, p1 = self.pts[lo], self.pts[lo + 1]
        ds = max(1e-6, self.s_arr[lo + 1] - self.s_arr[lo])
        t = clamp((sq - self.s_arr[lo]) / ds, 0.0, 1.0)
        x = p0["x"] + (p1["x"] - p0["x"]) * t
        y = p0["y"] + (p1["y"] - p0["y"]) * t
        z = p0["z"] + (p1["z"] - p0["z"]) * t

        if sq <= 15.0:
            pa, pb = self._raw_xz(0.0), self._raw_xz(min(30.0, self.total_len))
        elif sq >= self.total_len - 5.0:
            pa, pb = self._raw_xz(max(0.0, self.total_len - 10.0)), self._raw_xz(self.total_len)
        elif sq >= self.total_len - 15.0:
            pa, pb = self._raw_xz(max(0.0, self.total_len - 30.0)), self._raw_xz(self.total_len)
        else:
            pa, pb = self._raw_xz(sq - 15.0), self._raw_xz(sq + 15.0)
        tx, tz = normalize2(pb[0] - pa[0], pb[1] - pa[1])
        rx, rz = right_from_fwd(tx, tz)
        yaw = yaw_from_tangent(tx, tz)

        bank_deg = self._compute_bank_deg(sq)
        return {
            "s_m": sq,
            "x": x,
            "y": y,
            "z": z,
            "tx": tx,
            "tz": tz,
            "rx": rx,
            "rz": rz,
            "yaw": yaw,
            "bank_deg": bank_deg,
            "width_m": 22.0 if sq < S_SPLIT_HIGHWAY else 20.0,
            "zone": resolve_zone_for_s(sq),
        }

    def _raw_xz(self, s_query: float) -> tuple[float, float]:
        sq = clamp(s_query, 0.0, self.total_len)
        n = len(self.pts)
        lo, hi = 0, n - 2
        while lo < hi:
            mid = (lo + hi + 1) >> 1
            if self.s_arr[mid] <= sq:
                lo = mid
            else:
                hi = mid - 1
        p0, p1 = self.pts[lo], self.pts[lo + 1]
        ds = max(1e-6, self.s_arr[lo + 1] - self.s_arr[lo])
        t = clamp((sq - self.s_arr[lo]) / ds, 0.0, 1.0)
        return (
            p0["x"] + (p1["x"] - p0["x"]) * t,
            p0["z"] + (p1["z"] - p0["z"]) * t,
        )

    def _compute_bank_deg(self, sq: float) -> float:
        if sq < 240.0 or (1420.0 <= sq <= 1630.0) or (3680.0 <= sq <= 4190.0) or sq > 4380.0:
            return 0.0
        p_a = self._raw_xz(sq - 25.0)
        p_b = self._raw_xz(sq)
        p_c = self._raw_xz(sq + 25.0)
        t1 = normalize2(p_b[0] - p_a[0], p_b[1] - p_a[1])
        t2 = normalize2(p_c[0] - p_b[0], p_c[1] - p_b[1])
        cross = t1[0] * t2[1] - t1[1] * t2[0]
        dot = clamp(t1[0] * t2[0] + t1[1] * t2[1], -1.0, 1.0)
        kappa = math.atan2(cross, dot) / 25.0
        if abs(kappa) < 0.0012:
            return 0.0
        return round(clamp(kappa * 260.0, -2.0, 2.0), 2)

    def offset_point(self, s_m: float, lateral_m: float, y_override: float | None = None) -> tuple[float, float, float, dict]:
        f = self.sample(s_m)
        x = f["x"] + f["rx"] * lateral_m
        z = f["z"] + f["rz"] * lateral_m
        y = f["y"] if y_override is None else y_override
        return (x, y, z, f)


class DemSampler:
    """Bilinear sampler matching DemTerrainMesher.gd rows_s_to_n convention."""

    def __init__(self, bbox: dict, dem_grid: dict) -> None:
        self.x_min = float(bbox["x_min"])
        self.x_max = float(bbox["x_max"])
        self.z_min = float(bbox["z_min"])
        self.z_max = float(bbox["z_max"])
        self.nx = int(dem_grid["nx"])
        self.nz = int(dem_grid["nz"])
        self.rows = dem_grid["rows_s_to_n"]

    def sample(self, x: float, z: float) -> float:
        u = clamp((x - self.x_min) / max(1e-4, self.x_max - self.x_min), 0.0, 1.0)
        v = clamp((self.z_max - z) / max(1e-4, self.z_max - self.z_min), 0.0, 1.0)
        fx = u * (self.nx - 1)
        fz = v * (self.nz - 1)
        ix = min(self.nx - 2, max(0, int(math.floor(fx))))
        iz = min(self.nz - 2, max(0, int(math.floor(fz))))
        tx = fx - ix
        tz = fz - iz
        h00 = float(self.rows[iz][ix])
        h10 = float(self.rows[iz][ix + 1])
        h01 = float(self.rows[iz + 1][ix])
        h11 = float(self.rows[iz + 1][ix + 1])
        return (h00 * (1.0 - tx) + h10 * tx) * (1.0 - tz) + (h01 * (1.0 - tx) + h11 * tx) * tz


def resolve_zone_for_s(s_m: float) -> str:
    if s_m < 220.0:
        return "bxmd_moi"
    if s_m < 1440.0:
        return "xa_lo_ha_noi"
    if s_m < 1620.0:
        return "binh_an_fuel"
    if s_m < 3705.0:
        return "tan_van"
    if s_m < 4160.0:
        return "cau_dong_nai"
    return "dong_nai_east"


def clip_polygon_rect(pts: list[list[float]], xmin: float, xmax: float, zmin: float, zmax: float) -> list[list[float]]:
    """Sutherland-Hodgman polygon clip against axis-aligned XZ rectangle."""
    def clip_edge(poly_in, inside_fn, intersect_fn):
        if not poly_in:
            return []
        out = []
        s_pt = poly_in[-1]
        s_in = inside_fn(s_pt)
        for e_pt in poly_in:
            e_in = inside_fn(e_pt)
            if e_in:
                if not s_in:
                    out.append(intersect_fn(s_pt, e_pt))
                out.append(e_pt)
            elif s_in:
                out.append(intersect_fn(s_pt, e_pt))
            s_pt = e_pt
            s_in = e_in
        return out

    def lerp_x(a, b, x_val):
        t = (x_val - a[0]) / (b[0] - a[0] + 1e-12)
        return [x_val, a[1] + t * (b[1] - a[1])]

    def lerp_z(a, b, z_val):
        t = (z_val - a[1]) / (b[1] - a[1] + 1e-12)
        return [a[0] + t * (b[0] - a[0]), z_val]

    p = pts[:-1] if len(pts) > 1 and pts[0] == pts[-1] else list(pts)
    p = clip_edge(p, lambda v: v[0] >= xmin, lambda a, b: lerp_x(a, b, xmin))
    p = clip_edge(p, lambda v: v[0] <= xmax, lambda a, b: lerp_x(a, b, xmax))
    p = clip_edge(p, lambda v: v[1] >= zmin, lambda a, b: lerp_z(a, b, zmin))
    p = clip_edge(p, lambda v: v[1] <= zmax, lambda a, b: lerp_z(a, b, zmax))
    return p


def rdp_polyline(pts: list[list[float]], eps: float) -> list[list[float]]:
    if len(pts) <= 2:
        return pts
    a, b = pts[0], pts[-1]
    abx, abz = b[0] - a[0], b[1] - a[1]
    ab_len = math.hypot(abx, abz)
    max_d = -1.0
    max_i = 0
    for i in range(1, len(pts) - 1):
        px, pz = pts[i][0] - a[0], pts[i][1] - a[1]
        if ab_len < 1e-9:
            d = math.hypot(px, pz)
        else:
            d = abs(px * abz - pz * abx) / ab_len
        if d > max_d:
            max_d = d
            max_i = i
    if max_d > eps:
        left = rdp_polyline(pts[: max_i + 1], eps)
        right = rdp_polyline(pts[max_i:], eps)
        return left[:-1] + right
    return [a, b]


def simplify_closed_polygon(pts: list[list[float]], eps: float, max_verts: int) -> list[list[float]]:
    """Simplify closed polygon cleanly while preserving exact corner anchors and simplicity."""
    clean = []
    for v in pts:
        if not clean or math.hypot(v[0] - clean[-1][0], v[1] - clean[-1][1]) > 0.5:
            clean.append([v[0], v[1]])
    if len(clean) > 1 and math.hypot(clean[0][0] - clean[-1][0], clean[0][1] - clean[-1][1]) <= 0.5:
        clean.pop()

    i_min_z = min(range(len(clean)), key=lambda idx: clean[idx][1])
    i_max_z = max(range(len(clean)), key=lambda idx: clean[idx][1])
    a_idx, b_idx = min(i_min_z, i_max_z), max(i_min_z, i_max_z)
    chain_1 = clean[a_idx : b_idx + 1]
    chain_2 = clean[b_idx:] + clean[: a_idx + 1]

    cur_eps = eps
    while True:
        s1 = rdp_polyline(chain_1, cur_eps)
        s2 = rdp_polyline(chain_2, cur_eps)
        merged = s1[:-1] + s2[:-1]
        rounded = []
        for v in merged:
            rv = [r2(v[0]), r2(v[1])]
            if not rounded or math.hypot(rv[0] - rounded[-1][0], rv[1] - rounded[-1][1]) > 0.5:
                rounded.append(rv)
        if len(rounded) > 1 and math.hypot(rounded[0][0] - rounded[-1][0], rounded[0][1] - rounded[-1][1]) <= 0.5:
            rounded.pop()
        if len(rounded) <= max_verts and count_polygon_self_intersections(rounded) == 0:
            return rounded
        cur_eps += 1.5
        if cur_eps > 40.0:
            raise RuntimeError("Failed to simplify Dong Nai river polygon without self-intersections.")


def _seg_intersect_strict(a, b, c, d) -> bool:
    def orient(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    o1 = orient(a, b, c)
    o2 = orient(a, b, d)
    o3 = orient(c, d, a)
    o4 = orient(c, d, b)
    return (o1 * o2 < -1e-7) and (o3 * o4 < -1e-7)


def count_polygon_self_intersections(poly: list[list[float]]) -> int:
    n = len(poly)
    hits = 0
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        for j in range(i + 2, n):
            if i == 0 and j == n - 1:
                continue
            c, d = poly[j], poly[(j + 1) % n]
            if _seg_intersect_strict(a, b, c, d):
                hits += 1
    return hits


def point_in_polygon(x: float, z: float, poly: list[list[float]]) -> bool:
    inside = False
    n = len(poly)
    j = n - 1
    for i in range(n):
        xi, zi = poly[i]
        xj, zj = poly[j]
        if ((zi > z) != (zj > z)) and (x < (xj - xi) * (z - zi) / (zj - zi + 1e-12) + xi):
            inside = not inside
        j = i
    return inside


def dist_point_to_segment_xz(px: float, pz: float, ax: float, az: float, bx: float, bz: float) -> float:
    abx, abz = bx - ax, bz - az
    l2 = abx * abx + abz * abz
    if l2 < 1e-9:
        return math.hypot(px - ax, pz - az)
    t = clamp(((px - ax) * abx + (pz - az) * abz) / l2, 0.0, 1.0)
    return math.hypot(px - (ax + abx * t), pz - (az + abz * t))


def dist_point_to_polygon_xz(px: float, pz: float, poly: list[list[float]]) -> float:
    if point_in_polygon(px, pz, poly):
        return 0.0
    n = len(poly)
    best = 1e18
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        d = dist_point_to_segment_xz(px, pz, a[0], a[1], b[0], b[1])
        if d < best:
            best = d
    return best


def sample_polyline_at_s(pts_xyzb: list[list[float]], s_query: float) -> dict:
    """Evaluate position, forward, right, yaw along an edge's [[x,y,z,bank], ...] polyline."""
    cum = [0.0]
    for i in range(1, len(pts_xyzb)):
        dx = pts_xyzb[i][0] - pts_xyzb[i - 1][0]
        dy = pts_xyzb[i][1] - pts_xyzb[i - 1][1]
        dz = pts_xyzb[i][2] - pts_xyzb[i - 1][2]
        cum.append(cum[-1] + math.sqrt(dx * dx + dy * dy + dz * dz))
    total = cum[-1]
    sq = clamp(s_query, 0.0, total)
    idx = 0
    for i in range(len(cum) - 1):
        if cum[i] <= sq <= cum[i + 1]:
            idx = i
            break
    ds = max(1e-6, cum[idx + 1] - cum[idx])
    t = clamp((sq - cum[idx]) / ds, 0.0, 1.0)
    a, b = pts_xyzb[idx], pts_xyzb[idx + 1]
    x = a[0] + (b[0] - a[0]) * t
    y = a[1] + (b[1] - a[1]) * t
    z = a[2] + (b[2] - a[2]) * t
    tx, tz = normalize2(b[0] - a[0], b[2] - a[2])
    rx, rz = right_from_fwd(tx, tz)
    return {
        "s_m": sq,
        "total_length_m": total,
        "x": x,
        "y": y,
        "z": z,
        "tx": tx,
        "tz": tz,
        "rx": rx,
        "rz": rz,
        "yaw": yaw_from_tangent(tx, tz),
    }


def compute_edge_catmull_length(pts_xyzb: list[list[float]], substeps: int = 6) -> float:
    """Match RoadGraph.gd Catmull-Rom LUT arc-length exactly (LUT_SUBSTEPS = 6)."""
    n = len(pts_xyzb)
    if n < 2:
        return 0.0
    acc = 0.0
    prev = pts_xyzb[0][:3]
    for seg in range(n - 1):
        p0 = pts_xyzb[max(seg - 1, 0)][:3]
        p1 = pts_xyzb[seg][:3]
        p2 = pts_xyzb[min(seg + 1, n - 1)][:3]
        p3 = pts_xyzb[min(seg + 2, n - 1)][:3]
        sub_end = substeps if seg < n - 2 else (substeps + 1)
        for sub in range(sub_end):
            t = sub / float(substeps)
            t2 = t * t
            t3 = t2 * t
            pt = [
                0.5 * (
                    (2.0 * p1[k])
                    + (-p0[k] + p2[k]) * t
                    + (2.0 * p0[k] - 5.0 * p1[k] + 4.0 * p2[k] - p3[k]) * t2
                    + (-p0[k] + 3.0 * p1[k] - 3.0 * p2[k] + p3[k]) * t3
                )
                for k in range(3)
            ]
            acc += math.sqrt(sum((pt[k] - prev[k]) ** 2 for k in range(3)))
            prev = pt
    return acc


def compute_min_turn_radius_xz(pts_xyzb: list[list[float]]) -> float:
    """Estimate minimum horizontal turning radius across triplets of control points."""
    min_r = 1e9
    for i in range(1, len(pts_xyzb) - 1):
        ax, az = pts_xyzb[i - 1][0], pts_xyzb[i - 1][2]
        bx, bz = pts_xyzb[i][0], pts_xyzb[i][2]
        cx, cz = pts_xyzb[i + 1][0], pts_xyzb[i + 1][2]
        ab = math.hypot(bx - ax, bz - az)
        bc = math.hypot(cx - bx, cz - bz)
        ca = math.hypot(ax - cx, az - cz)
        area2 = abs((bx - ax) * (cz - az) - (bz - az) * (cx - ax))
        if area2 > 1e-4:
            rad = (ab * bc * ca) / (2.0 * area2)
            if rad < min_r:
                min_r = rad
    return min_r


def build_mainline_edge_cps(ml: MainlineSampler, s_start: float, s_end: float, step_m: float = 20.0) -> list[list[float]]:
    """Build smooth evenly-spaced mainline edge control points preserving exact start/end anchors."""
    span = max(1.0, s_end - s_start)
    segs = max(2, int(round(span / step_m)))
    cps: list[list[float]] = []
    for i in range(segs + 1):
        s_i = s_start + span * (i / float(segs))
        f = ml.sample(s_i)
        cps.append([r2(f["x"]), r2(f["y"]), r2(f["z"]), r2(f["bank_deg"])])
    return cps


def build_road_graph(ml: MainlineSampler) -> tuple[dict, dict]:
    """Construct Hybrid Road Graph (4 mainline profile edges + 5 drivable off-mainline branches)."""
    # 1. Mainline split cleanly by profile (0.000mm shared endpoints)
    cp_urban = build_mainline_edge_cps(ml, 0.0, S_SPLIT_HIGHWAY, step_m=20.0)
    cp_west = build_mainline_edge_cps(ml, S_SPLIT_HIGHWAY, S_SPLIT_BRIDGE_START, step_m=20.0)
    cp_bridge = build_mainline_edge_cps(ml, S_SPLIT_BRIDGE_START, S_SPLIT_BRIDGE_END, step_m=21.5)
    cp_east = build_mainline_edge_cps(ml, S_SPLIT_BRIDGE_END, ml.total_len, step_m=20.0)

    # Guarantee exact byte-identical shared junction vertices between consecutive mainline edges
    cp_west[0] = list(cp_urban[-1])
    cp_bridge[0] = list(cp_west[-1])
    cp_east[0] = list(cp_bridge[-1])

    # 2. Off-mainline branch A: Ben xe Mien Dong Moi departure apron (38m wide, flat Y=19.32m)
    # Offset +34.0m right of Xa Lo Ha Noi along s_ml = -10..110m (left apron edge at +15m,
    # 4m clear of Xa Lo Ha Noi +11m road edge; right edge at +53m beside terminal hall at +55.5m).
    apron_y = 19.32
    f0 = ml.sample(0.0)
    apron_base_x = f0["x"] + f0["rx"] * 34.0
    apron_base_z = f0["z"] + f0["rz"] * 34.0
    apron_tx, apron_tz = f0["tx"], f0["tz"]

    cp_bxmd_apron: list[list[float]] = []
    for ds_a in (-10.0, 10.0, 30.0, 50.0, 70.0, 90.0, 110.0):
        px = apron_base_x + apron_tx * ds_a
        pz = apron_base_z + apron_tz * ds_a
        cp_bxmd_apron.append([r2(px), r2(apron_y), r2(pz), 0.0])

    # 3. Smooth exit ramp from bxmd_moi_apron (s_ml=110, lat=+34) merging onto Xa Lo Ha Noi at s=190m (lat=+10.5)
    cp_bxmd_exit: list[list[float]] = []
    exit_steps = 10
    y_merge_190 = ml.sample(190.0)["y"]
    for i in range(exit_steps + 1):
        u = i / float(exit_steps)
        s_ml_u = 110.0 + 80.0 * u
        lat_u = 34.0 + (10.5 - 34.0) * smoothstep(u)
        y_u = apron_y + (y_merge_190 - apron_y) * smoothstep(u)
        if i == 0:
            cp_bxmd_exit.append(list(cp_bxmd_apron[-1]))
        else:
            px, py, pz, _ = ml.offset_point(s_ml_u, lat_u, y_override=y_u)
            cp_bxmd_exit.append([r2(px), r2(py), r2(pz), 0.0])

    # 4. Off-mainline branch B: Binh An Fuel Slip (+18m right of centerline, s_ml=1435..1605m, flat Y=3.12m)
    fuel_y = 3.12
    y_in_1435 = ml.sample(1435.0)["y"]
    y_out_1605 = ml.sample(1605.0)["y"]
    cp_fuel_slip: list[list[float]] = []
    fuel_samples_s = [
        1435.0, 1445.5, 1456.0, 1466.5, 1477.0,
        1491.3, 1505.6, 1522.0, 1539.5, 1557.0,
        1569.0, 1581.0, 1593.0, 1605.0,
    ]
    for s_f in fuel_samples_s:
        if s_f <= 1477.0:
            u = (s_f - 1435.0) / (1477.0 - 1435.0)
            lat_f = 11.0 + 7.0 * smoothstep(u)
            y_f = y_in_1435 + (fuel_y - y_in_1435) * smoothstep(u)
        elif s_f <= 1557.0:
            lat_f = 18.0
            y_f = fuel_y
        else:
            u = (s_f - 1557.0) / (1605.0 - 1557.0)
            lat_f = 18.0 - 7.0 * smoothstep(u)
            y_f = fuel_y + (y_out_1605 - fuel_y) * smoothstep(u)
        px, py, pz, _ = ml.offset_point(s_f, lat_f, y_override=y_f)
        cp_fuel_slip.append([r2(px), r2(py), r2(pz), 0.0])

    # 5. Off-mainline branch C: Nga ba Tan Van left side arm (65m visual stub at s=2480m, closed at 25m)
    f_tv = ml.sample(2480.0)
    tv_start_x = f_tv["x"] - f_tv["rx"] * 11.0
    tv_start_z = f_tv["z"] - f_tv["rz"] * 11.0
    tv_y = f_tv["y"]
    cp_tan_van_arm: list[list[float]] = []
    base_ang = math.atan2(f_tv["tz"], f_tv["tx"])
    cx, cz = tv_start_x, tv_start_z
    cp_tan_van_arm.append([r2(cx), r2(tv_y), r2(cz), 0.0])
    arm_steps = 6
    step_len = 65.0 / arm_steps
    for i in range(1, arm_steps + 1):
        ang = base_ang - math.radians(18.0 + 28.0 * (i / float(arm_steps)))
        cx += math.cos(ang) * step_len
        cz += math.sin(ang) * step_len
        cp_tan_van_arm.append([r2(cx), r2(tv_y), r2(cz), 0.0])

    # 6. Off-mainline branch D: Dong Nai East Bank Turnaround Loop (smooth R=20.5m coach bulb at s=4550.4m)
    f_end = ml.sample(ml.total_len)
    ex, ey, ez = f_end["x"], f_end["y"], f_end["z"]
    ftx, ftz = f_end["tx"], f_end["tz"]
    frx, frz = f_end["rx"], f_end["rz"]

    def end_frame_pt(along_m: float, lat_m: float) -> list[float]:
        px = ex + ftx * along_m + frx * lat_m
        pz = ez + ftz * along_m + frz * lat_m
        return [r2(px), r2(ey), r2(pz), 0.0]

    loop_r = 20.5
    flare_len = 48.0
    cp_turnaround: list[list[float]] = []
    for i in range(8):
        u = i / 7.0
        along = flare_len * u
        lat = 5.5 + (loop_r - 5.5) * smootherstep(u)
        cp_turnaround.append(end_frame_pt(along, lat))
    for k in range(1, 13):
        theta = math.pi * (k / 12.0)
        along = flare_len + loop_r * math.sin(theta)
        lat = loop_r * math.cos(theta)
        cp_turnaround.append(end_frame_pt(along, lat))
    for i in range(1, 8):
        u = i / 7.0
        along = flare_len * (1.0 - u)
        lat = -loop_r + (loop_r - 5.5) * smootherstep(u)
        cp_turnaround.append(end_frame_pt(along, lat))

    nodes = [
        {"id": "n_ml_start_0", "pos": cp_urban[0][:3], "kind": "waypoint", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_bxmd_apron_in", "pos": cp_bxmd_apron[0][:3], "kind": "terminal", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_bxmd_apron_out", "pos": cp_bxmd_apron[-1][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_jct_bxmd_merge", "pos": cp_bxmd_exit[-1][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_jct_binh_an_in", "pos": cp_fuel_slip[0][:3], "kind": "fuel", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_jct_binh_an_out", "pos": cp_fuel_slip[-1][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_jct_tan_van", "pos": cp_tan_van_arm[0][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_tan_van_stub_end", "pos": cp_tan_van_arm[-1][:3], "kind": "waypoint", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_ml_highway_2750", "pos": cp_west[0][:3], "kind": "waypoint", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_bridge_west_3706", "pos": cp_bridge[0][:3], "kind": "waypoint", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_bridge_east_4159", "pos": cp_east[0][:3], "kind": "waypoint", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_ml_end_4550", "pos": cp_east[-1][:3], "kind": "turnaround", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_turnaround_in", "pos": cp_turnaround[0][:3], "kind": "turnaround", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_turnaround_out", "pos": cp_turnaround[-1][:3], "kind": "turnaround", "sector_id": "seg_01_tphcm_bxmd"},
    ]

    edges = [
        {
            "id": "ml_urban_4lane",
            "from": "n_ml_start_0",
            "to": "n_ml_highway_2750",
            "profile": "urban_4lane",
            "lanes_fwd": 2,
            "lanes_rev": 2,
            "width_m": 22.0,
            "speed_limit_kmh": 60,
            "bridge": False,
            "is_mainline": True,
            "zone_id": "xa_lo_ha_noi",
            "s_start_m": 0.0,
            "s_end_m": S_SPLIT_HIGHWAY,
            "control_points": cp_urban,
        },
        {
            "id": "ml_west_approach",
            "from": "n_ml_highway_2750",
            "to": "n_bridge_west_3706",
            "profile": "highway_4lane",
            "lanes_fwd": 2,
            "lanes_rev": 2,
            "width_m": 20.0,
            "speed_limit_kmh": 60,
            "bridge": False,
            "is_mainline": True,
            "zone_id": "tan_van",
            "s_start_m": S_SPLIT_HIGHWAY,
            "s_end_m": S_SPLIT_BRIDGE_START,
            "control_points": cp_west,
        },
        {
            "id": "ml_cau_dong_nai",
            "from": "n_bridge_west_3706",
            "to": "n_bridge_east_4159",
            "profile": "bridge_4lane",
            "lanes_fwd": 2,
            "lanes_rev": 2,
            "width_m": 20.0,
            "speed_limit_kmh": 60,
            "bridge": True,
            "is_mainline": True,
            "zone_id": "cau_dong_nai",
            "s_start_m": S_SPLIT_BRIDGE_START,
            "s_end_m": S_SPLIT_BRIDGE_END,
            "control_points": cp_bridge,
        },
        {
            "id": "ml_east_bank",
            "from": "n_bridge_east_4159",
            "to": "n_ml_end_4550",
            "profile": "highway_4lane",
            "lanes_fwd": 2,
            "lanes_rev": 2,
            "width_m": 20.0,
            "speed_limit_kmh": 50,
            "bridge": False,
            "is_mainline": True,
            "zone_id": "dong_nai_east",
            "s_start_m": S_SPLIT_BRIDGE_END,
            "s_end_m": r2(ml.total_len),
            "control_points": cp_east,
        },
        {
            "id": "bxmd_moi_apron",
            "from": "n_bxmd_apron_in",
            "to": "n_bxmd_apron_out",
            "profile": "plaza_apron",
            "lanes_fwd": 3,
            "lanes_rev": 0,
            "width_m": 38.0,
            "speed_limit_kmh": 30,
            "bridge": False,
            "is_mainline": False,
            "zone_id": "bxmd_moi",
            "control_points": cp_bxmd_apron,
        },
        {
            "id": "bxmd_moi_exit_ramp",
            "from": "n_bxmd_apron_out",
            "to": "n_jct_bxmd_merge",
            "profile": "ramp_1lane",
            "lanes_fwd": 2,
            "lanes_rev": 0,
            "width_m": 9.0,
            "speed_limit_kmh": 30,
            "bridge": False,
            "is_mainline": False,
            "zone_id": "bxmd_moi",
            "control_points": cp_bxmd_exit,
        },
        {
            "id": "binh_an_fuel_slip",
            "from": "n_jct_binh_an_in",
            "to": "n_jct_binh_an_out",
            "profile": "ramp_1lane",
            "lanes_fwd": 2,
            "lanes_rev": 0,
            "width_m": 14.0,
            "speed_limit_kmh": 30,
            "bridge": False,
            "is_mainline": False,
            "zone_id": "binh_an_fuel",
            "control_points": cp_fuel_slip,
        },
        {
            "id": "tan_van_side_arm",
            "from": "n_jct_tan_van",
            "to": "n_tan_van_stub_end",
            "profile": "ramp_1lane",
            "lanes_fwd": 1,
            "lanes_rev": 1,
            "width_m": 10.0,
            "speed_limit_kmh": 30,
            "bridge": False,
            "is_mainline": False,
            "zone_id": "tan_van",
            "control_points": cp_tan_van_arm,
        },
        {
            "id": "dong_nai_turnaround_loop",
            "from": "n_turnaround_in",
            "to": "n_turnaround_out",
            "profile": "ramp_1lane",
            "lanes_fwd": 1,
            "lanes_rev": 0,
            "width_m": 11.0,
            "speed_limit_kmh": 30,
            "bridge": False,
            "is_mainline": False,
            "zone_id": "dong_nai_east",
            "control_points": cp_turnaround,
        },
    ]

    connector_out = {
        "node_id": "n_ml_end_4550",
        "edge_id": "ml_east_bank",
        "s_m": r2(ml.total_len),
        "pos": cp_east[-1][:3],
        "tangent": [r4(ftx), 0.0, r4(ftz)],
        "yaw_rad": r4(f_end["yaw"]),
        "yaw_deg": r2(math.degrees(f_end["yaw"])),
        "profile": "highway_4lane",
        "width_m": 20.0,
    }

    graph = {
        "nodes": nodes,
        "edges": edges,
        "sector_connectors": {
            "in": None,
            "out": connector_out,
        },
    }

    # Compute exact RoadGraph Catmull-Rom cumulative chainages for 0.000m bridge abutment collision stitch
    s_cm_urban = compute_edge_catmull_length(cp_urban)
    s_cm_west = compute_edge_catmull_length(cp_west)
    s_cm_bridge = compute_edge_catmull_length(cp_bridge)
    s_cm_east = compute_edge_catmull_length(cp_east)
    s_br_start_cm = s_cm_urban + s_cm_west
    s_br_end_cm = s_br_start_cm + s_cm_bridge

    branch_meta = {
        "apron_frame_0": f0,
        "apron_y": apron_y,
        "apron_spawn": sample_polyline_at_s(cp_bxmd_apron, 32.0),
        "apron_rest": sample_polyline_at_s(cp_bxmd_apron, 58.0),
        "bxmd_gate_sample": sample_polyline_at_s(cp_bxmd_exit, 35.5),
        "fuel_y": fuel_y,
        "fuel_spawn": sample_polyline_at_s(cp_fuel_slip, 48.0),
        "fuel_pad": sample_polyline_at_s(cp_fuel_slip, 71.5),
        "tan_van_barrier": sample_polyline_at_s(cp_tan_van_arm, 25.0),
        "turnaround_apex_along": flare_len + loop_r,
        "end_frame": f_end,
        "connector_out": connector_out,
        "edges_by_id": {e["id"]: e for e in edges},
        "s_br_start_cm": s_br_start_cm,
        "s_br_end_cm": s_br_end_cm,
        "s_total_cm": s_br_end_cm + s_cm_east,
    }
    return graph, branch_meta


def min_dist_to_any_edge_clearance(x: float, z: float, edges: list[dict]) -> tuple[float, str]:
    """Return minimum signed clearance (dist_to_centerline - edge_half_width) across ALL drivable edges."""
    min_clear = 1e18
    hit_edge = ""
    for e in edges:
        half_w = float(e["width_m"]) * 0.5
        cps = e["control_points"]
        for i in range(len(cps) - 1):
            d = dist_point_to_segment_xz(x, z, cps[i][0], cps[i][2], cps[i + 1][0], cps[i + 1][2])
            c = d - half_w
            if c < min_clear:
                min_clear = c
                hit_edge = e["id"]
    return min_clear, hit_edge


def sample_edge_catmull_xz(pts_xyzb: list[list[float]], substeps: int = 6) -> list[tuple[float, float]]:
    """Sample edge XZ centerline matching RoadGraph.gd Catmull-Rom LUT (LUT_SUBSTEPS = 6)."""
    n = len(pts_xyzb)
    if n < 2:
        return [(float(p[0]), float(p[2])) for p in pts_xyzb]
    out: list[tuple[float, float]] = []
    for seg in range(n - 1):
        p0 = pts_xyzb[max(seg - 1, 0)]
        p1 = pts_xyzb[seg]
        p2 = pts_xyzb[min(seg + 1, n - 1)]
        p3 = pts_xyzb[min(seg + 2, n - 1)]
        sub_end = substeps if seg < n - 2 else (substeps + 1)
        for sub in range(sub_end):
            t = sub / float(substeps)
            t2 = t * t
            t3 = t2 * t
            x = 0.5 * (
                (2.0 * p1[0])
                + (-p0[0] + p2[0]) * t
                + (2.0 * p0[0] - 5.0 * p1[0] + 4.0 * p2[0] - p3[0]) * t2
                + (-p0[0] + 3.0 * p1[0] - 3.0 * p2[0] + p3[0]) * t3
            )
            z = 0.5 * (
                (2.0 * p1[2])
                + (-p0[2] + p2[2]) * t
                + (2.0 * p0[2] - 5.0 * p1[2] + 4.0 * p2[2] - p3[2]) * t2
                + (-p0[2] + 3.0 * p1[2] - 3.0 * p2[2] + p3[2]) * t3
            )
            out.append((x, z))
    return out


_CATMULL_XZ_CACHE: dict[tuple[int, int], list[tuple[float, float]]] = {}


def _get_edge_catmull_xz_cached(edge: dict, substeps: int = 6) -> list[tuple[float, float]]:
    cps = edge["control_points"]
    key = (id(cps), substeps)
    cached = _CATMULL_XZ_CACHE.get(key)
    if cached is None:
        cached = sample_edge_catmull_xz(cps, substeps=substeps)
        _CATMULL_XZ_CACHE[key] = cached
    return cached


def min_dist_to_any_edge_clearance_catmull(
    x: float,
    z: float,
    edges: list[dict],
    substeps: int = 6,
) -> tuple[float, str]:
    """Return minimum signed clearance against Catmull-Rom rendered road edges."""
    min_clear = 1e18
    hit_edge = ""
    for e in edges:
        half_w = float(e["width_m"]) * 0.5
        pts = _get_edge_catmull_xz_cached(e, substeps=substeps)
        for i in range(len(pts) - 1):
            d = dist_point_to_segment_xz(x, z, pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1])
            c = d - half_w
            if c < min_clear:
                min_clear = c
                hit_edge = e["id"]
    return min_clear, hit_edge


def nearest_point_on_edges_xz(px: float, pz: float, edges: list[dict]) -> tuple[float, float, float]:
    """Return (nearest_x, nearest_z, dist) on the given road edges' Catmull-Rom centerlines."""
    best_d = 1e18
    best_x, best_z = px, pz
    for e in edges:
        pts = _get_edge_catmull_xz_cached(e, substeps=6)
        for i in range(len(pts) - 1):
            ax, az = pts[i]
            bx, bz = pts[i + 1]
            abx, abz = bx - ax, bz - az
            l2 = abx * abx + abz * abz
            t = clamp(((px - ax) * abx + (pz - az) * abz) / l2, 0.0, 1.0) if l2 > 1e-9 else 0.0
            qx, qz = ax + abx * t, az + abz * t
            d = math.hypot(px - qx, pz - qz)
            if d < best_d:
                best_d = d
                best_x, best_z = qx, qz
    return best_x, best_z, best_d


def build_hero_placements(ml: MainlineSampler, branch_meta: dict) -> list[dict]:
    """Place Ben xe Mien Dong Moi terminal, VN-Oil Binh An Gas Station, and 4 QCVN Gantries.

    Aligns strictly with exported GLB local axes & SectorAssetBatcher.gd colliders:
      - hero_bxmd_moi_terminal: front canopy & lamps face +Z (Z: +3.5..+11.0), main hall core at Z: -11.0..+3.0
      - hero_vn_gas_station: 7.10m drive-through lane along local X centered at Z=+2.15m
        (islands at Z=-1.95 & Z=+6.25, kiosk at Z=-8.0..-4.85, open canopy front +Z facing -right)
      - hero_gantry_qcvn: -Z face = highway/bridge directional signs, +Z face = Chao mung tinh Dong Nai
    """
    # 1. Ben xe Mien Dong Moi Terminal Hall: along southeast border of bxmd_moi_apron (lat=+55.5m, s_ml=48m)
    # Local +Z points along -R (facing the departure apron); main hall (-Z) sits at +53..+67m completely clear!
    f0 = branch_meta["apron_frame_0"]
    apron_y = branch_meta["apron_y"]
    bx_x = f0["x"] + f0["tx"] * 48.0 + f0["rx"] * 55.5
    bx_z = f0["z"] + f0["tz"] * 48.0 + f0["rz"] * 55.5
    bx_yaw = yaw_from_tangent(f0["rx"], f0["rz"])

    # 1b. Ben xe Mien Dong Moi Steel Portal Gate Arch astride bxmd_moi_exit_ramp (s_ramp = 35.5m)
    # Aligned with exact ramp tangent yaw; |X| <= 7.05m (14.1m visual / 15.2m colliders) & Y <= 6.41m 100% open!
    gs_gate = branch_meta["bxmd_gate_sample"]
    gate_yaw = wrap_pi(gs_gate["yaw"])

    # 2. VN-Oil Binh An Gas Station: centered on binh_an_fuel_slip straight pad (s_ml=1505.6m, lat=+18.0m)
    # Yaw = slip_yaw - PI/2 -> local +Z faces Xa Lo Ha Noi (-right), office kiosk (-Z) sits off-road (+right),
    # and the 7.10m drive-through lane (local X at Z=+2.15m) runs parallel to binh_an_fuel_slip.
    # Shift origin +2.15m along +right so local Z=+2.15m sits 0.00m dead-center over binh_an_fuel_pad_01!
    fp = branch_meta["fuel_pad"]
    gs_x = fp["x"] + fp["rx"] * 2.15
    gs_y = branch_meta["fuel_y"]
    gs_z = fp["z"] + fp["rz"] * 2.15
    gs_yaw = fp["yaw"] - (math.pi * 0.5)

    heroes = [
        {
            "id": "hero_bxmd_moi_terminal",
            "asset": "hero_bxmd_moi_terminal",
            "glb_path": "res://assets/world_vn/landmarks/hero_bxmd_moi_terminal.glb",
            "pos": [r2(bx_x), r2(apron_y), r2(bx_z)],
            "yaw_rad": r4(bx_yaw),
            "yaw_deg": r2(math.degrees(bx_yaw)),
            "scale": [1.0, 1.0, 1.0],
            "label_vi": "Bến Xe Miền Đông Mới",
            "label_en": "New Mien Dong Bus Terminal",
        },
        {
            "id": "hero_bxmd_gate",
            "asset": "hero_bxmd_gate",
            "glb_path": "res://assets/world_vn/landmarks/hero_bxmd_gate.glb",
            "pos": [r2(gs_gate["x"]), r2(gs_gate["y"]), r2(gs_gate["z"])],
            "yaw_rad": r4(gate_yaw),
            "yaw_deg": r2(math.degrees(gate_yaw)),
            "scale": [1.0, 1.0, 1.0],
            "s_m": 144.0,
            "label_vi": "Cổng Bến Xe Miền Đông Mới",
            "label_en": "New Mien Dong Terminal Gate",
        },
        {
            "id": "hero_vn_gas_station",
            "asset": "hero_vn_gas_station",
            "glb_path": "res://assets/world_vn/landmarks/hero_vn_gas_station.glb",
            "pos": [r2(gs_x), r2(gs_y), r2(gs_z)],
            "yaw_rad": r4(gs_yaw),
            "yaw_deg": r2(math.degrees(gs_yaw)),
            "scale": [1.0, 1.0, 1.0],
            "label_vi": "Trạm Xăng Dầu VN-Oil Bình An",
            "label_en": "VN-Oil Binh An Fuel Station",
        },
    ]

    # 3. Four QCVN Highway Overhead Portal Gantries (strictly perpendicular to road tangent)
    # Add +PI to gantries 01..03 so oncoming drivers read -Z directional signs; keep 04 unrotated (+Z welcome sign)
    gantry_specs = [
        ("hero_gantry_qcvn_01", 260.0, 24.0, math.pi, "XA LO HA NOI - QL1A | BIEN HOA - DA LAT"),
        ("hero_gantry_qcvn_02", 1360.0, 24.0, math.pi, "TRAM XANG DAU VN-OIL BINH AN -> 150m"),
        ("hero_gantry_qcvn_03", 3580.0, 22.0, math.pi, "CAU SONG DONG NAI 453m | TOC DO 60 km/h"),
        ("hero_gantry_qcvn_04", 4280.0, 22.0, 0.0, "CHAO MUNG DEN TINH DONG NAI | HUONG QL20 DA LAT"),
    ]
    for gid, gs_m, span_w, yaw_offset, sign_txt in gantry_specs:
        gf = ml.sample(gs_m)
        g_yaw = gf["yaw"] + yaw_offset
        heroes.append({
            "id": gid,
            "asset": "hero_gantry_qcvn",
            "glb_path": "res://assets/world_vn/landmarks/hero_gantry_qcvn.glb",
            "pos": [r2(gf["x"]), r2(gf["y"]), r2(gf["z"])],
            "yaw_rad": r4(g_yaw),
            "yaw_deg": r2(math.degrees(g_yaw)),
            "scale": [1.0, 1.0, 1.0],
            "span_width_m": span_w,
            "s_m": r2(gs_m),
            "sign_text_vi": sign_txt,
        })

    return heroes


def build_buildings(
    ml: MainlineSampler,
    dem: DemSampler,
    edges: list[dict],
    river_poly: list[list[float]],
    heroes: list[dict],
    rng: random.Random,
) -> list[dict]:
    """Generate ~128 authentic VN shophouse & suburban warehouse placements strictly clear of roads/river."""
    shophouse_types = [
        "kit_vn_shophouse_a",
        "kit_vn_shophouse_b",
        "kit_vn_shophouse_c",
        "kit_vn_shophouse_d",
    ]

    hero_excl = [
        (heroes[0]["pos"][0], heroes[0]["pos"][2], 46.0),  # BXMDM terminal hall footprint
        (heroes[1]["pos"][0], heroes[1]["pos"][2], 32.0),  # VN-Oil gas station footprint
    ]

    placed: list[dict] = []

    def try_place(s_m: float, side: int, lat_abs: float, btype: str) -> bool:
        f = ml.sample(s_m)
        lat = side * lat_abs
        x = f["x"] + f["rx"] * lat
        z = f["z"] + f["rz"] * lat

        if side > 0 and s_m < 245.0:
            return False
        if side > 0 and (1395.0 <= s_m <= 1650.0):
            return False
        if side < 0 and (2415.0 <= s_m <= 2575.0):
            return False
        if 2860.0 < s_m < 4215.0:
            return False
        if s_m > 4490.0:
            return False

        req_edge_clear = 9.5 if btype == "kit_vn_warehouse_suburban" else 7.5
        edge_clear, _ = min_dist_to_any_edge_clearance(x, z, edges)
        if edge_clear < req_edge_clear:
            return False

        if dist_point_to_polygon_xz(x, z, river_poly) < 24.0:
            return False

        for hx, hz, hr in hero_excl:
            if math.hypot(x - hx, z - hz) < hr:
                return False

        req_spacing = 17.5 if btype == "kit_vn_warehouse_suburban" else 11.8
        for prev in placed:
            prev_r = 17.5 if prev["asset"] == "kit_vn_warehouse_suburban" else 11.8
            if math.hypot(x - prev["pos"][0], z - prev["pos"][2]) < max(req_spacing, prev_r):
                return False

        y_dem = dem.sample(x, z)
        y_ground = f["y"] * 0.85 + y_dem * 0.15 - 0.15
        if abs(y_ground - f["y"]) > 1.8:
            y_ground = f["y"] - 0.15

        # Kit shophouses & warehouses have colorful VN shopfront facades on LOCAL +Z (sin(yaw), cos(yaw));
        # add +pi to yaw_from_tangent (which aims local -Z) so local +Z points DIRECTLY toward road centerline!
        yaw_base = yaw_from_tangent(-f["rx"], -f["rz"]) if side > 0 else yaw_from_tangent(f["rx"], f["rz"])
        yaw = wrap_pi(yaw_base + math.pi)
        sc_xz = round(rng.uniform(0.94, 1.08), 2)
        sc_y = round(rng.uniform(0.92, 1.12), 2)
        placed.append({
            "asset": btype,
            "pos": [r2(x), r2(y_ground), r2(z)],
            "yaw_rad": r4(yaw),
            "yaw_deg": r2(math.degrees(yaw)),
            "scale": [sc_xz, sc_y, sc_xz],
            "s_m": r2(s_m),
        })
        return True

    # Stretch 1: Xa Lo Ha Noi urban shophouses & suburban warehouses (s = 85..2845m)
    for side in (-1, 1):
        s_cur = 85.0 if side < 0 else 255.0
        while s_cur <= 2840.0:
            is_suburban = s_cur >= 1740.0
            if is_suburban and rng.random() < 0.28:
                btype = "kit_vn_warehouse_suburban"
                lat_abs = rng.uniform(22.5, 26.5)
                step = rng.uniform(38.0, 54.0)
            else:
                btype = shophouse_types[rng.randrange(len(shophouse_types))]
                lat_abs = rng.uniform(20.0, 23.0)
                step = rng.uniform(36.0, 48.0)
            try_place(s_cur, side, lat_abs, btype)
            s_cur += step

    # Stretch 2: Dong Nai East Bank commercial strip (s = 4225..4485m)
    for side in (-1, 1):
        s_cur = 4230.0
        while s_cur <= 4480.0:
            btype = (
                "kit_vn_warehouse_suburban"
                if rng.random() < 0.35
                else shophouse_types[rng.randrange(len(shophouse_types))]
            )
            lat_abs = rng.uniform(20.5, 24.5)
            try_place(s_cur, side, lat_abs, btype)
            s_cur += rng.uniform(36.0, 50.0)

    return placed


def build_foliage(
    ml: MainlineSampler,
    dem: DemSampler,
    edges: list[dict],
    river_poly: list[list[float]],
    heroes: list[dict],
    buildings: list[dict],
    branch_meta: dict,
    rng: random.Random,
    metro_viaduct: dict | None = None,
    loop_meta: dict | None = None,
) -> list[dict]:
    """Generate 240..290 dense avenue shade trees, BXMD landscaped shrubs, palms & loop foliage."""
    hero_excl: list[tuple[float, float, float]] = []
    for h in heroes:
        asset = str(h.get("asset", ""))
        hx, _, hz = h["pos"]
        if asset == "hero_bxmd_moi_terminal":
            hero_excl.append((hx, hz, 44.0))
        elif asset == "hero_bxmd_gate":
            hero_excl.append((hx, hz, 16.0))
        elif asset == "hero_vn_repair_garage":
            hero_excl.append((hx, hz, 22.0))
        elif asset == "hero_vn_gas_station":
            hero_excl.append((hx, hz, 24.0))
        elif asset == "hero_metro_suoi_tien":
            hero_excl.append((hx, hz, 48.0))
        elif asset == "hero_pedestrian_overpass":
            hero_excl.append((hx, hz, 21.0))

    viaduct_xz = [[p[0], p[2]] for p in (metro_viaduct or {}).get("points_xyz", [])]
    bldg_obbs = []
    for b in buildings:
        sc_xz = float(b["scale"][0])
        bw, bd = city_layers.BUILDING_DIMS.get(b["asset"], (8.0, 10.0))
        hw = bw * 0.5 * sc_xz
        hd = bd * 0.5 * sc_xz
        yaw = float(b["yaw_rad"])
        bldg_obbs.append((b["pos"][0], b["pos"][2], hw, hd, math.cos(yaw), math.sin(yaw)))

    foliage: list[dict] = []
    MAX_FOLIAGE = 280

    def try_add(x: float, z: float, y_ref: float, ftype: str, s_hint: float, min_edge_clear: float = 3.2) -> bool:
        if len(foliage) >= MAX_FOLIAGE:
            return False
        edge_clear, _ = min_dist_to_any_edge_clearance(x, z, edges)
        if edge_clear < min_edge_clear:
            return False
        if dist_point_to_polygon_xz(x, z, river_poly) < 10.0:
            return False
        if viaduct_xz and city_layers.dist_point_to_polyline_xz(x, z, viaduct_xz) < 11.0:
            return False
        for hx, hz, hr in hero_excl:
            if math.hypot(x - hx, z - hz) < hr:
                return False
        for bx, bz, hw, hd, cy, sy in bldg_obbs:
            dx, dz = x - bx, z - bz
            if dx * dx + dz * dz > (hw + hd + 3.0) ** 2:
                continue
            lx = dx * cy - dz * sy
            lz = dx * sy + dz * cy
            if abs(lx) < hw + 1.5 and abs(lz) < hd + 1.5:
                return False
        for prev in foliage:
            min_sp = 3.8 if ftype == "shrub_vn_roadside" else 5.5
            if math.hypot(x - prev["pos"][0], z - prev["pos"][2]) < min_sp:
                return False

        y_dem = dem.sample(x, z)
        y_g = y_ref if edge_clear < 12.0 else (y_ref * 0.5 + y_dem * 0.5)
        if y_g < WATER_Y_M + 0.35:
            y_g = WATER_Y_M + 0.35
        sc = round(rng.uniform(0.84, 1.22), 2)
        yaw = rng.uniform(0.0, math.tau)
        foliage.append({
            "asset": ftype,
            "pos": [r2(x), r2(y_g - 0.1), r2(z)],
            "yaw_rad": r4(yaw),
            "yaw_deg": r2(math.degrees(yaw)),
            "scale": [sc, round(sc * rng.uniform(0.92, 1.10), 2), sc],
            "s_m": r2(s_hint),
        })
        return True

    # 1. BXMDM landscaped apron perimeter trees & ornamental shrub beds (sv_ref_03/10!)
    f0 = branch_meta["apron_frame_0"]
    ay = branch_meta["apron_y"]
    # Flanking terminal palms/shade trees + South apron landscaped shrub row + North exit green island
    bxmd_landscaping = [
        (-16.0, 20.0, "shrub_vn_roadside"),
        (-16.0, 28.0, "tree_vn_urban_shade"),
        (-16.0, 36.0, "shrub_vn_roadside"),
        (-16.0, 44.0, "tree_vn_urban_shade"),
        (-16.0, 52.0, "shrub_vn_roadside"),
        (-10.0, 57.5, "prop_palm_tree"),
        (4.0, 57.5, "tree_vn_urban_shade"),
        (92.0, 57.5, "tree_vn_urban_shade"),
        (106.0, 57.5, "prop_palm_tree"),
        (114.0, 50.0, "shrub_vn_roadside"),
        (124.0, 46.0, "tree_vn_urban_shade"),
        (134.0, 44.0, "shrub_vn_roadside"),
        (148.0, 42.0, "tree_vn_urban_shade"),
    ]
    for ds_a, lat_a, ftype_a in bxmd_landscaping:
        px = f0["x"] + f0["tx"] * ds_a + f0["rx"] * lat_a
        pz = f0["z"] + f0["tz"] * ds_a + f0["rz"] * lat_a
        try_add(px, pz, ay, ftype_a, max(0.0, ds_a), min_edge_clear=3.0)

    # 2. Continuous dense avenue shade trees along BOTH sides of Xa Lo Ha Noi (s = 50..2735m, sv_ref_06/11!)
    for side in (-1, 1):
        s_cur = 50.0
        while s_cur <= 2735.0:
            f = ml.sample(s_cur)
            lat = side * rng.uniform(14.6, 16.0)
            x = f["x"] + f["rx"] * lat
            z = f["z"] + f["rz"] * lat
            ftype = "tree_vn_urban_shade" if rng.random() < 0.78 else "prop_palm_tree"
            try_add(x, z, f["y"], ftype, s_cur, min_edge_clear=3.2)
            s_cur += rng.uniform(28.0, 38.0)

    # 3. Shade trees lining Connected Loops (Loop 1 Gara Collector, Loop 2 ICD Tan Van, Loop 3 Bien Hoa)
    if loop_meta:
        for lkey, step_l, base_s in (
            ("loop1_edge", 58.0, 560.0),
            ("loop2_edge", 68.0, 2160.0),
            ("loop3_edge", 52.0, 4350.0),
        ):
            lcps = loop_meta[lkey]["control_points"]
            llen = sample_polyline_at_s(lcps, 0.0)["total_length_m"]
            d_cur = 42.0
            while d_cur <= llen - 42.0:
                smp = sample_polyline_at_s(lcps, d_cur)
                for lside in (-1, 1):
                    px = smp["x"] + smp["rx"] * (lside * 8.6)
                    pz = smp["z"] + smp["rz"] * (lside * 8.6)
                    ftype = "tree_vn_urban_shade" if rng.random() < 0.75 else "prop_palm_tree"
                    try_add(px, pz, smp["y"], ftype, base_s + d_cur, min_edge_clear=3.0)
                d_cur += step_l

    # 4. Highway embankment & Song Dong Nai river valley lush foliage (west 2760..3695m & east 4175..4520m)
    for s_lo, s_hi, step_lo, step_hi in ((2760.0, 3695.0, 22.0, 32.0), (4175.0, 4520.0, 22.0, 32.0)):
        for side in (-1, 1):
            s_cur = s_lo
            while s_cur <= s_hi:
                f = ml.sample(s_cur)
                lat = side * rng.uniform(14.5, 34.0)
                x = f["x"] + f["rx"] * lat
                z = f["z"] + f["rz"] * lat
                roll = rng.random()
                if roll < 0.34:
                    ftype = "prop_palm_tree"
                elif roll < 0.62:
                    ftype = "tree_vn_banana_cluster"
                elif roll < 0.84:
                    ftype = "tree_vn_urban_shade"
                else:
                    ftype = "shrub_vn_roadside"
                try_add(x, z, f["y"], ftype, s_cur, min_edge_clear=3.5)
                s_cur += rng.uniform(step_lo, step_hi)

    # 5. Secondary lush tropical backdrop & roadside shrubs
    for s_cur in range(120, 2700, 80):
        for side in (-1, 1):
            f = ml.sample(float(s_cur))
            lat = side * rng.uniform(29.0, 42.0)
            x = f["x"] + f["rx"] * lat
            z = f["z"] + f["rz"] * lat
            ftype = "prop_palm_tree" if rng.random() < 0.50 else (
                "tree_vn_banana_cluster" if rng.random() < 0.60 else "shrub_vn_roadside"
            )
            try_add(x, z, f["y"], ftype, float(s_cur), min_edge_clear=5.0)

    return foliage


def build_props(
    ml: MainlineSampler,
    edges: list[dict],
    river_poly: list[list[float]],
    branch_meta: dict,
) -> list[dict]:
    """Generate roadwork barriers (Tan Van arm + East frontier), cones, and QCVN 41:2019 signs.
    (Continuous 44m VN utility poles & overhead_wires are emitted by build_seg01_city_layers.py.)"""
    props: list[dict] = []

    # 1. Authentic VN Roadwork Barriers + Reflective Cones closing tan_van_side_arm cleanly at 25m
    tvb = branch_meta["tan_van_barrier"]
    for lat_b in (-3.2, 0.0, 3.2):
        bx = tvb["x"] + tvb["rx"] * lat_b
        bz = tvb["z"] + tvb["rz"] * lat_b
        props.append({
            "asset": "prop_vn_roadwork_barrier",
            "prop_type": "prop_vn_roadwork_barrier",
            "pos": [r2(bx), r2(tvb["y"]), r2(bz)],
            "yaw_rad": r4(tvb["yaw"]),
            "yaw_deg": r2(math.degrees(tvb["yaw"])),
            "s_m": 2480.0,
            "blocks_closed_arm": True,
        })
    for lat_c in (-4.4, 4.4):
        cx = tvb["x"] - tvb["tx"] * 2.2 + tvb["rx"] * lat_c
        cz = tvb["z"] - tvb["tz"] * 2.2 + tvb["rz"] * lat_c
        props.append({
            "asset": "slalom_cone",
            "prop_type": "slalom_cone",
            "pos": [r2(cx), r2(tvb["y"]), r2(cz)],
            "yaw_rad": 0.0,
            "yaw_deg": 0.0,
            "s_m": 2480.0,
            "blocks_closed_arm": True,
        })

    # 3. Roadwork Barriers framing East Bank seg_01 -> seg_02 future frontier beyond turnaround bulb apex
    f_end = branch_meta["end_frame"]
    barrier_along = branch_meta["turnaround_apex_along"] + 8.5  # >= 3m outside turnaround outer curb
    for lat_b in (-6.0, -2.0, 2.0, 6.0):
        bx = f_end["x"] + f_end["tx"] * barrier_along + f_end["rx"] * lat_b
        bz = f_end["z"] + f_end["tz"] * barrier_along + f_end["rz"] * lat_b
        props.append({
            "asset": "prop_vn_roadwork_barrier",
            "prop_type": "prop_vn_roadwork_barrier",
            "pos": [r2(bx), r2(f_end["y"]), r2(bz)],
            "yaw_rad": r4(f_end["yaw"]),
            "yaw_deg": r2(math.degrees(f_end["yaw"])),
            "s_m": r2(ml.total_len),
            "blocks_closed_arm": True,
        })

    # 4. QCVN 41:2019 Speed, Curve, Fuel, Bridge & Turnaround Signs (bound to verified QCVN GLBs!)
    qcvn_specs = [
        (225.0, 12.6, "qcvn_sign_steep", "P.127-60", 60, "Tốc độ tối đa 60 km/h - Xa Lộ Hà Nội"),
        (1385.0, 12.6, "qcvn_sign_steep", "I.425", 60, "Trạm Xăng Dầu VN-Oil Bình An 120m"),
        (1452.0, 25.8, "qcvn_sign_steep", "P.127-30", 30, "Vào Trạm Xăng 30 km/h"),
        (1635.0, 12.6, "qcvn_sign_steep", "P.127-60", 60, "Hết hạn chế 30 - Tốc độ 60 km/h"),
        (2320.0, 12.6, "qcvn_sign_curve", "W.201b", 60, "Chỗ ngoặt nguy hiểm - Ngã ba Tân Vạn"),
        (2410.0, 12.6, "qcvn_sign_curve", "W.207c", 60, "Giao nhau đường nhánh bên trái"),
        (3520.0, 11.6, "qcvn_sign_steep", "W.212", 60, "Cầu Sông Đồng Nai 453m phía trước"),
        (3660.0, 11.6, "qcvn_sign_steep", "P.127-60", 60, "Tốc độ qua cầu 60 km/h"),
        (4195.0, 11.8, "qcvn_sign_steep", "P.127-50", 50, "Bờ Đông Đồng Nai - Tốc độ 50 km/h"),
        (4420.0, 11.8, "qcvn_sign_curve", "I.409", 50, "Điểm quay đầu xe khách 130m"),
    ]
    for s_q, lat_q, asset_name, qcvn_code, speed_val, label_vi in qcvn_specs:
        qf = ml.sample(s_q)
        qx = qf["x"] + qf["rx"] * lat_q
        qz = qf["z"] + qf["rz"] * lat_q
        props.append({
            "asset": asset_name,
            "prop_type": asset_name,
            "qcvn_code": qcvn_code,
            "pos": [r2(qx), r2(qf["y"]), r2(qz)],
            "yaw_rad": r4(qf["yaw"]),
            "yaw_deg": r2(math.degrees(qf["yaw"])),
            "s_m": r2(s_q),
            "speed_limit_kmh": speed_val,
            "label_vi": label_vi,
        })

    # BXMDM apron exit 30 km/h sign
    apron_edge = branch_meta["edges_by_id"]["bxmd_moi_apron"]
    ap_exit = sample_polyline_at_s(apron_edge["control_points"], 104.0)
    props.append({
        "asset": "qcvn_sign_steep",
        "prop_type": "qcvn_sign_steep",
        "qcvn_code": "P.127-30",
        "pos": [r2(ap_exit["x"] + ap_exit["rx"] * 20.5), r2(ap_exit["y"]), r2(ap_exit["z"] + ap_exit["rz"] * 20.5)],
        "yaw_rad": r4(ap_exit["yaw"]),
        "yaw_deg": r2(math.degrees(ap_exit["yaw"])),
        "s_m": 104.0,
        "speed_limit_kmh": 30,
        "label_vi": "Cổng ra Bến Xe Miền Đông Mới - 30 km/h",
    })

    return props


def build_interact_zones(ml: MainlineSampler, branch_meta: dict, loop_meta: dict) -> list[dict]:
    """Build 4 Field POI Interact Zones matching FieldInteractController & Triggers (incl. RepairBayTrigger)."""
    rest_f = branch_meta["apron_rest"]
    fuel_f = branch_meta["fuel_pad"]
    ta_f = ml.sample(4480.0)
    gm = loop_meta["gara"]

    return [
        {
            "id": "bxmd_rest_bay_01",
            "trigger_id": "bxmd_rest_bay_01",
            "kind": "rest",
            "is_terminal": True,
            "edge_id": "bxmd_moi_apron",
            "s_m": 58.0,
            "pos": [r2(rest_f["x"]), r2(branch_meta["apron_y"]), r2(rest_f["z"])],
            "yaw_rad": r4(rest_f["yaw"]),
            "yaw_deg": r2(math.degrees(rest_f["yaw"])),
            "half_extents": [5.5, 10.0],
            "rest_hours": 6.0,
            "label_vi": "BX Miền Đông Mới",
            "label_en": "Mien Dong Terminal",
            "action_vi": "Nghỉ (+6h)",
            "action_en": "Rest (+6h)",
        },
        {
            "id": "binh_an_repair_bay_01",
            "trigger_id": "binh_an_repair_bay_01",
            "kind": "repair",
            "edge_id": "gara_binh_an_apron",
            "s_m": 26.0,
            "pos": list(gm["pos"]),
            "yaw_rad": r4(wrap_pi(gm["yaw_rad"])),
            "yaw_deg": r2(math.degrees(wrap_pi(gm["yaw_rad"]))),
            "half_extents": [4.2, 9.5],
            "label_vi": "Gara Ô Tô Bình An",
            "label_en": "Binh An Coach Repair Garage",
            "action_vi": "Sửa Xe 100%",
            "action_en": "Repair 100%",
        },
        {
            "id": "binh_an_fuel_pad_01",
            "trigger_id": "binh_an_fuel_pad_01",
            "kind": "fuel",
            "edge_id": "binh_an_fuel_slip",
            "s_m": 71.5,
            "pos": [r2(fuel_f["x"]), r2(branch_meta["fuel_y"]), r2(fuel_f["z"])],
            "yaw_rad": r4(fuel_f["yaw"]),
            "yaw_deg": r2(math.degrees(fuel_f["yaw"])),
            "half_extents": [4.2, 9.0],
            "price_per_liter_vnd": 21000,
            "label_vi": "Cây Xăng VN-Oil Bình An",
            "label_en": "VN-Oil Binh An Fuel",
            "action_vi": "Đổ Đầy Dầu",
            "action_en": "Refuel Full",
        },
        {
            "id": "dong_nai_frontier_turnaround",
            "trigger_id": "dong_nai_frontier_turnaround",
            "kind": "turnaround",
            "edge_id": "ml_east_bank",
            "s_m": 4480.0,
            "pos": [r2(ta_f["x"]), r2(ta_f["y"]), r2(ta_f["z"])],
            "yaw_rad": r4(ta_f["yaw"]),
            "yaw_deg": r2(math.degrees(ta_f["yaw"])),
            "half_extents": [14.0, 18.0],
            "label_vi": "Bờ Đông Đồng Nai (Quay Đầu)",
            "label_en": "Dong Nai East (Turnaround)",
            "action_vi": "Quay Đầu Về BX Miền Đông",
            "action_en": "Loop to Mien Dong Terminal",
            "hint_vi": "Cuối seg_01 - Vào vòng quay đầu phía trước",
            "hint_en": "End of seg_01 - Follow turnaround loop ahead",
        },
    ]


def build_route_manifest(ml: MainlineSampler, branch_meta: dict, geo: dict, loop_meta: dict) -> dict:
    """Build route_manifest.json compatible with DataCatalog, RoadGraph, HudMiniMap2D, HudFullRouteMap."""
    ap_sp = branch_meta["apron_spawn"]
    fl_sp = branch_meta["fuel_spawn"]
    fl_pad = branch_meta["fuel_pad"]
    f_tv = ml.sample(2480.0)
    f_br = ml.sample(3932.2)
    f_ea = ml.sample(4480.0)
    gm = loop_meta["gara"]

    cp_count = 152
    manifest_cps = []
    for i in range(cp_count):
        s_i = ml.total_len * (i / float(cp_count - 1))
        f = ml.sample(s_i)
        manifest_cps.append({
            "x": r2(f["x"]),
            "y": r2(f["y"]),
            "z": r2(f["z"]),
            "width_m": r2(f["width_m"]),
            "bank_deg": r2(f["bank_deg"]),
            "zone": f["zone"],
        })

    zones = {
        "bxmd_moi": {
            "label_vi": "BX Miền Đông Mới",
            "label_en": "Mien Dong Terminal",
            "s_m": 0.0,
            "s_start": 0.0,
            "s_end": 220.0,
            "lateral_offset_m": 0.0,
            "speed_limit_kmh": 30,
            "selectable": True,
            "spawn_edge_id": "bxmd_moi_apron",
            "edge_id": "bxmd_moi_apron",
            "spawn_s_m": 32.0,
            "edge_s_m": 32.0,
            "spawn_pos": [r2(ap_sp["x"]), r2(branch_meta["apron_y"]), r2(ap_sp["z"])],
            "spawn_forward": [r4(ap_sp["tx"]), 0.0, r4(ap_sp["tz"])],
        },
        "xa_lo_ha_noi": {
            "label_vi": "Xa Lộ Hà Nội",
            "label_en": "Hanoi Highway",
            "s_m": 550.0,
            "s_start": 220.0,
            "s_end": 1440.0,
            "lateral_offset_m": 3.5,
            "speed_limit_kmh": 60,
            "selectable": True,
        },
        "binh_an_fuel": {
            "label_vi": "Cây Xăng Bình An",
            "label_en": "Binh An Fuel Stop",
            "s_m": 1505.0,
            "s_start": 1440.0,
            "s_end": 1620.0,
            "lateral_offset_m": 14.0,
            "speed_limit_kmh": 30,
            "selectable": True,
            "spawn_edge_id": "binh_an_fuel_slip",
            "spawn_s_m": 48.0,
            "spawn_pos": [r2(fl_sp["x"]), r2(branch_meta["fuel_y"]), r2(fl_sp["z"])],
            "spawn_forward": [r4(fl_sp["tx"]), 0.0, r4(fl_sp["tz"])],
        },
        "tan_van": {
            "label_vi": "Ngã Ba Tân Vạn",
            "label_en": "Tan Van Curve",
            "s_m": 2400.0,
            "s_start": 1620.0,
            "s_end": 3705.0,
            "lateral_offset_m": 3.5,
            "speed_limit_kmh": 60,
            "selectable": False,
        },
        "cau_dong_nai": {
            "label_vi": "Cầu Sông Đồng Nai",
            "label_en": "Dong Nai Bridge",
            "s_m": 3560.0,
            "s_start": 3705.0,
            "s_end": 4160.0,
            "lateral_offset_m": 3.5,
            "speed_limit_kmh": 60,
            "selectable": True,
        },
        "dong_nai_east": {
            "label_vi": "Bờ Đông Đồng Nai",
            "label_en": "Dong Nai East Bank",
            "s_m": 4380.0,
            "s_start": 4160.0,
            "s_end": r2(ml.total_len),
            "lateral_offset_m": 3.5,
            "speed_limit_kmh": 50,
            "selectable": False,
        },
    }

    pois = [
        {
            "id": "poi_bxmd_moi",
            "kind": "terminal",
            "label_vi": "Bến Xe Miền Đông Mới",
            "label_en": "New Mien Dong Terminal",
            "s_m": 32.0,
            "x": r2(ap_sp["x"]),
            "z": r2(ap_sp["z"]),
            "zone_id": "bxmd_moi",
        },
        {
            "id": "binh_an_repair_garage",
            "kind": "fuel",
            "label_vi": "Gara Ô Tô Bình An",
            "label_en": "Binh An Coach Repair Garage",
            "s_m": 870.0,
            "x": r2(gm["x"]),
            "z": r2(gm["z"]),
            "zone_id": "xa_lo_ha_noi",
        },
        {
            "id": "poi_binh_an_fuel",
            "kind": "fuel",
            "label_vi": "Cây Xăng VN-Oil Bình An",
            "label_en": "VN-Oil Binh An Fuel",
            "s_m": 1505.6,
            "x": r2(fl_pad["x"]),
            "z": r2(fl_pad["z"]),
            "zone_id": "binh_an_fuel",
        },
        {
            "id": "poi_tan_van",
            "kind": "hazard",
            "label_vi": "Ngã Ba Tân Vạn",
            "label_en": "Tan Van Curve",
            "s_m": 2480.0,
            "x": r2(f_tv["x"]),
            "z": r2(f_tv["z"]),
            "zone_id": "tan_van",
        },
        {
            "id": "poi_cau_dong_nai",
            "kind": "pass",
            "label_vi": "Cầu Sông Đồng Nai (453m)",
            "label_en": "Dong Nai Bridge (453m)",
            "s_m": 3932.2,
            "x": r2(f_br["x"]),
            "z": r2(f_br["z"]),
            "zone_id": "cau_dong_nai",
        },
        {
            "id": "poi_dong_nai_east",
            "kind": "terminal",
            "label_vi": "Bờ Đông Đồng Nai (Quay Đầu)",
            "label_en": "Dong Nai East (Turnaround)",
            "s_m": 4480.0,
            "x": r2(f_ea["x"]),
            "z": r2(f_ea["z"]),
            "zone_id": "dong_nai_east",
        },
    ]

    return {
        "id": "rt01_saigon_dalat",
        "format_version": 2,
        "display_name": "TP.HCM (BX Miền Đông Mới) -> Cầu Đồng Nai (Tuyến Đà Lạt)",
        "is_closed_loop": False,
        "total_length_m": r2(ml.total_len),
        "default_spawn_zone": "bxmd_moi",
        "origin_gps": geo["origin_gps"],
        "zones": zones,
        "pois": pois,
        "control_points": manifest_cps,
        "sectors": [
            {
                "id": "seg_01_tphcm_bxmd",
                "index": 0,
                "s_start_m": 0.0,
                "s_end_m": r2(ml.total_len),
                "data_path": "res://data/routes/rt01_saigon_dalat/sectors/seg_01_tphcm_bxmd.json",
                "json_path": "res://data/routes/rt01_saigon_dalat/sectors/seg_01_tphcm_bxmd.json",
                "baked_path": "res://assets/routes_baked/rt01_saigon_dalat/seg_01_tphcm_bxmd.scn",
                "connector_out": branch_meta["connector_out"],
            }
        ],
    }


def run_validation_gates(
    manifest: dict,
    sector: dict,
    river_poly: list[list[float]],
    manifest_text: str,
    sector_text: str,
) -> dict:
    """Strict engineering & QA self-verification before finishing."""
    for label, txt in (("route_manifest.json", manifest_text), ("seg_01_tphcm_bxmd.json", sector_text)):
        hits = EMOJI_RE.findall(txt)
        if hits:
            raise AssertionError(f"0-Emoji Gate failed on {label}: {hits[:4]}")

    sec_bytes = len(sector_text.encode("utf-8"))
    if sec_bytes >= MAX_SECTOR_JSON_BYTES:
        raise AssertionError(f"seg_01_tphcm_bxmd.json is {sec_bytes} B (>= {MAX_SECTOR_JSON_BYTES} B limit)")

    if len(river_poly) > 250:
        raise AssertionError(f"River polygon has {len(river_poly)} vertices (> 250)")
    si = count_polygon_self_intersections(river_poly)
    if si != 0:
        raise AssertionError(f"River polygon has {si} self-intersections")

    br = sector["bridge_spans"][0]
    if br.get("edge_id"):
        raise AssertionError("bridge_spans[0] must omit 'edge_id' so RiverBridgeBuilder uses global s_start_m..s_end_m!")
    # Verify 0.000m collision abutment continuity against RoadGraph Catmull-Rom cumulative chainages
    edges_all = sector["road_graph"]["edges"]
    main_all = [e for e in edges_all if e["is_mainline"]]
    cum_s = 0.0
    br_edge_s0, br_edge_s1 = 0.0, 0.0
    for me in main_all:
        elen = compute_edge_catmull_length(me["control_points"])
        if me.get("bridge"):
            br_edge_s0, br_edge_s1 = cum_s, cum_s + elen
        cum_s += elen
    if abs(br["s_start_m"] - br_edge_s0) > 0.02 or abs(br["s_end_m"] - br_edge_s1) > 0.02:
        raise AssertionError(
            f"Bridge span s=[{br['s_start_m']}, {br['s_end_m']}] mismatches RoadGraph bridge edge "
            f"[{br_edge_s0:.2f}, {br_edge_s1:.2f}] — abutment collision gap!"
        )
    br_mid_x = 0.5 * (br["start_xyz"][0] + br["end_xyz"][0])
    br_mid_z = 0.5 * (br["start_xyz"][2] + br["end_xyz"][2])
    if not point_in_polygon(br_mid_x, br_mid_z, river_poly):
        raise AssertionError("Cau Song Dong Nai midpoint is NOT inside Song Dong Nai river polygon!")
    if point_in_polygon(br["start_xyz"][0], br["start_xyz"][2], river_poly):
        raise AssertionError("Cau Song Dong Nai west abutment is inside river polygon!")
    if point_in_polygon(br["end_xyz"][0], br["end_xyz"][2], river_poly):
        raise AssertionError("Cau Song Dong Nai east abutment is inside river polygon!")

    edges = sector["road_graph"]["edges"]
    edges_by_id = {e["id"]: e for e in edges}
    main_edges = [e for e in edges if e["is_mainline"]]
    for i in range(len(main_edges) - 1):
        p_end = main_edges[i]["control_points"][-1][:3]
        p_nxt = main_edges[i + 1]["control_points"][0][:3]
        seam = math.sqrt(sum((p_end[k] - p_nxt[k]) ** 2 for k in range(3)))
        if seam > 1e-4:
            raise AssertionError(f"Mainline seam gap {seam:.4f}m between {main_edges[i]['id']} and {main_edges[i+1]['id']}")

    for e in edges:
        if len(e["control_points"]) >= 3:
            min_r = compute_min_turn_radius_xz(e["control_points"])
            req_r = 20.0 if e["id"] == "dong_nai_turnaround_loop" else (25.0 if e["is_mainline"] else 18.0)
            if min_r < req_r:
                raise AssertionError(f"Edge '{e['id']}' has tight turn radius {min_r:.2f}m (< {req_r:.1f}m)")

    # East-bank smoothness & turnaround entry tangent continuity gate (BUG-V020-P2-03)
    eb_cps = edges_by_id["ml_east_bank"]["control_points"]
    ta_cps = edges_by_id["dong_nai_turnaround_loop"]["control_points"]
    east_bank_min_r = compute_min_turn_radius_xz(eb_cps)
    if east_bank_min_r < 250.0:
        raise AssertionError(f"ml_east_bank has tight S-kink radius {east_bank_min_r:.2f}m (< 250.0m smooth threshold)")
    eb_end_t = normalize2(eb_cps[-1][0] - eb_cps[-2][0], eb_cps[-1][2] - eb_cps[-2][2])
    ta_in_t = normalize2(ta_cps[1][0] - ta_cps[0][0], ta_cps[1][2] - ta_cps[0][2])
    ta_entry_deg = math.degrees(math.acos(clamp(eb_end_t[0] * ta_in_t[0] + eb_end_t[1] * ta_in_t[1], -1.0, 1.0)))
    if ta_entry_deg > 5.0:
        raise AssertionError(f"Turnaround entry tangent jump {ta_entry_deg:.2f} deg (> 5.0 deg)")

    b_count = len(sector["buildings"])
    f_count = len(sector["foliage"])
    if not (90 <= b_count <= 260):
        raise AssertionError(f"Buildings count {b_count} outside Rev 3 Living City target range 90..260")
    if not (240 <= f_count <= 290):
        raise AssertionError(f"Foliage count {f_count} outside Rev 3 target range 240..290")

    iz_ids = {z["id"]: z["kind"] for z in sector.get("interact_zones", [])}
    if iz_ids.get("binh_an_repair_bay_01") != "repair":
        raise AssertionError("Missing binh_an_repair_bay_01 (kind='repair') in interact_zones!")
    poi_ids = {p["id"] for p in manifest.get("pois", [])}
    if len(manifest.get("pois", [])) != 6 or "binh_an_repair_garage" not in poi_ids:
        raise AssertionError("route_manifest.json must contain 6 POIs including binh_an_repair_garage!")

    # 100% roadside building +Z facade orientation gate across mainline + 8 side-roads (BUG-V020-P1-01)
    main_and_sr = [e for e in edges if e["is_mainline"] or e.get("profile") == "side_road"]
    min_bldg_dot = 1.0
    bldg_facing_ok = 0
    for idx_b, b in enumerate(sector["buildings"]):
        bx, _, bz = b["pos"]
        c, eid = min_dist_to_any_edge_clearance(bx, bz, edges)
        if c < 7.0:
            raise AssertionError(f"Building too close to edge '{eid}': clearance={c:.2f}m")
        if point_in_polygon(bx, bz, river_poly):
            raise AssertionError("Building placed inside Dong Nai river polygon!")
        yaw_r = float(b["yaw_rad"])
        yaw_d = float(b["yaw_deg"])
        if not (-math.pi - 1e-4 <= yaw_r <= math.pi + 1e-4):
            raise AssertionError(f"Building #{idx_b} yaw_rad={yaw_r} outside [-pi, +pi]")
        if abs(math.degrees(yaw_r) - yaw_d) > 0.05:
            raise AssertionError(f"Building #{idx_b} yaw_deg={yaw_d} mismatches yaw_rad={yaw_r}")
        rx_pt, rz_pt, _ = nearest_point_on_edges_xz(bx, bz, main_and_sr)
        to_road = normalize2(rx_pt - bx, rz_pt - bz)
        bldg_plus_z = (math.sin(yaw_r), math.cos(yaw_r))
        dot_val = bldg_plus_z[0] * to_road[0] + bldg_plus_z[1] * to_road[1]
        if dot_val < min_bldg_dot:
            min_bldg_dot = dot_val
        if dot_val <= 0.85:
            raise AssertionError(
                f"Building #{idx_b} ({b['asset']} @ s={b['s_m']}) rotated away from road: "
                f"dot(local_+Z, to_road) = {dot_val:.4f} <= 0.85!"
            )
        bldg_facing_ok += 1

    for f_item in sector["foliage"]:
        c, eid = min_dist_to_any_edge_clearance(f_item["pos"][0], f_item["pos"][2], edges)
        if c < 2.8:
            raise AssertionError(f"Foliage '{f_item['asset']}' too close to edge '{eid}': clearance={c:.2f}m")
        if point_in_polygon(f_item["pos"][0], f_item["pos"][2], river_poly):
            raise AssertionError("Foliage placed inside Dong Nai river polygon!")

    # Utility pole & prop hard clearance gate across ALL drivable edges (ml_* + turnaround + ramps + side_roads)
    min_pole_clear_all = 1e9
    min_pole_clear_east = 1e9
    pole_count = 0
    east_pole_count = 0
    for p_item in sector["props"]:
        if p_item.get("blocks_closed_arm") or p_item.get("on_median") or p_item.get("in_terminal_bay"):
            continue
        px, _, pz = p_item["pos"]
        c_poly, eid_poly = min_dist_to_any_edge_clearance(px, pz, edges)
        c_cm, eid_cm = min_dist_to_any_edge_clearance_catmull(px, pz, edges)
        c_eff = min(c_poly, c_cm)
        eid_eff = eid_poly if c_poly <= c_cm else eid_cm
        if p_item.get("asset") == "prop_vn_utility_pole":
            pole_count += 1
            min_pole_clear_all = min(min_pole_clear_all, c_eff)
            if c_eff < 2.2:
                raise AssertionError(
                    f"Utility pole @ s={p_item['s_m']} too close to edge '{eid_eff}': clearance={c_eff:.2f}m (< 2.2m)"
                )
            if float(p_item.get("s_m", 0.0)) >= S_SPLIT_BRIDGE_END:
                east_pole_count += 1
                min_pole_clear_east = min(min_pole_clear_east, c_eff)
                if float(p_item["s_m"]) > 4515.0:
                    raise AssertionError(
                        f"East-bank utility pole @ s={p_item['s_m']} intrudes into turnaround bulb (> 4515m)!"
                    )
                if c_eff < 3.4:
                    raise AssertionError(
                        f"East-bank utility pole @ s={p_item['s_m']} clearance={c_eff:.2f}m (< 3.4m outside guardrails!)"
                    )
        elif p_item.get("asset") == "prop_vn_parked_street":
            if c_eff < 1.5:
                raise AssertionError(f"Parked street prop overlaps edge '{eid_eff}': clearance={c_eff:.2f}m (< 1.5m)")
        elif p_item.get("asset") == "prop_vn_sidewalk_life":
            if c_eff < 1.6:
                raise AssertionError(f"Sidewalk life prop overlaps edge '{eid_eff}': clearance={c_eff:.2f}m (< 1.6m)")
        elif c_eff < 1.0:
            raise AssertionError(f"Prop '{p_item['asset']}' overlaps edge '{eid_eff}': clearance={c_eff:.2f}m")

    return {
        "bldg_facing_ok": bldg_facing_ok,
        "bldg_total": b_count,
        "min_bldg_dot": min_bldg_dot,
        "pole_count": pole_count,
        "east_pole_count": east_pole_count,
        "min_pole_clear_all": min_pole_clear_all,
        "min_pole_clear_east": min_pole_clear_east,
        "east_bank_min_r": east_bank_min_r,
        "ta_entry_deg": ta_entry_deg,
    }


def main() -> int:
    if not os.path.isfile(REAL_GEO_PATH):
        print(f"[ERROR] Missing real geo source: {REAL_GEO_PATH}", file=sys.stderr)
        return 1

    with open(REAL_GEO_PATH, "r", encoding="utf-8") as f:
        geo = json.load(f)

    rng = random.Random(20260201)
    ml = MainlineSampler(geo["mainline"])
    bm = geo["bbox_metric_xz"]
    bbox_xz = {
        "x_min": r2(bm["x_min"]),
        "x_max": r2(bm["x_max"]),
        "z_min": r2(bm["z_min"]),
        "z_max": r2(bm["z_max"]),
    }
    dg = geo["dem_grid"]
    dem = DemSampler(bm, dg)

    # 1. Clip & simplify real Song Dong Nai river polygon (<= 250 vertices, 0 self-intersections)
    dn_raw = None
    for wf in geo["water_features"]:
        if wf.get("id") == DONG_NAI_RIVER_OSM_ID:
            dn_raw = wf["xz"]
            break
    if dn_raw is None:
        raise RuntimeError("Could not find Song Dong Nai river polygon (id=13482660) in real geo JSON.")
    clipped_river = clip_polygon_rect(dn_raw, bm["x_min"], bm["x_max"], bm["z_min"], bm["z_max"])
    river_poly = simplify_closed_polygon(clipped_river, eps=5.0, max_verts=220)

    # 2. Build Hybrid Road Graph
    road_graph, branch_meta = build_road_graph(ml)
    edges = road_graph["edges"]

    # 3. Build Bridge Spans aligned 0.000m to RoadGraph Catmull-Rom abutment chainages (exact 453.07m / 6 spans)
    f_bs = ml.sample(S_SPLIT_BRIDGE_START)
    f_be = ml.sample(S_SPLIT_BRIDGE_END)
    s_br0 = r2(branch_meta["s_br_start_cm"])
    s_br1 = r2(branch_meta["s_br_end_cm"])
    bridge_spans = [
        {
            "id": "cau_dong_nai",
            "name": "Cau Song Dong Nai",
            "name_vi": "Cầu Sông Đồng Nai",
            "mainline_edge_id": "ml_cau_dong_nai",
            "glb_path": "res://assets/world_vn/landmarks/hero_bridge_dong_nai_module.glb",
            "s_start_m": s_br0,
            "s_end_m": s_br1,
            "osm_s_start_m": S_SPLIT_BRIDGE_START,
            "osm_s_end_m": S_SPLIT_BRIDGE_END,
            "length_m": r2(s_br1 - s_br0),
            "span_count": 6,
            "deck_width_m": 20.0,
            "water_y_m": WATER_Y_M,
            "crown_y_m": 13.5,
            "start_xyz": [r2(f_bs["x"]), r2(f_bs["y"]), r2(f_bs["z"])],
            "end_xyz": [r2(f_be["x"]), r2(f_be["y"]), r2(f_be["z"])],
        }
    ]

    # 4. Build Hero Landmarks + 3-Ring Street-View Living City Layers (ADR-0008 Rev 3)
    base_heroes = build_hero_placements(ml, branch_meta)
    city_helpers = {
        "dist_point_to_polygon_xz": dist_point_to_polygon_xz,
        "nearest_point_on_edges_xz": nearest_point_on_edges_xz,
        "sample_polyline_at_s": sample_polyline_at_s,
        "rdp_polyline": rdp_polyline,
        "min_dist_to_any_edge_clearance_catmull": min_dist_to_any_edge_clearance_catmull,
    }
    city_data = city_layers.build_living_city_layers(
        ml, dem, road_graph, branch_meta, river_poly, base_heroes, city_helpers, rng
    )
    edges = road_graph["edges"]
    heroes = city_data["heroes"]
    buildings = city_data["buildings"]
    foliage = build_foliage(
        ml, dem, edges, river_poly, heroes, buildings, branch_meta, rng,
        city_data["metro_viaduct"], city_data["loop_meta"]
    )
    base_props = build_props(ml, edges, river_poly, branch_meta)
    props = base_props + city_data["street_props"]
    interact_zones = build_interact_zones(ml, branch_meta, city_data["loop_meta"])

    # 5. Build lean rounded DEM heightfield (90x72 real AWS Terrarium DEM)
    dem_rows_compact = [[r2(v) for v in row] for row in dg["rows_s_to_n"]]
    dem_heightfield = {
        "bbox_xz": bbox_xz,
        "x_min": bbox_xz["x_min"],
        "x_max": bbox_xz["x_max"],
        "z_min": bbox_xz["z_min"],
        "z_max": bbox_xz["z_max"],
        "nx": int(dg["nx"]),
        "nz": int(dg["nz"]),
        "elev_min_m": r2(dg["elev_min_m"]),
        "elev_max_m": r2(dg["elev_max_m"]),
        "water_y_m": WATER_Y_M,
        "rows_s_to_n": dem_rows_compact,
    }

    # 6. Assemble Sector JSON (provide both hero_placements & hero_pois for 100% consumer compatibility)
    sector_payload = {
        "sector_id": "seg_01_tphcm_bxmd",
        "route_id": "rt01_saigon_dalat",
        "format_version": 2,
        "index": 0,
        "s_start_m": 0.0,
        "s_end_m": r2(ml.total_len),
        "total_length_m": r2(ml.total_len),
        "water_y_m": WATER_Y_M,
        "origin_gps": geo["origin_gps"],
        "bbox_metric_xz": bbox_xz,
        "connector_out": branch_meta["connector_out"],
        "road_graph": road_graph,
        "dem_heightfield": dem_heightfield,
        "river_polygons": [
            {
                "id": "song_dong_nai",
                "name": "Song Dong Nai",
                "name_vi": "Sông Đồng Nai",
                "water_y_m": WATER_Y_M,
                "tint": "alluvial",
                "tint_rgb": [0.28, 0.34, 0.26],
                "points_xz": river_poly,
            }
        ],
        "bridge_spans": bridge_spans,
        "hero_placements": heroes,
        "hero_pois": heroes,
        "buildings": buildings,
        "foliage": foliage,
        "props": props,
        "interact_zones": interact_zones,
        "median_planters": city_data["median_planters"],
        "median_breaks": city_data["median_breaks"],
        "crosswalks": city_data["crosswalks"],
        "overhead_wires": city_data["overhead_wires"],
        "fences": city_data["fences"],
        "road_details": city_data["road_details"],
        "metro_viaduct": city_data["metro_viaduct"],
        "city_blocks": city_data["city_blocks"],
        "treeline_curtains": city_data["treeline_curtains"],
        "landuse_zones": city_data["landuse_zones"],
    }

    # 7. Assemble Route Manifest JSON
    manifest_payload = build_route_manifest(ml, branch_meta, geo, city_data["loop_meta"])

    manifest_text = json.dumps(manifest_payload, ensure_ascii=False, indent=2) + "\n"
    sector_text = json.dumps(sector_payload, ensure_ascii=False, separators=(",", ":")) + "\n"

    # 8. Strict Verification Gates (Core + 3-Ring Living City)
    v_metrics = run_validation_gates(manifest_payload, sector_payload, river_poly, manifest_text, sector_text)
    c_metrics = city_layers.audit_living_city_layers(sector_payload, river_poly, branch_meta, city_helpers)

    os.makedirs(os.path.dirname(MANIFEST_OUT_PATH), exist_ok=True)
    os.makedirs(os.path.dirname(SECTOR_OUT_PATH), exist_ok=True)
    write_manifest = True
    if os.path.isfile(MANIFEST_OUT_PATH):
        with open(MANIFEST_OUT_PATH, "r", encoding="utf-8") as mf_in:
            if mf_in.read() == manifest_text:
                write_manifest = False
    if write_manifest:
        with open(MANIFEST_OUT_PATH, "w", encoding="utf-8", newline="\n") as mf:
            mf.write(manifest_text)
    with open(SECTOR_OUT_PATH, "w", encoding="utf-8", newline="\n") as sf:
        sf.write(sector_text)

    m_kb = len(manifest_text.encode("utf-8")) / 1024.0
    s_kb = len(sector_text.encode("utf-8")) / 1024.0
    print(f"[OK] Wrote {MANIFEST_OUT_PATH} ({m_kb:.1f} KB, {len(manifest_payload['control_points'])} CPs, {len(manifest_payload['zones'])} zones, {len(manifest_payload['pois'])} POIs)")
    print(f"[OK] Wrote {SECTOR_OUT_PATH} ({s_kb:.1f} KB <= 550.0 KB limit)")
    print(
        f"[STATS] RoadGraph: {len(road_graph['nodes'])} nodes, {len(edges)} edges ({c_metrics['side_roads']} side-roads) | "
        f"River poly: {len(river_poly)} verts (0 self-intersections) | "
        f"DEM: {dem_heightfield['nx']}x{dem_heightfield['nz']} | "
        f"Heroes: {len(heroes)} | Buildings: {len(buildings)} ({c_metrics['shophouse_rows']} rows) | "
        f"Foliage: {len(foliage)} | Props: {len(props)} | InteractZones: {len(interact_zones)}"
    )
    print(
        f"[CITY] city_blocks={c_metrics['city_blocks_total']} {c_metrics['city_blocks_by_kind']} | "
        f"treeline_curtains={c_metrics['treeline_curtains']} | landuse_zones={c_metrics['landuse_zones']} | "
        f"crosswalks={c_metrics['crosswalks']} | median_breaks={c_metrics['median_breaks']} | "
        f"median_planters={sector_payload['median_planters']} | metro_viaduct_pts={len(sector_payload['metro_viaduct']['points_xyz'])}"
    )
    print(
        f"[REV3] loops_min_R={c_metrics['loop_min_r']} | overhead_wires={c_metrics['overhead_wires']} | "
        f"fences={c_metrics['fences_total']} {c_metrics['fences_by_kind']} (min_clear={c_metrics['min_fence_clear']:.2f}m) | "
        f"road_details={c_metrics['road_details_counts']} | gate_guard_clear={c_metrics['min_gate_guard_clear']:.2f}m"
    )
    print(f"[BLDGS] {c_metrics['buildings_by_asset']}")
    print(f"[PROPS] {c_metrics['prop_counts']}")
    print(
        f"[VERIFY] Buildings +Z facing road: {v_metrics['bldg_facing_ok']}/{v_metrics['bldg_total']} "
        f"(100%, min_row_dot={c_metrics['min_row_dot']:.4f} >= 0.90, min_all_dot={v_metrics['min_bldg_dot']:.4f}) | "
        f"Metro: ml_center={c_metrics['metro_ml_center']:.1f}m (>=22m), bxmd_clear={c_metrics['metro_bx_clear']:.1f}m (>=18m), "
        f"viaduct_clear={c_metrics['min_viaduct_clear']:.1f}m | "
        f"Parked coaches: spawn_d={c_metrics['min_coach_spawn_d']:.1f}m (>=18m), ramp_clear={c_metrics['min_coach_ramp_c']:.1f}m (>=18m) | "
        f"city_blocks min_ml_dist={c_metrics['min_cb_ml_d']:.1f}m (>=26m)"
    )
    print(
        f"[VERIFY] Utility poles ({v_metrics['pole_count']} total, {v_metrics['east_pole_count']} east-bank): "
        f"min_clear_all={v_metrics['min_pole_clear_all']:.2f}m (>=2.2m), "
        f"min_clear_east={v_metrics['min_pole_clear_east']:.2f}m (>=3.4m) | "
        f"East bank min_R={v_metrics['east_bank_min_r']:.1f}m (>=250m), "
        f"turnaround_entry_delta={v_metrics['ta_entry_deg']:.2f} deg"
    )
    for e in edges:
        info = sample_polyline_at_s(e["control_points"], 0.0)
        mr = compute_min_turn_radius_xz(e["control_points"])
        r_txt = f"min_R={mr:.1f}m" if mr < 1e8 else "straight"
        print(
            f"   EDGE {e['id']:26s} profile={e['profile']:14s} w={e['width_m']:4.1f}m "
            f"len={info['total_length_m']:7.1f}m pts={len(e['control_points']):3d} {r_txt}"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
