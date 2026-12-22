class_name BusController
extends "res://gameplay/VehiclePhysics.gd"

# Playable 12.2m Vietnamese Sleeper Bus Controller
# Owns GLB visual rig, render layer partitioning, headlights, 3D clickable cockpit buttons,
# CockpitAnimator, CameraRig, custom livery loading, and all EventBus signals.

const CockpitAnimatorScript = preload("res://gameplay/CockpitAnimator.gd")
const CameraRigScript = preload("res://gameplay/CameraRig.gd")

const DEFAULT_GLB_PATH: String = "res://assets/models/buses/vn_sleeper_40.glb"
const DEFAULT_CABIN_MODULE_PATH: String = "res://assets/models/buses/modules/mod_cabin_20vip.glb"
const TELEMETRY_EMIT_INTERVAL_SEC: float = 0.05
const MAX_LIVERY_DIM: int = 2048
const MAX_LIVERY_BYTES: int = 16 * 1024 * 1024

const MOD_GRILLE_CHROME_PATH: String = "res://assets/models/buses/modules/mod_grille_chrome.glb"
const MOD_GRILLE_SPORT_PATH: String = "res://assets/models/buses/modules/mod_grille_sport.glb"
const MOD_SUN_VISOR_PATH: String = "res://assets/models/buses/modules/mod_sun_visor.glb"
const MOD_LED_BOARD_PATH: String = "res://assets/models/buses/modules/mod_led_board.glb"
const MOD_RIM_ALCOA_FRONT_PATH: String = "res://assets/models/buses/modules/mod_rim_alcoa_front.glb"
const MOD_RIM_ALCOA_REAR_PATH: String = "res://assets/models/buses/modules/mod_rim_alcoa_rear.glb"
const MOD_RIM_STANDARD_FRONT_PATH: String = "res://assets/models/buses/modules/mod_rim_standard_front.glb"
const MOD_RIM_STANDARD_REAR_PATH: String = "res://assets/models/buses/modules/mod_rim_standard_rear.glb"

const DASH_TRIM_WOOD_PATH: String = "res://assets/textures/interior/dash_trim_wood.jpg"
const DASH_TRIM_CARBON_PATH: String = "res://assets/textures/interior/dash_trim_carbon.jpg"
const COCKPIT_AO_UV2_TEX_PATH: String = "res://assets/textures/interior/cockpit_ao_uv2.png"
const BODY_AO_TEX_PATH: String = "res://assets/textures/vehicles/bus_body_ao.png"
const BODY_NORMAL_TEX_PATH: String = "res://assets/textures/vehicles/bus_body_seams_normal.png"

const SIDECAR_DASH_TRIM_WOOD_PATH: String = "res://assets/models/buses/vn_sleeper_40_mobihome_dash_trim_wood.jpg"
const SIDECAR_COCKPIT_AO_UV2_TEX_PATH: String = "res://assets/models/buses/vn_sleeper_40_cockpit_ao_uv2.png"
const SIDECAR_BODY_AO_TEX_PATH: String = "res://assets/models/buses/vn_sleeper_40_bus_body_ao.png"
const SIDECAR_BODY_NORMAL_TEX_PATH: String = "res://assets/models/buses/vn_sleeper_40_bus_body_seams_normal.png"

const MOD_MOUNT_NODE_NAME: String = "_ModMount"
const MOD_RIM_NODE_NAME: String = "_ModRim"
const MOD_CABIN_NODE_NAME: String = "_ModCabin"

const HEADLIGHT_L_POS: Vector3 = Vector3(-0.91, 0.94, -6.08)
const HEADLIGHT_R_POS: Vector3 = Vector3(0.91, 0.94, -6.08)
const HEADLIGHT_XENON_COLOR: Color = Color(1.0, 0.96, 0.88)

const CONTACT_SHADOW_AO_PATH: String = "res://assets/textures/vehicles/bus_contact_ao.png"
const CONTACT_SHADOW_SIZE: Vector2 = Vector2(3.38, 13.50)
const CONTACT_SHADOW_BASE_POS: Vector3 = Vector3(0.0, 0.032, 0.07)
const CONTACT_SHADOW_BASE_ALPHA: float = 0.86
const CONTACT_SHADOW_MIN_Y: float = 0.028
const CONTACT_SHADOW_MAX_Y: float = 0.065
const CONTACT_SHADOW_UPRIGHT_FULL_COS: float = 0.8192 # cos(35 deg)
const CONTACT_SHADOW_UPRIGHT_ZERO_COS: float = 0.50   # cos(60 deg)

const COCKPIT_LAYER_ROOTS: Array = [
	"Cockpit_Interior",
	"SteeringWheel",
	"Needle_Speed",
	"Needle_RPM",
	"GearLever",
	"Dash_LCD_Surface",
	"Dash_Backlight",
	"Stalk_Left",
	"Stalk_Right",
	"Pedal_Gas",
	"Pedal_Brake",
	"Dash_Trim_Inlay",
	"ParkingBrakeLever",
]

const MIRROR_SURFACE_NAMES: Array = [
	"MirrorSurface_L",
	"MirrorSurface_R",
]

const COCKPIT_BUTTON_MAP: Dictionary = {
	"Btn_Headlights": "headlights",
	"Btn_HighBeam": "high_beam",
	"Btn_Hazard": "hazard",
	"Btn_Wiper": "wiper",
	"Btn_DoorFront": "door_front",
	"Btn_DoorMid": "door_mid",
	"Btn_ParkingBrake": "parking_brake",
	"Btn_Retarder": "retarder",
}

# --- Sub-System State ---
var headlights_on: bool = false
var high_beam_on: bool = false
var turn_signal_dir: int = 0
var hazard_on: bool = false
var wiper_level: int = 0
var door_front_open: bool = false
var door_mid_open: bool = false
var horn_active: bool = false
var active_horn_id: String = "air_horn_vn"

# --- Child Components ---
var _bus_visual: Node3D = null
var _cockpit_animator: CockpitAnimatorScript = null
var _camera_rig: CameraRigScript = null
var _headlight_l: SpotLight3D = null
var _headlight_r: SpotLight3D = null
var _contact_shadow_mesh: MeshInstance3D = null
var _contact_shadow_mat: StandardMaterial3D = null
var _time_of_day_hour: float = 10.5
var _custom_livery_tex: ImageTexture = null
var _rescue_transform_provider: Callable = Callable()
var _modular_config: Dictionary = {
	"grille_style": "chrome",
	"sun_visor_enabled": true,
	"led_board_enabled": true,
	"wheel_rim_style": "alcoa",
	"dash_trim_style": "wood",
}
var _applied_modular_config: Dictionary = {}
var _modular_mounted_once: bool = false
var _mounted_module_nodes: Array[Node] = []
var _dash_trim_tex_cache: Dictionary = {}
var _body_ao_tex: Texture2D = null
var _body_normal_tex: Texture2D = null
var _cockpit_ao_uv2_tex: Texture2D = null
var _cockpit_button_hitboxes: Array[Dictionary] = []
var _anim_state: Dictionary = {}
var _boot_initializing: bool = false

# --- Signal Cadence & Change Tracking ---
var _telemetry_accum: float = 0.0
var _last_emitted_gear: int = 1
var _last_emitted_auto_gear: int = GameConstants.AutoGear.DRIVE
var _last_emitted_gearbox_mode: int = GameConstants.GearboxMode.AUTO
var _last_emitted_air_bar: float = AIR_PRESSURE_START_BAR
var _signals_connected: bool = false


func _ready() -> void:
	super._ready()
	_boot_initializing = true
	_sync_initial_profile_settings()
	_load_bus_visual()
	_apply_visual_layers(_bus_visual, GameConstants.VISUAL_LAYER_WORLD)
	_setup_contact_shadow_ao()
	_calibrate_exterior_reflections()
	_calibrate_cockpit_pbr_materials()
	_mount_cabin_module()
	_apply_saved_profile_livery()
	apply_modular_config(_read_profile_modular_config())
	_boot_initializing = false
	_sanitize_surface_materials_subtree(_bus_visual)
	_setup_headlights()
	_setup_cockpit_button_colliders()

	_cockpit_animator = CockpitAnimatorScript.new()
	_cockpit_animator.name = "CockpitAnimator"
	add_child(_cockpit_animator)
	_cockpit_animator.bind_visual(_bus_visual)

	_camera_rig = CameraRigScript.new()
	_camera_rig.name = "CameraRig"
	add_child(_camera_rig)
	_camera_rig.setup(self, _bus_visual)
	_sync_cabin_visibility_for_camera()

	_connect_event_bus()
	_emit_initial_states()


func _exit_tree() -> void:
	_disconnect_event_bus()
	_rescue_transform_provider = Callable()
	_applied_modular_config.clear()
	_modular_mounted_once = false
	_boot_initializing = false
	_mounted_module_nodes.clear()
	_dash_trim_tex_cache.clear()
	_cockpit_button_hitboxes.clear()
	_anim_state.clear()
	_body_ao_tex = null
	_body_normal_tex = null
	_cockpit_ao_uv2_tex = null
	_custom_livery_tex = null
	_contact_shadow_mesh = null
	_contact_shadow_mat = null
	_bus_visual = null
	_cockpit_animator = null
	_camera_rig = null
	_headlight_l = null
	_headlight_r = null
	super._exit_tree()


func _physics_process(delta: float) -> void:
	super._physics_process(delta)

	if current_gear != _last_emitted_gear or auto_gear != _last_emitted_auto_gear or gearbox_mode != _last_emitted_gearbox_mode or absf(air_pressure_bar - _last_emitted_air_bar) >= 0.05:
		_emit_drivetrain_changed()

	_telemetry_accum += delta
	if _telemetry_accum >= TELEMETRY_EMIT_INTERVAL_SEC:
		_telemetry_accum = 0.0
		if _event_bus != null:
			_event_bus.emit_signal("bus_speed_changed", speed_kmh, rpm, gear_label)
			_event_bus.emit_signal("bus_telemetry_updated", get_telemetry_snapshot())


func _process(delta: float) -> void:
	_update_contact_shadow_ao(delta)
	if _cockpit_animator != null:
		_cockpit_animator.update_animations(delta, _build_animation_state())
	if _camera_rig != null:
		_camera_rig.update_rig(delta)


# ============================================================================
# FROZEN PUBLIC CONTROL & INTERACTION API
# ============================================================================

