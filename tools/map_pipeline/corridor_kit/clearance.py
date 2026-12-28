"""OBB SAT collision, signed 1-sided/2-sided sidewalk road clearance & facade diversity (Rev 6.1).

Upgrades RoadClearanceIndex over build_seg02_km01 with exact signed lateral projection
matching RoadsideVergeScatter.gd / SectorBuilder.gd (`sidewalk_side` in both/left/right/none),
plus Catmull-Rom turn radius validation and corridor-flank facade diversity tracking.
"""

from __future__ import annotations

import math
from typing import Any, Sequence

from .geometry import clamp

try:
    from v024_seg01_seamless.junction_builder import sample_edge_3d
except ImportError:  # pragma: no cover - package-relative fallback
    from ..v024_seg01_seamless.junction_builder import sample_edge_3d

Point2 = tuple[float, float]
ObbPoly = list[Point2]


def obb_corners_xz(cx: float, cz: float, w: float, d: float, yaw_rad: float) -> ObbPoly:
    """Compute 4 world XZ corners of an oriented bounding box (Godot Y-up yaw convention)."""
    c, s = math.cos(yaw_rad), math.sin(yaw_rad)
    # Local +X = (c, -s), Local +Z = (s, c)
    rx, rz = c * (w * 0.5), -s * (w * 0.5)
    fx, fz = s * (d * 0.5), c * (d * 0.5)
    return [
        (cx - rx - fx, cz - rz - fz),
        (cx + rx - fx, cz + rz - fz),
        (cx + rx + fx, cz + rz + fz),
        (cx - rx + fx, cz - rz + fz),
    ]


def obb_overlap_sat(a: Sequence[Point2], b: Sequence[Point2], pad: float = 0.0) -> bool:
    """Separating Axis Theorem (SAT) overlap test between two 2D XZ convex quads."""
    for poly in (a, b):
        n = len(poly)
        for i in range(n):
            p0, p1 = poly[i], poly[(i + 1) % n]
            ax, az = -(p1[1] - p0[1]), (p1[0] - p0[0])
            length = math.hypot(ax, az)
            if length < 1e-8:
                continue
            ax, az = ax / length, az / length
            pa = [p[0] * ax + p[1] * az for p in a]
            pb = [p[0] * ax + p[1] * az for p in b]
            if max(pa) + pad < min(pb) or max(pb) + pad < min(pa):
                return False
    return True


def point_in_polygon_xz(px: float, pz: float, poly: Sequence[Point2]) -> bool:
    """Standard ray-casting point-in-polygon test in the XZ plane."""
    n = len(poly)
    if n < 3:
        return False
    inside = False
    j = n - 1
    for i in range(n):
        xi, zi = poly[i]
        xj, zj = poly[j]
        if (zi > pz) != (zj > pz):
            x_int = xi + (pz - zi) * (xj - xi) / (zj - zi)
            if px < x_int:
                inside = not inside
        j = i
    return inside


def _resolve_edge_sidewalk_extras(edge: dict[str, Any]) -> tuple[float, float]:
    """Compute (extra_left_m, extra_right_m) sidewalk envelope matching SectorBuilder.gd Rev 6.1."""
    if bool(edge.get("bridge", False)):
        return (1.50, 1.50)
    prof = str(edge.get("profile", "")).strip().lower()
    out_sh = str(edge.get("outer_shoulder", "brick")).strip().lower()
    sw_side = str(edge.get("sidewalk_side", "both")).strip().lower()

    if prof == "side_road" and out_sh != "gravel":
        active_sw, bare_sh = 2.48, 0.60
    elif prof in ("frontage_2lane", "urban_4lane", "plaza_apron") and out_sh != "gravel":
        active_sw, bare_sh = 3.48, 0.60
    elif prof == "turnaround_loop":
        if out_sh == "gravel":
            active_sw, bare_sh = 2.00, 0.60
        else:
            active_sw, bare_sh = 3.48, 0.60
    else:
        return (1.50, 1.50)

    if sw_side == "none":
        return (bare_sh, bare_sh)
    if sw_side == "left":
        return (active_sw, bare_sh)
    if sw_side == "right":
        return (bare_sh, active_sw)
    return (active_sw, active_sw)


def _resolve_scenic_sidewalk_extras(sr: dict[str, Any]) -> tuple[float, float]:
    """Compute (extra_left_m, extra_right_m) for a scenic road."""
    has_sw = bool(sr.get("sidewalks", False))
    sw_side = str(sr.get("sidewalk_side", "both")).strip().lower()
    if not has_sw or sw_side == "none":
        return (0.60, 0.60)
    if sw_side == "left":
        return (2.46, 0.60)
    if sw_side == "right":
        return (0.60, 2.46)
    return (2.46, 2.46)


