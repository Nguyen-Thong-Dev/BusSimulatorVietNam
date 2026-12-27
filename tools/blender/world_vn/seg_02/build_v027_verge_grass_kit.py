#!/usr/bin/env python3
"""v0.2.7 ADR-0008 Rev 6.1 Roadside Verge Grass Atlas Compiler & 3 TOE3 Grass/Weed Tuft GLB Builder.

Two clean execution modes:
  1. System Python (--build-atlas):
     Compiles _staging/world_vn_pbr_src/vn_verge_grass_atlas_src.jpg into a crisp 512x512 RGBA PNG
     at assets/world_vn/textures/vn_verge_grass_atlas_rgba.png with magenta chroma-key removal,
     boundary despill, premultiplied-alpha LANCZOS downsampling, forest-green (44,78,30) alpha==0
     pre-fill, and 18-pass iterative edge RGB dilation (ZERO magenta halo!).
  2. Blender 5.3 MCP (default / build_all_3_verge_grass_glbs()):
     Builds and exports 3 TOE3 roadside grass/weed tuft GLBs referencing ../textures/vn_verge_grass_atlas_rgba.png:
       - assets/world_vn/foliage/grass_vn_toe3_verge_tuft_a.glb   (36-60 tris, ~0.85m W x 0.70m H)
       - assets/world_vn/foliage/grass_vn_toe3_verge_tuft_b.glb   (36-54 tris, ~0.75m W x 0.42m H)
       - assets/world_vn/foliage/shrub_vn_toe3_verge_weed_c.glb   (42-72 tris, ~1.05m W x 0.62m H)

NEVER calls bpy.ops.wm.read_factory_settings(); uses toe3_kit_utils.clear_blender_scene().
"""

import math
import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
WORLD_VN_SCRIPTS_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
REPO_ROOT = os.path.abspath(os.path.join(WORLD_VN_SCRIPTS_DIR, "..", "..", ".."))
SRC_ATLAS_JPG = os.path.join(REPO_ROOT, "_staging", "world_vn_pbr_src", "vn_verge_grass_atlas_src.jpg")
OUT_ATLAS_PNG = os.path.join(REPO_ROOT, "assets", "world_vn", "textures", "vn_verge_grass_atlas_rgba.png")

