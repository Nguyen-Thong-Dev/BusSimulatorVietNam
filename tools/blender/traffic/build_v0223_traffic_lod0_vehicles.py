#!/usr/bin/env python3
"""Build ALL 7 Base v0.3.0 Traffic-AI-Ready Smooth Curved LOD0 Vietnamese Vehicles + prop_vn_motorbike_row.

Authority: ADR-0008 Rev 6.6 (v0.2.23 Build 49 Pillar 4) & ADR-0006 (100% original IP, 0 brands).
Runs headless in Blender 5.3 CLI:
  "C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe" --background --python-exit-code 1 ^
      --python tools/blender/traffic/build_v0223_traffic_lod0_vehicles.py

Deliverables (8 Smooth LOD0 GLBs, ground_y == 0.000 m, Godot -Z forward, exact Body + Wheel_* pivots):
  1. assets/models/traffic/traffic_vn_motorbike.glb         (2,800 - 3,700 tris)
  2. assets/models/traffic/traffic_vn_sedan.glb             (4,600 - 6,500 tris)
  3. assets/models/traffic/traffic_vn_suv_pickup.glb        (4,800 - 6,800 tris)
  4. assets/models/traffic/traffic_vn_box_truck.glb         (4,600 - 6,600 tris)
  5. assets/models/traffic/traffic_vn_flatbed_truck.glb     (4,600 - 6,600 tris)
  6. assets/models/traffic/traffic_vn_container_tractor.glb (5,200 - 7,000 tris)
  7. assets/models/traffic/traffic_vn_coach_45.glb          (5,200 - 7,000 tris)
  8. assets/world_vn/props/prop_vn_motorbike_row.glb        (5,600 - 7,400 tris, 3 smooth bikes)

Shared External Automotive PBR Atlas (ZERO embedded buffer images!):
  - vn_traffic_auto_atlas_albedo.jpg (1024x1024)
  - vn_traffic_auto_atlas_orm.png    (512x512, R=AO, G=Roughness, B=Metallic)
  - vn_traffic_auto_atlas_normal.png (512x512, HQ bilateral normal, scale <= 0.15 on paint)

NEVER calls bpy.ops.wm.read_factory_settings(). Always purges scene safely.
Renders multi-angle Cycles QA contact sheets into gitignored _staging/v0223_art_qa/.
"""

import json
import math
import os
import shutil
import struct
import sys
import tempfile

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
TRAFFIC_DIR = os.path.join(REPO_ROOT, "assets", "models", "traffic")
WORLD_PROPS_DIR = os.path.join(REPO_ROOT, "assets", "world_vn", "props")
QA_DIR = os.path.join(REPO_ROOT, "_staging", "v0223_art_qa")

ATLAS_ALB = os.path.join(TRAFFIC_DIR, "vn_traffic_auto_atlas_albedo.jpg")
ATLAS_ORM = os.path.join(TRAFFIC_DIR, "vn_traffic_auto_atlas_orm.png")
ATLAS_NRM = os.path.join(TRAFFIC_DIR, "vn_traffic_auto_atlas_normal.png")

# Exact documented Blender UV regions on vn_traffic_auto_atlas_* (V=0 bottom, V=1 top)
AUTO_UV = {
    "BODY_PAINT":        (0.015, 0.765, 0.485, 0.985),
    "BODY_CLEAN":        (0.020, 0.880, 0.140, 0.985),  # 100% pure clean neutral paint (hood/roof/fenders)
    "CARGO_CORRUGATED":  (0.515, 0.765, 0.735, 0.985),
    "ISO_CONTAINER":     (0.765, 0.765, 0.985, 0.985),
    "GRILLE_SEDAN":      (0.015, 0.515, 0.235, 0.735),
    "GRILLE_SUV":        (0.265, 0.515, 0.485, 0.735),
    "GRILLE_TRUCK":      (0.515, 0.515, 0.735, 0.735),
    "GRILLE_COACH":      (0.765, 0.515, 0.985, 0.735),
    "HEADLIGHT":         (0.015, 0.265, 0.235, 0.485),
    "TAILLIGHT":         (0.265, 0.265, 0.485, 0.485),
    "ALLOY_RIM":         (0.510, 0.260, 0.740, 0.490),
    "TRUCK_RIM":         (0.760, 0.260, 0.990, 0.490),
    "TIRE_TREAD":        (0.012, 0.012, 0.238, 0.238),
    "TIRE_SIDEWALL":     (0.260, 0.010, 0.490, 0.240),
    "FLATBED_SIDE":      (0.515, 0.135, 0.735, 0.235),
    "CARGO_TARP":        (0.515, 0.015, 0.735, 0.115),
    "PLATE_WHITE_LONG":  (0.770, 0.175, 0.980, 0.235),
    "PLATE_WHITE_SQ":    (0.770, 0.095, 0.870, 0.165),
    "PLATE_YELLOW_SQ":   (0.880, 0.095, 0.980, 0.165),
    "PLATE_YELLOW_LONG": (0.770, 0.015, 0.980, 0.075),
}


def g2b(gx: float, gy: float, gz: float) -> Vector:
    """Godot (X Right, Y Up, -Z Forward) -> Blender (X Right, +Y Forward, +Z Up)."""
    return Vector((float(gx), -float(gz), float(gy)))


def clear_scene() -> None:
    if bpy.context.mode != "OBJECT":
        try:
            bpy.ops.object.mode_set(mode="OBJECT")
        except Exception:
            pass
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    active_w = bpy.context.scene.world if bpy.context.scene else None
    for col in (
        bpy.data.meshes, bpy.data.materials, bpy.data.images,
        bpy.data.lights, bpy.data.cameras, bpy.data.curves,
        bpy.data.node_groups, bpy.data.worlds,
    ):
        for item in list(col):
            if col is bpy.data.worlds and item == active_w:
                continue
            try:
                if item.users == 0:
                    col.remove(item)
            except Exception:
                pass


# ---------------------------------------------------------------------------
# Dedicated Automotive PBR Material Library (External Atlas URIs on Base 7)
# ---------------------------------------------------------------------------

MAT_SPECS = {
    "mat_veh_paint": {
        "color": (0.92, 0.93, 0.94, 1.0),
        "roughness": 0.26,
        "metallic": 0.30,
        "normal_scale": 0.10,   # Strictly <= 0.15 per ADR-0008 Rev 6.4/6.6!
        "use_atlas": True,
        "use_orm": False,       # Keep exact roughnessFactor in [0.20..0.38] & metallicFactor clean
        "use_normal": True,
        "alpha_blend": False,
        "emissive": None,
    },
    "mat_veh_cargo_paint": {
        "color": (0.86, 0.88, 0.90, 1.0),
        "roughness": 0.35,
        "metallic": 0.26,
        "normal_scale": 0.14,
        "use_atlas": True,
        "use_orm": False,
        "use_normal": True,
        "alpha_blend": False,
        "emissive": None,
    },
    "mat_veh_container_trim": {
        "color": (0.92, 0.92, 0.92, 1.0),
        "roughness": 0.38,
        "metallic": 0.28,
        "normal_scale": 0.28,
        "use_atlas": True,
        "use_orm": False,
        "use_normal": True,
        "alpha_blend": False,
        "emissive": None,
    },
    "mat_veh_glass": {
        # QA-V0223-P2-02: Sleek dark smoked automotive glass (alpha 0.80, roughness 0.06 <= 0.12)
        "color": (0.025, 0.045, 0.072, 0.80),
        "roughness": 0.06,
        "metallic": 0.20,
        "normal_scale": 0.0,
        "use_atlas": False,
        "use_orm": False,
        "use_normal": False,
        "alpha_blend": True,
        "emissive": None,
    },
    "mat_veh_interior": {
        # QA-V0223-P2-02: Matte charcoal cabin interior (seats, dash, steering) visible subtly behind dark glass
        "color": (0.036, 0.038, 0.044, 1.0),
        "roughness": 0.86,
        "metallic": 0.0,
        "specular": 0.10,
        "normal_scale": 0.0,
        "use_atlas": False,
        "use_orm": False,
        "use_normal": False,
        "alpha_blend": False,
        "emissive": None,
    },
    "mat_veh_rubber": {
        "color": (0.85, 0.85, 0.85, 1.0),  # Multiplies dark rubber atlas tread/sidewall cleanly
        "untextured_color": (0.07, 0.075, 0.08, 1.0),
        "roughness": 0.86,                 # Strictly >= 0.80 per ADR-0008 Rev 6.4!
        "metallic": 0.0,
        "normal_scale": 0.38,
        "use_atlas": True,
        "use_orm": False,
        "use_normal": True,
        "alpha_blend": False,
        "emissive": None,
    },
    "mat_veh_chrome_trim": {
        "color": (0.86, 0.88, 0.90, 1.0),
        "untextured_color": (0.76, 0.78, 0.80, 1.0),
        "roughness": 0.22,
        "metallic": 0.82,
        "normal_scale": 0.24,
        "use_atlas": True,
        "use_orm": False,
        "use_normal": True,
        "alpha_blend": False,
        "emissive": None,
    },
    "mat_veh_dark_trim": {
        "color": (0.11, 0.12, 0.13, 1.0),
        "roughness": 0.68,
        "metallic": 0.08,
        "normal_scale": 0.0,
        "use_atlas": False,
        "use_orm": False,
        "use_normal": False,
        "alpha_blend": False,
        "emissive": None,
    },
    "mat_veh_under_ao": {
        "color": (0.012, 0.014, 0.018, 1.0),
        "roughness": 0.98,
        "metallic": 0.0,
        "specular": 0.0,
        "normal_scale": 0.0,
        "use_atlas": False,
        "use_orm": False,
        "use_normal": False,
        "alpha_blend": False,
        "emissive": None,
    },
    "mat_veh_grille_atlas": {
        "color": (0.94, 0.94, 0.94, 1.0),
        "roughness": 0.42,
        "metallic": 0.35,
        "normal_scale": 0.32,
        "use_atlas": True,
        "use_orm": True,
        "use_normal": True,
        "alpha_blend": False,
        "emissive": None,
    },
    "mat_veh_tarp_trim": {
        "color": (0.92, 0.92, 0.92, 1.0),
        "untextured_color": (0.10, 0.24, 0.34, 1.0),
        "roughness": 0.84,
        "metallic": 0.0,
        "normal_scale": 0.24,
        "use_atlas": True,
        "use_orm": False,
        "use_normal": True,
        "alpha_blend": False,
        "emissive": None,
    },
    "mat_veh_headlight": {
        # QA-V0223-P1-01: Atlas-driven emission at subtle 0.12 strength so Bi-LED projectors & amber turn signals read vividly in daylight!
        "color": (0.96, 0.96, 0.95, 1.0),
        "untextured_color": (0.68, 0.67, 0.62, 1.0),
        "roughness": 0.08,
        "metallic": 0.14,
        "normal_scale": 0.22,
        "use_atlas": True,
        "use_orm": False,
        "use_normal": True,
        "alpha_blend": False,
        "emissive": (0.12, 0.12, 0.11),
        "emissive_use_atlas": True,
        "untextured_emissive": (0.07, 0.07, 0.06),
    },
    "mat_veh_taillight": {
        "color": (0.96, 0.94, 0.94, 1.0),
        "untextured_color": (0.62, 0.06, 0.05, 1.0),
        "roughness": 0.09,
        "metallic": 0.10,
        "normal_scale": 0.22,
        "use_atlas": True,
        "use_orm": False,
        "use_normal": True,
        "alpha_blend": False,
        "emissive": (0.12, 0.11, 0.11),
        "emissive_use_atlas": True,
        "untextured_emissive": (0.07, 0.014, 0.012),
    },
    "mat_veh_plate_white": {
        "color": (0.94, 0.94, 0.94, 1.0),
        "untextured_color": (0.82, 0.82, 0.80, 1.0),
        "roughness": 0.34,
        "metallic": 0.14,
        "normal_scale": 0.18,
        "use_atlas": True,
        "use_orm": False,
        "use_normal": True,
        "alpha_blend": False,
        "emissive": None,
    },
    "mat_veh_plate_yellow": {
        "color": (0.96, 0.96, 0.94, 1.0),
        "untextured_color": (0.86, 0.66, 0.08, 1.0),
        "roughness": 0.34,
        "metallic": 0.14,
        "normal_scale": 0.18,
        "use_atlas": True,
        "use_orm": False,
        "use_normal": True,
        "alpha_blend": False,
        "emissive": None,
    },
}


def _load_atlas_img(path: str, colorspace: str):
    img = bpy.data.images.load(path, check_existing=True)
    img.name = os.path.basename(path)
    try:
        img.colorspace_settings.name = colorspace
    except Exception:
        pass
    return img


def get_or_create_mat(name: str, use_external_atlas: bool = True):
    key = name
    existing = bpy.data.materials.get(key)
    if existing is not None:
        return existing
    spec = MAT_SPECS[name]
    mat = bpy.data.materials.new(name=key)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    use_tex = use_external_atlas and spec.get("use_atlas", False)
    t_alb = None
    if use_tex and os.path.isfile(ATLAS_ALB):
        t_alb = nt.nodes.new("ShaderNodeTexImage")
        t_alb.image = _load_atlas_img(ATLAS_ALB, "sRGB")
        nt.links.new(t_alb.outputs["Color"], bsdf.inputs["Base Color"])
    else:
        col = spec.get("untextured_color", spec["color"])
        bsdf.inputs["Base Color"].default_value = col

    if use_tex and spec.get("use_orm", False) and os.path.isfile(ATLAS_ORM):
        t_orm = nt.nodes.new("ShaderNodeTexImage")
        t_orm.image = _load_atlas_img(ATLAS_ORM, "Non-Color")
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
        nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
        nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
    else:
        bsdf.inputs["Roughness"].default_value = float(spec["roughness"])
        bsdf.inputs["Metallic"].default_value = float(spec["metallic"])
    if "specular" in spec and "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = float(spec["specular"])

    if use_tex and spec.get("use_normal", False) and spec.get("normal_scale", 0.0) > 0.0 and os.path.isfile(ATLAS_NRM):
        t_nrm = nt.nodes.new("ShaderNodeTexImage")
        t_nrm.image = _load_atlas_img(ATLAS_NRM, "Non-Color")
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = float(spec["normal_scale"])
        nt.links.new(t_nrm.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])

    if spec.get("alpha_blend", False):
        bsdf.inputs["Alpha"].default_value = float(spec["color"][3])
        if hasattr(mat, "blend_method"):
            mat.blend_method = "BLEND"

    if spec.get("emissive") is not None:
        if use_tex and spec.get("emissive_use_atlas", False) and t_alb is not None:
            em_s = float(max(spec["emissive"]))
            if "Emission Color" in bsdf.inputs:
                nt.links.new(t_alb.outputs["Color"], bsdf.inputs["Emission Color"])
            if "Emission Strength" in bsdf.inputs:
                bsdf.inputs["Emission Strength"].default_value = em_s
        else:
            em = spec.get("untextured_emissive", spec["emissive"])
            if "Emission Color" in bsdf.inputs:
                bsdf.inputs["Emission Color"].default_value = (em[0], em[1], em[2], 1.0)
            if "Emission Strength" in bsdf.inputs:
                bsdf.inputs["Emission Strength"].default_value = 1.0

    mat.use_backface_culling = True
    return mat


# ---------------------------------------------------------------------------
# High-Craft Godot-Space Automotive MeshBuilder (Exact Atlas UV Projection!)
# ---------------------------------------------------------------------------

