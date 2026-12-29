extends RefCounted

# Street-View Detail Mesher for Real-World Map Engine v2 (v0.2.1 Stage 3 — ADR-0008 Rev 5.1).
# Builds 4 lightweight 2D-tiled (160 m) subsystems under "StreetDetailLayers"
# (SHADOW_CASTING_SETTING_OFF, vis_fails == 0, 0 orphan leaks):
#   (A) overhead_wires  : 4-seg parabolic catenary spans (3 MV power + thick VN telecom bundles, vis 225 m)
#   (B) fences          : 10 PBR styles (Stg1 + Stg2 + Stg3 accordion_white/iron_pillar, vis 250 m)
#   (C) retaining_walls : Precast MSE concrete retaining walls (vn_transit_arch BR) + parapet & rail (vis 280 m)
#   (D) road_details    : QCVN lane_arrows, yellow box_junctions, bay_markings & storm_grates (vis 230 m)

const _GC := preload("res://core/GameConstants.gd"); const _Mesher := preload("res://world/road/RoadSurfaceMesher.gd"); const _Mats := preload("res://world/road/RoadMaterialsFactory.gd")
const _Sanitizer := preload("res://world/map/SectorAssetSanitizer.gd"); const _Batcher := preload("res://world/map/SectorAssetBatcher.gd")

const TEX_ROOF_ALB: String = "res://assets/world_vn/textures/vn_materials_roof_albedo.jpg"; const TEX_ROOF_NRM: String = "res://assets/world_vn/textures/vn_materials_roof_normal.png"; const TEX_ROOF_ORM: String = "res://assets/world_vn/textures/vn_materials_roof_orm.png"
const TEX_ARCH_ALB: String = "res://assets/world_vn/textures/vn_transit_arch_albedo.jpg"; const TEX_ARCH_NRM: String = "res://assets/world_vn/textures/vn_transit_arch_normal.png"; const TEX_ARCH_ORM: String = "res://assets/world_vn/textures/vn_transit_arch_orm.png"
const TEX_IND_ALB: String = "res://assets/world_vn/textures/vn_km02_industrial_albedo.jpg"; const TEX_IND_NRM: String = "res://assets/world_vn/textures/vn_km02_industrial_normal.png"; const TEX_IND_ORM: String = "res://assets/world_vn/textures/vn_km02_industrial_orm.png"
const TEX_SIGNS_ALB: String = "res://assets/world_vn/textures/vn_km02_signs_props_albedo.jpg"
const TEX_TV_ALB: String = "res://assets/world_vn/textures/vn_km03_tanvan_urban_albedo.jpg"; const TEX_TV_NRM: String = "res://assets/world_vn/textures/vn_km03_tanvan_urban_normal.png"; const TEX_TV_ORM: String = "res://assets/world_vn/textures/vn_km03_tanvan_urban_orm.png"

# Godot top-down UV rects (v=0 top, v=1 bottom) on vn_materials_roof, vn_transit_arch, vn_km02_* & vn_km03_tanvan_urban
const UV_PLASTER: Rect2 = Rect2(0.015, 0.015, 0.470, 0.470); const UV_METRO_GREEN: Rect2 = Rect2(0.015, 0.515, 0.220, 0.470)
const UV_YARD_ZINC: Rect2 = Rect2(0.265, 0.515, 0.220, 0.470); const UV_CONCRETE: Rect2 = Rect2(0.515, 0.515, 0.470, 0.220)
const UV_HOSPITAL_BLUE: Rect2 = Rect2(0.515, 0.765, 0.470, 0.220); const UV_MSE_CAP: Rect2 = Rect2(0.520, 0.515, 0.460, 0.070); const UV_MSE_RAIL: Rect2 = Rect2(0.260, 0.520, 0.220, 0.200)
const UV_IND_WHITE: Rect2 = Rect2(0.515, 0.008, 0.470, 0.080); const UV_IND_CONC: Rect2 = Rect2(0.080, 0.460, 0.400, 0.030); const UV_IND_BLUE: Rect2 = Rect2(0.515, 0.298, 0.470, 0.036)
const UV_BLUE_GRILLE: Rect2 = Rect2(0.515, 0.808, 0.470, 0.082); const UV_PICKET_GREEN: Rect2 = Rect2(0.515, 0.908, 0.470, 0.082); const UV_CHEVRON: Rect2 = Rect2(0.756, 0.818, 0.238, 0.176)
const UV_ACCORDION_WHITE: Rect2 = Rect2(0.512, 0.506, 0.476, 0.154); const UV_IRON_PILLAR: Rect2 = Rect2(0.512, 0.693, 0.476, 0.110); const UV_TV_CONC: Rect2 = Rect2(0.515, 0.671, 0.470, 0.016)

const TILE_SIZE_M: float = 160.0; const WIRE_SEGMENTS: int = 4
const VIS_WIRES_M: float = 225.0; const VIS_FENCES_M: float = 250.0; const VIS_RETAINING_M: float = 280.0; const VIS_ROAD_DETAILS_M: float = 230.0
const ROAD_DETAIL_LIFT_M: float = 0.025; const FENCE_SINK_M: float = 0.25; const FENCE_PANEL_M: float = 4.5; const MSE_SINK_M: float = 0.45; const MSE_BAY_M: float = 5.0

const COL_TELECOM: Color = Color(0.07, 0.075, 0.085, 1.0); const COL_POWER: Color = Color(0.14, 0.15, 0.17, 1.0)
const COL_PAINT_WHITE: Color = Color(0.94, 0.94, 0.91, 1.0); const COL_PAINT_YELLOW: Color = Color(0.98, 0.78, 0.10, 1.0)
const COL_GRATE_FRAME: Color = Color(0.30, 0.31, 0.33, 1.0); const COL_GRATE_SUMP: Color = Color(0.05, 0.055, 0.06, 1.0); const COL_GRATE_BAR: Color = Color(0.19, 0.21, 0.23, 1.0)

func clear() -> void: pass

func build_street_details(parent: Node3D, _sector_id: String, sector_data: Dictionary, dem_mesher: RefCounted, _road_mats: RefCounted, stats: Dictionary) -> AABB:
	var root: Node3D = Node3D.new(); root.name = "StreetDetailLayers"; parent.add_child(root)
	if not stats.has("estimated_world_draw_calls"): stats["estimated_world_draw_calls"] = 0
	var acc: Dictionary = {"aabb": AABB(), "has_aabb": false, "tris": 0}
	_build_overhead_wires(root, sector_data, dem_mesher, acc, stats)
	_build_fences(root, sector_data, dem_mesher, acc, stats)
	_build_retaining_walls(root, sector_data, dem_mesher, acc, stats)
	_build_road_details(root, sector_data, dem_mesher, acc, stats)
	stats["street_detail_triangles"] = int(stats.get("street_detail_triangles", 0)) + int(acc["tris"])
	return (acc["aabb"] as AABB) if bool(acc["has_aabb"]) else AABB()

