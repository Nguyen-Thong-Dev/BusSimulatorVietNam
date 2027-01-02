extends RefCounted

# Asymmetric Mountain Pass Cross-Section & QCVN Rumble-Strip Mesher (v0.2.24 -- ADR-0008).
# Reusable across Deo Chuoi (seg_04), Deo Bao Loc (seg_05), and Deo Prenn (seg_08).
# - Taluy Am (downhill chasm): W-beam guardrail + posts + delineators + 1.15 m barrier
#   collision + battered -5.0 m concrete/stone retaining wall skirt in md_c (+0 DC).
# - Taluy Duong (uphill cliff cut): concrete V-drain gutter (0.20 m lip -> 0.55 m channel
#   -0.22 m deep -> 0.25 m rise to +0.08 m, mountable LAYER_ROAD_TERRAIN) + 0.95 m
#   battered concrete toe wall (solid LAYER_STATIC_PROPS, NO guardrail blocking rock wall).
# - Rumble strips: QCVN golden-yellow speed-reduction bars in RoadMarkings_QCVN (+0 DC).

const _Mesher := preload("res://world/road/RoadSurfaceMesher.gd")
const _Guardrails := preload("res://world/road/RoadGuardrailsSigns.gd")
const _JunctionMesher := preload("res://world/map/RoadJunctionMesher.gd")

const SUBCHUNK_SPAN_M: float = 180.0; const GUARDRAIL_OFFSET_M: float = 0.45; const GUARDRAIL_COL_H_M: float = 1.15
const RETAIN_DROP_M: float = 5.00; const RETAIN_BATTER_M: float = 0.85; const RETAIN_TOP_Y_M: float = 0.04; const RETAIN_BENCH_OUT_M: float = 0.65
const DRAIN_LIP_W_M: float = 0.20; const DRAIN_CHAN_IN_W_M: float = 0.36; const DRAIN_CHAN_OUT_W_M: float = 0.75; const DRAIN_OUTER_RIM_W_M: float = 1.00
const DRAIN_DEPTH_M: float = -0.22; const DRAIN_RIM_Y_M: float = 0.08; const TOE_WALL_H_M: float = 0.95; const TOE_WALL_BATTER_M: float = 0.22
const TOE_BENCH_OUT_M: float = 2.05; const RUMBLE_LIFT_M: float = 0.024; const UV_CONC_SCALE: float = 0.25
const CONCRETE_APRON_LIFT_M: float = 0.012; const CONCRETE_APRON_INSET_M: float = 0.12; const UV_APRON_SCALE: float = 0.14

const COL_STEEL_FACE: Color = Color(0.84, 0.86, 0.88, 1.0); const COL_STEEL_BACK: Color = Color(0.62, 0.64, 0.66, 1.0)
const COL_DELIN_R: Color = Color(0.96, 0.18, 0.14, 1.0); const COL_DELIN_W: Color = Color(0.98, 0.98, 0.96, 1.0)
const COL_COPE_TOP: Color = Color(0.76, 0.75, 0.72, 1.0); const COL_RETAIN_HI: Color = Color(0.68, 0.66, 0.62, 1.0); const COL_RETAIN_LO: Color = Color(0.42, 0.43, 0.38, 1.0)
const COL_GUTTER_LIP: Color = Color(0.75, 0.74, 0.70, 1.0); const COL_GUTTER_MOSS: Color = Color(0.41, 0.45, 0.36, 1.0)
const COL_TOE_HI: Color = Color(0.70, 0.69, 0.65, 1.0); const COL_TOE_LO: Color = Color(0.50, 0.51, 0.46, 1.0); const COL_RUMBLE_Y: Color = Color(0.98, 0.80, 0.14, 1.0)
const COL_APRON_MID: Color = Color(0.72, 0.71, 0.68, 1.0); const COL_APRON_EDGE: Color = Color(0.58, 0.58, 0.55, 1.0)


static func has_pass_config(sector_data: Dictionary, ed: Dictionary, raw_ed: Dictionary = {}) -> bool:
	if ed.has("pass_sides") or raw_ed.has("pass_sides"): return true
	var eid: String = str(ed.get("id", "")).strip_edges()
	for list_k: String in ["mountain_pass_spans", "concrete_hairpin_spans"]:
		var raw_spans: Variant = sector_data.get(list_k, [])
		if not (raw_spans is Array) or (raw_spans as Array).is_empty(): continue
		for sv: Variant in (raw_spans as Array):
			if sv is Dictionary:
				var seid: String = str((sv as Dictionary).get("edge_id", "")).strip_edges()
				if seid.is_empty() or seid == eid: return true
	return false


