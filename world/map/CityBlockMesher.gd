extends RefCounted

# 3-Ring Living City Depth Mesher for Real-World Map Engine v2 (v0.2.0 — ADR-0008 Rev 2).
# Builds lightweight chunk-merged static ArrayMeshes under "CityDepthLayers" (0 physics cost,
# SHADOW_CASTING_SETTING_OFF, 100% ShaderPrewarmer MaterialKey-compatible, 0 orphan leaks):
#   (A) Ring 2 Urban / Industrial / ICD Container Blocks (220 m 2D tiles, vis_range 295 m)
#   (B) Ring 3 High-Rise Apartment Skyline Towers (550 m chunks, vis_range 1350 m)
#   (C) Elevated Metro Line 1 Prestressed Concrete Box-Girder Viaduct & T-Piers (vis_range 720 m)
#   (D) Continuous Crossed Tropical Treeline Curtains (400 m chunks, vis_range 1150 m)

const _Mesher := preload("res://world/road/RoadSurfaceMesher.gd")

const TEX_BUILDINGS_ALBEDO: String = "res://assets/world_vn/textures/vn_buildings_atlas_albedo.jpg"
const TEX_BUILDINGS_EMISSIVE: String = "res://assets/world_vn/textures/vn_buildings_atlas_emissive.png"
const TEX_CONCRETE_ARCH: String = "res://assets/world_vn/textures/vn_concrete_arch_albedo.jpg"
const TEX_TREELINE_CURTAIN: String = "res://assets/world_vn/textures/vn_treeline_curtain_rgba.png"
const TEX_FOLIAGE_FALLBACK: String = "res://assets/world_vn/textures/vn_foliage_atlas_rgba.png"

const RING2_CHUNK_M: float = 220.0; const RING3_CHUNK_M: float = 550.0; const TREELINE_CHUNK_M: float = 400.0
const VIS_RING2_M: float = 295.0; const VIS_RING3_M: float = 1350.0
const VIS_VIADUCT_M: float = 720.0; const VIS_TREELINE_M: float = 1150.0
const GROUND_SINK_M: float = 0.60; const TREELINE_SINK_M: float = 1.00; const TREELINE_BACK_OFFSET_M: float = 5.50

# 4x4 vn_buildings_atlas_albedo.jpg & vn_concrete_arch_albedo.jpg UV cells (v=0 top, v=1 bottom)
const UV_WIN_CELLS: Array = [
	Rect2(0.015, 0.260, 0.220, 0.225), Rect2(0.265, 0.260, 0.220, 0.225),
	Rect2(0.515, 0.260, 0.220, 0.225), Rect2(0.765, 0.260, 0.220, 0.225),
]
const UV_SHOP_CELLS: Array = [
	Rect2(0.015, 0.015, 0.220, 0.225), Rect2(0.265, 0.015, 0.220, 0.225), Rect2(0.515, 0.015, 0.220, 0.225),
]
const UV_IND_WALL: Rect2 = Rect2(0.515, 0.515, 0.220, 0.225)
const UV_CONCRETE_SIDE: Rect2 = Rect2(0.015, 0.765, 0.220, 0.220)
const UV_ROOF_TERRACOTTA: Rect2 = Rect2(0.265, 0.515, 0.220, 0.220)
const UV_ROOF_BLUE: Rect2 = Rect2(0.015, 0.515, 0.220, 0.220)
const UV_ROOF_SILVER: Rect2 = Rect2(0.515, 0.885, 0.220, 0.105)
const UV_ROOF_CONCRETE: Rect2 = Rect2(0.765, 0.880, 0.220, 0.055)
const UV_ARCH_CONCRETE: Rect2 = Rect2(0.02, 0.02, 0.46, 0.46)
const UV_ARCH_BALLAST: Rect2 = Rect2(0.04, 0.54, 0.12, 0.40)

const CONTAINER_PALETTE: Array[Color] = [
	Color(0.68, 0.16, 0.14, 1.0), Color(0.14, 0.36, 0.62, 1.0),
	Color(0.80, 0.44, 0.12, 1.0), Color(0.14, 0.46, 0.44, 1.0), Color(0.82, 0.84, 0.85, 1.0),
]
const FACADE_TINTS: Array[Color] = [
	Color(0.96, 0.90, 0.76, 1.0), Color(0.84, 0.94, 0.87, 1.0),
	Color(0.84, 0.90, 0.96, 1.0), Color(0.96, 0.85, 0.78, 1.0),
	Color(0.94, 0.95, 0.97, 1.0), Color(0.97, 0.95, 0.80, 1.0),
	Color(0.91, 0.87, 0.81, 1.0), Color(0.95, 0.87, 0.83, 1.0),
]

func clear() -> void:
	pass

func build_city_layers(
	parent: Node3D,
	_sector_id: String,
	sector_data: Dictionary,
	dem_mesher: RefCounted,
	_road_mats: RefCounted,
	stats: Dictionary
) -> AABB:
	var root: Node3D = Node3D.new()
	root.name = "CityDepthLayers"
	parent.add_child(root)
	if not stats.has("estimated_world_draw_calls"):
		stats["estimated_world_draw_calls"] = 0

	var sec_s0: float = float(sector_data.get("s_start_m", 0.0))
	var acc: Dictionary = {"aabb": AABB(), "has_aabb": false, "blocks": 0, "tris": 0}
	var bldg_alb: Texture2D = _load_tex(TEX_BUILDINGS_ALBEDO)
	var bldg_emis: Texture2D = _load_tex(TEX_BUILDINGS_EMISSIVE)
	var mat_r2: StandardMaterial3D = _make_building_mat(bldg_alb, bldg_emis, 0.85)
	var mat_r3: StandardMaterial3D = _make_building_mat(bldg_alb, bldg_emis, 1.05)
	var mat_cont: StandardMaterial3D = _make_flat_mat(null, Color.WHITE, 0.62, 0.28)

	_build_city_and_skyline_blocks(root, sector_data, dem_mesher, sec_s0, mat_r2, mat_r3, mat_cont, acc, stats)
	_build_metro_viaduct(root, sector_data, dem_mesher, acc, stats)
	_build_treeline_curtains(root, sector_data, dem_mesher, sec_s0, acc, stats)

	stats["city_block_count"] = int(stats.get("city_block_count", 0)) + int(acc["blocks"])
	stats["city_triangles"] = int(stats.get("city_triangles", 0)) + int(acc["tris"])
	return (acc["aabb"] as AABB) if bool(acc["has_aabb"]) else AABB()

