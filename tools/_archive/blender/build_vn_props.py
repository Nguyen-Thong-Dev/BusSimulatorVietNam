#!/usr/bin/env python3
"""Blender 5.3 Builder Script for Modular Vietnamese Roadside Props (v0.1.0 Wave 1A).

Builds and exports 7 GLB assets into assets/models/props/ (all < 1500 tris, Y=0.0 flush, Godot -Z forward):
  1. prop_slalom_cone.glb      (0.75m orange-white reflective traffic cone)
  2. prop_qcvn_sign_steep.glb  (2.60m QCVN 41:2019 10% steep descent + 40 km/h speed limit sign)
  3. prop_qcvn_sign_curve.glb  (2.45m QCVN 41:2019 hairpin curve + red-white chevron marker board)
  4. prop_convex_mirror.glb    (2.45m orange-hooded hairpin convex roadside mirror)
  5. prop_street_lamp.glb      (8.50m VN highway curved steel pole with glowing emissive LED fixture)
  6. prop_palm_tree.glb        (9.00m tropical VN coconut palm; fronds alphaMode="MASK", doubleSided=true)
  7. prop_terminal_canopy.glb  (18m x 8m x 5.25m clearance VN bus station bay shelter canopy)

NEVER calls bpy.ops.wm.read_factory_settings().
"""

import json
import math
import os
import shutil
import struct
import tempfile
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

REPO_ROOT = r"C:\BusSimulatorVietNam"
PROPS_DIR = os.path.join(REPO_ROOT, "assets", "models", "props")
CACHE_DIR = os.path.join(REPO_ROOT, "tools", "blender", "_tex_cache")
os.makedirs(PROPS_DIR, exist_ok=True)


def g2b(gx: float, gy: float, gz: float) -> Vector:
    """Godot (X Right, Y Up, Z Back/-Forward) -> Blender (X Right, Y Forward, Z Up)."""
    return Vector((gx, -gz, gy))


def clear_scene_safely() -> None:
    if bpy.context.mode != "OBJECT":
        try:
            bpy.ops.object.mode_set(mode="OBJECT")
        except Exception:
            pass
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for col in (bpy.data.meshes, bpy.data.materials, bpy.data.images,
                bpy.data.lights, bpy.data.cameras, bpy.data.curves):
        for item in list(col):
            if item.users == 0:
                col.remove(item)


def load_image_packed(path: str, colorspace: str = "sRGB", gltf_name: str | None = None):
    img = bpy.data.images.load(path, check_existing=False)
    if gltf_name:
        img.name = gltf_name
    try:
        img.colorspace_settings.name = colorspace
    except Exception:
        pass
    try:
        img.pack()
    except Exception:
        pass
    return img


def make_mat(name: str, base_color=(0.5, 0.5, 0.5, 1.0), metallic=0.0, roughness=0.5,
             emission=None, emission_strength=0.0, image_path=None, use_alpha=False,
             double_sided=False, gltf_image_name: str | None = None):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    bsdf.inputs["Base Color"].default_value = base_color
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness

    if image_path and os.path.isfile(image_path):
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = load_image_packed(image_path, "sRGB", gltf_name=gltf_image_name)
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        if use_alpha:
            nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
        if emission_strength > 0.0:
            nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
            bsdf.inputs["Emission Strength"].default_value = emission_strength
    elif emission is not None and emission_strength > 0.0:
        bsdf.inputs["Emission Color"].default_value = emission
        bsdf.inputs["Emission Strength"].default_value = emission_strength

    mat.use_backface_culling = not double_sided
    return mat


def bm_add_box_g(bm, center_g, size_g, mat_idx=0, bevel_w=0.0):
    sx, sy, sz = size_g
    mat_t = Matrix.Translation(g2b(*center_g)) @ Matrix.Diagonal((sx, sz, sy, 1.0))
    ret = bmesh.ops.create_cube(bm, size=1.0, matrix=mat_t)
    verts = ret["verts"]
    faces = list({f for v in verts for f in v.link_faces})
    edges = list({e for v in verts for e in v.link_edges})
    if bevel_w > 0.0:
        bev = bmesh.ops.bevel(bm, geom=edges, offset=bevel_w, segments=1,
                              affect="EDGES", clamp_overlap=True)
        faces = list(set(faces) | set(bev.get("faces", [])))
    for f in faces:
        if f.is_valid:
            f.material_index = mat_idx
    return faces


