#!/usr/bin/env python3
"""v0.2.25 (BSVN-045 / ADR-0008 Rev 6.6) Realism Overhaul for seg_01, seg_02 & seg_02b (0.00-13.00 km).

Deterministically & idempotently upgrades:
  - data/routes/rt01_saigon_dalat/sectors/seg_01_tphcm_bxmd.json       (0.00 - 5.20 km)
  - data/routes/rt01_saigon_dalat/sectors/seg_02_bienhoa_daugay.json   (5.20 - 8.00 km)
  - data/routes/rt01_saigon_dalat/sectors/seg_02b_tamhiep_daugiay.json (8.00 - 13.00 km)

Strict invariants preserved 100% BIT-FOR-BIT:
  road_graph, connector_in, connector_out (n_ml_5200..n_ml_13000), junction_aprons,
  bridge_spans, underpasses, hero_placements, hero_pois, interact_zones, survey_evidence,
  road_details, verge_clutter, city_blocks ([]), treeline_curtains ([]), scenic_roads,
  guardrail_spans, retaining_walls, median_breaks, crosswalks, paved_lots, dem_heightfield,
  river_polygons, overhead_wires, fences, horizon_25d_ribbons, median_planters, and all
  prop_vn_traffic_light / prop_vn_utility_pole / prop_vn_lamp_* / bridge_lamp / median_lamp.

Idempotency:
  - Every newly added item carries `"v0225_tag": "v0225_rev66"` and is stripped before re-applying.
  - Every in-place upgrade uses a source-disjoint spatial hash or fixed-anchor keep predicate.
  - Running this script twice produces ZERO byte diff on all 3 sector JSONs.
"""

from __future__ import annotations

import argparse
import collections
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
    CorridorFrame,
    FacadeDiversityTracker,
    RoadClearanceIndex,
    audit_text_neutrality_and_emoji,
    clamp,
    obb_corners_xz,
    obb_overlap_sat,
    point_in_polygon_xz,
    r2,
    segment_intersects_poly_xz,
    wrap_pi,
)
import v0215_rev64_overhaul as v0215  # noqa: E402
import v0218_pole_wire_overhaul as v0218  # noqa: E402

V0225_TAG = "v0225_rev66"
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
    "dem_heightfield", "river_polygons", "overhead_wires", "fences",
    "horizon_25d_ribbons", "median_planters",
)
FROZEN_PROP_KW: tuple[str, ...] = (
    "traffic_light", "utility_pole", "lamp_single_curved", "lamp_y_arm",
    "bridge_lamp", "median_lamp", "street_lamp",
)
STAGE21_ASSETS: tuple[str, ...] = (
    "kit_vn_urban_shophouse_row_a", "kit_vn_urban_shophouse_row_b",
    "kit_vn_ql1a_highway_showroom", "kit_vn_kcn_rev66_factory_complex",
)
FOLIAGE_PALETTES: tuple[tuple[tuple[float, float], tuple[float, float], tuple[float, float]], ...] = (
    ((0.94, 1.10), (0.96, 1.10), (0.76, 0.90)),
    ((0.82, 0.96), (0.92, 1.08), (0.76, 0.90)),
    ((0.76, 0.88), (0.86, 1.00), (0.74, 0.88)),
)
SHADE_TREE_POOL: tuple[str, ...] = (
    "tree_vn_oil_shade", "tree_vn_banyan_dense", "tree_vn_tamarind_overhang",
    "tree_vn_terminalia_canopy", "tree_vn_royal_palm",
)
KCN_COMPLEX_POOL: tuple[str, ...] = (
    "kit_vn_kcn_rev66_factory_complex", "kit_vn_ql1a_highway_showroom",
    "kit_vn_kcn_showroom_white_blue", "kit_vn_kcn_factory_white_tall",
    "kit_vn_kcn_warehouse_twin",
)
FRAG_MODULAR_SET: frozenset[str] = frozenset({
    "kit_toe3_facade_wall_4m", "kit_toe3_roof_tin_gable",
    "kit_toe3_awning_corrugated", "kit_toe3_balcony_rail",
})
SEG02_KEEP_WALL_GATES_S: tuple[float, ...] = (5238.0, 5278.0, 5532.0, 5645.0, 6664.0, 7240.0)
SEG02_KEEP_FENCES_S: tuple[float, ...] = (6387.6, 6465.6, 6633.9, 6691.8, 6941.4, 7180.2)
SEG01_PORT_TRAILER_SRC: tuple[float, float] = (1581.29, -1983.87)
SEG01_PORT_TRAILER_DST: tuple[float, float, float] = (1577.11, 3.08, -1982.20)
SEG01_CLOSEUP_SHOP_XZ: tuple[float, float] = (549.55, -806.82)
SEG01_BILLBOARD_SRC_XZ: tuple[float, float] = (836.06, -1216.26)
# Redundant far-yard/duplicate parked vehicles in seg_01 s=2392..2816 (SCEN-v0.2.25-P1-01 prim budget; keeps p[727] seated trailer & port trucks!)
SEG01_REDUNDANT_VEH_XZ: tuple[tuple[float, float], ...] = (
    (1303.34, -1905.03), (1371.24, -1867.93), (1406.28, -1893.62),  # 3 of 4 motorbike rows in 2332..2468 (keeps West p[752])
    (1377.58, -1865.88), (1382.80, -1869.86), (1404.79, -1885.88), (1719.90, -2011.64),  # 4 far-yard SUVs/sedan at lat=52..72 (keeps p[770])
    (1529.04, -1908.55), (1581.11, -1958.46), (1633.87, -1979.15), (1713.80, -1960.56),  # 4 far-yard trailers (keeps seated p[727] 1577.11,-1982.20 & p[726]!)
    (1526.57, -1960.55), (1616.15, -1997.51), (1655.28, -2012.54),  # 3 of 4 container tractors in 2614..2888 (keeps p[159] + trailers p[726,727])
    (1582.45, -1930.37),  # 1 of 3 reach stackers in s=2582..2752 (keeps 2 reach stackers at s=2582 & s=2752)
)
SEG02_P201_CLIP_SHOP_XZ: tuple[float, float] = (4562.10, -3847.17)
SEG02_LEGACY_OV_SHACK_XZ: tuple[float, float] = (4244.11, -3759.04)
SEG02B_HONAI_HERO_XZ: tuple[float, float] = (6711.31, -8024.75)
NO_ROOFTOP_AC_BUILDINGS: frozenset[str] = frozenset({
    "kit_vn_ql1a_highway_showroom", "kit_vn_urban_shophouse_row_a", "kit_vn_urban_shophouse_row_b",
    "kit_vn_kcn_rev66_factory_complex", "kit_vn_kcn_showroom_white_blue", "kit_vn_eatery_com_binh_dan",
    "kit_vn_shophouse_1f_tin", "kit_vn_corner_cafe", "kit_vn_shophouse_row_4u_low",
})
CORE_S02_EARLY_B1: frozenset[str] = frozenset({
    "kit_vn_ql1a_highway_showroom", "kit_vn_kcn_rev66_factory_complex",
    "kit_vn_kcn_showroom_white_blue", "kit_vn_kcn_factory_white_tall",
})


def _sha_obj(obj: Any) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def _shash(tag: str, x: float, z: float, extra: str = "") -> int:
    tok = f"bsvn_v0225|{tag}|{x:.2f}|{z:.2f}|{extra}"
    return int.from_bytes(hashlib.sha256(tok.encode("utf-8")).digest()[:8], "big")


def _atomic_write_json(path: str, payload: dict[str, Any]) -> None:
    content = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    if os.path.isfile(path):
        with open(path, "r", encoding="utf-8") as f:
            if f.read() == content:
                return
    tmp = f"{path}.tmp.{os.getpid()}"
    try:
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            f.write(content)
            f.flush()
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def _load_glb_tris() -> dict[str, int]:
    out: dict[str, int] = {}
    if not os.path.isfile(CATALOG_PATH):
        return out
    cat = json.load(open(CATALOG_PATH, "r", encoding="utf-8")).get("asset_catalog") or {}
    cache: dict[str, int] = {}
    for aid, res_p in cat.items():
        absp = os.path.join(REPO_ROOT, *str(res_p).replace("res://", "").split("/"))
        if absp in cache:
            out[aid] = cache[absp]
            continue
        if not os.path.isfile(absp):
            continue
        try:
            with open(absp, "rb") as f:
                hdr = f.read(20)
                if len(hdr) < 20 or hdr[:4] != b"glTF":
                    continue
                g = json.loads(f.read(struct.unpack("<I", hdr[12:16])[0]).decode("utf-8"))
            accs = g.get("accessors", ())
            t = 0
            for m in g.get("meshes", ()):
                for pr in m.get("primitives", ()):
                    idx = pr.get("indices")
                    if idx is not None:
                        t += int(accs[idx]["count"]) // 3
                    else:
                        pi = (pr.get("attributes") or {}).get("POSITION")
                        if pi is not None:
                            t += int(accs[pi]["count"]) // 3
            cache[absp] = t
            out[aid] = t
        except Exception:
            continue
    return out


def _glb_true_max_y(path: str) -> float | None:
    """Walk glTF 2.0 node transforms to compute exact local max_y (true roof height)."""
    try:
        with open(path, "rb") as f:
            hdr = f.read(20)
            if len(hdr) < 20 or hdr[:4] != b"glTF":
                return None
            g = json.loads(f.read(struct.unpack("<I", hdr[12:16])[0]).decode("utf-8"))
    except Exception:
        return None
    nodes, meshes, accs = g.get("nodes", ()), g.get("meshes", ()), g.get("accessors", ())
    ys: list[float] = []
    ident = [[1.0 if i == j else 0.0 for j in range(4)] for i in range(4)]

    def _visit(nid: int, pmat: list[list[float]]) -> None:
        if nid < 0 or nid >= len(nodes):
            return
        nd = nodes[nid]
        wmat = v0215._mat4_mul(pmat, v0215._node_local_mat4(nd))
        if "mesh" in nd and 0 <= int(nd["mesh"]) < len(meshes):
            for prim in meshes[int(nd["mesh"])].get("primitives", ()):
                pi = (prim.get("attributes") or {}).get("POSITION")
                if pi is not None and 0 <= int(pi) < len(accs):
                    acc = accs[int(pi)]
                    if "min" in acc and "max" in acc:
                        mn, mx = acc["min"], acc["max"]
                        for cx in (float(mn[0]), float(mx[0])):
                            for cy in (float(mn[1]), float(mx[1])):
                                for cz in (float(mn[2]), float(mx[2])):
                                    _, wy, _ = v0215._mat4_transform_pt(wmat, cx, cy, cz)
                                    ys.append(wy)
        for ch in nd.get("children", ()):
            _visit(int(ch), wmat)

    scenes = g.get("scenes", ())
    roots = scenes[int(g.get("scene", 0))].get("nodes", ()) if scenes else range(len(nodes))
    for rn in roots:
        _visit(int(rn), ident)
    return round(max(ys), 3) if ys else None


def _load_glb_max_y() -> dict[str, float]:
    out: dict[str, float] = {}
    cache: dict[str, float] = {}
    for cp in (v0215.BASE_CATALOG_PATH, CATALOG_PATH):
        if not os.path.isfile(cp):
            continue
        cat = json.load(open(cp, "r", encoding="utf-8")).get("asset_catalog") or {}
        for aid, res_p in cat.items():
            absp = os.path.join(REPO_ROOT, *str(res_p).replace("res://", "").split("/"))
            if absp in cache:
                out[aid] = cache[absp]
                continue
            if os.path.isfile(absp):
                my = _glb_true_max_y(absp)
                if my is not None:
                    cache[absp] = my
                    out[aid] = my
    return out


def _is_frozen_prop(item: Any) -> bool:
    if not isinstance(item, dict):
        return False
    at = v0215._get_asset_type(item).lower()
    return any(k in at for k in FROZEN_PROP_KW)


def _extract_poly_bboxes(
    items: Sequence[dict[str, Any]], pred: Callable[[dict[str, Any]], bool] | None = None
) -> list[tuple[float, float, float, float, list[tuple[float, float]]]]:
    out = []
    for it in items or ():
        if not isinstance(it, dict) or (pred is not None and not pred(it)):
            continue
        raw = it.get("points_xz") or it.get("polygon_xz") or it.get("xz") or ()
        pts = [(float(p[0]), float(p[-1])) for p in raw if isinstance(p, (list, tuple)) and len(p) >= 2]
        if len(pts) >= 3:
            xs, zs = [p[0] for p in pts], [p[1] for p in pts]
            out.append((min(xs), max(xs), min(zs), max(zs), pts))
    return out


def _pt_poly_dist(px: float, pz: float, poly: Sequence[tuple[float, float]]) -> float:
    if point_in_polygon_xz(px, pz, poly):
        return 0.0
    best, n = 1e9, len(poly)
    for i in range(n):
        ax, az = poly[i]
        bx, bz = poly[(i + 1) % n]
        abx, abz = bx - ax, bz - az
        l2 = abx * abx + abz * abz
        t = clamp(((px - ax) * abx + (pz - az) * abz) / l2, 0.0, 1.0) if l2 > 1e-9 else 0.0
        best = min(best, math.hypot(px - (ax + abx * t), pz - (az + abz * t)))
    return best


def _pts_clear_polys(pts: Sequence[tuple[float, float]], bboxes: Sequence[Any], margin: float) -> bool:
    for px, pz in pts:
        for xmin, xmax, zmin, zmax, poly in bboxes:
            if xmin - margin <= px <= xmax + margin and zmin - margin <= pz <= zmax + margin:
                if _pt_poly_dist(px, pz, poly) < margin:
                    return False
    return True


def _obb_samples(obb: Sequence[tuple[float, float]], cx: float, cz: float) -> list[tuple[float, float]]:
    pts = [(cx, cz), *obb]
    for i in range(4):
        a, b = obb[i], obb[(i + 1) % 4]
        pts.append((0.5 * (a[0] + b[0]), 0.5 * (a[1] + b[1])))
    return pts


def _make_tint_arch(x: float, z: float, salt: str = "") -> list[float]:
    h = _shash("tint_arch", x, z, salt)
    r = 0.88 + ((h & 0xFF) / 255.0) * 0.16
    g = 0.88 + (((h >> 8) & 0xFF) / 255.0) * 0.16
    b = 0.87 + (((h >> 16) & 0xFF) / 255.0) * 0.17
    return [round(r, 2), round(g, 2), round(b, 2)]


def _make_tint_fol(rng: random.Random) -> list[float]:
    pal = rng.choice(FOLIAGE_PALETTES)
    return [round(clamp(rng.uniform(*c), 0.72, 1.16), 2) for c in pal]


