#!/usr/bin/env python3
"""Satellite Imagery & Full OSM Urban Vector Scouting Pipeline (ADR-0008 Rev 2).

Downloads real high-resolution public Esri World Imagery satellite tiles strictly
into gitignored `_staging/geo/satellite/` (NEVER inside `assets/` — ADR-0006
commercial IP compliance) AND extracts full OpenStreetMap urban geometry along
the active route corridor via Overpass API:
  - All `building=*` footprints + levels/heights/types (Ring 1/2/3 real density)
  - All `landuse=*` and `natural=wood|scrub|tree_row|water` zones
  - All branching side-streets, parallel service roads, pedestrian overpasses
  - Elevated rail / Metro Line 1 viaduct & stations (`railway=*`)
  - Traffic signals (`highway=traffic_signals`) & bus stops (`highway=bus_stop`)

Also computes per-500m satellite RGB/Excess-Green land-cover statistics to cross-
validate canopy & rooftop density even in partially mapped OSM neighborhoods.
"""

import argparse
import io
import json
import math
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from PIL import Image

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
STAGING_GEO_DIR = os.path.join(REPO_ROOT, "_staging", "geo")
SAT_CACHE_DIR = os.path.join(STAGING_GEO_DIR, "satellite")

ESRI_SAT_URL = (
    "https://server.arcgisonline.com/ArcGIS/rest/services/"
    "World_Imagery/MapServer/tile/{z}/{y}/{x}"
)
OVERPASS_ENDPOINTS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://lz4.overpass-api.de/api/interpreter",
]
USER_AGENT = "BusSimulatorVietNam-CityScout/0.2.0 (ADR-0008-Rev2)"

# Exact Seg 01 origin matching fetch_real_geo.py & build_seg01_data.py
ORIGIN_LAT = 10.8794
ORIGIN_LON = 106.8143

# Wide scouting bbox covering +-800m..1200m around the entire 4.55 km corridor
SEG01_SCOUT_BBOX = [10.8690, 106.8050, 10.9085, 106.8565]

# 4 Zoom-17 Close-Up Scouting Zones (lat, lon, half_span_deg_lat, half_span_deg_lon, title)
SEG01_ZOOM_ZONES = [
    (
        "z1_bxmd_metro",
        10.8796,
        106.8146,
        0.0042,
        0.0056,
        "1. Ben xe Mien Dong Moi & Ga Metro Suoi Tien",
    ),
    (
        "z2_xalohanoi_binhan",
        10.8878,
        106.8245,
        0.0042,
        0.0056,
        "2. Xa Lo Ha Noi & Khu Pho / Cay Xang Binh An",
    ),
    (
        "z3_tanvan_icd",
        10.8960,
        106.8358,
        0.0042,
        0.0056,
        "3. Nga Ba Tan Van & Cang Can ICD Tan Van",
    ),
    (
        "z4_caudongnai_bienhoa",
        10.8988,
        106.8456,
        0.0042,
        0.0056,
        "4. Cau Song Dong Nai & Bo Dong / KCN Bien Hoa 1",
    ),
]


def latlon_to_tile_float(lat_deg: float, lon_deg: float, z: int) -> tuple[float, float]:
    lat_rad = math.radians(lat_deg)
    n = 2.0 ** z
    x = (lon_deg + 180.0) / 360.0 * n
    y = (1.0 - math.asinh(math.tan(lat_rad)) / math.pi) / 2.0 * n
    return x, y


def tile_to_latlon(tx: float, ty: float, z: int) -> tuple[float, float]:
    n = 2.0 ** z
    lon = tx / n * 360.0 - 180.0
    lat = math.degrees(math.atan(math.sinh(math.pi * (1.0 - 2.0 * ty / n))))
    return lat, lon


def latlon_to_metric(lat: float, lon: float) -> tuple[float, float]:
    r_earth = 6378137.0
    d_lat = math.radians(lat - ORIGIN_LAT)
    d_lon = math.radians(lon - ORIGIN_LON)
    cos_lat = math.cos(math.radians(ORIGIN_LAT))
    return round(d_lon * r_earth * cos_lat, 2), round(-d_lat * r_earth, 2)


