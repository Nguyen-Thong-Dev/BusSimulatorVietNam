"""Cockpit v2 geometry + classification + atlas UV builder (Blender 5.3, run via MCP exec).

Steps (call in order, each is idempotent-guarded by custom props on the objects):
  prep()          copy original UVs to `orig_uv`, store class attribute layer
  rebuild_rim()   replace SteeringWheel rim tube with ergonomic grips/thumb rests + stitch groove
  deepen_hood()   raise the instrument hood brim (no driver-ward extension -> no sightline loss)
  classify()      per-face material class (face float attribute `cpv2_class`)
  fix_normals()   drop blobby custom normals, crisp sharp-by-angle shading
  atlas_uvs()     visibility-weighted unique UV atlas for every cpv2 face (atlas faces untouched)

Never calls read_factory_settings(). Node names / object transforms are never modified.
"""
import math

import bmesh
import bpy
from mathutils import Vector

import cv2_scene as S

TARGETS = [
    "Cockpit_Interior", "Dash_Trim_Inlay", "SteeringWheel", "Seat_Driver", "Dash_Backlight",
    "GearLever", "ParkingBrakeLever", "Pedal_Gas", "Pedal_Brake", "Stalk_Left", "Stalk_Right",
]
# materials that stay exactly as they are (faces + UVs untouched)
KEEP_MATS = {"mat_cockpit_ui_atlas", "mat_lens_red", "mat_glass_windshield"}
GLASS_SWAP = "mat_lens_clear"   # on Cockpit_Interior only -> mat_cpv2_glass

# material classes
C_UPPER, C_LOWER, C_LEATHER, C_SATIN, C_METAL, C_FLOOR, C_FABRIC, C_VINYL, C_RUBBER, C_GRAPHITE, C_HOOD = range(11)

RIM_RC = 0.240


def _objs():
    return [bpy.data.objects[n] for n in TARGETS]


def _mat_name(me, idx):
    m = me.materials[idx] if idx < len(me.materials) else None
    return m.name if m else ""


def prep():
    for o in _objs():
        me = o.data
        if "orig_uv" not in me.uv_layers:
            src = me.uv_layers[0]
            dst = me.uv_layers.new(name="orig_uv")
            buf = [0.0] * (len(me.loops) * 2)
            src.data.foreach_get("uv", buf)
            dst.data.foreach_set("uv", buf)
            me.uv_layers.active_index = 0
            me.uv_layers[0].active_render = True
        if "cpv2_class" not in me.attributes:
            me.attributes.new("cpv2_class", "FLOAT", "FACE")
    return {o.name: [u.name for u in o.data.uv_layers] for o in _objs()}


# ---------------------------------------------------------------------------
# Steering wheel rim
# ---------------------------------------------------------------------------
def _angdiff(a, b):
    d = (a - b + math.pi) % (2.0 * math.pi) - math.pi
    return d


def _rim_theta_samples():
    dense = 0.025
    coarse = 0.058
    zones = []
    for c, s in ((math.radians(-5.0), 1.0), (math.radians(175.0), -1.0)):
        a, b = c + s * (-0.80), c + s * 0.48
        zones.append((min(a, b), max(a, b)))
    pts = set()
    th = -math.pi
    while th < math.pi - 1e-6:
        in_dense = any(lo - 1e-9 <= th <= hi + 1e-9 or lo <= th + 2 * math.pi <= hi for lo, hi in zones)
        pts.add(round(th, 6))
        th += dense if in_dense else coarse
    # island seams
    for deg in (45.0, 135.0, -135.0, -45.0):
        pts.add(round(math.radians(deg), 6))
    return sorted(pts)


def _rim_profile_phis():
    base = [0.0, 0.36, 0.72, 1.08, 1.44, 1.80, 2.16, 2.52, 2.86, math.pi - 0.075, math.pi, math.pi + 0.075,
            3.42, 3.76, 4.12, 4.48, 4.84, 5.20, 5.56, 5.92]
    return base


