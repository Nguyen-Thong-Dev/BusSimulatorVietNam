#!/usr/bin/env python3
"""ADR-0008 Rev 5.2..6.6 Real-World Vietnam Map Standard Audit:
zero retro boxes, Belt 2-3 depth, Rev 6.3 verticality & riverbanks, QCVN traffic lights,
world_vn texture/foliage imports, and Stage 3+ political/brand neutrality."""

import json
import math
import os
import re

from audit.common import (
    COMPRESS_MODE2_RE,
    REPO_ROOT,
    _extract_seg_num,
    is_archived_tool_rel,
)
from audit.map_lamps import _check_lamp_arm_orientation
from audit.map_spatial import (
    _check_rev67_zero_float_clip,
    _check_seamless_v2_geometry,
)
from audit.map_survey import _check_survey_evidence

# ADR-0008 Rev 6.2..6.5 Belt 2-3 Depth, Verticality & Riverbank Constants
REV62_BELT23_BLDG_PREFIXES = (
    "kit_vn_belt2_",
    "kit_vn_belt3_",
    "kit_toe3_belt2_",
    "kit_toe3_belt3_",
)
REV62_BELT23_BLDG_EXACT = frozenset({
    "kit_vn_corrugated_lot_fence",
    "kit_vn_aggregate_yard_fence",
    "kit_vn_midrise_cluster_6f",
    "kit_vn_skyline_cluster_15f",
    "kit_vn_kcn_vertical_silhouette",
})
REV62_BELT23_GROVE_EXACT = frozenset({
    "forest_vn_hill_grove",
    "forest_vn_bamboo_grove",
    "kit_vn_riverbank_treeline_grove",
})
REV62_BELT23_MIN_PER_KM = 35.0

REV63_VERTICALITY_ASSETS = frozenset({
    "kit_vn_midrise_cluster_6f",
    "kit_vn_skyline_cluster_15f",
    "kit_vn_kcn_vertical_silhouette",
    "kit_vn_highrise_tower",
    "kit_vn_highrise_bienhoa_grey",
    "kit_vn_belt3_urban_horizon_strip",
    "kit_vn_belt3_kcn_horizon_strip",
    "forest_vn_belt3_canopy_strip",
})
REV63_VERTICALITY_MIN_CLUSTERS = 4

REV63_RIVERBANK_VALID_STYLES = frozenset({
    "mossy_rip_rap",
    "concrete_seawall",
    "none",
})
REV63_RIVERBANK_FOLIAGE_ASSETS = frozenset({
    "foliage_vn_river_reeds_clump",
    "foliage_vn_water_hyacinth_patch",
})
REV63_RIVERBANK_MIN_FOLIAGE = 4

NEUTRALITY_RE = re.compile(
    r"\b("
    r"petrolimex|pvoil|saigon\s+petro|comeco|castrol|red\s*bull|gemadept|maersk|"
    r"thaco|hyundai|maxxis|viet[\-\s]tiep|j&t\s+express|hs\s+global|bcons|"
    r"ud\s+trucks|faw|shell\s+station|mobil\s+1|totalenergies|vinamilk|fpt\s+shop|"
    r"the\s+gioi\s+di\s+dong|bach\s+hoa\s+xanh|coca[\-\s]cola|pepsi|heineken|sabeco|"
    r"ubnd|uy\s+ban\s+nhan\s+dan|dang\s+cong\s+san|cong\s+an\s+phuong|don\s+cong\s+an|"
    r"ban\s+chi\s+huy\s+quan\s+su|doanh\s+trai\s+quan\s+doi|co\s+to\s+quoc|co\s+dang|"
    r"khau\s+hieu\s+chinh\s+tri|national\s+flag|communist\s+party|government\s+headquarters"
    r")\b",
    re.IGNORECASE,
)
STAGE3_PBR_COMP_RE = re.compile(
    r"^compile_(?:km0[3-9]|km[1-9]\d|seg0[2-9]|seg[1-9]\d|stage\d+).*\.py$",
    re.IGNORECASE,
)


