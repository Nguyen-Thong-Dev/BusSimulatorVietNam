#!/usr/bin/env python3
"""Segment-Agnostic Esri z18/z19 Satellite, Metric Orthophoto & Surface Scouting (ADR-0008 Rev 6.0).

Downloads real high-resolution public Esri World Imagery satellite tiles strictly
into gitignored `_staging/geo/satellite/` (NEVER inside `assets/` — ADR-0006
commercial IP compliance):
  - Full `+-180 m` corridor mosaic at Zoom 18 (`<stem>_esri_z18.jpg`)
  - Targeted `260 m x 260 m` Zoom 19 close-ups at auto-detected intersections,
    bridges, roundabouts, BOTs, or `--z19-focus lat,lon` (`<stem>_esri_z19_<tag>.jpg`)
  - Crisp metric cartographic orthophoto overlay (`metric_<stem>.png`)
  - Pixel + OSM setback ground-surface proposals (`<stem>_surface_proposals.json`
    + visual preview `surface_<stem>.png`)

Preserves 100% backward compatibility with `seg_01_tphcm_bxmd` when invoked with
no `--km` and no `--real-geo`.
"""

from __future__ import annotations

import argparse
import io
import json
import math
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import numpy as np
from PIL import Image

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from scouting_v6 import (  # noqa: E402
    SAT_CACHE_DIR,
    STAGING_GEO_DIR,
    build_polyline_arrays,
    latlon_to_metric,
    latlon_to_tile_float,
    make_artifact_stem,
    metric_to_latlon,
    sanitize_geo_label,
)
from scouting_v6.ground_surface_classifier import classify_ground_surfaces  # noqa: E402
from scouting_v6.orthophoto_metric import render_metric_orthophoto  # noqa: E402

ESRI_SAT_URL = (
    "https://server.arcgisonline.com/ArcGIS/rest/services/"
    "World_Imagery/MapServer/tile/{z}/{y}/{x}"
)
OVERPASS_ENDPOINTS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://lz4.overpass-api.de/api/interpreter",
]
USER_AGENT = "BusSimulatorVietNam-CityScout/0.2.6 (ADR-0008-Rev6)"

# Legacy Seg 01 constants (preserved for 100% backward compatibility)
ORIGIN_LAT = 10.8794
ORIGIN_LON = 106.8143
SEG01_SCOUT_BBOX = [10.8690, 106.8050, 10.9085, 106.8565]
SEG01_ZOOM_ZONES = [
    ("z1_bxmd_metro", 10.8796, 106.8146, 0.0042, 0.0056, "1. Ben xe Mien Dong Moi & Ga Metro Suoi Tien"),
    ("z2_xalohanoi_binhan", 10.8878, 106.8245, 0.0042, 0.0056, "2. Xa Lo Ha Noi & Khu Pho / Cay Xang Binh An"),
    ("z3_tanvan_icd", 10.8960, 106.8358, 0.0042, 0.0056, "3. Nga Ba Tan Van & Cang Can ICD Tan Van"),
    ("z4_caudongnai_bienhoa", 10.8988, 106.8456, 0.0042, 0.0056, "4. Cau Song Dong Nai & Bo Dong / KCN Bien Hoa 1"),
]


def fetch_sat_tile(z: int, tx: int, ty: int) -> tuple[int, int, Image.Image | None]:
    os.makedirs(SAT_CACHE_DIR, exist_ok=True)
    cpath = os.path.join(SAT_CACHE_DIR, f"esri_z{z}_{tx}_{ty}.jpg")
    if os.path.isfile(cpath):
        try:
            with Image.open(cpath) as im:
                return tx, ty, im.convert("RGB")
        except Exception:
            pass
    url = ESRI_SAT_URL.format(z=z, x=tx, y=ty)
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=20) as resp:
                raw = resp.read()
            with open(cpath, "wb") as f:
                f.write(raw)
            with Image.open(io.BytesIO(raw)) as im:
                return tx, ty, im.convert("RGB")
        except Exception:
            time.sleep(0.5 * (attempt + 1))
    return tx, ty, None


