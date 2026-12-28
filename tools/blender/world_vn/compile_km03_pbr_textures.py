#!/usr/bin/env python3
"""v0.2.1 Stage 3 (Km 2.10 - Km 3.20) Brand-Free & Political-Free PBR Texture Compiler (ADR-0008 Rev 5.1).

Compiles the 2 new Nano Banana photorealistic 2x2 architectural/port PBR sheets + Poly Haven CC0
metal substrates (strictly in gitignored _staging/world_vn_pbr_src/) into 10 VRAM-optimized
Square Power-of-Two PBR maps inside assets/world_vn/textures/:
  - vn_km03_port_logistics_{albedo.jpg(1024), normal.png(512), orm.png(256), emissive.png(256)}
  - vn_km03_tanvan_urban_{albedo.jpg(1024), normal.png(512), orm.png(256), emissive.png(256)}
  - vn_km03_signs_props_{albedo.jpg(1024), emissive.png(256)}

STRICT NEUTRALITY COMPLIANCE (Stage 3+):
  - ZERO political flags, party symbols, government/military banners or slogans.
  - ZERO real-world copyrighted brands or real storefront names.
  - 100% natural original Vietnamese everyday business & neutral QCVN geographic road signage.
"""

import os
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)
from compile_pbr_textures_v2 import derive_clean_architectural_normal
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", "..", ".."))
SRC_DIR = os.path.join(REPO_ROOT, "_staging", "world_vn_pbr_src")
PH_DIR = os.path.join(SRC_DIR, "polyhaven")
OUT_DIR = os.path.join(REPO_ROOT, "assets", "world_vn", "textures")
FONT_BOLD = os.path.join(REPO_ROOT, "assets", "fonts", "BeVietnamPro-Bold.ttf")
FONT_SEMI = os.path.join(REPO_ROOT, "assets", "fonts", "BeVietnamPro-SemiBold.ttf")

os.makedirs(OUT_DIR, exist_ok=True)


def get_font(size: int, bold: bool = True):
    for p in (FONT_BOLD if bold else FONT_SEMI, FONT_SEMI, "DejaVuSans-Bold.ttf", "arialbd.ttf"):
        try:
            if p and (os.path.isfile(p) or not os.path.isabs(p)):
                return ImageFont.truetype(p, size)
        except OSError:
            continue
    return ImageFont.load_default()


def load_rgb(path: str, dim: int = None) -> Image.Image:
    im = Image.open(path).convert("RGB")
    if dim is not None and im.size != (dim, dim):
        im = im.resize((dim, dim), Image.Resampling.LANCZOS)
    return im


def load_ph(asset: str, kind: str, dim: int) -> Image.Image:
    for ext in ("jpg", "png"):
        p = os.path.join(PH_DIR, asset, f"{asset}_{kind}.{ext}")
        if os.path.isfile(p):
            return load_rgb(p, dim)
    raise FileNotFoundError(f"Missing Poly Haven CC0 map: {asset}_{kind}")


def save_jpg(im: Image.Image, name: str, q: int = 88) -> str:
    w, h = im.size
    assert w == h and (w & (w - 1)) == 0, f"Non-PoT {name}: {w}x{h}"
    p = os.path.join(OUT_DIR, name)
    im.convert("RGB").save(p, format="JPEG", quality=q, subsampling=0, optimize=True, progressive=False)
    return p


def save_png(im: Image.Image, name: str) -> str:
    w, h = im.size
    assert w == h and (w & (w - 1)) == 0, f"Non-PoT {name}: {w}x{h}"
    p = os.path.join(OUT_DIR, name)
    im.save(p, format="PNG", optimize=True)
    return p


def derive_normal_from_albedo(im_rgb: Image.Image, dim: int, strength: float = 0.75, flat_thresh: float = 0.022) -> Image.Image:
    return derive_clean_architectural_normal(im_rgb, dim=dim, strength=strength, flat_thresh=flat_thresh)


