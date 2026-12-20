#!/usr/bin/env python3
"""Blender 5.3 Builder Script for Hero Sleeper Bus: vn_sleeper_40.glb (VietBus 120S).

Conforms strictly to docs/studio/TECH_CONTRACTS.md Section 4 & docs/studio/ART_BIBLE.md:
- Real-world metric scale: 12.18m L (Z[-6.09..+6.09]), 2.50m W (X[-1.25..+1.25]), 3.58m H (Y[0.0..3.58])
- Godot coordinates: Forward = -Z, Right = +X, Up = +Y, tires flush at Y = 0.0
- Dedicated `livery_body` material slot mapped 1:1 to 2048x2048 orthographic UV template (140 px/m)
- High-detail 1P Cockpit (Eye Base (-0.72, 2.28, -4.45)) with frosted translucent partition wall,
  flush-angled MirrorSurface_L & MirrorSurface_R in clear sightlines, tilted 900-deg SteeringWheel,
  elevated white-on-dark Speed/RPM gauges + pivoted needles + Dash_LCD_Surface + 8 color-coded 3D buttons.
- Exact 38 mesh sub-nodes & <= 12 materials, ~22k-32k triangles.
- NEVER calls bpy.ops.wm.read_factory_settings().
"""

import math
import os
import json
import struct
import tempfile
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

REPO_ROOT = r"C:\BusSimulatorVietNam"
OUT_GLB = os.path.join(REPO_ROOT, "assets", "models", "buses", "vn_sleeper_40.glb")
LIVERY_DEFAULT_PNG = os.path.join(REPO_ROOT, "assets", "textures", "liveries", "vn_sleeper_40_default.png")
DASH_GAUGES_PNG = os.path.join(REPO_ROOT, "tools", "blender", "_tex_cache", "dash_gauges.png")


def resolve_dash_gauges_png() -> str:
    """Return path to dash_gauges.png, extracting from existing GLB into temp if cache was cleaned."""
    if os.path.isfile(DASH_GAUGES_PNG):
        return DASH_GAUGES_PNG
    tmp_path = os.path.join(tempfile.gettempdir(), "bsvn_dash_gauges.png")
    if os.path.isfile(OUT_GLB):
        try:
            with open(OUT_GLB, "rb") as f:
                data = f.read()
            if data[:4] == b"glTF":
                jlen, _ = struct.unpack_from("<I4s", data, 12)
                gltf = json.loads(data[20:20 + jlen].decode("utf-8"))
                boff = 20 + jlen + 8
                for im in gltf.get("images", []):
                    if "dash_gauges" in im.get("name", "").lower() and "bufferView" in im:
                        bv = gltf["bufferViews"][im["bufferView"]]
                        off = boff + bv.get("byteOffset", 0)
                        with open(tmp_path, "wb") as out_f:
                            out_f.write(data[off:off + bv["byteLength"]])
                        return tmp_path
        except Exception as exc:
            print(f"[WARN] Could not extract dash_gauges.png from existing GLB: {exc}")
    if os.path.isfile(tmp_path):
        return tmp_path
    raise FileNotFoundError(f"dash_gauges.png not found at {DASH_GAUGES_PNG} or inside {OUT_GLB}")

os.makedirs(os.path.dirname(OUT_GLB), exist_ok=True)

LIVERY_SIZE = 2048.0
PX_PER_M = 140.0
BUS_L = 12.18
BUS_W = 2.50
BUS_H = 3.58
UV_ZONES = {
    "LEFT":  (172.0,   24.0, 172.0 + round(BUS_L * PX_PER_M),   24.0 + round(BUS_H * PX_PER_M)),
    "RIGHT": (172.0,  557.0, 172.0 + round(BUS_L * PX_PER_M),  557.0 + round(BUS_H * PX_PER_M)),
    "ROOF":  (172.0, 1090.0, 172.0 + round(BUS_L * PX_PER_M), 1090.0 + round(BUS_W * PX_PER_M)),
    "FRONT": (220.0, 1476.0, 220.0 + round(BUS_W * PX_PER_M), 1476.0 + round(BUS_H * PX_PER_M)),
    "REAR":  (680.0, 1476.0, 680.0 + round(BUS_W * PX_PER_M), 1476.0 + round(BUS_H * PX_PER_M)),
    "ACPOD": (1140.0, 1476.0, 1520.0, 1780.0),
}


def g2b(gx: float, gy: float, gz: float) -> Vector:
    return Vector((gx, -gz, gy))


def b2g(v: Vector) -> Vector:
    return Vector((v.x, v.z, -v.y))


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


def load_image_packed(filepath: str, colorspace: str = "sRGB"):
    img = bpy.data.images.load(filepath, check_existing=False)
    try:
        img.colorspace_settings.name = colorspace
    except Exception:
        pass
    try:
        img.pack()
    except Exception:
        pass
    return img


def make_materials() -> dict:
    """Create exactly 12 calibrated mobile PBR materials for vn_sleeper_40."""
    mats = {}

    def new_pbr(name, base_color=(0.5, 0.5, 0.5, 1.0), metallic=0.0, roughness=0.5,
                alpha=1.0, emission=None, emission_strength=0.0, use_vcol=False,
                image_path=None, double_sided=False):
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
        bsdf.inputs["Alpha"].default_value = alpha

        if image_path and os.path.isfile(image_path):
            tex = nt.nodes.new("ShaderNodeTexImage")
            tex.image = load_image_packed(image_path, "sRGB")
            nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
            if emission_strength > 0.0:
                nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
                bsdf.inputs["Emission Strength"].default_value = emission_strength
        elif use_vcol:
            attr = nt.nodes.new("ShaderNodeAttribute")
            attr.attribute_name = "Col"
            nt.links.new(attr.outputs["Color"], bsdf.inputs["Base Color"])
            if emission_strength > 0.0:
                nt.links.new(attr.outputs["Color"], bsdf.inputs["Emission Color"])
                bsdf.inputs["Emission Strength"].default_value = emission_strength
        elif emission is not None and emission_strength > 0.0:
            bsdf.inputs["Emission Color"].default_value = emission
            bsdf.inputs["Emission Strength"].default_value = emission_strength

        mat.use_backface_culling = not double_sided
        mats[name] = mat
        return mat

    # 1. Custom Livery Automotive Clearcoat Body Paint
    new_pbr("livery_body", base_color=(0.93, 0.94, 0.96, 1.0), metallic=0.22, roughness=0.22,
            image_path=LIVERY_DEFAULT_PNG, double_sided=True)
    # 2. Matte Dark Automotive Trim
    new_pbr("mat_trim_dark", base_color=(0.055, 0.062, 0.072, 1.0), metallic=0.06, roughness=0.78)
    # 3. Brushed Chrome & Alloy
    new_pbr("mat_chrome_alloy", base_color=(0.76, 0.79, 0.82, 1.0), metallic=0.88, roughness=0.22)
    # 4. Rubber Tires
    new_pbr("mat_rubber_tire", base_color=(0.035, 0.037, 0.040, 1.0), metallic=0.0, roughness=0.86)
    # 5. Crystal-clear 1P Windshield & Cab Glass (unobstructed daylight & night visibility!)
    new_pbr("glass_windshield", base_color=(0.76, 0.86, 0.90, 1.0), metallic=0.05, roughness=0.06,
            alpha=0.14, double_sided=True)
    # 6. Dark Privacy-Tinted Side Sleeper Cabin Glazing
    new_pbr("glass_tinted", base_color=(0.035, 0.068, 0.090, 1.0), metallic=0.14, roughness=0.07,
            alpha=0.76, double_sided=True)
    # 7. Interior Matte Charcoal Dashboard, Seat, Headliner, Steering Rim
    new_pbr("mat_interior_dash", base_color=(0.09, 0.10, 0.115, 1.0), metallic=0.0, roughness=0.72)
    # 8. Frosted Translucent Partition Glass (separates 1P cab from rear sleeper bay)
    new_pbr("mat_frosted_glass", base_color=(0.82, 0.88, 0.92, 1.0), metallic=0.02, roughness=0.58,
            alpha=0.72, double_sided=True)
    # 9. Crisp Instrument Cluster Gauge Face (double_sided=True + front-facing +Z normal!)
    new_pbr("mat_dash_gauges", base_color=(1.0, 1.0, 1.0, 1.0), metallic=0.0, roughness=0.30,
            image_path=resolve_dash_gauges_png(), emission_strength=0.65, double_sided=True)
    # 10. Live Mirror SubViewport Surface (strictly front-facing toward driver eye, double_sided=False)
    new_pbr("mat_mirror_surface", base_color=(0.72, 0.78, 0.82, 1.0), metallic=0.92, roughness=0.05,
            double_sided=False)
    # 11. Center Dash LCD Surface (1:1.4 portrait quad, double_sided=True + front-facing +Z normal)
    new_pbr("mat_dash_lcd", base_color=(0.04, 0.14, 0.18, 1.0), metallic=0.0, roughness=0.18,
            emission=(0.08, 0.42, 0.52, 1.0), emission_strength=0.85, double_sided=True)
    # 12. Vertex-Colored Emissive Lights, Needles & 8 Color-Coded Cockpit Buttons
    new_pbr("mat_emissive_parts", base_color=(1.0, 1.0, 1.0, 1.0), metallic=0.08, roughness=0.26,
            use_vcol=True, emission_strength=0.60)

    assert len(mats) <= 12, f"Material budget exceeded: {len(mats)}"
    return mats


def create_mesh_obj(name: str, bm: bmesh.types.BMesh, materials: list,
                    godot_origin=(0.0, 0.0, 0.0), godot_rot_deg=(0.0, 0.0, 0.0),
                    smooth: bool = True, recalc_normals: bool = True, parent=None) -> bpy.types.Object:
    if recalc_normals:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    mesh.polygons.foreach_set("use_smooth", [smooth] * len(mesh.polygons))
    mesh.update()

    for m in materials:
        mesh.materials.append(m)

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = g2b(*godot_origin)

    rx, ry, rz = [math.radians(a) for a in godot_rot_deg]
    obj.rotation_mode = "XYZ"
    obj.rotation_euler = Euler((rx, -rz, ry), "XYZ")
    if parent is not None:
        obj.parent = parent
    return obj


