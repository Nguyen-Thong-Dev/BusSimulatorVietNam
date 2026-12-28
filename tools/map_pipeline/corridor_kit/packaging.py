"""Sector packaging, neutrality/emoji audit, SHA-256 survey evidence & manifest sync (Rev 6.1).

Unifies NFKD-folded political/brand neutrality + 0-Emoji auditing, multi-km slice merging,
frontier turnaround stripping for incremental km builds, end-to-end sector validation, and
idempotent atomic updates of route_manifest.json + data/route_manifests/<route>.json.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import json
import math
import os
import re
from typing import Any, Callable, Sequence
import unicodedata

from .clearance import RoadClearanceIndex, min_edge_turn_radius
from .geometry import CorridorFrame, clamp
from .scenery import make_verge_clutter_config, verify_qcvn_traffic_lights

try:
    from v024_seg01_seamless.junction_builder import audit_road_overlaps
except ImportError:  # pragma: no cover - package-relative fallback
    from ..v024_seg01_seamless.junction_builder import audit_road_overlaps

_DEFAULT_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
EMOJI_RE = re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u27BF\u2300-\u23FF\u25A0-\u25FF\uFE0F]")

# Unified NFKD-folded political, military, religious & real-brand regex (scouting_v6 + seg02_km02 + static_audit).
NEUTRALITY_RE = re.compile(
    r"(?:\b(?:"
    r"ubnd|uy\s*ban(?:\s*nhan\s*dan)?|hdnd|hoi\s*dong\s*nhan\s*dan|mat\s*tran\s*to\s*quoc|"
    r"dang\s*uy|dang\s*cong\s*san|cong\s*an(?:\s*phuong)?|don\s*cong\s*an|canh\s*sat|"
    r"quan\s*doi|bo\s*doi|doanh\s*trai(?:\s*quan\s*doi)?|quan\s*su|ban\s*chi\s*huy(?:\s*quan\s*su)?|"
    r"toa\s*an|vien\s*kiem\s*sat|co\s*to\s*quoc|co\s*dang|khau\s*hieu\s*chinh\s*tri|"
    r"national\s*flag|communist\s*party|government\s*headquarters|"
    r"chua|nha\s*tho|giao\s*xu|dinh\s*than|den\s*tho|tu\s*vien|thanh\s*that|"
    r"petrolimex|pvoil|sai\s*gon\s+petro|saigon\s+petro|comeco|shell(?:\s+station)?|caltex|totalenergies|"
    r"mobil\s*1|gemadept|maersk|msc|evergreen|cosco|castrol|red\s*bull|thaco|hyundai|honda|toyota|ford|"
    r"mazda|suzuki|mercedes|bmw|peugeot|kia|vinfast|maxxis|michelin|bridgestone|ud\s+trucks|faw|viet[\-\s]tiep|"
    r"hs\s+global|bcons|viettel|vnpt|mobifone|fpt\s+shop|the\s+gioi\s+di\s+dong|bach\s+hoa\s+xanh|"
    r"dien\s+may\s+xanh|vinamilk|coca(?:[\-\s]cola)?|pepsi(?:co)?|heineken|sabeco|habeco|carlsberg|"
    r"suntory|acecook|masan|lotte|big\s+c|aeon|winmart|vinmart|gs25|familymart|ministop|7[\-\s]?eleven|"
    r"mega\s+market|circle\s+k|highlands|starbucks|kfc|mcdonald|cgv|bhd|grab|shopee|lazada|nestle|unilever|"
    r"ajinomoto|cargill|samsung|lg|bosch|siemens|mitsubishi|isuzu|hino|fuso|scania|volvo|panasonic|hitachi|"
    r"toshiba|sharp|sanyo|daikin|yazaki|nidec|canon|brother|fujitsu|komatsu|caterpillar|cadivi|taya|vedan|"
    r"sonadezi|vingal|trago|nippon|syngenta|fusheng|kobelco|tung\s+kuang|sitto|happy\s+cook|seah|dielac|"
    r"pinaco|bluescope|tasco|hisamitsu|salonpas|vinacafe|mabuchi|sasu|vietcombank|vietinbank|bidv|agribank|"
    r"techcombank|sacombank|vpbank|mbbank|hdbank|tpbank|shinhan|eximbank"
    r")\b)|(?:(?<!\w)(?:j&t(?:\s+express)?|co\.?op\s*mart|go!|c\.p\.)(?!\w))",
    re.IGNORECASE,
)

_ID_MERGED_FIELDS = (
    "nodes", "edges", "junction_aprons", "hero_placements", "paved_lots",
    "terrain_zones", "scenic_roads", "horizon_25d_ribbons", "interact_zones",
)
_CONCAT_FIELDS = (
    "buildings", "foliage", "props", "overhead_wires", "fences", "guardrail_spans",
    "retaining_walls", "river_polygons", "bridge_spans", "landuse_zones", "median_breaks", "crosswalks",
)


def fold_vietnamese_diacritics(text: str) -> str:
    """Fold Vietnamese Unicode diacritics via NFKD + Mn strip + d/D mapping."""
    if not text:
        return ""
    decomposed = unicodedata.normalize("NFKD", str(text).replace("\u0111", "d").replace("\u0110", "D"))
    return "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")


def audit_text_neutrality_and_emoji(text: str) -> list[str]:
    """Audit text for forbidden emojis and political/brand terms (returns [] when clean)."""
    if not text:
        return []
    violations, seen = [], set()
    for m in EMOJI_RE.finditer(text):
        key = f"forbidden_emoji:U+{ord(m.group(0)[0]):04X}"
        if key not in seen:
            seen.add(key)
            violations.append(key)
    for src in (text, fold_vietnamese_diacritics(text)):
        for m in NEUTRALITY_RE.finditer(src):
            key = f"forbidden_neutrality_term:{m.group(0).strip().lower()}"
            if key not in seen:
                seen.add(key)
                violations.append(key)
    return violations


def compute_sha256(path: str) -> str:
    """Compute lowercase 64-hex SHA-256 digest of a file using 1 MiB streaming reads."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1048576):
            h.update(chunk)
    return h.hexdigest()


