#!/usr/bin/env python3
"""Build all 7 Base v0.3.0 Traffic-AI-ready Vietnamese road vehicles + rebuilt 3-bike row.

Authority: ADR-0008 Rev 6.4 ([REV64_VEHICLE_QUALITY]) & ADR-0006 (100% original IP, 0 brands).
Runs headless in Blender 5.3 CLI:
  "C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe" --background --python ^
      tools/blender/traffic/build_v0215_base_traffic_vehicles.py

Deliverables (8 GLBs, ground_y == 0.000 m, Godot -Z forward, dedicated automotive PBR, 0 wall atlases):
  1. assets/models/traffic/traffic_vn_motorbike.glb         (1,250 - 1,750 tris)
  2. assets/models/traffic/traffic_vn_sedan.glb             (1,900 - 2,600 tris)
  3. assets/models/traffic/traffic_vn_suv_pickup.glb        (2,100 - 2,850 tris)
  4. assets/models/traffic/traffic_vn_box_truck.glb         (2,100 - 2,950 tris)
  5. assets/models/traffic/traffic_vn_flatbed_truck.glb     (2,000 - 2,900 tris)
  6. assets/models/traffic/traffic_vn_container_tractor.glb (2,500 - 3,450 tris)
  7. assets/models/traffic/traffic_vn_coach_45.glb          (2,500 - 3,450 tris)
  8. assets/world_vn/props/prop_vn_motorbike_row.glb        (2,400 - 3,150 tris)
Plus 1920x1080 Cycles studio QA contact sheet at:
  _staging/world_vn_qa/v0215_traffic_vehicles_qa.png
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
QA_SHEET_PATH = os.path.join(REPO_ROOT, "_staging", "world_vn_qa", "v0215_traffic_vehicles_qa.png")


# ---------------------------------------------------------------------------
# Coordinate & Scene Utilities (NEVER calls read_factory_settings)
# ---------------------------------------------------------------------------

def g2b(gx: float, gy: float, gz: float) -> Vector:
    """Godot (X Right, Y Up, -Z Forward) -> Blender (X Right, +Y Forward, +Z Up)."""
    return Vector((float(gx), -float(gz), float(gy)))


def b2g(v: Vector) -> Vector:
    """Blender (X Right, +Y Forward, +Z Up) -> Godot (X Right, Y Up, -Z Forward)."""
    return Vector((float(v.x), float(v.z), -float(v.y)))


def clear_scene() -> None:
    """Safely purge all objects and orphan data-blocks without read_factory_settings."""
    if bpy.context.mode != "OBJECT":
        try:
            bpy.ops.object.mode_set(mode="OBJECT")
        except Exception:
            pass
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    active_world = bpy.context.scene.world if bpy.context.scene else None
    for col in (
        bpy.data.meshes,
        bpy.data.materials,
        bpy.data.images,
        bpy.data.lights,
        bpy.data.cameras,
        bpy.data.curves,
        bpy.data.node_groups,
        bpy.data.worlds,
    ):
        for item in list(col):
            if col is bpy.data.worlds and item == active_world:
                continue
            try:
                if item.users == 0:
                    col.remove(item)
            except Exception:
                pass


# ---------------------------------------------------------------------------
# Dedicated Automotive PBR Material Library (0 wall atlases, 0 extra VRAM)
# ---------------------------------------------------------------------------

MAT_SPECS = {
    "mat_veh_paint": {
        "color": (0.88, 0.89, 0.90, 1.0),
        "roughness": 0.26,
        "metallic": 0.32,
        "specular": 0.65,
        "emissive": None,
    },
    "mat_veh_cargo_paint": {
        "color": (0.80, 0.82, 0.84, 1.0),
        "roughness": 0.36,
        "metallic": 0.25,
        "specular": 0.55,
        "emissive": None,
    },
    "mat_veh_container_trim": {
        "color": (0.58, 0.21, 0.14, 1.0),
        "roughness": 0.38,
        "metallic": 0.28,
        "specular": 0.50,
        "emissive": None,
    },
    "mat_veh_glass": {
        "color": (0.05, 0.08, 0.11, 1.0),
        "roughness": 0.08,
        "metallic": 0.15,
        "specular": 0.85,
        "emissive": None,
    },
    "mat_veh_rubber": {
        "color": (0.07, 0.075, 0.08, 1.0),
        "roughness": 0.86,
        "metallic": 0.0,
        "specular": 0.25,
        "emissive": None,
    },
    "mat_veh_chrome_trim": {
        "color": (0.76, 0.78, 0.80, 1.0),
        "roughness": 0.22,
        "metallic": 0.82,
        "specular": 0.75,
        "emissive": None,
    },
    "mat_veh_dark_trim": {
        "color": (0.11, 0.12, 0.13, 1.0),
        "roughness": 0.68,
        "metallic": 0.08,
        "specular": 0.35,
        "emissive": None,
    },
    "mat_veh_tarp_trim": {
        "color": (0.10, 0.24, 0.34, 1.0),
        "roughness": 0.82,
        "metallic": 0.0,
        "specular": 0.18,
        "emissive": None,
    },
    "mat_veh_headlight": {
        "color": (0.95, 0.94, 0.88, 1.0),
        "roughness": 0.10,
        "metallic": 0.10,
        "specular": 0.85,
        "emissive": (0.85, 0.82, 0.68),
    },
    "mat_veh_taillight": {
        "color": (0.68, 0.06, 0.05, 1.0),
        "roughness": 0.12,
        "metallic": 0.10,
        "specular": 0.80,
        "emissive": (0.75, 0.08, 0.05),
    },
    "mat_veh_plate_white": {
        "color": (0.82, 0.82, 0.80, 1.0),
        "roughness": 0.38,
        "metallic": 0.12,
        "specular": 0.50,
        "emissive": None,
    },
    "mat_veh_plate_yellow": {
        "color": (0.86, 0.66, 0.08, 1.0),
        "roughness": 0.38,
        "metallic": 0.12,
        "specular": 0.50,
        "emissive": None,
    },
}


def get_or_create_mat(name: str):
    existing = bpy.data.materials.get(name)
    if existing is not None:
        return existing
    spec = MAT_SPECS[name]
    mat = bpy.data.materials.new(name=name)
    if mat.node_tree is None:
        mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    bsdf.inputs["Base Color"].default_value = spec["color"]
    bsdf.inputs["Roughness"].default_value = spec["roughness"]
    bsdf.inputs["Metallic"].default_value = spec["metallic"]
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = spec["specular"]
    if spec["emissive"] is not None:
        em = spec["emissive"]
        if "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = (em[0], em[1], em[2], 1.0)
        if "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Strength"].default_value = 1.0
    mat.use_backface_culling = True
    return mat


class MeshBuilder:
    """Clean Godot-space BMesh automotive geometry builder with material slot table."""

    def __init__(self, name: str):
        self.name = name
        self.bm = bmesh.new()
        self.uv_layer = self.bm.loops.layers.uv.verify()
        self.mat_list = []
        self.mat_map = {}

    def mat_idx(self, mat_name: str) -> int:
        if mat_name not in self.mat_map:
            self.mat_map[mat_name] = len(self.mat_list)
            self.mat_list.append(get_or_create_mat(mat_name))
        return self.mat_map[mat_name]

    def _assign_uv_box(self, face) -> None:
        n = face.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for lp in face.loops:
            co = lp.vert.co
            if az >= ax and az >= ay:
                lp[self.uv_layer].uv = (co.x * 0.5 + 0.5, co.y * 0.5 + 0.5)
            elif ax >= ay:
                lp[self.uv_layer].uv = (co.y * 0.5 + 0.5, co.z * 0.5 + 0.5)
            else:
                lp[self.uv_layer].uv = (co.x * 0.5 + 0.5, co.z * 0.5 + 0.5)

    def add_quad_g(self, p0, p1, p2, p3, mat_name: str, flip: bool = False):
        mi = self.mat_idx(mat_name)
        pts = (p0, p3, p2, p1) if flip else (p0, p1, p2, p3)
        vs = [self.bm.verts.new(g2b(*p)) for p in pts]
        try:
            f = self.bm.faces.new(vs)
        except ValueError:
            return None
        f.material_index = mi
        self._assign_uv_box(f)
        return f

    def add_tri_g(self, p0, p1, p2, mat_name: str, flip: bool = False):
        mi = self.mat_idx(mat_name)
        pts = (p0, p2, p1) if flip else (p0, p1, p2)
        vs = [self.bm.verts.new(g2b(*p)) for p in pts]
        try:
            f = self.bm.faces.new(vs)
        except ValueError:
            return None
        f.material_index = mi
        self._assign_uv_box(f)
        return f

    def add_poly_g(self, pts_g, mat_name: str, flip: bool = False):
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
        self._assign_uv_box(f)
        return f

    def add_loft_grid(self, grid_g, mat_name: str, close_u: bool = False, close_v: bool = False, flip: bool = False):
        """Loft a smooth 2D grid[i][j] of Godot (x, y, z) points into weldable quads."""
        ni = len(grid_g)
        nj = len(grid_g[0])
        mi = self.mat_idx(mat_name)
        verts = [[self.bm.verts.new(g2b(*grid_g[i][j])) for j in range(nj)] for i in range(ni)]
        i_end = ni if close_u else ni - 1
        j_end = nj if close_v else nj - 1
        faces = []
        for i in range(i_end):
            i2 = (i + 1) % ni
            for j in range(j_end):
                j2 = (j + 1) % nj
                quad = (verts[i][j], verts[i2][j], verts[i2][j2], verts[i][j2])
                if flip:
                    quad = (quad[0], quad[3], quad[2], quad[1])
                try:
                    f = self.bm.faces.new(quad)
                    f.material_index = mi
                    self._assign_uv_box(f)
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
    ):
        """Add an oriented box (optionally cleanly beveled) in Godot space."""
        cx, cy, cz = center_g
        sx, sy, sz = size_g
        mi = self.mat_idx(mat_name)
        tmp = bmesh.new()
        bmesh.ops.create_cube(tmp, size=1.0)
        bmesh.ops.scale(tmp, vec=Vector((sx, sz, sy)), verts=list(tmp.verts))
        if bevel > 1e-4:
            max_b = min(sx, sy, sz) * 0.44
            b_amt = min(bevel, max_b)
            bmesh.ops.bevel(
                tmp,
                geom=list(tmp.edges),
                offset=b_amt,
                offset_type="OFFSET",
                segments=max(1, int(bevel_segs)),
                profile=0.5,
                affect="EDGES",
                clamp_overlap=True,
            )
        # Apply Godot Euler rotation (pitch X, yaw Y, roll Z) mapped into Blender space
        rx, ry, rz = [math.radians(a) for a in rot_g_deg]
        if abs(rx) > 1e-6 or abs(ry) > 1e-6 or abs(rz) > 1e-6:
            # Godot (x, y, z) -> Blender (x, -z, y):
            # Godot +X rot = Blender +X rot; Godot +Y rot = Blender +Z rot; Godot +Z rot = Blender -Y rot
            rot_m = (
                Matrix.Rotation(ry, 4, "Z")
                @ Matrix.Rotation(rx, 4, "X")
                @ Matrix.Rotation(-rz, 4, "Y")
            )
            bmesh.ops.transform(tmp, matrix=rot_m, verts=list(tmp.verts))
        bmesh.ops.translate(tmp, vec=g2b(cx, cy, cz), verts=list(tmp.verts))
        self._merge_tmp(tmp, mi)
        tmp.free()

    def add_cylinder_g(
        self,
        p0_g,
        p1_g,
        r0: float,
        r1: float,
        segs: int,
        mat_name: str,
        cap0: bool = True,
        cap1: bool = True,
    ):
        """Add an arbitrary-axis cylinder/cone segment from p0_g to p1_g in Godot space."""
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

        ring0 = []
        ring1 = []
        for s in range(segs):
            th = (2.0 * math.pi * s) / float(segs)
            rad_dir = t1 * math.cos(th) + t2 * math.sin(th)
            ring0.append(self.bm.verts.new(a + rad_dir * r0))
            ring1.append(self.bm.verts.new(b + rad_dir * r1))

        for s in range(segs):
            s2 = (s + 1) % segs
            f = self.bm.faces.new((ring0[s], ring0[s2], ring1[s2], ring1[s]))
            f.material_index = mi
            self._assign_uv_box(f)
        if cap0 and r0 > 1e-5:
            f0 = self.bm.faces.new(list(reversed(ring0)))
            f0.material_index = mi
            self._assign_uv_box(f0)
        if cap1 and r1 > 1e-5:
            f1 = self.bm.faces.new(ring1)
            f1.material_index = mi
            self._assign_uv_box(f1)

    def add_tube_path_g(self, pts_g, radius: float, segs: int, mat_name: str, cap_ends: bool = True):
        """Sweep a smooth circular tube along a 3D polyline in Godot space."""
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
                tang = t_a + t_b
                tang = tang.normalized() if tang.length > 1e-5 else t_a
            if prev_t1 is None:
                ref = Vector((0.0, 0.0, 1.0)) if abs(tang.z) < 0.9 else Vector((1.0, 0.0, 0.0))
                t1 = ref.cross(tang).normalized()
            else:
                t1 = prev_t1 - tang * prev_t1.dot(tang)
                t1 = t1.normalized() if t1.length > 1e-5 else Vector((1.0, 0.0, 0.0)).cross(tang).normalized()
            t2 = tang.cross(t1).normalized()
            prev_t1 = t1
            ring = []
            for s in range(segs):
                th = (2.0 * math.pi * s) / float(segs)
                ring.append(self.bm.verts.new(p + (t1 * math.cos(th) + t2 * math.sin(th)) * radius))
            rings.append(ring)
        for i in range(len(rings) - 1):
            rA, rB = rings[i], rings[i + 1]
            for s in range(segs):
                s2 = (s + 1) % segs
                f = self.bm.faces.new((rA[s], rA[s2], rB[s2], rB[s]))
                f.material_index = mi
                self._assign_uv_box(f)
        if cap_ends:
            f0 = self.bm.faces.new(list(reversed(rings[0])))
            f0.material_index = mi
            self._assign_uv_box(f0)
            f1 = self.bm.faces.new(rings[-1])
            f1.material_index = mi
            self._assign_uv_box(f1)

    def add_revolved_x_profile(self, profile_xr, segs: int, mat_name: str, center_g=(0.0, 0.0, 0.0)):
        """Revolve a list of (x_local, radius) points around the Godot X axle axis."""
        mi = self.mat_idx(mat_name)
        c_b = g2b(*center_g)
        rings = []
        for x_l, rad in profile_xr:
            ring = []
            for s in range(segs):
                th = -math.pi * 0.5 + (2.0 * math.pi * s) / float(segs)
                # Circle in Blender YZ plane (Godot YZ plane); s=0 is exact bottom (-rad) -> ground_y == 0.0000!
                vy = math.cos(th) * rad
                vz = math.sin(th) * rad
                ring.append(self.bm.verts.new(Vector((c_b.x + x_l, c_b.y + vy, c_b.z + vz))))
            rings.append(ring)
        for i in range(len(rings) - 1):
            rA, rB = rings[i], rings[i + 1]
            for s in range(segs):
                s2 = (s + 1) % segs
                f = self.bm.faces.new((rA[s], rB[s], rB[s2], rA[s2]))
                f.material_index = mi
                self._assign_uv_box(f)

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
    ):
        """Build a sculpted vehicle side skirt with true semicircular wheel-well cutouts,
        recessed dark wheelhouse liners, and 3D curved fender arch flares!

        side: -1 (Left) or +1 (Right)
        x_outer_fn(y, z) -> positive half-width at height y and longitudinal z
        y_top: float or callable y_top(z) defining the smooth upper shoulder/fender contour
        wheel_arches: list of (z_axle, y_axle, r_arch) sorted ascending in z (front -Z -> rear +Z)
        """
        y_top_fn = y_top if callable(y_top) else (lambda _z, yt=float(y_top): yt)
        # Build ordered lower-edge profile points (z, y_lower, is_arch, arch_idx)
        arch_segs = 6  # 7 points per semicircle -> crisp smooth curve!
        lower_pts = []
        z_cur = z_stations[0]
        # Collect intermediate z stations outside arches
        arches_sorted = sorted(wheel_arches, key=lambda a: a[0])

        def _push_straight(za, zb):
            if zb - za < 0.03:
                return
            n_sub = max(1, int(round((zb - za) / 0.65)))
            for k in range(n_sub):
                t = k / float(n_sub)
                lower_pts.append((za + (zb - za) * t, y_bot, -1))

        for ai, (za, ya, ra) in enumerate(arches_sorted):
            # Arch hits y_bot at dz = sqrt(ra^2 - (y_bot - ya)^2)
            dy0 = y_bot - ya
            dz = math.sqrt(max(0.01, ra * ra - dy0 * dy0))
            z_start = za - dz
            z_end = za + dz
            _push_straight(z_cur, z_start)
            # Upper semicircle over the tire: th_start (>pi/2, front -Z) -> +pi/2 (top) -> th_end (<pi/2, rear +Z)
            alpha = math.atan2(dy0, dz)
            th_start = math.pi - alpha
            th_end = alpha
            for k in range(arch_segs + 1):
                u = k / float(arch_segs)
                th = th_start + (th_end - th_start) * u
                zp = za + ra * math.cos(th)
                yp = ya + ra * math.sin(th)
                lower_pts.append((zp, yp, ai))
            z_cur = z_end
        _push_straight(z_cur, z_stations[-1])
        lower_pts.append((z_stations[-1], y_bot, -1))

        # Remove duplicate very-close z points
        clean_pts = [lower_pts[0]]
        for pt in lower_pts[1:]:
            if abs(pt[0] - clean_pts[-1][0]) > 0.004 or abs(pt[1] - clean_pts[-1][1]) > 0.004:
                clean_pts.append(pt)

        # Create clean quads between lower_pts (z, y_lo) and upper beltline/fender contour y_top_fn(z)
        # with an intermediate subtle contour rib at mid-height for smooth tumblehome
        grid = [[], [], []]
        for zp, ylo, _ai in clean_pts:
            yt = y_top_fn(zp)
            ymid = ylo + (yt - ylo) * 0.52
            x_lo = side * x_outer_fn(ylo, zp)
            x_md = side * x_outer_fn(ymid, zp)
            x_hi = side * x_outer_fn(yt, zp)
            grid[0].append((x_lo, ylo, zp))
            grid[1].append((x_md, ymid, zp))
            grid[2].append((x_hi, yt, zp))

        # Winding: Right (+1) outward normal +X, Left (-1) outward normal -X
        self.add_loft_grid(grid, mat_body, flip=(side > 0))

        # Recessed dark wheelhouse liner + 3D raised curved fender flare for each arch
        for ai, (za, ya, ra) in enumerate(arches_sorted):
            dy0 = y_bot - ya
            dz = math.sqrt(max(0.01, ra * ra - dy0 * dy0))
            alpha = math.atan2(dy0, dz)
            th_start = math.pi - alpha
            th_end = alpha
            arc_out = []
            arc_in = []
            arc_flare_inner = []
            arc_flare_outer = []
            arc_flare_base = []
            for k in range(arch_segs + 1):
                u = k / float(arch_segs)
                th = th_start + (th_end - th_start) * u
                c_th, s_th = math.cos(th), math.sin(th)
                zp = za + ra * c_th
                yp = ya + ra * s_th
                xo = x_outer_fn(yp, zp)
                arc_out.append((side * xo, yp, zp))
                arc_in.append((side * max(0.05, xo - liner_depth), yp, zp))

                # Raised 3D fender flare lip hugging arch (clamped inside [y_bot .. y_top_fn(zp_o)])
                zp_o = za + (ra + flare_thick) * c_th
                yt_o = y_top_fn(zp_o)
                yp_o = min(yt_o - 0.01, max(y_bot, ya + (ra + flare_thick) * s_th))
                xo_o = x_outer_fn(yp_o, zp_o)
                arc_flare_inner.append((side * (xo + flare_proud * 0.55), yp, zp))
                arc_flare_outer.append((side * (xo_o + flare_proud), yp_o, zp_o))
                arc_flare_base.append((side * xo_o, yp_o, zp_o))

            # Inner recessed dark wheelhouse tunnel + back wall
            self.add_loft_grid([arc_out, arc_in], mat_liner, flip=(side > 0))
            bw_center = (side * max(0.05, x_outer_fn(ya, za) - liner_depth), max(y_bot, ya), za)
            for k in range(arch_segs):
                self.add_tri_g(bw_center, arc_in[k], arc_in[k + 1], mat_liner, flip=(side < 0))

            # 3D curved fender flare lip (2 clean strips: face + outer blend)
            self.add_loft_grid(
                [arc_out, arc_flare_outer, arc_flare_base],
                mat_flare,
                flip=(side < 0),
            )

    def add_under_chassis_ao_quad(self, half_w: float, z0: float, z1: float, y: float = 0.018):
        """QA-V0215-P2-03: Baked +0 DC (+2 tris) matte dark under-chassis ground-contact AO quad.

        Uses existing mat_veh_rubber (0 extra materials/draw calls), sits at y=0.018m to preserve
        exact ground_y==0.000m with zero asphalt z-fighting, and stays neatly inset inside the
        chassis footprint so wheels remain 100% clear.
        """
        hw = float(half_w)
        # CCW when viewed from +Y (Godot up): (-hw, y, z1) -> (+hw, y, z1) -> (+hw, y, z0) -> (-hw, y, z0)
        f = self.add_quad_g(
            (-hw, y, z1),
            (+hw, y, z1),
            (+hw, y, z0),
            (-hw, y, z0),
            "mat_veh_rubber",
            flip=False,
        )
        if f is not None and f.normal.z < 0.0:
            f.normal_flip()
        return f

    def _merge_tmp(self, tmp_bm, mat_idx: int) -> None:
        v_map = [self.bm.verts.new(v.co) for v in tmp_bm.verts]
        for f in tmp_bm.faces:
            try:
                nf = self.bm.faces.new([v_map[v.index] for v in f.verts])
                nf.material_index = mat_idx
                self._assign_uv_box(nf)
            except ValueError:
                pass

    def finalize_object(
        self,
        location_g=(0.0, 0.0, 0.0),
        weld_dist: float = 0.0012,
        smooth_angle_deg: float = 44.0,
        bake_ao: bool = True,
        ao_height_m: float = 0.72,
        ao_min: float = 0.80,
        paint_tint_rgb=None,
    ):
        """Convert BMesh -> Blender Object with welded manifold seams, smooth area-weighted
        split normals (Blender 5.3 native), and calibrated COLOR_0 vertex AO."""
        if weld_dist > 0.0:
            bmesh.ops.remove_doubles(self.bm, verts=list(self.bm.verts), dist=weld_dist)
        bmesh.ops.dissolve_degenerate(self.bm, dist=1e-4, edges=list(self.bm.edges))
        ngons = [f for f in self.bm.faces if len(f.verts) > 4]
        if ngons:
            bmesh.ops.triangulate(self.bm, faces=ngons)
        bmesh.ops.recalc_face_normals(self.bm, faces=list(self.bm.faces))
        # Ensure thin horizontal under-chassis AO quad at y~0.018m ALWAYS faces upward (+Z in Blender / +Y Godot)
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
            bake_vehicle_vertex_ao(
                obj,
                ao_height_m=ao_height_m,
                ao_min=ao_min,
                paint_tint_rgb=paint_tint_rgb,
            )
        return obj


# ---------------------------------------------------------------------------
# Smooth Automotive Split Normals & Vertex AO (Blender 5.3 Native)
# ---------------------------------------------------------------------------

def apply_automotive_normals(obj, smooth_angle_deg: float = 44.0) -> None:
    """Compute crisp face-area-weighted split normals (Blender 5.3 native)."""
    mesh = obj.data
    n_polys = len(mesh.polygons)
    if n_polys == 0:
        return
    mesh.polygons.foreach_set("use_smooth", [True] * n_polys)
    mesh.update()

    v_polys = [[] for _ in range(len(mesh.vertices))]
    p_norms = []
    p_weights = []
    p_mats = []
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
        pn = p_norms[p.index]
        pm = p_mats[p.index]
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


def bake_vehicle_vertex_ao(
    obj,
    ao_height_m: float = 0.72,
    ao_min: float = 0.80,
    paint_tint_rgb=None,
) -> None:
    """Bake clean ground-proximity & underside AO into COLOR_0 while keeping upper
    mat_veh_paint near (1, 1, 1) so MultiMesh tint_rgb stays bright & authentic."""
    mesh = obj.data
    col_attr = mesh.color_attributes.get("Color")
    if col_attr is not None:
        mesh.color_attributes.remove(col_attr)
    col_attr = mesh.color_attributes.new(name="Color", type="BYTE_COLOR", domain="CORNER")

    mat_names = [m.name if m else "" for m in mesh.materials]
    n_loops = len(mesh.loops)
    c_flat = [1.0] * (n_loops * 4)
    loc_z = obj.location.z

    for poly in mesh.polygons:
        mname = mat_names[poly.material_index] if poly.material_index < len(mat_names) else ""
        is_paint = (mname == "mat_veh_paint")
        is_emissive = mname in ("mat_veh_headlight", "mat_veh_taillight")
        pn = poly.normal
        down_fac = max(0.0, -pn.z)  # downward facing underside faces get subtle AO

        for li in poly.loop_indices:
            vi = mesh.loops[li].vertex_index
            v_z = mesh.vertices[vi].co.z + loc_z  # world height Y in Godot
            if is_emissive:
                rc, gc, bc = 1.0, 1.0, 1.0
            else:
                h_t = max(0.0, min(1.0, v_z / max(0.15, float(ao_height_m))))
                s_t = h_t * h_t * (3.0 - 2.0 * h_t)
                ao = float(ao_min) + (1.0 - float(ao_min)) * s_t
                ao *= (1.0 - 0.14 * down_fac)
                ao = max(0.68, min(1.0, ao))
                if is_paint and paint_tint_rgb is not None:
                    rc = max(0.05, min(1.0, float(paint_tint_rgb[0]) * ao))
                    gc = max(0.05, min(1.0, float(paint_tint_rgb[1]) * ao))
                    bc = max(0.05, min(1.0, float(paint_tint_rgb[2]) * ao))
                else:
                    rc = gc = bc = ao
            base = li * 4
            c_flat[base] = rc
            c_flat[base + 1] = gc
            c_flat[base + 2] = bc
            c_flat[base + 3] = 1.0

    col_attr.data.foreach_set("color", c_flat)
    idx = list(mesh.color_attributes).index(col_attr)
    mesh.color_attributes.active_color_index = idx
    try:
        mesh.color_attributes.render_color_index = idx
    except Exception:
        pass
    mesh.update()


# ---------------------------------------------------------------------------
# Reusable 3D Automotive Wheel Builders (Exact Axle Pivot at Local (0,0,0)!)
# ---------------------------------------------------------------------------

def build_wheel_object(
    name: str,
    axle_pos_g,
    radius: float,
    width: float,
    side: int,
    segs: int = 14,
    is_dual: bool = False,
    is_moto: bool = False,
    spokes: int = 5,
    is_truck_steel: bool = False,
):
    """Build a crisp 3D wheel centered at local (0,0,0) and placed at exact axle pivot.

    side: -1 for left side (outer face towards -X), +1 for right side (outer face towards +X),
          0 for centered motorbike wheel (both sides visible!).
    """
    mb = MeshBuilder(name)
    r_outer = float(radius)
    r_rim = r_outer * (0.64 if is_moto else (0.58 if not is_truck_steel else 0.54))
    w = float(width)

    def _add_single_tire(x_center: float, tw: float):
        hw = tw * 0.5
        sh = tw * 0.36
        r_sh = r_outer - (tw * 0.14 if is_moto else tw * 0.06)
        if is_moto:
            profile = [
                (x_center - hw * 0.78, r_rim * 0.98),
                (x_center - hw, r_sh),
                (x_center, r_outer),
                (x_center + hw, r_sh),
                (x_center + hw * 0.78, r_rim * 0.98),
            ]
        else:
            profile = [
                (x_center - hw * 0.90, r_rim * 0.97),
                (x_center - sh, r_outer),
                (x_center + sh, r_outer),
                (x_center + hw * 0.90, r_rim * 0.97),
            ]
        mb.add_revolved_x_profile(profile, segs, "mat_veh_rubber")

    if is_dual:
        # Authentic commercial dual rear tires in a single continuous grooved profile (ultra-efficient!)
        hw = w * 0.5
        gap_h = 0.020
        profile_dual = [
            (-hw * 0.94, r_rim * 0.97),
            (-hw, r_outer * 0.97),
            (-hw + 0.05, r_outer),
            (-gap_h - 0.03, r_outer),
            (-gap_h, r_outer * 0.86),
            (+gap_h, r_outer * 0.86),
            (+gap_h + 0.03, r_outer),
            (+hw - 0.05, r_outer),
            (+hw, r_outer * 0.97),
            (+hw * 0.94, r_rim * 0.97),
        ]
        # Streamline to 6 rings when segs <= 10 (container tractor 10-wheel rig)
        if segs <= 10:
            profile_dual = [
                (-hw, r_rim * 0.97),
                (-hw * 0.88, r_outer),
                (-gap_h, r_outer * 0.84),
                (+gap_h, r_outer * 0.84),
                (+hw * 0.88, r_outer),
                (+hw, r_rim * 0.97),
            ]
        mb.add_revolved_x_profile(profile_dual, segs, "mat_veh_rubber")
        # Deep concave dual commercial wheel dish facing outward (+side)
        s = 1.0 if side >= 0 else -1.0
        x_out = s * (w * 0.45)
        x_dish = s * (w * 0.14)
        x_in = -s * (w * 0.42)
        rim_prof = [
            (x_in, r_rim * 0.98),
            (x_dish, r_rim * 0.48),
            (x_out, r_rim * 0.98),
        ]
        if s < 0:
            rim_prof = list(reversed(rim_prof))
        mb.add_revolved_x_profile(rim_prof, max(8, segs - 2), "mat_veh_chrome_trim")
        # Heavy protruding commercial axle hub cap
        mb.add_cylinder_g(
            (x_dish, 0.0, 0.0),
            (s * (w * 0.42), 0.0, 0.0),
            r_rim * 0.34,
            r_rim * 0.24,
            8,
            "mat_veh_dark_trim",
        )
    else:
        _add_single_tire(0.0, w)
        if is_moto:
            hw_r = w * 0.35
            rim_prof = [
                (-hw_r, r_rim * 0.99),
                (0.0, r_rim * 0.84),
                (+hw_r, r_rim * 0.99),
            ]
            mb.add_revolved_x_profile(rim_prof, segs, "mat_veh_chrome_trim")
            mb.add_cylinder_g((-w * 0.44, 0.0, 0.0), (w * 0.44, 0.0, 0.0), r_rim * 0.25, r_rim * 0.25, 8, "mat_veh_dark_trim")
            if segs >= 12:
                mb.add_cylinder_g((w * 0.33, 0.0, 0.0), (w * 0.38, 0.0, 0.0), r_rim * 0.58, r_rim * 0.58, 10, "mat_veh_chrome_trim")
            for k in range(spokes):
                th = (2.0 * math.pi * k) / float(spokes)
                p0 = (0.0, math.sin(th) * r_rim * 0.20, math.cos(th) * r_rim * 0.20)
                p1 = (0.0, math.sin(th) * r_rim * 0.88, math.cos(th) * r_rim * 0.88)
                mb.add_cylinder_g(p0, p1, 0.014, 0.010, 3, "mat_veh_chrome_trim", cap0=False, cap1=False)
        elif is_truck_steel:
            s = 1.0 if side >= 0 else -1.0
            hw_r = w * 0.42
            prof = [
                (-s * hw_r, r_rim * 0.98),
                (s * hw_r * 0.45, r_rim * 0.45),
                (s * hw_r, r_rim * 0.98),
            ]
            if s < 0:
                prof = list(reversed(prof))
            mb.add_revolved_x_profile(prof, max(8, segs - 2), "mat_veh_chrome_trim")
            mb.add_cylinder_g(
                (s * hw_r * 0.40, 0.0, 0.0),
                (s * (hw_r + 0.04), 0.0, 0.0),
                r_rim * 0.35,
                r_rim * 0.25,
                8,
                "mat_veh_dark_trim",
            )
        else:
            # Passenger sedan / SUV 5-spoke sculpted alloy wheel + dark brake backing
            s = 1.0 if side >= 0 else -1.0
            hw_r = w * 0.42
            rim_prof = [
                (-s * hw_r, r_rim * 0.99),
                (s * hw_r * 0.40, r_rim * 0.84),
                (s * hw_r, r_rim * 0.99),
            ]
            if s < 0:
                rim_prof = list(reversed(rim_prof))
            mb.add_revolved_x_profile(rim_prof, segs, "mat_veh_chrome_trim")
            mb.add_cylinder_g(
                (-s * hw_r * 0.35, 0.0, 0.0),
                (s * hw_r * 0.25, 0.0, 0.0),
                r_rim * 0.82,
                r_rim * 0.82,
                max(8, segs - 2),
                "mat_veh_dark_trim",
            )
            mb.add_cylinder_g(
                (s * hw_r * 0.25, 0.0, 0.0),
                (s * hw_r * 0.90, 0.0, 0.0),
                r_rim * 0.27,
                r_rim * 0.22,
                8,
                "mat_veh_chrome_trim",
            )
            x_sp = s * hw_r * 0.78
            for k in range(spokes):
                th = (2.0 * math.pi * k) / float(spokes)
                p0 = (x_sp, math.sin(th) * r_rim * 0.18, math.cos(th) * r_rim * 0.18)
                p1 = (x_sp * 0.92, math.sin(th) * r_rim * 0.88, math.cos(th) * r_rim * 0.88)
                mb.add_cylinder_g(p0, p1, r_rim * 0.10, r_rim * 0.08, 3, "mat_veh_chrome_trim", cap0=False, cap1=False)

    return mb.finalize_object(
        location_g=axle_pos_g,
        weld_dist=0.001,
        smooth_angle_deg=52.0,
        bake_ao=True,
        ao_height_m=radius * 2.0,
        ao_min=0.84,
    )


# ---------------------------------------------------------------------------
# 1. traffic_vn_motorbike.glb & 8. prop_vn_motorbike_row.glb
# ---------------------------------------------------------------------------

def _build_motorbike_parts(
    wheel_segs: int = 16,
    tube_segs: int = 6,
    paint_tint_rgb=None,
    steer_yaw_deg: float = 0.0,
    as_merged_row_bike: bool = False,
):
    """Build authentic Vietnamese scooter/commuter motorbike geometry.

    Returns list of Blender objects: [Body, Handlebar, Wheel_F, Wheel_R]
    (all ground-flush at Y=0.000, W ~0.72 m, H ~1.12 m, L ~1.92 m).
    """
    r_w = 0.255
    zf = -0.64
    zr = +0.62
    steer_pivot = (0.0, 0.84, -0.46)

    # --- Wheels ---
    wf = build_wheel_object("Wheel_F", (0.0, r_w, zf), r_w, 0.092, 0, segs=wheel_segs, is_moto=True, spokes=5)
    wr = build_wheel_object("Wheel_R", (0.0, r_w, zr), r_w, 0.105, 0, segs=wheel_segs, is_moto=True, spokes=5)

    # --- Handlebar + Fork + Front Fender (in local coordinates around steer_pivot) ---
    hb = MeshBuilder("Handlebar")
    px, py, pz = steer_pivot

    def L(gx, gy, gz):
        return (gx - px, gy - py, gz - pz)

    # Twin front chrome fork stanchions + lower sliders hugging front axle
    for sx in (-0.072, 0.072):
        hb.add_cylinder_g(L(sx, 0.80, -0.47), L(sx, 0.50, -0.56), 0.017, 0.018, tube_segs, "mat_veh_chrome_trim")
        hb.add_cylinder_g(L(sx, 0.51, -0.56), L(sx, r_w, zf), 0.024, 0.022, tube_segs, "mat_veh_dark_trim")
    # Steering stem yoke
    hb.add_box_g(L(0.0, 0.78, -0.47), (0.17, 0.04, 0.06), "mat_veh_dark_trim")

    # Curved aerodynamic front mudguard / fender hugging Wheel_F
    fend_grid = []
    fend_angles = [math.radians(a) for a in (-52, -20, 12, 42, 68)]
    for th in fend_angles:
        rf = r_w + 0.042
        cy_f = r_w + rf * math.cos(th)
        cz_f = zf - rf * math.sin(th)
        row = []
        for u in (-1.0, -0.45, 0.45, 1.0):
            wx = 0.070 * u
            dy_arch = -0.024 * (u * u)
            row.append(L(wx, cy_f + dy_arch, cz_f))
        fend_grid.append(row)
    hb.add_loft_grid(fend_grid, "mat_veh_paint", flip=False)
    if not as_merged_row_bike:
        fend_in = [[(x, y - 0.012, z + 0.005) for (x, y, z) in r] for r in fend_grid]
        hb.add_loft_grid(fend_in, "mat_veh_dark_trim", flip=True)

    # Sculpted handlebar headlight cowl / fairing
    cowl_stations = [
        (-0.56, 0.93, 0.12, 0.045),
        (-0.51, 0.96, 0.20, 0.068),
        (-0.42, 0.96, 0.18, 0.052),
    ]
    cowl_segs = 6 if as_merged_row_bike else 8
    cowl_grid = []
    for cz_c, cy_c, hw_c, hh_c in cowl_stations:
        ring = []
        for s in range(cowl_segs):
            th = (2.0 * math.pi * s) / float(cowl_segs)
            ring.append(L(math.cos(th) * hw_c, cy_c + math.sin(th) * hh_c, cz_c))
        cowl_grid.append(ring)
    hb.add_loft_grid(cowl_grid, "mat_veh_paint", close_v=True, flip=False)
    # Front sculpted curved LED headlight lens & smoked instrument visor
    hb.add_box_g(L(0.0, 0.955, -0.555), (0.17, 0.095, 0.055), "mat_veh_headlight", bevel=0.0 if as_merged_row_bike else 0.018, rot_g_deg=(14.0, 0.0, 0.0))
    hb.add_box_g(L(0.0, 1.02, -0.49), (0.19, 0.065, 0.035), "mat_veh_dark_trim", rot_g_deg=(-28.0, 0.0, 0.0))

    # Swept handlebars + rubber grips + brake levers + mirrors
    for side in (-1, 1):
        hb.add_tube_path_g(
            [
                L(side * 0.14, 0.95, -0.45),
                L(side * 0.25, 0.955, -0.40),
                L(side * 0.35, 0.95, -0.35),
            ],
            0.017,
            tube_segs,
            "mat_veh_dark_trim",
        )
        if not as_merged_row_bike:
            hb.add_cylinder_g(
                L(side * 0.23, 0.94, -0.44),
                L(side * 0.33, 0.935, -0.40),
                0.006,
                0.005,
                3,
                "mat_veh_chrome_trim",
            )
        hb.add_cylinder_g(L(side * 0.17, 0.98, -0.44), L(side * 0.29, 1.09, -0.43), 0.006, 0.005, 4, "mat_veh_chrome_trim")
        hb.add_box_g(
            L(side * 0.31, 1.095, -0.425),
            (0.095, 0.062, 0.028),
            "mat_veh_dark_trim",
            rot_g_deg=(0.0, side * -12.0, side * 6.0),
        )

    hb_obj = hb.finalize_object(
        location_g=steer_pivot,
        weld_dist=0.001,
        smooth_angle_deg=48.0,
        bake_ao=True,
        ao_height_m=0.85,
        ao_min=0.82,
        paint_tint_rgb=paint_tint_rgb,
    )

    # --- Main Scooter Body ---
    bd = MeshBuilder("Body")

    # 1. Curved swept front legshield apron (sleek raked Vietnamese commuter scooter nose!)
    leg_stations = [
        (0.22, -0.37, -0.22, 0.155, 0.040),
        (0.42, -0.49, -0.28, 0.215, 0.080),
        (0.66, -0.57, -0.35, 0.225, 0.095),
        (0.84, -0.55, -0.40, 0.185, 0.075),
        (0.92, -0.49, -0.42, 0.135, 0.042),
    ]
    leg_us = (-1.0, -0.45, 0.45, 1.0) if as_merged_row_bike else (-1.0, -0.55, 0.0, 0.55, 1.0)
    leg_out = []
    leg_in = []
    for y_l, zf_l, zb_l, hw_l, bow in leg_stations:
        row_o = []
        row_i = []
        for u in leg_us:
            x_p = u * hw_l
            z_o = zf_l + bow * (u * u)
            z_i = zb_l + 0.025 * (u * u)
            row_o.append((x_p, y_l, z_o))
            row_i.append((x_p * 0.90, y_l, z_i))
        leg_out.append(row_o)
        leg_in.append(row_i)
    bd.add_loft_grid(leg_out, "mat_veh_paint", flip=True)
    bd.add_loft_grid(leg_in, "mat_veh_dark_trim", flip=False)
    for side_idx in (0, -1):
        side_grid = [[leg_out[i][side_idx], leg_in[i][side_idx]] for i in range(len(leg_stations))]
        bd.add_loft_grid(side_grid, "mat_veh_paint", flip=(side_idx == 0))
    bd.add_loft_grid([leg_out[-1], leg_in[-1]], "mat_veh_dark_trim", flip=True)
    bd.add_loft_grid([leg_out[0], leg_in[0]], "mat_veh_dark_trim", flip=False)
    # Front chrome V-crest accent + sleek lower nose intake trim
    bd.add_box_g((0.0, 0.66, -0.578), (0.085, 0.16, 0.024), "mat_veh_chrome_trim", rot_g_deg=(-14.0, 0.0, 0.0))
    for side in (-1, 1):
        bd.add_box_g((side * 0.125, 0.72, -0.535), (0.045, 0.085, 0.024), "mat_veh_headlight", rot_g_deg=(-10.0, side * -28.0, 0.0))

    # 2. Step-through flat floorboard + sculpted painted side lower sills (seamless blend!)
    bd.add_box_g((0.0, 0.225, -0.06), (0.37, 0.065, 0.46), "mat_veh_dark_trim")
    bd.add_box_g((0.0, 0.165, -0.02), (0.32, 0.075, 0.56), "mat_veh_paint")

    # 3. Swept sculpted rear body fairings (smooth nose blending cleanly down into floorboard!)
    rear_stations = [
        (-0.18, 0.21, 0.34, 0.14, 0.16, 0.14),
        (-0.02, 0.22, 0.58, 0.15, 0.195, 0.16),
        (0.24, 0.28, 0.69, 0.15, 0.23, 0.18),
        (0.58, 0.41, 0.75, 0.125, 0.21, 0.165),
        (0.84, 0.58, 0.78, 0.07, 0.125, 0.095),
        (0.93, 0.65, 0.77, 0.045, 0.075, 0.055),
    ]
    rear_ring_grid = []
    for rz, yb, yt, wb, wm, wt in rear_stations:
        ym = 0.5 * (yb + yt)
        if as_merged_row_bike:
            ring = [
                (0.0, yb, rz),
                (wm, ym, rz),
                (wt, yt - 0.015, rz),
                (-wt, yt - 0.015, rz),
                (-wm, ym, rz),
            ]
        else:
            ring = [
                (0.0, yb, rz),
                (wb, yb + 0.03, rz),
                (wm, ym, rz),
                (wt, yt - 0.02, rz),
                (0.0, yt, rz),
                (-wt, yt - 0.02, rz),
                (-wm, ym, rz),
                (-wb, yb + 0.03, rz),
            ]
        rear_ring_grid.append(ring)
    bd.add_loft_grid(rear_ring_grid, "mat_veh_paint", close_v=True, flip=False)
    bd.add_poly_g(rear_ring_grid[-1], "mat_veh_dark_trim", flip=False)
    bd.add_poly_g(rear_ring_grid[0], "mat_veh_paint", flip=True)

    # 4. Contoured two-tier sculpted leather dual seat
    seat_stations = [
        (-0.08, 0.61, 0.71, 0.115),
        (0.18, 0.66, 0.765, 0.165),
        (0.54, 0.73, 0.835, 0.165),
        (0.82, 0.76, 0.825, 0.115),
    ]
    seat_grid = []
    for sz, syb, syt, sw in seat_stations:
        sym = 0.5 * (syb + syt)
        if as_merged_row_bike:
            ring = [
                (-sw * 0.85, syb, sz),
                (sw * 0.85, syb, sz),
                (sw, sym, sz),
                (0.0, syt, sz),
                (-sw, sym, sz),
            ]
        else:
            ring = [
                (0.0, syb, sz),
                (sw * 0.88, syb + 0.01, sz),
                (sw, sym, sz),
                (sw * 0.76, syt - 0.015, sz),
                (0.0, syt, sz),
                (-sw * 0.76, syt - 0.015, sz),
                (-sw, sym, sz),
                (-sw * 0.88, syb + 0.01, sz),
            ]
        seat_grid.append(ring)
    bd.add_loft_grid(seat_grid, "mat_veh_dark_trim", close_v=True, flip=False)
    bd.add_poly_g(seat_grid[0], "mat_veh_dark_trim", flip=True)
    bd.add_poly_g(seat_grid[-1], "mat_veh_dark_trim", flip=False)

    # 5. Curved chrome rear passenger grab rail
    bd.add_tube_path_g(
        [
            (-0.14, 0.75, 0.62),
            (-0.15, 0.81, 0.80),
            (0.0, 0.835, 0.94),
            (0.15, 0.81, 0.80),
            (0.14, 0.75, 0.62),
        ],
        0.015,
        tube_segs,
        "mat_veh_chrome_trim",
        cap_ends=True,
    )

    # 6. Ruby-red taillight + rear fender + authentic VN white motorbike plate
    bd.add_box_g((0.0, 0.715, 0.925), (0.145, 0.075, 0.045), "mat_veh_taillight", rot_g_deg=(-12.0, 0.0, 0.0))
    bd.add_box_g((0.0, 0.51, 0.865), (0.14, 0.24, 0.032), "mat_veh_dark_trim", rot_g_deg=(-26.0, 0.0, 0.0))
    bd.add_box_g((0.0, 0.50, 0.895), (0.185, 0.135, 0.014), "mat_veh_plate_white", rot_g_deg=(-26.0, 0.0, 0.0))

    # 7. Exhaust muffler (+X right side) with chrome heat shield + CVT case (-X left side) + rear shock
    bd.add_cylinder_g((0.11, 0.22, 0.24), (0.17, 0.36, 0.76), 0.052, 0.062, max(5, tube_segs), "mat_veh_dark_trim")
    bd.add_box_g((0.205, 0.31, 0.55), (0.022, 0.072, 0.34), "mat_veh_chrome_trim", rot_g_deg=(15.0, 6.0, 0.0))
    bd.add_box_g((-0.125, 0.265, 0.44), (0.085, 0.135, 0.44), "mat_veh_dark_trim")
    bd.add_cylinder_g((-0.11, 0.56, 0.54), (-0.11, 0.30, 0.62), 0.024, 0.024, tube_segs, "mat_veh_chrome_trim")

    # 8. Side kickstand extending down-left
    bd.add_cylinder_g((-0.13, 0.20, 0.12), (-0.24, 0.015, 0.24), 0.012, 0.010, 4, "mat_veh_dark_trim")

    # 9. QA-V0215-P2-03: Slim baked +0 DC under-chassis ground-contact AO quad (standalone Base traffic only)
    if not as_merged_row_bike:
        bd.add_under_chassis_ao_quad(half_w=0.22, z0=-0.74, z1=0.76, y=0.018)

    body_obj = bd.finalize_object(
        location_g=(0.0, 0.0, 0.0),
        weld_dist=0.001,
        smooth_angle_deg=48.0,
        bake_ao=True,
        ao_height_m=0.65,
        ao_min=0.82,
        paint_tint_rgb=paint_tint_rgb,
    )

    if abs(steer_yaw_deg) > 1e-4:
        # Rotate Handlebar around steering stem axis (tilted ~20 deg backward in Y-Z)
        hb_obj.rotation_euler = Euler((0.0, 0.0, math.radians(steer_yaw_deg)), "XYZ")

    return [body_obj, hb_obj, wf, wr]


def build_traffic_motorbike():
    clear_scene()
    objs = _build_motorbike_parts(wheel_segs=14, tube_segs=5)
    return objs


def build_prop_motorbike_row():
    """Rebuild prop_vn_motorbike_row.glb as 3 sleek parked VN motorbikes side-by-side."""
    clear_scene()
    # 3 distinct authentic Vietnamese scooter colors baked into COLOR_0 on mat_veh_paint!
    bike_configs = [
        # (x_off, z_off, yaw_deg, lean_roll_deg, steer_deg, paint_tint_rgb)
        (-1.04, -0.05, +7.0, +7.5, +20.0, (0.76, 0.14, 0.14)),   # Crimson red
        (+0.02, +0.06, -4.5, +6.5, +15.0, (0.86, 0.87, 0.88)),   # Pearl silver-white
        (+1.04, -0.04, +5.5, +8.0, +24.0, (0.16, 0.30, 0.58)),   # Midnight metallic blue
    ]
    all_parts = []
    for idx, (x_off, z_off, yaw_d, lean_d, steer_d, tint) in enumerate(bike_configs):
        parts = _build_motorbike_parts(
            wheel_segs=10,
            tube_segs=4,
            paint_tint_rgb=tint,
            steer_yaw_deg=steer_d,
            as_merged_row_bike=True,
        )
        bpy.context.view_layer.update()
        # Apply lean (roll around Blender Y / Godot Z) and yaw (around Blender Z / Godot Y) to each bike as a unit
        rot_lean = Matrix.Rotation(math.radians(lean_d), 4, "Y")
        rot_yaw = Matrix.Rotation(math.radians(yaw_d), 4, "Z")
        mat_xform = Matrix.Translation(g2b(x_off, 0.0, z_off)) @ rot_yaw @ rot_lean

        # Find min world Z (Godot Y) after transform so each bike touches ground Y=0.000 flush!
        min_z = 999.0
        for p in parts:
            mw = mat_xform @ p.matrix_world
            for v in p.data.vertices:
                wz = (mw @ v.co).z
                if wz < min_z:
                    min_z = wz
        lift = Matrix.Translation(Vector((0.0, 0.0, -min_z)))
        for p in parts:
            p.matrix_world = lift @ mat_xform @ p.matrix_world
            all_parts.append(p)

    # Join all 3 bikes into one clean static prop mesh (preserving COLOR_0 & custom split normals!)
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
# 2. traffic_vn_sedan.glb (Curved 3-box Vietnamese C-segment sedan)
# ---------------------------------------------------------------------------

def build_traffic_sedan():
    clear_scene()
    r_w = 0.32
    zf, zr = -1.36, +1.32
    x_trk = 0.77

    # 4 Exact-pivot wheels
    w_fl = build_wheel_object("Wheel_FL", (-x_trk, r_w, zf), r_w, 0.215, -1, segs=14, spokes=5)
    w_fr = build_wheel_object("Wheel_FR", (+x_trk, r_w, zf), r_w, 0.215, +1, segs=14, spokes=5)
    w_rl = build_wheel_object("Wheel_RL", (-x_trk, r_w, zr), r_w, 0.215, -1, segs=14, spokes=5)
    w_rr = build_wheel_object("Wheel_RR", (+x_trk, r_w, zr), r_w, 0.215, +1, segs=14, spokes=5)

    bd = MeshBuilder("Body")
    hw_body = 0.90
    y_bot = 0.22
    y_belt = 0.90
    z_front = -2.275
    z_rear = +2.275

    def sedan_x(y: float, z: float) -> float:
        # Smooth plan-view taper at nose & tail + gentle vertical tumblehome
        if z < -1.55:
            t = max(0.0, min(1.0, (-1.55 - z) / (-1.55 - z_front)))
            plan = 1.0 - 0.14 * (t * t)
        elif z > 1.50:
            t = max(0.0, min(1.0, (z - 1.50) / (z_rear - 1.50)))
            plan = 1.0 - 0.12 * (t * t)
        else:
            plan = 1.0
        # Slight rocker tuck-in below y=0.45, subtle shoulder fullness at y=0.72
        if y < 0.45:
            t_r = (0.45 - y) / 0.23
            vert = 1.0 - 0.06 * (t_r * t_r)
        else:
            t_u = (y - 0.65) / 0.35
            vert = 1.0 - 0.03 * max(0.0, t_u)
        return hw_body * plan * vert

    # 1. Sculpted Left & Right lower body sides following smooth curved hood & trunk fender contour!
    z_side_f = z_front + 0.20
    z_side_r = z_rear - 0.18

    def sedan_y_top(z: float) -> float:
        if z < -1.04:
            t = max(0.0, min(1.0, (-1.04 - z) / (-1.04 - z_side_f)))
            # Smooth quadratic automotive hood drop: y_belt (0.90) -> nose fender crest (0.72)
            return y_belt - 0.18 * (t ** 1.45)
        if z > 1.66:
            t = max(0.0, min(1.0, (z - 1.66) / (z_side_r - 1.66)))
            return 0.935 - 0.075 * (t ** 1.35)
        if z > 1.15:
            t = (z - 1.15) / (1.66 - 1.15)
            return y_belt + 0.035 * t
        return y_belt

    arches = [(zf, r_w, r_w + 0.054), (zr, r_w, r_w + 0.054)]
    for side in (-1, 1):
        bd.add_wheel_arch_band_side(
            side=side,
            x_outer_fn=sedan_x,
            y_bot=y_bot,
            y_top=sedan_y_top,
            z_stations=[z_side_f, z_side_r],
            wheel_arches=arches,
            mat_body="mat_veh_paint",
            mat_liner="mat_veh_dark_trim",
            mat_flare="mat_veh_paint",
            liner_depth=0.32,
            flare_proud=0.020,
            flare_thick=0.040,
        )

    # 2. Curved Front Hood + Bumper Nose Wrap (exact vertex match with sedan_y_top(z) — ZERO fender horn!)
    xs_u = (-1.0, -0.76, -0.38, 0.0, 0.38, 0.76, 1.0)
    front_bumper_prof = [
        (z_front + 0.02, y_bot, z_side_f - (z_front + 0.02), 0.00),
        (z_front - 0.02, 0.48, z_side_f - (z_front - 0.02), 0.010),
        (z_front + 0.04, sedan_y_top(z_side_f), z_side_f - (z_front + 0.04), 0.022),
    ]
    fb_grid = []
    for zc, yc, bow, cr in front_bumper_prof:
        hw = sedan_x(yc, z_side_f)
        fb_grid.append([(u * hw, yc + cr * (1.0 - u * u), zc + bow * (u * u)) for u in xs_u])
    bd.add_loft_grid(fb_grid, "mat_veh_paint", flip=False)

    # Smooth sloping hood deck sharing exact side contour (sedan_x, sedan_y_top) at u=+-1!
    hood_zs = [z_side_f, -1.80, -1.42, -1.04]
    hood_bows = [z_side_f - (z_front + 0.04), 0.08, 0.04, 0.02]
    hood_crowns = [0.022, 0.036, 0.036, 0.026]
    hood_grid = []
    for z_edge, bow, cr in zip(hood_zs, hood_bows, hood_crowns):
        y_edge = sedan_y_top(z_edge)
        hw = sedan_x(y_edge, z_edge)
        zc = z_edge - bow
        hood_grid.append([(u * hw, y_edge + cr * (1.0 - u * u), zc + bow * (u * u)) for u in xs_u])
    bd.add_loft_grid(hood_grid, "mat_veh_paint", flip=False)

    # 3. Sculpted Greenhouse (Recessed Windshield + Curved Crowned Roof + Recessed Rear Glass + Side Glass & Pillars!)
    roof_stations = [
        (-0.34, 1.40, 0.65, 0.045, 0.06),
        (0.18, 1.435, 0.66, 0.050, 0.02),
        (0.74, 1.415, 0.64, 0.045, -0.02),
        (1.06, 1.375, 0.61, 0.035, -0.05),
    ]
    roof_grid = []
    for zc, yc, hw_r, cr, bow in roof_stations:
        row = []
        for u in (-1.0, -0.55, 0.0, 0.55, 1.0):
            row.append((u * hw_r, yc + cr * (1.0 - u * u), zc + bow * (u * u)))
        roof_grid.append(row)
    bd.add_loft_grid(roof_grid, "mat_veh_paint", flip=False)

    # Windshield glass (curved between cowl z=-1.04 and roof front z=-0.34)
    ws_grid = []
    for t in (0.0, 0.5, 1.0):
        zc = -1.04 + (-0.34 - (-1.04)) * t
        yc = 0.895 + (1.40 - 0.895) * t
        hw_w = 0.83 + (0.63 - 0.83) * t
        bow = 0.065 * (1.0 - 0.25 * t)
        cr = 0.032
        row = [(u * hw_w, yc + cr * (1.0 - u * u), zc + bow * (u * u)) for u in (-1.0, -0.5, 0.0, 0.5, 1.0)]
        ws_grid.append(row)
    bd.add_loft_grid(ws_grid, "mat_veh_glass", flip=False)

    # Rear glass (sloped between roof rear z=1.06 and trunk front z=1.66)
    rg_grid = []
    for t in (0.0, 0.5, 1.0):
        zc = 1.06 + (1.66 - 1.06) * t
        yc = 1.375 + (0.935 - 1.375) * t
        hw_w = 0.60 + (0.81 - 0.60) * t
        bow = -0.055
        cr = 0.025
        row = [(u * hw_w, yc + cr * (1.0 - u * u), zc + bow * (u * u)) for u in (-1.0, -0.5, 0.0, 0.5, 1.0)]
        rg_grid.append(row)
    bd.add_loft_grid(rg_grid, "mat_veh_glass", flip=False)

    # Rear trunk deck + watertight curved rear bumper sharing exact (sedan_x, sedan_y_top) contour!
    trunk_top_zs = [1.66, 1.90, z_side_r]
    trunk_top_bows = [-0.04, -0.08, z_side_r - (z_rear - 0.04)]
    trunk_top_crowns = [0.024, 0.020, 0.015]
    trunk_grid = []
    for z_edge, bow, cr in zip(trunk_top_zs, trunk_top_bows, trunk_top_crowns):
        y_edge = sedan_y_top(z_edge)
        hw = sedan_x(y_edge, z_edge)
        zc = z_edge - bow
        trunk_grid.append([(u * hw, y_edge + cr * (1.0 - u * u), zc + bow * (u * u)) for u in xs_u])
    # Drop rear trunk face down to curved rear bumper bottom
    for zc, yc, cr in ((z_rear, 0.54, 0.010), (z_rear - 0.04, y_bot, 0.000)):
        bow = z_side_r - zc
        hw = sedan_x(yc, z_side_r)
        trunk_grid.append([(u * hw, yc + cr * (1.0 - u * u), zc + bow * (u * u)) for u in xs_u])
    bd.add_loft_grid(trunk_grid, "mat_veh_paint", flip=False)

    # Side greenhouse: recessed dark reflective glass tucked cleanly inside beltline + sculpted A/B/C pillars
    for side in (-1, 1):
        sg_bot = [
            (side * 0.855, y_belt - 0.02, -0.96),
            (side * 0.865, y_belt - 0.02, +0.16),
            (side * 0.845, y_belt - 0.01, +1.28),
            (side * 0.820, 0.920, +1.64),
        ]
        sg_top = [
            (side * 0.640, 1.385, -0.32),
            (side * 0.650, 1.420, +0.18),
            (side * 0.630, 1.400, +0.76),
            (side * 0.600, 1.365, +1.05),
        ]
        bd.add_loft_grid([sg_bot, sg_top], "mat_veh_glass", flip=(side > 0))

        # Sculpted A-pillar (painted)
        bd.add_tube_path_g(
            [(side * 0.85, y_belt - 0.01, -1.03), (side * 0.75, 1.15, -0.68), (side * 0.65, 1.40, -0.34)],
            0.036,
            5,
            "mat_veh_paint",
        )
        # Roof side cant rail (painted)
        bd.add_tube_path_g(
            [(side * 0.65, 1.40, -0.34), (side * 0.66, 1.435, 0.18), (side * 0.64, 1.415, 0.74), (side * 0.61, 1.375, 1.06)],
            0.034,
            5,
            "mat_veh_paint",
        )
        # C-pillar sail panel (painted)
        cp_grid = [
            [(side * 0.61, 1.37, 1.04), (side * 0.63, 1.39, 0.88)],
            [(side * 0.81, 0.94, 1.65), (side * 0.84, 0.91, 1.34)],
        ]
        bd.add_loft_grid(cp_grid, "mat_veh_paint", flip=(side < 0))
        # Dark glossy B-pillar divider + chrome beltline trim strip
        bd.add_box_g((side * 0.75, 1.16, 0.14), (0.032, 0.49, 0.085), "mat_veh_dark_trim", rot_g_deg=(0.0, 0.0, side * 19.0))
        bd.add_box_g((side * 0.865, y_belt + 0.005, 0.24), (0.025, 0.024, 2.38), "mat_veh_chrome_trim")
        # Flush painted door handles (front + rear)
        for hz in (-0.12, 0.78):
            bd.add_box_g((side * 0.905, 0.80, hz), (0.032, 0.034, 0.16), "mat_veh_chrome_trim")
        # Aerodynamic wing mirror (stalk + sculpted mirror housing)
        bd.add_cylinder_g((side * 0.84, 0.90, -0.78), (side * 0.91, 0.96, -0.74), 0.018, 0.016, 4, "mat_veh_dark_trim")
        bd.add_box_g((side * 0.93, 0.97, -0.73), (0.12, 0.09, 0.085), "mat_veh_paint", bevel=0.022, rot_g_deg=(0.0, side * -12.0, 0.0))

    # 4. Solid dark underbody chassis pan + lower rocker skirt + rear diffuser + exhaust tip
    bd.add_box_g((0.0, y_bot + 0.02, 0.0), (1.36, 0.08, 4.10), "mat_veh_dark_trim")
    bd.add_box_g((0.0, 0.28, z_rear - 0.03), (1.36, 0.12, 0.12), "mat_veh_dark_trim")
    bd.add_cylinder_g((0.46, 0.24, z_rear - 0.15), (0.46, 0.24, z_rear + 0.02), 0.038, 0.038, 8, "mat_veh_chrome_trim")

    # 5. Front Radiator Grille + Chrome Slats + Lower Air Dam + Wrap-Around LED Headlights & Taillights
    bd.add_box_g((0.0, 0.56, z_front - 0.01), (0.86, 0.22, 0.07), "mat_veh_dark_trim")
    for gy in (0.50, 0.56, 0.62):
        bd.add_box_g((0.0, gy, z_front - 0.035), (0.82, 0.018, 0.025), "mat_veh_chrome_trim")
    bd.add_box_g((0.0, 0.34, z_front + 0.01), (1.14, 0.12, 0.07), "mat_veh_dark_trim")

    for side in (-1, 1):
        # Swept wrap-around LED headlamp seated flush into curved front fender corner
        bd.add_box_g(
            (side * 0.59, 0.65, z_front + 0.11),
            (0.36, 0.105, 0.13),
            "mat_veh_headlight",
            bevel=0.022,
            rot_g_deg=(4.0, side * -20.0, side * 3.0),
        )
        # Wrap-around ruby LED tail lamp seated flush into rear quarter corner
        bd.add_box_g(
            (side * 0.61, 0.77, z_rear - 0.09),
            (0.36, 0.11, 0.12),
            "mat_veh_taillight",
            bevel=0.020,
            rot_g_deg=(0.0, side * 18.0, 0.0),
        )
    # Shark-fin roof antenna
    bd.add_box_g((0.0, 1.46, 0.72), (0.04, 0.065, 0.16), "mat_veh_paint", rot_g_deg=(14.0, 0.0, 0.0))

    # 6. Authentic Brand-Free Vietnamese White License Plates (Front + Rear)
    bd.add_box_g((0.0, 0.42, z_front - 0.035), (0.47, 0.11, 0.018), "mat_veh_plate_white")
    bd.add_box_g((0.0, 0.62, z_rear + 0.015), (0.33, 0.165, 0.018), "mat_veh_plate_white")

    # 7. QA-V0215-P2-03: Baked +0 DC under-chassis ground-contact AO quad (~83% W x ~87% L, wheels 100% clear)
    bd.add_under_chassis_ao_quad(half_w=0.75, z0=-1.98, z1=1.98, y=0.018)

    body_obj = bd.finalize_object(
        location_g=(0.0, 0.0, 0.0),
        weld_dist=0.0015,
        smooth_angle_deg=44.0,
        bake_ao=True,
        ao_height_m=0.65,
        ao_min=0.80,
    )
    return [body_obj, w_fl, w_fr, w_rl, w_rr]


# ---------------------------------------------------------------------------
# 3. traffic_vn_suv_pickup.glb (Vietnamese Double-Cab Pickup / High-Clearance SUV)
# ---------------------------------------------------------------------------

def build_traffic_suv_pickup():
    clear_scene()
    r_w = 0.40
    zf, zr = -1.62, +1.52
    x_trk = 0.82

    w_fl = build_wheel_object("Wheel_FL", (-x_trk, r_w, zf), r_w, 0.255, -1, segs=14, spokes=5)
    w_fr = build_wheel_object("Wheel_FR", (+x_trk, r_w, zf), r_w, 0.255, +1, segs=14, spokes=5)
    w_rl = build_wheel_object("Wheel_RL", (-x_trk, r_w, zr), r_w, 0.255, -1, segs=14, spokes=5)
    w_rr = build_wheel_object("Wheel_RR", (+x_trk, r_w, zr), r_w, 0.255, +1, segs=14, spokes=5)

    bd = MeshBuilder("Body")
    hw_body = 0.93
    y_bot = 0.36
    y_belt = 1.14
    z_front = -2.62
    z_rear = +2.62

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

    # 1. Sculpted high-clearance side panels following smooth pickup hood contour (ZERO fender horn!)
    z_side_f = z_front + 0.16
    z_side_r = z_rear - 0.06

    def pickup_y_top(z: float) -> float:
        if z < -1.12:
            t = max(0.0, min(1.0, (-1.12 - z) / (-1.12 - z_side_f)))
            return y_belt - 0.10 * (t ** 1.45)
        return y_belt

    arches = [(zf, r_w, r_w + 0.080), (zr, r_w, r_w + 0.080)]
    for side in (-1, 1):
        bd.add_wheel_arch_band_side(
            side=side,
            x_outer_fn=pickup_x,
            y_bot=y_bot,
            y_top=pickup_y_top,
            z_stations=[z_side_f, z_side_r],
            wheel_arches=arches,
            mat_body="mat_veh_paint",
            mat_liner="mat_veh_dark_trim",
            mat_flare="mat_veh_dark_trim",
            liner_depth=0.38,
            flare_proud=0.055,
            flare_thick=0.072,
        )

    # 2. Muscular Sculpted Hood + Watertight Tall Upright Front Nose sharing exact pickup_y_top(z)!
    xs_u = (-1.0, -0.76, -0.38, 0.0, 0.38, 0.76, 1.0)
    nose_prof = [
        (z_front + 0.01, y_bot, z_side_f - (z_front + 0.01), 0.00),
        (z_front - 0.02, 0.74, z_side_f - (z_front - 0.02), 0.015),
        (z_front + 0.02, pickup_y_top(z_side_f), z_side_f - (z_front + 0.02), 0.025),
    ]
    nose_grid = []
    for zc, yc, bow, cr in nose_prof:
        hw = pickup_x(yc, z_side_f)
        nose_grid.append([(u * hw, yc + cr * (1.0 - u * u), zc + bow * (u * u)) for u in xs_u])
    bd.add_loft_grid(nose_grid, "mat_veh_paint", flip=False)

    hood_zs = [z_side_f, -2.10, -1.60, -1.12]
    hood_bows = [z_side_f - (z_front + 0.02), 0.07, 0.04, 0.02]
    hood_crowns = [0.025, 0.040, 0.042, 0.030]
    hood_grid = []
    for z_edge, bow, cr in zip(hood_zs, hood_bows, hood_crowns):
        y_edge = pickup_y_top(z_edge)
        hw = pickup_x(y_edge, z_edge)
        zc = z_edge - bow
        hood_grid.append([(u * hw, y_edge + cr * (1.0 - u * u), zc + bow * (u * u)) for u in xs_u])
    bd.add_loft_grid(hood_grid, "mat_veh_paint", flip=False)

    # 3. Double-Cab Greenhouse (z = -1.12 .. +0.86, roof height 1.78 m + roof rails -> 1.84 m!)
    roof_stations = [
        (-0.50, 1.73, 0.74, 0.045, 0.05),
        (0.15, 1.76, 0.75, 0.048, 0.01),
        (0.78, 1.74, 0.74, 0.040, -0.02),
    ]
    roof_grid = []
    for zc, yc, hw_r, cr, bow in roof_stations:
        roof_grid.append([(u * hw_r, yc + cr * (1.0 - u * u), zc + bow * (u * u)) for u in (-1.0, -0.5, 0.0, 0.5, 1.0)])
    bd.add_loft_grid(roof_grid, "mat_veh_paint", flip=False)

    # Sloped windshield glass
    ws_grid = []
    for t in (0.0, 0.5, 1.0):
        zc = -1.10 + (-0.51 - (-1.10)) * t
        yc = 1.15 + (1.72 - 1.15) * t
        hw_w = 0.85 + (0.70 - 0.85) * t
        ws_grid.append([(u * hw_w, yc + 0.028 * (1.0 - u * u), zc + 0.05 * (u * u)) for u in (-1.0, -0.5, 0.0, 0.5, 1.0)])
    bd.add_loft_grid(ws_grid, "mat_veh_glass", flip=False)

    # Upright double-cab rear bulkhead wall + rear cab glass
    bd.add_box_g((0.0, 1.44, 0.84), (1.46, 0.62, 0.08), "mat_veh_paint")
    bd.add_box_g((0.0, 1.48, 0.885), (1.18, 0.42, 0.03), "mat_veh_glass")

    # Side cab glass, A/B/C pillars, wing mirrors, side steps & roof rails
    for side in (-1, 1):
        sg_bot = [
            (side * 0.90, y_belt - 0.025, -1.04),
            (side * 0.90, y_belt - 0.025, -0.05),
            (side * 0.90, y_belt - 0.025, +0.80),
        ]
        sg_top = [
            (side * 0.73, 1.72, -0.48),
            (side * 0.74, 1.75, +0.15),
            (side * 0.73, 1.73, +0.78),
        ]
        bd.add_loft_grid([sg_bot, sg_top], "mat_veh_glass", flip=(side > 0))
        bd.add_tube_path_g(
            [(side * 0.90, y_belt, -1.10), (side * 0.74, 1.73, -0.50), (side * 0.75, 1.75, 0.15), (side * 0.74, 1.73, 0.78), (side * 0.89, y_belt, 0.85)],
            0.042,
            4,
            "mat_veh_paint",
        )
        bd.add_box_g((side * 0.81, 1.44, -0.06), (0.04, 0.58, 0.10), "mat_veh_dark_trim", rot_g_deg=(0.0, 0.0, side * 14.0))
        bd.add_tube_path_g(
            [(side * 0.60, 1.76, -0.35), (side * 0.60, 1.835, -0.22), (side * 0.60, 1.835, 0.64), (side * 0.60, 1.76, 0.74)],
            0.018,
            4,
            "mat_veh_chrome_trim",
        )
        bd.add_cylinder_g((side * 0.88, 1.18, -0.84), (side * 0.95, 1.24, -0.80), 0.020, 0.018, 4, "mat_veh_dark_trim")
        bd.add_box_g((side * 0.98, 1.26, -0.79), (0.12, 0.14, 0.09), "mat_veh_chrome_trim", bevel=0.02)
        bd.add_box_g((side * 0.95, 0.34, -0.05), (0.14, 0.055, 2.02), "mat_veh_dark_trim")
        bd.add_box_g((side * 1.01, 0.34, -0.05), (0.025, 0.032, 1.98), "mat_veh_chrome_trim")
        for hz in (-0.30, 0.45):
            bd.add_box_g((side * 0.935, 1.04, hz), (0.035, 0.038, 0.17), "mat_veh_chrome_trim")

    # 4. Open Pickup Cargo Bed (Real recessed bedliner + top bed rails + sculpted tailgate + sports rollbar!)
    z_bed0 = 0.92
    z_bed1 = z_rear - 0.08
    bd.add_box_g((0.0, 0.72, 0.5 * (z_bed0 + z_bed1)), (1.58, 0.06, z_bed1 - z_bed0), "mat_veh_dark_trim")
    bd.add_box_g((0.0, 0.94, z_bed0 + 0.04), (1.58, 0.44, 0.08), "mat_veh_dark_trim")
    for side in (-1, 1):
        bd.add_box_g((side * 0.83, 0.94, 0.5 * (z_bed0 + z_bed1)), (0.14, 0.42, z_bed1 - z_bed0), "mat_veh_dark_trim")
        bd.add_box_g((side * 0.87, y_belt + 0.02, 0.5 * (z_bed0 + z_bed1)), (0.10, 0.045, z_bed1 - z_bed0 + 0.04), "mat_veh_dark_trim")
    bd.add_box_g((0.0, 0.83, z_rear - 0.05), (1.76, 0.64, 0.11), "mat_veh_paint", bevel=0.02)
    bd.add_box_g((0.0, 1.04, z_rear + 0.01), (0.20, 0.055, 0.035), "mat_veh_dark_trim")

    # Sporty tubular steel rollbar behind cab
    bd.add_tube_path_g(
        [
            (-0.78, y_belt + 0.03, 1.04),
            (-0.72, 1.72, 1.02),
            (0.0, 1.74, 1.02),
            (0.72, 1.72, 1.02),
            (0.78, y_belt + 0.03, 1.04),
        ],
        0.034,
        5,
        "mat_veh_dark_trim",
    )
    for side in (-1, 1):
        bd.add_cylinder_g((side * 0.72, 1.70, 1.04), (side * 0.80, y_belt + 0.03, 1.62), 0.028, 0.028, 5, "mat_veh_dark_trim")

    # 5. Bold Front Grille, Rugged Bumpers, Skid Plate, Headlights, Taillights & VN White Plates
    bd.add_box_g((0.0, 0.84, z_front - 0.02), (1.02, 0.34, 0.08), "mat_veh_dark_trim")
    for gy in (0.74, 0.84, 0.94):
        bd.add_box_g((0.0, gy, z_front - 0.055), (0.96, 0.035, 0.035), "mat_veh_chrome_trim")
    bd.add_box_g((0.0, 0.50, z_front - 0.01), (1.84, 0.24, 0.16), "mat_veh_dark_trim", bevel=0.035)
    bd.add_box_g((0.0, 0.36, z_front + 0.03), (0.92, 0.12, 0.18), "mat_veh_chrome_trim", rot_g_deg=(24.0, 0.0, 0.0))
    bd.add_box_g((0.0, 0.44, z_rear + 0.04), (1.84, 0.18, 0.18), "mat_veh_chrome_trim", bevel=0.03)
    bd.add_box_g((0.0, 0.53, z_rear + 0.06), (1.20, 0.03, 0.14), "mat_veh_dark_trim")
    bd.add_box_g((0.0, 0.38, 0.0), (1.28, 0.12, 4.75), "mat_veh_dark_trim")

    for side in (-1, 1):
        bd.add_box_g((side * 0.66, 0.88, z_front + 0.09), (0.34, 0.15, 0.13), "mat_veh_headlight", bevel=0.024, rot_g_deg=(0.0, side * -16.0, 0.0))
        bd.add_box_g((side * 0.84, 0.84, z_rear - 0.03), (0.14, 0.34, 0.12), "mat_veh_taillight", bevel=0.022)

    bd.add_box_g((0.0, 0.52, z_front - 0.095), (0.47, 0.11, 0.018), "mat_veh_plate_white")
    bd.add_box_g((0.0, 0.44, z_rear + 0.135), (0.33, 0.165, 0.018), "mat_veh_plate_white")

    # QA-V0215-P2-03: Baked +0 DC under-chassis ground-contact AO quad (~84% W x ~88% L, wheels 100% clear)
    bd.add_under_chassis_ao_quad(half_w=0.78, z0=-2.30, z1=2.30, y=0.018)

    body_obj = bd.finalize_object(
        location_g=(0.0, 0.0, 0.0),
        weld_dist=0.0015,
        smooth_angle_deg=42.0,
        bake_ao=True,
        ao_height_m=0.80,
        ao_min=0.80,
    )
    return [body_obj, w_fl, w_fr, w_rl, w_rr]


# ---------------------------------------------------------------------------
# Reusable Sculpted Cab-Over Truck Cabin Helper (Box, Flatbed, Tractor)
# ---------------------------------------------------------------------------

def add_cab_over_cabin(
    bd: MeshBuilder,
    z_front: float,
    z_back: float,
    half_w: float,
    y_bot: float,
    y_roof: float,
    z_axle_front: float = None,
    r_wheel_front: float = 0.43,
    has_spoiler: bool = True,
    spoiler_top_y: float = 3.05,
    has_visor: bool = False,
    has_exhaust_stacks: bool = False,
):
    """Add a rounded beveled Vietnamese forward-control cab-over cabin with curved windshield,
    side windows, chrome slatted grille, headlights, bumper fogs, and tubular commercial mirrors."""
    cab_l = z_back - z_front
    z_mid = 0.5 * (z_front + z_back)
    y_belt = y_bot + (y_roof - y_bot) * 0.48
    xs_u = (-1.0, -0.78, -0.38, 0.0, 0.38, 0.78, 1.0)

    # Curved rounded cab shell (lower cab front-to-back with gentle forward rake & rounded corners)
    cab_front_prof = [
        # (y, z_offset_from_front, bow_z, width_scale)
        (y_bot, 0.04, 0.09, 0.96),
        (y_bot + 0.36, 0.00, 0.11, 1.00),
        (y_belt, 0.03, 0.11, 1.00),
        (y_roof - 0.14, 0.24, 0.10, 0.95),
        (y_roof, 0.38, 0.07, 0.89),
    ]
    front_grid = []
    for yp, dz, bow, ws in cab_front_prof:
        hw = half_w * ws
        row = [(u * hw, yp, z_front + dz + bow * (u * u)) for u in xs_u]
        front_grid.append(row)
    bd.add_loft_grid(front_grid, "mat_veh_paint", flip=False)

    # Cab roof + rear wall + left/right doors
    roof_grid = [
        front_grid[-1],
        [(u * half_w * 0.91, y_roof + 0.03 * (1.0 - u * u), z_mid + 0.12) for u in xs_u],
        [(u * half_w * 0.92, y_roof, z_back) for u in xs_u],
    ]
    bd.add_loft_grid(roof_grid, "mat_veh_paint", flip=False)

    # Cab rear wall
    rear_grid = [
        [(u * half_w * 0.92, y_roof, z_back) for u in xs_u],
        [(u * half_w * 0.99, y_belt, z_back) for u in xs_u],
        [(u * half_w * 0.96, y_bot, z_back) for u in xs_u],
    ]
    bd.add_loft_grid(rear_grid, "mat_veh_paint", flip=False)

    # Cab sides (left & right)
    for side in (-1, 1):
        si = 0 if side < 0 else -1
        side_grid = []
        for row_idx in range(len(front_grid)):
            p_f = front_grid[row_idx][si]
            y_r = p_f[1]
            ws = cab_front_prof[row_idx][3]
            p_m = (side * half_w * (ws + 0.01), y_r, z_mid)
            p_b = (side * half_w * (0.92 if row_idx == len(front_grid) - 1 else ws), y_r, z_back)
            side_grid.append([p_f, p_m, p_b])
        bd.add_loft_grid(side_grid, "mat_veh_paint", flip=(side < 0))

    # Recessed curved panoramic front windshield (sits cleanly proud of recessed cab cutout frame)
    ws_grid = []
    for t in (0.0, 0.5, 1.0):
        yp = (y_belt + 0.07) + (y_roof - 0.17 - (y_belt + 0.07)) * t
        zp = z_front + 0.03 + 0.20 * t
        hw_g = half_w * (0.87 - 0.04 * t)
        ws_grid.append([(u * hw_g, yp, zp + 0.095 * (u * u) - 0.018) for u in (-1.0, -0.5, 0.0, 0.5, 1.0)])
    bd.add_loft_grid(ws_grid, "mat_veh_glass", flip=False)

    # Side door windows + black surround + step recess + vertical chrome/black commercial mirror arms!
    for side in (-1, 1):
        bd.add_box_g(
            (side * (half_w * 0.985), y_belt + (y_roof - y_belt) * 0.44, z_front + cab_l * 0.46),
            (0.03, (y_roof - y_belt) * 0.62, cab_l * 0.54),
            "mat_veh_glass",
            rot_g_deg=(0.0, 0.0, side * 4.5),
        )
        bd.add_box_g((side * (half_w + 0.01), y_belt - 0.14, z_back - 0.28), (0.035, 0.045, 0.16), "mat_veh_dark_trim")
        bd.add_box_g((side * (half_w * 0.97), y_bot + 0.12, z_front + cab_l * 0.46), (0.06, 0.14, 0.42), "mat_veh_dark_trim")
        # Compact authentic commercial mirror arm (+0.11 m outboard)
        bd.add_tube_path_g(
            [
                (side * half_w * 0.96, y_roof - 0.16, z_front + 0.32),
                (side * (half_w + 0.11), y_roof - 0.14, z_front + 0.20),
                (side * (half_w + 0.11), y_belt + 0.10, z_front + 0.20),
                (side * half_w * 0.98, y_belt + 0.06, z_front + 0.30),
            ],
            0.013,
            4,
            "mat_veh_dark_trim",
        )
        bd.add_box_g((side * (half_w + 0.12), y_belt + 0.42, z_front + 0.20), (0.07, 0.34, 0.13), "mat_veh_dark_trim", bevel=0.015)

    # Heavy commercial front bumper + radiator grille with chrome slats + twin headlamps
    bd.add_box_g((0.0, y_bot + 0.18, z_front - 0.02), (half_w * 1.98, 0.34, 0.22), "mat_veh_dark_trim", bevel=0.035)
    bd.add_box_g((0.0, y_bot + 0.56, z_front - 0.015), (half_w * 1.48, 0.34, 0.07), "mat_veh_dark_trim")
    for gy in (y_bot + 0.46, y_bot + 0.56, y_bot + 0.66):
        bd.add_box_g((0.0, gy, z_front - 0.048), (half_w * 1.40, 0.026, 0.025), "mat_veh_chrome_trim")
    for side in (-1, 1):
        bd.add_box_g((side * half_w * 0.78, y_bot + 0.22, z_front - 0.095), (0.30, 0.14, 0.08), "mat_veh_headlight")
        bd.add_box_g((side * half_w * 0.76, y_bot + 0.08, z_front - 0.115), (0.16, 0.07, 0.05), "mat_veh_headlight")
        bd.add_cylinder_g((side * 0.25, y_belt + 0.08, z_front + 0.01), (side * 0.25 + 0.38, y_belt + 0.36, z_front + 0.08), 0.010, 0.008, 3, "mat_veh_dark_trim")
        # Sculpted curved front wheel-arch fender flare + lower cab mudguard hugging front tire!
        if z_axle_front is not None:
            ra = r_wheel_front + 0.075
            arch_pts_in = []
            arch_pts_out = []
            for k in range(7):
                th = math.pi - (math.pi * k / 6.0)
                zp = z_axle_front + ra * math.cos(th)
                yp = max(r_wheel_front * 0.62, r_wheel_front + ra * math.sin(th))
                arch_pts_in.append((side * (half_w * 0.74), yp, zp))
                arch_pts_out.append((side * (half_w + 0.045), yp, zp))
            bd.add_loft_grid([arch_pts_in, arch_pts_out], "mat_veh_dark_trim", flip=(side < 0))
            # Outer lip drop
            arch_lip = [(side * (half_w + 0.045), p[1] - 0.055, p[2]) for p in arch_pts_out]
            bd.add_loft_grid([arch_pts_out, arch_lip], "mat_veh_dark_trim", flip=(side < 0))

    # Optional external sun visor
    if has_visor:
        bd.add_box_g((0.0, y_roof - 0.08, z_front + 0.14), (half_w * 1.88, 0.12, 0.24), "mat_veh_dark_trim", rot_g_deg=(18.0, 0.0, 0.0))

    # Optional sculpted aerodynamic roof wind deflector fairing (fully watertight side cheeks!)
    if has_spoiler and spoiler_top_y > y_roof + 0.12:
        sp_grid = [
            [(u * half_w * 0.86, y_roof - 0.015, z_front + 0.42 + 0.08 * u * u) for u in (-1.0, -0.5, 0.0, 0.5, 1.0)],
            [(u * half_w * 0.89, 0.5 * (y_roof + spoiler_top_y) + 0.03, z_mid + 0.16) for u in (-1.0, -0.5, 0.0, 0.5, 1.0)],
            [(u * half_w * 0.90, spoiler_top_y, z_back - 0.04) for u in (-1.0, -0.5, 0.0, 0.5, 1.0)],
        ]
        bd.add_loft_grid(sp_grid, "mat_veh_paint", flip=False)
        # Close left & right side cheeks cleanly along all 3 curved spoiler points down to roof!
        for side_idx, side in ((0, -1), (-1, 1)):
            p0 = sp_grid[0][side_idx]
            p1 = sp_grid[1][side_idx]
            p2 = sp_grid[2][side_idx]
            b1 = (p1[0], y_roof - 0.015, p1[2])
            b2 = (p2[0], y_roof - 0.015, p2[2])
            bd.add_tri_g(p0, p1, b1, "mat_veh_paint", flip=(side > 0))
            bd.add_quad_g(p1, p2, b2, b1, "mat_veh_paint", flip=(side > 0))
        bd.add_quad_g(
            sp_grid[2][0], sp_grid[2][-1],
            (sp_grid[2][-1][0], y_roof - 0.015, z_back - 0.04), (sp_grid[2][0][0], y_roof - 0.015, z_back - 0.04),
            "mat_veh_dark_trim", flip=True,
        )

    # Optional twin vertical chrome exhaust stacks behind semi tractor cab
    if has_exhaust_stacks:
        for side in (-1, 1):
            bd.add_cylinder_g((side * (half_w * 0.82), y_bot + 0.30, z_back + 0.10), (side * (half_w * 0.82), spoiler_top_y - 0.12, z_back + 0.10), 0.056, 0.052, 6, "mat_veh_chrome_trim")

    # Yellow Commercial VN Front Plate
    bd.add_box_g((0.0, y_bot + 0.14, z_front - 0.135), (0.47, 0.11, 0.018), "mat_veh_plate_yellow")


# ---------------------------------------------------------------------------
# 4. traffic_vn_box_truck.glb (Vietnamese 3.5-5T Cab-Over Insulated Box Truck)
# ---------------------------------------------------------------------------

def build_traffic_box_truck():
    clear_scene()
    r_w = 0.43
    zf, zr = -2.28, +1.55

    w_fl = build_wheel_object("Wheel_FL", (-0.92, r_w, zf), r_w, 0.24, -1, segs=14, is_truck_steel=True)
    w_fr = build_wheel_object("Wheel_FR", (+0.92, r_w, zf), r_w, 0.24, +1, segs=14, is_truck_steel=True)
    w_rl = build_wheel_object("Wheel_RL", (-0.82, r_w, zr), r_w, 0.48, -1, segs=12, is_dual=True, is_truck_steel=True)
    w_rr = build_wheel_object("Wheel_RR", (+0.82, r_w, zr), r_w, 0.48, +1, segs=12, is_dual=True, is_truck_steel=True)

    bd = MeshBuilder("Body")
    # 1. Rounded Cab-Over Cabin + Aerodynamic Roof Spoiler + Front Wheel Arches
    add_cab_over_cabin(
        bd,
        z_front=-3.42,
        z_back=-1.52,
        half_w=1.02,
        y_bot=0.56,
        y_roof=2.42,
        z_axle_front=zf,
        r_wheel_front=r_w,
        has_spoiler=True,
        spoiler_top_y=3.06,
        has_visor=False,
    )

    # 2. Steel Ladder Chassis + Fuel Tank + Battery Box + Spare Tire + Side Underrun Guard Bars
    for sx in (-0.42, 0.42):
        bd.add_box_g((sx, 0.72, 0.15), (0.12, 0.20, 6.20), "mat_veh_dark_trim")
    bd.add_cylinder_g((0.74, 0.62, -0.85), (0.74, 0.62, +0.25), 0.22, 0.22, 8, "mat_veh_dark_trim")
    bd.add_box_g((-0.76, 0.66, -0.65), (0.34, 0.32, 0.68), "mat_veh_dark_trim")
    for side in (-1, 1):
        for gy in (0.48, 0.66):
            bd.add_box_g((side * 1.04, gy, -0.35), (0.045, 0.06, 2.25), "mat_veh_chrome_trim")
        bd.add_box_g((side * 0.86, 0.96, zr), (0.56, 0.06, 1.15), "mat_veh_dark_trim")
        bd.add_box_g((side * 0.86, 0.44, zr + 0.58), (0.52, 0.56, 0.03), "mat_veh_dark_trim")
    bd.add_cylinder_g((0.0, 0.44, 2.55), (0.0, 0.64, 2.55), 0.40, 0.40, 8, "mat_veh_rubber")
    bd.add_box_g((0.0, 0.56, 3.24), (2.10, 0.16, 0.14), "mat_veh_dark_trim")
    for side in (-1, 1):
        bd.add_box_g((side * 0.78, 0.60, 3.31), (0.36, 0.12, 0.06), "mat_veh_taillight")
    bd.add_box_g((0.0, 0.58, 3.32), (0.33, 0.165, 0.018), "mat_veh_plate_yellow")

    # 3. Insulated Corrugated Cargo Box (z = -1.38 .. +3.32, L=4.70m, W=2.24m, H=2.12m, top=3.10m!)
    bx_z0, bx_z1 = -1.38, +3.32
    bx_y0, bx_y1 = 0.98, 3.10
    bx_hw = 1.12
    bd.add_box_g((0.0, 0.5 * (bx_y0 + bx_y1), 0.5 * (bx_z0 + bx_z1)), (bx_hw * 2.0, bx_y1 - bx_y0, bx_z1 - bx_z0), "mat_veh_cargo_paint", bevel=0.032)

    # Real 3D vertical corrugated aluminum side ribs (10 crisp ribs per side catching sunlight!)
    for side in (-1, 1):
        for k in range(10):
            rz = bx_z0 + 0.30 + k * ((bx_z1 - bx_z0 - 0.60) / 9.0)
            bd.add_box_g((side * (bx_hw + 0.015), 0.5 * (bx_y0 + bx_y1), rz), (0.030, bx_y1 - bx_y0 - 0.22, 0.065), "mat_veh_cargo_paint")
        bd.add_box_g((side * (bx_hw + 0.01), bx_y1 - 0.04, 0.5 * (bx_z0 + bx_z1)), (0.045, 0.09, bx_z1 - bx_z0 + 0.04), "mat_veh_chrome_trim")
        bd.add_box_g((side * (bx_hw + 0.01), bx_y0 + 0.04, 0.5 * (bx_z0 + bx_z1)), (0.045, 0.09, bx_z1 - bx_z0 + 0.04), "mat_veh_chrome_trim")
    for side in (-1, 1):
        for cz in (bx_z0, bx_z1):
            bd.add_box_g((side * bx_hw, 0.5 * (bx_y0 + bx_y1), cz), (0.075, bx_y1 - bx_y0 + 0.02, 0.075), "mat_veh_chrome_trim")

    # Twin rear cargo door chrome cam-lock latch bars & upper rear clearance lamps
    for lx in (-0.42, -0.14, 0.14, 0.42):
        bd.add_cylinder_g((lx, bx_y0 + 0.10, bx_z1 + 0.025), (lx, bx_y1 - 0.10, bx_z1 + 0.025), 0.014, 0.014, 4, "mat_veh_chrome_trim")
    for side in (-1, 1):
        bd.add_box_g((side * 0.96, bx_y1 - 0.10, bx_z1 + 0.015), (0.14, 0.06, 0.04), "mat_veh_taillight")

    # QA-V0215-P2-03: Baked +0 DC under-chassis ground-contact AO quad (~82% W x ~88% L, wheels 100% clear)
    bd.add_under_chassis_ao_quad(half_w=0.92, z0=-3.00, z1=2.92, y=0.018)

    body_obj = bd.finalize_object(
        location_g=(0.0, 0.0, 0.0),
        weld_dist=0.0015,
        smooth_angle_deg=40.0,
        bake_ao=True,
        ao_height_m=1.10,
        ao_min=0.80,
    )
    return [body_obj, w_fl, w_fr, w_rl, w_rr]


# ---------------------------------------------------------------------------
# 5. traffic_vn_flatbed_truck.glb (Vietnamese 5-8T Dropside Cargo Flatbed Truck)
# ---------------------------------------------------------------------------

def build_traffic_flatbed_truck():
    clear_scene()
    r_w = 0.48
    zf, zr = -2.85, +1.95

    w_fl = build_wheel_object("Wheel_FL", (-0.98, r_w, zf), r_w, 0.27, -1, segs=14, is_truck_steel=True)
    w_fr = build_wheel_object("Wheel_FR", (+0.98, r_w, zf), r_w, 0.27, +1, segs=14, is_truck_steel=True)
    w_rl = build_wheel_object("Wheel_RL", (-0.88, r_w, zr), r_w, 0.54, -1, segs=12, is_dual=True, is_truck_steel=True)
    w_rr = build_wheel_object("Wheel_RR", (+0.88, r_w, zr), r_w, 0.54, +1, segs=12, is_dual=True, is_truck_steel=True)

    bd = MeshBuilder("Body")
    # 1. Heavy Commercial Cab-Over Cabin with Sun Visor + Front Wheel Arches
    add_cab_over_cabin(
        bd,
        z_front=-4.12,
        z_back=-2.08,
        half_w=1.08,
        y_bot=0.64,
        y_roof=2.66,
        z_axle_front=zf,
        r_wheel_front=r_w,
        has_spoiler=False,
        has_visor=True,
    )
    bd.add_cylinder_g((-0.90, 1.30, -2.00), (-0.90, 2.74, -2.00), 0.065, 0.055, 6, "mat_veh_dark_trim")

    # 2. Heavy Steel Ladder Chassis + Crossbeams + Fuel Tank + Air Tanks + Side Guards
    for sx in (-0.46, 0.46):
        bd.add_box_g((sx, 0.84, 0.15), (0.14, 0.24, 7.60), "mat_veh_dark_trim")
    for kz in range(8):
        cz = -1.75 + kz * (5.65 / 7.0)
        bd.add_box_g((0.0, 1.04, cz), (2.28, 0.11, 0.09), "mat_veh_dark_trim")
    bd.add_box_g((0.82, 0.72, -0.60), (0.44, 0.42, 1.15), "mat_veh_chrome_trim", bevel=0.04)
    bd.add_box_g((-0.82, 0.76, -0.80), (0.40, 0.36, 0.75), "mat_veh_dark_trim")
    bd.add_cylinder_g((-0.82, 0.64, +0.05), (-0.82, 0.64, +0.72), 0.14, 0.14, 6, "mat_veh_dark_trim")
    for side in (-1, 1):
        for gy in (0.52, 0.72):
            bd.add_box_g((side * 1.12, gy, -0.45), (0.048, 0.065, 3.10), "mat_veh_chrome_trim")
        bd.add_box_g((side * 0.92, 1.04, zr), (0.62, 0.06, 1.25), "mat_veh_dark_trim")
        bd.add_box_g((side * 0.92, 0.48, zr + 0.64), (0.56, 0.62, 0.03), "mat_veh_dark_trim")
    bd.add_box_g((0.0, 0.60, 4.06), (2.28, 0.18, 0.16), "mat_veh_dark_trim")
    for side in (-1, 1):
        bd.add_box_g((side * 0.86, 0.64, 4.14), (0.40, 0.13, 0.06), "mat_veh_taillight")
    bd.add_box_g((0.0, 0.62, 4.15), (0.33, 0.165, 0.018), "mat_veh_plate_yellow")

    # 3. Steel Dropside Flatbed Deck (z = -1.90 .. +4.14, L=6.04m, W=2.36m)
    dz0, dz1 = -1.90, +4.14
    dy_deck = 1.14
    d_hw = 1.18
    bd.add_box_g((0.0, dy_deck, 0.5 * (dz0 + dz1)), (d_hw * 2.0, 0.12, dz1 - dz0), "mat_veh_dark_trim")
    bd.add_box_g((0.0, 2.02, dz0 + 0.06), (d_hw * 1.98, 1.65, 0.10), "mat_veh_cargo_paint")
    for hx in (-1.06, -0.52, 0.0, 0.52, 1.06):
        bd.add_box_g((hx, 2.08, dz0 + 0.02), (0.06, 1.74, 0.08), "mat_veh_dark_trim")
    wall_h = 0.72
    for side in (-1, 1):
        bd.add_box_g((side * (d_hw - 0.04), dy_deck + 0.06 + wall_h * 0.5, 0.5 * (dz0 + dz1)), (0.08, wall_h, dz1 - dz0), "mat_veh_cargo_paint")
        for pz in (dz0 + 0.08, dz0 + 2.05, dz0 + 4.05, dz1 - 0.08):
            bd.add_box_g((side * (d_hw + 0.01), dy_deck + 0.08 + wall_h * 0.5, pz), (0.065, wall_h + 0.08, 0.08), "mat_veh_dark_trim")
    bd.add_box_g((0.0, dy_deck + 0.06 + wall_h * 0.5, dz1 - 0.04), (d_hw * 2.0 - 0.04, wall_h, 0.08), "mat_veh_cargo_paint")

    # 4. Authentic Sculpted Tarpaulin-Covered Pallet Cargo Load + Tension Straps (top ~3.12 m!)
    tarp_z = [-1.62, -0.40, +1.05, +2.45, +3.72]
    tarp_grid = []
    for iz, cz in enumerate(tarp_z):
        # Gentle natural sag/bulge along tied-down canvas tarp
        bulge = 0.04 * math.sin(iz * 1.35)
        y_top_c = 2.98 + bulge + (0.08 if iz in (1, 2) else 0.0)
        hw_t = 1.06 - (0.06 if iz in (0, 4) else 0.0)
        row = [
            (-hw_t, dy_deck + 0.10, cz),
            (-hw_t - 0.02, 2.05, cz),
            (-hw_t * 0.88, y_top_c - 0.14, cz),
            (0.0, y_top_c + 0.10, cz),
            (hw_t * 0.88, y_top_c - 0.14, cz),
            (hw_t + 0.02, 2.05, cz),
            (hw_t, dy_deck + 0.10, cz),
        ]
        tarp_grid.append(row)
    bd.add_loft_grid(tarp_grid, "mat_veh_tarp_trim", flip=False)
    bd.add_poly_g(tarp_grid[0], "mat_veh_tarp_trim", flip=True)
    bd.add_poly_g(tarp_grid[-1], "mat_veh_tarp_trim", flip=False)
    # 3 heavy black tie-down straps arching over the tarp
    for sz in (-0.75, +0.95, +2.65):
        bd.add_tube_path_g(
            [
                (-1.14, dy_deck + 0.60, sz),
                (-1.08, 2.86, sz),
                (0.0, 3.12, sz),
                (1.08, 2.86, sz),
                (1.14, dy_deck + 0.60, sz),
            ],
            0.022,
            4,
            "mat_veh_dark_trim",
        )

    # QA-V0215-P2-03: Baked +0 DC under-chassis ground-contact AO quad (~83% W x ~88% L, wheels 100% clear)
    bd.add_under_chassis_ao_quad(half_w=0.98, z0=-3.62, z1=3.64, y=0.018)

    body_obj = bd.finalize_object(
        location_g=(0.0, 0.0, 0.0),
        weld_dist=0.0015,
        smooth_angle_deg=42.0,
        bake_ao=True,
        ao_height_m=1.15,
        ao_min=0.80,
    )
    return [body_obj, w_fl, w_fr, w_rl, w_rr]


# ---------------------------------------------------------------------------
# 6. traffic_vn_container_tractor.glb (Highway Semi-Tractor + 40ft ISO Container)
# ---------------------------------------------------------------------------

def build_traffic_container_tractor():
    clear_scene()
    r_w = 0.50
    # 5 axles (10 wheel nodes, ALL exact axle pivots):
    # Tractor steer (-5.65), Tractor tandem drive (-2.85, -1.50), Trailer tandem rear (+4.35, +5.70)
    z_fl = -5.65
    z_rl1, z_rl2 = -2.85, -1.50
    z_tl1, z_tl2 = +4.35, +5.70

    wheels = [
        build_wheel_object("Wheel_FL", (-1.04, r_w, z_fl), r_w, 0.29, -1, segs=12, is_truck_steel=True),
        build_wheel_object("Wheel_FR", (+1.04, r_w, z_fl), r_w, 0.29, +1, segs=12, is_truck_steel=True),
        build_wheel_object("Wheel_RL", (-0.94, r_w, z_rl1), r_w, 0.58, -1, segs=10, is_dual=True, is_truck_steel=True),
        build_wheel_object("Wheel_RR", (+0.94, r_w, z_rl1), r_w, 0.58, +1, segs=10, is_dual=True, is_truck_steel=True),
        build_wheel_object("Wheel_RL2", (-0.94, r_w, z_rl2), r_w, 0.58, -1, segs=10, is_dual=True, is_truck_steel=True),
        build_wheel_object("Wheel_RR2", (+0.94, r_w, z_rl2), r_w, 0.58, +1, segs=10, is_dual=True, is_truck_steel=True),
        build_wheel_object("Wheel_TL", (-0.94, r_w, z_tl1), r_w, 0.58, -1, segs=10, is_dual=True, is_truck_steel=True),
        build_wheel_object("Wheel_TR", (+0.94, r_w, z_tl1), r_w, 0.58, +1, segs=10, is_dual=True, is_truck_steel=True),
        build_wheel_object("Wheel_TL2", (-0.94, r_w, z_tl2), r_w, 0.58, -1, segs=10, is_dual=True, is_truck_steel=True),
        build_wheel_object("Wheel_TR2", (+0.94, r_w, z_tl2), r_w, 0.58, +1, segs=10, is_dual=True, is_truck_steel=True),
    ]

    bd = MeshBuilder("Body")
    # 1. High-Roof Highway Semi-Tractor Sleeper Cab (z = -7.02 .. -4.42) + Front Wheel Arches
    add_cab_over_cabin(
        bd,
        z_front=-7.02,
        z_back=-4.42,
        half_w=1.18,
        y_bot=0.68,
        y_roof=3.18,
        z_axle_front=z_fl,
        r_wheel_front=r_w,
        has_spoiler=True,
        spoiler_top_y=3.92,
        has_visor=True,
        has_exhaust_stacks=True,
    )

    # Tractor chassis rails, twin chrome cylindrical diesel tanks, catwalk & 5th-wheel coupling
    for sx in (-0.48, 0.48):
        bd.add_box_g((sx, 0.90, -3.70), (0.15, 0.28, 6.20), "mat_veh_dark_trim")
    for side in (-1, 1):
        bd.add_cylinder_g((side * 0.94, 0.78, -4.25), (side * 0.94, 0.78, -3.38), 0.28, 0.28, 8, "mat_veh_chrome_trim")
        bd.add_box_g((side * 0.96, 1.12, -2.18), (0.64, 0.08, 2.52), "mat_veh_dark_trim")
    bd.add_cylinder_g((0.0, 1.08, -2.18), (0.0, 1.24, -2.18), 0.48, 0.48, 8, "mat_veh_dark_trim")
    bd.add_box_g((0.0, 1.06, -3.72), (1.30, 0.06, 1.15), "mat_veh_chrome_trim")

    # 2. Skeletal 40ft Container Trailer Chassis (z = -4.05 .. +7.00)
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
    bd.add_cylinder_g((-0.78, 0.55, -0.25), (+0.78, 0.55, -0.25), 0.035, 0.035, 4, "mat_veh_dark_trim")
    bd.add_box_g((0.0, 0.64, 6.98), (2.38, 0.18, 0.16), "mat_veh_dark_trim")
    for side in (-1, 1):
        bd.add_box_g((side * 0.90, 0.68, 7.06), (0.42, 0.13, 0.06), "mat_veh_taillight")
    bd.add_box_g((0.0, 0.66, 7.065), (0.33, 0.165, 0.018), "mat_veh_plate_yellow")

    # 3. 40ft Corrugated ISO Shipping Container (L = 11.10m, W = 2.44m, H = 2.60m -> top = 3.94m!)
    cz0, cz1 = -4.08, +7.02
    cy0, cy1 = 1.34, 3.94
    c_hw = 1.22
    bd.add_box_g((0.0, 0.5 * (cy0 + cy1), 0.5 * (cz0 + cz1)), (c_hw * 2.0, cy1 - cy0, cz1 - cz0), "mat_veh_container_trim")
    # 14 real 3D vertical corrugated steel side ribs along BOTH sides (iconic shipping container shadow rhythm!)
    n_ribs = 14
    for side in (-1, 1):
        for k in range(n_ribs):
            rz = cz0 + 0.44 + k * ((cz1 - cz0 - 0.88) / float(n_ribs - 1))
            bd.add_box_g((side * (c_hw + 0.022), 0.5 * (cy0 + cy1), rz), (0.044, cy1 - cy0 - 0.24, 0.16), "mat_veh_container_trim")
    for sx in (-1, 1):
        for sy in (cy0 + 0.08, cy1 - 0.08):
            for sz in (cz0 + 0.08, cz1 - 0.08):
                bd.add_box_g((sx * (c_hw - 0.02), sy, sz), (0.16, 0.16, 0.16), "mat_veh_dark_trim")
    for lx in (-0.54, -0.18, 0.18, 0.54):
        bd.add_cylinder_g((lx, cy0 + 0.12, cz1 + 0.032), (lx, cy1 - 0.12, cz1 + 0.032), 0.018, 0.018, 4, "mat_veh_chrome_trim")

    # QA-V0215-P2-03: Baked +0 DC under-chassis ground-contact AO quad (~84% W x ~88% L, wheels 100% clear)
    bd.add_under_chassis_ao_quad(half_w=1.02, z0=-6.20, z1=6.20, y=0.018)

    body_obj = bd.finalize_object(
        location_g=(0.0, 0.0, 0.0),
        weld_dist=0.0015,
        smooth_angle_deg=40.0,
        bake_ao=True,
        ao_height_m=1.25,
        ao_min=0.80,
    )
    return [body_obj] + wheels


# ---------------------------------------------------------------------------
# 7. traffic_vn_coach_45.glb (Sleek Original Vietnamese 45-Seat Touring Coach)
# ---------------------------------------------------------------------------

def build_traffic_coach_45():
    clear_scene()
    r_w = 0.50
    zf, zr = -3.25, +2.75

    w_fl = build_wheel_object("Wheel_FL", (-1.04, r_w, zf), r_w, 0.29, -1, segs=16, spokes=5)
    w_fr = build_wheel_object("Wheel_FR", (+1.04, r_w, zf), r_w, 0.29, +1, segs=16, spokes=5)
    w_rl = build_wheel_object("Wheel_RL", (-0.96, r_w, zr), r_w, 0.56, -1, segs=14, is_dual=True, is_truck_steel=True)
    w_rr = build_wheel_object("Wheel_RR", (+0.96, r_w, zr), r_w, 0.56, +1, segs=14, is_dual=True, is_truck_steel=True)

    bd = MeshBuilder("Body")
    hw_body = 1.245
    y_bot = 0.34
    y_belt = 1.64
    y_win_top = 2.94
    y_roof = 3.24
    z_front = -5.90
    z_rear = +5.90

    def coach_x(y: float, z: float) -> float:
        if z < -5.15:
            t = max(0.0, min(1.0, (-5.15 - z) / (-5.15 - z_front)))
            plan = 1.0 - 0.08 * (t * t)
        elif z > 5.20:
            t = max(0.0, min(1.0, (z - 5.20) / (z_rear - 5.20)))
            plan = 1.0 - 0.06 * (t * t)
        else:
            plan = 1.0
        # Gentle coach tumblehome above beltline + sleek lower skirt tuck
        if y < 0.65:
            vert = 1.0 - 0.03 * ((0.65 - y) / 0.31)
        elif y > y_belt:
            vert = 1.0 - 0.045 * ((y - y_belt) / (y_roof - y_belt)) ** 1.4
        else:
            vert = 1.0
        return hw_body * plan * vert

    # 1. Sculpted Lower Coach Body Sides with True Semicircular Wheel-Well Cutouts (Front & Rear!)
    arches = [(zf, r_w, r_w + 0.095), (zr, r_w, r_w + 0.095)]
    for side in (-1, 1):
        bd.add_wheel_arch_band_side(
            side=side,
            x_outer_fn=coach_x,
            y_bot=y_bot,
            y_top=y_belt,
            z_stations=[z_front + 0.24, z_rear - 0.20],
            wheel_arches=arches,
            mat_body="mat_veh_paint",
            mat_liner="mat_veh_dark_trim",
            mat_flare="mat_veh_paint",
            liner_depth=0.42,
            flare_proud=0.025,
            flare_thick=0.055,
        )

    # 2. Curved Aerodynamic Front Face + Swept Brow + Panoramic Windshield
    xs_u = (-1.0, -0.78, -0.38, 0.0, 0.38, 0.78, 1.0)
    front_lower_prof = [
        (y_bot, 0.04, 0.18),
        (0.66, 0.00, 0.20),
        (1.08, 0.00, 0.20),
        (1.44, 0.03, 0.19),
    ]
    fl_grid = []
    for yp, dz, bow in front_lower_prof:
        hw = coach_x(yp, z_front + dz)
        fl_grid.append([(u * hw, yp, z_front + dz + bow * (u * u)) for u in xs_u])
    bd.add_loft_grid(fl_grid, "mat_veh_paint", flip=False)

    # Panoramic curved front windshield (y = 1.42 .. 2.94, gentle aerodynamic slope!)
    ws_grid = []
    for t in (0.0, 0.33, 0.67, 1.0):
        yp = 1.43 + (2.94 - 1.43) * t
        zp = z_front + 0.03 + 0.34 * (t ** 1.35)
        hw_w = coach_x(yp, zp) * 0.96
        ws_grid.append([(u * hw_w, yp, zp + 0.18 * (u * u)) for u in xs_u])
    bd.add_loft_grid(ws_grid, "mat_veh_glass", flip=False)

    # Curved aerodynamic upper front brow transitioning smoothly into crowned roof!
    brow_prof = [
        (2.93, 0.37, 0.18, 0.02),
        (3.14, 0.56, 0.15, 0.04),
        (y_roof, 0.92, 0.10, 0.055),
    ]
    brow_grid = []
    for yp, dz, bow, cr in brow_prof:
        hw = coach_x(yp, z_front + dz)
        brow_grid.append([(u * hw, yp + cr * (1.0 - u * u), z_front + dz + bow * (u * u)) for u in xs_u])
    bd.add_loft_grid(brow_grid, "mat_veh_paint", flip=False)

    # Crowned full-length coach roof (z = -4.98 .. +5.55)
    roof_zs = (-4.98, -2.50, 0.0, 2.50, 5.42, 5.74)
    roof_grid = []
    for rz in roof_zs:
        drop = 0.10 if rz > 5.60 else 0.0
        hw = coach_x(y_roof - drop, rz)
        cr = 0.055 if rz < 5.60 else 0.03
        bow = -0.10 if rz > 5.60 else 0.0
        roof_grid.append([(u * hw, (y_roof - drop) + cr * (1.0 - u * u), rz + bow * (u * u)) for u in xs_u])
    bd.add_loft_grid(roof_grid, "mat_veh_paint", flip=False)

    # Curved Rear Wall + Recessed Rear Upper Glass + Engine Bay Grille
    rear_prof = [
        (3.14, 0.16, -0.10),
        (2.38, 0.04, -0.12),
        (1.62, 0.00, -0.13),
        (0.90, 0.00, -0.13),
        (y_bot, 0.06, -0.12),
    ]
    rear_grid = []
    for yp, dz, bow in rear_prof:
        hw = coach_x(yp, z_rear - dz)
        rear_grid.append([(u * hw, yp, z_rear - dz + bow * (u * u)) for u in xs_u])
    bd.add_loft_grid(rear_grid, "mat_veh_paint", flip=False)
    # Recessed dark rear upper window & engine vent louver panel
    bd.add_box_g((0.0, 2.74, z_rear - 0.02), (1.92, 0.54, 0.06), "mat_veh_glass")
    bd.add_box_g((0.0, 1.05, z_rear - 0.01), (1.68, 0.56, 0.05), "mat_veh_dark_trim")

    # 3. Flush Continuous Side Passenger Windows + Painted Upper Cant Rail + Pillars + Chrome Beltline + Luggage Seam Lines!
    for side in (-1, 1):
        sg_z = (-5.42, -3.20, 0.0, 3.20, 5.48)
        sg_bot = [(side * (coach_x(y_belt, z) - 0.008), y_belt - 0.01, z) for z in sg_z]
        sg_top = [(side * (coach_x(y_win_top, z) - 0.008), y_win_top + 0.01, z) for z in sg_z]
        bd.add_loft_grid([sg_bot, sg_top], "mat_veh_glass", flip=(side > 0))

        cr_bot = [(side * coach_x(y_win_top, z), y_win_top, z) for z in (-5.35, -2.50, 0.0, 2.50, 5.52)]
        cr_top = [(side * coach_x(y_roof, z), y_roof, z) for z in (-5.00, -2.50, 0.0, 2.50, 5.42)]
        bd.add_loft_grid([cr_bot, cr_top], "mat_veh_paint", flip=(side > 0))

        # Sculpted thick painted A-pillar corner seamlessly joining curved front brow/windshield to side glass!
        ap_grid = [
            [(side * coach_x(1.44, z_front + 0.21), 1.44, z_front + 0.21), (side * coach_x(1.64, -5.40), 1.64, -5.40)],
            [(side * coach_x(2.20, z_front + 0.34), 2.20, z_front + 0.34), (side * coach_x(2.28, -5.38), 2.28, -5.38)],
            [(side * coach_x(2.94, z_front + 0.54), 2.94, z_front + 0.54), (side * coach_x(2.96, -5.32), 2.96, -5.32)],
        ]
        bd.add_loft_grid(ap_grid, "mat_veh_paint", flip=(side > 0))
        bd.add_box_g((side * 1.18, 2.28, z_rear - 0.22), (0.09, 1.34, 0.44), "mat_veh_paint")

        for mz in (-4.20, -2.40, -0.60, 1.20, 3.00, 4.65):
            bd.add_box_g((side * (coach_x(2.28, mz) - 0.002), 2.28, mz), (0.032, 1.28, 0.075), "mat_veh_dark_trim")

        bd.add_box_g((side * (hw_body + 0.008), y_belt - 0.02, 0.10), (0.025, 0.045, 10.60), "mat_veh_chrome_trim")
        # Crisp luggage-bay vertical panel seam grooves + chrome door latches!
        for lz in (-1.65, -0.25, +1.15):
            bd.add_box_g((side * (hw_body + 0.006), 0.72, lz), (0.022, 0.035, 0.24), "mat_veh_chrome_trim")
        for sz_seam in (-2.35, -0.95, +0.45, +1.85):
            bd.add_box_g((side * (hw_body + 0.003), 1.00, sz_seam), (0.012, 1.18, 0.016), "mat_veh_dark_trim")

        # Signature Swept Coach Wing Mirrors ("bunny-ear" arms extending forward from A-pillars!)
        bd.add_tube_path_g(
            [
                (side * 1.16, 2.38, z_front + 0.34),
                (side * 1.29, 2.40, z_front - 0.04),
                (side * 1.30, 2.15, z_front - 0.10),
            ],
            0.022,
            4,
            "mat_veh_dark_trim",
        )
        bd.add_box_g((side * 1.31, 2.08, z_front - 0.10), (0.10, 0.36, 0.14), "mat_veh_paint", bevel=0.028)

    # 4. Streamlined Sculpted Rooftop HVAC Pod (top Y = 3.55 m!) + Twin Roof Escape Hatches
    ac_grid = []
    ac_prof = [
        (-2.35, 3.24, 0.68, 0.02),
        (-1.85, 3.50, 0.84, 0.045),
        (+1.35, 3.51, 0.84, 0.045),
        (+1.95, 3.24, 0.68, 0.02),
    ]
    for az, ay, ahw, cr in ac_prof:
        ac_grid.append([(u * ahw, ay + cr * (1.0 - u * u), az) for u in (-1.0, -0.5, 0.0, 0.5, 1.0)])
    bd.add_loft_grid(ac_grid, "mat_veh_paint", flip=False)
    for side in (-1, 1):
        bd.add_box_g((side * 0.83, 3.38, -0.25), (0.04, 0.16, 3.00), "mat_veh_dark_trim")
    for hz in (-3.65, +3.65):
        bd.add_box_g((0.0, 3.31, hz), (0.86, 0.07, 0.72), "mat_veh_paint")

    # 5. Front Grille, Chrome Swoosh Trim, Twin Projector Headlights, Vertical LED Tail Lamps, Underbody & Yellow VN Plates
    bd.add_box_g((0.0, 0.42, 0.0), (2.10, 0.14, 11.20), "mat_veh_dark_trim")
    bd.add_box_g((0.0, 0.78, z_front - 0.01), (1.30, 0.24, 0.06), "mat_veh_dark_trim")
    bd.add_box_g((0.0, 1.18, z_front - 0.01), (1.88, 0.055, 0.045), "mat_veh_chrome_trim")
    for side in (-1, 1):
        bd.add_box_g((side * 0.90, 0.92, z_front + 0.08), (0.42, 0.18, 0.14), "mat_veh_headlight", bevel=0.026, rot_g_deg=(0.0, side * -14.0, 0.0))
        bd.add_box_g((side * 0.88, 0.56, z_front + 0.06), (0.22, 0.10, 0.08), "mat_veh_headlight", rot_g_deg=(0.0, side * -12.0, 0.0))
        bd.add_box_g((side * 1.04, 1.24, z_rear - 0.05), (0.24, 0.76, 0.12), "mat_veh_taillight", bevel=0.026, rot_g_deg=(0.0, side * 12.0, 0.0))
        bd.add_box_g((side * 0.95, 3.12, z_rear - 0.14), (0.18, 0.07, 0.05), "mat_veh_taillight")
        bd.add_cylinder_g((side * 0.48, 1.48, z_front + 0.04), (side * 0.05, 1.88, z_front + 0.10), 0.014, 0.010, 3, "mat_veh_dark_trim")

    # Yellow Commercial VN Plates
    bd.add_box_g((0.0, 0.58, z_front - 0.025), (0.47, 0.11, 0.018), "mat_veh_plate_yellow")
    bd.add_box_g((0.0, 0.62, z_rear + 0.02), (0.33, 0.165, 0.018), "mat_veh_plate_yellow")

    # QA-V0215-P2-03: Baked +0 DC under-chassis ground-contact AO quad (~83% W x ~88% L, wheels 100% clear)
    bd.add_under_chassis_ao_quad(half_w=1.03, z0=-5.20, z1=5.20, y=0.018)

    body_obj = bd.finalize_object(
        location_g=(0.0, 0.0, 0.0),
        weld_dist=0.0015,
        smooth_angle_deg=44.0,
        bake_ao=True,
        ao_height_m=1.10,
        ao_min=0.80,
    )
    return [body_obj, w_fl, w_fr, w_rl, w_rr]


# ---------------------------------------------------------------------------
# Binary GLB Export + Strict ADR-0008 Rev 6.4 Self-Verification
# ---------------------------------------------------------------------------

def export_vehicle_glb(objs, out_path: str, required_nodes: list, min_tris: int, max_tris: int) -> dict:
    """Export Blender vehicle objects to a clean, Godot-ready binary GLB with
    exact axle pivots, COLOR_0, doubleSided=false, 0 embedded images, 0 wall atlases."""
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objs:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]

    tmp_dir = tempfile.mkdtemp(prefix="bsvn_veh_")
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
            export_image_format="NONE",
            export_lights=False,
            export_cameras=False,
        )
        with open(tmp_gltf, "r", encoding="utf-8") as f:
            gltf = json.load(f)
        bin_path = os.path.join(tmp_dir, gltf["buffers"][0]["uri"])
        with open(bin_path, "rb") as f:
            bin_data = f.read()

        # Patch materials strictly per ADR-0008 Rev 6.4
        assert not gltf.get("images"), f"Unexpected images in procedural automotive GLB: {out_path}"
        for mat in gltf.get("materials", []):
            mat["doubleSided"] = False
            if mat.get("alphaMode") == "BLEND":
                mat.pop("alphaMode", None)
            assert "normalTexture" not in mat, f"Wall normalTexture forbidden on vehicle material {mat.get('name')}"
            # Ensure crisp PBR factors match MAT_SPECS exactly
            mname = mat.get("name", "")
            if mname in MAT_SPECS:
                spec = MAT_SPECS[mname]
                pbr = mat.setdefault("pbrMetallicRoughness", {})
                pbr["baseColorFactor"] = list(spec["color"])
                pbr["roughnessFactor"] = float(spec["roughness"])
                pbr["metallicFactor"] = float(spec["metallic"])
                if spec["emissive"] is not None:
                    mat["emissiveFactor"] = list(spec["emissive"])

        # Pack 4-byte aligned binary GLB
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
    """Parse binary GLB from disk and verify ALL ADR-0008 Rev 6.4 invariants."""
    with open(glb_path, "rb") as f:
        data = f.read()
    magic, ver, total_len = struct.unpack_from("<4sII", data, 0)
    assert magic == b"glTF" and ver == 2 and total_len == len(data), f"Invalid GLB header: {glb_path}"
    jl, jt = struct.unpack_from("<I4s", data, 12)
    assert jt == b"JSON"
    gltf = json.loads(data[20:20 + jl].decode("utf-8"))
    bo = 20 + jl
    bl, bt = struct.unpack_from("<I4s", data, bo)
    assert bt == b"BIN\x00"
    bd = data[bo + 8:bo + 8 + bl]

    nodes = gltf.get("nodes", [])
    node_names = [n.get("name", "") for n in nodes]
    for req in required_nodes:
        assert req in node_names, f"{os.path.basename(glb_path)} missing required node '{req}' (found {node_names})"

    # Compute world AABB & exact rendered tris across all mesh nodes
    meshes = gltf.get("meshes", [])
    accs = gltf.get("accessors", [])
    bvs = gltf.get("bufferViews", [])
    all_pts = []
    total_tris = 0
    for n in nodes:
        mi = n.get("mesh")
        if mi is None:
            continue
        tx, ty, tz = n.get("translation", [0.0, 0.0, 0.0])
        mesh = meshes[mi]
        for prim in mesh.get("primitives", []):
            attrs = prim["attributes"]
            assert "COLOR_0" in attrs, f"{os.path.basename(glb_path)} node {n.get('name')} missing COLOR_0!"
            acc = accs[attrs["POSITION"]]
            bv = bvs[acc["bufferView"]]
            off = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
            stride = bv.get("byteStride", 12)
            for i in range(acc["count"]):
                px, py, pz = struct.unpack_from("<fff", bd, off + i * stride)
                assert not (math.isnan(px) or math.isnan(py) or math.isnan(pz)), f"NaN vertex in {glb_path}"
                all_pts.append((px + tx, py + ty, pz + tz))
            if "indices" in prim:
                total_tris += accs[prim["indices"]]["count"] // 3
            else:
                total_tris += acc["count"] // 3

    xs = [p[0] for p in all_pts]
    ys = [p[1] for p in all_pts]
    zs = [p[2] for p in all_pts]
    w_m = max(xs) - min(xs)
    h_m = max(ys) - min(ys)
    l_m = max(zs) - min(zs)
    min_y = min(ys)

    # Check exact wheel pivot centering on every Wheel_* node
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
                    _, py, _ = struct.unpack_from("<fff", bd, off + i * stride)
                    l_ys.append(py)
            w_bot_world = ty + min(l_ys)
            w_center_local_y = 0.5 * (min(l_ys) + max(l_ys))
            assert abs(w_center_local_y) < 0.006, f"{os.path.basename(glb_path)} {nm} pivot off-center Y={w_center_local_y:.4f}"
            assert abs(w_bot_world) < 0.008, f"{os.path.basename(glb_path)} {nm} bottom Y={w_bot_world:.4f} != 0.000"

    issues = []
    if not (min_tris <= total_tris <= max_tris):
        issues.append(f"tris={total_tris} outside [{min_tris}..{max_tris}]")
    if abs(min_y) > 0.010:
        issues.append(f"ground_y={min_y:.4f} != 0.000")

    fsize = os.path.getsize(glb_path)
    stats = {
        "file": os.path.basename(glb_path),
        "path": glb_path,
        "tris": total_tris,
        "kb": round(fsize / 1024.0, 1),
        "dims": (round(w_m, 2), round(h_m, 2), round(l_m, 2)),
        "ground_y": round(min_y, 4),
        "nodes": node_names,
        "mats": [m.get("name") for m in gltf.get("materials", [])],
        "issues": issues,
    }
    tag = "OK" if not issues else "WARN"
    print(
        f"[{tag:4s}] {stats['file']:34s} | {total_tris:4d} tris [{min_tris}..{max_tris}] | {stats['kb']:5.1f} KB | "
        f"W={w_m:4.2f} H={h_m:4.2f} L={l_m:5.2f} | ground_y={min_y:+.4f} | nodes={len(node_names)} | mats={len(stats['mats'])}"
        + (f" | ISSUES: {'; '.join(issues)}" if issues else "")
    )
    return stats


# ---------------------------------------------------------------------------
# High-Res 1920x1080 Cycles Studio QA Contact Sheet Renderer (Re-Imports GLBs!)
# ---------------------------------------------------------------------------

def render_qa_contact_sheet(entries: list, out_png: str) -> None:
    """Re-import all 8 exported GLBs from disk and render a crisp 2x4 1920x1080 Cycles
    sunlit studio contact sheet (with realistic Vietnamese fleet paint previews)."""
    tile_w, tile_h = 480, 540
    cols, rows = 4, 2
    canvas = np.zeros((rows * tile_h, cols * tile_w, 4), dtype=np.float32)

    tmp_dir = tempfile.mkdtemp(prefix="bsvn_qa_tiles_")
    try:
        for idx, ent in enumerate(entries):
            clear_scene()
            scene = bpy.context.scene
            scene.render.engine = "CYCLES"
            scene.cycles.device = "CPU"
            scene.cycles.samples = 28
            scene.cycles.use_denoising = True
            scene.render.resolution_x = tile_w
            scene.render.resolution_y = tile_h
            scene.render.resolution_percentage = 100
            scene.render.image_settings.file_format = "PNG"
            scene.render.image_settings.color_mode = "RGBA"
            scene.view_settings.view_transform = "AgX"
            try:
                scene.view_settings.look = "AgX - Medium High Contrast"
            except Exception:
                pass
            scene.view_settings.exposure = -0.75

            # Crisp balanced tropical sunlight + sky IBL (calibrated for AgX automotive paint reflections!)
            if scene.world is None:
                scene.world = bpy.data.worlds.new("StudioWorld")
            w = scene.world
            if w.node_tree is None:
                w.use_nodes = True
            wnt = w.node_tree
            wnt.nodes.clear()
            w_out = wnt.nodes.new("ShaderNodeOutputWorld")
            w_bg = wnt.nodes.new("ShaderNodeBackground")
            w_sky = wnt.nodes.new("ShaderNodeTexSky")
            try:
                w_sky.sky_type = "NISHITA"
                w_sky.sun_disc = False
                w_sky.sun_elevation = math.radians(32.0)
                w_sky.sun_rotation = math.radians(-42.0)
                w_sky.air_density = 1.2
                w_sky.dust_density = 1.2
            except Exception:
                pass
            w_bg.inputs["Strength"].default_value = 0.24
            wnt.links.new(w_sky.outputs["Color"], w_bg.inputs["Color"])
            wnt.links.new(w_bg.outputs["Background"], w_out.inputs["Surface"])

            # Import the EXACT binary GLB from disk!
            bpy.ops.import_scene.gltf(filepath=ent["path"])
            imp_meshes = [o for o in bpy.data.objects if o.type == "MESH"]

            # Apply realistic Vietnamese fleet preview tint ONLY in QA render scene
            # (re-wiring through COLOR_0 so baked vertex AO & motorbike-row per-bike colors both render cleanly!)
            paint_preview = ent.get("qa_paint_rgb")
            cargo_preview = ent.get("qa_cargo_rgb")
            for mat in bpy.data.materials:
                if mat.node_tree is None:
                    continue
                nt_m = mat.node_tree
                bsdf = next((n for n in nt_m.nodes if n.type == "BSDF_PRINCIPLED"), None)
                if bsdf is None:
                    continue
                target_rgb = None
                if mat.name.startswith("mat_veh_paint") and paint_preview is not None:
                    target_rgb = (0.88, 0.89, 0.90) if ent["use_vcol_preview"] else paint_preview
                elif mat.name.startswith("mat_veh_cargo_paint") and cargo_preview is not None:
                    target_rgb = cargo_preview
                if target_rgb is not None:
                    # Replace Base Color link with clean (target_rgb * COLOR_0)
                    for lk in list(bsdf.inputs["Base Color"].links):
                        nt_m.links.remove(lk)
                    vc = nt_m.nodes.new("ShaderNodeVertexColor")
                    vc.layer_name = "Color"
                    mix = nt_m.nodes.new("ShaderNodeMix")
                    mix.data_type = "RGBA"
                    mix.blend_type = "MULTIPLY"
                    mix.inputs["Factor"].default_value = 1.0
                    mix.inputs["A"].default_value = (target_rgb[0], target_rgb[1], target_rgb[2], 1.0)
                    nt_m.links.new(vc.outputs["Color"], mix.inputs["B"])
                    nt_m.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])

            # Compute imported world AABB in Blender Z-up space
            xs, ys, zs = [], [], []
            for o in imp_meshes:
                for v in o.data.vertices:
                    wc = o.matrix_world @ v.co
                    xs.append(wc.x)
                    ys.append(wc.y)
                    zs.append(wc.z)
            cx = 0.5 * (min(xs) + max(xs))
            cy = 0.5 * (min(ys) + max(ys))
            cz = 0.5 * (min(zs) + max(zs))
            span = max(max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs))

            # Clean neutral asphalt-grey studio floor at Z = 0.000
            bpy.ops.mesh.primitive_plane_add(size=max(30.0, span * 6.0), location=(cx, cy, 0.0))
            floor = bpy.context.active_object
            fmat = bpy.data.materials.new("QA_Floor")
            if fmat.node_tree is None:
                fmat.use_nodes = True
            fbsdf = fmat.node_tree.nodes.get("Principled BSDF")
            fbsdf.inputs["Base Color"].default_value = (0.14, 0.145, 0.155, 1.0)
            fbsdf.inputs["Roughness"].default_value = 0.68
            floor.data.materials.append(fmat)

            # Key oblique sunlight + subtle sky rim fill for glossy automotive curves
            sun_d = bpy.data.lights.new("QA_Sun", type="SUN")
            sun_d.energy = 3.2
            sun_d.angle = math.radians(1.2)
            sun_o = bpy.data.objects.new("QA_Sun", sun_d)
            bpy.context.collection.objects.link(sun_o)
            sun_o.rotation_euler = Euler((math.radians(46.0), math.radians(10.0), math.radians(-36.0)), "XYZ")

            fill_d = bpy.data.lights.new("QA_Fill", type="AREA")
            fill_d.energy = span * span * 5.0
            fill_d.size = span * 1.4
            fill_d.color = (0.82, 0.90, 1.0)
            fill_o = bpy.data.objects.new("QA_Fill", fill_d)
            bpy.context.collection.objects.link(fill_o)
            fill_o.location = (cx + span * 1.3, cy - span * 0.8, cz + span * 1.2)
            fill_o.rotation_euler = (Vector((cx, cy, cz)) - fill_o.location).to_track_quat("-Z", "Y").to_euler()

            # Auto-frame crisp front-left 3/4 oblique view!
            # Note: In Blender Z-up after GLB import (glTF -Z forward -> Blender +Y forward)
            cam_d = bpy.data.cameras.new("QA_Cam")
            cam_d.lens = 50.0
            cam_o = bpy.data.objects.new("QA_Cam", cam_d)
            bpy.context.collection.objects.link(cam_o)
            scene.camera = cam_o

            az_deg = ent.get("qa_az_deg", -132.0)  # Front-left 3/4 view showing front + driver side!
            el_deg = ent.get("qa_el_deg", 19.0)
            dist = span * ent.get("qa_dist_mul", 1.52)
            az = math.radians(az_deg)
            el = math.radians(el_deg)
            target = Vector((cx, cy, cz * 0.92))
            cam_pos = target + Vector((
                dist * math.cos(el) * math.cos(az),
                dist * math.cos(el) * math.sin(az),
                dist * math.sin(el),
            ))
            cam_o.location = cam_pos
            cam_o.rotation_euler = (target - cam_pos).to_track_quat("-Z", "Y").to_euler()

            tile_fp = os.path.join(tmp_dir, f"tile_{idx}.png")
            scene.render.filepath = tile_fp
            bpy.ops.render.render(write_still=True)

            # Read rendered tile via bpy.data.images (no Pillow dependency in Blender 5.3!)
            img = bpy.data.images.load(tile_fp)
            px = np.array(img.pixels[:], dtype=np.float32).reshape((tile_h, tile_w, 4))
            # Blender image origin is bottom-left; place row 0 on top half (y = tile_h..2*tile_h)
            r_idx = idx // cols
            c_idx = idx % cols
            y0 = (rows - 1 - r_idx) * tile_h
            x0 = c_idx * tile_w
            canvas[y0:y0 + tile_h, x0:x0 + tile_w, :] = px
            bpy.data.images.remove(img)

        # Crisp dark 2px grid borders between tiles
        for r in range(1, rows):
            canvas[r * tile_h - 2:r * tile_h + 2, :, :3] = 0.08
        for c in range(1, cols):
            canvas[:, c * tile_w - 2:c * tile_w + 2, :3] = 0.08

        os.makedirs(os.path.dirname(out_png), exist_ok=True)
        out_img = bpy.data.images.new("QA_ContactSheet", width=cols * tile_w, height=rows * tile_h, alpha=True)
        out_img.pixels.foreach_set(canvas.ravel())
        out_img.filepath_raw = out_png
        out_img.file_format = "PNG"
        out_img.save()
        bpy.data.images.remove(out_img)
        print(f"[QA SHEET] Saved 1920x1080 Cycles studio contact sheet -> {out_png}")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


# ---------------------------------------------------------------------------
# Main Build Pipeline
# ---------------------------------------------------------------------------

def main() -> int:
    os.makedirs(TRAFFIC_DIR, exist_ok=True)
    os.makedirs(WORLD_PROPS_DIR, exist_ok=True)

    roster = [
        {
            "builder": build_traffic_motorbike,
            "path": os.path.join(TRAFFIC_DIR, "traffic_vn_motorbike.glb"),
            "nodes": ["Body", "Handlebar", "Wheel_F", "Wheel_R"],
            "tris": (1250, 1750),
            "qa_paint_rgb": (0.72, 0.11, 0.11),
            "qa_cargo_rgb": None,
            "use_vcol_preview": False,
            "qa_az_deg": 135.0,
            "qa_el_deg": 18.0,
            "qa_dist_mul": 1.85,
        },
        {
            "builder": build_traffic_sedan,
            "path": os.path.join(TRAFFIC_DIR, "traffic_vn_sedan.glb"),
            "nodes": ["Body", "Wheel_FL", "Wheel_FR", "Wheel_RL", "Wheel_RR"],
            "tris": (1900, 2600),
            "qa_paint_rgb": (0.52, 0.56, 0.62),
            "qa_cargo_rgb": None,
            "use_vcol_preview": False,
            "qa_az_deg": 132.0,
            "qa_el_deg": 18.0,
            "qa_dist_mul": 1.72,
        },
        {
            "builder": build_traffic_suv_pickup,
            "path": os.path.join(TRAFFIC_DIR, "traffic_vn_suv_pickup.glb"),
            "nodes": ["Body", "Wheel_FL", "Wheel_FR", "Wheel_RL", "Wheel_RR"],
            "tris": (2100, 2850),
            "qa_paint_rgb": (0.10, 0.22, 0.46),
            "qa_cargo_rgb": None,
            "use_vcol_preview": False,
            "qa_az_deg": 132.0,
            "qa_el_deg": 19.0,
            "qa_dist_mul": 1.74,
        },
        {
            "builder": build_traffic_box_truck,
            "path": os.path.join(TRAFFIC_DIR, "traffic_vn_box_truck.glb"),
            "nodes": ["Body", "Wheel_FL", "Wheel_FR", "Wheel_RL", "Wheel_RR"],
            "tris": (2100, 2950),
            "qa_paint_rgb": (0.80, 0.82, 0.84),
            "qa_cargo_rgb": (0.74, 0.77, 0.80),
            "use_vcol_preview": False,
            "qa_az_deg": 132.0,
            "qa_el_deg": 20.0,
            "qa_dist_mul": 1.74,
        },
        {
            "builder": build_traffic_flatbed_truck,
            "path": os.path.join(TRAFFIC_DIR, "traffic_vn_flatbed_truck.glb"),
            "nodes": ["Body", "Wheel_FL", "Wheel_FR", "Wheel_RL", "Wheel_RR"],
            "tris": (2000, 2900),
            "qa_paint_rgb": (0.12, 0.34, 0.64),
            "qa_cargo_rgb": (0.18, 0.36, 0.56),
            "use_vcol_preview": False,
            "qa_az_deg": 134.0,
            "qa_el_deg": 20.0,
            "qa_dist_mul": 1.72,
        },
        {
            "builder": build_traffic_container_tractor,
            "path": os.path.join(TRAFFIC_DIR, "traffic_vn_container_tractor.glb"),
            "nodes": ["Body", "Wheel_FL", "Wheel_FR", "Wheel_RL", "Wheel_RR", "Wheel_TL", "Wheel_TR"],
            "tris": (2500, 3450),
            "qa_paint_rgb": (0.80, 0.82, 0.84),
            "qa_cargo_rgb": (0.58, 0.16, 0.12),
            "use_vcol_preview": False,
            "qa_az_deg": 140.0,
            "qa_el_deg": 18.0,
            "qa_dist_mul": 1.62,
        },
        {
            "builder": build_traffic_coach_45,
            "path": os.path.join(TRAFFIC_DIR, "traffic_vn_coach_45.glb"),
            "nodes": ["Body", "Wheel_FL", "Wheel_FR", "Wheel_RL", "Wheel_RR"],
            "tris": (2500, 3450),
            "qa_paint_rgb": (0.10, 0.38, 0.54),
            "qa_cargo_rgb": None,
            "use_vcol_preview": False,
            "qa_az_deg": 136.0,
            "qa_el_deg": 18.0,
            "qa_dist_mul": 1.66,
        },
        {
            "builder": build_prop_motorbike_row,
            "path": os.path.join(WORLD_PROPS_DIR, "prop_vn_motorbike_row.glb"),
            "nodes": ["MotorbikeRow"],
            "tris": (2400, 3150),
            "qa_paint_rgb": (1.0, 1.0, 1.0),
            "qa_cargo_rgb": None,
            "use_vcol_preview": True,
            "qa_az_deg": 130.0,
            "qa_el_deg": 22.0,
            "qa_dist_mul": 1.80,
        },
    ]

    traffic_only = "--traffic-only" in sys.argv
    active_roster = roster[:7] if traffic_only else roster
    print(f"=== Building & Verifying {len(active_roster)} Base Traffic & Parked Vietnamese Vehicles (ADR-0008 Rev 6.4) ===")
    all_stats = []
    for item in active_roster:
        objs = item["builder"]()
        st = export_vehicle_glb(objs, item["path"], item["nodes"], item["tris"][0], item["tris"][1])
        all_stats.append(st)

    total_kb_base = sum(s["kb"] for s in all_stats[:7])
    if len(all_stats) > 7:
        print(f"\n=== Summary: 7 Base Traffic GLBs = {total_kb_base:.1f} KB ({total_kb_base/1024.0:.2f} MB) | + prop_vn_motorbike_row = {all_stats[7]['kb']:.1f} KB ===")
    else:
        print(f"\n=== Summary: 7 Base Traffic GLBs = {total_kb_base:.1f} KB ({total_kb_base/1024.0:.2f} MB) (--traffic-only) ===")

    if "--skip-qa-render" not in sys.argv and not traffic_only:
        render_qa_contact_sheet(roster, QA_SHEET_PATH)

    failed = [s for s in all_stats if s.get("issues")]
    if failed:
        print(f"\n[FAIL] {len(failed)} vehicle(s) have gate issues!")
        return 1
    print(f"\n[PASS] ALL {len(all_stats)} VEHICLES PASSED 100% OF ADR-0008 REV 6.4 GATES!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