def stitch_satellite_mosaic(
    lat_min: float, lon_min: float, lat_max: float, lon_max: float, zoom: int
) -> tuple[Image.Image, dict[str, Any]]:
    x0, y1 = latlon_to_tile_float(lat_min, lon_min, zoom)
    x1, y0 = latlon_to_tile_float(lat_max, lon_max, zoom)
    tx_min, tx_max = int(math.floor(x0)), int(math.floor(x1))
    ty_min, ty_max = int(math.floor(y0)), int(math.floor(y1))
    cols = tx_max - tx_min + 1
    rows = ty_max - ty_min + 1
    coords = [(zoom, tx, ty) for ty in range(ty_min, ty_max + 1) for tx in range(tx_min, tx_max + 1)]
    mosaic = Image.new("RGB", (cols * 256, rows * 256), (26, 32, 36))
    ok = 0
    with ThreadPoolExecutor(max_workers=8) as ex:
        for tx, ty, img in ex.map(lambda c: fetch_sat_tile(*c), coords):
            if img is not None:
                mosaic.paste(img, ((tx - tx_min) * 256, (ty - ty_min) * 256))
                ok += 1
    px0 = int(round((x0 - tx_min) * 256))
    px1 = int(round((x1 - tx_min) * 256))
    py0 = int(round((y0 - ty_min) * 256))
    py1 = int(round((y1 - ty_min) * 256))
    px0, px1 = max(0, min(mosaic.width - 1, px0)), max(px0 + 1, min(mosaic.width, px1))
    py0, py1 = max(0, min(mosaic.height - 1, py0)), max(py0 + 1, min(mosaic.height, py1))
    cropped = mosaic.crop((px0, py0, px1, py1))
    # Compute ground resolution at mid-latitude
    mid_lat = 0.5 * (lat_min + lat_max)
    m_per_px = 156543.03392 * math.cos(math.radians(mid_lat)) / (2.0 ** zoom)
    meta = {
        "zoom": zoom,
        "tiles_requested": len(coords),
        "tiles_ok": ok,
        "bbox": [round(lat_min, 6), round(lon_min, 6), round(lat_max, 6), round(lon_max, 6)],
        "width": cropped.width,
        "height": cropped.height,
        "meters_per_px": round(m_per_px, 3),
        "x0_tile": x0,
        "x1_tile": x1,
        "y0_tile": y0,
        "y1_tile": y1,
    }
    return cropped, meta


def _compute_corridor_bbox_latlon(
    real_geo: dict[str, Any], margin_m: float = 235.0
) -> tuple[float, float, float, float]:
    """Compute tight WGS84 bbox covering mainline + +-margin_m buffer."""
    mainline = real_geo.get("mainline") or []
    orig = real_geo.get("origin_gps") or {}
    orig_lat = float(orig.get("lat", ORIGIN_LAT))
    orig_lon = float(orig.get("lon", ORIGIN_LON))
    if not mainline:
        bb = real_geo.get("bbox_gps") or SEG01_SCOUT_BBOX
        return float(bb[0]), float(bb[1]), float(bb[2]), float(bb[3])

    xs = [float(p["x"]) for p in mainline]
    zs = [float(p["z"]) for p in mainline]
    min_x, max_x = min(xs) - margin_m, max(xs) + margin_m
    min_z, max_z = min(zs) - margin_m, max(zs) + margin_m
    lat_n, lon_w = metric_to_latlon(min_x, min_z, orig_lat, orig_lon)
    lat_s, lon_e = metric_to_latlon(max_x, max_z, orig_lat, orig_lon)
    return min(lat_s, lat_n), min(lon_w, lon_e), max(lat_s, lat_n), max(lon_w, lon_e)


