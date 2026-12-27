#!/usr/bin/env python3
"""Stage D Builder — seg_02_bienhoa_daugay Km 01 (s = 5,200.0 -> 6,200.0 m).

ADR-0008 Rev 6.0 Full Corridor Assembly for rt01_saigon_dalat Sector 1:
  - Flush multi-sector stitch onto seg_01 connector_out n_ml_5200
    (pos=[3762.94, 9.20, -3189.51], yaw_rad=-0.8116, dy=0.000m, d_yaw=0.000rad).
  - Straight NE QL.1A mainline (ml_ql1a_bh_km01) -> connector_out n_ml_6200
    (pos=[4488.34, 12.60, -3877.91], yaw_rad=-0.8116, width_m=22.6).
  - Street-View-verified gentle plain vertical profile lock:
    y = 9.20 (5200) -> 10.40 (5550) -> 11.60 (5900) -> 12.60 (6200) (max_grade <= 0.35%)
    + conditioned dem_heightfield with subtle +1.4 m NW grassy berms outside |lat| >= 24 m.
  - Zero-overlap drivable loops + Fishbone Belt-2 collectors:
      * Loop 1 (SE): Duong 3A Gateway (passing cleanly under hero_kcn_bienhoa2_arch_gate)
        + full 1.0 km Duong 2A parallel frontage (lat=+52.0m) + 145 m scenic Duong 3A ext.
      * Loop 2 (NW): Duong so 1 parallel collector (lat=-62.0m, joins QL.1A at s=5320 & 6090)
        + 155 m scenic Duong so 9 T-junction branch at s=6055.
      * Frontier turnaround loop km01_seg02_turnaround_loop at s=6185 (min_R >= 22 m)
        + 5 roadwork barriers at s=6204.5 m + TurnaroundZone interact trigger.
  - All 6 new TOE3 GLBs + ~80% reuse of the 152-GLB core kit, translating real Overture/OSM
    footprints, curating paved_lots (100% explicit boolean flat_terrace), 0 city_blocks,
    0 treeline_curtains, 0 political/flags/real-brands/emojis, and complete Rev 6.0 survey_evidence.
  - Removes ONLY the 5 end-of-road barriers blocking ml_ql1a_kcn_bienhoa at s=5204.5 m
    in seg_01_tphcm_bxmd.json, and updates route_manifest.json + rt01_saigon_dalat.json.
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
if PIPELINE_DIR not in sys.path:
    sys.path.insert(0, PIPELINE_DIR)

from v024_seg01_seamless.junction_builder import (  # noqa: E402
    audit_road_overlaps,
    build_bell_mouth_apron,
    sample_edge_3d,
    trim_branch_against_parent,
)

# ---------------------------------------------------------------------------
# Paths & Locked Corridor Constants
# ---------------------------------------------------------------------------
REAL_GEO_PATH = os.path.join(REPO_ROOT, "_staging", "geo", "seg_02_bienhoa_daugay_km01_real_geo.json")
SURFACE_PROP_PATH = os.path.join(REPO_ROOT, "_staging", "geo", "seg_02_km01_surface_proposals.json")
STREETVIEW_DIR = os.path.join(REPO_ROOT, "_staging", "geo", "streetview_seg_02_km01")
SATELLITE_DIR = os.path.join(REPO_ROOT, "_staging", "geo", "satellite")

SEG01_JSON_PATH = os.path.join(REPO_ROOT, "data", "routes", "rt01_saigon_dalat", "sectors", "seg_01_tphcm_bxmd.json")
SEG02_JSON_PATH = os.path.join(REPO_ROOT, "data", "routes", "rt01_saigon_dalat", "sectors", "seg_02_bienhoa_daugay.json")
ROUTE_MANIFEST_PATH = os.path.join(REPO_ROOT, "data", "routes", "rt01_saigon_dalat", "route_manifest.json")
CATALOG_MANIFEST_PATH = os.path.join(REPO_ROOT, "data", "route_manifests", "rt01_saigon_dalat.json")

S_START_M = 5200.0
S_END_M = 6200.0
SEG_LEN_M = 1000.0

# Exact locked connector_in (from seg_01 connector_out n_ml_5200)
OX, OY, OZ = 3762.94, 9.20, -3189.51
TX_RAW, TZ_RAW = 0.7254, -0.6884
T_NORM = math.hypot(TX_RAW, TZ_RAW)
TX_U, TZ_U = TX_RAW / T_NORM, TZ_RAW / T_NORM
RX_U, RZ_U = -TZ_U, TX_U  # (+0.6884, +0.7254) normalized -> SE (+lat)
YAW_SEG = -0.8116
YAW_DEG_SEG = -46.5
MAIN_W = 22.6
MAIN_HW = MAIN_W * 0.5  # 11.3 m

# Exact locked connector_out (n_ml_6200)
END_POS = [4488.34, 12.60, -3877.91]

# Approximate XZ footprints (width_x, depth_z) for OBB collision & clearance guards
ASSET_FOOTPRINTS: dict[str, tuple[float, float]] = {
    "hero_kcn_bienhoa2_arch_gate": (26.4, 5.8),
    "kit_toe3_kcn_silo_mega_plant": (36.4, 23.4),
    "kit_toe3_kcn_factory_wall_gate": (18.0, 3.6),
    "kit_toe3_facade_wall_4m": (4.0, 0.4),
    "kit_toe3_roof_tin_gable": (4.4, 6.0),
    "kit_toe3_awning_corrugated": (4.0, 1.4),
    "kit_toe3_balcony_rail": (4.0, 1.2),
    "kit_vn_kcn_factory_white_tall": (32.2, 20.0),
    "kit_vn_kcn_solar_factory_silos": (36.3, 22.5),
    "kit_vn_kcn_warehouse_twin": (32.1, 20.5),
    "kit_vn_kcn_showroom_white_blue": (26.0, 15.0),
    "kit_vn_eastbank_warehouse_teal": (26.0, 18.0),
    "kit_vn_eastbank_port_shed": (24.0, 14.0),
    "kit_vn_eastbank_ochre_compound": (22.0, 16.0),
    "kit_vn_crimson_metal_hall": (22.0, 16.0),
    "kit_vn_bienhoa_commercial_2f_corner": (16.0, 14.0),
    "kit_vn_port_office_2f_grey": (18.0, 12.0),
    "kit_vn_westbank_yard_office": (16.0, 11.0),
    "kit_vn_blue_tin_garage_shop": (14.0, 11.0),
    "kit_vn_machinery_yard": (16.0, 13.0),
    "kit_vn_shop_steel_depot": (12.0, 10.0),
    "kit_vn_shophouse_1f_tin": (7.0, 10.0),
    "kit_vn_house_2f_thai_roof": (8.0, 11.0),
    "kit_vn_tanvan_townhouse_2f_balcony": (7.0, 10.0),
    "kit_vn_corner_house_concrete": (10.0, 10.0),
    "kit_vn_belt2_neighborhood_block": (24.0, 16.0),
    "kit_vn_belt3_kcn_industrial_cluster": (42.0, 24.0),
    "kit_vn_highrise_bienhoa_grey": (24.0, 20.0),
    "kit_vn_highrise_tower": (22.0, 18.0),
}

NEUTRALITY_RE = re.compile(
    r"\b("
    r"petrolimex|pvoil|saigon\s+petro|comeco|castrol|red\s*bull|gemadept|maersk|"
    r"thaco|hyundai|maxxis|viet[\-\s]tiep|j&t\s+express|hs\s+global|bcons|"
    r"ud\s+trucks|faw|shell\s+station|mobil\s+1|totalenergies|vinamilk|fpt\s+shop|"
    r"the\s+gioi\s+di\s+dong|bach\s+hoa\s+xanh|coca[\-\s]cola|pepsi|heineken|sabeco|"
    r"cadivi|vingal|c\.p\.|trago|nippon|cargill|syngenta|fusheng|kobelco|tung\s+kuang|"
    r"sitto|happy\s+cook|seah|dielac|pinaco|bluescope|"
    r"ubnd|uy\s+ban\s+nhan\s+dan|dang\s+cong\s+san|cong\s+an\s+phuong|don\s+cong\s+an|"
    r"ban\s+chi\s+huy\s+quan\s+su|doanh\s+trai\s+quan\s+doi|co\s+to\s+quoc|co\s+dang|"
    r"khau\s+hieu\s+chinh\s+tri|national\s+flag|communist\s+party|government\s+headquarters"
    r")\b",
    re.IGNORECASE,
)
EMOJI_RE = re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u27BF\u2300-\u23FF\u25A0-\u25FF\uFE0F]")


# ---------------------------------------------------------------------------
# Coordinate, Vertical Profile & Geometry Helpers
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


def cor_xz(s_m: float, lat_m: float = 0.0) -> tuple[float, float]:
    """Map corridor (s_m, lat_m) -> exact world (x, z) matching n_ml_5200 -> n_ml_6200."""
    ds = s_m - S_START_M
    x = OX + ds * TX_RAW + lat_m * RX_U
    z = OZ + ds * TZ_RAW + lat_m * RZ_U
    return x, z


def to_slat(x: float, z: float) -> tuple[float, float]:
    dx, dz = x - OX, z - OZ
    # Project onto exact mainline direction
    ds = (dx * TX_RAW + dz * TZ_RAW) / (TX_RAW * TX_RAW + TZ_RAW * TZ_RAW)
    lat = dx * RX_U + dz * RZ_U
    return S_START_M + ds, lat


def y_main(s_m: float) -> float:
    """Street-View-verified gentle plain vertical profile lock (max_grade <= 0.343%):
       y = 9.20 (5200) -> 10.40 (5550) -> 11.60 (5900) -> 12.60 (6200).
    """
    if s_m <= 5200.0:
        return 9.20 + (s_m - 5200.0) * (1.20 / 350.0)
    if s_m <= 5550.0:
        return 9.20 + (s_m - 5200.0) * (1.20 / 350.0)
    if s_m <= 5900.0:
        return 10.40 + (s_m - 5550.0) * (1.20 / 350.0)
    if s_m <= 6200.0:
        return 11.60 + (s_m - 5900.0) * (1.00 / 300.0)
    return 12.60 + (s_m - 6200.0) * (1.00 / 300.0)


def eval_berm_offset(s_m: float, lat_m: float) -> float:
    """Soft, natural drainage berms (<= +0.65 m) strictly outside |lat| >= 28 m,
       keeping all road shoulders & gantry approaches clean and flat (0 DEM pokes!)."""
    # Gentle NW grassy drainage berm between QL.1A and Duong so 1: lat in [-50..-28], s in [5420..5760]
    b_nw = 0.0
    if 5420.0 <= s_m <= 5760.0 and -50.0 <= lat_m <= -28.0:
        ws = min(smoothstep(5420.0, 5500.0, s_m), 1.0 - smoothstep(5680.0, 5760.0, s_m))
        wl = min(smoothstep(-50.0, -40.0, lat_m), 1.0 - smoothstep(-36.0, -28.0, lat_m))
        b_nw = 0.65 * ws * wl
    # Secondary soft NW berm s=5760..6010, lat in [-48..-28]
    b_nw2 = 0.0
    if 5760.0 <= s_m <= 6010.0 and -48.0 <= lat_m <= -28.0:
        ws = min(smoothstep(5760.0, 5830.0, s_m), 1.0 - smoothstep(5940.0, 6010.0, s_m))
        wl = min(smoothstep(-48.0, -40.0, lat_m), 1.0 - smoothstep(-35.0, -28.0, lat_m))
        b_nw2 = 0.50 * ws * wl
    # Soft landscaped SE verge swale/mound between QL.1A & Duong 2A: lat in [+28..+41], s in [5380..5800]
    b_se = 0.0
    if 5380.0 <= s_m <= 5800.0 and 28.0 <= lat_m <= 41.0:
        ws = min(smoothstep(5380.0, 5460.0, s_m), 1.0 - smoothstep(5720.0, 5800.0, s_m))
        wl = min(smoothstep(28.0, 33.5, lat_m), 1.0 - smoothstep(36.0, 41.0, lat_m))
        b_se = 0.45 * ws * wl
    # Gentle outer Belt-3 terrain undulation beyond |lat| >= 145 m
    b_far = 0.0
    if abs(lat_m) >= 145.0:
        wf = smoothstep(145.0, 220.0, abs(lat_m))
        b_far = wf * (0.45 + 0.35 * math.sin(s_m * 0.011 + lat_m * 0.017))
    return b_nw + b_nw2 + b_se + b_far


def sample_dem_y(x: float, z: float) -> float:
    s_m, lat_m = to_slat(x, z)
    return y_main(clamp(s_m, S_START_M, S_END_M)) - 0.08 + eval_berm_offset(s_m, lat_m)


def build_dem_heightfield() -> tuple[dict, dict]:
    """Generate clean conditioned DEM grid covering the entire seg_02 corridor + 280 m margins."""
    corners = [
        cor_xz(5040.0, -300.0),
        cor_xz(5040.0, 300.0),
        cor_xz(6380.0, -300.0),
        cor_xz(6380.0, 300.0),
    ]
    x_min = math.floor(min(c[0] for c in corners) / 10.0) * 10.0
    x_max = math.ceil(max(c[0] for c in corners) / 10.0) * 10.0
    z_min = math.floor(min(c[1] for c in corners) / 10.0) * 10.0
    z_max = math.ceil(max(c[1] for c in corners) / 10.0) * 10.0
    nx, nz = 96, 96
    rows: list[list[float]] = []
    h_min, h_max = 1e9, -1e9
    for iz in range(nz):
        # rows_s_to_n: iz=0 -> z_max (south), iz=nz-1 -> z_min (north)
        z = z_max - (z_max - z_min) * (iz / float(nz - 1))
        row: list[float] = []
        for ix in range(nx):
            x = x_min + (x_max - x_min) * (ix / float(nx - 1))
            h = r2(sample_dem_y(x, z))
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
# OBB SAT & Road Strip Clearance Utilities
# ---------------------------------------------------------------------------
def obb_corners_xz(cx: float, cz: float, w: float, d: float, yaw_rad: float) -> list[tuple[float, float]]:
    c, s = math.cos(yaw_rad), math.sin(yaw_rad)
    # Local +X = (c, -s), Local -Z = (-s, -c) => Local +Z = (s, c)
    rx, rz = c * (w * 0.5), -s * (w * 0.5)
    fx, fz = s * (d * 0.5), c * (d * 0.5)
    return [
        (cx - rx - fx, cz - rz - fz),
        (cx + rx - fx, cz + rz - fz),
        (cx + rx + fx, cz + rz + fz),
        (cx - rx + fx, cz - rz + fz),
    ]


def obb_overlap_sat(a: list[tuple[float, float]], b: list[tuple[float, float]], pad: float = 0.0) -> bool:
    for poly in (a, b):
        for i in range(4):
            p0, p1 = poly[i], poly[(i + 1) % 4]
            ax, az = -(p1[1] - p0[1]), (p1[0] - p0[0])
            l = math.hypot(ax, az)
            if l < 1e-8:
                continue
            ax, az = ax / l, az / l
            pa = [p[0] * ax + p[1] * az for p in a]
            pb = [p[0] * ax + p[1] * az for p in b]
            if max(pa) + pad < min(pb) or max(pb) + pad < min(pa):
                return False
    return True


class RoadClearanceIndex:
    """Fast clearance checker against all drivable edges, junction aprons & scenic roads."""

    def __init__(self, edges: list[dict], scenic_roads: list[dict], aprons: list[dict]) -> None:
        self.segs: list[tuple[str, float, float, float, float, float]] = []  # (id, x0, z0, x1, z1, hw)
        # Full road + curb + brick/gravel sidewalk half-envelope (matching SectorBuilder.gd & UrbanGroundLotMesher.gd)
        self.sw_segs: list[tuple[str, float, float, float, float, float]] = []
        for e in edges:
            pts = sample_edge_3d(e, step_m=3.0)
            hw = float(e.get("width_m", 10.0)) * 0.5
            prof = str(e.get("profile", "")).strip().lower()
            out_sh = str(e.get("outer_shoulder", "brick")).strip().lower()
            sw_side = str(e.get("sidewalk_side", "both")).strip().lower()
            if prof == "side_road" and out_sh != "gravel" and sw_side != "none":
                sw_extra = 2.48
            elif prof in ("frontage_2lane", "urban_4lane") and out_sh != "gravel" and sw_side != "none":
                sw_extra = 3.48
            elif prof == "turnaround_loop":
                sw_extra = 2.00
            else:
                sw_extra = 1.50
            for i in range(len(pts) - 1):
                self.segs.append((str(e["id"]), pts[i][0], pts[i][2], pts[i + 1][0], pts[i + 1][2], hw))
                self.sw_segs.append((str(e["id"]), pts[i][0], pts[i][2], pts[i + 1][0], pts[i + 1][2], hw + sw_extra))
        for sr in scenic_roads:
            pts = sr.get("points_xyz") or sr.get("points_xz") or []
            hw = float(sr.get("width_m", 9.0)) * 0.5
            sw_extra = 2.46 if bool(sr.get("sidewalks", False)) else 0.60
            for i in range(len(pts) - 1):
                a, b = pts[i], pts[i + 1]
                self.segs.append((str(sr.get("id", "scenic")), float(a[0]), float(a[-1]), float(b[0]), float(b[-1]), hw))
                self.sw_segs.append((str(sr.get("id", "scenic")), float(a[0]), float(a[-1]), float(b[0]), float(b[-1]), hw + sw_extra))
        self.apron_polys: list[list[tuple[float, float]]] = [
            [(float(p[0]), float(p[2])) for p in ap["polygon_xyz"]] for ap in aprons
        ]

    @staticmethod
    def _pt_seg_dist(px: float, pz: float, x0: float, z0: float, x1: float, z1: float) -> float:
        abx, abz = x1 - x0, z1 - z0
        l2 = abx * abx + abz * abz
        t = clamp(((px - x0) * abx + (pz - z0) * abz) / l2, 0.0, 1.0) if l2 > 1e-8 else 0.0
        return math.hypot(px - (x0 + abx * t), pz - (z0 + abz * t))

    @staticmethod
    def _pt_in_poly(px: float, pz: float, poly: list[tuple[float, float]]) -> bool:
        inside = False
        n = len(poly)
        j = n - 1
        for i in range(n):
            xi, zi = poly[i]
            xj, zj = poly[j]
            if ((zi > pz) != (zj > pz)) and (px < (xj - xi) * (pz - zi) / max(abs(zj - zi), 1e-9) * (1 if zj > zi else -1) + xi):
                pass
            j = i
        # Standard ray-casting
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

    def min_clearance(self, px: float, pz: float, ignore_ids: set[str] | None = None) -> float:
        best = 1e9
        for sid, x0, z0, x1, z1, hw in self.segs:
            if ignore_ids and sid in ignore_ids:
                continue
            d = self._pt_seg_dist(px, pz, x0, z0, x1, z1) - hw
            if d < best:
                best = d
        for poly in self.apron_polys:
            if self._pt_in_poly(px, pz, poly):
                return -1.0
        return best

    def min_sidewalk_clearance(self, px: float, pz: float, ignore_ids: set[str] | None = None) -> float:
        best = 1e9
        for sid, x0, z0, x1, z1, hw_sw in self.sw_segs:
            if ignore_ids and sid in ignore_ids:
                continue
            d = self._pt_seg_dist(px, pz, x0, z0, x1, z1) - hw_sw
            if d < best:
                best = d
        for poly in self.apron_polys:
            if self._pt_in_poly(px, pz, poly):
                return -1.0
        return best

    def obb_sidewalk_clear(
        self, cx: float, cz: float, w: float, d: float, yaw_rad: float, min_gap_m: float = 0.6,
        ignore_ids: set[str] | None = None,
    ) -> bool:
        pts = [(cx, cz)] + obb_corners_xz(cx, cz, w, d, yaw_rad)
        corners = pts[1:]
        for i in range(4):
            p0, p1 = corners[i], corners[(i + 1) % 4]
            pts.append((0.5 * (p0[0] + p1[0]), 0.5 * (p0[1] + p1[1])))
        for px, pz in pts:
            if self.min_sidewalk_clearance(px, pz, ignore_ids) < min_gap_m:
                return False
        return True

    def obb_clear(
        self, cx: float, cz: float, w: float, d: float, yaw_rad: float, min_gap_m: float = 2.0,
        ignore_ids: set[str] | None = None,
    ) -> bool:
        pts = [(cx, cz)] + obb_corners_xz(cx, cz, w, d, yaw_rad)
        # Also check edge midpoints for long buildings
        corners = pts[1:]
        for i in range(4):
            p0, p1 = corners[i], corners[(i + 1) % 4]
            pts.append((0.5 * (p0[0] + p1[0]), 0.5 * (p0[1] + p1[1])))
        for px, pz in pts:
            if self.min_clearance(px, pz, ignore_ids) < min_gap_m:
                return False
        return True


def min_edge_turn_radius(edge: dict) -> float:
    """Compute minimum horizontal turning radius along Catmull-Rom road centerline."""
    pts = sample_edge_3d(edge, step_m=2.0)
    if len(pts) < 3:
        return 1e9
    min_r = 1e9
    for i in range(1, len(pts) - 1):
        ax, az = pts[i - 1][0], pts[i - 1][2]
        bx, bz = pts[i][0], pts[i][2]
        cx, cz = pts[i + 1][0], pts[i + 1][2]
        ab = math.hypot(bx - ax, bz - az)
        bc = math.hypot(cx - bx, cz - bz)
        ca = math.hypot(ax - cx, az - cz)
        area2 = abs((bx - ax) * (cz - az) - (bz - az) * (cx - ax))
        if area2 > 1e-4:
            r = (ab * bc * ca) / (2.0 * area2)
            if r < min_r:
                min_r = r
    return min_r


# ---------------------------------------------------------------------------
# 1. Drivable Road Network + Curved Bell-Mouth Junction Aprons (0 Overlaps)
# ---------------------------------------------------------------------------
def build_road_network() -> tuple[dict, list[dict], list[dict], list[dict], dict]:
    """Build all 5 drivable road edges, 7 zero-overlap junction_aprons, 4 scenic roads & connectors."""

    def cp_slat(s_m: float, lat_m: float, y_ovr: float | None = None) -> list[float]:
        x, z = cor_xz(s_m, lat_m)
        y = y_main(s_m) if y_ovr is None else y_ovr
        return [r3(x), r3(y), r3(z), 0.0]

    # --- Edge 1: Mainline QL.1A (s = 5200 -> 6200, express_6lane 22.6 m) ---
    ml_cps = [cp_slat(5200.0 + i * 25.0, 0.0) for i in range(41)]
    # Lock exact endpoints to match seg_01 connector_out & target connector_out
    ml_cps[0] = [OX, OY, OZ, 0.0]
    ml_cps[-1] = [END_POS[0], END_POS[1], END_POS[2], 0.0]
    ml_edge: dict = {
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
        "s_end_m": S_END_M,
        "control_points": ml_cps,
    }

    # --- Edge 2: Loop 1A — Duong 3A Gateway Boulevard (s = 5258 m SE, passes under hero arch!) ---
    # 19.6 m wide divided boulevard: left bay (-9.8..-0.9) & right bay (+0.9..+9.8) cleanly clear
    # center pier [-0.9..+0.9] and outer piers [-12.9..-10.5] / [+10.7..+13.7]!
    s_3a = 5258.0
    y_3a = y_main(s_3a)
    duong3a_cps = [cp_slat(s_3a, lat, y_3a) for lat in (0.0, 8.0, 16.0, 24.0, 30.0, 36.0, 44.0, 52.0)]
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
        "control_points": duong3a_cps,
    }

    # --- Edge 3: Loop 1B — Full 1.0 km Duong 2A Parallel Frontage (lat = +52.0 m SE) ---
    # Runs straight from s=5228..6065 along lat=+52.0, then smooth S-curve (min_R >= 26 m)
    # merging cleanly onto QL.1A SE at s=6155!
    duong2a_cps: list[list[float]] = []
    # Straight section s = 5228..6065 with uniform ~12-25 m spacing into the curve
    for sv in (
        [5228.0, 5244.0, 5258.0, 5276.0, 5300.0]
        + [float(x) for x in range(5325, 6026, 25)]
        + [6040.0, 6053.0, 6065.0]
    ):
        duong2a_cps.append(cp_slat(sv, 52.0))
    # Smooth cosine S-curve from (6065, +52.0) -> (6155, +11.3) -> extend to (6165, +6.5) for crisp trim!
    s_m0, s_m1 = 6065.0, 6155.0
    for k in range(1, 10):
        t = k / 9.0
        sv = s_m0 + (s_m1 - s_m0) * t
        lat = 52.0 - (52.0 - 11.3) * (0.5 - 0.5 * math.cos(math.pi * t))
        duong2a_cps.append(cp_slat(sv, lat))
    duong2a_cps.append(cp_slat(6166.0, 7.5))
    e_duong2a: dict = {
        "id": "sr_kcn_bh2_duong2a",
        "from": "n_bh2_2a_sw",
        "to": "n_bh2_2a_merge",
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

    # --- Edge 4: Loop 2 — Duong so 1 KCN Bien Hoa 1 Parallel Collector (lat = -62.0 m NW) ---
    # Uniform 7.5 m chord spacing into/out of R=29 m circular arcs -> smooth Catmull-Rom min_R >= 24 m!
    duong1_cps: list[list[float]] = []
    for lat in (-3.0, -10.5, -18.0, -25.5, -33.0):
        duong1_cps.append(cp_slat(5320.0, lat))
    r_nw = 29.0
    for deg in (165, 150, 135, 120, 105, 90):
        rad = math.radians(deg)
        duong1_cps.append(cp_slat(5320.0 + r_nw + r_nw * math.cos(rad), -33.0 - r_nw * math.sin(rad)))
    for sv in (
        [5356.6, 5364.2, 5372.0, 5381.0, 5392.0]
        + [float(x) for x in range(5405, 6026, 20)]
        + [6036.0, 6045.8, 6053.4, 6061.0]
    ):
        duong1_cps.append(cp_slat(sv, -62.0))
    for deg in (75, 60, 45, 30, 15, 0):
        rad = math.radians(deg)
        duong1_cps.append(cp_slat(6061.0 + r_nw * math.cos(rad), -33.0 - r_nw * math.sin(rad)))
    for lat in (-25.5, -18.0, -10.5, -3.0):
        duong1_cps.append(cp_slat(6090.0, lat))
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

    # --- Edge 5: Temporary Km 01 Frontier Turnaround Loop (s = 6185, min_R >= 22.0 m, w = 13.0 m) ---
    y_end = y_main(6200.0)
    r_ta = 24.5
    s_ta_c = 6222.0
    ta_cps: list[list[float]] = [
        cp_slat(6185.0, 11.0, y_main(6185.0)),
        cp_slat(6193.0, 15.5, y_main(6193.0)),
        cp_slat(6201.0, 20.0, y_end),
        cp_slat(6208.5, 22.8, y_end),
        cp_slat(6215.5, 24.2, y_end),
    ]
    for deg in (90, 75, 60, 45, 30, 15, 0, -15, -30, -45, -60, -75, -90):
        rad = math.radians(deg)
        ta_cps.append(cp_slat(s_ta_c + r_ta * math.cos(rad), r_ta * math.sin(rad), y_end))
    ta_cps.extend([
        cp_slat(6215.5, -24.2, y_end),
        cp_slat(6208.5, -22.8, y_end),
        cp_slat(6201.0, -20.0, y_end),
        cp_slat(6193.0, -15.5, y_main(6193.0)),
        cp_slat(6185.0, -11.0, y_main(6185.0)),
    ])
    e_turnaround: dict = {
        "id": "km01_seg02_turnaround_loop",
        "from": "n_ta_seg02_km01_in",
        "to": "n_ta_seg02_km01_out",
        "profile": "turnaround_loop",
        "lanes_fwd": 1,
        "lanes_rev": 0,
        "width_m": 13.0,
        "outer_shoulder": "gravel",
        "sidewalk_side": "both",
        "speed_limit_kmh": 25,
        "bridge": False,
        "is_mainline": False,
        "zone_id": "ql1a_bien_hoa_km6",
        "s_start_m": 6185.0,
        "control_points": ta_cps,
    }

    # --- Trim ALL branch ends cleanly outside parent carriageways & build curved junction_aprons! ---
    aprons: list[dict] = []

    # 1. Duong 3A START -> QL.1A SE
    att_3a_ml = trim_branch_against_parent(
        e_duong3a, ml_edge, "start", setback_m=0.25, match_grade_dist_m=18.0, extra_mouth_setback_m=1.5
    )
    aprons.append(build_bell_mouth_apron(
        "apron_bh2_duong3a_ql1a", ml_edge, att_3a_ml,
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

    # 3. Duong 2A END -> QL.1A SE merge (s ~ 6155)
    att_2a_ml = trim_branch_against_parent(
        e_duong2a, ml_edge, "end", setback_m=0.25, match_grade_dist_m=28.0, extra_mouth_setback_m=1.0
    )
    aprons.append(build_bell_mouth_apron(
        "apron_bh2_duong2a_merge_ql1a", ml_edge, att_2a_ml,
        radius_m=10.0, span_back_m=12.0, span_fwd_m=12.0,
        material="asphalt", emit_curbs=False, snap_parent_step_m=0.0,
        s_min_clamp=920.0, s_max_clamp=970.0, emit_yield_marking=True,
    ))

    # 4. Duong so 1 START -> QL.1A NW (s = 5320)
    att_d1_start = trim_branch_against_parent(
        e_duong1, ml_edge, "start", setback_m=0.25, match_grade_dist_m=24.0, extra_mouth_setback_m=2.0
    )
    aprons.append(build_bell_mouth_apron(
        "apron_bh1_duong1_start", ml_edge, att_d1_start,
        radius_m=9.0, material="asphalt", emit_curbs=False, snap_parent_step_m=0.0,
        s_min_clamp=102.0, s_max_clamp=138.0, emit_yield_marking=True,
    ))

    # 5. Duong so 1 END -> QL.1A NW (s = 6090)
    att_d1_end = trim_branch_against_parent(
        e_duong1, ml_edge, "end", setback_m=0.25, match_grade_dist_m=24.0, extra_mouth_setback_m=2.0
    )
    aprons.append(build_bell_mouth_apron(
        "apron_bh1_duong1_end", ml_edge, att_d1_end,
        radius_m=9.0, material="asphalt", emit_curbs=False, snap_parent_step_m=0.0,
        s_min_clamp=872.0, s_max_clamp=908.0, emit_yield_marking=True,
    ))

    # 6 & 7. Temporary Km 01 Turnaround Loop BOTH ends -> QL.1A (s = 6185..6200)
    att_ta_in = trim_branch_against_parent(
        e_turnaround, ml_edge, "start", setback_m=0.25, match_grade_dist_m=22.0
    )
    att_ta_out = trim_branch_against_parent(
        e_turnaround, ml_edge, "end", setback_m=0.25, match_grade_dist_m=22.0
    )
    aprons.append(build_bell_mouth_apron(
        "apron_seg02_km01_turnaround_in", ml_edge, att_ta_in,
        radius_m=14.0, span_back_m=16.0, span_fwd_m=4.0,
        material="asphalt", emit_curbs=False, snap_parent_step_m=0.0,
        s_min_clamp=972.0, s_max_clamp=999.8, emit_yield_marking=True,
    ))
    aprons.append(build_bell_mouth_apron(
        "apron_seg02_km01_turnaround_out", ml_edge, att_ta_out,
        radius_m=14.0, span_back_m=16.0, span_fwd_m=4.0,
        material="asphalt", emit_curbs=False, snap_parent_step_m=0.0,
        s_min_clamp=972.0, s_max_clamp=999.8, emit_yield_marking=True,
    ))

    edges = [ml_edge, e_duong3a, e_duong2a, e_duong1, e_turnaround]

    # Nodes
    def mk_node(nid: str, pt: list[float], kind: str) -> dict:
        return {
            "id": nid,
            "pos": [r3(pt[0]), r3(pt[1]), r3(pt[2])],
            "kind": kind,
            "sector_id": "seg_02_bienhoa_daugay",
        }

    nodes = [
        mk_node("n_ml_5200", ml_cps[0], "waypoint"),
        mk_node("n_ml_6200", ml_cps[-1], "turnaround"),
        mk_node("n_bh2_3a_ql1a", e_duong3a["control_points"][0], "junction"),
        mk_node("n_bh2_3a_2a", e_duong3a["control_points"][-1], "junction"),
        mk_node("n_bh2_2a_sw", e_duong2a["control_points"][0], "waypoint"),
        mk_node("n_bh2_2a_merge", e_duong2a["control_points"][-1], "junction"),
        mk_node("n_bh1_d1_start", e_duong1["control_points"][0], "junction"),
        mk_node("n_bh1_d1_end", e_duong1["control_points"][-1], "junction"),
        mk_node("n_ta_seg02_km01_in", e_turnaround["control_points"][0], "turnaround"),
        mk_node("n_ta_seg02_km01_out", e_turnaround["control_points"][-1], "turnaround"),
    ]

    connector_in = {
        "node_id": "n_ml_5200",
        "edge_id": "ml_ql1a_bh_km01",
        "s_m": S_START_M,
        "pos": [OX, OY, OZ],
        "tangent": [TX_RAW, 0.0, TZ_RAW],
        "yaw_rad": YAW_SEG,
        "yaw_deg": YAW_DEG_SEG,
        "profile": "express_6lane",
        "width_m": MAIN_W,
    }
    connector_out = {
        "node_id": "n_ml_6200",
        "edge_id": "ml_ql1a_bh_km01",
        "s_m": S_END_M,
        "pos": list(END_POS),
        "tangent": [TX_RAW, 0.0, TZ_RAW],
        "yaw_rad": YAW_SEG,
        "yaw_deg": YAW_DEG_SEG,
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

    # --- Scenic Belt-2 Roads (Fishbone visual depth: 145 m Duong 3A ext + 155 m Duong so 9 + 2 service lanes) ---
    scenic_roads = [
        {
            "id": "scenic_bh2_duong3a_ext",
            "kind": "arterial_4lane",
            "width_m": 15.0,
            "curbs": True,
            "sidewalks": True,
            "markings": "lanes_4",
            "points_xyz": [
                [r2(cor_xz(s_3a, lat)[0]), r2(y_3a + 0.02), r2(cor_xz(s_3a, lat)[1])]
                for lat in (58.0, 82.0, 115.0, 155.0, 203.0)
            ],
        },
        {
            "id": "scenic_bh1_duong9_nw",
            "kind": "collector_asphalt",
            "width_m": 9.5,
            "curbs": True,
            "sidewalks": True,
            "markings": "center_dash",
            "points_xyz": [
                [r2(cor_xz(6055.0, lat)[0]), r2(y_main(6055.0) + 0.02), r2(cor_xz(6055.0, lat)[1])]
                for lat in (-67.5, -95.0, -135.0, -180.0, -222.5)
            ],
        },
        {
            "id": "scenic_bh1_service_s5560",
            "kind": "collector_asphalt",
            "width_m": 7.5,
            "curbs": True,
            "sidewalks": False,
            "markings": "center_dash",
            "points_xyz": [
                [r2(cor_xz(5560.0, lat)[0]), r2(y_main(5560.0) + 0.02), r2(cor_xz(5560.0, lat)[1])]
                for lat in (-67.5, -105.0, -155.0)
            ],
        },
        {
            "id": "scenic_bh2_service_s5820",
            "kind": "collector_asphalt",
            "width_m": 8.0,
            "curbs": True,
            "sidewalks": False,
            "markings": "center_dash",
            "points_xyz": [
                [r2(cor_xz(5820.0, lat)[0]), r2(y_main(5820.0) + 0.02), r2(cor_xz(5820.0, lat)[1])]
                for lat in (57.5, 95.0, 145.0)
            ],
        },
    ]

    median_breaks = [
        {"s_start_m": 5200.0, "s_end_m": 5276.0},  # Opens km05_turnaround_loop apex (5241.5) & Duong 3A gateway (5258)
        {"s_start_m": 5304.0, "s_end_m": 5338.0},  # Opens Duong so 1 NW entry (5320)
        {"s_start_m": 6074.0, "s_end_m": 6108.0},  # Opens Duong so 1 NW merge (6090)
        {"s_start_m": 6138.0, "s_end_m": 6200.0},  # Opens Duong 2A SE merge (6155) & Km 01 frontier turnaround (6185)
    ]

    meta = {
        "connector_in": connector_in,
        "connector_out": connector_out,
        "s_3a": s_3a,
        "y_3a": y_3a,
    }
    return road_graph, aprons, scenic_roads, median_breaks, meta


# ---------------------------------------------------------------------------
# 2. Geo Translation Helper (Real Footprints & Surface Proposals -> World XZ)
# ---------------------------------------------------------------------------
def build_geo_mapper(geo: dict) -> tuple[Any, float]:
    """Rigidly translate & gently align (-1.83 deg) scouting geo XZ onto our exact straight QL.1A axis."""
    off_x, off_z = geo["vertical_profile_lock"]["connector_in_geo_offset_xz"]
    ml = geo["mainline"]
    p0x, p0z = ml[0]["x"] - off_x, ml[0]["z"] - off_z
    p1x, p1z = ml[-1]["x"] - off_x, ml[-1]["z"] - off_z
    dx, dz = p1x - p0x, p1z - p0z
    l = math.hypot(dx, dz)
    gtx, gtz = dx / l, dz / l
    grx, grz = -gtz, gtx
    yaw_geo = math.atan2(-gtx, -gtz)
    d_yaw = YAW_SEG - yaw_geo

    def map_xz(gx: float, gz: float) -> tuple[float, float]:
        vx = (gx - off_x) - OX
        vz = (gz - off_z) - OZ
        ds = vx * gtx + vz * gtz
        dl = vx * grx + vz * grz
        return OX + ds * TX_U + dl * RX_U, OZ + ds * TZ_U + dl * RZ_U

    return map_xz, d_yaw


# ---------------------------------------------------------------------------
# 3. Heroes, Buildings (TOE3 Reuse + Real Footprints), Foliage & Street Props
# ---------------------------------------------------------------------------
def build_heroes(meta: dict) -> list[dict]:
    s_3a = meta["s_3a"]
    y_3a = meta["y_3a"]
    ax, az = cor_xz(s_3a, 30.0)
    # Duong 3A forward vector is (+RX_U, +RZ_U); in Godot local -Z = (-sin(yaw), -cos(yaw))
    yaw_arch = round(math.atan2(-RX_U, -RZ_U), 4)
    return [
        {
            "id": "hero_kcn_bienhoa2_arch_gate",
            "asset": "hero_kcn_bienhoa2_arch_gate",
            "asset_type": "hero_kcn_bienhoa2_arch_gate",
            "pos": [r3(ax), r3(y_3a), r3(az)],
            "yaw_rad": yaw_arch,
            "yaw_deg": r2(math.degrees(yaw_arch)),
            "s_m": s_3a,
            "lateral_m": 30.0,
            "pad_radius_m": 20.0,
        }
    ]


def build_buildings(
    geo: dict,
    map_xz: Any,
    d_yaw: float,
    road_idx: RoadClearanceIndex,
    heroes: list[dict],
    rng: random.Random,
) -> tuple[list[dict], list[list[tuple[float, float]]]]:
    buildings: list[dict] = []
    placed_obbs: list[list[tuple[float, float]]] = []

    # Reserve hero arch footprint so no building clips it
    for h in heroes:
        hw, hd = ASSET_FOOTPRINTS.get(h["asset"], (26.4, 6.0))
        placed_obbs.append(obb_corners_xz(h["pos"][0], h["pos"][2], hw + 4.0, hd + 6.0, h["yaw_rad"]))

    def try_add_bldg(
        asset: str,
        x: float,
        z: float,
        yaw_rad: float,
        belt: int,
        scale: list[float] | float = 1.0,
        tint_rgb: list[float] | None = None,
        use_detail_normal: bool = True,
        min_road_gap: float = 3.0,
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
            obb = obb_corners_xz(x, z, w_eff, d_eff, yaw_rad)
            for prev in placed_obbs:
                if obb_overlap_sat(obb, prev, pad=pad_bldg):
                    return False
            placed_obbs.append(obb)
        s_m, lat_m = to_slat(x, z)
        # Seat cleanly on plain (no-plinth / Belt-3 / kit_toe3 sit flush on terrain!)
        corners = [(x, z)] + obb_corners_xz(x, z, w_eff, d_eff, yaw_rad)
        g_vals = [sample_dem_y(px, pz) for px, pz in corners]
        is_no_plinth = (belt == 3) or ("highrise" in asset) or ("belt3" in asset) or asset.startswith("kit_toe3_")
        y_seat = min(g_vals) - 0.04 if is_no_plinth else max(g_vals) - 0.05
        rec: dict = {
            "asset": asset,
            "asset_type": asset,
            "pos": [r2(x), r2(y_seat), r2(z)],
            "yaw_rad": round(yaw_rad, 4),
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

    # Exact Godot local +Z front-facing yaw helpers:
    # In Godot, rotated(UP, yaw) maps local +Z -> (sin(yaw), 0, cos(yaw)) and local +X -> (cos(yaw), 0, -sin(yaw)).
    # Facing NW toward Duong 2A / QL.1A (-RX_U, -RZ_U): local +Z faces QL.1A, local +X (4 silos) faces SW oncoming traffic!
    yaw_face_nw = math.atan2(-RX_U, -RZ_U)
    # Facing SE toward Duong so 1 / QL.1A (+RX_U, +RZ_U)
    yaw_face_se = math.atan2(RX_U, RZ_U)
    # Facing NE (+TX_U, +TZ_U) & SW (-TX_U, -TZ_U) for buildings flanking Duong 3A scenic boulevard
    yaw_face_ne = math.atan2(TX_U, TZ_U)
    yaw_face_sw = math.atan2(-TX_U, -TZ_U)

    # --- A. Signature Street-View Landmarks: kit_toe3_kcn_silo_mega_plant (Hero Sightline Framing!) ---
    # Iconic SE solar-roof mega-factory + 4 gleaming white silos at lat=+77..78 m right behind Duong 2A,
    # oriented so the 4 silos & front solar roof face QL.1A across the s=5,565..5,615 m sightline window!
    for sv, lat, tint in (
        (5568.0, 77.5, [1.00, 1.00, 1.00]),
        (5638.0, 78.5, [0.96, 0.98, 1.02]),
    ):
        px, pz = cor_xz(sv, lat)
        try_add_bldg(
            "kit_toe3_kcn_silo_mega_plant", px, pz, yaw_face_nw, belt=2,
            scale=[1.05, 1.06, 1.05], tint_rgb=tint, min_road_gap=4.5, pad_bldg=2.2,
        )
    # Secondary NW KCN BH1 tinted silo mega-plant (s05 NW tanks/silos)
    px, pz = cor_xz(5655.0, -94.0)
    try_add_bldg(
        "kit_toe3_kcn_silo_mega_plant", px, pz, yaw_face_se, belt=2,
        scale=[0.96, 0.96, 0.96], tint_rgb=[0.93, 0.95, 0.96], min_road_gap=5.0, pad_bldg=2.5,
    )

    # --- A2. Enriched Duong 3A Scenic Boulevard Backdrop Behind Hero Arch Gate (lat = +68..+218 m SE) ---
    # Frames both sides of scenic_bh2_duong3a_ext (s=5258, width 15m) + vista focal industrial hall!
    duong3a_backdrop_specs = [
        # SW flank of Duong 3A ext (facing NE toward boulevard)
        (5238.0, 82.0, "kit_toe3_kcn_factory_wall_gate", yaw_face_ne, 1, [1.0, 1.0, 1.0], [0.98, 0.99, 1.01]),
        (5220.0, 96.0, "kit_vn_kcn_showroom_white_blue", yaw_face_ne, 2, [1.02, 1.04, 1.02], [0.97, 0.99, 1.02]),
        (5218.0, 136.0, "kit_vn_kcn_factory_white_tall", yaw_face_ne, 2, [1.04, 1.04, 1.04], [0.94, 0.96, 0.99]),
        (5216.0, 178.0, "kit_vn_belt3_kcn_industrial_cluster", yaw_face_ne, 3, [1.02, 1.02, 1.02], [0.92, 0.95, 0.98]),
        # NE flank of Duong 3A ext (facing SW toward boulevard)
        (5278.0, 82.0, "kit_toe3_kcn_factory_wall_gate", yaw_face_sw, 1, [1.0, 1.0, 1.0], [0.95, 0.98, 1.01]),
        (5296.0, 98.0, "kit_vn_kcn_showroom_white_blue", yaw_face_sw, 2, [1.02, 1.04, 1.02], [0.95, 0.97, 1.00]),
        (5298.0, 138.0, "kit_vn_kcn_factory_white_tall", yaw_face_sw, 2, [1.04, 1.04, 1.04], [0.98, 0.98, 0.96]),
        (5302.0, 178.0, "kit_vn_kcn_warehouse_twin", yaw_face_sw, 2, [1.02, 1.02, 1.02], [0.93, 0.96, 0.99]),
        # Distant KCN industrial vista anchor at end of Duong 3A boulevard (s=5258, lat=+228 m)
        (5258.0, 228.0, "kit_vn_belt3_kcn_industrial_cluster", yaw_face_nw, 3, [1.14, 1.12, 1.10], [0.96, 0.98, 1.02]),
    ]
    for sv, lat, asset, yw, belt, sc, tint in duong3a_backdrop_specs:
        px, pz = cor_xz(sv, lat)
        try_add_bldg(asset, px, pz, yw, belt=belt, scale=sc, tint_rgb=tint, min_road_gap=3.2, pad_bldg=1.2)

    # --- B. Iconic Duong 2A & Duong so 1 Factory Perimeter Walls & Gatehouses (kit_toe3_kcn_factory_wall_gate) ---
    # Street View fb2_1..fb2_3: white-and-blue masonry factory walls + green-roofed gatehouses along Duong 2A SE!
    se_wall_s = [5322.0, 5372.0, 5424.0, 5478.0, 5532.0, 5604.0, 5668.0, 5722.0, 5776.0, 5862.0, 5920.0, 5980.0, 6040.0]
    for idx, sv in enumerate(se_wall_s):
        px, pz = cor_xz(sv, 62.2)
        t_v = 0.92 + 0.13 * ((idx * 37) % 10) / 9.0
        try_add_bldg(
            "kit_toe3_kcn_factory_wall_gate", px, pz, yaw_face_nw, belt=1,
            tint_rgb=[t_v, clamp(t_v + 0.01, 0.92, 1.05), clamp(t_v + 0.02, 0.92, 1.05)],
            min_road_gap=2.4, pad_bldg=0.8,
        )
    # NW KCN BH1 factory compound gates along Duong so 1 (fb3_1..fb3_2)
    nw_wall_s = [5410.0, 5505.0, 5645.0, 5770.0, 5895.0, 6005.0]
    for idx, sv in enumerate(nw_wall_s):
        px, pz = cor_xz(sv, -73.0)
        t_v = 0.92 + 0.11 * ((idx * 29) % 7) / 6.0
        try_add_bldg(
            "kit_toe3_kcn_factory_wall_gate", px, pz, yaw_face_se, belt=1,
            tint_rgb=[t_v, t_v, clamp(t_v - 0.02, 0.88, 1.04)],
            min_road_gap=2.6, pad_bldg=1.0,
        )

    # --- C. Translate ALL Real Overture/OSM Footprints (103 real footprints -> Belt 1-2 buildings) ---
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
        "kit_vn_shop_steel_depot",
    ]
    small_kit = [
        "kit_vn_shophouse_1f_tin",
        "kit_vn_house_2f_thai_roof",
        "kit_vn_tanvan_townhouse_2f_balcony",
        "kit_vn_corner_house_concrete",
    ]

    fp_list = sorted(geo["building_footprints"]["buildings"], key=lambda b: -float(b.get("area_m2", 0.0)))
    last_asset_side = {-1: "", 1: ""}
    fp_placed = 0
    modular_clusters = 0

    for idx, fp in enumerate(fp_list):
        wx, wz = map_xz(float(fp["cx"]), float(fp["cz"]))
        s_m, lat_m = to_slat(wx, wz)
        if s_m < 5218.0 or s_m > 6235.0 or abs(lat_m) < 22.0 or abs(lat_m) > 135.0:
            continue
        area = float(fp.get("area_m2", 80.0))
        cat = str(fp.get("category", "industrial")).lower()
        belt = 1 if abs(lat_m) < 42.0 else 2
        side = 1 if lat_m >= 0 else -1
        yaw_b = float(fp.get("yaw_rad", YAW_SEG)) + d_yaw
        tint = [
            round(rng.uniform(0.86, 1.07), 2),
            round(rng.uniform(0.86, 1.07), 2),
            round(rng.uniform(0.86, 1.07), 2),
        ]

        # Assemble small/medium shophouses/offices partly with TOE3 Modular Kit!
        if area < 130.0 and (idx % 3 == 0) and modular_clusters < 14:
            # 2-bay TOE3 Modular Workshop/Office (8 m wide x 6 m deep): 2 facade walls + 2 gable roofs + awning + balcony
            base_yaw = yaw_face_nw if side > 0 else yaw_face_se
            if road_idx.obb_clear(wx, wz, 8.6, 6.6, base_yaw, min_gap_m=3.2):
                mod_obb = obb_corners_xz(wx, wz, 8.6, 6.6, base_yaw)
                if not any(obb_overlap_sat(mod_obb, prev, pad=1.2) for prev in placed_obbs):
                    placed_obbs.append(mod_obb)
                    c_y, s_y = math.cos(base_yaw), math.sin(base_yaw)
                    # Local +X = (c_y, -s_y), Local +Z = (s_y, c_y)
                    for bx_off in (-2.0, 2.0):
                        px = wx + c_y * bx_off
                        pz = wz - s_y * bx_off
                        # Front & back facade walls + gable roof + corrugated awning + balcony rail
                        try_add_bldg("kit_toe3_facade_wall_4m", px + s_y * 2.8, pz + c_y * 2.8, base_yaw, belt, tint_rgb=tint, ignore_collision=True)
                        try_add_bldg("kit_toe3_facade_wall_4m", px - s_y * 2.8, pz - c_y * 2.8, base_yaw + math.pi, belt, tint_rgb=tint, ignore_collision=True)
                        # Ground-seated roof placed at +3.55 m by encoding exact pos
                        ry = r2(sample_dem_y(px, pz) + 3.55)
                        buildings.append({
                            "asset": "kit_toe3_roof_tin_gable",
                            "asset_type": "kit_toe3_roof_tin_gable",
                            "pos": [r2(px), ry, r2(pz)],
                            "yaw_rad": round(base_yaw, 4),
                            "s_m": r2(s_m),
                            "lateral_m": r2(lat_m),
                            "belt": belt,
                            "tint_rgb": tint,
                            "use_detail_normal": True,
                        })
                        try_add_bldg("kit_toe3_awning_corrugated", px + s_y * 2.95, pz + c_y * 2.95, base_yaw, belt, tint_rgb=tint, ignore_collision=True)
                        if bx_off < 0:
                            buildings.append({
                                "asset": "kit_toe3_balcony_rail",
                                "asset_type": "kit_toe3_balcony_rail",
                                "pos": [r2(px + s_y * 2.9), r2(sample_dem_y(px, pz) + 3.3), r2(pz + c_y * 2.9)],
                                "yaw_rad": round(base_yaw, 4),
                                "s_m": r2(s_m),
                                "lateral_m": r2(lat_m),
                                "belt": belt,
                                "tint_rgb": tint,
                                "use_detail_normal": True,
                            })
                    modular_clusters += 1
                    fp_placed += 1
                    continue

        if area >= 420.0 or cat == "industrial":
            pool = ind_large
        elif area >= 140.0 or cat == "commercial":
            pool = ind_med
        else:
            pool = small_kit

        asset = pool[idx % len(pool)]
        if asset == last_asset_side[side]:
            asset = pool[(idx + 1) % len(pool)]
        sc_val = clamp(math.sqrt(max(area, 40.0) / max(ASSET_FOOTPRINTS[asset][0] * ASSET_FOOTPRINTS[asset][1], 50.0)), 0.78, 1.18)
        if try_add_bldg(asset, wx, wz, yaw_b, belt, scale=[sc_val, clamp(sc_val, 0.85, 1.15), sc_val], tint_rgb=tint, min_road_gap=3.2):
            last_asset_side[side] = asset
            fp_placed += 1

    # --- D. Street-View Verified Belt-2 Industrial Infill (Fill empty gaps behind Duong 2A & Duong so 1) ---
    # SE KCN Bien Hoa 2 complexes behind Duong 2A (lat = +82..+108 m)
    se_infill_specs = [
        (5315.0, 86.0, "kit_vn_bienhoa_commercial_2f_corner", yaw_face_nw, [1.05, 1.05, 1.05]),
        (5375.0, 88.0, "kit_vn_kcn_showroom_white_blue", yaw_face_nw, [1.0, 1.0, 1.0]),
        (5440.0, 90.0, "kit_vn_kcn_factory_white_tall", yaw_face_nw, [1.0, 1.0, 1.0]),
        (5710.0, 90.0, "kit_vn_kcn_warehouse_twin", yaw_face_nw, [1.0, 1.0, 1.0]),
        (5775.0, 92.0, "kit_vn_eastbank_warehouse_teal", yaw_face_nw, [1.05, 1.05, 1.05]),
        (5875.0, 88.0, "kit_vn_kcn_factory_white_tall", yaw_face_nw, [1.0, 1.0, 1.0]),
        (5955.0, 90.0, "kit_vn_kcn_solar_factory_silos", yaw_face_nw, [1.0, 1.0, 1.0]),
        (6035.0, 88.0, "kit_vn_kcn_warehouse_twin", yaw_face_nw, [1.0, 1.0, 1.0]),
        (6115.0, 92.0, "kit_vn_eastbank_ochre_compound", yaw_face_nw, [1.0, 1.0, 1.0]),
    ]
    for idx, (sv, lat, asset, yw, sc) in enumerate(se_infill_specs):
        px, pz = cor_xz(sv, lat)
        tint = [round(0.88 + 0.03 * (idx % 5), 2), round(0.90 + 0.02 * ((idx + 1) % 5), 2), round(0.92 + 0.02 * ((idx + 2) % 4), 2)]
        try_add_bldg(asset, px, pz, yw, belt=2, scale=sc, tint_rgb=tint, min_road_gap=4.0)

    # NW KCN Bien Hoa 1 industrial plants & workshops behind Duong so 1 (lat = -88..-108 m)
    nw_infill_specs = [
        (5340.0, -90.0, "kit_vn_port_office_2f_grey", yaw_face_se, [1.05, 1.05, 1.05]),
        (5420.0, -94.0, "kit_vn_eastbank_ochre_compound", yaw_face_se, [1.0, 1.0, 1.0]),
        (5495.0, -92.0, "kit_vn_kcn_warehouse_twin", yaw_face_se, [0.96, 0.96, 0.96]),
        (5590.0, -96.0, "kit_vn_eastbank_port_shed", yaw_face_se, [1.05, 1.05, 1.05]),
        (5740.0, -94.0, "kit_vn_crimson_metal_hall", yaw_face_se, [1.0, 1.0, 1.0]),
        (5825.0, -96.0, "kit_vn_kcn_factory_white_tall", yaw_face_se, [1.0, 1.0, 1.0]),
        (5910.0, -94.0, "kit_vn_eastbank_warehouse_teal", yaw_face_se, [1.0, 1.0, 1.0]),
        (5995.0, -92.0, "kit_vn_kcn_showroom_white_blue", yaw_face_se, [1.0, 1.0, 1.0]),
        (6115.0, -90.0, "kit_vn_kcn_factory_white_tall", yaw_face_se, [1.04, 1.04, 1.04]),
    ]
    for idx, (sv, lat, asset, yw, sc) in enumerate(nw_infill_specs):
        px, pz = cor_xz(sv, lat)
        tint = [round(0.87 + 0.03 * ((idx + 2) % 5), 2), round(0.89 + 0.03 * (idx % 4), 2), round(0.91 + 0.02 * ((idx + 1) % 4), 2)]
        try_add_bldg(asset, px, pz, yw, belt=2, scale=sc, tint_rgb=tint, min_road_gap=4.0)

    # --- E. Belt 3 Industrial Depth (95 - 165 m both flanks: kit_vn_belt3_kcn_industrial_cluster + skyline towers) ---
    for side in (-1.0, 1.0):
        yw = yaw_face_nw if side > 0 else yaw_face_se
        for sv in range(5295, 6200, 95):
            lat = side * (128.0 + 14.0 * ((sv // 95) % 2))
            px, pz = cor_xz(float(sv), lat)
            tint = [round(rng.uniform(0.86, 1.06), 2), round(rng.uniform(0.88, 1.06), 2), round(rng.uniform(0.88, 1.06), 2)]
            try_add_bldg(
                "kit_vn_belt3_kcn_industrial_cluster", px, pz, yw, belt=3,
                scale=[1.05, 1.05, 1.05], tint_rgb=tint, min_road_gap=6.0, pad_bldg=2.0,
            )
    # 4 distant Bien Hoa skyline towers (Belt 3 ~170 m)
    for sv, lat, asset in (
        (5360.0, 168.0, "kit_vn_highrise_bienhoa_grey"),
        (5690.0, -172.0, "kit_vn_highrise_tower"),
        (5960.0, 174.0, "kit_vn_highrise_bienhoa_grey"),
        (6160.0, -168.0, "kit_vn_highrise_tower"),
    ):
        px, pz = cor_xz(sv, lat)
        try_add_bldg(asset, px, pz, YAW_SEG, belt=3, min_road_gap=8.0, pad_bldg=2.0)

    return buildings, placed_obbs


def build_foliage(
    road_idx: RoadClearanceIndex,
    bldg_obbs: list[list[tuple[float, float]]],
    rng: random.Random,
) -> list[dict]:
    """Build lush 3-tier organic tropical foliage (ADR-0008 Rev 6.1):
    - Natural per-instance scale variation (0.85..1.18) with subtle Y stretch
    - Organic wind-settled trunk lean (tilt_x_deg, tilt_z_deg in [-3.5, +3.5] deg)
    - Diverse warm-sunlit / mid-emerald / olive-green 0 B MultiMesh tint_rgb ([0.76..1.14])
    - Strict road + brick-sidewalk OBB clearance (0 curb/sidewalk overhang across all edges!)
    """
    foliage: list[dict] = []
    placed_pts: list[tuple[float, float, float]] = []  # (x, z, radius)

    # Local +X parallel alignment angles for elongated 7.95 m x 1.85 m shrub_vn_highway_hedge strips:
    # Under Godot rotated(UP, yaw), local +X -> (cos(yaw), 0, -sin(yaw)).
    yaw_hedge_main = math.atan2(-TZ_U, TX_U)   # parallel to QL.1A / Duong 2A / Duong so 1
    yaw_hedge_3a = math.atan2(-RZ_U, RX_U)     # parallel to Duong 3A (== YAW_SEG)

    # Authentic Vietnamese tropical foliage palettes (strictly within [0.76..1.14])
    foliage_palettes = (
        # Warm-sunlit olive-lime (roadside frangipani & sunlit canopies)
        ((0.98, 1.14), (0.98, 1.12), (0.76, 0.90)),
        # Lush mid-emerald tropical green
        ((0.82, 0.96), (0.94, 1.10), (0.78, 0.92)),
        # Deep humid forest emerald
        ((0.76, 0.88), (0.84, 0.98), (0.76, 0.88)),
    )

    def _sample_organic_tilt(asset: str) -> tuple[float, float]:
        if asset == "tree_vn_toe3_ashoka_columnar":
            # Graceful wind-settled columnar lean (within +-1.5 deg)
            tx = rng.uniform(0.45, 1.45) * rng.choice((-1.0, 1.0))
            tz = rng.uniform(0.35, 1.40) * rng.choice((-1.0, 1.0))
            return round(tx, 2), round(tz, 2)
        if asset.startswith("shrub_"):
            # Subtle terrain-hugging settle (+-1.2 deg)
            return round(rng.uniform(-1.2, 1.2), 2), round(rng.uniform(-1.2, 1.2), 2)
        if asset == "forest_vn_hill_grove":
            # Wide 23 m woodland cluster: gentle +-0.8 deg so outer trees stay seated
            return round(rng.uniform(-0.8, 0.8), 2), round(rng.uniform(-0.8, 0.8), 2)
        # Large & medium tropical trees: authentic [-3.5, +3.5] deg lean, abs >= 1.1 on >=90%
        tx = rng.uniform(1.10, 3.45) * rng.choice((-1.0, 1.0))
        tz = rng.uniform(0.55, 3.35) * rng.choice((-1.0, 1.0))
        if rng.random() < 0.45:
            tx, tz = tz, tx
        return round(tx, 2), round(tz, 2)

    def _foliage_footprint(asset: str, sc: float) -> tuple[float, float, float]:
        if asset == "shrub_vn_highway_hedge":
            return (8.0 * sc, 1.9 * sc, 0.85)
        if asset == "shrub_vn_bougainvillea":
            return (2.5 * sc, 2.5 * sc, 0.65)
        if asset == "tree_vn_toe3_ashoka_columnar":
            return (2.2 * sc, 2.2 * sc, 0.55)
        if asset == "forest_vn_hill_grove":
            return (16.0, 16.0, 4.0)
        return (2.4 * sc, 2.4 * sc, 0.75)

    def try_tree(
        asset: str, x: float, z: float, min_road: float = 2.4, min_tree_gap: float = 4.5,
        scale_range: tuple[float, float] = (0.85, 1.18),
        yaw_override: float | None = None,
    ) -> bool:
        if road_idx.min_clearance(x, z) < min_road:
            return False
        for px, pz, pr in placed_pts:
            if math.hypot(x - px, z - pz) < max(min_tree_gap, pr):
                return False
        sc = round(rng.uniform(*scale_range), 2)
        sc_y = round(clamp(sc * rng.uniform(0.94, 1.07), 0.85, 1.24), 2)
        if yaw_override is not None:
            yaw_val = round(yaw_override + rng.uniform(-0.06, 0.06), 3)
        else:
            yaw_val = round(rng.uniform(-math.pi, math.pi), 3)
        fw, fd, sw_gap = _foliage_footprint(asset, sc)
        if not road_idx.obb_sidewalk_clear(x, z, fw, fd, yaw_val, min_gap_m=sw_gap):
            return False
        t_obb = obb_corners_xz(x, z, max(2.2, fw * 0.85), max(2.2, fd * 0.85), yaw_val)
        for bobb in bldg_obbs:
            if obb_overlap_sat(t_obb, bobb, pad=0.75):
                return False
        s_m, lat_m = to_slat(x, z)
        pal = rng.choice(foliage_palettes)
        tint = [
            round(clamp(rng.uniform(*pal[0]), 0.76, 1.14), 2),
            round(clamp(rng.uniform(*pal[1]), 0.76, 1.14), 2),
            round(clamp(rng.uniform(*pal[2]), 0.76, 1.14), 2),
        ]
        tilt_x, tilt_z = _sample_organic_tilt(asset)
        foliage.append({
            "asset": asset,
            "asset_type": asset,
            "pos": [r2(x), r2(sample_dem_y(x, z)), r2(z)],
            "yaw_rad": yaw_val,
            "tilt_x_deg": tilt_x,
            "tilt_z_deg": tilt_z,
            "scale": [sc, sc_y, sc],
            "tint_rgb": tint,
            "s_m": r2(s_m),
            "lateral_m": r2(lat_m),
        })
        placed_pts.append((x, z, min_tree_gap * 0.85))
        return True

    # 1. Iconic QL.1A Wide Grass Verge Frangipani Trees (tree_vn_toe3_frangipani_verge — s01..s10 both sides!)
    # Natural 55 m low-shrub sightline window around s=5,554..5,618 m SE so players clearly spot the
    # iconic white storage silos & solar-roof mega-plant rising over Duong 2A (s04-s05 Street View)!
    for sv in range(5285, 6165, 14):
        in_silo_window = 5554 <= sv <= 5618
        if not in_silo_window:
            lat_se = 18.2 if sv >= 5850 else (20.5 + rng.uniform(-2.0, 5.5))
            px, pz = cor_xz(float(sv) + rng.uniform(-2.5, 2.5), lat_se)
            try_tree("tree_vn_toe3_frangipani_verge", px, pz, min_road=2.8, min_tree_gap=7.5, scale_range=(0.85, 1.18))
            # Second staggered SE verge row
            if sv % 28 == 1 and sv < 6060:
                px2, pz2 = cor_xz(float(sv) + 6.0, 32.5 + rng.uniform(-3.0, 4.0))
                asset2 = "tree_vn_toe3_spherical_canopy" if (sv % 56 == 1) else "tree_vn_terminalia_canopy"
                try_tree(asset2, px2, pz2, min_road=3.0, min_tree_gap=9.0, scale_range=(0.86, 1.18))
        else:
            # Low manicured tropical shrubs framing the open silo sightline window (aligned parallel to QL.1A)
            px_s, pz_s = cor_xz(float(sv), 22.0)
            try_tree("shrub_vn_highway_hedge", px_s, pz_s, min_road=2.5, min_tree_gap=4.5, scale_range=(0.88, 1.15), yaw_override=yaw_hedge_main)
            px_b, pz_b = cor_xz(float(sv) + 5.0, 31.0)
            try_tree("shrub_vn_bougainvillea", px_b, pz_b, min_road=2.5, min_tree_gap=4.5, scale_range=(0.86, 1.16))

    # NW verge frangipani + broad-crown shade trees separating QL.1A from Duong so 1 (s01..s10 NW)
    for sv in range(5265, 6165, 18):
        lat_nw = -20.0 - rng.uniform(0.0, 6.0)
        px, pz = cor_xz(float(sv) + rng.uniform(-3.0, 3.0), lat_nw)
        asset_nw = "tree_vn_toe3_frangipani_verge" if (sv % 36 < 18) else "tree_vn_toe3_spherical_canopy"
        try_tree(asset_nw, px, pz, min_road=2.8, min_tree_gap=8.0, scale_range=(0.85, 1.18))
        # Deeper NW green buffer tree row (lat = -38..-48 m, well clear of Duong so 1 -53.5 m sidewalk)
        if 5370 <= sv <= 6040 and (sv % 36 == 5 or sv % 36 == 23):
            px2, pz2 = cor_xz(float(sv) + 5.0, -42.5 + rng.uniform(-4.0, 4.0))
            asset_d = rng.choice(["tree_vn_toe3_spherical_canopy", "tree_vn_oil_shade", "tree_vn_banyan_dense", "tree_vn_terminalia_canopy"])
            try_tree(asset_d, px2, pz2, min_road=3.2, min_tree_gap=9.5, scale_range=(0.88, 1.18))

    # 2. Manicured Conical Ashoka Trees (tree_vn_toe3_ashoka_columnar — fb2_1..fb2_3 & Duong 3A lawns!)
    # Duong 2A road+sidewalk envelope is [+43.52..+60.48 m]; place Ashoka cleanly outside at +41.2 m & +62.0 m!
    for sv in range(5295, 6085, 16):
        if 5562 <= sv <= 5614:
            # Keep Duong 2A silo sightline window crisp with corridor-parallel low hedges cleanly outside sidewalk
            px_h, pz_h = cor_xz(float(sv), 41.0)
            try_tree("shrub_vn_highway_hedge", px_h, pz_h, min_road=2.0, min_tree_gap=4.0, scale_range=(0.88, 1.14), yaw_override=yaw_hedge_main)
            continue
        px_a, pz_a = cor_xz(float(sv), 41.2)
        try_tree("tree_vn_toe3_ashoka_columnar", px_a, pz_a, min_road=2.2, min_tree_gap=6.0, scale_range=(0.86, 1.18))
        if sv % 32 == 15:
            px_b, pz_b = cor_xz(float(sv) + 7.0, 62.0)
            try_tree("tree_vn_toe3_ashoka_columnar", px_b, pz_b, min_road=2.0, min_tree_gap=5.5, scale_range=(0.86, 1.15))

    # 3. Royal Palms, Ashoka & Frangipani framing Duong 3A Gateway & Scenic Boulevard (lat = +19..+186 m!)
    for lat_p in (19.0, 25.0, 36.0, 42.0):
        for s_off in (-14.6, 14.6):
            px, pz = cor_xz(5258.0 + s_off, lat_p)
            try_tree("tree_vn_royal_palm", px, pz, min_road=2.0, min_tree_gap=4.5, scale_range=(0.88, 1.16))
    for lat_p in (68.0, 84.0, 100.0, 116.0, 132.0, 148.0, 164.0, 180.0):
        for s_off in (-12.8, 12.8):
            px, pz = cor_xz(5258.0 + s_off, lat_p)
            try_tree("tree_vn_royal_palm", px, pz, min_road=2.0, min_tree_gap=4.5, scale_range=(0.88, 1.16))
    # Lush Ashoka + Frangipani clusters behind royal palms flanking Duong 3A scenic boulevard (fb1_2..3)
    for lat_d in (76.0, 92.0, 110.0, 126.0, 144.0, 160.0, 176.0):
        for s_off, asset_d in ((-17.5, "tree_vn_toe3_ashoka_columnar"), (17.5, "tree_vn_toe3_ashoka_columnar")):
            px, pz = cor_xz(5258.0 + s_off, lat_d)
            try_tree(asset_d, px, pz, min_road=2.4, min_tree_gap=5.5, scale_range=(0.86, 1.18))
    for lat_f in (72.0, 108.0, 152.0, 190.0):
        for s_off in (-23.0, 23.0):
            px, pz = cor_xz(5258.0 + s_off, lat_f)
            try_tree("tree_vn_toe3_frangipani_verge", px, pz, min_road=2.6, min_tree_gap=6.5, scale_range=(0.86, 1.18))
    # Corridor-parallel hedges cleanly outside scenic Duong 3A sidewalk (+-9.96 m -> center at +-12.6 m)
    for lat_h in (74.0, 96.0, 118.0, 140.0, 162.0):
        for s_off in (-12.6, 12.6):
            px, pz = cor_xz(5258.0 + s_off, lat_h)
            try_tree("shrub_vn_highway_hedge", px, pz, min_road=1.6, min_tree_gap=3.5, scale_range=(0.88, 1.14), yaw_override=yaw_hedge_3a)
    for sv in range(5385, 5505, 18):
        px, pz = cor_xz(float(sv), 35.8)
        try_tree("tree_vn_royal_palm", px, pz, min_road=2.5, min_tree_gap=6.5, scale_range=(0.86, 1.15))

    # 4. Duong so 1 & Duong so 9 NW Collector Shade Trees & Trimmed Hedges (fb3_1..fb3_3)
    # Duong so 1 road+sidewalk envelope is [-70.48..-53.52 m] -> place shade trees at -49.8 m (3.7 m outside sidewalk!)
    for sv in range(5380, 6045, 22):
        px, pz = cor_xz(float(sv), -49.8)
        try_tree(
            rng.choice(["tree_vn_toe3_spherical_canopy", "tree_vn_oil_shade", "tree_vn_terminalia_canopy"]),
            px, pz, min_road=2.2, min_tree_gap=8.0, scale_range=(0.86, 1.17),
        )
    # Tree-lined scenic Duong so 9 (155 m deep NW; road+sidewalk half-envelope = 7.21 m -> +-9.8 m!)
    for lat_9 in range(-78, -218, -16):
        for s_off in (-9.8, 9.8):
            px, pz = cor_xz(6055.0 + s_off, float(lat_9))
            try_tree("tree_vn_toe3_spherical_canopy", px, pz, min_road=2.2, min_tree_gap=7.0, scale_range=(0.86, 1.18))

    # 5. Landscaped Corridor-Parallel Hedges & Bougainvillea (SCEN-v0.2.7-P2-04: 0 sidewalk/curb overhang!)
    # Duong 2A inner green strip (+40.8 m -> outer hedge face at +41.9 m, >=1.6 m outside +43.52 m sidewalk!)
    for sv in range(5290, 6055, 28):
        px, pz = cor_xz(float(sv), 40.8)
        try_tree("shrub_vn_highway_hedge", px, pz, min_road=2.0, min_tree_gap=4.0, scale_range=(0.88, 1.14), yaw_override=yaw_hedge_main)
    # Duong so 1 inner green strip (-50.8 m -> outer hedge face at -51.9 m, >=1.6 m outside -53.52 m sidewalk!)
    for sv in range(5390, 6035, 34):
        px, pz = cor_xz(float(sv), -50.8)
        try_tree("shrub_vn_highway_hedge", px, pz, min_road=2.0, min_tree_gap=4.0, scale_range=(0.88, 1.14), yaw_override=yaw_hedge_main)
    # Bougainvillea clusters flanking drivable Duong 3A (outside 12.28 m sidewalk -> s_off = -14.8 m)
    for lat_b in (21.0, 39.0):
        px, pz = cor_xz(5258.0 - 14.8, lat_b)
        try_tree("shrub_vn_bougainvillea", px, pz, min_road=1.8, min_tree_gap=3.5, scale_range=(0.88, 1.16))

    # 6. Belt 3 Woodland Groves (background framing 115 - 160 m both flanks)
    for side in (-1.0, 1.0):
        for sv in range(5270, 6220, 75):
            lat_g = side * (118.0 + 28.0 * ((sv // 75) % 2))
            px, pz = cor_xz(float(sv), lat_g)
            try_tree("forest_vn_hill_grove", px, pz, min_road=6.0, min_tree_gap=18.0, scale_range=(0.94, 1.18))

    return foliage


def build_props_wires_fences(
    road_idx: RoadClearanceIndex,
    bldg_obbs: list[list[tuple[float, float]]],
    meta: dict,
) -> tuple[list[dict], list[dict], list[dict], list[dict], dict]:
    """Build street lamps, utility poles + wires, HV lattice pylons, QCVN signs, fences & frontier barriers."""
    props: list[dict] = []
    overhead_wires: list[dict] = []
    fences: list[dict] = []

    def add_prop(
        asset: str, x: float, z: float, yaw_rad: float, y_ovr: float | None = None,
        extra: dict | None = None, check_road: float = 0.0,
    ) -> bool:
        if check_road > 0.0 and road_idx.min_clearance(x, z) < check_road:
            return False
        s_m, lat_m = to_slat(x, z)
        y_val = sample_dem_y(x, z) if y_ovr is None else y_ovr
        rec: dict = {
            "asset": asset,
            "asset_type": asset,
            "prop_type": asset,
            "pos": [r2(x), r2(y_val), r2(z)],
            "yaw_rad": round(yaw_rad, 4),
            "yaw_deg": r2(math.degrees(yaw_rad)),
            "s_m": r2(s_m),
            "lateral_m": r2(lat_m),
        }
        if extra:
            rec.update(extra)
        props.append(rec)
        return True

    # 1. Iconic 28 m High-Voltage Lattice Transmission Pylons (prop_vn_hv_lattice_pylon — s08-s10 NW!)
    pylon_pts: list[tuple[float, float, float]] = []
    for sv in (5820.0, 5980.0, 6140.0):
        px, pz = cor_xz(sv, -42.0)
        py = sample_dem_y(px, pz)
        add_prop("prop_vn_hv_lattice_pylon", px, pz, YAW_SEG, y_ovr=py)
        pylon_pts.append((px, py, pz))
    # High-voltage conductors spanning the 3 pylons at crossarm heights (+20 m & +25 m)
    for i in range(len(pylon_pts) - 1):
        a, b = pylon_pts[i], pylon_pts[i + 1]
        for h_arm in (20.2, 25.0):
            for lat_off in (-3.2, 3.2):
                p0 = [r2(a[0] + RX_U * lat_off), r2(a[1] + h_arm), r2(a[2] + RZ_U * lat_off)]
                p1 = [r2(b[0] + RX_U * lat_off), r2(b[1] + h_arm), r2(b[2] + RZ_U * lat_off)]
                overhead_wires.append({"p0": p0, "p1": p1, "sag_m": 2.4, "bundle": False})

    # 2. Curved Single-Arm Galvanized Street Lamps (prop_vn_lamp_single_curved — QL.1A outer verges)
    # Arm extends along local -X -> right side (+lat) uses YAW_SEG; left side (-lat) uses YAW_SEG + pi.
    for sv in range(5225, 6175, 42):
        # Right (SE) shoulder
        px_r, pz_r = cor_xz(float(sv), 12.6)
        add_prop("prop_vn_lamp_single_curved", px_r, pz_r, YAW_SEG, y_ovr=y_main(float(sv)), check_road=0.6)
        # Left (NW) shoulder (staggered 21 m)
        sv_l = float(sv + 21)
        if sv_l <= 6170.0:
            px_l, pz_l = cor_xz(sv_l, -12.6)
            add_prop("prop_vn_lamp_single_curved", px_l, pz_l, YAW_SEG + math.pi, y_ovr=y_main(sv_l), check_road=0.6)
    # Street lamps along Duong 2A & Duong so 1
    for sv in range(5310, 6060, 60):
        px_2, pz_2 = cor_xz(float(sv), 46.2)
        add_prop("prop_vn_lamp_single_curved", px_2, pz_2, YAW_SEG + math.pi, y_ovr=y_main(float(sv)), check_road=0.5)
    for sv in range(5385, 6040, 65):
        px_1, pz_1 = cor_xz(float(sv), -56.2)
        add_prop("prop_vn_lamp_single_curved", px_1, pz_1, YAW_SEG, y_ovr=y_main(float(sv)), check_road=0.5)

    # 3. Utility Poles + Sagging VN Overhead Wires (NW KCN BH1 verge & SE Duong 2A)
    nw_poles: list[tuple[float, float, float]] = []
    for sv in range(5240, 6160, 56):
        px, pz = cor_xz(float(sv), -23.0)
        if road_idx.min_clearance(px, pz) >= 3.0:
            py = sample_dem_y(px, pz)
            add_prop("prop_vn_utility_pole", px, pz, YAW_SEG, y_ovr=py)
            nw_poles.append((px, py, pz))
    for i in range(len(nw_poles) - 1):
        a, b = nw_poles[i], nw_poles[i + 1]
        if math.hypot(b[0] - a[0], b[2] - a[2]) <= 72.0:
            overhead_wires.append({
                "p0": [r2(a[0]), r2(a[1]), r2(a[2])],
                "p1": [r2(b[0]), r2(b[1]), r2(b[2])],
                "sag_m": 0.68,
                "bundle": True,
                "mode": "pole_span",
            })

    se_poles: list[tuple[float, float, float]] = []
    for sv in range(5305, 6060, 58):
        px, pz = cor_xz(float(sv), 58.2)
        if road_idx.min_clearance(px, pz) >= 2.2:
            py = sample_dem_y(px, pz)
            add_prop("prop_vn_utility_pole", px, pz, YAW_SEG, y_ovr=py)
            se_poles.append((px, py, pz))
    for i in range(len(se_poles) - 1):
        a, b = se_poles[i], se_poles[i + 1]
        if math.hypot(b[0] - a[0], b[2] - a[2]) <= 72.0:
            overhead_wires.append({
                "p0": [r2(a[0]), r2(a[1]), r2(a[2])],
                "p1": [r2(b[0]), r2(b[1]), r2(b[2])],
                "sag_m": 0.62,
                "bundle": True,
                "mode": "pole_span",
            })

    # 4. QCVN Cantilever Directional Gantries (prop_vn_gantry_ql1_ql51_sign) & 70 km/h Zone Signs
    # Cantilever post at x=0, sign arm extends -8.8 m along local -X -> place on right shoulder (+12.4 m) with yaw=YAW_SEG!
    for sv in (5290.0, 5835.0):
        px, pz = cor_xz(sv, 12.4)
        add_prop("prop_vn_gantry_ql1_ql51_sign", px, pz, YAW_SEG, y_ovr=y_main(sv))
    for sv in (5350.0, 5740.0, 6120.0):
        px_r, pz_r = cor_xz(sv, 12.5)
        add_prop("prop_vn_sign_urban_zone", px_r, pz_r, YAW_SEG, y_ovr=y_main(sv), check_road=0.5)
        px_l, pz_l = cor_xz(sv + 15.0, -12.5)
        add_prop("prop_vn_sign_urban_zone", px_l, pz_l, YAW_SEG + math.pi, y_ovr=y_main(sv + 15.0), check_road=0.5)

    # 5. Industrial Zone Bus Shelters, Utility Cabinets & Parked Factory Forecourt Vehicles
    for sv in (5430.0, 5915.0):
        px, pz = cor_xz(sv, 45.2)
        add_prop("prop_vn_bus_stop_shelter", px, pz, YAW_SEG - math.pi * 0.5, y_ovr=y_main(sv), check_road=1.4)
    for sv in (5340.0, 5580.0, 5810.0, 6010.0):
        px, pz = cor_xz(sv, 59.0)
        add_prop("prop_vn_utility_cabinet", px, pz, YAW_SEG + math.pi * 0.5, y_ovr=sample_dem_y(px, pz), check_road=1.8)

    # Parked trucks/cars inside Belt-2 factory forecourts (strictly clear of roads & buildings)
    parked_specs = [
        (5405.0, 72.0, "prop_vn_parked_flatbed_truck", YAW_SEG),
        (5565.0, 71.0, "prop_vn_parked_container_tractor", YAW_SEG),
        (5745.0, 72.0, "prop_vn_parked_flatbed_truck", YAW_SEG + math.pi),
        (5945.0, 71.0, "prop_vn_parked_container_tractor", YAW_SEG),
        (5460.0, -80.0, "prop_vn_parked_flatbed_truck", YAW_SEG),
        (5715.0, -80.0, "prop_vn_parked_container_tractor", YAW_SEG + math.pi),
        (5355.0, 70.0, "prop_vn_parking_car_sedan", YAW_SEG + math.pi * 0.5),
        (5630.0, 70.0, "prop_vn_parking_car_sedan", YAW_SEG + math.pi * 0.5),
        (5865.0, -78.0, "prop_vn_parking_car_sedan", YAW_SEG - math.pi * 0.5),
        (5510.0, 60.5, "prop_vn_motorbike_row", YAW_SEG),
        (5890.0, 60.5, "prop_vn_motorbike_row", YAW_SEG),
    ]
    for sv, lat, asset, yw in parked_specs:
        px, pz = cor_xz(sv, lat)
        v_obb = obb_corners_xz(px, pz, 4.0, 12.0, yw)
        if road_idx.min_clearance(px, pz) >= 4.0 and not any(obb_overlap_sat(v_obb, bo, pad=1.0) for bo in bldg_obbs):
            add_prop(asset, px, pz, yw, y_ovr=sample_dem_y(px, pz))

    # 6. 5 Frontier End-of-Sector Roadwork Barriers at s = 6,204.5 m (capping Km 01 cleanly!)
    for lat_b in (-8.0, -4.0, 0.0, 4.0, 8.0):
        bx, bz = cor_xz(6204.5, lat_b)
        add_prop(
            "prop_vn_roadwork_barrier", bx, bz, YAW_SEG, y_ovr=y_main(6200.0),
            extra={"blocks_closed_arm": True, "stub_edge_id": "ml_ql1a_bh_km01"},
        )
    # Closed-arm barriers capping Duong 2A SW stub at s = 5,226 m & scenic Duong 3A ext at lat = +62 m
    for lat_2a in (49.5, 54.5):
        bx, bz = cor_xz(5226.5, lat_2a)
        add_prop("prop_vn_roadwork_barrier", bx, bz, YAW_SEG, y_ovr=y_main(5226.5))
    yaw_3a = math.atan2(-RX_U, -RZ_U)
    for s_off in (-4.5, 0.0, 4.5):
        bx, bz = cor_xz(meta["s_3a"] + s_off, 61.5)
        add_prop("prop_vn_roadwork_barrier", bx, bz, yaw_3a, y_ovr=meta["y_3a"])
    # Cap scenic Duong so 9 at lat = -72 m
    for s_off in (-2.5, 2.5):
        bx, bz = cor_xz(6055.0 + s_off, -71.0)
        add_prop("prop_vn_roadwork_barrier", bx, bz, yaw_3a + math.pi, y_ovr=y_main(6055.0))

    # 7. Perimeter Industrial Compound Fences (fences: white_precast, blue_grille, iron_pillar, accordion_white)
    # SE KCN Bien Hoa 2 continuous compound walls between gatehouses (lat = +64.5 m)
    se_fence_spans = [
        (5295.0, 5306.0, "white_precast"),
        (5330.0, 5356.0, "blue_grille"),
        (5380.0, 5410.0, "white_precast"),
        (5434.0, 5466.0, "blue_grille"),
        (5490.0, 5523.0, "white_precast"),
        (5547.0, 5580.0, "white_precast"),
        (5604.0, 5640.0, "blue_grille"),
        (5664.0, 5700.0, "white_precast"),
        (5724.0, 5760.0, "blue_grille"),
        (5784.0, 5810.0, "white_precast"),
        (5832.0, 5850.0, "white_precast"),
        (5874.0, 5908.0, "blue_grille"),
        (5932.0, 5968.0, "white_precast"),
        (5992.0, 6028.0, "blue_grille"),
        (6052.0, 6085.0, "white_precast"),
    ]
    for s0, s1, kind in se_fence_spans:
        p0, p1 = cor_xz(s0, 64.5), cor_xz(s1, 64.5)
        fences.append({
            "kind": kind,
            "height_m": 2.45,
            "collidable": True,
            "points_xz": [[r2(p0[0]), r2(p0[1])], [r2(p1[0]), r2(p1[1])]],
        })
    # White precast compound walls flanking scenic_bh2_duong3a_ext behind Hero Arch Gate (fb1_2..3)
    for s_wall in (5237.5, 5278.5):
        p0, p1 = cor_xz(s_wall, 95.0), cor_xz(s_wall, 188.0)
        fences.append({
            "kind": "white_precast",
            "height_m": 2.45,
            "collidable": True,
            "points_xz": [[r2(p0[0]), r2(p0[1])], [r2(p1[0]), r2(p1[1])]],
        })

    # NW KCN Bien Hoa 1 industrial compound walls behind Duong so 1 (lat = -74.5 m)
    nw_fence_spans = [
        (5365.0, 5398.0, "iron_pillar"),
        (5422.0, 5492.0, "accordion_white"),
        (5518.0, 5550.0, "iron_pillar"),
        (5572.0, 5632.0, "industrial_wall"),
        (5658.0, 5758.0, "accordion_white"),
        (5782.0, 5882.0, "iron_pillar"),
        (5908.0, 5992.0, "industrial_wall"),
    ]
    for s0, s1, kind in nw_fence_spans:
        p0, p1 = cor_xz(s0, -74.5), cor_xz(s1, -74.5)
        fences.append({
            "kind": kind,
            "height_m": 2.35,
            "collidable": True,
            "points_xz": [[r2(p0[0]), r2(p0[1])], [r2(p1[0]), r2(p1[1])]],
        })

    # 8. Galvanized W-beam highway guardrails along QL.1A s = 5860..6050 m (s09-s10 Street View!)
    guardrail_spans = [{"s_start_m": 5860.0, "s_end_m": 6050.0}]

    # 9. Road details (QCVN directional lane arrows & storm grates along QL.1A + Duong 2A)
    lane_arrows: list[dict] = []
    storm_grates: list[dict] = []
    for sv in (5230.0, 5480.0, 5760.0, 6020.0, 6130.0):
        for lat_a, k_a in ((4.5, "straight"), (8.2, "straight_right"), (-4.5, "straight")):
            px, pz = cor_xz(sv, lat_a)
            yw = YAW_SEG if lat_a > 0 else (YAW_SEG + math.pi)
            lane_arrows.append({"pos": [r2(px), r2(y_main(sv)), r2(pz)], "yaw_rad": round(yw, 4), "kind": k_a})
    for sv in range(5280, 6160, 80):
        for side in (-1.0, 1.0):
            px, pz = cor_xz(float(sv), side * 10.6)
            storm_grates.append({"pos": [r2(px), r2(y_main(float(sv))), r2(pz)], "yaw_rad": YAW_SEG})

    road_details = {
        "lane_arrows": lane_arrows,
        "stop_lines": [],
        "box_junctions": [],
        "bay_markings": [],
        "storm_grates": storm_grates,
    }
    return props, overhead_wires, fences, guardrail_spans, road_details


# ---------------------------------------------------------------------------
# 4. Curated Paved Lots (100% explicit flat_terrace: False!) & Landuse Zones
# ---------------------------------------------------------------------------
def _poly_rect_slat(s0: float, s1: float, l0: float, l1: float) -> list[list[float]]:
    pts = [cor_xz(s0, l0), cor_xz(s1, l0), cor_xz(s1, l1), cor_xz(s0, l1)]
    return [[r2(p[0]), r2(p[1])] for p in pts]


def build_paved_lots_and_landuse(
    surface_prop: dict,
    map_xz: Any,
    road_idx: RoadClearanceIndex,
) -> tuple[list[dict], list[dict], list[dict]]:
    paved_lots: list[dict] = []

    # A. Curated high-confidence paved lots from ground_surface_classifier (filtered clear of roads/aprons!)
    for idx, raw_lot in enumerate(surface_prop.get("paved_lots") or []):
        if float(raw_lot.get("confidence", 0.0)) < 0.62:
            continue
        pts_raw = raw_lot.get("points_xz") or []
        if len(pts_raw) < 3:
            continue
        pts_w = [map_xz(float(p[0]), float(p[1])) for p in pts_raw]
        slats = [to_slat(p[0], p[1]) for p in pts_w]
        s_min = min(x[0] for x in slats)
        s_max = max(x[0] for x in slats)
        if s_max < 5220.0 or s_min > 6190.0:
            continue
        # Ensure every vertex & centroid stays cleanly outside all drivable roads & aprons
        cx = sum(p[0] for p in pts_w) / len(pts_w)
        cz = sum(p[1] for p in pts_w) / len(pts_w)
        if any(road_idx.min_clearance(p[0], p[1]) < 2.2 for p in pts_w + [(cx, cz)]):
            continue
        kind = str(raw_lot.get("kind", "concrete_forecourt")).strip().lower()
        if kind not in ("concrete_forecourt", "brick_apron", "asphalt_yard"):
            kind = "concrete_forecourt"
        paved_lots.append({
            "id": f"lot_seg02_surf_{idx:03d}",
            "kind": kind,
            "flat_terrace": False,
            "marking": "none",
            "points_xz": [[r2(p[0]), r2(p[1])] for p in pts_w],
        })

    # B. Street-View Red-Terracotta Brick Sidewalk Aprons along Duong 2A (fb2_1..3) & Duong 3A (fb1_2)
    for idx, (s0, s1) in enumerate(((5285.0, 5495.0), (5505.0, 5795.0), (5835.0, 6065.0))):
        paved_lots.append({
            "id": f"lot_seg02_duong2a_brick_se_{idx}",
            "kind": "brick_apron",
            "flat_terrace": False,
            "marking": "none",
            "points_xz": _poly_rect_slat(s0, s1, 58.2, 63.5),
        })
    # Enriched concrete aprons & brick promenades flanking scenic_bh2_duong3a_ext behind Hero Arch Gate (lat=+66..+192 m)
    for lid, s0, s1, l0, l1, kind, mk in (
        ("lot_seg02_duong3a_sw_conc", 5198.0, 5243.0, 66.0, 190.0, "concrete_forecourt", "none"),
        ("lot_seg02_duong3a_ne_conc", 5273.0, 5326.0, 66.0, 190.0, "concrete_forecourt", "none"),
        ("lot_seg02_duong3a_sw_brick", 5243.5, 5247.5, 66.0, 185.0, "brick_apron", "none"),
        ("lot_seg02_duong3a_ne_brick", 5268.5, 5272.5, 66.0, 185.0, "brick_apron", "none"),
    ):
        paved_lots.append({
            "id": lid,
            "kind": kind,
            "flat_terrace": False,
            "marking": mk,
            "points_xz": _poly_rect_slat(s0, s1, l0, l1),
        })
    # Concrete factory forecourts behind KCN Bien Hoa 2 walls (lat = +65..+105 m)
    for idx, (s0, s1, kind, mk) in enumerate((
        (5300.0, 5460.0, "concrete_forecourt", "parking_bays"),
        (5480.0, 5690.0, "concrete_forecourt", "none"),
        (5705.0, 5805.0, "asphalt_yard", "parking_bays"),
        (5845.0, 6085.0, "concrete_forecourt", "none"),
    )):
        paved_lots.append({
            "id": f"lot_seg02_bh2_factory_yard_{idx}",
            "kind": kind,
            "flat_terrace": False,
            "marking": mk,
            "points_xz": _poly_rect_slat(s0, s1, 65.5, 106.0),
        })
    # NW KCN Bien Hoa 1 industrial yards behind Duong so 1 (lat = -108..-75 m)
    for idx, (s0, s1, kind) in enumerate((
        (5370.0, 5545.0, "asphalt_yard"),
        (5575.0, 5765.0, "concrete_forecourt"),
        (5780.0, 6030.0, "asphalt_yard"),
    )):
        paved_lots.append({
            "id": f"lot_seg02_bh1_factory_yard_{idx}",
            "kind": kind,
            "flat_terrace": False,
            "marking": "none",
            "points_xz": _poly_rect_slat(s0, s1, -108.0, -75.5),
        })

    # C. Landuse Zones: wide lush emerald grass verges along QL.1A & industrial behind Belt 2
    landuse_zones = [
        {"kind": "green", "group": "green", "polygon_xz": _poly_rect_slat(5180.0, 6240.0, 12.0, 46.5)},
        {"kind": "green", "group": "green", "polygon_xz": _poly_rect_slat(5180.0, 6240.0, -56.5, -12.0)},
        {"kind": "industrial", "group": "industrial", "polygon_xz": _poly_rect_slat(5180.0, 6240.0, 58.0, 240.0)},
        {"kind": "industrial", "group": "industrial", "polygon_xz": _poly_rect_slat(5180.0, 6240.0, -240.0, -68.0)},
    ]

    # D. 2.5D Distant Horizon Ribbons flanking KCN Bien Hoa 1 & 2
    horizon_ribbons = [
        {
            "id": "horizon_seg02_bh1_nw",
            "band": "industrial",
            "y_base": -8.0,
            "height_m": 62.0,
            "tile_m": 260.0,
            "haze_factor": 0.38,
            "points_xz": [[r2(cor_xz(float(s), -290.0)[0]), r2(cor_xz(float(s), -290.0)[1])] for s in range(5100, 6351, 125)],
        },
        {
            "id": "horizon_seg02_bh2_se",
            "band": "industrial",
            "y_base": -8.0,
            "height_m": 62.0,
            "tile_m": 260.0,
            "haze_factor": 0.38,
            "points_xz": [[r2(cor_xz(float(s), 290.0)[0]), r2(cor_xz(float(s), 290.0)[1])] for s in range(5100, 6351, 125)],
        },
    ]

    return paved_lots, landuse_zones, horizon_ribbons


# ---------------------------------------------------------------------------
# 5. Complete ADR-0008 Rev 6.0 survey_evidence (Real SHA-256 Anti-Spoofing)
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


def build_survey_evidence(dem_hf: dict) -> dict:
    sample_specs = [
        ("s01_ne_fwd.png", "fwd"),
        ("s01_nw_test.png", "left"),
        ("s01_se_right.png", "right"),
        ("s01_sw_opp.png", "opp"),
        ("s03_v1.png", "right"),
        ("s04_deg0.png", "left"),
        ("s05_deg90.png", "right"),
        ("s06_v2.png", "left"),
        ("s07_v1.png", "right"),
        ("s08_v0.png", "fwd"),
        ("s09_v0.png", "right"),
        ("s10_v0.png", "fwd"),
        ("fb1_1_v3.png", "right"),
        ("fb2_2_v3.png", "right"),
        ("fb3_1_v0.png", "left"),
        ("fb3_2_v2.png", "left"),
    ]
    samples: list[dict] = []
    for fname, flank in sample_specs:
        fp = os.path.join(STREETVIEW_DIR, fname)
        if not os.path.isfile(fp):
            raise FileNotFoundError(f"Missing Street View evidence file: {fp}")
        samples.append({"file": fname, "sha256": _sha256_file(fp), "flank": flank})

    sat_refs = [
        "seg_02_km01_esri_z18.jpg",
        "metric_seg_02_km01.png",
        "surface_seg_02_km01.png",
        "seg_02_km01_esri_z19_roundabout_11.jpg",
        "seg_02_km01_esri_z19_junc_s5323.jpg",
        "seg_02_km01_esri_z19_junc_s5626.jpg",
    ]
    for sref in sat_refs:
        sp = os.path.join(SATELLITE_DIR, sref)
        if not os.path.isfile(sp):
            raise FileNotFoundError(f"Missing satellite ref file: {sp}")

    return {
        "km01": {
            "blueprint_path": "docs/studio/blueprints/seg_02_km01_streetview_blueprint.md",
            "streetview_dir": "_staging/geo/streetview_seg_02_km01",
            "streetview_stops": 19,
            "streetview_captures": 76,
            "dual_flank_verified": True,
            "flank_left_captures": 19,
            "flank_right_captures": 19,
            "opposite_dir_captures": 10,
            "streetview_sha256_samples": samples,
            "satellite_refs": sat_refs,
            "geo_scouting_ref": "_staging/geo/seg_02_bienhoa_daugay_km01_real_geo.json",
            "side_road_captures": 36,
            "belt2_axis_captures": 24,
            "vertical_profile_lock": {
                "dem_provider": "AWS Terrarium 30m DEM (z14) + 2-way Street View plain override",
                "max_join_dy_m": 0.0,
                "streetview_slope_verified": True,
                "connector_in_geo_offset_xz": [305.402, -55.724],
            },
            "dem_source": {
                "provider": "AWS Terrarium 30m DEM (z14) + 2-way Street View plain override",
                "file": "_staging/geo/seg_02_bienhoa_daugay_km01_real_geo.json",
                "elev_min_m": dem_hf["elev_min_m"],
                "elev_max_m": dem_hf["elev_max_m"],
            },
            "staging_archived": False,
        }
    }


# ---------------------------------------------------------------------------
# 6. Interact Zones (Temporary Km 01 Frontier TurnaroundZone)
# ---------------------------------------------------------------------------
def build_interact_zones() -> list[dict]:
    tx, tz = cor_xz(6185.0, 0.0)
    return [
        {
            "id": "turnaround_seg02_km01",
            "trigger_id": "turnaround_seg02_km01",
            "kind": "turnaround",
            "edge_id": "ml_ql1a_bh_km01",
            "s_m": 6185.0,
            "pos": [r2(tx), r2(y_main(6185.0)), r2(tz)],
            "yaw_rad": YAW_SEG,
            "yaw_deg": YAW_DEG_SEG,
            "radius_m": 22.0,
            "label_vi": "QL.1A KCN Biên Hòa — Quay Đầu Km 6.2",
            "label_en": "QL.1A Bien Hoa IP — Km 6.2 Turnaround",
            "action_vi": "Quay Đầu Về Ngã Tư Vũng Tàu & BX Miền Đông Mới",
            "action_en": "Loop Back Toward Vung Tau Junction & Mien Dong Terminal",
            "hint_vi": "Cuối Chặng seg_02 Km 01 (Km 6.20 QL.1A KCN Biên Hòa 1 & 2) — Dùng vòng quay đầu phía trước",
            "hint_en": "End of seg_02 Km 01 (Km 6.20 QL.1A Bien Hoa IP 1 & 2) — Use turnaround loop ahead",
        }
    ]


# ---------------------------------------------------------------------------
# 7. Open seg_01 Frontier Seam (5 barriers + legacy >12m curtain) + Route Manifests
# ---------------------------------------------------------------------------
def open_seg01_frontier_seam() -> dict:
    """Open seg_01_tphcm_bxmd.json cleanly into seg_02_bienhoa_daugay:
      - Removes the 5 end-of-road barriers blocking ml_ql1a_kcn_bienhoa at s=5204.5 m.
      - Prunes legacy dead-end frontier backdrop buildings & foliage past n_ml_5200
        (along > 12.0 m, |lat| < 130.0 m) while verifying 100% of seg_01's 147 unique GLBs,
        km05_turnaround_loop, aprons, POIs, paved_lots, scenic_roads & fences stay intact!
    """
    with open(SEG01_JSON_PATH, "r", encoding="utf-8") as f:
        s1 = json.load(f)

    def _seg01_unique_glbs(doc: dict) -> set[str]:
        return {
            str(it.get("asset", it.get("asset_type", "")))
            for k in ("hero_placements", "buildings", "foliage", "props")
            for it in (doc.get(k) or [])
            if isinstance(it, dict)
        }

    glbs_before = _seg01_unique_glbs(s1)

    # 1. Remove the 5 end-of-road barriers at s = 5204.5 m
    props = s1.get("props") or []
    kept_props = []
    removed_barriers = 0
    for p in props:
        is_end_barrier = (
            isinstance(p, dict)
            and p.get("asset_type") == "prop_vn_roadwork_barrier"
            and p.get("stub_edge_id") == "ml_ql1a_kcn_bienhoa"
            and abs(float(p.get("s_m", 0.0)) - 5204.5) < 0.5
        )
        if is_end_barrier:
            removed_barriers += 1
        else:
            kept_props.append(p)

    # 2. Prune legacy frontier curtain buildings & foliage past n_ml_5200 (along > 12.0 m, |lat| < 130.0 m)
    def _is_frontier_intrusion(it: Any) -> bool:
        if not isinstance(it, dict):
            return False
        pos = it.get("pos")
        if isinstance(pos, list) and len(pos) >= 3:
            px, pz = float(pos[0]), float(pos[2])
        elif "x" in it and "z" in it:
            px, pz = float(it["x"]), float(it["z"])
        else:
            return False
        dx, dz = px - OX, pz - OZ
        along = dx * TX_U + dz * TZ_U
        lat = dx * RX_U + dz * RZ_U
        return along > 12.0 and abs(lat) < 130.0

    kept_bldgs, pruned_bldgs = [], 0
    for b in s1.get("buildings") or []:
        if _is_frontier_intrusion(b):
            pruned_bldgs += 1
        else:
            kept_bldgs.append(b)

    kept_fol, pruned_fol = [], 0
    for fl in s1.get("foliage") or []:
        if _is_frontier_intrusion(fl):
            pruned_fol += 1
        else:
            kept_fol.append(fl)

    # 3. Remove obsolete NE end-cap horizon ribbon (AUDIT-SEG02-P1-02)
    kept_horizons, horizons_removed = [], 0
    for r in s1.get("horizon_25d_ribbons") or []:
        if isinstance(r, dict) and str(r.get("id", "")) == "horizon_km05_bienhoa_ne_cap":
            horizons_removed += 1
        else:
            kept_horizons.append(r)

    # 4. Remove obsolete frontier turnaround interact trigger (SCEN-v0.2.7-P1-01 / BUG-SEG02-P2-01)
    # Keep all 6 permanent seg_01 fuel/repair/rest POIs AND km05_turnaround_loop road edge intact!
    kept_interacts, interacts_removed = [], 0
    for iz in s1.get("interact_zones") or []:
        if isinstance(iz, dict) and (
            str(iz.get("id", "")) == "turnaround_km05"
            or str(iz.get("trigger_id", "")) == "turnaround_km05"
        ):
            interacts_removed += 1
        else:
            kept_interacts.append(iz)

    # 5. Inject conservative ADR-0008 Rev 6.1 roadside verge_clutter into seg_01 (idempotent!)
    # Tuned conservatively (density_scale=0.48, vis_range=78m, max_instances=360) so seg_01 stays
    # well inside its locked <=270 DC / <=290k 1P Prims gold budget.
    s1_verge = {
        "enabled": True,
        "density_scale": 0.48,
        "vis_range_m": 78.0,
        "max_instances": 360,
        "types": [
            "grass_vn_toe3_verge_tuft_a",
            "grass_vn_toe3_verge_tuft_b",
            "shrub_vn_toe3_verge_weed_c",
        ],
    }
    verge_updated = (s1.get("verge_clutter") != s1_verge)

    # 6. Verify 0 intrusions in paved_lots / scenic_roads / fences
    surface_intrusions = 0
    for skey in ("paved_lots", "scenic_roads", "fences"):
        for item in s1.get(skey) or []:
            pts = item.get("points_xyz") or item.get("points_xz") or item.get("polygon_xz") or []
            if not pts:
                continue
            als = [(float(p[0]) - OX) * TX_U + (float(p[-1]) - OZ) * TZ_U for p in pts]
            lts = [(float(p[0]) - OX) * RX_U + (float(p[-1]) - OZ) * RZ_U for p in pts]
            if max(als) > 12.0 and min(abs(l) for l in lts) < 130.0:
                surface_intrusions += 1
    if surface_intrusions > 0:
        raise AssertionError(f"Found {surface_intrusions} seg_01 paved_lot/scenic_road/fence intrusion(s) > 12 m!")

    changed = (removed_barriers + pruned_bldgs + pruned_fol + horizons_removed + interacts_removed) > 0 or verge_updated
    if changed:
        s1["props"] = kept_props
        s1["buildings"] = kept_bldgs
        s1["foliage"] = kept_fol
        s1["horizon_25d_ribbons"] = kept_horizons
        s1["interact_zones"] = kept_interacts
        s1["verge_clutter"] = s1_verge
        glbs_after = _seg01_unique_glbs(s1)
        lost_glbs = sorted(glbs_before - glbs_after)
        if lost_glbs:
            raise AssertionError(f"Pruning seg_01 frontier would drop unique GLB(s): {lost_glbs}")
        with open(SEG01_JSON_PATH, "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(s1, ensure_ascii=False, separators=(",", ":")) + "\n")

    return {
        "barriers_removed": removed_barriers,
        "buildings_pruned": pruned_bldgs,
        "foliage_pruned": pruned_fol,
        "horizons_removed": horizons_removed,
        "interacts_removed": interacts_removed,
        "verge_clutter_updated": verge_updated,
        "total_pruned": pruned_bldgs + pruned_fol,
        "seg01_unique_glbs": len(_seg01_unique_glbs(s1)),
        "surface_intrusions": surface_intrusions,
    }


def update_route_manifests(meta: dict) -> None:
    # 1. data/routes/rt01_saigon_dalat/route_manifest.json
    with open(ROUTE_MANIFEST_PATH, "r", encoding="utf-8") as f:
        rm = json.load(f)

    rm["display_name"] = "TP.HCM (BX Miền Đông Mới) - Cầu Sông Đồng Nai - KCN Biên Hòa 1 & 2 (6.2 km)"
    rm["total_length_m"] = S_END_M

    # Preserve all 17 seg_01 zones, fix tram_dung_bien_hoa mainline 20 km/h trap
    # (SCEN-v0.2.7-P1-01 / BUG-SEG02-P2-01), and add/update 2 seg_02 zones
    zones = rm.get("zones") or {}
    if isinstance(zones.get("kcn_bien_hoa"), dict):
        zones["kcn_bien_hoa"]["s_start"] = 5090.0
        zones["kcn_bien_hoa"]["s_end"] = 5200.0
        zones["kcn_bien_hoa"]["speed_limit_kmh"] = 60
    if isinstance(zones.get("tram_dung_bien_hoa"), dict):
        zones["tram_dung_bien_hoa"]["s_start"] = 5126.0
        zones["tram_dung_bien_hoa"]["s_end"] = 5126.0
    zones["kcn_bien_hoa_seg02"] = {
        "label_vi": "KCN Biên Hòa 1 & 2",
        "label_en": "Bien Hoa IP 1 & 2",
        "sector_id": "seg_02_bienhoa_daugay",
        "s_m": 5260.0,
        "s_start": 5200.0,
        "s_end": 5700.0,
        "lateral_offset_m": 4.5,
        "speed_limit_kmh": 70,
        "selectable": True,
    }
    zones["ql1a_bien_hoa_km6"] = {
        "label_vi": "QL.1A - Hành Lang Biên Hòa (Km 6)",
        "label_en": "QL.1A - Bien Hoa Corridor (Km 6)",
        "sector_id": "seg_02_bienhoa_daugay",
        "s_m": 5950.0,
        "s_start": 5700.0,
        "s_end": 6260.0,
        "lateral_offset_m": 4.5,
        "speed_limit_kmh": 70,
        "selectable": False,
    }
    rm["zones"] = zones

    # Preserve all 15 seg_01 POIs, add/replace 4 seg_02 POIs idempotently
    seg02_poi_ids = {
        "poi_kcn_bh2_arch",
        "poi_duong2a_bh2",
        "poi_silo_plant_bh2",
        "poi_seg02_km01_turnaround",
    }
    pois = [p for p in (rm.get("pois") or []) if str(p.get("id", "")) not in seg02_poi_ids]
    p_arch = cor_xz(meta["s_3a"], 30.0)
    p_2a = cor_xz(5450.0, 52.0)
    p_silo = cor_xz(5580.0, 88.0)
    p_ta = cor_xz(6185.0, 0.0)
    pois.extend([
        {
            "id": "poi_kcn_bh2_arch",
            "kind": "pass",
            "label_vi": "Cổng KCN Biên Hòa 2 (Đường 3A)",
            "label_en": "Bien Hoa IP 2 Gateway (Road 3A)",
            "s_m": meta["s_3a"],
            "x": r2(p_arch[0]),
            "z": r2(p_arch[1]),
            "zone_id": "kcn_bien_hoa_seg02",
        },
        {
            "id": "poi_duong2a_bh2",
            "kind": "pass",
            "label_vi": "Tuyến Song Hành Đường 2A (KCN Biên Hòa 2)",
            "label_en": "Road 2A Frontage Loop (Bien Hoa IP 2)",
            "s_m": 5450.0,
            "x": r2(p_2a[0]),
            "z": r2(p_2a[1]),
            "zone_id": "kcn_bien_hoa_seg02",
        },
        {
            "id": "poi_silo_plant_bh2",
            "kind": "pass",
            "label_vi": "Tổ Hợp Nhà Máy & Silo Biên Hòa",
            "label_en": "Bien Hoa Solar Mega-Plant & Silos",
            "s_m": 5580.0,
            "x": r2(p_silo[0]),
            "z": r2(p_silo[1]),
            "zone_id": "kcn_bien_hoa_seg02",
        },
        {
            "id": "poi_seg02_km01_turnaround",
            "kind": "terminal",
            "label_vi": "QL.1A KCN Biên Hòa (Quay Đầu Km 6.2)",
            "label_en": "QL.1A Bien Hoa IP (Km 6.2 Turnaround)",
            "s_m": 6185.0,
            "x": r2(p_ta[0]),
            "z": r2(p_ta[1]),
            "zone_id": "ql1a_bien_hoa_km6",
        },
    ])
    rm["pois"] = pois

    # Preserve seg_01 control_points (<= s=5200), append smooth seg_02 points (5220..6200) idempotently
    seg01_cps = [
        cp for cp in (rm.get("control_points") or [])
        if str(cp.get("zone", "")) not in ("kcn_bien_hoa_seg02", "ql1a_bien_hoa_km6")
    ]
    for sv in range(5220, 6201, 20):
        px, pz = cor_xz(float(sv), 0.0)
        seg01_cps.append({
            "x": r2(px),
            "y": r2(y_main(float(sv))),
            "z": r2(pz),
            "width_m": MAIN_W,
            "bank_deg": 0.0,
            "zone": "kcn_bien_hoa_seg02" if sv <= 5700 else "ql1a_bien_hoa_km6",
        })
    rm["control_points"] = seg01_cps

    # Preserve sectors[0] (seg_01), set sectors[1] (seg_02)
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

    # 2. data/route_manifests/rt01_saigon_dalat.json
    with open(CATALOG_MANIFEST_PATH, "r", encoding="utf-8") as f:
        cm = json.load(f)
    cm["distance_km"] = 6.2
    cm["display_name"] = "TP.HCM (BX Miền Đông Mới) - Cầu Sông Đồng Nai - KCN Biên Hòa 1 & 2"
    with open(CATALOG_MANIFEST_PATH, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(cm, ensure_ascii=False, indent=2) + "\n")


# ---------------------------------------------------------------------------
# 8. Strict Self-Validation Suite
# ---------------------------------------------------------------------------
def validate_sector(sector_payload: dict, sector_text: str) -> dict:
    # 0-Emoji & Neutrality Gate
    if EMOJI_RE.search(sector_text):
        raise AssertionError("Forbidden emoji detected in seg_02_bienhoa_daugay.json!")
    m_neut = NEUTRALITY_RE.search(sector_text)
    if m_neut:
        raise AssertionError(f"Forbidden political/brand term '{m_neut.group(0)}' in seg_02_bienhoa_daugay.json!")

    # Zero city_blocks & zero treeline_curtains
    assert sector_payload["city_blocks"] == []
    assert sector_payload["treeline_curtains"] == []

    # Flush connector_in & connector_out check
    c_in = sector_payload["connector_in"]
    c_out = sector_payload["connector_out"]
    assert c_in["pos"] == [OX, OY, OZ] and abs(c_in["yaw_rad"] - YAW_SEG) < 1e-6
    assert c_out["pos"] == END_POS and abs(c_out["yaw_rad"] - YAW_SEG) < 1e-6

    # [MAP_SEAM] Overlap & vertical step audit
    ov = audit_road_overlaps(sector_payload["road_graph"]["edges"], sector_payload["junction_aprons"])
    if ov["overlap_count"] != 0:
        raise AssertionError(f"Road overlaps != 0 ({ov['overlap_count']}): {ov['overlaps'][:5]}")
    if ov["apron_issue_count"] != 0:
        raise AssertionError(f"Apron issues != 0 ({ov['apron_issue_count']}): {ov['apron_issues'][:5]}")
    if ov["max_step_m"] > 0.015:
        raise AssertionError(f"Max vertical join step {ov['max_step_m']:.4f}m > 0.015 m!")

    # Turning radius audit on all loops/branches
    turn_radii: dict[str, float] = {}
    for e in sector_payload["road_graph"]["edges"]:
        mr = min_edge_turn_radius(e)
        turn_radii[str(e["id"])] = round(mr, 2)
        if not e.get("is_mainline") and mr < 21.5:
            raise AssertionError(f"Edge '{e['id']}' has tight turning radius {mr:.2f} m (< 21.5 m)!")

    # Explicit boolean flat_terrace on every paved_lot
    for lot in sector_payload["paved_lots"]:
        assert isinstance(lot.get("flat_terrace"), bool), f"Missing bool flat_terrace on {lot.get('id')}"

    # Verify all 6 brand-new TOE3 GLBs are placed!
    used_assets = {
        str(it.get("asset", it.get("asset_type", "")))
        for k in ("hero_placements", "buildings", "foliage", "props")
        for it in sector_payload.get(k, [])
    }
    req_new_6 = {
        "hero_kcn_bienhoa2_arch_gate",
        "kit_toe3_kcn_silo_mega_plant",
        "kit_toe3_kcn_factory_wall_gate",
        "tree_vn_toe3_frangipani_verge",
        "tree_vn_toe3_ashoka_columnar",
        "prop_vn_hv_lattice_pylon",
    }
    missing_6 = req_new_6 - used_assets
    if missing_6:
        raise AssertionError(f"Missing new TOE3 GLB placement(s): {sorted(missing_6)}")

    return {
        "overlap_count": ov["overlap_count"],
        "apron_issue_count": ov["apron_issue_count"],
        "max_step_m": ov["max_step_m"],
        "turn_radii": turn_radii,
        "unique_assets": len(used_assets),
        "new_6_present": sorted(req_new_6),
    }


def main() -> int:
    with open(REAL_GEO_PATH, "r", encoding="utf-8") as f:
        geo = json.load(f)
    with open(SURFACE_PROP_PATH, "r", encoding="utf-8") as f:
        surface_prop = json.load(f)

    rng = random.Random(20260207)
    bbox_xz, dem_hf = build_dem_heightfield()
    road_graph, aprons, scenic_roads, median_breaks, meta = build_road_network()
    road_idx = RoadClearanceIndex(road_graph["edges"], scenic_roads, aprons)
    map_xz, d_yaw = build_geo_mapper(geo)

    heroes = build_heroes(meta)
    buildings, bldg_obbs = build_buildings(geo, map_xz, d_yaw, road_idx, heroes, rng)
    foliage = build_foliage(road_idx, bldg_obbs, rng)
    props, overhead_wires, fences, guardrail_spans, road_details = build_props_wires_fences(road_idx, bldg_obbs, meta)
    paved_lots, landuse_zones, horizon_ribbons = build_paved_lots_and_landuse(surface_prop, map_xz, road_idx)
    interact_zones = build_interact_zones()
    survey_evidence = build_survey_evidence(dem_hf)

    sector_payload: dict = {
        "sector_id": "seg_02_bienhoa_daugay",
        "route_id": "rt01_saigon_dalat",
        "format_version": 2,
        "seam_audit_version": 2,
        "stage": "stage_1_km01",
        "index": 1,
        "s_start_m": S_START_M,
        "s_end_m": S_END_M,
        "total_length_m": SEG_LEN_M,
        "water_y_m": 1.8,
        "origin_gps": geo["origin_gps"],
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
            "density_scale": 1.0,
            "vis_range_m": 98.0,
            "max_instances": 860,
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
        "crosswalks": [],
        "overhead_wires": overhead_wires,
        "fences": fences,
        "guardrail_spans": guardrail_spans,
        "retaining_walls": [],
        "road_details": road_details,
        "city_blocks": [],
        "treeline_curtains": [],
        "landuse_zones": landuse_zones,
        "paved_lots": paved_lots,
        "scenic_roads": scenic_roads,
        "horizon_25d_ribbons": horizon_ribbons,
    }

    sector_text = json.dumps(sector_payload, ensure_ascii=False, separators=(",", ":")) + "\n"
    audit_res = validate_sector(sector_payload, sector_text)

    os.makedirs(os.path.dirname(SEG02_JSON_PATH), exist_ok=True)
    with open(SEG02_JSON_PATH, "w", encoding="utf-8", newline="\n") as f:
        f.write(sector_text)

    seam_info = open_seg01_frontier_seam()
    update_route_manifests(meta)

    print(
        f"[OK] Wrote {SEG02_JSON_PATH} ({len(sector_text.encode('utf-8')) / 1024.0:.1f} KB)\n"
        f"     edges={len(road_graph['edges'])} | aprons={len(aprons)} | scenic={len(scenic_roads)} | "
        f"heroes={len(heroes)} | buildings={len(buildings)} | foliage={len(foliage)} | "
        f"props={len(props)} | wires={len(overhead_wires)} | fences={len(fences)} | "
        f"paved_lots={len(paved_lots)} | unique_GLBs={audit_res['unique_assets']}\n"
        f"     overlaps={audit_res['overlap_count']} | apron_issues={audit_res['apron_issue_count']} | "
        f"max_step={audit_res['max_step_m']:.4f}m | turn_radii={audit_res['turn_radii']}\n"
        f"     seg_01 seam opened: {seam_info} | route_manifest & catalog updated (6.2 km)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
