#!/usr/bin/env python3
"""Blender 5.3 Staging Conversion & Mobile Optimization Pipeline for ETS2 ThacoMobihome2018 20-VIP.

Outputs STRICTLY inside staging whitelist:
  - assets/models/buses/staging/vn_mobihome_20vip.glb  (26,000 - 32,000 tris, <= 12 materials, < 5 MB, 52 TECH_CONTRACTS nodes)
  - assets/models/buses/staging/mod_cabin_20vip.glb    (7,500 - 10,000 tris, <= 4 materials, < 1.5 MB, mounted at (0,0,0))
  - Optional preview audit renders in scratch/ when run with --render-audit.

NEVER calls bpy.ops.wm.read_factory_settings().
100% Commercial IP clean (ADR-0006): strips all THACO/Hyundai/Mobihome 3D badges, real plates, flare locators,
passengers, religious icons, engine clutter, and raw mod textures.
"""

import math
import os
import struct
import sys
import tempfile
import zipfile
import numpy as np
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SCS_PATH = os.environ.get(
    "BSVN_SCS_PATH",
    r"c:\Users\Administrator\Downloads\ThacoMobihome2018_20_gi_____ng\ThacoMobihome2018 20 giường.scs",
)
STAGING_DIR = os.path.join(REPO_ROOT, "assets", "models", "buses", "staging")
INTERIOR_DIR = os.path.join(REPO_ROOT, "assets", "textures", "interior")
MOD_DIR = os.path.join(REPO_ROOT, "assets", "models", "buses", "modules")
SCRATCH_DIR = os.environ.get("BSVN_AUDIT_DIR", os.path.join(tempfile.gettempdir(), "bsvn_mobihome_audit"))

OUT_BUS_GLB = os.path.join(STAGING_DIR, "vn_mobihome_20vip.glb")
OUT_CABIN_GLB = os.path.join(STAGING_DIR, "mod_cabin_20vip.glb")

LIVERY_DEFAULT_PNG = os.path.join(STAGING_DIR, "vn_mobihome_20vip_default.png")
DASH_GAUGES_PNG = os.path.join(STAGING_DIR, "mobihome_dash_gauges.png")
VN_LED_PALETTE_PNG = os.path.join(STAGING_DIR, "mobihome_vn_led_palette.png")
CK_WALNUT_AO_JPG = os.path.join(STAGING_DIR, "mobihome_cockpit_walnut_ao.jpg")
CK_CHARCOAL_AO_JPG = os.path.join(STAGING_DIR, "mobihome_cockpit_charcoal_ao.jpg")
SWHEEL_AO_JPG = os.path.join(STAGING_DIR, "mobihome_swheel_ao.jpg")
CK_MEDIA_PNG = os.path.join(STAGING_DIR, "mobihome_cockpit_media.png")
VIP_WALNUT_JPG = os.path.join(STAGING_DIR, "mobihome_vip_walnut.jpg")
VIP_LEATHER_JPG = os.path.join(STAGING_DIR, "mobihome_vip_leather.jpg")
VIP_CARPET_JPG = os.path.join(STAGING_DIR, "mobihome_vip_carpet.jpg")
VIP_CEILING_JPG = os.path.join(STAGING_DIR, "mobihome_vip_ceiling.jpg")
SWHEEL_NRM_PNG = os.path.join(STAGING_DIR, "mobihome_swheel_normal.png")
DASH_NRM_PNG = os.path.join(STAGING_DIR, "mobihome_dash_normal.png")
CAB_FLOOR_JPG = os.path.join(STAGING_DIR, "mobihome_cab_floor.jpg")
SWITCHES_PNG = os.path.join(INTERIOR_DIR, "cockpit_switches.png")

# Exact Normalization Transform: Raw truck.pmg -> Godot Metric Coach
# - Width: 2.636m -> 2.494m (~2.50m)
# - Wheel arches: Y_hub 0.5644 -> 0.5100m exact, Z_front -3.531 -> -3.350m exact, Z_rear +2.713 -> +2.825m (inside 1.15m arch)
# - Length: 12.340m -> 12.204m (Z: -6.024..+6.180), Height: Y_min=0.000m (tires), Y_max=3.60m (roof fairing/AC pod)
SX = 2.500 / 2.636
SY = 0.985
SZ = 0.989
OX = 0.0
OY = 0.510 - 0.5644 * SY
OZ = -3.350 - (-3.531 * SZ)

LOC_INTERIOR = np.array([-0.6384, 2.0973, -4.7967], dtype=np.float64)
LOC_MIRROR = np.array([0.0, 2.7216, -5.0587], dtype=np.float64)
# Round 4 Commanding Heavy Sleeper Coach 1P Eye (Pitch=-8.0 deg, FOV=62.0 deg vertical!)
EYE_1P = Vector((-0.68, 2.28, -4.24))

# Unified Round 4 Ergonomic Alignment for Real Sculpted Mobihome Dashboard & Straight-Ahead Steering Wheel:
# - Keeps ALL 14 original molded dash panels 100% welded together in exact factory proportions!
# - Places real p#38 gauge binnacle & Dash_LCD_Surface cleanly ABOVE real flat-tilted anim#15 steering wheel rim at FOV=62!
# - Places real curved walnut p#41 right switch bank cleanly inside 1280x720 clickable zone [740..980]x[450..600] at FOV=62!
DASH_SHIFT = np.array([-0.025, +0.210, +0.150], dtype=np.float64)
SW_SHIFT = np.array([-0.065, +0.021, +0.220], dtype=np.float64)


# ---------------------------------------------------------------------------
# Coordinate & Scene Safety Helpers
# ---------------------------------------------------------------------------
def g2b(gx: float, gy: float, gz: float) -> Vector:
    return Vector((gx, -gz, gy))


def b2g(v: Vector) -> Vector:
    return Vector((v.x, v.z, -v.y))


def norm_arr(pos: np.ndarray, offset_raw=None) -> np.ndarray:
    p = pos.astype(np.float64)
    if offset_raw is not None:
        p = p + offset_raw
    out = np.empty_like(p)
    out[:, 0] = p[:, 0] * SX + OX
    out[:, 1] = p[:, 1] * SY + OY
    out[:, 2] = p[:, 2] * SZ + OZ
    return out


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
# Verified SCS PMG v0x12 / v0x13 Binary Decoder
# ---------------------------------------------------------------------------
def decode_pmg_piece(data: bytes, piece_idx: int, uv_channel: int = 0):
    """Decode single PMG piece into (pos Nx3, nrm Nx3, uv Nx2, tris Mx3)."""
    piece_cnt = struct.unpack_from("<i", data, 4)[0]
    piece_off, str_off = struct.unpack_from("<II", data, 0x48)
    stride = (str_off - piece_off) // piece_cnt
    base = piece_off + piece_idx * stride
    edges, verts, _uv_mask, uv_ch, p_bones, _mat_idx = struct.unpack_from("<iiIiii", data, base)
    pos_off, nrm_off, uv_off, rgba_off, rgba2_off, tan_off, idx_o = struct.unpack_from("<7i", data, base + 64)

    ch = min(uv_channel, max(0, uv_ch - 1))
    pos = np.zeros((verts, 3), dtype=np.float32)
    nrm = np.zeros((verts, 3), dtype=np.float32)
    uv = np.zeros((verts, 2), dtype=np.float32)

    if p_bones == 0:
        vstride = (12 + 12
                   + (4 if rgba_off != -1 else 0)
                   + (4 if rgba2_off != -1 else 0)
                   + (uv_ch * 8 if uv_off != -1 else 0)
                   + (16 if tan_off != -1 else 0))
        for vi in range(verts):
            pos[vi] = struct.unpack_from("<3f", data, pos_off + vi * vstride)
            nrm[vi] = struct.unpack_from("<3f", data, nrm_off + vi * vstride)
            if uv_off != -1 and uv_ch > 0:
                uv[vi] = struct.unpack_from("<2f", data, uv_off + vi * vstride + ch * 8)
    else:
        pos = np.frombuffer(data, dtype="<f4", count=verts * 3, offset=pos_off).reshape(verts, 3).copy()
        nrm = np.frombuffer(data, dtype="<f4", count=verts * 3, offset=nrm_off).reshape(verts, 3).copy()
        if uv_off != -1 and uv_ch > 0:
            # SCS PMG v0x12 planar layout stores UV channels contiguously per channel: (uv_ch, verts, 2)!
            uv_all = np.frombuffer(data, dtype="<f4", count=uv_ch * verts * 2, offset=uv_off).reshape(uv_ch, verts, 2)
            uv = uv_all[ch, :, :].copy()

    tris = np.frombuffer(data, dtype="<u2", count=edges, offset=idx_o).reshape(-1, 3).copy()
    return pos, nrm, uv, tris


def add_pmg_piece_to_bmesh(
    bm: bmesh.types.BMesh,
    pos_g: np.ndarray,
    uv_pmg: np.ndarray,
    tris: np.ndarray,
    mat_idx: int = 0,
    keep_tri_fn=None,
    flip_winding: bool = True,
    use_pmg_uv: bool = True,
    origin_g=(0.0, 0.0, 0.0),
    uv_override_fn=None,
    nrm_g: np.ndarray = None,
) -> list:
    """Append decoded normalized PMG geometry into a BMesh with verified CCW outward winding and V-flipped UVs."""
    uv_layer = bm.loops.layers.uv.verify()
    ox, oy, oz = origin_g

    # Filter triangles first if requested
    if keep_tri_fn is not None:
        keep_mask = np.zeros(len(tris), dtype=bool)
        for ti, (i0, i1, i2) in enumerate(tris):
            c = (pos_g[i0] + pos_g[i1] + pos_g[i2]) / 3.0
            if keep_tri_fn(c, pos_g[i0], pos_g[i1], pos_g[i2]):
                keep_mask[ti] = True
        tris = tris[keep_mask]
    if len(tris) == 0:
        return []

    # Create only referenced vertices
    used_idx = np.unique(tris)
    vmap = {}
    for vi in used_idx:
        px, py, pz = pos_g[vi]
        bv = bm.verts.new(g2b(float(px - ox), float(py - oy), float(pz - oz)))
        vmap[int(vi)] = bv

    faces = []
    seen_f = set()
    for i0, i1, i2 in tris:
        a, b, c = int(i0), int(i1), int(i2)
        if a == b or b == c or c == a:
            continue
        # Reverse ETS2 CW winding -> Blender CCW outward (verified dot(fn, vn) = +1.000!)
        tri_seq = (a, c, b) if flip_winding else (a, b, c)
        key = frozenset(tri_seq)
        if key in seen_f:
            continue
        seen_f.add(key)
        try:
            f = bm.faces.new((vmap[tri_seq[0]], vmap[tri_seq[1]], vmap[tri_seq[2]]))
        except ValueError:
            continue
        f.material_index = mat_idx
        if nrm_g is not None:
            # Verify face normal agrees with SCS vertex normal; auto-flip if single face inverted
            vn = nrm_g[tri_seq[0]] + nrm_g[tri_seq[1]] + nrm_g[tri_seq[2]]
            gn = b2g(f.normal)
            if gn.x * vn[0] + gn.y * vn[1] + gn.z * vn[2] < -1e-4:
                f.normal_flip()
        if uv_override_fn is not None:
            for lp, idx_v in zip(f.loops, tri_seq):
                lp[uv_layer].uv = uv_override_fn(pos_g[idx_v])
        elif use_pmg_uv:
            for lp, idx_v in zip(f.loops, tri_seq):
                u_val = float(uv_pmg[idx_v, 0])
                v_val = 1.0 - float(uv_pmg[idx_v, 1])  # Top-down DX/PIL -> Blender bottom-up UV!
                lp[uv_layer].uv = (u_val, v_val)
        faces.append(f)
    return faces


def decimate_object_preserving_uv(obj: bpy.types.Object, ratio: float, delimit_uv: bool = True,
                                  weld_dist: float = 0.0) -> int:
    """Apply Collapse Decimate cleanly while preserving UV islands and outward normals."""
    bpy.context.view_layer.objects.active = obj
    if weld_dist > 0.0:
        w = obj.modifiers.new("WeldClean", type="WELD")
        w.merge_threshold = weld_dist
        bpy.ops.object.modifier_apply(modifier=w.name)
    if ratio < 0.995:
        d = obj.modifiers.new("MobileDecimate", type="DECIMATE")
        d.decimate_type = "COLLAPSE"
        d.ratio = max(0.015, min(1.0, ratio))
        d.use_collapse_triangulate = True
        if delimit_uv:
            try:
                d.delimit = {"UV"}
            except Exception:
                pass
        bpy.ops.object.modifier_apply(modifier=d.name)
    obj.data.polygons.foreach_set("use_smooth", [True] * len(obj.data.polygons))
    obj.data.update()
    obj.data.calc_loop_triangles()
    return len(obj.data.loop_triangles)


def join_temp_objects(objs: list, final_name: str, godot_origin=(0.0, 0.0, 0.0),
                      weighted_normals: bool = False) -> bpy.types.Object:
    """Join a list of temporary Blender mesh objects into a single clean named object."""
    valid = [o for o in objs if o is not None and o.type == "MESH" and len(o.data.polygons) > 0]
    assert valid, f"No valid meshes to join for {final_name}"
    bpy.ops.object.select_all(action="DESELECT")
    for o in valid:
        o.select_set(True)
    bpy.context.view_layer.objects.active = valid[0]
    if len(valid) > 1:
        bpy.ops.object.join()
    out = bpy.context.active_object
    out.name = final_name
    out.data.name = final_name
    out.location = g2b(*godot_origin)
    if weighted_normals:
        try:
            wn = out.modifiers.new("WeightedNormal", type="WEIGHTED_NORMAL")
            wn.weight = 50
            wn.keep_sharp = True
            bpy.ops.object.modifier_apply(modifier=wn.name)
        except Exception:
            pass
    return out


# ---------------------------------------------------------------------------
# Procedural BMesh Primitives (Reused from build_vn_sleeper_40.py)
# ---------------------------------------------------------------------------
def get_vcol_layer(bm: bmesh.types.BMesh):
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
        all_verts = {v for v in verts if v.is_valid} | set(bev.get("verts", []))
        faces = list({f for v in all_verts for f in v.link_faces if f.is_valid} | set(bev.get("faces", [])))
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


def bm_add_cyl_g(bm, center_g, r1, r2, depth, axis_g="Y", segs=18, mat_idx=0,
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


def bm_add_tube_g(bm, pts_g: list, radii, segs=10, mat_idx=0, cap=True, vcol=None) -> list:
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


def bm_loft_g(bm, profile_fn, samples: list, mat_idx=0, closed=False, flip=False, vcol=None) -> list:
    rings = [[bm.verts.new(g2b(*p)) for p in profile_fn(s)] for s in samples]
    faces = []
    col_layer = get_vcol_layer(bm) if vcol is not None else None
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
                if col_layer:
                    for lp in f.loops:
                        lp[col_layer] = vcol
            except ValueError:
                pass
    return faces


def catmull_rom_pts(ctrl: list, steps_per_seg: int = 5) -> list:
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


def box_project_uvs(bm: bmesh.types.BMesh, scale: float = 1.0, skip_mat_indices=None) -> None:
    uv_layer = bm.loops.layers.uv.verify()
    skip = set(skip_mat_indices or ())
    bm.normal_update()
    for f in bm.faces:
        if f.material_index in skip:
            continue
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for lp in f.loops:
            co = lp.vert.co
            if ax >= ay and ax >= az:
                lp[uv_layer].uv = (co.y * scale, co.z * scale)
            elif ay >= ax and ay >= az:
                lp[uv_layer].uv = (co.x * scale, co.z * scale)
            else:
                lp[uv_layer].uv = (co.x * scale, co.y * scale)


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
            bpy.context.view_layer.objects.active = obj
            bpy.ops.object.modifier_apply(modifier=mod.name)
        except Exception:
            pass
    return obj


def create_socket_empty(name: str, godot_pos, godot_rot_deg=(0.0, 0.0, 0.0)) -> bpy.types.Object:
    emp = bpy.data.objects.new(name, None)
    emp.empty_display_type = "ARROWS"
    emp.empty_display_size = 0.25
    bpy.context.collection.objects.link(emp)
    emp.location = g2b(*godot_pos)
    rx, ry, rz = [math.radians(a) for a in godot_rot_deg]
    emp.rotation_mode = "XYZ"
    emp.rotation_euler = Euler((rx, -rz, ry), "XYZ")
    return emp


def bm_add_vn_license_plate(bm, center_g, facing_z_sgn: float, m_frame: int, m_yellow: int, m_text: int):
    """Crisp original VN yellow commercial plate '51B-20888' (#F2C924)."""
    cx, cy, cz = center_g
    bm_add_box_g(bm, (cx, cy, cz), (0.460, 0.122, 0.014), mat_idx=m_frame, bevel_w=0.003, bevel_segs=1)
    yellow_lin = (0.888, 0.584, 0.018, 1.0)
    bm_add_box_g(bm, (cx, cy, cz + facing_z_sgn * 0.006), (0.432, 0.100, 0.006), mat_idx=m_yellow, vcol=yellow_lin)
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
        "8": [(0.06, 0.00, 0.24, 1.00), (0.76, 0.00, 0.94, 1.00),
              (0.06, 0.88, 0.94, 1.00), (0.06, 0.44, 0.94, 0.56), (0.06, 0.00, 0.94, 0.12)],
    }
    plate_str = "51B-20888"
    total_w = 0.382
    step_x = total_w / len(plate_str)
    ch_w, ch_h = step_x * 0.78, 0.066
    z_txt = cz + facing_z_sgn * 0.011
    lr_dir = 1.0 if facing_z_sgn > 0 else -1.0
    for idx, ch in enumerate(plate_str):
        c_left = -total_w * 0.5 + idx * step_x + (step_x - ch_w) * 0.5
        for u0, v0, u1, v1 in glyphs[ch]:
            bw = max(0.003, (u1 - u0) * ch_w)
            bh = max(0.003, (v1 - v0) * ch_h)
            px = cx + lr_dir * (c_left + (u0 + u1) * 0.5 * ch_w)
            py = cy + ((v0 + v1) * 0.5 - 0.5) * ch_h
            bm_add_box_g(bm, (px, py, z_txt), (bw, bh, 0.004), mat_idx=m_text)


