#!/usr/bin/env python3
"""ADR-0008 Rev 6.4/6.6 Base Traffic GLBs, Shared Automotive Atlas & Hybrid Machinery checks."""

import os

try:
    from PIL import Image
except ImportError:
    Image = None

from .glb_reader import count_tris_and_world_aabb, parse_glb
from .spec_loader import get_default_spec
from .texture_checks import check_jpeg_baseline_no_icc, measure_normal_mean_slope


def verify_rev64_traffic_glb(
    gltf: dict,
    bin_data: bytes,
    glb_fp: str,
    fname: str,
    spec: dict,
    errors: list,
    pre_import_mode: bool = False,
    root_spec: dict = None,
) -> tuple:
    """ADR-0008 Rev 6.4 Hard CI Gate [REV64_VEHICLE_QUALITY] for Base Traffic GLBs in assets/models/traffic/."""
    r_spec = root_spec if root_spec is not None else get_default_spec()
    caps = r_spec["caps"]
    allowed_atlas = r_spec["expected_traffic_textures"]
    forbidden_tokens = r_spec["forbidden_traffic_mat_tokens"]

    tris, (ax, ay, az), pts = count_tris_and_world_aabb(gltf, bin_data)
    min_t = int(spec.get("min_tris", caps["traffic_min_tris"]))
    max_t = int(spec.get("max_tris", caps["traffic_max_tris"]))
    if not (min_t <= tris <= max_t):
        errors.append(
            f"[REV64_VEHICLE_QUALITY] {fname}: {tris} tris outside Hybrid 3D budget [{min_t}..{max_t}]"
        )
    if not (-0.005 <= ay[0] <= 0.005):
        errors.append(
            f"[REV64_VEHICLE_QUALITY] {fname}: world ground_y={ay[0]:.4f} outside [-0.005..+0.005]"
        )
    for p in pts:
        if any(c != c for c in p):
            errors.append(f"[REV64_VEHICLE_QUALITY] {fname}: contains NaN vertex coordinates")
            break

    for im_ent in gltf.get("images", []):
        if "bufferView" in im_ent:
            errors.append(
                f"[REV64_VEHICLE_QUALITY] {fname}: embedded texture binary forbidden on Base traffic GLB ({im_ent})"
            )
            continue
        uri = str(im_ent.get("uri") or "").strip()
        if uri not in allowed_atlas:
            errors.append(
                f"[REV64_VEHICLE_QUALITY] {fname}: unexpected external image URI '{uri}' "
                f"(allowed shared automotive atlas: {sorted(allowed_atlas)})"
            )
            continue
        resolved_im = os.path.normpath(os.path.join(os.path.dirname(glb_fp), uri))
        if os.path.isfile(glb_fp) and not os.path.isfile(resolved_im):
            errors.append(
                f"[REV64_VEHICLE_QUALITY] {fname}: missing referenced automotive atlas file '{uri}'"
            )

    for mesh in gltf.get("meshes", []):
        for prim in mesh.get("primitives", []):
            if "COLOR_0" not in prim.get("attributes", {}):
                errors.append(f"[REV64_VEHICLE_QUALITY] {fname}: primitive missing required COLOR_0 stream")
                break

    node_names = {str(n.get("name") or "") for n in gltf.get("nodes", [])}
    missing_nodes = [rn for rn in spec.get("required_nodes", ()) if rn not in node_names]
    if missing_nodes:
        errors.append(
            f"[REV64_VEHICLE_QUALITY] {fname}: missing required v0.3.0-ready node(s): {missing_nodes} "
            f"(found {sorted(node_names)})"
        )

    mats = gltf.get("materials", [])
    by_name = {}
    for m in mats:
        mname = str(m.get("name") or "")
        ml = mname.lower()
        by_name[ml] = m
        if m.get("doubleSided", False):
            errors.append(f"[REV64_VEHICLE_QUALITY] {fname}: material '{mname}' has forbidden doubleSided=true")
        if any(tok in ml for tok in forbidden_tokens):
            errors.append(
                f"[REV64_VEHICLE_QUALITY] {fname}: forbidden wall/building atlas material '{mname}' on traffic vehicle"
            )

    paint_min = float(caps["paint_rough_min"])
    paint_max = float(caps["paint_rough_max"])
    paint_nrm_max = float(caps["paint_normal_scale_max"])
    glass_max = float(caps["veh_glass_rough_max"])
    rubber_min = float(caps["veh_rubber_rough_min"])

    paint_m = by_name.get("mat_veh_paint")
    if paint_m is None:
        errors.append(f"[REV64_VEHICLE_QUALITY] {fname}: missing dedicated glossy 'mat_veh_paint' material")
    else:
        pbr = paint_m.get("pbrMetallicRoughness") or {}
        rf = float(pbr.get("roughnessFactor", 1.0))
        if not (paint_min - 1e-4 <= rf <= paint_max + 1e-4):
            errors.append(
                f"[REV64_VEHICLE_QUALITY] {fname}: mat_veh_paint roughnessFactor={rf:.3f} "
                f"outside [{paint_min:.2f}..{paint_max:.2f}]"
            )
        nt = paint_m.get("normalTexture")
        if isinstance(nt, dict):
            nsc = float(nt.get("scale", 1.0))
            if nsc > paint_nrm_max + 1e-4:
                errors.append(
                    f"[REV64_VEHICLE_QUALITY] {fname}: mat_veh_paint normalTexture.scale={nsc:.3f} > {paint_nrm_max:.2f}"
                )

    glass_m = by_name.get("mat_veh_glass")
    if spec.get("require_glass", True) and glass_m is None:
        errors.append(f"[REV64_VEHICLE_QUALITY] {fname}: missing reflective 'mat_veh_glass' material")
    elif glass_m is not None:
        grf = float((glass_m.get("pbrMetallicRoughness") or {}).get("roughnessFactor", 1.0))
        if grf > glass_max + 1e-4:
            errors.append(
                f"[REV64_VEHICLE_QUALITY] {fname}: mat_veh_glass roughnessFactor={grf:.3f} > {glass_max:.2f}"
            )

    rubber_m = by_name.get("mat_veh_rubber")
    if rubber_m is None:
        errors.append(f"[REV64_VEHICLE_QUALITY] {fname}: missing matte 'mat_veh_rubber' material")
    else:
        rrf = float((rubber_m.get("pbrMetallicRoughness") or {}).get("roughnessFactor", 0.0))
        if rrf < rubber_min - 1e-4:
            errors.append(
                f"[REV64_VEHICLE_QUALITY] {fname}: mat_veh_rubber roughnessFactor={rrf:.3f} < {rubber_min:.2f}"
            )

    if not pre_import_mode:
        imp_fp = glb_fp + ".import"
        if not os.path.isfile(imp_fp):
            errors.append(
                f"[REV64_VEHICLE_QUALITY] {fname}.import missing (requires meshes/generate_lods=true; run Godot --import)"
            )
        else:
            try:
                with open(imp_fp, "r", encoding="utf-8") as f:
                    imp_txt = f.read()
                if "meshes/generate_lods=true" not in imp_txt:
                    errors.append(
                        f"[REV64_VEHICLE_QUALITY] {fname}.import must set meshes/generate_lods=true (ADR-0008 Rev 6.4)"
                    )
            except OSError as exc:
                errors.append(f"[REV64_VEHICLE_QUALITY] Failed reading {fname}.import: {exc}")

    return tris, (ax, ay, az), len(mats)


