extends RefCounted

# Vietnamese Multi-Lane BOT ETC Toll Gate Trigger (v0.2.0 — ADR-0008, contracts/world_routes.md Sec 5).
# Builds a 3D red/white striped pivoting barrier arm with StaticBody3D on LAYER_TOLL_AND_GATE
# that automatically lifts to +82 deg over 0.65s when a coach approaches <= 35 km/h,
# emits EventBus.toll_paid(station_id, fee_vnd), and closes gently 5.0s after the lane clears.

enum GateState {
	CLOSED = 0,
	OPENING = 1,
	OPEN = 2,
	CLOSING = 3,
}

const VERTICAL_TOLERANCE_M: float = 4.5
const DEFAULT_LANE_WIDTH_M: float = 4.2
const DEFAULT_FEE_VND: int = 45000
const DEFAULT_ARM_OPEN_DEG: float = 82.0
const DEFAULT_OPEN_DURATION_SEC: float = 0.65
const DEFAULT_CLOSE_DURATION_SEC: float = 0.90
const DEFAULT_CLOSE_DELAY_SEC: float = 5.0
const BAR_PIVOT_HEIGHT_M: float = 1.05
const BAR_HEIGHT_M: float = 0.11
const BAR_DEPTH_M: float = 0.07
const STRIPE_SEGMENTS: int = 8
const VISUAL_RANGE_END_M: float = 260.0

const COLOR_STRIPE_RED: Color = Color(0.88, 0.14, 0.14, 1.0)
const COLOR_STRIPE_WHITE: Color = Color(0.95, 0.95, 0.95, 1.0)
const COLOR_POST_NAVY: Color = Color(0.14, 0.20, 0.30, 1.0)

const HINT_SLOW_VI: String = "Giảm tốc dưới 35 km/h để mở cần chắn ETC"
const HINT_SLOW_EN: String = "Slow below 35 km/h to open ETC barrier"
const HINT_OPEN_VI: String = "ETC đã trừ phí — Mời xe qua trạm"
const HINT_OPEN_EN: String = "ETC toll cleared — Proceed through lane"

var trigger_id: String = "bot_lane_01"
var station_id: String = "bot_station_01"
var sector_id: String = ""
var pos: Vector3 = Vector3.ZERO
var yaw_rad: float = 0.0
var half_extents: Vector2 = Vector2(3.5, 14.0)
var lane_width_m: float = DEFAULT_LANE_WIDTH_M
var fee_vnd: int = DEFAULT_FEE_VND
var arm_open_deg: float = DEFAULT_ARM_OPEN_DEG
var open_duration_sec: float = DEFAULT_OPEN_DURATION_SEC
var close_duration_sec: float = DEFAULT_CLOSE_DURATION_SEC
var close_delay_sec: float = DEFAULT_CLOSE_DELAY_SEC
var label_vi: String = "Trạm Thu Phí BOT (ETC)"
var label_en: String = "BOT Toll Gate (ETC)"
var action_vi: String = "Thu Phí ETC"
var action_en: String = "ETC Toll Pass"

var _state: int = GateState.CLOSED
var _arm_angle_deg: float = 0.0
var _clear_timer: float = 0.0
var _toll_charged_this_cycle: bool = false

var _root: Node3D = null
var _post_mesh_node: MeshInstance3D = null
var _arm_pivot: Node3D = null
var _arm_mesh_node: MeshInstance3D = null
var _arm_body: StaticBody3D = null
var _arm_shape: CollisionShape3D = null
var _post_mesh: BoxMesh = null
var _post_mat: StandardMaterial3D = null
var _arm_mesh: ArrayMesh = null
var _arm_mat: StandardMaterial3D = null
var _box_shape: BoxShape3D = null


func configure(cfg: Dictionary, p_sector_id: String = "") -> void:
	sector_id = p_sector_id.strip_edges()
	var raw_id: String = str(cfg.get("trigger_id", cfg.get("id", trigger_id))).strip_edges()
	if not raw_id.is_empty():
		trigger_id = raw_id
	var raw_st: String = str(cfg.get("station_id", trigger_id)).strip_edges()
	station_id = raw_st if not raw_st.is_empty() else trigger_id

	pos = _parse_pos(cfg, pos)
	yaw_rad = _parse_yaw_rad(cfg, yaw_rad)
	half_extents = _parse_half_extents(cfg, half_extents)
	lane_width_m = clampf(float(cfg.get("lane_width_m", lane_width_m)), 3.2, 6.5)
	fee_vnd = maxi(int(cfg.get("fee_vnd", DEFAULT_FEE_VND)), 0)
	arm_open_deg = clampf(float(cfg.get("arm_open_deg", DEFAULT_ARM_OPEN_DEG)), 65.0, 89.0)
	open_duration_sec = maxf(float(cfg.get("open_duration_sec", DEFAULT_OPEN_DURATION_SEC)), 0.15)
	close_duration_sec = maxf(float(cfg.get("close_duration_sec", DEFAULT_CLOSE_DURATION_SEC)), 0.25)
	close_delay_sec = maxf(float(cfg.get("close_delay_sec", DEFAULT_CLOSE_DELAY_SEC)), 1.0)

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


