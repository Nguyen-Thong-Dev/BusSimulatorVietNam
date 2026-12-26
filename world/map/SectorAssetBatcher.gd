extends RefCounted

# Sector Hero POI Instancer, MultiMesh Batcher (BUG-V0111-P1-001) & Pooled Night Lamps (v0.2.0).
# - Hero POIs: Ben xe Mien Dong Moi, VN-Oil Gas Station (>= 5.2 m canopy clearance, wide open
#   pump lanes), QCVN Highway Gantries (>= 5.8 m clearance) with non-blocking StaticBody3D boxes.
# - Repeated Assets: Shophouses, warehouses, lowland foliage (alphaMode=MASK), utility poles,
#   roadwork barriers, QCVN signs batched into MultiMeshInstance3D with CPU "bsvn_mm_buffer" +
#   "bsvn_mm_aabb" metadata and hardware visibility_range_end + graceful procedural fallbacks.
# - Night Lamps: Collects bulb anchors and manages <= 6 active shadowless OmniLight3D lights.

const _GC := preload("res://core/GameConstants.gd")
const _Mats := preload("res://world/road/RoadMaterialsFactory.gd")
const _Guardrails := preload("res://world/road/RoadGuardrailsSigns.gd")
const _RoadGraph := preload("res://world/map/RoadGraph.gd")
const _DemMesher := preload("res://world/map/DemTerrainMesher.gd")

const MAX_POOLED_NIGHT_LAMPS: int = 6; const SUBCHUNK_SPAN_M: float = 160.0
const VIS_RANGE_BUILDINGS_M: float = 210.0; const VIS_RANGE_TALL_ASSET_M: float = 180.0; const VIS_RANGE_FINE_ASSET_M: float = 160.0
const SHADER_TRAFFIC_COUNTDOWN: String = "res://shaders/vn_traffic_countdown.gdshader"

const HERO_GLB_MAP: Dictionary = {
	"hero_bxmd_moi_terminal": "res://assets/world_vn/landmarks/hero_bxmd_moi_terminal.glb", "bxmd_moi_terminal": "res://assets/world_vn/landmarks/hero_bxmd_moi_terminal.glb",
	"hero_bxmd_gate": "res://assets/world_vn/landmarks/hero_bxmd_gate.glb", "bxmd_gate": "res://assets/world_vn/landmarks/hero_bxmd_gate.glb",
	"hero_vn_repair_garage": "res://assets/world_vn/landmarks/hero_vn_repair_garage.glb", "vn_repair_garage": "res://assets/world_vn/landmarks/hero_vn_repair_garage.glb",
	"hero_vn_gas_station": "res://assets/world_vn/landmarks/hero_vn_gas_station.glb", "vn_gas_station": "res://assets/world_vn/landmarks/hero_vn_gas_station.glb",
	"hero_gantry_qcvn": "res://assets/world_vn/landmarks/hero_gantry_qcvn.glb", "gantry_qcvn": "res://assets/world_vn/landmarks/hero_gantry_qcvn.glb",
	"hero_metro_suoi_tien": "res://assets/world_vn/landmarks/hero_metro_suoi_tien.glb", "metro_suoi_tien": "res://assets/world_vn/landmarks/hero_metro_suoi_tien.glb",
	"hero_pedestrian_overpass": "res://assets/world_vn/landmarks/hero_pedestrian_overpass.glb", "pedestrian_overpass": "res://assets/world_vn/landmarks/hero_pedestrian_overpass.glb",
}

const BATCH_GLB_MAP: Dictionary = {
	"kit_vn_shophouse_a": "res://assets/world_vn/buildings/kit_vn_shophouse_a.glb", "kit_vn_shophouse_b": "res://assets/world_vn/buildings/kit_vn_shophouse_b.glb",
	"kit_vn_shophouse_c": "res://assets/world_vn/buildings/kit_vn_shophouse_c.glb", "kit_vn_shophouse_d": "res://assets/world_vn/buildings/kit_vn_shophouse_d.glb",
	"kit_vn_shophouse_row_a": "res://assets/world_vn/buildings/kit_vn_shophouse_row_a.glb", "kit_vn_shophouse_row_b": "res://assets/world_vn/buildings/kit_vn_shophouse_row_b.glb",
	"kit_vn_shophouse_row_c": "res://assets/world_vn/buildings/kit_vn_shophouse_row_c.glb", "kit_vn_corner_building": "res://assets/world_vn/buildings/kit_vn_corner_building.glb",
	"kit_vn_factory_compound": "res://assets/world_vn/buildings/kit_vn_factory_compound.glb", "kit_vn_apartment_midrise": "res://assets/world_vn/buildings/kit_vn_apartment_midrise.glb",
	"kit_vn_warehouse_suburban": "res://assets/world_vn/buildings/kit_vn_warehouse_suburban.glb",
	"tree_vn_urban_shade": "res://assets/world_vn/foliage/tree_vn_urban_shade.glb", "tree_vn_banana_cluster": "res://assets/world_vn/foliage/tree_vn_banana_cluster.glb",
	"shrub_vn_roadside": "res://assets/world_vn/foliage/shrub_vn_roadside.glb",
	"prop_palm_tree": "res://assets/models/props/prop_palm_tree.glb", "palm_tree": "res://assets/models/props/prop_palm_tree.glb",
	"prop_vn_utility_pole": "res://assets/world_vn/props/prop_vn_utility_pole.glb", "utility_pole": "res://assets/world_vn/props/prop_vn_utility_pole.glb",
	"prop_vn_roadwork_barrier": "res://assets/world_vn/props/prop_vn_roadwork_barrier.glb", "roadwork_barrier": "res://assets/world_vn/props/prop_vn_roadwork_barrier.glb",
	"prop_vn_traffic_light": "res://assets/world_vn/props/prop_vn_traffic_light.glb", "prop_vn_bus_shelter": "res://assets/world_vn/props/prop_vn_bus_shelter.glb",
	"prop_vn_billboard": "res://assets/world_vn/props/prop_vn_billboard.glb", "prop_vn_median_lamp": "res://assets/world_vn/props/prop_vn_median_lamp.glb",
	"prop_vn_parked_coach": "res://assets/world_vn/props/prop_vn_parked_coach.glb", "prop_vn_parked_street": "res://assets/world_vn/props/prop_vn_parked_street.glb",
	"prop_vn_sidewalk_life": "res://assets/world_vn/props/prop_vn_sidewalk_life.glb", "sidewalk_life": "res://assets/world_vn/props/prop_vn_sidewalk_life.glb",
	"street_lamp": "res://assets/models/props/prop_street_lamp.glb", "slalom_cone": "res://assets/models/props/prop_slalom_cone.glb",
	"qcvn_sign_curve": "res://assets/models/props/prop_qcvn_sign_curve.glb", "qcvn_sign_steep": "res://assets/models/props/prop_qcvn_sign_steep.glb",
}

