#!/usr/bin/env python3
"""Data-driven clearance, dimensional envelope & custom GLB contract checks."""

from .glb_reader import read_accessor_vec2, read_accessor_vec3


def _point_in_zone(p: tuple, zone: dict) -> bool:
    x, _y, z = p
    if "abs_x_le" in zone and not (abs(x) <= float(zone["abs_x_le"])):
        return False
    if "abs_x_lt" in zone and not (abs(x) < float(zone["abs_x_lt"])):
        return False
    if "abs_x_ge" in zone and not (abs(x) >= float(zone["abs_x_ge"])):
        return False
    if "abs_x_range" in zone:
        lo, hi = zone["abs_x_range"]
        if not (float(lo) <= abs(x) <= float(hi)):
            return False
    if "x_lt" in zone and not (x < float(zone["x_lt"])):
        return False
    if "x_range" in zone:
        lo, hi = zone["x_range"]
        if not (float(lo) <= x <= float(hi)):
            return False
    if "abs_z_le" in zone and not (abs(z) <= float(zone["abs_z_le"])):
        return False
    if "z_gt" in zone and not (z > float(zone["z_gt"])):
        return False
    if "z_range" in zone:
        lo, hi = zone["z_range"]
        if not (float(lo) <= z <= float(hi)):
            return False
    return True


def _check_dims(dims: dict, aabb: tuple, errors: list) -> None:
    ax, ay, az = aabb
    span_w = ax[1] - ax[0]
    span_l = az[1] - az[0]
    tag = str(dims.get("tag", "CLEAR"))
    label = str(dims.get("label", "Asset"))

    if "span_l_target" in dims:
        target_l = float(dims["span_l_target"])
        tol_l = float(dims.get("span_l_tol", 0.20))
        if abs(span_l - target_l) > tol_l:
            errors.append(f"[{tag}] {label} length {span_l:.2f}m != {target_l:.2f}m")
    if "span_w_target" in dims:
        target_w = float(dims["span_w_target"])
        tol_w = float(dims.get("span_w_tol", 0.30))
        if abs(span_w - target_w) > tol_w:
            errors.append(f"[{tag}] {label} width {span_w:.2f}m != {target_w:.2f}m")
    if "span_w_min" in dims:
        min_w = float(dims["span_w_min"])
        if span_w < min_w:
            errors.append(f"[{tag}] {label} width {span_w:.2f}m < {min_w:.2f}m")
    if "x_min_floor" in dims or "x_max_ceil" in dims:
        x_lo = float(dims.get("x_min_floor", -1e9))
        x_hi = float(dims.get("x_max_ceil", 1e9))
        if ax[0] < x_lo or ax[1] > x_hi:
            errors.append(f"[{tag}] {label} X={ax} outside [{x_lo:.2f}..{x_hi:.2f}m]")
    if "x_min_cap" in dims:
        x_cap = float(dims["x_min_cap"])
        x_tag = str(dims.get("x_min_cap_tag", tag))
        if ax[0] > x_cap:
            errors.append(f"[{x_tag}] {label} -X reach {ax[0]:.2f}m > {x_cap:.2f}m")
    if "y_max_cap" in dims:
        y_cap = float(dims["y_max_cap"])
        y_tag = str(dims.get("y_max_cap_tag", tag))
        if ay[1] > y_cap:
            errors.append(f"[{y_tag}] {label} maxY={ay[1]:.2f}m > {y_cap:.2f}m cap!")
    if "y_max_min" in dims:
        y_min = float(dims["y_max_min"])
        if ay[1] < y_min:
            errors.append(f"[{tag}] {label} maxY={ay[1]:.2f}m < {y_min:.2f}m")


def _check_blocker_y(y: float, y_min, y_max) -> bool:
    if y_min is not None and not (y > float(y_min)):
        return False
    if y_max is not None and not (y < float(y_max)):
        return False
    return True


