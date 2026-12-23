class_name CockpitAnimator
extends Node

# Zero-Allocation Heavy-Coach Cockpit, Door, Luggage, Wheel, Gauge & Live LCD Animator (v0.1.12)
# Verified directly against tools/blender/bluesky_45/mod04_cockpit_dash.py & blueprint.py:
#   - SteeringWheel: 47 deg column normal (0, sin 47, cos 47), +-540 deg lock
#   - Needle_Speed:  43 deg gauge normal (0, sin 43, cos 43), 0..140 km/h over -135..+135 deg, rest pose -132 deg
#   - Needle_RPM:    43 deg gauge normal (0, sin 43, cos 43), 0..3000 RPM over -135..+135 deg, rest pose -104 deg
#   - Door_Front:    pantograph swing-plug (-118 deg arm, exact r0=(0.125, 0.18, -0.450), dx=+0.214m, dz=+0.772m)
#   - LuggageDoor_L1..L3 (-62 deg +Z) & LuggageDoor_R1..R3 (+62 deg +Z), 0.08s bay stagger
#   - Dash_LCD_Surface: live 224x240 SubViewport @ 10 Hz dirty-checked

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

const LCD_WIDTH: int = 224
const LCD_HEIGHT: int = 240
const LCD_UPDATE_INTERVAL_SEC: float = 0.10

const _VehiclePhysicsScript := preload("res://gameplay/VehiclePhysics.gd")

const WHEEL_NAMES: Array[String] = ["Wheel_FL", "Wheel_FR", "Wheel_RL", "Wheel_RR"]
const LUGGAGE_NAMES: Array[String] = [
	"LuggageDoor_L1", "LuggageDoor_L2", "LuggageDoor_L3",
	"LuggageDoor_R1", "LuggageDoor_R2", "LuggageDoor_R3",
]
const BTN_NAMES: Array[String] = [
	"Btn_Headlights", "Btn_HighBeam", "Btn_Hazard", "Btn_Wiper",
	"Btn_DoorFront", "Btn_DoorMid", "Btn_ParkingBrake", "Btn_Retarder",
]
const LIGHT_NAMES: Array[String] = [
	"Light_Head_L", "Light_Head_R",
	"Light_Brake_L", "Light_Brake_R", "Light_Brake_High",
	"Light_Turn_FL", "Light_Turn_FR", "Light_Turn_RL", "Light_Turn_RR",
	"Light_Reverse_L", "Light_Reverse_R",
]

var _steer_axis: Vector3 = Vector3(0.0, sin(deg_to_rad(STEER_COLUMN_TILT_DEG)), cos(deg_to_rad(STEER_COLUMN_TILT_DEG))).normalized()
var _gauge_axis: Vector3 = Vector3(0.0, sin(deg_to_rad(GAUGE_CLUSTER_TILT_DEG)), cos(deg_to_rad(GAUGE_CLUSTER_TILT_DEG))).normalized()
var _wiper_axis: Vector3 = Vector3(0.0, -0.20, 0.98).normalized()

var _physics: _VehiclePhysicsScript = null
var _steering_lock_deg: float = 540.0
var _max_passengers: int = 45
var _is_cockpit_1p: bool = true

# --- Cached Animated Node References & Rest Poses ---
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
var _luggage_rest_basis: Array[Basis] = [
	Basis.IDENTITY, Basis.IDENTITY, Basis.IDENTITY,
	Basis.IDENTITY, Basis.IDENTITY, Basis.IDENTITY,
]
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
var _btn_rest_pos: Array[Vector3] = [
	Vector3.ZERO, Vector3.ZERO, Vector3.ZERO, Vector3.ZERO,
	Vector3.ZERO, Vector3.ZERO, Vector3.ZERO, Vector3.ZERO,
]
var _btn_rest_basis: Array[Basis] = [
	Basis.IDENTITY, Basis.IDENTITY, Basis.IDENTITY, Basis.IDENTITY,
	Basis.IDENTITY, Basis.IDENTITY, Basis.IDENTITY, Basis.IDENTITY,
]
var _btn_active: Array[bool] = [false, false, false, false, false, false, true, false]
var _btn_pulse: PackedFloat32Array = PackedFloat32Array([0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0])

# --- Exterior Light Meshes & Unique Runtime Materials ---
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

# --- Live 224x240 Dashboard TFT SubViewport ---
var _lcd_mesh: MeshInstance3D = null
var _lcd_surface_idx: int = 0
var _lcd_viewport: SubViewport = null
var _lcd_canvas: _DashLCDCanvas = null
var _lcd_material: StandardMaterial3D = null
var _lcd_timer: float = 0.0
var _lcd_last_hash: int = -1

# --- Smoothed Display Values ---
var _smooth_speed_kmh: float = 0.0
var _smooth_rpm: float = 620.0


