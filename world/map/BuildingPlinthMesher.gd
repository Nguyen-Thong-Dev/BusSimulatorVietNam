extends RefCounted

# Batched Concrete/Masonry Foundation Plinth Skirts & Ground Contact AO Collars for Real-World Map Engine v2 (v0.2.7).
# Automatically seals downhill corner gaps under sloped buildings AND emits Ground Contact AO Collars
# + W-beam guardrail contact strips using 480 m 2D spatial tiles sharing road_mats.mat_median (+0 DC,
# +0 VRAM, 0 physics collision cost, SHADOW_CASTING_SETTING_OFF, VISUAL_LAYER_WORLD_DETAIL).

const _GC := preload("res://core/GameConstants.gd")
const _Mats := preload("res://world/road/RoadMaterialsFactory.gd")
const _Mesher := preload("res://world/road/RoadSurfaceMesher.gd")
const _DemMesher := preload("res://world/map/DemTerrainMesher.gd")

const TILE_SIZE_M: float = 480.0
const VIS_RANGE_PLINTH_M: float = 520.0
const INSET_M: float = 0.10
const MIN_SPAN_M: float = 1.20
const FLUSH_TOLERANCE_M: float = 0.04
const TOP_TUCK_M: float = 0.14
const CAP_TUCK_M: float = 0.04
const GROUND_EMBED_M: float = 1.20
const MAX_PLINTH_HEIGHT_M: float = 9.0
const UV_SCALE: float = 0.25
const AO_COLLAR_HEIGHT_M: float = 0.22
const AO_COLLAR_FLARE_M: float = 0.45
const AO_GROUND_LIFT_M: float = 0.03
const GUARDRAIL_AO_WIDTH_M: float = 0.45
const GUARDRAIL_AO_LIFT_M: float = 0.025

const COL_TOP: Color = Color(0.56, 0.55, 0.52, 1.0)
const COL_BOT: Color = Color(0.42, 0.41, 0.39, 1.0)
const COL_AO_INNER: Color = Color(0.14, 0.135, 0.125, 1.0)
const COL_AO_OUTER: Color = Color(0.34, 0.33, 0.31, 1.0)
const COL_GUARDRAIL_AO: Color = Color(0.26, 0.25, 0.23, 1.0)

const SKIP_KEYWORDS: PackedStringArray = [
	"highrise", "belt3", "midrise_cluster", "skyline_cluster", "kcn_vertical_silhouette",
	"gantry", "viaduct", "pier", "xbrace", "crane", "barge", "buoy", "canopy",
	"roundabout_park", "roundabout_island", "parapet", "tower",
	"gate", "arch_", "welcome_arch", "bot_plaza", "toll_plaza", "hero_bot_", "bot_trangbom",
	"kit_toe3_roof", "kit_toe3_awning", "kit_toe3_balcony", "grass_vn_",
	"river_reeds", "water_hyacinth", "rooftop_tank", "sidewalk_", "guard_booth",
	"lot_fence", "yard_fence", "pole", "lamp", "sign", "tree", "palm", "shrub", "forest",
	"parked_", "reach_stacker", "trailer", "sedan", "motorbike", "cafe_set", "barrier",
	"billboard", "bollard", "cargo_stack", "utility_cabinet", "planter_curb",
	# Drive-through / open-bay / elevated-concourse heroes on flat paved aprons:
	"tram_xang", "gas_station", "fuel_station", "gara_binh_an", "repair_garage", "garage_bay", "tram_dung",
	"tanphu_bus_station", "bus_station",
	"madagui_fuel_station", "madagui_rest_stop", "madagui_lamdong_border_gantry", "madagui_eco_forest_gate",
	"rest_stop", "border_gantry", "eco_forest_gate",
	"tong_kho_dai_an", "metro_suoi_tien", "pedestrian_overpass",
	"langa_floating_raft", "langa_raft_cluster", "langa_fishing_boat", "langa_old_bridge", "langa_bridge_portal",
	"boulder", "granite", "chevron_cliff",
	"pass_rock_cut_cliff", "pass_gabion_retaining_wall", "deochuoi_summit_viewpoint",
	"deochuoi_escape_ramp_portal", "wild_banana",
	"baoloc_wet_basalt_cliff", "pass_concrete_buttress_wall",
	"baoloc_foot_gateway_gantry", "baoloc_foot_rest_station",
]

