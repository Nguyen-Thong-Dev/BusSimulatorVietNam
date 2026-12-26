extends RefCounted

# Terminal Bay & Highway Rest Stop Trigger (v0.2.0 — ADR-0008, contracts/world_routes.md Sec 5).
# Models Ben xe Mien Dong Moi departure/arrival bays & Tram dung chan rest stops.
# Renders a lightweight 1-DC emerald/cyan ground guide frame (Y + 0.04m, shadow OFF),
# advances time of day (+6h via EnvironmentLighting), and applies optional minor wear recovery.

const VISUAL_Y_OFFSET_M: float = 0.04
const BORDER_STRIP_WIDTH_M: float = 0.28
const VERTICAL_TOLERANCE_M: float = 4.5
const DEFAULT_REST_HOURS: float = 6.0
const DEFAULT_REPAIR_BONUS_RATIO: float = 0.25
const DEFAULT_FALLBACK_HOUR_24: float = 10.0
const VISUAL_RANGE_END_M: float = 220.0
const COOLDOWN_SEC: float = 3.0
const COOLDOWN_MSEC: int = 3000

const COLOR_IDLE_CYAN: Color = Color(0.16, 0.80, 0.78, 0.72)
const COLOR_INSIDE_CYAN: Color = Color(0.26, 0.92, 0.90, 0.84)
const COLOR_READY_EMERALD: Color = Color(0.20, 0.98, 0.58, 0.90)
const COLOR_DONE_PULSE: Color = Color(0.36, 1.08, 0.82, 0.95)

const HINT_STOP_PARK_VI: String = "Dừng hẳn & kéo phanh tay (P) để điểm danh / nghỉ (+6h)"
const HINT_STOP_PARK_EN: String = "Stop & set Park Brake (P) to check in / rest (+6h)"
const HINT_READY_VI: String = "Sẵn sàng điểm danh & nghỉ 6 giờ (đổi khung giờ ngày/đêm)"
const HINT_READY_EN: String = "Ready to check in & rest 6 hours (advance day/night)"
const HINT_COOLDOWN_VI: String = "Đã điểm danh & nghỉ xong — chờ vài giây"
const HINT_COOLDOWN_EN: String = "Check-in & rest complete — please wait a moment"

var trigger_id: String = "rest_bay_01"
var sector_id: String = ""
var pos: Vector3 = Vector3.ZERO
var yaw_rad: float = 0.0
var half_extents: Vector2 = Vector2(4.5, 10.5)
var label_vi: String = "Bến Xe / Trạm Dừng Chân"
var label_en: String = "Terminal / Rest Stop Bay"
var action_vi: String = "Điểm Danh & Nghỉ (+6h)"
var action_en: String = "Check-In & Rest (+6h)"
var rest_hours: float = DEFAULT_REST_HOURS
var repair_bonus_ratio: float = DEFAULT_REPAIR_BONUS_RATIO
var is_terminal: bool = false

var _bay_mesh_node: MeshInstance3D = null
var _bay_mesh: ArrayMesh = null
var _bay_mat: StandardMaterial3D = null
var _pulse_timer: float = 0.0
var _cooldown_remaining: float = 0.0
var _last_exec_msec: int = -1
var _last_color: Color = Color(-1.0, -1.0, -1.0, -1.0)


func configure(cfg: Dictionary, p_sector_id: String = "") -> void:
	sector_id = p_sector_id.strip_edges()
	_cooldown_remaining = 0.0
	_last_exec_msec = -1
	var raw_id: String = str(cfg.get("trigger_id", cfg.get("id", trigger_id))).strip_edges()
	if not raw_id.is_empty():
		trigger_id = raw_id
	pos = _parse_pos(cfg, pos)
	yaw_rad = _parse_yaw_rad(cfg, yaw_rad)
	half_extents = _parse_half_extents(cfg, half_extents)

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

	if cfg.has("rest_hours"):
		rest_hours = clampf(float(cfg["rest_hours"]), 0.5, 24.0)
	if cfg.has("repair_bonus_ratio"):
		repair_bonus_ratio = clampf(float(cfg["repair_bonus_ratio"]), 0.0, 1.0)
	var raw_kind: String = str(cfg.get("kind", cfg.get("role", ""))).strip_edges().to_lower()
	is_terminal = bool(cfg.get("is_terminal", raw_kind == "terminal" or trigger_id.contains("terminal") or trigger_id.contains("bxmd")))


func build_visual(container: Node3D) -> MeshInstance3D:
	cleanup(true)
	if container == null or not is_instance_valid(container):
		return null

	_bay_mesh = _build_bay_frame_mesh(half_extents.x, half_extents.y, BORDER_STRIP_WIDTH_M)
	_bay_mat = StandardMaterial3D.new()
	_bay_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_bay_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_bay_mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	_bay_mat.albedo_color = COLOR_IDLE_CYAN
	_last_color = COLOR_IDLE_CYAN

	_bay_mesh_node = MeshInstance3D.new()
	_bay_mesh_node.name = "RestBayVisual_%s" % trigger_id
	_bay_mesh_node.mesh = _bay_mesh
	_bay_mesh_node.material_override = _bay_mat
	_bay_mesh_node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_bay_mesh_node.layers = GameConstants.VISUAL_LAYER_WORLD
	_bay_mesh_node.visibility_range_end = VISUAL_RANGE_END_M
	_bay_mesh_node.position = Vector3(pos.x, pos.y + VISUAL_Y_OFFSET_M, pos.z)
	_bay_mesh_node.rotation = Vector3(0.0, yaw_rad, 0.0)
	container.add_child(_bay_mesh_node)
	return _bay_mesh_node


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


