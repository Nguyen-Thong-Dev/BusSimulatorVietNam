class_name CockpitAnimator
extends Node

# Zero-Allocation Heavy-Coach Cockpit, Door, Luggage, Wheel, Gauge & Light Animator (v0.1.17)
# Delegates 224x240 DashLCDViewport rendering to gameplay/vehicle/CockpitLcdRenderer.gd.
#   - SteeringWheel: 47 deg column normal, +-540 deg lock
#   - Needle_Speed / Needle_RPM: 43 deg gauge normal, 0..140 km/h & 0..3000 RPM over 270 deg
#   - Door_Front: pantograph swing-plug (-118 deg arm, r0=(0.125, 0.18, -0.450))
#   - LuggageDoor_L1..L3 (-62 deg +Z) & LuggageDoor_R1..R3 (+62 deg +Z), 0.08s bay stagger

const STEER_COLUMN_TILT_DEG: float = 47.0
const GAUGE_CLUSTER_TILT_DEG: float = 43.0
const DIAL_MIN_DEG: float = -135.0
const DIAL_SWEEP_DEG: float = 270.0
const NEEDLE_SPEED_REST_DEG: float = -132.0
const NEEDLE_RPM_REST_DEG: float = -104.0
const SPEED_DIAL_MAX_KMH: float = 140.0
const RPM_DIAL_MAX: float = 3000.0
const FRONT_DOOR_DEFAULT_ANGLE_DEG: float = -118.0
const FRONT_DOOR_DURATION_SEC: float = 1.20
const DOOR_FRONT_ARM_R0: Vector3 = Vector3(0.125, 0.180, -0.450)
const LUGGAGE_DEFAULT_ANGLE_DEG: float = 62.0
const LUGGAGE_DURATION_SEC: float = 0.78
const LUGGAGE_BAY_STAGGER_SEC: float = 0.08
const WIPER_MAX_SWEEP_DEG: float = 73.0

const _VehiclePhysicsScript := preload("res://gameplay/VehiclePhysics.gd")
const _CockpitLcdRendererScript := preload("res://gameplay/vehicle/CockpitLcdRenderer.gd")

const LCD_WIDTH: int = _CockpitLcdRendererScript.LCD_WIDTH
const LCD_HEIGHT: int = _CockpitLcdRendererScript.LCD_HEIGHT
const LCD_UPDATE_INTERVAL_SEC: float = _CockpitLcdRendererScript.LCD_UPDATE_INTERVAL_SEC

const WHEEL_NAMES: Array[String] = ["Wheel_FL", "Wheel_FR", "Wheel_RL", "Wheel_RR"]
const LUGGAGE_NAMES: Array[String] = ["LuggageDoor_L1", "LuggageDoor_L2", "LuggageDoor_L3", "LuggageDoor_R1", "LuggageDoor_R2", "LuggageDoor_R3"]
const BTN_NAMES: Array[String] = ["Btn_Headlights", "Btn_HighBeam", "Btn_Hazard", "Btn_Wiper", "Btn_DoorFront", "Btn_DoorMid", "Btn_ParkingBrake", "Btn_Retarder"]
const LIGHT_NAMES: Array[String] = [
	"Light_Head_L", "Light_Head_R", "Light_Brake_L", "Light_Brake_R", "Light_Brake_High",
	"Light_Turn_FL", "Light_Turn_FR", "Light_Turn_RL", "Light_Turn_RR", "Light_Reverse_L", "Light_Reverse_R",
]
const MANUAL_GEAR_GATES: Dictionary = {
	-1: Vector2(-11.0, 11.0), 1: Vector2(-11.0, 7.0), 2: Vector2(11.0, 7.0),
	3: Vector2(-11.0, 0.0), 4: Vector2(11.0, 0.0), 5: Vector2(-11.0, -7.0), 6: Vector2(11.0, -7.0),
}

