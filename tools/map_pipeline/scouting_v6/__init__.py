"""Modular Geo Scouting Pipeline v6 (ADR-0008 Rev 6.0) for Bus Simulator Viet Nam.

Pure Python stdlib + PIL + NumPy modules:
  - building_footprints.py      : Multi-source Belt 1/2 footprints (OSM + Overture + Microsoft)
  - orthophoto_metric.py        : Crisp metric z18 orthophoto overlays (bands, roads, footprints)
  - ground_surface_classifier.py: Pixel + OSM setback paved_lots & terrain_zones proposals
"""

from __future__ import annotations

import math
import os
import re
import unicodedata
from typing import Any

import numpy as np

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
STAGING_GEO_DIR = os.path.join(REPO_ROOT, "_staging", "geo")
SAT_CACHE_DIR = os.path.join(STAGING_GEO_DIR, "satellite")
FOOTPRINTS_CACHE_DIR = os.path.join(STAGING_GEO_DIR, "footprints_cache")

EMOJI_RE = re.compile(
    r"[\U0001F300-\U0001FAFF\u2600-\u27BF\u2300-\u23FF\u25A0-\u25FF\uFE0F]"
)

# ADR-0008 Political & Commercial IP Neutrality scrub list for generated labels
# Evaluated against NFKD-folded ASCII (with d/D mapping) so Vietnamese diacritics never bypass.
_SENSITIVE_OR_BRAND_PATTERNS = (
    re.compile(
        r"\b(ubnd|uy\s*ban|hdnd|hoi\s*dong\s*nhan\s*dan|mat\s*tran\s*to\s*quoc|"
        r"dang\s*uy|dang\s*cong\s*san|cong\s*an|canh\s*sat|quan\s*doi|bo\s*doi|"
        r"doanh\s*trai|quan\s*su|ban\s*chi\s*huy|toa\s*an|vien\s*kiem\s*sat|"
        r"co\s*to\s*quoc|co\s*dang|khau\s*hieu\s*chinh\s*tri|"
        r"national\s*flag|communist\s*party|government\s*headquarters|"
        r"chua|nha\s*tho|giao\s*xu|dinh\s*than|den\s*tho|tu\s*vien|thanh\s*that)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(petrolimex|pvoil|sai\s*gon\s*petro|comeco|shell|caltex|totalenergies|mobil\s*1|"
        r"gemadept|maersk|msc|evergreen|cosco|castrol|red\s*bull|thaco|hyundai|"
        r"honda|toyota|ford|mazda|suzuki|mercedes|bmw|kia|vinfast|maxxis|"
        r"michelin|bridgestone|ud\s*trucks|faw|viet[\-\s]tiep|hs\s*global|bcons|"
        r"viettel|vnpt|mobifone|fpt\s*shop|the\s*gioi\s*di\s*dong|bach\s*hoa\s*xanh|"
        r"dien\s*may\s*xanh|vinamilk|coca(?:[\-\s]cola)?|pepsi(?:co)?|heineken|"
        r"sabeco|habeco|carlsberg|suntory|acecook|masan|lotte|big\s*c|aeon|"
        r"winmart|vinmart|gs25|familymart|ministop|7[\-\s]?eleven|mega\s*market|"
        r"circle\s*k|highlands|starbucks|kfc|mcdonald|cgv|bhd|grab|shopee|lazada|"
        r"nestle|unilever|ajinomoto|cargill|samsung|lg|bosch|siemens|mitsubishi|"
        r"isuzu|hino|fuso|scania|volvo|panasonic|hitachi|toshiba|sharp|sanyo|"
        r"daikin|yazaki|nidec|canon|brother|fujitsu|komatsu|caterpillar|"
        r"cadivi|taya|vedan|sonadezi|"
        r"vietcombank|vietinbank|bidv|agribank|techcombank|sacombank|vpbank|"
        r"mbbank|hdbank|tpbank|shinhan|eximbank)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"(?<!\w)(?:j&t(?:\s+express)?|co\.?op\s*mart|go!)(?!\w)",
        re.IGNORECASE,
    ),
)


def strip_emojis(text: str) -> str:
    """Remove any forbidden Unicode emoji/dingbat codepoints (0-Emoji Gate)."""
    if not text:
        return ""
    return EMOJI_RE.sub("", str(text)).strip()


def fold_vietnamese_diacritics(text: str) -> str:
    """Fold Vietnamese Unicode diacritics via NFKD + Mn strip + d/D mapping."""
    if not text:
        return ""
    mapped = str(text).replace("\u0111", "d").replace("\u0110", "D")
    decomposed = unicodedata.normalize("NFKD", mapped)
    return "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")


