"""Cockpit v2 GLB stats (system Python): cockpit tris, primitives (draw calls), materials, images, node TRS deltas.

Usage: python tools/blender/cockpit_v2/cv2_glb_stats.py <src.glb> <dst.glb>
"""
import json
import struct
import sys

COCKPIT = [
    "Cockpit_Interior", "Dash_Trim_Inlay", "SteeringWheel", "Stalk_Left", "Stalk_Right", "Pedal_Gas",
    "Pedal_Brake", "GearLever", "ParkingBrakeLever", "Needle_Speed", "Needle_RPM", "Dash_LCD_Surface",
    "Dash_Backlight", "Btn_Headlights", "Btn_HighBeam", "Btn_Hazard", "Btn_Wiper", "Btn_DoorFront",
    "Btn_DoorMid", "Btn_ParkingBrake", "Btn_Retarder", "Seat_Driver",
]
CHECK = COCKPIT + ["Anchor_CockpitEye", "Mirror_L", "Mirror_R", "MirrorSurface_L", "MirrorSurface_R"]


def load(p):
    with open(p, "rb") as f:
        f.read(12)
        ln, _t = struct.unpack("<II", f.read(8))
        j = json.loads(f.read(ln))
        f.read(8)
        binc = f.read()
    return j, binc


def stats(j):
    nodes = {n["name"]: n for n in j["nodes"]}
    tris = {}
    prims = {}
    mats = set()
    for name in COCKPIT:
        n = nodes.get(name)
        if n is None or "mesh" not in n:
            continue
        t = 0
        for p in j["meshes"][n["mesh"]]["primitives"]:
            acc = j["accessors"][p["indices"]]
            t += acc["count"] // 3
            mats.add(j["materials"][p["material"]]["name"])
        tris[name] = t
        prims[name] = len(j["meshes"][n["mesh"]]["primitives"])
    return tris, prims, sorted(mats)


def main(src, dst):
    a, _ = load(src)
    b, binb = load(dst)
    ta, pa, ma = stats(a)
    tb, pb, mb = stats(b)
    na = {n["name"]: n for n in a["nodes"]}
    nb = {n["name"]: n for n in b["nodes"]}
    pivots = {}
    for k in CHECK:
        x, y = na.get(k), nb.get(k)
        if x is None or y is None:
            pivots[k] = "MISSING"
            continue
        dt = max(abs(u - v) for u, v in zip(x.get("translation", [0, 0, 0]), y.get("translation", [0, 0, 0])))
        dr = max(abs(u - v) for u, v in zip(x.get("rotation", [0, 0, 0, 1]), y.get("rotation", [0, 0, 0, 1])))
        ds = max(abs(u - v) for u, v in zip(x.get("scale", [1, 1, 1]), y.get("scale", [1, 1, 1])))
        pivots[k] = [round(dt, 7), round(dr, 7), round(ds, 7)]
    imgs = []
    for im in b.get("images", []):
        bv = b["bufferViews"][im["bufferView"]]
        imgs.append((im.get("name"), im.get("mimeType"), bv["byteLength"]))
    out = {
        "cockpit_tris_before": sum(ta.values()), "cockpit_tris_after": sum(tb.values()),
        "tris_per_node_before": ta, "tris_per_node_after": tb,
        "cockpit_primitives_before": sum(pa.values()), "cockpit_primitives_after": sum(pb.values()),
        "cockpit_materials_before": ma, "cockpit_materials_after": mb,
        "total_materials_before": len(a["materials"]), "total_materials_after": len(b["materials"]),
        "pivot_deltas_t_r_s": pivots, "images_after": imgs,
    }
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
