#!/usr/bin/env python3
"""Stage-23A Deo Bao Loc Master Mountain Pass PBR Compiler (v0.2.28 — ADR-0008 Rev 6.6).

Compiles 5 Square PoT World VN PBR textures (+3.17 MB est VRAM; 76 -> 81 PBRs = 47.25 <= 48.00 MB):
  1. assets/world_vn/textures/vn_baoloc_basalt_cliff_albedo.jpg  (1024x1024 baseline ICC-free JPEG, seamless XY)
  2. assets/world_vn/textures/vn_baoloc_basalt_cliff_normal.png  (512x512 OpenGL +Y bilateral HQ normal, mean_slope <= 0.068)
  3. assets/world_vn/textures/vn_baoloc_mossy_bark_albedo.jpg    (256x256 baseline ICC-free JPEG, seamless XY)
  4. assets/world_vn/textures/vn_baoloc_mossy_bark_normal.png    (256x256 OpenGL +Y bilateral HQ normal, mean_slope <= 0.068)
  5. assets/world_vn/textures/vn_baoloc_pass_signs_albedo.jpg    (1024x1024 QCVN 41:2019 Deo Bao Loc signs & concrete trim)

UV Layout of vn_baoloc_pass_signs_albedo.jpg (1024x1024; Blender V=0 bottom, V=1 top):
  Row 0 (Y   0..256, V 0.75..1.00):
    U 0.00..0.50: QCVN Green Pass Gateway ("DEO BAO LOC - QL.20 / DAI 10 KM | 108 KHUC CUA | DOC 10%")
    U 0.50..1.00: Summit Stone Plaque ("DINH DEO BAO LOC - DO CAO 850M / CUA NGO TP. BAO LOC")
  Row 1 (Y 256..512, V 0.50..0.75):
    U 0.00..0.50: Foot Rest & Brake-Check Fascia ("TRAM DUNG CHAN DEO BAO LOC / KIEM TRA PHANH - CA PHE CAO NGUYEN")
    U 0.50..1.00: Mid-Pass Viewpoint Banner ("VONG CANH DAI NGAN DEO BAO LOC / BE NUOC LAM MAT PHANH")
  Row 2 (Y 512..768, V 0.25..0.50):
    U 0.00..0.25: Bridge Nameplate ("CAU DA M'RE / QL.20 - KM 97")
    U 0.25..0.50: Climbing Lane Sign ("LAN LEO DOC BEN PHAI")
    U 0.50..0.75: Escape Ramp Sign ("DUONG LANH NAN / 200M")
    U 0.75..1.00: Left Red-White Hazard Stripes (0.75..0.875) | Right Galvanized Steel (0.875..1.00)
  Row 3 (Y 768..1024, V 0.00..0.25):
    U 0.00..0.50: Weathered Mountain Pass Concrete Buttress / Retaining Wall Panel
    U 0.50..0.75: Blue Corrugated Highland Metal Roof Sheet
    U 0.75..1.00: Highland Warm Dark Timber Planks
"""

from __future__ import annotations

import argparse
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", "..", ".."))
SRC_DIR = os.path.join(REPO_ROOT, "_staging", "world_vn_pbr_src")
OUT_DIR = os.path.join(REPO_ROOT, "assets", "world_vn", "textures")

RAW_BASALT_SRC = os.path.join(SRC_DIR, "src_vn_baoloc_basalt_cliff.png")
RAW_BARK_SRC = os.path.join(SRC_DIR, "src_vn_baoloc_mossy_bark.png")

OUT_BASALT_ALB = os.path.join(OUT_DIR, "vn_baoloc_basalt_cliff_albedo.jpg")
OUT_BASALT_NRM = os.path.join(OUT_DIR, "vn_baoloc_basalt_cliff_normal.png")
OUT_BARK_ALB = os.path.join(OUT_DIR, "vn_baoloc_mossy_bark_albedo.jpg")
OUT_BARK_NRM = os.path.join(OUT_DIR, "vn_baoloc_mossy_bark_normal.png")
OUT_SIGNS_ALB = os.path.join(OUT_DIR, "vn_baoloc_pass_signs_albedo.jpg")

