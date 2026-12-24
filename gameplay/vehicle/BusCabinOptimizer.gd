extends RefCounted

# Cabin MultiMesh Batcher & Standardized Socket Registry (v0.1.17)
# Extracts and caches all 45 passenger seat anchors (40 individual + 5 rear bench),
# merges 40 seats + 14 curtains under Socket_CabinInterior into 3 MultiMeshInstance3D
# nodes (134 -> 5 DC, cast_shadow = OFF, layers = VISUAL_LAYER_WORLD),
# and discovers/caches all 10 Socket_* attachment markers.

const REQUIRED_SOCKETS: Array[String] = [
	"Socket_Emblem_Front",
	"Socket_Emblem_Rear",
	"Socket_CabinInterior",
	"Socket_Grille",
	"Socket_SunVisor",
	"Socket_LedBoard",
	"Socket_PlateFront",
	"Socket_PlateRear",
	"Socket_Mirrors",
	"Socket_RoofAC",
]

const REAR_BENCH_SEAT_XS: Array[float] = [-0.92, -0.46, 0.0, 0.46, 0.92]
const REAR_BENCH_SEAT_Y: float = 1.44
const REAR_BENCH_SEAT_Z: float = 5.06

var _sockets: Dictionary = {}
var _cabin_socket: Node3D = null
var _passenger_seat_anchors: Array[Transform3D] = []
var _cabin_multimesh_stats: Dictionary = {}


func cleanup() -> void:
	_sockets.clear()
	_cabin_socket = null
	_passenger_seat_anchors.clear()
	_cabin_multimesh_stats.clear()


func resolve_bus_data(bus_id: String) -> Dictionary:
	var req_id: String = bus_id.strip_edges()
	if req_id.is_empty():
		req_id = ProfileState.active_bus_id if ProfileState != null else GameConstants.DEFAULT_PRIMARY_BUS_ID
	if req_id.is_empty():
		req_id = GameConstants.DEFAULT_PRIMARY_BUS_ID
	if DataCatalog != null:
		var data: Dictionary = DataCatalog.get_bus_by_id(req_id)
		if data.is_empty():
			data = DataCatalog.get_default_bus()
		if not data.is_empty():
			return data
	return _load_fallback_bus_data(req_id)


func instantiate_bus_visual(physics: Node3D, bus_data: Dictionary, prev_visual: Node3D) -> Node3D:
	if prev_visual != null and is_instance_valid(prev_visual):
		var p: Node = prev_visual.get_parent()
		if p != null:
			p.remove_child(prev_visual)
		prev_visual.free()

	var visual: Node3D = null
	var glb_path: String = str(bus_data.get("glb_path", GameConstants.DEFAULT_PRIMARY_BUS_GLB))
	if ResourceLoader.exists(glb_path):
		var packed: Resource = ResourceLoader.load(glb_path)
		if packed is PackedScene:
			var inst: Node = (packed as PackedScene).instantiate()
			if inst is Node3D:
				visual = inst as Node3D
	if visual == null:
		push_warning("[BusController] GLB asset missing or failed to load: %s" % glb_path)
		visual = Node3D.new()
	visual.name = "BusVisual"
	if physics != null:
		physics.add_child(visual)
	return visual


func _load_fallback_bus_data(req_id: String) -> Dictionary:
	if not FileAccess.file_exists("res://data/buses.json"):
		return {}
	var f: FileAccess = FileAccess.open("res://data/buses.json", FileAccess.READ)
	if f == null:
		return {}
	var parsed: Variant = JSON.parse_string(f.get_as_text())
	f.close()
	if not (parsed is Dictionary):
		return {}
	var arr: Variant = (parsed as Dictionary).get("buses", [])
	if arr is Array:
		for item: Variant in (arr as Array):
			if item is Dictionary and str((item as Dictionary).get("id", "")) == req_id:
				return item as Dictionary
		if not (arr as Array).is_empty() and (arr as Array)[0] is Dictionary:
			return (arr as Array)[0] as Dictionary
	return {}