var lamp_positions: PackedVector3Array = PackedVector3Array()
var _mesh_cache: Dictionary = {}; var _shared_shapes: Dictionary = {}; var _countdown_mat: ShaderMaterial = null

func clear() -> void:
	lamp_positions = PackedVector3Array(); _mesh_cache.clear(); _shared_shapes.clear(); _countdown_mat = null

func build_sector_assets(parent: Node3D, sector_data: Dictionary, road_graph: _RoadGraph, dem_mesher: _DemMesher, road_mats: _Mats, seed_lamps: PackedVector3Array, stats: Dictionary) -> PackedVector3Array:
	clear(); lamp_positions = seed_lamps.duplicate()
	var assets_root: Node3D = Node3D.new(); assets_root.name = "SectorAssets"; parent.add_child(assets_root)
	var col_body: StaticBody3D = StaticBody3D.new(); col_body.name = "SectorPropsCollision"
	col_body.collision_layer = _GC.LAYER_STATIC_PROPS; col_body.collision_mask = 0
	assets_root.add_child(col_body)
	_build_hero_pois(assets_root, col_body, sector_data, road_graph, dem_mesher, road_mats, stats)
	_build_batched_multimeshes(assets_root, col_body, sector_data, road_graph, dem_mesher, road_mats, stats)
	return lamp_positions.duplicate()

static func create_pooled_lamps(parent: Node3D, max_lights: int = MAX_POOLED_NIGHT_LAMPS) -> Array[OmniLight3D]:
	var lights: Array[OmniLight3D] = []
	for i: int in range(clampi(max_lights, 1, MAX_POOLED_NIGHT_LAMPS)):
		var omni: OmniLight3D = OmniLight3D.new(); omni.name = "PooledSectorLamp_%d" % i
		omni.light_color = Color(1.0, 0.90, 0.72, 1.0); omni.light_energy = 0.0
		omni.omni_range = 30.0; omni.omni_attenuation = 1.25; omni.shadow_enabled = false; omni.visible = false
		parent.add_child(omni); lights.append(omni)
	return lights

static func update_pooled_lamps(lights: Array[OmniLight3D], all_lamps: PackedVector3Array, focus_pos: Vector3, night_factor: float, max_dist_m: float = 185.0) -> void:
	if lights.is_empty(): return
	if night_factor <= 0.15 or all_lamps.is_empty():
		for l: OmniLight3D in lights:
			if is_instance_valid(l): l.visible = false
		return
	var max_sq: float = max_dist_m * max_dist_m
	var best_idx: PackedInt32Array = PackedInt32Array(); var best_dsq: PackedFloat32Array = PackedFloat32Array()
	var cap: int = lights.size()
	for i: int in range(all_lamps.size()):
		var d_sq: float = focus_pos.distance_squared_to(all_lamps[i])
		if d_sq > max_sq: continue
		var ins: int = best_idx.size()
		for j: int in range(best_idx.size()):
			if d_sq < best_dsq[j]: ins = j; break
		if ins < cap:
			best_idx.insert(ins, i); best_dsq.insert(ins, d_sq)
			if best_idx.size() > cap: best_idx.resize(cap); best_dsq.resize(cap)
	var energy: float = lerpf(0.0, 2.8, clampf(night_factor, 0.0, 1.0))
	for li: int in range(cap):
		var lamp: OmniLight3D = lights[li]
		if not is_instance_valid(lamp): continue
		if li < best_idx.size(): lamp.position = all_lamps[best_idx[li]]; lamp.light_energy = energy; lamp.visible = true
		else: lamp.visible = false