class SectorContext:
    """True-AABB OBB, road/sidewalk, lot, river, pole/wire, vehicle & seam clearance index."""

    def __init__(self, sector: dict[str, Any], aabbs: dict[str, tuple[float, float, float, float]]) -> None:
        self.sector = sector
        self.sid = str(sector["sector_id"])
        self.aabbs = aabbs
        edges = (sector.get("road_graph") or {}).get("edges") or []
        aprons = sector.get("junction_aprons") or []
        scenic = sector.get("scenic_roads") or []
        ml_cps = [e["control_points"] for e in edges if e.get("is_mainline") is True]
        self.cor = CorridorFrame.from_control_points(float(sector["s_start_m"]), ml_cps, lambda _s: 10.0)
        self.road_drv = RoadClearanceIndex(edges, [], aprons)
        self.road_full = RoadClearanceIndex(edges, scenic, aprons)
        self.dem_y, self.dem_bbox = v0215._make_dem_sampler(sector["dem_heightfield"])
        self.all_lots = _extract_poly_bboxes(sector.get("paved_lots") or [])
        self.flat_lots = _extract_poly_bboxes(
            sector.get("paved_lots") or [], lambda lt: bool(lt.get("flat_terrace", False)) or lt.get("kind") == "port_quay"
        )
        self.rivers = _extract_poly_bboxes(sector.get("river_polygons") or [])
        self.iz_pts = [
            (float(z["pos"][0]), float(z["pos"][2]))
            for z in (sector.get("interact_zones") or ())
            if isinstance(z, dict) and isinstance(z.get("pos"), (list, tuple)) and len(z["pos"]) >= 3
        ]

        # Connector_out plane for seg_01 non-intrusion guard (test_seg02_km01_multisector.gd)
        co = sector.get("connector_out") or {}
        cop = co.get("pos") or [0.0, 0.0, 0.0]
        cot = co.get("tangent") or [0.0, 0.0, -1.0]
        tl = math.hypot(float(cot[0]), float(cot[2])) or 1.0
        self.co_xz = (float(cop[0]), float(cop[2]))
        self.co_tan = (float(cot[0]) / tl, float(cot[2]) / tl)

        # Hero OBBs & pad circles
        self.hero_obbs: list[tuple[float, float, list[tuple[float, float]]]] = []
        self.hero_pads: list[tuple[float, float, float]] = []
        for h in sector.get("hero_placements") or ():
            if not isinstance(h, dict) or not h.get("pos"):
                continue
            at = v0215._get_asset_type(h)
            x, z, yaw, sx, sz = v0215._item_xz_yaw_scale(h)
            rad = float(h.get("pad_radius_m", 0.0))
            if rad > 1.0:
                self.hero_pads.append((x, z, rad))
            if any(k in at for k in ("gantry", "viaduct", "bridge_pier", "parapet", "abutment", "flyover")):
                continue
            bb = aabbs.get(at)
            if bb is not None:
                self.hero_obbs.append((x, z, v0215.godot_obb_xz(x, z, bb, yaw, sx, sz)))

        # Utility poles, lamps, HV pylons, non-HV overhead wire spans, parked vehicles, tower crane masts
        self.poles: list[tuple[float, float, list[tuple[float, float]]]] = []
        self.lamps: list[tuple[float, float]] = []
        self.hv_pylons: list[tuple[float, float, float]] = []
        self.veh_obbs: list[tuple[float, float, list[tuple[float, float]], float]] = []
        for pr in sector.get("props") or ():
            if not isinstance(pr, dict) or not pr.get("pos"):
                continue
            at = v0215._get_asset_type(pr)
            x, z, yaw, sx, sz = v0215._item_xz_yaw_scale(pr)
            if v0218._is_utility_pole(pr):
                self.poles.append((x, z, obb_corners_xz(x, z, 0.70, 0.70, 0.0)))
            if v0218._is_streetlamp(pr):
                self.lamps.append((x, z))
            if v0218._is_hv_pylon(pr):
                self.hv_pylons.append((x, float(pr["pos"][1]), z))
            if at in v0215.ALL_PARKED_VEHICLES:
                bb = aabbs.get(at, v0215.FALLBACK_VEHICLE_AABBS.get(at, (-1.2, 1.2, -2.5, 2.5)))
                self.veh_obbs.append((x, z, v0215.godot_obb_xz(x, z, bb, yaw, sx, sz), 0.55))
            elif at == "prop_vn_tower_crane":
                self.veh_obbs.append((x, z, v0215.godot_obb_xz(x, z, v0215.TOWER_CRANE_MAST_AABB, yaw, 1.0, 1.0), 2.2))

        self.wire_segs: list[tuple[float, float, float, float]] = []
        for w in sector.get("overhead_wires") or ():
            if not isinstance(w, dict):
                continue
            p0, p1 = w.get("p0"), w.get("p1")
            if isinstance(p0, (list, tuple)) and len(p0) >= 3 and isinstance(p1, (list, tuple)) and len(p1) >= 3:
                self.wire_segs.append((float(p0[0]), float(p0[2]), float(p1[0]), float(p1[2])))

        # Urban/industrial landuse_zones polygons (hard exclusion for roadside shrubs/bananas when |lat| < 30 m!)
        self.urban_ind_lu = _extract_poly_bboxes(
            sector.get("landuse_zones") or (),
            lambda z: str(z.get("group") or z.get("kind") or "").strip().lower() in ("urban", "industrial"),
        )

        # seg_02b p2_05_ok forbidden bougainvillea polygons
        self.km05_no_boug: list[tuple[float, float, float, float, list[tuple[float, float]]]] = []
        if self.sid == "seg_02b_tamhiep_daugiay":
            self.km05_no_boug.extend(_extract_poly_bboxes(
                sector.get("landuse_zones") or (), lambda z: str(z.get("id", "")) == "lu_km05_daugiay_town_w"
            ))
            self.km05_no_boug.extend(_extract_poly_bboxes(
                sector.get("paved_lots") or (), lambda lt: "km05" in str(lt.get("id", ""))
            ))

        self.bldg_obbs: dict[int, tuple[float, float, list[tuple[float, float]]]] = {}
        self.rebuild_bldg_obbs()
        self.tree_pts: list[tuple[float, float]] = []
        self.refresh_tree_pts()

    def refresh_tree_pts(self, extra_fol: Sequence[dict[str, Any]] = ()) -> None:
        pts: list[tuple[float, float]] = []
        for src in (self.sector.get("foliage") or (), extra_fol):
            for f in src:
                if isinstance(f, dict) and v0215._get_asset_type(f).startswith("tree_") and isinstance(f.get("pos"), (list, tuple)) and len(f["pos"]) >= 3:
                    pts.append((float(f["pos"][0]), float(f["pos"][2])))
        self.tree_pts = pts

    def rebuild_bldg_obbs(self) -> None:
        self.bldg_obbs.clear()
        for idx, b in enumerate(self.sector.get("buildings") or ()):
            if not isinstance(b, dict) or not b.get("pos"):
                continue
            at = v0215._get_asset_type(b)
            bb = self.aabbs.get(at)
            if bb is None:
                continue
            x, z, yaw, sx, sz = v0215._item_xz_yaw_scale(b)
            self.bldg_obbs[idx] = (x, z, v0215.godot_obb_xz(x, z, bb, yaw, sx, sz))

    def in_dem(self, x: float, z: float, pad: float = 22.0) -> bool:
        b = self.dem_bbox
        return (b[0] + pad <= x <= b[1] - pad) and (b[2] + pad <= z <= b[3] - pad)

    def seg01_intrudes_out(self, x: float, z: float, is_prop: bool = False) -> bool:
        if self.sid != "seg_01_tphcm_bxmd":
            return False
        dx, dz = x - self.co_xz[0], z - self.co_xz[1]
        along = dx * self.co_tan[0] + dz * self.co_tan[1]
        lat = abs(-dx * self.co_tan[1] + dz * self.co_tan[0])
        if along > 10.0 and lat < 152.0:
            return True
        if is_prop and along > 0.5 and lat < 22.0:
            return True
        return False

    def obb_clears_poles_and_wires(self, obb: Sequence[tuple[float, float]], cx: float, cz: float) -> bool:
        for px, pz, pobb in self.poles:
            if math.hypot(cx - px, cz - pz) <= 32.0 and obb_overlap_sat(obb, pobb, pad=0.80):
                return False
        for x0, z0, x1, z1 in self.wire_segs:
            mx, mz = 0.5 * (x0 + x1), 0.5 * (z0 + z1)
            if math.hypot(cx - mx, cz - mz) <= 0.5 * math.hypot(x1 - x0, z1 - z0) + 28.0:
                if segment_intersects_poly_xz(x0, z0, x1, z1, obb, pad=0.45):
                    return False
        return True

    def can_place_building(
        self, x: float, z: float, yaw: float, asset: str, sx: float = 1.0, sz: float = 1.0,
        ignore_ids: set[int] | None = None, min_road: float = 2.6, min_sw: float = 0.8,
        check_all_lots: bool = True, min_iz: float = 18.0, pad_bldg: float = 0.55,
    ) -> list[tuple[float, float]] | None:
        if not self.in_dem(x, z, 22.0) or self.seg01_intrudes_out(x, z, False):
            return None
        bb = self.aabbs.get(asset)
        if bb is None:
            return None
        obb = v0215.godot_obb_xz(x, z, bb, yaw, sx, sz)
        spts = _obb_samples(obb, x, z)
        for px, pz in spts:
            if self.seg01_intrudes_out(px, pz, False):
                return None
            if self.road_full.min_clearance(px, pz) < min_road:
                return None
            if min_sw > 0.0 and self.road_full.min_sidewalk_clearance(px, pz) < min_sw:
                return None
        if not _pts_clear_polys(spts, self.rivers, 4.0):
            return None
        if not _pts_clear_polys(spts, self.all_lots if check_all_lots else self.flat_lots, 0.8):
            return None
        if any(math.hypot(x - zx, z - zz) < min_iz for zx, zz in self.iz_pts):
            return None
        for hx, hz, hobb in self.hero_obbs:
            if math.hypot(x - hx, z - hz) <= 65.0 and obb_overlap_sat(obb, hobb, pad=1.2):
                return None
        if not self.obb_clears_poles_and_wires(obb, x, z):
            return None
        for vx, vz, vobb, vpad in self.veh_obbs:
            if math.hypot(x - vx, z - vz) <= 32.0 and obb_overlap_sat(obb, vobb, pad=vpad):
                return None
        ign = ignore_ids or set()
        for bi, (bx, bz, bobb) in self.bldg_obbs.items():
            if bi in ign:
                continue
            if abs(x - bx) <= 62.0 and abs(z - bz) <= 62.0 and math.hypot(x - bx, z - bz) <= 62.0 and obb_overlap_sat(obb, bobb, pad=pad_bldg):
                return None
        return obb

    def can_place_foliage(
        self, x: float, z: float, yaw: float, asset: str, sc: float,
        existing_fol: Sequence[tuple[float, float, float]], min_gap: float = 3.2,
        min_road: float = 2.4, min_sw: float = 0.75, min_iz: float = 14.0,
        bldg_pad: float = 0.65, check_bldg: bool = True,
    ) -> bool:
        if not self.in_dem(x, z, 20.0) or self.seg01_intrudes_out(x, z, False):
            return False
        if asset == "shrub_vn_bougainvillea" and self.km05_no_boug and not _pts_clear_polys([(x, z)], self.km05_no_boug, 2.5):
            return False
        if any(abs(x - fx) < max(min_gap, fr) and abs(z - fz) < max(min_gap, fr) and math.hypot(x - fx, z - fz) < max(min_gap, fr) for fx, fz, fr in existing_fol):
            return False
        # >= 3.0 m clear of all utility poles
        for px, pz, _ in self.poles:
            if abs(x - px) < 3.0 and abs(z - pz) < 3.0 and math.hypot(x - px, z - pz) < 3.0:
                return False
        bb = self.aabbs.get(asset, (-1.5, 1.5, -1.5, 1.5))
        is_carpet = (asset == "forest_vn_macro_jungle_carpet")
        sf = 0.62 if is_carpet else (0.85 if asset.startswith("forest_") else 1.0)
        obb = v0215.godot_obb_xz(x, z, bb, yaw, sc * sf, sc * sf)
        full_obb = v0215.godot_obb_xz(x, z, bb, yaw, sc, sc)
        spts = _obb_samples(obb, x, z)
        lot_pts = _obb_samples(full_obb, x, z) if not asset.startswith("forest_") else spts
        for px, pz in spts:
            if self.seg01_intrudes_out(px, pz, False):
                return False
            if self.road_full.min_clearance(px, pz) < min_road:
                return False
            if min_sw > 0.0 and self.road_full.min_sidewalk_clearance(px, pz) < min_sw:
                return False
        if not _pts_clear_polys(spts, self.rivers, 2.5):
            return False
        # HARD RULE (Wave 2B Fix #2): >= 2.5 m OUTSIDE EVERY paved_lots polygon!
        if not _pts_clear_polys(lot_pts, self.all_lots, 2.5):
            return False
        # HARD RULE (Wave 2B Fix #2): ZERO foliage on urban/industrial landuse OR their 6.5m concrete sidewalks (|lat| < 30 m)!
        sm, lm = self.cor.to_slat(x, z)
        if abs(lm) < 30.0 and not _pts_clear_polys(lot_pts, self.urban_ind_lu, 6.5):
            return False
        # Shot 10 Dau Giay rest-stop concrete apron & ramp envelope hard exclusion
        if self.sid == "seg_02b_tamhiep_daugiay" and 12726.0 <= sm <= 12915.0 and 10.0 <= lm <= 56.0:
            return False
        if any(math.hypot(x - zx, z - zz) < min_iz for zx, zz in self.iz_pts):
            return False
        for hx, hz, hobb in self.hero_obbs:
            if abs(x - hx) <= 65.0 and abs(z - hz) <= 65.0 and math.hypot(x - hx, z - hz) <= 65.0 and obb_overlap_sat(obb, hobb, pad=1.0):
                return False
        for vx, vz, vobb, vpad in self.veh_obbs:
            if abs(x - vx) <= 28.0 and abs(z - vz) <= 28.0 and math.hypot(x - vx, z - vz) <= 28.0 and obb_overlap_sat(obb, vobb, pad=max(vpad, 0.8)):
                return False
        if check_bldg:
            for _, (bx, bz, bobb) in self.bldg_obbs.items():
                if abs(x - bx) <= 55.0 and abs(z - bz) <= 55.0 and math.hypot(x - bx, z - bz) <= 55.0 and obb_overlap_sat(obb, bobb, pad=bldg_pad):
                    return False
        return True

    def can_place_prop(
        self, x: float, z: float, yaw: float, asset: str, sc: float,
        existing_props: Sequence[tuple[float, float]], min_prop_gap: float = 5.5,
    ) -> bool:
        if not self.in_dem(x, z, 18.0) or self.seg01_intrudes_out(x, z, True):
            return False
        if any(math.hypot(x - px, z - pz) < min_prop_gap for px, pz in existing_props):
            return False
        bb = self.aabbs.get(asset, (-1.6, 1.6, -0.8, 0.8))
        obb = v0215.godot_obb_xz(x, z, bb, yaw, sc, sc)
        spts = [(x, z), *obb]
        for px, pz in spts:
            if self.seg01_intrudes_out(px, pz, True):
                return False
            if self.road_full.min_clearance(px, pz) < 2.2:
                return False
        if not _pts_clear_polys(spts, self.rivers, 3.0) or not _pts_clear_polys(spts, self.flat_lots, 1.0):
            return False
        if any(math.hypot(x - zx, z - zz) < 18.0 for zx, zz in self.iz_pts):
            return False
        if any(math.hypot(x - lx, z - lz) < 2.0 for lx, lz in self.lamps):
            return False
        for px, pz, pobb in self.poles:
            if math.hypot(x - px, z - pz) <= 8.0 and obb_overlap_sat(obb, pobb, pad=1.2):
                return False
        for hx, hz, hobb in self.hero_obbs:
            if math.hypot(x - hx, z - hz) <= 55.0 and obb_overlap_sat(obb, hobb, pad=0.8):
                return False
        for vx, vz, vobb, vpad in self.veh_obbs:
            if math.hypot(x - vx, z - vz) <= 22.0 and obb_overlap_sat(obb, vobb, pad=vpad):
                return False
        for _, (bx, bz, bobb) in self.bldg_obbs.items():
            if math.hypot(x - bx, z - bz) <= 45.0 and obb_overlap_sat(obb, bobb, pad=0.25):
                return False
        if asset in ("prop_vn_sidewalk_awning_stall", "prop_vn_shop_signboard_cluster"):
            for tx, tz in self.tree_pts:
                if abs(x - tx) < 3.6 and abs(z - tz) < 3.6 and math.hypot(x - tx, z - tz) < 3.6:
                    return False
        return True

    def seat_y(self, x: float, z: float, obb: Sequence[tuple[float, float]], belt: int) -> float:
        ys = [float(self.dem_y(px, pz)) for px, pz in [(x, z), *obb]]
        if belt >= 2:
            return r2(min(ys[0] - 0.16, max(min(ys) - 0.14, ys[0] - 0.60)))
        return r2(max(ys) - 0.05)


def _strip_v0225(sector: dict[str, Any]) -> None:
    for key in ("buildings", "foliage", "props", "landuse_zones"):
        sector[key] = [
            it for it in (sector.get(key) or [])
            if not (isinstance(it, dict) and it.get("v0225_tag") == V0225_TAG)
        ]


def _make_bldg(
    asset: str, x: float, y: float, z: float, yaw: float, s_m: float, lat_m: float,
    belt: int, sc: float = 1.0, sc_y: float = 1.0, tint: list[float] | None = None, tag: bool = True,
) -> dict[str, Any]:
    d: dict[str, Any] = {
        "asset": asset, "asset_type": asset, "pos": [r2(x), r2(y), r2(z)],
        "yaw_rad": round(wrap_pi(yaw), 4), "s_m": r2(s_m), "lateral_m": r2(lat_m),
        "belt": int(belt), "use_detail_normal": True,
        "scale": [r2(sc), r2(sc_y), r2(sc)],
        "tint_rgb": tint if tint else _make_tint_arch(x, z, asset),
    }
    if tag:
        d["v0225_tag"] = V0225_TAG
    return d


def _make_fol(
    asset: str, x: float, y: float, z: float, yaw: float, s_m: float, lat_m: float,
    belt: int, sc: float, sc_y: float, rng: random.Random,
) -> dict[str, Any]:
    cap = 0.7 if asset.startswith("forest_") else 1.3
    return {
        "asset": asset, "asset_type": asset, "pos": [r2(x), r2(y), r2(z)],
        "yaw_rad": round(wrap_pi(yaw), 3),
        "tilt_x_deg": round(rng.uniform(-cap, cap), 2),
        "tilt_z_deg": round(rng.uniform(-cap, cap), 2),
        "scale": [r2(sc), r2(sc_y), r2(sc)],
        "tint_rgb": _make_tint_fol(rng),
        "s_m": r2(s_m), "lateral_m": r2(lat_m), "belt": int(belt),
        "v0225_tag": V0225_TAG,
    }


def _add_landuse_strips(
    ctx: SectorContext,
    specs: Sequence[tuple[float, float, int, float, float, str]],
    s_excl: Sequence[tuple[float, float]] = (),
    tag_prefix: str = "lu_v0225",
) -> list[dict[str, Any]]:
    """Emit curved corridor-aligned landuse_zones polygons cleanly outside carriageways & rivers."""
    out: list[dict[str, Any]] = []
    for idx, (s0, s1, side, lat_in, lat_out, kind) in enumerate(specs):
        if any(not (s1 < a or s0 > b) for a, b in s_excl):
            continue
        n_steps = max(2, int(round((s1 - s0) / 35.0)))
        inner: list[tuple[float, float]] = []
        outer: list[tuple[float, float]] = []
        for k in range(n_steps + 1):
            sv = s0 + (s1 - s0) * (k / float(n_steps))
            inner.append(ctx.cor.xz(sv, float(side) * lat_in))
            outer.append(ctx.cor.xz(sv, float(side) * lat_out))
        poly = inner + list(reversed(outer))
        cx = sum(p[0] for p in poly) / len(poly)
        cz = sum(p[1] for p in poly) / len(poly)
        if not ctx.in_dem(cx, cz, 12.0) or not _pts_clear_polys(poly, ctx.rivers, 2.0):
            continue
        out.append({
            "id": f"{tag_prefix}_{'r' if side > 0 else 'l'}_{idx:03d}_{kind}",
            "kind": kind, "group": kind,
            "name": f"Rev66 {kind.replace('_', ' ').title()}",
            "polygon_xz": [[r2(px), r2(pz)] for px, pz in poly],
            "v0225_tag": V0225_TAG,
        })
    return out


def _scatter_street_props(
    ctx: SectorContext,
    rng: random.Random,
    s_spans: Sequence[tuple[float, float]],
    targets: dict[str, int],
    side_filter: Sequence[int] = (-1, 1),
    s_excl: Sequence[tuple[float, float]] = (),
) -> list[dict[str, Any]]:
    """Place sidewalk signboards, awning stalls, clutter pots & B40 fences strictly clear of roads/lots."""
    out: list[dict[str, Any]] = []
    placed_pts: list[tuple[float, float]] = [
        (float(p["pos"][0]), float(p["pos"][2]))
        for p in (ctx.sector.get("props") or ())
        if isinstance(p, dict) and isinstance(p.get("pos"), (list, tuple)) and len(p["pos"]) >= 3
        and any(k in v0215._get_asset_type(p) for k in ("signboard", "awning_stall", "clutter_pots", "b40_fence", "cafe_set"))
    ]
    counts: dict[str, int] = {k: 0 for k in targets}
    asset_order = [k for k, v in targets.items() if v > 0]
    if not asset_order:
        return out

    # Candidate stations derived from Belt-1 buildings + corridor frontage scan (respects s_spans priority!)
    bldg_cands: list[tuple[int, float, float, int, float]] = []
    for b in ctx.sector.get("buildings") or ():
        if not isinstance(b, dict) or not b.get("pos") or int(b.get("belt", 1)) != 1:
            continue
        at = v0215._get_asset_type(b)
        if not any(k in at for k in ("shophouse", "showroom", "townhouse", "eatery", "cafe", "commercial", "kcn_rev66", "terrace", "bon_nuoc")):
            continue
        sm, lm = ctx.cor.to_slat(float(b["pos"][0]), float(b["pos"][2]))
        span_idx = -1
        for si, (lo, hi) in enumerate(s_spans):
            if lo <= sm <= hi:
                span_idx = si
                break
        if span_idx < 0 or any(lo <= sm <= hi for lo, hi in s_excl):
            continue
        side = 1 if lm >= 0.0 else -1
        max_lat_allow = 68.0 if (ctx.sid == "seg_02_bienhoa_daugay" and sm >= 7820.0 and lm < -20.0) else 46.0
        if side not in side_filter or abs(lm) > max_lat_allow:
            continue
        bldg_cands.append((span_idx, sm, abs(lm), side, float(b.get("yaw_rad", 0.0))))
    # Interleave across s_spans round-robin so every priority shot span receives balanced street-life props!
    by_span: dict[int, list[tuple[int, float, float, int, float]]] = {}
    for row in sorted(bldg_cands, key=lambda t: (t[0], t[1], t[3])):
        by_span.setdefault(row[0], []).append(row)
    ordered_cands: list[tuple[int, float, float, int, float]] = []
    max_len = max((len(v) for v in by_span.values()), default=0)
    for ri in range(max_len):
        for si in range(len(s_spans)):
            lst = by_span.get(si)
            if lst and ri < len(lst):
                ordered_cands.append(lst[ri])

    for idx, (_, sm, alat, side, _) in enumerate(ordered_cands):
        rem = [k for k in asset_order if counts[k] < targets[k]]
        if not rem:
            break
        asset = rem[idx % len(rem)]
        is_fence = (asset == "prop_vn_orchard_b40_fence")
        lat_try_list = (alat - 6.5, alat - 8.0, 15.8, 17.5, 20.0) if not is_fence else (16.5, 19.0, 22.0, 26.0)
        sc = round(rng.uniform(0.94, 1.06), 2)
        for d_lat in lat_try_list:
            if d_lat < 13.5:
                continue
            s_try = sm + rng.uniform(-4.5, 4.5)
            wx, wz = ctx.cor.xz(s_try, float(side) * d_lat)
            yw = round(wrap_pi(ctx.cor.yaw_at(s_try) - float(side) * (math.pi * 0.5)), 4)
            if ctx.can_place_prop(wx, wz, yw, asset, sc, placed_pts, min_prop_gap=7.5 if is_fence else 6.0):
                wy = float(ctx.dem_y(wx, wz)) - 0.02
                placed_pts.append((wx, wz))
                counts[asset] += 1
                out.append({
                    "asset": asset, "asset_type": asset,
                    "pos": [r2(wx), r2(wy), r2(wz)], "yaw_rad": yw,
                    "s_m": r2(s_try), "lateral_m": r2(float(side) * d_lat),
                    "belt": 1, "scale": [sc, sc, sc], "v0225_tag": V0225_TAG,
                })
                break

    # Fallback corridor scan for any remaining quota (especially B40 fences & roadside signboards)
    for asset in asset_order:
        if counts[asset] >= targets[asset]:
            continue
        is_fence = (asset == "prop_vn_orchard_b40_fence")
        for lo, hi in s_spans:
            if counts[asset] >= targets[asset]:
                break
            s_cur = lo + 24.0
            while s_cur <= hi - 24.0 and counts[asset] < targets[asset]:
                if not any(a <= s_cur <= b for a, b in s_excl):
                    for side in side_filter:
                        if counts[asset] >= targets[asset]:
                            break
                        for alat in ((17.0, 20.5, 25.0) if is_fence else (16.0, 18.2, 21.5)):
                            wx, wz = ctx.cor.xz(s_cur, float(side) * alat)
                            yw = round(wrap_pi(ctx.cor.yaw_at(s_cur) - float(side) * (math.pi * 0.5)), 4)
                            sc = round(rng.uniform(0.95, 1.05), 2)
                            if ctx.can_place_prop(wx, wz, yw, asset, sc, placed_pts, min_prop_gap=10.0 if is_fence else 8.0):
                                wy = float(ctx.dem_y(wx, wz)) - 0.02
                                placed_pts.append((wx, wz))
                                counts[asset] += 1
                                out.append({
                                    "asset": asset, "asset_type": asset,
                                    "pos": [r2(wx), r2(wy), r2(wz)], "yaw_rad": yw,
                                    "s_m": r2(s_cur), "lateral_m": r2(float(side) * alat),
                                    "belt": 1, "scale": [sc, sc, sc], "v0225_tag": V0225_TAG,
                                })
                                break
                s_cur += 34.0
    return out


