"""Cockpit v2 round 2b: make the dash / A-pillar shut lines read from the 1P eye at 720p.

  widen_ribbons()    existing C_RIBBON seam strips: 4.5 mm -> 7 mm wide, +0.5 mm extra lift
  groove_ribbons()   add profile strips over the true grooves (knee splits x=-0.985/-0.295,
                     A-pillar trim split z=1.86/2.32) so the joints get a light chamfer edge
                     on both sides of the dark gap (the grain plastic around them is near-black
                     in shadow, so a dark-only groove disappears).
Strips live inside Cockpit_Interior (static), class C_RIBBON, material mat_cpv2_cockpit, UV on the
atlas right-strip cross-profile. No node is added, renamed or moved.
"""
import bmesh
import bpy
from mathutils import Vector

import cv2_r2 as R
import cv2_scene as S
import cv2_seams as SM

NEW_W = 0.0070
EXTRA_LIFT = 0.0005
GROOVE_W = 0.0070
GROOVE_LIFT = 0.0012
PLANES = [("x", -0.985), ("x", -0.295), ("z", 1.86), ("z", 2.32)]


def delete_ribbons():
    o = bpy.data.objects["Cockpit_Interior"]
    bm = bmesh.new()
    bm.from_mesh(o.data)
    cl = bm.faces.layers.float["cpv2_class"]
    fs = [f for f in bm.faces if int(round(f[cl])) == SM.C_RIBBON]
    vs = {v for f in fs for v in f.verts}
    bmesh.ops.delete(bm, geom=fs, context="FACES_ONLY")
    bmesh.ops.delete(bm, geom=[v for v in vs if v.is_valid and not v.link_faces], context="VERTS")
    bm.to_mesh(o.data)
    bm.free()
    o.data.update()
    for k in ("cpv2_r2b_widen", "cpv2_r2b_groove", "cpv2_r2b_pillar"):
        if k in o:
            del o[k]
    return {"deleted": len(fs), "tris_now": sum(len(p.vertices) - 2 for p in o.data.polygons)}


def widen_ribbons(new_w=NEW_W, extra_lift=EXTRA_LIFT):
    o = bpy.data.objects["Cockpit_Interior"]
    if o.get("cpv2_r2b_widen"):
        return "already"
    bm = bmesh.new()
    bm.from_mesh(o.data)
    cl = bm.faces.layers.float["cpv2_class"]
    uv = bm.loops.layers.uv["UVMap"]
    rib = [f for f in bm.faces if int(round(f[cl])) == SM.C_RIBBON]
    side = {}
    for f in rib:
        for lp in f.loops:
            side[lp.vert] = lp[uv].uv.x < 0.985
    bm.normal_update()
    new_co = {}
    for f in rib:
        for e in f.edges:
            a, b = e.verts
            if a in side and b in side and side[a] != side[b]:
                if a in new_co and b in new_co:
                    continue
                m = (a.co + b.co) * 0.5
                d = a.co - b.co
                if d.length < 1e-9:
                    continue
                n = Vector((0.0, 0.0, 0.0))
                for lf in list(a.link_faces) + list(b.link_faces):
                    n += lf.normal
                n = n.normalized() if n.length > 1e-9 else Vector((0.0, 0.0, 0.0))
                h = d.normalized() * new_w * 0.5
                new_co[a] = m + h + n * extra_lift
                new_co[b] = m - h + n * extra_lift
    for v, co in new_co.items():
        v.co = co
    bm.to_mesh(o.data)
    bm.free()
    o.data.update()
    o["cpv2_r2b_widen"] = 1
    return {"ribbon_faces": len(rib), "moved_verts": len(new_co)}


def _ribbon(bm, cl, uv, mi, pts, width, lift, mw_inv):
    L, Rr = [], []
    n = len(pts)
    for i in range(n):
        p, nr = pts[i]
        t = pts[min(i + 1, n - 1)][0] - pts[max(i - 1, 0)][0]
        if t.length < 1e-9:
            continue
        t.normalize()
        s = t.cross(nr)
        if s.length < 1e-9:
            continue
        s.normalize()
        base = p + nr * lift
        L.append(bm.verts.new(mw_inv @ (base + s * width * 0.5)))
        Rr.append(bm.verts.new(mw_inv @ (base - s * width * 0.5)))
    nf = 0
    ln = 0.0
    for i in range(len(L) - 1):
        f = bm.faces.new((L[i], Rr[i], Rr[i + 1], L[i + 1]))
        f.normal_update()
        ref = pts[min(i, n - 1)][1]
        if (mw_inv.inverted().to_3x3() @ f.normal).dot(ref) < 0:
            f.normal_flip()
        f.material_index = mi
        f.smooth = False
        f[cl] = float(SM.C_RIBBON)
        for lp in f.loops:
            lp[uv].uv = (SM.RIB_U0 if lp.vert in L else SM.RIB_U1, SM.RIB_V)
        nf += 1
        ln += (L[i + 1].co - L[i].co).length
    return nf, ln


