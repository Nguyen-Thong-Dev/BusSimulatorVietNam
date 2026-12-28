#!/usr/bin/env python3
"""v0.2.15 (ADR-0008 Rev 6.4) PBR Normal Pipeline & Stretched-Wall UV Overhaul.

Reproducibly eliminates ALL 4 root causes of "crumpled paper" building walls across rt01:
  1. Recompiles ALL 10 architectural *_normal.png maps using bilateral/edge-aware
     noise-suppressed normal derivation (mean_slope <= 0.075, p95 <= 0.24, OpenGL B >= 248)
     + softly damps Rev 6.3 street-chaos/riverbank & bark normals.
  2. Regenerates assets/world_vn/textures/vn_detail_micro_normal.png (256x256 seamless
     periodic FFT fine plaster sand grain, mean_slope 0.025..0.042, p95 <= 0.08, B >= 250).
  3. Enables compress/high_quality=true on ALL 15 assets/world_vn/textures/*_normal.png.import.
  4. Calibrates normalTexture.scale across ALL architectural GLBs inside
     assets/world_vn/{buildings,heroes,landmarks,modular,props}/ (skipping 19 Wave-2
     vehicle/crane/barge/yard GLBs):
       - Wall / urban / suburban / facades / transit / vungtau / tanvan -> 0.32..0.34
       - Industrial / port / bridge / street-chaos -> 0.40
       - Roof / plaster-roof -> 0.42 (0.34 if explicit wall/plaster material name)
       - Sidewalk brick -> 0.45, riverbank stone / bark -> 0.60
       - ZERO architectural walls > 0.45!
  5. Audits UV texel stretching across ALL architectural GLBs and surgically fixes
     Type-A tiny blank-swatch side/gable walls (remapping to existing high-res Poly Haven
     vn_materials_roof plaster/concrete/corrugated quadrants with color-matched linear
     COLOR_0 + Baked Vertex AO ground grime, 0 extra draw calls) AND Type-B long cladding
     walls (metric quad subdivision + repeated UV tiling strictly inside per-GLB & per-stage
     poly caps).

Zero Blender GUI dependency; zero Unicode emojis; strictly respects ADR-0008 Rev 6.4.
"""

import collections
import glob
import json
import math
import os
import struct
import subprocess
import sys

import numpy as np
from PIL import Image

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", "..", ".."))
WORLD_DIR = os.path.join(REPO_ROOT, "assets", "world_vn")
TEX_DIR = os.path.join(WORLD_DIR, "textures")
SRC_DIR = os.path.join(REPO_ROOT, "_staging", "world_vn_pbr_src")

if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from compile_pbr_textures_v2 import damp_scanned_normal
from verify_world_vn_assets import EXPECTED_GLBS

# Strictly skip the 19 Wave-2 static vehicle / machinery / crane / barge / yard GLBs
WAVE2_SKIP_GLBS = {
    "props/prop_vn_motorbike_row.glb",
    "props/prop_vn_parking_car_sedan.glb",
    "props/prop_vn_parked_flatbed_truck.glb",
    "props/prop_vn_parked_chassis_flatbed.glb",
    "props/prop_vn_parked_container_tractor.glb",
    "props/prop_vn_port_trailer_convoy.glb",
    "props/prop_vn_parked_coach.glb",
    "props/prop_vn_reach_stacker_port.glb",
    "props/prop_vn_tower_crane.glb",
    "heroes/hero_port_jib_crane_yellow.glb",
    "landmarks/hero_port_jib_crane_pair.glb",
    "heroes/hero_rtg_gantry_crane_orange.glb",
    "buildings/kit_vn_excavator_yard_orange.glb",
    "buildings/kit_vn_excavator_yard_teal.glb",
    "buildings/kit_vn_truck_showroom_lot.glb",
    "buildings/kit_vn_warehouse_rusty_crane.glb",
    "landmarks/hero_river_barge_cargo.glb",
    "heroes/hero_river_crane_barge.glb",
    "heroes/hero_river_tug_barge.glb",
}

ARCH_10_NORMALS = (
    "vn_facades_res_normal.png",
    "vn_facades_com_normal.png",
    "vn_transit_arch_normal.png",
    "vn_materials_roof_normal.png",
    "vn_km02_industrial_normal.png",
    "vn_km02_suburban_normal.png",
    "vn_km03_port_logistics_normal.png",
    "vn_km03_tanvan_urban_normal.png",
    "vn_km04_bridge_river_normal.png",
    "vn_km05_vungtau_bienhoa_normal.png",
)

# Per-stage total tri caps matching verify_world_vn_assets.py (with safety buffer)
STAGE_TRI_CAPS = {
    1: 99999,
    2: 17600,
    3: 15600,
    4: 15600,
    5: 15600,
    6: 3920,
    7: 1760,
    8: 2150,
    9: 17600,
    10: 450,
    11: 16000,
    12: 9200,
    13: 11400,
    14: 18500,
}

# Known blank-wall / single-swatch UV crops (glTF top-left V=0..1 space) to remap to vn_materials_roof
# Target quadrants on vn_materials_roof_albedo.jpg (1024x1024, glTF V=0 top):
#   plaster:    TL painted_plaster_wall   (0.02, 0.02, 0.48, 0.48)  [471x471 px]
#   concrete:   BR_top concrete_wall_008  (0.52, 0.52, 0.98, 0.73)  [471x215 px]
#   corrugated: BL_right corrugated_iron  (0.27, 0.52, 0.48, 0.98)  [215x471 px]
ROOF_QUADS = {
    "plaster": (0.02, 0.02, 0.48, 0.48),
    "concrete": (0.52, 0.52, 0.98, 0.73),
    "corrugated": (0.27, 0.52, 0.48, 0.98),
}


def srgb_to_linear(c: float) -> float:
    c = max(0.0, min(1.0, float(c)))
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def measure_normal_map(fp: str) -> dict:
    im = Image.open(fp).convert("RGB")
    arr = np.asarray(im, dtype=np.float32)
    mr, mg, mb = float(arr[:, :, 0].mean()), float(arr[:, :, 1].mean()), float(arr[:, :, 2].mean())
    nx = arr[:, :, 0] / 255.0 * 2.0 - 1.0
    ny = arr[:, :, 1] / 255.0 * 2.0 - 1.0
    nz = np.maximum(arr[:, :, 2] / 255.0 * 2.0 - 1.0, 1e-4)
    slope = np.hypot(nx, ny) / nz
    imp = fp + ".import"
    hq = False
    if os.path.isfile(imp):
        hq = "compress/high_quality=true" in open(imp, "r", encoding="utf-8").read()
    return {
        "dim": im.size[0],
        "mean_r": mr,
        "mean_g": mg,
        "mean_b": mb,
        "mean_slope": float(slope.mean()),
        "p95": float(np.percentile(slope, 95)),
        "max_slope": float(slope.max()),
        "hq": hq,
    }


def generate_micro_plaster_normal(dim: int = 256) -> Image.Image:
    """Synthesize a 100% seamless tileable 256x256 fine plaster micro-grain OpenGL normal map.

    Band-pass periodic 2D FFT kills low-frequency crumpled-paper waves (k < 14 cycles/tile)
    and calibrates fine stucco sand grain strictly to mean_slope ~ 0.034 (0.025..0.042),
    p95 <= 0.08, OpenGL mean R/G ~ 128, B >= 254.
    """
    rng = np.random.default_rng(20260215)
    noise = rng.standard_normal((dim, dim)).astype(np.float32)
    freq = np.fft.fft2(noise)
    ky = np.fft.fftfreq(dim, d=1.0 / dim)[:, None]
    kx = np.fft.fftfreq(dim, d=1.0 / dim)[None, :]
    kr = np.hypot(kx, ky)
    band = np.exp(-0.5 * ((kr - 34.0) / 14.0) ** 2) * (1.0 / (1.0 + np.exp(-(kr - 14.0) * 0.6)))
    band[0, 0] = 0.0
    h_field = np.fft.ifft2(freq * band).real.astype(np.float32)
    h_field = (h_field - h_field.mean()) / (h_field.std() + 1e-8)

    hx = (np.roll(h_field, -1, axis=1) - np.roll(h_field, 1, axis=1)) * 0.5
    hy = (np.roll(h_field, -1, axis=0) - np.roll(h_field, 1, axis=0)) * 0.5
    gain = 0.034 / (float(np.hypot(hx, hy).mean()) + 1e-8)
    nx = -hx * gain
    ny = hy * gain
    nz = np.ones_like(nx)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    rgb = np.stack([nx * inv * 0.5 + 0.5, ny * inv * 0.5 + 0.5, nz * inv * 0.5 + 0.5], axis=-1)
    return Image.fromarray(np.rint(np.clip(rgb * 255.0, 0.0, 255.0)).astype(np.uint8), mode="RGB")