var _steer_axis: Vector3 = Vector3(0.0, sin(deg_to_rad(STEER_COLUMN_TILT_DEG)), cos(deg_to_rad(STEER_COLUMN_TILT_DEG))).normalized()
var _gauge_axis: Vector3 = Vector3(0.0, sin(deg_to_rad(GAUGE_CLUSTER_TILT_DEG)), cos(deg_to_rad(GAUGE_CLUSTER_TILT_DEG))).normalized()
var _wiper_axis: Vector3 = Vector3(0.0, -0.20, 0.98).normalized()

var _physics: _VehiclePhysicsScript = null
var _lcd_renderer: _CockpitLcdRendererScript = _CockpitLcdRendererScript.new()
var _steering_lock_deg: float = 540.0
var _max_passengers: int = 45

var _wheel_nodes: Array[Node3D] = [null, null, null, null]
var _wheel_rest_pos: Array[Vector3] = [Vector3.ZERO, Vector3.ZERO, Vector3.ZERO, Vector3.ZERO]
var _door_front: Node3D = null
var _door_front_arm: Node3D = null
var _door_front_rest_pos: Vector3 = Vector3.ZERO
var _door_front_rest_basis: Basis = Basis.IDENTITY
var _door_front_arm_rest_basis: Basis = Basis.IDENTITY
var _front_door_open_angle_deg: float = FRONT_DOOR_DEFAULT_ANGLE_DEG
var _front_door_target: float = 0.0
var _front_door_progress: float = 0.0
var _front_door_applied: float = -1.0

var _luggage_nodes: Array[Node3D] = [null, null, null, null, null, null]
var _luggage_rest_basis: Array[Basis] = [Basis.IDENTITY, Basis.IDENTITY, Basis.IDENTITY, Basis.IDENTITY, Basis.IDENTITY, Basis.IDENTITY]
var _luggage_open_angles: PackedFloat32Array = PackedFloat32Array([62.0, 62.0, 62.0, 62.0, 62.0, 62.0])
var _luggage_target: PackedFloat32Array = PackedFloat32Array([0.0, 0.0, 0.0, 0.0, 0.0, 0.0])
var _luggage_progress: PackedFloat32Array = PackedFloat32Array([0.0, 0.0, 0.0, 0.0, 0.0, 0.0])
var _luggage_delay: PackedFloat32Array = PackedFloat32Array([0.0, 0.0, 0.0, 0.0, 0.0, 0.0])
var _luggage_applied: PackedFloat32Array = PackedFloat32Array([-1.0, -1.0, -1.0, -1.0, -1.0, -1.0])

var _steering_wheel: Node3D = null
var _steering_rest_basis: Basis = Basis.IDENTITY
var _needle_speed: Node3D = null
var _needle_speed_rest_basis: Basis = Basis.IDENTITY
var _needle_rpm: Node3D = null
var _needle_rpm_rest_basis: Basis = Basis.IDENTITY
var _gear_lever: Node3D = null
var _gear_lever_rest_basis: Basis = Basis.IDENTITY
var _gear_pitch_cur: float = 0.0
var _gear_roll_cur: float = 0.0
var _parking_lever: Node3D = null
var _parking_lever_rest_basis: Basis = Basis.IDENTITY
var _parking_prog: float = 1.0
var _pedal_gas: Node3D = null
var _pedal_gas_rest_basis: Basis = Basis.IDENTITY
var _pedal_brake: Node3D = null
var _pedal_brake_rest_pos: Vector3 = Vector3.ZERO
var _pedal_brake_rest_basis: Basis = Basis.IDENTITY
var _smooth_throttle: float = 0.0
var _smooth_brake: float = 0.0
var _stalk_left: Node3D = null
var _stalk_left_rest_basis: Basis = Basis.IDENTITY
var _stalk_right: Node3D = null
var _stalk_right_rest_basis: Basis = Basis.IDENTITY
var _wiper_l: Node3D = null
var _wiper_r: Node3D = null
var _wiper_l_rest_basis: Basis = Basis.IDENTITY
var _wiper_r_rest_basis: Basis = Basis.IDENTITY
var _wiper_level: int = 0
var _wiper_phase: float = 0.0
var _wiper_angle_deg: float = 0.0

