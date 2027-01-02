#!/usr/bin/env python3
"""Modular verification checks for Bus Simulator Viet Nam World VN + Base Traffic assets."""

from .clearance_checks import verify_glb_clearance
from .glb_checks import (
    verify_baked_vertex_ao,
    verify_physical_albedo_and_softness,
    verify_reflective_glass_materials,
    verify_single_world_glb,
    verify_world_glbs,
)
from .glb_reader import (
    count_tris_and_aabb,
    count_tris_and_world_aabb,
    parse_glb,
    read_accessor_color_rgb,
    read_accessor_vec2,
    read_accessor_vec3,
)
from .spec_loader import DEFAULT_SPEC_PATH, build_compat_views, get_default_spec, load_asset_spec
from .texture_checks import (
    check_jpeg_baseline_no_icc,
    measure_normal_mean_slope,
    verify_alpha_dilated_rgba,
    verify_rev64_normal_maps,
    verify_world_textures,
)
from .vehicle_checks import (
    verify_rev64_machinery_glb,
    verify_rev64_traffic_glb,
    verify_rev66_traffic_atlas,
    verify_traffic_suite,
)

__all__ = [
    "DEFAULT_SPEC_PATH",
    "build_compat_views",
    "check_jpeg_baseline_no_icc",
    "count_tris_and_aabb",
    "count_tris_and_world_aabb",
    "get_default_spec",
    "load_asset_spec",
    "measure_normal_mean_slope",
    "parse_glb",
    "read_accessor_color_rgb",
    "read_accessor_vec2",
    "read_accessor_vec3",
    "verify_alpha_dilated_rgba",
    "verify_baked_vertex_ao",
    "verify_glb_clearance",
    "verify_physical_albedo_and_softness",
    "verify_reflective_glass_materials",
    "verify_rev64_machinery_glb",
    "verify_rev64_normal_maps",
    "verify_rev64_traffic_glb",
    "verify_rev66_traffic_atlas",
    "verify_single_world_glb",
    "verify_traffic_suite",
    "verify_world_glbs",
    "verify_world_textures",
]