func set_control_inputs(throttle: float, brake: float, steer: float) -> void:
	throttle_input = clampf(throttle, 0.0, 1.0)
	brake_input = clampf(brake, 0.0, 1.0)
	steer_input = clampf(steer, -1.0, 1.0)


func set_auto_gear(gear: int) -> void:
	var clamped: int = clampi(gear, GameConstants.AutoGear.PARK, GameConstants.AutoGear.DRIVE)
	auto_gear = clamped
	if gearbox_mode == GameConstants.GearboxMode.AUTO:
		match auto_gear:
			GameConstants.AutoGear.PARK, GameConstants.AutoGear.NEUTRAL:
				current_gear = 0
			GameConstants.AutoGear.REVERSE:
				current_gear = -1
			GameConstants.AutoGear.DRIVE:
				if current_gear < 1:
					current_gear = 1
	_update_gear_label()
	_emit_drivetrain_changed()


func set_gearbox_mode(mode: int) -> void:
	var clamped: int = clampi(mode, GameConstants.GearboxMode.AUTO, GameConstants.GearboxMode.MANUAL)
	if gearbox_mode == clamped:
		return
	gearbox_mode = clamped
	if gearbox_mode == GameConstants.GearboxMode.AUTO:
		if current_gear == -1:
			auto_gear = GameConstants.AutoGear.REVERSE
		elif current_gear == 0:
			auto_gear = GameConstants.AutoGear.NEUTRAL
		else:
			auto_gear = GameConstants.AutoGear.DRIVE
	else:
		if auto_gear == GameConstants.AutoGear.REVERSE:
			current_gear = -1
		elif auto_gear == GameConstants.AutoGear.PARK or auto_gear == GameConstants.AutoGear.NEUTRAL:
			current_gear = 0
		elif current_gear < 1:
			current_gear = 1
	var ps: Node = get_node_or_null("/root/ProfileState")
	if ps != null:
		ps.set("gearbox_mode", gearbox_mode)
	_update_gear_label()
	_emit_drivetrain_changed()


func toggle_gearbox_mode() -> int:
	var next_mode: int = GameConstants.GearboxMode.MANUAL if gearbox_mode == GameConstants.GearboxMode.AUTO else GameConstants.GearboxMode.AUTO
	set_gearbox_mode(next_mode)
	return gearbox_mode


func shift_manual_up() -> int:
	if gearbox_mode != GameConstants.GearboxMode.MANUAL:
		set_gearbox_mode(GameConstants.GearboxMode.MANUAL)
	var max_gear: int = gear_ratios.size()
	current_gear = clampi(current_gear + 1, -1, max_gear)
	_update_gear_label()
	_emit_drivetrain_changed()
	return current_gear


func shift_manual_down() -> int:
	if gearbox_mode != GameConstants.GearboxMode.MANUAL:
		set_gearbox_mode(GameConstants.GearboxMode.MANUAL)
	var max_gear: int = gear_ratios.size()
	current_gear = clampi(current_gear - 1, -1, max_gear)
	_update_gear_label()
	_emit_drivetrain_changed()
	return current_gear


func cycle_retarder() -> int:
	var next_lvl: int = (retarder_level + 1) % (GameConstants.RETARDER_MAX_LEVEL + 1)
	set_retarder_level(next_lvl)
	return retarder_level


func set_retarder_level(level: int) -> void:
	var clamped: int = clampi(level, 0, GameConstants.RETARDER_MAX_LEVEL)
	if retarder_level == clamped:
		return
	retarder_level = clamped
	_emit_drivetrain_changed()


func toggle_parking_brake() -> bool:
	set_parking_brake(not parking_brake)
	return parking_brake


func set_parking_brake(enabled: bool) -> void:
	if parking_brake == enabled:
		return
	parking_brake = enabled
	if _event_bus != null:
		_event_bus.emit_signal("bus_air_brake_release", true, 1.0)
	_emit_drivetrain_changed()


func toggle_headlights() -> bool:
	headlights_on = not headlights_on
	if not headlights_on:
		high_beam_on = false
	_update_headlight_nodes()
	_emit_lights_changed()
	return headlights_on


func toggle_high_beam() -> bool:
	high_beam_on = not high_beam_on
	if high_beam_on:
		headlights_on = true
	_update_headlight_nodes()
	_emit_lights_changed()
	return high_beam_on


func toggle_turn_signal(direction: int) -> int:
	var norm_dir: int = clampi(direction, -1, 1)
	if norm_dir == 0 or turn_signal_dir == norm_dir:
		turn_signal_dir = 0
	else:
		turn_signal_dir = norm_dir
	_emit_lights_changed()
	return turn_signal_dir


func toggle_hazard() -> bool:
	hazard_on = not hazard_on
	_emit_lights_changed()
	return hazard_on


func cycle_wipers() -> int:
	wiper_level = (wiper_level + 1) % 3
	if _event_bus != null:
		_event_bus.emit_signal("bus_wipers_changed", wiper_level)
	return wiper_level


func toggle_door_front() -> bool:
	door_front_open = not door_front_open
	_emit_doors_changed()
	return door_front_open


func toggle_door_mid() -> bool:
	door_mid_open = not door_mid_open
	_emit_doors_changed()
	return door_mid_open


func set_horn_active(active: bool, horn_id: String = "air_horn_vn") -> void:
	var clean_id: String = horn_id if not horn_id.is_empty() else "air_horn_vn"
	if horn_active == active and active_horn_id == clean_id:
		return
	horn_active = active
	active_horn_id = clean_id
	if _event_bus != null:
		_event_bus.emit_signal("bus_horn_triggered", active_horn_id, horn_active)


func cycle_camera_mode() -> int:
	if _camera_rig == null:
		return GameConstants.CameraMode.COCKPIT_1P
	var next_mode: int = (_camera_rig.get_camera_mode() + 1) % 5
	set_camera_mode(next_mode)
	return _camera_rig.get_camera_mode()


func set_camera_mode(mode: int) -> void:
	if _camera_rig == null:
		return
	_camera_rig.set_camera_mode(mode)
	_sync_cabin_visibility_for_camera()
	if _event_bus != null:
		_event_bus.emit_signal("bus_camera_mode_changed", _camera_rig.get_camera_mode_id())


func add_camera_look_delta(delta_px: Vector2) -> void:
	if _camera_rig != null:
		_camera_rig.add_look_delta(delta_px)


func reset_camera_look() -> void:
	if _camera_rig != null:
		_camera_rig.reset_camera_look()


func try_interact_cockpit_screen_pos(screen_pos: Vector2) -> String:
	if _camera_rig == null or _cockpit_button_hitboxes.is_empty():
		return ""
	var cam: Camera3D = _camera_rig.get_main_camera()
	if cam == null:
		return ""

	var ray_from: Vector3 = cam.project_ray_origin(screen_pos)
	var ray_dir: Vector3 = cam.project_ray_normal(screen_pos)
	var ray_to: Vector3 = ray_from + ray_dir * 3.2

	var best_t: float = 2.0
	var best_action_id: String = ""
	for entry: Dictionary in _cockpit_button_hitboxes:
		var space_node: Node3D = entry.get("space_node", null) as Node3D
		if space_node == null or not is_instance_valid(space_node):
			continue
		var xf_inv: Transform3D = space_node.global_transform.affine_inverse()
		var local_from: Vector3 = xf_inv * ray_from
		var local_to: Vector3 = xf_inv * ray_to
		var box: AABB = entry["aabb"] as AABB
		var hit_t: float = _ray_segment_intersect_aabb(local_from, local_to, box)
		if hit_t >= 0.0 and hit_t < best_t:
			best_t = hit_t
			best_action_id = str(entry.get("action_id", ""))

	if best_action_id.is_empty():
		return ""

	# Route through EventBus so both direct 3D clicks and external listeners observe the action cleanly
	if _event_bus != null:
		_event_bus.emit_signal("cockpit_button_pressed", best_action_id)
	else:
		_on_cockpit_button_pressed(best_action_id)
	return best_action_id


func teleport_to_transform(target_transform: Transform3D) -> void:
	reset_physics_state(target_transform)
	_update_contact_shadow_ao(0.0)
	if _camera_rig != null:
		_camera_rig.snap_to_bus()
	_emit_drivetrain_changed()
	if _event_bus != null:
		_event_bus.emit_signal("bus_speed_changed", speed_kmh, rpm, gear_label)
		_event_bus.emit_signal("bus_telemetry_updated", get_telemetry_snapshot())


func set_rescue_transform_provider(provider: Callable) -> void:
	_rescue_transform_provider = provider


func rescue_upright(target_transform: Transform3D = Transform3D()) -> void:
	var final_xform: Transform3D = Transform3D()
	var has_target: bool = false

	if target_transform != Transform3D() and target_transform.basis.get_scale().length_squared() > 0.01:
		final_xform = target_transform
		has_target = true
	elif _rescue_transform_provider.is_valid():
		var provided: Variant = _rescue_transform_provider.call(global_position)
		if provided is Transform3D:
			var px: Transform3D = provided as Transform3D
			if px != Transform3D() and px.basis.get_scale().length_squared() > 0.01:
				final_xform = px
				has_target = true

	if not has_target:
		var bus_fwd: Vector3 = -global_basis.z
		var flat_fwd := Vector3(bus_fwd.x, 0.0, bus_fwd.z)
		if flat_fwd.length_squared() < 0.001:
			flat_fwd = Vector3(0.0, 0.0, -1.0)
		flat_fwd = flat_fwd.normalized()

		var upright_basis: Basis = Basis.looking_at(flat_fwd, Vector3.UP)
		var target_pos: Vector3 = global_position + Vector3(0.0, 0.85, 0.0)

		# Fallback probe: LAYER_ROAD_TERRAIN ONLY (never snap atop concrete medians/guardrails)
		var world: World3D = get_world_3d()
		if world != null and world.direct_space_state != null:
			var probe_from: Vector3 = Vector3(global_position.x, global_position.y + 4.5, global_position.z)
			var probe_to: Vector3 = Vector3(global_position.x, global_position.y - 12.0, global_position.z)
			var q := PhysicsRayQueryParameters3D.create(probe_from, probe_to, GameConstants.LAYER_ROAD_TERRAIN, [get_rid()])
			var res: Dictionary = world.direct_space_state.intersect_ray(q)
			if not res.is_empty():
				var hit_pos: Vector3 = res["position"] as Vector3
				target_pos = Vector3(global_position.x, hit_pos.y + 0.18, global_position.z)

		final_xform = Transform3D(upright_basis, target_pos)

	if air_pressure_bar < 6.5:
		air_pressure_bar = 6.5
		low_air_warning = false

	teleport_to_transform(final_xform)