# (A) Overhead VN Medium-Voltage Power Lines & Sagging Black Telecom Bundles
func _build_overhead_wires(root: Node3D, sector_data: Dictionary, dem: RefCounted, acc: Dictionary, stats: Dictionary) -> void:
	var raw_wires: Variant = sector_data.get("overhead_wires", [])
	if not (raw_wires is Array) or (raw_wires as Array).is_empty(): return
	var paved_lots: Array = _Batcher._parse_paved_lots(sector_data, dem) if dem != null else []
	var chunks: Dictionary = {}
	for wv: Variant in (raw_wires as Array):
		if not (wv is Dictionary): continue
		var d: Dictionary = wv as Dictionary
		var p0: Vector3 = _parse_vec3(d.get("p0", null), Vector3(INF, 0.0, 0.0)); var p1: Vector3 = _parse_vec3(d.get("p1", null), Vector3(INF, 0.0, 0.0))
		if not p0.is_finite() or not p1.is_finite(): continue
		var horiz: Vector3 = Vector3(p1.x - p0.x, 0.0, p1.z - p0.z)
		if horiz.length_squared() < 0.25: continue
		var fwd: Vector3 = horiz.normalized(); var perp: Vector3 = Vector3(-fwd.z, 0.0, fwd.x).normalized()
		var st: SurfaceTool = _get_st(chunks, _tile_key(0.5 * (p0.x + p1.x), 0.5 * (p0.z + p1.z)))
		var mode: String = str(d.get("mode", "")).strip_edges().to_lower(); var is_bundle: bool = bool(d.get("bundle", true))
		var has_upper: bool = bool(d.get("upper_lines", false)); var sag_in: float = maxf(0.05, float(d.get("sag_m", 0.68)))
		if mode == "pole_span" or (mode.is_empty() and is_bundle):
			var from_base: bool = (mode == "pole_span")
			if not from_base:
				var gy0: float = _sample_ground_y(dem, p0.x, p0.z); from_base = (dem == null or absf(p0.y - gy0) <= 2.5)
			if from_base and dem != null:
				p0.y = _Sanitizer.resolve_snapped_ground_y(p0.x, p0.z, dem, paved_lots, p0.y)
				p1.y = _Sanitizer.resolve_snapped_ground_y(p1.x, p1.z, dem, paved_lots, p1.y)
			var dy_up: float = 8.35 if from_base else 2.30; var dy_tel: float = 6.05 if from_base else 0.0; var dy_low: float = 5.75 if from_base else -0.30
			for lat: float in [-0.82, 0.0, 0.82]:
				var off_u: Vector3 = perp * lat + Vector3(0.0, dy_up, 0.0)
				_emit_catenary(st, p0 + off_u, p1 + off_u, clampf(sag_in * 0.62, 0.18, 0.85), 0.052, COL_POWER, perp, acc)
			_emit_catenary(st, p0 + Vector3(0.0, dy_tel, 0.0), p1 + Vector3(0.0, dy_tel, 0.0), clampf(sag_in, 0.25, 1.25), 0.115, COL_TELECOM, perp, acc)
			_emit_catenary(st, p0 + Vector3(0.0, dy_low, 0.0), p1 + Vector3(0.0, dy_low, 0.0), clampf(sag_in * 1.15, 0.30, 1.40), 0.075, COL_TELECOM, perp, acc)
		else:
			_emit_catenary(st, p0, p1, sag_in, 0.115 if is_bundle else 0.055, COL_TELECOM if is_bundle else COL_POWER, perp, acc)
			if has_upper:
				var up_sag: float = clampf(sag_in * 0.62, 0.22, 0.85)
				for lat: float in [-0.80, 0.0, 0.80]:
					var off: Vector3 = perp * lat + Vector3(0.0, 2.30, 0.0)
					_emit_catenary(st, p0 + off, p1 + off, up_sag, 0.052, COL_POWER, perp, acc)
	var mat_wire: StandardMaterial3D = _Mats.make_simple_mat(Color.WHITE, 0.76, 0.18, true)
	_commit_chunks(chunks, mat_wire, "street_wires", "OverheadWires", root, VIS_WIRES_M, false, stats, _GC.VISUAL_LAYER_WORLD_DETAIL)

func _emit_catenary(st: SurfaceTool, a: Vector3, b: Vector3, sag: float, width_m: float, col: Color, perp: Vector3, acc: Dictionary) -> void:
	var hw: float = width_m * 0.5; var up_v: Vector3 = Vector3.UP * hw; var side_v: Vector3 = perp * hw; var prev: Vector3 = a
	for k: int in range(1, WIRE_SEGMENTS + 1):
		var t: float = float(k) / float(WIRE_SEGMENTS)
		var cur: Vector3 = a.lerp(b, t) - Vector3(0.0, 4.0 * sag * t * (1.0 - t), 0.0)
		_add_flat_quad(st, prev - up_v, cur - up_v, cur + up_v, prev + up_v, col, perp, acc)
		_add_flat_quad(st, prev - side_v, cur - side_v, cur + side_v, prev + side_v, col, Vector3.UP, acc)
		prev = cur

