"""Shared v0.2.2 geometry, terrain-sculpt mirror, SAT overlap & validation utilities."""

from __future__ import annotations

import math
import os
from typing import Any

# 14 NEW v0.2.2 Realism Overhaul GLBs (8 urban life + 6 living port & under-bridge; all minY = +0.000, front faces +Z)
V022_ASSET_PATHS: dict[str, str] = {
    "kit_vn_alley_shophouse_row_a": "res://assets/world_vn/buildings/kit_vn_alley_shophouse_row_a.glb",
    "kit_vn_alley_shophouse_row_b": "res://assets/world_vn/buildings/kit_vn_alley_shophouse_row_b.glb",
    "kit_vn_belt2_neighborhood_block": "res://assets/world_vn/buildings/kit_vn_belt2_neighborhood_block.glb",
    "prop_vn_motorbike_row": "res://assets/world_vn/props/prop_vn_motorbike_row.glb",
    "prop_vn_sidewalk_cafe_set": "res://assets/world_vn/props/prop_vn_sidewalk_cafe_set.glb",
    "prop_vn_tree_planter_curb": "res://assets/world_vn/props/prop_vn_tree_planter_curb.glb",
    "prop_vn_utility_cabinet": "res://assets/world_vn/props/prop_vn_utility_cabinet.glb",
    "prop_vn_parking_car_sedan": "res://assets/world_vn/props/prop_vn_parking_car_sedan.glb",
    # 6 NEW Living Port & Under-Bridge GLBs (Stage 3+ 100% Brand-Free & Political-Free)
    "kit_vn_port_container_canyon_5h": "res://assets/world_vn/buildings/kit_vn_port_container_canyon_5h.glb",
    "kit_vn_port_weighbridge_booth": "res://assets/world_vn/buildings/kit_vn_port_weighbridge_booth.glb",
    "prop_vn_port_quay_bollard_fender": "res://assets/world_vn/props/prop_vn_port_quay_bollard_fender.glb",
    "prop_vn_port_cargo_stack": "res://assets/world_vn/props/prop_vn_port_cargo_stack.glb",
    "prop_vn_port_trailer_convoy": "res://assets/world_vn/props/prop_vn_port_trailer_convoy.glb",
    "prop_vn_underbridge_clearance_sign": "res://assets/world_vn/props/prop_vn_underbridge_clearance_sign.glb",
}

V022_FOOTPRINTS_XZ: dict[str, tuple[float, float]] = {
    "kit_vn_alley_shophouse_row_a": (26.00, 11.50),
    "kit_vn_alley_shophouse_row_b": (26.00, 11.50),
    "kit_vn_belt2_neighborhood_block": (32.00, 18.00),
    "prop_vn_motorbike_row": (3.74, 1.68),
    "prop_vn_sidewalk_cafe_set": (2.86, 2.48),
    "prop_vn_tree_planter_curb": (1.80, 1.80),
    "prop_vn_utility_cabinet": (2.00, 1.00),
    "prop_vn_parking_car_sedan": (2.08, 4.60),
    "kit_vn_port_container_canyon_5h": (28.00, 14.00),
    "kit_vn_port_weighbridge_booth": (16.00, 6.20),
    "prop_vn_port_quay_bollard_fender": (18.00, 1.60),
    "prop_vn_port_cargo_stack": (8.20, 5.80),
    "prop_vn_port_trailer_convoy": (2.79, 28.50),
    "prop_vn_underbridge_clearance_sign": (11.60, 1.00),
}

