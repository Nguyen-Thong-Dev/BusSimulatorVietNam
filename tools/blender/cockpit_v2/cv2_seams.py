"""Cockpit v2 round 2: panel-gap seam strips along the visible part borders of the dash.

The dash is built from separate, intersecting lofted solids (fascia pad, knee panel, hood ring,
wing/pod plates), so there is no shared topology to bevel into a true groove there. Instead we:
  1. ray-scan the dash from the 1P eye (cluster/wheel/stalks/buttons hidden so the full outline is found),
  2. detect borders between part labels (pad|knee, pad|hood, knee|hood, pad|plate, knee|plate, pad|pillar),
  3. chain, smooth, resample (6 mm) and snap the border points back onto the surface,
  4. add a 4.5 mm geometry strip (+0.8 mm lift) whose UVs span a cross-profile in the atlas edge strip:
     light chamfer edge | near-black gap | light chamfer edge.
Strip faces live inside Cockpit_Interior (static), class C_RIBBON. No node is added or renamed.
"""
import math

import bmesh
import bpy
from mathutils import Vector

import cv2_build as B
import cv2_scene as S

C_RIBBON = 16
RIB_W = 0.0045
RIB_LIFT = 0.0008
RIB_U0, RIB_U1 = 0.9725, 0.9965
RIB_V = 0.25
HIDE_FOR_SCAN = [
    "SteeringWheel", "Stalk_Left", "Stalk_Right", "Needle_Speed", "Needle_RPM", "Dash_LCD_Surface",
    "Glass_Exterior", "Seat_Driver", "GearLever", "ParkingBrakeLever", "Pedal_Gas", "Pedal_Brake",
    "Btn_Headlights", "Btn_HighBeam", "Btn_Hazard", "Btn_Wiper", "Btn_DoorFront", "Btn_DoorMid",
    "Btn_ParkingBrake", "Btn_Retarder", "Mirror_L", "Mirror_R", "MirrorSurface_L", "MirrorSurface_R",
    "Wiper_L", "Wiper_R",
]
WANTED = {
    frozenset(("PAD", "KNEE")), frozenset(("PAD", "HOOD")), frozenset(("KNEE", "HOOD")),
    frozenset(("PAD", "PLATE")), frozenset(("KNEE", "PLATE")), frozenset(("PAD", "PILLAR")),
}
GLASSY = {"mat_glass_windshield", "mat_glass_tinted", "mat_lens_clear", "mat_cpv2_glass"}


def _label_tables():
    tabs = {}
    for n in ("Cockpit_Interior", "Dash_Trim_Inlay", "Dash_Backlight"):
        o = bpy.data.objects[n]
        me = o.data
        cls = [0.0] * len(me.polygons)
        me.attributes["cpv2_class"].data.foreach_get("value", cls)
        tabs[n] = (cls, [p.material_index for p in me.polygons], [m.name if m else "" for m in me.materials])
    return tabs


def _label(obj, idx, loc, tabs):
    n = obj.name
    if n not in tabs:
        return "OTHER", False
    cls, mi, mats = tabs[n]
    if idx >= len(cls):
        return "OTHER", False
    if mats[mi[idx]] in GLASSY:
        return None, True
    c = int(round(cls[idx]))
    if n == "Dash_Trim_Inlay":
        return ("PLATE" if c in (B.C_GRAPHITE, 12) else "OTHER"), False
    if n == "Dash_Backlight":
        return "HOOD", False
    if c in (B.C_UPPER, 11):      # 11 = round-2 C_PAD (reclassified upper pad)
        return "PAD", False
    if c == B.C_HOOD:
        return "HOOD", False
    if c in (B.C_LOWER, 12):      # 12 = round-2 C_GRAIN (reclassified lower dash / pillar)
        if loc.x < -1.0 and loc.y > 4.55 and loc.z > 1.55:
            return "PILLAR", False
        if loc.y > 4.95 and 1.0 < loc.z < 1.95:
            return "KNEE", False
    return "OTHER", False


def _cast(dg, origin, d, tabs, maxd=4.0):
    o = origin.copy()
    travelled = 0.0
    for _ in range(6):
        hit, loc, nrm, idx, obj, _m = bpy.context.scene.ray_cast(dg, o, d, distance=maxd - travelled)
        if not hit:
            return None
        lab, glassy = _label(obj.original, idx, loc, tabs)
        if glassy:
            travelled += (loc - o).length + 0.001
            o = loc + d * 0.001
            continue
        return lab, loc.copy(), nrm.copy()
    return None


