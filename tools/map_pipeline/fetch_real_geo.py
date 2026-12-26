#!/usr/bin/env python3
"""Real-World Vietnam Geospatial Ingestion Pipeline (ADR-0008).

Fetches authentic OpenStreetMap road networks, bridges, rivers, gas stations,
bus terminals, and corridor buildings via Overpass API, paired with real
Copernicus/SRTM-derived AWS Terrarium 30m DEM elevation tiles.

Outputs metric Godot-ready JSON packets into gitignored `_staging/geo/`
(X = East m, Y = Elevation m, Z = South m so -Z is North) for Segment
Blueprints and RoadBuilder/DemTerrainMesher baking.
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
from collections import defaultdict

import numpy as np
from PIL import Image

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
STAGING_GEO_DIR = os.path.join(REPO_ROOT, "_staging", "geo")
DEM_CACHE_DIR = os.path.join(STAGING_GEO_DIR, "dem_cache")

OVERPASS_ENDPOINTS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://lz4.overpass-api.de/api/interpreter",
]
TERRARIUM_URL = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png"
USER_AGENT = "BusSimulatorVietNam-MapPipeline/0.2.0 (ADR-0008)"

# Presets for rt01_saigon_dalat modular segments (lat_min, lon_min, lat_max, lon_max)
SEGMENT_PRESETS = {
    "seg_01_tphcm_bxmd": {
        "title": "Seg 01: Ben xe Mien Dong Moi -> Xa Lo Ha Noi -> Cau Song Dong Nai",
        "route_id": "rt01_saigon_dalat",
        "bbox": [10.8700, 106.8050, 10.9080, 106.8580],
        # Anchor: Ben xe Mien Dong Moi (501 Hoang Huu Nam, TP. Thu Duc)
        "origin_lat": 10.8794,
        "origin_lon": 106.8143,
        # Corridor tracing targets: Ben xe Mien Dong Moi -> Xa Lo Ha Noi -> Cau Dong Nai East Bank (1:1 real ~4.55 km)
        "trace_start": [10.8794, 106.8143],
        "trace_end": [10.8992, 106.8458],
        "river_water_y_m": 1.8,
        "bridge_clearance_m": 9.8,
        "dem_zoom": 14,
        "vista_margin_deg": 0.025,
    },
}


def latlon_to_tile_float(lat_deg: float, lon_deg: float, z: int) -> tuple[float, float]:
    lat_rad = math.radians(lat_deg)
    n = 2.0 ** z
    x = (lon_deg + 180.0) / 360.0 * n
    y = (1.0 - math.asinh(math.tan(lat_rad)) / math.pi) / 2.0 * n
    return x, y


def latlon_to_metric(lat: float, lon: float, orig_lat: float, orig_lon: float) -> tuple[float, float]:
    """Local tangent plane projection (meters): X = East, Z = South (-North)."""
    r_earth = 6378137.0
    d_lat = math.radians(lat - orig_lat)
    d_lon = math.radians(lon - orig_lon)
    cos_lat = math.cos(math.radians(orig_lat))
    east_m = d_lon * r_earth * cos_lat
    north_m = d_lat * r_earth
    return round(east_m, 3), round(-north_m, 3)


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


def fetch_overpass(bbox: list[float], cache_path: str, force: bool = False) -> dict:
    if not force and os.path.isfile(cache_path):
        with open(cache_path, "r", encoding="utf-8") as f:
            return json.load(f)

    s, w, n, e = bbox
    query = f"""