def _auto_detect_z19_focus_points(
    real_geo: dict[str, Any],
    max_auto: int = 3,
) -> list[dict[str, Any]]:
    """Auto-detect major intersections, bridges, roundabouts, and junctions for 260m x 260m z19 close-ups."""
    orig = real_geo.get("origin_gps") or {}
    orig_lat = float(orig.get("lat", ORIGIN_LAT))
    orig_lon = float(orig.get("lon", ORIGIN_LON))
    mainline = real_geo.get("mainline") or []
    pts_xz, s_arr, _y_arr = build_polyline_arrays(mainline)
    if len(pts_xz) < 2:
        return []

    cands: list[dict[str, Any]] = []

    # 1. Bridges (highest priority)
    for idx, br in enumerate(real_geo.get("bridge_spans") or [], start=1):
        p0 = br.get("start_xz") or [0.0, 0.0]
        p1 = br.get("end_xz") or p0
        mx, mz = 0.5 * (float(p0[0]) + float(p1[0])), 0.5 * (float(p0[1]) + float(p1[1]))
        la, lo = metric_to_latlon(mx, mz, orig_lat, orig_lon)
        cands.append({
            "priority": 100.0 + float(br.get("length_m", 0.0)) * 0.1,
            "tag": f"bridge_{idx:02d}",
            "reason": f"Bridge span ({br.get('length_m', 0)} m)",
            "lat": la,
            "lon": lo,
            "x": mx,
            "z": mz,
            "s_m": 0.5 * (float(br.get("s_start_m", 0)) + float(br.get("s_end_m", 0))),
        })

    # 2. Roundabouts
    for idx, sr in enumerate(real_geo.get("side_roads_full") or [], start=1):
        if str(sr.get("junction", "")).lower() == "roundabout":
            spts = sr.get("points_xz") or []
            if spts:
                mx = sum(p[0] for p in spts) / len(spts)
                mz = sum(p[1] for p in spts) / len(spts)
                la, lo = metric_to_latlon(mx, mz, orig_lat, orig_lon)
                cands.append({
                    "priority": 95.0,
                    "tag": f"roundabout_{idx:02d}",
                    "reason": "Roundabout junction",
                    "lat": la,
                    "lon": lo,
                    "x": mx,
                    "z": mz,
                    "s_m": float(sr.get("s_min_m", 0.0)),
                })

    # 3. Major arterial / collector intersections touching mainline (cluster by 90 m bins)
    bins: dict[int, list[dict[str, Any]]] = {}
    for sr in real_geo.get("side_roads_full") or []:
        if not sr.get("snapped_to_mainline") or not sr.get("snap_point_xz"):
            continue
        sk = str(sr.get("scenic_kind", ""))
        w = 4.0 if sk == "arterial_4lane" else (2.5 if sk == "collector_asphalt" else 1.0)
        s_mid = 0.5 * (float(sr.get("s_min_m", 0.0)) + float(sr.get("s_max_m", 0.0)))
        # Prefer actual snap point station
        spx, spz = float(sr["snap_point_xz"][0]), float(sr["snap_point_xz"][1])
        # Approximate bin by snap point projection along mainline
        d2 = (pts_xz[:, 0] - spx) ** 2 + (pts_xz[:, 1] - spz) ** 2
        st = float(s_arr[int(np.argmin(d2))])
        bkey = int(round(st / 90.0))
        bins.setdefault(bkey, []).append({"x": spx, "z": spz, "s_m": st, "w": w, "name": sr.get("name", "")})

    for bkey, items in bins.items():
        score = sum(it["w"] for it in items)
        mx = sum(it["x"] * it["w"] for it in items) / max(1e-6, score)
        mz = sum(it["z"] * it["w"] for it in items) / max(1e-6, score)
        ms = sum(it["s_m"] * it["w"] for it in items) / max(1e-6, score)
        la, lo = metric_to_latlon(mx, mz, orig_lat, orig_lon)
        cands.append({
            "priority": 50.0 + score * 4.0,
            "tag": f"junc_s{int(round(ms))}",
            "reason": f"Major junction cluster ({len(items)} branches at s={int(round(ms))}m)",
            "lat": la,
            "lon": lo,
            "x": mx,
            "z": mz,
            "s_m": ms,
        })

    # Deduplicate candidates by >= 230 m spacing, highest priority first
    cands.sort(key=lambda c: -float(c["priority"]))
    chosen: list[dict[str, Any]] = []
    for c in cands:
        if any(math.hypot(c["x"] - k["x"], c["z"] - k["z"]) < 230.0 for k in chosen):
            continue
        chosen.append(c)
        if len(chosen) >= max_auto:
            break

    # Guarantee at least 2 close-ups (start & mid-end) even on quiet rural highway segments
    if len(chosen) < 2:
        for frac, tag_s in ((0.15, "start_entry"), (0.80, "end_approach")):
            idx_m = min(len(pts_xz) - 1, int(round(frac * (len(pts_xz) - 1))))
            mx, mz = float(pts_xz[idx_m, 0]), float(pts_xz[idx_m, 1])
            if any(math.hypot(mx - k["x"], mz - k["z"]) < 200.0 for k in chosen):
                continue
            la, lo = metric_to_latlon(mx, mz, orig_lat, orig_lon)
            chosen.append({
                "priority": 10.0,
                "tag": tag_s,
                "reason": f"Corridor anchor ({tag_s})",
                "lat": la,
                "lon": lo,
                "x": mx,
                "z": mz,
                "s_m": float(s_arr[idx_m]),
            })
            if len(chosen) >= max_auto:
                break

    chosen.sort(key=lambda c: float(c["s_m"]))
    return chosen