func build_visual(container: Node3D) -> Node3D:
	cleanup(true)
	if container == null or not is_instance_valid(container):
		return null

	_root = Node3D.new()
	_root.name = "BotLane_%s" % trigger_id
	_root.position = pos
	_root.rotation = Vector3(0.0, yaw_rad, 0.0)
	container.add_child(_root)

	# Motorized barrier housing post on left (driver) side of lane
	var post_x: float = -(lane_width_m * 0.5 + 0.30)
	_post_mesh = BoxMesh.new()
	_post_mesh.size = Vector3(0.40, 1.24, 0.40)
	_post_mat = StandardMaterial3D.new()
	_post_mat.albedo_color = COLOR_POST_NAVY
	_post_mat.roughness = 0.55
	_post_mesh_node = MeshInstance3D.new()
	_post_mesh_node.name = "BarrierPost"
	_post_mesh_node.mesh = _post_mesh
	_post_mesh_node.material_override = _post_mat
	_post_mesh_node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_post_mesh_node.layers = GameConstants.VISUAL_LAYER_WORLD
	_post_mesh_node.visibility_range_end = VISUAL_RANGE_END_M
	_post_mesh_node.position = Vector3(post_x, 0.62, 0.0)
	_root.add_child(_post_mesh_node)

	# Pivot mounted on left side; bar extends along +X so +82 deg rotation.z lifts cleanly upward
	var bar_len: float = lane_width_m + 0.12
	_arm_pivot = Node3D.new()
	_arm_pivot.name = "BarrierPivot"
	_arm_pivot.position = Vector3(-(lane_width_m * 0.5 + 0.12), BAR_PIVOT_HEIGHT_M, 0.0)
	_root.add_child(_arm_pivot)

	_arm_mesh = _build_striped_bar_mesh(bar_len, BAR_HEIGHT_M, BAR_DEPTH_M, STRIPE_SEGMENTS)
	_arm_mat = StandardMaterial3D.new()
	_arm_mat.vertex_color_use_as_albedo = true
	_arm_mat.albedo_color = Color.WHITE
	_arm_mat.roughness = 0.42
	_arm_mesh_node = MeshInstance3D.new()
	_arm_mesh_node.name = "BarrierBarMesh"
	_arm_mesh_node.mesh = _arm_mesh
	_arm_mesh_node.material_override = _arm_mat
	_arm_mesh_node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_arm_mesh_node.layers = GameConstants.VISUAL_LAYER_WORLD
	_arm_mesh_node.visibility_range_end = VISUAL_RANGE_END_M
	_arm_pivot.add_child(_arm_mesh_node)

	_arm_body = StaticBody3D.new()
	_arm_body.name = "BarrierCollider"
	_arm_body.collision_layer = GameConstants.LAYER_TOLL_AND_GATE
	_arm_body.collision_mask = 0
	_arm_pivot.add_child(_arm_body)

	_box_shape = BoxShape3D.new()
	_box_shape.size = Vector3(bar_len, 0.14, 0.10)
	_arm_shape = CollisionShape3D.new()
	_arm_shape.name = "BarrierCollisionShape"
	_arm_shape.shape = _box_shape
	_arm_shape.position = Vector3(bar_len * 0.5, 0.0, 0.0)
	_arm_body.add_child(_arm_shape)

	_apply_arm_transform()
	return _root


func contains_point(world_pos: Vector3) -> bool:
	if absf(world_pos.y - pos.y) > VERTICAL_TOLERANCE_M:
		return false
	var dx: float = world_pos.x - pos.x
	var dz: float = world_pos.z - pos.z
	var c: float = cos(yaw_rad)
	var s: float = sin(yaw_rad)
	var local_x: float = dx * c - dz * s
	var local_z: float = dx * s + dz * c
	return absf(local_x) <= half_extents.x and absf(local_z) <= half_extents.y