var _btn_nodes: Array[Node3D] = [null, null, null, null, null, null, null, null]
var _btn_rest_pos: Array[Vector3] = [Vector3.ZERO, Vector3.ZERO, Vector3.ZERO, Vector3.ZERO, Vector3.ZERO, Vector3.ZERO, Vector3.ZERO, Vector3.ZERO]
var _btn_rest_basis: Array[Basis] = [Basis.IDENTITY, Basis.IDENTITY, Basis.IDENTITY, Basis.IDENTITY, Basis.IDENTITY, Basis.IDENTITY, Basis.IDENTITY, Basis.IDENTITY]
var _btn_active: Array[bool] = [false, false, false, false, false, false, true, false]
var _btn_pulse: PackedFloat32Array = PackedFloat32Array([0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0])

var _light_meshes: Array[MeshInstance3D] = []
var _light_materials: Array[StandardMaterial3D] = []
var _light_surface_indices: PackedInt32Array = PackedInt32Array()
var _light_state_mask: int = -1
var _light_headlights_on: bool = false
var _light_high_beam_on: bool = false
var _light_turn_dir: int = 0
var _light_hazard_on: bool = false
var _light_blink_on: bool = false
var _light_brake_on: bool = false
var _light_reverse_on: bool = false
var _smooth_speed_kmh: float = 0.0
var _smooth_rpm: float = 620.0

func _init() -> void:
	process_mode = Node.PROCESS_MODE_PAUSABLE

func _exit_tree() -> void:
	if _lcd_renderer != null:
		_lcd_renderer.cleanup()
		_lcd_renderer = null
	_clear_light_overrides()
	_physics = null
	_wheel_nodes.fill(null)
	_luggage_nodes.fill(null)
	_btn_nodes.fill(null)
	_door_front = null
	_door_front_arm = null
	_steering_wheel = null
	_needle_speed = null
	_needle_rpm = null
	_gear_lever = null
	_parking_lever = null
	_pedal_gas = null
	_pedal_brake = null
	_stalk_left = null
	_stalk_right = null
	_wiper_l = null
	_wiper_r = null