static func build_pass_road_edges(
	rl_c: Dictionary, dl_c: Dictionary, cb_c: Dictionary, md_c: Dictionary, mk_c: Dictionary,
	col_road: PackedVector3Array, col_bar: PackedVector3Array,
	rg: RefCounted, ed: Dictionary, sts: Array[Dictionary], sector_data: Dictionary,
	apron_zones: Array[Dictionary], cnt: Dictionary,
	plinths: RefCounted = null, is_suppressed_fn: Callable = Callable()
) -> void:
	var n: int = sts.size()
	if n < 2: return
	var _has_mk: bool = not mk_c.is_empty()
	var eid: String = str(ed.get("id", "")).strip_edges(); var is_ml: bool = bool(ed.get("is_mainline", false))
	var spans: Array[Dictionary] = _parse_pass_spans(sector_data, ed, sts)
	var edge_sides: Variant = _resolve_edge_pass_sides(sector_data, ed, eid)
	var flat_lots: Array[Dictionary] = _parse_flat_terrace_lots(sector_data)
	var seg_n: int = n - 1
	var mode_l: PackedByteArray = PackedByteArray(); mode_l.resize(seg_n)
	var mode_r: PackedByteArray = PackedByteArray(); mode_r.resize(seg_n)

	for i: int in range(seg_n):
		var a: Dictionary = sts[i]; var b: Dictionary = sts[i + 1]
		var pa: Vector3 = a["pos"] as Vector3; var pb: Vector3 = b["pos"] as Vector3
		var ra: Vector3 = a["right"] as Vector3; var rb: Vector3 = b["right"] as Vector3
		var r_avg: Vector3 = (ra + rb).normalized(); var wa: float = float(a["width_m"]); var wb: float = float(b["width_m"])
		var uphill: int = _resolve_uphill_side(spans, edge_sides, 0.5 * (float(a["s_local"]) + float(b["s_local"])))
		for si: int in range(2):
			var side: float = -1.0 if si == 0 else 1.0
			var want: int = 2 if (uphill != 0 and int(side) == uphill) else 1
			var e0: Vector3 = pa + ra * (side * (wa * 0.5 + GUARDRAIL_OFFSET_M))
			var e1: Vector3 = pb + rb * (side * (wb * 0.5 + GUARDRAIL_OFFSET_M))
			var out_d: Vector3 = r_avg * side
			var sup: bool = bool(is_suppressed_fn.call(e0, e1, out_d)) if is_suppressed_fn.is_valid() else _is_default_suppressed(rg, eid, is_ml, e0, e1, out_d, apron_zones)
			if not sup and _is_seg_on_flat_lot(e0, e1, out_d, flat_lots): sup = true
			if si == 0: mode_l[i] = 0 if sup else want
			else: mode_r[i] = 0 if sup else want

	for i: int in range(seg_n):
		var a: Dictionary = sts[i]; var b: Dictionary = sts[i + 1]
		var cidx: String = _tile_key_xz(0.5 * ((a["pos"] as Vector3) + (b["pos"] as Vector3)))
		for si: int in range(2):
			var side: float = -1.0 if si == 0 else 1.0
			var modes: PackedByteArray = mode_l if si == 0 else mode_r
			var m: int = modes[i]
			if m == 0: continue
			var cap_s: bool = (i == 0 or modes[i - 1] != m); var cap_e: bool = (i == seg_n - 1 or modes[i + 1] != m)
			if m == 1:
				_emit_taluy_am_seg(_get_chunk_st(rl_c, cidx), _get_chunk_st(dl_c, cidx), _get_chunk_st(md_c, cidx), col_road, col_bar, a, b, side, i, cap_s, cap_e, cnt, plinths)
			elif m == 2:
				_emit_taluy_duong_seg(_get_chunk_st(cb_c, cidx), _get_chunk_st(md_c, cidx), col_road, col_bar, a, b, side, cap_s, cap_e, cnt)

	var apron_spans: Array[Dictionary] = _parse_concrete_apron_spans(sector_data, ed, sts)
	if not apron_spans.is_empty():
		_emit_concrete_aprons(md_c, sts, apron_spans, cnt)


static func emit_rumble_strips(mk_c: Dictionary, rg: RefCounted, sector_data: Dictionary, cnt: Dictionary) -> void:
	if rg == null: return
	var raw_rs: Variant = sector_data.get("rumble_strips", [])
	if not (raw_rs is Array) or (raw_rs as Array).is_empty(): return
	for rv: Variant in (raw_rs as Array):
		if not (rv is Dictionary): continue
		var d: Dictionary = rv as Dictionary; var eid: String = str(d.get("edge_id", "")).strip_edges()
		var s_m: float = float(d.get("edge_s_m", d.get("s_m", -1.0)))
		if s_m < 0.0: continue
		var use_edge: bool = not eid.is_empty() and rg.has_method("sample_edge_frame")
		if use_edge and rg.has_method("get_edge_meta"):
			var em: Dictionary = rg.call("get_edge_meta", eid) as Dictionary
			var elen: float = float(em.get("length_m", 0.0)); var eg0: float = float(em.get("s_global_start", float(sector_data.get("s_start_m", 0.0))))
			if elen > 0.1 and s_m > elen + 1.0 and eg0 > 0.0 and s_m >= eg0 - 1.0: s_m -= eg0
		var bars: int = clampi(int(d.get("bars", 5)), 1, 24); var spacing: float = clampf(float(d.get("spacing_m", 1.15)), 0.45, 5.0)
		var half_len: float = clampf(float(d.get("bar_len_m", 0.40)), 0.15, 1.5) * 0.5
		var side: int = clampi(int(d.get("side", 0)), -1, 1); var req_w: float = float(d.get("width_m", 0.0))
		for bi: int in range(bars):
			var sb: float = s_m + (float(bi) - 0.5 * float(bars - 1)) * spacing
			var s0: float = maxf(0.0, sb - half_len); var s1: float = sb + half_len
			if s1 <= s0 + 0.05: continue
			var smp0: Dictionary = rg.call("sample_edge_frame", eid, s0) as Dictionary if use_edge else rg.call("get_spline_sample_at_s", s0) as Dictionary
			var smp1: Dictionary = rg.call("sample_edge_frame", eid, s1) as Dictionary if use_edge else rg.call("get_spline_sample_at_s", s1) as Dictionary
			var pa: Vector3 = smp0["pos"] as Vector3; var pb: Vector3 = smp1["pos"] as Vector3
			var ra: Vector3 = smp0["right"] as Vector3; var rb: Vector3 = smp1["right"] as Vector3
			var ua: Vector3 = smp0["up"] as Vector3; var ub: Vector3 = smp1["up"] as Vector3
			var rw: float = minf(float(smp0.get("width_m", 11.0)), float(smp1.get("width_m", 11.0))); var hw: float = maxf(1.5, rw * 0.5)
			var l0: float = 0.0; var l1: float = 0.0
			if side == 0:
				var span: float = maxf(1.2, minf(req_w if req_w > 0.1 else (rw - 1.20), rw - 0.90))
				l0 = -0.5 * span; l1 = 0.5 * span
			else:
				var lane_max: float = maxf(1.0, hw - 0.48); var span: float = minf(req_w if req_w > 0.1 else (lane_max - 0.28), lane_max - 0.24)
				var lc: float = clampf(hw * 0.5, 0.24 + 0.5 * span, lane_max - 0.5 * span)
				l0 = float(side) * (lc - 0.5 * span); l1 = float(side) * (lc + 0.5 * span)
				if l0 > l1: var tmp: float = l0; l0 = l1; l1 = tmp
			var st: SurfaceTool = _get_chunk_st(mk_c, _tile_key_xz(0.5 * (pa + pb)))
			_Mesher.add_quad_oriented(st, pa + ra * l0 + ua * RUMBLE_LIFT_M, pb + rb * l0 + ub * RUMBLE_LIFT_M, pb + rb * l1 + ub * RUMBLE_LIFT_M, pa + ra * l1 + ua * RUMBLE_LIFT_M, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, COL_RUMBLE_Y, COL_RUMBLE_Y, COL_RUMBLE_Y, COL_RUMBLE_Y, (ua + ub).normalized())
			cnt["marks"] = int(cnt.get("marks", 0)) + 2


