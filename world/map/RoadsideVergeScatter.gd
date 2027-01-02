extends RefCounted

# Automatic Roadside Grass Tufts & Verge Weeds Scatter Module for Real-World Map Engine v2 (v0.2.10 — ADR-0008 Rev 6.2).
# Deterministically scatters organic 2-4 tuft Vietnamese verge micro-clumps (<= 3 asset types) along
# road-grass seams, brick-sidewalk outer edges, utility poles/lamps/HV pylons, and Belt-1 wall feet.
# Strict anti-intrusion filters guarantee 0 grass on carriageways, medians, sidewalks, aprons,
# paved lots, scenic roads, rivers, or neighbor sectors. Zero self-culling on Near (0.72x),
# SHADOW_CASTING_SETTING_OFF, VISUAL_LAYER_WORLD_DETAIL (0 MirrorCam cost), 0 physics colliders.

const _GC := preload("res://core/GameConstants.gd"); const _Mats := preload("res://world/road/RoadMaterialsFactory.gd")
const _RoadGraph := preload("res://world/map/RoadGraph.gd"); const _DemMesher := preload("res://world/map/DemTerrainMesher.gd")
const _Catalog := preload("res://world/map/SectorAssetCatalog.gd"); const _JunctionMesher := preload("res://world/map/RoadJunctionMesher.gd")
const _AssetBatcher := preload("res://world/map/SectorAssetBatcher.gd"); const _Underpass := preload("res://world/map/UnderpassBuilder.gd")
const _Sanitizer := preload("res://world/map/SectorAssetSanitizer.gd")

const DEFAULT_TYPES: PackedStringArray = ["grass_vn_toe3_verge_tuft_a", "grass_vn_toe3_verge_tuft_b", "shrub_vn_toe3_verge_weed_c"]
const VERGE_PALETTE: Array[Color] = [
	Color(0.66, 0.70, 0.50, 1.0), Color(0.72, 0.72, 0.48, 1.0),
	Color(0.76, 0.69, 0.50, 1.0), Color(0.60, 0.66, 0.46, 1.0), Color(0.68, 0.73, 0.52, 1.0),
]
const MAX_GROUPS: int = 3; const MIN_TINT: float = 0.44; const MAX_TINT: float = 0.88
const GROUND_EMBED_M: float = 0.09; const ROAD_CLEAR_PAD_M: float = 0.25; const WATER_CLEAR_M: float = 0.35
const BLDG_CORE_EXCL_M: float = 2.80; const SW_RADIUS_PAD_M: float = 0.80; const URBAN_LANDUSE_EDGE_PAD_M: float = 1.65; const SELF_CULL_SAFETY: float = 0.72 * 0.85

var _mesh_cache: Dictionary = {}

func clear() -> void: _mesh_cache.clear()

func build_verge_clutter(parent: Node3D, sector_id: String, sector_data: Dictionary, rg: _RoadGraph, dem: _DemMesher, _road_mats: _Mats, stats: Dictionary) -> AABB:
	clear()
	if parent == null or rg == null or dem == null: return AABB()
	var raw_cfg: Variant = sector_data.get("verge_clutter", {})
	if not (raw_cfg is Dictionary) or (raw_cfg as Dictionary).is_empty(): return AABB()
	var cfg: Dictionary = raw_cfg as Dictionary
	if not bool(cfg.get("enabled", false)): return AABB()
	var density_scale: float = clampf(float(cfg.get("density_scale", 1.0)), 0.15, 3.0)
	var vis_range_m: float = clampf(float(cfg.get("vis_range_m", 98.0)), 40.0, 220.0)
	var max_instances: int = clampi(int(cfg.get("max_instances", 900)), 0, 2500)
	if max_instances <= 0: return AABB()
	var loaded_types: Array[String] = []; var loaded_meshes: Array[Mesh] = []; var loaded_aabbs: Array[AABB] = []
	for atype: String in _parse_types(cfg.get("types", [])):
		var m: Mesh = _load_verge_mesh(atype)
		if m == null: continue
		loaded_types.append(atype); loaded_meshes.append(m)
		var ma: AABB = m.get_aabb()
		loaded_aabbs.append(ma if ma.size.length_squared() > 1e-6 else AABB(Vector3(-0.35, 0.0, -0.35), Vector3(0.70, 0.55, 0.70)))
		if loaded_types.size() >= MAX_GROUPS: break
	if loaded_types.is_empty(): return AABB()
	var filters: Dictionary = _build_filters(sector_id, sector_data, rg, dem); filters["lot_grid"] = _AssetBatcher._build_lot_tri_grid(parent)
	var rng: RandomNumberGenerator = RandomNumberGenerator.new(); rng.seed = (sector_id.hash() ^ 0x56455247) & 0x7FFFFFFF
	var clumps: Array = []
	_gather_roadside_candidates(clumps, sector_id, rg, dem, filters, density_scale, loaded_types.size(), rng)
	_gather_prop_base_candidates(clumps, sector_data, rg, dem, filters, loaded_types.size(), rng)
	_gather_building_foot_candidates(clumps, sector_data, rg, dem, filters, loaded_types.size(), rng)
	if clumps.is_empty(): return AABB()
	var cands: Array = _flatten_clumps_to_budget(clumps, max_instances, rng)
	if cands.is_empty(): return AABB()
	return _emit_multimeshes(parent, cands, loaded_types, loaded_meshes, loaded_aabbs, vis_range_m, stats)