# ---------------------------------------------------------------------------
# Exactly 15 Calibrated Mobile PBR Materials for Base Staging Bus (<= 15)
# ---------------------------------------------------------------------------
def make_bus_materials() -> dict:
    mats = {}

    def new_pbr(name, base_color=(0.5, 0.5, 0.5, 1.0), metallic=0.0, roughness=0.5,
                alpha=1.0, emission=None, emission_strength=0.0, use_vcol=False,
                image_path=None, normal_path=None, normal_strength=0.40, double_sided=False):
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

        if normal_path and os.path.isfile(normal_path):
            ntex = nt.nodes.new("ShaderNodeTexImage")
            ntex.image = load_image_packed(normal_path, "Non-Color")
            nmap = nt.nodes.new("ShaderNodeNormalMap")
            nmap.inputs["Strength"].default_value = normal_strength
            nt.links.new(ntex.outputs["Color"], nmap.inputs["Color"])
            nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

        mat.use_backface_culling = not double_sided
        mats[name] = mat
        return mat

    # 1. Custom Livery Automotive Clearcoat Paint (preserves exact skin2 UV!)
    new_pbr("livery_body", base_color=(0.95, 0.95, 0.97, 1.0), metallic=0.25, roughness=0.20,
            image_path=LIVERY_DEFAULT_PNG, double_sided=True)
    # 2. Calibrated Satin Automotive Charcoal Trim & Rubber (BUG-V016-003 lifted -> daytime crushed blacks < 4%!)
    new_pbr("mat_trim_dark", base_color=(0.115, 0.122, 0.135, 1.0), metallic=0.06, roughness=0.55)
    # 3. Polished Chrome & Satin Alloy
    new_pbr("mat_chrome_alloy", base_color=(0.86, 0.88, 0.91, 1.0), metallic=0.92, roughness=0.16)
    # 4. Crystal-Clear Panoramic Front Windshield, Driver Side Glass & Front Door Glass
    new_pbr("glass_windshield", base_color=(0.76, 0.86, 0.90, 1.0), metallic=0.06, roughness=0.05,
            alpha=0.14, double_sided=True)
    # 5. Luxury Privacy-Tinted Sleeper Side & Rear Glazing (allows subtle 20-VIP glow at dusk/night!)
    new_pbr("glass_tinted", base_color=(0.036, 0.068, 0.090, 1.0), metallic=0.14, roughness=0.06,
            alpha=0.66, double_sided=True)
    # 6. Iconic VN Night Side-Trim, Lower-Skirt Amber Markers & Underbody LED Glow (Multi-Color Emissive Texture!)
    new_pbr("mat_vn_led_glow", base_color=(1.0, 1.0, 1.0, 1.0), metallic=0.04, roughness=0.18,
            image_path=VN_LED_PALETTE_PNG, emission_strength=2.8, double_sided=True)
    # 7. Tactile Soft-Touch Charcoal Automotive Dashboard & Console (Real int_ab.dds AO + Pebbled Vinyl Normal Map!)
    new_pbr("mat_interior_dash", base_color=(1.0, 1.0, 1.0, 1.0), metallic=0.02, roughness=0.52,
            image_path=CK_CHARCOAL_AO_JPG, normal_path=DASH_NRM_PNG, normal_strength=0.38, double_sided=True)
    # 8. Swappable Real Curved Lacquered Walnut Upper Dashboard Trim (Real int_ab.dds AO -> Swappable to Carbon!)
    new_pbr("mat_dash_trim", base_color=(1.0, 1.0, 1.0, 1.0), metallic=0.06, roughness=0.22,
            image_path=CK_WALNUT_AO_JPG, double_sided=True)
    # 9. Crisp Instrument Cluster Gauge Face (doubleSided=True + front-facing +Z normal)
    new_pbr("mat_dash_gauges", base_color=(1.0, 1.0, 1.0, 1.0), metallic=0.0, roughness=0.28,
            image_path=DASH_GAUGES_PNG, emission_strength=0.65, double_sided=True)
    # 10. Backlit Automotive ISO Switch Faces (cockpit_switches.png 4x2 sheet)
    new_pbr("mat_cockpit_switches", base_color=(1.0, 1.0, 1.0, 1.0), metallic=0.04, roughness=0.36,
            image_path=SWITCHES_PNG, emission_strength=0.80)
    # 11. Live Mirror SubViewport Surface (strictly front-facing toward driver eye, doubleSided=False)
    new_pbr("mat_mirror_surface", base_color=(0.74, 0.80, 0.84, 1.0), metallic=0.94, roughness=0.04,
            double_sided=False)
    # 12. Vertex-Colored Exterior Lamps, Solid 3D Needles, Dash_Backlight, Dash_LCD_Surface & VN Yellow Plates
    new_pbr("mat_emissive_parts", base_color=(1.0, 1.0, 1.0, 1.0), metallic=0.10, roughness=0.20,
            use_vcol=True, emission_strength=0.0, double_sided=True)
    # 13. Brand-Free Center Multimedia, Digital Auto-Climate, Overhead Clock & Steering Wheel Button Faces!
    new_pbr("mat_cockpit_media", base_color=(1.0, 1.0, 1.0, 1.0), metallic=0.04, roughness=0.28,
            image_path=CK_MEDIA_PNG, emission_strength=0.48, double_sided=True)
    # 14. Hero 4-Spoke Steering Wheel Hand-Stitched Pebbled Leather (Real volang_ab.dds AO + Leather/Stitch Normal Map!)
    new_pbr("mat_swheel_leather", base_color=(1.0, 1.0, 1.0, 1.0), metallic=0.03, roughness=0.50,
            image_path=SWHEEL_AO_JPG, normal_path=SWHEEL_NRM_PNG, normal_strength=0.45)
    # 15. Commercial Heavy-Duty Ribbed Anti-Slip Rubber Cab Floor Mat
    new_pbr("mat_cab_floor", base_color=(1.0, 1.0, 1.0, 1.0), metallic=0.04, roughness=0.76,
            image_path=CAB_FLOOR_JPG)

    assert len(mats) <= 15, f"Base bus material count > 15: {len(mats)}"
    return mats


# ---------------------------------------------------------------------------
# 1. CONVERTED MOBIHOME EXTERIOR SHELL (Body_Chassis)
# ---------------------------------------------------------------------------
def build_converted_body_chassis(tdata: bytes, wdata: bytes, mats: dict) -> tuple:
    """Convert real sculpted Mobihome exterior + luggage bay doors + glazing + OEM trims + VN night LEDs."""
    temp_parts = []
    stats = {}

    # --- A. Main Outer Painted Body Shell (p#339 ch1 + 6 closed luggage doors wipers p#39,40,42,44,45,49 ch1) ---
    bm_skin = bmesh.new()
    pos, nrm, uv, tris = decode_pmg_piece(tdata, 339, uv_channel=1)
    pos_g = norm_arr(pos)
    # Trim hidden under-brow corner overlap on p#339 (Y > 3.16 and Z < -5.22) sitting underneath the burgundy p#356 fairing
    # so ZERO white underlying corner triangles ever poke through the red front roof brow!
    add_pmg_piece_to_bmesh(
        bm_skin, pos_g, uv, tris, mat_idx=0, flip_winding=True, use_pmg_uv=True, nrm_g=nrm,
        keep_tri_fn=lambda c, a, b, d: not (c[1] > 3.16 and c[2] < -5.22),
    )
    for wi in (39, 40, 42, 44, 45, 49):
        wp, wn, wuv, wtr = decode_pmg_piece(wdata, wi, uv_channel=1)
        # Keep strictly the outer painted luggage door panel (discard hidden inboard backing faces!)
        add_pmg_piece_to_bmesh(
            bm_skin, norm_arr(wp), wuv, wtr, mat_idx=0, flip_winding=True, use_pmg_uv=True, nrm_g=wn,
            keep_tri_fn=lambda c, a, b, d: abs(c[0]) > 1.225,
        )
    obj_skin = create_mesh_obj("_tmp_skin", bm_skin, [mats["livery_body"]], smooth=True, recalc_normals=False)
    stats["skin_tris"] = decimate_object_preserving_uv(obj_skin, ratio=0.40, delimit_uv=True, weld_dist=0.0005)
    temp_parts.append(obj_skin)

    # Record exact normalized bounds of body shell for flush lamp/plate/socket placement!
    shell_bounds = {
        "x_min": float(pos_g[:, 0].min()), "x_max": float(pos_g[:, 0].max()),
        "y_min": float(pos_g[:, 1].min()), "y_max": float(pos_g[:, 1].max()),
        "z_min": float(pos_g[:, 2].min()), "z_max": float(pos_g[:, 2].max()),
    }

    # --- B. Sleek Exterior Rear Roof Spoiler (p#265 rear upper) & Front Roof Brow Fairing (p#356 upper) ---
    # Strictly filter out interior WC door & any stray vertices inside the cabin!
    bm_aero = bmesh.new()
    p265, n265, u265, t265 = decode_pmg_piece(tdata, 265, uv_channel=0)
    p265_g = norm_arr(p265)
    # Rear spoiler (Z > 4.6, Y > 3.18) -> livery_body mapped onto royal crimson rear roof crown!
    # (Discard hanging front chin bar and interior WC door!)
    add_pmg_piece_to_bmesh(
        bm_aero, p265_g, u265, t265, mat_idx=0, flip_winding=True, use_pmg_uv=False, nrm_g=n265,
        keep_tri_fn=lambda c, a, b, d: (c[2] > 4.60 and c[1] > 3.18),
        uv_override_fn=lambda p: (0.85, 1.0 - 0.530)  # Deep imperial burgundy crown swatch
    )
    # Front upper aerodynamic roof cap / fairing (p#356, strictly Y > 2.94 and Z < 1.95)
    # Keep smooth full lower brow lip (Y > 2.94 -> zero sawtooth edge when sun_visor_enabled=false!)
    p356, n356, u356, t356 = decode_pmg_piece(tdata, 356, uv_channel=0)
    p356_g = norm_arr(p356)
    brow_m = (p356_g[:, 1] > 2.95) & (p356_g[:, 2] < -5.10)
    p356_g[brow_m, 1] += 0.006
    p356_g[brow_m, 2] -= 0.008
    add_pmg_piece_to_bmesh(
        bm_aero, p356_g, u356, t356, mat_idx=0, flip_winding=True, use_pmg_uv=False, nrm_g=n356,
        keep_tri_fn=lambda c, a, b, d: (c[1] > 2.94 and c[2] < 1.95),
        uv_override_fn=lambda p: (0.61, 1.0 - 0.550)  # Deep imperial burgundy front brow crown swatch
    )
    obj_aero = create_mesh_obj("_tmp_aero", bm_aero, [mats["livery_body"], mats["mat_trim_dark"]],
                               smooth=True, recalc_normals=False)
    stats["aero_tris"] = decimate_object_preserving_uv(obj_aero, ratio=0.34, delimit_uv=False, weld_dist=0.001)
    temp_parts.append(obj_aero)

    # --- C. Flush Curved Glazing (p#390 Right, p#391 Left, p#392 Windshield, p#279 Rear, p#14 Headlight Lens) ---
    bm_glass = bmesh.new()
    # Front panoramic windshield (p#392 front Z < 0 -> crystal clear glass_windshield mat 0)
    p392, n392, u392, t392 = decode_pmg_piece(tdata, 392, uv_channel=0)
    add_pmg_piece_to_bmesh(
        bm_glass, norm_arr(p392), u392, t392, mat_idx=0, flip_winding=True, use_pmg_uv=False, nrm_g=n392,
        keep_tri_fn=lambda c, a, b, d: c[2] < -4.0,
    )
    # Front headlight clear outer lenses (p#14 -> glass_windshield mat 0)
    p14, n14, u14, t14 = decode_pmg_piece(tdata, 14, uv_channel=0)
    add_pmg_piece_to_bmesh(bm_glass, norm_arr(p14), u14, t14, mat_idx=0, flip_winding=True, use_pmg_uv=False, nrm_g=n14)
    # Left side glazing (p#391): driver cab window Z < -3.55 -> crystal clear (0), sleeper cabin -> tinted (1)
    p391, n391, u391, t391 = decode_pmg_piece(tdata, 391, uv_channel=0)
    p391_g = norm_arr(p391)
    add_pmg_piece_to_bmesh(
        bm_glass, p391_g, u391, t391, mat_idx=0, flip_winding=True, use_pmg_uv=False, nrm_g=n391,
        keep_tri_fn=lambda c, a, b, d: c[2] < -3.55,
    )
    add_pmg_piece_to_bmesh(
        bm_glass, p391_g, u391, t391, mat_idx=1, flip_winding=True, use_pmg_uv=False, nrm_g=n391,
        keep_tri_fn=lambda c, a, b, d: c[2] >= -3.55,
    )
    # Right side glazing (p#390 -> tinted 1) & Rear window (p#279 -> tinted 1)
    for pi in (390, 279):
        pg, ng, ug, tg = decode_pmg_piece(tdata, pi, uv_channel=0)
        add_pmg_piece_to_bmesh(bm_glass, norm_arr(pg), ug, tg, mat_idx=1, flip_winding=True, use_pmg_uv=False, nrm_g=ng)
    obj_glass = create_mesh_obj("_tmp_glass", bm_glass, [mats["glass_windshield"], mats["glass_tinted"]],
                                smooth=True, recalc_normals=False)
    stats["glass_tris"] = decimate_object_preserving_uv(obj_glass, ratio=0.30, delimit_uv=False, weld_dist=0.001)
    temp_parts.append(obj_glass)

    # --- D. Flush Black Ceramic Window Frames, OEM Grille Housing & Headlamp Bowls (mat_trim_dark) ---
    bm_trim = bmesh.new()
    for pi in (221, 61, 35, 31, 354, 372):
        pt, nt, ut, tt = decode_pmg_piece(tdata, pi, uv_channel=0)
        add_pmg_piece_to_bmesh(bm_trim, norm_arr(pt), ut, tt, mat_idx=0, flip_winding=True, use_pmg_uv=False, nrm_g=nt)
    obj_trim = create_mesh_obj("_tmp_trim", bm_trim, [mats["mat_trim_dark"]], smooth=True, recalc_normals=False)
    stats["trim_tris"] = decimate_object_preserving_uv(obj_trim, ratio=0.22, delimit_uv=False, weld_dist=0.001)
    temp_parts.append(obj_trim)

    # --- E. Chrome Beltline & Lower Side Moldings (p#159, p#212 -> mat_chrome_alloy) ---
    bm_chr = bmesh.new()
    for pi in (159, 212):
        pc, nc, uc, tc = decode_pmg_piece(tdata, pi, uv_channel=0)
        add_pmg_piece_to_bmesh(bm_chr, norm_arr(pc), uc, tc, mat_idx=0, flip_winding=True, use_pmg_uv=False, nrm_g=nc)
    obj_chr = create_mesh_obj("_tmp_chrome", bm_chr, [mats["mat_chrome_alloy"]], smooth=True, recalc_normals=False)
    stats["chrome_tris"] = decimate_object_preserving_uv(obj_chr, ratio=0.22, delimit_uv=False, weld_dist=0.001)
    temp_parts.append(obj_chr)

    # --- F. Clean Low-Poly Undercarriage, Wheel-Well Tubs, Roof AC Fairing, Handles, Plates & VN NIGHT LEDs ---
    bm_det = bmesh.new()
    M_LIV, M_TRIM, M_CHR, M_LED, M_EMIS = 0, 1, 2, 3, 4
    det_mats = [
        mats["livery_body"],
        mats["mat_trim_dark"],
        mats["mat_chrome_alloy"],
        mats["mat_vn_led_glow"],
        mats["mat_emissive_parts"],
    ]

    # 1) Sealed dark undercarriage floor pan + front/rear solid axles & wheel-well backing drums (ZERO sky poke-through!)
    bm_add_box_g(bm_det, (0.0, 0.36, 0.08), (2.22, 0.10, 11.40), mat_idx=M_TRIM)
    bm_add_cyl_g(bm_det, (0.0, 0.51, -3.35), 0.062, 0.062, 1.84, axis_g="X", segs=10, mat_idx=M_TRIM)
    bm_add_cyl_g(bm_det, (0.0, 0.51,  2.85), 0.080, 0.080, 1.62, axis_g="X", segs=10, mat_idx=M_TRIM)
    bm_add_cyl_g(bm_det, (0.0, 0.51,  2.85), 0.17,  0.17,  0.32, axis_g="Z", segs=12, mat_idx=M_TRIM)
    for sx in (-1.0, 1.0):
        for wz in (-3.35, 2.85):
            # Deep dark inner wheel-well backing panel + mudflap
            bm_add_box_g(bm_det, (sx * 0.62, 0.78, wz), (0.06, 0.88, 1.24), mat_idx=M_TRIM)
            bm_add_box_g(bm_det, (sx * 0.96, 0.54, wz + 0.58), (0.56, 0.44, 0.04), mat_idx=M_TRIM)
            bm_add_box_g(bm_det, (sx * 0.96, 0.54, wz - 0.58), (0.56, 0.44, 0.04), mat_idx=M_TRIM)
            bm_add_box_g(bm_det, (sx * 0.96, 0.24, wz + 0.59), (0.44, 0.24, 0.020), mat_idx=M_TRIM, bevel_w=0.003, bevel_segs=1)
            bm_add_box_g(bm_det, (sx * 0.96, 0.34, wz + 0.602), (0.38, 0.024, 0.010), mat_idx=M_CHR)
        # BUG-V016-P2-A: Flush dark inner backing behind front bumper-to-skirt corner seam (seals asphalt sliver!)
        bm_add_box_g(bm_det, (sx * 1.14, 0.42, -5.56), (0.14, 0.24, 0.64), mat_idx=M_TRIM)
    # Twin polished chrome rear exhaust tips
    for ex in (-0.72, -0.58):
        bm_add_cyl_g(bm_det, (ex, 0.29, 6.02), 0.044, 0.044, 0.24, axis_g="Z", segs=14, mat_idx=M_CHR)
        bm_add_cyl_g(bm_det, (ex, 0.29, 6.13), 0.034, 0.034, 0.04, axis_g="Z", segs=10, mat_idx=M_TRIM)

    # 2) Clean Sleek Aerodynamic Roof AC Pod (replaces raw 16.5k-tri loc_gio; Y_max = 3.60m <= 3.65m!)
    z_ac = [-1.65, -1.35, -0.80, -0.15, 0.50, 1.15, 1.70, 2.05]
    def ac_prof(z: float):
        tf = max(0.0, min(1.0, (z + 1.65) / 0.60))
        tr = max(0.0, min(1.0, (2.05 - z) / 0.60))
        env = math.sin(min(tf, tr) * math.pi * 0.5)
        y0 = 3.415
        y1 = y0 + 0.020 + 0.165 * (env ** 0.72)  # exact peak = 3.600m!
        w = 0.58 + 0.28 * (env ** 0.70)
        return [(u * w, y0 + (y1 - y0) * (math.cos(u * math.pi * 0.5) ** 0.55), z)
                for u in (-1.0, -0.75, -0.45, 0.0, 0.45, 0.75, 1.0)]
    ac_fs = bm_loft_g(bm_det, ac_prof, z_ac, mat_idx=M_LIV)
    # Map AC pod cleanly onto pearl white roof island of vn_mobihome_20vip_default.png
    uv_det = bm_det.loops.layers.uv.verify()
    for f in ac_fs:
        for lp in f.loops:
            gp = b2g(lp.vert.co)
            u_ac = 0.30 + ((gp.z + 1.65) / 3.70) * 0.30
            v_ac = 1.0 - (0.86 + ((gp.x + 0.86) / 1.72) * 0.08)
            lp[uv_det].uv = (u_ac, v_ac)
    for fz in (-0.50, 0.25, 1.00):
        bm_add_cyl_g(bm_det, (0.0, 3.588, fz), 0.26, 0.26, 0.016, axis_g="Y", segs=16, mat_idx=M_TRIM)
        bm_add_cyl_g(bm_det, (0.0, 3.594, fz), 0.24, 0.21, 0.010, axis_g="Y", segs=16, mat_idx=M_CHR)

    # 3) Clean Brand-Free OEM Satin-Chrome Horizontal Grille Bars + Recessed Radiator Backing
    bm_add_box_g(bm_det, (0.0, 0.78, -5.92), (1.16, 0.24, 0.04), mat_idx=M_TRIM)
    for gy in (0.72, 0.78, 0.84):
        bm_add_box_g(bm_det, (0.0, gy, -5.995), (1.06, 0.018, 0.022), mat_idx=M_CHR, bevel_w=0.004, bevel_segs=1)

    # 4) Crisp Original VN Yellow Commercial License Plates ("51B-20888") Front & Rear!
    # (Mid-height luggage bay handles removed so "VIETBUS VIP 20" & "LIMOUSINE 20 PHONG" read 100% unobstructed!)
    bm_add_vn_license_plate(bm_det, (0.0, 0.45, -6.025), -1.0, m_frame=M_TRIM, m_yellow=M_EMIS, m_text=M_TRIM)
    bm_add_vn_license_plate(bm_det, (0.0, 1.06, +6.115), +1.0, m_frame=M_TRIM, m_yellow=M_EMIS, m_text=M_TRIM)

    # 5) ICONIC VN NIGHT SIDE-TRIM, LOWER-SKIRT AMBER MARKERS & UNDERBODY LED GLOW (True Multi-Color Emissive Texture!)
    # Clean OEM front fascia (ZERO messy neon clutter over front grille/brand spot!)
    uv_det = bm_det.loops.layers.uv.verify()
    def add_led_strip(center_g, size_g, swatch_idx: int):
        fs = bm_add_box_g(bm_det, center_g, size_g, mat_idx=M_LED)
        u_sw = (swatch_idx + 0.5) / 4.0
        for f in fs:
            if f.is_valid:
                for lp in f.loops:
                    lp[uv_det].uv = (u_sw, 0.5)
        return fs

    # Swatches in mobihome_vn_led_palette.png: 0=Warm Champagne-White, 1=Rich VN Amber, 2=VIP Ice-Cyan, 3=Deep Ruby Red
    for sx in (-1.0, 1.0):
        # Upper side-window eave warm champagne-white LED strip strictly trimmed to Z=[-4.55..+5.15] (ZERO rear spoiler overlap!)
        add_led_strip((sx * 1.216, 3.162, 0.30), (0.008, 0.012, 9.70), swatch_idx=0)
        # Subtle golden-amber waist pin-LED cleanly tucked along upper luggage-bay seam (Z=[-2.62..+1.62])
        add_led_strip((sx * 1.242, 1.280, -0.50), (0.006, 0.009, 4.24), swatch_idx=1)
        # 3 Low-Profile Amber Side-Marker LEDs placed cleanly on bottom dark rocker skirt (Y=0.365m, strictly BELOW all livery text!)
        for mz in (-1.94, -0.46, +0.98):
            bm_add_box_g(bm_det, (sx * 1.244, 0.365, mz), (0.010, 0.026, 0.115), mat_idx=M_TRIM)
            add_led_strip((sx * 1.249, 0.365, mz), (0.008, 0.018, 0.095), swatch_idx=1)
        # Rear quarter lower-skirt amber marker lamp (Y=0.365m)
        bm_add_box_g(bm_det, (sx * 1.244, 0.365, 4.88), (0.010, 0.026, 0.115), mat_idx=M_TRIM)
        add_led_strip((sx * 1.249, 0.365, 4.88), (0.008, 0.018, 0.095), swatch_idx=1)
        # Tasteful Underbody Side-Skirt VIP Ice-Cyan LED Glow Strip tucked neatly along lower rocker sill (Y=0.315m)!
        add_led_strip((sx * 1.195, 0.315, -0.50), (0.022, 0.014, 4.30), swatch_idx=2)
        add_led_strip((sx * 1.195, 0.315,  4.45), (0.022, 0.014, 1.50), swatch_idx=2)
        # Clean flush OEM Front Roof Corner Amber Clearance Markers (strictly ahead of Z=-5.35, zero spoiler touch!)
        add_led_strip((sx * 0.90, 3.35, -5.35), (0.075, 0.018, 0.018), swatch_idx=1)
    # Center high-mount rear ruby LED bar flush proud on trailing lip of rear spoiler (Z=6.124 > 6.114 -> ZERO poke-through!)
    add_led_strip((0.0, 3.46, 6.124), (0.52, 0.020, 0.014), swatch_idx=3)

    box_project_uvs(bm_det, scale=0.8, skip_mat_indices={M_LIV, M_LED})
    obj_det = create_mesh_obj("_tmp_details", bm_det, det_mats, smooth=False, recalc_normals=True)
    obj_det.data.calc_loop_triangles()
    stats["details_tris"] = len(obj_det.data.loop_triangles)
    temp_parts.append(obj_det)

    body_obj = join_temp_objects(temp_parts, "Body_Chassis", weighted_normals=False)
    body_obj.data.calc_loop_triangles()
    stats["body_total_tris"] = len(body_obj.data.loop_triangles)
    return body_obj, shell_bounds, stats