def step1_recompile_normals() -> tuple:
    print("=== PHASE 1: RECOMPILE ALL ARCHITECTURAL NORMALS + MICRO PLASTER NORMAL ===")
    normal_files = sorted(glob.glob(os.path.join(TEX_DIR, "*_normal.png")))
    before = {os.path.basename(fp): measure_normal_map(fp) for fp in normal_files}

    compilers = [
        "compile_pbr_textures_v2.py",
        "compile_km02_pbr_textures.py",
        "compile_km03_pbr_textures.py",
        "compile_km04_pbr_textures.py",
        "compile_km05_pbr_textures.py",
    ]
    for script in compilers:
        cmd = [sys.executable, os.path.join(SCRIPT_DIR, script), "--normals-only"]
        res = subprocess.run(cmd, capture_output=True, text=True, check=True)
        print(f"  [OK] {script} --normals-only")

    # Regenerate vn_detail_micro_normal.png (256x256 seamless fine plaster grain)
    micro_im = generate_micro_plaster_normal(256)
    micro_im.save(os.path.join(TEX_DIR, "vn_detail_micro_normal.png"), format="PNG", optimize=True)
    print("  [OK] Regenerated vn_detail_micro_normal.png (256x256 seamless fine plaster grain)")

    # Gently damp vn_rev63_street_chaos_normal.png and vn_rev63_riverbank_stone_normal.png from staging sources
    sc_src = os.path.join(SRC_DIR, "rev63_street_chaos_normal_src.png")
    if os.path.isfile(sc_src):
        sc_im = damp_scanned_normal(Image.open(sc_src).convert("RGB"), 512, slope_gain=0.42, max_slope=0.38)
        sc_im.save(os.path.join(TEX_DIR, "vn_rev63_street_chaos_normal.png"), format="PNG", optimize=True)
        print("  [OK] Calibrated vn_rev63_street_chaos_normal.png from staging source")

    rb_src = os.path.join(SRC_DIR, "rev63_riverbank_stone_normal_src.png")
    if os.path.isfile(rb_src):
        rb_im = damp_scanned_normal(Image.open(rb_src).convert("RGB"), 512, slope_gain=0.72, max_slope=1.40)
        rb_im.save(os.path.join(TEX_DIR, "vn_rev63_riverbank_stone_normal.png"), format="PNG", optimize=True)
        print("  [OK] Calibrated vn_rev63_riverbank_stone_normal.png from staging source")

    after = {os.path.basename(fp): measure_normal_map(fp) for fp in normal_files}

    # Strict validation gate on all 10 architectural normals + micro normal
    for fn in ARCH_10_NORMALS:
        st = after[fn]
        assert st["mean_slope"] <= 0.075, f"{fn} mean_slope={st['mean_slope']:.4f} > 0.075"
        assert st["p95"] <= 0.24, f"{fn} p95={st['p95']:.4f} > 0.24"
        assert 125.0 <= st["mean_r"] <= 131.0 and 125.0 <= st["mean_g"] <= 131.0 and st["mean_b"] >= 248.0, (
            f"{fn} unbalanced OpenGL mean=({st['mean_r']:.1f},{st['mean_g']:.1f},{st['mean_b']:.1f})"
        )
    ms = after["vn_detail_micro_normal.png"]
    assert 0.025 <= ms["mean_slope"] <= 0.042, f"micro mean_slope={ms['mean_slope']:.4f} out of 0.025..0.042"
    assert ms["p95"] <= 0.08, f"micro p95={ms['p95']:.4f} > 0.08"
    assert ms["mean_b"] >= 250.0, f"micro mean_b={ms['mean_b']:.1f} < 250"

    return before, after


def step2_enable_high_quality_imports() -> tuple:
    print("\n=== PHASE 2: ENABLE compress/high_quality=true ON ALL 15 *_normal.png.import ===")
    imp_files = sorted(glob.glob(os.path.join(TEX_DIR, "*_normal.png.import")))
    before_hq = 0
    after_hq = 0
    modified = 0
    for fp in imp_files:
        txt = open(fp, "r", encoding="utf-8").read()
        if "compress/high_quality=true" in txt:
            before_hq += 1
        if "compress/high_quality=false" in txt:
            txt = txt.replace("compress/high_quality=false", "compress/high_quality=true")
            with open(fp, "w", encoding="utf-8", newline="\n") as f:
                f.write(txt)
            modified += 1
        if "compress/high_quality=true" in txt:
            after_hq += 1
    assert after_hq == len(imp_files) == 15, f"Expected 15/15 HQ normal imports, got {after_hq}/{len(imp_files)}"
    print(f"  [OK] Updated {modified} import files: high_quality=true {before_hq}/15 -> {after_hq}/15")
    return before_hq, after_hq, len(imp_files)


# ---------------------------------------------------------------------------
# GLB Binary Parser / Serializer & Surgical Wall UV/Subdivision Engine
# ---------------------------------------------------------------------------
def parse_glb_full(fp: str) -> tuple:
    with open(fp, "rb") as f:
        data = f.read()
    magic, version, length = struct.unpack_from("<4sII", data, 0)
    assert magic == b"glTF" and version == 2, f"Bad GLB {fp}"
    json_len, json_type = struct.unpack_from("<I4s", data, 12)
    assert json_type == b"JSON"
    gltf = json.loads(data[20 : 20 + json_len].decode("utf-8"))
    bin_off = 20 + json_len
    bin_data = b""
    if bin_off + 8 <= len(data):
        bin_len, bin_type = struct.unpack_from("<I4s", data, bin_off)
        if bin_type == b"BIN\x00":
            bin_data = data[bin_off + 8 : bin_off + 8 + bin_len]
    return gltf, bin_data


def write_glb_full(fp: str, gltf: dict, bin_data: bytes) -> None:
    if "buffers" in gltf and gltf["buffers"]:
        gltf["buffers"][0]["byteLength"] = len(bin_data)
    jbytes = json.dumps(gltf, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    jpad = (4 - (len(jbytes) % 4)) % 4
    jchunk = jbytes + (b" " * jpad)
    bpad = (4 - (len(bin_data) % 4)) % 4
    bchunk = bin_data + (b"\x00" * bpad)
    total_len = 12 + 8 + len(jchunk) + (8 + len(bchunk) if len(bin_data) > 0 else 0)
    header = struct.pack("<4sII", b"glTF", 2, total_len)
    jhdr = struct.pack("<I4s", len(jchunk), b"JSON")
    out = bytearray(header)
    out.extend(jhdr)
    out.extend(jchunk)
    if len(bin_data) > 0:
        out.extend(struct.pack("<I4s", len(bchunk), b"BIN\x00"))
        out.extend(bchunk)
    with open(fp, "wb") as f:
        f.write(out)


def read_accessor_np(gltf: dict, bin_data: bytes, acc_idx: int) -> np.ndarray:
    acc = gltf["accessors"][acc_idx]
    bv = gltf["bufferViews"][acc["bufferView"]]
    off = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    tmap = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}
    cmap = {5121: ("B", 1), 5123: ("H", 2), 5125: ("I", 4), 5126: ("f", 4)}
    n = tmap[acc["type"]]
    ch, sz = cmap[acc["componentType"]]
    cnt = acc["count"]
    stride = bv.get("byteStride") or (n * sz)
    if stride == n * sz:
        arr = np.frombuffer(bin_data, dtype=np.dtype("<" + ch), count=cnt * n, offset=off).copy()
        return arr.reshape(cnt, n) if n > 1 else arr
    fmt = "<" + (ch * n)
    out = np.empty((cnt, n), dtype=np.float32 if ch == "f" else np.int64)
    for i in range(cnt):
        out[i] = struct.unpack_from(fmt, bin_data, off + i * stride)
    return out[:, 0] if n == 1 else out


def read_color0_float(gltf: dict, bin_data: bytes, acc_idx: int) -> np.ndarray:
    acc = gltf["accessors"][acc_idx]
    raw = read_accessor_np(gltf, bin_data, acc_idx)
    ctype = acc["componentType"]
    if ctype == 5121:
        f = raw.astype(np.float32) / 255.0
    elif ctype == 5123:
        f = raw.astype(np.float32) / 65535.0
    else:
        f = raw.astype(np.float32)
    if f.shape[1] == 3:
        f = np.concatenate([f, np.ones((len(f), 1), dtype=np.float32)], axis=1)
    return f