def fetch_sat_tile(z: int, tx: int, ty: int) -> tuple[int, int, Image.Image | None]:
    os.makedirs(SAT_CACHE_DIR, exist_ok=True)
    cpath = os.path.join(SAT_CACHE_DIR, f"esri_z{z}_{tx}_{ty}.jpg")
    if os.path.isfile(cpath):
        try:
            return tx, ty, Image.open(cpath).convert("RGB")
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
            return tx, ty, Image.open(io.BytesIO(raw)).convert("RGB")
        except Exception:
            time.sleep(0.5 * (attempt + 1))
    return tx, ty, None


def stitch_satellite_mosaic(
    lat_min: float, lon_min: float, lat_max: float, lon_max: float, zoom: int
) -> tuple[Image.Image, dict]:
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
    # Crop strictly to requested lat/lon bbox
    px0 = int(round((x0 - tx_min) * 256))
    px1 = int(round((x1 - tx_min) * 256))
    py0 = int(round((y0 - ty_min) * 256))
    py1 = int(round((y1 - ty_min) * 256))
    px0, px1 = max(0, min(mosaic.width - 1, px0)), max(px0 + 1, min(mosaic.width, px1))
    py0, py1 = max(0, min(mosaic.height - 1, py0)), max(py0 + 1, min(mosaic.height, py1))
    cropped = mosaic.crop((px0, py0, px1, py1))
    meta = {
        "zoom": zoom,
        "tiles_requested": len(coords),
        "tiles_ok": ok,
        "bbox": [lat_min, lon_min, lat_max, lon_max],
        "width": cropped.width,
        "height": cropped.height,
        "x0_tile": x0,
        "x1_tile": x1,
        "y0_tile": y0,
        "y1_tile": y1,
    }
    return cropped, meta


def fetch_osm_urban_overpass(bbox: list[float], cache_path: str, force: bool = False) -> dict:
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
            print(f"[OSM-URBAN] Querying {ep} ...", flush=True)
            req = urllib.request.Request(ep, data=encoded, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=75) as resp:
                raw = resp.read().decode("utf-8")
            data = json.loads(raw)
            os.makedirs(os.path.dirname(cache_path), exist_ok=True)
            with open(cache_path, "w", encoding="utf-8") as f:
                json.dump(data, f)
            return data
        except Exception as exc:
            last_err = exc
            print(f"[OSM-URBAN] Endpoint failed ({ep}): {exc}", flush=True)
            time.sleep(1.5)
    raise RuntimeError(f"All Overpass endpoints failed: {last_err}")


def polygon_obb(pts_xz: list[tuple[float, float]]) -> dict | None:
    """Compute oriented bounding box (cx, cz, w, d, yaw_rad, area) from polygon vertices."""
    if len(pts_xz) < 3:
        return None
    pts = np.array(pts_xz, dtype=np.float64)
    if np.allclose(pts[0], pts[-1]) and len(pts) > 3:
        pts = pts[:-1]
    if len(pts) < 3:
        return None
    # Shoelace area
    x = pts[:, 0]
    z = pts[:, 1]
    area = 0.5 * abs(float(np.dot(x, np.roll(z, -1)) - np.dot(z, np.roll(x, -1))))
    if area < 12.0:
        return None
    # Dominant longest edge orientation for clean rectilinear architectural alignment
    diffs = np.roll(pts, -1, axis=0) - pts
    lens = np.hypot(diffs[:, 0], diffs[:, 1])
    best_i = int(np.argmax(lens))
    if lens[best_i] < 0.5:
        return None
    yaw = math.atan2(float(diffs[best_i, 1]), float(diffs[best_i, 0]))
    c, s = math.cos(-yaw), math.sin(-yaw)
    rx = pts[:, 0] * c - pts[:, 1] * s
    rz = pts[:, 0] * s + pts[:, 1] * c
    min_x, max_x = float(rx.min()), float(rx.max())
    min_z, max_z = float(rz.min()), float(rz.max())
    w = max(2.5, max_x - min_x)
    d = max(2.5, max_z - min_z)
    # Center back in world XZ
    lcx, lcz = 0.5 * (min_x + max_x), 0.5 * (min_z + max_z)
    c2, s2 = math.cos(yaw), math.sin(yaw)
    cx = lcx * c2 - lcz * s2
    cz = lcx * s2 + lcz * c2
    return {
        "x": round(cx, 2),
        "z": round(cz, 2),
        "w": round(w, 2),
        "d": round(d, 2),
        "yaw_rad": round(yaw, 4),
        "area_m2": round(area, 1),
    }