static func is_branch_opening_on_side(rg: RefCounted, eid: String, pa: Vector3, pb: Vector3, out_dir: Vector3, check_dy: bool = false) -> bool:
	if rg == null or not rg.has_method("query_nearest_drivable_surface"): return false
	var od: Vector3 = out_dir.normalized() if out_dir.length_squared() > 1e-6 else Vector3.ZERO
	for p: Vector3 in [pa, 0.5 * (pa + pb), pb]:
		var oth: Dictionary = rg.call("query_nearest_drivable_surface", Vector2(p.x, p.z), eid) as Dictionary
		if not bool(oth.get("found", false)) or absf(float(oth.get("road_y", p.y)) - p.y) >= (2.2 if check_dy else 1.8): continue
		var oeid: String = str(oth.get("edge_id", ""))
		if oeid.is_empty(): continue
		var ometa: Dictionary = rg.call("get_edge_meta", oeid) as Dictionary if rg.has_method("get_edge_meta") else {}
		if bool(ometa.get("is_mainline", false)): continue
		var hw: float = float(oth.get("half_w", 4.0)); var dist_m: float = float(oth.get("dist_m", INF))
		if dist_m > hw + 4.5: continue
		if od.length_squared() > 0.1 and oth.has("center_xz") and dist_m > hw + 1.2:
			var c2: Vector2 = oth["center_xz"] as Vector2
			if Vector2(p.x + od.x * 0.5, p.z + od.z * 0.5).distance_squared_to(c2) > Vector2(p.x - od.x * 0.5, p.z - od.z * 0.5).distance_squared_to(c2): continue
		return true
	return false


