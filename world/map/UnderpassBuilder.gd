extends RefCounted

# Reusable 2-Level Sunken Underpass & Box-Tunnel Mesher for Real-World Map Engine v2 (v0.2.11).
# Builds reinforced concrete U-trough retaining walls (with 0.35 m inner safety curb plinths),
# open-ramp beveled parapets & dark-grey tubular steel handrails, covered concrete box-tunnel
# roof slabs (headroom >= clearance_m >= 4.75 m, flush top deck at surface_y_m - 0.02 m),
# QCVN diagonal yellow-black portal clearance chevrons, zero-dynamic-light ceiling LED strips,
# and watertight 1:1 StaticBody3D collision (LAYER_STATIC_PROPS walls/soffit/portals +
# LAYER_ROAD_TERRAIN roof deck). Strictly <= 3 draw calls total, 0 dynamic lights, 0 leaks.

const _GC := preload("res://core/GameConstants.gd"); const _Mats := preload("res://world/road/RoadMaterialsFactory.gd")
const _Mesher := preload("res://world/road/RoadSurfaceMesher.gd"); const _Guardrails := preload("res://world/road/RoadGuardrailsSigns.gd")
const _RoadGraph := preload("res://world/map/RoadGraph.gd")

const SAMPLE_STEP_M: float = 3.5; const MIN_CLEARANCE_M: float = 4.75; const PLINTH_H_M: float = 0.35
const PLINTH_TOE_W_M: float = 0.48; const PLINTH_TOP_W_M: float = 0.40; const HAUNCH_M: float = 0.35
const COPE_H_M: float = 0.12; const COPE_OVERHANG_M: float = 0.05; const RAIL_COL_EXTRA_H_M: float = 0.56
const PORTAL_PARAPET_D_M: float = 0.42; const CHEVRON_H_M: float = 0.42; const CHEVRON_STEP_M: float = 0.65
const LED_STEP_M: float = 8.0; const UV_SCALE: float = 0.22; const CUT_INSET_M: float = 0.15

const COL_GRIME: Color = Color(0.46, 0.45, 0.43, 1.0); const COL_PLINTH_T: Color = Color(0.72, 0.71, 0.68, 1.0)
const COL_PLINTH_B: Color = Color(0.42, 0.41, 0.39, 1.0); const COL_COPE: Color = Color(0.86, 0.85, 0.82, 1.0)
const COL_FASCIA: Color = Color(0.84, 0.83, 0.80, 1.0); const COL_DECK: Color = Color(0.75, 0.74, 0.71, 1.0)
const COL_HAUNCH: Color = Color(0.50, 0.50, 0.48, 1.0); const COL_STEEL: Color = Color(0.32, 0.34, 0.37, 1.0)
const COL_HOUSING: Color = Color(0.24, 0.26, 0.28, 1.0); const COL_CHEV_Y: Color = Color(0.98, 0.78, 0.10, 1.0)
const COL_CHEV_K: Color = Color(0.11, 0.11, 0.12, 1.0); const COL_LED: Color = Color(1.0, 0.96, 0.86, 1.0)

func clear() -> void: pass

func build_underpasses(parent: Node3D, _sector_id: String, sector_data: Dictionary, road_graph: _RoadGraph, _dem_mesher: RefCounted, road_mats: _Mats, stats: Dictionary) -> AABB:
	if parent == null or road_graph == null: return AABB()
	var specs: Array[Dictionary] = parse_underpass_specs(sector_data, road_graph)
	if specs.is_empty(): return AABB()
	if not stats.has("estimated_world_draw_calls"): stats["estimated_world_draw_calls"] = 0

	var root: Node3D = Node3D.new(); root.name = "Underpasses"; parent.add_child(root)
	var st_conc: SurfaceTool = SurfaceTool.new(); var st_steel: SurfaceTool = SurfaceTool.new(); var st_led: SurfaceTool = SurfaceTool.new()
	st_conc.begin(Mesh.PRIMITIVE_TRIANGLES); st_steel.begin(Mesh.PRIMITIVE_TRIANGLES); st_led.begin(Mesh.PRIMITIVE_TRIANGLES)
	var col_props: PackedVector3Array = PackedVector3Array(); var col_deck: PackedVector3Array = PackedVector3Array()
	var acc: Dictionary = {"aabb": AABB(), "has_aabb": false, "conc_tris": 0, "steel_tris": 0, "led_tris": 0}

	for sp: Dictionary in specs:
		_build_single_underpass(sp, road_graph, st_conc, st_steel, st_led, col_props, col_deck, acc)

	var sc_off := GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var mat_conc: Material = road_mats.mat_median if (road_mats != null and road_mats.mat_median != null) else _Mats.make_simple_mat(Color(0.80, 0.79, 0.76), 0.90, 0.0, false)
	var mat_steel: Material = road_mats.mat_guardrail if (road_mats != null and road_mats.mat_guardrail != null) else _Mats.make_simple_mat(COL_STEEL, 0.42, 0.65, false)
	if int(acc["conc_tris"]) > 0:
		_Mesher.commit_mesh_instance(st_conc, mat_conc, "median", "UnderpassConcrete", root, _Mats.VIS_RANGE_INFINITE_M, sc_off, true, stats)
	if int(acc["steel_tris"]) > 0:
		var smi: MeshInstance3D = _Mesher.commit_mesh_instance(st_steel, mat_steel, "guardrail", "UnderpassSteelRails", root, _Mats.VIS_RANGE_INFINITE_M, sc_off, false, stats)
		if smi != null: smi.layers = _GC.VISUAL_LAYER_WORLD_DETAIL
	if int(acc["led_tris"]) > 0:
		var lmi: MeshInstance3D = _Mesher.commit_mesh_instance(st_led, _make_led_material(), "underpass_led", "UnderpassCeilingLEDs", root, _Mats.VIS_RANGE_INFINITE_M, sc_off, false, stats)
		if lmi != null: lmi.layers = _GC.VISUAL_LAYER_WORLD_DETAIL

	_Mesher.add_concave_collision_body(root, "UnderpassWallsCollision", col_props, _GC.LAYER_STATIC_PROPS)
	_Mesher.add_concave_collision_body(root, "UnderpassRoofDeckCollision", col_deck, _GC.LAYER_ROAD_TERRAIN)
	stats["underpass_count"] = int(stats.get("underpass_count", 0)) + specs.size()
	stats["underpass_triangles"] = int(stats.get("underpass_triangles", 0)) + int(acc["conc_tris"]) + int(acc["steel_tris"]) + int(acc["led_tris"])
	return (acc["aabb"] as AABB) if bool(acc["has_aabb"]) else AABB()

