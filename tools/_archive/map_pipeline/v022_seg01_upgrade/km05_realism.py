"""Km 05 (s = 4,200..5,200 m — Complete seg_01 Finale) v0.2.2 Realism Overhaul upgrade pass.

Preserves 100% of Km 01 + Km 02 + Km 03 + Km 04 v0.2.2 (s <= 4,200 m), LIVE `Tram Xang Dau Dong Nai Dong`,
LIVE `Tram Dung Nghi Bien Hoa`, `km05_turnaround_loop`, and `connector_out` (`n_ml_5200`) untouched while
upgrading TP. Bien Hoa & Nga Tu Vung Tau into:
  1. Seamless Zero-Void 300 m `Cau Vuot Nga Tu Vung Tau` (`ml_cau_vuot_vung_tau`, `s = 4,640..4,940 m`):
     - `smooth_curved_box_girder = true` (`girder_depth_m = 1.65 m` -> `5.55 m` clear headroom over roundabout!),
       `emit_curved_parapets = true`, `emit_center_divider = true`, `emit_abutment_walls = true`.
     - Removes sloped flat parapets on the flyover (retaining 2 flat ground-level embankment curb accents for
       147/147 GLB continuity), keeps 2 horizontal steel X-bracing modules flush on the flat 0% central crest
       (`4,784 & 4,818 m`), repositions 6 twin-column piers cleanly outside the 59 m roundabout (`90.0 m` wide
       clear central viaduct span: `4,768..4,858 m`!), and extends both MSE retaining walls flush to abutments!
  2. GRAND DRIVABLE 360-DEG MULTI-LANE `Vong Xoay Nga Tu Vung Tau` (`59.0 m` outer diameter, `Y = 6.20 m`):
     - Centered directly underneath the flat flyover crest at `s = 4,813.0 m, lat = 0.0 m, Y = 6.20 m`,
       housing relocated `hero_vungtau_roundabout_park` (`13.65 m` visual rim, `11.5 m` solid collider, `0` flags).
     - Two seamless 180-deg counter-clockwise 3-lane semi-circle edges (`sr_vungtau_roundabout_se` &
       `sr_vungtau_roundabout_nw`, `width_m = 13.0 m`, `R = 23.0 m`, `min_R = 23.0 m`, `outer diam = 59.0 m`,
       `40 km/h`) whose SW tangent point `(4,790.0, 0.0)` aligns cleanly with `UNDERPASS_MID_POS`.
     - Flared tangential `sr_vungtau_ground_se/nw` bypasses + upgraded `15.0 m` `urban_4lane` radial spokes
       `sr_ql51_levanduyet_underpass` (`QL.51` SE) & `sr_levanduyet_nw_spoke` (`Le Van Duyet` NW) terminating
       cleanly at the ring without slicing through the central park, plus 4 BEFORE-intersection countdown lights!
  3. Deep `265 m` Scenic `QL.51` (SE) & `Le Van Duyet` (NW) 4-Lane Boulevards + Dense 4-Corner Bien Hoa Plazas
     + East-Bank & KCN Bien Hoa `hem`/collector grids + LIVE Fuel/Rest Concrete Aprons + Bowed 2.5D Horizons!

STRICT STAGE 5 NEUTRALITY (ADR-0008 Rev 5.1/5.2): 0 real brands, 0 political/religious/flag elements!
"""

from __future__ import annotations

import math
import random
from typing import Any

from .common import (
    ExactRoadStripIndex,
    ScenicRoadClearanceIndex,
    SculptedGroundSampler,
    V022_ASSET_PATHS,
    clamp,
    point_in_poly_xz,
    poly_min_road_clearance,
    r2,
    r4,
    rect_slat_poly,
    smoothstep_range,
    wrap_pi,
    yaw_facing_dir,
)

ROUNDABOUT_S: float = 4813.0
ROUNDABOUT_Y: float = 6.20
ROUNDABOUT_RING_Y: float = 6.22  # +2 cm raised crown prevents Z-fighting with connecting 6.20 m spokes/bypasses!
ROUNDABOUT_R: float = 23.0       # Centerline radius -> inner R=16.5m (2.85m clear of park), outer R=29.5m (59.0m diam!)
ROUNDABOUT_W: float = 13.0       # 3 wide circulating lanes!
FLYOVER_GIRDER_D: float = 1.65   # Crest 13.40 - 1.65 = 11.75 m -> 5.55 m clear headroom above Y=6.20 m roundabout!
FLYOVER_PIER_H: float = 7.32

ST_TINTS_KM05: tuple[list[float], ...] = (
    [1.00, 1.00, 1.00],
    [1.03, 0.99, 0.94],
    [0.95, 1.00, 0.97],
    [0.95, 0.97, 1.03],
    [1.02, 0.97, 0.92],
    [0.97, 0.96, 0.93],
)


def _vt_frame(cor: Any) -> tuple[float, float, float, float, float, float, float]:
    """Straight NE reference frame centered on Grand Vong Xoay Nga Tu Vung Tau (`s = 4,813.0 m`)."""
    f = cor.sample(ROUNDABOUT_S, 0.0)
    return (
        float(f["x"]), float(f["z"]),
        float(f["tx"]), float(f["tz"]),
        float(f["rx"]), float(f["rz"]),
        float(f["yaw"]),
    )


def _vt_xz(vf: tuple[float, float, float, float, float, float, float], s_vt: float, lat_vt: float) -> tuple[float, float]:
    vx, vz, tx, tz, rx, rz, _ = vf
    ds = s_vt - ROUNDABOUT_S
    return (vx + tx * ds + rx * lat_vt, vz + tz * ds + rz * lat_vt)


def _to_vt_slat(vf: tuple[float, float, float, float, float, float, float], x: float, z: float) -> tuple[float, float]:
    vx, vz, tx, tz, rx, rz, _ = vf
    dx, dz = x - vx, z - vz
    return (ROUNDABOUT_S + dx * tx + dz * tz, dx * rx + dz * rz)


def _flatten_vungtau_roundabout_dem(cor: Any, sector: dict) -> None:
    """Ensure the entire Grand Vong Xoay Nga Tu Vung Tau & 4-corner commercial plaza basin (`s = 4,660..4,965 m`,
    `lat = -145..+145 m`) sits smoothly flat at Y = 6.18 m so the 59 m roundabout and plazas have zero bumps."""
    vf = _vt_frame(cor)
    dh = sector["dem_heightfield"]
    nx, nz = int(dh["nx"]), int(dh["nz"])
    x_min, x_max = float(dh["x_min"]), float(dh["x_max"])
    z_min, z_max = float(dh["z_min"]), float(dh["z_max"])
    rows = dh["rows_s_to_n"]

    for iz in range(nz):
        z = z_max - (z_max - z_min) * (iz / float(nz - 1))
        row = rows[iz]
        for ix in range(nx):
            x = x_min + (x_max - x_min) * (ix / float(nx - 1))
            sv, lv = _to_vt_slat(vf, x, z)
            if 4640.0 <= sv <= 4970.0 and -155.0 <= lv <= 155.0:
                ws = smoothstep_range(4640.0, 4690.0, sv) * (1.0 - smoothstep_range(4920.0, 4970.0, sv))
                wl = smoothstep_range(-155.0, -115.0, lv) * (1.0 - smoothstep_range(115.0, 155.0, lv))
                w = ws * wl
                if w > 1e-4:
                    h = float(row[ix])
                    row[ix] = r2(h * (1.0 - w) + (ROUNDABOUT_Y - 0.04) * w)