static func _emit_taluy_am_seg(
	st_rl: SurfaceTool, st_dl: SurfaceTool, st_md: SurfaceTool, col_road: PackedVector3Array, col_bar: PackedVector3Array,
	a: Dictionary, b: Dictionary, side: float, idx: int, cap_s: bool, cap_e: bool, cnt: Dictionary, plinths: RefCounted
) -> void:
	var pa: Vector3 = a["pos"] as Vector3; var pb: Vector3 = b["pos"] as Vector3; var ra: Vector3 = a["right"] as Vector3; var rb: Vector3 = b["right"] as Vector3
	var ua: Vector3 = a["up"] as Vector3; var ub: Vector3 = b["up"] as Vector3; var wa: float = float(a["width_m"]); var wb: float = float(b["width_m"])
	var sa: float = float(a["s_local"]); var sb: float = float(b["s_local"]); var r_avg: Vector3 = (ra + rb).normalized(); var u_avg: Vector3 = (ua + ub).normalized()
	var dp: Vector3 = pb - pa; var f_avg: Vector3 = dp.normalized() if dp.length_squared() > 1e-6 else Vector3.FORWARD

	# W-beam steel guardrail + posts + QCVN delineators + 1.15 m barrier containment
	var q0: Vector3 = pa + ra * (side * (wa * 0.5 + GUARDRAIL_OFFSET_M)); var q1: Vector3 = pb + rb * (side * (wb * 0.5 + GUARDRAIL_OFFSET_M))
	var out_n: Vector3 = r_avg * side
	if absf(wb - wa) > 0.02:
		var q_f: Vector3 = q1 - q0
		if q_f.length_squared() > 1e-6:
			var en: Vector3 = q_f.normalized().cross(u_avg) * side
			if en.length_squared() > 1e-6: out_n = en.normalized()
	var in_n: Vector3 = -out_n
	if plinths != null and plinths.has_method("add_guardrail_contact_strip"): plinths.call("add_guardrail_contact_strip", q0, q1, out_n * side, u_avg)
	var b0: Vector3 = q0 + ra * (side * 0.08); var b1: Vector3 = q1 + rb * (side * 0.08)
	_Mesher.add_quad_oriented(st_rl, q0 + ua * 0.42, q0 + ua * 0.78, q1 + ub * 0.78, q1 + ub * 0.42, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, COL_STEEL_FACE, COL_STEEL_FACE, COL_STEEL_FACE, COL_STEEL_FACE, in_n)
	_Mesher.add_quad_oriented(st_rl, b0 + ua * 0.42, b1 + ub * 0.42, b1 + ub * 0.78, b0 + ua * 0.78, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, COL_STEEL_BACK, COL_STEEL_BACK, COL_STEEL_BACK, COL_STEEL_BACK, out_n)
	_Mesher.add_quad_oriented(st_rl, q0 + ua * 0.78, b0 + ua * 0.78, b1 + ub * 0.78, q1 + ub * 0.78, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, COL_STEEL_FACE, COL_STEEL_BACK, COL_STEEL_BACK, COL_STEEL_FACE, u_avg)
	_Guardrails._emit_box_to_st(st_rl, q0 + ra * (side * 0.10) + ua * 0.38, ra, ua, a["forward"] as Vector3, Vector3(0.10, 0.92, 0.10), COL_STEEL_BACK)
	if (idx % 2) == 0:
		_Guardrails._emit_box_to_st(st_dl, q0 + ra * (side * 0.10) + ua * 0.90, ra, ua, a["forward"] as Vector3, Vector3(0.09, 0.15, 0.08), COL_DELIN_R if side > 0.0 else COL_DELIN_W)
		cnt["delin"] = int(cnt.get("delin", 0)) + 12
	_Mesher.append_collision_quad(col_bar, q0 - ua * 0.10, q0 + ua * GUARDRAIL_COL_H_M, q1 + ub * GUARDRAIL_COL_H_M, q1 - ub * 0.10, in_n)
	cnt["rail"] = int(cnt.get("rail", 0)) + 18

	# Battered -5.0 m concrete/stone downhill retaining wall skirt in md_c (+0 DC)
	var k0a: Vector3 = pa + ra * (side * (wa * 0.5 - 0.05)) - ua * 0.01; var k0b: Vector3 = pb + rb * (side * (wb * 0.5 - 0.05)) - ub * 0.01
	var k1a: Vector3 = pa + ra * (side * (wa * 0.5 + GUARDRAIL_OFFSET_M)) + ua * RETAIN_TOP_Y_M; var k1b: Vector3 = pb + rb * (side * (wb * 0.5 + GUARDRAIL_OFFSET_M)) + ub * RETAIN_TOP_Y_M
	var k2a: Vector3 = pa + ra * (side * (wa * 0.5 + RETAIN_BENCH_OUT_M)) + ua * RETAIN_TOP_Y_M; var k2b: Vector3 = pb + rb * (side * (wb * 0.5 + RETAIN_BENCH_OUT_M)) + ub * RETAIN_TOP_Y_M
	var k3a: Vector3 = pa + ra * (side * (wa * 0.5 + RETAIN_BENCH_OUT_M + RETAIN_BATTER_M)) - ua * RETAIN_DROP_M
	var k3b: Vector3 = pb + rb * (side * (wb * 0.5 + RETAIN_BENCH_OUT_M + RETAIN_BATTER_M)) - ub * RETAIN_DROP_M
	var ua0: float = sa * UV_CONC_SCALE; var ub0: float = sb * UV_CONC_SCALE
	_Mesher.add_quad_cw_with_collision(st_md, col_road, k0a, k0b, k1b, k1a, Vector2(ua0, 0.0), Vector2(ub0, 0.0), Vector2(ub0, 0.14), Vector2(ua0, 0.14), COL_COPE_TOP, COL_COPE_TOP, COL_COPE_TOP, COL_COPE_TOP, u_avg)
	_Mesher.add_quad_oriented(st_md, k1a, k1b, k2b, k2a, Vector2(ua0, 0.14), Vector2(ub0, 0.14), Vector2(ub0, 0.20), Vector2(ua0, 0.20), COL_COPE_TOP, COL_COPE_TOP, COL_RETAIN_HI, COL_RETAIN_HI, u_avg)
	_Mesher.add_quad_oriented(st_md, k2a, k2b, k3b, k3a, Vector2(ua0, 0.0), Vector2(ub0, 0.0), Vector2(ub0, 1.30), Vector2(ua0, 1.30), COL_RETAIN_HI, COL_RETAIN_HI, COL_RETAIN_LO, COL_RETAIN_LO, (out_n * 0.986 + u_avg * 0.165).normalized())
	cnt["median"] = int(cnt.get("median", 0)) + 6
	if cap_s:
		_Mesher.add_quad_oriented(st_md, k0a, k2a, k3a, k0a - ua * RETAIN_DROP_M, Vector2.ZERO, Vector2(0.25, 0.0), Vector2(0.45, 1.3), Vector2(0.0, 1.3), COL_RETAIN_HI, COL_RETAIN_HI, COL_RETAIN_LO, COL_RETAIN_LO, -f_avg)
		cnt["median"] = int(cnt.get("median", 0)) + 2
	if cap_e:
		_Mesher.add_quad_oriented(st_md, k2b, k0b, k0b - ub * RETAIN_DROP_M, k3b, Vector2(0.25, 0.0), Vector2.ZERO, Vector2(0.0, 1.3), Vector2(0.45, 1.3), COL_RETAIN_HI, COL_RETAIN_HI, COL_RETAIN_LO, COL_RETAIN_LO, f_avg)
		cnt["median"] = int(cnt.get("median", 0)) + 2


