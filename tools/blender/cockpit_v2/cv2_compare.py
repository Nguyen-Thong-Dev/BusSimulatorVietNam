"""Cockpit v2 BEFORE/AFTER side-by-side compare sheets (system Python + Pillow, not Blender).

Usage: python tools/blender/cockpit_v2/cv2_compare.py
Writes _staging/cockpit_v2/renders/compare_01.png (1P day) and compare_all.png (6 pairs, half-res).
"""
import os

from PIL import Image, ImageDraw

R = os.path.join(os.path.dirname(__file__), "..", "..", "..", "_staging", "cockpit_v2", "renders")
R = os.path.abspath(R)
SHOTS = ["01_1p_fov52_day", "02_1p_fov52_night", "03_wheel_closeup", "04_driver_seat",
         "05_left_apillar_console", "06_cluster_closeup"]


def _label(im, text):
    d = ImageDraw.Draw(im)
    d.rectangle([8, 8, 8 + 9 * len(text) + 12, 30], fill=(0, 0, 0))
    d.text((14, 12), text, fill=(255, 255, 255))
    return im


def pair(shot, scale=1.0):
    a = Image.open(os.path.join(R, f"before_{shot}.png")).convert("RGB")
    b = Image.open(os.path.join(R, f"after_{shot}.png")).convert("RGB")
    if scale != 1.0:
        a = a.resize((int(a.width * scale), int(a.height * scale)), Image.LANCZOS)
        b = b.resize((int(b.width * scale), int(b.height * scale)), Image.LANCZOS)
    _label(a, "BEFORE " + shot)
    _label(b, "AFTER cockpit_v2 " + shot)
    out = Image.new("RGB", (a.width + b.width + 6, a.height), (40, 40, 40))
    out.paste(a, (0, 0))
    out.paste(b, (a.width + 6, 0))
    return out


def main():
    pair(SHOTS[0]).save(os.path.join(R, "compare_01.png"))
    rows = [pair(s, 0.5) for s in SHOTS if os.path.exists(os.path.join(R, f"after_{s}.png"))]
    if rows:
        sheet = Image.new("RGB", (rows[0].width, sum(r.height + 6 for r in rows)), (40, 40, 40))
        y = 0
        for r in rows:
            sheet.paste(r, (0, y))
            y += r.height + 6
        sheet.save(os.path.join(R, "compare_all.png"))
    print("ok", R)


if __name__ == "__main__":
    main()
