#!/usr/bin/env python3
"""Binary glTF 2.0, Normal Orientation, FOV=62 1P Zero-Occlusion, Modular 20-VIP Cabin,
Exterior Module Fitment, Roadside Props & Texture Verifier (v0.1.6 Hero Mobihome 20-VIP).
"""

import json
import math
import os
import struct
import numpy as np
from PIL import Image

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
BUS_GLB = os.path.join(REPO_ROOT, "assets", "models", "buses", "vn_sleeper_40.glb")
MOD_DIR = os.path.join(REPO_ROOT, "assets", "models", "buses", "modules")
CABIN_GLB = os.path.join(MOD_DIR, "mod_cabin_20vip.glb")
STAGING_DIR = os.path.join(REPO_ROOT, "assets", "models", "buses", "staging")
PROPS_DIR = os.path.join(REPO_ROOT, "assets", "models", "props")
TEX_DIR = os.path.join(REPO_ROOT, "assets", "textures")

REQUIRED_BUS_NODES = [
    # Core v0.1.0 (38 nodes)
    "Body_Chassis", "Cockpit_Interior",
    "Wheel_FL", "Wheel_FR", "Wheel_RL", "Wheel_RR",
    "SteeringWheel", "Wiper_L", "Wiper_R",
    "Door_Front", "Door_Mid",
    "Mirror_L", "Mirror_R", "MirrorSurface_L", "MirrorSurface_R",
    "Needle_Speed", "Needle_RPM", "GearLever", "Dash_LCD_Surface",
    "Light_Head_L", "Light_Head_R",
    "Light_Brake_L", "Light_Brake_R",
    "Light_Turn_FL", "Light_Turn_FR", "Light_Turn_RL", "Light_Turn_RR",
    "Light_Reverse_L", "Light_Reverse_R",
    "Dash_Backlight",
    "Btn_Headlights", "Btn_HighBeam", "Btn_Hazard", "Btn_Wiper",
    "Btn_DoorFront", "Btn_DoorMid", "Btn_ParkingBrake", "Btn_Retarder",
    # v0.1.5 Animated Cockpit Controls & Trim (5 nodes)
    "Stalk_Left", "Stalk_Right", "Pedal_Gas", "Pedal_Brake", "Dash_Trim_Inlay",
    # v0.1.5 Frozen Modular Attachment Sockets (9 Node3D markers)
    "Socket_Grille", "Socket_SunVisor", "Socket_LedBoard",
    "Socket_PlateFront", "Socket_PlateRear",
    "Socket_Mirrors", "Socket_Wheels", "Socket_RoofAC", "Socket_CabinInterior",
    # v0.1.6 Hero Commanding 1P Perspective Camera Anchor (1 node -> 53 total)
    "Anchor_CockpitEye",
]

EXPECTED_PIVOTS = {
    "Wheel_FL": (-1.06, 0.51, -3.35),
    "Wheel_FR": ( 1.06, 0.51, -3.35),
    "Wheel_RL": (-1.00, 0.51,  2.85),
    "Wheel_RR": ( 1.00, 0.51,  2.85),
}

EXPECTED_MODULES = [
    "mod_grille_chrome.glb",
    "mod_grille_sport.glb",
    "mod_sun_visor.glb",
    "mod_led_board.glb",
    "mod_rim_alcoa_front.glb",
    "mod_rim_alcoa_rear.glb",
    "mod_rim_standard_front.glb",
    "mod_rim_standard_rear.glb",
]

EXPECTED_PROPS = [
    "prop_slalom_cone.glb",
    "prop_qcvn_sign_steep.glb",
    "prop_qcvn_sign_curve.glb",
    "prop_convex_mirror.glb",
    "prop_street_lamp.glb",
    "prop_palm_tree.glb",
    "prop_terminal_canopy.glb",
]

# Frozen v0.1.6 Commanding COCKPIT_1P Camera Parameters (1280x720 16:9)
EYE_1P = np.array([-0.68, 2.28, -4.24], dtype=np.float64)
PITCH_1P_DEG = -8.0
FOV_1P_DEG = 62.0


def parse_glb(path: str):
    with open(path, "rb") as f:
        data = f.read()
    magic, version, _total_len = struct.unpack_from("<4sII", data, 0)
    assert magic == b"glTF", f"Invalid GLB magic header in {path}: {magic!r}"
    assert version == 2, f"Unexpected glTF version {version} in {path}"
    json_len, json_type = struct.unpack_from("<I4s", data, 12)
    assert json_type == b"JSON"
    gltf = json.loads(data[20:20 + json_len].decode("utf-8"))
    bin_off = 20 + json_len
    bin_chunk = b""
    if bin_off + 8 <= len(data):
        blen, btype = struct.unpack_from("<I4s", data, bin_off)
        if btype == b"BIN\x00":
            bin_chunk = data[bin_off + 8:bin_off + 8 + blen]
    return gltf, bin_chunk, len(data)


def read_accessor(gltf, bin_chunk, idx: int) -> np.ndarray:
    acc = gltf["accessors"][idx]
    bv = gltf["bufferViews"][acc["bufferView"]]
    off = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    cnt = acc["count"]
    comps = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[acc["type"]]
    dt = {5126: np.float32, 5123: np.uint16, 5125: np.uint32}[acc["componentType"]]
    return np.frombuffer(bin_chunk, dtype=dt, count=cnt * comps, offset=off).reshape(cnt, comps)