static func _emit_taluy_duong_seg(
	st_cb: SurfaceTool, st_md: SurfaceTool, col_road: PackedVector3Array, col_bar: PackedVector3Array,
	a: Dictionary, b: Dictionary, side: float, cap_s: bool, cap_e: bool, cnt: Dictionary
) -> void:
	var pa: Vector3 = a["pos"] as Vector3; var pb: Vector3 = b["pos"] as Vector3; var ra: Vector3 = a["right"] as Vector3; var rb: Vector3 = b["right"] as Vector3
	var ua: Vector3 = a["up"] as Vector3; var ub: Vector3 = b["up"] as Vector3; var hwa: float = float(a["width_m"]) * 0.5; var hwb: float = float(b["width_m"]) * 0.5
	var sa: float = float(a["s_local"]); var sb: float = float(b["s_local"]); var r_avg: Vector3 = (ra + rb).normalized(); var u_avg: Vector3 = (ua + ub).normalized()
	var dp: Vector3 = pb - pa; var f_avg: Vector3 = dp.normalized() if dp.length_squared() > 1e-6 else Vector3.FORWARD
	var ua0: float = sa * UV_CONC_SCALE; var ub0: float = sb * UV_CONC_SCALE

	# Concrete V-drain gutter: 0.20 m lip -> 0.55 m channel (-0.22 m) -> 0.25 m rise (+0.08 m)
	var g0a: Vector3 = pa + ra * (side * (hwa - 0.04)) - ua * 0.005; var g0b: Vector3 = pb + rb * (side * (hwb - 0.04)) - ub * 0.005
	var out_n: Vector3 = r_avg * side
	if absf(hwb - hwa) > 0.01:
		var g_f: Vector3 = g0b - g0a
		if g_f.length_squared() > 1e-6:
			var en: Vector3 = g_f.normalized().cross(u_avg) * side
			if en.length_squared() > 1e-6: out_n = en.normalized()
	var in_n: Vector3 = -out_n
	var g1a: Vector3 = pa + ra * (side * (hwa + DRAIN_LIP_W_M)) - ua * 0.04; var g1b: Vector3 = pb + rb * (side * (hwb + DRAIN_LIP_W_M)) - ub * 0.04
	var g2a: Vector3 = pa + ra * (side * (hwa + DRAIN_CHAN_IN_W_M)) + ua * DRAIN_DEPTH_M; var g2b: Vector3 = pb + rb * (side * (hwb + DRAIN_CHAN_IN_W_M)) + ub * DRAIN_DEPTH_M
	var g3a: Vector3 = pa + ra * (side * (hwa + DRAIN_CHAN_OUT_W_M)) + ua * DRAIN_DEPTH_M; var g3b: Vector3 = pb + rb * (side * (hwb + DRAIN_CHAN_OUT_W_M)) + ub * DRAIN_DEPTH_M
	var g4a: Vector3 = pa + ra * (side * (hwa + DRAIN_OUTER_RIM_W_M)) + ua * DRAIN_RIM_Y_M; var g4b: Vector3 = pb + rb * (side * (hwb + DRAIN_OUTER_RIM_W_M)) + ub * DRAIN_RIM_Y_M
	_Mesher.add_quad_cw_with_collision(st_cb, col_road, g0a, g0b, g1b, g1a, Vector2(ua0, 0.0), Vector2(ub0, 0.0), Vector2(ub0, 0.16), Vector2(ua0, 0.16), COL_GUTTER_LIP, COL_GUTTER_LIP, COL_GUTTER_LIP, COL_GUTTER_LIP, (u_avg * 0.98 + out_n * 0.20).normalized())
	_Mesher.add_quad_cw_with_collision(st_cb, col_road, g1a, g1b, g2b, g2a, Vector2(ua0, 0.16), Vector2(ub0, 0.16), Vector2(ub0, 0.36), Vector2(ua0, 0.36), COL_GUTTER_LIP, COL_GUTTER_LIP, COL_GUTTER_MOSS, COL_GUTTER_MOSS, (u_avg * 0.72 + out_n * 0.69).normalized())
	_Mesher.add_quad_cw_with_collision(st_cb, col_road, g2a, g2b, g3b, g3a, Vector2(ua0, 0.36), Vector2(ub0, 0.36), Vector2(ub0, 0.66), Vector2(ua0, 0.66), COL_GUTTER_MOSS, COL_GUTTER_MOSS, COL_GUTTER_MOSS, COL_GUTTER_MOSS, u_avg)
	_Mesher.add_quad_cw_with_collision(st_cb, col_road, g3a, g3b, g4b, g4a, Vector2(ua0, 0.66), Vector2(ub0, 0.66), Vector2(ub0, 0.90), Vector2(ua0, 0.90), COL_GUTTER_MOSS, COL_GUTTER_MOSS, COL_TOE_LO, COL_TOE_LO, (u_avg * 0.64 + in_n * 0.77).normalized())
	cnt["curb"] = int(cnt.get("curb", 0)) + 8

	# 0.95 m battered concrete toe wall + watertight back skirt tucking cleanly into 3D cliffs & DEM
	var t_y: float = DRAIN_RIM_Y_M + TOE_WALL_H_M
	var g5a: Vector3 = pa + ra * (side * (hwa + DRAIN_OUTER_RIM_W_M + TOE_WALL_BATTER_M)) + ua * t_y; var g5b: Vector3 = pb + rb * (side * (hwb + DRAIN_OUTER_RIM_W_M + TOE_WALL_BATTER_M)) + ub * t_y
	var g6a: Vector3 = pa + ra * (side * (hwa + TOE_BENCH_OUT_M)) + ua * (t_y + 0.06); var g6b: Vector3 = pb + rb * (side * (hwb + TOE_BENCH_OUT_M)) + ub * (t_y + 0.06)
	var g7a: Vector3 = pa + ra * (side * (hwa + TOE_BENCH_OUT_M + 0.35)) - ua * 0.65; var g7b: Vector3 = pb + rb * (side * (hwb + TOE_BENCH_OUT_M + 0.35)) - ub * 0.65
	_Mesher.add_quad_cw_with_collision(st_md, col_bar, g4a, g4b, g5b, g5a, Vector2(ua0, 0.0), Vector2(ub0, 0.0), Vector2(ub0, 0.30), Vector2(ua0, 0.30), COL_TOE_LO, COL_TOE_LO, COL_TOE_HI, COL_TOE_HI, (in_n * 0.97 + u_avg * 0.23).normalized())
	_Mesher.add_quad_oriented(st_md, g5a, g5b, g6b, g6a, Vector2(ua0, 0.30), Vector2(ub0, 0.30), Vector2(ub0, 0.55), Vector2(ua0, 0.55), COL_TOE_HI, COL_TOE_HI, COL_TOE_LO, COL_TOE_LO, u_avg)
	_Mesher.add_quad_oriented(st_md, g6a, g6b, g7b, g7a, Vector2(ua0, 0.55), Vector2(ub0, 0.55), Vector2(ub0, 1.00), Vector2(ua0, 1.00), COL_TOE_LO, COL_TOE_LO, COL_TOE_LO, COL_TOE_LO, (out_n * 0.96 - u_avg * 0.28).normalized())
	cnt["median"] = int(cnt.get("median", 0)) + 6
	if cap_s:
		_Mesher.add_quad_oriented(st_md, g4a, g5a, g6a, g7a, Vector2.ZERO, Vector2(0.0, 0.30), Vector2(0.30, 0.30), Vector2(0.35, 0.0), COL_TOE_LO, COL_TOE_HI, COL_TOE_HI, COL_TOE_LO, -f_avg)
		cnt["median"] = int(cnt.get("median", 0)) + 2
	if cap_e:
		_Mesher.add_quad_oriented(st_md, g5b, g4b, g7b, g6b, Vector2(0.0, 0.30), Vector2.ZERO, Vector2(0.35, 0.0), Vector2(0.30, 0.30), COL_TOE_HI, COL_TOE_LO, COL_TOE_LO, COL_TOE_HI, f_avg)
		cnt["median"] = int(cnt.get("median", 0)) + 2