def sanitize_geo_label(raw_name: str, fallback: str = "") -> str:
    """Sanitize an OSM/Overture label to comply with 0-Emoji and ADR-0008 neutrality."""
    cleaned = strip_emojis(raw_name)
    safe_fallback = strip_emojis(fallback)
    if not cleaned:
        return safe_fallback
    folded = fold_vietnamese_diacritics(cleaned)
    for pat in _SENSITIVE_OR_BRAND_PATTERNS:
        if pat.search(cleaned) or pat.search(folded):
            return safe_fallback
    return cleaned


def make_artifact_stem(seg_id: str, km_tag: str = "") -> str:
    """Create clean artifact stems such as 'seg_02_km01' from seg_id + km_tag."""
    seg_clean = re.sub(r"[^a-zA-Z0-9_]+", "_", seg_id.strip()).strip("_")
    km_clean = re.sub(r"[^a-zA-Z0-9_]+", "_", km_tag.strip()).strip("_")
    m_seg = re.match(r"^(seg_\d+)(?:_|$)", seg_clean)
    if km_clean and m_seg:
        return f"{m_seg.group(1)}_{km_clean}"
    if km_clean:
        if seg_clean.endswith(f"_{km_clean}"):
            return seg_clean
        return f"{seg_clean}_{km_clean}"
    return seg_clean


def latlon_to_metric(
    lat: float, lon: float, orig_lat: float, orig_lon: float
) -> tuple[float, float]:
    """Local tangent plane projection (meters): X = East, Z = South (-North)."""
    r_earth = 6378137.0
    d_lat = math.radians(lat - orig_lat)
    d_lon = math.radians(lon - orig_lon)
    cos_lat = math.cos(math.radians(orig_lat))
    return round(d_lon * r_earth * cos_lat, 3), round(-d_lat * r_earth, 3)


def metric_to_latlon(
    x_m: float, z_m: float, orig_lat: float, orig_lon: float
) -> tuple[float, float]:
    """Inverse tangent plane projection from Godot metric XZ back to WGS84 lat/lon."""
    r_earth = 6378137.0
    cos_lat = math.cos(math.radians(orig_lat))
    lat = orig_lat + math.degrees(-z_m / r_earth)
    lon = orig_lon + math.degrees(x_m / (r_earth * cos_lat))
    return lat, lon


def latlon_to_tile_float(lat_deg: float, lon_deg: float, z: int) -> tuple[float, float]:
    """WGS84 lat/lon to floating-point Web Mercator slippy tile coordinates."""
    lat_clamped = max(-85.05112878, min(85.05112878, lat_deg))
    lat_rad = math.radians(lat_clamped)
    n = 2.0 ** z
    x = (lon_deg + 180.0) / 360.0 * n
    y = (1.0 - math.asinh(math.tan(lat_rad)) / math.pi) / 2.0 * n
    return x, y


def tile_to_latlon(tx: float, ty: float, z: int) -> tuple[float, float]:
    """Inverse Web Mercator slippy tile coordinates to WGS84 lat/lon."""
    n = 2.0 ** z
    lon = tx / n * 360.0 - 180.0
    lat = math.degrees(math.atan(math.sinh(math.pi * (1.0 - 2.0 * ty / n))))
    return lat, lon