# Mirror of SectorAssetCatalog.HERO_PAD_RULES for sculpted terrain matching
HERO_PAD_RULES: tuple[tuple[str, float], ...] = (
    ("tram_xang_bienhoa_dong", 20.0),
    ("tram_dung_bienhoa", 22.0),
    ("vungtau_roundabout_park", 19.0),
    ("bienhoa_wave_glass_tower", 24.0),
    ("bienhoa_plaza_wing", 28.0),
    ("vungtau_office_tower_nw", 18.0),
    ("eastbank_port_colonnade", 18.0),
    ("westbank_twin_towers", 26.0),
    ("tram_xang_nam_dong", 42.0),
    ("port_gate_tan_phuc", 34.0),
    ("tan_van_terracotta_villa", 30.0),
    ("port_admin_hiproof", 28.0),
    ("port_warehouse_dock", 44.0),
    ("tram_xang_hiep_phu", 42.0),
    ("tram_xang_binh_an", 32.0),
    ("gara_binh_an", 34.0),
    ("den_hung_gate", 38.0),
    ("nha_may_ngk_saigon", 48.0),
    ("kcn_factory_blue_white", 44.0),
    ("dai_ly_xe_tai_dongnam", 32.0),
    ("tong_kho_dai_an", 30.0),
    ("bxmd_moi_terminal", 88.0),
    ("metro_suoi_tien", 48.0),
    ("ung_buou", 36.0),
    ("hospital", 36.0),
    ("showroom", 20.0),
    ("gas_station", 28.0),
    ("repair_garage", 24.0),
    ("bxmd_gate", 18.0),
)


def r2(v: float) -> float:
    return round(float(v), 2)


def r4(v: float) -> float:
    return round(float(v), 4)


def clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else (hi if v > hi else v)


