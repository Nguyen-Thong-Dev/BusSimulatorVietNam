#!/usr/bin/env python3
"""Fetch real OSM Overpass road geometry, AWS Terrarium 30m DEM, and Esri z17 satellite
imagery for seg01-km05 (Km 4.20 -> Km 5.20+: East Bank TP. Bien Hoa -> Cau Vuot &
Vong Xoay Nga Tu Vung Tau -> QL.1A / KCN Bien Hoa).

Preserves `_staging/geo/seg_01_tphcm_bxmd_real_geo.json` 100% untouched for Stages 1-4,
and writes:
  - `_staging/geo/satellite/seg_01_esri_z17_z5_ngatuvungtau_ql1a.jpg` (real Esri z17 mosaic)
  - `_staging/geo/seg_01_km05_real_geo.json` (real OSM ways, roundabout/flyover geometry,
    real 30m DEM heights along s=4,200..5,450m + expanded DEM grid covering full 0..5.5 km!)
"""

import io
import json
import math
import os
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from PIL import Image

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
STAGING_GEO_DIR = os.path.join(REPO_ROOT, "_staging", "geo")
SAT_DIR = os.path.join(STAGING_GEO_DIR, "satellite")
DEM_CACHE_DIR = os.path.join(STAGING_GEO_DIR, "dem_cache")

ORIGIN_LAT = 10.8794
ORIGIN_LON = 106.8143
USER_AGENT = "BusSimulatorVietNam-MapPipeline/0.2.1 (ADR-0008-Rev5.2)"

ESRI_SAT_URL = (
    "https://server.arcgisonline.com/ArcGIS/rest/services/"
    "World_Imagery/MapServer/tile/{z}/{y}/{x}"
)
TERRARIUM_URL = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png"
OVERPASS_ENDPOINTS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://lz4.overpass-api.de/api/interpreter",
]


def latlon_to_tile_float(lat_deg: float, lon_deg: float, z: int) -> tuple[float, float]:
    lat_rad = math.radians(lat_deg)
    n = 2.0 ** z
    x = (lon_deg + 180.0) / 360.0 * n
    y = (1.0 - math.asinh(math.tan(lat_rad)) / math.pi) / 2.0 * n
    return x, y


def latlon_to_metric(lat: float, lon: float) -> tuple[float, float]:
    r_earth = 6378137.0
    d_lat = math.radians(lat - ORIGIN_LAT)
    d_lon = math.radians(lon - ORIGIN_LON)
    cos_lat = math.cos(math.radians(ORIGIN_LAT))
    return round(d_lon * r_earth * cos_lat, 3), round(-d_lat * r_earth, 3)


def metric_to_latlon(x_m: float, z_m: float) -> tuple[float, float]:
    r_earth = 6378137.0
    cos_lat = math.cos(math.radians(ORIGIN_LAT))
    lat = ORIGIN_LAT + math.degrees(-z_m / r_earth)
    lon = ORIGIN_LON + math.degrees(x_m / (r_earth * cos_lat))
    return round(lat, 6), round(lon, 6)


