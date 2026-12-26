#!/usr/bin/env python3
"""v0.2.1 Stage 4 (Km 3.20 - Km 4.20: West Approach -> Cau Song Dong Nai 453m -> East Bank Bien Hoa)
Brand-Free & Political-Free PBR Texture Compiler (ADR-0008 Rev 5.2).

Compiles 1 Nano Banana 2x2 bridge/river/port PBR sheet + Poly Haven CC0 metal substrate into
6 VRAM-lean Square Power-of-Two PBR maps inside assets/world_vn/textures/ (~3.25 MB VRAM total):
  - vn_km04_bridge_river_{albedo.jpg(1024), normal.png(512), orm.png(256), emissive.png(256)}
  - vn_km04_signs_props_{albedo.jpg(1024), emissive.png(256)}

STRICT NEUTRALITY COMPLIANCE (ADR-0008 Rev 5.1/5.2):
  - ZERO political flags, party symbols, government/military banners or slogans.
  - ZERO real-world copyrighted brands or real storefront names.
  - 100% natural original Vietnamese everyday business & neutral QCVN geographic bridge signage.
"""

import os
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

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


def derive_normal_from_albedo(im_rgb: Image.Image, dim: int, strength: float = 2.7) -> Image.Image:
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


def compile_bridge_river_sheet() -> None:
    src = load_rgb(os.path.join(SRC_DIR, "pbr_vn_km04_bridge_river.jpg"), 1024)
    save_jpg(src, "vn_km04_bridge_river_albedo.jpg", q=88)
    save_png(derive_normal_from_albedo(src, 512, strength=2.9), "vn_km04_bridge_river_normal.png")

    arr = np.asarray(src.resize((256, 256), Image.Resampling.LANCZOS), dtype=np.float32) / 255.0
    lum = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
    ao = np.clip(0.66 + 0.34 * np.sqrt(np.clip(lum, 0.0, 1.0)), 0.60, 1.0)
    rough = np.full_like(lum, 0.84)
    metal = np.full_like(lum, 0.04)

    h2 = 128
    # TL precast bridge concrete: matte rough concrete
    rough[:h2, :h2] = 0.86
    metal[:h2, :h2] = 0.02
    # TR circular fan-arch concrete sidewalk tiles: dusty concrete
    rough[:h2, h2:] = 0.88
    metal[:h2, h2:] = 0.02
    # BL upper half: turquoise corrugated painted metal; lower half: ochre stucco
    rough[h2:192, :h2] = 0.50
    metal[h2:192, :h2] = 0.42
    rough[192:, :h2] = 0.88
    metal[192:, :h2] = 0.02
    # BR upper half: riveted barge hull steel; lower half: safety-orange crane steel
    rough[h2:192, h2:] = 0.60
    metal[h2:192, h2:] = 0.62
    rough[192:, h2:] = 0.48
    metal[192:, h2:] = 0.54

    orm = Image.fromarray(np.clip(np.stack([ao, rough, metal], axis=-1) * 255.0, 0, 255).astype(np.uint8), "RGB")
    save_png(orm, "vn_km04_bridge_river_orm.png")
    # Zero emissive on raw bridge concrete/metal (pure dark 256x256)
    save_png(Image.new("RGB", (256, 256), (0, 0, 0)), "vn_km04_bridge_river_emissive.png")