func _build_city_and_skyline_blocks(
	root: Node3D, sector_data: Dictionary, dem: RefCounted, sec_s0: float,
	mat_r2: Material, mat_r3: Material, mat_cont: Material, acc: Dictionary, stats: Dictionary
) -> void:
	var raw_blocks: Variant = sector_data.get("city_blocks", [])
	if not (raw_blocks is Array) or (raw_blocks as Array).is_empty():
		return

	var r2_chunks: Dictionary = {}; var cont_chunks: Dictionary = {}; var r3_chunks: Dictionary = {}
	for bv: Variant in (raw_blocks as Array):
		if not (bv is Dictionary):
			continue
		var b: Dictionary = bv as Dictionary
		var x: float = float(b.get("x", 0.0)); var z: float = float(b.get("z", 0.0))
		var w: float = clampf(float(b.get("w", 8.0)), 2.0, 140.0)
		var d: float = clampf(float(b.get("d", 8.0)), 2.0, 140.0)
		var h: float = clampf(float(b.get("h", 8.0)), 2.2, 85.0)
		var yaw: float = float(b.get("yaw_rad", 0.0))
		var kind: String = str(b.get("kind", "residential")).strip_edges().to_lower()
		var tint: int = int(b.get("roof_tint", 0)); var s_m: float = float(b.get("s_m", sec_s0))
		var has_y: bool = b.has("y")
		var by: float = float(b["y"]) if has_y else (_sample_ground_y(dem, x, z) - GROUND_SINK_M)
		var eff_h: float = h if has_y else (h + GROUND_SINK_M)
		var rx: Vector3 = Vector3(cos(yaw), 0.0, -sin(yaw)); var rz: Vector3 = Vector3(sin(yaw), 0.0, cos(yaw))
		var base_c: Vector3 = Vector3(x, by, z)

		if kind == "highrise":
			var c3: int = clampi(int(floor(maxf(0.0, s_m - sec_s0) / RING3_CHUNK_M)), 0, 31)
			_emit_highrise_tower(_get_st(r3_chunks, c3), base_c, rx, rz, w, d, eff_h, tint, acc)
		elif kind == "container":
			var tk_c: String = "t%d_%d" % [int(floor(x / RING2_CHUNK_M)), int(floor(z / RING2_CHUNK_M))]
			_emit_container_stack(_get_st(cont_chunks, tk_c), base_c, rx, rz, w, d, eff_h, tint, acc)
		elif kind == "industrial":
			var tk_i: String = "t%d_%d" % [int(floor(x / RING2_CHUNK_M)), int(floor(z / RING2_CHUNK_M))]
			_emit_industrial_block(_get_st(r2_chunks, tk_i), base_c, rx, rz, w, d, eff_h, tint, acc)
		else:
			var tk_r: String = "t%d_%d" % [int(floor(x / RING2_CHUNK_M)), int(floor(z / RING2_CHUNK_M))]
			_emit_urban_block(_get_st(r2_chunks, tk_r), base_c, rx, rz, w, d, eff_h, kind, tint, acc)
		acc["blocks"] = int(acc["blocks"]) + 1

	_commit_chunks(r2_chunks, mat_r2, "city_blocks", "CityBlocks", root, VIS_RING2_M, stats)
	_commit_chunks(cont_chunks, mat_cont, "city_containers", "CityContainers", root, VIS_RING2_M, stats)
	_commit_chunks(r3_chunks, mat_r3, "city_skyline", "CitySkyline", root, VIS_RING3_M, stats)

func _emit_urban_block(
	st: SurfaceTool, base_c: Vector3, rx: Vector3, rz: Vector3,
	w: float, d: float, h: float, kind: String, tint: int, acc: Dictionary
) -> void:
	var hw: float = w * 0.5; var hd: float = d * 0.5
	var seed_i: int = absi(tint * 7 + int(base_c.x * 0.31) + int(base_c.z * 0.43))
	var wall_col: Color = _facade_tint(seed_i)
	var floors: int = clampi(int(round(h / 3.5)), 1, 4)
	var win_uv: Rect2 = UV_WIN_CELLS[seed_i % UV_WIN_CELLS.size()] as Rect2
	var gnd_uv: Rect2 = (UV_SHOP_CELLS[seed_i % UV_SHOP_CELLS.size()] as Rect2) if kind == "commercial" else win_uv

	_emit_4_walls(st, base_c, rx, rz, hw, hd, h, floors, clampi(int(round(w / 5.5)), 1, 4), clampi(int(round(d / 6.0)), 1, 4), gnd_uv, win_uv, win_uv, wall_col, acc)
	var top_c: Vector3 = Vector3(base_c.x, base_c.y + h, base_c.z)
	var rt: int = posmod(tint * 5 + absi(int(base_c.x * 0.13) + int(base_c.z * 0.19)), 4)
	if rt == 3:
		_emit_flat_roof_with_parapet(st, top_c, rx, rz, hw, hd, 0.42, UV_ROOF_CONCRETE, Color(0.94, 0.91, 0.85, 1.0), acc)
	else:
		var roof_uv: Rect2 = UV_ROOF_TERRACOTTA if rt == 0 else (UV_ROOF_BLUE if rt == 1 else UV_ROOF_SILVER)
		var roof_col: Color = Color(0.98, 0.86, 0.80, 1.0) if rt == 0 else (Color(0.88, 0.94, 1.0, 1.0) if rt == 1 else Color(0.92, 0.94, 0.96, 1.0))
		_emit_gable_roof(st, top_c, rx, rz, hw, hd, 0.88, roof_uv, roof_col, _shade_rgb(wall_col, 0.92), acc)
	if (seed_i % 5) < 2 and w >= 4.0 and d >= 4.0:
		_emit_rooftop_water_tank(st, top_c, rx, rz, hw, hd, rt == 3, seed_i, acc)