FONT_BOLD = (
    os.path.join(REPO_ROOT, "assets", "fonts", "BeVietnamPro-Bold.ttf"),
    r"C:\Windows\Fonts\segoeuib.ttf",
    r"C:\Windows\Fonts\arialbd.ttf",
)
FONT_SEMI = (
    os.path.join(REPO_ROOT, "assets", "fonts", "BeVietnamPro-SemiBold.ttf"),
    r"C:\Windows\Fonts\segoeuib.ttf",
    r"C:\Windows\Fonts\arialbd.ttf",
)


def _font(sz: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    for p in (FONT_BOLD if bold else FONT_SEMI):
        if os.path.isfile(p):
            try:
                return ImageFont.truetype(p, int(sz))
            except OSError:
                continue
    raise FileNotFoundError("Vietnamese TTF font missing")


def _fit_font(draw: ImageDraw.ImageDraw, txt: str, max_w: int, start_sz: int, min_sz: int = 14, bold: bool = True):
    for sz in range(int(start_sz), int(min_sz) - 1, -1):
        f = _font(sz, bold=bold)
        bb = draw.textbbox((0, 0), txt, font=f)
        if (bb[2] - bb[0]) <= max_w:
            return f
    return _font(min_sz, bold=bold)


def _center_text(draw: ImageDraw.ImageDraw, cx: int, cy: int, txt: str, font, fill, shadow=None, off=(2, 2)) -> None:
    bb = draw.textbbox((0, 0), txt, font=font)
    tx = int(round(cx - 0.5 * (bb[2] - bb[0]) - bb[0]))
    ty = int(round(cy - 0.5 * (bb[3] - bb[1]) - bb[1]))
    if shadow is not None:
        draw.text((tx + off[0], ty + off[1]), txt, font=font, fill=shadow)
    draw.text((tx, ty), txt, font=font, fill=fill)


def _make_seamless_axis(arr: np.ndarray, axis: int, seam_w: int) -> np.ndarray:
    n = arr.shape[axis]
    rolled = np.roll(arr, n // 2, axis=axis)
    mask_1d = np.zeros(n, dtype=np.float32)
    half = n // 2
    for d in range(-seam_w, seam_w + 1):
        idx = (half + d) % n
        mask_1d[idx] = 0.5 * (1.0 + math.cos(math.pi * d / float(seam_w)))
    mask = mask_1d[:, None, None] if axis == 0 else mask_1d[None, :, None]
    blended = rolled * (1.0 - mask) + arr * mask
    return np.roll(blended, -(n // 2), axis=axis)


def _make_seamless_xy(arr: np.ndarray, seam_w: int = 24) -> np.ndarray:
    return _make_seamless_axis(_make_seamless_axis(arr, 1, seam_w), 0, seam_w)


def _bilateral_normal_from_rgb(
    img_rgb: Image.Image, out_size: int, strength: float = 0.72, target_slope: float = 0.058
) -> tuple[Image.Image, float]:
    """Rev 6.4/6.6 edge-aware bilateral OpenGL +Y normal map with mean_slope <= 0.068."""
    sm = img_rgb.resize((out_size, out_size), Image.Resampling.LANCZOS)
    blur = sm.filter(ImageFilter.GaussianBlur(radius=1.0))
    arr = np.asarray(blur, dtype=np.float32) / 255.0
    luma = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]

    acc_v = np.zeros_like(luma)
    acc_w = np.zeros_like(luma)
    sigma_r = 0.090
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            sh = np.roll(np.roll(luma, dy, axis=0), dx, axis=1)
            ws = 1.0 if (dx == 0 and dy == 0) else (0.65 if (dx == 0 or dy == 0) else 0.42)
            diff = sh - luma
            wr = np.exp(-(diff * diff) / (2.0 * sigma_r * sigma_r))
            wt = ws * wr
            acc_v += sh * wt
            acc_w += wt
    flt = acc_v / np.maximum(acc_w, 1e-6)

    gx = (
        (np.roll(np.roll(flt, 1, 0), -1, 1) + 2.0 * np.roll(flt, -1, 1) + np.roll(np.roll(flt, -1, 0), -1, 1))
        - (np.roll(np.roll(flt, 1, 0), 1, 1) + 2.0 * np.roll(flt, 1, 1) + np.roll(np.roll(flt, -1, 0), 1, 1))
    ) * (0.25 * strength)
    gy = (
        (np.roll(np.roll(flt, -1, 0), 1, 1) + 2.0 * np.roll(flt, -1, 0) + np.roll(np.roll(flt, -1, 0), -1, 1))
        - (np.roll(np.roll(flt, 1, 0), 1, 1) + 2.0 * np.roll(flt, 1, 0) + np.roll(np.roll(flt, 1, 0), -1, 1))
    ) * (0.25 * strength)

    mag = np.hypot(gx, gy)
    mean_s = float(mag.mean())
    if mean_s > target_slope + 0.004:
        sc = target_slope / mean_s
        gx *= sc
        gy *= sc

    nx = -gx
    ny = gy
    nz = np.sqrt(np.clip(1.0 - nx * nx - ny * ny, 0.05, 1.0))
    nlen = np.sqrt(nx * nx + ny * ny + nz * nz)
    nx /= nlen
    ny /= nlen
    nz /= nlen

    rgb = np.stack([nx * 0.5 + 0.5, ny * 0.5 + 0.5, nz * 0.5 + 0.5], axis=-1)
    u8 = np.clip(np.round(rgb * 255.0), 0, 255).astype(np.uint8)
    final_slope = float(np.hypot((u8[:, :, 0] / 255.0) * 2.0 - 1.0, (u8[:, :, 1] / 255.0) * 2.0 - 1.0).mean())
    return Image.fromarray(u8, "RGB"), final_slope


def _compile_photo_pair(
    raw_dst: str,
    src_override: str,
    out_alb: str,
    out_nrm: str,
    alb_dim: int,
    nrm_dim: int,
    seam_w: int,
    gain: float,
    label: str,
) -> None:
    os.makedirs(SRC_DIR, exist_ok=True)
    os.makedirs(OUT_DIR, exist_ok=True)
    if src_override and os.path.isfile(src_override):
        im = Image.open(src_override).convert("RGB")
        if im.size != (1024, 1024):
            im = im.resize((1024, 1024), Image.Resampling.LANCZOS)
        im.save(raw_dst, "PNG")
    if not os.path.isfile(raw_dst):
        raise FileNotFoundError(f"Missing Nano Banana source: {raw_dst}")

    src_im = Image.open(raw_dst).convert("RGB")
    arr = np.asarray(src_im.resize((alb_dim, alb_dim), Image.Resampling.LANCZOS), dtype=np.float32)
    arr = _make_seamless_xy(arr, seam_w=seam_w)
    # Physical sRGB calibration (sRGB <= 0.84, zero black crush under AgX)
    arr = np.clip(arr * gain + 8.0, 22.0, 210.0)
    alb_im = Image.fromarray(arr.astype(np.uint8), "RGB")
    alb_im.save(out_alb, "JPEG", quality=90, optimize=True, progressive=False)

    nrm_im, mean_slope = _bilateral_normal_from_rgb(alb_im, out_size=nrm_dim, strength=0.78, target_slope=0.060)
    nrm_im.save(out_nrm, "PNG", optimize=True)
    print(f"[PBR] {label}: albedo={alb_im.size}, normal={nrm_im.size}, mean_slope={mean_slope:.4f}")


def _weather_rect(panel: Image.Image, seed: int = 23) -> Image.Image:
    arr = np.asarray(panel, dtype=np.float32)
    h, w, _ = arr.shape
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    fine = rng.normal(0.0, 1.8, size=(h, w, 1)).astype(np.float32)
    top_fade = np.clip(1.0 - yy / 26.0, 0.0, 1.0) ** 1.5
    streak = 0.5 + 0.5 * np.sin(xx * 0.11 + seed * 1.7) * np.cos(xx * 0.048 - seed)
    mul = 1.0 - 0.075 * top_fade * (0.5 + 0.5 * streak)
    out = np.clip(arr * mul[:, :, None] + fine, 16.0, 212.0)
    return Image.fromarray(out.astype(np.uint8), "RGB")


def compile_baoloc_pass_signs() -> None:
    os.makedirs(OUT_DIR, exist_ok=True)
    atlas = Image.new("RGB", (1024, 1024), (72, 76, 78))

    # Row 0 Left (0..512, 0..256): QCVN Green Deo Bao Loc Pass Gateway Banner
    p_gw = Image.new("RGB", (512, 256), (20, 102, 60))
    d = ImageDraw.Draw(p_gw)
    d.rectangle([10, 10, 501, 245], outline=(222, 224, 220), width=6)
    d.rectangle([18, 18, 493, 237], outline=(222, 224, 220), width=2)
    d.rectangle([24, 166, 488, 228], fill=(214, 174, 34))
    _center_text(d, 256, 62, "ĐÈO BẢO LỘC - QL.20", _fit_font(d, "ĐÈO BẢO LỘC - QL.20", 442, 44), (226, 228, 224), (10, 52, 30))
    _center_text(d, 256, 124, "DÀI 10 KM  |  108 KHÚC CUA  |  DỐC 10%", _fit_font(d, "DÀI 10 KM  |  108 KHÚC CUA  |  DỐC 10%", 452, 23, bold=False), (218, 224, 218))
    _center_text(d, 256, 197, "ĐI SỐ THẤP - GIỮ KHOẢNG CÁCH - CẤM VƯỢT", _fit_font(d, "ĐI SỐ THẤP - GIỮ KHOẢNG CÁCH - CẤM VƯỢT", 446, 21), (22, 24, 26))
    atlas.paste(_weather_rect(p_gw, 201), (0, 0))

    # Row 0 Right (512..1024, 0..256): Summit Landmark Stone Plaque (850M)
    p_sum = Image.new("RGB", (512, 256), (66, 70, 68))
    d = ImageDraw.Draw(p_sum)
    d.rectangle([12, 12, 499, 243], fill=(38, 70, 54), outline=(186, 174, 144), width=8)
    d.rectangle([24, 24, 487, 231], outline=(210, 182, 92), width=3)
    _center_text(d, 256, 66, "ĐỈNH ĐÈO BẢO LỘC", _fit_font(d, "ĐỈNH ĐÈO BẢO LỘC", 426, 44), (224, 198, 94), (18, 32, 24))
    _center_text(d, 256, 134, "ĐỘ CAO 850M", _fit_font(d, "ĐỘ CAO 850M", 380, 38), (222, 224, 220), (16, 28, 22))
    _center_text(d, 256, 196, "QUỐC LỘ 20 - CỬA NGÕ TP. BẢO LỘC", _fit_font(d, "QUỐC LỘ 20 - CỬA NGÕ TP. BẢO LỘC", 434, 21, bold=False), (206, 214, 208))
    atlas.paste(_weather_rect(p_sum, 202), (512, 0))

    # Row 1 Left (0..512, 256..512): Foot Rest & Brake-Check Station Fascia
    p_rest = Image.new("RGB", (512, 256), (34, 72, 108))
    d = ImageDraw.Draw(p_rest)
    d.rectangle([10, 10, 501, 245], outline=(212, 182, 96), width=6)
    d.rectangle([18, 176, 493, 236], fill=(54, 44, 34))
    _center_text(d, 256, 62, "TRẠM DỪNG CHÂN ĐÈO BẢO LỘC", _fit_font(d, "TRẠM DỪNG CHÂN ĐÈO BẢO LỘC", 456, 31), (228, 206, 114), (16, 34, 52))
    _center_text(d, 256, 126, "KIỂM TRA PHANH - CÀ PHÊ CAO NGUYÊN - ĐẶC SẢN", _fit_font(d, "KIỂM TRA PHANH - CÀ PHÊ CAO NGUYÊN - ĐẶC SẢN", 456, 19, bold=False), (220, 224, 226))
    _center_text(d, 256, 206, "CHÂN ĐÈO ĐẠ M'RI  -  QUỐC LỘ 20", _fit_font(d, "CHÂN ĐÈO ĐẠ M'RI  -  QUỐC LỘ 20", 430, 22), (222, 218, 208))
    atlas.paste(_weather_rect(p_rest, 203), (0, 256))

    # Row 1 Right (512..1024, 256..512): Mid-Pass Viewpoint & Brake-Cooling Banner (Secular ADR-0006)
    p_vp = Image.new("RGB", (512, 256), (72, 48, 32))
    d = ImageDraw.Draw(p_vp)
    for py in range(0, 256, 32):
        tone = 64 + ((py // 32) % 3) * 8
        d.rectangle([0, py, 512, py + 31], fill=(tone + 14, int(tone * 0.72), int(tone * 0.48)))
        d.line([0, py, 512, py], fill=(42, 26, 16), width=2)
    d.rectangle([12, 12, 499, 243], outline=(206, 174, 102), width=6)
    _center_text(d, 256, 64, "VỌNG CẢNH ĐẠI NGÀN ĐÈO BẢO LỘC", _fit_font(d, "VỌNG CẢNH ĐẠI NGÀN ĐÈO BẢO LỘC", 456, 28), (228, 208, 122), (32, 18, 10))
    _center_text(d, 256, 132, "BỂ NƯỚC LÀM MÁT PHANH - NGẮM THUNG LŨNG", _fit_font(d, "BỂ NƯỚC LÀM MÁT PHANH - NGẮM THUNG LŨNG", 452, 21), (222, 220, 214), (28, 16, 10))
    _center_text(d, 256, 194, "DỪNG XE AN TOÀN  |  KIỂM TRA LỐP & PHANH", _fit_font(d, "DỪNG XE AN TOÀN  |  KIỂM TRA LỐP & PHANH", 444, 19, bold=False), (210, 204, 188))
    atlas.paste(_weather_rect(p_vp, 204), (512, 256))

    # Row 2 Col 0 (0..256, 512..768): Cau Da M'Re Bridge Nameplate
    p_br = Image.new("RGB", (256, 256), (22, 82, 152))
    d = ImageDraw.Draw(p_br)
    d.rectangle([10, 10, 245, 245], outline=(222, 224, 224), width=6)
    _center_text(d, 128, 92, "CẦU ĐẠ M'RÊ", _fit_font(d, "CẦU ĐẠ M'RÊ", 216, 34), (226, 228, 226), (12, 40, 78))
    _center_text(d, 128, 164, "QL.20 - KM 97", _fit_font(d, "QL.20 - KM 97", 204, 26, bold=False), (218, 200, 76))
    atlas.paste(_weather_rect(p_br, 205), (0, 512))

    # Row 2 Col 1 (256..512, 512..768): QCVN Climbing Lane Sign
    p_cl = Image.new("RGB", (256, 256), (22, 82, 152))
    d = ImageDraw.Draw(p_cl)
    d.rectangle([10, 10, 245, 245], outline=(222, 224, 224), width=6)
    # Two upward arrows + right climbing lane arrow
    for ax in (76, 128, 180):
        d.line([(ax, 156), (ax, 66)], fill=(224, 226, 226), width=10)
        d.polygon([(ax, 42), (ax - 16, 72), (ax + 16, 72)], fill=(224, 226, 226))
    _center_text(d, 128, 198, "LÀN LEO DỐC", _fit_font(d, "LÀN LEO DỐC", 216, 26), (224, 198, 66))
    atlas.paste(_weather_rect(p_cl, 206), (256, 512))

    # Row 2 Col 2 (512..768, 512..768): Escape Ramp 200M
    p_es = Image.new("RGB", (256, 256), (24, 84, 154))
    d = ImageDraw.Draw(p_es)
    d.rectangle([10, 10, 245, 245], outline=(222, 224, 224), width=6)
    for i in range(8):
        col = (196, 36, 32) if (i % 2 == 0) else (222, 224, 222)
        d.rectangle([16 + i * 28, 196, min(240, 16 + (i + 1) * 28), 236], fill=col)
    _center_text(d, 128, 76, "ĐƯỜNG", _fit_font(d, "ĐƯỜNG", 216, 34), (226, 228, 228))
    _center_text(d, 128, 124, "LÁNH NẠN", _fit_font(d, "LÁNH NẠN", 216, 34), (224, 196, 62))
    _center_text(d, 128, 168, "200M", _fit_font(d, "200M", 180, 28), (226, 228, 228))
    atlas.paste(_weather_rect(p_es, 207), (512, 512))

    # Row 2 Col 3 (768..1024, 512..768): Red-White Hazard Stripes (left) | Galvanized Steel (right)
    p_hz = Image.new("RGB", (256, 256), (138, 144, 148))
    d = ImageDraw.Draw(p_hz)
    for k in range(0, 256, 32):
        col = (192, 38, 34) if ((k // 32) % 2 == 0) else (216, 218, 214)
        d.rectangle([0, k, 127, k + 31], fill=col)
    for k in range(0, 256, 16):
        sh = 130 + ((k // 16) % 2) * 8
        d.rectangle([128, k, 255, k + 15], fill=(sh, sh + 3, sh + 6))
    atlas.paste(_weather_rect(p_hz, 208), (768, 512))

    # Row 3 Left (0..512, 768..1024): Weathered Mountain Concrete Buttress / Retaining Panel
    rng = np.random.default_rng(209)
    yy, xx = np.mgrid[0:256, 0:512].astype(np.float32)
    base_c = np.full((256, 512, 3), [138.0, 136.0, 128.0], dtype=np.float32)
    # Subtle pour joints + damp mossy foot gradient + rain-runoff streaks
    joint = ((yy % 64) < 3).astype(np.float32) * 18.0 + ((xx % 128) < 2).astype(np.float32) * 12.0
    moss_b = np.clip((yy - 160.0) / 96.0, 0.0, 1.0) ** 1.4
    streak = 0.5 + 0.5 * np.sin(xx * 0.085) * np.cos(xx * 0.031 + 1.2)
    noise = rng.normal(0.0, 4.5, size=(256, 512, 1)).astype(np.float32)
    base_c -= joint[:, :, None]
    base_c[:, :, 0] -= moss_b * (28.0 + 14.0 * streak)
    base_c[:, :, 1] -= moss_b * (16.0 + 8.0 * streak)
    base_c[:, :, 2] -= moss_b * (32.0 + 14.0 * streak)
    base_c = np.clip(base_c + noise, 42.0, 198.0)
    atlas.paste(Image.fromarray(base_c.astype(np.uint8), "RGB"), (0, 768))

    # Row 3 Col 2 (512..768, 768..1024): Blue Corrugated Highland Metal Roof Sheet
    yy_r, xx_r = np.mgrid[0:256, 0:256].astype(np.float32)
    rib = 0.5 + 0.5 * np.sin(xx_r * (2.0 * math.pi / 16.0))
    roof = np.zeros((256, 256, 3), dtype=np.float32)
    roof[:, :, 0] = 52.0 + rib * 26.0
    roof[:, :, 1] = 88.0 + rib * 34.0
    roof[:, :, 2] = 128.0 + rib * 42.0
    roof += rng.normal(0.0, 2.2, size=(256, 256, 1)).astype(np.float32)
    atlas.paste(Image.fromarray(np.clip(roof, 24.0, 204.0).astype(np.uint8), "RGB"), (512, 768))

    # Row 3 Col 3 (768..1024, 768..1024): Highland Warm Dark Timber Planks
    p_wd = Image.new("RGB", (256, 256), (92, 62, 40))
    d = ImageDraw.Draw(p_wd)
    for py in range(0, 256, 32):
        tone = 82 + ((py // 32) % 3) * 10
        d.rectangle([0, py, 255, py + 30], fill=(tone + 14, int(tone * 0.72), int(tone * 0.46)))
        d.line([0, py + 31, 255, py + 31], fill=(44, 28, 18), width=2)
    atlas.paste(_weather_rect(p_wd, 210), (768, 768))

    atlas.save(OUT_SIGNS_ALB, "JPEG", quality=92, optimize=True, progressive=False)
    print(f"[PBR] Deo Bao Loc pass signs & concrete trim compiled: {OUT_SIGNS_ALB} {atlas.size}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Compile Stage-23A Deo Bao Loc PBRs.")
    parser.add_argument("--basalt-src", default="", help="Path to raw Nano Banana wet basalt image")
    parser.add_argument("--bark-src", default="", help="Path to raw Nano Banana mossy bark image")
    args = parser.parse_args()

    _compile_photo_pair(
        RAW_BASALT_SRC, args.basalt_src, OUT_BASALT_ALB, OUT_BASALT_NRM,
        alb_dim=1024, nrm_dim=512, seam_w=36, gain=1.02, label="Basalt cliff",
    )
    _compile_photo_pair(
        RAW_BARK_SRC, args.bark_src, OUT_BARK_ALB, OUT_BARK_NRM,
        alb_dim=256, nrm_dim=256, seam_w=18, gain=0.98, label="Mossy bark",
    )
    compile_baoloc_pass_signs()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