func _gather_roadside_candidates(clumps: Array, sector_id: String, rg: _RoadGraph, dem: _DemMesher, filters: Dictionary, density_scale: float, n_types: int, rng: RandomNumberGenerator) -> void:
	var raw_edges: Dictionary = filters["raw_edges"] as Dictionary
	var step_m: float = clampf(4.6 / maxf(density_scale, 0.2), 2.4, 14.0)
	for ed: Dictionary in rg.get_sector_edges(sector_id):
		var prof: String = str(ed.get("profile", "urban_4lane"))
		if bool(ed.get("bridge", false)) or prof == "plaza_apron": continue
		var eid: String = str(ed.get("id", "")); var raw_ed: Dictionary = raw_edges.get(eid, ed) as Dictionary
		var out_sh: String = str(ed.get("outer_shoulder", raw_ed.get("outer_shoulder", "brick"))).strip_edges().to_lower()
		var sw_side: String = str(ed.get("sidewalk_side", raw_ed.get("sidewalk_side", "both"))).strip_edges().to_lower()
		var is_curb_prof: bool = (prof == "urban_4lane" or prof == "side_road" or prof == "frontage_2lane" or prof == "turnaround_loop") and out_sh != "gravel" and sw_side != "none"
		var outer_j: bool = (prof == "express_6lane") and bool(ed.get("outer_jersey", raw_ed.get("outer_jersey", true)))
		for st: Dictionary in rg.generate_edge_stations(eid, step_m):
			var p: Vector3 = st["pos"] as Vector3; var rv: Vector3 = st["right"] as Vector3; var fv: Vector3 = st["forward"] as Vector3
			var fwd2: Vector2 = Vector2(fv.x, fv.z).normalized(); var hw: float = float(st["width_m"]) * 0.5
			for side: float in [-1.0, 1.0]:
				if rng.randf() > 0.72: continue
				var side_curbed: bool = is_curb_prof and not ((sw_side == "left" and side > 0.0) or (sw_side == "right" and side < 0.0))
				var lat_lo: float = hw + 0.32; var lat_hi: float = hw + 1.25
				if side_curbed:
					var sw_edge: float = hw + (2.48 if prof == "side_road" else 3.48)
					lat_lo = sw_edge + 0.82; lat_hi = sw_edge + 1.55
				elif outer_j:
					lat_lo = hw + 1.48; lat_hi = hw + 2.25
				var wp: Vector3 = p + rv * (side * rng.randf_range(lat_lo, lat_hi)) + fv * rng.randf_range(-1.40, 1.40)
				_try_add_clump(clumps, wp.x, wp.z, rg, dem, filters, n_types, rng, fwd2, 3)


func _gather_prop_base_candidates(clumps: Array, sector_data: Dictionary, rg: _RoadGraph, dem: _DemMesher, filters: Dictionary, n_types: int, rng: RandomNumberGenerator) -> void:
	var raw_props: Variant = sector_data.get("props", [])
	if not (raw_props is Array): return
	for pv: Variant in (raw_props as Array):
		if not (pv is Dictionary): continue
		var d: Dictionary = pv as Dictionary
		var atype: String = str(d.get("asset_type", d.get("prop_type", d.get("asset", d.get("type", ""))))).to_lower()
		if not (atype.contains("utility_pole") or atype.contains("lamp_") or atype.contains("hv_lattice_pylon") or atype == "street_lamp" or atype.contains("median_lamp")): continue
		var xz: Vector2 = _resolve_item_xz(d, rg)
		if not is_finite(xz.x): continue
		var is_hv: bool = atype.contains("hv_lattice_pylon")
		var ang: float = rng.randf_range(0.0, TAU); var rad: float = rng.randf_range(2.2, 4.0) if is_hv else rng.randf_range(0.55, 1.25)
		_try_add_clump(clumps, xz.x + cos(ang) * rad, xz.y + sin(ang) * rad, rg, dem, filters, n_types, rng, Vector2.ZERO, 3 if is_hv else 2)

func _gather_building_foot_candidates(clumps: Array, sector_data: Dictionary, rg: _RoadGraph, dem: _DemMesher, filters: Dictionary, n_types: int, rng: RandomNumberGenerator) -> void:
	var raw_bldgs: Variant = sector_data.get("buildings", [])
	if not (raw_bldgs is Array): return
	for bv: Variant in (raw_bldgs as Array):
		if not (bv is Dictionary): continue
		var d: Dictionary = bv as Dictionary
		var atype: String = str(d.get("asset_type", d.get("asset", d.get("type", "")))).to_lower()
		if atype.contains("highrise") or atype.contains("belt3") or atype.contains("belt2") or atype.begins_with("kit_toe3_roof") or atype.begins_with("kit_toe3_awning") or atype.begins_with("kit_toe3_balcony"): continue
		var xz: Vector2 = _resolve_item_xz(d, rg)
		if not is_finite(xz.x): continue
		var nr: Dictionary = rg.query_nearest_drivable_surface(xz)
		if not bool(nr.get("found", false)) or float(nr.get("dist_m", INF)) > 48.0: continue
		var yaw: float = float(d["yaw_rad"]) if d.has("yaw_rad") else deg_to_rad(float(d.get("yaw_deg", 0.0)))
		var fwd2: Vector2 = Vector2(-sin(yaw), -cos(yaw)); var rgt2: Vector2 = Vector2(cos(yaw), -sin(yaw))
		var pt: Vector2 = xz + fwd2 * (rng.randf_range(3.6, 5.2) * (1.0 if rng.randf() < 0.5 else -1.0)) + rgt2 * rng.randf_range(-2.6, 2.6)
		_try_add_clump(clumps, pt.x, pt.y, rg, dem, filters, n_types, rng, rgt2, 2)


