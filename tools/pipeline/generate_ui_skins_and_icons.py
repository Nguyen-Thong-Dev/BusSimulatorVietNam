#!/usr/bin/env python3
"""Generates Commercial-Grade 4x Supersampled 9-Slice Sculpted UI Skins & Solid-Fill HD Icon Atlas
for Bus Simulator Viet Nam (v0.1.18 — Mobile UI/UX Pro Redesign, 0-Emoji Compliant).

Outputs (all compress/mode=0 lossless RGBA, total < 350 KB):
  - assets/textures/ui/skins/*.png (sculpted 9-slice panels, satin-metal gradient buttons,
    soft borderless HUD glass discs, frosted pedal pads, sleek tabs, modern Toggle Switch track/knob)
  - assets/textures/ui/hud_icons_atlas.png (1024x640 = 8x5 grid of 128x128 4x-supersampled solid-fill icons)
"""

import math
import os
from PIL import Image, ImageDraw, ImageFilter

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SKINS_DIR = os.path.join(REPO_ROOT, "assets", "textures", "ui", "skins")
ATLAS_PATH = os.path.join(REPO_ROOT, "assets", "textures", "ui", "hud_icons_atlas.png")

SS = 4  # 4x supersampling for Retina-crisp anti-aliasing


def _lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def _lerp_rgb(c0: tuple, c1: tuple, t: float) -> tuple:
    return (
        int(round(_lerp(c0[0], c1[0], t))),
        int(round(_lerp(c0[1], c1[1], t))),
        int(round(_lerp(c0[2], c1[2], t))),
    )


def _make_rounded_mask(w: int, h: int, r: int) -> Image.Image:
    m = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(m)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=r, fill=255)
    return m


def _render_sculpted_9slice(
    filename: str,
    size: tuple,
    radius: int,
    top_col: tuple,
    mid_col: tuple,
    bot_col: tuple,
    alpha: int = 248,
    top_highlight: tuple = (255, 255, 255, 72),
    border_col: tuple = (255, 255, 255, 34),
    bottom_lip_col: tuple = (0, 0, 0, 110),
    shadow_pad: int = 4,
    shadow_alpha: int = 96,
    gloss_band: bool = True,
    flat_bottom: bool = False,
) -> None:
    """Renders a 4x-supersampled 9-slice sculpted satin-metal/glass game UI skin."""
    W, H = size
    SW, SH = W * SS, H * SS
    pad = shadow_pad * SS
    bw, bh = SW - pad * 2, SH - pad * 2
    rad = radius * SS

    canvas = Image.new("RGBA", (SW, SH), (0, 0, 0, 0))

    # 1. Soft drop shadow underneath
    if shadow_pad > 0 and shadow_alpha > 0:
        sh_img = Image.new("RGBA", (SW, SH), (0, 0, 0, 0))
        sd = ImageDraw.Draw(sh_img)
        sy_off = int(1.6 * SS)
        sd.rounded_rectangle(
            [pad, pad + sy_off, pad + bw - 1, min(SH - 1, pad + bh - 1 + sy_off)],
            radius=rad,
            fill=(0, 0, 0, shadow_alpha),
        )
        sh_img = sh_img.filter(ImageFilter.GaussianBlur(radius=shadow_pad * SS * 0.55))
        canvas.alpha_composite(sh_img)

    # 2. Vertical satin 3-stop gradient body
    grad = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    px = grad.load()
    for y in range(bh):
        t = y / max(1, bh - 1)
        if t < 0.45:
            rgb = _lerp_rgb(top_col, mid_col, t / 0.45)
        else:
            rgb = _lerp_rgb(mid_col, bot_col, (t - 0.45) / 0.55)
        # Subtle top satin gloss sheen (commercial mobile game polish, NOT loud plastic)
        if gloss_band and t < 0.44:
            g_boost = (1.0 - t / 0.44) * 14.0
            rgb = (
                min(255, int(rgb[0] + g_boost)),
                min(255, int(rgb[1] + g_boost)),
                min(255, int(rgb[2] + g_boost)),
            )
        row_col = (rgb[0], rgb[1], rgb[2], alpha)
        for x in range(bw):
            px[x, y] = row_col

    # Mask rounded corners (or top-only rounded for tabs)
    mask = Image.new("L", (bw, bh), 0)
    md = ImageDraw.Draw(mask)
    if flat_bottom:
        md.rounded_rectangle([0, 0, bw - 1, bh + rad], radius=rad, fill=255)
        md.rectangle([0, bh - 1, bw - 1, bh - 1], fill=255)
    else:
        md.rounded_rectangle([0, 0, bw - 1, bh - 1], radius=rad, fill=255)

    body = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    body.paste(grad, (0, 0), mask)

    # 3. Inner bottom bevel lip (subtle 3D weight)
    if bottom_lip_col[3] > 0 and not flat_bottom:
        lip_h = max(SS * 2, int(2.5 * SS))
        lip = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
        ld = ImageDraw.Draw(lip)
        ld.rectangle([0, bh - lip_h, bw - 1, bh - 1], fill=bottom_lip_col)
        lip_masked = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
        lip_masked.paste(lip, (0, 0), mask)
        body.alpha_composite(lip_masked)

    # 4. Crisp 1px top specular highlight hairline
    if top_highlight[3] > 0:
        hl = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
        hd = ImageDraw.Draw(hl)
        inset = SS
        hd.rounded_rectangle(
            [inset, inset, bw - 1 - inset, bh - 1 - inset],
            radius=max(SS, rad - inset),
            outline=top_highlight,
            width=max(1, int(1.1 * SS)),
        )
        # Keep highlight strongest across upper 40%
        hl_px = hl.load()
        for y in range(bh):
            t = y / max(1, bh - 1)
            fade = max(0.0, 1.0 - (t / 0.36)) if t < 0.36 else 0.0
            if fade < 1.0:
                for x in range(bw):
                    r_, g_, b_, a_ = hl_px[x, y]
                    if a_ > 0:
                        hl_px[x, y] = (r_, g_, b_, int(a_ * fade))
        body.alpha_composite(hl)

    # 5. Subtle outer hairline rim
    if border_col[3] > 0:
        bd = ImageDraw.Draw(body)
        if flat_bottom:
            bd.rounded_rectangle([0, 0, bw - 1, bh + rad], radius=rad, outline=border_col, width=SS)
        else:
            bd.rounded_rectangle([0, 0, bw - 1, bh - 1], radius=rad, outline=border_col, width=SS)

    canvas.alpha_composite(body, (pad, pad))
    out = canvas.resize((W, H), Image.Resampling.LANCZOS)
    out.save(os.path.join(SKINS_DIR, filename), "PNG", optimize=True)