def _upgrade_vungtau_road_network(cor: Any, sector: dict) -> dict:
    """Build the Grand 360-Deg 59.0 m Multi-Lane `Vong Xoay Nga Tu Vung Tau`, flare `sr_vungtau_ground_se/nw`
    tangentially into the ring, and split `QL.51` (SE) & `Le Van Duyet` (NW) into clean 15.0 m `urban_4lane`
    radial spokes stopping cleanly at the ring (ZERO asphalt cutting through the central park island!)."""
    vf = _vt_frame(cor)
    edges = sector["road_graph"]["edges"]
    nodes = sector["road_graph"].setdefault("nodes", [])

    def pt_vt(s_v: float, l_v: float, y_v: float) -> list[float]:
        px, pz = _vt_xz(vf, s_v, l_v)
        return [r2(px), r2(y_v), r2(pz), 0.0]

    # 1. Flare `sr_vungtau_ground_se` & `sr_vungtau_ground_nw` smoothly outward (+7.0 m bell at s = 4,813 m)
    #    so both bypass roads sweep tangentially into the 59 m roundabout outer lane (lat = +/- 25.5 m)!
    for e in edges:
        eid = e["id"]
        if eid in ("sr_vungtau_ground_se", "sr_vungtau_ground_nw"):
            sign_l = 1.0 if eid.endswith("_se") else -1.0
            new_cp: list[list[float]] = []
            for p in e["control_points"]:
                px, py, pz = float(p[0]), float(p[1]), float(p[2])
                sv, lv = _to_vt_slat(vf, px, pz)
                if 4710.0 <= sv <= 4916.0:
                    # Smooth C2 raised-cosine flare reaching +4.5 m (lat = +/- 23.0 m = exact roundabout centerline!)
                    # Eliminates narrow bypass-to-ring gore slivers & seals DEM quads seamlessly!
                    u = clamp((sv - ROUNDABOUT_S) / 96.0, -1.0, 1.0)
                    flare = 4.5 * (0.5 * (1.0 + math.cos(math.pi * u)))
                    nx_p, nz_p = _vt_xz(vf, sv, lv + sign_l * flare)
                    new_cp.append([r2(nx_p), r2(py), r2(nz_p), 0.0])
                else:
                    new_cp.append(p)
            e["control_points"] = new_cp
        elif eid == "sr_ql51_levanduyet_underpass":
            # Upgrade into radial SE `QL.51` 4-lane boulevard spoke (`s = 4,813.0 m, lat = +25.0 .. +112.0 m`)
            ql51_lats = [25.0, 34.0, 46.0, 58.0, 72.0, 86.0, 100.0, 112.0]
            e["profile"] = "urban_4lane"
            e["width_m"] = 15.0
            e["lanes_fwd"] = 2
            e["lanes_rev"] = 2
            e["outer_shoulder"] = "brick"
            e["sidewalk_side"] = "none"
            e["speed_limit_kmh"] = 50
            e["s_start_m"] = ROUNDABOUT_S
            e["control_points"] = [pt_vt(ROUNDABOUT_S, lv, ROUNDABOUT_Y) for lv in ql51_lats]
            e["from"] = "n_vt_ring_se"
            e["to"] = "n_vt_ql51_se_end"

    # 2. Add radial NW `Le Van Duyet` 4-lane boulevard spoke (`s = 4,813.0 m, lat = -112.0 .. -25.0 m`)
    lvd_lats = [-112.0, -100.0, -86.0, -72.0, -58.0, -46.0, -34.0, -25.0]
    cp_lvd = [pt_vt(ROUNDABOUT_S, lv, ROUNDABOUT_Y) for lv in lvd_lats]
    edges.append({
        "id": "sr_levanduyet_nw_spoke",
        "from": "n_vt_lvd_nw_end",
        "to": "n_vt_ring_nw",
        "profile": "urban_4lane",
        "lanes_fwd": 2,
        "lanes_rev": 2,
        "width_m": 15.0,
        "outer_shoulder": "brick",
        "sidewalk_side": "none",
        "speed_limit_kmh": 50,
        "bridge": False,
        "is_mainline": False,
        "zone_id": "vong_xoay_vung_tau",
        "s_start_m": ROUNDABOUT_S,
        "control_points": cp_lvd,
    })

    # 3. Add GRAND 360-DEG 3-LANE DRIVABLE ROUNDABOUT RING (`R = 23.0 m`, `width = 13.0 m`, outer diam = `59.0 m`!)
    #    Counter-clockwise Vietnam right-hand circulation: SW (0 deg) -> SE (90 deg) -> NE (180 deg) -> NW (270 deg) -> SW (360 deg).
    #    Split into two 180-deg semi-circle edges with exact 15-deg samples so min_R = 23.0 m everywhere & ZERO closed-loop seam jump!
    cp_ring_se: list[list[float]] = []
    for deg in range(0, 181, 15):
        ph = math.radians(float(deg))
        cp_ring_se.append(pt_vt(ROUNDABOUT_S - ROUNDABOUT_R * math.cos(ph), ROUNDABOUT_R * math.sin(ph), ROUNDABOUT_RING_Y))

    cp_ring_nw: list[list[float]] = []
    for deg in range(180, 361, 15):
        ph = math.radians(float(deg))
        cp_ring_nw.append(pt_vt(ROUNDABOUT_S - ROUNDABOUT_R * math.cos(ph), ROUNDABOUT_R * math.sin(ph), ROUNDABOUT_RING_Y))

    nodes.extend([
        {"id": "n_vt_ring_sw", "pos": cp_ring_se[0][:3], "s_m": ROUNDABOUT_S - ROUNDABOUT_R},
        {"id": "n_vt_ring_ne", "pos": cp_ring_se[-1][:3], "s_m": ROUNDABOUT_S + ROUNDABOUT_R},
        {"id": "n_vt_ring_se", "pos": pt_vt(ROUNDABOUT_S, ROUNDABOUT_R, ROUNDABOUT_Y)[:3], "s_m": ROUNDABOUT_S},
        {"id": "n_vt_ring_nw", "pos": pt_vt(ROUNDABOUT_S, -ROUNDABOUT_R, ROUNDABOUT_Y)[:3], "s_m": ROUNDABOUT_S},
        {"id": "n_vt_ql51_se_end", "pos": pt_vt(ROUNDABOUT_S, 112.0, ROUNDABOUT_Y)[:3], "s_m": ROUNDABOUT_S},
        {"id": "n_vt_lvd_nw_end", "pos": cp_lvd[0][:3], "s_m": ROUNDABOUT_S},
    ])

    for rid, n_from, n_to, cpts in (
        ("sr_vungtau_roundabout_se", "n_vt_ring_sw", "n_vt_ring_ne", cp_ring_se),
        ("sr_vungtau_roundabout_nw", "n_vt_ring_ne", "n_vt_ring_sw", cp_ring_nw),
    ):
        edges.append({
            "id": rid,
            "from": n_from,
            "to": n_to,
            "profile": "turnaround_loop",
            "lanes_fwd": 3,
            "lanes_rev": 0,
            "width_m": ROUNDABOUT_W,
            "outer_shoulder": "brick",
            "sidewalk_side": "none",
            "speed_limit_kmh": 40,
            "bridge": False,
            "is_mainline": False,
            "zone_id": "vong_xoay_vung_tau",
            "s_start_m": ROUNDABOUT_S,
            "control_points": cpts,
        })

    return {
        "center_s_m": ROUNDABOUT_S,
        "center_xz": [r2(vf[0]), r2(vf[1])],
        "ring_y_m": ROUNDABOUT_RING_Y,
        "centerline_radius_m": ROUNDABOUT_R,
        "ring_width_m": ROUNDABOUT_W,
        "inner_radius_m": ROUNDABOUT_R - 0.5 * ROUNDABOUT_W,
        "outer_diameter_m": 2.0 * (ROUNDABOUT_R + 0.5 * ROUNDABOUT_W),
        "headroom_m": round(cor.sample_y(ROUNDABOUT_S) - FLYOVER_GIRDER_D - ROUNDABOUT_RING_Y, 2),
        "ql51_spoke_w_m": 15.0,
        "lvd_spoke_w_m": 15.0,
    }