# Solid terminal buildings on flat plazas: skip tall foundation box plinths (0 driveway risk),
# while still receiving the low 0.22 m Ground Contact AO collar around their perimeter.
const SKIP_PLINTH_BOX_ONLY_KEYWORDS: PackedStringArray = [
	"bxmd_moi_terminal", "ben_xe_dong_nai_terminal",
]

var _tiles: Dictionary = {}
var _plinth_count: int = 0
var _ao_collar_count: int = 0
var _guardrail_ao_strips: int = 0
var _tri_count: int = 0


func clear() -> void:
	_tiles.clear()
	_plinth_count = 0
	_ao_collar_count = 0
	_guardrail_ao_strips = 0
	_tri_count = 0


func add_footprint(xf: Transform3D, local_aabb: AABB, dem: _DemMesher, kind: String = "") -> void:
	if dem == null or local_aabb.size.length_squared() <= 1e-6:
		return
	if _should_skip_kind(kind):
		return
	var w: float = local_aabb.size.x
	var d: float = local_aabb.size.z
	if w <= 0.2 or d <= 0.2:
		return
	var inset_x: float = minf(INSET_M, maxf(0.0, (w - MIN_SPAN_M) * 0.5))
	var inset_z: float = minf(INSET_M, maxf(0.0, (d - MIN_SPAN_M) * 0.5))
	var x0: float = local_aabb.position.x + inset_x
	var x1: float = local_aabb.position.x + w - inset_x
	var z0: float = local_aabb.position.z + inset_z
	var z1: float = local_aabb.position.z + d - inset_z

	var c0: Vector3 = xf * Vector3(x0, 0.0, z0)
	var c1: Vector3 = xf * Vector3(x1, 0.0, z0)
	var c2: Vector3 = xf * Vector3(x1, 0.0, z1)
	var c3: Vector3 = xf * Vector3(x0, 0.0, z1)
	var center: Vector3 = 0.25 * (c0 + c1 + c2 + c3)
	var base_y: float = xf.origin.y

	var min_gy: float = dem.sample_ground_y(center.x, center.z)
	min_gy = minf(min_gy, dem.sample_ground_y(c0.x, c0.z))
	min_gy = minf(min_gy, dem.sample_ground_y(c1.x, c1.z))
	min_gy = minf(min_gy, dem.sample_ground_y(c2.x, c2.z))
	min_gy = minf(min_gy, dem.sample_ground_y(c3.x, c3.z))
	if not is_finite(min_gy):
		return

	var tk: String = "t%d_%d" % [int(floor(center.x / TILE_SIZE_M)), int(floor(center.z / TILE_SIZE_M))]
	var st: SurfaceTool = _get_tile_st(tk)

	if (not _should_skip_plinth_box_only(kind)) and (base_y - min_gy) > FLUSH_TOLERANCE_M:
		var top_y: float = base_y + TOP_TUCK_M
		var bot_y: float = maxf(min_gy - GROUND_EMBED_M, top_y - MAX_PLINTH_HEIGHT_M)
		var h: float = top_y - bot_y
		if h > 0.05:
			var corners: Array[Vector3] = [c0, c1, c2, c3]
			var v_bot: float = h * UV_SCALE
			for i: int in range(4):
				var pa: Vector3 = corners[i]
				var pb: Vector3 = corners[(i + 1) % 4]
				var edge_xz: Vector3 = Vector3(pb.x - pa.x, 0.0, pb.z - pa.z)
				var edge_len: float = edge_xz.length()
				if edge_len < 0.05:
					continue
				var n_out: Vector3 = Vector3(edge_xz.z, 0.0, -edge_xz.x) / edge_len
				var mid_rel: Vector3 = Vector3(0.5 * (pa.x + pb.x) - center.x, 0.0, 0.5 * (pa.z + pb.z) - center.z)
				if n_out.dot(mid_rel) < 0.0:
					n_out = -n_out
				var u_end: float = edge_len * UV_SCALE
				_Mesher.add_quad_oriented(
					st, Vector3(pa.x, top_y, pa.z), Vector3(pb.x, top_y, pb.z),
					Vector3(pb.x, bot_y, pb.z), Vector3(pa.x, bot_y, pa.z),
					Vector2(0.0, 0.0), Vector2(u_end, 0.0), Vector2(u_end, v_bot), Vector2(0.0, v_bot),
					COL_TOP, COL_TOP, COL_BOT, COL_BOT, n_out
				)
				_tri_count += 2
			var cap_y: float = base_y + CAP_TUCK_M
			_Mesher.add_quad_oriented(
				st,
				Vector3(c0.x, cap_y, c0.z), Vector3(c1.x, cap_y, c1.z),
				Vector3(c2.x, cap_y, c2.z), Vector3(c3.x, cap_y, c3.z),
				Vector2(c0.x * UV_SCALE, c0.z * UV_SCALE), Vector2(c1.x * UV_SCALE, c1.z * UV_SCALE),
				Vector2(c2.x * UV_SCALE, c2.z * UV_SCALE), Vector2(c3.x * UV_SCALE, c3.z * UV_SCALE),
				COL_TOP, COL_TOP, COL_TOP, COL_TOP, Vector3.UP
			)
			_tri_count += 2
			_plinth_count += 1

	var ox0: float = local_aabb.position.x
	var ox1: float = ox0 + w
	var oz0: float = local_aabb.position.z
	var oz1: float = oz0 + d
	var o_pts: Array[Vector3] = [
		xf * Vector3(ox0, 0.0, oz0), xf * Vector3(ox1, 0.0, oz0),
		xf * Vector3(ox1, 0.0, oz1), xf * Vector3(ox0, 0.0, oz1),
	]
	_emit_ao_collar(st, o_pts, center, base_y, dem)