def _parse_z19_focus_arg(raw: str, idx: int) -> dict[str, Any]:
    tag = f"focus_{idx:02d}"
    coord_part = raw
    if ":" in raw:
        coord_part, tag_raw = raw.split(":", 1)
        tag = re.sub(r"[^a-zA-Z0-9_]+", "_", tag_raw.strip()).strip("_") or tag
    parts = [p.strip() for p in coord_part.split(",")]
    if len(parts) != 2:
        raise ValueError(f"--z19-focus expects 'lat,lon' or 'lat,lon:tag', got {raw!r}")
    return {
        "tag": tag,
        "reason": "CLI --z19-focus",
        "lat": float(parts[0]),
        "lon": float(parts[1]),
    }


def run_v6_satellite_scouting(
    seg_id: str,
    km_tag: str = "",
    real_geo_path: str = "",
    z19_focus_args: list[str] | None = None,
    corridor_half_width_m: float = 180.0,
    force_osm: bool = False,
) -> dict[str, Any]:
    """Run full v6 z18 + z19 + metric orthophoto + ground surface classification pipeline."""
    # Infer km tag from seg_id if omitted (e.g. seg_02_ct01_daugay_km01 -> km01)
    if not km_tag:
        m_km = re.search(r"(km\d+)$", seg_id)
        km_tag = m_km.group(1) if m_km else "full"

    stem = make_artifact_stem(seg_id, km_tag)
    geo_path = real_geo_path or os.path.join(STAGING_GEO_DIR, f"{seg_id}_real_geo.json")
    if not os.path.isfile(geo_path):
        print(f"[SCOUT-V6] Real geo file not found at {geo_path}; running fetch_real_geo.py ...", flush=True)
        import fetch_real_geo  # local sibling module

        geo_path = fetch_real_geo.run_segment_ingestion(
            seg_id, force_osm=force_osm, km_tag=km_tag, corridor_half_width_m=corridor_half_width_m
        )

    with open(geo_path, "r", encoding="utf-8") as f:
        real_geo = json.load(f)

    os.makedirs(SAT_CACHE_DIR, exist_ok=True)

    # 1. Fetch Esri World Imagery z18 across full +-180 m corridor (+55m frame breathing room)
    z18_bbox = _compute_corridor_bbox_latlon(real_geo, margin_m=corridor_half_width_m + 55.0)
    print(f"[SAT-V6] Downloading Esri World Imagery z18 corridor mosaic bbox={[round(v, 5) for v in z18_bbox]} ...", flush=True)
    z18_img, z18_meta = stitch_satellite_mosaic(*z18_bbox, zoom=18)
    z18_path = os.path.join(SAT_CACHE_DIR, f"{stem}_esri_z18.jpg")
    z18_img.save(z18_path, quality=93)
    z18_meta["image_path"] = z18_path
    print(
        f"[SAT-V6] Saved z18: {z18_path} ({z18_img.width}x{z18_img.height}, "
        f"{z18_meta['meters_per_px']} m/px, tiles={z18_meta['tiles_ok']}/{z18_meta['tiles_requested']})",
        flush=True,
    )

    # 2. Targeted z19 close-ups (260 m x 260 m windows -> +-130 m half-span)
    focus_list = _auto_detect_z19_focus_points(real_geo, max_auto=3)
    for idx_f, raw_f in enumerate(z19_focus_args or [], start=1):
        focus_list.append(_parse_z19_focus_arg(raw_f, idx_f))

    z19_outputs: list[dict[str, Any]] = []
    half_win_m = 130.0  # 260 m x 260 m window
    r_earth = 6378137.0
    for foc in focus_list:
        clat, clon = float(foc["lat"]), float(foc["lon"])
        dlat = math.degrees(half_win_m / r_earth)
        dlon = math.degrees(half_win_m / (r_earth * math.cos(math.radians(clat))))
        z19_img, z19_meta = stitch_satellite_mosaic(
            clat - dlat, clon - dlon, clat + dlat, clon + dlon, zoom=19
        )
        z19_path = os.path.join(SAT_CACHE_DIR, f"{stem}_esri_z19_{foc['tag']}.jpg")
        z19_img.save(z19_path, quality=93)
        z19_meta["tag"] = foc["tag"]
        z19_meta["reason"] = foc.get("reason", "")
        z19_meta["center_gps"] = [round(clat, 6), round(clon, 6)]
        z19_meta["window_m"] = [260.0, 260.0]
        z19_meta["image_path"] = z19_path
        z19_outputs.append(z19_meta)
        print(
            f"[SAT-V6] Saved z19 ({foc['tag']}): {z19_path} ({z19_img.width}x{z19_img.height}, "
            f"{z19_meta['meters_per_px']} m/px, tiles={z19_meta['tiles_ok']}/{z19_meta['tiles_requested']})",
            flush=True,
        )

    # 3. Render crisp metric orthophoto overlay (`metric_<stem>.png`)
    metric_path = os.path.join(SAT_CACHE_DIR, f"metric_{stem}.png")
    print(f"[ORTHO-V6] Rendering metric orthophoto overlay -> {metric_path} ...", flush=True)
    metric_meta = render_metric_orthophoto(
        z18_img,
        z18_meta,
        real_geo,
        metric_path,
        title_override=f"METRIC ORTHOPHOTO Z18 - {seg_id.upper()} ({km_tag.upper()})",
    )
    print(
        f"[ORTHO-V6] Saved metric orthophoto: {metric_path} ({metric_meta['width_px']}x{metric_meta['height_px']}, "
        f"side_roads={metric_meta['side_roads_drawn']}, footprints={metric_meta['buildings_drawn']})",
        flush=True,
    )

    # 4. Run ground surface classifier (`<stem>_surface_proposals.json` + `surface_<stem>.png`)
    surface_json_path = os.path.join(STAGING_GEO_DIR, f"{stem}_surface_proposals.json")
    surface_png_path = os.path.join(SAT_CACHE_DIR, f"surface_{stem}.png")
    print(f"[SURFACE-V6] Classifying setback paved_lots & terrain_zones -> {surface_json_path} ...", flush=True)
    surf_payload = classify_ground_surfaces(
        z18_img,
        z18_meta,
        real_geo,
        surface_json_path,
        surface_png_path,
    )
    sm = surf_payload["summary"]
    print(
        f"[SURFACE-V6] Proposed {sm['paved_lots_total']} paved_lots "
        f"(concrete={sm['paved_lots_by_kind']['concrete_forecourt']}, "
        f"brick={sm['paved_lots_by_kind']['brick_apron']}, "
        f"asphalt={sm['paved_lots_by_kind']['asphalt_yard']}; flat={sm['paved_lots_flat_terrace']}) "
        f"& {sm['terrain_zones_total']} terrain_zones "
        f"(orchard={sm['terrain_zones_by_kind']['orchard']}, grass={sm['terrain_zones_by_kind']['grass']}, "
        f"red_soil={sm['terrain_zones_by_kind']['red_soil']}, water={sm['terrain_zones_by_kind']['water']})",
        flush=True,
    )

    # 5. Write summary manifest
    manifest = {
        "schema_version": 2,
        "segment_id": seg_id,
        "km_tag": km_tag,
        "artifact_stem": stem,
        "real_geo_path": geo_path,
        "satellite_z18": z18_meta,
        "satellite_z19": z19_outputs,
        "metric_orthophoto": metric_meta,
        "surface_proposals_json": surface_json_path,
        "surface_preview_png": surface_png_path,
        "surface_summary": sm,
    }
    manifest_path = os.path.join(STAGING_GEO_DIR, f"{stem}_scouting_v6_manifest.json")
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)
    print(f"[SCOUT-V6] Wrote manifest: {manifest_path}", flush=True)
    return manifest