def _scatter_foliage_band(
    ctx: SectorContext,
    rng: random.Random,
    existing_fol: list[tuple[float, float, float]],
    s_range: tuple[float, float],
    sides: Sequence[int],
    lat_range: tuple[float, float],
    step_m: float,
    pool: Sequence[str],
    max_count: int,
    s_excl: Sequence[tuple[float, float]] = (),
    min_gap: float = 4.2,
    min_road: float = 2.4,
    min_sw: float = 0.75,
    scale_rng: tuple[float, float] = (0.88, 1.16),
    align_road: bool = False,
) -> list[dict[str, Any]]:
    """Deterministically scatter foliage band respecting roads, lots, rivers, buildings & seg_02 belt rules."""
    out: list[dict[str, Any]] = []
    if max_count <= 0 or not pool:
        return out
    s_lo, s_hi = float(s_range[0]), float(s_range[1])
    lat_lo, lat_hi = float(lat_range[0]), float(lat_range[1])
    s_cur = s_lo + step_m * 0.35
    k = 0
    while s_cur <= s_hi - 4.0 and len(out) < max_count:
        if not any(a <= s_cur <= b for a, b in s_excl):
            for side in sides:
                if len(out) >= max_count:
                    break
                asset = str(pool[(k + (1 if side > 0 else 0)) % len(pool)])
                for att in range(4):
                    s_try = clamp(s_cur + rng.uniform(-step_m * 0.32, step_m * 0.32), s_lo + 2.0, s_hi - 2.0)
                    alat = lat_lo + (lat_hi - lat_lo) * clamp((att * 0.28 + rng.uniform(0.0, 0.26)) % 1.0, 0.04, 0.96)
                    lat_v = float(side) * alat
                    wx, wz = ctx.cor.xz(s_try, lat_v)
                    sc = round(rng.uniform(scale_rng[0], scale_rng[1]), 2)
                    sc_y = round(clamp(sc * rng.uniform(0.92, 1.08), 0.82, 1.22), 2)
                    if align_road or asset in ("shrub_vn_highway_hedge", "shrub_vn_rubber_understory_strip", "shrub_vn_pass_verge_ferns_strip"):
                        yw = wrap_pi(ctx.cor.yaw_at(s_try) + math.pi * 0.5 + rng.uniform(-0.14, 0.14))
                    else:
                        yw = rng.uniform(-math.pi, math.pi)
                    if ctx.can_place_foliage(
                        wx, wz, yw, asset, sc, existing_fol,
                        min_gap=min_gap, min_road=min_road, min_sw=min_sw,
                        bldg_pad=2.2 if asset.startswith("tree_") else 0.55,
                    ):
                        belt = 3 if alat >= 95.0 else (2 if alat >= 40.0 else 1)
                        gy = float(ctx.dem_y(wx, wz)) - (0.25 if asset.startswith("forest_") else 0.06)
                        out.append(_make_fol(asset, wx, gy, wz, yw, s_try, lat_v, belt, sc, sc_y, rng))
                        existing_fol.append((wx, wz, min_gap * 0.85))
                        break
        s_cur += step_m
        k += 1
    return out


def _collect_existing_fol_pts(sector: dict[str, Any]) -> list[tuple[float, float, float]]:
    pts: list[tuple[float, float, float]] = []
    for f in sector.get("foliage") or ():
        if not isinstance(f, dict) or not f.get("pos"):
            continue
        at = v0215._get_asset_type(f)
        rad = 6.5 if at.startswith("forest_") else (2.5 if at.startswith("tree_") else 1.8)
        pts.append((float(f["pos"][0]), float(f["pos"][2]), rad))
    return pts


def _sync_rooftop_ac_props(
    sector: dict[str, Any], ctx: SectorContext, max_y_map: dict[str, float]
) -> tuple[int, int]:
    """Remove orphaned/redundant rooftop AC/tank clusters and snap valid ones flush onto true roof height."""
    removed = 0
    snapped = 0
    kept: list[dict[str, Any]] = []
    bldgs = sector.get("buildings") or []
    for pr in sector.get("props") or ():
        if not (isinstance(pr, dict) and v0215._get_asset_type(pr) == "prop_vn_rooftop_tank_ac_cluster" and pr.get("pos")):
            kept.append(pr)
            continue
        px, py, pz = float(pr["pos"][0]), float(pr["pos"][1]), float(pr["pos"][2])
        pbox = [(px - 0.3, pz - 0.3), (px + 0.3, pz - 0.3), (px + 0.3, pz + 0.3), (px - 0.3, pz + 0.3)]
        supp_b: dict[str, Any] | None = None
        for bi, (bx, bz, bobb) in ctx.bldg_obbs.items():
            if abs(px - bx) <= 35.0 and abs(pz - bz) <= 35.0 and obb_overlap_sat(pbox, bobb, pad=0.6):
                supp_b = bldgs[bi]
                break
        if supp_b is None:
            removed += 1
            continue
        bat = v0215._get_asset_type(supp_b)
        if bat in NO_ROOFTOP_AC_BUILDINGS:
            removed += 1
            continue
        sc = supp_b.get("scale", 1.0)
        sc_y = float(sc[1]) if isinstance(sc, (list, tuple)) and len(sc) >= 2 else (float(sc) if isinstance(sc, (int, float)) else 1.0)
        roof_y = float(supp_b["pos"][1]) + float(max_y_map.get(bat, 8.0)) * sc_y
        target_y = round(roof_y - 0.04, 3)
        if abs(py - target_y) > 0.20:
            pr["pos"][1] = target_y
            snapped += 1
        kept.append(pr)
    sector["props"] = kept
    return removed, snapped


def _clear_trees_from_buildings(sector: dict[str, Any], ctx: SectorContext) -> tuple[int, int]:
    """Relocate (or remove if blocked) every tree_* clipping any building OBB (pad=1.65 m -> strictly >= 1.5 m clear)."""
    relocated = 0
    removed = 0
    kept: list[dict[str, Any]] = []
    # Track seg_02 Suite 24 required toe3 tree counts so we never drop below >= 2 each
    toe3_counts = collections.Counter(
        v0215._get_asset_type(f) for f in (sector.get("foliage") or ()) if isinstance(f, dict)
    )
    stall_pts = [
        (float(p["pos"][0]), float(p["pos"][2]))
        for p in (sector.get("props") or ())
        if isinstance(p, dict) and v0215._get_asset_type(p) in ("prop_vn_sidewalk_awning_stall", "prop_vn_shop_signboard_cluster")
        and isinstance(p.get("pos"), (list, tuple)) and len(p["pos"]) >= 3
    ]
    for f in sector.get("foliage") or ():
        if not (isinstance(f, dict) and v0215._get_asset_type(f).startswith("tree_") and f.get("pos")):
            kept.append(f)
            continue
        at = v0215._get_asset_type(f)
        fx, fz = float(f["pos"][0]), float(f["pos"][2])
        pbox = [(fx - 0.4, fz - 0.4), (fx + 0.4, fz - 0.4), (fx + 0.4, fz + 0.4), (fx - 0.4, fz + 0.4)]
        clips = any(
            abs(fx - bx) <= 35.0 and abs(fz - bz) <= 35.0 and obb_overlap_sat(pbox, bobb, pad=1.65)
            for _, (bx, bz, bobb) in ctx.bldg_obbs.items()
        )
        if not clips:
            kept.append(f)
            continue
        sm, lm = ctx.cor.to_slat(fx, fz)
        side = 1 if lm >= 0.0 else -1
        moved = False
        # Try clean relocation offsets >= 3.0 m outside all building OBBs & clear of roads/lots/poles/stalls
        for dlat in (-5.0, -7.5, 5.0, 8.0, -10.5, 11.5, 0.0):
            for ds in (0.0, 6.0, -6.0, 11.0, -11.0, 16.0, -16.0):
                ns = sm + ds
                nlat = lm + float(side) * dlat
                if abs(nlat) < 14.5 or abs(nlat) > 165.0:
                    continue
                nx, nz = ctx.cor.xz(ns, nlat)
                if ctx.sid == "seg_01_tphcm_bxmd" and 1220.0 <= ns <= 1980.0 and abs(nlat) >= 58.0 and (_shash("seg01_ba_ftrim", nx, nz) % 100) < (64 if ns <= 1760.0 else 42):
                    continue
                if not ctx.in_dem(nx, nz, 20.0) or ctx.seg01_intrudes_out(nx, nz, False):
                    continue
                if ctx.road_full.min_clearance(nx, nz) < 2.6 or ctx.road_full.min_sidewalk_clearance(nx, nz) < 0.8:
                    continue
                if not _pts_clear_polys([(nx, nz)], ctx.all_lots, 2.5) or not _pts_clear_polys([(nx, nz)], ctx.rivers, 3.0):
                    continue
                if any(math.hypot(nx - px, nz - pz) < 3.2 for px, pz, _ in ctx.poles):
                    continue
                if any(math.hypot(nx - sx, nz - sz) < 3.6 for sx, sz in stall_pts):
                    continue
                nbox = [(nx - 0.4, nz - 0.4), (nx + 0.4, nz - 0.4), (nx + 0.4, nz + 0.4), (nx - 0.4, nz + 0.4)]
                if any(abs(nx - bx) <= 38.0 and abs(nz - bz) <= 38.0 and obb_overlap_sat(nbox, bobb, pad=3.0) for _, (bx, bz, bobb) in ctx.bldg_obbs.items()):
                    continue
                f["pos"] = [r2(nx), r2(float(ctx.dem_y(nx, nz)) - 0.06), r2(nz)]
                f["s_m"] = r2(ns)
                f["lateral_m"] = r2(nlat)
                f["belt"] = 3 if abs(nlat) >= 95.0 else (2 if abs(nlat) >= 40.0 else 1)
                kept.append(f)
                relocated += 1
                moved = True
                break
            if moved:
                break
        if not moved:
            if ctx.sid == "seg_02_bienhoa_daugay" and at.startswith("tree_vn_toe3_") and toe3_counts[at] <= 3:
                # Emergency far-flank relocation to preserve Suite 24 >= 2 guard
                nlat = float(side) * 44.0
                nx, nz = ctx.cor.xz(sm, nlat)
                f["pos"] = [r2(nx), r2(float(ctx.dem_y(nx, nz)) - 0.06), r2(nz)]
                f["s_m"], f["lateral_m"], f["belt"] = r2(sm), r2(nlat), 2
                kept.append(f)
                relocated += 1
            else:
                toe3_counts[at] -= 1
                removed += 1
    sector["foliage"] = kept
    ctx.refresh_tree_pts()
    return relocated, removed


def _clear_stalls_from_trees(sector: dict[str, Any], ctx: SectorContext) -> tuple[int, int]:
    """Shift (or drop if blocked) any sidewalk stall/signboard within < 3.2 m of any tree_*."""
    ctx.refresh_tree_pts()
    shifted = 0
    removed = 0
    kept: list[dict[str, Any]] = []
    other_props = [
        (float(p["pos"][0]), float(p["pos"][2]))
        for p in (sector.get("props") or ())
        if isinstance(p, dict) and v0215._get_asset_type(p) in ("prop_vn_sidewalk_awning_stall", "prop_vn_shop_signboard_cluster")
        and isinstance(p.get("pos"), (list, tuple)) and len(p["pos"]) >= 3
    ]
    for pr in sector.get("props") or ():
        if not (isinstance(pr, dict) and v0215._get_asset_type(pr) in ("prop_vn_sidewalk_awning_stall", "prop_vn_shop_signboard_cluster") and pr.get("pos")):
            kept.append(pr)
            continue
        at = v0215._get_asset_type(pr)
        px, pz, pyaw, sc, _ = v0215._item_xz_yaw_scale(pr)
        too_close = any(abs(px - tx) < 3.2 and abs(pz - tz) < 3.2 and math.hypot(px - tx, pz - tz) < 3.2 for tx, tz in ctx.tree_pts)
        if not too_close:
            kept.append(pr)
            continue
        sm, lm = ctx.cor.to_slat(px, pz)
        moved = False
        for ds in (4.5, -4.5, 6.5, -6.5, 9.0, -9.0):
            nx, nz = ctx.cor.xz(sm + ds, lm)
            nyaw = round(wrap_pi(ctx.cor.yaw_at(sm + ds) - (1.0 if lm >= 0.0 else -1.0) * (math.pi * 0.5)), 4)
            if ctx.can_place_prop(nx, nz, nyaw, at, sc, [(ox, oz) for ox, oz in other_props if math.hypot(ox - px, oz - pz) > 0.2], min_prop_gap=3.5):
                pr["pos"] = [r2(nx), r2(float(ctx.dem_y(nx, nz)) - 0.02), r2(nz)]
                pr["yaw_rad"] = nyaw
                pr["s_m"] = r2(sm + ds)
                pr["lateral_m"] = r2(lm)
                kept.append(pr)
                other_props.append((nx, nz))
                shifted += 1
                moved = True
                break
        if not moved:
            removed += 1
    sector["props"] = kept
    return shifted, removed


def _calc_km01_tris(sector: dict[str, Any], tris_map: dict[str, int]) -> tuple[int, int]:
    bt = sum(
        tris_map.get(v0215._get_asset_type(b), 0)
        for b in (sector.get("buildings") or ())
        if isinstance(b, dict) and float(b.get("s_m", 9999.0)) < 1250.0
    )
    ft = sum(
        tris_map.get(v0215._get_asset_type(f), 0)
        for f in (sector.get("foliage") or ())
        if isinstance(f, dict) and float(f.get("s_m", 9999.0)) < 1250.0
    )
    return bt, ft


def _calc_s_band_tris(sector: dict[str, Any], tris_map: dict[str, int], s0: float, s1: float) -> tuple[int, int]:
    bt = sum(
        tris_map.get(v0215._get_asset_type(b), 0)
        for b in (sector.get("buildings") or ())
        if isinstance(b, dict) and s0 <= float(b.get("s_m", -1.0)) <= s1
    )
    ft = sum(
        tris_map.get(v0215._get_asset_type(f), 0)
        for f in (sector.get("foliage") or ())
        if isinstance(f, dict) and s0 <= float(f.get("s_m", -1.0)) <= s1
    )
    return bt, ft


