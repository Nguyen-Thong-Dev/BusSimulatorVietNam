class_name BusController
extends "res://gameplay/VehiclePhysics.gd"

# Playable 12.2m Vietnamese Sleeper Bus Controller
# Owns GLB visual rig, render layer partitioning, headlights, 3D clickable cockpit buttons,
# CockpitAnimator, CameraRig, custom livery loading, and all EventBus signals.

const CockpitAnimatorScript = preload("res://gameplay/CockpitAnimator.gd")
const CameraRigScript = preload("res://gameplay/CameraRig.gd")

const DEFAULT_GLB_PATH: String = "res://assets/models/buses/vn_sleeper_40.glb"
const TELEMETRY_EMIT_INTERVAL_SEC: float = 0.05
const MAX_LIVERY_DIM: int = 2048
const MAX_LIVERY_BYTES: int = 16 * 1024 * 1024

const HEADLIGHT_L_POS: Vector3 = Vector3(-0.92, 0.95, -6.08)
const HEADLIGHT_R_POS: Vector3 = Vector3(0.92, 0.95, -6.08)
const HEADLIGHT_XENON_COLOR: Color = Color(1.0, 0.96, 0.88)

const COCKPIT_LAYER_ROOTS: Array = [
	"Cockpit_Interior",
	"SteeringWheel",
	"Needle_Speed",
	"Needle_RPM",
	"GearLever",
	"Dash_LCD_Surface",
	"Dash_Backlight",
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
var _custom_livery_tex: ImageTexture = null
var _rescue_transform_provider: Callable = Callable()

# --- Signal Cadence & Change Tracking ---
var _telemetry_accum: float = 0.0
var _last_emitted_gear: int = 1
var _last_emitted_auto_gear: int = GameConstants.AutoGear.DRIVE
var _last_emitted_gearbox_mode: int = GameConstants.GearboxMode.AUTO
var _last_emitted_air_bar: float = AIR_PRESSURE_START_BAR
var _signals_connected: bool = false


func _ready() -> void:
	super._ready()
	_sync_initial_profile_settings()
	_load_bus_visual()
	_apply_visual_layers(_bus_visual, GameConstants.VISUAL_LAYER_WORLD)
	_apply_saved_profile_livery()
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

	_connect_event_bus()
	_emit_initial_states()


func _exit_tree() -> void:
	_disconnect_event_bus()
	_rescue_transform_provider = Callable()
	_custom_livery_tex = null
	_bus_visual = null
	_cockpit_animator = null
	_camera_rig = null
	_headlight_l = null
	_headlight_r = null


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
	if _event_bus != null:
		_event_bus.emit_signal("bus_camera_mode_changed", _camera_rig.get_camera_mode_id())


func add_camera_look_delta(delta_px: Vector2) -> void:
	if _camera_rig != null:
		_camera_rig.add_look_delta(delta_px)


func reset_camera_look() -> void:
	if _camera_rig != null:
		_camera_rig.reset_camera_look()


func try_interact_cockpit_screen_pos(screen_pos: Vector2) -> String:
	if _camera_rig == null:
		return ""
	var cam: Camera3D = _camera_rig.get_main_camera()
	if cam == null:
		return ""
	var world: World3D = get_world_3d()
	if world == null or world.direct_space_state == null:
		return ""

	var ray_from: Vector3 = cam.project_ray_origin(screen_pos)
	var ray_dir: Vector3 = cam.project_ray_normal(screen_pos)
	var ray_to: Vector3 = ray_from + ray_dir * 3.2

	var query := PhysicsRayQueryParameters3D.create(ray_from, ray_to, GameConstants.LAYER_COCKPIT_INTERACT)
	query.collide_with_bodies = true
	query.collide_with_areas = false
	var hit: Dictionary = world.direct_space_state.intersect_ray(query)
	if hit.is_empty():
		return ""

	var collider: Object = hit.get("collider", null)
	if collider == null or not collider.has_meta("cockpit_action_id"):
		return ""

	var action_id: String = str(collider.get_meta("cockpit_action_id"))
	if action_id.is_empty():
		return ""

	# Route through EventBus so both direct 3D clicks and external listeners observe the action cleanly
	if _event_bus != null:
		_event_bus.emit_signal("cockpit_button_pressed", action_id)
	else:
		_on_cockpit_button_pressed(action_id)
	return action_id


func teleport_to_transform(target_transform: Transform3D) -> void:
	reset_physics_state(target_transform)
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
		_custom_livery_tex = new_tex
	return applied


func _apply_saved_profile_livery() -> void:
	var ps: Node = get_node_or_null("/root/ProfileState")
	if ps == null:
		return
	var saved_path: String = str(ps.get("active_livery_path")).strip_edges()
	if not saved_path.is_empty():
		apply_custom_livery(saved_path)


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

	for child: Node in node.get_children():
		_apply_visual_layers(child, current_layer)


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
	if _bus_visual == null:
		return

	for btn_name: String in COCKPIT_BUTTON_MAP.keys():
		var btn_node: Node3D = _bus_visual.find_child(btn_name, true, false) as Node3D
		if btn_node == null:
			continue
		if btn_node.get_node_or_null("ClickCol_" + btn_name) != null:
			continue

		var action_id: String = str(COCKPIT_BUTTON_MAP[btn_name])
		var box_size := Vector3(0.065, 0.065, 0.065)
		var box_center := Vector3.ZERO

		var mesh_inst: MeshInstance3D = btn_node as MeshInstance3D
		if mesh_inst == null:
			mesh_inst = _find_first_mesh_descendant(btn_node)
		if mesh_inst != null and mesh_inst.mesh != null:
			var aabb: AABB = mesh_inst.get_aabb()
			box_center = aabb.get_center()
			box_size = Vector3(
				maxf(aabb.size.x + 0.016, 0.060),
				maxf(aabb.size.y + 0.016, 0.060),
				maxf(aabb.size.z + 0.016, 0.060)
			)

		var static_body := StaticBody3D.new()
		static_body.name = "ClickCol_" + btn_name
		static_body.collision_layer = GameConstants.LAYER_COCKPIT_INTERACT
		static_body.collision_mask = 0
		static_body.set_meta("cockpit_action_id", action_id)
		static_body.set_meta("cockpit_btn_name", btn_name)

		var col := CollisionShape3D.new()
		var shape := BoxShape3D.new()
		shape.size = box_size
		col.shape = shape
		col.position = box_center
		static_body.add_child(col)
		btn_node.add_child(static_body)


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
				mi.set_surface_override_material(s, dup)
				any_applied = true
		if not any_applied and mi.material_override != null and mi.material_override.resource_name.to_lower() == "livery_body":
			var dup_ov: StandardMaterial3D = (mi.material_override.duplicate() as StandardMaterial3D) if mi.material_override is StandardMaterial3D else StandardMaterial3D.new()
			dup_ov.resource_name = "livery_body"
			dup_ov.albedo_texture = tex
			dup_ov.albedo_color = Color.WHITE
			mi.material_override = dup_ov
			any_applied = true

	for child: Node in node.get_children():
		if _apply_livery_texture_to_subtree(child, tex):
			any_applied = true
	return any_applied


func _build_animation_state() -> Dictionary:
	return {
		"speed_kmh": speed_kmh,
		"rpm": rpm,
		"gear_label": gear_label,
		"gearbox_mode": gearbox_mode,
		"auto_gear": auto_gear,
		"current_gear": current_gear,
		"retarder_level": retarder_level,
		"parking_brake": parking_brake,
		"air_pressure_bar": air_pressure_bar,
		"low_air_warning": low_air_warning,
		"smoothed_steer_input": smoothed_steer_input,
		"brake_input": brake_input,
		"wheel_visual_offsets": wheel_visual_offsets,
		"wheel_spin_angles": wheel_spin_angles,
		"wheel_steer_rad": wheel_steer_rad,
		"headlights_on": headlights_on,
		"high_beam_on": high_beam_on,
		"turn_signal_dir": turn_signal_dir,
		"hazard_on": hazard_on,
		"wiper_level": wiper_level,
		"door_front_open": door_front_open,
		"door_mid_open": door_mid_open,
		"camera_mode": _camera_rig.get_camera_mode() if _camera_rig != null else GameConstants.CameraMode.COCKPIT_1P,
	}


func _connect_event_bus() -> void:
	if _signals_connected:
		return
	var eb: Node = get_node_or_null("/root/EventBus")
	if eb == null:
		return
	if not eb.is_connected("cockpit_button_pressed", Callable(self, "_on_cockpit_button_pressed")):
		eb.connect("cockpit_button_pressed", Callable(self, "_on_cockpit_button_pressed"))
	if not eb.is_connected("sandbox_rescue_requested", Callable(self, "_on_sandbox_rescue_requested")):
		eb.connect("sandbox_rescue_requested", Callable(self, "_on_sandbox_rescue_requested"))
	if not eb.is_connected("settings_changed", Callable(self, "_on_settings_changed")):
		eb.connect("settings_changed", Callable(self, "_on_settings_changed"))
	_signals_connected = true


func _disconnect_event_bus() -> void:
	if not _signals_connected:
		return
	var eb: Node = get_node_or_null("/root/EventBus")
	if eb != null:
		if eb.is_connected("cockpit_button_pressed", Callable(self, "_on_cockpit_button_pressed")):
			eb.disconnect("cockpit_button_pressed", Callable(self, "_on_cockpit_button_pressed"))
		if eb.is_connected("sandbox_rescue_requested", Callable(self, "_on_sandbox_rescue_requested")):
			eb.disconnect("sandbox_rescue_requested", Callable(self, "_on_sandbox_rescue_requested"))
		if eb.is_connected("settings_changed", Callable(self, "_on_settings_changed")):
			eb.disconnect("settings_changed", Callable(self, "_on_settings_changed"))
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