class TerrariumDemSampler:
    def __init__(self, zoom: int = 14) -> None:
        self.zoom = zoom
        self._tiles: dict[tuple[int, int], np.ndarray] = {}
        os.makedirs(DEM_CACHE_DIR, exist_ok=True)

    def _load_tile(self, tx: int, ty: int) -> np.ndarray:
        key = (tx, ty)
        if key in self._tiles:
            return self._tiles[key]
        cpath = os.path.join(DEM_CACHE_DIR, f"terrarium_z{self.zoom}_{tx}_{ty}.png")
        if os.path.isfile(cpath):
            img = Image.open(cpath).convert("RGB")
        else:
            url = TERRARIUM_URL.format(z=self.zoom, x=tx, y=ty)
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=25) as resp:
                raw = resp.read()
            with open(cpath, "wb") as f:
                f.write(raw)
            img = Image.open(io.BytesIO(raw)).convert("RGB")
        arr = np.asarray(img, dtype=np.float64)
        elev = (arr[:, :, 0] * 256.0 + arr[:, :, 1] + arr[:, :, 2] / 256.0) - 32768.0
        self._tiles[key] = elev
        return elev

    def sample(self, lat: float, lon: float) -> float:
        fx, fy = latlon_to_tile_float(lat, lon, self.zoom)
        tx, ty = int(math.floor(fx)), int(math.floor(fy))
        elev = self._load_tile(tx, ty)
        px, py = (fx - tx) * 256.0, (fy - ty) * 256.0
        x0, y0 = max(0, min(255, int(math.floor(px)))), max(0, min(255, int(math.floor(py))))
        x1, y1 = min(255, x0 + 1), min(255, y0 + 1)
        wx, wy = max(0.0, min(1.0, px - x0)), max(0.0, min(1.0, py - y0))
        val = (
            (elev[y0, x0] * (1.0 - wx) + elev[y0, x1] * wx) * (1.0 - wy)
            + (elev[y1, x0] * (1.0 - wx) + elev[y1, x1] * wx) * wy
        )
        return round(float(val), 2)


def download_esri_z17_mosaic(out_path: str, lat_c: float, lon_c: float, hlat: float, hlon: float) -> dict:
    os.makedirs(SAT_DIR, exist_ok=True)
    z = 17
    x0, y1 = latlon_to_tile_float(lat_c - hlat, lon_c - hlon, z)
    x1, y0 = latlon_to_tile_float(lat_c + hlat, lon_c + hlon, z)
    tx0, tx1 = int(math.floor(x0)), int(math.floor(x1))
    ty0, ty1 = int(math.floor(y0)), int(math.floor(y1))
    coords = [(tx, ty) for ty in range(ty0, ty1 + 1) for tx in range(tx0, tx1 + 1)]

    def fetch_one(pair: tuple[int, int]) -> tuple[int, int, Image.Image]:
        tx, ty = pair
        cpath = os.path.join(SAT_DIR, f"esri_z{z}_{tx}_{ty}.jpg")
        if os.path.isfile(cpath):
            return tx, ty, Image.open(cpath).convert("RGB")
        url = ESRI_SAT_URL.format(z=z, x=tx, y=ty)
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=25) as resp:
            raw = resp.read()
        with open(cpath, "wb") as f:
            f.write(raw)
        return tx, ty, Image.open(io.BytesIO(raw)).convert("RGB")

    mosaic = Image.new("RGB", ((tx1 - tx0 + 1) * 256, (ty1 - ty0 + 1) * 256))
    with ThreadPoolExecutor(max_workers=8) as ex:
        for tx, ty, tile in ex.map(fetch_one, coords):
            mosaic.paste(tile, ((tx - tx0) * 256, (ty - ty0) * 256))
    mosaic.save(out_path, quality=92)
    return {
        "file": os.path.basename(out_path),
        "zoom": z,
        "tiles": len(coords),
        "size_px": [mosaic.width, mosaic.height],
        "tx_range": [tx0, tx1],
        "ty_range": [ty0, ty1],
    }


def fetch_km05_overpass(cache_path: str) -> dict:
    if os.path.isfile(cache_path):
        with open(cache_path, "r", encoding="utf-8") as f:
            return json.load(f)
    s, w, n, e = 10.8960, 106.8400, 10.9165, 106.8660
    query = f"""
[out:json][timeout:45];
(
  way["highway"~"^(trunk|primary|secondary|tertiary|trunk_link|primary_link|secondary_link)$"]({s},{w},{n},{e});
  node["amenity"="fuel"]({s},{w},{n},{e});
  way["amenity"="fuel"]({s},{w},{n},{e});
  node["highway"="traffic_signals"]({s},{w},{n},{e});
);
out body;
>;
out skel qt;
""".strip()
    data = urllib.parse.urlencode({"data": query}).encode("utf-8")
    last_err = None
    for ep in OVERPASS_ENDPOINTS:
        try:
            req = urllib.request.Request(
                ep,
                data=data,
                headers={"User-Agent": USER_AGENT, "Content-Type": "application/x-www-form-urlencoded"},
            )
            with urllib.request.urlopen(req, timeout=50) as resp:
                obj = json.loads(resp.read().decode("utf-8"))
            with open(cache_path, "w", encoding="utf-8") as f:
                json.dump(obj, f)
            return obj
        except Exception as exc:
            last_err = exc
    raise RuntimeError(f"Overpass fetch failed across all endpoints: {last_err}")