def smoothstep_range(e0: float, e1: float, x: float) -> float:
    t = clamp((x - e0) / max(e1 - e0, 1e-6), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def wrap_pi(rad: float) -> float:
    return math.atan2(math.sin(rad), math.cos(rad))


def normalize2(x: float, z: float) -> tuple[float, float]:
    length = math.hypot(x, z)
    if length < 1e-9:
        return (0.0, -1.0)
    return (x / length, z / length)


def right_from_fwd(tx: float, tz: float) -> tuple[float, float]:
    return (-tz, tx)


def yaw_facing_dir(dx: float, dz: float) -> float:
    nx, nz = normalize2(dx, dz)
    return wrap_pi(math.atan2(nx, nz))


def dist_point_to_seg_xz(px: float, pz: float, ax: float, az: float, bx: float, bz: float) -> float:
    abx, abz = bx - ax, bz - az
    l2 = abx * abx + abz * abz
    if l2 < 1e-9:
        return math.hypot(px - ax, pz - az)
    t = clamp(((px - ax) * abx + (pz - az) * abz) / l2, 0.0, 1.0)
    return math.hypot(px - (ax + abx * t), pz - (az + abz * t))


def point_in_poly_xz(px: float, pz: float, poly: list[list[float]] | list[tuple[float, float]]) -> bool:
    inside = False
    n = len(poly)
    if n < 3:
        return False
    j = n - 1
    for i in range(n):
        xi, zi = float(poly[i][0]), float(poly[i][1])
        xj, zj = float(poly[j][0]), float(poly[j][1])
        if ((zi > pz) != (zj > pz)) and (px < (xj - xi) * (pz - zi) / ((zj - zi) + 1e-12) + xi):
            inside = not inside
        j = i
    return inside


def poly_signed_area2(poly: list[list[float]]) -> float:
    s = 0.0
    n = len(poly)
    for i in range(n):
        ax, az = float(poly[i][0]), float(poly[i][1])
        bx, bz = float(poly[(i + 1) % n][0]), float(poly[(i + 1) % n][1])
        s += ax * bz - bx * az
    return s


def ensure_ccw_poly(poly: list[list[float]]) -> list[list[float]]:
    if poly_signed_area2(poly) < 0.0:
        return list(reversed(poly))
    return poly


def rect_slat_poly(cor: Any, s0: float, s1: float, lat0: float, lat1: float, step_s: float = 20.0) -> list[list[float]]:
    """Create a clean CCW polygon in corridor (s, lat) coordinates."""
    s_lo, s_hi = min(s0, s1), max(s0, s1)
    l_lo, l_hi = min(lat0, lat1), max(lat0, lat1)
    n_sub = max(1, int(math.ceil((s_hi - s_lo) / max(step_s, 5.0))))
    pts: list[list[float]] = []
    for k in range(n_sub + 1):
        sk = s_lo + (s_hi - s_lo) * (k / float(n_sub))
        x, z = cor.xz(sk, l_lo)
        pts.append([r2(x), r2(z)])
    for k in range(n_sub, -1, -1):
        sk = s_lo + (s_hi - s_lo) * (k / float(n_sub))
        x, z = cor.xz(sk, l_hi)
        pts.append([r2(x), r2(z)])
    return ensure_ccw_poly(pts)


def quad_from_local_frame(
    ox: float,
    oz: float,
    tx: float,
    tz: float,
    d0: float,
    d1: float,
    lat0: float,
    lat1: float,
) -> list[list[float]]:
    """Create a clean CCW rectangular polygon in an arbitrary local (fwd, right) frame."""
    rx, rz = right_from_fwd(tx, tz)
    corners = [
        (d0, lat0),
        (d1, lat0),
        (d1, lat1),
        (d0, lat1),
    ]
    pts = [[r2(ox + tx * dd + rx * ll), r2(oz + tz * dd + rz * ll)] for dd, ll in corners]
    return ensure_ccw_poly(pts)


class SculptedGroundSampler:
    """Python replica of DemTerrainMesher.gd (hero pads + non-bridge road clamp + shoulder apron estimate)."""

    def __init__(self, dem: Any, heroes: list[dict], edges: list[dict], sample_catmull_fn: Any) -> None:
        self.dem = dem
        self.hero_pads: list[tuple[float, float, float, float]] = []
        for h in heroes:
            kind = str(h.get("asset_type", h.get("asset", h.get("id", "")))).lower()
            def_rad = 0.0
            for sub, rad in HERO_PAD_RULES:
                if sub in kind:
                    def_rad = rad
                    break
            rad = float(h["pad_radius_m"]) if "pad_radius_m" in h else def_rad
            if rad <= 1.0:
                continue
            pos = h.get("pos")
            if isinstance(pos, list) and len(pos) >= 3:
                self.hero_pads.append((float(pos[0]), float(pos[2]), float(pos[1]) - 0.14, rad))

        # Dense 3D sample of non-bridge edges in Km 01 region (s <= 1,250 m) for fast accurate road clamping
        self.road_samples: list[tuple[float, float, float, float, bool]] = []
        for e in edges:
            if bool(e.get("bridge", False)):
                continue
            cps = e["control_points"]
            if len(cps) < 2:
                continue
            hw = float(e["width_m"]) * 0.5
            is_gravel = str(e.get("outer_shoulder", "brick")).lower() == "gravel"
            for i in range(len(cps) - 1):
                ax, ay, az = float(cps[i][0]), float(cps[i][1]), float(cps[i][2])
                bx, by, bz = float(cps[i + 1][0]), float(cps[i + 1][1]), float(cps[i + 1][2])
                seg_l = math.hypot(bx - ax, bz - az)
                n_s = max(1, int(math.ceil(seg_l / 6.0)))
                for k in range(n_s + (1 if i == len(cps) - 2 else 0)):
                    u = k / float(n_s)
                    px = ax + (bx - ax) * u
                    py = ay + (by - ay) * u
                    pz = az + (bz - az) * u
                    if px < 1150.0 and pz > -1400.0:
                        self.road_samples.append((px, pz, py, hw, is_gravel))

        self._cell = 48.0
        self._grid: dict[tuple[int, int], list[int]] = {}
        for idx, (px, pz, _, _, _) in enumerate(self.road_samples):
            key = (int(math.floor(px / self._cell)), int(math.floor(pz / self._cell)))
            self._grid.setdefault(key, []).append(idx)

    def sample_ground_y(self, x: float, z: float) -> float:
        """Match DemTerrainMesher.sample_ground_y(x, z) closely."""
        y = float(self.dem.sample(x, z))
        # 1. Hero pad flattening
        for hx, hz, py, rad in self.hero_pads:
            d = math.hypot(x - hx, z - hz)
            if d <= rad:
                y = py
            elif d <= rad + 22.0:
                y = py + (y - py) * smoothstep_range(rad, rad + 22.0, d)
        # 2. Non-bridge road clamp (hw + 8.0 m clamp, 22.0 m taper)
        cx, cz = int(math.floor(x / self._cell)), int(math.floor(z / self._cell))
        out_y = y
        for dz in (-1, 0, 1):
            for dx in (-1, 0, 1):
                for idx in self._grid.get((cx + dx, cz + dz), ()):
                    rx, rz, ry, hw, _ = self.road_samples[idx]
                    cr = hw + 8.0
                    max_r = cr + 22.0
                    d2 = (x - rx) * (x - rx) + (z - rz) * (z - rz)
                    if d2 > max_r * max_r:
                        continue
                    dm = math.sqrt(d2)
                    low_y = min(y, ry - 0.24)
                    if dm <= cr:
                        out_y = min(out_y, low_y)
                    else:
                        out_y = min(out_y, low_y + (y - low_y) * smoothstep_range(cr, max_r, dm))
        return out_y

    def sample_max_rendered_terrain_y(self, x: float, z: float) -> float:
        """Upper bound of DemNearTerrain (including road shoulder apron) so paved_lots never suffer grass bleed."""
        gy = self.sample_ground_y(x, z)
        # Also estimate shoulder apron envelope (0..18 m outside sidewalk hw+3.38)
        cx, cz = int(math.floor(x / self._cell)), int(math.floor(z / self._cell))
        best_apron_y = gy
        for dz in (-1, 0, 1):
            for dx in (-1, 0, 1):
                for idx in self._grid.get((cx + dx, cz + dz), ()):
                    rx, rz, ry, hw, is_gravel = self.road_samples[idx]
                    d = math.hypot(x - rx, z - rz)
                    dout = d - (hw + 3.38)
                    if 0.0 <= dout <= 18.0:
                        ep_y = ry + (-0.09 if is_gravel else 0.11)
                        t = smoothstep_range(0.0, 18.0, dout)
                        ay = ep_y * (1.0 - t) + gy * t
                        if ay > best_apron_y:
                            best_apron_y = ay
        return max(gy, best_apron_y)


class ScenicRoadClearanceIndex:
    """2D clearance index over visual-only scenic_roads so new buildings/trees/props never clip scenic streets."""

    def __init__(self, scenic_roads: list[dict]) -> None:
        self.items: list[tuple[str, float, list[tuple[float, float]], float, float, float, float]] = []
        for sr in scenic_roads:
            raw_pts = sr.get("points_xyz", sr.get("points_xz", []))
            pts: list[tuple[float, float]] = []
            for p in raw_pts:
                if len(p) >= 3:
                    pts.append((float(p[0]), float(p[2])))
                elif len(p) >= 2:
                    pts.append((float(p[0]), float(p[1])))
            if len(pts) < 2:
                continue
            hw = float(sr.get("width_m", 8.0)) * 0.5
            extra = (0.26 if sr.get("curbs", True) else 0.0) + (2.20 if sr.get("sidewalks", True) else 0.0)
            xs = [p[0] for p in pts]
            zs = [p[1] for p in pts]
            self.items.append((
                str(sr.get("id", "scenic")),
                hw + extra,
                pts,
                min(xs), max(xs), min(zs), max(zs),
            ))

    def min_clearance(self, px: float, pz: float) -> tuple[float, str]:
        best_c = 1e18
        hit = ""
        for sid, total_hw, pts, x0, x1, z0, z1 in self.items:
            dx = (x0 - px) if px < x0 else ((px - x1) if px > x1 else 0.0)
            dz = (z0 - pz) if pz < z0 else ((pz - z1) if pz > z1 else 0.0)
            if math.hypot(dx, dz) - total_hw >= best_c:
                continue
            for i in range(len(pts) - 1):
                d = dist_point_to_seg_xz(px, pz, pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1])
                c = d - total_hw
                if c < best_c:
                    best_c = c
                    hit = sid
        return best_c, hit