# (B) Real PBR Corrugated & Architectural Perimeter Fences (10 Styles: Stage 1 + Stage 2 + Stage 3)
func _build_fences(root: Node3D, sector_data: Dictionary, dem: RefCounted, acc: Dictionary, stats: Dictionary) -> void:
	var raw_fences: Variant = sector_data.get("fences", [])
	if not (raw_fences is Array) or (raw_fences as Array).is_empty(): return
	var chunks: Dictionary = {}; var ind_chunks: Dictionary = {}; var chev_chunks: Dictionary = {}; var tv_chunks: Dictionary = {}
	var col_fences: PackedVector3Array = PackedVector3Array()
	var has_ind: bool = ResourceLoader.exists(TEX_IND_ALB, "Texture2D"); var has_sgn: bool = ResourceLoader.exists(TEX_SIGNS_ALB, "Texture2D"); var has_tv: bool = ResourceLoader.exists(TEX_TV_ALB, "Texture2D")
	for fv: Variant in (raw_fences as Array):
		if not (fv is Dictionary): continue
		var d: Dictionary = fv as Dictionary; var pts2: PackedVector2Array = _parse_points_xz(d.get("points_xz", d.get("pts", [])))
		if pts2.size() < 2: continue
		var kind: String = str(d.get("kind", "bxmd_fence")).strip_edges().to_lower()
		var is_km02: bool = (kind == "blue_grille" or kind == "picket_green" or kind == "white_precast" or kind == "chevron_hoarding")
		var is_km03: bool = (kind == "accordion_white" or kind == "iron_pillar")
		var def_h: float = 2.60 if kind == "chevron_hoarding" else (2.50 if kind == "white_precast" else (2.40 if (kind == "yard_zinc" or kind == "industrial_wall" or kind == "hospital_blue" or kind == "blue_grille") else (2.30 if kind == "iron_pillar" else (2.15 if (kind == "picket_green" or kind == "accordion_white") else (2.20 if kind == "metro_green" else (1.85 if kind == "residential_wall" else 2.25))))))
		var h_m: float = clampf(float(d.get("height_m", def_h)), 0.80, 5.0); var collidable: bool = bool(d.get("collidable", true))
		var has_y_ovr: bool = d.has("y_override"); var y_ovr: float = float(d.get("y_override", 0.0))
		var post_step: float = 5.0 if (kind == "yard_zinc" or kind == "industrial_wall") else (4.5 if (kind == "hospital_blue" or kind == "white_precast") else (4.2 if kind == "iron_pillar" else (3.8 if kind == "accordion_white" else (3.6 if kind == "picket_green" else (3.5 if kind == "residential_wall" else 4.0)))))
		var next_post_d: float = 0.0; var dist_acc: float = 0.0
		var target_chunks: Dictionary = tv_chunks if is_km03 else (ind_chunks if is_km02 else chunks)
		for si: int in range(pts2.size() - 1):
			var p0_2: Vector2 = pts2[si]; var p1_2: Vector2 = pts2[si + 1]; var seg_len: float = p0_2.distance_to(p1_2)
			if seg_len < 0.25: continue
			var n_sub: int = maxi(1, int(ceil(seg_len / FENCE_PANEL_M))); var dir2: Vector2 = (p1_2 - p0_2) / seg_len
			var fwd: Vector3 = Vector3(dir2.x, 0.0, dir2.y); var perp: Vector3 = Vector3(-dir2.y, 0.0, dir2.x)
			for k: int in range(n_sub):
				var a2: Vector2 = p0_2.lerp(p1_2, float(k) / float(n_sub)); var b2: Vector2 = p0_2.lerp(p1_2, float(k + 1) / float(n_sub))
				var sub_len: float = a2.distance_to(b2); var tk: String = _tile_key(0.5 * (a2.x + b2.x), 0.5 * (a2.y + b2.y))
				var pa: Vector3 = Vector3(a2.x, y_ovr if has_y_ovr else _sample_ground_y(dem, a2.x, a2.y), a2.y)
				var pb: Vector3 = Vector3(b2.x, y_ovr if has_y_ovr else _sample_ground_y(dem, b2.x, b2.y), b2.y)
				var st: SurfaceTool = _get_st(target_chunks, tk)
				var st_ch: SurfaceTool = _get_st(chev_chunks, tk) if kind == "chevron_hoarding" else null
				_emit_fence_span(st, st_ch, pa, pb, perp, fwd, sub_len, kind, h_m, has_ind, has_sgn, has_tv, acc)
				while next_post_d <= dist_acc + sub_len + 0.05:
					var pt_t: float = clampf((next_post_d - dist_acc) / maxf(sub_len, 0.001), 0.0, 1.0)
					_emit_fence_post(st, pa.lerp(pb, pt_t), perp, fwd, kind, h_m, has_ind, acc)
					next_post_d += post_step
				if collidable: _append_fence_collision(col_fences, pa, pb, perp, h_m)
				dist_acc += sub_len
		var last2: Vector2 = pts2[pts2.size() - 1]; var end_dir: Vector2 = (last2 - pts2[pts2.size() - 2]).normalized()
		var end_y: float = y_ovr if has_y_ovr else _sample_ground_y(dem, last2.x, last2.y)
		_emit_fence_post(_get_st(target_chunks, _tile_key(last2.x, last2.y)), Vector3(last2.x, end_y, last2.y), Vector3(-end_dir.y, 0.0, end_dir.x), Vector3(end_dir.x, 0.0, end_dir.y), kind, h_m, has_ind, acc)
	if not chunks.is_empty():
		var mat_fence: StandardMaterial3D = _make_pbr_atlas_mat(TEX_ROOF_ALB, TEX_ROOF_NRM, TEX_ROOF_ORM, 0.72, 0.16, 0.85)
		_commit_chunks(chunks, mat_fence, "street_fences", "StreetFences", root, VIS_FENCES_M, mat_fence.normal_enabled, stats, _GC.VISUAL_LAYER_WORLD_DETAIL)
	if not ind_chunks.is_empty():
		var mat_ind: StandardMaterial3D = _make_pbr_atlas_mat(TEX_IND_ALB, TEX_IND_NRM, TEX_IND_ORM, 0.66, 0.24, 0.85)
		_commit_chunks(ind_chunks, mat_ind, "street_fences_km02", "StreetFencesKm02", root, VIS_FENCES_M, mat_ind.normal_enabled, stats, _GC.VISUAL_LAYER_WORLD_DETAIL)
	if not chev_chunks.is_empty():
		var mat_chev: StandardMaterial3D = _make_pbr_atlas_mat(TEX_SIGNS_ALB, "", "", 0.62, 0.14, 0.0)
		_commit_chunks(chev_chunks, mat_chev, "street_fences_chev", "StreetFencesChevron", root, VIS_FENCES_M, false, stats, _GC.VISUAL_LAYER_WORLD_DETAIL)
	if not tv_chunks.is_empty():
		var mat_tv: StandardMaterial3D = _make_pbr_atlas_mat(TEX_TV_ALB, TEX_TV_NRM, TEX_TV_ORM, 0.68, 0.20, 0.85)
		_commit_chunks(tv_chunks, mat_tv, "street_fences_km03", "StreetFencesKm03", root, VIS_FENCES_M, mat_tv.normal_enabled, stats, _GC.VISUAL_LAYER_WORLD_DETAIL)
	if col_fences.size() >= 3: _Mesher.add_concave_collision_body(root, "StreetFenceCollision", col_fences, _GC.LAYER_STATIC_PROPS)