class MeshBuilder:
    def __init__(self, name: str, use_external_atlas: bool = True):
        self.name = name
        self.use_external_atlas = use_external_atlas
        self.bm = bmesh.new()
        self.uv_layer = self.bm.loops.layers.uv.verify()
        self.mat_list = []
        self.mat_map = {}

    def mat_idx(self, mat_name: str) -> int:
        if mat_name not in self.mat_map:
            self.mat_map[mat_name] = len(self.mat_list)
            self.mat_list.append(get_or_create_mat(mat_name, use_external_atlas=self.use_external_atlas))
        return self.mat_map[mat_name]

    def _default_uv_rect(self, mat_name: str):
        if mat_name == "mat_veh_paint":
            return AUTO_UV["BODY_CLEAN"]
        if mat_name == "mat_veh_cargo_paint":
            return AUTO_UV["CARGO_CORRUGATED"]
        if mat_name == "mat_veh_container_trim":
            return AUTO_UV["ISO_CONTAINER"]
        if mat_name == "mat_veh_headlight":
            return AUTO_UV["HEADLIGHT"]
        if mat_name == "mat_veh_taillight":
            return AUTO_UV["TAILLIGHT"]
        if mat_name == "mat_veh_rubber":
            return AUTO_UV["TIRE_TREAD"]
        if mat_name == "mat_veh_tarp_trim":
            return AUTO_UV["CARGO_TARP"]
        if mat_name == "mat_veh_plate_white":
            return AUTO_UV["PLATE_WHITE_LONG"]
        if mat_name == "mat_veh_plate_yellow":
            return AUTO_UV["PLATE_YELLOW_LONG"]
        if mat_name == "mat_veh_chrome_trim":
            return (0.765, 0.455, 0.805, 0.485)  # 100% pure uniform brushed silver corner of TRUCK_RIM tile (zero spoke gaps!)
        return AUTO_UV["BODY_CLEAN"]

    def _assign_uv_rect_planar(self, faces, uv_rect, mirror_u: bool = False):
        if not faces:
            return
        u0, v0, u1, v1 = uv_rect
        z_up = Vector((0.0, 0.0, 1.0))
        x_ref = Vector((1.0, 0.0, 0.0))
        for f in faces:
            # QA-V0223-P1-01 CRITICAL FIX: Always update newly-created BMesh face normals BEFORE projection!
            f.normal_update()
            n = f.normal.copy()
            if n.length < 1e-6:
                vs = [lp.vert.co for lp in f.loops]
                if len(vs) >= 3:
                    n = (vs[1] - vs[0]).cross(vs[2] - vs[0])
                n = n.normalized() if n.length > 1e-6 else z_up
            else:
                n.normalize()

            # Build exact orthonormal tangent basis (u_axis, v_axis) in face plane:
            # For vertical/sloped/beveled exterior faces:
            #   Front (-Z Godot = +Y Blender, n=(0,+1,0)) -> u_axis=(-1,0,0) (L->R upright!), v_axis=(0,0,+1)
            #   Rear  (+Z Godot = -Y Blender, n=(0,-1,0)) -> u_axis=(+1,0,0) (L->R upright!), v_axis=(0,0,+1)
            #   Right (+X Godot = +X Blender, n=(+1,0,0)) -> u_axis=(0,+1,0) (L->R upright!), v_axis=(0,0,+1)
            #   Left  (-X Godot = -X Blender, n=(-1,0,0)) -> u_axis=(0,-1,0) (L->R upright!), v_axis=(0,0,+1)
            if abs(n.z) < 0.88:
                u_axis = z_up.cross(n).normalized()
                v_axis = n.cross(u_axis).normalized()
            else:
                u_axis = x_ref - n * x_ref.dot(n)
                if u_axis.length < 1e-5:
                    u_axis = Vector((0.0, 1.0, 0.0))
                else:
                    u_axis.normalize()
                v_axis = n.cross(u_axis).normalized()

            coords = [(lp.vert.co.dot(u_axis), lp.vert.co.dot(v_axis)) for lp in f.loops]
            xs = [c[0] for c in coords]
            ys = [c[1] for c in coords]
            x_min, x_max = min(xs), max(xs)
            y_min, y_max = min(ys), max(ys)
            dx = max(1e-5, x_max - x_min)
            dy = max(1e-5, y_max - y_min)
            for lp, (cx, cy) in zip(f.loops, coords):
                tu = (cx - x_min) / dx
                if mirror_u:
                    tu = 1.0 - tu
                tv = (cy - y_min) / dy
                lp[self.uv_layer].uv = (u0 + (u1 - u0) * tu, v0 + (v1 - v0) * tv)

    def add_quad_g(self, p0, p1, p2, p3, mat_name: str, flip: bool = False, uv_rect=None):
        mi = self.mat_idx(mat_name)
        pts = (p0, p3, p2, p1) if flip else (p0, p1, p2, p3)
        vs = [self.bm.verts.new(g2b(*p)) for p in pts]
        try:
            f = self.bm.faces.new(vs)
        except ValueError:
            return None
        f.material_index = mi
        u0, v0, u1, v1 = uv_rect or self._default_uv_rect(mat_name)
        uvs = ((u0, v0), (u1, v0), (u1, v1), (u0, v1))
        for lp, uv in zip(f.loops, uvs):
            lp[self.uv_layer].uv = uv
        return f

    def add_tri_g(self, p0, p1, p2, mat_name: str, flip: bool = False, uv_rect=None):
        mi = self.mat_idx(mat_name)
        pts = (p0, p2, p1) if flip else (p0, p1, p2)
        vs = [self.bm.verts.new(g2b(*p)) for p in pts]
        try:
            f = self.bm.faces.new(vs)
        except ValueError:
            return None
        f.material_index = mi
        u0, v0, u1, v1 = uv_rect or self._default_uv_rect(mat_name)
        for lp, uv in zip(f.loops, ((u0, v0), (u1, v0), (0.5 * (u0 + u1), v1))):
            lp[self.uv_layer].uv = uv
        return f

    def add_poly_g(self, pts_g, mat_name: str, flip: bool = False, uv_rect=None):
        if len(pts_g) < 3:
            return None
        mi = self.mat_idx(mat_name)
        pts = list(reversed(pts_g)) if flip else list(pts_g)
        vs = [self.bm.verts.new(g2b(*p)) for p in pts]
        try:
            f = self.bm.faces.new(vs)
        except ValueError:
            return None
        f.material_index = mi
        self._assign_uv_rect_planar([f], uv_rect or self._default_uv_rect(mat_name))
        return f

    def add_loft_grid(self, grid_g, mat_name: str, close_u: bool = False, close_v: bool = False, flip: bool = False, uv_rect=None, swap_uv: bool = False):
        ni = len(grid_g)
        nj = len(grid_g[0])
        mi = self.mat_idx(mat_name)
        u0, v0, u1, v1 = uv_rect or self._default_uv_rect(mat_name)
        verts = [[self.bm.verts.new(g2b(*grid_g[i][j])) for j in range(nj)] for i in range(ni)]
        i_end = ni if close_u else ni - 1
        j_end = nj if close_v else nj - 1
        faces = []
        for i in range(i_end):
            i2 = (i + 1) % ni
            ti0 = i / float(max(1, i_end))
            ti1 = (i + 1) / float(max(1, i_end))
            for j in range(j_end):
                j2 = (j + 1) % nj
                tj0 = j / float(max(1, j_end))
                tj1 = (j + 1) / float(max(1, j_end))
                quad = (verts[i][j], verts[i2][j], verts[i2][j2], verts[i][j2])
                if swap_uv:
                    q_uv = (
                        (u0 + (u1 - u0) * tj0, v0 + (v1 - v0) * ti0),
                        (u0 + (u1 - u0) * tj0, v0 + (v1 - v0) * ti1),
                        (u0 + (u1 - u0) * tj1, v0 + (v1 - v0) * ti1),
                        (u0 + (u1 - u0) * tj1, v0 + (v1 - v0) * ti0),
                    )
                else:
                    q_uv = (
                        (u0 + (u1 - u0) * ti0, v0 + (v1 - v0) * tj0),
                        (u0 + (u1 - u0) * ti1, v0 + (v1 - v0) * tj0),
                        (u0 + (u1 - u0) * ti1, v0 + (v1 - v0) * tj1),
                        (u0 + (u1 - u0) * ti0, v0 + (v1 - v0) * tj1),
                    )
                if flip:
                    quad = (quad[0], quad[3], quad[2], quad[1])
                    q_uv = (q_uv[0], q_uv[3], q_uv[2], q_uv[1])
                try:
                    f = self.bm.faces.new(quad)
                    f.material_index = mi
                    for lp, uv in zip(f.loops, q_uv):
                        lp[self.uv_layer].uv = uv
                    faces.append(f)
                except ValueError:
                    pass
        return faces

    def add_box_g(
        self,
        center_g,
        size_g,
        mat_name: str,
        bevel: float = 0.0,
        bevel_segs: int = 1,
        rot_g_deg=(0.0, 0.0, 0.0),
        uv_rect=None,
        mirror_u: bool = False,
    ):
        cx, cy, cz = center_g
        sx, sy, sz = size_g
        mi = self.mat_idx(mat_name)
        tmp = bmesh.new()
        bmesh.ops.create_cube(tmp, size=1.0)
        bmesh.ops.scale(tmp, vec=Vector((sx, sz, sy)), verts=list(tmp.verts))
        if bevel > 1e-4:
            max_b = min(sx, sy, sz) * 0.44
            bmesh.ops.bevel(
                tmp,
                geom=list(tmp.edges),
                offset=min(bevel, max_b),
                offset_type="OFFSET",
                segments=max(1, int(bevel_segs)),
                profile=0.5,
                affect="EDGES",
                clamp_overlap=True,
            )
        rx, ry, rz = [math.radians(a) for a in rot_g_deg]
        if abs(rx) > 1e-6 or abs(ry) > 1e-6 or abs(rz) > 1e-6:
            rot_m = Matrix.Rotation(ry, 4, "Z") @ Matrix.Rotation(rx, 4, "X") @ Matrix.Rotation(-rz, 4, "Y")
            bmesh.ops.transform(tmp, matrix=rot_m, verts=list(tmp.verts))
        bmesh.ops.translate(tmp, vec=g2b(cx, cy, cz), verts=list(tmp.verts))
        new_fs = self._merge_tmp(tmp, mi)
        tmp.free()
        self._assign_uv_rect_planar(new_fs, uv_rect or self._default_uv_rect(mat_name), mirror_u=mirror_u)
        return new_fs

    def add_cylinder_g(
        self, p0_g, p1_g, r0: float, r1: float, segs: int, mat_name: str,
        cap0: bool = True, cap1: bool = True, uv_rect=None,
    ):
        a = g2b(*p0_g)
        b = g2b(*p1_g)
        axis = b - a
        length = axis.length
        if length < 1e-5:
            return
        mi = self.mat_idx(mat_name)
        u_dir = axis / length
        up_h = Vector((0.0, 0.0, 1.0)) if abs(u_dir.z) < 0.92 else Vector((1.0, 0.0, 0.0))
        t1 = up_h.cross(u_dir).normalized()
        t2 = u_dir.cross(t1).normalized()
        ring0, ring1 = [], []
        for s in range(segs):
            th = (2.0 * math.pi * s) / float(segs)
            rad_dir = t1 * math.cos(th) + t2 * math.sin(th)
            ring0.append(self.bm.verts.new(a + rad_dir * r0))
            ring1.append(self.bm.verts.new(b + rad_dir * r1))
        fs = []
        for s in range(segs):
            s2 = (s + 1) % segs
            f = self.bm.faces.new((ring0[s], ring0[s2], ring1[s2], ring1[s]))
            f.material_index = mi
            fs.append(f)
        if cap0 and r0 > 1e-5:
            f0 = self.bm.faces.new(list(reversed(ring0)))
            f0.material_index = mi
            fs.append(f0)
        if cap1 and r1 > 1e-5:
            f1 = self.bm.faces.new(ring1)
            f1.material_index = mi
            fs.append(f1)
        self._assign_uv_rect_planar(fs, uv_rect or self._default_uv_rect(mat_name))

    def add_tube_path_g(self, pts_g, radius: float, segs: int, mat_name: str, cap_ends: bool = True, uv_rect=None):
        if len(pts_g) < 2:
            return
        mi = self.mat_idx(mat_name)
        pts = [g2b(*p) for p in pts_g]
        rings = []
        prev_t1 = None
        for idx, p in enumerate(pts):
            if idx == 0:
                tang = (pts[1] - pts[0]).normalized()
            elif idx == len(pts) - 1:
                tang = (pts[-1] - pts[-2]).normalized()
            else:
                t_a = (pts[idx] - pts[idx - 1]).normalized()
                t_b = (pts[idx + 1] - pts[idx]).normalized()
                tang = (t_a + t_b).normalized() if (t_a + t_b).length > 1e-5 else t_a
            if prev_t1 is None:
                ref = Vector((0.0, 0.0, 1.0)) if abs(tang.z) < 0.9 else Vector((1.0, 0.0, 0.0))
                t1 = ref.cross(tang).normalized()
            else:
                t1 = prev_t1 - tang * prev_t1.dot(tang)
                t1 = t1.normalized() if t1.length > 1e-5 else Vector((1.0, 0.0, 0.0)).cross(tang).normalized()
            t2 = tang.cross(t1).normalized()
            prev_t1 = t1
            rings.append([
                self.bm.verts.new(p + (t1 * math.cos(2 * math.pi * s / segs) + t2 * math.sin(2 * math.pi * s / segs)) * radius)
                for s in range(segs)
            ])
        fs = []
        for i in range(len(rings) - 1):
            rA, rB = rings[i], rings[i + 1]
            for s in range(segs):
                s2 = (s + 1) % segs
                f = self.bm.faces.new((rA[s], rA[s2], rB[s2], rB[s]))
                f.material_index = mi
                fs.append(f)
        if cap_ends:
            f0 = self.bm.faces.new(list(reversed(rings[0])))
            f0.material_index = mi
            fs.append(f0)
            f1 = self.bm.faces.new(rings[-1])
            f1.material_index = mi
            fs.append(f1)
        self._assign_uv_rect_planar(fs, uv_rect or self._default_uv_rect(mat_name))

    def add_revolved_x_profile(self, profile_xr, segs: int, mat_name: str, center_g=(0.0, 0.0, 0.0), uv_mode: str = "tread", uv_rect=None, r_ref: float = 0.35):
        """Revolve (x_local, radius) profile around Godot X axle with exact radial/tread UV projection."""
        mi = self.mat_idx(mat_name)
        c_b = g2b(*center_g)
        u0, v0, u1, v1 = uv_rect or self._default_uv_rect(mat_name)
        uc, vc = 0.5 * (u0 + u1), 0.5 * (v0 + v1)
        ur, vr = 0.48 * (u1 - u0), 0.48 * (v1 - v0)

        rings = []
        for x_l, rad in profile_xr:
            ring = []
            for s in range(segs):
                th = -math.pi * 0.5 + (2.0 * math.pi * s) / float(segs)
                vy = math.cos(th) * rad
                vz = math.sin(th) * rad
                ring.append((self.bm.verts.new(Vector((c_b.x + x_l, c_b.y + vy, c_b.z + vz))), th, rad))
            rings.append(ring)

        n_r = len(rings)
        for i in range(n_r - 1):
            rA, rB = rings[i], rings[i + 1]
            tuA = i / float(max(1, n_r - 1))
            tuB = (i + 1) / float(max(1, n_r - 1))
            for s in range(segs):
                s2 = (s + 1) % segs
                vA0, th0, radA = rA[s]
                vB0, _,   radB = rB[s]
                vB1, th1, _    = rB[s2]
                vA1, _,   _    = rA[s2]
                f = self.bm.faces.new((vA0, vB0, vB1, vA1))
                f.material_index = mi
                if uv_mode == "radial":
                    # Circular disc UV centered in AUTO_UV['ALLOY_RIM'] / ['TRUCK_RIM'] / ['TIRE_SIDEWALL']
                    rA_n = min(1.0, radA / max(1e-4, r_ref))
                    rB_n = min(1.0, radB / max(1e-4, r_ref))
                    uvs = (
                        (uc + math.cos(th0) * ur * rA_n, vc + math.sin(th0) * vr * rA_n),
                        (uc + math.cos(th0) * ur * rB_n, vc + math.sin(th0) * vr * rB_n),
                        (uc + math.cos(th1) * ur * rB_n, vc + math.sin(th1) * vr * rB_n),
                        (uc + math.cos(th1) * ur * rA_n, vc + math.sin(th1) * vr * rA_n),
                    )
                else:
                    # Wrap tread cleanly along circumference (v tiles cleanly across tire circumference!)
                    tv0 = (s % 4) / 4.0
                    tv1 = ((s % 4) + 1) / 4.0
                    uvs = (
                        (u0 + (u1 - u0) * tuA, v0 + (v1 - v0) * tv0),
                        (u0 + (u1 - u0) * tuB, v0 + (v1 - v0) * tv0),
                        (u0 + (u1 - u0) * tuB, v0 + (v1 - v0) * tv1),
                        (u0 + (u1 - u0) * tuA, v0 + (v1 - v0) * tv1),
                    )
                for lp, uv in zip(f.loops, uvs):
                    lp[self.uv_layer].uv = uv

    def add_wheel_arch_band_side(
        self,
        side: int,
        x_outer_fn,
        y_bot: float,
        y_top,
        z_stations,
        wheel_arches,
        mat_body: str,
        mat_liner: str,
        mat_flare: str,
        liner_depth: float = 0.34,
        flare_proud: float = 0.032,
        flare_thick: float = 0.055,
        arch_segs: int = 14,
        uv_rect=None,
    ):
        """Smooth LOD0 14-segment semicircular wheel-well arch cutout + recessed dark wheelhouse + 3D fender flare."""
        y_top_fn = y_top if callable(y_top) else (lambda _z, yt=float(y_top): yt)
        lower_pts = []
        z_cur = z_stations[0]
        arches_sorted = sorted(wheel_arches, key=lambda a: a[0])

        def _push_straight(za, zb):
            if zb - za < 0.03:
                return
            n_sub = max(2, int(round((zb - za) / 0.42)))
            for k in range(n_sub):
                t = k / float(n_sub)
                lower_pts.append((za + (zb - za) * t, y_bot, -1))

        for ai, (za, ya, ra) in enumerate(arches_sorted):
            dy0 = y_bot - ya
            dz = math.sqrt(max(0.01, ra * ra - dy0 * dy0))
            z_start = za - dz
            z_end = za + dz
            _push_straight(z_cur, z_start)
            alpha = math.atan2(dy0, dz)
            th_start = math.pi - alpha
            th_end = alpha
            for k in range(arch_segs + 1):
                u = k / float(arch_segs)
                th = th_start + (th_end - th_start) * u
                lower_pts.append((za + ra * math.cos(th), ya + ra * math.sin(th), ai))
            z_cur = z_end
        _push_straight(z_cur, z_stations[-1])
        lower_pts.append((z_stations[-1], y_bot, -1))

        clean_pts = [lower_pts[0]]
        for pt in lower_pts[1:]:
            if abs(pt[0] - clean_pts[-1][0]) > 0.004 or abs(pt[1] - clean_pts[-1][1]) > 0.004:
                clean_pts.append(pt)

        # 4 vertical contour rows for sculpted automotive door swell & tumblehome!
        grid = [[], [], [], []]
        for zp, ylo, _ai in clean_pts:
            yt = y_top_fn(zp)
            for ri, frac in enumerate((0.0, 0.34, 0.72, 1.0)):
                yp = ylo + (yt - ylo) * frac
                xp = side * x_outer_fn(yp, zp)
                grid[ri].append((xp, yp, zp))

        self.add_loft_grid(grid, mat_body, flip=(side > 0), uv_rect=uv_rect or AUTO_UV["BODY_PAINT"], swap_uv=True)

        # Smooth 14-segment recessed dark wheelhouse liner + 3D raised curved fender flare
        for ai, (za, ya, ra) in enumerate(arches_sorted):
            dy0 = y_bot - ya
            dz = math.sqrt(max(0.01, ra * ra - dy0 * dy0))
            alpha = math.atan2(dy0, dz)
            th_start = math.pi - alpha
            th_end = alpha
            arc_out, arc_in, arc_fl_out, arc_fl_base = [], [], [], []
            for k in range(arch_segs + 1):
                u = k / float(arch_segs)
                th = th_start + (th_end - th_start) * u
                c_th, s_th = math.cos(th), math.sin(th)
                zp = za + ra * c_th
                yp = ya + ra * s_th
                xo = x_outer_fn(yp, zp)
                arc_out.append((side * xo, yp, zp))
                arc_in.append((side * max(0.05, xo - liner_depth), yp, zp))

                zp_o = za + (ra + flare_thick) * c_th
                yt_o = y_top_fn(zp_o)
                yp_o = min(yt_o - 0.01, max(y_bot, ya + (ra + flare_thick) * s_th))
                xo_o = x_outer_fn(yp_o, zp_o)
                arc_fl_out.append((side * (xo_o + flare_proud), yp_o, zp_o))
                arc_fl_base.append((side * xo_o, yp_o, zp_o))

            self.add_loft_grid([arc_out, arc_in], mat_liner, flip=(side > 0))
            bw_center = (side * max(0.05, x_outer_fn(ya, za) - liner_depth), max(y_bot, ya), za)
            for k in range(arch_segs):
                self.add_tri_g(bw_center, arc_in[k], arc_in[k + 1], mat_liner, flip=(side < 0))
            self.add_loft_grid([arc_out, arc_fl_out, arc_fl_base], mat_flare, flip=(side < 0), uv_rect=AUTO_UV["BODY_CLEAN"])

    def add_cabin_interior_silhouette(self, half_w: float, y_floor: float, z_dash: float, seat_rows: list, steer_x: float = -0.36, seat_bevel: float = 0.02):
        """Add sculpted 3D dark matte charcoal interior dashboard, steering wheel, seats & headrests visible through glass!"""
        # Dashboard & instrument cowl
        self.add_box_g((0.0, y_floor + 0.42, z_dash), (half_w * 1.82, 0.24, 0.44), "mat_veh_interior", bevel=min(0.025, seat_bevel))
        self.add_box_g((steer_x, y_floor + 0.56, z_dash + 0.06), (0.38, 0.12, 0.24), "mat_veh_interior", bevel=min(0.018, seat_bevel))
        # Steering column & steering wheel ring
        self.add_cylinder_g((steer_x, y_floor + 0.46, z_dash + 0.18), (steer_x, y_floor + 0.56, z_dash + 0.36), 0.032, 0.032, 6, "mat_veh_interior")
        self.add_cylinder_g((steer_x, y_floor + 0.55, z_dash + 0.35), (steer_x, y_floor + 0.57, z_dash + 0.39), 0.165, 0.165, 12, "mat_veh_interior")
        # Rearview interior mirror hanging at top-center windshield
        self.add_box_g((0.0, y_floor + 0.88, z_dash + 0.24), (0.20, 0.06, 0.035), "mat_veh_interior")
        # Sculpted seats + headrests for every seat row (x_positions, z_seat, seat_w, back_h)
        for xs, zs, sw, bh in seat_rows:
            for sx in xs:
                self.add_box_g((sx, y_floor + 0.16, zs - 0.16), (sw, 0.14, 0.44), "mat_veh_interior", bevel=seat_bevel)
                self.add_box_g((sx, y_floor + 0.16 + bh * 0.5, zs + 0.05), (sw, bh, 0.12), "mat_veh_interior", bevel=seat_bevel, rot_g_deg=(-12.0, 0.0, 0.0))
                self.add_box_g((sx, y_floor + 0.24 + bh, zs + 0.10), (sw * 0.54, 0.19, 0.10), "mat_veh_interior", bevel=seat_bevel)

    def add_under_chassis_ao_quad(self, half_w: float, z0: float, z1: float, y: float = 0.010):
        """QA-V0215-P2-03 + v0.2.23 polish: Matte near-black zero-specular under-chassis AO quad tucked cleanly under body."""
        hw = float(half_w) * 0.88
        za = float(z0) * 0.94
        zb = float(z1) * 0.94
        yy = min(float(y), 0.010)
        f = self.add_quad_g(
            (-hw, yy, zb), (+hw, yy, zb), (+hw, yy, za), (-hw, yy, za),
            "mat_veh_under_ao", flip=False,
        )
        if f is not None and f.normal.z < 0.0:
            f.normal_flip()
        return f

    def _merge_tmp(self, tmp_bm, mat_idx: int) -> list:
        v_map = [self.bm.verts.new(v.co) for v in tmp_bm.verts]
        out = []
        for f in tmp_bm.faces:
            try:
                nf = self.bm.faces.new([v_map[v.index] for v in f.verts])
                nf.material_index = mat_idx
                out.append(nf)
            except ValueError:
                pass
        return out

    def finalize_object(
        self, location_g=(0.0, 0.0, 0.0), weld_dist: float = 0.0012,
        smooth_angle_deg: float = 44.0, bake_ao: bool = True,
        ao_height_m: float = 0.72, ao_min: float = 0.80, paint_tint_rgb=None,
    ):
        if weld_dist > 0.0:
            bmesh.ops.remove_doubles(self.bm, verts=list(self.bm.verts), dist=weld_dist)
        bmesh.ops.dissolve_degenerate(self.bm, dist=1e-4, edges=list(self.bm.edges))
        ngons = [f for f in self.bm.faces if len(f.verts) > 4]
        if ngons:
            bmesh.ops.triangulate(self.bm, faces=ngons)
        bmesh.ops.recalc_face_normals(self.bm, faces=list(self.bm.faces))
        for f in self.bm.faces:
            if len(f.verts) == 4 and f.calc_center_median().z < 0.030 and abs(f.normal.z) > 0.90:
                if f.normal.z < 0.0:
                    f.normal_flip()
        self.bm.normal_update()

        mesh = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(mesh)
        self.bm.free()
        mesh.validate(verbose=False)
        for m in self.mat_list:
            mesh.materials.append(m)

        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.collection.objects.link(obj)
        obj.location = g2b(*location_g)
        apply_automotive_normals(obj, smooth_angle_deg=smooth_angle_deg)
        if bake_ao:
            bake_vehicle_vertex_ao(obj, ao_height_m=ao_height_m, ao_min=ao_min, paint_tint_rgb=paint_tint_rgb)
        return obj


def apply_automotive_normals(obj, smooth_angle_deg: float = 44.0) -> None:
    mesh = obj.data
    n_polys = len(mesh.polygons)
    if n_polys == 0:
        return
    mesh.polygons.foreach_set("use_smooth", [True] * n_polys)
    mesh.update()
    v_polys = [[] for _ in range(len(mesh.vertices))]
    p_norms, p_weights, p_mats = [], [], []
    for p in mesh.polygons:
        pn = p.normal.copy()
        pn = pn.normalized() if pn.length > 1e-6 else Vector((0.0, 0.0, 1.0))
        p_norms.append(pn)
        p_weights.append(max(1e-6, float(p.area)) ** 1.35)
        p_mats.append(p.material_index)
        for vi in p.vertices:
            v_polys[vi].append(p.index)
    cos_lim = math.cos(math.radians(float(smooth_angle_deg)))
    loop_normals = [(0.0, 0.0, 1.0)] * len(mesh.loops)
    for p in mesh.polygons:
        pn, pm = p_norms[p.index], p_mats[p.index]
        for li in p.loop_indices:
            vi = mesh.loops[li].vertex_index
            acc = Vector((0.0, 0.0, 0.0))
            for nb in v_polys[vi]:
                if p_mats[nb] != pm:
                    continue
                nb_n = p_norms[nb]
                if pn.dot(nb_n) >= cos_lim:
                    acc += nb_n * p_weights[nb]
            acc = acc.normalized() if acc.length > 1e-6 else pn
            loop_normals[li] = (acc.x, acc.y, acc.z)
    mesh.normals_split_custom_set(loop_normals)
    mesh.update()


