extends RefCounted

# Active Frontier Turnaround Plaza Advisory Zone (v0.2.0 — ADR-0008, contracts/world_routes.md Sec 5).
# Displays a crisp non-blocking bilingual advisory banner when the coach enters the end-of-segment
# turnaround plaza (e.g. East Bank of Cau Dong Nai at s = 4,550 m in seg_01) and renders a single-DC
# glowing ground turnaround loop ring (Y + 0.04m, shadow OFF, 0 colliders).

const VISUAL_Y_OFFSET_M: float = 0.04
const RING_STRIP_WIDTH_M: float = 0.36
const RING_SEGMENTS: int = 36
const VERTICAL_TOLERANCE_M: float = 5.0
const DEFAULT_RADIUS_M: float = 20.0
const VISUAL_RANGE_END_M: float = 260.0

const COLOR_IDLE_SKY_AMBER: Color = Color(0.96, 0.72, 0.24, 0.64)
const COLOR_ACTIVE_CYAN: Color = Color(0.30, 0.88, 1.00, 0.82)

const DEFAULT_LABEL_VI: String = "Khu Quay Đầu — Bờ Đông Đồng Nai"
const DEFAULT_LABEL_EN: String = "Turnaround Plaza — Dong Nai East Bank"
const DEFAULT_HINT_VI: String = "Cuối phân đoạn seg_01 (Bờ Đông Đồng Nai) — Quay đầu về Bến xe Miền Đông Mới"
const DEFAULT_HINT_EN: String = "End of seg_01 (Dong Nai East Bank) — Loop back to Mien Dong Terminal"

var trigger_id: String = "turnaround_seg_01"
var sector_id: String = ""
var pos: Vector3 = Vector3.ZERO
var yaw_rad: float = 0.0
var radius_m: float = DEFAULT_RADIUS_M
var half_extents: Vector2 = Vector2(DEFAULT_RADIUS_M, DEFAULT_RADIUS_M)
var use_box_bounds: bool = false
var label_vi: String = DEFAULT_LABEL_VI
var label_en: String = DEFAULT_LABEL_EN
var action_vi: String = "Quay Đầu"
var action_en: String = "Turn Around"
var hint_vi: String = DEFAULT_HINT_VI
var hint_en: String = DEFAULT_HINT_EN

var _ring_mesh_node: MeshInstance3D = null
var _ring_mesh: ArrayMesh = null
var _ring_mat: StandardMaterial3D = null
var _last_color: Color = Color(-1.0, -1.0, -1.0, -1.0)


func configure(cfg: Dictionary, p_sector_id: String = "") -> void:
	sector_id = p_sector_id.strip_edges()
	var raw_id: String = str(cfg.get("trigger_id", cfg.get("id", trigger_id))).strip_edges()
	if not raw_id.is_empty():
		trigger_id = raw_id
	pos = _parse_pos(cfg, pos)
	yaw_rad = _parse_yaw_rad(cfg, yaw_rad)

	use_box_bounds = false
	if cfg.has("radius_m"):
		radius_m = maxf(float(cfg["radius_m"]), 6.0)
		half_extents = Vector2(radius_m, radius_m)
	elif cfg.has("half_extents") or cfg.has("half_width_m") or cfg.has("width_m"):
		half_extents = _parse_half_extents(cfg, half_extents)
		radius_m = maxf(minf(half_extents.x, half_extents.y), 6.0)
		use_box_bounds = true
	else:
		radius_m = DEFAULT_RADIUS_M
		half_extents = Vector2(radius_m, radius_m)

	var l_vi: String = str(cfg.get("label_vi", "")).strip_edges()
	var l_en: String = str(cfg.get("label_en", "")).strip_edges()
	if not l_vi.is_empty():
		label_vi = l_vi
	if not l_en.is_empty():
		label_en = l_en

	var a_vi: String = str(cfg.get("action_vi", "")).strip_edges()
	var a_en: String = str(cfg.get("action_en", "")).strip_edges()
	if not a_vi.is_empty():
		action_vi = a_vi
	if not a_en.is_empty():
		action_en = a_en

	var h_vi: String = str(cfg.get("hint_vi", cfg.get("banner_vi", ""))).strip_edges()
	var h_en: String = str(cfg.get("hint_en", cfg.get("banner_en", ""))).strip_edges()
	if not h_vi.is_empty():
		hint_vi = h_vi
	if not h_en.is_empty():
		hint_en = h_en


func build_visual(container: Node3D) -> MeshInstance3D:
	cleanup(true)
	if container == null or not is_instance_valid(container):
		return null

	var visual_r: float = clampf(radius_m * 0.85, 8.0, 22.0)
	_ring_mesh = _build_turnaround_ring_mesh(visual_r, RING_STRIP_WIDTH_M, RING_SEGMENTS)
	_ring_mat = StandardMaterial3D.new()
	_ring_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_ring_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_ring_mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	_ring_mat.albedo_color = COLOR_IDLE_SKY_AMBER
	_last_color = COLOR_IDLE_SKY_AMBER

	_ring_mesh_node = MeshInstance3D.new()
	_ring_mesh_node.name = "TurnaroundVisual_%s" % trigger_id
	_ring_mesh_node.mesh = _ring_mesh
	_ring_mesh_node.material_override = _ring_mat
	_ring_mesh_node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_ring_mesh_node.layers = GameConstants.VISUAL_LAYER_WORLD
	_ring_mesh_node.visibility_range_end = VISUAL_RANGE_END_M
	_ring_mesh_node.position = Vector3(pos.x, pos.y + VISUAL_Y_OFFSET_M, pos.z)
	_ring_mesh_node.rotation = Vector3(0.0, yaw_rad, 0.0)
	container.add_child(_ring_mesh_node)
	return _ring_mesh_node


