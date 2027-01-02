"""Cockpit v2 visibility-weighted unique UV atlas for all cpv2 faces (atlas/glass faces untouched).

Texel density ~ 1/distance from the 1P eye, hidden faces shrink to ~2% area.
"""
import math

import bmesh
import bpy
from mathutils import Euler, Vector

import cv2_build as B
import cv2_scene as S
import cv2_sightline as L

EYES_W = L.EYES + [S.CAMERAS["04_driver_seat"][0]]
_FWD = (Euler((math.radians(90.0 + S.EYE_PITCH), 0.0, math.radians(S.EYE_YAW)), "XYZ").to_matrix() @ Vector((0.0, 0.0, -1.0))).normalized()
CONE_COS = math.cos(math.radians(50.0))
HIDDEN_W = 0.021
PACK_U = 0.968   # visible islands live in u [0, 0.968] (65 px right strip: seam profile + hidden patch)
PACK_V = 0.995
HIDDEN_UV = (0.985, 0.80)  # reserved flat-charcoal patch (right strip, upper half)


EXCLUDE = set()       # round 2: classes kept out of the atlas (tiling / gap / ribbon)
SEAT_CLASSES = set()  # round 2: seat leather classes (fixed atlas weight when visible)


def _atl(c):
    return c >= 0 and int(round(c)) not in EXCLUDE


def _face_weights(o, dg):
    me = o.data
    mw = o.matrix_world
    nm = mw.to_3x3()
    cls = [0.0] * len(me.polygons)
    me.attributes["cpv2_class"].data.foreach_get("value", cls)
    w = {}
    for p in me.polygons:
        if not _atl(cls[p.index]):
            continue
        c = mw @ p.center
        n = (nm @ p.normal).normalized()
        tgt = c + n * 0.003
        best = 0.0
        for k, e in enumerate(EYES_W):
            to_eye = e - c
            if to_eye.dot(n) <= 0.0:
                continue
            if L._visible(dg, e, tgt, "__none__"):
                d = max(0.25, (tgt - e).length)
                ww = (0.75 / d) ** 2
                if k == len(EYES_W) - 1:
                    ww = min(ww, 0.10)   # seat QA camera: small share only
                elif (tgt - e).normalized().dot(_FWD) < CONE_COS:
                    ww *= 0.12           # outside the 1P view cone (look-around only)
                best = max(best, ww)
        if best <= 0.0:
            best = 0.02
        w[p.index] = max(0.02, min(4.0, best)) if best > 0.02 else 0.02
        ci = int(cls[p.index])
        if ci in (B.C_FABRIC, B.C_VINYL) and o.name == "Seat_Driver":
            w[p.index] *= 0.25
        elif ci == B.C_FLOOR:
            w[p.index] *= 0.4
        if o.name == "Seat_Driver" and ci in SEAT_CLASSES:
            w[p.index] = 0.55 if best > 0.02 else 0.02
        if ci == B.C_LEATHER:
            w[p.index] = max(w[p.index], 1.0)   # wheel leather + stitching always crisp
        w[p.index] = max(0.01, w[p.index])
    return w


def _islands(bm, uv, faces):
    fset = set(faces)
    parent = {f: f for f in faces}

    def find(a):
        while parent[a] is not a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    def close(a, b):
        return abs(a.x - b.x) < 1e-5 and abs(a.y - b.y) < 1e-5

    for f in faces:
        for l in f.loops:
            l2 = l.link_loop_radial_next
            if l2 is l or l2.face not in fset:
                continue
            if close(l[uv].uv, l2.link_loop_next[uv].uv) and close(l.link_loop_next[uv].uv, l2[uv].uv):
                ra, rb = find(f), find(l2.face)
                if ra is not rb:
                    parent[ra] = rb
    groups = {}
    for f in faces:
        groups.setdefault(find(f), []).append(f)
    return list(groups.values())


def _select_faces(me, mask):
    """Consistent face/edge/vert selection (prevents vertex-mode flush selecting extra faces)."""
    me.vertices.foreach_set("select", [False] * len(me.vertices))
    me.edges.foreach_set("select", [False] * len(me.edges))
    me.polygons.foreach_set("select", list(mask))
    vs = set()
    for p in me.polygons:
        if mask[p.index]:
            vs.update(p.vertices)
    sel_v = [False] * len(me.vertices)
    for i in vs:
        sel_v[i] = True
    me.vertices.foreach_set("select", sel_v)
    me.edges.foreach_set("select", [sel_v[e.vertices[0]] and sel_v[e.vertices[1]] for e in me.edges])


def restore_rim_uvs():
    o = bpy.data.objects["SteeringWheel"]
    me = o.data
    uv = me.uv_layers["UVMap"].data
    rp = me.uv_layers["rimparam"].data
    n = 0
    for p in me.polygons:
        if abs(rp[p.loop_start].uv.y - 1.0) <= 1e-4:
            continue
        tcs = [rp[li].uv.x for li in p.loop_indices]
        tm = sum(tcs) / len(tcs)
        k = int(math.floor((tm + math.radians(135.0)) / (math.pi / 2.0))) % 4
        start = -math.radians(135.0) + k * math.pi / 2.0
        for li in p.loop_indices:
            tc = rp[li].uv.x
            while tc - start < -0.5:
                tc += 2 * math.pi
            while tc - start > 2 * math.pi - 0.5:
                tc -= 2 * math.pi
            uv[li].uv = (0.240 * (tc - start), rp[li].uv.y + k * 0.2)
        n += 1
    return n