def _rim_point(theta, phi, ax, X, U):
    # local zone parameter t (t > 0 = above the 3/9 spoke)
    best = None
    for c, s in ((math.radians(-5.0), 1.0), (math.radians(175.0), -1.0)):
        t = s * _angdiff(theta, c)
        if best is None or abs(t) < abs(best):
            best = t
    t = best
    g = math.exp(-((t - 0.02) / 0.42) ** 2)
    hr = 0.0205 + 0.0030 * g
    ha = 0.0180 + 0.0040 * g
    cphi, sphi = math.cos(phi), math.sin(phi)
    rho = RIM_RC + hr * cphi
    alp = ha * sphi
    nr, na = cphi / hr, sphi / ha
    ln = math.hypot(nr, na)
    nr, na = nr / ln, na / ln
    d = 0.0
    # thumb rest: shallow scoop on the inner-front quadrant just above the spoke
    d -= 0.0050 * math.exp(-((t - 0.27) / 0.095) ** 2) * math.exp(-(_angdiff(phi, 2.15) / 0.60) ** 2)
    # finger grip ridges on the inner-back quadrant below the spoke
    w = 1.0 / (1.0 + math.exp(-(t + 0.78) / 0.025)) * (1.0 - 1.0 / (1.0 + math.exp(-(t + 0.22) / 0.025)))
    ridge = (0.5 + 0.5 * math.cos(2.0 * math.pi * (t + 0.22) / 0.11)) ** 1.6
    d += 0.0019 * w * ridge * math.exp(-(_angdiff(phi, 4.35) / 0.85) ** 2)
    # leather wrap stitch groove on the inner circumference
    if abs(_angdiff(phi, math.pi)) < 1e-4:
        d -= 0.0010
    rho += d * nr
    alp += d * na
    rdir = X * math.cos(theta) + U * math.sin(theta)
    return rdir * rho + ax * alp


def rebuild_rim():
    o = bpy.data.objects["SteeringWheel"]
    if o.get("cpv2_rim_done"):
        return "already"
    me = o.data
    ax = S.STEER_AXIS.copy()
    X = Vector((1.0, 0.0, 0.0))
    U = ax.cross(X).normalized()
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    vinyl_idx = [i for i, m in enumerate(me.materials) if m and m.name == "mat_dash_vinyl"][0]
    # find rim faces: whole loose parts fully inside the rim tube band
    seen = set()
    kill = []
    for f in bm.faces:
        if f.index in seen:
            continue
        stack = [f]
        comp = []
        seen.add(f.index)
        while stack:
            c = stack.pop()
            comp.append(c)
            for e in c.edges:
                for g2 in e.link_faces:
                    if g2.index not in seen:
                        seen.add(g2.index)
                        stack.append(g2)
        ok = True
        for c in comp:
            if c.material_index != vinyl_idx:
                ok = False
                break
            for v in c.verts:
                a = v.co.dot(ax)
                r = (v.co - ax * a).length
                if not (0.211 <= r <= 0.268 and abs(a) <= 0.0245):
                    ok = False
                    break
            if not ok:
                break
        if ok:
            kill.extend(comp)
    old_tris = sum(len(f.verts) - 2 for f in kill)
    bmesh.ops.delete(bm, geom=list(set(kill)), context="FACES")

    thetas = _rim_theta_samples()
    phis = _rim_profile_phis()
    nt, npf = len(thetas), len(phis)
    rings = []
    for th in thetas:
        rings.append([bm.verts.new(_rim_point(th, ph, ax, X, U)) for ph in phis])
    uv_main = bm.loops.layers.uv["UVMap"]
    uv_orig = bm.loops.layers.uv["orig_uv"]
    uv_rim = bm.loops.layers.uv.get("rimparam") or bm.loops.layers.uv.new("rimparam")
    seams = [math.radians(d) for d in (-135.0, -45.0, 45.0, 135.0)]

    def island_of(th_mid):
        # islands: [-135,-45], [-45,45], [45,135], [135,225]
        for k in range(3):
            if seams[k] <= th_mid <= seams[k + 1]:
                return k, seams[k]
        return 3, seams[3]

    # profile arclength (approx, from base ellipse) for V
    def prof_len(k):
        hr, ha = 0.0205, 0.0180
        acc = 0.0
        for j in range(k):
            p0 = Vector((hr * math.cos(phis[j]), ha * math.sin(phis[j])))
            p1 = Vector((hr * math.cos(phis[j + 1] if j + 1 < npf else 2 * math.pi),
                         ha * math.sin(phis[j + 1] if j + 1 < npf else 2 * math.pi)))
            acc += (p1 - p0).length
        return acc

    plens = [prof_len(k) for k in range(npf + 1)]
    groove_len = plens[10]
    new_faces = []
    for i in range(nt):
        i2 = (i + 1) % nt
        th0 = thetas[i]
        th1 = thetas[i2] if i2 != 0 else thetas[0] + 2.0 * math.pi
        isl, start = island_of(0.5 * (th0 + th1) if 0.5 * (th0 + th1) <= math.pi else 0.5 * (th0 + th1) - 2 * math.pi)
        for j in range(npf):
            j2 = (j + 1) % npf
            vs = (rings[i][j], rings[i2][j], rings[i2][j2], rings[i][j2])
            try:
                f = bm.faces.new(vs)
            except ValueError:
                continue
            f.material_index = vinyl_idx
            f.smooth = True
            new_faces.append(f)
            corners = ((th0, j), (th1, j), (th1, j + 1), (th0, j + 1))
            for loop, (thc, jc) in zip(f.loops, corners):
                tc = thc
                while tc - start < -1e-6:
                    tc += 2 * math.pi
                while tc - start > 2 * math.pi - 1e-6:
                    tc -= 2 * math.pi
                u = RIM_RC * (tc - start)
                v = plens[jc]
                loop[uv_main].uv = (u, v + isl * 0.2)
                loop[uv_orig].uv = (0.0, 0.0)
                loop[uv_rim].uv = (tc, v - groove_len)
    # ensure normals outward
    bmesh.ops.recalc_face_normals(bm, faces=new_faces)
    for f in bm.faces:
        if f not in new_faces:
            for loop in f.loops:
                loop[uv_rim].uv = (0.0, 1.0)
    bm.to_mesh(me)
    bm.free()
    me.update()
    o["cpv2_rim_done"] = 1
    new_tris = sum(len(p.vertices) - 2 for p in me.polygons)
    return {"old_rim_tris": old_tris, "rim_rings": nt, "profile": npf, "wheel_tris_now": new_tris}


