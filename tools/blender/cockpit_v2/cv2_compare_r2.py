"""Cockpit v2 round-2 compare sheets: BEFORE | R1 | R2 (system Python + Pillow, not Blender).

Usage: python tools/blender/cockpit_v2/cv2_compare_r2.py
Reads renders/before_<shot>.png, after_<shot>.png (round 1), after_r2_<shot>.png.
Writes renders/compare_r2.png (6 rows, third-res) and compare_r2_01.png (1P day, full-res crop rows).
"""
import os

from PIL import Image, ImageDraw

R = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "_staging", "cockpit_v2", "renders"))
SHOTS = ["01_1p_fov52_day", "02_1p_fov52_night", "03_wheel_closeup", "04_driver_seat",
         "05_left_apillar_console", "06_cluster_closeup"]


def _label(im, text):
    d = ImageDraw.Draw(im)
    d.rectangle([6, 6, 6 + 7 * len(text) + 10, 24], fill=(0, 0, 0))
    d.text((11, 9), text, fill=(255, 255, 255))
    return im


def row(shot, scale):
    tiles = []
    for pre, tag in (("before_", "BEFORE"), ("after_", "R1"), ("after_r2_", "R2")):
        p = os.path.join(R, f"{pre}{shot}.png")
        im = Image.open(p).convert("RGB") if os.path.exists(p) else Image.new("RGB", (1280, 720), (60, 0, 0))
        if scale != 1.0:
            im = im.resize((int(im.width * scale), int(im.height * scale)), Image.LANCZOS)
        tiles.append(_label(im, f"{tag} {shot}"))
    out = Image.new("RGB", (sum(t.width for t in tiles) + 8, tiles[0].height), (40, 40, 40))
    x = 0
    for t in tiles:
        out.paste(t, (x, 0))
        x += t.width + 4
    return out


def main():
    rows = [row(s, 0.5) for s in SHOTS]
    sheet = Image.new("RGB", (rows[0].width, sum(r.height + 4 for r in rows)), (40, 40, 40))
    y = 0
    for r in rows:
        sheet.paste(r, (0, y))
        y += r.height + 4
    sheet.save(os.path.join(R, "compare_r2.png"), optimize=True)
    row(SHOTS[0], 1.0).save(os.path.join(R, "compare_r2_01.png"), optimize=True)
    print("ok", R)


if __name__ == "__main__":
    main()