func bind_bus_nodes(bus_visual: Node3D, physics: _VehiclePhysicsScript, bus_data: Dictionary) -> void:
	_physics = physics
	if _lcd_renderer == null:
		_lcd_renderer = _CockpitLcdRendererScript.new()
	var st: Variant = bus_data.get("steering", null)
	if st is Dictionary:
		_steering_lock_deg = float((st as Dictionary).get("steering_wheel_lock_deg", 540.0))
	var ml: Variant = bus_data.get("mass_and_load", null)
	if ml is Dictionary:
		_max_passengers = maxi(int((ml as Dictionary).get("max_passengers", 45)), 1)
	if bus_visual == null:
		return

	for i: int in range(WHEEL_NAMES.size()):
		var wn: Node3D = bus_visual.find_child(WHEEL_NAMES[i], true, false) as Node3D
		_wheel_nodes[i] = wn
		if wn != null:
			_wheel_rest_pos[i] = wn.position

	_door_front = bus_visual.find_child("Door_Front", true, false) as Node3D
	_door_front_arm = bus_visual.find_child("Door_Front_Arm", true, false) as Node3D
	if _door_front != null:
		_door_front_rest_pos = _door_front.position
		_door_front_rest_basis = _door_front.basis
		_front_door_open_angle_deg = _read_node_extra_float(_door_front, "open_angle_deg", FRONT_DOOR_DEFAULT_ANGLE_DEG)
	if _door_front_arm != null:
		_door_front_arm_rest_basis = _door_front_arm.basis

	for i: int in range(LUGGAGE_NAMES.size()):
		var ln: Node3D = bus_visual.find_child(LUGGAGE_NAMES[i], true, false) as Node3D
		_luggage_nodes[i] = ln
		if ln != null:
			_luggage_rest_basis[i] = ln.basis
			_luggage_open_angles[i] = _read_node_extra_float(ln, "open_angle_deg", LUGGAGE_DEFAULT_ANGLE_DEG)

	_steering_wheel = bus_visual.find_child("SteeringWheel", true, false) as Node3D
	_steering_rest_basis = _steering_wheel.basis if _steering_wheel != null else Basis.IDENTITY
	_needle_speed = bus_visual.find_child("Needle_Speed", true, false) as Node3D
	_needle_speed_rest_basis = _needle_speed.basis if _needle_speed != null else Basis.IDENTITY
	_needle_rpm = bus_visual.find_child("Needle_RPM", true, false) as Node3D
	_needle_rpm_rest_basis = _needle_rpm.basis if _needle_rpm != null else Basis.IDENTITY
	_gear_lever = bus_visual.find_child("GearLever", true, false) as Node3D
	_gear_lever_rest_basis = _gear_lever.basis if _gear_lever != null else Basis.IDENTITY
	_parking_lever = bus_visual.find_child("ParkingBrakeLever", true, false) as Node3D
	_parking_lever_rest_basis = _parking_lever.basis if _parking_lever != null else Basis.IDENTITY
	_pedal_gas = bus_visual.find_child("Pedal_Gas", true, false) as Node3D
	_pedal_gas_rest_basis = _pedal_gas.basis if _pedal_gas != null else Basis.IDENTITY
	_pedal_brake = bus_visual.find_child("Pedal_Brake", true, false) as Node3D
	if _pedal_brake != null:
		_pedal_brake_rest_pos = _pedal_brake.position
		_pedal_brake_rest_basis = _pedal_brake.basis
	_stalk_left = bus_visual.find_child("Stalk_Left", true, false) as Node3D
	_stalk_left_rest_basis = _stalk_left.basis if _stalk_left != null else Basis.IDENTITY
	_stalk_right = bus_visual.find_child("Stalk_Right", true, false) as Node3D
	_stalk_right_rest_basis = _stalk_right.basis if _stalk_right != null else Basis.IDENTITY
	_wiper_l = bus_visual.find_child("Wiper_L", true, false) as Node3D
	_wiper_l_rest_basis = _wiper_l.basis if _wiper_l != null else Basis.IDENTITY
	_wiper_r = bus_visual.find_child("Wiper_R", true, false) as Node3D
	_wiper_r_rest_basis = _wiper_r.basis if _wiper_r != null else Basis.IDENTITY

	for i: int in range(BTN_NAMES.size()):
		var bn: Node3D = bus_visual.find_child(BTN_NAMES[i], true, false) as Node3D
		_btn_nodes[i] = bn
		if bn != null:
			_btn_rest_pos[i] = bn.position
			_btn_rest_basis[i] = bn.basis

	_bind_lights(bus_visual)
	_lcd_renderer.bind(self, bus_visual, _max_passengers)

	_front_door_applied = -1.0
	for i: int in range(6):
		_luggage_applied[i] = -1.0
	_light_state_mask = -1
	update_animation(0.016)

func _clear_light_overrides() -> void:
	for i: int in range(_light_meshes.size()):
		var lm: MeshInstance3D = _light_meshes[i]
		if lm != null and is_instance_valid(lm):
			var s_idx: int = _light_surface_indices[i] if i < _light_surface_indices.size() else 0
			lm.set_surface_override_material(s_idx, null)
	_light_meshes.clear()
	_light_materials.clear()
	_light_surface_indices.clear()

func _bind_lights(bus_visual: Node3D) -> void:
	_clear_light_overrides()
	for i: int in range(LIGHT_NAMES.size()):
		var lm: MeshInstance3D = bus_visual.find_child(LIGHT_NAMES[i], true, false) as MeshInstance3D
		_light_meshes.append(lm)
		if lm != null and lm.mesh != null and lm.mesh.get_surface_count() > 0:
			var target_surf: int = 0
			for s_idx: int in range(lm.mesh.get_surface_count()):
				var s_mat: Material = lm.mesh.surface_get_material(s_idx)
				if s_mat != null:
					var m_name: String = s_mat.resource_name.strip_edges()
					if m_name.begins_with("mat_led_white") or m_name.begins_with("mat_lens_red") or m_name.begins_with("mat_lens_amber"):
						target_surf = s_idx
						break
			var src: Material = lm.get_active_material(target_surf)
			var dup: StandardMaterial3D = (src as StandardMaterial3D).duplicate() as StandardMaterial3D if src is StandardMaterial3D else StandardMaterial3D.new()
			dup.cull_mode = BaseMaterial3D.CULL_BACK
			dup.emission_enabled = false
			dup.emission_energy_multiplier = 0.0
			lm.set_surface_override_material(target_surf, dup)
			_light_materials.append(dup)
			_light_surface_indices.append(target_surf)
		else:
			_light_materials.append(null)
			_light_surface_indices.append(0)