func optimize_cabin(bus_visual: Node3D) -> void:
	_passenger_seat_anchors.clear()
	_cabin_socket = null
	_cabin_multimesh_stats = {
		"seats_merged": 0,
		"curtains_l_merged": 0,
		"curtains_r_merged": 0,
		"seat_anchors": 0,
		"draw_calls_before": 0,
		"draw_calls_after": 0,
	}
	if bus_visual == null:
		return

	_cabin_socket = bus_visual.find_child("Socket_CabinInterior", true, false) as Node3D
	var search_root: Node3D = _cabin_socket if _cabin_socket != null else bus_visual

	var seat_nodes: Array[MeshInstance3D] = []
	var curt_l_nodes: Array[MeshInstance3D] = []
	var curt_r_nodes: Array[MeshInstance3D] = []
	_collect_cabin_instanced_meshes(search_root, seat_nodes, curt_l_nodes, curt_r_nodes)

	seat_nodes.sort_custom(func(a: MeshInstance3D, b: MeshInstance3D) -> bool: return a.name < b.name)
	curt_l_nodes.sort_custom(func(a: MeshInstance3D, b: MeshInstance3D) -> bool: return a.name < b.name)
	curt_r_nodes.sort_custom(func(a: MeshInstance3D, b: MeshInstance3D) -> bool: return a.name < b.name)

	# Record all 40 individual passenger seat transforms + 5 derived Rear Bench anchors = 45 total
	for sn: MeshInstance3D in seat_nodes:
		_passenger_seat_anchors.append(_compute_transform_in_ancestor(sn, bus_visual))
	for x_seat: float in REAR_BENCH_SEAT_XS:
		_passenger_seat_anchors.append(Transform3D(Basis.IDENTITY, Vector3(x_seat, REAR_BENCH_SEAT_Y, REAR_BENCH_SEAT_Z)))

	var dc_before: int = 0
	var dc_after: int = 0

	if not seat_nodes.is_empty():
		var seat_surfs: int = seat_nodes[0].mesh.get_surface_count() if seat_nodes[0].mesh != null else 1
		dc_before += seat_nodes.size() * seat_surfs
		if _build_multimesh_from_nodes(search_root, "CabinSeatsMultiMesh", seat_nodes):
			dc_after += seat_surfs

	if not curt_l_nodes.is_empty():
		var cl_surfs: int = curt_l_nodes[0].mesh.get_surface_count() if curt_l_nodes[0].mesh != null else 1
		dc_before += curt_l_nodes.size() * cl_surfs
		if _build_multimesh_from_nodes(search_root, "CabinCurtainsLMultiMesh", curt_l_nodes):
			dc_after += cl_surfs

	if not curt_r_nodes.is_empty():
		var cr_surfs: int = curt_r_nodes[0].mesh.get_surface_count() if curt_r_nodes[0].mesh != null else 1
		dc_before += curt_r_nodes.size() * cr_surfs
		if _build_multimesh_from_nodes(search_root, "CabinCurtainsRMultiMesh", curt_r_nodes):
			dc_after += cr_surfs

	_cabin_multimesh_stats = {
		"seats_merged": seat_nodes.size(),
		"curtains_l_merged": curt_l_nodes.size(),
		"curtains_r_merged": curt_r_nodes.size(),
		"seat_anchors": _passenger_seat_anchors.size(),
		"draw_calls_before": dc_before,
		"draw_calls_after": dc_after,
	}


func register_sockets(bus_visual: Node3D) -> void:
	_sockets.clear()
	if bus_visual == null:
		return
	for s_name: String in REQUIRED_SOCKETS:
		var sn: Node3D = bus_visual.find_child(s_name, true, false) as Node3D
		if sn != null:
			_sockets[s_name] = sn


func set_cabin_visible(is_visible: bool) -> void:
	if _cabin_socket != null and is_instance_valid(_cabin_socket):
		_cabin_socket.visible = is_visible