func _build_hero_pois(parent: Node3D, col_body: StaticBody3D, sector_data: Dictionary, rg: _RoadGraph, dem: _DemMesher, road_mats: _Mats, stats: Dictionary) -> void:
	var raw_heroes: Variant = sector_data.get("hero_placements", sector_data.get("hero_pois", sector_data.get("landmarks", [])))
	if not (raw_heroes is Array) or (raw_heroes as Array).is_empty(): return
	var hero_root: Node3D = Node3D.new(); hero_root.name = "HeroPOIs"; parent.add_child(hero_root)
	for i: int in range((raw_heroes as Array).size()):
		var hv: Variant = (raw_heroes as Array)[i]
		if not (hv is Dictionary): continue
		var hd: Dictionary = hv as Dictionary
		var kind: String = str(hd.get("asset_type", hd.get("asset", hd.get("kind", hd.get("type", ""))))).strip_edges()
		var glb_path: String = str(hd.get("asset_path", hd.get("glb_path", HERO_GLB_MAP.get(kind, "")))).strip_edges()
		var xf: Transform3D = _resolve_transform(hd, rg, dem)
		var poi: Node3D = null
		if not glb_path.is_empty() and ResourceLoader.exists(glb_path):
			var packed: Resource = ResourceLoader.load(glb_path)
			if packed is PackedScene:
				var inst: Node = (packed as PackedScene).instantiate()
				if inst is Node3D: poi = inst as Node3D
		if poi == null: poi = _build_fallback_hero(kind, road_mats)
		poi.name = "HeroPOI_%d_%s" % [i, kind if not kind.is_empty() else "landmark"]
		poi.transform = xf
		var hlod: float = 720.0 if kind.contains("metro_suoi_tien") else (480.0 if kind.contains("pedestrian_overpass") else (440.0 if kind.contains("gantry") else 540.0))
		_set_node_lod(poi, hlod)
		hero_root.add_child(poi)
		stats["estimated_world_draw_calls"] = int(stats.get("estimated_world_draw_calls", 0)) + 2
		_add_hero_colliders(col_body, kind, xf, hd); _append_hero_lamps(kind, xf)

func _build_batched_multimeshes(parent: Node3D, col_body: StaticBody3D, sector_data: Dictionary, rg: _RoadGraph, dem: _DemMesher, road_mats: _Mats, stats: Dictionary) -> void:
	var grouped: Dictionary = {}; var path_hints: Dictionary = {}
	for list_key: String in ["buildings", "foliage", "props", "signs", "batched_props", "instances"]:
		var raw_arr: Variant = sector_data.get(list_key, [])
		if not (raw_arr is Array): continue
		for item_v: Variant in (raw_arr as Array):
			if not (item_v is Dictionary): continue
			var item: Dictionary = item_v as Dictionary
			var atype: String = str(item.get("asset_type", item.get("prop_type", item.get("asset", item.get("type", item.get("kind", "")))))).strip_edges()
			if atype.is_empty(): continue
			if not grouped.has(atype): grouped[atype] = []
			(grouped[atype] as Array).append(item)
			var ap: String = str(item.get("asset_path", "")).strip_edges()
			if not ap.is_empty() and not path_hints.has(atype): path_hints[atype] = ap
	if grouped.is_empty(): return
	var mm_root: Node3D = Node3D.new(); mm_root.name = "BatchedMultiMeshes"; parent.add_child(mm_root)
	var total_inst: int = 0; var total_mm: int = 0; var sec_s0: float = float(sector_data.get("s_start_m", 0.0))
	for atype_v: Variant in grouped.keys():
		var atype: String = str(atype_v); var items: Array = grouped[atype] as Array
		var mesh: Mesh = _get_or_load_batch_mesh(atype, str(path_hints.get(atype, "")), road_mats)
		if mesh == null: continue
		var is_tlight: bool = atype.contains("traffic_light")
		var is_tint_bldg: bool = _is_building_type(atype) and _batch_has_tints(items)
		if atype == "street_lamp" or atype.contains("utility_pole") or atype.contains("median_lamp"):
			road_mats.bind_lamp_emissive_to_prop_mesh(mesh)
		if is_tlight: _bind_countdown_shader_to_mesh(mesh)
		if is_tint_bldg: _enable_vertex_color_albedo(mesh)
		var maabb: AABB = mesh.get_aabb()
		if maabb.size.length_squared() <= 1e-6: maabb = AABB(Vector3(-1.0, 0.0, -1.0), Vector3(2.0, 4.0, 2.0))
		var chunks: Dictionary = {}
		for i: int in range(items.size()):
			var item_d: Dictionary = items[i] as Dictionary
			var xf: Transform3D = _resolve_transform(item_d, rg, dem)
			if atype.contains("palm") or atype.contains("tree"): xf.origin.y -= 0.18
			var ck: String = "t%d_%d" % [int(floor(xf.origin.x / SUBCHUNK_SPAN_M)), int(floor(xf.origin.z / SUBCHUNK_SPAN_M))]
			if not chunks.has(ck): chunks[ck] = {"xfs": [], "cols": PackedColorArray(), "customs": PackedFloat32Array(), "has_col": false}
			var ch: Dictionary = chunks[ck] as Dictionary
			(ch["xfs"] as Array).append(xf)
			if is_tint_bldg:
				var tr: Variant = item_d.get("tint_rgb", null); var col: Color = Color.WHITE
				if tr is Array and (tr as Array).size() >= 3:
					var ta: Array = tr as Array
					col = Color(clampf(float(ta[0]), 0.80, 1.12), clampf(float(ta[1]), 0.80, 1.12), clampf(float(ta[2]), 0.80, 1.12), 1.0)
					ch["has_col"] = true
				var ca: PackedColorArray = ch["cols"] as PackedColorArray; ca.append(col); ch["cols"] = ca
			if is_tlight:
				var pn: float = float(item_d.get("phase_offset_s", 0.0)) / 50.0
				var cu: PackedFloat32Array = ch["customs"] as PackedFloat32Array
				cu.append(pn); cu.append(0.0); cu.append(0.0); cu.append(0.0); ch["customs"] = cu
			_add_batch_collider(col_body, atype, xf, maabb)
			if atype == "street_lamp" or (atype.contains("utility_pole") and (i % 2) == 0): lamp_positions.append(xf.origin + Vector3(0.0, 7.6, 0.0))
			elif atype.contains("median_lamp") and (i % 2) == 0: lamp_positions.append(xf.origin + Vector3(0.0, 8.4, 0.0))
		var vis_r: float = _resolve_vis_range(atype); var sh_m := GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		var ckeys: Array = chunks.keys(); ckeys.sort()
		for ck_v: Variant in ckeys:
			var ck_s: String = str(ck_v); var ch: Dictionary = chunks[ck_s] as Dictionary
			var xfs: Array = ch["xfs"] as Array; var cnt: int = xfs.size()
			var use_cols: bool = is_tint_bldg and bool(ch["has_col"])
			var cols: PackedColorArray = ch["cols"] as PackedColorArray; var customs: PackedFloat32Array = ch["customs"] as PackedFloat32Array
			var buf: PackedFloat32Array = PackedFloat32Array(); buf.resize(cnt * 12)
			var waabb: AABB = AABB(); var has_b: bool = false
			for j: int in range(cnt):
				var xf: Transform3D = xfs[j] as Transform3D; var o: int = j * 12
				buf[o + 0] = xf.basis.x.x; buf[o + 1] = xf.basis.y.x; buf[o + 2] = xf.basis.z.x; buf[o + 3] = xf.origin.x
				buf[o + 4] = xf.basis.x.y; buf[o + 5] = xf.basis.y.y; buf[o + 6] = xf.basis.z.y; buf[o + 7] = xf.origin.y
				buf[o + 8] = xf.basis.x.z; buf[o + 9] = xf.basis.y.z; buf[o + 10] = xf.basis.z.z; buf[o + 11] = xf.origin.z
				for ci: int in range(8):
					var wc: Vector3 = xf * maabb.get_endpoint(ci)
					waabb = AABB(wc, Vector3.ZERO) if not has_b else waabb.expand(wc); has_b = true
			waabb = waabb.grow(0.5)
			var mm: MultiMesh = MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D
			if use_cols: mm.use_colors = true
			if is_tlight: mm.use_custom_data = true
			mm.mesh = mesh; mm.instance_count = cnt; mm.custom_aabb = waabb
			if use_cols or is_tlight:
				for j: int in range(cnt):
					mm.set_instance_transform(j, xfs[j] as Transform3D)
					if use_cols: mm.set_instance_color(j, cols[j])
					if is_tlight: mm.set_instance_custom_data(j, Color(customs[j * 4], 0.0, 0.0, 0.0))
			else:
				mm.buffer = buf
			var mmi: MultiMeshInstance3D = MultiMeshInstance3D.new()
			mmi.name = "MM_%s_%s" % [atype, ck_s]; mmi.multimesh = mm
			_Mats.configure_geometry_lod(mmi, vis_r, sh_m)
			mmi.set_meta("bsvn_prop_type", atype); mmi.set_meta("bsvn_mm_buffer", buf); mmi.set_meta("bsvn_mm_aabb", waabb)
			if use_cols: mmi.set_meta("bsvn_mm_colors", cols)
			if is_tlight: mmi.set_meta("bsvn_mm_custom", customs); mmi.set_meta("bsvn_countdown_mat", true)
			mm_root.add_child(mmi); total_inst += cnt; total_mm += 1
			stats["estimated_world_draw_calls"] = int(stats.get("estimated_world_draw_calls", 0)) + maxi(1, mesh.get_surface_count())
	stats["prop_instances"] = int(stats.get("prop_instances", 0)) + total_inst
	stats["prop_multimeshes"] = int(stats.get("prop_multimeshes", 0)) + total_mm