def verify_rev66_traffic_atlas(
    traffic_dir: str,
    errors: list,
    pre_import_mode: bool = False,
    root_spec: dict = None,
    quiet: bool = False,
) -> dict:
    """ADR-0008 Rev 6.6 Hard CI Gate verifying shared Automotive PBR Atlas in assets/models/traffic/."""
    r_spec = root_spec if root_spec is not None else get_default_spec()
    expected_atlas = r_spec["expected_traffic_textures"]
    arch_max = float(r_spec["caps"]["arch_mean_slope_max"])

    stats = {"count": 0, "bytes": 0, "vram_mb": 0.0, "normal_slope": 0.0, "hq_normal": False}
    if not os.path.isdir(traffic_dir):
        errors.append(f"[REV66_TRAFFIC_ATLAS] Missing traffic directory: {traffic_dir}")
        return stats

    for fn in sorted(expected_atlas):
        tmeta = expected_atlas[fn]
        exp_dim = int(tmeta["dim"])
        fp = os.path.join(traffic_dir, fn)
        if not os.path.isfile(fp):
            errors.append(
                f"[REV66_TRAFFIC_ATLAS] Missing required shared automotive atlas texture: assets/models/traffic/{fn}"
            )
            continue
        stats["count"] += 1
        sz = os.path.getsize(fp)
        stats["bytes"] += sz
        with Image.open(fp) as im:
            w, h = im.size
            mode = im.mode
        if w != exp_dim or h != exp_dim:
            errors.append(
                f"[REV66_TRAFFIC_ATLAS] Dimension mismatch for {fn}: got {w}x{h}, expected {exp_dim}x{exp_dim}"
            )
        if fn.lower().endswith((".jpg", ".jpeg")):
            check_jpeg_baseline_no_icc(fp, errors)
        req_mode = tmeta.get("mode")
        if req_mode and mode != req_mode:
            errors.append(f"[REV66_TRAFFIC_ATLAS] {fn} must be {req_mode} PNG, got mode={mode}")
        if fn.endswith("_normal.png") and mode == "RGB":
            slope = measure_normal_mean_slope(fp)
            stats["normal_slope"] = slope
            if slope > arch_max:
                errors.append(
                    f"[REV64_PBR_NORMAL] Automotive atlas normal '{fn}' mean_slope={slope:.4f} > {arch_max:.2f}"
                )
        if not pre_import_mode:
            imp_fp = fp + ".import"
            if not os.path.isfile(imp_fp):
                errors.append(f"[REV66_TRAFFIC_ATLAS] Missing .import for assets/models/traffic/{fn}")
            else:
                try:
                    with open(imp_fp, "r", encoding="utf-8") as f:
                        imp_txt = f.read()
                    if "compress/mode=2" not in imp_txt:
                        errors.append(f"[REV66_TRAFFIC_ATLAS] {fn}.import missing compress/mode=2")
                    if fn.endswith("_normal.png"):
                        if "compress/high_quality=true" not in imp_txt:
                            errors.append(
                                f"[REV64_PBR_NORMAL] Automotive atlas normal '{fn}.import' missing compress/high_quality=true"
                            )
                        else:
                            stats["hq_normal"] = True
                except OSError as exc:
                    errors.append(f"[REV66_TRAFFIC_ATLAS] Failed reading {fn}.import: {exc}")
        vram_mb = (w * h * 1.0 * 1.3333) / (1024.0 * 1024.0)
        stats["vram_mb"] += vram_mb
        if not quiet:
            print(f"  OK traffic/{fn:34s} | {w:4d}x{h:<4d} | {sz/1024:6.1f} KB | ~{vram_mb:.2f} MB VRAM")

    return stats