def project_livery_uvs(bm: bmesh.types.BMesh, livery_mat_idx: int = 0,
                       zone_overrides: dict = None) -> None:
    """Assign exact 1:1 orthographic UVs matching vn_sleeper_40_template.png to livery_body faces."""
    uv_layer = bm.loops.layers.uv.verify()
    zone_overrides = zone_overrides or {}
    bm.normal_update()

    for face in bm.faces:
        if face.material_index != livery_mat_idx:
            n = face.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            for loop in face.loops:
                co = loop.vert.co
                if ax >= ay and ax >= az:
                    loop[uv_layer].uv = (co.y * 0.5, co.z * 0.5)
                elif ay >= ax and ay >= az:
                    loop[uv_layer].uv = (co.x * 0.5, co.z * 0.5)
                else:
                    loop[uv_layer].uv = (co.x * 0.5, co.y * 0.5)
            continue

        if face in zone_overrides:
            zone = zone_overrides[face]
        else:
            gn = b2g(face.normal)
            fc = b2g(face.calc_center_median())
            ax, ay, az = abs(gn.x), abs(gn.y), abs(gn.z)
            if ay >= ax and ay >= az and fc.y > 3.16:
                zone = "ROOF"
            elif az >= ax and az >= ay:
                zone = "FRONT" if fc.z < 0.0 else "REAR"
            elif fc.x < 0.0:
                zone = "LEFT"
            else:
                zone = "RIGHT"

        x0, y0, x1, y1 = UV_ZONES[zone]
        for loop in face.loops:
            gp = b2g(loop.vert.co)
            if zone == "LEFT":
                px = x0 + (gp.z + BUS_L * 0.5) * PX_PER_M
                py = y1 - gp.y * PX_PER_M
            elif zone == "RIGHT":
                px = x0 + (BUS_L * 0.5 - gp.z) * PX_PER_M
                py = y1 - gp.y * PX_PER_M
            elif zone == "ROOF":
                px = x0 + (gp.z + BUS_L * 0.5) * PX_PER_M
                py = y0 + (BUS_W * 0.5 - gp.x) * PX_PER_M
            elif zone == "FRONT":
                px = x0 + (BUS_W * 0.5 - gp.x) * PX_PER_M
                py = y1 - gp.y * PX_PER_M
            elif zone == "REAR":
                px = x0 + (gp.x + BUS_W * 0.5) * PX_PER_M
                py = y1 - gp.y * PX_PER_M
            else:  # ACPOD
                u_loc = max(0.0, min(1.0, (gp.z + 1.55) / 3.60))
                v_loc = max(0.0, min(1.0, (gp.x + 0.88) / 1.76))
                px = x0 + u_loc * (x1 - x0)
                py = y0 + v_loc * (y1 - y0)

            px = max(x0 - 8.0, min(x1 + 8.0, px))
            py = max(y0 - 8.0, min(y1 + 8.0, py))
            loop[uv_layer].uv = (px / LIVERY_SIZE, 1.0 - py / LIVERY_SIZE)


def bm_add_box_g(bm: bmesh.types.BMesh, center_g, size_g, mat_idx: int = 0,
                 bevel_w: float = 0.0, bevel_segs: int = 2, vcol=None) -> list:
    sx, sy, sz = size_g
    mat_t = Matrix.Translation(g2b(*center_g)) @ Matrix.Diagonal((sx, sz, sy, 1.0))
    ret = bmesh.ops.create_cube(bm, size=1.0, matrix=mat_t)
    verts = ret["verts"]
    faces = list({f for v in verts for f in v.link_faces})
    edges = list({e for v in verts for e in v.link_edges})
    if bevel_w > 0.0:
        bev = bmesh.ops.bevel(bm, geom=edges, offset=bevel_w, segments=bevel_segs,
                              affect="EDGES", clamp_overlap=True)
        faces = list(set(faces) | set(bev.get("faces", [])))
    for f in faces:
        if f.is_valid:
            f.material_index = mat_idx
    if vcol is not None:
        col_layer = bm.loops.layers.color.verify()
        for f in faces:
            if f.is_valid:
                for lp in f.loops:
                    lp[col_layer] = vcol
    return faces


def bm_add_cyl_g(bm: bmesh.types.BMesh, center_g, radius1: float, radius2: float,
                 depth: float, axis_g: str = "Y", segs: int = 24, mat_idx: int = 0,
                 cap_ends: bool = True, vcol=None) -> list:
    if axis_g == "Y":
        rot = Matrix.Identity(4)
    elif axis_g == "X":
        rot = Matrix.Rotation(math.radians(90.0), 4, "Y")
    else:
        rot = Matrix.Rotation(math.radians(90.0), 4, "X")
    mat_t = Matrix.Translation(g2b(*center_g)) @ rot
    ret = bmesh.ops.create_cone(
        bm, cap_ends=cap_ends, cap_tris=False, segments=segs,
        radius1=radius1, radius2=radius2, depth=depth, matrix=mat_t
    )
    verts = ret["verts"]
    faces = list({f for v in verts for f in v.link_faces})
    for f in faces:
        f.material_index = mat_idx
    if vcol is not None:
        col_layer = bm.loops.layers.color.verify()
        for f in faces:
            for lp in f.loops:
                lp[col_layer] = vcol
    return faces


def bm_add_quad_g(bm: bmesh.types.BMesh, pts_g: list, mat_idx: int = 0,
                  uvs: list = None, vcol=None):
    verts = [bm.verts.new(g2b(*p)) for p in pts_g]
    face = bm.faces.new(verts)
    face.material_index = mat_idx
    if uvs is not None:
        uv_layer = bm.loops.layers.uv.verify()
        for lp, uv in zip(face.loops, uvs):
            lp[uv_layer].uv = uv
    if vcol is not None:
        col_layer = bm.loops.layers.color.verify()
        for lp in face.loops:
            lp[col_layer] = vcol
    return face


def bm_add_tube_path_g(bm: bmesh.types.BMesh, points_g: list, radius: float,
                       segs: int = 12, mat_idx: int = 0, cap: bool = True, vcol=None) -> list:
    pts_b = [g2b(*p) for p in points_g]
    rings = []
    for i, p in enumerate(pts_b):
        if i == 0:
            tan = (pts_b[1] - pts_b[0]).normalized()
        elif i == len(pts_b) - 1:
            tan = (pts_b[-1] - pts_b[-2]).normalized()
        else:
            tan = ((pts_b[i + 1] - pts_b[i]).normalized() + (pts_b[i] - pts_b[i - 1]).normalized()).normalized()
        up = Vector((0.0, 0.0, 1.0)) if abs(tan.z) < 0.92 else Vector((1.0, 0.0, 0.0))
        side = tan.cross(up).normalized()
        up2 = side.cross(tan).normalized()
        ring = []
        for s in range(segs):
            a = 2.0 * math.pi * s / segs
            v = bm.verts.new(p + (side * math.cos(a) + up2 * math.sin(a)) * radius)
            ring.append(v)
        rings.append(ring)

    faces = []
    col_layer = bm.loops.layers.color.verify() if vcol is not None else None
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
            f.material_index = mat_idx
            faces.append(f)
            if col_layer:
                for lp in f.loops:
                    lp[col_layer] = vcol
    if cap and len(rings) >= 2:
        f0 = bm.faces.new(list(reversed(rings[0])))
        f0.material_index = mat_idx
        f1 = bm.faces.new(rings[-1])
        f1.material_index = mat_idx
        faces.extend([f0, f1])
        if col_layer:
            for f in (f0, f1):
                for lp in f.loops:
                    lp[col_layer] = vcol
    return faces


def bm_add_sculpted_panel_strip_g(bm: bmesh.types.BMesh, profile_fn, samples: list,
                                  mat_idx: int = 0, closed: bool = False) -> list:
    rings = []
    for s in samples:
        pts = profile_fn(s)
        rings.append([bm.verts.new(g2b(*p)) for p in pts])
    faces = []
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        n = len(r0)
        limit = n if closed else n - 1
        for j in range(limit):
            jn = (j + 1) % n
            try:
                f = bm.faces.new((r0[j], r0[jn], r1[jn], r1[j]))
                f.material_index = mat_idx
                faces.append(f)
            except ValueError:
                pass
    return faces