def _verify_traffic_light_live(gltf: dict, bin_data: bytes, aabb: tuple, pts: list, mats: list, errors: list) -> str:
    ax, _ay, _az = aabb
    arm_ys = [p[1] for p in pts if p[0] < -1.15]
    min_clear = min(arm_ys) if arm_ys else 0.0
    if min_clear < 5.50:
        errors.append(f"[TRAFFIC_LIGHT] Cantilever overhang clearance {min_clear:.2f}m < 5.50m")
    if ax[0] > -5.15:
        errors.append(f"[TRAFFIC_LIGHT] Cantilever arm -X reach {ax[0]:.2f}m > -5.15m (expect ~-5.2m)")
    mat_names = [m.get("name", "") for m in mats]
    if mat_names != ["mat_signs_props", "mat_traffic_countdown_live"]:
        errors.append(
            f"[TRAFFIC_LIGHT] Expected mats ['mat_signs_props', 'mat_traffic_countdown_live'], got {mat_names}"
        )
    live_pos_uv = []
    for mesh in gltf.get("meshes", []):
        for prim in mesh.get("primitives", []):
            if prim.get("material") == 1:
                p_arr = read_accessor_vec3(gltf, bin_data, prim["attributes"]["POSITION"])
                uv_arr = read_accessor_vec2(gltf, bin_data, prim["attributes"]["TEXCOORD_0"])
                live_pos_uv.extend(zip(p_arr, uv_arr))
    if not live_pos_uv:
        errors.append("[TRAFFIC_LIGHT] No geometry bound to mat_traffic_countdown_live!")
    else:
        has_pos_z = any(p[2] > 0.05 for p, _ in live_pos_uv)
        has_neg_z = any(p[2] < -0.05 for p, _ in live_pos_uv)
        if not (has_pos_z and has_neg_z):
            errors.append(f"[TRAFFIC_LIGHT] Live display missing dual faces (+Z={has_pos_z}, -Z={has_neg_z})")
        ov_lens = [(p, uv) for p, uv in live_pos_uv if p[0] < -3.0 and uv[0] <= 0.42]
        ov_cnt = [(p, uv) for p, uv in live_pos_uv if p[0] < -2.5 and uv[0] >= 0.44]
        if not ov_lens or not ov_cnt:
            errors.append("[TRAFFIC_LIGHT] Missing overhead 3-lens or 2-digit countdown UV islands!")
        else:
            y_hi = max(p[1] for p, _ in ov_lens)
            y_lo = min(p[1] for p, _ in ov_lens)
            v_top = [uv[1] for p, uv in ov_lens if abs(p[1] - y_hi) < 0.02]
            v_bot = [uv[1] for p, uv in ov_lens if abs(p[1] - y_lo) < 0.02]
            if not v_top or max(v_top) > 0.06:
                errors.append(f"[TRAFFIC_LIGHT] 3-lens top glTF V={v_top} (must be <=0.06 for Red TOP)")
            if not v_bot or min(v_bot) < 0.94:
                errors.append(f"[TRAFFIC_LIGHT] 3-lens bot glTF V={v_bot} (must be >=0.94 for Green BOTTOM)")
    return f" | reach_X={ax[0]:.2f}m clear={min_clear:.2f}m"


def _verify_marine_vessel_pbr(gltf: dict, rel: str, mats: list, caps: dict, errors: list) -> str:
    paint_min = float(caps["paint_rough_min"])
    paint_max = float(caps["paint_rough_max"])
    glass_max = float(caps["veh_glass_rough_max"])
    if gltf.get("images"):
        errors.append(
            f"[REV64_VEHICLE_QUALITY] {rel}: fishing boat must use dedicated marine PBR with 0 wall/building textures!"
        )
    paint_mats = [m for m in mats if "paint" in str(m.get("name", "")).lower()]
    if not paint_mats:
        errors.append(f"[REV64_VEHICLE_QUALITY] {rel}: missing dedicated semi-gloss marine paint material")
    for pm in paint_mats:
        rf = float((pm.get("pbrMetallicRoughness") or {}).get("roughnessFactor", 1.0))
        if not (paint_min - 1e-4 <= rf <= paint_max + 1e-4):
            errors.append(
                f"[REV64_VEHICLE_QUALITY] {rel}: marine paint '{pm.get('name')}' roughness={rf:.2f} "
                f"outside [{paint_min:.2f}..{paint_max:.2f}]"
            )
    glass_mats = [m for m in mats if "glass" in str(m.get("name", "")).lower()]
    for gm in glass_mats:
        grf = float((gm.get("pbrMetallicRoughness") or {}).get("roughnessFactor", 1.0))
        if grf > glass_max + 1e-4:
            errors.append(
                f"[REV64_VEHICLE_QUALITY] {rel}: marine glass '{gm.get('name')}' roughness={grf:.2f} > {glass_max:.2f}"
            )
    return f" | marine_pbr=OK paint_mats={len(paint_mats)}"