def _to_repo_rel(path_str: str, repo_root: str) -> str:
    if os.path.isabs(path_str):
        rel = os.path.relpath(path_str, repo_root).replace("\\", "/")
        if not rel.startswith(".."):
            return rel
    return str(path_str).replace("\\", "/").strip()


def _resolve_abs(path_str: str, repo_root: str) -> str:
    return path_str if os.path.isabs(path_str) else os.path.join(repo_root, path_str)


def build_km_survey_evidence(
    blueprint_path: str, streetview_dir: str, samples_spec: Sequence[Any],
    satellite_refs: Sequence[str], sat_dir: str, geo_scouting_ref: str,
    counts: dict[str, Any], vertical_profile_lock: dict[str, Any] | bool,
    dem_source: dict[str, Any], staging_archived: bool = False, repo_root: str | None = None,
) -> dict[str, Any]:
    """Validate Stage A Fishbone evidence on disk & emit a compliant survey_evidence entry."""
    root = os.path.abspath(repo_root or _DEFAULT_REPO_ROOT)
    bp_abs = _resolve_abs(blueprint_path, root)
    if not os.path.isfile(bp_abs):
        raise FileNotFoundError(f"Missing blueprint file: {bp_abs}")
    sv_abs, sat_abs, geo_abs = _resolve_abs(streetview_dir, root), _resolve_abs(sat_dir, root), _resolve_abs(geo_scouting_ref, root)
    if not staging_archived and not os.path.isfile(geo_abs):
        raise FileNotFoundError(f"Missing geo_scouting_ref file: {geo_abs}")

    samples, seen_files, seen_hashes, seen_flanks = [], set(), set(), set()
    for item in samples_spec:
        if isinstance(item, dict):
            fname, flank, pre = str(item["file"]).strip(), str(item["flank"]).strip().lower(), str(item.get("sha256") or "").strip().lower()
        else:
            fname, flank, pre = str(item[0]).strip(), str(item[1]).strip().lower(), ""
        fp = os.path.join(sv_abs, fname)
        if os.path.isfile(fp):
            digest = compute_sha256(fp)
        elif staging_archived and len(pre) == 64:
            digest = pre
        else:
            raise FileNotFoundError(f"Missing Street View evidence file: {fp}")
        seen_files.add(fname); seen_hashes.add(digest)
        if flank:
            seen_flanks.add(flank)
        samples.append({"file": fname, "sha256": digest, "flank": flank})

    if len(seen_files) < 8 or len(seen_hashes) < 8:
        raise ValueError(f"survey_evidence needs >= 8 unique files & SHA-256 digests (got {len(seen_files)}/{len(seen_hashes)}).")
    if not ("left" in seen_flanks and "right" in seen_flanks):
        raise ValueError(f"survey_evidence samples must cover left & right flanks (got {sorted(seen_flanks)}).")

    sat_list = [str(s).strip() for s in satellite_refs]
    if not staging_archived:
        for sref in sat_list:
            if not os.path.isfile(os.path.join(sat_abs, sref)):
                raise FileNotFoundError(f"Missing satellite reference file: {os.path.join(sat_abs, sref)}")

    entry: dict[str, Any] = {
        "blueprint_path": _to_repo_rel(blueprint_path, root), "streetview_dir": _to_repo_rel(streetview_dir, root),
        "streetview_stops": int(counts["streetview_stops"]), "streetview_captures": int(counts["streetview_captures"]),
        "dual_flank_verified": bool(counts.get("dual_flank_verified", True)),
        "flank_left_captures": int(counts["flank_left_captures"]), "flank_right_captures": int(counts["flank_right_captures"]),
        "opposite_dir_captures": int(counts["opposite_dir_captures"]), "streetview_sha256_samples": samples,
        "satellite_refs": sat_list, "geo_scouting_ref": _to_repo_rel(geo_scouting_ref, root),
        "vertical_profile_lock": dict(vertical_profile_lock) if isinstance(vertical_profile_lock, dict) else bool(vertical_profile_lock),
        "dem_source": dict(dem_source), "staging_archived": bool(staging_archived),
    }
    for opt_k in ("side_road_captures", "belt2_axis_captures"):
        if opt_k in counts:
            entry[opt_k] = int(counts[opt_k])
    if counts.get("side_road_survey_note") and str(counts["side_road_survey_note"]).strip():
        entry["side_road_survey_note"] = str(counts["side_road_survey_note"]).strip()
    return entry