def quat_to_mat(q):
    x, y, z, w = q
    return np.array([
        [1 - 2*(y*y + z*z), 2*(x*y - z*w),     2*(x*z + y*w)],
        [2*(x*y + z*w),     1 - 2*(x*x + z*z), 2*(y*z - x*w)],
        [2*(x*z - y*w),     2*(y*z + x*w),     1 - 2*(x*x + y*y)],
    ], dtype=np.float64)


def project_1p_1280x720(point_g):
    pitch = math.radians(PITCH_1P_DEG)
    fwd = np.array([0.0, math.sin(pitch), -math.cos(pitch)])
    right = np.array([1.0, 0.0, 0.0])
    up = np.cross(right, fwd)
    tan_v = math.tan(math.radians(FOV_1P_DEG * 0.5))
    tan_h = tan_v * (1280.0 / 720.0)
    v = np.array(point_g, dtype=np.float64) - EYE_1P
    zc = float(np.dot(v, fwd))
    px = (float(np.dot(v, right)) / (zc * tan_h) * 0.5 + 0.5) * 1280.0
    py = (0.5 - float(np.dot(v, up)) / (zc * tan_v) * 0.5) * 720.0
    return px, py, zc


def inspect_glb_metrics(path: str):
    gltf, bin_chunk, fsize = parse_glb(path)
    accessors = gltf.get("accessors", [])
    meshes = gltf.get("meshes", [])
    nodes = gltf.get("nodes", [])
    mats = gltf.get("materials", [])

    unique_tris = 0
    for m in meshes:
        for prim in m.get("primitives", []):
            if prim.get("mode", 4) != 4:
                continue
            if "indices" in prim:
                unique_tris += accessors[prim["indices"]]["count"] // 3
            else:
                unique_tris += accessors[prim["attributes"]["POSITION"]]["count"] // 3

    parent_of = {}
    for idx, nd in enumerate(nodes):
        for ch in nd.get("children", []):
            parent_of[ch] = idx

    def node_world_trs(idx: int):
        chain = []
        cur = idx
        while cur is not None:
            chain.append(cur)
            cur = parent_of.get(cur)
        M = np.eye(4, dtype=np.float64)
        for ci in reversed(chain):
            nd = nodes[ci]
            t = np.array(nd.get("translation", [0.0, 0.0, 0.0]), dtype=np.float64)
            r = quat_to_mat(nd.get("rotation", [0.0, 0.0, 0.0, 1.0]))
            s = np.array(nd.get("scale", [1.0, 1.0, 1.0]), dtype=np.float64)
            loc = np.eye(4, dtype=np.float64)
            loc[:3, :3] = r * s[None, :]
            loc[:3, 3] = t
            M = M @ loc
        return M[:3, :3], M[:3, 3]

    w_min = np.array([1e9, 1e9, 1e9], dtype=np.float64)
    w_max = np.array([-1e9, -1e9, -1e9], dtype=np.float64)
    node_map = {}
    rendered_tris = 0

    for ni, node in enumerate(nodes):
        nname = node.get("name", "")
        r, t = node_world_trs(ni)
        n_min = np.array([1e9, 1e9, 1e9], dtype=np.float64)
        n_max = np.array([-1e9, -1e9, -1e9], dtype=np.float64)
        prims_info = []
        world_verts = []
        local_verts = []
        ntris = 0

        if "mesh" in node:
            m = meshes[node["mesh"]]
            for prim in m.get("primitives", []):
                if prim.get("mode", 4) != 4:
                    continue
                if "indices" in prim:
                    ntris += accessors[prim["indices"]]["count"] // 3
                else:
                    ntris += accessors[prim["attributes"]["POSITION"]]["count"] // 3
                pos_arr = read_accessor(gltf, bin_chunk, prim["attributes"]["POSITION"]).astype(np.float64)
                nrm_arr = read_accessor(gltf, bin_chunk, prim["attributes"]["NORMAL"]).astype(np.float64)
                w_pts = pos_arr @ r.T + t
                w_min = np.minimum(w_min, w_pts.min(0))
                w_max = np.maximum(w_max, w_pts.max(0))
                n_min = np.minimum(n_min, w_pts.min(0))
                n_max = np.maximum(n_max, w_pts.max(0))
                world_verts.append(w_pts)
                local_verts.append(pos_arr)
                mat_obj = mats[prim["material"]]
                prims_info.append({
                    "mat_name": mat_obj.get("name", ""),
                    "double_sided": bool(mat_obj.get("doubleSided", False)),
                    "local_span": pos_arr.max(0) - pos_arr.min(0),
                    "world_center": w_pts.mean(0),
                    "world_normal_mean": r @ nrm_arr.mean(0),
                    "world_pts": w_pts,
                    "world_nrms": nrm_arr @ r.T,
                })
        rendered_tris += ntris
        loc_all = np.vstack(local_verts) if local_verts else np.zeros((0, 3))
        node_map[nname] = {
            "translation": t.tolist(),
            "rotation": node.get("rotation", [0, 0, 0, 1]),
            "w_min": n_min,
            "w_max": n_max,
            "local_span": (loc_all.max(0) - loc_all.min(0)) if len(loc_all) else np.zeros(3),
            "tris": ntris,
            "prims": prims_info,
            "world_verts": np.vstack(world_verts) if world_verts else np.zeros((0, 3)),
            "mesh_idx": node.get("mesh", None),
        }

    return {
        "tris": rendered_tris,
        "unique_tris": unique_tris,
        "materials": [m.get("name", "") for m in mats],
        "materials_raw": mats,
        "size_kb": fsize / 1024.0,
        "w_min": w_min,
        "w_max": w_max,
        "nodes": node_map,
    }


