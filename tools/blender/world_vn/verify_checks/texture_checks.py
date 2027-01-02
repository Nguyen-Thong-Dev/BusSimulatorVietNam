#!/usr/bin/env python3
"""Square PoT PBR texture, JPEG baseline, alpha-dilate & Rev 6.4/6.6 normal-map checks."""

import math
import os
import struct

try:
    from PIL import Image
except ImportError:
    Image = None

from .spec_loader import get_default_spec


def check_jpeg_baseline_no_icc(jpg_path: str, errors: list) -> None:
    """Verify baseline JPEG (SOF0), zero progressive SOF2, and zero embedded ICC_PROFILE."""
    with open(jpg_path, "rb") as f:
        data = f.read()
    if not data.startswith(b"\xff\xd8"):
        errors.append(f"[JPG] Bad SOI header: {jpg_path}")
        return
    if b"ICC_PROFILE" in data:
        errors.append(f"[JPG] Embedded ICC profile found in {os.path.basename(jpg_path)}")
    i = 2
    found_sof0 = False
    while i < len(data) - 4:
        if data[i] != 0xFF:
            i += 1
            continue
        while i < len(data) and data[i] == 0xFF:
            i += 1
        if i >= len(data):
            break
        marker = data[i]
        i += 1
        if marker in (0xD8, 0xD9, 0x01) or (0xD0 <= marker <= 0xD7):
            continue
        if marker == 0xDA:
            break
        seg_len = struct.unpack_from(">H", data, i)[0]
        if marker == 0xC0:
            found_sof0 = True
        elif marker == 0xC2:
            errors.append(f"[JPG] Progressive JPEG (SOF2) forbidden in {os.path.basename(jpg_path)}")
        i += seg_len
    if not found_sof0:
        errors.append(f"[JPG] Missing baseline SOF0 marker in {os.path.basename(jpg_path)}")


def verify_alpha_dilated_rgba(png_path: str, fn: str, errors: list) -> None:
    """Verify alpha==0 pixels in cutout RGBA foliage/verge atlas are color-dilated (no black fringe halos)."""
    if Image is None:
        raise RuntimeError("Pillow (PIL) is required to verify alpha-dilated RGBA textures")
    with Image.open(png_path) as im_rgba:
        raw = im_rgba.convert("RGBA").tobytes()
    total_px = len(raw) // 4
    zero_cnt = 0
    black_zero = 0
    sum_g = 0
    for i in range(0, len(raw), 4):
        if raw[i + 3] == 0:
            zero_cnt += 1
            r, g, b = raw[i], raw[i + 1], raw[i + 2]
            sum_g += g
            if r <= 3 and g <= 3 and b <= 3:
                black_zero += 1
    if total_px > 0 and zero_cnt > 0:
        black_frac = black_zero / float(zero_cnt)
        mean_g = sum_g / float(zero_cnt)
        if black_frac > 0.05 or mean_g < 15.0:
            errors.append(
                f"[TEX] {fn} failed alpha_dilated check: {black_frac*100:.1f}% black alpha==0 pixels, "
                f"mean_g={mean_g:.1f} (pre-fill alpha==0 with foliage green + edge dilation)"
            )