func _validate_ground_y(x: float, z: float, rg: _RoadGraph, dem: _DemMesher, filters: Dictionary) -> float:
	if not _inside_clips(x, z, filters): return INF
	var gy: float = dem.sample_ground_y(x, z)
	if not is_finite(gy) or gy <= float(filters["water_y"]) + WATER_CLEAR_M: return INF
	var pt2: Vector2 = Vector2(x, z)
	if _in_poly_list(pt2, filters["river_polys"] as Array): return INF
	var nr: Dictionary = rg.query_nearest_drivable_surface(pt2)
	if bool(nr.get("found", false)):
		if float(nr.get("dist_m", INF)) <= float(nr.get("half_w", 4.0)) + (10.0 if bool(nr.get("bridge", false)) else ROAD_CLEAR_PAD_M): return INF
	if _in_brick_sidewalk(pt2, filters["sw_segs"] as Array): return INF
	if _Underpass.pt_in_padded_trough(filters["up_troughs"] as Array, pt2, 4.0): return INF
	if _JunctionMesher.is_point_in_apron_zones(Vector3(x, gy, z), filters["apron_zones"] as Array[Dictionary], 0.8): return INF
	if _in_poly_list(pt2, filters["paved_lots"] as Array, 1.50) or _near_scenic_road(pt2, filters["scenic_segs"] as Array): return INF
	if _is_hard_landuse(pt2, filters["landuse_zones"] as Array) or _inside_bldg_core(pt2, filters["bldg_cores"] as PackedVector2Array): return INF
	var lg: Dictionary = filters.get("lot_grid", {}) as Dictionary; var wy_lim: float = float(filters["water_y"]) + WATER_CLEAR_M
	if not lg.is_empty():
		var my: float = _Sanitizer.sample_lot_tri_y(lg, x, z, gy + 0.55)
		if is_finite(my):
			if absf(my - gy) > 0.35 or my <= wy_lim: return INF
			gy = my
	var min_gy: float = gy
	for off: Vector2 in [Vector2(-0.65, -0.65), Vector2(0.65, -0.65), Vector2(-0.65, 0.65), Vector2(0.65, 0.65)]:
		var cy: float = _Sanitizer.sample_lot_tri_y(lg, x + off.x, z + off.y, gy + 1.0) if not lg.is_empty() else dem.sample_ground_y(x + off.x, z + off.y)
		if not is_finite(cy): cy = dem.sample_ground_y(x + off.x, z + off.y)
		if not is_finite(cy) or cy <= wy_lim or gy - cy > 0.45: return INF
		min_gy = minf(min_gy, cy)
	return min_gy


func _make_tuft_record(x: float, gy: float, z: float, is_anchor: bool, base_col: Color, n_types: int, rng: RandomNumberGenerator) -> Array:
	var su: float = rng.randf_range(0.65, 0.95) if is_anchor else rng.randf_range(0.50, 0.78)
	var sc: Vector3 = Vector3(su * rng.randf_range(1.20, 1.55), su * rng.randf_range(0.42, 0.68), su * rng.randf_range(1.20, 1.55)) if is_anchor else Vector3(su * rng.randf_range(1.25, 1.60), su * rng.randf_range(0.36, 0.58), su * rng.randf_range(1.25, 1.60))
	var b: Basis = Basis.IDENTITY.rotated(Vector3.UP, rng.randf_range(0.0, TAU)) * Basis.from_euler(Vector3(deg_to_rad(rng.randf_range(-4.0, 4.0)), 0.0, deg_to_rad(rng.randf_range(-4.0, 4.0))))
	var xf: Transform3D = Transform3D(b.scaled_local(sc), Vector3(x, gy - GROUND_EMBED_M, z))
	var col: Color = Color(clampf(base_col.r + rng.randf_range(-0.04, 0.04), MIN_TINT, MAX_TINT), clampf(base_col.g + rng.randf_range(-0.04, 0.04), MIN_TINT, MAX_TINT), clampf(base_col.b + rng.randf_range(-0.04, 0.04), MIN_TINT, MAX_TINT), 1.0)
	var tidx: int = rng.randi_range(0, mini(1, n_types - 1)) if (not is_anchor and n_types >= 2 and rng.randf() < 0.78) else rng.randi_range(0, n_types - 1)
	return [tidx, xf, col]


