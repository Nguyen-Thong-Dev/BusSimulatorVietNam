#!/usr/bin/env python3
"""Generate v0.2.23 (Build 49, ADR-0008 Rev 6.6) Linear HDRI Skies & Photoreal PBR Atlases.

Deliverables produced cleanly within Shard C's exclusive Write Whitelist:
  1. 3 True Linear 2048x1024 Half-Float OpenEXR Skies (Poly Haven CC0 2k EXR + Cycles fallback):
       - assets/textures/sky/sky_vn_day.exr (+ .import)
       - assets/textures/sky/sky_vn_sunset.exr (+ .import)
       - assets/textures/sky/sky_vn_night.exr (+ .import)
  2. Shared Automotive PBR Atlas for all 7 Base Traffic Vehicles (100% original brand-free IP):
       - assets/models/traffic/vn_traffic_auto_atlas_albedo.jpg (1024x1024 baseline ICC-free JPEG)
       - assets/models/traffic/vn_traffic_auto_atlas_orm.png    (512x512 lossless R=AO, G=Rough, B=Metal)
       - assets/models/traffic/vn_traffic_auto_atlas_normal.png (512x512 OpenGL normal, mean_slope <= 0.08)
  3. 4-Room Vietnamese Parallax Interior Atlas (Cycles 90-deg cube-room projection, pixel-aligned):
       - assets/world_vn/textures/vn_parallax_interiors_albedo.jpg    (1024x1024 baseline ICC-free JPEG)
       - assets/world_vn/textures/vn_parallax_interiors_emissive.png  (512x512 lossless RGB PNG)
  4. 2048x2048 Photoreal 3D-Branch Botanical Foliage Cutout Atlas (exact 4 UV quadrants, alpha-dilated):
       - assets/world_vn/textures/vn_foliage_atlas_rgba.png (+ updated .import)
  5. Visual QA Contact Sheets strictly in gitignored _staging/v0223_art_qa/.

Usage (system Python 3.12 orchestrates PIL/NumPy + invokes Blender 5.3 CLI for EXR/Cycles stages):
  python tools/pipeline/generate_v0223_hdri_and_atlases.py --all
  python tools/pipeline/generate_v0223_hdri_and_atlases.py --hdri --auto-atlas --parallax-atlas --foliage-atlas
"""

import colorsys
import hashlib
import json
import math
import os
import random
import struct
import subprocess
import sys
import urllib.request

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
BLENDER_EXE = r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"

SKY_DIR = os.path.join(REPO_ROOT, "assets", "textures", "sky")
TRAFFIC_DIR = os.path.join(REPO_ROOT, "assets", "models", "traffic")
WORLD_TEX_DIR = os.path.join(REPO_ROOT, "assets", "world_vn", "textures")
QA_DIR = os.path.join(REPO_ROOT, "_staging", "v0223_art_qa")
HDRI_SRC_DIR = os.path.join(QA_DIR, "hdri_src")
PARALLAX_RAW_DIR = os.path.join(QA_DIR, "parallax_raw")
FOLIAGE_RAW_DIR = os.path.join(QA_DIR, "foliage_raw")

# Exact documented Blender UV regions on vn_traffic_auto_atlas (u in [0..1] L->R, v in [0..1] B->T)
AUTO_UV = {
    "BODY_PAINT":        (0.010, 0.760, 0.490, 0.990),
    "CARGO_CORRUGATED":  (0.510, 0.760, 0.740, 0.990),
    "ISO_CONTAINER":     (0.760, 0.760, 0.990, 0.990),
    "GRILLE_SEDAN":      (0.010, 0.510, 0.240, 0.740),
    "GRILLE_SUV":        (0.260, 0.510, 0.490, 0.740),
    "GRILLE_TRUCK":      (0.510, 0.510, 0.740, 0.740),
    "GRILLE_COACH":      (0.760, 0.510, 0.990, 0.740),
    "HEADLIGHT":         (0.010, 0.260, 0.240, 0.490),
    "TAILLIGHT":         (0.260, 0.260, 0.490, 0.490),
    "ALLOY_RIM":         (0.510, 0.260, 0.740, 0.490),
    "TRUCK_RIM":         (0.760, 0.260, 0.990, 0.490),
    "TIRE_TREAD":        (0.010, 0.010, 0.240, 0.240),
    "TIRE_SIDEWALL":     (0.260, 0.010, 0.490, 0.240),
    "FLATBED_SIDE":      (0.510, 0.130, 0.740, 0.240),
    "CARGO_TARP":        (0.510, 0.010, 0.740, 0.120),
    "PLATE_WHITE_LONG":  (0.770, 0.175, 0.980, 0.235),
    "PLATE_WHITE_SQ":    (0.770, 0.095, 0.870, 0.165),
    "PLATE_YELLOW_SQ":   (0.880, 0.095, 0.980, 0.165),
    "PLATE_YELLOW_LONG": (0.770, 0.015, 0.980, 0.075),
}


# ===========================================================================
# SHARED HELPERS (System Python: Godot .import templates & JPEG/PNG writers)
# ===========================================================================

def _deterministic_uid(seed_str: str) -> str:
    h = hashlib.sha256(seed_str.encode("utf-8")).digest()
    alphabet = "abcdefghijklmnopqrstuvwxyz0123456789"
    chars = [alphabet[b % len(alphabet)] for b in h[:12]]
    return "uid://c" + "".join(chars)


def _preserve_or_new_uid(import_path: str, res_path: str) -> str:
    if os.path.isfile(import_path):
        txt = open(import_path, "r", encoding="utf-8").read()
        for line in txt.splitlines():
            if line.startswith('uid="'):
                return line.split('"')[1]
    return _deterministic_uid(res_path)


