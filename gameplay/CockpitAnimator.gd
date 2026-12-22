class_name CockpitAnimator
extends Node

# Animates 12.2m Sleeper Bus exterior wheels, doors, wipers, lights,
# 1P cockpit steering wheel, analog needles, gear lever, 3D buttons, and 10Hz LCD SubViewport.

const BLINK_HZ: float = 1.6
const LCD_UPDATE_INTERVAL_SEC: float = 0.10
const TRANSFORM_DIRTY_EPS: float = 0.00015
const UNSET_APPLIED_SENTINEL: float = -99999.0

const WHEEL_NODE_NAMES: Array = [
	"Wheel_FL", "Wheel_FR", "Wheel_RL", "Wheel_RR"
]

const BUTTON_NAMES: Array = [
	"Btn_Headlights",
	"Btn_HighBeam",
	"Btn_Hazard",
	"Btn_Wiper",
	"Btn_DoorFront",
	"Btn_DoorMid",
	"Btn_ParkingBrake",
	"Btn_Retarder",
]

var _bus_visual: Node3D = null

# --- Discovered Animated Nodes & Rest Transforms ---
var _wheels: Array[Node3D] = [null, null, null, null]
var _wheel_rest_pos: Array[Vector3] = [Vector3.ZERO, Vector3.ZERO, Vector3.ZERO, Vector3.ZERO]
var _wheel_rest_basis: Array[Basis] = [Basis.IDENTITY, Basis.IDENTITY, Basis.IDENTITY, Basis.IDENTITY]

var _steering_wheel: Node3D = null
var _steering_rest_basis: Basis = Basis.IDENTITY
var _steering_axis: Vector3 = Vector3.BACK

var _needle_speed: Node3D = null
var _needle_speed_rest_basis: Basis = Basis.IDENTITY
var _needle_speed_axis: Vector3 = Vector3.BACK

var _needle_rpm: Node3D = null
var _needle_rpm_rest_basis: Basis = Basis.IDENTITY
var _needle_rpm_axis: Vector3 = Vector3.BACK

var _gear_lever: Node3D = null
var _gear_lever_rest_basis: Basis = Basis.IDENTITY

var _stalk_left: Node3D = null
var _stalk_left_rest_basis: Basis = Basis.IDENTITY
var _stalk_right: Node3D = null
var _stalk_right_rest_basis: Basis = Basis.IDENTITY

var _pedal_gas: Node3D = null
var _pedal_gas_rest_basis: Basis = Basis.IDENTITY
var _pedal_gas_sign: float = -1.0
var _pedal_brake: Node3D = null
var _pedal_brake_rest_basis: Basis = Basis.IDENTITY
var _pedal_brake_sign: float = -1.0

var _parking_brake_lever: Node3D = null
var _parking_brake_rest_basis: Basis = Basis.IDENTITY

var _wiper_l: Node3D = null
var _wiper_l_rest_basis: Basis = Basis.IDENTITY
var _wiper_r: Node3D = null
var _wiper_r_rest_basis: Basis = Basis.IDENTITY

var _door_front: Node3D = null
var _door_front_rest_pos: Vector3 = Vector3.ZERO
var _door_front_rest_basis: Basis = Basis.IDENTITY
var _door_front_arm: Node3D = null
var _door_front_arm_rest_basis: Basis = Basis.IDENTITY

var _door_mid: Node3D = null
var _door_mid_rest_pos: Vector3 = Vector3.ZERO
var _door_mid_rest_basis: Basis = Basis.IDENTITY

# --- Cached Emissive Light Materials ---
var _light_mats: Dictionary = {}
var _gauge_dial_mats: Array[StandardMaterial3D] = []
var _button_nodes: Dictionary = {}
var _button_rest_pos: Dictionary = {}
var _button_mats: Dictionary = {}

# --- 10Hz 3D Dashboard LCD SubViewport (1:1.4 Portrait 240x336) ---
var _lcd_surface: MeshInstance3D = null
var _lcd_vp: SubViewport = null
var _lcd_mat: StandardMaterial3D = null
var _lcd_lbl_speed: Label = null
var _lcd_lbl_gear: Label = null
var _lcd_lbl_air: Label = null
var _lcd_lbl_retarder: Label = null
var _lcd_lbl_flags: Label = null
var _lcd_air_bar: ColorRect = null
var _lcd_timer: float = 0.0
var _lcd_force_once: bool = true

# --- Smooth Animation State ---
var _smooth_speed_norm: float = 0.0
var _smooth_rpm_norm: float = 650.0 / 3000.0
var _smooth_lever_pitch: float = 0.0
var _smooth_lever_roll: float = 0.0
var _smooth_stalk_l_roll: float = 0.0
var _smooth_stalk_l_yaw: float = 0.0
var _smooth_stalk_r_roll: float = 0.0
var _smooth_stalk_r_yaw: float = 0.0
var _smooth_pedal_gas: float = 0.0
var _smooth_pedal_brake: float = 0.0
var _smooth_pbrake_deg: float = 0.0
var _wiper_phase: float = 0.0
var _door_front_t: float = 0.0
var _door_mid_t: float = 0.0
var _blink_timer: float = 0.0
var _last_turn_active: bool = false

# --- Dirty-Checked Last Applied Transform Scalars (Wave 7) ---
var _applied_wheel_y: PackedFloat32Array = PackedFloat32Array([UNSET_APPLIED_SENTINEL, UNSET_APPLIED_SENTINEL, UNSET_APPLIED_SENTINEL, UNSET_APPLIED_SENTINEL])
var _applied_wheel_spin: PackedFloat32Array = PackedFloat32Array([UNSET_APPLIED_SENTINEL, UNSET_APPLIED_SENTINEL, UNSET_APPLIED_SENTINEL, UNSET_APPLIED_SENTINEL])
var _applied_wheel_steer: PackedFloat32Array = PackedFloat32Array([UNSET_APPLIED_SENTINEL, UNSET_APPLIED_SENTINEL, UNSET_APPLIED_SENTINEL, UNSET_APPLIED_SENTINEL])
var _applied_steer_rad: float = 0.0
var _applied_spd_rad: float = UNSET_APPLIED_SENTINEL
var _applied_rpm_rad: float = UNSET_APPLIED_SENTINEL
var _applied_lever_p: float = UNSET_APPLIED_SENTINEL
var _applied_lever_r: float = UNSET_APPLIED_SENTINEL
var _applied_stalk_lr: float = 0.0
var _applied_stalk_ly: float = 0.0
var _applied_stalk_rr: float = 0.0
var _applied_stalk_ry: float = 0.0
var _applied_gas_rad: float = 0.0
var _applied_brk_rad: float = 0.0
var _applied_pbrk_deg: float = 0.0
var _applied_wiper_rad: float = 0.0
var _applied_door_f_t: float = 0.0
var _applied_door_m_t: float = 0.0
var _button_last_on: Dictionary = {}


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_PAUSABLE
	_build_lcd_subviewport()


