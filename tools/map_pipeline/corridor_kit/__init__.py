"""Reusable corridor assembly toolkit for Bus Simulator Viet Nam (ADR-0008 Rev 6.1).

Submodules:
  - geometry  : VerticalProfile, CorridorFrame, conditioned DEM heightfield & math helpers
  - clearance : OBB SAT, 1-/2-sided sidewalk RoadClearanceIndex, turn radius & FacadeDiversityTracker
  - scenery   : Real footprint placement, 3-tier organic foliage, QCVN traffic lights & verge clutter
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
    DEFAULT_VERGE_TYPES,
    FOLIAGE_PALETTES,
    make_qcvn_traffic_light,
    make_verge_clutter_config,
    place_organic_foliage,
    place_real_footprints,
    verify_qcvn_traffic_lights,
)

__all__ = [
    "CorridorFrame",
    "DEFAULT_VERGE_TYPES",
    "EMOJI_RE",
    "FOLIAGE_PALETTES",
    "FacadeDiversityTracker",
    "KmSlice",
    "NEUTRALITY_RE",
    "RoadClearanceIndex",
    "VerticalProfile",
    "audit_text_neutrality_and_emoji",
    "build_dem_heightfield",
    "build_km_survey_evidence",
    "clamp",
    "compute_sha256",
    "fold_vietnamese_diacritics",
    "load_sector_prefix_and_strip_frontier",
    "make_qcvn_traffic_light",
    "make_verge_clutter_config",
    "merge_km_slices",
    "min_edge_turn_radius",
    "obb_corners_xz",
    "obb_overlap_sat",
    "place_organic_foliage",
    "place_real_footprints",
    "point_in_polygon_xz",
    "r2",
    "r3",
    "smoothstep",
    "sync_route_manifests",
    "validate_sector_payload",
    "verify_qcvn_traffic_lights",
    "wrap_pi",
]