def bake_vehicle_vertex_ao(obj, ao_height_m: float = 0.72, ao_min: float = 0.80, paint_tint_rgb=None) -> None:
    mesh = obj.data
    col_attr = mesh.color_attributes.get("Color")
    if col_attr is not None:
        mesh.color_attributes.remove(col_attr)
    col_attr = mesh.color_attributes.new(name="Color", type="BYTE_COLOR", domain="CORNER")
    mat_names = [m.name if m else "" for m in mesh.materials]
    c_flat = [1.0] * (len(mesh.loops) * 4)
    loc_z = obj.location.z
    for poly in mesh.polygons:
        mname = mat_names[poly.material_index] if poly.material_index < len(mat_names) else ""
        is_paint = (mname == "mat_veh_paint")
        is_bright = mname in ("mat_veh_headlight", "mat_veh_taillight", "mat_veh_plate_white", "mat_veh_plate_yellow")
        down_fac = max(0.0, -poly.normal.z)
        for li in poly.loop_indices:
            vi = mesh.loops[li].vertex_index
            v_z = mesh.vertices[vi].co.z + loc_z
            if is_bright:
                rc = gc = bc = 1.0
            else:
                h_t = max(0.0, min(1.0, v_z / max(0.15, float(ao_height_m))))
                s_t = h_t * h_t * (3.0 - 2.0 * h_t)
                ao = max(0.72, min(1.0, (float(ao_min) + (1.0 - float(ao_min)) * s_t) * (1.0 - 0.12 * down_fac)))
                if is_paint and paint_tint_rgb is not None:
                    rc = max(0.05, min(1.0, float(paint_tint_rgb[0]) * ao))
                    gc = max(0.05, min(1.0, float(paint_tint_rgb[1]) * ao))
                    bc = max(0.05, min(1.0, float(paint_tint_rgb[2]) * ao))
                else:
                    rc = gc = bc = ao
            base = li * 4
            c_flat[base], c_flat[base + 1], c_flat[base + 2], c_flat[base + 3] = rc, gc, bc, 1.0
    col_attr.data.foreach_set("color", c_flat)
    idx = list(mesh.color_attributes).index(col_attr)
    mesh.color_attributes.active_color_index = idx
    try:
        mesh.color_attributes.render_color_index = idx
    except Exception:
        pass
    mesh.update()


# ---------------------------------------------------------------------------
# Smooth LOD0 24-Segment 3D Wheel Builder (Alloy Spokes + Brake Rotor/Caliper!)
# ---------------------------------------------------------------------------

def build_wheel_object(
    name: str, axle_pos_g, radius: float, width: float, side: int,
    segs: int = 24, is_dual: bool = False, is_moto: bool = False,
    spokes: int = 5, is_truck_steel: bool = False, use_external_atlas: bool = True,
):
    mb = MeshBuilder(name, use_external_atlas=use_external_atlas)
    r_outer = float(radius)
    r_rim = r_outer * (0.65 if is_moto else (0.60 if not is_truck_steel else 0.55))
    w = float(width)

    def _add_smooth_tire(x_center: float, tw: float):
        hw = tw * 0.5
        if is_moto:
            tread_prof = [
                (x_center - hw, r_outer * 0.90),
                (x_center - hw * 0.55, r_outer * 0.985),
                (x_center, r_outer),
                (x_center + hw * 0.55, r_outer * 0.985),
                (x_center + hw, r_outer * 0.90),
            ]
            sw_l = [(x_center - hw * 0.78, r_rim * 0.98), (x_center - hw, r_outer * 0.90)]
            sw_r = [(x_center + hw, r_outer * 0.90), (x_center + hw * 0.78, r_rim * 0.98)]
        else:
            sh = tw * 0.37
            tread_prof = [
                (x_center - hw * 0.96, r_outer * 0.965),
                (x_center - sh, r_outer),
                (x_center + sh, r_outer),
                (x_center + hw * 0.96, r_outer * 0.965),
            ]
            sw_l = [(x_center - hw * 0.88, r_rim * 0.97), (x_center - hw, r_outer * 0.84), (x_center - hw * 0.96, r_outer * 0.965)]
            sw_r = [(x_center + hw * 0.96, r_outer * 0.965), (x_center + hw, r_outer * 0.84), (x_center + hw * 0.88, r_rim * 0.97)]
        mb.add_revolved_x_profile(tread_prof, segs, "mat_veh_rubber", uv_mode="tread", uv_rect=AUTO_UV["TIRE_TREAD"])
        mb.add_revolved_x_profile(sw_l, segs, "mat_veh_rubber", uv_mode="radial", uv_rect=AUTO_UV["TIRE_SIDEWALL"], r_ref=r_outer)
        mb.add_revolved_x_profile(sw_r, segs, "mat_veh_rubber", uv_mode="radial", uv_rect=AUTO_UV["TIRE_SIDEWALL"], r_ref=r_outer)

    if is_dual:
        hw = w * 0.5
        gap_h = 0.022
        prof_dual = [
            (-hw * 0.92, r_rim * 0.97),
            (-hw, r_outer * 0.95),
            (-hw + 0.05, r_outer),
            (-gap_h - 0.03, r_outer),
            (-gap_h, r_outer * 0.85),
            (+gap_h, r_outer * 0.85),
            (+gap_h + 0.03, r_outer),
            (+hw - 0.05, r_outer),
            (+hw, r_outer * 0.95),
            (+hw * 0.92, r_rim * 0.97),
        ]
        mb.add_revolved_x_profile(prof_dual, segs, "mat_veh_rubber", uv_mode="tread", uv_rect=AUTO_UV["TIRE_TREAD"])
        s = 1.0 if side >= 0 else -1.0
        # Solid dark steel inner brake-drum / wheel-disc backing sealing 100% of dual rim bore (0 daylight leak!)
        drum_segs = 10 if segs <= 16 else 12
        mb.add_cylinder_g((-s * w * 0.42, 0.0, 0.0), (s * w * 0.14, 0.0, 0.0), r_rim * 0.95, r_rim * 0.95, drum_segs, "mat_veh_dark_trim")
        rim_prof = [
            (-s * w * 0.44, r_rim * 0.98),
            (s * w * 0.10, r_rim * 0.26),
            (s * w * 0.36, r_rim * 0.82),
            (s * w * 0.46, r_rim * 0.98),
        ]
        if s < 0:
            rim_prof = list(reversed(rim_prof))
        mb.add_revolved_x_profile(rim_prof, segs, "mat_veh_chrome_trim", uv_mode="radial", uv_rect=AUTO_UV["TRUCK_RIM"], r_ref=r_rim)
        mb.add_cylinder_g((s * w * 0.08, 0.0, 0.0), (s * w * 0.44, 0.0, 0.0), r_rim * 0.36, r_rim * 0.25, 12, "mat_veh_dark_trim")
    else:
        _add_smooth_tire(0.0, w)
        if is_moto:
            hw_r = w * 0.36
            rim_prof = [(-hw_r, r_rim * 0.99), (-hw_r * 0.4, r_rim * 0.87), (+hw_r * 0.4, r_rim * 0.84), (+hw_r, r_rim * 0.99)]
            mb.add_revolved_x_profile(rim_prof, segs, "mat_veh_chrome_trim", uv_mode="radial", uv_rect=AUTO_UV["ALLOY_RIM"], r_ref=r_rim)
            mb.add_cylinder_g((-w * 0.44, 0.0, 0.0), (w * 0.44, 0.0, 0.0), r_rim * 0.24, r_rim * 0.24, 12, "mat_veh_dark_trim")
            # Ventilated stainless front/rear disc brake rotor + brake caliper!
            mb.add_cylinder_g((w * 0.30, 0.0, 0.0), (w * 0.35, 0.0, 0.0), r_rim * 0.62, r_rim * 0.62, 16, "mat_veh_chrome_trim")
            mb.add_box_g((w * 0.34, r_rim * 0.56, -r_rim * 0.18), (0.045, 0.075, 0.065), "mat_veh_dark_trim")
            for k in range(spokes):
                th = (2.0 * math.pi * k) / float(spokes)
                for dth in (-0.12, +0.12):
                    p0 = (0.0, math.sin(th + dth * 0.5) * r_rim * 0.20, math.cos(th + dth * 0.5) * r_rim * 0.20)
                    p1 = (0.0, math.sin(th + dth) * r_rim * 0.88, math.cos(th + dth) * r_rim * 0.88)
                    mb.add_cylinder_g(p0, p1, 0.011, 0.008, 4, "mat_veh_chrome_trim", cap0=False, cap1=False)
        elif is_truck_steel:
            s = 1.0 if side >= 0 else -1.0
            hw_r = w * 0.43
            # Solid dark steel inner brake-drum / wheel-disc backing sealing 100% of truck steer rim bore (0 daylight leak!)
            mb.add_cylinder_g((-s * hw_r * 0.92, 0.0, 0.0), (s * hw_r * 0.40, 0.0, 0.0), r_rim * 0.95, r_rim * 0.95, 12, "mat_veh_dark_trim")
            prof = [(-s * hw_r, r_rim * 0.98), (s * hw_r * 0.35, r_rim * 0.26), (s * hw_r * 0.85, r_rim * 0.84), (s * hw_r, r_rim * 0.98)]
            if s < 0:
                prof = list(reversed(prof))
            mb.add_revolved_x_profile(prof, segs, "mat_veh_chrome_trim", uv_mode="radial", uv_rect=AUTO_UV["TRUCK_RIM"], r_ref=r_rim)
            mb.add_cylinder_g((s * hw_r * 0.32, 0.0, 0.0), (s * (hw_r + 0.04), 0.0, 0.0), r_rim * 0.36, r_rim * 0.25, 12, "mat_veh_dark_trim")
        else:
            # Smooth 24-seg Passenger / SUV / Coach Steer 3D Split-5 (10-Spoke) Alloy Rim + Disc Brake Rotor & Caliper!
            s = 1.0 if side >= 0 else -1.0
            hw_r = w * 0.43
            rim_prof = [
                (-s * hw_r, r_rim * 0.99),
                (s * hw_r * 0.25, r_rim * 0.85),
                (s * hw_r * 0.82, r_rim * 0.88),
                (s * hw_r, r_rim * 0.99),
            ]
            if s < 0:
                rim_prof = list(reversed(rim_prof))
            mb.add_revolved_x_profile(rim_prof, segs, "mat_veh_chrome_trim", uv_mode="radial", uv_rect=AUTO_UV["ALLOY_RIM"], r_ref=r_rim)
            # Dark inner wheel well barrel
            mb.add_cylinder_g((-s * hw_r * 0.42, 0.0, 0.0), (s * hw_r * 0.12, 0.0, 0.0), r_rim * 0.84, r_rim * 0.84, 16, "mat_veh_dark_trim")
            # Ventilated steel brake disc rotor + 3D brake caliper!
            mb.add_cylinder_g((s * hw_r * 0.14, 0.0, 0.0), (s * hw_r * 0.30, 0.0, 0.0), r_rim * 0.72, r_rim * 0.72, 16, "mat_veh_chrome_trim", uv_rect=AUTO_UV["ALLOY_RIM"])
            mb.add_box_g((s * hw_r * 0.32, r_rim * 0.56, r_rim * 0.22), (hw_r * 0.34, r_rim * 0.28, r_rim * 0.44), "mat_veh_dark_trim")
            # Recessed 3D multi-spoke hub cap
            mb.add_cylinder_g((s * hw_r * 0.30, 0.0, 0.0), (s * hw_r * 0.90, 0.0, 0.0), r_rim * 0.26, r_rim * 0.21, 12, "mat_veh_chrome_trim")
            # 5 split-twin (10 sculpted 3D alloy spokes!)
            x_sp0 = s * hw_r * 0.74
            x_sp1 = s * hw_r * 0.84
            for k in range(spokes):
                th = (2.0 * math.pi * k) / float(spokes)
                for dth in (-0.15, +0.15):
                    p0 = (x_sp0, math.sin(th + dth * 0.5) * r_rim * 0.20, math.cos(th + dth * 0.5) * r_rim * 0.20)
                    p1 = (x_sp1, math.sin(th + dth) * r_rim * 0.89, math.cos(th + dth) * r_rim * 0.89)
                    mb.add_cylinder_g(p0, p1, r_rim * 0.068, r_rim * 0.052, 4, "mat_veh_chrome_trim", cap0=False, cap1=False)

    return mb.finalize_object(
        location_g=axle_pos_g, weld_dist=0.001, smooth_angle_deg=54.0,
        bake_ao=True, ao_height_m=radius * 2.0, ao_min=0.84,
    )


# ---------------------------------------------------------------------------
# 1. traffic_vn_motorbike.glb (2,800 - 3,700 tris) & 8. prop_vn_motorbike_row.glb
# ---------------------------------------------------------------------------

def _build_motorbike_parts(
    wheel_segs: int = 24, tube_segs: int = 8, paint_tint_rgb=None,
    steer_yaw_deg: float = 0.0, as_row_bike: bool = False, use_external_atlas: bool = True,
):
    r_w = 0.255
    zf, zr = -0.64, +0.62
    steer_pivot = (0.0, 0.84, -0.46)

    wf = build_wheel_object("Wheel_F", (0.0, r_w, zf), r_w, 0.092, 0, segs=wheel_segs, is_moto=True, spokes=5, use_external_atlas=use_external_atlas)
    wr = build_wheel_object("Wheel_R", (0.0, r_w, zr), r_w, 0.105, 0, segs=wheel_segs, is_moto=True, spokes=5, use_external_atlas=use_external_atlas)

    hb = MeshBuilder("Handlebar", use_external_atlas=use_external_atlas)
    px, py, pz = steer_pivot
    def L(gx, gy, gz):
        return (gx - px, gy - py, gz - pz)

    for sx in (-0.072, 0.072):
        hb.add_cylinder_g(L(sx, 0.80, -0.47), L(sx, 0.50, -0.56), 0.017, 0.018, tube_segs, "mat_veh_chrome_trim")
        hb.add_cylinder_g(L(sx, 0.51, -0.56), L(sx, r_w, zf), 0.024, 0.022, tube_segs, "mat_veh_dark_trim")
    hb.add_box_g(L(0.0, 0.78, -0.47), (0.17, 0.04, 0.06), "mat_veh_dark_trim", bevel=0.008)

    # Smooth curved aerodynamic front mudguard hugging Wheel_F (9 angles x 7 width points!)
    fend_grid = []
    fend_angles = [math.radians(a) for a in (-56, -38, -20, -2, 16, 34, 52, 68)]
    f_us = (-1.0, -0.68, -0.34, 0.0, 0.34, 0.68, 1.0) if not as_row_bike else (-1.0, -0.5, 0.0, 0.5, 1.0)
    for th in fend_angles:
        rf = r_w + 0.042
        cy_f = r_w + rf * math.cos(th)
        cz_f = zf - rf * math.sin(th)
        fend_grid.append([L(0.072 * u, cy_f - 0.026 * (u * u), cz_f) for u in f_us])
    hb.add_loft_grid(fend_grid, "mat_veh_paint", flip=False, uv_rect=AUTO_UV["BODY_CLEAN"])
    hb.add_loft_grid([[(x, y - 0.012, z + 0.005) for (x, y, z) in r] for r in fend_grid], "mat_veh_dark_trim", flip=True)

    # Sculpted curved handlebar headlight cowl + smoked meter visor
    cowl_segs = 10 if as_row_bike else 14
    cowl_grid = []
    for cz_c, cy_c, hw_c, hh_c in ((-0.57, 0.93, 0.11, 0.042), (-0.53, 0.955, 0.19, 0.066), (-0.47, 0.965, 0.21, 0.065), (-0.41, 0.96, 0.17, 0.048)):
        cowl_grid.append([L(math.cos(2 * math.pi * s / cowl_segs) * hw_c, cy_c + math.sin(2 * math.pi * s / cowl_segs) * hh_c, cz_c) for s in range(cowl_segs)])
    hb.add_loft_grid(cowl_grid, "mat_veh_paint", close_v=True, flip=False, uv_rect=AUTO_UV["BODY_CLEAN"])
    hb.add_box_g(L(0.0, 0.955, -0.562), (0.17, 0.095, 0.055), "mat_veh_headlight", bevel=0.018, bevel_segs=2, rot_g_deg=(14.0, 0.0, 0.0), uv_rect=(0.068, 0.275, 0.230, 0.475))
    hb.add_box_g(L(0.0, 1.025, -0.49), (0.19, 0.070, 0.032), "mat_veh_dark_trim", bevel=0.008, rot_g_deg=(-28.0, 0.0, 0.0))

    for side in (-1, 1):
        hb.add_tube_path_g([L(side * 0.14, 0.95, -0.45), L(side * 0.25, 0.955, -0.40), L(side * 0.36, 0.95, -0.35)], 0.017, tube_segs, "mat_veh_dark_trim")
        hb.add_cylinder_g(L(side * 0.22, 0.94, -0.44), L(side * 0.34, 0.935, -0.40), 0.006, 0.005, 4, "mat_veh_chrome_trim")
        hb.add_cylinder_g(L(side * 0.17, 0.98, -0.44), L(side * 0.29, 1.09, -0.43), 0.006, 0.005, 5, "mat_veh_chrome_trim")
        hb.add_box_g(L(side * 0.31, 1.095, -0.425), (0.098, 0.064, 0.028), "mat_veh_dark_trim", bevel=0.008, rot_g_deg=(0.0, side * -12.0, side * 6.0))

    hb_obj = hb.finalize_object(location_g=steer_pivot, weld_dist=0.001, smooth_angle_deg=48.0, bake_ao=True, ao_height_m=0.85, ao_min=0.82, paint_tint_rgb=paint_tint_rgb)

    bd = MeshBuilder("Body", use_external_atlas=use_external_atlas)
    # 1. Sleek curved legshield apron (7 vertical stations x 9 width samples)
    leg_stations = [
        (0.21, -0.36, -0.22, 0.155, 0.040),
        (0.34, -0.44, -0.25, 0.195, 0.064),
        (0.48, -0.52, -0.29, 0.220, 0.086),
        (0.64, -0.575, -0.34, 0.228, 0.098),
        (0.76, -0.565, -0.38, 0.205, 0.085),
        (0.86, -0.535, -0.41, 0.165, 0.062),
        (0.92, -0.485, -0.42, 0.130, 0.040),
    ]
    leg_us = (-1.0, -0.75, -0.50, -0.25, 0.0, 0.25, 0.50, 0.75, 1.0) if not as_row_bike else (-1.0, -0.60, -0.25, 0.25, 0.60, 1.0)
    leg_out, leg_in = [], []
    for y_l, zf_l, zb_l, hw_l, bow in leg_stations:
        leg_out.append([(u * hw_l, y_l, zf_l + bow * (u * u)) for u in leg_us])
        leg_in.append([(u * hw_l * 0.90, y_l, zb_l + 0.025 * (u * u)) for u in leg_us])
    bd.add_loft_grid(leg_out, "mat_veh_paint", flip=True, uv_rect=AUTO_UV["BODY_CLEAN"])
    bd.add_loft_grid(leg_in, "mat_veh_dark_trim", flip=False)
    for side_idx in (0, -1):
        bd.add_loft_grid([[leg_out[i][side_idx], leg_in[i][side_idx]] for i in range(len(leg_stations))], "mat_veh_paint", flip=(side_idx == 0), uv_rect=AUTO_UV["BODY_CLEAN"])
    bd.add_loft_grid([leg_out[-1], leg_in[-1]], "mat_veh_dark_trim", flip=True)
    bd.add_loft_grid([leg_out[0], leg_in[0]], "mat_veh_dark_trim", flip=False)
    bd.add_box_g((0.0, 0.66, -0.582), (0.088, 0.17, 0.024), "mat_veh_chrome_trim", bevel=0.006, rot_g_deg=(-14.0, 0.0, 0.0))
    for side in (-1, 1):
        bd.add_box_g((side * 0.128, 0.72, -0.538), (0.048, 0.092, 0.024), "mat_veh_headlight", bevel=0.006, rot_g_deg=(-10.0, side * -28.0, 0.0), uv_rect=(0.020, 0.285, 0.056, 0.470), mirror_u=(side < 0))

    # 2. Floorboard + lower painted belly pan
    bd.add_box_g((0.0, 0.225, -0.06), (0.37, 0.065, 0.46), "mat_veh_dark_trim", bevel=0.012)
    bd.add_box_g((0.0, 0.165, -0.02), (0.32, 0.075, 0.56), "mat_veh_paint", bevel=0.015, uv_rect=AUTO_UV["BODY_CLEAN"])

    # 3. High-res sculpted rear body fairings (8 stations x 12-point cross-section)
    rear_stations = [
        (-0.18, 0.21, 0.34, 0.14, 0.16, 0.14),
        (-0.04, 0.22, 0.56, 0.15, 0.195, 0.16),
        (0.14, 0.25, 0.66, 0.155, 0.225, 0.178),
        (0.36, 0.32, 0.72, 0.145, 0.232, 0.182),
        (0.58, 0.41, 0.76, 0.125, 0.212, 0.165),
        (0.76, 0.52, 0.78, 0.092, 0.160, 0.125),
        (0.87, 0.61, 0.78, 0.062, 0.105, 0.082),
        (0.94, 0.66, 0.77, 0.042, 0.068, 0.052),
    ]
    n_ring = 8 if as_row_bike else 12
    rear_grid = []
    for rz, yb, yt, wb, wm, wt in rear_stations:
        yc = 0.5 * (yb + yt)
        hh = 0.5 * (yt - yb)
        ring = []
        for s in range(n_ring):
            th = -math.pi * 0.5 + (2.0 * math.pi * s) / float(n_ring)
            sy = math.sin(th)
            cx = math.cos(th)
            hw = (wm if abs(sy) < 0.4 else (wt if sy > 0 else wb))
            ring.append((cx * hw, yc + sy * hh, rz))
        rear_grid.append(ring)
    bd.add_loft_grid(rear_grid, "mat_veh_paint", close_v=True, flip=False, uv_rect=AUTO_UV["BODY_CLEAN"])
    bd.add_poly_g(rear_grid[-1], "mat_veh_dark_trim", flip=False)
    bd.add_poly_g(rear_grid[0], "mat_veh_paint", flip=True, uv_rect=AUTO_UV["BODY_CLEAN"])

    # 4. Sculpted contoured dual leather seat (6 stations x 10-point cross-section)
    seat_stations = [
        (-0.08, 0.61, 0.71, 0.115),
        (0.08, 0.64, 0.745, 0.150),
        (0.26, 0.67, 0.775, 0.168),
        (0.48, 0.72, 0.825, 0.168),
        (0.68, 0.75, 0.840, 0.152),
        (0.84, 0.76, 0.825, 0.110),
    ]
    seat_grid = []
    n_sr = 8 if as_row_bike else 10
    for sz, syb, syt, sw in seat_stations:
        yc, hh = 0.5 * (syb + syt), 0.5 * (syt - syb)
        seat_grid.append([(math.cos(-math.pi * 0.5 + 2 * math.pi * s / n_sr) * sw, yc + math.sin(-math.pi * 0.5 + 2 * math.pi * s / n_sr) * hh, sz) for s in range(n_sr)])
    bd.add_loft_grid(seat_grid, "mat_veh_dark_trim", close_v=True, flip=False)
    bd.add_poly_g(seat_grid[0], "mat_veh_dark_trim", flip=True)
    bd.add_poly_g(seat_grid[-1], "mat_veh_dark_trim", flip=False)

    # 5. Curved chrome passenger grab rail + taillight + rear fender + VN white motorbike plate
    bd.add_tube_path_g([(-0.14, 0.75, 0.62), (-0.15, 0.80, 0.76), (-0.11, 0.83, 0.89), (0.0, 0.84, 0.945), (0.11, 0.83, 0.89), (0.15, 0.80, 0.76), (0.14, 0.75, 0.62)], 0.015, tube_segs, "mat_veh_chrome_trim")
    bd.add_box_g((0.0, 0.715, 0.928), (0.15, 0.080, 0.046), "mat_veh_taillight", bevel=0.010, rot_g_deg=(-12.0, 0.0, 0.0), uv_rect=AUTO_UV["TAILLIGHT"])
    bd.add_box_g((0.0, 0.51, 0.865), (0.14, 0.24, 0.032), "mat_veh_dark_trim", rot_g_deg=(-26.0, 0.0, 0.0))
    bd.add_box_g((0.0, 0.50, 0.896), (0.19, 0.14, 0.014), "mat_veh_plate_white", rot_g_deg=(-26.0, 0.0, 0.0), uv_rect=AUTO_UV["PLATE_WHITE_SQ"])

    # 6. Exhaust muffler + chrome heat shield + CVT transmission housing + twin rear coil shocks + kickstand
    bd.add_cylinder_g((0.11, 0.22, 0.24), (0.17, 0.36, 0.78), 0.052, 0.064, max(8, tube_segs), "mat_veh_dark_trim")
    bd.add_box_g((0.208, 0.31, 0.56), (0.022, 0.072, 0.36), "mat_veh_chrome_trim", bevel=0.006, rot_g_deg=(15.0, 6.0, 0.0))
    bd.add_box_g((-0.125, 0.265, 0.44), (0.088, 0.138, 0.44), "mat_veh_dark_trim", bevel=0.016)
    bd.add_cylinder_g((-0.11, 0.56, 0.54), (-0.11, 0.30, 0.62), 0.024, 0.024, tube_segs, "mat_veh_chrome_trim")
    bd.add_cylinder_g((-0.13, 0.20, 0.12), (-0.24, 0.015, 0.24), 0.012, 0.010, 5, "mat_veh_dark_trim")

    if not as_row_bike:
        bd.add_under_chassis_ao_quad(half_w=0.14, z0=-0.56, z1=0.56, y=0.014)

    body_obj = bd.finalize_object(location_g=(0.0, 0.0, 0.0), weld_dist=0.001, smooth_angle_deg=48.0, bake_ao=True, ao_height_m=0.65, ao_min=0.82, paint_tint_rgb=paint_tint_rgb)
    if abs(steer_yaw_deg) > 1e-4:
        hb_obj.rotation_euler = Euler((0.0, 0.0, math.radians(steer_yaw_deg)), "XYZ")
    return [body_obj, hb_obj, wf, wr]