def verify_rev64_machinery_glb(
    gltf: dict,
    glb_fp: str,
    rel: str,
    spec: dict,
    errors: list,
    pre_import_mode: bool = False,
    root_spec: dict = None,
) -> None:
    """ADR-0008 Rev 6.4 Hard CI Gate [REV64_VEHICLE_QUALITY] for rebuilt machinery/crane/barge/yard/motorbike-row GLBs."""
    r_spec = root_spec if root_spec is not None else get_default_spec()
    forb_mats = r_spec["forbidden_machinery_mat_tokens"]
    forb_tex = r_spec["forbidden_machinery_tex_tokens"]

    if spec.get("rev64_pure_machinery"):
        for m in gltf.get("materials", []):
            mname = str(m.get("name") or "")
            ml = mname.lower()
            if any(tok in ml for tok in forb_mats):
                errors.append(
                    f"[REV64_VEHICLE_QUALITY] {rel}: pure machinery/crane/barge GLB uses forbidden wall/building atlas '{mname}'"
                )
        for im_ent in gltf.get("images", []):
            uri_l = str(im_ent.get("uri") or "").lower()
            if any(tok in uri_l for tok in forb_tex):
                errors.append(
                    f"[REV64_VEHICLE_QUALITY] {rel}: pure machinery/crane/barge GLB references forbidden wall/building texture '{uri_l}'"
                )
        for mesh in gltf.get("meshes", []):
            for prim in mesh.get("primitives", []):
                if "COLOR_0" not in prim.get("attributes", {}):
                    errors.append(f"[REV64_VEHICLE_QUALITY] {rel}: rebuilt machinery GLB missing COLOR_0 stream")
                    break

    if not pre_import_mode:
        imp_fp = glb_fp + ".import"
        if not os.path.isfile(imp_fp):
            errors.append(
                f"[REV64_VEHICLE_QUALITY] {rel}.import missing (rebuilt Rev 6.4 asset requires meshes/generate_lods=true)"
            )
        else:
            try:
                with open(imp_fp, "r", encoding="utf-8") as f:
                    imp_txt = f.read()
                if "meshes/generate_lods=true" not in imp_txt:
                    errors.append(
                        f"[REV64_VEHICLE_QUALITY] {rel}.import must set meshes/generate_lods=true (ADR-0008 Rev 6.4)"
                    )
            except OSError as exc:
                errors.append(f"[REV64_VEHICLE_QUALITY] Failed reading {rel}.import: {exc}")


