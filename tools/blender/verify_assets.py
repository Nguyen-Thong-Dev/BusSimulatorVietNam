#!/usr/bin/env python3
"""Binary glTF 2.0, Normal Orientation, 1P Framing & Texture Contract Verifier (v0.1.0)."""

import json
import math
import os
import struct
import sys
import numpy as np
from PIL import Image

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
BUS_GLB = os.path.join(REPO_ROOT, "assets", "models", "buses", "vn_sleeper_40.glb")
PROPS_DIR = os.path.join(REPO_ROOT, "assets", "models", "props")
TEX_DIR = os.path.join(REPO_ROOT, "assets", "textures")

REQUIRED_BUS_NODES = [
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
]

EXPECTED_PIVOTS = {
    "Wheel_FL": (-1.06, 0.51, -3.35),
    "Wheel_FR": ( 1.06, 0.51, -3.35),
    "Wheel_RL": (-1.00, 0.51,  2.85),
    "Wheel_RR": ( 1.00, 0.51,  2.85),
    "SteeringWheel": (-0.72, 1.72, -5.02),
}

EXPECTED_PROPS = [
    "prop_slalom_cone.glb",
    "prop_qcvn_sign_steep.glb",
    "prop_qcvn_sign_curve.glb",
    "prop_convex_mirror.glb",
    "prop_street_lamp.glb",
    "prop_palm_tree.glb",
    "prop_terminal_canopy.glb",
]

# Frozen COCKPIT_1P camera parameters (16:9 1280x720)
EYE_1P = np.array([-0.68, 2.20, -4.18], dtype=np.float64)
PITCH_1P_DEG = -6.5
FOV_1P_DEG = 74.0


def parse_glb(path: str):
    with open(path, "rb") as f:
        data = f.read()
    magic, version, total_len = struct.unpack_from("<4sII", data, 0)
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

    total_tris = 0
    for m in meshes:
        for prim in m.get("primitives", []):
            if prim.get("mode", 4) != 4:
                continue
            if "indices" in prim:
                total_tris += accessors[prim["indices"]]["count"] // 3
            else:
                total_tris += accessors[prim["attributes"]["POSITION"]]["count"] // 3

    w_min = np.array([1e9, 1e9, 1e9], dtype=np.float64)
    w_max = np.array([-1e9, -1e9, -1e9], dtype=np.float64)
    node_map = {}

    for node in nodes:
        nname = node.get("name", "")
        t = np.array(node.get("translation", [0.0, 0.0, 0.0]), dtype=np.float64)
        r = quat_to_mat(node.get("rotation", [0.0, 0.0, 0.0, 1.0]))
        s = np.array(node.get("scale", [1.0, 1.0, 1.0]), dtype=np.float64)

        n_min = np.array([1e9, 1e9, 1e9], dtype=np.float64)
        n_max = np.array([-1e9, -1e9, -1e9], dtype=np.float64)
        prims_info = []

        if "mesh" in node:
            m = meshes[node["mesh"]]
            for prim in m.get("primitives", []):
                pos_acc = accessors[prim["attributes"]["POSITION"]]
                pmin = np.array(pos_acc["min"], dtype=np.float64)
                pmax = np.array(pos_acc["max"], dtype=np.float64)
                for ix in (0, 1):
                    for iy in (0, 1):
                        for iz in (0, 1):
                            corner = np.array([pmax[0] if ix else pmin[0],
                                               pmax[1] if iy else pmin[1],
                                               pmax[2] if iz else pmin[2]])
                            wc = (r @ (corner * s)) + t
                            w_min = np.minimum(w_min, wc)
                            w_max = np.maximum(w_max, wc)
                            n_min = np.minimum(n_min, wc)
                            n_max = np.maximum(n_max, wc)

                mat_obj = mats[prim["material"]]
                pos_arr = read_accessor(gltf, bin_chunk, prim["attributes"]["POSITION"])
                nrm_arr = read_accessor(gltf, bin_chunk, prim["attributes"]["NORMAL"])
                prims_info.append({
                    "mat_name": mat_obj.get("name", ""),
                    "double_sided": bool(mat_obj.get("doubleSided", False)),
                    "local_span": (pos_arr.max(0) - pos_arr.min(0)).astype(np.float64),
                    "world_center": (r @ pos_arr.mean(0).astype(np.float64)) + t,
                    "world_normal_mean": r @ nrm_arr.mean(0).astype(np.float64),
                })

        node_map[nname] = {
            "translation": t.tolist(),
            "rotation": node.get("rotation", [0, 0, 0, 1]),
            "w_min": n_min,
            "w_max": n_max,
            "prims": prims_info,
        }

    return {
        "tris": total_tris,
        "materials": [m.get("name", "") for m in mats],
        "materials_raw": mats,
        "size_kb": fsize / 1024.0,
        "w_min": w_min,
        "w_max": w_max,
        "nodes": node_map,
    }