# Internal segment tuple: (id, x0, z0, x1, z1, rx, rz, hw, extra_left, extra_right)
_ClearSeg = tuple[str, float, float, float, float, float, float, float, float, float]
# Per-group AABB for fast exact pruning: (id, xmin, xmax, zmin, zmax, max_half_env, segs)
_SegGroup = tuple[str, float, float, float, float, float, list[_ClearSeg]]


class RoadClearanceIndex:
    """Fast exact clearance index for carriageways, 1-/2-sided brick sidewalks & aprons."""

    def __init__(
        self,
        edges: Sequence[dict[str, Any]],
        scenic_roads: Sequence[dict[str, Any]] = (),
        aprons: Sequence[dict[str, Any]] = (),
    ) -> None:
        self._groups: list[_SegGroup] = []
        self.segs: list[tuple[str, float, float, float, float, float]] = []
        self.sw_segs: list[_ClearSeg] = []

        for e in edges:
            eid = str(e.get("id", "edge"))
            pts = sample_edge_3d(e, step_m=3.0)
            if len(pts) < 2:
                continue
            hw = float(e.get("width_m", 10.0)) * 0.5
            ex_l, ex_r = _resolve_edge_sidewalk_extras(e)
            grp_segs: list[_ClearSeg] = []
            xmin = zmin = 1e30
            xmax = zmax = -1e30
            for i in range(len(pts) - 1):
                x0, z0 = float(pts[i][0]), float(pts[i][2])
                x1, z1 = float(pts[i + 1][0]), float(pts[i + 1][2])
                rx, rz = self._seg_right_xz(x0, z0, x1, z1, pts[i][6], pts[i][7])
                seg: _ClearSeg = (eid, x0, z0, x1, z1, rx, rz, hw, ex_l, ex_r)
                grp_segs.append(seg)
                self.segs.append((eid, x0, z0, x1, z1, hw))
                self.sw_segs.append(seg)
                xmin = min(xmin, x0, x1)
                xmax = max(xmax, x0, x1)
                zmin = min(zmin, z0, z1)
                zmax = max(zmax, z0, z1)
            self._groups.append((eid, xmin, xmax, zmin, zmax, hw + max(ex_l, ex_r), grp_segs))

        for sr in scenic_roads:
            sid = str(sr.get("id", "scenic"))
            pts = sr.get("points_xyz") or sr.get("points_xz") or []
            if len(pts) < 2:
                continue
            hw = float(sr.get("width_m", 9.0)) * 0.5
            ex_l, ex_r = _resolve_scenic_sidewalk_extras(sr)
            grp_segs = []
            xmin = zmin = 1e30
            xmax = zmax = -1e30
            for i in range(len(pts) - 1):
                a, b = pts[i], pts[i + 1]
                x0, z0 = float(a[0]), float(a[-1])
                x1, z1 = float(b[0]), float(b[-1])
                rx, rz = self._seg_right_xz(x0, z0, x1, z1)
                seg = (sid, x0, z0, x1, z1, rx, rz, hw, ex_l, ex_r)
                grp_segs.append(seg)
                self.segs.append((sid, x0, z0, x1, z1, hw))
                self.sw_segs.append(seg)
                xmin = min(xmin, x0, x1)
                xmax = max(xmax, x0, x1)
                zmin = min(zmin, z0, z1)
                zmax = max(zmax, z0, z1)
            if grp_segs:
                self._groups.append((sid, xmin, xmax, zmin, zmax, hw + max(ex_l, ex_r), grp_segs))

        self.apron_polys: list[ObbPoly] = []
        self._apron_bboxes: list[tuple[float, float, float, float, ObbPoly]] = []
        for ap in aprons:
            poly = [(float(p[0]), float(p[2])) for p in (ap.get("polygon_xyz") or [])]
            if len(poly) >= 3:
                self.apron_polys.append(poly)
                xs = [p[0] for p in poly]
                zs = [p[1] for p in poly]
                self._apron_bboxes.append((min(xs), max(xs), min(zs), max(zs), poly))

    @staticmethod
    def _seg_right_xz(
        x0: float,
        z0: float,
        x1: float,
        z1: float,
        fallback_rx: float = 1.0,
        fallback_rz: float = 0.0,
    ) -> Point2:
        dx, dz = x1 - x0, z1 - z0
        length = math.hypot(dx, dz)
        if length > 1e-6:
            return (-dz / length, dx / length)
        fl = math.hypot(fallback_rx, fallback_rz) or 1.0
        return (fallback_rx / fl, fallback_rz / fl)

    @staticmethod
    def _aabb_min_dist(px: float, pz: float, xmin: float, xmax: float, zmin: float, zmax: float) -> float:
        dx = xmin - px if px < xmin else (px - xmax if px > xmax else 0.0)
        dz = zmin - pz if pz < zmin else (pz - zmax if pz > zmax else 0.0)
        return math.hypot(dx, dz)

    def _in_any_apron(self, px: float, pz: float) -> bool:
        for xmin, xmax, zmin, zmax, poly in self._apron_bboxes:
            if xmin <= px <= xmax and zmin <= pz <= zmax and point_in_polygon_xz(px, pz, poly):
                return True
        return False

    def min_clearance(self, px: float, pz: float, ignore_ids: set[str] | None = None) -> float:
        """Signed minimum clearance (m) from (px, pz) to all carriageways and aprons."""
        if self._in_any_apron(px, pz):
            return -1.0
        best = 1e9
        for gid, xmin, xmax, zmin, zmax, max_env, grp_segs in self._groups:
            if ignore_ids and gid in ignore_ids:
                continue
            if self._aabb_min_dist(px, pz, xmin, xmax, zmin, zmax) - max_env >= best:
                continue
            for _, x0, z0, x1, z1, _, _, hw, _, _ in grp_segs:
                abx, abz = x1 - x0, z1 - z0
                l2 = abx * abx + abz * abz
                t = clamp(((px - x0) * abx + (pz - z0) * abz) / l2, 0.0, 1.0) if l2 > 1e-8 else 0.0
                d = math.hypot(px - (x0 + abx * t), pz - (z0 + abz * t)) - hw
                if d < best:
                    best = d
        return best

    def min_sidewalk_clearance(self, px: float, pz: float, ignore_ids: set[str] | None = None) -> float:
        """Signed minimum clearance (m) respecting 1-sided ('left'/'right') & 2-sided sidewalks."""
        if self._in_any_apron(px, pz):
            return -1.0
        best = 1e9
        for gid, xmin, xmax, zmin, zmax, max_env, grp_segs in self._groups:
            if ignore_ids and gid in ignore_ids:
                continue
            if self._aabb_min_dist(px, pz, xmin, xmax, zmin, zmax) - max_env >= best:
                continue
            for _, x0, z0, x1, z1, rx, rz, hw, ex_l, ex_r in grp_segs:
                abx, abz = x1 - x0, z1 - z0
                l2 = abx * abx + abz * abz
                t = clamp(((px - x0) * abx + (pz - z0) * abz) / l2, 0.0, 1.0) if l2 > 1e-8 else 0.0
                dx = px - (x0 + abx * t)
                dz = pz - (z0 + abz * t)
                dist = math.hypot(dx, dz)
                if abs(ex_l - ex_r) < 1e-6:
                    extra = ex_l
                else:
                    slat = dx * rx + dz * rz
                    if slat < -1e-6:
                        extra = ex_l
                    elif slat > 1e-6:
                        extra = ex_r
                    else:
                        extra = max(ex_l, ex_r) if dist <= hw else min(ex_l, ex_r)
                d = dist - (hw + extra)
                if d < best:
                    best = d
        return best

    @staticmethod
    def _obb_sample_pts(cx: float, cz: float, w: float, d: float, yaw_rad: float) -> list[Point2]:
        corners = obb_corners_xz(cx, cz, w, d, yaw_rad)
        pts: list[Point2] = [(cx, cz)] + corners
        for i in range(4):
            p0, p1 = corners[i], corners[(i + 1) % 4]
            pts.append((0.5 * (p0[0] + p1[0]), 0.5 * (p0[1] + p1[1])))
        return pts

    def obb_clear(
        self,
        cx: float,
        cz: float,
        w: float,
        d: float,
        yaw_rad: float,
        min_gap_m: float = 2.0,
        ignore_ids: set[str] | None = None,
    ) -> bool:
        """Check whether OBB center, corners, and edge midpoints clear carriageways by >= min_gap_m."""
        for px, pz in self._obb_sample_pts(cx, cz, w, d, yaw_rad):
            if self.min_clearance(px, pz, ignore_ids) < min_gap_m:
                return False
        return True

    def obb_sidewalk_clear(
        self,
        cx: float,
        cz: float,
        w: float,
        d: float,
        yaw_rad: float,
        min_gap_m: float = 0.6,
        ignore_ids: set[str] | None = None,
    ) -> bool:
        """Check whether OBB center, corners, and edge midpoints clear sidewalks by >= min_gap_m."""
        for px, pz in self._obb_sample_pts(cx, cz, w, d, yaw_rad):
            if self.min_sidewalk_clearance(px, pz, ignore_ids) < min_gap_m:
                return False
        return True


