"""Cockpit v2 round 2: geometric panel gaps, tiling grain materials, quilted black-leather driver seat.

Steps (after reset_scene() + rebuild_base()):
  seat_quilting()     plane cuts + shallow stitched grooves (pleats, headrest seam, bolster piping)
  dash_gaps()         real 2.5 mm panel-gap grooves: pad/knee split, instrument hood, knee panel,
                      right wing + left pod plates, A-pillar trim split
  reclassify_r2()     pad / grain (tiling) vs atlas classes
  tiling_uvs()        world-scale tiling UV0 for pad + grain faces
Never calls read_factory_settings(). Object transforms / names are never modified.
"""
import math

import bmesh
import bpy
from mathutils import Vector

import cv2_build as B
import cv2_scene as S

KEEP_MATS = {"leather_white", "leather_red_02", "CV2_GroundMat"}

# round-2 classes (round-1 classes 0..10 stay valid for the atlas)
C_PAD = 11        # upper anti-glare pad (tiling, black fine grain)
C_GRAIN = 12      # knee panel / lower dash / A-pillar / pods / wing plates (tiling, charcoal pebble)
C_GAP = 13        # panel-gap groove faces (atlas near-black texel)
C_SEAT_SEAM = 14  # stitched seat seams (atlas leather + grey stitches)
C_SEAT = 15       # black leather seat cushions / backrest / headrest / bolsters (atlas)
TILING = {C_PAD, C_GRAIN}
NON_ATLAS = {C_PAD, C_GRAIN, C_GAP}

TILE_PAD = 0.16    # m per texture repeat (fine grain ~1.8 mm)
TILE_GRAIN = 0.25  # m per texture repeat (pebble ~3 mm, visible at 1P distance)
GAP_UV = (0.9845, 0.30)

SEAT_PLEAT_X = [-0.64 + d for d in (-0.15, -0.09, -0.03, 0.03, 0.09, 0.15)]


def reset_scene():
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    qa = bpy.data.collections.get("CV2_QA")
    keep_objs = set(qa.all_objects) if qa else set()
    for sc in list(bpy.data.scenes):
        if sc.name != "Scene":
            bpy.data.scenes.remove(sc)
    for o in list(bpy.data.objects):
        if o not in keep_objs:
            bpy.data.objects.remove(o, do_unlink=True)
    for me in list(bpy.data.meshes):
        if me.users == 0:
            bpy.data.meshes.remove(me)
    for m in list(bpy.data.materials):
        if m.name not in KEEP_MATS and m.users == 0:
            bpy.data.materials.remove(m)
    for im in list(bpy.data.images):
        if im.users == 0 and not im.use_fake_user and im.name not in ("Render Result", "Viewer Node"):
            bpy.data.images.remove(im)
    for c in list(bpy.data.collections):
        if c.name != "CV2_QA" and c.users == 0:
            bpy.data.collections.remove(c)
    return len(bpy.data.objects)


def rebuild_base():
    bpy.context.window.scene = bpy.data.scenes["Scene"]
    bpy.ops.import_scene.gltf(filepath=S.GLB_SRC)
    return {"prep": B.prep(), "rim": B.rebuild_rim(), "classify": B.classify(), "normals": B.fix_normals()}


# ---------------------------------------------------------------------------
# bmesh helpers
# ---------------------------------------------------------------------------
def _bm(o):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bm.faces.ensure_lookup_table()
    return bm, bm.faces.layers.float["cpv2_class"]


def _commit(o, bm):
    bm.normal_update()
    bm.to_mesh(o.data)
    bm.free()
    o.data.update()


def _cut(bm, faces, co, no):
    faces = [f for f in faces if f.is_valid]
    if not faces:
        return []
    edges = {e for f in faces for e in f.edges}
    verts = {v for f in faces for v in f.verts}
    res = bmesh.ops.bisect_plane(bm, geom=list(faces) + list(edges) + list(verts), dist=1e-6,
                                 plane_co=Vector(co), plane_no=Vector(no))
    return [e for e in res["geom_cut"] if isinstance(e, bmesh.types.BMEdge) and len(e.link_faces) == 2]