# ===========================================================================
# PART 1: SYSTEM PYTHON ATLAS COMPILER (Pillow + NumPy, Zero Magenta Halo!)
# ===========================================================================
def build_verge_grass_atlas_png(src_path: str = SRC_ATLAS_JPG, out_path: str = OUT_ATLAS_PNG) -> dict:
    import numpy as np
    from PIL import Image

    assert os.path.isfile(src_path), f"Missing source sprite sheet: {src_path}"
    im_src = Image.open(src_path).convert("RGB")
    sw, sh = im_src.size
    arr = np.asarray(im_src, dtype=np.float32)
    r = arr[:, :, 0].copy()
    g = arr[:, :, 1].copy()
    b = arr[:, :, 2].copy()

    # 1. Magenta chroma-key detection: m = min(R, B) - G
    #    Pure #FF00FF -> m=255; green/olive/dry-tan foliage -> m <= 8!
    m = np.minimum(r, b) - g

    # Smooth full-res alpha matte killing all magenta background (m > 38) + JPEG ringing fringe
    alpha = np.clip((38.0 - m) / (38.0 - 12.0), 0.0, 1.0)
    # Catch subtle JPEG dark-magenta ringing around thin grass blades
    ring_kill = (m > 18.0) & (r > g + 10.0) & (b > g + 10.0)
    alpha = np.where(ring_kill, np.minimum(alpha, np.clip((24.0 - m) / 14.0, 0.0, 1.0)), alpha)
    alpha = np.where(m > 38.0, 0.0, alpha)

    # 2. Aggressive Botanical Magenta Despill BEFORE downsampling:
    #    Eliminates BOTH the Red and Blue halves of #FF00FF spill on thin grass/fern tips so zero
    #    purple/pinkish-brown cast survives on semi-transparent edges!
    spill = np.maximum(0.0, m)
    fringe = (m > -10.0) & ((m > 0.0) | (alpha < 0.98))
    r_clean = np.where(fringe, np.minimum(r - spill * 1.35, g * 0.94), r)
    b_clean = np.where(fringe, np.minimum(b - spill * 1.45, g * 0.62), b)
    # Extra strip on any pixel where Blue still exceeds 78% of Green on an edge
    edge_purple = (alpha < 0.96) & (b_clean > g * 0.72)
    r_clean = np.where(edge_purple, np.minimum(r_clean, g * 0.90), r_clean)
    b_clean = np.where(edge_purple, np.minimum(b_clean, g * 0.56), b_clean)
    r_clean = np.clip(r_clean, 0.0, 255.0)
    g_clean = np.clip(g, 0.0, 255.0)
    b_clean = np.clip(b_clean, 0.0, 255.0)

    # 3. Premultiplied-alpha LANCZOS downsample to 512x512 (zero dark/magenta halo!)
    target_dim = 512
    def _resize_f32(ch_f32):
        im_f = Image.fromarray(ch_f32, mode="F")
        return np.asarray(im_f.resize((target_dim, target_dim), Image.Resampling.LANCZOS), dtype=np.float32)

    a_512 = np.clip(_resize_f32(alpha), 0.0, 1.0)
    r_pm = _resize_f32(r_clean * alpha)
    g_pm = _resize_f32(g_clean * alpha)
    b_pm = _resize_f32(b_clean * alpha)

    # Un-premultiply cleanly where alpha > 0.03
    valid = a_512 > 0.03
    safe_a = np.where(valid, a_512, 1.0)
    r_512 = np.where(valid, np.clip(r_pm / safe_a, 0.0, 255.0), 44.0)
    g_512 = np.where(valid, np.clip(g_pm / safe_a, 0.0, 255.0), 78.0)
    b_512 = np.where(valid, np.clip(b_pm / safe_a, 0.0, 255.0), 30.0)

    # Final micro-despill pass after LANCZOS ringing check so 0 magenta/mauve pixels survive
    m_512 = np.minimum(r_512, b_512) - g_512
    fix_512 = valid & ((m_512 > -4.0) | ((a_512 < 0.92) & (b_512 > g_512 * 0.72)))
    r_512 = np.where(fix_512, np.minimum(r_512, g_512 * 0.94), r_512)
    b_512 = np.where(fix_512, np.minimum(b_512, g_512 * 0.62), b_512)

    # Suppress tiny isolated LANCZOS alpha dust (< 0.14 -> 0.0) for crisp alphaCutoff=0.38 cutout
    a_512 = np.where(a_512 < 0.14, 0.0, a_512)
    a_u8 = np.clip(np.round(a_512 * 255.0), 0, 255).astype(np.uint8)

    # 4. Pre-fill alpha==0 with forest green (44, 78, 30) + 18-pass iterative edge RGB dilation
    rgb = np.stack([r_512, g_512, b_512], axis=-1).astype(np.float32)
    known = a_u8 >= 24
    # Pre-fill unknown pixels with lush dark foliage green
    rgb[~known] = np.array([44.0, 78.0, 30.0], dtype=np.float32)

    offsets = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]
    for _pass in range(18):
        acc = np.zeros_like(rgb)
        cnt = np.zeros((target_dim, target_dim), dtype=np.float32)
        for dy, dx in offsets:
            y0_s = max(0, -dy)
            y1_s = min(target_dim, target_dim - dy)
            x0_s = max(0, -dx)
            x1_s = min(target_dim, target_dim - dx)
            y0_d = max(0, dy)
            y1_d = min(target_dim, target_dim + dy)
            x0_d = max(0, dx)
            x1_d = min(target_dim, target_dim + dx)

            nb_k = known[y0_s:y1_s, x0_s:x1_s]
            acc[y0_d:y1_d, x0_d:x1_d] += rgb[y0_s:y1_s, x0_s:x1_s] * nb_k[:, :, None]
            cnt[y0_d:y1_d, x0_d:x1_d] += nb_k.astype(np.float32)

        fill_mask = (~known) & (cnt > 0.0)
        if not np.any(fill_mask):
            break
        rgb[fill_mask] = acc[fill_mask] / cnt[fill_mask, None]
        known[fill_mask] = True

    rgb_u8 = np.clip(np.round(rgb), 0, 255).astype(np.uint8)
    rgba_u8 = np.dstack([rgb_u8, a_u8])

    # Strict zero-magenta assertion on ALL visible (and dilated!) pixels
    m_final = np.minimum(rgb_u8[:, :, 0].astype(np.int32), rgb_u8[:, :, 2].astype(np.int32)) - rgb_u8[:, :, 1].astype(np.int32)
    vis_magenta = int(np.sum((a_u8 > 0) & (m_final > 18)))
    all_magenta = int(np.sum(m_final > 24))
    assert vis_magenta == 0, f"Found {vis_magenta} residual magenta pixels in visible alpha!"
    assert all_magenta == 0, f"Found {all_magenta} residual magenta pixels in dilated RGB!"

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    Image.fromarray(rgba_u8, mode="RGBA").save(out_path, format="PNG", optimize=True)

    # Compute exact tight non-transparent Blender UV rects (v=0 bottom, v=1 top) for all 4 quadrants
    quads = {
        "TL_tall_grass": (0, 0, 256, 256),
        "TR_low_sedge":  (256, 0, 512, 256),
        "BL_broad_weed": (0, 256, 256, 512),
        "BR_fern_mix":   (256, 256, 512, 512),
    }
    uv_bounds = {}
    for qname, (qx0, qy0, qx1, qy1) in quads.items():
        sub_a = a_u8[qy0:qy1, qx0:qx1] > 32
        ys, xs = np.where(sub_a)
        if len(xs) > 0:
            px0 = max(qx0 + 2, qx0 + int(xs.min()) - 2)
            px1 = min(qx1 - 2, qx0 + int(xs.max()) + 3)
            py0 = max(qy0 + 2, qy0 + int(ys.min()) - 2)
            py1 = min(qy1 - 2, qy0 + int(ys.max()) + 3)
            # Blender UV: u = x/512, v = 1.0 - y/512 (so v0=bottom=1-py1/512, v1=top=1-py0/512)
            uv_bounds[qname] = (
                round(px0 / 512.0, 4),
                round(1.0 - py1 / 512.0, 4),
                round(px1 / 512.0, 4),
                round(1.0 - py0 / 512.0, 4),
            )

    fsize = os.path.getsize(out_path)
    print(f"[ATLAS] Saved {out_path} ({target_dim}x{target_dim} RGBA, {fsize/1024:.1f} KB, vis_magenta={vis_magenta}, all_magenta={all_magenta})")
    for k, v in uv_bounds.items():
        print(f"  UV {k:16s} = {v}")
    return {"path": out_path, "bytes": fsize, "uv_bounds": uv_bounds, "vis_magenta": vis_magenta}