func _emit_ao_collar(st: SurfaceTool, o_pts: Array[Vector3], center: Vector3, base_y: float, dem: _DemMesher) -> void:
	var ns: Array[Vector3] = []
	for i: int in range(4):
		var pa: Vector3 = o_pts[i]
		var pb: Vector3 = o_pts[(i + 1) % 4]
		var exz: Vector3 = Vector3(pb.x - pa.x, 0.0, pb.z - pa.z)
		var elen: float = exz.length()
		if elen < 0.05:
			return
		var n_out: Vector3 = Vector3(exz.z, 0.0, -exz.x) / elen
		var mrel: Vector3 = Vector3(0.5 * (pa.x + pb.x) - center.x, 0.0, 0.5 * (pa.z + pb.z) - center.z)
		if n_out.dot(mrel) < 0.0:
			n_out = -n_out
		ns.append(n_out)
	var out_pts: Array[Vector3] = []
	var foot_in: PackedFloat32Array = PackedFloat32Array()
	var foot_out: PackedFloat32Array = PackedFloat32Array()
	for i: int in range(4):
		var np: Vector3 = ns[(i + 3) % 4]
		var nc: Vector3 = ns[i]
		var ms: Vector3 = np + nc
		var mdir: Vector3 = ms.normalized() if ms.length_squared() > 1e-4 else nc
		var mscale: float = AO_COLLAR_FLARE_M / maxf(0.5, mdir.dot(nc))
		var op: Vector3 = o_pts[i] + mdir * mscale
		out_pts.append(op)
		var gy_i: float = dem.sample_ground_y(o_pts[i].x, o_pts[i].z)
		var fi: float = maxf(gy_i, base_y) if (is_finite(gy_i) and (base_y - gy_i) <= 0.25) else (gy_i if is_finite(gy_i) else base_y)
		var gy_o: float = dem.sample_ground_y(op.x, op.z)
		var fo: float = maxf(gy_o, base_y) if (is_finite(gy_o) and (base_y - gy_o) <= 0.25) else (gy_o if is_finite(gy_o) else fi)
		foot_in.append(fi)
		foot_out.append(fo)
	for i: int in range(4):
		var j: int = (i + 1) % 4
		var elen: float = Vector2(o_pts[j].x - o_pts[i].x, o_pts[j].z - o_pts[i].z).length()
		var vi0: Vector3 = Vector3(o_pts[i].x, foot_in[i] + AO_COLLAR_HEIGHT_M, o_pts[i].z)
		var vi1: Vector3 = Vector3(o_pts[j].x, foot_in[j] + AO_COLLAR_HEIGHT_M, o_pts[j].z)
		var vo1: Vector3 = Vector3(out_pts[j].x, foot_out[j] + AO_GROUND_LIFT_M, out_pts[j].z)
		var vo0: Vector3 = Vector3(out_pts[i].x, foot_out[i] + AO_GROUND_LIFT_M, out_pts[i].z)
		var u_end: float = elen * UV_SCALE
		var cn: Vector3 = (ns[i] * 0.42 + Vector3.UP * 0.91).normalized()
		_Mesher.add_quad_oriented(
			st, vi0, vi1, vo1, vo0,
			Vector2(0.0, 0.0), Vector2(u_end, 0.0), Vector2(u_end, 0.08), Vector2(0.0, 0.08),
			COL_AO_INNER, COL_AO_INNER, COL_AO_OUTER, COL_AO_OUTER, cn
		)
		_tri_count += 2
	_ao_collar_count += 1


