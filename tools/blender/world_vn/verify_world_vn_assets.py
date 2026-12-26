#!/usr/bin/env python3
"""Automated Binary GLB, Clearance, Foliage MASK & Square PoT Texture Verifier
for Bus Simulator Viet Nam v0.2.0 World Asset Kit (`assets/world_vn/`).

Runs cleanly in system Python (zero Blender dependency). Exit code 0 = 100% PASS.
"""

import json
import math
import os
import struct
import sys
from PIL import Image

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
WORLD_DIR = os.path.join(REPO_ROOT, "assets", "world_vn")
TEX_DIR = os.path.join(WORLD_DIR, "textures")

EXPECTED_TEX_DIMS = {
    "vn_buildings_atlas_albedo.jpg":     1024,
    "vn_buildings_atlas_normal.png":      256,
    "vn_buildings_atlas_orm.png":         256,
    "vn_buildings_atlas_emissive.png":    256,
    "vn_buildings_variety_albedo.jpg":   1024,
    "vn_buildings_variety_emissive.png":  256,
    "vn_concrete_arch_albedo.jpg":        512,
    "vn_concrete_arch_normal.png":        256,
    "vn_concrete_arch_orm.png":           256,
    "vn_concrete_arch_emissive.png":      256,
    "vn_landmarks_signs_albedo.jpg":     1024,
    "vn_landmarks_signs_emissive.png":    256,
    "vn_qcvn_gantry_albedo.jpg":          512,
    "vn_qcvn_gantry_emissive.png":        256,
    "vn_foliage_atlas_rgba.png":          512,
    "vn_foliage_bark_albedo.jpg":         256,
    "vn_street_props_atlas_albedo.jpg":   512,
    "vn_street_props_atlas_emissive.png": 256,
    "vn_treeline_curtain_rgba.png":       512,
}

