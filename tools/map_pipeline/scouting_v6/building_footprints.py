#!/usr/bin/env python3
"""Multi-Source Corridor Building Footprints Extractor (ADR-0008 Rev 6.0).

Pure Python stdlib + NumPy (zero duckdb / pyarrow / shapely / requests / scipy).
Combines three real-world building footprint sources for Belt 1 (0-40 m) and
Belt 2 (40-100 m) with OSM priority deduplication:
  1. Primary    : OSM `building=*` ways from live Overpass payload.
  2. Auto-fill 1: Overture Maps Buildings via official PMTiles v3 Range requests
                  (`tiles.overturemaps.org/{release}/buildings.pmtiles`, pure-Python
                  PMTiles v3 + MVT protobuf decoder) with Esri ArcGIS FeatureServer
                  REST GeoJSON fallback (12s timeout).
  3. Auto-fill 2: Microsoft GlobalMLBuildingFootprints level-9 Bing quadkey
                  `.csv.gz` streaming lookup via cached `dataset-links.csv` in
                  `_staging/geo/footprints_cache/` (12s timeout + clean fallback).
"""

from __future__ import annotations

import gzip
import json
import math
import os
import re
import struct
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

import numpy as np

from . import (
    FOOTPRINTS_CACHE_DIR,
    build_polyline_arrays,
    latlon_to_metric,
    latlon_to_tile_float,
    project_point_to_polyline,
    tile_to_latlon,
)

USER_AGENT = "BusSimulatorVietNam-ScoutingV6/0.2.6 (ADR-0008-Rev6)"

OVERTURE_STAC_URL = "https://stac.overturemaps.org/catalog.json"
OVERTURE_DEFAULT_RELEASE = "2026-12-16.0"
OVERTURE_PMTILES_TPL = "https://tiles.overturemaps.org/{release}/buildings.pmtiles"
OVERTURE_PMTILES_S3_TPL = (
    "https://overturemaps-extras-us-west-2.s3.us-west-2.amazonaws.com/tiles/{release}/buildings.pmtiles"
)
ARCGIS_BUILDINGS_FALLBACK_URL = (
    "https://services-ap1.arcgis.com/iA7fZQOnjY9D67Zx/arcgis/rest/services/"
    "OSM_AS_Buildings/FeatureServer/0/query"
)
MS_DATASET_LINKS_URLS = (
    "https://bfppub.blob.core.windows.net/%24web/2026-11-12/dataset-links.csv",
    "https://minedbuildings.z5.web.core.windows.net/global-buildings/dataset-links.csv",
)


# ---------------------------------------------------------------------------
# Pure-Python PMTiles v3 + Mapbox Vector Tile (MVT) Protobuf Decoder
# ---------------------------------------------------------------------------

def _http_get(url: str, timeout: float = 12.0, headers: dict[str, str] | None = None) -> bytes:
    hdrs = {"User-Agent": USER_AGENT}
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, headers=hdrs)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def _read_varint(buf: bytes, pos: int) -> tuple[int, int]:
    shift = 0
    val = 0
    while True:
        b = buf[pos]
        pos += 1
        val |= (b & 0x7F) << shift
        if not (b & 0x80):
            return val, pos
        shift += 7


def _zxy_to_tile_id(z: int, x: int, y: int) -> int:
    acc = ((1 << (2 * z)) - 1) // 3
    n = 1 << z
    d = 0
    s = n >> 1
    tx, ty = x, y
    while s > 0:
        rx = 1 if (tx & s) else 0
        ry = 1 if (ty & s) else 0
        d += s * s * ((3 * rx) ^ ry)
        if ry == 0:
            if rx == 1:
                tx = (n - 1) - tx
                ty = (n - 1) - ty
            tx, ty = ty, tx
        s >>= 1
    return acc + d


def _parse_pmtiles_dir(raw: bytes, compression: int) -> list[tuple[int, int, int, int]]:
    if compression == 2:
        raw = gzip.decompress(raw)
    n, pos = _read_varint(raw, 0)
    tids: list[int] = []
    last = 0
    for _ in range(n):
        v, pos = _read_varint(raw, pos)
        last += v
        tids.append(last)
    runs = [0] * n
    lens = [0] * n
    offs = [0] * n
    for i in range(n):
        runs[i], pos = _read_varint(raw, pos)
    for i in range(n):
        lens[i], pos = _read_varint(raw, pos)
    for i in range(n):
        v, pos = _read_varint(raw, pos)
        if v == 0 and i > 0:
            offs[i] = offs[i - 1] + lens[i - 1]
        else:
            offs[i] = v - 1
    return list(zip(tids, runs, offs, lens))


def _find_pmtiles_entry(
    entries: list[tuple[int, int, int, int]], tid: int
) -> tuple[int, int, int, int] | None:
    lo, hi = 0, len(entries) - 1
    while lo <= hi:
        mid = (lo + hi) >> 1
        etid = entries[mid][0]
        if tid < etid:
            hi = mid - 1
        elif tid > etid:
            lo = mid + 1
        else:
            return entries[mid]
    if hi >= 0:
        ent = entries[hi]
        if ent[1] == 0 or tid < ent[0] + ent[1]:
            return ent
    return None


def _iter_proto_fields(buf: bytes):
    pos = 0
    end = len(buf)
    while pos < end:
        tag, pos = _read_varint(buf, pos)
        fn = tag >> 3
        wt = tag & 7
        if wt == 0:
            v, pos = _read_varint(buf, pos)
            yield fn, wt, v
        elif wt == 1:
            yield fn, wt, buf[pos : pos + 8]
            pos += 8
        elif wt == 2:
            ln, pos = _read_varint(buf, pos)
            yield fn, wt, buf[pos : pos + ln]
            pos += ln
        elif wt == 5:
            yield fn, wt, buf[pos : pos + 4]
            pos += 4
        else:
            break