def compile_signs_props_sheet() -> None:
    """1024x1024 100% Brand-Free & Political-Free Stage 4 Vietnamese Bridge & Riverfront Signage Atlas.

    Exact UV layout (V=1 top at Y=0, V=0 bottom at Y=1024):
      Row 0 (Y 0..144,   V 0.8594..1.0000): DAU NHOT & PHU TUNG DAI PHAT [X 0..512] | VA VO O TO BEN SONG [X 512..1024]
      Row 1 (Y 144..288, V 0.7188..0.8594): QUAN COM TRUA TAI XE [X 0..512] | CA PHE SAN VUON DONG NAI [X 512..1024]
      Row 2 (Y 288..432, V 0.5781..0.7188): CANG CONTAINER BO TAY [X 0..512] | CANG HANG HOA BO DONG [X 512..1024]
      Row 3 (Y 432..608, V 0.4063..0.5781): QCVN CAU DONG NAI 453m [X 0..576] | QCVN TP. BIEN HOA / NGA TU VUNG TAU [X 576..1024]
      Row 4 (Y 608..832, V 0.1875..0.4063): East-Bank Twin Billboard Left (CHAO MUNG DEN BIEN HOA) [X 0..512] | Right (LAI XE AN TOAN) [X 512..1024]
      Row 5 (Y 832..1024,V 0.0000..0.1875): Red-White Bridge Curb [X 0..512] | River Buoy Stripes [X 512..768] | Steel Expansion Joint [X 768..1024]
    """
    substrate = load_ph("box_profile_metal_sheet", "diffuse", 1024)
    im = substrate.copy()
    emi = Image.new("RGB", (256, 256), (0, 0, 0))
    d = ImageDraw.Draw(im)
    de = ImageDraw.Draw(emi)

    # --- ROW 0: West-Bank Lube/Parts Shop & Tire Shop ---
    _blend_substrate(im, (22, 118, 62), (0, 0, 512, 144), 0.88)
    d.rectangle([8, 8, 504, 136], outline=(246, 248, 246), width=4)
    _draw_centered(d, 256, 48, "D\u1ea6U NH\u1edaT \u0110\u1ea0I PH\u00c1T", get_font(34), (252, 232, 74))
    _draw_centered(d, 256, 102, "PH\u1ee4 T\u00d9NG XE T\u1ea2I  \u2022  THAY NH\u1edaT  \u2022  B\u1ea2O D\u01af\u1ee0NG", get_font(18), (248, 250, 248))
    de.rectangle([4, 4, 124, 34], fill=(120, 175, 135))

    _blend_substrate(im, (242, 204, 38), (512, 0, 1024, 144), 0.88)
    d.rectangle([520, 8, 1016, 136], outline=(182, 34, 28), width=5)
    _draw_centered(d, 768, 48, "V\u00c1 V\u1ece \u00d4 T\u00d4 B\u1ebeN S\u00d4NG", get_font(32), (176, 28, 24))
    _draw_centered(d, 768, 102, "C\u00c2N M\u00c2M  \u2022  L\u00c0M L\u1ed0P XE KH\u00c1CH  \u2022  PH\u1ee4C V\u1ee4 24H", get_font(18), (24, 38, 58))

    # --- ROW 1: Roadside Driver Eatery & Green Garden Cafe ---
    _blend_substrate(im, (188, 44, 34), (0, 144, 512, 288), 0.88)
    d.rectangle([8, 152, 504, 280], outline=(250, 224, 86), width=4)
    _draw_centered(d, 256, 194, "QU\u00c1N C\u01a0M TR\u01afA T\u00c0I X\u1ebe", get_font(31), (252, 236, 94))
    _draw_centered(d, 256, 246, "C\u01a0M PH\u1ea6N  \u2022  PH\u1ede B\u00d2  \u2022  N\u01af\u1edaC GI\u1ea2I KH\u00c1T", get_font(18), (248, 248, 244))
    de.rectangle([4, 38, 124, 70], fill=(195, 130, 62))

    _blend_substrate(im, (24, 114, 92), (512, 144, 1024, 288), 0.88)
    d.rectangle([520, 152, 1016, 280], outline=(238, 244, 236), width=4)
    _draw_centered(d, 768, 194, "C\u00c0 PH\u00ca S\u00c2N V\u01af\u1edcN", get_font(32), (248, 246, 236))
    _draw_centered(d, 768, 246, "TR\u00c0 \u0110\u00c1  \u2022  V\u00d5NG NGH\u1ec8 CH\u00c2N  \u2022  VEN S\u00d4NG", get_font(18), (244, 224, 112))
    de.rectangle([130, 38, 252, 70], fill=(105, 175, 145))

    # --- ROW 2: West-Bank & East-Bank Container Ports ---
    _blend_substrate(im, (24, 66, 124), (0, 288, 512, 432), 0.88)
    _blend_substrate(im, (226, 124, 32), (0, 396, 512, 432), 0.88)
    _draw_centered(d, 256, 330, "C\u1ea2NG CONTAINER B\u1edc T\u00c2Y", get_font(30), (248, 250, 252))
    _draw_centered(d, 256, 374, "B\u00c3I B\u1ed0C X\u1ebeP  \u2022  KHO V\u1eacN \u0110\u01af\u1edcNG TH\u1ee6Y", get_font(17), (242, 230, 156))

    _blend_substrate(im, (238, 242, 246), (512, 288, 1024, 432), 0.88)
    d.rectangle([520, 296, 1016, 424], outline=(22, 84, 134), width=5)
    _draw_centered(d, 768, 336, "C\u1ea2NG H\u00c0NG H\u00d3A B\u1edc \u0110\u00d4NG", get_font(29), (20, 64, 124))
    _draw_centered(d, 768, 390, "KHO V\u1eacN BI\u00caN H\u00d2A  \u2022  B\u1ebeN TH\u1ee6Y N\u1ed8I \u0110\u1ecaA", get_font(17), (168, 62, 34))

    # --- ROW 3: Neutral QCVN Bridge & East-Bank Gantry Signs ---
    _blend_substrate(im, (14, 112, 64), (0, 432, 576, 608), 0.90)
    d.rectangle([10, 442, 566, 598], outline=(248, 250, 248), width=5)
    d.rounded_rectangle([24, 456, 132, 504], radius=8, fill=(244, 198, 28))
    _draw_centered(d, 78, 480, "QL.1A", get_font(25), (22, 26, 30))
    _draw_centered(d, 354, 480, "C\u1ea6U \u0110\u1ed2NG NAI  \u2022  453 m", get_font(28), (248, 250, 248))
    _draw_centered(d, 288, 534, "T\u1ed0C \u0110\u1ed8 T\u1ed0I \u0110A 60 KM/H  \u2022  KH\u00d4NG D\u1eeaNG \u0110\u1ed6", get_font(19), (246, 234, 118))
    for ax in (168, 288, 408):
        d.polygon([(ax, 586), (ax - 13, 568), (ax + 13, 568)], fill=(248, 250, 248))
    de.rectangle([4, 110, 142, 150], fill=(95, 165, 115))

    _blend_substrate(im, (18, 92, 176), (576, 432, 1024, 608), 0.90)
    d.rectangle([586, 442, 1014, 598], outline=(248, 250, 252), width=5)
    _draw_centered(d, 800, 482, "TP. BI\u00caN H\u00d2A  \u2022  \u0110\u00c0 L\u1ea0T", get_font(26), (248, 250, 252))
    d.line([(602, 518), (998, 518)], fill=(246, 248, 252), width=3)
    _draw_centered(d, 800, 558, "NG\u00c3 T\u01af V\u0168NG T\u00c0U  1.0 KM  \u2191", get_font(22), (252, 226, 78))
    de.rectangle([146, 110, 252, 150], fill=(95, 138, 195))

    # --- ROW 4: East-Bank Twin Neutral Billboards (ZERO Brands / Phone Numbers / Politics!) ---
    # 4A Left: Welcome to Bien Hoa Green City
    _blend_substrate(im, (24, 122, 168), (0, 608, 512, 740), 0.88)
    _blend_substrate(im, (26, 132, 84), (0, 740, 512, 832), 0.88)
    d.rectangle([10, 618, 502, 822], outline=(246, 248, 248), width=4)
    _draw_centered(d, 256, 668, "CH\u00c0O M\u1eeaNG \u0110\u1ebeN", get_font(26), (246, 250, 252))
    _draw_centered(d, 256, 712, "TP. BI\u00caN H\u00d2A", get_font(40), (252, 232, 74))
    _draw_centered(d, 256, 784, "\u0110\u00d4 TH\u1eca VEN S\u00d4NG XANH  \u2022  V\u0102N MINH", get_font(19), (244, 250, 244))
    de.rectangle([4, 154, 124, 204], fill=(105, 168, 185))

    # 4B Right: Road Safety Golden Sunrise
    _blend_substrate(im, (218, 136, 36), (512, 608, 1024, 740), 0.88)
    _blend_substrate(im, (22, 74, 128), (512, 740, 1024, 832), 0.88)
    d.rectangle([522, 618, 1014, 822], outline=(248, 248, 250), width=4)
    _draw_centered(d, 768, 664, "L\u00c1I XE AN TO\u00c0N", get_font(38), (252, 250, 244))
    _draw_centered(d, 768, 714, "GI\u1eee V\u1eeeNG TAY L\u00c1I", get_font(24), (24, 42, 64))
    _draw_centered(d, 768, 784, "B\u00ccNH AN TR\u00caN M\u1eccI N\u1ebaO \u0110\u01af\u1edcNG VI\u1ec6T NAM", get_font(19), (252, 230, 84))
    de.rectangle([130, 154, 252, 204], fill=(175, 150, 95))

    # --- ROW 5: Red-White Bridge Curb | River Buoy Stripes | Steel Expansion Joint ---
    # 5A: Alternating Red-White Bridge Concrete Curb (X 0..512, Y 832..1024)
    curb = Image.new("RGB", (512, 192), (232, 230, 224))
    dc = ImageDraw.Draw(curb)
    for cx0 in range(0, 512, 128):
        dc.rectangle([cx0, 0, cx0 + 64, 192], fill=(168, 42, 38))
        dc.rectangle([cx0 + 64, 0, cx0 + 128, 192], fill=(230, 228, 222))
    # Subtle road grime near bottom
    for y in range(148, 192):
        alpha = (y - 148) / 44.0 * 0.45
        dc.line([(0, y), (512, y)], fill=(int(92), int(88), int(82))) if alpha > 0.32 else None
    im.paste(curb, (0, 832))

    # 5B: Red-White River Navigation Buoy Vertical Stripes (X 512..768, Y 832..1024)
    buoy = Image.new("RGB", (256, 192), (236, 236, 234))
    db = ImageDraw.Draw(buoy)
    for bx0 in range(0, 256, 64):
        db.rectangle([bx0, 0, bx0 + 32, 192], fill=(198, 34, 34))
    im.paste(buoy, (512, 832))

    # 5C: Steel Finger-Plate Bridge Expansion Joint (X 768..1024, Y 832..1024)
    ej = Image.new("RGB", (256, 192), (76, 80, 86))
    dej = ImageDraw.Draw(ej)
    for gx in range(0, 256, 16):
        dej.rectangle([gx, 0, gx + 7, 192], fill=(118, 124, 130))
        dej.rectangle([gx + 8, 64, gx + 14, 128], fill=(38, 40, 44))
    dej.line([(0, 62), (256, 62)], fill=(48, 52, 56), width=4)
    dej.line([(0, 130), (256, 130)], fill=(48, 52, 56), width=4)
    im.paste(ej, (768, 832))

    save_jpg(im, "vn_km04_signs_props_albedo.jpg", q=90)
    save_png(emi.filter(ImageFilter.GaussianBlur(0.5)), "vn_km04_signs_props_emissive.png")


def main() -> int:
    compile_bridge_river_sheet()
    compile_signs_props_sheet()

    names = [
        "vn_km04_bridge_river_albedo.jpg",
        "vn_km04_bridge_river_normal.png",
        "vn_km04_bridge_river_orm.png",
        "vn_km04_bridge_river_emissive.png",
        "vn_km04_signs_props_albedo.jpg",
        "vn_km04_signs_props_emissive.png",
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
    print(f"=== KM04 PBR COMPILED: {len(names)} maps | disk={total_disk/1048576:.2f} MB | est_vram={total_vram:.2f} MB ===")
    return 0


if __name__ == "__main__":
    sys.exit(main())