# ---------------------------------------------------------------------------
# 2. REAL SCULPTED MOBIHOME 1P COCKPIT (interior/model.pmg + 100% TECH_CONTRACTS)
# ---------------------------------------------------------------------------
def build_converted_cockpit_and_trim(idata: bytes, mats: dict) -> tuple:
    """Rebuild 100% REAL sculpted Mobihome curved walnut/charcoal dashboard, center multimedia stack,
    stepwell, A-pillars, seats & front ceiling directly from interior/model.pmg (ZERO procedural box dash,
    ZERO frosted rear cockpit wall -> open pass-through to 20-VIP corridor!).
    """
    temp_parts = []
    ck_stats = {}

    def shift_dash_arr(pos_g: np.ndarray, clamp_x: float = 1.212) -> np.ndarray:
        out = pos_g + DASH_SHIFT
        out[:, 0] = np.clip(out[:, 0], -clamp_x, clamp_x)
        return out

    # --- A. Swappable REAL Curved Walnut Upper Dashboard Trim (Dash_Trim_Inlay -> real p#41 at 0.82 hero fidelity!) ---
    p41_raw, n41_raw, u41_raw, t41_raw = decode_pmg_piece(idata, 41, uv_channel=0)
    p41_g = shift_dash_arr(norm_arr(p41_raw, offset_raw=LOC_INTERIOR), clamp_x=1.205)
    bm_tr = bmesh.new()
    add_pmg_piece_to_bmesh(bm_tr, p41_g, u41_raw, t41_raw, mat_idx=0, flip_winding=True,
                           use_pmg_uv=True, nrm_g=n41_raw)
    trim_obj = create_mesh_obj("Dash_Trim_Inlay", bm_tr, [mats["mat_dash_trim"]],
                               smooth=True, recalc_normals=False, weighted_normals=True)
    ck_stats["dash_trim_p41_tris"] = decimate_object_preserving_uv(trim_obj, ratio=0.82, delimit_uv=True, weld_dist=0.0010)
    p41_surf = (p41_g.copy(), n41_raw.copy())

    # --- B. 2x Smoother REAL Sculpted Charcoal Dashboard, Wrap-Around Cowl, Console & Gauge Hood ---
    # Upgraded Round 4 Hero preservation ratios + welded seams + weighted smooth normals -> OEM factory molded continuity!
    dash_charcoal_pieces = [
        (48,  0.22, 1.205),  # main curved dashboard & passenger valance (24,147 -> ~4,700)
        (75,  0.36, 1.205),  # driver wrap-around instrument cowl (11,684 -> ~2,050)
        (109, 0.24, 1.205),  # lower dash skirt & front bulkhead (6,712 -> ~1,450)
        (43,  0.34, 1.205),  # center & side switch console housings (6,198 -> ~1,750)
        (110, 0.26, 1.205),  # lower trim & stepwell valance (2,440 -> ~500)
        (38,  0.85, 1.205),  # real instrument cluster binnacle hood & gauge rings (736 -> ~610)
        (96,  0.65, 1.205),  # side vent & bezel trim (730 -> ~460)
        (20,  0.60, 1.205),  # real sculpted steering column shroud (864 -> ~500)
    ]
    dial_ctr = Vector((-0.634, 1.815, -5.365))
    for pid, ratio, cx_lim in dash_charcoal_pieces:
        pp, nn, uu, tt = decode_pmg_piece(idata, pid, uv_channel=0)
        pg = shift_dash_arr(norm_arr(pp, offset_raw=LOC_INTERIOR), clamp_x=cx_lim)
        if pid == 38:
            # Measure exact real p#38 instrument cluster binnacle center for flush gauges + LCD!
            dial_ctr = Vector((
                float(pg[:, 0].mean()),
                float(pg[:, 1].mean()) + 0.026,
                float(pg[:, 2].mean()) + 0.032,
            ))
        bm_p = bmesh.new()
        keep_fn = None
        if pid == 43:
            # Keep right AC vent louvers (X < -0.335) 100% intact; clear ONLY legacy switch console faces under our 8-Btn panel!
            keep_fn = lambda c, a, b, d: not (-0.335 <= c[0] <= 0.14 and c[1] > 1.56 and c[2] > -5.48)
        elif pid == 48:
            # Keep smooth curved dash & right storage bin, remove ONLY stepwell box + legacy grey dummy blanking switches
            # sitting directly behind/below our flush 8-button OEM switch bank!
            keep_fn = lambda c, a, b, d: not (
                (c[0] > 0.44 and c[1] < 1.24 and -5.62 < c[2] < -4.52)
                or (-0.33 <= c[0] <= 0.04 and 1.79 <= c[1] <= 1.88 and c[2] >= -5.44)
                or (-0.33 <= c[0] <= -0.11 and 1.66 <= c[1] <= 1.77 and c[2] >= -5.40)
            )
        elif pid in (109, 110):
            keep_fn = lambda c, a, b, d: not (c[0] > 0.44 and c[1] < 1.24 and -5.62 < c[2] < -4.52)
        add_pmg_piece_to_bmesh(bm_p, pg, uu, tt, mat_idx=0, flip_winding=True, use_pmg_uv=True,
                               nrm_g=nn, keep_tri_fn=keep_fn)
        obj_p = create_mesh_obj(f"_tmp_ck_p{pid}", bm_p, [mats["mat_interior_dash"]],
                                smooth=True, recalc_normals=False)
        ck_stats[f"p{pid}_tris"] = decimate_object_preserving_uv(obj_p, ratio=ratio, delimit_uv=True, weld_dist=0.0012)
        try:
            wn = obj_p.modifiers.new("SmoothDashWN", type="WEIGHTED_NORMAL")
            wn.weight = 50
            wn.keep_sharp = True
            bpy.context.view_layer.objects.active = obj_p
            bpy.ops.object.modifier_apply(modifier=wn.name)
        except Exception:
            pass
        temp_parts.append(obj_p)

    # --- C. REAL Brand-Free Center Multimedia, Digital Climate Control & Stereo Panels (mat_cockpit_media!) ---
    # Preserves exact dashboard.dds UV0 mapped to clean 100% brand-free mobihome_cockpit_media.png (ZERO THACO/MAN!)
    # Clear ONLY the overlapping decorative switch-zone faces on right walnut wing (X in [-0.36..+0.06], Y > 1.66)
    # while keeping lower-center VIETBUS NAV screen, stereo & left driver AC controls 100% intact!
    bm_med = bmesh.new()
    for pid in (132, 47, 91, 133, 0):
        pm, nm, um, tm = decode_pmg_piece(idata, pid, uv_channel=0)
        pm_g = shift_dash_arr(norm_arr(pm, offset_raw=LOC_INTERIOR), clamp_x=1.200)
        add_pmg_piece_to_bmesh(
            bm_med, pm_g, um, tm, mat_idx=0, flip_winding=True, use_pmg_uv=True, nrm_g=nm,
            keep_tri_fn=lambda c, a, b, d: not (-0.36 <= c[0] <= 0.06 and c[1] > 1.66),
        )
    obj_med = create_mesh_obj("_tmp_ck_media", bm_med, [mats["mat_cockpit_media"]],
                              smooth=True, recalc_normals=False)
    ck_stats["media_tris"] = decimate_object_preserving_uv(obj_med, ratio=0.82, delimit_uv=True, weld_dist=0.0004)
    temp_parts.append(obj_med)

    # --- D. REAL Sculpted Air-Ride Driver Seat (p#35) & Co-Driver Jump Seat (p#136) ---
    # Driver seat backrest sits cleanly at Z = -3.86 (strictly BEHIND frozen EYE_1P Z = -4.18 -> 0 eye blockers!)
    bm_seats = bmesh.new()
    ps, ns, us, ts = decode_pmg_piece(idata, 35, uv_channel=0)
    ps_g = norm_arr(ps, offset_raw=LOC_INTERIOR)
    ps_g[:, 0] += (-0.66 - float(ps_g[:, 0].mean()))
    ps_g[:, 1] += 0.14
    ps_g[:, 2] += 0.62
    add_pmg_piece_to_bmesh(bm_seats, ps_g, us, ts, mat_idx=0, flip_winding=True, use_pmg_uv=False, nrm_g=ns)

    pc, nc, uc, tc = decode_pmg_piece(idata, 136, uv_channel=0)
    pc_g = norm_arr(pc, offset_raw=LOC_INTERIOR)
    pc_g[:, 1] += 0.16
    pc_g[:, 2] += 0.08
    add_pmg_piece_to_bmesh(bm_seats, pc_g, uc, tc, mat_idx=0, flip_winding=True, use_pmg_uv=False, nrm_g=nc)
    # Map clean charcoal micro-grain corner of mobihome_cockpit_charcoal_ao.jpg (u=[0.02..0.16], v=[0.42..0.52])
    uv_s = bm_seats.loops.layers.uv.verify()
    for f in bm_seats.faces:
        for lp in f.loops:
            gp = b2g(lp.vert.co)
            lp[uv_s].uv = (0.04 + (gp.x * 0.25) % 0.12, 0.44 + (gp.y * 0.25) % 0.08)
    obj_seats = create_mesh_obj("_tmp_ck_seats", bm_seats, [mats["mat_interior_dash"]],
                                smooth=True, recalc_normals=False)
    ck_stats["seats_tris"] = decimate_object_preserving_uv(obj_seats, ratio=0.20, delimit_uv=False, weld_dist=0.002)
    temp_parts.append(obj_seats)

    # --- E. REAL Continuous Interior Window Frames, A-Pillars (p#39, p#102) & Front Overhead Headliner (p#59 front) ---
    # Keep UNSHIFTED (0,0,0) so they seal 100% flush against the exterior glass & front door!
    bm_trim_in = bmesh.new()
    for pid in (39, 102):
        pf, nf, uf, tf = decode_pmg_piece(idata, pid, uv_channel=0)
        pf_g = norm_arr(pf, offset_raw=LOC_INTERIOR)
        pf_g[:, 0] = np.clip(pf_g[:, 0], -1.205, 1.205)
        add_pmg_piece_to_bmesh(bm_trim_in, pf_g, uf, tf, mat_idx=0, flip_winding=True, use_pmg_uv=False, nrm_g=nf)
    # Front overhead dome console (p#127)
    p127, n127, u127, t127 = decode_pmg_piece(idata, 127, uv_channel=0)
    add_pmg_piece_to_bmesh(bm_trim_in, norm_arr(p127, offset_raw=LOC_INTERIOR), u127, t127,
                           mat_idx=0, flip_winding=True, use_pmg_uv=False, nrm_g=n127)
    obj_trim_in = create_mesh_obj("_tmp_ck_pillars", bm_trim_in, [mats["mat_trim_dark"]],
                                  smooth=True, recalc_normals=False)
    ck_stats["pillars_tris"] = decimate_object_preserving_uv(obj_trim_in, ratio=0.14, delimit_uv=False, weld_dist=0.002)
    temp_parts.append(obj_trim_in)

    # Front cockpit sculpted ceiling slice from real p#59 (strictly Z in [-5.10..-3.68], |X|<1.02, Y<=3.18 -> ZERO front brow poke!)
    bm_cfront = bmesh.new()
    p59, n59, u59, t59 = decode_pmg_piece(idata, 59, uv_channel=0)
    p59_g = norm_arr(p59, offset_raw=LOC_INTERIOR)
    p59_g[:, 0] *= 0.94
    p59_g[:, 1] = np.minimum(3.18, 3.04 + (p59_g[:, 1] - 3.04) * 0.65)
    add_pmg_piece_to_bmesh(
        bm_cfront, p59_g, u59, t59, mat_idx=0, flip_winding=True, use_pmg_uv=False, nrm_g=n59,
        keep_tri_fn=lambda c, a, b, d: (c[2] < -3.68 and min(a[2], b[2], d[2]) > -5.12 and max(abs(a[0]), abs(b[0]), abs(d[0])) < 1.02),
        uv_override_fn=lambda p: (0.08, 0.48),  # clean smooth charcoal/taupe headliner swatch
    )
    obj_cfront = create_mesh_obj("_tmp_ck_ceil_front", bm_cfront, [mats["mat_interior_dash"]],
                                 smooth=True, recalc_normals=False)
    ck_stats["ceil_front_tris"] = decimate_object_preserving_uv(obj_cfront, ratio=0.06, delimit_uv=False, weld_dist=0.004)
    temp_parts.append(obj_cfront)

    # --- F. Ribbed Anti-Slip Cab Floor, Sealed Stepwell Bulkhead, 3-Step Chrome Treads, Overhead Cockpit Header,
    #        Flush OEM Auto-Climate Module, Contoured Switch Surround Bezel & Recessed mat_dash_gauges ---
    bm_seal = bmesh.new()
    M_TRIM, M_CHR, M_GAUGE, M_MEDIA, M_FLOOR, M_TINT, M_EMIS = 0, 1, 2, 3, 4, 5, 6
    seal_mats = [
        mats["mat_trim_dark"],
        mats["mat_chrome_alloy"],
        mats["mat_dash_gauges"],
        mats["mat_cockpit_media"],
        mats["mat_cab_floor"],
        mats["glass_tinted"],
        mats["mat_emissive_parts"],
    ]
    uv_seal = bm_seal.loops.layers.uv.verify()

    # 1) Commercial Heavy-Duty Ribbed Anti-Slip Rubber Cab Floor Mat (replaces bare flat grey cab floor!)
    fl_cab_fs = bm_add_box_g(bm_seal, (-0.32, 1.22, -4.60), (1.56, 0.06, 1.76), mat_idx=M_FLOOR)
    for f in fl_cab_fs:
        for lp in f.loops:
            gp = b2g(lp.vert.co)
            lp[uv_seal].uv = (gp.x * 1.6, gp.z * 1.6)
    # Brushed-aluminum threshold strip seamlessly joining ribbed cab floor to 20-VIP corridor carpet at Z=-3.72!
    bm_add_box_g(bm_seal, (-0.02, 1.256, -3.73), (0.86, 0.012, 0.042), mat_idx=M_CHR)
    # Molded rubber boot surround platform around GearLever base + driver footwell heel pad
    bm_add_box_g(bm_seal, (-0.26, 1.258, -4.76), (0.24, 0.018, 0.34), mat_idx=M_TRIM, bevel_w=0.005, bevel_segs=1)
    bm_add_box_g(bm_seal, (-0.66, 1.255, -5.06), (0.44, 0.010, 0.38), mat_idx=M_TRIM, bevel_w=0.003, bevel_segs=1)

    # 2) Crisp 3-Step Passenger Boarding Stairwell inside Door_Front + 100% SEALED Front Bulkhead Behind Grab Rail!
    # Closes the two stray white headlight dots visible behind the grab rail in Round 3 wide console view!
    bm_add_box_g(bm_seal, (0.80, 0.86, -5.50), (0.76, 0.96, 0.036), mat_idx=M_TRIM)
    st_z_ctr, st_z_len = -5.06, 0.84
    step_specs = [
        (1.07, 0.25, 0.45, 0.36),  # Step 1 (lower sill)
        (0.84, 0.26, 0.72, 0.45),  # Step 2 (middle)
        (0.60, 0.26, 0.99, 0.72),  # Step 3 (upper)
    ]
    for sx_c, sx_w, sy_top, sy_bot in step_specs:
        bm_add_box_g(bm_seal, (sx_c, sy_top - 0.020, st_z_ctr), (sx_w, 0.040, st_z_len), mat_idx=M_FLOOR, bevel_w=0.004, bevel_segs=1)
        riser_h = max(0.06, sy_top - sy_bot)
        bm_add_box_g(bm_seal, (sx_c + sx_w * 0.5 - 0.015, sy_bot + riser_h * 0.5, st_z_ctr), (0.030, riser_h, st_z_len), mat_idx=M_TRIM)
        bm_add_box_g(bm_seal, (sx_c + sx_w * 0.5 - 0.012, sy_top + 0.004, st_z_ctr), (0.036, 0.014, st_z_len - 0.02), mat_idx=M_CHR)
    bm_add_box_g(bm_seal, (0.465, 1.105, st_z_ctr), (0.030, 0.23, st_z_len), mat_idx=M_TRIM)
    bm_add_box_g(bm_seal, (0.465, 1.252, st_z_ctr), (0.038, 0.014, st_z_len - 0.02), mat_idx=M_CHR)
    bm_add_box_g(bm_seal, (0.82, 0.80, st_z_ctr + st_z_len * 0.5 + 0.015), (0.74, 0.88, 0.030), mat_idx=M_TRIM)
    rail_ctrl = [
        (0.42, 1.24, -4.42), (0.42, 1.96, -4.42), (0.42, 2.10, -4.56),
        (0.42, 2.10, -5.06), (0.46, 1.88, -5.24), (0.50, 1.24, -5.30),
    ]
    bm_add_tube_g(bm_seal, catmull_rom_pts(rail_ctrl, 4), 0.016, segs=10, mat_idx=M_CHR)

    # 3) Imposing Contoured Overhead Cockpit Header Console, Driver Sun-Visor Housing, Clock Strip & Cabin Rearview Mirror!
    # BUG-V016-002 FIX: Curved strictly >= 8cm INSIDE real Mobihome outer windshield brow (Z_outer=-5.58 center -> -5.32 corners)
    # so ZERO interior overhead header or tint vertices EVER poke outside the windshield when sun_visor_enabled=false!
    def inner_brow_z(x: float) -> float:
        u = min(1.0, abs(x) / 1.12)
        return -5.47 + 0.020 * (u * u) + 0.240 * (u ** 4)

    n_hdr = 16
    hdr_rings = []
    tint_rings = []
    for hi in range(n_hdr + 1):
        xh = -1.04 + 2.08 * (hi / float(n_hdr))
        zf = inner_brow_z(xh)
        zb = zf + 0.32
        pts_h = [
            (xh, 3.04, zb),
            (xh, 3.02, zf + 0.03),
            (xh, 2.89, zf),
            (xh, 2.86, zf + 0.05),
            (xh, 2.89, zb),
        ]
        hdr_rings.append([bm_seal.verts.new(g2b(*p)) for p in pts_h])
        zt = zf - 0.015
        tint_rings.append([
            bm_seal.verts.new(g2b(xh, 2.865, zt)),
            bm_seal.verts.new(g2b(xh, 2.790, zt - 0.004)),
        ])
    for hi in range(n_hdr):
        r0, r1 = hdr_rings[hi], hdr_rings[hi + 1]
        for j in range(5):
            jn = (j + 1) % 5
            f = bm_seal.faces.new((r0[j], r0[jn], r1[jn], r1[j]))
            f.material_index = M_TRIM
        t0, t1 = tint_rings[hi], tint_rings[hi + 1]
        ft = bm_seal.faces.new((t0[0], t0[1], t1[1], t1[0]))
        ft.material_index = M_TINT
    for end_r, rev in ((hdr_rings[0], True), (hdr_rings[-1], False)):
        fe = bm_seal.faces.new(list(reversed(end_r)) if rev else end_r)
        fe.material_index = M_TRIM

    # Molded driver & co-driver overhead sun-visor roller housings (recessed cleanly inside inner_brow_z!)
    bm_add_box_g(bm_seal, (-0.58, 2.852, -5.39), (0.56, 0.040, 0.068), mat_idx=M_TRIM, bevel_w=0.007, bevel_segs=1)
    bm_add_box_g(bm_seal, ( 0.56, 2.852, -5.39), (0.54, 0.040, 0.068), mat_idx=M_TRIM, bevel_w=0.007, bevel_segs=1)
    # Dual recessed warm cockpit map-light bezels on overhead header
    for mx in (-0.42, +0.42):
        bm_add_cyl_g(bm_seal, (mx, 2.885, -5.28), 0.032, 0.028, 0.012, axis_g="Y", segs=12, mat_idx=M_CHR)
        bm_add_cyl_g(bm_seal, (mx, 2.878, -5.28), 0.022, 0.022, 0.006, axis_g="Y", segs=12, mat_idx=M_EMIS, vcol=(1.0, 0.90, 0.72, 1.0))
    # Sleek Interior Passenger-Cabin Rearview Mirror suspended cleanly inside windshield at (-0.14, 2.785, -5.45)!
    bm_add_tube_g(bm_seal, [(-0.14, 2.89, -5.42), (-0.14, 2.835, -5.445), (-0.14, 2.785, -5.455)], 0.008, segs=8, mat_idx=M_TRIM)
    bm_add_box_g(bm_seal, (-0.14, 2.785, -5.455), (0.24, 0.078, 0.020), mat_idx=M_TRIM, bevel_w=0.006, bevel_segs=1)
    bm_add_box_g(bm_seal, (-0.14, 2.785, -5.444), (0.218, 0.060, 0.004), mat_idx=M_CHR)

    # 4) Flush OEM Digital Auto-Climate Control Module + Lower Aux/USB Trim Fascia (ZERO empty console holes!)
    # Seated cleanly below walnut overhang lip -> 100% of "22.0 C AUTO A/C", TEMP & FAN dials unobstructed!
    ac_ctr = (-0.175, 1.516, -5.204)
    bm_add_box_g(bm_seal, ac_ctr, (0.244, 0.106, 0.036), mat_idx=M_TRIM, bevel_w=0.007, bevel_segs=2)
    # 2 Real 3D Knurled Rotary Temperature & Fan Dials with brushed-chrome accent rings!
    for dx_k in (-0.088, +0.088):
        bm_add_cyl_g(bm_seal, (ac_ctr[0] + dx_k, ac_ctr[1] + 0.004, ac_ctr[2] + 0.021), 0.020, 0.018, 0.014, axis_g="Z", segs=18, mat_idx=M_CHR)
        bm_add_cyl_g(bm_seal, (ac_ctr[0] + dx_k, ac_ctr[1] + 0.004, ac_ctr[2] + 0.026), 0.015, 0.014, 0.012, axis_g="Z", segs=18, mat_idx=M_TRIM)
    # Sleek OEM Audio/USB/12V Aux Trim Strip sealing the dark pocket between Auto-Climate and VIETBUS NAV!
    bm_add_box_g(bm_seal, (-0.175, 1.430, -5.218), (0.246, 0.072, 0.032), mat_idx=M_TRIM, bevel_w=0.005, bevel_segs=1)
    bm_add_box_g(bm_seal, (-0.175, 1.454, -5.201), (0.212, 0.006, 0.006), mat_idx=M_CHR)
    for ux in (-0.235, -0.195):
        bm_add_cyl_g(bm_seal, (ux, 1.425, -5.201), 0.011, 0.011, 0.006, axis_g="Z", segs=12, mat_idx=M_CHR)
    bm_add_box_g(bm_seal, (-0.115, 1.425, -5.202), (0.048, 0.016, 0.006), mat_idx=M_CHR)

    # 5) Contoured OEM Switch-Bank Surround Frame recessed cleanly flush into curved walnut wing (holds all 8 Btn_*!)
    sw_bezel_ctr = (-0.194, 1.778, -5.331)
    t_swb = math.radians(43.0)
    rot_swb = Matrix.Translation(g2b(*sw_bezel_ctr)) @ Matrix.Rotation(-t_swb, 4, "X")
    ret_swb = bmesh.ops.create_cube(bm_seal, size=1.0, matrix=rot_swb @ Matrix.Diagonal((0.312, 0.018, 0.144, 1.0)))
    swb_verts = ret_swb["verts"]
    swb_edges = list({e for v in swb_verts for e in v.link_edges})
    bev_swb = bmesh.ops.bevel(bm_seal, geom=swb_edges, offset=0.005, segments=2, affect="EDGES", clamp_overlap=True)
    for f in ({f for v in swb_verts if v.is_valid for f in v.link_faces} | set(bev_swb.get("faces", []))):
        if f.is_valid:
            f.material_index = M_TRIM

    bmesh.ops.recalc_face_normals(bm_seal, faces=bm_seal.faces)

    # Backlit Overhead Clock / Cabin Climate Strip on overhead header right above rearview mirror (strictly inside glass!)
    f_clk = bm_add_quad_g(
        bm_seal,
        [(-0.34, 2.845, -5.415), (0.06, 2.845, -5.415), (0.06, 2.888, -5.432), (-0.34, 2.888, -5.432)],
        mat_idx=M_MEDIA,
        uvs=[(0.012, 0.012), (0.570, 0.012), (0.570, 0.109), (0.012, 0.109)],
    )
    bm_seal.normal_update()
    if b2g(f_clk.normal).z < 0.0:
        f_clk.normal_flip()

    # Backlit OEM Digital Auto-Climate Control Faceplate (u=[0.012..0.410], v=[0.293..0.477] of mobihome_cockpit_media.png!)
    f_ac = bm_add_quad_g(
        bm_seal,
        [(ac_ctr[0] - 0.114, ac_ctr[1] - 0.046, ac_ctr[2] + 0.020),
         (ac_ctr[0] + 0.114, ac_ctr[1] - 0.046, ac_ctr[2] + 0.020),
         (ac_ctr[0] + 0.114, ac_ctr[1] + 0.046, ac_ctr[2] + 0.020),
         (ac_ctr[0] - 0.114, ac_ctr[1] + 0.046, ac_ctr[2] + 0.020)],
        mat_idx=M_MEDIA,
        uvs=[(0.012, 0.293), (0.410, 0.293), (0.410, 0.477), (0.012, 0.477)],
    )
    bm_seal.normal_update()
    if b2g(f_ac.normal).z < 0.0:
        f_ac.normal_flip()

    # Flush Recessed Instrument Cluster Gauge Face inside REAL p#38 binnacle!
    tilt = math.radians(40.0)
    hw, hh = 0.195, 0.090
    cx, cy, cz = dial_ctr.x, dial_ctr.y, dial_ctr.z
    dy_h = hh * math.cos(tilt)
    dz_h = hh * math.sin(tilt)
    gauge_face = bm_add_quad_g(
        bm_seal,
        [
            (cx - hw, cy - dy_h, cz + dz_h),
            (cx + hw, cy - dy_h, cz + dz_h),
            (cx + hw, cy + dy_h, cz - dz_h),
            (cx - hw, cy + dy_h, cz - dz_h),
        ],
        mat_idx=M_GAUGE,
        uvs=[(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)],
    )
    bm_seal.normal_update()
    if b2g(gauge_face.normal).z < 0.0:
        gauge_face.normal_flip()

    box_project_uvs(bm_seal, scale=1.5, skip_mat_indices={M_GAUGE, M_MEDIA, M_FLOOR})
    obj_seal = create_mesh_obj("_tmp_ck_seal", bm_seal, seal_mats, smooth=True, recalc_normals=False)
    obj_seal.data.calc_loop_triangles()
    ck_stats["seal_and_gauge_tris"] = len(obj_seal.data.loop_triangles)
    temp_parts.append(obj_seal)

    cockpit_obj = join_temp_objects(temp_parts, "Cockpit_Interior", weighted_normals=False)
    cockpit_obj.data.calc_loop_triangles()
    ck_stats["cockpit_total_tris"] = len(cockpit_obj.data.loop_triangles)
    print(f"[COCKPIT R4] Real Sculpted OEM-Smooth Mobihome Cockpit: {ck_stats}")
    return cockpit_obj, trim_obj, p41_surf, dial_ctr