func get_passenger_seat_anchors() -> Array[Transform3D]:
	return _passenger_seat_anchors


func get_cabin_multimesh_stats() -> Dictionary:
	return _cabin_multimesh_stats.duplicate()


func get_socket_node(socket_name: String) -> Node3D:
	var n: Variant = _sockets.get(socket_name, null)
	return n as Node3D if n is Node3D and is_instance_valid(n) else null


func get_all_socket_names() -> PackedStringArray:
	var out := PackedStringArray()
	for k: Variant in _sockets.keys():
		out.append(str(k))
	return out


func _collect_cabin_instanced_meshes(
	node: Node,
	seat_nodes: Array[MeshInstance3D],
	curt_l_nodes: Array[MeshInstance3D],
	curt_r_nodes: Array[MeshInstance3D]
) -> void:
	for child: Node in node.get_children():
		if child is MeshInstance3D:
			var nm: String = child.name
			if (nm.begins_with("Seat_L") or nm.begins_with("Seat_R")) and nm != "Seat_RearBench_5":
				seat_nodes.append(child as MeshInstance3D)
			elif nm.begins_with("Cabin_Curtain_L"):
				curt_l_nodes.append(child as MeshInstance3D)
			elif nm.begins_with("Cabin_Curtain_R"):
				curt_r_nodes.append(child as MeshInstance3D)
		_collect_cabin_instanced_meshes(child, seat_nodes, curt_l_nodes, curt_r_nodes)


func _build_multimesh_from_nodes(parent_root: Node3D, mm_name: String, nodes: Array[MeshInstance3D]) -> bool:
	if nodes.is_empty() or nodes[0].mesh == null:
		return false
	var shared_mesh: Mesh = nodes[0].mesh
	var base_aabb: AABB = shared_mesh.get_aabb()
	var count: int = nodes.size()

	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = shared_mesh
	mm.instance_count = count

	var combined_aabb := AABB()
	var has_aabb: bool = false
	for i: int in range(count):
		var xf_rel: Transform3D = _compute_transform_in_ancestor(nodes[i], parent_root)
		mm.set_instance_transform(i, xf_rel)
		var inst_aabb: AABB = _transform_aabb(base_aabb, xf_rel)
		if not has_aabb:
			combined_aabb = inst_aabb
			has_aabb = true
		else:
			combined_aabb = combined_aabb.merge(inst_aabb)

	var mmi := MultiMeshInstance3D.new()
	mmi.name = mm_name
	mmi.multimesh = mm
	mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mmi.layers = GameConstants.VISUAL_LAYER_WORLD
	if has_aabb:
		mmi.custom_aabb = combined_aabb
	parent_root.add_child(mmi)

	# Immediately detach and free the individual source MeshInstance3D nodes (0 orphans)
	for n: MeshInstance3D in nodes:
		var p: Node = n.get_parent()
		if p != null:
			p.remove_child(n)
		n.free()
	return true


func _compute_transform_in_ancestor(node: Node3D, ancestor: Node3D) -> Transform3D:
	var xf: Transform3D = Transform3D.IDENTITY
	var cur: Node = node
	while cur != null and cur != ancestor:
		if cur is Node3D:
			xf = (cur as Node3D).transform * xf
		cur = cur.get_parent()
	return xf


func _transform_aabb(box: AABB, xf: Transform3D) -> AABB:
	var p0: Vector3 = box.position
	var sz: Vector3 = box.size
	var out := AABB(xf * p0, Vector3.ZERO)
	for ix: int in range(2):
		for iy: int in range(2):
			for iz: int in range(2):
				var corner := Vector3(
					p0.x + (sz.x if ix == 1 else 0.0),
					p0.y + (sz.y if iy == 1 else 0.0),
					p0.z + (sz.z if iz == 1 else 0.0)
				)
				out = out.expand(xf * corner)
	return out