EXPECTED_GLBS = {
    "buildings/kit_vn_shophouse_a.glb":         {"max_tris": 1399,  "ground_y": (0.0, 0.05), "front": "+Z"},
    "buildings/kit_vn_shophouse_b.glb":         {"max_tris": 1399,  "ground_y": (0.0, 0.05), "front": "+Z"},
    "buildings/kit_vn_shophouse_c.glb":         {"max_tris": 1399,  "ground_y": (0.0, 0.05), "front": "+Z"},
    "buildings/kit_vn_shophouse_d.glb":         {"max_tris": 1399,  "ground_y": (0.0, 0.05), "front": "+Z/+X"},
    "buildings/kit_vn_warehouse_suburban.glb":  {"max_tris": 1399,  "ground_y": (0.0, 0.05), "front": "+Z"},
    "buildings/kit_vn_shophouse_row_a.glb":     {"max_tris": 1450,  "ground_y": (0.0, 0.05), "front": "+Z"},
    "buildings/kit_vn_shophouse_row_b.glb":     {"max_tris": 1450,  "ground_y": (0.0, 0.05), "front": "+Z"},
    "buildings/kit_vn_shophouse_row_c.glb":     {"max_tris": 1450,  "ground_y": (0.0, 0.05), "front": "+Z"},
    "buildings/kit_vn_corner_building.glb":     {"max_tris": 1450,  "ground_y": (0.0, 0.05), "front": "+Z/+X"},
    "buildings/kit_vn_factory_compound.glb":    {"max_tris": 1450,  "ground_y": (0.0, 0.05), "front": "+Z"},
    "buildings/kit_vn_apartment_midrise.glb":   {"max_tris": 1450,  "ground_y": (0.0, 0.05), "front": "+Z"},
    "landmarks/hero_bxmd_moi_terminal.glb":     {"max_tris": 12000, "ground_y": (0.0, 0.05), "front": "+Z"},
    "landmarks/hero_bxmd_gate.glb":             {"max_tris": 2200,  "ground_y": (0.0, 0.05), "front": "+Z/-Z"},
    "landmarks/hero_vn_repair_garage.glb":      {"max_tris": 3200,  "ground_y": (0.0, 0.05), "front": "+Z/-Z"},
    "landmarks/hero_vn_gas_station.glb":        {"max_tris": 4500,  "ground_y": (0.0, 0.05), "front": "+Z (drive X)"},
    "landmarks/hero_bridge_dong_nai_module.glb":{"max_tris": 5000,  "ground_y": (-16.1, -15.9), "front": "Z-span"},
    "landmarks/hero_gantry_qcvn.glb":           {"max_tris": 1800,  "ground_y": (0.0, 0.05), "front": "-Z/+Z"},
    "landmarks/hero_metro_suoi_tien.glb":       {"max_tris": 4200,  "ground_y": (0.0, 0.05), "front": "+Z"},
    "landmarks/hero_pedestrian_overpass.glb":   {"max_tris": 1800,  "ground_y": (0.0, 0.05), "front": "+Z"},
    "foliage/tree_vn_urban_shade.glb":          {"max_tris": 900,   "ground_y": (0.0, 0.05), "front": "radial", "foliage": True},
    "foliage/tree_vn_banana_cluster.glb":       {"max_tris": 600,   "ground_y": (0.0, 0.05), "front": "radial", "foliage": True},
    "foliage/shrub_vn_roadside.glb":            {"max_tris": 300,   "ground_y": (0.0, 0.05), "front": "radial", "foliage": True},
    "props/prop_vn_utility_pole.glb":           {"max_tris": 550,   "ground_y": (0.0, 0.05), "front": "-Z lamp"},
    "props/prop_vn_roadwork_barrier.glb":       {"max_tris": 300,   "ground_y": (0.0, 0.05), "front": "+Z/-Z"},
    "props/prop_vn_traffic_light.glb":          {"max_tris": 450,   "ground_y": (0.0, 0.05), "front": "+Z/-Z"},
    "props/prop_vn_bus_shelter.glb":            {"max_tris": 350,   "ground_y": (0.0, 0.05), "front": "+Z"},
    "props/prop_vn_billboard.glb":              {"max_tris": 260,   "ground_y": (0.0, 0.05), "front": "+Z/-Z"},
    "props/prop_vn_median_lamp.glb":            {"max_tris": 260,   "ground_y": (0.0, 0.05), "front": "+Z/-Z"},
    "props/prop_vn_parked_coach.glb":           {"max_tris": 650,   "ground_y": (0.0, 0.05), "front": "+Z"},
    "props/prop_vn_parked_street.glb":          {"max_tris": 580,   "ground_y": (0.0, 0.05), "front": "+Z"},
    "props/prop_vn_sidewalk_life.glb":          {"max_tris": 450,   "ground_y": (0.0, 0.05), "front": "+Z"},
}


def parse_glb(glb_path: str):
    with open(glb_path, "rb") as f:
        data = f.read()
    if len(data) < 20:
        raise ValueError("File too small")
    magic, version, length = struct.unpack_from("<4sII", data, 0)
    if magic != b"glTF" or version != 2:
        raise ValueError(f"Bad GLB header: magic={magic!r}, version={version}")
    if length != len(data):
        raise ValueError(f"GLB length mismatch: header={length} vs file={len(data)}")
    json_len, json_type = struct.unpack_from("<I4s", data, 12)
    if json_type != b"JSON":
        raise ValueError(f"Missing JSON chunk: {json_type!r}")
    gltf = json.loads(data[20:20 + json_len].decode("utf-8"))
    bin_off = 20 + json_len
    bin_data = b""
    if bin_off + 8 <= len(data):
        bin_len, bin_type = struct.unpack_from("<I4s", data, bin_off)
        if bin_type == b"BIN\x00":
            bin_data = data[bin_off + 8:bin_off + 8 + bin_len]
    return gltf, bin_data, len(data)


def read_accessor_vec2(gltf, bin_data, acc_idx):
    acc = gltf["accessors"][acc_idx]
    bv = gltf["bufferViews"][acc["bufferView"]]
    offset = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    stride = bv.get("byteStride", 8)
    pts = []
    for i in range(acc["count"]):
        u, v = struct.unpack_from("<ff", bin_data, offset + i * stride)
        pts.append((u, v))
    return pts


def read_accessor_vec3(gltf, bin_data, acc_idx):
    acc = gltf["accessors"][acc_idx]
    bv = gltf["bufferViews"][acc["bufferView"]]
    offset = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    stride = bv.get("byteStride", 12)
    pts = []
    for i in range(acc["count"]):
        x, y, z = struct.unpack_from("<fff", bin_data, offset + i * stride)
        pts.append((x, y, z))
    return pts


