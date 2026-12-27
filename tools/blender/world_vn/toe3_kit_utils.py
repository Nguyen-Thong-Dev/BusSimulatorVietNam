#!/usr/bin/env python3
"""Permanent TOE3-Grade Blender 5.3 Modular Architecture & Foliage Toolkit.

Authority: ADR-0008 Rev 6.0 (v0.2.6 TOE3 Sample Kit + reusable for seg_02..seg_09).
Provides:
  - clear_blender_scene(): safe scene/data-block purge (NEVER calls read_factory_settings()).
  - apply_spherical_normals(): radial outward custom split normals for soft TOE3 canopy shading
    using native Blender 5.3 mesh.normals_split_custom_set() (zero deprecated use_auto_smooth).
  - build_tight_leaf_card_verts(): 8-vertex / 6-tri tight-cropped octagon cutting ~22% empty
    alpha corners vs full quads to reduce mobile GPU overdraw.
  - set_vertex_color(): clean BYTE_COLOR CORNER attribute exported as glTF COLOR_0.
  - make_external_pbr_mat(): Principled BSDF referencing assets/world_vn/textures/*.
  - export_toe3_glb(): binary GLB export enforcing external relative ../textures/ URIs,
    alphaMode='MASK' + alphaCutoff=0.45 + doubleSided=true on foliage, doubleSided=false on opaque.

Coordinate convention:
  - Godot metric space: X=Right, Y=Up (ground flush at Y=0.0), +Z=Front / -Z=Forward.
  - Blender local space: g2b(gx, gy, gz) = (gx, -gz, gy) (X=Right, Y=Back-to-Front, Z=Up),
    exported with export_yup=True so GLB binary vertices/normals land directly in Godot space.
"""

import json
import math
import os
import shutil
import struct
import tempfile

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
WORLD_VN_DIR = os.path.join(REPO_ROOT, "assets", "world_vn")
TEX_DIR = os.path.join(WORLD_VN_DIR, "textures")
MODULAR_DIR = os.path.join(WORLD_VN_DIR, "modular")
FOLIAGE_DIR = os.path.join(WORLD_VN_DIR, "foliage")
QA_DIR = os.path.join(REPO_ROOT, "_staging", "world_vn_qa")

# Balanced 6-triangle strip triangulation of a CCW 8-vertex convex octagon (0 extra vertices).
OCTAGON_TRIS = (
    (0, 1, 7),
    (1, 2, 7),
    (2, 6, 7),
    (2, 3, 6),
    (3, 5, 6),
    (3, 4, 5),
)


def g2b(gx: float, gy: float, gz: float) -> Vector:
    """Convert Godot (X Right, Y Up, Z Back/+Front) to Blender (X Right, Y -Z, Z Up)."""
    return Vector((float(gx), -float(gz), float(gy)))


def g2b_dir(dx: float, dy: float, dz: float) -> Vector:
    """Convert a Godot direction vector to Blender direction space."""
    return Vector((float(dx), -float(dz), float(dy)))


def clear_blender_scene() -> None:
    """Safely clear all Blender scene objects & unused data-blocks without read_factory_settings()."""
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


def apply_spherical_normals(
    obj,
    center=None,
    blend: float = 0.88,
    upward_bias: float = 0.22,
    only_materials=None,
) -> dict:
    """Bake smooth radial outward spherical normals onto a mesh object in Blender 5.3.

    Parameters:
      obj: Blender MESH object (Blender Z-up local space).
      center: Optional 3D center in object local Blender coords (defaults to target vertex centroid).
      blend: Weight in [0..1] blending geometric face normal -> radial outward spherical normal.
      upward_bias: Subtle skyward (+Z in Blender / +Y in Godot) bias for soft sunlit canopy shading.
      only_materials: Optional set/list of material names to restrict spherical normals to.

    Uses Blender 5.3 native mesh.normals_split_custom_set() (never deprecated use_auto_smooth).
    """
    mesh = obj.data
    assert mesh is not None and isinstance(mesh, bpy.types.Mesh), "apply_spherical_normals requires a MESH object"

    mat_filter = set(only_materials) if only_materials is not None else None
    mat_names = [m.name if m is not None else "" for m in mesh.materials]

    target_polys = []
    target_v_indices = set()
    for poly in mesh.polygons:
        if mat_filter is None:
            is_target = True
        else:
            mname = mat_names[poly.material_index] if poly.material_index < len(mat_names) else ""
            is_target = mname in mat_filter
        if is_target:
            poly.use_smooth = True
            target_polys.append(poly.index)
            for vi in poly.vertices:
                target_v_indices.add(vi)

    if not target_v_indices:
        return {"center": (0.0, 0.0, 0.0), "loop_count": 0, "radial_pass_ratio": 0.0}

    if center is None:
        acc = Vector((0.0, 0.0, 0.0))
        for vi in target_v_indices:
            acc += mesh.vertices[vi].co
        center_vec = acc / float(len(target_v_indices))
    else:
        center_vec = Vector((float(center[0]), float(center[1]), float(center[2])))

    target_poly_set = set(target_polys)
    up_vec = Vector((0.0, 0.0, float(upward_bias)))
    b_clamped = max(0.0, min(1.0, float(blend)))

    loop_normals = [(0.0, 0.0, 1.0)] * len(mesh.loops)
    radial_pass = 0
    radial_total = 0

    for poly in mesh.polygons:
        p_nrm = poly.normal.copy()
        if p_nrm.length < 1e-6:
            p_nrm = Vector((0.0, 0.0, 1.0))
        else:
            p_nrm.normalize()

        is_target = poly.index in target_poly_set
        for li in poly.loop_indices:
            vi = mesh.loops[li].vertex_index
            if not is_target:
                vn = mesh.vertices[vi].normal.copy()
                if vn.length < 1e-6:
                    vn = p_nrm
                else:
                    vn.normalize()
                loop_normals[li] = (vn.x, vn.y, vn.z)
                continue

            v_co = mesh.vertices[vi].co
            d = v_co - center_vec
            if d.length < 1e-5:
                r_vec = Vector((0.0, 0.0, 1.0))
            else:
                r_vec = d.normalized()

            sph = r_vec + up_vec
            if sph.length < 1e-5:
                sph = Vector((0.0, 0.0, 1.0))
            else:
                sph.normalize()

            # Orient double-sided card geometric normal into the outward hemisphere before blending
            geo = p_nrm if p_nrm.dot(r_vec) >= 0.0 else -p_nrm
            final_n = geo * (1.0 - b_clamped) + sph * b_clamped
            if final_n.length < 1e-5:
                final_n = sph
            else:
                final_n.normalize()

            loop_normals[li] = (final_n.x, final_n.y, final_n.z)
            radial_total += 1
            if final_n.dot(r_vec) >= 0.65:
                radial_pass += 1

    mesh.normals_split_custom_set(loop_normals)
    mesh.update()

    pass_ratio = float(radial_pass) / float(max(1, radial_total))
    return {
        "center": (round(center_vec.x, 4), round(center_vec.y, 4), round(center_vec.z, 4)),
        "loop_count": radial_total,
        "radial_pass_ratio": round(pass_ratio, 4),
    }