def sample_polygon_points(poly: list[list[float]], edge_step: float = 3.0, grid_step: float = 5.0) -> list[tuple[float, float]]:
    """Return perimeter + interior sample points of a polygon for exact clearance & terrain verification."""
    pts: list[tuple[float, float]] = []
    n = len(poly)
    xs = [float(p[0]) for p in poly]
    zs = [float(p[1]) for p in poly]
    for i in range(n):
        ax, az = float(poly[i][0]), float(poly[i][1])
        bx, bz = float(poly[(i + 1) % n][0]), float(poly[(i + 1) % n][1])
        seg_l = math.hypot(bx - ax, bz - az)
        ns = max(1, int(math.ceil(seg_l / max(edge_step, 1.0))))
        for k in range(ns):
            u = k / float(ns)
            pts.append((ax + (bx - ax) * u, az + (bz - az) * u))
    x0, x1 = min(xs), max(xs)
    z0, z1 = min(zs), max(zs)
    nx = max(1, int(math.ceil((x1 - x0) / max(grid_step, 2.0))))
    nz = max(1, int(math.ceil((z1 - z0) / max(grid_step, 2.0))))
    for iz in range(nz + 1):
        pz = z0 + (z1 - z0) * (iz / float(nz))
        for ix in range(nx + 1):
            px = x0 + (x1 - x0) * (ix / float(nx))
            if point_in_poly_xz(px, pz, poly):
                pts.append((px, pz))
    return pts


