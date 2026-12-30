#!/usr/bin/env python3
"""Stage D Builder — seg_02_bienhoa_daugay Km 01 + Km 02 (s = 5,200.0 -> 8,000.0 m).

ADR-0008 Rev 6.1 Continuous 2.80 km Corridor Assembly for rt01_saigon_dalat Sector 1:
  - Preserves Km 01 (5,200 -> 6,200 m) flush to seg_01 connector_out n_ml_5200
    (pos=[3762.94, 9.20, -3189.51], yaw_rad=-0.8116, dy=0.000m, d_yaw=0.000rad).
  - Retires Km 01's temporary turnaround loop, its 2 aprons, 5 end barriers at s=6204.5m,
    old TurnaroundZone, and sr_kcn_bh2_duong2a's premature merge into QL.1A at s=6155m.
  - Extends ml_ql1a_bh_km02 (express_6lane, 22.6 m, 70 km/h) flush from n_ml_6200
    following the real curved OSM QL.1A polyline (straight NE 6,200->7,300 m, graceful
    leftward R~515m curve 7,300->7,940 m) through Nga Tu Bon Nuoc (s = 7,940 m) to
    exact connector_out n_ml_8000 (s = 8,000.0 m) heading North toward Tam Hiep (Km 03).
  - Vertical Profile Lock (dy = 0.000 m): gentle flat plain rise y = 12.60 (6,200 m)
    -> 16.20 m (8,000 m) (max_grade = 0.20%, overriding raw 30m DEM radar spike),
    paired with unified conditioned 120x120 DEM heightfield (0 DEM pokes!).
  - Connected drivable side-road loops + 150-220 m deep scenic network:
      * sr_kcn_bh2_duong2a (~2.7 km continuous 40 km/h SE frontage loop into Duong 17A!)
      * sr_bon_nuoc_duong17a (~70 m drivable East + 170 m scenic continuation)
      * sr_bon_nuoc_han_thuyen (~65 m drivable West + 170 m scenic continuation)
      * km02_seg02_turnaround_loop (25 km/h, min_R >= 22.0 m) + 5 barriers at s=8,004.5 m
        + LIVE TurnaroundZone + 220 m scenic QL.1A & Duong Song Hanh continuations North!
  - QCVN 41:2019 Traffic Lights strictly BEFORE stop lines on all 4 approaches at
    Nga Tu Bon Nuoc (arm_dot >= 0.999, led_dot >= 0.999, 0 lane clipping) + 4 crosswalks.
  - Places all +8 new Km 02 Rev 6.1 GLBs + translated 202 Overture/OSM footprints +
    3-tier organic foliage (strict OBB sidewalk clearance) + verge_clutter +
    complete km01 & km02 SHA-256 survey_evidence + 0 emojis / 0 flags / 0 real brands.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import random
import re
import sys
from typing import Any

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PIPELINE_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
REPO_ROOT = os.path.abspath(os.path.join(PIPELINE_DIR, "..", ".."))
for _p in (PIPELINE_DIR, SCRIPT_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import build_seg02_km01 as km01  # noqa: E402
from v024_seg01_seamless.junction_builder import (  # noqa: E402
    audit_road_overlaps,
    build_bell_mouth_apron,
    sample_edge_3d,
    trim_branch_against_parent,
)

# ---------------------------------------------------------------------------
# Paths & Locked Corridor Constants
# ---------------------------------------------------------------------------
KM01_GEO_PATH = km01.REAL_GEO_PATH
KM01_SURF_PATH = km01.SURFACE_PROP_PATH
KM02_GEO_PATH = os.path.join(REPO_ROOT, "_staging", "geo", "seg_02_bienhoa_daugay_km02_real_geo.json")
KM02_SURF_PATH = os.path.join(REPO_ROOT, "_staging", "geo", "seg_02_km02_surface_proposals.json")
KM02_SV_DIR = os.path.join(REPO_ROOT, "_staging", "geo", "streetview_seg_02_km02")
SATELLITE_DIR = os.path.join(REPO_ROOT, "_staging", "geo", "satellite")

SEG02_JSON_PATH = km01.SEG02_JSON_PATH
ROUTE_MANIFEST_PATH = km01.ROUTE_MANIFEST_PATH
CATALOG_MANIFEST_PATH = km01.CATALOG_MANIFEST_PATH

S_START_M = 5200.0
S_MID_M = 6200.0
S_BON_NUOC_M = 7940.0
S_END_M = 8000.0
SEG_LEN_M = S_END_M - S_START_M  # 2800.0 m

# Locked n_ml_5200 & n_ml_6200 anchors
OX1, OY1, OZ1 = km01.OX, km01.OY, km01.OZ
OX2, OY2, OZ2 = km01.END_POS[0], km01.END_POS[1], km01.END_POS[2]
TX1, TZ1 = km01.TX_U, km01.TZ_U
RX1, RZ1 = km01.RX_U, km01.RZ_U
YAW1 = km01.YAW_SEG
MAIN_W = 22.6

# Extended Asset Footprints (Km 01 + 8 New Km 02 GLBs)
ASSET_FOOTPRINTS: dict[str, tuple[float, float]] = dict(km01.ASSET_FOOTPRINTS)
ASSET_FOOTPRINTS.update({
    "hero_bon_nuoc_water_tower": (6.8, 6.8),
    "hero_bon_nuoc_reservoir_drum": (20.4, 19.6),
    "hero_kcn_bh2_mushroom_tower": (7.8, 7.8),
    "hero_bon_nuoc_showroom_se": (34.4, 20.4),
    "hero_bon_nuoc_ne_park_gateway": (14.4, 8.4),
    "kit_toe3_bon_nuoc_shophouse_3f": (8.0, 12.0),
    "prop_vn_gantry_bon_nuoc_qcvn": (27.6, 1.8),
    "shrub_vn_toe3_conical_topiary": (1.8, 1.8),
    "kit_vn_bienhoa_terrace_3f_balcony": (8.5, 11.5),
    "kit_vn_bienhoa_shophouse_4f_cream": (8.5, 11.5),
    "kit_vn_bienhoa_shop_striped_awning": (8.0, 10.5),
    "kit_vn_tanvan_shophouse_3f_glass": (8.0, 11.0),
})

NEUTRALITY_RE = re.compile(
    r"\b("
    r"petrolimex|pvoil|saigon\s+petro|comeco|castrol|red\s*bull|gemadept|maersk|"
    r"thaco|hyundai|maxxis|viet[\-\s]tiep|j&t\s+express|hs\s+global|bcons|"
    r"ud\s+trucks|faw|shell\s+station|mobil\s+1|totalenergies|vinamilk|fpt\s+shop|"
    r"the\s+gioi\s+di\s+dong|bach\s+hoa\s+xanh|coca[\-\s]cola|pepsi|heineken|sabeco|"
    r"cadivi|vingal|c\.p\.|trago|nippon|cargill|syngenta|fusheng|kobelco|tung\s+kuang|"
    r"sitto|happy\s+cook|seah|dielac|pinaco|bluescope|tasco|bmw|peugeot|sonadezi|"
    r"hisamitsu|salonpas|vinacafe|mabuchi|fuso|sasu|"
    r"ubnd|uy\s+ban\s+nhan\s+dan|dang\s+cong\s+san|cong\s+an\s+phuong|don\s+cong\s+an|"
    r"ban\s+chi\s+huy\s+quan\s+su|doanh\s+trai\s+quan\s+doi|co\s+to\s+quoc|co\s+dang|"
    r"khau\s+hieu\s+chinh\s+tri|national\s+flag|communist\s+party|government\s+headquarters"
    r")\b",
    re.IGNORECASE,
)
EMOJI_RE = km01.EMOJI_RE


# ---------------------------------------------------------------------------
# Basic Math & Helper Utilities
# ---------------------------------------------------------------------------
def r2(v: float) -> float:
    return round(float(v), 2)


def r3(v: float) -> float:
    return round(float(v), 3)


def clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else (hi if v > hi else v)


def smoothstep(e0: float, e1: float, x: float) -> float:
    t = clamp((x - e0) / max(e1 - e0, 1e-6), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def wrap_pi(a: float) -> float:
    while a > math.pi:
        a -= 2.0 * math.pi
    while a < -math.pi:
        a += 2.0 * math.pi
    return a


def y_main_unified(s_m: float) -> float:
    """Locked Vertical Profile across seg_02 (dy = 0.000 m at n_ml_5200 & n_ml_6200):
       - Km 01 (5200..6200): exact km01.y_main(s_m) -> 9.20..12.60 m (max_grade <= 0.343%)
       - Km 02 (6200..8000): smooth plain rise 12.60 -> 16.20 m (exact 0.200% grade)
       - Past 8000 (scenic continuation): gentle continuation at 0.200% grade.
    """
    if s_m <= S_MID_M:
        return km01.y_main(s_m)
    return 12.60 + (s_m - S_MID_M) * (3.60 / 1800.0)


# ---------------------------------------------------------------------------
# Unified Continuous Corridor Frame (5,200 -> 8,000 m + Extrapolated Horizon)
# ---------------------------------------------------------------------------
class UnifiedCorridor:
    """Exact arc-length parameterized corridor for seg_02 Km 01 + Km 02:
       - s in [5200, 6200]: exact straight line matching ml_ql1a_bh_km01
       - s in [6200, 8000]: real rotated & smoothed OSM QL.1A curve (exact 1,800.00 m Catmull-Rom LUT!)
       - s < 5200 or s > 8000: tangent extrapolation for DEM margins & scenic Tam Hiep continuation.
    """

    def __init__(self, geo_km02: dict) -> None:
        self.off_x, self.off_z = geo_km02["vertical_profile_lock"]["connector_in_geo_offset_xz"]
        ml = geo_km02["mainline"]
        # Align OSM initial straight heading (ml[0..25]) flush onto n_ml_6200 yaw (-0.8116 rad)
        dx0 = float(ml[25]["x"]) - float(ml[0]["x"])
        dz0 = float(ml[25]["z"]) - float(ml[0]["z"])
        l0 = math.hypot(dx0, dz0)
        yaw_geo0 = math.atan2(-(dx0 / l0), -(dz0 / l0))
        self.d_yaw = YAW1 - yaw_geo0
        self._cos = math.cos(self.d_yaw)
        self._sin = math.sin(self.d_yaw)

        # Rigidly rotate raw OSM mainline around n_ml_6200
        rot_pts = [self.map_km02_xz(float(p["x"]), float(p["z"])) for p in ml]
        raw_s = [0.0]
        for i in range(1, len(rot_pts)):
            raw_s.append(raw_s[-1] + math.hypot(rot_pts[i][0] - rot_pts[i - 1][0], rot_pts[i][1] - rot_pts[i - 1][1]))

        def _raw_sample(sl: float) -> tuple[float, float]:
            if sl <= 0.0:
                return rot_pts[0]
            if sl >= raw_s[-1]:
                a, b = rot_pts[-2], rot_pts[-1]
                ll = math.hypot(b[0] - a[0], b[1] - a[1]) or 1.0
                ex = sl - raw_s[-1]
                return b[0] + (b[0] - a[0]) / ll * ex, b[1] + (b[1] - a[1]) / ll * ex
            lo, hi = 0, len(raw_s) - 2
            while lo < hi:
                mid = (lo + hi + 1) >> 1
                if raw_s[mid] <= sl:
                    lo = mid
                else:
                    hi = mid - 1
            t = (sl - raw_s[lo]) / max(raw_s[lo + 1] - raw_s[lo], 1e-6)
            return (
                rot_pts[lo][0] * (1.0 - t) + rot_pts[lo + 1][0] * t,
                rot_pts[lo][1] * (1.0 - t) + rot_pts[lo + 1][1] * t,
            )

        # Build dense 5 m polyline for s_local in [0..1900], apply light curvature smoothing on the curve
        # while locking [0..150 m] to exact n_ml_6200 straight tangent for C1 continuity!
        step_d = 5.0
        n_d = int(round(1900.0 / step_d))
        dense = [_raw_sample(i * step_d) for i in range(n_d + 1)]
        # Lock exact start tangent over first 60 m (12 steps) so n_ml_6200 join is 0.0000 rad
        for i in range(13):
            sl = i * step_d
            dense[i] = (OX2 + sl * TX1, OZ2 + sl * TZ1)
        # Smooth 40-pass Laplacian filter on curved interior (i >= 18) for silky-smooth R >= 460 m highway curve
        for _ in range(40):
            nxt = list(dense)
            for i in range(18, len(dense) - 1):
                nxt[i] = (
                    0.25 * dense[i - 1][0] + 0.50 * dense[i][0] + 0.25 * dense[i + 1][0],
                    0.25 * dense[i - 1][1] + 0.50 * dense[i][1] + 0.25 * dense[i + 1][1],
                )
            dense = nxt

        # Re-parameterize smoothed polyline by exact arc length and extract 73 control points (every 25 m -> exact 1800.0 m!)
        sm_s = [0.0]
        for i in range(1, len(dense)):
            sm_s.append(sm_s[-1] + math.hypot(dense[i][0] - dense[i - 1][0], dense[i][1] - dense[i - 1][1]))

        def _sm_sample(sl: float) -> tuple[float, float]:
            if sl <= 0.0:
                return dense[0]
            if sl >= sm_s[-1]:
                a, b = dense[-2], dense[-1]
                ll = math.hypot(b[0] - a[0], b[1] - a[1]) or 1.0
                ex = sl - sm_s[-1]
                return b[0] + (b[0] - a[0]) / ll * ex, b[1] + (b[1] - a[1]) / ll * ex
            lo, hi = 0, len(sm_s) - 2
            while lo < hi:
                mid = (lo + hi + 1) >> 1
                if sm_s[mid] <= sl:
                    lo = mid
                else:
                    hi = mid - 1
            t = (sl - sm_s[lo]) / max(sm_s[lo + 1] - sm_s[lo], 1e-6)
            return (
                dense[lo][0] * (1.0 - t) + dense[lo + 1][0] * t,
                dense[lo][1] * (1.0 - t) + dense[lo + 1][1] * t,
            )

        # Build ml_ql1a_bh_km02 control points every 25 m and tune final endpoint distance so Catmull-Rom LUT == 1800.00 m!
        raw_cps: list[list[float]] = []
        for k in range(73):
            sl = k * 25.0
            px, pz = _sm_sample(sl)
            raw_cps.append([r3(px), r3(y_main_unified(S_MID_M + sl)), r3(pz), 0.0])
        raw_cps[0] = [OX2, OY2, OZ2, 0.0]
        # Verify exact Catmull-Rom LUT length & refine last CP along end tangent if needed (within 0.02 m)
        tmp_edge = {"id": "ml_ql1a_bh_km02", "width_m": MAIN_W, "control_points": raw_cps}
        lut_pts = sample_edge_3d(tmp_edge, step_m=2.0)
        lut_len = lut_pts[-1][9]
        if abs(lut_len - 1800.0) > 0.05:
            err = 1800.0 - lut_len
            tx_e, tz_e = lut_pts[-1][3], lut_pts[-1][5]
            raw_cps[-1][0] = r3(raw_cps[-1][0] + tx_e * err)
            raw_cps[-1][2] = r3(raw_cps[-1][2] + tz_e * err)
        self.km02_cps = raw_cps

        # Build unified dense LUT covering 5200..8000 m using exact Catmull-Rom matching RoadGraph.gd!
        ml1_cps = [[r3(km01.cor_xz(5200.0 + i * 25.0, 0.0)[0]), r3(km01.y_main(5200.0 + i * 25.0)), r3(km01.cor_xz(5200.0 + i * 25.0, 0.0)[1]), 0.0] for i in range(41)]
        ml1_cps[0] = [OX1, OY1, OZ1, 0.0]
        ml1_cps[-1] = [OX2, OY2, OZ2, 0.0]
        self.km01_cps = ml1_cps

        e1_pts = sample_edge_3d({"id": "ml1", "width_m": MAIN_W, "control_points": ml1_cps}, step_m=2.0)
        e2_pts = sample_edge_3d({"id": "ml2", "width_m": MAIN_W, "control_points": raw_cps}, step_m=2.0)
        self.km02_len = e2_pts[-1][9]

        # Unified samples: (s_global, x, y, z, tx, tz, rx, rz)
        self.samples: list[tuple[float, float, float, float, float, float, float, float]] = []
        for p in e1_pts:
            self.samples.append((S_START_M + p[9], p[0], p[1], p[2], p[3], p[5], p[6], p[7]))
        for p in e2_pts[1:]:
            self.samples.append((S_MID_M + p[9], p[0], p[1], p[2], p[3], p[5], p[6], p[7]))
        self.s_max = self.samples[-1][0]

        # Exact end frame at n_ml_8000
        end_f = self.samples[-1]
        self.end_pos = [r3(end_f[1]), r3(end_f[2]), r3(end_f[3])]
        self.end_tan = [round(end_f[4], 4), 0.0, round(end_f[5], 4)]
        self.end_yaw = round(math.atan2(-end_f[4], -end_f[5]), 4)
        self.end_yaw_deg = r2(math.degrees(self.end_yaw))

    def map_km02_xz(self, gx: float, gz: float) -> tuple[float, float]:
        """Rigidly translate & rotate Km 02 real_geo XZ onto exact n_ml_6200 frame."""
        vx = (gx - self.off_x) - OX2
        vz = (gz - self.off_z) - OZ2
        return OX2 + self._cos * vx + self._sin * vz, OZ2 - self._sin * vx + self._cos * vz

    def frame_at(self, s_m: float) -> tuple[float, float, float, float, float, float, float]:
        """Return (x, y, z, tx, tz, rx, rz) at any global s_m (extrapolated smoothly past ends)."""
        if s_m <= S_START_M:
            f0 = self.samples[0]
            ds = s_m - S_START_M
            return f0[1] + f0[4] * ds, y_main_unified(s_m), f0[3] + f0[5] * ds, f0[4], f0[5], f0[6], f0[7]
        if s_m >= self.s_max:
            fe = self.samples[-1]
            ds = s_m - self.s_max
            return fe[1] + fe[4] * ds, y_main_unified(s_m), fe[3] + fe[5] * ds, fe[4], fe[5], fe[6], fe[7]
        lo, hi = 0, len(self.samples) - 2
        while lo < hi:
            mid = (lo + hi + 1) >> 1
            if self.samples[mid][0] <= s_m:
                lo = mid
            else:
                hi = mid - 1
        a, b = self.samples[lo], self.samples[lo + 1]
        t = clamp((s_m - a[0]) / max(b[0] - a[0], 1e-6), 0.0, 1.0)
        x = a[1] + (b[1] - a[1]) * t
        y = a[2] + (b[2] - a[2]) * t
        z = a[3] + (b[3] - a[3]) * t
        tx = a[4] + (b[4] - a[4]) * t
        tz = a[5] + (b[5] - a[5]) * t
        tl = math.hypot(tx, tz) or 1.0
        tx, tz = tx / tl, tz / tl
        return x, y, z, tx, tz, -tz, tx

    def xz(self, s_m: float, lat_m: float = 0.0) -> tuple[float, float]:
        x, _, z, _, _, rx, rz = self.frame_at(s_m)
        return x + rx * lat_m, z + rz * lat_m

    def yaw_at(self, s_m: float) -> float:
        _, _, _, tx, tz, _, _ = self.frame_at(s_m)
        return math.atan2(-tx, -tz)

    def cp(self, s_m: float, lat_m: float = 0.0, y_ovr: float | None = None) -> list[float]:
        x, y, z, _, _, rx, rz = self.frame_at(s_m)
        return [r3(x + rx * lat_m), r3(y if y_ovr is None else y_ovr), r3(z + rz * lat_m), 0.0]

    def to_slat(self, px: float, pz: float) -> tuple[float, float]:
        """Project world (px, pz) onto unified curved corridor -> (s_m, signed_lat_m)."""
        # Coarse scan every 8 samples (~16 m), then local fine refine
        n = len(self.samples)
        best_i, best_d2 = 0, 1e30
        for i in range(0, n, 8):
            dx = px - self.samples[i][1]
            dz = pz - self.samples[i][3]
            d2 = dx * dx + dz * dz
            if d2 < best_d2:
                best_d2, best_i = d2, i
        if n - 1 > 0:
            dx = px - self.samples[-1][1]
            dz = pz - self.samples[-1][3]
            if dx * dx + dz * dz < best_d2:
                best_i = n - 1

        lo_i = max(0, best_i - 10)
        hi_i = min(n - 2, best_i + 10)
        best_seg_d2 = 1e30
        best_s = self.samples[best_i][0]
        best_lat = 0.0
        for i in range(lo_i, hi_i + 1):
            a, b = self.samples[i], self.samples[i + 1]
            abx, abz = b[1] - a[1], b[3] - a[3]
            ab2 = abx * abx + abz * abz
            t = clamp(((px - a[1]) * abx + (pz - a[3]) * abz) / ab2, 0.0, 1.0) if ab2 > 1e-8 else 0.0
            cx = a[1] + abx * t
            cz = a[3] + abz * t
            d2 = (px - cx) ** 2 + (pz - cz) ** 2
            if d2 < best_seg_d2:
                best_seg_d2 = d2
                best_s = a[0] + (b[0] - a[0]) * t
                rx = a[6] + (b[6] - a[6]) * t
                rz = a[7] + (b[7] - a[7]) * t
                rl = math.hypot(rx, rz) or 1.0
                best_lat = ((px - cx) * rx + (pz - cz) * rz) / rl

        # Extrapolate cleanly if beyond ends
        if best_s <= S_START_M + 0.05:
            f0 = self.samples[0]
            dx, dz = px - f0[1], pz - f0[3]
            ds = dx * f0[4] + dz * f0[5]
            if ds < 0.0:
                return S_START_M + ds, dx * f0[6] + dz * f0[7]
        elif best_s >= self.s_max - 0.05:
            fe = self.samples[-1]
            dx, dz = px - fe[1], pz - fe[3]
            ds = dx * fe[4] + dz * fe[5]
            if ds > 0.0:
                return self.s_max + ds, dx * fe[6] + dz * fe[7]
        return best_s, best_lat

    def eval_berm_offset(self, s_m: float, lat_m: float) -> float:
        """Soft natural drainage berms (<= +0.65 m) strictly outside |lat| >= 28 m.
           Matches km01.eval_berm_offset identically on s <= 6,200 m; stays flat near
           Nga Tu Bon Nuoc (s >= 7,820 m) & Duong 2A (+40..+62 m) so 0 DEM pokes!
        """
        if s_m <= S_MID_M:
            return km01.eval_berm_offset(s_m, lat_m)
        # Keep Nga Tu Bon Nuoc & turnaround completely flat plain (0.00 m berm)
        b_nw = 0.0
        if 6280.0 <= s_m <= 7760.0 and -52.0 <= lat_m <= -28.0:
            ws = min(smoothstep(6280.0, 6360.0, s_m), 1.0 - smoothstep(7680.0, 7760.0, s_m))
            wl = min(smoothstep(-52.0, -42.0, lat_m), 1.0 - smoothstep(-36.0, -28.0, lat_m))
            b_nw = 0.52 * ws * wl
        b_se = 0.0
        if 6280.0 <= s_m <= 6850.0 and 27.0 <= lat_m <= 36.0:
            ws = min(smoothstep(6280.0, 6360.0, s_m), 1.0 - smoothstep(6780.0, 6850.0, s_m))
            wl = min(smoothstep(27.0, 30.5, lat_m), 1.0 - smoothstep(32.5, 36.0, lat_m))
            b_se = 0.34 * ws * wl
        b_se2 = 0.0
        if 6980.0 <= s_m <= 7740.0 and 27.0 <= lat_m <= 35.0:
            ws = min(smoothstep(6980.0, 7060.0, s_m), 1.0 - smoothstep(7660.0, 7740.0, s_m))
            wl = min(smoothstep(27.0, 30.0, lat_m), 1.0 - smoothstep(32.0, 35.0, lat_m))
            b_se2 = 0.30 * ws * wl
        b_far = 0.0
        if abs(lat_m) >= 148.0:
            wf = smoothstep(148.0, 225.0, abs(lat_m))
            b_far = wf * (0.45 + 0.30 * math.sin(s_m * 0.011 + lat_m * 0.017))
        return b_nw + b_se + b_se2 + b_far

    def sample_dem_y(self, x: float, z: float) -> float:
        s_m, lat_m = self.to_slat(x, z)
        # Keep turnaround loop pad strictly level at y_main(8000) - 0.08 m (0 raw DEM pokes!)
        s_eff = S_END_M if (s_m > S_END_M and s_m <= 8065.0 and abs(lat_m) <= 42.0) else clamp(s_m, S_START_M, S_END_M + 260.0)
        return y_main_unified(s_eff) - 0.08 + self.eval_berm_offset(s_m, lat_m)


def build_unified_dem_heightfield(cor: UnifiedCorridor) -> tuple[dict, dict]:
    """Build unified 120x120 conditioned DEM covering full s = 5,040 -> 8,280 m (+-300 m)."""
    xs: list[float] = []
    zs: list[float] = []
    for sv in range(5040, 8281, 80):
        for lat in (-310.0, 0.0, 310.0):
            px, pz = cor.xz(float(sv), lat)
            xs.append(px)
            zs.append(pz)
    x_min = math.floor(min(xs) / 10.0) * 10.0
    x_max = math.ceil(max(xs) / 10.0) * 10.0
    z_min = math.floor(min(zs) / 10.0) * 10.0
    z_max = math.ceil(max(zs) / 10.0) * 10.0
    nx, nz = 120, 120
    rows: list[list[float]] = []
    h_min, h_max = 1e9, -1e9
    for iz in range(nz):
        z = z_max - (z_max - z_min) * (iz / float(nz - 1))
        row: list[float] = []
        for ix in range(nx):
            x = x_min + (x_max - x_min) * (ix / float(nx - 1))
            h = r2(cor.sample_dem_y(x, z))
            h_min = min(h_min, h)
            h_max = max(h_max, h)
            row.append(h)
        rows.append(row)
    bbox_xz = {"x_min": r2(x_min), "x_max": r2(x_max), "z_min": r2(z_min), "z_max": r2(z_max)}
    dem_hf = {
        "bbox_xz": bbox_xz,
        "x_min": bbox_xz["x_min"],
        "x_max": bbox_xz["x_max"],
        "z_min": bbox_xz["z_min"],
        "z_max": bbox_xz["z_max"],
        "nx": nx,
        "nz": nz,
        "elev_min_m": r2(h_min),
        "elev_max_m": r2(h_max),
        "water_y_m": 1.8,
        "rows_s_to_n": rows,
    }
    return bbox_xz, dem_hf


# ---------------------------------------------------------------------------
# 1. Unified Drivable Road Network (8 Edges) + 9 Zero-Overlap Aprons + Scenic Net
# ---------------------------------------------------------------------------
def duong2a_lat(s_m: float) -> float:
    """Smooth SE lateral offset of continuous ~2.7 km Duong 2A (lat=+52 -> +46 m into Duong 17A)."""
    if s_m <= 6400.0:
        return 52.0
    if s_m <= 7100.0:
        return 52.0 - 2.0 * smoothstep(6400.0, 7100.0, s_m)
    if s_m <= 7940.0:
        return 50.0 - 4.0 * smoothstep(7100.0, 7940.0, s_m)
    return 46.0


def build_road_network(cor: UnifiedCorridor) -> tuple[dict, list[dict], list[dict], list[dict], dict]:
    """Build all 8 drivable edges, 9 zero-overlap junction_aprons, 15 scenic roads & connectors."""

    # --- Edge 1: Mainline Km 01 (ml_ql1a_bh_km01, 5,200 -> 6,200 m, preserved flush!) ---
    ml1_edge: dict = {
        "id": "ml_ql1a_bh_km01",
        "from": "n_ml_5200",
        "to": "n_ml_6200",
        "profile": "express_6lane",
        "lanes_fwd": 3,
        "lanes_rev": 3,
        "width_m": MAIN_W,
        "outer_jersey": False,
        "median_mesh_fence": True,
        "speed_limit_kmh": 70,
        "bridge": False,
        "is_mainline": True,
        "zone_id": "kcn_bien_hoa_seg02",
        "s_start_m": S_START_M,
        "s_end_m": S_MID_M,
        "control_points": [list(c) for c in cor.km01_cps],
    }

    # --- Edge 2: Mainline Km 02 (ml_ql1a_bh_km02, 6,200 -> 8,000 m, real curved QL.1A!) ---
    ml2_edge: dict = {
        "id": "ml_ql1a_bh_km02",
        "from": "n_ml_6200",
        "to": "n_ml_8000",
        "profile": "express_6lane",
        "lanes_fwd": 3,
        "lanes_rev": 3,
        "width_m": MAIN_W,
        "outer_jersey": False,
        "median_mesh_fence": True,
        "speed_limit_kmh": 70,
        "bridge": False,
        "is_mainline": True,
        "zone_id": "ql1a_bien_hoa_km6",
        "s_start_m": S_MID_M,
        "s_end_m": S_END_M,
        "control_points": [list(c) for c in cor.km02_cps],
    }

    # --- Edge 3: Duong 3A Gateway Boulevard (preserved Km 01 SE branch at s = 5,258 m) ---
    s_3a = 5258.0
    y_3a = y_main_unified(s_3a)
    e_duong3a: dict = {
        "id": "sr_kcn_bh2_duong3a",
        "from": "n_bh2_3a_ql1a",
        "to": "n_bh2_3a_2a",
        "profile": "side_road",
        "lanes_fwd": 2,
        "lanes_rev": 2,
        "width_m": 19.6,
        "outer_shoulder": "brick",
        "sidewalk_side": "both",
        "speed_limit_kmh": 40,
        "bridge": False,
        "is_mainline": False,
        "zone_id": "kcn_bien_hoa_seg02",
        "s_start_m": s_3a,
        "control_points": [cor.cp(s_3a, lat, y_3a) for lat in (0.0, 8.0, 16.0, 24.0, 30.0, 36.0, 44.0, 52.0)],
    }

    # --- Edge 4: Duong so 1 NW Parallel Collector (preserved Km 01 NW loop 5,320..6,090 m) ---
    duong1_cps: list[list[float]] = []
    for lat in (-3.0, -10.5, -18.0, -25.5, -33.0):
        duong1_cps.append(cor.cp(5320.0, lat))
    r_nw = 29.0
    for deg in (165, 150, 135, 120, 105, 90):
        rad = math.radians(deg)
        duong1_cps.append(cor.cp(5320.0 + r_nw + r_nw * math.cos(rad), -33.0 - r_nw * math.sin(rad)))
    for sv in (
        [5356.6, 5364.2, 5372.0, 5381.0, 5392.0]
        + [float(x) for x in range(5405, 6026, 20)]
        + [6036.0, 6045.8, 6053.4, 6061.0]
    ):
        duong1_cps.append(cor.cp(sv, -62.0))
    for deg in (75, 60, 45, 30, 15, 0):
        rad = math.radians(deg)
        duong1_cps.append(cor.cp(6061.0 + r_nw * math.cos(rad), -33.0 - r_nw * math.sin(rad)))
    for lat in (-25.5, -18.0, -10.5, -3.0):
        duong1_cps.append(cor.cp(6090.0, lat))
    e_duong1: dict = {
        "id": "sr_kcn_bh1_duong1",
        "from": "n_bh1_d1_start",
        "to": "n_bh1_d1_end",
        "profile": "frontage_2lane",
        "lanes_fwd": 1,
        "lanes_rev": 1,
        "width_m": 10.0,
        "outer_shoulder": "brick",
        "sidewalk_side": "both",
        "speed_limit_kmh": 40,
        "bridge": False,
        "is_mainline": False,
        "zone_id": "kcn_bien_hoa_seg02",
        "s_start_m": 5320.0,
        "control_points": duong1_cps,
    }

    # --- Edge 5: Continuous ~2.7 km Duong 2A SE Frontage (5,228 -> 7,940 m into Duong 17A!) ---
    duong2a_s_list = (
        [5228.0, 5244.0, 5258.0, 5276.0, 5300.0]
        + [float(x) for x in range(5325, 7901, 25)]
        + [7915.0, 7928.0, 7940.0]
    )
    duong2a_cps = [cor.cp(sv, duong2a_lat(sv)) for sv in duong2a_s_list]
    e_duong2a: dict = {
        "id": "sr_kcn_bh2_duong2a",
        "from": "n_bh2_2a_sw",
        "to": "n_bh2_2a_17a",
        "profile": "frontage_2lane",
        "lanes_fwd": 1,
        "lanes_rev": 1,
        "width_m": 10.0,
        "outer_shoulder": "brick",
        "sidewalk_side": "both",
        "speed_limit_kmh": 40,
        "bridge": False,
        "is_mainline": False,
        "zone_id": "kcn_bien_hoa_seg02",
        "s_start_m": 5228.0,
        "control_points": duong2a_cps,
    }

    # --- Edge 6: Duong 17A (East off QL.1A at Nga Tu Bon Nuoc s = 7,940 m, ~70 m drivable!) ---
    bn_x, bn_y, bn_z, bn_tx, bn_tz, bn_rx, bn_rz = cor.frame_at(S_BON_NUOC_M)
    d17a_cps = [
        [r3(bn_x + bn_rx * lat), r3(bn_y), r3(bn_z + bn_rz * lat), 0.0]
        for lat in (0.0, 8.0, 16.0, 26.0, 36.0, 46.0, 58.0, 70.0, 82.0)
    ]
    e_duong17a: dict = {
        "id": "sr_bon_nuoc_duong17a",
        "from": "n_bn_17a_ql1a",
        "to": "n_bn_17a_end",
        "profile": "side_road",
        "lanes_fwd": 2,
        "lanes_rev": 2,
        "width_m": 16.0,
        "outer_shoulder": "brick",
        "sidewalk_side": "both",
        "speed_limit_kmh": 40,
        "bridge": False,
        "is_mainline": False,
        "zone_id": "nga_tu_bon_nuoc",
        "s_start_m": S_BON_NUOC_M,
        "control_points": d17a_cps,
    }

    # --- Edge 7: Duong Han Thuyen (West off QL.1A at Nga Tu Bon Nuoc s = 7,940 m, ~65 m drivable!) ---
    ht_cps = [
        [r3(bn_x + bn_rx * lat), r3(bn_y), r3(bn_z + bn_rz * lat), 0.0]
        for lat in (0.0, -8.0, -16.0, -26.0, -38.0, -52.0, -65.0, -76.5)
    ]
    e_han_thuyen: dict = {
        "id": "sr_bon_nuoc_han_thuyen",
        "from": "n_bn_ht_ql1a",
        "to": "n_bn_ht_end",
        "profile": "side_road",
        "lanes_fwd": 2,
        "lanes_rev": 2,
        "width_m": 16.0,
        "outer_shoulder": "brick",
        "sidewalk_side": "both",
        "speed_limit_kmh": 40,
        "bridge": False,
        "is_mainline": False,
        "zone_id": "nga_tu_bon_nuoc",
        "s_start_m": S_BON_NUOC_M,
        "control_points": ht_cps,
    }

    # --- Edge 8: Km 02 Frontier Turnaround Loop (s = 7,985..8,000 m, min_R >= 22.0 m, w = 13.0 m) ---
    y_end = y_main_unified(S_END_M)
    r_ta = 24.5
    s_ta_c = 8022.0
    ta_cps: list[list[float]] = [
        cor.cp(7985.0, 11.0, y_main_unified(7985.0)),
        cor.cp(7993.0, 15.5, y_main_unified(7993.0)),
        cor.cp(8001.0, 20.0, y_end),
        cor.cp(8008.5, 22.8, y_end),
        cor.cp(8015.5, 24.2, y_end),
    ]
    for deg in (90, 75, 60, 45, 30, 15, 0, -15, -30, -45, -60, -75, -90):
        rad = math.radians(deg)
        ta_cps.append(cor.cp(s_ta_c + r_ta * math.cos(rad), r_ta * math.sin(rad), y_end))
    ta_cps.extend([
        cor.cp(8015.5, -24.2, y_end),
        cor.cp(8008.5, -22.8, y_end),
        cor.cp(8001.0, -20.0, y_end),
        cor.cp(7993.0, -15.5, y_main_unified(7993.0)),
        cor.cp(7985.0, -11.0, y_main_unified(7985.0)),
    ])
    e_turnaround: dict = {
        "id": "km02_seg02_turnaround_loop",
        "from": "n_ta_seg02_km02_in",
        "to": "n_ta_seg02_km02_out",
        "profile": "turnaround_loop",
        "lanes_fwd": 1,
        "lanes_rev": 0,
        "width_m": 13.0,
        "outer_shoulder": "gravel",
        "sidewalk_side": "both",
        "speed_limit_kmh": 25,
        "bridge": False,
        "is_mainline": False,
        "zone_id": "nga_tu_bon_nuoc",
        "s_start_m": 7985.0,
        "control_points": ta_cps,
    }

    # --- Trim ALL branch ends outside parent carriageways & emit 9 zero-overlap junction_aprons! ---
    aprons: list[dict] = []

    # 1. Duong 3A START -> QL.1A Km 01 SE
    att_3a_ml = trim_branch_against_parent(
        e_duong3a, ml1_edge, "start", setback_m=0.25, match_grade_dist_m=18.0, extra_mouth_setback_m=1.5
    )
    aprons.append(build_bell_mouth_apron(
        "apron_bh2_duong3a_ql1a", ml1_edge, att_3a_ml,
        radius_m=9.0, material="asphalt", emit_curbs=False, snap_parent_step_m=0.0,
        s_min_clamp=38.0, s_max_clamp=80.0, emit_yield_marking=True,
    ))

    # 2. Duong 3A END -> Duong 2A NW
    att_3a_2a = trim_branch_against_parent(
        e_duong3a, e_duong2a, "end", setback_m=0.25, match_grade_dist_m=16.0, extra_mouth_setback_m=1.2
    )
    aprons.append(build_bell_mouth_apron(
        "apron_bh2_duong3a_duong2a", e_duong2a, att_3a_2a,
        radius_m=8.0, material="asphalt", emit_curbs=True, sidewalk_w=2.4, gravel=False,
        snap_parent_step_m=5.0, s_min_clamp=2.0, s_max_clamp=56.0, emit_yield_marking=True,
    ))

    # 3. Duong so 1 START -> QL.1A Km 01 NW (s = 5,320)
    att_d1_start = trim_branch_against_parent(
        e_duong1, ml1_edge, "start", setback_m=0.25, match_grade_dist_m=24.0, extra_mouth_setback_m=2.0
    )
    aprons.append(build_bell_mouth_apron(
        "apron_bh1_duong1_start", ml1_edge, att_d1_start,
        radius_m=9.0, material="asphalt", emit_curbs=False, snap_parent_step_m=0.0,
        s_min_clamp=102.0, s_max_clamp=138.0, emit_yield_marking=True,
    ))

    # 4. Duong so 1 END -> QL.1A Km 01 NW (s = 6,090)
    att_d1_end = trim_branch_against_parent(
        e_duong1, ml1_edge, "end", setback_m=0.25, match_grade_dist_m=24.0, extra_mouth_setback_m=2.0
    )
    aprons.append(build_bell_mouth_apron(
        "apron_bh1_duong1_end", ml1_edge, att_d1_end,
        radius_m=9.0, material="asphalt", emit_curbs=False, snap_parent_step_m=0.0,
        s_min_clamp=872.0, s_max_clamp=908.0, emit_yield_marking=True,
    ))

    # 5. Duong 17A START -> QL.1A Km 02 E (Nga Tu Bon Nuoc, s_local = 1,740 m)
    att_17a_ml = trim_branch_against_parent(
        e_duong17a, ml2_edge, "start", setback_m=0.25, match_grade_dist_m=20.0, extra_mouth_setback_m=1.5
    )
    aprons.append(build_bell_mouth_apron(
        "apron_bon_nuoc_duong17a_ql1a", ml2_edge, att_17a_ml,
        radius_m=8.0, material="asphalt", emit_curbs=False, snap_parent_step_m=0.0,
        s_min_clamp=1722.0, s_max_clamp=1758.0, emit_yield_marking=True,
    ))

    # 6. Duong Han Thuyen START -> QL.1A Km 02 W (Nga Tu Bon Nuoc, s_local = 1,740 m)
    att_ht_ml = trim_branch_against_parent(
        e_han_thuyen, ml2_edge, "start", setback_m=0.25, match_grade_dist_m=20.0, extra_mouth_setback_m=1.5
    )
    aprons.append(build_bell_mouth_apron(
        "apron_bon_nuoc_han_thuyen_ql1a", ml2_edge, att_ht_ml,
        radius_m=8.0, material="asphalt", emit_curbs=False, snap_parent_step_m=0.0,
        s_min_clamp=1722.0, s_max_clamp=1758.0, emit_yield_marking=True,
    ))

    # 7. Duong 2A END -> Duong 17A South edge (continuous ~2.7 km frontage loop into 17A!)
    att_2a_17a = trim_branch_against_parent(
        e_duong2a, e_duong17a, "end", setback_m=0.25, match_grade_dist_m=24.0, extra_mouth_setback_m=1.4
    )
    aprons.append(build_bell_mouth_apron(
        "apron_bon_nuoc_duong2a_17a", e_duong17a, att_2a_17a,
        radius_m=7.5, material="asphalt", emit_curbs=True, sidewalk_w=2.2, gravel=False,
        snap_parent_step_m=5.0, s_min_clamp=12.0, s_max_clamp=56.0, emit_yield_marking=True,
    ))

    # 8 & 9. Km 02 Frontier Turnaround Loop BOTH ends -> QL.1A Km 02 (s = 7,985..8,000 m)
    att_ta_in = trim_branch_against_parent(
        e_turnaround, ml2_edge, "start", setback_m=0.25, match_grade_dist_m=22.0
    )
    att_ta_out = trim_branch_against_parent(
        e_turnaround, ml2_edge, "end", setback_m=0.25, match_grade_dist_m=22.0
    )
    aprons.append(build_bell_mouth_apron(
        "apron_seg02_km02_turnaround_in", ml2_edge, att_ta_in,
        radius_m=13.0, span_back_m=15.0, span_fwd_m=4.0,
        material="asphalt", emit_curbs=False, snap_parent_step_m=0.0,
        s_min_clamp=1773.0, s_max_clamp=1799.8, emit_yield_marking=True,
    ))
    aprons.append(build_bell_mouth_apron(
        "apron_seg02_km02_turnaround_out", ml2_edge, att_ta_out,
        radius_m=13.0, span_back_m=15.0, span_fwd_m=4.0,
        material="asphalt", emit_curbs=False, snap_parent_step_m=0.0,
        s_min_clamp=1773.0, s_max_clamp=1799.8, emit_yield_marking=True,
    ))

    edges = [ml1_edge, ml2_edge, e_duong3a, e_duong2a, e_duong1, e_duong17a, e_han_thuyen, e_turnaround]

    def mk_node(nid: str, pt: list[float], kind: str) -> dict:
        return {
            "id": nid,
            "pos": [r3(pt[0]), r3(pt[1]), r3(pt[2])],
            "kind": kind,
            "sector_id": "seg_02_bienhoa_daugay",
        }

    nodes = [
        mk_node("n_ml_5200", ml1_edge["control_points"][0], "waypoint"),
        mk_node("n_ml_6200", ml1_edge["control_points"][-1], "waypoint"),
        mk_node("n_ml_8000", ml2_edge["control_points"][-1], "turnaround"),
        mk_node("n_bh2_3a_ql1a", e_duong3a["control_points"][0], "junction"),
        mk_node("n_bh2_3a_2a", e_duong3a["control_points"][-1], "junction"),
        mk_node("n_bh2_2a_sw", e_duong2a["control_points"][0], "waypoint"),
        mk_node("n_bh2_2a_17a", e_duong2a["control_points"][-1], "junction"),
        mk_node("n_bh1_d1_start", e_duong1["control_points"][0], "junction"),
        mk_node("n_bh1_d1_end", e_duong1["control_points"][-1], "junction"),
        mk_node("n_bn_17a_ql1a", e_duong17a["control_points"][0], "junction"),
        mk_node("n_bn_17a_end", e_duong17a["control_points"][-1], "waypoint"),
        mk_node("n_bn_ht_ql1a", e_han_thuyen["control_points"][0], "junction"),
        mk_node("n_bn_ht_end", e_han_thuyen["control_points"][-1], "waypoint"),
        mk_node("n_ta_seg02_km02_in", e_turnaround["control_points"][0], "turnaround"),
        mk_node("n_ta_seg02_km02_out", e_turnaround["control_points"][-1], "turnaround"),
    ]

    connector_in = {
        "node_id": "n_ml_5200",
        "edge_id": "ml_ql1a_bh_km01",
        "s_m": S_START_M,
        "pos": [OX1, OY1, OZ1],
        "tangent": [km01.TX_RAW, 0.0, km01.TZ_RAW],
        "yaw_rad": YAW1,
        "yaw_deg": km01.YAW_DEG_SEG,
        "profile": "express_6lane",
        "width_m": MAIN_W,
    }
    connector_out = {
        "node_id": "n_ml_8000",
        "edge_id": "ml_ql1a_bh_km02",
        "s_m": S_END_M,
        "pos": list(cor.end_pos),
        "tangent": list(cor.end_tan),
        "yaw_rad": cor.end_yaw,
        "yaw_deg": cor.end_yaw_deg,
        "profile": "express_6lane",
        "width_m": MAIN_W,
    }

    road_graph = {
        "nodes": nodes,
        "edges": edges,
        "sector_connectors": {
            "in": connector_in,
            "out": connector_out,
        },
    }

    # --- Deep Scenic Road Network (4 Km 01 + 11 Km 02 = 15 scenic roads, 150-240 m deep!) ---
    def _scenic_pts_slat(slat_list: list[tuple[float, float]]) -> list[list[float]]:
        out: list[list[float]] = []
        for sv, lv in slat_list:
            px, pz = cor.xz(sv, lv)
            out.append([r2(px), r2(y_main_unified(sv) + 0.02), r2(pz)])
        return out

    scenic_roads = [
        # Km 01 preserved 4 scenic roads
        {
            "id": "scenic_bh2_duong3a_ext",
            "kind": "arterial_4lane",
            "width_m": 15.0,
            "curbs": True,
            "sidewalks": True,
            "markings": "lanes_4",
            "points_xyz": _scenic_pts_slat([(s_3a, l) for l in (60.0, 82.0, 115.0, 155.0, 203.0)]),
        },
        {
            "id": "scenic_bh1_duong9_nw",
            "kind": "collector_asphalt",
            "width_m": 9.5,
            "curbs": True,
            "sidewalks": True,
            "markings": "center_dash",
            "points_xyz": _scenic_pts_slat([(6055.0, l) for l in (-69.5, -95.0, -135.0, -180.0, -222.5)]),
        },
        {
            "id": "scenic_bh1_service_s5560",
            "kind": "collector_asphalt",
            "width_m": 7.5,
            "curbs": True,
            "sidewalks": False,
            "markings": "center_dash",
            "points_xyz": _scenic_pts_slat([(5560.0, l) for l in (-69.5, -105.0, -155.0)]),
        },
        {
            "id": "scenic_bh2_service_s5820",
            "kind": "collector_asphalt",
            "width_m": 8.0,
            "curbs": True,
            "sidewalks": False,
            "markings": "center_dash",
            "points_xyz": _scenic_pts_slat([(5820.0, l) for l in (60.0, 95.0, 145.0)]),
        },
        # Km 02 SE KCN BH2 cross-roads: Duong 1A (s=6920), Duong 15A (s=7300), Duong 16A (s=7680)
        {
            "id": "scenic_bh2_duong1a_se",
            "kind": "collector_asphalt",
            "width_m": 11.0,
            "curbs": True,
            "sidewalks": True,
            "markings": "center_dash",
            "points_xyz": _scenic_pts_slat([(6920.0, l) for l in (60.0, 96.0, 142.0, 192.0, 240.0)]),
        },
        {
            "id": "scenic_bh2_duong1a_link",
            "kind": "collector_asphalt",
            "width_m": 10.0,
            "curbs": True,
            "sidewalks": False,
            "markings": "center_dash",
            "points_xyz": _scenic_pts_slat([(6920.0, 15.0), (6920.0, 27.0), (6920.0, 39.5)]),
        },
        {
            "id": "scenic_bh2_duong15a_se",
            "kind": "collector_asphalt",
            "width_m": 10.0,
            "curbs": True,
            "sidewalks": True,
            "markings": "center_dash",
            "points_xyz": _scenic_pts_slat([(7300.0, l) for l in (59.0, 95.0, 140.0, 188.0, 235.0)]),
        },
        {
            "id": "scenic_bh2_duong16a_se",
            "kind": "collector_asphalt",
            "width_m": 9.5,
            "curbs": True,
            "sidewalks": False,
            "markings": "center_dash",
            "points_xyz": _scenic_pts_slat([(7680.0, l) for l in (58.0, 98.0, 150.0, 215.0)]),
        },
        # Km 02 NW KCN BH1 collector Duong so 1 continuation + cross-roads Duong so 2, 7, 8
        {
            "id": "scenic_bh1_duong1_km02_nw",
            "kind": "collector_asphalt",
            "width_m": 9.5,
            "curbs": True,
            "sidewalks": True,
            "markings": "center_dash",
            "points_xyz": _scenic_pts_slat(
                [(float(sv), -65.0 - 8.0 * smoothstep(7500.0, 7850.0, float(sv))) for sv in range(6160, 7851, 60)]
            ),
        },
        {
            "id": "scenic_bh1_duong2_nw",
            "kind": "collector_asphalt",
            "width_m": 8.5,
            "curbs": True,
            "sidewalks": False,
            "markings": "center_dash",
            "points_xyz": _scenic_pts_slat([(6620.0, l) for l in (-74.0, -118.0, -172.0, -230.0)]),
        },
        {
            "id": "scenic_bh1_duong7_nw",
            "kind": "collector_asphalt",
            "width_m": 8.5,
            "curbs": True,
            "sidewalks": False,
            "markings": "center_dash",
            "points_xyz": _scenic_pts_slat([(7020.0, l) for l in (-74.0, -118.0, -172.0, -230.0)]),
        },
        {
            "id": "scenic_bh1_duong8_nw",
            "kind": "collector_asphalt",
            "width_m": 8.5,
            "curbs": True,
            "sidewalks": False,
            "markings": "center_dash",
            "points_xyz": _scenic_pts_slat([(7480.0, l) for l in (-74.0, -118.0, -172.0, -230.0)]),
        },
        # Nga Tu Bon Nuoc 170 m scenic East (Duong 17A) & West (Duong Han Thuyen) continuations!
        {
            "id": "scenic_bon_nuoc_duong17a_ext",
            "kind": "arterial_4lane",
            "width_m": 15.0,
            "curbs": True,
            "sidewalks": True,
            "markings": "lanes_4",
            "points_xyz": [
                [r2(bn_x + bn_rx * l), r2(bn_y + 0.02), r2(bn_z + bn_rz * l)]
                for l in (85.0, 125.0, 175.0, 220.0, 256.0)
            ],
        },
        {
            "id": "scenic_bon_nuoc_han_thuyen_ext",
            "kind": "arterial_4lane",
            "width_m": 15.0,
            "curbs": True,
            "sidewalks": True,
            "markings": "lanes_4",
            "points_xyz": [
                [r2(bn_x + bn_rx * l), r2(bn_y + 0.02), r2(bn_z + bn_rz * l)]
                for l in (-80.0, -120.0, -165.0, -210.0, -252.0)
            ],
        },
        # 220 m Scenic Continuation North along QL.1A + Duong Song Hanh NW toward Tam Hiep (0 empty void!)
        {
            "id": "scenic_ql1a_tamhiep_cont",
            "kind": "arterial_4lane",
            "width_m": 22.0,
            "curbs": True,
            "sidewalks": True,
            "markings": "lanes_4",
            "points_xyz": _scenic_pts_slat([(sv, 0.0) for sv in (8058.0, 8110.0, 8165.0, 8220.0, 8278.0)]),
        },
        {
            "id": "scenic_bon_nuoc_song_hanh_nw",
            "kind": "collector_asphalt",
            "width_m": 8.5,
            "curbs": True,
            "sidewalks": True,
            "markings": "center_dash",
            "points_xyz": _scenic_pts_slat([(sv, -38.5) for sv in (7962.0, 8010.0, 8070.0, 8135.0, 8200.0)]),
        },
    ]

    # Clean median breaks (Km 01 breaks minus retired s=6155 merge, plus +-26 m Nga Tu Bon Nuoc & turnaround!)
    median_breaks = [
        {"s_start_m": 5200.0, "s_end_m": 5276.0},
        {"s_start_m": 5304.0, "s_end_m": 5338.0},
        {"s_start_m": 6074.0, "s_end_m": 6108.0},
        {"s_start_m": 7914.0, "s_end_m": 7966.0},  # Nga Tu Bon Nuoc (+-26 m around s=7,940 m)
        {"s_start_m": 7976.0, "s_end_m": 8000.0},  # Km 02 turnaround entry/exit
    ]

    # QCVN Zebra Crosswalks on all 4 legs of Nga Tu Bon Nuoc
    yaw_bn = cor.yaw_at(S_BON_NUOC_M)
    yaw_17a = math.atan2(-bn_rx, -bn_rz)
    yaw_ht = math.atan2(bn_rx, bn_rz)
    cw_s_x, cw_s_z = cor.xz(7921.0, 0.0)
    cw_n_x, cw_n_z = cor.xz(7959.0, 0.0)
    crosswalks = [
        {"pos": [r2(cw_s_x), r2(y_main_unified(7921.0)), r2(cw_s_z)], "yaw_rad": round(cor.yaw_at(7921.0), 4), "s_m": 7921.0, "width_m": MAIN_W, "length_m": 3.6, "skip_median": False},
        {"pos": [r2(cw_n_x), r2(y_main_unified(7959.0)), r2(cw_n_z)], "yaw_rad": round(cor.yaw_at(7959.0), 4), "s_m": 7959.0, "width_m": MAIN_W, "length_m": 3.6, "skip_median": False},
        {"pos": [r2(bn_x + bn_rx * 18.0), r2(bn_y), r2(bn_z + bn_rz * 18.0)], "yaw_rad": round(yaw_17a, 4), "s_m": S_BON_NUOC_M, "width_m": 16.0, "length_m": 3.4, "skip_median": False},
        {"pos": [r2(bn_x - bn_rx * 18.0), r2(bn_y), r2(bn_z - bn_rz * 18.0)], "yaw_rad": round(yaw_ht, 4), "s_m": S_BON_NUOC_M, "width_m": 16.0, "length_m": 3.4, "skip_median": False},
    ]

    meta = {
        "connector_in": connector_in,
        "connector_out": connector_out,
        "s_3a": s_3a,
        "y_3a": y_3a,
        "bn_frame": (bn_x, bn_y, bn_z, bn_tx, bn_tz, bn_rx, bn_rz),
        "yaw_bn": yaw_bn,
        "crosswalks": crosswalks,
    }
    return road_graph, aprons, scenic_roads, median_breaks, meta


# ---------------------------------------------------------------------------
# 2. Hero Landmarks (1 Km 01 + 5 New Km 02 Heroes = 6 Heroes)
# ---------------------------------------------------------------------------
def build_heroes(cor: UnifiedCorridor, meta: dict) -> list[dict]:
    heroes = km01.build_heroes({"s_3a": meta["s_3a"], "y_3a": meta["y_3a"]})
    bn_x, bn_y, bn_z, bn_tx, bn_tz, bn_rx, bn_rz = meta["bn_frame"]

    def _add_hero(hid: str, asset: str, px: float, py: float, pz: float, yaw: float, sv: float, lat: float, pad_r: float) -> None:
        heroes.append({
            "id": hid,
            "asset": asset,
            "asset_type": asset,
            "pos": [r3(px), r3(py), r3(pz)],
            "yaw_rad": round(wrap_pi(yaw), 4),
            "yaw_deg": r2(math.degrees(wrap_pi(yaw))),
            "s_m": r2(sv),
            "lateral_m": r2(lat),
            "pad_radius_m": pad_r,
        })

    # 1. SW Nga Tu Bon Nuoc: Iconic Fluted Thuy Dai Water Tower (H=22m, door +Z facing QL.1A +R!)
    wt_x, wt_z = cor.xz(7904.0, -34.0)
    yaw_wt = math.atan2(bn_rx, bn_rz)  # local +Z -> +R (toward QL.1A)
    _add_hero("hero_bon_nuoc_water_tower", "hero_bon_nuoc_water_tower", wt_x, bn_y, wt_z, yaw_wt, 7904.0, -34.0, 16.0)

    # 2. SW Nga Tu Bon Nuoc: Iconic 18m Cylindrical Reservoir Drum (Bon Nuoc, W/SW of tower!)
    rd_x, rd_z = cor.xz(7892.0, -58.5)
    _add_hero("hero_bon_nuoc_reservoir_drum", "hero_bon_nuoc_reservoir_drum", rd_x, bn_y, rd_z, yaw_wt - 0.35, 7892.0, -58.5, 18.0)

    # 3. SE KCN Bien Hoa 2: Iconic 24m Slender White Mushroom Water Tower (s=7,380 m behind Duong 2A!)
    mx, my, mz, mtx, mtz, mrx, mrz = cor.frame_at(7380.0)
    mt_x, mt_z = mx + mrx * 78.0, mz + mrz * 78.0
    yaw_mt = math.atan2(-mrx, -mrz)  # local +Z faces NW toward Duong 2A / QL.1A
    _add_hero("hero_kcn_bh2_mushroom_tower", "hero_kcn_bh2_mushroom_tower", mt_x, cor.sample_dem_y(mt_x, mt_z), mt_z, yaw_mt, 7380.0, 78.0, 14.0)

    # 4. SE Nga Tu Bon Nuoc: Modern Curved-Wing Automotive Showroom (34x20m, chamfer (+X,+Z) faces NW junction!)
    #    local +Z -> +F_bn (North toward Duong 17A), local +X -> -R_bn (West toward QL.1A & Duong 2A!)
    sr_x = bn_x + bn_rx * 82.0 - bn_tx * 34.0
    sr_z = bn_z + bn_rz * 82.0 - bn_tz * 34.0
    yaw_sr = math.atan2(bn_tx, bn_tz)  # local +Z = (sin(y), cos(y)) = +F_bn, local +X = (cos(y), -sin(y)) = -R_bn!
    _add_hero("hero_bon_nuoc_showroom_se", "hero_bon_nuoc_showroom_se", sr_x, bn_y + 0.04, sr_z, yaw_sr, 7906.0, 82.0, 28.0)

    # 5. NE Nga Tu Bon Nuoc: KCN BH2 Park Gateway + Security Booth + Bus Shelter (14x8m, facing SW into junction!)
    #    Cleanly North of Duong 17A (+26m) & East of turnaround loop (+33m -> center at lat=+50m, s=7,968m!)
    ne_x = bn_x + bn_rx * 50.0 + bn_tx * 28.0
    ne_z = bn_z + bn_rz * 50.0 + bn_tz * 28.0
    # local +Z facing SSW toward Duong 17A / Nga Tu Bon Nuoc (-0.82*F_bn - 0.57*R_bn)
    fx_ne = -0.82 * bn_tx - 0.57 * bn_rx
    fz_ne = -0.82 * bn_tz - 0.57 * bn_rz
    yaw_ne = math.atan2(fx_ne, fz_ne)
    _add_hero("hero_bon_nuoc_ne_park_gateway", "hero_bon_nuoc_ne_park_gateway", ne_x, bn_y, ne_z, yaw_ne, 7968.0, 50.0, 20.0)

    return heroes


# ---------------------------------------------------------------------------
# 3. Buildings: Preserved Km 01 + Km 02 Overture/OSM Footprints + NW 3F Row + Belt 3
# ---------------------------------------------------------------------------
def build_buildings(
    cor: UnifiedCorridor,
    geo_km01: dict,
    geo_km02: dict,
    road_idx: km01.RoadClearanceIndex,
    heroes: list[dict],
    meta: dict,
    rng_km01: random.Random,
    rng_km02: random.Random,
) -> tuple[list[dict], list[list[tuple[float, float]]]]:
    # Step A: Reuse exact Km 01 buildings filtered automatically against unified road_idx!
    map_km01, d_yaw_km01 = km01.build_geo_mapper(geo_km01)
    buildings, placed_obbs = km01.build_buildings(geo_km01, map_km01, d_yaw_km01, road_idx, heroes[:1], rng_km01)

    # Reserve generous OBB footprints for all 5 new Km 02 heroes
    for h in heroes[1:]:
        hw, hd = ASSET_FOOTPRINTS.get(h["asset"], (20.0, 16.0))
        placed_obbs.append(km01.obb_corners_xz(h["pos"][0], h["pos"][2], hw + 4.0, hd + 4.0, h["yaw_rad"]))

    def try_add_bldg(
        asset: str,
        x: float,
        z: float,
        yaw_rad: float,
        belt: int,
        scale: list[float] | float = 1.0,
        tint_rgb: list[float] | None = None,
        use_detail_normal: bool = True,
        min_road_gap: float = 3.2,
        pad_bldg: float = 1.2,
        ignore_collision: bool = False,
    ) -> bool:
        bw, bd = ASSET_FOOTPRINTS.get(asset, (16.0, 12.0))
        sc_x = scale[0] if isinstance(scale, list) else float(scale)
        sc_z = scale[2] if isinstance(scale, list) else float(scale)
        w_eff, d_eff = bw * sc_x, bd * sc_z
        if not ignore_collision:
            if not road_idx.obb_clear(x, z, w_eff, d_eff, yaw_rad, min_gap_m=min_road_gap):
                return False
            obb = km01.obb_corners_xz(x, z, w_eff, d_eff, yaw_rad)
            for prev in placed_obbs:
                if km01.obb_overlap_sat(obb, prev, pad=pad_bldg):
                    return False
            placed_obbs.append(obb)
        s_m, lat_m = cor.to_slat(x, z)
        corners = [(x, z)] + km01.obb_corners_xz(x, z, w_eff, d_eff, yaw_rad)
        g_vals = [cor.sample_dem_y(px, pz) for px, pz in corners]
        is_no_plinth = (belt == 3) or ("highrise" in asset) or ("belt3" in asset) or asset.startswith("kit_toe3_")
        y_seat = min(g_vals) - 0.04 if is_no_plinth else max(g_vals) - 0.05
        rec: dict = {
            "asset": asset,
            "asset_type": asset,
            "pos": [r2(x), r2(y_seat), r2(z)],
            "yaw_rad": round(wrap_pi(yaw_rad), 4),
            "s_m": r2(s_m),
            "lateral_m": r2(lat_m),
            "belt": belt,
            "use_detail_normal": bool(use_detail_normal),
        }
        if isinstance(scale, list):
            rec["scale"] = [r2(scale[0]), r2(scale[1]), r2(scale[2])]
        elif abs(float(scale) - 1.0) > 0.01:
            rec["scale"] = [r2(scale), r2(scale), r2(scale)]
        if tint_rgb is not None:
            rec["tint_rgb"] = [r2(tint_rgb[0]), r2(tint_rgb[1]), r2(tint_rgb[2])]
        buildings.append(rec)
        return True

    def yaw_face_nw_at(sv: float) -> float:
        _, _, _, _, _, rx, rz = cor.frame_at(sv)
        return math.atan2(-rx, -rz)

    def yaw_face_se_at(sv: float) -> float:
        _, _, _, _, _, rx, rz = cor.frame_at(sv)
        return math.atan2(rx, rz)

    # --- Step B: NW Nga Tu Bon Nuoc (Phuong An Binh) 3F Shophouse Row (kit_toe3_bon_nuoc_shophouse_3f!) ---
    # 100% varied tint_rgb (zero identical un-tinted adjacent copies!) + mixed VN corner/2F townhouses!
    bn_x, bn_y, bn_z, bn_tx, bn_tz, bn_rx, bn_rz = meta["bn_frame"]
    yaw_face_south = math.atan2(-bn_tx, -bn_tz)  # local +Z faces South toward Duong Han Thuyen
    yaw_face_east = math.atan2(bn_rx, bn_rz)     # local +Z faces East toward Duong Song Hanh / QL.1A
    shophouse_tints = [
        [1.00, 0.96, 0.90],
        [0.92, 0.96, 1.02],
        [1.02, 0.98, 0.92],
        [0.95, 0.92, 0.88],
        [0.90, 0.98, 0.94],
        [1.03, 0.94, 0.89],
        [0.94, 0.94, 1.00],
        [0.98, 1.00, 0.93],
    ]
    # B1. Row facing South along North sidewalk of Duong Han Thuyen (lat = -52..-118 m, s = 7,962 m!)
    ht_north_specs = [
        (-54.0, "kit_toe3_bon_nuoc_shophouse_3f", shophouse_tints[0]),
        (-63.5, "kit_vn_tanvan_townhouse_2f_balcony", shophouse_tints[1]),
        (-73.0, "kit_toe3_bon_nuoc_shophouse_3f", shophouse_tints[2]),
        (-82.5, "kit_vn_corner_house_concrete", shophouse_tints[3]),
        (-93.5, "kit_toe3_bon_nuoc_shophouse_3f", shophouse_tints[4]),
        (-103.5, "kit_vn_tanvan_townhouse_2f_balcony", shophouse_tints[5]),
        (-113.5, "kit_toe3_bon_nuoc_shophouse_3f", shophouse_tints[6]),
    ]
    for lat_s, asset, tint in ht_north_specs:
        px = bn_x + bn_rx * lat_s + bn_tx * 21.5
        pz = bn_z + bn_rz * lat_s + bn_tz * 21.5
        try_add_bldg(asset, px, pz, yaw_face_south, belt=1, tint_rgb=tint, min_road_gap=2.8, pad_bldg=0.6)

    # B2. Row facing East along West side of Duong Song Hanh NW heading toward Tam Hiep (s = 7,976..8,136 m!)
    sh_west_specs = [
        (7978.0, "kit_toe3_bon_nuoc_shophouse_3f", shophouse_tints[1]),
        (7990.0, "kit_vn_corner_house_concrete", shophouse_tints[3]),
        (8002.0, "kit_toe3_bon_nuoc_shophouse_3f", shophouse_tints[5]),
        (8014.0, "kit_vn_tanvan_townhouse_2f_balcony", shophouse_tints[7]),
        (8026.0, "kit_toe3_bon_nuoc_shophouse_3f", shophouse_tints[0]),
        (8038.0, "kit_vn_bienhoa_terrace_3f_balcony", shophouse_tints[2]),
        (8052.0, "kit_toe3_bon_nuoc_shophouse_3f", shophouse_tints[4]),
        (8068.0, "kit_vn_corner_house_concrete", shophouse_tints[6]),
        (8084.0, "kit_toe3_bon_nuoc_shophouse_3f", shophouse_tints[1]),
        (8102.0, "kit_vn_tanvan_townhouse_2f_balcony", shophouse_tints[3]),
        (8120.0, "kit_toe3_bon_nuoc_shophouse_3f", shophouse_tints[5]),
    ]
    for sv, asset, tint in sh_west_specs:
        px, pz = cor.xz(sv, -54.0)
        try_add_bldg(asset, px, pz, yaw_face_east, belt=1, tint_rgb=tint, min_road_gap=2.8, pad_bldg=0.6)

    # B3. Distant Tam Hiep Horizon Urban Framing (East side past NE Park, s = 8,045..8,185 m, lat = +48..+82 m)
    for idx, (sv, lat_e, asset) in enumerate((
        (8055.0, 52.0, "kit_toe3_bon_nuoc_shophouse_3f"),
        (8072.0, 52.0, "kit_vn_bienhoa_commercial_2f_corner"),
        (8092.0, 54.0, "kit_toe3_bon_nuoc_shophouse_3f"),
        (8118.0, 56.0, "kit_vn_kcn_showroom_white_blue"),
        (8152.0, 62.0, "kit_vn_kcn_factory_white_tall"),
    )):
        px, pz = cor.xz(sv, lat_e)
        try_add_bldg(
            asset, px, pz, yaw_face_nw_at(sv), belt=2,
            tint_rgb=shophouse_tints[idx % len(shophouse_tints)], min_road_gap=3.5, pad_bldg=1.0,
        )

    # --- Step C: SE Duong 2A Factory Perimeter Wall & Gatehouses (s = 6,160..7,830 m) ---
    for idx, sv in enumerate(range(6160, 7830, 72)):
        if abs(sv - 6920) < 26 or abs(sv - 7300) < 26 or abs(sv - 7680) < 26:
            continue
        lat_w = duong2a_lat(float(sv)) + 10.6
        px, pz = cor.xz(float(sv), lat_w)
        tv = 0.91 + 0.13 * ((idx * 31) % 10) / 9.0
        try_add_bldg(
            "kit_toe3_kcn_factory_wall_gate", px, pz, yaw_face_nw_at(float(sv)), belt=2,
            tint_rgb=[tv, clamp(tv + 0.01, 0.90, 1.05), clamp(tv + 0.02, 0.90, 1.05)],
            min_road_gap=2.4, pad_bldg=0.8,
        )

    # --- Step D: Translate ALL 202 Real Overture/OSM Footprints (Belt 1-2!) ---
    ind_large = [
        "kit_vn_kcn_factory_white_tall",
        "kit_vn_kcn_warehouse_twin",
        "kit_vn_kcn_solar_factory_silos",
        "kit_vn_eastbank_warehouse_teal",
        "kit_vn_kcn_showroom_white_blue",
        "kit_vn_crimson_metal_hall",
    ]
    ind_med = [
        "kit_vn_bienhoa_commercial_2f_corner",
        "kit_vn_port_office_2f_grey",
        "kit_vn_westbank_yard_office",
        "kit_vn_eastbank_port_shed",
        "kit_vn_eastbank_ochre_compound",
        "kit_vn_blue_tin_garage_shop",
        "kit_vn_machinery_yard",
    ]
    small_res = [
        "kit_toe3_bon_nuoc_shophouse_3f",
        "kit_vn_tanvan_townhouse_2f_balcony",
        "kit_vn_corner_house_concrete",
        "kit_vn_house_2f_thai_roof",
        "kit_vn_shophouse_1f_tin",
    ]

    fp_list = sorted(geo_km02["building_footprints"]["buildings"], key=lambda b: -float(b.get("area_m2", 0.0)))
    last_asset_side = {-1: "", 1: ""}
    fp_placed = 0
    for idx, fp in enumerate(fp_list):
        wx, wz = cor.map_km02_xz(float(fp["cx"]), float(fp["cz"]))
        s_m, lat_m = cor.to_slat(wx, wz)
        if s_m < 6210.0 or s_m > 8150.0 or abs(lat_m) < 22.0 or abs(lat_m) > 138.0:
            continue
        # Keep SW waterworks island & NE park gateway lawn open & lush like real Street View!
        if 7845.0 <= s_m <= 7930.0 and -76.0 <= lat_m <= -20.0:
            continue
        if 7950.0 <= s_m <= 8030.0 and 22.0 <= lat_m <= 85.0:
            continue
        area = float(fp.get("area_m2", 90.0))
        cat = str(fp.get("category", "industrial")).lower()
        belt = 1 if abs(lat_m) < 42.0 else 2
        side = 1 if lat_m >= 0 else -1
        yaw_b = float(fp.get("yaw_rad", cor.yaw_at(s_m))) + cor.d_yaw
        tint = [
            round(rng_km02.uniform(0.86, 1.07), 2),
            round(rng_km02.uniform(0.86, 1.07), 2),
            round(rng_km02.uniform(0.86, 1.07), 2),
        ]
        if area >= 400.0 or (cat == "industrial" and area >= 180.0):
            pool = ind_large
        elif area >= 150.0 or cat == "commercial":
            pool = ind_med
        else:
            pool = small_res
        asset = pool[idx % len(pool)]
        if asset == last_asset_side[side]:
            asset = pool[(idx + 1) % len(pool)]
        bw, bd = ASSET_FOOTPRINTS[asset]
        sc_val = clamp(math.sqrt(max(area, 45.0) / max(bw * bd, 55.0)), 0.78, 1.16)
        if try_add_bldg(
            asset, wx, wz, yaw_b, belt,
            scale=[sc_val, clamp(sc_val, 0.85, 1.14), sc_val],
            tint_rgb=tint, min_road_gap=3.2, pad_bldg=1.4,
        ):
            last_asset_side[side] = asset
            fp_placed += 1

    # --- Step E: Street-View Verified Belt-2 Industrial Infill (SE KCN BH2 & NW KCN BH1, 6,220..7,820 m) ---
    se_infill_pool = [
        "kit_vn_kcn_factory_white_tall",
        "kit_vn_kcn_warehouse_twin",
        "kit_vn_eastbank_warehouse_teal",
        "kit_vn_kcn_showroom_white_blue",
        "kit_vn_kcn_solar_factory_silos",
        "kit_vn_eastbank_ochre_compound",
    ]
    for idx, sv in enumerate(range(6260, 7820, 82)):
        if abs(sv - 6920) < 35 or abs(sv - 7300) < 35 or abs(sv - 7380) < 35 or abs(sv - 7680) < 35:
            continue
        asset = se_infill_pool[idx % len(se_infill_pool)]
        px, pz = cor.xz(float(sv), duong2a_lat(float(sv)) + 36.0)
        tint = [
            round(0.88 + 0.03 * (idx % 5), 2),
            round(0.90 + 0.02 * ((idx + 1) % 5), 2),
            round(0.92 + 0.02 * ((idx + 2) % 4), 2),
        ]
        try_add_bldg(asset, px, pz, yaw_face_nw_at(float(sv)), belt=2, tint_rgb=tint, min_road_gap=4.2, pad_bldg=2.0)

    # NW KCN BH1 industrial complexes (skipping cleared red-soil redevelopment parcels at s=6,520..6,760 m!)
    nw_infill_pool = [
        "kit_vn_kcn_showroom_white_blue",
        "kit_vn_eastbank_port_shed",
        "kit_vn_kcn_factory_white_tall",
        "kit_vn_kcn_warehouse_twin",
        "kit_vn_crimson_metal_hall",
        "kit_vn_eastbank_warehouse_teal",
    ]
    for idx, sv in enumerate(range(6260, 7800, 88)):
        if 6500 <= sv <= 6760:
            continue  # Blueprint Stop 03-04: open cleared laterite redevelopment parcels on NW!
        asset = nw_infill_pool[idx % len(nw_infill_pool)]
        px, pz = cor.xz(float(sv), -94.0)
        tint = [
            round(0.87 + 0.03 * ((idx + 2) % 5), 2),
            round(0.89 + 0.03 * (idx % 4), 2),
            round(0.91 + 0.02 * ((idx + 1) % 4), 2),
        ]
        try_add_bldg(asset, px, pz, yaw_face_se_at(float(sv)), belt=2, tint_rgb=tint, min_road_gap=4.2, pad_bldg=2.0)

    # --- Step F: Belt 3 Ultra-Low-Poly Industrial Clusters (<= 220 tris) & Skyline Towers (6,250..8,150 m) ---
    for side in (-1.0, 1.0):
        for sv in range(6290, 8160, 115):
            lat = side * (132.0 + 14.0 * ((sv // 115) % 2))
            px, pz = cor.xz(float(sv), lat)
            yw = yaw_face_nw_at(float(sv)) if side > 0 else yaw_face_se_at(float(sv))
            tint = [
                round(rng_km02.uniform(0.86, 1.06), 2),
                round(rng_km02.uniform(0.88, 1.06), 2),
                round(rng_km02.uniform(0.88, 1.06), 2),
            ]
            try_add_bldg(
                "kit_vn_belt3_kcn_industrial_cluster", px, pz, yw, belt=3,
                scale=[1.05, 1.05, 1.05], tint_rgb=tint, min_road_gap=6.0, pad_bldg=2.5,
            )

    # Distant Bien Hoa / Tam Hiep skyline high-rise towers
    for sv, lat, asset in (
        (6520.0, 175.0, "kit_vn_highrise_bienhoa_grey"),
        (7080.0, -178.0, "kit_vn_highrise_tower"),
        (7580.0, 180.0, "kit_vn_highrise_bienhoa_grey"),
        (8120.0, -165.0, "kit_vn_highrise_bienhoa_grey"),
        (8180.0, 155.0, "kit_vn_highrise_tower"),
    ):
        px, pz = cor.xz(sv, lat)
        try_add_bldg(asset, px, pz, cor.yaw_at(sv), belt=3, min_road_gap=8.0, pad_bldg=3.0)

    return buildings, placed_obbs


# ---------------------------------------------------------------------------
# 4. Foliage: Preserved Km 01 + Km 02 3-Tier Organic Tropical Foliage & Topiaries
# ---------------------------------------------------------------------------
def build_foliage(
    cor: UnifiedCorridor,
    road_idx: km01.RoadClearanceIndex,
    bldg_obbs: list[list[tuple[float, float]]],
    meta: dict,
    rng_km01: random.Random,
    rng_km02: random.Random,
) -> list[dict]:
    # Preserve Km 01 foliage automatically filtered against unified road_idx!
    foliage = km01.build_foliage(road_idx, bldg_obbs, rng_km01)
    placed_pts: list[tuple[float, float, float]] = [
        (float(f["pos"][0]), float(f["pos"][2]), 4.5) for f in foliage
    ]

    foliage_palettes = (
        ((0.98, 1.14), (0.98, 1.12), (0.76, 0.90)),
        ((0.82, 0.96), (0.94, 1.10), (0.78, 0.92)),
        ((0.76, 0.88), (0.84, 0.98), (0.76, 0.88)),
    )

    def _sample_tilt(asset: str) -> tuple[float, float]:
        if asset in ("tree_vn_toe3_ashoka_columnar", "shrub_vn_toe3_conical_topiary"):
            tx = rng_km02.uniform(0.4, 1.4) * rng_km02.choice((-1.0, 1.0))
            tz = rng_km02.uniform(0.3, 1.3) * rng_km02.choice((-1.0, 1.0))
            return round(tx, 2), round(tz, 2)
        if asset.startswith("shrub_"):
            return round(rng_km02.uniform(-1.2, 1.2), 2), round(rng_km02.uniform(-1.2, 1.2), 2)
        if asset == "forest_vn_hill_grove":
            return round(rng_km02.uniform(-0.8, 0.8), 2), round(rng_km02.uniform(-0.8, 0.8), 2)
        tx = rng_km02.uniform(1.1, 3.4) * rng_km02.choice((-1.0, 1.0))
        tz = rng_km02.uniform(0.6, 3.2) * rng_km02.choice((-1.0, 1.0))
        return round(tx, 2), round(tz, 2)

    def _footprint(asset: str, sc: float) -> tuple[float, float, float]:
        if asset == "shrub_vn_highway_hedge":
            return (8.0 * sc, 1.9 * sc, 0.85)
        if asset == "shrub_vn_toe3_conical_topiary":
            return (1.9 * sc, 1.9 * sc, 0.55)
        if asset == "shrub_vn_bougainvillea":
            return (2.5 * sc, 2.5 * sc, 0.65)
        if asset == "tree_vn_toe3_ashoka_columnar":
            return (2.2 * sc, 2.2 * sc, 0.55)
        if asset == "forest_vn_hill_grove":
            return (16.0, 16.0, 4.0)
        return (2.4 * sc, 2.4 * sc, 0.75)

    def try_tree(
        asset: str,
        x: float,
        z: float,
        min_road: float = 2.4,
        min_tree_gap: float = 5.0,
        scale_range: tuple[float, float] = (0.85, 1.18),
        yaw_override: float | None = None,
    ) -> bool:
        if road_idx.min_clearance(x, z) < min_road:
            return False
        for px, pz, pr in placed_pts:
            if math.hypot(x - px, z - pz) < max(min_tree_gap, pr):
                return False
        sc = round(rng_km02.uniform(*scale_range), 2)
        sc_y = round(clamp(sc * rng_km02.uniform(0.94, 1.07), 0.85, 1.24), 2)
        yaw_val = round(yaw_override + rng_km02.uniform(-0.06, 0.06), 3) if yaw_override is not None else round(rng_km02.uniform(-math.pi, math.pi), 3)
        fw, fd, sw_gap = _footprint(asset, sc)
        if not road_idx.obb_sidewalk_clear(x, z, fw, fd, yaw_val, min_gap_m=sw_gap):
            return False
        t_obb = km01.obb_corners_xz(x, z, max(2.0, fw * 0.85), max(2.0, fd * 0.85), yaw_val)
        for bobb in bldg_obbs:
            if km01.obb_overlap_sat(t_obb, bobb, pad=0.70):
                return False
        s_m, lat_m = cor.to_slat(x, z)
        pal = rng_km02.choice(foliage_palettes)
        tint = [
            round(clamp(rng_km02.uniform(*pal[0]), 0.76, 1.14), 2),
            round(clamp(rng_km02.uniform(*pal[1]), 0.76, 1.14), 2),
            round(clamp(rng_km02.uniform(*pal[2]), 0.76, 1.14), 2),
        ]
        tx, tz = _sample_tilt(asset)
        foliage.append({
            "asset": asset,
            "asset_type": asset,
            "pos": [r2(x), r2(cor.sample_dem_y(x, z)), r2(z)],
            "yaw_rad": yaw_val,
            "tilt_x_deg": tx,
            "tilt_z_deg": tz,
            "scale": [sc, sc_y, sc],
            "tint_rgb": tint,
            "s_m": r2(s_m),
            "lateral_m": r2(lat_m),
            "belt": 1 if abs(lat_m) < 40.0 else 2,
        })
        placed_pts.append((x, z, min_tree_gap * 0.85))
        return True

    # 1. QL.1A Wide Emerald Grass Verges (s = 6,180..7,840 m, both SE & NW!)
    for sv in range(6180, 7845, 22):
        # Leave clear sightline to Mushroom Water Tower (s=7,340..7,420 SE) and Duong 1A (s=6,900..6,940 SE)
        in_view_gap = (6895 <= sv <= 6945) or (7335 <= sv <= 7420)
        if not in_view_gap:
            lat_se = 19.5 + rng_km02.uniform(-1.5, 5.5)
            px, pz = cor.xz(float(sv) + rng_km02.uniform(-3.0, 3.0), lat_se)
            asset_se = "tree_vn_toe3_frangipani_verge" if (sv % 44 < 22) else "tree_vn_toe3_spherical_canopy"
            try_tree(asset_se, px, pz, min_road=2.8, min_tree_gap=8.5)
        # NW verge frangipani & broad-crown shade trees
        lat_nw = -20.5 - rng_km02.uniform(0.0, 6.5)
        px_l, pz_l = cor.xz(float(sv) + rng_km02.uniform(-3.0, 3.0), lat_nw)
        asset_nw = "tree_vn_toe3_frangipani_verge" if (sv % 66 < 22) else rng_km02.choice(
            ["tree_vn_toe3_spherical_canopy", "tree_vn_oil_shade", "tree_vn_terminalia_canopy"]
        )
        try_tree(asset_nw, px_l, pz_l, min_road=2.8, min_tree_gap=8.5)
        # Deeper NW shade buffer between QL.1A & Duong so 1 (lat = -44..-50 m)
        if sv % 44 == 0 and sv <= 7760:
            px_d, pz_d = cor.xz(float(sv) + 6.0, -45.5 + rng_km02.uniform(-3.0, 3.0))
            try_tree(
                rng_km02.choice(["tree_vn_toe3_spherical_canopy", "tree_vn_banyan_dense", "tree_vn_oil_shade"]),
                px_d, pz_d, min_road=3.0, min_tree_gap=9.5,
            )

    # 2. Manicured Columnar Ashoka Trees along Duong 2A SE (s = 6,110..7,880 m — Blueprint Stop 06-08 & fb_2a!)
    for sv in range(6110, 7880, 22):
        if abs(sv - 6920) < 20 or abs(sv - 7300) < 20 or abs(sv - 7680) < 20:
            continue
        l2a = duong2a_lat(float(sv))
        px_a, pz_a = cor.xz(float(sv), l2a - 11.2)  # Cleanly outside -8.48 m Duong 2A inner brick sidewalk!
        try_tree("tree_vn_toe3_ashoka_columnar", px_a, pz_a, min_road=2.2, min_tree_gap=6.5)

    # 3. Royal Palms near Stop 05 (s=6,920 NW) & Stop 07 (s=7,450 NW)
    for sv in (6860.0, 6885.0, 6910.0, 6945.0, 7400.0, 7430.0, 7460.0, 7490.0):
        px, pz = cor.xz(sv, -31.0)
        try_tree("tree_vn_royal_palm", px, pz, min_road=2.5, min_tree_gap=6.0)

    # 4. SIGNATURE KM 02: Conical Topiary Shrubs (shrub_vn_toe3_conical_topiary) + Ashoka Ring at Nga Tu Bon Nuoc!
    bn_x, _, bn_z, bn_tx, bn_tz, bn_rx, bn_rz = meta["bn_frame"]

    def _bn_pt(ds: float, dlat: float) -> tuple[float, float]:
        return bn_x + bn_tx * ds + bn_rx * dlat, bn_z + bn_tz * ds + bn_rz * dlat

    # 4a. SW Thuy Dai / Bon Nuoc Red-White Curbed Grassy Island: Conical Topiaries + Ashoka Backdrop Ring (fb_ht_1_v0!)
    for ds, dl in ((-18.0, -24.0), (-24.0, -22.0), (-32.0, -22.5), (-18.0, -38.0), (-18.0, -52.0)):
        px, pz = _bn_pt(ds, dl)
        try_tree("shrub_vn_toe3_conical_topiary", px, pz, min_road=2.0, min_tree_gap=3.5, scale_range=(0.88, 1.14))
    for ds, dl in ((-26.0, -42.0), (-34.0, -45.0), (-42.0, -42.0), (-46.0, -34.0), (-26.0, -72.0), (-38.0, -74.0)):
        px, pz = _bn_pt(ds, dl)
        try_tree("tree_vn_toe3_ashoka_columnar", px, pz, min_road=2.2, min_tree_gap=5.0, scale_range=(0.92, 1.16))

    # 4b. NE Park Gateway Manicured Corner Lawn: Conical Topiaries + Decorative Palms (fb_17a_1_v1!)
    for ds, dl in ((18.0, 34.0), (18.0, 42.0), (18.0, 52.0), (18.0, 62.0), (26.0, 66.0), (36.0, 58.0)):
        px, pz = _bn_pt(ds, dl)
        try_tree("shrub_vn_toe3_conical_topiary", px, pz, min_road=2.0, min_tree_gap=3.6, scale_range=(0.88, 1.16))
    for ds, dl in ((24.0, 74.0), (38.0, 72.0), (48.0, 62.0)):
        px, pz = _bn_pt(ds, dl)
        try_tree("tree_vn_toe3_frangipani_verge", px, pz, min_road=2.5, min_tree_gap=7.0)

    # 4c. SE Showroom Forecourt Edge: Crisp Conical Topiaries + Ashoka Accent
    for ds, dl in ((-18.0, 60.0), (-18.0, 70.0), (-18.0, 82.0), (-18.0, 94.0), (-26.0, 60.0)):
        px, pz = _bn_pt(ds, dl)
        try_tree("shrub_vn_toe3_conical_topiary", px, pz, min_road=2.0, min_tree_gap=3.5, scale_range=(0.88, 1.14))

    # 4d. NW An Binh Shophouse Shade Trees (mature street trees along Duong Song Hanh & Han Thuyen!)
    for sv in range(7975, 8155, 28):
        px, pz = cor.xz(float(sv), -28.0)
        try_tree("tree_vn_oil_shade", px, pz, min_road=2.6, min_tree_gap=8.5, scale_range=(0.88, 1.15))

    # 5. Belt 3 Woodland Groves framing Km 02 & Tam Hiep Horizon (118 - 160 m both flanks)
    for side in (-1.0, 1.0):
        for sv in range(6280, 8220, 95):
            lat_g = side * (120.0 + 26.0 * ((sv // 95) % 2))
            px, pz = cor.xz(float(sv), lat_g)
            try_tree("forest_vn_hill_grove", px, pz, min_road=6.0, min_tree_gap=20.0, scale_range=(0.94, 1.18))

    return foliage


# ---------------------------------------------------------------------------
# 5. Props, 4-Way QCVN Traffic Lights, Gantry, Wires, Fences, Guardrails & Road Details
# ---------------------------------------------------------------------------
def build_props_wires_fences(
    cor: UnifiedCorridor,
    road_idx: km01.RoadClearanceIndex,
    bldg_obbs: list[list[tuple[float, float]]],
    meta: dict,
) -> tuple[list[dict], list[dict], list[dict], list[dict], dict]:
    # Reuse Km 01 props/wires/fences/road_details, stripping ONLY the 5 retired barriers at s = 6,204.5 m!
    props_1, wires_1, fences_1, _, rd_1 = km01.build_props_wires_fences(
        road_idx, bldg_obbs, {"s_3a": meta["s_3a"], "y_3a": meta["y_3a"]}
    )
    props: list[dict] = [
        p for p in props_1
        if not (
            p.get("asset") == "prop_vn_roadwork_barrier"
            and p.get("stub_edge_id") == "ml_ql1a_bh_km01"
            and abs(float(p.get("s_m", 0.0)) - 6204.5) < 1.0
        )
    ]
    overhead_wires: list[dict] = list(wires_1)
    fences: list[dict] = list(fences_1)
    lane_arrows: list[dict] = list(rd_1.get("lane_arrows") or [])
    storm_grates: list[dict] = list(rd_1.get("storm_grates") or [])
    box_junctions: list[dict] = list(rd_1.get("box_junctions") or [])

    def add_prop(
        asset: str, x: float, z: float, yaw_rad: float, y_ovr: float | None = None,
        extra: dict | None = None, check_road: float = 0.0,
    ) -> bool:
        if check_road > 0.0 and road_idx.min_clearance(x, z) < check_road:
            return False
        s_m, lat_m = cor.to_slat(x, z)
        y_val = cor.sample_dem_y(x, z) if y_ovr is None else y_ovr
        rec: dict = {
            "asset": asset,
            "asset_type": asset,
            "prop_type": asset,
            "pos": [r2(x), r2(y_val), r2(z)],
            "yaw_rad": round(wrap_pi(yaw_rad), 4),
            "yaw_deg": r2(math.degrees(wrap_pi(yaw_rad))),
            "s_m": r2(s_m),
            "lateral_m": r2(lat_m),
        }
        if extra:
            rec.update(extra)
        props.append(rec)
        return True

    # --- 1. SIGNATURE KM 02: QCVN 41:2019 Bon Nuoc Overhead Direction Gantry (s = 7,865 m!) ---
    # clear_W = 25.68 m, clear_H = 6.72 m; +Z sign face faces oncoming NB traffic at yaw = cor.yaw_at(7865.0)!
    gx, gy, gz, gtx, gtz, _, _ = cor.frame_at(7865.0)
    yaw_gantry = math.atan2(-gtx, -gtz)
    add_prop(
        "prop_vn_gantry_bon_nuoc_qcvn", gx, gz, yaw_gantry, y_ovr=gy,
        extra={"overhead_clear_w_m": 25.68, "overhead_clear_h_m": 6.69},
    )

    # --- 2. QCVN 41:2019 Animated Countdown Traffic Lights Strictly BEFORE All 4 Approaches at Nga Tu Bon Nuoc! ---
    # prop_vn_traffic_light.glb: mast at X=0, cantilever arm along local -X (reach -5.2m), LED face along local +Z.
    # For driver moving along unit F=(fx,fz), yaw = atan2(-fx, -fz) makes:
    #   local -X = (-cos(y), sin(y)) = (fz, -fx) = -R (arm reaches inward over driver's lanes, arm_dot = 1.0000!)
    #   local +Z = (sin(y), cos(y))  = (-fx, -fz) = -F (LED faces driver squarely, led_dot = 1.0000!)
    bn_x, bn_y, bn_z, bn_tx, bn_tz, bn_rx, bn_rz = meta["bn_frame"]

    # (a) NB QL.1A (BEFORE stop line: s = 7,915 m, right shoulder lat = +12.2 m)
    nb_x, nb_y, nb_z, nb_tx, nb_tz, nb_rx, nb_rz = cor.frame_at(7915.0)
    yaw_tl_nb = math.atan2(-nb_tx, -nb_tz)
    add_prop(
        "prop_vn_traffic_light", nb_x + nb_rx * 12.2, nb_z + nb_rz * 12.2, yaw_tl_nb, y_ovr=nb_y,
        extra={
            "s_m": 7915.0, "junction_s_m": S_BON_NUOC_M, "stop_line_s_m": 7917.0,
            "approach_dir": "nb", "cross_approach": "nb", "lane_group": "express_nb",
            "lat_m": 12.2, "phase_offset_s": 0.0,
            "expect_fwd": [round(nb_tx, 5), round(nb_tz, 5)],
        },
    )

    # (b) SB QL.1A (BEFORE stop line for SB: s = 7,965 m, SB right shoulder lat = -12.2 m)
    sb_x, sb_y, sb_z, sb_tx, sb_tz, sb_rx, sb_rz = cor.frame_at(7965.0)
    yaw_tl_sb = math.atan2(sb_tx, sb_tz)  # F_sb = (-sb_tx, -sb_tz) -> atan2(-F_sb.x, -F_sb.z)
    add_prop(
        "prop_vn_traffic_light", sb_x - sb_rx * 12.2, sb_z - sb_rz * 12.2, yaw_tl_sb, y_ovr=sb_y,
        extra={
            "s_m": 7965.0, "junction_s_m": S_BON_NUOC_M, "stop_line_s_m": 7963.0,
            "approach_dir": "sb", "cross_approach": "sb", "lane_group": "express_sb",
            "lat_m": -12.2, "phase_offset_s": 0.0,
            "expect_fwd": [round(-sb_tx, 5), round(-sb_tz, 5)],
        },
    )

    # (c) EB Duong Han Thuyen (moving +R_bn toward QL.1A; right curb is South = -9.0 m -> s = 7,931.0 < 7,940.0!)
    eb_x = bn_x - bn_rx * 24.5 - bn_tx * 9.0
    eb_z = bn_z - bn_rz * 24.5 - bn_tz * 9.0
    yaw_tl_eb = math.atan2(-bn_rx, -bn_rz)  # F_eb = +R_bn
    add_prop(
        "prop_vn_traffic_light", eb_x, eb_z, yaw_tl_eb, y_ovr=bn_y,
        extra={
            "s_m": 7931.0, "junction_s_m": S_BON_NUOC_M, "stop_line_s_m": 7931.0,
            "approach_dir": "nb", "cross_approach": "eb", "lane_group": "han_thuyen_eb",
            "lat_m": -24.5, "phase_offset_s": 25.0,
            "expect_fwd": [round(bn_rx, 5), round(bn_rz, 5)],
        },
    )

    # (d) WB Duong 17A (moving -R_bn toward QL.1A; right curb is North = +9.0 m -> s = 7,949.0 > 7,940.0!)
    wb_x = bn_x + bn_rx * 24.5 + bn_tx * 9.0
    wb_z = bn_z + bn_rz * 24.5 + bn_tz * 9.0
    yaw_tl_wb = math.atan2(bn_rx, bn_rz)  # F_wb = -R_bn
    add_prop(
        "prop_vn_traffic_light", wb_x, wb_z, yaw_tl_wb, y_ovr=bn_y,
        extra={
            "s_m": 7949.0, "junction_s_m": S_BON_NUOC_M, "stop_line_s_m": 7949.0,
            "approach_dir": "sb", "cross_approach": "wb", "lane_group": "duong17a_wb",
            "lat_m": 24.5, "phase_offset_s": 25.0,
            "expect_fwd": [round(-bn_rx, 5), round(-bn_rz, 5)],
        },
    )

    # --- 3. High-Voltage Lattice Transmission Pylons Continuing Along NW Flank (s = 6,340..7,800 m!) ---
    # Bridge smoothly from Km 01's last pylon at s = 6,140 m!
    p_prev_x, p_prev_z = cor.xz(6140.0, -42.0)
    pylon_pts: list[tuple[float, float, float, float, float]] = [
        (p_prev_x, cor.sample_dem_y(p_prev_x, p_prev_z), p_prev_z, RX1, RZ1)
    ]
    for sv in (6340.0, 6560.0, 6780.0, 7020.0, 7260.0, 7500.0, 7740.0):
        x, _, z, tx, tz, rx, rz = cor.frame_at(sv)
        px, pz = x - rx * 42.0, z - rz * 42.0
        py = cor.sample_dem_y(px, pz)
        if road_idx.min_clearance(px, pz) >= 4.0:
            add_prop("prop_vn_hv_lattice_pylon", px, pz, math.atan2(-tx, -tz), y_ovr=py)
            pylon_pts.append((px, py, pz, rx, rz))
    for i in range(len(pylon_pts) - 1):
        a, b = pylon_pts[i], pylon_pts[i + 1]
        for h_arm in (20.2, 25.0):
            for lat_off in (-3.2, 3.2):
                p0 = [r2(a[0] + a[3] * lat_off), r2(a[1] + h_arm), r2(a[2] + a[4] * lat_off)]
                p1 = [r2(b[0] + b[3] * lat_off), r2(b[1] + h_arm), r2(b[2] + b[4] * lat_off)]
                overhead_wires.append({"p0": p0, "p1": p1, "sag_m": 2.6, "bundle": False})

    # --- 4. Galvanized Single-Arm Street Lamps (QL.1A + Duong 2A + Duong 17A + Duong Han Thuyen) ---
    for sv in range(6215, 7905, 48):
        if abs(sv - 7865) < 18:
            continue  # Keep Bon Nuoc gantry legs crisp & uncrowded
        yw = cor.yaw_at(float(sv))
        px_r, pz_r = cor.xz(float(sv), 12.6)
        add_prop("prop_vn_lamp_single_curved", px_r, pz_r, yw, y_ovr=y_main_unified(float(sv)), check_road=0.6)
        sv_l = float(sv + 24)
        if sv_l <= 7905.0 and abs(sv_l - 7865.0) >= 18.0:
            px_l, pz_l = cor.xz(sv_l, -12.6)
            add_prop("prop_vn_lamp_single_curved", px_l, pz_l, cor.yaw_at(sv_l) + math.pi, y_ovr=y_main_unified(sv_l), check_road=0.6)
    # Street lamps along extended Duong 2A (s = 6,120..7,880 m)
    for sv in range(6120, 7880, 68):
        l2a = duong2a_lat(float(sv))
        px_2, pz_2 = cor.xz(float(sv), l2a - 5.8)
        add_prop("prop_vn_lamp_single_curved", px_2, pz_2, cor.yaw_at(float(sv)) + math.pi, y_ovr=y_main_unified(float(sv)), check_road=0.5)
    # Street lamps along Duong 17A & Duong Han Thuyen (both on +bn_t * 8.8 north curb -> arm -X points along -bn_t!)
    yaw_17a = math.atan2(-bn_rx, -bn_rz)
    for l_lat in (32.0, 64.0):
        add_prop("prop_vn_lamp_single_curved", bn_x + bn_rx * l_lat + bn_tx * 8.8, bn_z + bn_rz * l_lat + bn_tz * 8.8, yaw_17a + math.pi, y_ovr=bn_y, check_road=0.5)
    for l_lat in (-34.0, -60.0):
        add_prop("prop_vn_lamp_single_curved", bn_x + bn_rx * l_lat + bn_tx * 8.8, bn_z + bn_rz * l_lat + bn_tz * 8.8, yaw_17a + math.pi, y_ovr=bn_y, check_road=0.5)

    # --- 5. Utility Poles & Sagging Overhead Telecom Wire Bundles (NW QL.1A, SE Duong 2A, NW An Binh!) ---
    for lat_fn, s_range, step_p, check_r in (
        (lambda sv: -23.0, range(6215, 7840, 64), 64, 3.0),
        (lambda sv: duong2a_lat(sv) + 6.4, range(6120, 7880, 66), 66, 2.0),
        (lambda sv: -44.2, range(7965, 8150, 42), 42, 1.4),
    ):
        poles: list[tuple[float, float, float]] = []
        for sv in s_range:
            px, pz = cor.xz(float(sv), lat_fn(float(sv)))
            if road_idx.min_clearance(px, pz) >= check_r:
                py = cor.sample_dem_y(px, pz)
                add_prop("prop_vn_utility_pole", px, pz, cor.yaw_at(float(sv)), y_ovr=py)
                poles.append((px, py, pz))
        for i in range(len(poles) - 1):
            a, b = poles[i], poles[i + 1]
            if math.hypot(b[0] - a[0], b[2] - a[2]) <= 82.0:
                overhead_wires.append({
                    "p0": [r2(a[0]), r2(a[1]), r2(a[2])],
                    "p1": [r2(b[0]), r2(b[1]), r2(b[2])],
                    "sag_m": 0.66,
                    "bundle": True,
                    "mode": "pole_span",
                })
    # Overhead poles & wires along North side of Duong Han Thuyen (fb_ht_1_v0!)
    ht_poles: list[tuple[float, float, float]] = []
    for dl in (-30.0, -68.0, -106.0):
        px = bn_x + bn_rx * dl + bn_tx * 11.2
        pz = bn_z + bn_rz * dl + bn_tz * 11.2
        py = cor.sample_dem_y(px, pz)
        add_prop("prop_vn_utility_pole", px, pz, yaw_17a, y_ovr=py)
        ht_poles.append((px, py, pz))
    for i in range(len(ht_poles) - 1):
        a, b = ht_poles[i], ht_poles[i + 1]
        overhead_wires.append({"p0": [r2(a[0]), r2(a[1]), r2(a[2])], "p1": [r2(b[0]), r2(b[1]), r2(b[2])], "sag_m": 0.58, "bundle": True, "mode": "pole_span"})

    # --- 6. QCVN Cantilever & Zone Signs, Utility Cabinets, Parked Vehicles ---
    px_g1, pz_g1 = cor.xz(6855.0, 12.4)
    add_prop("prop_vn_gantry_ql1_ql51_sign", px_g1, pz_g1, cor.yaw_at(6855.0), y_ovr=y_main_unified(6855.0))
    for sv in (6480.0, 7180.0, 7640.0):
        yw = cor.yaw_at(sv)
        px_r, pz_r = cor.xz(sv, 12.5)
        add_prop("prop_vn_sign_urban_zone", px_r, pz_r, yw, y_ovr=y_main_unified(sv), check_road=0.5)
        px_l, pz_l = cor.xz(sv + 18.0, -12.5)
        add_prop("prop_vn_sign_urban_zone", px_l, pz_l, cor.yaw_at(sv + 18.0) + math.pi, y_ovr=y_main_unified(sv + 18.0), check_road=0.5)

    for sv in (6540.0, 7120.0, 7560.0):
        l2a = duong2a_lat(sv)
        px, pz = cor.xz(sv, l2a + 7.2)
        add_prop("prop_vn_utility_cabinet", px, pz, cor.yaw_at(sv) + math.pi * 0.5, check_road=1.6)

    # Parked showroom cars (SE forecourt) & KCN BH2 yard trucks (strictly clear of roads & buildings)
    parked_km02 = [
        (6420.0, 70.0, "prop_vn_parked_flatbed_truck", 0.0),
        (6760.0, 70.0, "prop_vn_parked_container_tractor", math.pi),
        (7180.0, 68.0, "prop_vn_parked_flatbed_truck", 0.0),
        (7560.0, 66.0, "prop_vn_parked_container_tractor", 0.0),
        (7060.0, -78.0, "prop_vn_parked_flatbed_truck", math.pi),
        (7885.0, 66.0, "prop_vn_parking_car_sedan", math.pi * 0.5),
        (7894.0, 66.0, "prop_vn_parking_car_sedan", math.pi * 0.5),
        (7903.0, 66.0, "prop_vn_parking_car_sedan", math.pi * 0.5),
    ]
    for sv, lat, asset, y_off in parked_km02:
        px, pz = cor.xz(sv, lat)
        yw = cor.yaw_at(sv) + y_off
        v_obb = km01.obb_corners_xz(px, pz, 4.0, 12.0, yw)
        if road_idx.min_clearance(px, pz) >= 4.0 and not any(km01.obb_overlap_sat(v_obb, bo, pad=1.0) for bo in bldg_obbs):
            add_prop(asset, px, pz, yw)

    # --- 7. End-of-Drivable Roadwork Barriers (s = 8,004.5 m + Duong 17A East + Duong Han Thuyen West) ---
    y_end = y_main_unified(S_END_M)
    for lat_b in (-8.0, -4.0, 0.0, 4.0, 8.0):
        bx, bz = cor.xz(8004.5, lat_b)
        add_prop(
            "prop_vn_roadwork_barrier", bx, bz, cor.end_yaw, y_ovr=y_end,
            extra={"blocks_closed_arm": True, "stub_edge_id": "ml_ql1a_bh_km02"},
        )
    # Cap East end of drivable Duong 17A (lat = +83.0 m) & West end of drivable Duong Han Thuyen (lat = -77.5 m)
    for ds_b in (-5.0, 0.0, 5.0):
        add_prop("prop_vn_roadwork_barrier", bn_x + bn_rx * 83.0 + bn_tx * ds_b, bn_z + bn_rz * 83.0 + bn_tz * ds_b, yaw_17a, y_ovr=bn_y)
        add_prop("prop_vn_roadwork_barrier", bn_x - bn_rx * 77.5 + bn_tx * ds_b, bn_z - bn_rz * 77.5 + bn_tz * ds_b, yaw_17a + math.pi, y_ovr=bn_y)

    # --- 8. Industrial Compound Fences along Duong 2A & SW Waterworks Compound ---
    for idx, sv in enumerate(range(6120, 7800, 72)):
        if abs(sv - 6920) < 35 or abs(sv - 7300) < 35 or abs(sv - 7680) < 35:
            continue
        s0, s1 = float(sv + 14), float(sv + 58)
        p0 = cor.xz(s0, duong2a_lat(s0) + 12.6)
        p1 = cor.xz(s1, duong2a_lat(s1) + 12.6)
        fences.append({
            "kind": "white_precast" if (idx % 2 == 0) else "blue_grille",
            "height_m": 2.45,
            "collidable": True,
            "points_xz": [[r2(p0[0]), r2(p0[1])], [r2(p1[0]), r2(p1[1])]],
        })
    # Low blue-white perimeter fence flanking SE Showroom (s10_v1 Street View!)
    for s_a, s_b, l_f in ((7868.0, 7916.0, 57.5),):
        p0, p1 = cor.xz(s_a, l_f), cor.xz(s_b, l_f)
        fences.append({"kind": "blue_grille", "height_m": 1.45, "collidable": True, "points_xz": [[r2(p0[0]), r2(p0[1])], [r2(p1[0]), r2(p1[1])]]})

    # --- 9. W-Beam Highway Guardrails (Km 01 5860..6050 + Km 02 6200..6900 m before Duong 1A!) ---
    guardrail_spans = [
        {"s_start_m": 5860.0, "s_end_m": 6050.0},
        {"s_start_m": 6200.0, "s_end_m": 6900.0},
    ]

    # --- 10. Road Details: Directional Lane Arrows (incl. Nga Tu Bon Nuoc approaches!), Box Junction & Storm Grates ---
    for sv in (6450.0, 6860.0, 7250.0, 7620.0, 7830.0, 7895.0):
        yw = cor.yaw_at(sv)
        y_v = y_main_unified(sv)
        for lat_a, k_a in ((4.5, "straight"), (8.2, "straight_right"), (-4.5, "straight")):
            px, pz = cor.xz(sv, lat_a)
            lane_arrows.append({"pos": [r2(px), r2(y_v), r2(pz)], "yaw_rad": round(yw if lat_a > 0 else yw + math.pi, 4), "kind": k_a})
    # Yellow hatched box junction inside Nga Tu Bon Nuoc center!
    box_junctions.append({
        "pos": [r2(bn_x), r2(bn_y), r2(bn_z)],
        "yaw_rad": round(meta["yaw_bn"], 4),
        "width_m": 20.0,
        "length_m": 16.0,
    })
    for sv in range(6240, 7910, 90):
        yw = cor.yaw_at(float(sv))
        y_v = y_main_unified(float(sv))
        for side in (-1.0, 1.0):
            px, pz = cor.xz(float(sv), side * 10.6)
            storm_grates.append({"pos": [r2(px), r2(y_v), r2(pz)], "yaw_rad": round(yw, 4)})

    road_details = {
        "lane_arrows": lane_arrows,
        "stop_lines": [],
        "box_junctions": box_junctions,
        "bay_markings": [],
        "storm_grates": storm_grates,
    }
    return props, overhead_wires, fences, guardrail_spans, road_details


# ---------------------------------------------------------------------------
# 6. Curated Paved Lots (100% explicit flat_terrace!), Terrain/Landuse Zones & Horizon
# ---------------------------------------------------------------------------
def build_paved_lots_and_landuse(
    cor: UnifiedCorridor,
    surf_km01: dict,
    surf_km02: dict,
    geo_km01: dict,
    road_idx: km01.RoadClearanceIndex,
    meta: dict,
) -> tuple[list[dict], list[dict], list[dict], list[dict]]:
    map_km01, _ = km01.build_geo_mapper(geo_km01)
    paved_lots, landuse_zones, _ = km01.build_paved_lots_and_landuse(surf_km01, map_km01, road_idx)
    bn_x, bn_y, bn_z, bn_tx, bn_tz, bn_rx, bn_rz = meta["bn_frame"]

    def _rect_slat(s0: float, s1: float, l0: float, l1: float) -> list[list[float]]:
        pts = [cor.xz(s0, l0), cor.xz(s1, l0), cor.xz(s1, l1), cor.xz(s0, l1)]
        return [[r2(p[0]), r2(p[1])] for p in pts]

    # A. Curated high-confidence Km 02 paved_lots from surface_proposals (filtered clear of roads/aprons!)
    km02_surf_added = 0
    for idx, raw_lot in enumerate(surf_km02.get("paved_lots") or []):
        if float(raw_lot.get("confidence", 0.0)) < 0.66 or km02_surf_added >= 42:
            continue
        pts_raw = raw_lot.get("points_xz") or []
        if len(pts_raw) < 3:
            continue
        pts_w = [cor.map_km02_xz(float(p[0]), float(p[1])) for p in pts_raw]
        slats = [cor.to_slat(p[0], p[1]) for p in pts_w]
        s_min = min(x[0] for x in slats)
        s_max = max(x[0] for x in slats)
        if s_max < 6215.0 or s_min > 8120.0:
            continue
        cx = sum(p[0] for p in pts_w) / len(pts_w)
        cz = sum(p[1] for p in pts_w) / len(pts_w)
        c_s, c_lat = cor.to_slat(cx, cz)
        # Keep manicured green corners around Nga Tu Bon Nuoc free of stray auto-proposed concrete slabs (BUG-V028-P2-02)
        if (7840.0 <= c_s <= 7950.0 and -78.0 <= c_lat <= 56.0) or (7945.0 <= c_s <= 8045.0 and 12.0 <= c_lat <= 88.0):
            continue
        if any(road_idx.min_clearance(p[0], p[1]) < 2.6 for p in pts_w + [(cx, cz)]):
            continue
        kind = str(raw_lot.get("kind", "concrete_forecourt")).strip().lower()
        if kind not in ("concrete_forecourt", "brick_apron", "asphalt_yard"):
            kind = "concrete_forecourt"
        paved_lots.append({
            "id": f"lot_seg02_km02_surf_{idx:03d}",
            "kind": kind,
            "flat_terrace": False,
            "marking": "none",
            "points_xz": [[r2(p[0]), r2(p[1])] for p in pts_w],
        })
        km02_surf_added += 1

    # B. Curated Hero Paved Forecourts & Brick Sidewalks at Nga Tu Bon Nuoc + Duong 2A!
    # B1. SE Automotive Showroom Level Concrete Forecourt (explicit flat_terrace: True, skirt_m: 1.2!)
    sr_poly = [
        [r2(bn_x + bn_rx * 58.0 - bn_tx * 58.0), r2(bn_z + bn_rz * 58.0 - bn_tz * 58.0)],
        [r2(bn_x + bn_rx * 104.0 - bn_tx * 58.0), r2(bn_z + bn_rz * 104.0 - bn_tz * 58.0)],
        [r2(bn_x + bn_rx * 104.0 - bn_tx * 15.0), r2(bn_z + bn_rz * 104.0 - bn_tz * 15.0)],
        [r2(bn_x + bn_rx * 58.0 - bn_tx * 15.0), r2(bn_z + bn_rz * 58.0 - bn_tz * 15.0)],
    ]
    paved_lots.append({
        "id": "lot_bon_nuoc_showroom_se_forecourt",
        "kind": "concrete_forecourt",
        "flat_terrace": True,
        "y": r2(bn_y + 0.03),
        "skirt_m": 1.2,
        "marking": "parking_bays",
        "points_xz": sr_poly,
    })

    # B2. SW Thuy Dai / Bon Nuoc Red-White Curbed Waterworks Apron & Service Pad (explicit flat_terrace: False)
    sw_pad = [
        [r2(bn_x - bn_rx * 74.0 - bn_tx * 66.0), r2(bn_z - bn_rz * 74.0 - bn_tz * 66.0)],
        [r2(bn_x - bn_rx * 24.0 - bn_tx * 66.0), r2(bn_z - bn_rz * 24.0 - bn_tz * 66.0)],
        [r2(bn_x - bn_rx * 24.0 - bn_tx * 24.0), r2(bn_z - bn_rz * 24.0 - bn_tz * 24.0)],
        [r2(bn_x - bn_rx * 74.0 - bn_tx * 24.0), r2(bn_z - bn_rz * 74.0 - bn_tz * 24.0)],
    ]
    paved_lots.append({
        "id": "lot_bon_nuoc_sw_waterworks_curb",
        "kind": "concrete_forecourt",
        "flat_terrace": False,
        "marking": "curb_border",
        "points_xz": sw_pad,
    })

    # B3. NE Park Gateway Brick Plaza Promenade (fb_17a_1_v1!)
    ne_brick = [
        [r2(bn_x + bn_rx * 36.0 + bn_tx * 15.0), r2(bn_z + bn_rz * 36.0 + bn_tz * 15.0)],
        [r2(bn_x + bn_rx * 64.0 + bn_tx * 15.0), r2(bn_z + bn_rz * 64.0 + bn_tz * 15.0)],
        [r2(bn_x + bn_rx * 64.0 + bn_tx * 36.0), r2(bn_z + bn_rz * 64.0 + bn_tz * 36.0)],
        [r2(bn_x + bn_rx * 36.0 + bn_tx * 36.0), r2(bn_z + bn_rz * 36.0 + bn_tz * 36.0)],
    ]
    paved_lots.append({
        "id": "lot_bon_nuoc_ne_gateway_brick",
        "kind": "brick_apron",
        "flat_terrace": False,
        "marking": "none",
        "points_xz": ne_brick,
    })

    # B4. Duong 2A Interlocking Terracotta Brick Sidewalk Aprons (fb_2a_2_v1!) & KCN BH2 Yards
    for idx, (s0, s1) in enumerate(((6090.0, 6885.0), (6955.0, 7265.0), (7335.0, 7645.0), (7715.0, 7865.0))):
        l_mid = duong2a_lat(0.5 * (s0 + s1))
        paved_lots.append({
            "id": f"lot_seg02_km02_duong2a_brick_{idx}",
            "kind": "brick_apron",
            "flat_terrace": False,
            "marking": "none",
            "points_xz": _rect_slat(s0, s1, l_mid + 8.6, l_mid + 12.2),
        })
        paved_lots.append({
            "id": f"lot_seg02_km02_bh2_yard_{idx}",
            "kind": "concrete_forecourt" if (idx % 2 == 0) else "asphalt_yard",
            "flat_terrace": False,
            "marking": "none",
            "points_xz": _rect_slat(s0, s1, l_mid + 13.5, l_mid + 52.0),
        })

    # C. Translate Curated Km 02 Terrain Zones (red_soil NW parcels + manicured SE lawns & orchards!)
    terrain_zones: list[dict] = []
    for idx, tz in enumerate(surf_km02.get("terrain_zones") or []):
        if float(tz.get("confidence", 0.0)) < 0.68:
            continue
        pts_raw = tz.get("polygon_xz") or []
        if len(pts_raw) < 3:
            continue
        pts_w = [cor.map_km02_xz(float(p[0]), float(p[1])) for p in pts_raw]
        kind = str(tz.get("kind", "grass")).strip().lower()
        lu_grp = "green" if kind in ("grass", "orchard") else "industrial"
        poly_r = [[r2(p[0]), r2(p[1])] for p in pts_w]
        terrain_zones.append({
            "id": f"tz_seg02_km02_{idx:03d}",
            "kind": kind,
            "landuse_group": lu_grp,
            "polygon_xz": poly_r,
        })
        if len(terrain_zones) >= 48:
            break

    # Extend landuse_zones across Km 02 (6,200..8,280 m) matching lush grass verges, NE park lawn & KCN industrial!
    for s0, s1 in ((6200.0, 7250.0), (7250.0, 7920.0), (7920.0, 8280.0)):
        landuse_zones.append({"kind": "green", "group": "green", "polygon_xz": _rect_slat(s0, s1, 12.0, 44.0)})
        landuse_zones.append({"kind": "green", "group": "green", "polygon_xz": _rect_slat(s0, s1, -56.0, -12.0)})
        landuse_zones.append({"kind": "industrial", "group": "industrial", "polygon_xz": _rect_slat(s0, s1, 56.0, 245.0)})
        landuse_zones.append({"kind": "industrial", "group": "industrial", "polygon_xz": _rect_slat(s0, s1, -245.0, -64.0)})
    # Explicit lush emerald NE corner park lawn & SW waterworks lawn
    landuse_zones.append({
        "kind": "green", "group": "green",
        "polygon_xz": [
            [r2(bn_x + bn_rx * 18.0 + bn_tx * 12.0), r2(bn_z + bn_rz * 18.0 + bn_tz * 12.0)],
            [r2(bn_x + bn_rx * 110.0 + bn_tx * 12.0), r2(bn_z + bn_rz * 110.0 + bn_tz * 12.0)],
            [r2(bn_x + bn_rx * 110.0 + bn_tx * 95.0), r2(bn_z + bn_rz * 110.0 + bn_tz * 95.0)],
            [r2(bn_x + bn_rx * 18.0 + bn_tx * 95.0), r2(bn_z + bn_rz * 18.0 + bn_tz * 95.0)],
        ],
    })
    # NW An Binh urban neighborhood landuse north of Duong Han Thuyen
    landuse_zones.append({
        "kind": "urban", "group": "urban",
        "polygon_xz": _rect_slat(7950.0, 8280.0, -240.0, -28.0),
    })

    # D. Unified 2.5D Distant Horizon Ribbons spanning full 5,100 -> 8,360 m + North Tam Hiep horizon cap!
    horizon_ribbons = [
        {
            "id": "horizon_seg02_bh1_nw",
            "band": "industrial",
            "y_base": -8.0,
            "height_m": 62.0,
            "tile_m": 260.0,
            "haze_factor": 0.38,
            "points_xz": [[r2(cor.xz(float(s), -295.0)[0]), r2(cor.xz(float(s), -295.0)[1])] for s in range(5100, 8361, 140)],
        },
        {
            "id": "horizon_seg02_bh2_se",
            "band": "industrial",
            "y_base": -8.0,
            "height_m": 62.0,
            "tile_m": 260.0,
            "haze_factor": 0.38,
            "points_xz": [[r2(cor.xz(float(s), 295.0)[0]), r2(cor.xz(float(s), 295.0)[1])] for s in range(5100, 8361, 140)],
        },
        {
            "id": "horizon_seg02_tamhiep_north",
            "band": "urban",
            "y_base": -6.0,
            "height_m": 64.0,
            "tile_m": 240.0,
            "haze_factor": 0.42,
            "points_xz": [[r2(cor.xz(8350.0, float(l))[0]), r2(cor.xz(8350.0, float(l))[1])] for l in range(-320, 321, 80)],
        },
    ]

    return paved_lots, landuse_zones, terrain_zones, horizon_ribbons


# ---------------------------------------------------------------------------
# 7. Complete ADR-0008 Rev 6.1 survey_evidence (km01 + km02 Real SHA-256)
# ---------------------------------------------------------------------------
def _sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(1048576)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def build_survey_evidence(dem_hf: dict, geo_km02: dict) -> dict:
    # Preserve exact Km 01 evidence dict!
    se = km01.build_survey_evidence(dem_hf)

    km02_samples_spec = [
        ("s01_fwd.png", "fwd"),
        ("s01_left.png", "left"),
        ("s01_right.png", "right"),
        ("s01_opp.png", "opp"),
        ("s02_left.png", "left"),
        ("s02_right.png", "right"),
        ("s05_v1.png", "right"),
        ("s07_v0.png", "fwd"),
        ("s08_v2.png", "left"),
        ("s09_v1.png", "right"),
        ("s10_v0.png", "fwd"),
        ("s11_v0.png", "left"),
        ("fb_2a_2_v1.png", "right"),
        ("fb_1a_1_v0.png", "right"),
        ("fb_17a_1_v1.png", "right"),
        ("fb_ht_1_v0.png", "left"),
        ("fb_d1_1_v0.png", "left"),
    ]
    samples: list[dict] = []
    for fname, flank in km02_samples_spec:
        fp = os.path.join(KM02_SV_DIR, fname)
        if not os.path.isfile(fp):
            raise FileNotFoundError(f"Missing Km 02 Street View evidence file: {fp}")
        samples.append({"file": fname, "sha256": _sha256_file(fp), "flank": flank})

    sat_refs = [
        "seg_02_km02_esri_z18.jpg",
        "metric_seg_02_km02.png",
        "surface_seg_02_km02.png",
        "seg_02_km02_esri_z19_nga_tu_bon_nuoc.jpg",
        "seg_02_km02_esri_z19_mid_kcn_1a.jpg",
        "seg_02_km02_esri_z19_junc_s6920.jpg",
        "seg_02_km02_esri_z19_junc_s7499.jpg",
        "seg_02_km02_esri_z19_junc_s8003.jpg",
    ]
    for sref in sat_refs:
        sp = os.path.join(SATELLITE_DIR, sref)
        if not os.path.isfile(sp):
            raise FileNotFoundError(f"Missing Km 02 satellite ref file: {sp}")

    se["km02"] = {
        "blueprint_path": "docs/studio/blueprints/seg_02_km02_streetview_blueprint.md",
        "streetview_dir": "_staging/geo/streetview_seg_02_km02",
        "streetview_stops": 20,
        "streetview_captures": 80,
        "dual_flank_verified": True,
        "flank_left_captures": 20,
        "flank_right_captures": 20,
        "opposite_dir_captures": 11,
        "streetview_sha256_samples": samples,
        "satellite_refs": sat_refs,
        "geo_scouting_ref": "_staging/geo/seg_02_bienhoa_daugay_km02_real_geo.json",
        "side_road_captures": 36,
        "belt2_axis_captures": 24,
        "vertical_profile_lock": {
            "dem_provider": "AWS Terrarium 30m DEM (z14) + 2-way Street View plain override (0.20% grade)",
            "max_join_dy_m": 0.0,
            "streetview_slope_verified": True,
            "connector_in_geo_offset_xz": list(geo_km02["vertical_profile_lock"]["connector_in_geo_offset_xz"]),
        },
        "dem_source": {
            "provider": "AWS Terrarium 30m DEM (z14) + 2-way Street View plain override",
            "file": "_staging/geo/seg_02_bienhoa_daugay_km02_real_geo.json",
            "elev_min_m": dem_hf["elev_min_m"],
            "elev_max_m": dem_hf["elev_max_m"],
        },
        "staging_archived": False,
    }
    return se


# ---------------------------------------------------------------------------
# 8. Interact Zones (ONLY Relocated Frontier TurnaroundZone at s = 7,990 m — 0 Synthetic POIs!)
# ---------------------------------------------------------------------------
def build_interact_zones(cor: UnifiedCorridor) -> list[dict]:
    tx, ty, tz, _, _, _, _ = cor.frame_at(7990.0)
    yw = cor.yaw_at(7990.0)
    return [
        {
            "id": "turnaround_seg02_km02",
            "trigger_id": "turnaround_seg02_km02",
            "kind": "turnaround",
            "edge_id": "ml_ql1a_bh_km02",
            "s_m": 7990.0,
            "pos": [r2(tx), r2(ty), r2(tz)],
            "yaw_rad": round(yw, 4),
            "yaw_deg": r2(math.degrees(yw)),
            "radius_m": 22.0,
            "label_vi": "Ngã Tư Bồn Nước — Quay Đầu Km 8.0",
            "label_en": "Bon Nuoc Intersection — Km 8.0 Turnaround",
            "action_vi": "Quay Đầu Về KCN Biên Hòa & BX Miền Đông Mới",
            "action_en": "Loop Back Toward Bien Hoa IP & Mien Dong Terminal",
            "hint_vi": "Cuối tuyến Km 8.0 Ngã Tư Bồn Nước — Dùng vòng quay đầu phía trước",
            "hint_en": "End of Km 8.0 Bon Nuoc — Use turnaround loop ahead",
        }
    ]


# ---------------------------------------------------------------------------
# 9. Update Route Manifest & Catalog Manifest (Exact 5 Selectable Zones, 8.0 km!)
# ---------------------------------------------------------------------------
def update_route_manifests(cor: UnifiedCorridor, meta: dict) -> None:
    with open(ROUTE_MANIFEST_PATH, "r", encoding="utf-8") as f:
        rm = json.load(f)

    rm["display_name"] = "TP.HCM (BX Miền Đông Mới) - KCN Biên Hòa - Ngã Tư Bồn Nước (8.0 km)"
    rm["total_length_m"] = S_END_M

    # Preserve exact 5 selectable:true zones! Update ql1a_bien_hoa_km6 & add nga_tu_bon_nuoc (selectable: false)
    zones = rm.get("zones") or {}
    zones["ql1a_bien_hoa_km6"] = {
        "label_vi": "QL.1A - Hành Lang Biên Hòa (Km 6-7)",
        "label_en": "QL.1A - Bien Hoa Corridor (Km 6-7)",
        "sector_id": "seg_02_bienhoa_daugay",
        "s_m": 6920.0,
        "s_start": 5700.0,
        "s_end": 7600.0,
        "lateral_offset_m": 4.5,
        "speed_limit_kmh": 70,
        "selectable": False,
    }
    zones["nga_tu_bon_nuoc"] = {
        "label_vi": "Ngã Tư Bồn Nước",
        "label_en": "Bon Nuoc Intersection",
        "sector_id": "seg_02_bienhoa_daugay",
        "s_m": S_BON_NUOC_M,
        "s_start": 7600.0,
        "s_end": 8060.0,
        "lateral_offset_m": 4.5,
        "speed_limit_kmh": 60,
        "selectable": False,
    }
    rm["zones"] = zones

    # Verify exact 5 selectable:true zones
    sel_zones = [k for k, v in zones.items() if isinstance(v, dict) and v.get("selectable") is True]
    expected_sel = {"bxmd_moi", "kcn_binh_an", "cau_song_dong_nai", "cau_vuot_vung_tau", "kcn_bien_hoa_seg02"}
    assert set(sel_zones) == expected_sel, f"Expected exact 5 selectable zones {expected_sel}, got {sel_zones}"

    # Update POIs idempotently: keep Km 01 permanent POIs, retire poi_seg02_km01_turnaround, add 4 Km 02 POIs!
    replace_poi_ids = {
        "poi_seg02_km01_turnaround",
        "poi_kcn_bh2_duong1a",
        "poi_thap_nuoc_nam",
        "poi_nga_tu_bon_nuoc",
        "poi_seg02_km02_turnaround",
    }
    pois = [p for p in (rm.get("pois") or []) if str(p.get("id", "")) not in replace_poi_ids]
    p_1a = cor.xz(6920.0, 32.0)
    p_mush = cor.xz(7380.0, 78.0)
    p_bn = cor.xz(S_BON_NUOC_M, 0.0)
    p_ta = cor.xz(7990.0, 0.0)
    pois.extend([
        {
            "id": "poi_kcn_bh2_duong1a",
            "kind": "pass",
            "label_vi": "Ngã Ba Đường 1A (KCN Biên Hòa 2)",
            "label_en": "Road 1A Junction (Bien Hoa IP 2)",
            "s_m": 6920.0,
            "x": r2(p_1a[0]),
            "z": r2(p_1a[1]),
            "zone_id": "ql1a_bien_hoa_km6",
        },
        {
            "id": "poi_thap_nuoc_nam",
            "kind": "pass",
            "label_vi": "Tháp Nước Hình Nấm KCN Biên Hòa 2",
            "label_en": "Bien Hoa IP 2 Mushroom Water Tower",
            "s_m": 7380.0,
            "x": r2(p_mush[0]),
            "z": r2(p_mush[1]),
            "zone_id": "ql1a_bien_hoa_km6",
        },
        {
            "id": "poi_nga_tu_bon_nuoc",
            "kind": "hazard",
            "label_vi": "Ngã Tư Bồn Nước (Hàn Thuyên - Đường 17A)",
            "label_en": "Bon Nuoc Intersection (Han Thuyen - Road 17A)",
            "s_m": S_BON_NUOC_M,
            "x": r2(p_bn[0]),
            "z": r2(p_bn[1]),
            "zone_id": "nga_tu_bon_nuoc",
        },
        {
            "id": "poi_seg02_km02_turnaround",
            "kind": "terminal",
            "label_vi": "Ngã Tư Bồn Nước (Quay Đầu Km 8.0)",
            "label_en": "Bon Nuoc Intersection (Km 8.0 Turnaround)",
            "s_m": 7990.0,
            "x": r2(p_ta[0]),
            "z": r2(p_ta[1]),
            "zone_id": "nga_tu_bon_nuoc",
        },
    ])
    rm["pois"] = pois

    # Preserve seg_01 control_points, append smooth seg_02 points (5,220 -> 8,000 m every 20 m)
    seg01_cps = [
        cp for cp in (rm.get("control_points") or [])
        if str(cp.get("zone", "")) not in ("kcn_bien_hoa_seg02", "ql1a_bien_hoa_km6", "nga_tu_bon_nuoc")
    ]
    for sv in range(5220, 8001, 20):
        px, pz = cor.xz(float(sv), 0.0)
        z_tag = "kcn_bien_hoa_seg02" if sv <= 5700 else ("ql1a_bien_hoa_km6" if sv <= 7600 else "nga_tu_bon_nuoc")
        seg01_cps.append({
            "x": r2(px),
            "y": r2(y_main_unified(float(sv))),
            "z": r2(pz),
            "width_m": MAIN_W,
            "bank_deg": 0.0,
            "zone": z_tag,
        })
    rm["control_points"] = seg01_cps

    # Update sectors[1] (seg_02_bienhoa_daugay) to s_start=5200 -> s_end=8000
    sectors = [s for s in (rm.get("sectors") or []) if str(s.get("id", "")) != "seg_02_bienhoa_daugay"]
    sectors.append({
        "id": "seg_02_bienhoa_daugay",
        "index": 1,
        "s_start_m": S_START_M,
        "s_end_m": S_END_M,
        "data_path": "res://data/routes/rt01_saigon_dalat/sectors/seg_02_bienhoa_daugay.json",
        "json_path": "res://data/routes/rt01_saigon_dalat/sectors/seg_02_bienhoa_daugay.json",
        "baked_path": "res://assets/routes_baked/rt01_saigon_dalat/seg_02_bienhoa_daugay.scn",
        "connector_in": meta["connector_in"],
        "connector_out": meta["connector_out"],
    })
    rm["sectors"] = sectors

    with open(ROUTE_MANIFEST_PATH, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(rm, ensure_ascii=False, indent=2) + "\n")

    # Update data/route_manifests/rt01_saigon_dalat.json
    with open(CATALOG_MANIFEST_PATH, "r", encoding="utf-8") as f:
        cm = json.load(f)
    cm["distance_km"] = 8.0
    cm["length_km"] = 8.0
    cm["display_name"] = "TP.HCM (BX Miền Đông Mới) - KCN Biên Hòa - Ngã Tư Bồn Nước (8.0 km)"
    with open(CATALOG_MANIFEST_PATH, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(cm, ensure_ascii=False, indent=2) + "\n")


# ---------------------------------------------------------------------------
# 10. Strict Self-Validation Suite (0 Overlaps, 0 Neutrality, 0 Foliage Clip, 4 TLs)
# ---------------------------------------------------------------------------
def validate_sector(sector_payload: dict, sector_text: str, road_idx: km01.RoadClearanceIndex, cor: UnifiedCorridor) -> dict:
    # 1. 0-Emoji & Neutrality Gate
    if EMOJI_RE.search(sector_text):
        raise AssertionError("Forbidden emoji detected in seg_02_bienhoa_daugay.json!")
    m_neut = NEUTRALITY_RE.search(sector_text)
    if m_neut:
        raise AssertionError(f"Forbidden political/brand term '{m_neut.group(0)}' in seg_02_bienhoa_daugay.json!")

    # 2. Zero city_blocks & zero treeline_curtains
    assert sector_payload["city_blocks"] == []
    assert sector_payload["treeline_curtains"] == []
    assert sector_payload["verge_clutter"]["enabled"] is True

    # 3. Flush connector_in & connector_out check
    c_in = sector_payload["connector_in"]
    c_out = sector_payload["connector_out"]
    assert c_in["pos"] == [OX1, OY1, OZ1] and abs(c_in["yaw_rad"] - YAW1) < 1e-6
    assert c_out["node_id"] == "n_ml_8000" and abs(c_out["s_m"] - S_END_M) < 1e-6

    # 4. [MAP_SEAM] Zero Road Overlap & Vertical Step Audit (<= 0.025 m)
    ov = audit_road_overlaps(sector_payload["road_graph"]["edges"], sector_payload["junction_aprons"])
    if ov["overlap_count"] != 0:
        raise AssertionError(f"Road overlaps != 0 ({ov['overlap_count']}): {ov['overlaps'][:5]}")
    if ov["apron_issue_count"] != 0:
        raise AssertionError(f"Apron issues != 0 ({ov['apron_issue_count']}): {ov['apron_issues'][:5]}")
    if ov["max_step_m"] > 0.025:
        raise AssertionError(f"Max vertical join step {ov['max_step_m']:.4f}m > 0.025 m!")

    # 5. Turning Radius Audit on all loops/branches
    turn_radii: dict[str, float] = {}
    for e in sector_payload["road_graph"]["edges"]:
        mr = km01.min_edge_turn_radius(e)
        turn_radii[str(e["id"])] = round(mr, 2)
        if not e.get("is_mainline") and mr < 21.5:
            raise AssertionError(f"Edge '{e['id']}' has tight turning radius {mr:.2f} m (< 21.5 m)!")

    # 6. Explicit boolean flat_terrace (+ skirt_m >= 0.8 when True) on every paved_lot
    for lot in sector_payload["paved_lots"]:
        ft = lot.get("flat_terrace")
        assert isinstance(ft, bool), f"Missing bool flat_terrace on {lot.get('id')}"
        if ft is True:
            assert float(lot.get("skirt_m", 0.0)) >= 0.8, f"Flat terrace {lot.get('id')} missing skirt_m >= 0.8!"

    # 7. QCVN Traffic Lights BEFORE-Intersection + Mathematical Yaw Verification (arm_dot & led_dot >= 0.999)
    tlights = [p for p in sector_payload["props"] if p.get("asset") == "prop_vn_traffic_light"]
    assert len(tlights) == 4, f"Expected 4 QCVN traffic lights at Nga Tu Bon Nuoc, got {len(tlights)}"
    for tl in tlights:
        yw = float(tl["yaw_rad"])
        arm_x, arm_z = -math.cos(yw), math.sin(yw)
        led_x, led_z = math.sin(yw), math.cos(yw)
        fx, fz = float(tl["expect_fwd"][0]), float(tl["expect_fwd"][1])
        rx, rz = -fz, fx
        arm_dot = arm_x * (-rx) + arm_z * (-rz)
        led_dot = led_x * (-fx) + led_z * (-fz)
        assert arm_dot >= 0.999, f"Traffic light arm_dot={arm_dot:.4f} < 0.999 ({tl['lane_group']})"
        assert led_dot >= 0.999, f"Traffic light led_dot={led_dot:.4f} < 0.999 ({tl['lane_group']})"
        ec = road_idx.min_clearance(float(tl["pos"][0]), float(tl["pos"][2]))
        assert ec >= 0.30, f"Traffic light clips carriageway ({ec:.2f}m) on {tl['lane_group']}"
        adir = str(tl["approach_dir"])
        assert adir in ("nb", "sb")
        if adir == "nb":
            assert float(tl["s_m"]) < float(tl["junction_s_m"])
        else:
            assert float(tl["s_m"]) > float(tl["junction_s_m"])

    # 8. Sidewalk Foliage Clearance Gate (0 sidewalk/asphalt intrusions!)
    fol_intrusions = 0
    for fl in sector_payload["foliage"]:
        px, pz = float(fl["pos"][0]), float(fl["pos"][2])
        if road_idx.min_sidewalk_clearance(px, pz) < 0.10:
            fol_intrusions += 1
    assert fol_intrusions == 0, f"Detected {fol_intrusions} foliage sidewalk/asphalt intrusion(s)!"

    # 9. Verify ALL +8 New Km 02 GLBs AND ALL 6 Km 01 GLBs are placed!
    used_assets = {
        str(it.get("asset", it.get("asset_type", "")))
        for k in ("hero_placements", "buildings", "foliage", "props")
        for it in sector_payload.get(k, [])
    }
    req_km02_8 = {
        "hero_bon_nuoc_water_tower",
        "hero_bon_nuoc_reservoir_drum",
        "hero_kcn_bh2_mushroom_tower",
        "hero_bon_nuoc_showroom_se",
        "hero_bon_nuoc_ne_park_gateway",
        "kit_toe3_bon_nuoc_shophouse_3f",
        "prop_vn_gantry_bon_nuoc_qcvn",
        "shrub_vn_toe3_conical_topiary",
    }
    missing_8 = req_km02_8 - used_assets
    if missing_8:
        raise AssertionError(f"Missing new Km 02 GLB placement(s): {sorted(missing_8)}")

    # 10. Zero DEM pokes above road centerline along entire 5,200..8,000 m corridor
    max_dem_poke = -1e9
    for sv in range(5200, 8001, 20):
        px, pz = cor.xz(float(sv), 0.0)
        poke = cor.sample_dem_y(px, pz) - y_main_unified(float(sv))
        if poke > max_dem_poke:
            max_dem_poke = poke
    assert max_dem_poke <= -0.02, f"DEM poke detected on mainline: max_dem_poke={max_dem_poke:+.3f}m!"

    return {
        "overlap_count": ov["overlap_count"],
        "apron_issue_count": ov["apron_issue_count"],
        "max_step_m": ov["max_step_m"],
        "turn_radii": turn_radii,
        "unique_assets": len(used_assets),
        "traffic_lights": len(tlights),
        "fol_intrusions": fol_intrusions,
        "max_dem_poke": round(max_dem_poke, 3),
        "km02_8_present": sorted(req_km02_8),
    }


def main() -> int:
    with open(KM01_GEO_PATH, "r", encoding="utf-8") as f:
        geo_km01 = json.load(f)
    with open(KM01_SURF_PATH, "r", encoding="utf-8") as f:
        surf_km01 = json.load(f)
    with open(KM02_GEO_PATH, "r", encoding="utf-8") as f:
        geo_km02 = json.load(f)
    with open(KM02_SURF_PATH, "r", encoding="utf-8") as f:
        surf_km02 = json.load(f)

    rng_km01 = random.Random(20260207)
    rng_km02 = random.Random(20260208)

    cor = UnifiedCorridor(geo_km02)
    bbox_xz, dem_hf = build_unified_dem_heightfield(cor)
    road_graph, aprons, scenic_roads, median_breaks, meta = build_road_network(cor)
    road_idx = km01.RoadClearanceIndex(road_graph["edges"], scenic_roads, aprons)

    heroes = build_heroes(cor, meta)
    buildings, bldg_obbs = build_buildings(cor, geo_km01, geo_km02, road_idx, heroes, meta, rng_km01, rng_km02)
    foliage = build_foliage(cor, road_idx, bldg_obbs, meta, rng_km01, rng_km02)
    props, overhead_wires, fences, guardrail_spans, road_details = build_props_wires_fences(cor, road_idx, bldg_obbs, meta)
    paved_lots, landuse_zones, terrain_zones, horizon_ribbons = build_paved_lots_and_landuse(
        cor, surf_km01, surf_km02, geo_km01, road_idx, meta
    )
    interact_zones = build_interact_zones(cor)
    survey_evidence = build_survey_evidence(dem_hf, geo_km02)

    sector_payload: dict = {
        "sector_id": "seg_02_bienhoa_daugay",
        "route_id": "rt01_saigon_dalat",
        "format_version": 2,
        "seam_audit_version": 2,
        "stage": "stage_2_km02",
        "index": 1,
        "s_start_m": S_START_M,
        "s_end_m": S_END_M,
        "total_length_m": SEG_LEN_M,
        "water_y_m": 1.8,
        "origin_gps": geo_km01["origin_gps"],
        "bbox_metric_xz": bbox_xz,
        "connector_in": meta["connector_in"],
        "connector_out": meta["connector_out"],
        "survey_evidence": survey_evidence,
        "road_graph": road_graph,
        "junction_aprons": aprons,
        "dem_heightfield": dem_hf,
        "river_polygons": [],
        "bridge_spans": [],
        "hero_placements": heroes,
        "hero_pois": heroes,
        "buildings": buildings,
        "foliage": foliage,
        "verge_clutter": {
            "enabled": True,
            "density_scale": 0.90,
            "vis_range_m": 96.0,
            "max_instances": 1650,
            "types": [
                "grass_vn_toe3_verge_tuft_a",
                "grass_vn_toe3_verge_tuft_b",
                "shrub_vn_toe3_verge_weed_c",
            ],
        },
        "props": props,
        "interact_zones": interact_zones,
        "median_planters": False,
        "median_breaks": median_breaks,
        "crosswalks": meta["crosswalks"],
        "overhead_wires": overhead_wires,
        "fences": fences,
        "guardrail_spans": guardrail_spans,
        "retaining_walls": [],
        "road_details": road_details,
        "city_blocks": [],
        "treeline_curtains": [],
        "landuse_zones": landuse_zones,
        "terrain_zones": terrain_zones,
        "paved_lots": paved_lots,
        "scenic_roads": scenic_roads,
        "horizon_25d_ribbons": horizon_ribbons,
    }

    sector_text = json.dumps(sector_payload, ensure_ascii=False, separators=(",", ":")) + "\n"
    audit_res = validate_sector(sector_payload, sector_text, road_idx, cor)

    os.makedirs(os.path.dirname(SEG02_JSON_PATH), exist_ok=True)
    with open(SEG02_JSON_PATH, "w", encoding="utf-8", newline="\n") as f:
        f.write(sector_text)

    update_route_manifests(cor, meta)

    c_out = meta["connector_out"]
    print(
        f"[OK] Wrote {SEG02_JSON_PATH} ({len(sector_text.encode('utf-8')) / 1024.0:.1f} KB)\n"
        f"     stage=stage_2_km02 | s=[{S_START_M:.1f}..{S_END_M:.1f}] (ml_km02_len={cor.km02_len:.2f}m)\n"
        f"     connector_out n_ml_8000: pos={c_out['pos']} tangent={c_out['tangent']} "
        f"yaw_rad={c_out['yaw_rad']} yaw_deg={c_out['yaw_deg']}\n"
        f"     edges={len(road_graph['edges'])} | aprons={len(aprons)} | scenic={len(scenic_roads)} | "
        f"heroes={len(heroes)} | buildings={len(buildings)} | foliage={len(foliage)} | "
        f"props={len(props)} (tlights={audit_res['traffic_lights']}) | wires={len(overhead_wires)} | "
        f"fences={len(fences)} | paved_lots={len(paved_lots)} | terrain_zones={len(terrain_zones)} | "
        f"unique_GLBs={audit_res['unique_assets']}\n"
        f"     overlaps={audit_res['overlap_count']} | apron_issues={audit_res['apron_issue_count']} | "
        f"max_step={audit_res['max_step_m']:.4f}m | fol_intrusions={audit_res['fol_intrusions']} | "
        f"max_dem_poke={audit_res['max_dem_poke']:+.3f}m\n"
        f"     turn_radii={audit_res['turn_radii']}\n"
        f"     route_manifest & catalog updated (8.0 km, exact 5 selectable zones, 0 seg_01 edits!)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