# Standardizes underpass longitudinal spans to s_local along edge_id (matching RiverBridgeBuilder).
static func parse_underpass_specs(sector_data: Dictionary, rg: _RoadGraph) -> Array[Dictionary]:
	var out: Array[Dictionary] = []; var raw: Variant = sector_data.get("underpasses", [])
	if not (raw is Array) or (raw as Array).is_empty() or rg == null: return out
	var sec_s0: float = float(sector_data.get("s_start_m", 0.0))
	for uv: Variant in (raw as Array):
		if not (uv is Dictionary): continue
		var ud: Dictionary = uv as Dictionary; var eid: String = str(ud.get("edge_id", "")).strip_edges()
		var ed: Dictionary = rg.get_edge_meta(eid) if not eid.is_empty() else {}; var has_edge: bool = not ed.is_empty()
		var elen: float = float(ed.get("length_m", 0.0)) if has_edge else rg.get_route_total_length()
		if elen <= 2.0: continue
		var s0: float = float(ud.get("s_start_m", ud.get("s_start", 0.0))); var s1: float = float(ud.get("s_end_m", ud.get("s_end", 0.0)))
		var rs0: float = float(ud.get("roof_s_start_m", ud.get("roof_s_start", -1.0))); var rs1: float = float(ud.get("roof_s_end_m", ud.get("roof_s_end", -1.0)))
		if has_edge:
			var eg0: float = float(ed.get("s_global_start", sec_s0))
			if s1 > elen + 1.0 and eg0 > 0.0 and s0 >= eg0 - 1.0:
				s0 -= eg0; s1 -= eg0
				if rs1 > rs0: rs0 -= eg0; rs1 -= eg0
		s0 = clampf(s0, 0.0, elen); s1 = clampf(s1, 0.0, elen)
		if s1 <= s0 + 2.0: continue
		var has_roof: bool = (rs1 > rs0 + 1.0)
		if has_roof: rs0 = clampf(rs0, s0, s1); rs1 = clampf(rs1, s0, s1); has_roof = (rs1 > rs0 + 1.0)
		var def_sy: float = maxf((_sample_frame(rg, eid, has_edge, s0)["pos"] as Vector3).y, (_sample_frame(rg, eid, has_edge, s1)["pos"] as Vector3).y)
		var def_w: float = float(ed.get("width_m", 16.0)) if has_edge else 16.0
		out.append({"id": str(ud.get("id", "underpass_%d" % out.size())), "edge_id": eid, "has_edge": has_edge, "s_start_m": s0, "s_end_m": s1, "has_roof": has_roof, "roof_s_start_m": rs0, "roof_s_end_m": rs1, "surface_y_m": float(ud.get("surface_y_m", def_sy)), "clearance_m": maxf(MIN_CLEARANCE_M, float(ud.get("clearance_m", 5.05))), "width_m": clampf(float(ud.get("width_m", def_w)), 6.0, 40.0), "wall_thickness_m": clampf(float(ud.get("wall_thickness_m", 0.75)), 0.30, 2.50), "parapet_h_m": clampf(float(ud.get("parapet_h_m", 1.05)), 0.40, 2.20), "roof_thickness_m": clampf(float(ud.get("roof_thickness_m", 0.85)), 0.35, 2.50), "ceiling_lights": bool(ud.get("ceiling_lights", true))})
	return out

# Shared DEM trough carve & SectorBuilder edge-span queries (Single Source of Truth)
static func build_trough_records(sector_data: Dictionary, rg: _RoadGraph) -> Array[Dictionary]:
	var out: Array[Dictionary] = []
	for sp: Dictionary in parse_underpass_specs(sector_data, rg):
		var eid: String = str(sp["edge_id"]); var has_e: bool = bool(sp["has_edge"])
		var s0: float = float(sp["s_start_m"]); var s1: float = float(sp["s_end_m"])
		var hw: float = float(sp["width_m"]) * 0.5; var ohw: float = hw + float(sp["wall_thickness_m"])
		var n_sub: int = maxi(2, int(ceil((s1 - s0) / 5.0)))
		var pts: PackedVector3Array = PackedVector3Array(); pts.resize(n_sub + 1)
		var rmin: Vector2 = Vector2(INF, INF); var rmax: Vector2 = Vector2(-INF, -INF)
		for k: int in range(n_sub + 1):
			var p: Vector3 = _sample_frame(rg, eid, has_e, lerpf(s0, s1, float(k) / float(n_sub)))["pos"] as Vector3
			pts[k] = p; rmin = Vector2(minf(rmin.x, p.x), minf(rmin.y, p.z)); rmax = Vector2(maxf(rmax.x, p.x), maxf(rmax.y, p.z))
		out.append({"eid": eid, "s0": s0, "s1": s1, "rs0": float(sp["roof_s_start_m"]), "rs1": float(sp["roof_s_end_m"]), "hw": hw, "ohw": ohw, "sy": float(sp["surface_y_m"]), "pts": pts, "rect": Rect2(rmin, rmax - rmin).grow(ohw + 14.0)})
	return out

static func build_edge_spans(sector_data: Dictionary, rg: _RoadGraph) -> Dictionary:
	var spans: Dictionary = {}
	for sp: Dictionary in parse_underpass_specs(sector_data, rg):
		var eid: String = str(sp["edge_id"])
		if eid.is_empty(): continue
		if not spans.has(eid): spans[eid] = []
		(spans[eid] as Array).append(Vector2(float(sp["s_start_m"]), float(sp["s_end_m"])))
	return spans

static func is_sunken_sample(troughs: Array[Dictionary], eid: String, s_loc: float, py: float) -> bool:
	for up: Dictionary in troughs:
		if (str(up["eid"]) == eid or str(up["eid"]).is_empty()) and s_loc >= float(up["s0"]) - 0.5 and s_loc <= float(up["s1"]) + 0.5 and py < float(up["sy"]) - 0.35: return true
	return false

static func is_sunken_near(troughs: Array[Dictionary], pt2: Vector2, near: Dictionary) -> bool:
	if troughs.is_empty(): return false
	var neid: String = str(near.get("edge_id", "")); var ry: float = float(near.get("road_y", 0.0))
	for up: Dictionary in troughs:
		if (str(up["eid"]) == neid or str(up["eid"]).is_empty()) and (up["rect"] as Rect2).has_point(pt2) and ry < float(up["sy"]) - 0.35: return true
	return false