func get_telemetry_snapshot() -> Dictionary:
	var comps: Array[float] = [
		wheel_compressions[WHEEL_FL],
		wheel_compressions[WHEEL_FR],
		wheel_compressions[WHEEL_RL],
		wheel_compressions[WHEEL_RR],
	]
	var grounded_copy: Array[bool] = [
		wheel_grounded[WHEEL_FL],
		wheel_grounded[WHEEL_FR],
		wheel_grounded[WHEEL_RL],
		wheel_grounded[WHEEL_RR],
	]
	var cam_mode: int = _camera_rig.get_camera_mode() if _camera_rig != null else GameConstants.CameraMode.COCKPIT_1P
	var cam_id: String = _camera_rig.get_camera_mode_id() if _camera_rig != null else "COCKPIT_1P"

	return {
		"speed_kmh": speed_kmh,
		"forward_speed_mps": forward_speed_mps,
		"rpm": rpm,
		"gear_label": gear_label,
		"gearbox_mode": gearbox_mode,
		"auto_gear": auto_gear,
		"current_gear": current_gear,
		"roll_deg": roll_deg,
		"pitch_deg": pitch_deg,
		"air_pressure_bar": air_pressure_bar,
		"retarder_level": retarder_level,
		"parking_brake": parking_brake,
		"low_air_warning": low_air_warning,
		"is_tipped": is_tipped,
		"door_open_warning": (door_front_open or door_mid_open) and speed_kmh > 5.0,
		"throttle_input": throttle_input,
		"brake_input": brake_input,
		"steer_input": steer_input,
		"smoothed_steer_input": smoothed_steer_input,
		"front_steer_rad": front_steer_rad,
		"wheel_compressions": comps,
		"wheel_grounded": grounded_copy,
		"wheel_visual_offsets": wheel_visual_offsets.duplicate(),
		"wheel_spin_angles": wheel_spin_angles.duplicate(),
		"wheel_steer_rad": wheel_steer_rad.duplicate(),
		"headlights_on": headlights_on,
		"high_beam_on": high_beam_on,
		"turn_signal_dir": turn_signal_dir,
		"hazard_on": hazard_on,
		"wiper_level": wiper_level,
		"door_front_open": door_front_open,
		"door_mid_open": door_mid_open,
		"horn_active": horn_active,
		"camera_mode": cam_mode,
		"camera_mode_id": cam_id,
		"fuel_liters": fuel_liters,
		"max_fuel_liters": max_fuel_liters,
		"world_position": global_position,
	}


func get_camera_rig() -> CameraRigScript:
	return _camera_rig


func get_cabin_module_node() -> Node3D:
	if _bus_visual == null or not is_instance_valid(_bus_visual):
		return null
	var socket_cabin: Node3D = _bus_visual.find_child("Socket_CabinInterior", true, false) as Node3D
	if socket_cabin == null:
		return null
	return socket_cabin.get_node_or_null(MOD_CABIN_NODE_NAME) as Node3D


func get_modular_config() -> Dictionary:
	return _modular_config.duplicate(true)


func apply_modular_config(config: Dictionary) -> void:
	var grille_raw: String = str(config.get("grille_style", config.get("bus_grille_style", _modular_config.get("grille_style", "chrome")))).strip_edges().to_lower()
	var grille_style: String = "sport" if grille_raw == "sport" else "chrome"

	var sun_visor_enabled: bool = bool(config.get("sun_visor_enabled", config.get("bus_sun_visor_enabled", _modular_config.get("sun_visor_enabled", true))))
	var led_board_enabled: bool = bool(config.get("led_board_enabled", config.get("bus_led_board_enabled", _modular_config.get("led_board_enabled", true))))

	var rim_raw: String = str(config.get("wheel_rim_style", config.get("bus_wheel_rim_style", _modular_config.get("wheel_rim_style", "alcoa")))).strip_edges().to_lower()
	var wheel_rim_style: String = "standard" if rim_raw == "standard" else "alcoa"

	var trim_raw: String = str(config.get("dash_trim_style", config.get("bus_dash_trim_style", _modular_config.get("dash_trim_style", "wood")))).strip_edges().to_lower()
	var dash_trim_style: String = "carbon" if trim_raw == "carbon" else "wood"

	_modular_config = {
		"grille_style": grille_style,
		"sun_visor_enabled": sun_visor_enabled,
		"led_board_enabled": led_board_enabled,
		"wheel_rim_style": wheel_rim_style,
		"dash_trim_style": dash_trim_style,
	}

	if _bus_visual == null:
		return

	var force_all: bool = not _modular_mounted_once

	# 1. Front Grille Socket (diff-only after boot; defensive self-heal if mount missing)
	var socket_grille: Node3D = _bus_visual.find_child("Socket_Grille", true, false) as Node3D
	if socket_grille != null:
		var grille_changed: bool = force_all or (str(_applied_modular_config.get("grille_style", "")) != grille_style)
		if grille_changed or socket_grille.get_node_or_null(MOD_MOUNT_NODE_NAME) == null:
			var grille_path: String = MOD_GRILLE_SPORT_PATH if grille_style == "sport" else MOD_GRILLE_CHROME_PATH
			_mount_socket_glb(socket_grille, MOD_MOUNT_NODE_NAME, grille_path, 0.0, GameConstants.VISUAL_LAYER_WORLD)

	# 2. Exterior Sun Visor Socket (diff-only after boot; defensive self-heal)
	var socket_visor: Node3D = _bus_visual.find_child("Socket_SunVisor", true, false) as Node3D
	if socket_visor != null:
		var visor_changed: bool = force_all or (not _applied_modular_config.has("sun_visor_enabled")) or (bool(_applied_modular_config.get("sun_visor_enabled")) != sun_visor_enabled)
		var has_visor_mount: bool = socket_visor.get_node_or_null(MOD_MOUNT_NODE_NAME) != null
		if visor_changed or (sun_visor_enabled != has_visor_mount):
			var visor_path: String = MOD_SUN_VISOR_PATH if sun_visor_enabled else ""
			_mount_socket_glb(socket_visor, MOD_MOUNT_NODE_NAME, visor_path, 0.0, GameConstants.VISUAL_LAYER_WORLD)

	# 3. Route LED Destination Board Socket (diff-only after boot; defensive self-heal)
	var socket_led: Node3D = _bus_visual.find_child("Socket_LedBoard", true, false) as Node3D
	if socket_led != null:
		var led_changed: bool = force_all or (not _applied_modular_config.has("led_board_enabled")) or (bool(_applied_modular_config.get("led_board_enabled")) != led_board_enabled)
		var has_led_mount: bool = socket_led.get_node_or_null(MOD_MOUNT_NODE_NAME) != null
		if led_changed or (led_board_enabled != has_led_mount):
			var led_path: String = MOD_LED_BOARD_PATH if led_board_enabled else ""
			_mount_socket_glb(socket_led, MOD_MOUNT_NODE_NAME, led_path, 0.0, GameConstants.VISUAL_LAYER_WORLD)

	# 4. Modular Wheel Rims (outer face modeled toward +X -> Right=0.0, Left=PI)
	var rim_changed: bool = force_all or (str(_applied_modular_config.get("wheel_rim_style", "")) != wheel_rim_style)
	var front_rim_path: String = MOD_RIM_STANDARD_FRONT_PATH if wheel_rim_style == "standard" else MOD_RIM_ALCOA_FRONT_PATH
	var rear_rim_path: String = MOD_RIM_STANDARD_REAR_PATH if wheel_rim_style == "standard" else MOD_RIM_ALCOA_REAR_PATH
	var wheel_specs: Array = [
		["Wheel_FL", front_rim_path, PI],
		["Wheel_FR", front_rim_path, 0.0],
		["Wheel_RL", rear_rim_path, PI],
		["Wheel_RR", rear_rim_path, 0.0],
	]
	for spec: Array in wheel_specs:
		var wheel_node: Node3D = _bus_visual.find_child(str(spec[0]), true, false) as Node3D
		if wheel_node != null and (rim_changed or wheel_node.get_node_or_null(MOD_RIM_NODE_NAME) == null):
			_mount_socket_glb(wheel_node, MOD_RIM_NODE_NAME, str(spec[1]), float(spec[2]), GameConstants.VISUAL_LAYER_WORLD)

	# 5. Dashboard Trim Inlay (wood vs carbon)
	var trim_changed: bool = force_all or (str(_applied_modular_config.get("dash_trim_style", "")) != dash_trim_style)
	if trim_changed:
		_apply_dash_trim_style(dash_trim_style)

	_applied_modular_config = _modular_config.duplicate(true)
	_modular_mounted_once = true