# ---------------------------------------------------------------------------
# Instrument hood
# ---------------------------------------------------------------------------
def deepen_hood(lift=0.014):
    """Raise the binnacle hood brim upward only (no driver-ward extension)."""
    o = bpy.data.objects["Cockpit_Interior"]
    if o.get("cpv2_hood_done"):
        return "already"
    me = o.data
    moved = 0
    sel = set()
    for p in me.polygons:
        mn = _mat_name(me, p.material_index)
        if mn not in ("mat_dash_vinyl", "mat_trim_black"):
            continue
        for vi in p.vertices:
            v = me.vertices[vi].co
            if -0.885 <= v.x <= -0.395 and 5.22 <= v.y <= 5.40 and 1.545 <= v.z <= 1.66:
                sel.add(vi)
    for vi in sel:
        v = me.vertices[vi].co
        # falloff toward the hood ends so it blends into the dash arch
        fx = 1.0 - min(1.0, max(0.0, (abs(v.x + 0.64) - 0.19) / 0.06))
        fz = min(1.0, max(0.0, (v.z - 1.545) / 0.03))
        v.z += lift * fx * fz
        moved += 1
    me.update()
    o["cpv2_hood_done"] = 1
    return {"hood_verts_moved": moved}


# ---------------------------------------------------------------------------
# Classification
# ---------------------------------------------------------------------------
def classify():
    stats = {}
    for o in _objs():
        me = o.data
        attr = me.attributes["cpv2_class"]
        vals = [-1.0] * len(me.polygons)
        mw = o.matrix_world
        for p in me.polygons:
            mn = _mat_name(me, p.material_index)
            c = mw @ p.center
            n = (mw.to_3x3() @ p.normal).normalized()
            cls = -1
            if mn in KEEP_MATS:
                cls = -1
            elif mn == GLASS_SWAP:
                cls = -2 if o.name == "Cockpit_Interior" else -1
            elif o.name == "Cockpit_Interior":
                if mn == "mat_cabin_fabrics":
                    cls = C_FLOOR
                elif mn in ("mat_rim_alloy", "mat_exhaust_chrome", "mat_dash_trim"):
                    cls = C_METAL
                else:
                    is_dash = c.y > 4.95 and 1.25 < c.z < 1.95
                    if -0.86 <= c.x <= -0.42 and 5.32 <= c.y <= 5.455 and 1.44 <= c.z <= 1.585:
                        cls = C_HOOD
                    elif is_dash and n.z > 0.42:
                        cls = C_UPPER
                    else:
                        cls = C_LOWER
            elif o.name == "Dash_Trim_Inlay":
                cls = {"mat_dash_trim": C_GRAPHITE, "mat_trim_black": C_SATIN, "mat_rim_alloy": C_METAL}.get(mn, -1)
            elif o.name == "Dash_Backlight":
                cls = {"mat_trim_black": C_HOOD, "mat_exhaust_chrome": C_METAL}.get(mn, -1)
            elif o.name == "SteeringWheel":
                if mn == "mat_dash_vinyl":
                    lp = p.center
                    ax = S.STEER_AXIS
                    a = lp.dot(ax)
                    r = (lp - ax * a).length
                    cls = C_LEATHER if r > 0.205 else (C_SATIN if r < 0.115 else C_LEATHER)
                elif mn == "mat_exhaust_chrome":
                    cls = C_METAL
                elif mn == "mat_trim_black":
                    cls = C_SATIN
            elif o.name == "Seat_Driver":
                cls = {"mat_rim_alloy": C_SATIN, "mat_trim_black": C_SATIN, "mat_dash_vinyl": C_VINYL,
                       "mat_cabin_fabrics": C_FABRIC}.get(mn, -1)
            elif o.name in ("Pedal_Gas", "Pedal_Brake"):
                cls = {"mat_rim_alloy": C_METAL, "mat_dash_vinyl": C_RUBBER}.get(mn, -1)
            elif o.name in ("GearLever", "ParkingBrakeLever"):
                cls = {"mat_trim_black": C_SATIN, "mat_rim_alloy": C_METAL, "mat_exhaust_chrome": C_METAL,
                       "mat_dash_vinyl": C_VINYL}.get(mn, -1)
            elif o.name in ("Stalk_Left", "Stalk_Right"):
                cls = C_SATIN if mn == "mat_trim_black" else -1
            vals[p.index] = float(cls)
            stats.setdefault(o.name, {}).setdefault(int(cls), 0)
            stats[o.name][int(cls)] += 1
        attr.data.foreach_set("value", vals)
        me.update()
    return stats


