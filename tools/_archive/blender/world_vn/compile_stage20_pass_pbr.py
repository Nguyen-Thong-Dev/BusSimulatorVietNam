#!/usr/bin/env python3
"""Stage-20 Mountain Pass PBR Compiler (ADR-0008 Rev 6.6 — Deo Chuoi, Deo Bao Loc & Deo Prenn).

Compiles 3 lightweight Square PoT World VN PBR textures (~0.92 MB total ETC2 VRAM; 73 -> 76 PBRs <= 48.00 MB):
  1. assets/world_vn/textures/vn_pass_gabion_wall_albedo.jpg  (512x512 baseline ICC-free JPEG, seamless X)
  2. assets/world_vn/textures/vn_pass_gabion_wall_normal.png  (256x256 OpenGL +Y bilateral normal, mean_slope <= 0.07)
  3. assets/world_vn/textures/vn_pass_qcvn_signs_albedo.jpg   (1024x1024 QCVN 41:2019 mountain pass signs atlas)

UV Layout of vn_pass_qcvn_signs_albedo.jpg (1024x1024; Blender V=0 bottom, V=1 top):
  Row 0 (Y   0..256, V 0.75..1.00):
    U 0.00..0.50: QCVN Green Pass Entry Banner ("DEO CHUOI - QL.20 / DI SO THAP - CAM VUOT")
    U 0.50..1.00: Summit Landmark Stone Plaque ("DINH DEO CHUOI - DO CAO 350M / DA HUOAI - LAM DONG")
  Row 1 (Y 256..512, V 0.50..0.75):
    U 0.00..0.50: QCVN Blue Escape Ramp Banner ("DUONG LANH NAN / BAI KIEM TRA PHANH")
    U 0.50..1.00: Highland Timber Viewpoint Sign ("DIEM DUNG NGAM CANH DEO CHUOI / CA PHE CAO NGUYEN")
  Row 2 (Y 512..768, V 0.25..0.50):
    U 0.00..0.25: QCVN Yellow-Black RIGHT Chevron Arrow
    U 0.25..0.50: QCVN Yellow-Black LEFT Chevron Arrow
    U 0.50..0.75: QCVN Red-Yellow Triangle "10%" Steep Slope Sign
    U 0.75..1.00: QCVN Red-Yellow Triangle Winding S-Curve Sign
  Row 3 (Y 768..1024, V 0.00..0.25):
    U 0.00..0.25: QCVN "40" Speed Limit Circle Sign
    U 0.25..0.50: QCVN No-Overtaking Circle Sign
    U 0.50..0.75: Red-White Reflective Hazard / Coc Tieu Stripes
    U 0.75..1.00: Left half Galvanized Steel Back (0.75..0.875) | Right half Highland Dark Timber (0.875..1.00)
"""

from __future__ import annotations

import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", "..", ".."))
SRC_DIR = os.path.join(REPO_ROOT, "_staging", "world_vn_pbr_src")
OUT_DIR = os.path.join(REPO_ROOT, "assets", "world_vn", "textures")

RAW_GABION_SRC = os.path.join(SRC_DIR, "src_vn_pass_gabion_wall.png")
OUT_GABION_ALBEDO = os.path.join(OUT_DIR, "vn_pass_gabion_wall_albedo.jpg")
OUT_GABION_NORMAL = os.path.join(OUT_DIR, "vn_pass_gabion_wall_normal.png")
OUT_SIGNS_ALBEDO = os.path.join(OUT_DIR, "vn_pass_qcvn_signs_albedo.jpg")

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


