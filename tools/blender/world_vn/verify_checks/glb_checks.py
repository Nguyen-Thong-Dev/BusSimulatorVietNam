#!/usr/bin/env python3
"""World VN GLB verification: Baked Vertex AO, Reflective Glass, Rev 6.2 Physical Albedo & Stage Roll-Up."""

import colorsys
import os

try:
    from PIL import Image
except ImportError:
    Image = None

from .clearance_checks import verify_glb_clearance
from .glb_reader import count_tris_and_aabb, parse_glb, read_accessor_color_rgb, read_accessor_vec2
from .spec_loader import get_default_spec
from .vehicle_checks import verify_rev64_machinery_glb


def verify_baked_vertex_ao(
    gltf: dict,
    bin_data: bytes,
    rel: str,
    errors: list,
    min_span: float = 0.08,
    max_min_luma: float = 0.82,
):
    """Verify stage >= 8 architectural/hero/modular GLB has real baked vertex AO/ground dirt in COLOR_0."""
    lumas = []
    missing_prims = 0
    for mesh in gltf.get("meshes", []):
        for prim in mesh.get("primitives", []):
            attrs = prim.get("attributes", {})
            if "COLOR_0" not in attrs:
                missing_prims += 1
                continue
            try:
                cols = read_accessor_color_rgb(gltf, bin_data, attrs["COLOR_0"])
            except Exception as exc:
                errors.append(f"[BAKED_AO] {rel} failed reading COLOR_0 accessor: {exc}")
                continue
            for r, g, b in cols:
                lumas.append(0.2126 * r + 0.7152 * g + 0.0722 * b)

    if missing_prims > 0:
        errors.append(
            f"[BAKED_AO] {rel}: {missing_prims} primitive(s) missing COLOR_0 baked AO/dirt stream (ADR-0008 Rev 6.1)"
        )
    if not lumas:
        errors.append(
            f"[BAKED_AO] {rel}: no COLOR_0 vertices found to verify baked AO/dirt (ADR-0008 Rev 6.1)"
        )
        return 0.0, 0.0, 0.0

    min_luma = min(lumas)
    max_luma = max(lumas)
    span = max_luma - min_luma
    if span < min_span:
        errors.append(
            f"[BAKED_AO] {rel}: COLOR_0 luminance span {span:.3f} < {min_span:.2f} "
            f"(min={min_luma:.3f}, max={max_luma:.3f}) -- flat white/uniform mesh lacks baked AO/dirt (ADR-0008 Rev 6.1)"
        )
    if min_luma > max_min_luma:
        errors.append(
            f"[BAKED_AO] {rel}: COLOR_0 min luminance {min_luma:.3f} > {max_min_luma:.2f} "
            f"(max={max_luma:.3f}) -- missing ground dirt / crevice darkening (ADR-0008 Rev 6.1)"
        )
    return min_luma, max_luma, span


def verify_reflective_glass_materials(
    gltf: dict,
    rel: str,
    errors: list,
    max_roughness: float = 0.16,
) -> int:
    """Verify stage >= 8 architectural glass/window/glaze materials have reflective roughness <= 0.16."""
    glass_checked = 0
    for mat in gltf.get("materials", []):
        mname = str(mat.get("name") or "")
        ml = mname.lower()
        if not any(tok in ml for tok in ("glass", "window", "glaze")):
            continue
        pbr = mat.get("pbrMetallicRoughness") or {}
        if "metallicRoughnessTexture" in pbr:
            continue
        glass_checked += 1
        rf = float(pbr.get("roughnessFactor", 1.0))
        if rf > max_roughness:
            errors.append(
                f"[GLASS] {rel} material '{mname}' roughnessFactor={rf:.2f} > {max_roughness:.2f} "
                f"(ADR-0008 Rev 6.1 requires reflective sky glass separated from matte plaster)"
            )
    return glass_checked


def _linear_to_srgb(c: float) -> float:
    c = max(0.0, min(1.0, float(c)))
    return 12.92 * c if c <= 0.0031308 else 1.055 * (c ** (1.0 / 2.4)) - 0.055