def verify_kept_uvs(restore=False):
    out = {}
    for o in B._objs():
        me = o.data
        uv = me.uv_layers["UVMap"].data
        ou = me.uv_layers["orig_uv"].data
        cls = [0.0] * len(me.polygons)
        me.attributes["cpv2_class"].data.foreach_get("value", cls)
        bad = 0
        for p in me.polygons:
            if cls[p.index] < 0:
                for li in p.loop_indices:
                    if (uv[li].uv - ou[li].uv).length > 1e-7:
                        bad += 1
                        if restore:
                            uv[li].uv = ou[li].uv.copy()
        out[o.name] = bad
    return out


def build_atlas(margin=0.0025):
    restore_rim_uvs()
    bpy.context.tool_settings.mesh_select_mode = (False, False, True)
    objs = B._objs()
    dg = bpy.context.evaluated_depsgraph_get()
    weights = {o.name: _face_weights(o, dg) for o in objs}

    # --- edit mode, select cpv2 non-rim faces, smart project
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    for o in objs:
        me = o.data
        cls = [0.0] * len(me.polygons)
        me.attributes["cpv2_class"].data.foreach_get("value", cls)
        rim = set()
        if "rimparam" in me.uv_layers:
            rp = me.uv_layers["rimparam"].data
            for p in me.polygons:
                if abs(rp[p.loop_start].uv.y - 1.0) > 1e-4:
                    rim.add(p.index)
        sel = [_atl(cls[i]) and i not in rim for i in range(len(me.polygons))]
        _select_faces(me, sel)
        me.uv_layers.active = me.uv_layers["UVMap"]
        o["_rim_faces"] = len(rim)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.context.tool_settings.use_uv_select_sync = True
    bpy.ops.uv.smart_project(angle_limit=math.radians(52.0), island_margin=0.0, area_weight=0.0,
                             correct_aspect=True, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    # --- select all cpv2 faces (incl. rim) and average island scale
    for o in objs:
        me = o.data
        cls = [0.0] * len(me.polygons)
        me.attributes["cpv2_class"].data.foreach_get("value", cls)
        _select_faces(me, [_atl(c) for c in cls])
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.uv.average_islands_scale()
    bpy.ops.object.mode_set(mode="OBJECT")
    # --- per-island visibility scaling; hidden islands collapse into a reserved flat patch
    n_isl = 0
    n_hidden = 0
    hidden_sel = {}
    for o in objs:
        me = o.data
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.faces.ensure_lookup_table()
        uv = bm.loops.layers.uv["UVMap"]
        cl = bm.faces.layers.float["cpv2_class"]
        faces = [f for f in bm.faces if _atl(f[cl])]
        wmap = weights[o.name]
        hid = set()
        for isl in _islands(bm, uv, faces):
            area = sum(f.calc_area() for f in isl) or 1e-9
            wi = sum(wmap.get(f.index, 0.02) * f.calc_area() for f in isl) / area
            if wi <= HIDDEN_W:
                for f in isl:
                    hid.add(f.index)
                    for l in f.loops:
                        l[uv].uv = HIDDEN_UV
                n_hidden += 1
                continue
            s = math.sqrt(wi)
            cen = Vector((0.0, 0.0))
            cnt = 0
            for f in isl:
                for l in f.loops:
                    cen += l[uv].uv
                    cnt += 1
            cen /= max(cnt, 1)
            for f in isl:
                for l in f.loops:
                    l[uv].uv = cen + (l[uv].uv - cen) * s
            n_isl += 1
        bm.to_mesh(me)
        bm.free()
        hidden_sel[o.name] = hid
        cls = [0.0] * len(me.polygons)
        me.attributes["cpv2_class"].data.foreach_get("value", cls)
        _select_faces(me, [_atl(cls[i]) and i not in hid for i in range(len(me.polygons))])
    # --- pack visible islands, then shrink to leave the reserved hidden patch strip free
    bpy.ops.object.mode_set(mode="EDIT")
    try:
        bpy.ops.uv.pack_islands(rotate=True, scale=True, margin_method="FRACTION", margin=margin,
                                shape_method="CONCAVE")
    except TypeError as exc:
        print("pack fallback", exc)
        bpy.ops.uv.pack_islands(rotate=True, margin=margin)
    bpy.ops.object.mode_set(mode="OBJECT")
    for o in objs:
        me = o.data
        hid = hidden_sel[o.name]
        cls = [0.0] * len(me.polygons)
        me.attributes["cpv2_class"].data.foreach_get("value", cls)
        uvd = me.uv_layers["UVMap"].data
        for p in me.polygons:
            if not _atl(cls[p.index]) or p.index in hid:
                continue
            for li in p.loop_indices:
                u, v = uvd[li].uv
                uvd[li].uv = (u * PACK_U, v * PACK_V)
        o.select_set(False)
    guard = verify_kept_uvs(restore=True)
    return {"islands": n_isl, "hidden_islands": n_hidden, "kept_uv_guard": guard,
            "visible_faces": {k: sum(1 for v in w.values() if v > HIDDEN_W) for k, w in weights.items()}}