def _decode_mvt_value(buf: bytes) -> Any:
    for fn, _wt, v in _iter_proto_fields(buf):
        if fn == 1:
            return v.decode("utf-8", "ignore")
        if fn == 2:
            return struct.unpack("<f", v)[0]
        if fn == 3:
            return struct.unpack("<d", v)[0]
        if fn == 4:
            return v - (1 << 64) if v >= (1 << 63) else v
        if fn == 5:
            return v
        if fn == 6:
            return (v >> 1) ^ -(v & 1)
        if fn == 7:
            return bool(v)
    return None


def _decode_mvt_polygon_rings(geom_buf: bytes) -> list[list[tuple[int, int]]]:
    """Decode MVT Polygon geometry into outer rings (positive signed area in tile Y-down coords)."""
    cmds: list[int] = []
    pos = 0
    end = len(geom_buf)
    while pos < end:
        v, pos = _read_varint(geom_buf, pos)
        cmds.append(v)

    outer_rings: list[list[tuple[int, int]]] = []
    cur_ring: list[tuple[int, int]] = []
    cx, cy = 0, 0
    i = 0
    nc = len(cmds)
    while i < nc:
        cmd_int = cmds[i]
        i += 1
        cmd_id = cmd_int & 0x7
        count = cmd_int >> 3
        if cmd_id == 1:  # MoveTo
            for _ in range(count):
                if i + 1 >= nc:
                    break
                dx = (cmds[i] >> 1) ^ -(cmds[i] & 1)
                dy = (cmds[i + 1] >> 1) ^ -(cmds[i + 1] & 1)
                i += 2
                cx += dx
                cy += dy
                cur_ring = [(cx, cy)]
        elif cmd_id == 2:  # LineTo
            for _ in range(count):
                if i + 1 >= nc:
                    break
                dx = (cmds[i] >> 1) ^ -(cmds[i] & 1)
                dy = (cmds[i + 1] >> 1) ^ -(cmds[i + 1] & 1)
                i += 2
                cx += dx
                cy += dy
                cur_ring.append((cx, cy))
        elif cmd_id == 7:  # ClosePath
            if len(cur_ring) >= 3:
                # MVT spec: exterior rings have positive shoelace area in tile Y-down coords
                area2 = 0
                nr = len(cur_ring)
                for k in range(nr):
                    x0, y0 = cur_ring[k]
                    x1, y1 = cur_ring[(k + 1) % nr]
                    area2 += x0 * y1 - x1 * y0
                if area2 > 0:
                    outer_rings.append(cur_ring)
            cur_ring = []
    return outer_rings


def _discover_overture_release(cache_dir: str, timeout_s: float) -> str:
    meta_cache = os.path.join(cache_dir, "overture_release.json")
    if os.path.isfile(meta_cache):
        try:
            age_s = time.time() - os.path.getmtime(meta_cache)
            if age_s < 86400 * 7:
                with open(meta_cache, "r", encoding="utf-8") as f:
                    rel = str(json.load(f).get("latest", "")).strip()
                if rel:
                    return rel
        except Exception:
            pass
    try:
        raw = _http_get(OVERTURE_STAC_URL, timeout=min(timeout_s, 8.0))
        obj = json.loads(raw.decode("utf-8", "ignore"))
        rel = str(obj.get("latest", "")).strip()
        if rel:
            os.makedirs(cache_dir, exist_ok=True)
            with open(meta_cache, "w", encoding="utf-8") as f:
                json.dump({"latest": rel, "fetched_at": int(time.time())}, f)
            return rel
    except Exception:
        pass
    return OVERTURE_DEFAULT_RELEASE