# ---------------------------------------------------------------------------
# 1. Body_Chassis Builder (Sculpted 12.18m Vietnamese Sleeper Coach)
# ---------------------------------------------------------------------------
def build_body_chassis(mats: dict) -> bpy.types.Object:
    bm = bmesh.new()
    M_LIV = 0
    M_TRIM = 1
    M_CHROME = 2
    M_WIN_CLR = 3
    M_WIN_TINT = 4
    M_DASH = 5
    mat_list = [
        mats["livery_body"],
        mats["mat_trim_dark"],
        mats["mat_chrome_alloy"],
        mats["glass_windshield"],
        mats["glass_tinted"],
        mats["mat_interior_dash"],
    ]
    zone_overrides = {}

    # --- A. Sculpted Roof Shell (Z[-5.92..+6.05], crowned Y=3.32..3.42, rounded eaves) ---
    def roof_profile(z: float):
        w = 1.25
        y_eave = 3.06
        y_crown = 3.42
        if z < -5.20:
            t = max(0.0, min(1.0, (-5.20 - z) / 0.72))
            w = 1.25 - 0.10 * (t * t)
            y_crown = 3.42 - 0.13 * (t * t)
            y_eave = 3.06 - 0.04 * t
        elif z > 5.40:
            t = max(0.0, min(1.0, (z - 5.40) / 0.65))
            w = 1.25 - 0.07 * (t * t)
            y_crown = 3.42 - 0.10 * (t * t)
        return [
            (-w,        y_eave,          z),
            (-w * 0.99, y_eave + 0.15,   z),
            (-w * 0.93, y_crown - 0.09,  z),
            (-w * 0.78, y_crown - 0.02,  z),
            (-w * 0.46, y_crown,         z),
            (0.0,       y_crown + 0.015, z),
            (w * 0.46,  y_crown,         z),
            (w * 0.78,  y_crown - 0.02,  z),
            (w * 0.93,  y_crown - 0.09,  z),
            (w * 0.99,  y_eave + 0.15,   z),
            (w,         y_eave,          z),
        ]

    z_roof = [-5.90, -5.74, -5.52, -5.20, -4.40, -3.35, -1.80, 0.0, 1.80, 3.40, 4.80, 5.40, 5.75, 5.98, 6.05]
    roof_faces = bm_add_sculpted_panel_strip_g(bm, roof_profile, z_roof, mat_idx=M_LIV)
    # Explicitly map upper crown roof faces to ROOF zone (white + orange stripe!), side eaves to LEFT/RIGHT!
    for f in roof_faces:
        fc = b2g(f.calc_center_median())
        if abs(fc.x) < 1.16:
            zone_overrides[f] = "ROOF"
        else:
            zone_overrides[f] = "LEFT" if fc.x < 0 else "RIGHT"

    # Front rounded aerodynamic brow connecting windshield top to roof crown seamlessly
    def brow_profile(frac: float):
        y_mid = 3.04 + frac * 0.25
        z_mid = -5.88 - 0.08 * math.sin(frac * math.pi)
        w = 1.21 - 0.06 * frac
        pts = []
        for i in range(11):
            u = -1.0 + 2.0 * (i / 10.0)
            x = u * w
            z_bow = z_mid - 0.08 * (1.0 - u * u)
            pts.append((x, y_mid, z_bow))
        return pts

    brow_faces = bm_add_sculpted_panel_strip_g(bm, brow_profile, [0.0, 0.25, 0.55, 0.82, 1.0], mat_idx=M_LIV)
    for f in brow_faces:
        zone_overrides[f] = "FRONT"

    # --- B. Sculpted Aerodynamic Front Nose Fascia (Y=0.36..1.44, Z=-6.09..-5.55) ---
    def front_nose_profile(y: float):
        t = (y - 0.36) / (1.44 - 0.36)
        z_center = -6.09 + 0.045 * ((t - 0.35) ** 2) * 3.0
        if y < 0.46:
            z_center += (0.46 - y) * 0.35
        w = 1.245 if y > 0.48 else 1.215
        pts = []
        angles = [math.radians(a) for a in (-90, -76, -60, -44, -28, -14, 0, 14, 28, 44, 60, 76, 90)]
        for ang in angles:
            s = math.sin(ang)
            c = math.cos(ang)
            x = math.copysign(abs(s) ** 0.72, s) * w
            z = -5.58 - (abs(c) ** 0.65) * (-5.58 - z_center)
            pts.append((x, y, z))
        return pts

    y_nose = [0.36, 0.44, 0.56, 0.72, 0.90, 1.08, 1.26, 1.38, 1.44]
    nose_faces = bm_add_sculpted_panel_strip_g(bm, front_nose_profile, y_nose, mat_idx=M_LIV)
    for f in nose_faces:
        fc = b2g(f.calc_center_median())
        if fc.z < -5.80:
            zone_overrides[f] = "FRONT"
        else:
            zone_overrides[f] = "LEFT" if fc.x < 0 else "RIGHT"

    # Front bumper matte dark lower intake grille, chrome slats, nose V-bar & sculpted headlamp bezels
    bm_add_box_g(bm, (0.0, 0.54, -6.04), (1.48, 0.22, 0.08), mat_idx=M_TRIM, bevel_w=0.015)
    for gx in (-0.54, -0.27, 0.0, 0.27, 0.54):
        bm_add_box_g(bm, (gx, 0.54, -6.075), (0.024, 0.18, 0.025), mat_idx=M_CHROME)
    bm_add_box_g(bm, (0.0, 1.18, -6.05), (1.42, 0.032, 0.035), mat_idx=M_CHROME, bevel_w=0.008)
    for sx in (-1.0, 1.0):
        bm_add_box_g(bm, (sx * 0.92, 0.95, -5.99), (0.40, 0.19, 0.10), mat_idx=M_TRIM, bevel_w=0.02, bevel_segs=2)
        # Lower bumper LED fog light pocket
        bm_add_cyl_g(bm, (sx * 0.96, 0.54, -6.01), 0.055, 0.055, 0.05, axis_g="Z", segs=14, mat_idx=M_CHROME)

    # --- C. Sculpted Curved A-Pillars (positioned cleanly at X=+/-1.21 for unobstructed 1P mirrors!) ---
    for sx in (-1.0, 1.0):
        pf = bm_add_tube_path_g(
            bm,
            [(sx * 1.21, 1.42, -5.66), (sx * 1.21, 2.25, -5.72), (sx * 1.18, 3.08, -5.76)],
            radius=0.048, segs=12, mat_idx=M_LIV, cap=True
        )
        for f in pf:
            zone_overrides[f] = "FRONT"
        bm_add_tube_path_g(
            bm,
            [(sx * 1.16, 1.44, -5.70), (sx * 1.16, 2.25, -5.76), (sx * 1.14, 3.06, -5.80)],
            radius=0.020, segs=8, mat_idx=M_TRIM, cap=True
        )

    # --- D. Wide 1-Piece Curved Panoramic Front Windshield ---
    def windshield_profile(y: float):
        t = (y - 1.44) / (3.06 - 1.44)
        z_edge = -5.68 - 0.08 * t
        z_ctr = -6.02 + 0.14 * t
        pts = []
        for i in range(13):
            u = -1.0 + 2.0 * (i / 12.0)
            x = u * 1.17
            z = z_ctr + (z_edge - z_ctr) * (u * u)
            pts.append((x, y, z))
        return pts

    bm_add_sculpted_panel_strip_g(bm, windshield_profile, [1.44, 1.84, 2.25, 2.66, 3.06], mat_idx=M_WIN_CLR)
    bm_add_box_g(bm, (0.0, 1.45, -5.98), (2.28, 0.042, 0.065), mat_idx=M_TRIM)
    bm_add_box_g(bm, (0.0, 3.06, -5.86), (2.28, 0.052, 0.065), mat_idx=M_TRIM)

    # --- E. Sculpted Left & Right Side Flanks (TRUE Wheel Arch & Door Cutouts!) ---
    def add_side_panel(side_x: float, z0: float, z1: float, y0: float, y1: float,
                       mat_idx: int = M_LIV, inset: float = 0.0, thick: float = 0.08):
        sgn = 1.0 if side_x > 0 else -1.0
        x_out = side_x - sgn * inset
        cx = x_out - sgn * (thick * 0.5)
        fs = bm_add_box_g(bm, (cx, (y0 + y1) * 0.5, (z0 + z1) * 0.5),
                          (thick, y1 - y0, abs(z1 - z0)), mat_idx=mat_idx)
        if mat_idx == M_LIV:
            zname = "RIGHT" if sgn > 0 else "LEFT"
            for f in fs:
                zone_overrides[f] = zname

    def add_wheel_arch_section(side_x: float, wz: float):
        sgn = 1.0 if side_x > 0 else -1.0
        zname = "RIGHT" if sgn > 0 else "LEFT"
        r_arch = 0.62
        y_hub = 0.51
        z_min = wz - 0.78
        z_max = wz + 0.78
        y_top = 1.44
        n_arc = 16
        x_out = side_x
        x_tub = side_x - sgn * 0.68
        arc_outer, arc_inner, top_outer = [], [], []
        for i in range(n_arc + 1):
            ang = math.pi * (i / n_arc)
            az = wz + math.cos(ang) * r_arch
            ay = max(0.36, y_hub + math.sin(ang) * r_arch)
            tz = wz + math.cos(ang) * 0.78
            arc_outer.append(bm.verts.new(g2b(x_out, ay, az)))
            arc_inner.append(bm.verts.new(g2b(x_tub, ay, az)))
            top_outer.append(bm.verts.new(g2b(x_out, y_top, tz)))
        for i in range(n_arc):
            if sgn > 0:
                f_out = bm.faces.new((arc_outer[i], top_outer[i], top_outer[i + 1], arc_outer[i + 1]))
                f_lip = bm.faces.new((arc_outer[i], arc_outer[i + 1], arc_inner[i + 1], arc_inner[i]))
            else:
                f_out = bm.faces.new((arc_outer[i + 1], top_outer[i + 1], top_outer[i], arc_outer[i]))
                f_lip = bm.faces.new((arc_inner[i], arc_inner[i + 1], arc_outer[i + 1], arc_outer[i]))
            f_out.material_index = M_LIV
            f_lip.material_index = M_TRIM
            zone_overrides[f_out] = zname
        add_side_panel(side_x, wz + r_arch, z_max, 0.36, y_top, M_LIV, thick=0.08)
        add_side_panel(side_x, z_min, wz - r_arch, 0.36, y_top, M_LIV, thick=0.08)
        bm_add_box_g(bm, (x_tub, 0.85, wz), (0.06, 0.96, 1.32), mat_idx=M_TRIM)
        flare_pts = [(x_out + sgn * 0.015, max(0.38, y_hub + math.sin(math.pi * i / n_arc) * (r_arch + 0.01)),
                      wz + math.cos(math.pi * i / n_arc) * (r_arch + 0.01)) for i in range(n_arc + 1)]
        bm_add_tube_path_g(bm, flare_pts, radius=0.026, segs=8, mat_idx=M_TRIM, cap=True)
        bm_add_box_g(bm, (side_x - sgn * 0.24, 0.26, wz + 0.64), (0.44, 0.28, 0.025), mat_idx=M_TRIM)

    # LEFT SIDE FLANK (Driver side X = -1.25)
    add_side_panel(-1.25, -5.60, -4.13, 0.36, 1.44, M_LIV)
    add_wheel_arch_section(-1.25, -3.35)
    add_side_panel(-1.25, -2.57,  2.07, 0.36, 1.44, M_LIV)
    add_wheel_arch_section(-1.25,  2.85)
    add_side_panel(-1.25,  3.63,  5.96, 0.36, 1.44, M_LIV)
    add_side_panel(-1.25, -3.45,  5.96, 1.44, 1.80, M_LIV)
    # Driver clear side window (100% clear sightline to MirrorSurface_L!)
    bm_add_quad_g(bm, [
        (-1.23, 1.48, -5.58), (-1.23, 1.48, -3.48), (-1.23, 3.04, -3.48), (-1.23, 3.04, -5.66)
    ], mat_idx=M_WIN_CLR)
    add_side_panel(-1.25, -3.52, -3.36, 1.44, 3.08, M_LIV)
    add_side_panel(-1.25,  5.32,  5.96, 1.80, 3.08, M_LIV)
    bm_add_quad_g(bm, [
        (-1.23, 1.80, -3.36), (-1.23, 1.80, 5.32), (-1.23, 3.06, 5.32), (-1.23, 3.06, -3.36)
    ], mat_idx=M_WIN_TINT)
    for mz in (-1.65, 0.05, 1.75, 3.45):
        bm_add_box_g(bm, (-1.24, 2.43, mz), (0.04, 1.28, 0.075), mat_idx=M_TRIM)

    # RIGHT SIDE FLANK (Door / Curb side X = +1.25)
    add_side_panel(1.25, -5.62, -5.48, 0.36, 1.44, M_LIV)
    bm_add_quad_g(bm, [
        (1.23, 1.48, -5.48), (1.23, 1.48, -5.66), (1.23, 3.04, -5.68), (1.23, 3.04, -5.48)
    ], mat_idx=M_WIN_CLR)
    add_side_panel(1.25, -5.48, -4.42, 2.98, 3.08, M_LIV)
    add_side_panel(1.25, -4.42, -4.13, 0.36, 3.08, M_LIV)
    add_wheel_arch_section(1.25, -3.35)
    add_side_panel(1.25, -4.13, -2.57, 1.44, 1.80, M_LIV)
    add_side_panel(1.25, -2.57, -0.88, 0.36, 1.80, M_LIV)
    add_side_panel(1.25, -0.88,  0.08, 2.78, 3.08, M_LIV)
    add_side_panel(1.25,  0.08,  2.07, 0.36, 1.80, M_LIV)
    add_wheel_arch_section(1.25,  2.85)
    add_side_panel(1.25,  2.07,  3.63, 1.44, 1.80, M_LIV)
    add_side_panel(1.25,  3.63,  5.96, 0.36, 1.80, M_LIV)
    add_side_panel(1.25,  5.32,  5.96, 1.80, 3.08, M_LIV)
    bm_add_quad_g(bm, [
        (1.23, 1.80, -0.88), (1.23, 1.80, -4.18), (1.23, 3.06, -4.18), (1.23, 3.06, -0.88)
    ], mat_idx=M_WIN_TINT)
    bm_add_quad_g(bm, [
        (1.23, 1.80, 5.32), (1.23, 1.80, 0.08), (1.23, 3.06, 0.08), (1.23, 3.06, 5.32)
    ], mat_idx=M_WIN_TINT)
    for mz in (-2.55, 1.75, 3.45):
        bm_add_box_g(bm, (1.24, 2.43, mz), (0.04, 1.28, 0.075), mat_idx=M_TRIM)

    # Flush lower luggage bay recessed hatch latch trim & side rub rails
    for sx, bays in ((-1.0, ((-2.22, -0.94), (-0.90, 0.36), (0.40, 1.66))),
                     (1.0,  ((-2.22, -1.00), (0.18, 1.66)))):
        for zb0, zb1 in bays:
            zc = (zb0 + zb1) * 0.5
            bm_add_box_g(bm, (sx * 1.255, 0.56, zc), (0.02, 0.045, 0.14), mat_idx=M_CHROME)
        bm_add_box_g(bm, (sx * 1.252, 0.42, 0.20), (0.025, 0.04, 10.60), mat_idx=M_TRIM)
        # Sleek upper roof drip rail molding
        bm_add_box_g(bm, (sx * 1.245, 3.08, 0.15), (0.025, 0.032, 11.40), mat_idx=M_TRIM)

    # --- F. Sculpted Rear Tail Fascia (Z = +5.94..+6.09) ---
    def rear_profile(y: float):
        z_ctr = 6.09
        if y > 3.15:
            z_ctr = 6.09 - (y - 3.15) * 0.14
        elif y < 0.46:
            z_ctr = 6.09 - (0.46 - y) * 0.25
        w = 1.245 if y < 3.10 else 1.20
        pts = []
        angles = [math.radians(a) for a in (-90, -72, -50, -25, 0, 25, 50, 72, 90)]
        for ang in angles:
            s = math.sin(ang)
            c = math.cos(ang)
            x = math.copysign(abs(s) ** 0.78, s) * w
            z = 5.94 + (abs(c) ** 0.70) * (z_ctr - 5.94)
            pts.append((x, y, z))
        return pts

    rear_faces = bm_add_sculpted_panel_strip_g(bm, rear_profile, [0.36, 0.52, 0.85, 1.38, 2.05, 2.75, 3.18, 3.38], mat_idx=M_LIV)
    for f in rear_faces:
        fc = b2g(f.calc_center_median())
        if fc.z > 5.99:
            zone_overrides[f] = "REAR"
        else:
            zone_overrides[f] = "LEFT" if fc.x < 0 else "RIGHT"

    bm_add_box_g(bm, (0.0, 2.54, 6.05), (1.96, 0.76, 0.05), mat_idx=M_WIN_TINT, bevel_w=0.015)
    bm_add_box_g(bm, (0.0, 0.90, 6.05), (1.72, 0.44, 0.06), mat_idx=M_TRIM, bevel_w=0.01)
    for vy in (0.76, 0.84, 0.92, 1.00, 1.08):
        bm_add_box_g(bm, (0.0, vy, 6.082), (1.58, 0.018, 0.022), mat_idx=M_CHROME)
    for sx in (-1.0, 1.0):
        bm_add_box_g(bm, (sx * 1.02, 1.04, 6.03), (0.20, 0.84, 0.07), mat_idx=M_TRIM, bevel_w=0.015)
    bm_add_cyl_g(bm, (-0.72, 0.34, 5.96), 0.048, 0.048, 0.24, axis_g="Z", segs=16, mat_idx=M_CHROME)
    bm_add_cyl_g(bm, (-0.58, 0.34, 5.96), 0.048, 0.048, 0.24, axis_g="Z", segs=16, mat_idx=M_CHROME)

    # --- G. Aerodynamic Rooftop AC Pod (Y = 3.40..3.58 — EXACT total height 3.58m!) ---
    def ac_profile(z: float):
        t_f = max(0.0, min(1.0, (z - (-1.55)) / 0.55))
        t_r = max(0.0, min(1.0, (2.05 - z) / 0.55))
        env = min(t_f, t_r)
        h = 0.03 + 0.15 * math.sin(env * math.pi * 0.5)
        w = 0.72 + 0.16 * math.sin(env * math.pi * 0.5)
        y0 = 3.40
        y1 = min(3.58, y0 + h)
        return [
            (-w,        y0,            z),
            (-w * 0.92, y0 + h * 0.72, z),
            (-w * 0.62, y1,            z),
            (0.0,       y1,            z),
            (w * 0.62,  y1,            z),
            (w * 0.92,  y0 + h * 0.72, z),
            (w,         y0,            z),
        ]

    z_ac = [-1.55, -1.35, -1.00, -0.20, 0.60, 1.40, 1.75, 1.95, 2.05]
    ac_faces = bm_add_sculpted_panel_strip_g(bm, ac_profile, z_ac, mat_idx=M_LIV)
    for f in ac_faces:
        zone_overrides[f] = "ACPOD"
    for fz in (-0.55, 0.25, 1.05):
        bm_add_cyl_g(bm, (0.0, 3.568, fz), 0.28, 0.28, 0.022, axis_g="Y", segs=20, mat_idx=M_TRIM)

    # --- H. Chassis Floorpan, Axles & Cozy Dark Sleeper Cabin Interior (zero see-through sky!) ---
    bm_add_box_g(bm, (0.0, 0.42, 0.20), (2.28, 0.12, 11.40), mat_idx=M_TRIM)
    bm_add_cyl_g(bm, (0.0, 0.51, -3.35), 0.065, 0.065, 1.84, axis_g="X", segs=12, mat_idx=M_TRIM)
    bm_add_cyl_g(bm, (0.0, 0.51,  2.85), 0.085, 0.085, 1.62, axis_g="X", segs=12, mat_idx=M_TRIM)
    bm_add_cyl_g(bm, (0.0, 0.51,  2.85), 0.18,  0.18,  0.34, axis_g="Z", segs=14, mat_idx=M_TRIM)

    # Sleeper cabin deck floor, headliner ceiling, & rear bulkhead (Z = -3.45..+5.80)
    bm_add_box_g(bm, (0.0, 1.22, 1.18), (2.34, 0.08, 9.20), mat_idx=M_DASH)
    bm_add_box_g(bm, (0.0, 3.24, 1.18), (2.30, 0.06, 9.16), mat_idx=M_DASH)
    bm_add_box_g(bm, (0.0, 2.22, 5.76), (2.30, 2.02, 0.08), mat_idx=M_DASH)
    # 5 rows x 3 columns x 2 decks of contoured sleeper berths + curtain privacy dividers
    for row_i in range(5):
        rz = -2.45 + row_i * 1.68
        for col_x in (-0.82, 0.0, 0.82):
            for deck_y in (1.56, 2.42):
                bm_add_box_g(bm, (col_x, deck_y, rz), (0.56, 0.15, 1.38), mat_idx=M_DASH, bevel_w=0.02, bevel_segs=1)
                bm_add_box_g(bm, (col_x, deck_y + 0.19, rz + 0.52), (0.54, 0.36, 0.16), mat_idx=M_DASH, bevel_w=0.02, bevel_segs=1)
        for px in (-0.42, 0.42):
            bm_add_cyl_g(bm, (px, 2.22, rz - 0.58), 0.018, 0.018, 2.02, axis_g="Y", segs=8, mat_idx=M_CHROME)
        # Subtle window privacy curtains between berth bays (makes cabin look authentic & solid!)
        for sx in (-1.14, 1.14):
            bm_add_box_g(bm, (sx, 2.42, rz - 0.52), (0.06, 1.22, 0.28), mat_idx=M_TRIM)

    project_livery_uvs(bm, livery_mat_idx=M_LIV, zone_overrides=zone_overrides)
    return create_mesh_obj("Body_Chassis", bm, mat_list, smooth=True)