def _check_rev62_belt23_depth(sd: dict, rel: str, errors: list) -> dict:
    """Enforce ADR-0008 Rev 6.2 Belt 2-3 sightline depth density (>=35/km) and micro-landuse breakup."""
    raw_len = sd.get("total_length_m")
    length_m = None
    if (
        isinstance(raw_len, (int, float))
        and not isinstance(raw_len, bool)
        and math.isfinite(float(raw_len))
        and float(raw_len) > 0.0
    ):
        length_m = float(raw_len)
    else:
        s0 = sd.get("s_start_m")
        s1 = sd.get("s_end_m")
        if (
            isinstance(s0, (int, float))
            and not isinstance(s0, bool)
            and isinstance(s1, (int, float))
            and not isinstance(s1, bool)
            and math.isfinite(float(s0))
            and math.isfinite(float(s1))
            and float(s1) > float(s0)
        ):
            length_m = float(s1) - float(s0)
    if length_m is None or length_m <= 0.0:
        errors.append(
            f"[REV62_BELT23] Sector {rel} missing positive total_length_m for Belt 2-3 depth audit."
        )
        return {}

    km = length_m / 1000.0
    bldg_depth = 0
    for list_key in ("buildings", "props"):
        items = sd.get(list_key)
        if not isinstance(items, list):
            continue
        for item in items:
            if not isinstance(item, dict):
                continue
            atype = str(item.get("asset_type") or item.get("asset") or "").strip().lower()
            if atype.startswith(REV62_BELT23_BLDG_PREFIXES) or atype in REV62_BELT23_BLDG_EXACT:
                bldg_depth += 1

    grove_depth = 0
    fol_items = sd.get("foliage")
    if isinstance(fol_items, list):
        for item in fol_items:
            if not isinstance(item, dict):
                continue
            atype = str(item.get("asset_type") or item.get("asset") or "").strip().lower()
            if (
                atype in REV62_BELT23_GROVE_EXACT
                or atype.startswith("forest_vn_")
                or atype.endswith("_grove")
            ):
                grove_depth += 1

    total_depth = bldg_depth + grove_depth
    min_depth = int(math.ceil(km * REV62_BELT23_MIN_PER_KM - 1e-9))
    per_km = total_depth / km
    if total_depth < min_depth:
        errors.append(
            f"[REV62_BELT23] Sector {rel} ({km:.2f} km) Belt 2-3 depth density too sparse: "
            f"{total_depth} clusters/groves ({bldg_depth} belt2/3 kits + {grove_depth} groves = "
            f"{per_km:.1f}/km < {REV62_BELT23_MIN_PER_KM:.1f}/km; need >= {min_depth})."
        )

    raw_lu = sd.get("landuse_zones")
    if raw_lu is not None and not isinstance(raw_lu, list):
        errors.append(f"[REV62_BELT23] Sector {rel} landuse_zones must be a JSON array.")
        lu_count = 0
    else:
        lu_count = len(raw_lu or [])
    min_lu = max(6, int(km * 5.0))
    if lu_count < min_lu:
        errors.append(
            f"[REV62_BELT23] Sector {rel} ({km:.2f} km) has insufficient landuse_zones for ground breakup: "
            f"{lu_count} < {min_lu} (ADR-0008 Rev 6.2 requires >= max(6, int(km * 5)))."
        )

    return {
        "km": km,
        "bldg_depth": bldg_depth,
        "grove_depth": grove_depth,
        "total_depth": total_depth,
        "min_depth": min_depth,
        "landuse_zones": lu_count,
        "min_landuse_zones": min_lu,
    }


