#!/usr/bin/env python3
"""v0.2.1 Stage 5 (Km 4.20 - Km 5.20: East Bank Bien Hoa -> Cau Vuot & Vong Xoay
Nga Tu Vung Tau -> QL.1A / KCN Bien Hoa + LIVE FuelPad + LIVE RestBay)
Brand-Free & Political-Free PBR Texture Compiler (ADR-0008 Rev 5.2).

Compiles 1 Nano Banana 2x2 architectural/flyover/KCN PBR sheet + Poly Haven CC0 metal
substrate into 6 VRAM-lean Square Power-of-Two PBR maps inside assets/world_vn/textures/
(~3.25 MB VRAM total -> keeps cumulative 54-texture world kit <= 27.5 MB <= 28.0 MB):
  - vn_km05_vungtau_bienhoa_{albedo.jpg(1024), normal.png(512), orm.png(256), emissive.png(256)}
  - vn_km05_signs_props_{albedo.jpg(1024), emissive.png(256)}

STRICT NEUTRALITY COMPLIANCE (ADR-0008 Rev 5.1/5.2):
  - ZERO political flags, party symbols, government/military banners or slogans.
  - ZERO real-world copyrighted brands or real mall/cinema/petrol/auto/factory names.
  - 100% natural original Vietnamese everyday business & neutral QCVN signage.
"""

import os
import numpy as np
from PIL import Image, ImageDraw, ImageFont

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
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


def derive_normal_from_albedo(im_rgb: Image.Image, dim: int, strength: float = 2.6) -> Image.Image:
    g = np.asarray(im_rgb.resize((dim, dim), Image.Resampling.LANCZOS).convert("L"), dtype=np.float32) / 255.0
    gx = np.zeros_like(g)
    gy = np.zeros_like(g)
    gx[:, 1:-1] = (g[:, 2:] - g[:, :-2]) * 0.5
    gy[1:-1, :] = (g[2:, :] - g[:-2, :]) * 0.5
    nx = -gx * strength
    ny = gy * strength
    nz = np.ones_like(g)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    rgb = np.stack([nx * inv * 0.5 + 0.5, ny * inv * 0.5 + 0.5, nz * inv * 0.5 + 0.5], axis=-1)
    return Image.fromarray(np.clip(rgb * 255.0, 0, 255).astype(np.uint8), mode="RGB")


def _blend_substrate(base: Image.Image, color: tuple, box: tuple, strength: float = 0.88) -> None:
    x0, y0, x1, y1 = box
    crop = np.asarray(base.crop(box), dtype=np.float32)
    lum = (0.299 * crop[:, :, 0] + 0.587 * crop[:, :, 1] + 0.114 * crop[:, :, 2]) / 255.0
    grain = np.clip(0.86 + (lum - 0.5) * (1.0 - strength) * 1.7, 0.74, 1.05)
    out = np.zeros_like(crop)
    for c in range(3):
        out[:, :, c] = np.clip(color[c] * grain, 0, 255)
    base.paste(Image.fromarray(out.astype(np.uint8), "RGB"), (x0, y0))


