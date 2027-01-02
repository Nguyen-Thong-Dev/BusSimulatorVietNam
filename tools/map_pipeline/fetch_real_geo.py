#!/usr/bin/env python3
"""Real-World Vietnam Geospatial Ingestion Pipeline (ADR-0008 Rev 6.0).

Fetches authentic OpenStreetMap road networks (full +-180 m side-roads, alleys,
service roads, barriers, landuse/natural), bridges, rivers, POIs, and corridor
buildings via Overpass API, paired with AWS Terrarium 30m DEM elevation tiles
and multi-source Belt 1/2 building footprints (OSM + Overture + Microsoft ML).

Outputs metric Godot-ready JSON packets (`schema_version = 2`) into gitignored
`_staging/geo/` (X = East m, Y = Elevation m, Z = South m so -Z is North) for
Segment Blueprints, Metric Orthophotos, and RoadBuilder/DemTerrainMesher baking.
"""

from __future__ import annotations

import argparse
import heapq
import io
import json
import math
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from typing import Any

import numpy as np
from PIL import Image

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from scouting_v6 import (  # noqa: E402
    FOOTPRINTS_CACHE_DIR,
    STAGING_GEO_DIR,
    build_polyline_arrays,
    latlon_to_metric,
    latlon_to_tile_float,
    metric_to_latlon,
    project_point_to_polyline,
    sanitize_geo_label,
)
from scouting_v6.building_footprints import (  # noqa: E402
    extract_corridor_building_footprints,
)

DEM_CACHE_DIR = os.path.join(STAGING_GEO_DIR, "dem_cache")

OVERPASS_ENDPOINTS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://lz4.overpass-api.de/api/interpreter",
]
TERRARIUM_URL = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png"
USER_AGENT = "BusSimulatorVietNam-MapPipeline/0.2.6 (ADR-0008-Rev6)"

# Presets for rt01_saigon_dalat modular segments (lat_min, lon_min, lat_max, lon_max)
SEGMENT_PRESETS: dict[str, dict[str, Any]] = {
    "seg_01_tphcm_bxmd": {
        "title": "Seg 01: Ben xe Mien Dong Moi -> Xa Lo Ha Noi -> Cau Song Dong Nai",
        "route_id": "rt01_saigon_dalat",
        "bbox": [10.8700, 106.8050, 10.9080, 106.8580],
        # Anchor: Ben xe Mien Dong Moi (501 Hoang Huu Nam, TP. Thu Duc)
        "origin_lat": 10.8794,
        "origin_lon": 106.8143,
        "connector_in": None,
        # Corridor tracing targets: Ben xe Mien Dong Moi -> Xa Lo Ha Noi -> Cau Dong Nai East Bank (~4.55 km)
        "trace_start": [10.8794, 106.8143],
        "trace_end": [10.8992, 106.8458],
        "river_water_y_m": 1.8,
        "bridge_clearance_m": 9.8,
        "dem_zoom": 14,
        "vista_margin_deg": 0.025,
    },
    "seg_02_bienhoa_daugay_km01": {
        "title": "Seg 02 Km 01: QL.1A KCN Bien Hoa 1 & 2 (Duong 2A / 3A, s=5200..6200m)",
        "route_id": "rt01_saigon_dalat",
        "bbox": [10.9055, 106.8485, 10.9200, 106.8630],
        # Same route origin as seg_01 for seamless world-space stitching
        "origin_lat": 10.8794,
        "origin_lon": 106.8143,
        "connector_in": {
            "node_id": "n_ml_5200",
            "s_m": 5200.0,
            "pos": [3762.94, 9.2, -3189.51],
            "yaw_rad": -0.8116,
        },
        # Exact real GPS of seg_01 Stop 46 (n_ml_5200 past KCN Bien Hoa gateway) -> ~1.03 km NE along QL.1A
        "trace_start": [10.90860, 106.85150],
        "trace_end": [10.91516, 106.85816],
        "river_water_y_m": 1.8,
        "bridge_clearance_m": 9.8,
        "dem_zoom": 14,
        "vista_margin_deg": 0.020,
    },
    "seg_02_bienhoa_daugay_km02": {
        "title": "Seg 02 Km 02: QL.1A KCN Bien Hoa 1 & 2 -> Nga Tu Bon Nuoc (s=6200..8000m)",
        "route_id": "rt01_saigon_dalat",
        "bbox": [10.9125, 106.8550, 10.9315, 106.8725],
        # Same route origin as seg_01 / seg_02_km01 for seamless world-space stitching
        "origin_lat": 10.8794,
        "origin_lon": 106.8143,
        "connector_in": {
            "node_id": "n_ml_6200",
            "s_m": 6200.0,
            "pos": [4488.34, 12.6, -3877.91],
            "yaw_rad": -0.8116,
        },
        # Exact GPS of seg_02 Km 01 end (n_ml_6200) -> ~1.83 km NE through Nga Tu Bon Nuoc (10.92725, 106.86800) -> N toward Tam Hiep
        "trace_start": [10.91516, 106.85816],
        "trace_end": [10.92845, 106.86807],
        "river_water_y_m": 1.8,
        "bridge_clearance_m": 9.8,
        "dem_zoom": 14,
        "vista_margin_deg": 0.020,
    },
    "seg_02b_tamhiep_daugiay_km03": {
        "title": "Seg 02b Km 03: QL.1A Nga Tu Bon Nuoc -> Ham Chui & Vong Xoay Tam Hiep (s=8000..9650m)",
        "route_id": "rt01_saigon_dalat",
        "bbox": [10.9265, 106.8635, 10.9465, 106.8745],
        # Same route origin as seg_01 / seg_02 for seamless world-space stitching
        "origin_lat": 10.8794,
        "origin_lon": 106.8143,
        "connector_in": {
            "node_id": "n_ml_8000",
            "s_m": 8000.0,
            "pos": [5611.784, 16.2, -5244.295],
            "yaw_rad": -0.2117,
        },
        # Exact GPS of seg_02 Km 02 end (n_ml_8000) -> ~1.65 km N/NE through Ham Chui & Vong Xoay Tam Hiep (10.93987, 106.86804) -> North exit toward Amata
        "trace_start": [10.92845, 106.86807],
        "trace_end": [10.94340, 106.86995],
        "river_water_y_m": 1.8,
        "bridge_clearance_m": 9.8,
        "dem_zoom": 14,
        "vista_margin_deg": 0.020,
    },
    "seg_02b_tamhiep_daugiay_km04": {
        "title": "Seg 02b Km 04: QL.1A Cau Suoi Linh -> Nga Tu Amata (KCN Amata) -> Cua ngo Ho Nai (s=9650..11200m)",
        "route_id": "rt01_saigon_dalat",
        "bbox": [10.9415, 106.8655, 10.9585, 106.8850],
        # Same route origin as seg_01 / seg_02 / seg_02b_km03 for seamless world-space stitching
        "origin_lat": 10.8794,
        "origin_lon": 106.8143,
        "connector_in": {
            "node_id": "n_ml_9650",
            "s_m": 9650.0,
            "pos": [5892.731, 14.6, -6870.078],
            "yaw_rad": -0.1507,
        },
        # Exact GPS of seg_02b Km 03 end (n_ml_9650) -> ~1.55 km NE through Nga Tu Amata (10.95000, 106.87389) -> Cua ngo Ho Nai
        "trace_start": [10.94336, 106.868463],
        "trace_end": [10.95350, 106.87800],
        "river_water_y_m": 1.8,
        "bridge_clearance_m": 9.8,
        "dem_zoom": 14,
        "vista_margin_deg": 0.020,
    },
    "seg_02b_tamhiep_daugiay_km05": {
        "title": "Seg 02b Km 05: QL.1A Trang Bom / BOT -> 2-Level Nga Tu Dau Giay -> QL.20 North (s=11250..13000m)",
        "route_id": "rt01_saigon_dalat",
        "bbox": [10.9360, 107.1305, 10.9525, 107.1465],
        # Same route origin as seg_01 / seg_02 / seg_02b for world-space catalog consistency
        "origin_lat": 10.8794,
        "origin_lon": 106.8143,
        "connector_in": {
            "node_id": "n_ml_11250",
            "s_m": 11250.0,
            "pos": [6801.66, 27.0, -8142.425],
            "yaw_rad": -0.8689,
        },
        # Selective-compression Stage A real-world trace: QL.1A West approach -> 2-level Nga Tu Dau Giay (10.941446, 107.139795) -> QL.20 North toward Da Lat (~1.72 km)
        "trace_start": [10.94280, 107.13250],
        "trace_end": [10.94950, 107.14150],
        "river_water_y_m": 1.8,
        "bridge_clearance_m": 9.8,
        "dem_zoom": 14,
        "vista_margin_deg": 0.020,
    },
    "seg_03_ql20_langa_km01": {
        "title": "Seg 03 Km 01: QL.20 Dau Giay North -> Rung Cao Su -> Pho Cho Kiem Tan (s=13000..14380m)",
        "route_id": "rt01_saigon_dalat",
        "bbox": [11.0295, 107.1670, 11.0495, 107.1810],
        # Same route origin as seg_01 / seg_02 / seg_02b for world-space catalog consistency
        "origin_lat": 10.8794,
        "origin_lon": 106.8143,
        "connector_in": {
            "node_id": "n_ml_13000",
            "s_m": 13000.0,
            "pos": [7840.203, 39.0, -8986.945],
            "yaw_rad": 0.245,
        },
        # Selective-compression Stage A real-world trace along QL.20 Gia Kiem / Pho Cho Kiem Tan (way 68738834, ~1.47 km NNW)
        "trace_start": [11.03300, 107.17420],
        "trace_end": [11.04620, 107.17220],
        "river_water_y_m": 1.8,
        "bridge_clearance_m": 9.8,
        "dem_zoom": 14,
        "vista_margin_deg": 0.020,
    },
    "seg_03_ql20_langa_km02": {
        "title": "Seg 03 Km 02: QL.20 Thung lung & Cau La Nga (309m) + Lang be Ho Tri An (s=14380..15900m)",
        "route_id": "rt01_saigon_dalat",
        "bbox": [11.1510, 107.2560, 11.1670, 107.2790],
        # Same route origin as seg_01 / seg_02 / seg_02b / seg_03_km01 for world-space catalog consistency
        "origin_lat": 10.8794,
        "origin_lon": 106.8143,
        "connector_in": {
            "node_id": "n_ml_14380",
            "s_m": 14380.0,
            "pos": [7749.188, 59.0, -10354.232],
            "yaw_rad": 0.1,
        },
        # Real-world QL.20 trace: West hill / Cho La Nga -> Cau La Nga (way 727386664, 309m) & Lang be Ho Tri An -> North bank (~1.55 km)
        "trace_start": [11.15980, 107.26020],
        "trace_end": [11.15890, 107.27420],
        "river_water_y_m": 34.0,
        "bridge_clearance_m": 11.5,
        "dem_zoom": 14,
        "vista_margin_deg": 0.020,
    },
    "seg_03_ql20_langa_km03": {
        "title": "Seg 03 Km 03: QL.20 Da Ba Chong & TT. Dinh Quan (s=15900..17520m)",
        "route_id": "rt01_saigon_dalat",
        "bbox": [11.1815, 107.3405, 11.2040, 107.3600],
        # Same route origin as seg_01 / seg_02 / seg_02b / seg_03_km01..02 for world-space catalog consistency
        "origin_lat": 10.8794,
        "origin_lon": 106.8143,
        "connector_in": {
            "node_id": "n_ml_15900",
            "s_m": 15900.0,
            "pos": [8181.071, 54.0, -11799.301],
            "yaw_rad": -0.22,
        },
        # Real-world QL.20 trace: South granite-hill approach -> Da Ba Chong (11.19079, 107.34840) -> Cho & TT. Dinh Quan -> NE exit (~1.62 km)
        "trace_start": [11.18650, 107.34590],
        "trace_end": [11.19840, 107.35420],
        "river_water_y_m": 34.0,
        "bridge_clearance_m": 10.0,
        "dem_zoom": 14,
        "vista_margin_deg": 0.020,
    },
    "seg_04_tanphu_madagui_km01": {
        "title": "Seg 04 Km 01: QL.20 Vuon Trai Cay Tan Phu -> Ben Xe & Cho TT. Tan Phu -> Nga Ba Ta Lai / Cat Tien (s=17520..19100m)",
        "route_id": "rt01_saigon_dalat",
        "bbox": [11.2545, 107.4145, 11.2750, 107.4385],
        # Same route origin as seg_01..seg_03 for world-space catalog consistency
        "origin_lat": 10.8794,
        "origin_lon": 106.8143,
        "connector_in": {
            "node_id": "n_ml_17520",
            "s_m": 17520.0,
            "pos": [8800.391, 63.8, -13290.694],
            "yaw_rad": -0.46,
        },
        # Real-world QL.20 trace: SW Tan Phu orchards -> Ben xe & Cho Tan Phu (11.2645, 107.4265) -> Nga ba Ta Lai DT.774B (11.26563, 107.42811) -> NE avenue (~1.58 km)
        "trace_start": [11.26050, 107.42050],
        "trace_end": [11.26800, 107.43220],
        "river_water_y_m": 34.0,
        "bridge_clearance_m": 10.0,
        "dem_zoom": 14,
        "vista_margin_deg": 0.020,
    },
    "seg_04_tanphu_madagui_km02": {
        "title": "Seg 04 Km 02: QL.20 Ranh Gioi Lam Dong -> Cau Da Huoai -> Nga Ba DT.721 & Rung Sinh Thai / Tram Dung Chan Madagui (s=19100..20700m)",
        "route_id": "rt01_saigon_dalat",
        "bbox": [11.3700, 107.5220, 11.3925, 107.5460],
        # Same route origin as seg_01..seg_04_km01 for world-space catalog consistency
        "origin_lat": 10.8794,
        "origin_lon": 106.8143,
        "connector_in": {
            "node_id": "n_ml_19100",
            "s_m": 19100.0,
            "pos": [9701.636, 68.5, -14578.556],
            "yaw_rad": -0.755,
        },
        # Real-world QL.20 trace: Lam Dong border forest gateway -> Cau Da Huoai (way 838405522, 11.37776, 107.52863) -> Nga ba DT.721 & Madagui Fuel/Rest Stop -> foot of Deo Chuoi approach (~1.60 km)
        "trace_start": [11.37560, 107.52840],
        "trace_end": [11.38540, 107.53820],
        "river_water_y_m": 62.0,
        "bridge_clearance_m": 10.5,
        "dem_zoom": 14,
        "vista_margin_deg": 0.020,
    },
    "seg_04_tanphu_madagui_km03": {
        "title": "Seg 04 Km 03: QL.20 Deo Chuoi (Chan Deo -> Cua Tay Ao -> Dinh Deo Chuoi 350m -> Cua Ngo Da M'ri, s=20760..22960m)",
        "route_id": "rt01_saigon_dalat",
        "bbox": [11.3860, 107.5430, 11.4045, 107.5700],
        # Same route origin as seg_01..seg_04_km02 for world-space catalog consistency
        "origin_lat": 10.8794,
        "origin_lon": 106.8143,
        "connector_in": {
            "node_id": "n_ml_20760",
            "s_m": 20760.0,
            "pos": [10932.836, 78.5, -15672.803],
            "yaw_rad": -1.025,
        },
        # Real-world QL.20 trace along OSM way 245940980 (Deo Chuoi): Foot (11.39080, 107.54720) -> winding S-curves & hairpins -> Summit (11.39764, 107.56461) -> North crest (11.39920, 107.56510) (~2.45 km)
        "trace_start": [11.39080, 107.54720],
        "trace_end": [11.39920, 107.56510],
        "river_water_y_m": 62.0,
        "bridge_clearance_m": 10.5,
        "dem_zoom": 14,
        "vista_margin_deg": 0.020,
    },
    "seg_05_deo_baoloc_km01": {
        "title": "Seg 05 Km 01: QL.20 TT. Da M'ri -> Cau Da M'Re -> Chan Deo Bao Loc (s=22920..24500m)",
        "route_id": "rt01_saigon_dalat",
        "bbox": [11.4145, 107.6700, 11.4335, 107.6960],
        # Same route origin as seg_01..seg_04 for world-space catalog consistency
        "origin_lat": 10.8794,
        "origin_lon": 106.8143,
        "connector_in": {
            "node_id": "n_ml_22920",
            "s_m": 22920.0,
            "pos": [11992.345, 235.5, -16922.212],
            "yaw_rad": -0.676,
        },
        # Real-world QL.20 trace: TT. Da M'ri Fuel & town strip (11.41916, 107.67601) -> Cau Da M'Re (11.42426, 107.68402) -> Chan Deo Bao Loc climb entry (11.42656, 107.69102) (~1.87 km)
        "trace_start": [11.41916, 107.67601],
        "trace_end": [11.42656, 107.69102],
        "river_water_y_m": 218.0,
        "bridge_clearance_m": 9.5,
        "dem_zoom": 14,
        "vista_margin_deg": 0.025,
    },
}