class _DashLCDCanvas extends Control:
	var speed_kmh: int = 0
	var gear_label: String = "N"
	var air_bar: float = 9.2
	var air_max_bar: float = 10.0
	var brake_temp_c: int = 45
	var retarder_level: int = 0
	var passengers: int = 28
	var max_passengers: int = 45
	var fuel_pct: int = 85
	var park_on: bool = true
	var door_open: bool = false
	var luggage_open: bool = false
	var kneel_on: bool = false
	var low_air: bool = false
	var abs_active: bool = false
	var tcs_active: bool = false
	var fade_warn: bool = false

	func _draw() -> void:
		var w: float = size.x
		var h: float = size.y
		var font: Font = ThemeDB.fallback_font

		# Dark blue TFT backdrop & crisp cyan border
		draw_rect(Rect2(0.0, 0.0, w, h), Color(0.025, 0.055, 0.105, 1.0), true)
		draw_rect(Rect2(2.0, 2.0, w - 4.0, h - 4.0), Color(0.20, 0.64, 0.92, 1.0), false, 2.0)

		# Header strip
		draw_rect(Rect2(4.0, 4.0, w - 8.0, 24.0), Color(0.045, 0.14, 0.26, 1.0), true)
		draw_string(font, Vector2(12.0, 21.0), "BLUESKY 45", HORIZONTAL_ALIGNMENT_LEFT, -1, 13, Color(0.92, 0.97, 1.0, 1.0))
		draw_string(font, Vector2(w - 64.0, 21.0), "R%d" % retarder_level, HORIZONTAL_ALIGNMENT_RIGHT, 52.0, 13, Color(0.98, 0.68, 0.18, 1.0) if retarder_level > 0 else Color(0.45, 0.62, 0.78, 1.0))

		# Gear badge (left) + Digital Speed (right)
		draw_rect(Rect2(10.0, 34.0, 62.0, 56.0), Color(0.04, 0.18, 0.15, 1.0), true)
		draw_rect(Rect2(10.0, 34.0, 62.0, 56.0), Color(0.22, 0.86, 0.56, 1.0), false, 1.5)
		draw_string(font, Vector2(12.0, 74.0), gear_label, HORIZONTAL_ALIGNMENT_CENTER, 58.0, 30, Color(0.24, 0.96, 0.56, 1.0))

		draw_string(font, Vector2(78.0, 70.0), "%03d" % speed_kmh, HORIZONTAL_ALIGNMENT_RIGHT, 132.0, 36, Color(0.96, 0.99, 1.0, 1.0))
		draw_string(font, Vector2(78.0, 88.0), "KM/H", HORIZONTAL_ALIGNMENT_RIGHT, 132.0, 11, Color(0.32, 0.84, 1.0, 1.0))

		# Air Pressure bar
		var air_col: Color = Color(0.96, 0.24, 0.24, 1.0) if low_air else Color(0.24, 0.82, 1.0, 1.0)
		draw_string(font, Vector2(12.0, 112.0), "AIR %.1f BAR" % air_bar, HORIZONTAL_ALIGNMENT_LEFT, -1, 12, air_col)
		draw_rect(Rect2(12.0, 117.0, w - 24.0, 10.0), Color(0.06, 0.10, 0.16, 1.0), true)
		var air_frac: float = clampf(air_bar / maxf(air_max_bar, 1.0), 0.0, 1.0)
		draw_rect(Rect2(13.0, 118.0, (w - 26.0) * air_frac, 8.0), air_col, true)

		# Brake temperature bar
		var tmp_col: Color = Color(0.96, 0.22, 0.22, 1.0) if fade_warn else (Color(0.98, 0.68, 0.18, 1.0) if brake_temp_c > 220 else Color(0.26, 0.88, 0.52, 1.0))
		draw_string(font, Vector2(12.0, 146.0), "PHANH %d C" % brake_temp_c, HORIZONTAL_ALIGNMENT_LEFT, -1, 12, tmp_col)
		if fade_warn:
			draw_string(font, Vector2(w - 74.0, 146.0), "QUA NHIET", HORIZONTAL_ALIGNMENT_RIGHT, 62.0, 11, Color(1.0, 0.30, 0.26, 1.0))
		draw_rect(Rect2(12.0, 151.0, w - 24.0, 8.0), Color(0.06, 0.10, 0.16, 1.0), true)
		var tmp_frac: float = clampf(float(brake_temp_c - 45) / 605.0, 0.0, 1.0)
		draw_rect(Rect2(13.0, 152.0, (w - 26.0) * tmp_frac, 6.0), tmp_col, true)

		# Warning pill row (PARK, DOOR, LUGG, KNEEL / ABS / TCS)
		_draw_pill(font, Rect2(10.0, 168.0, 48.0, 22.0), "PARK", park_on, Color(0.92, 0.22, 0.24, 1.0))
		_draw_pill(font, Rect2(62.0, 168.0, 48.0, 22.0), "CUA", door_open, Color(0.96, 0.60, 0.14, 1.0))
		_draw_pill(font, Rect2(114.0, 168.0, 48.0, 22.0), "HAM", luggage_open, Color(0.96, 0.60, 0.14, 1.0))
		var right_pill_lbl: String = "ABS" if abs_active else ("TCS" if tcs_active else "HA")
		var right_pill_on: bool = abs_active or tcs_active or kneel_on
		var right_pill_col: Color = Color(0.98, 0.72, 0.16, 1.0) if (abs_active or tcs_active) else Color(0.24, 0.78, 0.98, 1.0)
		_draw_pill(font, Rect2(166.0, 168.0, 48.0, 22.0), right_pill_lbl, right_pill_on, right_pill_col)

		# Footer: Passengers & Fuel
		draw_rect(Rect2(4.0, 198.0, w - 8.0, 38.0), Color(0.03, 0.08, 0.15, 1.0), true)
		draw_string(font, Vector2(12.0, 216.0), "KHACH %02d/%02d" % [passengers, max_passengers], HORIZONTAL_ALIGNMENT_LEFT, -1, 12, Color(0.88, 0.94, 1.0, 1.0))
		draw_string(font, Vector2(w - 78.0, 216.0), "DAU %d%%" % fuel_pct, HORIZONTAL_ALIGNMENT_RIGHT, 66.0, 12, Color(0.32, 0.92, 0.62, 1.0) if fuel_pct > 18 else Color(0.96, 0.26, 0.24, 1.0))
		draw_rect(Rect2(12.0, 223.0, w - 24.0, 7.0), Color(0.06, 0.10, 0.16, 1.0), true)
		var fuel_frac: float = clampf(float(fuel_pct) * 0.01, 0.0, 1.0)
		draw_rect(Rect2(13.0, 224.0, (w - 26.0) * fuel_frac, 5.0), Color(0.28, 0.88, 0.56, 1.0) if fuel_pct > 18 else Color(0.96, 0.26, 0.24, 1.0), true)

	func _draw_pill(font: Font, rect: Rect2, label: String, active: bool, active_col: Color) -> void:
		var bg: Color = active_col if active else Color(0.06, 0.10, 0.16, 1.0)
		var fg: Color = Color(0.03, 0.05, 0.08, 1.0) if active else Color(0.34, 0.42, 0.52, 1.0)
		draw_rect(rect, bg, true)
		draw_rect(rect, active_col if active else Color(0.18, 0.26, 0.36, 1.0), false, 1.0)
		draw_string(font, Vector2(rect.position.x, rect.position.y + 15.0), label, HORIZONTAL_ALIGNMENT_CENTER, rect.size.x, 11, fg)