func _emit_industrial_block(
	st: SurfaceTool, base_c: Vector3, rx: Vector3, rz: Vector3,
	w: float, d: float, h: float, tint: int, acc: Dictionary
) -> void:
	var hw: float = w * 0.5; var hd: float = d * 0.5
	_emit_4_walls(st, base_c, rx, rz, hw, hd, h, 1, clampi(int(round(w / 12.0)), 1, 4), clampi(int(round(d / 12.0)), 1, 4), UV_IND_WALL, UV_IND_WALL, UV_IND_WALL, Color(0.92, 0.93, 0.95, 1.0), acc)
	var ri: int = posmod(tint + absi(int(base_c.x * 0.11) + int(base_c.z * 0.17)), 5)
	var roof_uv: Rect2 = UV_ROOF_BLUE if ri < 2 else (UV_ROOF_SILVER if ri < 4 else UV_ROOF_TERRACOTTA)
	var roof_col: Color = Color(0.88, 0.93, 1.0, 1.0) if ri < 2 else (Color(0.90, 0.92, 0.94, 1.0) if ri < 4 else Color(0.94, 0.84, 0.78, 1.0))
	_emit_gable_roof(st, Vector3(base_c.x, base_c.y + h, base_c.z), rx, rz, hw, hd, 1.60, roof_uv, roof_col, Color(0.84, 0.87, 0.90, 1.0), acc)

func _emit_rooftop_water_tank(
	st: SurfaceTool, top_c: Vector3, rx: Vector3, rz: Vector3,
	hw: float, hd: float, is_flat: bool, seed_i: int, acc: Dictionary
) -> void:
	var sx: float = 1.0 if ((seed_i >> 1) & 1) == 0 else -1.0; var sz: float = 1.0 if ((seed_i >> 2) & 1) == 0 else -1.0
	var ox: float = (clampf(hw * 0.34, 0.0, maxf(0.0, hw - 1.1)) * sx) if (is_flat or hw >= hd) else 0.0
	var oz: float = (clampf(hd * 0.30, 0.0, maxf(0.0, hd - 1.0)) * sz) if (is_flat or hd > hw) else 0.0
	var tc: Vector3 = top_c + rx * ox + rz * oz + Vector3(0.0, 0.42 if is_flat else 0.76, 0.0)
	var tx: Vector3 = rx if (is_flat or hw >= hd) else rz; var tz: Vector3 = rz if (is_flat or hw >= hd) else rx
	var sink: float = 0.04 if is_flat else 0.16; var fb: Vector3 = tc - Vector3(0.0, sink, 0.0)
	var fc: Color = Color(0.24, 0.26, 0.28, 1.0); var fu: Vector3 = Vector3(0.0, 0.30 + sink, 0.0)
	var b0: Vector3 = fb - tx * 0.64 + tz * 0.42; var b1: Vector3 = fb + tx * 0.64 + tz * 0.42
	var b2: Vector3 = fb + tx * 0.64 - tz * 0.42; var b3: Vector3 = fb - tx * 0.64 - tz * 0.42
	_add_rect_quad(st, b0, b1, b1 + fu, b0 + fu, UV_CONCRETE_SIDE, fc, tz, acc)
	_add_rect_quad(st, b2, b3, b3 + fu, b2 + fu, UV_CONCRETE_SIDE, fc, -tz, acc)
	_add_rect_quad(st, b1, b2, b2 + fu, b1 + fu, UV_CONCRETE_SIDE, _shade_rgb(fc, 0.9), tx, acc)
	_add_rect_quad(st, b3, b0, b0 + fu, b3 + fu, UV_CONCRETE_SIDE, _shade_rgb(fc, 0.9), -tx, acc)
	_emit_solid_box(st, tc + Vector3(0.0, 0.30, 0.0), tx, tz, 0.75, 0.50, 0.90, Color(0.86, 0.89, 0.92, 1.0), UV_ROOF_SILVER, acc)

func _emit_container_stack(
	st: SurfaceTool, base_c: Vector3, rx: Vector3, rz: Vector3,
	w: float, d: float, h: float, tint: int, acc: Dictionary
) -> void:
	var tiers: int = clampi(int(round(h / 2.65)), 1, 3)
	var tier_h: float = h / float(tiers); var hw: float = w * 0.5; var hd: float = d * 0.5
	for ti: int in range(tiers):
		var col: Color = CONTAINER_PALETTE[posmod(tint + ti * 2 + absi(int(base_c.x * 0.17)), CONTAINER_PALETTE.size())]
		var ins: float = 0.03 * float(ti)
		_emit_solid_box(st, Vector3(base_c.x, base_c.y + float(ti) * tier_h, base_c.z), rx, rz, maxf(0.8, hw - ins), maxf(0.8, hd - ins), tier_h - 0.04, col, UV_CONCRETE_SIDE, acc)

