"""Reusable corridor assembly toolkit for Bus Simulator Viet Nam (ADR-0008 Rev 6.4).

Submodules:
  - geometry  : VerticalProfile, CorridorFrame, natural horizon berms & conditioned DEM heightfields
  - clearance : OBB SAT, 1-/2-sided sidewalk RoadClearanceIndex, turn radius & FacadeDiversityTracker
  - scenery   : Real footprints, 3-tier foliage, Belt 2-3 sightlines, open-lot breakers, QCVN lights
                & Rev 6.3 contiguous frontage, VN street clutter, riverbank reeds & 3D verticality
  - spatial_solver : Unified 3D OBB conflict auditor & deterministic solver (ADR-0008 Rev 6.6 / v0.2.27)
  - packaging : NFKD neutrality/0-Emoji audit, SHA-256 survey evidence, KmSlice merge & manifest sync
"""

from __future__ import annotations

from .clearance import (
    FacadeDiversityTracker,
    RoadClearanceIndex,
    min_edge_turn_radius,
    obb_corners_xz,
    obb_overlap_sat,
    point_in_polygon_xz,
)
from .geometry import (
    CorridorFrame,
    VerticalProfile,
    build_dem_heightfield,
    clamp,
    make_natural_horizon_berm_fn,
    r2,
    r3,
    smoothstep,
    wrap_pi,
)
from .packaging import (
    EMOJI_RE,
    NEUTRALITY_RE,
    KmSlice,
    audit_text_neutrality_and_emoji,
    build_km_survey_evidence,
    compute_sha256,
    fold_vietnamese_diacritics,
    load_sector_prefix_and_strip_frontier,
    merge_km_slices,
    sync_route_manifests,
    validate_sector_payload,
)
from .scenery import (
    BELT23_FOOTPRINTS,
    DEFAULT_VERGE_TYPES,
    FOLIAGE_PALETTES,
    REV63_ROOFTOP_SLABS,
    VN_CAR_TINTS,
    VN_COACH_TINTS,
    VN_TRUCK_TINTS,
    build_open_lot_horizon_breakers,
    build_synced_pole_wire_run,
    fill_belt1_contiguous_frontage,
    fill_belt23_sightlines,
    fill_belt25_verticality,
    make_qcvn_traffic_light,
    make_verge_clutter_config,
    pick_parked_car_type_and_tint,
    pick_parked_truck_type_and_tint,
    place_organic_foliage,
    place_real_footprints,
    scatter_riverbank_reeds,
    scatter_vn_street_clutter,
    segment_intersects_poly_xz,
    verify_qcvn_traffic_lights,
)
from .spatial_solver import (
    audit_sector_spatial,
    load_catalog_aabbs_3d,
    sample_sector_dem_y,
    solve_sector_spatial,
)

__all__ = [
    "BELT23_FOOTPRINTS",
    "CorridorFrame",
    "DEFAULT_VERGE_TYPES",
    "EMOJI_RE",
    "FOLIAGE_PALETTES",
    "FacadeDiversityTracker",
    "KmSlice",
    "NEUTRALITY_RE",
    "REV63_ROOFTOP_SLABS",
    "RoadClearanceIndex",
    "VN_CAR_TINTS",
    "VN_COACH_TINTS",
    "VN_TRUCK_TINTS",
    "VerticalProfile",
    "audit_sector_spatial",
    "audit_text_neutrality_and_emoji",
    "build_dem_heightfield",
    "build_km_survey_evidence",
    "build_open_lot_horizon_breakers",
    "build_synced_pole_wire_run",
    "clamp",
    "compute_sha256",
    "fill_belt1_contiguous_frontage",
    "fill_belt23_sightlines",
    "fill_belt25_verticality",
    "fold_vietnamese_diacritics",
    "load_catalog_aabbs_3d",
    "load_sector_prefix_and_strip_frontier",
    "make_natural_horizon_berm_fn",
    "make_qcvn_traffic_light",
    "make_verge_clutter_config",
    "merge_km_slices",
    "min_edge_turn_radius",
    "obb_corners_xz",
    "obb_overlap_sat",
    "pick_parked_car_type_and_tint",
    "pick_parked_truck_type_and_tint",
    "place_organic_foliage",
    "place_real_footprints",
    "point_in_polygon_xz",
    "r2",
    "r3",
    "sample_sector_dem_y",
    "scatter_riverbank_reeds",
    "scatter_vn_street_clutter",
    "segment_intersects_poly_xz",
    "smoothstep",
    "solve_sector_spatial",
    "sync_route_manifests",
    "validate_sector_payload",
    "verify_qcvn_traffic_lights",
    "wrap_pi",
]