def target_normal_scale(nrm_uri: str, mat_name: str) -> float:
    nm = os.path.basename(nrm_uri).lower()
    ml = (mat_name or "").lower()
    if nm in (
        "vn_facades_res_normal.png",
        "vn_facades_com_normal.png",
        "vn_transit_arch_normal.png",
        "vn_km02_suburban_normal.png",
        "vn_km03_tanvan_urban_normal.png",
    ):
        return 0.32
    if nm == "vn_km05_vungtau_bienhoa_normal.png":
        return 0.34
    if nm in (
        "vn_km02_industrial_normal.png",
        "vn_km03_port_logistics_normal.png",
        "vn_km04_bridge_river_normal.png",
        "vn_rev63_street_chaos_normal.png",
    ):
        return 0.40
    if nm == "vn_materials_roof_normal.png":
        if any(tok in ml for tok in ("wall", "plaster", "stucco", "concrete", "pillar", "column")):
            return 0.34
        return 0.42
    if nm == "vn_sidewalk_brick_normal.png":
        return 0.45
    if nm in ("vn_rev63_riverbank_stone_normal.png", "vn_foliage_bark_normal.png"):
        return 0.60
    return 0.38


def get_mat_uris(gltf: dict, mat_idx: int) -> tuple:
    mats = gltf.get("materials", [])
    texs = gltf.get("textures", [])
    imgs = gltf.get("images", [])
    if not (0 <= mat_idx < len(mats)):
        return "", ""
    m = mats[mat_idx]
    pbr = m.get("pbrMetallicRoughness", {})
    alb = ""
    nrm = ""
    if "baseColorTexture" in pbr:
        ti = pbr["baseColorTexture"]["index"]
        alb = os.path.basename(imgs[texs[ti]["source"]].get("uri", ""))
    if "normalTexture" in m:
        ti = m["normalTexture"]["index"]
        nrm = os.path.basename(imgs[texs[ti]["source"]].get("uri", ""))
    return alb, nrm


def find_roof_material_idx(gltf: dict) -> int:
    for mi in range(len(gltf.get("materials", []))):
        alb, _ = get_mat_uris(gltf, mi)
        if alb == "vn_materials_roof_albedo.jpg":
            return mi
    return -1


# Preload albedo images for accurate color-matching when remapping blank plaster swatches
_ALBEDO_CACHE = {}


def sample_atlas_mean_srgb(alb_filename: str, u0: float, v0: float, u1: float, v1: float) -> np.ndarray:
    if alb_filename not in _ALBEDO_CACHE:
        p = os.path.join(TEX_DIR, alb_filename)
        _ALBEDO_CACHE[alb_filename] = np.asarray(Image.open(p).convert("RGB"), dtype=np.float32) / 255.0
    arr = _ALBEDO_CACHE[alb_filename]
    h, w, _ = arr.shape
    x0 = max(0, min(w - 1, int(math.floor(min(u0, u1) * w))))
    x1 = max(x0 + 1, min(w, int(math.ceil(max(u0, u1) * w))))
    y0 = max(0, min(h - 1, int(math.floor(min(v0, v1) * h))))
    y1 = max(y0 + 1, min(h, int(math.ceil(max(v0, v1) * h))))
    return arr[y0:y1, x0:x1].mean(axis=(0, 1))


def classify_type_a_blank_swatch(alb: str, u0: float, v0: float, u1: float, v1: float, w_m: float, h_m: float, ppm: float) -> str:
    """Return target vn_materials_roof quadrant ('plaster', 'concrete', 'corrugated') if this
    wall quad is a stretched tiny blank swatch, else '' (not Type A)."""
    if not alb or "signs_props" in alb or "materials_roof" in alb:
        return ""
    du = abs(u1 - u0)
    dv = abs(v1 - v0)
    um = 0.5 * (u0 + u1)
    vm = 0.5 * (v0 + v1)

    # Port logistics concrete tower shaft (20x102 px)
    if alb == "vn_km03_port_logistics_albedo.jpg":
        if du <= 0.06 and dv <= 0.16 and 0.55 <= um <= 0.70 and 0.55 <= vm <= 0.85:
            return "concrete"
        # Port warehouse ribbed steel siding crop (74x229 or 152x229 px)
        if du <= 0.18 and dv <= 0.28 and 0.50 <= um <= 0.80 and 0.0 <= vm <= 0.30:
            return "corrugated"
        # Terracotta villa / port office plain cream plaster sliver
        if (du <= 0.10 or dv <= 0.14) and ppm < 24.0:
            return "plaster"
        return ""

    # Tan Van urban tiny cream plaster (49x66 px) & grey-green plaster (82x236 px)
    if alb == "vn_km03_tanvan_urban_albedo.jpg":
        if du <= 0.12 and dv <= 0.28 and vm <= 0.40:
            return "plaster"
        return ""

    # Km02 suburban beige plaster strip (213x61 px), ochre stucco (348x112 px), concrete patch (95x143 px)
    if alb == "vn_km02_suburban_albedo.jpg":
        if (
            (dv <= 0.10 and du <= 0.32 and 0.38 <= vm <= 0.54)
            or (du <= 0.16 and dv <= 0.20 and vm <= 0.35)
            or (dv <= 0.14 and du <= 0.38 and 0.54 <= um <= 0.96 and 0.72 <= vm <= 0.90)
        ):
            return "plaster"
        return ""

    # Facades res blank plaster side-wall strips (475x50, 51x189, 179x92)
    if alb == "vn_facades_res_albedo.jpg":
        if (dv <= 0.12 and vm >= 0.48) or (du <= 0.10 and dv <= 0.25 and um >= 0.48 and vm <= 0.40):
            return "plaster"
        return ""

    # Facades com blank off-white / peach plaster strips (471x23, 389x65)
    if alb == "vn_facades_com_albedo.jpg":
        if dv <= 0.10 and (vm <= 0.10 or (0.48 <= vm <= 0.64 and um <= 0.50)):
            return "plaster"
        return ""

    # Km02 industrial tiny blank upper/concrete strips (487x39, 177x66)
    if alb == "vn_km02_industrial_albedo.jpg":
        if dv <= 0.09 and max(w_m, h_m) >= 8.0 and ppm < 20.0:
            return "concrete"
        return ""

    return ""


def is_tileable_type_b_cladding(alb: str, u0: float, v0: float, u1: float, v1: float, w_m: float, h_m: float, ppm: float) -> tuple:
    """Determine (nx, ny) metric tiling counts for large Type-B full-quadrant cladding/curtain walls
    (returning (1, 1) if no split needed). Only tiles repeatable architectural cladding/facade bays!"""
    if ppm >= 31.0 and max(w_m, h_m) < 22.0:
        return 1, 1
    du = abs(u1 - u0)
    dv = abs(v1 - v0)
    if du < 0.18 and dv < 0.18:
        return 1, 1

    # Repeatable horizontal/vertical cladding atlases:
    # - vn_km05_vungtau_bienhoa: TR white ACP (0.51..0.99, 0.01..0.49), TL curtain glass, BL concrete, BR corrugated
    # - vn_km02_industrial: TL corrugated factory, BL red/grey corrugated metal, TR white Alu
    # - vn_km04_bridge_river: TL concrete, BL teal corrugated / ochre stucco
    # - vn_transit_arch: TL white Alu, TR curtain glass, BL louver/blue Alu
    # - vn_facades_com: TR hospital window grid (0.51..0.99, 0.01..0.49)
    # - vn_rev63_street_chaos: Row 2 plaster (v 0.50..0.75) & Row 0 corrugated (v 0.0..0.25)
    # - vn_materials_roof: TL plaster, BL corrugated, BR_top concrete
    repeatable = False
    if alb in (
        "vn_km05_vungtau_bienhoa_albedo.jpg",
        "vn_km02_industrial_albedo.jpg",
        "vn_km04_bridge_river_albedo.jpg",
        "vn_transit_arch_albedo.jpg",
        "vn_materials_roof_albedo.jpg",
    ):
        repeatable = True
    elif alb == "vn_facades_com_albedo.jpg" and u0 >= 0.48 and v1 <= 0.52:
        repeatable = True
    elif alb == "vn_rev63_street_chaos_albedo.jpg" and (v0 >= 0.48 or v1 <= 0.27):
        repeatable = True

    if not repeatable:
        return 1, 1

    nx = max(1, min(5, int(round(w_m / 9.0)))) if w_m >= 14.0 else 1
    ny = max(1, min(4, int(round(h_m / 11.0)))) if h_m >= 16.0 else 1
    if nx == 1 and ny == 1 and ppm < 24.0:
        if w_m >= h_m and w_m >= 10.0:
            nx = 2
        elif h_m >= 10.0:
            ny = 2
    return nx, ny