func _emit_highrise_tower(
	st: SurfaceTool, base_c: Vector3, rx: Vector3, rz: Vector3,
	w: float, d: float, h: float, tint: int, acc: Dictionary
) -> void:
	var hw: float = w * 0.5; var hd: float = d * 0.5
	var floors: int = clampi(int(round(h / 3.8)), 4, 10)
	var col_base: Color = Color(0.92, 0.94, 0.96, 1.0) if (posmod(tint, 2) == 0) else Color(0.95, 0.93, 0.89, 1.0)
	var win_a: Rect2 = UV_WIN_CELLS[1] as Rect2
	var win_b: Rect2 = UV_WIN_CELLS[2 + posmod(tint, 2)] as Rect2
	_emit_4_walls(st, base_c, rx, rz, hw, hd, h, floors, clampi(int(round(w / 7.2)), 1, 4), clampi(int(round(d / 7.2)), 1, 4), win_a, win_b, win_b, col_base, acc)
	var roof_c: Vector3 = Vector3(base_c.x, base_c.y + h, base_c.z)
	_emit_flat_roof_with_parapet(st, roof_c, rx, rz, hw, hd, 0.95, UV_ROOF_CONCRETE, Color(0.84, 0.86, 0.88, 1.0), acc)
	_emit_solid_box(st, roof_c, rx, rz, hw * 0.54, hd * 0.54, 3.40, Color(0.80, 0.82, 0.85, 1.0), UV_CONCRETE_SIDE, acc)

func _build_metro_viaduct(
	root: Node3D, sector_data: Dictionary, dem: RefCounted, acc: Dictionary, stats: Dictionary
) -> void:
	var raw_mv: Variant = sector_data.get("metro_viaduct", null)
	if not (raw_mv is Dictionary) or (raw_mv as Dictionary).is_empty():
		return
	var mv: Dictionary = raw_mv as Dictionary
	var raw_pts: Variant = mv.get("points_xyz", [])
	if not (raw_pts is Array) or (raw_pts as Array).size() < 2:
		return

	var pts: PackedVector3Array = PackedVector3Array()
	for pv: Variant in (raw_pts as Array):
		if pv is Array and (pv as Array).size() >= 3:
			var a: Array = pv as Array
			var pt: Vector3 = Vector3(float(a[0]), float(a[1]), float(a[2]))
			if pts.is_empty() or pts[pts.size() - 1].distance_squared_to(pt) > 0.25:
				pts.append(pt)
	if pts.size() < 2:
		return

	var deck_w: float = clampf(float(mv.get("deck_width_m", 9.6)), 5.0, 20.0)
	var pier_step: float = clampf(float(mv.get("pier_step_m", 32.0)), 14.0, 80.0)
	var hw: float = deck_w * 0.5; var ihw: float = maxf(1.5, hw - 0.34); var shw: float = hw * 0.64
	var st: SurfaceTool = SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var rights: PackedVector3Array = PackedVector3Array(); var fwds: PackedVector3Array = PackedVector3Array()
	rights.resize(pts.size()); fwds.resize(pts.size())
	for i: int in range(pts.size()):
		var d_v: Vector3 = pts[mini(pts.size() - 1, i + 1)] - pts[maxi(0, i - 1)]
		var f: Vector3 = Vector3(d_v.x, 0.0, d_v.z)
		f = f.normalized() if f.length_squared() > 1e-6 else Vector3.FORWARD
		fwds[i] = f; rights[i] = Vector3(-f.z, 0.0, f.x).normalized()

	var c_w: Color = Color(0.90, 0.91, 0.89, 1.0); var c_t: Color = Color(0.93, 0.94, 0.92, 1.0)
	var c_i: Color = Color(0.80, 0.81, 0.80, 1.0); var c_g: Color = Color(0.76, 0.78, 0.77, 1.0)
	var c_s: Color = Color(0.66, 0.68, 0.68, 1.0); var c_b: Color = Color(0.46, 0.48, 0.50, 1.0)
	var dy_sof: Vector3 = Vector3(0.0, -1.45, 0.0); var dy_fac: Vector3 = Vector3(0.0, -0.35, 0.0); var dy_par: Vector3 = Vector3(0.0, 1.15, 0.0)
	var cum_len: float = 0.0; var next_pier_d: float = pier_step * 0.5

	for i: int in range(pts.size() - 1):
		var pa: Vector3 = pts[i]; var pb: Vector3 = pts[i + 1]
		var ra: Vector3 = rights[i]; var rb: Vector3 = rights[i + 1]
		var r_avg: Vector3 = (ra + rb).normalized(); var seg_d: float = pa.distance_to(pb)
		var sbl0: Vector3 = pa - ra * shw + dy_sof; var sbr0: Vector3 = pa + ra * shw + dy_sof
		var sbl1: Vector3 = pb - rb * shw + dy_sof; var sbr1: Vector3 = pb + rb * shw + dy_sof
		var wol0: Vector3 = pa - ra * hw + dy_fac; var wor0: Vector3 = pa + ra * hw + dy_fac
		var wol1: Vector3 = pb - rb * hw + dy_fac; var wor1: Vector3 = pb + rb * hw + dy_fac
		var pol0: Vector3 = pa - ra * hw + dy_par; var por0: Vector3 = pa + ra * hw + dy_par
		var pol1: Vector3 = pb - rb * hw + dy_par; var por1: Vector3 = pb + rb * hw + dy_par
		var pil0: Vector3 = pa - ra * ihw + dy_par; var pir0: Vector3 = pa + ra * ihw + dy_par
		var pil1: Vector3 = pb - rb * ihw + dy_par; var pir1: Vector3 = pb + rb * ihw + dy_par

		_add_rect_quad(st, sbl0, sbr0, sbr1, sbl1, UV_ARCH_CONCRETE, c_s, Vector3.DOWN, acc)
		_add_rect_quad(st, sbl0, sbl1, wol1, wol0, UV_ARCH_CONCRETE, c_g, (-r_avg + Vector3.DOWN * 0.5).normalized(), acc)
		_add_rect_quad(st, sbr0, wor0, wor1, sbr1, UV_ARCH_CONCRETE, c_g, (r_avg + Vector3.DOWN * 0.5).normalized(), acc)
		_add_rect_quad(st, wol0, wol1, pol1, pol0, UV_ARCH_CONCRETE, c_w, -r_avg, acc)
		_add_rect_quad(st, wor0, por0, por1, wor1, UV_ARCH_CONCRETE, c_w, r_avg, acc)
		_add_rect_quad(st, pol0, pol1, pil1, pil0, UV_ARCH_CONCRETE, c_t, Vector3.UP, acc)
		_add_rect_quad(st, pir0, pir1, por1, por0, UV_ARCH_CONCRETE, c_t, Vector3.UP, acc)
		_add_rect_quad(st, pil0, pa - ra * ihw, pb - rb * ihw, pil1, UV_ARCH_CONCRETE, c_i, r_avg, acc)
		_add_rect_quad(st, pir0, pir1, pb + rb * ihw, pa + ra * ihw, UV_ARCH_CONCRETE, c_i, -r_avg, acc)
		_add_rect_quad(st, pa - ra * ihw, pb - rb * ihw, pb + rb * ihw, pa + ra * ihw, UV_ARCH_BALLAST, c_b, Vector3.UP, acc)

		while next_pier_d <= cum_len + seg_d and seg_d > 0.1:
			var t: float = clampf((next_pier_d - cum_len) / seg_d, 0.0, 1.0)
			var pp: Vector3 = pa.lerp(pb, t); var pr: Vector3 = ra.lerp(rb, t).normalized()
			var pf: Vector3 = fwds[i].lerp(fwds[i + 1], t).normalized()
			var gy: float = _sample_ground_y(dem, pp.x, pp.z) - 1.20; var sy: float = pp.y - 1.40
			if sy > gy + 0.6:
				var cap_h: float = minf(1.25, (sy - gy) * 0.35); var sh_h: float = maxf(0.4, sy - cap_h - gy)
				_emit_solid_box(st, Vector3(pp.x, gy, pp.z), pr, pf, 1.05, 0.85, sh_h, c_g, UV_ARCH_CONCRETE, acc)
				_emit_solid_box(st, Vector3(pp.x, gy + sh_h, pp.z), pr, pf, deck_w * 0.39, 1.15, cap_h, c_w, UV_ARCH_CONCRETE, acc)
			next_pier_d += pier_step
		cum_len += seg_d

	for end_i: int in [0, pts.size() - 1]:
		var pe: Vector3 = pts[end_i]; var re: Vector3 = rights[end_i]
		_add_rect_quad(st, pe - re * shw + dy_sof, pe + re * shw + dy_sof, pe + re * hw + dy_par, pe - re * hw + dy_par, UV_ARCH_CONCRETE, c_g, -fwds[end_i] if end_i == 0 else fwds[end_i], acc)

	var mat_v: StandardMaterial3D = _make_flat_mat(_load_tex(TEX_CONCRETE_ARCH), Color(0.95, 0.95, 0.94, 1.0), 0.80, 0.06)
	_Mesher.commit_mesh_instance(st, mat_v, "metro_viaduct", "MetroViaduct_Deck", root, VIS_VIADUCT_M, GeometryInstance3D.SHADOW_CASTING_SETTING_OFF, false, stats)

