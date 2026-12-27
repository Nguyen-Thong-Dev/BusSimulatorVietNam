"""v0.2.4 (Build 30) Seamless Terrain, Junctions & Conforming Lots Overhaul for seg_01_tphcm_bxmd."""

from __future__ import annotations

from .junction_builder import (
    audit_road_overlaps,
    build_bell_mouth_apron,
    build_crossover_apron,
    build_parallel_apron_splice,
    sample_edge_3d,
    sample_edge_frame_at_s,
    trim_branch_against_parent,
)
from .km01_km02_seamless import apply_km01_km02_seamless
from .unified_ground import UnifiedSurfaceSampler, reseat_entities_in_s_range

__all__ = [
    "UnifiedSurfaceSampler",
    "reseat_entities_in_s_range",
    "sample_edge_3d",
    "sample_edge_frame_at_s",
    "trim_branch_against_parent",
    "build_bell_mouth_apron",
    "build_crossover_apron",
    "build_parallel_apron_splice",
    "audit_road_overlaps",
    "apply_km01_km02_seamless",
]