def build_tight_leaf_card_verts(
    center,
    size_w: float,
    size_h: float,
    normal_dir,
    up_dir,
    uv_rect,
    corner_cut: float = 0.33,
):
    """Build an 8-vertex / 6-tri tight-cropped octagonal leaf card.

    Trims empty alpha corners by ~21.8% (at corner_cut=0.33) compared to full quads while
    retaining ~97.7% of opaque leaf silhouette pixels to slash mobile GPU fragment overdraw.

    Parameters:
      center: 3D card center (Blender space Vector or 3-tuple).
      size_w: Card width in meters.
      size_h: Card height in meters.
      normal_dir: Outward card normal direction (Blender space).
      up_dir: Card local up hint direction (Blender space).
      uv_rect: (u0, v0, u1, v1) in Blender UV space (v=0 bottom, v=1 top).
      corner_cut: Fractional chamfer along each edge (default 0.33 -> ~21.8% area trim).

    Returns:
      (verts, uvs, tris):
        verts: list of 8 mathutils.Vector positions (CCW when viewed from +normal_dir).
        uvs: list of 8 (u, v) tuples mapped inside uv_rect.
        tris: tuple of 6 (i0, i1, i2) triangle index tuples.
    """
    c_vec = Vector((float(center[0]), float(center[1]), float(center[2])))
    n_vec = Vector((float(normal_dir[0]), float(normal_dir[1]), float(normal_dir[2])))
    if n_vec.length < 1e-6:
        n_vec = Vector((0.0, 0.0, 1.0))
    else:
        n_vec.normalize()

    u_hint = Vector((float(up_dir[0]), float(up_dir[1]), float(up_dir[2])))
    if u_hint.length < 1e-6 or abs(n_vec.dot(u_hint.normalized())) > 0.985:
        u_hint = Vector((0.0, 0.0, 1.0)) if abs(n_vec.z) < 0.90 else Vector((1.0, 0.0, 0.0))
    else:
        u_hint.normalize()

    # Right-handed basis (right, up, n_vec) so CCW in (right, up) has face normal +n_vec
    right = u_hint.cross(n_vec).normalized()
    up = n_vec.cross(right).normalized()

    hw = float(size_w) * 0.5
    hh = float(size_h) * 0.5
    c = max(0.05, min(0.95, 1.0 - 2.0 * float(corner_cut)))

    # 8 CCW perimeter coordinates in [-1..+1] local card space
    oct_2d = (
        (-c, -1.0),
        (c, -1.0),
        (1.0, -c),
        (1.0, c),
        (c, 1.0),
        (-c, 1.0),
        (-1.0, c),
        (-1.0, -c),
    )

    u0, v0, u1, v1 = uv_rect
    verts = []
    uvs = []
    for lx, ly in oct_2d:
        pos = c_vec + right * (lx * hw) + up * (ly * hh)
        verts.append(pos)
        u = u0 + (u1 - u0) * (0.5 * (lx + 1.0))
        v = v0 + (v1 - v0) * (0.5 * (ly + 1.0))
        uvs.append((u, v))

    return verts, uvs, OCTAGON_TRIS


def bm_add_tight_leaf_card_g(
    bm,
    center_g,
    size_w: float,
    size_h: float,
    normal_dir_g,
    up_dir_g,
    uv_rect,
    mat_idx: int = 0,
    corner_cut: float = 0.33,
):
    """Add a tight-cropped 8-vert / 6-tri octagonal leaf card in Godot metric space into a BMesh."""
    verts_b, uvs, tris = build_tight_leaf_card_verts(
        center=g2b(*center_g),
        size_w=size_w,
        size_h=size_h,
        normal_dir=g2b_dir(*normal_dir_g),
        up_dir=g2b_dir(*up_dir_g),
        uv_rect=uv_rect,
        corner_cut=corner_cut,
    )
    bm_verts = [bm.verts.new(v) for v in verts_b]
    uv_layer = bm.loops.layers.uv.verify()
    faces = []
    for i0, i1, i2 in tris:
        f = bm.faces.new((bm_verts[i0], bm_verts[i1], bm_verts[i2]))
        f.material_index = mat_idx
        for lp, idx in zip(f.loops, (i0, i1, i2)):
            lp[uv_layer].uv = uvs[idx]
        faces.append(f)
    return faces