func _build_treeline_curtains(
	root: Node3D, sector_data: Dictionary, dem: RefCounted, sec_s0: float, acc: Dictionary, stats: Dictionary
) -> void:
	var raw_list: Variant = sector_data.get("treeline_curtains", [])
	if not (raw_list is Array) or (raw_list as Array).is_empty():
		return
	var tex: Texture2D = _load_tex(TEX_TREELINE_CURTAIN)
	var use_fb: bool = (tex == null)
	if use_fb:
		tex = _load_tex(TEX_FOLIAGE_FALLBACK)
	var mat_tree: StandardMaterial3D = _make_treeline_mat(tex)

	var chunks: Dictionary = {}
	var c_f: Color = Color(0.84, 0.96, 0.78, 1.0); var c_b: Color = Color(0.76, 0.90, 0.70, 1.0)
	for rv: Variant in (raw_list as Array):
		if not (rv is Dictionary):
			continue
		var rd: Dictionary = rv as Dictionary
		var raw_pts: Variant = rd.get("points_xz", [])
		if not (raw_pts is Array) or (raw_pts as Array).size() < 2:
			continue
		var h_m: float = clampf(float(rd.get("height_m", 14.0)), 4.0, 38.0)
		var cidx: int = clampi(int(floor(maxf(0.0, float(rd.get("s_m", sec_s0)) - sec_s0) / TREELINE_CHUNK_M)), 0, 31)
		var st: SurfaceTool = _get_st(chunks, cidx)
		var pts2: PackedVector2Array = PackedVector2Array()
		for pv: Variant in (raw_pts as Array):
			if pv is Array and (pv as Array).size() >= 2:
				pts2.append(Vector2(float((pv as Array)[0]), float((pv as Array)[1])))
		if pts2.size() < 2:
			continue

		var tile_w: float = clampf(h_m * 2.0, 14.0, 32.0); var u_acc: float = 0.0
		var fh: float = h_m + TREELINE_SINK_M; var bh: float = h_m * 1.18 + TREELINE_SINK_M
		for i: int in range(pts2.size() - 1):
			var p0: Vector2 = pts2[i]; var p1: Vector2 = pts2[i + 1]
			var seg: Vector2 = p1 - p0; var slen: float = seg.length()
			if slen < 0.5:
				continue
			var n2: Vector2 = Vector2(-seg.y, seg.x) / slen; var n3: Vector3 = Vector3(n2.x, 0.0, n2.y)
			var b0: Vector2 = p0 + n2 * TREELINE_BACK_OFFSET_M; var b1: Vector2 = p1 + n2 * TREELINE_BACK_OFFSET_M
			var fy0: float = _sample_ground_y(dem, p0.x, p0.y) - TREELINE_SINK_M
			var fy1: float = _sample_ground_y(dem, p1.x, p1.y) - TREELINE_SINK_M
			var by0: float = _sample_ground_y(dem, b0.x, b0.y) - TREELINE_SINK_M
			var by1: float = _sample_ground_y(dem, b1.x, b1.y) - TREELINE_SINK_M
			if not use_fb:
				var u0: float = u_acc / tile_w; var u1: float = (u_acc + slen) / tile_w
				_add_curtain_quad(st, Vector3(p0.x, fy0, p0.y), Vector3(p1.x, fy1, p1.y), fh, u0, u1, 0.02, 0.98, c_f, n3, acc)
				_add_curtain_quad(st, Vector3(b0.x, by0, b0.y), Vector3(b1.x, by1, b1.y), bh, u0 + 0.37, u1 + 0.37, 0.02, 0.98, c_b, n3, acc)
				if slen >= 16.0:
					_add_curtain_quad(st, Vector3(p0.x, fy0, p0.y), Vector3(b1.x, by1, b1.y), h_m * 1.08 + TREELINE_SINK_M, u0 + 0.19, u1 + 0.19, 0.02, 0.98, c_b, Vector3(-(b1.y - p0.y), 0.0, b1.x - p0.x).normalized(), acc)
			else:
				var cards: int = clampi(int(round(slen / maxf(h_m * 1.15, 9.0))), 1, 16)
				for ci: int in range(cards):
					var t0: float = float(ci) / float(cards); var t1: float = float(ci + 1) / float(cards)
					var fp0: Vector2 = p0.lerp(p1, t0); var fp1: Vector2 = p0.lerp(p1, t1)
					var bp0: Vector2 = b0.lerp(b1, t0); var bp1: Vector2 = b0.lerp(b1, t1)
					_add_curtain_quad(st, Vector3(fp0.x, lerpf(fy0, fy1, t0), fp0.y), Vector3(fp1.x, lerpf(fy0, fy1, t1), fp1.y), fh, 0.03, 0.47, 0.03, 0.47, c_f, n3, acc)
					_add_curtain_quad(st, Vector3(bp0.x, lerpf(by0, by1, t0), bp0.y), Vector3(bp1.x, lerpf(by0, by1, t1), bp1.y), bh, 0.53, 0.97, 0.53, 0.97, c_b, n3, acc)
			u_acc += slen
	_commit_chunks(chunks, mat_tree, "treeline_curtain", "TreelineCurtain", root, VIS_TREELINE_M, stats)