static func query_trough_pt(troughs: Array[Dictionary], pt2: Vector2) -> Array:
	var best_d2: float = INF; var hit: bool = false; var b_hw: float = 0.0; var b_ohw: float = 0.0; var b_sy: float = 0.0; var b_c: Vector2 = Vector2.ZERO
	for up: Dictionary in troughs:
		if not (up["rect"] as Rect2).has_point(pt2): continue
		var pts: PackedVector3Array = up["pts"] as PackedVector3Array; var n: int = pts.size()
		var loc_d2: float = INF; var bk: int = -1; var bu: float = 0.0; var bcx: float = 0.0; var bcz: float = 0.0
		for k: int in range(n - 1):
			var p0: Vector3 = pts[k]; var p1: Vector3 = pts[k + 1]
			var abx: float = p1.x - p0.x; var abz: float = p1.z - p0.z; var ab2: float = abx * abx + abz * abz
			var ur: float = ((pt2.x - p0.x) * abx + (pt2.y - p0.z) * abz) / ab2 if ab2 > 1e-6 else 0.0
			var t: float = clampf(ur, 0.0, 1.0); var cx: float = p0.x + abx * t; var cz: float = p0.z + abz * t
			var d2: float = (pt2.x - cx) * (pt2.x - cx) + (pt2.y - cz) * (pt2.y - cz)
			if d2 < loc_d2: loc_d2 = d2; bk = k; bu = ur; bcx = cx; bcz = cz
		if bk < 0 or (bk == 0 and bu < 0.0) or (bk == n - 2 and bu > 1.0): continue
		if loc_d2 < best_d2: best_d2 = loc_d2; hit = true; b_hw = float(up["hw"]); b_ohw = float(up["ohw"]); b_sy = float(up["sy"]); b_c = Vector2(bcx, bcz)
	return [true, sqrt(best_d2), b_hw, b_ohw, b_sy, b_c] if hit else [false, INF, 0.0, 0.0, 0.0, Vector2.ZERO]

static func blend_surface_y(troughs: Array[Dictionary], pt2: Vector2, y: float, drop_m: float = 0.08, blend_m: float = 12.0) -> float:
	if troughs.is_empty(): return y
	var q: Array = query_trough_pt(troughs, pt2)
	if not bool(q[0]): return y
	var ld: float = float(q[1]); var hw: float = float(q[2]); var ohw: float = float(q[3]); var tgt: float = float(q[4]) - drop_m
	if ld <= ohw + 1.0: return tgt
	if ld <= hw + blend_m:
		var t: float = clampf((ld - (ohw + 1.0)) / maxf(hw + blend_m - (ohw + 1.0), 0.5), 0.0, 1.0)
		return lerpf(tgt, y, t * t * (3.0 - 2.0 * t))
	return y

static func quad_hits_rect(troughs: Array[Dictionary], p00: Vector3, p10: Vector3, p01: Vector3, p11: Vector3) -> bool:
	var x0: float = minf(minf(p00.x, p10.x), minf(p01.x, p11.x)); var x1: float = maxf(maxf(p00.x, p10.x), maxf(p01.x, p11.x))
	var z0: float = minf(minf(p00.z, p10.z), minf(p01.z, p11.z)); var z1: float = maxf(maxf(p00.z, p10.z), maxf(p01.z, p11.z))
	return rect_hits_trough(troughs, Rect2(x0, z0, maxf(0.1, x1 - x0), maxf(0.1, z1 - z0)), 0.0)

static func rect_hits_trough(troughs: Array, qr: Rect2, pad_m: float = 0.0) -> bool:
	for up_v: Variant in troughs:
		var r: Rect2 = (up_v as Dictionary)["rect"] as Rect2
		if qr.intersects(r.grow(pad_m) if pad_m > 0.0 else r, true): return true
	return false

static func pt_in_padded_trough(troughs: Array, pt2: Vector2, pad_m: float) -> bool:
	for up_v: Variant in troughs:
		var up: Dictionary = up_v as Dictionary
		if not ((up["rect"] as Rect2).grow(pad_m)).has_point(pt2): continue
		var lim: float = float(up["ohw"]) + pad_m; var lim_sq: float = lim * lim
		var pts: PackedVector3Array = up["pts"] as PackedVector3Array
		for k: int in range(pts.size() - 1):
			var p0: Vector3 = pts[k]; var p1: Vector3 = pts[k + 1]
			var abx: float = p1.x - p0.x; var abz: float = p1.z - p0.z; var ab2: float = abx * abx + abz * abz
			var t: float = clampf(((pt2.x - p0.x) * abx + (pt2.y - p0.z) * abz) / ab2, 0.0, 1.0) if ab2 > 1e-6 else 0.0
			var dx: float = pt2.x - (p0.x + abx * t); var dz: float = pt2.y - (p0.z + abz * t)
			if dx * dx + dz * dz <= lim_sq: return true
	return false

static func pt_in_open(q: Array) -> bool: return bool(q[0]) and float(q[1]) < float(q[2]) - CUT_INSET_M
static func pt_in_wall(q: Array) -> bool: return bool(q[0]) and float(q[1]) < float(q[3]) + 0.35

static func clamp_wall_pt(p: Vector3, q: Array) -> Vector3:
	if bool(q[0]):
		var ld: float = float(q[1]); var hw: float = float(q[2])
		if ld >= hw - 1.2 and ld < hw + 0.12:
			var c: Vector2 = q[5] as Vector2; var dv: Vector2 = Vector2(p.x - c.x, p.z - c.y)
			if dv.length_squared() > 1e-6:
				var np: Vector2 = c + dv.normalized() * (hw + 0.15)
				return Vector3(np.x, p.y, np.y)
	return p