def bm_add_cyl_g(bm, center_g, r1, r2, depth, axis_g="Y", segs=16, mat_idx=0, cap_ends=True):
    if axis_g == "Y":
        rot = Matrix.Identity(4)
    elif axis_g == "X":
        rot = Matrix.Rotation(math.radians(90.0), 4, "Y")
    else:
        rot = Matrix.Rotation(math.radians(90.0), 4, "X")
    mat_t = Matrix.Translation(g2b(*center_g)) @ rot
    ret = bmesh.ops.create_cone(
        bm, cap_ends=cap_ends, cap_tris=False, segments=segs,
        radius1=r1, radius2=r2, depth=depth, matrix=mat_t
    )
    faces = list({f for v in ret["verts"] for f in v.link_faces})
    for f in faces:
        f.material_index = mat_idx
    return faces


def bm_add_tube_g(bm, pts_g, radii, segs=10, mat_idx=0, cap=True):
    pts_b = [g2b(*p) for p in pts_g]
    rings = []
    for i, p in enumerate(pts_b):
        r = radii[i] if isinstance(radii, (list, tuple)) else radii
        if i == 0:
            tan = Vector((0.0, 0.0, 1.0)) if abs(pts_b[0].z) < 0.01 else (pts_b[1] - pts_b[0]).normalized()
        elif i == len(pts_b) - 1:
            tan = (pts_b[-1] - pts_b[-2]).normalized()
        else:
            tan = ((pts_b[i + 1] - pts_b[i]).normalized() + (pts_b[i] - pts_b[i - 1]).normalized()).normalized()
        up = Vector((0.0, 0.0, 1.0)) if abs(tan.z) < 0.92 else Vector((1.0, 0.0, 0.0))
        side = tan.cross(up).normalized()
        up2 = side.cross(tan).normalized()
        ring = [bm.verts.new(p + (side * math.cos(2.0 * math.pi * s / segs) +
                                  up2 * math.sin(2.0 * math.pi * s / segs)) * r) for s in range(segs)]
        rings.append(ring)
    faces = []
    uv_layer = bm.loops.layers.uv.verify()
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        v0 = i / max(1, len(rings) - 1) * 3.0
        v1 = (i + 1) / max(1, len(rings) - 1) * 3.0
        for s in range(segs):
            sn = (s + 1) % segs
            f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
            f.material_index = mat_idx
            u0 = s / segs
            u1 = (s + 1) / segs
            for lp, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                lp[uv_layer].uv = uv
            faces.append(f)
    if cap and len(rings) >= 2:
        for ring, rev in ((rings[0], True), (rings[-1], False)):
            f = bm.faces.new(list(reversed(ring)) if rev else ring)
            f.material_index = mat_idx
            faces.append(f)
    return faces


def bm_add_poly_g(bm, pts_g, uvs=None, mat_idx=0):
    verts = [bm.verts.new(g2b(*p)) for p in pts_g]
    f = bm.faces.new(verts)
    f.material_index = mat_idx
    if uvs is not None:
        uv_layer = bm.loops.layers.uv.verify()
        for lp, uv in zip(f.loops, uvs):
            lp[uv_layer].uv = uv
    return f


def finalize_and_export(name: str, bm, mats: list, out_path: str, smooth: bool = True,
                        recalc_normals: bool = True) -> int:
    if recalc_normals:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    uv_layer = bm.loops.layers.uv.verify()
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.polygons.foreach_set("use_smooth", [smooth] * len(mesh.polygons))
    mesh.update()
    for m in mats:
        mesh.materials.append(m)

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)

    obj.data.calc_loop_triangles()
    tris = len(obj.data.loop_triangles)

    bpy.ops.export_scene.gltf(
        filepath=out_path,
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=True,
        export_texcoords=True,
        export_normals=True,
        export_materials="EXPORT",
        export_image_format="AUTO",
        export_lights=False,
        export_cameras=False,
    )
    fsize = os.path.getsize(out_path)
    print(f"[PROP] {os.path.basename(out_path):28s} | tris={tris:4d} | size={fsize/1024:6.1f} KB")
    return tris


def patch_glb_foliage_mask(glb_path: str, target_mat_names: tuple, alpha_cutoff: float = 0.45) -> None:
    """Patch binary glTF 2.0 JSON chunk so foliage materials strictly use alphaMode='MASK', doubleSided=true."""
    with open(glb_path, "rb") as f:
        data = f.read()
    magic, version, length = struct.unpack_from("<4sII", data, 0)
    assert magic == b"glTF", f"Not a valid GLB: {glb_path}"

    json_len, json_type = struct.unpack_from("<I4s", data, 12)
    assert json_type == b"JSON"
    json_bytes = data[20:20 + json_len]
    bin_rest = data[20 + json_len:]

    gltf = json.loads(json_bytes.decode("utf-8"))
    patched = 0
    for mat in gltf.get("materials", []):
        if mat.get("name") in target_mat_names:
            mat["alphaMode"] = "MASK"
            mat["alphaCutoff"] = alpha_cutoff
            mat["doubleSided"] = True
            patched += 1
    assert patched > 0, f"No foliage material matched {target_mat_names} in {glb_path}"

    new_json = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    pad = (4 - (len(new_json) % 4)) % 4
    new_json += b" " * pad
    new_total = 12 + 8 + len(new_json) + len(bin_rest)

    out = struct.pack("<4sII", b"glTF", version, new_total)
    out += struct.pack("<I4s", len(new_json), b"JSON") + new_json + bin_rest
    with open(glb_path, "wb") as f:
        f.write(out)
    print(f"       Patched {os.path.basename(glb_path)}: {patched} foliage material(s) -> alphaMode='MASK', alphaCutoff={alpha_cutoff}, doubleSided=true")