def _render_hud_disc(
    filename: str,
    size: int,
    center_rgb: tuple,
    edge_rgb: tuple,
    alpha: int,
    rim_rgba: tuple,
    glow_rgba: tuple = (0, 0, 0, 0),
) -> None:
    """Renders a silky borderless translucent circular HUD glass disc (BUSSID x ToE3 craft)."""
    S = size * SS
    cx = cy = S * 0.5
    max_r = S * 0.44
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))

    if glow_rgba[3] > 0:
        g = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        gd = ImageDraw.Draw(g)
        gr = int(S * 0.46)
        gd.ellipse([cx - gr, cy - gr, cx + gr, cy + gr], fill=glow_rgba)
        g = g.filter(ImageFilter.GaussianBlur(radius=3.5 * SS))
        img.alpha_composite(g)

    disc = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    px = disc.load()
    for y in range(S):
        dy = (y + 0.5) - cy
        for x in range(S):
            dx = (x + 0.5) - cx
            dist = math.hypot(dx, dy)
            if dist <= max_r + SS:
                rn = min(1.0, dist / max_r)
                # Vertical subtle top specular sheen
                yn = max(0.0, min(1.0, (y - (cy - max_r)) / (2.0 * max_r)))
                rgb = _lerp_rgb(center_rgb, edge_rgb, rn * 0.72 + yn * 0.28)
                if yn < 0.35:
                    boost = (1.0 - yn / 0.35) * (1.0 - rn * 0.6) * 18.0
                    rgb = (min(255, int(rgb[0] + boost)), min(255, int(rgb[1] + boost)), min(255, int(rgb[2] + boost)))
                # Anti-aliased soft outer edge
                edge_a = 1.0 if dist <= max_r - SS * 0.6 else max(0.0, (max_r + SS * 0.6 - dist) / (SS * 1.2))
                px[x, y] = (rgb[0], rgb[1], rgb[2], int(round(alpha * edge_a)))
    img.alpha_composite(disc)

    if rim_rgba[3] > 0:
        d = ImageDraw.Draw(img)
        rr = max_r - SS * 0.6
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=rim_rgba, width=max(1, int(1.2 * SS)))

    out = img.resize((size, size), Image.Resampling.LANCZOS)
    out.save(os.path.join(SKINS_DIR, filename), "PNG", optimize=True)


def _render_toggle_knob(filename: str, size: int = 44) -> None:
    S = size * SS
    cx = cy = S * 0.5
    r = S * 0.39
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    sh = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    sd.ellipse([cx - r, cy - r + 1.5 * SS, cx + r, cy + r + 1.5 * SS], fill=(0, 0, 0, 120))
    sh = sh.filter(ImageFilter.GaussianBlur(radius=2.2 * SS))
    img.alpha_composite(sh)

    knob = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    px = knob.load()
    for y in range(S):
        for x in range(S):
            dist = math.hypot((x + 0.5) - cx, (y + 0.5) - cy)
            if dist <= r:
                yn = max(0.0, min(1.0, (y - (cy - r)) / (2.0 * r)))
                rgb = _lerp_rgb((252, 253, 255), (206, 212, 222), yn)
                px[x, y] = (rgb[0], rgb[1], rgb[2], 255)
    img.alpha_composite(knob)
    out = img.resize((size, size), Image.Resampling.LANCZOS)
    out.save(os.path.join(SKINS_DIR, filename), "PNG", optimize=True)


