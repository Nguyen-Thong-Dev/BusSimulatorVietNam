#!/usr/bin/env python3
"""Automated QA Verifier for Official Primary Bus Asset (vn_bluesky_45).

Validates the promoted production GLB, BUSSID livery textures, under-bus
contact AO texture, and staging .gdignore guard for Bus Simulator Viet Nam
using Python standard library only (zero external dependencies, ASCII-only).

Usage:
    python tools/pipeline/verify_bus_asset.py
"""

import json
import os
import re
import struct
import sys
import zlib

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))

GLB_REL = "assets/models/buses/vn_bluesky_45.glb"
STAGING_DIR_REL = "assets/models/buses/staging"
STAGING_GDIGNORE_REL = "assets/models/buses/staging/.gdignore"
LIVERY_DEFAULT_REL = "assets/textures/liveries/vn_bluesky_45_default.png"
LIVERY_TEMPLATE_REL = "assets/textures/liveries/vn_bluesky_45_template.png"
CONTACT_AO_REL = "assets/textures/vehicles/bus_contact_ao.png"

MAX_GLB_BYTES = int(11.0 * 1024 * 1024)
MAX_TOTAL_TRIS = 62000
EXPECTED_MATERIAL_COUNT = 19
EXPECTED_IMAGE_COUNT = 17
EXPECTED_TEXTURE_COUNT = 18
REQUIRED_CPV2_OPAQUE_MATS = ("mat_cpv2_cockpit", "mat_cpv2_pad", "mat_cpv2_grain")
REQUIRED_CPV2_GLASS_MAT = "mat_cpv2_glass"

JPEG_SOF_MARKERS = {
    0xC0, 0xC1, 0xC2, 0xC3,
    0xC5, 0xC6, 0xC7,
    0xC9, 0xCA, 0xCB,
    0xCD, 0xCE, 0xCF,
}

REQUIRED_CORE_NODES = (
    "Body_Chassis",
    "Glass_Exterior",
    "Cockpit_Interior",
    "Wheel_FL",
    "Wheel_FR",
    "Wheel_RL",
    "Wheel_RR",
    "Door_Front",
    "Door_Front_Arm",
    "Anchor_CockpitEye",
    "SteeringWheel",
    "Needle_Speed",
    "Needle_RPM",
    "Dash_LCD_Surface",
    "GearLever",
    "ParkingBrakeLever",
    "Pedal_Gas",
    "Pedal_Brake",
    "Stalk_Left",
    "Stalk_Right",
    "Wiper_L",
    "Wiper_R",
    "Mirror_L",
    "Mirror_R",
    "MirrorSurface_L",
    "MirrorSurface_R",
    "Emblem_Default_Front",
    "Emblem_Default_Rear",
    "Seat_RearBench_5",
)

REQUIRED_LUGGAGE_DOORS = (
    "LuggageDoor_L1",
    "LuggageDoor_L2",
    "LuggageDoor_L3",
    "LuggageDoor_R1",
    "LuggageDoor_R2",
    "LuggageDoor_R3",
)

REQUIRED_BUTTON_NODES = (
    "Btn_DoorFront",
    "Btn_DoorMid",
    "Btn_Hazard",
    "Btn_Headlights",
    "Btn_HighBeam",
    "Btn_ParkingBrake",
    "Btn_Retarder",
    "Btn_Wiper",
)

REQUIRED_LIGHT_NODES = (
    "Light_Brake_High",
    "Light_Brake_L",
    "Light_Brake_R",
    "Light_Head_L",
    "Light_Head_R",
    "Light_Reverse_L",
    "Light_Reverse_R",
    "Light_Turn_FL",
    "Light_Turn_FR",
    "Light_Turn_RL",
    "Light_Turn_RR",
)

REQUIRED_SOCKET_NODES = (
    "Socket_CabinInterior",
    "Socket_Emblem_Front",
    "Socket_Emblem_Rear",
    "Socket_Grille",
    "Socket_LedBoard",
    "Socket_Mirrors",
    "Socket_PlateFront",
    "Socket_PlateRear",
    "Socket_RoofAC",
    "Socket_SunVisor",
)

REQUIRED_SEAT_NODES = tuple(
    f"Seat_{side}{row:02d}_{pos}"
    for side in ("L", "R")
    for row in range(1, 11)
    for pos in ("A", "W")
)