def _groove(bm, cl, edges, width, depth, cls_value, flat=True):
    edges = [e for e in set(edges) if e.is_valid and len(e.link_faces) == 2]
    if not edges:
        return 0
    bm.normal_update()
    res = bmesh.ops.bevel(bm, geom=edges, offset=width * 0.5, offset_type="OFFSET", segments=2, profile=0.5,
                          affect="EDGES", clamp_overlap=True, loop_slide=True)
    new_faces = [f for f in res["faces"] if f.is_valid]
    nf = set(new_faces)
    bm.normal_update()
    inner = set()
    for f in new_faces:
        for v in f.verts:
            if all(lf in nf for lf in v.link_faces):
                inner.add(v)
    moves = {}
    for v in inner:
        n = Vector((0.0, 0.0, 0.0))
        for lf in v.link_faces:
            n += lf.normal
        if n.length > 1e-9:
            moves[v] = n.normalized()
    for v, n in moves.items():
        v.co -= n * depth
    for f in new_faces:
        f[cl] = float(cls_value)
        f.smooth = not flat
        for e in f.edges:
            if any(lf not in nf for lf in e.link_faces):
                e.smooth = False
    return len(new_faces)


def _cnt_tris(o):
    return sum(len(p.vertices) - 2 for p in o.data.polygons)


# ---------------------------------------------------------------------------
# Seat: vertical channel quilting, headrest seam, bolster piping
# ---------------------------------------------------------------------------
def seat_quilting():
    o = bpy.data.objects["Seat_Driver"]
    if o.get("cpv2_r2_seat"):
        return "already"
    t0 = _cnt_tris(o)
    bm, cl = _bm(o)
    mw = o.matrix_world

    def ccls(f):
        return int(round(f[cl]))

    pip = [e for e in bm.edges if len(e.link_faces) == 2
           and {ccls(e.link_faces[0]), ccls(e.link_faces[1])} == {B.C_FABRIC, B.C_VINYL}]
    n_pip = _groove(bm, cl, pip, 0.005, 0.0028, C_SEAT_SEAM)
    cut_edges = []
    for x in SEAT_PLEAT_X:
        fab = [f for f in bm.faces if ccls(f) == B.C_FABRIC]
        cut_edges += _cut(bm, fab, (x - mw.translation.x, 0.0, 0.0), (1.0, 0.0, 0.0))
    inner = [e for e in cut_edges if e.is_valid and all(ccls(lf) == B.C_FABRIC for lf in e.link_faces)]
    n_pl = _groove(bm, cl, inner, 0.006, 0.0035, C_SEAT_SEAM)
    zc = 1.965 - mw.translation.z
    back = [f for f in bm.faces if ccls(f) in (B.C_FABRIC, B.C_VINYL)
            and abs((mw @ f.calc_center_median()).z - 1.965) < 0.06]
    he = _cut(bm, back, (0.0, 0.0, zc), (0.0, 0.0, 1.0))
    he = [e for e in he if e.is_valid and all(ccls(lf) in (B.C_FABRIC, B.C_VINYL) for lf in e.link_faces)]
    n_hd = _groove(bm, cl, he, 0.006, 0.004, C_SEAT_SEAM)
    for f in bm.faces:
        if ccls(f) in (B.C_FABRIC, B.C_VINYL):
            f[cl] = float(C_SEAT)
    _commit(o, bm)
    o["cpv2_r2_seat"] = 1
    return {"seat_tris": (t0, _cnt_tris(o)), "piping_faces": n_pip, "pleat_faces": n_pl, "headrest_faces": n_hd}


# ---------------------------------------------------------------------------
# Dash panel gaps
# ---------------------------------------------------------------------------
def _dash_region(c):
    return c.y > 4.95 and 1.15 < c.z < 1.95