def build_traffic_motorbike():
    clear_scene()
    return _build_motorbike_parts(wheel_segs=24, tube_segs=7, as_row_bike=False, use_external_atlas=True)


def build_prop_motorbike_row():
    """Rebuild prop_vn_motorbike_row.glb as 3 smooth curved LOD0 parked VN scooters (<= 7,500 tris, 0 wall mats)."""
    clear_scene()
    configs = [
        (-1.04, -0.05, +7.0, +7.5, +20.0, (0.74, 0.14, 0.14)),
        (+0.02, +0.06, -4.5, +6.5, +15.0, (0.84, 0.85, 0.86)),
        (+1.04, -0.04, +5.5, +8.0, +24.0, (0.16, 0.30, 0.56)),
    ]
    all_parts = []
    for x_off, z_off, yaw_d, lean_d, steer_d, tint in configs:
        # Use dedicated non-wall automotive PBR mats (0 cross-pack URI risk, 100% verify_world_vn_assets compliant!)
        parts = _build_motorbike_parts(wheel_segs=16, tube_segs=5, paint_tint_rgb=tint, steer_yaw_deg=steer_d, as_row_bike=True, use_external_atlas=False)
        bpy.context.view_layer.update()
        mat_xform = Matrix.Translation(g2b(x_off, 0.0, z_off)) @ Matrix.Rotation(math.radians(yaw_d), 4, "Z") @ Matrix.Rotation(math.radians(lean_d), 4, "Y")
        min_z = min((mat_xform @ p.matrix_world @ v.co).z for p in parts for v in p.data.vertices)
        lift = Matrix.Translation(Vector((0.0, 0.0, -min_z)))
        for p in parts:
            p.matrix_world = lift @ mat_xform @ p.matrix_world
            all_parts.append(p)

    bpy.ops.object.select_all(action="DESELECT")
    for p in all_parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = all_parts[0]
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bpy.ops.object.join()
    merged = bpy.context.active_object
    merged.name = "MotorbikeRow"
    return [merged]


# ---------------------------------------------------------------------------
# 2. traffic_vn_sedan.glb (Smooth Curved LOD0 4,600 - 6,500 tris)
# ---------------------------------------------------------------------------

def build_traffic_sedan():
    clear_scene()
    r_w = 0.32
    zf, zr, x_trk = -1.36, +1.32, 0.77

    w_fl = build_wheel_object("Wheel_FL", (-x_trk, r_w, zf), r_w, 0.215, -1, segs=24, spokes=5)
    w_fr = build_wheel_object("Wheel_FR", (+x_trk, r_w, zf), r_w, 0.215, +1, segs=24, spokes=5)
    w_rl = build_wheel_object("Wheel_RL", (-x_trk, r_w, zr), r_w, 0.215, -1, segs=24, spokes=5)
    w_rr = build_wheel_object("Wheel_RR", (+x_trk, r_w, zr), r_w, 0.215, +1, segs=24, spokes=5)

    bd = MeshBuilder("Body")
    hw_body, y_bot, y_belt, z_front, z_rear = 0.90, 0.22, 0.90, -2.28, +2.28
    z_side_f, z_side_r = z_front + 0.20, z_rear - 0.18

    def sedan_x(y: float, z: float) -> float:
        if z < -1.55:
            t = max(0.0, min(1.0, (-1.55 - z) / (-1.55 - z_front)))
            plan = 1.0 - 0.14 * (t * t)
        elif z > 1.50:
            t = max(0.0, min(1.0, (z - 1.50) / (z_rear - 1.50)))
            plan = 1.0 - 0.12 * (t * t)
        else:
            plan = 1.0
        if y < 0.45:
            t_r = (0.45 - y) / 0.23
            vert = 1.0 - 0.065 * (t_r * t_r)
        else:
            vert = 1.0 - 0.032 * max(0.0, (y - 0.65) / 0.35)
        return hw_body * plan * vert

    def sedan_y_top(z: float) -> float:
        if z < -1.04:
            t = max(0.0, min(1.0, (-1.04 - z) / (-1.04 - z_side_f)))
            return y_belt - 0.18 * (t ** 1.45)
        if z > 1.66:
            t = max(0.0, min(1.0, (z - 1.66) / (z_side_r - 1.66)))
            return 0.935 - 0.075 * (t ** 1.35)
        if z > 1.15:
            return y_belt + 0.035 * ((z - 1.15) / (1.66 - 1.15))
        return y_belt

    arches = [(zf, r_w, r_w + 0.056), (zr, r_w, r_w + 0.056)]
    for side in (-1, 1):
        bd.add_wheel_arch_band_side(
            side=side, x_outer_fn=sedan_x, y_bot=y_bot, y_top=sedan_y_top,
            z_stations=[z_side_f, z_side_r], wheel_arches=arches,
            mat_body="mat_veh_paint", mat_liner="mat_veh_dark_trim", mat_flare="mat_veh_paint",
            liner_depth=0.34, flare_proud=0.022, flare_thick=0.044, arch_segs=14,
            uv_rect=AUTO_UV["BODY_PAINT"],
        )

    # Smooth 11-wide curved modern VN sedan nose, rounded hood leading lip & dual power-bulge creases (QA-V0223-P2-02)
    xs_u = (-1.0, -0.88, -0.72, -0.52, -0.28, 0.0, 0.28, 0.52, 0.72, 0.88, 1.0)
    fb_grid = []
    for zc, yc, cr, w_sc in (
        (z_front + 0.058, y_bot, 0.0, 0.96),
        (z_front - 0.008, 0.31, 0.007, 0.99),
        (z_front - 0.036, 0.47, 0.015, 1.00),
        (z_front - 0.016, 0.60, 0.022, 1.00),
        (z_front + 0.018, 0.675, 0.028, 0.995),
        (z_front + 0.064, sedan_y_top(z_side_f), 0.032, 1.00),
    ):
        bow = z_side_f - zc
        hw = sedan_x(yc, z_side_f) * w_sc
        fb_grid.append([(u * hw, yc + cr * (1.0 - u * u), zc + bow * (u * u)) for u in xs_u])
    bd.add_loft_grid(fb_grid, "mat_veh_paint", flip=False, uv_rect=AUTO_UV["BODY_CLEAN"])

    hood_grid = []
    for z_edge, bow, cr in zip(
        (z_side_f, -1.90, -1.64, -1.36, -1.04),
        (z_side_f - (z_front + 0.064), 0.100, 0.064, 0.036, 0.020),
        (0.032, 0.044, 0.048, 0.040, 0.026),
    ):
        y_edge = sedan_y_top(z_edge)
        hw = sedan_x(y_edge, z_edge)
        zc = z_edge - bow
        row = []
        for u in xs_u:
            # Subtle twin hood character creases at |u| ~ 0.52!
            crease = 0.009 * math.exp(-((abs(u) - 0.52) / 0.15) ** 2)
            row.append((u * hw, y_edge + cr * (1.0 - u * u) + crease, zc + bow * (u * u)))
        hood_grid.append(row)
    bd.add_loft_grid(hood_grid, "mat_veh_paint", flip=False, uv_rect=AUTO_UV["BODY_CLEAN"])

    # Smooth curved crowned roof + curved windshield + rear window
    roof_grid = []
    for zc, yc, hw_r, cr, bow in ((-0.34, 1.40, 0.65, 0.045, 0.06), (-0.04, 1.43, 0.665, 0.052, 0.03), (0.34, 1.435, 0.66, 0.050, 0.01), (0.74, 1.415, 0.64, 0.044, -0.02), (1.06, 1.375, 0.61, 0.035, -0.05)):
        roof_grid.append([(u * hw_r, yc + cr * (1.0 - u * u), zc + bow * (u * u)) for u in (-1.0, -0.72, -0.38, 0.0, 0.38, 0.72, 1.0)])
    bd.add_loft_grid(roof_grid, "mat_veh_paint", flip=False, uv_rect=AUTO_UV["BODY_CLEAN"])

    ws_grid = []
    for t in (0.0, 0.33, 0.67, 1.0):
        zc = -1.04 + 0.70 * t
        yc = 0.895 + 0.505 * t
        hw_w = 0.83 - 0.20 * t
        ws_grid.append([(u * hw_w, yc + 0.032 * (1.0 - u * u), zc + 0.065 * (1.0 - 0.25 * t) * (u * u)) for u in (-1.0, -0.66, -0.33, 0.0, 0.33, 0.66, 1.0)])
    bd.add_loft_grid(ws_grid, "mat_veh_glass", flip=False)

    rg_grid = []
    for t in (0.0, 0.33, 0.67, 1.0):
        zc = 1.06 + 0.60 * t
        yc = 1.375 - 0.440 * t
        hw_w = 0.60 + 0.21 * t
        rg_grid.append([(u * hw_w, yc + 0.025 * (1.0 - u * u), zc - 0.055 * (u * u)) for u in (-1.0, -0.66, -0.33, 0.0, 0.33, 0.66, 1.0)])
    bd.add_loft_grid(rg_grid, "mat_veh_glass", flip=False)

    # Rear trunk deck + curved rear bumper
    trunk_grid = []
    for z_edge, bow, cr in zip((1.66, 1.88, z_side_r), (-0.04, -0.08, z_side_r - (z_rear - 0.04)), (0.024, 0.022, 0.016)):
        y_edge = sedan_y_top(z_edge)
        hw = sedan_x(y_edge, z_edge)
        trunk_grid.append([(u * hw, y_edge + cr * (1.0 - u * u), (z_edge - bow) + bow * (u * u)) for u in xs_u])
    for zc, yc, cr in ((z_rear, 0.66, 0.012), (z_rear + 0.01, 0.46, 0.010), (z_rear - 0.04, y_bot, 0.0)):
        bow = z_side_r - zc
        hw = sedan_x(yc, z_side_r)
        trunk_grid.append([(u * hw, yc + cr * (1.0 - u * u), zc + bow * (u * u)) for u in xs_u])
    bd.add_loft_grid(trunk_grid, "mat_veh_paint", flip=False, uv_rect=AUTO_UV["BODY_CLEAN"])

    # Side greenhouse glass + smooth sculpted A/B/C pillars + mirrors + handles
    for side in (-1, 1):
        sg_bot = [(side * 0.855, y_belt - 0.02, -0.96), (side * 0.865, y_belt - 0.02, +0.16), (side * 0.845, y_belt - 0.01, +1.28), (side * 0.820, 0.920, +1.64)]
        sg_top = [(side * 0.640, 1.385, -0.32), (side * 0.650, 1.420, +0.18), (side * 0.630, 1.400, +0.76), (side * 0.600, 1.365, +1.05)]
        bd.add_loft_grid([sg_bot, sg_top], "mat_veh_glass", flip=(side > 0))
        bd.add_tube_path_g([(side * 0.85, y_belt - 0.01, -1.03), (side * 0.75, 1.15, -0.68), (side * 0.65, 1.40, -0.34)], 0.036, 7, "mat_veh_paint", uv_rect=AUTO_UV["BODY_CLEAN"])
        bd.add_tube_path_g([(side * 0.65, 1.40, -0.34), (side * 0.665, 1.435, 0.18), (side * 0.64, 1.415, 0.74), (side * 0.61, 1.375, 1.06)], 0.034, 7, "mat_veh_paint", uv_rect=AUTO_UV["BODY_CLEAN"])
        bd.add_loft_grid([[(side * 0.61, 1.37, 1.04), (side * 0.63, 1.39, 0.88)], [(side * 0.81, 0.94, 1.65), (side * 0.84, 0.91, 1.34)]], "mat_veh_paint", flip=(side < 0), uv_rect=AUTO_UV["BODY_CLEAN"])
        bd.add_box_g((side * 0.75, 1.16, 0.14), (0.032, 0.49, 0.088), "mat_veh_dark_trim", rot_g_deg=(0.0, 0.0, side * 19.0))
        bd.add_box_g((side * 0.865, y_belt + 0.005, 0.24), (0.025, 0.024, 2.38), "mat_veh_chrome_trim")
        for hz in (-0.12, 0.78):
            bd.add_box_g((side * 0.905, 0.80, hz), (0.032, 0.034, 0.16), "mat_veh_chrome_trim", bevel=0.008)
        bd.add_cylinder_g((side * 0.84, 0.90, -0.78), (side * 0.91, 0.96, -0.74), 0.018, 0.016, 6, "mat_veh_dark_trim")
        bd.add_box_g((side * 0.935, 0.97, -0.73), (0.125, 0.092, 0.088), "mat_veh_paint", bevel=0.024, bevel_segs=2, rot_g_deg=(0.0, side * -12.0, 0.0), uv_rect=AUTO_UV["BODY_CLEAN"])

    # 3D Dark Cabin Interior Silhouette (visible subtly through sleek dark smoked glass!)
    bd.add_cabin_interior_silhouette(
        half_w=0.68, y_floor=0.44, z_dash=-0.72,
        seat_rows=[([-0.34, +0.34], -0.02, 0.44, 0.56), ([-0.38, 0.0, +0.38], +0.86, 0.36, 0.52)],
        steer_x=-0.34, seat_bevel=0.0,
    )

    # Underbody + diffuser + chrome exhaust + UV-mapped Sedan Mesh Grille + Crystal Headlights + Ruby Taillights + VN Plates
    bd.add_box_g((0.0, y_bot + 0.02, 0.0), (1.36, 0.08, 4.10), "mat_veh_dark_trim")
    bd.add_box_g((0.0, 0.28, z_rear - 0.03), (1.36, 0.12, 0.12), "mat_veh_dark_trim", bevel=0.018)
    bd.add_cylinder_g((0.46, 0.24, z_rear - 0.15), (0.46, 0.24, z_rear + 0.02), 0.040, 0.040, 12, "mat_veh_chrome_trim")

    # Atlas-mapped Sedan Honeycomb Grille + Sleek Chrome Brow Trim + Lower Air Dam
    bd.add_box_g((0.0, 0.555, z_front - 0.018), (0.88, 0.215, 0.065), "mat_veh_grille_atlas", bevel=0.018, bevel_segs=2, uv_rect=AUTO_UV["GRILLE_SEDAN"])
    bd.add_box_g((0.0, 0.668, z_front - 0.008), (0.90, 0.028, 0.042), "mat_veh_chrome_trim", bevel=0.008)
    bd.add_box_g((0.0, 0.325, z_front + 0.005), (1.16, 0.115, 0.065), "mat_veh_dark_trim", bevel=0.014)
    for side in (-1, 1):
        bd.add_box_g((side * 0.59, 0.648, z_front + 0.105), (0.37, 0.115, 0.13), "mat_veh_headlight", bevel=0.022, bevel_segs=2, rot_g_deg=(4.0, side * -20.0, side * 3.0), uv_rect=AUTO_UV["HEADLIGHT"], mirror_u=(side < 0))
        bd.add_box_g((side * 0.61, 0.77, z_rear - 0.09), (0.37, 0.115, 0.12), "mat_veh_taillight", bevel=0.020, bevel_segs=2, rot_g_deg=(0.0, side * 18.0, 0.0), uv_rect=AUTO_UV["TAILLIGHT"], mirror_u=(side > 0))
    bd.add_box_g((0.0, 1.46, 0.72), (0.04, 0.065, 0.16), "mat_veh_paint", bevel=0.008, rot_g_deg=(14.0, 0.0, 0.0), uv_rect=AUTO_UV["BODY_CLEAN"])
    bd.add_box_g((0.0, 0.415, z_front - 0.048), (0.47, 0.11, 0.018), "mat_veh_plate_white", uv_rect=AUTO_UV["PLATE_WHITE_LONG"])
    bd.add_box_g((0.0, 0.62, z_rear + 0.024), (0.33, 0.165, 0.018), "mat_veh_plate_white", uv_rect=AUTO_UV["PLATE_WHITE_SQ"])
    bd.add_under_chassis_ao_quad(half_w=0.66, z0=-1.86, z1=1.86, y=0.016)

    body_obj = bd.finalize_object(location_g=(0.0, 0.0, 0.0), weld_dist=0.0015, smooth_angle_deg=44.0, bake_ao=True, ao_height_m=0.65, ao_min=0.80)
    return [body_obj, w_fl, w_fr, w_rl, w_rr]


