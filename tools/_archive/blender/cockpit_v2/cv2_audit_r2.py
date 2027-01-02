"""Cockpit v2 round-2 GLB audit (system Python, pure json/struct, no Blender).

Usage: python tools/blender/cockpit_v2/cv2_audit_r2.py <src.glb> <r1.glb> <r2.glb>
Checks: node count / names / parents / TRS deltas vs source, kept-node mesh UV + position data unchanged
(Btn_*, Needle_*, Dash_LCD_Surface), cockpit tris / primitives / materials per GLB, images with sizes.
"""
import hashlib
import json
import struct
import sys

COCKPIT = [
    "Cockpit_Interior", "Dash_Trim_Inlay", "SteeringWheel", "Stalk_Left", "Stalk_Right", "Pedal_Gas",
    "Pedal_Brake", "GearLever", "ParkingBrakeLever", "Needle_Speed", "Needle_RPM", "Dash_LCD_Surface",
    "Dash_Backlight", "Btn_Headlights", "Btn_HighBeam", "Btn_Hazard", "Btn_Wiper", "Btn_DoorFront",
    "Btn_DoorMid", "Btn_ParkingBrake", "Btn_Retarder", "Seat_Driver",
]
KEPT = ["Needle_Speed", "Needle_RPM", "Dash_LCD_Surface", "Btn_Headlights", "Btn_HighBeam", "Btn_Hazard",
        "Btn_Wiper", "Btn_DoorFront", "Btn_DoorMid", "Btn_ParkingBrake", "Btn_Retarder"]
CTYPE = {5120: ("b", 1), 5121: ("B", 1), 5122: ("h", 2), 5123: ("H", 2), 5125: ("I", 4), 5126: ("f", 4)}
NCOMP = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


def load(p):
    with open(p, "rb") as f:
        f.read(12)
        ln, _t = struct.unpack("<II", f.read(8))
        j = json.loads(f.read(ln))
        f.read(8)
        binc = f.read()
    return j, binc


def acc_data(j, binc, ai):
    a = j["accessors"][ai]
    bv = j["bufferViews"][a["bufferView"]]
    fmt, sz = CTYPE[a["componentType"]]
    nc = NCOMP[a["type"]]
    stride = bv.get("byteStride", sz * nc)
    off = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
    out = []
    for i in range(a["count"]):
        out.append(struct.unpack_from("<" + fmt * nc, binc, off + i * stride))
    return out


def mesh_sig(j, binc, node):
    """Order-independent signature of (position, uv0) pairs per primitive, rounded."""
    if "mesh" not in node:
        return None
    sig = []
    for p in j["meshes"][node["mesh"]]["primitives"]:
        pos = acc_data(j, binc, p["attributes"]["POSITION"])
        uv = acc_data(j, binc, p["attributes"]["TEXCOORD_0"]) if "TEXCOORD_0" in p["attributes"] else [()] * len(pos)
        idx = acc_data(j, binc, p["indices"])
        tri = sorted(tuple(tuple(round(v, 4) for v in pos[i[0]]) + tuple(round(v, 4) for v in uv[i[0]])
                           for i in [k]) for k in idx)
        sig.append(hashlib.sha1(repr(tri).encode()).hexdigest()[:12])
    return sorted(sig)


def stats(j):
    nodes = {n["name"]: n for n in j["nodes"]}
    tris, prims, mats = {}, {}, set()
    for name in COCKPIT:
        n = nodes.get(name)
        if n is None or "mesh" not in n:
            continue
        t = 0
        for p in j["meshes"][n["mesh"]]["primitives"]:
            t += j["accessors"][p["indices"]]["count"] // 3
            mats.add(j["materials"][p["material"]]["name"])
        tris[name] = t
        prims[name] = len(j["meshes"][n["mesh"]]["primitives"])
    return tris, prims, sorted(mats)


def table(j):
    par = {}
    for i, n in enumerate(j["nodes"]):
        for c in n.get("children", []):
            par[c] = n["name"]
    return {n["name"]: (par.get(i), n.get("translation", [0, 0, 0]), n.get("rotation", [0, 0, 0, 1]),
                        n.get("scale", [1, 1, 1])) for i, n in enumerate(j["nodes"])}


def main(src, r1, r2):
    a, ab = load(src)
    b, bb = load(r1)
    c, cb = load(r2)
    ta, tc = table(a), table(c)
    trs_bad = []
    for k, va in ta.items():
        vc = tc.get(k)
        if vc is None:
            continue
        d = max([abs(x - y) for x, y in zip(va[1], vc[1])] + [abs(x - y) for x, y in zip(va[2], vc[2])]
                + [abs(x - y) for x, y in zip(va[3], vc[3])])
        if va[0] != vc[0] or d > 1e-5:
            trs_bad.append((k, va[0], vc[0], round(d, 7)))
    na = {n["name"]: n for n in a["nodes"]}
    nc = {n["name"]: n for n in c["nodes"]}
    kept = {}
    for k in KEPT:
        sa, sc = mesh_sig(a, ab, na[k]), mesh_sig(c, cb, nc[k])
        kept[k] = "same" if sa == sc else "CHANGED"
    out = {"nodes": [len(a["nodes"]), len(b["nodes"]), len(c["nodes"])],
           "missing_vs_src": sorted(set(ta) - set(tc)), "extra_vs_src": sorted(set(tc) - set(ta)),
           "trs_or_parent_diffs": trs_bad, "kept_mesh_pos_uv": kept}
    for tag, j in (("src", a), ("r1", b), ("r2", c)):
        t, p, m = stats(j)
        out[tag] = {"cockpit_tris": sum(t.values()), "cockpit_prims": sum(p.values()), "cockpit_mats": m,
                    "total_mats": len(j["materials"]), "tris": t, "prims": p}
    imgs = []
    for im in c.get("images", []):
        bv = c["bufferViews"][im["bufferView"]]
        imgs.append((im.get("name"), im.get("mimeType"), bv["byteLength"]))
    out["r2_images"] = imgs
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3])