func add_guardrail_contact_strip(p0: Vector3, p1: Vector3, right_v: Vector3, up_v: Vector3) -> void:
	if p0.distance_squared_to(p1) <= 1e-4:
		return
	var mid: Vector3 = 0.5 * (p0 + p1)
	var tk: String = "t%d_%d" % [int(floor(mid.x / TILE_SIZE_M)), int(floor(mid.z / TILE_SIZE_M))]
	var st: SurfaceTool = _get_tile_st(tk)
	var r: Vector3 = (right_v.normalized() if right_v.length_squared() > 1e-6 else Vector3.RIGHT) * (GUARDRAIL_AO_WIDTH_M * 0.5)
	var u: Vector3 = up_v.normalized() if up_v.length_squared() > 1e-6 else Vector3.UP
	var lift: Vector3 = u * GUARDRAIL_AO_LIFT_M
	var slen: float = p0.distance_to(p1) * UV_SCALE
	_Mesher.add_quad_oriented(
		st, p0 - r + lift, p1 - r + lift, p1 + r + lift, p0 + r + lift,
		Vector2(0.0, 0.0), Vector2(0.0, slen), Vector2(0.12, slen), Vector2(0.12, 0.0),
		COL_GUARDRAIL_AO, COL_GUARDRAIL_AO, COL_GUARDRAIL_AO, COL_GUARDRAIL_AO, u
	)
	_tri_count += 2
	_guardrail_ao_strips += 1


func commit_plinths(parent: Node3D, road_mats: _Mats, stats: Dictionary) -> void:
	if parent == null or _tiles.is_empty():
		return
	if not stats.has("estimated_world_draw_calls"):
		stats["estimated_world_draw_calls"] = 0
	var mat: Material = (
		road_mats.mat_median if (road_mats != null and road_mats.mat_median != null)
		else _Mats.make_simple_mat(Color(0.54, 0.53, 0.50, 1.0), 0.91, 0.0, false)
	)
	var plinth_root: Node3D = Node3D.new()
	plinth_root.name = "BuildingFoundationPlinths"
	parent.add_child(plinth_root)
	var keys: Array = _tiles.keys()
	keys.sort()
	for kv: Variant in keys:
		var tk: String = str(kv)
		var mi: MeshInstance3D = _Mesher.commit_mesh_instance(
			_tiles[tk] as SurfaceTool, mat, "median", "FoundationPlinths_%s" % tk,
			plinth_root, VIS_RANGE_PLINTH_M, GeometryInstance3D.SHADOW_CASTING_SETTING_OFF, false, stats
		)
		if mi != null:
			mi.layers = _GC.VISUAL_LAYER_WORLD_DETAIL
	stats["building_plinths"] = int(stats.get("building_plinths", 0)) + _plinth_count
	stats["building_ao_collars"] = int(stats.get("building_ao_collars", 0)) + _ao_collar_count
	stats["guardrail_ao_strips"] = int(stats.get("guardrail_ao_strips", 0)) + _guardrail_ao_strips
	stats["building_plinth_triangles"] = int(stats.get("building_plinth_triangles", 0)) + _tri_count


func _get_tile_st(tk: String) -> SurfaceTool:
	if not _tiles.has(tk):
		var st: SurfaceTool = SurfaceTool.new()
		st.begin(Mesh.PRIMITIVE_TRIANGLES)
		_tiles[tk] = st
	return _tiles[tk] as SurfaceTool


static func _should_skip_kind(kind: String) -> bool:
	var k: String = kind.strip_edges().to_lower()
	if k.is_empty():
		return false
	for kw: String in SKIP_KEYWORDS:
		if k.contains(kw):
			return true
	return false


static func _should_skip_plinth_box_only(kind: String) -> bool:
	var k: String = kind.strip_edges().to_lower()
	if k.is_empty():
		return false
	for kw: String in SKIP_PLINTH_BOX_ONLY_KEYWORDS:
		if k.contains(kw):
			return true
	return false