func _build_single_underpass(sp: Dictionary, rg: _RoadGraph, st_conc: SurfaceTool, st_steel: SurfaceTool, st_led: SurfaceTool, col_props: PackedVector3Array, col_deck: PackedVector3Array, acc: Dictionary) -> void:
	var eid: String = str(sp["edge_id"]); var has_edge: bool = bool(sp["has_edge"])
	var s0: float = float(sp["s_start_m"]); var s1: float = float(sp["s_end_m"])
	var has_roof: bool = bool(sp["has_roof"]); var rs0: float = float(sp["roof_s_start_m"]); var rs1: float = float(sp["roof_s_end_m"])
	var sy: float = float(sp["surface_y_m"]); var clr: float = float(sp["clearance_m"])
	var hw: float = float(sp["width_m"]) * 0.5; var wt: float = float(sp["wall_thickness_m"])
	var ph: float = float(sp["parapet_h_m"]); var rt: float = float(sp["roof_thickness_m"])

	var s_vals: PackedFloat32Array = _build_station_s_values(s0, s1, has_roof, rs0, rs1)
	if s_vals.size() < 2: return
	var sts: Array[Dictionary] = []; sts.resize(s_vals.size())
	for i: int in range(s_vals.size()): sts[i] = _sample_frame(rg, eid, has_edge, s_vals[i])

	var last_seg: int = sts.size() - 2
	for i: int in range(sts.size() - 1):
		var sa: float = s_vals[i]; var sb: float = s_vals[i + 1]; var sm: float = 0.5 * (sa + sb)
		var is_cov: bool = has_roof and sm >= rs0 and sm <= rs1
		var a: Dictionary = sts[i]; var b: Dictionary = sts[i + 1]
		var pa: Vector3 = a["pos"] as Vector3; var pb: Vector3 = b["pos"] as Vector3
		var rha: Vector3 = _horiz_right(a["right"] as Vector3); var rhb: Vector3 = _horiz_right(b["right"] as Vector3)
		var r_avg: Vector3 = (rha + rhb).normalized(); var f_avg: Vector3 = _horiz_fwd(pb - pa, a["forward"] as Vector3)
		var soff_a: float = maxf(pa.y + clr, sy - rt); var soff_b: float = maxf(pb.y + clr, sy - rt)
		var deck_a: float = maxf(sy - 0.02, soff_a + 0.25); var deck_b: float = maxf(sy - 0.02, soff_b + 0.25)
		var op_top_a: float = maxf(pa.y + PLINTH_H_M + 0.35, sy + ph * clampf(minf(sa - s0, s1 - sa) / 3.5, 0.42, 1.0))
		var op_top_b: float = maxf(pb.y + PLINTH_H_M + 0.35, sy + ph * clampf(minf(sb - s0, s1 - sb) / 3.5, 0.42, 1.0))
		var pv: float = 0.80 if ((i >> 1) % 2 == 0) else 0.74; var c_wall: Color = Color(pv, pv - 0.01, pv - 0.03, 1.0)
		var post_b: bool = (i == last_seg or (has_roof and not is_cov and absf(sb - rs0) < 0.05))
		for side: float in [-1.0, 1.0]:
			_emit_wall_segment(st_conc, st_steel, col_props, pa, pb, rha, rhb, r_avg, f_avg, sa, sb, side, hw, wt, sy, soff_a, soff_b, deck_a, deck_b, op_top_a, op_top_b, is_cov, c_wall, i == 0, i == last_seg, post_b, acc)
		if is_cov:
			_emit_roof_segment(st_conc, col_props, col_deck, pa, pb, rha, rhb, r_avg, sa, sb, hw, wt, soff_a, soff_b, deck_a, deck_b, i, acc)

	if has_roof:
		var fa: Dictionary = _sample_frame(rg, eid, has_edge, rs0); var fb: Dictionary = _sample_frame(rg, eid, has_edge, rs1)
		_emit_portal_headwall(st_conc, st_steel, col_props, fa["pos"] as Vector3, _horiz_right(fa["right"] as Vector3), -_horiz_fwd(fa["forward"] as Vector3, Vector3.FORWARD), hw, wt, sy, ph, clr, rt, acc)
		_emit_portal_headwall(st_conc, st_steel, col_props, fb["pos"] as Vector3, _horiz_right(fb["right"] as Vector3), _horiz_fwd(fb["forward"] as Vector3, Vector3.FORWARD), hw, wt, sy, ph, clr, rt, acc)
		if bool(sp["ceiling_lights"]):
			_emit_ceiling_leds(st_steel, st_led, rg, eid, has_edge, rs0, rs1, hw, sy, clr, rt, acc)


