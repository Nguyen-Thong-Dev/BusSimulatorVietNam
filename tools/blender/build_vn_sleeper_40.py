#!/usr/bin/env python3
"""Blender 5.3 High-Craft Continuous Unibody Builder for Hero Sleeper Bus: vn_sleeper_40.glb (v0.1.5).

Conforms strictly to docs/studio/TECH_CONTRACTS.md (v0.1.5) & docs/studio/ART_BIBLE.md (Section 4 & 5):
- ZERO Box-Stacking (Founder Mandate): True continuous lofted automotive unibody (54 Z stations x 38 profile
  points) with compound-curved aerodynamic nose rake (~14 deg), crowned roof (R~0.28m), side tumblehome,
  true circular cut wheel arches (R=0.59m) with sculpted fender flare lips & deep wheel-well liners,
  flush curved panoramic glazing, integrated Bi-LED twin-projector headlights + DRL eyebrows, sculpted rear
  spoiler + vertical smoked LED taillights, aerodynamic roof AC fairing, and smooth curved swan-neck mirrors.
- BUSSID/Maleo-Grade 1P Cockpit: Continuous contoured wrap-around pebbled dashboard, dedicated swappable
  Dash_Trim_Inlay (mat_dash_trim: wood <-> carbon), sculpted 4-spoke leather SteeringWheel positioned for
  0% occlusion of Dash_LCD_Surface (0.100m x 0.140m, 1:1.4) and Speed/RPM dials at 0 deg neutral,
  animated Stalk_Left, Stalk_Right, Pedal_Gas, Pedal_Brake, 8 sculpted backlit ISO-icon rocker switches,
  4 circular louvered chrome AC vents, bolstered captain's seat, curved chrome stepwell grab rail,
  overhead courtesy console, and seamlessly fitted frosted sliding glass rear partition.
- All 38 v0.1.0 sub-nodes + 5 new v0.1.5 cockpit nodes + 9 frozen Socket_* Node3D markers (52 total nodes!).
- Base budget: 30,000 - 38,000 tris, <= 12 materials, < 5 MB; combined with active modules <= 44,500 tris.
- NEVER calls bpy.ops.wm.read_factory_settings().
"""

import math
import os
import tempfile
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

REPO_ROOT = r"C:\BusSimulatorVietNam"
OUT_GLB = os.path.join(REPO_ROOT, "assets", "models", "buses", "vn_sleeper_40.glb")
LIVERY_DEFAULT_PNG = os.path.join(REPO_ROOT, "assets", "textures", "liveries", "vn_sleeper_40_default.png")
INTERIOR_DIR = os.path.join(REPO_ROOT, "assets", "textures", "interior")
DASH_GRAIN_JPG = os.path.join(INTERIOR_DIR, "dash_grain_albedo.jpg")
DASH_WOOD_JPG = os.path.join(INTERIOR_DIR, "dash_trim_wood.jpg")
SWITCHES_PNG = os.path.join(INTERIOR_DIR, "cockpit_switches.png")
DASH_GAUGES_PNG = os.path.join(tempfile.gettempdir(), "bsvn_dash_gauges.png")

os.makedirs(os.path.dirname(OUT_GLB), exist_ok=True)

# Frozen Livery UV Atlas Constants (ART_BIBLE.md Section 4 — 140 px/m, 2048x2048)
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
    "REAR":  (680.0, 1476.0, 680 + round(BUS_W * PX_PER_M), 1476.0 + round(BUS_H * PX_PER_M)),
    "ACPOD": (1140.0, 1476.0, 1520.0, 1780.0),
}

# Frozen COCKPIT_1P Eye Reference
EYE_1P = Vector((-0.68, 2.20, -4.18))


# ---------------------------------------------------------------------------
# Coordinate Helpers (Godot <-> Blender)
# ---------------------------------------------------------------------------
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
    if not os.path.isfile(filepath):
        raise FileNotFoundError(f"Required texture missing: {filepath}")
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


# ---------------------------------------------------------------------------
# Parametric Continuous Coach Unibody Surface Functions
# ---------------------------------------------------------------------------
def side_half_width(y: float) -> float:
    """Smooth automotive tumblehome profile: slight rocker tuck -> full 1.250m waist -> tapered glasshouse."""
    if y <= 0.36:
        return 1.202
    elif y < 1.05:
        t = (y - 0.36) / (1.05 - 0.36)
        # Smooth ease-out bulge to 1.250m max coach body width
        return 1.202 + 0.048 * math.sin(t * math.pi * 0.5)
    elif y <= 3.08:
        t = (y - 1.05) / (3.08 - 1.05)
        # Subtle modern coach tumblehome inward taper (1.250m -> 1.206m at roof eave)
        return 1.250 - 0.044 * (t ** 1.35)
    else:
        return 1.206


def front_nose_z_at(u_norm: float, y: float) -> float:
    """Smooth compound-curved aerodynamic coach front fascia (~14 deg rake + plan bow + rounded corners).
    u_norm in [-1..+1] spans left corner (-1) to right corner (+1).
    """
    # Centerline vertical profile: nose protrudes to Z=-6.090 at bumper/waist (y~0.85),
    # tucks subtly underneath at y=0.36, and rakes smoothly backward ~14 deg up windshield to Z=-5.76 at y=3.12!
    if y < 0.72:
        t = max(0.0, (0.72 - y) / 0.36)
        z_ctr = -6.090 + 0.065 * (t * t)
    elif y <= 1.44:
        t = (y - 0.72) / 0.72
        z_ctr = -6.090 + 0.068 * (t ** 1.6)
    else:
        # Smooth ~13.8 deg raked panoramic windshield & upper brow
        t = min(1.0, (y - 1.44) / (3.32 - 1.44))
        z_ctr = -6.022 + 0.340 * (t ** 1.12)

    # Smooth aerodynamic horizontal bow: center bows ~0.16m forward ahead of rounded corner tangent Z=-5.62!
    z_corner = -5.58 - 0.14 * max(0.0, min(1.0, (y - 1.44) / 1.85))
    au = abs(u_norm)
    bow = (1.0 - (au ** 2.35))
    return z_corner + (z_ctr - z_corner) * bow


def u_from_nose_x(x: float, y: float) -> float:
    """Exact inverse of x = sign(u) * |sin(u*pi/2)|^0.74 * side_half_width(y) so headlamps sit flush on nose!"""
    w = side_half_width(y)
    r = min(0.999, abs(x) / max(w, 1e-4))
    s = r ** (1.0 / 0.74)
    u = math.asin(min(1.0, s)) / (math.pi * 0.5)
    return u if x >= 0.0 else -u


def nose_surface_z(x: float, y: float) -> float:
    """Return exact Godot Z coordinate on the continuous curved front nose shell at (x, y)."""
    return front_nose_z_at(u_from_nose_x(x, y), y)


def rear_tail_z_at(u_norm: float, y: float) -> float:
    """Sculpted smooth curved rear fascia with rounded vertical corner chamfers & slight upper tumblehome."""
    if y < 0.50:
        z_ctr = 6.090 - (0.50 - y) * 0.22
    elif y < 3.06:
        z_ctr = 6.090 - max(0.0, (y - 2.20) * 0.03)
    else:
        # Smooth transition into rear roof spoiler overhang
        t = min(1.0, (y - 3.06) / 0.34)
        z_ctr = 6.064 + 0.026 * math.sin(t * math.pi)
    z_corner = 5.88
    au = abs(u_norm)
    return z_corner + (z_ctr - z_corner) * (1.0 - (au ** 2.6))


# ---------------------------------------------------------------------------
# Exactly 12 Calibrated Mobile PBR Materials (Strictly <= 12 Budget!)
# ---------------------------------------------------------------------------
def make_materials() -> dict:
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
    new_pbr("livery_body", base_color=(0.94, 0.95, 0.97, 1.0), metallic=0.25, roughness=0.20,
            image_path=LIVERY_DEFAULT_PNG, double_sided=True)
    # 2. Calibrated Satin Automotive Charcoal Trim & Rubber (linear ~0.094 -> readable Day & Night, crushed < 5%!)
    new_pbr("mat_trim_dark", base_color=(0.088, 0.094, 0.104, 1.0), metallic=0.06, roughness=0.76)
    # 3. Polished Chrome & Satin Alloy (beltline trim, AC vent rings, grab rail, exhaust, spokes)
    new_pbr("mat_chrome_alloy", base_color=(0.86, 0.88, 0.91, 1.0), metallic=0.92, roughness=0.16)
    # 4. Crystal-Clear Panoramic Front Windshield & Driver Cab Glass
    new_pbr("glass_windshield", base_color=(0.76, 0.86, 0.90, 1.0), metallic=0.06, roughness=0.05,
            alpha=0.14, double_sided=True)
    # 5. Luxury Dark Privacy-Tinted Flush Side Glazing
    new_pbr("glass_tinted", base_color=(0.032, 0.064, 0.086, 1.0), metallic=0.15, roughness=0.06,
            alpha=0.76, double_sided=True)
    # 6. Frosted Translucent Sliding Rear Cab Partition
    new_pbr("mat_frosted_glass", base_color=(0.82, 0.88, 0.92, 1.0), metallic=0.02, roughness=0.56,
            alpha=0.72, double_sided=True)
    # 7. Pebbled Soft-Touch Charcoal Automotive Dashboard, Seat, Leather Wheel
    new_pbr("mat_interior_dash", base_color=(1.0, 1.0, 1.0, 1.0), metallic=0.0, roughness=0.74,
            image_path=DASH_GRAIN_JPG)
    # 8. Swappable Luxury Dash Trim Inlay (default burled walnut wood -> runtime swappable to carbon!)
    new_pbr("mat_dash_trim", base_color=(1.0, 1.0, 1.0, 1.0), metallic=0.06, roughness=0.24,
            image_path=DASH_WOOD_JPG)
    # 9. Crisp Instrument Cluster Gauge Face (doubleSided=True + front-facing +Z normal)
    new_pbr("mat_dash_gauges", base_color=(1.0, 1.0, 1.0, 1.0), metallic=0.0, roughness=0.28,
            image_path=DASH_GAUGES_PNG, emission_strength=0.65, double_sided=True)
    # 10. Backlit Automotive ISO Switch Faces (cockpit_switches.png 4x2 sheet)
    new_pbr("mat_cockpit_switches", base_color=(1.0, 1.0, 1.0, 1.0), metallic=0.04, roughness=0.36,
            image_path=SWITCHES_PNG, emission_strength=0.75)
    # 11. Live Mirror SubViewport Surface (strictly front-facing +Z toward driver eye, doubleSided=False)
    new_pbr("mat_mirror_surface", base_color=(0.74, 0.80, 0.84, 1.0), metallic=0.94, roughness=0.04,
            double_sided=False)
    # 12. Vertex-Colored Emissive Lamps, Solid 3D Needles, Perimeter Dash_Backlight & Dash_LCD_Surface
    # Note: emission_strength=0.0 at rest so glTF does not export uniform white emissiveFactor over ruby/amber lenses!
    # CockpitAnimator.gd dynamically activates per-light colored StandardMaterial3D emission at runtime in Godot!
    new_pbr("mat_emissive_parts", base_color=(1.0, 1.0, 1.0, 1.0), metallic=0.10, roughness=0.20,
            use_vcol=True, emission_strength=0.0, double_sided=True)

    assert len(mats) <= 12, f"Material budget exceeded: {len(mats)}"
    return mats


# ---------------------------------------------------------------------------
# Geometry & UV Helpers
# ---------------------------------------------------------------------------
def create_mesh_obj(name: str, bm: bmesh.types.BMesh, materials: list,
                    godot_origin=(0.0, 0.0, 0.0), godot_rot_deg=(0.0, 0.0, 0.0),
                    smooth: bool = True, recalc_normals: bool = True,
                    weighted_normals: bool = False) -> bpy.types.Object:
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

    if weighted_normals and smooth:
        try:
            mod = obj.modifiers.new("WeightedNormal", type="WEIGHTED_NORMAL")
            mod.weight = 50
            mod.keep_sharp = True
        except Exception:
            pass
    return obj


def create_socket_empty(name: str, godot_pos, godot_rot_deg=(0.0, 0.0, 0.0)) -> bpy.types.Object:
    """Create a Node3D/Empty modular attachment socket at exact Godot coordinates."""
    emp = bpy.data.objects.new(name, None)
    emp.empty_display_type = "ARROWS"
    emp.empty_display_size = 0.25
    bpy.context.collection.objects.link(emp)
    emp.location = g2b(*godot_pos)
    rx, ry, rz = [math.radians(a) for a in godot_rot_deg]
    emp.rotation_mode = "XYZ"
    emp.rotation_euler = Euler((rx, -rz, ry), "XYZ")
    return emp


def project_livery_uvs(bm: bmesh.types.BMesh, livery_mat_idx: int = 0, zone_overrides: dict = None) -> None:
    uv_layer = bm.loops.layers.uv.verify()
    zone_overrides = zone_overrides or {}
    bm.normal_update()
    for face in bm.faces:
        if face.material_index != livery_mat_idx:
            n = face.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            for lp in face.loops:
                co = lp.vert.co
                if ax >= ay and ax >= az:
                    lp[uv_layer].uv = (co.y * 0.8, co.z * 0.8)
                elif ay >= ax and ay >= az:
                    lp[uv_layer].uv = (co.x * 0.8, co.z * 0.8)
                else:
                    lp[uv_layer].uv = (co.x * 0.8, co.y * 0.8)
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
        for lp in face.loops:
            gp = b2g(lp.vert.co)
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
                u_loc = max(0.0, min(1.0, (gp.z + 1.75) / 3.90))
                v_loc = max(0.0, min(1.0, (gp.x + 0.90) / 1.80))
                px = x0 + u_loc * (x1 - x0)
                py = y0 + v_loc * (y1 - y0)
            px = max(x0 - 8.0, min(x1 + 8.0, px))
            py = max(y0 - 8.0, min(y1 + 8.0, py))
            lp[uv_layer].uv = (px / LIVERY_SIZE, 1.0 - py / LIVERY_SIZE)


def get_vcol_layer(bm: bmesh.types.BMesh):
    """Return explicitly named 'Col' color layer so ShaderNodeAttribute('Col') AND glTF COLOR_0 match 1:1."""
    layer = bm.loops.layers.color.get("Col")
    if layer is None:
        layer = bm.loops.layers.color.new("Col")
    return layer