func _resolve_transform(item: Dictionary, rg: _RoadGraph, dem: _DemMesher) -> Transform3D:
	var pos: Vector3 = Vector3.ZERO
	var yaw_r: float = float(item["yaw_rad"]) if item.has("yaw_rad") else deg_to_rad(float(item.get("yaw_deg", item.get("yaw_offset_deg", 0.0))))
	var rp: Variant = item.get("pos", null)
	if rp is Array and (rp as Array).size() >= 3:
		pos = Vector3(float((rp as Array)[0]), float((rp as Array)[1]), float((rp as Array)[2]))
	elif item.has("x") and item.has("z"):
		var x: float = float(item["x"]); var z: float = float(item["z"])
		pos = Vector3(x, float(item["y"]) if item.has("y") else dem.sample_ground_y(x, z), z)
	else:
		var eid: String = str(item.get("edge_id", "")).strip_edges()
		var s_m: float = float(item.get("edge_s_m", item.get("s_m", 0.0)))
		var lat: float = float(item.get("lateral_m", 0.0))
		var smp: Dictionary = rg.sample_edge_frame(eid, s_m) if not eid.is_empty() else rg.get_spline_sample_at_s(s_m)
		var bp: Vector3 = (smp["pos"] as Vector3) + (smp["right"] as Vector3) * lat
		var gy: float = float(item["y"]) if item.has("y") else (bp.y if absf(lat) <= float(smp["width_m"]) * 0.5 + 3.0 else dem.sample_ground_y(bp.x, bp.z))
		pos = Vector3(bp.x, gy, bp.z)
		var fwd: Vector3 = smp["forward"] as Vector3
		if not item.has("yaw_rad"):
			yaw_r += atan2(-fwd.x, -fwd.z)

	var sc_v: Variant = item.get("scale", 1.0)
	var sc: Vector3 = Vector3.ONE
	if sc_v is Array and (sc_v as Array).size() >= 3:
		sc = Vector3(float((sc_v as Array)[0]), float((sc_v as Array)[1]), float((sc_v as Array)[2]))
	elif typeof(sc_v) == TYPE_FLOAT or typeof(sc_v) == TYPE_INT:
		var sf: float = maxf(0.1, float(sc_v))
		sc = Vector3(sf, sf, sf)
	return Transform3D(Basis.IDENTITY.rotated(Vector3.UP, yaw_r).scaled(sc), pos)