func _emit_4_walls(
	st: SurfaceTool, base_c: Vector3, rx: Vector3, rz: Vector3, hw: float, hd: float, h: float,
	floors: int, cw: int, cd: int, front_gnd: Rect2, upper_uv: Rect2, side_gnd: Rect2, col: Color, acc: Dictionary
) -> void:
	_emit_tiled_wall(st, base_c - rx * hw + rz * hd, base_c + rx * hw + rz * hd, h, rz, floors, cw, front_gnd, upper_uv, col, acc)
	_emit_tiled_wall(st, base_c + rx * hw - rz * hd, base_c - rx * hw - rz * hd, h, -rz, floors, cw, front_gnd, upper_uv, _shade_rgb(col, 0.94), acc)
	_emit_tiled_wall(st, base_c + rx * hw + rz * hd, base_c + rx * hw - rz * hd, h, rx, floors, cd, side_gnd, upper_uv, _shade_rgb(col, 0.89), acc)
	_emit_tiled_wall(st, base_c - rx * hw - rz * hd, base_c - rx * hw + rz * hd, h, -rx, floors, cd, side_gnd, upper_uv, _shade_rgb(col, 0.89), acc)

func _emit_tiled_wall(
	st: SurfaceTool, p_left: Vector3, p_right: Vector3, h: float, normal: Vector3,
	floors: int, cols: int, ground_uv: Rect2, upper_uv: Rect2, col: Color, acc: Dictionary
) -> void:
	var fh: float = h / float(floors)
	for fi: int in range(floors):
		var y0: float = float(fi) * fh; var y1: float = y0 + fh
		var r_uv: Rect2 = ground_uv if fi == 0 else upper_uv
		var v_bot: float = r_uv.position.y + r_uv.size.y; var v_top: float = r_uv.position.y
		for ci: int in range(cols):
			var t0: float = float(ci) / float(cols); var t1: float = float(ci + 1) / float(cols)
			var a: Vector3 = p_left.lerp(p_right, t0) + Vector3(0.0, y0, 0.0)
			var b: Vector3 = p_left.lerp(p_right, t1) + Vector3(0.0, y0, 0.0)
			var c: Vector3 = p_left.lerp(p_right, t1) + Vector3(0.0, y1, 0.0)
			var d: Vector3 = p_left.lerp(p_right, t0) + Vector3(0.0, y1, 0.0)
			_Mesher.add_quad_oriented(st, a, b, c, d, Vector2(r_uv.position.x, v_bot), Vector2(r_uv.position.x + r_uv.size.x, v_bot), Vector2(r_uv.position.x + r_uv.size.x, v_top), Vector2(r_uv.position.x, v_top), col, col, col, col, normal)
			_expand_quad_acc(acc, a, b, c, d)

