#!/usr/bin/env python3
"""Compile v0.2.8 seg_02 Km 02 (Nga Tu Bon Nuoc) Regional 512x512 ETC2 Trim-Sheets.

Authority: ADR-0008 Rev 6.1 (Stage B Minimal Regional PBR Trim-Sheets).
Archives raw Nano Banana master sheets strictly into gitignored
`_staging/world_vn_pbr_src/` and compiles two Square PoT `512x512` RGB8
textures (`+0.34 MB` VRAM total -> `~29.59 <= 30.00 MB`) into
`assets/world_vn/textures/`:
  1. `vn_bonnuoc_architectural_trim_albedo.jpg` (512x512, 4 horizontal architectural bands)
  2. `vn_bonnuoc_qcvn_signs_albedo.jpg` (512x512, 2x2 QCVN 41:2019 signs + neutral KCN BH2 gateway + galvanized steel)

100% Political-Free & Brand-Free (ADR-0006 + ADR-0008 Rev 6.1).
"""

from __future__ import annotations

import argparse
import os
import shutil
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFont

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
SRC_DIR = os.path.join(REPO_ROOT, "_staging", "world_vn_pbr_src")
OUT_DIR = os.path.join(REPO_ROOT, "assets", "world_vn", "textures")
FONT_BOLD = os.path.join(REPO_ROOT, "assets", "fonts", "BeVietnamPro-Bold.ttf")
FONT_SEMI = os.path.join(REPO_ROOT, "assets", "fonts", "BeVietnamPro-SemiBold.ttf")

RAW_ARCH = os.path.join(SRC_DIR, "vn_bonnuoc_architectural_trim_raw.jpg")
RAW_SIGNS = os.path.join(SRC_DIR, "vn_bonnuoc_qcvn_substrate_raw.jpg")

OUT_ARCH = os.path.join(OUT_DIR, "vn_bonnuoc_architectural_trim_albedo.jpg")
OUT_SIGNS = os.path.join(OUT_DIR, "vn_bonnuoc_qcvn_signs_albedo.jpg")


def _load_font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size)


def _draw_centered(draw: ImageDraw.ImageDraw, cx: float, cy: float, text: str, font, fill) -> None:
    bbox = draw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    draw.text((cx - tw * 0.5 - bbox[0], cy - th * 0.5 - bbox[1]), text, font=font, fill=fill)


def _draw_arrow_up(draw: ImageDraw.ImageDraw, cx: float, cy: float, sz: float, fill) -> None:
    s = sz * 0.5
    pts = [
        (cx, cy - s),
        (cx + s * 0.85, cy - s * 0.05),
        (cx + s * 0.30, cy - s * 0.05),
        (cx + s * 0.30, cy + s),
        (cx - s * 0.30, cy + s),
        (cx - s * 0.30, cy - s * 0.05),
        (cx - s * 0.85, cy - s * 0.05),
    ]
    draw.polygon(pts, fill=fill)


def _draw_arrow_left(draw: ImageDraw.ImageDraw, cx: float, cy: float, sz: float, fill) -> None:
    s = sz * 0.5
    pts = [
        (cx - s, cy),
        (cx - s * 0.05, cy - s * 0.78),
        (cx - s * 0.05, cy - s * 0.28),
        (cx + s, cy - s * 0.28),
        (cx + s, cy + s * 0.28),
        (cx - s * 0.05, cy + s * 0.28),
        (cx - s * 0.05, cy + s * 0.78),
    ]
    draw.polygon(pts, fill=fill)


def _draw_arrow_right(draw: ImageDraw.ImageDraw, cx: float, cy: float, sz: float, fill) -> None:
    s = sz * 0.5
    pts = [
        (cx + s, cy),
        (cx + s * 0.05, cy - s * 0.78),
        (cx + s * 0.05, cy - s * 0.28),
        (cx - s, cy - s * 0.28),
        (cx - s, cy + s * 0.28),
        (cx + s * 0.05, cy + s * 0.28),
        (cx + s * 0.05, cy + s * 0.78),
    ]
    draw.polygon(pts, fill=fill)


def compile_architectural_trim(arch_src: str | None = None) -> None:
    os.makedirs(SRC_DIR, exist_ok=True)
    os.makedirs(OUT_DIR, exist_ok=True)
    if arch_src and os.path.isfile(arch_src) and os.path.abspath(arch_src) != os.path.abspath(RAW_ARCH):
        shutil.copy2(arch_src, RAW_ARCH)
    if not os.path.isfile(RAW_ARCH):
        raise FileNotFoundError(f"Missing raw architectural trim-sheet: {RAW_ARCH}")
    with Image.open(RAW_ARCH) as im:
        rgb = im.convert("RGB").resize((512, 512), Image.Resampling.LANCZOS)
        rgb.save(OUT_ARCH, quality=92, subsampling=0)
    print(f"[PBR] Compiled {OUT_ARCH} ({os.path.getsize(OUT_ARCH)} B, 512x512)")