# Backward-compatible alias for earlier v0.2.6 pilot preset name
SEGMENT_PRESETS["seg_02_ct01_daugay_km01"] = dict(SEGMENT_PRESETS["seg_02_bienhoa_daugay_km01"])

ALL_HIGHWAY_REGEX = (
    "^(motorway|trunk|primary|secondary|tertiary|residential|unclassified|"
    "living_street|service|track|motorway_link|trunk_link|primary_link|"
    "secondary_link|tertiary_link)$"
)


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
    return 2.0 * r * math.asin(min(1.0, math.sqrt(a)))


class TerrariumDemSampler:
    """Downloads, caches, and bilinearly interpolates AWS Terrarium 30m DEM tiles."""

    def __init__(self, zoom: int = 14) -> None:
        self.zoom = zoom
        self._tiles: dict[tuple[int, int], np.ndarray] = {}
        os.makedirs(DEM_CACHE_DIR, exist_ok=True)

    def _load_tile(self, tx: int, ty: int) -> np.ndarray:
        key = (tx, ty)
        if key in self._tiles:
            return self._tiles[key]
        cache_path = os.path.join(DEM_CACHE_DIR, f"terrarium_z{self.zoom}_{tx}_{ty}.png")
        if os.path.isfile(cache_path):
            img = Image.open(cache_path).convert("RGB")
        else:
            url = TERRARIUM_URL.format(z=self.zoom, x=tx, y=ty)
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=25) as resp:
                raw = resp.read()
            with open(cache_path, "wb") as f:
                f.write(raw)
            img = Image.open(io.BytesIO(raw)).convert("RGB")
        arr = np.asarray(img, dtype=np.float64)
        elev = (arr[:, :, 0] * 256.0 + arr[:, :, 1] + arr[:, :, 2] / 256.0) - 32768.0
        self._tiles[key] = elev
        return elev

    def prefetch_bbox(self, lat_min: float, lon_min: float, lat_max: float, lon_max: float) -> int:
        x0, y1 = latlon_to_tile_float(lat_min, lon_min, self.zoom)
        x1, y0 = latlon_to_tile_float(lat_max, lon_max, self.zoom)
        tx_min, tx_max = int(math.floor(x0)), int(math.floor(x1))
        ty_min, ty_max = int(math.floor(y0)), int(math.floor(y1))
        count = 0
        for tx in range(tx_min, tx_max + 1):
            for ty in range(ty_min, ty_max + 1):
                self._load_tile(tx, ty)
                count += 1
        return count

    def sample(self, lat: float, lon: float) -> float:
        fx, fy = latlon_to_tile_float(lat, lon, self.zoom)
        tx = int(math.floor(fx))
        ty = int(math.floor(fy))
        elev = self._load_tile(tx, ty)
        px = (fx - tx) * 256.0
        py = (fy - ty) * 256.0
        x0 = max(0, min(255, int(math.floor(px))))
        y0 = max(0, min(255, int(math.floor(py))))
        x1 = min(255, x0 + 1)
        y1 = min(255, y0 + 1)
        wx = max(0.0, min(1.0, px - x0))
        wy = max(0.0, min(1.0, py - y0))
        v00 = elev[y0, x0]
        v10 = elev[y0, x1]
        v01 = elev[y1, x0]
        v11 = elev[y1, x1]
        val = (v00 * (1.0 - wx) + v10 * wx) * (1.0 - wy) + (v01 * (1.0 - wx) + v11 * wx) * wy
        return round(float(val), 2)