def fetch_overture_pmtiles_buildings(
    bbox: list[float],
    cache_dir: str = FOOTPRINTS_CACHE_DIR,
    timeout_s: float = 12.0,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Fetch Overture Maps building polygons for bbox directly via PMTiles v3 Range requests."""
    os.makedirs(cache_dir, exist_ok=True)
    s_lat, w_lon, n_lat, e_lon = bbox
    release = _discover_overture_release(cache_dir, timeout_s)
    urls = [
        OVERTURE_PMTILES_TPL.format(release=release),
        OVERTURE_PMTILES_S3_TPL.format(release=release),
    ]

    active_url = ""
    hdr = b""
    last_err = ""
    for url in urls:
        try:
            b = _http_get(url, timeout=timeout_s, headers={"Range": "bytes=0-126"})
            if len(b) >= 127 and b[:7] == b"PMTiles" and b[7] == 3:
                active_url = url
                hdr = b
                break
        except Exception as exc:
            last_err = f"{url}: {exc}"

    if not active_url:
        return [], {
            "status": "unavailable",
            "method": "pmtiles_v3",
            "release": release,
            "raw_count": 0,
            "error": last_err,
        }

    root_off, root_len, _meta_off, _meta_len, leaf_off, _leaf_len, data_off, _data_len = (
        struct.unpack_from("<QQQQQQQQ", hdr, 8)
    )
    int_comp = hdr[97]
    tile_comp = hdr[98]
    z = min(14, int(hdr[101]))

    x0f, y1f = latlon_to_tile_float(s_lat, w_lon, z)
    x1f, y0f = latlon_to_tile_float(n_lat, e_lon, z)
    tx_min, tx_max = int(math.floor(x0f)), int(math.floor(x1f))
    ty_min, ty_max = int(math.floor(y0f)), int(math.floor(y1f))
    tile_coords = [
        (tx, ty) for ty in range(ty_min, ty_max + 1) for tx in range(tx_min, tx_max + 1)
    ]

    # Cache root directory in memory (small ~14 KB)
    root_entries: list[tuple[int, int, int, int]] | None = None
    leaf_cache: dict[tuple[int, int], list[tuple[int, int, int, int]]] = {}
    out_raw: list[dict[str, Any]] = []
    provider_counts: dict[str, int] = {}
    tiles_ok = 0

    for tx, ty in tile_coords:
        tile_cache_path = os.path.join(
            cache_dir, f"overture_{release}_z{z}_{tx}_{ty}.mvt.gz"
        )
        tile_raw: bytes | None = None
        if os.path.isfile(tile_cache_path):
            try:
                with gzip.open(tile_cache_path, "rb") as f:
                    tile_raw = f.read()
            except Exception:
                tile_raw = None

        if tile_raw is None:
            try:
                if root_entries is None:
                    rraw = _http_get(
                        active_url,
                        timeout=timeout_s,
                        headers={"Range": f"bytes={root_off}-{root_off + root_len - 1}"},
                    )
                    root_entries = _parse_pmtiles_dir(rraw, int_comp)

                tid = _zxy_to_tile_id(z, tx, ty)
                entries = root_entries
                for _depth in range(4):
                    ent = _find_pmtiles_entry(entries, tid)
                    if ent is None:
                        break
                    _etid, run, off, ln = ent
                    if run == 0:
                        lkey = (off, ln)
                        if lkey not in leaf_cache:
                            lraw = _http_get(
                                active_url,
                                timeout=timeout_s,
                                headers={"Range": f"bytes={leaf_off + off}-{leaf_off + off + ln - 1}"},
                            )
                            leaf_cache[lkey] = _parse_pmtiles_dir(lraw, int_comp)
                        entries = leaf_cache[lkey]
                    else:
                        traw = _http_get(
                            active_url,
                            timeout=timeout_s,
                            headers={"Range": f"bytes={data_off + off}-{data_off + off + ln - 1}"},
                        )
                        tile_raw = gzip.decompress(traw) if tile_comp == 2 else traw
                        with gzip.open(tile_cache_path, "wb") as f:
                            f.write(tile_raw)
                        break
            except Exception as exc:
                last_err = str(exc)
                continue

        if not tile_raw:
            continue
        tiles_ok += 1

        # Decode MVT `building` layer
        for fn, _wt, lbuf in _iter_proto_fields(tile_raw):
            if fn != 3:
                continue
            lname = ""
            keys: list[str] = []
            vals: list[Any] = []
            feats: list[bytes] = []
            extent = 4096
            for lfn, _lwt, lv in _iter_proto_fields(lbuf):
                if lfn == 1:
                    lname = lv.decode("utf-8", "ignore")
                elif lfn == 2:
                    feats.append(lv)
                elif lfn == 3:
                    keys.append(lv.decode("utf-8", "ignore"))
                elif lfn == 4:
                    vals.append(_decode_mvt_value(lv))
                elif lfn == 5:
                    extent = int(lv)
            if lname != "building":
                continue

            inv_ext = 1.0 / max(1, extent)
            for fbuf in feats:
                gtype = 0
                tags_raw = b""
                geom_raw = b""
                for ffn, _fwt, fv in _iter_proto_fields(fbuf):
                    if ffn == 2:
                        tags_raw = fv
                    elif ffn == 3:
                        gtype = int(fv)
                    elif ffn == 4:
                        geom_raw = fv
                if gtype != 3 or not geom_raw:
                    continue

                rings = _decode_mvt_polygon_rings(geom_raw)
                if not rings:
                    continue

                # Quick tile-space bbox check on first ring before decoding tags
                ring0 = rings[0]
                lat_lon_ring: list[tuple[float, float]] = []
                in_bbox = False
                for px, py in ring0:
                    lat, lon = tile_to_latlon(tx + px * inv_ext, ty + py * inv_ext, z)
                    lat_lon_ring.append((lat, lon))
                    if s_lat <= lat <= n_lat and w_lon <= lon <= e_lon:
                        in_bbox = True
                if not in_bbox or len(lat_lon_ring) < 3:
                    continue

                props: dict[str, Any] = {}
                if tags_raw:
                    tpos = 0
                    tlen = len(tags_raw)
                    tlist: list[int] = []
                    while tpos < tlen:
                        tv, tpos = _read_varint(tags_raw, tpos)
                        tlist.append(tv)
                    for ti in range(0, len(tlist) - 1, 2):
                        ki, vi = tlist[ti], tlist[ti + 1]
                        if ki < len(keys) and vi < len(vals):
                            props[keys[ki]] = vals[vi]

                gsrc = str(props.get("@geometry_source", "")).lower()
                if "microsoft" in gsrc:
                    prov = "microsoft_ml"
                elif "google" in gsrc:
                    prov = "google_open_buildings"
                elif "osm" in gsrc or "openstreetmap" in gsrc:
                    prov = "osm"
                else:
                    prov = "other"
                provider_counts[prov] = provider_counts.get(prov, 0) + 1

                out_raw.append({
                    "id": str(props.get("id", f"ov_{tx}_{ty}_{len(out_raw)}")),
                    "source": "overture",
                    "sub_source": f"overture:{prov}",
                    "tags": {
                        "building": str(props.get("class") or props.get("subtype") or "yes"),
                        "subtype": str(props.get("subtype") or ""),
                        "building:levels": props.get("num_floors"),
                        "height": props.get("height"),
                    },
                    "latlon": lat_lon_ring,
                })

    status = {
        "status": "ok" if tiles_ok > 0 else "empty",
        "method": "pmtiles_v3",
        "release": release,
        "endpoint": active_url,
        "tiles_fetched": tiles_ok,
        "tiles_requested": len(tile_coords),
        "raw_count": len(out_raw),
        "by_provider": provider_counts,
    }
    if last_err:
        status["note"] = last_err
    return out_raw, status


def fetch_arcgis_buildings_fallback(
    bbox: list[float],
    timeout_s: float = 12.0,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Fallback public Esri ArcGIS FeatureServer REST GeoJSON query (12s timeout)."""
    s_lat, w_lon, n_lat, e_lon = bbox
    params = urllib.parse.urlencode({
        "geometry": f"{w_lon},{s_lat},{e_lon},{n_lat}",
        "geometryType": "esriGeometryEnvelope",
        "inSR": "4326",
        "spatialRel": "esriSpatialRelIntersects",
        "outFields": "building,building_levels,height",
        "outSR": "4326",
        "f": "geojson",
        "resultRecordCount": 2000,
    })
    url = f"{ARCGIS_BUILDINGS_FALLBACK_URL}?{params}"
    try:
        raw = _http_get(url, timeout=timeout_s)
        obj = json.loads(raw.decode("utf-8", "ignore"))
        feats = obj.get("features", [])
        out: list[dict[str, Any]] = []
        for idx, ft in enumerate(feats):
            geom = ft.get("geometry") or {}
            gtype = geom.get("type", "")
            coords = geom.get("coordinates") or []
            rings = []
            if gtype == "Polygon" and coords:
                rings = [coords[0]]
            elif gtype == "MultiPolygon" and coords and coords[0]:
                rings = [coords[0][0]]
            props = ft.get("properties") or {}
            for ring in rings:
                if len(ring) >= 3:
                    ll = [(float(pt[1]), float(pt[0])) for pt in ring]
                    out.append({
                        "id": f"esri_{idx}",
                        "source": "overture",
                        "sub_source": "arcgis_fallback",
                        "tags": {
                            "building": str(props.get("building") or "yes"),
                            "building:levels": props.get("building_levels"),
                            "height": props.get("height"),
                        },
                        "latlon": ll,
                    })
        return out, {
            "status": "ok",
            "method": "arcgis_featureserver_fallback",
            "endpoint": ARCGIS_BUILDINGS_FALLBACK_URL,
            "raw_count": len(out),
        }
    except Exception as exc:
        return [], {
            "status": "unavailable",
            "method": "arcgis_featureserver_fallback",
            "raw_count": 0,
            "error": str(exc),
        }


# ---------------------------------------------------------------------------
# Microsoft GlobalMLBuildingFootprints Quadkey Streaming Lookup
# ---------------------------------------------------------------------------

def latlon_to_quadkey(lat_deg: float, lon_deg: float, zoom: int = 9) -> str:
    """Compute Bing Maps quadkey at the requested zoom level (default 9)."""
    lat_c = max(-85.05112878, min(85.05112878, lat_deg))
    sin_lat = math.sin(math.radians(lat_c))
    n = 1 << zoom
    tx = int(max(0, min(n - 1, math.floor((lon_deg + 180.0) / 360.0 * n))))
    ty = int(
        max(
            0,
            min(
                n - 1,
                math.floor(
                    (0.5 - math.log((1.0 + sin_lat) / (1.0 - sin_lat)) / (4.0 * math.pi)) * n
                ),
            ),
        )
    )
    chars: list[str] = []
    for i in range(zoom, 0, -1):
        digit = 0
        mask = 1 << (i - 1)
        if tx & mask:
            digit += 1
        if ty & mask:
            digit += 2
        chars.append(str(digit))
    return "".join(chars)


def _bbox_quadkeys(bbox: list[float], zoom: int = 9) -> list[str]:
    s_lat, w_lon, n_lat, e_lon = bbox
    qks = {
        latlon_to_quadkey(s_lat, w_lon, zoom),
        latlon_to_quadkey(s_lat, e_lon, zoom),
        latlon_to_quadkey(n_lat, w_lon, zoom),
        latlon_to_quadkey(n_lat, e_lon, zoom),
    }
    return sorted(qks)


def _parse_size_mb(size_str: str) -> float:
    m = re.match(r"^\s*([0-9.]+)\s*([KMG]?B)\s*$", str(size_str), re.IGNORECASE)
    if not m:
        return 999.0
    val = float(m.group(1))
    unit = m.group(2).upper()
    if unit == "KB":
        return val / 1024.0
    if unit == "GB":
        return val * 1024.0
    if unit == "B":
        return val / (1024.0 * 1024.0)
    return val


def _load_ms_vietnam_links(cache_dir: str, timeout_s: float = 12.0) -> dict[str, dict[str, Any]]:
    """Lookup Vietnam quadkey URLs from cached dataset-links slice (fast HTTP Range tail fetch)."""
    os.makedirs(cache_dir, exist_ok=True)
    cache_csv = os.path.join(cache_dir, "dataset-links-vietnam.csv")
    full_csv = os.path.join(cache_dir, "dataset-links.csv")

    lines: list[str] = []
    for cand in (cache_csv, full_csv):
        if os.path.isfile(cand):
            try:
                with open(cand, "r", encoding="utf-8", errors="ignore") as f:
                    lines = f.readlines()
                if lines:
                    break
            except Exception:
                pass

    if not lines:
        for url in MS_DATASET_LINKS_URLS:
            try:
                req_h = urllib.request.Request(
                    url, method="HEAD", headers={"User-Agent": USER_AGENT}
                )
                with urllib.request.urlopen(req_h, timeout=min(timeout_s, 8.0)) as rh:
                    cl = int(rh.headers.get("Content-Length", "0"))
                if cl > 0:
                    # Vietnam is sorted alphabetically near the tail (~last 700 KB)
                    start = max(0, cl - 750000)
                    raw = _http_get(
                        url,
                        timeout=timeout_s,
                        headers={"Range": f"bytes={start}-{cl - 1}"},
                    )
                    vn_lines = [
                        ln.strip()
                        for ln in raw.decode("utf-8", "ignore").splitlines()
                        if ln.startswith("Vietnam,")
                    ]
                    if vn_lines:
                        with open(cache_csv, "w", encoding="utf-8") as f:
                            f.write("Location,QuadKey,Url,Size,UploadDate\n")
                            for vl in vn_lines:
                                f.write(vl + "\n")
                        lines = ["Location,QuadKey,Url,Size,UploadDate\n"] + vn_lines
                        break
            except Exception:
                continue

    links: dict[str, dict[str, Any]] = {}
    for ln in lines:
        parts = ln.strip().split(",")
        if len(parts) >= 4 and parts[0] != "Location":
            qk = parts[1].strip()
            links[qk] = {
                "location": parts[0].strip(),
                "quadkey": qk,
                "url": parts[2].strip(),
                "size_str": parts[3].strip(),
                "size_mb": round(_parse_size_mb(parts[3].strip()), 2),
                "upload_date": parts[4].strip() if len(parts) >= 5 else "",
            }
    return links


def fetch_microsoft_buildings(
    bbox: list[float],
    cache_dir: str = FOOTPRINTS_CACHE_DIR,
    timeout_s: float = 12.0,
    max_download_mb: float = 25.0,
    overture_ok: bool = False,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Fetch Microsoft GlobalMLBuildingFootprints via quadkey .csv.gz streaming."""
    s_lat, w_lon, n_lat, e_lon = bbox
    qks = _bbox_quadkeys(bbox, zoom=9)
    links = _load_ms_vietnam_links(cache_dir, timeout_s=timeout_s)
    matched = [links[qk] for qk in qks if qk in links]

    if not matched:
        return [], {
            "status": "no_quadkey_match",
            "quadkeys": qks,
            "raw_count": 0,
            "note": "No Vietnam quadkey entry found in cached dataset-links.csv.",
        }

    out_raw: list[dict[str, Any]] = []
    notes: list[str] = []
    streamed_qks: list[str] = []
    deferred_qks: list[dict[str, Any]] = []

    for info in matched:
        qk = info["quadkey"]
        size_mb = float(info["size_mb"])
        gz_cache = os.path.join(cache_dir, f"ms_buildings_qk_{qk}.csv.gz")
        local_exists = os.path.isfile(gz_cache)

        if not local_exists and size_mb > max_download_mb:
            deferred_qks.append({
                "quadkey": qk,
                "size_mb": size_mb,
                "url": info["url"],
            })
            if overture_ok:
                notes.append(
                    f"qk={qk} is {size_mb} MB (> {max_download_mb} MB auto-download cap); "
                    f"Microsoft ML footprints already covered via Overture PMTiles v3."
                )
            else:
                notes.append(
                    f"qk={qk} is {size_mb} MB (> {max_download_mb} MB auto-download cap); "
                    f"place cached file at {gz_cache} to stream offline."
                )
            continue

        try:
            stream_obj: Any
            if local_exists:
                stream_obj = gzip.open(gz_cache, "rt", encoding="utf-8", errors="ignore")
            else:
                req = urllib.request.Request(info["url"], headers={"User-Agent": USER_AGENT})
                resp = urllib.request.urlopen(req, timeout=timeout_s)
                stream_obj = gzip.GzipFile(fileobj=resp)

            with stream_obj as fh:
                stream_t0 = time.monotonic()
                for ln_i, raw_ln in enumerate(fh):
                    if not local_exists and (ln_i & 1023) == 0 and (time.monotonic() - stream_t0) > 20.0:
                        notes.append(f"qk={qk} stream capped after 20s (Overture covered={overture_ok}).")
                        break
                    ln = raw_ln.decode("utf-8", "ignore") if isinstance(raw_ln, bytes) else raw_ln
                    if not ln or ln[0] != "{":
                        continue
                    try:
                        feat = json.loads(ln)
                    except Exception:
                        continue
                    geom = feat.get("geometry") or {}
                    if geom.get("type") != "Polygon":
                        continue
                    ring = (geom.get("coordinates") or [[]])[0]
                    if len(ring) < 3:
                        continue
                    lon0, lat0 = float(ring[0][0]), float(ring[0][1])
                    if not (s_lat - 0.002 <= lat0 <= n_lat + 0.002 and w_lon - 0.002 <= lon0 <= e_lon + 0.002):
                        continue
                    ll = [(float(pt[1]), float(pt[0])) for pt in ring]
                    if not any(s_lat <= la <= n_lat and w_lon <= lo <= e_lon for la, lo in ll):
                        continue
                    props = feat.get("properties") or {}
                    h_val = props.get("height")
                    if isinstance(h_val, (int, float)) and h_val <= 0:
                        h_val = None
                    out_raw.append({
                        "id": f"ms_{qk}_{len(out_raw)}",
                        "source": "microsoft",
                        "sub_source": "microsoft_ml_csv_gz",
                        "tags": {
                            "building": "yes",
                            "height": h_val,
                            "confidence": props.get("confidence"),
                        },
                        "latlon": ll,
                    })
            streamed_qks.append(qk)
        except Exception as exc:
            notes.append(f"qk={qk} stream failed: {exc}")

    if streamed_qks:
        st = "ok"
    elif deferred_qks and overture_ok:
        st = "covered_by_overture_large_tile"
    elif deferred_qks:
        st = "deferred_large_tile"
    else:
        st = "unavailable"

    return out_raw, {
        "status": st,
        "quadkeys": qks,
        "streamed_quadkeys": streamed_qks,
        "deferred_quadkeys": deferred_qks,
        "raw_count": len(out_raw),
        "notes": notes,
    }


# ---------------------------------------------------------------------------
# OBB Fitting, Classification & Pure-NumPy Spatial Deduplication
# ---------------------------------------------------------------------------

def compute_polygon_obb(pts_xz: list[tuple[float, float]]) -> dict[str, Any] | None:
    """Compute minimum-area / edge-aligned OBB from 2D metric XZ polygon vertices."""
    if len(pts_xz) < 3:
        return None
    pts = np.asarray(pts_xz, dtype=np.float64)
    if len(pts) > 3 and np.allclose(pts[0], pts[-1], atol=1e-3):
        pts = pts[:-1]
    if len(pts) < 3:
        return None

    x = pts[:, 0]
    z = pts[:, 1]
    area = 0.5 * abs(float(np.dot(x, np.roll(z, -1)) - np.dot(z, np.roll(x, -1))))
    if area < 10.0:
        return None

    # Test all edge orientations and choose the minimum-area bounding box
    diffs = np.roll(pts, -1, axis=0) - pts
    lens = np.hypot(diffs[:, 0], diffs[:, 1])
    valid_edges = np.where(lens > 0.4)[0]
    if len(valid_edges) == 0:
        return None

    best_box_area = 1e18
    best_params: tuple[float, float, float, float, float] | None = None
    # Cap candidate edge checks to 16 longest edges for speed on curved polygons
    if len(valid_edges) > 16:
        order = np.argsort(lens[valid_edges])[::-1][:16]
        valid_edges = valid_edges[order]

    for ei in valid_edges:
        ang = math.atan2(float(diffs[ei, 1]), float(diffs[ei, 0]))
        c, s = math.cos(-ang), math.sin(-ang)
        rx = x * c - z * s
        rz = x * s + z * c
        min_x, max_x = float(rx.min()), float(rx.max())
        min_z, max_z = float(rz.min()), float(rz.max())
        span_x = max(2.0, max_x - min_x)
        span_z = max(2.0, max_z - min_z)
        b_area = span_x * span_z
        if b_area < best_box_area:
            best_box_area = b_area
            lcx = 0.5 * (min_x + max_x)
            lcz = 0.5 * (min_z + max_z)
            c2, s2 = math.cos(ang), math.sin(ang)
            cx = lcx * c2 - lcz * s2
            cz = lcx * s2 + lcz * c2
            if span_x >= span_z:
                length_m, width_m, yaw_rad = span_x, span_z, ang
            else:
                length_m, width_m, yaw_rad = span_z, span_x, ang + math.pi * 0.5
            # Normalize yaw to [-pi/2, pi/2)
            while yaw_rad >= math.pi * 0.5:
                yaw_rad -= math.pi
            while yaw_rad < -math.pi * 0.5:
                yaw_rad += math.pi
            best_params = (cx, cz, length_m, width_m, yaw_rad)

    if best_params is None:
        return None
    cx, cz, length_m, width_m, yaw_rad = best_params
    poly_clean = [[round(float(p[0]), 2), round(float(p[1]), 2)] for p in pts]
    return {
        "cx": round(cx, 2),
        "cz": round(cz, 2),
        "length_m": round(length_m, 2),
        "width_m": round(width_m, 2),
        "yaw_rad": round(yaw_rad, 4),
        "area_m2": round(area, 1),
        "polygon_xz": poly_clean,
    }


def _classify_building_v6(
    tags: dict[str, Any],
    area_m2: float,
    length_m: float,
    width_m: float,
    belt: int,
) -> tuple[str, int, float]:
    """Return (category, est_floors, est_height_m)."""
    btype = str(tags.get("building") or "yes").strip().lower()
    subtype = str(tags.get("subtype") or "").strip().lower()
    levels: float | None = None
    height: float | None = None

    raw_lv = tags.get("building:levels")
    if raw_lv is not None and str(raw_lv).strip() != "":
        try:
            levels = float(str(raw_lv).split(";")[0].strip())
        except ValueError:
            levels = None

    raw_h = tags.get("height")
    if raw_h is not None and str(raw_h).strip() != "":
        try:
            height = float(str(raw_h).replace("m", "").split(";")[0].strip())
        except ValueError:
            height = None

    if (
        btype in ("industrial", "warehouse", "manufacture", "factory", "hangar", "depot", "shed")
        or subtype == "industrial"
        or area_m2 >= 620.0
    ):
        category = "industrial"
        est_floors = max(1, int(round(levels))) if levels else (2 if area_m2 >= 2000.0 else 1)
        est_h = height if height else (est_floors * 5.2 if est_floors > 1 else (9.5 if area_m2 >= 1400.0 else 7.2))
        return category, est_floors, round(max(4.5, min(22.0, est_h)), 1)

    if (
        btype in ("commercial", "retail", "supermarket", "office", "hotel", "hospital", "school", "university", "public", "transportation", "service")
        or subtype in ("commercial", "civic", "medical", "education")
    ):
        category = "commercial"
        est_floors = max(1, int(round(levels))) if levels else (
            max(1, int(round(height / 3.6))) if height else (3 if area_m2 >= 260.0 else 2)
        )
        est_h = height if height else est_floors * 3.6
        return category, est_floors, round(max(4.0, min(42.0, est_h)), 1)

    aspect = length_m / max(1.0, width_m)
    if belt == 1 and 28.0 <= area_m2 <= 280.0 and (width_m <= 10.5 or aspect >= 1.35):
        category = "shophouse"
        est_floors = max(1, int(round(levels))) if levels else (
            max(1, int(round(height / 3.3))) if height else (3 if area_m2 >= 95.0 else 2)
        )
        est_h = height if height else est_floors * 3.3
        return category, est_floors, round(max(3.8, min(18.0, est_h)), 1)

    category = "residential"
    est_floors = max(1, int(round(levels))) if levels else (
        max(1, int(round(height / 3.2))) if height else (
            4 if area_m2 >= 350.0 else (2 if area_m2 >= 75.0 else 1)
        )
    )
    est_h = height if height else est_floors * 3.2
    return category, est_floors, round(max(3.5, min(36.0, est_h)), 1)


def _obb_corners_arr(b: dict[str, Any]) -> np.ndarray:
    cx, cz = float(b["cx"]), float(b["cz"])
    hl, hw = float(b["length_m"]) * 0.5, float(b["width_m"]) * 0.5
    c, s = math.cos(float(b["yaw_rad"])), math.sin(float(b["yaw_rad"]))
    local = np.array([[-hl, -hw], [hl, -hw], [hl, hw], [-hl, hw]], dtype=np.float64)
    rot = np.array([[c, s], [-s, c]], dtype=np.float64)
    return local @ rot + np.array([cx, cz], dtype=np.float64)


def _point_in_obb(px: float, pz: float, b: dict[str, Any], margin: float = 0.0) -> bool:
    dx = px - float(b["cx"])
    dz = pz - float(b["cz"])
    c, s = math.cos(-float(b["yaw_rad"])), math.sin(-float(b["yaw_rad"]))
    lx = dx * c - dz * s
    lz = dx * s + dz * c
    return (
        abs(lx) <= float(b["length_m"]) * 0.5 + margin
        and abs(lz) <= float(b["width_m"]) * 0.5 + margin
    )


def _obbs_overlap(a: dict[str, Any], b: dict[str, Any]) -> bool:
    """Exact 2D SAT + centroid containment overlap test for two rotated rectangles."""
    # Quick radius rejection
    ra = 0.5 * math.hypot(float(a["length_m"]), float(a["width_m"]))
    rb = 0.5 * math.hypot(float(b["length_m"]), float(b["width_m"]))
    dx = float(a["cx"]) - float(b["cx"])
    dz = float(a["cz"]) - float(b["cz"])
    dist = math.hypot(dx, dz)
    if dist > ra + rb:
        return False

    # Centroid inside other OBB -> definite duplicate
    if _point_in_obb(float(a["cx"]), float(a["cz"]), b, margin=0.3) or _point_in_obb(
        float(b["cx"]), float(b["cz"]), a, margin=0.3
    ):
        return True

    # Very close centers relative to smaller box width -> duplicate
    min_dim = min(float(a["width_m"]), float(b["width_m"]))
    if dist < 0.45 * min_dim:
        return True

    # 2D SAT with slight negative tolerance (-0.35 m) so touching row-houses are NOT falsely deduped!
    ca = _obb_corners_arr(a)
    cb = _obb_corners_arr(b)
    shrink = 0.40
    for yaw in (float(a["yaw_rad"]), float(b["yaw_rad"])):
        c, s = math.cos(yaw), math.sin(yaw)
        for ax, az in ((c, s), (-s, c)):
            pa = ca[:, 0] * ax + ca[:, 1] * az
            pb = cb[:, 0] * ax + cb[:, 1] * az
            ov = min(float(pa.max()), float(pb.max())) - max(float(pa.min()), float(pb.min()))
            if ov <= shrink:
                return False
    # Boxes genuinely penetrate > 0.4m along all 4 axes -> check if intersection is meaningful
    # Approximate overlap area by checking how many of 9 sample grid points of smaller box lie inside larger
    small, large = (a, b) if float(a["area_m2"]) <= float(b["area_m2"]) else (b, a)
    sc, ss = math.cos(float(small["yaw_rad"])), math.sin(float(small["yaw_rad"]))
    hl, hw = float(small["length_m"]) * 0.35, float(small["width_m"]) * 0.35
    hits = 0
    for u in (-1.0, 0.0, 1.0):
        for v in (-1.0, 0.0, 1.0):
            px = float(small["cx"]) + (u * hl) * sc - (v * hw) * ss
            pz = float(small["cz"]) + (u * hl) * ss + (v * hw) * sc
            if _point_in_obb(px, pz, large):
                hits += 1
    return hits >= 3  # >= ~33% of smaller building covered


def extract_corridor_building_footprints(
    osm_elements: list[dict[str, Any]],
    nodes_by_id: dict[int, dict[str, Any]],
    bbox: list[float],
    orig_lat: float,
    orig_lon: float,
    mainline_pts: list[dict[str, Any]] | np.ndarray,
    belt1_max_m: float = 40.0,
    belt2_max_m: float = 100.0,
    cache_dir: str = FOOTPRINTS_CACHE_DIR,
    timeout_s: float = 12.0,
    max_ms_download_mb: float = 25.0,
) -> dict[str, Any]:
    """Extract, classify, and deduplicate Belt 1 & Belt 2 footprints from OSM + Overture + MS."""
    pts_xz, s_arr, _y_arr = build_polyline_arrays(mainline_pts)
    if len(pts_xz) < 2:
        return {
            "belt_1_max_m": belt1_max_m,
            "belt_2_max_m": belt2_max_m,
            "sources_status": {"error": "Mainline polyline has < 2 points."},
            "counts": {"total": 0, "belt_1": 0, "belt_2": 0, "by_source": {}, "by_category": {}},
            "buildings": [],
        }

    s_min_clip = float(s_arr[0]) - 45.0
    s_max_clip = float(s_arr[-1]) + 45.0

    # --- Source 1: Primary OSM `building=*` ways ---
    osm_raw: list[dict[str, Any]] = []
    for el in osm_elements:
        if el.get("type") != "way":
            continue
        tags = el.get("tags") or {}
        if "building" not in tags:
            continue
        nds = el.get("nodes") or []
        ll = [
            (float(nodes_by_id[nid]["lat"]), float(nodes_by_id[nid]["lon"]))
            for nid in nds
            if nid in nodes_by_id
        ]
        if len(ll) >= 3:
            osm_raw.append({
                "id": f"osm_{el['id']}",
                "source": "osm",
                "sub_source": "osm_overpass",
                "tags": tags,
                "latlon": ll,
            })

    # --- Source 2: Overture Maps Buildings (PMTiles v3 primary + ArcGIS REST fallback) ---
    overture_raw, overture_status = fetch_overture_pmtiles_buildings(
        bbox, cache_dir=cache_dir, timeout_s=timeout_s
    )
    if not overture_raw and overture_status.get("status") != "ok":
        fb_raw, fb_status = fetch_arcgis_buildings_fallback(bbox, timeout_s=timeout_s)
        if fb_raw:
            overture_raw = fb_raw
            overture_status = {**fb_status, "primary_pmtiles_note": overture_status.get("error", "")}

    overture_ok = overture_status.get("status") == "ok" and len(overture_raw) > 0

    # --- Source 3: Microsoft GlobalMLBuildingFootprints ---
    ms_raw, ms_status = fetch_microsoft_buildings(
        bbox,
        cache_dir=cache_dir,
        timeout_s=timeout_s,
        max_download_mb=max_ms_download_mb if overture_ok else max(max_ms_download_mb, 45.0),
        overture_ok=overture_ok,
    )

    # Convert raw candidates to metric corridor OBB records inside Belt 1 & Belt 2
    def build_candidates(raw_items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for item in raw_items:
            pts_m = [latlon_to_metric(la, lo, orig_lat, orig_lon) for la, lo in item["latlon"]]
            obb = compute_polygon_obb(pts_m)
            if obb is None:
                continue
            s_m, lat_m, _y, dist_m = project_point_to_polyline(
                obb["cx"], obb["cz"], pts_xz, s_arr
            )
            abs_lat = abs(lat_m)
            if abs_lat > belt2_max_m or s_m < s_min_clip or s_m > s_max_clip:
                continue
            # Exclude tiny artifacts inside the road carriageway itself (< 9 m from centerline)
            if dist_m < 9.0 and obb["area_m2"] < 40.0:
                continue
            belt = 1 if abs_lat <= belt1_max_m else 2
            cat, est_floors, est_h = _classify_building_v6(
                item["tags"], obb["area_m2"], obb["length_m"], obb["width_m"], belt
            )
            out.append({
                "id": item["id"],
                "source": item["source"],
                "sub_source": item["sub_source"],
                "cx": obb["cx"],
                "cz": obb["cz"],
                "s_m": round(s_m, 1),
                "lat_m": round(lat_m, 1),
                "length_m": obb["length_m"],
                "width_m": obb["width_m"],
                "yaw_rad": obb["yaw_rad"],
                "area_m2": obb["area_m2"],
                "belt": belt,
                "est_floors": est_floors,
                "est_height_m": est_h,
                "category": cat,
                "polygon_xz": obb["polygon_xz"],
            })
        return out

    osm_cands = build_candidates(osm_raw)
    # Sort Overture & MS largest-first so full polygons beat tile-edge clipped slivers
    ov_cands = sorted(build_candidates(overture_raw), key=lambda b: -float(b["area_m2"]))
    ms_cands = sorted(build_candidates(ms_raw), key=lambda b: -float(b["area_m2"]))

    # Pure-NumPy AABB-accelerated spatial deduplication (OSM > Overture > Microsoft)
    kept: list[dict[str, Any]] = []
    kept_aabbs: list[list[float]] = []  # [min_x, max_x, min_z, max_z]

    def _aabb_of(b: dict[str, Any]) -> list[float]:
        r = 0.5 * math.hypot(float(b["length_m"]), float(b["width_m"])) + 0.5
        cx, cz = float(b["cx"]), float(b["cz"])
        return [cx - r, cx + r, cz - r, cz + r]

    def _try_insert(cands: list[dict[str, Any]], check_self: bool = False) -> tuple[int, int]:
        added = 0
        deduped = 0
        start_kept_n = len(kept)
        for cand in cands:
            ab = _aabb_of(cand)
            is_dup = False
            check_limit = len(kept) if check_self else start_kept_n
            if check_limit > 0:
                arr = np.asarray(kept_aabbs[:check_limit], dtype=np.float64)
                mask = (
                    (arr[:, 1] >= ab[0])
                    & (arr[:, 0] <= ab[1])
                    & (arr[:, 3] >= ab[2])
                    & (arr[:, 2] <= ab[3])
                )
                for idx in np.where(mask)[0]:
                    if _obbs_overlap(cand, kept[int(idx)]):
                        is_dup = True
                        break
            if is_dup:
                deduped += 1
            else:
                kept.append(cand)
                kept_aabbs.append(ab)
                added += 1
        return added, deduped

    osm_added, osm_dedup = _try_insert(osm_cands, check_self=True)
    ov_added, ov_dedup = _try_insert(ov_cands, check_self=True)
    ms_added, ms_dedup = _try_insert(ms_cands, check_self=True)

    # Sort final list cleanly by (s_m, lat_m)
    kept.sort(key=lambda b: (b["s_m"], b["lat_m"]))

    by_source: dict[str, int] = {"osm": 0, "overture": 0, "microsoft": 0}
    by_sub_source: dict[str, int] = {}
    by_category: dict[str, int] = {"residential": 0, "shophouse": 0, "industrial": 0, "commercial": 0}
    belt_1_cnt = 0
    belt_2_cnt = 0
    for b in kept:
        by_source[b["source"]] = by_source.get(b["source"], 0) + 1
        by_sub_source[b["sub_source"]] = by_sub_source.get(b["sub_source"], 0) + 1
        by_category[b["category"]] = by_category.get(b["category"], 0) + 1
        if b["belt"] == 1:
            belt_1_cnt += 1
        else:
            belt_2_cnt += 1

    sources_status = {
        "osm": {
            "status": "ok",
            "raw_in_bbox": len(osm_raw),
            "corridor_candidates": len(osm_cands),
            "kept_count": osm_added,
            "deduped_count": osm_dedup,
        },
        "overture": {
            **overture_status,
            "corridor_candidates": len(ov_cands),
            "kept_count": ov_added,
            "deduped_against_osm_or_tile": ov_dedup,
        },
        "microsoft": {
            **ms_status,
            "corridor_candidates": len(ms_cands),
            "kept_count": ms_added,
            "deduped_count": ms_dedup,
        },
    }

    return {
        "belt_1_max_m": belt1_max_m,
        "belt_2_max_m": belt2_max_m,
        "sources_status": sources_status,
        "counts": {
            "total": len(kept),
            "belt_1": belt_1_cnt,
            "belt_2": belt_2_cnt,
            "by_source": by_source,
            "by_sub_source": by_sub_source,
            "by_category": by_category,
        },
        "buildings": kept,
    }