[out:json][timeout:45];
(
  way["highway"~"^(motorway|trunk|primary|secondary|tertiary|motorway_link|trunk_link|primary_link|secondary_link|service)$"]({s},{w},{n},{e});
  way["waterway"~"^(river|riverbank|canal|stream)$"]({s},{w},{n},{e});
  way["natural"="water"]({s},{w},{n},{e});
  relation["natural"="water"]({s},{w},{n},{e});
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
            with urllib.request.urlopen(req, timeout=50) as resp:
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


def extract_shortest_arterial_path(
    nodes_by_id: dict,
    ways: list[dict],
    start_latlon: list[float],
    end_latlon: list[float],
) -> tuple[list[int], list[dict]]:
    """Dijkstra trace along trunk/primary/secondary/link OSM road graph from start to end."""
    import heapq

    allowed_hw = {
        "motorway", "trunk", "primary", "secondary",
        "motorway_link", "trunk_link", "primary_link", "secondary_link",
    }
    adj: dict[int, list[tuple[int, float, dict]]] = defaultdict(list)
    road_nodes: set[int] = set()

    for w in ways:
        tags = w.get("tags", {})
        hw = tags.get("highway", "")
        if hw not in allowed_hw:
            continue
        nds = w.get("nodes", [])
        # Prefer trunk/motorway slightly over local detours
        weight_mul = 0.82 if hw in ("trunk", "motorway") else (0.95 if hw == "primary" else 1.25)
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
                "name": tags.get("name", ""),
                "ref": tags.get("ref", ""),
                "lanes": tags.get("lanes", ""),
                "bridge": tags.get("bridge", "") in ("yes", "viaduct", "true"),
                "maxspeed": tags.get("maxspeed", ""),
                "dist_m": dist,
            }
            adj[u].append((v, cost, edge_meta))
            if oneway not in ("yes", "1", "true"):
                adj[v].append((u, cost, edge_meta))

    def nearest_node(lat: float, lon: float) -> int:
        best_id, best_d = -1, 1e18
        for nid in road_nodes:
            n = nodes_by_id[nid]
            d = haversine_m(lat, lon, n["lat"], n["lon"])
            if d < best_d:
                best_d = d
                best_id = nid
        return best_id

    # Snap start onto trunk/primary nearest to BXMDM exit
    s_id = nearest_node(start_latlon[0], start_latlon[1])
    t_id = nearest_node(end_latlon[0], end_latlon[1])
    if s_id < 0 or t_id < 0:
        return [], []

    pq = [(0.0, s_id)]
    dist_map = {s_id: 0.0}
    parent: dict[int, tuple[int, dict]] = {}

    while pq:
        d_cur, u = heapq.heappop(pq)
        if u == t_id:
            break
        if d_cur > dist_map.get(u, 1e18):
            continue
        for v, w_cost, meta in adj[u]:
            nd = d_cur + w_cost
            if nd < dist_map.get(v, 1e18):
                dist_map[v] = nd
                parent[v] = (u, meta)
                heapq.heappush(pq, (nd, v))

    if t_id not in parent:
        return [], []

    node_seq = [t_id]
    edge_seq = []
    cur = t_id
    while cur != s_id:
        p, meta = parent[cur]
        edge_seq.append(meta)
        node_seq.append(p)
        cur = p
    node_seq.reverse()
    edge_seq.reverse()
    return node_seq, edge_seq


def densify_mainline_points(
    pts: list[dict],
    dem: TerrariumDemSampler,
    orig_lat: float,
    orig_lon: float,
    max_step_m: float = 22.0,
) -> list[dict]:
    """Subdivides long OSM edges (such as a 453m single-segment bridge way) into <= max_step_m
    stations while preserving exact edge bridge/highway metadata and real DEM elevation sampling.
    """
    if len(pts) < 2:
        return pts
    out = []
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
                "s_m": round(s_accum, 2),
                "highway": a["highway"],
                "name": a["name"],
                "ref": a["ref"],
                "lanes": a["lanes"],
                "bridge": a["bridge"],
            })
    # Append final vertex
    last = dict(pts[-1])
    if out:
        s_accum += math.hypot(last["x"] - out[-1]["x"], last["z"] - out[-1]["z"])
    last["s_m"] = round(s_accum, 2)
    out.append(last)
    return out