def _check_rev63_verticality(sd: dict, rel: str, errors: list) -> int:
    """Enforce ADR-0008 Rev 6.3 3D midrise/skyline verticality (>=4 clusters/sector)."""
    count = 0
    for list_key in ("buildings", "props", "hero_placements"):
        items = sd.get(list_key)
        if not isinstance(items, list):
            continue
        for item in items:
            if not isinstance(item, dict):
                continue
            atype = str(item.get("asset_type") or item.get("asset") or item.get("kind") or "").strip().lower()
            if atype in REV63_VERTICALITY_ASSETS:
                count += 1
    if count < REV63_VERTICALITY_MIN_CLUSTERS:
        errors.append(
            f"[REV63_VERTICALITY] Sector {rel} has only {count} 3D verticality cluster(s) "
            f"(< {REV63_VERTICALITY_MIN_CLUSTERS}; ADR-0008 Rev 6.3 requires >= {REV63_VERTICALITY_MIN_CLUSTERS} "
            f"from {sorted(REV63_VERTICALITY_ASSETS)})."
        )
    return count


def _check_rev63_riverbank(sd: dict, rel: str, errors: list) -> dict:
    """Enforce ADR-0008 Rev 6.3 explicit bank_style & >=4 riverbank reeds/hyacinth on sectors with river_polygons."""
    raw_rivers = sd.get("river_polygons")
    if raw_rivers is None:
        return {"river_polygons": 0, "reeds_count": 0}
    if not isinstance(raw_rivers, list):
        errors.append(f"[REV63_RIVERBANK] Sector {rel} river_polygons must be a JSON array.")
        return {"river_polygons": 0, "reeds_count": 0}
    if not raw_rivers:
        return {"river_polygons": 0, "reeds_count": 0}

    for idx, rp in enumerate(raw_rivers):
        if not isinstance(rp, dict):
            errors.append(f"[REV63_RIVERBANK] Sector {rel} river_polygons[{idx}] must be an object.")
            continue
        rid = str(rp.get("id") or f"river_{idx}").strip()
        bstyle_raw = rp.get("bank_style")
        bstyle = bstyle_raw.strip().lower() if isinstance(bstyle_raw, str) else ""
        if not bstyle or bstyle not in REV63_RIVERBANK_VALID_STYLES:
            errors.append(
                f"[REV63_RIVERBANK] River polygon '{rid}' in {rel} missing/invalid bank_style={bstyle_raw!r} "
                f"(ADR-0008 Rev 6.3 requires one of {sorted(REV63_RIVERBANK_VALID_STYLES)})."
            )

    reeds_count = 0
    for list_key in ("foliage", "props"):
        items = sd.get(list_key)
        if not isinstance(items, list):
            continue
        for item in items:
            if not isinstance(item, dict):
                continue
            atype = str(item.get("asset_type") or item.get("asset") or "").strip().lower()
            if atype in REV63_RIVERBANK_FOLIAGE_ASSETS:
                reeds_count += 1

    if reeds_count < REV63_RIVERBANK_MIN_FOLIAGE:
        errors.append(
            f"[REV63_RIVERBANK] Sector {rel} has {len(raw_rivers)} river_polygon(s) but only {reeds_count} "
            f"riverbank reeds/hyacinth instance(s) (< {REV63_RIVERBANK_MIN_FOLIAGE}; ADR-0008 Rev 6.3 requires "
            f">= {REV63_RIVERBANK_MIN_FOLIAGE} from {sorted(REV63_RIVERBANK_FOLIAGE_ASSETS)})."
        )
    return {"river_polygons": len(raw_rivers), "reeds_count": reeds_count}