func _emit_wall_segment(st_conc: SurfaceTool, st_steel: SurfaceTool, col_props: PackedVector3Array, pa: Vector3, pb: Vector3, rha: Vector3, rhb: Vector3, r_avg: Vector3, f_avg: Vector3, sa: float, sb: float, side: float, hw: float, wt: float, sy: float, soff_a: float, soff_b: float, deck_a: float, deck_b: float, op_top_a: float, op_top_b: float, is_cov: bool, c_wall: Color, cap_start: bool, cap_end: bool, post_at_b: bool, acc: Dictionary) -> void:
	var in_n: Vector3 = -r_avg * side; var out_n: Vector3 = r_avg * side; var u0: float = sa * UV_SCALE; var u1: float = sb * UV_SCALE
	var lat_ptoe: float = side * (hw - PLINTH_TOE_W_M); var lat_ptop: float = side * (hw - PLINTH_TOP_W_M)
	var lat_in: float = side * hw; var lat_out: float = side * (hw + wt)
	var bot_a: float = minf(pa.y - 0.50, sy - 1.50); var bot_b: float = minf(pb.y - 0.50, sy - 1.50)
	var pl_ya: float = pa.y + PLINTH_H_M; var pl_yb: float = pb.y + PLINTH_H_M
	var in_top_a: float = soff_a if is_cov else op_top_a; var in_top_b: float = soff_b if is_cov else op_top_b
	var out_top_a: float = deck_a if is_cov else op_top_a; var out_top_b: float = deck_b if is_cov else op_top_b

	# Inner 0.35 m safety curb / walkway plinth (keeps coach mirrors clear of wall)
	var ptoe_a: Vector3 = _wpt(pa, rha, lat_ptoe, pa.y - 0.12); var ptoe_b: Vector3 = _wpt(pb, rhb, lat_ptoe, pb.y - 0.12)
	var ptop_a: Vector3 = _wpt(pa, rha, lat_ptop, pl_ya); var ptop_b: Vector3 = _wpt(pb, rhb, lat_ptop, pl_yb)
	var wpl_a: Vector3 = _wpt(pa, rha, lat_in, pl_ya); var wpl_b: Vector3 = _wpt(pb, rhb, lat_in, pl_yb)
	_q_conc(st_conc, ptoe_a, ptoe_b, ptop_b, ptop_a, Vector2(u0, 0.12), Vector2(u1, 0.12), Vector2(u1, 0.0), Vector2(u0, 0.0), COL_PLINTH_B, COL_PLINTH_B, COL_PLINTH_T, COL_PLINTH_T, (in_n + Vector3.UP * 0.22).normalized(), acc)
	_q_conc(st_conc, ptop_a, ptop_b, wpl_b, wpl_a, Vector2(u0, 0.0), Vector2(u1, 0.0), Vector2(u1, 0.12), Vector2(u0, 0.12), COL_PLINTH_T, COL_PLINTH_T, COL_GRIME, COL_GRIME, Vector3.UP, acc)
	_Mesher.append_collision_quad(col_props, ptoe_a, ptoe_b, ptop_b, ptop_a, in_n); _Mesher.append_collision_quad(col_props, ptop_a, ptop_b, wpl_b, wpl_a, Vector3.UP)

	# Inner concrete wall with bottom grime AO + panel banding
	var mid_ya: float = minf(pl_ya + 1.15, lerpf(pl_ya, in_top_a, 0.50)); var mid_yb: float = minf(pl_yb + 1.15, lerpf(pl_yb, in_top_b, 0.50))
	var wm_a: Vector3 = _wpt(pa, rha, lat_in, mid_ya); var wm_b: Vector3 = _wpt(pb, rhb, lat_in, mid_yb)
	var wt_a: Vector3 = _wpt(pa, rha, lat_in, in_top_a); var wt_b: Vector3 = _wpt(pb, rhb, lat_in, in_top_b)
	var c_top: Color = Color(c_wall.r * 0.80, c_wall.g * 0.80, c_wall.b * 0.80, 1.0) if is_cov else Color(minf(1.0, c_wall.r + 0.04), minf(1.0, c_wall.g + 0.04), minf(1.0, c_wall.b + 0.03), 1.0)
	var vm_a: float = maxf(0.1, mid_ya - pl_ya) * UV_SCALE; var vm_b: float = maxf(0.1, mid_yb - pl_yb) * UV_SCALE
	var vt_a: float = maxf(0.2, in_top_a - pl_ya) * UV_SCALE; var vt_b: float = maxf(0.2, in_top_b - pl_yb) * UV_SCALE
	_q_conc(st_conc, wpl_a, wpl_b, wm_b, wm_a, Vector2(u0, 0.0), Vector2(u1, 0.0), Vector2(u1, vm_b), Vector2(u0, vm_a), COL_GRIME, COL_GRIME, c_wall, c_wall, in_n, acc)
	_q_conc(st_conc, wm_a, wm_b, wt_b, wt_a, Vector2(u0, vm_a), Vector2(u1, vm_b), Vector2(u1, vt_b), Vector2(u0, vt_a), c_wall, c_wall, c_top, c_top, in_n, acc)
	_Mesher.append_collision_quad(col_props, wpl_a, wpl_b, wt_b, wt_a, in_n)

	# Outer wall face & surface-road parapet safety collision
	var ob_a: Vector3 = _wpt(pa, rha, lat_out, bot_a); var ob_b: Vector3 = _wpt(pb, rhb, lat_out, bot_b)
	var ot_a: Vector3 = _wpt(pa, rha, lat_out, out_top_a); var ot_b: Vector3 = _wpt(pb, rhb, lat_out, out_top_b)
	var vo_a: float = maxf(0.3, out_top_a - bot_a) * UV_SCALE; var vo_b: float = maxf(0.3, out_top_b - bot_b) * UV_SCALE
	_q_conc(st_conc, ob_a, ob_b, ot_b, ot_a, Vector2(u0, vo_a), Vector2(u1, vo_b), Vector2(u1, 0.0), Vector2(u0, 0.0), COL_GRIME, COL_GRIME, c_wall, c_wall, out_n, acc)
	_Mesher.append_collision_quad(col_props, _wpt(pa, rha, lat_out, minf(pa.y - 0.50, sy - 0.50)), _wpt(pb, rhb, lat_out, minf(pb.y - 0.50, sy - 0.50)), _wpt(pb, rhb, lat_out, out_top_b + (RAIL_COL_EXTRA_H_M if not is_cov else 0.0)), _wpt(pa, rha, lat_out, out_top_a + (RAIL_COL_EXTRA_H_M if not is_cov else 0.0)), out_n)

	# Open-ramp beveled concrete coping cap + dark-grey tubular steel handrail
	if not is_cov:
		var lat_ci: float = side * (hw - COPE_OVERHANG_M); var lat_co: float = side * (hw + wt + COPE_OVERHANG_M)
		var ci0_a: Vector3 = _wpt(pa, rha, lat_ci, op_top_a); var ci0_b: Vector3 = _wpt(pb, rhb, lat_ci, op_top_b)
		var ci1_a: Vector3 = _wpt(pa, rha, lat_in, op_top_a + COPE_H_M); var ci1_b: Vector3 = _wpt(pb, rhb, lat_in, op_top_b + COPE_H_M)
		var co1_a: Vector3 = _wpt(pa, rha, lat_out, op_top_a + COPE_H_M); var co1_b: Vector3 = _wpt(pb, rhb, lat_out, op_top_b + COPE_H_M)
		var co0_a: Vector3 = _wpt(pa, rha, lat_co, op_top_a); var co0_b: Vector3 = _wpt(pb, rhb, lat_co, op_top_b)
		_q_conc(st_conc, ci0_a, ci0_b, ci1_b, ci1_a, Vector2(u0, 0.0), Vector2(u1, 0.0), Vector2(u1, 0.08), Vector2(u0, 0.08), COL_COPE, COL_COPE, COL_COPE, COL_COPE, (in_n + Vector3.UP).normalized(), acc)
		_q_conc(st_conc, ci1_a, ci1_b, co1_b, co1_a, Vector2(u0, 0.0), Vector2(u1, 0.0), Vector2(u1, 0.25), Vector2(u0, 0.25), COL_COPE, COL_COPE, COL_COPE, COL_COPE, Vector3.UP, acc)
		_q_conc(st_conc, co1_a, co1_b, co0_b, co0_a, Vector2(u0, 0.0), Vector2(u1, 0.0), Vector2(u1, 0.08), Vector2(u0, 0.08), COL_COPE, COL_COPE, COL_COPE, COL_COPE, (out_n + Vector3.UP).normalized(), acc)
		_Mesher.append_collision_quad(col_props, ci1_a, ci1_b, co1_b, co1_a, Vector3.UP)
		var lat_r: float = side * (hw + wt * 0.5)
		_emit_steel_handrail_span(st_steel, _wpt(pa, rha, lat_r, op_top_a + COPE_H_M), _wpt(pb, rhb, lat_r, op_top_b + COPE_H_M), rha, rhb, r_avg, f_avg, true, post_at_b, acc)

	if cap_start:
		var ec_in: Vector3 = _wpt(pa, rha, lat_in, bot_a)
		_q_conc(st_conc, ec_in, ob_a, ot_a, wt_a, Vector2.ZERO, Vector2(wt * UV_SCALE, 0.0), Vector2(wt * UV_SCALE, vo_a), Vector2(0.0, vo_a), COL_GRIME, COL_GRIME, c_wall, c_wall, -f_avg, acc)
		_q_conc(st_conc, ptoe_a, _wpt(pa, rha, lat_in, pa.y - 0.12), wpl_a, ptop_a, Vector2.ZERO, Vector2(0.12, 0.0), Vector2(0.12, 0.12), Vector2(0.0, 0.12), COL_PLINTH_B, COL_PLINTH_B, COL_PLINTH_T, COL_PLINTH_T, -f_avg, acc)
		_Mesher.append_collision_quad(col_props, ec_in, ob_a, ot_a, wt_a, -f_avg)
	if cap_end:
		var ec_in_b: Vector3 = _wpt(pb, rhb, lat_in, bot_b)
		_q_conc(st_conc, ec_in_b, wt_b, ot_b, ob_b, Vector2.ZERO, Vector2(0.0, vo_b), Vector2(wt * UV_SCALE, vo_b), Vector2(wt * UV_SCALE, 0.0), COL_GRIME, c_wall, c_wall, COL_GRIME, f_avg, acc)
		_q_conc(st_conc, ptoe_b, ptop_b, wpl_b, _wpt(pb, rhb, lat_in, pb.y - 0.12), Vector2.ZERO, Vector2(0.0, 0.12), Vector2(0.12, 0.12), Vector2(0.12, 0.0), COL_PLINTH_B, COL_PLINTH_T, COL_PLINTH_T, COL_PLINTH_B, f_avg, acc)
		_Mesher.append_collision_quad(col_props, ec_in_b, wt_b, ot_b, ob_b, f_avg)