def groove_ribbons(width=GROOVE_W, lift=GROOVE_LIFT, step=0.006):
    """One straight strip per lip edge (edge shared by a gap face and a grain face on the low side of
    the cut plane), endpoints projected onto the cut plane. Coarse dash topology -> long straight lips."""
    o = bpy.data.objects["Cockpit_Interior"]
    if o.get("cpv2_r2b_groove"):
        return "already"
    mw = o.matrix_world
    nm = mw.to_3x3()
    mw_inv = mw.inverted()
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bm.normal_update()
    cl = bm.faces.layers.float["cpv2_class"]
    uv = bm.loops.layers.uv["UVMap"]
    mi = [m.name if m else "" for m in o.data.materials].index("mat_cpv2_cockpit")
    gap = {f for f in bm.faces if int(round(f[cl])) == R.C_GAP}
    eye = S.EYE
    out = {}
    tot_f = 0
    tot_l = 0.0
    segs_all = []
    for ax, val in PLANES:
        k = 0 if ax == "x" else 2
        nseg = 0
        seen = set()
        for f in gap:
            for e in f.edges:
                if e in seen:
                    continue
                seen.add(e)
                nb = [g for g in e.link_faces if g not in gap and int(round(g[cl])) != SM.C_RIBBON]
                if not nb:
                    continue
                g = nb[0]
                a, b = (mw @ e.verts[0].co), (mw @ e.verts[1].co)
                if abs(a[k] - val) > 0.004 or abs(b[k] - val) > 0.004:
                    continue
                if (mw @ g.calc_center_median())[k] > val:
                    continue          # use the low-side lip only (avoid duplicate strips)
                n = (nm @ g.normal).normalized()
                a[k] = val
                b[k] = val
                if (a - b).length < 0.002:
                    continue
                mid = (a + b) * 0.5
                if (eye - mid).normalized().dot(n) < 0.05:
                    continue
                segs_all.append([(a, n), (b, n)])
                nseg += 1
        out[f"{ax}={val}"] = nseg
    for sg in segs_all:
        (a, n), (b, _n) = sg
        t = (b - a).normalized()
        s = t.cross(n)
        if s.length < 1e-9:
            continue
        s.normalize()
        ext = t * (width * 0.25)      # small overlap so consecutive straight lips join without cracks
        pa, pb = a - ext + n * lift, b + ext + n * lift
        vs = [bm.verts.new(mw_inv @ (pa + s * width * 0.5)), bm.verts.new(mw_inv @ (pa - s * width * 0.5)),
              bm.verts.new(mw_inv @ (pb - s * width * 0.5)), bm.verts.new(mw_inv @ (pb + s * width * 0.5))]
        fc = bm.faces.new(vs)
        fc.normal_update()
        if (nm @ fc.normal).dot(n) < 0:
            fc.normal_flip()
        fc.material_index = mi
        fc.smooth = False
        fc[cl] = float(SM.C_RIBBON)
        for lp in fc.loops:
            lp[uv].uv = (SM.RIB_U0 if lp.vert in (vs[0], vs[3]) else SM.RIB_U1, SM.RIB_V)
        tot_f += 1
        tot_l += (b - a).length
    bm.to_mesh(o.data)
    bm.free()
    o.data.update()
    o["cpv2_r2b_groove"] = 1
    out["faces"] = tot_f
    out["len_m"] = round(tot_l, 3)
    out["tris_now"] = sum(len(p.vertices) - 2 for p in o.data.polygons)
    return out


def _quad_strip(bm, cl, uv, mi, nm, mw_inv, a, b, n, width, lift):
    t = (b - a)
    if t.length < 0.002:
        return 0
    t.normalize()
    s = t.cross(n)
    if s.length < 1e-9:
        return 0
    s.normalize()
    ext = t * (width * 0.25)
    pa, pb = a - ext + n * lift, b + ext + n * lift
    vs = [bm.verts.new(mw_inv @ (pa + s * width * 0.5)), bm.verts.new(mw_inv @ (pa - s * width * 0.5)),
          bm.verts.new(mw_inv @ (pb - s * width * 0.5)), bm.verts.new(mw_inv @ (pb + s * width * 0.5))]
    fc = bm.faces.new(vs)
    fc.normal_update()
    if (nm @ fc.normal).dot(n) < 0:
        fc.normal_flip()
    fc.material_index = mi
    fc.smooth = False
    fc[cl] = float(SM.C_RIBBON)
    for lp in fc.loops:
        lp[uv].uv = (SM.RIB_U0 if lp.vert in (vs[0], vs[3]) else SM.RIB_U1, SM.RIB_V)
    return 1