func apply_custom_livery(png_path: String) -> bool:
	var clean_path: String = png_path.strip_edges().replace("\\", "/")
	if clean_path.is_empty():
		return false
	if clean_path.contains(".."):
		push_warning("[BusController] Rejected livery path traversal: %s" % clean_path)
		return false
	if not (clean_path.begins_with("user://liveries/") or clean_path.begins_with("res://assets/textures/liveries/")):
		push_warning("[BusController] Rejected livery outside allowed directories: %s" % clean_path)
		return false

	# Bundled res:// liveries are remapped to .ctex inside exported mobile .pck archives:
	# load them via ResourceLoader instead of raw FileAccess / Image.load().
	if clean_path.begins_with("res://assets/textures/liveries/"):
		if not ResourceLoader.exists(clean_path):
			return false
		var res_tex: Texture2D = ResourceLoader.load(clean_path, "Texture2D") as Texture2D
		if res_tex == null:
			return false
		var rw: int = res_tex.get_width()
		var rh: int = res_tex.get_height()
		if rw < 1 or rh < 1 or rw > MAX_LIVERY_DIM or rh > MAX_LIVERY_DIM:
			push_warning("[BusController] Rejected oversized resource livery (%dx%d > %d): %s" % [rw, rh, MAX_LIVERY_DIM, clean_path])
			return false
		var res_applied: bool = _apply_livery_texture_to_subtree(_bus_visual, res_tex)
		if res_applied:
			_sanitize_surface_materials_subtree(_bus_visual)
			_custom_livery_tex = null
		return res_applied

	if not FileAccess.file_exists(clean_path):
		return false

	# Pre-decode JetSam OOM protection: check byte size <= 16 MB, PNG signature, and IHDR width/height <= 2048
	var f: FileAccess = FileAccess.open(clean_path, FileAccess.READ)
	if f == null:
		return false
	var file_bytes: int = f.get_length()
	if file_bytes < 24 or file_bytes > MAX_LIVERY_BYTES:
		f.close()
		push_warning("[BusController] Rejected livery invalid size (%d bytes, max %d): %s" % [file_bytes, MAX_LIVERY_BYTES, clean_path])
		return false
	var header: PackedByteArray = f.get_buffer(24)
	f.close()
	if header.size() < 24:
		return false

	var png_magic := PackedByteArray([0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A])
	if header.slice(0, 8) != png_magic:
		push_warning("[BusController] Rejected non-PNG livery file: %s" % clean_path)
		return false
	var ihdr_tag := PackedByteArray([0x49, 0x48, 0x44, 0x52])
	if header.slice(12, 16) != ihdr_tag:
		push_warning("[BusController] Rejected malformed PNG (missing IHDR): %s" % clean_path)
		return false

	var ihdr_w: int = (int(header[16]) << 24) | (int(header[17]) << 16) | (int(header[18]) << 8) | int(header[19])
	var ihdr_h: int = (int(header[20]) << 24) | (int(header[21]) << 16) | (int(header[22]) << 8) | int(header[23])
	if ihdr_w < 1 or ihdr_h < 1 or ihdr_w > MAX_LIVERY_DIM or ihdr_h > MAX_LIVERY_DIM:
		push_warning("[BusController] Rejected oversized livery IHDR (%dx%d > %d): %s" % [ihdr_w, ihdr_h, MAX_LIVERY_DIM, clean_path])
		return false

	var img := Image.new()
	if img.load(clean_path) != OK:
		return false
	if img.get_width() < 1 or img.get_height() < 1 or img.get_width() > MAX_LIVERY_DIM or img.get_height() > MAX_LIVERY_DIM:
		push_warning("[BusController] Rejected oversized decoded livery (%dx%d > %d): %s" % [img.get_width(), img.get_height(), MAX_LIVERY_DIM, clean_path])
		return false

	var new_tex: ImageTexture = ImageTexture.create_from_image(img)
	if new_tex == null:
		return false

	var applied: bool = _apply_livery_texture_to_subtree(_bus_visual, new_tex)
	if applied:
		_sanitize_surface_materials_subtree(_bus_visual)
		_custom_livery_tex = new_tex
	return applied


func count_material_attribute_mismatches() -> int:
	return _count_material_attribute_mismatches_recursive(self)


func _apply_saved_profile_livery() -> void:
	var ps: Node = get_node_or_null("/root/ProfileState")
	if ps == null:
		return
	var saved_path: String = str(ps.get("active_livery_path")).strip_edges()
	if not saved_path.is_empty():
		apply_custom_livery(saved_path)


func _read_profile_modular_config() -> Dictionary:
	var ps: Node = get_node_or_null("/root/ProfileState")
	if ps != null and ps.has_method("get_bus_modular_config"):
		var cfg_v: Variant = ps.call("get_bus_modular_config")
		if cfg_v is Dictionary:
			return cfg_v as Dictionary
	return _modular_config.duplicate(true)


func _mount_cabin_module() -> void:
	if _bus_visual == null:
		return
	var socket_cabin: Node3D = _bus_visual.find_child("Socket_CabinInterior", true, false) as Node3D
	if socket_cabin == null:
		return
	var cabin_path: String = str(_bus_spec.get("cabin_module_glb", DEFAULT_CABIN_MODULE_PATH)).strip_edges()
	if cabin_path.is_empty():
		cabin_path = DEFAULT_CABIN_MODULE_PATH
	_mount_socket_glb(socket_cabin, MOD_CABIN_NODE_NAME, cabin_path, 0.0, GameConstants.VISUAL_LAYER_WORLD)
	_sync_cabin_visibility_for_camera()


func _sync_cabin_visibility_for_camera() -> void:
	var cabin_node: Node3D = get_cabin_module_node()
	if cabin_node == null:
		return
	var cam_mode: int = _camera_rig.get_camera_mode() if _camera_rig != null else GameConstants.CameraMode.COCKPIT_1P
	cabin_node.visible = (cam_mode != GameConstants.CameraMode.COCKPIT_1P)


func _mount_socket_glb(socket_node: Node3D, mount_name: String, glb_path: String, local_rot_y: float, visual_layer: int) -> void:
	if socket_node == null:
		return
	var prev: Node = socket_node.get_node_or_null(mount_name)
	if prev != null:
		socket_node.remove_child(prev)
		_mounted_module_nodes.erase(prev)
		prev.free()

	if glb_path.is_empty() or not ResourceLoader.exists(glb_path):
		return

	var packed: PackedScene = ResourceLoader.load(glb_path, "PackedScene") as PackedScene
	if packed == null:
		return

	var inst: Node = packed.instantiate()
	if not (inst is Node3D):
		if inst != null:
			inst.free()
		return

	var mount := Node3D.new()
	mount.name = mount_name
	mount.rotation.y = local_rot_y
	mount.add_child(inst)
	if mount_name == MOD_RIM_NODE_NAME:
		var rim_dup_cache: Dictionary = {}
		_calibrate_rim_materials_recursive(inst, rim_dup_cache)
		rim_dup_cache.clear()
	var disable_shadows: bool = (mount_name == MOD_CABIN_NODE_NAME)
	_set_visual_layer_recursive(mount, visual_layer, disable_shadows)
	_sanitize_surface_materials_subtree(mount)
	socket_node.add_child(mount)
	_mounted_module_nodes.append(mount)


func _calibrate_rim_materials_recursive(node: Node, dup_cache: Dictionary) -> void:
	if node == null:
		return
	if node is MeshInstance3D:
		var mi: MeshInstance3D = node as MeshInstance3D
		if mi.material_override != null:
			var cal_ov: StandardMaterial3D = _get_or_calibrate_rim_material(mi.material_override, dup_cache)
			if cal_ov != null:
				mi.material_override = cal_ov
		else:
			var surf_count: int = mi.get_surface_override_material_count()
			for s: int in range(surf_count):
				var mat: Material = mi.get_active_material(s)
				var cal_mat: StandardMaterial3D = _get_or_calibrate_rim_material(mat, dup_cache)
				if cal_mat != null:
					mi.set_surface_override_material(s, cal_mat)
	for child: Node in node.get_children():
		_calibrate_rim_materials_recursive(child, dup_cache)


func _get_or_calibrate_rim_material(mat: Material, dup_cache: Dictionary) -> StandardMaterial3D:
	if not (mat is StandardMaterial3D):
		return null
	var src_std: StandardMaterial3D = mat as StandardMaterial3D
	if src_std.ao_texture == null:
		return null
	var src_id: int = src_std.get_instance_id()
	if dup_cache.has(src_id):
		return dup_cache[src_id] as StandardMaterial3D
	var dup: StandardMaterial3D = src_std.duplicate() as StandardMaterial3D
	if dup == null:
		return null
	dup.resource_name = src_std.resource_name
	dup.ao_enabled = true
	dup.ao_on_uv2 = false
	dup.ao_light_affect = 0.75
	dup_cache[src_id] = dup
	dup_cache[dup.get_instance_id()] = dup
	return dup


func _set_visual_layer_recursive(node: Node, visual_layer: int, disable_shadows: bool = false) -> void:
	if node == null:
		return
	var no_shadow: bool = disable_shadows or ((visual_layer & (GameConstants.VISUAL_LAYER_COCKPIT | GameConstants.VISUAL_LAYER_MIRROR_SURFACE)) != 0)
	if node is VisualInstance3D:
		(node as VisualInstance3D).layers = visual_layer
		if no_shadow and node is GeometryInstance3D:
			(node as GeometryInstance3D).cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	for child: Node in node.get_children():
		_set_visual_layer_recursive(child, visual_layer, no_shadow)


func _apply_dash_trim_style(style: String) -> void:
	if _bus_visual == null:
		return
	var is_carbon: bool = (style == "carbon")
	var tex_path: String = _resolve_dash_trim_path(is_carbon)
	var fallback_path: String = DASH_TRIM_CARBON_PATH if is_carbon else DASH_TRIM_WOOD_PATH
	var target_roughness: float = 0.28 if is_carbon else 0.24
	var target_metallic: float = 0.16 if is_carbon else 0.04
	var fallback_color: Color = Color(0.14, 0.15, 0.17) if is_carbon else Color(0.36, 0.20, 0.10)

	var trim_tex: Texture2D = _load_dash_trim_texture(style, tex_path, fallback_path)
	var applied_any: bool = _apply_dash_trim_recursive(_bus_visual, trim_tex, target_roughness, target_metallic, fallback_color)

	var inlay_node: Node = _bus_visual.find_child("Dash_Trim_Inlay", true, false)
	if inlay_node != null:
		_set_visual_layer_recursive(inlay_node, GameConstants.VISUAL_LAYER_COCKPIT)
		if not applied_any:
			var mi: MeshInstance3D = inlay_node as MeshInstance3D
			if mi == null:
				mi = _find_first_mesh_descendant(inlay_node)
			if mi != null:
				var base_mat: Material = mi.get_active_material(0)
				var dup: StandardMaterial3D = _make_dash_trim_material(base_mat, trim_tex, target_roughness, target_metallic, fallback_color)
				if mi.get_surface_override_material_count() > 0:
					mi.set_surface_override_material(0, dup)
				else:
					mi.material_override = dup

	_sanitize_surface_materials_subtree(_bus_visual)


func _resolve_dash_trim_path(is_carbon: bool) -> String:
	if not is_carbon and bus_id == "vn_sleeper_40" and ResourceLoader.exists(SIDECAR_DASH_TRIM_WOOD_PATH):
		return SIDECAR_DASH_TRIM_WOOD_PATH
	var spec_key: String = "dash_trim_carbon_path" if is_carbon else "dash_trim_wood_path"
	var fallback_path: String = DASH_TRIM_CARBON_PATH if is_carbon else DASH_TRIM_WOOD_PATH
	var candidate: String = str(_bus_spec.get(spec_key, "")).strip_edges()
	if not candidate.is_empty() and ResourceLoader.exists(candidate):
		return candidate
	return fallback_path