def bm_add_box_g(bm, center_g, size_g, mat_idx=0, bevel_w=0.0, bevel_segs=2, vcol=None) -> list:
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
        col_layer = get_vcol_layer(bm)
        for f in faces:
            if f.is_valid:
                for lp in f.loops:
                    lp[col_layer] = vcol
    return faces


def bm_add_cyl_g(bm, center_g, r1, r2, depth, axis_g="Y", segs=20, mat_idx=0,
                 cap_ends=True, vcol=None) -> list:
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
    if vcol is not None:
        col_layer = get_vcol_layer(bm)
        for f in faces:
            for lp in f.loops:
                lp[col_layer] = vcol
    return faces


def bm_add_quad_g(bm, pts_g: list, mat_idx=0, uvs=None, vcol=None):
    verts = [bm.verts.new(g2b(*p)) for p in pts_g]
    face = bm.faces.new(verts)
    face.material_index = mat_idx
    if uvs is not None:
        uv_layer = bm.loops.layers.uv.verify()
        for lp, uv in zip(face.loops, uvs):
            lp[uv_layer].uv = uv
    if vcol is not None:
        col_layer = get_vcol_layer(bm)
        for lp in face.loops:
            lp[col_layer] = vcol
    return face


def bm_add_tube_g(bm, pts_g: list, radii, segs=12, mat_idx=0, cap=True, vcol=None) -> list:
    pts_b = [g2b(*p) for p in pts_g]
    rings = []
    for i, p in enumerate(pts_b):
        r = radii[i] if isinstance(radii, (list, tuple)) else radii
        if i == 0:
            tan = (pts_b[1] - pts_b[0]).normalized()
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
    col_layer = get_vcol_layer(bm) if vcol is not None else None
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
        for ring, rev in ((rings[0], True), (rings[-1], False)):
            f = bm.faces.new(list(reversed(ring)) if rev else ring)
            f.material_index = mat_idx
            faces.append(f)
            if col_layer:
                for lp in f.loops:
                    lp[col_layer] = vcol
    return faces


def bm_loft_g(bm, profile_fn, samples: list, mat_idx=0, closed=False, flip=False) -> list:
    rings = [[bm.verts.new(g2b(*p)) for p in profile_fn(s)] for s in samples]
    faces = []
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        n = len(r0)
        limit = n if closed else n - 1
        for j in range(limit):
            jn = (j + 1) % n
            quad = (r0[j], r1[j], r1[jn], r0[jn]) if flip else (r0[j], r0[jn], r1[jn], r1[j])
            try:
                f = bm.faces.new(quad)
                f.material_index = mat_idx
                faces.append(f)
            except ValueError:
                pass
    return faces