def dash_gaps(width=0.0025, depth=0.003, boundary=False, plates=False):
    out = {}
    o = bpy.data.objects["Cockpit_Interior"]
    if not o.get("cpv2_r2_gaps"):
        t0 = _cnt_tris(o)
        bm, cl = _bm(o)
        mw = o.matrix_world

        def ccls(f):
            return int(round(f[cl]))

        e1 = [e for e in bm.edges if len(e.link_faces) == 2
              and {ccls(e.link_faces[0]), ccls(e.link_faces[1])} == {B.C_UPPER, B.C_LOWER}
              and _dash_region(mw @ ((e.verts[0].co + e.verts[1].co) * 0.5))]
        e2 = [e for e in bm.edges if len(e.link_faces) == 2
              and (ccls(e.link_faces[0]) == B.C_HOOD) != (ccls(e.link_faces[1]) == B.C_HOOD)
              and min(ccls(e.link_faces[0]), ccls(e.link_faces[1])) >= 0]
        n1 = _groove(bm, cl, e1 + e2, width, depth, C_GAP) if boundary else 0
        cuts = []
        for xs in (-0.985, -0.295):
            reg = [f for f in bm.faces if ccls(f) == B.C_LOWER
                   and (mw @ f.calc_center_median()).y > 5.0
                   and 1.00 < (mw @ f.calc_center_median()).z < 1.48
                   and abs((mw @ f.calc_center_median()).x - xs) < 0.12
                   and (mw.to_3x3() @ f.normal).y < -0.25]
            cuts += _cut(bm, reg, (xs, 0.0, 0.0), (1.0, 0.0, 0.0))
        for zs in (1.86, 2.32):
            reg = [f for f in bm.faces if ccls(f) == B.C_LOWER
                   and (mw @ f.calc_center_median()).x < -1.0
                   and (mw @ f.calc_center_median()).y > 4.55
                   and abs((mw @ f.calc_center_median()).z - zs) < 0.10]
            cuts += _cut(bm, reg, (0.0, 0.0, zs), (0.0, 0.0, 1.0))
        cuts = [e for e in cuts if e.is_valid and all(ccls(lf) == B.C_LOWER for lf in e.link_faces)]
        n2 = _groove(bm, cl, cuts, width, depth, C_GAP)
        _commit(o, bm)
        o["cpv2_r2_gaps"] = 1
        out["Cockpit_Interior"] = {"tris": (t0, _cnt_tris(o)), "pad_hood_gap_faces": n1, "knee_pillar_gap_faces": n2}

    p = bpy.data.objects["Dash_Trim_Inlay"]
    if plates and not p.get("cpv2_r2_gaps"):
        t0 = _cnt_tris(p)
        bm, cl = _bm(p)
        plate = [f for f in bm.faces if int(round(f[cl])) == B.C_GRAPHITE]
        seen = set()
        edges = []
        for f in plate:
            if f in seen:
                continue
            stack = [f]
            isl = []
            seen.add(f)
            while stack:
                c = stack.pop()
                isl.append(c)
                for e in c.edges:
                    for g in e.link_faces:
                        if g not in seen and int(round(g[cl])) == B.C_GRAPHITE:
                            seen.add(g)
                            stack.append(g)
            nrm = Vector((0.0, 0.0, 0.0))
            for c in isl:
                nrm += c.normal * c.calc_area()
            if nrm.length < 1e-9:
                continue
            nrm.normalize()
            front = {c for c in isl if c.normal.dot(nrm) > 0.93}
            for c in front:
                for e in c.edges:
                    if len(e.link_faces) == 2 and any(g not in front for g in e.link_faces):
                        edges.append(e)
        n3 = _groove(bm, cl, edges, width, 0.0022, C_GAP)
        _commit(p, bm)
        p["cpv2_r2_gaps"] = 1
        out["Dash_Trim_Inlay"] = {"tris": (t0, _cnt_tris(p)), "plate_gap_faces": n3}
    return out


def reclassify_r2():
    stats = {}
    for o in B._objs():
        me = o.data
        vals = [0.0] * len(me.polygons)
        me.attributes["cpv2_class"].data.foreach_get("value", vals)
        for i, v in enumerate(vals):
            c = int(round(v))
            if o.name == "Cockpit_Interior":
                if c == B.C_UPPER:
                    vals[i] = float(C_PAD)
                elif c == B.C_LOWER:
                    vals[i] = float(C_GRAIN)
            elif o.name == "Dash_Trim_Inlay" and c == B.C_GRAPHITE:
                vals[i] = float(C_GRAIN)
            elif o.name == "Seat_Driver" and c in (B.C_FABRIC, B.C_VINYL):
                vals[i] = float(C_SEAT)
        me.attributes["cpv2_class"].data.foreach_set("value", vals)
        me.update()
        cnt = {}
        for v in vals:
            cnt[int(round(v))] = cnt.get(int(round(v)), 0) + 1
        stats[o.name] = cnt
    return stats