# ---------------------------------------------------------------------------
# 2. High-Detail 1P Cockpit_Interior Builder (Ergonomic Eye-Level Readability!)
# ---------------------------------------------------------------------------
def build_cockpit_interior(mats: dict) -> bpy.types.Object:
    bm = bmesh.new()
    M_DASH = 0
    M_TRIM = 1
    M_CHROME = 2
    M_FROST = 3
    M_GAUGE = 4
    mat_list = [
        mats["mat_interior_dash"],
        mats["mat_trim_dark"],
        mats["mat_chrome_alloy"],
        mats["mat_frosted_glass"],
        mats["mat_dash_gauges"],
    ]

    # --- A. Cab Floor & Right Passenger Entry Stepwell ---
    bm_add_box_g(bm, (-0.37, 1.16, -4.54), (1.62, 0.08, 2.18), mat_idx=M_DASH)
    for sy, sx_c in ((0.46, 0.96), (0.72, 0.78), (0.96, 0.60)):
        bm_add_box_g(bm, (sx_c, sy, -4.95), (0.34, 0.06, 1.02), mat_idx=M_TRIM, bevel_w=0.008)
        bm_add_box_g(bm, (sx_c + 0.15, sy + 0.032, -4.95), (0.035, 0.012, 0.98), mat_idx=M_CHROME)
    bm_add_tube_path_g(bm, [(0.36, 1.18, -4.42), (0.36, 2.02, -4.42), (0.36, 2.02, -5.25), (0.44, 1.18, -5.35)],
                       radius=0.018, segs=10, mat_idx=M_CHROME)

    # --- B. Sculpted Wrap-Around Matte-Charcoal Bus Dashboard ---
    # Front wrap shelf sitting just at windshield sill (Y=1.24..1.58, clear forward highway view!)
    bm_add_box_g(bm, (0.0, 1.41, -5.66), (2.28, 0.30, 0.56), mat_idx=M_DASH, bevel_w=0.045, bevel_segs=3)
    # Elevated ergonomic driver instrument binnacle pod right behind SteeringWheel (X=-0.72, width=0.62m)
    # Kept strictly behind Z = -5.42 so tilted 0.54m gauge face at Z = -5.32 is 100% proud & never clipped!
    bm_add_box_g(bm, (-0.72, 1.75, -5.58), (0.62, 0.31, 0.30), mat_idx=M_DASH, bevel_w=0.030, bevel_segs=3)
    # Anti-glare curved instrument hood visor overhanging above gauge face (Y = 1.915, above dials top Y=1.883)
    bm_add_box_g(bm, (-0.72, 1.920, -5.43), (0.62, 0.032, 0.30), mat_idx=M_TRIM, bevel_w=0.010, bevel_segs=2)

    # Elevated angled right-side center switch console (housing all 8 clickable 3D buttons cleanly!)
    # Positioned strictly behind Z = -5.29 so both button rows sit proudly in front toward Eye (-0.68, 2.20, -4.18)
    bm_add_box_g(bm, (-0.19, 1.66, -5.46), (0.46, 0.44, 0.30), mat_idx=M_DASH, bevel_w=0.028, bevel_segs=3)
    bm_add_box_g(bm, (-0.19, 1.71, -5.30), (0.42, 0.25, 0.04), mat_idx=M_TRIM, bevel_w=0.008, bevel_segs=2)
    # Left driver side bolster console & cupholder
    bm_add_box_g(bm, (-1.10, 1.48, -5.08), (0.18, 0.26, 0.92), mat_idx=M_DASH, bevel_w=0.025, bevel_segs=2)
    # Climate air vents along top dash
    for vx in (-0.98, -0.44, 0.20, 0.62):
        bm_add_box_g(bm, (vx, 1.565, -5.54), (0.14, 0.02, 0.06), mat_idx=M_TRIM)

    # --- C. Steering Column, Stalks & Pedals ---
    bm_add_tube_path_g(bm, [(-0.72, 1.72, -5.06), (-0.72, 1.50, -5.30), (-0.72, 1.18, -5.46)],
                       radius=0.048, segs=14, mat_idx=M_TRIM)
    bm_add_tube_path_g(bm, [(-0.75, 1.66, -5.12), (-0.96, 1.70, -5.10)], radius=0.010, segs=8, mat_idx=M_TRIM)
    bm_add_tube_path_g(bm, [(-0.69, 1.66, -5.12), (-0.48, 1.70, -5.10)], radius=0.010, segs=8, mat_idx=M_TRIM)
    bm_add_box_g(bm, (-0.64, 1.24, -5.32), (0.06, 0.16, 0.02), mat_idx=M_CHROME)
    bm_add_box_g(bm, (-0.78, 1.26, -5.30), (0.11, 0.09, 0.02), mat_idx=M_TRIM)

    # --- D. Driver Air-Ride Captain Seat (cleanly behind Eye Base (-0.72, 2.28, -4.45)!) ---
    bm_add_cyl_g(bm, (-0.72, 1.34, -4.34), 0.14, 0.12, 0.34, axis_g="Y", segs=16, mat_idx=M_TRIM)
    bm_add_box_g(bm, (-0.72, 1.56, -4.40), (0.52, 0.13, 0.50), mat_idx=M_DASH, bevel_w=0.04, bevel_segs=2)
    bm_add_box_g(bm, (-0.72, 1.94, -4.10), (0.50, 0.68, 0.13), mat_idx=M_DASH, bevel_w=0.04, bevel_segs=2)
    bm_add_box_g(bm, (-0.72, 2.38, -4.08), (0.30, 0.22, 0.11), mat_idx=M_DASH, bevel_w=0.035, bevel_segs=2)
    bm_add_box_g(bm, (-0.43, 1.74, -4.36), (0.07, 0.06, 0.36), mat_idx=M_TRIM, bevel_w=0.015, bevel_segs=2)
    bm_add_box_g(bm, (-1.01, 1.74, -4.36), (0.07, 0.06, 0.36), mat_idx=M_TRIM, bevel_w=0.015, bevel_segs=2)

    # --- E. Cab Headliner & Overhead Sun Visor (sealed cleanly to windshield header Z = -5.88!) ---
    bm_add_box_g(bm, (0.0, 3.19, -4.68), (2.30, 0.06, 2.48), mat_idx=M_DASH)
    bm_add_box_g(bm, (-0.68, 3.00, -5.62), (0.86, 0.14, 0.018), mat_idx=M_TRIM, bevel_w=0.005)
    bm_add_box_g(bm, (0.0, 3.10, -5.68), (0.66, 0.14, 0.16), mat_idx=M_TRIM, bevel_w=0.015)

    # --- F. Frosted Translucent Glass Partition Wall (Z = -3.45) ---
    z_part = -3.45
    bm_add_box_g(bm, (-0.59, 1.54, z_part), (1.22, 0.68, 0.045), mat_idx=M_DASH, bevel_w=0.008)
    bm_add_box_g(bm, (-0.59, 2.53, z_part), (1.16, 1.28, 0.016), mat_idx=M_FROST)
    bm_add_box_g(bm, (-0.59, 1.88, z_part), (1.22, 0.04, 0.055), mat_idx=M_CHROME)
    bm_add_box_g(bm, (-0.59, 3.19, z_part), (1.22, 0.05, 0.055), mat_idx=M_CHROME)
    bm_add_box_g(bm, (0.02,  2.21, z_part), (0.05, 2.02, 0.055), mat_idx=M_CHROME)
    bm_add_box_g(bm, (-1.18, 2.21, z_part), (0.05, 2.02, 0.055), mat_idx=M_CHROME)

    bm_add_box_g(bm, (0.94, 1.54, z_part), (0.52, 0.68, 0.045), mat_idx=M_DASH, bevel_w=0.008)
    bm_add_box_g(bm, (0.94, 2.53, z_part), (0.48, 1.28, 0.016), mat_idx=M_FROST)
    bm_add_box_g(bm, (0.68, 2.21, z_part), (0.05, 2.02, 0.055), mat_idx=M_CHROME)
    bm_add_box_g(bm, (1.18, 2.21, z_part), (0.05, 2.02, 0.055), mat_idx=M_CHROME)
    bm_add_box_g(bm, (0.35, 2.24, z_part + 0.025), (0.60, 1.92, 0.014), mat_idx=M_FROST)
    bm_add_box_g(bm, (0.35, 3.19, z_part), (0.66, 0.06, 0.06), mat_idx=M_CHROME)
    bm_add_cyl_g(bm, (0.12, 2.15, z_part - 0.02), 0.012, 0.012, 0.42, axis_g="Y", segs=10, mat_idx=M_CHROME)

    # Recalculate solid cockpit geometry normals FIRST so open gauge quad normal is NEVER flipped backward!
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Angled crisp Instrument Cluster Face mapped 1:1 to dash_gauges.png (0.54m W x 0.27m H = exact 2:1!)
    # Leaves full 0.10m clear gap between Speed (0..140) and RPM (0..30) dials for Dash_LCD_Surface!
    # Center (-0.72, 1.76, -5.32), tilted -24 deg around Godot X -> normal strictly (0, +0.407, +0.914) toward Driver Eye!
    tilt = math.radians(24.0)
    hw, hh = 0.27, 0.135
    cx, cy, cz = -0.72, 1.76, -5.32
    dy_h = hh * math.cos(tilt)
    dz_h = hh * math.sin(tilt)
    gauge_face = bm_add_quad_g(
        bm,
        [
            (cx - hw, cy - dy_h, cz + dz_h),
            (cx + hw, cy - dy_h, cz + dz_h),
            (cx + hw, cy + dy_h, cz - dz_h),
            (cx - hw, cy + dy_h, cz - dz_h),
        ],
        mat_idx=M_GAUGE,
        uvs=[(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)],
    )
    bm.normal_update()
    # Explicitly guarantee normal faces +Z toward driver eye (never culled in Forward Mobile Vulkan!)
    if b2g(gauge_face.normal).z < 0.0:
        gauge_face.normal_flip()

    uv_layer = bm.loops.layers.uv.verify()
    for f in bm.faces:
        if f.material_index != M_GAUGE:
            for lp in f.loops:
                co = lp.vert.co
                lp[uv_layer].uv = (co.x * 0.5, co.z * 0.5)

    return create_mesh_obj("Cockpit_Interior", bm, mat_list, smooth=True, recalc_normals=False)