def _srgb_to_linear(c: float) -> float:
    c = max(0.0, min(1.0, float(c)))
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def verify_physical_albedo_and_softness(
    gltf: dict,
    bin_data: bytes,
    glb_fp: str,
    rel: str,
    spec: dict,
    errors: list,
    caps: dict = None,
):
    """ADR-0008 Rev 6.2 permanent Physical Albedo & Natural Softness Gate for all stage >= 10 GLBs."""
    c = caps if caps is not None else get_default_spec()["caps"]
    untex_lin_max = float(c["rev62_untextured_linear_max"])
    untex_srgb_max = float(c["rev62_untextured_srgb_max"])
    tex_lin_max = float(c["rev62_textured_linear_max"])
    eff_p95_max = float(c["rev62_effective_p95_srgb_max"])
    matte_r_min = float(c["rev62_matte_roughness_min"])
    fol_sat_max = float(c["rev62_foliage_mean_sat_max"])

    mats = gltf.get("materials", [])
    textures = gltf.get("textures", [])
    images = gltf.get("images", [])
    is_fol_glb = bool(spec.get("foliage", False))

    mat_uvs = {}
    for mesh in gltf.get("meshes", []):
        for prim in mesh.get("primitives", []):
            mi = prim.get("material", -1)
            attrs = prim.get("attributes", {})
            if mi >= 0 and "TEXCOORD_0" in attrs:
                uvs = read_accessor_vec2(gltf, bin_data, attrs["TEXCOORD_0"])
                mat_uvs.setdefault(mi, []).extend(uvs)

    max_bcf_seen = 0.0
    max_eff_p95_srgb = 0.0
    for mi, mat in enumerate(mats):
        mname = str(mat.get("name") or f"mat_{mi}")
        ml = mname.lower()
        pbr = mat.get("pbrMetallicRoughness") or {}
        bcf = pbr.get("baseColorFactor", [1.0, 1.0, 1.0, 1.0])
        br, bg, bb = float(bcf[0]), float(bcf[1]), float(bcf[2])
        max_lin = max(br, bg, bb)
        if max_lin > max_bcf_seen:
            max_bcf_seen = max_lin
        has_tex = "baseColorTexture" in pbr
        is_fol_mat = is_fol_glb or (mat.get("alphaMode") == "MASK")
        is_glass = any(tok in ml for tok in ("glass", "window", "glaze"))

        if not has_tex:
            srgb_max = _linear_to_srgb(max_lin)
            if max_lin > untex_lin_max or srgb_max > untex_srgb_max:
                errors.append(
                    f"[REV62_ALBEDO] {rel} untextured material '{mname}' baseColorFactor={bcf[:3]} "
                    f"(sRGB max={srgb_max:.3f} > 0.85; ADR-0008 Rev 6.2 forbids pure white)"
                )
        elif max_lin > tex_lin_max:
            errors.append(
                f"[REV62_ALBEDO] {rel} material '{mname}' baseColorFactor={bcf[:3]} "
                f"(max linear={max_lin:.3f} > {tex_lin_max:.2f}; calibrate physical baseColorFactor per ADR-0008 Rev 6.2)"
            )

        sr_f, sg_f, sb_f = _linear_to_srgb(br), _linear_to_srgb(bg), _linear_to_srgb(bb)
        _hf, sf, vf = colorsys.rgb_to_hsv(sr_f, sg_f, sb_f)
        if is_fol_mat and ((sf > 0.55 and vf > 0.60) or (sg_f > 0.82 and sg_f > max(sr_f, sb_f) * 1.45)):
            errors.append(
                f"[REV62_FOLIAGE] {rel} foliage material '{mname}' baseColorFactor sRGB=({sr_f:.2f},{sg_f:.2f},{sb_f:.2f}) "
                f"sat={sf:.2f} val={vf:.2f} looks neon/hyper-saturated (ADR-0008 Rev 6.2)"
            )

        is_veh_gloss = bool(spec.get("rev64_pure_machinery")) and any(
            tok in ml for tok in ("paint", "chrome", "engine", "metal", "steel")
        )
        if not is_glass and not is_veh_gloss and "metallicRoughnessTexture" not in pbr:
            rf = float(pbr.get("roughnessFactor", 1.0))
            if rf < matte_r_min:
                errors.append(
                    f"[REV62_SOFTNESS] {rel} matte material '{mname}' roughnessFactor={rf:.2f} < {matte_r_min:.2f} "
                    f"(ADR-0008 Rev 6.2 forbids glossy CG plastic on matte world surfaces)"
                )

        if has_tex and Image is not None:
            tex_idx = pbr["baseColorTexture"].get("index", -1)
            if 0 <= tex_idx < len(textures):
                src_idx = textures[tex_idx].get("source", -1)
                if 0 <= src_idx < len(images):
                    uri = images[src_idx].get("uri", "")
                    tex_fp = os.path.normpath(os.path.join(os.path.dirname(glb_fp), uri))
                    uvs = mat_uvs.get(mi, [])
                    if os.path.isfile(tex_fp) and uvs:
                        with Image.open(tex_fp) as im_src:
                            im_rgba = im_src.convert("RGBA")
                            tw, th = im_rgba.size
                            px = im_rgba.load()
                        sample_max_srgb = []
                        sample_fol_sats = []
                        u_min = min(u for u, _ in uvs)
                        u_max = max(u for u, _ in uvs)
                        v_min = min(v for _, v in uvs)
                        v_max = max(v for _, v in uvs)
                        pts_uv = list(uvs)
                        for gi in range(6):
                            for gj in range(6):
                                pts_uv.append((
                                    u_min + (u_max - u_min) * (gi + 0.5) / 6.0,
                                    v_min + (v_max - v_min) * (gj + 0.5) / 6.0,
                                ))
                        for u, v in pts_uv:
                            ix = max(0, min(tw - 1, int((u % 1.0) * (tw - 1))))
                            iy = max(0, min(th - 1, int((v % 1.0) * (th - 1))))
                            r8, g8, b8, a8 = px[ix, iy]
                            if is_fol_mat and a8 < 115:
                                continue
                            er = _linear_to_srgb(_srgb_to_linear(r8 / 255.0) * br)
                            eg = _linear_to_srgb(_srgb_to_linear(g8 / 255.0) * bg)
                            eb = _linear_to_srgb(_srgb_to_linear(b8 / 255.0) * bb)
                            sample_max_srgb.append(max(er, eg, eb))
                            if is_fol_mat:
                                sample_fol_sats.append(colorsys.rgb_to_hsv(er, eg, eb)[1])
                        if sample_max_srgb:
                            sample_max_srgb.sort()
                            p95 = sample_max_srgb[min(len(sample_max_srgb) - 1, int(0.95 * len(sample_max_srgb)))]
                            if p95 > max_eff_p95_srgb:
                                max_eff_p95_srgb = p95
                            if p95 > eff_p95_max:
                                errors.append(
                                    f"[REV62_ALBEDO] {rel} material '{mname}' effective p95 sRGB={p95:.3f} > {eff_p95_max:.2f} "
                                    f"(ADR-0008 Rev 6.2 forbids pure-white clipped surfaces)"
                                )
                        if is_fol_mat and sample_fol_sats:
                            mean_sat = sum(sample_fol_sats) / float(len(sample_fol_sats))
                            if mean_sat > fol_sat_max:
                                errors.append(
                                    f"[REV62_FOLIAGE] {rel} foliage material '{mname}' effective mean HSV saturation={mean_sat:.3f} > {fol_sat_max:.2f} "
                                    f"(ADR-0008 Rev 6.2 requires desaturated natural tropical foliage)"
                                )

    return max_bcf_seen, max_eff_p95_srgb