# ==============================================================================
# SECTOR 1: seg_01_tphcm_bxmd.json (0.00 - 5.20 km)
# ==============================================================================
def overhaul_seg01(
    aabbs: dict[str, tuple[float, float, float, float]],
    tris_map: dict[str, int],
    max_y_map: dict[str, float],
    dry_run: bool,
) -> dict[str, Any]:
    sector = json.load(open(SEG01_PATH, "r", encoding="utf-8"))
    before_stats = _sector_snapshot_stats(sector, tris_map)
    s400_before = sum(_calc_s_band_tris(sector, tris_map, 400.0, 1220.0))
    ba_before = sum(_calc_s_band_tris(sector, tris_map, 1220.0, 1980.0))
    frozen_before = {k: _sha_obj(sector.get(k)) for k in FROZEN_KEYS}
    frozen_props_before = _sha_obj([p for p in (sector.get("props") or ()) if _is_frozen_prop(p)])

    _strip_v0225(sector)
    ctx = SectorContext(sector, aabbs)

    # P2-1: QA-V0215-P2-04 — seat port trailer convoy flush onto lot_km03_port_inner_s (y=3.08, all 5 OBB pts inside)
    # P2-6: QA-V0225-R1-P2-02 — shift seg_01 s=1564 prop_vn_billboard_truss -5.0 m South clear of s=1578 awning
    # SCEN-v0.2.25-P1-01: thin 8 redundant back-yard parked vehicle duplicates in s=2392..2816 (never touches seated trailer!)
    p2_trailer_fixed = False
    p2_billboard_fixed = False
    kept_s1_props: list[dict[str, Any]] = []
    for pr in sector.get("props") or ():
        if not isinstance(pr, dict) or not pr.get("pos"):
            kept_s1_props.append(pr)
            continue
        pat = v0215._get_asset_type(pr)
        px, pz = float(pr["pos"][0]), float(pr["pos"][2])
        if pat in ("prop_vn_motorbike_row", "prop_vn_parking_suv_pickup", "prop_vn_parking_car_sedan", "prop_vn_port_trailer_convoy", "prop_vn_parked_container_tractor", "prop_vn_reach_stacker_port") and any(
            math.hypot(px - rx, pz - rz) < 0.6 for rx, rz in SEG01_REDUNDANT_VEH_XZ
        ):
            continue
        if pat == "prop_vn_port_trailer_convoy":
            if math.hypot(px - SEG01_PORT_TRAILER_SRC[0], pz - SEG01_PORT_TRAILER_SRC[1]) < 0.5:
                nx, ny, nz = SEG01_PORT_TRAILER_DST
                pr["pos"] = [r2(nx), r2(ny), r2(nz)]
                pr["s_m"] = r2(ctx.cor.to_slat(nx, nz)[0])
                p2_trailer_fixed = True
            elif math.hypot(px - SEG01_PORT_TRAILER_DST[0], pz - SEG01_PORT_TRAILER_DST[2]) < 0.2:
                p2_trailer_fixed = True
        elif pat == "prop_vn_billboard_truss":
            sm_b, lm_b = ctx.cor.to_slat(px, pz)
            if math.hypot(px - SEG01_BILLBOARD_SRC_XZ[0], pz - SEG01_BILLBOARD_SRC_XZ[1]) < 0.6:
                nx, nz = ctx.cor.xz(sm_b - 5.0, lm_b)
                pr["pos"] = [r2(nx), r2(float(ctx.dem_y(nx, nz)) - 0.04), r2(nz)]
                pr["s_m"] = r2(sm_b - 5.0)
                p2_billboard_fixed = True
            elif 1557.0 <= sm_b <= 1561.5 and 22.0 <= lm_b <= 30.0:
                p2_billboard_fixed = True
        kept_s1_props.append(pr)
    sector["props"] = kept_s1_props

    # Demote rear-setback/container-yard Belt-1 buildings (|lat| >= 31.5 m) in Tan Van / Port (s=2250..2950) BEFORE P2-2 DEM seating (100% 2-run idempotent!)
    for b in sector.get("buildings") or ():
        if isinstance(b, dict) and b.get("pos") and int(b.get("belt", 1)) == 1:
            sm_b, lm_b = ctx.cor.to_slat(float(b["pos"][0]), float(b["pos"][2]))
            if 2250.0 <= sm_b <= 2950.0 and abs(lm_b) >= 31.5:
                b["belt"] = 2

    # P2-2: BUG-V021-P2-02 — seat elevated Belt 2-3 buildings onto local DEM (outside flat_terrace, rivers & hero pads)
    p2_seated_cnt = 0
    for b in sector.get("buildings") or ():
        if not isinstance(b, dict) or not b.get("pos") or int(b.get("belt", 1)) < 2:
            continue
        x, y, z = float(b["pos"][0]), float(b["pos"][1]), float(b["pos"][2])
        if not _pts_clear_polys([(x, z)], ctx.flat_lots, 0.5) or not _pts_clear_polys([(x, z)], ctx.rivers, 2.0):
            continue
        if any(math.hypot(x - hx, z - hz) <= hr + 4.0 for hx, hz, hr in ctx.hero_pads):
            continue
        dy_c = float(ctx.dem_y(x, z))
        if y > dy_c + 0.10:
            at = v0215._get_asset_type(b)
            bb = aabbs.get(at, (-6.0, 6.0, -5.0, 5.0))
            _, _, yw, sx, sz = v0215._item_xz_yaw_scale(b)
            obb = v0215.godot_obb_xz(x, z, bb, yw, sx, sz)
            b["pos"][1] = ctx.seat_y(x, z, obb, belt=2)
            p2_seated_cnt += 1

    # Km 01 (s = 400..1,220 m) & Binh An (s = 1,220..1,980 m) Wave 3 Prim Guard:
    # Brings XLHN s=650m Sunset <= 322k & Binh An s=1360m Day/Sunset <= 322k Prims!
    bldgs = sector["buildings"]
    merged_del: set[int] = set()
    k1_trimmed = 0
    ba_b2_downgraded = 0
    for idx, b in enumerate(bldgs):
        if not isinstance(b, dict) or not b.get("pos") or int(b.get("belt", 1)) != 2:
            continue
        at = v0215._get_asset_type(b)
        x, z = float(b["pos"][0]), float(b["pos"][2])
        sm, lm = ctx.cor.to_slat(x, z)
        if at in ("kit_vn_alley_shophouse_row_a", "kit_vn_alley_shophouse_row_b"):
            if (520.0 <= sm <= 1250.0) or (400.0 <= sm < 520.0 and abs(lm) >= 58.0 and (_shash("seg01_k1_trim", x, z) % 100) < 74):
                merged_del.add(idx)
                ctx.bldg_obbs.pop(idx, None)
                k1_trimmed += 1
            elif 1250.0 < sm <= 1980.0:
                if abs(lm) >= 62.0:
                    merged_del.add(idx)
                    ctx.bldg_obbs.pop(idx, None)
                    k1_trimmed += 1
                else:
                    # Compact 412-tri Belt-2 neighborhood block (saves -554..-580 tris each!)
                    _, _, yw, _, _ = v0215._item_xz_yaw_scale(b)
                    obb = ctx.can_place_building(x, z, yw, "kit_vn_belt2_neighborhood_block", 0.85, 0.85, ignore_ids=merged_del | {idx}, min_road=2.0, min_sw=0.0, check_all_lots=False, pad_bldg=0.10)
                    if obb is not None:
                        v0215._set_asset_type(b, "kit_vn_belt2_neighborhood_block")
                        b["scale"] = [0.85, 1.0, 0.85]
                        ctx.bldg_obbs[idx] = (x, z, obb)
                        ba_b2_downgraded += 1
                    else:
                        merged_del.add(idx)
                        ctx.bldg_obbs.pop(idx, None)
                        k1_trimmed += 1
            elif 1980.0 < sm <= 3550.0 and abs(lm) >= 55.0:
                # SCEN-v0.2.25-P1-01: trim deeply occluded Belt-2 alley duplicates behind Belt-1 & 5-high container stacks
                merged_del.add(idx)
                ctx.bldg_obbs.pop(idx, None)
                k1_trimmed += 1
        elif at == "kit_vn_belt2_neighborhood_block":
            if 520.0 <= sm <= 1250.0 and abs(lm) >= 62.0 and (_shash("seg01_k1_nbtrim", x, z) % 100) < 72:
                merged_del.add(idx)
                ctx.bldg_obbs.pop(idx, None)
                k1_trimmed += 1
            elif 1250.0 < sm <= 1760.0 and abs(lm) >= 68.0 and (_shash("seg01_ba_nbtrim", x, z) % 100) < 88:
                merged_del.add(idx)
                ctx.bldg_obbs.pop(idx, None)
                k1_trimmed += 1
            elif 2250.0 <= sm <= 3050.0 and abs(lm) >= 68.0 and (_shash("seg01_tv_nbtrim", x, z) % 100) < 75:
                merged_del.add(idx)
                ctx.bldg_obbs.pop(idx, None)
                k1_trimmed += 1
        elif at == "kit_vn_kcn_warehouse_twin":
            if (1220.0 <= sm <= 1980.0 and abs(lm) >= 62.0) or (2850.0 <= sm <= 3550.0 and abs(lm) >= 58.0):
                merged_del.add(idx)
                ctx.bldg_obbs.pop(idx, None)
                k1_trimmed += 1

    # Full-corridor (s = 520..5,180 m) Step 1: Swap ALL high-poly row_3u_a/b (3,260-3,298t) -> sleeker Rev 6.6!
    k1_row3u_swapped = 0
    for idx, b in enumerate(bldgs):
        if idx in merged_del or not isinstance(b, dict) or not b.get("pos") or int(b.get("belt", 1)) > 2:
            continue
        at = v0215._get_asset_type(b)
        if at not in ("kit_vn_shophouse_row_3u_a", "kit_vn_shophouse_row_3u_b"):
            continue
        x, z, yw, _, _ = v0215._item_xz_yaw_scale(b)
        sm, _ = ctx.cor.to_slat(x, z)
        if not (520.0 <= sm <= 5180.0):
            continue
        is_cu = math.hypot(x - SEG01_CLOSEUP_SHOP_XZ[0], z - SEG01_CLOSEUP_SHOP_XZ[1]) < 18.0
        h = _shash("seg01_k1_r3u", x, z)
        if 1250.0 <= sm <= 1800.0:
            cands = ("kit_vn_eatery_com_binh_dan", "kit_vn_ql1a_highway_showroom")
        elif sm > 1800.0:
            cands = ("kit_vn_ql1a_highway_showroom", "kit_vn_shophouse_row_4u_low")
        elif is_cu:
            cands = ("kit_vn_urban_shophouse_row_a", "kit_vn_ql1a_highway_showroom", "kit_vn_shophouse_row_4u_low")
        elif (h % 3) == 0:
            cands = ("kit_vn_ql1a_highway_showroom", "kit_vn_shophouse_row_4u_low", "kit_vn_urban_shophouse_row_a")
        elif (h % 3) == 1:
            cands = ("kit_vn_shophouse_row_4u_low", "kit_vn_ql1a_highway_showroom", "kit_vn_urban_shophouse_row_a")
        else:
            cands = ("kit_vn_urban_shophouse_row_a", "kit_vn_ql1a_highway_showroom", "kit_vn_shophouse_row_4u_low")
        for tgt in cands:
            obb = ctx.can_place_building(x, z, yw, tgt, 1.0, 1.0, ignore_ids=merged_del | {idx}, min_road=2.0, min_sw=0.2, check_all_lots=False, pad_bldg=0.10)
            if obb is not None:
                v0215._set_asset_type(b, tgt)
                b["scale"] = [1.0, 1.0, 1.0]
                b["tint_rgb"] = _make_tint_arch(x, z, tgt)
                b["use_detail_normal"] = True
                ctx.bldg_obbs[idx] = (x, z, obb)
                k1_row3u_swapped += 1
                break

    # Km 01 (s = 450..1,050 m) Step 2: Swap Belt-1 townhouse_b (1,856t) -> sleek Rev 6.6 1f_tin (740t) / eatery (348t) / cafe (748t)
    k1_thb_swapped = 0
    for idx, b in enumerate(bldgs):
        if idx in merged_del or not isinstance(b, dict) or not b.get("pos") or int(b.get("belt", 1)) != 1:
            continue
        at = v0215._get_asset_type(b)
        if at != "kit_vn_townhouse_b":
            continue
        x, z, yw, _, _ = v0215._item_xz_yaw_scale(b)
        sm, _ = ctx.cor.to_slat(x, z)
        if not (450.0 <= sm <= 1050.0) or math.hypot(x - SEG01_CLOSEUP_SHOP_XZ[0], z - SEG01_CLOSEUP_SHOP_XZ[1]) < 18.0:
            continue
        h = _shash("seg01_k1_thb", x, z)
        if (h % 100) >= 82:
            continue
        thb_pool = ("kit_vn_eatery_com_binh_dan", "kit_vn_shophouse_1f_tin", "kit_vn_corner_cafe")
        cands = [thb_pool[(h + k) % 3] for k in range(3)]
        placed_thb = False
        for tgt in cands:
            for sc_try in (1.0, 0.90, 0.80):
                obb = ctx.can_place_building(x, z, yw, tgt, sc_try, sc_try, ignore_ids=merged_del | {idx}, min_road=2.0, min_sw=0.2, check_all_lots=False, pad_bldg=0.05)
                if obb is not None:
                    v0215._set_asset_type(b, tgt)
                    b["scale"] = [sc_try, 1.0, sc_try]
                    b["tint_rgb"] = _make_tint_arch(x, z, tgt)
                    b["use_detail_normal"] = True
                    ctx.bldg_obbs[idx] = (x, z, obb)
                    k1_thb_swapped += 1
                    placed_thb = True
                    break
            if placed_thb:
                break

    # Km 01 (s < 1,250 m) Prim-Neutral Pair Merging (converge to fixed point so Run 2 merges 0!)
    narrow_src = frozenset({"kit_vn_townhouse_a", "kit_vn_townhouse_b", "kit_vn_townhouse_c", "kit_vn_shophouse_1f_tin"})
    k1_merged = 0
    for _pass in range(4):
        k1_cands: list[tuple[int, float, float, float, float, float, str]] = []
        for idx, b in enumerate(bldgs):
            if idx in merged_del or not isinstance(b, dict) or not b.get("pos") or int(b.get("belt", 1)) != 1:
                continue
            at = v0215._get_asset_type(b)
            if at not in narrow_src:
                continue
            x, z, yw, _, _ = v0215._item_xz_yaw_scale(b)
            sm, lm = ctx.cor.to_slat(x, z)
            if sm >= 1230.0 or math.hypot(x - SEG01_CLOSEUP_SHOP_XZ[0], z - SEG01_CLOSEUP_SHOP_XZ[1]) < 18.0:
                continue
            # Idempotency guard: never pair-merge buildings placed by k1_thb above!
            if 450.0 <= sm <= 1050.0 and at == "kit_vn_shophouse_1f_tin" and (_shash("seg01_k1_thb", x, z) % 100) < 82:
                continue
            k1_cands.append((idx, sm, lm, x, z, yw, at))
        k1_cands.sort(key=lambda r: (1 if r[2] >= 0.0 else -1, r[1]))
        used_pair: set[int] = set()
        pass_merged = 0
        for ci in range(len(k1_cands) - 1):
            i0, s0, l0, x0, z0, y0, at0 = k1_cands[ci]
            i1, s1, l1, x1, z1, y1, at1 = k1_cands[ci + 1]
            if i0 in used_pair or i1 in used_pair:
                continue
            if (l0 >= 0.0) != (l1 >= 0.0) or abs(l0 - l1) > 4.5 or not (8.5 <= math.hypot(x1 - x0, z1 - z0) <= 18.5):
                continue
            if abs(wrap_pi(y0 - y1)) > 0.25:
                continue
            if (_shash("seg01_k1_pair", x0, z0) % 100) >= 62:
                continue
            mx, mz = 0.5 * (x0 + x1), 0.5 * (z0 + z1)
            ms, ml = ctx.cor.to_slat(mx, mz)
            side = 1 if ml >= 0.0 else -1
            myaw = round(wrap_pi(ctx.cor.yaw_at(ms) - float(side) * (math.pi * 0.5)), 4)
            pair_tris = tris_map.get(at0, 800) + tris_map.get(at1, 800)
            pref = (
                ("kit_vn_urban_shophouse_row_a", "kit_vn_urban_shophouse_row_b", "kit_vn_ql1a_highway_showroom")
                if pair_tris >= 2400 else ("kit_vn_ql1a_highway_showroom", "kit_vn_urban_shophouse_row_a")
            )
            t_asset = pref[_shash("seg01_k1_tgt", mx, mz) % len(pref)]
            obb = ctx.can_place_building(mx, mz, myaw, t_asset, 1.0, 1.0, ignore_ids=merged_del | {i0, i1}, min_road=2.2, min_sw=0.4, check_all_lots=False, pad_bldg=0.25)
            if obb is not None:
                v0215._set_asset_type(bldgs[i0], t_asset)
                bldgs[i0]["pos"] = [r2(mx), ctx.seat_y(mx, mz, obb, belt=1), r2(mz)]
                bldgs[i0]["yaw_rad"] = myaw
                bldgs[i0]["s_m"] = r2(ms)
                bldgs[i0]["lateral_m"] = r2(ml)
                bldgs[i0]["scale"] = [1.0, 1.0, 1.0]
                bldgs[i0]["tint_rgb"] = _make_tint_arch(mx, mz, t_asset)
                bldgs[i0]["use_detail_normal"] = True
                ctx.bldg_obbs[i0] = (mx, mz, obb)
                ctx.bldg_obbs.pop(i1, None)
                merged_del.add(i1)
                used_pair.update((i0, i1))
                k1_merged += 1
                pass_merged += 1
        if pass_merged == 0:
            break

    # In-place Rev 6.6 building swaps across seg_01 (spatial-hash idempotent; enriches Shots 01-04 visibly!)
    tracker = FacadeDiversityTracker()
    b2_swap_src = frozenset({"kit_vn_alley_shophouse_row_a", "kit_vn_alley_shophouse_row_b", "kit_vn_belt2_neighborhood_block"})
    b1_swap_src = frozenset({
        "kit_vn_townhouse_a", "kit_vn_townhouse_b", "kit_vn_townhouse_c",
        "kit_vn_shophouse_1f_tin", "kit_vn_house_2f_thai_roof", "kit_vn_house_3f_shutter",
        "kit_vn_corner_house_concrete", "kit_vn_lube_parts_shop", "kit_vn_westbank_yard_office",
        "kit_vn_cafe_2f_green", "kit_vn_corner_cafe", "kit_vn_shop_steel_depot", "kit_vn_hydraulic_shop_yellow",
    })
    s1_swaps = 0
    for idx, b in enumerate(bldgs):
        if idx in merged_del or not isinstance(b, dict) or not b.get("pos"):
            continue
        at = v0215._get_asset_type(b)
        x, z, yw, sx, sz = v0215._item_xz_yaw_scale(b)
        sm, lm = ctx.cor.to_slat(x, z)
        belt = int(b.get("belt", 1))
        side = 1 if lm >= 0.0 else -1
        h = _shash("seg01_swap", x, z, str(belt))
        pool: tuple[str, ...] = ()
        if belt == 1 and at in b1_swap_src:
            if 450.0 <= sm <= 1050.0 and at in ("kit_vn_shophouse_1f_tin", "kit_vn_corner_cafe") and (_shash("seg01_k1_thb", x, z) % 100) < 82:
                continue  # Idempotency guard: preserve Wave 3 k1_thb low-poly Rev 6.6 replacements!
            if 660.0 <= sm < 1250.0 and math.hypot(x - SEG01_CLOSEUP_SHOP_XZ[0], z - SEG01_CLOSEUP_SHOP_XZ[1]) >= 18.0 and (at == "kit_vn_townhouse_b" or (h % 100) < 55):
                # Visible Shot 01 XLHN Belt-1 upgrades (showroom 1278t / row_a 1944t — well inside Km 01 prim budget!)
                pool = ("kit_vn_ql1a_highway_showroom", "kit_vn_urban_shophouse_row_a", "kit_vn_ql1a_highway_showroom")
            elif 1250.0 <= sm <= 1750.0 and (_shash("seg01_ba_b1", x, z) % 100) < 82:
                # Binh An prim-disciplined Belt-1 frontage (eatery 348t / 1f_tin 740t / showroom 1278t -> keeps s=1360 Sunset <= 325k!)
                pool = ("kit_vn_eatery_com_binh_dan", "kit_vn_eatery_com_binh_dan", "kit_vn_ql1a_highway_showroom")
            elif 1750.0 < sm <= 2950.0 and (h % 100) < 62:
                # SCEN-v0.2.25-P1-01: keep Tan Van / Port Belt-1 frontage crisp & sleek (0 heavy 2.2-2.4k row_b/ql20_row_a!)
                pool = ("kit_vn_ql1a_highway_showroom", "kit_vn_eatery_com_binh_dan", "kit_vn_urban_shophouse_row_a")
            elif 2950.0 < sm <= 3750.0 and (h % 100) < 85:
                # Shot 04 Tan Van -> Cau Song Dong Nai approach: sleek showroom/row_a/eatery (no heavy 2.18k row_b x2 shadow!)
                pool = ("kit_vn_ql1a_highway_showroom", "kit_vn_eatery_com_binh_dan", "kit_vn_urban_shophouse_row_a")
            elif sm > 3750.0 and (h % 100) < 65:
                pool = ("kit_vn_ql1a_highway_showroom", "kit_vn_urban_shophouse_row_a", "kit_vn_urban_shophouse_row_b")
        elif belt == 2 and at in b2_swap_src:
            if sm < 1220.0 and at != "kit_vn_belt2_neighborhood_block" and (h % 100) < 20:
                pool = ("kit_vn_eatery_com_binh_dan", "kit_vn_ql1a_highway_showroom")
            elif sm > 3550.0 and (h % 100) < 72:
                pool = ("kit_vn_ql1a_highway_showroom", "kit_vn_kcn_rev66_factory_complex", "kit_vn_urban_shophouse_row_a")
        if not pool:
            continue
        tint = _make_tint_arch(x, z, str(h & 0xFFFF))
        cand_order = [tracker.pick_diverse_asset((belt, side), pool, h % len(pool), tint, record=False)] + [a for a in pool]
        for tgt in dict.fromkeys(cand_order):
            cand_yaw = yw
            obb = ctx.can_place_building(x, z, cand_yaw, tgt, 1.0, 1.0, ignore_ids=merged_del | {idx}, min_road=2.2, min_sw=0.4 if belt == 1 else 0.0, check_all_lots=False, pad_bldg=0.18 if belt == 1 else 0.30)
            if obb is not None:
                v0215._set_asset_type(b, tgt)
                b["scale"] = [1.0, 1.0, 1.0]
                b["tint_rgb"] = tint
                b["use_detail_normal"] = True
                ctx.bldg_obbs[idx] = (x, z, obb)
                tracker.record((belt, side), tgt, tint)
                s1_swaps += 1
                break

    if merged_del:
        sector["buildings"] = [b for idx, b in enumerate(bldgs) if idx not in merged_del]
        ctx.rebuild_bldg_obbs()

    # Wave 3: Trim deeply occluded behind-building hill_grove/trees in XLHN (400..1220) & Binh An (1220..1980),
    # and convert remaining hill_grove -> lower-poly 252-tri macro_jungle_carpet!
    s1_carpet_conv = 0
    s1_fol_trimmed = 0
    kept_s1_fol: list[dict[str, Any]] = []
    for f in sector.get("foliage") or ():
        if not isinstance(f, dict) or not f.get("pos"):
            kept_s1_fol.append(f)
            continue
        at = v0215._get_asset_type(f)
        x, z = float(f["pos"][0]), float(f["pos"][2])
        sm, lm = ctx.cor.to_slat(x, z)
        if at == "forest_vn_hill_grove" and 400.0 <= sm <= 1220.0 and abs(lm) >= 60.0 and (_shash("seg01_k1_ftrim", x, z) % 100) < 68:
            s1_fol_trimmed += 1
            continue
        if (at == "forest_vn_hill_grove" or at.startswith("tree_")) and 1220.0 <= sm <= 1980.0 and abs(lm) >= 58.0:
            ba_f_pct = 64 if sm <= 1760.0 else 42
            if (_shash("seg01_ba_ftrim", x, z) % 100) < ba_f_pct:
                s1_fol_trimmed += 1
                continue
        if at == "forest_vn_hill_grove" and 1800.0 <= sm <= 3550.0 and abs(lm) >= 58.0 and (_shash("seg01_tv_ftrim", x, z) % 100) < 62:
            s1_fol_trimmed += 1
            continue
        if at == "forest_vn_hill_grove":
            h = _shash("seg01_carpet", x, z)
            low_poly_zone = (1220.0 <= sm <= 3550.0 and abs(lm) >= 50.0)
            if (low_poly_zone or (abs(lm) >= 56.0 and (h % 100) < 42)) and ctx.road_full.min_clearance(x, z) >= 24.0 and _pts_clear_polys([(x, z)], ctx.rivers, 16.0):
                v0215._set_asset_type(f, "forest_vn_macro_jungle_carpet")
                f["scale"] = [0.95, 0.95, 0.95]
                s1_carpet_conv += 1
        kept_s1_fol.append(f)
    sector["foliage"] = kept_s1_fol

    # Universal Wave 3 QA-V0225-R1-P1-03 passes (BEFORE additive foliage/props for 100% 2-run idempotency!)
    ac_rm, ac_sn = _sync_rooftop_ac_props(sector, ctx, max_y_map)
    tb_rel, tb_rm = _clear_trees_from_buildings(sector, ctx)

    # Build Landuse zones FIRST (34 -> ~116) so urban/industrial polygons are enforced during foliage scatter!
    lu_specs_s1: list[tuple[float, float, int, float, float, str]] = []
    lu_kinds_s1 = ("laterite_dirt", "gravel_yard", "urban", "green", "laterite_dirt", "industrial", "dry_meadow", "gravel_yard")
    s_cur, k_lu = 120.0, 0
    while s_cur <= 5080.0:
        s_end = min(s_cur + 94.0, 5165.0)
        if not (3540.0 <= s_cur <= 4210.0):
            for side in (-1, 1):
                kind = lu_kinds_s1[(k_lu + (3 if side > 0 else 0)) % len(lu_kinds_s1)]
                # Keep urban/industrial behind 32m so roadside grass verges stay lush and never conflict!
                lat_in = 14.0 if kind in ("laterite_dirt", "gravel_yard", "green", "dry_meadow") else 32.0
                lat_out = 38.0 if kind in ("laterite_dirt", "gravel_yard") else 86.0
                lu_specs_s1.append((s_cur, s_end, side, lat_in, lat_out, kind))
        s_cur += 102.0
        k_lu += 1
    new_lu = _add_landuse_strips(ctx, lu_specs_s1, s_excl=((3555.0, 4210.0),), tag_prefix="lu_s01_v0225")
    ctx.urban_ind_lu.extend(_extract_poly_bboxes(new_lu, lambda z: str(z.get("group") or z.get("kind") or "").lower() in ("urban", "industrial")))

    # Additive foliage (v0225_tag) — SCEN-v0.2.25-P1-01 prim-balanced across ALL of seg_01 (lean in 2020..3535 port/Tan Van frustum, lush low-poly 92-120t in BXMD 60..520 & Bo Dong 4050..5155!)
    rng = random.Random(20262501)
    ex_fol = _collect_existing_fol_pts(sector)
    bridge_excl = ((3545.0, 4220.0), (4550.0, 4975.0))
    new_fol: list[dict[str, Any]] = []
    s1_light_shrubs = ("shrub_vn_bougainvillea", "shrub_vn_highway_hedge", "shrub_vn_pass_verge_ferns_strip", "shrub_vn_rubber_understory_strip")
    s1_ultra_light = ("shrub_vn_bougainvillea", "shrub_vn_highway_hedge")
    # 0. BXMD & XLHN start green slopes (60..520, behind s=650 camera — ultra-light 92-120t bougainvillea/hedge, belt=2/3!)
    new_fol += _scatter_foliage_band(ctx, rng, ex_fol, (60.0, 520.0), (-1, 1), (18.0, 155.0), 4.0,
                                     s1_ultra_light, 225, (), min_gap=2.2, min_road=2.2, min_sw=0.6)
    # 1. Suoi Tien / Binh An green flank (s=1055..1480, lat=+14..+48 — low-poly hedges/bougainvillea/ferns!)
    new_fol += _scatter_foliage_band(ctx, rng, ex_fol, (1055.0, 1480.0), (1,), (14.5, 48.0), 14.0,
                                     ("shrub_vn_highway_hedge", "shrub_vn_bougainvillea", "shrub_vn_pass_verge_ferns_strip"), 28, bridge_excl, min_gap=3.4, min_road=2.0, min_sw=0.55)
    # 1b. XLHN Km 01 outer green slopes & non-urban pockets (|lat|=31..55 m)
    new_fol += _scatter_foliage_band(ctx, rng, ex_fol, (520.0, 1220.0), (-1, 1), (31.0, 56.0), 18.0,
                                     s1_ultra_light, 18, bridge_excl, min_gap=3.6, min_road=2.0, min_sw=0.55)
    # 2. Binh An (1250..2020) — low-poly roadside shrubs (92-180t)
    new_fol += _scatter_foliage_band(ctx, rng, ex_fol, (1250.0, 2020.0), (-1, 1), (13.5, 44.0), 15.0,
                                     s1_light_shrubs, 60, bridge_excl, min_gap=3.8, min_road=2.0, min_sw=0.55)
    # 2b. Tan Van & Port (2020..3535) — lean crisp roadside verges ONLY (92-120t bougainvillea/hedge, keeping s=2280..2900 <= 322k Prims!)
    new_fol += _scatter_foliage_band(ctx, rng, ex_fol, (2020.0, 3535.0), (-1, 1), (13.5, 42.0), 14.0,
                                     s1_ultra_light, 110, bridge_excl, min_gap=4.0, min_road=2.0, min_sw=0.55)
    # 3. Bo Dong & Nga Tu Vung Tau approaches (4120..5155) — lush low-poly roadside verges (keeps total fol ~1,535 & VRAM < 260 MB!)
    new_fol += _scatter_foliage_band(ctx, rng, ex_fol, (4120.0, 5155.0), (-1, 1), (13.5, 62.0), 4.2,
                                     s1_ultra_light, 235, bridge_excl, min_gap=2.2, min_road=2.0, min_sw=0.55)
    # 4. Belt 2-3 Macro Jungle Carpets (252t — lean in 2020..3535, lush on Bo Dong / riverbanks 4050..5140!)
    new_fol += _scatter_foliage_band(ctx, rng, ex_fol, (2020.0, 3535.0), (-1, 1), (52.0, 175.0), 42.0,
                                     ("forest_vn_macro_jungle_carpet",), 32, (), min_gap=18.0, min_road=8.0, min_sw=2.5, scale_rng=(0.90, 1.12))
    new_fol += _scatter_foliage_band(ctx, rng, ex_fol, (4050.0, 5140.0), (-1, 1), (40.0, 175.0), 10.5,
                                     ("forest_vn_macro_jungle_carpet",), 80, (), min_gap=9.0, min_road=7.5, min_sw=2.5, scale_rng=(0.90, 1.12))
    # 5. Outer green-belt ultra-light 92-120t bougainvillea/hedge along Bo Dong & outer riverbanks (4050..5140, belt=2/3, 0 shadows!)
    new_fol += _scatter_foliage_band(ctx, rng, ex_fol, (4050.0, 5140.0), (-1, 1), (22.0, 165.0), 3.8,
                                     s1_ultra_light, 275, (), min_gap=2.2, min_road=2.4, min_sw=0.7, scale_rng=(0.90, 1.14))

    # Refresh tree positions BEFORE placing new street props so stalls/signboards stay >= 3.6 m from all trees!
    ctx.refresh_tree_pts(new_fol)
    new_props = _scatter_street_props(
        ctx, rng,
        s_spans=((650.0, 1240.0), (1250.0, 1680.0), (2080.0, 2550.0), (3150.0, 3530.0), (4230.0, 5140.0)),
        targets={"prop_vn_shop_signboard_cluster": 34, "prop_vn_sidewalk_awning_stall": 16, "prop_vn_sidewalk_clutter_pots": 14},
        s_excl=bridge_excl,
    )

    sector["foliage"].extend(new_fol)
    sector["props"].extend(new_props)
    sector["landuse_zones"].extend(new_lu)
    ts_sh, ts_rm = _clear_stalls_from_trees(sector, ctx)

    # SCEN-v0.2.25-P1-01 Foliage Belt Unification across ALL of seg_01 (s >= 0):
    # Demote all forests/shrubs/foliage everywhere & trees with |lat| >= 20 m to belt 2/3 -> drops s=650..2900 PSSM shadow prims & DC buckets!
    for f in sector["foliage"]:
        if not isinstance(f, dict) or not f.get("pos"):
            continue
        sm, lm = ctx.cor.to_slat(float(f["pos"][0]), float(f["pos"][2]))
        at = v0215._get_asset_type(f)
        alat = abs(lm)
        if at.startswith(("forest_", "shrub_", "foliage_")) or alat >= 20.0:
            f["belt"] = 3 if alat >= 95.0 else 2
        else:
            f["belt"] = 1

    # Verify Km 01, Binh An & Tan Van/Port prim discipline + Suite 41 floors!
    km01_b_after, km01_f_after = _calc_km01_tris(sector, tris_map)
    km01_before_tot = before_stats["km01_b_tris"] + before_stats["km01_f_tris"]
    km01_after_tot = km01_b_after + km01_f_after
    s400_after = sum(_calc_s_band_tris(sector, tris_map, 400.0, 1220.0))
    ba_after = sum(_calc_s_band_tris(sector, tris_map, 1220.0, 1980.0))
    tv_after = sum(_calc_s_band_tris(sector, tris_map, 1800.0, 2950.0))
    if km01_after_tot > 250000:
        raise AssertionError(f"seg_01 Km 01 tris {km01_after_tot} > 250,000 target!")
    if s400_after > 128000:
        raise AssertionError(f"seg_01 XLHN (400..1220) tris {s400_after} > 128,000 target!")
    if ba_after > 195000:
        raise AssertionError(f"seg_01 Binh An (1220..1980) tris {ba_after} > 195,000 Wave 3 target!")
    if tv_after > 165000:
        raise AssertionError(f"seg_01 Tan Van/Port (1800..2950) tris {tv_after} > 165,000 SCEN-P1-01 target!")
    after_stats_chk = _sector_snapshot_stats(sector, tris_map)
    if after_stats_chk["fol"] < 1500 or after_stats_chk["stage21_total"] < 80:
        raise AssertionError(f"seg_01 Suite 41 floor breached: fol={after_stats_chk['fol']} (<1500) stage21={after_stats_chk['stage21_total']} (<80)")

    v_audit = _verify_sector(sector, aabbs, max_y_map, frozen_before, frozen_props_before, "n_ml_5200")
    if not dry_run:
        _atomic_write_json(SEG01_PATH, sector)
    return {
        "sector": "seg_01", "before": before_stats, "after": _sector_snapshot_stats(sector, tris_map),
        "p2_trailer_fixed": p2_trailer_fixed, "p2_billboard_fixed": p2_billboard_fixed, "p2_seated_b23": p2_seated_cnt,
        "k1_trimmed": k1_trimmed, "ba_b2_downgraded": ba_b2_downgraded,
        "k1_row3u_swapped": k1_row3u_swapped, "k1_thb_swapped": k1_thb_swapped,
        "k1_pairs_merged": k1_merged, "bldg_swaps": s1_swaps, "carpet_convs": s1_carpet_conv,
        "fol_trimmed": s1_fol_trimmed, "ac_fix": (ac_rm, ac_sn), "tb_fix": (tb_rel, tb_rm), "ts_fix": (ts_sh, ts_rm),
        "added_fol": len(new_fol), "added_props": len(new_props), "added_lu": len(new_lu),
        "km01_tris_before": km01_before_tot, "km01_tris_after": km01_after_tot,
        "s400_tris": (s400_before, s400_after), "ba_tris": (ba_before, ba_after), "tv_tris": tv_after, "audit": v_audit,
    }