# ---------------------------------------------------------------------------
# 3. Animated Sub-Nodes
# ---------------------------------------------------------------------------
def build_wheel(name: str, godot_origin, is_dual: bool, is_right: bool, mats: dict) -> bpy.types.Object:
    bm = bmesh.new()
    M_TIRE, M_RIM, M_DARK = 0, 1, 2
    mat_list = [mats["mat_rubber_tire"], mats["mat_chrome_alloy"], mats["mat_trim_dark"]]
    sgn = 1.0 if is_right else -1.0

    def add_single_tire(x_off: float, width: float):
        r_outer, r_shldr, r_rim = 0.51, 0.495, 0.285
        hw = width * 0.5
        profile = [
            (x_off - hw * 0.88, r_rim),
            (x_off - hw,        r_rim + 0.07),
            (x_off - hw * 0.98, r_shldr - 0.03),
            (x_off - hw * 0.86, r_shldr),
            (x_off - hw * 0.65, r_outer),
            (x_off + hw * 0.65, r_outer),
            (x_off + hw * 0.86, r_shldr),
            (x_off + hw * 0.98, r_shldr - 0.03),
            (x_off + hw,        r_rim + 0.07),
            (x_off + hw * 0.88, r_rim),
        ]
        n_rad = 32
        rings = []
        for s in range(n_rad):
            a = 2.0 * math.pi * s / n_rad
            ca, sa = math.cos(a), math.sin(a)
            rings.append([bm.verts.new(g2b(px, pr * sa, pr * ca)) for px, pr in profile])
        for s in range(n_rad):
            sn = (s + 1) % n_rad
            for j in range(len(profile) - 1):
                f = bm.faces.new((rings[s][j], rings[sn][j], rings[sn][j + 1], rings[s][j + 1]))
                f.material_index = M_TIRE
        bm_add_cyl_g(bm, (x_off, 0.0, 0.0), r_rim + 0.005, r_rim + 0.005, width * 0.84,
                     axis_g="X", segs=24, mat_idx=M_RIM)

    if is_dual:
        add_single_tire(-0.155, 0.265)
        add_single_tire(+0.155, 0.265)
        bm_add_cyl_g(bm, (sgn * 0.17, 0.0, 0.0), 0.22, 0.27, 0.14, axis_g="X", segs=20, mat_idx=M_RIM)
        bm_add_cyl_g(bm, (sgn * 0.22, 0.0, 0.0), 0.11, 0.095, 0.12, axis_g="X", segs=16, mat_idx=M_DARK)
        lug_x = sgn * 0.20
    else:
        add_single_tire(0.0, 0.30)
        bm_add_cyl_g(bm, (sgn * 0.06, 0.0, 0.0), 0.265, 0.22, 0.12, axis_g="X", segs=20, mat_idx=M_RIM)
        bm_add_cyl_g(bm, (sgn * 0.115, 0.0, 0.0), 0.095, 0.08, 0.06, axis_g="X", segs=16, mat_idx=M_RIM)
        lug_x = sgn * 0.11

    for li in range(10):
        a = 2.0 * math.pi * li / 10.0
        ly, lz = math.sin(a) * 0.155, math.cos(a) * 0.155
        bm_add_cyl_g(bm, (lug_x, ly, lz), 0.015, 0.015, 0.035, axis_g="X", segs=6, mat_idx=M_DARK)
        vy, vz = math.sin(a + 0.31) * 0.22, math.cos(a + 0.31) * 0.22
        bm_add_cyl_g(bm, (lug_x - sgn * 0.012, vy, vz), 0.026, 0.026, 0.025, axis_g="X", segs=8, mat_idx=M_DARK)

    return create_mesh_obj(name, bm, mat_list, godot_origin=godot_origin, smooth=True)