def condition_road_elevation(
    pts: list[dict],
    river_water_y: float = 1.8,
    bridge_deck_clearance_m: float = 9.8,
) -> None:
    """Applies civil-engineering vertical conditioning to raw 30m DEM samples:
    1. Clamps terrain radar dips above datum floor (river_water_y + 1.2m on land).
    2. Gaussian-smooths raw DEM noise along arc-length (sigma = 85m) to filter 30m canopy/overpass noise.
    3. Reconstructs realistic bridge approach ramps & parabolic deck crown over OSM bridge=yes spans
       (preserving >= 7m navigational clearance + girder depth above water level).
    Stores both `y_raw_dem` and conditioned `y` on every point.
    """
    n = len(pts)
    if n < 3:
        return
    for p in pts:
        p["y_raw_dem"] = p["y"]

    # Step 1: Identify bridge masks and clamp non-bridge radar outliers
    land_floor = river_water_y + 1.2
    raw_clean = []
    for p in pts:
        raw_clean.append(max(land_floor, p["y_raw_dem"]))

    # Step 2: Arc-length weighted Gaussian smoothing (excluding bridge interior water drops)
    sigma_m = 95.0
    smoothed = [0.0] * n
    for i in range(n):
        si = pts[i]["s_m"]
        w_sum = 0.0
        v_sum = 0.0
        for j in range(n):
            if pts[j]["bridge"]:
                continue
            ds = pts[j]["s_m"] - si
            if abs(ds) > sigma_m * 3.0:
                continue
            w = math.exp(-0.5 * (ds / sigma_m) ** 2)
            w_sum += w
            v_sum += w * raw_clean[j]
        smoothed[i] = v_sum / w_sum if w_sum > 1e-6 else raw_clean[i]

    # Step 3: Bridge parabolic vertical curve (7m clearance + 2.8m box girder -> crown ~13.8m)
    min_deck_y = river_water_y + bridge_deck_clearance_m
    i = 0
    while i < n:
        if not pts[i]["bridge"]:
            i += 1
            continue
        b0 = i
        while i < n and pts[i]["bridge"]:
            i += 1
        b1 = i - 1
        s0 = pts[b0]["s_m"]
        s1 = pts[b1]["s_m"]
        span = max(1.0, s1 - s0)
        y_a = max(smoothed[max(0, b0 - 1)], min_deck_y - 1.5)
        y_b = max(smoothed[min(n - 1, b1 + 1)], min_deck_y - 1.5)
        crown_y = max(min_deck_y + 1.8, max(y_a, y_b) + 1.6)

        # Ramp transitions 240m before and after bridge abutments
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

    for idx in range(n):
        pts[idx]["y"] = round(smoothed[idx], 2)


def stitch_water_relations(
    osm_elements: list[dict],
    nodes_by_id: dict,
    ways_by_id: dict,
    orig_lat: float,
    orig_lon: float,
) -> list[dict]:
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
        # Greedily stitch chains sharing endpoints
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
                    "name": tags.get("name", "Song Dong Nai"),
                    "kind": "water_multipolygon",
                    "closed": ring[0] == ring[-1],
                    "xz": coords,
                })
    return polygons


def compute_curvature_and_grades(pts: list[dict]) -> dict:
    """Computes total length, min horizontal turn radius, elevation bounds, and max grade."""
    if len(pts) < 3:
        return {}
    total_s = pts[-1]["s_m"]
    elevs = [p["y"] for p in pts]
    max_grade_pct = 0.0
    max_grade_s = 0.0
    min_radius_m = 99999.0
    min_radius_s = 0.0

    # Smooth grade over >= 40m baseline to filter 30m DEM pixel stepping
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

    # Estimate turn radius using 3-point circumcircle over ~35m chord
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
        "elev_min_m": round(min(elevs), 2),
        "elev_max_m": round(max(elevs), 2),
        "elev_start_m": round(elevs[0], 2),
        "elev_end_m": round(elevs[-1], 2),
        "max_grade_pct_50m": round(max_grade_pct, 2),
        "max_grade_at_s_m": round(max_grade_s, 1),
        "min_turn_radius_m": round(min_radius_m, 1) if min_radius_m < 90000.0 else None,
        "min_turn_radius_at_s_m": round(min_radius_s, 1),
    }