func _init() -> void:
	process_mode = Node.PROCESS_MODE_PAUSABLE


func _exit_tree() -> void:
	if _lcd_mesh != null and is_instance_valid(_lcd_mesh):
		_lcd_mesh.set_surface_override_material(_lcd_surface_idx, null)
	if _lcd_material != null:
		_lcd_material.emission_texture = null
		_lcd_material.albedo_texture = null
	if _lcd_viewport != null and is_instance_valid(_lcd_viewport):
		_lcd_viewport.render_target_update_mode = SubViewport.UPDATE_DISABLED
	for i: int in range(_light_meshes.size()):
		var lm: MeshInstance3D = _light_meshes[i]
		if lm != null and is_instance_valid(lm):
			var s_idx: int = _light_surface_indices[i] if i < _light_surface_indices.size() else 0
			lm.set_surface_override_material(s_idx, null)
	_light_meshes.clear()
	_light_materials.clear()
	_light_surface_indices.clear()
	_lcd_material = null
	_lcd_mesh = null
	_lcd_canvas = null
	_lcd_viewport = null
	_physics = null
	for i: int in range(_wheel_nodes.size()):
		_wheel_nodes[i] = null
	for i: int in range(_luggage_nodes.size()):
		_luggage_nodes[i] = null
	for i: int in range(_btn_nodes.size()):
		_btn_nodes[i] = null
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
	var st: Variant = bus_data.get("steering", null)
	if st is Dictionary:
		_steering_lock_deg = float((st as Dictionary).get("steering_wheel_lock_deg", 540.0))
	var ml: Variant = bus_data.get("mass_and_load", null)
	if ml is Dictionary:
		_max_passengers = maxi(int((ml as Dictionary).get("max_passengers", 45)), 1)

	if bus_visual == null:
		return

	# 4 Wheels
	for i: int in range(WHEEL_NAMES.size()):
		var wn: Node3D = bus_visual.find_child(WHEEL_NAMES[i], true, false) as Node3D
		_wheel_nodes[i] = wn
		if wn != null:
			_wheel_rest_pos[i] = wn.position

	# Front Swing-Plug Door + Pantograph Arm
	_door_front = bus_visual.find_child("Door_Front", true, false) as Node3D
	_door_front_arm = bus_visual.find_child("Door_Front_Arm", true, false) as Node3D
	if _door_front != null:
		_door_front_rest_pos = _door_front.position
		_door_front_rest_basis = _door_front.basis
		_front_door_open_angle_deg = _read_node_extra_float(_door_front, "open_angle_deg", FRONT_DOOR_DEFAULT_ANGLE_DEG)
	if _door_front_arm != null:
		_door_front_arm_rest_basis = _door_front_arm.basis

	# 6 Upward-Lift Luggage Doors
	for i: int in range(LUGGAGE_NAMES.size()):
		var ln: Node3D = bus_visual.find_child(LUGGAGE_NAMES[i], true, false) as Node3D
		_luggage_nodes[i] = ln
		if ln != null:
			_luggage_rest_basis[i] = ln.basis
			_luggage_open_angles[i] = _read_node_extra_float(ln, "open_angle_deg", LUGGAGE_DEFAULT_ANGLE_DEG)

	# Steering, Needles, Controls, Wipers
	_steering_wheel = bus_visual.find_child("SteeringWheel", true, false) as Node3D
	if _steering_wheel != null:
		_steering_rest_basis = _steering_wheel.basis

	_needle_speed = bus_visual.find_child("Needle_Speed", true, false) as Node3D
	if _needle_speed != null:
		_needle_speed_rest_basis = _needle_speed.basis

	_needle_rpm = bus_visual.find_child("Needle_RPM", true, false) as Node3D
	if _needle_rpm != null:
		_needle_rpm_rest_basis = _needle_rpm.basis

	_gear_lever = bus_visual.find_child("GearLever", true, false) as Node3D
	if _gear_lever != null:
		_gear_lever_rest_basis = _gear_lever.basis

	_parking_lever = bus_visual.find_child("ParkingBrakeLever", true, false) as Node3D
	if _parking_lever != null:
		_parking_lever_rest_basis = _parking_lever.basis

	_pedal_gas = bus_visual.find_child("Pedal_Gas", true, false) as Node3D
	if _pedal_gas != null:
		_pedal_gas_rest_basis = _pedal_gas.basis

	_pedal_brake = bus_visual.find_child("Pedal_Brake", true, false) as Node3D
	if _pedal_brake != null:
		_pedal_brake_rest_pos = _pedal_brake.position
		_pedal_brake_rest_basis = _pedal_brake.basis

	_stalk_left = bus_visual.find_child("Stalk_Left", true, false) as Node3D
	if _stalk_left != null:
		_stalk_left_rest_basis = _stalk_left.basis

	_stalk_right = bus_visual.find_child("Stalk_Right", true, false) as Node3D
	if _stalk_right != null:
		_stalk_right_rest_basis = _stalk_right.basis

	_wiper_l = bus_visual.find_child("Wiper_L", true, false) as Node3D
	if _wiper_l != null:
		_wiper_l_rest_basis = _wiper_l.basis

	_wiper_r = bus_visual.find_child("Wiper_R", true, false) as Node3D
	if _wiper_r != null:
		_wiper_r_rest_basis = _wiper_r.basis

	# 8 Interactive Dashboard Switches
	for i: int in range(BTN_NAMES.size()):
		var bn: Node3D = bus_visual.find_child(BTN_NAMES[i], true, false) as Node3D
		_btn_nodes[i] = bn
		if bn != null:
			_btn_rest_pos[i] = bn.position
			_btn_rest_basis[i] = bn.basis

	# 11 Exterior Emissive Light Meshes (unique per-mesh material override so zero cross-mutation)
	_bind_lights(bus_visual)

	# Live 224x240 Dashboard TFT SubViewport
	_bind_dash_lcd(bus_visual)

	# Pose initial idle state immediately
	_front_door_applied = -1.0
	for i: int in range(6):
		_luggage_applied[i] = -1.0
	_light_state_mask = -1
	update_animation(0.016)