def build_steering_wheel(mats: dict) -> bpy.types.Object:
    """Ergonomic 4-spoke coach steering wheel at (-0.72, 1.72, -5.02), tilted -42 deg around Godot X."""
    bm = bmesh.new()
    M_GRIP, M_ALLOY, M_EMIS = 0, 1, 2
    mat_list = [mats["mat_interior_dash"], mats["mat_chrome_alloy"], mats["mat_emissive_parts"]]

    r_maj, r_min = 0.23, 0.022
    n_maj, n_min = 36, 12
    rings = []
    for i in range(n_maj):
        a = 2.0 * math.pi * i / n_maj
        ca, sa = math.cos(a), math.sin(a)
        ring = []
        for j in range(n_min):
            b = 2.0 * math.pi * j / n_min
            cb, sb = math.cos(b), math.sin(b)
            ring.append(bm.verts.new(g2b((r_maj + r_min * cb) * ca, (r_maj + r_min * cb) * sa, r_min * sb)))
        rings.append(ring)
    for i in range(n_maj):
        inext = (i + 1) % n_maj
        for j in range(n_min):
            jnext = (j + 1) % n_min
            f = bm.faces.new((rings[i][j], rings[inext][j], rings[inext][jnext], rings[i][jnext]))
            f.material_index = M_GRIP

    bm_add_box_g(bm, (0.0, r_maj, 0.008), (0.028, 0.048, 0.048), mat_idx=M_EMIS,
                 vcol=(0.94, 0.38, 0.12, 1.0))
    bm_add_cyl_g(bm, (0.0, 0.0, 0.015), 0.072, 0.064, 0.055, axis_g="Z", segs=18, mat_idx=M_GRIP)
    bm_add_box_g(bm, (0.0, 0.0, 0.044), (0.036, 0.036, 0.010), mat_idx=M_ALLOY)

    for ang_deg, rad in ((-18, 0.016), (-162, 0.016), (-62, 0.014), (-118, 0.014)):
        ang = math.radians(ang_deg)
        p0 = (math.cos(ang) * 0.055, math.sin(ang) * 0.055, 0.008)
        p1 = (math.cos(ang) * 0.220, math.sin(ang) * 0.220, 0.0)
        bm_add_tube_path_g(bm, [p0, p1], radius=rad, segs=8, mat_idx=M_ALLOY)

    return create_mesh_obj("SteeringWheel", bm, mat_list,
                           godot_origin=(-0.72, 1.72, -5.02),
                           godot_rot_deg=(-42.0, 0.0, 0.0), smooth=True)


def build_wiper(name: str, godot_origin, side_sign: float, mats: dict) -> bpy.types.Object:
    """Sleek parked pantograph wiper tucked cleanly along the bottom windshield curve (zero mid-glass clutter!)."""
    bm = bmesh.new()
    mat_list = [mats["mat_trim_dark"]]
    bm_add_cyl_g(bm, (0.0, 0.0, 0.0), 0.022, 0.022, 0.045, axis_g="Z", segs=10, mat_idx=0)
    # Tucked low along bottom windshield sill (only rises ~0.12m when parked, sweeps cleanly when rotated!)
    bm_add_tube_path_g(bm, [(0.0, 0.0, -0.015), (side_sign * 0.34, 0.08, 0.025), (side_sign * 0.56, 0.10, 0.085)],
                       radius=0.009, segs=8, mat_idx=0)
    bm_add_tube_path_g(bm, [(side_sign * 0.26, 0.08, 0.02), (side_sign * 0.84, 0.11, 0.14)],
                       radius=0.011, segs=6, mat_idx=0)
    return create_mesh_obj(name, bm, mat_list, godot_origin=godot_origin, smooth=False)


def build_door(name: str, godot_origin, width_z: float, height_y: float,
               clear_top: bool, mats: dict) -> bpy.types.Object:
    bm = bmesh.new()
    M_LIV, M_TRIM, M_GLASS, M_CHROME = 0, 1, 2, 3
    mat_list = [
        mats["livery_body"],
        mats["mat_trim_dark"],
        mats["glass_windshield"] if clear_top else mats["glass_tinted"],
        mats["mat_chrome_alloy"],
    ]
    hy = height_y * 0.5
    zc = width_z * 0.5
    y_split = -hy + height_y * 0.44
    lower_h = y_split - (-hy)
    bm_add_box_g(bm, (0.0, -hy + lower_h * 0.5, zc), (0.065, lower_h, width_z - 0.02),
                 mat_idx=M_LIV, bevel_w=0.008)
    upper_h = hy - y_split
    bm_add_box_g(bm, (0.0, hy - 0.035, zc), (0.06, 0.07, width_z - 0.02), mat_idx=M_TRIM)
    bm_add_box_g(bm, (0.0, y_split + upper_h * 0.5, 0.035), (0.06, upper_h, 0.06), mat_idx=M_TRIM)
    bm_add_box_g(bm, (0.0, y_split + upper_h * 0.5, width_z - 0.035), (0.06, upper_h, 0.06), mat_idx=M_TRIM)
    bm_add_box_g(bm, (0.0, y_split + upper_h * 0.5, zc), (0.016, upper_h - 0.07, width_z - 0.12), mat_idx=M_GLASS)
    bm_add_cyl_g(bm, (-0.035, y_split + 0.16, zc), 0.012, 0.012, width_z - 0.18, axis_g="Z", segs=8, mat_idx=M_CHROME)
    bm_add_box_g(bm, (0.038, y_split - 0.12, width_z - 0.14), (0.02, 0.12, 0.035), mat_idx=M_CHROME)

    uv_layer = bm.loops.layers.uv.verify()
    rx0, ry0, rx1, ry1 = UV_ZONES["RIGHT"]
    ox, oy, oz = godot_origin
    for f in bm.faces:
        if f.material_index == M_LIV:
            for lp in f.loops:
                gp = b2g(lp.vert.co)
                wz = oz + gp.z
                wy = oy + gp.y
                px = max(rx0 - 8.0, min(rx1 + 8.0, rx0 + (BUS_L * 0.5 - wz) * PX_PER_M))
                py = max(ry0 - 8.0, min(ry1 + 8.0, ry1 - wy * PX_PER_M))
                lp[uv_layer].uv = (px / LIVERY_SIZE, 1.0 - py / LIVERY_SIZE)
        else:
            for lp in f.loops:
                co = lp.vert.co
                lp[uv_layer].uv = (co.y, co.z)

    return create_mesh_obj(name, bm, mat_list, godot_origin=godot_origin, smooth=True)