def _check_real_map_standard(errors: list, repo_root: str = REPO_ROOT) -> int:
    """Enforce ADR-0008 Rev 5.2..6.6 Real-World Vietnam Map Standard across all v2 sectors & world_vn assets."""
    checked_sectors = 0
    routes_dir = os.path.join(repo_root, "data", "routes")
    if os.path.isdir(routes_dir):
        for rname in sorted(os.listdir(routes_dir)):
            sdir = os.path.join(routes_dir, rname, "sectors")
            if not os.path.isdir(sdir):
                continue
            for fn in sorted(os.listdir(sdir)):
                if not fn.endswith(".json"):
                    continue
                sp = os.path.join(sdir, fn)
                rel = os.path.relpath(sp, repo_root).replace("\\", "/")
                checked_sectors += 1
                try:
                    with open(sp, "r", encoding="utf-8") as f:
                        sd = json.load(f)
                except Exception as exc:
                    errors.append(f"[MAP_STD] Failed parsing sector JSON {rel}: {exc}")
                    continue
                if len(sd.get("city_blocks") or []) > 0:
                    errors.append(
                        f"[MAP_STD] Retro flat city_blocks forbidden by ADR-0008 Rev 5 in {rel} "
                        f"(found {len(sd.get('city_blocks') or [])}; must be [])."
                    )
                if len(sd.get("treeline_curtains") or []) > 0:
                    errors.append(
                        f"[MAP_STD] Flat cardboard treeline_curtains forbidden by ADR-0008 Rev 5 in {rel} "
                        f"(found {len(sd.get('treeline_curtains') or [])}; must be [])."
                    )
                _check_survey_evidence(sd, rel, repo_root, errors)
                _check_lamp_arm_orientation(sd, rel, errors)
                seam_ver = int(sd.get("seam_audit_version", 0) or 0)
                if seam_ver >= 2 or bool(sd.get("junction_aprons")):
                    _check_seamless_v2_geometry(sd, rel, errors)
                if seam_ver >= 2:
                    _check_rev62_belt23_depth(sd, rel, errors)
                    _check_rev63_verticality(sd, rel, errors)
                    _check_rev63_riverbank(sd, rel, errors)
                    _check_rev67_zero_float_clip(sd, rel, repo_root, errors)

                sector_id = str(sd.get("sector_id") or "").strip().lower()
                seg_num = _extract_seg_num(sector_id, rel)
                if seg_num >= 2:
                    vc = sd.get("verge_clutter")
                    verge_ok = False
                    if isinstance(vc, dict) and vc.get("enabled") is True:
                        if "types" in vc:
                            verge_ok = isinstance(vc.get("types"), list) and len(vc.get("types")) >= 2
                        else:
                            verge_ok = True
                    if not verge_ok:
                        tuft_cnt = sum(
                            1
                            for f_item in (sd.get("foliage") or [])
                            if isinstance(f_item, dict)
                            and (
                                "grass_vn_" in str(f_item.get("asset_type") or f_item.get("asset") or "").lower()
                                or "verge_weed" in str(f_item.get("asset_type") or f_item.get("asset") or "").lower()
                            )
                        )
                        if tuft_cnt >= 10:
                            verge_ok = True
                    if not verge_ok:
                        errors.append(
                            f"[ADR-0008 Rev 6.1] Sector {sector_id or rel} missing mandatory roadside verge_clutter / grass tufts!"
                        )

                for p in sd.get("props") or []:
                    if not isinstance(p, dict):
                        continue
                    atype = str(p.get("asset_type") or p.get("asset") or "")
                    if "traffic_light" not in atype:
                        continue
                    adir = str(p.get("approach_dir") or "").strip().lower()
                    s_val = p.get("s_m")
                    j_val = p.get("junction_s_m")
                    if adir not in ("nb", "sb") or s_val is None or j_val is None:
                        errors.append(
                            f"[MAP_STD] Traffic light in {rel} missing BEFORE-intersection audit metadata "
                            f"(approach_dir/s_m/junction_s_m): {p}"
                        )
                    elif adir == "nb" and float(s_val) >= float(j_val):
                        errors.append(
                            f"[MAP_STD] Northbound traffic light placed AFTER intersection in {rel}: "
                            f"s_m={s_val} >= junction_s_m={j_val} (ADR-0008 Rev 5 requires BEFORE stop line)."
                        )
                    elif adir == "sb" and float(s_val) <= float(j_val):
                        errors.append(
                            f"[MAP_STD] Southbound traffic light placed AFTER intersection in {rel}: "
                            f"s_m={s_val} <= junction_s_m={j_val} (ADR-0008 Rev 5 requires BEFORE stop line)."
                        )

    wtex_dir = os.path.join(repo_root, "assets", "world_vn", "textures")
    if os.path.isdir(wtex_dir):
        for fn in sorted(os.listdir(wtex_dir)):
            if not fn.endswith(".import"):
                continue
            imp_p = os.path.join(wtex_dir, fn)
            rel = os.path.relpath(imp_p, repo_root).replace("\\", "/")
            try:
                txt = open(imp_p, "r", encoding="utf-8").read()
                if not COMPRESS_MODE2_RE.search(txt):
                    errors.append(f"[MAP_STD] World VN texture missing compress/mode=2 (VRAM compressed): {rel}")
            except OSError as exc:
                errors.append(f"[MAP_STD] Failed reading {rel}: {exc}")

    wfol_dir = os.path.join(repo_root, "assets", "world_vn", "foliage")
    if os.path.isdir(wfol_dir):
        for fn in sorted(os.listdir(wfol_dir)):
            if not fn.endswith(".glb.import"):
                continue
            imp_p = os.path.join(wfol_dir, fn)
            rel = os.path.relpath(imp_p, repo_root).replace("\\", "/")
            try:
                txt = open(imp_p, "r", encoding="utf-8").read()
                if "meshes/generate_lods=false" not in txt:
                    errors.append(f"[MAP_STD] World VN foliage GLB must set meshes/generate_lods=false: {rel}")
            except OSError as exc:
                errors.append(f"[MAP_STD] Failed reading {rel}: {exc}")

    wvn_tools = os.path.join(repo_root, "tools", "blender", "world_vn")
    if os.path.isdir(wvn_tools):
        for fn in sorted(os.listdir(wvn_tools)):
            if not STAGE3_PBR_COMP_RE.match(fn):
                continue
            fp = os.path.join(wvn_tools, fn)
            if not os.path.isfile(fp):
                continue
            rel = os.path.relpath(fp, repo_root).replace("\\", "/")
            if is_archived_tool_rel(rel):
                continue
            try:
                for lno, line in enumerate(open(fp, "r", encoding="utf-8"), 1):
                    code_part = line.split("#", 1)[0]
                    m = NEUTRALITY_RE.search(code_part)
                    if m:
                        errors.append(
                            f"[MAP_NEUTRALITY] Forbidden political/real-brand term '{m.group(0)}' "
                            f"in Stage 3+ PBR compiler {rel}:{lno} (ADR-0008 Rev 5.1)."
                        )
            except OSError as exc:
                errors.append(f"[MAP_NEUTRALITY] Failed reading {rel}: {exc}")

    if os.path.isdir(routes_dir):
        for rname in sorted(os.listdir(routes_dir)):
            mfp = os.path.join(routes_dir, rname, "route_manifest.json")
            if not os.path.isfile(mfp):
                continue
            rel = os.path.relpath(mfp, repo_root).replace("\\", "/")
            try:
                mdata = json.load(open(mfp, "r", encoding="utf-8"))
            except Exception:
                continue
            for zid, zobj in (mdata.get("zones") or {}).items():
                if not isinstance(zobj, dict):
                    continue
                if rname == "rt01_saigon_dalat" and float(zobj.get("s_m", 0.0)) < 2100.0:
                    continue
                blob = f"{zid} {zobj.get('label_vi', '')} {zobj.get('label_en', '')}"
                m = NEUTRALITY_RE.search(blob)
                if m:
                    errors.append(
                        f"[MAP_NEUTRALITY] Forbidden political/real-brand term '{m.group(0)}' "
                        f"in Stage 3+ zone '{zid}' of {rel} (ADR-0008 Rev 5.1)."
                    )
            for poi in mdata.get("pois") or []:
                if not isinstance(poi, dict):
                    continue
                if rname == "rt01_saigon_dalat" and float(poi.get("s_m", 0.0)) < 2100.0:
                    continue
                blob = f"{poi.get('id', '')} {poi.get('label_vi', '')} {poi.get('label_en', '')}"
                m = NEUTRALITY_RE.search(blob)
                if m:
                    errors.append(
                        f"[MAP_NEUTRALITY] Forbidden political/real-brand term '{m.group(0)}' "
                        f"in Stage 3+ POI '{poi.get('id', '')}' of {rel} (ADR-0008 Rev 5.1)."
                    )

    return checked_sectors