func _emit_fence_span(st: SurfaceTool, st_ch: SurfaceTool, pa: Vector3, pb: Vector3, perp: Vector3, fwd: Vector3, seg_len: float, kind: String, h_m: float, has_ind: bool, has_sgn: bool, has_tv: bool, acc: Dictionary) -> void:
	var c_conc: Color = Color(0.95, 0.95, 0.94); var c_cap: Color = Color(0.90, 0.91, 0.92)
	if kind == "accordion_white":
		var ph: float = minf(0.28, h_m * 0.16); var top_r: float = maxf(ph + 0.30, h_m - 0.07)
		var cw: Color = Color(1.0, 1.0, 1.0) if has_tv else Color(0.92, 0.93, 0.94)
		_emit_uv_band(st, pa, pb, perp, -FENCE_SINK_M, ph, 0.10, UV_TV_CONC, c_conc, c_cap, acc)
		_emit_uv_band(st, pa, pb, perp, ph, top_r, 0.045, UV_ACCORDION_WHITE, cw, _shade(cw, 0.92), acc)
		_emit_uv_band(st, pa, pb, perp, top_r, h_m, 0.06, UV_TV_CONC, cw, cw, acc)
	elif kind == "iron_pillar":
		var ph: float = minf(0.56, h_m * 0.27); var ci: Color = Color(1.0, 1.0, 1.0) if has_tv else Color(0.26, 0.28, 0.30)
		_emit_uv_band(st, pa, pb, perp, -FENCE_SINK_M, ph, 0.13, UV_TV_CONC, Color(0.88, 0.87, 0.84), Color(0.84, 0.83, 0.80), acc)
		_emit_uv_band(st, pa, pb, perp, ph, h_m, 0.045, UV_IRON_PILLAR, ci, _shade(ci, 0.88), acc)
	elif kind == "blue_grille":
		var ph: float = minf(0.55, h_m * 0.26); var top_r: float = maxf(ph + 0.30, h_m - 0.08)
		var cb: Color = Color(1.0, 1.0, 1.0) if has_ind else Color(0.15, 0.38, 0.78)
		_emit_uv_band(st, pa, pb, perp, -FENCE_SINK_M, ph, 0.12, UV_IND_CONC, c_conc, c_cap, acc)
		_emit_uv_band(st, pa, pb, perp, ph, top_r, 0.045, UV_BLUE_GRILLE, cb, _shade(cb, 0.90), acc)
		_emit_uv_band(st, pa, pb, perp, top_r, h_m, 0.065, UV_IND_BLUE, cb, cb, acc)
	elif kind == "picket_green":
		var ph: float = minf(0.32, h_m * 0.18); var cg: Color = Color(1.0, 1.0, 1.0) if has_ind else Color(0.54, 0.78, 0.56)
		_emit_uv_band(st, pa, pb, perp, -FENCE_SINK_M, ph, 0.10, UV_IND_CONC, c_conc, c_cap, acc)
		_emit_uv_band(st, pa, pb, perp, ph, h_m, 0.045, UV_PICKET_GREEN, cg, _shade(cg, 0.92), acc)
	elif kind == "white_precast":
		var ph: float = minf(0.45, h_m * 0.22); var top_r: float = maxf(ph + 0.35, h_m - 0.12)
		_emit_uv_band(st, pa, pb, perp, -FENCE_SINK_M, ph, 0.13, UV_IND_CONC, Color(0.92, 0.92, 0.90), c_cap, acc)
		_emit_uv_band(st, pa, pb, perp, ph, top_r, 0.11, UV_IND_WHITE, Color(0.97, 0.98, 0.98), Color(0.94, 0.95, 0.95), acc)
		_emit_uv_band(st, pa, pb, perp, top_r, h_m, 0.135, UV_IND_CONC, Color(0.95, 0.96, 0.96), Color(0.97, 0.97, 0.97), acc)
	elif kind == "chevron_hoarding":
		var ph: float = minf(0.48, h_m * 0.22); var mid_b: float = lerpf(ph, h_m, 0.66)
		var cc: Color = Color(1.0, 1.0, 1.0) if has_sgn else Color(0.95, 0.76, 0.12)
		var cb: Color = Color(1.0, 1.0, 1.0) if has_ind else Color(0.14, 0.36, 0.74)
		_emit_uv_band(st_ch if st_ch != null else st, pa, pb, perp, -FENCE_SINK_M, ph, 0.15, UV_CHEVRON, cc, _shade(cc, 0.90), acc)
		_emit_uv_band(st, pa, pb, perp, ph, mid_b, 0.06, UV_IND_WHITE, Color(0.98, 0.99, 1.0), Color(0.94, 0.95, 0.96), acc)
		_emit_uv_band(st, pa, pb, perp, mid_b, h_m, 0.065, UV_IND_BLUE, cb, _shade(cb, 0.92), acc)
	elif kind == "metro_green":
		var ph: float = minf(0.38, h_m * 0.22); var top_r: float = maxf(ph + 0.25, h_m - 0.08)
		_emit_uv_band(st, pa, pb, perp, -FENCE_SINK_M, ph, 0.11, UV_CONCRETE, c_conc, c_cap, acc)
		_emit_uv_band(st, pa, pb, perp, ph, top_r, 0.055, UV_METRO_GREEN, Color(0.98, 1.0, 0.98), Color(0.76, 0.84, 0.78), acc)
		_emit_uv_band(st, pa, pb, perp, top_r, h_m, 0.075, UV_METRO_GREEN, Color(0.84, 0.90, 0.86), Color(0.88, 0.92, 0.88), acc)
	elif kind == "hospital_blue":
		var ph: float = minf(0.55, h_m * 0.28); var top_r: float = maxf(ph + 0.25, h_m - 0.09)
		_emit_uv_band(st, pa, pb, perp, -FENCE_SINK_M, ph, 0.12, UV_CONCRETE, c_conc, c_cap, acc)
		_emit_uv_band(st, pa, pb, perp, ph, top_r, 0.055, UV_HOSPITAL_BLUE, Color(1.0, 1.0, 1.0), Color(0.84, 0.90, 0.98), acc)
		_emit_uv_band(st, pa, pb, perp, top_r, h_m, 0.08, UV_CONCRETE, c_cap, c_conc, acc)
	elif kind == "yard_zinc" or kind == "industrial_wall":
		var ph: float = minf(0.60, h_m * 0.30); var top_r: float = maxf(ph + 0.25, h_m - 0.10)
		_emit_uv_band(st, pa, pb, perp, -FENCE_SINK_M, ph, 0.13, UV_CONCRETE, c_conc, c_cap, acc)
		_emit_uv_band(st, pa, pb, perp, ph, top_r, 0.06, UV_YARD_ZINC, Color(0.97, 0.97, 0.96), Color(0.88, 0.89, 0.90), acc)
		_emit_uv_band(st, pa, pb, perp, top_r, h_m, 0.09, UV_CONCRETE, c_cap, c_conc, acc)
	elif kind == "residential_wall":
		var ph: float = minf(0.48, h_m * 0.28); var top_w: float = maxf(ph + 0.30, h_m - 0.22)
		_emit_uv_band(st, pa, pb, perp, -FENCE_SINK_M, ph, 0.13, UV_CONCRETE, Color(0.88, 0.82, 0.76), c_cap, acc)
		_emit_uv_band(st, pa, pb, perp, ph, top_w, 0.10, UV_PLASTER, Color(0.95, 0.91, 0.83), Color(0.90, 0.87, 0.80), acc)
		_emit_uv_band(st, pa, pb, perp, maxf(top_w + 0.04, h_m - 0.10), h_m, 0.045, UV_HOSPITAL_BLUE, Color(0.45, 0.50, 0.58), Color(0.50, 0.54, 0.62), acc)
	else:
		var ph: float = minf(0.65, h_m * 0.34); var r_bot: float = ph + 0.08; var r_top: float = maxf(r_bot + 0.30, h_m - 0.10); var c_navy: Color = Color(0.76, 0.84, 0.96)
		_emit_uv_band(st, pa, pb, perp, -FENCE_SINK_M, ph, 0.13, UV_CONCRETE, c_conc, c_cap, acc)
		_emit_uv_band(st, pa, pb, perp, r_bot, r_bot + 0.06, 0.045, UV_HOSPITAL_BLUE, c_navy, c_navy, acc)
		_emit_uv_band(st, pa, pb, perp, r_top, h_m, 0.055, UV_HOSPITAL_BLUE, c_navy, c_navy, acc)
		var n_pk: int = clampi(int(round(seg_len / 0.55)), 2, 10); var pk_h: float = maxf(0.25, r_top - ph)
		for pi: int in range(1, n_pk):
			_emit_uv_box(st, pa.lerp(pb, float(pi) / float(n_pk)) + Vector3(0.0, ph, 0.0), perp, fwd, 0.025, 0.025, pk_h, UV_HOSPITAL_BLUE, c_navy, acc)