def generate_all_skins() -> None:
    os.makedirs(SKINS_DIR, exist_ok=True)
    # Panels & chrome
    _render_sculpted_9slice(
        "skin_panel_matte.png", (96, 96), 14,
        (36, 40, 48), (26, 29, 35), (20, 22, 27),
        alpha=246, top_highlight=(255, 255, 255, 38),
        border_col=(110, 118, 132, 72), bottom_lip_col=(0, 0, 0, 75),
        shadow_pad=6, shadow_alpha=110, gloss_band=False,
    )
    _render_sculpted_9slice(
        "skin_panel_sidebar.png", (96, 96), 14,
        (28, 31, 38), (22, 25, 31), (16, 18, 23),
        alpha=236, top_highlight=(255, 255, 255, 30),
        border_col=(135, 145, 160, 56), bottom_lip_col=(0, 0, 0, 70),
        shadow_pad=6, shadow_alpha=115, gloss_band=False,
    )
    _render_sculpted_9slice(
        "skin_panel_inset.png", (72, 72), 10,
        (16, 18, 22), (20, 23, 28), (24, 27, 33),
        alpha=235, top_highlight=(0, 0, 0, 95),
        border_col=(85, 92, 106, 55), bottom_lip_col=(255, 255, 255, 22),
        shadow_pad=2, shadow_alpha=0, gloss_band=False,
    )
    _render_sculpted_9slice(
        "skin_topbar.png", (64, 64), 0,
        (34, 38, 46), (25, 28, 34), (18, 20, 25),
        alpha=242, top_highlight=(255, 255, 255, 26),
        border_col=(0, 0, 0, 0), bottom_lip_col=(240, 134, 14, 150),
        shadow_pad=0, shadow_alpha=0, gloss_band=False,
    )

    # Sculpted buttons (satin metallic gradient + crisp specular top lip)
    _render_sculpted_9slice(
        "skin_btn_steel.png", (80, 56), 10,
        (68, 74, 86), (52, 57, 67), (38, 42, 50),
        alpha=248, top_highlight=(255, 255, 255, 62),
        border_col=(128, 138, 154, 72), bottom_lip_col=(0, 0, 0, 115),
        shadow_pad=3, shadow_alpha=85,
    )
    _render_sculpted_9slice(
        "skin_btn_steel_hover.png", (80, 56), 10,
        (84, 92, 106), (66, 72, 84), (48, 53, 62),
        alpha=252, top_highlight=(255, 255, 255, 86),
        border_col=(170, 182, 202, 95), bottom_lip_col=(0, 0, 0, 105),
        shadow_pad=3, shadow_alpha=90,
    )
    _render_sculpted_9slice(
        "skin_btn_steel_pressed.png", (80, 56), 10,
        (42, 46, 54), (36, 40, 48), (46, 50, 58),
        alpha=252, top_highlight=(0, 0, 0, 80),
        border_col=(110, 120, 136, 70), bottom_lip_col=(255, 255, 255, 25),
        shadow_pad=3, shadow_alpha=40, gloss_band=False,
    )
    _render_sculpted_9slice(
        "skin_btn_amber.png", (80, 56), 10,
        (255, 166, 36), (240, 130, 8), (196, 92, 2),
        alpha=255, top_highlight=(255, 240, 195, 125),
        border_col=(255, 198, 92, 120), bottom_lip_col=(118, 48, 0, 155),
        shadow_pad=3, shadow_alpha=105,
    )
    _render_sculpted_9slice(
        "skin_btn_amber_hover.png", (80, 56), 10,
        (255, 184, 62), (252, 148, 22), (214, 106, 8),
        alpha=255, top_highlight=(255, 248, 215, 155),
        border_col=(255, 218, 128, 150), bottom_lip_col=(128, 54, 0, 140),
        shadow_pad=3, shadow_alpha=115,
    )
    _render_sculpted_9slice(
        "skin_btn_emerald.png", (80, 56), 10,
        (44, 178, 72), (28, 142, 52), (18, 98, 36),
        alpha=255, top_highlight=(195, 255, 205, 115),
        border_col=(104, 228, 126, 110), bottom_lip_col=(8, 56, 18, 155),
        shadow_pad=3, shadow_alpha=105,
    )
    _render_sculpted_9slice(
        "skin_btn_emerald_hover.png", (80, 56), 10,
        (58, 198, 86), (38, 160, 64), (24, 114, 44),
        alpha=255, top_highlight=(215, 255, 224, 145),
        border_col=(135, 242, 152, 140), bottom_lip_col=(10, 62, 20, 140),
        shadow_pad=3, shadow_alpha=115,
    )
    _render_sculpted_9slice(
        "skin_btn_cobalt.png", (80, 56), 10,
        (36, 124, 212), (22, 92, 168), (14, 64, 124),
        alpha=250, top_highlight=(185, 224, 255, 100),
        border_col=(92, 168, 242, 98), bottom_lip_col=(6, 34, 76, 150),
        shadow_pad=3, shadow_alpha=95,
    )
    _render_sculpted_9slice(
        "skin_btn_violet.png", (80, 56), 10,
        (132, 62, 206), (98, 38, 162), (68, 22, 118),
        alpha=250, top_highlight=(224, 195, 255, 98),
        border_col=(172, 118, 238, 95), bottom_lip_col=(36, 10, 68, 150),
        shadow_pad=3, shadow_alpha=95,
    )
    _render_sculpted_9slice(
        "skin_btn_magenta.png", (80, 56), 10,
        (178, 50, 146), (138, 30, 112), (96, 18, 78),
        alpha=250, top_highlight=(255, 198, 240, 96),
        border_col=(218, 108, 190, 92), bottom_lip_col=(54, 8, 44, 150),
        shadow_pad=3, shadow_alpha=95,
    )
    _render_sculpted_9slice(
        "skin_btn_crimson.png", (80, 56), 10,
        (224, 52, 58), (186, 30, 36), (138, 18, 24),
        alpha=255, top_highlight=(255, 204, 206, 115),
        border_col=(250, 108, 112, 110), bottom_lip_col=(82, 8, 12, 155),
        shadow_pad=3, shadow_alpha=100,
    )
    _render_sculpted_9slice(
        "skin_btn_crimson_hover.png", (80, 56), 10,
        (242, 68, 74), (206, 40, 46), (156, 24, 30),
        alpha=255, top_highlight=(255, 224, 226, 140),
        border_col=(255, 136, 140, 135), bottom_lip_col=(90, 10, 14, 140),
        shadow_pad=3, shadow_alpha=110,
    )

    # Tabs (flat bottom resting cleanly on the accent hairline)
    _render_sculpted_9slice(
        "skin_tab_active.png", (76, 44), 9,
        (255, 162, 30), (238, 128, 6), (204, 100, 4),
        alpha=255, top_highlight=(255, 240, 198, 120),
        border_col=(255, 196, 88, 110), bottom_lip_col=(0, 0, 0, 0),
        shadow_pad=2, shadow_alpha=60, flat_bottom=True,
    )
    _render_sculpted_9slice(
        "skin_tab_inactive.png", (76, 44), 9,
        (52, 56, 66), (40, 44, 52), (32, 35, 42),
        alpha=240, top_highlight=(255, 255, 255, 36),
        border_col=(96, 104, 118, 60), bottom_lip_col=(0, 0, 0, 0),
        shadow_pad=2, shadow_alpha=0, flat_bottom=True,
    )

    # Toggle switch tracks & circular knob
    _render_sculpted_9slice(
        "skin_toggle_off.png", (76, 40), 20,
        (36, 40, 48), (46, 51, 60), (54, 60, 70),
        alpha=250, top_highlight=(0, 0, 0, 90),
        border_col=(110, 118, 134, 80), bottom_lip_col=(255, 255, 255, 25),
        shadow_pad=2, shadow_alpha=0, gloss_band=False,
    )
    _render_sculpted_9slice(
        "skin_toggle_on.png", (76, 40), 20,
        (248, 152, 22), (232, 124, 6), (204, 96, 2),
        alpha=255, top_highlight=(255, 232, 180, 105),
        border_col=(255, 194, 88, 115), bottom_lip_col=(120, 48, 0, 110),
        shadow_pad=2, shadow_alpha=50,
    )
    _render_toggle_knob("skin_toggle_knob.png", 44)

    # HUD soft borderless glass discs & frosted pedal pads (BUSSID x ToE3)
    _render_hud_disc(
        "skin_hud_disc.png", 96,
        (36, 40, 48), (18, 21, 26), 148,
        rim_rgba=(255, 255, 255, 34),
    )
    _render_hud_disc(
        "skin_hud_disc_active.png", 96,
        (255, 162, 28), (218, 108, 4), 228,
        rim_rgba=(255, 230, 165, 120),
        glow_rgba=(255, 145, 12, 95),
    )
    _render_hud_disc(
        "skin_hud_disc_danger.png", 96,
        (232, 54, 58), (176, 22, 28), 232,
        rim_rgba=(255, 196, 198, 120),
        glow_rgba=(232, 42, 48, 95),
    )
    _render_sculpted_9slice(
        "skin_hud_pedal_pad.png", (96, 120), 16,
        (46, 50, 58), (30, 34, 40), (20, 23, 28),
        alpha=146, top_highlight=(255, 255, 255, 42),
        border_col=(255, 255, 255, 30), bottom_lip_col=(0, 0, 0, 55),
        shadow_pad=4, shadow_alpha=68, gloss_band=False,
    )
    _render_sculpted_9slice(
        "skin_hud_glass_card.png", (96, 72), 12,
        (30, 34, 42), (20, 23, 29), (14, 16, 21),
        alpha=168, top_highlight=(255, 255, 255, 32),
        border_col=(255, 255, 255, 26), bottom_lip_col=(0, 0, 0, 45),
        shadow_pad=4, shadow_alpha=68, gloss_band=False,
    )
    print(f"Generated {len(os.listdir(SKINS_DIR))} 9-slice UI skin PNGs in {SKINS_DIR}")