def catmull_rom_pts(ctrl: list, steps_per_seg: int = 6) -> list:
    """Evaluate smooth Catmull-Rom spline through 3D control points."""
    pts = [Vector(p) for p in ctrl]
    out = []
    n = len(pts)
    for i in range(n - 1):
        p0 = pts[max(0, i - 1)]
        p1 = pts[i]
        p2 = pts[i + 1]
        p3 = pts[min(n - 1, i + 2)]
        for s in range(steps_per_seg):
            t = s / float(steps_per_seg)
            t2, t3 = t * t, t * t * t
            v = 0.5 * ((2.0 * p1) + (-p0 + p2) * t +
                       (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2 +
                       (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3)
            out.append((v.x, v.y, v.z))
    out.append(ctrl[-1])
    return out


def bm_add_vn_license_plate(bm, center_g, facing_z_sgn: float, m_frame: int, m_yellow: int, m_text: int):
    """Build crisp Vietnamese commercial yellow license plate '51B-12040' (#F2C924) with 3D matte-black numerals.
    facing_z_sgn = -1.0 for Front Plate (-Z), +1.0 for Rear Plate (+Z). Always reads left-to-right!
    """
    cx, cy, cz = center_g
    # Molded dark beveled plate frame + vivid #F2C924 yellow tablet (linear 0.888, 0.584, 0.018)
    bm_add_box_g(bm, (cx, cy, cz), (0.470, 0.126, 0.014), mat_idx=m_frame, bevel_w=0.003, bevel_segs=1)
    yellow_lin = (0.888, 0.584, 0.018, 1.0)
    bm_add_box_g(bm, (cx, cy, cz + facing_z_sgn * 0.006), (0.442, 0.104, 0.006), mat_idx=m_yellow, vcol=yellow_lin)

    # Crisp bold DIN-style 7-segment/vector strokes for "51B-12040" (9 chars across 0.40m width!)
    # Each glyph defined in normalized box u in [0..1] (left-to-right), v in [0..1] (bottom-to-top) as (u0,v0,u1,v1) bars
    glyphs = {
        "5": [(0.05, 0.88, 0.95, 1.00), (0.05, 0.48, 0.22, 1.00), (0.05, 0.46, 0.92, 0.58),
              (0.78, 0.00, 0.95, 0.56), (0.05, 0.00, 0.95, 0.13)],
        "1": [(0.42, 0.00, 0.62, 1.00), (0.18, 0.78, 0.58, 0.94), (0.20, 0.00, 0.82, 0.12)],
        "B": [(0.05, 0.00, 0.23, 1.00), (0.05, 0.88, 0.84, 1.00), (0.05, 0.46, 0.84, 0.58),
              (0.05, 0.00, 0.86, 0.12), (0.72, 0.52, 0.90, 0.94), (0.76, 0.06, 0.95, 0.52)],
        "-": [(0.15, 0.43, 0.85, 0.57)],
        "2": [(0.05, 0.88, 0.95, 1.00), (0.78, 0.48, 0.95, 0.96), (0.05, 0.44, 0.95, 0.57),
              (0.05, 0.00, 0.22, 0.52), (0.05, 0.00, 0.95, 0.13)],
        "0": [(0.06, 0.00, 0.24, 1.00), (0.76, 0.00, 0.94, 1.00),
              (0.06, 0.88, 0.94, 1.00), (0.06, 0.00, 0.94, 0.12)],
        "4": [(0.05, 0.42, 0.23, 1.00), (0.72, 0.00, 0.90, 1.00), (0.05, 0.36, 0.96, 0.49)],
    }
    plate_str = "51B-12040"
    n_ch = len(plate_str)
    total_w = 0.390
    step_x = total_w / n_ch
    ch_w = step_x * 0.78
    ch_h = 0.068
    z_txt = cz + facing_z_sgn * 0.011
    # Screen-left to screen-right direction in Godot X:
    # Looking at Rear (+Z face from +Z): screen-left is -X, screen-right is +X (dir = +1)
    # Looking at Front (-Z face from -Z): screen-left is +X, screen-right is -X (dir = -1)
    lr_dir = 1.0 if facing_z_sgn > 0 else -1.0

    for idx, ch in enumerate(plate_str):
        c_left_offset = (-total_w * 0.5 + idx * step_x + (step_x - ch_w) * 0.5)
        for u0, v0, u1, v1 in glyphs[ch]:
            um = (u0 + u1) * 0.5
            vm = (v0 + v1) * 0.5
            bw = max(0.003, (u1 - u0) * ch_w)
            bh = max(0.003, (v1 - v0) * ch_h)
            px = cx + lr_dir * (c_left_offset + um * ch_w)
            py = cy + (vm - 0.5) * ch_h
            bm_add_box_g(bm, (px, py, z_txt), (bw, bh, 0.004), mat_idx=m_text)


# ---------------------------------------------------------------------------
# 1. CONTINUOUS SCULPTED UNIBODY EXTERIOR (Body_Chassis — ZERO Box-Stacking!)
# ---------------------------------------------------------------------------
def build_body_chassis(mats: dict) -> bpy.types.Object:
    bm = bmesh.new()
    M_LIV, M_TRIM, M_CHROME, M_WIN_CLR, M_WIN_TINT, M_DASH, M_EMIS = 0, 1, 2, 3, 4, 5, 6
    mat_list = [
        mats["livery_body"],
        mats["mat_trim_dark"],
        mats["mat_chrome_alloy"],
        mats["glass_windshield"],
        mats["glass_tinted"],
        mats["mat_interior_dash"],
        mats["mat_emissive_parts"],
    ]
    zone_overrides = {}

    # === A. CONTINUOUS CROWNED ROOF & ROUNDED ROOF SHOULDERS (Flush at Z = -5.68 when Sun Visor OFF!) ===
    z_roof_stations = [
        -5.68, -5.60, -5.45, -5.20, -4.85, -4.40, -3.90, -3.35, -2.70,
        -2.00, -1.30, -0.60,  0.00,  0.65,  1.35,  2.10,  2.85,  3.55,  4.25,
         4.85,  5.30,  5.62,  5.82,  5.96,  6.05
    ]

    def roof_arc_profile(z: float):
        w_eave = side_half_width(3.08)
        y_eave = 3.08
        y_crown = 3.425
        if z < -5.10:
            t = max(0.0, min(1.0, (-5.10 - z) / 0.58))
            w_eave -= 0.065 * (t * t)
            y_crown -= 0.135 * (t * t)
            y_eave -= 0.025 * t
        elif z > 5.35:
            t = max(0.0, min(1.0, (z - 5.35) / 0.70))
            w_eave -= 0.055 * (t * t)
            y_crown -= 0.065 * (t * t)

        pts = []
        r_sh = 0.28
        cx_l = -w_eave + r_sh
        cy_sh = y_crown - r_sh
        for i in range(7):
            a = math.radians(180.0 - i * 15.0)
            x = cx_l + math.cos(a) * r_sh
            y = cy_sh + math.sin(a) * r_sh
            if i == 0:
                y = y_eave
            pts.append((x, y, z))
        for u in (-0.60, -0.30, 0.0, 0.30, 0.60):
            x = u * (w_eave - r_sh)
            y = y_crown + 0.018 * (1.0 - u * u)
            pts.append((x, y, z))
        cx_r = w_eave - r_sh
        for i in range(7):
            a = math.radians(90.0 - i * 15.0)
            x = cx_r + math.cos(a) * r_sh
            y = cy_sh + math.sin(a) * r_sh
            if i == 6:
                y = y_eave
            pts.append((x, y, z))
        return pts

    roof_fs = bm_loft_g(bm, roof_arc_profile, z_roof_stations, mat_idx=M_LIV)
    for f in roof_fs:
        fc = b2g(f.calc_center_median())
        if abs(fc.x) < 1.13:
            zone_overrides[f] = "ROOF"
        else:
            zone_overrides[f] = "LEFT" if fc.x < 0 else "RIGHT"

    # === B. FLUSH AERODYNAMIC FRONT BROW (ZERO Overhang When Sun Visor OFF!) & SCULPTED NOSE ===
    def brow_profile(frac: float):
        y = 3.05 + frac * 0.24
        w = side_half_width(3.08) - 0.05 * frac
        t_ease = frac ** 1.25
        pts = []
        for i in range(19):
            u = -1.0 + 2.0 * (i / 18.0)
            x = math.copysign(abs(u) ** 0.88, u) * w
            # Strictly flush with windshield upper rake curving smoothly into roof nose Z=-5.68 (ZERO shelf!)
            z_win = front_nose_z_at(u, y)
            z = z_win * (1.0 - t_ease) + (-5.68) * t_ease
            pts.append((x, y, z))
        return pts

    brow_fs = bm_loft_g(bm, brow_profile, [0.0, 0.20, 0.45, 0.72, 1.0], mat_idx=M_LIV)
    for f in brow_fs:
        fc = b2g(f.calc_center_median())
        zone_overrides[f] = "FRONT" if abs(fc.x) < 1.12 else ("LEFT" if fc.x < 0 else "RIGHT")

    # Continuous Compound-Curved Lower Front Fascia sharing EXACT Y-stations with side flanks (zero corner notch!)
    y_nose_stations = [0.36, 0.44, 0.54, 0.66, 0.80, 0.96, 1.14, 1.30, 1.46]
    def lower_nose_profile(y: float):
        w = side_half_width(y)
        pts = []
        for i in range(25):
            u = -1.0 + 2.0 * (i / 24.0)
            ang = u * (math.pi * 0.5)
            s = math.sin(ang)
            x = math.copysign(abs(s) ** 0.74, s) * w
            z_base = front_nose_z_at(u, y)
            if abs(x) < 0.66 and 0.78 <= y <= 1.14:
                z_base += 0.032 * (1.0 - (x / 0.68) ** 4)
            pts.append((x, y, z_base))
        return pts

    nose_fs = bm_loft_g(bm, lower_nose_profile, y_nose_stations, mat_idx=M_LIV)
    for f in nose_fs:
        fc = b2g(f.calc_center_median())
        if fc.z < -5.74:
            zone_overrides[f] = "FRONT"
        else:
            zone_overrides[f] = "LEFT" if fc.x < 0 else "RIGHT"

    # Front Vietnamese Commercial Yellow License Plate ("51B-12040") mounted cleanly on front bumper!
    bm_add_vn_license_plate(bm, (0.0, 0.50, nose_surface_z(0.0, 0.50) - 0.012), -1.0,
                            m_frame=M_TRIM, m_yellow=M_EMIS, m_text=M_TRIM)

    # Sculpted Twin Side Bumper Air-Dam Intakes (cleanly flanking left/right of front plate; zero center overlap!)
    for sx in (-1.0, 1.0):
        def side_intake_profile(y: float, _sx=sx):
            pts = []
            for i in range(7):
                x = _sx * (0.31 + 0.44 * (i / 6.0))
                z = nose_surface_z(x, y) - 0.005
                pts.append((x, y, z))
            return pts
        bm_loft_g(bm, side_intake_profile, [0.44, 0.50, 0.56], mat_idx=M_TRIM, flip=(sx < 0))
    # Recessed matte black dark radiator backing behind Socket_Grille (zero hollow gaps!)
    bm_add_box_g(bm, (0.0, 0.96, -5.99), (1.30, 0.36, 0.04), mat_idx=M_TRIM)
    # Sculpted lower bumper chrome fog-light rings & dark recessed pockets
    for sx in (-1.0, 1.0):
        zfog = front_nose_z_at(sx * 0.78, 0.54)
        bm_add_cyl_g(bm, (sx * 0.95, 0.54, zfog + 0.015), 0.068, 0.062, 0.045, axis_g="Z", segs=16, mat_idx=M_TRIM)
        bm_add_cyl_g(bm, (sx * 0.95, 0.54, zfog - 0.005), 0.064, 0.056, 0.018, axis_g="Z", segs=16, mat_idx=M_CHROME)
    # Front subtle sculpted chrome nose spear below windshield
    spear_pts = [(u * 1.05, 1.38, front_nose_z_at(u * 0.86, 1.38) - 0.006) for u in (-1.0, -0.7, -0.35, 0.0, 0.35, 0.7, 1.0)]
    bm_add_tube_g(bm, spear_pts, 0.012, segs=8, mat_idx=M_CHROME)

    # === C. INTEGRATED SWEPT-BACK BI-LED HEADLIGHT HOUSINGS (Exact Nose Surface Curvature!) ===
    for sx in (-1.0, 1.0):
        # Swept curved smoked dark headlight housing sitting flush +1.8cm proud on true nose skin (X=0.70..1.16)!
        def headlamp_bezel_prof(frac: float):
            x = sx * (0.70 + 0.46 * frac)
            y_c = 0.90 + 0.065 * frac  # aggressive modern swept-up outer corner wing!
            z_surf = nose_surface_z(x, y_c)
            h_y = 0.088 * (0.80 + 0.20 * math.sin(frac * math.pi))
            return [
                (x, y_c - h_y, z_surf + 0.025),
                (x, y_c - h_y, z_surf - 0.018),
                (x, y_c + h_y, z_surf - 0.018),
                (x, y_c + h_y, z_surf + 0.025),
            ]
        bm_loft_g(bm, headlamp_bezel_prof, [i / 8.0 for i in range(9)], mat_idx=M_TRIM, closed=True)
        # Twin chrome Bi-LED projector shroud rings cleanly proud inside smoked headlamp bowl!
        for px_off, r_p, py_c in ((0.81, 0.042, 0.905), (0.97, 0.046, 0.925)):
            zp = nose_surface_z(sx * px_off, py_c) - 0.022
            bm_add_cyl_g(bm, (sx * px_off, py_c, zp), r_p, r_p * 0.88, 0.024, axis_g="Z", segs=16, mat_idx=M_CHROME)

    # === D. CONTINUOUS CURVED A-PILLARS & FLUSH COMPOUND-CURVED PANORAMIC WINDSHIELD ===
    for sx in (-1.0, 1.0):
        # Smooth raked rounded painted A-pillar following nose curve seamlessly!
        ap_pts = []
        for i in range(9):
            y = 1.42 + (3.08 - 1.42) * (i / 8.0)
            x = sx * (side_half_width(y) - 0.028)
            z = front_nose_z_at(sx * 0.94, y)
            ap_pts.append((x, y, z))
        ap_fs = bm_add_tube_g(bm, ap_pts, 0.044, segs=12, mat_idx=M_LIV, cap=True)
        for f in ap_fs:
            zone_overrides[f] = "FRONT"
        # Recessed black ceramic windshield edge seal gasket
        g_pts = [(p[0] - sx * 0.036, p[1], p[2] - 0.012) for p in ap_pts]
        bm_add_tube_g(bm, g_pts, 0.018, segs=8, mat_idx=M_TRIM, cap=True)

    # Wide 1-Piece Compound-Curved Panoramic Front Windshield (conforms 1:1 to nose curve, 10mm inset!)
    def windshield_surface(y: float):
        w = side_half_width(y) - 0.055
        pts = []
        for i in range(21):
            u = -1.0 + 2.0 * (i / 20.0)
            x = u * w
            z = front_nose_z_at(u * 0.93, y) + 0.010
            pts.append((x, y, z))
        return pts

    bm_loft_g(bm, windshield_surface, [1.45, 1.68, 1.94, 2.22, 2.52, 2.80, 3.06], mat_idx=M_WIN_CLR)
    # Upper & lower curved ceramic black frit windshield borders
    frit_bot = [(u * 1.16, 1.46, front_nose_z_at(u * 0.92, 1.46) + 0.002) for u in [-1.0 + 2.0 * i / 14.0 for i in range(15)]]
    frit_top = [(u * 1.14, 3.05, front_nose_z_at(u * 0.92, 3.05) + 0.002) for u in [-1.0 + 2.0 * i / 14.0 for i in range(15)]]
    bm_add_tube_g(bm, frit_bot, 0.022, segs=8, mat_idx=M_TRIM)
    bm_add_tube_g(bm, frit_top, 0.026, segs=8, mat_idx=M_TRIM)

    # === E. CONTINUOUS CURVED TUMBLEHOME SIDE FLANKS + TRUE CIRCULAR WHEEL ARCH CUTS! ===
    def add_curved_flank_strip(side_sgn: float, z0: float, z1: float, y_vals: list,
                               mat_idx: int = M_LIV, inset: float = 0.0, n_z: int = 4):
        """Loft a continuous tumblehome-curved flank sheet with inner structural return along [z0..z1]."""
        zs = [z0 + (z1 - z0) * (i / float(max(1, n_z))) for i in range(n_z + 1)]
        def prof(z):
            return [(side_sgn * (side_half_width(y) - inset), y, z) for y in y_vals]
        fs = bm_loft_g(bm, prof, zs, mat_idx=mat_idx, flip=(side_sgn > 0))
        if mat_idx == M_LIV:
            zname = "RIGHT" if side_sgn > 0 else "LEFT"
            for f in fs:
                zone_overrides[f] = zname
        return fs

    def add_true_circular_wheel_arch(side_sgn: float, wz: float):
        """True circular wheel arch cut (R=0.59m, 20 smooth arc segs) with sculpted 3D fender flare lip,
        deep dark recessed wheel-well tub (0.68m deep), sealed backing drum & rubber mudflap!"""
        zname = "RIGHT" if side_sgn > 0 else "LEFT"
        r_arch = 0.595
        y_hub = 0.51
        y_top = 1.46
        z_span = 0.78
        n_arc = 20

        arc_outer, arc_flare_out, arc_flare_in, arc_tub, top_row = [], [], [], [], []
        for i in range(n_arc + 1):
            ang = math.pi * (i / float(n_arc))  # 0 (+Z rear) -> pi (-Z front)
            az = wz + math.cos(ang) * r_arch
            ay = max(0.36, y_hub + math.sin(ang) * r_arch)
            wx = side_half_width(ay)
            tx = side_half_width(y_top)
            tz = wz + math.cos(ang) * z_span

            arc_outer.append(bm.verts.new(g2b(side_sgn * wx, ay, az)))
            # Smooth sculpted rounded fender flare lip protruding 24mm outward!
            arc_flare_out.append(bm.verts.new(g2b(side_sgn * (wx + 0.024), ay + math.sin(ang) * 0.018, az + math.cos(ang) * 0.018)))
            arc_flare_in.append(bm.verts.new(g2b(side_sgn * (wx - 0.032), ay - math.sin(ang) * 0.008, az - math.cos(ang) * 0.008)))
            arc_tub.append(bm.verts.new(g2b(side_sgn * (wx - 0.70), ay, az)))
            top_row.append(bm.verts.new(g2b(side_sgn * tx, y_top, tz)))

        # Mid-height smooth tumblehome row between circular arch lip and y_top for smooth shading flow!
        mid_row = []
        for i in range(n_arc + 1):
            ang = math.pi * (i / float(n_arc))
            az = wz + math.cos(ang) * ((r_arch + z_span) * 0.5)
            ay = 0.5 * (max(0.36, y_hub + math.sin(ang) * r_arch) + y_top)
            mid_row.append(bm.verts.new(g2b(side_sgn * side_half_width(ay), ay, az)))

        for i in range(n_arc):
            if side_sgn > 0:
                f1 = bm.faces.new((arc_outer[i], mid_row[i], mid_row[i + 1], arc_outer[i + 1]))
                f2 = bm.faces.new((mid_row[i], top_row[i], top_row[i + 1], mid_row[i + 1]))
                fl1 = bm.faces.new((arc_outer[i], arc_outer[i + 1], arc_flare_out[i + 1], arc_flare_out[i]))
                fl2 = bm.faces.new((arc_flare_out[i], arc_flare_out[i + 1], arc_flare_in[i + 1], arc_flare_in[i]))
                ft = bm.faces.new((arc_flare_in[i], arc_flare_in[i + 1], arc_tub[i + 1], arc_tub[i]))
            else:
                f1 = bm.faces.new((arc_outer[i + 1], mid_row[i + 1], mid_row[i], arc_outer[i]))
                f2 = bm.faces.new((mid_row[i + 1], top_row[i + 1], top_row[i], mid_row[i]))
                fl1 = bm.faces.new((arc_flare_out[i], arc_flare_out[i + 1], arc_outer[i + 1], arc_outer[i]))
                fl2 = bm.faces.new((arc_flare_in[i], arc_flare_in[i + 1], arc_flare_out[i + 1], arc_flare_out[i]))
                ft = bm.faces.new((arc_tub[i], arc_tub[i + 1], arc_flare_in[i + 1], arc_flare_in[i]))
            for pf in (f1, f2):
                pf.material_index = M_LIV
                zone_overrides[pf] = zname
            for df in (fl1, fl2, ft):
                df.material_index = M_TRIM

        # Seamless curved spandrel cheeks flanking arch down to skirt Y=0.36
        y_sp = [0.36, 0.56, 0.82, 1.12, 1.46]
        add_curved_flank_strip(side_sgn, wz + r_arch, wz + z_span, y_sp, M_LIV, n_z=2)
        add_curved_flank_strip(side_sgn, wz - z_span, wz - r_arch, y_sp, M_LIV, n_z=2)
        # Deep dark wheelhouse back & end bulkheads (zero hollow see-through from any camera!)
        bm_add_box_g(bm, (side_sgn * 0.54, 0.88, wz), (0.06, 1.05, 1.38), mat_idx=M_TRIM)
        bm_add_box_g(bm, (side_sgn * 0.88, 0.62, wz + 0.65), (0.64, 0.55, 0.04), mat_idx=M_TRIM)
        bm_add_box_g(bm, (side_sgn * 0.88, 0.62, wz - 0.65), (0.64, 0.55, 0.04), mat_idx=M_TRIM)
        # Molded black rubber rear mudflap + satin chrome fastener strip!
        bm_add_box_g(bm, (side_sgn * 0.98, 0.25, wz + 0.63), (0.48, 0.28, 0.022), mat_idx=M_TRIM, bevel_w=0.004)
        bm_add_box_g(bm, (side_sgn * 0.98, 0.36, wz + 0.642), (0.42, 0.028, 0.012), mat_idx=M_CHROME)

    y_lower = [0.36, 0.44, 0.54, 0.66, 0.80, 0.96, 1.14, 1.30, 1.46]
    y_belt  = [1.46, 1.62, 1.78]
    y_win   = [1.78, 2.08, 2.42, 2.75, 3.08]

    # --- LEFT CONTINUOUS CURVED FLANK (Driver side X = -1.25) ---
    add_curved_flank_strip(-1.0, -5.58, -4.13, y_lower, M_LIV, n_z=4)
    add_true_circular_wheel_arch(-1.0, -3.35)
    add_curved_flank_strip(-1.0, -2.57,  2.07, y_lower, M_LIV, n_z=12)
    add_true_circular_wheel_arch(-1.0,  2.85)
    add_curved_flank_strip(-1.0,  3.63,  5.88, y_lower, M_LIV, n_z=6)
    # Continuous curved waist beltline band (Y=1.46..1.78, aft of driver window)
    add_curved_flank_strip(-1.0, -3.45,  5.88, y_belt, M_LIV, n_z=18)
    # Flush curved clear driver side cab window (unobstructed MirrorSurface_L sightline!)
    add_curved_flank_strip(-1.0, -5.56, -3.48, [1.48, 1.85, 2.25, 2.66, 3.05], M_WIN_CLR, inset=0.012, n_z=4)
    # Sculpted curved B-pillar behind driver cab & sculpted D-pillar rear fin
    add_curved_flank_strip(-1.0, -3.50, -3.36, [1.46, 1.78, 2.15, 2.60, 3.08], M_LIV, n_z=2)
    add_curved_flank_strip(-1.0,  5.34,  5.88, y_win, M_LIV, n_z=3)
    # Flush curved dark privacy-tinted side sleeper glazing (10mm inset into tumblehome curve!)
    add_curved_flank_strip(-1.0, -3.36,  5.34, y_win, M_WIN_TINT, inset=0.010, n_z=14)
    for mz in (-1.65, 0.08, 1.82, 3.55):
        m_pts = [(-(side_half_width(y) - 0.002), y, mz) for y in y_win]
        bm_add_tube_g(bm, m_pts, 0.022, segs=6, mat_idx=M_TRIM)

    # --- RIGHT CONTINUOUS CURVED FLANK (Door / Curb side X = +1.25; sealed seamlessly to nose corner!) ---
    add_curved_flank_strip(1.0, -5.58, -5.45, y_lower, M_LIV, n_z=2)
    # Inner dark door-jamb backing strip tucked strictly INSIDE curved skirt (X_max=1.16 < 1.202, zero poke-through!)
    bm_add_box_g(bm, (1.13, 0.90, -5.48), (0.06, 1.06, 0.14), mat_idx=M_TRIM)
    add_curved_flank_strip(1.0, -5.58, -5.46, [1.48, 2.25, 3.05], M_WIN_CLR, inset=0.012, n_z=2)
    add_curved_flank_strip(1.0, -5.46, -4.42, [2.96, 3.08], M_LIV, n_z=3)
    add_curved_flank_strip(1.0, -4.42, -4.13, [0.36, 0.90, 1.46, 2.25, 3.08], M_LIV, n_z=2)
    add_true_circular_wheel_arch(1.0, -3.35)
    add_curved_flank_strip(1.0, -4.13, -2.57, y_belt, M_LIV, n_z=4)
    add_curved_flank_strip(1.0, -2.57, -0.88, y_lower, M_LIV, n_z=5)
    add_curved_flank_strip(1.0, -2.57, -0.88, y_belt, M_LIV, n_z=4)
    add_curved_flank_strip(1.0, -0.88,  0.08, [2.78, 3.08], M_LIV, n_z=3)
    add_curved_flank_strip(1.0,  0.08,  2.07, y_lower, M_LIV, n_z=6)
    add_curved_flank_strip(1.0,  0.08,  2.07, y_belt, M_LIV, n_z=5)
    add_true_circular_wheel_arch(1.0,  2.85)
    add_curved_flank_strip(1.0,  2.07,  3.63, y_belt, M_LIV, n_z=4)
    add_curved_flank_strip(1.0,  3.63,  5.88, y_lower, M_LIV, n_z=6)
    add_curved_flank_strip(1.0,  3.63,  5.88, y_belt, M_LIV, n_z=6)
    add_curved_flank_strip(1.0,  5.34,  5.88, y_win, M_LIV, n_z=3)
    # Right side flush curved dark tinted sleeper windows (cleanly flanking Door_Mid!)
    add_curved_flank_strip(1.0, -4.15, -0.88, y_win, M_WIN_TINT, inset=0.010, n_z=6)
    add_curved_flank_strip(1.0,  0.08,  5.34, y_win, M_WIN_TINT, inset=0.010, n_z=10)
    for mz in (-2.55, 1.82, 3.55):
        m_pts = [(side_half_width(y) - 0.002, y, mz) for y in y_win]
        bm_add_tube_g(bm, m_pts, 0.022, segs=6, mat_idx=M_TRIM)

    # Iconic Satin-Chrome Hockey-Stick Window Beltline Molding + Split Rub Rails + Luggage Handles!
    for sx in (-1.0, 1.0):
        # Smooth swept chrome beltline trim curving gracefully upward along rear D-pillar (zero pinch/overshoot!)
        belt_pts = [
            (sx * (side_half_width(1.78) + 0.006), 1.78, -3.38 if sx < 0 else 0.12),
            (sx * (side_half_width(1.78) + 0.006), 1.78,  4.86),
            (sx * (side_half_width(1.81) + 0.006), 1.81,  5.14),
            (sx * (side_half_width(1.94) + 0.006), 1.94,  5.30),
            (sx * (side_half_width(2.18) + 0.006), 2.18,  5.35),
            (sx * (side_half_width(2.66) + 0.006), 2.66,  5.36),
            (sx * (side_half_width(3.05) + 0.006), 3.05,  5.35),
        ]
        bm_add_tube_g(bm, catmull_rom_pts(belt_pts, 4), 0.013, segs=8, mat_idx=M_CHROME)

        # Split lower rubber stone-guard rub rails STRICTLY BETWEEN wheel arches & doors (NEVER crossing wheels!)
        rub_segs = (
            ((-5.52, -4.16), (-2.54, 2.04), (3.66, 5.82))
            if sx < 0 else
            ((-2.54, -0.92), (0.12, 2.04), (3.66, 5.82))
        )
        for z_a, z_b in rub_segs:
            bm_add_box_g(bm, (sx * (side_half_width(0.42) + 0.006), 0.42, (z_a + z_b) * 0.5),
                         (0.018, 0.034, abs(z_b - z_a)), mat_idx=M_TRIM)

        # Roof rain drip molding along upper eave
        bm_add_box_g(bm, (sx * (side_half_width(3.08) + 0.004), 3.08, 0.12), (0.018, 0.026, 11.40), mat_idx=M_TRIM)
        # Recessed luggage bay flush chrome handles
        bays = ((-2.28, -0.96), (-0.92, 0.38), (0.42, 1.72)) if sx < 0 else ((-2.28, -1.02), (0.18, 1.72))
        for zb0, zb1 in bays:
            zc = (zb0 + zb1) * 0.5
            bm_add_box_g(bm, (sx * (side_half_width(0.56) + 0.005), 0.56, zc), (0.016, 0.042, 0.15), mat_idx=M_CHROME, bevel_w=0.003)

    # === F. SCULPTED REAR TAIL FASCIA, FLUSH DARK-BACKED REAR WINDOW ABOVE "VIETBUS 120S" & YELLOW PLATE ===
    # "VIETBUS 120S" lettering sits cleanly at Y = 2.10..2.31m; rear window sits ABOVE it at Y = 2.44..2.98m!
    y_rear_stations = [0.36, 0.46, 0.60, 0.84, 1.16, 1.56, 2.02, 2.34, 2.44, 2.70, 2.98, 3.16, 3.38]
    def rear_fascia_profile(y: float):
        w = side_half_width(y)
        pts = []
        for i in range(21):
            u = -1.0 + 2.0 * (i / 20.0)
            ang = u * (math.pi * 0.5)
            s = math.sin(ang)
            x = math.copysign(abs(s) ** 0.78, s) * w
            z = rear_tail_z_at(u, y)
            # Cleanly recess painted rear wall behind flush dark-backed rear window (Y in 2.44..2.98, |x| < 0.94)!
            if 2.44 <= y <= 2.98 and abs(x) < 0.94:
                z -= 0.036
            pts.append((x, y, z))
        return pts

    rear_fs = bm_loft_g(bm, rear_fascia_profile, y_rear_stations, mat_idx=M_LIV, flip=True)
    for f in rear_fs:
        fc = b2g(f.calc_center_median())
        if fc.z > 5.96:
            zone_overrides[f] = "REAR"
        else:
            zone_overrides[f] = "LEFT" if fc.x < 0 else "RIGHT"

    # Integrated Sculpted Aerodynamic Rear Roof Spoiler Wing blending flush inside Z <= +6.090!
    def spoiler_profile(u: float):
        x = u * 1.14
        z_b = rear_tail_z_at(u * 0.94, 3.30) - 0.12
        ext = 0.13 * max(0.0, (1.0 - (u * u)) ** 0.85)
        y_top = 3.415 - 0.08 * (u * u)
        return [
            (x, y_top - 0.02, z_b - 0.08),
            (x, y_top,        z_b + ext * 0.65),
            (x, y_top - 0.028, z_b + ext),
            (x, y_top - 0.075, z_b + ext * 0.80),
            (x, y_top - 0.065, z_b - 0.04),
        ]
    sp_fs = bm_loft_g(bm, spoiler_profile, [-1.0 + 2.0 * i / 16.0 for i in range(17)], mat_idx=M_LIV, closed=True)
    for f in sp_fs:
        zone_overrides[f] = "ROOF"

    # FLUSH CURVED REAR PRIVACY WINDOW (Y = 2.44..2.98, strictly ABOVE "VIETBUS 120S" at Y=2.10..2.31!)
    # Conforms 1:1 to rear_tail_z_at(u, y) with solid opaque dark backing so bright livery NEVER bleeds through!
    def rear_win_surface(y: float, z_off: float, x_lim: float):
        w = side_half_width(y)
        pts = []
        for i in range(15):
            u_rel = -1.0 + 2.0 * (i / 14.0)
            x = u_rel * x_lim
            # Inverse of rear fascia x mapping to sample exact rear_tail_z_at curvature!
            r = min(0.99, abs(x) / max(w, 1e-4))
            u_tail = math.asin(min(1.0, r ** (1.0 / 0.78))) / (math.pi * 0.5) * (1.0 if x >= 0 else -1.0)
            z = rear_tail_z_at(u_tail, y) + z_off
            pts.append((x, y, z))
        return pts

    # 1) Solid opaque dark backing behind rear window (blocks all white/teal livery bleed!)
    bm_loft_g(bm, lambda y: rear_win_surface(y, -0.012, 0.93), [2.44, 2.62, 2.80, 2.98], mat_idx=M_TRIM, flip=True)
    # 2) Flush curved dark privacy-tinted rear glass conforming smoothly to rear fascia curve!
    bm_loft_g(bm, lambda y: rear_win_surface(y, -0.002, 0.90), [2.46, 2.63, 2.80, 2.96], mat_idx=M_WIN_TINT, flip=True)
    # 3) Sleek curved black rubber perimeter window gasket seal
    top_gask = rear_win_surface(2.97, 0.002, 0.92)
    bot_gask = rear_win_surface(2.45, 0.002, 0.92)
    bm_add_tube_g(bm, top_gask, 0.016, segs=8, mat_idx=M_TRIM)
    bm_add_tube_g(bm, bot_gask, 0.016, segs=8, mat_idx=M_TRIM)
    bm_add_tube_g(bm, [bot_gask[0], top_gask[0]], 0.016, segs=8, mat_idx=M_TRIM)
    bm_add_tube_g(bm, [bot_gask[-1], top_gask[-1]], 0.016, segs=8, mat_idx=M_TRIM)

    # Rear Engine Louver Grille, Tall Vertical Smoked Taillight Pods, Twin Exhaust & Yellow Plate ("51B-12040")!
    bm_add_box_g(bm, (0.0, 0.90, 6.06), (1.72, 0.44, 0.055), mat_idx=M_TRIM, bevel_w=0.012)
    for vy in (0.76, 0.83, 0.90, 0.97, 1.04):
        bm_add_box_g(bm, (0.0, vy, 6.088), (1.58, 0.016, 0.022), mat_idx=M_CHROME)
    # Rear Vietnamese Commercial Yellow License Plate ("51B-12040") centered cleanly below engine grille!
    bm_add_vn_license_plate(bm, (0.0, 0.55, rear_tail_z_at(0.0, 0.55) + 0.006), +1.0,
                            m_frame=M_TRIM, m_yellow=M_EMIS, m_text=M_TRIM)
    for sx in (-1.0, 1.0):
        # Tall sculpted smoked vertical LED rear taillight pod housing
        bm_add_box_g(bm, (sx * 1.03, 1.04, 6.035), (0.21, 0.86, 0.075), mat_idx=M_TRIM, bevel_w=0.024, bevel_segs=2)
    # Twin polished chrome angled rear exhaust tips
    for ex in (-0.74, -0.60):
        bm_add_cyl_g(bm, (ex, 0.34, 5.96), 0.046, 0.046, 0.24, axis_g="Z", segs=16, mat_idx=M_CHROME)
        bm_add_cyl_g(bm, (ex, 0.34, 6.065), 0.036, 0.036, 0.04, axis_g="Z", segs=12, mat_idx=M_TRIM)

    # === G. SMOOTH BLENDED AERODYNAMIC ROOF AC FAIRING (Y = 3.41..3.580 exact!) ===
    z_ac_stations = [-1.75, -1.55, -1.25, -0.85, -0.35, 0.20, 0.75, 1.25, 1.65, 1.95, 2.15]
    def ac_fairing_profile(z: float):
        t_f = max(0.0, min(1.0, (z - (-1.75)) / 0.65))
        t_r = max(0.0, min(1.0, (2.15 - z) / 0.65))
        env = math.sin(min(t_f, t_r) * math.pi * 0.5)
        h = 0.018 + 0.152 * (env ** 0.75)
        w = 0.62 + 0.28 * (env ** 0.70)
        y0 = 3.410
        y1 = min(3.580, y0 + h)
        pts = []
        for i in range(13):
            u = -1.0 + 2.0 * (i / 12.0)
            x = u * w
            # Smooth teardrop cross-section blending into roof crown!
            y = y0 + (y1 - y0) * math.cos(u * math.pi * 0.5) ** 0.55
            pts.append((x, y, z))
        return pts

    ac_fs = bm_loft_g(bm, ac_fairing_profile, z_ac_stations, mat_idx=M_LIV)
    for f in ac_fs:
        zone_overrides[f] = "ACPOD"
    # 3 recessed condenser fan rings with chrome/dark louver bars on AC fairing top
    for fz in (-0.55, 0.25, 1.05):
        bm_add_cyl_g(bm, (0.0, 3.568, fz), 0.28, 0.28, 0.018, axis_g="Y", segs=20, mat_idx=M_TRIM)
        bm_add_cyl_g(bm, (0.0, 3.574, fz), 0.26, 0.23, 0.010, axis_g="Y", segs=20, mat_idx=M_CHROME)

    # === H. UNDERCARRIAGE FRAME, AXLES & COZY DOUBLE-DECK SLEEPER CABIN SILHOUETTE ===
    bm_add_box_g(bm, (0.0, 0.42, 0.20), (2.26, 0.12, 11.40), mat_idx=M_TRIM)
    bm_add_cyl_g(bm, (0.0, 0.51, -3.35), 0.065, 0.065, 1.84, axis_g="X", segs=12, mat_idx=M_TRIM)
    bm_add_cyl_g(bm, (0.0, 0.51,  2.85), 0.085, 0.085, 1.62, axis_g="X", segs=12, mat_idx=M_TRIM)
    bm_add_cyl_g(bm, (0.0, 0.51,  2.85), 0.18,  0.18,  0.34, axis_g="Z", segs=14, mat_idx=M_TRIM)

    # Rear sleeper cabin dark floor, acoustic ceiling & rear bulkhead (zero see-through sky!)
    bm_add_box_g(bm, (0.0, 1.22, 1.18), (2.34, 0.08, 9.20), mat_idx=M_DASH)
    bm_add_box_g(bm, (0.0, 3.24, 1.18), (2.28, 0.06, 9.16), mat_idx=M_DASH)
    bm_add_box_g(bm, (0.0, 2.22, 5.76), (2.28, 2.02, 0.08), mat_idx=M_DASH)
    for row_i in range(5):
        rz = -2.45 + row_i * 1.68
        for col_x in (-0.82, 0.0, 0.82):
            for deck_y in (1.56, 2.42):
                bm_add_box_g(bm, (col_x, deck_y, rz), (0.55, 0.14, 1.36), mat_idx=M_DASH, bevel_w=0.025, bevel_segs=1)
                bm_add_box_g(bm, (col_x, deck_y + 0.18, rz + 0.52), (0.52, 0.34, 0.15), mat_idx=M_DASH, bevel_w=0.02, bevel_segs=1)
        for px in (-0.42, 0.42):
            bm_add_cyl_g(bm, (px, 2.22, rz - 0.58), 0.017, 0.017, 2.02, axis_g="Y", segs=8, mat_idx=M_CHROME)
        for sx in (-1.12, 1.12):
            bm_add_box_g(bm, (sx, 2.42, rz - 0.52), (0.055, 1.22, 0.28), mat_idx=M_TRIM)

    # Weld adjacent exterior unibody flank/wheel-arch seam vertices so smooth shading flows with ZERO crease!
    liv_verts = list({v for f in bm.faces if f.material_index == M_LIV for v in f.verts})
    bmesh.ops.remove_doubles(bm, verts=liv_verts, dist=0.006)

    project_livery_uvs(bm, livery_mat_idx=M_LIV, zone_overrides=zone_overrides)
    return create_mesh_obj("Body_Chassis", bm, mat_list, smooth=True, weighted_normals=True)


# ---------------------------------------------------------------------------
# 2. BUSSID-GRADE CONTINUOUS CONTOURED 1P COCKPIT (Cockpit_Interior + Dash_Trim_Inlay)
# ---------------------------------------------------------------------------
def build_cockpit_and_trim(mats: dict) -> tuple:
    bm = bmesh.new()
    M_DASH, M_TRIM, M_CHROME, M_FROST, M_GAUGE = 0, 1, 2, 3, 4
    mat_list = [
        mats["mat_interior_dash"],
        mats["mat_trim_dark"],
        mats["mat_chrome_alloy"],
        mats["mat_frosted_glass"],
        mats["mat_dash_gauges"],
    ]

    # === A. Cab Floor, Ribbed Footwell & Sculpted Right Passenger Entry Stepwell ===
    bm_add_box_g(bm, (-0.37, 1.16, -4.56), (1.64, 0.08, 2.22), mat_idx=M_TRIM)
    # Sealed dark matte interior right-front kick-panel bulkhead (X_max=1.16 < 1.202 -> ZERO lower-corner poke-through!)
    bm_add_box_g(bm, (0.78, 0.90, -5.50), (0.76, 0.90, 0.08), mat_idx=M_TRIM)
    bm_add_box_g(bm, (0.42, 0.84, -4.96), (0.06, 0.76, 1.12), mat_idx=M_TRIM)
    for sy, sx_c in ((0.46, 0.96), (0.72, 0.78), (0.96, 0.60)):
        bm_add_box_g(bm, (sx_c, sy, -4.95), (0.34, 0.055, 1.02), mat_idx=M_TRIM, bevel_w=0.008)
        bm_add_box_g(bm, (sx_c + 0.15, sy + 0.030, -4.95), (0.036, 0.012, 0.98), mat_idx=M_CHROME)
    # Smooth curved multi-bend brushed stainless-steel passenger stepwell entry grab rail!
    rail_ctrl = [
        (0.38, 1.18, -4.40),
        (0.38, 1.92, -4.40),
        (0.38, 2.06, -4.55),
        (0.38, 2.06, -5.12),
        (0.42, 1.88, -5.32),
        (0.46, 1.18, -5.38),
    ]
    bm_add_tube_g(bm, catmull_rom_pts(rail_ctrl, 6), 0.018, segs=12, mat_idx=M_CHROME)

    # === B. CONTINUOUS CONTOURED WRAP-AROUND MOLDED DASHBOARD (ZERO Box-Stacking!) ===
    # Loft a single continuous smooth automotive dash across 26 X stations from X=-1.18 to X=+1.16!
    x_dash = [-1.18 + 2.34 * (i / 25.0) for i in range(26)]

    def dash_cross_section(x: float):
        # Smooth organic height brow: arched binnacle dome over driver gauges (x ~ -0.72),
        # ergonomic elevated center switch hump (x ~ -0.18), graceful low curved passenger brow (x > +0.15)!
        dome_binnacle = 0.34 * math.exp(-((x + 0.72) / 0.36) ** 4)
        dome_console  = 0.25 * math.exp(-((x + 0.18) / 0.28) ** 4)
        y_top = 1.54 + max(dome_binnacle, dome_console)
        # Keep gauge center hood cleanly overhanging above Y=1.96 without obstructing road view!
        if -1.04 <= x <= -0.40:
            y_top = max(y_top, 1.955 - 0.04 * ((x + 0.72) / 0.32) ** 2)

        # Wrap-around curve: left driver side & center console curve gracefully toward driver (+Z)!
        z_front = -5.94 + 0.14 * (x / 1.18) ** 2
        z_rear_base = -5.42
        if x < -0.95:
            # Left wrap-around driver door bolster wing
            z_rear_base += 0.34 * ((-0.95 - x) / 0.23) ** 1.3
        elif -0.40 <= x <= 0.06:
            # Ergonomic driver-angled center switch console face (strictly behind Z=-5.30 so 8 buttons sit proud!)
            z_rear_base = -5.34 - 0.04 * ((x + 0.18) / 0.24) ** 2
        elif -1.00 <= x <= -0.42:
            # Recessed gauge binnacle well strictly behind Z=-5.42 so tilted dial face at Z=-5.35 sits proud!
            z_rear_base = -5.44
        else:
            # Sweeping curved passenger dash eyebrow receding neatly toward right windshield
            z_rear_base = -5.44 - 0.12 * min(1.0, max(0.0, (x - 0.06) / 0.80))

        y_bot = 1.24
        # Smooth 10-point rounded cross-section from windshield cowl -> curved dash top -> rounded lip -> lower knee bolster!
        return [
            (x, 1.46,                     z_front),
            (x, 1.54 + (y_top - 1.54)*0.3, z_front + 0.14),
            (x, y_top,                    z_rear_base - 0.16),
            (x, y_top + 0.012,            z_rear_base - 0.06),
            (x, y_top - 0.015,            z_rear_base + 0.02),
            (x, y_top - 0.10,             z_rear_base + 0.03),
            (x, 1.46,                     z_rear_base + 0.01),
            (x, 1.32,                     z_rear_base - 0.08),
            (x, y_bot,                    z_rear_base - 0.18),
            (x, y_bot,                    z_front + 0.10),
        ]

    bm_loft_g(bm, dash_cross_section, x_dash, mat_idx=M_DASH, closed=True)
    # Close left & right sculpted end caps of continuous dash
    for end_x in (-1.18, 1.16):
        pts = dash_cross_section(end_x)
        f = bm.faces.new([bm.verts.new(g2b(*p)) for p in (pts if end_x > 0 else reversed(pts))])
        f.material_index = M_DASH

    # Smooth curved left driver side armrest/cupholder bolster blending seamlessly into door trim!
    bm_add_box_g(bm, (-1.10, 1.46, -4.96), (0.18, 0.24, 0.88), mat_idx=M_DASH, bevel_w=0.045, bevel_segs=3)
    # Recessed dark matte switch-bank bezel frame on the center-right console (cleanly clearing left AC vent!)
    bm_add_box_g(bm, (-0.17, 1.73, -5.295), (0.41, 0.25, 0.035), mat_idx=M_TRIM, bevel_w=0.010, bevel_segs=2)

    # === C. 4 CIRCULAR LOUVERED AUTOMOTIVE AC VENTS WITH SATIN CHROME RINGS! ===
    vent_specs = [
        (-1.06, 1.72, -5.34, 0.042),  # Driver left vent
        (-0.42, 1.76, -5.31, 0.036),  # Center-left vent cleanly visible between binnacle & console!
        ( 0.12, 1.66, -5.38, 0.040),  # Center-right vent
        ( 0.86, 1.54, -5.50, 0.042),  # Passenger side vent
    ]
    for vx, vy, vz, vr in vent_specs:
        bm_add_cyl_g(bm, (vx, vy, vz), vr, vr, 0.024, axis_g="Z", segs=18, mat_idx=M_CHROME)
        bm_add_cyl_g(bm, (vx, vy, vz + 0.006), vr * 0.84, vr * 0.84, 0.018, axis_g="Z", segs=16, mat_idx=M_TRIM)
        for ly in (-vr * 0.42, 0.0, vr * 0.42):
            bm_add_box_g(bm, (vx, vy + ly, vz + 0.014), (vr * 1.5, 0.005, 0.008), mat_idx=M_CHROME)

    # === D. STEERING COLUMN SHROUD (clean hub for SteeringWheel, Stalk_Left & Stalk_Right!) ===
    bm_add_tube_g(bm, [(-0.72, 1.62, -5.00), (-0.72, 1.46, -5.24), (-0.72, 1.18, -5.44)],
                  [0.056, 0.052, 0.046], segs=16, mat_idx=M_TRIM)

    # === E. SCULPTED BOLSTERED AIR-RIDE DRIVER CAPTAIN'S SEAT (cleanly behind Eye Z=-4.18!) ===
    # Pleated pneumatic suspension bellows base
    bm_add_cyl_g(bm, (-0.72, 1.33, -4.16), 0.145, 0.125, 0.34, axis_g="Y", segs=18, mat_idx=M_TRIM)
    # Contoured seat cushion + raised side thigh bolsters
    bm_add_box_g(bm, (-0.72, 1.55, -4.22), (0.50, 0.13, 0.48), mat_idx=M_DASH, bevel_w=0.045, bevel_segs=3)
    for sx in (-1.0, 1.0):
        bm_add_box_g(bm, (-0.72 + sx * 0.24, 1.60, -4.20), (0.09, 0.12, 0.46), mat_idx=M_TRIM, bevel_w=0.032, bevel_segs=2)
    # Contoured tall backrest + side torso bolsters + sculpted integrated headrest (Z = -3.92, well behind Eye!)
    bm_add_box_g(bm, (-0.72, 1.94, -3.92), (0.48, 0.68, 0.13), mat_idx=M_DASH, bevel_w=0.045, bevel_segs=3)
    for sx in (-1.0, 1.0):
        bm_add_box_g(bm, (-0.72 + sx * 0.23, 1.94, -3.97), (0.09, 0.62, 0.12), mat_idx=M_TRIM, bevel_w=0.032, bevel_segs=2)
    bm_add_box_g(bm, (-0.72, 2.38, -3.91), (0.30, 0.22, 0.11), mat_idx=M_DASH, bevel_w=0.040, bevel_segs=3)
    # Dual folding contoured padded armrests
    for sx in (-1.0, 1.0):
        bm_add_box_g(bm, (-0.72 + sx * 0.30, 1.74, -4.16), (0.072, 0.062, 0.38), mat_idx=M_TRIM, bevel_w=0.022, bevel_segs=2)

    # === F. OVERHEAD SCULPTED CAB HEADLINER, SUNBLIND, COURTESY DOME & INTERIOR MIRROR ===
    # Tucked strictly inside flush windshield brow (Z=[-5.52..-3.44] < -5.68 -> ZERO exterior roof overhang!)
    bm_add_box_g(bm, (0.0, 3.20, -4.48), (2.16, 0.06, 2.08), mat_idx=M_DASH)
    # Overhead sculpted console brow tucked strictly behind windshield upper rake (Z_front=-5.61 < -5.68!)
    bm_add_box_g(bm, (0.0, 3.11, -5.52), (1.84, 0.12, 0.18), mat_idx=M_TRIM, bevel_w=0.024, bevel_segs=2)
    # Driver pleated overhead sunblind & warm courtesy dome lamp lens
    bm_add_box_g(bm, (-0.66, 2.98, -5.58), (0.86, 0.13, 0.018), mat_idx=M_TRIM, bevel_w=0.005)
    bm_add_cyl_g(bm, (-0.30, 3.16, -4.65), 0.085, 0.075, 0.024, axis_g="Y", segs=16, mat_idx=M_CHROME)
    # Interior overhead convex passenger-monitoring cab mirror
    bm_add_tube_g(bm, [(0.12, 3.10, -5.56), (0.12, 2.96, -5.48)], 0.009, segs=8, mat_idx=M_TRIM)
    bm_add_box_g(bm, (0.12, 2.94, -5.46), (0.24, 0.095, 0.024), mat_idx=M_TRIM, bevel_w=0.008)

    # === G. SEAMLESSLY FITTED FROSTED SLIDING GLASS REAR CAB PARTITION (Z = -3.45, Zero Gaps!) ===
    z_part = -3.45
    # Continuous left + right lower privacy dado bulkhead flush to cab side walls (X=-1.21..+1.21)
    bm_add_box_g(bm, (-0.59, 1.54, z_part), (1.24, 0.70, 0.048), mat_idx=M_DASH, bevel_w=0.008)
    bm_add_box_g(bm, (-0.59, 2.54, z_part), (1.18, 1.30, 0.016), mat_idx=M_FROST)
    bm_add_box_g(bm, (-0.59, 1.89, z_part), (1.24, 0.042, 0.056), mat_idx=M_CHROME)
    bm_add_box_g(bm, (-0.59, 3.19, z_part), (1.24, 0.055, 0.058), mat_idx=M_CHROME)
    bm_add_box_g(bm, ( 0.02, 2.21, z_part), (0.052, 2.04, 0.058), mat_idx=M_CHROME)
    bm_add_box_g(bm, (-1.19, 2.21, z_part), (0.052, 2.04, 0.058), mat_idx=M_CHROME)

    bm_add_box_g(bm, (0.94, 1.54, z_part), (0.54, 0.70, 0.048), mat_idx=M_DASH, bevel_w=0.008)
    bm_add_box_g(bm, (0.94, 2.54, z_part), (0.50, 1.30, 0.016), mat_idx=M_FROST)
    bm_add_box_g(bm, (0.68, 2.21, z_part), (0.052, 2.04, 0.058), mat_idx=M_CHROME)
    bm_add_box_g(bm, (1.19, 2.21, z_part), (0.052, 2.04, 0.058), mat_idx=M_CHROME)
    # Sliding frosted glass passenger aisle door + overhead track & vertical stainless handle
    bm_add_box_g(bm, (0.35, 2.22, z_part + 0.024), (0.62, 1.96, 0.014), mat_idx=M_FROST)
    bm_add_box_g(bm, (0.35, 3.19, z_part), (0.68, 0.06, 0.062), mat_idx=M_CHROME)
    bm_add_cyl_g(bm, (0.12, 2.15, z_part - 0.020), 0.013, 0.013, 0.44, axis_g="Y", segs=12, mat_idx=M_CHROME)

    # Recalculate solid cockpit normals FIRST so open driver-facing gauge face is NEVER flipped!
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # === H. ELEVATED CRISP INSTRUMENT CLUSTER FACE (Y=1.83, Z=-5.35, 0.52m W x 0.26m H, -22 deg tilt!) ===
    # Leaves 0% steering wheel rim overlap at 0 deg neutral AND clean 0.100m central LCD window!
    tilt = math.radians(22.0)
    hw, hh = 0.26, 0.13
    cx, cy, cz = -0.72, 1.83, -5.35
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
    if b2g(gauge_face.normal).z < 0.0:
        gauge_face.normal_flip()

    # Tiled UV projection on pebbled dash_grain_albedo.jpg so soft-touch grain is crisp & uniform!
    uv_layer = bm.loops.layers.uv.verify()
    for f in bm.faces:
        if f.material_index != M_GAUGE:
            n = f.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            for lp in f.loops:
                co = lp.vert.co
                if ax >= ay and ax >= az:
                    lp[uv_layer].uv = (co.y * 2.2, co.z * 2.2)
                elif ay >= ax and ay >= az:
                    lp[uv_layer].uv = (co.x * 2.2, co.z * 2.2)
                else:
                    lp[uv_layer].uv = (co.x * 2.2, co.y * 2.2)

    cockpit_obj = create_mesh_obj("Cockpit_Interior", bm, mat_list, smooth=True,
                                  recalc_normals=False, weighted_normals=True)

    # === I. DEDICATED SWAPPABLE CURVED TRIM INLAY (Dash_Trim_Inlay -> material mat_dash_trim!) ===
    # Sweeps gracefully around the instrument bezel, wraps the center switch console surround,
    # and flows along the curved passenger dash eyebrow — swappable Wood <-> Carbon at runtime!
    bm_tr = bmesh.new()
    # 1) Curved panoramic luxury inlay fascia ribbon flowing across center-right & passenger brow!
    x_tr = [-0.44 + 1.56 * (i / 18.0) for i in range(19)]
    def trim_ribbon_sec(x: float):
        if x <= 0.06:
            # Wraps smoothly across the top & bottom surround of the center switch console!
            y_hi = 1.885 - 0.02 * ((x + 0.18) / 0.24) ** 2
            y_lo = 1.845 - 0.02 * ((x + 0.18) / 0.24) ** 2
            z_f = -5.302 - 0.03 * ((x + 0.18) / 0.24) ** 2
        else:
            # Flows down gracefully across the curved passenger dash face
            t = min(1.0, (x - 0.06) / 0.55)
            y_hi = 1.855 - 0.30 * (t ** 0.75)
            y_lo = y_hi - 0.075
            z_f = -5.33 - 0.14 * min(1.0, (x - 0.06) / 0.85)
        return [
            (x, y_lo, z_f - 0.020),
            (x, y_lo, z_f + 0.012),
            (x, y_hi, z_f + 0.012),
            (x, y_hi, z_f - 0.020),
        ]
    bm_loft_g(bm_tr, trim_ribbon_sec, x_tr, mat_idx=0, closed=True)
    # 2) Sculpted lower center console trim cheek flanking the 8-button switch bank
    bm_add_box_g(bm_tr, (-0.18, 1.565, -5.30), (0.45, 0.055, 0.036), mat_idx=0, bevel_w=0.008, bevel_segs=2)
    # 3) Curved decorative brow accent strip arching cleanly OVER top lip of driver instrument binnacle
    x_bi = [-1.00 + 0.56 * (i / 10.0) for i in range(11)]
    def binnacle_trim_sec(x: float):
        u = (x + 0.72) / 0.28
        y0 = 1.968 - 0.022 * (u * u)
        return [
            (x, y0 - 0.016, -5.425),
            (x, y0 - 0.016, -5.360),
            (x, y0 + 0.016, -5.360),
            (x, y0 + 0.016, -5.425),
        ]
    bm_loft_g(bm_tr, binnacle_trim_sec, x_bi, mat_idx=0, closed=True)

    uv_tr = bm_tr.loops.layers.uv.verify()
    for f in bm_tr.faces:
        for lp in f.loops:
            gp = b2g(lp.vert.co)
            lp[uv_tr].uv = (gp.x * 1.8, gp.y * 1.8)

    trim_obj = create_mesh_obj("Dash_Trim_Inlay", bm_tr, [mats["mat_dash_trim"]],
                               smooth=True, weighted_normals=True)
    return cockpit_obj, trim_obj


# ---------------------------------------------------------------------------
# 3. Sculpted Rubber Tires Ready for Swappable Modular Rims (Wheel_FL/FR/RL/RR)
# ---------------------------------------------------------------------------
def build_wheel_tire(name: str, godot_origin, is_dual: bool, is_right: bool, mats: dict) -> bpy.types.Object:
    """Sculpted rounded highway coach tire carcass (R=0.510m flush Y=0.0) + dark inner brake drum.
    Outer rim cavity is cleanly open to receive swappable mod_rim_alcoa_* / mod_rim_standard_* GLBs at (0,0,0)!
    """
    bm = bmesh.new()
    M_TIRE = 0
    mat_list = [mats["mat_trim_dark"]]
    sgn = 1.0 if is_right else -1.0

    def add_sculpted_tire(x_off: float, width: float):
        r_out = 0.510
        r_groove = 0.502
        r_shldr = 0.494
        r_bead = 0.281
        hw = width * 0.5
        # 18-point realistic radial highway tire profile with rounded sidewall bulge + 3 circumferential tread ribs!
        profile = [
            (x_off - hw * 0.88, r_bead),
            (x_off - hw * 0.99, r_bead + 0.055),
            (x_off - hw * 1.02, r_bead + 0.125),  # realistic inflated sidewall bulge
            (x_off - hw * 0.96, r_shldr - 0.025),
            (x_off - hw * 0.84, r_shldr),
            (x_off - hw * 0.68, r_out),
            (x_off - hw * 0.42, r_out),
            (x_off - hw * 0.36, r_groove),        # tread groove 1
            (x_off - hw * 0.30, r_out),
            (x_off - hw * 0.04, r_out),
            (x_off,             r_groove),        # center tread groove
            (x_off + hw * 0.04, r_out),
            (x_off + hw * 0.30, r_out),
            (x_off + hw * 0.36, r_groove),        # tread groove 3
            (x_off + hw * 0.42, r_out),
            (x_off + hw * 0.68, r_out),
            (x_off + hw * 0.84, r_shldr),
            (x_off + hw * 0.96, r_shldr - 0.025),
            (x_off + hw * 1.02, r_bead + 0.125),
            (x_off + hw * 0.99, r_bead + 0.055),
            (x_off + hw * 0.88, r_bead),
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

    if is_dual:
        add_sculpted_tire(-0.155, 0.265)
        add_sculpted_tire(+0.155, 0.265)
        # Inner dark steel brake drum tucked strictly on the inboard side so modular outer rim fits cleanly!
        bm_add_cyl_g(bm, (-sgn * 0.12, 0.0, 0.0), 0.245, 0.245, 0.16, axis_g="X", segs=20, mat_idx=M_TIRE)
    else:
        add_sculpted_tire(0.0, 0.30)
        bm_add_cyl_g(bm, (-sgn * 0.06, 0.0, 0.0), 0.235, 0.235, 0.12, axis_g="X", segs=20, mat_idx=M_TIRE)

    # Split sharp door perimeter bevel edges (> 36 deg) so flat outer painted panel has ZERO dark vertical smudges!
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    sharp_edges = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > math.radians(36.0)]
    if sharp_edges:
        bmesh.ops.split_edges(bm, edges=sharp_edges)

    return create_mesh_obj(name, bm, mat_list, godot_origin=godot_origin,
                           smooth=True, recalc_normals=False, weighted_normals=True)


# ---------------------------------------------------------------------------
# 4. Sculpted 4-Spoke Leather SteeringWheel (0% Gauge/LCD Occlusion!), Stalks, Pedals & Switches
# ---------------------------------------------------------------------------
def build_steering_wheel(mats: dict) -> bpy.types.Object:
    """Sculpted 4-spoke ergonomic leather coach steering wheel with WIDE OPEN UPPER WINDOW!
    Pivot (-0.72, 1.62, -4.96), R=0.215m, tilted -48 deg X -> top outer rim projects to py=510px
    (strictly BELOW Dash_LCD_Surface py=482px and BOTH Speed/RPM dials py=501px at 0 deg neutral!).
    """
    bm = bmesh.new()
    M_LEATHER, M_ALLOY, M_TRIM, M_EMIS = 0, 1, 2, 3
    mat_list = [mats["mat_interior_dash"], mats["mat_chrome_alloy"], mats["mat_trim_dark"], mats["mat_emissive_parts"]]

    r_maj, r_min = 0.215, 0.020
    n_maj, n_min = 40, 12
    rings = []
    for i in range(n_maj):
        a = 2.0 * math.pi * i / n_maj
        ca, sa = math.cos(a), math.sin(a)
        # Ergonomic 10-and-2 thumb contour grips (+18% subtle sculpted swell at 25 deg and 155 deg!)
        swell = 1.0 + 0.18 * (math.exp(-((a - math.radians(28.0)) / 0.22) ** 2) +
                              math.exp(-((a - math.radians(152.0)) / 0.22) ** 2))
        ring = []
        for j in range(n_min):
            b = 2.0 * math.pi * j / n_min
            cb, sb = math.cos(b), math.sin(b)
            rr = r_min * swell
            ring.append(bm.verts.new(g2b((r_maj + rr * cb) * ca, (r_maj + rr * cb) * sa, rr * sb)))
        rings.append(ring)
    for i in range(n_maj):
        inext = (i + 1) % n_maj
        for j in range(n_min):
            jnext = (j + 1) % n_min
            f = bm.faces.new((rings[i][j], rings[inext][j], rings[inext][jnext], rings[i][jnext]))
            f.material_index = M_LEATHER

    # Slim sporty sunset-orange 12-o'clock top alignment band
    bm_add_box_g(bm, (0.0, r_maj, 0.004), (0.020, 0.044, 0.044), mat_idx=M_EMIS,
                 bevel_w=0.004, vcol=(0.94, 0.36, 0.10, 1.0))

    # Contoured multi-stepped ergonomic central horn pad + brushed VietBus diamond emblem
    bm_add_cyl_g(bm, (0.0, -0.006, 0.008), 0.072, 0.062, 0.052, axis_g="Z", segs=22, mat_idx=M_LEATHER)
    bm_add_cyl_g(bm, (0.0, -0.006, 0.036), 0.056, 0.050, 0.012, axis_g="Z", segs=22, mat_idx=M_TRIM)
    mat_d = Matrix.Translation(g2b(0.0, -0.006, 0.044)) @ Matrix.Rotation(math.radians(45.0), 4, "Y") @ Matrix.Diagonal((0.028, 0.008, 0.028, 1.0))
    ret = bmesh.ops.create_cube(bm, size=1.0, matrix=mat_d)
    for f in {f for v in ret["verts"] for f in v.link_faces}:
        f.material_index = M_ALLOY

    # 4 Sculpted ergonomic spokes in LOWER/MID arc (-12, -168, -64, -116 deg -> WIDE OPEN UPPER GAUGE WINDOW!)
    for ang_deg, r0, r1 in ((-12, 0.018, 0.014), (-168, 0.018, 0.014), (-64, 0.016, 0.012), (-116, 0.016, 0.012)):
        ang = math.radians(ang_deg)
        ca, sa = math.cos(ang), math.sin(ang)
        pts = [(ca * 0.052, sa * 0.052, 0.010), (ca * 0.135, sa * 0.135, 0.004), (ca * 0.205, sa * 0.205, 0.0)]
        bm_add_tube_g(bm, pts, [r0, (r0 + r1) * 0.5, r1], segs=10, mat_idx=M_TRIM)
        # Brushed satin-alloy top accent inlay on each spoke
        pts_hi = [(ca * 0.066, sa * 0.066, 0.016), (ca * 0.182, sa * 0.182, 0.008)]
        bm_add_tube_g(bm, pts_hi, 0.0065, segs=8, mat_idx=M_ALLOY)

    # Assign clean UVs so SteeringWheel shares single textured mat_interior_dash (Materials <= 12!)
    uv_sw = bm.loops.layers.uv.verify()
    for f in bm.faces:
        for lp in f.loops:
            co = lp.vert.co
            lp[uv_sw].uv = (co.x * 4.0 + 0.5, co.z * 4.0 + 0.5)

    return create_mesh_obj("SteeringWheel", bm, mat_list,
                           godot_origin=(-0.72, 1.62, -4.96),
                           godot_rot_deg=(-48.0, 0.0, 0.0), smooth=True)


def build_cockpit_animated_parts(mats: dict) -> list:
    """Build Needle_Speed/RPM, Dash_LCD_Surface (1:1.4), Dash_Backlight, GearLever,
    NEW Stalk_Left, Stalk_Right, Pedal_Gas, Pedal_Brake, and 8 sculpted backlit ISO-icon rocker switches!
    """
    objs = []
    tilt_deg = -22.0
    tilt_rad = math.radians(22.0)
    n_dial = Vector((0.0, math.sin(tilt_rad), math.cos(tilt_rad)))
    dial_ctr = Vector((-0.72, 1.83, -5.35))

    # 1. Solid 3D Tapered Safety-Orange Needles (0.004m thick -> immune to backface culling, 8mm proud!)
    # Matches generate_v015_textures.py dial centers (u=228/1024, u=796/1024 on 0.52m wide dial face!)
    dx_dial = (228.0 / 1024.0 - 0.5) * 0.52  # -0.1442m
    for nname, dx in (("Needle_Speed", dx_dial), ("Needle_RPM", -dx_dial)):
        bm = bmesh.new()
        orange_col = (1.00, 0.28, 0.06, 1.0)
        pf = [(-0.0050, -0.014,  0.002), (0.0050, -0.014,  0.002),
              ( 0.0016,  0.084,  0.002), (-0.0016,  0.084,  0.002)]
        pb = [(-0.0050, -0.014, -0.002), (0.0050, -0.014, -0.002),
              ( 0.0016,  0.084, -0.002), (-0.0016,  0.084, -0.002)]
        vf = [bm.verts.new(g2b(*p)) for p in pf]
        vb = [bm.verts.new(g2b(*p)) for p in pb]
        col_layer = get_vcol_layer(bm)
        nfs = [bm.faces.new(vf), bm.faces.new(list(reversed(vb)))]
        for i in range(4):
            inext = (i + 1) % 4
            nfs.append(bm.faces.new((vf[i], vb[i], vb[inext], vf[inext])))
        for f in nfs:
            f.material_index = 0
            for lp in f.loops:
                lp[col_layer] = orange_col
        bm_add_cyl_g(bm, (0.0, 0.0, 0.001), 0.011, 0.010, 0.008, axis_g="Z", segs=14, mat_idx=1)
        pos = dial_ctr + Vector((dx, 0.0, 0.0)) + n_dial * 0.008
        objs.append(create_mesh_obj(
            nname, bm, [mats["mat_emissive_parts"], mats["mat_trim_dark"]],
            godot_origin=(pos.x, pos.y, pos.z), godot_rot_deg=(tilt_deg, 0.0, 0.0), smooth=False
        ))

    # 2. Exact 1:1.4 Portrait Dash_LCD_Surface (0.100m W x 0.140m H), +3mm proud, strictly front-facing +Z!
    bm_lcd = bmesh.new()
    lw, lh = 0.050, 0.070
    f_lcd = bm_add_quad_g(
        bm_lcd,
        [(-lw, -lh, 0.0), (lw, -lh, 0.0), (lw, lh, 0.0), (-lw, lh, 0.0)],
        mat_idx=0, uvs=[(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)],
        vcol=(0.06, 0.24, 0.34, 1.0)
    )
    bm_lcd.normal_update()
    if b2g(f_lcd.normal).z < 0.0:
        f_lcd.normal_flip()
    lcd_pos = dial_ctr + n_dial * 0.003
    objs.append(create_mesh_obj(
        "Dash_LCD_Surface", bm_lcd, [mats["mat_emissive_parts"]],
        godot_origin=(lcd_pos.x, lcd_pos.y, lcd_pos.z),
        godot_rot_deg=(tilt_deg, 0.0, 0.0), smooth=False, recalc_normals=False
    ))

    # 3. Hollow 4-Bar Perimeter Illuminated Dash_Backlight Bezel (neatly tucked under wood/carbon brow!)
    bm_bl = bmesh.new()
    bl_col = (0.34, 0.82, 0.96, 1.0)
    fw, fh, bar, thick = 0.528, 0.264, 0.008, 0.006
    bm_add_box_g(bm_bl, (0.0,  fh * 0.5, 0.0), (fw, bar, thick), mat_idx=0, vcol=bl_col)
    bm_add_box_g(bm_bl, (0.0, -fh * 0.5, 0.0), (fw, bar, thick), mat_idx=0, vcol=bl_col)
    bm_add_box_g(bm_bl, (-fw * 0.5, 0.0, 0.0), (bar, fh - bar, thick), mat_idx=0, vcol=bl_col)
    bm_add_box_g(bm_bl, ( fw * 0.5, 0.0, 0.0), (bar, fh - bar, thick), mat_idx=0, vcol=bl_col)
    bl_pos = dial_ctr - n_dial * 0.004
    objs.append(create_mesh_obj(
        "Dash_Backlight", bm_bl, [mats["mat_emissive_parts"]],
        godot_origin=(bl_pos.x, bl_pos.y, bl_pos.z),
        godot_rot_deg=(tilt_deg, 0.0, 0.0), smooth=False
    ))

    # 4. Sculpted GearLever pivoted at console boot (-0.34, 1.24, -4.72)
    bm_gl = bmesh.new()
    bm_add_cyl_g(bm_gl, (0.0, 0.04, 0.0), 0.058, 0.026, 0.085, axis_g="Y", segs=14, mat_idx=0)
    bm_add_tube_g(bm_gl, [(0.0, 0.07, 0.0), (0.0, 0.28, -0.02)], 0.010, segs=10, mat_idx=1)
    bm_add_cyl_g(bm_gl, (0.0, 0.31, -0.022), 0.023, 0.029, 0.076, axis_g="Y", segs=16, mat_idx=0)
    bm_add_cyl_g(bm_gl, (0.0, 0.352, -0.022), 0.023, 0.018, 0.012, axis_g="Y", segs=16, mat_idx=1)
    objs.append(create_mesh_obj(
        "GearLever", bm_gl, [mats["mat_trim_dark"], mats["mat_chrome_alloy"]],
        godot_origin=(-0.34, 1.24, -4.72), smooth=True
    ))

    # 5. NEW Animated Steering Column Stalks (Stalk_Left: Turn/HighBeam, Stalk_Right: Wiper/Retarder!)
    for sname, sx_piv, side_dir in (("Stalk_Left", -0.78, -1.0), ("Stalk_Right", -0.66, +1.0)):
        bm_st = bmesh.new()
        pts = [(0.0, 0.0, 0.0), (side_dir * 0.07, 0.018, 0.008), (side_dir * 0.145, 0.036, 0.014)]
        bm_add_tube_g(bm_st, pts, [0.009, 0.009, 0.012], segs=10, mat_idx=0)
        # Ergonomic knurled rotary end-cap + chrome selector band!
        bm_add_tube_g(bm_st, [(side_dir * 0.145, 0.036, 0.014), (side_dir * 0.185, 0.044, 0.016)],
                      [0.013, 0.014], segs=12, mat_idx=0)
        bm_add_tube_g(bm_st, [(side_dir * 0.136, 0.034, 0.013), (side_dir * 0.148, 0.037, 0.014)],
                      0.0135, segs=12, mat_idx=1)
        objs.append(create_mesh_obj(
            sname, bm_st, [mats["mat_trim_dark"], mats["mat_chrome_alloy"]],
            godot_origin=(sx_piv, 1.65, -5.06), smooth=True
        ))

    # 6. NEW Animated Ribbed Floor Coach Pedals (Pedal_Gas, Pedal_Brake!)
    # Pedal_Gas: tall floor-hinged bus accelerator treadle pivoted at bottom (-0.60, 1.21, -5.36)
    bm_pg = bmesh.new()
    bm_add_box_g(bm_pg, (0.0, 0.09, 0.03), (0.068, 0.19, 0.016), mat_idx=0, bevel_w=0.005, bevel_segs=2)
    for ry in (0.04, 0.07, 0.10, 0.13, 0.16):
        bm_add_box_g(bm_pg, (0.0, ry, 0.040), (0.056, 0.010, 0.006), mat_idx=1)
    objs.append(create_mesh_obj(
        "Pedal_Gas", bm_pg, [mats["mat_trim_dark"], mats["mat_chrome_alloy"]],
        godot_origin=(-0.60, 1.21, -5.36), godot_rot_deg=(-26.0, 0.0, 0.0), smooth=True
    ))
    # Pedal_Brake: wide heavy-duty pneumatic treadle brake pedal pivoted at (-0.78, 1.23, -5.32)
    bm_pb = bmesh.new()
    bm_add_box_g(bm_pb, (0.0, 0.075, 0.025), (0.125, 0.115, 0.020), mat_idx=0, bevel_w=0.006, bevel_segs=2)
    for rx_r in (-0.036, 0.0, 0.036):
        bm_add_box_g(bm_pb, (rx_r, 0.075, 0.038), (0.016, 0.092, 0.006), mat_idx=1)
    objs.append(create_mesh_obj(
        "Pedal_Brake", bm_pb, [mats["mat_trim_dark"], mats["mat_chrome_alloy"]],
        godot_origin=(-0.78, 1.23, -5.32), godot_rot_deg=(-22.0, 0.0, 0.0), smooth=True
    ))

    # 7. EIGHT SCULPTED CONCAVE BACKLIT AUTOMOTIVE ISO-ICON ROCKER SWITCHES (Btn_*)!
    # Surface 0 is strictly mat_cockpit_switches (UV-mapped to 4x2 cockpit_switches.png cell!)
    # so CockpitAnimator._prepare_emissive_material illuminates the icon cleanly when toggled!
    # Strictly inside x in [740..950], y in [470..580] at 1280x720!
    buttons_spec = [
        # (name, pos_g, cell_col, cell_row)
        ("Btn_Headlights",   (-0.33, 1.79, -5.24), 0, 0),
        ("Btn_HighBeam",     (-0.23, 1.79, -5.24), 1, 0),
        ("Btn_Hazard",       (-0.13, 1.79, -5.24), 2, 0),
        ("Btn_Wiper",        (-0.03, 1.79, -5.24), 3, 0),
        ("Btn_DoorFront",    (-0.33, 1.67, -5.20), 0, 1),
        ("Btn_DoorMid",      (-0.23, 1.67, -5.20), 1, 1),
        ("Btn_ParkingBrake", (-0.13, 1.67, -5.20), 2, 1),
        ("Btn_Retarder",     (-0.03, 1.67, -5.20), 3, 1),
    ]
    for bname, pos, col_i, row_i in buttons_spec:
        bm_b = bmesh.new()
        # Sculpted contoured concave automotive rocker toggle (48mm x 44mm x 26mm)
        hw, hh, d_b = 0.025, 0.023, 0.022
        # Build front face as 3-band slightly concave sculpted rocker profile + 4 beveled sides + back!
        # UVs map ONLY the front rocker face cleanly to the exact 128x128 icon cell in cockpit_switches.png!
        u0 = col_i * 0.25 + 0.008
        u1 = (col_i + 1) * 0.25 - 0.008
        # PIL top row (row_i=0) corresponds to Blender V in [0.5..1.0]; bottom row (row_i=1) is V in [0.0..0.5]!
        v_top = (1.0 - row_i * 0.5) - 0.015
        v_bot = (0.5 - row_i * 0.5) + 0.015

        # 4 rows across Y to give subtle ergonomic concave rocker dip in center & proud top/bottom lips!
        ys = [-hh, -hh * 0.35, hh * 0.35, hh]
        zs_f = [d_b * 0.65, d_b * 0.42, d_b * 0.48, d_b * 0.80]
        vs_u = [v_bot, v_bot + (v_top - v_bot) * 0.325, v_bot + (v_top - v_bot) * 0.675, v_top]

        fl_v, fr_v, bl_v, br_v = [], [], [], []
        for yv, zf in zip(ys, zs_f):
            fl_v.append(bm_b.verts.new(g2b(-hw, yv, zf)))
            fr_v.append(bm_b.verts.new(g2b( hw, yv, zf)))
            bl_v.append(bm_b.verts.new(g2b(-hw * 1.08, yv * 1.06, -d_b * 0.45)))
            br_v.append(bm_b.verts.new(g2b( hw * 1.08, yv * 1.06, -d_b * 0.45)))

        uv_b = bm_b.loops.layers.uv.verify()
        # Front 3 sculpted concave rocker faces mapped cleanly to the icon cell!
        for k in range(3):
            f = bm_b.faces.new((fl_v[k], fr_v[k], fr_v[k + 1], fl_v[k + 1]))
            f.material_index = 0
            for lp, uv in zip(f.loops, ((u0, vs_u[k]), (u1, vs_u[k]), (u1, vs_u[k + 1]), (u0, vs_u[k + 1]))):
                lp[uv_b].uv = uv
        # Side & rear body faces mapped to dark charcoal bezel pixel corner of same cell (zero stray white bleeding!)
        dark_uv = (u0 + 0.004, v_bot + 0.004)
        side_quads = [
            (bl_v[0], fl_v[0], fl_v[1], bl_v[1]), (bl_v[1], fl_v[1], fl_v[2], bl_v[2]), (bl_v[2], fl_v[2], fl_v[3], bl_v[3]),
            (fr_v[0], br_v[0], br_v[1], fr_v[1]), (fr_v[1], br_v[1], br_v[2], fr_v[2]), (fr_v[2], br_v[2], br_v[3], fr_v[3]),
            (fl_v[3], fr_v[3], br_v[3], bl_v[3]),
            (bl_v[0], br_v[0], fr_v[0], fl_v[0]),
            (br_v[0], bl_v[0], bl_v[3], br_v[3]),
        ]
        for q in side_quads:
            f = bm_b.faces.new(q)
            f.material_index = 0
            for lp in f.loops:
                lp[uv_b].uv = dark_uv

        objs.append(create_mesh_obj(
            bname, bm_b, [mats["mat_cockpit_switches"]],
            godot_origin=pos, godot_rot_deg=(-22.0, -20.0, 0.0), smooth=True
        ))

    return objs


# ---------------------------------------------------------------------------
# 5. Aerodynamic Curved Mirrors, Doors, Wipers & Sculpted Exterior Lights
# ---------------------------------------------------------------------------
def build_mirrors(mats: dict) -> tuple:
    """Smooth multi-segment curved aerodynamic swan-neck bus mirror arms (ZERO blocky elbows!)
    supporting rounded dual-shell housings and strictly front-facing MirrorSurface_L/R (dot_eye=+1.000).
    """
    def make_side(is_left: bool):
        sgn = -1.0 if is_left else 1.0
        m_name = "Mirror_L" if is_left else "Mirror_R"
        s_name = "MirrorSurface_L" if is_left else "MirrorSurface_R"

        mount_g = (sgn * 1.19, 2.86, -5.70)
        head_g = Vector((-1.38, 2.22, -5.65) if is_left else (1.30, 2.22, -6.28))

        to_eye = (EYE_1P - head_g).normalized()
        up_g = Vector((0.0, 1.0, 0.0))
        right_g = up_g.cross(to_eye).normalized()
        up_ortho = to_eye.cross(right_g).normalized()
        if up_ortho.y < 0.0:
            up_ortho = -up_ortho

        # Build smoothly sculpted rounded teardrop dual-shell mirror housing aligned strictly to MirrorSurface!
        bm = bmesh.new()
        mat_list = [mats["mat_trim_dark"], mats["livery_body"], mats["mat_chrome_alloy"]]
        mx, my, mz = mount_g
        loc_head = Vector((head_g.x - mx, head_g.y - my, head_g.z - mz))

        # Smooth Catmull-Rom aerodynamic upper swan-neck arm (18 smooth stations, tapered aero profile!)
        back_top = loc_head - to_eye * 0.052 + up_ortho * 0.215
        back_bot = loc_head - to_eye * 0.052 - up_ortho * 0.215
        arm_ctrl = [
            (0.0, 0.0, 0.0),
            (back_top.x * 0.35 + sgn * 0.04, 0.14, back_top.z * 0.30),
            (back_top.x * 0.78 + sgn * 0.02, 0.12, back_top.z * 0.72),
            (back_top.x, back_top.y + 0.08, back_top.z),
            (back_top.x, back_top.y, back_top.z),
        ]
        arm_pts = catmull_rom_pts(arm_ctrl, 5)
        arm_r = [0.026 - 0.008 * (i / max(1, len(arm_pts) - 1)) for i in range(len(arm_pts))]
        bm_add_tube_g(bm, arm_pts, arm_r, segs=12, mat_idx=0)
        # Smooth curved lower C-bracket stabilizer arm attaching cleanly to BOTTOM of housing (zero glass clash!)
        bot_ctrl = [
            (0.0, -0.78, 0.02),
            (back_bot.x * 0.45 + sgn * 0.05, back_bot.y - 0.07, back_bot.z * 0.38),
            (back_bot.x * 0.85, back_bot.y - 0.05, back_bot.z * 0.80),
            (back_bot.x, back_bot.y, back_bot.z),
        ]
        bm_add_tube_g(bm, catmull_rom_pts(bot_ctrl, 4), 0.014, segs=10, mat_idx=0)

        # Sculpted rounded teardrop mirror housing (beveled rounded profile stacked along -to_eye!)
        def add_rounded_pod(ctr_loc: Vector, sx: float, sy: float, depth: float, mat_idx: int):
            # 4 depth layers along -to_eye tapering into sleek aerodynamic dome at back!
            layers = [
                (0.000, 1.00, 1.00),
                (-depth * 0.35, 1.04, 1.02),
                (-depth * 0.78, 0.90, 0.92),
                (-depth,        0.58, 0.68),
            ]
            n_loop = 16
            rings = []
            for d_off, wx, wy in layers:
                ring = []
                for k in range(n_loop):
                    a = 2.0 * math.pi * k / n_loop
                    ca, sa = math.cos(a), math.sin(a)
                    # Super-ellipse rounded rectangle mirror silhouette!
                    lx = math.copysign(abs(ca) ** 0.55, ca) * (sx * 0.5 * wx)
                    ly = math.copysign(abs(sa) ** 0.55, sa) * (sy * 0.5 * wy)
                    p = ctr_loc + right_g * lx + up_ortho * ly + to_eye * d_off
                    ring.append(bm.verts.new(g2b(p.x, p.y, p.z)))
                rings.append(ring)
            for li in range(len(rings) - 1):
                r0, r1 = rings[li], rings[li + 1]
                for k in range(n_loop):
                    kn = (k + 1) % n_loop
                    f = bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
                    f.material_index = mat_idx if li >= 1 else 0
            # Front bezel flat & back dome cap
            f_front = bm.faces.new(list(reversed(rings[0])))
            f_front.material_index = 0
            f_back = bm.faces.new(rings[-1])
            f_back.material_index = mat_idx

        add_rounded_pod(loc_head - to_eye * 0.004, 0.225, 0.445, 0.115, mat_idx=1)

        # Assign valid livery_body UVs so glTF keeps single shared livery_body material!
        uv_m = bm.loops.layers.uv.verify()
        fx0, fy0, fx1, fy1 = UV_ZONES["FRONT"]
        u_c = (fx0 + 0.5 * (fx1 - fx0)) / LIVERY_SIZE
        v_c = 1.0 - (fy0 + 40.0) / LIVERY_SIZE
        for f in bm.faces:
            for lp in f.loops:
                lp[uv_m].uv = (u_c, v_c)

        mirror_obj = create_mesh_obj(m_name, bm, mat_list, godot_origin=mount_g, smooth=True)

        # Separate flat 0..1 UV MirrorSurface_L/R quad (recalc_normals=False + explicit dot_eye=+1.000!)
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
            mat_idx=0, uvs=[(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
        )
        bm_s.normal_update()
        if b2g(f_surf.normal).dot(to_eye) < 0.0:
            f_surf.normal_flip()
        surf_obj = create_mesh_obj(s_name, bm_s, [mats["mat_mirror_surface"]],
                                   godot_origin=(surf_g.x, surf_g.y, surf_g.z),
                                   smooth=False, recalc_normals=False)
        return mirror_obj, surf_obj

    return make_side(True), make_side(False)


def build_door(name: str, godot_origin, width_z: float, height_y: float,
               clear_top: bool, mats: dict) -> bpy.types.Object:
    """Curved flush hydraulic plug door conforming to coach side tumblehome!"""
    bm = bmesh.new()
    M_LIV, M_TRIM, M_GLASS, M_CHROME = 0, 1, 2, 3
    mat_list = [
        mats["livery_body"],
        mats["mat_trim_dark"],
        mats["glass_windshield"] if clear_top else mats["glass_tinted"],
        mats["mat_chrome_alloy"],
    ]
    ox, oy, oz = godot_origin
    hy = height_y * 0.5
    zc = width_z * 0.5
    y_split = -hy + height_y * 0.44
    lower_h = y_split - (-hy)

    # Lower contoured door panel & non-overlapping upper frame (zero corner Z-fighting!)
    bm_add_box_g(bm, (0.0, -hy + lower_h * 0.5, zc), (0.054, lower_h, width_z - 0.016),
                 mat_idx=M_LIV, bevel_w=0.010, bevel_segs=2)
    upper_h = hy - y_split
    jamb_h = upper_h - 0.072
    bm_add_box_g(bm, (0.0, hy - 0.036, zc), (0.050, 0.072, width_z - 0.016), mat_idx=M_TRIM, bevel_w=0.005)
    bm_add_box_g(bm, (0.0, y_split + jamb_h * 0.5, 0.034), (0.050, jamb_h, 0.056), mat_idx=M_TRIM)
    bm_add_box_g(bm, (0.0, y_split + jamb_h * 0.5, width_z - 0.034), (0.050, jamb_h, 0.056), mat_idx=M_TRIM)
    bm_add_box_g(bm, (-0.008, y_split + jamb_h * 0.5, zc), (0.012, jamb_h - 0.01, width_z - 0.12), mat_idx=M_GLASS)
    bm_add_cyl_g(bm, (-0.036, y_split + 0.16, zc), 0.012, 0.012, width_z - 0.18, axis_g="Z", segs=10, mat_idx=M_CHROME)
    bm_add_box_g(bm, (0.032, y_split - 0.10, width_z - 0.14), (0.016, 0.12, 0.032), mat_idx=M_CHROME, bevel_w=0.004)

    # Conform every door vertex smoothly to the exact coach side tumblehome curve side_half_width(world_y)!
    # In Blender local space: v.co.x = Godot dx, v.co.z = Godot dy.
    for v in bm.verts:
        world_y = oy + v.co.z
        v.co.x += (side_half_width(world_y) - ox - 0.025)

    uv_layer = bm.loops.layers.uv.verify()
    rx0, ry0, rx1, ry1 = UV_ZONES["RIGHT"]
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

    # Split sharp door perimeter bevel edges (> 36 deg) so flat outer painted panel has ZERO dark vertical smudges!
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    sharp_edges = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > math.radians(36.0)]
    if sharp_edges:
        bmesh.ops.split_edges(bm, edges=sharp_edges)

    return create_mesh_obj(name, bm, mat_list, godot_origin=godot_origin,
                           smooth=True, recalc_normals=False, weighted_normals=True)


def build_wiper(name: str, godot_origin, side_sign: float, mats: dict) -> bpy.types.Object:
    bm = bmesh.new()
    bm_add_cyl_g(bm, (0.0, 0.0, 0.0), 0.022, 0.022, 0.045, axis_g="Z", segs=10, mat_idx=0)
    bm_add_tube_g(bm, [(0.0, 0.0, -0.015), (side_sign * 0.34, 0.08, 0.025), (side_sign * 0.56, 0.10, 0.085)],
                  0.009, segs=8, mat_idx=0)
    bm_add_tube_g(bm, [(side_sign * 0.26, 0.08, 0.02), (side_sign * 0.84, 0.11, 0.14)],
                  0.011, segs=6, mat_idx=0)
    return create_mesh_obj(name, bm, [mats["mat_trim_dark"]], godot_origin=godot_origin, smooth=False)


def build_exterior_lights(mats: dict) -> list:
    """Sculpted proud Bi-LED twin-projector headlights + crisp DRL eyebrows + tall vertical LED rear lights!"""
    objs = []
    # Front Bi-LED Twin-Projectors + Swept White DRL Eyebrow Blade flush on true nose curvature!
    for lname, sx in (("Light_Head_L", -1.0), ("Light_Head_R", +1.0)):
        bm = bmesh.new()
        col_w = (0.98, 0.99, 1.00, 1.0)
        z_ref = nose_surface_z(sx * 0.90, 0.92) - 0.026
        z_in = nose_surface_z(sx * 0.81, 0.905) - 0.030 - z_ref
        z_out = nose_surface_z(sx * 0.97, 0.925) - 0.030 - z_ref
        bm_add_cyl_g(bm, (-sx * 0.09, -0.015, z_in),  0.033, 0.033, 0.018, axis_g="Z", segs=14, mat_idx=0, vcol=col_w)
        bm_add_cyl_g(bm, ( sx * 0.07,  0.005, z_out), 0.036, 0.036, 0.018, axis_g="Z", segs=14, mat_idx=0, vcol=col_w)
        # Sleek angled white DRL boomerang eyebrow spanning full headlamp width!
        drl_pts = [
            (-sx * 0.18, 0.044, nose_surface_z(sx * 0.72, 0.964) - 0.026 - z_ref),
            ( 0.00,      0.062, nose_surface_z(sx * 0.90, 0.982) - 0.026 - z_ref),
            ( sx * 0.21, 0.092, nose_surface_z(sx * 1.11, 1.012) - 0.026 - z_ref),
        ]
        bm_add_tube_g(bm, drl_pts, 0.013, segs=8, mat_idx=0, vcol=col_w)
        objs.append(create_mesh_obj(lname, bm, [mats["mat_emissive_parts"]],
                                    godot_origin=(sx * 0.90, 0.92, z_ref), smooth=True))

    # Front Corner Amber Turn Blades (flush at outer wing of headlamp housing!) + Vivid Ruby/Amber Rear Vertical LEDs
    simple_lights = [
        ("Light_Turn_FL",   (-1.11, 0.955, nose_surface_z(-1.11, 0.955) - 0.022), (0.080, 0.088, 0.048), (0.98, 0.48, 0.04, 1.0)),
        ("Light_Turn_FR",   ( 1.11, 0.955, nose_surface_z( 1.11, 0.955) - 0.022), (0.080, 0.088, 0.048), (0.98, 0.48, 0.04, 1.0)),
        ("Light_Brake_L",   (-1.03, 1.24,  6.074), (0.14, 0.38, 0.038), (0.86, 0.05, 0.04, 1.0)),
        ("Light_Brake_R",   ( 1.03, 1.24,  6.074), (0.14, 0.38, 0.038), (0.86, 0.05, 0.04, 1.0)),
        ("Light_Turn_RL",   (-1.03, 0.92,  6.074), (0.14, 0.18, 0.038), (0.96, 0.48, 0.04, 1.0)),
        ("Light_Turn_RR",   ( 1.03, 0.92,  6.074), (0.14, 0.18, 0.038), (0.96, 0.48, 0.04, 1.0)),
        ("Light_Reverse_L", (-1.03, 0.70,  6.074), (0.14, 0.12, 0.038), (0.92, 0.95, 0.98, 1.0)),
        ("Light_Reverse_R", ( 1.03, 0.70,  6.074), (0.14, 0.12, 0.038), (0.92, 0.95, 0.98, 1.0)),
    ]
    for lname, pos, sz, col in simple_lights:
        bm = bmesh.new()
        bm_add_box_g(bm, (0.0, 0.0, 0.0), sz, mat_idx=0, bevel_w=0.012, bevel_segs=2, vcol=col)
        objs.append(create_mesh_obj(lname, bm, [mats["mat_emissive_parts"]], godot_origin=pos, smooth=True))
    return objs


# ---------------------------------------------------------------------------
# 6. Frozen Modular Attachment Sockets (9 Node3D / Empty Markers!)
# ---------------------------------------------------------------------------
def build_modular_sockets() -> list:
    sockets_spec = [
        ("Socket_Grille",        (0.0,  0.96, -6.04)),
        ("Socket_SunVisor",      (0.0,  3.10, -5.72)),
        ("Socket_LedBoard",      (0.48, 1.56, -5.80)),
        ("Socket_PlateFront",    (0.0,  0.50, -6.085)),
        ("Socket_PlateRear",     (0.0,  0.55,  6.090)),
        ("Socket_Mirrors",       (0.0,  2.86, -5.70)),
        ("Socket_Wheels",        (0.0,  0.51,  0.00)),
        ("Socket_RoofAC",        (0.0,  3.42,  0.25)),
        ("Socket_CabinInterior", (0.0,  1.22, -3.20)),
    ]
    return [create_socket_empty(sname, pos) for sname, pos in sockets_spec]


# ---------------------------------------------------------------------------
# Main Build & Export Pipeline
# ---------------------------------------------------------------------------
def build_and_export() -> None:
    clear_scene_safely()
    mats = make_materials()

    # Core unibody + BUSSID-grade 1P cockpit + swappable trim inlay
    build_body_chassis(mats)
    build_cockpit_and_trim(mats)

    # 4 Sculpted Wheels (tires flush Y=0.0, ready for swappable Alcoa/Standard rim modules!)
    build_wheel_tire("Wheel_FL", (-1.06, 0.51, -3.35), is_dual=False, is_right=False, mats=mats)
    build_wheel_tire("Wheel_FR", ( 1.06, 0.51, -3.35), is_dual=False, is_right=True,  mats=mats)
    build_wheel_tire("Wheel_RL", (-1.00, 0.51,  2.85), is_dual=True,  is_right=False, mats=mats)
    build_wheel_tire("Wheel_RR", ( 1.00, 0.51,  2.85), is_dual=True,  is_right=True,  mats=mats)

    # Steering wheel (0% gauge/LCD occlusion!), wipers, curved plug doors, curved aero mirrors
    build_steering_wheel(mats)
    build_wiper("Wiper_L", (-0.34, 1.46, -6.03), side_sign=-1.0, mats=mats)
    build_wiper("Wiper_R", ( 0.34, 1.46, -6.03), side_sign= 1.0, mats=mats)
    build_door("Door_Front", (1.23, 1.67, -5.45), width_z=1.02, height_y=2.58, clear_top=True,  mats=mats)
    build_door("Door_Mid",   (1.23, 1.56, -0.86), width_z=0.92, height_y=2.38, clear_top=False, mats=mats)
    build_mirrors(mats)

    # Animated gauges, LCD, backlight, gear lever, stalks, pedals, 8 ISO-icon switches & exterior lights
    build_cockpit_animated_parts(mats)
    build_exterior_lights(mats)

    # All 9 Frozen Modular Attachment Sockets (exported as clean Node3D markers in GLB!)
    build_modular_sockets()

    # Select all MESH + EMPTY objects for clean GLB export (zero preview lights/cameras!)
    bpy.ops.object.select_all(action="DESELECT")
    export_objs = [o for o in bpy.data.objects if o.type in ("MESH", "EMPTY")]
    total_tris = 0
    mesh_cnt = 0
    empty_cnt = 0
    for o in export_objs:
        o.select_set(True)
        if o.type == "MESH":
            mesh_cnt += 1
            o.data.calc_loop_triangles()
            total_tris += len(o.data.loop_triangles)
        else:
            empty_cnt += 1

    bpy.ops.export_scene.gltf(
        filepath=OUT_GLB,
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=False,  # Preserve exact node origins, pivot rotations & socket markers!
        export_texcoords=True,
        export_normals=True,
        export_attributes=True,
        export_materials="EXPORT",
        export_image_format="AUTO",
        export_lights=False,
        export_cameras=False,
    )

    kb = os.path.getsize(OUT_GLB) / 1024.0
    print(f"[BUS v0.1.5] Exported {OUT_GLB}")
    print(f"[BUS v0.1.5] Meshes={mesh_cnt} | Sockets={empty_cnt} | Materials={len(mats)} | Triangles={total_tris} | Size={kb:.1f} KB")


if __name__ == "__main__":
    build_and_export()