func _bind_lights(bus_visual: Node3D) -> void:
	_light_meshes.clear()
	_light_materials.clear()
	_light_surface_indices.clear()
	for i: int in range(LIGHT_NAMES.size()):
		var lm: MeshInstance3D = bus_visual.find_child(LIGHT_NAMES[i], true, false) as MeshInstance3D
		_light_meshes.append(lm)
		if lm != null and lm.mesh != null and lm.mesh.get_surface_count() > 0:
			var target_surf: int = 0
			var surf_count: int = lm.mesh.get_surface_count()
			for s_idx: int in range(surf_count):
				var s_mat: Material = lm.mesh.surface_get_material(s_idx)
				if s_mat != null:
					var m_name: String = s_mat.resource_name.strip_edges()
					if (
						m_name.begins_with("mat_led_white")
						or m_name.begins_with("mat_lens_red")
						or m_name.begins_with("mat_lens_amber")
					):
						target_surf = s_idx
						break
			var src: Material = lm.get_active_material(target_surf)
			var dup: StandardMaterial3D = null
			if src is StandardMaterial3D:
				dup = (src as StandardMaterial3D).duplicate() as StandardMaterial3D
			else:
				dup = StandardMaterial3D.new()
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


func _bind_dash_lcd(bus_visual: Node3D) -> void:
	_lcd_mesh = bus_visual.find_child("Dash_LCD_Surface", true, false) as MeshInstance3D
	if _lcd_mesh == null or _lcd_mesh.mesh == null or _lcd_mesh.mesh.get_surface_count() <= 0:
		return

	_lcd_surface_idx = 0
	for s_idx: int in range(_lcd_mesh.mesh.get_surface_count()):
		var mat: Material = _lcd_mesh.mesh.surface_get_material(s_idx)
		if mat != null and mat.resource_name == "mat_lens_clear":
			_lcd_surface_idx = s_idx
			break

	if _lcd_viewport == null:
		_lcd_viewport = SubViewport.new()
		_lcd_viewport.name = "DashLCDViewport"
		_lcd_viewport.size = Vector2i(LCD_WIDTH, LCD_HEIGHT)
		_lcd_viewport.disable_3d = true
		_lcd_viewport.transparent_bg = false
		_lcd_viewport.positional_shadow_atlas_size = 0
		_lcd_viewport.render_target_update_mode = SubViewport.UPDATE_ONCE
		add_child(_lcd_viewport)

		_lcd_canvas = _DashLCDCanvas.new()
		_lcd_canvas.name = "DashLCDCanvas"
		_lcd_canvas.position = Vector2.ZERO
		_lcd_canvas.size = Vector2(float(LCD_WIDTH), float(LCD_HEIGHT))
		_lcd_canvas.max_passengers = _max_passengers
		_lcd_viewport.add_child(_lcd_canvas)

	if _lcd_material != null:
		_lcd_material.emission_texture = null
		_lcd_material.albedo_texture = null

	_lcd_material = StandardMaterial3D.new()
	_lcd_material.shading_mode = BaseMaterial3D.SHADING_MODE_PER_PIXEL
	_lcd_material.cull_mode = BaseMaterial3D.CULL_BACK
	_lcd_material.transparency = BaseMaterial3D.TRANSPARENCY_DISABLED
	_lcd_material.albedo_color = Color(0.04, 0.05, 0.07, 1.0)
	_lcd_material.roughness = 0.14
	_lcd_material.metallic = 0.0
	_lcd_material.metallic_specular = 0.60
	_lcd_material.emission_enabled = true
	_lcd_material.emission = Color(0.0, 0.0, 0.0, 1.0)
	_lcd_material.emission_operator = BaseMaterial3D.EMISSION_OP_ADD
	_lcd_material.emission_texture = _lcd_viewport.get_texture()
	_lcd_material.emission_energy_multiplier = 1.32
	_lcd_mesh.set_surface_override_material(_lcd_surface_idx, _lcd_material)
	_lcd_last_hash = -1