func _exit_tree() -> void:
	_light_mats.clear()
	_gauge_dial_mats.clear()
	_button_nodes.clear()
	_button_rest_pos.clear()
	_button_mats.clear()
	_button_last_on.clear()
	for i: int in range(_wheels.size()):
		_wheels[i] = null
	_steering_wheel = null
	_needle_speed = null
	_needle_rpm = null
	_gear_lever = null
	_stalk_left = null
	_stalk_right = null
	_pedal_gas = null
	_pedal_brake = null
	_parking_brake_lever = null
	_wiper_l = null
	_wiper_r = null
	_door_front = null
	_door_front_arm = null
	_door_mid = null
	_lcd_surface = null
	_lcd_vp = null
	_lcd_mat = null
	_lcd_lbl_speed = null
	_lcd_lbl_gear = null
	_lcd_lbl_air = null
	_lcd_lbl_retarder = null
	_lcd_lbl_flags = null
	_lcd_air_bar = null
	_bus_visual = null


func bind_visual(bus_visual: Node3D) -> void:
	_bus_visual = bus_visual
	_light_mats.clear()
	_gauge_dial_mats.clear()
	_button_nodes.clear()
	_button_rest_pos.clear()
	_button_mats.clear()
	_reset_applied_transform_cache()

	if _bus_visual == null:
		return

	# Wheels
	for i: int in range(WHEEL_NODE_NAMES.size()):
		var w: Node3D = _find_node3d(WHEEL_NODE_NAMES[i])
		_wheels[i] = w
		if w != null:
			_wheel_rest_pos[i] = w.position
			_wheel_rest_basis[i] = w.basis

	# Steering Wheel
	_steering_wheel = _find_node3d("SteeringWheel")
	if _steering_wheel != null:
		_steering_rest_basis = _steering_wheel.basis
		_steering_axis = _detect_spin_axis(_steering_wheel, Vector3.UP)

	# Analog Gauges
	_needle_speed = _find_node3d("Needle_Speed")
	if _needle_speed != null:
		_needle_speed_rest_basis = _needle_speed.basis
		_needle_speed_axis = _detect_spin_axis(_needle_speed, Vector3.BACK)

	_needle_rpm = _find_node3d("Needle_RPM")
	if _needle_rpm != null:
		_needle_rpm_rest_basis = _needle_rpm.basis
		_needle_rpm_axis = _detect_spin_axis(_needle_rpm, Vector3.BACK)

	# Gear Lever
	_gear_lever = _find_node3d("GearLever")
	if _gear_lever != null:
		_gear_lever_rest_basis = _gear_lever.basis

	# Steering Column Stalks (v0.1.5)
	_stalk_left = _find_node3d("Stalk_Left")
	if _stalk_left != null:
		_stalk_left_rest_basis = _stalk_left.basis
	_stalk_right = _find_node3d("Stalk_Right")
	if _stalk_right != null:
		_stalk_right_rest_basis = _stalk_right.basis

	# Floor Pedals (v0.1.5)
	_pedal_gas = _find_node3d("Pedal_Gas")
	if _pedal_gas != null:
		_pedal_gas_rest_basis = _pedal_gas.basis
		_pedal_gas_sign = _detect_pedal_press_sign(_pedal_gas)
	_pedal_brake = _find_node3d("Pedal_Brake")
	if _pedal_brake != null:
		_pedal_brake_rest_basis = _pedal_brake.basis
		_pedal_brake_sign = _detect_pedal_press_sign(_pedal_brake)

	# Pneumatic Parking Brake Valve Lever (v0.1.8)
	_parking_brake_lever = _find_node3d("ParkingBrakeLever")
	if _parking_brake_lever != null:
		_parking_brake_rest_basis = _parking_brake_lever.basis

	# Windshield Wipers
	_wiper_l = _find_node3d("Wiper_L")
	if _wiper_l != null:
		_wiper_l_rest_basis = _wiper_l.basis
	_wiper_r = _find_node3d("Wiper_R")
	if _wiper_r != null:
		_wiper_r_rest_basis = _wiper_r.basis

	# Hydraulic Out-Swing Doors & Pantograph Front Door Arm (v0.1.8)
	_door_front = _find_node3d("Door_Front")
	if _door_front != null:
		_door_front_rest_pos = _door_front.position
		_door_front_rest_basis = _door_front.basis
	_door_front_arm = _find_node3d("Door_Front_Arm")
	if _door_front_arm != null:
		_door_front_arm_rest_basis = _door_front_arm.basis
	_door_mid = _find_node3d("Door_Mid")
	if _door_mid != null:
		_door_mid_rest_pos = _door_mid.position
		_door_mid_rest_basis = _door_mid.basis

	# Emissive Lighting Surfaces (Dash_Backlight / mat_dash_gauges handled separately via textured emission)
	var light_defs: Dictionary = {
		"Light_Head_L": Color(1.0, 0.96, 0.86),
		"Light_Head_R": Color(1.0, 0.96, 0.86),
		"Light_Brake_L": Color(1.0, 0.08, 0.05),
		"Light_Brake_R": Color(1.0, 0.08, 0.05),
		"Light_Turn_FL": Color(1.0, 0.56, 0.04),
		"Light_Turn_FR": Color(1.0, 0.56, 0.04),
		"Light_Turn_RL": Color(1.0, 0.56, 0.04),
		"Light_Turn_RR": Color(1.0, 0.56, 0.04),
		"Light_Reverse_L": Color(0.95, 0.98, 1.0),
		"Light_Reverse_R": Color(0.95, 0.98, 1.0),
	}
	for lname: String in light_defs.keys():
		var mesh_node: MeshInstance3D = _find_mesh(lname)
		if mesh_node != null:
			var mat: StandardMaterial3D = _prepare_emissive_material(mesh_node, light_defs[lname] as Color)
			if mat != null:
				_light_mats[lname] = mat

	# Crisp self-illuminated Speed & RPM dial faces (mat_dash_gauges / textured Dash_Backlight)
	_bind_gauge_dial_materials(_bus_visual)
	var dash_bl: MeshInstance3D = _find_mesh("Dash_Backlight")
	if dash_bl != null and _gauge_dial_mats.is_empty():
		var bl_src: Material = dash_bl.get_active_material(0)
		if bl_src is StandardMaterial3D and (bl_src as StandardMaterial3D).albedo_texture != null:
			var gmat: StandardMaterial3D = _prepare_textured_gauge_material(bl_src as StandardMaterial3D)
			dash_bl.material_override = gmat
			_gauge_dial_mats.append(gmat)
		else:
			var accent_mat: StandardMaterial3D = _prepare_emissive_material(dash_bl, Color(0.22, 0.72, 1.0))
			if accent_mat != null:
				_light_mats["Dash_Backlight"] = accent_mat

	# 3D Dashboard Rocker Switches (preserve sculpted backlit icon texture cockpit_switches.png!)
	var btn_colors: Dictionary = {
		"Btn_Headlights": Color(0.22, 0.88, 0.42),
		"Btn_HighBeam": Color(0.22, 0.55, 1.0),
		"Btn_Hazard": Color(1.0, 0.22, 0.12),
		"Btn_Wiper": Color(0.25, 0.82, 0.96),
		"Btn_DoorFront": Color(1.0, 0.74, 0.16),
		"Btn_DoorMid": Color(1.0, 0.74, 0.16),
		"Btn_ParkingBrake": Color(1.0, 0.16, 0.14),
		"Btn_Retarder": Color(1.0, 0.52, 0.12),
	}
	for bname: String in BUTTON_NAMES:
		var bnode: Node3D = _find_node3d(bname)
		if bnode != null:
			_button_nodes[bname] = bnode
			_button_rest_pos[bname] = bnode.position
			var bmesh: MeshInstance3D = bnode as MeshInstance3D
			if bmesh == null:
				bmesh = _find_first_mesh_in(bnode)
			if bmesh != null:
				var bcolor: Color = btn_colors.get(bname, Color(0.3, 0.9, 0.4)) as Color
				var entries: Array = _prepare_button_materials(bmesh, bcolor)
				if not entries.is_empty():
					_button_mats[bname] = entries

	# Live 3D Dashboard LCD Surface
	_lcd_surface = _find_mesh("Dash_LCD_Surface")
	if _lcd_surface != null and _lcd_vp != null:
		_lcd_mat = StandardMaterial3D.new()
		_lcd_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		_lcd_mat.albedo_texture = _lcd_vp.get_texture()
		_lcd_mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR
		_lcd_mat.roughness = 0.25
		_lcd_surface.material_override = _lcd_mat
		_lcd_force_once = true