def compute_quad_basis_and_corners(pts4: np.ndarray, nrm: np.ndarray, uvs4: np.ndarray, c0_4: np.ndarray):
    """Order 4 coplanar quad vertices into exact CCW (BL, BR, TR, TL) aligned with world-up +Y,
    preserving outward face normal N."""
    up_ref = np.array([0.0, 1.0, 0.0], dtype=np.float64)
    # Horizontal right vector when looking AT the front of the face (normal points toward viewer):
    # cross(up, N) points RIGHT from viewer's perspective -> BL->BR along right, BL->TL along up -> cross(right, up) = +N!
    right = np.cross(up_ref, nrm)
    rlen = np.linalg.norm(right)
    if rlen < 1e-5:
        right = np.array([1.0, 0.0, 0.0], dtype=np.float64)
    else:
        right = right / rlen
    up = np.cross(nrm, right)
    up = up / max(np.linalg.norm(up), 1e-8)

    center = pts4.mean(axis=0)
    rel = pts4 - center
    rx = rel @ right
    ry = rel @ up
    # Sort into BL (-x,-y), BR (+x,-y), TR (+x,+y), TL (-x,+y)
    # Use angle around center starting from bottom-left (-3pi/4)
    angs = np.arctan2(ry, rx)
    # Ensure exact 4 distinct corners via quadrant classification
    order_bot = sorted(range(4), key=lambda i: ry[i])[:2]
    order_top = [i for i in range(4) if i not in order_bot]
    bl, br = sorted(order_bot, key=lambda i: rx[i])
    tl, tr = sorted(order_top, key=lambda i: rx[i])
    idx4 = [bl, br, tr, tl]
    p_bl, p_br, p_tr, p_tl = pts4[idx4]
    # Verify winding matches face normal N
    test_n = np.cross(p_br - p_bl, p_tr - p_bl)
    if np.dot(test_n, nrm) < 0.0:
        idx4 = [br, bl, tl, tr]
    w_m = 0.5 * (np.linalg.norm(pts4[idx4[1]] - pts4[idx4[0]]) + np.linalg.norm(pts4[idx4[2]] - pts4[idx4[3]]))
    h_m = 0.5 * (np.linalg.norm(pts4[idx4[3]] - pts4[idx4[0]]) + np.linalg.norm(pts4[idx4[2]] - pts4[idx4[1]]))
    return (
        pts4[idx4],
        uvs4[idx4],
        c0_4[idx4] if c0_4 is not None else None,
        float(w_m),
        float(h_m),
    )


def compute_analytical_tangent(p0: np.ndarray, p1: np.ndarray, p2: np.ndarray, u0: np.ndarray, u1: np.ndarray, u2: np.ndarray, nrm: np.ndarray) -> np.ndarray:
    e1 = p1 - p0
    e2 = p2 - p0
    du1 = u1[0] - u0[0]
    dv1 = u1[1] - u0[1]
    du2 = u2[0] - u0[0]
    dv2 = u2[1] - u0[1]
    det = du1 * dv2 - du2 * dv1
    if abs(det) < 1e-10:
        up_ref = np.array([0.0, 1.0, 0.0], dtype=np.float64) if abs(nrm[1]) < 0.9 else np.array([1.0, 0.0, 0.0], dtype=np.float64)
        t = np.cross(up_ref, nrm)
        t /= max(np.linalg.norm(t), 1e-8)
        return np.array([t[0], t[1], t[2], 1.0], dtype=np.float32)
    inv_d = 1.0 / det
    t = (e1 * dv2 - e2 * dv1) * inv_d
    b = (e2 * du1 - e1 * du2) * inv_d
    # Gram-Schmidt orthogonalize T against N
    t = t - nrm * np.dot(nrm, t)
    tl = np.linalg.norm(t)
    if tl < 1e-8:
        t = np.cross(np.array([0.0, 1.0, 0.0]), nrm)
        tl = max(np.linalg.norm(t), 1e-8)
    t /= tl
    sign = 1.0 if np.dot(np.cross(nrm, t), b) >= 0.0 else -1.0
    return np.array([t[0], t[1], t[2], sign], dtype=np.float32)


def emit_subdivided_quad(
    p4: np.ndarray,
    nrm: np.ndarray,
    uv_box: tuple,
    nx: int,
    ny: int,
    c0_4,
    tint_rgb_lin=None,
    bake_ao_y: bool = False,
    y_min_wall: float = 0.0,
    y_max_wall: float = 10.0,
    uv_flip_v: bool = False,
) -> tuple:
    """Emit (pos, nrm, uv, col, tan, tris) for an nx x ny grid of tiled sub-quads.

    uv_box = (u0, v0, u1, v1) in glTF top-left V space (v0=top, v1=bottom of tile).
    """
    p_bl, p_br, p_tr, p_tl = p4
    u0, v0, u1, v1 = uv_box
    v_top, v_bot = (v1, v0) if uv_flip_v else (v0, v1)

    out_p, out_n, out_u, out_c, out_t, out_idx = [], [], [], [], [], []
    n_unit = (nrm / max(np.linalg.norm(nrm), 1e-8)).astype(np.float32)

    for iy in range(ny):
        ty0 = iy / float(ny)
        ty1 = (iy + 1) / float(ny)
        for ix in range(nx):
            tx0 = ix / float(nx)
            tx1 = (ix + 1) / float(nx)

            def bilerp(arr4, tx, ty):
                b = arr4[0] * (1.0 - tx) + arr4[1] * tx
                t = arr4[3] * (1.0 - tx) + arr4[2] * tx
                return b * (1.0 - ty) + t * ty

            q_pts = [
                bilerp(p4, tx0, ty0),
                bilerp(p4, tx1, ty0),
                bilerp(p4, tx1, ty1),
                bilerp(p4, tx0, ty1),
            ]
            # glTF UV: BL=(u0, v_bot), BR=(u1, v_bot), TR=(u1, v_top), TL=(u0, v_top)
            q_uvs = [
                np.array([u0, v_bot], dtype=np.float32),
                np.array([u1, v_bot], dtype=np.float32),
                np.array([u1, v_top], dtype=np.float32),
                np.array([u0, v_top], dtype=np.float32),
            ]
            tan4 = compute_analytical_tangent(q_pts[0], q_pts[1], q_pts[2], q_uvs[0], q_uvs[1], q_uvs[2], n_unit)

            base = len(out_p)
            for k in range(4):
                pt = q_pts[k]
                out_p.append(pt.astype(np.float32))
                out_n.append(n_unit)
                out_u.append(q_uvs[k])
                out_t.append(tan4)
                if tint_rgb_lin is not None:
                    # Subtle Rev 6.1/6.2 ground-dirt & eave crevice Baked Vertex AO
                    ao = 1.0
                    if bake_ao_y:
                        y_h = float(pt[1])
                        if y_h < 0.90:
                            ao *= 0.74 + 0.26 * max(0.0, y_h / 0.90)
                        if y_max_wall - y_h < 0.45 and y_max_wall > 2.5:
                            ao *= 0.92 + 0.08 * max(0.0, (y_max_wall - y_h) / 0.45)
                    col = np.array(
                        [
                            min(1.0, max(0.0, tint_rgb_lin[0] * ao)),
                            min(1.0, max(0.0, tint_rgb_lin[1] * ao)),
                            min(1.0, max(0.0, tint_rgb_lin[2] * ao)),
                            1.0,
                        ],
                        dtype=np.float32,
                    )
                    out_c.append(col)
                elif c0_4 is not None:
                    tx = tx0 if k in (0, 3) else tx1
                    ty = ty0 if k in (0, 1) else ty1
                    out_c.append(bilerp(c0_4, tx, ty).astype(np.float32))
                else:
                    out_c.append(np.array([1.0, 1.0, 1.0, 1.0], dtype=np.float32))

            out_idx.append((base + 0, base + 1, base + 2))
            out_idx.append((base + 0, base + 2, base + 3))

    return out_p, out_n, out_u, out_c, out_t, out_idx