def fix_normals(angle_deg=38.0):
    out = {}
    for o in _objs():
        me = o.data
        if o.get("cpv2_normals_done"):
            continue
        bm = bmesh.new()
        bm.from_mesh(me)
        cls_layer = bm.faces.layers.float.get("cpv2_class")
        # weld split verts of cpv2 faces only (verts not touched by kept faces)
        keep_verts = set()
        for f in bm.faces:
            if f[cls_layer] < 0:
                keep_verts.update(f.verts)
        weld = [v for v in bm.verts if v not in keep_verts]
        n0 = len(bm.verts)
        bmesh.ops.remove_doubles(bm, verts=weld, dist=0.00015)
        n1 = len(bm.verts)
        bm.to_mesh(me)
        bm.free()
        if me.has_custom_normals:
            with bpy.context.temp_override(object=o, active_object=o, selected_objects=[o], selected_editable_objects=[o]):
                bpy.ops.mesh.customdata_custom_splitnormals_clear()
        # sharp edges by angle, smooth faces
        lim = math.radians(angle_deg)
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        bm = bmesh.new()
        bm.from_mesh(me)
        for e in bm.edges:
            if len(e.link_faces) == 2:
                e.smooth = e.calc_face_angle(0.0) < lim
            else:
                e.smooth = False
        bm.to_mesh(me)
        bm.free()
        me.update()
        o["cpv2_normals_done"] = 1
        out[o.name] = (n0, n1)
    return out