# ---------------------------------------------------------------------------
# 1. Slalom Cone (0.75m tall orange-white reflective)
# ---------------------------------------------------------------------------
def build_slalom_cone():
    clear_scene_safely()
    m_base = make_mat("mat_cone_rubber", (0.04, 0.042, 0.046, 1.0), 0.0, 0.85)
    m_org = make_mat("mat_cone_orange", (0.95, 0.28, 0.04, 1.0), 0.0, 0.38)
    m_ref = make_mat("mat_cone_reflective", (0.96, 0.97, 0.98, 1.0), 0.15, 0.22,
                     emission=(0.95, 0.96, 0.98, 1.0), emission_strength=0.22)
    bm = bmesh.new()
    # Heavy rubber base plate flush at Y=0.0
    bm_add_box_g(bm, (0.0, 0.025, 0.0), (0.38, 0.05, 0.38), mat_idx=0, bevel_w=0.012)
    # Tapered orange cone body stacked with 2 crisp reflective white collars (Y=0.05..0.75)
    segs = 18
    bands = [
        (0.05, 0.34, 0.155, 0.105, 1),
        (0.34, 0.44, 0.105, 0.088, 2),
        (0.44, 0.52, 0.088, 0.075, 1),
        (0.52, 0.60, 0.075, 0.062, 2),
        (0.60, 0.75, 0.062, 0.036, 1),
    ]
    for y0, y1, r0, r1, mi in bands:
        bm_add_cyl_g(bm, (0.0, (y0 + y1) * 0.5, 0.0), r0, r1, y1 - y0, axis_g="Y",
                     segs=segs, mat_idx=mi, cap_ends=(y1 >= 0.749))
    finalize_and_export("Prop_SlalomCone", bm, [m_base, m_org, m_ref],
                        os.path.join(PROPS_DIR, "prop_slalom_cone.glb"))


# ---------------------------------------------------------------------------
# Helper: VN QCVN Red-White Striped Steel Pole + Footing
# ---------------------------------------------------------------------------
def add_qcvn_striped_pole(bm, height: float, m_white: int, m_red: int, m_conc: int, r: float = 0.042):
    # Concrete ground footing collar flush at Y = 0.0
    bm_add_cyl_g(bm, (0.0, 0.06, 0.0), 0.16, 0.13, 0.12, axis_g="Y", segs=12, mat_idx=m_conc)
    # Alternating red-white VN highway QCVN striped bands every 0.30m
    y = 0.12
    idx = 0
    while y < height:
        y_next = min(height, y + 0.30)
        bm_add_cyl_g(bm, (0.0, (y + y_next) * 0.5, 0.0), r, r, y_next - y, axis_g="Y",
                     segs=12, mat_idx=m_red if (idx % 2 == 0) else m_white, cap_ends=(y_next >= height - 1e-4))
        y = y_next
        idx += 1


