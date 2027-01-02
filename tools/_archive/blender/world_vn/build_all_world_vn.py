#!/usr/bin/env python3
"""Master Blender 5.3 Runner for Foundational Vietnamese World Asset Kit & 4 Hero POIs (v0.2.0).

Run inside Blender 5.3 MCP (via execute_blender_code) or Blender 5.3 CLI:
  blender --background --python tools/blender/world_vn/build_all_world_vn.py

NEVER calls bpy.ops.wm.read_factory_settings().
"""

import importlib
import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import glb_common
import build_vn_buildings
import build_vn_landmarks
import build_vn_foliage_props


def run_all():
    # Reload modules so live Blender MCP picks up any script edits cleanly
    importlib.reload(glb_common)
    importlib.reload(build_vn_buildings)
    importlib.reload(build_vn_landmarks)
    importlib.reload(build_vn_foliage_props)

    print("=== Building v0.2.0 Foundational Vietnamese World Asset Kit & 4 Hero POIs ===")
    res_b = build_vn_buildings.build_all_buildings()
    res_l = build_vn_landmarks.build_all_landmarks()
    res_f = build_vn_foliage_props.build_all_foliage_and_props()
    all_res = res_b + res_l + res_f
    total_kb = sum(r["bytes"] for r in all_res) / 1024.0
    total_tris = sum(r["tris"] for r in all_res)
    print(f"=== COMPLETE: {len(all_res)} GLBs exported | total_tris={total_tris} | glb_payload={total_kb/1024.0:.2f} MB ===")
    return all_res


if __name__ == "__main__":
    run_all()
