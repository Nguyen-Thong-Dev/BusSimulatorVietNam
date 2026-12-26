extends RefCounted

# In-World Diesel Refueling Pad Trigger (v0.2.0 — ADR-0008, contracts/world_routes.md Sec 5).
# Evaluates oriented bay bounds + stop/park readiness, renders a single-DC emissive
# ground guide frame (Y + 0.04m, shadow OFF), and syncs live diesel refuel across
# BusController/VehiclePhysics and ProfileState.

const VISUAL_Y_OFFSET_M: float = 0.04
const BORDER_STRIP_WIDTH_M: float = 0.28
const VERTICAL_TOLERANCE_M: float = 4.5
const DEFAULT_FUEL_CAPACITY_L: float = 380.0
const FULL_TANK_THRESHOLD: float = 0.995
const VISUAL_RANGE_END_M: float = 220.0

const COLOR_IDLE_AMBER: Color = Color(0.98, 0.68, 0.16, 0.72)
const COLOR_INSIDE_AMBER: Color = Color(1.04, 0.78, 0.22, 0.84)
const COLOR_READY_EMERALD: Color = Color(0.20, 0.96, 0.56, 0.88)
const COLOR_DONE_PULSE: Color = Color(0.28, 1.08, 0.74, 0.94)

const HINT_STOP_PARK_VI: String = "Dừng hẳn & kéo phanh tay (P) để đổ dầu"
const HINT_STOP_PARK_EN: String = "Stop & set Park Brake (P) to refuel"
const HINT_READY_VI: String = "Sẵn sàng đổ đầy dầu Diesel (100%)"
const HINT_READY_EN: String = "Ready to fill Diesel tank (100%)"
const HINT_FULL_VI: String = "Bình dầu đã đầy (100%)"
const HINT_FULL_EN: String = "Diesel tank is already full (100%)"

var trigger_id: String = "fuel_pad_01"
var sector_id: String = ""
var pos: Vector3 = Vector3.ZERO
var yaw_rad: float = 0.0
var half_extents: Vector2 = Vector2(4.2, 9.5)
var label_vi: String = "Trạm Xăng Dầu"
var label_en: String = "Diesel Fuel Station"
var action_vi: String = "Đổ Đầy Dầu"
var action_en: String = "Refuel Diesel"
var price_per_liter_vnd: int = GameConstants.GARAGE_FUEL_PRICE_PER_L_VND

var _pad_mesh_node: MeshInstance3D = null
var _pad_mesh: ArrayMesh = null
var _pad_mat: StandardMaterial3D = null
var _pulse_timer: float = 0.0
var _last_color: Color = Color(-1.0, -1.0, -1.0, -1.0)


func configure(cfg: Dictionary, p_sector_id: String = "") -> void:
	sector_id = p_sector_id.strip_edges()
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

	if cfg.has("price_per_liter_vnd"):
		price_per_liter_vnd = maxi(int(cfg["price_per_liter_vnd"]), 0)
	else:
		price_per_liter_vnd = GameConstants.GARAGE_FUEL_PRICE_PER_L_VND


func build_visual(container: Node3D) -> MeshInstance3D:
	cleanup(true)
	if container == null or not is_instance_valid(container):
		return null

	_pad_mesh = _build_bay_frame_mesh(half_extents.x, half_extents.y, BORDER_STRIP_WIDTH_M)
	_pad_mat = StandardMaterial3D.new()
	_pad_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_pad_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_pad_mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	_pad_mat.albedo_color = COLOR_IDLE_AMBER
	_last_color = COLOR_IDLE_AMBER

	_pad_mesh_node = MeshInstance3D.new()
	_pad_mesh_node.name = "FuelPadVisual_%s" % trigger_id
	_pad_mesh_node.mesh = _pad_mesh
	_pad_mesh_node.material_override = _pad_mat
	_pad_mesh_node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_pad_mesh_node.layers = GameConstants.VISUAL_LAYER_WORLD
	_pad_mesh_node.visibility_range_end = VISUAL_RANGE_END_M
	_pad_mesh_node.position = Vector3(pos.x, pos.y + VISUAL_Y_OFFSET_M, pos.z)
	_pad_mesh_node.rotation = Vector3(0.0, yaw_rad, 0.0)
	container.add_child(_pad_mesh_node)
	return _pad_mesh_node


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