def build_polyline_arrays(
    mainline_pts: list[dict[str, Any]] | list[list[float]] | np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Extract (pts_xz [N,2], s_arr [N], y_arr [N]) from mainline dicts or XZ lists."""
    if isinstance(mainline_pts, np.ndarray):
        pts_xz = mainline_pts[:, :2].astype(np.float64)
        lens = np.hypot(np.diff(pts_xz[:, 0]), np.diff(pts_xz[:, 1]))
        s_arr = np.concatenate([[0.0], np.cumsum(lens)])
        y_arr = np.zeros(len(pts_xz), dtype=np.float64)
        return pts_xz, s_arr, y_arr

    xs, zs, ss, ys = [], [], [], []
    has_s = True
    for item in mainline_pts:
        if isinstance(item, dict):
            xs.append(float(item["x"]))
            zs.append(float(item["z"]))
            ys.append(float(item.get("y", 0.0)))
            if "s_m" in item:
                ss.append(float(item["s_m"]))
            else:
                has_s = False
        else:
            xs.append(float(item[0]))
            if len(item) >= 3:
                ys.append(float(item[1]))
                zs.append(float(item[2]))
            else:
                ys.append(0.0)
                zs.append(float(item[1]))
            has_s = False

    pts_xz = np.column_stack([xs, zs]).astype(np.float64) if xs else np.zeros((0, 2), dtype=np.float64)
    y_arr = np.array(ys, dtype=np.float64) if ys else np.zeros(0, dtype=np.float64)
    if has_s and len(ss) == len(pts_xz):
        s_arr = np.array(ss, dtype=np.float64)
    elif len(pts_xz) >= 2:
        lens = np.hypot(np.diff(pts_xz[:, 0]), np.diff(pts_xz[:, 1]))
        s_arr = np.concatenate([[0.0], np.cumsum(lens)])
    else:
        s_arr = np.zeros(len(pts_xz), dtype=np.float64)
    return pts_xz, s_arr, y_arr


def project_point_to_polyline(
    px: float,
    pz: float,
    pts_xz: np.ndarray,
    s_arr: np.ndarray,
    y_arr: np.ndarray | None = None,
) -> tuple[float, float, float, float]:
    """Project metric XZ point onto mainline polyline.

    Returns (s_m, signed_lat_m, y_interp, dist_m) where signed_lat_m > 0 is
    to the right of forward travel in Godot XZ (right = (-dz, dx)/len).
    """
    n = len(pts_xz)
    if n == 0:
        return 0.0, 0.0, 0.0, 1e9
    if n == 1:
        d = math.hypot(px - float(pts_xz[0, 0]), pz - float(pts_xz[0, 1]))
        y0 = float(y_arr[0]) if y_arr is not None and len(y_arr) > 0 else 0.0
        return float(s_arr[0]), d, y0, d

    ax = pts_xz[:-1, 0]
    az = pts_xz[:-1, 1]
    dx = pts_xz[1:, 0] - ax
    dz = pts_xz[1:, 1] - az
    l2 = dx * dx + dz * dz
    safe_l2 = np.where(l2 > 1e-8, l2, 1.0)
    t = np.clip(((px - ax) * dx + (pz - az) * dz) / safe_l2, 0.0, 1.0)
    qx = ax + dx * t
    qz = az + dz * t
    ex = px - qx
    ez = pz - qz
    d2 = ex * ex + ez * ez
    idx = int(np.argmin(d2))
    dist = math.sqrt(float(d2[idx]))
    ti = float(t[idx])
    s_val = float(s_arr[idx]) + ti * (float(s_arr[idx + 1]) - float(s_arr[idx]))
    seg_len = math.sqrt(float(l2[idx])) if float(l2[idx]) > 1e-8 else 1.0
    rx = -float(dz[idx]) / seg_len
    rz = float(dx[idx]) / seg_len
    signed_lat = float(ex[idx]) * rx + float(ez[idx]) * rz
    if y_arr is not None and len(y_arr) == n:
        y_val = float(y_arr[idx]) + ti * (float(y_arr[idx + 1]) - float(y_arr[idx]))
    else:
        y_val = 0.0
    return s_val, signed_lat, y_val, dist


def project_points_batch(
    pts_query: np.ndarray,
    pts_xz: np.ndarray,
    s_arr: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Vectorized projection of [M, 2] points onto [N, 2] mainline polyline.

    Returns (s_out [M], signed_lat_out [M], dist_out [M]).
    """
    m = len(pts_query)
    if m == 0 or len(pts_xz) < 2:
        return np.zeros(m), np.zeros(m), np.full(m, 1e9)

    ax = pts_xz[:-1, 0][None, :]
    az = pts_xz[:-1, 1][None, :]
    dx = (pts_xz[1:, 0] - pts_xz[:-1, 0])[None, :]
    dz = (pts_xz[1:, 1] - pts_xz[:-1, 1])[None, :]
    l2 = dx * dx + dz * dz
    safe_l2 = np.where(l2 > 1e-8, l2, 1.0)
    seg_len = np.sqrt(safe_l2)
    ds_seg = (s_arr[1:] - s_arr[:-1])[None, :]

    s_out = np.empty(m, dtype=np.float64)
    lat_out = np.empty(m, dtype=np.float64)
    dist_out = np.empty(m, dtype=np.float64)

    # Chunk queries to keep memory bounded even on large grids
    chunk = 4096
    for i0 in range(0, m, chunk):
        i1 = min(m, i0 + chunk)
        px = pts_query[i0:i1, 0:1]
        pz = pts_query[i0:i1, 1:2]
        t = np.clip(((px - ax) * dx + (pz - az) * dz) / safe_l2, 0.0, 1.0)
        ex = px - (ax + dx * t)
        ez = pz - (az + dz * t)
        d2 = ex * ex + ez * ez
        idx = np.argmin(d2, axis=1)
        rows = np.arange(i1 - i0)
        ti = t[rows, idx]
        ex_b = ex[rows, idx]
        ez_b = ez[rows, idx]
        sl = seg_len[0, idx]
        rx = -dz[0, idx] / sl
        rz = dx[0, idx] / sl
        s_out[i0:i1] = s_arr[idx] + ti * ds_seg[0, idx]
        lat_out[i0:i1] = ex_b * rx + ez_b * rz
        dist_out[i0:i1] = np.sqrt(d2[rows, idx])

    return s_out, lat_out, dist_out