func step(delta: float, bus_pos: Vector3, speed_kmh: float, has_bus: bool) -> Dictionary:
	var dt: float = maxf(delta, 0.0)
	var inside: bool = has_bus and contains_point(bus_pos)
	var auto_triggered: bool = false
	var summary: Dictionary = {}

	if inside:
		_clear_timer = 0.0
		if (_state == GateState.CLOSED or _state == GateState.CLOSING) and absf(speed_kmh) <= GameConstants.FIELD_BOT_TRIGGER_SPEED_KMH:
			_state = GateState.OPENING
			if not _toll_charged_this_cycle:
				_toll_charged_this_cycle = true
				auto_triggered = true
				summary = _charge_etc_toll()

	match _state:
		GateState.OPENING:
			var open_rate: float = arm_open_deg / maxf(open_duration_sec, 0.05)
			_arm_angle_deg = minf(_arm_angle_deg + open_rate * dt, arm_open_deg)
			if _arm_angle_deg >= arm_open_deg - 0.01:
				_arm_angle_deg = arm_open_deg
				_state = GateState.OPEN
				_clear_timer = 0.0
		GateState.OPEN:
			if not inside:
				_clear_timer += dt
				if _clear_timer >= close_delay_sec:
					_state = GateState.CLOSING
			else:
				_clear_timer = 0.0
		GateState.CLOSING:
			var close_rate: float = arm_open_deg / maxf(close_duration_sec, 0.05)
			_arm_angle_deg = maxf(_arm_angle_deg - close_rate * dt, 0.0)
			if _arm_angle_deg <= 0.01:
				_arm_angle_deg = 0.0
				_state = GateState.CLOSED
				_clear_timer = 0.0
				if not inside:
					_toll_charged_this_cycle = false
		GateState.CLOSED:
			if not inside:
				_toll_charged_this_cycle = false

	_apply_arm_transform()
	return {
		"inside": inside,
		"auto_triggered": auto_triggered,
		"summary": summary,
		"info": _build_info_dict() if inside else {},
	}


func get_arm_angle_deg() -> float: return _arm_angle_deg
func get_gate_state() -> int: return _state
func is_open() -> bool: return _state == GateState.OPEN and _arm_angle_deg >= arm_open_deg - 0.1
func get_barrier_pivot() -> Node3D: return _arm_pivot
func get_barrier_body() -> StaticBody3D: return _arm_body

func get_draw_call_count() -> int:
	return (1 if (_post_mesh_node != null and is_instance_valid(_post_mesh_node)) else 0) + (1 if (_arm_mesh_node != null and is_instance_valid(_arm_mesh_node)) else 0)


func cleanup(free_nodes: bool = true) -> void:
	if free_nodes and _root != null and is_instance_valid(_root):
		if _root.get_parent() != null:
			_root.get_parent().remove_child(_root)
		_root.free()
	_root = null; _post_mesh_node = null; _arm_pivot = null; _arm_mesh_node = null
	_arm_body = null; _arm_shape = null; _post_mesh = null; _post_mat = null
	_arm_mesh = null; _arm_mat = null; _box_shape = null
	_state = GateState.CLOSED; _arm_angle_deg = 0.0; _clear_timer = 0.0; _toll_charged_this_cycle = false


func _charge_etc_toll() -> Dictionary:
	var charged_vnd: int = fee_vnd
	if ProfileState != null and fee_vnd > 0:
		if ProfileState.balance_vnd >= fee_vnd:
			ProfileState.balance_vnd = maxi(ProfileState.balance_vnd - fee_vnd, 0)
		else:
			charged_vnd = 0
	if EventBus != null:
		EventBus.toll_paid.emit(station_id, charged_vnd)
		if charged_vnd > 0:
			EventBus.player_profile_updated.emit()
		EventBus.ui_sfx_requested.emit("ui_confirm")
	return {
		"station_id": station_id,
		"fee_vnd": fee_vnd,
		"charged_vnd": charged_vnd,
		"arm_open_deg": arm_open_deg,
	}


func _apply_arm_transform() -> void:
	if _arm_pivot != null and is_instance_valid(_arm_pivot):
		_arm_pivot.rotation = Vector3(0.0, 0.0, deg_to_rad(_arm_angle_deg))
	if _arm_shape != null and is_instance_valid(_arm_shape):
		_arm_shape.disabled = (_arm_angle_deg >= arm_open_deg * 0.75)