# ---------------------------------------------------------------------------
# 2. QCVN 41:2019 Steep Descent 10% + 40 km/h Speed Limit Sign (height 2.60m)
# ---------------------------------------------------------------------------
def build_qcvn_steep():
    clear_scene_safely()
    m_white = make_mat("mat_pole_white", (0.92, 0.93, 0.94, 1.0), 0.15, 0.45)
    m_red = make_mat("mat_pole_red", (0.82, 0.12, 0.12, 1.0), 0.15, 0.45)
    m_steel = make_mat("mat_sign_back", (0.62, 0.65, 0.68, 1.0), 0.65, 0.42)
    m_face = make_mat("mat_qcvn_steep_face", (1.0, 1.0, 1.0, 1.0), 0.08, 0.30,
                      image_path=os.path.join(CACHE_DIR, "qcvn_steep.png"),
                      emission_strength=0.14)
    bm = bmesh.new()
    add_qcvn_striped_pole(bm, 2.52, m_white=0, m_red=1, m_conc=2)

    # Top W.219 Warning Triangle (Y = 1.94..2.60, facing -Z!)
    z_f = -0.056
    z_b = -0.042
    tri_pts = [(-0.39, 1.96, z_f), (0.39, 1.96, z_f), (0.0, 2.60, z_f)]
    tri_uvs = [(484.0 / 512.0, 1.0 - 240.0 / 512.0),
               (28.0 / 512.0, 1.0 - 240.0 / 512.0),
               (256.0 / 512.0, 1.0 - 16.0 / 512.0)]
    # Front face (facing -Z: right-hand CCW looking from -Z toward +Z -> BL, top, BR -> wait: verify normal!)
    # In Godot: (0.39 - -0.39, 0, 0) x (0 - -0.39, 0.64, 0) = (+X) x (+Y) = +Z! So to face -Z, reverse order!
    bm_add_poly_g(bm, [tri_pts[1], tri_pts[0], tri_pts[2]],
                  uvs=[tri_uvs[1], tri_uvs[0], tri_uvs[2]], mat_idx=3)
    # Galvanized steel backing plate
    tri_back = [(-0.39, 1.96, z_b), (0.39, 1.96, z_b), (0.0, 2.60, z_b)]
    bm_add_poly_g(bm, tri_back, mat_idx=2)
    for i in range(3):
        inext = (i + 1) % 3
        bm_add_poly_g(bm, [tri_pts[i], tri_pts[inext], tri_back[inext], tri_back[i]], mat_idx=2)

    # Lower R.127 Circular Speed Limit 40 plate (center Y = 1.62, radius = 0.27m, facing -Z!)
    n_c = 20
    cy = 1.62
    rc = 0.27
    front_ring, back_ring, c_uvs = [], [], []
    # Texture bottom circle centered at (256, 386), radius 120px in 512x512
    for i in range(n_c):
        a = 2.0 * math.pi * i / n_c
        # Traverse clockwise in XY so front normal faces -Z!
        gx = math.cos(-a) * rc
        gy = cy + math.sin(-a) * rc
        front_ring.append((gx, gy, z_f))
        back_ring.append((gx, gy, z_b))
        u = (256.0 - math.cos(-a) * 120.0) / 512.0  # facing -Z: +X is screen-left -> U goes right-to-left!
        v = 1.0 - (386.0 - math.sin(-a) * 120.0) / 512.0
        c_uvs.append((u, v))
    bm_add_poly_g(bm, front_ring, uvs=c_uvs, mat_idx=3)
    bm_add_poly_g(bm, list(reversed(back_ring)), mat_idx=2)
    for i in range(n_c):
        inext = (i + 1) % n_c
        bm_add_poly_g(bm, [front_ring[i], back_ring[i], back_ring[inext], front_ring[inext]], mat_idx=2)

    finalize_and_export("Prop_QCVN_Sign_Steep", bm, [m_white, m_red, m_steel, m_face],
                        os.path.join(PROPS_DIR, "prop_qcvn_sign_steep.glb"), smooth=False, recalc_normals=False)


# ---------------------------------------------------------------------------
# 3. QCVN 41:2019 Hairpin Curve Warning + Red-White Chevron Board (height 2.45m)
# ---------------------------------------------------------------------------
def build_qcvn_curve():
    clear_scene_safely()
    m_white = make_mat("mat_pole_white", (0.92, 0.93, 0.94, 1.0), 0.15, 0.45)
    m_red = make_mat("mat_pole_red", (0.82, 0.12, 0.12, 1.0), 0.15, 0.45)
    m_steel = make_mat("mat_sign_back", (0.62, 0.65, 0.68, 1.0), 0.65, 0.42)
    m_face = make_mat("mat_qcvn_curve_face", (1.0, 1.0, 1.0, 1.0), 0.08, 0.30,
                      image_path=os.path.join(CACHE_DIR, "qcvn_curve.png"),
                      emission_strength=0.16)
    bm = bmesh.new()
    add_qcvn_striped_pole(bm, 2.38, m_white=0, m_red=1, m_conc=2)

    z_f, z_b = -0.056, -0.042
    # Upper W.201 Sharp Curve Triangle (Y = 1.82..2.45)
    tri_pts = [(-0.39, 1.82, z_f), (0.39, 1.82, z_f), (0.0, 2.45, z_f)]
    tri_uvs = [(484.0 / 512.0, 1.0 - 240.0 / 512.0),
               (28.0 / 512.0, 1.0 - 240.0 / 512.0),
               (256.0 / 512.0, 1.0 - 16.0 / 512.0)]
    bm_add_poly_g(bm, [tri_pts[1], tri_pts[0], tri_pts[2]],
                  uvs=[tri_uvs[1], tri_uvs[0], tri_uvs[2]], mat_idx=3)
    tri_back = [(-0.39, 1.82, z_b), (0.39, 1.82, z_b), (0.0, 2.45, z_b)]
    bm_add_poly_g(bm, tri_back, mat_idx=2)
    for i in range(3):
        inext = (i + 1) % 3
        bm_add_poly_g(bm, [tri_pts[i], tri_pts[inext], tri_back[inext], tri_back[i]], mat_idx=2)

    # Lower High-Contrast Red-White Chevron Marker Board (1.16m W x 0.42m H, Y = 1.32..1.74)
    hw, y0, y1 = 0.58, 1.32, 1.74
    # Facing -Z: screen-left is +X, screen-right is -X
    qf = [(hw, y0, z_f), (-hw, y0, z_f), (-hw, y1, z_f), (hw, y1, z_f)]
    qb = [(hw, y0, z_b), (-hw, y0, z_b), (-hw, y1, z_b), (hw, y1, z_b)]
    bm_add_poly_g(bm, qf, uvs=[(0.0, 0.0), (1.0, 0.0), (1.0, 0.5), (0.0, 0.5)], mat_idx=3)
    bm_add_poly_g(bm, list(reversed(qb)), mat_idx=2)
    for i in range(4):
        inext = (i + 1) % 4
        bm_add_poly_g(bm, [qf[i], qb[i], qb[inext], qf[inext]], mat_idx=2)

    finalize_and_export("Prop_QCVN_Sign_Curve", bm, [m_white, m_red, m_steel, m_face],
                        os.path.join(PROPS_DIR, "prop_qcvn_sign_curve.glb"), smooth=False, recalc_normals=False)