func get_light_surface_index(light_name: String) -> int:
	for i: int in range(LIGHT_NAMES.size()):
		if LIGHT_NAMES[i] == light_name and i < _light_surface_indices.size():
			return _light_surface_indices[i]
	return -1

# Public State Setters & Getters (Called by BusController)
func set_front_door_target(is_open: bool) -> void: _front_door_target = 1.0 if is_open else 0.0
func set_wiper_level(level: int) -> void: _wiper_level = clampi(level, 0, 3)
func get_wiper_level() -> int: return _wiper_level
func get_wiper_angle_deg() -> float: return _wiper_angle_deg
func get_front_door_progress() -> float: return _front_door_progress
func get_luggage_door_progress(idx: int) -> float: return _luggage_progress[idx] if (idx >= 0 and idx < 6) else 0.0
func get_lcd_viewport() -> SubViewport: return _lcd_renderer.get_viewport() if _lcd_renderer != null else null
func set_cockpit_active(is_1p: bool) -> void:
	if _lcd_renderer != null: _lcd_renderer.set_cockpit_active(is_1p)

func set_luggage_targets(states: Array[bool], staggered: bool = true) -> void:
	for i: int in range(mini(states.size(), 6)):
		var tgt: float = 1.0 if states[i] else 0.0
		if not is_equal_approx(_luggage_target[i], tgt):
			_luggage_target[i] = tgt
			_luggage_delay[i] = float(i % 3) * LUGGAGE_BAY_STAGGER_SEC if staggered else 0.0

func set_lights_state(headlights_on: bool, high_beam_on: bool, turn_dir: int, hazard_on: bool, blink_on: bool, brake_on: bool, reverse_on: bool) -> void:
	_light_headlights_on = headlights_on
	_light_high_beam_on = high_beam_on
	_light_turn_dir = turn_dir
	_light_hazard_on = hazard_on
	_light_blink_on = blink_on
	_light_brake_on = brake_on
	_light_reverse_on = reverse_on

func pulse_button(btn_name: String) -> void:
	for i: int in range(BTN_NAMES.size()):
		if BTN_NAMES[i] == btn_name:
			_btn_pulse[i] = 1.0
			return

func set_button_active_states(head: bool, high: bool, hazard: bool, wiper: bool, door_f: bool, door_m: bool, park: bool, retarder: bool) -> void:
	_btn_active[0] = head
	_btn_active[1] = high
	_btn_active[2] = hazard
	_btn_active[3] = wiper
	_btn_active[4] = door_f
	_btn_active[5] = door_m
	_btn_active[6] = park
	_btn_active[7] = retarder

# Main Zero-Allocation Per-Frame Animation Update
func update_animation(delta: float) -> void:
	var dt: float = clampf(delta, 0.0001, 0.05)
	_update_wheels()
	_update_front_door(dt)
	_update_luggage_doors(dt)
	var tel: Dictionary = _physics.get_telemetry_snapshot() if _physics != null else {}
	if not tel.is_empty():
		_update_cockpit_controls(dt, tel)
	_update_wipers(dt)
	_update_buttons(dt)
	_update_lights_dirty()
	if _lcd_renderer != null and not tel.is_empty():
		var any_lugg: bool = false
		for li: int in range(6):
			if _luggage_target[li] > 0.5:
				any_lugg = true
				break
		_lcd_renderer.update(dt, tel, _front_door_target > 0.5, any_lugg)