func _emit_gable_roof(
	st: SurfaceTool, top_c: Vector3, rx: Vector3, rz: Vector3, hw: float, hd: float,
	ridge_h: float, roof_uv: Rect2, roof_col: Color, gable_col: Color, acc: Dictionary
) -> void:
	var fl: Vector3 = top_c - rx * hw + rz * hd; var fr: Vector3 = top_c + rx * hw + rz * hd
	var br: Vector3 = top_c + rx * hw - rz * hd; var bl: Vector3 = top_c - rx * hw - rz * hd
	if hw >= hd:
		var rl: Vector3 = top_c - rx * hw + Vector3(0.0, ridge_h, 0.0); var rr: Vector3 = top_c + rx * hw + Vector3(0.0, ridge_h, 0.0)
		_add_rect_quad(st, fl, fr, rr, rl, roof_uv, roof_col, (rz * ridge_h + Vector3.UP * hd).normalized(), acc)
		_add_rect_quad(st, br, bl, rl, rr, roof_uv, _shade_rgb(roof_col, 0.92), (-rz * ridge_h + Vector3.UP * hd).normalized(), acc)
		_add_tri_uv(st, bl, fl, rl, UV_CONCRETE_SIDE, gable_col, -rx, acc)
		_add_tri_uv(st, fr, br, rr, UV_CONCRETE_SIDE, gable_col, rx, acc)
	else:
		var rf: Vector3 = top_c + rz * hd + Vector3(0.0, ridge_h, 0.0); var rb: Vector3 = top_c - rz * hd + Vector3(0.0, ridge_h, 0.0)
		_add_rect_quad(st, bl, fl, rf, rb, roof_uv, roof_col, (-rx * ridge_h + Vector3.UP * hw).normalized(), acc)
		_add_rect_quad(st, fr, br, rb, rf, roof_uv, _shade_rgb(roof_col, 0.92), (rx * ridge_h + Vector3.UP * hw).normalized(), acc)
		_add_tri_uv(st, fl, fr, rf, UV_CONCRETE_SIDE, gable_col, rz, acc)
		_add_tri_uv(st, br, bl, rb, UV_CONCRETE_SIDE, gable_col, -rz, acc)

func _emit_flat_roof_with_parapet(
	st: SurfaceTool, top_c: Vector3, rx: Vector3, rz: Vector3, hw: float, hd: float,
	parapet_h: float, roof_uv: Rect2, col: Color, acc: Dictionary
) -> void:
	var p_top: Vector3 = top_c + Vector3(0.0, parapet_h, 0.0)
	_add_rect_quad(st, p_top - rx * hw - rz * hd, p_top - rx * hw + rz * hd, p_top + rx * hw + rz * hd, p_top + rx * hw - rz * hd, roof_uv, col, Vector3.UP, acc)
	var pc: Color = _shade_rgb(col, 0.92); var pc2: Color = _shade_rgb(col, 0.86)
	_add_rect_quad(st, top_c - rx * hw + rz * hd, top_c + rx * hw + rz * hd, p_top + rx * hw + rz * hd, p_top - rx * hw + rz * hd, roof_uv, pc, rz, acc)
	_add_rect_quad(st, top_c + rx * hw - rz * hd, top_c - rx * hw - rz * hd, p_top - rx * hw - rz * hd, p_top + rx * hw - rz * hd, roof_uv, pc, -rz, acc)
	_add_rect_quad(st, top_c + rx * hw + rz * hd, top_c + rx * hw - rz * hd, p_top + rx * hw - rz * hd, p_top + rx * hw + rz * hd, roof_uv, pc2, rx, acc)
	_add_rect_quad(st, top_c - rx * hw - rz * hd, top_c - rx * hw + rz * hd, p_top - rx * hw + rz * hd, p_top - rx * hw - rz * hd, roof_uv, pc2, -rx, acc)

func _emit_solid_box(
	st: SurfaceTool, base_c: Vector3, rx: Vector3, rz: Vector3,
	hw: float, hd: float, h: float, col: Color, uv_r: Rect2, acc: Dictionary
) -> void:
	var b0: Vector3 = base_c - rx * hw + rz * hd; var b1: Vector3 = base_c + rx * hw + rz * hd
	var b2: Vector3 = base_c + rx * hw - rz * hd; var b3: Vector3 = base_c - rx * hw - rz * hd
	var up_v: Vector3 = Vector3(0.0, h, 0.0)
	_add_rect_quad(st, b0, b1, b1 + up_v, b0 + up_v, uv_r, col, rz, acc)
	_add_rect_quad(st, b2, b3, b3 + up_v, b2 + up_v, uv_r, _shade_rgb(col, 0.92), -rz, acc)
	_add_rect_quad(st, b1, b2, b2 + up_v, b1 + up_v, uv_r, _shade_rgb(col, 0.86), rx, acc)
	_add_rect_quad(st, b3, b0, b0 + up_v, b3 + up_v, uv_r, _shade_rgb(col, 0.86), -rx, acc)
	_add_rect_quad(st, b3 + up_v, b0 + up_v, b1 + up_v, b2 + up_v, uv_r, _shade_rgb(col, 1.04), Vector3.UP, acc)

static func _add_rect_quad(st: SurfaceTool, a: Vector3, b: Vector3, c: Vector3, d: Vector3, uv_r: Rect2, col: Color, expected_n: Vector3, acc: Dictionary) -> void:
	var u0: float = uv_r.position.x; var u1: float = uv_r.position.x + uv_r.size.x
	var vt: float = uv_r.position.y; var vb: float = uv_r.position.y + uv_r.size.y
	_Mesher.add_quad_oriented(st, a, b, c, d, Vector2(u0, vb), Vector2(u1, vb), Vector2(u1, vt), Vector2(u0, vt), col, col, col, col, expected_n)
	_expand_quad_acc(acc, a, b, c, d)

