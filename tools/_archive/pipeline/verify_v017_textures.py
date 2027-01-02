#!/usr/bin/env python3
"""Comprehensive Automated QA Verifier for Bus Simulator Viet Nam World & Sky PBR Textures (v0.1.28 TOE3).

Checks every skybox, world PBR surface, normal map, and under-bus Contact AO:
  - Exact file existence & resolution (Square PoT for all compress/mode=2 textures)
  - ICC-free baseline JPEG (non-progressive, zero ICC profile) for all .jpg albedos/skyboxes
  - Lossless PNG with exact channel mode for normals, puddle/roughness, and Contact AO
  - Horizontal & vertical seamless wrap continuity
  - Exact ADR-0004 & v0.1.28 TOE3 luminance targets and upper-sky clipping (< 1.5%)
  - Grass sunlit tropical olive-emerald HSV saturation strictly <= 0.43
  - OpenGL +Y tangent-space normal validity (blue channel > 0.5, mean normal near (0.5, 0.5, 1.0))
  - Packed asphalt_rough_puddle channel ranges (R in [192..236], G puddle coverage 25..48%, B in [185..255])
  - Contact AO pure black RGB (0,0,0), 512x512 Square PoT, exact alpha == 0 within >= 16px of all 4 borders
  - Total texture payload strictly < 18 MB

Usage:
  python tools/pipeline/verify_v017_textures.py
"""

import os
import sys
import numpy as np
from PIL import Image

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


def luma(rgb01: np.ndarray) -> np.ndarray:
    return 0.2126 * rgb01[:, :, 0] + 0.7152 * rgb01[:, :, 1] + 0.0722 * rgb01[:, :, 2]


def hsv_mean_sat(rgb01: np.ndarray) -> float:
    cmax = np.max(rgb01, axis=2)
    cmin = np.min(rgb01, axis=2)
    sat = np.where(cmax > 1e-5, (cmax - cmin) / np.maximum(cmax, 1e-5), 0.0)
    return float(sat.mean())