def set_vertex_color(obj, rgba=(1.0, 1.0, 1.0, 1.0), layer_name: str = "Color") -> None:
    """Create or fill a BYTE_COLOR CORNER vertex color attribute for clean glTF COLOR_0 export."""
    mesh = obj.data
    assert mesh is not None and isinstance(mesh, bpy.types.Mesh), "set_vertex_color requires a MESH object"

    col_attr = mesh.color_attributes.get(layer_name)
    if col_attr is not None and (col_attr.domain != "CORNER" or col_attr.data_type != "BYTE_COLOR"):
        mesh.color_attributes.remove(col_attr)
        col_attr = None
    if col_attr is None:
        col_attr = mesh.color_attributes.new(name=layer_name, type="BYTE_COLOR", domain="CORNER")

    c_tuple = (float(rgba[0]), float(rgba[1]), float(rgba[2]), float(rgba[3]))
    n_corners = len(col_attr.data)
    if n_corners > 0:
        col_attr.data.foreach_set("color", c_tuple * n_corners)

    idx = list(mesh.color_attributes).index(col_attr)
    mesh.color_attributes.active_color_index = idx
    try:
        mesh.color_attributes.render_color_index = idx
    except Exception:
        pass
    mesh.update()


def _resolve_tex_path(tex_path_or_name: str) -> str:
    if os.path.isabs(tex_path_or_name) and os.path.isfile(tex_path_or_name):
        return tex_path_or_name
    cand = os.path.join(TEX_DIR, os.path.basename(tex_path_or_name))
    assert os.path.isfile(cand), f"Missing external world_vn texture: {cand}"
    return cand


def _load_external_image(tex_path_or_name: str, colorspace: str = "sRGB"):
    path = _resolve_tex_path(tex_path_or_name)
    fname = os.path.basename(path)
    img = bpy.data.images.load(path, check_existing=True)
    img.name = fname
    try:
        img.colorspace_settings.name = colorspace
    except Exception:
        pass
    return img