func _reset_applied_transform_cache() -> void:
	for i: int in range(4):
		_applied_wheel_y[i] = UNSET_APPLIED_SENTINEL
		_applied_wheel_spin[i] = UNSET_APPLIED_SENTINEL
		_applied_wheel_steer[i] = UNSET_APPLIED_SENTINEL
	_smooth_stalk_l_roll = 0.0
	_smooth_stalk_l_yaw = 0.0
	_smooth_stalk_r_roll = 0.0
	_smooth_stalk_r_yaw = 0.0
	_smooth_pedal_gas = 0.0
	_smooth_pedal_brake = 0.0
	_smooth_pbrake_deg = 0.0
	_wiper_phase = 0.0
	_door_front_t = 0.0
	_door_mid_t = 0.0
	_applied_steer_rad = 0.0
	_applied_spd_rad = UNSET_APPLIED_SENTINEL
	_applied_rpm_rad = UNSET_APPLIED_SENTINEL
	_applied_lever_p = UNSET_APPLIED_SENTINEL
	_applied_lever_r = UNSET_APPLIED_SENTINEL
	_applied_stalk_lr = 0.0
	_applied_stalk_ly = 0.0
	_applied_stalk_rr = 0.0
	_applied_stalk_ry = 0.0
	_applied_gas_rad = 0.0
	_applied_brk_rad = 0.0
	_applied_pbrk_deg = 0.0
	_applied_wiper_rad = 0.0
	_applied_door_f_t = 0.0
	_applied_door_m_t = 0.0
	_button_last_on.clear()
	for bname: String in BUTTON_NAMES:
		_button_last_on[bname] = false


func update_animations(delta: float, state: Dictionary) -> void:
	if delta <= 0.0:
		return
	var dt: float = minf(delta, 0.05)
	var is_cockpit_1p: bool = (int(state.get("camera_mode", GameConstants.CameraMode.COCKPIT_1P)) == GameConstants.CameraMode.COCKPIT_1P)

	_animate_wheels(state)
	_animate_steering_wheel(state)
	if is_cockpit_1p:
		_animate_gauges(dt, state)
		_animate_gear_lever(dt, state)
		_animate_stalks(dt, state)
		_animate_pedals(dt, state)
	_animate_parking_brake_lever(dt, state)
	_animate_wipers(dt, int(state.get("wiper_level", 0)))
	_animate_doors(dt, bool(state.get("door_front_open", false)), bool(state.get("door_mid_open", false)))
	_animate_lights_and_buttons(dt, state, is_cockpit_1p)
	_update_lcd(dt, state)


func _animate_wheels(state: Dictionary) -> void:
	var offsets_v: Variant = state.get("wheel_visual_offsets", null)
	var spins_v: Variant = state.get("wheel_spin_angles", null)
	var steers_v: Variant = state.get("wheel_steer_rad", null)
	if not (offsets_v is PackedFloat32Array) or not (spins_v is PackedFloat32Array) or not (steers_v is PackedFloat32Array):
		return

	var offsets: PackedFloat32Array = offsets_v as PackedFloat32Array
	var spins: PackedFloat32Array = spins_v as PackedFloat32Array
	var steers: PackedFloat32Array = steers_v as PackedFloat32Array

	for i: int in range(4):
		var w: Node3D = _wheels[i]
		if w == null:
			continue
		var y_off: float = clampf(offsets[i], -0.22, 0.20) if i < offsets.size() else 0.0
		var spin_rad: float = spins[i] if i < spins.size() else 0.0
		var steer_rad: float = steers[i] if i < steers.size() else 0.0

		if absf(y_off - _applied_wheel_y[i]) > TRANSFORM_DIRTY_EPS:
			_applied_wheel_y[i] = y_off
			w.position = _wheel_rest_pos[i] + Vector3(0.0, y_off, 0.0)
		if absf(spin_rad - _applied_wheel_spin[i]) > TRANSFORM_DIRTY_EPS or absf(steer_rad - _applied_wheel_steer[i]) > TRANSFORM_DIRTY_EPS:
			_applied_wheel_spin[i] = spin_rad
			_applied_wheel_steer[i] = steer_rad
			w.basis = _wheel_rest_basis[i] * Basis(Vector3.UP, steer_rad) * Basis(Vector3.RIGHT, spin_rad)


func _animate_steering_wheel(state: Dictionary) -> void:
	if _steering_wheel == null:
		return
	# 900 deg lock-to-lock (+-450 deg); negative steer_input = LEFT = counter-clockwise
	var steer_val: float = clampf(float(state.get("smoothed_steer_input", 0.0)), -1.0, 1.0)
	var wheel_angle_rad: float = -steer_val * deg_to_rad(450.0)
	if absf(wheel_angle_rad - _applied_steer_rad) > TRANSFORM_DIRTY_EPS:
		_applied_steer_rad = wheel_angle_rad
		_steering_wheel.basis = _steering_rest_basis * Basis(_steering_axis, wheel_angle_rad)