func _try_add_clump(clumps: Array, ax: float, az: float, rg: _RoadGraph, dem: _DemMesher, filters: Dictionary, n_types: int, rng: RandomNumberGenerator, fwd_xz: Vector2 = Vector2.ZERO, max_flanks: int = 3) -> void:
	var gy0: float = _validate_ground_y(ax, az, rg, dem, filters)
	if not is_finite(gy0): return
	var base_col: Color = VERGE_PALETTE[rng.randi_range(0, VERGE_PALETTE.size() - 1)]
	var clump: Array = [_make_tuft_record(ax, gy0, az, true, base_col, n_types, rng)]
	var hi_f: int = clampi(max_flanks, 1, 3)
	var n_flanks: int = rng.randi_range(mini(2, hi_f), hi_f)
	var has_axis: bool = fwd_xz.length_squared() > 0.01
	var perp_xz: Vector2 = Vector2(-fwd_xz.y, fwd_xz.x) if has_axis else Vector2.RIGHT
	for fi: int in range(n_flanks):
		var off: Vector2
		if has_axis:
			var sgn: float = 1.0 if (fi % 2 == 0) else -1.0
			var along: float = sgn * rng.randf_range(0.28, 0.85)
			off = fwd_xz * along + perp_xz * rng.randf_range(-0.24, 0.24)
		else:
			var ang: float = TAU * (float(fi) + rng.randf_range(0.18, 0.82)) / float(n_flanks)
			var rad: float = rng.randf_range(0.28, 0.80)
			off = Vector2(cos(ang) * rad, sin(ang) * rad)
		var fx: float = ax + off.x; var fz: float = az + off.y; var fgy: float = _validate_ground_y(fx, fz, rg, dem, filters)
		if is_finite(fgy): clump.append(_make_tuft_record(fx, fgy, fz, false, base_col, n_types, rng))
	clumps.append(clump)

static func _flatten_clumps_to_budget(clumps: Array, max_instances: int, rng: RandomNumberGenerator) -> Array:
	var total: int = 0
	for cv: Variant in clumps: total += (cv as Array).size()
	if total > max_instances: _shuffle_seeded(clumps, rng)
	var out: Array = []
	for cv: Variant in clumps:
		var cl: Array = cv as Array
		if out.size() + cl.size() > max_instances and not out.is_empty(): continue
		for rec: Variant in cl:
			if out.size() >= max_instances: break
			out.append(rec)
		if out.size() >= max_instances: break
	return out

func _emit_multimeshes(parent: Node3D, cands: Array, loaded_types: Array[String], loaded_meshes: Array[Mesh], loaded_aabbs: Array[AABB], vis_range_m: float, stats: Dictionary) -> AABB:
	var root: Node3D = Node3D.new(); root.name = "RoadsideVergeClutter"; parent.add_child(root)
	var max_hd: float = vis_range_m * SELF_CULL_SAFETY; var span_m: float = clampf(max_hd * 1.30, 48.0, 96.0)
	var grouped: Array = []
	for _i: int in range(loaded_types.size()): grouped.append({})
	for cv: Variant in cands:
		var rec: Array = cv as Array; var xf: Transform3D = rec[1] as Transform3D
		var chunks: Dictionary = grouped[int(rec[0])] as Dictionary
		var ck: String = "t%d_%d" % [int(floor(xf.origin.x / span_m)), int(floor(xf.origin.z / span_m))]
		if not chunks.has(ck): chunks[ck] = {"xfs": [], "cols": PackedColorArray(), "customs": PackedFloat32Array(), "has_col": true}
		var ch: Dictionary = chunks[ck] as Dictionary; (ch["xfs"] as Array).append(xf)
		var ca: PackedColorArray = ch["cols"] as PackedColorArray; ca.append(rec[2] as Color); ch["cols"] = ca

	var out_aabb: AABB = AABB(); var has_b: bool = false; var tot_inst: int = 0; var tot_mm: int = 0
	for ti: int in range(loaded_types.size()):
		var atype: String = loaded_types[ti]; var mesh: Mesh = loaded_meshes[ti]; var maabb: AABB = loaded_aabbs[ti]
		var chunks: Dictionary = grouped[ti] as Dictionary; var ckeys: Array = chunks.keys(); ckeys.sort()
		for ck_v: Variant in ckeys:
			var ck_s: String = str(ck_v); var subs: Array = _AssetBatcher._split_safe_chunk(chunks[ck_s] as Dictionary, maabb, max_hd, 0)
			for si: int in range(subs.size()):
				var ch: Dictionary = subs[si] as Dictionary; var xfs: Array = ch["xfs"] as Array; var cols: PackedColorArray = ch["cols"] as PackedColorArray; var cnt: int = xfs.size()
				if cnt <= 0: continue
				var buf: PackedFloat32Array = PackedFloat32Array(); buf.resize(cnt * 12); var waabb: AABB = _AssetBatcher._compute_chunk_aabb(xfs, maabb)
				for j: int in range(cnt):
					var xf: Transform3D = xfs[j] as Transform3D; var o: int = j * 12
					buf[o + 0] = xf.basis.x.x; buf[o + 1] = xf.basis.y.x; buf[o + 2] = xf.basis.z.x; buf[o + 3] = xf.origin.x
					buf[o + 4] = xf.basis.x.y; buf[o + 5] = xf.basis.y.y; buf[o + 6] = xf.basis.z.y; buf[o + 7] = xf.origin.y
					buf[o + 8] = xf.basis.x.z; buf[o + 9] = xf.basis.y.z; buf[o + 10] = xf.basis.z.z; buf[o + 11] = xf.origin.z
				var mm: MultiMesh = MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.use_colors = true; mm.mesh = mesh; mm.instance_count = cnt; mm.custom_aabb = waabb
				for j: int in range(cnt):
					mm.set_instance_transform(j, xfs[j] as Transform3D); mm.set_instance_color(j, cols[j])
				var mmi: MultiMeshInstance3D = MultiMeshInstance3D.new()
				mmi.name = ("MM_Verge_%s_%s" % [atype, ck_s]) if subs.size() == 1 else ("MM_Verge_%s_%s_%d" % [atype, ck_s, si])
				mmi.multimesh = mm; _Mats.configure_geometry_lod(mmi, vis_range_m, GeometryInstance3D.SHADOW_CASTING_SETTING_OFF); mmi.layers = _GC.VISUAL_LAYER_WORLD_DETAIL
				mmi.set_meta("bsvn_prop_type", atype); mmi.set_meta("bsvn_mm_buffer", buf); mmi.set_meta("bsvn_mm_aabb", waabb); mmi.set_meta("bsvn_mm_colors", cols)
				root.add_child(mmi); out_aabb = waabb if not has_b else out_aabb.merge(waabb); has_b = true; tot_inst += cnt; tot_mm += 1
				stats["estimated_world_draw_calls"] = int(stats.get("estimated_world_draw_calls", 0)) + maxi(1, mesh.get_surface_count())

	stats["verge_grass_instances"] = int(stats.get("verge_grass_instances", 0)) + tot_inst
	stats["verge_grass_multimeshes"] = int(stats.get("verge_grass_multimeshes", 0)) + tot_mm
	stats["prop_instances"] = int(stats.get("prop_instances", 0)) + tot_inst; stats["prop_multimeshes"] = int(stats.get("prop_multimeshes", 0)) + tot_mm
	return out_aabb