# ---------------------------------------------------------------------------
# 4. Roadside Orange-Hooded Convex Hairpin Mirror (height 2.45m)
# ---------------------------------------------------------------------------
def build_convex_mirror():
    clear_scene_safely()
    m_white = make_mat("mat_pole_white", (0.92, 0.93, 0.94, 1.0), 0.15, 0.45)
    m_red = make_mat("mat_pole_red", (0.82, 0.12, 0.12, 1.0), 0.15, 0.45)
    m_steel = make_mat("mat_steel", (0.52, 0.55, 0.58, 1.0), 0.72, 0.40)
    m_orange = make_mat("mat_mirror_hood", (0.96, 0.34, 0.04, 1.0), 0.08, 0.36)
    m_glass = make_mat("mat_convex_glass", (0.86, 0.91, 0.94, 1.0), 0.98, 0.04)

    bm = bmesh.new()
    add_qcvn_striped_pole(bm, 2.15, m_white=0, m_red=1, m_conc=2, r=0.045)
    # Mounting swivel bracket
    bm_add_box_g(bm, (0.0, 2.05, -0.07), (0.12, 0.14, 0.14), mat_idx=2)

    # Orange circular mirror shell + weather hood centered at (0, 2.05, -0.15), radius 0.42m
    cy, cz = 2.05, -0.16
    bm_add_cyl_g(bm, (0.0, cy, cz + 0.04), 0.42, 0.40, 0.08, axis_g="Z", segs=24, mat_idx=3)
    # Upper rain/sun hood visor curving over top 180 deg of mirror
    n_hood = 16
    r_h = 0.425
    hood_back, hood_front = [], []
    for i in range(n_hood + 1):
        a = math.pi * (i / n_hood)  # 0 (+X) -> pi (-X) over top (+Y)
        x = math.cos(a) * r_h
        y = cy + math.sin(a) * r_h
        ext = 0.22 * math.sin(a) + 0.04
        hood_back.append(bm.verts.new(g2b(x, y, cz)))
        hood_front.append(bm.verts.new(g2b(x, y, cz - ext)))
    for i in range(n_hood):
        f = bm.faces.new((hood_back[i], hood_back[i + 1], hood_front[i + 1], hood_front[i]))
        f.material_index = 3

    # Domed spherical convex mirror glass cap protruding toward -Z!
    n_seg, n_ring = 20, 4
    r_m = 0.375
    bulge = 0.105
    rings = []
    for ri in range(1, n_ring + 1):
        t = ri / n_ring
        rr = r_m * t
        zz = cz - bulge * math.cos(t * math.pi * 0.5)
        ring = [bm.verts.new(g2b(math.cos(2.0 * math.pi * s / n_seg) * rr,
                                 cy + math.sin(2.0 * math.pi * s / n_seg) * rr, zz)) for s in range(n_seg)]
        rings.append(ring)
    tip = bm.verts.new(g2b(0.0, cy, cz - bulge))
    for s in range(n_seg):
        sn = (s + 1) % n_seg
        f = bm.faces.new((tip, rings[0][sn], rings[0][s]))
        f.material_index = 4
    for ri in range(n_ring - 1):
        r0, r1 = rings[ri], rings[ri + 1]
        for s in range(n_seg):
            sn = (s + 1) % n_seg
            f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
            f.material_index = 4

    finalize_and_export("Prop_ConvexMirror", bm, [m_white, m_red, m_steel, m_orange, m_glass],
                        os.path.join(PROPS_DIR, "prop_convex_mirror.glb"), smooth=True)