@dataclass
class KmSlice:
    """Composable per-km data slice merged into a single sector JSON payload."""

    km_key: str = ""
    nodes: list[dict[str, Any]] = field(default_factory=list)
    edges: list[dict[str, Any]] = field(default_factory=list)
    junction_aprons: list[dict[str, Any]] = field(default_factory=list)
    hero_placements: list[dict[str, Any]] = field(default_factory=list)
    buildings: list[dict[str, Any]] = field(default_factory=list)
    foliage: list[dict[str, Any]] = field(default_factory=list)
    props: list[dict[str, Any]] = field(default_factory=list)
    overhead_wires: list[dict[str, Any]] = field(default_factory=list)
    fences: list[dict[str, Any]] = field(default_factory=list)
    guardrail_spans: list[dict[str, Any]] = field(default_factory=list)
    retaining_walls: list[dict[str, Any]] = field(default_factory=list)
    river_polygons: list[dict[str, Any]] = field(default_factory=list)
    bridge_spans: list[dict[str, Any]] = field(default_factory=list)
    paved_lots: list[dict[str, Any]] = field(default_factory=list)
    landuse_zones: list[dict[str, Any]] = field(default_factory=list)
    terrain_zones: list[dict[str, Any]] = field(default_factory=list)
    scenic_roads: list[dict[str, Any]] = field(default_factory=list)
    horizon_25d_ribbons: list[dict[str, Any]] = field(default_factory=list)
    median_breaks: list[dict[str, Any]] = field(default_factory=list)
    crosswalks: list[dict[str, Any]] = field(default_factory=list)
    road_details: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    interact_zones: list[dict[str, Any]] = field(default_factory=list)
    survey_evidence: dict[str, dict[str, Any]] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> KmSlice:
        rg = data.get("road_graph") if isinstance(data.get("road_graph"), dict) else {}
        kwargs: dict[str, Any] = {
            "km_key": str(data.get("km_key", "")),
            "nodes": list(data.get("nodes") or rg.get("nodes") or []),
            "edges": list(data.get("edges") or rg.get("edges") or []),
            "road_details": {k: list(v) for k, v in (data.get("road_details") or {}).items() if isinstance(v, list)},
            "survey_evidence": {k: dict(v) for k, v in (data.get("survey_evidence") or {}).items() if isinstance(v, dict)},
        }
        for fname in (*_ID_MERGED_FIELDS[2:], *_CONCAT_FIELDS):
            kwargs[fname] = list(data.get(fname) or [])
        return cls(**kwargs)