func _emit_fence_post(st: SurfaceTool, base: Vector3, perp: Vector3, fwd: Vector3, kind: String, h_m: float, has_ind: bool, acc: Dictionary) -> void:
	var p_base: Vector3 = base - Vector3(0.0, FENCE_SINK_M, 0.0); var full_h: float = h_m + FENCE_SINK_M + 0.06
	if kind == "accordion_white": _emit_uv_box(st, p_base, perp, fwd, 0.09, 0.09, full_h, UV_TV_CONC, Color(0.96, 0.97, 0.98), acc)
	elif kind == "iron_pillar":
		_emit_uv_box(st, p_base, perp, fwd, 0.19, 0.19, full_h, UV_TV_CONC, Color(0.88, 0.87, 0.84), acc)
		_emit_uv_box(st, base + Vector3(0.0, h_m + 0.06, 0.0), perp, fwd, 0.23, 0.23, 0.09, UV_TV_CONC, Color(0.92, 0.91, 0.88), acc)
	elif kind == "blue_grille" or kind == "white_precast":
		var pw: float = 0.17 if kind == "blue_grille" else 0.19
		_emit_uv_box(st, p_base, perp, fwd, pw, pw, full_h, UV_IND_WHITE, Color(0.97, 0.98, 0.98), acc)
		_emit_uv_box(st, base + Vector3(0.0, h_m + 0.06, 0.0), perp, fwd, pw + 0.04, pw + 0.04, 0.09, UV_IND_CONC, Color(0.98, 0.98, 0.97), acc)
	elif kind == "picket_green":
		_emit_uv_box(st, p_base, perp, fwd, 0.10, 0.10, full_h, UV_PICKET_GREEN, Color(0.92, 0.98, 0.92) if has_ind else Color(0.46, 0.72, 0.48), acc)
	elif kind == "chevron_hoarding":
		_emit_uv_box(st, p_base, perp, fwd, 0.12, 0.12, full_h, UV_IND_WHITE, Color(0.90, 0.92, 0.95), acc)
	elif kind == "metro_green": _emit_uv_box(st, p_base, perp, fwd, 0.09, 0.09, full_h, UV_METRO_GREEN, Color(0.84, 0.90, 0.86), acc)
	elif kind == "hospital_blue" or kind == "yard_zinc" or kind == "industrial_wall": _emit_uv_box(st, p_base, perp, fwd, 0.16, 0.16, full_h, UV_CONCRETE, Color(0.92, 0.93, 0.91), acc)
	elif kind == "residential_wall": _emit_uv_box(st, p_base, perp, fwd, 0.13, 0.13, h_m + FENCE_SINK_M, UV_PLASTER, Color(0.94, 0.90, 0.82), acc)
	else:
		_emit_uv_box(st, p_base, perp, fwd, 0.17, 0.17, full_h, UV_CONCRETE, Color(0.94, 0.95, 0.93), acc)
		_emit_uv_box(st, base + Vector3(0.0, h_m + 0.06, 0.0), perp, fwd, 0.21, 0.21, 0.09, UV_CONCRETE, Color(0.98, 0.98, 0.97), acc)

# (C) Precast Curved-Relief MSE Concrete Retaining Walls (Ham chui BXMD) + Parapet Cap & Tubular Railing
func _build_retaining_walls(root: Node3D, sector_data: Dictionary, dem: RefCounted, acc: Dictionary, stats: Dictionary) -> void:
	var raw_rw: Variant = sector_data.get("retaining_walls", [])
	if not (raw_rw is Array) or (raw_rw as Array).is_empty(): return
	var chunks: Dictionary = {}; var col_walls: PackedVector3Array = PackedVector3Array()
	for wv: Variant in (raw_rw as Array):
		if not (wv is Dictionary): continue
		var d: Dictionary = wv as Dictionary; var def_h: float = clampf(float(d.get("height_m", 4.5)), 0.8, 12.0)
		var pts4: Array[Vector4] = _parse_retaining_pts(d.get("pts", d.get("points_xyz", d.get("points", []))), dem, def_h)
		if pts4.size() < 2: continue
		var ht: float = clampf(float(d.get("thickness_m", 0.6)), 0.25, 2.0) * 0.5; var has_rail: bool = bool(d.get("has_railing", true))
		var collidable: bool = bool(d.get("collidable", true)); var top_anchored: bool = (str(d.get("y_anchor", "base")).strip_edges().to_lower() == "top")
		var c_wall: Color = Color(0.97, 0.96, 0.94); var c_cap: Color = Color(0.94, 0.94, 0.92); var c_rail: Color = Color(0.76, 0.80, 0.84)
		for si: int in range(pts4.size() - 1):
			var q0: Vector4 = pts4[si]; var q1: Vector4 = pts4[si + 1]
			var seg2: Vector2 = Vector2(q1.x - q0.x, q1.z - q0.z); var seg_len: float = seg2.length()
			if seg_len < 0.25: continue
			var dir2: Vector2 = seg2 / seg_len; var fwd: Vector3 = Vector3(dir2.x, 0.0, dir2.y); var perp: Vector3 = Vector3(-dir2.y, 0.0, dir2.x)
			var n_sub: int = maxi(1, int(ceil(seg_len / MSE_BAY_M)))
			for k: int in range(n_sub):
				var a4: Vector4 = q0.lerp(q1, float(k) / float(n_sub)); var b4: Vector4 = q0.lerp(q1, float(k + 1) / float(n_sub))
				var ha: float = a4.w; var hb: float = b4.w; var h_avg: float = 0.5 * (ha + hb)
				var ya_b: float = (a4.y - ha) if top_anchored else a4.y; var yb_b: float = (b4.y - hb) if top_anchored else b4.y
				var pa0: Vector3 = Vector3(a4.x, ya_b - MSE_SINK_M, a4.z); var pb0: Vector3 = Vector3(b4.x, yb_b - MSE_SINK_M, b4.z)
				var pa1: Vector3 = Vector3(a4.x, ya_b + ha, a4.z); var pb1: Vector3 = Vector3(b4.x, yb_b + hb, b4.z)
				var st: SurfaceTool = _get_st(chunks, _tile_key(0.5 * (a4.x + b4.x), 0.5 * (a4.z + b4.z)))
				var v_bot: float = lerpf(0.515, 0.985, clampf(h_avg / 4.8, 0.30, 1.0))
				var uv_mse: Rect2 = Rect2(0.515, 0.515, 0.470, v_bot - 0.515)
				var off_w: Vector3 = perp * ht; var off_c: Vector3 = perp * (ht + 0.07); var dy_c: Vector3 = Vector3(0.0, 0.26, 0.0)
				_add_uv_quad(st, pa0 + off_w, pb0 + off_w, pb1 + off_w, pa1 + off_w, uv_mse, c_wall, perp, acc)
				_add_uv_quad(st, pb0 - off_w, pa0 - off_w, pa1 - off_w, pb1 - off_w, uv_mse, _shade(c_wall, 0.92), -perp, acc)
				_add_uv_quad(st, pa1 + off_c, pb1 + off_c, pb1 + off_c + dy_c, pa1 + off_c + dy_c, UV_MSE_CAP, c_cap, perp, acc)
				_add_uv_quad(st, pb1 - off_c, pa1 - off_c, pa1 - off_c + dy_c, pb1 - off_c + dy_c, UV_MSE_CAP, _shade(c_cap, 0.92), -perp, acc)
				_add_uv_quad(st, pa1 - off_c + dy_c, pa1 + off_c + dy_c, pb1 + off_c + dy_c, pb1 - off_c + dy_c, UV_MSE_CAP, c_cap, Vector3.UP, acc)
				if si == 0 and k == 0: _add_uv_quad(st, pa0 - off_w, pa0 + off_w, pa1 + off_w + dy_c, pa1 - off_w + dy_c, UV_MSE_CAP, c_cap, -fwd, acc)
				if si == pts4.size() - 2 and k == n_sub - 1: _add_uv_quad(st, pb0 + off_w, pb0 - off_w, pb1 - off_w + dy_c, pb1 + off_w + dy_c, UV_MSE_CAP, c_cap, fwd, acc)
				if has_rail:
					var r0: Vector3 = pa1 + dy_c; var r1: Vector3 = pb1 + dy_c
					for ry: float in [0.48, 0.96]: _emit_uv_band(st, r0, r1, perp, ry - 0.03, ry + 0.03, 0.032, UV_MSE_RAIL, c_rail, c_rail, acc)
					_emit_uv_box(st, r0, perp, fwd, 0.032, 0.032, 1.00, UV_MSE_RAIL, c_rail, acc)
					_emit_uv_box(st, r0.lerp(r1, 0.5), perp, fwd, 0.032, 0.032, 1.00, UV_MSE_RAIL, c_rail, acc)
					if si == pts4.size() - 2 and k == n_sub - 1: _emit_uv_box(st, r1, perp, fwd, 0.032, 0.032, 1.00, UV_MSE_RAIL, c_rail, acc)
				if collidable:
					_Mesher.append_collision_quad(col_walls, pa0 + off_w, pb0 + off_w, pb1 + off_w + dy_c, pa1 + off_w + dy_c, perp)
					_Mesher.append_collision_quad(col_walls, pb0 - off_w, pa0 - off_w, pa1 - off_w + dy_c, pb1 - off_w + dy_c, -perp)
	var mat_rw: StandardMaterial3D = _make_pbr_atlas_mat(TEX_ARCH_ALB, TEX_ARCH_NRM, TEX_ARCH_ORM, 0.86, 0.04, 0.90)
	_commit_chunks(chunks, mat_rw, "retaining_walls", "RetainingWalls", root, VIS_RETAINING_M, mat_rw.normal_enabled, stats)
	if col_walls.size() >= 3: _Mesher.add_concave_collision_body(root, "RetainingWallCollision", col_walls, _GC.LAYER_STATIC_PROPS)