def verify_single_world_glb(
    fp: str,
    rel: str,
    glb_spec: dict,
    root_spec: dict,
    errors: list,
    pre_import_mode: bool = False,
) -> tuple:
    """Verify one World VN GLB against all ADR-0008 Rev 4..Rev 6.6 rules; return (fsize, tris, log_line)."""
    caps = root_spec["caps"]
    gltf, bin_data, fsize = parse_glb(fp)
    tris, (ax, ay, az), pts = count_tris_and_aabb(gltf, bin_data)
    mats = gltf.get("materials", [])
    stage = int(glb_spec.get("stage", 0))

    if tris > int(glb_spec["max_tris"]):
        errors.append(f"[POLY] {rel}: {tris} tris > cap {glb_spec['max_tris']}")
    if "min_tris" in glb_spec and tris < int(glb_spec["min_tris"]):
        errors.append(f"[POLY] {rel}: {tris} tris < floor {glb_spec['min_tris']}")
    if "max_mats" in glb_spec and len(mats) > int(glb_spec["max_mats"]):
        errors.append(f"[MATS] {rel}: {len(mats)} materials > cap {glb_spec['max_mats']}")
    if "max_kb" in glb_spec and (fsize / 1024.0) > float(glb_spec["max_kb"]):
        errors.append(f"[SIZE] {rel}: {fsize/1024.0:.1f} KB > cap {float(glb_spec['max_kb']):.1f} KB")

    lo_y, hi_y = glb_spec["ground_y"]
    tol = float(caps["stage1_ground_y_tol"]) if stage == 1 else float(caps["default_ground_y_tol"])
    if not (float(lo_y) - tol <= ay[0] <= float(hi_y) + tol):
        errors.append(f"[GROUND] {rel}: min Y={ay[0]:.3f} outside {tuple(glb_spec['ground_y'])}")

    for p in pts:
        if any(c != c for c in p):
            errors.append(f"[NAN] {rel} contains NaN vertex coordinates!")
            break

    for im_ent in gltf.get("images", []):
        if "bufferView" in im_ent:
            errors.append(f"[URI] Embedded texture binary forbidden in {rel}: {im_ent}")
        uri = im_ent.get("uri", "")
        if not uri.startswith("../textures/"):
            errors.append(f"[URI] Expected relative '../textures/' URI in {rel}, got '{uri}'")
        else:
            resolved = os.path.normpath(os.path.join(os.path.dirname(fp), uri))
            if not os.path.isfile(resolved):
                errors.append(f"[URI] Missing referenced texture {uri} in {rel}")

    if glb_spec.get("foliage"):
        found_mask = False
        default_co = caps["foliage_default_alpha_cutoff_range"]
        co_lo, co_hi = glb_spec.get("alpha_cutoff_range", default_co)
        for m in mats:
            am = m.get("alphaMode", "OPAQUE")
            if am == "BLEND":
                errors.append(f"[FOLIAGE] {rel} material '{m.get('name')}' uses forbidden alphaMode=BLEND!")
            if am == "MASK":
                found_mask = True
                co = float(m.get("alphaCutoff", 0.5))
                if not (float(co_lo) <= co <= float(co_hi)):
                    errors.append(f"[FOLIAGE] {rel} alphaCutoff={co} outside [{float(co_lo):.2f}..{float(co_hi):.2f}]")
                if not m.get("doubleSided", False):
                    errors.append(f"[FOLIAGE] {rel} MASK material missing doubleSided=true")
        if not found_mask:
            errors.append(f"[FOLIAGE] {rel} has no alphaMode=MASK material")
    else:
        for m in mats:
            if m.get("doubleSided", False):
                errors.append(f"[CULL] Opaque GLB {rel} material '{m.get('name')}' has doubleSided=true")

    if glb_spec.get("lamp"):
        has_lamp_em = any(
            m.get("name") == "mat_lamp_emissive"
            and (not m.get("pbrMetallicRoughness", {}).get("baseColorTexture"))
            and any(float(c) > 0.05 for c in m.get("emissiveFactor", [0, 0, 0]))
            for m in mats
        )
        if not has_lamp_em:
            errors.append(f"[LAMP] {rel} missing untextured emissive 'mat_lamp_emissive' material!")

    if glb_spec.get("require_color_0") or glb_spec.get("foliage"):
        has_c0 = all(
            "COLOR_0" in prim.get("attributes", {})
            for mesh in gltf.get("meshes", [])
            for prim in mesh.get("primitives", [])
        )
        if not has_c0:
            errors.append(f"[COLOR_0] {rel} missing required COLOR_0 vertex color stream for TOE3/foliage AO!")

    extra_note = ""
    if glb_spec.get("rev64_machinery"):
        verify_rev64_machinery_glb(gltf, fp, rel, glb_spec, errors, pre_import_mode=pre_import_mode, root_spec=root_spec)
        extra_note += " | rev64_mach=OK"

    if glb_spec.get("foliage") and stage >= 8:
        imp_fp = fp + ".import"
        if not os.path.isfile(imp_fp):
            if pre_import_mode and stage >= 10:
                extra_note += " | import=PENDING(--pre-import)"
            else:
                errors.append(
                    f"[FOLIAGE_IMPORT] {rel}.import missing (ADR-0008 Rev 6.1 requires meshes/generate_lods=false on all stage>=8 foliage)"
                )
        else:
            try:
                with open(imp_fp, "r", encoding="utf-8") as f:
                    imp_txt = f.read()
                if "meshes/generate_lods=false" not in imp_txt:
                    errors.append(
                        f"[FOLIAGE_IMPORT] {rel}.import must set meshes/generate_lods=false (ADR-0008 Rev 6.1)"
                    )
            except OSError as exc:
                errors.append(f"[FOLIAGE_IMPORT] Failed reading {rel}.import: {exc}")

    if glb_spec.get("require_baked_ao"):
        ao_min, ao_max, ao_span = verify_baked_vertex_ao(
            gltf,
            bin_data,
            rel,
            errors,
            min_span=float(caps["baked_ao_min_span"]),
            max_min_luma=float(caps["baked_ao_max_min_luma"]),
        )
        extra_note += f" | baked_ao=[{ao_min:.2f}..{ao_max:.2f}] (span={ao_span:.2f})"

    if stage >= 8 and not glb_spec.get("foliage"):
        g_cnt = verify_reflective_glass_materials(
            gltf, rel, errors, max_roughness=float(caps["glass_max_roughness"])
        )
        if g_cnt > 0:
            extra_note += f" | glass_mats={g_cnt}"

    if stage >= 10:
        bcf_max, eff_p95 = verify_physical_albedo_and_softness(
            gltf, bin_data, fp, rel, glb_spec, errors, caps=caps
        )
        extra_note += f" | rev62_bcf<={bcf_max:.2f} eff_p95={eff_p95:.2f}"

    extra_note += verify_glb_clearance(gltf, bin_data, rel, glb_spec, (ax, ay, az), pts, mats, caps, errors)

    log_line = (
        f"  OK {rel:44s} | {tris:5d}/{glb_spec['max_tris']:5d} tris | {fsize/1024:6.1f} KB | "
        f"W={ax[1]-ax[0]:4.1f} H={ay[1]-ay[0]:4.1f} D={az[1]-az[0]:4.1f}{extra_note}"
    )
    return fsize, tris, log_line