func _build_info_dict() -> Dictionary:
	var gate_passing: bool = (_state == GateState.OPEN or _state == GateState.OPENING)
	return {
		"trigger_id": trigger_id,
		"kind": "bot",
		"label_vi": label_vi,
		"label_en": label_en,
		"action_vi": action_vi,
		"action_en": action_en,
		"can_trigger": false,
		"hint_vi": HINT_OPEN_VI if gate_passing else HINT_SLOW_VI,
		"hint_en": HINT_OPEN_EN if gate_passing else HINT_SLOW_EN,
	}


static func _build_striped_bar_mesh(length_m: float, height_m: float, depth_m: float, segments: int) -> ArrayMesh:
	var seg_n: int = maxi(segments, 2)
	var hy: float = height_m * 0.5
	var hz: float = depth_m * 0.5
	var seg_len: float = length_m / float(seg_n)
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i: int in range(seg_n):
		var x0: float = float(i) * seg_len
		var x1: float = float(i + 1) * seg_len
		var col: Color = COLOR_STRIPE_RED if (i % 2 == 0) else COLOR_STRIPE_WHITE
		_append_colored_box(st, x0, x1, -hy, hy, -hz, hz, col)
	st.index()
	return st.commit()


static func _append_colored_box(
	st: SurfaceTool, x0: float, x1: float, y0: float, y1: float, z0: float, z1: float, col: Color
) -> void:
	st.set_color(col)
	# Front (+Z), Back (-Z), Top (+Y), Bottom (-Y), Left (-X), Right (+X) with outward Godot CW winding
	_quad_oriented(st, Vector3(x0, y0, z1), Vector3(x1, y0, z1), Vector3(x1, y1, z1), Vector3(x0, y1, z1), Vector3.BACK)
	_quad_oriented(st, Vector3(x1, y0, z0), Vector3(x0, y0, z0), Vector3(x0, y1, z0), Vector3(x1, y1, z0), Vector3.FORWARD)
	_quad_oriented(st, Vector3(x0, y1, z1), Vector3(x1, y1, z1), Vector3(x1, y1, z0), Vector3(x0, y1, z0), Vector3.UP)
	_quad_oriented(st, Vector3(x0, y0, z0), Vector3(x1, y0, z0), Vector3(x1, y0, z1), Vector3(x0, y0, z1), Vector3.DOWN)
	_quad_oriented(st, Vector3(x0, y0, z0), Vector3(x0, y0, z1), Vector3(x0, y1, z1), Vector3(x0, y1, z0), Vector3.LEFT)
	_quad_oriented(st, Vector3(x1, y0, z1), Vector3(x1, y0, z0), Vector3(x1, y1, z0), Vector3(x1, y1, z1), Vector3.RIGHT)


static func _quad_oriented(st: SurfaceTool, a: Vector3, b: Vector3, c: Vector3, d: Vector3, expected_n: Vector3) -> void:
	st.set_normal(expected_n)
	var face_n: Vector3 = (a - c).cross(a - b)
	if face_n.dot(expected_n) >= 0.0:
		st.add_vertex(a); st.add_vertex(b); st.add_vertex(c)
		st.add_vertex(a); st.add_vertex(c); st.add_vertex(d)
	else:
		st.add_vertex(a); st.add_vertex(d); st.add_vertex(c)
		st.add_vertex(a); st.add_vertex(c); st.add_vertex(b)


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
		return Vector2(maxf(v.x, 1.5), maxf(v.y, 4.0))
	if raw is Array and (raw as Array).size() >= 2:
		var arr: Array = raw as Array
		return Vector2(maxf(float(arr[0]), 1.5), maxf(float(arr[1]), 4.0))
	if raw is Dictionary:
		var d: Dictionary = raw as Dictionary
		return Vector2(maxf(float(d.get("x", fallback.x)), 1.5), maxf(float(d.get("z", d.get("y", fallback.y))), 4.0))
	if cfg.has("half_width_m") or cfg.has("half_length_m"):
		return Vector2(maxf(float(cfg.get("half_width_m", fallback.x)), 1.5), maxf(float(cfg.get("half_length_m", fallback.y)), 4.0))
	if cfg.has("width_m") or cfg.has("length_m"):
		return Vector2(maxf(float(cfg.get("width_m", fallback.x * 2.0)) * 0.5, 1.5), maxf(float(cfg.get("length_m", fallback.y * 2.0)) * 0.5, 4.0))
	return fallback