static func _parse_pass_spans(sector_data: Dictionary, ed: Dictionary, sts: Array[Dictionary]) -> Array[Dictionary]:
	var out: Array[Dictionary] = []; var raw: Variant = sector_data.get("mountain_pass_spans", [])
	if not (raw is Array): return out
	var eid: String = str(ed.get("id", "")).strip_edges(); var elen: float = float(ed.get("length_m", float(sts[sts.size() - 1]["s_local"])))
	var eg0: float = float(ed.get("s_global_start", float(sts[0].get("s_global", sector_data.get("s_start_m", 0.0)))))
	for sv: Variant in (raw as Array):
		if not (sv is Dictionary): continue
		var sd: Dictionary = sv as Dictionary; var seid: String = str(sd.get("edge_id", "")).strip_edges()
		if not seid.is_empty() and seid != eid: continue
		var s0: float = float(sd.get("s_start_m", sd.get("s_start", 0.0))); var s1: float = float(sd.get("s_end_m", sd.get("s_end", elen)))
		if s1 > elen + 1.0 and eg0 > 0.0 and s0 >= eg0 - 1.0: s0 -= eg0; s1 -= eg0
		if s1 > s0 and (sd.has("uphill_side") or not _span_wants_concrete_apron(sd)):
			out.append({"s0": s0, "s1": s1, "uphill": clampi(int(sd.get("uphill_side", 0)), -1, 1)})
	return out


static func _span_wants_concrete_apron(sd: Dictionary) -> bool:
	if str(sd.get("surface_accent", "")).strip_edges().to_lower() == "concrete_apron": return true
	var ca: Variant = sd.get("concrete_apron", false)
	if typeof(ca) == TYPE_BOOL: return bool(ca)
	if ca is String:
		var s: String = (ca as String).strip_edges().to_lower()
		return not s.is_empty() and s != "false" and s != "none" and s != "off" and s != "0"
	if ca is Dictionary: return bool((ca as Dictionary).get("enabled", true))
	return false


static func _normalize_apron_side(raw_side: Variant, turn_sign: int) -> String:
	if typeof(raw_side) == TYPE_INT or typeof(raw_side) == TYPE_FLOAT:
		var iv: int = int(raw_side)
		return "left" if iv < 0 else ("right" if iv > 0 else "full")
	var s: String = str(raw_side).strip_edges().to_lower()
	if s == "left" or s == "right" or s == "both" or s == "full": return s
	if s == "inner": return "right" if turn_sign > 0 else ("left" if turn_sign < 0 else "full")
	if s == "outer": return "left" if turn_sign > 0 else ("right" if turn_sign < 0 else "full")
	return "full"


static func _compute_span_turn_sign(sts: Array[Dictionary], s0: float, s1: float) -> int:
	var acc: float = 0.0
	for i: int in range(sts.size() - 1):
		var a: Dictionary = sts[i]; var b: Dictionary = sts[i + 1]
		var sm: float = 0.5 * (float(a["s_local"]) + float(b["s_local"]))
		if sm < s0 - 0.05 or sm > s1 + 0.05: continue
		var fa: Vector3 = a["forward"] as Vector3; var fb: Vector3 = b["forward"] as Vector3
		var r_avg: Vector3 = ((a["right"] as Vector3) + (b["right"] as Vector3)).normalized()
		acc += (fb - fa).dot(r_avg)
	return 1 if acc > 1e-4 else (-1 if acc < -1e-4 else 0)


