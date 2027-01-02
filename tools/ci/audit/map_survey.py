#!/usr/bin/env python3
"""ADR-0008 Rev 5.2 (seg_01) & Rev 6.0 (seg_02+) Stage A Field Survey & SHA-256 Anti-Spoofing Gate."""

import json
import math
import os
import re

from audit.common import _extract_seg_num, _read_image_dims, _sha256_file

SHA256_HEX_RE = re.compile(r"^[0-9a-f]{64}$")
MAP_GPS_LAT_RE = re.compile(r"\b(?:[89]|1\d|2[0-4])\.\d{3,6}\b")
MAP_GPS_LON_RE = re.compile(r"\b10[2-9]\.\d{3,6}\b")
MAP_STOP_RE = re.compile(r"(?i)\bstop\s*\d+\b")
MAP_FLANK_L_RE = re.compile(r"(?i)(?:\bleft\b|\bnw\b|bên trái|\btrái\b|tây bắc|lề trái)")
MAP_FLANK_R_RE = re.compile(r"(?i)(?:\bright\b|\bse\b|bên phải|\bphải\b|đông nam|lề phải)")


def _check_survey_evidence(sd: dict, rel: str, repo_root: str, errors: list) -> None:
    """Enforce ADR-0008 Rev 5.2 (seg_01) & Rev 6.0 (seg_02+) field survey & SHA-256 anti-spoofing gate."""
    se = sd.get("survey_evidence")
    if not isinstance(se, dict) or not se:
        errors.append(
            f"[MAP_SURVEY] Sector {rel} missing required 'survey_evidence' dict (ADR-0008 Rev 5.2)."
        )
        return

    sector_id = str(sd.get("sector_id") or "").strip().lower()
    seg_num = _extract_seg_num(sector_id, rel)
    is_rev6 = seg_num >= 2
    stage_str = str(sd.get("stage") or "").strip().lower()
    m_km = re.search(r"km(\d+)", stage_str)
    if m_km:
        max_km = int(m_km.group(1))
        for k_idx in range(1, max_km + 1):
            req_k = f"km{k_idx:02d}"
            if req_k not in se:
                errors.append(
                    f"[MAP_SURVEY] Sector {rel} (stage={stage_str}) missing survey_evidence entry '{req_k}'."
                )

    has_local_staging = os.path.isdir(os.path.join(repo_root, "_staging", "geo"))
    sat_dir = os.path.join(repo_root, "_staging", "geo", "satellite")

    for skey, ev in sorted(se.items()):
        tag = f"{rel}[survey_evidence.{skey}]"
        if not isinstance(ev, dict):
            errors.append(f"[MAP_SURVEY] {tag} must be a JSON object.")
            continue

        bp_rel = str(ev.get("blueprint_path") or "").replace("\\", "/").strip()
        if not bp_rel.startswith("docs/studio/blueprints/") or not bp_rel.endswith(".md") or ".." in bp_rel:
            errors.append(f"[MAP_SURVEY] {tag} invalid blueprint_path '{bp_rel}'.")
        else:
            bp_abs = os.path.join(repo_root, bp_rel)
            if not os.path.isfile(bp_abs):
                errors.append(f"[MAP_SURVEY] {tag} blueprint_path not found in repo: {bp_rel}")
            else:
                bp_bytes = os.path.getsize(bp_abs)
                if bp_bytes < 3072:
                    errors.append(f"[MAP_SURVEY] {tag} blueprint '{bp_rel}' too small ({bp_bytes} B < 3072 B).")
                try:
                    bp_txt = open(bp_abs, "r", encoding="utf-8").read()
                    if "|" not in bp_txt or not MAP_STOP_RE.search(bp_txt):
                        errors.append(f"[MAP_SURVEY] {tag} blueprint '{bp_rel}' missing Stop table.")
                    if not (MAP_GPS_LAT_RE.search(bp_txt) and MAP_GPS_LON_RE.search(bp_txt)):
                        errors.append(f"[MAP_SURVEY] {tag} blueprint '{bp_rel}' missing real decimal GPS coords.")
                    if not (MAP_FLANK_L_RE.search(bp_txt) and MAP_FLANK_R_RE.search(bp_txt)):
                        errors.append(f"[MAP_SURVEY] {tag} blueprint '{bp_rel}' missing dual-flank Left/Right coverage.")
                except OSError as exc:
                    errors.append(f"[MAP_SURVEY] {tag} failed reading blueprint '{bp_rel}': {exc}")

        def _req_int(field: str, min_v: int):
            val = ev.get(field)
            if not isinstance(val, int) or isinstance(val, bool) or val < min_v:
                errors.append(f"[MAP_SURVEY] {tag} requires {field} >= {min_v} (got {val!r}).")

        _req_int("streetview_stops", 8)
        _req_int("streetview_captures", 25)
        if ev.get("dual_flank_verified") is not True:
            errors.append(f"[MAP_SURVEY] {tag} requires dual_flank_verified == true.")
        _req_int("flank_left_captures", 8)
        _req_int("flank_right_captures", 8)
        _req_int("opposite_dir_captures", 4)

        samples = ev.get("streetview_sha256_samples")
        valid_samples = []
        if not isinstance(samples, list) or len(samples) < 8:
            errors.append(
                f"[MAP_SURVEY] {tag} requires >= 8 entries in streetview_sha256_samples "
                f"(got {len(samples) if isinstance(samples, list) else type(samples).__name__})."
            )
        else:
            seen_files = set()
            seen_hashes = set()
            seen_flanks = set()
            for idx, item in enumerate(samples):
                if not isinstance(item, dict):
                    errors.append(f"[MAP_SURVEY] {tag} streetview_sha256_samples[{idx}] must be an object.")
                    continue
                fname = str(item.get("file") or "").strip()
                digest = str(item.get("sha256") or "").strip().lower()
                flank = str(item.get("flank") or "").strip().lower()
                if not fname or "/" in fname or "\\" in fname or ".." in fname:
                    errors.append(f"[MAP_SURVEY] {tag} sample[{idx}] invalid filename '{fname}'.")
                    continue
                if not SHA256_HEX_RE.match(digest):
                    errors.append(f"[MAP_SURVEY] {tag} sample[{idx}] ('{fname}') invalid 64-hex sha256.")
                    continue
                seen_files.add(fname)
                seen_hashes.add(digest)
                if flank:
                    seen_flanks.add(flank)
                valid_samples.append((fname, digest))
            if len(seen_files) < 8:
                errors.append(f"[MAP_SURVEY] {tag} needs >= 8 distinct files in streetview_sha256_samples (got {len(seen_files)}).")
            if len(seen_hashes) < 8:
                errors.append(f"[MAP_SURVEY] {tag} needs >= 8 distinct sha256 digests in streetview_sha256_samples (got {len(seen_hashes)}).")
            if seen_flanks and not (("left" in seen_flanks) and ("right" in seen_flanks)):
                errors.append(f"[MAP_SURVEY] {tag} streetview_sha256_samples flanks must cover both left & right (got {sorted(seen_flanks)}).")

        sat_refs = ev.get("satellite_refs")
        if is_rev6:
            has_z18_ref = isinstance(sat_refs, list) and any("z18" in str(x).lower() for x in sat_refs)
            has_metric_ref = isinstance(sat_refs, list) and any(
                os.path.basename(str(x).replace("\\", "/").strip()).lower().startswith("metric_")
                for x in sat_refs
            )
            if not has_z18_ref:
                errors.append(
                    f"[MAP_SURVEY] {tag} requires satellite_refs with >= 1 z18 satellite image reference (ADR-0008 Rev 6.0)."
                )
            if not has_metric_ref:
                errors.append(
                    f"[MAP_SURVEY] {tag} requires satellite_refs with >= 1 metric_ Orthophoto overlay reference (ADR-0008 Rev 6.0)."
                )
        else:
            if not isinstance(sat_refs, list) or not sat_refs or not any("z17" in str(x).lower() for x in sat_refs):
                errors.append(f"[MAP_SURVEY] {tag} requires satellite_refs with >= 1 z17 satellite image reference.")

        dem_src = ev.get("dem_source")
        dem_ok = False
        if isinstance(dem_src, dict):
            prov = str(dem_src.get("provider") or "").strip()
            emin = dem_src.get("elev_min_m")
            emax = dem_src.get("elev_max_m")
            dem_ok = (
                bool(prov)
                and isinstance(emin, (int, float)) and not isinstance(emin, bool)
                and isinstance(emax, (int, float)) and not isinstance(emax, bool)
                and float(emax) > float(emin)
            )
        elif isinstance(dem_src, str) and "dem" in dem_src.lower() and re.search(r"-?\d+(?:\.\d+)?", dem_src):
            dem_ok = True
        if not dem_ok:
            errors.append(f"[MAP_SURVEY] {tag} requires valid dem_source (provider + elev_min_m < elev_max_m).")

        geo_ref = ""
        geo_ref_syntax_ok = False
        if is_rev6:
            geo_ref = str(ev.get("geo_scouting_ref") or "").replace("\\", "/").strip()
            if geo_ref.startswith("_staging/geo/") and geo_ref.lower().endswith(".json") and ".." not in geo_ref:
                geo_ref_syntax_ok = True
            else:
                errors.append(
                    f"[MAP_SURVEY] {tag} requires geo_scouting_ref pointing to _staging/geo/*.json (ADR-0008 Rev 6.0)."
                )

            sr_cap = ev.get("side_road_captures")
            b2_cap = ev.get("belt2_axis_captures")
            sr_note = ev.get("side_road_survey_note")
            has_fishbone_caps = (
                isinstance(sr_cap, int)
                and not isinstance(sr_cap, bool)
                and sr_cap >= 2
                and isinstance(b2_cap, int)
                and not isinstance(b2_cap, bool)
                and b2_cap >= 0
            )
            has_fishbone_note = isinstance(sr_note, str) and len(sr_note.strip()) >= 20
            if not (has_fishbone_caps or has_fishbone_note):
                errors.append(
                    f"[MAP_SURVEY] {tag} requires Fishbone Survey: either "
                    "(side_road_captures >= 2 AND belt2_axis_captures >= 0) or "
                    "non-empty side_road_survey_note (>= 20 chars) (ADR-0008 Rev 6.0)."
                )

            vpl = ev.get("vertical_profile_lock")
            vpl_ok = vpl is True
            if not vpl_ok and isinstance(vpl, dict):
                dy_v = vpl.get("max_join_dy_m")
                vpl_ok = (
                    isinstance(dy_v, (int, float))
                    and not isinstance(dy_v, bool)
                    and math.isfinite(float(dy_v))
                    and 0.0 <= float(dy_v) <= 0.001
                )
            if not vpl_ok:
                errors.append(
                    f"[MAP_SURVEY] {tag} requires vertical_profile_lock == true or "
                    "dict with 0 <= max_join_dy_m <= 0.001 (ADR-0008 Rev 6.0)."
                )

        archived = ev.get("staging_archived")
        if not isinstance(archived, bool):
            errors.append(f"[MAP_SURVEY] {tag} requires boolean staging_archived.")
            continue

        sv_dir_rel = str(ev.get("streetview_dir") or "").replace("\\", "/").strip()
        if not sv_dir_rel.startswith("_staging/geo/streetview") or ".." in sv_dir_rel:
            errors.append(f"[MAP_SURVEY] {tag} invalid streetview_dir '{sv_dir_rel}'.")
            continue

        if has_local_staging and not archived:
            sv_abs = os.path.join(repo_root, sv_dir_rel)
            if not os.path.isdir(sv_abs):
                errors.append(
                    f"[MAP_SURVEY] {tag} staging_archived=false on local machine but streetview_dir missing: {sv_dir_rel}"
                )
            else:
                is_legacy_seg01_km01 = (sector_id == "seg_01_tphcm_bxmd") and (skey.lower() == "km01")
                valid_img_cnt = 0
                for img_fn in os.listdir(sv_abs):
                    if not img_fn.lower().endswith((".png", ".jpg", ".jpeg")):
                        continue
                    dims = None
                    try:
                        dims = _read_image_dims(os.path.join(sv_abs, img_fn))
                    except OSError:
                        dims = None
                    if dims is None:
                        continue
                    w, h = dims
                    if (w >= 800 and h >= 500) or (is_legacy_seg01_km01 and w >= 720 and h >= 720):
                        valid_img_cnt += 1
                if valid_img_cnt < 25:
                    errors.append(
                        f"[MAP_SURVEY] {tag} local disk has only {valid_img_cnt} valid Street View images "
                        f"(>=800x500) in {sv_dir_rel}; need >= 25."
                    )
                for fname, expected_hex in valid_samples:
                    fp = os.path.join(sv_abs, fname)
                    if not os.path.isfile(fp):
                        errors.append(f"[MAP_SURVEY] {tag} SHA-256 sample missing on disk: {sv_dir_rel}/{fname}")
                        continue
                    try:
                        actual_hex = _sha256_file(fp)
                    except OSError as exc:
                        errors.append(f"[MAP_SURVEY] {tag} failed hashing {sv_dir_rel}/{fname}: {exc}")
                        continue
                    if actual_hex != expected_hex:
                        errors.append(
                            f"[MAP_SURVEY] {tag} SHA-256 MISMATCH for {sv_dir_rel}/{fname} "
                            f"(expected {expected_hex[:12]}..., disk {actual_hex[:12]}...)."
                        )

            if isinstance(sat_refs, list):
                if is_rev6 and not os.path.isdir(sat_dir):
                    errors.append(
                        f"[MAP_SURVEY] {tag} staging_archived=false on local machine but _staging/geo/satellite/ missing."
                    )
                elif os.path.isdir(sat_dir):
                    for sref in sat_refs:
                        sname = os.path.basename(str(sref).replace("\\", "/").strip())
                        if not sname:
                            continue
                        spath = os.path.join(sat_dir, sname)
                        if not os.path.isfile(spath) or os.path.getsize(spath) < 4096:
                            errors.append(f"[MAP_SURVEY] {tag} satellite_ref missing/empty on disk: _staging/geo/satellite/{sname}")

            if is_rev6 and geo_ref_syntax_ok:
                geo_abs = os.path.join(repo_root, *geo_ref.split("/"))
                if not os.path.isfile(geo_abs):
                    errors.append(
                        f"[MAP_SURVEY] {tag} geo_scouting_ref missing on disk: {geo_ref} (ADR-0008 Rev 6.0)."
                    )
                else:
                    try:
                        gdata = json.load(open(geo_abs, "r", encoding="utf-8"))
                        if not isinstance(gdata, dict):
                            errors.append(f"[MAP_SURVEY] {tag} geo_scouting_ref '{geo_ref}' must be a JSON object.")
                        else:
                            for req_gk in ("side_roads_full", "building_footprints"):
                                gval = gdata.get(req_gk)
                                if not isinstance(gval, (list, dict)) or len(gval) == 0:
                                    errors.append(
                                        f"[MAP_SURVEY] {tag} geo_scouting_ref '{geo_ref}' missing non-empty '{req_gk}' (ADR-0008 Rev 6.0)."
                                    )
                    except Exception as exc:
                        errors.append(f"[MAP_SURVEY] {tag} failed parsing geo_scouting_ref '{geo_ref}': {exc}")