def compile_port_logistics_sheet(normals_only: bool = False) -> None:
    src = load_rgb(os.path.join(SRC_DIR, "pbr_vn_km03_port_logistics.jpg"), 1024)
    save_png(derive_clean_architectural_normal(src, 512, strength=0.78, flat_thresh=0.022), "vn_km03_port_logistics_normal.png")
    if normals_only:
        return
    save_jpg(src, "vn_km03_port_logistics_albedo.jpg", q=88)

    arr = np.asarray(src.resize((256, 256), Image.Resampling.LANCZOS), dtype=np.float32) / 255.0
    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    sat = np.max(arr, axis=-1) - np.min(arr, axis=-1)
    ao = np.clip(0.68 + 0.32 * np.sqrt(np.clip(lum, 0.0, 1.0)), 0.62, 1.0)
    rough = np.full_like(lum, 0.62)
    metal = np.full_like(lum, 0.30)

    h2 = 128
    # TL corrugated shipping containers: painted weathered steel
    rough[:h2, :h2] = 0.54
    metal[:h2, :h2] = 0.45
    # TR port warehouse & marine barge hull steel
    rough[:h2, h2:] = 0.58
    metal[:h2, h2:] = 0.50
    # BL terracotta villa roof tiles & stucco
    rough[h2:, :h2] = 0.78
    metal[h2:, :h2] = 0.04
    # BR left half: high-rise concrete & glass; right half: glossy amber/teal petrol Alu
    br_glass = (lum[h2:, h2:192] < 0.34) & (sat[h2:, h2:192] < 0.16)
    rough[h2:, h2:192] = np.where(br_glass, 0.14, 0.80)
    metal[h2:, h2:192] = np.where(br_glass, 0.06, 0.04)
    rough[h2:, 192:] = 0.30
    metal[h2:, 192:] = 0.42

    orm = Image.fromarray(np.clip(np.stack([ao, rough, metal], axis=-1) * 255.0, 0, 255).astype(np.uint8), "RGB")
    save_png(orm, "vn_km03_port_logistics_orm.png")

    # Warm night glow strictly on high-rise apartment glass panes (BR left) & villa windows (BL lower)
    emi = np.zeros((256, 256, 3), dtype=np.float32)
    emi[h2:, h2:192, 0] = np.where(br_glass, 0.84, 0.0)
    emi[h2:, h2:192, 1] = np.where(br_glass, 0.70, 0.0)
    emi[h2:, h2:192, 2] = np.where(br_glass, 0.44, 0.0)
    save_png(
        Image.fromarray(np.clip(emi * 255.0, 0, 255).astype(np.uint8), "RGB").filter(ImageFilter.GaussianBlur(0.8)),
        "vn_km03_port_logistics_emissive.png",
    )


def compile_tanvan_urban_sheet(normals_only: bool = False) -> None:
    src = load_rgb(os.path.join(SRC_DIR, "pbr_vn_km03_tanvan_urban.jpg"), 1024)
    save_png(derive_clean_architectural_normal(src, 512, strength=0.74, flat_thresh=0.024), "vn_km03_tanvan_urban_normal.png")
    if normals_only:
        return
    save_jpg(src, "vn_km03_tanvan_urban_albedo.jpg", q=88)

    arr = np.asarray(src.resize((256, 256), Image.Resampling.LANCZOS), dtype=np.float32) / 255.0
    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    sat = np.max(arr, axis=-1) - np.min(arr, axis=-1)
    is_glass = (lum < 0.28) & (sat < 0.18)
    is_metal = (sat < 0.12) & (lum > 0.36) & (lum < 0.72)

    ao = np.clip(0.68 + 0.32 * np.sqrt(np.clip(lum, 0.0, 1.0)), 0.62, 1.0)
    rough = np.where(is_glass, 0.16, np.where(is_metal, 0.44, 0.84))
    metal = np.where(is_metal, 0.34, 0.02)
    orm = Image.fromarray(np.clip(np.stack([ao, rough, metal], axis=-1) * 255.0, 0, 255).astype(np.uint8), "RGB")
    save_png(orm, "vn_km03_tanvan_urban_orm.png")

    emi = np.zeros((256, 256, 3), dtype=np.float32)
    h2 = 128
    pane = (lum < 0.25) & (sat < 0.16)
    pane[h2:, h2:] = False  # No night glow on fences/aggregate/stripes quadrant
    emi[:, :, 0] = np.where(pane, 0.82, 0.0)
    emi[:, :, 1] = np.where(pane, 0.66, 0.0)
    emi[:, :, 2] = np.where(pane, 0.42, 0.0)
    save_png(
        Image.fromarray(np.clip(emi * 255.0, 0, 255).astype(np.uint8), "RGB").filter(ImageFilter.GaussianBlur(0.8)),
        "vn_km03_tanvan_urban_emissive.png",
    )