class ExactRoadStripIndex:
    """Exact oriented rectangular carriageway clearance index over all drivable road edges.

    Unlike capsule distance (which adds +half_w circularly past edge start/end caps), this
    measures exact signed distance to each drivable asphalt strip quad so forecourts butt-joined
    cleanly outside road start/end caps (e.g. BXMD SW bus yard @ s=59.2 before bxmd_moi_apron
    @ s=60.0) are audited with millimeter accuracy against true drivable asphalt.
    """

    def __init__(self, edges: list[dict], sample_catmull_fn: Any) -> None:
        self.strips: list[tuple[str, float, list[tuple[float, float]], float, float, float, float]] = []
        for e in edges:
            pts = sample_catmull_fn(e["control_points"], substeps=6)
            hw = float(e["width_m"]) * 0.5
            xs = [p[0] for p in pts]
            zs = [p[1] for p in pts]
            self.strips.append((e["id"], hw, pts, min(xs) - hw, max(xs) + hw, min(zs) - hw, max(zs) + hw))

    def min_clearance(self, px: float, pz: float) -> tuple[float, str]:
        best_c = 1e18
        hit_id = ""
        for eid, hw, pts, x0, x1, z0, z1 in self.strips:
            dx_bb = (x0 - px) if px < x0 else ((px - x1) if px > x1 else 0.0)
            dz_bb = (z0 - pz) if pz < z0 else ((pz - z1) if pz > z1 else 0.0)
            if math.hypot(dx_bb, dz_bb) >= best_c:
                continue
            for i in range(len(pts) - 1):
                ax, az = pts[i]
                bx, bz = pts[i + 1]
                vx, vz = bx - ax, bz - az
                seg_l = math.hypot(vx, vz)
                if seg_l < 1e-6:
                    continue
                tx, tz = vx / seg_l, vz / seg_l
                rx, rz = -tz, tx
                rel_x, rel_z = px - ax, pz - az
                along = rel_x * tx + rel_z * tz
                perp = abs(rel_x * rx + rel_z * rz)
                if 0.0 <= along <= seg_l:
                    c = perp - hw
                else:
                    d_along = (-along) if along < 0.0 else (along - seg_l)
                    d_perp = max(0.0, perp - hw)
                    c = math.hypot(d_along, d_perp)
                if c < best_c:
                    best_c = c
                    hit_id = eid
        return best_c, hit_id


def poly_min_road_clearance(poly: list[list[float]], road_strip_idx: ExactRoadStripIndex) -> tuple[float, str]:
    best_c = 1e18
    hit_e = ""
    for px, pz in sample_polygon_points(poly, edge_step=3.5, grid_step=6.0):
        c, eid = road_strip_idx.min_clearance(px, pz)
        if c < best_c:
            best_c = c
            hit_e = eid
    return best_c, hit_e