func _update_wheels() -> void:
	if _physics == null:
		return
	var wheels: Array = _physics.get_wheel_states()
	for i: int in range(mini(wheels.size(), 4)):
		var wn: Node3D = _wheel_nodes[i]
		if wn == null: continue
		var ws: Dictionary = wheels[i] as Dictionary
		var rp: Vector3 = _wheel_rest_pos[i]
		wn.position = Vector3(rp.x, rp.y + float(ws["visual_offset_y"]), rp.z)
		var spin_r: float = float(ws["spin_rad"])
		wn.basis = (Basis(Vector3.UP, float(ws["steer_rad"])) * Basis(Vector3.RIGHT, spin_r)) if i < 2 else Basis(Vector3.RIGHT, spin_r)

func _update_front_door(dt: float) -> void:
	if not is_equal_approx(_front_door_progress, _front_door_target):
		_front_door_progress = move_toward(_front_door_progress, _front_door_target, dt / FRONT_DOOR_DURATION_SEC)
	if is_equal_approx(_front_door_progress, _front_door_applied):
		return
	_front_door_applied = _front_door_progress
	var p: float = _front_door_progress
	var rot_y := Basis(Vector3.UP, p * p * (3.0 - 2.0 * p) * deg_to_rad(_front_door_open_angle_deg))
	if _door_front_arm != null:
		_door_front_arm.basis = rot_y * _door_front_arm_rest_basis
	if _door_front != null:
		var delta_r: Vector3 = rot_y * DOOR_FRONT_ARM_R0 - DOOR_FRONT_ARM_R0
		_door_front.position = _door_front_rest_pos + Vector3(delta_r.x, 0.0, delta_r.z)
		_door_front.basis = _door_front_rest_basis

func _update_luggage_doors(dt: float) -> void:
	for i: int in range(6):
		var ln: Node3D = _luggage_nodes[i]
		if ln == null: continue
		if _luggage_delay[i] > 0.0:
			_luggage_delay[i] = maxf(_luggage_delay[i] - dt, 0.0)
			continue
		if not is_equal_approx(_luggage_progress[i], _luggage_target[i]):
			_luggage_progress[i] = move_toward(_luggage_progress[i], _luggage_target[i], dt / LUGGAGE_DURATION_SEC)
		if is_equal_approx(_luggage_progress[i], _luggage_applied[i]):
			continue
		_luggage_applied[i] = _luggage_progress[i]
		var p: float = _luggage_progress[i]
		var ang_rad: float = p * p * (3.0 - 2.0 * p) * deg_to_rad(_luggage_open_angles[i])
		ln.basis = _luggage_rest_basis[i] * Basis(Vector3.BACK, -ang_rad if i < 3 else ang_rad)