def main() -> None:
    sat_out = os.path.join(SAT_DIR, "seg_01_esri_z17_z5_ngatuvungtau_ql1a.jpg")
    sat_info = download_esri_z17_mosaic(sat_out, 10.9055, 106.8515, 0.0060, 0.0080)
    print(f"[SAT] Saved {sat_out}: {sat_info}")

    ov_cache = os.path.join(STAGING_GEO_DIR, "overpass_km05_ngatuvungtau.json")
    ov = fetch_km05_overpass(ov_cache)
    nodes = {el["id"]: (el["lat"], el["lon"]) for el in ov.get("elements", []) if el.get("type") == "node"}
    ways = [el for el in ov.get("elements", []) if el.get("type") == "way"]
    print(f"[OSM] Loaded {len(nodes)} nodes, {len(ways)} ways in Km 4.2-5.5 Nga Tu Vung Tau / QL.1A bbox")

    # Inspect key junctions: roundabouts, bridges/flyovers, QL.1A, QL.51, Le Van Duyet
    roundabouts = []
    bridges = []
    ql1_ways = []
    fuel_pois = []
    for el in ov.get("elements", []):
        tags = el.get("tags", {})
        if el.get("type") == "node" and tags.get("amenity") == "fuel":
            x, z = latlon_to_metric(el["lat"], el["lon"])
            fuel_pois.append({"name": tags.get("name", ""), "lat": el["lat"], "lon": el["lon"], "x": x, "z": z})
    for w in ways:
        tags = w.get("tags", {})
        pts = [nodes[nid] for nid in w.get("nodes", []) if nid in nodes]
        if not pts:
            continue
        if tags.get("junction") == "roundabout":
            lats = [p[0] for p in pts]
            lons = [p[1] for p in pts]
            clat, clon = sum(lats) / len(lats), sum(lons) / len(lons)
            cx, cz = latlon_to_metric(clat, clon)
            rads = [math.hypot(latlon_to_metric(p[0], p[1])[0] - cx, latlon_to_metric(p[0], p[1])[1] - cz) for p in pts]
            roundabouts.append({
                "id": w["id"], "name": tags.get("name", ""),
                "center_lat": round(clat, 6), "center_lon": round(clon, 6),
                "cx": cx, "cz": cz, "radius_m": round(sum(rads) / len(rads), 2),
                "n_pts": len(pts),
            })
        if tags.get("bridge") in ("yes", "viaduct"):
            p0, p1 = pts[0], pts[-1]
            x0, z0 = latlon_to_metric(*p0)
            x1, z1 = latlon_to_metric(*p1)
            length = round(math.hypot(x1 - x0, z1 - z0), 1)
            if length >= 40.0 and p0[1] >= 106.842:
                bridges.append({
                    "id": w["id"], "name": tags.get("name", ""), "ref": tags.get("ref", ""),
                    "start": [round(p0[0], 6), round(p0[1], 6), x0, z0],
                    "end": [round(p1[0], 6), round(p1[1], 6), x1, z1],
                    "len_m": length, "layer": tags.get("layer", ""),
                })
        ref = tags.get("ref", "")
        name = tags.get("name", "")
        if "QL.1" in ref or "Xa lộ Hà Nội" in name or "Quốc lộ 1" in name or "Võ Nguyên Giáp" in name or "Lê Văn Duyệt" in name or "QL.51" in ref:
            p0, p1 = pts[0], pts[-1]
            x0, z0 = latlon_to_metric(*p0)
            x1, z1 = latlon_to_metric(*p1)
            ql1_ways.append({
                "id": w["id"], "name": name, "ref": ref, "hw": tags.get("highway", ""),
                "bridge": tags.get("bridge", ""), "oneway": tags.get("oneway", ""),
                "p0": [round(p0[0], 6), round(p0[1], 6), round(x0, 1), round(z0, 1)],
                "p1": [round(p1[0], 6), round(p1[1], 6), round(x1, 1), round(z1, 1)],
                "pts_latlon": [[round(p[0], 6), round(p[1], 6)] for p in pts],
            })

    print(f"[ROUNDABOUTS] {len(roundabouts)}:")
    for rb in roundabouts:
        print(" ", rb)
    print(f"[BRIDGES >= 40m East of 106.842] {len(bridges)}:")
    for br in bridges:
        print(" ", br)
    print(f"[FUEL POIS] {len(fuel_pois)}:")
    for fp in fuel_pois[:10]:
        print(" ", fp)

    # Sample real 30m DEM along extended corridor grid covering full seg_01 (x: -1016.664..5400, z: -3800..1046.403)
    dem = TerrariumDemSampler(zoom=14)
    # Build high-res DEM grid covering exact Stage 1-4 + Stage 5 extended bbox
    # Preserve exact same cell spacing (~65 m) with expanded nx=100, nz=82!
    x_min, x_max = -1016.664, 5400.0
    z_min, z_max = -3850.0, 1046.403
    nx, nz = 100, 82
    rows_s_to_n = []
    emin, emax = 1e9, -1e9
    for iz in range(nz):
        z = z_max - (z_max - z_min) * (iz / float(nz - 1))
        row = []
        for ix in range(nx):
            x = x_min + (x_max - x_min) * (ix / float(nx - 1))
            lat, lon = metric_to_latlon(x, z)
            h = dem.sample(lat, lon)
            if h < emin:
                emin = h
            if h > emax:
                emax = h
            row.append(h)
        rows_s_to_n.append(row)

    # Print sample DEM profile along real ENE -> QL.1A trajectory from Km 4.20 to Km 5.30
    print("[DEM] Real 30m DEM elevation along East Bank -> Nga Tu Vung Tau -> QL.1A/KCN Bien Hoa:")
    # Start from Stage 4 connector_out: pos = [2986.17, 9.20, -2574.84], fwd = [0.9336, -0.3584]
    cx, cz = 2986.17, -2574.84
    tx, tz = 0.9336, -0.3584
    for ds in range(0, 1150, 100):
        px, pz = cx + tx * ds, cz + tz * ds
        lat, lon = metric_to_latlon(px, pz)
        h = dem.sample(lat, lon)
        print(f"  s={4200 + ds:4d}m | xz=({px:7.1f}, {pz:8.1f}) | gps=({lat:.6f}, {lon:.6f}) | DEM={h:5.2f}m")

    out_json = os.path.join(STAGING_GEO_DIR, "seg_01_km05_real_geo.json")
    payload = {
        "segment_id": "seg_01_tphcm_bxmd_km05",
        "origin_gps": {"lat": ORIGIN_LAT, "lon": ORIGIN_LON, "elev_m": 22.85},
        "satellite_z5": sat_info,
        "roundabouts": roundabouts,
        "bridges": bridges,
        "fuel_pois": fuel_pois,
        "ql1_ways": ql1_ways,
        "bbox_metric_xz": {"x_min": x_min, "x_max": x_max, "z_min": z_min, "z_max": z_max},
        "dem_grid": {
            "nx": nx,
            "nz": nz,
            "elev_min_m": round(emin, 2),
            "elev_max_m": round(emax, 2),
            "rows_s_to_n": rows_s_to_n,
        },
    }
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(payload, f)
    print(f"[OK] Wrote {out_json} ({os.path.getsize(out_json)/1024:.1f} KB, DEM {emin:.2f}..{emax:.2f} m)")


if __name__ == "__main__":
    main()