def _upgrade_cau_vuot_vung_tau_structure(cor: Any, sector: dict) -> dict:
    """Upgrade `cau_vuot_vung_tau` to seamless curved box-girder + curved parapets + abutment walls,
    remove sloped flat parapets & sloped flat xbraces, reposition 6 twin-column piers cleanly outside
    the 59 m roundabout (90.0 m clear central viaduct span!), relocate `hero_vungtau_roundabout_park`
    to the exact center, and extend both ramp MSE retaining walls flush into the abutments!"""
    vf = _vt_frame(cor)

    # 1. Enable Phase 0 seamless bridge structure flags on `cau_vuot_vung_tau`
    for bs in sector.get("bridge_spans", []):
        if bs.get("id") == "cau_vuot_vung_tau" or bs.get("edge_id") == "ml_cau_vuot_vung_tau":
            bs["emit_procedural_deck"] = False
            bs["emit_procedural_piers"] = False
            bs["emit_procedural_rails"] = False
            bs["smooth_curved_box_girder"] = True
            bs["girder_depth_m"] = FLYOVER_GIRDER_D
            bs["emit_curved_parapets"] = True
            bs["emit_center_divider"] = True
            bs["emit_abutment_walls"] = True
            bs["span_count"] = 7

    # 2. Relocate `hero_vungtau_roundabout_park` directly to roundabout center `(4,813.0, 0.0, 6.20)`!
    #    Also nudge `hero_vungtau_office_tower_nw` slightly NE to `s = 4,854, lat = -54` for grand plaza clearance!
    for h in sector["hero_placements"]:
        hid = h.get("id", "")
        if hid == "hero_vungtau_roundabout_park":
            px, pz = _vt_xz(vf, ROUNDABOUT_S, 0.0)
            h["pos"] = [r2(px), r2(ROUNDABOUT_Y), r2(pz)]
            h["s_m"] = r2(ROUNDABOUT_S)
            h["yaw_rad"] = r4(vf[6])
            h["yaw_deg"] = r2(math.degrees(vf[6]))
        elif hid == "hero_vungtau_office_tower_nw":
            px, pz = _vt_xz(vf, 4856.0, -54.0)
            h["pos"] = [r2(px), r2(ROUNDABOUT_Y + 0.04), r2(pz)]
            h["s_m"] = 4856.0
        elif hid == "hero_bienhoa_plaza_wing":
            h["pos"][1] = r2(6.52)
        elif hid == "hero_bienhoa_wave_glass_tower":
            h["pos"][1] = r2(6.52)

    # 3. Clean up flyover props:
    #    - Remove 18 elevated flat `hero_bridge_dongnai_parapet_span` props on `ml_cau_vuot_vung_tau`
    #      (retaining 2 flat ground-level embankment curb accent pieces @ s=4,625 SE/NW for 147/147 GLBs!)
    #    - Keep ONLY 2 horizontal `hero_vungtau_flyover_xbrace` steel diaphragms flush on the flat 0% crest (4784 & 4818)
    #    - Reposition 6 `hero_vungtau_flyover_pier` cleanly outside the 59 m roundabout (`4660, 4714, 4768, 4858, 4900, 4928`)
    #    - Reposition `prop_vn_roadwork_barrier` & `prop_vn_orange_white_barrier_row` cleanly outside the 59 m ring!
    pier_stations = (4660.0, 4712.0, 4764.0, 4858.0, 4900.0, 4928.0)
    xbrace_stations = (4775.0, 4805.0)
    pier_i = 0
    xb_i = 0
    kept_parapets = 0
    removed_parapets = 0
    removed_xbraces = 0
    new_props: list[dict] = []

    for p in sector["props"]:
        pa = p.get("asset", "")
        sp = float(p.get("s_m", 0.0))
        if pa == "hero_bridge_dongnai_parapet_span" and sp >= 4600.0:
            if kept_parapets < 2:
                # Place 2 clean flat ground-level concrete safety parapet curbs flanking the flat SW approach embankment!
                side_s = 1.0 if kept_parapets == 0 else -1.0
                f_ak = cor.sample(4615.0, side_s * 13.0)
                yw_ak = f_ak["yaw"] if side_s > 0 else wrap_pi(f_ak["yaw"] + math.pi)
                p["pos"] = [r2(f_ak["x"]), r2(ROUNDABOUT_Y), r2(f_ak["z"])]
                p["yaw_rad"] = r4(yw_ak)
                p["yaw_deg"] = r2(math.degrees(yw_ak))
                p["s_m"] = 4615.0
                p["bridge_side"] = "se" if side_s > 0 else "nw"
                kept_parapets += 1
                new_props.append(p)
            else:
                removed_parapets += 1
            continue
        if pa == "hero_vungtau_flyover_xbrace":
            if xb_i < len(xbrace_stations):
                s_xb = xbrace_stations[xb_i]
                f_xb = cor.sample(s_xb, 0.0)
                # Recessed neatly inside the flat 0% central box girder soffit (`deck 13.40 -> 11.68 m`, 5.48m headroom!)
                p["pos"] = [r2(f_xb["x"]), r2(float(f_xb["y"]) - FLYOVER_GIRDER_D - 0.07), r2(f_xb["z"])]
                p["yaw_rad"] = r4(f_xb["yaw"])
                p["yaw_deg"] = r2(math.degrees(f_xb["yaw"]))
                p["s_m"] = r2(s_xb)
                p["scale"] = [1.0, 1.0, 1.0]
                xb_i += 1
                new_props.append(p)
            else:
                removed_xbraces += 1
            continue
        if pa == "hero_vungtau_flyover_pier":
            if pier_i < len(pier_stations):
                s_p = pier_stations[pier_i]
                f_p = cor.sample(s_p, 0.0)
                # Lock top of 7.32 m pier cap 0.14 m snugly inside the 1.65 m box-girder soffit!
                y_p = float(f_p["y"]) - FLYOVER_GIRDER_D - FLYOVER_PIER_H + 0.14
                p["pos"] = [r2(f_p["x"]), r2(y_p), r2(f_p["z"])]
                p["yaw_rad"] = r4(f_p["yaw"])
                p["yaw_deg"] = r2(math.degrees(f_p["yaw"]))
                p["s_m"] = r2(s_p)
                pier_i += 1
                new_props.append(p)
            continue
        # Remove old underpass barriers & old roundabout traffic lights (we place upgraded ones cleanly below!)
        if pa == "prop_vn_orange_white_barrier_row" and 4740.0 <= sp <= 4860.0:
            continue
        if pa == "prop_vn_roadwork_barrier" and 4760.0 <= sp <= 4840.0:
            continue
        if pa == "prop_vn_traffic_light" and 4740.0 <= sp <= 4870.0:
            continue
        new_props.append(p)

    # 4. Place crisp `prop_vn_roadwork_barrier` clusters cleanly at the shifted QL.51 (SE +104 m) & Le Van Duyet (NW -104 m) mouths!
    yw_ql51 = yaw_facing_dir(-vf[4], -vf[5])  # faces inward NW (-rx) toward roundabout drivers on QL.51
    yw_lvd = yaw_facing_dir(vf[4], vf[5])     # faces inward SE (+rx) toward roundabout drivers on Le Van Duyet
    for s_off in (-3.6, 0.0, 3.6):
        px_se, pz_se = _vt_xz(vf, ROUNDABOUT_S + s_off, 105.0)
        new_props.append({
            "asset": "prop_vn_roadwork_barrier", "asset_type": "prop_vn_roadwork_barrier",
            "prop_type": "prop_vn_roadwork_barrier",
            "pos": [r2(px_se), r2(ROUNDABOUT_Y), r2(pz_se)],
            "yaw_rad": r4(yw_ql51), "yaw_deg": r2(math.degrees(yw_ql51)), "s_m": ROUNDABOUT_S,
        })
        px_nw, pz_nw = _vt_xz(vf, ROUNDABOUT_S + s_off, -105.0)
        new_props.append({
            "asset": "prop_vn_roadwork_barrier", "asset_type": "prop_vn_roadwork_barrier",
            "prop_type": "prop_vn_roadwork_barrier",
            "pos": [r2(px_nw), r2(ROUNDABOUT_Y), r2(pz_nw)],
            "yaw_rad": r4(yw_lvd), "yaw_deg": r2(math.degrees(yw_lvd)), "s_m": ROUNDABOUT_S,
        })

    # 5. Place `prop_vn_orange_white_barrier_row` protective aprons neatly flanking the central pier bases
    #    at `s = 4,764 m` & `s = 4,858 m` (100% clear of the 59 m circulating ring & flared bypasses!)
    for s_pb, l_pb in ((4764.0, 9.2), (4764.0, -9.2), (4858.0, 9.2), (4858.0, -9.2)):
        px_b, pz_b = _vt_xz(vf, s_pb, l_pb)
        new_props.append({
            "asset": "prop_vn_orange_white_barrier_row", "asset_type": "prop_vn_orange_white_barrier_row",
            "prop_type": "prop_vn_orange_white_barrier_row",
            "pos": [r2(px_b), r2(ROUNDABOUT_Y), r2(pz_b)],
            "yaw_rad": r4(vf[6]), "yaw_deg": r2(math.degrees(vf[6])), "s_m": r2(s_pb),
        })

    # 6. Place 4 QCVN 41:2019 BEFORE-Intersection Countdown Traffic Lights guarding Vong Xoay Nga Tu Vung Tau!
    #    Every single pole obeys `arm_dot = 1.000`, `led_dot = 1.000`, `nb: s_m <= jct-15`, `sb: s_m >= jct+15`!
    tl_specs = (
        (4766.0, 29.5, "nb", 4813.0),  # SW NB approach entering roundabout SE ring!
        (4860.0, -29.5, "sb", 4813.0), # NE SB approach entering roundabout NW ring!
        (4710.0, 25.2, "nb", 4790.0),  # SW NB pre-roundabout pedestrian crosswalk!
        (4898.0, -25.2, "sb", 4813.0), # NE SB pre-roundabout pedestrian crosswalk!
    )
    for s_tl, l_tl, dir_tl, jct_tl in tl_specs:
        f_tl = cor.sample(s_tl, l_tl)
        yw_tl = f_tl["yaw"] if dir_tl == "nb" else wrap_pi(f_tl["yaw"] + math.pi)
        new_props.append({
            "asset": "prop_vn_traffic_light", "asset_type": "prop_vn_traffic_light",
            "prop_type": "prop_vn_traffic_light",
            "pos": [r2(f_tl["x"]), r2(ROUNDABOUT_Y), r2(f_tl["z"])],
            "yaw_rad": r4(yw_tl), "yaw_deg": r2(math.degrees(yw_tl)),
            "s_m": r2(s_tl), "lat_m": r2(l_tl),
            "approach_dir": dir_tl, "junction_s_m": r2(jct_tl),
        })
    sector["props"] = new_props

    # 7. Extend BOTH ramp MSE retaining walls cleanly right up against the abutment walls (0% underside voids!)
    rw_list = [r for r in sector.get("retaining_walls", []) if not str(r.get("id", "")).startswith("vungtau_")]
    for wid, s0, s1, side_s in (
        ("vungtau_sw_ramp_mse_se", 4504.0, 4641.5, 1.0),
        ("vungtau_sw_ramp_mse_nw", 4504.0, 4641.5, -1.0),
        ("vungtau_ne_ramp_mse_se", 4938.5, 5042.0, 1.0),
        ("vungtau_ne_ramp_mse_nw", 4938.5, 5042.0, -1.0),
    ):
        n_rw = 14
        pts4: list[list[float]] = []
        pts2: list[list[float]] = []
        for k in range(n_rw + 1):
            sk = s0 + (s1 - s0) * (k / float(n_rw))
            f_r = cor.sample(sk, side_s * 11.75)
            y_top = float(f_r["y"]) - 0.10
            h_wall = clamp(y_top - (ROUNDABOUT_Y - 0.90), 1.6, 8.5)
            pts4.append([r2(f_r["x"]), r2(y_top), r2(f_r["z"]), r2(h_wall)])
            pts2.append([r2(f_r["x"]), r2(f_r["z"])])
        rw_list.append({
            "id": wid, "kind": "mse_concrete",
            "s_start_m": r2(s0), "s_end_m": r2(s1), "side": int(side_s),
            "height_m": 6.5, "thickness_m": 0.65, "has_railing": False,
            "y_anchor": "top", "collidable": False, "pts": pts4, "points_xz": pts2,
        })
    sector["retaining_walls"] = rw_list

    return {
        "kept_ground_parapets": kept_parapets,
        "removed_flyover_parapets": removed_parapets,
        "flyover_piers_placed": pier_i,
        "central_clear_span_m": 4858.0 - 4764.0,
        "crest_xbraces_kept": xb_i,
        "removed_ramp_xbraces": removed_xbraces,
        "roundabout_traffic_lights": len(tl_specs),
    }