def pair_coplanar_quads(pos: np.ndarray, idx: np.ndarray) -> tuple:
    """Group coplanar adjacent triangles sharing a 2-vertex diagonal into balanced quads.

    Sorts candidate pairs by combined area descending and rejects extreme area mismatches
    (< 0.45 ratio) so large wall halves ALWAYS pair with their true diagonal twin instead of
    an adjacent gable/parapet sliver.
    """
    n_tri = len(idx)
    p0, p1, p2 = pos[idx[:, 0]], pos[idx[:, 1]], pos[idx[:, 2]]
    cr = np.cross(p1 - p0, p2 - p0)
    areas = 0.5 * np.linalg.norm(cr, axis=1)
    nrms = cr / np.maximum(np.linalg.norm(cr, axis=1, keepdims=True), 1e-8)

    def vkey(v):
        return (int(round(v[0] * 1000.0)), int(round(v[1] * 1000.0)), int(round(v[2] * 1000.0)))

    edge_map = collections.defaultdict(list)
    tri_vkeys = []
    for ti in range(n_tri):
        a, b, c = int(idx[ti, 0]), int(idx[ti, 1]), int(idx[ti, 2])
        ka, kb, kc = vkey(pos[a]), vkey(pos[b]), vkey(pos[c])
        tri_vkeys.append((ka, kb, kc))
        for e0, e1 in ((ka, kb), (kb, kc), (kc, ka)):
            ek = (e0, e1) if e0 <= e1 else (e1, e0)
            edge_map[ek].append(ti)

    candidates = []
    for ek, tris in edge_map.items():
        if len(tris) < 2:
            continue
        for ii in range(len(tris)):
            t1 = tris[ii]
            if areas[t1] < 1.0:
                continue
            for jj in range(ii + 1, len(tris)):
                t2 = tris[jj]
                if areas[t2] < 1.0:
                    continue
                if float(np.dot(nrms[t1], nrms[t2])) < 0.996:
                    continue
                # Require balanced twin triangles (reject wall + tiny parapet sliver false pairing)
                ar = min(float(areas[t1]), float(areas[t2])) / max(float(areas[t1]), float(areas[t2]), 1e-8)
                if ar < 0.45:
                    continue
                vk1 = set(tri_vkeys[t1])
                vk2 = set(tri_vkeys[t2])
                if len(vk1 | vk2) != 4:
                    continue
                candidates.append((float(areas[t1] + areas[t2]), t1, t2))

    candidates.sort(key=lambda x: -x[0])
    used = set()
    quads = []
    for tot_a, t1, t2 in candidates:
        if t1 in used or t2 in used:
            continue
        vmap = {}
        for vi in idx[t1]:
            vmap[vkey(pos[int(vi)])] = int(vi)
        for vi in idx[t2]:
            k = vkey(pos[int(vi)])
            if k not in vmap:
                vmap[k] = int(vi)
        if len(vmap) == 4:
            used.add(t1)
            used.add(t2)
            quads.append((t1, t2, list(vmap.values()), nrms[t1], tot_a))
    rem = [ti for ti in range(n_tri) if ti not in used]
    return quads, rem


def compute_subtle_plaster_tint_lin(orig_srgb: np.ndarray, targ_srgb: np.ndarray) -> np.ndarray:
    """Compute a physically calibrated, subtle dusty Vietnamese plaster linear tint in [0.68..1.0].

    Computes ratio in linear space (never double-gamma-darkening!) and blends softly with
    neutral plaster so remapped side walls stay bright, weathered & seamlessly color-matched
    to their front facades without turning dark/oversaturated.
    """
    orig_c = np.clip(orig_srgb, 0.38, 0.82)
    orig_lin = np.array([srgb_to_linear(orig_c[0]), srgb_to_linear(orig_c[1]), srgb_to_linear(orig_c[2])], dtype=np.float32)
    targ_lin = np.array([srgb_to_linear(targ_srgb[0]), srgb_to_linear(targ_srgb[1]), srgb_to_linear(targ_srgb[2])], dtype=np.float32)
    ratio = orig_lin / np.maximum(targ_lin, 0.08)
    max_r = float(ratio.max())
    if max_r > 1.0:
        ratio = ratio / max_r
    # Soft 55% hue tint + 45% neutral light plaster prevents overly dark/saturated brown side walls
    soft = 0.55 * ratio + 0.45 * np.ones(3, dtype=np.float32)
    return np.clip(soft, 0.68, 1.0).astype(np.float32)


def emit_remapped_triangle(
    pts3: np.ndarray,
    nrm: np.ndarray,
    uv_box: tuple,
    tint_rgb_lin: np.ndarray,
    y_max_wall: float,
) -> tuple:
    """Remap an unpaired planar blank-wall / gable triangle onto a high-res vn_materials_roof quadrant (+0 tris)."""
    up_ref = np.array([0.0, 1.0, 0.0], dtype=np.float64)
    right = np.cross(up_ref, nrm)
    rl = np.linalg.norm(right)
    right = (right / rl) if rl > 1e-5 else np.array([1.0, 0.0, 0.0], dtype=np.float64)
    up = np.cross(nrm, right)
    up /= max(np.linalg.norm(up), 1e-8)

    rx = pts3 @ right
    ry = pts3 @ up
    span_x = max(float(rx.max() - rx.min()), 0.5)
    span_y = max(float(ry.max() - ry.min()), 0.5)
    u0, v0, u1, v1 = uv_box

    n_unit = (nrm / max(np.linalg.norm(nrm), 1e-8)).astype(np.float32)
    q_uvs = []
    for k in range(3):
        fx = max(0.0, min(1.0, (float(rx[k]) - float(rx.min())) / span_x))
        fy = max(0.0, min(1.0, (float(ry[k]) - float(ry.min())) / span_y))
        # glTF V=0 top -> fy=1 maps to v0, fy=0 maps to v1
        q_uvs.append(np.array([u0 + fx * (u1 - u0), v1 - fy * (v1 - v0)], dtype=np.float32))
    tan4 = compute_analytical_tangent(pts3[0], pts3[1], pts3[2], q_uvs[0], q_uvs[1], q_uvs[2], n_unit)

    out_p, out_n, out_u, out_c, out_t = [], [], [], [], []
    for k in range(3):
        pt = pts3[k]
        out_p.append(pt.astype(np.float32))
        out_n.append(n_unit)
        out_u.append(q_uvs[k])
        out_t.append(tan4)
        y_h = float(pt[1])
        ao = 1.0
        if y_h < 0.90:
            ao *= 0.74 + 0.26 * max(0.0, y_h / 0.90)
        if y_max_wall - y_h < 0.45 and y_max_wall > 2.5:
            ao *= 0.92 + 0.08 * max(0.0, (y_max_wall - y_h) / 0.45)
        out_c.append(np.array([min(1.0, tint_rgb_lin[0] * ao), min(1.0, tint_rgb_lin[1] * ao), min(1.0, tint_rgb_lin[2] * ao), 1.0], dtype=np.float32))
    return out_p, out_n, out_u, out_c, out_t, [(0, 1, 2)]


def pack_prim_buffers(gltf: dict, bin_buf: bytearray, prim_records: list) -> None:
    """Rebuild all bufferViews, accessors, and primitives cleanly into a single 4-byte aligned BIN buffer."""
    gltf["bufferViews"] = []
    gltf["accessors"] = []
    bin_buf.clear()

    def append_bv(raw_bytes: bytes, target: int = None) -> int:
        while len(bin_buf) % 4 != 0:
            bin_buf.append(0)
        off = len(bin_buf)
        bin_buf.extend(raw_bytes)
        bv = {"buffer": 0, "byteOffset": off, "byteLength": len(raw_bytes)}
        if target is not None:
            bv["target"] = target
        gltf["bufferViews"].append(bv)
        return len(gltf["bufferViews"]) - 1

    def add_accessor(arr: np.ndarray, acc_type: str, ctype: int, normalized: bool = False, with_minmax: bool = False, target: int = None) -> int:
        bv_idx = append_bv(arr.tobytes(), target=target)
        acc = {
            "bufferView": bv_idx,
            "componentType": ctype,
            "count": int(len(arr)),
            "type": acc_type,
        }
        if normalized:
            acc["normalized"] = True
        if with_minmax and len(arr) > 0:
            if arr.ndim == 1:
                acc["min"] = [float(arr.min())]
                acc["max"] = [float(arr.max())]
            else:
                acc["min"] = [float(x) for x in arr.min(axis=0)]
                acc["max"] = [float(x) for x in arr.max(axis=0)]
        gltf["accessors"].append(acc)
        return len(gltf["accessors"]) - 1

    # Rebuild meshes[*].primitives
    by_mesh = collections.defaultdict(list)
    for rec in prim_records:
        if len(rec["idx"]) == 0:
            continue
        pos = rec["pos"].astype("<f4")
        nrm = rec["nrm"].astype("<f4")
        attrs = {
            "POSITION": add_accessor(pos, "VEC3", 5126, with_minmax=True, target=34962),
            "NORMAL": add_accessor(nrm, "VEC3", 5126, target=34962),
        }
        if rec["uv"] is not None:
            attrs["TEXCOORD_0"] = add_accessor(rec["uv"].astype("<f4"), "VEC2", 5126, target=34962)
        if rec["tan"] is not None:
            attrs["TANGENT"] = add_accessor(rec["tan"].astype("<f4"), "VEC4", 5126, target=34962)
        if rec["col"] is not None:
            c_u16 = np.rint(np.clip(rec["col"], 0.0, 1.0) * 65535.0).astype("<u2")
            attrs["COLOR_0"] = add_accessor(c_u16, "VEC4", 5123, normalized=True, target=34962)

        idx_flat = rec["idx"].reshape(-1)
        if len(pos) <= 65535:
            idx_acc = add_accessor(idx_flat.astype("<u2"), "SCALAR", 5123, target=34963)
        else:
            idx_acc = add_accessor(idx_flat.astype("<u4"), "SCALAR", 5125, target=34963)

        p_dict = {"attributes": attrs, "indices": idx_acc, "mode": 4}
        if rec["mat"] >= 0:
            p_dict["material"] = rec["mat"]
        by_mesh[rec["mesh_idx"]].append(p_dict)

    for mi, mesh in enumerate(gltf.get("meshes", [])):
        mesh["primitives"] = by_mesh[mi]
    gltf["buffers"] = [{"byteLength": len(bin_buf)}]


