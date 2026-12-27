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

        # Verify COLOR_0 presence across all exported primitives
        has_color_0 = all(
            "COLOR_0" in prim.get("attributes", {})
            for mesh_g in gltf.get("meshes", [])
            for prim in mesh_g.get("primitives", [])
        )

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
        f"COLOR_0={has_color_0} | X={aabb['x']} Y={aabb['y']} Z={aabb['z']}"
    )
    return {
        "path": out_path,
        "tris": total_tris,
        "bytes": fsize,
        "aabb": aabb,
        "has_color_0": has_color_0,
    }