func _update_cockpit_controls(dt: float, t: Dictionary) -> void:
	if _steering_wheel != null:
		_steering_wheel.basis = Basis(_steer_axis, -float(t.get("steer", 0.0)) * deg_to_rad(_steering_lock_deg)) * _steering_rest_basis

	var lerp_k: float = clampf(dt * 12.0, 0.0, 1.0)
	_smooth_speed_kmh = lerpf(_smooth_speed_kmh, float(t.get("speed_kmh", 0.0)), lerp_k)
	_smooth_rpm = lerpf(_smooth_rpm, float(t.get("engine_rpm", 620.0)), lerp_k)

	if _needle_speed != null:
		var spd_deg: float = DIAL_MIN_DEG + clampf(_smooth_speed_kmh / SPEED_DIAL_MAX_KMH, 0.0, 1.0) * DIAL_SWEEP_DEG
		_needle_speed.basis = Basis(_gauge_axis, -deg_to_rad(spd_deg - NEEDLE_SPEED_REST_DEG)) * _needle_speed_rest_basis
	if _needle_rpm != null:
		var rpm_deg: float = DIAL_MIN_DEG + clampf(_smooth_rpm / RPM_DIAL_MAX, 0.0, 1.0) * DIAL_SWEEP_DEG
		_needle_rpm.basis = Basis(_gauge_axis, -deg_to_rad(rpm_deg - NEEDLE_RPM_REST_DEG)) * _needle_rpm_rest_basis

	var pk: float = clampf(dt * 16.0, 0.0, 1.0)
	_smooth_throttle = lerpf(_smooth_throttle, float(t.get("throttle", 0.0)), pk)
	_smooth_brake = lerpf(_smooth_brake, float(t.get("brake", 0.0)), pk)
	if _pedal_gas != null:
		_pedal_gas.basis = Basis(Vector3.RIGHT, -_smooth_throttle * deg_to_rad(18.0)) * _pedal_gas_rest_basis
	if _pedal_brake != null:
		_pedal_brake.basis = Basis(Vector3.RIGHT, -_smooth_brake * deg_to_rad(14.0)) * _pedal_brake_rest_basis
		_pedal_brake.position = _pedal_brake_rest_pos + Vector3(0.0, -0.008 * _smooth_brake, -0.024 * _smooth_brake)

	if _gear_lever != null:
		var tgt_pitch_deg: float = 0.0
		var tgt_roll_deg: float = 0.0
		if int(t.get("gearbox_mode", GameConstants.GearboxMode.AUTO)) == GameConstants.GearboxMode.MANUAL:
			var gate: Vector2 = MANUAL_GEAR_GATES.get(int(t.get("current_gear", 0)), Vector2.ZERO) as Vector2
			tgt_pitch_deg = gate.x
			tgt_roll_deg = gate.y
		else:
			var auto_g: int = int(t.get("auto_gear", GameConstants.AutoGear.NEUTRAL))
			if auto_g == GameConstants.AutoGear.PARK: tgt_pitch_deg = -12.0
			elif auto_g == GameConstants.AutoGear.REVERSE: tgt_pitch_deg = -6.0
			elif auto_g == GameConstants.AutoGear.DRIVE: tgt_pitch_deg = 10.0
		var gk: float = clampf(dt * 14.0, 0.0, 1.0)
		_gear_pitch_cur = lerpf(_gear_pitch_cur, tgt_pitch_deg, gk)
		_gear_roll_cur = lerpf(_gear_roll_cur, tgt_roll_deg, gk)
		_gear_lever.basis = Basis(Vector3.RIGHT, deg_to_rad(_gear_pitch_cur)) * Basis(Vector3.BACK, deg_to_rad(_gear_roll_cur)) * _gear_lever_rest_basis

	if _parking_lever != null:
		_parking_prog = move_toward(_parking_prog, 1.0 if bool(t.get("parking_brake", true)) else 0.0, dt * 6.0)
		_parking_lever.basis = Basis(Vector3.RIGHT, _parking_prog * deg_to_rad(28.0)) * _parking_lever_rest_basis

	if _stalk_left != null:
		_stalk_left.basis = Basis(Vector3.BACK, float(_light_turn_dir) * deg_to_rad(12.0)) * Basis(Vector3.RIGHT, -deg_to_rad(9.0) if _light_high_beam_on else 0.0) * _stalk_left_rest_basis
	if _stalk_right != null:
		var ret_ang: float = -(float(int(t.get("retarder_level", 0))) / 3.0) * deg_to_rad(18.0)
		_stalk_right.basis = Basis(Vector3.BACK, ret_ang) * Basis(Vector3.RIGHT, float(_wiper_level) * deg_to_rad(4.0)) * _stalk_right_rest_basis

func _update_wipers(dt: float) -> void:
	if _wiper_l == null and _wiper_r == null:
		return
	var target_deg: float = 0.0
	if _wiper_level > 0:
		var freq: float = 0.45 if _wiper_level == 1 else (1.05 if _wiper_level == 2 else 1.65)
		_wiper_phase = fposmod(_wiper_phase + dt * freq * TAU, TAU)
		target_deg = (0.5 - 0.5 * cos(_wiper_phase)) * WIPER_MAX_SWEEP_DEG
	else:
		_wiper_phase = 0.0
	_wiper_angle_deg = move_toward(_wiper_angle_deg, target_deg, dt * 260.0)
	var rad: float = deg_to_rad(_wiper_angle_deg)
	if _wiper_l != null: _wiper_l.basis = Basis(_wiper_axis, rad) * _wiper_l_rest_basis
	if _wiper_r != null: _wiper_r.basis = Basis(_wiper_axis, -rad) * _wiper_r_rest_basis