# ---------------------------------------------------------------------------
# Public State Setters (Called by BusController)
# ---------------------------------------------------------------------------
func set_front_door_target(is_open: bool) -> void:
	_front_door_target = 1.0 if is_open else 0.0


func set_luggage_targets(states: Array[bool], staggered: bool = true) -> void:
	var n: int = mini(states.size(), 6)
	for i: int in range(n):
		var tgt: float = 1.0 if states[i] else 0.0
		if not is_equal_approx(_luggage_target[i], tgt):
			_luggage_target[i] = tgt
			var bay_idx: int = i % 3
			_luggage_delay[i] = float(bay_idx) * LUGGAGE_BAY_STAGGER_SEC if staggered else 0.0


func set_lights_state(
	headlights_on: bool,
	high_beam_on: bool,
	turn_dir: int,
	hazard_on: bool,
	blink_on: bool,
	brake_on: bool,
	reverse_on: bool
) -> void:
	_light_headlights_on = headlights_on
	_light_high_beam_on = high_beam_on
	_light_turn_dir = turn_dir
	_light_hazard_on = hazard_on
	_light_blink_on = blink_on
	_light_brake_on = brake_on
	_light_reverse_on = reverse_on


func set_wiper_level(level: int) -> void:
	_wiper_level = clampi(level, 0, 3)


func set_cockpit_active(is_1p: bool) -> void:
	_is_cockpit_1p = is_1p
	if _is_cockpit_1p:
		_lcd_last_hash = -1


func pulse_button(btn_name: String) -> void:
	for i: int in range(BTN_NAMES.size()):
		if BTN_NAMES[i] == btn_name:
			_btn_pulse[i] = 1.0
			return


func set_button_active_states(
	head: bool,
	high: bool,
	hazard: bool,
	wiper: bool,
	door_f: bool,
	door_m: bool,
	park: bool,
	retarder: bool
) -> void:
	_btn_active[0] = head
	_btn_active[1] = high
	_btn_active[2] = hazard
	_btn_active[3] = wiper
	_btn_active[4] = door_f
	_btn_active[5] = door_m
	_btn_active[6] = park
	_btn_active[7] = retarder


func get_front_door_progress() -> float:
	return _front_door_progress


func get_luggage_door_progress(idx: int) -> float:
	if idx < 0 or idx >= 6:
		return 0.0
	return _luggage_progress[idx]


func get_lcd_viewport() -> SubViewport:
	return _lcd_viewport


# ---------------------------------------------------------------------------
# Main Zero-Allocation Per-Frame Animation Update
# ---------------------------------------------------------------------------
func update_animation(delta: float) -> void:
	var dt: float = clampf(delta, 0.0001, 0.05)

	_update_wheels()
	_update_front_door(dt)
	_update_luggage_doors(dt)
	_update_cockpit_controls(dt)
	_update_wipers(dt)
	_update_buttons(dt)
	_update_lights_dirty()
	_update_dash_lcd(dt)


func _update_wheels() -> void:
	if _physics == null:
		return
	var wheels: Array = _physics.get_wheel_states()
	var n: int = mini(wheels.size(), 4)
	for i: int in range(n):
		var wn: Node3D = _wheel_nodes[i]
		if wn == null:
			continue
		var ws: Dictionary = wheels[i] as Dictionary
		var off_y: float = float(ws["visual_offset_y"])
		var spin_r: float = float(ws["spin_rad"])
		var steer_r: float = float(ws["steer_rad"])
		var rp: Vector3 = _wheel_rest_pos[i]
		wn.position = Vector3(rp.x, rp.y + off_y, rp.z)
		if i < 2:
			wn.basis = Basis(Vector3.UP, steer_r) * Basis(Vector3.RIGHT, spin_r)
		else:
			wn.basis = Basis(Vector3.RIGHT, spin_r)


func _update_front_door(dt: float) -> void:
	if not is_equal_approx(_front_door_progress, _front_door_target):
		_front_door_progress = move_toward(_front_door_progress, _front_door_target, dt / FRONT_DOOR_DURATION_SEC)
	if is_equal_approx(_front_door_progress, _front_door_applied):
		return
	_front_door_applied = _front_door_progress

	var p: float = _front_door_progress
	var smooth_p: float = p * p * (3.0 - 2.0 * p)
	var arm_ang: float = smooth_p * deg_to_rad(_front_door_open_angle_deg)
	var rot_y := Basis(Vector3.UP, arm_ang)
	if _door_front_arm != null:
		_door_front_arm.basis = rot_y * _door_front_arm_rest_basis
	if _door_front != null:
		var delta_r: Vector3 = rot_y * DOOR_FRONT_ARM_R0 - DOOR_FRONT_ARM_R0
		_door_front.position = _door_front_rest_pos + Vector3(delta_r.x, 0.0, delta_r.z)
		_door_front.basis = _door_front_rest_basis