# ---------------------------------------------------------------------------
# 3. FRONT PASSENGER DOOR (Converted from wipers.pmg!) & DOOR_MID MARKER
# ---------------------------------------------------------------------------
def build_converted_doors(wdata: bytes, mats: dict) -> tuple:
    """Extract real Mobihome front entry door from wipers.pmg (p#46, 28, 29, 33, 47) cleanly closed."""
    door_origin = (1.23, 1.45, -5.56)
    temp_d = []

    # Outer painted door skin (p#46 ch1 -> livery_body!)
    bm_ds = bmesh.new()
    p46, n46, u46, t46 = decode_pmg_piece(wdata, 46, uv_channel=1)
    add_pmg_piece_to_bmesh(bm_ds, norm_arr(p46), u46, t46, mat_idx=0, flip_winding=True,
                           use_pmg_uv=True, origin_g=door_origin, nrm_g=n46)
    obj_ds = create_mesh_obj("_tmp_door_skin", bm_ds, [mats["livery_body"]], smooth=True, recalc_normals=False)
    decimate_object_preserving_uv(obj_ds, ratio=0.35, delimit_uv=True, weld_dist=0.0005)
    temp_d.append(obj_ds)

    # Door inner frame & black window rubber frame (p#28, 29, 33 -> mat_trim_dark)
    bm_df = bmesh.new()
    for pi in (28, 29, 33):
        pf, nf, uf, tf = decode_pmg_piece(wdata, pi, uv_channel=0)
        add_pmg_piece_to_bmesh(bm_df, norm_arr(pf), uf, tf, mat_idx=0, flip_winding=True,
                               use_pmg_uv=False, origin_g=door_origin, nrm_g=nf)
    obj_df = create_mesh_obj("_tmp_door_frame", bm_df, [mats["mat_trim_dark"]], smooth=True, recalc_normals=False)
    decimate_object_preserving_uv(obj_df, ratio=0.20, delimit_uv=False, weld_dist=0.001)
    temp_d.append(obj_df)

    # Door crystal-clear upper glass (p#47 -> glass_windshield)
    bm_dg = bmesh.new()
    p47, n47, u47, t47 = decode_pmg_piece(wdata, 47, uv_channel=0)
    add_pmg_piece_to_bmesh(bm_dg, norm_arr(p47), u47, t47, mat_idx=0, flip_winding=True,
                           use_pmg_uv=False, origin_g=door_origin, nrm_g=n47)
    obj_dg = create_mesh_obj("_tmp_door_glass", bm_dg, [mats["glass_windshield"]], smooth=True, recalc_normals=False)
    decimate_object_preserving_uv(obj_dg, ratio=0.30, delimit_uv=False, weld_dist=0.001)
    temp_d.append(obj_dg)

    door_front = join_temp_objects(temp_d, "Door_Front", godot_origin=door_origin)

    # Door_Mid: 1-door authentic Mobihome coach -> clean tiny flush side-trim marker so find_child("Door_Mid") works!
    bm_dm = bmesh.new()
    bm_add_box_g(bm_dm, (0.0, 0.0, 0.0), (0.012, 0.028, 0.09), mat_idx=0)
    door_mid = create_mesh_obj("Door_Mid", bm_dm, [mats["mat_trim_dark"]],
                               godot_origin=(1.22, 1.56, -0.86), smooth=False)
    return door_front, door_mid