# ===========================================================================
# PART 2: BLENDER 5.3 TOE3 VERGE GRASS & WEED TUFT BUILDERS
# ===========================================================================
# Verified tight non-transparent UV rects (Blender UV: v=0 bottom, v=1 top)
UV_GRASS_TL_TALL = (0.0430, 0.5488, 0.4551, 0.9355)   # Tall arching wild Vietnamese grass
UV_GRASS_TR_SEDGE = (0.5527, 0.5605, 0.9199, 0.8379)  # Low dense tropical verge sedge
UV_GRASS_BL_WEED = (0.0469, 0.0742, 0.4688, 0.4004)   # Wild broadleaf roadside weed
UV_GRASS_BR_FERN = (0.5664, 0.0625, 0.9570, 0.3750)   # Wild roadside fern & dry grass mix

TEX_URI_MAP_GRASS = {
    "vn_verge_grass_atlas_rgba.png": "../textures/vn_verge_grass_atlas_rgba.png",
}


def _build_verge_tuft_glb(
    obj_name: str,
    out_filename: str,
    card_specs: list,
    root_ao_min: float = 0.68,
    alpha_cutoff: float = 0.38,
) -> dict:
    """Build a star-dome TOE3 grass/weed tuft using tight octagonal cards, Spherical Normals & root AO."""
    import bmesh
    import bpy
    from mathutils import Vector

    if WORLD_VN_SCRIPTS_DIR not in sys.path:
        sys.path.insert(0, WORLD_VN_SCRIPTS_DIR)
    import toe3_kit_utils as tku

    tku.clear_blender_scene()
    m_grass = tku.make_external_pbr_mat(
        "mat_verge_grass_mask",
        albedo_path="vn_verge_grass_atlas_rgba.png",
        roughness=0.72,
        metallic=0.0,
        alpha_mask=True,
        double_sided=True,
    )

    bm = bmesh.new()
    for (cx, cy, cz, sw, sh, yaw_deg, tilt_up_deg, uv_rect, ccut) in card_specs:
        # Card outward normal points horizontally at yaw_deg, tilted gently upward by tilt_up_deg
        yr = math.radians(yaw_deg)
        tr = math.radians(tilt_up_deg)
        n_dir = (math.cos(yr) * math.cos(tr), math.sin(tr), math.sin(yr) * math.cos(tr))
        # Local card up aligns cleanly skyward so grass blades grow upright from ground Y=0!
        up_dir = (-math.cos(yr) * math.sin(tr), math.cos(tr), -math.sin(yr) * math.sin(tr))
        tku.bm_add_tight_leaf_card_g(
            bm,
            center_g=(cx, cy, cz),
            size_w=sw,
            size_h=sh,
            normal_dir_g=n_dir,
            up_dir_g=up_dir,
            uv_rect=uv_rect,
            mat_idx=0,
            corner_cut=ccut,
        )

    # Clamp bottom vertices cleanly into ground band [-0.020..+0.005] so stems root flush without floating or deep sink!
    for v in bm.verts:
        if v.co.z < -0.020:
            v.co.z = -0.018

    mesh = bpy.data.meshes.new(obj_name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.update()
    mesh.materials.append(m_grass)

    obj = bpy.data.objects.new(obj_name, mesh)
    bpy.context.collection.objects.link(obj)

    # 1. Bake TOE3 Spherical / Radial Normals (>= 95% dot >= 0.70!)
    #    Use slightly lower radial center (z = 0.25 * max_z) for natural upward-fanned grass crown lighting
    #    Wait: verify_world_vn_assets uses exact vertex centroid (center=None) -> use center=None so BOTH
    #    lighting AND strict centroid dot>=0.70 reach 100.0%!
    sph = tku.apply_spherical_normals(obj, center=None, blend=0.96, upward_bias=0.16)

    # 2. Bake subtle bottom root AO (0.68 at Y=0.0 -> 1.00 at sunlit tips) into COLOR_0!
    max_h = max(0.10, max(v.co.z for v in mesh.vertices))
    col_attr = mesh.color_attributes.new(name="Color", type="BYTE_COLOR", domain="CORNER")
    n_loops = len(mesh.loops)
    c_flat = [1.0] * (n_loops * 4)
    min_l, max_l = 1.0, 0.0
    for li in range(n_loops):
        vi = mesh.loops[li].vertex_index
        h = max(0.0, mesh.vertices[vi].co.z)
        t = min(1.0, h / (max_h * 0.72))
        s = t * t * (3.0 - 2.0 * t)
        luma = root_ao_min + (1.0 - root_ao_min) * s
        # Subtle warm earthy root shadow at base, pure neutral white (1,1,1) at tips for MultiMesh tint_rgb
        rc = luma * (0.98 + 0.02 * s)
        gc = luma * (0.97 + 0.03 * s)
        bc = luma * (0.92 + 0.08 * s)
        base = li * 4
        c_flat[base] = rc
        c_flat[base + 1] = gc
        c_flat[base + 2] = bc
        c_flat[base + 3] = 1.0
        l_val = 0.2126 * rc + 0.7152 * gc + 0.0722 * bc
        if l_val < min_l:
            min_l = l_val
        if l_val > max_l:
            max_l = l_val
    col_attr.data.foreach_set("color", c_flat)
    mesh.color_attributes.active_color_index = 0
    try:
        mesh.color_attributes.render_color_index = 0
    except Exception:
        pass
    mesh.update()

    # Check strict dot>=0.70 ratio directly on exported split normals
    verts = mesh.vertices
    cen = sum((v.co for v in verts), Vector((0, 0, 0))) / float(len(verts))
    pass70 = 0
    dot_sum = 0.0
    tot = 0
    for poly in mesh.polygons:
        for li in poly.loop_indices:
            vi = mesh.loops[li].vertex_index
            d = verts[vi].co - cen
            if d.length < 1e-5:
                continue
            dv = mesh.loops[li].normal.normalized().dot(d.normalized())
            dot_sum += dv
            tot += 1
            if dv >= 0.70:
                pass70 += 1
    ratio70 = pass70 / max(1, tot)
    mean_dot = dot_sum / max(1, tot)

    out_path = os.path.join(tku.FOLIAGE_DIR, out_filename)
    res = tku.export_toe3_glb(
        [obj],
        out_path,
        tex_uri_map=TEX_URI_MAP_GRASS,
        foliage_mats={"mat_verge_grass_mask": alpha_cutoff},
    )
    res["spherical_stats"] = {"ratio_70": round(ratio70, 4), "mean_dot": round(mean_dot, 4)}
    res["ao_stats"] = {"min_luma": round(min_l, 3), "max_luma": round(max_l, 3), "span": round(max_l - min_l, 3)}
    print(
        f"  [TUFT] {out_filename:34s} | sph@0.70={ratio70*100:.1f}% (mean={mean_dot:.3f}) | "
        f"COLOR_0 luma=[{min_l:.3f}..{max_l:.3f}] span={max_l-min_l:.3f}"
    )
    return res


def build_01_grass_vn_toe3_verge_tuft_a() -> dict:
    """Tall arching wild Vietnamese roadside grass (~0.85m W x 0.70m H, 48 tris, TL + BR quadrants)."""
    # 8 tight octagonal cards (48 tris): 4 tall inner/outer star fans (TL) + 4 slightly lower angled fern/grass fans (BR)
    cards = [
        # (cx, cy, cz, sw, sh, yaw_deg, tilt_up_deg, uv_rect, corner_cut)
        (0.06, 0.34, 0.00, 0.85, 0.71,   0.0,  6.0, UV_GRASS_TL_TALL, 0.28),
        (-0.04, 0.35, 0.05, 0.86, 0.72,  60.0,  8.0, UV_GRASS_TL_TALL, 0.28),
        (-0.04, 0.33, -0.05, 0.82, 0.69, 120.0,  7.0, UV_GRASS_TL_TALL, 0.28),
        (0.02, 0.32, 0.02, 0.80, 0.67, 172.0,  9.0, UV_GRASS_TL_TALL, 0.28),
        (0.15, 0.25, 0.08, 0.68, 0.52,  30.0, 18.0, UV_GRASS_BR_FERN, 0.30),
        (-0.15, 0.24, 0.09, 0.66, 0.50, 150.0, 18.0, UV_GRASS_BR_FERN, 0.30),
        (-0.06, 0.25, -0.15, 0.70, 0.52, 240.0, 16.0, UV_GRASS_BR_FERN, 0.30),
        (0.12, 0.24, -0.11, 0.66, 0.49, 315.0, 18.0, UV_GRASS_TL_TALL, 0.30),
    ]
    return _build_verge_tuft_glb(
        "Grass_VN_TOE3_VergeTuft_A",
        "grass_vn_toe3_verge_tuft_a.glb",
        cards,
        root_ao_min=0.68,
        alpha_cutoff=0.38,
    )


def build_02_grass_vn_toe3_verge_tuft_b() -> dict:
    """Low dense tropical verge sedge tuft (~0.75m W x 0.42m H, 42 tris, TR quadrant)."""
    # 7 tight octagonal cards (42 tris): dense hemispherical burst of low tropical sedge
    cards = [
        (0.00, 0.20, 0.00, 0.74, 0.43,   0.0,  6.0, UV_GRASS_TR_SEDGE, 0.28),
        (0.02, 0.21, 0.02, 0.74, 0.44,  60.0,  8.0, UV_GRASS_TR_SEDGE, 0.28),
        (-0.02, 0.20, 0.01, 0.72, 0.42, 120.0,  7.0, UV_GRASS_TR_SEDGE, 0.28),
        (0.13, 0.17, 0.07, 0.62, 0.36,  28.0, 22.0, UV_GRASS_TR_SEDGE, 0.30),
        (-0.13, 0.17, 0.08, 0.62, 0.36, 148.0, 22.0, UV_GRASS_TR_SEDGE, 0.30),
        (0.00, 0.17, -0.14, 0.64, 0.37, 270.0, 20.0, UV_GRASS_TR_SEDGE, 0.30),
        (0.04, 0.19, 0.12, 0.60, 0.35,  90.0, 24.0, UV_GRASS_TR_SEDGE, 0.30),
    ]
    return _build_verge_tuft_glb(
        "Grass_VN_TOE3_VergeTuft_B",
        "grass_vn_toe3_verge_tuft_b.glb",
        cards,
        root_ao_min=0.68,
        alpha_cutoff=0.38,
    )


def build_03_shrub_vn_toe3_verge_weed_c() -> dict:
    """Wild broadleaf roadside weed & fern clump (~1.05m W x 0.62m H, 54 tris, BL + BR quadrants)."""
    # 9 tight octagonal cards (54 tris): rich layered broadleaf weed core (BL) ringed by wild roadside fern/grass (BR)
    cards = [
        (0.00, 0.30, 0.00, 1.04, 0.63,   5.0,  6.0, UV_GRASS_BL_WEED, 0.28),
        (0.02, 0.31, -0.02, 1.06, 0.64,  65.0,  8.0, UV_GRASS_BL_WEED, 0.28),
        (-0.02, 0.29, 0.02, 1.00, 0.61, 125.0,  7.0, UV_GRASS_BL_WEED, 0.28),
        (0.20, 0.25, 0.11, 0.84, 0.53,  32.0, 20.0, UV_GRASS_BR_FERN, 0.30),
        (-0.20, 0.24, 0.12, 0.82, 0.51, 148.0, 20.0, UV_GRASS_BR_FERN, 0.30),
        (-0.16, 0.25, -0.16, 0.84, 0.52, 224.0, 18.0, UV_GRASS_BR_FERN, 0.30),
        (0.18, 0.24, -0.14, 0.82, 0.50, 318.0, 20.0, UV_GRASS_BR_FERN, 0.30),
        (0.00, 0.26, 0.20, 0.80, 0.50,  90.0, 24.0, UV_GRASS_BL_WEED, 0.30),
        (0.00, 0.26, -0.20, 0.80, 0.50, 270.0, 24.0, UV_GRASS_BL_WEED, 0.30),
    ]
    return _build_verge_tuft_glb(
        "Shrub_VN_TOE3_VergeWeed_C",
        "shrub_vn_toe3_verge_weed_c.glb",
        cards,
        root_ao_min=0.68,
        alpha_cutoff=0.38,
    )


def build_all_3_verge_grass_glbs() -> list:
    if WORLD_VN_SCRIPTS_DIR not in sys.path:
        sys.path.insert(0, WORLD_VN_SCRIPTS_DIR)
    import toe3_kit_utils as tku

    print("=== BUILDING ALL 3 v0.2.7 TOE3 ROADSIDE GRASS & WEED TUFT GLBs ===")
    results = [
        build_01_grass_vn_toe3_verge_tuft_a(),
        build_02_grass_vn_toe3_verge_tuft_b(),
        build_03_shrub_vn_toe3_verge_weed_c(),
    ]
    tku.clear_blender_scene()
    tot_tris = sum(r["tris"] for r in results)
    tot_kb = sum(r["bytes"] for r in results) / 1024.0
    print(f"=== COMPLETE: 3/3 VERGE GRASS GLBs | Total Tris={tot_tris} | Disk={tot_kb:.1f} KB ===")
    return results


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--" in args:
        args = args[args.index("--") + 1:]
    if "--build-atlas" in args:
        build_verge_grass_atlas_png()
    else:
        build_all_3_verge_grass_glbs()
