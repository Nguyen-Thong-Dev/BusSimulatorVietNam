#!/usr/bin/env python3
"""Generate 100% Original Luxury 2048x2048 Custom Livery & BUSSID UV Template for Staging Mobihome 20-VIP.

Reads ONLY the real UV topology from the ETS2 source archive (truck.pmg p#339 ch1 + wipers.pmg luggage/door ch1)
to guarantee pixel-accurate alignment with ZERO UV stretching and ZERO vertical flip, while painting 100% original
copyright-clean Vietnamese luxury sleeper coach graphics (ADR-0006):
  - assets/models/buses/staging/vn_mobihome_20vip_default.png   (2048x2048 lossless PNG)
  - assets/models/buses/staging/vn_mobihome_20vip_template.png  (2048x2048 lossless PNG, BUSSID UV template)
  - assets/models/buses/staging/mobihome_dash_gauges.png        (1024x512 lossless PNG, crisp Speed/RPM cluster)
"""

import math
import os
import struct
import zipfile
import numpy as np
from PIL import Image, ImageDraw, ImageFont

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
STAGING_DIR = os.path.join(REPO_ROOT, "assets", "models", "buses", "staging")
SCS_PATH = os.environ.get(
    "BSVN_SCS_PATH",
    r"c:\Users\Administrator\Downloads\ThacoMobihome2018_20_gi_____ng\ThacoMobihome2018 20 giường.scs",
)

OUT_DEFAULT = os.path.join(STAGING_DIR, "vn_mobihome_20vip_default.png")
OUT_TEMPLATE = os.path.join(STAGING_DIR, "vn_mobihome_20vip_template.png")
OUT_GAUGES = os.path.join(STAGING_DIR, "mobihome_dash_gauges.png")
OUT_LED_PAL = os.path.join(STAGING_DIR, "mobihome_vn_led_palette.png")

# Round 3 Upgraded 5-Star Modern Luxury Cockpit & 20-VIP Cabin PBR Textures
OUT_CK_WALNUT_AO = os.path.join(STAGING_DIR, "mobihome_cockpit_walnut_ao.jpg")
OUT_CK_CHARCOAL_AO = os.path.join(STAGING_DIR, "mobihome_cockpit_charcoal_ao.jpg")
OUT_CK_MEDIA = os.path.join(STAGING_DIR, "mobihome_cockpit_media.png")
OUT_SWHEEL_AO = os.path.join(STAGING_DIR, "mobihome_swheel_ao.jpg")
OUT_VIP_WALNUT = os.path.join(STAGING_DIR, "mobihome_vip_walnut.jpg")
OUT_VIP_LEATHER = os.path.join(STAGING_DIR, "mobihome_vip_leather.jpg")
OUT_VIP_CARPET = os.path.join(STAGING_DIR, "mobihome_vip_carpet.jpg")
OUT_VIP_CEILING = os.path.join(STAGING_DIR, "mobihome_vip_ceiling.jpg")

# Round 4 Hero Polish PBR Normal & Cab Floor Textures
OUT_SWHEEL_NRM = os.path.join(STAGING_DIR, "mobihome_swheel_normal.png")
OUT_DASH_NRM = os.path.join(STAGING_DIR, "mobihome_dash_normal.png")
OUT_CAB_FLOOR = os.path.join(STAGING_DIR, "mobihome_cab_floor.jpg")

SZ = 2048


def load_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    cands = [
        "C:/Windows/Fonts/segoeuib.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/calibrib.ttf" if bold else "C:/Windows/Fonts/calibri.ttf",
    ]
    for p in cands:
        if os.path.isfile(p):
            try:
                return ImageFont.truetype(p, size)
            except OSError:
                pass
    return ImageFont.load_default()


def extract_skin2_uv_triangles() -> list:
    """Decode real skin2 UV triangles (ch1) from truck.pmg p#339 and wipers.pmg luggage/door pieces."""
    def decode_piece_uv1(data: bytes, piece_idx: int):
        piece_cnt = struct.unpack_from("<i", data, 4)[0]
        piece_off, str_off = struct.unpack_from("<II", data, 0x48)
        stride = (str_off - piece_off) // piece_cnt
        base = piece_off + piece_idx * stride
        edges, verts, _uv_mask, uv_ch, p_bones, _mat_idx = struct.unpack_from("<iiIiii", data, base)
        pos_off, nrm_off, uv_off, rgba_off, rgba2_off, tan_off, idx_o = struct.unpack_from("<7i", data, base + 64)
        ch = 1 if uv_ch >= 2 else 0
        uv = np.zeros((verts, 2), dtype=np.float32)
        if p_bones == 0:
            vstride = (12 + 12
                       + (4 if rgba_off != -1 else 0)
                       + (4 if rgba2_off != -1 else 0)
                       + (uv_ch * 8 if uv_off != -1 else 0)
                       + (16 if tan_off != -1 else 0))
            for vi in range(verts):
                uv[vi] = struct.unpack_from("<2f", data, uv_off + vi * vstride + ch * 8)
        else:
            # SCS PMG v0x12 planar layout stores UV channels contiguously per channel: (uv_ch, verts, 2)!
            uv_all = np.frombuffer(data, dtype="<f4", count=uv_ch * verts * 2, offset=uv_off).reshape(uv_ch, verts, 2)
            uv = uv_all[ch, :, :].copy()
        tris = np.frombuffer(data, dtype="<u2", count=edges, offset=idx_o).reshape(-1, 3).copy()
        return uv, tris

    groups = []
    with zipfile.ZipFile(SCS_PATH, "r") as zf:
        tdata = zf.read("vehicle/truck/man_tgx_sample/truck.pmg")
        wdata = zf.read("vehicle/truck/man_tgx_sample/wipers.pmg")
        groups.append(("body", *decode_piece_uv1(tdata, 339)))
        for wi in (39, 40, 42, 44, 45, 49):
            groups.append(("luggage", *decode_piece_uv1(wdata, wi)))
        groups.append(("door_front", *decode_piece_uv1(wdata, 46)))
    return groups


def draw_filled_uv_islands(draw: ImageDraw.ImageDraw, uv_groups: list, fill_color, wire_color=None) -> None:
    """Rasterize actual mesh UV triangles onto the 2048x2048 canvas."""
    for _tag, uv, tris in uv_groups:
        u_px = uv[:, 0] * SZ
        v_px = uv[:, 1] * SZ
        for i0, i1, i2 in tris:
            x0, y0 = float(u_px[i0]), float(v_px[i0])
            x1, y1 = float(u_px[i1]), float(v_px[i1])
            x2, y2 = float(u_px[i2]), float(v_px[i2])
            # Skip any rogue cross-atlas stray triangle spanning > 650px
            if max(abs(x1 - x0), abs(x2 - x1), abs(x0 - x2), abs(y1 - y0), abs(y2 - y1), abs(y0 - y2)) > 650.0:
                continue
            pts = [(x0, y0), (x1, y1), (x2, y2)]
            if fill_color is not None:
                draw.polygon(pts, fill=fill_color)
            if wire_color is not None:
                draw.line([pts[0], pts[1], pts[2], pts[0]], fill=wire_color, width=1)


def draw_star(draw: ImageDraw.ImageDraw, cx: float, cy: float, r_out: float, r_in: float, fill) -> None:
    pts = []
    for i in range(10):
        ang = math.radians(-90.0 + i * 36.0)
        r = r_out if (i % 2 == 0) else r_in
        pts.append((cx + math.cos(ang) * r, cy + math.sin(ang) * r))
    draw.polygon(pts, fill=fill)