# ==============================================================================
# SECTOR 2: seg_02_bienhoa_daugay.json (5.20 - 8.00 km)
# ==============================================================================
def overhaul_seg02(
    aabbs: dict[str, tuple[float, float, float, float]],
    tris_map: dict[str, int],
    max_y_map: dict[str, float],
    dry_run: bool,
) -> dict[str, Any]:
    sector = json.load(open(SEG02_PATH, "r", encoding="utf-8"))
    before_stats = _sector_snapshot_stats(sector, tris_map)
    frozen_before = {k: _sha_obj(sector.get(k)) for k in FROZEN_KEYS}
    frozen_props_before = _sha_obj([p for p in (sector.get("props") or ()) if _is_frozen_prop(p)])

    _strip_v0225(sector)
    ctx = SectorContext(sector, aabbs)

    # P2-3a: Remove any verge weeds inside or grazing paved_lots
    weed_rm = 0
    kept_fol = []
    for f in sector.get("foliage") or ():
        if isinstance(f, dict) and v0215._get_asset_type(f) == "shrub_vn_toe3_verge_weed_c" and f.get("pos"):
            if not _pts_clear_polys([(float(f["pos"][0]), float(f["pos"][2]))], ctx.all_lots, 1.0):
                weed_rm += 1
                continue
        kept_fol.append(f)
    sector["foliage"] = kept_fol

    bldgs = sector["buildings"]
    del_ids: set[int] = set()

    # 1. Collapse ALL 13 fragmented modular shack clusters (wall_4m + roof + awning + balcony) into cohesive KCN complexes
    wall_idxs = [i for i, b in enumerate(bldgs) if isinstance(b, dict) and v0215._get_asset_type(b) == "kit_toe3_facade_wall_4m"]
    frag_comp_idxs = [i for i, b in enumerate(bldgs) if isinstance(b, dict) and v0215._get_asset_type(b) in FRAG_MODULAR_SET]
    clusters: list[list[int]] = []
    seen_w: set[int] = set()
    for wi in wall_idxs:
        if wi in seen_w:
            continue
        wx, wz = float(bldgs[wi]["pos"][0]), float(bldgs[wi]["pos"][2])
        cl = [wi]
        seen_w.add(wi)
        for wj in wall_idxs:
            if wj in seen_w:
                continue
            if math.hypot(float(bldgs[wj]["pos"][0]) - wx, float(bldgs[wj]["pos"][2]) - wz) < 11.5:
                cl.append(wj)
                seen_w.add(wj)
        clusters.append(cl)
    for fi in frag_comp_idxs:
        del_ids.add(fi)
        ctx.bldg_obbs.pop(fi, None)

    shack_replaced = 0
    for ci, cl in enumerate(clusters):
        anchor_i = cl[0]
        cx = sum(float(bldgs[i]["pos"][0]) for i in cl) / len(cl)
        cz = sum(float(bldgs[i]["pos"][2]) for i in cl) / len(cl)
        sm, lm = ctx.cor.to_slat(cx, cz)
        side = 1 if lm >= 0.0 else -1
        yw = round(wrap_pi(ctx.cor.yaw_at(sm) - float(side) * (math.pi * 0.5)), 4)
        sh_cands = (KCN_COMPLEX_POOL[ci % len(KCN_COMPLEX_POOL)], "kit_vn_ql1a_highway_showroom", "kit_vn_eatery_com_binh_dan")
        placed_sh = False
        for tgt in dict.fromkeys(sh_cands):
            for lat_off in (0.0, 4.0, 8.0, -4.0, 12.0):
                nx, nz = ctx.cor.xz(sm, lm + float(side) * lat_off)
                obb = ctx.can_place_building(nx, nz, yw, tgt, 1.0, 1.0, ignore_ids=del_ids, min_road=2.5, min_sw=0.0, check_all_lots=False, pad_bldg=0.45)
                if obb is not None:
                    del_ids.discard(anchor_i)
                    bldgs[anchor_i] = _make_bldg(tgt, nx, ctx.seat_y(nx, nz, obb, belt=2), nz, yw, sm, lm + float(side) * lat_off, belt=2, tag=False)
                    ctx.bldg_obbs[anchor_i] = (nx, nz, obb)
                    shack_replaced += 1
                    placed_sh = True
                    break
            if placed_sh:
                break

    # 2. Replace 36 of 42 kit_toe3_kcn_factory_wall_gate (keep 6 iconic gates strictly at belt=2!)
    wg_replaced = 0
    wg_removed = 0
    for idx, b in enumerate(bldgs):
        if idx in del_ids or not isinstance(b, dict) or v0215._get_asset_type(b) != "kit_toe3_kcn_factory_wall_gate":
            continue
        sm = float(b.get("s_m", 0.0))
        lm = float(b.get("lateral_m", 0.0))
        if abs(lm) >= 50.0:
            b["belt"] = 2
        if any(abs(sm - ks) <= 2.0 for ks in SEG02_KEEP_WALL_GATES_S):
            continue
        x, z = float(b["pos"][0]), float(b["pos"][2])
        side = 1 if lm >= 0.0 else -1
        yw = round(wrap_pi(ctx.cor.yaw_at(sm) - float(side) * (math.pi * 0.5)), 4)
        h = _shash("seg02_wg", x, z)
        pref = (
            KCN_COMPLEX_POOL[h % len(KCN_COMPLEX_POOL)],
            "kit_vn_ql1a_highway_showroom",
            "kit_vn_kcn_rev66_factory_complex",
            "kit_vn_kcn_showroom_white_blue",
        )
        placed = False
        ctx.bldg_obbs.pop(idx, None)
        for tgt in dict.fromkeys(pref):
            for lat_push in (5.0, 9.0, 13.0, 2.0, 0.0):
                nx, nz = ctx.cor.xz(sm, lm + float(side) * lat_push)
                obb = ctx.can_place_building(nx, nz, yw, tgt, 1.0, 1.0, ignore_ids=del_ids | {idx}, min_road=2.6, min_sw=0.0, check_all_lots=False, pad_bldg=0.50)
                if obb is not None:
                    bldgs[idx] = _make_bldg(tgt, nx, ctx.seat_y(nx, nz, obb, belt=2), nz, yw, sm, lm + float(side) * lat_push, belt=2, tag=False)
                    ctx.bldg_obbs[idx] = (nx, nz, obb)
                    wg_replaced += 1
                    placed = True
                    break
            if placed:
                break
        if not placed:
            del_ids.add(idx)
            wg_removed += 1

    # 3. Remove 22 of 28 loose kit_vn_corrugated_lot_fence (keep 6 anchored fences <= 8)
    fence_removed = 0
    for idx, b in enumerate(bldgs):
        if idx in del_ids or not isinstance(b, dict) or v0215._get_asset_type(b) != "kit_vn_corrugated_lot_fence":
            continue
        sm = float(b.get("s_m", 0.0))
        if any(abs(sm - ks) <= 1.2 for ks in SEG02_KEEP_FENCES_S):
            continue
        del_ids.add(idx)
        ctx.bldg_obbs.pop(idx, None)
        fence_removed += 1

    # 3b. QA-V0225-R1-P2-01 & 0-overlap cleanup in seg_02: remove gable-clipping shophouse at s=6232 & legacy overlapping shack at s=5941
    for idx, b in enumerate(bldgs):
        if idx in del_ids or not isinstance(b, dict) or not b.get("pos"):
            continue
        bx, bz = float(b["pos"][0]), float(b["pos"][2])
        at = v0215._get_asset_type(b)
        if (at == "kit_toe3_bon_nuoc_shophouse_3f" and math.hypot(bx - SEG02_P201_CLIP_SHOP_XZ[0], bz - SEG02_P201_CLIP_SHOP_XZ[1]) < 1.0) or (
            at == "kit_vn_shophouse_1f_tin" and math.hypot(bx - SEG02_LEGACY_OV_SHACK_XZ[0], bz - SEG02_LEGACY_OV_SHACK_XZ[1]) < 1.0
        ):
            del_ids.add(idx)
            ctx.bldg_obbs.pop(idx, None)

    # 4. Consolidate ALL pre-existing v0.2.14 Belt-1 rows (s=5354..6109) into KCN showrooms -> cuts s=5650 Sunset DC cleanly!
    s2_b1_upg = 0
    for idx, b in enumerate(bldgs):
        if idx in del_ids or not isinstance(b, dict) or int(b.get("belt", 2)) != 1:
            continue
        at = v0215._get_asset_type(b)
        if at not in ("kit_vn_shophouse_row_3u_a", "kit_vn_shophouse_row_3u_b", "kit_vn_shophouse_row_4u_low"):
            continue
        x, z, yw, _, _ = v0215._item_xz_yaw_scale(b)
        tgt = "kit_vn_ql1a_highway_showroom"
        obb = ctx.can_place_building(x, z, yw, tgt, 1.0, 1.0, ignore_ids=del_ids | {idx}, min_road=2.2, min_sw=0.4, check_all_lots=False, pad_bldg=0.35)
        if obb is not None:
            v0215._set_asset_type(b, tgt)
            b["scale"] = [1.0, 1.0, 1.0]
            b["tint_rgb"] = _make_tint_arch(x, z, f"{tgt}_{idx}")
            ctx.bldg_obbs[idx] = (x, z, obb)
            s2_b1_upg += 1

    # 4b. Upgrade REAL legacy KCN sheds/houses behind Duong 2A (+50..+110 m) & Duong so 1 (-48..-110 m) into Rev 6.6 KCN complexes!
    kcn_legacy_src = frozenset({
        "kit_vn_eastbank_port_shed", "kit_vn_eastbank_ochre_compound", "kit_vn_westbank_yard_office",
        "kit_vn_shophouse_1f_tin", "kit_vn_tanvan_townhouse_2f_balcony", "kit_vn_house_2f_thai_roof",
        "kit_vn_corner_house_concrete", "kit_vn_blue_tin_garage_shop",
    })
    kcn_real_upg = 0
    for idx, b in enumerate(bldgs):
        if idx in del_ids or not isinstance(b, dict) or not b.get("pos"):
            continue
        at = v0215._get_asset_type(b)
        if at not in kcn_legacy_src:
            continue
        x, z, yw, _, _ = v0215._item_xz_yaw_scale(b)
        sm, lm = ctx.cor.to_slat(x, z)
        if sm >= 7820.0 and lm < -20.0:
            continue  # Handled in NW An Binh urban corner step 5 below
        if not (48.0 <= abs(lm) <= 112.0):
            continue
        h = _shash("seg02_kcn_real", x, z)
        if (h % 100) >= 62:
            continue
        cands = (
            KCN_COMPLEX_POOL[h % len(KCN_COMPLEX_POOL)],
            "kit_vn_ql1a_highway_showroom",
            "kit_vn_kcn_rev66_factory_complex",
            "kit_vn_kcn_showroom_white_blue",
        )
        for tgt in dict.fromkeys(cands):
            obb = ctx.can_place_building(x, z, yw, tgt, 1.0, 1.0, ignore_ids=del_ids | {idx}, min_road=2.2, min_sw=0.0, check_all_lots=False, pad_bldg=0.35)
            if obb is not None:
                v0215._set_asset_type(b, tgt)
                b["scale"] = [1.0, 1.0, 1.0]
                b["tint_rgb"] = _make_tint_arch(x, z, tgt)
                b["use_detail_normal"] = True
                ctx.bldg_obbs[idx] = (x, z, obb)
                kcn_real_upg += 1
                break

    # 4c. QA-V0225-R1-P1-02 DC consolidation in seg_02 s=5,200..6,250 m:
    #     Merge tiny 1-3 instance legacy Belt-2 building types into already-batched Rev 6.6 KCN types -> cuts -18..-25 DC at s=5650 Sunset!
    s2_early_consolidate_map = {
        "kit_vn_eastbank_warehouse_teal": "kit_vn_kcn_warehouse_twin",
        "kit_vn_machinery_yard": "kit_vn_ql1a_highway_showroom",
        "kit_vn_port_office_2f_grey": "kit_vn_kcn_showroom_white_blue",
        "kit_vn_shop_steel_depot": "kit_vn_ql1a_highway_showroom",
        "kit_vn_westbank_yard_office": "kit_vn_kcn_showroom_white_blue",
        "kit_vn_bienhoa_commercial_2f_corner": "kit_vn_ql1a_highway_showroom",
        "kit_vn_eatery_com_binh_dan": "kit_vn_ql1a_highway_showroom",
        "kit_vn_house_2f_thai_roof": "kit_vn_ql1a_highway_showroom",
        "kit_vn_tanvan_townhouse_2f_balcony": "kit_vn_kcn_showroom_white_blue",
        "kit_vn_shophouse_1f_tin": "kit_vn_ql1a_highway_showroom",
        "kit_vn_crimson_metal_hall": "kit_vn_kcn_showroom_white_blue",
        "kit_vn_kcn_warehouse_twin": "kit_vn_kcn_showroom_white_blue",
    }
    for idx, b in enumerate(bldgs):
        if idx in del_ids or not isinstance(b, dict) or not b.get("pos"):
            continue
        at = v0215._get_asset_type(b)
        if at not in s2_early_consolidate_map:
            continue
        x, z, yw, _, _ = v0215._item_xz_yaw_scale(b)
        sm, _ = ctx.cor.to_slat(x, z)
        if at in ("kit_vn_crimson_metal_hall", "kit_vn_kcn_warehouse_twin"):
            if not (5400.0 <= sm <= 5950.0):
                continue
        elif not (5200.0 <= sm <= 6250.0):
            continue
        tgt = s2_early_consolidate_map[at]
        placed_c = False
        c_order = ("kit_vn_kcn_showroom_white_blue", "kit_vn_ql1a_highway_showroom") if (5400.0 <= sm <= 5950.0) else dict.fromkeys((tgt, "kit_vn_ql1a_highway_showroom", "kit_vn_kcn_showroom_white_blue"))
        for cand_t in c_order:
            for sc_try in (1.0, 0.85, 0.72, 0.60, 0.50):
                obb = ctx.can_place_building(x, z, yw, cand_t, sc_try, sc_try, ignore_ids=del_ids | {idx}, min_road=2.0, min_sw=0.0, check_all_lots=False, pad_bldg=0.05)
                if obb is not None:
                    v0215._set_asset_type(b, cand_t)
                    b["scale"] = [sc_try, 1.0, sc_try]
                    b["tint_rgb"] = _make_tint_arch(x, z, cand_t)
                    b["use_detail_normal"] = True
                    ctx.bldg_obbs[idx] = (x, z, obb)
                    placed_c = True
                    break
            if placed_c:
                break

    # 5. P2-3b (SCEN-v0.2.14-P2-02): Upgrade ONLY the real NW An Binh urban corner at Nga Tu Bon Nuoc (s>=7820, lat<-20)!
    bon_nuoc_upg = 0
    bn_map = {
        "kit_vn_corner_house_concrete": "kit_vn_bienhoa_commercial_2f_corner",
        "kit_vn_tanvan_townhouse_2f_balcony": "kit_vn_urban_shophouse_row_a",
        "kit_vn_belt2_neighborhood_block": "kit_vn_urban_shophouse_row_b",
    }
    bn_3f_swapped = 0
    for idx, b in enumerate(bldgs):
        if idx in del_ids or not isinstance(b, dict) or not b.get("pos"):
            continue
        x, z, yw, _, _ = v0215._item_xz_yaw_scale(b)
        sm, lm = ctx.cor.to_slat(x, z)
        at = v0215._get_asset_type(b)
        if not (sm >= 7820.0 and lm < -20.0):
            continue
        if at in bn_map:
            cands = (bn_map[at], "kit_vn_urban_shophouse_row_a", "kit_vn_ql1a_highway_showroom", "kit_vn_bienhoa_commercial_2f_corner", "kit_toe3_bon_nuoc_shophouse_3f")
        elif at == "kit_toe3_bon_nuoc_shophouse_3f" and abs(lm) <= 68.0 and bn_3f_swapped < 2 and (_shash("seg02_bn3f", x, z) % 3) == 0:
            cands = ("kit_vn_urban_shophouse_row_a", "kit_vn_urban_shophouse_row_b")
        else:
            continue
        for tgt in dict.fromkeys(cands):
            obb = ctx.can_place_building(x, z, yw, tgt, 1.0, 1.0, ignore_ids=del_ids | {idx}, min_road=2.0, min_sw=0.3, check_all_lots=False, pad_bldg=0.15)
            if obb is not None:
                v0215._set_asset_type(b, tgt)
                b["scale"] = [1.0, 1.0, 1.0]
                b["tint_rgb"] = _make_tint_arch(x, z, tgt)
                b["use_detail_normal"] = True
                ctx.bldg_obbs[idx] = (x, z, obb)
                bon_nuoc_upg += 1
                if at == "kit_toe3_bon_nuoc_shophouse_3f":
                    bn_3f_swapped += 1
                break

    if del_ids:
        sector["buildings"] = [b for idx, b in enumerate(bldgs) if idx not in del_ids]
        ctx.rebuild_bldg_obbs()

    # 5b. QA-V0225-R1-P1-02 DC-disciplined Belt-1 promotion:
    #     - s <= 6,350 m (Shot 05 Sunset frustum): restrict Belt-1 strictly to <= 4 CORE_S02_EARLY_B1 types (cuts -18..-24 DC!)
    #     - s > 6,350 m: promote real road-facing KCN complexes (|lat| <= 94 m) + NW An Binh (s >= 7820, lat < -20) to belt = 1!
    #     STRICTLY NEVER promote kit_toe3_kcn_factory_wall_gate (p2_04_ok!), fences, belt3, or verticality towers!
    no_promote_kw = (
        "wall_gate", "lot_fence", "belt3", "belt2", "highrise",
        "midrise_cluster", "skyline_cluster", "kcn_vertical_silhouette",
    )
    b1_promoted = 0
    for b in sector["buildings"]:
        if not isinstance(b, dict) or not b.get("pos"):
            continue
        at = v0215._get_asset_type(b)
        sm, lm = ctx.cor.to_slat(float(b["pos"][0]), float(b["pos"][2]))
        b["s_m"], b["lateral_m"] = r2(sm), r2(lm)
        if at == "kit_toe3_kcn_factory_wall_gate" and abs(lm) >= 50.0:
            b["belt"] = 2
            continue
        if any(kw in at for kw in no_promote_kw):
            continue
        if sm <= 6350.0:
            if at in CORE_S02_EARLY_B1 and abs(lm) <= 84.0:
                if int(b.get("belt", 2)) != 1:
                    b["belt"] = 1
                    b1_promoted += 1
            elif int(b.get("belt", 2)) == 1:
                b["belt"] = 2
        else:
            if int(b.get("belt", 2)) != 1:
                if abs(lm) <= 94.0 or (sm >= 7820.0 and lm < -20.0 and abs(lm) <= 118.0):
                    b["belt"] = 1
                    b1_promoted += 1

    # Universal Wave 3 QA-V0225-R1-P1-03 passes BEFORE step 6 tree diversification so relocated trees hash identically on Run 2!
    ac_rm, ac_sn = _sync_rooftop_ac_props(sector, ctx, max_y_map)
    tb_rel, tb_rm = _clear_trees_from_buildings(sector, ctx)

    # 6. Diversify monotonous 390 tree_vn_toe3_* -> ~115 accents + ~275 broad-crown shade trees (strictly p2_04_ok!)
    toe3_keep_pct = {
        "tree_vn_toe3_frangipani_verge": 27,  # ~40 kept
        "tree_vn_toe3_ashoka_columnar": 29,   # ~40 kept
        "tree_vn_toe3_spherical_canopy": 34,  # ~35 kept
    }
    tree_div_cnt = 0
    s2_carpet_conv = 0
    for f in sector.get("foliage") or ():
        if not isinstance(f, dict) or not f.get("pos"):
            continue
        x, z = float(f["pos"][0]), float(f["pos"][2])
        sm, lm = ctx.cor.to_slat(x, z)
        f["s_m"], f["lateral_m"] = r2(sm), r2(lm)
        # Strictly enforce p2_04_ok: abs(lateral_m) >= 40.0 => belt >= 2!
        if abs(lm) >= 40.0:
            f["belt"] = 3 if abs(lm) >= 95.0 else max(2, int(f.get("belt", 2)))
        at = v0215._get_asset_type(f)
        h = _shash("seg02_fol_div", x, z, at)
        if at in toe3_keep_pct and (h % 100) >= toe3_keep_pct[at]:
            nt = SHADE_TREE_POOL[h % len(SHADE_TREE_POOL)]
            v0215._set_asset_type(f, nt)
            sc = round(0.86 + ((h >> 8) % 34) * 0.01, 2)
            f["scale"] = [sc, round(clamp(sc * 1.02, 0.85, 1.22), 2), sc]
            r_c = round(0.80 + ((h >> 16) % 28) * 0.01, 2)
            g_c = round(0.90 + ((h >> 24) % 20) * 0.01, 2)
            b_c = round(0.76 + ((h >> 32) % 16) * 0.01, 2)
            f["tint_rgb"] = [r_c, g_c, b_c]
            tree_div_cnt += 1
        elif at in ("forest_vn_bamboo_grove", "kit_vn_riverbank_treeline_grove") and sm <= 6300.0:
            # Consolidate 2 single-instance foliage types in s<=6300 into already-batched macro_jungle_carpet (-2..-4 DC!)
            v0215._set_asset_type(f, "forest_vn_macro_jungle_carpet")
            f["scale"] = [0.95, 0.95, 0.95]
            s2_carpet_conv += 1
        elif at == "forest_vn_hill_grove" and abs(lm) >= 60.0 and (h % 100) < 35 and ctx.road_full.min_clearance(x, z) >= 22.0:
            v0215._set_asset_type(f, "forest_vn_macro_jungle_carpet")
            f["scale"] = [0.95, 0.95, 0.95]
            s2_carpet_conv += 1

    # 7. Build Landuse zones FIRST (38 -> ~72) keeping 14..46m KCN buffer green/laterite/gravel & industrial behind 52m!
    lu_specs_s2: list[tuple[float, float, int, float, float, str]] = []
    lu_kinds_s2 = ("laterite_dirt", "gravel_yard", "green", "industrial", "laterite_dirt", "green", "gravel_yard", "industrial")
    s_cur, k_lu = 5290.0, 0
    while s_cur <= 7860.0:
        s_end = min(s_cur + 140.0, 7960.0)
        for side in (-1, 1):
            kind = lu_kinds_s2[(k_lu + (2 if side > 0 else 0)) % len(lu_kinds_s2)]
            if s_cur >= 7800.0 and side < 0:
                kind = "urban"
                lat_in, lat_out = 26.0, 96.0
            elif kind in ("industrial", "urban"):
                lat_in, lat_out = 54.0, 108.0
            else:
                lat_in, lat_out = 14.0, 40.0
            lu_specs_s2.append((s_cur, s_end, side, lat_in, lat_out, kind))
        s_cur += 155.0
        k_lu += 1
    new_lu = _add_landuse_strips(ctx, lu_specs_s2, tag_prefix="lu_s02_v0225")
    ctx.urban_ind_lu.extend(_extract_poly_bboxes(new_lu, lambda z: str(z.get("group") or z.get("kind") or "").lower() in ("urban", "industrial")))

    # 8. Lush Layered 25-50m KCN Green Buffer (Shots 05, 06, 07!) + Diverse Shade Trees + Belt 2-3 Macro Carpets
    #    Split evenly into 3 s-bands so Shots 05, 06, AND 07 (Nga Tu Bon Nuoc!) are ALL richly landscaped!
    rng = random.Random(20262502)
    ex_fol = _collect_existing_fol_pts(sector)
    new_fol: list[dict[str, Any]] = []
    s2_shrubs = ("shrub_vn_highway_hedge", "shrub_vn_bougainvillea", "shrub_vn_rubber_understory_strip", "shrub_vn_pass_verge_ferns_strip", "foliage_vn_banana_clump")
    # Band A (s=5290..6200 — Shot 05 KCN Bien Hoa 1/2 gateway)
    new_fol += _scatter_foliage_band(ctx, rng, ex_fol, (5290.0, 6200.0), (-1, 1), (18.0, 42.0), 46.0, SHADE_TREE_POOL, 18, (), min_gap=8.5, min_road=4.5, min_sw=2.0, scale_rng=(0.88, 1.18))
    new_fol += _scatter_foliage_band(ctx, rng, ex_fol, (5290.0, 6200.0), (-1, 1), (15.0, 38.0), 21.0, s2_shrubs, 62, (), min_gap=3.6, min_road=2.5, min_sw=0.8)
    # Band B (s=6200..7100 — Shot 06 KCN Bien Hoa 2 open buffer)
    new_fol += _scatter_foliage_band(ctx, rng, ex_fol, (6200.0, 7100.0), (-1, 1), (18.0, 42.0), 42.0, SHADE_TREE_POOL, 20, (), min_gap=8.5, min_road=4.5, min_sw=2.0, scale_rng=(0.88, 1.18))
    new_fol += _scatter_foliage_band(ctx, rng, ex_fol, (6200.0, 7100.0), (1, -1), (15.0, 38.5), 18.0, s2_shrubs, 72, (), min_gap=3.5, min_road=2.5, min_sw=0.8)
    # Band C (s=7100..7925 — Shot 07 Nga Tu Bon Nuoc approach & SE park lawn!)
    new_fol += _scatter_foliage_band(ctx, rng, ex_fol, (7100.0, 7915.0), (1, -1), (18.0, 42.0), 40.0, SHADE_TREE_POOL, 18, (), min_gap=8.5, min_road=4.5, min_sw=2.0, scale_rng=(0.88, 1.18))
    new_fol += _scatter_foliage_band(ctx, rng, ex_fol, (7100.0, 7925.0), (1, -1), (15.0, 38.5), 16.5, s2_shrubs, 72, (), min_gap=3.4, min_road=2.5, min_sw=0.8)
    # Band D: Deep Belt 2-3 KCN open-gap Macro Jungle Carpets & Rainforest Canopies (pure carpet in s<=6600 saves -2 DC at s=5650!)
    new_fol += _scatter_foliage_band(ctx, rng, ex_fol, (5320.0, 6600.0), (-1, 1), (56.0, 150.0), 44.0, ("forest_vn_macro_jungle_carpet",), 18, (), min_gap=14.0, min_road=10.0, min_sw=4.0, scale_rng=(0.90, 1.12))
    new_fol += _scatter_foliage_band(ctx, rng, ex_fol, (6600.0, 7940.0), (-1, 1), (56.0, 150.0), 44.0, ("forest_vn_macro_jungle_carpet", "forest_vn_macro_jungle_carpet", "forest_vn_rainforest_canopy_3t"), 18, (), min_gap=14.0, min_road=10.0, min_sw=4.0, scale_rng=(0.90, 1.12))

    # 9. Street-life signboards & sidewalk stalls ONLY along real Belt-1 commercial & NW An Binh corner (0 signboards in 5450..5950 KCN buffer!)
    ctx.refresh_tree_pts(new_fol)
    new_props = _scatter_street_props(
        ctx, rng, s_spans=((7820.0, 8000.0), (5320.0, 6120.0)),
        targets={"prop_vn_shop_signboard_cluster": 18, "prop_vn_sidewalk_awning_stall": 8},
        s_excl=((5235.0, 5285.0), (5450.0, 5950.0), (7915.0, 7958.0)),
    )

    sector["foliage"].extend(new_fol)
    sector["props"].extend(new_props)
    sector["landuse_zones"].extend(new_lu)
    ts_sh, ts_rm = _clear_stalls_from_trees(sector, ctx)

    # 9b. Unify split belt=None/1 vs belt=2 foliage buckets in seg_02 s=5,350..6,000 m (-12..-18 DC at s=5650 Sunset!)
    #     Strictly preserves p2_04_ok (belt>=2 whenever |lat|>=40.0) while collapsing duplicate MultiMesh + PSSM shadow batches!
    s2_unify_b2_all = frozenset({
        "shrub_vn_highway_hedge", "shrub_vn_bougainvillea",
        "tree_vn_banyan_dense", "tree_vn_tamarind_overhang", "tree_vn_terminalia_canopy",
    })
    s2_unify_b2_24 = frozenset({"tree_vn_oil_shade", "tree_vn_royal_palm"})
    for f in sector["foliage"]:
        if not isinstance(f, dict) or not f.get("pos"):
            continue
        sm = float(f.get("s_m", 0.0))
        lm = abs(float(f.get("lateral_m", 0.0)))
        if not (5350.0 <= sm <= 6000.0):
            continue
        at = v0215._get_asset_type(f)
        if at in s2_unify_b2_all:
            f["belt"] = 3 if lm >= 95.0 else 2
        elif at in s2_unify_b2_24:
            f["belt"] = 3 if lm >= 95.0 else (2 if lm >= 24.0 else 1)
        elif f.get("belt") is None:
            f["belt"] = 3 if lm >= 95.0 else (2 if lm >= 40.0 else 1)

    v_audit = _verify_sector(sector, aabbs, max_y_map, frozen_before, frozen_props_before, "n_ml_8000")
    if not dry_run:
        _atomic_write_json(SEG02_PATH, sector)
    early_b1_types = sorted({
        v0215._get_asset_type(b) for b in sector["buildings"]
        if isinstance(b, dict) and int(b.get("belt", 2)) <= 1 and float(b.get("s_m", 9999.0)) <= 6350.0
    })
    return {
        "sector": "seg_02", "before": before_stats, "after": _sector_snapshot_stats(sector, tris_map),
        "weeds_removed": weed_rm, "shacks_replaced": shack_replaced,
        "wall_gates_replaced": wg_replaced, "wall_gates_removed": wg_removed,
        "fences_removed": fence_removed, "b1_upgraded": s2_b1_upg, "kcn_real_upg": kcn_real_upg,
        "bon_nuoc_upg": bon_nuoc_upg, "b1_promoted": b1_promoted, "early_b1_types": early_b1_types,
        "trees_diversified": tree_div_cnt, "carpet_convs": s2_carpet_conv,
        "ac_fix": (ac_rm, ac_sn), "tb_fix": (tb_rel, tb_rm), "ts_fix": (ts_sh, ts_rm),
        "added_fol": len(new_fol), "added_props": len(new_props), "added_lu": len(new_lu), "audit": v_audit,
    }