def _draw_centered(draw: ImageDraw.ImageDraw, cx: int, cy: int, text: str, font, fill: tuple) -> None:
    bb = draw.textbbox((0, 0), text, font=font)
    tw = bb[2] - bb[0]
    th = bb[3] - bb[1]
    draw.text((cx - tw // 2, cy - th // 2 - bb[1]), text, font=font, fill=fill)


def compile_vungtau_bienhoa_sheet() -> None:
    src = load_rgb(os.path.join(SRC_DIR, "pbr_vn_km05_vungtau_bienhoa.jpg"), 1024)
    save_jpg(src, "vn_km05_vungtau_bienhoa_albedo.jpg", q=88)
    save_png(derive_normal_from_albedo(src, 512, strength=2.6), "vn_km05_vungtau_bienhoa_normal.png")

    arr = np.asarray(src.resize((256, 256), Image.Resampling.LANCZOS), dtype=np.float32) / 255.0
    lum = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
    ao = np.clip(0.68 + 0.32 * np.sqrt(np.clip(lum, 0.0, 1.0)), 0.62, 1.0)
    rough = np.full_like(lum, 0.80)
    metal = np.full_like(lum, 0.06)

    h2 = 128
    # TL (0..128, 0..128): Blue-teal architectural curtain-wall glass (glossy glass, low rough, mild metallic reflection)
    rough[:h2, :h2] = 0.22
    metal[:h2, :h2] = 0.35
    # TR (0..128, 128..256): White/silver ribbed ACP aluminum composite cladding (satin painted aluminum)
    rough[:h2, h2:] = 0.42
    metal[:h2, h2:] = 0.38
    # BL (128..256, 0..128): Prestressed flyover concrete (matte rough concrete)
    rough[h2:, :h2] = 0.88
    metal[h2:, :h2] = 0.02
    # BR (128..256, 128..256): 3 strips (Y 128..171 corrugated steel | 171..213 solar cells | 213..256 cream stucco)
    rough[h2:171, h2:] = 0.46
    metal[h2:171, h2:] = 0.58
    rough[171:213, h2:] = 0.24
    metal[171:213, h2:] = 0.42
    rough[213:, h2:] = 0.88
    metal[213:, h2:] = 0.02

    orm = Image.fromarray(np.clip(np.stack([ao, rough, metal], axis=-1) * 255.0, 0, 255).astype(np.uint8), "RGB")
    save_png(orm, "vn_km05_vungtau_bienhoa_orm.png")

    # Selective warm-amber/cool-white office glow strictly inside TL curtain-wall glass panes at night!
    emi = Image.new("RGB", (256, 256), (0, 0, 0))
    de = ImageDraw.Draw(emi)
    for row_y0, row_y1, cols in (
        (12, 34, [(10, 44, (135, 165, 185)), (68, 110, (175, 150, 95))]),
        (54, 78, [(10, 56, (165, 145, 98)), (70, 114, (110, 145, 175))]),
        (96, 118, [(14, 54, (145, 165, 185)), (76, 112, (168, 138, 86))]),
    ):
        for x0, x1, col in cols:
            de.rectangle([x0, row_y0, x1, row_y1], fill=col)
    save_png(emi, "vn_km05_vungtau_bienhoa_emissive.png")


def compile_signs_props_sheet() -> None:
    """1024x1024 100% Brand-Free & Political-Free Stage 5 Nga Tu Vung Tau & Bien Hoa Signage Atlas.

    Exact UV layout (V=1 top at Y=0, V=0 bottom at Y=1024):
      Row 0 (Y   0..144, V 0.8594..1.0000): TRAM XANG DAU DONG NAI DONG [X 0..512] | TRAM DUNG NGHI XE KHACH BIEN HOA [X 512..1024]
      Row 1 (Y 144..288, V 0.7188..0.8594): TRUNG TAM THUONG MAI DONG NAI [X 0..512] | SIEU THI & AM THUC DONG NAI [X 512..1024]
      Row 2 (Y 288..432, V 0.5781..0.7188): KHU CONG NGHIEP BIEN HOA [X 0..512] | SHOWROOM CO KHI BIEN HOA [X 512..1024]
      Row 3 (Y 432..608, V 0.4063..0.5781): QCVN CAU VUOT NGA TU VUNG TAU [X 0..576] | QCVN QL.1A DA LAT / QL.51 VUNG TAU [X 576..1024]
      Row 4 (Y 608..800, V 0.2188..0.4063): QCVN QL.1A DAU GIAY / DA LAT Blue Board [X 0..512] | TRAM XANG BAC VUNG TAU Green-Red Fascia [X 512..1024]
      Row 5 (Y 800..1024,V 0.0000..0.2188): Blue Pedestrian Crossing Sign [X 0..256] | Orange-White Barrier Stripes [X 256..640] | Red-White Diagonal Jersey [X 640..1024]
    """
    substrate = load_ph("box_profile_metal_sheet", "diffuse", 1024)
    im = substrate.copy()
    emi = Image.new("RGB", (256, 256), (0, 0, 0))
    d = ImageDraw.Draw(im)
    de = ImageDraw.Draw(emi)

    # --- ROW 0: LIVE East-Bank Fuel Station (Orange-White) & LIVE Bien Hoa Coach Rest Stop (Teal-Gold) ---
    _blend_substrate(im, (226, 98, 22), (0, 0, 512, 144), 0.90)
    d.rectangle([0, 108, 512, 144], fill=(246, 248, 250))
    d.rectangle([8, 8, 504, 136], outline=(250, 248, 242), width=4)
    _draw_centered(d, 256, 44, "TR\u1ea0M X\u0102NG D\u1ea6U \u0110\u1ed2NG NAI \u0110\u00d4NG", get_font(27), (255, 255, 255))
    _draw_centered(d, 256, 86, "D\u1ea6U DIESEL 0.001S  \u2022  X\u0102NG RON95  \u2022  PH\u1ee4C V\u1ee4 24/7", get_font(16), (255, 242, 198))
    _draw_centered(d, 256, 124, "L\u00c0N XE KH\u00c1CH & XE T\u1ea2I  \u2022  CH\u1ea4T L\u01af\u1ee2NG CHU\u1ea8N", get_font(15), (196, 68, 16))
    de.rectangle([4, 4, 124, 34], fill=(220, 148, 72))

    _blend_substrate(im, (18, 92, 114), (512, 0, 1024, 144), 0.90)
    d.rectangle([520, 8, 1016, 136], outline=(244, 212, 92), width=4)
    _draw_centered(d, 768, 48, "TR\u1ea0M D\u1eeaNG NGH\u1ec8 XE KH\u00c1CH BI\u00caN H\u00d2A", get_font(24), (252, 232, 110))
    _draw_centered(d, 768, 102, "B\u00c3I \u0110\u1ed6 XE  \u2022  C\u01a0M PH\u1ea6N  \u2022  NGH\u1ec8 NG\u01a0I T\u00c0I X\u1ebe (+6H)", get_font(17), (244, 250, 252))
    de.rectangle([130, 4, 252, 34], fill=(115, 185, 198))

    # --- ROW 1: Bien Hoa Wave Glass Tower & Commercial Plaza Wing ---
    _blend_substrate(im, (18, 66, 128), (0, 144, 512, 288), 0.90)
    d.rectangle([8, 152, 504, 280], outline=(168, 224, 252), width=4)
    _draw_centered(d, 256, 194, "TRUNG T\u00c2M TH\u01af\u01a0NG M\u1ea0I \u0110\u1ed2NG NAI", get_font(25), (250, 252, 255))
    _draw_centered(d, 256, 246, "V\u0102N PH\u00d2NG \u2022 MUA S\u1eaeM \u2022 \u1ea8M TH\u1ef0C \u2022 NG\u00c3 T\u01af V\u0168NG T\u00c0U", get_font(14), (242, 224, 118))
    de.rectangle([4, 38, 124, 70], fill=(135, 195, 245))

    _blend_substrate(im, (238, 242, 245), (512, 144, 1024, 288), 0.92)
    d.rectangle([512, 244, 1024, 288], fill=(48, 156, 86))
    d.rectangle([512, 234, 1024, 246], fill=(242, 204, 42))
    _draw_centered(d, 768, 188, "SI\u00caU TH\u1eca & KHU VUI CH\u01a0I \u0110\u1ed2NG NAI", get_font(25), (24, 82, 142))
    _draw_centered(d, 768, 266, "M\u1ede C\u1eecA 08:00 - 22:00  \u2022  B\u00c3I XE R\u1ed8NG R\u00c3I", get_font(16), (252, 254, 252))
    de.rectangle([130, 38, 252, 70], fill=(155, 205, 165))

    # --- ROW 2: KCN Bien Hoa Gateway & White-Blue Industrial Showroom ---
    _blend_substrate(im, (242, 245, 248), (0, 288, 512, 432), 0.92)
    d.rectangle([8, 296, 504, 424], outline=(24, 78, 146), width=5)
    _draw_centered(d, 256, 338, "KHU C\u00d4NG NGHI\u1ec6P BI\u00caN H\u00d2A", get_font(28), (20, 72, 138))
    _draw_centered(d, 256, 390, "C\u1eecA NG\u00d5 QU\u1ed0C L\u1ed8 1A  \u2022  KHU S\u1ea2N XU\u1ea4T & LOGISTICS", get_font(17), (52, 68, 86))
    de.rectangle([4, 74, 124, 104], fill=(150, 185, 225))

    _blend_substrate(im, (26, 88, 164), (512, 288, 1024, 432), 0.90)
    d.rectangle([520, 296, 1016, 424], outline=(240, 244, 248), width=4)
    _draw_centered(d, 768, 338, "SHOWROOM C\u01a0 KH\u00cd BI\u00caN H\u00d2A", get_font(27), (252, 254, 255))
    _draw_centered(d, 768, 390, "XE T\u1ea2I  \u2022  XE KH\u00c1CH  \u2022  B\u1ea2O H\u00c0NH & PH\u1ee4 T\u00d9NG", get_font(17), (242, 226, 122))
    de.rectangle([130, 74, 252, 104], fill=(120, 175, 232))

    # --- ROW 3: QCVN 41:2019 Nga Tu Vung Tau Overhead Portal Gantry (Left Green Flyover + Right Blue Directions) ---
    _blend_substrate(im, (18, 118, 64), (0, 432, 576, 608), 0.90)
    d.rectangle([10, 442, 566, 598], outline=(248, 250, 248), width=5)
    d.rectangle([26, 456, 132, 502], fill=(244, 206, 42), outline=(26, 30, 32), width=3)
    _draw_centered(d, 79, 479, "QL.1A", get_font(25), (22, 24, 26))
    _draw_centered(d, 344, 480, "C\u1ea6U V\u01af\u1ee2T NG\u00c3 T\u01af V\u0168NG T\u00c0U", get_font(23), (255, 255, 255))
    d.line([26, 520, 550, 520], fill=(238, 244, 240), width=3)
    _draw_centered(d, 288, 558, "L\u00c0N XE \u00d4 T\u00d4  \u2022  T\u1ed0C \u0110\u1ed8 T\u1ed0I \u0110A 60 KM/H  \u2022  \u0110I TH\u1eb2NG", get_font(18), (248, 246, 176))
    de.rectangle([4, 110, 142, 150], fill=(92, 165, 118))

    _blend_substrate(im, (18, 86, 164), (576, 432, 1024, 608), 0.90)
    d.rectangle([586, 442, 1014, 598], outline=(248, 250, 252), width=5)
    # Crisp geometric QCVN up-arrow + directional text
    d.polygon([(622, 460), (608, 480), (617, 480), (617, 498), (627, 498), (627, 480), (636, 480)], fill=(255, 255, 255))
    _draw_centered(d, 818, 478, "D\u1ea6U GI\u00c2Y - \u0110\u00c0 L\u1ea0T", get_font(23), (255, 255, 255))
    d.line([600, 514, 1000, 514], fill=(236, 242, 248), width=3)
    _draw_centered(d, 800, 542, "TR\u00c1I: TP. BI\u00caN H\u00d2A (L\u00ca V\u0102N DUY\u1ec6T)", get_font(16), (244, 248, 252))
    _draw_centered(d, 800, 576, "PH\u1ea2I: QL.51 - LONG TH\u00c0NH - V\u0168NG T\u00c0U", get_font(16), (250, 232, 126))
    de.rectangle([146, 110, 252, 150], fill=(95, 152, 220))

    # --- ROW 4: Secondary Blue QCVN QL.1A Sign [0..512] + Green-Red NW Fuel Fascia [512..1024] ---
    _blend_substrate(im, (18, 86, 164), (0, 608, 512, 800), 0.90)
    d.rectangle([10, 618, 502, 790], outline=(248, 250, 252), width=5)
    d.rectangle([28, 636, 134, 682], fill=(244, 206, 42), outline=(24, 26, 28), width=3)
    _draw_centered(d, 81, 659, "QL.1A", get_font(25), (20, 22, 24))
    _draw_centered(d, 326, 659, "H\u01af\u1edaNG D\u1ea6U GI\u00c2Y - \u0110\u00c0 L\u1ea0T", get_font(23), (255, 255, 255))
    d.line([28, 704, 484, 704], fill=(236, 242, 248), width=3)
    _draw_centered(d, 256, 748, "KCN BI\u00caN H\u00d2A  \u2022  TR\u1ea0M D\u1eeaNG NGH\u1ec8 200M", get_font(20), (250, 234, 136))
    de.rectangle([4, 154, 126, 198], fill=(85, 145, 215))

    _blend_substrate(im, (22, 124, 68), (512, 608, 1024, 800), 0.90)
    d.rectangle([512, 756, 1024, 800], fill=(198, 42, 34))
    d.rectangle([520, 616, 1016, 792], outline=(248, 248, 246), width=4)
    _draw_centered(d, 768, 668, "TR\u1ea0M X\u0102NG B\u1eaeC V\u0168NG T\u00c0U", get_font(29), (255, 255, 255))
    _draw_centered(d, 768, 720, "X\u0102NG D\u1ea6U \u0110\u1ea0T CHU\u1ea8N  \u2022  M\u1ede C\u1eecA 24H", get_font(18), (248, 234, 126))
    de.rectangle([130, 154, 252, 198], fill=(118, 185, 130))

    # --- ROW 5: QCVN Blue Pedestrian Crossing Sign [0..256] | Orange-White Barriers [256..640] | Red-White Diagonal Jersey [640..1024] ---
    _blend_substrate(im, (22, 92, 178), (0, 800, 256, 1024), 0.92)
    d.rectangle([10, 810, 246, 1014], outline=(248, 250, 252), width=5)
    # White triangle + simple crisp pedestrian crossing icon (pure geometric QCVN I.423a!)
    d.polygon([(128, 830), (32, 992), (224, 992)], fill=(248, 250, 252))
    # Zebra bars
    for bx in (70, 96, 122, 148, 174):
        d.rectangle([bx, 964, bx + 14, 984], fill=(24, 30, 38))
    # Stylized walking silhouette
    d.ellipse([120, 876, 138, 894], fill=(24, 30, 38))
    d.polygon([(122, 896), (138, 896), (144, 932), (118, 932)], fill=(24, 30, 38))
    d.line([124, 930, 110, 960], fill=(24, 30, 38), width=8)
    d.line([136, 930, 152, 960], fill=(24, 30, 38), width=8)
    d.line([124, 904, 106, 924], fill=(24, 30, 38), width=6)
    d.line([136, 904, 154, 920], fill=(24, 30, 38), width=6)

    # Orange-and-white water-filled barriers [256..640, 800..1024]
    _blend_substrate(im, (238, 240, 242), (256, 800, 640, 1024), 0.92)
    for bi in range(4):
        x0 = 256 + bi * 96
        col = (232, 92, 24) if (bi % 2 == 0) else (244, 246, 248)
        d.rectangle([x0, 800, x0 + 96, 1024], fill=col)
    # Reflective white/red center band
    d.rectangle([256, 886, 640, 936], fill=(250, 250, 250))
    for bi in range(8):
        x0 = 256 + bi * 48
        if bi % 2 == 0:
            d.polygon([(x0, 936), (x0 + 24, 886), (x0 + 48, 886), (x0 + 24, 936)], fill=(214, 38, 32))

    # Red-and-white diagonal concrete Jersey stripes [640..1024, 800..1024] — isolated sub-image (ZERO bleed!)
    _blend_substrate(im, (236, 238, 240), (640, 800, 1024, 1024), 0.86)
    jersey_sub = im.crop((640, 800, 1024, 1024))
    dj = ImageDraw.Draw(jersey_sub)
    for k in range(-4, 10):
        sx = k * 64
        dj.polygon([(sx, 224), (sx + 32, 224), (sx + 96, 0), (sx + 64, 0)], fill=(196, 36, 32))
    im.paste(jersey_sub, (640, 800))

    save_jpg(im, "vn_km05_signs_props_albedo.jpg", q=90)
    save_png(emi, "vn_km05_signs_props_emissive.png")


def main() -> None:
    compile_vungtau_bienhoa_sheet()
    compile_signs_props_sheet()
    names = [
        "vn_km05_vungtau_bienhoa_albedo.jpg",
        "vn_km05_vungtau_bienhoa_normal.png",
        "vn_km05_vungtau_bienhoa_orm.png",
        "vn_km05_vungtau_bienhoa_emissive.png",
        "vn_km05_signs_props_albedo.jpg",
        "vn_km05_signs_props_emissive.png",
    ]
    tot_kb = 0.0
    for n in names:
        p = os.path.join(OUT_DIR, n)
        sz = os.path.getsize(p) / 1024.0
        tot_kb += sz
        im = Image.open(p)
        print(f"  [OK] {n:<38} {im.size[0]:4d}x{im.size[1]:<4d} {sz:6.1f} KB")
    print(f"[DONE] Compiled 6 Stage 5 PoT PBR maps ({tot_kb / 1024.0:.2f} MB disk, ~3.25 MB est VRAM)")


if __name__ == "__main__":
    main()