func _update_luggage_doors(dt: float) -> void:
	for i: int in range(6):
		var ln: Node3D = _luggage_nodes[i]
		if ln == null:
			continue
		if _luggage_delay[i] > 0.0:
			_luggage_delay[i] = maxf(_luggage_delay[i] - dt, 0.0)
			continue
		if not is_equal_approx(_luggage_progress[i], _luggage_target[i]):
			_luggage_progress[i] = move_toward(_luggage_progress[i], _luggage_target[i], dt / LUGGAGE_DURATION_SEC)
		if is_equal_approx(_luggage_progress[i], _luggage_applied[i]):
			continue
		_luggage_applied[i] = _luggage_progress[i]
		var p: float = _luggage_progress[i]
		var smooth_p: float = p * p * (3.0 - 2.0 * p)
		var ang_rad: float = smooth_p * deg_to_rad(_luggage_open_angles[i])
		# Left doors (0..2) swing -angle around +Z (outward -X & upward); Right doors (3..5) swing +angle around +Z
		var signed_ang: float = -ang_rad if i < 3 else ang_rad
		ln.basis = _luggage_rest_basis[i] * Basis(Vector3.BACK, signed_ang)


func _update_cockpit_controls(dt: float) -> void:
	if _physics == null:
		return
	var t: Dictionary = _physics.get_telemetry_snapshot()
	var steer: float = float(t.get("steer", 0.0))
	var spd: float = float(t.get("speed_kmh", 0.0))
	var rpm: float = float(t.get("engine_rpm", 620.0))
	var thr: float = float(t.get("throttle", 0.0))
	var brk: float = float(t.get("brake", 0.0))
	var park: bool = bool(t.get("parking_brake", true))
	var ret_lvl: int = int(t.get("retarder_level", 0))
	var g_mode: int = int(t.get("gearbox_mode", GameConstants.GearboxMode.AUTO))
	var auto_g: int = int(t.get("auto_gear", GameConstants.AutoGear.NEUTRAL))
	var cur_g: int = int(t.get("current_gear", 0))

	# SteeringWheel around true 47-deg column axis
	if _steering_wheel != null:
		var sw_rad: float = -steer * deg_to_rad(_steering_lock_deg)
		_steering_wheel.basis = Basis(_steer_axis, sw_rad) * _steering_rest_basis

	# Smoothed Speed & RPM needles around true 43-deg gauge normal (clockwise = -angle)
	var lerp_k: float = clampf(dt * 12.0, 0.0, 1.0)
	_smooth_speed_kmh = lerpf(_smooth_speed_kmh, spd, lerp_k)
	_smooth_rpm = lerpf(_smooth_rpm, rpm, lerp_k)

	if _needle_speed != null:
		var spd_frac: float = clampf(_smooth_speed_kmh / SPEED_DIAL_MAX_KMH, 0.0, 1.0)
		var spd_target_deg: float = DIAL_MIN_DEG + spd_frac * DIAL_SWEEP_DEG
		var spd_delta_rad: float = deg_to_rad(spd_target_deg - NEEDLE_SPEED_REST_DEG)
		_needle_speed.basis = Basis(_gauge_axis, -spd_delta_rad) * _needle_speed_rest_basis

	if _needle_rpm != null:
		var rpm_frac: float = clampf(_smooth_rpm / RPM_DIAL_MAX, 0.0, 1.0)
		var rpm_target_deg: float = DIAL_MIN_DEG + rpm_frac * DIAL_SWEEP_DEG
		var rpm_delta_rad: float = deg_to_rad(rpm_target_deg - NEEDLE_RPM_REST_DEG)
		_needle_rpm.basis = Basis(_gauge_axis, -rpm_delta_rad) * _needle_rpm_rest_basis

	# Pedals
	_smooth_throttle = lerpf(_smooth_throttle, thr, clampf(dt * 16.0, 0.0, 1.0))
	_smooth_brake = lerpf(_smooth_brake, brk, clampf(dt * 16.0, 0.0, 1.0))
	if _pedal_gas != null:
		_pedal_gas.basis = Basis(Vector3.RIGHT, -_smooth_throttle * deg_to_rad(18.0)) * _pedal_gas_rest_basis
	if _pedal_brake != null:
		_pedal_brake.basis = Basis(Vector3.RIGHT, -_smooth_brake * deg_to_rad(14.0)) * _pedal_brake_rest_basis
		_pedal_brake.position = _pedal_brake_rest_pos + Vector3(0.0, -0.008 * _smooth_brake, -0.024 * _smooth_brake)

	# GearLever (6-speed H-gate / P-R-N-D selector)
	if _gear_lever != null:
		var tgt_pitch_deg: float = 0.0
		var tgt_roll_deg: float = 0.0
		if g_mode == GameConstants.GearboxMode.MANUAL:
			match cur_g:
				-1:
					tgt_pitch_deg = -11.0
					tgt_roll_deg = 11.0
				1:
					tgt_pitch_deg = -11.0
					tgt_roll_deg = 7.0
				2:
					tgt_pitch_deg = 11.0
					tgt_roll_deg = 7.0
				3:
					tgt_pitch_deg = -11.0
					tgt_roll_deg = 0.0
				4:
					tgt_pitch_deg = 11.0
					tgt_roll_deg = 0.0
				5:
					tgt_pitch_deg = -11.0
					tgt_roll_deg = -7.0
				6:
					tgt_pitch_deg = 11.0
					tgt_roll_deg = -7.0
				_:
					tgt_pitch_deg = 0.0
					tgt_roll_deg = 0.0
		else:
			match auto_g:
				GameConstants.AutoGear.PARK:
					tgt_pitch_deg = -12.0
				GameConstants.AutoGear.REVERSE:
					tgt_pitch_deg = -6.0
				GameConstants.AutoGear.DRIVE:
					tgt_pitch_deg = 10.0
				_:
					tgt_pitch_deg = 0.0
		_gear_pitch_cur = lerpf(_gear_pitch_cur, tgt_pitch_deg, clampf(dt * 14.0, 0.0, 1.0))
		_gear_roll_cur = lerpf(_gear_roll_cur, tgt_roll_deg, clampf(dt * 14.0, 0.0, 1.0))
		_gear_lever.basis = Basis(Vector3.RIGHT, deg_to_rad(_gear_pitch_cur)) * Basis(Vector3.BACK, deg_to_rad(_gear_roll_cur)) * _gear_lever_rest_basis

	# ParkingBrakeLever (0 deg released -> +28 deg engaged)
	if _parking_lever != null:
		_parking_prog = move_toward(_parking_prog, 1.0 if park else 0.0, dt * 6.0)
		_parking_lever.basis = Basis(Vector3.RIGHT, _parking_prog * deg_to_rad(28.0)) * _parking_lever_rest_basis

	# Steering Column Stalks
	if _stalk_left != null:
		var turn_ang: float = float(_light_turn_dir) * deg_to_rad(12.0)
		var high_ang: float = -deg_to_rad(9.0) if _light_high_beam_on else 0.0
		_stalk_left.basis = Basis(Vector3.BACK, turn_ang) * Basis(Vector3.RIGHT, high_ang) * _stalk_left_rest_basis
	if _stalk_right != null:
		var ret_ang: float = -(float(ret_lvl) / 3.0) * deg_to_rad(18.0)
		var wip_ang: float = float(_wiper_level) * deg_to_rad(4.0)
		_stalk_right.basis = Basis(Vector3.BACK, ret_ang) * Basis(Vector3.RIGHT, wip_ang) * _stalk_right_rest_basis