# ---------------------------------------------------------------------------
# 5. VN Highway Curved Street Lamp (8.50m tall, glowing LED luminaire)
# ---------------------------------------------------------------------------
def build_street_lamp():
    clear_scene_safely()
    m_galv = make_mat("mat_lamp_steel", (0.62, 0.66, 0.70, 1.0), 0.78, 0.34)
    m_dark = make_mat("mat_lamp_housing", (0.14, 0.16, 0.19, 1.0), 0.45, 0.45)
    m_led = make_mat("mat_lamp_led_emissive", (1.0, 0.95, 0.82, 1.0), 0.0, 0.15,
                     emission=(1.0, 0.93, 0.76, 1.0), emission_strength=3.5)

    bm = bmesh.new()
    # Ground anchor base flange flush at Y=0.0 + concrete plinth
    bm_add_box_g(bm, (0.0, 0.04, 0.0), (0.44, 0.08, 0.44), mat_idx=1, bevel_w=0.01)
    # Tapered 8.50m curved highway pole curving smoothly outward toward -Z (roadside overhang 1.95m!)
    path = [
        (0.0, 0.08, 0.0),
        (0.0, 3.00, 0.0),
        (0.0, 6.20, 0.0),
        (0.0, 7.35, -0.18),
        (0.0, 8.05, -0.68),
        (0.0, 8.40, -1.35),
        (0.0, 8.48, -1.95),
    ]
    radii = [0.115, 0.095, 0.072, 0.062, 0.052, 0.044, 0.038]
    bm_add_tube_g(bm, path, radii, segs=10, mat_idx=0, cap=True)

    # Sleek cobra-head LED streetlamp fixture head at tip (0, 8.48, -2.18)
    bm_add_box_g(bm, (0.0, 8.49, -2.18), (0.34, 0.10, 0.64), mat_idx=1, bevel_w=0.02)
    # Glowing emissive LED lens panel facing downward toward highway!
    bm_add_box_g(bm, (0.0, 8.435, -2.20), (0.26, 0.022, 0.50), mat_idx=2)

    finalize_and_export("Prop_StreetLamp", bm, [m_galv, m_dark, m_led],
                        os.path.join(PROPS_DIR, "prop_street_lamp.glb"), smooth=True)