func _add_hero_colliders(col_body: StaticBody3D, kind: String, xf: Transform3D, hd: Dictionary) -> void:
	var ob: Basis = xf.basis.orthonormalized()
	if kind.contains("gas_station"):
		# 2 pump islands (Z=-1.95 & +6.25 -> 7.10m clear center lane Z=-1.4..+5.7), kiosk (Z=-6.4), totem
		var isl: BoxShape3D = _get_box("gas_island", Vector3(11.0, 2.2, 1.0))
		_add_col(col_body, isl, Transform3D(ob, xf * Vector3(0.0, 1.1, -1.95)))
		_add_col(col_body, isl, Transform3D(ob, xf * Vector3(0.0, 1.1, 6.25)))
		_add_col(col_body, _get_box("gas_kiosk", Vector3(14.0, 3.6, 3.1)), Transform3D(ob, xf * Vector3(0.0, 1.8, -6.4)))
		_add_col(col_body, _get_box("gas_totem", Vector3(1.1, 4.4, 0.8)), Transform3D(ob, xf * Vector3(13.2, 2.2, 8.6)))
	elif kind.contains("gantry"):
		var shw: float = float(hd.get("span_width_m", 24.0)) * 0.5
		var ls: BoxShape3D = _get_box("gantry_leg", Vector3(0.75, 6.8, 0.75))
		for sx: float in [-shw, shw]: _add_col(col_body, ls, Transform3D(ob, xf * Vector3(sx, 3.4, 0.0)))
	elif kind.contains("pedestrian_overpass"):
		# Outer stair towers only (X=+-16.0, W=2.2 -> X: -14.8..+14.8 & Y: 0..6.2 100% open for coaches)
		var stw: BoxShape3D = _get_box("ovp_stair", Vector3(2.2, 7.0, 3.6))
		for sx: float in [-16.0, 16.0]: _add_col(col_body, stw, Transform3D(ob, xf * Vector3(sx, 3.5, 0.0)))
	elif kind.contains("metro_suoi_tien"):
		var pier: BoxShape3D = _get_box("metro_pier", Vector3(2.6, 7.5, 2.2))
		for sz: float in [-34.0, -17.0, 0.0, 17.0, 34.0]: _add_col(col_body, pier, Transform3D(ob, xf * Vector3(0.0, 3.75, sz)))
	elif kind.contains("bxmd_gate"):
		# Twin guardhouses at X=+-8.9 (W=2.6 -> |X|<=7.6 m / 15.2 m wide & Y:0..6.35 m 100% open)
		var gh: BoxShape3D = _get_box("bxmd_gate_guard", Vector3(2.6, 4.2, 4.4))
		for sx: float in [-8.9, 8.9]: _add_col(col_body, gh, Transform3D(ob, xf * Vector3(sx, 2.1, 0.0)))
	elif kind.contains("repair_garage"):
		# Side workshop walls at X=+-8.4 (W=6.8 -> |X|<=5.0 m / 10.0 m bay & Y:0..5.85 m 100% open)
		var gw: BoxShape3D = _get_box("garage_wall", Vector3(6.8, 6.2, 18.6))
		for sx: float in [-8.4, 8.4]: _add_col(col_body, gw, Transform3D(ob, xf * Vector3(sx, 3.1, 0.0)))
	elif kind.contains("terminal"):
		# Main hall core (Z: -11.0..+3.0) keeping front cantilevered canopy (Z: +3.5..+11.0) 100% open
		_add_col(col_body, _get_box("bxmd_hall", Vector3(52.0, 14.0, 13.6)), Transform3D(ob, xf * Vector3(0.0, 7.0, -4.2)))

func _append_hero_lamps(kind: String, xf: Transform3D) -> void:
	if kind.contains("gas_station"):
		for sx: float in [-6.0, 0.0, 6.0]: lamp_positions.append(xf * Vector3(sx, 4.9, 2.15))
	elif kind.contains("bxmd_gate"):
		for sx: float in [-5.0, 5.0]: lamp_positions.append(xf * Vector3(sx, 6.3, 0.0))
	elif kind.contains("repair_garage"):
		for sz: float in [-5.0, 5.0]: lamp_positions.append(xf * Vector3(0.0, 5.6, sz))
	elif kind.contains("terminal"):
		for sx: float in [-18.0, 0.0, 18.0]: lamp_positions.append(xf * Vector3(sx, 5.6, 7.5))
	elif kind.contains("metro_suoi_tien"):
		for sz: float in [-24.0, 0.0, 24.0]: lamp_positions.append(xf * Vector3(0.0, 10.5, sz))
	elif kind.contains("pedestrian_overpass"):
		lamp_positions.append(xf * Vector3(0.0, 7.4, 0.0))