# ==============================================================================
# SECTOR 2B: seg_02b_tamhiep_daugiay.json (8.00 - 13.00 km)
# ==============================================================================
def overhaul_seg02b(
    aabbs: dict[str, tuple[float, float, float, float]],
    tris_map: dict[str, int],
    max_y_map: dict[str, float],
    dry_run: bool,
) -> dict[str, Any]:
    sector = json.load(open(SEG02B_PATH, "r", encoding="utf-8"))
    before_stats = _sector_snapshot_stats(sector, tris_map)
    frozen_before = {k: _sha_obj(sector.get(k)) for k in FROZEN_KEYS}
    frozen_props_before = _sha_obj([p for p in (sector.get("props") or ()) if _is_frozen_prop(p)])

    _strip_v0225(sector)
    ctx = SectorContext(sector, aabbs)

    # P2-4: SCEN-v0.2.14-P2-02 — remove ALL shrub_vn_toe3_verge_weed_c inside/grazing paved_lots (clears foliage[87]!)
    weed_rm = 0
    kept_fol = []
    for f in sector.get("foliage") or ():
        if isinstance(f, dict) and v0215._get_asset_type(f) == "shrub_vn_toe3_verge_weed_c" and f.get("pos"):
            if not _pts_clear_polys([(float(f["pos"][0]), float(f["pos"][2]))], ctx.all_lots, 1.0):
                weed_rm += 1
                continue
        kept_fol.append(f)
    sector["foliage"] = kept_fol

    # P2-5: QA-V0212-P2-01 — clear any rooftop AC/tank silhouette directly behind hero_honai_garage_bay_01!
    honai_ac_rm = 0
    kept_props = []
    for pr in sector.get("props") or ():
        if isinstance(pr, dict) and v0215._get_asset_type(pr) == "prop_vn_rooftop_tank_ac_cluster" and pr.get("pos"):
            sm, lm = ctx.cor.to_slat(float(pr["pos"][0]), float(pr["pos"][2]))
            if 11000.0 <= sm <= 11220.0 and lm > 15.0:
                honai_ac_rm += 1
                continue
        kept_props.append(pr)
    sector["props"] = kept_props

    bldgs = sector["buildings"]
    honai_rear_upg = 0
    for idx, b in enumerate(bldgs):
        if not isinstance(b, dict) or not b.get("pos"):
            continue
        x, z, yw, _, _ = v0215._item_xz_yaw_scale(b)
        sm, lm = ctx.cor.to_slat(x, z)
        at = v0215._get_asset_type(b)
        if 11040.0 <= sm <= 11170.0 and 50.0 <= lm <= 95.0 and at in ("kit_vn_belt2_neighborhood_block", "kit_toe3_bon_nuoc_shophouse_3f"):
            tgt = "kit_vn_kcn_rev66_factory_complex" if at == "kit_vn_belt2_neighborhood_block" else "kit_vn_ql1a_highway_showroom"
            obb = ctx.can_place_building(x, z, yw, tgt, 1.0, 1.0, ignore_ids={idx}, min_road=2.2, min_sw=0.0, check_all_lots=False, pad_bldg=0.30)
            if obb is not None:
                v0215._set_asset_type(b, tgt)
                b["scale"] = [1.0, 1.0, 1.0]
                b["tint_rgb"] = _make_tint_arch(x, z, tgt)
                b["use_detail_normal"] = True
                ctx.bldg_obbs[idx] = (x, z, obb)
                honai_rear_upg += 1

    # Targeted ~30% Rev 6.6 building swaps across Tam Hiep, Amata, Ho Nai & Trang Bom - Dau Giay
    swap_src = frozenset({
        "kit_vn_belt2_neighborhood_block", "kit_vn_alley_shophouse_row_a",
        "kit_vn_house_3f_shutter", "kit_vn_corner_house_concrete", "kit_vn_shophouse_1f_tin",
    })
    tracker2b = FacadeDiversityTracker()
    s2b_swaps = 0
    for idx, b in enumerate(bldgs):
        if not isinstance(b, dict) or not b.get("pos"):
            continue
        at = v0215._get_asset_type(b)
        if at not in swap_src:
            continue
        x, z, yw, _, _ = v0215._item_xz_yaw_scale(b)
        sm, lm = ctx.cor.to_slat(x, z)
        belt = int(b.get("belt", 1))
        side = 1 if lm >= 0.0 else -1
        h = _shash("seg02b_swap", x, z, str(belt))
        if (h % 100) >= 34:
            continue
        if sm < 9650.0:
            pool = ("kit_vn_urban_shophouse_row_a", "kit_vn_urban_shophouse_row_b", "kit_vn_ql1a_highway_showroom")
        elif sm < 10850.0:
            pool = (
                ("kit_vn_kcn_rev66_factory_complex", "kit_vn_ql1a_highway_showroom", "kit_vn_urban_shophouse_row_a")
                if belt >= 2 else ("kit_vn_ql1a_highway_showroom", "kit_vn_urban_shophouse_row_a", "kit_vn_urban_shophouse_row_b")
            )
        elif sm < 11700.0:
            pool = ("kit_vn_urban_shophouse_row_a", "kit_vn_ql1a_highway_showroom", "kit_vn_urban_shophouse_row_b")
        else:
            pool = ("kit_vn_ql20_shophouse_row_a", "kit_vn_ql20_shophouse_row_b", "kit_vn_eatery_com_binh_dan", "kit_vn_ql1a_highway_showroom")
        tint = _make_tint_arch(x, z, str(h & 0xFFFF))
        cands = [tracker2b.pick_diverse_asset((belt, side), pool, h % len(pool), tint, record=False)] + list(pool)
        for tgt in dict.fromkeys(cands):
            obb = ctx.can_place_building(x, z, yw, tgt, 1.0, 1.0, ignore_ids={idx}, min_road=2.2, min_sw=0.4 if belt == 1 else 0.0, check_all_lots=False, pad_bldg=0.30)
            if obb is not None:
                v0215._set_asset_type(b, tgt)
                b["scale"] = [1.0, 1.0, 1.0]
                b["tint_rgb"] = tint
                b["use_detail_normal"] = True
                ctx.bldg_obbs[idx] = (x, z, obb)
                tracker2b.record((belt, side), tgt, tint)
                s2b_swaps += 1
                break

    # Convert ~45 outer forest_vn_hill_grove -> forest_vn_macro_jungle_carpet
    s2b_carpet_conv = 0
    for f in sector.get("foliage") or ():
        if not isinstance(f, dict) or not f.get("pos") or v0215._get_asset_type(f) != "forest_vn_hill_grove":
            continue
        x, z = float(f["pos"][0]), float(f["pos"][2])
        _, lm = ctx.cor.to_slat(x, z)
        h = _shash("seg02b_carpet", x, z)
        if abs(lm) >= 56.0 and (h % 100) < 35 and ctx.road_full.min_clearance(x, z) >= 22.0 and _pts_clear_polys([(x, z)], ctx.rivers, 12.0):
            v0215._set_asset_type(f, "forest_vn_macro_jungle_carpet")
            f["scale"] = [0.95, 0.95, 0.95]
            s2b_carpet_conv += 1

    # Universal Wave 3 QA-V0225-R1-P1-03 passes (BEFORE additive foliage/props for 100% 2-run idempotency!)
    ac_rm, ac_sn = _sync_rooftop_ac_props(sector, ctx, max_y_map)
    tb_rel, tb_rm = _clear_trees_from_buildings(sector, ctx)

    # Build Landuse zones FIRST (95 -> ~124) so urban/industrial polygons are enforced during foliage scatter!
    lu_specs_s2b: list[tuple[float, float, int, float, float, str]] = [
        # BX Dong Nai & Tam Hiep (Shot 08 breakup; urban strips strictly >= 30m so green verges stay clean!)
        (8060.0, 8220.0, -1, 14.0, 42.0, "laterite_dirt"), (8060.0, 8220.0, 1, 14.0, 44.0, "gravel_yard"),
        (8240.0, 8420.0, -1, 30.0, 56.0, "urban"), (8240.0, 8420.0, 1, 14.0, 42.0, "laterite_dirt"),
        (8440.0, 8640.0, -1, 14.0, 44.0, "gravel_yard"), (8440.0, 8640.0, 1, 14.0, 45.0, "green"),
        (8660.0, 8880.0, 1, 14.0, 44.0, "laterite_dirt"), (8900.0, 9060.0, -1, 30.0, 56.0, "urban"),
        (8900.0, 9060.0, 1, 14.0, 42.0, "gravel_yard"), (9340.0, 9480.0, -1, 14.0, 46.0, "laterite_dirt"),
        (9340.0, 9480.0, 1, 14.0, 46.0, "green"),
        # Amata & Ho Nai breakup
        (9700.0, 9920.0, -1, 14.0, 46.0, "gravel_yard"), (9700.0, 9920.0, 1, 14.0, 46.0, "laterite_dirt"),
        (10020.0, 10240.0, -1, 14.0, 46.0, "laterite_dirt"), (10020.0, 10240.0, 1, 14.0, 46.0, "green"),
        (10780.0, 11000.0, -1, 30.0, 54.0, "urban"), (10780.0, 11000.0, 1, 14.0, 44.0, "gravel_yard"),
        (11180.0, 11420.0, -1, 14.0, 46.0, "laterite_dirt"), (11180.0, 11420.0, 1, 14.0, 46.0, "dry_meadow"),
        (11460.0, 11680.0, -1, 14.0, 46.0, "gravel_yard"), (11460.0, 11680.0, 1, 14.0, 46.0, "laterite_dirt"),
        # Dau Giay approaches & Shot 10 right flank!
        (11940.0, 12140.0, -1, 14.0, 46.0, "laterite_dirt"), (11940.0, 12140.0, 1, 14.0, 48.0, "laterite_dirt"),
        (12160.0, 12360.0, -1, 14.0, 48.0, "gravel_yard"), (12160.0, 12360.0, 1, 14.0, 50.0, "laterite_dirt"),
        (12600.0, 12725.0, 1, 14.0, 46.0, "gravel_yard"), (12600.0, 12740.0, -1, 14.0, 46.0, "laterite_dirt"),
        (12760.0, 12960.0, -1, 14.0, 48.0, "green"), (12895.0, 12980.0, 1, 14.0, 52.0, "laterite_dirt"),
    ]
    new_lu = _add_landuse_strips(ctx, lu_specs_s2b, tag_prefix="lu_s02b_v0225")
    ctx.urban_ind_lu.extend(_extract_poly_bboxes(new_lu, lambda z: str(z.get("group") or z.get("kind") or "").lower() in ("urban", "industrial")))

    # Additive foliage: eliminate bare lawns (Shot 08 BX Dong Nai & Shot 10 Dau Giay!) with ZERO pavement/sidewalk hits!
    rng = random.Random(20262503)
    ex_fol = _collect_existing_fol_pts(sector)
    s2b_excl = ((9500.0, 9585.0), (11715.0, 11905.0), (12410.0, 12585.0))
    new_fol: list[dict[str, Any]] = []
    # Note: zero shrub_vn_bougainvillea anywhere in additive pool (guarantees p2_05_ok 100%!)
    understory_pool = ("shrub_vn_highway_hedge", "shrub_vn_rubber_understory_strip", "shrub_vn_pass_verge_ferns_strip", "foliage_vn_banana_clump")
    # 1. Cong Vien Tam Hiep green park (Shot 08 ahead on right: s=8685..9260, lat=+16..+52!) + outer green strips
    new_fol += _scatter_foliage_band(ctx, rng, ex_fol, (8685.0, 9260.0), (1,), (16.0, 52.0), 10.5, understory_pool, 52, ((9040.0, 9160.0),), min_gap=3.2, min_road=2.2, min_sw=0.6)
    new_fol += _scatter_foliage_band(ctx, rng, ex_fol, (8020.0, 9480.0), (-1, 1), (31.0, 58.0), 12.0, understory_pool, 130, ((9040.0, 9320.0),), min_gap=3.2, min_road=2.2, min_sw=0.6)
    # 2. Amata buffers & Ho Nai grass belts (s=9620..11700 — urban sidewalks <30m auto-excluded by can_place_foliage!)
    new_fol += _scatter_foliage_band(ctx, rng, ex_fol, (9620.0, 11700.0), (-1, 1), (14.5, 52.0), 10.5, understory_pool, 190, ((10280.0, 10740.0),), min_gap=3.2, min_road=2.2, min_sw=0.6)
    # 3. Trang Bom & Dau Giay (Shot 10: pre-apron 11920..12724 both flanks, West green flank 12600..12960, & behind apron lat>=56!)
    new_fol += _scatter_foliage_band(ctx, rng, ex_fol, (11920.0, 12724.0), (1, -1), (14.5, 48.0), 9.0, understory_pool, 145, ((12420.0, 12575.0),), min_gap=3.0, min_road=2.2, min_sw=0.6)
    new_fol += _scatter_foliage_band(ctx, rng, ex_fol, (12600.0, 12960.0), (-1,), (15.0, 44.0), 8.5, understory_pool, 55, (), min_gap=3.0, min_road=2.2, min_sw=0.6)
    new_fol += _scatter_foliage_band(ctx, rng, ex_fol, (12725.0, 12960.0), (1,), (56.0, 95.0), 10.0, understory_pool, 35, (), min_gap=3.4, min_road=2.5, min_sw=0.8)
    # 4. Macro Jungle Carpet & Rainforest Canopy (Suoi Linh riverbanks, Amata outer, Trang Bom - Dau Giay rural outskirts)
    new_fol += _scatter_foliage_band(
        ctx, rng, ex_fol, (9400.0, 9700.0), (-1, 1), (36.0, 130.0), 18.0,
        ("forest_vn_macro_jungle_carpet", "forest_vn_rainforest_canopy_3t", "foliage_vn_banana_clump"),
        36, (), min_gap=9.0, min_road=8.0, min_sw=3.0, scale_rng=(0.88, 1.08),
    )
    new_fol += _scatter_foliage_band(
        ctx, rng, ex_fol, (9720.0, 10850.0), (-1, 1), (50.0, 155.0), 24.0,
        ("forest_vn_macro_jungle_carpet", "forest_vn_rainforest_canopy_3t"),
        52, (), min_gap=11.5, min_road=9.0, min_sw=3.5, scale_rng=(0.90, 1.12),
    )
    new_fol += _scatter_foliage_band(
        ctx, rng, ex_fol, (11350.0, 12960.0), (-1, 1), (44.0, 160.0), 17.0,
        ("forest_vn_macro_jungle_carpet", "forest_vn_macro_jungle_carpet", "forest_vn_rainforest_canopy_3t"),
        104, ((12400.0, 12590.0),), min_gap=10.5, min_road=8.5, min_sw=3.0, scale_rng=(0.90, 1.12),
    )

    # Street-life props (after refreshing tree_pts so stalls/signboards stay >= 3.6 m clear of all trees!)
    ctx.refresh_tree_pts(new_fol)
    new_props = _scatter_street_props(
        ctx, rng,
        s_spans=((10880.0, 11350.0), (8050.0, 9020.0), (9620.0, 10880.0), (11350.0, 11700.0), (11920.0, 12920.0)),
        targets={"prop_vn_shop_signboard_cluster": 32, "prop_vn_sidewalk_awning_stall": 16, "prop_vn_orchard_b40_fence": 18},
        s_excl=s2b_excl,
    )

    sector["foliage"].extend(new_fol)
    sector["props"].extend(new_props)
    sector["landuse_zones"].extend(new_lu)
    ts_sh, ts_rm = _clear_stalls_from_trees(sector, ctx)

    v_audit = _verify_sector(sector, aabbs, max_y_map, frozen_before, frozen_props_before, "n_ml_13000")
    if not dry_run:
        _atomic_write_json(SEG02B_PATH, sector)
    return {
        "sector": "seg_02b", "before": before_stats, "after": _sector_snapshot_stats(sector, tris_map),
        "weeds_removed": weed_rm, "honai_ac_rm": honai_ac_rm, "honai_rear_upg": honai_rear_upg,
        "bldg_swaps": s2b_swaps, "carpet_convs": s2b_carpet_conv,
        "ac_fix": (ac_rm, ac_sn), "tb_fix": (tb_rel, tb_rm), "ts_fix": (ts_sh, ts_rm),
        "added_fol": len(new_fol), "added_props": len(new_props), "added_lu": len(new_lu), "audit": v_audit,
    }