def pillar_ribbons(zs=(1.86, 2.32), width=GROOVE_W, lift=GROOVE_LIFT):
    """Joint strips across the eye-facing A-pillar trim faces (Cockpit_Interior grain class) at the
    trim split heights: plane/face intersection segments, no topology change on the trim."""
    o = bpy.data.objects["Cockpit_Interior"]
    if o.get("cpv2_r2b_pillar"):
        return "already"
    mw = o.matrix_world
    nm = mw.to_3x3()
    mw_inv = mw.inverted()
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bm.normal_update()
    cl = bm.faces.layers.float["cpv2_class"]
    uv = bm.loops.layers.uv["UVMap"]
    mi = [m.name if m else "" for m in o.data.materials].index("mat_cpv2_cockpit")
    eye = S.EYE
    segs = []
    for f in list(bm.faces):
        if int(round(f[cl])) != R.C_GRAIN:
            continue
        c = mw @ f.calc_center_median()
        if not (c.x < -1.0 and c.y > 4.55 and 1.5 < c.z < 2.6):
            continue
        n = (nm @ f.normal).normalized()
        if (eye - c).normalized().dot(n) < 0.05:
            continue
        co = [mw @ v.co for v in f.verts]
        for z in zs:
            hits = []
            for i in range(len(co)):
                p, q = co[i], co[(i + 1) % len(co)]
                if (p.z - z) * (q.z - z) < 0.0:
                    t = (z - p.z) / (q.z - p.z)
                    hits.append(p.lerp(q, t))
            if len(hits) == 2:
                segs.append((hits[0], hits[1], n))
    nf = 0
    ln = 0.0
    for a, b, n in segs:
        k = _quad_strip(bm, cl, uv, mi, nm, mw_inv, a, b, n, width, lift)
        nf += k
        ln += (b - a).length * k
    bm.to_mesh(o.data)
    bm.free()
    o.data.update()
    o["cpv2_r2b_pillar"] = 1
    return {"faces": nf, "len_m": round(ln, 3), "tris_now": sum(len(p.vertices) - 2 for p in o.data.polygons)}


def lift_and_prune_ribbons(extra_lift=0.0010, prune=True):
    """Lift every C_RIBBON quad a bit more off the surface (fewer buried dashes at part steps), then
    delete quads whose centre is hidden from all 1P eye samples by non-ribbon geometry."""
    import cv2_sightline as L
    o = bpy.data.objects["Cockpit_Interior"]
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bm.normal_update()
    cl = bm.faces.layers.float["cpv2_class"]
    rib = [f for f in bm.faces if int(round(f[cl])) == SM.C_RIBBON]
    vn = {}
    for f in rib:
        for v in f.verts:
            vn.setdefault(v, Vector((0.0, 0.0, 0.0)))
            vn[v] += f.normal
    for v, n in vn.items():
        if n.length > 1e-9:
            v.co += n.normalized() * extra_lift
    centres = [(f.index, o.matrix_world @ f.calc_center_median(), (o.matrix_world.to_3x3() @ f.normal).normalized())
               for f in rib]
    bm.to_mesh(o.data)
    bm.free()
    o.data.update()
    if not prune:
        return {"ribbon_faces": len(rib)}
    # hide ribbons from the ray test by temporarily testing against the ribbon-less scene is not possible
    # per-face, so use the hit location: a ribbon is visible if the first hit is (almost) at its centre.
    sc = bpy.context.scene
    hidden = []
    for hn in SM.HIDE_FOR_SCAN:
        ob_h = bpy.data.objects.get(hn)
        if ob_h is not None and not ob_h.hide_viewport:
            ob_h.hide_viewport = True
            hidden.append(ob_h)
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    clsv = [0.0] * len(o.data.polygons)
    o.data.attributes["cpv2_class"].data.foreach_get("value", clsv)
    dead = []
    for fi, c, n in centres:
        vis = False
        for e in L.EYES:
            d = c - e
            if d.normalized().dot(n) > -0.02:
                continue
            hit, loc, _nr, idx, ob, _m = sc.ray_cast(dg, e, d.normalized(), distance=d.length + 0.01)
            if hit and ob.original == o and int(round(clsv[idx])) == SM.C_RIBBON and (loc - c).length < 0.006:
                vis = True
                break
            if not hit:
                vis = True
                break
        if not vis:
            dead.append(fi)
    for ob_h in hidden:
        ob_h.hide_viewport = False
    if dead:
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bm.faces.ensure_lookup_table()
        fs = [bm.faces[i] for i in dead]
        vs = {v for f in fs for v in f.verts}
        bmesh.ops.delete(bm, geom=fs, context="FACES")
        bmesh.ops.delete(bm, geom=[v for v in vs if v.is_valid and not v.link_faces], context="VERTS")
        bm.to_mesh(o.data)
        bm.free()
        o.data.update()
    return {"ribbon_faces": len(rib), "pruned": len(dead),
            "tris_now": sum(len(p.vertices) - 2 for p in o.data.polygons)}