func _animate_gauges(dt: float, state: Dictionary) -> void:
	# Speed dial: 0..140 km/h, RPM dial: 0..3000 RPM
	# Both span a 270 deg CW arc: +135 deg (bottom-left 0) -> 0 deg (12 o'clock) -> -135 deg (bottom-right max)
	var speed_kmh: float = clampf(float(state.get("speed_kmh", 0.0)), 0.0, 140.0)
	var rpm: float = clampf(float(state.get("rpm", 650.0)), 0.0, 3000.0)

	var alpha: float = 1.0 - exp(-12.0 * dt)
	var target_spd_norm: float = speed_kmh / 140.0
	var target_rpm_norm: float = rpm / 3000.0
	_smooth_speed_norm = lerpf(_smooth_speed_norm, target_spd_norm, alpha)
	_smooth_rpm_norm = lerpf(_smooth_rpm_norm, target_rpm_norm, alpha)
	if absf(target_spd_norm - _smooth_speed_norm) <= 0.00002:
		_smooth_speed_norm = target_spd_norm
	if absf(target_rpm_norm - _smooth_rpm_norm) <= 0.00002:
		_smooth_rpm_norm = target_rpm_norm

	if _needle_speed != null:
		var spd_angle: float = deg_to_rad(135.0 - _smooth_speed_norm * 270.0)
		if absf(spd_angle - _applied_spd_rad) > TRANSFORM_DIRTY_EPS:
			_applied_spd_rad = spd_angle
			_needle_speed.basis = _needle_speed_rest_basis * Basis(_needle_speed_axis, spd_angle)
	if _needle_rpm != null:
		var rpm_angle: float = deg_to_rad(135.0 - _smooth_rpm_norm * 270.0)
		if absf(rpm_angle - _applied_rpm_rad) > TRANSFORM_DIRTY_EPS:
			_applied_rpm_rad = rpm_angle
			_needle_rpm.basis = _needle_rpm_rest_basis * Basis(_needle_rpm_axis, rpm_angle)


func _animate_gear_lever(dt: float, state: Dictionary) -> void:
	if _gear_lever == null:
		return
	var gmode: int = int(state.get("gearbox_mode", GameConstants.GearboxMode.AUTO))
	var agear: int = int(state.get("auto_gear", GameConstants.AutoGear.DRIVE))
	var cgear: int = int(state.get("current_gear", 1))

	var target_pitch_deg: float = 0.0
	var target_roll_deg: float = 0.0

	if gmode == GameConstants.GearboxMode.AUTO:
		match agear:
			GameConstants.AutoGear.PARK:
				target_pitch_deg = -18.0
				target_roll_deg = -6.0
			GameConstants.AutoGear.REVERSE:
				target_pitch_deg = -10.0
				target_roll_deg = -4.0
			GameConstants.AutoGear.NEUTRAL:
				target_pitch_deg = 0.0
				target_roll_deg = 0.0
			_:
				target_pitch_deg = 12.0
				target_roll_deg = 4.0
	else:
		if cgear == -1:
			target_pitch_deg = -12.0
			target_roll_deg = -10.0
		elif cgear == 0:
			target_pitch_deg = 0.0
			target_roll_deg = 0.0
		else:
			target_pitch_deg = 11.0 if (cgear % 2 == 1) else -11.0
			target_roll_deg = lerpf(-6.0, 9.0, float(clampi(cgear - 1, 0, 5)) / 5.0)

	var alpha: float = 1.0 - exp(-14.0 * dt)
	var target_p_rad: float = deg_to_rad(target_pitch_deg)
	var target_r_rad: float = deg_to_rad(target_roll_deg)
	_smooth_lever_pitch = lerpf(_smooth_lever_pitch, target_p_rad, alpha)
	_smooth_lever_roll = lerpf(_smooth_lever_roll, target_r_rad, alpha)
	if absf(target_p_rad - _smooth_lever_pitch) <= TRANSFORM_DIRTY_EPS:
		_smooth_lever_pitch = target_p_rad
	if absf(target_r_rad - _smooth_lever_roll) <= TRANSFORM_DIRTY_EPS:
		_smooth_lever_roll = target_r_rad

	if absf(_smooth_lever_pitch - _applied_lever_p) > TRANSFORM_DIRTY_EPS or absf(_smooth_lever_roll - _applied_lever_r) > TRANSFORM_DIRTY_EPS:
		_applied_lever_p = _smooth_lever_pitch
		_applied_lever_r = _smooth_lever_roll
		_gear_lever.basis = _gear_lever_rest_basis * Basis(Vector3.RIGHT, _smooth_lever_pitch) * Basis(Vector3.BACK, _smooth_lever_roll)


func _animate_stalks(dt: float, state: Dictionary) -> void:
	var alpha: float = 1.0 - exp(-16.0 * dt)

	# Left Stalk: turn_dir < 0 tilts down (+14 deg), turn_dir > 0 tilts up (-14 deg), high_beam pushes forward (+10 deg)
	if _stalk_left != null:
		var turn_dir: int = int(state.get("turn_signal_dir", 0))
		var high_beam: bool = bool(state.get("high_beam_on", false))
		var target_roll: float = deg_to_rad(14.0) if turn_dir < 0 else (deg_to_rad(-14.0) if turn_dir > 0 else 0.0)
		var target_yaw: float = deg_to_rad(10.0) if high_beam else 0.0
		_smooth_stalk_l_roll = lerpf(_smooth_stalk_l_roll, target_roll, alpha)
		_smooth_stalk_l_yaw = lerpf(_smooth_stalk_l_yaw, target_yaw, alpha)
		if absf(target_roll - _smooth_stalk_l_roll) <= TRANSFORM_DIRTY_EPS:
			_smooth_stalk_l_roll = target_roll
		if absf(target_yaw - _smooth_stalk_l_yaw) <= TRANSFORM_DIRTY_EPS:
			_smooth_stalk_l_yaw = target_yaw
		if absf(_smooth_stalk_l_roll - _applied_stalk_lr) > TRANSFORM_DIRTY_EPS or absf(_smooth_stalk_l_yaw - _applied_stalk_ly) > TRANSFORM_DIRTY_EPS:
			_applied_stalk_lr = _smooth_stalk_l_roll
			_applied_stalk_ly = _smooth_stalk_l_yaw
			_stalk_left.basis = _stalk_left_rest_basis * Basis(Vector3.UP, -_smooth_stalk_l_yaw) * Basis(Vector3.BACK, _smooth_stalk_l_roll)

	# Right Stalk: steps cleanly for wiper_level (0/1/2) and retarder_level (0..3)
	if _stalk_right != null:
		var wiper_lvl: int = clampi(int(state.get("wiper_level", 0)), 0, 2)
		var ret_lvl: int = clampi(int(state.get("retarder_level", 0)), 0, GameConstants.RETARDER_MAX_LEVEL)
		var target_r_roll: float = deg_to_rad(float(wiper_lvl) * 10.0)
		var target_r_yaw: float = deg_to_rad(float(ret_lvl) * 7.5)
		_smooth_stalk_r_roll = lerpf(_smooth_stalk_r_roll, target_r_roll, alpha)
		_smooth_stalk_r_yaw = lerpf(_smooth_stalk_r_yaw, target_r_yaw, alpha)
		if absf(target_r_roll - _smooth_stalk_r_roll) <= TRANSFORM_DIRTY_EPS:
			_smooth_stalk_r_roll = target_r_roll
		if absf(target_r_yaw - _smooth_stalk_r_yaw) <= TRANSFORM_DIRTY_EPS:
			_smooth_stalk_r_yaw = target_r_yaw
		if absf(_smooth_stalk_r_roll - _applied_stalk_rr) > TRANSFORM_DIRTY_EPS or absf(_smooth_stalk_r_yaw - _applied_stalk_ry) > TRANSFORM_DIRTY_EPS:
			_applied_stalk_rr = _smooth_stalk_r_roll
			_applied_stalk_ry = _smooth_stalk_r_yaw
			_stalk_right.basis = _stalk_right_rest_basis * Basis(Vector3.UP, _smooth_stalk_r_yaw) * Basis(Vector3.BACK, _smooth_stalk_r_roll)