func _add_batch_collider(col_body: StaticBody3D, atype: String, xf: Transform3D, maabb: AABB) -> void:
	if atype.contains("shrub") or atype.contains("banana"): return
	var ob: Basis = xf.basis.orthonormalized()
	if _is_building_type(atype):
		var fac: float = 0.92 if atype.contains("shophouse_row") else 0.90
		var sz: Vector3 = Vector3(maxf(3.0, maabb.size.x * fac), maxf(4.0, maabb.size.y * fac), maxf(3.0, maabb.size.z * fac))
		var mc: Vector3 = maabb.get_center()
		_add_col(col_body, _get_box("bldg_%s" % atype, sz), Transform3D(ob, xf * Vector3(mc.x, sz.y * 0.5, mc.z)))
	elif atype.contains("sidewalk_life"):
		_add_col(col_body, _get_box("p_swlife", Vector3(1.4, 1.2, 0.9)), Transform3D(ob, xf * Vector3(0.0, 0.6, 0.0)))
	elif atype.contains("parked_coach"):
		_add_col(col_body, _get_box("p_coach", Vector3(2.5, 3.5, 11.8)), Transform3D(ob, xf * Vector3(0.0, 1.75, 0.0)))
	elif atype.contains("bus_shelter"):
		_add_col(col_body, _get_box("p_shelter", Vector3(5.8, 2.8, 2.0)), Transform3D(ob, xf * Vector3(0.0, 1.4, 0.0)))
	elif atype.contains("parked_street"):
		_add_col(col_body, _get_box("p_street", Vector3(5.8, 1.5, 1.9)), Transform3D(ob, xf * Vector3(0.0, 0.75, 0.0)))
	elif atype.contains("roadwork_barrier"):
		_add_col(col_body, _get_box("barrier", Vector3(2.2, 1.1, 0.65)), Transform3D(ob, xf * Vector3(0.0, 0.55, 0.0)))
	elif atype.contains("traffic_light") or atype.contains("billboard") or atype.contains("median_lamp"):
		_add_col(col_body, _get_cyl("cyl_pole18", 0.18, 5.5), Transform3D(Basis.IDENTITY, xf.origin + Vector3(0.0, 2.75, 0.0)))
	elif atype.contains("utility_pole") or atype == "street_lamp" or atype.contains("tree") or atype.contains("palm"):
		var rad: float = 0.24 if (atype.contains("tree") or atype.contains("palm")) else 0.16
		_add_col(col_body, _get_cyl("cyl_%s" % atype, rad, 5.5), Transform3D(Basis.IDENTITY, xf.origin + Vector3(0.0, 2.75, 0.0)))


func _get_or_load_batch_mesh(atype: String, hint_path: String, road_mats: _Mats) -> Mesh:
	if _mesh_cache.has(atype): return _mesh_cache[atype] as Mesh
	var glb_path: String = hint_path if not hint_path.is_empty() else str(BATCH_GLB_MAP.get(atype, ""))
	var is_fol: bool = atype.contains("tree") or atype.contains("palm") or atype.contains("shrub")
	var mesh: Mesh = _extract_glb_mesh(glb_path, is_fol) if not glb_path.is_empty() else null
	if mesh == null: mesh = _build_fallback_batch_mesh(atype, road_mats)
	_mesh_cache[atype] = mesh; return mesh

func _extract_glb_mesh(glb_path: String, foliage: bool) -> Mesh:
	if not ResourceLoader.exists(glb_path): return null
	var packed: Resource = ResourceLoader.load(glb_path)
	if not (packed is PackedScene): return null
	var root: Node = (packed as PackedScene).instantiate()
	if root == null: return null
	var sts: Dictionary = {}; var mats: Dictionary = {}; var keys: Array[String] = []
	_collect_meshes(root, Transform3D.IDENTITY, sts, mats, keys, foliage)
	var out: ArrayMesh = ArrayMesh.new()
	for k: String in keys:
		var st: SurfaceTool = sts[k] as SurfaceTool; st.index()
		var idx: int = out.get_surface_count(); st.commit(out)
		if out.get_surface_count() > idx and mats[k] != null:
			var mat_k: Material = mats[k] as Material; out.surface_set_material(idx, mat_k)
			if not mat_k.resource_name.is_empty(): out.surface_set_name(idx, mat_k.resource_name)
	root.free()
	return out if out.get_surface_count() > 0 else null


func _collect_meshes(node: Node, px: Transform3D, sts: Dictionary, mats: Dictionary, keys: Array[String], foliage: bool) -> void:
	var xf: Transform3D = px * (node as Node3D).transform if node is Node3D else px
	if node is MeshInstance3D and (node as MeshInstance3D).mesh != null:
		var mi: MeshInstance3D = node as MeshInstance3D
		for si: int in range(mi.mesh.get_surface_count()):
			if mi.mesh.surface_get_primitive_type(si) != Mesh.PRIMITIVE_TRIANGLES:
				continue
			var m: Material = mi.get_active_material(si)
			if foliage and m is BaseMaterial3D and (m as BaseMaterial3D).transparency == BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR:
				var dup: BaseMaterial3D = (m as BaseMaterial3D).duplicate() as BaseMaterial3D
				if dup != null:
					dup.alpha_scissor_threshold = minf(dup.alpha_scissor_threshold, 0.22)
					dup.cull_mode = BaseMaterial3D.CULL_DISABLED
					m = dup
			var key: String = "%d_%d" % [m.get_instance_id() if m != null else 0, mi.mesh.surface_get_format(si)]
			if not sts.has(key):
				var st: SurfaceTool = SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
				sts[key] = st; mats[key] = m; keys.append(key)
			(sts[key] as SurfaceTool).append_from(mi.mesh, si, xf)
	for ch: Node in node.get_children():
		_collect_meshes(ch, xf, sts, mats, keys, foliage)