def validate_v022_extensions(
    repo_root: str,
    edge_idx: Any,
    road_strip_idx: ExactRoadStripIndex,
    sector: dict,
    all_asset_paths: dict[str, str],
    all_footprints: dict[str, tuple[float, float]],
    obb_corners_fn: Any,
    obb_overlap_fn: Any,
    hero_world_obb_fn: Any,
) -> dict:
    """Enforce strict v0.2.2 validation gates across all 141 GLBs, paved_lots, scenic_roads & horizon ribbons."""
    # 1. All 8 new v0.2.2 GLBs exist on disk AND are used in sector JSON (141/141 total)
    used_assets: set[str] = set()
    for arr_key in ("hero_placements", "buildings", "foliage", "props"):
        for item in sector.get(arr_key, []):
            used_assets.add(str(item["asset"]))

    missing_new = sorted((set(V022_ASSET_PATHS.keys()) & set(all_asset_paths.keys())) - used_assets)
    if missing_new:
        raise AssertionError(f"Missing required v0.2.2 GLB asset(s) in sector JSON: {missing_new}")
    missing_all = sorted(set(all_asset_paths.keys()) - used_assets)
    if missing_all:
        raise AssertionError(f"Missing cumulative GLB asset(s) ({len(missing_all)}): {missing_all}")
    for key, rpath in V022_ASSET_PATHS.items():
        abs_p = os.path.join(repo_root, *rpath.replace("res://", "").split("/"))
        if not os.path.isfile(abs_p):
            raise AssertionError(f"v0.2.2 GLB missing on disk: {rpath}")

    # 2. Verify EVERY paved_lot has ZERO overlap with drivable road carriageways (>= 0.20 m clearance!)
    paved_lots = sector.get("paved_lots", [])
    if len(paved_lots) < 12:
        raise AssertionError(f"Expected >= 12 Km 01 paved_lots, got {len(paved_lots)}")
    min_lot_clear = 1e9
    for idx_l, lot in enumerate(paved_lots):
        poly = lot.get("points_xz", [])
        if len(poly) < 3:
            raise AssertionError(f"paved_lot #{idx_l} ({lot.get('id')}) has < 3 vertices")
        c_lot, hit_e = poly_min_road_clearance(poly, road_strip_idx)
        if c_lot < min_lot_clear:
            min_lot_clear = c_lot
        if c_lot < 0.20:
            raise AssertionError(
                f"paved_lot #{idx_l} ({lot.get('id')}) encroaches drivable road '{hit_e}': clear={c_lot:.2f}m (< 0.20m)"
            )

    # 3. Verify scenic_roads present and valid
    scenic_roads = sector.get("scenic_roads", [])
    if len(scenic_roads) < 12:
        raise AssertionError(f"Expected >= 12 Km 01 scenic_roads, got {len(scenic_roads)}")
    for sr in scenic_roads:
        pts = sr.get("points_xyz", [])
        if len(pts) < 2:
            raise AssertionError(f"scenic_road '{sr.get('id')}' has < 2 points")

    # 4. Verify horizon_25d_ribbons present
    ribbons = sector.get("horizon_25d_ribbons", [])
    if len(ribbons) < 2:
        raise AssertionError(f"Expected >= 2 horizon_25d_ribbons, got {len(ribbons)}")

    # 5. Full 2D SAT Zero-Overlap + Road Clearance across ALL buildings (old + new) & v0.2.2 micro-props!
    skip_heroes = {
        "hero_gantry_qcvn_km01",
        "hero_tan_van_overpass_gantry",
        "hero_bridge_entry_gantry",
        "hero_vungtau_qcvn_gantry",
        "hero_metro_viaduct_span",
    }
    hero_obbs = [
        (*hero_world_obb_fn(h, extra_pad=0.0), h["id"])
        for h in sector["hero_placements"]
        if h["asset"] not in skip_heroes
    ]
    b_obbs: list[tuple[float, float, float, float, float, str]] = []
    for idx_b, b in enumerate(sector["buildings"]):
        bw, bd = all_footprints[b["asset"]]
        sc_xz = float(b["scale"][0])
        ew, ed = bw * sc_xz, bd * sc_xz
        yw = float(b["yaw_rad"])
        bx, _, bz = b["pos"]
        cur = (bx, bz, ew, ed, yw)
        for ph in hero_obbs:
            if obb_overlap_fn(cur, ph[:5], pad=0.0):
                raise AssertionError(f"Building #{idx_b} ({b['asset']} @ s={b['s_m']}) overlaps hero {ph[5]}")
        for j, pb in enumerate(b_obbs):
            if obb_overlap_fn(cur, pb[:5], pad=0.0):
                raise AssertionError(f"Building overlap #{idx_b} ({b['asset']}) vs #{j} ({pb[5]})")
        b_obbs.append((bx, bz, ew, ed, yw, b["asset"]))
        min_req = 1.5 if b["asset"] in V022_ASSET_PATHS else 2.2
        for px, pz in obb_corners_fn(*cur):
            ec, hit_e = edge_idx.min_clearance(px, pz)
            if ec < min_req:
                raise AssertionError(
                    f"Building #{idx_b} ({b['asset']} @ s={b['s_m']}) encroaches '{hit_e}': {ec:.2f}m (< {min_req}m)"
                )

    v022_prop_counts: dict[str, int] = {k: 0 for k in V022_ASSET_PATHS if k.startswith("prop_")}
    v022_bldg_counts: dict[str, int] = {k: 0 for k in V022_ASSET_PATHS if k.startswith("kit_")}
    for b in sector["buildings"]:
        if b["asset"] in v022_bldg_counts:
            v022_bldg_counts[b["asset"]] += 1

    sedan_obbs: list[tuple[float, float, float, float, float]] = []
    for p in sector["props"]:
        pa = p["asset"]
        if pa in v022_prop_counts:
            v022_prop_counts[pa] += 1
            pw, pd = V022_FOOTPRINTS_XZ[pa]
            px0, _, pz0 = p["pos"]
            yw = float(p["yaw_rad"])
            pobb = (px0, pz0, pw, pd, yw)
            # Check center & corners >= 1.8 m clear of ALL drivable asphalt lanes!
            c_ctr, hit_c = edge_idx.min_clearance(px0, pz0)
            if c_ctr < 1.8:
                raise AssertionError(f"v0.2.2 prop '{pa}' @ s={p['s_m']} too close to '{hit_c}': ctr={c_ctr:.2f}m (< 1.8m)")
            for cx_p, cz_p in obb_corners_fn(*pobb):
                ec, hit_e = edge_idx.min_clearance(cx_p, cz_p)
                if ec < 1.8:
                    raise AssertionError(
                        f"v0.2.2 prop '{pa}' @ s={p['s_m']} corner encroaches '{hit_e}': {ec:.2f}m (< 1.8m)"
                    )
            if pa == "prop_vn_parking_car_sedan":
                for ph in hero_obbs:
                    if obb_overlap_fn(pobb, ph[:5], pad=0.0):
                        raise AssertionError(f"Parked sedan @ s={p['s_m']} overlaps hero {ph[5]}")
                for pb in b_obbs:
                    if obb_overlap_fn(pobb, pb[:5], pad=0.0):
                        raise AssertionError(f"Parked sedan @ s={p['s_m']} overlaps building {pb[5]}")
                for ps in sedan_obbs:
                    if obb_overlap_fn(pobb, ps, pad=0.2):
                        raise AssertionError(f"Parked sedan @ s={p['s_m']} overlaps another sedan")
                sedan_obbs.append(pobb)

    return {
        "unique_glbs_total": len(used_assets),
        "paved_lots_count": len(paved_lots),
        "min_lot_road_clearance_m": round(min_lot_clear, 2),
        "scenic_roads_count": len(scenic_roads),
        "horizon_ribbons_count": len(ribbons),
        "v022_bldg_counts": v022_bldg_counts,
        "v022_prop_counts": v022_prop_counts,
    }