# ---------------------------------------------------------------------------
# 3. traffic_vn_suv_pickup.glb (Smooth Curved LOD0 4,800 - 6,800 tris)
# ---------------------------------------------------------------------------

def build_traffic_suv_pickup():
    clear_scene()
    r_w = 0.40
    zf, zr, x_trk = -1.62, +1.52, 0.82

    w_fl = build_wheel_object("Wheel_FL", (-x_trk, r_w, zf), r_w, 0.255, -1, segs=24, spokes=5)
    w_fr = build_wheel_object("Wheel_FR", (+x_trk, r_w, zf), r_w, 0.255, +1, segs=24, spokes=5)
    w_rl = build_wheel_object("Wheel_RL", (-x_trk, r_w, zr), r_w, 0.255, -1, segs=24, spokes=5)
    w_rr = build_wheel_object("Wheel_RR", (+x_trk, r_w, zr), r_w, 0.255, +1, segs=24, spokes=5)

    bd = MeshBuilder("Body")
    hw_body, y_bot, y_belt, z_front, z_rear = 0.93, 0.36, 1.14, -2.62, +2.62
    z_side_f, z_side_r = z_front + 0.16, z_rear - 0.06

    def pickup_x(y: float, z: float) -> float:
        if z < -1.95:
            t = max(0.0, min(1.0, (-1.95 - z) / (-1.95 - z_front)))
            plan = 1.0 - 0.11 * (t * t)
        elif z > 2.15:
            t = max(0.0, min(1.0, (z - 2.15) / (z_rear - 2.15)))
            plan = 1.0 - 0.06 * (t * t)
        else:
            plan = 1.0
        vert = 1.0 - 0.05 * max(0.0, (0.58 - y) / 0.24)
        return hw_body * plan * vert

    def pickup_y_top(z: float) -> float:
        if z < -1.12:
            t = max(0.0, min(1.0, (-1.12 - z) / (-1.12 - z_side_f)))
            return y_belt - 0.10 * (t ** 1.45)
        return y_belt

    arches = [(zf, r_w, r_w + 0.082), (zr, r_w, r_w + 0.082)]
    for side in (-1, 1):
        bd.add_wheel_arch_band_side(
            side=side, x_outer_fn=pickup_x, y_bot=y_bot, y_top=pickup_y_top,
            z_stations=[z_side_f, z_side_r], wheel_arches=arches,
            mat_body="mat_veh_paint", mat_liner="mat_veh_dark_trim", mat_flare="mat_veh_dark_trim",
            liner_depth=0.38, flare_proud=0.056, flare_thick=0.074, arch_segs=14,
            uv_rect=AUTO_UV["BODY_PAINT"],
        )

    xs_u = (-1.0, -0.86, -0.68, -0.46, -0.22, 0.0, 0.22, 0.46, 0.68, 0.86, 1.0)
    nose_grid = []
    for zc, yc, cr in ((z_front + 0.01, y_bot, 0.0), (z_front - 0.02, 0.64, 0.012), (z_front - 0.02, 0.88, 0.018), (z_front + 0.02, pickup_y_top(z_side_f), 0.026)):
        bow = z_side_f - zc
        hw = pickup_x(yc, z_side_f)
        nose_grid.append([(u * hw, yc + cr * (1.0 - u * u), zc + bow * (u * u)) for u in xs_u])
    bd.add_loft_grid(nose_grid, "mat_veh_paint", flip=False, uv_rect=AUTO_UV["BODY_CLEAN"])

    hood_grid = []
    for z_edge, bow, cr in zip((z_side_f, -2.14, -1.78, -1.44, -1.12), (z_side_f - (z_front + 0.02), 0.075, 0.055, 0.035, 0.02), (0.026, 0.042, 0.046, 0.040, 0.030)):
        y_edge = pickup_y_top(z_edge)
        hw = pickup_x(y_edge, z_edge)
        zc = z_edge - bow
        hood_grid.append([(u * hw, y_edge + cr * (1.0 - u * u) + 0.014 * math.exp(-((abs(u) - 0.48) / 0.14) ** 2), zc + bow * (u * u)) for u in xs_u])
    bd.add_loft_grid(hood_grid, "mat_veh_paint", flip=False, uv_rect=AUTO_UV["BODY_CLEAN"])

    roof_grid = []
    for zc, yc, hw_r, cr, bow in ((-0.50, 1.73, 0.74, 0.045, 0.05), (-0.12, 1.755, 0.75, 0.050, 0.02), (0.34, 1.76, 0.75, 0.048, 0.0), (0.78, 1.74, 0.74, 0.040, -0.02)):
        roof_grid.append([(u * hw_r, yc + cr * (1.0 - u * u), zc + bow * (u * u)) for u in (-1.0, -0.66, -0.33, 0.0, 0.33, 0.66, 1.0)])
    bd.add_loft_grid(roof_grid, "mat_veh_paint", flip=False, uv_rect=AUTO_UV["BODY_CLEAN"])

    ws_grid = []
    for t in (0.0, 0.33, 0.67, 1.0):
        zc = -1.10 + 0.59 * t
        yc = 1.15 + 0.57 * t
        hw_w = 0.85 - 0.15 * t
        ws_grid.append([(u * hw_w, yc + 0.028 * (1.0 - u * u), zc + 0.05 * (u * u)) for u in (-1.0, -0.66, -0.33, 0.0, 0.33, 0.66, 1.0)])
    bd.add_loft_grid(ws_grid, "mat_veh_glass", flip=False)

    bd.add_box_g((0.0, 1.44, 0.84), (1.46, 0.62, 0.08), "mat_veh_paint", bevel=0.015, uv_rect=AUTO_UV["BODY_CLEAN"])
    bd.add_box_g((0.0, 1.48, 0.885), (1.18, 0.42, 0.03), "mat_veh_glass")

    for side in (-1, 1):
        sg_bot = [(side * 0.90, y_belt - 0.025, -1.04), (side * 0.90, y_belt - 0.025, -0.05), (side * 0.90, y_belt - 0.025, +0.80)]
        sg_top = [(side * 0.73, 1.72, -0.48), (side * 0.74, 1.75, +0.15), (side * 0.73, 1.73, +0.78)]
        bd.add_loft_grid([sg_bot, sg_top], "mat_veh_glass", flip=(side > 0))
        bd.add_tube_path_g([(side * 0.90, y_belt, -1.10), (side * 0.74, 1.73, -0.50), (side * 0.75, 1.75, 0.15), (side * 0.74, 1.73, 0.78), (side * 0.89, y_belt, 0.85)], 0.042, 7, "mat_veh_paint", uv_rect=AUTO_UV["BODY_CLEAN"])
        bd.add_box_g((side * 0.81, 1.44, -0.06), (0.04, 0.58, 0.10), "mat_veh_dark_trim", rot_g_deg=(0.0, 0.0, side * 14.0))
        bd.add_tube_path_g([(side * 0.60, 1.76, -0.35), (side * 0.60, 1.835, -0.22), (side * 0.60, 1.835, 0.64), (side * 0.60, 1.76, 0.74)], 0.018, 6, "mat_veh_chrome_trim")
        bd.add_cylinder_g((side * 0.88, 1.18, -0.84), (side * 0.95, 1.24, -0.80), 0.020, 0.018, 6, "mat_veh_dark_trim")
        bd.add_box_g((side * 0.98, 1.26, -0.79), (0.125, 0.145, 0.092), "mat_veh_chrome_trim", bevel=0.022, bevel_segs=2)
        bd.add_box_g((side * 0.95, 0.34, -0.05), (0.14, 0.055, 2.02), "mat_veh_dark_trim", bevel=0.01)
        bd.add_box_g((side * 1.01, 0.34, -0.05), (0.025, 0.032, 1.98), "mat_veh_chrome_trim")
        for hz in (-0.30, 0.45):
            bd.add_box_g((side * 0.935, 1.04, hz), (0.035, 0.038, 0.17), "mat_veh_chrome_trim", bevel=0.008)

    # 3D Double-Cab Interior Silhouette (dashboard, steering wheel, front + rear seats)
    bd.add_cabin_interior_silhouette(
        half_w=0.72, y_floor=0.72, z_dash=-0.82,
        seat_rows=[([-0.36, +0.36], -0.18, 0.46, 0.56), ([-0.38, 0.0, +0.38], +0.58, 0.38, 0.52)],
        steer_x=-0.36,
    )

    # Open Pickup Cargo Bed + Sports Tubular Rollbar
    z_bed0, z_bed1 = 0.92, z_rear - 0.08
    bd.add_box_g((0.0, 0.72, 0.5 * (z_bed0 + z_bed1)), (1.58, 0.06, z_bed1 - z_bed0), "mat_veh_dark_trim")
    bd.add_box_g((0.0, 0.94, z_bed0 + 0.04), (1.58, 0.44, 0.08), "mat_veh_dark_trim")
    for side in (-1, 1):
        bd.add_box_g((side * 0.83, 0.94, 0.5 * (z_bed0 + z_bed1)), (0.14, 0.42, z_bed1 - z_bed0), "mat_veh_dark_trim")
        bd.add_box_g((side * 0.87, y_belt + 0.02, 0.5 * (z_bed0 + z_bed1)), (0.10, 0.045, z_bed1 - z_bed0 + 0.04), "mat_veh_dark_trim")
    bd.add_box_g((0.0, 0.83, z_rear - 0.05), (1.76, 0.64, 0.11), "mat_veh_paint", bevel=0.022, uv_rect=AUTO_UV["BODY_CLEAN"])
    bd.add_box_g((0.0, 1.04, z_rear + 0.01), (0.20, 0.055, 0.035), "mat_veh_dark_trim")
    bd.add_tube_path_g([(-0.78, y_belt + 0.03, 1.04), (-0.72, 1.72, 1.02), (0.0, 1.74, 1.02), (0.72, 1.72, 1.02), (0.78, y_belt + 0.03, 1.04)], 0.035, 8, "mat_veh_dark_trim")
    for side in (-1, 1):
        bd.add_cylinder_g((side * 0.72, 1.70, 1.04), (side * 0.80, y_belt + 0.03, 1.62), 0.028, 0.028, 8, "mat_veh_dark_trim")

    # Atlas-mapped SUV Grille + Rugged Bumpers + Skid Plate + Headlights/Taillights + VN Plates
    bd.add_box_g((0.0, 0.84, z_front - 0.025), (1.04, 0.34, 0.075), "mat_veh_grille_atlas", bevel=0.016, uv_rect=AUTO_UV["GRILLE_SUV"])
    bd.add_box_g((0.0, 0.50, z_front - 0.01), (1.84, 0.24, 0.16), "mat_veh_dark_trim", bevel=0.038, bevel_segs=2)
    bd.add_box_g((0.0, 0.36, z_front + 0.03), (0.92, 0.12, 0.18), "mat_veh_chrome_trim", bevel=0.016, rot_g_deg=(24.0, 0.0, 0.0))
    bd.add_box_g((0.0, 0.44, z_rear + 0.04), (1.84, 0.18, 0.18), "mat_veh_chrome_trim", bevel=0.032, bevel_segs=2)
    bd.add_box_g((0.0, 0.53, z_rear + 0.06), (1.20, 0.03, 0.14), "mat_veh_dark_trim")
    bd.add_box_g((0.0, 0.38, 0.0), (1.28, 0.12, 4.75), "mat_veh_dark_trim")
    for side in (-1, 1):
        bd.add_box_g((side * 0.66, 0.88, z_front + 0.09), (0.35, 0.155, 0.13), "mat_veh_headlight", bevel=0.024, bevel_segs=2, rot_g_deg=(0.0, side * -16.0, 0.0), uv_rect=AUTO_UV["HEADLIGHT"], mirror_u=(side < 0))
        bd.add_box_g((side * 0.84, 0.84, z_rear - 0.03), (0.14, 0.35, 0.12), "mat_veh_taillight", bevel=0.022, bevel_segs=2, uv_rect=AUTO_UV["TAILLIGHT"], mirror_u=(side > 0))
    bd.add_box_g((0.0, 0.52, z_front - 0.104), (0.47, 0.11, 0.018), "mat_veh_plate_white", uv_rect=AUTO_UV["PLATE_WHITE_LONG"])
    bd.add_box_g((0.0, 0.44, z_rear + 0.144), (0.33, 0.165, 0.018), "mat_veh_plate_white", uv_rect=AUTO_UV["PLATE_WHITE_SQ"])
    bd.add_under_chassis_ao_quad(half_w=0.68, z0=-2.16, z1=2.16, y=0.016)

    body_obj = bd.finalize_object(location_g=(0.0, 0.0, 0.0), weld_dist=0.0015, smooth_angle_deg=42.0, bake_ao=True, ao_height_m=0.80, ao_min=0.80)
    return [body_obj, w_fl, w_fr, w_rl, w_rr]


# ---------------------------------------------------------------------------
# Smooth LOD0 Cab-Over Truck Cabin Helper (with 3D Cab Interior & 12-Seg Arches!)
# ---------------------------------------------------------------------------

def add_cab_over_cabin(
    bd: MeshBuilder, z_front: float, z_back: float, half_w: float,
    y_bot: float, y_roof: float, z_axle_front: float = None, r_wheel_front: float = 0.43,
    has_spoiler: bool = True, spoiler_top_y: float = 3.05, has_visor: bool = False,
    has_exhaust_stacks: bool = False,
):
    cab_l = z_back - z_front
    z_mid = 0.5 * (z_front + z_back)
    y_belt = y_bot + (y_roof - y_bot) * 0.48
    xs_u = (-1.0, -0.86, -0.66, -0.38, 0.0, 0.38, 0.66, 0.86, 1.0)

    cab_front_prof = [
        (y_bot, 0.04, 0.09, 0.96),
        (y_bot + 0.36, 0.00, 0.11, 1.00),
        (y_belt, 0.03, 0.11, 1.00),
        (y_roof - 0.14, 0.24, 0.10, 0.95),
        (y_roof, 0.38, 0.07, 0.89),
    ]
    front_grid = [[(u * half_w * ws, yp, z_front + dz + bow * (u * u)) for u in xs_u] for yp, dz, bow, ws in cab_front_prof]
    bd.add_loft_grid(front_grid, "mat_veh_paint", flip=False, uv_rect=AUTO_UV["BODY_CLEAN"])

    roof_grid = [
        front_grid[-1],
        [(u * half_w * 0.91, y_roof + 0.035 * (1.0 - u * u), z_mid + 0.12) for u in xs_u],
        [(u * half_w * 0.92, y_roof, z_back) for u in xs_u],
    ]
    bd.add_loft_grid(roof_grid, "mat_veh_paint", flip=False, uv_rect=AUTO_UV["BODY_CLEAN"])

    rear_grid = [
        [(u * half_w * 0.92, y_roof, z_back) for u in xs_u],
        [(u * half_w * 0.99, y_belt, z_back) for u in xs_u],
        [(u * half_w * 0.96, y_bot, z_back) for u in xs_u],
    ]
    bd.add_loft_grid(rear_grid, "mat_veh_paint", flip=False, uv_rect=AUTO_UV["BODY_CLEAN"])

    for side in (-1, 1):
        si = 0 if side < 0 else -1
        side_grid = []
        for row_idx in range(len(front_grid)):
            p_f = front_grid[row_idx][si]
            ws = cab_front_prof[row_idx][3]
            side_grid.append([p_f, (side * half_w * (ws + 0.01), p_f[1], z_mid), (side * half_w * (0.92 if row_idx == len(front_grid) - 1 else ws), p_f[1], z_back)])
        bd.add_loft_grid(side_grid, "mat_veh_paint", flip=(side < 0), uv_rect=AUTO_UV["BODY_PAINT"], swap_uv=True)

    ws_grid = []
    for t in (0.0, 0.33, 0.67, 1.0):
        yp = (y_belt + 0.07) + (y_roof - 0.17 - (y_belt + 0.07)) * t
        zp = z_front + 0.03 + 0.20 * t
        hw_g = half_w * (0.87 - 0.04 * t)
        ws_grid.append([(u * hw_g, yp, zp + 0.095 * (u * u) - 0.018) for u in (-1.0, -0.66, -0.33, 0.0, 0.33, 0.66, 1.0)])
    bd.add_loft_grid(ws_grid, "mat_veh_glass", flip=False)

    # 3D Cab Interior (dashboard, steering wheel & driver/co-driver seats visible behind windshield!)
    bd.add_cabin_interior_silhouette(
        half_w=half_w * 0.80, y_floor=y_belt - 0.30, z_dash=z_front + 0.44,
        seat_rows=[([-half_w * 0.44, 0.0, +half_w * 0.44], z_back - 0.48, half_w * 0.42, (y_roof - y_belt) * 0.56)],
        steer_x=-half_w * 0.44,
    )

    for side in (-1, 1):
        bd.add_box_g((side * (half_w * 0.985), y_belt + (y_roof - y_belt) * 0.44, z_front + cab_l * 0.46), (0.03, (y_roof - y_belt) * 0.62, cab_l * 0.54), "mat_veh_glass", rot_g_deg=(0.0, 0.0, side * 4.5))
        bd.add_box_g((side * (half_w + 0.01), y_belt - 0.14, z_back - 0.28), (0.035, 0.045, 0.16), "mat_veh_dark_trim")
        bd.add_box_g((side * (half_w * 0.97), y_bot + 0.12, z_front + cab_l * 0.46), (0.06, 0.14, 0.42), "mat_veh_dark_trim")
        bd.add_tube_path_g([
            (side * half_w * 0.96, y_roof - 0.16, z_front + 0.32),
            (side * (half_w + 0.12), y_roof - 0.14, z_front + 0.20),
            (side * (half_w + 0.12), y_belt + 0.10, z_front + 0.20),
            (side * half_w * 0.98, y_belt + 0.06, z_front + 0.30),
        ], 0.013, 6, "mat_veh_dark_trim")
        bd.add_box_g((side * (half_w + 0.13), y_belt + 0.42, z_front + 0.20), (0.072, 0.35, 0.135), "mat_veh_dark_trim", bevel=0.016)

    # Heavy commercial bumper + UV-mapped Truck Louvered Grille + Headlights + 12-Seg Front Wheel Arches
    bd.add_box_g((0.0, y_bot + 0.18, z_front - 0.02), (half_w * 1.98, 0.34, 0.22), "mat_veh_dark_trim", bevel=0.038, bevel_segs=2)
    bd.add_box_g((0.0, y_bot + 0.56, z_front - 0.02), (half_w * 1.48, 0.34, 0.065), "mat_veh_grille_atlas", bevel=0.014, uv_rect=AUTO_UV["GRILLE_TRUCK"])
    for side in (-1, 1):
        bd.add_box_g((side * half_w * 0.78, y_bot + 0.22, z_front - 0.098), (0.31, 0.145, 0.08), "mat_veh_headlight", bevel=0.016, uv_rect=AUTO_UV["HEADLIGHT"], mirror_u=(side < 0))
        bd.add_box_g((side * half_w * 0.76, y_bot + 0.08, z_front - 0.118), (0.16, 0.07, 0.05), "mat_veh_headlight", uv_rect=AUTO_UV["HEADLIGHT"], mirror_u=(side < 0))
        bd.add_cylinder_g((side * 0.25, y_belt + 0.08, z_front + 0.01), (side * 0.25 + 0.38, y_belt + 0.36, z_front + 0.08), 0.010, 0.008, 4, "mat_veh_dark_trim")
        if z_axle_front is not None:
            ra = r_wheel_front + 0.076
            arch_in, arch_out = [], []
            for k in range(13):
                th = math.pi - (math.pi * k / 12.0)
                zp = z_axle_front + ra * math.cos(th)
                yp = max(r_wheel_front * 0.62, r_wheel_front + ra * math.sin(th))
                arch_in.append((side * (half_w * 0.74), yp, zp))
                arch_out.append((side * (half_w + 0.046), yp, zp))
            bd.add_loft_grid([arch_in, arch_out], "mat_veh_dark_trim", flip=(side < 0))
            arch_lip = [(side * (half_w + 0.046), p[1] - 0.055, p[2]) for p in arch_out]
            bd.add_loft_grid([arch_out, arch_lip], "mat_veh_dark_trim", flip=(side < 0))

    if has_visor:
        bd.add_box_g((0.0, y_roof - 0.08, z_front + 0.14), (half_w * 1.88, 0.12, 0.24), "mat_veh_dark_trim", bevel=0.018, rot_g_deg=(18.0, 0.0, 0.0))

    if has_spoiler and spoiler_top_y > y_roof + 0.12:
        sp_grid = [
            [(u * half_w * 0.86, y_roof - 0.015, z_front + 0.42 + 0.08 * u * u) for u in (-1.0, -0.66, -0.33, 0.0, 0.33, 0.66, 1.0)],
            [(u * half_w * 0.89, 0.5 * (y_roof + spoiler_top_y) + 0.03, z_mid + 0.16) for u in (-1.0, -0.66, -0.33, 0.0, 0.33, 0.66, 1.0)],
            [(u * half_w * 0.90, spoiler_top_y, z_back - 0.04) for u in (-1.0, -0.66, -0.33, 0.0, 0.33, 0.66, 1.0)],
        ]
        bd.add_loft_grid(sp_grid, "mat_veh_paint", flip=False, uv_rect=AUTO_UV["BODY_CLEAN"])
        for side_idx, side in ((0, -1), (-1, 1)):
            p0, p1, p2 = sp_grid[0][side_idx], sp_grid[1][side_idx], sp_grid[2][side_idx]
            b1, b2 = (p1[0], y_roof - 0.015, p1[2]), (p2[0], y_roof - 0.015, p2[2])
            bd.add_tri_g(p0, p1, b1, "mat_veh_paint", flip=(side > 0), uv_rect=AUTO_UV["BODY_CLEAN"])
            bd.add_quad_g(p1, p2, b2, b1, "mat_veh_paint", flip=(side > 0), uv_rect=AUTO_UV["BODY_CLEAN"])
        bd.add_quad_g(sp_grid[2][0], sp_grid[2][-1], (sp_grid[2][-1][0], y_roof - 0.015, z_back - 0.04), (sp_grid[2][0][0], y_roof - 0.015, z_back - 0.04), "mat_veh_dark_trim", flip=True)

    if has_exhaust_stacks:
        for side in (-1, 1):
            bd.add_cylinder_g((side * (half_w * 0.82), y_bot + 0.30, z_back + 0.10), (side * (half_w * 0.82), spoiler_top_y - 0.12, z_back + 0.10), 0.056, 0.052, 10, "mat_veh_chrome_trim")

    bd.add_box_g((0.0, y_bot + 0.14, z_front - 0.138), (0.47, 0.11, 0.018), "mat_veh_plate_yellow", uv_rect=AUTO_UV["PLATE_YELLOW_LONG"])