def _make_seamless_x(arr: np.ndarray, seam_w: int = 24) -> np.ndarray:
    """Smoothly cross-blend left/right edges so gabion/concrete retaining walls tile horizontally with 0 seam."""
    h, w, c = arr.shape
    out = arr.copy()
    rolled = np.roll(arr, w // 2, axis=1)
    # Blend across left/right edges using raised cosine in the center seam of the rolled image
    mask = np.zeros((1, w, 1), dtype=np.float32)
    half = w // 2
    for dx in range(-seam_w, seam_w + 1):
        x = (half + dx) % w
        t = 0.5 * (1.0 + math.cos(math.pi * dx / float(seam_w)))
        mask[0, x, 0] = t
    blended = rolled * (1.0 - mask) + arr * mask
    return np.roll(blended, -(w // 2), axis=1)


def _bilateral_normal_from_rgb(img_rgb: Image.Image, out_size: int = 256, strength: float = 0.72) -> tuple[Image.Image, float]:
    """Compute Rev 6.4 bilateral edge-aware OpenGL +Y normal map with mean_slope <= 0.07."""
    sm = img_rgb.resize((out_size, out_size), Image.Resampling.LANCZOS)
    # Smooth micro-grain with slight Gaussian blur before Sobel so stains do not become crumpled paper
    blur = sm.filter(ImageFilter.GaussianBlur(radius=1.1))
    arr = np.asarray(blur, dtype=np.float32) / 255.0
    luma = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]

    # Simple edge-preserving 3x3 bilateral pass in pure NumPy
    h, w = luma.shape
    acc_v = np.zeros_like(luma)
    acc_w = np.zeros_like(luma)
    sigma_r = 0.085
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

    # Periodic X, clamped Y Sobel gradients
    def _sample(a: np.ndarray, dy: int, dx: int) -> np.ndarray:
        r = np.roll(a, dx, axis=1)
        if dy == 0:
            return r
        out = np.empty_like(r)
        if dy > 0:
            out[:dy, :] = r[0:1, :]
            out[dy:, :] = r[:-dy, :]
        else:
            out[dy:, :] = r[-1:, :]
            out[:dy, :] = r[-dy:, :]
        return out

    gx = (
        (_sample(flt, -1, 1) + 2.0 * _sample(flt, 0, 1) + _sample(flt, 1, 1))
        - (_sample(flt, -1, -1) + 2.0 * _sample(flt, 0, -1) + _sample(flt, 1, -1))
    ) * (0.25 * strength)
    gy = (
        (_sample(flt, 1, -1) + 2.0 * _sample(flt, 1, 0) + _sample(flt, 1, 1))
        - (_sample(flt, -1, -1) + 2.0 * _sample(flt, -1, 0) + _sample(flt, -1, 1))
    ) * (0.25 * strength)

    # Clamp slope so mean_slope stays safely <= 0.068 (<< 0.08 CI cap)
    mag = np.hypot(gx, gy)
    mean_s = float(mag.mean())
    if mean_s > 0.062:
        sc = 0.058 / mean_s
        gx *= sc
        gy *= sc

    # OpenGL normal (+X right, +Y up => invert image-down gy)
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


def compile_gabion_wall(src_override: str = "") -> None:
    os.makedirs(SRC_DIR, exist_ok=True)
    os.makedirs(OUT_DIR, exist_ok=True)
    if src_override and os.path.isfile(src_override):
        im = Image.open(src_override).convert("RGB")
        if im.size != (1024, 1024):
            im = im.resize((1024, 1024), Image.Resampling.LANCZOS)
        im.save(RAW_GABION_SRC, "PNG")
    if not os.path.isfile(RAW_GABION_SRC):
        raise FileNotFoundError(f"Missing Nano Banana source: {RAW_GABION_SRC}")

    src_im = Image.open(RAW_GABION_SRC).convert("RGB")
    arr = np.asarray(src_im.resize((512, 512), Image.Resampling.LANCZOS), dtype=np.float32)
    arr = _make_seamless_x(arr, seam_w=22)
    # Physical sRGB calibration (<= 0.84, muted highland concrete/stone realism)
    arr = np.clip(arr * 0.92, 18.0, 214.0)
    alb_im = Image.fromarray(arr.astype(np.uint8), "RGB")
    alb_im.save(OUT_GABION_ALBEDO, "JPEG", quality=90, optimize=True, progressive=False)

    nrm_im, mean_slope = _bilateral_normal_from_rgb(alb_im, out_size=256, strength=0.72)
    nrm_im.save(OUT_GABION_NORMAL, "PNG", optimize=True)
    print(f"[PBR] Gabion wall compiled: albedo={alb_im.size}, normal={nrm_im.size} mean_slope={mean_slope:.4f}")


def _weather_rect(panel: Image.Image, seed: int = 11) -> Image.Image:
    arr = np.asarray(panel, dtype=np.float32)
    h, w, _ = arr.shape
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    fine = rng.normal(0.0, 1.8, size=(h, w, 1)).astype(np.float32)
    top_fade = np.clip(1.0 - yy / 24.0, 0.0, 1.0) ** 1.6
    streak = 0.5 + 0.5 * np.sin(xx * 0.11 + seed * 1.9) * np.cos(xx * 0.052 - seed)
    mul = 1.0 - 0.075 * top_fade * (0.5 + 0.5 * streak)
    out = np.clip(arr * mul[:, :, None] + fine, 14.0, 212.0)
    return Image.fromarray(out.astype(np.uint8), "RGB")


def compile_qcvn_pass_signs() -> None:
    os.makedirs(OUT_DIR, exist_ok=True)
    atlas = Image.new("RGB", (1024, 1024), (72, 76, 78))

    # --- 1. Row 0 Left (0..512, 0..256): QCVN Green Pass Entry Banner ---
    p_entry = Image.new("RGB", (512, 256), (22, 104, 62))
    d = ImageDraw.Draw(p_entry)
    d.rectangle([10, 10, 501, 245], outline=(224, 226, 222), width=6)
    d.rectangle([18, 18, 493, 237], outline=(224, 226, 222), width=2)
    d.rectangle([24, 166, 488, 228], fill=(214, 174, 34))
    _center_text(d, 256, 62, "ĐÈO CHUỐI - QL.20", _fit_font(d, "ĐÈO CHUỐI - QL.20", 440, 44), (228, 230, 226), (12, 54, 32))
    _center_text(d, 256, 124, "ĐẠ HUOAI - LÂM ĐỒNG  |  DỐC 10%", _fit_font(d, "ĐẠ HUOAI - LÂM ĐỒNG  |  DỐC 10%", 448, 24, bold=False), (218, 224, 218))
    _center_text(d, 256, 197, "ĐI SỐ THẤP - CẤM VƯỢT TRÊN ĐÈO", _fit_font(d, "ĐI SỐ THẤP - CẤM VƯỢT TRÊN ĐÈO", 440, 24), (24, 26, 28))
    atlas.paste(_weather_rect(p_entry, 101), (0, 0))

    # --- 2. Row 0 Right (512..1024, 0..256): Summit Landmark Stone Plaque ---
    p_sum = Image.new("RGB", (512, 256), (68, 72, 70))
    d = ImageDraw.Draw(p_sum)
    # Granite recessed inner plaque
    d.rectangle([12, 12, 499, 243], fill=(42, 74, 58), outline=(188, 176, 146), width=8)
    d.rectangle([24, 24, 487, 231], outline=(212, 184, 96), width=3)
    _center_text(d, 256, 66, "ĐỈNH ĐÈO CHUỐI", _fit_font(d, "ĐỈNH ĐÈO CHUỐI", 420, 44), (226, 200, 96), (20, 34, 26))
    _center_text(d, 256, 134, "ĐỘ CAO 350M", _fit_font(d, "ĐỘ CAO 350M", 380, 38), (224, 226, 222), (18, 30, 24))
    _center_text(d, 256, 196, "QUỐC LỘ 20 - CỬA NGÕ CAO NGUYÊN", _fit_font(d, "QUỐC LỘ 20 - CỬA NGÕ CAO NGUYÊN", 432, 21, bold=False), (208, 216, 210))
    atlas.paste(_weather_rect(p_sum, 102), (512, 0))

    # --- 3. Row 1 Left (0..512, 256..512): QCVN Escape Ramp / Brake Check Sign ---
    p_esc = Image.new("RGB", (512, 256), (24, 84, 156))
    d = ImageDraw.Draw(p_esc)
    d.rectangle([10, 10, 501, 245], outline=(224, 226, 226), width=6)
    # Red-white hazard checkerboard bar at bottom
    sq = 32
    for i in range(15):
        col = (196, 36, 32) if (i % 2 == 0) else (222, 224, 222)
        d.rectangle([16 + i * sq, 198, min(496, 16 + (i + 1) * sq), 238], fill=col)
    _center_text(d, 256, 68, "ĐƯỜNG LÁNH NẠN", _fit_font(d, "ĐƯỜNG LÁNH NẠN", 440, 44), (226, 228, 228), (14, 42, 82))
    _center_text(d, 256, 130, "BÃI KIỂM TRA PHANH KHẨN CẤP", _fit_font(d, "BÃI KIỂM TRA PHANH KHẨN CẤP", 440, 26), (224, 196, 62))
    _center_text(d, 256, 174, "EMERGENCY ESCAPE RAMP  -  100M", _fit_font(d, "EMERGENCY ESCAPE RAMP  -  100M", 440, 19, bold=False), (214, 220, 226))
    atlas.paste(_weather_rect(p_esc, 103), (0, 256))

    # --- 4. Row 1 Right (512..1024, 256..512): Highland Timber Viewpoint Pavilion Sign ---
    p_vp = Image.new("RGB", (512, 256), (78, 52, 34))
    d = ImageDraw.Draw(p_vp)
    for py in range(0, 256, 32):
        tone = 68 + ((py // 32) % 3) * 8
        d.rectangle([0, py, 512, py + 31], fill=(tone + 14, int(tone * 0.72), int(tone * 0.48)))
        d.line([0, py, 512, py], fill=(44, 28, 18), width=2)
    d.rectangle([12, 12, 499, 243], outline=(206, 174, 102), width=6)
    _center_text(d, 256, 66, "TRẠM NGẮM CẢNH ĐÈO CHUỐI", _fit_font(d, "TRẠM NGẮM CẢNH ĐÈO CHUỐI", 450, 32), (228, 210, 126), (34, 20, 12))
    _center_text(d, 256, 134, "CÀ PHÊ CAO NGUYÊN - NƯỚC MÍA", _fit_font(d, "CÀ PHÊ CAO NGUYÊN - NƯỚC MÍA", 440, 27), (224, 222, 214), (30, 18, 10))
    _center_text(d, 256, 194, "DỪNG CHÂN - KIỂM TRA PHANH - NGẮM THUNG LŨNG", _fit_font(d, "DỪNG CHÂN - KIỂM TRA PHANH - NGẮM THUNG LŨNG", 450, 18, bold=False), (212, 206, 190))
    atlas.paste(_weather_rect(p_vp, 104), (512, 256))

    # --- 5 & 6. Row 2 Left (0..256 RIGHT chevron, 256..512 LEFT chevron) ---
    for idx, dir_sign in ((0, 1), (1, -1)):
        pc = Image.new("RGB", (256, 256), (218, 174, 24))
        dc = ImageDraw.Draw(pc)
        dc.rectangle([6, 6, 249, 249], outline=(32, 32, 32), width=8)
        if dir_sign > 0:
            poly = [(58, 30), (140, 30), (216, 128), (140, 226), (58, 226), (134, 128)]
        else:
            poly = [(198, 30), (116, 30), (40, 128), (116, 226), (198, 226), (122, 128)]
        dc.polygon(poly, fill=(24, 24, 26))
        atlas.paste(_weather_rect(pc, 105 + idx), (idx * 256, 512))

    # --- 7. Row 2 (512..768): QCVN Red-Yellow Triangle "10%" Steep Slope ---
    p_10 = Image.new("RGB", (256, 256), (214, 176, 34))
    d = ImageDraw.Draw(p_10)
    tri_out = [(128, 14), (242, 232), (14, 232)]
    tri_in = [(128, 48), (212, 212), (44, 212)]
    d.polygon(tri_out, fill=(192, 34, 28))
    d.polygon(tri_in, fill=(218, 182, 36))
    # Black slope wedge inside triangle
    d.polygon([(64, 204), (196, 204), (196, 156)], fill=(24, 24, 26))
    _center_text(d, 122, 126, "10%", _font(42, bold=True), (24, 24, 26))
    atlas.paste(_weather_rect(p_10, 107), (512, 512))

    # --- 8. Row 2 (768..1024): QCVN Red-Yellow Triangle Winding S-Curve ---
    p_sc = Image.new("RGB", (256, 256), (214, 176, 34))
    d = ImageDraw.Draw(p_sc)
    d.polygon(tri_out, fill=(192, 34, 28))
    d.polygon(tri_in, fill=(218, 182, 36))
    d.line([(114, 202), (114, 162), (154, 134), (114, 106), (138, 80)], fill=(24, 24, 26), width=16, joint="curve")
    d.polygon([(148, 66), (118, 76), (142, 98)], fill=(24, 24, 26))
    atlas.paste(_weather_rect(p_sc, 108), (768, 512))

    # --- 9. Row 3 (0..256): QCVN "40" Speed Limit ---
    p_40 = Image.new("RGB", (256, 256), (152, 156, 158))
    d = ImageDraw.Draw(p_40)
    d.ellipse([12, 12, 244, 244], fill=(194, 34, 30))
    d.ellipse([42, 42, 214, 214], fill=(224, 224, 220))
    _center_text(d, 128, 128, "40", _font(96, bold=True), (24, 24, 26))
    atlas.paste(_weather_rect(p_40, 109), (0, 768))

    # --- 10. Row 3 (256..512): QCVN No Overtaking ---
    p_no = Image.new("RGB", (256, 256), (152, 156, 158))
    d = ImageDraw.Draw(p_no)
    d.ellipse([12, 12, 244, 244], fill=(194, 34, 30))
    d.ellipse([42, 42, 214, 214], fill=(224, 224, 220))
    # Two stylized car silhouettes (left red, right black)
    d.rounded_rectangle([62, 102, 118, 162], radius=8, fill=(190, 34, 30))
    d.rectangle([68, 162, 82, 174], fill=(190, 34, 30))
    d.rectangle([98, 162, 112, 174], fill=(190, 34, 30))
    d.rounded_rectangle([138, 102, 194, 162], radius=8, fill=(28, 28, 30))
    d.rectangle([144, 162, 158, 174], fill=(28, 28, 30))
    d.rectangle([174, 162, 188, 174], fill=(28, 28, 30))
    atlas.paste(_weather_rect(p_no, 110), (256, 768))

    # --- 11. Row 3 (512..768): Red-White Striped Post / Coc Tieu Reflective Band ---
    p_rw = Image.new("RGB", (256, 256), (218, 220, 218))
    d = ImageDraw.Draw(p_rw)
    for sy in range(0, 256, 64):
        d.rectangle([0, sy, 256, sy + 32], fill=(192, 34, 30))
        d.rectangle([0, sy + 32, 256, sy + 64], fill=(218, 220, 216))
    atlas.paste(_weather_rect(p_rw, 111), (512, 768))

    # --- 12. Row 3 (768..1024): Galvanized Steel Back (left) + Highland Dark Timber (right) ---
    p_mt = Image.new("RGB", (256, 256), (138, 144, 148))
    d = ImageDraw.Draw(p_mt)
    # Left 128px: galvanized steel with rivets
    for y in range(0, 256, 8):
        v = 132 + ((y // 8) % 3) * 5
        d.line([0, y, 127, y], fill=(v, v + 3, v + 5), width=8)
    for rx in (18, 108):
        for ry in (24, 128, 232):
            d.ellipse([rx - 4, ry - 4, rx + 4, ry + 4], fill=(92, 96, 100))
    # Right 128px: weathered highland dark timber planks
    for x in range(128, 256, 24):
        base = 74 + ((x // 24) % 3) * 9
        d.rectangle([x, 0, min(255, x + 23), 255], fill=(base + 14, int(base * 0.72), int(base * 0.46)))
        d.line([x, 0, x, 255], fill=(42, 28, 18), width=2)
    atlas.paste(_weather_rect(p_mt, 112), (768, 768))

    atlas.save(OUT_SIGNS_ALBEDO, "JPEG", quality=92, optimize=True, progressive=False)
    arr = np.asarray(atlas, dtype=np.float32) / 255.0
    print(f"[PBR] QCVN pass signs atlas compiled: {atlas.size}, p95_sRGB={float(np.percentile(arr, 95)):.3f}")


if __name__ == "__main__":
    src_arg = sys.argv[1] if len(sys.argv) > 1 else ""
    compile_gabion_wall(src_arg)
    compile_qcvn_pass_signs()