func _load_verge_mesh(atype: String) -> Mesh:
	if _mesh_cache.has(atype): return _mesh_cache[atype] as Mesh
	var glb_path: String = str(_Catalog.get_asset_catalog().get(atype, "")).strip_edges()
	if glb_path.is_empty() or not ResourceLoader.exists(glb_path): return null
	var packed: Resource = ResourceLoader.load(glb_path)
	if not (packed is PackedScene): return null
	var inst: Node = (packed as PackedScene).instantiate()
	if inst == null: return null
	var sts: Dictionary = {}; var mats: Dictionary = {}; var keys: Array[String] = []
	_collect_foliage_surfaces(inst, Transform3D.IDENTITY, sts, mats, keys)
	var out: ArrayMesh = ArrayMesh.new()
	for k: String in keys:
		var st: SurfaceTool = sts[k] as SurfaceTool; st.index(); var idx: int = out.get_surface_count(); st.commit(out)
		if out.get_surface_count() > idx and mats[k] != null: out.surface_set_material(idx, mats[k] as Material)
	inst.free()
	if out.get_surface_count() <= 0: return null
	_Sanitizer.bind_foliage_shader(out, 0.65, 0.05, 0.90)
	_mesh_cache[atype] = out; return out


func _collect_foliage_surfaces(node: Node, px: Transform3D, sts: Dictionary, mats: Dictionary, keys: Array[String]) -> void:
	var xf: Transform3D = px * (node as Node3D).transform if node is Node3D else px
	if node is MeshInstance3D and (node as MeshInstance3D).mesh != null:
		var mi: MeshInstance3D = node as MeshInstance3D
		for si: int in range(mi.mesh.get_surface_count()):
			if mi.mesh.surface_get_primitive_type(si) != Mesh.PRIMITIVE_TRIANGLES: continue
			var m: Material = mi.get_active_material(si)
			if m is BaseMaterial3D:
				var dup: BaseMaterial3D = (m as BaseMaterial3D).duplicate() as BaseMaterial3D
				if dup != null:
					dup.vertex_color_use_as_albedo = true; dup.cull_mode = BaseMaterial3D.CULL_DISABLED
					dup.roughness = maxf(dup.roughness, 0.86); dup.metallic_specular = 0.16
					if dup.transparency == BaseMaterial3D.TRANSPARENCY_ALPHA or dup.transparency == BaseMaterial3D.TRANSPARENCY_ALPHA_HASH:
						dup.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR
					dup.alpha_scissor_threshold = 0.28; m = dup
			var key: String = "%d_%d" % [m.get_instance_id() if m != null else 0, mi.mesh.surface_get_format(si)]
			if not sts.has(key):
				var st: SurfaceTool = SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
				sts[key] = st; mats[key] = m; keys.append(key)
			(sts[key] as SurfaceTool).append_from(mi.mesh, si, xf)
	for ch: Node in node.get_children(): _collect_foliage_surfaces(ch, xf, sts, mats, keys)