def fetch_overpass(bbox: list[float], cache_path: str, force: bool = False) -> dict[str, Any]:
    if not force and os.path.isfile(cache_path):
        with open(cache_path, "r", encoding="utf-8") as f:
            return json.load(f)

    s, w, n, e = bbox
    query = f"""
[out:json][timeout:60];
(
  way["highway"~"{ALL_HIGHWAY_REGEX}"]({s},{w},{n},{e});
  way["barrier"~"^(wall|fence)$"]({s},{w},{n},{e});
  way["landuse"]({s},{w},{n},{e});
  relation["landuse"]({s},{w},{n},{e});
  way["natural"]({s},{w},{n},{e});
  relation["natural"="water"]({s},{w},{n},{e});
  way["waterway"~"^(river|riverbank|canal|stream)$"]({s},{w},{n},{e});
  node["amenity"~"^(fuel|bus_station)$"]({s},{w},{n},{e});
  way["amenity"~"^(fuel|bus_station)$"]({s},{w},{n},{e});
  way["building"]({s},{w},{n},{e});
  node["highway"="traffic_signals"]({s},{w},{n},{e});
  node["place"]({s},{w},{n},{e});
);
out body;
>;
out skel qt;
""".strip()

    data = urllib.parse.urlencode({"data": query}).encode("utf-8")
    last_err = None
    for endpoint in OVERPASS_ENDPOINTS:
        try:
            req = urllib.request.Request(
                endpoint,
                data=data,
                headers={"User-Agent": USER_AGENT, "Content-Type": "application/x-www-form-urlencoded"},
            )
            with urllib.request.urlopen(req, timeout=65) as resp:
                raw = resp.read().decode("utf-8")
            parsed = json.loads(raw)
            os.makedirs(os.path.dirname(cache_path), exist_ok=True)
            with open(cache_path, "w", encoding="utf-8") as f:
                json.dump(parsed, f, ensure_ascii=False)
            return parsed
        except Exception as exc:
            last_err = f"{endpoint}: {exc}"
            time.sleep(1.0)
    raise RuntimeError(f"All Overpass endpoints failed. Last error: {last_err}")


def _parse_int_tag(raw: Any, default: int = 0) -> int:
    if raw is None or str(raw).strip() == "":
        return default
    try:
        return int(round(float(str(raw).split(";")[0].strip())))
    except ValueError:
        return default


def _parse_float_tag(raw: Any, default: float = 0.0) -> float:
    if raw is None or str(raw).strip() == "":
        return default
    try:
        cleaned = str(raw).replace("m", "").split(";")[0].strip()
        return float(cleaned)
    except ValueError:
        return default


def _is_truthy_tag(val: Any) -> bool:
    return str(val or "").strip().lower() in ("yes", "1", "true", "viaduct", "both")


def extract_shortest_arterial_path(
    nodes_by_id: dict[int, dict[str, Any]],
    ways: list[dict[str, Any]],
    start_latlon: list[float],
    end_latlon: list[float],
) -> tuple[list[int], list[dict[str, Any]]]:
    """Dijkstra trace along trunk/primary/secondary/link OSM road graph from start to end."""
    allowed_hw = {
        "motorway", "trunk", "primary", "secondary",
        "motorway_link", "trunk_link", "primary_link", "secondary_link",
    }
    adj: dict[int, list[tuple[int, float, dict[str, Any]]]] = defaultdict(list)
    road_nodes: set[int] = set()

    for w in ways:
        tags = w.get("tags", {})
        hw = tags.get("highway", "")
        if hw not in allowed_hw:
            continue
        nds = w.get("nodes", [])
        weight_mul = 0.80 if hw in ("trunk", "motorway") else (0.95 if hw == "primary" else 1.28)
        oneway = tags.get("oneway", "")
        for i in range(len(nds) - 1):
            u, v = nds[i], nds[i + 1]
            if u not in nodes_by_id or v not in nodes_by_id:
                continue
            nu, nv = nodes_by_id[u], nodes_by_id[v]
            dist = haversine_m(nu["lat"], nu["lon"], nv["lat"], nv["lon"])
            cost = dist * weight_mul
            road_nodes.add(u)
            road_nodes.add(v)
            edge_meta = {
                "way_id": w["id"],
                "highway": hw,
                "name": sanitize_geo_label(tags.get("name", ""), ""),
                "ref": tags.get("ref", ""),
                "lanes": tags.get("lanes", ""),
                "bridge": _is_truthy_tag(tags.get("bridge", "")),
                "layer": _parse_int_tag(tags.get("layer", 0), 0),
                "embankment": _is_truthy_tag(tags.get("embankment", "")),
                "cutting": _is_truthy_tag(tags.get("cutting", "")),
                "maxspeed": tags.get("maxspeed", ""),
                "dist_m": dist,
            }
            adj[u].append((v, cost, edge_meta))
            if oneway not in ("yes", "1", "true"):
                adj[v].append((u, cost, edge_meta))

    # Compute target forward vector (east, north) so oneway dual carriageways pick forward lane
    cos_m = math.cos(math.radians(0.5 * (start_latlon[0] + end_latlon[0])))
    fwd_e = (end_latlon[1] - start_latlon[1]) * cos_m
    fwd_n = end_latlon[0] - start_latlon[0]
    fwd_len = max(1e-9, math.hypot(fwd_e, fwd_n))
    fwd_e /= fwd_len
    fwd_n /= fwd_len

    def nearest_directed_edge(lat: float, lon: float) -> tuple[int, int]:
        """Find best directed edge (u -> v) closest to (lat, lon) aligned with forward travel.
        Prefers trunk/motorway edges within 320m so nearby secondary streets never hijack a highway trace.
        """
        trunk_cands: list[tuple[float, tuple[int, int]]] = []
        all_cands: list[tuple[float, tuple[int, int]]] = []
        for u, edges in adj.items():
            nu = nodes_by_id[u]
            for v, _c, meta in edges:
                nv = nodes_by_id[v]
                ux = (nu["lon"] - lon) * cos_m * 111320.0
                uy = (nu["lat"] - lat) * 111320.0
                vx = (nv["lon"] - lon) * cos_m * 111320.0
                vy = (nv["lat"] - lat) * 111320.0
                dx, dy = vx - ux, vy - uy
                l2 = dx * dx + dy * dy
                if l2 < 1.0:
                    continue
                t = max(0.0, min(1.0, -(ux * dx + uy * dy) / l2))
                px, py = ux + dx * t, uy + dy * t
                dist_m = math.hypot(px, py)
                seg_l = math.sqrt(l2)
                dot = (dx / seg_l) * fwd_e + (dy / seg_l) * fwd_n
                hw = meta.get("highway", "")
                dir_pen = 0.0 if dot >= 0.30 else (120.0 if dot >= -0.05 else 350.0)
                hw_pen = 0.0 if hw in ("trunk", "motorway") else (40.0 if hw == "primary" else 140.0)
                score = dist_m + dir_pen + hw_pen
                all_cands.append((score, (u, v)))
                if hw in ("trunk", "motorway") and dist_m <= 320.0 and dot >= 0.30:
                    trunk_cands.append((dist_m, (u, v)))

        if trunk_cands:
            trunk_cands.sort(key=lambda it: it[0])
            return trunk_cands[0][1]
        if all_cands:
            all_cands.sort(key=lambda it: it[0])
            return all_cands[0][1]

        best_id, best_d = -1, 1e18
        for nid in road_nodes:
            n = nodes_by_id[nid]
            d = haversine_m(lat, lon, n["lat"], n["lon"])
            if d < best_d:
                best_d = d
                best_id = nid
        return best_id, best_id

    su, sv = nearest_directed_edge(start_latlon[0], start_latlon[1])
    tu, tv = nearest_directed_edge(end_latlon[0], end_latlon[1])
    s_id = su
    t_id = tv
    if s_id < 0 or t_id < 0:
        return [], []

    def _run_dijkstra(src: int, dst: int, allow_reverse: bool = False) -> tuple[list[int], list[dict[str, Any]]]:
        local_adj = adj
        if allow_reverse:
            local_adj = defaultdict(list)
            for u, edges in adj.items():
                for v, c, m in edges:
                    local_adj[u].append((v, c, m))
                    local_adj[v].append((u, c * 1.15, m))
        pq = [(0.0, src)]
        dist_map = {src: 0.0}
        parent: dict[int, tuple[int, dict[str, Any]]] = {}
        while pq:
            d_cur, u = heapq.heappop(pq)
            if u == dst:
                break
            if d_cur > dist_map.get(u, 1e18):
                continue
            for v, w_cost, meta in local_adj[u]:
                nd = d_cur + w_cost
                if nd < dist_map.get(v, 1e18):
                    dist_map[v] = nd
                    parent[v] = (u, meta)
                    heapq.heappush(pq, (nd, v))
        if dst not in parent:
            return [], []
        nseq = [dst]
        eseq = []
        cur = dst
        while cur != src:
            p, meta = parent[cur]
            eseq.append(meta)
            nseq.append(p)
            cur = p
        nseq.reverse()
        eseq.reverse()
        return nseq, eseq

    node_seq, edge_seq = _run_dijkstra(s_id, t_id, allow_reverse=False)
    # Guard against oneway opposite-carriageway snap causing huge U-turn detour
    # (compare against max(straight, graph_straight) so long straight OSM edges before clipping are not falsely rejected)
    straight = haversine_m(start_latlon[0], start_latlon[1], end_latlon[0], end_latlon[1])
    graph_straight = haversine_m(
        nodes_by_id[s_id]["lat"], nodes_by_id[s_id]["lon"],
        nodes_by_id[t_id]["lat"], nodes_by_id[t_id]["lon"],
    )
    detour_ref = max(straight, graph_straight)
    traced_len = sum(e["dist_m"] for e in edge_seq)
    if not node_seq or (straight > 150.0 and traced_len > detour_ref * 1.55):
        # Try nearest nodes within 65m of start/end on forward carriageway
        near_starts = sorted(
            [nid for nid in road_nodes if haversine_m(start_latlon[0], start_latlon[1], nodes_by_id[nid]["lat"], nodes_by_id[nid]["lon"]) <= 65.0],
            key=lambda nid: haversine_m(start_latlon[0], start_latlon[1], nodes_by_id[nid]["lat"], nodes_by_id[nid]["lon"]),
        )[:6]
        near_ends = sorted(
            [nid for nid in road_nodes if haversine_m(end_latlon[0], end_latlon[1], nodes_by_id[nid]["lat"], nodes_by_id[nid]["lon"]) <= 65.0],
            key=lambda nid: haversine_m(end_latlon[0], end_latlon[1], nodes_by_id[nid]["lat"], nodes_by_id[nid]["lon"]),
        )[:6]
        best_pair: tuple[float, list[int], list[dict[str, Any]]] = (
            traced_len if node_seq else 1e18,
            node_seq,
            edge_seq,
        )
        for ns in near_starts:
            for ne in near_ends:
                if ns == ne:
                    continue
                nseq2, eseq2 = _run_dijkstra(ns, ne, allow_reverse=False)
                if nseq2:
                    tl = sum(e["dist_m"] for e in eseq2)
                    if tl < best_pair[0]:
                        best_pair = (tl, nseq2, eseq2)
        if best_pair[1] and best_pair[0] <= straight * 1.55:
            node_seq, edge_seq = best_pair[1], best_pair[2]
        elif not node_seq:
            node_seq, edge_seq = _run_dijkstra(s_id, t_id, allow_reverse=True)
    return node_seq, edge_seq