def scan(step_deg=0.1, yaw=(-42.0, 42.0), pitch=(-44.0, -2.0)):
    hidden = []
    for n in HIDE_FOR_SCAN:
        o = bpy.data.objects.get(n)
        if o is not None and not o.hide_viewport:
            o.hide_viewport = True
            hidden.append(o)
    try:
        dg = bpy.context.evaluated_depsgraph_get()
        dg.update()
        tabs = _label_tables()
        eye = S.EYE.copy()
        ny = int((yaw[1] - yaw[0]) / step_deg) + 1
        npt = int((pitch[1] - pitch[0]) / step_deg) + 1
        grid = {}
        for j in range(npt):
            p = math.radians(pitch[0] + j * step_deg)
            cp, sp = math.cos(p), math.sin(p)
            for i in range(ny):
                yw = math.radians(yaw[0] + i * step_deg)
                d = Vector((-math.sin(yw) * cp, math.cos(yw) * cp, sp))
                r = _cast(dg, eye, d, tabs)
                if r is not None and r[0] not in (None, "OTHER"):
                    grid[(i, j)] = r
        pts = {}
        for (i, j), (la, pa, na) in grid.items():
            for di, dj in ((1, 0), (0, 1)):
                q = grid.get((i + di, j + dj))
                if q is None:
                    continue
                lb, pb, nb = q
                if lb == la:
                    continue
                key = frozenset((la, lb))
                if key not in WANTED:
                    continue
                hood = "HOOD" in key
                if (pa - pb).length > (0.035 if hood else 0.012):
                    continue
                if hood:
                    near = pb if la == "HOOD" else pa
                else:
                    near = pa if (pa - eye).length < (pb - eye).length else pb
                nn = (na + nb).normalized() if (na + nb).length > 1e-6 else na
                pts.setdefault(key, []).append(((i, j), near, nn))
        return {k: v for k, v in pts.items()}, len(grid)
    finally:
        for o in hidden:
            o.hide_viewport = False


def _components(samples):
    cell = {}
    for s in samples:
        cell.setdefault(s[0], []).append(s)
    seen = set()
    comps = []
    for c in cell:
        if c in seen:
            continue
        stack = [c]
        seen.add(c)
        comp = []
        while stack:
            k = stack.pop()
            comp.extend(cell[k])
            for di in (-2, -1, 0, 1, 2):
                for dj in (-2, -1, 0, 1, 2):
                    q = (k[0] + di, k[1] + dj)
                    if q in cell and q not in seen:
                        seen.add(q)
                        stack.append(q)
        comps.append(comp)
    return comps


def _dedupe(points, vox=0.003):
    g = {}
    for p, n in points:
        k = (round(p.x / vox), round(p.y / vox), round(p.z / vox))
        if k in g:
            a = g[k]
            a[0] += p
            a[1] += n
            a[2] += 1
        else:
            g[k] = [p.copy(), n.copy(), 1]
    return [(a[0] / a[2], a[1].normalized()) for a in g.values()]


def _chain(points, gap=0.025):
    if len(points) < 3:
        return []
    cen = sum((p for p, _n in points), Vector()) / len(points)
    rest = list(points)
    start = max(rest, key=lambda t: (t[0] - cen).length)
    rest.remove(start)
    chains = []
    cur = [start]
    while rest:
        last = cur[-1][0]
        best = min(rest, key=lambda t: (t[0] - last).length)
        if (best[0] - last).length > gap:
            chains.append(cur)
            far = max(rest, key=lambda t: (t[0] - cen).length)
            rest.remove(far)
            cur = [far]
            continue
        rest.remove(best)
        cur.append(best)
    chains.append(cur)
    return [c for c in chains if len(c) >= 6]


