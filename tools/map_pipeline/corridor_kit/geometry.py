"""Corridor geometry, vertical profile lock, and conditioned DEM utilities (ADR-0008 Rev 6.2).

Provides straight & curved arc-length parameterized corridor frames, piecewise-linear
vertical profile locks (enforcing dy = 0.000 m), soft outer DEM horizon berms, and DEM conditioning.
"""

from __future__ import annotations

from bisect import bisect_right
import math
from typing import Any, Callable, Sequence

try:
    from v024_seg01_seamless.junction_builder import sample_edge_3d
except ImportError:  # pragma: no cover - package-relative fallback
    from ..v024_seg01_seamless.junction_builder import sample_edge_3d

Sample8 = tuple[float, float, float, float, float, float, float, float]
Frame7 = tuple[float, float, float, float, float, float, float]


def r2(v: float) -> float: return round(float(v), 2)
def r3(v: float) -> float: return round(float(v), 3)
def clamp(v: float, lo: float, hi: float) -> float: return lo if v < lo else (hi if v > hi else v)


def smoothstep(e0: float, e1: float, x: float) -> float:
    t = clamp((x - e0) / max(e1 - e0, 1e-6), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def wrap_pi(a: float) -> float:
    return (float(a) + math.pi) % (2.0 * math.pi) - math.pi


class VerticalProfile:
    """Piecewise-linear or callable Vertical Profile Lock enforcing dy = 0.000 m."""

    def __init__(
        self, knots: Sequence[tuple[float, float]] | None = None,
        fn: Callable[[float], float] | None = None, extrapolate: bool = True,
    ) -> None:
        if knots is None and fn is None:
            raise ValueError("VerticalProfile requires either knots or a callable fn.")
        self._fn, self._extrapolate = fn, bool(extrapolate)
        self._knots: list[tuple[float, float]] = []
        self._ks: list[float] = []
        if knots is not None:
            pts = sorted((float(s), float(y)) for s, y in knots)
            if len(pts) < 2 or any(pts[i + 1][0] <= pts[i][0] for i in range(len(pts) - 1)):
                raise ValueError(f"VerticalProfile requires >= 2 strictly increasing (s_m, y_m) knots: {pts}")
            self._knots, self._ks = pts, [p[0] for p in pts]

    @classmethod
    def from_knots(cls, knots: Sequence[tuple[float, float]], extrapolate: bool = True) -> VerticalProfile:
        return cls(knots=knots, extrapolate=extrapolate)

    @classmethod
    def from_callable(cls, fn: Callable[[float], float]) -> VerticalProfile:
        return cls(fn=fn)

    @property
    def knots(self) -> tuple[tuple[float, float], ...]:
        return tuple(self._knots)

    def y_at(self, s_m: float) -> float:
        sv = float(s_m)
        if self._fn is not None:
            return float(self._fn(sv))
        ks = self._knots
        if sv <= ks[0][0]:
            return ks[0][1] if not self._extrapolate else ks[0][1] + (sv - ks[0][0]) * ((ks[1][1] - ks[0][1]) / (ks[1][0] - ks[0][0]))
        if sv >= ks[-1][0]:
            return ks[-1][1] if not self._extrapolate else ks[-1][1] + (sv - ks[-1][0]) * ((ks[-1][1] - ks[-2][1]) / (ks[-1][0] - ks[-2][0]))
        lo = min(max(bisect_right(self._ks, sv) - 1, 0), len(ks) - 2)
        s0, y0, s1, y1 = ks[lo][0], ks[lo][1], ks[lo + 1][0], ks[lo + 1][1]
        return y0 + (y1 - y0) * ((sv - s0) / max(s1 - s0, 1e-9))

    def __call__(self, s_m: float) -> float:
        return self.y_at(s_m)

    def verify_join_dy(self, expected_s: float, expected_y: float, tol: float = 0.001) -> float:
        """Verify vertical join error |y_at(expected_s) - expected_y| <= tol."""
        y_got = self.y_at(expected_s)
        dy = abs(y_got - float(expected_y))
        if dy > float(tol):
            raise ValueError(f"VerticalProfile join dy={dy:.6f}m > tol={tol:.6f}m at s={expected_s:.3f}m (got {y_got:.4f}m, expected {expected_y:.4f}m).")
        return round(dy, 6)


def _normalize_cp_groups(cp_groups: Sequence[Any]) -> list[list[list[float]]]:
    if not cp_groups:
        return []
    first = cp_groups[0]
    if isinstance(first, (list, tuple)) and first and isinstance(first[0], (int, float)):
        return [[[float(v) for v in pt] for pt in cp_groups]]
    return [[list(float(v) for v in pt) for pt in grp] for grp in cp_groups if grp]


def _sample_polyline_2d(pts: list[tuple[float, float]], s_arr: list[float], sl: float) -> tuple[float, float]:
    if sl <= 0.0:
        if len(pts) >= 2 and sl < 0.0:
            dx, dz = pts[1][0] - pts[0][0], pts[1][1] - pts[0][1]
            ll = math.hypot(dx, dz) or 1.0
            return pts[0][0] + (dx / ll) * sl, pts[0][1] + (dz / ll) * sl
        return pts[0]
    if sl >= s_arr[-1]:
        a, b = pts[-2], pts[-1]
        ll = math.hypot(b[0] - a[0], b[1] - a[1]) or 1.0
        ex = sl - s_arr[-1]
        return b[0] + (b[0] - a[0]) / ll * ex, b[1] + (b[1] - a[1]) / ll * ex
    lo = min(max(bisect_right(s_arr, sl) - 1, 0), len(s_arr) - 2)
    t = (sl - s_arr[lo]) / max(s_arr[lo + 1] - s_arr[lo], 1e-6)
    return pts[lo][0] * (1.0 - t) + pts[lo + 1][0] * t, pts[lo][1] * (1.0 - t) + pts[lo + 1][1] * t


class CorridorFrame:
    """Arc-length parameterized mainline corridor supporting straight and curved polylines."""

    def __init__(
        self, s_start: float, samples: list[Sample8], y_fn: Callable[[float], float],
        control_points_groups: list[list[list[float]]] | None = None,
        segment_lengths: list[float] | None = None,
    ) -> None:
        if len(samples) < 2:
            raise ValueError("CorridorFrame requires at least 2 samples.")
        self.s_start, self.samples = float(s_start), samples
        self._s_keys = [p[0] for p in samples]
        self.s_max, self.y_fn = float(samples[-1][0]), y_fn
        self.control_points_groups = control_points_groups or []
        self.segment_lengths = segment_lengths or [self.s_max - self.s_start]
        self.d_yaw, self._geo_cos, self._geo_sin = 0.0, 1.0, 0.0
        self._geo_off: tuple[float, float] | None = None
        self._geo_anchor: tuple[float, float] | None = None
        self._custom_geo_mapper: Callable[[float, float], tuple[float, float]] | None = None

        f0, fe = samples[0], samples[-1]
        self.start_pos = [r3(f0[1]), r3(f0[2]), r3(f0[3])]
        self.end_pos = [r3(fe[1]), r3(fe[2]), r3(fe[3])]
        self.end_tan = [round(fe[4], 4), 0.0, round(fe[5], 4)]
        self.end_yaw = round(math.atan2(-fe[4], -fe[5]), 4)
        self.end_yaw_deg = r2(math.degrees(self.end_yaw))

    @property
    def length_m(self) -> float:
        return self.s_max - self.s_start

    @property
    def has_geo_transform(self) -> bool:
        return self._custom_geo_mapper is not None or (self._geo_off is not None and self._geo_anchor is not None)

    @property
    def extension_cps(self) -> list[list[float]]:
        return self.control_points_groups[-1] if self.control_points_groups else []

    @property
    def extension_len(self) -> float:
        return self.segment_lengths[-1] if self.segment_lengths else 0.0

    def configure_geo_transform(
        self, off_x: float, off_z: float, anchor_x: float, anchor_z: float, d_yaw: float
    ) -> None:
        self._geo_off, self._geo_anchor = (float(off_x), float(off_z)), (float(anchor_x), float(anchor_z))
        self.d_yaw = float(d_yaw)
        self._geo_cos, self._geo_sin = math.cos(self.d_yaw), math.sin(self.d_yaw)
        self._custom_geo_mapper = None

    def configure_geo_mapper(self, mapper: Callable[[float, float], tuple[float, float]], d_yaw: float = 0.0) -> None:
        self._custom_geo_mapper, self.d_yaw = mapper, float(d_yaw)

    @classmethod
    def from_straight(
        cls, s_start: float, s_end: float, origin_xyz: Sequence[float], yaw_rad: float,
        y_fn: Callable[[float], float], step_m: float = 2.0, width_m: float = 22.6, cp_step_m: float = 25.0,
    ) -> CorridorFrame:
        """Build an exact straight mainline CorridorFrame from anchor origin & Godot yaw_rad."""
        s0, s1 = float(s_start), float(s_end)
        if s1 <= s0:
            raise ValueError(f"s_end ({s1}) must exceed s_start ({s0}).")
        ox, oy, oz = float(origin_xyz[0]), float(origin_xyz[1]), float(origin_xyz[2])
        tx, tz = -math.sin(float(yaw_rad)), -math.cos(float(yaw_rad))
        rx, rz, tot = -tz, tx, s1 - s0
        n_s = max(1, int(math.ceil(tot / max(step_m, 0.25))))
        samples: list[Sample8] = [
            (s0 + tot * (i / n_s), ox + tx * tot * (i / n_s), oy if i == 0 else float(y_fn(s0 + tot * (i / n_s))),
             oz + tz * tot * (i / n_s), tx, tz, rx, rz)
            for i in range(n_s + 1)
        ]
        n_cp = max(1, int(round(tot / max(cp_step_m, 1.0))))
        cps = [
            [r3(ox + tx * tot * (k / n_cp)), r3(oy if k == 0 else float(y_fn(s0 + tot * (k / n_cp)))),
             r3(oz + tz * tot * (k / n_cp)), 0.0]
            for k in range(n_cp + 1)
        ]
        _ = width_m
        return cls(s_start=s0, samples=samples, y_fn=y_fn, control_points_groups=[cps], segment_lengths=[tot])

    @classmethod
    def from_control_points(
        cls, s_start: float, control_points_groups: Sequence[Any], y_fn: Callable[[float], float],
        width_m: float = 22.6, step_m: float = 2.0,
    ) -> CorridorFrame:
        """Build a unified Catmull-Rom CorridorFrame from one or more sequential CP groups."""
        groups = _normalize_cp_groups(control_points_groups)
        if not groups:
            raise ValueError("control_points_groups must contain at least one control point sequence.")
        samples: list[Sample8] = []
        seg_lens: list[float] = []
        cur_s = float(s_start)
        for idx, cps in enumerate(groups):
            pts = sample_edge_3d({"id": f"ml_{idx}", "width_m": float(width_m), "control_points": cps}, step_m=step_m)
            if len(pts) < 2:
                raise ValueError(f"Control point group {idx} produced < 2 Catmull-Rom samples.")
            seg_len = float(pts[-1][9])
            seg_lens.append(seg_len)
            for p in (pts if idx == 0 else pts[1:]):
                samples.append((cur_s + float(p[9]), p[0], p[1], p[2], p[3], p[5], p[6], p[7]))
            cur_s += seg_len
        return cls(s_start=s_start, samples=samples, y_fn=y_fn, control_points_groups=groups, segment_lengths=seg_lens)

    @classmethod
    def from_real_geo_extension(
        cls, prefix_cps: Sequence[Any], geo_km: dict[str, Any], connector_in: dict[str, Any],
        target_len_m: float, y_fn: Callable[[float], float], lock_straight_m: float = 60.0,
        smooth_passes: int = 40, cp_step_m: float = 25.0, width_m: float = 22.6,
        step_m: float = 2.0, s_start: float | None = None, heading_probe_idx: int = 25,
    ) -> CorridorFrame:
        """Extend a prefix corridor flush onto a rotated & smoothed real OSM mainline polyline."""
        prefix_groups = _normalize_cp_groups(prefix_cps)
        s_join = float(connector_in.get("s_m", 0.0))
        ox2, oy2, oz2 = (float(connector_in["pos"][i]) for i in range(3))
        yaw_in = float(connector_in["yaw_rad"])
        tan_raw = connector_in.get("tangent")
        if isinstance(tan_raw, (list, tuple)) and len(tan_raw) >= 3 and math.hypot(float(tan_raw[0]), float(tan_raw[2])) > 1e-6:
            tl = math.hypot(float(tan_raw[0]), float(tan_raw[2]))
            tx_in, tz_in = float(tan_raw[0]) / tl, float(tan_raw[2]) / tl
        else:
            tx_in, tz_in = -math.sin(yaw_in), -math.cos(yaw_in)

        off_x, off_z = (float(v) for v in geo_km["vertical_profile_lock"]["connector_in_geo_offset_xz"])
        ml = geo_km["mainline"]
        if len(ml) < 2:
            raise ValueError("geo_km['mainline'] must contain at least 2 points.")

        probe_i = min(max(1, int(heading_probe_idx)), len(ml) - 1)
        dx0, dz0 = float(ml[probe_i]["x"]) - float(ml[0]["x"]), float(ml[probe_i]["z"]) - float(ml[0]["z"])
        l0 = math.hypot(dx0, dz0) or 1.0
        d_yaw = wrap_pi(yaw_in - math.atan2(-(dx0 / l0), -(dz0 / l0)))
        c_dy, s_dy = math.cos(d_yaw), math.sin(d_yaw)

        rot_pts = [
            (ox2 + c_dy * ((float(p["x"]) - off_x) - ox2) + s_dy * ((float(p["z"]) - off_z) - oz2),
             oz2 - s_dy * ((float(p["x"]) - off_x) - ox2) + c_dy * ((float(p["z"]) - off_z) - oz2))
            for p in ml
        ]
        raw_s = [0.0]
        for i in range(1, len(rot_pts)):
            raw_s.append(raw_s[-1] + math.hypot(rot_pts[i][0] - rot_pts[i - 1][0], rot_pts[i][1] - rot_pts[i - 1][1]))

        step_d, t_len = 5.0, float(target_len_m)
        n_d = max(2, int(round((t_len + 100.0) / step_d)))
        dense = [_sample_polyline_2d(rot_pts, raw_s, i * step_d) for i in range(n_d + 1)]
        lock_n = max(0, int(round(float(lock_straight_m) / step_d)))
        for i in range(min(lock_n + 1, len(dense))):
            dense[i] = (ox2 + i * step_d * tx_in, oz2 + i * step_d * tz_in)
        sm_start = min(max(lock_n + 6, 1), len(dense) - 1)
        for _ in range(max(0, int(smooth_passes))):
            nxt = list(dense)
            for i in range(sm_start, len(dense) - 1):
                nxt[i] = (0.25 * dense[i - 1][0] + 0.50 * dense[i][0] + 0.25 * dense[i + 1][0],
                          0.25 * dense[i - 1][1] + 0.50 * dense[i][1] + 0.25 * dense[i + 1][1])
            dense = nxt

        sm_s = [0.0]
        for i in range(1, len(dense)):
            sm_s.append(sm_s[-1] + math.hypot(dense[i][0] - dense[i - 1][0], dense[i][1] - dense[i - 1][1]))
        n_cp = max(1, int(round(t_len / max(float(cp_step_m), 1.0))))
        raw_cps = [
            [r3(px), r3(float(y_fn(s_join + t_len * (k / n_cp)))), r3(pz), 0.0]
            for k in range(n_cp + 1) for px, pz in [_sample_polyline_2d(dense, sm_s, t_len * (k / n_cp))]
        ]
        raw_cps[0] = [r3(ox2), r3(oy2), r3(oz2), 0.0]

        lut_pts = sample_edge_3d({"id": "ml_ext_tmp", "width_m": float(width_m), "control_points": raw_cps}, step_m=step_m)
        if abs(float(lut_pts[-1][9]) - t_len) > 0.05:
            err = t_len - float(lut_pts[-1][9])
            raw_cps[-1][0] = r3(raw_cps[-1][0] + float(lut_pts[-1][3]) * err)
            raw_cps[-1][2] = r3(raw_cps[-1][2] + float(lut_pts[-1][5]) * err)
            raw_cps[-1][1] = r3(float(y_fn(s_join + t_len)))

        if s_start is None:
            pre_len = sum(
                float(sample_edge_3d({"id": f"pre_{i}", "width_m": float(width_m), "control_points": g}, step_m=step_m)[-1][9])
                for i, g in enumerate(prefix_groups)
            )
            resolved_s0 = round(s_join - pre_len, 3)
        else:
            resolved_s0 = float(s_start)

        cor = cls.from_control_points(resolved_s0, prefix_groups + [raw_cps], y_fn, width_m=width_m, step_m=step_m)
        cor.configure_geo_transform(off_x, off_z, ox2, oz2, d_yaw)
        return cor

    def map_geo_xz(self, gx: float, gz: float) -> tuple[float, float]:
        if self._custom_geo_mapper is not None:
            return self._custom_geo_mapper(float(gx), float(gz))
        if self._geo_off is None or self._geo_anchor is None:
            raise RuntimeError("CorridorFrame geo transform is not configured.")
        vx = (float(gx) - self._geo_off[0]) - self._geo_anchor[0]
        vz = (float(gz) - self._geo_off[1]) - self._geo_anchor[1]
        return (self._geo_anchor[0] + self._geo_cos * vx + self._geo_sin * vz,
                self._geo_anchor[1] - self._geo_sin * vx + self._geo_cos * vz)

    def frame_at(self, s_m: float) -> Frame7:
        sv = float(s_m)
        if sv <= self.s_start:
            f0, ds = self.samples[0], sv - self.s_start
            return f0[1] + f0[4] * ds, float(self.y_fn(sv)), f0[3] + f0[5] * ds, f0[4], f0[5], f0[6], f0[7]
        if sv >= self.s_max:
            fe, ds = self.samples[-1], sv - self.s_max
            return fe[1] + fe[4] * ds, float(self.y_fn(sv)), fe[3] + fe[5] * ds, fe[4], fe[5], fe[6], fe[7]
        lo = min(max(bisect_right(self._s_keys, sv) - 1, 0), len(self.samples) - 2)
        a, b = self.samples[lo], self.samples[lo + 1]
        t = clamp((sv - a[0]) / max(b[0] - a[0], 1e-6), 0.0, 1.0)
        tx, tz = a[4] + (b[4] - a[4]) * t, a[5] + (b[5] - a[5]) * t
        tl = math.hypot(tx, tz) or 1.0
        tx, tz = tx / tl, tz / tl
        return a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t, a[3] + (b[3] - a[3]) * t, tx, tz, -tz, tx

    def xz(self, s_m: float, lat_m: float = 0.0) -> tuple[float, float]:
        x, _, z, _, _, rx, rz = self.frame_at(s_m)
        return x + rx * float(lat_m), z + rz * float(lat_m)

    def yaw_at(self, s_m: float) -> float:
        _, _, _, tx, tz, _, _ = self.frame_at(s_m)
        return math.atan2(-tx, -tz)

    def cp(self, s_m: float, lat_m: float = 0.0, y_ovr: float | None = None) -> list[float]:
        x, y, z, _, _, rx, rz = self.frame_at(s_m)
        return [r3(x + rx * float(lat_m)), r3(y if y_ovr is None else float(y_ovr)), r3(z + rz * float(lat_m)), 0.0]

    def to_slat(self, px: float, pz: float) -> tuple[float, float]:
        n = len(self.samples)
        best_i, best_d2 = 0, 1e30
        for i in range(0, n, 8):
            d2 = (px - self.samples[i][1]) ** 2 + (pz - self.samples[i][3]) ** 2
            if d2 < best_d2:
                best_d2, best_i = d2, i
        if (px - self.samples[-1][1]) ** 2 + (pz - self.samples[-1][3]) ** 2 < best_d2:
            best_i = n - 1
        best_seg_d2, best_s, best_lat = 1e30, self.samples[best_i][0], 0.0
        for i in range(max(0, best_i - 10), min(n - 2, best_i + 10) + 1):
            a, b = self.samples[i], self.samples[i + 1]
            abx, abz = b[1] - a[1], b[3] - a[3]
            ab2 = abx * abx + abz * abz
            t = clamp(((px - a[1]) * abx + (pz - a[3]) * abz) / ab2, 0.0, 1.0) if ab2 > 1e-8 else 0.0
            cx, cz = a[1] + abx * t, a[3] + abz * t
            d2 = (px - cx) ** 2 + (pz - cz) ** 2
            if d2 < best_seg_d2:
                best_seg_d2, best_s = d2, a[0] + (b[0] - a[0]) * t
                rx, rz = a[6] + (b[6] - a[6]) * t, a[7] + (b[7] - a[7]) * t
                rl = math.hypot(rx, rz) or 1.0
                best_lat = ((px - cx) * rx + (pz - cz) * rz) / rl
        if best_s <= self.s_start + 0.05:
            f0 = self.samples[0]
            ds = (px - f0[1]) * f0[4] + (pz - f0[3]) * f0[5]
            if ds < 0.0:
                return self.s_start + ds, (px - f0[1]) * f0[6] + (pz - f0[3]) * f0[7]
        elif best_s >= self.s_max - 0.05:
            fe = self.samples[-1]
            ds = (px - fe[1]) * fe[4] + (pz - fe[3]) * fe[5]
            if ds > 0.0:
                return self.s_max + ds, (px - fe[1]) * fe[6] + (pz - fe[3]) * fe[7]
        return best_s, best_lat

    def sample_dem_y(
        self, x: float, z: float, berm_fn: Callable[[float, float], float] | None = None,
        road_drop_m: float = 0.08, clamp_berm_inner_lat_m: float = 28.0,
        s_clamp_bounds: tuple[float, float] | None = None,
        s_override_fn: Callable[[float, float], float] | None = None,
    ) -> float:
        s_m, lat_m = self.to_slat(x, z)
        if s_override_fn is not None:
            s_eff = float(s_override_fn(s_m, lat_m))
        elif s_clamp_bounds is not None:
            s_eff = clamp(s_m, s_clamp_bounds[0], s_clamp_bounds[1])
        else:
            s_eff = clamp(s_m, self.s_start, self.s_max)
        berm = float(berm_fn(s_m, lat_m)) if (berm_fn is not None and abs(lat_m) >= float(clamp_berm_inner_lat_m)) else 0.0
        return float(self.y_fn(s_eff)) - abs(float(road_drop_m)) + berm

    def _build_connector(self, sample: Sample8, node_id: str, edge_id: str, profile: str, width_m: float) -> dict[str, Any]:
        yw = round(math.atan2(-sample[4], -sample[5]), 4)
        return {
            "node_id": str(node_id), "edge_id": str(edge_id), "s_m": r2(sample[0]),
            "pos": [r3(sample[1]), r3(sample[2]), r3(sample[3])],
            "tangent": [round(sample[4], 4), 0.0, round(sample[5], 4)],
            "yaw_rad": yw, "yaw_deg": r2(math.degrees(yw)), "profile": str(profile), "width_m": float(width_m),
        }

    def connector_in(self, node_id: str, edge_id: str, profile: str = "express_6lane", width_m: float = 22.6) -> dict[str, Any]:
        return self._build_connector(self.samples[0], node_id, edge_id, profile, width_m)

    def connector_out(self, node_id: str, edge_id: str, profile: str = "express_6lane", width_m: float = 22.6) -> dict[str, Any]:
        return self._build_connector(self.samples[-1], node_id, edge_id, profile, width_m)


def make_natural_horizon_berm_fn(
    start_lat_m: float = 115.0,
    peak_lat_m: float = 215.0,
    min_h: float = 4.0,
    max_h: float = 12.0,
    seed: int = 0,
) -> Callable[[float, float], float]:
    """Create a multi-frequency organic outer DEM horizon berm strictly outside |lat| >= start_lat_m.

    Returns 0.0 m everywhere inside |lat| <= start_lat_m (0 road / Belt 1-2 DEM pokes),
    then smoothly lifts outer terrain toward organic hills in [min_h, max_h] by peak_lat_m.
    """
    s_lat = max(0.0, float(start_lat_m))
    p_lat = max(s_lat + 1.0, float(peak_lat_m))
    lo_h = max(0.0, float(min_h))
    hi_h = max(lo_h, float(max_h))
    ph = float(seed) * 1.61803398875

    def _berm_fn(s_m: float, lat_m: float) -> float:
        a_lat = abs(float(lat_m))
        if a_lat <= s_lat:
            return 0.0
        ramp = smoothstep(s_lat, p_lat, a_lat)
        sv = float(s_m)
        side_ph = 0.0 if float(lat_m) >= 0.0 else 2.39996323
        u1 = math.sin(sv * 0.0085 + ph + side_ph + a_lat * 0.011)
        u2 = math.sin(sv * 0.0215 - ph * 0.7 + side_ph * 1.3 + a_lat * 0.019)
        u3 = math.cos(sv * 0.0430 + ph * 1.3 - side_ph * 0.8 + a_lat * 0.029)
        hill_t = clamp(0.5 + 0.5 * (0.55 * u1 + 0.30 * u2 + 0.15 * u3), 0.0, 1.0)
        return ramp * (lo_h + (hi_h - lo_h) * hill_t)

    return _berm_fn


def build_dem_heightfield(
    corridor: CorridorFrame, s_start_m: float, s_end_m: float,
    berm_fn: Callable[[float, float], float] | None = None,
    lat_margin_m: float = 300.0, s_pad_m: float = 160.0, nx: int = 120, nz: int = 120,
    road_drop_m: float = 0.08, water_y_m: float = 1.8, clamp_berm_inner_lat_m: float = 28.0,
    s_override_fn: Callable[[float, float], float] | None = None,
    outer_berm_enabled: bool = False,
    outer_berm_start_lat_m: float = 115.0,
    outer_berm_peak_lat_m: float = 215.0,
    outer_berm_height_m: float = 7.5,
) -> tuple[dict[str, float], dict[str, Any]]:
    """Build conditioned DEM heightfield strictly below road centerline with optional outer horizon berms."""
    s0, s1 = float(s_start_m), float(s_end_m)
    drop, inner_lat = max(float(road_drop_m), 0.02), max(float(clamp_berm_inner_lat_m), 0.0)
    eff_berm_fn = berm_fn
    if outer_berm_enabled and float(outer_berm_height_m) > 0.0:
        ob_h = float(outer_berm_height_m)
        ob_start = max(float(outer_berm_start_lat_m), inner_lat)
        ob_fn = make_natural_horizon_berm_fn(
            start_lat_m=ob_start,
            peak_lat_m=max(float(outer_berm_peak_lat_m), ob_start + 1.0),
            min_h=max(0.0, ob_h * 0.55),
            max_h=max(0.0, ob_h * 1.45),
        )
        if berm_fn is None:
            eff_berm_fn = ob_fn
        else:
            base_berm = berm_fn
            eff_berm_fn = lambda sm, lm: float(base_berm(sm, lm)) + float(ob_fn(sm, lm))

    scan_s0, scan_s1 = s0 - float(s_pad_m), s1 + float(s_pad_m)
    n_scan = max(2, int(math.ceil((scan_s1 - scan_s0) / 80.0)))
    xs, zs = [], []
    for i in range(n_scan + 1):
        sv = scan_s0 + (scan_s1 - scan_s0) * (i / float(n_scan))
        for lat in (-float(lat_margin_m), 0.0, float(lat_margin_m)):
            px, pz = corridor.xz(sv, lat)
            xs.append(px); zs.append(pz)

    x_min, x_max = math.floor(min(xs) / 10.0) * 10.0, math.ceil(max(xs) / 10.0) * 10.0
    z_min, z_max = math.floor(min(zs) / 10.0) * 10.0, math.ceil(max(zs) / 10.0) * 10.0
    nx_i, nz_i = max(2, int(nx)), max(2, int(nz))
    s_bounds, rows, h_min, h_max = (s0, s1 + float(s_pad_m)), [], 1e9, -1e9
    for iz in range(nz_i):
        z = z_max - (z_max - z_min) * (iz / float(nz_i - 1))
        row = [
            r2(corridor.sample_dem_y(x_min + (x_max - x_min) * (ix / float(nx_i - 1)), z, eff_berm_fn, drop, inner_lat, s_bounds, s_override_fn))
            for ix in range(nx_i)
        ]
        h_min, h_max = min(h_min, min(row)), max(h_max, max(row))
        rows.append(row)

    bbox_xz = {"x_min": r2(x_min), "x_max": r2(x_max), "z_min": r2(z_min), "z_max": r2(z_max)}
    dem_hf: dict[str, Any] = {
        "bbox_xz": bbox_xz, "x_min": bbox_xz["x_min"], "x_max": bbox_xz["x_max"],
        "z_min": bbox_xz["z_min"], "z_max": bbox_xz["z_max"], "nx": nx_i, "nz": nz_i,
        "elev_min_m": r2(h_min), "elev_max_m": r2(h_max), "water_y_m": r2(water_y_m), "rows_s_to_n": rows,
    }
    return bbox_xz, dem_hf