static func _add_tri_uv(st: SurfaceTool, a: Vector3, b: Vector3, c: Vector3, uv_r: Rect2, col: Color, expected_n: Vector3, acc: Dictionary) -> void:
	var ua: Vector2 = Vector2(uv_r.position.x, uv_r.position.y + uv_r.size.y)
	var ub: Vector2 = Vector2(uv_r.position.x + uv_r.size.x, uv_r.position.y + uv_r.size.y)
	var uc: Vector2 = Vector2(uv_r.position.x + uv_r.size.x * 0.5, uv_r.position.y)
	if (a - c).cross(a - b).dot(expected_n) >= 0.0:
		_Mesher.push_tri_st(st, a, b, c, ua, ub, uc, col, col, col)
	else:
		_Mesher.push_tri_st(st, a, c, b, ua, uc, ub, col, col, col)
	_expand_pt_acc(acc, a); _expand_pt_acc(acc, b); _expand_pt_acc(acc, c)
	acc["tris"] = int(acc["tris"]) + 1

static func _add_curtain_quad(st: SurfaceTool, p0: Vector3, p1: Vector3, h: float, u0: float, u1: float, vt: float, vb: float, col: Color, n3: Vector3, acc: Dictionary) -> void:
	var t0: Vector3 = p0 + Vector3(0.0, h, 0.0); var t1: Vector3 = p1 + Vector3(0.0, h, 0.0)
	_Mesher.add_quad_oriented(st, p0, p1, t1, t0, Vector2(u0, vb), Vector2(u1, vb), Vector2(u1, vt), Vector2(u0, vt), col, col, col, col, n3)
	_expand_quad_acc(acc, p0, p1, t1, t0)

static func _expand_quad_acc(acc: Dictionary, a: Vector3, b: Vector3, c: Vector3, d: Vector3) -> void:
	_expand_pt_acc(acc, a); _expand_pt_acc(acc, b); _expand_pt_acc(acc, c); _expand_pt_acc(acc, d)
	acc["tris"] = int(acc["tris"]) + 2

static func _expand_pt_acc(acc: Dictionary, p: Vector3) -> void:
	acc["aabb"] = AABB(p, Vector3.ZERO) if not bool(acc["has_aabb"]) else (acc["aabb"] as AABB).expand(p)
	acc["has_aabb"] = true

static func _commit_chunks(chunks: Dictionary, mat: Material, mat_key: String, prefix: String, parent: Node3D, vis_range: float, stats: Dictionary) -> void:
	var keys: Array = chunks.keys(); keys.sort()
	for kv: Variant in keys:
		var cname: String = ("%s_c%d" % [prefix, int(kv)]) if typeof(kv) == TYPE_INT else ("%s_%s" % [prefix, str(kv)])
		_Mesher.commit_mesh_instance(chunks[kv] as SurfaceTool, mat, mat_key, cname, parent, vis_range, GeometryInstance3D.SHADOW_CASTING_SETTING_OFF, false, stats)

static func _get_st(chunks: Dictionary, key: Variant) -> SurfaceTool:
	if not chunks.has(key):
		var st: SurfaceTool = SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
		chunks[key] = st
	return chunks[key] as SurfaceTool

static func _sample_ground_y(dem: RefCounted, x: float, z: float) -> float:
	return float(dem.call("sample_ground_y", x, z)) if (dem != null and dem.has_method("sample_ground_y")) else 0.0

static func _facade_tint(seed_i: int) -> Color:
	return FACADE_TINTS[posmod(seed_i, FACADE_TINTS.size())]

static func _shade_rgb(col: Color, mult: float) -> Color:
	return Color(clampf(col.r * mult, 0.0, 1.0), clampf(col.g * mult, 0.0, 1.0), clampf(col.b * mult, 0.0, 1.0), 1.0)

static func _make_building_mat(alb: Texture2D, emis: Texture2D, emis_energy: float) -> StandardMaterial3D:
	var m: StandardMaterial3D = _make_flat_mat(alb, Color.WHITE, 0.84, 0.04)
	if alb != null and emis != null:
		m.emission_enabled = true; m.emission = Color(1.0, 0.94, 0.82, 1.0)
		m.emission_operator = BaseMaterial3D.EMISSION_OP_MULTIPLY
		m.emission_texture = emis; m.emission_energy_multiplier = emis_energy
	return m

static func _make_flat_mat(alb: Texture2D, col: Color, rough: float, metal: float) -> StandardMaterial3D:
	var m: StandardMaterial3D = StandardMaterial3D.new()
	m.vertex_color_use_as_albedo = true; m.albedo_color = col; m.roughness = rough; m.metallic = metal
	if alb != null:
		m.albedo_texture = alb
	return m

static func _make_treeline_mat(tex: Texture2D) -> StandardMaterial3D:
	var m: StandardMaterial3D = StandardMaterial3D.new()
	m.albedo_color = Color(0.84, 0.96, 0.78, 1.0) if tex != null else Color(0.18, 0.42, 0.16, 1.0)
	m.roughness = 0.86; m.metallic = 0.0; m.cull_mode = BaseMaterial3D.CULL_DISABLED
	if tex != null:
		m.albedo_texture = tex; m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR; m.alpha_scissor_threshold = 0.25
	return m

static func _load_tex(path: String) -> Texture2D:
	var r: Resource = ResourceLoader.load(path) if ResourceLoader.exists(path) else null
	return r as Texture2D if r is Texture2D else null