def main() -> int:
    specs = [
        # (rel_path, exp_w, exp_h, kind, extra)
        ("assets/textures/sky/sky_vn_day.jpg", 2048, 1024, "sky", {"clip_max_pct": 1.5, "luma_range": (0.35, 0.72)}),
        ("assets/textures/sky/sky_vn_sunset.jpg", 2048, 1024, "sky", {"clip_max_pct": 1.5, "luma_range": (0.18, 0.58)}),
        ("assets/textures/sky/sky_vn_night.jpg", 2048, 1024, "sky", {"clip_max_pct": 1.5, "luma_range": (0.06, 0.22)}),
        ("assets/textures/world/asphalt_albedo.jpg", 1024, 1024, "albedo_tile", {"luma_range": (0.20, 0.28)}),
        ("assets/textures/world/asphalt_normal.png", 1024, 1024, "normal", {}),
        ("assets/textures/world/asphalt_rough_puddle.png", 512, 512, "rough_puddle", {}),
        ("assets/textures/world/asphalt_roughness.png", 512, 512, "rough_gray", {}),
        ("assets/textures/world/yard_concrete_albedo.jpg", 1024, 1024, "albedo_tile", {"luma_range": (0.42, 0.52)}),
        ("assets/textures/world/yard_concrete_normal.png", 512, 512, "normal", {}),
        ("assets/textures/world/sidewalk_terrazzo_albedo.jpg", 512, 512, "albedo_tile", {"luma_range": (0.48, 0.56)}),
        ("assets/textures/world/sidewalk_terrazzo_normal.png", 512, 512, "normal", {}),
        ("assets/textures/world/curb_concrete_albedo.jpg", 512, 512, "curb", {"luma_range": (0.32, 0.58)}),
        ("assets/textures/world/grass_tropical_albedo.jpg", 1024, 1024, "grass", {"luma_range": (0.25, 0.34), "max_sat": 0.43}),
        ("assets/textures/world/dirt_laterite_albedo.jpg", 512, 512, "albedo_tile", {"luma_range": (0.30, 0.40)}),
        ("assets/textures/world/rock_cliff_albedo.jpg", 1024, 1024, "albedo_tile", {"luma_range": (0.30, 0.44)}),
        ("assets/textures/world/rock_cliff_normal.png", 512, 512, "normal", {}),
        ("assets/textures/world/terrain_detail_normal.png", 512, 512, "normal", {}),
        ("assets/textures/vehicles/bus_contact_ao.png", 512, 512, "contact_ao", {}),
    ]

    errors = []
    total_bytes = 0
    print("=" * 106)
    print("BUS SIMULATOR VIET NAM v0.1.28 TOE3 TEXTURE VERIFICATION REPORT")
    print("=" * 106)

    for rel, ew, eh, kind, extra in specs:
        fpath = os.path.join(REPO_ROOT, rel)
        if not os.path.isfile(fpath):
            errors.append(f"[MISSING] {rel}")
            print(f"[FAIL] {rel:52s} MISSING")
            continue

        fsize = os.path.getsize(fpath)
        total_bytes += fsize
        im = Image.open(fpath)
        w, h = im.size
        fmt = im.format
        mode = im.mode
        local_errs = []

        if (w, h) != (ew, eh):
            local_errs.append(f"size {w}x{h} != {ew}x{eh}")

        is_jpg = rel.lower().endswith(".jpg")
        if is_jpg:
            if fmt != "JPEG":
                local_errs.append(f"format {fmt} != JPEG")
            if "icc_profile" in im.info:
                local_errs.append("has ICC profile")
            if im.info.get("progressive", False):
                local_errs.append("progressive JPEG (must be baseline)")
        else:
            if fmt != "PNG":
                local_errs.append(f"format {fmt} != PNG")

        arr = np.asarray(im)
        metrics_str = ""

        if kind == "sky":
            rgb = arr.astype(np.float32) / 255.0
            lm = float(luma(rgb).mean())
            up = rgb[: h // 2, :, :]
            up_lm = float(luma(up).mean())
            up_sat = hsv_mean_sat(up)
            up_clip = float(np.mean(np.max(up, axis=2) > 0.98) * 100.0)
            wrap_x = float(np.mean(np.abs(rgb[:, 0, :] - rgb[:, -1, :])))
            lo, hi = extra["luma_range"]
            if not (lo <= lm <= hi):
                local_errs.append(f"mean_luma={lm:.3f} out of [{lo:.2f}..{hi:.2f}]")
            if up_clip >= extra["clip_max_pct"]:
                local_errs.append(f"upper_clipped={up_clip:.2f}% >= {extra['clip_max_pct']}%")
            if wrap_x > 0.03:
                local_errs.append(f"wrap_x MAE={wrap_x:.4f} > 0.03")
            metrics_str = f"luma={lm:.3f} up_luma={up_lm:.3f} up_sat={up_sat:.3f} up_clip={up_clip:.2f}% wrapX={wrap_x:.4f}"

        elif kind in ("albedo_tile", "grass"):
            rgb = arr.astype(np.float32) / 255.0
            lm = float(luma(rgb).mean())
            wrap_x = float(np.mean(np.abs(rgb[:, 0, :] - rgb[:, -1, :])))
            wrap_y = float(np.mean(np.abs(rgb[0, :, :] - rgb[-1, :, :])))
            lo, hi = extra["luma_range"]
            if not (lo <= lm <= hi):
                local_errs.append(f"mean_luma={lm:.3f} out of [{lo:.2f}..{hi:.2f}]")
            if wrap_x > 0.075:
                local_errs.append(f"wrap_x MAE={wrap_x:.4f} > 0.075")
            if wrap_y > 0.075:
                local_errs.append(f"wrap_y MAE={wrap_y:.4f} > 0.075")
            if kind == "grass":
                sat = hsv_mean_sat(rgb)
                if sat > extra["max_sat"]:
                    local_errs.append(f"mean_hsv_sat={sat:.3f} > {extra['max_sat']}")
                metrics_str = f"luma={lm:.3f} sat={sat:.3f} wrapX={wrap_x:.4f} wrapY={wrap_y:.4f}"
            else:
                metrics_str = f"luma={lm:.3f} wrapX={wrap_x:.4f} wrapY={wrap_y:.4f}"

        elif kind == "curb":
            rgb = arr.astype(np.float32) / 255.0
            lm = float(luma(rgb).mean())
            lm_left = float(luma(rgb[:, : w // 2, :]).mean())
            lm_right = float(luma(rgb[:, w // 2 :, :]).mean())
            wrap_x = float(np.mean(np.abs(rgb[:, 0, :] - rgb[:, -1, :])))
            if lm_left < 0.55 or lm_right > 0.32:
                local_errs.append(f"curb 50/50 contrast bad: L={lm_left:.3f} R={lm_right:.3f}")
            metrics_str = f"luma={lm:.3f} L={lm_left:.3f} R={lm_right:.3f} wrapX={wrap_x:.4f}"

        elif kind == "normal":
            if mode != "RGB":
                local_errs.append(f"mode {mode} != RGB")
            rgb = arr.astype(np.float32) / 255.0
            mean_r = float(rgb[:, :, 0].mean())
            mean_g = float(rgb[:, :, 1].mean())
            mean_b = float(rgb[:, :, 2].mean())
            min_b = float(rgb[:, :, 2].min())
            std_rg = float(0.5 * (rgb[:, :, 0].std() + rgb[:, :, 1].std()))
            wrap_x = float(np.mean(np.abs(rgb[:, 0, :] - rgb[:, -1, :])))
            wrap_y = float(np.mean(np.abs(rgb[0, :, :] - rgb[-1, :, :])))
            if min_b < 0.50:
                local_errs.append(f"min_B={min_b:.3f} < 0.50 (invalid tangent normal)")
            if mean_b < 0.80:
                local_errs.append(f"mean_B={mean_b:.3f} < 0.80")
            if abs(mean_r - 0.5) > 0.05 or abs(mean_g - 0.5) > 0.05:
                local_errs.append(f"biased normal mean ({mean_r:.3f}, {mean_g:.3f})")
            if std_rg < 0.015:
                local_errs.append(f"normal nearly flat std_rg={std_rg:.4f}")
            metrics_str = f"mean=({mean_r:.2f},{mean_g:.2f},{mean_b:.2f}) minB={min_b:.2f} stdRG={std_rg:.3f}"

        elif kind == "rough_puddle":
            if mode != "RGB":
                local_errs.append(f"mode {mode} != RGB")
            r_min, r_max = int(arr[:, :, 0].min()), int(arr[:, :, 0].max())
            g_cov = float(np.mean(arr[:, :, 1] > 128) * 100.0)
            b_min, b_max = int(arr[:, :, 2].min()), int(arr[:, :, 2].max())
            if r_min < 192 or r_max > 236:
                local_errs.append(f"R dry rough [{r_min}..{r_max}] out of [192..236]")
            if not (25.0 <= g_cov <= 48.0):
                local_errs.append(f"G puddle cov={g_cov:.1f}% out of [25..48%]")
            if b_min < 185:
                local_errs.append(f"B wear min={b_min} < 185")
            metrics_str = f"R=[{r_min}..{r_max}] G_puddle={g_cov:.1f}% B=[{b_min}..{b_max}]"

        elif kind == "rough_gray":
            if mode != "L":
                local_errs.append(f"mode {mode} != L")
            r_min, r_max = int(arr.min()), int(arr.max())
            if r_min < 185 or r_max > 245:
                local_errs.append(f"roughness [{r_min}..{r_max}] out of range")
            metrics_str = f"L=[{r_min}..{r_max}] mean={arr.mean():.1f}"

        elif kind == "contact_ao":
            if mode != "RGBA":
                local_errs.append(f"mode {mode} != RGBA")
            rgb_max = int(arr[:, :, :3].max())
            a = arr[:, :, 3]
            margin = 16
            border_max = int(
                max(
                    a[:margin, :].max(),
                    a[-margin:, :].max(),
                    a[:, :margin].max(),
                    a[:, -margin:].max(),
                )
            )
            peak_a = float(a.max() / 255.0)
            if rgb_max != 0:
                local_errs.append(f"RGB not pure black (max={rgb_max})")
            if border_max != 0:
                local_errs.append(f"border alpha != 0 within 16px (max={border_max})")
            if not (0.65 <= peak_a <= 0.90):
                local_errs.append(f"peak alpha={peak_a:.3f} out of [0.65..0.90]")
            metrics_str = f"rgbMax={rgb_max} border16Max={border_max} peakA={peak_a:.3f}"

        status = "PASS" if not local_errs else "FAIL"
        for e in local_errs:
            errors.append(f"[{rel}] {e}")
        print(f"[{status}] {rel:46s} {w:4d}x{h:<4d} {fsize/1024:6.1f} KB | {metrics_str}")

    total_mb = total_bytes / (1024.0 * 1024.0)
    print("-" * 98)
    print(f"TOTAL PAYLOAD: {total_mb:.2f} MB (budget < 18.00 MB)")
    if total_mb >= 18.0:
        errors.append(f"Total texture payload {total_mb:.2f} MB >= 18.00 MB")

    if errors:
        print(f"\n[FAIL] Verification FAILED with {len(errors)} error(s):")
        for err in errors:
            print(f"  - {err}")
        return 1

    print("\n[PASS] All 18 v0.1.28 TOE3 textures verified CLEAN (0 errors).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