def build_mirrors(mats: dict) -> tuple:
    """Swan-neck VN coach mirrors with HOUSING & GLASS strictly front-facing toward Eye (-0.68, 2.20, -4.18)!"""
    eye = Vector((-0.68, 2.20, -4.18))

    def make_side(is_left: bool):
        sgn = -1.0 if is_left else 1.0
        m_name = "Mirror_L" if is_left else "Mirror_R"
        s_name = "MirrorSurface_L" if is_left else "MirrorSurface_R"

        mount_g = (sgn * 1.21, 2.86, -5.70)
        # Left mirror at (-1.38, 2.22, -5.65) -> azimuth -25.4 deg (unobstructed left of left A-pillar)
        # Right mirror extended forward at (+1.30, 2.22, -6.28) -> azimuth +43.3 deg (100% visible in 16:9 & 19.5:9!)
        head_g = Vector((-1.38, 2.22, -5.65) if is_left else (1.30, 2.22, -6.28))

        # Compute exact orthonormal frame facing Driver Eye!
        to_eye = (eye - head_g).normalized()
        up_g = Vector((0.0, 1.0, 0.0))
        right_g = up_g.cross(to_eye).normalized()
        up_ortho = to_eye.cross(right_g).normalized()
        if up_ortho.y < 0.0:
            up_ortho = -up_ortho

        # Helper to build an oriented box aligned cleanly to (right_g, up_ortho, to_eye) around local_center
        def add_oriented_box(bm_t, center_loc_g: Vector, sx: float, sy: float, sz: float, mat_idx: int):
            hx, hy, hz = sx * 0.5, sy * 0.5, sz * 0.5
            corners = []
            for iz in (-1, 1):
                for iy in (-1, 1):
                    for ix in (-1, 1):
                        p = center_loc_g + right_g * (ix * hx) + up_ortho * (iy * hy) + to_eye * (iz * hz)
                        corners.append(bm_t.verts.new(g2b(p.x, p.y, p.z)))
            # 6 faces
            quads = [
                (0, 2, 3, 1), (4, 5, 7, 6),  # -z, +z
                (0, 1, 5, 4), (2, 6, 7, 3),  # -y, +y
                (0, 4, 6, 2), (1, 3, 7, 5),  # -x, +x
            ]
            fs = []
            for q in quads:
                f = bm_t.faces.new([corners[idx] for idx in q])
                f.material_index = mat_idx
                fs.append(f)
            return fs

        # Mirror arm + oriented flush housing mesh
        bm = bmesh.new()
        mat_list = [mats["mat_trim_dark"], mats["livery_body"]]
        mx, my, mz = mount_g
        loc_head = Vector((head_g.x - mx, head_g.y - my, head_g.z - mz))

        # Terminate top swan-neck arm on TOP of housing & lower stabilizer strut on BOTTOM of housing
        # (classic C-bracket coach mirror mount -> ZERO rod EVER crosses in front of MirrorSurface_L/R!)
        back_top = loc_head - to_eye * 0.055 + up_ortho * 0.22
        back_bot = loc_head - to_eye * 0.055 - up_ortho * 0.22
        arm_pts = [
            (0.0, 0.0, 0.0),
            (back_top.x * 0.48, 0.10, back_top.z * 0.48),
            (back_top.x * 0.92, 0.04, back_top.z * 0.94),
            (back_top.x, back_top.y, back_top.z),
        ]
        bm_add_tube_path_g(bm, arm_pts, radius=0.022, segs=10, mat_idx=0)
        bm_add_tube_path_g(bm, [(0.0, -0.82, 0.02),
                                (back_bot.x * 0.65 + sgn * 0.06, back_bot.y - 0.04, back_bot.z * 0.55),
                                (back_bot.x, back_bot.y, back_bot.z)],
                           radius=0.014, segs=8, mat_idx=0)
        # Main recessed mirror housing frame strictly aligned to MirrorSurface plane!
        add_oriented_box(bm, loc_head - to_eye * 0.040, 0.22, 0.44, 0.075, mat_idx=0)
        # Outer painted aerodynamic mirror shell cap (with valid UVs so glTF shares single livery_body mat!)
        cap_fs = add_oriented_box(bm, loc_head - to_eye * 0.082, 0.19, 0.40, 0.022, mat_idx=1)
        uv_m = bm.loops.layers.uv.verify()
        # Map mirror cap UVs cleanly into top teal-white stripe region of FRONT zone
        fx0, fy0, fx1, fy1 = UV_ZONES["FRONT"]
        u_c = (fx0 + 0.5 * (fx1 - fx0)) / LIVERY_SIZE
        v_c = 1.0 - (fy0 + 40.0) / LIVERY_SIZE
        for f in bm.faces:
            for lp in f.loops:
                lp[uv_m].uv = (u_c, v_c)

        mirror_obj = create_mesh_obj(m_name, bm, mat_list, godot_origin=mount_g, smooth=False)

        # Separate flat 0..1 UV MirrorSurface_L/R quad recessed cleanly 2mm in front of dark bezel!
        # Built with recalc_normals=False and explicit dot(normal, to_eye) > 0 check so NEVER backface-culled!
        bm_s = bmesh.new()
        surf_g = head_g + to_eye * 0.002
        hw, hh = 0.092, 0.195
        p_bl = -right_g * hw - up_ortho * hh
        p_br = +right_g * hw - up_ortho * hh
        p_tr = +right_g * hw + up_ortho * hh
        p_tl = -right_g * hw + up_ortho * hh
        f_surf = bm_add_quad_g(
            bm_s,
            [(p_bl.x, p_bl.y, p_bl.z), (p_br.x, p_br.y, p_br.z),
             (p_tr.x, p_tr.y, p_tr.z), (p_tl.x, p_tl.y, p_tl.z)],
            mat_idx=0,
            uvs=[(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)],
        )
        bm_s.normal_update()
        if b2g(f_surf.normal).dot(to_eye) < 0.0:
            f_surf.normal_flip()
        surf_obj = create_mesh_obj(s_name, bm_s, [mats["mat_mirror_surface"]],
                                   godot_origin=(surf_g.x, surf_g.y, surf_g.z),
                                   smooth=False, recalc_normals=False)
        return mirror_obj, surf_obj

    return make_side(True), make_side(False)