def audit_stretched_walls(rel_list: list) -> list:
    """Scan all architectural GLBs for normal-mapped stretched wall planes (area>=12m2, ppm<24 or min_px<120)."""
    tex_dims = {
        fn: Image.open(os.path.join(TEX_DIR, fn)).size[0]
        for fn in os.listdir(TEX_DIR)
        if fn.endswith((".jpg", ".png"))
    }
    offenders = []
    for rel in rel_list:
        fp = os.path.join(WORLD_DIR, *rel.split("/"))
        gltf, bdata = parse_glb_full(fp)
        mats = gltf.get("materials", [])
        bad = []
        for mesh in gltf.get("meshes", []):
            for prim in mesh.get("primitives", []):
                attrs = prim.get("attributes", {})
                if "POSITION" not in attrs or "TEXCOORD_0" not in attrs:
                    continue
                mi = prim.get("material", -1)
                alb, nrm = get_mat_uris(gltf, mi)
                if not alb or not nrm:
                    continue
                tw = tex_dims.get(alb, 1024)
                pos = read_accessor_np(gltf, bdata, attrs["POSITION"]).astype(np.float64)
                uv = read_accessor_np(gltf, bdata, attrs["TEXCOORD_0"]).astype(np.float64)
                if "indices" in prim:
                    idx = read_accessor_np(gltf, bdata, prim["indices"]).astype(np.int64).reshape(-1, 3)
                else:
                    idx = np.arange(len(pos), dtype=np.int64).reshape(-1, 3)
                p0, p1, p2 = pos[idx[:, 0]], pos[idx[:, 1]], pos[idx[:, 2]]
                cr = np.cross(p1 - p0, p2 - p0)
                areas = 0.5 * np.linalg.norm(cr, axis=1)
                nrms = cr / np.maximum(np.linalg.norm(cr, axis=1, keepdims=True), 1e-8)
                u0, u1, u2 = uv[idx[:, 0]], uv[idx[:, 1]], uv[idx[:, 2]]
                uv_a = 0.5 * np.abs((u1[:, 0] - u0[:, 0]) * (u2[:, 1] - u0[:, 1]) - (u1[:, 1] - u0[:, 1]) * (u2[:, 0] - u0[:, 0]))
                # Evaluate per-quad / per-triangle texel density (NOT union UV bbox across tiled sub-quads!)
                plane_sum = {}
                for k in range(len(idx)):
                    if areas[k] < 1.0 or abs(nrms[k, 1]) > 0.45:
                        continue
                    key = (round(nrms[k, 0], 1), round(nrms[k, 1], 1), round(nrms[k, 2], 1), round(float(np.dot(nrms[k], p0[k])), 1), mi)
                    g = plane_sum.setdefault(key, [0.0, 0.0, [], [], 1e9, 1e9])
                    g[0] += float(areas[k])
                    g[1] += float(uv_a[k])
                    g[2].extend([p0[k], p1[k], p2[k]])
                    du_t = max(u0[k, 0], u1[k, 0], u2[k, 0]) - min(u0[k, 0], u1[k, 0], u2[k, 0])
                    dv_t = max(u0[k, 1], u1[k, 1], u2[k, 1]) - min(u0[k, 1], u1[k, 1], u2[k, 1])
                    g[4] = min(g[4], du_t * tw)
                    g[5] = min(g[5], dv_t * tw)
                for key, (a, ua, ps, _, min_pxu, min_pxv) in plane_sum.items():
                    if a < 12.0:
                        continue
                    pa = np.array(ps)
                    sp = pa.max(0) - pa.min(0)
                    w_m, h_m = max(sp[0], sp[2]), sp[1]
                    ppm = math.sqrt(max(ua, 1e-9) * (tw ** 2) / a)
                    if ppm < 24.0:
                        bad.append((ppm, a, w_m, h_m, min_pxu, min_pxv, alb))
        if bad:
            bad.sort(key=lambda x: x[0])
            offenders.append((bad[0][0], rel, len(bad), bad[0]))
    offenders.sort(key=lambda x: x[0])
    return offenders