def densify_mainline_points(
    pts: list[dict[str, Any]],
    dem: TerrariumDemSampler,
    orig_lat: float,
    orig_lon: float,
    max_step_m: float = 22.0,
    s_offset_m: float = 0.0,
) -> list[dict[str, Any]]:
    """Subdivides long OSM edges into <= max_step_m stations preserving metadata and DEM."""
    if len(pts) < 2:
        return pts
    out: list[dict[str, Any]] = []
    s_accum = 0.0
    for i in range(len(pts) - 1):
        a = pts[i]
        b = pts[i + 1]
        seg_len = math.hypot(b["x"] - a["x"], b["z"] - a["z"])
        steps = max(1, int(math.ceil(seg_len / max_step_m)))
        for k in range(steps):
            t = k / float(steps)
            lat = a["lat"] + (b["lat"] - a["lat"]) * t
            lon = a["lon"] + (b["lon"] - a["lon"]) * t
            x, z = latlon_to_metric(lat, lon, orig_lat, orig_lon)
            y = dem.sample(lat, lon)
            if out:
                s_accum += math.hypot(x - out[-1]["x"], z - out[-1]["z"])
            out.append({
                "osm_node_id": a["osm_node_id"] if k == 0 else -1,
                "lat": round(lat, 6),
                "lon": round(lon, 6),
                "x": x,
                "y": y,
                "z": z,
                "s_m": round(s_offset_m + s_accum, 2),
                "s_local_m": round(s_accum, 2),
                "highway": a["highway"],
                "name": a["name"],
                "ref": a["ref"],
                "lanes": a["lanes"],
                "bridge": a["bridge"],
                "layer": a.get("layer", 0),
                "embankment": a.get("embankment", False),
                "cutting": a.get("cutting", False),
            })
    last = dict(pts[-1])
    if out:
        s_accum += math.hypot(last["x"] - out[-1]["x"], last["z"] - out[-1]["z"])
    last["s_m"] = round(s_offset_m + s_accum, 2)
    last["s_local_m"] = round(s_accum, 2)
    out.append(last)
    return out


def condition_road_elevation(
    pts: list[dict[str, Any]],
    river_water_y: float = 1.8,
    bridge_deck_clearance_m: float = 9.8,
    connector_in: dict[str, Any] | None = None,
) -> None:
    """Applies civil-engineering vertical conditioning to raw 30m DEM + OSM elevation tags:
    1. Clamps terrain radar dips above datum floor (river_water_y + 1.2m on land).
    2. Applies OSM embankment (+0.75m) / cutting (-0.65m) vertical hints prior to smoothing.
    3. Gaussian-smooths raw DEM noise along arc-length (sigma = 95m).
    4. Reconstructs bridge approach ramps & parabolic deck crown over OSM bridge/layer>=1 spans.
    5. Locks start elevation seamlessly onto connector_in['pos'][1] over first 65m if present.
    """
    n = len(pts)
    if n < 3:
        return
    for p in pts:
        p["y_raw_dem"] = p["y"]

    land_floor = river_water_y + 1.2
    raw_clean: list[float] = []
    for p in pts:
        v = max(land_floor, float(p["y_raw_dem"]))
        if p.get("embankment"):
            v += 0.75
        elif p.get("cutting"):
            v = max(land_floor, v - 0.65)
        raw_clean.append(v)

    sigma_m = 95.0
    smoothed = [0.0] * n
    for i in range(n):
        si = pts[i]["s_m"]
        w_sum = 0.0
        v_sum = 0.0
        for j in range(n):
            if pts[j]["bridge"] or int(pts[j].get("layer", 0)) >= 1:
                continue
            ds = pts[j]["s_m"] - si
            if abs(ds) > sigma_m * 3.0:
                continue
            w = math.exp(-0.5 * (ds / sigma_m) ** 2)
            w_sum += w
            v_sum += w * raw_clean[j]
        smoothed[i] = v_sum / w_sum if w_sum > 1e-6 else raw_clean[i]

    min_deck_y = river_water_y + bridge_deck_clearance_m
    i = 0
    while i < n:
        if not (pts[i]["bridge"] or int(pts[i].get("layer", 0)) >= 1):
            i += 1
            continue
        b0 = i
        while i < n and (pts[i]["bridge"] or int(pts[i].get("layer", 0)) >= 1):
            i += 1
        b1 = i - 1
        s0 = pts[b0]["s_m"]
        s1 = pts[b1]["s_m"]
        span = max(1.0, s1 - s0)
        y_a = max(smoothed[max(0, b0 - 1)], min_deck_y - 1.5)
        y_b = max(smoothed[min(n - 1, b1 + 1)], min_deck_y - 1.5)
        crown_y = max(min_deck_y + 1.8, max(y_a, y_b) + 1.6)

        ramp_len = 240.0
        for k in range(n):
            sk = pts[k]["s_m"]
            if s0 <= sk <= s1:
                u = (sk - s0) / span
                base_lin = y_a * (1.0 - u) + y_b * u
                arch = 4.0 * u * (1.0 - u) * max(0.0, crown_y - 0.5 * (y_a + y_b))
                smoothed[k] = base_lin + arch
            elif (s0 - ramp_len) <= sk < s0:
                t = (sk - (s0 - ramp_len)) / ramp_len
                st = t * t * (3.0 - 2.0 * t)
                smoothed[k] = smoothed[k] * (1.0 - st) + y_a * st
            elif s1 < sk <= (s1 + ramp_len):
                t = 1.0 - (sk - s1) / ramp_len
                st = t * t * (3.0 - 2.0 * t)
                smoothed[k] = smoothed[k] * (1.0 - st) + y_b * st

    # Seamless vertical lock onto connector_in['pos'][1] over first 65m
    if connector_in and isinstance(connector_in.get("pos"), list) and len(connector_in["pos"]) >= 2:
        y_lock = float(connector_in["pos"][1])
        dy0 = y_lock - smoothed[0]
        s_start = float(pts[0]["s_m"])
        blend_len = 65.0
        for k in range(n):
            ds = float(pts[k]["s_m"]) - s_start
            if ds <= blend_len:
                t = max(0.0, min(1.0, ds / blend_len))
                w = 1.0 - (t * t * (3.0 - 2.0 * t))
                smoothed[k] += dy0 * w
        smoothed[0] = y_lock

    for idx in range(n):
        pts[idx]["y"] = round(smoothed[idx], 3)