# (D) Intersection Road Details (Lane Arrows, Box Junctions, Bus Bays, Storm Grates)
func _build_road_details(root: Node3D, sector_data: Dictionary, dem: RefCounted, acc: Dictionary, stats: Dictionary) -> void:
	var raw_rd: Variant = sector_data.get("road_details", null)
	if not (raw_rd is Dictionary) or (raw_rd as Dictionary).is_empty(): return
	var rd: Dictionary = raw_rd as Dictionary; var chunks: Dictionary = {}
	for group_key: String in ["lane_arrows", "box_junctions", "bay_markings", "storm_grates"]:
		var arr_v: Variant = rd.get(group_key, [])
		if not (arr_v is Array): continue
		for iv: Variant in (arr_v as Array):
			if not (iv is Dictionary): continue
			var d: Dictionary = iv as Dictionary; var pos: Vector3 = _resolve_detail_pos(d, dem)
			var yaw: float = float(d.get("yaw_rad", deg_to_rad(float(d.get("yaw_deg", 0.0)))))
			var rx: Vector3 = Vector3(cos(yaw), 0.0, -sin(yaw)); var fz: Vector3 = Vector3(-sin(yaw), 0.0, -cos(yaw))
			var st: SurfaceTool = _get_st(chunks, _tile_key(pos.x, pos.z))
			match group_key:
				"lane_arrows": _emit_lane_arrow(st, pos, rx, fz, str(d.get("kind", "straight")).strip_edges().to_lower(), acc)
				"box_junctions": _emit_box_junction(st, pos, rx, fz, clampf(float(d.get("w", 12.0)), 2.5, 48.0), clampf(float(d.get("l", 12.0)), 2.5, 48.0), acc)
				"bay_markings": _emit_bay_marking(st, pos, rx, fz, clampf(float(d.get("w", 4.5)), 2.5, 80.0), clampf(float(d.get("l", 14.0)), 4.0, 40.0), acc)
				"storm_grates": _emit_storm_grate(st, pos, rx, fz, acc)
	var mat_det: StandardMaterial3D = _Mats.make_simple_mat(Color.WHITE, 0.68, 0.08, false)
	_commit_chunks(chunks, mat_det, "street_road_details", "StreetRoadDetails", root, VIS_ROAD_DETAILS_M, false, stats, _GC.VISUAL_LAYER_WORLD_DETAIL)

func _emit_lane_arrow(st: SurfaceTool, c: Vector3, rx: Vector3, fz: Vector3, kind: String, acc: Dictionary) -> void:
	if kind == "right" or kind == "left":
		var s: float = 1.0 if kind == "right" else -1.0
		_add_local_rect(st, c, rx, fz, -0.46 * s, -0.10 * s, -2.25, 0.38, COL_PAINT_WHITE, acc)
		_add_local_rect(st, c, rx, fz, -0.46 * s, 0.56 * s, 0.00, 0.38, COL_PAINT_WHITE, acc)
		_add_local_tri(st, c, rx, fz, Vector2(0.56 * s, -0.32), Vector2(0.56 * s, 0.70), Vector2(1.36 * s, 0.19), COL_PAINT_WHITE, acc)
	elif kind == "straight_right" or kind == "straight_left":
		var s: float = 1.0 if kind == "straight_right" else -1.0
		_add_local_rect(st, c, rx, fz, -0.34 * s, -0.02 * s, -2.25, 0.95, COL_PAINT_WHITE, acc)
		_add_local_tri(st, c, rx, fz, Vector2(-0.72 * s, 0.95), Vector2(0.36 * s, 0.95), Vector2(-0.18 * s, 2.25), COL_PAINT_WHITE, acc)
		_add_local_rect(st, c, rx, fz, -0.02 * s, 0.62 * s, -0.55, -0.22, COL_PAINT_WHITE, acc)
		_add_local_tri(st, c, rx, fz, Vector2(0.62 * s, -0.90), Vector2(0.62 * s, 0.12), Vector2(1.32 * s, -0.39), COL_PAINT_WHITE, acc)
	else:
		_add_local_rect(st, c, rx, fz, -0.18, 0.18, -2.25, 0.90, COL_PAINT_WHITE, acc)
		_add_local_tri(st, c, rx, fz, Vector2(-0.62, 0.90), Vector2(0.62, 0.90), Vector2(0.0, 2.25), COL_PAINT_WHITE, acc)

func _emit_box_junction(st: SurfaceTool, c: Vector3, rx: Vector3, fz: Vector3, w: float, l: float, acc: Dictionary) -> void:
	var hw: float = w * 0.5; var hl: float = l * 0.5; var bw: float = 0.24
	_add_local_rect(st, c, rx, fz, -hw, hw, -hl, -hl + bw, COL_PAINT_YELLOW, acc)
	_add_local_rect(st, c, rx, fz, -hw, hw, hl - bw, hl, COL_PAINT_YELLOW, acc)
	_add_local_rect(st, c, rx, fz, -hw, -hw + bw, -hl + bw, hl - bw, COL_PAINT_YELLOW, acc)
	_add_local_rect(st, c, rx, fz, hw - bw, hw, -hl + bw, hl - bw, COL_PAINT_YELLOW, acc)
	var ihw: float = maxf(0.4, hw - bw); var ihl: float = maxf(0.4, hl - bw)
	var step: float = 2.60; var k_max: int = int(floor((ihw + ihl) / step))
	for k: int in range(-k_max, k_max + 1):
		var cv: float = float(k) * step
		var u0_p: float = maxf(-ihw, -ihl + cv); var u1_p: float = minf(ihw, ihl + cv)
		if u1_p - u0_p > 0.35: _add_local_stripe(st, c, rx, fz, Vector2(u0_p, u0_p - cv), Vector2(u1_p, u1_p - cv), 0.18, COL_PAINT_YELLOW, acc)
		var u0_m: float = maxf(-ihw, cv - ihl); var u1_m: float = minf(ihw, cv + ihl)
		if u1_m - u0_m > 0.35: _add_local_stripe(st, c, rx, fz, Vector2(u0_m, cv - u0_m), Vector2(u1_m, cv - u1_m), 0.18, COL_PAINT_YELLOW, acc)