def verify_traffic_suite(
    traffic_dir: str,
    spec: dict,
    errors: list,
    pre_import_mode: bool = False,
    quiet: bool = False,
) -> dict:
    """Section 2B: Verify Shared Automotive PBR Atlas + all Base Smooth LOD0 Traffic GLBs."""
    expected_atlas = spec["expected_traffic_textures"]
    expected_glbs = spec["expected_traffic_glbs"]
    arch_max = float(spec["caps"]["arch_mean_slope_max"])

    if not quiet:
        print(
            f"\n=== 2B. Verifying Shared Automotive PBR Atlas ({len(expected_atlas)}) + "
            f"ALL {len(expected_glbs)} Smooth LOD0 Base Traffic GLBs ([REV64_VEHICLE_QUALITY]) ==="
        )
    atlas_stats = verify_rev66_traffic_atlas(
        traffic_dir, errors, pre_import_mode=pre_import_mode, root_spec=spec, quiet=quiet
    )
    if not quiet:
        print(
            f"  [REV66_TRAFFIC_ATLAS] {atlas_stats['count']}/{len(expected_atlas)} maps | "
            f"VRAM ~{atlas_stats['vram_mb']:.2f} MB | normal_slope={atlas_stats['normal_slope']:.4f} (<={arch_max:.2f}) | "
            f"hq_import={atlas_stats['hq_normal']}"
        )

    traffic_bytes = 0
    traffic_tris = 0
    if not os.path.isdir(traffic_dir):
        errors.append(f"[REV64_VEHICLE_QUALITY] Missing Base traffic directory: {traffic_dir}")
    else:
        for tfn, tspec in expected_glbs.items():
            tfp = os.path.join(traffic_dir, tfn)
            if not os.path.isfile(tfp):
                errors.append(f"[REV64_VEHICLE_QUALITY] Missing Base traffic GLB: assets/models/traffic/{tfn}")
                continue
            try:
                tgltf, tbin, tsize = parse_glb(tfp)
            except Exception as exc:
                errors.append(f"[REV64_VEHICLE_QUALITY] Invalid Base traffic GLB {tfn}: {exc}")
                continue
            t_tris, (tax, tay, taz), t_mats = verify_rev64_traffic_glb(
                tgltf, tbin, tfp, tfn, tspec, errors, pre_import_mode=pre_import_mode, root_spec=spec
            )
            traffic_bytes += tsize
            traffic_tris += t_tris
            if not quiet:
                imp_note = "import=SKIP(--pre-import)" if pre_import_mode else "import=LOD_OK"
                print(
                    f"  OK traffic/{tfn:34s} | {t_tris:4d}/{tspec['max_tris']:4d} tris | {tsize/1024:5.1f} KB | "
                    f"W={tax[1]-tax[0]:4.2f} H={tay[1]-tay[0]:4.2f} D={taz[1]-taz[0]:5.2f} | mats={t_mats} | {imp_note}"
                )
        extra_traffic = [
            fn for fn in sorted(os.listdir(traffic_dir))
            if fn.endswith(".glb") and fn not in expected_glbs
        ]
        if extra_traffic:
            errors.append(
                f"[REV64_VEHICLE_QUALITY] Unexpected extra GLB(s) in assets/models/traffic/: {extra_traffic}"
            )

    return {
        "atlas_stats": atlas_stats,
        "traffic_bytes": traffic_bytes,
        "traffic_mb": traffic_bytes / (1024.0 * 1024.0),
        "traffic_tris": traffic_tris,
    }