def tiling_uvs():
    """Smart-project pad/grain faces, then scale every island to world metres / tile size."""
    import cv2_uv as UV
    objs = list(B._objs())
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.tool_settings.mesh_select_mode = (False, False, True)
    bpy.ops.object.select_all(action="DESELECT")
    used = []
    for o in objs:
        me = o.data
        cls = [0.0] * len(me.polygons)
        me.attributes["cpv2_class"].data.foreach_get("value", cls)
        mask = [int(round(c)) in TILING for c in cls]
        if any(mask):
            UV._select_faces(me, mask)
            me.uv_layers.active = me.uv_layers["UVMap"]
            o.select_set(True)
            used.append(o)
    if not used:
        return {}
    bpy.context.view_layer.objects.active = used[0]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.context.tool_settings.use_uv_select_sync = True
    bpy.ops.uv.smart_project(angle_limit=math.radians(40.0), island_margin=0.0, area_weight=0.0,
                             correct_aspect=True, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    out = {}
    for o in used:
        bm = bmesh.new()
        bm.from_mesh(o.data)
        uv = bm.loops.layers.uv["UVMap"]
        cl = bm.faces.layers.float["cpv2_class"]
        faces = [f for f in bm.faces if int(round(f[cl])) in TILING]
        n = 0
        for isl in UV._islands(bm, uv, faces):
            a3 = sum(f.calc_area() for f in isl)
            auv = 0.0
            for f in isl:
                ls = [l[uv].uv for l in f.loops]
                for i in range(1, len(ls) - 1):
                    auv += abs((ls[i] - ls[0]).cross(ls[i + 1] - ls[0])) * 0.5
            if auv < 1e-12 or a3 < 1e-12:
                continue
            tile = TILE_PAD if int(round(isl[0][cl])) == C_PAD else TILE_GRAIN
            k = math.sqrt(a3 / auv) / tile
            off = Vector(((n * 0.618) % 1.0, (n * 0.382) % 1.0))
            for f in isl:
                for l in f.loops:
                    l[uv].uv = l[uv].uv * k + off
            n += 1
        bm.to_mesh(o.data)
        bm.free()
        o.select_set(False)
        out[o.name] = n
    return out


def fix_ribbon_uvs():
    import cv2_seams as SM
    o = bpy.data.objects["Cockpit_Interior"]
    me = o.data
    cls = [0.0] * len(me.polygons)
    me.attributes["cpv2_class"].data.foreach_get("value", cls)
    uv = me.uv_layers["UVMap"].data
    n = 0
    for p in me.polygons:
        if int(round(cls[p.index])) == SM.C_RIBBON:
            for li in p.loop_indices:
                u = uv[li].uv.x
                uv[li].uv = (SM.RIB_U0 if u < 0.985 or (0.9885 < u < 0.994) else SM.RIB_U1, SM.RIB_V)
            n += 1
    return n


MATS_R2 = {"atlas": "mat_cpv2_cockpit", C_PAD: "mat_cpv2_pad", C_GRAIN: "mat_cpv2_grain", "glass": "mat_cpv2_glass"}


def assign_materials_r2():
    out = {}
    mats = {}
    for k, n in MATS_R2.items():
        m = bpy.data.materials.get(n) or bpy.data.materials.new(n)
        m.use_nodes = True
        m.use_backface_culling = True
        mats[k] = m
    for o in B._objs():
        me = o.data
        cls = [0.0] * len(me.polygons)
        me.attributes["cpv2_class"].data.foreach_get("value", cls)
        need = set()
        for c in cls:
            ci = int(round(c))
            if ci == -2:
                need.add("glass")
            elif ci in (C_PAD, C_GRAIN):
                need.add(ci)
            elif ci >= 0:
                need.add("atlas")
        for k in need:
            if mats[k].name not in [m.name if m else "" for m in me.materials]:
                me.materials.append(mats[k])
        names = [m.name if m else "" for m in me.materials]
        idx = [0] * len(me.polygons)
        me.polygons.foreach_get("material_index", idx)
        for i, c in enumerate(cls):
            ci = int(round(c))
            if ci == -2:
                idx[i] = names.index(mats["glass"].name)
            elif ci in (C_PAD, C_GRAIN):
                idx[i] = names.index(mats[ci].name)
            elif ci >= 0:
                idx[i] = names.index(mats["atlas"].name)
        me.polygons.foreach_set("material_index", idx)
        me.update()
        with bpy.context.temp_override(object=o, active_object=o, selected_objects=[o], selected_editable_objects=[o]):
            bpy.ops.object.material_slot_remove_unused()
        out[o.name] = [m.name for m in o.data.materials]
    return out


def collapse_gap_uvs():
    n = 0
    for o in B._objs():
        me = o.data
        cls = [0.0] * len(me.polygons)
        me.attributes["cpv2_class"].data.foreach_get("value", cls)
        uv = me.uv_layers["UVMap"].data
        for p in me.polygons:
            if int(round(cls[p.index])) == C_GAP:
                for li in p.loop_indices:
                    uv[li].uv = GAP_UV
                n += 1
    return n