func _build_fallback_hero(kind: String, _road_mats: _Mats) -> Node3D:
	var root: Node3D = Node3D.new()
	var st: SurfaceTool = SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
	if kind.contains("gas_station"):
		_Guardrails._emit_box_to_st(st, Vector3(0.0, 5.75, 0.0), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(14.0, 1.1, 10.5), Color(0.84, 0.16, 0.12))
		_Guardrails._emit_box_to_st(st, Vector3(0.0, 5.25, 0.0), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(14.2, 0.22, 10.7), Color(0.95, 0.64, 0.10))
		for sx: float in [-5.8, 5.8]:
			for sz: float in [-3.4, 3.4]: _Guardrails._emit_box_to_st(st, Vector3(sx, 2.6, sz), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(0.45, 5.2, 0.45), Color(0.88, 0.88, 0.86))
		_Guardrails._emit_box_to_st(st, Vector3(11.5, 1.7, 0.0), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(4.2, 3.4, 8.5), Color(0.88, 0.88, 0.86))
	elif kind.contains("gantry") or kind.contains("pedestrian_overpass"):
		var sp: float = 16.0 if kind.contains("pedestrian_overpass") else 13.4
		for sx: float in [-sp, sp]: _Guardrails._emit_box_to_st(st, Vector3(sx, 3.6, 0.0), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(1.8 if sp > 14.0 else 0.6, 7.2, 3.0 if sp > 14.0 else 0.6), Color(0.72, 0.75, 0.78))
		_Guardrails._emit_box_to_st(st, Vector3(0.0, 6.8, 0.0), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(sp * 2.0 + 1.0, 0.9, 2.8 if sp > 14.0 else 0.7), Color(0.74, 0.78, 0.82))
		_Guardrails._emit_box_to_st(st, Vector3(0.0, 6.8, 0.45), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(12.0, 1.6, 0.14), Color(0.06, 0.36, 0.68))
	elif kind.contains("bxmd_gate"):
		for sx: float in [-8.9, 8.9]: _Guardrails._emit_box_to_st(st, Vector3(sx, 2.1, 0.0), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(2.6, 4.2, 4.4), Color(0.84, 0.86, 0.88))
		for sx: float in [-8.0, 8.0]: _Guardrails._emit_box_to_st(st, Vector3(sx, 3.7, 0.0), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(0.7, 7.4, 0.9), Color(0.18, 0.44, 0.72))
		_Guardrails._emit_box_to_st(st, Vector3(0.0, 7.1, 0.0), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(18.6, 1.2, 1.4), Color(0.14, 0.38, 0.68))
	elif kind.contains("repair_garage"):
		for sx: float in [-8.4, 8.4]: _Guardrails._emit_box_to_st(st, Vector3(sx, 3.1, 0.0), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(6.8, 6.2, 18.6), Color(0.78, 0.80, 0.82))
		_Guardrails._emit_box_to_st(st, Vector3(0.0, 6.5, 0.0), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(23.6, 0.8, 19.0), Color(0.20, 0.40, 0.66))
		_Guardrails._emit_box_to_st(st, Vector3(0.0, 6.5, 9.6), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(12.0, 1.2, 0.16), Color(0.84, 0.18, 0.14))
	elif kind.contains("metro_suoi_tien"):
		for sz: float in [-34.0, -17.0, 0.0, 17.0, 34.0]: _Guardrails._emit_box_to_st(st, Vector3(0.0, 3.75, sz), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(2.4, 7.5, 2.0), Color(0.76, 0.77, 0.78))
		_Guardrails._emit_box_to_st(st, Vector3(0.0, 8.6, 0.0), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(18.0, 2.4, 76.0), Color(0.84, 0.86, 0.89))
		_Guardrails._emit_box_to_st(st, Vector3(0.0, 12.2, 0.0), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(20.0, 0.8, 72.0), Color(0.18, 0.46, 0.72))
	else:
		_Guardrails._emit_box_to_st(st, Vector3(0.0, 7.0, 9.0), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(54.0, 14.0, 14.0), Color(0.24, 0.42, 0.56))
		_Guardrails._emit_box_to_st(st, Vector3(0.0, 6.1, -1.5), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(56.0, 0.7, 9.0), Color(0.84, 0.86, 0.88))
	st.index(); st.generate_normals()
	var mi: MeshInstance3D = MeshInstance3D.new(); mi.name = "FallbackMesh"; mi.mesh = st.commit()
	mi.mesh.surface_set_material(0, _Mats.make_simple_mat(Color.WHITE, 0.48, 0.18, false)); root.add_child(mi)
	return root

func _build_fallback_batch_mesh(atype: String, road_mats: _Mats) -> Mesh:
	if atype == "street_lamp" or atype == "slalom_cone" or atype.begins_with("qcvn_sign"):
		return _Guardrails.build_fallback_sign_or_structure_mesh(atype, road_mats.mat_lamp_emissive)
	var st: SurfaceTool = SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
	if _is_building_type(atype):
		var h: float = 21.0 if atype.contains("apartment_midrise") else (8.0 if atype.contains("factory_compound") else (6.5 if atype.contains("warehouse") else (13.0 if atype.contains("corner_building") else (10.5 if atype.ends_with("_a") or atype.ends_with("_c") else 13.5))))
		var w: float = 20.0 if atype.contains("factory_compound") else (18.0 if atype.contains("shophouse_row") else (14.0 if atype.contains("apartment_midrise") else (12.0 if atype.contains("warehouse") else (10.0 if atype.contains("corner_building") else 5.2))))
		var d: float = 14.0 if atype.contains("factory_compound") else (11.0 if atype.contains("apartment_midrise") else (10.0 if atype.contains("warehouse") or atype.contains("corner_building") else 9.0))
		var col: Color = Color(0.88, 0.90, 0.94) if atype.contains("apartment_midrise") else (Color(0.82, 0.84, 0.86) if atype.contains("factory_compound") else (Color(0.84, 0.80, 0.72) if atype.ends_with("_a") else (Color(0.78, 0.84, 0.86) if atype.ends_with("_b") else Color(0.88, 0.82, 0.74))))
		var rcol: Color = Color(0.18, 0.36, 0.64) if atype.contains("factory_compound") else Color(0.56, 0.24, 0.18)
		_Guardrails._emit_box_to_st(st, Vector3(0.0, h * 0.5, 0.0), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(w, h, d), col)
		_Guardrails._emit_box_to_st(st, Vector3(0.0, h + 0.3, 0.0), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(w + 0.3, 0.6, d + 0.3), rcol)
	elif atype.contains("sidewalk_life"):
		_Guardrails._emit_box_to_st(st, Vector3(0.0, 0.45, 0.0), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(0.9, 0.7, 0.7), Color(0.18, 0.46, 0.74))
		_Guardrails._emit_box_to_st(st, Vector3(0.0, 1.95, 0.0), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(1.5, 0.22, 1.5), Color(0.86, 0.24, 0.18))
	elif atype.contains("parked_coach"):
		_Guardrails._emit_box_to_st(st, Vector3(0.0, 1.75, 0.0), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(2.5, 3.5, 11.8), Color(0.86, 0.32, 0.12))
	elif atype.contains("bus_shelter"):
		_Guardrails._emit_box_to_st(st, Vector3(0.0, 1.4, 0.0), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(5.8, 2.8, 2.0), Color(0.18, 0.44, 0.76))
	elif atype.contains("parked_street"):
		_Guardrails._emit_box_to_st(st, Vector3(0.0, 0.75, 0.0), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(5.8, 1.5, 1.9), Color(0.68, 0.70, 0.74))
	elif atype.contains("tree") or atype.contains("palm") or atype.contains("shrub"):
		var th: float = 1.2 if atype.contains("shrub") else 4.2; var cs: float = 1.8 if atype.contains("shrub") else 4.6
		if not atype.contains("shrub"): _Guardrails._emit_box_to_st(st, Vector3(0.0, th * 0.5, 0.0), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(0.38, th, 0.38), Color(0.42, 0.32, 0.22))
		_Guardrails._emit_box_to_st(st, Vector3(0.0, th + cs * 0.4, 0.0), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(cs, cs * 0.85, cs), Color(0.22, 0.44, 0.18))
	elif atype.contains("roadwork_barrier"):
		_Guardrails._emit_box_to_st(st, Vector3(0.0, 0.52, 0.0), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(2.2, 1.04, 0.55), Color(0.95, 0.38, 0.08))
	else:
		_Guardrails._emit_box_to_st(st, Vector3(0.0, 4.5, 0.0), Vector3.RIGHT, Vector3.UP, Vector3.FORWARD, Vector3(0.28, 9.0, 0.28), Color(0.68, 0.69, 0.70))
	st.index(); st.generate_normals()
	var m: ArrayMesh = st.commit(); m.surface_set_material(0, _Mats.make_simple_mat(Color.WHITE, 0.78, 0.0, false))
	return m