def write_exr_import(exr_path: str) -> None:
    rel = os.path.relpath(exr_path, REPO_ROOT).replace("\\", "/")
    res_path = f"res://{rel}"
    imp_path = exr_path + ".import"
    uid = _preserve_or_new_uid(imp_path, res_path)
    md5 = hashlib.md5(res_path.encode("utf-8")).hexdigest()
    fname = os.path.basename(exr_path)
    content = f"""[remap]

importer="texture"
type="CompressedTexture2D"
uid="{uid}"
path="res://.godot/imported/{fname}-{md5}.ctex"
metadata={{
"vram_texture": false
}}

[deps]

source_file="{res_path}"
dest_files=["res://.godot/imported/{fname}-{md5}.ctex"]

[params]

compress/mode=0
compress/high_quality=false
compress/lossy_quality=0.7
compress/uastc_level=0
compress/rdo_quality_loss=0.0
compress/hdr_compression=1
compress/normal_map=0
compress/channel_pack=0
mipmaps/generate=false
mipmaps/limit=-1
roughness/mode=0
roughness/src_normal=""
process/channel_remap/red=0
process/channel_remap/green=1
process/channel_remap/blue=2
process/channel_remap/alpha=3
process/fix_alpha_border=true
process/premult_alpha=false
process/normal_map_invert_y=false
process/hdr_as_srgb=false
process/hdr_clamp_exposure=false
process/size_limit=2048
detect_3d/compress_to=1
"""
    with open(imp_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(content)


def write_vram_tex_import(
    tex_path: str,
    is_normal: bool = False,
    mipmaps_limit: int = -1,
    size_limit: int = 0,
) -> None:
    rel = os.path.relpath(tex_path, REPO_ROOT).replace("\\", "/")
    res_path = f"res://{rel}"
    imp_path = tex_path + ".import"
    uid = _preserve_or_new_uid(imp_path, res_path)
    md5 = hashlib.md5(res_path.encode("utf-8")).hexdigest()
    fname = os.path.basename(tex_path)
    if is_normal:
        p1 = f'path.bptc="res://.godot/imported/{fname}-{md5}.bptc.ctex"'
        p2 = f'path.astc="res://.godot/imported/{fname}-{md5}.astc.ctex"'
        dests = f'["res://.godot/imported/{fname}-{md5}.bptc.ctex", "res://.godot/imported/{fname}-{md5}.astc.ctex"]'
        hq = "true"
        nmap = 1
    else:
        p1 = f'path.s3tc="res://.godot/imported/{fname}-{md5}.s3tc.ctex"'
        p2 = f'path.etc2="res://.godot/imported/{fname}-{md5}.etc2.ctex"'
        dests = f'["res://.godot/imported/{fname}-{md5}.s3tc.ctex", "res://.godot/imported/{fname}-{md5}.etc2.ctex"]'
        hq = "false"
        nmap = 0
    content = f"""[remap]

importer="texture"
type="CompressedTexture2D"
uid="{uid}"
{p1}
{p2}
metadata={{
"imported_formats": ["s3tc_bptc", "etc2_astc"],
"vram_texture": true
}}

[deps]

source_file="{res_path}"
dest_files={dests}

[params]

compress/mode=2
compress/high_quality={hq}
compress/lossy_quality=0.7
compress/uastc_level=0
compress/rdo_quality_loss=0.0
compress/hdr_compression=1
compress/normal_map={nmap}
compress/channel_pack=0
mipmaps/generate=true
mipmaps/limit={int(mipmaps_limit)}
roughness/mode=0
roughness/src_normal=""
process/channel_remap/red=0
process/channel_remap/green=1
process/channel_remap/blue=2
process/channel_remap/alpha=3
process/fix_alpha_border=true
process/premult_alpha=false
process/normal_map_invert_y=false
process/hdr_as_srgb=false
process/hdr_clamp_exposure=false
process/size_limit={int(size_limit)}
detect_3d/compress_to=0
"""
    with open(imp_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(content)


def save_baseline_jpeg(pil_img, out_path: str, quality: int = 88) -> None:
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    rgb = pil_img.convert("RGB")
    rgb.save(out_path, format="JPEG", quality=quality, subsampling=0, progressive=False, optimize=True)


def run_blender_worker(worker_mode: str) -> None:
    cmd = [
        BLENDER_EXE,
        "--background",
        "--python-exit-code", "1",
        "--python",
        os.path.abspath(__file__),
        "--",
        f"--blender-worker={worker_mode}",
    ]
    print(f"[BLENDER] Running worker={worker_mode} ...")
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.stdout:
        for line in res.stdout.splitlines():
            if any(line.startswith(p) for p in ("[HDRI", "[PARALLAX", "[FOLIAGE", "[OK", "[WARN", "[ERR", "  ")):
                print(line)
    if res.returncode != 0:
        print(res.stdout[-2500:])
        print(res.stderr[-2500:])
        raise RuntimeError(f"Blender worker '{worker_mode}' failed with exit code {res.returncode}")


# ===========================================================================
# DELIVERABLE 1: 3 TRUE LINEAR 2048x1024 HDRI .EXR SKIES
# ===========================================================================

POLYHAVEN_SKIES = {
    "day": {
        "candidates": ["kloofendal_48d_partly_cloudy_puresky", "syferfontein_18d_clear_puresky"],
        "out": os.path.join(SKY_DIR, "sky_vn_day.exr"),
        "min_hdr_max": 12.0,
    },
    "sunset": {
        "candidates": ["qwantani_sunset_puresky", "evening_road_01_puresky", "kiara_1_dawn"],
        "out": os.path.join(SKY_DIR, "sky_vn_sunset.exr"),
        "min_hdr_max": 12.0,
    },
    "night": {
        "candidates": ["kloppenheim_02_puresky", "rogland_clear_night", "dikhololo_night"],
        "out": os.path.join(SKY_DIR, "sky_vn_night.exr"),
        "min_hdr_max": 1.2,
    },
}


def download_polyhaven_hdris() -> dict:
    os.makedirs(HDRI_SRC_DIR, exist_ok=True)
    os.makedirs(SKY_DIR, exist_ok=True)
    manifest = {}
    for slot, cfg in POLYHAVEN_SKIES.items():
        local_src = None
        chosen_id = None
        for aid in cfg["candidates"]:
            cand_fp = os.path.join(HDRI_SRC_DIR, f"{aid}_2k.exr")
            if os.path.isfile(cand_fp) and os.path.getsize(cand_fp) > 500_000:
                with open(cand_fp, "rb") as f:
                    if f.read(4) == b"\x76\x2f\x31\x01":
                        local_src = cand_fp
                        chosen_id = aid
                        print(f"  [HDRI CACHE] {slot:6s} -> {aid} ({os.path.getsize(cand_fp)/1024/1024:.2f} MB)")
                        break
            try:
                api_url = f"https://api.polyhaven.com/files/{aid}"
                req = urllib.request.Request(api_url, headers={"User-Agent": "BusSimulatorVietNam/0.2.23"})
                with urllib.request.urlopen(req, timeout=15) as resp:
                    info = json.loads(resp.read().decode("utf-8"))
                exr_url = info["hdri"]["2k"]["exr"]["url"]
                print(f"  [HDRI FETCH] {slot:6s} <- {exr_url}")
                req2 = urllib.request.Request(exr_url, headers={"User-Agent": "BusSimulatorVietNam/0.2.23"})
                with urllib.request.urlopen(req2, timeout=90) as resp2, open(cand_fp, "wb") as out_f:
                    while True:
                        chunk = resp2.read(262144)
                        if not chunk:
                            break
                        out_f.write(chunk)
                with open(cand_fp, "rb") as f:
                    if f.read(4) == b"\x76\x2f\x31\x01":
                        local_src = cand_fp
                        chosen_id = aid
                        print(f"  [HDRI OK]    {slot:6s} -> {aid} ({os.path.getsize(cand_fp)/1024/1024:.2f} MB)")
                        break
            except Exception as exc:
                print(f"  [HDRI WARN]  {slot:6s} candidate {aid} failed: {exc}")
        manifest[slot] = {
            "source_id": chosen_id or "cycles_fallback",
            "src_path": local_src,
            "out_path": cfg["out"],
            "min_hdr_max": cfg["min_hdr_max"],
        }
    os.makedirs(QA_DIR, exist_ok=True)
    with open(os.path.join(HDRI_SRC_DIR, "hdri_manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
    return manifest


def step_hdri() -> None:
    print("=== DELIVERABLE 1: 3 TRUE LINEAR 2048x1024 HDRI .EXR SKIES ===")
    download_polyhaven_hdris()
    run_blender_worker("hdri")
    for slot, cfg in POLYHAVEN_SKIES.items():
        fp = cfg["out"]
        assert os.path.isfile(fp), f"Missing output EXR: {fp}"
        with open(fp, "rb") as f:
            assert f.read(4) == b"\x76\x2f\x31\x01", f"Invalid OpenEXR magic header: {fp}"
        write_exr_import(fp)
        print(f"  [OK] {os.path.basename(fp):18s} | {os.path.getsize(fp)/1024/1024:.2f} MB | .import written")


# ===========================================================================
# DELIVERABLE 2: SHARED 1024x1024 AUTOMOTIVE PBR ATLAS (ALBEDO + ORM + NORMAL)
# ===========================================================================

def _bilateral_normal_from_height(h_map, strength: float = 0.72, target_mean_slope: float = 0.055):
    """Edge-preserving smoothed heightfield -> calibrated OpenGL RGB normal (mean_slope <= 0.08)."""
    import numpy as np
    from PIL import Image, ImageFilter

    h = h_map.astype(np.float32)
    # Mild edge-aware smoothing: preserve sharp mechanical seams while removing micro-noise
    h_pil = Image.fromarray(np.clip(h * 255.0, 0, 255).astype(np.uint8), mode="L")
    h_blur = np.asarray(h_pil.filter(ImageFilter.GaussianBlur(radius=0.8)), dtype=np.float32) / 255.0
    diff = np.abs(h - h_blur)
    edge_w = np.clip((diff - 0.035) / 0.08, 0.0, 1.0)
    h_clean = h_blur * (1.0 - edge_w) + h * edge_w

    # Sobel derivatives (OpenGL +Y up -> negate dy in top-down image coords)
    gx = (
        np.roll(h_clean, -1, axis=1) - np.roll(h_clean, 1, axis=1)
    ) * 0.5
    gy = (
        np.roll(h_clean, -1, axis=0) - np.roll(h_clean, 1, axis=0)
    ) * 0.5

    raw_slope = np.hypot(gx, gy)
    cur_mean = float(raw_slope.mean()) + 1e-8
    gain = min(float(strength), float(target_mean_slope) / cur_mean)

    nx = np.clip(-gx * gain, -0.85, 0.85)
    ny = np.clip(gy * gain, -0.85, 0.85)
    nz = np.sqrt(np.maximum(0.05, 1.0 - nx * nx - ny * ny))

    rgb = np.stack([nx * 0.5 + 0.5, ny * 0.5 + 0.5, nz * 0.5 + 0.5], axis=-1)
    out = np.rint(np.clip(rgb * 255.0, 0.0, 255.0)).astype(np.uint8)
    slope_final = float(np.hypot(nx, ny).mean())
    return Image.fromarray(out, mode="RGB"), slope_final


def _load_bold_font(px_size: int):
    from PIL import ImageFont
    for fp in (
        r"C:\Windows\Fonts\arialbd.ttf",
        r"C:\Windows\Fonts\bahnschrift.ttf",
        r"C:\Windows\Fonts\seguisb.ttf",
        r"C:\Windows\Fonts\consolab.ttf",
    ):
        if os.path.isfile(fp):
            try:
                return ImageFont.truetype(fp, px_size)
            except Exception:
                pass
    return ImageFont.load_default()


def step_auto_atlas() -> None:
    """Build crisp supersampled 2048->1024 Albedo, 512 ORM, and 512 bilateral Normal automotive atlas."""
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter

    print("=== DELIVERABLE 2: SHARED AUTOMOTIVE PBR ATLAS (vn_traffic_auto_atlas_*) ===")
    os.makedirs(TRAFFIC_DIR, exist_ok=True)
    os.makedirs(QA_DIR, exist_ok=True)

    S = 2048  # 2x supersampling for razor-sharp automotive optics, spokes, louvers & VN plates!
    alb = Image.new("RGB", (S, S), (222, 224, 228))
    d_alb = ImageDraw.Draw(alb)

    # Height [0..255], AO [0..255], Roughness [0..255], Metallic [0..255]
    h_img = Image.new("L", (S, S), 128)
    ao_img = Image.new("L", (S, S), 245)
    r_img = Image.new("L", (S, S), 72)
    m_img = Image.new("L", (S, S), 64)
    dh = ImageDraw.Draw(h_img)
    dao = ImageDraw.Draw(ao_img)
    dr = ImageDraw.Draw(r_img)
    dm = ImageDraw.Draw(m_img)

    def rect_px(u0, v0, u1, v1):
        """Convert Blender UV (v=0 bottom, v=1 top) -> PIL pixel box (x0, y0, x1, y1)."""
        return (int(round(u0 * S)), int(round((1.0 - v1) * S)), int(round(u1 * S)), int(round((1.0 - v0) * S)))

    # -----------------------------------------------------------------------
    # 1. BODY PAINT PANEL (0.00..0.50, v=0.75..1.00) — Neutral bright satin-white for MultiMesh tint_rgb!
    # -----------------------------------------------------------------------
    x0, y0, x1, y1 = rect_px(0.0, 0.75, 0.50, 1.00)
    bw, bh = x1 - x0, y1 - y0
    # Smooth subtle lower road-dust gradient (bottom 18% gently warm-dusted, upper 82% crisp neutral bright!)
    for yy in range(bh):
        t = yy / float(max(1, bh - 1))  # 0=top roof/belt, 1=bottom rocker
        dust = max(0.0, (t - 0.78) / 0.22)
        c_r = int(round(236 - 24 * dust))
        c_g = int(round(238 - 28 * dust))
        c_b = int(round(240 - 36 * dust))
        d_alb.line([(x0, y0 + yy), (x1, y0 + yy)], fill=(c_r, c_g, c_b))
        r_val = int(round(68 + 68 * dust))  # glossy 0.27 -> lower rocker 0.53
        m_val = int(round(78 * (1.0 - 0.7 * dust)))
        ao_val = int(round(248 - 44 * dust))
        dr.line([(x0, y0 + yy), (x1, y0 + yy)], fill=r_val)
        dm.line([(x0, y0 + yy), (x1, y0 + yy)], fill=m_val)
        dao.line([(x0, y0 + yy), (x1, y0 + yy)], fill=ao_val)

    # Crisp automotive door shutlines, character body crease, recessed handles & fuel flap
    for dx_f in (0.36, 0.68):
        sx = x0 + int(bw * dx_f)
        d_alb.line([(sx, y0 + 28), (sx, y1 - 54)], fill=(158, 162, 168), width=4)
        dh.line([(sx, y0 + 28), (sx, y1 - 54)], fill=72, width=4)
        dao.line([(sx, y0 + 28), (sx, y1 - 54)], fill=145, width=6)
    # Subtle horizontal character line & lower trim molding groove
    cy_belt = y0 + int(bh * 0.34)
    d_alb.line([(x0 + 14, cy_belt), (x1 - 14, cy_belt)], fill=(244, 245, 247), width=5)
    d_alb.line([(x0 + 14, cy_belt + 5), (x1 - 14, cy_belt + 5)], fill=(214, 217, 222), width=3)
    dh.line([(x0 + 14, cy_belt), (x1 - 14, cy_belt)], fill=154, width=6)
    # Two clean recessed door handle pockets
    for hx_f in (0.30, 0.62):
        hx = x0 + int(bw * hx_f)
        hy = y0 + int(bh * 0.27)
        d_alb.rounded_rectangle([hx - 28, hy - 10, hx + 28, hy + 10], radius=6, fill=(195, 198, 204), outline=(140, 145, 152), width=2)
        dh.rounded_rectangle([hx - 28, hy - 10, hx + 28, hy + 10], radius=6, fill=92)
        d_alb.rounded_rectangle([hx - 24, hy - 5, hx + 24, hy + 5], radius=4, fill=(235, 237, 240))
        dh.rounded_rectangle([hx - 24, hy - 5, hx + 24, hy + 5], radius=4, fill=165)
    # Subtle circular/rounded fuel filler door on rear quarter
    fx, fy = x0 + int(bw * 0.84), y0 + int(bh * 0.30)
    d_alb.rounded_rectangle([fx - 22, fy - 20, fx + 22, fy + 20], radius=8, outline=(164, 168, 174), width=3)
    dh.rounded_rectangle([fx - 22, fy - 20, fx + 22, fy + 20], radius=8, outline=84, width=3)

    # -----------------------------------------------------------------------
    # 2. CORRUGATED ALUMINUM CARGO BOX (0.50..0.75, v=0.75..1.00)
    # -----------------------------------------------------------------------
    x0, y0, x1, y1 = rect_px(0.50, 0.75, 0.75, 1.00)
    d_alb.rectangle([x0, y0, x1, y1], fill=(214, 218, 224))
    dr.rectangle([x0, y0, x1, y1], fill=94)
    dm.rectangle([x0, y0, x1, y1], fill=115)
    dao.rectangle([x0, y0, x1, y1], fill=236)
    # 12 crisp vertical aluminum box ribs + horizontal rivet strip
    n_r = 12
    step = (x1 - x0) / float(n_r)
    for k in range(n_r):
        rx = int(x0 + k * step)
        rw = int(step * 0.42)
        d_alb.rectangle([rx + 4, y0 + 26, rx + rw, y1 - 26], fill=(230, 234, 238))
        d_alb.rectangle([rx + rw, y0 + 26, rx + rw + 6, y1 - 26], fill=(176, 182, 190))
        dh.rectangle([rx + 4, y0 + 26, rx + rw, y1 - 26], fill=176)
        dao.rectangle([rx + rw, y0 + 26, rx + rw + 6, y1 - 26], fill=178)
    # Top & bottom extruded aluminum box rail frames + rivets
    for by in (y0, y1 - 28):
        d_alb.rectangle([x0, by, x1, by + 28], fill=(192, 198, 206))
        dh.rectangle([x0, by, x1, by + 28], fill=152)
        dm.rectangle([x0, by, x1, by + 28], fill=165)
        for rv in range(x0 + 16, x1 - 8, 24):
            d_alb.ellipse([rv - 3, by + 11, rv + 3, by + 17], fill=(140, 146, 154))
            dh.ellipse([rv - 3, by + 11, rv + 3, by + 17], fill=195)

    # -----------------------------------------------------------------------
    # 3. ISO SHIPPING CONTAINER CORRUGATED STEEL (0.75..1.00, v=0.75..1.00)
    # -----------------------------------------------------------------------
    x0, y0, x1, y1 = rect_px(0.75, 0.75, 1.00, 1.00)
    # Neutral warm-white/light-grey base so container color or mat tinting works cleanly,
    # here painted classic maritime rust-oxide red (weathered, zero brand logos!)
    d_alb.rectangle([x0, y0, x1, y1], fill=(154, 62, 46))
    dr.rectangle([x0, y0, x1, y1], fill=118)
    dm.rectangle([x0, y0, x1, y1], fill=68)
    dao.rectangle([x0, y0, x1, y1], fill=226)
    n_c = 14
    c_step = (x1 - x0) / float(n_c)
    for k in range(n_c):
        rx = int(x0 + k * c_step)
        rw = int(c_step * 0.50)
        d_alb.rectangle([rx + 2, y0 + 28, rx + rw, y1 - 28], fill=(170, 72, 54))
        d_alb.rectangle([rx + rw, y0 + 28, rx + rw + 6, y1 - 28], fill=(112, 42, 32))
        dh.rectangle([rx + 2, y0 + 28, rx + rw, y1 - 28], fill=182)
        dao.rectangle([rx + rw, y0 + 28, rx + rw + 6, y1 - 28], fill=165)
    # Top/bottom structural header rails + corner casting accents + generic non-brand stencil code
    d_alb.rectangle([x0, y0, x1, y0 + 28], fill=(134, 52, 38))
    d_alb.rectangle([x0, y1 - 28, x1, y1], fill=(122, 46, 34))
    f_st = _load_bold_font(22)
    d_alb.text((x0 + 38, y0 + 54), "VN-40HC", fill=(224, 222, 214), font=f_st)
    d_alb.text((x0 + 38, y0 + 82), "MAX 30.4T", fill=(212, 210, 202), font=_load_bold_font(16))

    # -----------------------------------------------------------------------
    # 4. GRILLES ROW (v=0.50..0.75) — 4 crisp vehicle-class grilles (100% brand-free!)
    # -----------------------------------------------------------------------
    # 4a. Sedan honeycomb mesh + twin chrome bars
    x0, y0, x1, y1 = rect_px(0.00, 0.50, 0.25, 0.75)
    d_alb.rectangle([x0, y0, x1, y1], fill=(28, 30, 34))
    dr.rectangle([x0, y0, x1, y1], fill=135)
    dm.rectangle([x0, y0, x1, y1], fill=32)
    dao.rectangle([x0, y0, x1, y1], fill=150)
    # Crisp diamond/honeycomb lattice
    for yy in range(y0 + 18, y1 - 18, 22):
        for xx in range(x0 + 18, x1 - 18, 26):
            off = 13 if ((yy - y0) // 22) % 2 else 0
            px = xx + off
            poly = [(px, yy - 8), (px + 10, yy), (px, yy + 8), (px - 10, yy)]
            d_alb.polygon(poly, outline=(62, 66, 74), fill=(18, 20, 24))
            dh.polygon(poly, outline=158, fill=94)
    # Outer glossy chrome bezel + 3 horizontal sleek chrome slats + geometric chevron center badge
    d_alb.rectangle([x0 + 12, y0 + 12, x1 - 12, y1 - 12], outline=(208, 214, 222), width=12)
    dr.rectangle([x0 + 12, y0 + 12, x1 - 12, y1 - 12], outline=44, width=12)
    dm.rectangle([x0 + 12, y0 + 12, x1 - 12, y1 - 12], outline=228, width=12)
    dh.rectangle([x0 + 12, y0 + 12, x1 - 12, y1 - 12], outline=186, width=12)
    for gy_f in (0.32, 0.50, 0.68):
        gy = y0 + int((y1 - y0) * gy_f)
        d_alb.rectangle([x0 + 26, gy - 7, x1 - 26, gy + 7], fill=(205, 212, 220))
        dr.rectangle([x0 + 26, gy - 7, x1 - 26, gy + 7], fill=46)
        dm.rectangle([x0 + 26, gy - 7, x1 - 26, gy + 7], fill=224)
        dh.rectangle([x0 + 26, gy - 7, x1 - 26, gy + 7], fill=182)
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
    d_alb.ellipse([cx - 32, cy - 26, cx + 32, cy + 26], fill=(38, 42, 48), outline=(212, 218, 224), width=5)
    d_alb.line([(cx - 16, cy - 4), (cx, cy + 10), (cx + 16, cy - 4)], fill=(224, 228, 234), width=6)

    # 4b. SUV / Pickup bold wide chrome twin-bar slats
    x0, y0, x1, y1 = rect_px(0.25, 0.50, 0.50, 0.75)
    d_alb.rectangle([x0, y0, x1, y1], fill=(24, 26, 30))
    dr.rectangle([x0, y0, x1, y1], fill=142)
    dm.rectangle([x0, y0, x1, y1], fill=36)
    dao.rectangle([x0, y0, x1, y1], fill=152)
    for yy in range(y0 + 28, y1 - 28, 26):
        d_alb.rectangle([x0 + 22, yy, x1 - 22, yy + 10], fill=(42, 45, 50))
        dh.rectangle([x0 + 22, yy, x1 - 22, yy + 10], fill=104)
    d_alb.rectangle([x0 + 14, y0 + 14, x1 - 14, y1 - 14], outline=(196, 202, 210), width=16)
    dr.rectangle([x0 + 14, y0 + 14, x1 - 14, y1 - 14], outline=52, width=16)
    dm.rectangle([x0 + 14, y0 + 14, x1 - 14, y1 - 14], outline=216, width=16)
    for gy_f in (0.34, 0.66):
        gy = y0 + int((y1 - y0) * gy_f)
        d_alb.rectangle([x0 + 26, gy - 18, x1 - 26, gy + 18], fill=(208, 214, 220), outline=(145, 152, 160), width=3)
        dr.rectangle([x0 + 26, gy - 18, x1 - 26, gy + 18], fill=46)
        dm.rectangle([x0 + 26, gy - 18, x1 - 26, gy + 18], fill=224)
        dh.rectangle([x0 + 26, gy - 18, x1 - 26, gy + 18], fill=190)

    # 4c. Heavy Cab-Over Truck louvered commercial grille
    x0, y0, x1, y1 = rect_px(0.50, 0.50, 0.75, 0.75)
    d_alb.rectangle([x0, y0, x1, y1], fill=(32, 35, 40))
    dr.rectangle([x0, y0, x1, y1], fill=148)
    dm.rectangle([x0, y0, x1, y1], fill=45)
    dao.rectangle([x0, y0, x1, y1], fill=165)
    for k in range(5):
        gy = y0 + 36 + k * 86
        d_alb.rounded_rectangle([x0 + 24, gy, x1 - 24, gy + 50], radius=12, fill=(22, 24, 28), outline=(190, 196, 204), width=8)
        dh.rounded_rectangle([x0 + 24, gy, x1 - 24, gy + 50], radius=12, fill=86, outline=186, width=8)
        dr.rounded_rectangle([x0 + 24, gy, x1 - 24, gy + 50], radius=12, outline=56, width=8)
        dm.rounded_rectangle([x0 + 24, gy, x1 - 24, gy + 50], radius=12, outline=212, width=8)

    # 4d. Coach dark aero grille + chrome V-trim swoosh + rear engine louvers
    x0, y0, x1, y1 = rect_px(0.75, 0.50, 1.00, 0.75)
    d_alb.rectangle([x0, y0, x1, y1], fill=(34, 38, 44))
    dr.rectangle([x0, y0, x1, y1], fill=115)
    dm.rectangle([x0, y0, x1, y1], fill=60)
    dao.rectangle([x0, y0, x1, y1], fill=175)
    for k in range(9):
        gy = y0 + 26 + k * 48
        d_alb.rectangle([x0 + 26, gy, x1 - 26, gy + 20], fill=(20, 22, 26))
        d_alb.line([(x0 + 26, gy + 22), (x1 - 26, gy + 22)], fill=(140, 148, 158), width=4)
        dh.rectangle([x0 + 26, gy, x1 - 26, gy + 20], fill=92)
    # Sleek chrome V accent bar
    cx = (x0 + x1) // 2
    d_alb.line([(x0 + 36, y0 + 140), (cx, y0 + 200), (x1 - 36, y0 + 140)], fill=(216, 222, 228), width=16)
    dm.line([(x0 + 36, y0 + 140), (cx, y0 + 200), (x1 - 36, y0 + 140)], fill=232, width=16)
    dr.line([(x0 + 36, y0 + 140), (cx, y0 + 200), (x1 - 36, y0 + 140)], fill=40, width=16)
    dh.line([(x0 + 36, y0 + 140), (cx, y0 + 200), (x1 - 36, y0 + 140)], fill=190, width=16)

    # -----------------------------------------------------------------------
    # 5. CRYSTAL HEADLIGHT, RUBY TAILLIGHT, ALLOY RIM & TRUCK RIM (v=0.25..0.50)
    # -----------------------------------------------------------------------
    # 5a. Crystal Bi-LED Projector Headlight + DRL blade + Amber turn lens
    x0, y0, x1, y1 = rect_px(0.00, 0.25, 0.25, 0.50)
    d_alb.rectangle([x0, y0, x1, y1], fill=(38, 42, 48))
    dr.rectangle([x0, y0, x1, y1], fill=24)  # Glossy polycarbonate crystal lens!
    dm.rectangle([x0, y0, x1, y1], fill=36)
    dao.rectangle([x0, y0, x1, y1], fill=238)
    # Inner chrome reflector bowl
    d_alb.rounded_rectangle([x0 + 18, y0 + 22, x1 - 18, y1 - 22], radius=34, fill=(138, 146, 158), outline=(55, 60, 68), width=12)
    # Amber turn-signal chamber on outer left side
    d_alb.rounded_rectangle([x0 + 28, y0 + 44, x0 + 122, y1 - 92], radius=18, fill=(224, 138, 28), outline=(176, 98, 18), width=5)
    for ay in range(y0 + 58, y1 - 104, 16):
        d_alb.line([(x0 + 34, ay), (x0 + 116, ay)], fill=(242, 174, 62), width=4)
        dh.line([(x0 + 34, ay), (x0 + 116, ay)], fill=162, width=4)
    # Twin circular crystal Bi-LED projector optics + crisp halo DRL rings!
    for px_c, rad in ((x0 + 228, 78), (x0 + 392, 68)):
        py_c = (y0 + y1) // 2 - 18
        d_alb.ellipse([px_c - rad - 16, py_c - rad - 16, px_c + rad + 16, py_c + rad + 16], fill=(56, 62, 72), outline=(218, 224, 232), width=8)
        d_alb.ellipse([px_c - rad, py_c - rad, px_c + rad, py_c + rad], fill=(195, 208, 224), outline=(238, 242, 246), width=10)
        d_alb.ellipse([px_c - rad + 22, py_c - rad + 22, px_c + rad - 22, py_c + rad - 22], fill=(244, 246, 238))
        d_alb.ellipse([px_c - 18, py_c - 18, px_c + 18, py_c + 18], fill=(252, 250, 242))
        dh.ellipse([px_c - rad, py_c - rad, px_c + rad, py_c + rad], fill=174, outline=196, width=8)
    # Sleek glowing white DRL signature light-blade along lower edge
    d_alb.rounded_rectangle([x0 + 34, y1 - 76, x1 - 34, y1 - 42], radius=14, fill=(245, 246, 240), outline=(202, 212, 224), width=4)
    dh.rounded_rectangle([x0 + 34, y1 - 76, x1 - 34, y1 - 42], radius=14, fill=180)

    # 5b. Ruby-Red Layered LED Taillight + Reverse Window + Amber Turn Strip
    x0, y0, x1, y1 = rect_px(0.25, 0.25, 0.50, 0.50)
    d_alb.rectangle([x0, y0, x1, y1], fill=(82, 14, 14))
    dr.rectangle([x0, y0, x1, y1], fill=28)
    dm.rectangle([x0, y0, x1, y1], fill=28)
    dao.rectangle([x0, y0, x1, y1], fill=236)
    d_alb.rounded_rectangle([x0 + 18, y0 + 22, x1 - 18, y1 - 22], radius=30, fill=(148, 18, 18), outline=(44, 10, 12), width=12)
    # Upper & lower glowing ruby LED light tubes
    for ty in (y0 + 54, y0 + 126, y1 - 102):
        d_alb.rounded_rectangle([x0 + 38, ty, x1 - 38, ty + 48], radius=16, fill=(224, 34, 28), outline=(248, 92, 68), width=5)
        dh.rounded_rectangle([x0 + 38, ty, x1 - 38, ty + 48], radius=16, fill=174)
    # Mid clear crystal reverse lens + amber indicator chamber
    mid_y0, mid_y1 = y0 + 206, y1 - 130
    d_alb.rounded_rectangle([x0 + 38, mid_y0, x0 + 240, mid_y1], radius=14, fill=(224, 134, 24), outline=(154, 82, 14), width=5)
    d_alb.rounded_rectangle([x0 + 258, mid_y0, x1 - 38, mid_y1], radius=14, fill=(224, 228, 232), outline=(168, 174, 182), width=5)
    for rx in range(x0 + 52, x1 - 44, 18):
        dh.line([(rx, mid_y0 + 6), (rx, mid_y1 - 6)], fill=160, width=3)

    # 5c. Multi-Spoke Diamond-Cut Metallic Alloy Rim + Ventilated Brake Rotor & Caliper!
    x0, y0, x1, y1 = rect_px(0.50, 0.25, 0.75, 0.50)
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
    R = (x1 - x0) // 2 - 14
    d_alb.rectangle([x0, y0, x1, y1], fill=(22, 24, 28))
    dr.rectangle([x0, y0, x1, y1], fill=175)
    dm.rectangle([x0, y0, x1, y1], fill=48)
    dao.rectangle([x0, y0, x1, y1], fill=115)
    # Cross-drilled steel brake rotor behind spokes + red-painted caliper at 2 o'clock
    r_disc = int(R * 0.78)
    d_alb.ellipse([cx - r_disc, cy - r_disc, cx + r_disc, cy + r_disc], fill=(108, 114, 122), outline=(72, 76, 82), width=6)
    dr.ellipse([cx - r_disc, cy - r_disc, cx + r_disc, cy + r_disc], fill=88)
    dm.ellipse([cx - r_disc, cy - r_disc, cx + r_disc, cy + r_disc], fill=180)
    dao.ellipse([cx - r_disc, cy - r_disc, cx + r_disc, cy + r_disc], fill=170)
    # Subtle rotor brake caliper (metallic dark-grey/graphite)
    d_alb.pieslice([cx - int(R * 0.82), cy - int(R * 0.82), cx + int(R * 0.82), cy + int(R * 0.82)], -35, 25, fill=(64, 68, 76))
    # Outer diamond-cut metallic lip ring
    d_alb.ellipse([cx - R, cy - R, cx + R, cy + R], outline=(218, 222, 228), width=26)
    dr.ellipse([cx - R, cy - R, cx + R, cy + R], outline=52, width=26)
    dm.ellipse([cx - R, cy - R, cx + R, cy + R], outline=228, width=26)
    dao.ellipse([cx - R, cy - R, cx + R, cy + R], outline=242, width=26)
    dh.ellipse([cx - R, cy - R, cx + R, cy + R], outline=192, width=26)
    # 5 Split-Twin Y-Spokes (10 crisp metallic spoke arms!)
    for k in range(5):
        ang = (2.0 * math.pi * k) / 5.0
        for d_ang in (-0.17, +0.17):
            a0 = ang + d_ang * 0.55
            a1 = ang + d_ang
            p0 = (cx + math.cos(a0) * R * 0.24, cy + math.sin(a0) * R * 0.24)
            p1 = (cx + math.cos(a1) * R * 0.94, cy + math.sin(a1) * R * 0.94)
            d_alb.line([p0, p1], fill=(208, 214, 220), width=22)
            d_alb.line([p0, p1], fill=(228, 232, 238), width=10)
            dr.line([p0, p1], fill=54, width=22)
            dm.line([p0, p1], fill=224, width=22)
            dao.line([p0, p1], fill=244, width=22)
            dh.line([p0, p1], fill=188, width=22)
    # Center hub cap + 5 recessed lug nuts
    r_hub = int(R * 0.30)
    d_alb.ellipse([cx - r_hub, cy - r_hub, cx + r_hub, cy + r_hub], fill=(176, 182, 190), outline=(88, 92, 98), width=6)
    dr.ellipse([cx - r_hub, cy - r_hub, cx + r_hub, cy + r_hub], fill=62)
    dm.ellipse([cx - r_hub, cy - r_hub, cx + r_hub, cy + r_hub], fill=215)
    dh.ellipse([cx - r_hub, cy - r_hub, cx + r_hub, cy + r_hub], fill=176)
    for k in range(5):
        ang = (2.0 * math.pi * k) / 5.0 + 0.31
        lx = cx + int(math.cos(ang) * R * 0.19)
        ly = cy + int(math.sin(ang) * R * 0.19)
        d_alb.ellipse([lx - 9, ly - 9, lx + 9, ly + 9], fill=(56, 60, 66), outline=(218, 222, 228), width=3)
        dh.ellipse([lx - 9, ly - 9, lx + 9, ly + 9], fill=104)
    d_alb.ellipse([cx - 24, cy - 24, cx + 24, cy + 24], fill=(42, 46, 52), outline=(196, 202, 210), width=4)

    # 5d. Heavy Commercial 8-Lug Truck / Coach Ventilated Steel Rim
    x0, y0, x1, y1 = rect_px(0.75, 0.25, 1.00, 0.50)
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
    R = (x1 - x0) // 2 - 14
    d_alb.rectangle([x0, y0, x1, y1], fill=(168, 174, 182))
    dr.rectangle([x0, y0, x1, y1], fill=82)
    dm.rectangle([x0, y0, x1, y1], fill=185)
    dao.rectangle([x0, y0, x1, y1], fill=222)
    d_alb.ellipse([cx - R, cy - R, cx + R, cy + R], fill=(186, 192, 198), outline=(112, 118, 126), width=18)
    dh.ellipse([cx - R, cy - R, cx + R, cy + R], fill=158, outline=192, width=18)
    # 8 circular commercial ventilation hand-holes
    for k in range(8):
        ang = (2.0 * math.pi * k) / 8.0
        hx = cx + int(math.cos(ang) * R * 0.66)
        hy = cy + int(math.sin(ang) * R * 0.66)
        d_alb.ellipse([hx - 24, hy - 24, hx + 24, hy + 24], fill=(28, 30, 34), outline=(128, 134, 142), width=4)
        dao.ellipse([hx - 24, hy - 24, hx + 24, hy + 24], fill=72)
        dh.ellipse([hx - 24, hy - 24, hx + 24, hy + 24], fill=70)
        # 8 heavy lug bolts inside bolt circle
        bx = cx + int(math.cos(ang + 0.39) * R * 0.38)
        by = cy + int(math.sin(ang + 0.39) * R * 0.38)
        d_alb.ellipse([bx - 10, by - 10, bx + 10, by + 10], fill=(214, 218, 224), outline=(74, 78, 84), width=3)
        dh.ellipse([bx - 10, by - 10, bx + 10, by + 10], fill=200)
    r_ax = int(R * 0.24)
    d_alb.ellipse([cx - r_ax, cy - r_ax, cx + r_ax, cy + r_ax], fill=(48, 52, 58), outline=(140, 146, 152), width=6)
    dr.ellipse([cx - r_ax, cy - r_ax, cx + r_ax, cy + r_ax], fill=152)

    # -----------------------------------------------------------------------
    # 6. TIRE TREAD, TIRE SIDEWALL, FLATBED/TARP & VN PLATES (v=0.00..0.25)
    # -----------------------------------------------------------------------
    # 6a. Deep Matte Rubber Tire Tread (0.00..0.25, v=0.00..0.25)
    x0, y0, x1, y1 = rect_px(0.00, 0.00, 0.25, 0.25)
    d_alb.rectangle([x0, y0, x1, y1], fill=(38, 40, 44))
    dr.rectangle([x0, y0, x1, y1], fill=222)  # Matte rubber roughness 0.87 >= 0.80!
    dm.rectangle([x0, y0, x1, y1], fill=0)
    dao.rectangle([x0, y0, x1, y1], fill=210)
    # 4 longitudinal circumferential water-drainage channels
    tw = x1 - x0
    for gf in (0.20, 0.40, 0.60, 0.80):
        gx = x0 + int(tw * gf)
        d_alb.rectangle([gx - 12, y0, gx + 12, y1], fill=(18, 19, 22))
        dao.rectangle([gx - 12, y0, gx + 12, y1], fill=95)
        dh.rectangle([gx - 12, y0, gx + 12, y1], fill=68)
    # Angled chevron sipes & shoulder tread blocks repeating cleanly along V
    for yy in range(y0, y1, 32):
        d_alb.line([(x0 + 8, yy), (x0 + int(tw * 0.18), yy + 14)], fill=(20, 22, 25), width=8)
        d_alb.line([(x1 - 8, yy), (x1 - int(tw * 0.18), yy + 14)], fill=(20, 22, 25), width=8)
        d_alb.line([(x0 + int(tw * 0.22), yy + 8), (x0 + int(tw * 0.38), yy)], fill=(22, 24, 27), width=6)
        d_alb.line([(x0 + int(tw * 0.62), yy), (x0 + int(tw * 0.78), yy + 8)], fill=(22, 24, 27), width=6)
        dh.line([(x0 + 8, yy), (x0 + int(tw * 0.18), yy + 14)], fill=76, width=8)
        dh.line([(x1 - 8, yy), (x1 - int(tw * 0.18), yy + 14)], fill=76, width=8)

    # 6b. Matte Rubber Tire Sidewall Ring (0.25..0.50, v=0.00..0.25)
    x0, y0, x1, y1 = rect_px(0.25, 0.00, 0.50, 0.25)
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
    R = (x1 - x0) // 2 - 12
    d_alb.rectangle([x0, y0, x1, y1], fill=(34, 36, 40))
    dr.rectangle([x0, y0, x1, y1], fill=222)
    dm.rectangle([x0, y0, x1, y1], fill=0)
    dao.rectangle([x0, y0, x1, y1], fill=208)
    for rf, col, hv in ((0.96, (44, 46, 50), 148), (0.82, (36, 38, 42), 136), (0.68, (28, 30, 34), 118)):
        rr = int(R * rf)
        d_alb.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=col, width=10)
        dh.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=hv, width=10)
    # Brand-free radial sidewall traction ribs
    for k in range(36):
        ang = (2.0 * math.pi * k) / 36.0
        p0 = (cx + math.cos(ang) * R * 0.72, cy + math.sin(ang) * R * 0.72)
        p1 = (cx + math.cos(ang) * R * 0.92, cy + math.sin(ang) * R * 0.92)
        d_alb.line([p0, p1], fill=(46, 48, 52), width=4)
        dh.line([p0, p1], fill=146, width=4)

    # 6c. Flatbed Dropside Sideboards (upper half) + Heavy Canvas Cargo Tarp (lower half)
    x0, y0, x1, y1 = rect_px(0.50, 0.125, 0.75, 0.25)
    d_alb.rectangle([x0, y0, x1, y1], fill=(184, 192, 202))
    dr.rectangle([x0, y0, x1, y1], fill=118)
    dm.rectangle([x0, y0, x1, y1], fill=82)
    dao.rectangle([x0, y0, x1, y1], fill=226)
    for k in range(4):
        py = y0 + 20 + k * 56
        d_alb.rectangle([x0 + 14, py, x1 - 14, py + 40], fill=(202, 208, 216), outline=(130, 138, 148), width=4)
        dh.rectangle([x0 + 14, py, x1 - 14, py + 40], fill=166, outline=104, width=4)
    # Lower half: heavy blue-teal woven waterproof canvas cargo tarp with folds & grommets
    x0, y0, x1, y1 = rect_px(0.50, 0.00, 0.75, 0.125)
    d_alb.rectangle([x0, y0, x1, y1], fill=(38, 86, 114))
    dr.rectangle([x0, y0, x1, y1], fill=216)
    dm.rectangle([x0, y0, x1, y1], fill=0)
    dao.rectangle([x0, y0, x1, y1], fill=218)
    for k in range(8):
        fx = x0 + 24 + k * 60
        d_alb.line([(fx, y0 + 10), (fx + 18, y1 - 10)], fill=(28, 66, 90), width=10)
        d_alb.line([(fx + 10, y0 + 10), (fx + 28, y1 - 10)], fill=(54, 108, 138), width=8)
        dh.line([(fx, y0 + 10), (fx + 18, y1 - 10)], fill=104, width=10)
        dh.line([(fx + 10, y0 + 10), (fx + 28, y1 - 10)], fill=152, width=8)

    # 6d. Authentic Original Brand-Free Vietnamese License Plates (0.75..1.00, v=0.00..0.25)
    x0, y0, x1, y1 = rect_px(0.75, 0.00, 1.00, 0.25)
    d_alb.rectangle([x0, y0, x1, y1], fill=(42, 44, 48))
    dr.rectangle([x0, y0, x1, y1], fill=92)
    dm.rectangle([x0, y0, x1, y1], fill=48)
    dao.rectangle([x0, y0, x1, y1], fill=242)

    def _draw_plate(uv_key, bg_rgb, lines_txt, font_sz):
        px0, py0, px1, py1 = rect_px(*AUTO_UV[uv_key])
        d_alb.rounded_rectangle([px0, py0, px1, py1], radius=12, fill=bg_rgb, outline=(24, 26, 30), width=8)
        dh.rounded_rectangle([px0, py0, px1, py1], radius=12, fill=142, outline=186, width=8)
        fnt = _load_bold_font(font_sz)
        n_l = len(lines_txt)
        for li, txt in enumerate(lines_txt):
            bb = d_alb.textbbox((0, 0), txt, font=fnt)
            tw_t = bb[2] - bb[0]
            th_t = bb[3] - bb[1]
            tx = px0 + (px1 - px0 - tw_t) // 2
            ty = py0 + int(((li + 0.5) / float(n_l)) * (py1 - py0) - th_t * 0.56)
            d_alb.text((tx, ty), txt, fill=(20, 22, 26), font=fnt)
            dh.text((tx, ty), txt, fill=174, font=fnt)

    _draw_plate("PLATE_WHITE_LONG",  (214, 214, 210), ["51G-842.19"], 62)
    _draw_plate("PLATE_WHITE_SQ",    (214, 214, 210), ["51G", "842.19"], 48)
    _draw_plate("PLATE_YELLOW_SQ",   (222, 174, 34),  ["60C", "518.34"], 48)
    _draw_plate("PLATE_YELLOW_LONG", (222, 174, 34),  ["51B-426.08"], 62)

    # Downsample cleanly with LANCZOS -> exact Square PoT targets!
    alb_1024 = alb.resize((1024, 1024), Image.Resampling.LANCZOS)
    ao_512 = ao_img.resize((512, 512), Image.Resampling.LANCZOS)
    r_512 = r_img.resize((512, 512), Image.Resampling.LANCZOS)
    m_512 = m_img.resize((512, 512), Image.Resampling.LANCZOS)
    orm_512 = Image.merge("RGB", (ao_512, r_512, m_512))

    h_512 = np.asarray(h_img.resize((512, 512), Image.Resampling.LANCZOS), dtype=np.float32) / 255.0
    nrm_512, mean_slope = _bilateral_normal_from_height(h_512, strength=0.72, target_mean_slope=0.056)
    assert mean_slope <= 0.08, f"Automotive normal mean_slope={mean_slope:.4f} > 0.08!"

    alb_fp = os.path.join(TRAFFIC_DIR, "vn_traffic_auto_atlas_albedo.jpg")
    orm_fp = os.path.join(TRAFFIC_DIR, "vn_traffic_auto_atlas_orm.png")
    nrm_fp = os.path.join(TRAFFIC_DIR, "vn_traffic_auto_atlas_normal.png")

    save_baseline_jpeg(alb_1024, alb_fp, quality=88)
    orm_512.save(orm_fp, format="PNG", optimize=True)
    nrm_512.save(nrm_fp, format="PNG", optimize=True)

    write_vram_tex_import(alb_fp, is_normal=False)
    write_vram_tex_import(orm_fp, is_normal=False)
    write_vram_tex_import(nrm_fp, is_normal=True)  # compress/high_quality=true!

    # Render QA comparison sheet (Albedo | ORM | Normal)
    qa = Image.new("RGB", (1536, 512), (24, 26, 30))
    qa.paste(alb_1024.resize((512, 512), Image.Resampling.LANCZOS), (0, 0))
    qa.paste(orm_512, (512, 0))
    qa.paste(nrm_512, (1024, 0))
    qa.save(os.path.join(QA_DIR, "qa_traffic_auto_atlas.png"), format="PNG")

    print(
        f"  [OK] vn_traffic_auto_atlas_albedo.jpg (1024, {os.path.getsize(alb_fp)/1024:.1f} KB) | "
        f"orm.png (512, {os.path.getsize(orm_fp)/1024:.1f} KB) | "
        f"normal.png (512, {os.path.getsize(nrm_fp)/1024:.1f} KB, mean_slope={mean_slope:.4f} <= 0.08, HQ=true)"
    )


# ===========================================================================
# DELIVERABLE 4 ATLAS: 4-ROOM VIETNAMESE PARALLAX INTERIOR ATLAS
# ===========================================================================

def _build_vn_menu_textures_for_parallax() -> None:
    """Create crisp brand-free Vietnamese menu & poster textures in _staging for Cycles room renders."""
    from PIL import Image, ImageDraw
    os.makedirs(PARALLAX_RAW_DIR, exist_ok=True)

    # 1. Quan Pho red-gold menu sign
    m1 = Image.new("RGB", (512, 256), (146, 28, 22))
    d1 = ImageDraw.Draw(m1)
    d1.rectangle([10, 10, 502, 246], outline=(232, 186, 58), width=6)
    d1.text((48, 24), "PHO BO - BUN BO", fill=(246, 214, 92), font=_load_bold_font(44))
    d1.text((42, 92), "Tai - Nam - Gau - Gan ...... 45K", fill=(242, 238, 222), font=_load_bold_font(26))
    d1.text((42, 134), "Bun Bo Dac Biet ............ 50K", fill=(242, 238, 222), font=_load_bold_font(26))
    d1.text((42, 176), "Tra Da / Nuoc Mia .......... 10K", fill=(238, 226, 176), font=_load_bold_font(26))
    m1.save(os.path.join(PARALLAX_RAW_DIR, "tex_menu_pho.png"))

    # 2. Quan Ca Phe chalkboard menu
    m2 = Image.new("RGB", (512, 256), (34, 38, 36))
    d2 = ImageDraw.Draw(m2)
    d2.rectangle([12, 12, 500, 244], outline=(168, 124, 72), width=8)
    d2.text((76, 24), "CA PHE CAO NGUYEN", fill=(238, 206, 132), font=_load_bold_font(36))
    d2.text((44, 88), "Ca Phe Sua Da .............. 25K", fill=(232, 230, 222), font=_load_bold_font(26))
    d2.text((44, 130), "Bac Xiu Da / Den Da ........ 22K", fill=(232, 230, 222), font=_load_bold_font(26))
    d2.text((44, 172), "Tra Dao Cam Sa ............. 30K", fill=(236, 194, 124), font=_load_bold_font(26))
    m2.save(os.path.join(PARALLAX_RAW_DIR, "tex_menu_cafe.png"))

    # 3. Highland landscape painting for Living Room / Office
    m3 = Image.new("RGB", (512, 320), (146, 178, 202))
    d3 = ImageDraw.Draw(m3)
    for yy in range(180):
        t = yy / 180.0
        d3.line([(0, yy), (512, yy)], fill=(int(128 + 86 * t), int(166 + 52 * t), int(198 + 22 * t)))
    d3.polygon([(0, 220), (95, 130), (210, 195), (340, 118), (455, 175), (512, 148), (512, 320), (0, 320)], fill=(78, 110, 102))
    d3.polygon([(0, 250), (130, 178), (275, 228), (410, 166), (512, 210), (512, 320), (0, 320)], fill=(54, 88, 66))
    d3.rectangle([0, 260, 512, 320], fill=(82, 116, 130))
    d3.ellipse([366, 48, 418, 100], fill=(246, 222, 152))
    m3.save(os.path.join(PARALLAX_RAW_DIR, "tex_painting_landscape.png"))


def _shade_parallax_emissive_side_margins(im_room):
    """QA-V0223-P2-01: Softly shade outer left/right wall margins (u<0.14, u>0.86) on emissive room tiles.

    Prevents steep ~60 deg oblique night views into ground-floor shophouse interiors from exposing a stark
    bright flat cream side wall, replacing it with warm shaded wall depth + subtle wainscot/shelf trim.
    """
    import numpy as np
    from PIL import Image

    arr = np.asarray(im_room.convert("RGB"), dtype=np.float32) / 255.0
    h, w, _ = arr.shape
    u = (np.arange(w, dtype=np.float32) + 0.5) / float(w)
    v = (np.arange(h, dtype=np.float32) + 0.5) / float(h)
    uu, vv = np.meshgrid(u, v)

    edge_d = np.minimum(uu, 1.0 - uu)
    # Smoothstep weight: 1.0 inside [0..0.13], gently tapering across [0.13..0.28] to avoid hard curtain seams
    t = np.clip((0.28 - edge_d) / (0.28 - 0.13), 0.0, 1.0)
    m_w = t * t * (3.0 - 2.0 * t)

    # Warm shaded side-wall factor: ~0.38 at extreme outer edge -> ~0.52 near u=0.14
    edge_t = np.clip(edge_d / 0.14, 0.0, 1.0)
    base_fac = 0.38 + 0.14 * edge_t

    # Subtle architectural wainscot/shelf/frame depth modulation (concentrated on mid side-wall height)
    wall_v = np.clip((vv - 0.10) / 0.12, 0.0, 1.0) * np.clip((0.92 - vv) / 0.12, 0.0, 1.0)
    arch_mod = np.ones((h, w), dtype=np.float32)
    arch_mod *= np.where(vv > 0.56, 0.91, 1.0)
    arch_mod *= np.where(vv < 0.15, 0.90, 1.0)
    # Subtle horizontal shelf / wainscot molding shadows along side walls
    arch_mod *= 1.0 - 0.12 * wall_v * np.exp(-((vv - 0.555) / 0.015) ** 2)
    arch_mod *= 1.0 - 0.09 * wall_v * np.exp(-((vv - 0.310) / 0.014) ** 2)
    # Very gentle corner pilaster depth near u=0.055
    arch_mod *= 1.0 - 0.08 * wall_v * np.exp(-((edge_d - 0.055) / 0.016) ** 2)

    shade_scalar = base_fac * arch_mod
    warm_tint = np.array([1.00, 0.92, 0.80], dtype=np.float32)[None, None, :]
    mul = (1.0 - m_w[:, :, None]) + m_w[:, :, None] * (shade_scalar[:, :, None] * warm_tint)

    out = np.clip(arr * mul * 255.0 + 0.5, 0.0, 255.0).astype(np.uint8)
    return Image.fromarray(out, mode="RGB")


def step_parallax_atlas(emissive_only: bool = False) -> None:
    import numpy as np
    from PIL import Image

    print("=== DELIVERABLE 4 ATLAS: 4-ROOM VIETNAMESE PARALLAX INTERIOR ATLAS ===")
    if not emissive_only:
        _build_vn_menu_textures_for_parallax()
        run_blender_worker("parallax")

    # Stitch 4 Cycles 512x512 tiles into 1024x1024 Albedo + 512x512 Emissive
    order = [
        ("room_pho",    (0, 0)),      # Top-Left (0,0)
        ("room_taphoa", (512, 0)),    # Top-Right (1,0)
        ("room_cafe",   (0, 512)),    # Bottom-Left (0,1)
        ("room_office", (512, 512)),  # Bottom-Right (1,1)
    ]
    alb_out = os.path.join(WORLD_TEX_DIR, "vn_parallax_interiors_albedo.jpg")
    emi_out = os.path.join(WORLD_TEX_DIR, "vn_parallax_interiors_emissive.png")

    emi = Image.new("RGB", (1024, 1024), (0, 0, 0))
    margin_stats = []
    if emissive_only:
        alb = Image.open(alb_out).convert("RGB")
        for rname, (ox, oy) in order:
            e_fp = os.path.join(PARALLAX_RAW_DIR, f"{rname}_emissive.png")
            assert os.path.isfile(e_fp), f"Missing cached raw emissive tile: {e_fp}"
            im_e_raw = Image.open(e_fp).convert("RGB").resize((512, 512), Image.Resampling.LANCZOS)
            im_e = _shade_parallax_emissive_side_margins(im_e_raw)
            a_raw = np.asarray(im_e_raw, dtype=np.float32) / 255.0
            a_shd = np.asarray(im_e, dtype=np.float32) / 255.0
            m_cols = list(range(0, int(512 * 0.14))) + list(range(int(512 * 0.86), 512))
            margin_stats.append((rname, float(a_raw[:, m_cols].mean()), float(a_shd[:, m_cols].mean())))
            emi.paste(im_e, (ox, oy))
        emi_512 = emi.resize((512, 512), Image.Resampling.LANCZOS)
        emi_512.save(emi_out, format="PNG", optimize=True)
    else:
        alb = Image.new("RGB", (1024, 1024), (40, 38, 34))
        for rname, (ox, oy) in order:
            a_fp = os.path.join(PARALLAX_RAW_DIR, f"{rname}_albedo.png")
            e_fp = os.path.join(PARALLAX_RAW_DIR, f"{rname}_emissive.png")
            im_a = Image.open(a_fp).convert("RGB").resize((512, 512), Image.Resampling.LANCZOS)
            im_e = _shade_parallax_emissive_side_margins(
                Image.open(e_fp).convert("RGB").resize((512, 512), Image.Resampling.LANCZOS)
            )
            alb.paste(im_a, (ox, oy))
            emi.paste(im_e, (ox, oy))
        emi_512 = emi.resize((512, 512), Image.Resampling.LANCZOS)
        save_baseline_jpeg(alb, alb_out, quality=88)
        emi_512.save(emi_out, format="PNG", optimize=True)
        write_vram_tex_import(alb_out, is_normal=False)
        write_vram_tex_import(emi_out, is_normal=False)

    # Save side-by-side QA sheet (Day Albedo | Night Emissive)
    qa = Image.new("RGB", (1536, 768), (18, 20, 24))
    qa.paste(alb.resize((768, 768), Image.Resampling.LANCZOS), (0, 0))
    qa.paste(emi_512.resize((768, 768), Image.Resampling.LANCZOS), (768, 0))
    qa.save(os.path.join(QA_DIR, "qa_parallax_interiors.png"), format="PNG")
    for rname, before_m, after_m in margin_stats:
        print(f"  [MARGIN] {rname:12s} outer u<0.14/u>0.86 mean luma: {before_m:.3f} -> {after_m:.3f} (ratio {after_m/max(1e-5, before_m):.2f})")
    print(
        f"  [OK] vn_parallax_interiors_emissive.png (512, {os.path.getsize(emi_out)/1024:.1f} KB"
        + (", emissive-only mode)" if emissive_only else f") | albedo.jpg (1024, {os.path.getsize(alb_out)/1024:.1f} KB)")
    )


# ===========================================================================
# DELIVERABLE 5 ATLAS: 2048x2048 PHOTOREAL BRANCH/TWIG FOLIAGE ATLAS
# ===========================================================================

def _alpha_dilate_foliage_rgba(arr_rgba, iterations: int = 28, bg_rgb=(44, 78, 32)):
    """Bleed opaque foliage RGB smoothly outward into alpha==0 pixels (eliminates mipmap halos)."""
    import numpy as np

    out = arr_rgba.copy()
    alpha = out[:, :, 3]
    rgb = out[:, :, :3].astype(np.float32)
    valid = alpha >= 24

    # Initialize empty pixels to natural deep foliage olive before dilation
    empty = ~valid
    rgb[empty, 0] = float(bg_rgb[0])
    rgb[empty, 1] = float(bg_rgb[1])
    rgb[empty, 2] = float(bg_rgb[2])

    cur_valid = valid.copy()
    cur_rgb = rgb.copy()
    shifts = [(-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)]
    for _ in range(iterations):
        need = ~cur_valid
        if not np.any(need):
            break
        acc = np.zeros_like(cur_rgb)
        cnt = np.zeros(cur_valid.shape, dtype=np.float32)
        for dy, dx in shifts:
            v_sh = np.roll(np.roll(cur_valid, dy, axis=0), dx, axis=1)
            r_sh = np.roll(np.roll(cur_rgb, dy, axis=0), dx, axis=1)
            m = need & v_sh
            if np.any(m):
                acc[m] += r_sh[m]
                cnt[m] += 1.0
        fill_mask = cnt > 0.0
        if not np.any(fill_mask):
            break
        cur_rgb[fill_mask] = acc[fill_mask] / cnt[fill_mask, None]
        cur_valid[fill_mask] = True

    # Also clean semi-transparent fringe pixels (0 < alpha < 40) slightly toward dilated leaf color
    fringe = (alpha > 0) & (alpha < 40)
    if np.any(fringe):
        cur_rgb[fringe] = cur_rgb[fringe] * 0.75 + rgb[fringe] * 0.25

    out[:, :, :3] = np.rint(np.clip(cur_rgb, 0.0, 255.0)).astype(np.uint8)
    # Sharpen alpha edge slightly to eliminate soft muddy borders under alpha_scissor
    out[:, :, 3] = np.where(alpha < 12, 0, alpha)
    return out


def step_foliage_atlas(reuse_raw: bool = False) -> None:
    import numpy as np
    from PIL import Image

    print("=== DELIVERABLE 5 ATLAS: 2048x2048 REAL-BRANCH FOLIAGE ATLAS ===")
    os.makedirs(FOLIAGE_RAW_DIR, exist_ok=True)
    if not reuse_raw:
        run_blender_worker("foliage")

    quads = [
        ("quad_tl_broadleaf.png",     (0, 0)),
        ("quad_tr_palm_frond.png",    (1024, 0)),
        ("quad_bl_bougainvillea.png", (0, 1024)),
        ("quad_br_rubber_shade.png",  (1024, 1024)),
    ]
    atlas = np.zeros((2048, 2048, 4), dtype=np.uint8)
    pad = 32  # 32px transparent gutter per side (64px between quadrants) prevents mipmap bleed!
    inner = 1024 - 2 * pad
    for fname, (ox, oy) in quads:
        fp = os.path.join(FOLIAGE_RAW_DIR, fname)
        im = Image.open(fp).convert("RGBA").resize((inner, inner), Image.Resampling.LANCZOS)
        atlas[oy + pad:oy + pad + inner, ox + pad:ox + pad + inner, :] = np.asarray(im, dtype=np.uint8)

    # Calibrate Rev 6.2 natural tropical foliage saturation & luminance (strictly <= 0.62 mean sat, p95 <= 0.80)
    op = atlas[:, :, 3] > 115
    sats = []
    max_chs = []
    for r8, g8, b8 in atlas[op][::17, :3]:
        r, g, b = r8 / 255.0, g8 / 255.0, b8 / 255.0
        sats.append(colorsys.rgb_to_hsv(r, g, b)[1])
        max_chs.append(max(r, g, b))
    mean_sat = sum(sats) / max(1, len(sats))
    max_chs.sort()
    p95 = max_chs[int(0.95 * len(max_chs))]
    print(f"  [FOLIAGE RAW] mean_hsv_sat={mean_sat:.3f} | p95_srgb={p95:.3f} | opaque={op.mean()*100:.1f}%")

    # Gentle natural desaturation if mean_sat > 0.56 so Rev 6.2 gate passes with huge margin
    if mean_sat > 0.54:
        rgb_f = atlas[:, :, :3].astype(np.float32)
        luma = 0.2126 * rgb_f[:, :, 0] + 0.7152 * rgb_f[:, :, 1] + 0.0722 * rgb_f[:, :, 2]
        blend = 0.82
        rgb_f = luma[:, :, None] * (1.0 - blend) + rgb_f * blend
        atlas[:, :, :3] = np.rint(np.clip(rgb_f, 0.0, 255.0)).astype(np.uint8)

    # Apply 28-pass foliage-green alpha dilation (zero dark/white mipmap fringe!)
    atlas_dil = _alpha_dilate_foliage_rgba(atlas, iterations=28, bg_rgb=(44, 78, 32))

    # Re-measure final Rev 6.2 metrics
    op2 = atlas_dil[:, :, 3] > 115
    sats2 = [colorsys.rgb_to_hsv(r8 / 255.0, g8 / 255.0, b8 / 255.0)[1] for r8, g8, b8 in atlas_dil[op2][::17, :3]]
    mean_sat2 = sum(sats2) / max(1, len(sats2))
    zero_a = atlas_dil[:, :, 3] == 0
    mean_g_zero = float(atlas_dil[zero_a, 1].mean()) if np.any(zero_a) else 78.0
    assert mean_sat2 <= 0.60, f"Foliage atlas mean HSV sat {mean_sat2:.3f} > 0.60"
    assert mean_g_zero >= 25.0, f"Alpha-dilated zero-alpha mean_g={mean_g_zero:.1f} too dark"

    out_fp = os.path.join(WORLD_TEX_DIR, "vn_foliage_atlas_rgba.png")
    Image.fromarray(atlas_dil, mode="RGBA").save(out_fp, format="PNG", optimize=True)
    # Keep size_limit=0 (full 2048!) and mipmaps/limit=3 for lush distant tree silhouettes!
    write_vram_tex_import(out_fp, is_normal=False, mipmaps_limit=3, size_limit=0)

    # Build Visual QA sheet: full 2048 composited over sky-blue + 1:1 close-up crops from each quadrant!
    im_final = Image.fromarray(atlas_dil, mode="RGBA")
    bg_sky = Image.new("RGBA", (1024, 1024), (118, 168, 212, 255))
    comp_full = Image.alpha_composite(bg_sky, im_final.resize((1024, 1024), Image.Resampling.LANCZOS)).convert("RGB")
    qa = Image.new("RGB", (1536, 1024), (24, 30, 26))
    qa.paste(comp_full, (0, 0))
    # 4 crisp 256x256 1:1 native-pixel zoom crops (from 2048x2048!) on right panel
    crop_boxes = [
        (240, 240, 752, 752),      # TL broadleaf zoom
        (1260, 240, 1772, 752),    # TR palm frond zoom
        (240, 1260, 752, 1772),    # BL bougainvillea zoom
        (1260, 1260, 1772, 1772),  # BR rubber/orchard zoom
    ]
    for idx, box in enumerate(crop_boxes):
        cr = im_final.crop(box)
        bg_c = Image.new("RGBA", cr.size, (118, 168, 212, 255))
        cr_c = Image.alpha_composite(bg_c, cr).convert("RGB").resize((256, 256), Image.Resampling.LANCZOS)
        qa.paste(cr_c, (1024 + (idx % 2) * 256, (idx // 2) * 256))
    # Also show dark-bg crop at bottom right to check alpha edges for zero white halo!
    bg_dark = Image.new("RGBA", (512, 512), (24, 32, 28, 255))
    qa.paste(Image.alpha_composite(bg_dark, im_final.resize((512, 512), Image.Resampling.LANCZOS)).convert("RGB"), (1024, 512))
    qa.save(os.path.join(QA_DIR, "qa_foliage_atlas_2k.png"), format="PNG")

    print(
        f"  [OK] vn_foliage_atlas_rgba.png (2048x2048, {os.path.getsize(out_fp)/1024/1024:.2f} MB) | "
        f"mean_hsv_sat={mean_sat2:.3f} <= 0.62 | alpha0_mean_g={mean_g_zero:.1f}"
    )


# ===========================================================================
# BLENDER 5.3 WORKER MODES (EXR Processing, 4-Room Cycles Parallax, 2K Foliage)
# ===========================================================================

def _blender_clear_scene():
    import bpy
    if bpy.context.mode != "OBJECT":
        try:
            bpy.ops.object.mode_set(mode="OBJECT")
        except Exception:
            pass
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    active_w = bpy.context.scene.world if bpy.context.scene else None
    for col in (
        bpy.data.meshes, bpy.data.materials, bpy.data.images,
        bpy.data.lights, bpy.data.cameras, bpy.data.curves,
        bpy.data.node_groups, bpy.data.worlds,
    ):
        for item in list(col):
            if col is bpy.data.worlds and item == active_w:
                continue
            try:
                if item.users == 0:
                    col.remove(item)
            except Exception:
                pass


def _blender_worker_hdri():
    """Load downloaded Poly Haven 2k EXR skies (or Cycles Nishita fallback), calibrate clean
    Vietnamese horizon bounce & linear HDR range, save 16-bit half-float ZIP OpenEXR (TinyEXR safe!),
    and render multi-exposure + chrome-sphere QA contact sheet."""
    import bpy
    import numpy as np

    with open(os.path.join(HDRI_SRC_DIR, "hdri_manifest.json"), "r", encoding="utf-8") as f:
        manifest = json.load(f)

    qa_tiles = []
    for slot in ("day", "sunset", "night"):
        _blender_clear_scene()
        ent = manifest[slot]
        src_fp = ent.get("src_path")
        out_fp = ent["out_path"]
        W, H = 2048, 1024

        if src_fp and os.path.isfile(src_fp):
            img = bpy.data.images.load(src_fp)
            if img.size[0] != W or img.size[1] != H:
                img.scale(W, H)
            px = np.array(img.pixels[:], dtype=np.float32).reshape((H, W, 4))
            bpy.data.images.remove(img)
        else:
            # Genuine Cycles Nishita HDRI fallback (equirectangular 2048x1024)
            sc = bpy.context.scene
            sc.render.engine = "CYCLES"
            sc.cycles.device = "CPU"
            sc.cycles.samples = 16
            sc.render.resolution_x = W
            sc.render.resolution_y = H
            if sc.world is None:
                sc.world = bpy.data.worlds.new("FallbackSky")
            sc.world.use_nodes = True
            nt = sc.world.node_tree
            nt.nodes.clear()
            wout = nt.nodes.new("ShaderNodeOutputWorld")
            wbg = nt.nodes.new("ShaderNodeBackground")
            sky = nt.nodes.new("ShaderNodeTexSky")
            sky.sky_type = "NISHITA"
            sky.sun_disc = (slot != "night")
            sky.sun_elevation = math.radians(38.0 if slot == "day" else (6.0 if slot == "sunset" else -14.0))
            sky.sun_rotation = math.radians(-35.0)
            wbg.inputs["Strength"].default_value = 1.0 if slot != "night" else 0.08
            nt.links.new(sky.outputs["Color"], wbg.inputs["Color"])
            nt.links.new(wbg.outputs["Background"], wout.inputs["Surface"])
            cam_d = bpy.data.cameras.new("EqCam")
            cam_d.type = "PANO"
            cam_d.panorama_type = "EQUIRECTANGULAR"
            cam_o = bpy.data.objects.new("EqCam", cam_d)
            bpy.context.collection.objects.link(cam_o)
            cam_o.rotation_euler = (math.radians(90.0), 0.0, 0.0)
            sc.camera = cam_o
            tmp_exr = os.path.join(HDRI_SRC_DIR, f"fallback_{slot}.exr")
            sc.render.image_settings.file_format = "OPEN_EXR"
            sc.render.image_settings.color_depth = "16"
            sc.render.image_settings.exr_codec = "ZIP"
            sc.render.filepath = tmp_exr
            bpy.ops.render.render(write_still=True)
            img = bpy.data.images.load(tmp_exr)
            px = np.array(img.pixels[:], dtype=np.float32).reshape((H, W, 4))
            bpy.data.images.remove(img)

        # Clean finite clamp (avoid NaN/Inf in any HDRI source)
        px = np.nan_to_num(px, nan=0.0, posinf=65000.0, neginf=0.0)
        px = np.maximum(px, 0.0)
        px[:, :, 3] = 1.0

        # Smooth below-horizon ground reflection bounce (row 0 = nadir, row H/2 = horizon, row H-1 = zenith)
        # Keep upper sky (rows >= H//2) 100% authentic Poly Haven HDRI!
        # Gently blend lower hemisphere (rows < H//2 - 8) toward clean tropical ground bounce color
        # so glossy car paint & bus glass reflect authentic dark asphalt/warm tropical ground.
        ground_col = {
            "day":    np.array([0.16, 0.17, 0.16], dtype=np.float32),
            "sunset": np.array([0.12, 0.09, 0.07], dtype=np.float32),
            "night":  np.array([0.008, 0.010, 0.015], dtype=np.float32),
        }[slot]
        ys = np.arange(H, dtype=np.float32)
        # horizon at H/2; t=1 at nadir, t=0 at horizon
        t_low = np.clip((H * 0.495 - ys) / (H * 0.07), 0.0, 1.0)[:, None, None]
        t_low = t_low * t_low * (3.0 - 2.0 * t_low)
        # Preserve 25% of source lower tint + 75% clean ground bounce
        px[:, :, :3] = px[:, :, :3] * (1.0 - 0.80 * t_low) + ground_col[None, None, :] * (0.80 * t_low)

        # On Night HDRI, calibrate crisp deep-navy starry urban-tropical night luminance
        if slot == "night":
            # Deep crisp indigo night tint + controlled dark exposure (keeps HDR moon peak strong!)
            px[:, :, 0] *= 0.16
            px[:, :, 1] *= 0.21
            px[:, :, 2] *= 0.30
            # Subtle warm urban horizon glow hugging elevation 0..6 deg (v in [0.50..0.55])
            v_g = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None]
            h_band = np.exp(-((np.maximum(0.0, v_g - 0.50) / 0.032) ** 2)) * (v_g >= 0.495)
            px[:, :, 0] += h_band * 0.022
            px[:, :, 1] += h_band * 0.015
            px[:, :, 2] += h_band * 0.008
            max_val = float(px[:, :, :3].max())
            if max_val < 1.8:
                u_g = np.linspace(0.0, 1.0, W, dtype=np.float32)[None, :]
                d_moon = np.hypot((u_g - 0.28) * 2.0, (v_g - 0.68))
                moon_core = np.exp(-((d_moon / 0.009) ** 2)) * 4.2
                moon_halo = np.exp(-((d_moon / 0.065) ** 2)) * 0.10
                px[:, :, 0] += moon_core * 0.92 + moon_halo * 0.72
                px[:, :, 1] += moon_core * 0.96 + moon_halo * 0.84
                px[:, :, 2] += moon_core * 1.05 + moon_halo * 1.05
            max_val = float(px[:, :, :3].max())
            mean_upper = float(px[H // 2:, :, :3].mean())

        # Clamp to half-float safe range (< 60000) so 16-bit EXR never overflows to Inf!
        px = np.clip(px, 0.0, 50000.0)
        max_val = float(px[:, :, :3].max())
        assert max_val >= ent["min_hdr_max"], f"HDRI {slot} max={max_val:.2f} < {ent['min_hdr_max']}"

        # Save true linear 16-bit half-float ZIP OpenEXR via Image.save_render (100% TinyEXR & Blender 5.3 safe!)
        out_img = bpy.data.images.new(f"sky_vn_{slot}", width=W, height=H, alpha=False, float_buffer=True)
        out_img.colorspace_settings.name = "Linear Rec.709"
        out_img.pixels.foreach_set(px.ravel())

        sc = bpy.context.scene
        sc.view_settings.view_transform = "Raw"
        sc.view_settings.look = "None"
        sc.view_settings.exposure = 0.0
        sc.view_settings.gamma = 1.0
        sc.render.image_settings.file_format = "OPEN_EXR"
        sc.render.image_settings.color_mode = "RGB"
        sc.render.image_settings.color_depth = "16"
        sc.render.image_settings.exr_codec = "ZIP"
        os.makedirs(os.path.dirname(out_fp), exist_ok=True)
        out_img.save_render(out_fp, scene=sc)

        # Re-read exported EXR to confirm exact dimensions & true linear HDR range!
        chk = bpy.data.images.load(out_fp)
        cw, ch = chk.size[0], chk.size[1]
        cpx = np.array(chk.pixels[:], dtype=np.float32).reshape((ch, cw, 4))
        cmax = float(cpx[:, :, :3].max())
        cmean = float(cpx[ch // 2:, :, :3].mean())
        bpy.data.images.remove(chk)
        bpy.data.images.remove(out_img)
        print(
            f"[HDRI OK] {slot:6s} ({ent['source_id']}): {cw}x{ch} | "
            f"max={cmax:.2f} | upper_mean={cmean:.4f} | size={os.path.getsize(out_fp)/1024/1024:.2f} MB"
        )

        # Build tonemapped QA preview (top half = 0 EV or +2 EV night, bottom half = -4 EV sun/stars)
        def _aces_tonemap(lin_rgb, ev):
            x = lin_rgb * (2.0 ** ev)
            y = (x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14)
            y = np.clip(y, 0.0, 1.0)
            return np.power(y, 1.0 / 2.2)

        ev0 = 1.6 if slot == "night" else (-0.4 if slot == "day" else -0.2)
        ev1 = -2.2 if slot == "night" else -5.0
        tm0 = _aces_tonemap(cpx[::2, ::2, :3], ev0)  # 512x1024
        tm1 = _aces_tonemap(cpx[::2, ::2, :3], ev1)
        qa_tiles.append((tm0, tm1))

    # Assemble 3x2 HDRI QA sheet (2048x1536 -> 1536x768)
    tw, th = 640, 320
    sheet = np.zeros((th * 3, tw * 2, 4), dtype=np.float32)
    sheet[:, :, 3] = 1.0
    for idx, (tm0, tm1) in enumerate(qa_tiles):
        # Subsample cleanly from (512, 1024) -> (320, 640)
        ys = np.linspace(0, tm0.shape[0] - 1, th).astype(int)
        xs = np.linspace(0, tm0.shape[1] - 1, tw).astype(int)
        r_row = (2 - idx) * th  # Blender bottom-left origin: day on top!
        sheet[r_row:r_row + th, 0:tw, :3] = tm0[np.ix_(ys, xs)]
        sheet[r_row:r_row + th, tw:tw * 2, :3] = tm1[np.ix_(ys, xs)]

    qa_fp = os.path.join(QA_DIR, "qa_hdri_skies.png")
    qimg = bpy.data.images.new("QA_HDRI", width=tw * 2, height=th * 3, alpha=True)
    qimg.pixels.foreach_set(sheet.ravel())
    qimg.filepath_raw = qa_fp
    qimg.file_format = "PNG"
    qimg.save()
    bpy.data.images.remove(qimg)
    print(f"[HDRI QA] Saved {qa_fp}")


# --- Blender Cycles 4-Room Interior Parallax Builder ---

def _make_cycles_mat(name, color, roughness=0.75, metallic=0.0, emission=None, em_strength=0.0, tex_path=None, checker=None):
    import bpy
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    bsdf.inputs["Base Color"].default_value = (*color[:3], 1.0)
    bsdf.inputs["Roughness"].default_value = float(roughness)
    bsdf.inputs["Metallic"].default_value = float(metallic)
    if tex_path and os.path.isfile(tex_path):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(tex_path, check_existing=True)
        nt.links.new(t.outputs["Color"], bsdf.inputs["Base Color"])
    elif checker is not None:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        chk = nt.nodes.new("ShaderNodeTexChecker")
        chk.inputs["Scale"].default_value = float(checker["scale"])
        chk.inputs["Color1"].default_value = (*checker["c1"], 1.0)
        chk.inputs["Color2"].default_value = (*checker["c2"], 1.0)
        nt.links.new(tc.outputs["Generated"], chk.inputs["Vector"])
        nt.links.new(chk.outputs["Color"], bsdf.inputs["Base Color"])
    if emission is not None and em_strength > 0.0:
        bsdf.inputs["Emission Color"].default_value = (*emission[:3], 1.0)
        bsdf.inputs["Emission Strength"].default_value = float(em_strength)
    return mat


def _add_cube(name, loc, scale, mat, rot=(0.0, 0.0, 0.0)):
    import bpy
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    o.scale = scale
    o.data.materials.append(mat)
    return o


def _add_cyl(name, loc, rad, depth, mat, rot=(0.0, 0.0, 0.0), verts=16):
    import bpy
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=rad, depth=depth, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    o.data.materials.append(mat)
    return o


def _add_plane_picture(name, loc, w, h, mat, facing="-Y"):
    import bpy
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=loc)
    o = bpy.context.active_object
    o.name = name
    o.scale = (w, h, 1.0)
    if facing == "-Y":
        o.rotation_euler = (math.radians(90.0), 0.0, 0.0)
    elif facing == "+X":
        o.rotation_euler = (math.radians(90.0), 0.0, math.radians(90.0))
    elif facing == "-X":
        o.rotation_euler = (math.radians(90.0), 0.0, math.radians(-90.0))
    o.data.materials.append(mat)
    return o


def _build_room_shell(m_wall, m_dado, m_floor, m_ceil):
    """Build exact 2x2x2 cube room: x in [-1,1], y in [0,2] (camera at y=-1 looking +Y,
    wait: for exact [0.25..0.75] back wall with 90-deg FOV camera at y=-1 looking +Y,
    front plane is y=0 (dist=1) and back wall is y=+1 (dist=2) -> room spans y in [0.0..1.0]!)."""
    # Back wall at y = +1.0
    _add_cube("BackWall",  (0.0, 1.03, 0.0), (2.06, 0.06, 2.06), m_wall)
    _add_cube("BackDado",  (0.0, 0.995, -0.52), (2.02, 0.02, 0.96), m_dado)
    # Left & Right walls at x = +-1.0 (y in [0..1])
    _add_cube("LeftWall",  (-1.03, 0.50, 0.0), (0.06, 1.06, 2.06), m_wall)
    _add_cube("LeftDado",  (-0.995, 0.50, -0.52), (0.02, 1.02, 0.96), m_dado)
    _add_cube("RightWall", (+1.03, 0.50, 0.0), (0.06, 1.06, 2.06), m_wall)
    _add_cube("RightDado", (+0.995, 0.50, -0.52), (0.02, 1.02, 0.96), m_dado)
    # Floor at z = -1.0, Ceiling at z = +1.0
    _add_cube("Floor",     (0.0, 0.50, -1.03), (2.06, 1.06, 0.06), m_floor)
    _add_cube("Ceiling",   (0.0, 0.50, +1.03), (2.06, 1.06, 0.06), m_ceil)


def _setup_parallax_camera_and_render(res=512, samples=32):
    import bpy
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = int(samples)
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 4
    sc.cycles.diffuse_bounces = 3
    sc.cycles.glossy_bounces = 2
    sc.render.resolution_x = res
    sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.exposure = -0.35

    if sc.world is None:
        sc.world = bpy.data.worlds.new("RoomWorld")
    sc.world.use_nodes = True
    wnt = sc.world.node_tree
    wnt.nodes.clear()
    wo = wnt.nodes.new("ShaderNodeOutputWorld")
    wb = wnt.nodes.new("ShaderNodeBackground")
    wb.inputs["Color"].default_value = (0.02, 0.02, 0.02, 1.0)
    wb.inputs["Strength"].default_value = 0.0
    wnt.links.new(wb.outputs["Background"], wo.inputs["Surface"])

    # Exact 90-degree FOV square camera at (0, -1.0, 0) looking along +Y!
    # Front aperture y=0 (dist=1, half-size=1 -> fills [0..1]); back wall y=+1 (dist=2 -> fills [0.25..0.75])!
    cam_d = bpy.data.cameras.new("RoomCam")
    cam_d.sensor_width = 36.0
    cam_d.lens = 18.0
    cam_d.clip_start = 0.05
    cam_o = bpy.data.objects.new("RoomCam", cam_d)
    bpy.context.collection.objects.link(cam_o)
    cam_o.location = (0.0, -1.0, 0.0)
    cam_o.rotation_euler = (math.radians(90.0), 0.0, 0.0)
    sc.camera = cam_o
    return sc


def _add_area_light(name, loc, energy, size_x, size_y, color=(1.0, 0.96, 0.88), rot=(0.0, 0.0, 0.0)):
    import bpy
    ld = bpy.data.lights.new(name, type="AREA")
    ld.shape = "RECTANGLE"
    ld.energy = float(energy)
    ld.size = float(size_x)
    ld.size_y = float(size_y)
    ld.color = color
    lo = bpy.data.objects.new(name, ld)
    bpy.context.collection.objects.link(lo)
    lo.location = loc
    lo.rotation_euler = rot
    return lo


def _blender_worker_parallax():
    import bpy
    rng = random.Random(20260223)

    rooms = ["room_pho", "room_taphoa", "room_cafe", "room_office"]
    for rname in rooms:
        _blender_clear_scene()
        sc = _setup_parallax_camera_and_render(res=512, samples=32)

        m_inox = _make_cycles_mat("Inox", (0.72, 0.75, 0.78), roughness=0.22, metallic=0.88)
        m_wood = _make_cycles_mat("Wood", (0.28, 0.16, 0.09), roughness=0.58, metallic=0.0)
        m_dark = _make_cycles_mat("Dark", (0.08, 0.08, 0.09), roughness=0.65, metallic=0.1)
        m_glass = _make_cycles_mat("Glass", (0.78, 0.86, 0.90), roughness=0.10, metallic=0.15)
        m_red_pl = _make_cycles_mat("RedPlastic", (0.64, 0.10, 0.10), roughness=0.45)
        m_blue_pl = _make_cycles_mat("BluePlastic", (0.10, 0.34, 0.66), roughness=0.45)
        m_white = _make_cycles_mat("WarmWhite", (0.76, 0.74, 0.68), roughness=0.82)
        m_bulb_cool = _make_cycles_mat("TubeCool", (0.96, 0.98, 1.0), roughness=0.2, emission=(0.95, 0.98, 1.0), em_strength=6.5)
        m_bulb_warm = _make_cycles_mat("BulbWarm", (1.0, 0.84, 0.56), roughness=0.2, emission=(1.0, 0.78, 0.42), em_strength=8.5)

        if rname == "room_pho":
            m_wall = _make_cycles_mat("PhoWall", (0.66, 0.74, 0.66), roughness=0.84)
            m_dado = _make_cycles_mat("PhoTile", (0.74, 0.72, 0.66), roughness=0.35, checker={"scale": 14.0, "c1": (0.76, 0.74, 0.68), "c2": (0.68, 0.66, 0.60)})
            m_floor = _make_cycles_mat("PhoFloor", (0.58, 0.46, 0.36), roughness=0.42, checker={"scale": 10.0, "c1": (0.62, 0.54, 0.44), "c2": (0.44, 0.28, 0.20)})
            m_ceil = _make_cycles_mat("PhoCeil", (0.76, 0.76, 0.74), roughness=0.88)
            _build_room_shell(m_wall, m_dado, m_floor, m_ceil)
            # Fluorescent ceiling tubes + mint ceiling fan
            _add_cube("Tube1", (-0.42, 0.50, 0.96), (0.07, 0.76, 0.04), m_bulb_cool)
            _add_cube("Tube2", (+0.42, 0.50, 0.96), (0.07, 0.76, 0.04), m_bulb_cool)
            _add_cyl("FanHub", (0.0, 0.50, 0.88), 0.07, 0.14, m_wall)
            for ang in (0, 120, 240):
                _add_cube(f"Blade{ang}", (math.cos(math.radians(ang)) * 0.20, 0.50 + math.sin(math.radians(ang)) * 0.20, 0.84), (0.36, 0.07, 0.012), m_wall, rot=(0, 0, math.radians(ang)))
            # Red-Gold Pho menu board on back wall
            m_menu = _make_cycles_mat("PhoMenu", (0.7, 0.2, 0.2), roughness=0.50, tex_path=os.path.join(PARALLAX_RAW_DIR, "tex_menu_pho.png"))
            _add_plane_picture("PhoMenuBoard", (0.05, 0.97, 0.38), 1.12, 0.54, m_menu, facing="-Y")
            # Stainless noodle cart + gleaming broth pot on back-left
            _add_cube("CartBase", (-0.42, 0.76, -0.58), (0.86, 0.42, 0.78), m_inox)
            _add_cube("CartGlass", (-0.42, 0.76, -0.02), (0.82, 0.38, 0.34), m_glass)
            _add_cyl("BrothPot", (+0.34, 0.76, -0.64), 0.22, 0.44, m_inox)
            _add_cube("PotStand", (+0.34, 0.76, -0.90), (0.50, 0.44, 0.18), m_inox)
            # Two stainless folding tables + red/blue low Vietnamese plastic stools + pho bowls!
            for tx, sx_m in ((-0.46, m_red_pl), (+0.46, m_blue_pl)):
                _add_cube(f"TblTop{tx}", (tx, 0.42, -0.56), (0.50, 0.34, 0.025), m_inox)
                _add_cyl(f"TblLegL{tx}", (tx - 0.18, 0.42, -0.78), 0.015, 0.44, m_inox)
                _add_cyl(f"TblLegR{tx}", (tx + 0.18, 0.42, -0.78), 0.015, 0.44, m_inox)
                _add_cyl(f"Bowl{tx}", (tx - 0.08, 0.42, -0.51), 0.08, 0.06, m_white)
                _add_cyl(f"Cup{tx}",  (tx + 0.12, 0.42, -0.51), 0.035, 0.07, m_glass)
                _add_cube(f"StoolA{tx}", (tx - 0.16, 0.24, -0.87), (0.16, 0.16, 0.24), sx_m)
                _add_cube(f"StoolB{tx}", (tx + 0.16, 0.24, -0.87), (0.16, 0.16, 0.24), sx_m)
            # Right wall drink cooler + shelf
            _add_cube("Cooler", (0.88, 0.62, -0.34), (0.24, 0.44, 1.24), m_white)
            _add_cube("CoolerGlow", (0.75, 0.62, -0.22), (0.02, 0.36, 0.90), m_bulb_cool)
            _add_area_light("DayFront", (0.0, -0.35, 0.15), 26.0, 1.6, 1.4, (0.98, 0.98, 1.0), rot=(math.radians(90), 0, 0))
            _add_area_light("IntWarm",  (0.0, 0.50, 0.90), 22.0, 1.4, 0.7, (1.0, 0.94, 0.80))

        elif rname == "room_taphoa":
            m_wall = _make_cycles_mat("TapWall", (0.74, 0.72, 0.64), roughness=0.85)
            m_dado = _make_cycles_mat("TapDado", (0.66, 0.64, 0.58), roughness=0.50)
            m_floor = _make_cycles_mat("TapFloor", (0.64, 0.62, 0.56), roughness=0.40, checker={"scale": 12.0, "c1": (0.66, 0.64, 0.58), "c2": (0.58, 0.56, 0.50)})
            m_ceil = _make_cycles_mat("TapCeil", (0.78, 0.78, 0.76), roughness=0.88)
            _build_room_shell(m_wall, m_dado, m_floor, m_ceil)
            _add_cube("TubeA", (-0.44, 0.45, 0.96), (0.08, 0.80, 0.04), m_bulb_cool)
            _add_cube("TubeB", (+0.44, 0.45, 0.96), (0.08, 0.80, 0.04), m_bulb_cool)
            # Packed 5-tier colorful grocery shelves on BACK, LEFT & RIGHT walls (brand-free color blocks!)
            palette = [
                _make_cycles_mat(f"Pkg{i}", c, roughness=0.48)
                for i, c in enumerate([
                    (0.76, 0.16, 0.14), (0.14, 0.42, 0.72), (0.82, 0.64, 0.12),
                    (0.18, 0.58, 0.26), (0.78, 0.36, 0.12), (0.76, 0.74, 0.68),
                    (0.56, 0.22, 0.58), (0.14, 0.56, 0.60),
                ])
            ]
            # Back wall shelving rack
            for sz in (-0.72, -0.36, 0.00, 0.36, 0.68):
                _add_cube(f"BSh{sz}", (0.0, 0.88, sz), (1.88, 0.22, 0.03), m_inox)
                cx_p = -0.82
                while cx_p < 0.78:
                    pw = rng.uniform(0.10, 0.18)
                    ph = rng.uniform(0.16, 0.28)
                    _add_cube(f"BPkg_{sz}_{cx_p:.2f}", (cx_p + pw * 0.5, 0.86, sz + 0.02 + ph * 0.5), (pw * 0.88, 0.16, ph), rng.choice(palette))
                    cx_p += pw + 0.025
            # Left & Right side shelving
            for side in (-1, 1):
                for sz in (-0.64, -0.22, 0.20, 0.60):
                    _add_cube(f"SSh_{side}_{sz}", (side * 0.88, 0.42, sz), (0.22, 0.76, 0.03), m_inox)
                    cy_p = 0.08
                    while cy_p < 0.72:
                        pw = rng.uniform(0.11, 0.17)
                        ph = rng.uniform(0.16, 0.26)
                        _add_cube(f"SPkg_{side}_{sz}_{cy_p:.2f}", (side * 0.86, cy_p + pw * 0.5, sz + 0.02 + ph * 0.5), (0.15, pw * 0.85, ph), rng.choice(palette))
                        cy_p += pw + 0.03
            # Wooden glass-top shop counter + stacked drink cases on floor
            _add_cube("ShopCounter", (-0.18, 0.46, -0.68), (0.94, 0.34, 0.60), m_wood)
            _add_cube("CounterTop",  (-0.18, 0.46, -0.36), (0.96, 0.36, 0.04), m_glass)
            _add_cube("Case1", (0.52, 0.36, -0.82), (0.34, 0.26, 0.32), palette[4])
            _add_cube("Case2", (0.52, 0.36, -0.54), (0.32, 0.24, 0.22), palette[0])
            _add_area_light("DayFront", (0.0, -0.35, 0.15), 28.0, 1.6, 1.4, (0.98, 0.99, 1.0), rot=(math.radians(90), 0, 0))
            _add_area_light("IntBright", (0.0, 0.50, 0.90), 26.0, 1.5, 0.8, (0.98, 0.96, 0.90))

        elif rname == "room_cafe":
            m_wall = _make_cycles_mat("CafeBrick", (0.42, 0.24, 0.16), roughness=0.84, checker={"scale": 18.0, "c1": (0.44, 0.25, 0.17), "c2": (0.36, 0.20, 0.13)})
            m_dado = _make_cycles_mat("CafeWood", (0.24, 0.14, 0.08), roughness=0.60)
            m_floor = _make_cycles_mat("CafeFloor", (0.32, 0.22, 0.14), roughness=0.48, checker={"scale": 10.0, "c1": (0.36, 0.24, 0.16), "c2": (0.26, 0.18, 0.12)})
            m_ceil = _make_cycles_mat("CafeCeil", (0.20, 0.14, 0.10), roughness=0.82)
            _build_room_shell(m_wall, m_dado, m_floor, m_ceil)
            # 3 warm amber Edison pendant lights hanging from slatted wood ceiling
            for px in (-0.52, 0.0, +0.52):
                _add_cyl(f"Cord{px}", (px, 0.52, 0.80), 0.008, 0.40, m_dark)
                _add_cyl(f"Shade{px}", (px, 0.52, 0.62), 0.10, 0.08, m_dark)
                _add_cyl(f"Bulb{px}", (px, 0.52, 0.56), 0.055, 0.09, m_bulb_warm)
            # Chalkboard cafe menu on back wall
            m_cmenu = _make_cycles_mat("CafeMenu", (0.2, 0.2, 0.2), roughness=0.65, tex_path=os.path.join(PARALLAX_RAW_DIR, "tex_menu_cafe.png"))
            _add_plane_picture("CafeMenuBoard", (0.0, 0.97, 0.36), 1.16, 0.56, m_cmenu, facing="-Y")
            # Espresso bar counter + chrome espresso machine + glass pastry case
            _add_cube("BarCounter", (0.0, 0.76, -0.62), (1.72, 0.40, 0.74), m_wood)
            _add_cube("BarTop", (0.0, 0.76, -0.23), (1.76, 0.44, 0.05), m_white)
            _add_cube("Espresso", (-0.34, 0.76, -0.02), (0.42, 0.28, 0.36), m_inox)
            _add_cube("Pastry", (+0.38, 0.76, -0.04), (0.46, 0.28, 0.32), m_glass)
            # Cozy foreground round wooden tables & slim chairs + coffee cups
            for tx in (-0.48, +0.48):
                _add_cyl(f"CTbl{tx}", (tx, 0.40, -0.56), 0.22, 0.025, m_wood)
                _add_cyl(f"CLeg{tx}", (tx, 0.40, -0.78), 0.028, 0.44, m_dark)
                _add_cyl(f"CCup{tx}", (tx - 0.05, 0.40, -0.51), 0.032, 0.065, m_white)
                _add_cube(f"CChr{tx}", (tx, 0.24, -0.82), (0.18, 0.16, 0.34), m_wood)
            _add_area_light("DayFront", (0.0, -0.35, 0.15), 18.0, 1.5, 1.3, (1.0, 0.92, 0.80), rot=(math.radians(90), 0, 0))
            _add_area_light("AmberGlow", (0.0, 0.50, 0.60), 28.0, 1.3, 0.6, (1.0, 0.76, 0.40))

        else:  # room_office (Living Room / Townhouse Office)
            m_wall = _make_cycles_mat("OffWall", (0.76, 0.73, 0.66), roughness=0.86)
            m_dado = _make_cycles_mat("OffDado", (0.70, 0.66, 0.58), roughness=0.80)
            m_floor = _make_cycles_mat("OffFloor", (0.70, 0.66, 0.58), roughness=0.32, checker={"scale": 8.0, "c1": (0.74, 0.70, 0.62), "c2": (0.68, 0.64, 0.56)})
            m_ceil = _make_cycles_mat("OffCeil", (0.80, 0.79, 0.76), roughness=0.88)
            _build_room_shell(m_wall, m_dado, m_floor, m_ceil)
            # Warm recessed ceiling dome lamp + cove glow
            _add_cyl("CeilLamp", (0.0, 0.50, 0.96), 0.26, 0.05, m_bulb_warm)
            # Framed landscape painting + split indoor AC unit high on back wall
            m_art = _make_cycles_mat("LandArt", (0.5, 0.6, 0.7), roughness=0.55, tex_path=os.path.join(PARALLAX_RAW_DIR, "tex_painting_landscape.png"))
            _add_cube("ArtFrame", (0.0, 0.98, 0.22), (0.98, 0.03, 0.64), m_wood)
            _add_plane_picture("ArtPic", (0.0, 0.96, 0.22), 0.90, 0.56, m_art, facing="-Y")
            _add_cube("IndoorAC", (0.52, 0.92, 0.74), (0.58, 0.14, 0.18), m_white)
            # Dark teak Vietnamese wooden cabinet + sofa + low tea table + potted indoor plant
            _add_cube("CabLeft", (-0.64, 0.84, -0.34), (0.58, 0.28, 1.24), m_wood)
            _add_cube("SofaBase", (0.12, 0.78, -0.78), (1.16, 0.42, 0.36), m_wood)
            m_cush = _make_cycles_mat("Cushion", (0.54, 0.46, 0.36), roughness=0.85)
            _add_cube("SofaSeat", (0.12, 0.76, -0.60), (1.06, 0.36, 0.14), m_cush)
            _add_cube("SofaBack", (0.12, 0.92, -0.44), (1.06, 0.12, 0.34), m_cush)
            _add_cube("TeaTbl", (0.12, 0.44, -0.78), (0.64, 0.30, 0.32), m_wood)
            _add_cube("TeaGlass", (0.12, 0.44, -0.61), (0.66, 0.32, 0.02), m_glass)
            _add_cyl("Teapot", (0.06, 0.44, -0.55), 0.06, 0.09, m_white)
            m_leaf = _make_cycles_mat("PotLeaf", (0.16, 0.36, 0.14), roughness=0.72)
            _add_cyl("Pot", (0.78, 0.74, -0.82), 0.12, 0.32, m_white)
            _add_cyl("Plant", (0.78, 0.74, -0.46), 0.18, 0.44, m_leaf)
            _add_area_light("DayFront", (0.0, -0.35, 0.15), 24.0, 1.6, 1.4, (0.98, 0.96, 0.92), rot=(math.radians(90), 0, 0))
            _add_area_light("IntWarm",  (0.0, 0.50, 0.88), 24.0, 1.1, 0.8, (1.0, 0.88, 0.68))

        # 1. Render DAY ALBEDO pass
        a_out = os.path.join(PARALLAX_RAW_DIR, f"{rname}_albedo.png")
        sc.render.filepath = a_out
        bpy.ops.render.render(write_still=True)

        # 2. Switch to NIGHT EMISSIVE pass (turn off DayFront, warm indoor glow!)
        day_l = bpy.data.objects.get("DayFront")
        if day_l and day_l.data:
            day_l.data.energy = 0.0
        for obj in bpy.data.objects:
            if obj.type == "LIGHT" and obj.name != "DayFront":
                obj.data.energy *= 1.35
                obj.data.color = (1.0, 0.82, 0.52) if rname in ("room_cafe", "room_office") else (1.0, 0.92, 0.76)
        sc.view_settings.exposure = -0.20
        e_out = os.path.join(PARALLAX_RAW_DIR, f"{rname}_emissive.png")
        sc.render.filepath = e_out
        bpy.ops.render.render(write_still=True)
        print(f"[PARALLAX OK] {rname} albedo & emissive rendered (512x512 Cycles)")


# --- Blender Cycles 2048x2048 Botanical 3D Foliage Builder ---

def _make_botanical_leaf_mat(name, base_rgb, tip_rgb, vein_rgb, roughness=0.58, translucency=0.22):
    """Rich procedural botanical leaf shader with realistic midrib + chevron lateral veins & subtle sheen."""
    import bpy
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["UV"], sep.inputs["Vector"])

    # Base -> tip natural gradient along UV.y (0=petiole base -> 1=leaf tip)
    mix_gt = nt.nodes.new("ShaderNodeMix")
    mix_gt.data_type = "RGBA"
    mix_gt.inputs["A"].default_value = (*base_rgb, 1.0)
    mix_gt.inputs["B"].default_value = (*tip_rgb, 1.0)
    nt.links.new(sep.outputs["Y"], mix_gt.inputs["Factor"])

    # Central midrib stripe around UV.x = 0.5
    sub_x = nt.nodes.new("ShaderNodeMath")
    sub_x.operation = "SUBTRACT"
    sub_x.inputs[1].default_value = 0.5
    nt.links.new(sep.outputs["X"], sub_x.inputs[0])
    abs_x = nt.nodes.new("ShaderNodeMath")
    abs_x.operation = "ABSOLUTE"
    nt.links.new(sub_x.outputs["Value"], abs_x.inputs[0])

    # Midrib mask: sharp narrow band along center of leaf
    mr_ramp = nt.nodes.new("ShaderNodeValToRGB")
    mr_ramp.color_ramp.elements[0].position = 0.0
    mr_ramp.color_ramp.elements[0].color = (1.0, 1.0, 1.0, 1.0)
    mr_ramp.color_ramp.elements[1].position = 0.065
    mr_ramp.color_ramp.elements[1].color = (0.0, 0.0, 0.0, 1.0)
    nt.links.new(abs_x.outputs["Value"], mr_ramp.inputs["Fac"])

    # Lateral chevron veins: sin((y - 0.75 * |x - 0.5|) * 38)
    mul_c = nt.nodes.new("ShaderNodeMath")
    mul_c.operation = "MULTIPLY"
    mul_c.inputs[1].default_value = 0.75
    nt.links.new(abs_x.outputs["Value"], mul_c.inputs[0])
    sub_v = nt.nodes.new("ShaderNodeMath")
    sub_v.operation = "SUBTRACT"
    nt.links.new(sep.outputs["Y"], sub_v.inputs[0])
    nt.links.new(mul_c.outputs["Value"], sub_v.inputs[1])
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type = "BANDS"
    wave.bands_direction = "X"
    wave.inputs["Scale"].default_value = 11.0
    wave.inputs["Distortion"].default_value = 0.4
    comb = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(sub_v.outputs["Value"], comb.inputs["X"])
    nt.links.new(sep.outputs["Y"], comb.inputs["Y"])
    nt.links.new(comb.outputs["Vector"], wave.inputs["Vector"])

    # Combine midrib + subtle lateral veins
    vein_f = nt.nodes.new("ShaderNodeMath")
    vein_f.operation = "MAXIMUM"
    mul_lv = nt.nodes.new("ShaderNodeMath")
    mul_lv.operation = "MULTIPLY"
    mul_lv.inputs[1].default_value = 0.24
    nt.links.new(wave.outputs["Fac"], mul_lv.inputs[0])
    nt.links.new(mr_ramp.outputs["Color"], vein_f.inputs[0])
    nt.links.new(mul_lv.outputs["Value"], vein_f.inputs[1])

    mix_v = nt.nodes.new("ShaderNodeMix")
    mix_v.data_type = "RGBA"
    nt.links.new(vein_f.outputs["Value"], mix_v.inputs["Factor"])
    nt.links.new(mix_gt.outputs["Result"], mix_v.inputs["A"])
    mix_v.inputs["B"].default_value = (*vein_rgb, 1.0)
    nt.links.new(mix_v.outputs["Result"], bsdf.inputs["Base Color"])

    bsdf.inputs["Roughness"].default_value = float(roughness)
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = float(translucency)
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.45

    # Subtle bump along midrib & lateral veins for crisp sunlit specular catch!
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.16
    nt.links.new(vein_f.outputs["Value"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def _bm_add_sculpted_leaf(bm, uv_layer, base_pos, dir_vec, up_vec, length, width, arch, mat_idx, pointed=True, serrated=False):
    """Build a curved, V-creased 3D botanical leaf blade with acuminate pointed tip and clean UVs."""
    from mathutils import Vector
    d = dir_vec.normalized()
    u = up_vec.normalized()
    r = d.cross(u)
    if r.length < 1e-5:
        r = d.cross(Vector((0.0, 1.0, 0.0)))
    r.normalize()
    u = r.cross(d).normalized()

    # 6 longitudinal stations from petiole base (t=0) to acuminate pointed tip (t=1)
    ts = (0.0, 0.14, 0.36, 0.62, 0.84, 1.0)
    if pointed:
        ws = (0.05, 0.56, 0.96, 1.00, 0.54, 0.02)
    else:
        ws = (0.12, 0.72, 1.00, 0.92, 0.48, 0.04)

    rows = []
    for idx, (t, wf) in enumerate(zip(ts, ws)):
        # Natural botanical arch & V-fold midrib trough
        if serrated and 1 <= idx <= 4:
            wf *= (1.06 if idx % 2 == 1 else 0.90)
        z_arch = math.sin(t * math.pi) * arch - (t * t) * arch * 0.45
        p_c = base_pos + d * (t * length) + u * z_arch
        hw = width * 0.5 * wf
        v_fold = width * 0.12 * wf
        v_l = bm.verts.new(p_c - r * hw + u * v_fold)
        v_m = bm.verts.new(p_c)
        v_r = bm.verts.new(p_c + r * hw + u * v_fold)
        rows.append((v_l, v_m, v_r, t))

    for i in range(len(rows) - 1):
        l0, m0, r0, t0 = rows[i]
        l1, m1, r1, t1 = rows[i + 1]
        for quad, uvs in (
            ((l0, m0, m1, l1), ((0.0, t0), (0.5, t0), (0.5, t1), (0.0, t1))),
            ((m0, r0, r1, m1), ((0.5, t0), (1.0, t0), (1.0, t1), (0.5, t1))),
        ):
            try:
                f = bm.faces.new(quad)
                f.material_index = mat_idx
                f.smooth = True
                for lp, uv in zip(f.loops, uvs):
                    lp[uv_layer].uv = uv
            except ValueError:
                pass


def _bm_add_twig_tube(bm, uv_layer, pts, r0, r1, segs, mat_idx):
    from mathutils import Vector
    if len(pts) < 2:
        return
    rings = []
    n_p = len(pts)
    for i, p in enumerate(pts):
        t = i / float(max(1, n_p - 1))
        rad = r0 + (r1 - r0) * t
        tang = (pts[min(n_p - 1, i + 1)] - pts[max(0, i - 1)]).normalized()
        ref = Vector((0.0, 0.0, 1.0)) if abs(tang.z) < 0.9 else Vector((1.0, 0.0, 0.0))
        t1 = ref.cross(tang).normalized()
        t2 = tang.cross(t1).normalized()
        ring = [bm.verts.new(p + (t1 * math.cos(2 * math.pi * s / segs) + t2 * math.sin(2 * math.pi * s / segs)) * rad) for s in range(segs)]
        rings.append((ring, t))
    for i in range(len(rings) - 1):
        rA, tA = rings[i]
        rB, tB = rings[i + 1]
        for s in range(segs):
            s2 = (s + 1) % segs
            f = bm.faces.new((rA[s], rA[s2], rB[s2], rB[s]))
            f.material_index = mat_idx
            f.smooth = True
            for lp, uv in zip(f.loops, ((0.0, tA), (1.0, tA), (1.0, tB), (0.0, tB))):
                lp[uv_layer].uv = uv


def _setup_foliage_cycles_ortho(res=1024, ortho_scale=2.0, samples=36):
    import bpy
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = int(samples)
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 3
    sc.cycles.diffuse_bounces = 2
    sc.cycles.glossy_bounces = 1
    sc.render.resolution_x = res
    sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = True
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.exposure = -0.55

    if sc.world is None:
        sc.world = bpy.data.worlds.new("FolWorld")
    sc.world.use_nodes = True
    wnt = sc.world.node_tree
    wnt.nodes.clear()
    wo = wnt.nodes.new("ShaderNodeOutputWorld")
    wb = wnt.nodes.new("ShaderNodeBackground")
    wb.inputs["Color"].default_value = (0.86, 0.90, 0.88, 1.0)
    wb.inputs["Strength"].default_value = 0.65
    wnt.links.new(wb.outputs["Background"], wo.inputs["Surface"])

    # Soft directional sunlight + soft fill for realistic 3D leaf blade depth & crisp vein speculars
    sun_d = bpy.data.lights.new("FolSun", type="SUN")
    sun_d.energy = 2.8
    sun_d.angle = math.radians(14.0)
    sun_d.color = (1.0, 0.97, 0.90)
    sun_o = bpy.data.objects.new("FolSun", sun_d)
    bpy.context.collection.objects.link(sun_o)
    sun_o.rotation_euler = (math.radians(28.0), math.radians(-18.0), math.radians(20.0))

    cam_d = bpy.data.cameras.new("FolCam")
    cam_d.type = "ORTHO"
    cam_d.ortho_scale = float(ortho_scale)
    cam_o = bpy.data.objects.new("FolCam", cam_d)
    bpy.context.collection.objects.link(cam_o)
    cam_o.location = (0.0, 0.0, 3.0)
    cam_o.rotation_euler = (0.0, 0.0, 0.0)
    sc.camera = cam_o
    return sc


def _blender_worker_foliage():
    """Render 4 ultra-crisp 1024x1024 botanical 3D branch clusters matching exact existing UV bounds."""
    import bmesh
    import bpy
    from mathutils import Vector

    def _build_and_render(out_name, build_fn):
        _blender_clear_scene()
        sc = _setup_foliage_cycles_ortho(res=1024, ortho_scale=2.0, samples=32)
        bm = bmesh.new()
        uv_layer = bm.loops.layers.uv.verify()
        mats = build_fn(bm, uv_layer)
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        mesh = bpy.data.meshes.new(out_name)
        bm.to_mesh(mesh)
        bm.free()
        for m in mats:
            mesh.materials.append(m)
        obj = bpy.data.objects.new(out_name, mesh)
        bpy.context.collection.objects.link(obj)
        fp = os.path.join(FOLIAGE_RAW_DIR, out_name)
        sc.render.filepath = fp
        bpy.ops.render.render(write_still=True)
        print(f"[FOLIAGE OK] Rendered 1024x1024 3D botanical cluster -> {out_name}")

    # 1. TL: Organic Asymmetric Forked Broadleaf Tropical Shade Branch Cluster (fits x,y in [-0.85..+0.85])
    def build_tl(bm, uv):
        rng = random.Random(101)
        m_twig = _make_cycles_mat("TwigDark", (0.13, 0.09, 0.05), roughness=0.88)
        # Lush realistic Vietnamese tropical olive-emerald leaves (deeper contrast, natural chlorophyll variation!)
        m_l1 = _make_botanical_leaf_mat("LeafDeep",  (0.04, 0.13, 0.03), (0.09, 0.22, 0.05), (0.16, 0.28, 0.09), roughness=0.46)
        m_l2 = _make_botanical_leaf_mat("LeafRich",  (0.07, 0.19, 0.04), (0.14, 0.30, 0.06), (0.24, 0.38, 0.10), roughness=0.42)
        m_l3 = _make_botanical_leaf_mat("LeafSun",   (0.11, 0.25, 0.05), (0.21, 0.37, 0.08), (0.32, 0.45, 0.12), roughness=0.40)
        m_l4 = _make_botanical_leaf_mat("LeafOlive", (0.10, 0.20, 0.05), (0.18, 0.28, 0.08), (0.26, 0.34, 0.11), roughness=0.50)
        mats = [m_twig, m_l1, m_l2, m_l3, m_l4]

        def _grow_branch(p_start, ang, length, rad, depth):
            n_st = 5
            pts = [p_start]
            cur_a = ang
            for k in range(1, n_st):
                cur_a += rng.uniform(-0.20, 0.20)
                step = length / float(n_st - 1)
                pts.append(pts[-1] + Vector((math.cos(cur_a) * step, math.sin(cur_a) * step, rng.uniform(-0.02, 0.05))))
            _bm_add_twig_tube(bm, uv, pts, rad, rad * 0.45, 5, 0)
            for k in range(1, n_st):
                p_b = pts[k]
                # Spawn organic alternating leaf pairs & sub-twigs!
                for side in (-1, 1):
                    la = cur_a + side * rng.uniform(0.45, 1.15)
                    l_dir = Vector((math.cos(la), math.sin(la), rng.uniform(-0.18, 0.28)))
                    llen = rng.uniform(0.17, 0.28) * (0.95 if depth == 1 else 0.80)
                    lwid = llen * rng.uniform(0.44, 0.58)
                    _bm_add_twig_tube(bm, uv, [p_b, p_b + l_dir.normalized() * 0.032], 0.004, 0.002, 3, 0)
                    _bm_add_sculpted_leaf(bm, uv, p_b + l_dir.normalized() * 0.025, l_dir, Vector((0, 0, 1)), llen, lwid, rng.uniform(0.022, 0.042), rng.choice([1, 2, 2, 3, 4]), pointed=True, serrated=True)
                if depth == 0 and k in (1, 2, 3):
                    sub_a = cur_a + (1 if k % 2 == 0 else -1) * rng.uniform(0.55, 0.95)
                    _grow_branch(p_b, sub_a, length * rng.uniform(0.52, 0.70), rad * 0.65, 1)
            # Natural 3-leaf terminal spray at branch tip
            for da in (-0.42, 0.0, +0.42):
                la = cur_a + da + rng.uniform(-0.10, 0.10)
                l_dir = Vector((math.cos(la), math.sin(la), rng.uniform(0.05, 0.28)))
                llen = rng.uniform(0.16, 0.25)
                _bm_add_sculpted_leaf(bm, uv, pts[-1], l_dir, Vector((0, 0, 1)), llen, llen * 0.48, 0.026, rng.choice([2, 3, 4]), pointed=True, serrated=True)

        # Asymmetric natural forked limb structure (NOT a symmetric star!)
        root_hub = Vector((-0.06, -0.58, -0.14))
        _bm_add_twig_tube(bm, uv, [Vector((-0.08, -0.78, -0.18)), root_hub, Vector((0.02, -0.12, -0.06))], 0.028, 0.016, 6, 0)
        for p0, a0, ln0 in (
            (Vector((-0.06, -0.54, -0.14)), 2.55, 0.66),
            (Vector((-0.04, -0.44, -0.12)), 0.45, 0.70),
            (Vector((-0.02, -0.22, -0.08)), 2.15, 0.72),
            (Vector((0.01, -0.16, -0.07)),  1.02, 0.74),
            (Vector((0.02, -0.04, -0.05)),  1.62, 0.70),
            (Vector((0.00, -0.32, -0.10)), -0.35, 0.54),
            (Vector((-0.04, -0.36, -0.10)), -2.70, 0.52),
        ):
            _grow_branch(p0, a0, ln0, 0.018, 0)
        # Layered dark inner-canopy foliage depth fill
        for _ in range(38):
            rx = rng.uniform(-0.46, 0.46)
            ry = rng.uniform(-0.42, 0.48)
            if math.hypot(rx, ry) > 0.56:
                continue
            la = rng.uniform(0, 2 * math.pi)
            llen = rng.uniform(0.18, 0.27)
            _bm_add_sculpted_leaf(bm, uv, Vector((rx, ry, rng.uniform(-0.18, 0.16))), Vector((math.cos(la), math.sin(la), rng.uniform(0.0, 0.25))), Vector((0, 0, 1)), llen, llen * 0.50, 0.030, rng.choice([1, 1, 2, 4]), pointed=True)
        return mats

    # 2. TR: Lush Drooping Tropical Palm / Areca Fronds (38-46 dense graceful overlapping leaflets per frond!)
    def build_tr(bm, uv):
        rng = random.Random(202)
        m_stem = _make_cycles_mat("PalmRachis", (0.14, 0.20, 0.06), roughness=0.70)
        m_f1 = _make_botanical_leaf_mat("PalmDeep",  (0.05, 0.16, 0.04), (0.12, 0.26, 0.06), (0.20, 0.33, 0.09), roughness=0.44)
        m_f2 = _make_botanical_leaf_mat("PalmRich",  (0.08, 0.22, 0.05), (0.19, 0.34, 0.08), (0.28, 0.40, 0.11), roughness=0.40)
        m_f3 = _make_botanical_leaf_mat("PalmWarm",  (0.12, 0.22, 0.06), (0.24, 0.31, 0.09), (0.31, 0.36, 0.12), roughness=0.48)
        mats = [m_stem, m_f1, m_f2, m_f3]

        _bm_add_twig_tube(bm, uv, [Vector((0.0, -0.84, -0.14)), Vector((0.0, -0.46, -0.05))], 0.072, 0.048, 7, 0)

        # 9 gracefully sweeping arched fronds with realistic tropical gravity droop!
        frond_specs = [
            (-1.26, 0.96, -0.10, -0.68),
            (-0.92, 1.24, -0.05, -0.58),
            (-0.58, 1.44,  0.00, -0.44),
            (-0.26, 1.54, +0.06, -0.26),
            (+0.02, 1.56, +0.10, +0.10),
            (+0.28, 1.50, +0.05, +0.30),
            (+0.60, 1.42, -0.01, +0.46),
            (+0.94, 1.22, -0.06, +0.60),
            (+1.26, 0.96, -0.11, +0.70),
        ]
        for fi, (ang0, flen, z_off, curve_s) in enumerate(frond_specs):
            n_st = 26
            pts = []
            for k in range(n_st):
                t = k / float(n_st - 1)
                a = ang0 + curve_s * (t ** 1.35)
                px = math.sin(a) * flen * t
                py = -0.66 + math.cos(a) * flen * t
                pz = z_off + math.sin(t * math.pi) * 0.16 - (t * t) * 0.06
                pts.append(Vector((px, py, pz)))
            _bm_add_twig_tube(bm, uv, pts, 0.018, 0.004, 4, 0)
            # Closely-spaced overlapping feathery pinnate leaflets (both sides, natural droop!)
            for k in range(5, n_st - 1):
                t = k / float(n_st - 1)
                tang = (pts[k + 1] - pts[k - 1]).normalized()
                for side in (-1, 1):
                    rot_a = side * math.radians(46.0 + rng.uniform(-7.0, 7.0))
                    ca, sa = math.cos(rot_a), math.sin(rot_a)
                    ldir = Vector((tang.x * ca - tang.y * sa, tang.x * sa + tang.y * ca - 0.16 * t, rng.uniform(-0.22, 0.10)))
                    env = math.sin(t * math.pi) ** 0.65
                    llen = rng.uniform(0.28, 0.42) * env
                    lwid = max(0.020, llen * 0.115)
                    _bm_add_sculpted_leaf(bm, uv, pts[k], ldir, Vector((0, 0, 1)), llen, lwid, 0.032, rng.choice([1, 2, 2, 3]), pointed=True)
        return mats

    # 3. BL: Rich Lush Bougainvillea Flowering Shrub Cluster (deep forest green + vivid clustered crimson-rose bracts!)
    def build_bl(bm, uv):
        rng = random.Random(303)
        m_twig = _make_cycles_mat("BougTwig", (0.14, 0.09, 0.06), roughness=0.88)
        m_l1 = _make_botanical_leaf_mat("BougLeafDeep", (0.04, 0.14, 0.03), (0.10, 0.23, 0.05), (0.16, 0.28, 0.08), roughness=0.50)
        m_l2 = _make_botanical_leaf_mat("BougLeafMid",  (0.07, 0.19, 0.04), (0.15, 0.30, 0.06), (0.23, 0.36, 0.09), roughness=0.46)
        # Authentic tropical magenta-rose / bougainvillea crimson papery bracts (rich but Rev 6.2 safe!)
        m_fl1 = _make_botanical_leaf_mat("BougBractCrimson", (0.50, 0.06, 0.16), (0.68, 0.12, 0.26), (0.36, 0.04, 0.11), roughness=0.55, translucency=0.32)
        m_fl2 = _make_botanical_leaf_mat("BougBractRose",    (0.58, 0.10, 0.22), (0.76, 0.18, 0.34), (0.44, 0.07, 0.16), roughness=0.54, translucency=0.32)
        mats = [m_twig, m_l1, m_l2, m_fl1, m_fl2]

        # Asymmetric sprawling woody shrub vines (not a symmetric hub!)
        for bi in range(14):
            ang = (2.0 * math.pi * bi) / 14.0 + rng.uniform(-0.22, 0.22)
            ox, oy = rng.uniform(-0.18, 0.18), rng.uniform(-0.24, 0.12)
            blen = rng.uniform(0.44, 0.68)
            pts = [Vector((ox + math.cos(ang + k * 0.06) * blen * (k / 5.0), oy + math.sin(ang + k * 0.06) * blen * (k / 5.0) * 0.88, rng.uniform(-0.12, 0.08) + k * 0.02)) for k in range(6)]
            _bm_add_twig_tube(bm, uv, pts, 0.013, 0.004, 4, 0)
            for k in range(1, 6):
                p_b = pts[k]
                for side in (-1, 1):
                    la = ang + side * rng.uniform(0.45, 1.15)
                    l_dir = Vector((math.cos(la), math.sin(la), rng.uniform(-0.12, 0.22)))
                    llen = rng.uniform(0.13, 0.20)
                    _bm_add_sculpted_leaf(bm, uv, p_b, l_dir, Vector((0, 0, 1)), llen, llen * 0.66, 0.020, rng.choice([1, 1, 2]), pointed=True)
            # Tight natural bougainvillea bract clusters (4-5 small papery bracts clustered per spray!)
            for fk in (2, 4, 5):
                if rng.random() < 0.55:
                    fp_c = pts[fk] + Vector((rng.uniform(-0.05, 0.05), rng.uniform(-0.05, 0.05), 0.16))
                    for pa in (0.0, 1.57, 3.14, 4.71):
                        ba = pa + rng.uniform(-0.35, 0.35)
                        b_dir = Vector((math.cos(ba), math.sin(ba), rng.uniform(0.08, 0.35)))
                        _bm_add_sculpted_leaf(bm, uv, fp_c, b_dir, Vector((0, 0, 1)), rng.uniform(0.085, 0.125), rng.uniform(0.065, 0.095), 0.016, rng.choice([3, 4]), pointed=True)
        for _ in range(44):
            rx, ry = rng.uniform(-0.48, 0.48), rng.uniform(-0.40, 0.40)
            if math.hypot(rx, ry * 1.15) > 0.52:
                continue
            la = rng.uniform(0, 2 * math.pi)
            llen = rng.uniform(0.13, 0.20)
            _bm_add_sculpted_leaf(bm, uv, Vector((rx, ry, rng.uniform(-0.10, 0.12))), Vector((math.cos(la), math.sin(la), 0.15)), Vector((0, 0, 1)), llen, llen * 0.64, 0.018, rng.choice([1, 2]), pointed=True)
        return mats

    # 4. BR: Organic Asymmetric Rubber / Durian / Rambutan Tropical Elongated Branch Cluster
    def build_br(bm, uv):
        rng = random.Random(404)
        m_twig = _make_cycles_mat("RubTwig", (0.15, 0.10, 0.06), roughness=0.86)
        m_l1 = _make_botanical_leaf_mat("RubDeep",  (0.05, 0.14, 0.03), (0.11, 0.24, 0.05), (0.18, 0.30, 0.08), roughness=0.44)
        m_l2 = _make_botanical_leaf_mat("RubOlive", (0.08, 0.20, 0.04), (0.17, 0.32, 0.07), (0.26, 0.39, 0.10), roughness=0.40)
        m_l3 = _make_botanical_leaf_mat("RubSun",   (0.13, 0.26, 0.05), (0.24, 0.38, 0.08), (0.34, 0.45, 0.12), roughness=0.38)
        mats = [m_twig, m_l1, m_l2, m_l3]

        # Organic crooked tree bough branching upward & outward with dense whorled lance-shaped leaves!
        stem_pts = [Vector((-0.05, -0.78, -0.16)), Vector((-0.02, -0.40, -0.10)), Vector((0.03, 0.02, -0.05)), Vector((-0.01, 0.44, 0.00))]
        _bm_add_twig_tube(bm, uv, stem_pts, 0.025, 0.010, 6, 0)

        branch_defs = [
            (Vector((-0.04, -0.60, -0.13)), 2.55, 0.58),
            (Vector((-0.02, -0.52, -0.12)), 0.48, 0.62),
            (Vector((-0.01, -0.26, -0.09)), 2.22, 0.66),
            (Vector((0.02, -0.18, -0.08)),  0.88, 0.68),
            (Vector((0.02,  0.06, -0.05)),  2.05, 0.64),
            (Vector((0.03,  0.14, -0.04)),  1.10, 0.62),
            (Vector((0.00,  0.34, -0.02)),  1.58, 0.48),
            (Vector((-0.03, -0.44, -0.11)), -0.50, 0.46),
            (Vector((-0.05, -0.48, -0.11)), -2.55, 0.44),
        ]
        for p_s, a0, blen in branch_defs:
            pts = [p_s]
            ca = a0
            for k in range(1, 5):
                ca += rng.uniform(-0.18, 0.18)
                pts.append(pts[-1] + Vector((math.cos(ca) * blen * 0.25 * 0.90, math.sin(ca) * blen * 0.25 * 1.02, rng.uniform(-0.02, 0.04))))
            _bm_add_twig_tube(bm, uv, pts, 0.015, 0.005, 5, 0)
            for k in range(1, 5):
                p_b = pts[k]
                # Characteristic whorled / trifoliate drooping rubber & durian leaf sprays!
                for da in (-0.85, -0.35, +0.35, +0.85):
                    if k < 4 and abs(da) < 0.5:
                        continue
                    la = ca + da + rng.uniform(-0.15, 0.15)
                    l_dir = Vector((math.cos(la), math.sin(la), rng.uniform(-0.16, 0.24)))
                    llen = rng.uniform(0.22, 0.34) * (1.0 - 0.10 * (k / 4.0))
                    lwid = llen * rng.uniform(0.30, 0.39)
                    _bm_add_twig_tube(bm, uv, [p_b, p_b + l_dir.normalized() * 0.032], 0.004, 0.002, 3, 0)
                    _bm_add_sculpted_leaf(bm, uv, p_b + l_dir.normalized() * 0.025, l_dir, Vector((0, 0, 1)), llen, lwid, rng.uniform(0.028, 0.046), rng.choice([1, 2, 2, 3]), pointed=True)
        for _ in range(36):
            rx, ry = rng.uniform(-0.40, 0.42), rng.uniform(-0.48, 0.46)
            if math.hypot(rx * 1.12, ry) > 0.52:
                continue
            la = rng.uniform(0, 2 * math.pi)
            llen = rng.uniform(0.22, 0.32)
            _bm_add_sculpted_leaf(bm, uv, Vector((rx, ry, rng.uniform(-0.14, 0.16))), Vector((math.cos(la), math.sin(la), 0.12)), Vector((0, 0, 1)), llen, llen * 0.34, 0.032, rng.choice([1, 1, 2]), pointed=True)
        return mats

    _build_and_render("quad_tl_broadleaf.png",     build_tl)
    _build_and_render("quad_tr_palm_frond.png",    build_tr)
    _build_and_render("quad_bl_bougainvillea.png", build_bl)
    _build_and_render("quad_br_rubber_shade.png",  build_br)


# ===========================================================================
# CLI ENTRYPOINT
# ===========================================================================

def main() -> int:
    # Check Blender worker mode first
    for arg in sys.argv:
        if arg.startswith("--blender-worker="):
            mode = arg.split("=", 1)[1]
            if mode == "hdri":
                _blender_worker_hdri()
            elif mode == "parallax":
                _blender_worker_parallax()
            elif mode == "foliage":
                _blender_worker_foliage()
            else:
                raise ValueError(f"Unknown blender worker mode: {mode}")
            return 0

    args = set(sys.argv[1:])
    run_all = ("--all" in args) or not (args & {"--hdri", "--auto-atlas", "--parallax-atlas", "--parallax-emissive-only", "--foliage-atlas", "--repack-foliage"})
    if run_all or "--hdri" in args:
        step_hdri()
    if run_all or "--auto-atlas" in args:
        step_auto_atlas()
    if "--parallax-emissive-only" in args:
        step_parallax_atlas(emissive_only=True)
    elif run_all or "--parallax-atlas" in args:
        step_parallax_atlas(emissive_only=False)
    if run_all or "--foliage-atlas" in args or "--repack-foliage" in args:
        step_foliage_atlas(reuse_raw=("--repack-foliage" in args))
    print("\n[DONE] generate_v0223_hdri_and_atlases.py completed successfully!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