def stitch_water_relations(
    osm_elements: list[dict[str, Any]],
    nodes_by_id: dict[int, dict[str, Any]],
    ways_by_id: dict[int, dict[str, Any]],
    orig_lat: float,
    orig_lon: float,
) -> list[dict[str, Any]]:
    """Assembles OSM natural=water / waterway=riverbank multipolygon relations into closed rings."""
    polygons = []
    for el in osm_elements:
        if el.get("type") != "relation":
            continue
        tags = el.get("tags", {})
        if tags.get("natural") != "water" and tags.get("waterway") not in ("riverbank", "river"):
            continue
        outer_chains = []
        for mem in el.get("members", []):
            if mem.get("type") == "way" and mem.get("role", "outer") in ("outer", ""):
                w = ways_by_id.get(mem["ref"])
                if w and len(w.get("nodes", [])) >= 2:
                    outer_chains.append(list(w["nodes"]))
        while outer_chains:
            ring = outer_chains.pop(0)
            changed = True
            while changed and ring[0] != ring[-1]:
                changed = False
                for idx, ch in enumerate(outer_chains):
                    if ch[0] == ring[-1]:
                        ring.extend(ch[1:])
                        outer_chains.pop(idx)
                        changed = True
                        break
                    if ch[-1] == ring[-1]:
                        ring.extend(list(reversed(ch[:-1])))
                        outer_chains.pop(idx)
                        changed = True
                        break
                    if ch[-1] == ring[0]:
                        ring = ch[:-1] + ring
                        outer_chains.pop(idx)
                        changed = True
                        break
                    if ch[0] == ring[0]:
                        ring = list(reversed(ch[1:])) + ring
                        outer_chains.pop(idx)
                        changed = True
                        break
            coords = []
            for nid in ring:
                if nid in nodes_by_id:
                    n = nodes_by_id[nid]
                    x, z = latlon_to_metric(n["lat"], n["lon"], orig_lat, orig_lon)
                    coords.append([x, z])
            if len(coords) >= 4:
                polygons.append({
                    "id": el["id"],
                    "name": sanitize_geo_label(tags.get("name", ""), "Waterway"),
                    "kind": "water_multipolygon",
                    "closed": ring[0] == ring[-1],
                    "xz": coords,
                })
    return polygons


def classify_side_road(
    highway: str,
    lanes_raw: Any,
    width_raw: Any,
    surface: str,
    min_abs_lat_m: float,
) -> tuple[str, bool]:
    """Return (scenic_kind, drivable_candidate) for a corridor side-road."""
    hw = (highway or "").lower()
    lanes = _parse_int_tag(lanes_raw, 0)
    width = _parse_float_tag(width_raw, 0.0)
    surf = (surface or "").lower()

    if hw in ("motorway", "trunk", "primary", "motorway_link", "trunk_link", "primary_link") or lanes >= 4 or width >= 12.0:
        scenic_kind = "arterial_4lane"
    elif hw in ("secondary", "tertiary", "secondary_link", "tertiary_link") or (
        hw == "unclassified" and surf in ("asphalt", "paved", "")
    ):
        scenic_kind = "collector_asphalt"
    elif hw in ("residential", "living_street") or (
        hw in ("unclassified", "service") and surf in ("concrete", "paving_stones", "sett")
    ):
        scenic_kind = "alley_concrete"
    else:
        scenic_kind = "service_track"

    drivable_hw = {
        "motorway", "trunk", "primary", "secondary", "tertiary",
        "motorway_link", "trunk_link", "primary_link", "secondary_link", "tertiary_link",
        "residential", "unclassified",
    }
    drivable_candidate = bool(
        min_abs_lat_m <= 24.0 and (hw in drivable_hw or (hw == "service" and width >= 6.0))
    )
    return scenic_kind, drivable_candidate