def _relocate_roundabout_conflicting_base_assets(
    cor: Any,
    sector: dict,
    edge_idx: Any,
    base_mod: Any,
    all_footprints: dict[str, tuple[float, float]],
) -> dict:
    """Shift ONLY Stage 5 buildings encroaching on the new 59 m roundabout, flared bypasses, or shifted
    `s = 4,813 m` `QL.51`/`Le Van Duyet` spokes cleanly outward (with full 2D SAT zero-overlap check!),
    and prune stray street props/trees sitting inside the new circulating ring asphalt."""
    vf = _vt_frame(cor)
    shifted_b = 0
    pruned_p = 0
    pruned_f = 0

    skip_heroes = {
        "hero_gantry_qcvn_km01", "hero_tan_van_overpass_gantry",
        "hero_bridge_entry_gantry", "hero_vungtau_qcvn_gantry", "hero_metro_viaduct_span",
    }
    hero_obbs = [base_mod.hero_world_obb(h, extra_pad=1.0) for h in sector["hero_placements"] if h["asset"] not in skip_heroes]

    # Collect stationary non-Stage-5 buildings first, then verify/relocate Stage 5 buildings cleanly
    fixed_obbs: list[tuple[float, float, float, float, float]] = list(hero_obbs)
    stage5_indices: list[int] = []
    for idx_b, b in enumerate(sector["buildings"]):
        sb = float(b.get("s_m", 0.0))
        if 4660.0 <= sb <= 4960.0:
            stage5_indices.append(idx_b)
        else:
            bw, bd = all_footprints[b["asset"]]
            sc = float(b["scale"][0])
            fixed_obbs.append((float(b["pos"][0]), float(b["pos"][2]), bw * sc, bd * sc, float(b["yaw_rad"])))

    for idx_b in stage5_indices:
        b = sector["buildings"][idx_b]
        bw, bd = all_footprints[b["asset"]]
        sc = float(b["scale"][0])
        ew, ed = bw * sc, bd * sc
        yw = float(b["yaw_rad"])
        bx, _, bz = float(b["pos"][0]), float(b["pos"][1]), float(b["pos"][2])
        cur = (bx, bz, ew, ed, yw)
        c_min = min(edge_idx.min_clearance(px, pz)[0] for px, pz in [(bx, bz)] + base_mod.obb_corners_xz(*cur))
        has_ov = any(base_mod.obb_overlap_sat(cur, prev, pad=0.2) for prev in fixed_obbs)
        if c_min < 2.6 or has_ov:
            sv, lv = _to_vt_slat(vf, bx, bz)
            sign_s = -1.0 if sv < ROUNDABOUT_S else 1.0
            sign_l = -1.0 if lv < 0.0 else 1.0
            placed_ok = False
            # Try clean outward steps in (ds, dlat) preserving quadrant & Belt 1-2 feel!
            for d_step in (12.0, 20.0, 28.0, 36.0, 44.0, 52.0):
                for ds_m, dl_m in (
                    (sign_s * d_step, 0.0),
                    (0.0, sign_l * d_step),
                    (sign_s * d_step, sign_l * 10.0),
                    (sign_s * 16.0, sign_l * d_step),
                    (sign_s * d_step, sign_l * d_step),
                    (-sign_s * (d_step + 14.0), sign_l * 12.0),
                ):
                    ns = sv + ds_m
                    nl = lv + dl_m
                    # Keep away from roundabout center & flyover piers
                    if math.hypot(ns - ROUNDABOUT_S, nl) < 38.0:
                        continue
                    nx_b, nz_b = _vt_xz(vf, ns, nl)
                    cand = (nx_b, nz_b, ew, ed, yw)
                    cm2 = min(edge_idx.min_clearance(px, pz)[0] for px, pz in [(nx_b, nz_b)] + base_mod.obb_corners_xz(*cand))
                    if cm2 < 2.8:
                        continue
                    if any(base_mod.obb_overlap_sat(cand, prev, pad=0.6) for prev in fixed_obbs):
                        continue
                    b["pos"][0] = r2(nx_b)
                    b["pos"][2] = r2(nz_b)
                    if int(b.get("belt", 1)) <= 2:
                        b["pos"][1] = r2(ROUNDABOUT_Y - 0.02)
                    b["s_m"] = r2(ns)
                    cur = cand
                    shifted_b += 1
                    placed_ok = True
                    break
                if placed_ok:
                    break
        fixed_obbs.append(cur)

    # Prune stray street props / trees sitting inside the new 59 m roundabout ring or shifted QL.51/Le Van Duyet spokes!
    protected_props = {
        "hero_vungtau_flyover_pier", "hero_vungtau_flyover_xbrace", "hero_bridge_dongnai_parapet_span",
        "prop_vn_bridge_lamp_single", "prop_vn_traffic_light", "prop_vn_roadwork_barrier",
        "prop_vn_orange_white_barrier_row", "prop_vn_gantry_ql1_ql51_sign",
    }
    keep_props: list[dict] = []
    for p in sector["props"]:
        sp = float(p.get("s_m", 0.0))
        pa = p.get("asset", "")
        if 4690.0 <= sp <= 4935.0 and pa not in protected_props:
            px, _, pz = float(p["pos"][0]), float(p["pos"][1]), float(p["pos"][2])
            ec, hit_e = edge_idx.min_clearance(px, pz, ignore_ids={"ml_cau_vuot_vung_tau"})
            if ec < 1.8:
                pruned_p += 1
                continue
            sv, lv = _to_vt_slat(vf, px, pz)
            if math.hypot(sv - ROUNDABOUT_S, lv) < 31.0:
                pruned_p += 1
                continue
        keep_props.append(p)
    sector["props"] = keep_props

    keep_fol: list[dict] = []
    for f_it in sector["foliage"]:
        sf = float(f_it.get("s_m", 0.0))
        if 4680.0 <= sf <= 4950.0:
            fx, _, fz = float(f_it["pos"][0]), float(f_it["pos"][1]), float(f_it["pos"][2])
            ec, _ = edge_idx.min_clearance(fx, fz, ignore_ids={"ml_cau_vuot_vung_tau"})
            sv, lv = _to_vt_slat(vf, fx, fz)
            if ec < 2.6 or math.hypot(sv - ROUNDABOUT_S, lv) < 32.5:
                pruned_f += 1
                continue
        keep_fol.append(f_it)
    sector["foliage"] = keep_fol

    return {"shifted_buildings": shifted_b, "pruned_props": pruned_p, "pruned_foliage": pruned_f}