# ==============================================================================
# VERIFICATION & STATS
# ==============================================================================
def _sector_snapshot_stats(sector: dict[str, Any], tris_map: dict[str, int]) -> dict[str, Any]:
    km = (float(sector["s_end_m"]) - float(sector["s_start_m"])) / 1000.0
    bldgs = sector.get("buildings") or []
    fol = sector.get("foliage") or []
    props = sector.get("props") or []
    lu = sector.get("landuse_zones") or []
    bc = collections.Counter(v0215._get_asset_type(b) for b in bldgs if isinstance(b, dict))
    fc = collections.Counter(v0215._get_asset_type(f) for f in fol if isinstance(f, dict))
    b_belts = collections.Counter(int(b.get("belt", 1)) for b in bldgs if isinstance(b, dict))
    s21 = {k: bc.get(k, 0) for k in STAGE21_ASSETS}
    k1_bt, k1_ft = _calc_km01_tris(sector, tris_map)
    return {
        "km": round(km, 2), "bldgs": len(bldgs), "b1": b_belts.get(1, 0), "b2": b_belts.get(2, 0), "b3": b_belts.get(3, 0),
        "fol": len(fol), "fol_per_km": round(len(fol) / km, 1),
        "props": len(props), "lu": len(lu), "lu_per_km": round(len(lu) / km, 1),
        "stage21": s21, "stage21_total": sum(s21.values()),
        "wall_4m": bc.get("kit_toe3_facade_wall_4m", 0),
        "wall_gate": bc.get("kit_toe3_kcn_factory_wall_gate", 0),
        "lot_fence": bc.get("kit_vn_corrugated_lot_fence", 0),
        "toe3_trees": fc.get("tree_vn_toe3_frangipani_verge", 0) + fc.get("tree_vn_toe3_ashoka_columnar", 0) + fc.get("tree_vn_toe3_spherical_canopy", 0),
        "macro_carpets": fc.get("forest_vn_macro_jungle_carpet", 0),
        "km01_b_tris": k1_bt, "km01_f_tris": k1_ft,
    }