func evaluate(bus_pos: Vector3, speed_kmh: float, parking_brake: bool, fuel_ratio: float = 0.5) -> Dictionary:
	if not contains_point(bus_pos):
		return {}
	var clean_fuel: float = clampf(fuel_ratio, 0.0, 1.0)
	var needs_fuel: bool = clean_fuel < FULL_TANK_THRESHOLD
	var stopped: bool = absf(speed_kmh) <= GameConstants.FIELD_INTERACT_MAX_SPEED_KMH
	var can_trigger: bool = false
	var hint_vi: String = HINT_STOP_PARK_VI
	var hint_en: String = HINT_STOP_PARK_EN

	if not needs_fuel:
		can_trigger = false
		hint_vi = HINT_FULL_VI
		hint_en = HINT_FULL_EN
	elif stopped and parking_brake:
		can_trigger = true
		hint_vi = HINT_READY_VI
		hint_en = HINT_READY_EN

	return {
		"trigger_id": trigger_id,
		"kind": "fuel",
		"label_vi": label_vi,
		"label_en": label_en,
		"action_vi": action_vi,
		"action_en": action_en,
		"can_trigger": can_trigger,
		"hint_vi": hint_vi,
		"hint_en": hint_en,
	}


func execute(bus_ctrl: Node) -> Dictionary:
	var bus_id: String = _resolve_bus_id(bus_ctrl)
	var phys: Node = _resolve_physics(bus_ctrl)
	var fuel_cap_l: float = _resolve_fuel_capacity_l(bus_ctrl, phys)
	var cur_fuel_ratio: float = _resolve_fuel_ratio(phys, bus_id)
	var liters_added: float = maxf((1.0 - cur_fuel_ratio) * fuel_cap_l, 0.0)
	var raw_cost_vnd: int = int(ceil(maxf(liters_added * float(price_per_liter_vnd) - 0.001, 0.0)))
	var cost_vnd: int = 0

	if ProfileState != null and raw_cost_vnd > 0:
		if ProfileState.balance_vnd >= raw_cost_vnd:
			cost_vnd = raw_cost_vnd
			ProfileState.balance_vnd = maxi(ProfileState.balance_vnd - cost_vnd, 0)
		else:
			# Emergency-safe fallback: never strand player with 0 VND at a station
			cost_vnd = 0

	if bus_ctrl != null and is_instance_valid(bus_ctrl) and bus_ctrl.has_method("apply_emergency_service"):
		bus_ctrl.call("apply_emergency_service", 1.0, -1.0)
	elif phys != null and is_instance_valid(phys) and phys.has_method("apply_emergency_service"):
		phys.call("apply_emergency_service", 1.0, -1.0)

	if ProfileState != null:
		ProfileState.set_bus_fuel_ratio(1.0, bus_id)

	if EventBus != null:
		EventBus.player_profile_updated.emit()
		EventBus.ui_sfx_requested.emit("ui_confirm")

	_pulse_timer = 1.5
	return {
		"liters_added": liters_added,
		"cost_vnd": cost_vnd,
		"fuel_ratio": 1.0,
	}


func step_visual(delta: float, is_inside: bool, can_trigger: bool) -> void:
	if _pad_mat == null:
		return
	var target: Color = COLOR_IDLE_AMBER
	if _pulse_timer > 0.0:
		_pulse_timer = maxf(_pulse_timer - maxf(delta, 0.0), 0.0)
		var pulse_t: float = 0.5 + 0.5 * sin(_pulse_timer * 10.0)
		target = COLOR_READY_EMERALD.lerp(COLOR_DONE_PULSE, pulse_t)
	elif is_inside and can_trigger:
		target = COLOR_READY_EMERALD
	elif is_inside:
		target = COLOR_INSIDE_AMBER
	if not target.is_equal_approx(_last_color):
		_pad_mat.albedo_color = target
		_last_color = target


