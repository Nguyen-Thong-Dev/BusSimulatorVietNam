extends RefCounted

# Batched Concrete/Masonry Foundation Plinth Skirts for Real-World Map Engine v2 (v0.2.4).
# Automatically seals downhill corner gaps under grounded buildings & solid hero landmarks
# on sloped terrain using 480 m 2D spatial tiles sharing road_mats.mat_median (+0 VRAM,
# 0 physics collision cost, SHADOW_CASTING_SETTING_OFF, bsvn_mat_key = "median").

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

const COL_TOP: Color = Color(0.56, 0.55, 0.52, 1.0)
const COL_BOT: Color = Color(0.42, 0.41, 0.39, 1.0)

const SKIP_KEYWORDS: PackedStringArray = [
	"highrise", "belt3", "gantry", "viaduct", "pier", "xbrace", "crane",
	"barge", "buoy", "canopy", "gate", "roundabout_park", "parapet", "tower",
	"pole", "lamp", "sign", "tree", "palm", "shrub", "forest", "parked_",
	"reach_stacker", "trailer", "sedan", "motorbike", "cafe_set", "barrier",
	"billboard", "bollard", "cargo_stack", "utility_cabinet", "planter_curb",
	# Drive-through / open-bay / elevated-concourse heroes on flat paved aprons:
	"tram_xang", "gas_station", "gara_binh_an", "repair_garage", "tram_dung",
	"tong_kho_dai_an", "bxmd_moi_terminal", "metro_suoi_tien", "pedestrian_overpass",
]

var _tiles: Dictionary = {}
var _plinth_count: int = 0
var _tri_count: int = 0


func clear() -> void:
	_tiles.clear()
	_plinth_count = 0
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
	if not is_finite(min_gy) or (base_y - min_gy) <= FLUSH_TOLERANCE_M:
		return

	var top_y: float = base_y + TOP_TUCK_M
	var bot_y: float = maxf(min_gy - GROUND_EMBED_M, top_y - MAX_PLINTH_HEIGHT_M)
	var h: float = top_y - bot_y
	if h <= 0.05:
		return

	var tk: String = "t%d_%d" % [int(floor(center.x / TILE_SIZE_M)), int(floor(center.z / TILE_SIZE_M))]
	var st: SurfaceTool = _get_tile_st(tk)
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
		var vt0: Vector3 = Vector3(pa.x, top_y, pa.z)
		var vt1: Vector3 = Vector3(pb.x, top_y, pb.z)
		var vb1: Vector3 = Vector3(pb.x, bot_y, pb.z)
		var vb0: Vector3 = Vector3(pa.x, bot_y, pa.z)
		var u_end: float = edge_len * UV_SCALE
		_Mesher.add_quad_oriented(
			st, vt0, vt1, vb1, vb0,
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