func _update_buttons(dt: float) -> void:
	for i: int in range(BTN_NAMES.size()):
		var bn: Node3D = _btn_nodes[i]
		if bn == null: continue
		if _btn_pulse[i] > 0.0:
			_btn_pulse[i] = maxf(_btn_pulse[i] - dt * 5.0, 0.0)
		var dip: float = _btn_pulse[i] * 0.0045
		bn.position = _btn_rest_pos[i] + Vector3(0.0, -dip * 0.5, -dip)
		bn.basis = _btn_rest_basis[i] * Basis(Vector3.RIGHT, deg_to_rad(8.0) if _btn_active[i] else deg_to_rad(-4.0))

func _update_lights_dirty() -> void:
	var turn_l_lit: bool = _light_blink_on and (_light_hazard_on or _light_turn_dir < 0)
	var turn_r_lit: bool = _light_blink_on and (_light_hazard_on or _light_turn_dir > 0)
	var mask: int = (1 if _light_headlights_on else 0) | ((1 if _light_high_beam_on else 0) << 1) | ((1 if _light_brake_on else 0) << 2) | ((1 if turn_l_lit else 0) << 3) | ((1 if turn_r_lit else 0) << 4) | ((1 if _light_reverse_on else 0) << 5)
	if mask == _light_state_mask:
		return
	_light_state_mask = mask
	var head_e: float = 7.5 if (_light_headlights_on and _light_high_beam_on) else (3.8 if _light_headlights_on else 0.0)
	var tail_e: float = 4.2 if _light_brake_on else (1.1 if _light_headlights_on else 0.0)
	_set_light_emissive(0, Color(0.95, 0.97, 1.0), head_e)
	_set_light_emissive(1, Color(0.95, 0.97, 1.0), head_e)
	_set_light_emissive(2, Color(1.0, 0.10, 0.08), tail_e)
	_set_light_emissive(3, Color(1.0, 0.10, 0.08), tail_e)
	_set_light_emissive(4, Color(1.0, 0.08, 0.06), 4.6 if _light_brake_on else 0.0)
	_set_light_emissive(5, Color(1.0, 0.58, 0.05), 4.0 if turn_l_lit else 0.0)
	_set_light_emissive(6, Color(1.0, 0.58, 0.05), 4.0 if turn_r_lit else 0.0)
	_set_light_emissive(7, Color(1.0, 0.58, 0.05), 4.0 if turn_l_lit else 0.0)
	_set_light_emissive(8, Color(1.0, 0.58, 0.05), 4.0 if turn_r_lit else 0.0)
	_set_light_emissive(9, Color(0.95, 0.97, 1.0), 3.8 if _light_reverse_on else 0.0)
	_set_light_emissive(10, Color(0.95, 0.97, 1.0), 3.8 if _light_reverse_on else 0.0)

func _set_light_emissive(idx: int, col: Color, energy: float) -> void:
	if idx < 0 or idx >= _light_materials.size(): return
	var mat: StandardMaterial3D = _light_materials[idx]
	if mat == null: return
	var is_lit: bool = energy > 0.001
	mat.emission_enabled = is_lit
	mat.emission = col
	mat.emission_energy_multiplier = energy if is_lit else 0.0

func _read_node_extra_float(node: Node, key: String, fallback: float) -> float:
	if node == null: return fallback
	if node.has_meta(key):
		var v: Variant = node.get_meta(key)
		if v is float or v is int: return float(v)
	if node.has_meta("extras"):
		var ex: Variant = node.get_meta("extras")
		if ex is Dictionary and (ex as Dictionary).has(key):
			var ev: Variant = (ex as Dictionary)[key]
			if ev is float or ev is int: return float(ev)
	return fallback