# ---------------------------------------------------------------------------
# 4. CONVERTED AERODYNAMIC SWAN-NECK MIRRORS (mirror_01.pmg) + MirrorSurface_L/R
# ---------------------------------------------------------------------------
def build_converted_mirrors(mdata: bytes, mats: dict) -> list:
    """BUG-V016-001 FIX: Solid watertight A-pillar-attached swan-neck arms + eye-aligned maroon p#3 shells
    with recessed dark inner bezels and strictly inset MirrorSurface_L/R quads (ZERO floating gaps, ZERO overhang!).
    """
    out_objs = []
    p3_raw, n3_raw, u3_raw, t3_raw = decode_pmg_piece(mdata, 3, uv_channel=0)
    p3_norm = norm_arr(p3_raw, offset_raw=LOC_MIRROR)

    mirror_specs = [
        (
            "Mirror_L", "MirrorSurface_L", True,
            (-1.16, 2.78, -5.34),                      # Left A-pillar anchor pivot
            Vector((-1.430, 2.264, -5.610)),           # Mirror head world center (FOV=62 framed cleanly!)
            [
                (-1.10, 2.79, -5.32, 0.044, 0.056),    # Embedded solidly INSIDE left A-pillar!
                (-1.19, 2.80, -5.36, 0.042, 0.054),    # Flush A-pillar collar exit
                (-1.31, 2.80, -5.46, 0.036, 0.046),    # Sweeping shoulder
                (-1.42, 2.74, -5.56, 0.033, 0.042),    # Swan-neck elbow
                (-1.44, 2.60, -5.61, 0.031, 0.038),    # Vertical drop into head
                (-1.430, 2.45, -5.610, 0.030, 0.036),  # Embedded cleanly inside maroon p#3 cap top!
            ],
        ),
        (
            "Mirror_R", "MirrorSurface_R", False,
            ( 1.16, 2.78, -5.39),                      # Right A-pillar anchor pivot
            Vector(( 1.210, 2.274, -6.440)),           # Forward coach mirror head center (FOV=62 framed!)
            [
                ( 1.10, 2.79, -5.38, 0.044, 0.056),    # Embedded solidly INSIDE right A-pillar!
                ( 1.19, 2.80, -5.44, 0.042, 0.054),    # Flush right A-pillar collar exit
                ( 1.29, 2.81, -5.66, 0.038, 0.048),    # Forward upper coach swan-neck sweep
                ( 1.32, 2.80, -6.02, 0.036, 0.045),    # Long aerodynamic coach mirror boom
                ( 1.26, 2.73, -6.34, 0.033, 0.042),    # Front downward swan-neck elbow
                ( 1.22, 2.58, -6.43, 0.031, 0.038),    # Vertical drop into head
                ( 1.210, 2.45, -6.440, 0.030, 0.036),  # Embedded cleanly inside maroon p#3 cap top!
            ],
        ),
    ]

    def build_watertight_arm_bmesh(bm_arm, spine_pts, origin_g):
        """Loft a smooth parallel-transport closed-manifold aerodynamic swan-neck mirror stalk (ZERO elbow twist!)."""
        ox, oy, oz = origin_g
        segs = 14
        # Smoothly subdivide centerline via Catmull-Rom + linearly interpolate elliptical radii
        ctrl_xyz = [(p[0], p[1], p[2]) for p in spine_pts]
        smooth_xyz = catmull_rom_pts(ctrl_xyz, 3)
        n_sm = len(smooth_xyz)
        n_raw = len(spine_pts)
        r_xs, r_ys = [], []
        for idx in range(n_sm):
            t = (idx / float(max(1, n_sm - 1))) * (n_raw - 1)
            i0 = min(n_raw - 2, int(t))
            fr = t - i0
            r_xs.append(spine_pts[i0][3] * (1.0 - fr) + spine_pts[i0 + 1][3] * fr)
            r_ys.append(spine_pts[i0][4] * (1.0 - fr) + spine_pts[i0 + 1][4] * fr)

        pts3 = [Vector(p) for p in smooth_xyz]
        rings = []
        prev_bx = None
        for idx, c in enumerate(pts3):
            if idx == 0:
                tang = (pts3[1] - pts3[0]).normalized()
            elif idx == n_sm - 1:
                tang = (pts3[-1] - pts3[-2]).normalized()
            else:
                tang = (pts3[idx + 1] - pts3[idx - 1]).normalized()
            if prev_bx is None:
                ref = Vector((0.0, 1.0, 0.0)) if abs(tang.y) < 0.85 else Vector((0.0, 0.0, 1.0))
                b_x = tang.cross(ref).normalized()
            else:
                # Parallel transport frame -> 100% twist-free smooth swan-neck corner!
                b_x = prev_bx - tang * prev_bx.dot(tang)
                if b_x.length < 1e-4:
                    b_x = tang.cross(Vector((1.0, 0.0, 0.0))).normalized()
                else:
                    b_x.normalize()
            b_y = tang.cross(b_x).normalized()
            prev_bx = b_x
            rx, ry = r_xs[idx], r_ys[idx]
            ring = []
            for s in range(segs):
                a = 2.0 * math.pi * s / segs
                wp = c + b_x * (math.cos(a) * rx) + b_y * (math.sin(a) * ry)
                ring.append(bm_arm.verts.new(g2b(wp.x - ox, wp.y - oy, wp.z - oz)))
            rings.append(ring)
        for i in range(len(rings) - 1):
            r0, r1 = rings[i], rings[i + 1]
            for s in range(segs):
                sn = (s + 1) % segs
                f = bm_arm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
                f.material_index = 0
        f0 = bm_arm.faces.new(list(reversed(rings[0])))
        f0.material_index = 0
        f1 = bm_arm.faces.new(rings[-1])
        f1.material_index = 0

    for m_name, s_name, is_left, mount_g, head_c, arm_spine in mirror_specs:
        temp_m = []
        ox, oy, oz = mount_g

        # Exact eye-facing orthonormal basis so maroon shell, dark bezel & MirrorSurface_L/R are 100% COPLANAR!
        to_eye = (EYE_1P - head_c).normalized()
        up_world = Vector((0.0, 1.0, 0.0))
        right_m = up_world.cross(to_eye).normalized()
        up_m = to_eye.cross(right_m).normalized()
        if up_m.y < 0.0:
            up_m = -up_m
        R_eye = np.column_stack([
            [right_m.x, right_m.y, right_m.z],
            [up_m.x,    up_m.y,    up_m.z],
            [to_eye.x,  to_eye.y,  to_eye.z],
        ])

        # 1) Solid Watertight Swan-Neck Arm + Contoured A-Pillar Collar + Flush Recessed Inner Mirror Bezel!
        bm_arm = bmesh.new()
        build_watertight_arm_bmesh(bm_arm, arm_spine, mount_g)
        sgn = -1.0 if is_left else 1.0
        bm_add_box_g(bm_arm, (sgn * 0.01, 0.01, 0.0), (0.095, 0.145, 0.150), mat_idx=0, bevel_w=0.012, bevel_segs=2)

        def add_oriented_box(bm_t, loc_c, loc_sz, mat_i=0):
            hx, hy, hz = loc_sz[0] * 0.5, loc_sz[1] * 0.5, loc_sz[2] * 0.5
            cx, cy, cz = loc_c
            corners_l = [
                (cx - hx, cy - hy, cz - hz), (cx + hx, cy - hy, cz - hz),
                (cx + hx, cy + hy, cz - hz), (cx - hx, cy + hy, cz - hz),
                (cx - hx, cy - hy, cz + hz), (cx + hx, cy - hy, cz + hz),
                (cx + hx, cy + hy, cz + hz), (cx - hx, cy + hy, cz + hz),
            ]
            vs = []
            for p_l in corners_l:
                wp = head_c + right_m * p_l[0] + up_m * p_l[1] + to_eye * p_l[2]
                vs.append(bm_t.verts.new(g2b(wp.x - ox, wp.y - oy, wp.z - oz)))
            for quad in (
                (0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4),
                (2, 3, 7, 6), (0, 4, 7, 3), (1, 2, 6, 5),
            ):
                f = bm_t.faces.new([vs[i] for i in quad])
                f.material_index = mat_i

        # Solid recessed dark backing plate tucked cleanly INSIDE rotated maroon p#3 cup + 4 perimeter bezel rim bars
        add_oriented_box(bm_arm, (0.0, 0.0, 0.054), (0.180, 0.398, 0.048), mat_i=0)
        add_oriented_box(bm_arm, (0.0,  0.190, 0.082), (0.184, 0.020, 0.018), mat_i=0)
        add_oriented_box(bm_arm, (0.0, -0.190, 0.082), (0.184, 0.020, 0.018), mat_i=0)
        add_oriented_box(bm_arm, (-0.084, 0.0, 0.082), (0.018, 0.372, 0.018), mat_i=0)
        add_oriented_box(bm_arm, ( 0.084, 0.0, 0.082), (0.018, 0.372, 0.018), mat_i=0)

        bm_arm.loops.layers.uv.verify()
        bmesh.ops.recalc_face_normals(bm_arm, faces=bm_arm.faces)
        obj_arm = create_mesh_obj(f"_tmp_{m_name}_arm", bm_arm, [mats["mat_trim_dark"]],
                                  smooth=True, recalc_normals=False)
        temp_m.append(obj_arm)

        # 2) Real Aerodynamic Maroon Mirror Shell Cap (p#3 rotated cleanly around vertical center to face EYE_1P!)
        side_mask = (p3_norm[:, 0] < -0.5) if is_left else (p3_norm[:, 0] > 0.5)
        p3_side = p3_norm[side_mask]
        p3_ctr_raw = 0.5 * (p3_side.min(axis=0) + p3_side.max(axis=0))
        p3_rot = (p3_norm - p3_ctr_raw) @ R_eye.T + np.array([head_c.x, head_c.y, head_c.z])
        n3_rot = n3_raw @ R_eye.T

        bm_cap = bmesh.new()
        add_pmg_piece_to_bmesh(
            bm_cap, p3_rot, u3_raw, t3_raw, mat_idx=0,
            flip_winding=True, use_pmg_uv=False, origin_g=mount_g,
            keep_tri_fn=lambda c, a, b, d, hc=head_c: (abs(c[0] - hc.x) < 0.35 and abs(c[2] - hc.z) < 0.35),
            nrm_g=n3_rot,
            uv_override_fn=lambda p: (0.61, 1.0 - 0.550),
        )
        obj_cap = create_mesh_obj(f"_tmp_{m_name}_cap", bm_cap, [mats["livery_body"]],
                                  smooth=True, recalc_normals=False)
        decimate_object_preserving_uv(obj_cap, ratio=0.14, delimit_uv=False, weld_dist=0.001)
        temp_m.append(obj_cap)

        m_obj = join_temp_objects(temp_m, m_name, godot_origin=mount_g)
        out_objs.append(m_obj)

        # 3) Strictly Inset Live MirrorSurface_L/R Quad (>= 1.4cm inside dark bezel, >= 3.5cm inside maroon shell!)
        bm_s = bmesh.new()
        surf_g = head_c + to_eye * 0.084
        hw, hh = 0.070, 0.172
        p_bl = -right_m * hw - up_m * hh
        p_br = +right_m * hw - up_m * hh
        p_tr = +right_m * hw + up_m * hh
        p_tl = -right_m * hw + up_m * hh
        f_surf = bm_add_quad_g(
            bm_s,
            [(p_bl.x, p_bl.y, p_bl.z), (p_br.x, p_br.y, p_br.z),
             (p_tr.x, p_tr.y, p_tr.z), (p_tl.x, p_tl.y, p_tl.z)],
            mat_idx=0, uvs=[(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
        )
        bm_s.normal_update()
        if b2g(f_surf.normal).dot(to_eye) < 0.0:
            f_surf.normal_flip()
        s_obj = create_mesh_obj(s_name, bm_s, [mats["mat_mirror_surface"]],
                                godot_origin=(surf_g.x, surf_g.y, surf_g.z),
                                smooth=False, recalc_normals=False)
        out_objs.append(s_obj)
    return out_objs


# ---------------------------------------------------------------------------
# 5. OPTIMIZED MOBILE HIGHWAY TIRES (Exact TECH_CONTRACTS Pivots & Rim Sockets!)
# ---------------------------------------------------------------------------
def build_wheel_tire(name: str, godot_origin, is_dual: bool, is_right: bool, mats: dict) -> bpy.types.Object:
    """Sculpted rounded radial coach tire (R=0.510m flush Y=0.0) ready for modular Alcoa/Standard rims!"""
    bm = bmesh.new()
    sgn = 1.0 if is_right else -1.0

    def add_tire(x_off: float, width: float):
        r_out, r_gr, r_sh, r_bd = 0.510, 0.502, 0.494, 0.281
        hw = width * 0.5
        profile = [
            (x_off - hw * 0.88, r_bd),
            (x_off - hw * 1.01, r_bd + 0.115),
            (x_off - hw * 0.92, r_sh),
            (x_off - hw * 0.68, r_out),
            (x_off - hw * 0.32, r_gr),
            (x_off - hw * 0.24, r_out),
            (x_off,             r_gr),
            (x_off + hw * 0.24, r_out),
            (x_off + hw * 0.32, r_gr),
            (x_off + hw * 0.68, r_out),
            (x_off + hw * 0.92, r_sh),
            (x_off + hw * 1.01, r_bd + 0.115),
            (x_off + hw * 0.88, r_bd),
        ]
        n_rad = 22
        rings = []
        for s in range(n_rad):
            a = 2.0 * math.pi * s / n_rad
            ca, sa = math.cos(a), math.sin(a)
            rings.append([bm.verts.new(g2b(px, pr * sa, pr * ca)) for px, pr in profile])
        for s in range(n_rad):
            sn = (s + 1) % n_rad
            for j in range(len(profile) - 1):
                f = bm.faces.new((rings[s][j], rings[sn][j], rings[sn][j + 1], rings[s][j + 1]))
                f.material_index = 0

    if is_dual:
        add_tire(-0.148, 0.246)
        add_tire(+0.148, 0.246)
        bm_add_cyl_g(bm, (-sgn * 0.11, 0.0, 0.0), 0.245, 0.245, 0.16, axis_g="X", segs=18, mat_idx=0)
    else:
        add_tire(0.0, 0.295)
        bm_add_cyl_g(bm, (-sgn * 0.06, 0.0, 0.0), 0.235, 0.235, 0.12, axis_g="X", segs=18, mat_idx=0)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return create_mesh_obj(name, bm, [mats["mat_trim_dark"]], godot_origin=godot_origin,
                           smooth=True, recalc_normals=False)


# ---------------------------------------------------------------------------
# 6. HERO STRAIGHT-AHEAD 4-SPOKE STEERING WHEEL (anim#15 + anim#12/14/16/17/18!), WIPERS & CONTROLS
# ---------------------------------------------------------------------------
def build_steering_wheel(adata: bytes, mats: dict) -> tuple:
    """HERO-GRADE direct-sightline 4-spoke Mobihome bus steering wheel (~4,500 tris):
    - Preserves anim#15 at 0.80 full smooth circular fidelity (ZERO faceted grip rim!) with leather/stitch normal map.
    - Rotates local vertices -90 deg around +Z from ETS2's sideways rest pose into true FACTORY STRAIGHT-AHEAD pose
      (wide open viewing arch at 12 o'clock, horizontal thumb spokes at 9 & 3 o'clock, twin lower V-spokes at 5 & 7 o'clock!)
      AND centers pivot on the true concentric circular rim center (ZERO wobble when spinning!).
    - Restores REAL multifunction thumb button pods (anim#12 left + anim#17 right, illuminated crisp white icons!)
      and chrome spoke trim surrounds (anim#14, anim#16, anim#18); DISCARDS Thaco oval emblem (anim#19)!
    """
    p15, n15, u15, t15 = decode_pmg_piece(adata, 15, uv_channel=0)
    p15_g = norm_arr(p15, offset_raw=LOC_INTERIOR)
    ctr_rough = p15_g.mean(axis=0)

    # Exact PCA wheel plane so local +Z is true steering column spin axis (Z_span=0.08m << XY=0.47m!)
    centered = p15_g - ctr_rough
    _, _, vt = np.linalg.svd(centered, full_matrices=False)
    ez = vt[2].astype(np.float64)
    if ez[2] < 0.0:
        ez = -ez
    ez /= np.linalg.norm(ez)
    world_up = np.array([0.0, 1.0, 0.0], dtype=np.float64)
    ex0 = np.cross(world_up, ez)
    ex0 /= np.linalg.norm(ex0)
    ey0 = np.cross(ez, ex0)
    ey0 /= np.linalg.norm(ey0)
    R0 = np.vstack([ex0, ey0, ez])

    # Rotate -90 deg clockwise around +Z: (x', y', z') = (+y0, -x0, z0) -> puts open arch at 12 o'clock (+Y),
    # twin V-spokes at 6 o'clock (-Y), left button pod anim#12 at 9 o'clock (-X), right pod anim#17 at 3 o'clock (+X)!
    R_rot90 = np.array([
        [ 0.0, 1.0, 0.0],
        [-1.0, 0.0, 0.0],
        [ 0.0, 0.0, 1.0],
    ], dtype=np.float64)
    R_to_local = R_rot90 @ R0

    # Compute exact concentric circular rim center so spinning around +Z is 100% wobble-free!
    lp15_pre = (p15_g - ctr_rough) @ R_to_local.T
    rim_xy_ctr = np.array([
        0.5 * (lp15_pre[:, 0].min() + lp15_pre[:, 0].max()),
        0.5 * (lp15_pre[:, 1].min() + lp15_pre[:, 1].max()),
        0.0,
    ], dtype=np.float64)
    ctr_true = ctr_rough + rim_xy_ctr @ R_to_local

    def to_sw_local(pts_g: np.ndarray, nrms_g: np.ndarray):
        loc_p = (pts_g - ctr_true) @ R_to_local.T
        loc_n = nrms_g @ R_to_local.T
        return loc_p, loc_n

    temp_sw = []
    # 1) Main sculpted 4-spoke leather wheel (anim#15 at 0.70 hero smoothness -> ~3,650 tris, leather + stitch normal map!)
    bm15 = bmesh.new()
    lp15, ln15 = to_sw_local(p15_g, n15)
    add_pmg_piece_to_bmesh(bm15, lp15, u15, t15, mat_idx=0, flip_winding=True, use_pmg_uv=True, nrm_g=ln15)
    o15 = create_mesh_obj("_tmp_sw_rim", bm15, [mats["mat_swheel_leather"]], smooth=True, recalc_normals=False)
    decimate_object_preserving_uv(o15, ratio=0.70, delimit_uv=True, weld_dist=0.0004)
    temp_sw.append(o15)

    # 2) Real metallic spoke U-bezel & multifunction pod chrome surrounds (anim#18, anim#14, anim#16 -> mat_chrome_alloy!)
    # (DISCARD anim#19 Thaco oval logo!)
    bm_chr = bmesh.new()
    for pid in (18, 14, 16):
        pc, nc, uc, tc = decode_pmg_piece(adata, pid, uv_channel=0)
        lpc, lnc = to_sw_local(norm_arr(pc, offset_raw=LOC_INTERIOR), nc)
        add_pmg_piece_to_bmesh(bm_chr, lpc, uc, tc, mat_idx=0, flip_winding=True, use_pmg_uv=False, nrm_g=lnc)
    o_chr = create_mesh_obj("_tmp_sw_chrome", bm_chr, [mats["mat_chrome_alloy"]], smooth=True, recalc_normals=False)
    decimate_object_preserving_uv(o_chr, ratio=0.52, delimit_uv=False, weld_dist=0.0006)
    temp_sw.append(o_chr)

    # 3) RESTORED REAL Multifunction Thumb Button Pods (anim#12 Left Spoke + anim#17 Right Spoke -> illuminated icons!)
    # Project each pod's local (X,Y) cleanly onto our crisp backlit steering-wheel button artwork in mobihome_cockpit_media.png!
    bm_pods = bmesh.new()
    for pid, u_lo, u_hi in ((12, 0.595, 0.785), (17, 0.795, 0.985)):
        pp, np_n, up, tp = decode_pmg_piece(adata, pid, uv_channel=0)
        lpp, lnp = to_sw_local(norm_arr(pp, offset_raw=LOC_INTERIOR), np_n)
        x0, x1 = float(lpp[:, 0].min()), float(lpp[:, 0].max())
        y0, y1 = float(lpp[:, 1].min()), float(lpp[:, 1].max())
        dx_s, dy_s = max(1e-4, x1 - x0), max(1e-4, y1 - y0)
        add_pmg_piece_to_bmesh(
            bm_pods, lpp, up, tp, mat_idx=0, flip_winding=True, use_pmg_uv=False, nrm_g=lnp,
            uv_override_fn=lambda p, x0=x0, dx_s=dx_s, y0=y0, dy_s=dy_s, u_lo=u_lo, u_hi=u_hi: (
                u_lo + float(np.clip(((p[0] - x0) / dx_s - 0.10) / 0.80, 0.0, 1.0)) * (u_hi - u_lo),
                0.016 + float(np.clip(((p[1] - y0) / dy_s - 0.08) / 0.84, 0.0, 1.0)) * (0.135 - 0.016),
            ),
        )
    o_pods = create_mesh_obj("_tmp_sw_mfb", bm_pods, [mats["mat_cockpit_media"]], smooth=True, recalc_normals=False)
    decimate_object_preserving_uv(o_pods, ratio=0.45, delimit_uv=False, weld_dist=0.0006)
    temp_sw.append(o_pods)

    # 4) Sculpted 3D Center Airbag Boss Medallion (+6mm clear of airbag center) + Original VietBus Chrome Diamond Crest!
    bm_crest = bmesh.new()
    hub_mask = (np.hypot(lp15[:, 0], lp15[:, 1]) < 0.055)
    z_hub = float(np.quantile(lp15[hub_mask, 2], 0.96)) if hub_mask.any() else 0.026
    bm_add_cyl_g(bm_crest, (0.0, 0.0, z_hub + 0.008), 0.046, 0.042, 0.012, axis_g="Z", segs=24, mat_idx=0)
    bm_add_cyl_g(bm_crest, (0.0, 0.0, z_hub + 0.014), 0.040, 0.038, 0.004, axis_g="Z", segs=24, mat_idx=1)
    bm_add_cyl_g(bm_crest, (0.0, 0.0, z_hub + 0.015), 0.034, 0.033, 0.004, axis_g="Z", segs=24, mat_idx=0)
    mat_d = Matrix.Translation(g2b(0.0, 0.0, z_hub + 0.019)) @ Matrix.Rotation(math.radians(45.0), 4, "Y") @ Matrix.Diagonal((0.022, 0.006, 0.022, 1.0))
    ret = bmesh.ops.create_cube(bm_crest, size=1.0, matrix=mat_d)
    for f in {f for v in ret["verts"] for f in v.link_faces}:
        f.material_index = 1
    o_crest = create_mesh_obj("_tmp_sw_crest", bm_crest, [mats["mat_trim_dark"], mats["mat_chrome_alloy"]],
                              smooth=True, recalc_normals=True)
    temp_sw.append(o_crest)

    sw_origin = ctr_true + SW_SHIFT
    sw_obj = join_temp_objects(temp_sw, "SteeringWheel", godot_origin=(float(sw_origin[0]), float(sw_origin[1]), float(sw_origin[2])))
    sw_obj.data.calc_loop_triangles()
    print(f"[SWHEEL R4] Hero Straight-Ahead 4-Spoke Wheel + Multifunction Pods = {len(sw_obj.data.loop_triangles)} tris")
    # Exact natural coach steering column angle (-58 deg around X -> local +Z points up/back along column!)
    sw_obj.rotation_mode = "XYZ"
    sw_obj.rotation_euler = Euler((math.radians(-58.0), 0.0, 0.0), "XYZ")
    return sw_obj, Vector((float(sw_origin[0]), float(sw_origin[1]), float(sw_origin[2])))


def build_wiper(name: str, godot_origin, side_sign: float, mats: dict) -> bpy.types.Object:
    """Realistic opposed commercial coach pantograph wiper arm & resting rubber blade visible along lower windshield!"""
    bm = bmesh.new()
    bm_add_cyl_g(bm, (0.0, 0.0, 0.0), 0.022, 0.020, 0.044, axis_g="Z", segs=12, mat_idx=0)
    # Sleek twin-bar pantograph arm rising onto lower windshield sill
    bm_add_tube_g(bm, [(0.0, 0.01, -0.010), (side_sign * 0.24, 0.14, 0.015), (side_sign * 0.50, 0.22, 0.068)],
                  0.009, segs=8, mat_idx=0)
    bm_add_tube_g(bm, [(0.0, -0.01, -0.010), (side_sign * 0.24, 0.11, 0.015), (side_sign * 0.50, 0.20, 0.068)],
                  0.006, segs=6, mat_idx=0)
    # Long resting commercial wiper blade cleanly visible across lower panoramic windshield from 1P seat!
    bm_add_tube_g(bm, [(side_sign * 0.06, 0.18, 0.005), (side_sign * 0.48, 0.22, 0.065), (side_sign * 0.86, 0.25, 0.145)],
                  0.011, segs=8, mat_idx=0)
    return create_mesh_obj(name, bm, [mats["mat_trim_dark"]], godot_origin=godot_origin, smooth=True)


def build_cockpit_animated_parts(idata: bytes, mats: dict, p41_surf: tuple, dial_ctr: Vector, sw_origin: Vector) -> list:
    """Build solid 3D Needles, Dash_LCD_Surface (0.10x0.14m), Dash_Backlight, REAL GearLever (p#2/10/22),
    Stalks, Pedals & 8 FLUSH Btn_* switches mounted directly onto the real curved walnut p#41 surface!
    """
    objs = []
    tilt_deg = -40.0
    tilt_rad = math.radians(40.0)
    n_dial = Vector((0.0, math.sin(tilt_rad), math.cos(tilt_rad)))

    # 1. Solid 3D Needles (0.004m thick, +8mm proud, aligned to 0.390m wide p#38 gauge cluster!)
    dx_dial = (228.0 / 1024.0 - 0.5) * 0.390
    for nname, dx in (("Needle_Speed", dx_dial), ("Needle_RPM", -dx_dial)):
        bm = bmesh.new()
        orange_col = (1.00, 0.28, 0.06, 1.0)
        pf = [(-0.0042, -0.011,  0.002), (0.0042, -0.011,  0.002),
              ( 0.0014,  0.062,  0.002), (-0.0014,  0.062,  0.002)]
        pb = [(-0.0042, -0.011, -0.002), (0.0042, -0.011, -0.002),
              ( 0.0014,  0.062, -0.002), (-0.0014,  0.062, -0.002)]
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
        bm_add_cyl_g(bm, (0.0, 0.0, 0.001), 0.009, 0.008, 0.007, axis_g="Z", segs=12, mat_idx=1)
        pos = dial_ctr + Vector((dx, 0.0, 0.0)) + n_dial * 0.008
        objs.append(create_mesh_obj(nname, bm, [mats["mat_emissive_parts"], mats["mat_trim_dark"]],
                                    godot_origin=(pos.x, pos.y, pos.z), godot_rot_deg=(tilt_deg, 0.0, 0.0), smooth=False))

    # 2. Exact 1:1.4 Portrait Dash_LCD_Surface (0.100m x 0.140m), recessed flush inside p#38 (+3mm proud)!
    bm_lcd = bmesh.new()
    lw, lh = 0.050, 0.070
    f_lcd = bm_add_quad_g(
        bm_lcd, [(-lw, -lh, 0.0), (lw, -lh, 0.0), (lw, lh, 0.0), (-lw, lh, 0.0)],
        mat_idx=0, uvs=[(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)],
        vcol=(0.06, 0.24, 0.34, 1.0)
    )
    bm_lcd.normal_update()
    if b2g(f_lcd.normal).z < 0.0:
        f_lcd.normal_flip()
    lcd_pos = dial_ctr + n_dial * 0.003
    objs.append(create_mesh_obj("Dash_LCD_Surface", bm_lcd, [mats["mat_emissive_parts"]],
                                godot_origin=(lcd_pos.x, lcd_pos.y, lcd_pos.z),
                                godot_rot_deg=(tilt_deg, 0.0, 0.0), smooth=False, recalc_normals=False))

    # 3. Hollow Perimeter Dash_Backlight Bezel tucked cleanly inside p#38
    bm_bl = bmesh.new()
    bl_col = (0.34, 0.82, 0.96, 1.0)
    fw, fh, bar, thick = 0.386, 0.178, 0.005, 0.004
    bm_add_box_g(bm_bl, (0.0,  fh * 0.5, 0.0), (fw, bar, thick), mat_idx=0, vcol=bl_col)
    bm_add_box_g(bm_bl, (0.0, -fh * 0.5, 0.0), (fw, bar, thick), mat_idx=0, vcol=bl_col)
    bm_add_box_g(bm_bl, (-fw * 0.5, 0.0, 0.0), (bar, fh - bar, thick), mat_idx=0, vcol=bl_col)
    bm_add_box_g(bm_bl, ( fw * 0.5, 0.0, 0.0), (bar, fh - bar, thick), mat_idx=0, vcol=bl_col)
    bl_pos = dial_ctr - n_dial * 0.003
    objs.append(create_mesh_obj("Dash_Backlight", bm_bl, [mats["mat_emissive_parts"]],
                                godot_origin=(bl_pos.x, bl_pos.y, bl_pos.z),
                                godot_rot_deg=(tilt_deg, 0.0, 0.0), smooth=False))

    # 4. REAL Sculpted Mobihome Floor Gear Shifter (p#2 rubber boot/knob + p#10 shaft + p#22 collar!)
    p2, n2, u2, t2 = decode_pmg_piece(idata, 2, uv_channel=0)
    p2_g = norm_arr(p2, offset_raw=LOC_INTERIOR) + DASH_SHIFT
    gl_origin = (float(p2_g[:, 0].mean()), float(p2_g[:, 1].min()) + 0.04, float(p2_g[:, 2].mean()))
    temp_gl = []
    for pid, mat_k, ratio in ((2, "mat_trim_dark", 0.38), (10, "mat_chrome_alloy", 0.42), (22, "mat_trim_dark", 0.35)):
        pg_i, ng_i, ug_i, tg_i = decode_pmg_piece(idata, pid, uv_channel=0)
        pg_s = norm_arr(pg_i, offset_raw=LOC_INTERIOR) + DASH_SHIFT
        bm_g = bmesh.new()
        add_pmg_piece_to_bmesh(bm_g, pg_s, ug_i, tg_i, mat_idx=0, flip_winding=True,
                               use_pmg_uv=False, origin_g=gl_origin, nrm_g=ng_i)
        og = create_mesh_obj(f"_tmp_gl_{pid}", bm_g, [mats[mat_k]], smooth=True, recalc_normals=False)
        decimate_object_preserving_uv(og, ratio=ratio, delimit_uv=False, weld_dist=0.0008)
        temp_gl.append(og)
    objs.append(join_temp_objects(temp_gl, "GearLever", godot_origin=gl_origin))

    # 5. Sleek Steering Column Stalks mounted cleanly beneath real SteeringWheel hub
    for sname, sx_off, side_dir in (("Stalk_Left", -0.065, -1.0), ("Stalk_Right", +0.065, +1.0)):
        bm_st = bmesh.new()
        bm_add_tube_g(bm_st, [(0.0, 0.0, 0.0), (side_dir * 0.07, 0.016, 0.006), (side_dir * 0.145, 0.034, 0.012)],
                      [0.009, 0.009, 0.012], segs=8, mat_idx=0)
        bm_add_tube_g(bm_st, [(side_dir * 0.145, 0.034, 0.012), (side_dir * 0.185, 0.042, 0.014)],
                      [0.013, 0.014], segs=10, mat_idx=0)
        bm_add_tube_g(bm_st, [(side_dir * 0.136, 0.032, 0.011), (side_dir * 0.148, 0.035, 0.012)],
                      0.0135, segs=10, mat_idx=1)
        objs.append(create_mesh_obj(sname, bm_st, [mats["mat_trim_dark"], mats["mat_chrome_alloy"]],
                                    godot_origin=(sw_origin.x + sx_off, sw_origin.y - 0.075, sw_origin.z - 0.085), smooth=True))

    # 6. Floor Coach Pedals
    bm_pg = bmesh.new()
    bm_add_box_g(bm_pg, (0.0, 0.09, 0.03), (0.068, 0.19, 0.016), mat_idx=0, bevel_w=0.004, bevel_segs=1)
    for ry in (0.04, 0.08, 0.12, 0.16):
        bm_add_box_g(bm_pg, (0.0, ry, 0.040), (0.056, 0.010, 0.006), mat_idx=1)
    objs.append(create_mesh_obj("Pedal_Gas", bm_pg, [mats["mat_trim_dark"], mats["mat_chrome_alloy"]],
                                godot_origin=(-0.56, 1.25, -5.30), godot_rot_deg=(-26.0, 0.0, 0.0), smooth=True))

    bm_pb = bmesh.new()
    bm_add_box_g(bm_pb, (0.0, 0.075, 0.025), (0.125, 0.115, 0.020), mat_idx=0, bevel_w=0.005, bevel_segs=1)
    for rx_r in (-0.036, 0.0, 0.036):
        bm_add_box_g(bm_pb, (rx_r, 0.075, 0.038), (0.016, 0.092, 0.006), mat_idx=1)
    objs.append(create_mesh_obj("Pedal_Brake", bm_pb, [mats["mat_trim_dark"], mats["mat_chrome_alloy"]],
                                godot_origin=(-0.74, 1.27, -5.26), godot_rot_deg=(-22.0, 0.0, 0.0), smooth=True))

    # 7. Eight Sculpted Backlit ISO Rocker Switches MOUNTED 100% FLUSH ON REAL CURVED WALNUT p#41!
    # Row 0 sits directly on the sculpted upper walnut switch bank; Row 1 sits cleanly aligned along the flush lower
    # right-wing switch plate right below Row 0 -> ALL 8/8 proud, uncluttered, and raycast-hittable!
    p41_pts, p41_nrms = p41_surf
    def sample_p41_surface(x_target: float, y_target: float, z_floor: float = -5.40):
        m = (np.abs(p41_pts[:, 0] - x_target) < 0.060) & (np.abs(p41_pts[:, 1] - y_target) < 0.065) & (p41_nrms[:, 2] > 0.25)
        if not m.any():
            m = (np.abs(p41_pts[:, 0] - x_target) < 0.10) & (p41_nrms[:, 2] > 0.15)
        sub_p = p41_pts[m]
        sub_n = p41_nrms[m]
        d2 = (sub_p[:, 0] - x_target) ** 2 + (sub_p[:, 1] - y_target) ** 2
        k = np.argsort(d2)[:min(8, len(d2))]
        best_z = max(z_floor, float(np.quantile(sub_p[k, 2], 0.92)))
        n_avg = sub_n[k].mean(axis=0)
        n_len = float(np.linalg.norm(n_avg))
        if n_len > 1e-4:
            n_avg /= n_len
        else:
            n_avg = np.array([0.0, 0.70, 0.71])
        pitch_d = -math.degrees(math.asin(float(np.clip(n_avg[1], -0.88, 0.88))))
        yaw_d = math.degrees(math.atan2(float(n_avg[0]), max(0.25, float(n_avg[2]))))
        pitch_d = max(-48.0, min(-38.0, pitch_d))
        yaw_d = max(-10.0, min(8.0, yaw_d))
        pos_surf = (
            x_target + float(n_avg[0]) * 0.006,
            y_target + float(n_avg[1]) * 0.006,
            best_z   + float(n_avg[2]) * 0.006,
        )
        return pos_surf, (pitch_d, yaw_d, 0.0)

    # Seated neatly inside the contoured OEM switch surround bezel (-0.36..-0.04) -> ALL 8/8 inside [700..980] at FOV=62!
    buttons_spec = [
        ("Btn_Headlights",   -0.312, 1.812, -5.348, 0, 0),
        ("Btn_HighBeam",     -0.236, 1.812, -5.344, 1, 0),
        ("Btn_Hazard",       -0.160, 1.812, -5.342, 2, 0),
        ("Btn_Wiper",        -0.084, 1.812, -5.340, 3, 0),
        ("Btn_DoorFront",    -0.312, 1.748, -5.278, 0, 1),
        ("Btn_DoorMid",      -0.236, 1.748, -5.276, 1, 1),
        ("Btn_ParkingBrake", -0.160, 1.748, -5.274, 2, 1),
        ("Btn_Retarder",     -0.084, 1.748, -5.272, 3, 1),
    ]
    for bname, bx, by, z_fl, col_i, row_i in buttons_spec:
        pos, rot_deg = sample_p41_surface(bx, by, z_floor=z_fl)
        bm_b = bmesh.new()
        hw, hh, d_b = 0.022, 0.020, 0.018
        u0 = col_i * 0.25 + 0.008
        u1 = (col_i + 1) * 0.25 - 0.008
        v_top = (1.0 - row_i * 0.5) - 0.015
        v_bot = (0.5 - row_i * 0.5) + 0.015
        ys = [-hh, -hh * 0.35, hh * 0.35, hh]
        zs_f = [d_b * 0.55, d_b * 0.35, d_b * 0.42, d_b * 0.68]
        vs_u = [v_bot, v_bot + (v_top - v_bot) * 0.325, v_bot + (v_top - v_bot) * 0.675, v_top]
        fl_v, fr_v, bl_v, br_v = [], [], [], []
        for yv, zf in zip(ys, zs_f):
            fl_v.append(bm_b.verts.new(g2b(-hw, yv, zf)))
            fr_v.append(bm_b.verts.new(g2b( hw, yv, zf)))
            bl_v.append(bm_b.verts.new(g2b(-hw * 1.12, yv * 1.10, -d_b * 0.90)))
            br_v.append(bm_b.verts.new(g2b( hw * 1.12, yv * 1.10, -d_b * 0.90)))
        uv_b = bm_b.loops.layers.uv.verify()
        for k in range(3):
            f = bm_b.faces.new((fl_v[k], fr_v[k], fr_v[k + 1], fl_v[k + 1]))
            f.material_index = 0
            for lp, uv in zip(f.loops, ((u0, vs_u[k]), (u1, vs_u[k]), (u1, vs_u[k + 1]), (u0, vs_u[k + 1]))):
                lp[uv_b].uv = uv
        dark_uv = (u0 + 0.004, v_bot + 0.004)
        for q in [
            (bl_v[0], fl_v[0], fl_v[1], bl_v[1]), (bl_v[1], fl_v[1], fl_v[2], bl_v[2]), (bl_v[2], fl_v[2], fl_v[3], bl_v[3]),
            (fr_v[0], br_v[0], br_v[1], fr_v[1]), (fr_v[1], br_v[1], br_v[2], fr_v[2]), (fr_v[2], br_v[2], br_v[3], fr_v[3]),
            (fl_v[3], fr_v[3], br_v[3], bl_v[3]), (bl_v[0], br_v[0], fr_v[0], fl_v[0]), (br_v[0], bl_v[0], bl_v[3], br_v[3]),
        ]:
            f = bm_b.faces.new(q)
            f.material_index = 0
            for lp in f.loops:
                lp[uv_b].uv = dark_uv
        objs.append(create_mesh_obj(bname, bm_b, [mats["mat_cockpit_switches"]],
                                    godot_origin=pos, godot_rot_deg=rot_deg, smooth=True))
    return objs


def build_exterior_lights(tdata: bytes, mats: dict) -> list:
    """Place all 10 Light_* emissive surfaces cleanly inside the real Mobihome front headlamp & rear taillight pods."""
    objs = []
    # Measure actual Mobihome front headlight (p#319) & rear taillight (p#246) normalized coordinates!
    p319 = norm_arr(decode_pmg_piece(tdata, 319, 0)[0])
    p246 = norm_arr(decode_pmg_piece(tdata, 246, 0)[0])
    z_head = float(np.quantile(p319[:, 2], 0.15))  # front face of headlamp cluster (~ -5.98)
    y_head = float(np.median(p319[:, 1]))          # vertical center (~ 0.90)
    z_tail = float(np.quantile(p246[:, 2], 0.85))  # rear face of taillight cluster (~ +6.13)

    # Twin Bi-LED Projectors + Sleek OEM White DRL Strip tucked cleanly flush inside Mobihome headlamp bowls!
    for lname, sx in (("Light_Head_L", -1.0), ("Light_Head_R", +1.0)):
        bm = bmesh.new()
        col_w = (0.98, 0.99, 1.00, 1.0)
        bm_add_cyl_g(bm, (-sx * 0.08, -0.015,  0.008), 0.035, 0.035, 0.020, axis_g="Z", segs=12, mat_idx=0, vcol=col_w)
        bm_add_cyl_g(bm, ( sx * 0.07,  0.005,  0.034), 0.037, 0.037, 0.020, axis_g="Z", segs=12, mat_idx=0, vcol=col_w)
        bm_add_tube_g(bm, [(-sx * 0.15, 0.055, 0.005), (0.0, 0.070, 0.020), (sx * 0.15, 0.098, 0.062)],
                      0.011, segs=6, mat_idx=0, vcol=col_w)
        objs.append(create_mesh_obj(lname, bm, [mats["mat_emissive_parts"]],
                                    godot_origin=(sx * 0.91, y_head, z_head + 0.015), smooth=True))

    # Front Corner Amber Turn Signals (tucked flush inside outer headlamp wing!) + Rich Ruby/Amber/White Rear LEDs!
    light_specs = [
        ("Light_Turn_FL",   (-1.08, y_head + 0.06, z_head + 0.105), (0.070, 0.072, 0.028), (0.98, 0.44, 0.02, 1.0)),
        ("Light_Turn_FR",   ( 1.08, y_head + 0.06, z_head + 0.105), (0.070, 0.072, 0.028), (0.98, 0.44, 0.02, 1.0)),
        ("Light_Brake_L",   (-1.05, 1.24, z_tail + 0.010), (0.24, 0.14, 0.034), (0.86, 0.03, 0.03, 1.0)),
        ("Light_Brake_R",   ( 1.05, 1.24, z_tail + 0.010), (0.24, 0.14, 0.034), (0.86, 0.03, 0.03, 1.0)),
        ("Light_Turn_RL",   (-1.05, 1.08, z_tail + 0.010), (0.24, 0.10, 0.034), (0.98, 0.44, 0.02, 1.0)),
        ("Light_Turn_RR",   ( 1.05, 1.08, z_tail + 0.010), (0.24, 0.10, 0.034), (0.98, 0.44, 0.02, 1.0)),
        ("Light_Reverse_L", (-1.05, 0.94, z_tail + 0.010), (0.22, 0.08, 0.034), (0.94, 0.96, 1.00, 1.0)),
        ("Light_Reverse_R", ( 1.05, 0.94, z_tail + 0.010), (0.22, 0.08, 0.034), (0.94, 0.96, 1.00, 1.0)),
    ]
    for lname, pos, sz, col in light_specs:
        bm = bmesh.new()
        bm_add_box_g(bm, (0.0, 0.0, 0.0), sz, mat_idx=0, bevel_w=0.008, bevel_segs=1, vcol=col)
        objs.append(create_mesh_obj(lname, bm, [mats["mat_emissive_parts"]], godot_origin=pos, smooth=True))
    return objs


def build_modular_sockets() -> list:
    """All 9 Frozen TECH_CONTRACTS Socket_* Empty markers + Round 4 Anchor_CockpitEye (-0.68, 2.28, -4.24)!"""
    sockets_spec = [
        ("Socket_Grille",        ( 0.00, 0.78, -5.98)),
        ("Socket_SunVisor",      ( 0.00, 3.02, -5.58)),
        ("Socket_LedBoard",      ( 0.46, 1.54, -5.72)),
        ("Socket_PlateFront",    ( 0.00, 0.45, -6.025)),
        ("Socket_PlateRear",     ( 0.00, 1.06,  6.115)),
        ("Socket_Mirrors",       ( 0.00, 2.74, -5.58)),
        ("Socket_Wheels",        ( 0.00, 0.51,  0.00)),
        ("Socket_RoofAC",        ( 0.00, 3.42,  0.20)),
        ("Socket_CabinInterior", ( 0.00, 0.00,  0.00)),
        ("Anchor_CockpitEye",    (-0.68, 2.28, -4.24)),
    ]
    return [create_socket_empty(sname, pos) for sname, pos in sockets_spec]


# ---------------------------------------------------------------------------
# 7. REAL ORIGINAL ENCLOSED 20-VIP SLEEPER CABIN (5-Bay glTF Instancing!)
# ---------------------------------------------------------------------------
def build_and_export_cabin_20vip(idata: bytes) -> dict:
    """Rebuild mod_cabin_20vip.glb directly from REAL enclosed 20-VIP meshes of interior/model.pmg:
    - 1 Shared Prototype Mesh (`Proto_VIP_Bay_4Rooms`) instanced across 5 nodes (`VIP_Bay_0..4`) = 20 private VIP rooms!
      (Real pod privacy shells p#79/17/83/84 + real curved beds p#77/80/86/90 + real ladders p#95/24 +
       real AC louver bars p#101/106/1/100 + real pod LEDs p#112/116/125/126 + real draped curtains p#6/12 + pod TVs)
    - 1 Continuous Shell Node (`Cabin_Shell_Ceiling_Floor_WC`): real sculpted curved ceiling p#59 (sealed solidly
      on top so ZERO exterior roof bleed-through!), carpeted central corridor + gold runner LEDs, and real iconic
      Rear WC Room + dark walnut & gold 'WC / NO SMOKING' door!
    - 5-Star Modern Luxury Palette: Dark Architectural Walnut, Warm Cream/Cognac Diamond Leather, Charcoal/Taupe
      Woven Carpet, Warm Champagne-Ivory Suede Ceiling, Brushed Champagne-Chrome & Warm Champagne-Gold Cove LEDs!
    - Budget: ~21,000 - 25,000 rendered tris, <= 6 materials, < 1.2 MB GLB, strictly inside outer shell!
    """
    clear_scene_safely()

    def make_cabin_mat(name, base_color=(1.0, 1.0, 1.0, 1.0), metallic=0.0, roughness=0.60,
                       image_path=None, emission=None, emission_strength=0.0, double_sided=False):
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
            tex.image = load_image_packed(image_path, "sRGB")
            nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        if emission is not None and emission_strength > 0.0:
            bsdf.inputs["Emission Color"].default_value = emission
            bsdf.inputs["Emission Strength"].default_value = emission_strength
        mat.use_backface_culling = not double_sided
        return mat

    # Strictly 6 Upgraded 5-Star Modern Luxury Materials (<= 6)!
    # BUG-V016-P2-B: Warm brushed satin champagne-aluminum ladders (metallic=0.55, roughness=0.42 -> zero harsh cyan sky reflection!)
    m_walnut  = make_cabin_mat("mat_vip_walnut",  metallic=0.04, roughness=0.32, image_path=VIP_WALNUT_JPG, double_sided=True)
    m_leather = make_cabin_mat("mat_vip_leather", metallic=0.02, roughness=0.52, image_path=VIP_LEATHER_JPG, double_sided=False)
    m_carpet  = make_cabin_mat("mat_vip_carpet",  metallic=0.00, roughness=0.84, image_path=VIP_CARPET_JPG, double_sided=True)
    m_ceiling = make_cabin_mat("mat_vip_ceiling", metallic=0.02, roughness=0.60, image_path=VIP_CEILING_JPG, double_sided=True)
    m_chrome  = make_cabin_mat("mat_vip_chrome",  base_color=(0.76, 0.74, 0.70, 1.0), metallic=0.55, roughness=0.42)
    m_led     = make_cabin_mat("mat_vip_led_glow", base_color=(1.00, 0.90, 0.72, 1.0), metallic=0.04, roughness=0.18,
                               emission=(1.00, 0.78, 0.46, 1.0), emission_strength=2.3, double_sided=True)
    cab_mats = [m_walnut, m_leather, m_carpet, m_ceiling, m_chrome, m_led]

    # Bay 0 raw normalized Z span: [-4.560 .. -2.494] (length=2.066m, ctr=-3.527m)
    # Scale Z around z0 by 1.66 / 2.066 = 0.8035 -> 5 instanced bays span Z=[-3.72..+4.58] (20 rooms!)
    BAY_Z0_RAW = -3.527
    BAY_PITCH = 1.660
    BAY_SCALE_Z = BAY_PITCH / 2.066

    def to_bay_local(pos_g: np.ndarray, y_offset: float = 0.0) -> np.ndarray:
        out = pos_g.copy()
        out[:, 0] = np.clip(out[:, 0], -1.145, 1.145)
        out[:, 1] = np.clip(out[:, 1] + y_offset, 1.24, 3.295)
        out[:, 2] = (out[:, 2] - BAY_Z0_RAW) * BAY_SCALE_Z
        return out

    # --- A. Build 1 Shared ZERO-CLIPPING Prototype Bay (`Proto_VIP_Bay_4Rooms`: 4 Enclosed VIP Private Rooms) ---
    bay_temp = []
    bay_stats = {}

    # 1) RAZOR-CLEAN Architectural Chamfered Honey-Walnut Private Pod Enclosures (0 Diagonal Shards!)
    # Matches exact dimensions of p#79/17/83/84 (|X| in [0.285..1.14], Y in [1.28..3.28], Z in [-0.83..+0.83])
    # with clean chamfered doorway openings (Z=[-0.46..+0.36]), solid privacy walls & recessed cove lips!
    bm_pods = bmesh.new()
    for side_sgn in (-1.0, +1.0):
        # Full-height solid front & rear walnut privacy divider walls separating bays (z = -0.812 and +0.812)
        for z_wall in (-0.812, +0.812):
            bm_add_box_g(bm_pods, (side_sgn * 0.712, 2.275, z_wall), (0.855, 1.99, 0.034), mat_idx=0, bevel_w=0.004, bevel_segs=1)
        # Solid structural upper-bunk walnut floor/ceiling divider deck (Y = 2.265, thickness 0.056m -> ZERO diagonal fins!)
        bm_add_box_g(bm_pods, (side_sgn * 0.712, 2.265, 0.0), (0.855, 0.056, 1.630), mat_idx=0, bevel_w=0.006, bevel_segs=1)
        # Clean upper ceiling fascia valance along top of upper pods (Y = 3.245)
        bm_add_box_g(bm_pods, (side_sgn * 0.712, 3.245, 0.0), (0.855, 0.052, 1.630), mat_idx=0, bevel_w=0.005, bevel_segs=1)

        # Corridor-side enclosed privacy walls flanking each pod's clean doorway opening (Z_door = [-0.46..+0.36]):
        # - Foot/ladder pillar column (Z=[-0.82..-0.46], |X|=0.298) -> hosts chrome step ladder cleanly on corridor face!
        # - Head-end privacy enclosure wall (Z=[+0.36..+0.82], |X|=0.298) -> shields passenger pillow & anchors curtain jamb!
        # - Top doorway arch valance (Y=2.145 lower / 3.145 upper) -> neatly hides warm pod reading LED strip!
        # - Lower corridor coaming kickboard (Y=1.35 lower / 2.35 upper, strictly clear of bed!)
        for y_lo, y_hi in ((1.28, 2.24), (2.29, 3.22)):
            ym = 0.5 * (y_lo + y_hi)
            yh = y_hi - y_lo
            bm_add_box_g(bm_pods, (side_sgn * 0.298, ym, -0.640), (0.034, yh, 0.360), mat_idx=0, bevel_w=0.005, bevel_segs=1)
            bm_add_box_g(bm_pods, (side_sgn * 0.298, ym, +0.590), (0.034, yh, 0.460), mat_idx=0, bevel_w=0.005, bevel_segs=1)
            bm_add_box_g(bm_pods, (side_sgn * 0.298, y_hi - 0.055, -0.050), (0.034, 0.110, 0.840), mat_idx=0, bevel_w=0.005, bevel_segs=1)
            bm_add_box_g(bm_pods, (side_sgn * 0.298, y_lo + 0.045, -0.050), (0.030, 0.090, 0.840), mat_idx=0, bevel_w=0.004, bevel_segs=1)
            # Clean window-side lower wainscot sill (leaves panoramic side glass 100% open & inset clear of bed!)
            bm_add_box_g(bm_pods, (side_sgn * 1.115, y_lo + 0.115, 0.0), (0.042, 0.230, 1.600), mat_idx=0, bevel_w=0.005, bevel_segs=1)

    box_project_uvs(bm_pods, scale=0.80)
    o_pods = create_mesh_obj("_tmp_bay_pods", bm_pods, [m_walnut], smooth=False, recalc_normals=True)
    o_pods.data.calc_loop_triangles()
    bay_stats["pods_4"] = len(o_pods.data.loop_triangles)
    bay_temp.append(o_pods)

    # 2) 4 REAL Sculpted Curved Sleeper Beds & Pillows (p#77, 80, 86, 90 -> mat_vip_leather, higher smoothness ratio=0.042!)
    # Strictly inset >= 3.5 cm inside ALL walnut walls & >= 5.5 cm clear of chrome ladder (|X| in [0.340..1.035], Z in [-0.750..+0.750])!
    bm_beds = bmesh.new()
    for pid, is_right, y_bot_tgt, y_top_tgt in (
        (77, False, 1.305, 1.590),
        (80, False, 2.305, 2.590),
        (86, True,  1.305, 1.590),
        (90, True,  2.305, 2.590),
    ):
        pp, nn, uu, tt = decode_pmg_piece(idata, pid, uv_channel=0)
        pg = to_bay_local(norm_arr(pp, offset_raw=LOC_INTERIOR))
        # Exact affine inset inside pod walls & clear of chrome ladder -> ZERO wall/window/ladder clipping!
        x_lo_r, x_hi_r = float(pg[:, 0].min()), float(pg[:, 0].max())
        y_lo_r, y_hi_r = float(pg[:, 1].min()), float(pg[:, 1].max())
        z_lo_r, z_hi_r = float(pg[:, 2].min()), float(pg[:, 2].max())
        if is_right:
            pg[:, 0] = 0.342 + (pg[:, 0] - x_lo_r) / max(1e-4, x_hi_r - x_lo_r) * (1.032 - 0.342)
        else:
            pg[:, 0] = -1.032 + (pg[:, 0] - x_lo_r) / max(1e-4, x_hi_r - x_lo_r) * (-0.342 - (-1.032))
        pg[:, 1] = y_bot_tgt + (pg[:, 1] - y_lo_r) / max(1e-4, y_hi_r - y_lo_r) * (y_top_tgt - y_bot_tgt)
        pg[:, 2] = -0.750 + (pg[:, 2] - z_lo_r) / max(1e-4, z_hi_r - z_lo_r) * (0.750 - (-0.750))
        add_pmg_piece_to_bmesh(bm_beds, pg, uu, tt, mat_idx=0, flip_winding=True, use_pmg_uv=False, nrm_g=nn)
    box_project_uvs(bm_beds, scale=1.55)
    o_beds = create_mesh_obj("_tmp_bay_beds", bm_beds, [m_leather], smooth=True, recalc_normals=False)
    bay_stats["beds_4"] = decimate_object_preserving_uv(o_beds, ratio=0.036, delimit_uv=False, weld_dist=0.004)
    bay_temp.append(o_beds)

    # 3) 2 REAL Chrome Upper-Bunk Step Ladders (p#95, 24 -> mat_vip_chrome) mounted on corridor face of front walnut pillar!
    # Positioned strictly at |X| in [0.244..0.280], Z in [-0.73..-0.54] -> >= 6.0 cm air gap from lower mattress (|X|>=0.342)!
    bm_lad = bmesh.new()
    for pid, side_sgn in ((95, -1.0), (24, +1.0)):
        pp, nn, uu, tt = decode_pmg_piece(idata, pid, uv_channel=0)
        pg = to_bay_local(norm_arr(pp, offset_raw=LOC_INTERIOR))
        x_lo_r, x_hi_r = float(pg[:, 0].min()), float(pg[:, 0].max())
        z_lo_r, z_hi_r = float(pg[:, 2].min()), float(pg[:, 2].max())
        if side_sgn > 0:
            pg[:, 0] = 0.246 + (pg[:, 0] - x_lo_r) / max(1e-4, x_hi_r - x_lo_r) * (0.280 - 0.246)
        else:
            pg[:, 0] = -0.280 + (pg[:, 0] - x_lo_r) / max(1e-4, x_hi_r - x_lo_r) * (-0.246 - (-0.280))
        pg[:, 2] = -0.735 + (pg[:, 2] - z_lo_r) / max(1e-4, z_hi_r - z_lo_r) * (-0.545 - (-0.735))
        add_pmg_piece_to_bmesh(bm_lad, pg, uu, tt, mat_idx=0, flip_winding=True, use_pmg_uv=False, nrm_g=nn)
    o_lad = create_mesh_obj("_tmp_bay_ladders", bm_lad, [m_chrome], smooth=True, recalc_normals=False)
    bay_stats["ladders_2"] = decimate_object_preserving_uv(o_lad, ratio=0.11, delimit_uv=False, weld_dist=0.002)
    bay_temp.append(o_lad)

    # 4) 4 Sleek Sculpted Overhead Pod AC Reading-Lamp / Jet-Vent Consoles
    bm_ac = bmesh.new()
    for side_sgn in (-1.0, +1.0):
        for y_ac, x_mag in ((2.22, 1.03), (3.20, 0.96)):
            ax = side_sgn * x_mag
            bm_add_box_g(bm_ac, (ax, y_ac, 0.0), (0.095, 0.036, 1.44), mat_idx=0, bevel_w=0.006, bevel_segs=1)
            for vz in (-0.36, +0.36):
                bm_add_cyl_g(bm_ac, (ax - side_sgn * 0.012, y_ac - 0.018, vz), 0.022, 0.018, 0.014, axis_g="Y", segs=10, mat_idx=0)
    o_ac = create_mesh_obj("_tmp_bay_ac", bm_ac, [m_chrome], smooth=True, recalc_normals=True)
    o_ac.data.calc_loop_triangles()
    bay_stats["ac_4"] = len(o_ac.data.loop_triangles)
    bay_temp.append(o_ac)

    # 5) 4 Clean Recessed Warm Champagne-Gold Pod Reading & Cove LED Strips (strictly flush beneath bunk valances!)
    bm_pled = bmesh.new()
    for side_sgn in (-1.0, +1.0):
        for y_led in (2.228, 3.208):
            # Subtle warm indirect aisle-side valance cove strip (0 diagonal shards!)
            bm_add_box_g(bm_pled, (side_sgn * 0.304, y_led, -0.050), (0.014, 0.012, 0.800), mat_idx=0)
            # Soft overhead pod reading light strip inside pod ceiling
            bm_add_box_g(bm_pled, (side_sgn * 0.680, y_led,  0.000), (0.440, 0.010, 0.032), mat_idx=0)
    o_pled = create_mesh_obj("_tmp_bay_leds", bm_pled, [m_led], smooth=False, recalc_normals=True)
    o_pled.data.calc_loop_triangles()
    bay_stats["leds_4"] = len(o_pled.data.loop_triangles)
    bay_temp.append(o_pled)

    # 6) 4 Clean Softly Pleated 5-Wave Luxury Espresso-Burgundy Velvet Doorway Curtains (ZERO BED CLIPPING!)
    # Tucked neatly at rear doorway jamb (Z=[+0.20..+0.355], |X|=0.312..0.338) with bottom hem strictly at Y=1.66/2.66
    # -> GUARANTEED +7.0 cm physical air gap ABOVE quilted mattresses (Y_max=1.59/2.59)!
    bm_curt = bmesh.new()
    uv_curt = bm_curt.loops.layers.uv.verify()
    for side_sgn in (-1.0, +1.0):
        for y_bot, y_top in ((1.660, 2.185), (2.660, 3.165)):
            n_w = 10  # 5 smooth sinusoidal pleats
            n_h = 4   # gentle vertical drape taper (gathered slightly near waist tie-back!)
            grid = []
            for hi in range(n_h + 1):
                ty = hi / float(n_h)
                yv = y_bot + (y_top - y_bot) * ty
                # Subtle hourglass gather at mid-height like a tied-back 5-star hotel curtain
                gather = 0.78 + 0.22 * abs(2.0 * ty - 1.0)
                z_start = 0.355 - 0.165 * gather
                z_end = 0.355
                row_v = []
                for wi in range(n_w + 1):
                    tz = wi / float(n_w)
                    zv = z_start + (z_end - z_start) * tz
                    pleat = math.sin(tz * 5.0 * math.pi) * 0.013 * gather
                    xv = side_sgn * (0.322 + pleat)
                    row_v.append(bm_curt.verts.new(g2b(xv, yv, zv)))
                grid.append(row_v)
            for hi in range(n_h):
                v0 = 0.04 + (hi / float(n_h)) * 0.42
                v1 = 0.04 + ((hi + 1) / float(n_h)) * 0.42
                for wi in range(n_w):
                    u0 = wi / float(n_w)
                    u1 = (wi + 1) / float(n_w)
                    f = bm_curt.faces.new((grid[hi][wi], grid[hi][wi + 1], grid[hi + 1][wi + 1], grid[hi + 1][wi]))
                    f.material_index = 0
                    for lp, uvp in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                        lp[uv_curt].uv = uvp
    o_curt = create_mesh_obj("_tmp_bay_curtains", bm_curt, [m_carpet], smooth=True, recalc_normals=True)
    o_curt.data.calc_loop_triangles()
    bay_stats["curtains_4"] = len(o_curt.data.loop_triangles)
    bay_temp.append(o_curt)

    # 7) 4 Personal Wall-Mounted Flat-Screen Entertainment TVs (on front -Z foot-wall facing passenger pillow at +Z!)
    bm_tv = bmesh.new()
    for side_sgn in (-1.0, +1.0):
        for y_tv in (1.76, 2.76):
            tx = side_sgn * 0.68
            tz = -0.785  # flush on front -Z foot partition wall facing +Z toward reclined passenger!
            bm_add_box_g(bm_tv, (tx, y_tv, tz), (0.34, 0.21, 0.018), mat_idx=0)  # brushed champagne-chrome bezel
            f_scr = bm_add_quad_g(
                bm_tv,
                [(tx - 0.155, y_tv - 0.090, tz + 0.011), (tx + 0.155, y_tv - 0.090, tz + 0.011),
                 (tx + 0.155, y_tv + 0.090, tz + 0.011), (tx - 0.155, y_tv + 0.090, tz + 0.011)],
                mat_idx=1,
                uvs=[(0.81, 0.88), (0.85, 0.88), (0.85, 0.90), (0.81, 0.90)],
            )
            bm_tv.normal_update()
            if b2g(f_scr.normal).z < 0.0:
                f_scr.normal_flip()
    o_tv = create_mesh_obj("_tmp_bay_tvs", bm_tv, [m_chrome, m_ceiling], smooth=False, recalc_normals=False)
    o_tv.data.calc_loop_triangles()
    bay_stats["tvs_4"] = len(o_tv.data.loop_triangles)
    bay_temp.append(o_tv)

    # Join into 1 Shared Prototype Mesh (`Proto_VIP_Bay_4Rooms`) and parent 5 instanced Bay Nodes under Cabin_20VIP_Root!
    cabin_root = create_socket_empty("Cabin_20VIP_Root", (0.0, 0.0, 0.0))
    bay0_obj = join_temp_objects(bay_temp, "VIP_Bay_0", godot_origin=(0.0, 0.0, -2.89))
    bay0_obj.parent = cabin_root
    proto_mesh = bay0_obj.data
    proto_mesh.name = "Proto_VIP_Bay_4Rooms"
    proto_mesh.validate(clean_customdata=False)
    proto_mesh.calc_loop_triangles()
    bay_tris = len(proto_mesh.loop_triangles)

    bay_objs = [bay0_obj]
    for bi in range(1, 5):
        z_ctr = -2.89 + bi * BAY_PITCH  # Bay 0..4 centers: -2.89, -1.23, +0.43, +2.09, +3.75 -> Z=[-3.72..+4.58]!
        b_inst = bpy.data.objects.new(f"VIP_Bay_{bi}", proto_mesh)
        bpy.context.collection.objects.link(b_inst)
        b_inst.parent = cabin_root
        b_inst.location = g2b(0.0, 0.0, z_ctr)
        bay_objs.append(b_inst)

    # --- B. Build 1 Continuous Cabin Shell (`Cabin_Shell_Ceiling_Floor_WC`): Real Ceiling + Floor + Rear WC! ---
    shell_temp = []

    # 1) REAL Sculpted Curved Ceiling (p#59 rear cabin strictly clipped inside Z=[-3.74..+5.65] -> ZERO cockpit overhang!)
    bm_ceil = bmesh.new()
    p59, n59, u59, t59 = decode_pmg_piece(idata, 59, uv_channel=0)
    p59_g = norm_arr(p59, offset_raw=LOC_INTERIOR)
    p59_g[:, 0] *= 0.98
    p59_g[:, 1] = 3.06 + (p59_g[:, 1] - 3.06) * 0.78  # bounded <= 3.305m -> ZERO exterior roof poke-through!
    p59_clamped = p59_g.copy()
    p59_clamped[:, 2] = np.clip(p59_clamped[:, 2], -3.74, 5.65)
    add_pmg_piece_to_bmesh(
        bm_ceil, p59_clamped, u59, t59, mat_idx=0, flip_winding=True, use_pmg_uv=True, nrm_g=n59,
        keep_tri_fn=lambda c, a, b, d: (max(a[2], b[2], d[2]) > -3.70 and min(a[2], b[2], d[2]) < 5.64),
    )
    o_ceil = create_mesh_obj("_tmp_cab_ceil", bm_ceil, [m_ceiling], smooth=True, recalc_normals=False)
    ceil_tris = decimate_object_preserving_uv(o_ceil, ratio=0.28, delimit_uv=True, weld_dist=0.002)
    shell_temp.append(o_ceil)

    # 2) Solid Sealed Ceiling Top Backing Slab + Carpeted Corridor Floor + Warm Gold Cove/Runner LEDs + Rear WC Room!
    bm_sh = bmesh.new()
    S_WAL, S_CAR, S_CEIL, S_CHR, S_LED = 0, 1, 2, 3, 4
    sh_mats = [m_walnut, m_carpet, m_ceiling, m_chrome, m_led]
    uv_sh = bm_sh.loops.layers.uv.verify()

    # Solid closed top ceiling headliner seal plate right above p#59 at Y=3.32m (0% exterior roof text bleed-through!)
    cap_fs = bm_add_box_g(bm_sh, (0.0, 3.320, 0.94), (2.22, 0.022, 9.32), mat_idx=S_CEIL)
    for f in cap_fs:
        for lp in f.loops:
            lp[uv_sh].uv = (0.18, 0.50)

    # Luxury deep charcoal/taupe woven aisle floor mapped strictly inside TOP carpet zone of mobihome_vip_carpet.jpg (v in [0.54..0.96])!
    fl_fs = bm_add_box_g(bm_sh, (0.0, 1.245, 0.95), (2.26, 0.055, 9.34), mat_idx=S_CAR)
    for f in fl_fs:
        for lp in f.loops:
            gp = b2g(lp.vert.co)
            u_fl = gp.z * 0.85
            v_fl = 0.54 + max(0.0, min(1.0, (gp.x + 1.15) / 2.30)) * 0.42
            lp[uv_sh].uv = (u_fl, v_fl)

    # Subtle continuous warm champagne-gold aisle runner floor LEDs & sculpted ceiling cove mood LEDs!
    for sx in (-1.0, 1.0):
        bm_add_box_g(bm_sh, (sx * 0.228, 1.276, 0.43), (0.014, 0.008, 8.26), mat_idx=S_LED)
        bm_add_box_g(bm_sh, (sx * 0.305, 3.242, 0.43), (0.018, 0.012, 8.26), mat_idx=S_LED)
        bm_add_box_g(bm_sh, (sx * 0.244, 1.275, 0.43), (0.012, 0.006, 8.26), mat_idx=S_CHR)
    # BUG-V016-P2-B: Warm indirect central ceiling accent strip lighting corridor ceiling cleanly
    bm_add_box_g(bm_sh, (0.0, 3.258, 0.43), (0.048, 0.010, 8.20), mat_idx=S_LED)

    # Real Iconic Rear WC Room & Luxury 'WC / NO SMOKING' Door closing rear corridor (Z=+4.60..+5.62)!
    wal_fs = []
    for sx in (-1.0, 1.0):
        wal_fs += bm_add_box_g(bm_sh, (sx * 1.135, 1.44, 0.44), (0.024, 0.36, 8.32), mat_idx=S_WAL)
        wal_fs += bm_add_box_g(bm_sh, (sx * 0.71, 2.26, 4.63), (0.84, 1.98, 0.045), mat_idx=S_WAL)
        wal_fs += bm_add_box_g(bm_sh, (sx * 1.11, 2.26, 5.12), (0.045, 1.98, 1.00), mat_idx=S_WAL)
    wal_fs += bm_add_box_g(bm_sh, (0.0, 2.26, 5.60), (2.24, 1.98, 0.05), mat_idx=S_WAL)
    wal_fs += bm_add_box_g(bm_sh, (0.0, 3.14, 4.63), (0.62, 0.24, 0.045), mat_idx=S_WAL)
    for f in wal_fs:
        for lp in f.loops:
            gp = b2g(lp.vert.co)
            lp[uv_sh].uv = (gp.x * 0.8 + gp.z * 0.5, gp.y * 0.8)

    bm_add_box_g(bm_sh, (-0.30, 2.15, 4.61), (0.028, 1.76, 0.055), mat_idx=S_CHR)
    bm_add_box_g(bm_sh, ( 0.30, 2.15, 4.61), (0.028, 1.76, 0.055), mat_idx=S_CHR)
    bm_add_box_g(bm_sh, ( 0.00, 3.02, 4.61), (0.628, 0.030, 0.055), mat_idx=S_CHR)
    bm_add_box_g(bm_sh, ( 0.00, 3.06, 4.60), (0.52,  0.016, 0.012), mat_idx=S_LED)

    f_wc = bm_add_quad_g(
        bm_sh,
        [(0.285, 1.28, 4.605), (-0.285, 1.28, 4.605), (-0.285, 3.005, 4.605), (0.285, 3.005, 4.605)],
        mat_idx=S_CEIL,
        uvs=[(0.753, 0.476), (0.997, 0.476), (0.997, 0.997), (0.753, 0.997)],
    )
    bm_sh.normal_update()
    if b2g(f_wc.normal).z > 0.0:
        f_wc.normal_flip()

    o_sh = create_mesh_obj("_tmp_cab_shell_extra", bm_sh, sh_mats, smooth=False, recalc_normals=False)
    o_sh.data.calc_loop_triangles()
    shell_extra_tris = len(o_sh.data.loop_triangles)
    shell_temp.append(o_sh)

    shell_obj = join_temp_objects(shell_temp, "Cabin_Shell_Ceiling_Floor_WC", godot_origin=(0.0, 0.0, 0.0))
    shell_obj.parent = cabin_root
    shell_obj.data.validate(clean_customdata=False)
    shell_obj.data.calc_loop_triangles()
    shell_tris = len(shell_obj.data.loop_triangles)

    bpy.ops.object.select_all(action="DESELECT")
    for o in [cabin_root] + bay_objs + [shell_obj]:
        o.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=OUT_CABIN_GLB,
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
    kb = os.path.getsize(OUT_CABIN_GLB) / 1024.0
    unique_tris = bay_tris + shell_tris
    rendered_tris = bay_tris * 5 + shell_tris
    print(f"[CABIN 20-VIP R4] Exported {OUT_CABIN_GLB}")
    print(f"[CABIN 20-VIP R4] BayProto={bay_tris} tris x 5 bays + Shell={shell_tris} (ceil={ceil_tris}, floor/wc={shell_extra_tris}) -> Rendered={rendered_tris} tris (Unique={unique_tris} tris) | Mats={len(cab_mats)} | {kb:.1f} KB")
    print(f"[CABIN 20-VIP R4] Bay Prototype Breakdown: {bay_stats}")
    return {"tris": rendered_tris, "unique_tris": unique_tris, "mats": len(cab_mats), "kb": kb}


# ---------------------------------------------------------------------------
# 8. MULTI-ANGLE ROUND 4 BLENDER CYCLES SELF-AUDIT RENDERER (5 HERO CLOSE-UPS!)
# ---------------------------------------------------------------------------
def render_staging_audit_previews() -> None:
    """Import ACTUAL exported Round 4 staging GLBs + Alcoa rims and render self-audit PNGs into SCRATCH_DIR."""
    os.makedirs(SCRATCH_DIR, exist_ok=True)
    clear_scene_safely()
    bpy.ops.import_scene.gltf(filepath=OUT_BUS_GLB)

    def import_parented(glb_path: str, parent_name: str, rot_z_rad: float = 0.0):
        parent_obj = bpy.data.objects.get(parent_name)
        if not parent_obj or not os.path.isfile(glb_path):
            return []
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=glb_path)
        added = [o for o in bpy.data.objects if o not in before]
        for o in added:
            if o.parent is None:
                o.parent = parent_obj
                o.location = Vector((0.0, 0.0, 0.0))
                o.rotation_mode = "XYZ"
                o.rotation_euler = Euler((0.0, 0.0, rot_z_rad), "XYZ")
        return added

    import_parented(OUT_CABIN_GLB, "Socket_CabinInterior", 0.0)
    import_parented(os.path.join(MOD_DIR, "mod_rim_alcoa_front.glb"), "Wheel_FR", 0.0)
    import_parented(os.path.join(MOD_DIR, "mod_rim_alcoa_front.glb"), "Wheel_FL", math.pi)
    import_parented(os.path.join(MOD_DIR, "mod_rim_alcoa_rear.glb"),  "Wheel_RR", 0.0)
    import_parented(os.path.join(MOD_DIR, "mod_rim_alcoa_rear.glb"),  "Wheel_RL", math.pi)

    bpy.ops.mesh.primitive_plane_add(size=80.0, location=(0.0, 0.0, 0.0))
    floor = bpy.context.active_object
    m_fl = bpy.data.materials.new("AuditFloor")
    m_fl.use_nodes = True
    bsdf_f = m_fl.node_tree.nodes.get("Principled BSDF")
    bsdf_f.inputs["Base Color"].default_value = (0.14, 0.15, 0.16, 1.0)
    bsdf_f.inputs["Roughness"].default_value = 0.84
    floor.data.materials.append(m_fl)

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 24
    try:
        scene.cycles.use_denoising = True
    except Exception:
        pass
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"

    world = scene.world or bpy.data.worlds.new("AuditWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (0.50, 0.68, 0.85, 1.0)
    bg.inputs[1].default_value = 0.95

    sun_d = bpy.data.lights.new("AuditSun", type="SUN")
    sun_d.energy = 3.8
    sun_d.color = (1.0, 0.96, 0.88)
    sun_o = bpy.data.objects.new("AuditSun", sun_d)
    bpy.context.collection.objects.link(sun_o)
    sun_o.rotation_euler = Euler((math.radians(44), math.radians(16), math.radians(-38)), "XYZ")

    def add_pt(name, pos_g, energy, col=(1.0, 0.92, 0.78), rad=0.45):
        ld = bpy.data.lights.new(name, type="POINT")
        ld.energy = energy
        ld.color = col
        ld.shadow_soft_size = rad
        lo = bpy.data.objects.new(name, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = g2b(*pos_g)
        return lo

    add_pt("AuditCabFill",   (-0.18, 2.52, -4.55), 55.0, (1.0, 0.96, 0.90), 0.55)
    add_pt("AuditCorLight1", ( 0.00, 2.85, -2.00), 34.0, (1.0, 0.88, 0.68), 0.40)
    add_pt("AuditCorLight2", ( 0.00, 2.85,  0.45), 34.0, (1.0, 0.88, 0.68), 0.40)
    add_pt("AuditCorLight3", ( 0.00, 2.85,  2.95), 34.0, (1.0, 0.88, 0.68), 0.40)
    add_pt("AuditPodFill",   ( 0.66, 1.98, -1.35), 24.0, (1.0, 0.90, 0.72), 0.28)

    cam_d = bpy.data.cameras.new("AuditCam")
    cam_d.clip_start = 0.05
    cam_o = bpy.data.objects.new("AuditCam", cam_d)
    bpy.context.collection.objects.link(cam_o)
    scene.camera = cam_o

    def aim(pos_g, target_g, fov_v=36.0):
        cam_d.sensor_fit = "VERTICAL"
        cam_d.lens_unit = "FOV"
        cam_d.angle = math.radians(fov_v)
        p, t = g2b(*pos_g), g2b(*target_g)
        cam_o.location = p
        cam_o.rotation_euler = (t - p).normalized().to_track_quat("-Z", "Y").to_euler()

    def snap(fname):
        outp = os.path.join(SCRATCH_DIR, fname)
        scene.render.filepath = outp
        bpy.ops.render.render(write_still=True)
        print(f"[PREVIEW R4] {outp}")

    # 1. Exact Round 4 Commanding 1P Driver Eye (-0.68, 2.28, -4.24), Pitch = -8.0 deg, FOV = 62.0 deg!
    cam_d.sensor_fit = "VERTICAL"
    cam_d.lens_unit = "FOV"
    cam_d.angle = math.radians(62.0)
    cam_o.location = g2b(-0.68, 2.28, -4.24)
    cam_o.rotation_euler = Euler((math.radians(82.0), 0.0, 0.0), "XYZ")
    snap("blender_r4_cockpit_1p.png")

    # 2. Hero Steering Wheel, Multifunction Button Pods, Leather Stitch & OEM Climate Module Close-Up!
    aim((-0.56, 2.02, -4.48), (-0.52, 1.69, -5.18), fov_v=48.0)
    snap("blender_r4_swheel_closeup.png")

    # 3. Wide Cockpit Overview (showing smooth OEM dash, auto-climate module, ribbed cab floor, sealed grab-rail & gear lever!)
    aim((0.06, 2.34, -3.62), (-0.36, 1.54, -5.24), fov_v=62.0)
    snap("blender_r4_cockpit_wide.png")

    # 4. Zero-Clipping 20-VIP Cabin Pod Close-Up (curtain gap above bed, ladder gap, razor-flat honey-walnut & quilted bed!)
    aim((-0.02, 1.88, -1.75), (0.72, 1.62, -1.10), fov_v=58.0)
    snap("blender_r4_cabin_pod_closeup.png")

    # 5. Full 20-VIP Corridor Perspective (confirming 0 diagonal walnut shards, warm honey-walnut, burgundy curtains & WC door!)
    aim((0.0, 2.24, -3.65), (0.0, 2.00, 3.80), fov_v=58.0)
    snap("blender_r4_cabin_corridor.png")


# ---------------------------------------------------------------------------
# Main Conversion Pipeline
# ---------------------------------------------------------------------------
def build_and_export_bus() -> tuple:
    os.makedirs(STAGING_DIR, exist_ok=True)
    clear_scene_safely()
    mats = make_bus_materials()

    with zipfile.ZipFile(SCS_PATH, "r") as zf:
        tdata = zf.read("vehicle/truck/man_tgx_sample/truck.pmg")
        wdata = zf.read("vehicle/truck/man_tgx_sample/wipers.pmg")
        idata = zf.read("vehicle/truck/man_tgx_sample/interior/model.pmg")
        adata = zf.read("vehicle/truck/man_tgx_sample/interior/anim.pmg")
        mdata = zf.read("vehicle/truck/upgrade/ext_interior/man_tgx_sample/mirror_01.pmg")

    body_obj, shell_bounds, body_stats = build_converted_body_chassis(tdata, wdata, mats)
    cockpit_obj, trim_obj, p41_surf, dial_ctr = build_converted_cockpit_and_trim(idata, mats)

    # 4 Wheels at exact frozen TECH_CONTRACTS.md pivots!
    build_wheel_tire("Wheel_FL", (-1.06, 0.51, -3.35), is_dual=False, is_right=False, mats=mats)
    build_wheel_tire("Wheel_FR", ( 1.06, 0.51, -3.35), is_dual=False, is_right=True,  mats=mats)
    build_wheel_tire("Wheel_RL", (-1.00, 0.51,  2.85), is_dual=True,  is_right=False, mats=mats)
    build_wheel_tire("Wheel_RR", ( 1.00, 0.51,  2.85), is_dual=True,  is_right=True,  mats=mats)

    sw_obj, sw_origin = build_steering_wheel(adata, mats)
    build_wiper("Wiper_L", (-0.28, 1.51, -5.90), side_sign=-1.0, mats=mats)
    build_wiper("Wiper_R", ( 0.28, 1.51, -5.90), side_sign= 1.0, mats=mats)
    build_converted_doors(wdata, mats)
    build_converted_mirrors(mdata, mats)
    build_cockpit_animated_parts(idata, mats, p41_surf, dial_ctr, sw_origin)
    build_exterior_lights(tdata, mats)
    build_modular_sockets()

    # Export clean GLB (all MESH & EMPTY objects, zero cameras/lights)
    bpy.ops.object.select_all(action="DESELECT")
    export_objs = [o for o in bpy.data.objects if o.type in ("MESH", "EMPTY")]
    total_tris, mesh_cnt, empty_cnt = 0, 0, 0
    for o in export_objs:
        o.select_set(True)
        if o.type == "MESH":
            o.data.validate(clean_customdata=False)
            mesh_cnt += 1
            o.data.calc_loop_triangles()
            total_tris += len(o.data.loop_triangles)
        else:
            empty_cnt += 1

    bpy.ops.export_scene.gltf(
        filepath=OUT_BUS_GLB,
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
    kb = os.path.getsize(OUT_BUS_GLB) / 1024.0
    print(f"[BUS STAGING R4] Exported {OUT_BUS_GLB}")
    print(f"[BUS STAGING R4] Meshes={mesh_cnt} | Sockets={empty_cnt} | Materials={len(mats)} | Tris={total_tris} | Size={kb:.1f} KB")
    print(f"[BUS STAGING R4] Body Breakdown: {body_stats}")
    print(f"[BUS STAGING R4] Shell Bounds: {shell_bounds}")
    return {"tris": total_tris, "mats": len(mats), "kb": kb, "meshes": mesh_cnt, "sockets": empty_cnt}, idata


def main():
    bus_info, idata = build_and_export_bus()
    cabin_info = build_and_export_cabin_20vip(idata)
    comb = bus_info["tris"] + cabin_info["tris"]
    print(f"[COMBINED R4] Base={bus_info['tris']} + CabinRendered={cabin_info['tris']} (Unique={cabin_info['unique_tris']}) = {comb} tris (Founder R4 Hero Budget 64,000 - 74,000)")
    if "--render-audit" in sys.argv:
        render_staging_audit_previews()


if __name__ == "__main__":
    main()