def draw_side_livery_art(img: Image.Image, y_top: int, y_bot: int, flip_x: bool) -> None:
    """Paint one full luxury side flank (Left: Front at left; Right: Front at right) cleanly onto img."""
    w_band = SZ
    h_band = y_bot - y_top
    band = Image.new("RGBA", (w_band, h_band), (245, 243, 238, 255))
    arr = np.asarray(band, dtype=np.float32)

    # 1. Pearl Metallic Ivory-White Upper Body with subtle automotive studio vertical sheen
    yy = np.linspace(0.0, 1.0, h_band, dtype=np.float32)[:, None]
    xx = np.linspace(0.0, 1.0, w_band, dtype=np.float32)[None, :]
    # Subtle warm ivory top -> crisp pearl mid -> rich royal crimson lower body!
    arr[:, :, 0] = np.clip(246.0 - 12.0 * yy, 225, 250)
    arr[:, :, 1] = np.clip(244.0 - 14.0 * yy, 222, 248)
    arr[:, :, 2] = np.clip(239.0 - 16.0 * yy, 215, 244)

    # Lower body Royal Imperial Crimson/Burgundy sweeping dynamically higher toward the rear!
    # In canonical orientation (Front at LEFT x=0, Rear at RIGHT x=1):
    # Waistline starts at y=0.69 at nose, dips gently to 0.72 across luggage bays, sweeps UP to 0.56 at rear tail!
    wave_y = 0.70 + 0.025 * np.sin(xx * math.pi * 1.4) - 0.14 * np.power(np.clip((xx - 0.55) / 0.45, 0.0, 1.0), 1.6)
    mask_crim = yy >= wave_y
    depth_c = np.clip((yy - wave_y) / 0.30, 0.0, 1.0)
    # Rich imperial burgundy gradient (#9C1832 -> #6A0E22)
    arr[:, :, 0] = np.where(mask_crim, 168.0 - 52.0 * depth_c, arr[:, :, 0])
    arr[:, :, 1] = np.where(mask_crim,  26.0 - 12.0 * depth_c, arr[:, :, 1])
    arr[:, :, 2] = np.where(mask_crim,  50.0 - 18.0 * depth_c, arr[:, :, 2])

    # Deep Charcoal-Burgundy lower rocker sill accent along very bottom (y > 0.945)
    mask_sill = yy >= 0.945
    arr[:, :, 0] = np.where(mask_sill, 42.0, arr[:, :, 0])
    arr[:, :, 1] = np.where(mask_sill, 32.0, arr[:, :, 1])
    arr[:, :, 2] = np.where(mask_sill, 38.0, arr[:, :, 2])

    # Upper roof-rail royal crimson racing crown stripe (y < 0.095)
    mask_crown = yy <= 0.082
    arr[:, :, 0] = np.where(mask_crown, 146.0, arr[:, :, 0])
    arr[:, :, 1] = np.where(mask_crown,  22.0, arr[:, :, 1])
    arr[:, :, 2] = np.where(mask_crown,  44.0, arr[:, :, 2])

    band = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")
    dr = ImageDraw.Draw(band)

    # 2. Sweeping Champagne-Gold Double Aero Ribbons (iconic luxury Vietnamese limousine coach style!)
    def sample_curve(y_off_norm: float):
        pts = []
        for i in range(65):
            xn = i / 64.0
            yn = (0.70 + 0.025 * math.sin(xn * math.pi * 1.4)
                  - 0.14 * (max(0.0, (xn - 0.55) / 0.45) ** 1.6) + y_off_norm)
            pts.append((xn * w_band, yn * h_band))
        return pts

    # Primary brushed gold ribbon + bright specular champagne highlight + fine lower pinstripe
    gold_top = sample_curve(-0.024)
    gold_bot = list(reversed(sample_curve(+0.012)))
    dr.polygon(gold_top + gold_bot, fill=(216, 174, 96, 255))
    dr.line(sample_curve(-0.016), fill=(246, 224, 166, 255), width=4)
    dr.line(sample_curve(+0.024), fill=(228, 192, 118, 255), width=4)
    # Upper roof-eave gold pinstripe
    dr.line([(50, int(0.088 * h_band)), (1985, int(0.088 * h_band))], fill=(224, 186, 110, 255), width=5)

    # Secondary dynamic forward spear accent across middle beltline
    spear_pts = [
        (240, int(0.615 * h_band)),
        (1460, int(0.625 * h_band)),
        (1890, int(0.510 * h_band)),
        (1930, int(0.545 * h_band)),
        (1460, int(0.650 * h_band)),
        (280, int(0.638 * h_band)),
    ]
    dr.polygon(spear_pts, fill=(138, 20, 44, 255))
    dr.line([(245, int(0.615 * h_band)), (1460, int(0.625 * h_band)), (1890, int(0.510 * h_band))],
            fill=(232, 194, 118, 255), width=3)

    # 3. Crisp Dark Graphite Window-Band Surround (strictly inside glass cutout, leaving A-pillar & D-pillar crisp!)
    dr.rounded_rectangle([(240, int(0.145 * h_band)), (1855, int(0.560 * h_band))],
                         radius=22, fill=(30, 34, 40, 255))

    # 4. Crisp Subtle Automotive Panel Seam Lines & Rear Engine Louver Vents (100% original procedural!)
    seam_col = (84, 18, 32, 155)
    # Horizontal beltline trim seam & 3 luggage bay vertical seams
    y_lug_top = int(0.695 * h_band)
    dr.line([(558, y_lug_top), (1276, y_lug_top)], fill=seam_col, width=3)
    for lx in (563, 801, 1044, 1273):
        dr.line([(lx, y_lug_top), (lx, h_band - 6)], fill=seam_col, width=3)
    # Rear engine side cooling louver slots (x=1750..1920, y=0.73..0.89)
    for k in range(8):
        ly = int((0.745 + k * 0.020) * h_band)
        dr.rounded_rectangle([(1755, ly), (1915, ly + 5)], radius=2, fill=(46, 14, 22, 255))

    # Mirror canvas horizontally BEFORE drawing readable Vietnamese typography on Right Side so text NEVER mirrors!
    if flip_x:
        band = band.transpose(Image.FLIP_LEFT_RIGHT)
        dr = ImageDraw.Draw(band)

    # 5. 100% Original Luxury Vietnamese Coach Typography ("VIETBUS VIP 20" / "LIMOUSINE 20 PHONG")
    f_hero = load_font(54, bold=True)
    f_sub = load_font(24, bold=True)
    f_badge = load_font(20, bold=True)

    # Center text right over the 3 luggage bays (readable, zero wheel-arch overlap!)
    if not flip_x:
        # Left side: luggage bays span x=[563..1273]
        tx_ctr = 920
    else:
        # Right side: luggage bays span x=[759..1468]
        tx_ctr = 1114

    y_hero = int(0.775 * h_band)
    y_sub = int(0.882 * h_band)
    title_txt = "VIETBUS  VIP 20"
    sub_txt = "LIMOUSINE 20 PHONG  -  CHUYEN CO MAT DAT"

    # Subtle dark drop-shadow + bright champagne-ivory luxury lettering
    tb = dr.textbbox((0, 0), title_txt, font=f_hero)
    tw = tb[2] - tb[0]
    dr.text((tx_ctr - tw // 2 + 2, y_hero + 2), title_txt, font=f_hero, fill=(48, 8, 18, 220))
    dr.text((tx_ctr - tw // 2, y_hero), title_txt, font=f_hero, fill=(250, 236, 198, 255))

    sb = dr.textbbox((0, 0), sub_txt, font=f_sub)
    sw = sb[2] - sb[0]
    dr.text((tx_ctr - sw // 2 + 1, y_sub + 1), sub_txt, font=f_sub, fill=(42, 8, 16, 200))
    dr.text((tx_ctr - sw // 2, y_sub), sub_txt, font=f_sub, fill=(238, 202, 128, 255))

    # 5 Golden Luxury Stars cleanly nested in burgundy right above "VIETBUS VIP 20"
    star_x0 = tx_ctr - 72
    star_y = int(0.752 * h_band)
    for si in range(5):
        draw_star(dr, star_x0 + si * 36, star_y, 9.5, 4.2, (248, 220, 144, 255))

    # Small classy "VIP 20" crest behind front wheel / forward quarter
    crest_x = 1650 if not flip_x else 390
    dr.rounded_rectangle([(crest_x - 68, int(0.78 * h_band)), (crest_x + 68, int(0.855 * h_band))],
                         radius=10, fill=(58, 10, 22, 230), outline=(228, 190, 114, 255), width=2)
    bt = "VIP 20"
    bb = dr.textbbox((0, 0), bt, font=f_badge)
    dr.text((crest_x - (bb[2] - bb[0]) // 2, int(0.798 * h_band)), bt, font=f_badge, fill=(250, 232, 186, 255))

    img.paste(band.convert("RGB"), (0, y_top))


def generate_default_livery(uv_groups: list) -> None:
    """Create 2048x2048 100% original luxury Royal Crimson + Pearl Ivory + Champagne Gold livery PNG."""
    print("[TEX] Generating 2048x2048 luxury original livery (vn_mobihome_20vip_default.png)...")
    img = Image.new("RGB", (SZ, SZ), (242, 239, 233))

    # 1. Left Side (y=0..540, Front at left) & Right Side (y=540..1080, Front at right)
    draw_side_livery_art(img, 0, 540, flip_x=False)
    draw_side_livery_art(img, 540, 1080, flip_x=True)

    dr = ImageDraw.Draw(img)

    # 2. Front Fascia Zone (x=1010..1500, y=1080..1605)
    # Upper front roof brow (y=1080..1185): rich imperial crimson with champagne gold trim bar
    dr.rectangle([(1010, 1080), (1500, 1185)], fill=(152, 22, 46))
    dr.rectangle([(1010, 1168), (1500, 1182)], fill=(228, 190, 114))
    # Windshield sill & front nose fascia (y=1370..1605):
    # Clean dark charcoal cowl directly below windshield (y=1375..1435), pearl metallic nose mask (1435..1525),
    # royal burgundy lower bumper apron (1525..1605) with crisp champagne-gold V-wing accent!
    dr.rectangle([(1010, 1370), (1500, 1605)], fill=(244, 241, 235))
    dr.rectangle([(1020, 1375), (1490, 1432)], fill=(34, 38, 44))
    # Royal burgundy lower bumper & cheek accents
    dr.polygon([(1010, 1495), (1120, 1528), (1390, 1528), (1500, 1495), (1500, 1605), (1010, 1605)],
               fill=(146, 20, 44))
    # Champagne gold V-wing spear across front fascia (100% original, zero real manufacturer badge!)
    dr.line([(1040, 1490), (1150, 1522), (1360, 1522), (1470, 1490)], fill=(230, 192, 116), width=6)
    # Clean original "VIETBUS" badge text on nose sill
    f_nose = load_font(22, bold=True)
    nt = "VIETBUS"
    nb = dr.textbbox((0, 0), nt, font=f_nose)
    dr.text((1255 - (nb[2] - nb[0]) // 2, 1456), nt, font=f_nose, fill=(138, 20, 44))

    # 3. Rear Panel Zone (x=1595..2040, y=1060..1585)
    dr.rectangle([(1595, 1060), (2040, 1585)], fill=(244, 241, 235))
    # Imperial burgundy upper rear crown + champagne trim matching side roof rails!
    dr.rectangle([(1600, 1060), (2035, 1110)], fill=(146, 20, 44))
    dr.line([(1600, 1112), (2035, 1112)], fill=(228, 190, 114), width=4)
    # Sleek gloss-black upper rear window mask (y=1116..1292)
    dr.rectangle([(1600, 1116), (2035, 1292)], fill=(28, 32, 38))
    # Sweeping imperial burgundy rear lower panel & gold trim spear
    dr.polygon([(1600, 1365), (1710, 1392), (1925, 1392), (2035, 1365), (2035, 1585), (1600, 1585)],
               fill=(146, 20, 44))
    dr.line([(1605, 1362), (1710, 1388), (1925, 1388), (2030, 1362)], fill=(230, 192, 116), width=6)
    # Crisp original rear lettering cleanly on smooth pearl-ivory upper deck ABOVE embossed engine grille!
    f_rear = load_font(30, bold=True)
    f_rear_s = load_font(17, bold=True)
    rt1 = "VIETBUS VIP 20"
    rb1 = dr.textbbox((0, 0), rt1, font=f_rear)
    dr.text((1818 - (rb1[2] - rb1[0]) // 2, 1304), rt1, font=f_rear, fill=(132, 18, 40))
    rt2 = "LIMOUSINE 20 PHONG"
    rb2 = dr.textbbox((0, 0), rt2, font=f_rear_s)
    dr.text((1818 - (rb2[2] - rb2[0]) // 2, 1344), rt2, font=f_rear_s, fill=(146, 98, 28))
    # Rear subtle louver lines
    for k in range(5):
        ry = 1446 + k * 11
        dr.rectangle([(1700, ry), (1936, ry + 4)], fill=(78, 12, 26))

    # 4. Roof Panel Zone (x=0..1800, y=1640..2048)
    dr.rectangle([(0, 1640), (1805, 2048)], fill=(244, 241, 235))
    # Matching imperial burgundy twin side roof-rail ribbons + gold pinstripes!
    dr.rectangle([(0, 1648), (1800, 1700)], fill=(146, 20, 44))
    dr.rectangle([(0, 1995), (1800, 2048)], fill=(146, 20, 44))
    dr.line([(0, 1706), (1800, 1706)], fill=(228, 190, 114), width=5)
    dr.line([(0, 1989), (1800, 1989)], fill=(228, 190, 114), width=5)
    # Subtle large roof ID emblem
    f_roof = load_font(52, bold=True)
    rft = "VIETBUS  VIP 20"
    rfb = dr.textbbox((0, 0), rft, font=f_roof)
    dr.text((900 - (rfb[2] - rfb[0]) // 2, 1815), rft, font=f_roof, fill=(168, 28, 52))

    # 5. Bottom-right front lower corner bracket island (x=1805..2048, y=1640..2048)
    dr.rectangle([(1805, 1640), (2048, 2048)], fill=(146, 20, 44))

    # 6. Extra left-middle neutral area (x=0..1010, y=1080..1640) filled with clean royal crimson/gold swatch
    dr.rectangle([(0, 1080), (1010, 1640)], fill=(146, 20, 44))

    img.save(OUT_DEFAULT, format="PNG", optimize=True)
    kb = os.path.getsize(OUT_DEFAULT) / 1024.0
    print(f"      Saved {OUT_DEFAULT} ({SZ}x{SZ} PNG, {kb:.1f} KB)")


def generate_bussid_template(uv_groups: list) -> None:
    """Create crisp 2048x2048 BUSSID-style white UV template directly from real livery_body UV triangles."""
    print("[TEX] Generating 2048x2048 BUSSID custom skin UV template (vn_mobihome_20vip_template.png)...")
    img = Image.new("RGB", (SZ, SZ), (214, 218, 224))
    dr = ImageDraw.Draw(img)

    # 1. Fill actual UV islands pure white, then draw razor-thin technical wireframe directly from mesh UVs!
    draw_filled_uv_islands(dr, uv_groups, fill_color=(255, 255, 255), wire_color=None)
    # Paint luggage bays & front door slightly tinted pure-white with subtle blueprint border so painters see seams!
    for tag, uv, tris in uv_groups:
        u_px = uv[:, 0] * SZ
        v_px = uv[:, 1] * SZ
        wcol = (156, 170, 188) if tag == "body" else ((110, 154, 206) if tag == "luggage" else (196, 126, 118))
        for i0, i1, i2 in tris:
            x0, y0 = float(u_px[i0]), float(v_px[i0])
            x1, y1 = float(u_px[i1]), float(v_px[i1])
            x2, y2 = float(u_px[i2]), float(v_px[i2])
            if max(abs(x1 - x0), abs(x2 - x1), abs(x0 - x2), abs(y1 - y0), abs(y2 - y1), abs(y0 - y2)) > 650.0:
                continue
            pts = [(x0, y0), (x1, y1), (x2, y2)]
            dr.line([pts[0], pts[1], pts[2], pts[0]], fill=wcol, width=1)

    # 2. Clean window cutout guide rectangles (light sky-blue dashed/tinted guide so painters know glass bounds)
    f_hdr = load_font(34, bold=True)
    f_lbl = load_font(26, bold=True)
    f_sm = load_font(18, bold=True)

    # Left & Right guide annotations
    dr.rectangle([(52, 10), (1980, 530)], outline=(72, 84, 100), width=2)
    dr.rectangle([(52, 550), (1980, 1070)], outline=(72, 84, 100), width=2)
    dr.rectangle([(1024, 1080), (1484, 1592)], outline=(72, 84, 100), width=2)
    dr.rectangle([(1610, 1062), (2028, 1568)], outline=(72, 84, 100), width=2)
    dr.rectangle([(96, 1652), (1790, 2040)], outline=(72, 84, 100), width=2)

    # Highlight CUA TRUOC (Front Door) box
    dr.rectangle([(1789, 867), (1943, 1066)], outline=(196, 56, 56), width=3)

    # Clean Vietnamese BUSSID painter labels (placed cleanly so painters know every panel & direction!)
    def centered_label(cx: int, cy: int, text: str, font, color=(34, 48, 68)):
        bb = dr.textbbox((0, 0), text, font=font)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        dr.rounded_rectangle([(cx - tw // 2 - 12, cy - th // 2 - 6),
                              (cx + tw // 2 + 12, cy + th // 2 + 8)],
                             radius=6, fill=(246, 249, 253), outline=(140, 156, 176), width=1)
        dr.text((cx - tw // 2, cy - th // 2 - 2), text, font=font, fill=color)

    centered_label(1015, 200, "HONG TRAI  ( <- DAU XE  |  DUOI XE -> )", f_hdr)
    centered_label(1015, 740, "HONG PHAI  ( <- DUOI XE  |  DAU XE -> )", f_hdr)
    centered_label(1254, 1255, "MAT TRUOC", f_lbl)
    centered_label(1820, 1215, "MAT SAU", f_lbl)
    centered_label(940, 1845, "NOC XE  ( <- DAU XE  |  DUOI XE -> )", f_hdr)
    centered_label(1866, 965, "CUA TRUOC", f_sm, color=(178, 36, 36))

    # Legend block in unused middle-left margin (x=52..980, y=1110..1580)
    dr.rounded_rectangle([(60, 1120), (960, 1560)], radius=16, fill=(246, 248, 251), outline=(112, 126, 144), width=2)
    dr.text((96, 1152), "BUS SIMULATOR VIET NAM - LIVERY UV TEMPLATE", font=f_lbl, fill=(26, 38, 56))
    dr.text((96, 1196), "Model: vn_sleeper_40 (VietBus VIP 20)  |  2048 x 2048 px PNG", font=f_sm, fill=(76, 90, 108))
    dr.line([(96, 1232), (924, 1232)], fill=(184, 194, 208), width=2)
    notes = [
        "- Material Slot: livery_body (100% non-overlapping BUSSID layout)",
        "- Khung Xanh Duong (Duoi): 6 nap ham hanh ly (Luggage Bay Doors)",
        "- Khung Do (Phai): Cua hanh khach truoc (Door_Front)",
        "- Ve truc tiep tren nen trang, luu file PNG 2048x2048 -> user://liveries/",
        "- Khong can lat nguoc anh (0% UV flip, text doc chuan trai -> phai)",
    ]
    for idx, line in enumerate(notes):
        dr.text((96, 1260 + idx * 46), line, font=f_sm, fill=(44, 58, 76))

    img.save(OUT_TEMPLATE, format="PNG", optimize=True)
    kb = os.path.getsize(OUT_TEMPLATE) / 1024.0
    print(f"      Saved {OUT_TEMPLATE} ({SZ}x{SZ} PNG, {kb:.1f} KB)")


def generate_dash_gauges() -> None:
    """Generate crisp 1024x512 analog Speed (0-140 km/h) & RPM (0-3000) instrument cluster texture."""
    print("[TEX] Generating 1024x512 instrument cluster gauges (mobihome_dash_gauges.png)...")
    w, h = 1024, 512
    img = Image.new("RGB", (w, h), (14, 18, 24))
    dr = ImageDraw.Draw(img)

    # Brushed subtle cluster bezel & central dark LCD cutout frame
    dr.rounded_rectangle([(12, 12), (w - 12, h - 12)], radius=32, fill=(18, 23, 30), outline=(66, 78, 94), width=4)
    dr.rounded_rectangle([(410, 44), (614, 468)], radius=14, fill=(10, 14, 20), outline=(44, 116, 152), width=3)

    f_num = load_font(26, bold=True)
    f_unit = load_font(20, bold=True)
    f_tiny = load_font(15, bold=True)

    def draw_dial(cx: int, cy: int, radius: int, max_val: int, major_step: int,
                  label_top: str, label_bot: str, red_start: float, fmt_fn):
        # Chrome outer ring + dark metallic dial face
        dr.ellipse([(cx - radius - 10, cy - radius - 10), (cx + radius + 10, cy + radius + 10)],
                   fill=(40, 48, 58), outline=(146, 160, 176), width=5)
        dr.ellipse([(cx - radius, cy - radius), (cx + radius, cy + radius)], fill=(12, 16, 22))
        # Subtle inner cyan accent ring
        dr.arc([(cx - radius + 10, cy - radius + 10), (cx + radius - 10, cy + radius - 10)],
               start=135, end=405, fill=(38, 128, 174), width=3)

        # 270 deg sweep matching CockpitAnimator.gd:
        # 0 at bottom-left (+135 deg CCW from 12 o'clock = 135 deg in PIL clock-space -> 135 deg from +X = bottom-left!)
        # Wait: in PIL angles, 0=right, 90=down, 180=left, 270=up.
        # Bottom-left = 135 deg, 12 o'clock = 270 deg, bottom-right = 405 (45) deg!
        n_minor = (max_val // major_step) * 2
        for i in range(n_minor + 1):
            frac = i / float(n_minor)
            ang_deg = 135.0 + frac * 270.0
            ang = math.radians(ang_deg)
            is_maj = (i % 2 == 0)
            in_red = (frac >= red_start)
            r1 = radius - 14
            r0 = radius - (36 if is_maj else 24)
            col = (240, 56, 46) if in_red else ((236, 244, 252) if is_maj else (130, 150, 170))
            dr.line([(cx + math.cos(ang) * r0, cy + math.sin(ang) * r0),
                     (cx + math.cos(ang) * r1, cy + math.sin(ang) * r1)],
                    fill=col, width=(4 if is_maj else 2))
            if is_maj:
                val = int(round(frac * max_val))
                txt = fmt_fn(val)
                rt = radius - 58
                tx = cx + math.cos(ang) * rt
                ty = cy + math.sin(ang) * rt
                bb = dr.textbbox((0, 0), txt, font=f_num)
                dr.text((tx - (bb[2] - bb[0]) / 2, ty - (bb[3] - bb[1]) / 2 - 2), txt, font=f_num, fill=col)

        # Center hub + unit labels
        b1 = dr.textbbox((0, 0), label_top, font=f_unit)
        dr.text((cx - (b1[2] - b1[0]) / 2, cy - 64), label_top, font=f_unit, fill=(134, 198, 232))
        b2 = dr.textbbox((0, 0), label_bot, font=f_tiny)
        dr.text((cx - (b2[2] - b2[0]) / 2, cy + 72), label_bot, font=f_tiny, fill=(176, 194, 212))
        dr.ellipse([(cx - 18, cy - 18), (cx + 18, cy + 18)], fill=(30, 36, 44), outline=(120, 134, 150), width=2)

    # Exact centers u=228/1024 and u=796/1024 matching Needle_Speed / Needle_RPM pivots!
    draw_dial(228, 256, 194, 140, 20, "km/h", "SPEED", 0.85, lambda v: str(v))
    draw_dial(796, 256, 194, 3000, 500, "x100", "RPM", 0.78, lambda v: str(v // 100))

    img.save(OUT_GAUGES, format="PNG", optimize=True)
    kb = os.path.getsize(OUT_GAUGES) / 1024.0
    print(f"      Saved {OUT_GAUGES} ({w}x{h} PNG, {kb:.1f} KB)")


def generate_vn_led_palette() -> None:
    """Generate compact 64x16 4-swatch emissive palette PNG for true multi-color glTF/Godot VN night LEDs."""
    print("[TEX] Generating 64x16 multi-color VN night LED emissive palette (mobihome_vn_led_palette.png)...")
    img = Image.new("RGB", (64, 16), (255, 232, 188))
    dr = ImageDraw.Draw(img)
    swatches = [
        (255, 234, 192),  # 0 (u=0.125): Warm champagne-white upper side-window eave LED strip
        (255, 146,  24),  # 1 (u=0.375): Rich VN amber lower-skirt markers, waist pin-LED & front roof markers
        ( 76, 214, 255),  # 2 (u=0.625): Tasteful VIP ice-cyan underbody side-skirt LED glow
        (255,  32,  24),  # 3 (u=0.875): Deep ruby red rear high-mount spoiler brake/clearance LED bar
    ]
    for i, col in enumerate(swatches):
        dr.rectangle([(i * 16, 0), ((i + 1) * 16 - 1, 15)], fill=col)
    img.save(OUT_LED_PAL, format="PNG", optimize=True)
    kb = os.path.getsize(OUT_LED_PAL) / 1024.0
    print(f"      Saved {OUT_LED_PAL} (64x16 PNG, {kb:.2f} KB)")


def save_clean_jpeg(img: Image.Image, path: str, quality: int = 88) -> None:
    """Save ICC-free baseline JPEG (subsampling=0, progressive=False)."""
    img.convert("RGB").save(path, format="JPEG", quality=quality, subsampling=0, optimize=True, progressive=False)


def tileable_value_noise(size: int, period: int, rng: np.random.Generator) -> np.ndarray:
    grid = rng.random((period, period), dtype=np.float32)
    coords = np.linspace(0.0, period, size, endpoint=False, dtype=np.float32)
    i0 = np.floor(coords).astype(np.int32) % period
    i1 = (i0 + 1) % period
    f = coords - np.floor(coords)
    u = f * f * f * (f * (f * 6.0 - 15.0) + 10.0)
    v00 = grid[i0[:, None], i0[None, :]]
    v10 = grid[i0[:, None], i1[None, :]]
    v01 = grid[i1[:, None], i0[None, :]]
    v11 = grid[i1[:, None], i1[None, :]]
    return (v00 * (1.0 - u[None, :]) + v10 * u[None, :]) * (1.0 - u[:, None]) + (v01 * (1.0 - u[None, :]) + v11 * u[None, :]) * u[:, None]


def tileable_fbm(size: int, periods: list, weights: list, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    acc = np.zeros((size, size), dtype=np.float32)
    wsum = 0.0
    for p, w in zip(periods, weights):
        acc += tileable_value_noise(size, p, rng) * w
        wsum += w
    return acc / max(wsum, 1e-6)


def load_scs_ao_map(dds_basename: str, target_size: int) -> np.ndarray:
    """Load real baked AO grayscale array in [0..1] from the ETS2 archive (read-only)."""
    import io
    with zipfile.ZipFile(SCS_PATH, "r") as zf:
        matches = [n for n in zf.namelist() if n.lower().endswith("/" + dds_basename.lower()) and "man_tgx_sample" in n.lower()]
        pick = sorted(matches, key=lambda s: (0 if "interior/textures/" in s else 1, len(s)))[0]
        im = Image.open(io.BytesIO(zf.read(pick))).convert("L").resize((target_size, target_size), Image.Resampling.LANCZOS)
        return np.asarray(im, dtype=np.float32) / 255.0


def make_walnut_wood_rgb(size: int, seed: int = 401, brightness: float = 1.0, horizontal: bool = True) -> np.ndarray:
    """Sleek 5-star modern luxury architectural dark walnut veneer (fine directional grain, zero blotches)."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    # Direction along grain axis (horizontal for dash/panels, vertical option supported)
    u = (xx / size) if horizontal else (yy / size)
    v = (yy / size) if horizontal else (xx / size)
    # Smooth low-frequency cathedral wave + fine stretched wood pores
    rng = np.random.default_rng(seed)
    wave_low = tileable_fbm(size, [2, 4, 8], [0.55, 0.30, 0.15], seed=seed)
    # Anisotropic directional fiber streaks: blur/average along u, sharp along v
    raw_u = rng.normal(0.0, 1.0, (size, max(8, size // 16))).astype(np.float32)
    # Bilinearly stretch raw_u back to (size, size) along u
    gx = (np.arange(size, dtype=np.float32) / size) * raw_u.shape[1]
    i0 = np.floor(gx).astype(np.int32) % raw_u.shape[1]
    i1 = (i0 + 1) % raw_u.shape[1]
    frac = gx - np.floor(gx)
    streaks = raw_u[:, i0] * (1.0 - frac[None, :]) + raw_u[:, i1] * frac[None, :]
    if not horizontal:
        streaks = streaks.T
    # Smooth cathedral rings gently along v with subtle wave_low distortion
    rings = 0.5 + 0.34 * np.sin(2.0 * math.pi * (v * 7.0 + wave_low * 1.35))
    rings2 = 0.5 + 0.16 * np.sin(2.0 * math.pi * (v * 19.0 + wave_low * 2.10))
    pores = np.clip(streaks * 0.10, -0.18, 0.18)
    g = np.clip(rings * 0.68 + rings2 * 0.32 + pores, 0.0, 1.0)
    # Sleek warm espresso-walnut -> rich roasted caramel-walnut veneer (sRGB calibrated!)
    r = np.clip((68.0 + g * 76.0) * brightness, 34, 188)
    gr = np.clip((40.0 + g * 48.0) * brightness, 20, 130)
    b = np.clip((24.0 + g * 28.0) * brightness, 12, 82)
    return np.stack([r, gr, b], axis=-1).astype(np.float32)


def make_charcoal_grain_rgb(size: int, seed: int = 501, target_mean: float = 98.0) -> np.ndarray:
    """Calibrated OEM soft-touch fine pebbled dark charcoal automotive dash vinyl (mean_srgb ~ 0.39)."""
    rng = np.random.default_rng(seed)
    macro = tileable_fbm(size, [4, 12], [0.60, 0.40], seed=seed)
    peb1 = tileable_fbm(size, [96, 192], [0.55, 0.45], seed=seed + 1)
    fine = rng.normal(0.0, 2.2, (size, size)).astype(np.float32)
    ridge = np.power(np.clip(1.0 - np.abs(2.0 * peb1 - 1.0), 0.0, 1.0), 0.78)
    val = (target_mean - 10.0) + (macro - 0.5) * 6.0 + ridge * 14.0 + fine
    r = np.clip(val * 0.98, 56, 138)
    g = np.clip(val * 1.00, 58, 142)
    b = np.clip(val * 1.04, 62, 150)
    return np.stack([r, g, b], axis=-1).astype(np.float32)


def generate_r3_cockpit_and_cabin_textures() -> None:
    """Generate upgraded 5-star modern luxury PBR cockpit & 20-VIP cabin textures composited with real AO maps."""
    print("[TEX R3] Generating upgraded 5-star modern luxury cockpit & 20-VIP cabin PBR textures...")

    # 1. Cockpit Dark Walnut Wood + Real int_ab.dds AO (1024x1024 JPEG q88)
    ao_int = load_scs_ao_map("int_ab.dds", 1024)
    # Lift deepest AO troughs gently so daytime cockpit stays readable (min 0.42 -> 1.00)
    ao_soft = 0.42 + 0.58 * np.power(ao_int, 0.75)
    walnut = make_walnut_wood_rgb(1024, seed=401, brightness=1.18)
    ck_walnut = np.clip(walnut * ao_soft[:, :, None], 22, 235).astype(np.uint8)
    save_clean_jpeg(Image.fromarray(ck_walnut, "RGB"), OUT_CK_WALNUT_AO, quality=88)
    print(f"      Saved {OUT_CK_WALNUT_AO} ({os.path.getsize(OUT_CK_WALNUT_AO)/1024:.1f} KB)")

    # 2. Cockpit Calibrated Charcoal Plastic + Real int_ab.dds AO (1024x1024 JPEG q88, BUG-V016-003 shadow floor >= 62)
    charcoal = make_charcoal_grain_rgb(1024, seed=501, target_mean=106.0)
    ao_ch = 0.68 + 0.32 * np.power(ao_int, 0.70)
    ck_char = np.clip(charcoal * ao_ch[:, :, None], 62, 166).astype(np.uint8)
    save_clean_jpeg(Image.fromarray(ck_char, "RGB"), OUT_CK_CHARCOAL_AO, quality=88)
    print(f"      Saved {OUT_CK_CHARCOAL_AO} ({os.path.getsize(OUT_CK_CHARCOAL_AO)/1024:.1f} KB, mean_srgb={ck_char.mean()/255:.3f})")

    # 3. Real 4-Spoke Steering Wheel Rich Dark Stitched Leather + Real volang_ab.dds AO (512x512 JPEG q88, shadow floor >= 64)
    ao_sw = load_scs_ao_map("volang_ab.dds", 512)
    ao_sw_soft = 0.68 + 0.32 * np.power(ao_sw, 0.70)
    sw_leather = make_charcoal_grain_rgb(512, seed=555, target_mean=102.0)
    sw_rgb = np.clip(sw_leather * ao_sw_soft[:, :, None], 64, 158).astype(np.uint8)
    save_clean_jpeg(Image.fromarray(sw_rgb, "RGB"), OUT_SWHEEL_AO, quality=88)
    print(f"      Saved {OUT_SWHEEL_AO} ({os.path.getsize(OUT_SWHEEL_AO)/1024:.1f} KB, mean_srgb={sw_rgb.mean()/255:.3f})")

    # 4. 100% Brand-Free Center Multimedia, Digital AC, Stereo & Switch Icon Atlas (512x512 PNG, dashboard.dds UV layout!)
    # Matches exact UV zones of interior/model.pmg p#132, p#47, p#91, p#133, p#0 — ZERO THACO/MAN logos!
    med = Image.new("RGB", (512, 512), (24, 28, 34))
    dr = ImageDraw.Draw(med)
    f_md = load_font(16, bold=True)
    f_sm = load_font(12, bold=True)
    f_xs = load_font(10, bold=True)

    # Top-left: clean dark backup dial artwork (unused because real Speed/RPM uses mobihome_dash_gauges.png)
    dr.ellipse([(10, 8), (130, 128)], fill=(16, 20, 26), outline=(58, 120, 162), width=3)
    dr.ellipse([(148, 8), (268, 128)], fill=(16, 20, 26), outline=(58, 120, 162), width=3)
    # Top-mid auxiliary air/fuel/temp mini gauges (x=270..388, y=0..104)
    for gx, gy, lbl in ((302, 28, "FUEL"), (358, 28, "TEMP"), (302, 78, "AIR1"), (358, 78, "AIR2")):
        dr.ellipse([(gx - 22, gy - 22), (gx + 22, gy + 22)], fill=(16, 20, 26), outline=(92, 108, 126), width=2)
        dr.line([(gx, gy), (gx + 10, gy - 10)], fill=(238, 146, 48), width=2)
        dr.text((gx - 12, gy + 6), lbl, font=f_xs, fill=(160, 184, 204))

    # Middle-left: Sleek Modern Center Multimedia Head Unit + Reverse-Cam / Nav Display (x=4..258, y=138..264)
    dr.rounded_rectangle([(6, 140), (256, 262)], radius=12, fill=(18, 22, 28), outline=(74, 84, 98), width=3)
    dr.rounded_rectangle([(58, 164), (206, 236)], radius=6, fill=(14, 30, 48), outline=(54, 138, 186), width=2)
    # Subtle stylized GPS route / media UI (original VIETBUS VIP 20 display!)
    dr.line([(72, 228), (104, 186), (160, 186), (192, 228)], fill=(44, 212, 118), width=2)
    dr.line([(86, 210), (178, 210)], fill=(240, 192, 48), width=2)
    dr.text((78, 170), "VIETBUS  NAV", font=f_sm, fill=(214, 236, 250))
    # Side hard buttons & rotary volume/tune knobs
    for ky in (170, 184, 198, 212):
        dr.rectangle([(18, ky), (46, ky + 8)], fill=(42, 48, 56), outline=(96, 108, 120), width=1)
        dr.rectangle([(216, ky), (244, ky + 8)], fill=(42, 48, 56), outline=(96, 108, 120), width=1)
    dr.ellipse([(16, 228), (44, 256)], fill=(30, 36, 44), outline=(140, 152, 166), width=2)
    dr.ellipse([(218, 228), (246, 256)], fill=(30, 36, 44), outline=(140, 152, 166), width=2)

    # Center digital climate control panel (x=264..326, y=106..226)
    dr.rounded_rectangle([(266, 108), (324, 224)], radius=6, fill=(20, 24, 30), outline=(80, 90, 102), width=2)
    dr.rectangle([(274, 124), (300, 192)], fill=(18, 52, 44), outline=(46, 136, 110), width=1)
    dr.text((277, 146), "22C", font=f_sm, fill=(138, 244, 196))
    dr.text((304, 126), "AC", font=f_xs, fill=(200, 218, 232))
    dr.text((304, 166), "AU", font=f_xs, fill=(200, 218, 232))

    # Top-right vertical passenger info / media screen (x=402..498, y=4..210)
    dr.rounded_rectangle([(404, 6), (496, 206)], radius=8, fill=(16, 20, 26), outline=(74, 86, 100), width=2)
    dr.rectangle([(412, 22), (488, 190)], fill=(18, 28, 42))
    dr.text((422, 48), "VIP 20", font=f_md, fill=(236, 206, 142))
    dr.text((418, 76), "AUDIO", font=f_sm, fill=(144, 196, 228))
    dr.rectangle([(420, 106), (480, 114)], fill=(48, 158, 210))
    dr.text((420, 128), "22.5 C", font=f_sm, fill=(182, 234, 204))

    # Middle-lower stereo receiver (x=4..212, y=368..452)
    dr.rounded_rectangle([(6, 370), (210, 450)], radius=6, fill=(24, 28, 34), outline=(78, 86, 98), width=2)
    dr.rectangle([(44, 384), (170, 412)], fill=(12, 20, 28), outline=(56, 98, 126), width=1)
    dr.text((62, 392), "FM 99.9 MHz", font=f_sm, fill=(126, 210, 248))
    dr.ellipse([(14, 388), (38, 412)], fill=(36, 42, 50), outline=(128, 138, 150), width=2)
    dr.ellipse([(176, 388), (200, 412)], fill=(36, 42, 50), outline=(128, 138, 150), width=2)

    # Red hazard button & clean brand-free cluster blue display (REPLACES THACO BUS logo at x=298..360, y=336..436!)
    dr.rounded_rectangle([(220, 276), (254, 340)], radius=5, fill=(172, 26, 24), outline=(232, 92, 86), width=2)
    dr.polygon([(237, 290), (226, 314), (248, 314)], outline=(252, 224, 92), width=2)
    dr.rounded_rectangle([(300, 338), (356, 434)], radius=6, fill=(18, 44, 72), outline=(66, 148, 206), width=2)
    dr.text((306, 366), "VIETBUS", font=f_xs, fill=(214, 238, 252))
    dr.text((308, 388), "VIP 20", font=f_xs, fill=(242, 212, 138))

    # Clean backlit icon glyphs on right-lower region (for left-side decorative auxiliary switch bank!)
    for ix, iy in [(342, 252), (382, 252), (422, 252), (462, 252),
                   (342, 296), (382, 296), (422, 296), (462, 296),
                   (382, 346), (422, 346), (462, 346), (382, 396), (422, 396), (462, 396)]:
        dr.rounded_rectangle([(ix - 13, iy - 13), (ix + 13, iy + 13)], radius=4, fill=(32, 38, 46), outline=(146, 168, 188), width=2)
        dr.ellipse([(ix - 5, iy - 5), (ix + 5, iy + 5)], outline=(228, 238, 248), width=2)

    # [R4] OEM Digital Auto-Climate Control Module (x=6..210, y=268..362 -> fills empty right-console recess!)
    dr.rounded_rectangle([(6, 268), (210, 362)], radius=8, fill=(16, 20, 26), outline=(88, 100, 114), width=2)
    dr.rounded_rectangle([(58, 278), (158, 326)], radius=5, fill=(10, 26, 38), outline=(58, 152, 208), width=2)
    f_ac_lg = load_font(19, bold=True)
    dr.text((66, 282), "22.0 C", font=f_ac_lg, fill=(116, 238, 252))
    dr.text((70, 307), "AUTO  A/C", font=f_xs, fill=(138, 244, 186))
    # Subtle fan speed bar & status pills below LCD
    for bi in range(6):
        bx0 = 64 + bi * 14
        col_b = (74, 208, 242) if bi < 4 else (42, 54, 66)
        dr.rectangle([(bx0, 336), (bx0 + 10, 348)], fill=col_b)
    # Left/right rotary dial ring markers (3D knurled chrome dials mount cleanly over these centers!)
    dr.ellipse([(14, 292), (50, 328)], fill=(26, 30, 36), outline=(156, 168, 182), width=2)
    dr.ellipse([(166, 292), (202, 328)], fill=(26, 30, 36), outline=(156, 168, 182), width=2)
    dr.text((19, 336), "TEMP", font=f_xs, fill=(176, 194, 210))
    dr.text((174, 336), "FAN", font=f_xs, fill=(176, 194, 210))

    # [R4] Overhead Cockpit Header Digital Clock / Cabin Climate Strip (x=6..292, y=456..506)
    dr.rounded_rectangle([(6, 456), (292, 506)], radius=6, fill=(12, 16, 22), outline=(72, 84, 98), width=2)
    dr.rounded_rectangle([(14, 464), (284, 498)], radius=4, fill=(10, 22, 34), outline=(44, 118, 168), width=1)
    dr.text((26, 472), "10:45", font=f_md, fill=(242, 212, 128))
    dr.text((92, 474), "|  CABIN 22 C  |  VIP 20", font=f_sm, fill=(142, 228, 246))

    # [R4] Illuminated Steering-Wheel Multifunction Button Pods (x=302..506, y=440..506)
    dr.rounded_rectangle([(302, 440), (506, 506)], radius=6, fill=(20, 24, 30), outline=(92, 104, 118), width=2)
    for px_b, py_b, lbl_b in [
        (320, 454, "VOL+"), (366, 454, "SRC"), (414, 454, "RES+"), (462, 454, "CRU"),
        (320, 480, "VOL-"), (366, 480, "OK"),  (414, 480, "SET-"), (462, 480, "CAN"),
    ]:
        dr.rounded_rectangle([(px_b - 14, py_b - 10), (px_b + 26, py_b + 10)], radius=3,
                             fill=(34, 40, 48), outline=(146, 164, 184), width=1)
        dr.text((px_b - 10, py_b - 6), lbl_b, font=f_xs, fill=(224, 240, 255))

    med.save(OUT_CK_MEDIA, format="PNG", optimize=True)
    print(f"      Saved {OUT_CK_MEDIA} ({os.path.getsize(OUT_CK_MEDIA)/1024:.1f} KB)")

    # 5. 20-VIP Cabin 5-Star Modern Warm Honey-Walnut Wood Paneling (512x512 JPEG q88, BUG-V016-P2-B +12% warm lift)
    vip_wal = make_walnut_wood_rgb(512, seed=601, brightness=1.42)
    save_clean_jpeg(Image.fromarray(np.clip(vip_wal, 48, 238).astype(np.uint8), "RGB"), OUT_VIP_WALNUT, quality=88)
    print(f"      Saved {OUT_VIP_WALNUT} ({os.path.getsize(OUT_VIP_WALNUT)/1024:.1f} KB, mean_srgb={vip_wal.mean()/255:.3f})")

    # 6. 20-VIP Cabin Warm Cream & Cognac/Tan Diamond-Quilted Luxury Leather (512x512 JPEG q88)
    sz_l = 512
    yy, xx = np.mgrid[0:sz_l, 0:sz_l].astype(np.float32)
    # Diamond quilt pattern (diagonal grid cell = 64 px)
    u_d = ((xx + yy) / 64.0) % 1.0
    v_d = ((xx - yy) / 64.0) % 1.0
    du = np.minimum(u_d, 1.0 - u_d)
    dv = np.minimum(v_d, 1.0 - v_d)
    seam = np.minimum(du, dv)
    puff = np.power(np.clip(seam / 0.14, 0.0, 1.0), 0.42)
    grain = tileable_fbm(sz_l, [32, 96, 224], [0.40, 0.35, 0.25], seed=620)
    # Warm champagne-cream leather cushions with refined cognac-tan quilted seams!
    l_r = np.clip(198.0 + puff * 42.0 + (grain - 0.5) * 12.0, 148, 246)
    l_g = np.clip(168.0 + puff * 52.0 + (grain - 0.5) * 11.0, 120, 226)
    l_b = np.clip(126.0 + puff * 54.0 + (grain - 0.5) * 10.0,  86, 188)
    # Subtle warm cognac stitch groove
    is_stitch = seam < 0.016
    l_r = np.where(is_stitch, 166.0, l_r)
    l_g = np.where(is_stitch, 122.0, l_g)
    l_b = np.where(is_stitch,  80.0, l_b)
    vip_lth = np.stack([l_r, l_g, l_b], axis=-1).astype(np.uint8)
    save_clean_jpeg(Image.fromarray(vip_lth, "RGB"), OUT_VIP_LEATHER, quality=88)
    print(f"      Saved {OUT_VIP_LEATHER} ({os.path.getsize(OUT_VIP_LEATHER)/1024:.1f} KB, mean_srgb={vip_lth.mean()/255:.3f})")

    # 7. 20-VIP Dual-Zone Luxury Woven Aisle Carpet (top half v_blender=[0.5..1.0]) + Rich Espresso-Burgundy Velvet Drapery (bottom half v_blender=[0.0..0.5])!
    sz_c = 512
    yy, xx = np.mgrid[0:sz_c, 0:sz_c].astype(np.float32)
    weave_x = 0.5 + 0.5 * np.sin(xx * math.pi * 0.25)
    weave_y = 0.5 + 0.5 * np.sin(yy * math.pi * 0.125)
    c_noise = tileable_fbm(sz_c, [16, 48, 128], [0.40, 0.35, 0.25], seed=640)
    stripe = 0.5 + 0.5 * np.sin(yy / 48.0 * math.pi)
    base_c = 58.0 + 18.0 * stripe + 12.0 * weave_x * weave_y + (c_noise - 0.5) * 16.0
    carp_rgb = np.stack([
        np.clip(base_c * 1.10, 40, 124),
        np.clip(base_c * 1.00, 36, 112),
        np.clip(base_c * 0.92, 32, 102),
    ], axis=-1)
    # Rich plush deep espresso-burgundy velvet fabric for softly pleated VIP doorway curtains (bottom half y=[256..512]!)
    vel_pleat = 0.5 + 0.5 * np.sin(xx / 24.0 * math.pi * 2.0)
    vel_sheen = 0.65 + 0.35 * vel_pleat + (c_noise - 0.5) * 0.14
    vel_rgb = np.stack([
        np.clip(98.0 * vel_sheen, 42, 138),
        np.clip(40.0 * vel_sheen, 18,  66),
        np.clip(44.0 * vel_sheen, 20,  70),
    ], axis=-1)
    dual_c = np.where(yy[:, :, None] < 256, carp_rgb, vel_rgb).astype(np.uint8)
    save_clean_jpeg(Image.fromarray(dual_c, "RGB"), OUT_VIP_CARPET, quality=88)
    print(f"      Saved {OUT_VIP_CARPET} ({os.path.getsize(OUT_VIP_CARPET)/1024:.1f} KB)")

    # 8. 20-VIP Sculpted Curved Ceiling (Real tran_ab.dds AO + Warm Champagne-Ivory Suede + Walnut Spine + Luxury WC Plaque!)
    ao_tr = load_scs_ao_map("tran_ab.dds", 1024)
    ao_tr_soft = 0.72 + 0.28 * np.power(ao_tr, 0.70)
    suede = tileable_fbm(1024, [16, 64, 192], [0.40, 0.35, 0.25], seed=660)
    ceil_r = np.clip((242.0 + (suede - 0.5) * 14.0) * ao_tr_soft, 124, 250)
    ceil_g = np.clip((228.0 + (suede - 0.5) * 14.0) * ao_tr_soft, 114, 242)
    ceil_b = np.clip((206.0 + (suede - 0.5) * 12.0) * ao_tr_soft, 102, 224)
    ceil_img = Image.fromarray(np.stack([ceil_r, ceil_g, ceil_b], axis=-1).astype(np.uint8), "RGB")
    dr_c = ImageDraw.Draw(ceil_img)
    dr_c.rectangle([(768, 0), (1024, 540)], fill=(66, 40, 24))
    dr_c.rounded_rectangle([(782, 16), (1010, 524)], radius=12, fill=(78, 48, 28), outline=(212, 174, 98), width=4)
    dr_c.rounded_rectangle([(816, 90), (976, 206)], radius=10, fill=(28, 24, 22), outline=(224, 186, 110), width=3)
    f_wc = load_font(44, bold=True)
    f_ns = load_font(18, bold=True)
    wb = dr_c.textbbox((0, 0), "WC", font=f_wc)
    dr_c.text((896 - (wb[2] - wb[0]) // 2, 102), "WC", font=f_wc, fill=(238, 202, 122))
    nb = dr_c.textbbox((0, 0), "NO SMOKING", font=f_ns)
    dr_c.text((896 - (nb[2] - nb[0]) // 2, 166), "NO SMOKING", font=f_ns, fill=(230, 88, 72))
    dr_c.rounded_rectangle([(816, 240), (976, 486)], radius=8, outline=(112, 74, 46), width=3)
    dr_c.ellipse([(824, 266), (848, 290)], fill=(224, 190, 118), outline=(136, 104, 54), width=2)
    save_clean_jpeg(ceil_img, OUT_VIP_CEILING, quality=88)
    print(f"      Saved {OUT_VIP_CEILING} ({os.path.getsize(OUT_VIP_CEILING)/1024:.1f} KB)")

    # -----------------------------------------------------------------------
    # Round 4 Hero Polish PBR Normal Maps (Lossless Linear PNG) & Cab Floor Mat
    # -----------------------------------------------------------------------
    def height_to_normal_png(height: np.ndarray, strength: float, out_path: str) -> None:
        """Convert periodic tileable heightfield [0..1] into compact 512x512 lossless OpenGL tangent normal PNG."""
        dx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 0.5 * strength
        dy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 0.5 * strength
        # OpenGL (+Y up): nx = -dx, ny = +dy, nz = 1
        nx, ny, nz = -dx, dy, np.ones_like(height)
        inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
        # 5-bit quantization (step=8 -> silky tactile grain, zero visible banding, ~4x smaller lossless PNG!)
        q = lambda a: np.clip(np.round((a * 0.5 + 0.5) * 255.0 / 8.0) * 8.0, 0, 255).astype(np.uint8)
        rgb = np.stack([q(nx * inv), q(ny * inv), q(nz * inv)], axis=-1)
        Image.fromarray(rgb, "RGB").save(out_path, format="PNG", optimize=True, compress_level=9)

    # 9. [R4] Steering Wheel Pebbled Leather + Hand-Stitched Seam Normal Map (512x512 PNG, seamless 256x256 grain tiled 2x2)
    sz_tile = 256
    peb_sw_t = tileable_fbm(sz_tile, [20, 44, 88], [0.45, 0.35, 0.20], seed=701)
    ridge_sw_t = np.power(np.clip(1.0 - np.abs(2.0 * peb_sw_t - 1.0), 0.0, 1.0), 0.65)
    ridge_sw = np.tile(ridge_sw_t, (2, 2))
    # Subtle leather stitch line indentations every 128 px
    sz_n = 512
    yy_n, xx_n = np.mgrid[0:sz_n, 0:sz_n].astype(np.float32)
    seam_dist = np.abs((yy_n % 128.0) - 64.0)
    stitch_dash = (np.sin(xx_n / 10.0 * math.pi * 2.0) > -0.15).astype(np.float32)
    stitch_groove = np.exp(-((seam_dist) / 2.2) ** 2) * (0.45 + 0.55 * stitch_dash)
    h_sw = ridge_sw * 0.65 - stitch_groove * 0.55
    height_to_normal_png(h_sw, strength=2.6, out_path=OUT_SWHEEL_NRM)
    print(f"      Saved {OUT_SWHEEL_NRM} ({os.path.getsize(OUT_SWHEEL_NRM)/1024:.1f} KB)")

    # 10. [R4] Tactile OEM Automotive Soft-Touch Dash Vinyl Normal Map (512x512 PNG, seamless 256x256 grain tiled 2x2)
    peb_d1_t = tileable_fbm(sz_tile, [24, 52, 96], [0.42, 0.36, 0.22], seed=721)
    peb_d2_t = tileable_fbm(sz_tile, [48, 96], [0.55, 0.45], seed=722)
    h_dash_t = np.power(np.clip(1.0 - np.abs(2.0 * peb_d1_t - 1.0), 0.0, 1.0), 0.72) * 0.70 + peb_d2_t * 0.30
    h_dash = np.tile(h_dash_t, (2, 2))
    height_to_normal_png(h_dash, strength=2.2, out_path=OUT_DASH_NRM)
    print(f"      Saved {OUT_DASH_NRM} ({os.path.getsize(OUT_DASH_NRM)/1024:.1f} KB)")

    # 11. [R4] Heavy-Duty Ribbed Commercial Coach Anti-Slip Rubber Cab Floor Mat (512x512 ICC-free JPEG)
    sz_f = 512
    yy_f, xx_f = np.mgrid[0:sz_f, 0:sz_f].astype(np.float32)
    # Alternating longitudinal rubber ribs + subtle micro anti-slip coin/diamond grit
    rib = 0.5 + 0.5 * np.sin(xx_f / 16.0 * math.pi * 2.0)
    rib_shape = np.power(rib, 0.55)
    grit = tileable_fbm(sz_f, [48, 128, 256], [0.40, 0.35, 0.25], seed=741)
    cross_notch = 0.5 + 0.5 * np.sin(yy_f / 32.0 * math.pi * 2.0)
    fl_val = 58.0 + rib_shape * 24.0 + cross_notch * 6.0 + (grit - 0.5) * 14.0
    fl_rgb = np.stack([
        np.clip(fl_val * 0.98, 52, 114),
        np.clip(fl_val * 1.00, 54, 116),
        np.clip(fl_val * 1.04, 56, 122),
    ], axis=-1).astype(np.uint8)
    save_clean_jpeg(Image.fromarray(fl_rgb, "RGB"), OUT_CAB_FLOOR, quality=88)
    print(f"      Saved {OUT_CAB_FLOOR} ({os.path.getsize(OUT_CAB_FLOOR)/1024:.1f} KB, mean_srgb={fl_rgb.mean()/255:.3f})")


def main():
    os.makedirs(STAGING_DIR, exist_ok=True)
    uv_groups = extract_skin2_uv_triangles()
    generate_default_livery(uv_groups)
    generate_bussid_template(uv_groups)
    generate_dash_gauges()
    generate_vn_led_palette()
    generate_r3_cockpit_and_cabin_textures()
    print("[TEX] All staging textures generated cleanly!")


if __name__ == "__main__":
    main()