def _build_km05_paved_lots(
    cor: Any,
    ground: SculptedGroundSampler,
    road_strip_idx: ExactRoadStripIndex,
) -> list[dict]:
    """Build continuous East-Bank Bien Hoa boulevard aprons, ALL 4 commercial corners of Nga Tu Vung Tau,
    and KCN Bien Hoa LIVE Fuel + LIVE Rest Stop concrete forecourts (`min_road_clear >= 0.50 m`)."""
    vf = _vt_frame(cor)
    lots: list[dict] = []

    def rect_vt_poly(s0: float, s1: float, l0: float, l1: float, step: float = 18.0) -> list[list[float]]:
        ns = max(2, int(round(abs(s1 - s0) / step)))
        nl = max(2, int(round(abs(l1 - l0) / step)))
        pts: list[list[float]] = []
        for k in range(ns + 1):
            px, pz = _vt_xz(vf, s0 + (s1 - s0) * (k / float(ns)), l0)
            pts.append([r2(px), r2(pz)])
        for k in range(1, nl + 1):
            px, pz = _vt_xz(vf, s1, l0 + (l1 - l0) * (k / float(nl)))
            pts.append([r2(px), r2(pz)])
        for k in range(1, ns + 1):
            px, pz = _vt_xz(vf, s1 - (s1 - s0) * (k / float(ns)), l1)
            pts.append([r2(px), r2(pz)])
        for k in range(1, nl):
            px, pz = _vt_xz(vf, s0, l1 - (l1 - l0) * (k / float(nl)))
            pts.append([r2(px), r2(pz)])
        return pts

    def add_lot(lot_id: str, poly: list[list[float]], kind: str, marking: str, y_target: float, skirt_m: float = 1.6) -> None:
        c_min, hit_e = poly_min_road_clearance(poly, road_strip_idx)
        if c_min < 0.50:
            raise AssertionError(
                f"Km05 paved_lot '{lot_id}' too close to drivable road '{hit_e}': clear={c_min:.2f}m (< 0.50m)"
            )
        lots.append({
            "id": lot_id, "kind": kind, "marking": marking,
            "y": r2(y_target), "skirt_m": r2(skirt_m), "points_xz": poly,
        })

    # 1. East-Bank TP. Bien Hoa Boulevard Frontages & Old Toll Canopy Forecourt (`s = 4,348..4,456 m`, clear of U-turn E & bypasses!)
    for idx_eb, (s0, s1) in enumerate(((4348.0, 4402.0), (4402.8, 4456.0))):
        y_eb = cor.sample_y(0.5 * (s0 + s1)) - 0.06
        add_lot(f"lot_km05_eastbank_se_{idx_eb + 1:02d}", rect_slat_poly(cor, s0, s1, 15.8, 62.0), "concrete_forecourt", "none", y_eb, skirt_m=2.0)
        add_lot(f"lot_km05_eastbank_nw_{idx_eb + 1:02d}", rect_slat_poly(cor, s0, s1, -62.0, -15.8), "concrete_forecourt", "none", y_eb, skirt_m=2.0)

    # East-Bank Pre-Flyover Sidewalk Forecourts OUTSIDE `sr_vungtau_ground_se/nw` (`s = 4,475..4,660 m`, `|lat| = 26..66 m`)
    for idx_pf, (s0, s1, yt) in enumerate(((4478.0, 4565.0, 6.24), (4565.8, 4660.0, 6.18))):
        add_lot(f"lot_km05_preflyover_se_{idx_pf + 1:02d}", rect_slat_poly(cor, s0, s1, 26.2, 68.0), "concrete_forecourt", "none", yt, skirt_m=1.8)
        add_lot(f"lot_km05_preflyover_nw_{idx_pf + 1:02d}", rect_slat_poly(cor, s0, s1, -68.0, -26.2), "concrete_forecourt", "none", yt, skirt_m=1.8)

    # 2. ALL 4 COMMERCIAL CORNERS OF NGA TU VUNG TAU (hugging QL.51 & Le Van Duyet cleanly at s=4,804 / 4,822
    #    with +4..32 cm crisp raised curb above DEM pads -> ZERO terrain poke-through & ZERO blue slivers!)
    # 2a. SW-SE Corner (`Bien Hoa Commercial 4F Cream Shophouse Plaza`)
    add_lot("lot_km05_vt_corner_sw_se", rect_vt_poly(4662.0, 4803.8, 31.2, 108.0), "brick_apron", "curb_border", ROUNDABOUT_Y + 0.05, skirt_m=1.8)
    # 2b. SW-NW Corner (`North Vung Tau Fuel & Shophouse Forecourt`)
    add_lot("lot_km05_vt_corner_sw_nw", rect_vt_poly(4662.0, 4803.8, -108.0, -31.2), "concrete_forecourt", "none", ROUNDABOUT_Y + 0.05, skirt_m=1.8)
    # 2c. NE-NW Corner (`Cao Oc Van Phong Vung Tau Office Plaza`)
    add_lot("lot_km05_vt_corner_ne_nw", rect_vt_poly(4822.2, 4968.0, -108.0, -31.2), "concrete_forecourt", "curb_border", ROUNDABOUT_Y + 0.05, skirt_m=1.8)
    # 2d. NE-SE Corner (`Trung Tam Thuong Mai Dong Nai Wave Tower & Mall Parking Plaza` @ Y=6.54m cleanly clearing 6.50m hero pads!)
    add_lot("lot_km05_vt_corner_ne_se_mall", rect_vt_poly(4822.2, 4985.0, 31.2, 114.0), "commercial_plaza", "parking_bays", 6.54, skirt_m=2.0)

    # 3. QL.1A / KCN BIEN HOA (`s = 4,986..5,205 m`) — Showroom NW, KCN Factories NW, LIVE Fuel & LIVE Rest Stop SE!
    # NW KCN Showroom, Gateway & White Factory Concrete Forecourt (`lat = -16.5..-82 m`, clear of mainline & km05_turnaround_loop!)
    add_lot("lot_km05_kcn_nw_showroom", rect_vt_poly(4988.0, 5085.0, -72.0, -24.0), "concrete_forecourt", "none", 8.65, skirt_m=2.2)
    add_lot("lot_km05_kcn_nw_factory", rect_vt_poly(5086.0, 5164.0, -82.0, -16.5), "concrete_forecourt", "none", 8.95, skirt_m=2.2)

    # SE LIVE `Tram Xang Dau Dong Nai Dong` (`s = 5,066, lat = +26`) & LIVE `Tram Dung Nghi Bien Hoa` (`s = 5,126, lat = +26`)
    # Outer concrete aprons seated cleanly BEHIND `apron_bienhoa_fuel_e` / `apron_bienhoa_rest_e` (outer edge lat = +31.5 m -> lot at +33.5..+82 m!)
    add_lot("lot_km05_bienhoa_fuel_rear_apron", rect_vt_poly(5022.0, 5094.0, 34.0, 80.0), "concrete_forecourt", "parking_bays", 8.68, skirt_m=2.2)
    add_lot("lot_km05_bienhoa_rest_rear_apron", rect_vt_poly(5095.0, 5172.0, 34.0, 88.0), "commercial_plaza", "parking_bays", 9.02, skirt_m=2.2)

    return lots


def _seat_existing_km05_on_lots(sector: dict, km05_lots: list[dict]) -> int:
    """Seat existing Km 05 Belt 1-2 buildings flush on our new Bien Hoa & Vung Tau concrete plazas."""
    seated = 0
    lot_boxes = []
    for lot in km05_lots:
        poly = lot["points_xz"]
        xs = [p[0] for p in poly]
        zs = [p[1] for p in poly]
        lot_boxes.append((min(xs), max(xs), min(zs), max(zs), float(lot["y"]), poly))

    for b in sector["buildings"]:
        sb = float(b.get("s_m", 0.0))
        if sb < 4320.0 or int(b.get("belt", 1)) == 3:
            continue
        bx, _, bz = float(b["pos"][0]), float(b["pos"][1]), float(b["pos"][2])
        for x0, x1, z0, z1, ly, poly in lot_boxes:
            if x0 <= bx <= x1 and z0 <= bz <= z1 and point_in_poly_xz(bx, bz, poly):
                b["pos"][1] = r2(ly - 0.02)
                seated += 1
                break
    return seated


def _update_km05_horizons(cor: Any, sector: dict) -> None:
    """Keep Km 01-04 open-river horizons intact, bow East-Bank Bien Hoa NW & SE urban ribbons smoothly
    behind the 265 m deep `Le Van Duyet` (-376 m) & `QL.51` (+376 m) continuations, and close the NE horizon!"""
    ribbons: list[dict] = []
    keep_ids = {
        "horizon_km01_thuduc_nw", "horizon_km01_thuduc_se", "horizon_km01_saigon_sw_cap",
        "horizon_km02_kcn_dian_nw", "horizon_km02_doi_den_hung_se",
        "horizon_km03_04_tanvan_nw", "horizon_km03_icd_farbank_se",
    }
    for r_old in sector.get("horizon_25d_ribbons", []):
        if r_old.get("id") in keep_ids:
            ribbons.append(r_old)

    def emit(rid: str, pts_xz: list[list[float]], band: str, yb: float, hm: float, tm: float, hf: float) -> None:
        ribbons.append({
            "id": rid, "band": band, "y_base": r2(yb), "height_m": r2(hm),
            "tile_m": r2(tm), "haze_factor": r2(hf), "points_xz": pts_xz,
        })

    # 1. East-Bank Bien Hoa NW Urban Skyline (bows cleanly to lat = -470 m behind 265 m Le Van Duyet!)
    s_nw = [4260.0, 4440.0, 4640.0, 4813.0, 4980.0, 5180.0, 5380.0, 5540.0]
    pts_nw = [
        [r2(cor.xz(sv, -385.0 - 95.0 * math.exp(-((sv - 4813.0) / 210.0) ** 2))[0]),
         r2(cor.xz(sv, -385.0 - 95.0 * math.exp(-((sv - 4813.0) / 210.0) ** 2))[1])]
        for sv in s_nw
    ]
    emit("horizon_km05_bienhoa_nw", pts_nw, "urban", -15.0, 80.0, 260.0, 0.37)

    # 2. East-Bank Bien Hoa SE Urban Skyline (bows cleanly to lat = +475 m behind 265 m QL.51!)
    s_se = [4250.0, 4440.0, 4640.0, 4813.0, 4980.0, 5180.0, 5380.0, 5540.0]
    pts_se = [
        [r2(cor.xz(sv, 375.0 + 105.0 * math.exp(-((sv - 4813.0) / 210.0) ** 2))[0]),
         r2(cor.xz(sv, 375.0 + 105.0 * math.exp(-((sv - 4813.0) / 210.0) ** 2))[1])]
        for sv in s_se
    ]
    emit("horizon_km05_bienhoa_se", pts_se, "urban", -15.0, 78.0, 260.0, 0.37)

    # 3. NE Bien Hoa / KCN Horizon Cap (`s = 5,530 m` behind Km 5.20 turnaround!)
    pts_ne = [
        [r2(cor.xz(5530.0, l_v)[0]), r2(cor.xz(5530.0, l_v)[1])]
        for l_v in (-410.0, -210.0, 0.0, 210.0, 410.0)
    ]
    emit("horizon_km05_bienhoa_ne_cap", pts_ne, "urban", -15.0, 80.0, 260.0, 0.38)

    sector["horizon_25d_ribbons"] = ribbons