def _merge_by_id(dest: list[dict[str, Any]], items: Sequence[dict[str, Any]]) -> None:
    id_pos = {str(it["id"]): i for i, it in enumerate(dest) if isinstance(it, dict) and str(it.get("id") or "")}
    for it in items:
        iid = str(it.get("id") or "") if isinstance(it, dict) else ""
        if iid and iid in id_pos:
            dest[id_pos[iid]] = it
        else:
            if iid:
                id_pos[iid] = len(dest)
            dest.append(it)


def merge_km_slices(base_meta: dict[str, Any], km_slices: Sequence[KmSlice | dict[str, Any]]) -> dict[str, Any]:
    """Merge per-km slices into 1 unified Map Engine v2 sector JSON payload."""
    slices = [s if isinstance(s, KmSlice) else KmSlice.from_dict(s) for s in km_slices]
    merged: dict[str, list[dict[str, Any]]] = {k: [] for k in (*_ID_MERGED_FIELDS, *_CONCAT_FIELDS)}
    survey_ev: dict[str, dict[str, Any]] = {}
    road_details = {k: [] for k in ("lane_arrows", "stop_lines", "box_junctions", "bay_markings", "storm_grates")}
    for sl in slices:
        for fname in _ID_MERGED_FIELDS:
            _merge_by_id(merged[fname], getattr(sl, fname))
        for fname in _CONCAT_FIELDS:
            merged[fname].extend(getattr(sl, fname))
        for rk, rv in sl.road_details.items():
            road_details.setdefault(rk, []).extend(rv)
        survey_ev.update(sl.survey_evidence)

    c_in, c_out = base_meta["connector_in"], base_meta["connector_out"]
    s_start, s_end = float(base_meta["s_start_m"]), float(base_meta["s_end_m"])
    payload: dict[str, Any] = {
        "sector_id": str(base_meta["sector_id"]), "route_id": str(base_meta["route_id"]),
        "format_version": int(base_meta.get("format_version", 2)), "seam_audit_version": int(base_meta.get("seam_audit_version", 2)),
        "stage": str(base_meta["stage"]), "index": int(base_meta.get("index", 0)),
        "s_start_m": s_start, "s_end_m": s_end, "total_length_m": float(base_meta.get("total_length_m", s_end - s_start)),
        "water_y_m": float(base_meta.get("water_y_m", 1.8)), "origin_gps": base_meta["origin_gps"],
        "bbox_metric_xz": base_meta["bbox_metric_xz"], "connector_in": c_in, "connector_out": c_out,
        "survey_evidence": survey_ev, "dem_heightfield": base_meta["dem_heightfield"],
        "road_graph": {"nodes": merged["nodes"], "edges": merged["edges"], "sector_connectors": {"in": c_in, "out": c_out}},
        "hero_pois": merged["hero_placements"], "verge_clutter": base_meta.get("verge_clutter") or make_verge_clutter_config(),
        "median_planters": bool(base_meta.get("median_planters", False)), "road_details": road_details,
        "city_blocks": [], "treeline_curtains": [],
    }
    for fname in (*_ID_MERGED_FIELDS[2:], *_CONCAT_FIELDS):
        payload[fname] = merged[fname]
    return payload