func _emit_bay_marking(st: SurfaceTool, c: Vector3, rx: Vector3, fz: Vector3, w: float, l: float, acc: Dictionary) -> void:
	var hw: float = w * 0.5; var hl: float = l * 0.5
	if w <= 7.0:
		_add_local_rect(st, c, rx, fz, -hw, -hw + 0.20, -hl, hl, COL_PAINT_YELLOW, acc)
		_add_local_rect(st, c, rx, fz, hw - 0.20, hw, -hl, hl, COL_PAINT_YELLOW, acc)
		_add_local_rect(st, c, rx, fz, -hw, hw, hl - 0.34, hl, COL_PAINT_YELLOW, acc)
		_add_local_rect(st, c, rx, fz, -hw, hw, -hl, -hl + 0.20, COL_PAINT_WHITE, acc)
		for side: float in [-1.0, 1.0]: _add_local_rect(st, c, rx, fz, side * 1.05 - 0.08, side * 1.05 + 0.08, -hl + 1.2, hl - 1.2, COL_PAINT_WHITE, acc)
	else:
		_add_local_rect(st, c, rx, fz, -hw, hw, hl - 0.24, hl, COL_PAINT_YELLOW, acc)
		_add_local_rect(st, c, rx, fz, -hw, hw, -hl, -hl + 0.20, COL_PAINT_YELLOW, acc)
		var pitch: float = 4.60; var slant_dx: float = minf(l * 0.42, 4.2); var x_cur: float = -hw
		while x_cur <= hw + 0.1:
			var x_bot: float = clampf(x_cur, -hw, hw); var x_top: float = clampf(x_cur + slant_dx, -hw, hw)
			_add_local_stripe(st, c, rx, fz, Vector2(x_bot, -hl + 0.22), Vector2(x_top, hl - 0.26), 0.18, COL_PAINT_WHITE, acc)
			var mid_x: float = 0.5 * (x_bot + x_top)
			if mid_x + 1.4 < hw: _add_local_rect(st, c, rx, fz, mid_x + 0.6, mid_x + 1.6, hl - 0.72, hl - 0.46, COL_PAINT_YELLOW, acc)
			x_cur += pitch

func _emit_storm_grate(st: SurfaceTool, c: Vector3, rx: Vector3, fz: Vector3, acc: Dictionary) -> void:
	var c_frame: Vector3 = c - Vector3(0.0, 0.004, 0.0); var c_bars: Vector3 = c + Vector3(0.0, 0.004, 0.0)
	_add_local_rect(st, c_frame, rx, fz, -0.26, 0.26, -0.46, 0.46, COL_GRATE_FRAME, acc)
	_add_local_rect(st, c, rx, fz, -0.225, 0.225, -0.425, 0.425, COL_GRATE_SUMP, acc)
	_add_local_rect(st, c_bars, rx, fz, -0.225, 0.225, -0.425, -0.375, COL_GRATE_BAR, acc)
	_add_local_rect(st, c_bars, rx, fz, -0.225, 0.225, 0.375, 0.425, COL_GRATE_BAR, acc)
	for bi: int in range(5):
		var bx: float = lerpf(-0.18, 0.18, float(bi) / 4.0)
		_add_local_rect(st, c_bars, rx, fz, bx - 0.022, bx + 0.022, -0.38, 0.38, COL_GRATE_BAR, acc)

# Shared PBR Atlas, UV Geometry & Spatial Tiling Helpers
static func _emit_uv_band(st: SurfaceTool, pa: Vector3, pb: Vector3, perp: Vector3, y0: float, y1: float, ht: float, uv_r: Rect2, side_col: Color, top_col: Color, acc: Dictionary) -> void:
	var dy0: Vector3 = Vector3(0.0, y0, 0.0); var dy1: Vector3 = Vector3(0.0, y1, 0.0); var off: Vector3 = perp * ht
	_add_uv_quad(st, pa + off + dy0, pb + off + dy0, pb + off + dy1, pa + off + dy1, uv_r, side_col, perp, acc)
	_add_uv_quad(st, pb - off + dy0, pa - off + dy0, pa - off + dy1, pb - off + dy1, uv_r, _shade(side_col, 0.92), -perp, acc)
	_add_uv_quad(st, pa - off + dy1, pa + off + dy1, pb + off + dy1, pb - off + dy1, uv_r, top_col, Vector3.UP, acc)

static func _emit_uv_box(st: SurfaceTool, base_c: Vector3, rx: Vector3, rz: Vector3, hx: float, hz: float, h: float, uv_r: Rect2, col: Color, acc: Dictionary) -> void:
	var b0: Vector3 = base_c - rx * hx + rz * hz; var b1: Vector3 = base_c + rx * hx + rz * hz
	var b2: Vector3 = base_c + rx * hx - rz * hz; var b3: Vector3 = base_c - rx * hx - rz * hz
	var uv: Vector3 = Vector3(0.0, h, 0.0)
	_add_uv_quad(st, b0, b1, b1 + uv, b0 + uv, uv_r, col, rz, acc)
	_add_uv_quad(st, b2, b3, b3 + uv, b2 + uv, uv_r, _shade(col, 0.92), -rz, acc)
	_add_uv_quad(st, b1, b2, b2 + uv, b1 + uv, uv_r, _shade(col, 0.86), rx, acc)
	_add_uv_quad(st, b3, b0, b0 + uv, b3 + uv, uv_r, _shade(col, 0.86), -rx, acc)
	_add_uv_quad(st, b3 + uv, b0 + uv, b1 + uv, b2 + uv, uv_r, col, Vector3.UP, acc)

static func _add_uv_quad(st: SurfaceTool, a: Vector3, b: Vector3, c: Vector3, d: Vector3, uv_r: Rect2, col: Color, expected_n: Vector3, acc: Dictionary) -> void:
	var u0: float = uv_r.position.x; var u1: float = uv_r.position.x + uv_r.size.x
	var vt: float = uv_r.position.y; var vb: float = uv_r.position.y + uv_r.size.y
	_Mesher.add_quad_oriented(st, a, b, c, d, Vector2(u0, vb), Vector2(u1, vb), Vector2(u1, vt), Vector2(u0, vt), col, col, col, col, expected_n)
	_expand_pt(acc, a); _expand_pt(acc, b); _expand_pt(acc, c); _expand_pt(acc, d)
	acc["tris"] = int(acc["tris"]) + 2

static func _append_fence_collision(col_faces: PackedVector3Array, pa: Vector3, pb: Vector3, perp: Vector3, h_m: float) -> void:
	var dy0: Vector3 = Vector3(0.0, -FENCE_SINK_M, 0.0); var dy1: Vector3 = Vector3(0.0, h_m, 0.0); var off: Vector3 = perp * 0.14
	_Mesher.append_collision_quad(col_faces, pa + off + dy0, pb + off + dy0, pb + off + dy1, pa + off + dy1, perp)
	_Mesher.append_collision_quad(col_faces, pb - off + dy0, pa - off + dy0, pa - off + dy1, pb - off + dy1, -perp)

func _add_local_rect(st: SurfaceTool, c: Vector3, rx: Vector3, fz: Vector3, x0: float, x1: float, z0: float, z1: float, col: Color, acc: Dictionary) -> void:
	var xa: float = minf(x0, x1); var xb: float = maxf(x0, x1); var za: float = minf(z0, z1); var zb: float = maxf(z0, z1)
	_add_flat_quad(st, c + rx * xa + fz * za, c + rx * xb + fz * za, c + rx * xb + fz * zb, c + rx * xa + fz * zb, col, Vector3.UP, acc)