func _animate_pedals(dt: float, state: Dictionary) -> void:
	var alpha: float = 1.0 - exp(-18.0 * dt)
	var gas_in: float = clampf(float(state.get("throttle_input", 0.0)), 0.0, 1.0)
	var brake_in: float = clampf(float(state.get("brake_input", 0.0)), 0.0, 1.0)

	_smooth_pedal_gas = lerpf(_smooth_pedal_gas, gas_in, alpha)
	_smooth_pedal_brake = lerpf(_smooth_pedal_brake, brake_in, alpha)
	if absf(gas_in - _smooth_pedal_gas) <= TRANSFORM_DIRTY_EPS:
		_smooth_pedal_gas = gas_in
	if absf(brake_in - _smooth_pedal_brake) <= TRANSFORM_DIRTY_EPS:
		_smooth_pedal_brake = brake_in

	if _pedal_gas != null:
		var gas_angle: float = _pedal_gas_sign * deg_to_rad(_smooth_pedal_gas * 22.0)
		if absf(gas_angle - _applied_gas_rad) > TRANSFORM_DIRTY_EPS:
			_applied_gas_rad = gas_angle
			_pedal_gas.basis = _pedal_gas_rest_basis * Basis(Vector3.RIGHT, gas_angle)
	if _pedal_brake != null:
		var brake_angle: float = _pedal_brake_sign * deg_to_rad(_smooth_pedal_brake * 20.0)
		if absf(brake_angle - _applied_brk_rad) > TRANSFORM_DIRTY_EPS:
			_applied_brk_rad = brake_angle
			_pedal_brake.basis = _pedal_brake_rest_basis * Basis(Vector3.RIGHT, brake_angle)


func _animate_parking_brake_lever(dt: float, state: Dictionary) -> void:
	var target_deg: float = 28.0 if bool(state.get("parking_brake", false)) else 0.0
	var alpha: float = 1.0 - exp(-14.0 * dt)
	_smooth_pbrake_deg = lerpf(_smooth_pbrake_deg, target_deg, alpha)
	if absf(target_deg - _smooth_pbrake_deg) <= TRANSFORM_DIRTY_EPS:
		_smooth_pbrake_deg = target_deg
	if _parking_brake_lever != null and absf(_smooth_pbrake_deg - _applied_pbrk_deg) > TRANSFORM_DIRTY_EPS:
		_applied_pbrk_deg = _smooth_pbrake_deg
		_parking_brake_lever.basis = _parking_brake_rest_basis * Basis(Vector3.RIGHT, deg_to_rad(_smooth_pbrake_deg))


func _animate_wipers(dt: float, wiper_level: int) -> void:
	if wiper_level <= 0:
		if _wiper_phase > 0.001:
			var dist_to_zero: float = minf(_wiper_phase, TAU - _wiper_phase)
			if dist_to_zero < 0.04:
				_wiper_phase = 0.0
			else:
				_wiper_phase = fposmod(_wiper_phase + TAU * 0.85 * dt, TAU)
				if _wiper_phase < 0.18:
					_wiper_phase = 0.0
	else:
		var freq: float = 0.85 if wiper_level == 1 else 1.65
		_wiper_phase = fposmod(_wiper_phase + TAU * freq * dt, TAU)

	var sweep_norm: float = 0.5 * (1.0 - cos(_wiper_phase))
	var sweep_angle: float = sweep_norm * deg_to_rad(78.0)

	# Opposed butterfly wipers: Wiper_L extends -X so negative Z rotation sweeps UP across windshield
	if absf(sweep_angle - _applied_wiper_rad) > TRANSFORM_DIRTY_EPS:
		_applied_wiper_rad = sweep_angle
		if _wiper_l != null:
			_wiper_l.basis = _wiper_l_rest_basis * Basis(Vector3.BACK, -sweep_angle)
		if _wiper_r != null:
			_wiper_r.basis = _wiper_r_rest_basis * Basis(Vector3.BACK, sweep_angle)


func _animate_doors(dt: float, front_open: bool, mid_open: bool) -> void:
	var door_speed: float = 0.92
	_door_front_t = move_toward(_door_front_t, 1.0 if front_open else 0.0, door_speed * dt)
	_door_mid_t = move_toward(_door_mid_t, 1.0 if mid_open else 0.0, door_speed * dt)

	if absf(_door_front_t - _applied_door_f_t) > TRANSFORM_DIRTY_EPS:
		_applied_door_f_t = _door_front_t
		_apply_plug_door_transform(_door_front, _door_front_rest_pos, _door_front_rest_basis, _door_front_t)
		if _door_front_arm != null:
			var s_arm: float = _door_front_t * _door_front_t * (3.0 - 2.0 * _door_front_t)
			_door_front_arm.basis = _door_front_arm_rest_basis * Basis(Vector3.UP, deg_to_rad(46.0 * s_arm))

	if absf(_door_mid_t - _applied_door_m_t) > TRANSFORM_DIRTY_EPS:
		_applied_door_m_t = _door_mid_t
		_apply_plug_door_transform(_door_mid, _door_mid_rest_pos, _door_mid_rest_basis, _door_mid_t)


func _apply_plug_door_transform(door_node: Node3D, rest_pos: Vector3, rest_basis: Basis, t: float) -> void:
	if door_node == null:
		return
	var s: float = t * t * (3.0 - 2.0 * t)
	# Pneumatic out-swing plug door: pops outward (+X) then slides rearward (+Z)
	var out_phase: float = clampf(s / 0.35, 0.0, 1.0)
	var slide_phase: float = clampf((s - 0.25) / 0.75, 0.0, 1.0)
	var out_smooth: float = out_phase * out_phase * (3.0 - 2.0 * out_phase)
	var slide_smooth: float = slide_phase * slide_phase * (3.0 - 2.0 * slide_phase)

	door_node.position = rest_pos + Vector3(0.16 * out_smooth, 0.0, 0.78 * slide_smooth)
	var swing_yaw: float = deg_to_rad(-6.0) * out_smooth * (1.0 - slide_smooth * 0.5)
	door_node.basis = rest_basis * Basis(Vector3.UP, swing_yaw)


func _is_cockpit_button_active(
	bname: String,
	headlights_on: bool,
	high_beam_on: bool,
	hazard_blinking: bool,
	wiper_active: bool,
	door_front_open: bool,
	door_mid_open: bool,
	parking_brake_on: bool,
	retarder_active: bool
) -> bool:
	match bname:
		"Btn_Headlights":
			return headlights_on
		"Btn_HighBeam":
			return high_beam_on
		"Btn_Hazard":
			return hazard_blinking
		"Btn_Wiper":
			return wiper_active
		"Btn_DoorFront":
			return door_front_open
		"Btn_DoorMid":
			return door_mid_open
		"Btn_ParkingBrake":
			return parking_brake_on
		"Btn_Retarder":
			return retarder_active
		_:
			return false


