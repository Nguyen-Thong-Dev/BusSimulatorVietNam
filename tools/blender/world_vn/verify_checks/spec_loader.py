#!/usr/bin/env python3
"""Data-driven specification loader for Bus Simulator Viet Nam World VN Verifier.

Loads `tools/blender/world_vn/asset_spec.json` and exposes validated lookup tables
plus backwards-compatible dict/tuple views for unit tests and pipeline scripts.
"""

import json
import os

DEFAULT_SPEC_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "asset_spec.json",
)

REQUIRED_TOP_KEYS = (
    "schema_version",
    "caps",
    "arch_normal_maps",
    "micro_normal_map",
    "forbidden_traffic_mat_tokens",
    "forbidden_machinery_mat_tokens",
    "forbidden_machinery_tex_tokens",
    "expected_world_textures",
    "expected_traffic_textures",
    "expected_traffic_glbs",
    "stages",
    "expected_world_glbs",
)

_CACHED_SPEC = None


def load_asset_spec(spec_path: str = DEFAULT_SPEC_PATH) -> dict:
    """Load and validate asset_spec.json from disk."""
    with open(spec_path, "r", encoding="utf-8") as f:
        spec = json.load(f)
    if not isinstance(spec, dict):
        raise ValueError(f"asset_spec.json root must be a JSON object: {spec_path}")
    if int(spec.get("schema_version", 0)) != 1:
        raise ValueError(
            f"Unsupported asset_spec.json schema_version={spec.get('schema_version')!r} (expected 1)"
        )
    missing = [k for k in REQUIRED_TOP_KEYS if k not in spec]
    if missing:
        raise ValueError(f"asset_spec.json missing required top-level keys: {missing}")
    return spec


def get_default_spec() -> dict:
    """Return process-cached default asset_spec.json."""
    global _CACHED_SPEC
    if _CACHED_SPEC is None:
        _CACHED_SPEC = load_asset_spec(DEFAULT_SPEC_PATH)
    return _CACHED_SPEC


def build_compat_views(spec: dict) -> dict:
    """Build backwards-compatible Python constants matching legacy verify_world_vn_assets exports."""
    caps = spec["caps"]
    expected_tex_dims = {
        fn: int(meta["dim"]) for fn, meta in spec["expected_world_textures"].items()
    }
    alpha_dilated_tex = {
        fn for fn, meta in spec["expected_world_textures"].items() if meta.get("alpha_dilated")
    }
    expected_traffic_tex_dims = {
        fn: int(meta["dim"]) for fn, meta in spec["expected_traffic_textures"].items()
    }
    expected_traffic_glbs = {}
    for fn, meta in spec["expected_traffic_glbs"].items():
        item = dict(meta)
        item["required_nodes"] = tuple(meta.get("required_nodes", ()))
        expected_traffic_glbs[fn] = item

    expected_glbs = {}
    for rel, meta in spec["expected_world_glbs"].items():
        item = dict(meta)
        if "ground_y" in item and isinstance(item["ground_y"], list):
            item["ground_y"] = tuple(item["ground_y"])
        if "alpha_cutoff_range" in item and isinstance(item["alpha_cutoff_range"], list):
            item["alpha_cutoff_range"] = tuple(item["alpha_cutoff_range"])
        expected_glbs[rel] = item

    return {
        "caps": caps,
        "arch_normal_maps": tuple(spec["arch_normal_maps"]),
        "forbidden_traffic_mat_tokens": tuple(spec["forbidden_traffic_mat_tokens"]),
        "forbidden_machinery_mat_tokens": tuple(spec["forbidden_machinery_mat_tokens"]),
        "expected_tex_dims": expected_tex_dims,
        "alpha_dilated_tex": alpha_dilated_tex,
        "expected_traffic_tex_dims": expected_traffic_tex_dims,
        "expected_traffic_glbs": expected_traffic_glbs,
        "expected_glbs": expected_glbs,
    }