func _update_wipers(dt: float) -> void:
	if _wiper_l == null and _wiper_r == null:
		return
	var target_deg: float = 0.0
	if _wiper_level > 0:
		var freq: float = 0.45 if _wiper_level == 1 else (1.05 if _wiper_level == 2 else 1.65)
		_wiper_phase = fposmod(_wiper_phase + dt * freq * TAU, TAU)
		target_deg = (0.5 - 0.5 * cos(_wiper_phase)) * 68.0
	else:
		_wiper_phase = 0.0
		target_deg = 0.0

	_wiper_angle_deg = move_toward(_wiper_angle_deg, target_deg, dt * 240.0)
	var rad: float = deg_to_rad(_wiper_angle_deg)
	if _wiper_l != null:
		_wiper_l.basis = Basis(_wiper_axis, rad) * _wiper_l_rest_basis
	if _wiper_r != null:
		_wiper_r.basis = Basis(_wiper_axis, -rad) * _wiper_r_rest_basis


func _update_buttons(dt: float) -> void:
	for i: int in range(BTN_NAMES.size()):
		var bn: Node3D = _btn_nodes[i]
		if bn == null:
			continue
		if _btn_pulse[i] > 0.0:
			_btn_pulse[i] = maxf(_btn_pulse[i] - dt * 5.0, 0.0)
		var dip: float = _btn_pulse[i] * 0.0045
		var tilt_rad: float = deg_to_rad(8.0) if _btn_active[i] else deg_to_rad(-4.0)
		bn.position = _btn_rest_pos[i] + Vector3(0.0, -dip * 0.5, -dip)
		bn.basis = _btn_rest_basis[i] * Basis(Vector3.RIGHT, tilt_rad)


func _update_lights_dirty() -> void:
	var turn_l_lit: bool = _light_blink_on and (_light_hazard_on or _light_turn_dir < 0)
	var turn_r_lit: bool = _light_blink_on and (_light_hazard_on or _light_turn_dir > 0)
	var mask: int = (
		(1 if _light_headlights_on else 0)
		| ((1 if _light_high_beam_on else 0) << 1)
		| ((1 if _light_brake_on else 0) << 2)
		| ((1 if turn_l_lit else 0) << 3)
		| ((1 if turn_r_lit else 0) << 4)
		| ((1 if _light_reverse_on else 0) << 5)
	)
	if mask == _light_state_mask:
		return
	_light_state_mask = mask

	var head_energy: float = 5.5 if (_light_headlights_on and _light_high_beam_on) else (3.2 if _light_headlights_on else 0.0)
	var tail_energy: float = 4.2 if _light_brake_on else (1.1 if _light_headlights_on else 0.0)
	var high_brake_energy: float = 4.6 if _light_brake_on else 0.0
	var turn_l_energy: float = 4.0 if turn_l_lit else 0.0
	var turn_r_energy: float = 4.0 if turn_r_lit else 0.0
	var rev_energy: float = 3.8 if _light_reverse_on else 0.0

	_set_light_emissive(0, Color(0.95, 0.97, 1.0), head_energy)  # Light_Head_L
	_set_light_emissive(1, Color(0.95, 0.97, 1.0), head_energy)  # Light_Head_R
	_set_light_emissive(2, Color(1.0, 0.10, 0.08), tail_energy)  # Light_Brake_L
	_set_light_emissive(3, Color(1.0, 0.10, 0.08), tail_energy)  # Light_Brake_R
	_set_light_emissive(4, Color(1.0, 0.08, 0.06), high_brake_energy)  # Light_Brake_High
	_set_light_emissive(5, Color(1.0, 0.58, 0.05), turn_l_energy)  # Light_Turn_FL
	_set_light_emissive(6, Color(1.0, 0.58, 0.05), turn_r_energy)  # Light_Turn_FR
	_set_light_emissive(7, Color(1.0, 0.58, 0.05), turn_l_energy)  # Light_Turn_RL
	_set_light_emissive(8, Color(1.0, 0.58, 0.05), turn_r_energy)  # Light_Turn_RR
	_set_light_emissive(9, Color(0.95, 0.97, 1.0), rev_energy)   # Light_Reverse_L
	_set_light_emissive(10, Color(0.95, 0.97, 1.0), rev_energy)  # Light_Reverse_R