func _load_dash_trim_texture(style: String, tex_path: String, fallback_path: String) -> Texture2D:
	var cache_key: String = "%s|%s" % [style, tex_path]
	if _dash_trim_tex_cache.has(cache_key):
		return _dash_trim_tex_cache[cache_key] as Texture2D
	if ResourceLoader.exists(tex_path):
		var loaded: Texture2D = ResourceLoader.load(tex_path, "Texture2D") as Texture2D
		if loaded != null:
			_dash_trim_tex_cache.clear()
			_dash_trim_tex_cache[cache_key] = loaded
			return loaded
	if fallback_path != tex_path and ResourceLoader.exists(fallback_path):
		var fb_loaded: Texture2D = ResourceLoader.load(fallback_path, "Texture2D") as Texture2D
		if fb_loaded != null:
			_dash_trim_tex_cache.clear()
			_dash_trim_tex_cache[cache_key] = fb_loaded
			return fb_loaded
	return null


func _apply_dash_trim_recursive(node: Node, trim_tex: Texture2D, target_roughness: float, target_metallic: float, fallback_color: Color) -> bool:
	if node == null:
		return false
	var any_applied: bool = false
	if node is MeshInstance3D:
		var mi: MeshInstance3D = node as MeshInstance3D
		var surf_count: int = mi.get_surface_override_material_count()
		for s: int in range(surf_count):
			var mat: Material = mi.get_active_material(s)
			if mat != null and mat.resource_name.to_lower().contains("mat_dash_trim"):
				var dup: StandardMaterial3D = _make_dash_trim_material(mat, trim_tex, target_roughness, target_metallic, fallback_color)
				mi.set_surface_override_material(s, dup)
				any_applied = true
		if not any_applied and mi.material_override != null and mi.material_override.resource_name.to_lower().contains("mat_dash_trim"):
			var dup_ov: StandardMaterial3D = _make_dash_trim_material(mi.material_override, trim_tex, target_roughness, target_metallic, fallback_color)
			mi.material_override = dup_ov
			any_applied = true

	for child: Node in node.get_children():
		if _apply_dash_trim_recursive(child, trim_tex, target_roughness, target_metallic, fallback_color):
			any_applied = true
	return any_applied


func _make_dash_trim_material(src_mat: Material, trim_tex: Texture2D, target_roughness: float, target_metallic: float, fallback_color: Color) -> StandardMaterial3D:
	var dup: StandardMaterial3D = (src_mat.duplicate() as StandardMaterial3D) if src_mat is StandardMaterial3D else StandardMaterial3D.new()
	dup.resource_name = "mat_dash_trim"
	if trim_tex != null:
		dup.albedo_texture = trim_tex
		dup.albedo_color = Color.WHITE
	else:
		dup.albedo_texture = null
		dup.albedo_color = fallback_color
	dup.roughness = target_roughness
	dup.metallic = target_metallic
	var ao_tex: Texture2D = _get_cockpit_ao_uv2_texture(dup.ao_texture)
	dup.ao_texture = ao_tex
	dup.ao_enabled = (ao_tex != null)
	dup.ao_on_uv2 = true
	dup.ao_light_affect = 0.82
	if dup.normal_texture != null:
		dup.normal_enabled = true
	return dup


# ============================================================================
# INTERNAL SETUP, VISUAL RIG & EVENT HANDLERS
# ============================================================================

func _sync_initial_profile_settings() -> void:
	var ps: Node = get_node_or_null("/root/ProfileState")
	if ps != null:
		gearbox_mode = clampi(
			int(ps.get("gearbox_mode")),
			GameConstants.GearboxMode.AUTO,
			GameConstants.GearboxMode.MANUAL
		)
	_update_gear_label()


func _load_bus_visual() -> void:
	var glb_path: String = str(_bus_spec.get("glb_path", DEFAULT_GLB_PATH))
	if glb_path.is_empty():
		glb_path = DEFAULT_GLB_PATH

	if ResourceLoader.exists(glb_path):
		var packed: PackedScene = load(glb_path) as PackedScene
		if packed != null:
			var inst: Node = packed.instantiate()
			if inst is Node3D:
				_bus_visual = inst as Node3D
				_bus_visual.name = "BusVisual"
				add_child(_bus_visual)
				return
			elif inst != null:
				inst.queue_free()

	push_warning("[BusController] GLB model not found or failed to load (%s); using clean fallback visual rig." % glb_path)
	_bus_visual = _build_fallback_visual()
	add_child(_bus_visual)


func _build_fallback_visual() -> Node3D:
	var root_vis := Node3D.new()
	root_vis.name = "BusVisual"

	var body := MeshInstance3D.new()
	body.name = "Body_Chassis"
	var body_mesh := BoxMesh.new()
	body_mesh.size = Vector3(2.48, 2.98, 12.10)
	body.mesh = body_mesh
	body.position = Vector3(0.0, 2.05, 0.0)
	var body_mat := StandardMaterial3D.new()
	body_mat.resource_name = "livery_body"
	body_mat.albedo_color = Color(0.86, 0.28, 0.14)
	body_mat.roughness = 0.25
	body_mat.metallic = 0.2
	body.material_override = body_mat
	root_vis.add_child(body)

	var wheel_coords: Dictionary = {
		"Wheel_FL": Vector3(-front_half_track, wheel_radius, front_z),
		"Wheel_FR": Vector3(front_half_track, wheel_radius, front_z),
		"Wheel_RL": Vector3(-rear_half_track, wheel_radius, rear_z),
		"Wheel_RR": Vector3(rear_half_track, wheel_radius, rear_z),
	}
	var tire_mat := StandardMaterial3D.new()
	tire_mat.albedo_color = Color(0.11, 0.11, 0.12)
	tire_mat.roughness = 0.86

	for wname: String in wheel_coords.keys():
		var w := MeshInstance3D.new()
		w.name = wname
		var cyl := CylinderMesh.new()
		cyl.top_radius = wheel_radius
		cyl.bottom_radius = wheel_radius
		cyl.height = 0.34 if wname.contains("_F") else 0.54
		w.mesh = cyl
		w.position = wheel_coords[wname] as Vector3
		w.rotation_degrees = Vector3(0.0, 0.0, 90.0)
		w.material_override = tire_mat
		root_vis.add_child(w)

	return root_vis


func _apply_visual_layers(node: Node, inherited_layer: int) -> void:
	if node == null:
		return

	var current_layer: int = inherited_layer
	var nname: String = node.name
	if nname in MIRROR_SURFACE_NAMES:
		current_layer = GameConstants.VISUAL_LAYER_MIRROR_SURFACE
	elif (nname in COCKPIT_LAYER_ROOTS) or nname.begins_with("Btn_"):
		current_layer = GameConstants.VISUAL_LAYER_COCKPIT

	if node is VisualInstance3D:
		(node as VisualInstance3D).layers = current_layer
		if node is GeometryInstance3D and (current_layer & (GameConstants.VISUAL_LAYER_COCKPIT | GameConstants.VISUAL_LAYER_MIRROR_SURFACE)) != 0:
			(node as GeometryInstance3D).cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF

	for child: Node in node.get_children():
		_apply_visual_layers(child, current_layer)


func _setup_contact_shadow_ao() -> void:
	var existing: Node = get_node_or_null("ContactShadowAO")
	if existing != null:
		remove_child(existing)
		existing.free()

	var plane := PlaneMesh.new()
	plane.size = CONTACT_SHADOW_SIZE
	plane.orientation = PlaneMesh.FACE_Y

	var mat := StandardMaterial3D.new()
	mat.resource_name = "bus_contact_ao"
	mat.albedo_color = Color(0.0, 0.0, 0.0, CONTACT_SHADOW_BASE_ALPHA)
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.cull_mode = BaseMaterial3D.CULL_BACK
	mat.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
	mat.no_depth_test = false
	mat.render_priority = 1

	var ao_tex: Texture2D = null
	if ResourceLoader.exists(CONTACT_SHADOW_AO_PATH):
		ao_tex = ResourceLoader.load(CONTACT_SHADOW_AO_PATH, "Texture2D") as Texture2D
	if ao_tex != null:
		mat.albedo_texture = ao_tex
	else:
		push_warning("[BusController] Contact shadow AO texture missing: %s" % CONTACT_SHADOW_AO_PATH)

	plane.material = mat

	var shadow_mesh := MeshInstance3D.new()
	shadow_mesh.name = "ContactShadowAO"
	shadow_mesh.mesh = plane
	shadow_mesh.material_override = mat
	shadow_mesh.position = CONTACT_SHADOW_BASE_POS
	shadow_mesh.layers = GameConstants.VISUAL_LAYER_WORLD
	shadow_mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	shadow_mesh.visible = (ao_tex != null)
	add_child(shadow_mesh)

	_contact_shadow_mesh = shadow_mesh
	_contact_shadow_mat = mat