# ---------------------------------------------------------------------------
# 4. traffic_vn_box_truck.glb (Smooth LOD0 4,600 - 6,600 tris)
# ---------------------------------------------------------------------------

def build_traffic_box_truck():
    clear_scene()
    r_w = 0.43
    zf, zr = -2.28, +1.55

    w_fl = build_wheel_object("Wheel_FL", (-0.92, r_w, zf), r_w, 0.24, -1, segs=24, is_truck_steel=True)
    w_fr = build_wheel_object("Wheel_FR", (+0.92, r_w, zf), r_w, 0.24, +1, segs=24, is_truck_steel=True)
    w_rl = build_wheel_object("Wheel_RL", (-0.82, r_w, zr), r_w, 0.48, -1, segs=24, is_dual=True, is_truck_steel=True)
    w_rr = build_wheel_object("Wheel_RR", (+0.82, r_w, zr), r_w, 0.48, +1, segs=24, is_dual=True, is_truck_steel=True)

    bd = MeshBuilder("Body")
    add_cab_over_cabin(bd, -3.42, -1.52, 1.02, 0.56, 2.42, z_axle_front=zf, r_wheel_front=r_w, has_spoiler=True, spoiler_top_y=3.06)

    for sx in (-0.42, 0.42):
        bd.add_box_g((sx, 0.72, 0.15), (0.12, 0.20, 6.20), "mat_veh_dark_trim")
    bd.add_cylinder_g((0.74, 0.62, -0.85), (0.74, 0.62, +0.25), 0.22, 0.22, 12, "mat_veh_dark_trim")
    bd.add_box_g((-0.76, 0.66, -0.65), (0.34, 0.32, 0.68), "mat_veh_dark_trim", bevel=0.02)
    for side in (-1, 1):
        for gy in (0.48, 0.66):
            bd.add_box_g((side * 1.04, gy, -0.35), (0.045, 0.06, 2.25), "mat_veh_chrome_trim")
        bd.add_box_g((side * 0.86, 0.96, zr), (0.56, 0.06, 1.15), "mat_veh_dark_trim")
        bd.add_box_g((side * 0.86, 0.44, zr + 0.58), (0.52, 0.56, 0.03), "mat_veh_dark_trim")
    bd.add_cylinder_g((0.0, 0.44, 2.55), (0.0, 0.64, 2.55), 0.40, 0.40, 14, "mat_veh_rubber", uv_rect=AUTO_UV["TIRE_TREAD"])
    bd.add_box_g((0.0, 0.56, 3.24), (2.10, 0.16, 0.14), "mat_veh_dark_trim", bevel=0.018)
    for side in (-1, 1):
        bd.add_box_g((side * 0.78, 0.60, 3.31), (0.36, 0.12, 0.06), "mat_veh_taillight", bevel=0.012, uv_rect=AUTO_UV["TAILLIGHT"], mirror_u=(side > 0))
    bd.add_box_g((0.0, 0.58, 3.325), (0.33, 0.165, 0.018), "mat_veh_plate_yellow", uv_rect=AUTO_UV["PLATE_YELLOW_SQ"])

    bx_z0, bx_z1, bx_y0, bx_y1, bx_hw = -1.38, +3.32, 0.98, 3.10, 1.12
    bd.add_box_g((0.0, 0.5 * (bx_y0 + bx_y1), 0.5 * (bx_z0 + bx_z1)), (bx_hw * 2.0, bx_y1 - bx_y0, bx_z1 - bx_z0), "mat_veh_cargo_paint", bevel=0.038, bevel_segs=2, uv_rect=AUTO_UV["CARGO_CORRUGATED"])
    for side in (-1, 1):
        for k in range(12):
            rz = bx_z0 + 0.28 + k * ((bx_z1 - bx_z0 - 0.56) / 11.0)
            bd.add_box_g((side * (bx_hw + 0.015), 0.5 * (bx_y0 + bx_y1), rz), (0.030, bx_y1 - bx_y0 - 0.22, 0.065), "mat_veh_cargo_paint", uv_rect=AUTO_UV["CARGO_CORRUGATED"])
        bd.add_box_g((side * (bx_hw + 0.01), bx_y1 - 0.04, 0.5 * (bx_z0 + bx_z1)), (0.045, 0.09, bx_z1 - bx_z0 + 0.04), "mat_veh_chrome_trim")
        bd.add_box_g((side * (bx_hw + 0.01), bx_y0 + 0.04, 0.5 * (bx_z0 + bx_z1)), (0.045, 0.09, bx_z1 - bx_z0 + 0.04), "mat_veh_chrome_trim")
        for cz in (bx_z0, bx_z1):
            bd.add_box_g((side * bx_hw, 0.5 * (bx_y0 + bx_y1), cz), (0.075, bx_y1 - bx_y0 + 0.02, 0.075), "mat_veh_chrome_trim")
    for lx in (-0.42, -0.14, 0.14, 0.42):
        bd.add_cylinder_g((lx, bx_y0 + 0.10, bx_z1 + 0.025), (lx, bx_y1 - 0.10, bx_z1 + 0.025), 0.014, 0.014, 6, "mat_veh_chrome_trim")
    for side in (-1, 1):
        bd.add_box_g((side * 0.96, bx_y1 - 0.10, bx_z1 + 0.015), (0.14, 0.06, 0.04), "mat_veh_taillight", uv_rect=AUTO_UV["TAILLIGHT"])

    bd.add_under_chassis_ao_quad(half_w=0.92, z0=-3.00, z1=2.92, y=0.018)
    body_obj = bd.finalize_object(location_g=(0.0, 0.0, 0.0), weld_dist=0.0015, smooth_angle_deg=40.0, bake_ao=True, ao_height_m=1.10, ao_min=0.80)
    return [body_obj, w_fl, w_fr, w_rl, w_rr]


# ---------------------------------------------------------------------------
# 5. traffic_vn_flatbed_truck.glb (Smooth LOD0 4,600 - 6,600 tris)
# ---------------------------------------------------------------------------

def build_traffic_flatbed_truck():
    clear_scene()
    r_w = 0.48
    zf, zr = -2.85, +1.95

    w_fl = build_wheel_object("Wheel_FL", (-0.98, r_w, zf), r_w, 0.27, -1, segs=24, is_truck_steel=True)
    w_fr = build_wheel_object("Wheel_FR", (+0.98, r_w, zf), r_w, 0.27, +1, segs=24, is_truck_steel=True)
    w_rl = build_wheel_object("Wheel_RL", (-0.88, r_w, zr), r_w, 0.54, -1, segs=24, is_dual=True, is_truck_steel=True)
    w_rr = build_wheel_object("Wheel_RR", (+0.88, r_w, zr), r_w, 0.54, +1, segs=24, is_dual=True, is_truck_steel=True)

    bd = MeshBuilder("Body")
    add_cab_over_cabin(bd, -4.12, -2.08, 1.08, 0.64, 2.66, z_axle_front=zf, r_wheel_front=r_w, has_spoiler=False, has_visor=True)
    bd.add_cylinder_g((-0.90, 1.30, -2.00), (-0.90, 2.74, -2.00), 0.065, 0.055, 10, "mat_veh_dark_trim")

    for sx in (-0.46, 0.46):
        bd.add_box_g((sx, 0.84, 0.15), (0.14, 0.24, 7.60), "mat_veh_dark_trim")
    for kz in range(8):
        bd.add_box_g((0.0, 1.04, -1.75 + kz * (5.65 / 7.0)), (2.28, 0.11, 0.09), "mat_veh_dark_trim")
    bd.add_box_g((0.82, 0.72, -0.60), (0.44, 0.42, 1.15), "mat_veh_chrome_trim", bevel=0.045, bevel_segs=2)
    bd.add_box_g((-0.82, 0.76, -0.80), (0.40, 0.36, 0.75), "mat_veh_dark_trim", bevel=0.02)
    bd.add_cylinder_g((-0.82, 0.64, +0.05), (-0.82, 0.64, +0.72), 0.14, 0.14, 12, "mat_veh_dark_trim")
    for side in (-1, 1):
        for gy in (0.52, 0.72):
            bd.add_box_g((side * 1.12, gy, -0.45), (0.048, 0.065, 3.10), "mat_veh_chrome_trim")
        bd.add_box_g((side * 0.92, 1.04, zr), (0.62, 0.06, 1.25), "mat_veh_dark_trim")
        bd.add_box_g((side * 0.92, 0.48, zr + 0.64), (0.56, 0.62, 0.03), "mat_veh_dark_trim")
    bd.add_box_g((0.0, 0.60, 4.06), (2.28, 0.18, 0.16), "mat_veh_dark_trim", bevel=0.02)
    for side in (-1, 1):
        bd.add_box_g((side * 0.86, 0.64, 4.14), (0.40, 0.13, 0.06), "mat_veh_taillight", bevel=0.014, uv_rect=AUTO_UV["TAILLIGHT"], mirror_u=(side > 0))
    bd.add_box_g((0.0, 0.62, 4.155), (0.33, 0.165, 0.018), "mat_veh_plate_yellow", uv_rect=AUTO_UV["PLATE_YELLOW_SQ"])

    dz0, dz1, dy_deck, d_hw, wall_h = -1.90, +4.14, 1.14, 1.18, 0.72
    bd.add_box_g((0.0, dy_deck, 0.5 * (dz0 + dz1)), (d_hw * 2.0, 0.12, dz1 - dz0), "mat_veh_dark_trim")
    bd.add_box_g((0.0, 2.02, dz0 + 0.06), (d_hw * 1.98, 1.65, 0.10), "mat_veh_cargo_paint", uv_rect=AUTO_UV["FLATBED_SIDE"])
    for hx in (-1.06, -0.52, 0.0, 0.52, 1.06):
        bd.add_box_g((hx, 2.08, dz0 + 0.02), (0.06, 1.74, 0.08), "mat_veh_dark_trim")
    for side in (-1, 1):
        bd.add_box_g((side * (d_hw - 0.04), dy_deck + 0.06 + wall_h * 0.5, 0.5 * (dz0 + dz1)), (0.08, wall_h, dz1 - dz0), "mat_veh_cargo_paint", bevel=0.015, uv_rect=AUTO_UV["FLATBED_SIDE"])
        for pz in (dz0 + 0.08, dz0 + 1.55, dz0 + 3.02, dz0 + 4.50, dz1 - 0.08):
            bd.add_box_g((side * (d_hw + 0.01), dy_deck + 0.08 + wall_h * 0.5, pz), (0.065, wall_h + 0.08, 0.08), "mat_veh_dark_trim")
    bd.add_box_g((0.0, dy_deck + 0.06 + wall_h * 0.5, dz1 - 0.04), (d_hw * 2.0 - 0.04, wall_h, 0.08), "mat_veh_cargo_paint", bevel=0.015, uv_rect=AUTO_UV["FLATBED_SIDE"])

    # Smooth sculpted tied-down waterproof cargo tarp + 4 heavy tension straps!
    tarp_z = [-1.62, -0.95, -0.20, +0.60, +1.45, +2.30, +3.05, +3.72]
    tarp_grid = []
    for iz, cz in enumerate(tarp_z):
        bulge = 0.045 * math.sin(iz * 1.1)
        y_top_c = 2.98 + bulge + (0.07 if 2 <= iz <= 5 else 0.0)
        hw_t = 1.06 - (0.06 if iz in (0, len(tarp_z) - 1) else 0.0)
        tarp_grid.append([
            (-hw_t, dy_deck + 0.10, cz), (-hw_t - 0.02, 2.05, cz), (-hw_t * 0.90, y_top_c - 0.16, cz),
            (-hw_t * 0.50, y_top_c + 0.03, cz), (0.0, y_top_c + 0.11, cz), (+hw_t * 0.50, y_top_c + 0.03, cz),
            (+hw_t * 0.90, y_top_c - 0.16, cz), (+hw_t + 0.02, 2.05, cz), (+hw_t, dy_deck + 0.10, cz),
        ])
    bd.add_loft_grid(tarp_grid, "mat_veh_tarp_trim", flip=False, uv_rect=AUTO_UV["CARGO_TARP"])
    bd.add_poly_g(tarp_grid[0], "mat_veh_tarp_trim", flip=True, uv_rect=AUTO_UV["CARGO_TARP"])
    bd.add_poly_g(tarp_grid[-1], "mat_veh_tarp_trim", flip=False, uv_rect=AUTO_UV["CARGO_TARP"])
    for sz in (-0.90, +0.25, +1.45, +2.75):
        bd.add_tube_path_g([(-1.14, dy_deck + 0.60, sz), (-1.08, 2.86, sz), (0.0, 3.13, sz), (1.08, 2.86, sz), (1.14, dy_deck + 0.60, sz)], 0.022, 6, "mat_veh_dark_trim")

    bd.add_under_chassis_ao_quad(half_w=0.98, z0=-3.62, z1=3.64, y=0.018)
    body_obj = bd.finalize_object(location_g=(0.0, 0.0, 0.0), weld_dist=0.0015, smooth_angle_deg=42.0, bake_ao=True, ao_height_m=1.15, ao_min=0.80)
    return [body_obj, w_fl, w_fr, w_rl, w_rr]


# ---------------------------------------------------------------------------
# 6. traffic_vn_container_tractor.glb (Smooth LOD0 5,200 - 7,000 tris)
# ---------------------------------------------------------------------------

def build_traffic_container_tractor():
    clear_scene()
    r_w = 0.50
    z_fl, z_rl1, z_rl2, z_tl1, z_tl2 = -5.65, -2.85, -1.50, +4.35, +5.70

    # 10 exact-pivot wheels (20-seg front steer + 14-seg dual rears -> super round silhouettes inside 7k tri cap!)
    wheels = [
        build_wheel_object("Wheel_FL", (-1.04, r_w, z_fl), r_w, 0.29, -1, segs=20, is_truck_steel=True),
        build_wheel_object("Wheel_FR", (+1.04, r_w, z_fl), r_w, 0.29, +1, segs=20, is_truck_steel=True),
        build_wheel_object("Wheel_RL", (-0.94, r_w, z_rl1), r_w, 0.58, -1, segs=14, is_dual=True, is_truck_steel=True),
        build_wheel_object("Wheel_RR", (+0.94, r_w, z_rl1), r_w, 0.58, +1, segs=14, is_dual=True, is_truck_steel=True),
        build_wheel_object("Wheel_RL2", (-0.94, r_w, z_rl2), r_w, 0.58, -1, segs=14, is_dual=True, is_truck_steel=True),
        build_wheel_object("Wheel_RR2", (+0.94, r_w, z_rl2), r_w, 0.58, +1, segs=14, is_dual=True, is_truck_steel=True),
        build_wheel_object("Wheel_TL", (-0.94, r_w, z_tl1), r_w, 0.58, -1, segs=14, is_dual=True, is_truck_steel=True),
        build_wheel_object("Wheel_TR", (+0.94, r_w, z_tl1), r_w, 0.58, +1, segs=14, is_dual=True, is_truck_steel=True),
        build_wheel_object("Wheel_TL2", (-0.94, r_w, z_tl2), r_w, 0.58, -1, segs=14, is_dual=True, is_truck_steel=True),
        build_wheel_object("Wheel_TR2", (+0.94, r_w, z_tl2), r_w, 0.58, +1, segs=14, is_dual=True, is_truck_steel=True),
    ]

    bd = MeshBuilder("Body")
    add_cab_over_cabin(bd, -7.02, -4.42, 1.18, 0.68, 3.18, z_axle_front=z_fl, r_wheel_front=r_w, has_spoiler=True, spoiler_top_y=3.92, has_visor=True, has_exhaust_stacks=True)

    for sx in (-0.48, 0.48):
        bd.add_box_g((sx, 0.90, -3.70), (0.15, 0.28, 6.20), "mat_veh_dark_trim")
    for side in (-1, 1):
        bd.add_cylinder_g((side * 0.94, 0.78, -4.25), (side * 0.94, 0.78, -3.38), 0.28, 0.28, 12, "mat_veh_chrome_trim")
        bd.add_box_g((side * 0.96, 1.12, -2.18), (0.64, 0.08, 2.52), "mat_veh_dark_trim")
    bd.add_cylinder_g((0.0, 1.08, -2.18), (0.0, 1.24, -2.18), 0.48, 0.48, 12, "mat_veh_dark_trim")
    bd.add_box_g((0.0, 1.06, -3.72), (1.30, 0.06, 1.15), "mat_veh_chrome_trim")

    for sx in (-0.54, 0.54):
        bd.add_box_g((sx, 1.14, 1.48), (0.14, 0.30, 11.00), "mat_veh_dark_trim")
    for bz in (-4.00, 1.50, 6.96):
        bd.add_box_g((0.0, 1.24, bz), (2.46, 0.18, 0.24), "mat_veh_dark_trim")
    for side in (-1, 1):
        bd.add_box_g((side * 0.78, 0.68, -0.25), (0.14, 0.88, 0.14), "mat_veh_dark_trim")
        bd.add_box_g((side * 0.78, 0.25, -0.25), (0.24, 0.05, 0.26), "mat_veh_dark_trim")
        for gy in (0.58, 0.80):
            bd.add_box_g((side * 1.16, gy, 1.85), (0.05, 0.07, 3.60), "mat_veh_chrome_trim")
        bd.add_box_g((side * 0.94, 0.52, z_tl2 + 0.62), (0.58, 0.64, 0.03), "mat_veh_dark_trim")
    bd.add_cylinder_g((-0.78, 0.55, -0.25), (+0.78, 0.55, -0.25), 0.035, 0.035, 6, "mat_veh_dark_trim")
    bd.add_box_g((0.0, 0.64, 6.98), (2.38, 0.18, 0.16), "mat_veh_dark_trim")
    for side in (-1, 1):
        bd.add_box_g((side * 0.90, 0.68, 7.06), (0.42, 0.13, 0.06), "mat_veh_taillight", uv_rect=AUTO_UV["TAILLIGHT"], mirror_u=(side > 0))
    bd.add_box_g((0.0, 0.66, 7.068), (0.33, 0.165, 0.018), "mat_veh_plate_yellow", uv_rect=AUTO_UV["PLATE_YELLOW_SQ"])

    cz0, cz1, cy0, cy1, c_hw = -4.08, +7.02, 1.34, 3.94, 1.22
    bd.add_box_g((0.0, 0.5 * (cy0 + cy1), 0.5 * (cz0 + cz1)), (c_hw * 2.0, cy1 - cy0, cz1 - cz0), "mat_veh_container_trim", bevel=0.025, uv_rect=AUTO_UV["ISO_CONTAINER"])
    for side in (-1, 1):
        for k in range(14):
            rz = cz0 + 0.44 + k * ((cz1 - cz0 - 0.88) / 13.0)
            bd.add_box_g((side * (c_hw + 0.022), 0.5 * (cy0 + cy1), rz), (0.044, cy1 - cy0 - 0.24, 0.16), "mat_veh_container_trim", uv_rect=AUTO_UV["ISO_CONTAINER"])
    for sx in (-1, 1):
        for sy in (cy0 + 0.08, cy1 - 0.08):
            for sz in (cz0 + 0.08, cz1 - 0.08):
                bd.add_box_g((sx * (c_hw - 0.02), sy, sz), (0.16, 0.16, 0.16), "mat_veh_dark_trim")
    for lx in (-0.54, -0.18, 0.18, 0.54):
        bd.add_cylinder_g((lx, cy0 + 0.12, cz1 + 0.032), (lx, cy1 - 0.12, cz1 + 0.032), 0.018, 0.018, 5, "mat_veh_chrome_trim")

    bd.add_under_chassis_ao_quad(half_w=1.02, z0=-6.20, z1=6.20, y=0.018)
    body_obj = bd.finalize_object(location_g=(0.0, 0.0, 0.0), weld_dist=0.0015, smooth_angle_deg=40.0, bake_ao=True, ao_height_m=1.25, ao_min=0.80)
    return [body_obj] + wheels