def main() -> int:
    errors = []

    print("=== 1. HERO SLEEPER BUS (vn_sleeper_40.glb) ===")
    bus = inspect_glb_metrics(BUS_GLB)
    sz = bus["w_max"] - bus["w_min"]
    body = bus["nodes"]["Body_Chassis"]
    body_span = body["w_max"] - body["w_min"]
    print(f"  File Size : {bus['size_kb']:.1f} KB (budget < 15360 KB)")
    print(f"  Triangles : {bus['tris']} (budget 15,000 - 40,000)")
    print(f"  Materials : {len(bus['materials'])} (budget <= 12): {bus['materials']}")
    print(f"  Body Span : W={body_span[0]:.3f}m, H_max={bus['w_max'][1]:.3f}m, L={body_span[2]:.3f}m")
    print(f"  World AABB: Y=[{bus['w_min'][1]:+.3f}..{bus['w_max'][1]:+.3f}], Z=[{bus['w_min'][2]:+.3f}..{bus['w_max'][2]:+.3f}]")

    if not (15000 <= bus["tris"] <= 40000):
        errors.append(f"Bus tri count out of budget: {bus['tris']}")
    if len(bus["materials"]) > 12:
        errors.append(f"Bus material count > 12: {len(bus['materials'])}")
    if "livery_body" not in bus["materials"]:
        errors.append("Missing required material slot: livery_body")
    if abs(bus["w_min"][1]) > 0.015:
        errors.append(f"Bus tires not flush with Y=0.0 (Y_min={bus['w_min'][1]:.4f})")
    if abs(bus["w_max"][1] - 3.58) > 0.03:
        errors.append(f"Bus height != 3.58m (Y_max={bus['w_max'][1]:.4f})")
    if abs(body_span[2] - 12.18) > 0.05:
        errors.append(f"Body_Chassis length != 12.18m (L={body_span[2]:.4f})")

    missing_nodes = [n for n in REQUIRED_BUS_NODES if n not in bus["nodes"]]
    if missing_nodes:
        errors.append(f"Missing required bus nodes: {missing_nodes}")
    else:
        print(f"  Nodes OK  : ALL {len(REQUIRED_BUS_NODES)}/{len(REQUIRED_BUS_NODES)} required named sub-nodes verified!")

    for pname, exp in EXPECTED_PIVOTS.items():
        if pname in bus["nodes"]:
            got = bus["nodes"][pname]["translation"]
            diff = np.linalg.norm(np.array(got) - np.array(exp))
            status = "OK" if diff < 0.005 else "MISMATCH"
            print(f"  Pivot {pname:14s}: got=({got[0]:+.3f}, {got[1]:+.3f}, {got[2]:+.3f}) [{status}]")
            if diff >= 0.005:
                errors.append(f"Pivot mismatch for {pname}: got={got}, exp={exp}")

    print("\n=== 1B. COCKPIT NORMALS, NEEDLES, LCD ASPECT & 1P 1280x720 FRAMING ===")
    # Check front-facing normals toward Eye (-0.68, 2.20, -4.18) on Gauge Face, LCD, MirrorSurface_L/R
    normal_checks = [
        ("Cockpit_Interior", "mat_dash_gauges", True),
        ("Dash_LCD_Surface", "mat_dash_lcd", True),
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
        if dot_val < 0.80:
            errors.append(f"{nname}:{mname} normal not facing Driver Eye! dot={dot_val:+.3f}")
        if req_ds and not p["double_sided"]:
            errors.append(f"{nname}:{mname} expected doubleSided=True")
        if (not req_ds) and p["double_sided"]:
            errors.append(f"{nname}:{mname} expected doubleSided=False")

    # Verify solid 3D thickness on Needle_Speed & Needle_RPM
    for nname in ("Needle_Speed", "Needle_RPM"):
        prims = [p for p in bus["nodes"][nname]["prims"] if p["mat_name"] == "mat_emissive_parts"]
        span = prims[0]["local_span"]
        print(f"  Solid  {nname:16s}: local_span=({span[0]:.4f}, {span[1]:.4f}, {span[2]:.4f}m)")
        if span[2] < 0.003:
            errors.append(f"{nname} blade is not solid 3D (thickness={span[2]:.4f}m < 0.003m)")

    # Verify Dash_LCD_Surface exact 0.10m x 0.14m (1:1.4 portrait aspect)
    lcd_span = bus["nodes"]["Dash_LCD_Surface"]["prims"][0]["local_span"]
    aspect_lcd = lcd_span[1] / max(lcd_span[0], 1e-6)
    print(f"  LCD    Dash_LCD_Surface: W={lcd_span[0]:.3f}m x H={lcd_span[1]:.3f}m (aspect 1:{aspect_lcd:.2f})")
    if abs(lcd_span[0] - 0.10) > 0.005 or abs(lcd_span[1] - 0.14) > 0.005:
        errors.append(f"Dash_LCD_Surface size mismatch: {lcd_span[:2]} (expected 0.10 x 0.14)")

    # Verify 1280x720 1P Screen Framing for Mirrors and all 8 Clickable Switches
    for mname in ("MirrorSurface_L", "MirrorSurface_R"):
        pos = bus["nodes"][mname]["translation"]
        px, py, zc = project_1p_1280x720(pos)
        print(f"  Frame  {mname:16s}: pos=({pos[0]:+.2f},{pos[1]:+.2f},{pos[2]:+.2f}) -> 1280x720=({px:6.1f}, {py:5.1f})")
        if not (60.0 <= px <= 1220.0 and 80.0 <= py <= 640.0):
            errors.append(f"{mname} out of 1280x720 1P frame: ({px:.1f}, {py:.1f})")

    btn_names = [n for n in REQUIRED_BUS_NODES if n.startswith("Btn_")]
    for bname in btn_names:
        pos = bus["nodes"][bname]["translation"]
        px, py, zc = project_1p_1280x720(pos)
        ok = (500.0 <= px <= 940.0 and 480.0 <= py <= 680.0)
        print(f"  Switch {bname:16s}: pos=({pos[0]:+.2f},{pos[1]:+.2f},{pos[2]:+.2f}) -> 1280x720=({px:6.1f}, {py:5.1f}) [{'OK' if ok else 'OUT'}]")
        if not ok:
            errors.append(f"{bname} projected outside [500..940]x[480..680]: ({px:.1f}, {py:.1f})")

    print("\n=== 2. MODULAR VN ROADSIDE PROPS ===")
    for fname in EXPECTED_PROPS:
        fpath = os.path.join(PROPS_DIR, fname)
        if not os.path.isfile(fpath):
            errors.append(f"Missing prop GLB: {fname}")
            continue
        pm = inspect_glb_metrics(fpath)
        sp = pm["w_max"] - pm["w_min"]
        print(f"  {fname:26s} | tris={pm['tris']:4d} | {pm['size_kb']:6.1f} KB | "
              f"Y=[{pm['w_min'][1]:+.3f}..{pm['w_max'][1]:+.3f}] | span=({sp[0]:.2f} x {sp[1]:.2f} x {sp[2]:.2f}m)")
        if pm["tris"] >= 1500:
            errors.append(f"Prop {fname} exceeds 1500 tri budget: {pm['tris']}")
        if abs(pm["w_min"][1]) > 0.02:
            errors.append(f"Prop {fname} base not flush at Y=0.0 (Y_min={pm['w_min'][1]:.3f})")
        if fname == "prop_palm_tree.glb":
            fmat = [m for m in pm["materials_raw"] if m.get("name") == "mat_palm_frond"]
            if not fmat or fmat[0].get("alphaMode") != "MASK" or not fmat[0].get("doubleSided"):
                errors.append(f"Palm tree foliage alphaMode/doubleSided violation: {fmat}")
            else:
                print(f"    -> Foliage Verified: alphaMode={fmat[0]['alphaMode']}, alphaCutoff={fmat[0].get('alphaCutoff')}, doubleSided={fmat[0]['doubleSided']}")

    print("\n=== 3. TEXTURES & ICON ===")
    tex_specs = [
        ("liveries/vn_sleeper_40_template.png", (2048, 2048), "PNG"),
        ("liveries/vn_sleeper_40_default.png",  (2048, 2048), "PNG"),
        ("icon_bsvn_1024.png",                  (1024, 1024), "PNG"),
        ("world/asphalt_albedo.jpg",            (1024, 1024), "JPEG"),
        ("world/asphalt_roughness.png",         (512,  512),  "PNG"),
        ("world/grass_tropical_albedo.jpg",     (512,  512),  "JPEG"),
        ("world/rock_cliff_albedo.jpg",         (512,  512),  "JPEG"),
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
        if rel == "world/asphalt_albedo.jpg":
            arr = np.array(im.convert("RGB"), dtype=np.float32) / 255.0
            luma = float(np.mean(0.2126 * arr[:, :, 0] + 0.7152 * arr[:, :, 1] + 0.0722 * arr[:, :, 2]))
            extra += f" | mean_luma={luma:.3f}"
            if not (0.28 <= luma <= 0.40):
                errors.append(f"Asphalt mean_luma out of target 0.30-0.38: {luma:.3f}")
        if rel == "world/asphalt_roughness.png":
            arr = np.array(im, dtype=np.uint8)
            extra += f" | range=[{arr.min()}..{arr.max()}], mode={im.mode}"
        print(f"  {rel:38s} | {im.size[0]:4d}x{im.size[1]:4d} {im.format:4s} | {kb:6.1f} KB{extra}")
        if im.size != exp_sz or im.format != exp_fmt:
            errors.append(f"Texture mismatch for {rel}: got {im.size} {im.format}, exp {exp_sz} {exp_fmt}")

    print("")
    if errors:
        for e in errors:
            print(f"[FAIL] {e}")
        return 1
    print("[PASS] ALL GLB, NODE, PIVOT, NORMAL, 1P FRAMING, FOLIAGE ALPHA & TEXTURE CHECKS PASSED (0 errors).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