def make_external_pbr_mat(
    name: str,
    albedo_path: str,
    normal_path: str = None,
    orm_path: str = None,
    roughness: float = 0.84,
    metallic: float = 0.0,
    alpha_mask: bool = False,
    double_sided: bool = False,
    normal_strength: float = 0.90,
):
    """Build a clean Principled BSDF material referencing existing assets/world_vn/textures/ sheets."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    bsdf.inputs["Roughness"].default_value = float(roughness)
    bsdf.inputs["Metallic"].default_value = float(metallic)

    if albedo_path:
        t_alb = nt.nodes.new("ShaderNodeTexImage")
        t_alb.image = _load_external_image(albedo_path, "sRGB")
        nt.links.new(t_alb.outputs["Color"], bsdf.inputs["Base Color"])
        if alpha_mask:
            nt.links.new(t_alb.outputs["Alpha"], bsdf.inputs["Alpha"])

    if orm_path:
        t_orm = nt.nodes.new("ShaderNodeTexImage")
        t_orm.image = _load_external_image(orm_path, "Non-Color")
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
        nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
        nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    if normal_path:
        t_nrm = nt.nodes.new("ShaderNodeTexImage")
        t_nrm.image = _load_external_image(normal_path, "Non-Color")
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = float(normal_strength)
        nt.links.new(t_nrm.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    mat.use_backface_culling = not double_sided
    return mat


def make_reflective_glass_mat(
    name: str = "mat_toe3_reflective_glass",
    tint=(0.14, 0.22, 0.30, 1.0),
    roughness: float = 0.09,
    metallic: float = 0.18,
):
    """Build a dedicated low-roughness sky-reflective architectural glass material (+0 B VRAM).

    Separates crisp specular glazing (roughness <= 0.12) cleanly from matte stucco/concrete walls
    (roughness >= 0.80) per ADR-0008 Rev 6.1.
    """
    existing = bpy.data.materials.get(name)
    if existing is not None:
        return existing
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    bsdf.inputs["Base Color"].default_value = (float(tint[0]), float(tint[1]), float(tint[2]), float(tint[3]))
    bsdf.inputs["Roughness"].default_value = min(0.12, max(0.03, float(roughness)))
    bsdf.inputs["Metallic"].default_value = float(metallic)
    if "IOR" in bsdf.inputs:
        bsdf.inputs["IOR"].default_value = 1.52
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.72

    mat.use_backface_culling = True
    return mat


def _fibonacci_hemisphere_dirs(n_samples: int):
    """Deterministic cosine-weighted upper-hemisphere unit directions (dz >= 0.12)."""
    golden = math.pi * (3.0 - math.sqrt(5.0))
    dirs = []
    n = max(4, int(n_samples))
    for i in range(n):
        # Stratified u in [0.06..0.96] -> avoids grazing self-hits and poles
        u = 0.06 + 0.90 * ((i + 0.5) / float(n))
        r = math.sqrt(max(0.0, 1.0 - u * u))
        theta = golden * i
        dirs.append((r * math.cos(theta), r * math.sin(theta), u))
    return dirs


def apply_bevel_weighted_normals(
    obj,
    width_m: float = 0.025,
    angle_limit_deg: float = 35.0,
    only_materials=None,
    min_edge_len_m: float = 0.18,
    max_edge_count: int = None,
) -> dict:
    """Apply clean 1-segment architectural bevel + Face-Area Weighted Split Normals (Blender 5.3 native).

    Skips open boundary edges, tiny sub-detail bars (< min_edge_len_m), and ground-contact edges
    (z <= 0.002m) so ground flush seating (Y=0.0) and poly budgets remain rock-solid.
    Uses native Blender 5.3 mesh.normals_split_custom_set() (zero deprecated use_auto_smooth).
    """
    mesh = obj.data
    assert mesh is not None and isinstance(mesh, bpy.types.Mesh), "apply_bevel_weighted_normals requires a MESH object"

    mat_filter = set(only_materials) if only_materials is not None else None
    mat_names = [m.name if m is not None else "" for m in mesh.materials]
    ang_lim = math.radians(float(angle_limit_deg))

    bm = bmesh.new()
    bm.from_mesh(mesh)
    # Weld coincident per-quad corners into clean manifold edges (preserves per-loop UV seams 100%!)
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=0.0015)
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.normal_update()

    cand_edges = []
    for e in bm.edges:
        if len(e.link_faces) != 2:
            continue
        if e.calc_length() < float(min_edge_len_m):
            continue
        # Never disturb flush ground-seating footprint edges at z=0.0
        if e.verts[0].co.z <= 0.002 and e.verts[1].co.z <= 0.002:
            continue
        if mat_filter is not None:
            ok_mat = True
            for f in e.link_faces:
                mn = mat_names[f.material_index] if f.material_index < len(mat_names) else ""
                if mn not in mat_filter:
                    ok_mat = False
                    break
            if not ok_mat:
                continue
        # Strictly bevel CONVEX outer architectural corners using exact half-space test
        # (rejects concave interior joints -> zero AABB expansion & crisp interior AO creases!)
        f0, f1 = e.link_faces[0], e.link_faces[1]
        ang = e.calc_face_angle(0.0)
        if ang >= ang_lim:
            emid = (e.verts[0].co + e.verts[1].co) * 0.5
            is_convex = (
                ((f1.calc_center_median() - emid).dot(f0.normal) < -1e-4)
                and ((f0.calc_center_median() - emid).dot(f1.normal) < -1e-4)
            )
            if is_convex:
                cand_edges.append((e.calc_length(), e))

    if max_edge_count is not None and len(cand_edges) > int(max_edge_count):
        cand_edges.sort(key=lambda item: item[0], reverse=True)
        cand_edges = cand_edges[:int(max_edge_count)]

    target_edges = [e for _, e in cand_edges]
    beveled_count = len(target_edges)
    if target_edges and width_m > 0.0:
        orig_min = [min(v.co[i] for v in bm.verts) for i in range(3)]
        orig_max = [max(v.co[i] for v in bm.verts) for i in range(3)]
        bmesh.ops.bevel(
            bm,
            geom=target_edges,
            offset=float(width_m),
            offset_type="OFFSET",
            segments=1,
            profile=0.5,
            affect="EDGES",
            clamp_overlap=True,
            loop_slide=False,
        )
        # Preserve exact architectural AABB footprint (prevents open-boundary bevel endpoint slide!)
        for v in bm.verts:
            for i in range(3):
                if v.co[i] < orig_min[i]:
                    v.co[i] = orig_min[i]
                elif v.co[i] > orig_max[i]:
                    v.co[i] = orig_max[i]
        # Clean any degenerate edges produced by AABB clamping and keep topology quads/tris only
        bmesh.ops.dissolve_degenerate(bm, dist=1e-4, edges=list(bm.edges))
        ngons = [f for f in bm.faces if len(f.verts) > 4]
        if ngons:
            bmesh.ops.triangulate(bm, faces=ngons)

    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    mesh.validate(verbose=False)

    # Compute Face-Area Weighted Split Normals (weight = area^2 so large flat walls stay optically flat
    # while 1-segment beveled edges catch crisp soft highlights!)
    n_polys = len(mesh.polygons)
    mesh.polygons.foreach_set("use_smooth", [True] * n_polys)
    mesh.update()

    # Build vertex -> incident polygons adjacency
    v_polys = [[] for _ in range(len(mesh.vertices))]
    p_norms = []
    p_weights = []
    for p in mesh.polygons:
        pn = p.normal.copy()
        if pn.length < 1e-6:
            pn = Vector((0.0, 0.0, 1.0))
        else:
            pn.normalize()
        p_norms.append(pn)
        p_weights.append(max(1e-6, float(p.area)) ** 2.0)
        for vi in p.vertices:
            v_polys[vi].append(p.index)

    smooth_cos = math.cos(math.radians(66.0))
    loop_normals = [(0.0, 0.0, 1.0)] * len(mesh.loops)
    for p in mesh.polygons:
        pn = p_norms[p.index]
        for li in p.loop_indices:
            vi = mesh.loops[li].vertex_index
            acc = Vector((0.0, 0.0, 0.0))
            for pi_nb in v_polys[vi]:
                nb_n = p_norms[pi_nb]
                if pn.dot(nb_n) >= smooth_cos:
                    acc += nb_n * p_weights[pi_nb]
            if acc.length < 1e-6:
                acc = pn
            else:
                acc.normalize()
            loop_normals[li] = (acc.x, acc.y, acc.z)

    mesh.normals_split_custom_set(loop_normals)
    mesh.update()
    mesh.calc_loop_triangles()
    print(f"  [BEVEL+WN] {obj.name:32s} | beveled_edges={beveled_count:3d} | tris={len(mesh.loop_triangles):4d}")
    return {
        "beveled_edges": beveled_count,
        "tris": len(mesh.loop_triangles),
    }


def bake_vertex_ao_and_dirt(
    obj,
    dirt_height_m: float = 0.80,
    dirt_min: float = 0.62,
    ao_samples: int = 16,
    ao_dist_m: float = 1.80,
    ao_strength: float = 0.38,
    layer_name: str = "Color",
    bvh_objs=None,
    only_materials=None,
    preserve_white_materials=None,
    ground_dirt_tint=(0.97, 0.94, 0.87),
) -> dict:
    """Bake real BVH raytraced crevice Ambient Occlusion + Ground Dirt/Moisture Gradient into COLOR_0.

    Casts deterministic Fibonacci hemisphere rays against all meshes in bvh_objs (defaults to [obj])
    and combines crevice occlusion with a smooth ground-height dirt gradient along Blender Z-up
    (z=0.0 ground flush -> dirt_height_m). Preserves any existing Blender 5.3 custom split normals!
    """
    mesh = obj.data
    assert mesh is not None and isinstance(mesh, bpy.types.Mesh), "bake_vertex_ao_and_dirt requires a MESH object"

    # Build combined BVH in world space so multi-object assemblies occlude each other accurately
    src_objs = list(bvh_objs) if bvh_objs else [obj]
    bm_bvh = bmesh.new()
    for src in src_objs:
        if src is None or src.type != "MESH" or src.data is None:
            continue
        tmp_bm = bmesh.new()
        tmp_bm.from_mesh(src.data)
        tmp_bm.transform(src.matrix_world)
        # Copy into combined bmesh
        v_map = [bm_bvh.verts.new(v.co) for v in tmp_bm.verts]
        for f in tmp_bm.faces:
            try:
                bm_bvh.faces.new([v_map[v.index] for v in f.verts])
            except ValueError:
                pass
        tmp_bm.free()
    bmesh.ops.triangulate(bm_bvh, faces=bm_bvh.faces)
    bvh = BVHTree.FromBMesh(bm_bvh)
    bm_bvh.free()

    mat_names = [m.name if m is not None else "" for m in mesh.materials]
    only_set = set(only_materials) if only_materials is not None else None
    white_set = set(preserve_white_materials) if preserve_white_materials is not None else set()

    hemi_dirs = _fibonacci_hemisphere_dirs(ao_samples)
    n_samp = float(len(hemi_dirs))
    inv_dist = 1.0 / max(1e-4, float(ao_dist_m))
    mw = obj.matrix_world
    mw_rot = mw.to_3x3()

    col_attr = mesh.color_attributes.get(layer_name)
    if col_attr is not None and (col_attr.domain != "CORNER" or col_attr.data_type != "BYTE_COLOR"):
        mesh.color_attributes.remove(col_attr)
        col_attr = None
    if col_attr is None:
        col_attr = mesh.color_attributes.new(name=layer_name, type="BYTE_COLOR", domain="CORNER")

    n_loops = len(mesh.loops)
    c_flat = [1.0] * (n_loops * 4)
    min_luma = 1.0
    max_luma = 0.0
    gr_r, gr_g, gr_b = float(ground_dirt_tint[0]), float(ground_dirt_tint[1]), float(ground_dirt_tint[2])

    for poly in mesh.polygons:
        mname = mat_names[poly.material_index] if poly.material_index < len(mat_names) else ""
        if mname in white_set or (only_set is not None and mname not in only_set):
            for li in poly.loop_indices:
                base = li * 4
                c_flat[base] = 1.0
                c_flat[base + 1] = 1.0
                c_flat[base + 2] = 1.0
                c_flat[base + 3] = 1.0
            continue

        pn_w = (mw_rot @ poly.normal)
        if pn_w.length < 1e-6:
            pn_w = Vector((0.0, 0.0, 1.0))
        else:
            pn_w.normalize()

        # Tangent frame aligned with geometric outward polygon normal
        up_h = Vector((0.0, 0.0, 1.0)) if abs(pn_w.z) < 0.92 else Vector((1.0, 0.0, 0.0))
        t1 = up_h.cross(pn_w).normalized()
        t2 = pn_w.cross(t1).normalized()
        p_cen_w = mw @ poly.center

        for li in poly.loop_indices:
            vi = mesh.loops[li].vertex_index
            v_w = mw @ mesh.vertices[vi].co
            # Pull ray origin slightly along face normal + slightly inward toward face center
            # so concave 90-deg crevices (window jambs, eaves, pier bases) never leak rays behind walls!
            in_dir = p_cen_w - v_w
            if in_dir.length > 1e-4:
                in_off = in_dir.normalized() * min(0.018, in_dir.length * 0.25)
            else:
                in_off = Vector((0.0, 0.0, 0.0))
            ray_orig = v_w + pn_w * 0.014 + in_off

            occ_acc = 0.0
            for dx, dy, dz in hemi_dirs:
                rdir = t1 * dx + t2 * dy + pn_w * dz
                hit_loc, _hn, _hi, hit_dist = bvh.ray_cast(ray_orig, rdir, float(ao_dist_m))
                if hit_loc is not None and hit_dist is not None:
                    w_occ = max(0.0, 1.0 - hit_dist * inv_dist) ** 1.15
                    occ_acc += w_occ
            occ = occ_acc / n_samp
            ao_f = max(0.46, 1.0 - float(ao_strength) * occ)

            # Ground dirt/moisture gradient along world Z height (z=0.0 ground flush -> dirt_height_m)
            if dirt_height_m > 1e-4:
                h = max(0.0, float(v_w.z))
                t = min(1.0, h / float(dirt_height_m))
                s = t * t * (3.0 - 2.0 * t)
                dirt_l = float(dirt_min) + (1.0 - float(dirt_min)) * s
                tr = gr_r + (1.0 - gr_r) * s
                tg = gr_g + (1.0 - gr_g) * s
                tb = gr_b + (1.0 - gr_b) * s
            else:
                dirt_l = 1.0
                tr, tg, tb = 1.0, 1.0, 1.0

            rc = max(0.32, min(1.0, dirt_l * tr * ao_f))
            gc = max(0.32, min(1.0, dirt_l * tg * ao_f))
            bc = max(0.30, min(1.0, dirt_l * tb * ao_f))

            base = li * 4
            c_flat[base] = rc
            c_flat[base + 1] = gc
            c_flat[base + 2] = bc
            c_flat[base + 3] = 1.0

            luma = 0.2126 * rc + 0.7152 * gc + 0.0722 * bc
            if luma < min_luma:
                min_luma = luma
            if luma > max_luma:
                max_luma = luma

    col_attr.data.foreach_set("color", c_flat)
    idx = list(mesh.color_attributes).index(col_attr)
    mesh.color_attributes.active_color_index = idx
    try:
        mesh.color_attributes.render_color_index = idx
    except Exception:
        pass
    mesh.update()

    if max_luma < min_luma:
        min_luma, max_luma = 1.0, 1.0
    return {
        "min_luma": round(min_luma, 4),
        "max_luma": round(max_luma, 4),
        "span": round(max_luma - min_luma, 4),
    }


def build_recessed_window_cutout(
    bm,
    center_g,
    width_m: float,
    height_m: float,
    depth_m: float,
    facing: str,
    mat_wall_idx: int,
    mat_frame_idx: int,
    mat_glass_idx: int,
    uv_jamb,
    uv_frame,
    uv_sill,
    mullions: int = 1,
    frame_proud_m: float = 0.045,
    sill_overhang_m: float = 0.11,
    add_lintel_hood: bool = True,
    add_outer_frame_bars: bool = True,
):
    """Build a true 3D recessed window cutout (12-18 cm depth) with sloped sill, frame & reflective glass.

    Parameters:
      center_g: (cx, cy, cz) on the OUTER wall surface in Godot metric space.
      width_m, height_m: Clear architectural window opening dimensions in meters.
      depth_m: Physical inward recess depth into the wall (recommended 0.12..0.18 m).
      facing: Outward wall normal direction: '+Z', '-Z', '+X', or '-X'.
      mat_wall_idx: Material index for recessed wall jambs & projecting stone/concrete sill/lintel.
      mat_frame_idx: Material index for raised aluminum/steel perimeter window frame & mullions.
      mat_glass_idx: Material index for the dedicated recessed sky-reflective glass pane.
    """
    cx, cy, cz = float(center_g[0]), float(center_g[1]), float(center_g[2])
    hw = float(width_m) * 0.5
    hh = float(height_m) * 0.5
    d = float(depth_m)

    # Local right (u_axis) and outward normal (n_axis) in Godot XZ so (u_axis x +Y == n_axis)
    # Check: for '+Z', u=(+1,0,0), n=(0,0,+1) -> (+1,0,0) x (0,1,0) = (0,0,+1) = n!
    basis_map = {
        "+Z": (Vector((1.0, 0.0, 0.0)), Vector((0.0, 0.0, 1.0))),
        "-Z": (Vector((-1.0, 0.0, 0.0)), Vector((0.0, 0.0, -1.0))),
        "+X": (Vector((0.0, 0.0, -1.0)), Vector((1.0, 0.0, 0.0))),
        "-X": (Vector((0.0, 0.0, 1.0)), Vector((-1.0, 0.0, 0.0))),
    }
    assert facing in basis_map, f"Unsupported window facing '{facing}' (use +Z/-Z/+X/-X)"
    u_ax, n_ax = basis_map[facing]
    v_ax = Vector((0.0, 1.0, 0.0))
    orig = Vector((cx, cy, cz))

    def _pt(u_val, v_val, n_val):
        p = orig + u_ax * u_val + v_ax * v_val + n_ax * n_val
        return (p.x, p.y, p.z)

    uv_layer = bm.loops.layers.uv.verify()

    def _quad(p0, p1, p2, p3, uv_box, midx):
        verts = [bm.verts.new(g2b(*p)) for p in (p0, p1, p2, p3)]
        f = bm.faces.new(verts)
        f.material_index = midx
        u0, v0, u1, v1 = uv_box
        for lp, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
            lp[uv_layer].uv = uv
        return f

    def _local_box(u0, u1, v0, v1, n0, n1, uv_box, midx, skip_back=True):
        # Front (+n), Right (+u), Left (-u), Top (+v), Bottom (-v), optional Back (-n)
        _quad(_pt(u0, v0, n1), _pt(u1, v0, n1), _pt(u1, v1, n1), _pt(u0, v1, n1), uv_box, midx)
        _quad(_pt(u1, v0, n1), _pt(u1, v0, n0), _pt(u1, v1, n0), _pt(u1, v1, n1), uv_box, midx)
        _quad(_pt(u0, v0, n0), _pt(u0, v0, n1), _pt(u0, v1, n1), _pt(u0, v1, n0), uv_box, midx)
        _quad(_pt(u0, v1, n1), _pt(u1, v1, n1), _pt(u1, v1, n0), _pt(u0, v1, n0), uv_box, midx)
        _quad(_pt(u0, v0, n0), _pt(u1, v0, n0), _pt(u1, v0, n1), _pt(u0, v0, n1), uv_box, midx)
        if not skip_back:
            _quad(_pt(u1, v0, n0), _pt(u0, v0, n0), _pt(u0, v1, n0), _pt(u1, v1, n0), uv_box, midx)

    # 1. Four Deep Recessed Opening Jambs (inward normals facing INTO opening for deep architectural shadow!)
    # Left jamb (+u normal): (-hw, -hh, -d) -> (-hw, -hh, 0) -> (-hw, +hh, 0) -> (-hw, +hh, -d)
    _quad(_pt(-hw, -hh, -d), _pt(-hw, -hh, 0.0), _pt(-hw, hh, 0.0), _pt(-hw, hh, -d), uv_jamb, mat_wall_idx)
    # Right jamb (-u normal)
    _quad(_pt(hw, -hh, 0.0), _pt(hw, -hh, -d), _pt(hw, hh, -d), _pt(hw, hh, 0.0), uv_jamb, mat_wall_idx)
    # Bottom recess sill (+v normal)
    _quad(_pt(-hw, -hh, 0.0), _pt(hw, -hh, 0.0), _pt(hw, -hh, -d), _pt(-hw, -hh, -d), uv_jamb, mat_wall_idx)
    # Top recess soffit (-v normal)
    _quad(_pt(-hw, hh, -d), _pt(hw, hh, -d), _pt(hw, hh, 0.0), _pt(-hw, hh, 0.0), uv_jamb, mat_wall_idx)

    # 2. Recessed Dedicated Sky-Reflective Glass Pane at depth -d (outward +n normal)
    _quad(_pt(-hw, -hh, -d), _pt(hw, -hh, -d), _pt(hw, hh, -d), _pt(-hw, hh, -d), (0.0, 0.0, 1.0, 1.0), mat_glass_idx)

    # 3. Raised Aluminum/Steel Perimeter Frame & Vertical Mullions sitting proud of recessed glass
    ft = 0.048
    fp = float(frame_proud_m)
    if add_outer_frame_bars:
        _local_box(-hw, -hw + ft, -hh, hh, -d, -d + fp, uv_frame, mat_frame_idx, skip_back=True)
        _local_box(hw - ft, hw, -hh, hh, -d, -d + fp, uv_frame, mat_frame_idx, skip_back=True)
        _local_box(-hw + ft, hw - ft, hh - ft, hh, -d, -d + fp, uv_frame, mat_frame_idx, skip_back=True)
        _local_box(-hw + ft, hw - ft, -hh, -hh + ft, -d, -d + fp, uv_frame, mat_frame_idx, skip_back=True)
    for mi in range(int(mullions)):
        frac = (mi + 1) / float(int(mullions) + 1)
        mu = -hw + width_m * frac
        _local_box(mu - 0.022, mu + 0.022, -hh + ft, hh - ft, -d, -d + fp, uv_frame, mat_frame_idx, skip_back=True)

    # 4. Projecting Sloped Stone/Concrete Window Sill & Optional Rain-Drip Lintel Hood (10-14 cm overhang)
    sh = 0.075
    so = float(sill_overhang_m)
    _local_box(-hw - 0.09, hw + 0.09, -hh - sh, -hh, -0.02, so, uv_sill, mat_wall_idx, skip_back=True)
    if add_lintel_hood:
        _local_box(-hw - 0.09, hw + 0.09, hh, hh + sh, -0.02, so, uv_sill, mat_wall_idx, skip_back=True)


def _match_texture_filename(img_entry: dict, tex_uri_map: dict, tex_files_lower: dict) -> str:
    raw_uri = os.path.basename(img_entry.get("uri", ""))
    raw_name = img_entry.get("name", "")
    # 1. Explicit tex_uri_map override match
    if tex_uri_map:
        for cand in (raw_uri, raw_name, os.path.splitext(raw_uri)[0], os.path.splitext(raw_name)[0]):
            if cand in tex_uri_map:
                return tex_uri_map[cand]
            for k, v in tex_uri_map.items():
                if k.lower() == cand.lower():
                    return v
    # 2. Direct lookup inside assets/world_vn/textures/
    for cand in (raw_uri, raw_name, raw_name + ".jpg", raw_name + ".png"):
        base = os.path.basename(cand)
        if base.lower() in tex_files_lower:
            return "../textures/" + tex_files_lower[base.lower()]
        stem_no_num = base.rsplit(".", 1)[0] if "." in base else base
        for ext in (".jpg", ".png"):
            if (stem_no_num + ext).lower() in tex_files_lower:
                return "../textures/" + tex_files_lower[(stem_no_num + ext).lower()]
    raise AssertionError(f"Could not resolve external ../textures/ URI for glTF image entry: {img_entry}")


def export_toe3_glb(
    objs,
    out_path: str,
    tex_uri_map: dict = None,
    foliage_mats=None,
) -> dict:
    """Export one or more Blender objects into a TOE3-compliant binary GLB with external URIs.

    Enforces:
      - export_normals=True, export_vertex_color='ACTIVE', export_tangents=False, export_texcoords=True
      - Strictly external relative ../textures/<file> URIs (ZERO embedded image buffers!)
      - occlusionTexture wired cleanly for ORM metallicRoughnessTexture materials
      - alphaMode='MASK' + alphaCutoff=0.45 + doubleSided=true on foliage_mats
      - doubleSided=false and non-BLEND on all opaque materials
    """
    if not isinstance(objs, (list, tuple)):
        objs = [objs]
    objs = list(objs)
    assert len(objs) > 0, "export_toe3_glb requires at least one object"

    # Normalize foliage_mats to dict {mat_name: cutoff}
    if foliage_mats is None:
        fol_dict = {}
    elif isinstance(foliage_mats, dict):
        fol_dict = {str(k): float(v) for k, v in foliage_mats.items()}
    else:
        fol_dict = {str(k): 0.45 for k in foliage_mats}

    bpy.ops.object.select_all(action="DESELECT")
    for obj in objs:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]

    # Collect mesh metrics & Godot-space AABB
    total_tris = 0
    xs, ys, zs = [], [], []
    for obj in objs:
        me = obj.data
        me.calc_loop_triangles()
        total_tris += len(me.loop_triangles)
        for v in me.vertices:
            wco = obj.matrix_world @ v.co
            xs.append(wco.x)
            ys.append(wco.z)
            zs.append(-wco.y)
    aabb = {
        "x": (round(min(xs), 3), round(max(xs), 3)),
        "y": (round(min(ys), 3), round(max(ys), 3)),
        "z": (round(min(zs), 3), round(max(zs), 3)),
    }

    tex_files_lower = {fn.lower(): fn for fn in os.listdir(TEX_DIR) if not fn.endswith(".import")}

    tmp_dir = tempfile.mkdtemp(prefix="bsvn_toe3_")
    try:
        tmp_gltf = os.path.join(tmp_dir, "out.gltf")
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
            export_image_format="AUTO",
            export_lights=False,
            export_cameras=False,
        )
        with open(tmp_gltf, "r", encoding="utf-8") as f:
            gltf = json.load(f)
        bin_path = os.path.join(tmp_dir, gltf["buffers"][0]["uri"])
        with open(bin_path, "rb") as f:
            bin_data = f.read()

        # 1. Enforce strictly external relative ../textures/<file> URIs (NEVER embedded!)
        for img_entry in gltf.get("images", []):
            uri = _match_texture_filename(img_entry, tex_uri_map or {}, tex_files_lower)
            assert uri.startswith("../textures/"), f"Expected ../textures/ URI, got {uri}"
            img_entry["uri"] = uri
            img_entry["name"] = os.path.splitext(os.path.basename(uri))[0]
            img_entry.pop("bufferView", None)
            img_entry.pop("mimeType", None)

        # 2. Enforce foliage MASK + doubleSided=true, opaque doubleSided=false, and ORM occlusionTexture
        textures = gltf.get("textures", [])
        images = gltf.get("images", [])
        patched_fol = 0
        for mat in gltf.get("materials", []):
            mname = mat.get("name", "")
            pbr = mat.get("pbrMetallicRoughness", {})
            mr_tex = pbr.get("metallicRoughnessTexture")
            if mr_tex is not None and "occlusionTexture" not in mat:
                tex_idx = mr_tex["index"]
                if tex_idx < len(textures):
                    src_idx = textures[tex_idx].get("source", -1)
                    if 0 <= src_idx < len(images) and "_orm" in images[src_idx].get("uri", "").lower():
                        mat["occlusionTexture"] = {"index": tex_idx, "strength": 0.85}

            if mname in fol_dict:
                mat["alphaMode"] = "MASK"
                mat["alphaCutoff"] = fol_dict[mname]
                mat["doubleSided"] = True
                patched_fol += 1
            else:
                mat["doubleSided"] = False
                if mat.get("alphaMode") == "BLEND":
                    mat.pop("alphaMode", None)

        assert patched_fol == len(fol_dict), (
            f"Expected {len(fol_dict)} foliage MASK mats in {out_path}, patched {patched_fol}"
        )

        # Verify COLOR_0 presence & compute actual binary glTF COLOR_0 luminance range
        has_color_0 = all(
            "COLOR_0" in prim.get("attributes", {})
            for mesh_g in gltf.get("meshes", [])
            for prim in mesh_g.get("primitives", [])
        )
        c0_min_l, c0_max_l = 1.0, 0.0
        if has_color_0:
            for mesh_g in gltf.get("meshes", []):
                for prim in mesh_g.get("primitives", []):
                    acc_idx = prim["attributes"]["COLOR_0"]
                    acc = gltf["accessors"][acc_idx]
                    bv = gltf["bufferViews"][acc["bufferView"]]
                    off0 = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
                    ct = acc["componentType"]
                    atype = acc["type"]
                    ncomp = 4 if atype == "VEC4" else 3
                    fmt_ch = {5121: ("B", 1, 255.0), 5123: ("H", 2, 65535.0), 5126: ("f", 4, 1.0)}.get(ct)
                    if fmt_ch is None:
                        continue
                    ch, sz, div = fmt_ch
                    stride = bv.get("byteStride", ncomp * sz)
                    for vi in range(acc["count"]):
                        vals = struct.unpack_from(f"<{ncomp}{ch}", bin_data, off0 + vi * stride)
                        r_v, g_v, b_v = vals[0] / div, vals[1] / div, vals[2] / div
                        lv = 0.2126 * r_v + 0.7152 * g_v + 0.0722 * b_v
                        if lv < c0_min_l:
                            c0_min_l = lv
                        if lv > c0_max_l:
                            c0_max_l = lv
        if c0_max_l < c0_min_l:
            c0_min_l, c0_max_l = 1.0, 1.0
        color_0_luma = {
            "min": round(c0_min_l, 3),
            "max": round(c0_max_l, 3),
            "span": round(c0_max_l - c0_min_l, 3),
        }

        # 3. Pack JSON + BIN into 4-byte aligned binary GLB (external texture URIs intact!)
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

    fsize = os.path.getsize(out_path)
    print(
        f"[TOE3 GLB] {os.path.basename(out_path):36s} | tris={total_tris:4d} | {fsize/1024:5.1f} KB | "
        f"COLOR_0={has_color_0} [{color_0_luma['min']:.3f}..{color_0_luma['max']:.3f} d={color_0_luma['span']:.3f}] | "
        f"X={aabb['x']} Y={aabb['y']} Z={aabb['z']}"
    )
    return {
        "path": out_path,
        "tris": total_tris,
        "bytes": fsize,
        "aabb": aabb,
        "has_color_0": has_color_0,
        "color_0_luma": color_0_luma,
    }