func _add_local_stripe(st: SurfaceTool, c: Vector3, rx: Vector3, fz: Vector3, p0: Vector2, p1: Vector2, width_m: float, col: Color, acc: Dictionary) -> void:
	var seg: Vector2 = p1 - p0; var slen: float = seg.length()
	if slen < 0.05: return
	var n2: Vector2 = Vector2(-seg.y, seg.x) * (width_m * 0.5 / slen)
	_add_flat_quad(st, c + rx * (p0.x - n2.x) + fz * (p0.y - n2.y), c + rx * (p1.x - n2.x) + fz * (p1.y - n2.y), c + rx * (p1.x + n2.x) + fz * (p1.y + n2.y), c + rx * (p0.x + n2.x) + fz * (p0.y + n2.y), col, Vector3.UP, acc)

func _add_local_tri(st: SurfaceTool, c: Vector3, rx: Vector3, fz: Vector3, p0: Vector2, p1: Vector2, p2: Vector2, col: Color, acc: Dictionary) -> void:
	var a: Vector3 = c + rx * p0.x + fz * p0.y; var b: Vector3 = c + rx * p1.x + fz * p1.y; var d: Vector3 = c + rx * p2.x + fz * p2.y
	_Mesher.add_tri_oriented(st, a, b, d, col, col, col, Vector3.UP)
	_expand_pt(acc, a); _expand_pt(acc, b); _expand_pt(acc, d); acc["tris"] = int(acc["tris"]) + 1

static func _add_flat_quad(st: SurfaceTool, a: Vector3, b: Vector3, c: Vector3, d: Vector3, col: Color, expected_n: Vector3, acc: Dictionary) -> void:
	_Mesher.add_quad_oriented(st, a, b, c, d, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, col, col, col, col, expected_n)
	_expand_pt(acc, a); _expand_pt(acc, b); _expand_pt(acc, c); _expand_pt(acc, d); acc["tris"] = int(acc["tris"]) + 2

static func _expand_pt(acc: Dictionary, p: Vector3) -> void:
	acc["aabb"] = AABB(p, Vector3.ZERO) if not bool(acc["has_aabb"]) else (acc["aabb"] as AABB).expand(p)
	acc["has_aabb"] = true

static func _shade(c: Color, mult: float) -> Color:
	return Color(clampf(c.r * mult, 0.0, 1.0), clampf(c.g * mult, 0.0, 1.0), clampf(c.b * mult, 0.0, 1.0), 1.0)

static func _make_pbr_atlas_mat(alb_p: String, nrm_p: String, orm_p: String, rough_fb: float, metal_fb: float, nrm_scale: float) -> StandardMaterial3D:
	var m: StandardMaterial3D = StandardMaterial3D.new()
	m.vertex_color_use_as_albedo = true; m.albedo_color = Color.WHITE
	var alb: Texture2D = _load_tex(alb_p); var nrm: Texture2D = _load_tex(nrm_p); var orm: Texture2D = _load_tex(orm_p)
	if alb != null: m.albedo_texture = alb
	if nrm != null: m.normal_enabled = true; m.normal_texture = nrm; m.normal_scale = nrm_scale
	if orm != null:
		m.ao_enabled = true; m.ao_on_uv2 = false; m.ao_texture = orm; m.ao_texture_channel = BaseMaterial3D.TEXTURE_CHANNEL_RED; m.ao_light_affect = 0.85
		m.roughness = 1.0; m.roughness_texture = orm; m.roughness_texture_channel = BaseMaterial3D.TEXTURE_CHANNEL_GREEN
		m.metallic = 1.0; m.metallic_texture = orm; m.metallic_texture_channel = BaseMaterial3D.TEXTURE_CHANNEL_BLUE
	else:
		m.roughness = rough_fb; m.metallic = metal_fb
	return m

static func _load_tex(path: String) -> Texture2D:
	if path.is_empty() or not ResourceLoader.exists(path, "Texture2D"): return null
	var r: Resource = ResourceLoader.load(path)
	return r as Texture2D if r is Texture2D else null

static func _resolve_detail_pos(d: Dictionary, dem: RefCounted) -> Vector3:
	var p: Vector3 = _parse_vec3(d.get("pos", null), Vector3(INF, 0.0, 0.0))
	if p.is_finite(): return p + Vector3(0.0, ROAD_DETAIL_LIFT_M, 0.0)
	var x: float = float(d.get("x", 0.0)); var z: float = float(d.get("z", 0.0))
	return Vector3(x, (float(d["y"]) if d.has("y") else _sample_ground_y(dem, x, z)) + ROAD_DETAIL_LIFT_M, z)

static func _parse_vec3(raw: Variant, fallback: Vector3) -> Vector3:
	if raw is Array and (raw as Array).size() >= 3:
		var a: Array = raw as Array; return Vector3(float(a[0]), float(a[1]), float(a[2]))
	return fallback

static func _parse_points_xz(raw: Variant) -> PackedVector2Array:
	var out: PackedVector2Array = PackedVector2Array()
	if not (raw is Array): return out
	for pv: Variant in (raw as Array):
		if pv is Array and (pv as Array).size() >= 2:
			var a: Array = pv as Array
			var pt: Vector2 = Vector2(float(a[0]), float(a[2])) if a.size() >= 3 else Vector2(float(a[0]), float(a[1]))
			if out.is_empty() or out[out.size() - 1].distance_squared_to(pt) > 0.0625: out.append(pt)
	return out

static func _parse_retaining_pts(raw: Variant, dem: RefCounted, def_h: float) -> Array[Vector4]:
	var out: Array[Vector4] = []
	if not (raw is Array): return out
	for pv: Variant in (raw as Array):
		if pv is Array and (pv as Array).size() >= 2:
			var a: Array = pv as Array; var x: float = float(a[0])
			var z: float = float(a[2]) if a.size() >= 3 else float(a[1])
			var y: float = float(a[1]) if a.size() >= 3 else _sample_ground_y(dem, x, z)
			var h: float = clampf(float(a[3]), 0.6, 12.0) if a.size() >= 4 else def_h
			if out.is_empty() or Vector2(out[out.size() - 1].x - x, out[out.size() - 1].z - z).length_squared() > 0.0625:
				out.append(Vector4(x, y, z, h))
	return out

static func _tile_key(x: float, z: float) -> String:
	return "t%d_%d" % [int(floor(x / TILE_SIZE_M)), int(floor(z / TILE_SIZE_M))]

static func _get_st(chunks: Dictionary, key: String) -> SurfaceTool:
	if not chunks.has(key):
		var st: SurfaceTool = SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES); chunks[key] = st
	return chunks[key] as SurfaceTool

static func _commit_chunks(chunks: Dictionary, mat: Material, mat_key: String, prefix: String, parent: Node3D, vis_range: float, with_tangents: bool, stats: Dictionary, layer_mask: int = _GC.VISUAL_LAYER_WORLD) -> void:
	var keys: Array = chunks.keys(); keys.sort()
	for kv: Variant in keys:
		var tk: String = str(kv)
		var mi: MeshInstance3D = _Mesher.commit_mesh_instance(chunks[tk] as SurfaceTool, mat, mat_key, "%s_%s" % [prefix, tk], parent, vis_range, GeometryInstance3D.SHADOW_CASTING_SETTING_OFF, with_tangents, stats)
		if mi != null and layer_mask != _GC.VISUAL_LAYER_WORLD: mi.layers = layer_mask

static func _sample_ground_y(dem: RefCounted, x: float, z: float) -> float:
	return float(dem.call("sample_ground_y", x, z)) if (dem != null and dem.has_method("sample_ground_y")) else 0.0