func _update_contact_shadow_ao(delta: float = 0.016) -> void:
	if _contact_shadow_mesh == null or _contact_shadow_mat == null:
		return
	if _contact_shadow_mat.albedo_texture == null:
		_contact_shadow_mesh.visible = false
		return

	# Uprightness fade: full strength up to 35 deg tilt, fading cleanly to 0 by 60 deg
	var up_y: float = global_basis.y.y
	var upright_factor: float = 1.0
	if up_y < CONTACT_SHADOW_UPRIGHT_FULL_COS:
		upright_factor = smoothstep(CONTACT_SHADOW_UPRIGHT_ZERO_COS, CONTACT_SHADOW_UPRIGHT_FULL_COS, up_y)

	# Ground-hugging height & droop clearance from parent VehiclePhysics wheel compressions
	var avg_comp: float = _static_sag_m
	if wheel_compressions.size() >= WHEEL_COUNT:
		var comp_sum: float = 0.0
		for i: int in range(WHEEL_COUNT):
			comp_sum += wheel_compressions[i]
		avg_comp = comp_sum / float(WHEEL_COUNT)

	var avg_comp_delta: float = avg_comp - _static_sag_m
	var target_y: float = clampf(
		CONTACT_SHADOW_BASE_POS.y + avg_comp_delta * 0.65,
		CONTACT_SHADOW_MIN_Y,
		CONTACT_SHADOW_MAX_Y
	)

	var comp_ratio: float = clampf(avg_comp / maxf(_static_sag_m, 0.05), 0.0, 1.25)
	var clearance_factor: float = smoothstep(0.08, 0.65, comp_ratio)

	# Mild softening at deep night while remaining crisp under canopies, day, sunset & wet tarmac
	var time_factor: float = 0.72 if (_time_of_day_hour >= 19.5 or _time_of_day_hour <= 5.0) else 1.0

	var target_alpha: float = clampf(
		CONTACT_SHADOW_BASE_ALPHA * upright_factor * clearance_factor * time_factor,
		0.0,
		CONTACT_SHADOW_BASE_ALPHA
	)

	var blend: float = 1.0 if delta <= 0.0 else clampf(delta * 14.0, 0.0, 1.0)
	var cur_pos: Vector3 = _contact_shadow_mesh.position
	cur_pos.y = lerpf(cur_pos.y, target_y, blend)
	_contact_shadow_mesh.position = cur_pos

	var cur_col: Color = _contact_shadow_mat.albedo_color
	cur_col.a = lerpf(cur_col.a, target_alpha, blend)
	_contact_shadow_mat.albedo_color = cur_col
	_contact_shadow_mesh.visible = (cur_col.a > 0.015)


func _calibrate_exterior_reflections() -> void:
	if _bus_visual == null:
		return
	var dup_cache: Dictionary = {}
	_calibrate_exterior_reflections_recursive(_bus_visual, dup_cache)
	dup_cache.clear()


func _calibrate_exterior_reflections_recursive(node: Node, dup_cache: Dictionary) -> void:
	if _is_excluded_from_exterior_calibration(node):
		return

	if node is MeshInstance3D:
		var mi: MeshInstance3D = node as MeshInstance3D
		if mi.material_override != null:
			var calibrated_ov: StandardMaterial3D = _get_or_calibrate_exterior_material(mi.material_override, dup_cache)
			if calibrated_ov != null:
				mi.material_override = calibrated_ov
		else:
			var surf_count: int = mi.get_surface_override_material_count()
			for s: int in range(surf_count):
				var mat: Material = mi.get_active_material(s)
				var calibrated: StandardMaterial3D = _get_or_calibrate_exterior_material(mat, dup_cache)
				if calibrated != null:
					mi.set_surface_override_material(s, calibrated)

	for child: Node in node.get_children():
		_calibrate_exterior_reflections_recursive(child, dup_cache)


func _is_excluded_from_exterior_calibration(node: Node) -> bool:
	if node == null:
		return true
	var nname: String = node.name
	if nname in COCKPIT_LAYER_ROOTS:
		return true
	if nname in MIRROR_SURFACE_NAMES:
		return true
	if nname == "SteeringWheel" or nname == MOD_CABIN_NODE_NAME or nname == "Socket_CabinInterior":
		return true
	if nname.begins_with("Dash_") or nname.begins_with("Btn_"):
		return true
	if node is VisualInstance3D:
		var vi_layers: int = (node as VisualInstance3D).layers
		if (vi_layers & GameConstants.VISUAL_LAYER_COCKPIT) != 0 or (vi_layers & GameConstants.VISUAL_LAYER_MIRROR_SURFACE) != 0:
			return true
	return false


func _is_exterior_glass_material_name(mat_lower: String) -> bool:
	if mat_lower.is_empty() or mat_lower.contains("mirror") or mat_lower.contains("cockpit"):
		return false
	return mat_lower.contains("glass") or mat_lower.contains("window") or mat_lower.contains("windshield")


func _get_or_calibrate_exterior_material(mat: Material, dup_cache: Dictionary) -> StandardMaterial3D:
	if not (mat is StandardMaterial3D):
		return null
	var mat_lower: String = mat.resource_name.to_lower()
	var is_livery: bool = (mat_lower == "livery_body")
	var is_tire: bool = (not is_livery) and mat_lower.contains("mat_tire_rubber")
	var is_glass: bool = (not is_livery) and (not is_tire) and _is_exterior_glass_material_name(mat_lower)
	if not is_livery and not is_tire and not is_glass:
		return null

	var src_id: int = mat.get_instance_id()
	if dup_cache.has(src_id):
		return dup_cache[src_id] as StandardMaterial3D

	var dup: StandardMaterial3D = mat.duplicate() as StandardMaterial3D
	if dup == null:
		return null
	dup.resource_name = mat.resource_name
	if is_livery:
		_apply_livery_clearcoat_calibration(dup)
	elif is_tire:
		_apply_tire_rubber_calibration(dup)
	else:
		_apply_exterior_glass_calibration(dup)
	dup_cache[src_id] = dup
	dup_cache[dup.get_instance_id()] = dup
	return dup


func _get_body_ao_texture(existing: Texture2D = null) -> Texture2D:
	if existing != null:
		if _body_ao_tex == null:
			_body_ao_tex = existing
		return existing
	if _body_ao_tex == null:
		if ResourceLoader.exists(SIDECAR_BODY_AO_TEX_PATH):
			_body_ao_tex = ResourceLoader.load(SIDECAR_BODY_AO_TEX_PATH, "Texture2D") as Texture2D
		elif ResourceLoader.exists(BODY_AO_TEX_PATH):
			_body_ao_tex = ResourceLoader.load(BODY_AO_TEX_PATH, "Texture2D") as Texture2D
	return _body_ao_tex


func _get_body_normal_texture(existing: Texture2D = null) -> Texture2D:
	if existing != null:
		if _body_normal_tex == null:
			_body_normal_tex = existing
		return existing
	if _body_normal_tex == null:
		if ResourceLoader.exists(SIDECAR_BODY_NORMAL_TEX_PATH):
			_body_normal_tex = ResourceLoader.load(SIDECAR_BODY_NORMAL_TEX_PATH, "Texture2D") as Texture2D
		elif ResourceLoader.exists(BODY_NORMAL_TEX_PATH):
			_body_normal_tex = ResourceLoader.load(BODY_NORMAL_TEX_PATH, "Texture2D") as Texture2D
	return _body_normal_tex


func _get_cockpit_ao_uv2_texture(existing: Texture2D = null) -> Texture2D:
	if existing != null:
		if _cockpit_ao_uv2_tex == null:
			_cockpit_ao_uv2_tex = existing
		return existing
	if _cockpit_ao_uv2_tex == null:
		if ResourceLoader.exists(SIDECAR_COCKPIT_AO_UV2_TEX_PATH):
			_cockpit_ao_uv2_tex = ResourceLoader.load(SIDECAR_COCKPIT_AO_UV2_TEX_PATH, "Texture2D") as Texture2D
		elif ResourceLoader.exists(COCKPIT_AO_UV2_TEX_PATH):
			_cockpit_ao_uv2_tex = ResourceLoader.load(COCKPIT_AO_UV2_TEX_PATH, "Texture2D") as Texture2D
	return _cockpit_ao_uv2_tex


func _apply_livery_clearcoat_calibration(mat: StandardMaterial3D) -> void:
	if mat == null:
		return
	mat.clearcoat_enabled = true
	mat.clearcoat = 0.72
	mat.clearcoat_roughness = 0.12
	mat.roughness = clampf(mat.roughness, 0.16, 0.24)
	mat.metallic = clampf(mat.metallic, 0.18, 0.28)

	var ao_tex: Texture2D = _get_body_ao_texture(mat.ao_texture)
	if ao_tex != null:
		mat.ao_texture = ao_tex
		mat.ao_enabled = true
		mat.ao_on_uv2 = false
		mat.ao_light_affect = 0.72

	var norm_tex: Texture2D = _get_body_normal_texture(mat.normal_texture)
	if norm_tex != null:
		mat.normal_texture = norm_tex
		mat.normal_enabled = true
		mat.normal_scale = 0.65


func _apply_tire_rubber_calibration(mat: StandardMaterial3D) -> void:
	if mat == null:
		return
	mat.roughness = clampf(mat.roughness, 0.82, 0.90)
	mat.metallic = 0.0
	if mat.normal_texture != null:
		mat.normal_enabled = true


func _calibrate_cockpit_pbr_materials() -> void:
	if _bus_visual == null:
		return
	var dup_cache: Dictionary = {}
	var visited_nodes: Dictionary = {}
	var cockpit_pbr_roots: Array[String] = [
		"Cockpit_Interior",
		"Dash_Trim_Inlay",
		"SteeringWheel",
	]
	for root_name: String in cockpit_pbr_roots:
		var root_node: Node = _bus_visual.find_child(root_name, true, false)
		if root_node != null:
			_calibrate_cockpit_pbr_recursive(root_node, dup_cache, visited_nodes)
	dup_cache.clear()
	visited_nodes.clear()


func _calibrate_cockpit_pbr_recursive(node: Node, dup_cache: Dictionary, visited_nodes: Dictionary) -> void:
	if node == null:
		return
	var nid: int = node.get_instance_id()
	if visited_nodes.has(nid):
		return
	visited_nodes[nid] = true

	if node is MeshInstance3D:
		var mi: MeshInstance3D = node as MeshInstance3D
		if mi.material_override != null:
			var cal_ov: StandardMaterial3D = _get_or_calibrate_cockpit_pbr_material(mi.material_override, dup_cache)
			if cal_ov != null:
				mi.material_override = cal_ov
		else:
			var surf_count: int = mi.get_surface_override_material_count()
			for s: int in range(surf_count):
				var mat: Material = mi.get_active_material(s)
				var cal_mat: StandardMaterial3D = _get_or_calibrate_cockpit_pbr_material(mat, dup_cache)
				if cal_mat != null:
					mi.set_surface_override_material(s, cal_mat)

	for child: Node in node.get_children():
		_calibrate_cockpit_pbr_recursive(child, dup_cache, visited_nodes)


func _is_dual_uv_cockpit_material_name(mat_lower: String) -> bool:
	return (
		mat_lower.contains("mat_interior_dash")
		or mat_lower.contains("mat_dash_trim")
		or mat_lower.contains("mat_swheel_leather")
	)