def _verify_sector(
    sector: dict[str, Any],
    aabbs: dict[str, tuple[float, float, float, float]],
    max_y_map: dict[str, float],
    frozen_before: dict[str, str],
    frozen_props_before: str,
    expected_conn_out: str,
) -> dict[str, Any]:
    sid = str(sector["sector_id"])
    for k in FROZEN_KEYS:
        if _sha_obj(sector.get(k)) != frozen_before[k]:
            raise AssertionError(f"Frozen key '{k}' mutated in {sid}!")
    if _sha_obj([p for p in (sector.get("props") or ()) if _is_frozen_prop(p)]) != frozen_props_before:
        raise AssertionError(f"Frozen traffic lights/poles/lamps mutated in {sid}!")
    if (sector.get("connector_out") or {}).get("node_id") != expected_conn_out:
        raise AssertionError(f"connector_out mismatch in {sid}!")

    raw_s = json.dumps(sector, ensure_ascii=False, separators=(",", ":"))
    neu = audit_text_neutrality_and_emoji(raw_s)
    if neu:
        raise AssertionError(f"Neutrality/0-Emoji violation in {sid}: {neu[:6]}")

    # v0218 8-check pole/wire/lamp audit MUST be 0/0/0/0/0/0/0/0
    pw = v0218.audit_sector(sector, aabbs)
    if pw["total_issues"] != 0:
        raise AssertionError(f"v0218 pole/wire/lamp audit FAILED in {sid}: {pw}")

    # Building-building OBB overlap audit: strictly 0 overlaps on ANY v0225 added/modified building!
    ctx = SectorContext(sector, aabbs)
    b_list = list(ctx.bldg_obbs.items())
    bldgs_raw = sector.get("buildings") or []
    touched_bldg_ids = {
        idx for idx, b in enumerate(bldgs_raw)
        if isinstance(b, dict) and (b.get("v0225_tag") == V0225_TAG or v0215._get_asset_type(b) in STAGE21_ASSETS)
    }
    b_ov_total = 0
    b_ov_touched = 0
    for i in range(len(b_list)):
        bi, (x1, z1, o1) = b_list[i]
        for j in range(i + 1, len(b_list)):
            bj, (x2, z2, o2) = b_list[j]
            if abs(x1 - x2) <= 58.0 and abs(z1 - z2) <= 58.0 and math.hypot(x1 - x2, z1 - z2) <= 58.0 and obb_overlap_sat(o1, o2, pad=0.0):
                b_ov_total += 1
                if bi in touched_bldg_ids or bj in touched_bldg_ids:
                    b_ov_touched += 1
    if b_ov_touched != 0:
        raise AssertionError(f"{sid} has {b_ov_touched} building-building OBB overlap(s) involving v0225 buildings!")

    # Wave 2B Hard Foliage Guards across ALL 3 sectors:
    # 0 v0225 foliage inside/within 2.5m of ANY paved_lots, 0 inside urban/industrial landuse when |lat|<30m!
    fol_lot_bad = 0
    fol_urb_bad = 0
    for f in sector.get("foliage") or ():
        if not (isinstance(f, dict) and f.get("v0225_tag") == V0225_TAG and f.get("pos")):
            continue
        at = v0215._get_asset_type(f)
        x, z, yw, sx, sz = v0215._item_xz_yaw_scale(f)
        bb = aabbs.get(at, (-1.5, 1.5, -1.5, 1.5))
        sf = 0.62 if at == "forest_vn_macro_jungle_carpet" else (0.85 if at.startswith("forest_") else 1.0)
        pts_chk = _obb_samples(v0215.godot_obb_xz(x, z, bb, yw, sx * sf, sz * sf), x, z)
        if not _pts_clear_polys(pts_chk, ctx.all_lots, 2.49):
            fol_lot_bad += 1
        _, lm = ctx.cor.to_slat(x, z)
        if abs(lm) < 30.0 and not _pts_clear_polys(pts_chk, ctx.urban_ind_lu, 6.49):
            fol_urb_bad += 1
    if fol_lot_bad != 0 or fol_urb_bad != 0:
        raise AssertionError(f"{sid} Wave 2B foliage guard FAILED: lot_hits={fol_lot_bad}, urban_sw_hits={fol_urb_bad}")

    # Wave 3 Hard QA-V0225-R1-P1-03 Guards across ALL 3 sectors:
    # 1) floating_rooftop_ac == 0 (0 orphaned, 0 on NO_ROOFTOP_AC_BUILDINGS, 0 > 0.30m off true roof height)
    floating_ac = 0
    for pr in sector.get("props") or ():
        if not (isinstance(pr, dict) and v0215._get_asset_type(pr) == "prop_vn_rooftop_tank_ac_cluster" and pr.get("pos")):
            continue
        px, py, pz = float(pr["pos"][0]), float(pr["pos"][1]), float(pr["pos"][2])
        pbox = [(px - 0.3, pz - 0.3), (px + 0.3, pz - 0.3), (px + 0.3, pz + 0.3), (px - 0.3, pz + 0.3)]
        supp_b = None
        for bi, (bx, bz, bobb) in ctx.bldg_obbs.items():
            if abs(px - bx) <= 35.0 and abs(pz - bz) <= 35.0 and obb_overlap_sat(pbox, bobb, pad=0.6):
                supp_b = bldgs_raw[bi]
                break
        if supp_b is None:
            floating_ac += 1
            continue
        bat = v0215._get_asset_type(supp_b)
        sc = supp_b.get("scale", 1.0)
        sc_y = float(sc[1]) if isinstance(sc, (list, tuple)) and len(sc) >= 2 else (float(sc) if isinstance(sc, (int, float)) else 1.0)
        ry = float(supp_b["pos"][1]) + float(max_y_map.get(bat, 8.0)) * sc_y
        if bat in NO_ROOFTOP_AC_BUILDINGS or abs(py - ry) > 0.30:
            floating_ac += 1

    # 2) tree_bldg_clips == 0 (pad=1.5 m) and 3) tree_stall_clips == 0 (< 3.0 m)
    tree_bldg_clips = 0
    tree_xz: list[tuple[float, float]] = []
    for f in sector.get("foliage") or ():
        if not (isinstance(f, dict) and v0215._get_asset_type(f).startswith("tree_") and f.get("pos")):
            continue
        fx, fz = float(f["pos"][0]), float(f["pos"][2])
        tree_xz.append((fx, fz))
        pbox = [(fx - 0.4, fz - 0.4), (fx + 0.4, fz - 0.4), (fx + 0.4, fz + 0.4), (fx - 0.4, fz + 0.4)]
        if any(abs(fx - bx) <= 35.0 and abs(fz - bz) <= 35.0 and obb_overlap_sat(pbox, bobb, pad=1.5) for _, (bx, bz, bobb) in ctx.bldg_obbs.items()):
            tree_bldg_clips += 1
    tree_stall_clips = 0
    for pr in sector.get("props") or ():
        if not (isinstance(pr, dict) and v0215._get_asset_type(pr) in ("prop_vn_sidewalk_awning_stall", "prop_vn_shop_signboard_cluster") and pr.get("pos")):
            continue
        px, pz = float(pr["pos"][0]), float(pr["pos"][2])
        if any(abs(px - tx) < 3.0 and abs(pz - tz) < 3.0 and math.hypot(px - tx, pz - tz) < 3.0 for tx, tz in tree_xz):
            tree_stall_clips += 1
    if floating_ac != 0 or tree_bldg_clips != 0 or tree_stall_clips != 0:
        raise AssertionError(
            f"{sid} Wave 3 P1-03 guard FAILED: floating_ac={floating_ac}, tree_bldg_clips={tree_bldg_clips}, tree_stall_clips={tree_stall_clips}"
        )
    if sid in ("seg_01_tphcm_bxmd", "seg_02_bienhoa_daugay") and b_ov_total != 0:
        raise AssertionError(f"{sid} MUST have 0 total building-building OBB overlaps, got {b_ov_total}!")

    # Sector-specific domain test guards
    if sid == "seg_01_tphcm_bxmd":
        intr = 0
        for k in ("buildings", "foliage", "props", "hero_placements"):
            for it in sector.get(k) or ():
                if isinstance(it, dict) and isinstance(it.get("pos"), (list, tuple)) and len(it["pos"]) >= 3:
                    dx, dz = float(it["pos"][0]) - ctx.co_xz[0], float(it["pos"][2]) - ctx.co_xz[1]
                    along = dx * ctx.co_tan[0] + dz * ctx.co_tan[1]
                    lat = abs(-dx * ctx.co_tan[1] + dz * ctx.co_tan[0])
                    if (along > 12.0 and lat < 150.0) or (k == "props" and along > 1.0 and lat < 20.0):
                        intr += 1
        if intr != 0:
            raise AssertionError(f"seg_01 has {intr} connector_out intrusion(s)!")

    elif sid == "seg_02_bienhoa_daugay":
        # Wave 2B Fix #1: 0 v0225 buildings in |lat|<46m (s<7820m) & 0 urban_shophouse_row outside NW An Binh!
        bad_buf_b = sum(
            1 for b in (sector.get("buildings") or ())
            if isinstance(b, dict) and b.get("v0225_tag") == V0225_TAG
            and float(b.get("s_m", 0.0)) < 7820.0 and abs(float(b.get("lateral_m", 99.0))) < 46.0
        )
        bad_shop_b = sum(
            1 for b in (sector.get("buildings") or ())
            if isinstance(b, dict) and v0215._get_asset_type(b) in ("kit_vn_urban_shophouse_row_a", "kit_vn_urban_shophouse_row_b")
            and not (float(b.get("s_m", 0.0)) >= 7820.0 and float(b.get("lateral_m", 0.0)) < -20.0)
        )
        if bad_buf_b != 0 or bad_shop_b != 0:
            raise AssertionError(f"seg_02 Wave 2B green-buffer guard FAILED: buf_b={bad_buf_b} bad_shop={bad_shop_b}")
        bad_kcn = sum(
            1 for b in (sector.get("buildings") or ())
            if isinstance(b, dict) and v0215._get_asset_type(b) == "kit_toe3_kcn_factory_wall_gate"
            and abs(float(b.get("lateral_m", 0.0))) >= 50.0 and int(b.get("belt", 1)) == 1
        )
        bad_fol = sum(
            1 for f in (sector.get("foliage") or ())
            if isinstance(f, dict) and abs(float(f.get("lateral_m", 0.0))) >= 40.0 and int(f.get("belt", 1)) < 2
        )
        if bad_kcn != 0 or bad_fol != 0:
            raise AssertionError(f"seg_02 p2_04_ok FAILED: bad_kcn={bad_kcn} bad_fol={bad_fol}")
        bc = collections.Counter(v0215._get_asset_type(b) for b in sector["buildings"])
        fc = collections.Counter(v0215._get_asset_type(f) for f in sector["foliage"])
        for req_k, cnt in (
            ("kit_toe3_kcn_factory_wall_gate", bc["kit_toe3_kcn_factory_wall_gate"]),
            ("tree_vn_toe3_frangipani_verge", fc["tree_vn_toe3_frangipani_verge"]),
            ("tree_vn_toe3_ashoka_columnar", fc["tree_vn_toe3_ashoka_columnar"]),
            ("tree_vn_toe3_spherical_canopy", fc["tree_vn_toe3_spherical_canopy"]),
        ):
            if cnt < 2:
                raise AssertionError(f"seg_02 Suite 24 asset guard FAILED: {req_k}={cnt} < 2")

        early_b1_t = {
            v0215._get_asset_type(b) for b in sector["buildings"]
            if isinstance(b, dict) and int(b.get("belt", 2)) <= 1 and float(b.get("s_m", 9999.0)) <= 6350.0
        }
        if len(early_b1_t) > 4:
            raise AssertionError(f"seg_02 s<=6350 Belt-1 unique asset types {len(early_b1_t)} > 4: {sorted(early_b1_t)}")

    elif sid == "seg_02b_tamhiep_daugiay":
        bad_boug = sum(
            1 for f in (sector.get("foliage") or ())
            if isinstance(f, dict) and v0215._get_asset_type(f) == "shrub_vn_bougainvillea"
            and f.get("pos") and not _pts_clear_polys([(float(f["pos"][0]), float(f["pos"][2]))], ctx.km05_no_boug, 0.0)
        )
        bad_weed = sum(
            1 for f in (sector.get("foliage") or ())
            if isinstance(f, dict) and v0215._get_asset_type(f) == "shrub_vn_toe3_verge_weed_c"
            and f.get("pos") and not _pts_clear_polys([(float(f["pos"][0]), float(f["pos"][2]))], ctx.all_lots, 0.0)
        )
        if bad_boug != 0 or bad_weed != 0:
            raise AssertionError(f"seg_02b p2_05_ok/weed FAILED: bad_boug={bad_boug} bad_weed={bad_weed}")

    return {
        "v0225_bldg_overlaps": b_ov_touched, "legacy_bldg_overlaps": b_ov_total, "pole_wire_issues": pw["total_issues"],
        "fol_lot_bad": fol_lot_bad, "fol_urb_bad": fol_urb_bad,
        "floating_ac": floating_ac, "tree_bldg_clips": tree_bldg_clips, "tree_stall_clips": tree_stall_clips,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="v0.2.25 Rev 6.6 Realism Overhaul (seg_01, seg_02, seg_02b)")
    parser.add_argument("--dry-run", action="store_true", help="Compute & verify without writing JSON files.")
    args = parser.parse_args()

    aabbs = v0215.load_catalog_true_aabbs()
    tris_map = _load_glb_tris()
    max_y_map = _load_glb_max_y()
    results = [
        overhaul_seg01(aabbs, tris_map, max_y_map, args.dry_run),
        overhaul_seg02(aabbs, tris_map, max_y_map, args.dry_run),
        overhaul_seg02b(aabbs, tris_map, max_y_map, args.dry_run),
    ]

    print("=== BSVN v0.2.25 (BSVN-045) REV 6.6 OVERHAUL SUMMARY ===")
    for r in results:
        b, a = r["before"], r["after"]
        print(
            f"[{r['sector']:7s}] Bldgs {b['bldgs']}->{a['bldgs']} (B1:{b['b1']}->{a['b1']}, B2:{b['b2']}->{a['b2']}, B3:{b['b3']}->{a['b3']}) | "
            f"Fol {b['fol']}({b['fol_per_km']}/km)->{a['fol']}({a['fol_per_km']}/km) | "
            f"Props {b['props']}->{a['props']} (+{r['added_props']}) | "
            f"LU {b['lu']}({b['lu_per_km']}/km)->{a['lu']}({a['lu_per_km']}/km) | "
            f"Stage21={a['stage21_total']} {a['stage21']} | Carpets={a['macro_carpets']} | "
            f"Audit={r['audit']}"
        )
        if r["sector"] == "seg_01":
            print(
                f"          seg_01 P2/Prim: trailer={r['p2_trailer_fixed']}, bboard={r['p2_billboard_fixed']}, seated={r['p2_seated_b23']}, "
                f"k1_trim={r['k1_trimmed']}, ba_b2_dn={r['ba_b2_downgraded']}, k1_r3u={r['k1_row3u_swapped']}, k1_thb={r['k1_thb_swapped']}, "
                f"swaps={r['bldg_swaps']}, f_trim={r['fol_trimmed']}, ac={r['ac_fix']}, tb={r['tb_fix']}, ts={r['ts_fix']} | "
                f"km01={r['km01_tris_before']}->{r['km01_tris_after']}, s400_1220={r['s400_tris'][0]}->{r['s400_tris'][1]}, ba1220_1980={r['ba_tris'][0]}->{r['ba_tris'][1]}, tv1800_2950={r['tv_tris']}"
            )
        elif r["sector"] == "seg_02":
            print(
                f"          seg_02 P2/KCN: wall4m={b['wall_4m']}->{a['wall_4m']}, wall_gate={b['wall_gate']}->{a['wall_gate']}, "
                f"lot_fence={b['lot_fence']}->{a['lot_fence']}, toe3_trees={b['toe3_trees']}->{a['toe3_trees']}, "
                f"early_b1_types={r['early_b1_types']}, b1_prom={r['b1_promoted']}, ac={r['ac_fix']}, tb={r['tb_fix']}, ts={r['ts_fix']}"
            )
        elif r["sector"] == "seg_02b":
            print(
                f"          seg_02b P2: weeds_rm={r['weeds_removed']}, honai_ac_rm={r['honai_ac_rm']}, "
                f"honai_rear_upg={r['honai_rear_upg']}, swaps={r['bldg_swaps']}, ac={r['ac_fix']}, tb={r['tb_fix']}, ts={r['ts_fix']}"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