REQUIRED_CURTAIN_L_NODES = tuple(f"Cabin_Curtain_L{i}" for i in range(1, 8))
REQUIRED_CURTAIN_R_NODES = tuple(f"Cabin_Curtain_R{i}" for i in range(1, 8))


def is_pot(n: int) -> bool:
    return n >= 1 and (n & (n - 1)) == 0


def approx_eq(val, expected: float, tol: float = 1e-3) -> bool:
    if not isinstance(val, (int, float)):
        return False
    return abs(float(val) - expected) <= tol


def parse_png_info(raw: bytes, decode_rgba: bool = False):
    """Parse PNG header and optionally decode RGBA8 pixels using stdlib zlib."""
    if len(raw) < 33 or raw[:8] != b"\x89PNG\r\n\x1a\n":
        return None, "invalid PNG signature"

    pos = 8
    width = height = bit_depth = color_type = interlace = None
    idat_parts = []
    seen_iend = False

    while pos + 8 <= len(raw):
        chunk_len, chunk_type = struct.unpack_from(">I4s", raw, pos)
        pos += 8
        if pos + chunk_len + 4 > len(raw):
            return None, f"truncated PNG chunk {chunk_type!r}"
        chunk_data = raw[pos : pos + chunk_len]
        pos += chunk_len + 4  # skip CRC

        if chunk_type == b"IHDR":
            if chunk_len != 13:
                return None, f"invalid IHDR length {chunk_len}"
            width, height, bit_depth, color_type, comp, filt, interlace = struct.unpack(
                ">IIBBBBB", chunk_data
            )
            if comp != 0 or filt != 0:
                return None, f"unsupported PNG compression/filter ({comp}, {filt})"
        elif chunk_type == b"IDAT":
            idat_parts.append(chunk_data)
        elif chunk_type == b"IEND":
            seen_iend = True
            break

    if width is None or height is None:
        return None, "missing IHDR chunk"
    if not idat_parts:
        return None, "missing IDAT chunk"
    if not seen_iend:
        return None, "missing IEND chunk"

    info = {
        "width": width,
        "height": height,
        "bit_depth": bit_depth,
        "color_type": color_type,
        "interlace": interlace,
    }

    if decode_rgba:
        if bit_depth != 8 or color_type != 6 or interlace != 0:
            return info, (
                f"expected non-interlaced RGBA8 (bit_depth=8, color_type=6, interlace=0), "
                f"got ({bit_depth}, {color_type}, {interlace})"
            )
        try:
            decompressed = zlib.decompress(b"".join(idat_parts))
        except zlib.error as exc:
            return info, f"zlib decompress failed: {exc}"

        bpp = 4
        stride = width * bpp
        expected_len = height * (1 + stride)
        if len(decompressed) != expected_len:
            return info, f"decompressed size {len(decompressed)} != {expected_len}"

        prev_row = bytearray(stride)
        pixels = bytearray(height * stride)
        in_pos = 0
        out_pos = 0

        for _ in range(height):
            ftype = decompressed[in_pos]
            in_pos += 1
            cur = bytearray(decompressed[in_pos : in_pos + stride])
            in_pos += stride

            if ftype == 0:
                pass
            elif ftype == 1:
                for i in range(bpp, stride):
                    cur[i] = (cur[i] + cur[i - bpp]) & 0xFF
            elif ftype == 2:
                for i in range(stride):
                    cur[i] = (cur[i] + prev_row[i]) & 0xFF
            elif ftype == 3:
                for i in range(stride):
                    left = cur[i - bpp] if i >= bpp else 0
                    up = prev_row[i]
                    cur[i] = (cur[i] + ((left + up) >> 1)) & 0xFF
            elif ftype == 4:
                for i in range(stride):
                    a = cur[i - bpp] if i >= bpp else 0
                    b = prev_row[i]
                    c = prev_row[i - bpp] if i >= bpp else 0
                    p = a + b - c
                    pa = abs(p - a)
                    pb = abs(p - b)
                    pc = abs(p - c)
                    if pa <= pb and pa <= pc:
                        pr = a
                    elif pb <= pc:
                        pr = b
                    else:
                        pr = c
                    cur[i] = (cur[i] + pr) & 0xFF
            else:
                return info, f"unknown PNG filter type {ftype}"

            pixels[out_pos : out_pos + stride] = cur
            out_pos += stride
            prev_row = cur

        info["rgba_bytes"] = bytes(pixels)

    return info, None