def min_edge_turn_radius(edge: dict[str, Any], step_m: float = 2.0) -> float:
    """Compute minimum horizontal turning radius (m) along a Catmull-Rom road centerline."""
    pts = sample_edge_3d(edge, step_m=step_m)
    if len(pts) < 3:
        return 1e9
    min_r = 1e9
    for i in range(1, len(pts) - 1):
        ax, az = float(pts[i - 1][0]), float(pts[i - 1][2])
        bx, bz = float(pts[i][0]), float(pts[i][2])
        cx, cz = float(pts[i + 1][0]), float(pts[i + 1][2])
        ab = math.hypot(bx - ax, bz - az)
        bc = math.hypot(cx - bx, cz - bz)
        ca = math.hypot(ax - cx, az - cz)
        area2 = abs((bx - ax) * (cz - az) - (bz - az) * (cx - ax))
        if area2 > 1e-4:
            r = (ab * bc * ca) / (2.0 * area2)
            if r < min_r:
                min_r = r
    return min_r


class FacadeDiversityTracker:
    """Tracks recent (asset, tint_rgb) per corridor flank to prevent identical adjacent facades."""

    def __init__(self, window: int = 2, tint_tol: float = 0.05) -> None:
        self._window = max(1, int(window))
        self._tint_tol = float(tint_tol)
        self._history: dict[Any, list[tuple[str, tuple[float, float, float] | None]]] = {}

    @staticmethod
    def _norm_tint(tint_rgb: Sequence[float] | None) -> tuple[float, float, float] | None:
        if tint_rgb is None or len(tint_rgb) < 3:
            return None
        return (round(float(tint_rgb[0]), 3), round(float(tint_rgb[1]), 3), round(float(tint_rgb[2]), 3))

    def _tints_similar(
        self,
        a: tuple[float, float, float] | None,
        b: tuple[float, float, float] | None,
    ) -> bool:
        va = (1.0, 1.0, 1.0) if a is None else a
        vb = (1.0, 1.0, 1.0) if b is None else b
        return max(abs(va[0] - vb[0]), abs(va[1] - vb[1]), abs(va[2] - vb[2])) < self._tint_tol

    def record(self, side_key: Any, asset: str, tint_rgb: Sequence[float] | None = None) -> None:
        """Record a placed building facade on `side_key`."""
        hist = self._history.setdefault(side_key, [])
        entry = (str(asset), self._norm_tint(tint_rgb))
        if hist and hist[-1] == entry:
            return
        hist.append(entry)
        if len(hist) > self._window:
            del hist[:-self._window]

    def pick_diverse_asset(
        self,
        side_key: Any,
        pool: Sequence[str],
        start_idx: int = 0,
        tint_rgb: Sequence[float] | None = None,
        record: bool = True,
    ) -> str:
        """Pick an asset from `pool` avoiding duplicate adjacent or same-tinted recent facades."""
        if not pool:
            raise ValueError("FacadeDiversityTracker.pick_diverse_asset requires a non-empty pool.")
        n = len(pool)
        hist = self._history.get(side_key, [])
        nt = self._norm_tint(tint_rgb)
        last_asset = hist[-1][0] if hist else ""

        chosen = str(pool[start_idx % n])
        if n > 1:
            # Pass 1: avoid immediate neighbor AND any same-asset+similar-tint entry in window
            found = False
            for off in range(n):
                cand = str(pool[(start_idx + off) % n])
                if cand == last_asset:
                    continue
                dup_recent = any(a == cand and self._tints_similar(t, nt) for a, t in hist)
                if not dup_recent:
                    chosen = cand
                    found = True
                    break
            # Pass 2: at minimum avoid immediate neighbor repeat
            if not found:
                for off in range(n):
                    cand = str(pool[(start_idx + off) % n])
                    if cand != last_asset:
                        chosen = cand
                        break

        if record:
            self.record(side_key, chosen, nt)
        return chosen