def _resample(chain, step=0.006, smooth=3):
    P = [p for p, _n in chain]
    N = [n for _p, n in chain]
    # smooth raw chain
    def sm(arr, k):
        out = []
        for i in range(len(arr)):
            lo, hi = max(0, i - k), min(len(arr), i + k + 1)
            v = sum(arr[lo:hi], Vector()) / (hi - lo)
            out.append(v)
        return out
    P = sm(P, smooth)
    N = [n.normalized() for n in sm(N, smooth)]
    acc = [0.0]
    for i in range(1, len(P)):
        acc.append(acc[-1] + (P[i] - P[i - 1]).length)
    L = acc[-1]
    if L < 0.03:
        return []
    out = []
    t = 0.0
    k = 0
    while t <= L:
        while k < len(acc) - 2 and acc[k + 1] < t:
            k += 1
        seg = max(acc[k + 1] - acc[k], 1e-9)
        f = (t - acc[k]) / seg
        out.append((P[k].lerp(P[k + 1], f), N[k].lerp(N[k + 1], f).normalized()))
        t += step
    return out


def _snap(dg, pts, tabs, key):
    eye = S.EYE
    out = []
    for p, n in pts:
        d = (p - eye).normalized()
        r = _cast(dg, eye, d, tabs, maxd=(p - eye).length + 0.05)
        if r is None:
            continue
        lab, loc, nrm = r
        if (loc - p).length > 0.01:
            continue
        out.append((loc, nrm))
    return out


def build_ribbons(samples_by_key):
    o = bpy.data.objects["Cockpit_Interior"]
    hidden = []
    for n in HIDE_FOR_SCAN:
        ob = bpy.data.objects.get(n)
        if ob is not None and not ob.hide_viewport:
            ob.hide_viewport = True
            hidden.append(ob)
    try:
        dg = bpy.context.evaluated_depsgraph_get()
        dg.update()
        tabs = _label_tables()
        polylines = []
        for key, samples in samples_by_key.items():
            for comp in _components(samples):
                pts = _dedupe([(p, n) for _c, p, n in comp])
                for ch in _chain(pts):
                    rs = _snap(dg, _resample(ch), tabs, key)
                    # split at snap holes
                    cur = []
                    for q in rs:
                        if cur and (q[0] - cur[-1][0]).length > 0.02:
                            if len(cur) >= 4:
                                polylines.append((key, cur))
                            cur = []
                        cur.append(q)
                    if len(cur) >= 4:
                        polylines.append((key, cur))
    finally:
        for ob in hidden:
            ob.hide_viewport = False
    bm = bmesh.new()
    bm.from_mesh(o.data)
    cl = bm.faces.layers.float["cpv2_class"]
    uv = bm.loops.layers.uv["UVMap"]
    uvo = bm.loops.layers.uv.get("orig_uv")
    _mn = [m.name if m else "" for m in o.data.materials]
    mi = _mn.index("mat_dash_vinyl") if "mat_dash_vinyl" in _mn else _mn.index("mat_cpv2_cockpit")
    mw_inv = o.matrix_world.inverted()
    nfaces = 0
    total_len = 0.0
    for key, pl in polylines:
        n = len(pl)
        L, R = [], []
        for i in range(n):
            p, nr = pl[i]
            t = (pl[min(i + 1, n - 1)][0] - pl[max(i - 1, 0)][0])
            if t.length < 1e-9:
                t = Vector((1, 0, 0))
            t.normalize()
            s = t.cross(nr)
            if s.length < 1e-9:
                continue
            s.normalize()
            base = p + nr * RIB_LIFT
            L.append(bm.verts.new(mw_inv @ (base + s * RIB_W * 0.5)))
            R.append(bm.verts.new(mw_inv @ (base - s * RIB_W * 0.5)))
        for i in range(len(L) - 1):
            f = bm.faces.new((L[i], R[i], R[i + 1], L[i + 1]))
            f.normal_update()   # round 2b fix: new faces have no normal yet -> flip test was a no-op
            fn = f.normal
            ref = pl[min(i, n - 1)][1]
            if fn.dot(ref) < 0:
                f.normal_flip()
            f.material_index = mi
            f.smooth = False
            f[cl] = float(C_RIBBON)
            for lp in f.loops:
                lp[uv].uv = (RIB_U0 if lp.vert in L else RIB_U1, RIB_V)
                if uvo is not None:
                    lp[uvo].uv = (0.0, 0.0)
            nfaces += 1
            total_len += (L[i + 1].co - L[i].co).length
    bm.to_mesh(o.data)
    bm.free()
    o.data.update()
    return {"polylines": len(polylines), "ribbon_quads": nfaces, "ribbon_len_m": round(total_len, 2),
            "per_key": {"|".join(sorted(k)): sum(1 for kk, _ in polylines if kk == k) for k in samples_by_key}}
