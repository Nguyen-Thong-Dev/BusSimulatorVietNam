#!/usr/bin/env python3
"""v0.2.2 Km 01 + Km 02 + Km 03 Realism Overhaul Orchestrator for seg_01_tphcm_bxmd (ADR-0008 Rev 5.2).

Runs `build_seg01_km05` base logic cleanly in memory (preserving Stages 4..5 100% intact!),
applies `apply_km01_realism` (Km 0.00 - Km 1.05, 100% preserved), `apply_km02_realism`
(Km 1.05 - Km 2.10, 100% preserved), AND `apply_km03_realism` (Km 2.10 - Km 3.20:
Nga Ba Tan Van DT.743 -> LIVE Tram Xang Dau Nam Dong -> LIVING ICD TAN VAN RIVER PORT
-> Cau Vuot Tan Van -> Cau Dong Nai West Approach), enforces ALL base + v0.2.2 validation
gates (>= 146/147 unique GLBs, 0 SAT overlaps, 0 road encroachments, 0 city_blocks,
0 treeline_curtains, 16/16 BEFORE traffic lights, 50/50 SHA-256 survey_evidence, 0 emojis,
0 real brands / political symbols), and writes:
  1. `data/routes/rt01_saigon_dalat/route_manifest.json`
  2. `data/routes/rt01_saigon_dalat/sectors/seg_01_tphcm_bxmd.json`
"""

from __future__ import annotations

import json
import os
import random
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import build_seg01_km05 as base  # noqa: E402
from v022_seg01_upgrade.common import (  # noqa: E402
    ExactRoadStripIndex,
    V022_ASSET_PATHS,
    V022_FOOTPRINTS_XZ,
    validate_v022_extensions,
)
from v022_seg01_upgrade.km01_realism import apply_km01_realism  # noqa: E402
from v022_seg01_upgrade.km02_realism import apply_km02_realism  # noqa: E402
from v022_seg01_upgrade.km03_realism import apply_km03_realism  # noqa: E402