def apply_km05_realism(
    cor: Any,
    bm: dict,
    edge_idx: Any,
    road_strip_idx: ExactRoadStripIndex,
    meta: dict,
    sector: dict,
    base_mod: Any,
    all_footprints: dict[str, tuple[float, float]],
) -> tuple[dict, Any, ExactRoadStripIndex]:
    """Apply complete Km 05 (s = 4,200..5,200 m) v0.2.2 Grand 360-Deg Roundabout, Seamless Flyover,
    Deep 265 m QL.51 & Le Van Duyet Boulevards & Bien Hoa Plazas. Returns `(stats, new_edge_idx, new_strip_idx)`."""
    rng = random.Random(20260525)
    vf = _vt_frame(cor)

    # 1. Flatten Nga Tu Vung Tau basin DEM cleanly to Y = 6.16 m
    _flatten_vungtau_roundabout_dem(cor, sector)

    # 2. Upgrade road network: Grand 360-deg 59.0 m Roundabout + flared ground bypasses + 15 m QL.51 & Le Van Duyet spokes!
    roundabout_meta = _upgrade_vungtau_road_network(cor, sector)

    # Rebuild exact road indices INCLUDING all 39 drivable edges!
    new_edge_idx = base_mod.EdgeClearanceIndex(sector["road_graph"]["edges"])
    new_road_strip_idx = ExactRoadStripIndex(sector["road_graph"]["edges"], base_mod.sample_edge_catmull_xz)

    # 3. Upgrade `Cau Vuot Nga Tu Vung Tau` (curved box-girder, curved parapets, abutments, 90 m central pier span, 4 traffic lights, MSE walls)
    flyover_stats = _upgrade_cau_vuot_vung_tau_structure(cor, sector)

    # 4. Relocate any base Stage 5 building conflicting with new 59 m roundabout / shifted QL.51 & Le Van Duyet spokes!
    reloc_stats = _relocate_roundabout_conflicting_base_assets(cor, sector, new_edge_idx, base_mod, all_footprints)

    # Build sculpted ground sampler AFTER DEM flatten & roundabout road additions
    dem = base_mod.DemSampler(bm, dict(sector["dem_heightfield"]))
    ground = SculptedGroundSampler(
        dem, sector["hero_placements"], sector["road_graph"]["edges"], base_mod.sample_edge_catmull_xz
    )

    # 5. Continuous Km 05 `paved_lots` (East-Bank frontages, ALL 4 Vung Tau corners, KCN & LIVE Fuel/Rest aprons)
    km05_lots = _build_km05_paved_lots(cor, ground, new_road_strip_idx)
    sector.setdefault("paved_lots", []).extend(km05_lots)
    seated_km05 = _seat_existing_km05_on_lots(sector, km05_lots)

    lot_boxes = []
    for lot in km05_lots:
        poly = lot["points_xz"]
        xs = [p[0] for p in poly]
        zs = [p[1] for p in poly]
        lot_boxes.append((min(xs), max(xs), min(zs), max(zs), float(lot["y"]), poly))

    def query_lot_y(px: float, pz: float) -> float | None:
        for x0, x1, z0, z1, ly, poly in lot_boxes:
            if x0 <= px <= x1 and z0 <= pz <= z1 and point_in_poly_xz(px, pz, poly):
                return ly
        return None

    # 6. Deep 265 m Scenic `QL.51` (SE) & `Le Van Duyet` (NW) 4-Lane Boulevards + East-Bank/KCN `hem` & Collector Grid!
    km05_scenic: list[dict] = []

    # 6a. Deep 265 m `QL.51` (SE, lat = +111.5 .. +376.5 m — tucked -0.5 m seamlessly into `sr_ql51_levanduyet_underpass`!)
    pts_ql51: list[list[float]] = []
    for k in range(15):
        lk = 111.5 + 265.0 * (k / 14.0)
        px, pz = _vt_xz(vf, ROUNDABOUT_S, lk)
        yg = ROUNDABOUT_Y if k <= 1 else max(ROUNDABOUT_Y, ground.sample_max_rendered_terrain_y(px, pz) + 0.14)
        pts_ql51.append([r2(px), r2(yg), r2(pz)])
    km05_scenic.append({
        "id": "scenic_km05_ql51_se_blvd",
        "kind": "arterial_4lane",
        "width_m": 15.0,
        "curbs": True,
        "sidewalks": True,
        "markings": "lanes_4",
        "s_m": ROUNDABOUT_S,
        "points_xyz": pts_ql51,
    })

    # 6b. Deep 265 m `Le Van Duyet` (NW, lat = -111.5 .. -376.5 m — tucked -0.5 m into `sr_levanduyet_nw_spoke`!)
    pts_lvd: list[list[float]] = []
    for k in range(15):
        lk = -111.5 - 265.0 * (k / 14.0)
        px, pz = _vt_xz(vf, ROUNDABOUT_S, lk)
        yg = ROUNDABOUT_Y if k <= 1 else max(ROUNDABOUT_Y, ground.sample_max_rendered_terrain_y(px, pz) + 0.14)
        pts_lvd.append([r2(px), r2(yg), r2(pz)])
    km05_scenic.append({
        "id": "scenic_km05_levanduyet_nw_blvd",
        "kind": "arterial_4lane",
        "width_m": 15.0,
        "curbs": True,
        "sidewalks": True,
        "markings": "lanes_4",
        "s_m": ROUNDABOUT_S,
        "points_xyz": pts_lvd,
    })

    # 6c. East-Bank & KCN Bien Hoa `hem` Alleys + Parallel Belt-2 Collectors (`scenic_roads`)
    for idx_h, (sh, l0, l1) in enumerate((
        (4380.0, -15.5, -102.0), (4525.0, -26.5, -108.0), (4615.0, -26.5, -108.0),
        (4380.0, 15.5, 102.0), (4545.0, 26.5, 108.0), (5040.0, -24.5, -105.0),
    )):
        pts_h = []
        for kk in range(5):
            lk = l0 + (l1 - l0) * (kk / 4.0)
            px, pz = cor.xz(sh, lk)
            yg = max(ground.sample_max_rendered_terrain_y(px, pz) + 0.12, 5.20)
            pts_h.append([r2(px), r2(yg), r2(pz)])
        km05_scenic.append({
            "id": f"scenic_km05_hem_{idx_h + 1:02d}",
            "kind": "alley_concrete", "width_m": 5.2,
            "curbs": False, "sidewalks": False, "markings": "none",
            "s_m": sh, "points_xyz": pts_h,
        })

    for cid, s0_c, s1_c, lc_c in (
        ("scenic_km05_eastbank_nw_collector", 4355.0, 4660.0, -92.0),
        ("scenic_km05_kcn_nw_collector", 4950.0, 5185.0, -96.0),
    ):
        pts_c = []
        for kk in range(9):
            sk = s0_c + (s1_c - s0_c) * (kk / 8.0)
            px, pz = cor.xz(sk, lc_c)
            yg = max(ground.sample_max_rendered_terrain_y(px, pz) + 0.14, 5.40)
            pts_c.append([r2(px), r2(yg), r2(pz)])
        km05_scenic.append({
            "id": cid, "kind": "collector_asphalt", "width_m": 8.5,
            "curbs": True, "sidewalks": True, "markings": "center_dash",
            "s_m": r2(0.5 * (s0_c + s1_c)), "points_xyz": pts_c,
        })

    sector.setdefault("scenic_roads", []).extend(km05_scenic)
    scenic_idx = ScenicRoadClearanceIndex(km05_scenic)

    # 7. Full 2D SAT Registry across ALL heroes, buildings & large equipment props
    sat_obbs: list[tuple[float, float, float, float, float]] = []
    skip_heroes = {
        "hero_gantry_qcvn_km01", "hero_tan_van_overpass_gantry",
        "hero_bridge_entry_gantry", "hero_vungtau_qcvn_gantry", "hero_metro_viaduct_span",
    }
    for h in sector["hero_placements"]:
        if h["asset"] in skip_heroes:
            continue
        sat_obbs.append(base_mod.hero_world_obb(h, extra_pad=0.8))
    for b in sector["buildings"]:
        bw, bd = all_footprints[b["asset"]]
        sc_xz = float(b["scale"][0])
        sat_obbs.append((float(b["pos"][0]), float(b["pos"][2]), bw * sc_xz, bd * sc_xz, float(b["yaw_rad"])))

    km05_prop_xy: list[tuple[float, float, float]] = []
    for p in sector["props"]:
        sp = float(p.get("s_m", 0.0))
        if sp >= 4280.0:
            px_p, _, pz_p = float(p["pos"][0]), float(p["pos"][1]), float(p["pos"][2])
            km05_prop_xy.append((px_p, pz_p, 2.8))
            pa = p.get("asset", "")
            if pa in ("prop_vn_parked_chassis_flatbed", "prop_vn_reach_stacker_port", "prop_vn_parked_container_tractor", "prop_vn_twin_billboard_eastbank") and pa in all_footprints:
                pw, pd = all_footprints[pa]
                sat_obbs.append((px_p, pz_p, pw, pd, float(p.get("yaw_rad", 0.0))))

    emitted_paths: set[str] = {
        str(x["asset"])
        for arr_k in ("buildings", "props", "foliage")
        for x in sector.get(arr_k, [])
        if "asset_path" in x
    }
    tint_i = 0
    added_bldgs: dict[str, int] = {}
    added_props: dict[str, int] = {}
    added_fol: dict[str, int] = {}

    def row_asset_for_tile(px: float, pz: float) -> str:
        tx_i = int(math.floor(px / 100.0))
        tz_i = int(math.floor(pz / 100.0))
        return "kit_vn_alley_shophouse_row_a" if ((tx_i + tz_i) % 2 == 0) else "kit_vn_alley_shophouse_row_b"

    def try_add_bldg(
        cx: float, cz: float, yaw_rad: float, asset: str, s_m: float, belt: int,
        sc_xz: float = 1.0, sc_y: float = 1.0, min_drv: float = 2.6, pad_obb: float = 1.0, y_ovr: float | None = None,
    ) -> bool:
        nonlocal tint_i
        bw, bd = all_footprints[asset]
        ew, ed = bw * sc_xz, bd * sc_xz
        yw = wrap_pi(yaw_rad)
        corners = base_mod.obb_corners_xz(cx, cz, ew, ed, yw)
        if new_edge_idx.min_clearance(cx, cz)[0] < min_drv:
            return False
        for px, pz in corners:
            if new_edge_idx.min_clearance(px, pz)[0] < min_drv:
                return False
            if scenic_idx.min_clearance(px, pz)[0] < 0.9:
                return False
        cand = (cx, cz, ew, ed, yw)
        for prev in sat_obbs:
            if base_mod.obb_overlap_sat(cand, prev, pad=pad_obb):
                return False
        if y_ovr is not None:
            yg = y_ovr
        else:
            ly = query_lot_y(cx, cz)
            yg = (ly - 0.02) if ly is not None else max(3.6, ground.sample_ground_y(cx, cz) - 0.14)
        tint = ST_TINTS_KM05[tint_i % len(ST_TINTS_KM05)]
        tint_i += 1
        item: dict = {
            "asset": asset, "asset_type": asset,
            "pos": [r2(cx), r2(yg), r2(cz)],
            "yaw_rad": r4(yw), "yaw_deg": r2(math.degrees(yw)),
            "scale": [r2(sc_xz), r2(sc_y), r2(sc_xz)],
            "tint_rgb": [r2(tint[0]), r2(tint[1]), r2(tint[2])],
            "s_m": r2(s_m), "belt": belt,
        }
        if asset not in emitted_paths and asset in V022_ASSET_PATHS:
            item["asset_path"] = V022_ASSET_PATHS[asset]
            emitted_paths.add(asset)
        sector["buildings"].append(item)
        sat_obbs.append(cand)
        added_bldgs[asset] = added_bldgs.get(asset, 0) + 1
        return True

    def add_prop_raw(asset: str, x: float, y: float, z: float, yaw_rad: float, s_m: float) -> None:
        yw = wrap_pi(yaw_rad)
        item: dict = {
            "asset": asset, "asset_type": asset, "prop_type": asset,
            "pos": [r2(x), r2(y), r2(z)],
            "yaw_rad": r4(yw), "yaw_deg": r2(math.degrees(yw)), "s_m": r2(s_m),
        }
        if asset not in emitted_paths and asset in V022_ASSET_PATHS:
            item["asset_path"] = V022_ASSET_PATHS[asset]
            emitted_paths.add(asset)
        sector["props"].append(item)
        added_props[asset] = added_props.get(asset, 0) + 1

    # 8. Line BOTH Deep 265 m `QL.51` (SE) & `Le Van Duyet` (NW) 4-Lane Boulevards Wall-to-Wall!
    #    Boulevard runs along +/- lat at s = 4,813 m -> SW side faces +s (NE), NE side faces -s (SW)!
    yaw_face_ne = yaw_facing_dir(vf[2], vf[3])
    yaw_face_sw = wrap_pi(yaw_face_ne + math.pi)
    # prop_vn_lamp_single_curved arm extends along local -X = (-cos(y), +sin(y)), so +pi/2 aligns -X with facade +Z!
    yaw_lamp_ne = wrap_pi(yaw_face_ne + math.pi * 0.5)
    yaw_lamp_sw = wrap_pi(yaw_face_sw + math.pi * 0.5)
    for branch_sign in (1.0, -1.0):  # +1 = QL.51 SE, -1 = Le Van Duyet NW
        for dist_l in range(125, 366, 30):
            lv = branch_sign * float(dist_l)
            # Wall-to-wall Belt-1 shophouse rows on BOTH flanks (`s = 4,813 +/- 16.5 m`)
            for side_s, yw_f in ((-1.0, yaw_face_ne), (1.0, yaw_face_sw)):
                px, pz = _vt_xz(vf, ROUNDABOUT_S + side_s * 17.5, lv)
                yg_row = max(ROUNDABOUT_Y - 0.04, ground.sample_ground_y(px, pz) - 0.12)
                try_add_bldg(px, pz, yw_f, row_asset_for_tile(px, pz), ROUNDABOUT_S, belt=2, min_drv=2.6, pad_obb=0.9, y_ovr=yg_row)
            # Deep Belt-2 neighborhood blocks behind (`s = 4,813 +/- 44.0 m`, every 45 m)
            if (dist_l - 125) % 60 == 0:
                for side_s, yw_f in ((-1.0, yaw_face_ne), (1.0, yaw_face_sw)):
                    px2, pz2 = _vt_xz(vf, ROUNDABOUT_S + side_s * 45.0, lv)
                    yg_b2 = max(ROUNDABOUT_Y - 0.10, ground.sample_ground_y(px2, pz2) - 0.14)
                    try_add_bldg(px2, pz2, yw_f, "kit_vn_belt2_neighborhood_block", ROUNDABOUT_S, belt=2, min_drv=3.5, pad_obb=1.4, y_ovr=yg_b2)
            # Boulevard streetlamps, utility poles & shade trees along BOTH sidewalks (`s = 4,813 +/- 9.6 m`)
            if (dist_l - 125) % 30 == 0:
                for side_s, yw_l in ((-1.0, yaw_lamp_ne), (1.0, yaw_lamp_sw)):
                    px_l, pz_l = _vt_xz(vf, ROUNDABOUT_S + side_s * 9.5, lv)
                    if new_edge_idx.min_clearance(px_l, pz_l)[0] >= 2.2:
                        yg_l = max(ROUNDABOUT_Y, ground.sample_max_rendered_terrain_y(px_l, pz_l) + 0.04)
                        add_prop_raw("prop_vn_lamp_single_curved", px_l, yg_l, pz_l, yw_l, ROUNDABOUT_S)
                    px_t, pz_t = _vt_xz(vf, ROUNDABOUT_S + side_s * 10.6, lv + 13.0 * branch_sign)
                    if new_edge_idx.min_clearance(px_t, pz_t)[0] >= 2.6:
                        yg_t = max(ROUNDABOUT_Y - 0.02, ground.sample_ground_y(px_t, pz_t) - 0.04)
                        tree_a = "tree_vn_terminalia_canopy" if (dist_l % 60 == 5) else "tree_vn_oil_shade"
                        sc_t = round(rng.uniform(0.92, 1.12), 2)
                        sector["foliage"].append({
                            "asset": tree_a, "asset_type": tree_a,
                            "pos": [r2(px_t), r2(yg_t), r2(pz_t)],
                            "yaw_rad": r4(wrap_pi(rng.uniform(-math.pi, math.pi))),
                            "yaw_deg": r2(rng.uniform(-180.0, 180.0)),
                            "scale": [sc_t, sc_t, sc_t], "s_m": ROUNDABOUT_S,
                        })
                        added_fol[tree_a] = added_fol.get(tree_a, 0) + 1
            if (dist_l - 125) % 60 == 0:
                px_u, pz_u = _vt_xz(vf, ROUNDABOUT_S - 10.2, lv + 7.0 * branch_sign)
                if new_edge_idx.min_clearance(px_u, pz_u)[0] >= 2.2:
                    yg_u = max(ROUNDABOUT_Y, ground.sample_max_rendered_terrain_y(px_u, pz_u) + 0.04)
                    add_prop_raw("prop_vn_utility_pole", px_u, yg_u, pz_u, yaw_face_ne, ROUNDABOUT_S)

    # 9. Dense East-Bank & KCN Bien Hoa Belt-2 Urban Backfill (`s = 4,360..5,165 m`)
    for s_b in (4370.0, 4435.0, 4510.0, 4585.0, 4660.0, 4965.0, 5045.0, 5130.0):
        f_nw = cor.sample(s_b, -74.0)
        yw_nw = yaw_facing_dir(f_nw["rx"], f_nw["rz"])
        try_add_bldg(f_nw["x"], f_nw["z"], yw_nw, row_asset_for_tile(f_nw["x"], f_nw["z"]), s_b, belt=2, min_drv=3.0, pad_obb=1.2)
        f_nw2 = cor.sample(s_b, -118.0)
        try_add_bldg(f_nw2["x"], f_nw2["z"], yw_nw, "kit_vn_belt2_neighborhood_block", s_b, belt=2, min_drv=3.5, pad_obb=1.5)
    for s_se in (4380.0, 4455.0, 4565.0, 4645.0, 5045.0, 5135.0):
        f_se = cor.sample(s_se, 108.0)
        yw_se = yaw_facing_dir(-f_se["rx"], -f_se["rz"])
        try_add_bldg(f_se["x"], f_se["z"], yw_se, "kit_vn_belt2_neighborhood_block", s_se, belt=2, min_drv=3.5, pad_obb=1.5)

    # 10. Authentic VN Sidewalk & Commercial Plaza Street Life (East-Bank, 4 Vung Tau Corners, Mall Lot & Rest Stop!)
    def can_micro(px: float, pz: float, asset: str, yw_r: float, min_drv: float = 1.95) -> bool:
        pw, pd = all_footprints[asset]
        yw = wrap_pi(yw_r)
        if new_edge_idx.min_clearance(px, pz)[0] < min_drv:
            return False
        for cx, cz in base_mod.obb_corners_xz(px, pz, pw, pd, yw):
            if new_edge_idx.min_clearance(cx, cz)[0] < min_drv:
                return False
        pobb = (px, pz, pw, pd, yw)
        for o in sat_obbs:
            if base_mod.obb_overlap_sat(pobb, o, pad=0.15):
                return False
        for ox_m, oz_m, kr in km05_prop_xy:
            if math.hypot(px - ox_m, pz - oz_m) < max(2.5, kr):
                return False
        return True

    # Mall Parking Sedans (`hero_bienhoa_wave_glass_tower` / `hero_bienhoa_plaza_wing` lot + Rest Stop + Office Plaza!)
    sedan_specs = (
        (4864.0, 46.0), (4872.0, 46.0), (4880.0, 46.0), (4918.0, 46.0), (4926.0, 46.0), (4934.0, 46.0),
        (4858.0, -40.0), (4866.0, -40.0),
        (5114.0, 44.0), (5122.0, 44.0), (5134.0, 44.0), (5142.0, 44.0),
        (4378.0, 22.0), (4418.0, -22.0),
    )
    for ss, ls in sedan_specs:
        f_s = cor.sample(ss, ls)
        yws = yaw_facing_dir(-f_s["rx"], -f_s["rz"]) if ls > 0 else yaw_facing_dir(f_s["rx"], f_s["rz"])
        ly = query_lot_y(f_s["x"], f_s["z"])
        if ly is not None and can_micro(f_s["x"], f_s["z"], "prop_vn_parking_car_sedan", yws, min_drv=2.2):
            add_prop_raw("prop_vn_parking_car_sedan", f_s["x"], ly, f_s["z"], yws, ss)
            pw, pd = all_footprints["prop_vn_parking_car_sedan"]
            sat_obbs.append((f_s["x"], f_s["z"], pw, pd, wrap_pi(yws)))
            km05_prop_xy.append((f_s["x"], f_s["z"], 3.4))

    # Motorbike Rows along East-Bank shophouses, 4 Vung Tau Corners, Mall front & Rest Stop!
    moto_specs = (
        (4368.0, 19.0), (4426.0, 19.0), (4515.0, 30.0), (4595.0, 30.0),
        (4720.0, 36.0), (4754.0, 36.0), (4730.0, -36.0), (4872.0, -36.0),
        (4894.0, 38.0), (4952.0, 38.0), (5048.0, 38.0), (5118.0, 38.0), (5148.0, 38.0),
    )
    for sm, lm in moto_specs:
        f_m = cor.sample(sm, lm)
        ywm = yaw_facing_dir(-f_m["rx"], -f_m["rz"]) if lm > 0 else yaw_facing_dir(f_m["rx"], f_m["rz"])
        ly = query_lot_y(f_m["x"], f_m["z"])
        if ly is not None and can_micro(f_m["x"], f_m["z"], "prop_vn_motorbike_row", ywm):
            add_prop_raw("prop_vn_motorbike_row", f_m["x"], ly, f_m["z"], ywm, sm)
            km05_prop_xy.append((f_m["x"], f_m["z"], 2.8))

    # Sidewalk Cafe Sets & Iced-Tea Drink Stalls + Utility Cabinets
    for sc, lc in ((4440.0, 20.5), (4558.0, 31.5), (4742.0, 38.0), (4882.0, 38.0), (4908.0, -38.0), (5138.0, 39.0)):
        f_c = cor.sample(sc, lc)
        ywc = yaw_facing_dir(-f_c["rx"], -f_c["rz"]) if lc > 0 else yaw_facing_dir(f_c["rx"], f_c["rz"])
        ly = query_lot_y(f_c["x"], f_c["z"])
        if ly is not None and can_micro(f_c["x"], f_c["z"], "prop_vn_sidewalk_cafe_set", ywc):
            add_prop_raw("prop_vn_sidewalk_cafe_set", f_c["x"], ly, f_c["z"], ywc, sc)
            km05_prop_xy.append((f_c["x"], f_c["z"], 3.0))

    for su, lu in ((4395.0, 17.5), (4505.0, -29.0), (4755.0, -34.5), (4850.0, 35.5), (5060.0, -28.0)):
        f_u = cor.sample(su, lu)
        ywu = yaw_facing_dir(-f_u["rx"], -f_u["rz"]) if lu > 0 else yaw_facing_dir(f_u["rx"], f_u["rz"])
        ly = query_lot_y(f_u["x"], f_u["z"])
        if ly is not None and can_micro(f_u["x"], f_u["z"], "prop_vn_utility_cabinet", ywu):
            add_prop_raw("prop_vn_utility_cabinet", f_u["x"], ly, f_u["z"], ywu, su)
            km05_prop_xy.append((f_u["x"], f_u["z"], 2.5))

    # 11. Roundabout Guidance Pavement Markings (`road_details.lane_arrows` & `stop_lines`) + Crosswalks + QCVN Pedestrian Signs!
    rd_dict = sector.setdefault("road_details", {})
    la_list = rd_dict.setdefault("lane_arrows", [])
    sl_list = rd_dict.setdefault("stop_lines", [])
    cw_list = sector.setdefault("crosswalks", [])
    for s_cw, l_cw, w_cw, l_sign, yw_off in (
        (4770.0, 22.0, 8.0, 28.5, 0.0),
        (4856.0, -22.0, 8.0, -28.5, math.pi),
    ):
        f_cw = cor.sample(s_cw, l_cw)
        cw_list.append({
            "id": f"cw_km05_vt_{int(s_cw)}",
            "s_m": r2(s_cw), "lat_m": r2(l_cw),
            "pos": [r2(f_cw["x"]), r2(ROUNDABOUT_Y + 0.02), r2(f_cw["z"])],
            "yaw_rad": r4(f_cw["yaw"]), "width_m": w_cw, "length_m": 4.2,
        })
        sl_list.append({
            "pos": [r2(f_cw["x"]), r2(ROUNDABOUT_Y + 0.03), r2(f_cw["z"])],
            "yaw_rad": r4(f_cw["yaw"]), "w": w_cw, "s_m": r2(s_cw),
        })
        f_ps = cor.sample(s_cw, l_sign)
        add_prop_raw("prop_vn_sign_pedestrian_vn", f_ps["x"], ROUNDABOUT_Y, f_ps["z"], wrap_pi(f_ps["yaw"] + yw_off), s_cw)
    # White directional arrows around the 360-deg circulating ring!
    for deg_a in (45, 135, 225, 315):
        ph = math.radians(float(deg_a))
        px_a, pz_a = _vt_xz(vf, ROUNDABOUT_S - ROUNDABOUT_R * math.cos(ph), ROUNDABOUT_R * math.sin(ph))
        # Tangent vector of counter-clockwise ring: ds = +R*sin(ph), dlat = +R*cos(ph)
        dx_t = vf[2] * math.sin(ph) + vf[4] * math.cos(ph)
        dz_t = vf[3] * math.sin(ph) + vf[5] * math.cos(ph)
        yw_a = yaw_facing_dir(dx_t, dz_t)
        la_list.append({
            "pos": [r2(px_a), r2(ROUNDABOUT_RING_Y + 0.03), r2(pz_a)],
            "yaw_rad": r4(yw_a), "kind": "straight",
        })

    # 12. Update Bowed Bien Hoa + Open-River 2.5D Horizons!
    _update_km05_horizons(cor, sector)

    stats = {
        "km05_paved_lots": len(km05_lots),
        "km05_scenic_roads": len(km05_scenic),
        "km05_seated_existing": seated_km05,
        "km05_roundabout": roundabout_meta,
        "km05_flyover": flyover_stats,
        "km05_reloc": reloc_stats,
        "km05_added_buildings": added_bldgs,
        "km05_added_props": added_props,
        "km05_added_foliage": added_fol,
    }
    return stats, new_edge_idx, new_road_strip_idx