func is_on_cooldown() -> bool:
	var now_ms: int = Time.get_ticks_msec()
	if _cooldown_remaining > 0.0:
		if _last_exec_msec >= 0 and (now_ms - _last_exec_msec) >= COOLDOWN_MSEC:
			_cooldown_remaining = 0.0
			_last_exec_msec = -1
			return false
		return true
	if _last_exec_msec >= 0 and (now_ms - _last_exec_msec) < COOLDOWN_MSEC:
		return true
	return false


func get_cooldown_remaining() -> float:
	return _cooldown_remaining


func evaluate(bus_pos: Vector3, speed_kmh: float, parking_brake: bool) -> Dictionary:
	if not contains_point(bus_pos):
		return {}
	var stopped: bool = absf(speed_kmh) <= GameConstants.FIELD_INTERACT_MAX_SPEED_KMH
	var cooling: bool = is_on_cooldown()
	var can_trigger: bool = stopped and parking_brake and (not cooling)
	var h_vi: String = HINT_COOLDOWN_VI if cooling else (HINT_READY_VI if can_trigger else HINT_STOP_PARK_VI)
	var h_en: String = HINT_COOLDOWN_EN if cooling else (HINT_READY_EN if can_trigger else HINT_STOP_PARK_EN)
	return {
		"trigger_id": trigger_id,
		"kind": "rest",
		"label_vi": label_vi,
		"label_en": label_en,
		"action_vi": action_vi,
		"action_en": action_en,
		"can_trigger": can_trigger,
		"hint_vi": h_vi,
		"hint_en": h_en,
	}


func execute(bus_ctrl: Node, env_lighting: Node) -> Dictionary:
	var prev_hour_24: float = DEFAULT_FALLBACK_HOUR_24
	if env_lighting != null and is_instance_valid(env_lighting) and env_lighting.has_method("get_current_hour_24"):
		prev_hour_24 = float(env_lighting.call("get_current_hour_24"))
	if is_on_cooldown():
		return {
			"new_hour_24": prev_hour_24,
			"repaired_pct": 0.0,
			"debounced": true,
		}
	_cooldown_remaining = COOLDOWN_SEC
	_last_exec_msec = Time.get_ticks_msec()
	var new_hour_24: float = fposmod(prev_hour_24 + rest_hours, 24.0)
	if env_lighting != null and is_instance_valid(env_lighting) and env_lighting.has_method("set_hour_of_day"):
		env_lighting.call("set_hour_of_day", new_hour_24, true)
	elif EventBus != null:
		EventBus.time_of_day_changed.emit(new_hour_24)

	var bus_id: String = _resolve_bus_id(bus_ctrl)
	var cur_hp: float = _resolve_integrity_ratio(bus_ctrl, bus_id)
	var repaired_pct: float = 0.0
	if cur_hp < 0.999 and repair_bonus_ratio > 0.0:
		var new_hp: float = minf(cur_hp + repair_bonus_ratio, 1.0)
		repaired_pct = maxf((new_hp - cur_hp) * 100.0, 0.0)
		if bus_ctrl != null and is_instance_valid(bus_ctrl):
			if bus_ctrl.has_method("apply_emergency_service"):
				bus_ctrl.call("apply_emergency_service", -1.0, new_hp)
			elif bus_ctrl.has_method("set_integrity_ratio"):
				bus_ctrl.call("set_integrity_ratio", new_hp)
		if ProfileState != null:
			ProfileState.set_bus_integrity_ratio(new_hp, bus_id)

	if EventBus != null:
		if is_terminal:
			EventBus.terminal_arrived.emit(trigger_id, label_vi)
		EventBus.player_profile_updated.emit()
		EventBus.ui_sfx_requested.emit("ui_confirm")

	_pulse_timer = 1.5
	return {
		"new_hour_24": new_hour_24,
		"repaired_pct": repaired_pct,
	}


func step_visual(delta: float, is_inside: bool, can_trigger: bool) -> void:
	var dt: float = maxf(delta, 0.0)
	if _cooldown_remaining > 0.0:
		_cooldown_remaining = maxf(_cooldown_remaining - dt, 0.0)
		if _cooldown_remaining <= 0.0:
			_last_exec_msec = -1
	if _bay_mat == null:
		return
	var target: Color = COLOR_IDLE_CYAN
	if _pulse_timer > 0.0:
		_pulse_timer = maxf(_pulse_timer - dt, 0.0)
		var pulse_t: float = 0.5 + 0.5 * sin(_pulse_timer * 10.0)
		target = COLOR_READY_EMERALD.lerp(COLOR_DONE_PULSE, pulse_t)
	elif is_inside and can_trigger:
		target = COLOR_READY_EMERALD
	elif is_inside:
		target = COLOR_INSIDE_CYAN
	if not target.is_equal_approx(_last_color):
		_bay_mat.albedo_color = target
		_last_color = target