func _get_or_calibrate_cockpit_pbr_material(mat: Material, dup_cache: Dictionary) -> StandardMaterial3D:
	if not (mat is StandardMaterial3D):
		return null
	var src_std: StandardMaterial3D = mat as StandardMaterial3D
	var mat_lower: String = src_std.resource_name.to_lower()
	if not _is_dual_uv_cockpit_material_name(mat_lower):
		return null

	var src_id: int = src_std.get_instance_id()
	if dup_cache.has(src_id):
		return dup_cache[src_id] as StandardMaterial3D

	var dup: StandardMaterial3D = src_std.duplicate() as StandardMaterial3D
	if dup == null:
		return null
	dup.resource_name = src_std.resource_name
	var ao_tex: Texture2D = _get_cockpit_ao_uv2_texture(dup.ao_texture)
	if ao_tex != null:
		dup.ao_texture = ao_tex
		dup.ao_enabled = true
		dup.ao_on_uv2 = true
		dup.ao_light_affect = 0.82
	if dup.normal_texture != null:
		dup.normal_enabled = true
	dup_cache[src_id] = dup
	dup_cache[dup.get_instance_id()] = dup
	return dup


func _apply_exterior_glass_calibration(mat: StandardMaterial3D) -> void:
	if mat == null:
		return
	mat.roughness = minf(mat.roughness, 0.08)
	mat.metallic_specular = maxf(mat.metallic_specular, 0.65)
	mat.clearcoat_enabled = true
	mat.clearcoat = 0.55
	mat.clearcoat_roughness = 0.06


func _sanitize_surface_materials_subtree(root_node: Node) -> void:
	if _boot_initializing or root_node == null:
		return
	var dup_cache: Dictionary = {}
	_sanitize_surface_materials_recursive(root_node, dup_cache)
	dup_cache.clear()


func _sanitize_surface_materials_recursive(node: Node, dup_cache: Dictionary) -> void:
	if node == null:
		return
	if node is MeshInstance3D:
		var mi: MeshInstance3D = node as MeshInstance3D
		if mi.mesh != null:
			var surf_count: int = mi.mesh.get_surface_count()
			for s: int in range(surf_count):
				var has_col: bool = false
				var has_uv1: bool = true
				var has_uv2: bool = false
				var has_tan: bool = true
				if mi.mesh is ArrayMesh:
					var fmt: int = (mi.mesh as ArrayMesh).surface_get_format(s)
					has_col = (fmt & Mesh.ARRAY_FORMAT_COLOR) != 0
					has_uv1 = (fmt & Mesh.ARRAY_FORMAT_TEX_UV) != 0
					has_uv2 = (fmt & Mesh.ARRAY_FORMAT_TEX_UV2) != 0
					has_tan = (fmt & Mesh.ARRAY_FORMAT_TANGENT) != 0

				var mat: Material = mi.get_active_material(s)
				if mat is StandardMaterial3D:
					var sm: StandardMaterial3D = mat as StandardMaterial3D
					var bad_vcol: bool = sm.vertex_color_use_as_albedo and not has_col
					var bad_ao_uv2: bool = sm.ao_enabled and sm.ao_on_uv2 and not has_uv2
					var bad_ao_uv1: bool = sm.ao_enabled and (not sm.ao_on_uv2 or not has_uv2) and not has_uv1
					var bad_norm: bool = sm.normal_enabled and not has_tan
					var bad_cc: bool = sm.clearcoat_enabled and not has_tan
					var bad_alb_uv1: bool = (sm.albedo_texture != null) and not has_uv1
					var bad_emis_uv1: bool = (sm.emission_enabled and sm.emission_texture != null) and not has_uv1

					if bad_vcol or bad_ao_uv2 or bad_ao_uv1 or bad_norm or bad_cc or bad_alb_uv1 or bad_emis_uv1:
						var attr_mask: int = (1 if has_col else 0) | (2 if has_uv1 else 0) | (4 if has_uv2 else 0) | (8 if has_tan else 0)
						var ckey: String = "%d|%d" % [sm.get_instance_id(), attr_mask]
						var dup: StandardMaterial3D = null
						if dup_cache.has(ckey):
							dup = dup_cache[ckey] as StandardMaterial3D
						else:
							dup = sm.duplicate() as StandardMaterial3D
							if dup != null:
								dup.resource_name = sm.resource_name
								if bad_vcol:
									dup.vertex_color_use_as_albedo = false
								if bad_ao_uv2:
									if has_uv1:
										dup.ao_on_uv2 = false
									else:
										dup.ao_on_uv2 = false
										dup.ao_enabled = false
										dup.ao_texture = null
								if bad_ao_uv1:
									dup.ao_enabled = false
									dup.ao_texture = null
								if bad_norm:
									dup.normal_enabled = false
								if bad_cc:
									dup.clearcoat_enabled = false
								if bad_alb_uv1:
									dup.albedo_texture = null
								if bad_emis_uv1:
									dup.emission_texture = null
								dup_cache[ckey] = dup

						if dup != null:
							if mi.material_override != null and surf_count == 1:
								mi.material_override = dup
							elif mi.material_override != null:
								var prev_ov: Material = mi.material_override
								for ov_idx: int in range(surf_count):
									if mi.get_surface_override_material(ov_idx) == null:
										mi.set_surface_override_material(ov_idx, prev_ov)
								mi.material_override = null
								mi.set_surface_override_material(s, dup)
							else:
								mi.set_surface_override_material(s, dup)

	for child: Node in node.get_children():
		_sanitize_surface_materials_recursive(child, dup_cache)


func _count_material_attribute_mismatches_recursive(node: Node) -> int:
	if node == null:
		return 0
	var mismatch_count: int = 0
	if node is MeshInstance3D:
		var mi: MeshInstance3D = node as MeshInstance3D
		if mi.mesh != null:
			var surf_count: int = mi.mesh.get_surface_count()
			for s: int in range(surf_count):
				var mat: Material = mi.get_active_material(s)
				if mat is StandardMaterial3D:
					var has_col: bool = false
					var has_uv1: bool = true
					var has_uv2: bool = false
					var has_tan: bool = true
					if mi.mesh is ArrayMesh:
						var fmt: int = (mi.mesh as ArrayMesh).surface_get_format(s)
						has_col = (fmt & Mesh.ARRAY_FORMAT_COLOR) != 0
						has_uv1 = (fmt & Mesh.ARRAY_FORMAT_TEX_UV) != 0
						has_uv2 = (fmt & Mesh.ARRAY_FORMAT_TEX_UV2) != 0
						has_tan = (fmt & Mesh.ARRAY_FORMAT_TANGENT) != 0
					var sm: StandardMaterial3D = mat as StandardMaterial3D
					var bad_vcol: bool = sm.vertex_color_use_as_albedo and not has_col
					var bad_ao_uv2: bool = sm.ao_enabled and sm.ao_on_uv2 and not has_uv2
					var bad_ao_uv1: bool = sm.ao_enabled and (not sm.ao_on_uv2 or not has_uv2) and not has_uv1
					var bad_norm: bool = sm.normal_enabled and not has_tan
					var bad_cc: bool = sm.clearcoat_enabled and not has_tan
					var bad_alb_uv1: bool = (sm.albedo_texture != null) and not has_uv1
					var bad_emis_uv1: bool = (sm.emission_enabled and sm.emission_texture != null) and not has_uv1
					if bad_vcol or bad_ao_uv2 or bad_ao_uv1 or bad_norm or bad_cc or bad_alb_uv1 or bad_emis_uv1:
						mismatch_count += 1
	for child: Node in node.get_children():
		mismatch_count += _count_material_attribute_mismatches_recursive(child)
	return mismatch_count


func _setup_headlights() -> void:
	_headlight_l = _create_headlight("Headlight_L", HEADLIGHT_L_POS)
	_headlight_r = _create_headlight("Headlight_R", HEADLIGHT_R_POS)
	add_child(_headlight_l)
	add_child(_headlight_r)
	_update_headlight_nodes()


func _create_headlight(light_name: String, local_pos: Vector3) -> SpotLight3D:
	var spot := SpotLight3D.new()
	spot.name = light_name
	spot.position = local_pos
	spot.light_color = HEADLIGHT_XENON_COLOR
	spot.light_energy = 5.5
	spot.spot_range = 95.0
	spot.spot_angle = 36.0
	spot.spot_angle_attenuation = 0.65
	spot.shadow_enabled = false
	spot.visible = false
	return spot


func _update_headlight_nodes() -> void:
	var lights: Array[SpotLight3D] = [_headlight_l, _headlight_r]
	for spot: SpotLight3D in lights:
		if spot == null:
			continue
		spot.visible = headlights_on
		if high_beam_on:
			spot.spot_range = 150.0
			spot.spot_angle = 44.0
			spot.light_energy = 10.5
			spot.rotation_degrees = Vector3(-1.5, 0.0, 0.0)
		else:
			spot.spot_range = 95.0
			spot.spot_angle = 36.0
			spot.light_energy = 5.5
			spot.rotation_degrees = Vector3(-5.0, 0.0, 0.0)


func _setup_cockpit_button_colliders() -> void:
	_cockpit_button_hitboxes.clear()
	if _bus_visual == null:
		return

	for btn_name: String in COCKPIT_BUTTON_MAP.keys():
		var btn_node: Node3D = _bus_visual.find_child(btn_name, true, false) as Node3D
		if btn_node == null:
			continue

		var action_id: String = str(COCKPIT_BUTTON_MAP[btn_name])
		var box_size := Vector3(0.065, 0.065, 0.065)
		var box_center := Vector3.ZERO

		var mesh_inst: MeshInstance3D = btn_node as MeshInstance3D
		if mesh_inst == null:
			mesh_inst = _find_first_mesh_descendant(btn_node)
		var space_node: Node3D = mesh_inst if mesh_inst != null else btn_node
		if mesh_inst != null and mesh_inst.mesh != null:
			var aabb: AABB = mesh_inst.get_aabb()
			box_center = aabb.get_center()
			box_size = Vector3(
				maxf(aabb.size.x + 0.016, 0.060),
				maxf(aabb.size.y + 0.016, 0.060),
				maxf(aabb.size.z + 0.016, 0.060)
			)

		_cockpit_button_hitboxes.append({
			"node": btn_node,
			"space_node": space_node,
			"action_id": action_id,
			"aabb": AABB(box_center - box_size * 0.5, box_size),
		})