func contains_point(world_pos: Vector3) -> bool:
	if absf(world_pos.y - pos.y) > VERTICAL_TOLERANCE_M:
		return false
	var dx: float = world_pos.x - pos.x
	var dz: float = world_pos.z - pos.z
	if use_box_bounds:
		var c: float = cos(yaw_rad)
		var s: float = sin(yaw_rad)
		var local_x: float = dx * c - dz * s
		var local_z: float = dx * s + dz * c
		return absf(local_x) <= half_extents.x and absf(local_z) <= half_extents.y
	return (dx * dx + dz * dz) <= (radius_m * radius_m)


func evaluate(bus_pos: Vector3) -> Dictionary:
	if not contains_point(bus_pos):
		return {}
	return {
		"trigger_id": trigger_id,
		"kind": "turnaround",
		"label_vi": label_vi,
		"label_en": label_en,
		"action_vi": action_vi,
		"action_en": action_en,
		"can_trigger": false,
		"hint_vi": hint_vi,
		"hint_en": hint_en,
	}


func step_visual(_delta: float, is_inside: bool) -> void:
	if _ring_mat == null:
		return
	var target: Color = COLOR_ACTIVE_CYAN if is_inside else COLOR_IDLE_SKY_AMBER
	if not target.is_equal_approx(_last_color):
		_ring_mat.albedo_color = target
		_last_color = target


func get_visual_node() -> MeshInstance3D:
	return _ring_mesh_node


func get_draw_call_count() -> int:
	return 1 if (_ring_mesh_node != null and is_instance_valid(_ring_mesh_node)) else 0


func cleanup(free_nodes: bool = true) -> void:
	if free_nodes and _ring_mesh_node != null and is_instance_valid(_ring_mesh_node):
		if _ring_mesh_node.get_parent() != null:
			_ring_mesh_node.get_parent().remove_child(_ring_mesh_node)
		_ring_mesh_node.free()
	_ring_mesh_node = null
	_ring_mesh = null
	_ring_mat = null
	_last_color = Color(-1.0, -1.0, -1.0, -1.0)


static func _build_turnaround_ring_mesh(outer_r: float, strip_w: float, seg_count: int) -> ArrayMesh:
	var inner_r: float = maxf(outer_r - strip_w, 1.0)
	var n: int = maxi(seg_count, 16)
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	st.set_normal(Vector3.UP)
	# Dashed perimeter turnaround guide arc merged into a single surface (1 DC total)
	for i: int in range(n):
		if i % 3 == 2:
			continue
		var a0: float = TAU * float(i) / float(n)
		var a1: float = TAU * float(i + 1) / float(n)
		var p0 := Vector3(cos(a0) * inner_r, 0.0, sin(a0) * inner_r)
		var p1 := Vector3(cos(a0) * outer_r, 0.0, sin(a0) * outer_r)
		var p2 := Vector3(cos(a1) * outer_r, 0.0, sin(a1) * outer_r)
		var p3 := Vector3(cos(a1) * inner_r, 0.0, sin(a1) * inner_r)
		st.add_vertex(p0); st.add_vertex(p1); st.add_vertex(p2)
		st.add_vertex(p0); st.add_vertex(p2); st.add_vertex(p3)
	st.index()
	return st.commit()


static func _parse_pos(cfg: Dictionary, fallback: Vector3) -> Vector3:
	var raw: Variant = cfg.get("pos", null)
	if raw is Vector3:
		return raw as Vector3
	if raw is Array and (raw as Array).size() >= 3:
		var arr: Array = raw as Array
		return Vector3(float(arr[0]), float(arr[1]), float(arr[2]))
	if raw is Dictionary:
		var d: Dictionary = raw as Dictionary
		return Vector3(float(d.get("x", fallback.x)), float(d.get("y", fallback.y)), float(d.get("z", fallback.z)))
	if cfg.has("x") or cfg.has("z"):
		return Vector3(float(cfg.get("x", fallback.x)), float(cfg.get("y", fallback.y)), float(cfg.get("z", fallback.z)))
	return fallback


static func _parse_yaw_rad(cfg: Dictionary, fallback: float) -> float:
	if cfg.has("yaw_rad"):
		return float(cfg["yaw_rad"])
	if cfg.has("yaw_deg"):
		return deg_to_rad(float(cfg["yaw_deg"]))
	return fallback


static func _parse_half_extents(cfg: Dictionary, fallback: Vector2) -> Vector2:
	var raw: Variant = cfg.get("half_extents", null)
	if raw is Vector2:
		var v: Vector2 = raw as Vector2
		return Vector2(maxf(v.x, 4.0), maxf(v.y, 4.0))
	if raw is Array and (raw as Array).size() >= 2:
		var arr: Array = raw as Array
		return Vector2(maxf(float(arr[0]), 4.0), maxf(float(arr[1]), 4.0))
	if raw is Dictionary:
		var d: Dictionary = raw as Dictionary
		return Vector2(maxf(float(d.get("x", fallback.x)), 4.0), maxf(float(d.get("z", d.get("y", fallback.y))), 4.0))
	if cfg.has("half_width_m") or cfg.has("half_length_m"):
		return Vector2(maxf(float(cfg.get("half_width_m", fallback.x)), 4.0), maxf(float(cfg.get("half_length_m", fallback.y)), 4.0))
	if cfg.has("width_m") or cfg.has("length_m"):
		return Vector2(maxf(float(cfg.get("width_m", fallback.x * 2.0)) * 0.5, 4.0), maxf(float(cfg.get("length_m", fallback.y * 2.0)) * 0.5, 4.0))
	return fallback