func _build_filters(sector_id: String, sector_data: Dictionary, rg: _RoadGraph, dem: _DemMesher) -> Dictionary:
	var raw_edges: Dictionary = {}
	var raw_arr: Variant = (sector_data.get("road_graph", sector_data) as Dictionary).get("edges", sector_data.get("edges", []))
	if raw_arr is Array:
		for ev: Variant in (raw_arr as Array):
			if ev is Dictionary and not str((ev as Dictionary).get("id", "")).is_empty(): raw_edges[str((ev as Dictionary)["id"])] = ev as Dictionary
	var sw_segs: Array = []
	for ed: Dictionary in rg.get_sector_edges(sector_id):
		if bool(ed.get("bridge", false)): continue
		var eid: String = str(ed.get("id", "")); var prof: String = str(ed.get("profile", "")); var red: Dictionary = raw_edges.get(eid, ed) as Dictionary
		var out_sh: String = str(ed.get("outer_shoulder", red.get("outer_shoulder", "brick"))).strip_edges().to_lower()
		var sw_side: String = str(ed.get("sidewalk_side", red.get("sidewalk_side", "both"))).strip_edges().to_lower()
		if not (prof == "urban_4lane" or prof == "side_road" or prof == "frontage_2lane" or prof == "turnaround_loop" or prof == "plaza_apron") or out_sh == "gravel" or sw_side == "none": continue
		var sw_outer: float = 2.48 if prof == "side_road" else 3.48
		var side_int: int = 0 if sw_side == "both" else (-1 if sw_side == "left" else 1)
		var sts: Array[Dictionary] = rg.generate_edge_stations(eid, 5.0 if (prof == "turnaround_loop" or prof == "side_road") else 8.0)
		for si: int in range(sts.size() - 1):
			var sa: Dictionary = sts[si]; var sb: Dictionary = sts[si + 1]
			var pa3: Vector3 = sa["pos"] as Vector3; var pb3: Vector3 = sb["pos"] as Vector3
			var pa2: Vector2 = Vector2(pa3.x, pa3.z); var pb2: Vector2 = Vector2(pb3.x, pb3.z)
			if pa2.distance_squared_to(pb2) <= 1e-4: continue
			var ra3: Vector3 = sa["right"] as Vector3; var rb3: Vector3 = sb["right"] as Vector3
			var r2: Vector2 = Vector2(ra3.x + rb3.x, ra3.z + rb3.z)
			if r2.length_squared() <= 1e-6: continue
			var max_lat: float = maxf(float(sa["width_m"]), float(sb["width_m"])) * 0.5 + sw_outer + SW_RADIUS_PAD_M
			var rmin: Vector2 = Vector2(minf(pa2.x, pb2.x), minf(pa2.y, pb2.y)); var rmax: Vector2 = Vector2(maxf(pa2.x, pb2.x), maxf(pa2.y, pb2.y))
			sw_segs.append([pa2, pb2, r2.normalized(), max_lat, side_int, Rect2(rmin, rmax - rmin).grow(max_lat)])
	var bldg_cores: PackedVector2Array = PackedVector2Array(); var raw_bldgs: Variant = sector_data.get("buildings", [])
	if raw_bldgs is Array:
		for bv: Variant in (raw_bldgs as Array):
			if bv is Dictionary:
				var xz: Vector2 = _resolve_item_xz(bv as Dictionary, rg)
				if is_finite(xz.x): bldg_cores.append(xz)
	return {
		"raw_edges": raw_edges, "sw_segs": sw_segs, "bldg_cores": bldg_cores, "water_y": dem.get_water_y_m(),
		"apron_zones": _JunctionMesher.parse_apron_zones(sector_data),
		"up_troughs": _Underpass.build_trough_records(sector_data, rg),
		"paved_lots": _parse_polys(sector_data.get("paved_lots", []), 1.55),
		"landuse_zones": _parse_landuse_zones(sector_data),
		"river_polys": _parse_polys(sector_data.get("river_polygons", sector_data.get("water_features", [])), 1.5),
		"scenic_segs": _parse_scenic_segs(sector_data), "clips": _parse_clips(sector_id, sector_data, rg),
	}


static func _parse_types(raw: Variant) -> Array[String]:
	var out: Array[String] = []
	if raw is Array and not (raw as Array).is_empty():
		for v: Variant in (raw as Array):
			var s: String = str(v).strip_edges()
			if not s.is_empty() and not out.has(s): out.append(s)
	if out.is_empty():
		for s: String in DEFAULT_TYPES: out.append(s)
	return out