def run_segment_ingestion(seg_id: str, force_osm: bool = False) -> str:
    if seg_id not in SEGMENT_PRESETS:
        raise ValueError(f"Unknown segment preset '{seg_id}'. Known: {list(SEGMENT_PRESETS.keys())}")
    cfg = SEGMENT_PRESETS[seg_id]
    bbox = cfg["bbox"]
    orig_lat, orig_lon = cfg["origin_lat"], cfg["origin_lon"]
    os.makedirs(STAGING_GEO_DIR, exist_ok=True)

    osm_cache = os.path.join(STAGING_GEO_DIR, f"{seg_id}_osm_raw.json")
    print(f"[GEO] Fetching OSM Overpass data for {seg_id} bbox={bbox} ...")
    osm = fetch_overpass(bbox, osm_cache, force=force_osm)

    nodes_by_id = {}
    ways = []
    ways_by_id = {}
    poi_nodes = []
    for el in osm.get("elements", []):
        et = el.get("type")
        if et == "node":
            nodes_by_id[el["id"]] = el
            if "tags" in el:
                poi_nodes.append(el)
        elif et == "way":
            ways.append(el)
            ways_by_id[el["id"]] = el
    print(f"[GEO] OSM elements: {len(nodes_by_id)} nodes, {len(ways)} ways, {len(poi_nodes)} tagged nodes")

    # Prefetch real AWS Terrarium DEM tiles (bbox + vista margin)
    dem = TerrariumDemSampler(zoom=int(cfg.get("dem_zoom", 14)))
    margin = float(cfg.get("vista_margin_deg", 0.02))
    tile_count = dem.prefetch_bbox(bbox[0] - margin, bbox[1] - margin, bbox[2] + margin, bbox[3] + margin)
    print(f"[GEO] Real AWS Terrarium DEM z={dem.zoom} tiles ready: {tile_count}")

    # Trace mainline arterial road
    node_seq, edge_seq = extract_shortest_arterial_path(
        nodes_by_id, ways, cfg["trace_start"], cfg["trace_end"]
    )
    mainline_pts = []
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
            "s_m": round(s_accum, 2),
            "highway": edge_info.get("highway", ""),
            "name": edge_info.get("name", ""),
            "ref": edge_info.get("ref", ""),
            "lanes": edge_info.get("lanes", ""),
            "bridge": bool(edge_info.get("bridge", False)),
        })

    # Densify long OSM edges (including 453m Cau Dong Nai bridge way) to <= 22m spacing
    mainline_pts = densify_mainline_points(mainline_pts, dem, orig_lat, orig_lon, max_step_m=22.0)

    # Apply civil-engineering vertical conditioning (DEM smoothing + bridge arch clearance)
    condition_road_elevation(
        mainline_pts,
        river_water_y=float(cfg.get("river_water_y_m", 1.8)),
        bridge_deck_clearance_m=float(cfg.get("bridge_clearance_m", 9.8)),
    )

    # Detect contiguous bridge spans along mainline
    bridge_spans = []
    in_bridge = False
    b_start = 0
    for i, p in enumerate(mainline_pts):
        if p["bridge"] and not in_bridge:
            in_bridge = True
            b_start = i
        elif not p["bridge"] and in_bridge:
            in_bridge = False
            b_end = i
            length = mainline_pts[b_end]["s_m"] - mainline_pts[b_start]["s_m"]
            if length >= 20.0:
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
        if length >= 20.0:
            bridge_spans.append({
                "name": mainline_pts[b_start].get("name") or "Bridge",
                "s_start_m": mainline_pts[b_start]["s_m"],
                "s_end_m": mainline_pts[-1]["s_m"],
                "length_m": round(length, 1),
                "start_xz": [mainline_pts[b_start]["x"], mainline_pts[b_start]["z"]],
                "end_xz": [mainline_pts[-1]["x"], mainline_pts[-1]["z"]],
            })

    # Extract secondary roads, rivers/water polygons, fuel stations, bus stations, corridor buildings
    roads_summary = []
    water_ways = stitch_water_relations(osm.get("elements", []), nodes_by_id, ways_by_id, orig_lat, orig_lon)
    fuel_pois = []
    bus_stations = []
    corridor_buildings = []

    def project_to_mainline(px: float, pz: float) -> tuple[float, float]:
        best_d2 = 1e18
        best_s = 0.0
        for p in mainline_pts:
            dx = px - p["x"]
            dz = pz - p["z"]
            d2 = dx * dx + dz * dz
            if d2 < best_d2:
                best_d2 = d2
                best_s = p["s_m"]
        return round(best_s, 1), round(math.sqrt(best_d2), 1)

    for el in poi_nodes:
        tags = el.get("tags", {})
        am = tags.get("amenity", "")
        if am in ("fuel", "bus_station"):
            x, z = latlon_to_metric(el["lat"], el["lon"], orig_lat, orig_lon)
            y = dem.sample(el["lat"], el["lon"])
            s_m, lat_d = project_to_mainline(x, z)
            item = {
                "osm_id": el["id"],
                "name": tags.get("name", am),
                "brand": tags.get("brand", ""),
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
                "name": tags.get("name", ""),
                "bridge": tags.get("bridge", "") in ("yes", "viaduct", "true"),
                "lanes": tags.get("lanes", ""),
                "xz": coords,
            })

        if tags.get("natural") == "water" or tags.get("waterway") in ("river", "riverbank", "canal"):
            water_ways.append({
                "id": w["id"],
                "name": tags.get("name", ""),
                "kind": tags.get("waterway") or tags.get("natural", "water"),
                "xz": coords,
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
            item = {
                "osm_id": w["id"],
                "name": tags.get("name", am),
                "brand": tags.get("brand", ""),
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
                    "name": tags.get("name", ""),
                    "levels": tags.get("building:levels", ""),
                    "cx": round(cx, 1), "cz": round(cz, 1),
                    "s_m": s_m, "dist_m": lat_d,
                    "footprint_xz": coords,
                })

    # Sample 2D Real DEM Grid across the segment bbox (step ~60m for fast blueprint + terrain mesh)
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

    out_payload = {
        "segment_id": seg_id,
        "title": cfg["title"],
        "route_id": cfg["route_id"],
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
        },
        "metrics": metrics,
        "bridge_spans": bridge_spans,
        "mainline": mainline_pts,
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

    print(f"[GEO] Wrote {out_path}")
    print(f"[GEO] Mainline: {len(mainline_pts)} pts | length={metrics.get('total_length_m')} m | "
          f"elev={metrics.get('elev_min_m')}..{metrics.get('elev_max_m')} m | "
          f"max_grade={metrics.get('max_grade_pct_50m')}% | min_R={metrics.get('min_turn_radius_m')} m")
    print(f"[GEO] Bridges: {len(bridge_spans)} | Water ways: {len(water_ways)} | "
          f"Fuel POIs: {len(fuel_pois)} | Bus Stations: {len(bus_stations)} | "
          f"Corridor Buildings (<=160m): {len(corridor_buildings)}")
    for b in bridge_spans:
        print(f"   BRIDGE: {b['name']} s={b['s_start_m']}..{b['s_end_m']}m (len={b['length_m']}m)")
    for bs in bus_stations[:5]:
        print(f"   BUS_STATION: {bs['name']} s={bs['s_m']}m dist={bs['dist_to_mainline_m']}m xy=({bs['x']},{bs['z']})")
    for fp in fuel_pois[:8]:
        print(f"   FUEL: {fp['name']} [{fp['brand']}] s={fp['s_m']}m dist={fp['dist_to_mainline_m']}m xy=({fp['x']},{fp['z']})")
    return out_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch real OSM + DEM data for a BSVN map segment.")
    parser.add_argument("--segment", default="seg_01_tphcm_bxmd", help="Segment preset ID")
    parser.add_argument("--force-osm", action="store_true", help="Ignore cached raw Overpass JSON")
    args = parser.parse_args()
    run_segment_ingestion(args.segment, force_osm=args.force_osm)
    return 0


if __name__ == "__main__":
    sys.exit(main())