def verify_world_glbs(
    world_dir: str,
    spec: dict,
    errors: list,
    pre_import_mode: bool = False,
    quiet: bool = False,
) -> dict:
    """Section 2: Verify all World VN GLBs, roll up per-stage stats, and scan for unexpected extra GLBs."""
    expected_glbs = spec["expected_world_glbs"]
    stages_cfg = spec["stages"]
    if not quiet:
        print(f"\n=== 2. Verifying ALL {len(expected_glbs)} Photorealistic World VN GLBs (ADR-0008 Rev 6.6) ===")

    glb_bytes = 0
    total_tris = 0
    stage_stats = {sk: {"bytes": 0, "tris": 0} for sk in stages_cfg}

    for rel, glb_spec in expected_glbs.items():
        fp = os.path.join(world_dir, *rel.split("/"))
        if not os.path.isfile(fp):
            errors.append(f"[GLB] Missing deliverable: assets/world_vn/{rel}")
            continue
        try:
            fsize, tris, log_line = verify_single_world_glb(
                fp, rel, glb_spec, spec, errors, pre_import_mode=pre_import_mode
            )
        except Exception as exc:
            errors.append(f"[GLB] Invalid GLB {rel}: {exc}")
            continue

        glb_bytes += fsize
        total_tris += tris
        st_key = str(glb_spec.get("stage", ""))
        if st_key in stage_stats:
            stage_stats[st_key]["bytes"] += fsize
            stage_stats[st_key]["tris"] += tris
        if not quiet:
            print(log_line)

    total_all = 0
    extra_glbs = []
    if os.path.isdir(world_dir):
        for root, _, files in os.walk(world_dir):
            for fn in files:
                if fn.endswith(".import"):
                    continue
                fp = os.path.join(root, fn)
                total_all += os.path.getsize(fp)
                if fn.endswith(".glb"):
                    rel_p = os.path.relpath(fp, world_dir).replace("\\", "/")
                    if rel_p not in expected_glbs:
                        extra_glbs.append(rel_p)
    if extra_glbs:
        errors.append(f"[GLB] Unexpected extra GLBs in assets/world_vn/: {extra_glbs}")

    return {
        "glb_bytes": glb_bytes,
        "glb_mb": glb_bytes / (1024.0 * 1024.0),
        "total_tris": total_tris,
        "total_all_bytes": total_all,
        "total_all_mb": total_all / (1024.0 * 1024.0),
        "stage_stats": stage_stats,
    }