static func _parse_polys(raw_list: Variant, grow_m: float) -> Array:
	var out: Array = []
	if not (raw_list is Array): return out
	for pv: Variant in (raw_list as Array):
		if not (pv is Dictionary): continue
		var pts_v: Variant = (pv as Dictionary).get("points_xz", (pv as Dictionary).get("polygon_xz", (pv as Dictionary).get("pts", (pv as Dictionary).get("xz", []))))
		if not (pts_v is Array) or (pts_v as Array).size() < 3: continue
		var poly: PackedVector2Array = PackedVector2Array(); var rmin: Vector2 = Vector2(INF, INF); var rmax: Vector2 = Vector2(-INF, -INF)
		for p: Variant in (pts_v as Array):
			var v2: Vector2 = Vector2(INF, INF)
			if p is Array and (p as Array).size() >= 2:
				var a: Array = p as Array; v2 = Vector2(float(a[0]), float(a[2])) if a.size() >= 3 else Vector2(float(a[0]), float(a[1]))
			elif p is Dictionary: v2 = Vector2(float((p as Dictionary).get("x", 0.0)), float((p as Dictionary).get("z", 0.0)))
			if is_finite(v2.x):
				poly.append(v2); rmin = Vector2(minf(rmin.x, v2.x), minf(rmin.y, v2.y)); rmax = Vector2(maxf(rmax.x, v2.x), maxf(rmax.y, v2.y))
		if poly.size() >= 3: out.append({"poly": poly, "rect": Rect2(rmin, rmax - rmin).grow(grow_m)})
	return out


static func _parse_scenic_segs(sector_data: Dictionary) -> Array:
	var out: Array = []; var raw_sr: Variant = sector_data.get("scenic_roads", [])
	if not (raw_sr is Array): return out
	for rv: Variant in (raw_sr as Array):
		if not (rv is Dictionary): continue
		var d: Dictionary = rv as Dictionary
		var kind: String = str(d.get("kind", "collector_asphalt")).strip_edges().to_lower()
		var def_w: float = 5.0 if kind == "alley_concrete" else (15.0 if kind == "arterial_4lane" else 9.0)
		var curb_w: float = 0.26 if bool(d.get("curbs", true)) else 0.0
		var sw_w: float = 2.20 if bool(d.get("sidewalks", true)) else 0.0
		var hw: float = clampf(float(d.get("width_m", def_w)), 2.5, 28.0) * 0.5 + curb_w + sw_w + 0.72
		var raw_pts: Variant = d.get("points_xyz", d.get("points_xz", d.get("pts", [])))
		if not (raw_pts is Array) or (raw_pts as Array).size() < 2: continue
		var prev: Vector2 = Vector2(INF, INF)
		for pv: Variant in (raw_pts as Array):
			var cur: Vector2 = Vector2(INF, INF)
			if pv is Array and (pv as Array).size() >= 2:
				var a: Array = pv as Array; cur = Vector2(float(a[0]), float(a[2])) if a.size() >= 3 else Vector2(float(a[0]), float(a[1]))
			if is_finite(cur.x):
				if is_finite(prev.x) and prev.distance_squared_to(cur) > 0.04: out.append([prev, cur, hw * hw])
				prev = cur
	return out


static func _parse_landuse_zones(sector_data: Dictionary) -> Array:
	var out: Array = []; var raw_lu: Variant = sector_data.get("landuse_zones", [])
	if not (raw_lu is Array): return out
	for lv: Variant in (raw_lu as Array):
		if not (lv is Dictionary): continue
		var ld: Dictionary = lv as Dictionary; var grp: String = str(ld.get("group", ld.get("kind", ""))).strip_edges().to_lower()
		if not (grp in ["urban", "industrial", "green"]): continue
		var parsed: Array = _parse_polys([ld], 0.0)
		if parsed.is_empty(): continue
		var pd: Dictionary = parsed[0] as Dictionary; var r: Rect2 = pd["rect"] as Rect2
		pd["group"] = grp; pd["area"] = r.get_area()
		if grp == "urban" or grp == "industrial": pd["rect"] = r.grow(URBAN_LANDUSE_EDGE_PAD_M)
		out.append(pd)
	if out.size() > 1:
		out.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return float(a["area"]) < float(b["area"]))
	return out


static func _parse_clips(sector_id: String, sector_data: Dictionary, rg: _RoadGraph) -> Dictionary:
	var out: Dictionary = {"in_ok": false, "in_p": Vector2.ZERO, "in_t": Vector2(0.0, -1.0), "out_ok": false, "out_p": Vector2.ZERO, "out_t": Vector2(0.0, -1.0)}
	var scnt: int = rg.get_sector_ids().size()
	if scnt <= 1: return out
	var sidx: int = maxi(0, rg.get_sector_index(sector_id)); var meta: Dictionary = rg.get_sector_meta(sector_id)
	var rg_d: Variant = sector_data.get("road_graph", null); var sc: Dictionary = (rg_d as Dictionary).get("sector_connectors", {}) as Dictionary if rg_d is Dictionary else {}
	if sidx > 0:
		var ci: Array = _DemMesher._extract_clip_plane(sector_data.get("connector_in", sc.get("in", meta.get("connector_in", null))))
		if bool(ci[0]): out["in_ok"] = true; out["in_p"] = ci[1]; out["in_t"] = ci[2]
	if sidx < scnt - 1:
		var co: Array = _DemMesher._extract_clip_plane(sector_data.get("connector_out", sc.get("out", meta.get("connector_out", null))))
		if bool(co[0]): out["out_ok"] = true; out["out_p"] = co[1]; out["out_t"] = co[2]
	return out


