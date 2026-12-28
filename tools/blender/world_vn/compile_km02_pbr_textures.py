#!/usr/bin/env python3
"""v0.2.1 Stage 2 (Km 1.05 - Km 2.10) Photorealistic PBR Texture Compiler (ADR-0008 Rev 5).

Compiles the 2 new Nano Banana photorealistic 2x2 architectural PBR sheets + Poly Haven CC0
photogrammetry metal/concrete substrates (strictly in gitignored _staging/world_vn_pbr_src/)
into 10 VRAM-optimized Square Power-of-Two PBR maps inside assets/world_vn/textures/:
  - vn_km02_industrial_{albedo.jpg(1024), normal.png(512), orm.png(256), emissive.png(256)}
  - vn_km02_suburban_{albedo.jpg(1024), normal.png(512), orm.png(256), emissive.png(256)}
  - vn_km02_signs_props_{albedo.jpg(1024), emissive.png(256)}

Estimated additional compressed GPU VRAM (8bpp ASTC/BPTC + mipmaps): ~4.17 MB.
Zero Pillow cartoon facades: all substrates come from real photographs/photogrammetry!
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


def compile_industrial_sheet(normals_only: bool = False) -> None:
    src = load_rgb(os.path.join(SRC_DIR, "pbr_vn_km02_industrial_kit.jpg"), 1024)
    save_png(derive_clean_architectural_normal(src, 512, strength=0.80, flat_thresh=0.022), "vn_km02_industrial_normal.png")
    if normals_only:
        return
    save_jpg(src, "vn_km02_industrial_albedo.jpg", q=88)

    arr = np.asarray(src.resize((256, 256), Image.Resampling.LANCZOS), dtype=np.float32) / 255.0
    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    sat = np.max(arr, axis=-1) - np.min(arr, axis=-1)
    ao = np.clip(0.70 + 0.30 * np.sqrt(np.clip(lum, 0.0, 1.0)), 0.64, 1.0)
    rough = np.full_like(lum, 0.56)
    metal = np.full_like(lum, 0.36)

    h2 = 128
    # TL silver corrugated factory: crisp brushed metal
    rough[:h2, :h2] = np.where(lum[:h2, :h2] < 0.40, 0.55, 0.36)
    metal[:h2, :h2] = np.where(sat[:h2, :h2] < 0.15, 0.58, 0.25)
    # TR white Alu + emerald/blue petrol fascia + dark showroom glass
    tr_glass = (lum[:h2, h2:] < 0.34) & (sat[:h2, h2:] < 0.16)
    rough[:h2, h2:] = np.where(tr_glass, 0.12, 0.34)
    metal[:h2, h2:] = np.where(tr_glass, 0.06, 0.35)
    # BL crimson corrugated + weathered warehouse steel
    rough[h2:, :h2] = 0.52
    metal[h2:, :h2] = 0.42
    # BR heavy machinery orange/teal steel + rubber treads
    br_rubber = (lum[h2:, h2:] < 0.24) & (sat[h2:, h2:] < 0.12)
    rough[h2:, h2:] = np.where(br_rubber, 0.86, 0.44)
    metal[h2:, h2:] = np.where(br_rubber, 0.02, 0.48)

    orm = Image.fromarray(np.clip(np.stack([ao, rough, metal], axis=-1) * 255.0, 0, 255).astype(np.uint8), "RGB")
    save_png(orm, "vn_km02_industrial_orm.png")

    # Warm showroom & petrol canopy glass night glow strictly on TR glass panes
    emi = np.zeros((256, 256, 3), dtype=np.float32)
    emi[:h2, h2:, 0] = np.where(tr_glass, 0.78, 0.0)
    emi[:h2, h2:, 1] = np.where(tr_glass, 0.72, 0.0)
    emi[:h2, h2:, 2] = np.where(tr_glass, 0.56, 0.0)
    emi_img = Image.fromarray(np.clip(emi * 255.0, 0, 255).astype(np.uint8), "RGB").filter(ImageFilter.GaussianBlur(0.8))
    save_png(emi_img, "vn_km02_industrial_emissive.png")


def compile_suburban_sheet(normals_only: bool = False) -> None:
    src = load_rgb(os.path.join(SRC_DIR, "pbr_vn_km02_suburban_shops.jpg"), 1024)
    save_png(derive_clean_architectural_normal(src, 512, strength=0.72, flat_thresh=0.025), "vn_km02_suburban_normal.png")
    if normals_only:
        return
    save_jpg(src, "vn_km02_suburban_albedo.jpg", q=88)

    arr = np.asarray(src.resize((256, 256), Image.Resampling.LANCZOS), dtype=np.float32) / 255.0
    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    sat = np.max(arr, axis=-1) - np.min(arr, axis=-1)
    is_glass = (lum < 0.28) & (sat < 0.18)
    is_metal = (sat < 0.12) & (lum > 0.35) & (lum < 0.68)

    ao = np.clip(0.68 + 0.32 * np.sqrt(np.clip(lum, 0.0, 1.0)), 0.62, 1.0)
    rough = np.where(is_glass, 0.16, np.where(is_metal, 0.44, 0.84))
    metal = np.where(is_metal, 0.34, 0.02)
    orm = Image.fromarray(np.clip(np.stack([ao, rough, metal], axis=-1) * 255.0, 0, 255).astype(np.uint8), "RGB")
    save_png(orm, "vn_km02_suburban_orm.png")

    emi = np.zeros((256, 256, 3), dtype=np.float32)
    h2 = 128
    # Subtle warm interior light in upper-half house windows + lower-left garage/shop bay
    pane = (lum < 0.25) & (sat < 0.16)
    pane[h2:, h2:] = False  # No glow on ceremonial stone/guardrail quadrant
    emi[:, :, 0] = np.where(pane, 0.82, 0.0)
    emi[:, :, 1] = np.where(pane, 0.66, 0.0)
    emi[:, :, 2] = np.where(pane, 0.40, 0.0)
    emi_img = Image.fromarray(np.clip(emi * 255.0, 0, 255).astype(np.uint8), "RGB").filter(ImageFilter.GaussianBlur(0.8))
    save_png(emi_img, "vn_km02_suburban_emissive.png")


def _blend_substrate(base: Image.Image, color: tuple, box: tuple, strength: float = 0.84) -> None:
    x0, y0, x1, y1 = box
    crop = np.asarray(base.crop(box), dtype=np.float32)
    # Use grayscale luminance of real metal/concrete substrate to preserve realistic weathering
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
    """1024x1024 Commercial-safe Vietnamese Street-View signage atlas on real weathered metal substrate.

    Strict clean non-overlapping UV layout (V=0 bottom, V=1 top in Blender -> Y=0 top, Y=1024 bottom in PIL):
      Row 0 (Y 0..128,   V 0.875..1.000): TRAM XANG DAU HIEP PHU 2 (White/Emerald Canopy) [X 0..512] | TRAM XANG DAU BINH AN (Blue/White) [X 512..1024]
      Row 1 (Y 128..256, V 0.750..0.875): KHU TUONG NIEM CAC VUA HUNG (Den Hung Gate) [X 0..512] | GARA O TO & VA VO BINH AN [X 512..1024]
      Row 2 (Y 256..384, V 0.625..0.750): TONG KHO DAI AN (White/Amber Gate) [X 0..512] | DAI LY XE TAI DONG NAM [X 512..1024]
      Row 3 (Y 384..512, V 0.500..0.625): CUA HANG BAM ONG THUY LUC (Yellow) [X 0..512] | CO GIOI VINH HUNG / TUYEN DUONG (Red/White) [X 512..1024]
      Row 4 (Y 512..640, V 0.375..0.500): NHA MAY NUOC GIAI KHAT SAI GON (Silver/Blue/Red Emblem) [X 0..512] | COM BINH DAN - CA PHE VONG - VA VO [X 512..1024]
      Row 5 (Y 640..832, V 0.1875..0.375): LOP XE TAI VIET NAM Highway Billboard [X 0..512] | CHO THUE KHO BAI NHA XUONG [X 512..768] | DIEM DUNG XE BUYT + VA VO [X 768..1024]
      Row 6 (Y 832..1024, V 0.000..0.1875): QCVN 3-Lane Blue Overhead Board [X 0..512] | VN National Flag [X 512..768] | Yellow-Black Chevron Hazard Curb [X 768..1024]
    """
    substrate = load_ph("box_profile_metal_sheet", "diffuse", 1024)
    im = substrate.copy()
    emi = Image.new("RGB", (256, 256), (0, 0, 0))
    d = ImageDraw.Draw(im)
    de = ImageDraw.Draw(emi)

    # --- ROW 0: Petrol Stations ---
    # 0A: TRAM XANG DAU HIEP PHU 2 (White top + Emerald green lower fascia)
    _blend_substrate(im, (238, 240, 236), (0, 0, 512, 68), 0.88)
    _blend_substrate(im, (14, 118, 62), (0, 68, 512, 128), 0.86)
    d.rectangle([0, 64, 512, 69], fill=(196, 36, 34))
    _draw_centered(d, 256, 33, "TR\u1ea0M X\u0102NG D\u1ea6U HI\u1ec6P PH\u00da 2", get_font(30), (20, 48, 34))
    _draw_centered(d, 256, 98, "X\u0102NG RON 95  \u2022  D\u1ea6U DO 0,05S  \u2022  D\u1ea6U NH\u1edaT", get_font(19), (242, 246, 240))
    de.rectangle([2, 2, 126, 30], fill=(195, 225, 200))

    # 0B: TRAM XANG DAU BINH AN (Royal blue + white + orange accent)
    _blend_substrate(im, (20, 74, 162), (512, 0, 1024, 78), 0.86)
    _blend_substrate(im, (238, 242, 246), (512, 78, 1024, 128), 0.88)
    d.rectangle([512, 74, 1024, 80], fill=(232, 122, 28))
    _draw_centered(d, 768, 39, "TR\u1ea0M X\u0102NG D\u1ea6U B\u00ccNH AN", get_font(31), (246, 248, 252))
    _draw_centered(d, 768, 103, "X\u0102NG RON 95-III   |   D\u1ea6U DO   |   B\u01a0M URE", get_font(19), (22, 62, 134))
    de.rectangle([130, 2, 254, 30], fill=(175, 205, 245))

    # --- ROW 1: Den Hung Gate + Gara Binh An ---
    # 1A: KHU TUONG NIEM CAC VUA HUNG (Royal ceremonial blue + gold border)
    _blend_substrate(im, (22, 82, 158), (0, 128, 512, 256), 0.85)
    d.rectangle([8, 136, 504, 248], outline=(232, 188, 72), width=4)
    _draw_centered(d, 256, 174, "KHU T\u01af\u1edeNG NI\u1ec6M C\u00c1C VUA H\u00d9NG", get_font(25), (250, 224, 118))
    _draw_centered(d, 256, 218, "C\u00d4NG VI\u00caN L\u1ecaCH S\u1eec V\u0102N H\u00d3A D\u00c2N T\u1ed8C", get_font(18), (242, 246, 252))
    de.rectangle([4, 35, 124, 60], fill=(125, 155, 210))

    # 1B: GARA O TO & VA VO BINH AN (Bold yellow & navy service sign)
    _blend_substrate(im, (18, 56, 124), (512, 128, 1024, 256), 0.86)
    d.rectangle([520, 136, 1016, 248], outline=(246, 208, 42), width=5)
    _draw_centered(d, 768, 174, "GARA \u00d4 T\u00d4 B\u00ccNH AN", get_font(34), (252, 218, 48))
    _draw_centered(d, 768, 220, "S\u1eecA XE KH\u00c1CH - XE T\u1ea2I  \u2022  V\u00c1 V\u1ece  \u2022  B\u1ea4M \u1ed0NG", get_font(18), (244, 246, 250))
    de.rectangle([130, 34, 254, 62], fill=(220, 195, 90))

    # --- ROW 2: Tong Kho Dai An + Dai Ly Xe Tai Dong Nam ---
    # 2A: TONG KHO DAI AN (Crisp white banner + dark charcoal bold text + amber bottom bar)
    _blend_substrate(im, (236, 236, 232), (0, 256, 512, 356), 0.86)
    _blend_substrate(im, (216, 146, 28), (0, 356, 512, 384), 0.86)
    _draw_centered(d, 256, 306, "T\u1ed4NG KHO \u0110\u1ea0I AN", get_font(42), (34, 42, 52))

    # 2B: DAI LY XE TAI DONG NAM (White sloped showroom fascia + bold red badge)
    _blend_substrate(im, (240, 242, 244), (512, 256, 1024, 384), 0.88)
    d.rounded_rectangle([534, 282, 622, 356], radius=16, fill=(198, 28, 32))
    _draw_centered(d, 578, 319, "\u0110N", get_font(32), (248, 248, 248))
    _draw_centered(d, 816, 304, "\u0110\u1ea0I L\u00dd XE T\u1ea2I \u0110\u00d4NG NAM", get_font(27), (32, 38, 48))
    _draw_centered(d, 816, 344, "XE \u0110\u1ea6U K\u00c9O  \u2022  XE BEN  \u2022  B\u1ea2O D\u01af\u1ee0NG", get_font(17), (176, 32, 36))
    de.rectangle([132, 66, 252, 92], fill=(150, 155, 165))

    # --- ROW 3: Hydraulic Hose Yellow Shop + Co Gioi Vinh Hung ---
    # 3A: CUA HANG BAM ONG THUY LUC (Exact vivid yellow roadside banner from Stop 10!)
    _blend_substrate(im, (242, 224, 52), (0, 384, 512, 512), 0.88)
    d.rectangle([6, 390, 506, 506], outline=(24, 64, 134), width=4)
    _draw_centered(d, 256, 422, "C\u1eecA H\u00c0NG B\u1ea4M \u1ed0NG TH\u1ee6Y L\u1ef0C", get_font(26), (18, 52, 118))
    _draw_centered(d, 256, 464, "B\u1ea2O L\u00dd  \u2022  PH\u1ee4 T\u00d9NG C\u01a0 GI\u1edaI", get_font(22), (188, 28, 26))
    _draw_centered(d, 256, 492, "\u1ed0NG \u00c1P L\u1ef0C  \u2022  SIN PH\u1ed4T  \u2022  D\u1ea6U NH\u1edaT", get_font(15), (34, 42, 48))

    # 3B: CO GIOI VINH HUNG / TUYEN DUONG (Exact white-framed crimson yard sign from Stop 16!)
    _blend_substrate(im, (236, 236, 238), (512, 384, 1024, 512), 0.86)
    d.rectangle([520, 392, 1016, 504], outline=(186, 32, 34), width=5)
    _draw_centered(d, 768, 414, "C\u00d4NG TY TNHH C\u01a0 GI\u1edaI", get_font(19), (26, 48, 96))
    _draw_centered(d, 768, 454, "V\u0128NH H\u01afNG", get_font(42), (196, 28, 30))
    _draw_centered(d, 768, 488, "XE \u0110\u00c0O  \u2022  XE LU  \u2022  XE C\u1ea8U  \u2022  M\u00c1Y C\u00d4NG TR\u00ccNH", get_font(15), (38, 44, 52))

    # --- ROW 4: Modern Beverage Plant Emblem + Roadside Com Binh Dan / Ca Phe ---
    # 4A: NHA MAY NUOC GIAI KHAT SAI GON (Silver/Blue/Diagonal Red Stripe + Golden Sun Emblem)
    _blend_substrate(im, (206, 212, 218), (0, 512, 512, 640), 0.84)
    _blend_substrate(im, (22, 84, 176), (0, 512, 86, 640), 0.86)
    _blend_substrate(im, (22, 84, 176), (426, 512, 512, 640), 0.86)
    d.polygon([(78, 640), (104, 640), (144, 512), (118, 512)], fill=(208, 32, 34))
    d.ellipse([224, 522, 288, 586], fill=(242, 198, 42), outline=(196, 32, 34), width=4)
    _draw_centered(d, 256, 554, "SG", get_font(26), (188, 26, 28))
    _draw_centered(d, 256, 612, "NH\u00c0 M\u00c1Y NGK S\u00c0I G\u00d2N", get_font(23), (20, 62, 138))

    # 4B: COM BINH DAN - CA PHE VONG - VA VO (Classic red/yellow roadside eatery)
    _blend_substrate(im, (192, 34, 30), (512, 512, 1024, 640), 0.86)
    d.rectangle([520, 520, 1016, 632], outline=(248, 224, 72), width=4)
    _draw_centered(d, 768, 556, "C\u01a0M B\u00ccNH D\u00c2N \u2022 C\u00c0 PH\u00ca V\u00d5NG", get_font(26), (252, 234, 84))
    _draw_centered(d, 768, 602, "V\u00c1 V\u1ece  \u2022  R\u1eecA XE  \u2022  NGH\u1ec8 CH\u00c2N T\u00c0I X\u1ebe", get_font(19), (248, 248, 244))
    de.rectangle([130, 130, 252, 158], fill=(190, 120, 55))

    # --- ROW 5: Huge Highway Billboard + Warehouse Rental + Bus Stop ---
    # 5A: LOP XE TAI VIET NAM Highway Billboard (Deep sky-blue highway theme + stylized tire graphic)
    _blend_substrate(im, (20, 64, 128), (0, 640, 512, 832), 0.86)
    _blend_substrate(im, (218, 42, 34), (0, 774, 512, 832), 0.88)
    d.ellipse([362, 654, 492, 784], fill=(38, 42, 46), outline=(188, 196, 206), width=8)
    d.ellipse([392, 684, 462, 754], fill=(158, 166, 174), outline=(56, 60, 66), width=4)
    _draw_centered(d, 186, 690, "L\u1ed0P XE T\u1ea2I", get_font(42), (248, 250, 252))
    _draw_centered(d, 186, 742, "CAO C\u1ea4P VI\u1ec6T NAM", get_font(26), (250, 214, 54))
    _draw_centered(d, 256, 804, "B\u1ec0N B\u1ec8 M\u1eccI CUNG \u0110\u01af\u1edcNG  \u2022  B\u1ea2O H\u00c0NH CH\u00cdNH H\u00c3NG", get_font(18), (250, 250, 250))
    de.rectangle([4, 164, 124, 204], fill=(140, 170, 215))

    # 5B: CHO THUE KHO BAI NHA XUONG (Stop 13 white industrial rental sign)
    _blend_substrate(im, (234, 236, 234), (512, 640, 768, 832), 0.86)
    d.rectangle([520, 648, 760, 824], outline=(28, 76, 148), width=4)
    _draw_centered(d, 640, 692, "CHO THU\u00ca", get_font(30), (192, 32, 34))
    _draw_centered(d, 640, 738, "KHO B\u00c3I", get_font(36), (22, 64, 134))
    _draw_centered(d, 640, 788, "NH\u00c0 X\u01af\u1edeNG", get_font(28), (22, 64, 134))

    # 5C: DIEM DUNG XE BUYT (Top half) + VA VO yellow sign (Bottom half)
    _blend_substrate(im, (20, 96, 182), (768, 640, 1024, 736), 0.88)
    d.rectangle([776, 648, 1016, 728], outline=(245, 248, 252), width=3)
    _draw_centered(d, 896, 678, "\u0110I\u1ec2M D\u1eeaNG", get_font(24), (248, 250, 252))
    _draw_centered(d, 896, 708, "XE BU\u00ddT", get_font(24), (252, 224, 62))
    _blend_substrate(im, (244, 214, 38), (768, 736, 1024, 832), 0.88)
    d.rectangle([776, 744, 1016, 824], outline=(188, 28, 28), width=4)
    _draw_centered(d, 896, 784, "V\u00c1 V\u1ece 24/24", get_font(30), (188, 26, 26))

    # --- ROW 6: QCVN 3-Lane Overhead Blue Board + VN Flag + Yellow-Black Chevron Curb ---
    # 6A: QCVN 3-Lane Blue Overhead Board (exact Stop 10 sign: Car / Car / Motorbike + 80/60)
    _blend_substrate(im, (18, 92, 178), (0, 832, 512, 1024), 0.90)
    d.rectangle([10, 842, 502, 1014], outline=(246, 248, 252), width=6)
    d.line([(174, 848), (174, 1008)], fill=(246, 248, 252), width=4)
    d.line([(338, 848), (338, 1008)], fill=(246, 248, 252), width=4)
    for lx, lbl, spd in [(92, "\u00d4 T\u00d4", "80"), (256, "XE KH\u00c1CH", "60"), (420, "XE M\u00c1Y", "50")]:
        d.ellipse([lx - 38, 856, lx + 38, 932], fill=(248, 248, 248), outline=(212, 32, 32), width=9)
        _draw_centered(d, lx, 894, spd, get_font(32), (24, 28, 34))
        _draw_centered(d, lx, 962, lbl, get_font(20), (246, 248, 252))
        d.polygon([(lx, 998), (lx - 12, 982), (lx + 12, 982)], fill=(246, 248, 252))
    de.rectangle([4, 210, 124, 252], fill=(90, 130, 185))

    # 6B: Vietnamese National Flag (Red + 5-pointed Golden Star)
    _blend_substrate(im, (214, 34, 34), (512, 832, 768, 1024), 0.90)
    cx, cy = 640, 928
    pts = []
    for k in range(10):
        ang = -np.pi / 2.0 + k * np.pi / 5.0
        rad = 52.0 if (k % 2 == 0) else 20.5
        pts.append((cx + rad * np.cos(ang), cy + rad * np.sin(ang)))
    d.polygon(pts, fill=(252, 224, 42))

    # 6C: Yellow-Black Diagonal Chevron Hazard Curb (clipped strictly to 256x192 sub-tile!)
    chev = Image.new("RGB", (256, 192), (242, 198, 26))
    dc = ImageDraw.Draw(chev)
    for sx in range(-64, 320, 48):
        dc.polygon([(sx, 192), (sx + 24, 192), (sx + 68, 0), (sx + 44, 0)], fill=(30, 32, 36))
    im.paste(chev, (768, 832))

    save_jpg(im, "vn_km02_signs_props_albedo.jpg", q=90)
    save_png(emi.filter(ImageFilter.GaussianBlur(0.5)), "vn_km02_signs_props_emissive.png")


def main() -> int:
    normals_only = "--normals-only" in sys.argv
    compile_industrial_sheet(normals_only=normals_only)
    compile_suburban_sheet(normals_only=normals_only)
    if not normals_only:
        compile_signs_props_sheet()

    names = [
        "vn_km02_industrial_albedo.jpg",
        "vn_km02_industrial_normal.png",
        "vn_km02_industrial_orm.png",
        "vn_km02_industrial_emissive.png",
        "vn_km02_suburban_albedo.jpg",
        "vn_km02_suburban_normal.png",
        "vn_km02_suburban_orm.png",
        "vn_km02_suburban_emissive.png",
        "vn_km02_signs_props_albedo.jpg",
        "vn_km02_signs_props_emissive.png",
    ]
    total_disk = 0
    total_vram = 0.0
    for nm in names:
        p = os.path.join(OUT_DIR, nm)
        sz = os.path.getsize(p)
        total_disk += sz
        with Image.open(p) as im:
            w, h = im.size
        vram_mb = (w * h * 1.0 * 1.333) / (1024.0 * 1024.0)  # 8bpp BPTC/ASTC + mipmaps
        total_vram += vram_mb
        print(f"  [OK] {nm:34s} {w:4d}x{h:<4d} disk={sz/1024:6.1f} KB  est_vram={vram_mb:.2f} MB")
    print(f"=== KM02 PBR COMPILED: {len(names)} maps | disk={total_disk/1048576:.2f} MB | est_vram={total_vram:.2f} MB ===")
    return 0


if __name__ == "__main__":
    sys.exit(main())