func _get_box(key: String, sz: Vector3) -> BoxShape3D:
	if not _shared_shapes.has(key):
		var bs: BoxShape3D = BoxShape3D.new(); bs.size = sz; _shared_shapes[key] = bs
	return _shared_shapes[key] as BoxShape3D

func _get_cyl(key: String, rad: float, h: float) -> CylinderShape3D:
	if not _shared_shapes.has(key):
		var cs: CylinderShape3D = CylinderShape3D.new(); cs.radius = rad; cs.height = h; _shared_shapes[key] = cs
	return _shared_shapes[key] as CylinderShape3D

static func _add_col(body: StaticBody3D, shape: Shape3D, xf: Transform3D) -> void:
	var cs: CollisionShape3D = CollisionShape3D.new(); cs.shape = shape; cs.transform = xf; body.add_child(cs)

func _get_countdown_material() -> ShaderMaterial:
	if _countdown_mat != null: return _countdown_mat
	if not ResourceLoader.exists(SHADER_TRAFFIC_COUNTDOWN): return null
	var sh: Resource = ResourceLoader.load(SHADER_TRAFFIC_COUNTDOWN)
	if sh is Shader: _countdown_mat = ShaderMaterial.new(); _countdown_mat.shader = sh as Shader; _countdown_mat.resource_name = "mat_traffic_countdown_live"
	return _countdown_mat

func _bind_countdown_shader_to_mesh(mesh: Mesh) -> void:
	var cd_mat: ShaderMaterial = _get_countdown_material()
	if cd_mat == null or mesh == null: return
	for si: int in range(mesh.get_surface_count()):
		var sm: Material = mesh.surface_get_material(si)
		if sm != null and (sm.resource_name == "mat_traffic_countdown_live" or sm.resource_name.begins_with("mat_traffic_countdown_live")):
			mesh.surface_set_material(si, cd_mat)

static func _enable_vertex_color_albedo(mesh: Mesh) -> void:
	if mesh == null: return
	for si: int in range(mesh.get_surface_count()):
		var sm: Material = mesh.surface_get_material(si)
		if sm is BaseMaterial3D and not (sm as BaseMaterial3D).vertex_color_use_as_albedo:
			var dup: BaseMaterial3D = (sm as BaseMaterial3D).duplicate() as BaseMaterial3D
			if dup != null: dup.vertex_color_use_as_albedo = true; mesh.surface_set_material(si, dup)

static func _batch_has_tints(items: Array) -> bool:
	for iv: Variant in items:
		if iv is Dictionary and (iv as Dictionary).get("tint_rgb", null) is Array and ((iv as Dictionary)["tint_rgb"] as Array).size() >= 3: return true
	return false

static func _is_building_type(atype: String) -> bool:
	return atype.contains("shophouse") or atype.contains("warehouse") or atype.contains("corner_building") or atype.contains("factory_compound") or atype.contains("apartment_midrise")

static func _resolve_vis_range(atype: String) -> float:
	if _is_building_type(atype): return VIS_RANGE_BUILDINGS_M
	if atype.contains("tree") or atype.contains("palm") or atype.contains("pole") or atype == "street_lamp" or atype.contains("median_lamp") or atype.contains("billboard") or atype.contains("traffic_light"):
		return VIS_RANGE_TALL_ASSET_M
	return VIS_RANGE_FINE_ASSET_M

static func _set_node_lod(node: Node, range_end: float) -> void:
	if not node.scene_file_path.is_empty(): node.scene_file_path = ""
	if node is GeometryInstance3D: _Mats.configure_geometry_lod(node as GeometryInstance3D, range_end, GeometryInstance3D.SHADOW_CASTING_SETTING_ON)
	for ch: Node in node.get_children(): _set_node_lod(ch, range_end)