def compile_qcvn_signs(signs_src: str | None = None) -> None:
    os.makedirs(SRC_DIR, exist_ok=True)
    os.makedirs(OUT_DIR, exist_ok=True)
    if signs_src and os.path.isfile(signs_src) and os.path.abspath(signs_src) != os.path.abspath(RAW_SIGNS):
        shutil.copy2(signs_src, RAW_SIGNS)
    if not os.path.isfile(RAW_SIGNS):
        raise FileNotFoundError(f"Missing raw QCVN sign substrate: {RAW_SIGNS}")

    with Image.open(RAW_SIGNS) as im:
        base = im.convert("RGB").resize((1024, 1024), Image.Resampling.LANCZOS)

    overlay = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    white = (242, 245, 242, 244)
    yellow_bg = (232, 186, 26, 246)
    dark_ink = (22, 26, 30, 248)
    navy_mon = (22, 62, 118, 242)
    slate_sub = (58, 74, 92, 232)
    accent_bar = (24, 108, 174, 238)

    # --- TOP-LEFT QUADRANT (0..512, 0..512): QCVN GREEN OVERHEAD HIGHWAY GANTRY ---
    # Yellow QL.1A badge
    draw.rounded_rectangle([182, 46, 330, 96], radius=10, fill=yellow_bg, outline=(32, 34, 36, 235), width=3)
    _draw_centered(draw, 256, 71, "QL.1A", _load_font(FONT_BOLD, 30), dark_ink)

    _draw_centered(draw, 256, 146, "TAM HIỆP", _load_font(FONT_BOLD, 44), white)
    _draw_centered(draw, 256, 202, "TRẢNG BOM - ĐÀ LẠT", _load_font(FONT_BOLD, 31), white)
    _draw_arrow_up(draw, 256, 266, 56, white)

    # Subtle divider line inside green panel
    draw.line([(46, 316), (466, 316)], fill=(235, 240, 235, 210), width=4)

    _draw_arrow_left(draw, 78, 364, 36, white)
    _draw_centered(draw, 286, 364, "Đ. HÀN THUYÊN (KCN BH 1)", _load_font(FONT_BOLD, 24), white)

    _draw_centered(draw, 224, 428, "Đ. 17A (KCN BH 2)", _load_font(FONT_BOLD, 26), white)
    _draw_arrow_right(draw, 434, 428, 36, white)

    # --- TOP-RIGHT QUADRANT (512..1024, 0..512): QCVN BLUE JUNCTION & STREET PLATES ---
    _draw_centered(draw, 768, 92, "NGÃ TƯ BỒN NƯỚC", _load_font(FONT_BOLD, 37), white)
    draw.line([(556, 134), (980, 134)], fill=(235, 242, 248, 205), width=4)

    _draw_arrow_up(draw, 768, 186, 44, white)
    _draw_centered(draw, 768, 240, "QL.1A - TAM HIỆP", _load_font(FONT_BOLD, 30), white)

    draw.line([(556, 282), (980, 282)], fill=(235, 242, 248, 205), width=3)
    # Two lower street-name sub-plates
    draw.rounded_rectangle([558, 310, 978, 378], radius=8, outline=white, width=3)
    _draw_centered(draw, 768, 344, "ĐƯỜNG HÀN THUYÊN", _load_font(FONT_BOLD, 28), white)

    draw.rounded_rectangle([558, 396, 978, 464], radius=8, outline=white, width=3)
    _draw_centered(draw, 768, 430, "ĐƯỜNG 17A - KCN BH 2", _load_font(FONT_BOLD, 28), white)

    # --- BOTTOM-LEFT QUADRANT (0..512, 512..1024): NEUTRAL KCN BIEN HOA 2 MONUMENT ---
    # Clean architectural header accent strip (neutral geometric — 0 brands, 0 political)
    draw.rectangle([42, 650, 470, 662], fill=accent_bar)
    _draw_centered(draw, 256, 718, "KHU CÔNG NGHIỆP", _load_font(FONT_BOLD, 34), navy_mon)
    _draw_centered(draw, 256, 774, "BIÊN HÒA 2", _load_font(FONT_BOLD, 50), navy_mon)
    draw.rectangle([86, 822, 426, 828], fill=(168, 178, 188, 220))
    _draw_centered(draw, 256, 864, "BIEN HOA INDUSTRIAL PARK 2", _load_font(FONT_SEMI, 21), slate_sub)
    _draw_centered(draw, 256, 902, "CỔNG ĐƯỜNG 17A - ĐỒNG NAI", _load_font(FONT_SEMI, 20), slate_sub)

    # --- BOTTOM-RIGHT QUADRANT (512..1024, 512..1024): PURE WEATHERED GALVANIZED STEEL ---
    # Keep 100% clean Nano Banana galvanized zinc spangle texture (no overlay!)

    # Composite with subtle substrate texture preservation (92% crisp ink + 8% grain bleed)
    composed = Image.alpha_composite(base.convert("RGBA"), overlay).convert("RGB")
    # Blend a touch of substrate luminance back over the composited ink for realistic weathering
    grain = ImageChops.multiply(composed, base)
    # Apply subtle 6% multiply weathering strictly over the painted sign quadrants
    final_1024 = Image.blend(composed, grain, 0.08)

    # Restore bottom-right quadrant 100% pristine from base
    br = base.crop((512, 512, 1024, 1024))
    final_1024.paste(br, (512, 512))

    final_512 = final_1024.resize((512, 512), Image.Resampling.LANCZOS)
    final_512.save(OUT_SIGNS, quality=93, subsampling=0)
    print(f"[PBR] Compiled {OUT_SIGNS} ({os.path.getsize(OUT_SIGNS)} B, 512x512)")


def main() -> int:
    ap = argparse.ArgumentParser(description="Compile v0.2.8 seg_02 Km 02 regional 512x512 trim-sheets.")
    ap.add_argument("--arch-src", default="", help="Optional path to raw architectural trim master JPG/PNG")
    ap.add_argument("--signs-src", default="", help="Optional path to raw QCVN signs substrate master JPG/PNG")
    args = ap.parse_args()
    compile_architectural_trim(args.arch_src or None)
    compile_qcvn_signs(args.signs_src or None)
    return 0


if __name__ == "__main__":
    sys.exit(main())