def build_cockpit_animated_parts(mats: dict) -> list:
    """Build solid 3D Needle_Speed/RPM, 1:1.4 Dash_LCD_Surface, hollow perimeter Dash_Backlight, GearLever & 8 Btn_*."""
    objs = []
    tilt_deg = -24.0
    tilt_rad = math.radians(24.0)
    # Tilted normal pointing from dial face (-0.72, 1.76, -5.32) toward Driver Eye (+Y, +Z)
    n_dial = Vector((0.0, math.sin(tilt_rad), math.cos(tilt_rad)))
    dial_ctr = Vector((-0.72, 1.76, -5.32))

    # 1. Solid 3D Tapered Prism Needles (0.004m thick -> immune to backface culling, 8mm IN FRONT of dial!)
    # Speedo center u=240/1024 -> dx=-0.1434m; Tacho center u=784/1024 -> dx=+0.1434m on 0.54m wide dial face!
    for nname, dx in (("Needle_Speed", -0.1434), ("Needle_RPM", +0.1434)):
        bm = bmesh.new()
        orange_col = (1.00, 0.28, 0.06, 1.0)
        # Closed 3D tapered safety-orange needle blade (thickness 0.004m along local Z)
        pts_front = [(-0.0050, -0.014,  0.002), (0.0050, -0.014,  0.002),
                     ( 0.0016,  0.088,  0.002), (-0.0016,  0.088,  0.002)]
        pts_back  = [(-0.0050, -0.014, -0.002), (0.0050, -0.014, -0.002),
                     ( 0.0016,  0.088, -0.002), (-0.0016,  0.088, -0.002)]
        vf = [bm.verts.new(g2b(*p)) for p in pts_front]
        vb = [bm.verts.new(g2b(*p)) for p in pts_back]
        col_layer = bm.loops.layers.color.verify()
        needle_faces = [
            bm.faces.new(vf),
            bm.faces.new(list(reversed(vb))),
        ]
        for i in range(4):
            inext = (i + 1) % 4
            needle_faces.append(bm.faces.new((vf[i], vb[i], vb[inext], vf[inext])))
        for f in needle_faces:
            f.material_index = 0
            for lp in f.loops:
                lp[col_layer] = orange_col
        # Dark metallic center hub cap
        bm_add_cyl_g(bm, (0.0, 0.0, 0.001), 0.012, 0.011, 0.008, axis_g="Z", segs=14, mat_idx=1)
        pos = dial_ctr + Vector((dx, 0.0, 0.0)) + n_dial * 0.008
        objs.append(create_mesh_obj(
            nname, bm, [mats["mat_emissive_parts"], mats["mat_trim_dark"]],
            godot_origin=(pos.x, pos.y, pos.z), godot_rot_deg=(tilt_deg, 0.0, 0.0), smooth=False
        ))

    # 2. Flat 1:1.4 Portrait UV-Mapped Dash_LCD_Surface (0.10m W x 0.14m H), +3mm in front of dial face!
    # Strictly front-facing +Z toward Driver Eye (recalc_normals=False + explicit normal check + double_sided=True)
    bm_lcd = bmesh.new()
    lw, lh = 0.050, 0.070
    f_lcd = bm_add_quad_g(
        bm_lcd,
        [(-lw, -lh, 0.0), (lw, -lh, 0.0), (lw, lh, 0.0), (-lw, lh, 0.0)],
        mat_idx=0, uvs=[(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    )
    bm_lcd.normal_update()
    if b2g(f_lcd.normal).z < 0.0:
        f_lcd.normal_flip()
    lcd_pos = dial_ctr + n_dial * 0.003
    objs.append(create_mesh_obj(
        "Dash_LCD_Surface", bm_lcd, [mats["mat_dash_lcd"]],
        godot_origin=(lcd_pos.x, lcd_pos.y, lcd_pos.z),
        godot_rot_deg=(tilt_deg, 0.0, 0.0), smooth=False, recalc_normals=False
    ))

    # 3. Dash_Backlight: HOLLOW 4-Bar Perimeter Illuminated Trim Halo around outer dial frame!
    # Completely OPEN center so it NEVER covers or punches through Speed/RPM dials or LCD!
    bm_bl = bmesh.new()
    bl_col = (0.38, 0.84, 0.96, 1.0)
    fw, fh, bar, thick = 0.556, 0.286, 0.010, 0.006
    bm_add_box_g(bm_bl, (0.0,  fh * 0.5, 0.0), (fw, bar, thick), mat_idx=0, vcol=bl_col)          # Top trim
    bm_add_box_g(bm_bl, (0.0, -fh * 0.5, 0.0), (fw, bar, thick), mat_idx=0, vcol=bl_col)          # Bottom trim
    bm_add_box_g(bm_bl, (-fw * 0.5, 0.0, 0.0), (bar, fh - bar, thick), mat_idx=0, vcol=bl_col)    # Left trim
    bm_add_box_g(bm_bl, ( fw * 0.5, 0.0, 0.0), (bar, fh - bar, thick), mat_idx=0, vcol=bl_col)    # Right trim
    bl_pos = dial_ctr - n_dial * 0.004
    objs.append(create_mesh_obj(
        "Dash_Backlight", bm_bl, [mats["mat_emissive_parts"]],
        godot_origin=(bl_pos.x, bl_pos.y, bl_pos.z),
        godot_rot_deg=(tilt_deg, 0.0, 0.0), smooth=False
    ))

    # 4. GearLever pivoted at console boot on driver's right (-0.34, 1.24, -4.72)
    bm_gl = bmesh.new()
    bm_add_cyl_g(bm_gl, (0.0, 0.04, 0.0), 0.055, 0.028, 0.08, axis_g="Y", segs=12, mat_idx=0)
    bm_add_tube_path_g(bm_gl, [(0.0, 0.06, 0.0), (0.0, 0.28, -0.02)], radius=0.010, segs=10, mat_idx=1)
    bm_add_cyl_g(bm_gl, (0.0, 0.31, -0.022), 0.024, 0.028, 0.078, axis_g="Y", segs=14, mat_idx=0)
    bm_add_cyl_g(bm_gl, (0.0, 0.35, -0.022), 0.022, 0.018, 0.012, axis_g="Y", segs=14, mat_idx=1)
    objs.append(create_mesh_obj(
        "GearLever", bm_gl, [mats["mat_trim_dark"], mats["mat_chrome_alloy"]],
        godot_origin=(-0.34, 1.24, -4.72), smooth=True
    ))

    # 5. Eight Elevated, Clearly Separated, Vividly Color-Coded 3D Clickable Dashboard Switches!
    # Framed cleanly inside x in [500..940], y in [480..680] at 1280x720 from Eye (-0.68, 2.20, -4.18) pitch -6.5 FOV 74!
    buttons_spec = [
        # Top row (Y = 1.77, Z = -5.23 -> projects ~y=495 px at 1280x720)
        ("Btn_Headlights",   (-0.34, 1.77, -5.23), (0.12, 0.90, 0.56, 1.0), (0.054, 0.046, 0.030)),
        ("Btn_HighBeam",     (-0.24, 1.77, -5.23), (0.18, 0.60, 1.00, 1.0), (0.054, 0.046, 0.030)),
        ("Btn_Hazard",       (-0.14, 1.77, -5.23), (0.98, 0.16, 0.14, 1.0), (0.060, 0.050, 0.034)),
        ("Btn_Wiper",        (-0.04, 1.77, -5.23), (0.56, 0.94, 1.00, 1.0), (0.054, 0.046, 0.030)),
        # Bottom row (Y = 1.65, Z = -5.19 -> projects ~y=554 px at 1280x720)
        ("Btn_DoorFront",    (-0.34, 1.65, -5.19), (0.98, 0.54, 0.14, 1.0), (0.054, 0.046, 0.030)),
        ("Btn_DoorMid",      (-0.24, 1.65, -5.19), (0.98, 0.84, 0.22, 1.0), (0.054, 0.046, 0.030)),
        ("Btn_ParkingBrake", (-0.14, 1.65, -5.19), (0.94, 0.20, 0.24, 1.0), (0.058, 0.052, 0.044)),
        ("Btn_Retarder",     (-0.04, 1.65, -5.19), (0.74, 0.44, 0.98, 1.0), (0.054, 0.046, 0.030)),
    ]
    for bname, pos, col, sz in buttons_spec:
        bm_b = bmesh.new()
        bm_add_box_g(bm_b, (0.0, 0.0, -0.008), (sz[0] * 1.14, sz[1] * 1.14, sz[2] * 0.68),
                     mat_idx=1, bevel_w=0.004, bevel_segs=1)
        bm_add_box_g(bm_b, (0.0, 0.0, 0.008), (sz[0], sz[1], sz[2] * 0.74),
                     mat_idx=0, bevel_w=0.006, bevel_segs=2, vcol=col)
        objs.append(create_mesh_obj(
            bname, bm_b, [mats["mat_emissive_parts"], mats["mat_trim_dark"]],
            godot_origin=pos, godot_rot_deg=(-24.0, -20.0, 0.0), smooth=True
        ))

    return objs


def build_exterior_lights(mats: dict) -> list:
    lights_spec = [
        ("Light_Head_L",    (-0.92, 0.95, -6.045), (0.30, 0.13, 0.045), (1.00, 0.98, 0.90, 1.0)),
        ("Light_Head_R",    ( 0.92, 0.95, -6.045), (0.30, 0.13, 0.045), (1.00, 0.98, 0.90, 1.0)),
        ("Light_Turn_FL",   (-1.14, 0.97, -5.94),  (0.11, 0.12, 0.08),  (1.00, 0.58, 0.08, 1.0)),
        ("Light_Turn_FR",   ( 1.14, 0.97, -5.94),  (0.11, 0.12, 0.08),  (1.00, 0.58, 0.08, 1.0)),
        ("Light_Brake_L",   (-1.02, 1.24,  6.065), (0.14, 0.36, 0.04),  (0.98, 0.12, 0.10, 1.0)),
        ("Light_Brake_R",   ( 1.02, 1.24,  6.065), (0.14, 0.36, 0.04),  (0.98, 0.12, 0.10, 1.0)),
        ("Light_Turn_RL",   (-1.02, 0.93,  6.065), (0.14, 0.17, 0.04),  (1.00, 0.58, 0.08, 1.0)),
        ("Light_Turn_RR",   ( 1.02, 0.93,  6.065), (0.14, 0.17, 0.04),  (1.00, 0.58, 0.08, 1.0)),
        ("Light_Reverse_L", (-1.02, 0.72,  6.065), (0.14, 0.12, 0.04),  (0.95, 0.97, 1.00, 1.0)),
        ("Light_Reverse_R", ( 1.02, 0.72,  6.065), (0.14, 0.12, 0.04),  (0.95, 0.97, 1.00, 1.0)),
    ]
    objs = []
    for lname, pos, sz, col in lights_spec:
        bm = bmesh.new()
        bm_add_box_g(bm, (0.0, 0.0, 0.0), sz, mat_idx=0, bevel_w=0.010, bevel_segs=2, vcol=col)
        objs.append(create_mesh_obj(lname, bm, [mats["mat_emissive_parts"]], godot_origin=pos, smooth=True))
    return objs


def setup_preview_lighting_and_camera() -> None:
    world = bpy.context.scene.world
    if world is None:
        world = bpy.data.worlds.new("PreviewWorld")
        bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.48, 0.66, 0.82, 1.0)
        bg.inputs[1].default_value = 0.95

    sun_data = bpy.data.lights.new("PreviewSun", type="SUN")
    sun_data.energy = 3.2
    sun_data.color = (1.0, 0.96, 0.88)
    sun_obj = bpy.data.objects.new("PreviewSun", sun_data)
    bpy.context.collection.objects.link(sun_obj)
    sun_obj.rotation_euler = Euler((math.radians(48), math.radians(12), math.radians(-38)), "XYZ")

    fill_data = bpy.data.lights.new("PreviewCabFill", type="POINT")
    fill_data.energy = 45.0
    fill_data.shadow_soft_size = 0.6
    fill_obj = bpy.data.objects.new("PreviewCabFill", fill_data)
    bpy.context.collection.objects.link(fill_obj)
    fill_obj.location = g2b(-0.20, 2.55, -4.75)

    # Exact 1P Driver Eye Camera matching Godot COCKPIT_1P:
    # Eye (-0.68, 2.20, -4.18), resting pitch -6.5 deg, vertical FOV = 74 deg at 16:9 (1280x720)!
    scene = bpy.context.scene
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.resolution_percentage = 100
    cam_data = bpy.data.cameras.new("PreviewCam_1P")
    cam_data.sensor_fit = "VERTICAL"
    cam_data.lens_unit = "FOV"
    cam_data.angle = math.radians(74.0)
    cam_data.clip_start = 0.05
    cam_obj = bpy.data.objects.new("PreviewCam_1P", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    cam_obj.location = g2b(-0.68, 2.20, -4.18)
    # In Blender: X=90 deg looks horizontally toward +Y (Godot -Z); pitch -6.5 deg downward -> X=83.5 deg!
    cam_obj.rotation_euler = Euler((math.radians(83.5), 0.0, 0.0), "XYZ")
    scene.camera = cam_obj


def build_and_export() -> None:
    clear_scene_safely()
    mats = make_materials()

    build_body_chassis(mats)
    build_cockpit_interior(mats)

    build_wheel("Wheel_FL", (-1.06, 0.51, -3.35), is_dual=False, is_right=False, mats=mats)
    build_wheel("Wheel_FR", ( 1.06, 0.51, -3.35), is_dual=False, is_right=True,  mats=mats)
    build_wheel("Wheel_RL", (-1.00, 0.51,  2.85), is_dual=True,  is_right=False, mats=mats)
    build_wheel("Wheel_RR", ( 1.00, 0.51,  2.85), is_dual=True,  is_right=True,  mats=mats)

    build_steering_wheel(mats)
    build_wiper("Wiper_L", (-0.34, 1.45, -6.04), side_sign=-1.0, mats=mats)
    build_wiper("Wiper_R", ( 0.34, 1.45, -6.04), side_sign= 1.0, mats=mats)

    build_door("Door_Front", (1.23, 1.67, -5.45), width_z=1.02, height_y=2.58, clear_top=True,  mats=mats)
    build_door("Door_Mid",   (1.23, 1.56, -0.86), width_z=0.92, height_y=2.38, clear_top=False, mats=mats)

    build_mirrors(mats)
    build_cockpit_animated_parts(mats)
    build_exterior_lights(mats)

    bpy.ops.object.select_all(action="DESELECT")
    mesh_objs = [o for o in bpy.data.objects if o.type == "MESH"]
    total_tris = 0
    for o in mesh_objs:
        o.select_set(True)
        o.data.calc_loop_triangles()
        total_tris += len(o.data.loop_triangles)

    bpy.ops.export_scene.gltf(
        filepath=OUT_GLB,
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=False,
        export_texcoords=True,
        export_normals=True,
        export_attributes=True,
        export_materials="EXPORT",
        export_image_format="AUTO",
        export_lights=False,
        export_cameras=False,
    )

    setup_preview_lighting_and_camera()

    fsize = os.path.getsize(OUT_GLB)
    print(f"[BUS] Exported {OUT_GLB}")
    print(f"[BUS] Meshes={len(mesh_objs)} | Materials={len(mats)} | Triangles={total_tris} | Size={fsize/1024:.1f} KB")


if __name__ == "__main__":
    build_and_export()