def count_tris_and_aabb(gltf, bin_data):
    tris = 0
    all_pts = []
    for mesh in gltf.get("meshes", []):
        for prim in mesh.get("primitives", []):
            pos_idx = prim["attributes"]["POSITION"]
            pts = read_accessor_vec3(gltf, bin_data, pos_idx)
            all_pts.extend(pts)
            if "indices" in prim:
                idx_acc = gltf["accessors"][prim["indices"]]
                tris += idx_acc["count"] // 3
            else:
                tris += len(pts) // 3
    xs = [p[0] for p in all_pts]
    ys = [p[1] for p in all_pts]
    zs = [p[2] for p in all_pts]
    aabb = (
        (min(xs), max(xs)),
        (min(ys), max(ys)),
        (min(zs), max(zs)),
    )
    return tris, aabb, all_pts


def check_jpeg_baseline_no_icc(jpg_path: str, errors: list):
    with open(jpg_path, "rb") as f:
        data = f.read()
    if not data.startswith(b"\xff\xd8"):
        errors.append(f"[JPG] Bad SOI header: {jpg_path}")
        return
    if b"ICC_PROFILE" in data:
        errors.append(f"[JPG] Embedded ICC profile found in {os.path.basename(jpg_path)}")
    # Verify baseline SOF0 (0xFFC0) and no progressive SOF2 (0xFFC2)
    i = 2
    found_sof0 = False
    while i < len(data) - 4:
        if data[i] != 0xFF:
            i += 1
            continue
        while i < len(data) and data[i] == 0xFF:
            i += 1
        if i >= len(data):
            break
        marker = data[i]
        i += 1
        if marker in (0xD8, 0xD9, 0x01) or (0xD0 <= marker <= 0xD7):
            continue
        if marker == 0xDA:
            break
        seg_len = struct.unpack_from(">H", data, i)[0]
        if marker == 0xC0:
            found_sof0 = True
        elif marker == 0xC2:
            errors.append(f"[JPG] Progressive JPEG (SOF2) forbidden in {os.path.basename(jpg_path)}")
        i += seg_len
    if not found_sof0:
        errors.append(f"[JPG] Missing baseline SOF0 marker in {os.path.basename(jpg_path)}")