def _blend_substrate(base: Image.Image, color: tuple, box: tuple, strength: float = 0.86) -> None:
    x0, y0, x1, y1 = box
    crop = np.asarray(base.crop(box), dtype=np.float32)
    lum = (0.299 * crop[:, :, 0] + 0.587 * crop[:, :, 1] + 0.114 * crop[:, :, 2]) / 255.0
    grain = np.clip(0.84 + (lum - 0.5) * (1.0 - strength) * 1.8, 0.72, 1.06)
    out = np.zeros_like(crop)
    for c in range(3):
        out[:, :, c] = np.clip(color[c] * grain, 0, 255)
    base.paste(Image.fromarray(out.astype(np.uint8), "RGB"), (x0, y0))


def _draw_centered(draw: ImageDraw.ImageDraw, cx: int, cy: int, text: str, font, fill: tuple) -> None:
    bb = draw.textbbox((0, 0), text, font=font)
    tw = bb[2] - bb[0]
    th = bb[3] - bb[1]
    draw.text((cx - tw // 2, cy - th // 2 - bb[1]), text, font=font, fill=fill)


def compile_signs_props_sheet() -> None:
    """1024x1024 100% Brand-Free & Political-Free Stage 3 Vietnamese Signage Atlas on real metal substrate.

    Exact UV layout (V=1 top at Y=0, V=0 bottom at Y=1024):
      Row 0 (Y 0..128,   V 0.8750..1.0000): TRAM XANG DAU NAM DONG [X 0..512] | BAI CONTAINER TAN PHUC [X 512..1024]
      Row 1 (Y 128..256, V 0.7500..0.8750): CANG HANG HOA BEN SONG [X 0..512] | GARA CO KHI MINH TAM [X 512..1024]
      Row 2 (Y 256..384, V 0.6250..0.7500): MAM VO XE TAI HOA BINH [X 0..512] | COM BINH DAN DONG QUE [X 512..1024]
      Row 3 (Y 384..512, V 0.5000..0.6250): CO GIOI THANH DAT [X 0..512] | VAT LIEU XAY DUNG AN THINH [X 512..1024]
      Row 4 (Y 512..672, V 0.3438..0.5000): QCVN Gantry Green/Blue (BIEN HOA - QL.1A - DA LAT) [X 0..640] | QCVN Gantry Side (DT.743 / CANG BEN SONG) [X 640..1024]
      Row 5 (Y 672..848, V 0.1719..0.3438): Highway Safety Billboard (AN TOAN GIAO THONG) [X 0..640] | QCVN CAU DONG NAI 500m [X 640..1024]
      Row 6 (Y 848..1024, V 0.0000..0.1719): QCVN R.420 Urban Zone Blue Silhouette [X 0..384] | Red-White Diagonal Ramp Chevron [X 384..704] | Yellow-Black Port Curb [X 704..1024]
    """
    substrate = load_ph("box_profile_metal_sheet", "diffuse", 1024)
    im = substrate.copy()
    emi = Image.new("RGB", (256, 256), (0, 0, 0))
    d = ImageDraw.Draw(im)
    de = ImageDraw.Draw(emi)

    # --- ROW 0: Natural Original Fuel Station & Container Depot ---
    # 0A: TRAM XANG DAU NAM DONG (Warm amber-gold top + Deep ocean-teal fascia — 100% original!)
    _blend_substrate(im, (236, 174, 44), (0, 0, 512, 66), 0.88)
    _blend_substrate(im, (14, 96, 114), (0, 66, 512, 128), 0.88)
    d.rectangle([0, 62, 512, 68], fill=(246, 248, 248))
    _draw_centered(d, 256, 31, "TR\u1ea0M X\u0102NG D\u1ea6U NAM \u0110\u00d4NG", get_font(30), (16, 44, 54))
    _draw_centered(d, 256, 97, "X\u0102NG RON 95  \u2022  D\u1ea6U DIESEL  \u2022  D\u1ea6U NH\u1edaT", get_font(19), (246, 248, 246))
    de.rectangle([2, 2, 126, 30], fill=(235, 195, 110))

    # 0B: BAI CONTAINER TAN PHUC (Deep steel blue + warm ochre stripe)
    _blend_substrate(im, (24, 62, 112), (512, 0, 1024, 96), 0.86)
    _blend_substrate(im, (218, 154, 34), (512, 96, 1024, 128), 0.88)
    _draw_centered(d, 768, 36, "B\u00c3I CONTAINER T\u00c2N PH\u00daC", get_font(30), (248, 250, 252))
    _draw_centered(d, 768, 76, "KHO B\u00c3I  \u2022  V\u1eacN T\u1ea2I  \u2022  B\u1ed0C X\u1ebeP 24/7", get_font(18), (242, 224, 134))
    de.rectangle([130, 2, 254, 24], fill=(155, 185, 225))

    # --- ROW 1: Riverfront Port Warehouse & Roadside Mechanical Garage ---
    # 1A: CANG HANG HOA BEN SONG
    _blend_substrate(im, (238, 242, 246), (0, 128, 512, 256), 0.88)
    d.rectangle([8, 136, 504, 248], outline=(24, 72, 132), width=5)
    _draw_centered(d, 256, 174, "C\u1ea2NG H\u00c0NG H\u00d3A B\u1ebeN S\u00d4NG", get_font(28), (20, 58, 116))
    _draw_centered(d, 256, 220, "KHO V\u1eacN  \u2022  CONTAINER  \u2022  B\u1ebeN TH\u1ee6Y N\u1ed8I \u0110\u1ecaA", get_font(17), (168, 58, 32))
    de.rectangle([4, 34, 124, 60], fill=(140, 165, 200))

    # 1B: GARA CO KHI MINH TAM
    _blend_substrate(im, (28, 116, 182), (512, 128, 1024, 256), 0.88)
    d.rectangle([520, 136, 1016, 248], outline=(246, 248, 250), width=4)
    _draw_centered(d, 768, 174, "GARA C\u01a0 KH\u00cd MINH T\u00c2M", get_font(30), (250, 248, 242))
    _draw_centered(d, 768, 220, "S\u1eecA CH\u1eeeA XE T\u1ea2I  \u2022  \u0110\u1ed2NG S\u01a0N  \u2022  THAY NH\u1edaT", get_font(18), (246, 226, 98))
    de.rectangle([130, 34, 254, 60], fill=(130, 180, 225))

    # --- ROW 2: Tire/Rim Shop & Roadside Com Binh Dan ---
    # 2A: MAM VO XE TAI HOA BINH
    _blend_substrate(im, (232, 236, 238), (0, 256, 512, 384), 0.86)
    d.rectangle([8, 264, 504, 376], outline=(26, 86, 146), width=5)
    _draw_centered(d, 256, 300, "M\u00c2M V\u1ece XE T\u1ea2I H\u00d2A B\u00ccNH", get_font(30), (22, 68, 132))
    _draw_centered(d, 256, 346, "V\u00c1 V\u1ece L\u01afU \u0110\u1ed8NG  \u2022  C\u00c2N M\u00c2M  \u2022  THAY L\u1ed0P", get_font(18), (182, 42, 34))

    # 2B: COM BINH DAN DONG QUE
    _blend_substrate(im, (186, 46, 34), (512, 256, 1024, 384), 0.88)
    d.rectangle([520, 264, 1016, 376], outline=(248, 224, 82), width=4)
    _draw_centered(d, 768, 300, "C\u01a0M B\u00ccNH D\u00c2N \u0110\u1ed2NG QU\u00ca", get_font(29), (252, 234, 88))
    _draw_centered(d, 768, 346, "N\u01af\u1edaC M\u00cdA  \u2022  C\u00c0 PH\u00ca  \u2022  PH\u1ee4C V\u1ee4 T\u00c0I X\u1ebe", get_font(18), (248, 248, 244))
    de.rectangle([130, 66, 252, 94], fill=(195, 135, 60))

    # --- ROW 3: Machinery Yard & Aggregate Building Materials ---
    # 3A: CO GIOI THANH DAT
    _blend_substrate(im, (238, 238, 234), (0, 384, 512, 512), 0.86)
    d.rectangle([8, 392, 504, 504], outline=(212, 118, 24), width=5)
    _draw_centered(d, 256, 430, "C\u01a0 GI\u1edaI TH\u00c0NH \u0110\u1ea0T", get_font(34), (196, 86, 22))
    _draw_centered(d, 256, 476, "XE \u0110\u00c0O  \u2022  XE LU  \u2022  M\u00c1Y X\u00daC C\u00d4NG TR\u00ccNH", get_font(18), (36, 46, 58))

    # 3B: VAT LIEU XAY DUNG AN THINH
    _blend_substrate(im, (236, 230, 218), (512, 384, 1024, 512), 0.86)
    d.rectangle([520, 392, 1016, 504], outline=(146, 66, 36), width=5)
    _draw_centered(d, 768, 430, "V\u1eacT LI\u1ec6U X\u00c2Y D\u1ef0NG AN TH\u1ecaNH", get_font(26), (138, 54, 28))
    _draw_centered(d, 768, 476, "C\u00c1T \u0110\u00c1  \u2022  G\u1ea0CH NG\u00d3I  \u2022  XI M\u0102NG  \u2022  S\u1eaeT TH\u00c9P", get_font(18), (38, 52, 68))

    # --- ROW 4: QCVN Highway Directional Portal Gantry (Pure Neutral Geography!) ---
    # 4A: Straight Highway Board (Green QCVN expressway directional board)
    _blend_substrate(im, (14, 112, 64), (0, 512, 640, 672), 0.90)
    d.rectangle([10, 522, 630, 662], outline=(246, 248, 248), width=5)
    d.rounded_rectangle([24, 536, 134, 586], radius=8, fill=(244, 198, 28))
    _draw_centered(d, 79, 561, "QL.1A", get_font(26), (22, 26, 30))
    _draw_centered(d, 382, 558, "TP. BI\u00caN H\u00d2A  \u2022  \u0110\u00c0 L\u1ea0T", get_font(30), (248, 250, 248))
    _draw_centered(d, 320, 608, "C\u1ea6U V\u01af\u1ee2T T\u00c2N V\u1ea0N  \u2014  C\u1ea6U \u0110\u1ed2NG NAI", get_font(20), (236, 246, 238))
    for ax in (180, 320, 460):
        d.polygon([(ax, 650), (ax - 14, 632), (ax + 14, 632)], fill=(248, 250, 248))
    de.rectangle([4, 130, 158, 166], fill=(95, 165, 115))

    # 4B: Interchange Exit Board (Blue QCVN urban/port board)
    _blend_substrate(im, (18, 92, 174), (640, 512, 1024, 672), 0.90)
    d.rectangle([650, 522, 1014, 662], outline=(246, 248, 252), width=5)
    _draw_centered(d, 832, 558, "\u2190  \u0110T.743  \u2022  D\u0128 AN", get_font(25), (248, 250, 252))
    d.line([(666, 592), (998, 592)], fill=(246, 248, 252), width=3)
    _draw_centered(d, 832, 626, "C\u1ea2NG B\u1ebeN S\u00d4NG  \u2192", get_font(25), (250, 224, 82))
    de.rectangle([162, 130, 252, 166], fill=(95, 135, 190))

    # --- ROW 5: Neutral Road-Safety Highway Billboard + Cau Dong Nai 500m ---
    # 5A: Road Safety Billboard (100% neutral scenic road safety, ZERO brand/political!)
    _blend_substrate(im, (24, 96, 148), (0, 672, 640, 788), 0.88)
    _blend_substrate(im, (22, 128, 86), (0, 788, 640, 848), 0.88)
    d.rectangle([10, 682, 630, 838], outline=(244, 246, 248), width=4)
    _draw_centered(d, 320, 718, "AN TO\u00c0N GIAO TH\u00d4NG", get_font(38), (252, 228, 72))
    _draw_centered(d, 320, 764, "H\u1ea0NH PH\u00daC M\u1eccI NH\u00c0", get_font(26), (248, 250, 252))
    _draw_centered(d, 320, 816, "GI\u1eee KHO\u1ea2NG C\u00c1CH AN TO\u00c0N  \u2022  \u0110I \u0110\u00daNG L\u00c0N \u0110\u01af\u1edcNG", get_font(18), (244, 250, 244))
    de.rectangle([4, 170, 158, 210], fill=(120, 165, 195))

    # 5B: QCVN CAU DONG NAI 500m
    _blend_substrate(im, (18, 96, 178), (640, 672, 1024, 848), 0.90)
    d.rectangle([650, 682, 1014, 838], outline=(248, 248, 252), width=5)
    _draw_centered(d, 832, 724, "C\u1ea6U \u0110\u1ed2NG NAI", get_font(32), (250, 250, 252))
    _draw_centered(d, 832, 774, "500 m", get_font(36), (252, 224, 62))
    _draw_centered(d, 832, 816, "GI\u1ea2M T\u1ed0C \u0110\u1ed8  \u2022  60 KM/H", get_font(18), (242, 246, 252))
    de.rectangle([162, 170, 252, 210], fill=(90, 130, 185))

    # --- ROW 6: QCVN R.420 Urban Zone Silhouette | Red-White Ramp Chevron | Yellow-Black Port Curb ---
    # 6A: QCVN R.420 Blue Urban Zone Sign (X 0..384, Y 848..1024)
    uz = Image.new("RGB", (384, 176), (18, 92, 178))
    du = ImageDraw.Draw(uz)
    du.rectangle([8, 8, 376, 168], outline=(248, 248, 252), width=6)
    # Clean white city skyline silhouette matching QCVN R.420!
    du.rectangle([38, 136, 346, 146], fill=(248, 248, 252))
    for bx0, by0, bx1 in [
        (56, 84, 96), (96, 54, 136), (144, 92, 186), (192, 42, 234),
        (242, 76, 286), (292, 60, 328),
    ]:
        du.rectangle([bx0, by0, bx1, 136], fill=(248, 248, 252))
    du.polygon([(56, 84), (76, 62), (96, 84)], fill=(248, 248, 252))
    du.polygon([(144, 92), (165, 70), (186, 92)], fill=(248, 248, 252))
    im.paste(uz, (0, 848))

    # 6B: Red-and-White Diagonal Overpass Ramp Chevron (strictly clipped 320x176 sub-tile!)
    rw = Image.new("RGB", (320, 176), (242, 242, 240))
    drw = ImageDraw.Draw(rw)
    for sx in range(-64, 384, 52):
        drw.polygon([(sx, 176), (sx + 26, 176), (sx + 72, 0), (sx + 46, 0)], fill=(198, 32, 34))
    im.paste(rw, (384, 848))

    # 6C: Yellow-Black Diagonal Port Weighbridge Curb (strictly clipped 320x176 sub-tile!)
    yb = Image.new("RGB", (320, 176), (242, 198, 26))
    dyb = ImageDraw.Draw(yb)
    for sx in range(-64, 384, 48):
        dyb.polygon([(sx, 176), (sx + 24, 176), (sx + 68, 0), (sx + 44, 0)], fill=(30, 32, 36))
    im.paste(yb, (704, 848))

    save_jpg(im, "vn_km03_signs_props_albedo.jpg", q=90)
    save_png(emi.filter(ImageFilter.GaussianBlur(0.5)), "vn_km03_signs_props_emissive.png")


def main() -> int:
    normals_only = "--normals-only" in sys.argv
    compile_port_logistics_sheet(normals_only=normals_only)
    compile_tanvan_urban_sheet(normals_only=normals_only)
    if not normals_only:
        compile_signs_props_sheet()

    names = [
        "vn_km03_port_logistics_albedo.jpg",
        "vn_km03_port_logistics_normal.png",
        "vn_km03_port_logistics_orm.png",
        "vn_km03_port_logistics_emissive.png",
        "vn_km03_tanvan_urban_albedo.jpg",
        "vn_km03_tanvan_urban_normal.png",
        "vn_km03_tanvan_urban_orm.png",
        "vn_km03_tanvan_urban_emissive.png",
        "vn_km03_signs_props_albedo.jpg",
        "vn_km03_signs_props_emissive.png",
    ]
    total_disk = 0
    total_vram = 0.0
    for nm in names:
        p = os.path.join(OUT_DIR, nm)
        sz = os.path.getsize(p)
        total_disk += sz
        with Image.open(p) as im:
            w, h = im.size
        vram_mb = (w * h * 1.0 * 1.333) / (1024.0 * 1024.0)
        total_vram += vram_mb
        print(f"  [OK] {nm:36s} {w:4d}x{h:<4d} disk={sz/1024:6.1f} KB  est_vram={vram_mb:.2f} MB")
    print(f"=== KM03 PBR COMPILED: {len(names)} maps | disk={total_disk/1048576:.2f} MB | est_vram={total_vram:.2f} MB ===")
    return 0


if __name__ == "__main__":
    sys.exit(main())