def _groove_ribbons_old(width=GROOVE_W, lift=GROOVE_LIFT, step=0.006):
    o = bpy.data.objects["Cockpit_Interior"]
    if o.get("cpv2_r2b_groove"):
        return "already"
    mw = o.matrix_world
    nm = mw.to_3x3()
    mw_inv = mw.inverted()
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bm.normal_update()
    cl = bm.faces.layers.float["cpv2_class"]
    uv = bm.loops.layers.uv["UVMap"]
    mi = [m.name if m else "" for m in o.data.materials].index("mat_cpv2_cockpit")
    gap = {f for f in bm.faces if int(round(f[cl])) == R.C_GAP}
    # lip verts: on a gap face AND on a non-gap, non-ribbon face
    lips = []
    for f in gap:
        for v in f.verts:
            others = [g for g in v.link_faces if g not in gap and int(round(g[cl])) != SM.C_RIBBON]
            if others:
                n = Vector((0.0, 0.0, 0.0))
                for g in others:
                    n += g.normal * g.calc_area()
                if n.length > 1e-12:
                    lips.append((mw @ v.co, (nm @ n).normalized()))
    eye = S.EYE
    out = {}
    tot_f = 0
    tot_l = 0.0
    for ax, val in PLANES:
        k = 0 if ax == "x" else 2
        pts = [(p.copy(), n) for p, n in lips if abs(p[k] - val) < 0.004]
        for p, _n in pts:
            p[k] = val
        if len(pts) < 4:
            out[f"{ax}={val}"] = 0
            continue
        # order along principal direction of the cut line
        c = sum((p for p, _ in pts), Vector()) / len(pts)
        cov = [[0.0] * 3 for _ in range(3)]
        for p, _ in pts:
            d = p - c
            for i in range(3):
                for j in range(3):
                    cov[i][j] += d[i] * d[j]
        from mathutils import Matrix
        M = Matrix(cov)
        dirv = Vector((1.0, 1.0, 1.0))
        for _ in range(30):
            dirv = (M @ dirv)
            dirv.normalize()
        pts.sort(key=lambda q: (q[0] - c).dot(dirv))
        # dedupe / average into ~step bins
        bins = []
        for p, n in pts:
            s = (p - c).dot(dirv)
            if bins and s - bins[-1][0] < step:
                b = bins[-1]
                b[1].append(p)
                b[2].append(n)
            else:
                bins.append([s, [p], [n]])
        line = []
        for s, ps, ns in bins:
            p = sum(ps, Vector()) / len(ps)
            n = sum(ns, Vector()).normalized()
            line.append((p, n))
        # split where the surface turns away from the eye or there is a hole
        segs, cur = [], []
        for p, n in line:
            facing = (eye - p).normalized().dot(n) > 0.05
            if cur and ((p - cur[-1][0]).length > 0.03 or not facing):
                if len(cur) >= 3:
                    segs.append(cur)
                cur = []
            if facing:
                cur.append((p, n))
        if len(cur) >= 3:
            segs.append(cur)
        nf_ax = 0
        for sgm in segs:
            nf, ln = _ribbon(bm, cl, uv, mi, sgm, width, lift, mw_inv)
            nf_ax += nf
            tot_l += ln
        tot_f += nf_ax
        out[f"{ax}={val}"] = nf_ax
    bm.to_mesh(o.data)
    bm.free()
    o.data.update()
    o["cpv2_r2b_groove"] = 1
    out["faces"] = tot_f
    out["len_m"] = round(tot_l, 3)
    out["tris_now"] = sum(len(p.vertices) - 2 for p in o.data.polygons)
    return out