def classify_building(tags: dict, area_m2: float) -> tuple[str, float]:
    btype = str(tags.get("building", "yes")).lower()
    levels_raw = tags.get("building:levels", "")
    height_raw = tags.get("height", "")
    levels = None
    try:
        if levels_raw:
            levels = float(str(levels_raw).split(";")[0].strip())
    except ValueError:
        levels = None
    height = None
    try:
        if height_raw:
            height = float(str(height_raw).replace("m", "").split(";")[0].strip())
    except ValueError:
        height = None

    if levels is not None and levels >= 8:
        return "highrise", round(height if height else levels * 3.2, 1)
    if height is not None and height >= 26.0:
        return "highrise", round(height, 1)
    if btype in ("apartments", "tower", "office", "hotel") and (area_m2 >= 650.0 or (levels and levels >= 6)):
        h = height if height else ((levels * 3.2) if levels else 38.0)
        return "highrise", round(max(22.0, h), 1)
    if btype in ("industrial", "warehouse", "manufacture", "hangar", "depot", "roof", "shed") or area_m2 >= 900.0:
        h = height if height else ((levels * 4.5) if levels else (9.5 if area_m2 >= 1800.0 else 7.5))
        return "industrial", round(min(18.0, max(5.5, h)), 1)
    if btype in ("commercial", "retail", "supermarket", "school", "university", "hospital", "public", "transportation"):
        h = height if height else ((levels * 3.6) if levels else 12.0)
        return "commercial", round(min(24.0, max(6.0, h)), 1)
    # Typical Vietnamese urban shophouse / residential (2-4 floors)
    if levels is not None:
        h = max(4.2, min(22.0, levels * 3.3))
    elif height is not None:
        h = max(4.2, min(22.0, height))
    else:
        h = 10.5 if area_m2 >= 160.0 else (8.2 if area_m2 >= 75.0 else 6.0)
    return "residential", round(h, 1)


def sample_corridor_project(
    px: float, pz: float, main_pts: np.ndarray, main_s: np.ndarray
) -> tuple[float, float]:
    """Return (s_m, signed_lateral_m) projected onto seg_01 mainline polyline."""
    best_d2 = 1e18
    best_s = 0.0
    best_lat = 0.0
    for i in range(len(main_pts) - 1):
        ax, az = float(main_pts[i, 0]), float(main_pts[i, 1])
        bx, bz = float(main_pts[i + 1, 0]), float(main_pts[i + 1, 1])
        dx, dz = bx - ax, bz - az
        l2 = dx * dx + dz * dz
        if l2 < 1e-6:
            continue
        t = max(0.0, min(1.0, ((px - ax) * dx + (pz - az) * dz) / l2))
        qx, qz = ax + dx * t, az + dz * t
        d2 = (px - qx) ** 2 + (pz - qz) ** 2
        if d2 < best_d2:
            best_d2 = d2
            seg_len = math.sqrt(l2)
            best_s = float(main_s[i]) + t * seg_len
            # Right vector for forward=(dx,dz)/len in Godot XZ (Y-up): right = (-dz, dx)/len
            rx, rz = -dz / seg_len, dx / seg_len
            best_lat = (px - qx) * rx + (pz - qz) * rz
    return round(best_s, 1), round(best_lat, 1)