def measure_normal_mean_slope(png_path: str) -> float:
    """Measure mean tangent-space slope sqrt(nx^2 + ny^2) on an RGB OpenGL normal map PNG."""
    if Image is None:
        raise RuntimeError("Pillow (PIL) is required to measure normal map slope")
    with Image.open(png_path) as im_src:
        raw = im_src.convert("RGB").tobytes()
    n_px = max(1, len(raw) // 3)
    slope_sum = 0.0
    inv1275 = 2.0 / 255.0
    for i in range(0, len(raw), 3):
        nx = raw[i] * inv1275 - 1.0
        ny = raw[i + 1] * inv1275 - 1.0
        slope_sum += math.hypot(nx, ny)
    return slope_sum / float(n_px)


def verify_rev64_normal_maps(
    tex_dir: str,
    errors: list,
    pre_import_mode: bool = False,
    spec: dict = None,
) -> dict:
    """ADR-0008 Rev 6.4 Hard CI Gate [REV64_PBR_NORMAL] for normal maps & .import high-quality compression."""
    root_spec = spec if spec is not None else get_default_spec()
    caps = root_spec["caps"]
    arch_maps = root_spec["arch_normal_maps"]
    arch_max = float(caps["arch_mean_slope_max"])
    micro_fn = str(root_spec["micro_normal_map"])
    micro_max = float(caps["micro_mean_slope_max"])

    slopes = {}
    for fn in arch_maps:
        fp = os.path.join(tex_dir, fn)
        if not os.path.isfile(fp):
            errors.append(f"[REV64_PBR_NORMAL] Missing architectural normal map: {fn}")
            continue
        ms = measure_normal_mean_slope(fp)
        slopes[fn] = ms
        if ms > arch_max:
            errors.append(
                f"[REV64_PBR_NORMAL] Architectural normal '{fn}' mean_slope={ms:.4f} > {arch_max:.2f} "
                f"(ADR-0008 Rev 6.4 requires bilateral edge-aware normals to prevent crumpled-paper walls)"
            )

    micro_fp = os.path.join(tex_dir, micro_fn)
    if not os.path.isfile(micro_fp):
        errors.append(f"[REV64_PBR_NORMAL] Missing micro detail normal map: {micro_fn}")
    else:
        ms_micro = measure_normal_mean_slope(micro_fp)
        slopes[micro_fn] = ms_micro
        if ms_micro > micro_max:
            errors.append(
                f"[REV64_PBR_NORMAL] Detail micro normal '{micro_fn}' mean_slope={ms_micro:.4f} > {micro_max:.2f} "
                f"(ADR-0008 Rev 6.4 requires soft micro plaster grain)"
            )

    normal_pngs = sorted(
        fn for fn in os.listdir(tex_dir)
        if fn.endswith("_normal.png") and os.path.isfile(os.path.join(tex_dir, fn))
    ) if os.path.isdir(tex_dir) else []
    hq_checked = 0
    for nfn in normal_pngs:
        imp_fp = os.path.join(tex_dir, nfn + ".import")
        if not os.path.isfile(imp_fp):
            if not pre_import_mode:
                errors.append(
                    f"[REV64_PBR_NORMAL] Missing .import for normal map '{nfn}' (requires compress/high_quality=true)"
                )
            continue
        hq_checked += 1
        try:
            with open(imp_fp, "r", encoding="utf-8") as f:
                imp_txt = f.read()
        except OSError as exc:
            errors.append(f"[REV64_PBR_NORMAL] Failed reading {nfn}.import: {exc}")
            continue
        if "compress/high_quality=true" not in imp_txt:
            errors.append(
                f"[REV64_PBR_NORMAL] Normal map '{nfn}.import' missing 'compress/high_quality=true' "
                f"(ADR-0008 Rev 6.4 requires HQ ETC2/BPTC normal compression)"
            )

    return {"slopes": slopes, "hq_checked": hq_checked, "normal_count": len(normal_pngs)}


def verify_world_textures(
    tex_dir: str,
    spec: dict,
    errors: list,
    pre_import_mode: bool = False,
    quiet: bool = False,
) -> dict:
    """Section 1: Verify all expected World VN Square PoT PBR textures, VRAM pool & Rev 6.4 normal gate."""
    expected_tex = spec["expected_world_textures"]
    caps = spec["caps"]
    vram_cap_mb = float(caps["world_tex_vram_cap_mb"])
    arch_maps = spec["arch_normal_maps"]
    micro_fn = str(spec["micro_normal_map"])

    if not quiet:
        print(
            f"=== 1. Verifying {len(expected_tex)} Photorealistic Square PoT PBR Textures in assets/world_vn/textures/ ==="
        )
    tex_bytes = 0
    est_vram_mb = 0.0
    found_tex = set()
    if not os.path.isdir(tex_dir):
        errors.append(f"Missing texture dir: {tex_dir}")
    else:
        for fn in sorted(os.listdir(tex_dir)):
            if fn.endswith(".import"):
                continue
            fp = os.path.join(tex_dir, fn)
            if not os.path.isfile(fp):
                continue
            found_tex.add(fn)
            sz = os.path.getsize(fp)
            tex_bytes += sz
            with Image.open(fp) as im:
                w, h = im.size
                mode = im.mode
            is_pot = (w == h) and (w > 0) and ((w & (w - 1)) == 0)
            if not is_pot:
                errors.append(f"[TEX] Non-square/non-PoT texture {fn}: {w}x{h}")
            tmeta = expected_tex.get(fn)
            if tmeta is None:
                errors.append(f"[TEX] Unexpected extra texture file: {fn}")
            else:
                exp_dim = int(tmeta["dim"])
                if w != exp_dim or h != exp_dim:
                    errors.append(f"[TEX] Dimension mismatch for {fn}: got {w}x{h}, expected {exp_dim}x{exp_dim}")
                req_mode = tmeta.get("mode")
                if req_mode and mode != req_mode:
                    errors.append(f"[TEX] {fn} must be {req_mode} PNG, got mode={mode}")
                if tmeta.get("alpha_dilated") and mode == "RGBA":
                    verify_alpha_dilated_rgba(fp, fn, errors)
                if tmeta.get("check_opengl_normal_mean") and mode == "RGB":
                    with Image.open(fp) as im_n:
                        raw = im_n.tobytes()
                    n_px = max(1, len(raw) // 3)
                    mr = sum(raw[0::3]) / n_px
                    mg = sum(raw[1::3]) / n_px
                    mb = sum(raw[2::3]) / n_px
                    min_b = float(tmeta.get("normal_min_b", 210.0))
                    if not (120.0 <= mr <= 136.0 and 120.0 <= mg <= 136.0 and mb >= min_b):
                        errors.append(f"[TEX] {fn} unbalanced OpenGL normal mean=({mr:.1f},{mg:.1f},{mb:.1f})")
            if fn.lower().endswith((".jpg", ".jpeg")):
                check_jpeg_baseline_no_icc(fp, errors)
            vram_mb = (w * h * 1.0 * 1.3333) / (1024.0 * 1024.0)
            est_vram_mb += vram_mb
            if not quiet:
                print(f"  OK {fn:34s} | {w:4d}x{h:<4d} | {sz/1024:6.1f} KB | ~{vram_mb:.2f} MB VRAM")
        for req_fn in sorted(expected_tex):
            if req_fn not in found_tex:
                errors.append(f"[TEX] Missing required texture: {req_fn}")

    if not quiet:
        print(
            f"  Texture Count: {len(found_tex)}/{len(expected_tex)} | "
            f"Est VRAM (8bpp BPTC/ASTC + mips): {est_vram_mb:.2f} MB (cap <= {vram_cap_mb:.2f} MB)"
        )
    if len(found_tex) != len(expected_tex):
        errors.append(f"[TEX] Expected exactly {len(expected_tex)} textures, found {len(found_tex)}")
    if est_vram_mb > vram_cap_mb:
        errors.append(
            f"[VRAM] Estimated World VN texture VRAM {est_vram_mb:.2f} MB exceeds {vram_cap_mb:.2f} MB budget!"
        )

    rev64_nrm = verify_rev64_normal_maps(tex_dir, errors, pre_import_mode=pre_import_mode, spec=spec)
    arch_slopes = [rev64_nrm["slopes"][k] for k in arch_maps if k in rev64_nrm["slopes"]]
    max_arch_slope = max(arch_slopes) if arch_slopes else 0.0
    micro_slope = rev64_nrm["slopes"].get(micro_fn, 0.0)
    if not quiet:
        print(
            f"  [REV64_PBR_NORMAL] Arch{len(arch_maps)} max_mean_slope={max_arch_slope:.4f} "
            f"(<={float(caps['arch_mean_slope_max']):.2f}) | "
            f"micro_normal={micro_slope:.4f} (<={float(caps['micro_mean_slope_max']):.2f}) | "
            f"HQ normal imports={rev64_nrm['hq_checked']}/{rev64_nrm['normal_count']}"
        )

    return {
        "found_count": len(found_tex),
        "expected_count": len(expected_tex),
        "tex_bytes": tex_bytes,
        "est_vram_mb": est_vram_mb,
        "vram_cap_mb": vram_cap_mb,
        "max_arch_slope": max_arch_slope,
        "micro_slope": micro_slope,
        "rev64_nrm": rev64_nrm,
    }