func _emit_roof_segment(st_conc: SurfaceTool, col_props: PackedVector3Array, col_deck: PackedVector3Array, pa: Vector3, pb: Vector3, rha: Vector3, rhb: Vector3, r_avg: Vector3, sa: float, sb: float, hw: float, wt: float, soff_a: float, soff_b: float, deck_a: float, deck_b: float, seg_i: int, acc: Dictionary) -> void:
	var u0: float = sa * UV_SCALE; var u1: float = sb * UV_SCALE; var ohw: float = hw + wt; var shw: float = maxf(1.0, hw - HAUNCH_M)
	var sv: float = 0.56 if ((seg_i >> 1) % 2 == 0) else 0.52; var c_sof: Color = Color(sv, sv, sv - 0.02, 1.0)
	_q_conc(st_conc, _wpt(pa, rha, -shw, soff_a), _wpt(pa, rha, shw, soff_a), _wpt(pb, rhb, shw, soff_b), _wpt(pb, rhb, -shw, soff_b), Vector2(u0, 0.0), Vector2(u0, shw * 0.44), Vector2(u1, shw * 0.44), Vector2(u1, 0.0), c_sof, c_sof, c_sof, c_sof, Vector3.DOWN, acc)
	_Mesher.append_collision_quad(col_props, _wpt(pa, rha, -hw, soff_a), _wpt(pa, rha, hw, soff_a), _wpt(pb, rhb, hw, soff_b), _wpt(pb, rhb, -hw, soff_b), Vector3.DOWN)
	for side: float in [-1.0, 1.0]:
		var h0_a: Vector3 = _wpt(pa, rha, side * hw, soff_a - HAUNCH_M); var h0_b: Vector3 = _wpt(pb, rhb, side * hw, soff_b - HAUNCH_M)
		var h1_a: Vector3 = _wpt(pa, rha, side * shw, soff_a); var h1_b: Vector3 = _wpt(pb, rhb, side * shw, soff_b)
		var hn: Vector3 = (-r_avg * side - Vector3.UP).normalized()
		_q_conc(st_conc, h0_a, h0_b, h1_b, h1_a, Vector2(u0, 0.0), Vector2(u1, 0.0), Vector2(u1, 0.12), Vector2(u0, 0.12), COL_HAUNCH, COL_HAUNCH, c_sof, c_sof, hn, acc)
		_Mesher.append_collision_quad(col_props, h0_a, h0_b, h1_b, h1_a, hn)
	var dl_a: Vector3 = _wpt(pa, rha, -ohw, deck_a); var dr_a: Vector3 = _wpt(pa, rha, ohw, deck_a)
	var dl_b: Vector3 = _wpt(pb, rhb, -ohw, deck_b); var dr_b: Vector3 = _wpt(pb, rhb, ohw, deck_b)
	_q_conc(st_conc, dl_a, dl_b, dr_b, dr_a, Vector2(u0, 0.0), Vector2(u1, 0.0), Vector2(u1, ohw * 0.44), Vector2(u0, ohw * 0.44), COL_DECK, COL_DECK, COL_DECK, COL_DECK, Vector3.UP, acc)
	_Mesher.append_collision_quad(col_deck, dl_a, dl_b, dr_b, dr_a, Vector3.UP)