func _set_light_emissive(idx: int, col: Color, energy: float) -> void:
	if idx < 0 or idx >= _light_materials.size():
		return
	var mat: StandardMaterial3D = _light_materials[idx]
	if mat == null:
		return
	var is_lit: bool = energy > 0.001
	mat.emission_enabled = is_lit
	mat.emission = col
	mat.emission_energy_multiplier = energy if is_lit else 0.0


func _update_dash_lcd(dt: float) -> void:
	if _lcd_viewport == null or _lcd_canvas == null or _physics == null:
		return
	if not _is_cockpit_1p and _lcd_last_hash != -1:
		return
	_lcd_timer += dt
	if _lcd_timer < LCD_UPDATE_INTERVAL_SEC and _lcd_last_hash != -1:
		return
	_lcd_timer = 0.0

	var t: Dictionary = _physics.get_telemetry_snapshot()
	var spd_i: int = int(round(float(t.get("speed_kmh", 0.0))))
	var gear_s: String = str(t.get("gear_label", "N"))
	var air_i: int = int(round(float(t.get("air_pressure_bar", 9.2)) * 10.0))
	var tmp_i: int = int(round(float(t.get("brake_temp_c", 45.0))))
	var ret_i: int = int(t.get("retarder_level", 0))
	var pax_i: int = int(t.get("passenger_count", 28))
	var fuel_i: int = int(round(float(t.get("fuel_ratio", 0.85)) * 100.0))
	var park_b: bool = bool(t.get("parking_brake", true))
	var door_b: bool = _front_door_target > 0.5
	var lugg_b: bool = false
	for li: int in range(6):
		if _luggage_target[li] > 0.5:
			lugg_b = true
			break
	var kneel_b: bool = bool(t.get("kneeling_enabled", false))
	var low_air_b: bool = bool(t.get("air_low_warning", false))
	var abs_b: bool = bool(t.get("abs_active", false))
	var tcs_b: bool = bool(t.get("tcs_active", false))
	var fade_b: bool = float(t.get("brake_fade_factor", 1.0)) < 0.98

	var flags: int = (
		(1 if park_b else 0)
		| ((1 if door_b else 0) << 1)
		| ((1 if lugg_b else 0) << 2)
		| ((1 if kneel_b else 0) << 3)
		| ((1 if low_air_b else 0) << 4)
		| ((1 if abs_b else 0) << 5)
		| ((1 if tcs_b else 0) << 6)
		| ((1 if fade_b else 0) << 7)
	)
	var state_hash: int = (
		spd_i * 73856093
		^ gear_s.hash()
		^ (air_i * 19349663)
		^ (tmp_i * 83492791)
		^ (ret_i * 2654435761)
		^ (pax_i * 12582917)
		^ (fuel_i * 4256233)
		^ (flags * 97531)
	)
	if state_hash == _lcd_last_hash:
		return
	_lcd_last_hash = state_hash

	_lcd_canvas.speed_kmh = spd_i
	_lcd_canvas.gear_label = gear_s
	_lcd_canvas.air_bar = float(air_i) * 0.1
	_lcd_canvas.air_max_bar = float(t.get("air_max_bar", 10.0))
	_lcd_canvas.brake_temp_c = tmp_i
	_lcd_canvas.retarder_level = ret_i
	_lcd_canvas.passengers = pax_i
	_lcd_canvas.max_passengers = _max_passengers
	_lcd_canvas.fuel_pct = fuel_i
	_lcd_canvas.park_on = park_b
	_lcd_canvas.door_open = door_b
	_lcd_canvas.luggage_open = lugg_b
	_lcd_canvas.kneel_on = kneel_b
	_lcd_canvas.low_air = low_air_b
	_lcd_canvas.abs_active = abs_b
	_lcd_canvas.tcs_active = tcs_b
	_lcd_canvas.fade_warn = fade_b
	_lcd_canvas.queue_redraw()
	_lcd_viewport.render_target_update_mode = SubViewport.UPDATE_ONCE


func _read_node_extra_float(node: Node, key: String, fallback: float) -> float:
	if node == null:
		return fallback
	if node.has_meta(key):
		var v: Variant = node.get_meta(key)
		if typeof(v) == TYPE_FLOAT or typeof(v) == TYPE_INT:
			return float(v)
	if node.has_meta("extras"):
		var ex: Variant = node.get_meta("extras")
		if ex is Dictionary and (ex as Dictionary).has(key):
			var ev: Variant = (ex as Dictionary)[key]
			if typeof(ev) == TYPE_FLOAT or typeof(ev) == TYPE_INT:
				return float(ev)
	return fallback