def analyze_satellite_bands(
    sat_img: Image.Image, sat_meta: dict, main_pts: np.ndarray, main_s: np.ndarray
) -> list[dict]:
    """Quantify real green canopy, urban roof/concrete & water % per 500m corridor band from Esri satellite."""
    arr = np.asarray(sat_img, dtype=np.float32) / 255.0
    h_px, w_px = arr.shape[:2]
    z = int(sat_meta["zoom"])
    x0, x1 = float(sat_meta["x0_tile"]), float(sat_meta["x1_tile"])
    y0, y1 = float(sat_meta["y0_tile"]), float(sat_meta["y1_tile"])

    r_earth = 6378137.0
    cos_lat = math.cos(math.radians(ORIGIN_LAT))
    bands = []
    max_s = float(main_s[-1])
    for s0 in range(0, int(math.ceil(max_s)), 500):
        s1 = min(max_s, s0 + 500.0)
        # Collect pixels within +-260 m lateral of mainline points in [s0, s1]
        mask_idx = np.where((main_s >= s0) & (main_s <= s1))[0]
        if len(mask_idx) == 0:
            continue
        # Sample grid around mainline centerline points
        veg = 0
        water = 0
        urban = 0
        tot = 0
        for idx in mask_idx[:: max(1, len(mask_idx) // 12)]:
            cx, cz = float(main_pts[idx, 0]), float(main_pts[idx, 1])
            lat = ORIGIN_LAT + (-cz / r_earth) * (180.0 / math.pi)
            lon = ORIGIN_LON + (cx / (r_earth * cos_lat)) * (180.0 / math.pi)
            fx, fy = latlon_to_tile_float(lat, lon, z)
            px = int((fx - x0) / max(1e-9, (x1 - x0)) * w_px)
            py = int((fy - y0) / max(1e-9, (y1 - y0)) * h_px)
            # 260m radius at z16 (~2.3m/px) ~ 112 px
            rad = 110
            sub = arr[max(0, py - rad) : min(h_px, py + rad), max(0, px - rad) : min(w_px, px + rad)]
            if sub.size == 0:
                continue
            R, G, B = sub[:, :, 0], sub[:, :, 1], sub[:, :, 2]
            lum = 0.299 * R + 0.587 * G + 0.114 * B
            exg = 2.0 * G - R - B
            # Water: dark blue-green/silty low-texture hues; Veg: strong ExG; Urban: bright/neutral/red-roof
            is_veg = (exg > 0.045) & (G > 0.14) & (lum < 0.62)
            is_wat = (~is_veg) & (B >= R * 0.92) & (lum < 0.38) & ((B - R) > -0.02)
            is_urb = (~is_veg) & (~is_wat)
            veg += int(np.sum(is_veg))
            water += int(np.sum(is_wat))
            urban += int(np.sum(is_urb))
            tot += int(R.size)
        if tot > 0:
            bands.append(
                {
                    "s_start_m": s0,
                    "s_end_m": int(round(s1)),
                    "urban_built_pct": round(100.0 * urban / tot, 1),
                    "green_canopy_pct": round(100.0 * veg / tot, 1),
                    "water_pct": round(100.0 * water / tot, 1),
                }
            )
    return bands


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch Esri Satellite + full OSM Urban scouting data for seg_01")
    parser.add_argument("--force-osm", action="store_true", help="Re-query Overpass API even if cached")
    args = parser.parse_args()

    # Load seg_01 mainline centerline from existing baked route JSON for exact chainage alignment
    seg01_path = os.path.join(REPO_ROOT, "data", "routes", "rt01_saigon_dalat", "sectors", "seg_01_tphcm_bxmd.json")
    with open(seg01_path, "r", encoding="utf-8") as f:
        seg01 = json.load(f)

    # Extract ordered mainline points from mainline edges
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
    print(f"[SCOUT] Loaded seg_01 mainline: {len(main_pts)} pts, length={main_s[-1]:.1f} m", flush=True)

    # 1. Fetch Esri World Imagery Zoom-16 overview mosaic into _staging/geo/satellite/
    os.makedirs(SAT_CACHE_DIR, exist_ok=True)
    print("[SAT] Fetching Zoom-16 Esri World Imagery mosaic for full seg_01 corridor ...", flush=True)
    ov_img, ov_meta = stitch_satellite_mosaic(*SEG01_SCOUT_BBOX, zoom=16)
    ov_path = os.path.join(SAT_CACHE_DIR, "seg_01_esri_z16_overview.jpg")
    ov_img.save(ov_path, quality=92)
    print(
        f"[SAT] Overview saved: {ov_path} ({ov_img.width}x{ov_img.height}, tiles={ov_meta['tiles_ok']}/{ov_meta['tiles_requested']})",
        flush=True,
    )

    # 2. Fetch 4 Zoom-17 high-res close-ups for the 4 key districts
    zoom_metas = {}
    for zid, clat, clon, dlat, dlon, title in SEG01_ZOOM_ZONES:
        z_img, z_meta = stitch_satellite_mosaic(clat - dlat, clon - dlon, clat + dlat, clon + dlon, zoom=17)
        zp = os.path.join(SAT_CACHE_DIR, f"seg_01_esri_z17_{zid}.jpg")
        z_img.save(zp, quality=92)
        z_meta["title"] = title
        z_meta["image_path"] = zp
        zoom_metas[zid] = z_meta
        print(
            f"[SAT] Close-up {zid}: {z_img.width}x{z_img.height} ({z_meta['tiles_ok']}/{z_meta['tiles_requested']} tiles)",
            flush=True,
        )

    # 3. Analyze real satellite land-cover per 500m chainage band
    sat_bands = analyze_satellite_bands(ov_img, ov_meta, main_pts, main_s)
    print("[SAT] Real Satellite Land-Cover Breakdown (per 500m band, +-260m corridor):", flush=True)
    for b in sat_bands:
        print(
            f"  s={b['s_start_m']:4d}..{b['s_end_m']:4d}m | Urban/Roof={b['urban_built_pct']:5.1f}% | Green Canopy={b['green_canopy_pct']:5.1f}% | Water={b['water_pct']:4.1f}%",
            flush=True,
        )

    # 4. Query full OSM Urban Vector layers
    osm_cache = os.path.join(STAGING_GEO_DIR, "seg_01_osm_urban_raw.json")
    osm_raw = fetch_osm_urban_overpass(SEG01_SCOUT_BBOX, osm_cache, force=args.force_osm)
    nodes = {}
    ways = []
    poi_nodes = []
    for el in osm_raw.get("elements", []):
        et = el.get("type")
        if et == "node":
            nodes[el["id"]] = (float(el["lat"]), float(el["lon"]))
            if el.get("tags"):
                poi_nodes.append(el)
        elif et == "way":
            ways.append(el)
    print(f"[OSM-URBAN] Parsed {len(nodes)} nodes, {len(ways)} ways, {len(poi_nodes)} tagged POI nodes", flush=True)

    buildings = []
    landuse_zones = []
    side_roads = []
    ped_bridges = []
    metro_lines = []
    metro_stations = []
    traffic_signals = []
    bus_stops = []

    for el in poi_nodes:
        tags = el.get("tags", {})
        x, z = latlon_to_metric(float(el["lat"]), float(el["lon"]))
        sm, lat_m = sample_corridor_project(x, z, main_pts, main_s)
        if abs(lat_m) > 700.0:
            continue
        if tags.get("highway") == "traffic_signals":
            traffic_signals.append({"x": x, "z": z, "s_m": sm, "lat_m": lat_m, "name": tags.get("name", "")})
        elif tags.get("highway") == "bus_stop":
            bus_stops.append({"x": x, "z": z, "s_m": sm, "lat_m": lat_m, "name": tags.get("name", "")})
        elif tags.get("railway") in ("station", "halt", "subway_entrance"):
            metro_stations.append(
                {
                    "x": x,
                    "z": z,
                    "s_m": sm,
                    "lat_m": lat_m,
                    "name": tags.get("name", tags.get("name:en", "Metro Station")),
                    "railway": tags.get("railway", ""),
                }
            )

    b_counts = {"residential": 0, "industrial": 0, "commercial": 0, "highrise": 0}
    for w in ways:
        tags = w.get("tags", {})
        nds = w.get("nodes", [])
        pts_ll = [nodes[nid] for nid in nds if nid in nodes]
        if len(pts_ll) < 2:
            continue
        pts_xz = [latlon_to_metric(la, lo) for la, lo in pts_ll]
        mid_x = sum(p[0] for p in pts_xz) / len(pts_xz)
        mid_z = sum(p[1] for p in pts_xz) / len(pts_xz)
        sm, lat_m = sample_corridor_project(mid_x, mid_z, main_pts, main_s)

        if "building" in tags and len(pts_xz) >= 3:
            if abs(lat_m) > 850.0:
                continue
            obb = polygon_obb(pts_xz)
            if obb is None:
                continue
            kind, height_m = classify_building(tags, obb["area_m2"])
            b_counts[kind] = b_counts.get(kind, 0) + 1
            obb["kind"] = kind
            obb["h"] = height_m
            obb["s_m"] = sm
            obb["lat_m"] = lat_m
            obb["name"] = tags.get("name", "")
            buildings.append(obb)
            continue

        if "railway" in tags:
            rwy = str(tags.get("railway", ""))
            if rwy in ("rail", "light_rail", "subway", "monorail", "construction") and abs(lat_m) <= 900.0:
                metro_lines.append(
                    {
                        "id": w["id"],
                        "railway": rwy,
                        "bridge": tags.get("bridge", ""),
                        "name": tags.get("name", ""),
                        "s_m": sm,
                        "lat_m": lat_m,
                        "points_xz": [[round(p[0], 1), round(p[1], 1)] for p in pts_xz],
                    }
                )
            continue

        if "landuse" in tags or tags.get("natural") in ("wood", "scrub", "tree_row", "grassland", "wetland"):
            lu = str(tags.get("landuse", tags.get("natural", ""))).lower()
            if abs(lat_m) > 950.0 or len(pts_xz) < 3:
                continue
            if lu in ("residential", "commercial", "retail", "industrial", "port", "depot", "construction", "wood", "forest", "scrub", "grass", "grassland", "meadow", "farmland", "orchard", "wetland"):
                # Subsample large polygons cleanly for lightweight JSON
                step = max(1, len(pts_xz) // 28)
                simp = [[round(p[0], 1), round(p[1], 1)] for p in pts_xz[::step]]
                landuse_zones.append(
                    {
                        "id": w["id"],
                        "raw_kind": lu,
                        "group": (
                            "industrial"
                            if lu in ("industrial", "port", "depot")
                            else (
                                "urban"
                                if lu in ("residential", "commercial", "retail", "construction")
                                else "green"
                            )
                        ),
                        "name": tags.get("name", ""),
                        "s_m": sm,
                        "lat_m": lat_m,
                        "polygon_xz": simp,
                    }
                )
            continue

        if "highway" in tags:
            hw = str(tags.get("highway", ""))
            is_br = str(tags.get("bridge", "")).lower() in ("yes", "viaduct", "footbridge")
            if hw in ("footway", "pedestrian") and is_br and abs(lat_m) <= 120.0:
                ped_bridges.append(
                    {
                        "id": w["id"],
                        "name": tags.get("name", "Cau vuot bo hanh"),
                        "s_m": sm,
                        "lat_m": lat_m,
                        "points_xz": [[round(p[0], 1), round(p[1], 1)] for p in pts_xz],
                    }
                )
            elif hw in ("secondary", "tertiary", "residential", "unclassified", "primary_link", "trunk_link", "secondary_link", "service") and abs(lat_m) <= 280.0:
                # Keep road segments touching or close to corridor (real branching side-streets & service roads)
                min_abs_lat = min(abs(sample_corridor_project(p[0], p[1], main_pts, main_s)[1]) for p in pts_xz)
                if min_abs_lat <= 65.0:
                    side_roads.append(
                        {
                            "id": w["id"],
                            "highway": hw,
                            "name": tags.get("name", ""),
                            "bridge": is_br,
                            "s_m": sm,
                            "min_abs_lat_m": round(min_abs_lat, 1),
                            "points_xz": [[round(p[0], 1), round(p[1], 1)] for p in pts_xz],
                        }
                    )

    out = {
        "segment_id": "seg_01_tphcm_bxmd",
        "origin_lat": ORIGIN_LAT,
        "origin_lon": ORIGIN_LON,
        "scout_bbox": SEG01_SCOUT_BBOX,
        "mainline_length_m": round(float(main_s[-1]), 1),
        "mainline_xz": [[round(float(p[0]), 2), round(float(p[1]), 2)] for p in main_pts],
        "satellite_overview": {**ov_meta, "image_path": ov_path},
        "satellite_zoom_zones": zoom_metas,
        "satellite_landcover_bands": sat_bands,
        "summary": {
            "total_buildings": len(buildings),
            "buildings_by_kind": b_counts,
            "landuse_zones": len(landuse_zones),
            "side_roads_near_corridor": len(side_roads),
            "pedestrian_overpasses": len(ped_bridges),
            "metro_rail_ways": len(metro_lines),
            "metro_stations": len(metro_stations),
            "traffic_signals": len(traffic_signals),
            "bus_stops": len(bus_stops),
        },
        "buildings": buildings,
        "landuse_zones": landuse_zones,
        "side_roads": side_roads,
        "pedestrian_overpasses": ped_bridges,
        "metro_lines": metro_lines,
        "metro_stations": metro_stations,
        "traffic_signals": traffic_signals,
        "bus_stops": bus_stops,
    }
    out_path = os.path.join(STAGING_GEO_DIR, "seg_01_city_scouting_data.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
    print(f"[SCOUT] Saved full city scouting JSON: {out_path}", flush=True)
    print("[SCOUT] SUMMARY:", json.dumps(out["summary"], indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
