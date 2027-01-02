"""Cockpit v2 sightline audit: fraction of key target sample points visible from the 1P eye.

Targets: cluster atlas faces (Dash_Backlight), Dash_LCD_Surface, needles, 8 Btn_* switches,
MirrorSurface_L/R. Transparent glass is treated as pass-through.
"""
import bpy
from mathutils import Vector

import cv2_scene as S

GLASSY = {"mat_lens_clear", "mat_glass_windshield", "mat_glass_tinted", "mat_cpv2_glass"}
TARGET_OBJS = [
    "Dash_Backlight", "Dash_LCD_Surface", "Needle_Speed", "Needle_RPM", "MirrorSurface_L", "MirrorSurface_R",
    "Btn_Headlights", "Btn_HighBeam", "Btn_Hazard", "Btn_Wiper", "Btn_DoorFront", "Btn_DoorMid",
    "Btn_ParkingBrake", "Btn_Retarder",
]
EYES = [S.EYE + Vector(d) for d in ((0, 0, 0), (0.10, 0, 0), (-0.10, 0, 0), (0, 0.18, 0.12), (0, -0.18, -0.12))]


def _samples(o):
    me = o.data
    mw = o.matrix_world
    pts = []
    for p in me.polygons:
        m = me.materials[p.material_index] if p.material_index < len(me.materials) else None
        if o.name == "Dash_Backlight" and (m is None or m.name != "mat_cockpit_ui_atlas"):
            continue
        c = mw @ p.center
        pts.append(c)
        for vi in p.vertices:
            pts.append(mw @ (me.vertices[vi].co * 0.8 + p.center * 0.2))
    return pts


def _visible(dg, eye, target, self_obj):
    d = target - eye
    dist = d.length
    d.normalize()
    origin = eye.copy()
    travelled = 0.0
    for _ in range(8):
        hit, loc, nrm, idx, obj, _m = bpy.context.scene.ray_cast(dg, origin, d, distance=dist - travelled + 0.002)
        if not hit:
            return True
        seg = (loc - origin).length
        travelled += seg
        if obj is not None and obj.original.name == self_obj:
            return dist - travelled < 0.004 or True
        if travelled >= dist - 0.003:
            return True
        mats = obj.original.data.materials if obj is not None and obj.type == "MESH" else []
        poly = obj.original.data.polygons[idx] if obj is not None and obj.type == "MESH" and idx < len(obj.original.data.polygons) else None
        mname = mats[poly.material_index].name if poly is not None and poly.material_index < len(mats) and mats[poly.material_index] else ""
        if mname in GLASSY or obj.original.name in ("Glass_Exterior",):
            origin = loc + d * 0.0015
            travelled += 0.0015
            continue
        return False
    return False


def audit(eyes=None):
    dg = bpy.context.evaluated_depsgraph_get()
    res = {}
    for n in TARGET_OBJS:
        o = bpy.data.objects.get(n)
        if o is None:
            continue
        pts = _samples(o)
        vis = 0
        tot = 0
        for e in (eyes or EYES):
            for p in pts:
                tot += 1
                if _visible(dg, e, p, n):
                    vis += 1
        res[n] = round(vis / max(tot, 1), 4)
    return res