func get_visual_node() -> MeshInstance3D:
	return _pad_mesh_node


func get_draw_call_count() -> int:
	return 1 if (_pad_mesh_node != null and is_instance_valid(_pad_mesh_node)) else 0


func cleanup(free_nodes: bool = true) -> void:
	if free_nodes and _pad_mesh_node != null and is_instance_valid(_pad_mesh_node):
		if _pad_mesh_node.get_parent() != null:
			_pad_mesh_node.get_parent().remove_child(_pad_mesh_node)
		_pad_mesh_node.free()
	_pad_mesh_node = null
	_pad_mesh = null
	_pad_mat = null
	_pulse_timer = 0.0
	_last_color = Color(-1.0, -1.0, -1.0, -1.0)


func _resolve_bus_id(bus_ctrl: Node) -> String:
	if bus_ctrl != null and is_instance_valid(bus_ctrl) and bus_ctrl.has_method("get_bus_id"):
		var bid: String = str(bus_ctrl.call("get_bus_id")).strip_edges()
		if not bid.is_empty():
			return bid
	if ProfileState != null and not ProfileState.active_bus_id.strip_edges().is_empty():
		return ProfileState.active_bus_id.strip_edges()
	return GameConstants.DEFAULT_PRIMARY_BUS_ID


func _resolve_physics(bus_ctrl: Node) -> Node:
	if bus_ctrl != null and is_instance_valid(bus_ctrl) and bus_ctrl.has_method("get_physics"):
		return bus_ctrl.call("get_physics") as Node
	return null


func _resolve_fuel_capacity_l(bus_ctrl: Node, phys: Node) -> float:
	if bus_ctrl != null and is_instance_valid(bus_ctrl) and bus_ctrl.has_method("get_specs_summary"):
		var specs: Variant = bus_ctrl.call("get_specs_summary")
		if specs is Dictionary and (specs as Dictionary).has("fuel_capacity_l"):
			return maxf(float((specs as Dictionary)["fuel_capacity_l"]), 50.0)
	if phys != null and is_instance_valid(phys) and phys.has_method("get_telemetry_snapshot"):
		var snap: Variant = phys.call("get_telemetry_snapshot")
		if snap is Dictionary and (snap as Dictionary).has("max_fuel_liters"):
			return maxf(float((snap as Dictionary)["max_fuel_liters"]), 50.0)
	return DEFAULT_FUEL_CAPACITY_L


func _resolve_fuel_ratio(phys: Node, bus_id: String) -> float:
	if phys != null and is_instance_valid(phys) and phys.has_method("get_fuel_ratio"):
		return clampf(float(phys.call("get_fuel_ratio")), 0.0, 1.0)
	if ProfileState != null:
		return ProfileState.get_bus_fuel_ratio(bus_id)
	return 1.0


static func _build_bay_frame_mesh(hx: float, hz: float, strip_w: float) -> ArrayMesh:
	var w: float = minf(strip_w, minf(hx, hz) * 0.45)
	var ix: float = maxf(hx - w, 0.25)
	var iz: float = maxf(hz - w, 0.25)
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	st.set_normal(Vector3.UP)
	# Four outer border strips merged into a single surface (1 DC total)
	_append_quad_xz(st, -hx, -hz, hx, -iz)
	_append_quad_xz(st, -hx, iz, hx, hz)
	_append_quad_xz(st, -hx, -iz, -ix, iz)
	_append_quad_xz(st, ix, -iz, hx, iz)
	# Subtle center stop bar inside the same surface (still 1 DC)
	var bar_hx: float = minf(ix * 0.45, 1.4)
	_append_quad_xz(st, -bar_hx, -w * 0.4, bar_hx, w * 0.4)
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