def verify_glb_clearance(
    gltf: dict,
    bin_data: bytes,
    rel: str,
    glb_spec: dict,
    aabb: tuple,
    pts: list,
    mats: list,
    caps: dict,
    errors: list,
) -> str:
    """Evaluate declarative `clearance` and named `custom_check` contracts for a World VN GLB."""
    note = ""
    custom = glb_spec.get("custom_check")
    if custom == "traffic_light_live":
        note += _verify_traffic_light_live(gltf, bin_data, aabb, pts, mats, errors)
    elif custom == "marine_vessel_pbr":
        note += _verify_marine_vessel_pbr(gltf, rel, mats, caps, errors)
    elif custom:
        errors.append(f"[SPEC] Unknown custom_check '{custom}' on {rel}")

    cl = glb_spec.get("clearance")
    if not isinstance(cl, dict):
        return note

    ax, ay, az = aabb
    span_w = ax[1] - ax[0]
    span_l = az[1] - az[0]
    if "dims" in cl:
        _check_dims(cl["dims"], aabb, errors)

    opening_clears = []
    for op in cl.get("openings", ()):
        tag = str(op.get("tag", "CLEAR"))
        label = str(op.get("label", rel))
        by_min = op.get("blocker_y_min")
        by_max = op.get("blocker_y_max")
        oy_min = op.get("over_y_min")
        min_req = op.get("min_clear_h")

        if "lane_x_centers" in op:
            half_w = float(op["lane_half_w"])
            min_lane_clear = 999.0
            for lc in op["lane_x_centers"]:
                lc_f = float(lc)
                blockers = [
                    p for p in pts
                    if abs(p[0] - lc_f) <= half_w and _check_blocker_y(p[1], by_min, by_max)
                ]
                over = [
                    p[1] for p in pts
                    if abs(p[0] - lc_f) <= half_w and (oy_min is None or p[1] > float(oy_min))
                ]
                lc_clear = min(over) if over else 0.0
                if blockers:
                    errors.append(
                        f"[{tag}] {label} lane X={lc_f:+.2f} (+/-{half_w:.2f}m) obstructed by {len(blockers)} verts!"
                    )
                if min_req is not None and lc_clear < float(min_req):
                    errors.append(
                        f"[{tag}] {label} lane X={lc_f:+.2f} overhead clearance {lc_clear:.2f}m < {float(min_req):.2f}m"
                    )
                min_lane_clear = min(min_lane_clear, lc_clear)
            opening_clears.append(min_lane_clear)
            continue

        bzone = op.get("blocker_zone")
        if bzone is not None:
            blockers = [
                p for p in pts
                if _point_in_zone(p, bzone) and _check_blocker_y(p[1], by_min, by_max)
            ]
            if blockers:
                errors.append(f"[{tag}] {label} obstructed by {len(blockers)} verts!")

        if min_req is not None:
            ozone = op.get("over_zone", bzone)
            over = [
                p[1] for p in pts
                if (ozone is None or _point_in_zone(p, ozone))
                and (oy_min is None or p[1] > float(oy_min))
            ]
            mc = min(over) if over else 0.0
            opening_clears.append(mc)
            if mc < float(min_req):
                errors.append(
                    f"[{tag}] {label} overhead clearance {mc:.2f}m < {float(min_req):.2f}m"
                )

    pier_w = 0.0
    cp = cl.get("center_pier")
    if isinstance(cp, dict):
        abs_x_lt = float(cp["abs_x_lt"])
        y_lt = float(cp["y_lt"])
        max_hw = float(cp["max_half_w"])
        pier_xs = [abs(p[0]) for p in pts if abs(p[0]) < abs_x_lt and p[1] < y_lt]
        half_w = max(pier_xs) if pier_xs else 0.0
        pier_w = half_w * 2.0
        if half_w > max_hw:
            errors.append(
                f"[CLEAR] {cp.get('label', rel)} central pier width {pier_w:.2f}m > {max_hw * 2.0:.2f}m cap!"
            )

    note_fmt = cl.get("note_fmt")
    if note_fmt:
        min_clear = min(opening_clears) if opening_clears else 0.0
        note += " | " + note_fmt.format(
            min_clear=min_clear,
            span_w=span_w,
            span_l=span_l,
            ax0=ax[0],
            ax1=ax[1],
            ay0=ay[0],
            ay1=ay[1],
            az0=az[0],
            az1=az[1],
            mats_len=len(mats),
            pier_w=pier_w,
            radius_x=0.5 * span_w,
        )
    return note