def upgrade_glb_walls_and_scales(rel: str, stage_budget_rem: dict) -> dict:
    """Calibrate normalTexture.scale AND surgically fix stretched Type-A & Type-B walls on one GLB."""
    fp = os.path.join(WORLD_DIR, *rel.split("/"))
    spec = EXPECTED_GLBS.get(rel, {})
    stage = int(spec.get("stage", 1))
    max_tris = int(spec.get("max_tris", 2000))
    is_arch_bldg = rel.startswith(("buildings/", "heroes/", "landmarks/", "modular/"))

    gltf, bdata = parse_glb_full(fp)
    mats = gltf.get("materials", [])

    # 1. Calibrate normalTexture.scale on ALL normal-mapped materials
    scales_before = []
    scales_after = []
    json_changed = False
    for mi, m in enumerate(mats):
        nt = m.get("normalTexture")
        if nt is None:
            continue
        old_sc = round(float(nt.get("scale", 1.0)), 3)
        _, nrm_uri = get_mat_uris(gltf, mi)
        new_sc = target_normal_scale(nrm_uri, m.get("name", ""))
        scales_before.append(old_sc)
        scales_after.append(new_sc)
        if abs(old_sc - new_sc) > 1e-4 or "scale" not in nt:
            nt["scale"] = new_sc
            json_changed = True

    # 2. Surgical Type-A blank-swatch remap + Type-B long-wall metric subdivision (buildings/heroes/landmarks/modular only)
    mesh_changed = False
    type_a_fixed = 0
    type_b_fixed = 0
    tris_added = 0

    if is_arch_bldg:
        # Count current triangles in GLB
        cur_tris = 0
        for mesh in gltf.get("meshes", []):
            for prim in mesh.get("primitives", []):
                if "indices" in prim:
                    cur_tris += gltf["accessors"][prim["indices"]]["count"] // 3
                else:
                    cur_tris += gltf["accessors"][prim["attributes"]["POSITION"]]["count"] // 3
        glb_headroom = max(0, max_tris - cur_tris - 8)
        stage_headroom = max(0, stage_budget_rem.get(stage, 0))
        avail_tris = min(glb_headroom, stage_headroom)

        roof_mi = find_roof_material_idx(gltf)
        # Extract all primitives into editable arrays
        prim_recs = []
        roof_extra_chunks = collections.defaultdict(list)  # mesh_idx -> list of (pos, nrm, uv, col, tan, idx)

        for mesh_idx, mesh in enumerate(gltf.get("meshes", [])):
            for prim in mesh.get("primitives", []):
                attrs = prim.get("attributes", {})
                mi = int(prim.get("material", -1))
                pos = read_accessor_np(gltf, bdata, attrs["POSITION"]).astype(np.float32)
                nrm = read_accessor_np(gltf, bdata, attrs["NORMAL"]).astype(np.float32)
                uv = read_accessor_np(gltf, bdata, attrs["TEXCOORD_0"]).astype(np.float32) if "TEXCOORD_0" in attrs else None
                tan = read_accessor_np(gltf, bdata, attrs["TANGENT"]).astype(np.float32) if "TANGENT" in attrs else None
                col = read_color0_float(gltf, bdata, attrs["COLOR_0"]) if "COLOR_0" in attrs else None
                if "indices" in prim:
                    idx = read_accessor_np(gltf, bdata, prim["indices"]).astype(np.int64).reshape(-1, 3)
                else:
                    idx = np.arange(len(pos), dtype=np.int64).reshape(-1, 3)

                alb, nrm_uri = get_mat_uris(gltf, mi)
                can_edit = (uv is not None) and bool(alb) and bool(nrm_uri)
                if not can_edit:
                    prim_recs.append({"mesh_idx": mesh_idx, "mat": mi, "pos": pos, "nrm": nrm, "uv": uv, "col": col, "tan": tan, "idx": idx})
                    continue

                quads, rem_tris = pair_coplanar_quads(pos, idx)
                kept_tris = []
                same_mat_adds = []
                prim_modified = False

                # Also remap unpaired gable/side blank-swatch triangles (+0 tris!) onto mat_materials_roof
                for ti in rem_tris:
                    v3 = idx[ti]
                    p3 = pos[v3].astype(np.float64)
                    cr3 = np.cross(p3[1] - p3[0], p3[2] - p3[0])
                    a3 = 0.5 * float(np.linalg.norm(cr3))
                    if roof_mi >= 0 and a3 >= 2.5:
                        n3 = cr3 / max(float(np.linalg.norm(cr3)), 1e-8)
                        if abs(float(n3[1])) <= 0.45:
                            u3 = uv[v3].astype(np.float64)
                            u_min, u_max = float(u3[:, 0].min()), float(u3[:, 0].max())
                            v_min, v_max = float(u3[:, 1].min()), float(u3[:, 1].max())
                            uv_a3 = 0.5 * abs((u3[1, 0] - u3[0, 0]) * (u3[2, 1] - u3[0, 1]) - (u3[1, 1] - u3[0, 1]) * (u3[2, 0] - u3[0, 0]))
                            ppm3 = math.sqrt(max(uv_a3, 1e-9) * (1024.0 ** 2) / a3)
                            sp3 = p3.max(0) - p3.min(0)
                            qkind3 = classify_type_a_blank_swatch(alb, u_min, v_min, u_max, v_max, max(sp3[0], sp3[2]), sp3[1], ppm3)
                            if qkind3:
                                orig_srgb = sample_atlas_mean_srgb(alb, u_min, v_min, u_max, v_max)
                                ru0, rv0, ru1, rv1 = ROOF_QUADS[qkind3]
                                targ_srgb = sample_atlas_mean_srgb("vn_materials_roof_albedo.jpg", ru0, rv0, ru1, rv1)
                                tint_lin = compute_subtle_plaster_tint_lin(orig_srgb, targ_srgb)
                                ep, en, eu, ec, et, ei = emit_remapped_triangle(p3, n3, ROOF_QUADS[qkind3], tint_lin, float(p3[:, 1].max()))
                                roof_extra_chunks[mesh_idx].append((ep, en, eu, ec, et, ei))
                                type_a_fixed += 1
                                prim_modified = True
                                mesh_changed = True
                                continue
                    kept_tris.append(ti)

                for t1, t2, v4_idx, q_nrm, q_area in quads:
                    if q_area < 10.0 or abs(float(q_nrm[1])) > 0.45:
                        kept_tris.extend([t1, t2])
                        continue
                    pts4 = pos[v4_idx].astype(np.float64)
                    uvs4 = uv[v4_idx].astype(np.float64)
                    c0_4 = col[v4_idx].astype(np.float64) if col is not None else None
                    p4_ord, u4_ord, c4_ord, w_m, h_m = compute_quad_basis_and_corners(pts4, q_nrm, uvs4, c0_4)
                    u_min, u_max = float(u4_ord[:, 0].min()), float(u4_ord[:, 0].max())
                    v_min, v_max = float(u4_ord[:, 1].min()), float(u4_ord[:, 1].max())
                    uv_area = max((u_max - u_min) * (v_max - v_min), 1e-9)
                    ppm = math.sqrt(uv_area * (1024.0 ** 2) / max(q_area, 1e-6))

                    # Check Type-A blank swatch remap -> move onto existing mat_materials_roof!
                    quad_kind = classify_type_a_blank_swatch(alb, u_min, v_min, u_max, v_max, w_m, h_m, ppm) if roof_mi >= 0 else ""
                    if quad_kind:
                        # Metric tiling for clean plaster/concrete/corrugated panels
                        target_tile_m = 6.5 if quad_kind == "plaster" else 8.0
                        nx = max(1, min(4, int(round(w_m / target_tile_m)))) if w_m >= 9.0 else 1
                        ny = max(1, min(5, int(round(h_m / target_tile_m)))) if h_m >= 9.0 else 1
                        need = 2 * nx * ny - 2
                        while need > avail_tris and (nx > 1 or ny > 1):
                            if ny >= nx and ny > 1:
                                ny -= 1
                            elif nx > 1:
                                nx -= 1
                            need = 2 * nx * ny - 2
                        if need > avail_tris:
                            nx, ny, need = 1, 1, 0

                        # Compute color-matched dusty tint in linear [0..1] for COLOR_0
                        orig_srgb = sample_atlas_mean_srgb(alb, u_min, v_min, u_max, v_max)
                        ru0, rv0, ru1, rv1 = ROOF_QUADS[quad_kind]
                        targ_srgb = sample_atlas_mean_srgb("vn_materials_roof_albedo.jpg", ru0, rv0, ru1, rv1)
                        tint_lin = compute_subtle_plaster_tint_lin(orig_srgb, targ_srgb)

                        y_lo = float(p4_ord[:, 1].min())
                        y_hi = float(p4_ord[:, 1].max())
                        ep, en, eu, ec, et, ei = emit_subdivided_quad(
                            p4_ord, q_nrm, ROOF_QUADS[quad_kind], nx, ny,
                            c0_4=None, tint_rgb_lin=tint_lin, bake_ao_y=True,
                            y_min_wall=y_lo, y_max_wall=y_hi,
                        )
                        roof_extra_chunks[mesh_idx].append((ep, en, eu, ec, et, ei))
                        avail_tris -= need
                        tris_added += need
                        type_a_fixed += 1
                        prim_modified = True
                        mesh_changed = True
                        continue

                    # Check Type-B large single-quad cladding stretching -> tile in-place!
                    nx, ny = is_tileable_type_b_cladding(alb, u_min, v_min, u_max, v_max, w_m, h_m, ppm)
                    if nx * ny > 1:
                        need = 2 * nx * ny - 2
                        while need > avail_tris and (nx > 1 or ny > 1):
                            if nx >= ny and nx > 1:
                                nx -= 1
                            elif ny > 1:
                                ny -= 1
                            need = 2 * nx * ny - 2
                        if nx * ny > 1 and need <= avail_tris:
                            # Detect whether original quad V increases upward or downward
                            v_bl = float(u4_ord[0, 1])
                            v_tl = float(u4_ord[3, 1])
                            flip_v = v_tl > v_bl
                            ep, en, eu, ec, et, ei = emit_subdivided_quad(
                                p4_ord, q_nrm, (u_min, v_min, u_max, v_max), nx, ny,
                                c0_4=c4_ord, tint_rgb_lin=None, bake_ao_y=False,
                                uv_flip_v=flip_v,
                            )
                            same_mat_adds.append((ep, en, eu, ec, et, ei))
                            avail_tris -= need
                            tris_added += need
                            type_b_fixed += 1
                            prim_modified = True
                            mesh_changed = True
                            continue

                    kept_tris.extend([t1, t2])

                if not prim_modified:
                    prim_recs.append({"mesh_idx": mesh_idx, "mat": mi, "pos": pos, "nrm": nrm, "uv": uv, "col": col, "tan": tan, "idx": idx})
                else:
                    # Compact kept_tris + append same_mat_adds
                    new_idx = idx[kept_tris].copy() if kept_tris else np.zeros((0, 3), dtype=np.int64)
                    out_p, out_n, out_u, out_c, out_t = [pos], [nrm], [uv], ([col] if col is not None else None), ([tan] if tan is not None else None)
                    v_off = len(pos)
                    idx_parts = [new_idx]
                    for ep, en, eu, ec, et, ei in same_mat_adds:
                        out_p.append(np.asarray(ep, dtype=np.float32))
                        out_n.append(np.asarray(en, dtype=np.float32))
                        out_u.append(np.asarray(eu, dtype=np.float32))
                        if out_c is not None:
                            out_c.append(np.asarray(ec, dtype=np.float32))
                        if out_t is not None:
                            out_t.append(np.asarray(et, dtype=np.float32))
                        idx_parts.append(np.asarray(ei, dtype=np.int64) + v_off)
                        v_off += len(ep)
                    merged_idx = np.concatenate(idx_parts, axis=0)
                    # Compact unused vertices cleanly
                    if len(merged_idx) > 0:
                        m_p = np.concatenate(out_p, axis=0)
                        m_n = np.concatenate(out_n, axis=0)
                        m_u = np.concatenate(out_u, axis=0)
                        m_c = np.concatenate(out_c, axis=0) if out_c is not None else None
                        m_t = np.concatenate(out_t, axis=0) if out_t is not None else None
                        uniq, inv = np.unique(merged_idx.reshape(-1), return_inverse=True)
                        prim_recs.append({
                            "mesh_idx": mesh_idx,
                            "mat": mi,
                            "pos": m_p[uniq],
                            "nrm": m_n[uniq],
                            "uv": m_u[uniq],
                            "col": m_c[uniq] if m_c is not None else None,
                            "tan": m_t[uniq] if m_t is not None else None,
                            "idx": inv.reshape(-1, 3),
                        })

        # Merge Type-A remapped blank walls into existing mat_materials_roof primitive (0 extra draw calls!)
        if roof_extra_chunks and roof_mi >= 0:
            for mesh_idx, chunks in roof_extra_chunks.items():
                # Find existing roof primitive on this mesh
                target_rec = None
                for r in prim_recs:
                    if r["mesh_idx"] == mesh_idx and r["mat"] == roof_mi:
                        target_rec = r
                        break
                if target_rec is not None:
                    base_p = target_rec["pos"]
                    base_n = target_rec["nrm"]
                    base_u = target_rec["uv"]
                    base_c = target_rec["col"] if target_rec["col"] is not None else np.ones((len(base_p), 4), dtype=np.float32)
                    base_t = target_rec["tan"]
                    out_p, out_n, out_u, out_c = [base_p], [base_n], [base_u], [base_c]
                    out_t = [base_t] if base_t is not None else None
                    idx_parts = [target_rec["idx"]]
                    v_off = len(base_p)
                    for ep, en, eu, ec, et, ei in chunks:
                        out_p.append(np.asarray(ep, dtype=np.float32))
                        out_n.append(np.asarray(en, dtype=np.float32))
                        out_u.append(np.asarray(eu, dtype=np.float32))
                        out_c.append(np.asarray(ec, dtype=np.float32))
                        if out_t is not None:
                            out_t.append(np.asarray(et, dtype=np.float32))
                        idx_parts.append(np.asarray(ei, dtype=np.int64) + v_off)
                        v_off += len(ep)
                    target_rec["pos"] = np.concatenate(out_p, axis=0)
                    target_rec["nrm"] = np.concatenate(out_n, axis=0)
                    target_rec["uv"] = np.concatenate(out_u, axis=0)
                    target_rec["col"] = np.concatenate(out_c, axis=0)
                    if out_t is not None:
                        target_rec["tan"] = np.concatenate(out_t, axis=0)
                    target_rec["idx"] = np.concatenate(idx_parts, axis=0)
                else:
                    out_p, out_n, out_u, out_c, out_t, idx_parts = [], [], [], [], [], []
                    v_off = 0
                    for ep, en, eu, ec, et, ei in chunks:
                        out_p.append(np.asarray(ep, dtype=np.float32))
                        out_n.append(np.asarray(en, dtype=np.float32))
                        out_u.append(np.asarray(eu, dtype=np.float32))
                        out_c.append(np.asarray(ec, dtype=np.float32))
                        out_t.append(np.asarray(et, dtype=np.float32))
                        idx_parts.append(np.asarray(ei, dtype=np.int64) + v_off)
                        v_off += len(ep)
                    prim_recs.append({
                        "mesh_idx": mesh_idx,
                        "mat": roof_mi,
                        "pos": np.concatenate(out_p, axis=0),
                        "nrm": np.concatenate(out_n, axis=0),
                        "uv": np.concatenate(out_u, axis=0),
                        "col": np.concatenate(out_c, axis=0),
                        "tan": np.concatenate(out_t, axis=0),
                        "idx": np.concatenate(idx_parts, axis=0),
                    })

        if mesh_changed:
            new_bin = bytearray()
            pack_prim_buffers(gltf, new_bin, prim_recs)
            bdata = bytes(new_bin)
            stage_budget_rem[stage] = max(0, stage_budget_rem.get(stage, 0) - tris_added)

    if json_changed or mesh_changed:
        write_glb_full(fp, gltf, bdata)

    return {
        "rel": rel,
        "scales_before": scales_before,
        "scales_after": scales_after,
        "json_changed": json_changed,
        "mesh_changed": mesh_changed,
        "type_a_fixed": type_a_fixed,
        "type_b_fixed": type_b_fixed,
        "tris_added": tris_added,
    }