func _emit_portal_headwall(st_conc: SurfaceTool, st_steel: SurfaceTool, col_props: PackedVector3Array, p: Vector3, rh: Vector3, n_out: Vector3, hw: float, wt: float, sy: float, ph: float, clr: float, rt: float, acc: Dictionary) -> void:
	var ohw: float = hw + wt; var soff_y: float = maxf(p.y + clr, sy - rt); var deck_y: float = maxf(sy - 0.02, soff_y + 0.25)
	var para_top: float = maxf(deck_y + 0.35, sy + ph + COPE_H_M); var pf: Vector3 = p + n_out * 0.02; var pb: Vector3 = p - n_out * PORTAL_PARAPET_D_M
	var uw: float = ohw * 2.0 * UV_SCALE; var vh: float = maxf(0.2, para_top - soff_y) * UV_SCALE
	var fl_b: Vector3 = _wpt(pf, rh, -ohw, soff_y); var fr_b: Vector3 = _wpt(pf, rh, ohw, soff_y)
	var fl_t: Vector3 = _wpt(pf, rh, -ohw, para_top); var fr_t: Vector3 = _wpt(pf, rh, ohw, para_top)
	var bl_d: Vector3 = _wpt(pb, rh, -ohw, deck_y); var br_d: Vector3 = _wpt(pb, rh, ohw, deck_y)
	var bl_t: Vector3 = _wpt(pb, rh, -ohw, para_top); var br_t: Vector3 = _wpt(pb, rh, ohw, para_top)
	_q_conc(st_conc, fl_b, fr_b, fr_t, fl_t, Vector2(0.0, vh), Vector2(uw, vh), Vector2(uw, 0.0), Vector2(0.0, 0.0), COL_FASCIA, COL_FASCIA, COL_COPE, COL_COPE, n_out, acc)
	_q_conc(st_conc, bl_d, bl_t, br_t, br_d, Vector2(0.0, 0.35), Vector2(0.0, 0.0), Vector2(uw, 0.0), Vector2(uw, 0.35), COL_GRIME, COL_COPE, COL_COPE, COL_GRIME, -n_out, acc)
	_q_conc(st_conc, fl_t, fr_t, br_t, bl_t, Vector2(0.0, 0.0), Vector2(uw, 0.0), Vector2(uw, 0.14), Vector2(0.0, 0.14), COL_COPE, COL_COPE, COL_COPE, COL_COPE, Vector3.UP, acc)
	for side: float in [-1.0, 1.0]:
		_q_conc(st_conc, _wpt(pf, rh, side * ohw, deck_y), _wpt(pb, rh, side * ohw, deck_y), _wpt(pb, rh, side * ohw, para_top), _wpt(pf, rh, side * ohw, para_top), Vector2.ZERO, Vector2(0.14, 0.0), Vector2(0.14, 0.35), Vector2(0.0, 0.35), COL_FASCIA, COL_FASCIA, COL_COPE, COL_COPE, rh * side, acc)
	_Mesher.append_collision_quad(col_props, fl_b, fr_b, _wpt(pf, rh, ohw, para_top + RAIL_COL_EXTRA_H_M), _wpt(pf, rh, -ohw, para_top + RAIL_COL_EXTRA_H_M), n_out)
	_Mesher.append_collision_quad(col_props, bl_d, _wpt(pb, rh, -ohw, para_top + RAIL_COL_EXTRA_H_M), _wpt(pb, rh, ohw, para_top + RAIL_COL_EXTRA_H_M), br_d, -n_out)
	_Mesher.append_collision_quad(col_props, fl_t, fr_t, br_t, bl_t, Vector3.UP)

	# Diagonal yellow-black hazard chevron band (vertex-colored on mat_median, +0 VRAM)
	var cp: Vector3 = p + n_out * 0.055; var y_lo: float = soff_y + 0.03; var y_hi: float = minf(soff_y + 0.03 + CHEVRON_H_M, deck_y - 0.04)
	if y_hi > y_lo + 0.08:
		var band_h: float = y_hi - y_lo; var bh_uv: float = band_h * UV_SCALE; var n_half: int = maxi(2, int(ceil((hw + band_h) / CHEVRON_STEP_M)))
		for side: float in [-1.0, 1.0]:
			for k: int in range(n_half):
				var bx0: float = float(k) * CHEVRON_STEP_M; var bx1: float = float(k + 1) * CHEVRON_STEP_M
				var x_lo0: float = clampf(bx0, 0.0, hw); var x_lo1: float = clampf(bx1, 0.0, hw)
				var x_hi0: float = clampf(bx0 - band_h * 0.65, 0.0, hw); var x_hi1: float = clampf(bx1 - band_h * 0.65, 0.0, hw)
				var lo_ok: bool = (x_lo1 - x_lo0 >= 0.02); var hi_ok: bool = (x_hi1 - x_hi0 >= 0.02)
				if not lo_ok and not hi_ok: continue
				var col: Color = COL_CHEV_Y if ((k % 2) == 0) else COL_CHEV_K
				var v0: Vector3 = _wpt(cp, rh, side * x_lo0, y_lo); var v1: Vector3 = _wpt(cp, rh, side * x_lo1, y_lo)
				var v2: Vector3 = _wpt(cp, rh, side * x_hi1, y_hi); var v3: Vector3 = _wpt(cp, rh, side * x_hi0, y_hi)
				if lo_ok and hi_ok: _q_conc(st_conc, v0, v1, v2, v3, Vector2(x_lo0 * UV_SCALE, bh_uv), Vector2(x_lo1 * UV_SCALE, bh_uv), Vector2(x_hi1 * UV_SCALE, 0.0), Vector2(x_hi0 * UV_SCALE, 0.0), col, col, col, col, n_out, acc)
				elif hi_ok: _Mesher.add_tri_oriented(st_conc, v0, v2, v3, col, col, col, n_out); acc["conc_tris"] = int(acc["conc_tris"]) + 1
				else: _Mesher.add_tri_oriented(st_conc, v0, v1, v2, col, col, col, n_out); acc["conc_tris"] = int(acc["conc_tris"]) + 1

	var pm: Vector3 = p - n_out * (PORTAL_PARAPET_D_M * 0.5); var n_posts: int = maxi(3, int(round((ohw * 2.0) / 3.5)))
	for pi: int in range(n_posts):
		var ra_p: Vector3 = _wpt(pm, rh, lerpf(-ohw + 0.15, ohw - 0.15, float(pi) / float(n_posts)), para_top)
		var rb_p: Vector3 = _wpt(pm, rh, lerpf(-ohw + 0.15, ohw - 0.15, float(pi + 1) / float(n_posts)), para_top)
		_emit_steel_handrail_span(st_steel, ra_p, rb_p, n_out, n_out, n_out, rh, true, pi == n_posts - 1, acc)