def main() -> int:
    errors = []
    warnings = []

    print("=== 1. Verifying VRAM-Optimized Square PoT Textures in assets/world_vn/textures/ ===")
    tex_bytes = 0
    est_vram_mb = 0.0
    found_tex = set()
    if not os.path.isdir(TEX_DIR):
        errors.append(f"Missing texture dir: {TEX_DIR}")
    else:
        for fn in sorted(os.listdir(TEX_DIR)):
            if fn.endswith(".import"):
                continue
            fp = os.path.join(TEX_DIR, fn)
            if not os.path.isfile(fp):
                continue
            found_tex.add(fn)
            sz = os.path.getsize(fp)
            tex_bytes += sz
            im = Image.open(fp)
            w, h = im.size
            is_pot = (w == h) and (w > 0) and ((w & (w - 1)) == 0)
            if not is_pot:
                errors.append(f"[TEX] Non-square/non-PoT texture {fn}: {w}x{h}")
            exp_dim = EXPECTED_TEX_DIMS.get(fn)
            if exp_dim is not None and (w != exp_dim or h != exp_dim):
                errors.append(f"[TEX] Dimension mismatch for {fn}: got {w}x{h}, expected {exp_dim}x{exp_dim}")
            if fn.lower().endswith((".jpg", ".jpeg")):
                check_jpeg_baseline_no_icc(fp, errors)
            if fn == "vn_treeline_curtain_rgba.png" and im.mode != "RGBA":
                errors.append(f"[TEX] {fn} must be RGBA PNG, got mode={im.mode}")
            # Estimate Vulkan BPTC 8bpp + mipmaps (1.333x) VRAM footprint
            vram_mb = (w * h * 1.0 * 1.3333) / (1024.0 * 1024.0)
            est_vram_mb += vram_mb
            print(f"  OK {fn:36s} | {w:4d}x{h:4d} | {sz/1024:6.1f} KB | ~{vram_mb:.2f} MB VRAM")
        for req_fn in sorted(EXPECTED_TEX_DIMS):
            if req_fn not in found_tex:
                errors.append(f"[TEX] Missing required texture: {req_fn}")
    print(f"  Estimated World VN Texture VRAM (8bpp BPTC + mips): {est_vram_mb:.2f} MB (cap <= 10.50 MB)")
    if est_vram_mb > 10.50:
        errors.append(f"[VRAM] Estimated World VN texture VRAM {est_vram_mb:.2f} MB exceeds 10.50 MB budget!")

    print(f"\n=== 2. Verifying {len(EXPECTED_GLBS)} Required World VN GLBs ===")
    glb_bytes = 0
    for rel, spec in EXPECTED_GLBS.items():
        fp = os.path.join(WORLD_DIR, *rel.split("/"))
        if not os.path.isfile(fp):
            errors.append(f"[GLB] Missing deliverable: assets/world_vn/{rel}")
            continue
        try:
            gltf, bin_data, fsize = parse_glb(fp)
        except Exception as exc:
            errors.append(f"[GLB] Invalid GLB {rel}: {exc}")
            continue

        glb_bytes += fsize
        tris, (ax, ay, az), pts = count_tris_and_aabb(gltf, bin_data)
        mats = gltf.get("materials", [])

        if tris > spec["max_tris"]:
            errors.append(f"[POLY] {rel}: {tris} tris > cap {spec['max_tris']}")
        if not (spec["ground_y"][0] - 0.05 <= ay[0] <= spec["ground_y"][1] + 0.05):
            errors.append(f"[GROUND] {rel}: min Y={ay[0]:.3f} outside {spec['ground_y']}")

        # Check all external texture URIs resolve cleanly
        for im_ent in gltf.get("images", []):
            uri = im_ent.get("uri")
            if uri:
                resolved = os.path.normpath(os.path.join(os.path.dirname(fp), uri))
                if not os.path.isfile(resolved):
                    errors.append(f"[URI] Missing referenced texture {uri} in {rel}")

        # Foliage strict MASK check (NEVER BLEND!) / Opaque CULL_BACK check (doubleSided=false)
        if spec.get("foliage"):
            found_mask = False
            for m in mats:
                am = m.get("alphaMode", "OPAQUE")
                if am == "BLEND":
                    errors.append(f"[FOLIAGE] {rel} material '{m.get('name')}' uses forbidden alphaMode=BLEND!")
                if am == "MASK":
                    found_mask = True
                    co = float(m.get("alphaCutoff", 0.5))
                    if not (0.25 <= co <= 0.35):
                        errors.append(f"[FOLIAGE] {rel} alphaCutoff={co} outside [0.25..0.35]")
                    if not m.get("doubleSided", False):
                        errors.append(f"[FOLIAGE] {rel} MASK material missing doubleSided=true")
            if not found_mask:
                errors.append(f"[FOLIAGE] {rel} has no alphaMode=MASK material")
        else:
            for m in mats:
                if m.get("doubleSided", False):
                    errors.append(f"[CULL] Opaque GLB {rel} material '{m.get('name')}' has doubleSided=true (must be false)")

        # Hero POI specific geometric & clearance assertions
        if rel == "landmarks/hero_bxmd_moi_terminal.glb":
            # Drive apron Z > 3.2 must stay strictly clear below Y = 5.60m, and outer canopy Z > 4.5 >= 5.80m!
            apron_blockers = [p for p in pts if p[2] > 3.20 and 0.05 < p[1] < 5.60]
            canopy_ys = [p[1] for p in pts if p[2] > 4.5 and p[1] > 1.0]
            min_clear = min(canopy_ys) if canopy_ys else 0.0
            if apron_blockers:
                errors.append(f"[CLEAR] BXMD Moi drive apron Z>3.2 obstructed below Y=5.60m by {len(apron_blockers)} verts!")
            if min_clear < 5.80:
                errors.append(f"[CLEAR] BXMD Moi canopy outer clearance {min_clear:.2f}m < 5.80m")
            print(f"  OK {rel:42s} | {tris:5d}/{spec['max_tris']:5d} tris | {fsize/1024:5.1f} KB | "
                  f"W={ax[1]-ax[0]:.1f} H={ay[1]-ay[0]:.1f} D={az[1]-az[0]:.1f} | canopy_clear={min_clear:.2f}m")
        elif rel == "landmarks/hero_bxmd_gate.glb":
            # Center road opening |X| <= 7.0m (14.0m W) and Y: 0.0..6.35m MUST have ZERO geometry inside!
            gate_blockers = [p for p in pts if abs(p[0]) <= 7.00 and p[1] < 6.35]
            gate_over = [p[1] for p in pts if abs(p[0]) <= 7.00]
            min_clear = min(gate_over) if gate_over else 0.0
            if gate_blockers:
                errors.append(f"[CLEAR] BXMD Gate opening |X|<=7.0 Y<6.35 obstructed by {len(gate_blockers)} verts!")
            if min_clear < 6.35:
                errors.append(f"[CLEAR] BXMD Gate overhead clearance {min_clear:.2f}m < 6.35m")
            print(f"  OK {rel:42s} | {tris:5d}/{spec['max_tris']:5d} tris | {fsize/1024:5.1f} KB | "
                  f"W={ax[1]-ax[0]:.1f} H={ay[1]-ay[0]:.1f} D={az[1]-az[0]:.1f} | clear_W>=14.0m clear_H={min_clear:.2f}m")
        elif rel == "landmarks/hero_vn_repair_garage.glb":
            # Central drive-through bay |X| <= 4.6m (9.2m W) and Y: 0.0..5.85m MUST have ZERO geometry inside!
            bay_blockers = [p for p in pts if abs(p[0]) <= 4.60 and p[1] < 5.85]
            bay_over = [p[1] for p in pts if abs(p[0]) <= 4.60]
            min_clear = min(bay_over) if bay_over else 0.0
            if bay_blockers:
                errors.append(f"[CLEAR] Repair Garage bay |X|<=4.6 Y<5.85 obstructed by {len(bay_blockers)} verts!")
            if min_clear < 5.85:
                errors.append(f"[CLEAR] Repair Garage overhead clearance {min_clear:.2f}m < 5.85m")
            print(f"  OK {rel:42s} | {tris:5d}/{spec['max_tris']:5d} tris | {fsize/1024:5.1f} KB | "
                  f"W={ax[1]-ax[0]:.1f} H={ay[1]-ay[0]:.1f} D={az[1]-az[0]:.1f} | clear_W>=9.2m clear_H={min_clear:.2f}m")
        elif rel == "landmarks/hero_vn_gas_station.glb":
            # Check center drive lane (Z in [-1.2, +5.5], X in [-10, +10]) has NO geometry between Y=0.05 and Y=5.20!
            lane_blockers = [p for p in pts if (-1.20 < p[2] < 5.50) and (-10.0 < p[0] < 10.0) and (0.05 < p[1] < 5.20)]
            canopy_ys = [p[1] for p in pts if (-1.20 < p[2] < 5.50) and p[1] > 4.0]
            min_clear = min(canopy_ys) if canopy_ys else 0.0
            if lane_blockers:
                errors.append(f"[CLEAR] Gas station center drive lane obstructed by {len(lane_blockers)} verts!")
            if min_clear < 5.20:
                errors.append(f"[CLEAR] Gas station canopy clearance {min_clear:.2f}m < 5.20m")
            # BUG-V020-P1-03: Verify freestanding VN-OIL price totem sits cleanly OUTSIDE canopy (X:-11.2..+11.2, Z:-3.0..+7.8)
            # with >= 0.80m air gap from canopy corner (+11.25, +7.82) and ground flush Y = 0.0..5.20m
            totem_pts = [p for p in pts if p[0] > 11.5 and p[2] > 7.8]
            if not totem_pts:
                errors.append("[TOTEM] Missing freestanding price totem outside canopy footprint!")
                totem_gap_x = 0.0
                totem_gap_xz = 0.0
                totem_max_y = 0.0
            else:
                tx_min = min(p[0] for p in totem_pts)
                tz_min = min(p[2] for p in totem_pts)
                ty_min = min(p[1] for p in totem_pts)
                totem_max_y = max(p[1] for p in totem_pts)
                totem_gap_x = tx_min - 11.25
                totem_gap_xz = math.hypot(max(0.0, tx_min - 11.25), max(0.0, tz_min - 7.82))
                if totem_gap_x < 0.80 or totem_gap_xz < 0.80:
                    errors.append(f"[TOTEM] Insufficient canopy corner air gap: dx={totem_gap_x:.2f}m, diag={totem_gap_xz:.2f}m (< 0.80m)")
                if abs(ty_min) > 0.02 or totem_max_y > 5.25:
                    errors.append(f"[TOTEM] Price totem Y range [{ty_min:.2f}..{totem_max_y:.2f}] outside [0.0..5.20m]")
            # Verify canopy corner intersection zone (X>9.5, Z>6.7, Y in 4.0..5.25) is strictly empty!
            corner_clip = [p for p in pts if (9.5 < p[0] < 11.6) and (6.7 < p[2] < 8.0) and (0.5 < p[1] < 5.25)]
            if corner_clip:
                errors.append(f"[TOTEM] Found {len(corner_clip)} verts clipping old canopy corner zone!")
            # Verify warm-white LED soffit strip material emissiveStrength >= 2.5
            led_mats = [m for m in mats if m.get("name") == "mat_vnoil_led_soffit"]
            led_str = 0.0
            if led_mats:
                led_str = float(
                    led_mats[0].get("extensions", {})
                    .get("KHR_materials_emissive_strength", {})
                    .get("emissiveStrength", 0.0)
                )
            if led_str < 2.5:
                errors.append(f"[NIGHT] Gas station mat_vnoil_led_soffit missing or emissiveStrength={led_str:.2f} < 2.5")
            print(f"  OK {rel:42s} | {tris:5d}/{spec['max_tris']:5d} tris | {fsize/1024:5.1f} KB | "
                  f"W={ax[1]-ax[0]:.1f} H={ay[1]-ay[0]:.1f} D={az[1]-az[0]:.1f} | canopy_clear={min_clear:.2f}m | "
                  f"totem_gap_x={totem_gap_x:.2f}m diag={totem_gap_xz:.2f}m Y<= {totem_max_y:.2f}m | LED={led_str:.1f}")
        elif rel == "landmarks/hero_bridge_dong_nai_module.glb":
            span_l = az[1] - az[0]
            span_w = ax[1] - ax[0]
            if abs(span_l - 75.5) > 0.05 or abs(span_w - 20.4) > 0.05:
                errors.append(f"[BRIDGE] Bad span dimensions L={span_l:.2f} (expect 75.5), W={span_w:.2f} (expect 20.4)")
            # Roadway center carriageway (|X| < 9.35) must have zero obstacles in Y = (0.02 .. 5.5)
            deck_obs = [p for p in pts if abs(p[0]) < 9.35 and 0.02 < p[1] < 5.5]
            if deck_obs:
                errors.append(f"[BRIDGE] Road carriageway obstructed by {len(deck_obs)} verts")
            print(f"  OK {rel:42s} | {tris:5d}/{spec['max_tris']:5d} tris | {fsize/1024:5.1f} KB | "
                  f"L={span_l:.2f}m W={span_w:.2f}m Y=[{ay[0]:.2f}..{ay[1]:.2f}]")
        elif rel == "landmarks/hero_gantry_qcvn.glb":
            span_w = ax[1] - ax[0]
            if abs(span_w - 24.0) > 0.25:
                errors.append(f"[GANTRY] Width {span_w:.2f}m != 24.0m")
            # Overhead span (|X| < 10.5) must have ZERO vertices below Y = 6.20m!
            overhead_ys = [p[1] for p in pts if abs(p[0]) < 10.5]
            min_clear = min(overhead_ys) if overhead_ys else 0.0
            if min_clear < 6.20:
                errors.append(f"[GANTRY] Overhead clearance {min_clear:.2f}m < 6.20m")
            print(f"  OK {rel:42s} | {tris:5d}/{spec['max_tris']:5d} tris | {fsize/1024:5.1f} KB | "
                  f"W={span_w:.2f}m | clear_H={min_clear:.2f}m")
        elif rel == "landmarks/hero_pedestrian_overpass.glb":
            span_w = ax[1] - ax[0]
            if abs(span_w - 34.0) > 0.25:
                errors.append(f"[OVERPASS] Width {span_w:.2f}m != 34.0m")
            # Clear vehicle underside across X: -14.5..+14.5 must be strictly >= 6.20m!
            span_ys = [p[1] for p in pts if abs(p[0]) <= 14.5]
            min_clear = min(span_ys) if span_ys else 0.0
            if min_clear < 6.20:
                errors.append(f"[OVERPASS] Underside clearance across |X|<=14.5 is {min_clear:.2f}m < 6.20m")
            # Staircase towers must stay strictly at |X| >= 15.20m (zero low verts inside |X| < 15.15m!)
            stair_intruders = [p for p in pts if p[1] < 6.20 and abs(p[0]) < 15.15]
            if stair_intruders:
                errors.append(f"[OVERPASS] {len(stair_intruders)} low verts intrude inside |X| < 15.15m!")
            print(f"  OK {rel:42s} | {tris:5d}/{spec['max_tris']:5d} tris | {fsize/1024:5.1f} KB | "
                  f"W={span_w:.2f}m H={ay[1]-ay[0]:.2f}m | clear_H={min_clear:.2f}m")
        elif rel == "props/prop_vn_traffic_light.glb":
            # Rev 3: Cantilever arm extends along -X (X: 0..-5.0m), roadway overhang (X < -1.15) strictly Y >= 5.38m!
            arm_ys = [p[1] for p in pts if p[0] < -1.15]
            min_clear = min(arm_ys) if arm_ys else 0.0
            if min_clear < 5.38:
                errors.append(f"[TRAFFIC_LIGHT] Cantilever overhang clearance {min_clear:.2f}m < 5.38m")
            if ax[0] > -4.95:
                errors.append(f"[TRAFFIC_LIGHT] Cantilever arm -X reach {ax[0]:.2f}m > -4.95m (must reach -5.0m)")
            # Exact dual-material contract: Material 0 = mat_street_props, Material 1 = mat_traffic_countdown_live
            mat_names = [m.get("name", "") for m in mats]
            if len(mats) != 2 or mat_names[0] != "mat_street_props" or mat_names[1] != "mat_traffic_countdown_live":
                errors.append(f"[TRAFFIC_LIGHT] Must have exactly 2 materials ['mat_street_props', 'mat_traffic_countdown_live'], got {mat_names}")
            # Verify Material 1 display quads exist on BOTH +Z & -Z with V=0 TOP (Red) and V=1 BOTTOM (Green)
            live_pos_uv = []
            for mesh in gltf.get("meshes", []):
                for prim in mesh.get("primitives", []):
                    if prim.get("material") == 1:
                        p_arr = read_accessor_vec3(gltf, bin_data, prim["attributes"]["POSITION"])
                        uv_arr = read_accessor_vec2(gltf, bin_data, prim["attributes"]["TEXCOORD_0"])
                        live_pos_uv.extend(zip(p_arr, uv_arr))
            if not live_pos_uv:
                errors.append("[TRAFFIC_LIGHT] No geometry bound to Material 1 (mat_traffic_countdown_live)!")
            else:
                has_pos_z = any(p[2] > 0.05 for p, _ in live_pos_uv)
                has_neg_z = any(p[2] < -0.05 for p, _ in live_pos_uv)
                if not (has_pos_z and has_neg_z):
                    errors.append(f"[TRAFFIC_LIGHT] Live display quads missing dual faces (+Z={has_pos_z}, -Z={has_neg_z})")
                # Check overhead lens quad (X < -3.0, U <= 0.42): max-Y vertex must have glTF V <= 0.06, min-Y V >= 0.94!
                ov_lens = [(p, uv) for p, uv in live_pos_uv if p[0] < -3.0 and uv[0] <= 0.42]
                ov_cnt  = [(p, uv) for p, uv in live_pos_uv if p[0] < -2.5 and uv[0] >= 0.44]
                if not ov_lens or not ov_cnt:
                    errors.append("[TRAFFIC_LIGHT] Missing overhead 3-lens or 2-digit countdown UV islands on mat_traffic_countdown_live!")
                else:
                    y_hi = max(p[1] for p, _ in ov_lens)
                    y_lo = min(p[1] for p, _ in ov_lens)
                    v_at_top = [uv[1] for p, uv in ov_lens if abs(p[1] - y_hi) < 0.02]
                    v_at_bot = [uv[1] for p, uv in ov_lens if abs(p[1] - y_lo) < 0.02]
                    if not v_at_top or max(v_at_top) > 0.06:
                        errors.append(f"[TRAFFIC_LIGHT] 3-lens UV V at TOP is {v_at_top} (must be ~0.02 so Red is TOP!)")
                    if not v_at_bot or min(v_at_bot) < 0.94:
                        errors.append(f"[TRAFFIC_LIGHT] 3-lens UV V at BOTTOM is {v_at_bot} (must be ~0.98 so Green is BOTTOM!)")
            print(f"  OK {rel:42s} | {tris:5d}/{spec['max_tris']:5d} tris | {fsize/1024:5.1f} KB | "
                  f"reach_X={ax[0]:.2f}m H={ay[1]-ay[0]:.2f}m | arm_clear={min_clear:.2f}m | mats={mat_names}")
        elif rel == "props/prop_vn_sidewalk_life.glb":
            if ax[0] < -2.15 or ax[1] > 2.15 or az[0] < -1.05 or az[1] > 1.05 or ay[1] > 2.76:
                errors.append(f"[SIDEWALK] Bounds X={ax} Y={ay} Z={az} exceed [-2.1..2.1]x[0..2.75]x[-1.0..1.0]")
            print(f"  OK {rel:42s} | {tris:5d}/{spec['max_tris']:5d} tris | {fsize/1024:5.1f} KB | "
                  f"W={ax[1]-ax[0]:.2f} H={ay[1]-ay[0]:.2f} D={az[1]-az[0]:.2f}")
        elif rel == "props/prop_vn_median_lamp.glb":
            has_lamp_em = any(
                (not m.get("pbrMetallicRoughness", {}).get("baseColorTexture"))
                and any(float(c) > 0.05 for c in m.get("emissiveFactor", [0, 0, 0]))
                for m in mats
            )
            if not has_lamp_em:
                errors.append("[MEDIAN_LAMP] Missing untextured emissive mat_lamp_emissive-compatible head material!")
            print(f"  OK {rel:42s} | {tris:5d}/{spec['max_tris']:5d} tris | {fsize/1024:5.1f} KB | "
                  f"W={ax[1]-ax[0]:.2f} H={ay[1]-ay[0]:.2f} D={az[1]-az[0]:.2f} | mat_lamp_emissive=OK")
        else:
            print(f"  OK {rel:42s} | {tris:5d}/{spec['max_tris']:5d} tris | {fsize/1024:5.1f} KB | "
                  f"W={ax[1]-ax[0]:.2f} H={ay[1]-ay[0]:.2f} D={az[1]-az[0]:.2f}")

    # Check total payload of assets/world_vn/ strictly <= 14.0 MB
    total_all = 0
    for root, _, files in os.walk(WORLD_DIR):
        for fn in files:
            if fn.endswith(".import"):
                continue
            total_all += os.path.getsize(os.path.join(root, fn))
    total_mb = total_all / (1024.0 * 1024.0)
    glb_mb = glb_bytes / (1024.0 * 1024.0)
    print(f"\n=== 3. Total Payload Summary ===")
    print(f"  Textures: {tex_bytes / (1024.0*1024.0):.2f} MB | GLBs: {glb_mb:.2f} MB (cap <= 5.50 MB) | TOTAL assets/world_vn/: {total_mb:.2f} MB (cap <= 14.00 MB)")
    if glb_mb > 5.50:
        errors.append(f"[SIZE] Total World VN GLBs disk size {glb_mb:.2f} MB exceeds 5.50 MB cap!")
    if total_mb > 14.0:
        errors.append(f"[SIZE] Total assets/world_vn/ payload {total_mb:.2f} MB exceeds 14.0 MB cap!")

    if errors:
        print("\n[FAIL] Verification Errors:")
        for e in errors:
            print("  -", e)
        return 1
    print(f"\n[PASS] ALL {len(EXPECTED_GLBS)} GLBs + {len(EXPECTED_TEX_DIMS)} SQUARE POT TEXTURES PASSED 100% OF CHECKS!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