# =============================================================================
# 4x Supersampled Solid-Fill HD Game Icon Atlas (8 cols x 5 rows = 40 icons)
# Cell = 128x128 (drawn at 512x512 then LANCZOS downsampled) -> 1024x640 RGBA
# =============================================================================
ICON_GRID = [
    # Row 0 (0..7)
    "pause", "eye_open", "eye_slash", "headlight", "high_beam", "hazard", "horn", "camera",
    # Row 1 (8..15)
    "parking_brake", "wiper", "retarder", "door_front", "luggage", "kneel", "more_dots", "rescue",
    # Row 2 (16..23)
    "mirror", "cabin_led", "telemetry", "turn_left", "turn_right", "grid_drawer", "zoom_in", "zoom_out",
    # Row 3 (24..31)
    "wheel", "gyro", "arrows_lr", "settings", "garage_wrench", "play_drive", "trophy", "gift",
    # Row 4 (32..39)
    "edit_pencil", "exit_x", "fuel", "air_gauge", "career_brief", "tour_route", "multiplayer", "driver_user",
]


def _draw_solid_icon(name: str) -> Image.Image:
    S = 512
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    W = (255, 255, 255, 255)
    T = (0, 0, 0, 0)
    cx, cy = 256, 256

    if name == "pause":
        d.rounded_rectangle([136, 108, 218, 404], radius=24, fill=W)
        d.rounded_rectangle([294, 108, 376, 404], radius=24, fill=W)

    elif name in ("eye_open", "eye_slash"):
        # Bold stylized eye silhouette using intersecting arcs/polygon
        pts_top = []
        pts_bot = []
        for i in range(25):
            t = i / 24.0
            x = 76 + t * 360
            arch = math.sin(t * math.pi) * 126
            pts_top.append((x, cy - arch))
            pts_bot.append((x, cy + arch))
        d.polygon(pts_top + list(reversed(pts_bot)), fill=W)
        # Cut out inner pupil ring so it reads crisp like BUSSID
        d.ellipse([cx - 86, cy - 86, cx + 86, cy + 86], fill=T)
        d.ellipse([cx - 48, cy - 48, cx + 48, cy + 48], fill=W)
        if name == "eye_slash":
            # Clean diagonal erase + thick white slash bar
            d.line([(96, 412), (416, 96)], fill=T, width=68)
            d.line([(104, 408), (408, 104)], fill=W, width=36)
            d.ellipse([104 - 18, 408 - 18, 104 + 18, 408 + 18], fill=W)
            d.ellipse([408 - 18, 104 - 18, 408 + 18, 104 + 18], fill=W)

    elif name in ("headlight", "high_beam"):
        # Solid D-shaped headlamp shell on right + thick crisp beams on left
        d.pieslice([210, 126, 434, 386], start=-90, end=90, fill=W)
        d.rounded_rectangle([264, 126, 336, 386], radius=16, fill=W)
        d.pieslice([248, 162, 396, 350], start=-90, end=90, fill=T)
        # Re-fill inner solid crescent for bold game look
        d.pieslice([224, 130, 428, 382], start=-90, end=90, fill=W)
        d.rectangle([268, 130, 326, 382], fill=W)
        # Thick rounded beam bars
        n_rays = 4 if name == "high_beam" else 3
        for idx in range(n_rays):
            frac = (idx / (n_rays - 1)) * 2.0 - 1.0
            y0 = int(cy + frac * 90)
            dy = 0 if name == "high_beam" else 56
            d.line([(230, y0), (88, y0 + dy)], fill=W, width=28)
            d.ellipse([88 - 14, y0 + dy - 14, 88 + 14, y0 + dy + 14], fill=W)
            d.ellipse([230 - 14, y0 - 14, 230 + 14, y0 + 14], fill=W)

    elif name == "hazard":
        # Double concentric bold hazard triangle
        outer = [(256, 86), (434, 398), (78, 398)]
        d.polygon(outer, fill=W)
        d.polygon([(256, 154), (376, 364), (136, 364)], fill=T)
        d.polygon([(256, 200), (336, 340), (176, 340)], fill=W)
        d.polygon([(256, 250), (296, 320), (216, 320)], fill=T)

    elif name == "horn":
        # Bold solid speaker/air-horn + 2 sound waves
        d.rounded_rectangle([84, 198, 164, 314], radius=18, fill=W)
        d.polygon([(148, 200), (274, 114), (274, 398), (148, 312)], fill=W)
        d.arc([246, 152, 368, 360], start=-52, end=52, fill=W, width=30)
        d.arc([284, 106, 444, 406], start=-54, end=54, fill=W, width=30)

    elif name == "camera":
        # Solid video/camera body (BUSSID style)
        d.rounded_rectangle([84, 166, 428, 386], radius=38, fill=W)
        d.polygon([(176, 174), (206, 118), (306, 118), (336, 174)], fill=W)
        d.ellipse([cx - 78, cy + 20 - 78, cx + 78, cy + 20 + 78], fill=T)
        d.ellipse([cx - 46, cy + 20 - 46, cx + 46, cy + 20 + 46], fill=W)
        d.ellipse([362, 194, 396, 228], fill=T)

    elif name == "parking_brake":
        # ISO (!)/(P) bold parking brake icon
        d.ellipse([116, 116, 396, 396], outline=W, width=34)
        d.arc([58, 78, 454, 434], start=138, end=222, fill=W, width=34)
        d.arc([58, 78, 454, 434], start=-42, end=42, fill=W, width=34)
        # Bold exclamation bar + dot inside
        d.rounded_rectangle([236, 164, 276, 286], radius=14, fill=W)
        d.ellipse([232, 306, 280, 354], fill=W)

    elif name == "wiper":
        # Bold windshield fan + wiper blade
        d.arc([68, 116, 444, 492], start=212, end=328, fill=W, width=34)
        d.line([(106, 212), (168, 344)], fill=W, width=30)
        d.line([(406, 212), (344, 344)], fill=W, width=30)
        d.arc([148, 290, 364, 444], start=220, end=320, fill=W, width=30)
        d.line([(256, 376), (344, 162)], fill=W, width=32)
        d.ellipse([226, 346, 286, 406], fill=W)

    elif name == "retarder":
        # Bold tachometer/exhaust brake gauge + sweeping needle
        d.arc([84, 102, 428, 446], start=150, end=390, fill=W, width=36)
        for deg in (-125, -75, -25, 25, 75, 125):
            rad = math.radians(deg - 90)
            p0 = (cx + math.cos(rad) * 116, cy + 18 + math.sin(rad) * 116)
            p1 = (cx + math.cos(rad) * 144, cy + 18 + math.sin(rad) * 144)
            d.line([p0, p1], fill=W, width=20)
        d.polygon([(cx - 18, cy + 28), (cx + 18, cy + 28), (cx + 96, cy - 78)], fill=W)
        d.ellipse([cx - 32, cy - 14, cx + 32, cy + 50], fill=W)

    elif name == "door_front":
        # Solid bus door frame + open door leaf + entry arrow
        d.rounded_rectangle([120, 88, 392, 424], radius=24, outline=W, width=30)
        d.polygon([(146, 114), (274, 144), (274, 398), (146, 398)], fill=W)
        d.rounded_rectangle([176, 162, 244, 248], radius=10, fill=T)
        # Arrow pointing in/out
        d.polygon([(310, 232), (376, 266), (310, 300)], fill=W)

    elif name == "luggage":
        # Solid suitcase / coach baggage bay
        d.rounded_rectangle([88, 162, 424, 396], radius=32, fill=W)
        d.rounded_rectangle([182, 100, 330, 174], radius=20, outline=W, width=28)
        d.rectangle([168, 162, 200, 396], fill=T)
        d.rectangle([312, 162, 344, 396], fill=T)

    elif name == "kneel":
        # Bus silhouette + bold downward kneeling arrow
        d.rounded_rectangle([92, 102, 420, 260], radius=28, fill=W)
        d.rounded_rectangle([124, 134, 224, 198], radius=10, fill=T)
        d.rounded_rectangle([244, 134, 388, 198], radius=10, fill=T)
        d.ellipse([136, 232, 196, 292], fill=W)
        d.ellipse([316, 232, 376, 292], fill=W)
        # Down arrow
        d.rounded_rectangle([232, 294, 280, 368], radius=8, fill=W)
        d.polygon([(184, 352), (328, 352), (256, 426)], fill=W)

    elif name == "more_dots":
        for x in (132, 256, 380):
            d.ellipse([x - 42, cy - 42, x + 42, cy + 42], fill=W)

    elif name == "rescue":
        # Solid tow truck silhouette (BUSSID style)
        d.rounded_rectangle([88, 256, 346, 344], radius=16, fill=W)
        d.polygon([(304, 172), (398, 172), (428, 244), (428, 344), (304, 344)], fill=W)
        d.polygon([(332, 196), (386, 196), (404, 244), (332, 244)], fill=T)
        # Crane boom + hook
        d.line([(260, 260), (144, 134)], fill=W, width=32)
        d.line([(144, 134), (144, 220)], fill=W, width=22)
        d.arc([114, 198, 174, 254], start=0, end=220, fill=W, width=20)
        # Wheels
        d.ellipse([128, 312, 206, 390], fill=W)
        d.ellipse([150, 334, 184, 368], fill=T)
        d.ellipse([322, 312, 400, 390], fill=W)
        d.ellipse([344, 334, 378, 368], fill=T)

    elif name == "mirror":
        # Side mirror housing + mounting arm
        d.rounded_rectangle([188, 96, 376, 390], radius=48, fill=W)
        d.rounded_rectangle([222, 130, 342, 356], radius=26, fill=T)
        d.line([(244, 224), (312, 156)], fill=W, width=20)
        d.line([(256, 274), (324, 206)], fill=W, width=16)
        d.line([(188, 194), (96, 194)], fill=W, width=32)
        d.line([(96, 194), (96, 304)], fill=W, width=32)

    elif name == "cabin_led":
        # Bold solid ceiling dome light: flat ceiling mount bar + glowing dome lens + 5 downward rays
        d.rounded_rectangle([100, 100, 412, 146], radius=22, fill=W)
        d.pieslice([142, 52, 370, 288], start=0, end=180, fill=W)
        ray_ox, ray_oy = 256.0, 174.0
        for deg in (34.0, 62.0, 90.0, 118.0, 146.0):
            rad = math.radians(deg)
            ca, sa = math.cos(rad), math.sin(rad)
            x0, y0 = int(round(ray_ox + ca * 158.0)), int(round(ray_oy + sa * 158.0))
            x1, y1 = int(round(ray_ox + ca * 216.0)), int(round(ray_oy + sa * 216.0))
            d.line([(x0, y0), (x1, y1)], fill=W, width=30)
            d.ellipse([x0 - 15, y0 - 15, x0 + 15, y0 + 15], fill=W)
            d.ellipse([x1 - 15, y1 - 15, x1 + 15, y1 + 15], fill=W)

    elif name == "telemetry":
        # Crisp bar chart / ECG waveform inside rounded frame
        d.rounded_rectangle([84, 114, 428, 398], radius=34, outline=W, width=30)
        d.line([(114, 276), (178, 276), (218, 174), (272, 336), (316, 232), (354, 276), (398, 276)], fill=W, width=28, joint="curve")

    elif name in ("turn_left", "turn_right"):
        # Bold solid BUSSID turn signal arrow
        if name == "turn_left":
            pts = [(94, 256), (258, 118), (258, 194), (416, 194), (416, 318), (258, 318), (258, 394)]
        else:
            pts = [(418, 256), (254, 118), (254, 194), (96, 194), (96, 318), (254, 318), (254, 394)]
        d.polygon(pts, fill=W)

    elif name == "grid_drawer":
        for ry in (152, 256, 360):
            for rx in (152, 256, 360):
                d.rounded_rectangle([rx - 32, ry - 32, rx + 32, ry + 32], radius=12, fill=W)

    elif name == "zoom_in":
        d.rounded_rectangle([120, 228, 392, 284], radius=18, fill=W)
        d.rounded_rectangle([228, 120, 284, 392], radius=18, fill=W)

    elif name == "zoom_out":
        d.rounded_rectangle([120, 228, 392, 284], radius=18, fill=W)

    elif name == "wheel":
        d.ellipse([80, 80, 432, 432], outline=W, width=44)
        d.ellipse([cx - 54, cy - 54, cx + 54, cy + 54], fill=W)
        d.line([(106, 234), (406, 234)], fill=W, width=38)
        d.line([(cx, 266), (cx, 408)], fill=W, width=40)

    elif name == "gyro":
        # Bold phone tilt silhouette + curved arrows
        d.rounded_rectangle([144, 174, 368, 338], radius=26, outline=W, width=30)
        d.ellipse([cx - 20, cy - 20, cx + 20, cy + 20], fill=W)
        d.arc([70, 96, 442, 416], start=132, end=228, fill=W, width=28)
        d.arc([70, 96, 442, 416], start=-48, end=48, fill=W, width=28)
        d.polygon([(88, 152), (144, 148), (112, 200)], fill=W)
        d.polygon([(424, 360), (368, 364), (400, 312)], fill=W)

    elif name == "arrows_lr":
        d.polygon([(82, 256), (206, 142), (206, 206), (236, 206), (236, 306), (206, 306), (206, 370)], fill=W)
        d.polygon([(430, 256), (306, 142), (306, 206), (276, 206), (276, 306), (306, 306), (306, 370)], fill=W)

    elif name == "settings":
        # Solid 8-tooth precision gear
        for i in range(8):
            ang = math.radians(i * 45.0)
            ca, sa = math.cos(ang), math.sin(ang)
            nx, ny = -sa, ca
            p0 = (cx + ca * 116 + nx * 36, cy + sa * 116 + ny * 36)
            p1 = (cx + ca * 184 + nx * 28, cy + sa * 184 + ny * 28)
            p2 = (cx + ca * 184 - nx * 28, cy + sa * 184 - ny * 28)
            p3 = (cx + ca * 116 - nx * 36, cy + sa * 116 - ny * 36)
            d.polygon([p0, p1, p2, p3], fill=W)
        d.ellipse([cx - 134, cy - 134, cx + 134, cy + 134], fill=W)
        d.ellipse([cx - 62, cy - 62, cx + 62, cy + 62], fill=T)

    elif name == "garage_wrench":
        # Bold mechanic wrench icon
        d.line([(134, 378), (332, 180)], fill=W, width=54)
        d.ellipse([104, 348, 168, 412], fill=W)
        d.ellipse([268, 92, 424, 248], fill=W)
        d.polygon([(338, 152), (434, 92), (434, 176), (372, 206)], fill=T)

    elif name == "play_drive":
        # Crisp rounded right play triangle
        d.polygon([(146, 100), (412, 256), (146, 412)], fill=W)

    elif name == "trophy":
        d.pieslice([134, 96, 378, 316], start=0, end=180, fill=W)
        d.rectangle([134, 102, 378, 214], fill=W)
        d.arc([78, 124, 170, 248], start=90, end=270, fill=W, width=28)
        d.arc([342, 124, 434, 248], start=-90, end=90, fill=W, width=28)
        d.rectangle([230, 290, 282, 368], fill=W)
        d.rounded_rectangle([162, 356, 350, 414], radius=16, fill=W)

    elif name == "gift":
        d.rounded_rectangle([108, 214, 404, 404], radius=24, fill=W)
        d.rounded_rectangle([88, 152, 424, 214], radius=18, fill=W)
        d.rectangle([232, 152, 280, 404], fill=T)
        d.ellipse([156, 86, 256, 166], outline=W, width=26)
        d.ellipse([256, 86, 356, 166], outline=W, width=26)

    elif name == "edit_pencil":
        d.polygon([(112, 346), (336, 122), (394, 180), (170, 404)], fill=W)
        d.polygon([(104, 356), (160, 412), (86, 426)], fill=W)
        d.polygon([(356, 102), (384, 74), (442, 132), (414, 160)], fill=W)

    elif name == "exit_x":
        d.line([(126, 126), (386, 386)], fill=W, width=56)
        d.line([(386, 126), (126, 386)], fill=W, width=56)
        for px, py in ((126, 126), (386, 386), (386, 126), (126, 386)):
            d.ellipse([px - 28, py - 28, px + 28, py + 28], fill=W)

    elif name == "fuel":
        d.rounded_rectangle([108, 96, 314, 408], radius=28, fill=W)
        d.rounded_rectangle([146, 136, 276, 224], radius=14, fill=T)
        d.rounded_rectangle([84, 382, 338, 422], radius=12, fill=W)
        d.line([(314, 174), (372, 224), (372, 334), (404, 334), (404, 186), (356, 128)], fill=W, width=26, joint="curve")

    elif name == "air_gauge":
        d.ellipse([90, 90, 422, 422], outline=W, width=34)
        d.polygon([(cx - 18, cy + 20), (cx + 18, cy + 20), (cx + 84, cy - 84)], fill=W)
        d.ellipse([cx - 34, cy - 34, cx + 34, cy + 34], fill=W)

    elif name == "career_brief":
        d.rounded_rectangle([88, 166, 424, 396], radius=30, fill=W)
        d.rounded_rectangle([182, 106, 330, 178], radius=18, outline=W, width=28)
        d.rectangle([88, 252, 424, 282], fill=T)
        d.rounded_rectangle([226, 232, 286, 304], radius=10, fill=W)

    elif name == "tour_route":
        # Map pin silhouette
        d.ellipse([142, 82, 370, 310], fill=W)
        d.polygon([(156, 242), (356, 242), (256, 430)], fill=W)
        d.ellipse([202, 142, 310, 250], fill=T)

    elif name == "multiplayer":
        # Two overlapping stylized users
        d.ellipse([134, 118, 250, 234], fill=W)
        d.pieslice([82, 252, 302, 472], start=180, end=360, fill=W)
        d.ellipse([274, 142, 370, 238], fill=W)
        d.pieslice([248, 266, 434, 452], start=180, end=360, fill=W)

    elif name == "driver_user":
        d.ellipse([178, 96, 334, 252], fill=W)
        d.pieslice([104, 270, 408, 534], start=180, end=360, fill=W)
        d.rectangle([104, 402, 408, 512], fill=T)

    return im.resize((128, 128), Image.Resampling.LANCZOS)


def generate_icon_atlas() -> None:
    cols, rows = 8, 5
    cell = 128
    atlas = Image.new("RGBA", (cols * cell, rows * cell), (0, 0, 0, 0))
    for idx, name in enumerate(ICON_GRID):
        r = idx // cols
        c = idx % cols
        tile = _draw_solid_icon(name)
        atlas.paste(tile, (c * cell, r * cell), tile)
    os.makedirs(os.path.dirname(ATLAS_PATH), exist_ok=True)
    atlas.save(ATLAS_PATH, "PNG", optimize=True)
    print(f"Generated {ATLAS_PATH} ({atlas.size[0]}x{atlas.size[1]}, {len(ICON_GRID)} solid HD icons, {os.path.getsize(ATLAS_PATH)//1024} KB)")


def main() -> None:
    generate_all_skins()
    generate_icon_atlas()


if __name__ == "__main__":
    main()