func get_visual_node() -> MeshInstance3D:
	return _bay_mesh_node


func get_draw_call_count() -> int:
	return 1 if (_bay_mesh_node != null and is_instance_valid(_bay_mesh_node)) else 0


func cleanup(free_nodes: bool = true) -> void:
	if free_nodes and _bay_mesh_node != null and is_instance_valid(_bay_mesh_node):
		if _bay_mesh_node.get_parent() != null:
			_bay_mesh_node.get_parent().remove_child(_bay_mesh_node)
		_bay_mesh_node.free()
	_bay_mesh_node = null
	_bay_mesh = null
	_bay_mat = null
	_pulse_timer = 0.0
	_cooldown_remaining = 0.0
	_last_exec_msec = -1
	_last_color = Color(-1.0, -1.0, -1.0, -1.0)


func _resolve_bus_id(bus_ctrl: Node) -> String:
	if bus_ctrl != null and is_instance_valid(bus_ctrl) and bus_ctrl.has_method("get_bus_id"):
		var bid: String = str(bus_ctrl.call("get_bus_id")).strip_edges()
		if not bid.is_empty():
			return bid
	if ProfileState != null and not ProfileState.active_bus_id.strip_edges().is_empty():
		return ProfileState.active_bus_id.strip_edges()
	return GameConstants.DEFAULT_PRIMARY_BUS_ID


func _resolve_integrity_ratio(bus_ctrl: Node, bus_id: String) -> float:
	if bus_ctrl != null and is_instance_valid(bus_ctrl):
		if bus_ctrl.has_method("get_integrity_ratio"):
			return clampf(float(bus_ctrl.call("get_integrity_ratio")), 0.0, 1.0)
		if bus_ctrl.has_method("get_physics"):
			var phys: Node = bus_ctrl.call("get_physics") as Node
			if phys != null and is_instance_valid(phys) and phys.has_method("get_integrity_ratio"):
				return clampf(float(phys.call("get_integrity_ratio")), 0.0, 1.0)
	if ProfileState != null:
		return ProfileState.get_bus_integrity_ratio(bus_id)
	return 1.0


static func _build_bay_frame_mesh(hx: float, hz: float, strip_w: float) -> ArrayMesh:
	var w: float = minf(strip_w, minf(hx, hz) * 0.45)
	var ix: float = maxf(hx - w, 0.25)
	var iz: float = maxf(hz - w, 0.25)
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	st.set_normal(Vector3.UP)
	_append_quad_xz(st, -hx, -hz, hx, -iz)
	_append_quad_xz(st, -hx, iz, hx, hz)
	_append_quad_xz(st, -hx, -iz, -ix, iz)
	_append_quad_xz(st, ix, -iz, hx, iz)
	# Dual inner stop guides inside the same single surface (1 DC total)
	var guide_hx: float = minf(ix * 0.42, 1.5)
	_append_quad_xz(st, -guide_hx, -iz * 0.35 - w * 0.35, guide_hx, -iz * 0.35 + w * 0.35)
	_append_quad_xz(st, -guide_hx, iz * 0.35 - w * 0.35, guide_hx, iz * 0.35 + w * 0.35)
	st.index()
	return st.commit()


static func _append_quad_xz(st: SurfaceTool, x0: float, z0: float, x1: float, z1: float) -> void:
	var p0 := Vector3(x0, 0.0, z0)
	var p1 := Vector3(x1, 0.0, z0)
	var p2 := Vector3(x1, 0.0, z1)
	var p3 := Vector3(x0, 0.0, z1)
	st.add_vertex(p0); st.add_vertex(p1); st.add_vertex(p2)
	st.add_vertex(p0); st.add_vertex(p2); st.add_vertex(p3)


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
		return Vector2(maxf(v.x, 1.0), maxf(v.y, 1.0))
	if raw is Array and (raw as Array).size() >= 2:
		var arr: Array = raw as Array
		return Vector2(maxf(float(arr[0]), 1.0), maxf(float(arr[1]), 1.0))
	if raw is Dictionary:
		var d: Dictionary = raw as Dictionary
		return Vector2(maxf(float(d.get("x", fallback.x)), 1.0), maxf(float(d.get("z", d.get("y", fallback.y))), 1.0))
	if cfg.has("half_width_m") or cfg.has("half_length_m"):
		return Vector2(maxf(float(cfg.get("half_width_m", fallback.x)), 1.0), maxf(float(cfg.get("half_length_m", fallback.y)), 1.0))
	if cfg.has("width_m") or cfg.has("length_m"):
		return Vector2(maxf(float(cfg.get("width_m", fallback.x * 2.0)) * 0.5, 1.0), maxf(float(cfg.get("length_m", fallback.y * 2.0)) * 0.5, 1.0))
	return fallback