def load_sector_prefix_and_strip_frontier(
    sector_json_path: str, retire_edge_ids: Sequence[str] = (), retire_apron_ids: Sequence[str] = (),
    retire_interact_ids: Sequence[str] = (), strip_barrier_stub_edges: Sequence[str] = (),
    retire_node_ids: Sequence[str] = (), retire_scenic_ids: Sequence[str] = (), retire_horizon_ids: Sequence[str] = (),
) -> dict[str, Any]:
    """Load a locked sector JSON prefix and cleanly strip retired frontier loops/barriers/zones."""
    with open(sector_json_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    ret_edges, ret_aprons, ret_interacts = set(retire_edge_ids), set(retire_apron_ids), set(retire_interact_ids)
    stub_edges, ret_nodes = set(strip_barrier_stub_edges), set(retire_node_ids)
    ret_scenic, ret_horizons = set(retire_scenic_ids), set(retire_horizon_ids)

    rg = data.get("road_graph") or {}
    orig_edges = list(rg.get("edges") or [])
    kept_edges = [e for e in orig_edges if str(e.get("id", "")) not in ret_edges]
    retired_n = {str(e[k]) for e in orig_edges if str(e.get("id", "")) in ret_edges for k in ("from", "to") if e.get(k)}
    kept_n = {str(e[k]) for e in kept_edges for k in ("from", "to") if e.get(k)}
    drop_n = ret_nodes | (retired_n - kept_n)
    rg["edges"] = kept_edges
    rg["nodes"] = [n for n in (rg.get("nodes") or []) if str(n.get("id", "")) not in drop_n]
    data["road_graph"] = rg

    data["junction_aprons"] = [a for a in (data.get("junction_aprons") or []) if str(a.get("id", "")) not in ret_aprons]
    data["interact_zones"] = [
        z for z in (data.get("interact_zones") or [])
        if str(z.get("id", "")) not in ret_interacts and str(z.get("trigger_id", "")) not in ret_interacts
    ]
    if stub_edges:
        data["props"] = [
            p for p in (data.get("props") or [])
            if not (str(p.get("asset") or p.get("asset_type") or "") == "prop_vn_roadwork_barrier" and str(p.get("stub_edge_id") or "") in stub_edges)
        ]
    if ret_scenic:
        data["scenic_roads"] = [s for s in (data.get("scenic_roads") or []) if str(s.get("id", "")) not in ret_scenic]
    if ret_horizons:
        data["horizon_25d_ribbons"] = [h for h in (data.get("horizon_25d_ribbons") or []) if str(h.get("id", "")) not in ret_horizons]
    return data


def _sample_dem_hf_bilinear(dem_hf: dict[str, Any], x: float, z: float) -> float:
    rows, nx, nz = dem_hf["rows_s_to_n"], int(dem_hf["nx"]), int(dem_hf["nz"])
    fx = clamp((x - float(dem_hf["x_min"])) / max(float(dem_hf["x_max"]) - float(dem_hf["x_min"]), 1e-6), 0.0, 1.0) * (nx - 1)
    fz = clamp((float(dem_hf["z_max"]) - z) / max(float(dem_hf["z_max"]) - float(dem_hf["z_min"]), 1e-6), 0.0, 1.0) * (nz - 1)
    ix0, iz0 = int(math.floor(fx)), int(math.floor(fz))
    ix1, iz1 = min(ix0 + 1, nx - 1), min(iz0 + 1, nz - 1)
    tx, tz = fx - ix0, fz - iz0
    return ((float(rows[iz0][ix0]) * (1.0 - tx) + float(rows[iz0][ix1]) * tx) * (1.0 - tz)
            + (float(rows[iz1][ix0]) * (1.0 - tx) + float(rows[iz1][ix1]) * tx) * tz)


def validate_sector_payload(
    sector_payload: dict[str, Any], road_idx: RoadClearanceIndex | None = None,
    corridor: CorridorFrame | None = None, y_fn: Callable[[float], float] | None = None,
    max_step_m: float = 0.025, min_turn_radius_m: float = 21.5,
    min_foliage_sw_clearance_m: float = 0.10, max_dem_poke_m: float = -0.02,
) -> dict[str, Any]:
    """Run full ADR-0008 Rev 6.1 structural, neutrality, seam, QCVN, foliage & DEM validation."""
    text_issues = audit_text_neutrality_and_emoji(json.dumps(sector_payload, ensure_ascii=False, separators=(",", ":")))
    if text_issues:
        raise AssertionError(f"Neutrality/0-Emoji audit failed: {text_issues[:8]}")
    if sector_payload.get("city_blocks") or sector_payload.get("treeline_curtains"):
        raise AssertionError("city_blocks and treeline_curtains must be [].")
    vc = sector_payload.get("verge_clutter")
    if not (isinstance(vc, dict) and vc.get("enabled") is True and len(vc.get("types") or []) >= 2):
        raise AssertionError("verge_clutter must be enabled with >= 2 tuft types.")

    edges = (sector_payload.get("road_graph") or {}).get("edges") or []
    aprons, scenic = sector_payload.get("junction_aprons") or [], sector_payload.get("scenic_roads") or []
    r_idx = road_idx if road_idx is not None else RoadClearanceIndex(edges, scenic, aprons)

    ov = audit_road_overlaps(edges, aprons, max_allowed_step_m=max_step_m)
    if ov["overlap_count"] != 0 or ov["apron_issue_count"] != 0 or ov["max_step_m"] > max_step_m:
        raise AssertionError(f"Road/apron seam audit failed: overlaps={ov['overlap_count']}, apron_issues={ov['apron_issue_count']}, max_step={ov['max_step_m']:.4f}m.")

    turn_radii: dict[str, float] = {}
    for e in edges:
        mr = min_edge_turn_radius(e)
        turn_radii[str(e.get("id", "edge"))] = round(mr, 2)
        if not e.get("is_mainline") and mr < min_turn_radius_m:
            raise AssertionError(f"Edge '{e.get('id')}' turning radius {mr:.2f}m < {min_turn_radius_m:.2f}m.")

    for idx, lot in enumerate(sector_payload.get("paved_lots") or []):
        ft = lot.get("flat_terrace")
        if not isinstance(ft, bool):
            raise AssertionError(f"Paved lot '{lot.get('id', idx)}' missing explicit boolean flat_terrace.")
        if ft is True and float(lot.get("skirt_m", 0.0)) < 0.8:
            raise AssertionError(f"Flat-terrace lot '{lot.get('id', idx)}' requires skirt_m >= 0.8 m.")

    props = sector_payload.get("props") or []
    tl_errors = verify_qcvn_traffic_lights(props, road_idx=r_idx)
    if tl_errors:
        raise AssertionError(f"QCVN traffic light audit failed: {tl_errors}")
    tl_count = sum(1 for p in props if "traffic_light" in str(p.get("asset") or p.get("asset_type") or ""))

    fol_intrusions = sum(
        1 for fl in (sector_payload.get("foliage") or [])
        if len(fl.get("pos") or []) >= 3 and r_idx.min_sidewalk_clearance(float(fl["pos"][0]), float(fl["pos"][2])) < min_foliage_sw_clearance_m
    )
    if fol_intrusions > 0:
        raise AssertionError(f"Detected {fol_intrusions} foliage sidewalk/asphalt intrusion(s).")

    max_dem_poke: float | None = None
    dem_hf = sector_payload.get("dem_heightfield")
    if corridor is not None and isinstance(dem_hf, dict) and dem_hf.get("rows_s_to_n"):
        eval_y = y_fn if y_fn is not None else corridor.y_fn
        s0, s1 = float(sector_payload.get("s_start_m", corridor.s_start)), float(sector_payload.get("s_end_m", corridor.s_max))
        n_chk = max(2, int(math.ceil((s1 - s0) / 20.0)))
        worst = max(_sample_dem_hf_bilinear(dem_hf, *corridor.xz(s0 + (s1 - s0) * (i / n_chk), 0.0)) - float(eval_y(s0 + (s1 - s0) * (i / n_chk))) for i in range(n_chk + 1))
        max_dem_poke = round(worst, 3)
        if worst > max_dem_poke_m:
            raise AssertionError(f"DEM poke on road centerline: max_dem_poke={worst:+.3f}m > {max_dem_poke_m:+.3f}m.")

    used_assets = {
        str(it.get("asset") or it.get("asset_type") or "")
        for k in ("hero_placements", "buildings", "foliage", "props")
        for it in (sector_payload.get(k) or []) if isinstance(it, dict)
    } - {""}
    return {
        "overlap_count": ov["overlap_count"], "apron_issue_count": ov["apron_issue_count"],
        "max_step_m": ov["max_step_m"], "turn_radii": turn_radii, "unique_assets": len(used_assets),
        "traffic_lights": tl_count, "fol_intrusions": fol_intrusions, "max_dem_poke": max_dem_poke,
    }


def _atomic_write_json(path: str, payload: dict[str, Any]) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp_path = f"{path}.tmp.{os.getpid()}"
    try:
        with open(tmp_path, "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
            f.flush()
        os.replace(tmp_path, path)
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


def sync_route_manifests(
    route_manifest_path: str, catalog_manifest_path: str, sector_entry: dict[str, Any],
    display_name: str, total_length_m: float, zones_update: dict[str, dict[str, Any]] | None = None,
    pois_replace_ids: Sequence[str] = (), pois_add: Sequence[dict[str, Any]] = (),
    control_points_replace_zones: Sequence[str] = (), control_points_add: Sequence[dict[str, Any]] = (),
    expected_selectable_zones: Sequence[str] | None = None,
) -> dict[str, Any]:
    """Idempotently and atomically sync route_manifest.json and data/route_manifests/<route>.json."""
    issues = audit_text_neutrality_and_emoji(json.dumps({"display_name": display_name, "zones_update": zones_update or {}, "pois_add": list(pois_add)}, ensure_ascii=False))
    if issues:
        raise AssertionError(f"Manifest update failed neutrality/0-Emoji gate: {issues}")

    with open(route_manifest_path, "r", encoding="utf-8") as f:
        rm = json.load(f)
    rm["display_name"], rm["total_length_m"] = str(display_name), float(total_length_m)
    zones = {**dict(rm.get("zones") or {}), **{str(k): dict(v) for k, v in (zones_update or {}).items()}}
    rm["zones"] = zones
    sel_zones = sorted(k for k, v in zones.items() if isinstance(v, dict) and v.get("selectable") is True)
    if expected_selectable_zones is not None and set(sel_zones) != set(expected_selectable_zones):
        raise AssertionError(f"Expected selectable zones {sorted(set(expected_selectable_zones))}, got {sel_zones}.")

    rep_pois = {str(pid) for pid in pois_replace_ids} | {str(p.get("id", "")) for p in pois_add if p.get("id")}
    rm["pois"] = [p for p in (rm.get("pois") or []) if str(p.get("id", "")) not in rep_pois] + [dict(p) for p in pois_add]
    rep_cp_zones = {str(z) for z in control_points_replace_zones}
    if rep_cp_zones or control_points_add:
        rm["control_points"] = [cp for cp in (rm.get("control_points") or []) if str(cp.get("zone", "")) not in rep_cp_zones] + [dict(cp) for cp in control_points_add]

    sec_id = str(sector_entry["id"])
    rm["sectors"] = sorted([s for s in (rm.get("sectors") or []) if str(s.get("id", "")) != sec_id] + [dict(sector_entry)], key=lambda s: int(s.get("index", 0)))

    with open(catalog_manifest_path, "r", encoding="utf-8") as f:
        cm = json.load(f)
    dist_km = round(float(total_length_m) / 1000.0, 2)
    cm["distance_km"], cm["length_km"], cm["display_name"] = dist_km, dist_km, str(display_name)
    _atomic_write_json(route_manifest_path, rm)
    _atomic_write_json(catalog_manifest_path, cm)
    return {
        "route_manifest_path": route_manifest_path, "catalog_manifest_path": catalog_manifest_path,
        "total_length_m": float(total_length_m), "distance_km": dist_km,
        "sectors_count": len(rm["sectors"]), "selectable_zones": sel_zones, "pois_count": len(rm["pois"]),
    }