# ---------------------------------------------------------------------------
# 6. Tropical VN Coconut Palm (~9.0m tall, alphaMode="MASK" + doubleSided=true!)
# ---------------------------------------------------------------------------
def build_palm_tree():
    clear_scene_safely()
    bark_src = os.path.join(CACHE_DIR, "palm_bark.jpg")
    if not os.path.isfile(bark_src):
        bark_src = os.path.join(PROPS_DIR, "prop_palm_tree_palm_bark.jpg")
    frond_src = os.path.join(PROPS_DIR, "prop_palm_tree_palm_frond.png")
    if not os.path.isfile(frond_src):
        frond_src = os.path.join(CACHE_DIR, "palm_frond.png")

    # Stage images under canonical filenames ('palm_bark.jpg', 'palm_frond.png') so glTF
    # image names match Godot's existing extracted sidecars (zero duplicate sidecar files!)
    tmp_dir = tempfile.mkdtemp(prefix="bsvn_palm_")
    try:
        bark_path = os.path.join(tmp_dir, "palm_bark.jpg")
        frond_path = os.path.join(tmp_dir, "palm_frond.png")
        shutil.copy2(bark_src, bark_path)
        shutil.copy2(frond_src, frond_path)

        m_bark = make_mat("mat_palm_bark", (1.0, 1.0, 1.0, 1.0), 0.0, 0.88,
                          image_path=bark_path, gltf_image_name="palm_bark.jpg")
        m_nut = make_mat("mat_coconut", (0.22, 0.34, 0.12, 1.0), 0.0, 0.68)
        m_frond = make_mat("mat_palm_frond", (1.0, 1.0, 1.0, 1.0), 0.0, 0.62,
                           image_path=frond_path, gltf_image_name="palm_frond.png",
                           use_alpha=True, double_sided=True)
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    bm = bmesh.new()
    # Naturally curving tropical coconut palm trunk from Y=0.0 up to crown Y=7.90 (fronds reach ~9.1m!)
    trunk_pts = []
    trunk_r = []
    n_seg = 10
    for i in range(n_seg + 1):
        t = i / n_seg
        y = t * 7.90
        # Graceful iconic coastal Vietnam palm lean curve
        x = math.sin(t * math.pi * 0.72) * 0.68
        z = (t * t) * 0.28
        r = 0.24 * (1.0 - 0.52 * (t ** 0.65)) + (0.06 if i == 0 else 0.0)
        trunk_pts.append((x, y, z))
        trunk_r.append(r)
    bm_add_tube_g(bm, trunk_pts, trunk_r, segs=8, mat_idx=0, cap=True)

    crown = Vector(trunk_pts[-1])
    # Cluster of 5 green coconuts nestled under the frond crown
    for ci in range(5):
        a = 2.0 * math.pi * ci / 5.0
        cx = crown.x + math.cos(a) * 0.20
        cz = crown.z + math.sin(a) * 0.20
        bm_add_cyl_g(bm, (cx, crown.y - 0.18, cz), 0.095, 0.085, 0.22, axis_g="Y", segs=8, mat_idx=1)

    # 14 Lush Arched V-Folded Coconut Palm Fronds arranged in 2 natural spiral tiers!
    uv_layer = bm.loops.layers.uv.verify()
    tiers = [
        # (count, pitch_start_deg, droop_deg, length, width, y_off, yaw_offset)
        (8, 22.0, 58.0, 2.85, 0.96, -0.05, 0.0),
        (6, 52.0, 42.0, 2.35, 0.84,  0.14, 0.52),
    ]
    for count, pitch0, droop, flen, fwid, y_off, yaw0 in tiers:
        for fi in range(count):
            yaw = yaw0 + 2.0 * math.pi * fi / count + (fi % 2) * 0.08
            dx, dz = math.cos(yaw), math.sin(yaw)
            rx, rz = -dz, dx  # lateral vector perpendicular to frond spine
            n_st = 5  # 5 stations along frond arc -> smooth droop curve!
            left_v, mid_v, right_v = [], [], []
            for st in range(n_st + 1):
                s = st / n_st
                # Parabolic arching spine rising out of crown then drooping gracefully
                ang = math.radians(pitch0 - droop * (s ** 1.25))
                dist = flen * s
                # Integrate approximate smooth arch
                horiz = dist * math.cos(math.radians(pitch0 * 0.7 - droop * 0.45 * s))
                vert = dist * math.sin(math.radians(pitch0)) - 0.52 * flen * (s ** 2.05) * math.sin(math.radians(droop))
                hw = fwid * 0.5 * (0.28 + 0.72 * math.sin(min(1.0, s * 1.05) * math.pi * 0.88))
                v_drop = 0.09 * hw  # crisp natural V-fold along leaflets!

                px = crown.x + dx * horiz
                py = crown.y + y_off + vert
                pz = crown.z + dz * horiz
                mid_v.append(bm.verts.new(g2b(px, py + 0.02, pz)))
                left_v.append(bm.verts.new(g2b(px - rx * hw, py - v_drop, pz - rz * hw)))
                right_v.append(bm.verts.new(g2b(px + rx * hw, py - v_drop, pz + rz * hw)))

            for st in range(n_st):
                v0 = st / n_st
                v1 = (st + 1) / n_st
                # Left leaflet blade strip (u 0.0 -> 0.5)
                f_l = bm.faces.new((left_v[st], mid_v[st], mid_v[st + 1], left_v[st + 1]))
                f_l.material_index = 2
                for lp, uv in zip(f_l.loops, ((0.0, v0), (0.5, v0), (0.5, v1), (0.0, v1))):
                    lp[uv_layer].uv = uv
                # Right leaflet blade strip (u 0.5 -> 1.0)
                f_r = bm.faces.new((mid_v[st], right_v[st], right_v[st + 1], mid_v[st + 1]))
                f_r.material_index = 2
                for lp, uv in zip(f_r.loops, ((0.5, v0), (1.0, v0), (1.0, v1), (0.5, v1))):
                    lp[uv_layer].uv = uv

    out_glb = os.path.join(PROPS_DIR, "prop_palm_tree.glb")
    finalize_and_export("Prop_PalmTree", bm, [m_bark, m_nut, m_frond], out_glb, smooth=True, recalc_normals=False)
    # CRITICAL: enforce alphaMode="MASK", alphaCutoff=0.22, doubleSided=true (NEVER BLEND!)
    # Lowered cutoff 0.45 -> 0.22 (BUG-V017-002) so distant palm crowns stay lush beyond 50-65m!
    patch_glb_foliage_mask(out_glb, ("mat_palm_frond",), alpha_cutoff=0.22)