def main() -> int:
    errors = []

    print("=== 1. HERO MOBIHOME 20-VIP SLEEPER COACH (vn_sleeper_40.glb v0.1.6) ===")
    if not os.path.isfile(BUS_GLB):
        print(f"[FAIL] Missing {BUS_GLB}")
        return 1
    bus = inspect_glb_metrics(BUS_GLB)
    body = bus["nodes"]["Body_Chassis"]
    body_span = body["w_max"] - body["w_min"]

    print(f"  File Size : {bus['size_kb']:.1f} KB (budget < 4608 KB)")
    print(f"  Triangles : {bus['tris']} (v0.1.6 Hero Mobihome budget 41,000 - 52,000)")
    print(f"  Materials : {len(bus['materials'])} (budget <= 15): {bus['materials']}")
    print(f"  Body Span : W={body_span[0]:.3f}m, H_max={bus['w_max'][1]:.3f}m, L={body_span[2]:.3f}m")
    print(f"  World AABB: X=[{bus['w_min'][0]:+.3f}..{bus['w_max'][0]:+.3f}] Y=[{bus['w_min'][1]:+.3f}..{bus['w_max'][1]:+.3f}] Z=[{bus['w_min'][2]:+.3f}..{bus['w_max'][2]:+.3f}]")

    top_nodes = sorted([(k, v["tris"]) for k, v in bus["nodes"].items() if v["tris"] > 0], key=lambda kv: -kv[1])
    print("  Top Nodes : " + ", ".join(f"{k}={t}" for k, t in top_nodes[:8]))

    if not (41000 <= bus["tris"] <= 52000):
        errors.append(f"Base bus tris outside v0.1.6 [41,000..52,000]: {bus['tris']}")
    if bus["size_kb"] >= 4608.0:
        errors.append(f"Base bus GLB exceeds 4.5 MB budget: {bus['size_kb']:.1f} KB")
    if len(bus["materials"]) > 15:
        errors.append(f"Bus material count > 15: {len(bus['materials'])}")
    for req_mat in ("livery_body", "mat_dash_trim", "mat_cockpit_switches", "mat_interior_dash",
                    "mat_dash_gauges", "mat_vn_led_glow", "mat_mirror_surface",
                    "mat_cockpit_media", "mat_swheel_leather", "mat_cab_floor"):
        if req_mat not in bus["materials"]:
            errors.append(f"Missing required material slot: {req_mat}")

    for nm_mat in ("mat_interior_dash", "mat_swheel_leather"):
        m_found = [m for m in bus["materials_raw"] if m.get("name") == nm_mat]
        has_nm = bool(m_found and "normalTexture" in m_found[0])
        print(f"  NormalMap : {nm_mat:20s} -> {'OK' if has_nm else 'MISSING'}")
        if not has_nm:
            errors.append(f"Material {nm_mat} missing PBR normalTexture in GLB!")

    sw_tris = bus["nodes"].get("SteeringWheel", {}).get("tris", 0)
    print(f"  HeroWheel : SteeringWheel tris = {sw_tris} (v0.1.6 hero target 3,500 - 5,600)")
    if not (3500 <= sw_tris <= 5600):
        errors.append(f"SteeringWheel tris outside [3,500..5,600]: {sw_tris}")

    if abs(bus["w_min"][1]) > 0.015:
        errors.append(f"Bus tires not flush with Y=0.0 (Y_min={bus['w_min'][1]:.4f})")
    if not (3.52 <= bus["w_max"][1] <= 3.65):
        errors.append(f"Bus height outside [3.52..3.65]m: {bus['w_max'][1]:.4f}")
    if not (2.42 <= body_span[0] <= 2.58):
        errors.append(f"Body_Chassis width outside [2.42..2.58]m: {body_span[0]:.4f}")
    if not (12.05 <= body_span[2] <= 12.32):
        errors.append(f"Body_Chassis length outside [12.05..12.32]m: {body_span[2]:.4f}")

    # Outward normals on exterior painted livery_body flanks
    liv_prims = [p for p in body["prims"] if p["mat_name"] == "livery_body"]
    if liv_prims:
        lp = liv_prims[0]
        pts, nrms = lp["world_pts"], lp["world_nrms"]
        m_side = (np.abs(pts[:, 0]) > 1.20) & (pts[:, 1] > 0.45) & (pts[:, 1] < 3.10) & (np.abs(nrms[:, 0]) > 0.40)
        out_ratio = float(np.mean((pts[m_side, 0] * nrms[m_side, 0]) > 0.0)) if m_side.any() else 0.0
        print(f"  OutwardNrm: livery_body lateral flank outward ratio = {out_ratio*100:.1f}% (>= 95%)")
        if out_ratio < 0.95:
            errors.append(f"Exterior livery_body side normals inverted: {out_ratio:.3f}")

    # VN night LED emissive texture, zero spoiler corner poke-through & zero luggage text overlap
    led_mat_raw = [m for m in bus["materials_raw"] if m.get("name") == "mat_vn_led_glow"]
    if not led_mat_raw or "emissiveTexture" not in led_mat_raw[0]:
        errors.append("mat_vn_led_glow missing emissiveTexture in GLB!")
    else:
        es = led_mat_raw[0].get("extensions", {}).get("KHR_materials_emissive_strength", {}).get("emissiveStrength", 1.0)
        print(f"  VN LEDs   : emissiveTexture OK, emissiveStrength={es:.2f}")
        if es < 2.2:
            errors.append(f"mat_vn_led_glow emissiveStrength too weak: {es:.2f}")
    led_prims = [p for p in body["prims"] if p["mat_name"] == "mat_vn_led_glow"]
    if led_prims:
        lpts = led_prims[0]["world_pts"]
        sp_poke = lpts[(np.abs(lpts[:, 0]) > 0.35) & (lpts[:, 1] > 3.10) & (lpts[:, 2] > 5.25)]
        txt_ov = lpts[(np.abs(lpts[:, 0]) > 1.20) & (lpts[:, 1] > 0.43) & (lpts[:, 1] < 1.15) & (lpts[:, 2] > -2.6) & (lpts[:, 2] < 1.6)]
        print(f"  LED Clear : spoiler_corner_poke={len(sp_poke)} (0), luggage_text_overlap={len(txt_ov)} (0)")
        if len(sp_poke) > 0:
            errors.append(f"{len(sp_poke)} mat_vn_led_glow vertices poke through rear spoiler corners!")
        if len(txt_ov) > 0:
            errors.append(f"{len(txt_ov)} mat_vn_led_glow vertices overlap luggage bay livery text!")

    missing_nodes = [n for n in REQUIRED_BUS_NODES if n not in bus["nodes"]]
    if missing_nodes:
        errors.append(f"Missing required bus nodes/sockets: {missing_nodes}")
    else:
        print(f"  Nodes OK  : ALL {len(REQUIRED_BUS_NODES)}/{len(REQUIRED_BUS_NODES)} required v0.1.6 nodes & sockets verified!")

    for pname, exp in EXPECTED_PIVOTS.items():
        got = bus["nodes"][pname]["translation"]
        diff = float(np.linalg.norm(np.array(got) - np.array(exp)))
        print(f"  Pivot {pname:14s}: got=({got[0]:+.3f}, {got[1]:+.3f}, {got[2]:+.3f}) [{'OK' if diff < 0.005 else 'MISMATCH'}]")
        if diff >= 0.005:
            errors.append(f"Pivot mismatch for {pname}: got={got}, exp={exp}")

    cab_sock = bus["nodes"]["Socket_CabinInterior"]["translation"]
    if float(np.linalg.norm(cab_sock)) > 0.005:
        errors.append(f"Socket_CabinInterior must be at (0,0,0), got={cab_sock}")
    if "Anchor_CockpitEye" in bus["nodes"]:
        eye_anc = np.array(bus["nodes"]["Anchor_CockpitEye"]["translation"], dtype=np.float64)
        eye_diff = float(np.linalg.norm(eye_anc - EYE_1P))
        print(f"  EyeAnchor : Anchor_CockpitEye=({eye_anc[0]:+.3f}, {eye_anc[1]:+.3f}, {eye_anc[2]:+.3f}) [{'OK' if eye_diff < 0.005 else 'MISMATCH'}]")
        if eye_diff >= 0.005:
            errors.append(f"Anchor_CockpitEye mismatch: got={eye_anc.tolist()}, exp={EYE_1P.tolist()}")

    print(f"\n=== 1B. COCKPIT NORMALS, ZERO-OCCLUSION LCD/GAUGE & 1280x720 FRAMING (FOV={FOV_1P_DEG:.0f}, PITCH={PITCH_1P_DEG:.1f}) ===")
    normal_checks = [
        ("Cockpit_Interior", "mat_dash_gauges", True),
        ("Dash_LCD_Surface", "mat_emissive_parts", True),
        ("MirrorSurface_L",  "mat_mirror_surface", False),
        ("MirrorSurface_R",  "mat_mirror_surface", False),
    ]
    for nname, mname, req_ds in normal_checks:
        prims = [p for p in bus["nodes"][nname]["prims"] if p["mat_name"] == mname]
        if not prims:
            errors.append(f"Missing primitive {nname}:{mname}")
            continue
        p = prims[0]
        to_eye = EYE_1P - p["world_center"]
        to_eye /= np.linalg.norm(to_eye)
        dot_val = float(np.dot(p["world_normal_mean"], to_eye))
        print(f"  Normal {nname:16s} ({mname:18s}): dot_eye={dot_val:+.3f}, ds={p['double_sided']}")
        if dot_val < 0.85:
            errors.append(f"{nname}:{mname} normal not facing Driver Eye! dot={dot_val:+.3f}")
        if req_ds and not p["double_sided"]:
            errors.append(f"{nname}:{mname} expected doubleSided=True")
        if (not req_ds) and p["double_sided"]:
            errors.append(f"{nname}:{mname} expected doubleSided=False")

    for nname in ("Needle_Speed", "Needle_RPM"):
        prims = [p for p in bus["nodes"][nname]["prims"] if p["mat_name"] == "mat_emissive_parts"]
        span = prims[0]["local_span"]
        print(f"  Solid  {nname:16s}: local_span=({span[0]:.4f}, {span[1]:.4f}, {span[2]:.4f}m)")
        if span[2] < 0.003:
            errors.append(f"{nname} blade is not solid 3D (thickness={span[2]:.4f}m)")

    lcd_prim = bus["nodes"]["Dash_LCD_Surface"]["prims"][0]
    lcd_span = lcd_prim["local_span"]
    print(f"  LCD    Dash_LCD_Surface: W={lcd_span[0]:.3f}m x H={lcd_span[1]:.3f}m")
    if abs(lcd_span[0] - 0.10) > 0.005 or abs(lcd_span[1] - 0.14) > 0.005:
        errors.append(f"Dash_LCD_Surface size mismatch: {lcd_span[:2]} (expected 0.10 x 0.14)")

    lcd_pys = [project_1p_1280x720(pt)[1] for pt in lcd_prim["world_pts"]]
    wheel_pys = [project_1p_1280x720(pt)[1] for pt in bus["nodes"]["SteeringWheel"]["world_verts"]]
    lcd_top_py, lcd_bot_py = min(lcd_pys), max(lcd_pys)
    wheel_top_py = min(wheel_pys)
    clearance_px = wheel_top_py - lcd_bot_py
    print(f"  ZeroOcc LCD Y=[{lcd_top_py:.1f}..{lcd_bot_py:.1f}] vs SteeringWheel top Y={wheel_top_py:.1f} -> clearance={clearance_px:+.1f} px [{'OK' if clearance_px > 0 else 'OVERLAP'}]")
    if clearance_px <= 0.0:
        errors.append(f"BUG-V010-P2-B regression: SteeringWheel top rim overlaps Dash_LCD_Surface ({clearance_px:+.1f} px)")

    sw_span = bus["nodes"]["SteeringWheel"]["local_span"]
    if not (sw_span[2] < sw_span[0] * 0.45 and sw_span[2] < sw_span[1] * 0.45):
        errors.append(f"SteeringWheel local Z not thinnest spin axis: {sw_span}")

    ck_verts = bus["nodes"]["Cockpit_Interior"]["world_verts"]
    eye_block = ck_verts[(np.abs(ck_verts[:, 0] + 0.68) < 0.18) & (ck_verts[:, 1] > 2.08) & (ck_verts[:, 1] < 2.46) & (ck_verts[:, 2] > -4.70) & (ck_verts[:, 2] < -4.22)]
    print(f"  EyeClr Vertices blocking 1P camera cone = {len(eye_block)} (must be 0)")
    if len(eye_block) > 0:
        errors.append(f"{len(eye_block)} cockpit vertices block EYE_1P forward sightline!")

    # AUTOMATED BUG-V016-002 GUARD: Zero protruding dark brow bar ahead of curved exterior windshield brow (Y in [2.85..3.25])!
    # - Cockpit_Interior overhead header & tint MUST stay strictly behind the curved outer brow envelope Z_outer(x)!
    # - Body_Chassis mat_trim_dark at Y in [2.95..3.25] MUST NOT protrude ahead of the -5.585 windshield plane!
    brow_pokes = 0
    for pr in bus["nodes"]["Cockpit_Interior"]["prims"]:
        if pr["mat_name"] not in ("mat_trim_dark", "glass_tinted"):
            continue
        pts = pr["world_pts"]
        m_b = (pts[:, 1] >= 2.84) & (pts[:, 1] <= 3.25) & (pts[:, 2] <= -5.20)
        if not m_b.any():
            continue
        sb = pts[m_b]
        u = np.minimum(1.0, np.abs(sb[:, 0]) / 1.15)
        z_outer = -5.58 + 0.02 * (u ** 2) + 0.24 * (u ** 4)
        brow_pokes += int(np.sum(sb[:, 2] < (z_outer + 0.005)))
    for pr in bus["nodes"]["Body_Chassis"]["prims"]:
        if pr["mat_name"] != "mat_trim_dark":
            continue
        pts = pr["world_pts"]
        m_b = (pts[:, 1] >= 2.95) & (pts[:, 1] <= 3.25) & (pts[:, 2] < -5.595)
        brow_pokes += int(np.sum(m_b))
    print(f"  BrowClr BUG-V016-002 protruding upper brow vertices = {brow_pokes} (must be 0)")
    if brow_pokes > 0:
        errors.append(f"BUG-V016-002 regression: {brow_pokes} dark brow/header vertices protrude outside upper windshield!")

    # AUTOMATED BUG-V016-001 GUARD: Mirror stalks reach solidly INTO A-pillars (|X|_min <= 1.15) AND MirrorSurface strictly inside shell!
    for m_name, s_name in (("Mirror_L", "MirrorSurface_L"), ("Mirror_R", "MirrorSurface_R")):
        mpts = bus["nodes"][m_name]["world_verts"]
        spts = bus["nodes"][s_name]["world_verts"]
        root_x_abs = float(np.abs(mpts[:, 0]).min())
        # Project MirrorSurface corners & Mirror housing onto eye plane to confirm strictly inset on all 4 sides!
        sc_px = [project_1p_1280x720(pt)[0] for pt in spts]
        sc_py = [project_1p_1280x720(pt)[1] for pt in spts]
        cap_prims = [p for p in bus["nodes"][m_name]["prims"] if p["mat_name"] == "livery_body"]
        cap_pts = cap_prims[0]["world_pts"] if cap_prims else mpts
        cc_px = [project_1p_1280x720(pt)[0] for pt in cap_pts]
        cc_py = [project_1p_1280x720(pt)[1] for pt in cap_pts]
        inset_ok = (min(sc_px) > min(cc_px) + 1.0 and max(sc_px) < max(cc_px) - 1.0
                    and min(sc_py) > min(cc_py) + 1.0 and max(sc_py) < max(cc_py) - 1.0)
        print(f"  Mirror {m_name:16s}: stalk_root_|X|={root_x_abs:.3f}m (<=1.16m A-pillar) | surface_inset_in_shell={'OK' if inset_ok else 'OVERHANG'}")
        if root_x_abs > 1.16:
            errors.append(f"BUG-V016-001 regression: {m_name} stalk detached from A-pillar (min|X|={root_x_abs:.3f}m > 1.16m)")
        if not inset_ok:
            errors.append(f"BUG-V016-001 regression: {s_name} overhangs outside {m_name} maroon shell in 1P view!")

    for mname in ("MirrorSurface_L", "MirrorSurface_R"):
        pos = bus["nodes"][mname]["translation"]
        px, py, _ = project_1p_1280x720(pos)
        mpts = bus["nodes"][mname]["world_verts"]
        c_pxs = [project_1p_1280x720(pt)[0] for pt in mpts]
        c_pys = [project_1p_1280x720(pt)[1] for pt in mpts]
        ok_m = (70.0 <= px <= 1210.0 and 90.0 <= py <= 600.0 and min(c_pxs) >= 20.0 and max(c_pxs) <= 1260.0)
        print(f"  Frame  {mname:16s}: center=({px:6.1f}, {py:5.1f}) x=[{min(c_pxs):.0f}..{max(c_pxs):.0f}] y=[{min(c_pys):.0f}..{max(c_pys):.0f}] [{'OK' if ok_m else 'OUT'}]")
        if not ok_m:
            errors.append(f"{mname} out of FOV={FOV_1P_DEG:.0f} 1280x720 1P frame: center=({px:.1f}, {py:.1f})")

    for bname in [n for n in REQUIRED_BUS_NODES if n.startswith("Btn_")]:
        pos = bus["nodes"][bname]["translation"]
        px, py, _ = project_1p_1280x720(pos)
        ok = (700.0 <= px <= 980.0 and 440.0 <= py <= 600.0)
        print(f"  Switch {bname:16s}: pos=({pos[0]:+.2f},{pos[1]:+.2f},{pos[2]:+.2f}) -> 1280x720=({px:6.1f}, {py:5.1f}) [{'OK' if ok else 'OUT'}]")
        if not ok:
            errors.append(f"{bname} projected outside [700..980]x[440..600]: ({px:.1f}, {py:.1f})")

    print("\n=== 2. MODULAR 20-VIP SLEEPER CABIN (modules/mod_cabin_20vip.glb) ===")
    cab_tris = 0
    if not os.path.isfile(CABIN_GLB):
        errors.append(f"Missing production 20-VIP cabin GLB: {CABIN_GLB}")
    else:
        cab = inspect_glb_metrics(CABIN_GLB)
        cab_tris = cab["tris"]
        cmin, cmax = cab["w_min"], cab["w_max"]
        inst_bays = [k for k in cab["nodes"] if k.startswith("VIP_Bay_")]
        shared_mesh_ids = {cab["nodes"][k]["mesh_idx"] for k in inst_bays}
        print(f"  File Size : {cab['size_kb']:.1f} KB (budget < 1536 KB)")
        print(f"  Triangles : Rendered={cab['tris']} (Unique={cab['unique_tris']} via {len(inst_bays)} instanced bays sharing {len(shared_mesh_ids)} glTF mesh!)")
        print(f"  Materials : {len(cab['materials'])} (budget <= 6): {cab['materials']}")
        print(f"  Cabin AABB: X=[{cmin[0]:+.3f}..{cmax[0]:+.3f}] Y=[{cmin[1]:+.3f}..{cmax[1]:+.3f}] Z=[{cmin[2]:+.3f}..{cmax[2]:+.3f}]")
        if len(inst_bays) != 5 or len(shared_mesh_ids) != 1:
            errors.append(f"Expected 5 instanced VIP_Bay_* nodes sharing 1 mesh, got {len(inst_bays)} bays / {len(shared_mesh_ids)} meshes")
        if not (18000 <= cab["tris"] <= 26000):
            errors.append(f"Cabin 20-VIP rendered tris outside [18,000..26,000]: {cab['tris']}")
        if len(cab["materials"]) > 6:
            errors.append(f"Cabin 20-VIP material count > 6: {len(cab['materials'])}")
        if cab["size_kb"] >= 1536.0:
            errors.append(f"Cabin 20-VIP GLB >= 1.5 MB: {cab['size_kb']:.1f} KB")
        if abs(cmin[0]) > 1.18 or abs(cmax[0]) > 1.18:
            errors.append(f"Cabin 20-VIP pokes through side walls: X=[{cmin[0]:.3f}..{cmax[0]:.3f}]")
        if cmin[1] < 1.15 or cmax[1] > 3.36:
            errors.append(f"Cabin 20-VIP pokes through floor/roof: Y=[{cmin[1]:.3f}..{cmax[1]:.3f}]")
        if cmin[2] < -3.82 or cmax[2] > 5.75:
            errors.append(f"Cabin 20-VIP pokes through cockpit/rear wall: Z=[{cmin[2]:.3f}..{cmax[2]:.3f}]")

        bay0 = cab["nodes"].get("VIP_Bay_0")
        if bay0:
            bed_prims = [p for p in bay0["prims"] if p["mat_name"] == "mat_vip_leather"]
            curt_prims = [p for p in bay0["prims"] if p["mat_name"] == "mat_vip_carpet"]
            lad_prims = [p for p in bay0["prims"] if p["mat_name"] == "mat_vip_chrome"]
            wood_prims = [p for p in bay0["prims"] if p["mat_name"] == "mat_vip_walnut"]
            if bed_prims and curt_prims and lad_prims and wood_prims:
                bpts, cpts, lpts, wpts = bed_prims[0]["world_pts"], curt_prims[0]["world_pts"], lad_prims[0]["world_pts"], wood_prims[0]["world_pts"]
                b_low, b_up = bpts[bpts[:, 1] < 2.00], bpts[bpts[:, 1] >= 2.00]
                c_low, c_up = cpts[cpts[:, 1] < 2.25], cpts[cpts[:, 1] >= 2.25]
                low_curt_clr = float(c_low[:, 1].min()) - float(b_low[:, 1].max())
                up_curt_clr = float(c_up[:, 1].min()) - float(b_up[:, 1].max())
                lad_low = lpts[(lpts[:, 1] < float(b_low[:, 1].max()) + 0.08) & (np.abs(lpts[:, 0]) < 0.35)]
                lad_clr = float(np.abs(b_low[:, 0]).min()) - (float(np.abs(lad_low[:, 0]).max()) if len(lad_low) else 0.0)
                wall_inset = float(np.abs(wpts[:, 0]).max()) - float(np.abs(bpts[:, 0]).max())
                print(f"  ZeroClip  : CurtVsBed low={low_curt_clr*100:+.1f}cm up={up_curt_clr*100:+.1f}cm (>=4.0cm) | LadVsBed={lad_clr*100:+.1f}cm (>=3.0cm) | BedWallInset={wall_inset*100:+.1f}cm (>=2.0cm)")
                if low_curt_clr < 0.04 or up_curt_clr < 0.04:
                    errors.append(f"Cabin curtain too close to / clipping bed: low={low_curt_clr*100:.1f}cm, up={up_curt_clr*100:.1f}cm")
                if lad_clr < 0.03:
                    errors.append(f"Chrome ladder clipping lower bed: {lad_clr*100:.1f}cm")
                if wall_inset < 0.02:
                    errors.append(f"Mattress outer edge clipping walnut wall: {wall_inset*100:.1f}cm")

        cab_ceil = [m for m in cab["materials_raw"] if m.get("name") == "mat_vip_ceiling"]
        cab_led = [m for m in cab["materials_raw"] if m.get("name") == "mat_vip_led_glow"]
        if not cab_ceil or not cab_ceil[0].get("doubleSided", False):
            errors.append("Cabin mat_vip_ceiling must have doubleSided=True!")
        if not cab_led:
            errors.append("Missing mat_vip_led_glow in mod_cabin_20vip.glb")
        else:
            ef = cab_led[0].get("emissiveFactor", [0, 0, 0])
            print(f"  Cabin LED : emissiveFactor=({ef[0]:.2f}, {ef[1]:.2f}, {ef[2]:.2f}) [warm champagne-gold]")
            if not (ef[0] > ef[1] > ef[2] and ef[0] >= 0.90 and ef[2] <= 0.65):
                errors.append(f"Cabin mat_vip_led_glow not warm champagne-gold: {ef}")

    print("\n=== 3. 8 EXTERNAL SWAPPABLE MODULAR GLBs (assets/models/buses/modules/) ===")
    mod_tris = {}
    for fname in EXPECTED_MODULES:
        fpath = os.path.join(MOD_DIR, fname)
        if not os.path.isfile(fpath):
            errors.append(f"Missing modular GLB: {fname}")
            continue
        mm = inspect_glb_metrics(fpath)
        mod_tris[fname] = mm["tris"]
        sp = mm["w_max"] - mm["w_min"]
        print(f"  {fname:28s} | tris={mm['tris']:4d} | {mm['size_kb']:5.1f} KB | span=({sp[0]:.2f} x {sp[1]:.2f} x {sp[2]:.2f}m)")
        if mm["tris"] >= 1800:
            errors.append(f"Modular GLB {fname} exceeds 1800 tri budget: {mm['tris']}")
        if fname == "mod_sun_visor.glb":
            # Verify visor center lip does NOT drop into 1P forward road view (Socket_SunVisor Y=3.02 -> Y_min >= 2.90m!)
            vis_y_ctr = 3.02 + float(mm["w_min"][1])
            if vis_y_ctr < 2.88:
                errors.append(f"mod_sun_visor.glb hangs too low into 1P view: Y_world_min={vis_y_ctr:.3f}m (< 2.88m)")

    active_ext_mods = (
        mod_tris.get("mod_grille_chrome.glb", 0)
        + mod_tris.get("mod_sun_visor.glb", 0)
        + mod_tris.get("mod_led_board.glb", 0)
        + 2 * mod_tris.get("mod_rim_alcoa_front.glb", 0)
        + 2 * mod_tris.get("mod_rim_alcoa_rear.glb", 0)
    )
    combined_tris = bus["tris"] + cab_tris + active_ext_mods
    print(f"  COMBINED ACTIVE COACH: Base {bus['tris']} + Cabin20VIP {cab_tris} + ExtMods {active_ext_mods} = {combined_tris} tris (v0.1.6 budget <= 80,000)")
    if combined_tris > 80000:
        errors.append(f"Combined active coach + 20-VIP cabin + exterior modules > 80,000 tris: {combined_tris}")

    print("\n=== 4. MODULAR VN ROADSIDE PROPS ===")
    for fname in EXPECTED_PROPS:
        fpath = os.path.join(PROPS_DIR, fname)
        if not os.path.isfile(fpath):
            errors.append(f"Missing prop GLB: {fname}")
            continue
        pm = inspect_glb_metrics(fpath)
        print(f"  {fname:26s} | tris={pm['tris']:4d} | {pm['size_kb']:6.1f} KB | Y=[{pm['w_min'][1]:+.3f}..{pm['w_max'][1]:+.3f}]")
        if pm["tris"] >= 1500:
            errors.append(f"Prop {fname} exceeds 1500 tri budget: {pm['tris']}")
        if abs(pm["w_min"][1]) > 0.02:
            errors.append(f"Prop {fname} base not flush at Y=0.0 (Y_min={pm['w_min'][1]:.3f})")
        if fname == "prop_palm_tree.glb":
            fmat = [m for m in pm["materials_raw"] if m.get("name") == "mat_palm_frond"]
            if not fmat or fmat[0].get("alphaMode") != "MASK" or not fmat[0].get("doubleSided"):
                errors.append(f"Palm tree foliage alphaMode/doubleSided violation: {fmat}")

    print("\n=== 5. INTERIOR, LIVERY, ICON & WORLD TEXTURES ===")
    tex_specs = [
        ("interior/mobihome_dash_trim_wood.jpg",   (1024, 1024), "JPEG"),
        ("interior/mobihome_dash_trim_carbon.jpg", (1024, 1024), "JPEG"),
        ("interior/dash_grain_albedo.jpg",         (512,  512),  "JPEG"),
        ("interior/dash_trim_wood.jpg",            (512,  512),  "JPEG"),
        ("interior/dash_trim_carbon.jpg",          (512,  512),  "JPEG"),
        ("interior/cockpit_switches.png",          (512,  256),  "PNG"),
        ("interior/led_route_dalat.png",           (512,  128),  "PNG"),
        ("liveries/vn_sleeper_40_template.png",    (2048, 2048), "PNG"),
        ("liveries/vn_sleeper_40_default.png",     (2048, 2048), "PNG"),
        ("icon_bsvn_1024.png",                     (1024, 1024), "PNG"),
        ("world/asphalt_albedo.jpg",               (1024, 1024), "JPEG"),
        ("world/asphalt_roughness.png",            (512,  512),  "PNG"),
        ("world/grass_tropical_albedo.jpg",        (512,  512),  "JPEG"),
        ("world/rock_cliff_albedo.jpg",            (512,  512),  "JPEG"),
    ]
    for rel, exp_sz, exp_fmt in tex_specs:
        fp = os.path.join(TEX_DIR, rel)
        if not os.path.isfile(fp):
            errors.append(f"Missing texture: {rel}")
            continue
        im = Image.open(fp)
        kb = os.path.getsize(fp) / 1024.0
        extra = ""
        if exp_fmt == "JPEG":
            icc = "icc_profile" in im.info
            prog = bool(im.info.get("progressive", False))
            extra = f" | icc={icc}, progressive={prog}"
            if icc or prog:
                errors.append(f"JPEG {rel} must be ICC-free baseline (icc={icc}, progressive={prog})")
        if rel == "interior/mobihome_dash_trim_carbon.jpg":
            mean_srgb = float(np.asarray(im.convert("RGB"), dtype=np.float32).mean() / 255.0)
            extra += f", mean_srgb={mean_srgb:.3f}"
            if not (0.32 <= mean_srgb <= 0.44):
                errors.append(f"BUG-V015-001 regression: {rel} mean_srgb={mean_srgb:.3f} outside [0.32..0.44]")
        elif rel == "interior/dash_grain_albedo.jpg":
            mean_srgb = float(np.asarray(im.convert("RGB"), dtype=np.float32).mean() / 255.0)
            extra += f", mean_srgb={mean_srgb:.3f}"
            if not (0.36 <= mean_srgb <= 0.42):
                errors.append(f"BUG-V015-001 regression: {rel} mean_srgb={mean_srgb:.3f} outside [0.36..0.42]")
        elif rel == "interior/dash_trim_carbon.jpg":
            mean_srgb = float(np.asarray(im.convert("RGB"), dtype=np.float32).mean() / 255.0)
            extra += f", mean_srgb={mean_srgb:.3f}"
            if not (0.39 <= mean_srgb <= 0.46):
                errors.append(f"BUG-V015-001 regression: {rel} mean_srgb={mean_srgb:.3f} outside [0.39..0.46]")
        print(f"  {rel:42s} | {im.size[0]:4d}x{im.size[1]:4d} {im.format:4s} | {kb:6.1f} KB{extra}")
        if im.size != exp_sz or im.format != exp_fmt:
            errors.append(f"Texture mismatch for {rel}: got {im.size} {im.format}, exp {exp_sz} {exp_fmt}")

    print("\n=== 6. PRESERVED STAGING BACKUP ARCHIVE (assets/models/buses/staging/) ===")
    for sf in ("vn_mobihome_20vip.glb", "mod_cabin_20vip.glb"):
        sp = os.path.join(STAGING_DIR, sf)
        ok_s = os.path.isfile(sp) and os.path.getsize(sp) > 100000
        print(f"  Backup {sf:28s}: {'INTACT' if ok_s else 'MISSING'} ({os.path.getsize(sp)/1024:.1f} KB)" if ok_s else f"  Backup {sf}: MISSING")
        if not ok_s:
            errors.append(f"Missing preserved Founder staging backup: {sp}")

    print("")
    if errors:
        for e in errors:
            print(f"[FAIL] {e}")
        return 1
    print("[PASS] ALL v0.1.6 HERO MOBIHOME 20-VIP, MODULAR CABIN, EXTERIOR MODULES, PROPS, TEXTURES & STAGING BACKUP CHECKS PASSED (0 errors).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