# ---------------------------------------------------------------------------
# 7. traffic_vn_coach_45.glb (Smooth Curved LOD0 5,200 - 7,000 tris)
# ---------------------------------------------------------------------------

def build_traffic_coach_45():
    clear_scene()
    r_w = 0.50
    zf, zr = -3.25, +2.75

    w_fl = build_wheel_object("Wheel_FL", (-1.04, r_w, zf), r_w, 0.29, -1, segs=24, spokes=5)
    w_fr = build_wheel_object("Wheel_FR", (+1.04, r_w, zf), r_w, 0.29, +1, segs=24, spokes=5)
    w_rl = build_wheel_object("Wheel_RL", (-0.96, r_w, zr), r_w, 0.56, -1, segs=20, is_dual=True, is_truck_steel=True)
    w_rr = build_wheel_object("Wheel_RR", (+0.96, r_w, zr), r_w, 0.56, +1, segs=20, is_dual=True, is_truck_steel=True)

    bd = MeshBuilder("Body")
    hw_body, y_bot, y_belt, y_win_top, y_roof, z_front, z_rear = 1.245, 0.34, 1.64, 2.94, 3.24, -5.90, +5.90

    def coach_x(y: float, z: float) -> float:
        if z < -5.15:
            t = max(0.0, min(1.0, (-5.15 - z) / (-5.15 - z_front)))
            plan = 1.0 - 0.08 * (t * t)
        elif z > 5.20:
            t = max(0.0, min(1.0, (z - 5.20) / (z_rear - 5.20)))
            plan = 1.0 - 0.06 * (t * t)
        else:
            plan = 1.0
        if y < 0.65:
            vert = 1.0 - 0.03 * ((0.65 - y) / 0.31)
        elif y > y_belt:
            vert = 1.0 - 0.045 * ((y - y_belt) / (y_roof - y_belt)) ** 1.4
        else:
            vert = 1.0
        return hw_body * plan * vert

    arches = [(zf, r_w, r_w + 0.098), (zr, r_w, r_w + 0.098)]
    for side in (-1, 1):
        bd.add_wheel_arch_band_side(
            side=side, x_outer_fn=coach_x, y_bot=y_bot, y_top=y_belt,
            z_stations=[z_front + 0.24, z_rear - 0.20], wheel_arches=arches,
            mat_body="mat_veh_paint", mat_liner="mat_veh_dark_trim", mat_flare="mat_veh_paint",
            liner_depth=0.44, flare_proud=0.028, flare_thick=0.060, arch_segs=14,
            uv_rect=AUTO_UV["BODY_PAINT"],
        )

    xs_u = (-1.0, -0.86, -0.66, -0.38, 0.0, 0.38, 0.66, 0.86, 1.0)
    fl_grid = [[(u * coach_x(yp, z_front + dz), yp, z_front + dz + bow * (u * u)) for u in xs_u] for yp, dz, bow in ((y_bot, 0.04, 0.18), (0.66, 0.00, 0.20), (1.08, 0.00, 0.20), (1.44, 0.03, 0.19))]
    bd.add_loft_grid(fl_grid, "mat_veh_paint", flip=False, uv_rect=AUTO_UV["BODY_CLEAN"])

    ws_grid = []
    for t in (0.0, 0.25, 0.50, 0.75, 1.0):
        yp = 1.43 + 1.51 * t
        zp = z_front + 0.03 + 0.34 * (t ** 1.35)
        hw_w = coach_x(yp, zp) * 0.96
        ws_grid.append([(u * hw_w, yp, zp + 0.18 * (u * u)) for u in xs_u])
    bd.add_loft_grid(ws_grid, "mat_veh_glass", flip=False)

    brow_grid = [[(u * coach_x(yp, z_front + dz), yp + cr * (1.0 - u * u), z_front + dz + bow * (u * u)) for u in xs_u] for yp, dz, bow, cr in ((2.93, 0.37, 0.18, 0.02), (3.14, 0.56, 0.15, 0.04), (y_roof, 0.92, 0.10, 0.055))]
    bd.add_loft_grid(brow_grid, "mat_veh_paint", flip=False, uv_rect=AUTO_UV["BODY_CLEAN"])

    roof_grid = []
    for rz in (-4.98, -2.50, 0.0, 2.50, 5.42, 5.74):
        drop = 0.10 if rz > 5.60 else 0.0
        hw = coach_x(y_roof - drop, rz)
        cr = 0.055 if rz < 5.60 else 0.03
        bow = -0.10 if rz > 5.60 else 0.0
        roof_grid.append([(u * hw, (y_roof - drop) + cr * (1.0 - u * u), rz + bow * (u * u)) for u in xs_u])
    bd.add_loft_grid(roof_grid, "mat_veh_paint", flip=False, uv_rect=AUTO_UV["BODY_CLEAN"])

    rear_grid = [[(u * coach_x(yp, z_rear - dz), yp, z_rear - dz + bow * (u * u)) for u in xs_u] for yp, dz, bow in ((3.14, 0.16, -0.10), (2.38, 0.04, -0.12), (1.62, 0.00, -0.13), (0.90, 0.00, -0.13), (y_bot, 0.06, -0.12))]
    bd.add_loft_grid(rear_grid, "mat_veh_paint", flip=False, uv_rect=AUTO_UV["BODY_CLEAN"])
    bd.add_box_g((0.0, 2.74, z_rear - 0.02), (1.92, 0.54, 0.06), "mat_veh_glass")
    bd.add_box_g((0.0, 1.05, z_rear - 0.015), (1.68, 0.56, 0.05), "mat_veh_grille_atlas", uv_rect=AUTO_UV["GRILLE_COACH"])

    # 3D Coach Cabin Interior Silhouette (driver cockpit + 5 rows of 2+2 reclining seats visible behind panoramic windows!)
    coach_rows = [([-0.72, -0.26, +0.26, +0.72], -3.60 + k * 1.85, 0.36, 0.72) for k in range(5)]
    bd.add_cabin_interior_silhouette(half_w=1.04, y_floor=1.42, z_dash=-5.24, seat_rows=coach_rows, steer_x=-0.72, seat_bevel=0.0)

    for side in (-1, 1):
        sg_z = (-5.42, -3.20, 0.0, 3.20, 5.48)
        bd.add_loft_grid([[(side * (coach_x(y_belt, z) - 0.008), y_belt - 0.01, z) for z in sg_z], [(side * (coach_x(y_win_top, z) - 0.008), y_win_top + 0.01, z) for z in sg_z]], "mat_veh_glass", flip=(side > 0))
        bd.add_loft_grid([[(side * coach_x(y_win_top, z), y_win_top, z) for z in (-5.35, -2.50, 0.0, 2.50, 5.52)], [(side * coach_x(y_roof, z), y_roof, z) for z in (-5.00, -2.50, 0.0, 2.50, 5.42)]], "mat_veh_paint", flip=(side > 0), uv_rect=AUTO_UV["BODY_CLEAN"])
        ap_grid = [
            [(side * coach_x(1.44, z_front + 0.21), 1.44, z_front + 0.21), (side * coach_x(1.64, -5.40), 1.64, -5.40)],
            [(side * coach_x(2.20, z_front + 0.34), 2.20, z_front + 0.34), (side * coach_x(2.28, -5.38), 2.28, -5.38)],
            [(side * coach_x(2.94, z_front + 0.54), 2.94, z_front + 0.54), (side * coach_x(2.96, -5.32), 2.96, -5.32)],
        ]
        bd.add_loft_grid(ap_grid, "mat_veh_paint", flip=(side > 0), uv_rect=AUTO_UV["BODY_CLEAN"])
        bd.add_box_g((side * 1.18, 2.28, z_rear - 0.22), (0.09, 1.34, 0.44), "mat_veh_paint", uv_rect=AUTO_UV["BODY_CLEAN"])
        for mz in (-4.20, -2.40, -0.60, 1.20, 3.00, 4.65):
            bd.add_box_g((side * (coach_x(2.28, mz) - 0.002), 2.28, mz), (0.032, 1.28, 0.075), "mat_veh_dark_trim")
        bd.add_box_g((side * (hw_body + 0.008), y_belt - 0.02, 0.10), (0.025, 0.045, 10.60), "mat_veh_chrome_trim")
        for lz in (-1.65, -0.25, +1.15):
            bd.add_box_g((side * (hw_body + 0.006), 0.72, lz), (0.022, 0.035, 0.24), "mat_veh_chrome_trim")
        for sz_seam in (-2.35, -0.95, +0.45, +1.85):
            bd.add_box_g((side * (hw_body + 0.003), 1.00, sz_seam), (0.012, 1.18, 0.016), "mat_veh_dark_trim")
        bd.add_tube_path_g([(side * 1.16, 2.38, z_front + 0.34), (side * 1.29, 2.40, z_front - 0.04), (side * 1.30, 2.15, z_front - 0.10)], 0.022, 6, "mat_veh_dark_trim")
        bd.add_box_g((side * 1.31, 2.08, z_front - 0.10), (0.10, 0.36, 0.14), "mat_veh_paint", bevel=0.028, bevel_segs=2, uv_rect=AUTO_UV["BODY_CLEAN"])

    ac_grid = [[(u * ahw, ay + cr * (1.0 - u * u), az) for u in (-1.0, -0.66, -0.33, 0.0, 0.33, 0.66, 1.0)] for az, ay, ahw, cr in ((-2.35, 3.24, 0.68, 0.02), (-1.85, 3.50, 0.84, 0.048), (+1.35, 3.51, 0.84, 0.048), (+1.95, 3.24, 0.68, 0.02))]
    bd.add_loft_grid(ac_grid, "mat_veh_paint", flip=False, uv_rect=AUTO_UV["BODY_CLEAN"])
    for side in (-1, 1):
        bd.add_box_g((side * 0.83, 3.38, -0.25), (0.04, 0.16, 3.00), "mat_veh_dark_trim")
    for hz in (-3.65, +3.65):
        bd.add_box_g((0.0, 3.31, hz), (0.86, 0.07, 0.72), "mat_veh_paint", bevel=0.015, uv_rect=AUTO_UV["BODY_CLEAN"])

    bd.add_box_g((0.0, 0.42, 0.0), (2.10, 0.14, 11.20), "mat_veh_dark_trim")
    bd.add_box_g((0.0, 0.78, z_front - 0.015), (1.32, 0.25, 0.06), "mat_veh_grille_atlas", bevel=0.014, uv_rect=AUTO_UV["GRILLE_COACH"])
    bd.add_box_g((0.0, 1.18, z_front - 0.01), (1.88, 0.055, 0.045), "mat_veh_chrome_trim")
    for side in (-1, 1):
        bd.add_box_g((side * 0.90, 0.92, z_front + 0.08), (0.42, 0.18, 0.14), "mat_veh_headlight", bevel=0.026, bevel_segs=2, rot_g_deg=(0.0, side * -14.0, 0.0), uv_rect=AUTO_UV["HEADLIGHT"], mirror_u=(side < 0))
        bd.add_box_g((side * 0.88, 0.56, z_front + 0.06), (0.22, 0.10, 0.08), "mat_veh_headlight", rot_g_deg=(0.0, side * -12.0, 0.0), uv_rect=AUTO_UV["HEADLIGHT"], mirror_u=(side < 0))
        bd.add_box_g((side * 1.04, 1.24, z_rear - 0.05), (0.24, 0.76, 0.12), "mat_veh_taillight", bevel=0.026, bevel_segs=2, rot_g_deg=(0.0, side * 12.0, 0.0), uv_rect=AUTO_UV["TAILLIGHT"], mirror_u=(side > 0))
        bd.add_box_g((side * 0.95, 3.12, z_rear - 0.14), (0.18, 0.07, 0.05), "mat_veh_taillight", uv_rect=AUTO_UV["TAILLIGHT"], mirror_u=(side > 0))
        bd.add_cylinder_g((side * 0.48, 1.48, z_front + 0.04), (side * 0.05, 1.88, z_front + 0.10), 0.014, 0.010, 4, "mat_veh_dark_trim")
    bd.add_box_g((0.0, 0.58, z_front - 0.028), (0.47, 0.11, 0.018), "mat_veh_plate_yellow", uv_rect=AUTO_UV["PLATE_YELLOW_LONG"])
    bd.add_box_g((0.0, 0.62, z_rear + 0.022), (0.33, 0.165, 0.018), "mat_veh_plate_yellow", uv_rect=AUTO_UV["PLATE_YELLOW_SQ"])
    bd.add_under_chassis_ao_quad(half_w=1.03, z0=-5.20, z1=5.20, y=0.018)

    body_obj = bd.finalize_object(location_g=(0.0, 0.0, 0.0), weld_dist=0.0015, smooth_angle_deg=44.0, bake_ao=True, ao_height_m=1.10, ao_min=0.80)
    return [body_obj, w_fl, w_fr, w_rl, w_rr]


# ---------------------------------------------------------------------------
# Binary GLB Export (Strictly External Relative URIs — ZERO Embedded Images!)
# ---------------------------------------------------------------------------

def export_vehicle_glb(objs, out_path: str, required_nodes: list, min_tris: int, max_tris: int, use_external_atlas: bool = True) -> dict:
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objs:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]

    tmp_dir = tempfile.mkdtemp(prefix="bsvn_lod0_")
    try:
        tmp_gltf = os.path.join(tmp_dir, "veh.gltf")
        bpy.ops.export_scene.gltf(
            filepath=tmp_gltf,
            export_format="GLTF_SEPARATE",
            use_selection=True,
            export_yup=True,
            export_apply=True,
            export_texcoords=True,
            export_normals=True,
            export_tangents=False,
            export_vertex_color="ACTIVE",
            export_materials="EXPORT",
            export_image_format="AUTO" if use_external_atlas else "NONE",
            export_lights=False,
            export_cameras=False,
        )
        with open(tmp_gltf, "r", encoding="utf-8") as f:
            gltf = json.load(f)
        bin_path = os.path.join(tmp_dir, gltf["buffers"][0]["uri"])
        with open(bin_path, "rb") as f:
            bin_data = f.read()

        # Patch external relative image URIs cleanly (ZERO embedded base64/bufferView images!)
        if use_external_atlas:
            rel_prefix = os.path.relpath(TRAFFIC_DIR, os.path.dirname(out_path)).replace("\\", "/")
            if rel_prefix == ".":
                rel_prefix = ""
            else:
                rel_prefix = rel_prefix.rstrip("/") + "/"
            valid_files = {
                "vn_traffic_auto_atlas_albedo.jpg",
                "vn_traffic_auto_atlas_orm.png",
                "vn_traffic_auto_atlas_normal.png",
            }
            for im_ent in gltf.get("images", []):
                assert "bufferView" not in im_ent, f"Embedded image forbidden in {out_path}"
                raw_name = os.path.basename(im_ent.get("uri") or im_ent.get("name") or "")
                matched = None
                for vf in valid_files:
                    stem = os.path.splitext(vf)[0]
                    if raw_name == vf or raw_name.startswith(stem):
                        matched = vf
                        break
                assert matched is not None, f"Unexpected image reference '{raw_name}' in {out_path}"
                im_ent["uri"] = rel_prefix + matched
                im_ent.pop("mimeType", None)
        else:
            assert not gltf.get("images"), f"Unexpected images in untextured prop GLB: {out_path}"

        # Enforce exact Rev 6.4/6.6 PBR factors & normal scales
        for mat in gltf.get("materials", []):
            mat["doubleSided"] = False
            mname = mat.get("name", "")
            if mname in MAT_SPECS:
                spec = MAT_SPECS[mname]
                pbr = mat.setdefault("pbrMetallicRoughness", {})
                use_tex = use_external_atlas and spec.get("use_atlas", False)
                pbr["baseColorFactor"] = list(spec["color"] if use_tex else spec.get("untextured_color", spec["color"]))
                if not (use_tex and spec.get("use_orm", False)):
                    pbr["roughnessFactor"] = float(spec["roughness"])
                    pbr["metallicFactor"] = float(spec["metallic"])
                if spec.get("alpha_blend", False):
                    mat["alphaMode"] = "BLEND"
                else:
                    mat.pop("alphaMode", None)
                if "normalTexture" in mat:
                    mat["normalTexture"]["scale"] = float(spec.get("normal_scale", 0.12))
                if spec.get("emissive") is not None:
                    if use_tex and spec.get("emissive_use_atlas", False) and "baseColorTexture" in pbr:
                        mat["emissiveTexture"] = {"index": pbr["baseColorTexture"]["index"]}
                        mat["emissiveFactor"] = list(spec["emissive"])
                    else:
                        mat.pop("emissiveTexture", None)
                        mat["emissiveFactor"] = list(spec.get("untextured_emissive", spec["emissive"]))
                if "specular" in spec:
                    exts = mat.setdefault("extensions", {})
                    exts["KHR_materials_specular"] = {"specularFactor": float(spec["specular"])}
                    eu = gltf.setdefault("extensionsUsed", [])
                    if "KHR_materials_specular" not in eu:
                        eu.append("KHR_materials_specular")

        del gltf["buffers"][0]["uri"]
        gltf["buffers"][0]["byteLength"] = len(bin_data)
        json_bytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
        json_bytes += b" " * ((4 - (len(json_bytes) % 4)) % 4)
        bin_padded = bin_data + (b"\x00" * ((4 - (len(bin_data) % 4)) % 4))

        total_len = 12 + 8 + len(json_bytes) + 8 + len(bin_padded)
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        with open(out_path, "wb") as f:
            f.write(struct.pack("<4sII", b"glTF", 2, total_len))
            f.write(struct.pack("<I4s", len(json_bytes), b"JSON"))
            f.write(json_bytes)
            f.write(struct.pack("<I4s", len(bin_padded), b"BIN\x00"))
            f.write(bin_padded)
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    return verify_exported_glb(out_path, required_nodes, min_tris, max_tris)