def parse_image_dims(raw: bytes):
    """Return (width, height, format_name) for embedded PNG or JPEG bytes."""
    if len(raw) >= 24 and raw[:8] == b"\x89PNG\r\n\x1a\n" and raw[12:16] == b"IHDR":
        w, h = struct.unpack_from(">II", raw, 16)
        return w, h, "PNG"

    if len(raw) >= 4 and raw[:2] == b"\xff\xd8":
        pos = 2
        while pos < len(raw):
            if raw[pos] != 0xFF:
                pos += 1
                continue
            while pos < len(raw) and raw[pos] == 0xFF:
                pos += 1
            if pos >= len(raw):
                break
            marker = raw[pos]
            pos += 1
            if marker in (0xD8, 0xD9, 0x01) or (0xD0 <= marker <= 0xD7):
                continue
            if pos + 2 > len(raw):
                break
            seg_len = struct.unpack_from(">H", raw, pos)[0]
            if seg_len < 2 or pos + seg_len > len(raw):
                break
            if marker in JPEG_SOF_MARKERS:
                if pos + 7 <= len(raw):
                    _, h, w = struct.unpack_from(">BHH", raw, pos + 2)
                    return w, h, "JPEG"
                break
            pos += seg_len

    return None, None, None


def load_glb(path: str):
    with open(path, "rb") as f:
        data = f.read()

    if len(data) < 20:
        raise ValueError("GLB file shorter than 20-byte header")

    magic, version, total_len = struct.unpack_from("<4sII", data, 0)
    if magic != b"glTF":
        raise ValueError(f"invalid GLB magic {magic!r}, expected b'glTF'")
    if version != 2:
        raise ValueError(f"unsupported glTF version {version}, expected 2")
    if total_len != len(data):
        raise ValueError(f"GLB header length {total_len} != file size {len(data)}")

    c0_len, c0_type = struct.unpack_from("<II", data, 12)
    if c0_type != 0x4E4F534A:
        raise ValueError(f"first chunk type 0x{c0_type:08X} != JSON (0x4E4F534A)")
    json_end = 20 + c0_len
    if json_end > len(data):
        raise ValueError("JSON chunk extends past EOF")
    gltf = json.loads(data[20:json_end].decode("utf-8"))

    bin_data = b""
    if json_end < len(data):
        if json_end + 8 > len(data):
            raise ValueError("truncated BIN chunk header")
        c1_len, c1_type = struct.unpack_from("<II", data, json_end)
        if c1_type != 0x004E4942:
            raise ValueError(f"second chunk type 0x{c1_type:08X} != BIN (0x004E4942)")
        bin_start = json_end + 8
        bin_end = bin_start + c1_len
        if bin_end > len(data):
            raise ValueError("BIN chunk extends past EOF")
        bin_data = data[bin_start:bin_end]

    return gltf, bin_data, len(data)


def count_mesh_tris(gltf: dict, mesh_idx: int) -> int:
    mesh = gltf["meshes"][mesh_idx]
    accessors = gltf.get("accessors", [])
    tris = 0
    for prim in mesh.get("primitives", []):
        mode = prim.get("mode", 4)
        if "indices" in prim:
            cnt = accessors[prim["indices"]]["count"]
        else:
            cnt = accessors[prim["attributes"]["POSITION"]]["count"]
        if mode == 4:
            tris += cnt // 3
        elif mode in (5, 6):
            tris += max(0, cnt - 2)
    return tris