func _animate_lights_and_buttons(dt: float, state: Dictionary, is_cockpit_1p: bool = true) -> void:
	var headlights_on: bool = bool(state.get("headlights_on", false))
	var high_beam_on: bool = bool(state.get("high_beam_on", false))
	var turn_dir: int = int(state.get("turn_signal_dir", 0))
	var hazard_on: bool = bool(state.get("hazard_on", false))
	var brake_val: float = float(state.get("brake_input", 0.0))
	var cgear: int = int(state.get("current_gear", 1))
	var agear: int = int(state.get("auto_gear", GameConstants.AutoGear.DRIVE))
	var is_reversing: bool = (cgear == -1) or (int(state.get("gearbox_mode", 0)) == GameConstants.GearboxMode.AUTO and agear == GameConstants.AutoGear.REVERSE)

	var any_blinker: bool = hazard_on or (turn_dir != 0)
	if any_blinker:
		if not _last_turn_active:
			_blink_timer = 0.0
		_blink_timer += dt
	else:
		_blink_timer = 0.0
	_last_turn_active = any_blinker

	var blink_period: float = 1.0 / BLINK_HZ
	var blink_on: bool = any_blinker and (fmod(_blink_timer, blink_period) < (blink_period * 0.5))

	var head_energy: float = 0.0
	if headlights_on:
		head_energy = 3.4 if high_beam_on else 1.85
	_set_light_energy("Light_Head_L", head_energy)
	_set_light_energy("Light_Head_R", head_energy)

	var brake_energy: float = 2.8 if brake_val > 0.08 else (0.45 if headlights_on else 0.0)
	_set_light_energy("Light_Brake_L", brake_energy)
	_set_light_energy("Light_Brake_R", brake_energy)

	var left_turn_on: bool = blink_on and (hazard_on or turn_dir < 0)
	var right_turn_on: bool = blink_on and (hazard_on or turn_dir > 0)
	_set_light_energy("Light_Turn_FL", 2.6 if left_turn_on else 0.0)
	_set_light_energy("Light_Turn_RL", 2.6 if left_turn_on else 0.0)
	_set_light_energy("Light_Turn_FR", 2.6 if right_turn_on else 0.0)
	_set_light_energy("Light_Turn_RR", 2.6 if right_turn_on else 0.0)

	var rev_energy: float = 2.2 if is_reversing else 0.0
	_set_light_energy("Light_Reverse_L", rev_energy)
	_set_light_energy("Light_Reverse_R", rev_energy)

	var gauge_energy: float = 0.85 if headlights_on else 0.15
	for gmat: StandardMaterial3D in _gauge_dial_mats:
		if absf(gmat.emission_energy_multiplier - gauge_energy) > 0.01:
			gmat.emission_energy_multiplier = gauge_energy
	_set_light_energy("Dash_Backlight", 0.55 if headlights_on else 0.15)

	# 3D Dashboard Switch Visual State (zero per-frame Dictionary allocations + dirty-checked push position)
	var hazard_blinking: bool = hazard_on and blink_on
	var wiper_active: bool = int(state.get("wiper_level", 0)) > 0
	var door_f_open: bool = bool(state.get("door_front_open", false))
	var door_m_open: bool = bool(state.get("door_mid_open", false))
	var pbrake_on: bool = bool(state.get("parking_brake", false))
	var retarder_active: bool = int(state.get("retarder_level", 0)) > 0
	var night_backlight_color := Color(0.84, 0.90, 1.0)

	for bname: String in BUTTON_NAMES:
		var is_on: bool = _is_cockpit_button_active(
			bname,
			headlights_on,
			high_beam_on,
			hazard_blinking,
			wiper_active,
			door_f_open,
			door_m_open,
			pbrake_on,
			retarder_active
		)
		if is_cockpit_1p and _button_nodes.has(bname):
			if (not _button_last_on.has(bname)) or bool(_button_last_on[bname]) != is_on:
				_button_last_on[bname] = is_on
				var bnode: Node3D = _button_nodes[bname] as Node3D
				var rpos: Vector3 = _button_rest_pos[bname] as Vector3
				bnode.position = rpos + (Vector3(0.0, -0.005, 0.004) if is_on else Vector3.ZERO)
		if _button_mats.has(bname):
			var entries: Array = _button_mats[bname] as Array
			for entry_v: Variant in entries:
				var entry: Dictionary = entry_v as Dictionary
				var bmat: StandardMaterial3D = entry["mat"] as StandardMaterial3D
				var active_col: Color = entry["active_color"] as Color
				var has_tex: bool = bool(entry["has_tex"])
				var target_e: float = 0.0
				var target_col: Color = active_col
				if has_tex:
					# Textured cockpit_switches.png cap: crisp DIN legend readability without neon washout
					if is_on:
						target_e = 1.05
						target_col = active_col
					elif headlights_on:
						target_e = 0.38
						target_col = night_backlight_color
					else:
						target_e = 0.0
						target_col = night_backlight_color
				else:
					target_e = 1.05 if is_on else (0.12 if headlights_on else 0.0)
					target_col = active_col
				if bmat.emission != target_col:
					bmat.emission = target_col
				if absf(bmat.emission_energy_multiplier - target_e) > 0.01:
					bmat.emission_energy_multiplier = target_e


func _set_light_energy(lname: String, energy: float) -> void:
	if not _light_mats.has(lname):
		return
	var mat: StandardMaterial3D = _light_mats[lname] as StandardMaterial3D
	if absf(mat.emission_energy_multiplier - energy) > 0.01:
		mat.emission_energy_multiplier = energy