func _ray_segment_intersect_aabb(local_from: Vector3, local_to: Vector3, box: AABB) -> float:
	var d: Vector3 = local_to - local_from
	var bmin: Vector3 = box.position
	var bmax: Vector3 = box.position + box.size
	var t_min: float = 0.0
	var t_max: float = 1.0

	if absf(d.x) < 0.0000001:
		if local_from.x < bmin.x or local_from.x > bmax.x:
			return -1.0
	else:
		var inv_dx: float = 1.0 / d.x
		var t1x: float = (bmin.x - local_from.x) * inv_dx
		var t2x: float = (bmax.x - local_from.x) * inv_dx
		if t1x > t2x:
			var tmpx: float = t1x
			t1x = t2x
			t2x = tmpx
		t_min = maxf(t_min, t1x)
		t_max = minf(t_max, t2x)
		if t_min > t_max:
			return -1.0

	if absf(d.y) < 0.0000001:
		if local_from.y < bmin.y or local_from.y > bmax.y:
			return -1.0
	else:
		var inv_dy: float = 1.0 / d.y
		var t1y: float = (bmin.y - local_from.y) * inv_dy
		var t2y: float = (bmax.y - local_from.y) * inv_dy
		if t1y > t2y:
			var tmpy: float = t1y
			t1y = t2y
			t2y = tmpy
		t_min = maxf(t_min, t1y)
		t_max = minf(t_max, t2y)
		if t_min > t_max:
			return -1.0

	if absf(d.z) < 0.0000001:
		if local_from.z < bmin.z or local_from.z > bmax.z:
			return -1.0
	else:
		var inv_dz: float = 1.0 / d.z
		var t1z: float = (bmin.z - local_from.z) * inv_dz
		var t2z: float = (bmax.z - local_from.z) * inv_dz
		if t1z > t2z:
			var tmpz: float = t1z
			t1z = t2z
			t2z = tmpz
		t_min = maxf(t_min, t1z)
		t_max = minf(t_max, t2z)
		if t_min > t_max:
			return -1.0

	return t_min


func _find_first_mesh_descendant(node: Node) -> MeshInstance3D:
	for child: Node in node.get_children():
		if child is MeshInstance3D:
			return child as MeshInstance3D
		var nested: MeshInstance3D = _find_first_mesh_descendant(child)
		if nested != null:
			return nested
	return null


func _apply_livery_texture_to_subtree(node: Node, tex: Texture2D) -> bool:
	if node == null:
		return false
	var any_applied: bool = false
	if node is MeshInstance3D:
		var mi: MeshInstance3D = node as MeshInstance3D
		var surf_count: int = mi.get_surface_override_material_count()
		for s: int in range(surf_count):
			var mat: Material = mi.get_active_material(s)
			if mat != null and mat.resource_name.to_lower() == "livery_body":
				var dup: StandardMaterial3D = (mat.duplicate() as StandardMaterial3D) if mat is StandardMaterial3D else StandardMaterial3D.new()
				dup.resource_name = "livery_body"
				dup.albedo_texture = tex
				dup.albedo_color = Color.WHITE
				_apply_livery_clearcoat_calibration(dup)
				mi.set_surface_override_material(s, dup)
				any_applied = true
		if not any_applied and mi.material_override != null and mi.material_override.resource_name.to_lower() == "livery_body":
			var dup_ov: StandardMaterial3D = (mi.material_override.duplicate() as StandardMaterial3D) if mi.material_override is StandardMaterial3D else StandardMaterial3D.new()
			dup_ov.resource_name = "livery_body"
			dup_ov.albedo_texture = tex
			dup_ov.albedo_color = Color.WHITE
			_apply_livery_clearcoat_calibration(dup_ov)
			mi.material_override = dup_ov
			any_applied = true

	for child: Node in node.get_children():
		if _apply_livery_texture_to_subtree(child, tex):
			any_applied = true
	return any_applied


func _build_animation_state() -> Dictionary:
	_anim_state["speed_kmh"] = speed_kmh
	_anim_state["rpm"] = rpm
	_anim_state["gear_label"] = gear_label
	_anim_state["gearbox_mode"] = gearbox_mode
	_anim_state["auto_gear"] = auto_gear
	_anim_state["current_gear"] = current_gear
	_anim_state["retarder_level"] = retarder_level
	_anim_state["parking_brake"] = parking_brake
	_anim_state["air_pressure_bar"] = air_pressure_bar
	_anim_state["low_air_warning"] = low_air_warning
	_anim_state["smoothed_steer_input"] = smoothed_steer_input
	_anim_state["throttle_input"] = throttle_input
	_anim_state["brake_input"] = brake_input
	_anim_state["wheel_visual_offsets"] = wheel_visual_offsets
	_anim_state["wheel_spin_angles"] = wheel_spin_angles
	_anim_state["wheel_steer_rad"] = wheel_steer_rad
	_anim_state["headlights_on"] = headlights_on
	_anim_state["high_beam_on"] = high_beam_on
	_anim_state["turn_signal_dir"] = turn_signal_dir
	_anim_state["hazard_on"] = hazard_on
	_anim_state["wiper_level"] = wiper_level
	_anim_state["door_front_open"] = door_front_open
	_anim_state["door_mid_open"] = door_mid_open
	_anim_state["camera_mode"] = _camera_rig.get_camera_mode() if _camera_rig != null else GameConstants.CameraMode.COCKPIT_1P
	return _anim_state


func _connect_event_bus() -> void:
	if _signals_connected:
		return
	var eb: Node = get_node_or_null("/root/EventBus")
	if eb == null:
		return
	if not eb.is_connected("cockpit_button_pressed", Callable(self, "_on_cockpit_button_pressed")):
		eb.connect("cockpit_button_pressed", Callable(self, "_on_cockpit_button_pressed"))
	if not eb.is_connected("bus_customization_changed", Callable(self, "_on_bus_customization_changed")):
		eb.connect("bus_customization_changed", Callable(self, "_on_bus_customization_changed"))
	if not eb.is_connected("sandbox_rescue_requested", Callable(self, "_on_sandbox_rescue_requested")):
		eb.connect("sandbox_rescue_requested", Callable(self, "_on_sandbox_rescue_requested"))
	if not eb.is_connected("settings_changed", Callable(self, "_on_settings_changed")):
		eb.connect("settings_changed", Callable(self, "_on_settings_changed"))
	if not eb.is_connected("time_of_day_changed", Callable(self, "_on_time_of_day_changed")):
		eb.connect("time_of_day_changed", Callable(self, "_on_time_of_day_changed"))
	_signals_connected = true


func _disconnect_event_bus() -> void:
	if not _signals_connected:
		return
	var eb: Node = get_node_or_null("/root/EventBus")
	if eb != null:
		if eb.is_connected("cockpit_button_pressed", Callable(self, "_on_cockpit_button_pressed")):
			eb.disconnect("cockpit_button_pressed", Callable(self, "_on_cockpit_button_pressed"))
		if eb.is_connected("bus_customization_changed", Callable(self, "_on_bus_customization_changed")):
			eb.disconnect("bus_customization_changed", Callable(self, "_on_bus_customization_changed"))
		if eb.is_connected("sandbox_rescue_requested", Callable(self, "_on_sandbox_rescue_requested")):
			eb.disconnect("sandbox_rescue_requested", Callable(self, "_on_sandbox_rescue_requested"))
		if eb.is_connected("settings_changed", Callable(self, "_on_settings_changed")):
			eb.disconnect("settings_changed", Callable(self, "_on_settings_changed"))
		if eb.is_connected("time_of_day_changed", Callable(self, "_on_time_of_day_changed")):
			eb.disconnect("time_of_day_changed", Callable(self, "_on_time_of_day_changed"))
	_signals_connected = false


func _on_cockpit_button_pressed(action_id: String) -> void:
	var key: String = action_id.strip_edges().to_lower()
	match key:
		"headlights", "btn_headlights":
			toggle_headlights()
		"high_beam", "highbeam", "btn_highbeam":
			toggle_high_beam()
		"hazard", "btn_hazard":
			toggle_hazard()
		"wiper", "wipers", "btn_wiper":
			cycle_wipers()
		"door_front", "doorfront", "btn_doorfront":
			toggle_door_front()
		"door_mid", "doormid", "btn_doormid":
			toggle_door_mid()
		"parking_brake", "parkingbrake", "pbrake", "btn_parkingbrake":
			toggle_parking_brake()
		"retarder", "btn_retarder":
			cycle_retarder()
		_:
			pass


func _on_bus_customization_changed(config: Dictionary) -> void:
	apply_modular_config(config)


func _on_sandbox_rescue_requested() -> void:
	rescue_upright()


func _on_settings_changed() -> void:
	var ps: Node = get_node_or_null("/root/ProfileState")
	if ps != null:
		var target_gmode: int = clampi(
			int(ps.get("gearbox_mode")),
			GameConstants.GearboxMode.AUTO,
			GameConstants.GearboxMode.MANUAL
		)
		if target_gmode != gearbox_mode:
			set_gearbox_mode(target_gmode)


func _on_time_of_day_changed(hour_24: float) -> void:
	_time_of_day_hour = hour_24


func _emit_initial_states() -> void:
	_emit_drivetrain_changed()
	_emit_lights_changed()
	_emit_doors_changed()
	if _event_bus != null:
		_event_bus.emit_signal("bus_wipers_changed", wiper_level)
		_event_bus.emit_signal("bus_fuel_changed", fuel_liters, max_fuel_liters)
		if _camera_rig != null:
			_event_bus.emit_signal("bus_camera_mode_changed", _camera_rig.get_camera_mode_id())


func _emit_drivetrain_changed() -> void:
	_last_emitted_gear = current_gear
	_last_emitted_auto_gear = auto_gear
	_last_emitted_gearbox_mode = gearbox_mode
	_last_emitted_air_bar = air_pressure_bar
	if _event_bus != null:
		_event_bus.emit_signal(
			"bus_drivetrain_changed",
			gearbox_mode,
			auto_gear,
			current_gear,
			retarder_level,
			parking_brake,
			air_pressure_bar
		)


func _emit_lights_changed() -> void:
	if _event_bus != null:
		_event_bus.emit_signal("bus_lights_changed", headlights_on, high_beam_on, turn_signal_dir, hazard_on)


func _emit_doors_changed() -> void:
	if _event_bus != null:
		_event_bus.emit_signal("bus_doors_state_changed", door_front_open, door_mid_open)
		_event_bus.emit_signal("bus_doors_changed", door_front_open or door_mid_open)