static func _parse_concrete_apron_spans(sector_data: Dictionary, ed: Dictionary, sts: Array[Dictionary]) -> Array[Dictionary]:
	var out: Array[Dictionary] = []
	var eid: String = str(ed.get("id", "")).strip_edges(); var elen: float = float(ed.get("length_m", float(sts[sts.size() - 1]["s_local"])))
	var eg0: float = float(ed.get("s_global_start", float(sts[0].get("s_global", sector_data.get("s_start_m", 0.0)))))
	for src_pair: Array in [["mountain_pass_spans", false], ["concrete_hairpin_spans", true]]:
		var raw: Variant = sector_data.get(str(src_pair[0]), [])
		if not (raw is Array): continue
		var is_dedicated: bool = bool(src_pair[1])
		for sv: Variant in (raw as Array):
			if not (sv is Dictionary): continue
			var sd: Dictionary = sv as Dictionary; var seid: String = str(sd.get("edge_id", "")).strip_edges()
			if not seid.is_empty() and seid != eid: continue
			if is_dedicated:
				if not bool(sd.get("enabled", true)): continue
			elif not _span_wants_concrete_apron(sd): continue
			var s0: float = float(sd.get("s_start_m", sd.get("s_start", 0.0))); var s1: float = float(sd.get("s_end_m", sd.get("s_end", elen)))
			if s1 > elen + 1.0 and eg0 > 0.0 and s0 >= eg0 - 1.0: s0 -= eg0; s1 -= eg0
			if s1 <= s0: continue
			var ca_v: Variant = sd.get("concrete_apron", null)
			var ca_d: Dictionary = ca_v as Dictionary if ca_v is Dictionary else {}
			var raw_side: Variant = ca_d.get("side", sd.get("apron_side", sd.get("side", ca_v if ca_v is String else "full")))
			var t_sign: int = _compute_span_turn_sign(sts, s0, s1) if (raw_side is String and (str(raw_side).strip_edges().to_lower() == "inner" or str(raw_side).strip_edges().to_lower() == "outer")) else 0
			var side_mode: String = _normalize_apron_side(raw_side, t_sign)
			var w_m: float = maxf(0.0, float(ca_d.get("width_m", sd.get("apron_width_m", sd.get("width_m", 0.0)))))
			var inset_m: float = clampf(float(ca_d.get("inset_m", sd.get("apron_inset_m", sd.get("inset_m", CONCRETE_APRON_INSET_M)))), 0.0, 1.0)
			var lift_m: float = clampf(float(ca_d.get("lift_m", sd.get("apron_lift_m", CONCRETE_APRON_LIFT_M))), 0.008, 0.015)
			out.append({"s0": s0, "s1": s1, "side_mode": side_mode, "width_m": w_m, "inset": inset_m, "lift": lift_m})
	return out


static func _resolve_apron_strips(hwa: float, hwb: float, sp: Dictionary) -> Array:
	var ins: float = float(sp["inset"]); var w_req: float = float(sp["width_m"]); var sm: String = str(sp["side_mode"])
	var lim_a: float = maxf(0.5, hwa - ins); var lim_b: float = maxf(0.5, hwb - ins)
	if sm == "full" or (sm == "both" and w_req <= 0.1):
		return [[-lim_a, lim_a, -lim_b, lim_b]]
	if sm == "both":
		if w_req >= minf(lim_a, lim_b) - 0.15: return [[-lim_a, lim_a, -lim_b, lim_b]]
		return [[-lim_a, minf(0.0, -lim_a + w_req), -lim_b, minf(0.0, -lim_b + w_req)], [maxf(0.0, lim_a - w_req), lim_a, maxf(0.0, lim_b - w_req), lim_b]]
	if sm == "left":
		return [[-lim_a, minf(lim_a, -lim_a + w_req) if w_req > 0.1 else 0.0, -lim_b, minf(lim_b, -lim_b + w_req) if w_req > 0.1 else 0.0]]
	return [[maxf(-lim_a, lim_a - w_req) if w_req > 0.1 else 0.0, lim_a, maxf(-lim_b, lim_b - w_req) if w_req > 0.1 else 0.0, lim_b]]


static func _emit_concrete_aprons(md_c: Dictionary, sts: Array[Dictionary], apron_spans: Array[Dictionary], cnt: Dictionary) -> void:
	for i: int in range(sts.size() - 1):
		var a: Dictionary = sts[i]; var b: Dictionary = sts[i + 1]
		var sa: float = float(a["s_local"]); var sb: float = float(b["s_local"]); var s_mid: float = 0.5 * (sa + sb)
		var hit_sp: Dictionary = {}
		for sp: Dictionary in apron_spans:
			if s_mid >= float(sp["s0"]) - 0.05 and s_mid <= float(sp["s1"]) + 0.05: hit_sp = sp; break
		if hit_sp.is_empty(): continue
		var pa: Vector3 = a["pos"] as Vector3; var pb: Vector3 = b["pos"] as Vector3
		var ra: Vector3 = a["right"] as Vector3; var rb: Vector3 = b["right"] as Vector3
		var ua: Vector3 = a["up"] as Vector3; var ub: Vector3 = b["up"] as Vector3
		var u_avg: Vector3 = (ua + ub).normalized(); var lift: float = float(hit_sp["lift"])
		var hwa: float = float(a["width_m"]) * 0.5; var hwb: float = float(b["width_m"]) * 0.5
		var va: float = sa * UV_APRON_SCALE; var vb: float = sb * UV_APRON_SCALE
		var st_md: SurfaceTool = _get_chunk_st(md_c, _tile_key_xz(0.5 * (pa + pb)))
		var strips: Array = _resolve_apron_strips(hwa, hwb, hit_sp)
		var n_sub: int = 4 if (strips.size() == 1 and float((strips[0] as Array)[0]) < -0.5 and float((strips[0] as Array)[1]) > 0.5) else 2
		for strip: Array in strips:
			var la0: float = float(strip[0]); var la1: float = float(strip[1])
			var lb0: float = float(strip[2]); var lb1: float = float(strip[3])
			if maxf(la1 - la0, lb1 - lb0) < 0.15: continue
			for k: int in range(n_sub):
				var t0: float = float(k) / float(n_sub); var t1: float = float(k + 1) / float(n_sub)
				var xa0: float = lerpf(la0, la1, t0); var xa1: float = lerpf(la0, la1, t1)
				var xb0: float = lerpf(lb0, lb1, t0); var xb1: float = lerpf(lb0, lb1, t1)
				var c0: Color = COL_APRON_EDGE if k == 0 else COL_APRON_MID
				var c1: Color = COL_APRON_EDGE if k == n_sub - 1 else COL_APRON_MID
				var p00: Vector3 = pa + ra * xa0 + ua * lift; var p01: Vector3 = pa + ra * xa1 + ua * lift
				var p10: Vector3 = pb + rb * xb0 + ub * lift; var p11: Vector3 = pb + rb * xb1 + ub * lift
				_Mesher.add_quad_oriented(
					st_md, p00, p10, p11, p01,
					Vector2(xa0 * UV_APRON_SCALE, va), Vector2(xb0 * UV_APRON_SCALE, vb),
					Vector2(xb1 * UV_APRON_SCALE, vb), Vector2(xa1 * UV_APRON_SCALE, va),
					c0, c0, c1, c1, u_avg
				)
				cnt["median"] = int(cnt.get("median", 0)) + 2