static func _inside_clips(x: float, z: float, filters: Dictionary) -> bool:
	var cl: Dictionary = filters["clips"] as Dictionary
	if bool(cl["in_ok"]):
		var p: Vector2 = cl["in_p"] as Vector2; var t: Vector2 = cl["in_t"] as Vector2
		if (x - p.x) * t.x + (z - p.y) * t.y < 0.5: return false
	if bool(cl["out_ok"]):
		var p: Vector2 = cl["out_p"] as Vector2; var t: Vector2 = cl["out_t"] as Vector2
		if (x - p.x) * t.x + (z - p.y) * t.y > -0.5: return false
	return true


static func _in_poly_list(pt: Vector2, plist: Array, edge_pad_m: float = 0.0) -> bool:
	var pad_sq: float = edge_pad_m * edge_pad_m
	for pv: Variant in plist:
		var pd: Dictionary = pv as Dictionary
		if not (pd["rect"] as Rect2).has_point(pt): continue
		var poly: PackedVector2Array = pd["poly"] as PackedVector2Array
		if Geometry2D.is_point_in_polygon(pt, poly): return true
		if edge_pad_m > 0.0:
			var n: int = poly.size()
			for i: int in range(n):
				if pt.distance_squared_to(Geometry2D.get_closest_point_to_segment(pt, poly[i], poly[(i + 1) % n])) <= pad_sq: return true
	return false


static func _is_hard_landuse(pt: Vector2, zones: Array) -> bool:
	var pad_sq: float = URBAN_LANDUSE_EDGE_PAD_M * URBAN_LANDUSE_EDGE_PAD_M
	for zv: Variant in zones:
		var zd: Dictionary = zv as Dictionary
		if not (zd["rect"] as Rect2).has_point(pt): continue
		var poly: PackedVector2Array = zd["poly"] as PackedVector2Array
		var is_hard: bool = str(zd["group"]) != "green"
		if Geometry2D.is_point_in_polygon(pt, poly): return is_hard
		if is_hard:
			var n: int = poly.size()
			for i: int in range(n):
				if pt.distance_squared_to(Geometry2D.get_closest_point_to_segment(pt, poly[i], poly[(i + 1) % n])) <= pad_sq: return true
	return false


static func _in_brick_sidewalk(pt: Vector2, sw_segs: Array) -> bool:
	for sv: Variant in sw_segs:
		var s: Array = sv as Array
		if not (s[5] as Rect2).has_point(pt): continue
		var a: Vector2 = s[0] as Vector2; var ab: Vector2 = (s[1] as Vector2) - a; var lsq: float = ab.length_squared()
		var t: float = clampf((pt - a).dot(ab) / lsq, 0.0, 1.0) if lsq > 1e-6 else 0.0
		var dvec: Vector2 = pt - (a + ab * t); var ml: float = float(s[3])
		if dvec.length_squared() > ml * ml: continue
		var si: int = int(s[4])
		if si == 0: return true
		var slat: float = dvec.dot(s[2] as Vector2)
		if (si < 0 and slat <= 0.0) or (si > 0 and slat >= 0.0): return true
	return false


static func _near_scenic_road(pt: Vector2, segs: Array) -> bool:
	for sv: Variant in segs:
		var s: Array = sv as Array; var a: Vector2 = s[0] as Vector2; var ab: Vector2 = (s[1] as Vector2) - a; var lsq: float = ab.length_squared()
		var t: float = clampf((pt - a).dot(ab) / lsq, 0.0, 1.0) if lsq > 1e-6 else 0.0
		if pt.distance_squared_to(a + ab * t) <= float(s[2]): return true
	return false


static func _inside_bldg_core(pt: Vector2, cores: PackedVector2Array) -> bool:
	var rsq: float = BLDG_CORE_EXCL_M * BLDG_CORE_EXCL_M
	for c: Vector2 in cores:
		if pt.distance_squared_to(c) <= rsq: return true
	return false


static func _resolve_item_xz(item: Dictionary, rg: _RoadGraph) -> Vector2:
	var rp: Variant = item.get("pos", null)
	if rp is Array and (rp as Array).size() >= 3: return Vector2(float((rp as Array)[0]), float((rp as Array)[2]))
	if item.has("x") and item.has("z"): return Vector2(float(item["x"]), float(item["z"]))
	if item.has("edge_id") or item.has("s_m") or item.has("edge_s_m"):
		var eid: String = str(item.get("edge_id", "")).strip_edges(); var s_m: float = float(item.get("edge_s_m", item.get("s_m", 0.0)))
		var smp: Dictionary = rg.sample_edge_frame(eid, s_m) if not eid.is_empty() else rg.get_spline_sample_at_s(s_m)
		var bp: Vector3 = (smp["pos"] as Vector3) + (smp["right"] as Vector3) * float(item.get("lateral_m", 0.0))
		return Vector2(bp.x, bp.z)
	return Vector2(INF, INF)


static func _shuffle_seeded(arr: Array, rng: RandomNumberGenerator) -> void:
	for i: int in range(arr.size() - 1, 0, -1):
		var j: int = rng.randi_range(0, i); var tmp: Variant = arr[i]; arr[i] = arr[j]; arr[j] = tmp