# ---------------------------------------------------------------------------
# 7. VN Bus Station Bay Shelter Canopy (18m x 8m x 5.25m clear headroom!)
# ---------------------------------------------------------------------------
def build_terminal_canopy():
    clear_scene_safely()
    m_conc = make_mat("mat_canopy_concrete", (0.64, 0.65, 0.64, 1.0), 0.0, 0.88)
    m_steel = make_mat("mat_canopy_steel", (0.24, 0.28, 0.33, 1.0), 0.72, 0.36)
    m_teal = make_mat("mat_canopy_teal", (0.055, 0.36, 0.40, 1.0), 0.20, 0.32)
    m_orange = make_mat("mat_canopy_orange", (0.91, 0.36, 0.10, 1.0), 0.15, 0.30)
    m_roof = make_mat("mat_canopy_roof", (0.76, 0.79, 0.82, 1.0), 0.55, 0.42)
    m_led = make_mat("mat_canopy_led", (1.0, 0.98, 0.92, 1.0), 0.0, 0.20,
                     emission=(1.0, 0.96, 0.86, 1.0), emission_strength=2.2)

    bm = bmesh.new()
    # Footprint: Length 18.0m (Z: -9.0..+9.0), Width 8.0m (X: -4.0..+4.0)
    # Clear driving height underneath beams = 5.25m (3.58m bus drives cleanly under with 1.67m clearance!)
    col_zs = (-7.5, -2.5, 2.5, 7.5)
    for sx in (-3.65, 3.65):
        for cz in col_zs:
            # Concrete protective wheel-bumper plinth flush at Y=0.0..0.65
            bm_add_box_g(bm, (sx, 0.325, cz), (0.58, 0.65, 0.58), mat_idx=0, bevel_w=0.03)
            # Painted orange safety hazard collar near pedestal top
            bm_add_box_g(bm, (sx, 0.68, cz), (0.50, 0.08, 0.50), mat_idx=3)
            # Steel column rising cleanly from Y=0.72 to Y=5.32
            bm_add_box_g(bm, (sx, 3.02, cz), (0.28, 4.60, 0.28), mat_idx=1)
        # Longitudinal top steel I-beam girder at Y=5.42 (bottom at Y=5.27m -> >=5.25m clear!)
        bm_add_box_g(bm, (sx, 5.42, 0.0), (0.24, 0.30, 17.60), mat_idx=1)

    # Transverse roof truss rafters spanning full 8.0m width at Y=5.48 (bottom at Y=5.34m!)
    for cz in (-8.4, -5.0, -2.5, 0.0, 2.5, 5.0, 8.4):
        bm_add_box_g(bm, (0.0, 5.48, cz), (7.80, 0.26, 0.18), mat_idx=1)

    # Sloped corrugated aluminum roof deck (Y=5.78..6.12)
    bm_add_box_g(bm, (-2.0, 5.92, 0.0), (4.12, 0.12, 18.10), mat_idx=4)
    bm_add_box_g(bm, ( 2.0, 5.92, 0.0), (4.12, 0.12, 18.10), mat_idx=4)
    bm_add_box_g(bm, ( 0.0, 6.08, 0.0), (1.40, 0.18, 18.16), mat_idx=4)

    # Modern VN Bus Terminal Perimeter Valance Fascia (Deep Teal upper + Sunset Orange bottom trim strip!)
    # Left & Right 18m sides
    for sx in (-3.96, 3.96):
        bm_add_box_g(bm, (sx, 5.74, 0.0), (0.10, 0.64, 18.04), mat_idx=2)
        bm_add_box_g(bm, (sx, 5.36, 0.0), (0.12, 0.14, 18.08), mat_idx=3)
    # Front & Rear 8m entrance portals (bottom of fascia sits at Y=5.28m -> strictly >5.2m clearance!)
    for sz in (-8.98, 8.98):
        bm_add_box_g(bm, (0.0, 5.74, sz), (8.04, 0.64, 0.10), mat_idx=2)
        bm_add_box_g(bm, (0.0, 5.36, sz), (8.08, 0.14, 0.12), mat_idx=3)

    # 6 Bright Recessed Overhead Canopy LED Bay Light Fixtures (illuminating bus stop at night!)
    for lz in (-6.0, 0.0, 6.0):
        for lx in (-1.45, 1.45):
            bm_add_box_g(bm, (lx, 5.36, lz), (0.36, 0.05, 1.65), mat_idx=5)

    finalize_and_export("Prop_TerminalCanopy", bm, [m_conc, m_steel, m_teal, m_orange, m_roof, m_led],
                        os.path.join(PROPS_DIR, "prop_terminal_canopy.glb"), smooth=False)


def build_all_props():
    build_slalom_cone()
    build_qcvn_steep()
    build_qcvn_curve()
    build_convex_mirror()
    build_street_lamp()
    build_palm_tree()
    build_terminal_canopy()
    print("[PROPS] All 7 modular VN roadside props exported cleanly.")


if __name__ == "__main__":
    build_all_props()