static func _resolve_edge_pass_sides(sector_data: Dictionary, ed: Dictionary, eid: String) -> Variant:
	if ed.has("pass_sides"): return ed["pass_sides"]
	var raw_arr: Variant = (sector_data.get("road_graph", sector_data) as Dictionary).get("edges", sector_data.get("edges", []))
	if raw_arr is Array:
		for ev: Variant in (raw_arr as Array):
			if ev is Dictionary and str((ev as Dictionary).get("id", "")) == eid and (ev as Dictionary).has("pass_sides"): return (ev as Dictionary)["pass_sides"]
	return null


static func _resolve_uphill_side(spans: Array[Dictionary], edge_sides: Variant, s_mid: float) -> int:
	for sp: Dictionary in spans:
		if s_mid >= float(sp["s0"]) - 0.05 and s_mid <= float(sp["s1"]) + 0.05: return int(sp["uphill"])
	if typeof(edge_sides) == TYPE_INT or typeof(edge_sides) == TYPE_FLOAT: return clampi(int(edge_sides), -1, 1)
	if edge_sides is String:
		var s: String = (edge_sides as String).strip_edges().to_lower()
		return -1 if s == "left" else (1 if s == "right" else 0)
	if edge_sides is Dictionary and (edge_sides as Dictionary).has("uphill_side"): return clampi(int((edge_sides as Dictionary)["uphill_side"]), -1, 1)
	return 0


static func _is_default_suppressed(rg: RefCounted, eid: String, is_ml: bool, p0: Vector3, p1: Vector3, out_d: Vector3, apron_zones: Array[Dictionary]) -> bool:
	if _JunctionMesher.is_seg_in_apron_zones(p0, p1, apron_zones, out_d, 1.5): return true
	return is_ml and not eid.is_empty() and is_branch_opening_on_side(rg, eid, p0, p1, out_d, false)


static func _parse_flat_terrace_lots(sector_data: Dictionary) -> Array[Dictionary]:
	var out: Array[Dictionary] = []; var raw: Variant = sector_data.get("paved_lots", [])
	if not (raw is Array): return out
	for lv: Variant in (raw as Array):
		if not (lv is Dictionary) or not bool((lv as Dictionary).get("flat_terrace", false)): continue
		var d: Dictionary = lv as Dictionary; var rpts: Variant = d.get("points_xz", d.get("polygon_xz", d.get("pts", [])))
		if not (rpts is Array): continue
		var poly: PackedVector2Array = PackedVector2Array(); var pmin: Vector2 = Vector2(INF, INF); var pmax: Vector2 = Vector2(-INF, -INF)
		for pv: Variant in (rpts as Array):
			if pv is Array and (pv as Array).size() >= 2:
				var a: Array = pv as Array; var p: Vector2 = Vector2(float(a[0]), float(a[2])) if a.size() >= 3 else Vector2(float(a[0]), float(a[1]))
				poly.append(p); pmin = Vector2(minf(pmin.x, p.x), minf(pmin.y, p.y)); pmax = Vector2(maxf(pmax.x, p.x), maxf(pmax.y, p.y))
		if poly.size() >= 3: out.append({"rect": Rect2(pmin, pmax - pmin).grow(0.5), "poly": poly, "has_y": d.has("y"), "y": float(d.get("y", 0.0))})
	return out


static func _is_seg_on_flat_lot(p0: Vector3, p1: Vector3, out_d: Vector3, lots: Array[Dictionary]) -> bool:
	if lots.is_empty(): return false
	for p: Vector3 in [p0, 0.5 * (p0 + p1), p1]:
		var probe: Vector3 = p + out_d * 1.1; var pt2: Vector2 = Vector2(probe.x, probe.z)
		for lot: Dictionary in lots:
			if bool(lot["has_y"]) and absf(float(lot["y"]) - p.y) > 1.5: continue
			if (lot["rect"] as Rect2).has_point(pt2) and Geometry2D.is_point_in_polygon(pt2, lot["poly"] as PackedVector2Array): return true
	return false


static func _get_chunk_st(chunks: Dictionary, key: Variant) -> SurfaceTool:
	if not chunks.has(key):
		var st: SurfaceTool = SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES); chunks[key] = st
	return chunks[key] as SurfaceTool


static func _tile_key_xz(p: Vector3) -> String: return "t%d_%d" % [int(floor(p.x / SUBCHUNK_SPAN_M)), int(floor(p.z / SUBCHUNK_SPAN_M))]