def main() -> int:
    if not os.path.isfile(base.REAL_GEO_PATH):
        print(f"[ERROR] Missing real geo dataset: {base.REAL_GEO_PATH}", file=sys.stderr)
        return 1
    if not os.path.isfile(base.REAL_GEO_KM05_PATH):
        print(f"[ERROR] Missing Stage 5 real geo dataset: {base.REAL_GEO_KM05_PATH}", file=sys.stderr)
        return 1

    with open(base.REAL_GEO_PATH, "r", encoding="utf-8") as f:
        geo = json.load(f)
    with open(base.REAL_GEO_KM05_PATH, "r", encoding="utf-8") as f:
        geo5 = json.load(f)

    # 1. Run build_seg01_km05 base logic cleanly in memory
    rng = random.Random(20260221)
    rng_km03 = random.Random(20260321)
    rng_km04 = random.Random(20260421)
    rng_km05 = random.Random(20260521)
    cor = base.RealCorridorSampler(geo["mainline"])
    bm = geo5["bbox_metric_xz"]
    bbox_xz = {
        "x_min": base.r2(bm["x_min"]),
        "x_max": base.r2(bm["x_max"]),
        "z_min": base.r2(bm["z_min"]),
        "z_max": base.r2(bm["z_max"]),
    }
    dg4 = geo["dem_grid"]
    dg = geo5["dem_grid"]
    reclaimed_rows = base.build_reclaimed_dem_rows(cor, bm, dg)
    dg_reclaimed = dict(dg)
    dg_reclaimed["rows_s_to_n"] = reclaimed_rows
    dem = base.DemSampler(bm, dg_reclaimed)

    road_graph, meta = base.build_road_graph(cor, dem)
    edge_idx = base.EdgeClearanceIndex(road_graph["edges"])

    heroes = base.build_hero_placements(cor, dem, meta)
    buildings, bldg_obbs = base.build_buildings(
        cor, dem, edge_idx, heroes, meta, rng, rng_km03, rng_km04, rng_km05
    )
    props, crosswalks, median_breaks, overhead_wires, fences, extra_street = (
        base.build_traffic_and_street_props(cor, dem, edge_idx, heroes, bldg_obbs, meta)
    )
    foliage = base.build_foliage(
        cor, dem, edge_idx, bldg_obbs, props, meta, rng, rng_km03, rng_km04, rng_km05
    )
    landuse_zones = base.build_landuse_zones(cor)
    river_polygons = base.build_river_polygons(cor)
    bridge_spans = base.build_bridge_spans()
    interact_zones = base.build_interact_zones(cor, meta)
    survey_evidence = base.build_survey_evidence(dg4, dg)

    dem_heightfield = {
        "bbox_xz": bbox_xz,
        "x_min": bbox_xz["x_min"],
        "x_max": bbox_xz["x_max"],
        "z_min": bbox_xz["z_min"],
        "z_max": bbox_xz["z_max"],
        "nx": int(dg["nx"]),
        "nz": int(dg["nz"]),
        "elev_min_m": base.r2(dg["elev_min_m"]),
        "elev_max_m": base.r2(dg["elev_max_m"]),
        "water_y_m": base.WATER_Y_M,
        "rows_s_to_n": reclaimed_rows,
    }

    sector_payload: dict = {
        "sector_id": "seg_01_tphcm_bxmd",
        "route_id": "rt01_saigon_dalat",
        "format_version": 2,
        "stage": "stage_5_km05",
        "index": 0,
        "s_start_m": 0.0,
        "s_end_m": base.TOTAL_LENGTH_M,
        "total_length_m": base.TOTAL_LENGTH_M,
        "water_y_m": base.WATER_Y_M,
        "origin_gps": geo["origin_gps"],
        "bbox_metric_xz": bbox_xz,
        "connector_out": meta["connector_out"],
        "survey_evidence": survey_evidence,
        "road_graph": road_graph,
        "dem_heightfield": dem_heightfield,
        "river_polygons": river_polygons,
        "bridge_spans": bridge_spans,
        "hero_placements": heroes,
        "hero_pois": heroes,
        "buildings": buildings,
        "foliage": foliage,
        "props": props,
        "interact_zones": interact_zones,
        "median_planters": False,
        "median_breaks": median_breaks,
        "crosswalks": crosswalks,
        "overhead_wires": overhead_wires,
        "fences": fences,
        "retaining_walls": extra_street["retaining_walls"],
        "road_details": extra_street["road_details"],
        "city_blocks": [],
        "treeline_curtains": [],
        "landuse_zones": landuse_zones,
    }

    manifest_payload = base.build_route_manifest(cor, meta, geo)

    # 2. Register active Km 01-03 v0.2.2 GLBs into base lookup maps (keep prop_vn_underbridge_clearance_sign for Km 04!)
    active_v022_paths = {k: v for k, v in V022_ASSET_PATHS.items() if k != "prop_vn_underbridge_clearance_sign"}
    all_asset_paths = dict(base.ASSET_PATHS)
    all_asset_paths.update(active_v022_paths)
    all_footprints = dict(base.FOOTPRINTS_XZ)
    all_footprints.update(V022_FOOTPRINTS_XZ)
    base.ASSET_PATHS.update(active_v022_paths)
    base.FOOTPRINTS_XZ.update(V022_FOOTPRINTS_XZ)

    # 3. Apply Km 01 + Km 02 (100% preserved) + Km 03 v0.2.2 Living River Port & Urban Overhaul!
    road_strip_idx = ExactRoadStripIndex(road_graph["edges"], base.sample_edge_catmull_xz)
    km01_stats = apply_km01_realism(cor, bm, edge_idx, road_strip_idx, meta, sector_payload, base, all_footprints)
    km02_stats = apply_km02_realism(cor, bm, edge_idx, road_strip_idx, meta, sector_payload, base, all_footprints)
    km03_stats = apply_km03_realism(cor, bm, edge_idx, road_strip_idx, meta, sector_payload, base, all_footprints)

    # 4. Serialize & enforce ALL base Stage 1-5 gates + strict v0.2.2 extension gates
    manifest_text = json.dumps(manifest_payload, ensure_ascii=False, indent=2) + "\n"
    sector_text = json.dumps(sector_payload, ensure_ascii=False, separators=(",", ":")) + "\n"

    dem_post = base.DemSampler(bm, sector_payload["dem_heightfield"])
    base_report = base.run_validation_gates(
        cor, dem_post, edge_idx, manifest_payload, sector_payload, manifest_text, sector_text
    )
    v022_report = validate_v022_extensions(
        base.REPO_ROOT,
        edge_idx,
        road_strip_idx,
        sector_payload,
        all_asset_paths,
        all_footprints,
        base.obb_corners_xz,
        base.obb_overlap_sat,
        base.hero_world_obb,
    )
    if v022_report["unique_glbs_total"] < 146:
        raise AssertionError(
            f"Expected >= 146 unique GLBs in Km 03 v0.2.2 (141 + 5 new port GLBs), got {v022_report['unique_glbs_total']}"
        )

    os.makedirs(os.path.dirname(base.MANIFEST_OUT_PATH), exist_ok=True)
    os.makedirs(os.path.dirname(base.SECTOR_OUT_PATH), exist_ok=True)
    with open(base.MANIFEST_OUT_PATH, "w", encoding="utf-8", newline="\n") as mf:
        mf.write(manifest_text)
    with open(base.SECTOR_OUT_PATH, "w", encoding="utf-8", newline="\n") as sf:
        sf.write(sector_text)

    m_kb = len(manifest_text.encode("utf-8")) / 1024.0
    s_kb = len(sector_text.encode("utf-8")) / 1024.0
    print(f"[OK] Wrote {base.MANIFEST_OUT_PATH} ({m_kb:.1f} KB)")
    print(
        f"[OK] Wrote {base.SECTOR_OUT_PATH} ({s_kb:.1f} KB | unique_GLBs={v022_report['unique_glbs_total']}/147 | "
        f"city_blocks=0 | treeline_curtains=0 | traffic_lights={len(base_report['tl_report'])}/16 | "
        f"survey_hashes={base_report['total_hashes']}/50)"
    )
    print(
        f"[V022_TOTAL] paved_lots={v022_report['paved_lots_count']} "
        f"(km01={km01_stats['paved_lots']}, km02={km02_stats['km02_paved_lots']}, km03={km03_stats['km03_paved_lots']}, "
        f"min_road_clear={v022_report['min_lot_road_clearance_m']:.2f}m) | "
        f"scenic_roads={v022_report['scenic_roads_count']} "
        f"(km01={km01_stats['scenic_roads']}, km02={km02_stats['km02_scenic_roads']}, km03={km03_stats['km03_scenic_roads']}) | "
        f"horizon_ribbons={v022_report['horizon_ribbons_count']}"
    )
    print(f"[KM03_ADDED_HEROES] {km03_stats['km03_added_heroes']} (total_heroes={len(sector_payload['hero_placements'])})")
    print(f"[KM03_ADDED_BLDGS] {km03_stats['km03_added_buildings']} (total_buildings={len(sector_payload['buildings'])})")
    print(f"[KM03_ADDED_PROPS] {km03_stats['km03_added_props']} (total_props={len(sector_payload['props'])})")
    print(
        f"[KM03_FOLIAGE_SEAT] {km03_stats['km03_added_foliage']} | "
        f"seated={km03_stats['km03_seated_existing']} | "
        f"pruned_b={km03_stats['km03_pruned_buildings']} pruned_f={km03_stats['km03_pruned_foliage']}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