def verify_exported_glb(glb_path: str, required_nodes: list, min_tris: int, max_tris: int) -> dict:
    with open(glb_path, "rb") as f:
        data = f.read()
    magic, ver, total_len = struct.unpack_from("<4sII", data, 0)
    assert magic == b"glTF" and ver == 2 and total_len == len(data)
    jl, jt = struct.unpack_from("<I4s", data, 12)
    gltf = json.loads(data[20:20 + jl].decode("utf-8"))
    bo = 20 + jl
    bl, bt = struct.unpack_from("<I4s", data, bo)
    bd = data[bo + 8:bo + 8 + bl]

    nodes = gltf.get("nodes", [])
    node_names = [n.get("name", "") for n in nodes]
    for req in required_nodes:
        assert req in node_names, f"{os.path.basename(glb_path)} missing node '{req}'"

    meshes, accs, bvs = gltf.get("meshes", []), gltf.get("accessors", []), gltf.get("bufferViews", [])
    all_pts, total_tris = [], 0
    for n in nodes:
        mi = n.get("mesh")
        if mi is None:
            continue
        tx, ty, tz = n.get("translation", [0.0, 0.0, 0.0])
        for prim in meshes[mi].get("primitives", []):
            attrs = prim["attributes"]
            assert "COLOR_0" in attrs, f"{os.path.basename(glb_path)} missing COLOR_0"
            acc = accs[attrs["POSITION"]]
            bv = bvs[acc["bufferView"]]
            off = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
            stride = bv.get("byteStride", 12)
            for i in range(acc["count"]):
                px, py, pz = struct.unpack_from("<fff", bd, off + i * stride)
                assert not (math.isnan(px) or math.isnan(py) or math.isnan(pz))
                all_pts.append((px + tx, py + ty, pz + tz))
            total_tris += (accs[prim["indices"]]["count"] // 3) if "indices" in prim else (acc["count"] // 3)

    # Verify exact wheel axle pivot centering & ground_y == 0.000
    for n in nodes:
        nm = n.get("name", "")
        if nm.startswith("Wheel_") and n.get("mesh") is not None:
            tx, ty, tz = n.get("translation", [0.0, 0.0, 0.0])
            l_ys = []
            for prim in meshes[n["mesh"]]["primitives"]:
                acc = accs[prim["attributes"]["POSITION"]]
                bv = bvs[acc["bufferView"]]
                off = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
                stride = bv.get("byteStride", 12)
                for i in range(acc["count"]):
                    l_ys.append(struct.unpack_from("<fff", bd, off + i * stride)[1])
            assert abs(0.5 * (min(l_ys) + max(l_ys))) < 0.006, f"{nm} off-center"
            assert abs(ty + min(l_ys)) < 0.008, f"{nm} bottom Y != 0"

    xs, ys, zs = [p[0] for p in all_pts], [p[1] for p in all_pts], [p[2] for p in all_pts]
    min_y = min(ys)
    issues = []
    if not (min_tris <= total_tris <= max_tris):
        issues.append(f"tris={total_tris} outside [{min_tris}..{max_tris}]")
    if abs(min_y) > 0.010:
        issues.append(f"ground_y={min_y:.4f} != 0.000")
    for im_e in gltf.get("images", []):
        if "bufferView" in im_e:
            issues.append("embedded image found")
        else:
            ref_fp = os.path.normpath(os.path.join(os.path.dirname(glb_path), im_e["uri"]))
            if not os.path.isfile(ref_fp):
                issues.append(f"broken URI {im_e['uri']}")

    stats = {
        "file": os.path.basename(glb_path),
        "path": glb_path,
        "tris": total_tris,
        "kb": round(os.path.getsize(glb_path) / 1024.0, 1),
        "dims": (round(max(xs) - min(xs), 2), round(max(ys) - min(ys), 2), round(max(zs) - min(zs), 2)),
        "ground_y": round(min_y, 4),
        "nodes": node_names,
        "uris": [im.get("uri") for im in gltf.get("images", [])],
        "issues": issues,
    }
    tag = "OK" if not issues else "FAIL"
    print(
        f"[{tag:4s}] {stats['file']:34s} | {total_tris:4d} tris [{min_tris}..{max_tris}] | {stats['kb']:5.1f} KB | "
        f"W={stats['dims'][0]:4.2f} H={stats['dims'][1]:4.2f} L={stats['dims'][2]:5.2f} | gY={min_y:+.4f} | uris={len(stats['uris'])}"
        + (f" | ISSUES: {'; '.join(issues)}" if issues else "")
    )
    return stats


# ---------------------------------------------------------------------------
# Multi-Angle Cycles QA Contact Sheets (Front 3/4 + Rear 3/4 + Wheel Close-Up)
# ---------------------------------------------------------------------------

def render_qa_sheets(roster: list) -> None:
    os.makedirs(QA_DIR, exist_ok=True)
    tmp_dir = tempfile.mkdtemp(prefix="bsvn_v0223_veh_qa_")
    try:
        # Sheet 1: 2x4 Front-Left 3/4 Studio Overview (1920x1080)
        # Sheet 2: 2x4 Rear-Right 3/4 + Wheel Close-Up Sheet (1920x1080)
        for sheet_name, az_override, el_override, dist_override in (
            ("qa_v0223_traffic_lod0_front.png", None, None, None),
            ("qa_v0223_traffic_lod0_rear_detail.png", -48.0, 14.0, 1.48),
        ):
            tile_w, tile_h, cols, rows = 480, 540, 4, 2
            canvas = np.zeros((rows * tile_h, cols * tile_w, 4), dtype=np.float32)
            for idx, ent in enumerate(roster):
                clear_scene()
                sc = bpy.context.scene
                sc.render.engine = "CYCLES"
                sc.cycles.device = "CPU"
                sc.cycles.samples = 24
                sc.cycles.use_denoising = True
                sc.render.resolution_x, sc.render.resolution_y = tile_w, tile_h
                sc.render.image_settings.file_format = "PNG"
                sc.render.image_settings.color_mode = "RGBA"
                sc.view_settings.view_transform = "AgX"
                sc.view_settings.exposure = -0.65

                if sc.world is None:
                    sc.world = bpy.data.worlds.new("QAWorld")
                sc.world.use_nodes = True
                wnt = sc.world.node_tree
                wnt.nodes.clear()
                wo = wnt.nodes.new("ShaderNodeOutputWorld")
                wb = wnt.nodes.new("ShaderNodeBackground")
                day_exr = os.path.join(REPO_ROOT, "assets", "textures", "sky", "sky_vn_day.exr")
                if os.path.isfile(day_exr):
                    wenv = wnt.nodes.new("ShaderNodeTexEnvironment")
                    wenv.image = bpy.data.images.load(day_exr, check_existing=True)
                    wb.inputs["Strength"].default_value = 0.75
                    wnt.links.new(wenv.outputs["Color"], wb.inputs["Color"])
                else:
                    wb.inputs["Color"].default_value = (0.55, 0.72, 0.92, 1.0)
                    wb.inputs["Strength"].default_value = 0.85
                wnt.links.new(wb.outputs["Background"], wo.inputs["Surface"])

                bpy.ops.import_scene.gltf(filepath=ent["path"])
                imp_meshes = [o for o in bpy.data.objects if o.type == "MESH"]

                # Apply MultiMesh tint_rgb preview onto mat_veh_paint while preserving atlas albedo & COLOR_0!
                ptint = ent.get("qa_paint_rgb")
                if ptint is not None and not ent.get("use_vcol_preview"):
                    for mat in bpy.data.materials:
                        if mat.name.startswith("mat_veh_paint") and mat.node_tree:
                            nt_m = mat.node_tree
                            bsdf = next((n for n in nt_m.nodes if n.type == "BSDF_PRINCIPLED"), None)
                            if bsdf and bsdf.inputs["Base Color"].is_linked:
                                src_sock = bsdf.inputs["Base Color"].links[0].from_socket
                                mix = nt_m.nodes.new("ShaderNodeMix")
                                mix.data_type = "RGBA"
                                mix.blend_type = "MULTIPLY"
                                mix.inputs["Factor"].default_value = 1.0
                                mix.inputs["B"].default_value = (*ptint, 1.0)
                                nt_m.links.new(src_sock, mix.inputs["A"])
                                nt_m.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])

                xs, ys, zs = [], [], []
                for o in imp_meshes:
                    for v in o.data.vertices:
                        wc = o.matrix_world @ v.co
                        xs.append(wc.x); ys.append(wc.y); zs.append(wc.z)
                cx, cy, cz = 0.5 * (min(xs) + max(xs)), 0.5 * (min(ys) + max(ys)), 0.5 * (min(zs) + max(zs))
                span = max(max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs))

                bpy.ops.mesh.primitive_plane_add(size=max(30.0, span * 6.0), location=(cx, cy, 0.0))
                fl = bpy.context.active_object
                fm = bpy.data.materials.new("QAFloor")
                fm.use_nodes = True
                fm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.14, 0.145, 0.155, 1.0)
                fm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.68
                fl.data.materials.append(fm)

                sd = bpy.data.lights.new("QASun", type="SUN")
                sd.energy = 3.2
                so = bpy.data.objects.new("QASun", sd)
                bpy.context.collection.objects.link(so)
                so.rotation_euler = Euler((math.radians(44.0), math.radians(12.0), math.radians(-38.0)), "XYZ")

                cd = bpy.data.cameras.new("QACam")
                cd.lens = 52.0
                co = bpy.data.objects.new("QACam", cd)
                bpy.context.collection.objects.link(co)
                sc.camera = co

                az = math.radians(az_override if az_override is not None else ent["qa_az_deg"])
                el = math.radians(el_override if el_override is not None else ent["qa_el_deg"])
                dist = span * (dist_override if dist_override is not None else ent["qa_dist_mul"])
                tgt = Vector((cx, cy, cz * 0.90))
                cpos = tgt + Vector((dist * math.cos(el) * math.cos(az), dist * math.cos(el) * math.sin(az), dist * math.sin(el)))
                co.location = cpos
                co.rotation_euler = (tgt - cpos).to_track_quat("-Z", "Y").to_euler()

                tfp = os.path.join(tmp_dir, f"{sheet_name}_{idx}.png")
                sc.render.filepath = tfp
                bpy.ops.render.render(write_still=True)

                img = bpy.data.images.load(tfp)
                px = np.array(img.pixels[:], dtype=np.float32).reshape((tile_h, tile_w, 4))
                r_idx, c_idx = idx // cols, idx % cols
                y0, x0 = (rows - 1 - r_idx) * tile_h, c_idx * tile_w
                canvas[y0:y0 + tile_h, x0:x0 + tile_w, :] = px
                bpy.data.images.remove(img)

            for r in range(1, rows):
                canvas[r * tile_h - 2:r * tile_h + 2, :, :3] = 0.08
            for c in range(1, cols):
                canvas[:, c * tile_w - 2:c * tile_w + 2, :3] = 0.08
            out_png = os.path.join(QA_DIR, sheet_name)
            oimg = bpy.data.images.new("QASheet", width=cols * tile_w, height=rows * tile_h, alpha=True)
            oimg.pixels.foreach_set(canvas.ravel())
            oimg.filepath_raw = out_png
            oimg.file_format = "PNG"
            oimg.save()
            bpy.data.images.remove(oimg)
            print(f"[QA SHEET] Saved {out_png}")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def render_r2_uv_closeup_sheet(roster: list) -> str:
    """Render tight sunlit Cycles close-ups verifying R2 UV fix (plates, grilles, headlights, cargo & glass)."""
    os.makedirs(QA_DIR, exist_ok=True)
    by_name = {os.path.basename(ent["path"]): ent for ent in roster}
    shots = [
        # (filename, paint_rgb, view_side, az_deg, el_deg, lens, dist_w_mul, z_frac, sun_z_deg)
        ("traffic_vn_sedan.glb",      (0.58, 0.62, 0.68), "front",  106.0,  9.0, 62.0, 1.85, 0.44, -22.0),
        ("traffic_vn_suv_pickup.glb", (0.14, 0.28, 0.52), "front",  108.0, 10.0, 62.0, 1.95, 0.46, -24.0),
        ("traffic_vn_box_truck.glb",  (0.84, 0.86, 0.88), "front34", 126.0, 12.0, 52.0, 2.55, 0.48, -32.0),
        ("traffic_vn_coach_45.glb",   (0.14, 0.42, 0.58), "front",  108.0,  8.0, 58.0, 2.15, 0.46, -24.0),
        ("traffic_vn_motorbike.glb",  (0.74, 0.12, 0.12), "front",  116.0, 12.0, 60.0, 2.10, 0.50, -28.0),
        ("traffic_vn_box_truck.glb",  (0.84, 0.86, 0.88), "rear",   -74.0, 10.0, 60.0, 1.95, 0.42, 152.0),
    ]
    tile_w, tile_h, cols, rows = 640, 640, 3, 2
    canvas = np.zeros((rows * tile_h, cols * tile_w, 4), dtype=np.float32)
    tmp_dir = tempfile.mkdtemp(prefix="bsvn_r2_uv_qa_")
    out_png = os.path.join(QA_DIR, "r2_traffic_front_uv_fix.png")
    try:
        for idx, (fn, ptint, mode, az_d, el_d, lens, dist_mul, z_frac, sun_z) in enumerate(shots):
            ent = by_name[fn]
            clear_scene()
            sc = bpy.context.scene
            sc.render.engine = "CYCLES"
            sc.cycles.device = "CPU"
            sc.cycles.samples = 32
            sc.cycles.use_denoising = True
            sc.render.resolution_x, sc.render.resolution_y = tile_w, tile_h
            sc.render.image_settings.file_format = "PNG"
            sc.render.image_settings.color_mode = "RGBA"
            sc.view_settings.view_transform = "AgX"
            sc.view_settings.exposure = -0.55

            if sc.world is None:
                sc.world = bpy.data.worlds.new("QAWorld")
            sc.world.use_nodes = True
            wnt = sc.world.node_tree
            wnt.nodes.clear()
            wo = wnt.nodes.new("ShaderNodeOutputWorld")
            wb = wnt.nodes.new("ShaderNodeBackground")
            day_exr = os.path.join(REPO_ROOT, "assets", "textures", "sky", "sky_vn_day.exr")
            if os.path.isfile(day_exr):
                wenv = wnt.nodes.new("ShaderNodeTexEnvironment")
                wenv.image = bpy.data.images.load(day_exr, check_existing=True)
                wb.inputs["Strength"].default_value = 0.72
                wnt.links.new(wenv.outputs["Color"], wb.inputs["Color"])
            else:
                wb.inputs["Color"].default_value = (0.55, 0.72, 0.92, 1.0)
                wb.inputs["Strength"].default_value = 0.85
            wnt.links.new(wb.outputs["Background"], wo.inputs["Surface"])

            bpy.ops.import_scene.gltf(filepath=ent["path"])
            imp_meshes = [o for o in bpy.data.objects if o.type == "MESH"]

            # Apply MultiMesh tint_rgb preview onto mat_veh_paint cleanly
            if ptint is not None:
                for mat in bpy.data.materials:
                    if mat.name.startswith("mat_veh_paint") and mat.node_tree:
                        nt_m = mat.node_tree
                        bsdf = next((n for n in nt_m.nodes if n.type == "BSDF_PRINCIPLED"), None)
                        if bsdf and bsdf.inputs["Base Color"].is_linked:
                            src_sock = bsdf.inputs["Base Color"].links[0].from_socket
                            mix = nt_m.nodes.new("ShaderNodeMix")
                            mix.data_type = "RGBA"
                            mix.blend_type = "MULTIPLY"
                            mix.inputs["Factor"].default_value = 1.0
                            mix.inputs["B"].default_value = (*ptint, 1.0)
                            nt_m.links.new(src_sock, mix.inputs["A"])
                            nt_m.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])

            xs, ys, zs = [], [], []
            for o in imp_meshes:
                for v in o.data.vertices:
                    wc = o.matrix_world @ v.co
                    xs.append(wc.x); ys.append(wc.y); zs.append(wc.z)
            x0, x1 = min(xs), max(xs)
            y0, y1 = min(ys), max(ys)
            z0, z1 = min(zs), max(zs)
            w_v, l_v, h_v = (x1 - x0), (y1 - y0), (z1 - z0)
            cx, cy = 0.5 * (x0 + x1), 0.5 * (y0 + y1)

            if mode == "front":
                ty = y1 - min(0.75, l_v * 0.22)
                base_dim = max(w_v, h_v * 0.92)
            elif mode == "front34":
                ty = cy + l_v * 0.14
                base_dim = max(w_v * 1.15, h_v * 1.05)
            else:  # rear
                ty = y0 + min(0.60, l_v * 0.15)
                base_dim = max(w_v, h_v * 0.85)
            tgt = Vector((cx, ty, z0 + h_v * z_frac))

            bpy.ops.mesh.primitive_plane_add(size=max(36.0, l_v * 6.0), location=(cx, cy, 0.0))
            fl = bpy.context.active_object
            fm = bpy.data.materials.new("QAFloor")
            fm.use_nodes = True
            fm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.14, 0.145, 0.155, 1.0)
            fm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.72
            fl.data.materials.append(fm)

            sd = bpy.data.lights.new("QASun", type="SUN")
            sd.energy = 3.4
            so = bpy.data.objects.new("QASun", sd)
            bpy.context.collection.objects.link(so)
            so.rotation_euler = Euler((math.radians(40.0), math.radians(8.0), math.radians(sun_z)), "XYZ")

            cd = bpy.data.cameras.new("QACam")
            cd.lens = float(lens)
            co = bpy.data.objects.new("QACam", cd)
            bpy.context.collection.objects.link(co)
            sc.camera = co

            az, el = math.radians(az_d), math.radians(el_d)
            dist = base_dim * dist_mul
            cpos = tgt + Vector((dist * math.cos(el) * math.cos(az), dist * math.cos(el) * math.sin(az), dist * math.sin(el)))
            co.location = cpos
            co.rotation_euler = (tgt - cpos).to_track_quat("-Z", "Y").to_euler()

            tfp = os.path.join(tmp_dir, f"r2_tile_{idx}.png")
            sc.render.filepath = tfp
            bpy.ops.render.render(write_still=True)

            img = bpy.data.images.load(tfp)
            px = np.array(img.pixels[:], dtype=np.float32).reshape((tile_h, tile_w, 4))
            r_idx, c_idx = idx // cols, idx % cols
            ry0, rx0 = (rows - 1 - r_idx) * tile_h, c_idx * tile_w
            canvas[ry0:ry0 + tile_h, rx0:rx0 + tile_w, :] = px
            bpy.data.images.remove(img)

        for r in range(1, rows):
            canvas[r * tile_h - 2:r * tile_h + 2, :, :3] = 0.08
        for c in range(1, cols):
            canvas[:, c * tile_w - 2:c * tile_w + 2, :3] = 0.08
        oimg = bpy.data.images.new("R2QASheet", width=cols * tile_w, height=rows * tile_h, alpha=True)
        oimg.pixels.foreach_set(canvas.ravel())
        oimg.filepath_raw = out_png
        oimg.file_format = "PNG"
        oimg.save()
        bpy.data.images.remove(oimg)
        print(f"[R2 QA SHEET] Saved {out_png}")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
    return out_png


def main() -> int:
    assert os.path.isfile(ATLAS_ALB), f"Run generate_v0223_hdri_and_atlases.py --auto-atlas first! Missing {ATLAS_ALB}"
    roster = [
        {
            "builder": build_traffic_motorbike,
            "path": os.path.join(TRAFFIC_DIR, "traffic_vn_motorbike.glb"),
            "nodes": ["Body", "Handlebar", "Wheel_F", "Wheel_R"],
            "tris": (2800, 3700),
            "use_atlas": True,
            "qa_paint_rgb": (0.74, 0.12, 0.12),
            "use_vcol_preview": False,
            "qa_az_deg": 136.0, "qa_el_deg": 17.0, "qa_dist_mul": 1.72,
        },
        {
            "builder": build_traffic_sedan,
            "path": os.path.join(TRAFFIC_DIR, "traffic_vn_sedan.glb"),
            "nodes": ["Body", "Wheel_FL", "Wheel_FR", "Wheel_RL", "Wheel_RR"],
            "tris": (4600, 6500),
            "use_atlas": True,
            "qa_paint_rgb": (0.58, 0.62, 0.68),
            "use_vcol_preview": False,
            "qa_az_deg": 132.0, "qa_el_deg": 17.0, "qa_dist_mul": 1.62,
        },
        {
            "builder": build_traffic_suv_pickup,
            "path": os.path.join(TRAFFIC_DIR, "traffic_vn_suv_pickup.glb"),
            "nodes": ["Body", "Wheel_FL", "Wheel_FR", "Wheel_RL", "Wheel_RR"],
            "tris": (4800, 6800),
            "use_atlas": True,
            "qa_paint_rgb": (0.12, 0.26, 0.50),
            "use_vcol_preview": False,
            "qa_az_deg": 132.0, "qa_el_deg": 18.0, "qa_dist_mul": 1.64,
        },
        {
            "builder": build_traffic_box_truck,
            "path": os.path.join(TRAFFIC_DIR, "traffic_vn_box_truck.glb"),
            "nodes": ["Body", "Wheel_FL", "Wheel_FR", "Wheel_RL", "Wheel_RR"],
            "tris": (4600, 6600),
            "use_atlas": True,
            "qa_paint_rgb": (0.84, 0.86, 0.88),
            "use_vcol_preview": False,
            "qa_az_deg": 132.0, "qa_el_deg": 19.0, "qa_dist_mul": 1.64,
        },
        {
            "builder": build_traffic_flatbed_truck,
            "path": os.path.join(TRAFFIC_DIR, "traffic_vn_flatbed_truck.glb"),
            "nodes": ["Body", "Wheel_FL", "Wheel_FR", "Wheel_RL", "Wheel_RR"],
            "tris": (4600, 6600),
            "use_atlas": True,
            "qa_paint_rgb": (0.14, 0.36, 0.66),
            "use_vcol_preview": False,
            "qa_az_deg": 134.0, "qa_el_deg": 19.0, "qa_dist_mul": 1.64,
        },
        {
            "builder": build_traffic_container_tractor,
            "path": os.path.join(TRAFFIC_DIR, "traffic_vn_container_tractor.glb"),
            "nodes": ["Body", "Wheel_FL", "Wheel_FR", "Wheel_RL", "Wheel_RR", "Wheel_TL", "Wheel_TR"],
            "tris": (5200, 7000),
            "use_atlas": True,
            "qa_paint_rgb": (0.84, 0.86, 0.88),
            "use_vcol_preview": False,
            "qa_az_deg": 140.0, "qa_el_deg": 17.0, "qa_dist_mul": 1.54,
        },
        {
            "builder": build_traffic_coach_45,
            "path": os.path.join(TRAFFIC_DIR, "traffic_vn_coach_45.glb"),
            "nodes": ["Body", "Wheel_FL", "Wheel_FR", "Wheel_RL", "Wheel_RR"],
            "tris": (5200, 7000),
            "use_atlas": True,
            "qa_paint_rgb": (0.14, 0.42, 0.58),
            "use_vcol_preview": False,
            "qa_az_deg": 136.0, "qa_el_deg": 17.0, "qa_dist_mul": 1.56,
        },
        {
            "builder": build_prop_motorbike_row,
            "path": os.path.join(WORLD_PROPS_DIR, "prop_vn_motorbike_row.glb"),
            "nodes": ["MotorbikeRow"],
            "tris": (5000, 7500),
            "use_atlas": False,
            "qa_paint_rgb": None,
            "use_vcol_preview": True,
            "qa_az_deg": 132.0, "qa_el_deg": 20.0, "qa_dist_mul": 1.66,
        },
    ]

    print("=== Building ALL 7 Smooth LOD0 Base Traffic Vehicles + prop_vn_motorbike_row (v0.2.23 Rev 6.6) ===")
    all_stats = []
    for item in roster:
        objs = item["builder"]()
        st = export_vehicle_glb(objs, item["path"], item["nodes"], item["tris"][0], item["tris"][1], use_external_atlas=item["use_atlas"])
        all_stats.append(st)

    if "--r2-qa-only" in sys.argv:
        render_r2_uv_closeup_sheet(roster)
    elif "--skip-qa" not in sys.argv:
        render_qa_sheets(roster)
        render_r2_uv_closeup_sheet(roster)

    failed = [s for s in all_stats if s.get("issues")]
    if failed:
        print(f"\n[FAIL] {len(failed)} vehicle(s) failed budget/integrity checks!")
        return 1
    tot_kb = sum(s["kb"] for s in all_stats[:7])
    print(f"\n[PASS] ALL 8 SMOOTH LOD0 VEHICLES PASSED! Base 7 GLBs = {tot_kb:.1f} KB ({tot_kb/1024.0:.2f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