def extract_side_roads_and_barriers(
    ways: list[dict[str, Any]],
    nodes_by_id: dict[int, dict[str, Any]],
    mainline_pts: list[dict[str, Any]],
    mainline_way_ids: set[int],
    dem: TerrariumDemSampler,
    orig_lat: float,
    orig_lon: float,
    corridor_half_width_m: float = 180.0,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    """Extract all OSM side-roads and barriers within +-corridor_half_width_m with vertical profile lock."""
    pts_xz, s_arr, y_arr = build_polyline_arrays(mainline_pts)
    s_min_clip = float(s_arr[0]) - 60.0
    s_max_clip = float(s_arr[-1]) + 60.0

    side_roads_full: list[dict[str, Any]] = []
    barriers_full: list[dict[str, Any]] = []
    embankment_ways: list[dict[str, Any]] = []
    cutting_ways: list[dict[str, Any]] = []
    layered_ways: list[dict[str, Any]] = []

    snapped_joins = 0
    max_join_dy_m = 0.0

    for w in ways:
        tags = w.get("tags", {})
        nds = w.get("nodes", [])
        ll_pts = [
            (float(nodes_by_id[nid]["lat"]), float(nodes_by_id[nid]["lon"]))
            for nid in nds
            if nid in nodes_by_id
        ]
        if len(ll_pts) < 2:
            continue

        hw = str(tags.get("highway", "")).strip()
        barrier = str(tags.get("barrier", "")).strip()
        if not hw and barrier not in ("wall", "fence"):
            continue

        verts_xz: list[list[float]] = []
        verts_slat: list[list[float]] = []
        verts_ydem: list[float] = []
        verts_ymain: list[float] = []
        verts_dist: list[float] = []
        intersects = False

        for lat, lon in ll_pts:
            x, z = latlon_to_metric(lat, lon, orig_lat, orig_lon)
            s_v, lat_v, y_m_v, dist_v = project_point_to_polyline(x, z, pts_xz, s_arr, y_arr)
            y_d = dem.sample(lat, lon)
            verts_xz.append([x, z])
            verts_slat.append([round(s_v, 2), round(lat_v, 2)])
            verts_ydem.append(y_d)
            verts_ymain.append(y_m_v)
            verts_dist.append(dist_v)
            if dist_v <= corridor_half_width_m and abs(lat_v) <= corridor_half_width_m and s_min_clip <= s_v <= s_max_clip:
                intersects = True

        if not intersects:
            continue

        s_vals = [p[0] for p in verts_slat]
        abs_lats = [abs(p[1]) for p in verts_slat]
        min_abs_lat = min(abs_lats)

        if barrier in ("wall", "fence") and not hw:
            barriers_full.append({
                "id": w["id"],
                "barrier": barrier,
                "material": str(tags.get("material", "")),
                "height": str(tags.get("height", "")),
                "s_min_m": round(min(s_vals), 1),
                "s_max_m": round(max(s_vals), 1),
                "min_abs_lat_m": round(min_abs_lat, 1),
                "points_xz": verts_xz,
                "points_slat": verts_slat,
                "points_xyz": [
                    [verts_xz[i][0], verts_ydem[i], verts_xz[i][1]] for i in range(len(verts_xz))
                ],
            })
            continue

        # Record OSM elevation-related tags on ALL corridor highway ways
        is_bridge = _is_truthy_tag(tags.get("bridge", ""))
        layer_i = _parse_int_tag(tags.get("layer", 0), 0)
        is_embank = _is_truthy_tag(tags.get("embankment", ""))
        is_cut = _is_truthy_tag(tags.get("cutting", ""))
        if is_embank:
            embankment_ways.append({"way_id": w["id"], "highway": hw, "s_min_m": round(min(s_vals), 1)})
        if is_cut:
            cutting_ways.append({"way_id": w["id"], "highway": hw, "s_min_m": round(min(s_vals), 1)})
        if layer_i != 0:
            layered_ways.append({"way_id": w["id"], "highway": hw, "layer": layer_i, "bridge": is_bridge})

        if w["id"] in mainline_way_ids:
            continue

        # Vertical profile lock for side-road vertices:
        # Snap every at-grade vertex touching mainline (<= 18 m) onto mainline y_main
        # with smooth 0..40 m Hermite distance ramp along the side-road polyline!
        nv = len(verts_xz)
        arc_s = [0.0] * nv
        for i in range(1, nv):
            arc_s[i] = arc_s[i - 1] + math.hypot(
                verts_xz[i][0] - verts_xz[i - 1][0], verts_xz[i][1] - verts_xz[i - 1][1]
            )

        y_init = list(verts_ydem)
        if is_bridge and layer_i >= 1:
            y_init = [round(yv + 5.5, 3) for yv in y_init]
        elif is_embank:
            y_init = [round(yv + 0.75, 3) for yv in y_init]
        elif is_cut:
            y_init = [round(yv - 0.65, 3) for yv in y_init]

        at_grade = (not is_bridge) and (layer_i == 0)
        anchor_indices = [i for i in range(nv) if at_grade and verts_dist[i] <= 18.0]

        y_locked = list(y_init)
        snapped = False
        way_join_dy: float | None = None
        snap_point_xz: list[float] | None = None

        if anchor_indices:
            snapped = True
            # Choose closest anchor to mainline for summary snap marker
            best_anchor = min(anchor_indices, key=lambda idx: verts_dist[idx])
            snap_point_xz = verts_xz[best_anchor]

            anchor_dys = {idx: verts_ymain[idx] - y_init[idx] for idx in anchor_indices}
            ramp_m = 40.0
            for i in range(nv):
                if i in anchor_dys:
                    y_locked[i] = round(verts_ymain[i], 3)
                else:
                    # Find nearest anchor along side-road arc length
                    nearest_a = min(anchor_indices, key=lambda a: abs(arc_s[i] - arc_s[a]))
                    d_arc = abs(arc_s[i] - arc_s[nearest_a])
                    if d_arc < ramp_m:
                        t = d_arc / ramp_m
                        w_smooth = 1.0 - (t * t * (3.0 - 2.0 * t))
                        y_locked[i] = round(y_init[i] + anchor_dys[nearest_a] * w_smooth, 3)

            # Verify exact join_dy_m at every snapped junction anchor
            join_errors = [abs(y_locked[idx] - round(verts_ymain[idx], 3)) for idx in anchor_indices]
            way_join_dy = round(max(join_errors), 4)
            snapped_joins += 1
            if way_join_dy > max_join_dy_m:
                max_join_dy_m = way_join_dy

        scenic_kind, drivable_cand = classify_side_road(
            hw, tags.get("lanes", ""), tags.get("width", ""), str(tags.get("surface", "")), min_abs_lat
        )

        side_roads_full.append({
            "id": w["id"],
            "highway": hw,
            "name": sanitize_geo_label(tags.get("name", ""), ""),
            "ref": str(tags.get("ref", "")),
            "lanes": str(tags.get("lanes", "")),
            "width": str(tags.get("width", "")),
            "surface": str(tags.get("surface", "")),
            "oneway": str(tags.get("oneway", "")),
            "junction": str(tags.get("junction", "")),
            "bridge": is_bridge,
            "layer": layer_i,
            "embankment": is_embank,
            "cutting": is_cut,
            "maxspeed": str(tags.get("maxspeed", "")),
            "scenic_kind": scenic_kind,
            "drivable_candidate": drivable_cand,
            "s_min_m": round(min(s_vals), 1),
            "s_max_m": round(max(s_vals), 1),
            "min_abs_lat_m": round(min_abs_lat, 1),
            "length_m": round(arc_s[-1], 1),
            "snapped_to_mainline": snapped,
            "join_dy_m": way_join_dy,
            "snap_point_xz": snap_point_xz,
            "points_xz": verts_xz,
            "points_slat": verts_slat,
            "points_y_dem": verts_ydem,
            "points_xyz": [
                [verts_xz[i][0], y_locked[i], verts_xz[i][1]] for i in range(nv)
            ],
        })

    side_roads_full.sort(key=lambda r: (r["s_min_m"], r["min_abs_lat_m"]))
    barriers_full.sort(key=lambda b: (b["s_min_m"], b["min_abs_lat_m"]))

    vlock_extra = {
        "embankment_ways": embankment_ways,
        "cutting_ways": cutting_ways,
        "layered_ways": layered_ways,
        "snapped_side_road_joins": snapped_joins,
        "max_join_dy_m": round(max_join_dy_m, 4),
    }
    return side_roads_full, barriers_full, vlock_extra


def compute_curvature_and_grades(pts: list[dict[str, Any]]) -> dict[str, Any]:
    """Computes total length, min horizontal turn radius, elevation bounds, and max grade."""
    if len(pts) < 3:
        return {}
    total_s = pts[-1]["s_m"] - pts[0]["s_m"]
    elevs = [p["y"] for p in pts]
    max_grade_pct = 0.0
    max_grade_s = pts[0]["s_m"]
    min_radius_m = 99999.0
    min_radius_s = pts[0]["s_m"]

    for i in range(len(pts) - 1):
        j = i + 1
        while j < len(pts) - 1 and (pts[j]["s_m"] - pts[i]["s_m"]) < 50.0:
            j += 1
        ds = pts[j]["s_m"] - pts[i]["s_m"]
        if ds >= 35.0:
            grade = abs((pts[j]["y"] - pts[i]["y"]) / ds) * 100.0
            if grade > max_grade_pct:
                max_grade_pct = grade
                max_grade_s = pts[i]["s_m"]

    for i in range(1, len(pts) - 1):
        i0 = i
        while i0 > 0 and (pts[i]["s_m"] - pts[i0]["s_m"]) < 30.0:
            i0 -= 1
        i1 = i
        while i1 < len(pts) - 1 and (pts[i1]["s_m"] - pts[i]["s_m"]) < 30.0:
            i1 += 1
        if i0 == i or i1 == i:
            continue
        ax, az = pts[i0]["x"], pts[i0]["z"]
        bx, bz = pts[i]["x"], pts[i]["z"]
        cx, cz = pts[i1]["x"], pts[i1]["z"]
        ab = math.hypot(bx - ax, bz - az)
        bc = math.hypot(cx - bx, cz - bz)
        ca = math.hypot(ax - cx, az - cz)
        area2 = abs((bx - ax) * (cz - az) - (cx - ax) * (bz - az))
        if area2 > 1e-3 and ab > 15.0 and bc > 15.0:
            radius = (ab * bc * ca) / (2.0 * area2)
            if 12.0 <= radius < min_radius_m:
                min_radius_m = radius
                min_radius_s = pts[i]["s_m"]

    return {
        "total_length_m": round(total_s, 1),
        "s_start_m": round(pts[0]["s_m"], 1),
        "s_end_m": round(pts[-1]["s_m"], 1),
        "elev_min_m": round(min(elevs), 2),
        "elev_max_m": round(max(elevs), 2),
        "elev_start_m": round(elevs[0], 2),
        "elev_end_m": round(elevs[-1], 2),
        "max_grade_pct_50m": round(max_grade_pct, 2),
        "max_grade_at_s_m": round(max_grade_s, 1),
        "min_turn_radius_m": round(min_radius_m, 1) if min_radius_m < 90000.0 else None,
        "min_turn_radius_at_s_m": round(min_radius_s, 1),
    }


def _parse_csv_floats(raw: str, expected: int, flag_name: str) -> list[float]:
    parts = [p.strip() for p in raw.split(",") if p.strip()]
    if len(parts) != expected:
        raise ValueError(f"{flag_name} expects {expected} comma-separated floats, got: {raw!r}")
    return [float(p) for p in parts]


def run_segment_ingestion(
    seg_id: str,
    force_osm: bool = False,
    km_tag: str = "",
    bbox_override: list[float] | None = None,
    origin_override: list[float] | None = None,
    trace_start_override: list[float] | None = None,
    trace_end_override: list[float] | None = None,
    corridor_half_width_m: float = 180.0,
) -> str:
    if seg_id in SEGMENT_PRESETS:
        cfg = dict(SEGMENT_PRESETS[seg_id])
    else:
        if not (bbox_override and origin_override and trace_start_override and trace_end_override):
            raise ValueError(
                f"Unknown segment preset '{seg_id}'. Known presets: {list(SEGMENT_PRESETS.keys())}. "
                "Provide --bbox, --origin, --trace-start, and --trace-end for custom segments."
            )
        cfg = {
            "title": f"Custom Segment: {seg_id}",
            "route_id": "rt01_saigon_dalat",
            "bbox": bbox_override,
            "origin_lat": origin_override[0],
            "origin_lon": origin_override[1],
            "connector_in": None,
            "trace_start": trace_start_override,
            "trace_end": trace_end_override,
            "river_water_y_m": 1.8,
            "bridge_clearance_m": 9.8,
            "dem_zoom": 14,
            "vista_margin_deg": 0.020,
        }

    if bbox_override:
        cfg["bbox"] = bbox_override
    if origin_override:
        cfg["origin_lat"], cfg["origin_lon"] = origin_override[0], origin_override[1]
    if trace_start_override:
        cfg["trace_start"] = trace_start_override
    if trace_end_override:
        cfg["trace_end"] = trace_end_override

    bbox = cfg["bbox"]
    orig_lat, orig_lon = float(cfg["origin_lat"]), float(cfg["origin_lon"])
    connector_in = cfg.get("connector_in")
    s_offset_m = float(connector_in["s_m"]) if isinstance(connector_in, dict) and "s_m" in connector_in else 0.0

    os.makedirs(STAGING_GEO_DIR, exist_ok=True)
    osm_cache = os.path.join(STAGING_GEO_DIR, f"{seg_id}_osm_raw.json")
    print(f"[GEO] Fetching OSM Overpass data for {seg_id} bbox={bbox} ...", flush=True)
    osm = fetch_overpass(bbox, osm_cache, force=force_osm)

    nodes_by_id: dict[int, dict[str, Any]] = {}
    ways: list[dict[str, Any]] = []
    ways_by_id: dict[int, dict[str, Any]] = {}
    poi_nodes: list[dict[str, Any]] = []
    for el in osm.get("elements", []):
        et = el.get("type")
        if et == "node":
            nodes_by_id[el["id"]] = el
            if "tags" in el:
                poi_nodes.append(el)
        elif et == "way":
            ways.append(el)
            ways_by_id[el["id"]] = el
    print(f"[GEO] OSM elements: {len(nodes_by_id)} nodes, {len(ways)} ways, {len(poi_nodes)} tagged nodes", flush=True)

    # Prefetch real AWS Terrarium DEM tiles (bbox + vista margin)
    dem = TerrariumDemSampler(zoom=int(cfg.get("dem_zoom", 14)))
    margin = float(cfg.get("vista_margin_deg", 0.02))
    tile_count = dem.prefetch_bbox(bbox[0] - margin, bbox[1] - margin, bbox[2] + margin, bbox[3] + margin)
    print(f"[GEO] Real AWS Terrarium DEM z={dem.zoom} tiles ready: {tile_count}", flush=True)

    # Trace mainline arterial road
    node_seq, edge_seq = extract_shortest_arterial_path(
        nodes_by_id, ways, cfg["trace_start"], cfg["trace_end"]
    )
    mainline_way_ids = {int(e["way_id"]) for e in edge_seq if "way_id" in e}

    mainline_pts: list[dict[str, Any]] = []
    s_accum = 0.0
    for idx, nid in enumerate(node_seq):
        n = nodes_by_id[nid]
        x, z = latlon_to_metric(n["lat"], n["lon"], orig_lat, orig_lon)
        y = dem.sample(n["lat"], n["lon"])
        if idx > 0:
            prev = mainline_pts[-1]
            s_accum += math.hypot(x - prev["x"], z - prev["z"])
        edge_info = edge_seq[idx] if idx < len(edge_seq) else (edge_seq[-1] if edge_seq else {})
        mainline_pts.append({
            "osm_node_id": nid,
            "lat": round(n["lat"], 6),
            "lon": round(n["lon"], 6),
            "x": x,
            "y": y,
            "z": z,
            "s_m": round(s_offset_m + s_accum, 2),
            "s_local_m": round(s_accum, 2),
            "highway": edge_info.get("highway", ""),
            "name": edge_info.get("name", ""),
            "ref": edge_info.get("ref", ""),
            "lanes": edge_info.get("lanes", ""),
            "bridge": bool(edge_info.get("bridge", False)),
            "layer": int(edge_info.get("layer", 0)),
            "embankment": bool(edge_info.get("embankment", False)),
            "cutting": bool(edge_info.get("cutting", False)),
        })

    # Densify long OSM edges first, then clip cleanly to orthogonal projections of trace_start & trace_end
    mainline_pts = densify_mainline_points(
        mainline_pts, dem, orig_lat, orig_lon, max_step_m=15.0, s_offset_m=0.0
    )

    if len(mainline_pts) >= 3:
        ts_x, ts_z = latlon_to_metric(cfg["trace_start"][0], cfg["trace_start"][1], orig_lat, orig_lon)
        te_x, te_z = latlon_to_metric(cfg["trace_end"][0], cfg["trace_end"][1], orig_lat, orig_lon)
        i_start = min(
            range(len(mainline_pts)),
            key=lambda i: (mainline_pts[i]["x"] - ts_x) ** 2 + (mainline_pts[i]["z"] - ts_z) ** 2,
        )
        i_end = min(
            range(len(mainline_pts)),
            key=lambda i: (mainline_pts[i]["x"] - te_x) ** 2 + (mainline_pts[i]["z"] - te_z) ** 2,
        )
        if i_end > i_start + 1:
            mainline_pts = mainline_pts[i_start : i_end + 1]

    # Record exact geographic offset between connector_in (game world) and true OSM mainline[0]
    connector_in_geo_offset_xz: list[float] | None = None
    connector_in_geo_dist_m: float | None = None
    if isinstance(connector_in, dict) and mainline_pts:
        cpos = connector_in.get("pos")
        if isinstance(cpos, list) and len(cpos) >= 3:
            cx0, cy0, cz0 = float(cpos[0]), float(cpos[1]), float(cpos[2])
            dx0 = round(mainline_pts[0]["x"] - cx0, 3)
            dz0 = round(mainline_pts[0]["z"] - cz0, 3)
            d0 = round(math.hypot(dx0, dz0), 2)
            connector_in_geo_offset_xz = [dx0, dz0]
            connector_in_geo_dist_m = d0
            # Only snap XZ directly onto connector_in if within 25 m (never cut diagonally across buildings!)
            if 0.5 < d0 <= 25.0:
                clat, clon = metric_to_latlon(cx0, cz0, orig_lat, orig_lon)
                anchor_pt = dict(mainline_pts[0])
                anchor_pt.update({
                    "osm_node_id": -1,
                    "lat": round(clat, 6),
                    "lon": round(clon, 6),
                    "x": round(cx0, 3),
                    "y": dem.sample(clat, clon),
                    "z": round(cz0, 3),
                })
                if d0 < 8.0:
                    mainline_pts[0] = anchor_pt
                else:
                    mainline_pts.insert(0, anchor_pt)

    # Recompute exact arc-length s_m (starting at s_offset_m) and s_local_m after clipping
    s_acc2 = 0.0
    for idx, p in enumerate(mainline_pts):
        if idx > 0:
            prev = mainline_pts[idx - 1]
            s_acc2 += math.hypot(p["x"] - prev["x"], p["z"] - prev["z"])
        p["s_m"] = round(s_offset_m + s_acc2, 2)
        p["s_local_m"] = round(s_acc2, 2)

    # Apply vertical profile lock conditioning (DEM + OSM bridge/layer/embankment/cutting + connector_in)
    condition_road_elevation(
        mainline_pts,
        river_water_y=float(cfg.get("river_water_y_m", 1.8)),
        bridge_deck_clearance_m=float(cfg.get("bridge_clearance_m", 9.8)),
        connector_in=connector_in if isinstance(connector_in, dict) else None,
    )

    # Detect contiguous bridge spans along mainline
    bridge_spans: list[dict[str, Any]] = []
    in_bridge = False
    b_start = 0
    for i, p in enumerate(mainline_pts):
        is_br = bool(p["bridge"] or int(p.get("layer", 0)) >= 1)
        if is_br and not in_bridge:
            in_bridge = True
            b_start = i
        elif not is_br and in_bridge:
            in_bridge = False
            b_end = i
            length = mainline_pts[b_end]["s_m"] - mainline_pts[b_start]["s_m"]
            if length >= 15.0:
                bridge_spans.append({
                    "name": mainline_pts[b_start].get("name") or "Bridge",
                    "s_start_m": mainline_pts[b_start]["s_m"],
                    "s_end_m": mainline_pts[b_end]["s_m"],
                    "length_m": round(length, 1),
                    "start_xz": [mainline_pts[b_start]["x"], mainline_pts[b_start]["z"]],
                    "end_xz": [mainline_pts[b_end]["x"], mainline_pts[b_end]["z"]],
                })
    if in_bridge and len(mainline_pts) > b_start + 1:
        length = mainline_pts[-1]["s_m"] - mainline_pts[b_start]["s_m"]
        if length >= 15.0:
            bridge_spans.append({
                "name": mainline_pts[b_start].get("name") or "Bridge",
                "s_start_m": mainline_pts[b_start]["s_m"],
                "s_end_m": mainline_pts[-1]["s_m"],
                "length_m": round(length, 1),
                "start_xz": [mainline_pts[b_start]["x"], mainline_pts[b_start]["z"]],
                "end_xz": [mainline_pts[-1]["x"], mainline_pts[-1]["z"]],
            })

    # Extract FULL OSM side-roads & barriers within +-corridor_half_width_m with Vertical Profile Lock
    side_roads_full, barriers_full, vlock_extra = extract_side_roads_and_barriers(
        ways,
        nodes_by_id,
        mainline_pts,
        mainline_way_ids,
        dem,
        orig_lat,
        orig_lon,
        corridor_half_width_m=corridor_half_width_m,
    )

    # Extract multi-source Belt 1 (0-40m) & Belt 2 (40-100m) building footprints
    print(f"[GEO] Extracting multi-source building footprints (OSM + Overture + Microsoft) ...", flush=True)
    building_footprints = extract_corridor_building_footprints(
        osm.get("elements", []),
        nodes_by_id,
        bbox,
        orig_lat,
        orig_lon,
        mainline_pts,
        belt1_max_m=40.0,
        belt2_max_m=100.0,
        cache_dir=FOOTPRINTS_CACHE_DIR,
    )

    # Legacy-compatible secondary structures + landuse_features for ground_surface_classifier
    pts_xz, s_arr, _y_arr = build_polyline_arrays(mainline_pts)
    roads_summary: list[dict[str, Any]] = []
    water_ways = stitch_water_relations(osm.get("elements", []), nodes_by_id, ways_by_id, orig_lat, orig_lon)
    landuse_features: list[dict[str, Any]] = []
    fuel_pois: list[dict[str, Any]] = []
    bus_stations: list[dict[str, Any]] = []
    corridor_buildings: list[dict[str, Any]] = []

    def project_to_mainline(px: float, pz: float) -> tuple[float, float]:
        s_v, _lat_v, _y_v, d_v = project_point_to_polyline(px, pz, pts_xz, s_arr)
        return round(s_v, 1), round(d_v, 1)

    for el in poi_nodes:
        tags = el.get("tags", {})
        am = tags.get("amenity", "")
        if am in ("fuel", "bus_station"):
            x, z = latlon_to_metric(el["lat"], el["lon"], orig_lat, orig_lon)
            y = dem.sample(el["lat"], el["lon"])
            s_m, lat_d = project_to_mainline(x, z)
            fallback = "Fuel Station" if am == "fuel" else "Bus Station"
            item = {
                "osm_id": el["id"],
                "name": sanitize_geo_label(tags.get("name", ""), fallback),
                "brand": "",
                "lat": round(el["lat"], 6),
                "lon": round(el["lon"], 6),
                "x": x, "y": y, "z": z,
                "s_m": s_m, "dist_to_mainline_m": lat_d,
            }
            if am == "fuel":
                fuel_pois.append(item)
            else:
                bus_stations.append(item)

    for w in ways:
        tags = w.get("tags", {})
        nds = w.get("nodes", [])
        coords = []
        for nid in nds:
            if nid in nodes_by_id:
                n = nodes_by_id[nid]
                x, z = latlon_to_metric(n["lat"], n["lon"], orig_lat, orig_lon)
                coords.append([x, z])
        if len(coords) < 2:
            continue

        hw = tags.get("highway", "")
        if hw in ("motorway", "trunk", "primary", "secondary", "trunk_link", "primary_link"):
            roads_summary.append({
                "id": w["id"],
                "highway": hw,
                "name": sanitize_geo_label(tags.get("name", ""), ""),
                "bridge": _is_truthy_tag(tags.get("bridge", "")),
                "lanes": tags.get("lanes", ""),
                "xz": coords,
            })

        if tags.get("natural") == "water" or tags.get("waterway") in ("river", "riverbank", "canal"):
            water_ways.append({
                "id": w["id"],
                "name": sanitize_geo_label(tags.get("name", ""), "Waterway"),
                "kind": tags.get("waterway") or tags.get("natural", "water"),
                "xz": coords,
            })

        if ("landuse" in tags or "natural" in tags) and len(coords) >= 3:
            raw_k = str(tags.get("landuse") or tags.get("natural") or "").strip().lower()
            if raw_k:
                step = max(1, len(coords) // 32)
                landuse_features.append({
                    "id": w["id"],
                    "raw_kind": raw_k,
                    "group": (
                        "water"
                        if raw_k in ("water", "wetland", "basin", "reservoir")
                        else (
                            "industrial"
                            if raw_k in ("industrial", "port", "depot")
                            else (
                                "urban"
                                if raw_k in ("residential", "commercial", "retail", "construction")
                                else "green"
                            )
                        )
                    ),
                    "polygon_xz": coords[::step],
                })

        am = tags.get("amenity", "")
        if am in ("fuel", "bus_station"):
            cx = sum(c[0] for c in coords) / len(coords)
            cz = sum(c[1] for c in coords) / len(coords)
            lats = [nodes_by_id[nid]["lat"] for nid in nds if nid in nodes_by_id]
            lons = [nodes_by_id[nid]["lon"] for nid in nds if nid in nodes_by_id]
            clat, clon = sum(lats) / len(lats), sum(lons) / len(lons)
            y = dem.sample(clat, clon)
            s_m, lat_d = project_to_mainline(cx, cz)
            fallback = "Fuel Station" if am == "fuel" else "Bus Station"
            item = {
                "osm_id": w["id"],
                "name": sanitize_geo_label(tags.get("name", ""), fallback),
                "brand": "",
                "lat": round(clat, 6),
                "lon": round(clon, 6),
                "x": round(cx, 2), "y": y, "z": round(cz, 2),
                "s_m": s_m, "dist_to_mainline_m": lat_d,
                "footprint_xz": coords,
            }
            if am == "fuel":
                fuel_pois.append(item)
            else:
                bus_stations.append(item)

        if "building" in tags and len(coords) >= 3:
            cx = sum(c[0] for c in coords) / len(coords)
            cz = sum(c[1] for c in coords) / len(coords)
            s_m, lat_d = project_to_mainline(cx, cz)
            if lat_d <= 160.0:
                corridor_buildings.append({
                    "id": w["id"],
                    "kind": tags.get("building", "yes"),
                    "name": sanitize_geo_label(tags.get("name", ""), ""),
                    "levels": tags.get("building:levels", ""),
                    "cx": round(cx, 1), "cz": round(cz, 1),
                    "s_m": s_m, "dist_m": lat_d,
                    "footprint_xz": coords,
                })

    # Sample 2D Real DEM Grid across the segment bbox
    grid_nx, grid_nz = 90, 72
    s_lat, w_lon, n_lat, e_lon = bbox
    dem_grid = []
    dem_min_all, dem_max_all = 99999.0, -99999.0
    for iz in range(grid_nz):
        lat = s_lat + (n_lat - s_lat) * (iz / float(grid_nz - 1))
        row = []
        for ix in range(grid_nx):
            lon = w_lon + (e_lon - w_lon) * (ix / float(grid_nx - 1))
            ev = dem.sample(lat, lon)
            row.append(ev)
            if ev < dem_min_all:
                dem_min_all = ev
            if ev > dem_max_all:
                dem_max_all = ev
        dem_grid.append(row)

    metrics = compute_curvature_and_grades(mainline_pts)
    bbox_sw_xz = latlon_to_metric(s_lat, w_lon, orig_lat, orig_lon)
    bbox_ne_xz = latlon_to_metric(n_lat, e_lon, orig_lat, orig_lon)

    fuel_pois.sort(key=lambda item: item["dist_to_mainline_m"])
    bus_stations.sort(key=lambda item: item["dist_to_mainline_m"])

    vertical_profile_lock = {
        "dem_provider": f"AWS Mapzen/Copernicus Terrarium 30m DEM (zoom={dem.zoom})",
        "osm_elevation_tags_checked": True,
        "connector_in_y_locked": bool(isinstance(connector_in, dict)),
        "connector_in_geo_offset_xz": connector_in_geo_offset_xz,
        "connector_in_geo_dist_m": connector_in_geo_dist_m,
        "bridge_spans": bridge_spans,
        "embankment_ways": vlock_extra["embankment_ways"],
        "cutting_ways": vlock_extra["cutting_ways"],
        "layered_ways": vlock_extra["layered_ways"],
        "snapped_side_road_joins": vlock_extra["snapped_side_road_joins"],
        "max_join_dy_m": vlock_extra["max_join_dy_m"],
        "streetview_slope_crosscheck_required": True,
    }

    out_payload = {
        "schema_version": 2,
        "segment_id": seg_id,
        "km_tag": km_tag,
        "title": cfg["title"],
        "route_id": cfg["route_id"],
        "connector_in": connector_in,
        "corridor_half_width_m": corridor_half_width_m,
        "origin_gps": {"lat": orig_lat, "lon": orig_lon, "elev_m": dem.sample(orig_lat, orig_lon)},
        "bbox_gps": bbox,
        "bbox_metric_xz": {
            "x_min": min(bbox_sw_xz[0], bbox_ne_xz[0]),
            "x_max": max(bbox_sw_xz[0], bbox_ne_xz[0]),
            "z_min": min(bbox_sw_xz[1], bbox_ne_xz[1]),
            "z_max": max(bbox_sw_xz[1], bbox_ne_xz[1]),
        },
        "data_sources": {
            "osm": "OpenStreetMap Overpass API (live)",
            "dem": f"AWS Mapzen/Copernicus Terrarium 30m DEM (zoom={dem.zoom})",
            "footprints": building_footprints.get("sources_status", {}),
        },
        "vertical_profile_lock": vertical_profile_lock,
        "metrics": metrics,
        "bridge_spans": bridge_spans,
        "mainline": mainline_pts,
        "side_roads_full": side_roads_full,
        "barriers_full": barriers_full,
        "landuse_features": landuse_features,
        "building_footprints": building_footprints,
        "roads_network": roads_summary,
        "water_features": water_ways,
        "fuel_stations": fuel_pois,
        "bus_stations": bus_stations,
        "corridor_buildings_count": len(corridor_buildings),
        "corridor_buildings": corridor_buildings,
        "dem_grid": {
            "nx": grid_nx,
            "nz": grid_nz,
            "elev_min_m": round(dem_min_all, 2),
            "elev_max_m": round(dem_max_all, 2),
            "rows_s_to_n": dem_grid,
        },
    }

    out_path = os.path.join(STAGING_GEO_DIR, f"{seg_id}_real_geo.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out_payload, f, ensure_ascii=False, indent=2)

    bf_cnt = building_footprints.get("counts", {})
    by_src = bf_cnt.get("by_source", {})
    print(f"[GEO] Wrote {out_path} (schema_version=2)", flush=True)
    print(
        f"[GEO] Mainline: {len(mainline_pts)} pts | length={metrics.get('total_length_m')} m "
        f"(s={metrics.get('s_start_m')}..{metrics.get('s_end_m')} m) | "
        f"elev={metrics.get('elev_min_m')}..{metrics.get('elev_max_m')} m | "
        f"max_grade={metrics.get('max_grade_pct_50m')}% | min_R={metrics.get('min_turn_radius_m')} m",
        flush=True,
    )
    print(
        f"[GEO] Side Roads (+/-{corridor_half_width_m:.0f}m): {len(side_roads_full)} "
        f"(snapped joins={vertical_profile_lock['snapped_side_road_joins']}, "
        f"max_join_dy={vertical_profile_lock['max_join_dy_m']:.4f} m) | "
        f"Barriers: {len(barriers_full)} | Landuse: {len(landuse_features)}",
        flush=True,
    )
    print(
        f"[GEO] Footprints B1/B2: total={bf_cnt.get('total', 0)} "
        f"(B1={bf_cnt.get('belt_1', 0)}, B2={bf_cnt.get('belt_2', 0)}; "
        f"OSM={by_src.get('osm', 0)}, Overture={by_src.get('overture', 0)}, MS={by_src.get('microsoft', 0)})",
        flush=True,
    )
    print(
        f"[GEO] Bridges: {len(bridge_spans)} | Water ways: {len(water_ways)} | "
        f"Fuel POIs: {len(fuel_pois)} | Bus Stations: {len(bus_stations)}",
        flush=True,
    )
    return out_path


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Fetch real OSM + DEM + multi-source footprints for a BSVN map segment (ADR-0008 Rev 6.0)."
    )
    parser.add_argument(
        "--seg",
        "--segment",
        dest="seg",
        default="seg_01_tphcm_bxmd",
        help="Segment preset ID (or custom ID when combined with --bbox/--origin/--trace-start/--trace-end)",
    )
    parser.add_argument("--km", default="", help="Optional km tag (e.g., km01)")
    parser.add_argument("--bbox", default="", help="Override bbox as s,w,n,e")
    parser.add_argument("--origin", default="", help="Override route origin as lat,lon")
    parser.add_argument("--trace-start", default="", help="Override trace start as lat,lon")
    parser.add_argument("--trace-end", default="", help="Override trace end as lat,lon")
    parser.add_argument(
        "--corridor-half-width",
        type=float,
        default=180.0,
        help="Corridor half-width in meters for full side-road & barrier extraction (default: 180.0)",
    )
    parser.add_argument("--force-osm", action="store_true", help="Ignore cached raw Overpass JSON")
    args = parser.parse_args()

    bbox_ov = _parse_csv_floats(args.bbox, 4, "--bbox") if args.bbox else None
    orig_ov = _parse_csv_floats(args.origin, 2, "--origin") if args.origin else None
    ts_ov = _parse_csv_floats(args.trace_start, 2, "--trace-start") if args.trace_start else None
    te_ov = _parse_csv_floats(args.trace_end, 2, "--trace-end") if args.trace_end else None

    run_segment_ingestion(
        args.seg,
        force_osm=args.force_osm,
        km_tag=args.km,
        bbox_override=bbox_ov,
        origin_override=orig_ov,
        trace_start_override=ts_ov,
        trace_end_override=te_ov,
        corridor_half_width_m=args.corridor_half_width,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