func _build_lcd_subviewport() -> void:
	_lcd_vp = SubViewport.new()
	_lcd_vp.name = "DashLCDViewport"
	# Exact 1:1.4 Retina-grade portrait aspect (1.5x scale) matching 0.10m x 0.14m Dash_LCD_Surface quad
	_lcd_vp.size = Vector2i(240, 336)
	_lcd_vp.disable_3d = true
	_lcd_vp.positional_shadow_atlas_size = 0
	_lcd_vp.transparent_bg = false
	_lcd_vp.render_target_clear_mode = SubViewport.CLEAR_MODE_ALWAYS
	_lcd_vp.render_target_update_mode = SubViewport.UPDATE_DISABLED
	add_child(_lcd_vp)

	var bg := ColorRect.new()
	bg.color = Color(0.03, 0.06, 0.10, 1.0)
	bg.set_anchors_preset(Control.PRESET_FULL_RECT)
	_lcd_vp.add_child(bg)

	var top_accent := ColorRect.new()
	top_accent.color = Color(0.18, 0.62, 0.92, 1.0)
	top_accent.position = Vector2(0, 0)
	top_accent.size = Vector2(240, 6)
	bg.add_child(top_accent)

	# Top: Large digital speed digits + km/h unit below
	_lcd_lbl_speed = Label.new()
	_lcd_lbl_speed.position = Vector2(0, 12)
	_lcd_lbl_speed.size = Vector2(240, 78)
	_lcd_lbl_speed.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_lcd_lbl_speed.add_theme_font_size_override("font_size", 69)
	_lcd_lbl_speed.add_theme_color_override("font_color", Color(0.96, 0.99, 1.0))
	_lcd_lbl_speed.text = "000"
	bg.add_child(_lcd_lbl_speed)

	var unit_lbl := Label.new()
	unit_lbl.position = Vector2(0, 84)
	unit_lbl.size = Vector2(240, 27)
	unit_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	unit_lbl.add_theme_font_size_override("font_size", 20)
	unit_lbl.add_theme_color_override("font_color", Color(0.58, 0.76, 0.90))
	unit_lbl.text = "km/h"
	bg.add_child(unit_lbl)

	# Middle: Gear pill badge
	var gear_pill := ColorRect.new()
	gear_pill.color = Color(0.08, 0.16, 0.24, 1.0)
	gear_pill.position = Vector2(54, 117)
	gear_pill.size = Vector2(132, 57)
	bg.add_child(gear_pill)

	_lcd_lbl_gear = Label.new()
	_lcd_lbl_gear.position = Vector2(0, 0)
	_lcd_lbl_gear.size = Vector2(132, 57)
	_lcd_lbl_gear.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_lcd_lbl_gear.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_lcd_lbl_gear.add_theme_font_size_override("font_size", 42)
	_lcd_lbl_gear.add_theme_color_override("font_color", Color(0.30, 0.96, 0.56))
	_lcd_lbl_gear.text = "D1"
	gear_pill.add_child(_lcd_lbl_gear)

	# Air pressure readout + horizontal bar
	_lcd_lbl_air = Label.new()
	_lcd_lbl_air.position = Vector2(15, 186)
	_lcd_lbl_air.size = Vector2(210, 30)
	_lcd_lbl_air.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_lcd_lbl_air.add_theme_font_size_override("font_size", 21)
	_lcd_lbl_air.add_theme_color_override("font_color", Color(0.42, 0.90, 1.0))
	_lcd_lbl_air.text = "8.5 bar"
	bg.add_child(_lcd_lbl_air)

	var bar_track := ColorRect.new()
	bar_track.color = Color(0.12, 0.17, 0.23, 1.0)
	bar_track.position = Vector2(21, 219)
	bar_track.size = Vector2(198, 24)
	bg.add_child(bar_track)

	_lcd_air_bar = ColorRect.new()
	_lcd_air_bar.color = Color(0.24, 0.86, 0.52, 1.0)
	_lcd_air_bar.position = Vector2(3, 3)
	_lcd_air_bar.size = Vector2(162, 18)
	bar_track.add_child(_lcd_air_bar)

	var divider := ColorRect.new()
	divider.color = Color(0.16, 0.24, 0.34, 1.0)
	divider.position = Vector2(21, 255)
	divider.size = Vector2(198, 2)
	bg.add_child(divider)

	# Bottom: Retarder level + compact status flags
	_lcd_lbl_retarder = Label.new()
	_lcd_lbl_retarder.position = Vector2(15, 261)
	_lcd_lbl_retarder.size = Vector2(210, 33)
	_lcd_lbl_retarder.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_lcd_lbl_retarder.add_theme_font_size_override("font_size", 24)
	_lcd_lbl_retarder.add_theme_color_override("font_color", Color(0.50, 0.60, 0.70))
	_lcd_lbl_retarder.text = "RET 0"
	bg.add_child(_lcd_lbl_retarder)

	_lcd_lbl_flags = Label.new()
	_lcd_lbl_flags.position = Vector2(9, 297)
	_lcd_lbl_flags.size = Vector2(222, 30)
	_lcd_lbl_flags.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_lcd_lbl_flags.add_theme_font_size_override("font_size", 20)
	_lcd_lbl_flags.add_theme_color_override("font_color", Color(0.75, 0.88, 0.98))
	_lcd_lbl_flags.text = "OK"
	bg.add_child(_lcd_lbl_flags)


func _update_lcd(dt: float, state: Dictionary) -> void:
	if _lcd_vp == null:
		return
	var cam_mode: int = int(state.get("camera_mode", GameConstants.CameraMode.COCKPIT_1P))
	if cam_mode != GameConstants.CameraMode.COCKPIT_1P:
		_lcd_vp.render_target_update_mode = SubViewport.UPDATE_DISABLED
		return

	_lcd_timer += dt
	if not _lcd_force_once and _lcd_timer < LCD_UPDATE_INTERVAL_SEC:
		return
	_lcd_timer = 0.0
	_lcd_force_once = false

	var spd: int = int(roundf(float(state.get("speed_kmh", 0.0))))
	var glabel: String = str(state.get("gear_label", "D1"))
	var air_bar: float = clampf(float(state.get("air_pressure_bar", 8.5)), 0.0, GameConstants.AIR_PRESSURE_MAX_BAR)
	var low_air: bool = bool(state.get("low_air_warning", false))
	var ret_lvl: int = clampi(int(state.get("retarder_level", 0)), 0, GameConstants.RETARDER_MAX_LEVEL)
	var pbrake: bool = bool(state.get("parking_brake", false))
	var door_open: bool = bool(state.get("door_front_open", false)) or bool(state.get("door_mid_open", false))
	var hi_beam: bool = bool(state.get("high_beam_on", false))

	_lcd_lbl_speed.text = "%03d" % clampi(spd, 0, 999)
	_lcd_lbl_gear.text = glabel
	if glabel == "R":
		_lcd_lbl_gear.add_theme_color_override("font_color", Color(1.0, 0.72, 0.22))
	elif glabel == "P":
		_lcd_lbl_gear.add_theme_color_override("font_color", Color(1.0, 0.34, 0.26))
	else:
		_lcd_lbl_gear.add_theme_color_override("font_color", Color(0.30, 0.96, 0.56))

	_lcd_lbl_air.text = "%.1f bar" % air_bar
	var air_ratio: float = clampf(air_bar / GameConstants.AIR_PRESSURE_MAX_BAR, 0.0, 1.0)
	_lcd_air_bar.size.x = maxf(3.0, 192.0 * air_ratio)
	if low_air or air_bar < GameConstants.AIR_PRESSURE_LOW_BAR:
		_lcd_air_bar.color = Color(1.0, 0.18, 0.15, 1.0)
		_lcd_lbl_air.add_theme_color_override("font_color", Color(1.0, 0.26, 0.20))
	elif air_bar < 6.0:
		_lcd_air_bar.color = Color(1.0, 0.72, 0.16, 1.0)
		_lcd_lbl_air.add_theme_color_override("font_color", Color(1.0, 0.78, 0.25))
	else:
		_lcd_air_bar.color = Color(0.24, 0.86, 0.52, 1.0)
		_lcd_lbl_air.add_theme_color_override("font_color", Color(0.42, 0.90, 1.0))

	_lcd_lbl_retarder.text = "RET %d" % ret_lvl
	_lcd_lbl_retarder.add_theme_color_override(
		"font_color",
		Color(1.0, 0.62, 0.14) if ret_lvl > 0 else Color(0.50, 0.60, 0.70)
	)

	var flags: PackedStringArray = PackedStringArray()
	if low_air:
		flags.append("LOW AIR")
	if pbrake:
		flags.append("P")
	if door_open:
		flags.append("DOOR")
	if hi_beam:
		flags.append("HI")
	_lcd_lbl_flags.text = " | ".join(flags) if not flags.is_empty() else "OK"
	_lcd_lbl_flags.add_theme_color_override(
		"font_color",
		Color(1.0, 0.28, 0.22) if (low_air or pbrake) else Color(0.45, 0.88, 0.72)
	)

	_lcd_vp.render_target_update_mode = SubViewport.UPDATE_ONCE