func _emit_steel_handrail_span(st_steel: SurfaceTool, a: Vector3, b: Vector3, rha: Vector3, rhb: Vector3, r_avg: Vector3, f_avg: Vector3, post_a: bool, post_b: bool, acc: Dictionary) -> void:
	var z0: Vector2 = Vector2.ZERO
	for bar: Vector2 in [Vector2(0.28, 0.026), Vector2(0.50, 0.034)]:
		var ya0: float = bar.x - bar.y; var ya1: float = bar.x + bar.y; var hr: float = bar.y
		var la0: Vector3 = a - rha * hr; var lb0: Vector3 = b - rhb * hr; var ra0: Vector3 = a + rha * hr; var rb0: Vector3 = b + rhb * hr
		_q_steel(st_steel, la0 + Vector3(0, ya1, 0), lb0 + Vector3(0, ya1, 0), rb0 + Vector3(0, ya1, 0), ra0 + Vector3(0, ya1, 0), z0, Vector3.UP, acc)
		_q_steel(st_steel, la0 + Vector3(0, ya0, 0), ra0 + Vector3(0, ya0, 0), rb0 + Vector3(0, ya0, 0), lb0 + Vector3(0, ya0, 0), z0, Vector3.DOWN, acc)
		_q_steel(st_steel, la0 + Vector3(0, ya0, 0), lb0 + Vector3(0, ya0, 0), lb0 + Vector3(0, ya1, 0), la0 + Vector3(0, ya1, 0), z0, -r_avg, acc)
		_q_steel(st_steel, ra0 + Vector3(0, ya0, 0), ra0 + Vector3(0, ya1, 0), rb0 + Vector3(0, ya1, 0), rb0 + Vector3(0, ya0, 0), z0, r_avg, acc)
	if post_a: _Guardrails._emit_box_to_st(st_steel, a + Vector3(0.0, 0.27, 0.0), rha, Vector3.UP, f_avg, Vector3(0.055, 0.54, 0.055), COL_STEEL); acc["steel_tris"] = int(acc["steel_tris"]) + 12
	if post_b: _Guardrails._emit_box_to_st(st_steel, b + Vector3(0.0, 0.27, 0.0), rhb, Vector3.UP, f_avg, Vector3(0.055, 0.54, 0.055), COL_STEEL); acc["steel_tris"] = int(acc["steel_tris"]) + 12


func _emit_ceiling_leds(st_steel: SurfaceTool, st_led: SurfaceTool, rg: _RoadGraph, eid: String, has_edge: bool, rs0: float, rs1: float, hw: float, sy: float, clr: float, rt: float, acc: Dictionary) -> void:
	var s_cur: float = rs0 + 4.0; var lat_off: float = hw * 0.5
	while s_cur <= rs1 - 3.0:
		var smp: Dictionary = _sample_frame(rg, eid, has_edge, s_cur); var p: Vector3 = smp["pos"] as Vector3
		var rh: Vector3 = _horiz_right(smp["right"] as Vector3); var fh: Vector3 = _horiz_fwd(smp["forward"] as Vector3, Vector3.FORWARD)
		var soff_y: float = maxf(p.y + clr, sy - rt)
		for side: float in [-1.0, 1.0]:
			var lc: Vector3 = _wpt(p, rh, side * lat_off, soff_y)
			_Guardrails._emit_box_to_st(st_steel, lc - Vector3(0.0, 0.022, 0.0), rh, Vector3.UP, fh, Vector3(0.34, 0.044, 1.80), COL_HOUSING)
			_Guardrails._emit_box_to_st(st_led, lc - Vector3(0.0, 0.055, 0.0), rh, Vector3.UP, fh, Vector3(0.26, 0.032, 1.66), COL_LED)
			_expand_pt(acc, lc); acc["steel_tris"] = int(acc["steel_tris"]) + 12; acc["led_tris"] = int(acc["led_tris"]) + 12
		s_cur += LED_STEP_M


static func _make_led_material() -> StandardMaterial3D:
	var m: StandardMaterial3D = StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED; m.vertex_color_use_as_albedo = true; m.albedo_color = Color(1.18, 1.12, 0.96, 1.0); return m


static func _build_station_s_values(s0: float, s1: float, has_roof: bool, rs0: float, rs1: float) -> PackedFloat32Array:
	var spans: Array = [Vector2(s0, rs0), Vector2(rs0, rs1), Vector2(rs1, s1)] if has_roof else [Vector2(s0, s1)]
	var out: PackedFloat32Array = PackedFloat32Array()
	for sp_v: Variant in spans:
		var sp: Vector2 = sp_v as Vector2
		if sp.y <= sp.x + 0.05: continue
		var n_sub: int = maxi(1, int(ceil((sp.y - sp.x) / SAMPLE_STEP_M)))
		for k: int in range(n_sub + 1):
			var sv: float = lerpf(sp.x, sp.y, float(k) / float(n_sub))
			if out.is_empty() or absf(sv - out[out.size() - 1]) > 0.02: out.append(sv)
	return out


static func _sample_frame(rg: _RoadGraph, eid: String, has_edge: bool, s_m: float) -> Dictionary: return rg.sample_edge_frame(eid, s_m) if has_edge else rg.get_spline_sample_at_s(s_m)
static func _horiz_right(r: Vector3) -> Vector3: var h: Vector3 = Vector3(r.x, 0.0, r.z); return h.normalized() if h.length_squared() > 1e-6 else Vector3.RIGHT
static func _horiz_fwd(v: Vector3, fb: Vector3) -> Vector3:
	var h: Vector3 = Vector3(v.x, 0.0, v.z)
	if h.length_squared() > 1e-6: return h.normalized()
	var fh: Vector3 = Vector3(fb.x, 0.0, fb.z); return fh.normalized() if fh.length_squared() > 1e-6 else Vector3.FORWARD
static func _wpt(p: Vector3, rh: Vector3, lat: float, y_val: float) -> Vector3: return Vector3(p.x + rh.x * lat, y_val, p.z + rh.z * lat)
static func _q_conc(st: SurfaceTool, a: Vector3, b: Vector3, c: Vector3, d: Vector3, ua: Vector2, ub: Vector2, uc: Vector2, ud: Vector2, ca: Color, cb: Color, cc: Color, cd: Color, n: Vector3, acc: Dictionary) -> void:
	_Mesher.add_quad_oriented(st, a, b, c, d, ua, ub, uc, ud, ca, cb, cc, cd, n); _expand_pt(acc, a); _expand_pt(acc, b); _expand_pt(acc, c); _expand_pt(acc, d); acc["conc_tris"] = int(acc["conc_tris"]) + 2
static func _q_steel(st: SurfaceTool, a: Vector3, b: Vector3, c: Vector3, d: Vector3, z0: Vector2, n: Vector3, acc: Dictionary) -> void:
	_Mesher.add_quad_oriented(st, a, b, c, d, z0, z0, z0, z0, COL_STEEL, COL_STEEL, COL_STEEL, COL_STEEL, n); acc["steel_tris"] = int(acc["steel_tris"]) + 2
static func _expand_pt(acc: Dictionary, p: Vector3) -> void:
	acc["aabb"] = AABB(p, Vector3.ZERO) if not bool(acc["has_aabb"]) else (acc["aabb"] as AABB).expand(p); acc["has_aabb"] = true