# ---------------------------------------------------------------------------
# Legacy seg_01 Scouting Workflow (100% Backward Compatible)
# ---------------------------------------------------------------------------

def _legacy_latlon_to_metric(lat: float, lon: float) -> tuple[float, float]:
    x, z = latlon_to_metric(lat, lon, ORIGIN_LAT, ORIGIN_LON)
    return round(x, 2), round(z, 2)


def fetch_osm_urban_overpass(bbox: list[float], cache_path: str, force: bool = False) -> dict[str, Any]:
    if not force and os.path.isfile(cache_path):
        with open(cache_path, "r", encoding="utf-8") as f:
            return json.load(f)
    s, w, n, e = bbox
    query = f"""
[out:json][timeout:60];
(
  way["building"]({s},{w},{n},{e});
  way["landuse"]({s},{w},{n},{e});
  relation["landuse"]({s},{w},{n},{e});
  way["natural"~"^(wood|scrub|tree_row|grassland|water|wetland)$"]({s},{w},{n},{e});
  way["railway"~"^(rail|light_rail|subway|monorail|construction|station)$"]({s},{w},{n},{e});
  node["railway"~"^(station|halt|subway_entrance)$"]({s},{w},{n},{e});
  way["highway"~"^(secondary|tertiary|residential|unclassified|service|footway|pedestrian|primary_link|trunk_link|secondary_link)$"]({s},{w},{n},{e});
  node["highway"~"^(traffic_signals|bus_stop|crossing)$"]({s},{w},{n},{e});
  way["amenity"~"^(bus_station|fuel|parking|school|university|hospital|marketplace)$"]({s},{w},{n},{e});
  way["man_made"~"^(pier|crane|storage_tank|silo|works)$"]({s},{w},{n},{e});
);
out body;
>;
out skel qt;
"""
    encoded = urllib.parse.urlencode({"data": query}).encode("utf-8")
    last_err = None
    for ep in OVERPASS_ENDPOINTS:
        try:
            req = urllib.request.Request(ep, data=encoded, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=75) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            os.makedirs(os.path.dirname(cache_path), exist_ok=True)
            with open(cache_path, "w", encoding="utf-8") as f:
                json.dump(data, f)
            return data
        except Exception as exc:
            last_err = exc
            time.sleep(1.5)
    raise RuntimeError(f"All Overpass endpoints failed: {last_err}")