func _find_node3d(node_name: String) -> Node3D:
	if _bus_visual == null:
		return null
	return _bus_visual.find_child(node_name, true, false) as Node3D


func _find_mesh(node_name: String) -> MeshInstance3D:
	if _bus_visual == null:
		return null
	var found: Node = _bus_visual.find_child(node_name, true, false)
	if found is MeshInstance3D:
		return found as MeshInstance3D
	if found != null:
		return _find_first_mesh_in(found)
	return null


func _find_first_mesh_in(root_node: Node) -> MeshInstance3D:
	for child: Node in root_node.get_children():
		if child is MeshInstance3D:
			return child as MeshInstance3D
		var nested: MeshInstance3D = _find_first_mesh_in(child)
		if nested != null:
			return nested
	return null


func _bind_gauge_dial_materials(node: Node) -> void:
	if node == null:
		return
	if node is MeshInstance3D:
		var mi: MeshInstance3D = node as MeshInstance3D
		var surf_count: int = mi.get_surface_override_material_count()
		for s: int in range(surf_count):
			var mat: Material = mi.get_active_material(s)
			if mat is StandardMaterial3D and mat.resource_name.to_lower() == "mat_dash_gauges":
				var dup: StandardMaterial3D = _prepare_textured_gauge_material(mat as StandardMaterial3D)
				mi.set_surface_override_material(s, dup)
				_gauge_dial_mats.append(dup)
	for child: Node in node.get_children():
		_bind_gauge_dial_materials(child)


func _prepare_textured_gauge_material(src_mat: StandardMaterial3D) -> StandardMaterial3D:
	var std: StandardMaterial3D = src_mat.duplicate() as StandardMaterial3D
	std.emission_enabled = true
	std.emission_operator = BaseMaterial3D.EMISSION_OP_MULTIPLY
	if std.albedo_texture != null:
		std.emission_texture = std.albedo_texture
		std.emission = Color(1.0, 1.0, 1.0)
	elif std.emission_texture != null:
		std.emission = Color(1.0, 1.0, 1.0)
	else:
		std.emission = Color(0.25, 0.65, 0.90)
	std.emission_energy_multiplier = 0.15
	return std


func _prepare_button_materials(mesh_inst: MeshInstance3D, active_color: Color) -> Array:
	var results: Array = []
	var surf_count: int = mesh_inst.get_surface_override_material_count()
	if surf_count <= 0:
		var fallback_mat: StandardMaterial3D = _prepare_emissive_material(mesh_inst, active_color)
		if fallback_mat != null:
			results.append({"mat": fallback_mat, "active_color": active_color, "has_tex": false})
		return results

	for s: int in range(surf_count):
		var src_mat: Material = mesh_inst.get_active_material(s)
		var std: StandardMaterial3D = null
		if src_mat is StandardMaterial3D:
			std = (src_mat as StandardMaterial3D).duplicate() as StandardMaterial3D
		else:
			std = StandardMaterial3D.new()
			std.albedo_color = Color(0.14, 0.16, 0.19)
			std.roughness = 0.40
		std.emission_enabled = true
		var has_tex: bool = (std.albedo_texture != null) or (std.emission_texture != null)
		if has_tex:
			if std.albedo_texture != null:
				std.emission_texture = std.albedo_texture
			std.emission_operator = BaseMaterial3D.EMISSION_OP_MULTIPLY
			std.emission = active_color
		else:
			std.emission_operator = BaseMaterial3D.EMISSION_OP_ADD
			std.emission = active_color
		std.emission_energy_multiplier = 0.0
		mesh_inst.set_surface_override_material(s, std)
		results.append({"mat": std, "active_color": active_color, "has_tex": has_tex})
	return results


func _detect_pedal_press_sign(pedal_node: Node3D) -> float:
	var mesh_inst: MeshInstance3D = pedal_node as MeshInstance3D
	if mesh_inst == null:
		mesh_inst = _find_first_mesh_in(pedal_node)
	if mesh_inst != null and mesh_inst.mesh != null:
		var center_y: float = mesh_inst.get_aabb().get_center().y
		# Floor-hinged pedal extends +Y above pivot -> negative X rotation depresses toward -Z
		# Top-hinged pedal hangs -Y below pivot -> positive X rotation depresses toward -Z
		return -1.0 if center_y >= 0.0 else 1.0
	return -1.0


func _prepare_emissive_material(mesh_inst: MeshInstance3D, emission_color: Color) -> StandardMaterial3D:
	var src_mat: Material = mesh_inst.get_active_material(0)
	var std: StandardMaterial3D = null
	if src_mat is StandardMaterial3D:
		std = (src_mat as StandardMaterial3D).duplicate() as StandardMaterial3D
	else:
		std = StandardMaterial3D.new()
		std.albedo_color = Color(0.18, 0.20, 0.24)
		std.roughness = 0.35
	std.emission_enabled = true
	std.emission = emission_color
	std.emission_energy_multiplier = 0.0
	mesh_inst.material_override = std
	return std


func _detect_spin_axis(node: Node3D, fallback_axis: Vector3) -> Vector3:
	var axis: Vector3 = fallback_axis
	var mesh_inst: MeshInstance3D = node as MeshInstance3D
	if mesh_inst == null:
		mesh_inst = _find_first_mesh_in(node)
	if mesh_inst != null and mesh_inst.mesh != null:
		var sz: Vector3 = mesh_inst.get_aabb().size
		if sz.length_squared() > 0.00001:
			# Thinnest local axis of a wheel rim / flat dial needle is its spin axis
			if sz.y < sz.x * 0.65 and sz.y < sz.z * 0.65:
				axis = Vector3.UP
			elif sz.z < sz.x * 0.65 and sz.z < sz.y * 0.65:
				axis = Vector3.BACK
			elif sz.x < sz.y * 0.65 and sz.x < sz.z * 0.65:
				axis = Vector3.RIGHT

	# Orient spin axis toward the driver (+Z in bus space) so +angle is always CCW from driver eye
	var world_axis: Vector3 = (node.basis * axis).normalized()
	if world_axis.dot(Vector3(0.0, 0.0, 1.0)) < 0.0:
		axis = -axis
	return axis