def main() -> int:
    errors = []
    checks_passed = 0

    def check(cond: bool, ok_msg: str, fail_msg: str) -> None:
        nonlocal checks_passed
        if cond:
            checks_passed += 1
            print(f"[PASS] {ok_msg}")
        else:
            errors.append(fail_msg)
            print(f"[FAIL] {fail_msg}")

    print("=" * 88)
    print("BUS SIMULATOR VIET NAM - OFFICIAL BUS ASSET VERIFICATION (vn_bluesky_45)")
    print("=" * 88)

    # 1. Staging .gdignore guard
    gdignore_abs = os.path.join(REPO_ROOT, *STAGING_GDIGNORE_REL.split("/"))
    check(
        os.path.isfile(gdignore_abs),
        f"Staging ignore exists: {STAGING_GDIGNORE_REL}",
        f"Missing staging ignore file: {STAGING_GDIGNORE_REL}",
    )

    # 1b. ADR-0007 Asset Staging Hygiene: zero non-.gdignore files in assets/models/buses/staging/
    staging_dir_abs = os.path.join(REPO_ROOT, *STAGING_DIR_REL.split("/"))
    staging_stray_files = []
    staging_stray_bytes = 0
    if os.path.isdir(staging_dir_abs):
        for root_dir, _dirs, fnames in os.walk(staging_dir_abs):
            for fname in fnames:
                full_p = os.path.join(root_dir, fname)
                rel_p = os.path.relpath(full_p, staging_dir_abs).replace("\\", "/")
                if rel_p == ".gdignore":
                    continue
                staging_stray_files.append(rel_p)
                staging_stray_bytes += os.path.getsize(full_p)
    check(
        len(staging_stray_files) == 0,
        f"Staging hygiene OK (ADR-0007): 0 non-.gdignore files in {STAGING_DIR_REL}/ (0 B)",
        f"Staging hygiene violation (ADR-0007): {len(staging_stray_files)} non-.gdignore file(s) "
        f"({staging_stray_bytes:,} B) found in {STAGING_DIR_REL}/: {staging_stray_files[:10]}",
    )

    # 2. External 2048x2048 livery PNGs
    for rel in (LIVERY_DEFAULT_REL, LIVERY_TEMPLATE_REL):
        abs_p = os.path.join(REPO_ROOT, *rel.split("/"))
        if not os.path.isfile(abs_p):
            check(False, "", f"Missing livery PNG: {rel}")
            continue
        raw = open(abs_p, "rb").read()
        info, err = parse_png_info(raw, decode_rgba=False)
        if err is not None:
            check(False, "", f"Invalid PNG {rel}: {err}")
        else:
            ok_dims = info["width"] == 2048 and info["height"] == 2048
            check(
                ok_dims,
                f"Livery PNG valid: {rel} ({info['width']}x{info['height']}, "
                f"bit_depth={info['bit_depth']}, color_type={info['color_type']}, {len(raw):,} B)",
                f"Livery PNG {rel} dimensions {info['width']}x{info['height']} != 2048x2048",
            )

    # 3. Under-bus 512x512 RGBA8 contact AO PNG
    ao_abs = os.path.join(REPO_ROOT, *CONTACT_AO_REL.split("/"))
    if not os.path.isfile(ao_abs):
        check(False, "", f"Missing contact AO PNG: {CONTACT_AO_REL}")
    else:
        ao_raw = open(ao_abs, "rb").read()
        ao_info, ao_err = parse_png_info(ao_raw, decode_rgba=True)
        if ao_err is not None:
            check(False, "", f"Invalid contact AO PNG {CONTACT_AO_REL}: {ao_err}")
        else:
            w = ao_info["width"]
            h = ao_info["height"]
            px = ao_info["rgba_bytes"]
            rgb_max = 0
            a_max = 0
            border_max = 0
            margin = 16
            for y in range(h):
                row_off = y * w * 4
                is_y_border = y < margin or y >= h - margin
                for x in range(w):
                    i = row_off + x * 4
                    r, g, b, a = px[i], px[i + 1], px[i + 2], px[i + 3]
                    if r > rgb_max:
                        rgb_max = r
                    if g > rgb_max:
                        rgb_max = g
                    if b > rgb_max:
                        rgb_max = b
                    if a > a_max:
                        a_max = a
                    if (is_y_border or x < margin or x >= w - margin) and a > border_max:
                        border_max = a
            peak_a = a_max / 255.0
            ao_ok = (
                w == 512
                and h == 512
                and rgb_max == 0
                and border_max == 0
                and 0.65 <= peak_a <= 0.85
            )
            check(
                ao_ok,
                f"Contact AO PNG valid: {CONTACT_AO_REL} ({w}x{h} RGBA8, {len(ao_raw):,} B, "
                f"rgb_max={rgb_max}, border16_max={border_max}, peak_alpha={peak_a:.3f})",
                f"Contact AO PNG {CONTACT_AO_REL} failed checks: size={w}x{h}, "
                f"rgb_max={rgb_max}, border16_max={border_max}, peak_alpha={peak_a:.3f}",
            )

    # 4. GLB binary validation
    glb_abs = os.path.join(REPO_ROOT, *GLB_REL.split("/"))
    if not os.path.isfile(glb_abs):
        check(False, "", f"Missing GLB: {GLB_REL}")
        print(f"\n[FAIL] Verification aborted ({len(errors)} error(s)).")
        return 1

    try:
        gltf, bin_data, glb_size = load_glb(glb_abs)
    except Exception as exc:
        check(False, "", f"Invalid GLB {GLB_REL}: {exc}")
        print(f"\n[FAIL] Verification aborted ({len(errors)} error(s)).")
        return 1

    glb_mb = glb_size / (1024.0 * 1024.0)
    max_glb_mb = MAX_GLB_BYTES / (1024.0 * 1024.0)
    check(
        glb_size < MAX_GLB_BYTES,
        f"GLB binary valid & under budget: {GLB_REL} ({glb_size:,} B = {glb_mb:.2f} MB < {max_glb_mb:.2f} MB)",
        f"GLB size {glb_mb:.2f} MB >= {max_glb_mb:.2f} MB budget",
    )

    meshes = gltf.get("meshes", [])
    nodes = gltf.get("nodes", [])
    materials = gltf.get("materials", [])
    images = gltf.get("images", [])
    textures = gltf.get("textures", [])
    buffer_views = gltf.get("bufferViews", [])

    # 5. Triangle budget (both unique and full scene instanced)
    unique_tris = sum(count_mesh_tris(gltf, i) for i in range(len(meshes)))
    scene_idx = gltf.get("scene", 0)
    scene_roots = gltf.get("scenes", [{}])[scene_idx].get("nodes", [])
    visited_nodes = []

    def walk_scene(n_idx: int) -> None:
        visited_nodes.append(n_idx)
        for child_idx in nodes[n_idx].get("children", []):
            walk_scene(child_idx)

    for root_idx in scene_roots:
        walk_scene(root_idx)

    total_scene_tris = sum(
        count_mesh_tris(gltf, nodes[idx]["mesh"])
        for idx in visited_nodes
        if "mesh" in nodes[idx]
    )
    check(
        total_scene_tris <= MAX_TOTAL_TRIS and unique_tris <= MAX_TOTAL_TRIS,
        f"Triangle budget OK: scene_tris={total_scene_tris:,} (unique_mesh_tris={unique_tris:,}) <= {MAX_TOTAL_TRIS:,}",
        f"Triangle budget exceeded: scene_tris={total_scene_tris:,}, unique={unique_tris:,} > {MAX_TOTAL_TRIS:,}",
    )

    # 6. Materials: 16 total, 16/16 doubleSided == False (CULL_BACK)
    check(
        len(materials) == EXPECTED_MATERIAL_COUNT,
        f"Material count OK: {len(materials)} == {EXPECTED_MATERIAL_COUNT}",
        f"Material count {len(materials)} != {EXPECTED_MATERIAL_COUNT}",
    )

    double_sided_mats = [
        m.get("name", f"mat_{i}")
        for i, m in enumerate(materials)
        if bool(m.get("doubleSided", False))
    ]
    check(
        len(double_sided_mats) == 0,
        f"Backface culling OK: CULL_BACK ({len(materials)}/{len(materials)} doubleSided == False)",
        f"Materials with doubleSided == True: {double_sided_mats}",
    )

    # 7. livery_body PBR + Clearcoat contract
    mat_by_name = {m.get("name", ""): m for m in materials}
    livery_mat = mat_by_name.get("livery_body")
    if livery_mat is None:
        check(False, "", "Missing required material: livery_body")
    else:
        pbr = livery_mat.get("pbrMetallicRoughness", {})
        has_base = isinstance(pbr.get("baseColorTexture"), dict) and "index" in pbr["baseColorTexture"]
        has_norm = isinstance(livery_mat.get("normalTexture"), dict) and "index" in livery_mat["normalTexture"]
        has_occ = isinstance(livery_mat.get("occlusionTexture"), dict) and "index" in livery_mat["occlusionTexture"]
        cc = livery_mat.get("extensions", {}).get("KHR_materials_clearcoat")
        has_cc = isinstance(cc, dict) and float(cc.get("clearcoatFactor", 0.0)) > 0.0
        check(
            has_base and has_norm and has_occ and has_cc,
            f"Material livery_body contract OK: baseColorTexture, normalTexture, occlusionTexture, "
            f"KHR_materials_clearcoat (factor={cc.get('clearcoatFactor'):.2f})",
            f"Material livery_body incomplete: baseColor={has_base}, normal={has_norm}, "
            f"occlusion={has_occ}, clearcoat={has_cc}",
        )

    # 7b. Cockpit v2 Realism PBR materials (mat_cpv2_*)
    cpv2_errs = []
    for cname in REQUIRED_CPV2_OPAQUE_MATS:
        cm = mat_by_name.get(cname)
        if cm is None:
            cpv2_errs.append(f"{cname}:missing")
            continue
        cpbr = cm.get("pbrMetallicRoughness", {})
        if not (isinstance(cpbr.get("baseColorTexture"), dict) and "index" in cpbr["baseColorTexture"]):
            cpv2_errs.append(f"{cname}:no_baseColor")
        if not (isinstance(cpbr.get("metallicRoughnessTexture"), dict) and "index" in cpbr["metallicRoughnessTexture"]):
            cpv2_errs.append(f"{cname}:no_ORM")
        if not (isinstance(cm.get("normalTexture"), dict) and "index" in cm["normalTexture"]):
            cpv2_errs.append(f"{cname}:no_normal")
        if cname == "mat_cpv2_cockpit" and not (
            isinstance(cm.get("occlusionTexture"), dict) and "index" in cm["occlusionTexture"]
        ):
            cpv2_errs.append(f"{cname}:no_AO")
    cglass = mat_by_name.get(REQUIRED_CPV2_GLASS_MAT)
    if cglass is None:
        cpv2_errs.append(f"{REQUIRED_CPV2_GLASS_MAT}:missing")
    elif cglass.get("alphaMode") != "BLEND":
        cpv2_errs.append(f"{REQUIRED_CPV2_GLASS_MAT}:alphaMode={cglass.get('alphaMode')}")
    check(
        len(cpv2_errs) == 0,
        f"Cockpit v2 PBR materials OK (4/4 mat_cpv2_* with albedo/normal/ORM/AO & glass BLEND)",
        f"Cockpit v2 PBR materials check failed: {cpv2_errs}",
    )

    # 8. Embedded textures: 17 images / 18 textures, 17/17 square power-of-two
    check(
        len(images) == EXPECTED_IMAGE_COUNT and len(textures) == EXPECTED_TEXTURE_COUNT,
        f"Embedded texture count OK: {len(images)} images / {len(textures)} textures "
        f"(expected {EXPECTED_IMAGE_COUNT}/{EXPECTED_TEXTURE_COUNT})",
        f"Embedded texture count mismatch: images={len(images)}, textures={len(textures)}, "
        f"expected={EXPECTED_IMAGE_COUNT}/{EXPECTED_TEXTURE_COUNT}",
    )

    non_pot_images = []
    img_summaries = []
    for i, img in enumerate(images):
        iname = img.get("name", f"image_{i}")
        if "bufferView" not in img:
            non_pot_images.append(f"{iname}(not embedded)")
            continue
        bv = buffer_views[img["bufferView"]]
        off = bv.get("byteOffset", 0)
        blen = bv["byteLength"]
        raw = bin_data[off : off + blen]
        w, h, fmt = parse_image_dims(raw)
        if w is None or h is None or w != h or not is_pot(w):
            non_pot_images.append(f"{iname}({w}x{h} {fmt})")
        else:
            img_summaries.append(f"{iname}:{w}x{h}")

    check(
        len(non_pot_images) == 0 and len(images) == EXPECTED_IMAGE_COUNT,
        f"Embedded textures square PoT OK ({len(images)}/{EXPECTED_IMAGE_COUNT}): "
        + ", ".join(img_summaries),
        f"Non-square or non-PoT embedded images: {non_pot_images}",
    )

    # 9. Primitive vertex attributes: 100% TANGENT, 0 COLOR_0
    total_prims = 0
    missing_tangent = []
    has_color0 = []
    for m_idx, mesh in enumerate(meshes):
        mname = mesh.get("name", f"mesh_{m_idx}")
        for p_idx, prim in enumerate(mesh.get("primitives", [])):
            total_prims += 1
            attrs = prim.get("attributes", {})
            if "TANGENT" not in attrs:
                missing_tangent.append(f"{mname}[{p_idx}]")
            if "COLOR_0" in attrs:
                has_color0.append(f"{mname}[{p_idx}]")

    check(
        total_prims > 0 and len(missing_tangent) == 0,
        f"Primitive TANGENT parity OK: {total_prims}/{total_prims} (100%)",
        f"Primitives missing TANGENT ({len(missing_tangent)}/{total_prims}): {missing_tangent[:10]}",
    )
    check(
        len(has_color0) == 0,
        f"Primitive COLOR_0 clean OK: 0/{total_prims} primitives have COLOR_0",
        f"Primitives with forbidden COLOR_0 ({len(has_color0)}/{total_prims}): {has_color0[:10]}",
    )

    # 10. Named nodes & extras validation
    node_by_name = {}
    dup_nodes = []
    for n in nodes:
        nname = n.get("name", "")
        if nname in node_by_name:
            dup_nodes.append(nname)
        node_by_name[nname] = n

    check(
        len(dup_nodes) == 0,
        f"Node names unique OK: {len(nodes)} nodes",
        f"Duplicate node names found: {dup_nodes}",
    )

    missing_core = [name for name in REQUIRED_CORE_NODES if name not in node_by_name]
    check(
        len(missing_core) == 0,
        f"Core named nodes present OK ({len(REQUIRED_CORE_NODES)}/{len(REQUIRED_CORE_NODES)})",
        f"Missing core nodes: {missing_core}",
    )

    # Door_Front extras
    door_front = node_by_name.get("Door_Front")
    df_angle = door_front.get("extras", {}).get("open_angle_deg") if door_front else None
    check(
        approx_eq(df_angle, -118.0),
        f"Door_Front metadata OK: open_angle_deg={df_angle}",
        f"Door_Front open_angle_deg expected -118.0, got {df_angle!r}",
    )

    # LuggageDoor_L1..L3 & R1..R3
    luggage_errs = []
    for lname in REQUIRED_LUGGAGE_DOORS:
        lnode = node_by_name.get(lname)
        if lnode is None:
            luggage_errs.append(f"{lname}:missing")
            continue
        ang = lnode.get("extras", {}).get("open_angle_deg")
        if not approx_eq(ang, 62.0):
            luggage_errs.append(f"{lname}:open_angle_deg={ang!r}")
    check(
        len(luggage_errs) == 0,
        f"Luggage doors OK (6/6 L1..L3 & R1..R3 with open_angle_deg == 62.0)",
        f"Luggage door validation failed: {luggage_errs}",
    )

    # Anchor_CockpitEye extras
    eye = node_by_name.get("Anchor_CockpitEye")
    eye_ex = eye.get("extras", {}) if eye else {}
    eye_ok = (
        approx_eq(eye_ex.get("fov_deg"), 52.0)
        and approx_eq(eye_ex.get("pitch_deg"), -14.0)
        and approx_eq(eye_ex.get("yaw_deg"), -2.0)
    )
    check(
        eye_ok,
        f"Anchor_CockpitEye metadata OK: fov_deg={eye_ex.get('fov_deg')}, "
        f"pitch_deg={eye_ex.get('pitch_deg')}, yaw_deg={eye_ex.get('yaw_deg')}",
        f"Anchor_CockpitEye metadata mismatch: {eye_ex!r} "
        f"(expected fov_deg=52.0, pitch_deg=-14.0, yaw_deg=-2.0)",
    )

    # 8 Btn_*
    btn_nodes = sorted(n for n in node_by_name if n.startswith("Btn_"))
    missing_btns = [b for b in REQUIRED_BUTTON_NODES if b not in node_by_name]
    check(
        len(btn_nodes) == 8 and len(missing_btns) == 0,
        f"Cockpit buttons OK (8/8 Btn_*): {', '.join(btn_nodes)}",
        f"Cockpit buttons mismatch: count={len(btn_nodes)}, missing={missing_btns}",
    )

    # 11 Light_*
    light_nodes = sorted(n for n in node_by_name if n.startswith("Light_"))
    missing_lights = [l for l in REQUIRED_LIGHT_NODES if l not in node_by_name]
    check(
        len(light_nodes) == 11 and len(missing_lights) == 0,
        f"Exterior lights OK (11/11 Light_*): {', '.join(light_nodes)}",
        f"Exterior lights mismatch: count={len(light_nodes)}, missing={missing_lights}",
    )

    # MirrorSurface_L/R using mat_mirror_glass
    mirror_errs = []
    for mname in ("MirrorSurface_L", "MirrorSurface_R"):
        mnode = node_by_name.get(mname)
        if mnode is None or "mesh" not in mnode:
            mirror_errs.append(f"{mname}:missing_mesh")
            continue
        mesh_obj = meshes[mnode["mesh"]]
        mat_names = [
            materials[p["material"]].get("name", "")
            for p in mesh_obj.get("primitives", [])
            if "material" in p
        ]
        if "mat_mirror_glass" not in mat_names:
            mirror_errs.append(f"{mname}:mats={mat_names}")
    check(
        len(mirror_errs) == 0,
        "Mirror surfaces OK: MirrorSurface_L and MirrorSurface_R bound to mat_mirror_glass",
        f"Mirror surface binding failed: {mirror_errs}",
    )

    # 10 Socket_*
    socket_nodes = sorted(n for n in node_by_name if n.startswith("Socket_"))
    missing_sockets = [s for s in REQUIRED_SOCKET_NODES if s not in node_by_name]
    check(
        len(socket_nodes) == 10 and len(missing_sockets) == 0,
        f"Accessory sockets OK (10/10 Socket_*): {', '.join(socket_nodes)}",
        f"Accessory sockets mismatch: count={len(socket_nodes)}, missing={missing_sockets}",
    )

    # 40 Seat_L*/R* instanced from Proto_Seat_Bluesky
    seat_pattern = re.compile(r"^Seat_[LR]\d\d_[AW]$")
    seat_nodes = sorted(n for n in node_by_name if seat_pattern.match(n))
    missing_seats = [s for s in REQUIRED_SEAT_NODES if s not in node_by_name]
    bad_seat_proto = []
    seat_mesh_indices = set()
    for sname in seat_nodes:
        snode = node_by_name[sname]
        if "mesh" not in snode:
            bad_seat_proto.append(f"{sname}:no_mesh")
            continue
        midx = snode["mesh"]
        seat_mesh_indices.add(midx)
        mname = meshes[midx].get("name", "")
        if mname != "Proto_Seat_Bluesky":
            bad_seat_proto.append(f"{sname}:{mname}")
    check(
        len(seat_nodes) == 40
        and len(missing_seats) == 0
        and len(bad_seat_proto) == 0
        and len(seat_mesh_indices) == 1,
        "Passenger seats instancing OK: 40/40 Seat_L*/R* share single mesh Proto_Seat_Bluesky",
        f"Passenger seats check failed: count={len(seat_nodes)}, missing={len(missing_seats)}, "
        f"bad_proto={bad_seat_proto[:6]}, unique_meshes={len(seat_mesh_indices)}",
    )

    # 14 Cabin_Curtain_* instanced from Proto_Curtain_L / Proto_Curtain_R
    curtain_nodes = sorted(n for n in node_by_name if n.startswith("Cabin_Curtain_"))
    bad_curtains = []
    curtain_l_meshes = set()
    curtain_r_meshes = set()
    for cname in REQUIRED_CURTAIN_L_NODES:
        cnode = node_by_name.get(cname)
        if cnode is None or "mesh" not in cnode:
            bad_curtains.append(f"{cname}:missing")
            continue
        midx = cnode["mesh"]
        curtain_l_meshes.add(midx)
        if meshes[midx].get("name") != "Proto_Curtain_L":
            bad_curtains.append(f"{cname}:{meshes[midx].get('name')}")
    for cname in REQUIRED_CURTAIN_R_NODES:
        cnode = node_by_name.get(cname)
        if cnode is None or "mesh" not in cnode:
            bad_curtains.append(f"{cname}:missing")
            continue
        midx = cnode["mesh"]
        curtain_r_meshes.add(midx)
        if meshes[midx].get("name") != "Proto_Curtain_R":
            bad_curtains.append(f"{cname}:{meshes[midx].get('name')}")
    check(
        len(curtain_nodes) == 14
        and len(bad_curtains) == 0
        and len(curtain_l_meshes) == 1
        and len(curtain_r_meshes) == 1,
        "Cabin curtains instancing OK: 7/7 L -> Proto_Curtain_L, 7/7 R -> Proto_Curtain_R (14/14)",
        f"Cabin curtains check failed: count={len(curtain_nodes)}, errors={bad_curtains[:6]}",
    )

    # Seat_RearBench_5 mesh present
    rear_bench = node_by_name.get("Seat_RearBench_5")
    check(
        rear_bench is not None and "mesh" in rear_bench,
        "Rear 5-seat bench OK: Seat_RearBench_5 mesh present",
        "Seat_RearBench_5 missing or has no mesh",
    )

    print("-" * 88)
    if errors:
        print(f"[FAIL] vn_bluesky_45 asset verification FAILED ({len(errors)} error(s), {checks_passed} passed):")
        for err in errors:
            print(f"  - {err}")
        return 1

    print(f"[PASS] All {checks_passed}/{checks_passed} vn_bluesky_45 asset verification checks PASSED (0 errors).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