def _run_legacy_seg01_scouting(force_osm: bool = False) -> int:
    seg01_path = os.path.join(REPO_ROOT, "data", "routes", "rt01_saigon_dalat", "sectors", "seg_01_tphcm_bxmd.json")
    with open(seg01_path, "r", encoding="utf-8") as f:
        seg01 = json.load(f)

    main_xy = []
    for ed in seg01.get("road_graph", {}).get("edges", seg01.get("edges", [])):
        if ed.get("is_mainline", False):
            pts = ed.get("control_points", [])
            for j, p in enumerate(pts):
                if j == 0 and main_xy:
                    continue
                main_xy.append([float(p[0]), float(p[2])])
    main_pts = np.array(main_xy, dtype=np.float64)
    seg_lens = np.hypot(np.diff(main_pts[:, 0]), np.diff(main_pts[:, 1]))
    main_s = np.concatenate([[0.0], np.cumsum(seg_lens)])

    os.makedirs(SAT_CACHE_DIR, exist_ok=True)
    ov_img, ov_meta = stitch_satellite_mosaic(*SEG01_SCOUT_BBOX, zoom=16)
    ov_path = os.path.join(SAT_CACHE_DIR, "seg_01_esri_z16_overview.jpg")
    ov_img.save(ov_path, quality=92)

    zoom_metas = {}
    for zid, clat, clon, dlat, dlon, title in SEG01_ZOOM_ZONES:
        z_img, z_meta = stitch_satellite_mosaic(clat - dlat, clon - dlon, clat + dlat, clon + dlon, zoom=17)
        zp = os.path.join(SAT_CACHE_DIR, f"seg_01_esri_z17_{zid}.jpg")
        z_img.save(zp, quality=92)
        z_meta["title"] = title
        z_meta["image_path"] = zp
        zoom_metas[zid] = z_meta

    osm_cache = os.path.join(STAGING_GEO_DIR, "seg_01_osm_urban_raw.json")
    osm_raw = fetch_osm_urban_overpass(SEG01_SCOUT_BBOX, osm_cache, force=force_osm)
    print(f"[SCOUT-LEGACY] seg_01 overview saved ({ov_img.width}x{ov_img.height}), OSM elements={len(osm_raw.get('elements', []))}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Fetch Esri z18/z19 Satellite, Metric Orthophoto & Surface Proposals (ADR-0008 Rev 6.0)."
    )
    parser.add_argument(
        "--seg",
        "--segment",
        dest="seg",
        default="seg_01_tphcm_bxmd",
        help="Segment ID (default: seg_01_tphcm_bxmd)",
    )
    parser.add_argument("--km", default="", help="Km tag (e.g. km01) to run v6 scouting pipeline")
    parser.add_argument("--real-geo", default="", help="Explicit path to <seg>_real_geo.json")
    parser.add_argument(
        "--z19-focus",
        action="append",
        default=[],
        help="Extra z19 close-up focus as 'lat,lon' or 'lat,lon:tag' (repeatable)",
    )
    parser.add_argument(
        "--corridor-half-width",
        type=float,
        default=180.0,
        help="Corridor half-width in meters (default: 180.0)",
    )
    parser.add_argument("--force-osm", action="store_true", help="Re-query Overpass API even if cached")
    args = parser.parse_args()

    # Keep exact backward compatibility when invoked with defaults for seg_01
    if args.seg == "seg_01_tphcm_bxmd" and not args.km and not args.real_geo and not args.z19_focus:
        return _run_legacy_seg01_scouting(force_osm=args.force_osm)

    run_v6_satellite_scouting(
        seg_id=args.seg,
        km_tag=args.km,
        real_geo_path=args.real_geo,
        z19_focus_args=args.z19_focus,
        corridor_half_width_m=args.corridor_half_width,
        force_osm=args.force_osm,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