def main() -> int:
    # Phase 1: Recompile all 10 architectural normals + micro plaster normal + Rev 6.3 normals
    norm_before, norm_after = step1_recompile_normals()

    # Phase 2: Enable compress/high_quality=true on all 15 *_normal.png.import
    hq_before, hq_after, hq_total = step2_enable_high_quality_imports()

    # Collect target architectural GLBs (strictly excluding 19 Wave-2 GLBs & foliage/)
    arch_glbs = []
    for sub in ("buildings", "heroes", "landmarks", "modular", "props"):
        for fp in sorted(glob.glob(os.path.join(WORLD_DIR, sub, "*.glb"))):
            rel = f"{sub}/{os.path.basename(fp)}"
            if rel in WAVE2_SKIP_GLBS:
                continue
            arch_glbs.append(rel)

    # Compute current stage triangle totals so we strictly honor stage caps
    stage_cur = collections.Counter()
    for rel, spec in EXPECTED_GLBS.items():
        fp = os.path.join(WORLD_DIR, *rel.split("/"))
        gltf, bdata = parse_glb_full(fp)
        tris = 0
        for mesh in gltf.get("meshes", []):
            for prim in mesh.get("primitives", []):
                tris += gltf["accessors"][prim["indices"]]["count"] // 3 if "indices" in prim else gltf["accessors"][prim["attributes"]["POSITION"]]["count"] // 3
        stage_cur[int(spec.get("stage", 1))] += tris
    stage_rem = {st: max(0, cap - stage_cur[st]) for st, cap in STAGE_TRI_CAPS.items()}

    # Phase 3a: Audit UV stretching BEFORE
    bldg_glbs = [r for r in arch_glbs if not r.startswith("props/")]
    stretch_before = audit_stretched_walls(bldg_glbs)
    print(f"\n=== PHASE 3: STRETCHED WALL AUDIT BEFORE ({len(stretch_before)} GLBs < 24 px/m) — TOP 20 ===")
    for i, (ppm, rel, nf, w) in enumerate(stretch_before[:20], 1):
        _, a, wm, hm, pxu, pxv, alb = w
        print(f"  {i:2d}. {rel:44s} | {ppm:4.1f} px/m | {wm:4.1f}x{hm:4.1f}m | px={pxu:3.0f}x{pxv:3.0f} | {alb}")

    # Phase 3b & 4: Calibrate normalTexture.scale + surgically fix stretched Type-A & Type-B walls
    print(f"\n=== PHASE 4: CALIBRATING normalTexture.scale & FIXING STRETCHED WALLS ({len(arch_glbs)} GLBs; 19 Wave-2 skipped) ===")
    hist_before = collections.Counter()
    hist_after = collections.Counter()
    glbs_touched = 0
    glbs_uv_fixed = 0
    tot_a = 0
    tot_b = 0
    tot_tris_added = 0
    fixed_details = []

    for rel in arch_glbs:
        res = upgrade_glb_walls_and_scales(rel, stage_rem)
        for s in res["scales_before"]:
            hist_before[s] += 1
        for s in res["scales_after"]:
            hist_after[s] += 1
        if res["json_changed"] or res["mesh_changed"]:
            glbs_touched += 1
        if res["mesh_changed"]:
            glbs_uv_fixed += 1
            tot_a += res["type_a_fixed"]
            tot_b += res["type_b_fixed"]
            tot_tris_added += res["tris_added"]
            fixed_details.append(res)

    stretch_after = audit_stretched_walls(bldg_glbs)

    print("\n=== SUMMARY REPORT (BEFORE -> AFTER) ===")
    print("1. Normal Maps (15 maps):")
    for fn in sorted(norm_after.keys()):
        b, a = norm_before[fn], norm_after[fn]
        tag = "[ARCH10]" if fn in ARCH_10_NORMALS else ("[MICRO] " if fn == "vn_detail_micro_normal.png" else "[OTHER] ")
        print(
            f"  {tag} {fn:36s} | slope: {b['mean_slope']:.4f}->{a['mean_slope']:.4f} | "
            f"p95: {b['p95']:.4f}->{a['p95']:.4f} | B: {b['mean_b']:.1f}->{a['mean_b']:.1f}"
        )

    print(f"\n2. Normal Import High-Quality ETC2/BPTC: {hq_before}/{hq_total} -> {hq_after}/{hq_total}")
    print(f"3. GLB normalTexture.scale histogram ({glbs_touched}/{len(arch_glbs)} arch GLBs updated; 19 Wave-2 skipped):")
    print(f"   BEFORE: {dict(sorted(hist_before.items()))}")
    print(f"   AFTER : {dict(sorted(hist_after.items()))}")
    print(
        f"4. Stretched Wall UV Overhaul: {glbs_uv_fixed} GLBs remeshed/remapped "
        f"(Type-A blank swatches={tot_a}, Type-B long cladding quads={tot_b}, +{tot_tris_added} tris total)"
    )
    print(f"   Flagged GLBs (< 24 px/m normal-mapped wall): {len(stretch_before)} -> {len(stretch_after)}")
    if stretch_after:
        print("   Remaining < 24 px/m (non-blank architectural facades / minor):")
        for i, (ppm, rel, nf, w) in enumerate(stretch_after[:15], 1):
            _, a, wm, hm, pxu, pxv, alb = w
            print(f"     {i:2d}. {rel:44s} | {ppm:4.1f} px/m | {wm:4.1f}x{hm:4.1f}m | px={pxu:3.0f}x{pxv:3.0f} | {alb}")

    print("\n   Fixed GLB Details:")
    for r in fixed_details:
        print(f"     [FIXED] {r['rel']:44s} | TypeA={r['type_a_fixed']:2d} TypeB={r['type_b_fixed']:2d} | +{r['tris_added']:3d} tris")

    return 0


if __name__ == "__main__":
    sys.exit(main())
