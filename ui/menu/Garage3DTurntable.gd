extends RefCounted

# Layer 0 (2.5D Garage Hangar Backdrop & Hanging Emblem) + Layer 1 (Live 3D Coach Turntable)
# Submodule of scenes/MainMenu.gd (ADR-0007 Thin Facade Refactor).
# Preserves MultiMesh seat/curtain batching (< 80 DC), ContactShadowAO grounding, AgX hangar
# lighting, iOS DEVICE_ID_EMULATION drag guard, live door/luggage/lights animations, and 0 leaks.

const _EnvColorLut := preload("res://world/env/EnvColorLut.gd")
const DEFAULT_CONTACT_AO_PATH: String = "res://assets/textures/vehicles/bus_contact_ao.png"
const HERO_YAW_DEG: float = -32.0
const CURBSIDE_DOOR_YAW_DEG: float = 36.0
const FRONT_DOOR_DEFAULT_ANGLE_DEG: float = -118.0
const FRONT_DOOR_DURATION_SEC: float = 1.15
const DOOR_FRONT_ARM_R0: Vector3 = Vector3(0.125, 0.180, -0.450)
const LUGGAGE_DEFAULT_ANGLE_DEG: float = 62.0
const LUGGAGE_DURATION_SEC: float = 0.78
const LUGGAGE_BAY_STAGGER_SEC: float = 0.08
const HAZARD_BLINK_SEC: float = 0.44
const CAM_POS_MENU: Vector3 = Vector3(1.52, 2.50, -16.9)
const CAM_LOOK_MENU: Vector3 = Vector3(1.52, 1.84, 0.0)
const CAM_POS_GARAGE: Vector3 = Vector3(-1.74, 2.46, -17.5)
const CAM_LOOK_GARAGE: Vector3 = Vector3(-1.74, 1.82, 0.0)
const LUGGAGE_NAMES: Array[String] = ["LuggageDoor_L1", "LuggageDoor_L2", "LuggageDoor_L3", "LuggageDoor_R1", "LuggageDoor_R2", "LuggageDoor_R3"]
const LIGHT_GROUP_SPECS: Array = [
	{"names": ["Light_Head_L", "Light_Head_R"], "prefix": "mat_led_white"},
	{"names": ["Light_Brake_L", "Light_Brake_R"], "prefix": "mat_lens_red"},
	{"names": ["Light_Turn_FL", "Light_Turn_FR", "Light_Turn_RL", "Light_Turn_RR"], "prefix": "mat_lens_amber"},
]
const GARAGE_HIDDEN_INTERIOR_NODES: Array[String] = [
	"Btn_DoorFront", "Btn_DoorMid", "Btn_Hazard", "Btn_Headlights", "Btn_HighBeam", "Btn_ParkingBrake",
	"Btn_Retarder", "Btn_Wiper", "Needle_RPM", "Needle_Speed", "Dash_Backlight", "Dash_LCD_Surface",
	"Dash_Trim_Inlay", "GearLever", "ParkingBrakeLever", "Pedal_Brake", "Pedal_Gas", "Stalk_Left",
	"Stalk_Right", "MirrorSurface_L", "MirrorSurface_R", "Cabin_Ceiling_LED", "Cabin_Overhead_Racks", "Cabin_Overhead_TV",
]

# Public showcase state & handles read by MainMenu Thin Facade and GarageCustomizeDrawer
var turntable_yaw_deg: float = HERO_YAW_DEG
var door_front_open: bool = false
var luggage_open: bool = false
var lights_on: bool = true
var hazard_on: bool = false
var in_garage_mode: bool = false
var sub_viewport: SubViewport = null
var default_livery_tex: Texture2D = null
var cabin_multimesh_stats: Dictionary = {}

var _host: Control = null
var _backdrop_rect: TextureRect = null
var _emblem_rect: TextureRect = null
var _backdrop_tex: Texture2D = null
var _emblem_tex: Texture2D = null
var _viewport_container: SubViewportContainer = null
var _world_env: WorldEnvironment = null
var _env_res: Environment = null
var _lut_3d: ImageTexture3D = null
var _garage_sky: Sky = null
var _garage_sky_mat: ProceduralSkyMaterial = null
var _camera: Camera3D = null
var _turntable_pivot: Node3D = null
var _bus_visual: Node3D = null
var _contact_shadow: MeshInstance3D = null
var _contact_shadow_mat: StandardMaterial3D = null
var _contact_ao_tex: Texture2D = null
var _loaded_glb_path: String = ""
var _cabin_multimesh_nodes: Array[MultiMeshInstance3D] = []
var _shared_mats: Dictionary = {}
var _bound_overrides: Array[Dictionary] = []
var _light_groups: Array[Dictionary] = []

var _door_front: Node3D = null
var _door_front_arm: Node3D = null
var _door_front_rest_pos: Vector3 = Vector3.ZERO
var _door_front_rest_basis: Basis = Basis.IDENTITY
var _door_front_arm_rest_basis: Basis = Basis.IDENTITY
var _door_front_open_angle_deg: float = FRONT_DOOR_DEFAULT_ANGLE_DEG
var _door_front_progress: float = 0.0
var _door_front_applied: float = -1.0
var _luggage_nodes: Array[Node3D] = [null, null, null, null, null, null]
var _luggage_rest_basis: Array[Basis] = [Basis.IDENTITY, Basis.IDENTITY, Basis.IDENTITY, Basis.IDENTITY, Basis.IDENTITY, Basis.IDENTITY]
var _luggage_open_angles: PackedFloat32Array = PackedFloat32Array([62.0, 62.0, 62.0, 62.0, 62.0, 62.0])
var _luggage_progress: PackedFloat32Array = PackedFloat32Array([0.0, 0.0, 0.0, 0.0, 0.0, 0.0])
var _luggage_delay: PackedFloat32Array = PackedFloat32Array([0.0, 0.0, 0.0, 0.0, 0.0, 0.0])
var _luggage_applied: PackedFloat32Array = PackedFloat32Array([-1.0, -1.0, -1.0, -1.0, -1.0, -1.0])

var _hazard_timer: float = 0.0
var _hazard_blink_state: bool = false
var _last_light_mask: int = -1
var _drag_area: Control = null
var _turntable_angular_vel: float = 0.0
var _is_dragging: bool = false
var _drag_touch_id: int = -1
var _user_has_dragged: bool = false
var _snapping_yaw: bool = false
var _target_snap_yaw_deg: float = HERO_YAW_DEG
var _idle_sway_time: float = 0.0
var _parallax_x: float = 0.0
var _target_parallax_x: float = 0.0
var _garage_cam_blend: float = 0.0

func build(host: Control, bus_spec: Dictionary) -> void:
	_host = host
	_build_layer0_backdrop()
	_build_layer1_3d_turntable(bus_spec)
	_drag_area = Control.new()
	_drag_area.name = "TurntableDragArea"
	_drag_area.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_drag_area.mouse_filter = Control.MOUSE_FILTER_STOP
	_drag_area.gui_input.connect(_on_drag_area_gui_input)
	_host.add_child(_drag_area)

func load_bus_spec(bus_spec: Dictionary) -> void:
	if _turntable_pivot == null:
		return
	var glb_path: String = str(bus_spec.get("glb_path", GameConstants.DEFAULT_PRIMARY_BUS_GLB)).strip_edges()
	glb_path = glb_path if not glb_path.is_empty() else GameConstants.DEFAULT_PRIMARY_BUS_GLB
	var ao_path: String = str(bus_spec.get("contact_ao_path", DEFAULT_CONTACT_AO_PATH)).strip_edges()
	_update_contact_shadow_tex(ao_path if not ao_path.is_empty() else DEFAULT_CONTACT_AO_PATH)
	if _bus_visual != null and glb_path == _loaded_glb_path:
		return

	_teardown_bus_visual()
	_loaded_glb_path = glb_path
	if ResourceLoader.exists(glb_path):
		var packed: Resource = ResourceLoader.load(glb_path)
		if packed is PackedScene:
			_bus_visual = (packed as PackedScene).instantiate() as Node3D
	if _bus_visual == null:
		_bus_visual = Node3D.new()
	_bus_visual.name = "BusVisual"
	_turntable_pivot.add_child(_bus_visual)

	_optimize_cabin_multimesh(_bus_visual)
	for nm: String in GARAGE_HIDDEN_INTERIOR_NODES:
		var child_n: Node3D = _bus_visual.find_child(nm, true, false) as Node3D
		if child_n != null:
			child_n.visible = false
	_calibrate_bus_materials(_bus_visual)
	_bind_bus_anim_nodes(_bus_visual)
	_door_front_applied = -1.0
	_luggage_applied.fill(-1.0)
	update_lights_dirty(true)

func apply_viewport_quality() -> void:
	if sub_viewport == null:
		return
	var qual: String = ProfileState.graphics_quality if ProfileState != null else "medium"
	var is_mobile: bool = OS.has_feature("mobile")
	sub_viewport.msaa_3d = Viewport.MSAA_DISABLED if qual == "low" else Viewport.MSAA_2X
	sub_viewport.scaling_3d_scale = (0.72 if is_mobile else 0.85) if qual == "low" else (0.85 if is_mobile else 1.0)

func apply_livery_texture(tex: Texture2D) -> bool:
	if tex == null:
		return false
	var liv_mat: StandardMaterial3D = _shared_mats.get("livery_body", null) as StandardMaterial3D
	if liv_mat != null:
		liv_mat.albedo_texture = tex
		liv_mat.cull_mode = BaseMaterial3D.CULL_BACK
	return true

func cancel_active_drag() -> void:
	_is_dragging = false
	_drag_touch_id = -1

func handle_inspect_action(action_id: String) -> void:
	match action_id:
		"toggle_door":
			door_front_open = not door_front_open
			if door_front_open and turntable_yaw_deg < 8.0 and turntable_yaw_deg > -140.0:
				_target_snap_yaw_deg = CURBSIDE_DOOR_YAW_DEG
				_snapping_yaw = true
				_user_has_dragged = true
		"toggle_luggage":
			luggage_open = not luggage_open
			for i: int in range(6):
				_luggage_delay[i] = float(i % 3) * LUGGAGE_BAY_STAGGER_SEC
		"toggle_lights":
			lights_on = not lights_on
			update_lights_dirty(false)
		"toggle_hazard":
			hazard_on = not hazard_on
			_hazard_timer = 0.0
			_hazard_blink_state = hazard_on
			update_lights_dirty(false)
		"reset_angle":
			_target_snap_yaw_deg = HERO_YAW_DEG
			_snapping_yaw = true
			_turntable_angular_vel = 0.0

func tick(dt: float, vp_sz: Vector2, safe_top: float) -> void:
	if _snapping_yaw:
		var diff: float = wrapf(_target_snap_yaw_deg - turntable_yaw_deg, -180.0, 180.0)
		turntable_yaw_deg = wrapf(turntable_yaw_deg + diff * clampf(dt * 8.5, 0.0, 1.0), -180.0, 180.0)
		_turntable_angular_vel = 0.0
		if absf(diff) < 0.15:
			turntable_yaw_deg = _target_snap_yaw_deg
			_snapping_yaw = false
	elif not _is_dragging:
		if absf(_turntable_angular_vel) > 0.05:
			turntable_yaw_deg = wrapf(turntable_yaw_deg + _turntable_angular_vel * dt, -180.0, 180.0)
			_turntable_angular_vel = lerpf(_turntable_angular_vel, 0.0, clampf(dt * 5.2, 0.0, 1.0))
		elif not _user_has_dragged:
			_idle_sway_time += dt
			turntable_yaw_deg = HERO_YAW_DEG + sin(_idle_sway_time * 0.48) * 2.2
	if _turntable_pivot != null:
		_turntable_pivot.rotation_degrees.y = turntable_yaw_deg

	var target_blend: float = 1.0 if in_garage_mode else 0.0
	if not is_equal_approx(_garage_cam_blend, target_blend):
		_garage_cam_blend = move_toward(_garage_cam_blend, target_blend, dt * 3.4)
		update_camera_framing(vp_sz)
	if not _is_dragging:
		_target_parallax_x = lerpf(_target_parallax_x, 0.0, clampf(dt * 2.2, 0.0, 1.0))
	_parallax_x = lerpf(_parallax_x, _target_parallax_x, clampf(dt * 7.5, 0.0, 1.0))
	apply_backdrop_parallax(vp_sz, safe_top)

	_update_front_door_anim(dt)
	_update_luggage_anim(dt)
	if hazard_on:
		_hazard_timer += dt
		if _hazard_timer >= HAZARD_BLINK_SEC:
			_hazard_timer = fposmod(_hazard_timer, HAZARD_BLINK_SEC)
			_hazard_blink_state = not _hazard_blink_state
			update_lights_dirty(false)

func update_camera_framing(vp_sz: Vector2) -> void:
	if _camera == null:
		return
	var sz: Vector2 = vp_sz if (vp_sz.x > 1.0 and vp_sz.y > 1.0) else Vector2(1280.0, 720.0)
	var aspect: float = sz.x / sz.y
	var z_mult: float = clampf(1.66 / maxf(aspect, 0.85), 1.0, 1.48)
	var x_mult: float = clampf(aspect / 1.65, 0.40, 1.05)
	var s: float = _garage_cam_blend * _garage_cam_blend * (3.0 - 2.0 * _garage_cam_blend)
	var bp: Vector3 = CAM_POS_MENU.lerp(CAM_POS_GARAGE, s)
	var bt: Vector3 = CAM_LOOK_MENU.lerp(CAM_LOOK_GARAGE, s)
	_camera.position = Vector3(bp.x * x_mult, bp.y, bp.z * z_mult)
	_camera.look_at(Vector3(bt.x * x_mult, bt.y, bt.z), Vector3.UP)

func apply_backdrop_parallax(vp_sz: Vector2, safe_top: float) -> void:
	var shift: float = clampf(_parallax_x + lerpf(0.0, -14.0, _garage_cam_blend), -22.0, 22.0)
	if _backdrop_rect != null:
		_backdrop_rect.offset_left = -28.0 + shift
		_backdrop_rect.offset_right = 28.0 + shift
		_backdrop_rect.offset_top = -18.0
		_backdrop_rect.offset_bottom = 18.0
	if _emblem_rect != null:
		var sz: Vector2 = vp_sz if vp_sz.x > 1.0 else Vector2(1280.0, 720.0)
		var emb_w: float = clampf(sz.x * 0.27, 250.0, 385.0)
		var cx: float = sz.x * lerpf(0.59, 0.38, _garage_cam_blend) + shift * 0.42
		_emblem_rect.position = Vector2(cx - emb_w * 0.5, safe_top + 76.0)
		_emblem_rect.size = Vector2(emb_w, emb_w * 0.44)

func update_lights_dirty(force: bool = false) -> void:
	var turn_lit: bool = hazard_on and _hazard_blink_state
	var mask: int = (1 if lights_on else 0) | ((1 if turn_lit else 0) << 1)
	if not force and mask == _last_light_mask:
		return
	_last_light_mask = mask
	if _light_groups.size() < 3:
		return
	_set_group_emission(_light_groups[0]["mats"] as Array, lights_on, Color(0.98, 0.98, 1.0, 1.0), 3.4)
	_set_group_emission(_light_groups[1]["mats"] as Array, lights_on, Color(1.0, 0.14, 0.10, 1.0), 1.4)
	_set_group_emission(_light_groups[2]["mats"] as Array, turn_lit, Color(1.0, 0.58, 0.05, 1.0), 4.2)

func cleanup() -> void:
	if _drag_area != null and is_instance_valid(_drag_area) and _drag_area.gui_input.is_connected(_on_drag_area_gui_input):
		_drag_area.gui_input.disconnect(_on_drag_area_gui_input)
	if _viewport_container != null and is_instance_valid(_viewport_container):
		_viewport_container.stretch = false
		for ch: Node in _viewport_container.get_children():
			if ch is TextureRect:
				(ch as TextureRect).texture = null
	if sub_viewport != null and is_instance_valid(sub_viewport):
		sub_viewport.render_target_update_mode = SubViewport.UPDATE_DISABLED
		sub_viewport.msaa_3d = Viewport.MSAA_DISABLED
		sub_viewport.size = Vector2i(2, 2)
	if _camera != null and is_instance_valid(_camera):
		_camera.current = false
	if _world_env != null and is_instance_valid(_world_env):
		_world_env.environment = null
	if _env_res != null:
		_env_res.adjustment_color_correction = null
		_env_res.sky = null
	if _garage_sky != null:
		_garage_sky.sky_material = null
	_lut_3d = null
	_garage_sky = null
	_garage_sky_mat = null
	_env_res = null
	_teardown_bus_visual()
	if _contact_shadow != null and is_instance_valid(_contact_shadow):
		_contact_shadow.material_override = null
		_contact_shadow.mesh = null
	if _contact_shadow_mat != null:
		_clear_material_textures(_contact_shadow_mat)
	for tr: TextureRect in [_backdrop_rect, _emblem_rect]:
		if tr != null and is_instance_valid(tr):
			tr.texture = null
	_contact_shadow_mat = null; _contact_shadow = null; _contact_ao_tex = null
	_backdrop_tex = null; _emblem_tex = null; _backdrop_rect = null; _emblem_rect = null
	_drag_area = null; _turntable_pivot = null; _camera = null; _world_env = null
	sub_viewport = null; _viewport_container = null; _host = null

func _build_layer0_backdrop() -> void:
	var bg_layer: Control = Control.new()
	bg_layer.name = "BackdropLayer"
	bg_layer.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	bg_layer.clip_contents = true
	bg_layer.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_host.add_child(bg_layer)

	_backdrop_rect = TextureRect.new()
	_backdrop_rect.name = "GarageBackdrop"
	_backdrop_rect.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_backdrop_rect.offset_left = -28.0
	_backdrop_rect.offset_top = -18.0
	_backdrop_rect.offset_right = 28.0
	_backdrop_rect.offset_bottom = 18.0
	_backdrop_rect.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_backdrop_rect.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	_backdrop_rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
	if ResourceLoader.exists(GameTheme.TEX_GARAGE_BG_PATH):
		_backdrop_tex = ResourceLoader.load(GameTheme.TEX_GARAGE_BG_PATH, "Texture2D") as Texture2D
		_backdrop_rect.texture = _backdrop_tex
	bg_layer.add_child(_backdrop_rect)

	_emblem_rect = TextureRect.new()
	_emblem_rect.name = "EmblemBanner"
	_emblem_rect.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_emblem_rect.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	_emblem_rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
	if ResourceLoader.exists(GameTheme.TEX_EMBLEM_LOGO_PATH):
		_emblem_tex = ResourceLoader.load(GameTheme.TEX_EMBLEM_LOGO_PATH, "Texture2D") as Texture2D
		_emblem_rect.texture = _emblem_tex
	bg_layer.add_child(_emblem_rect)

func _build_layer1_3d_turntable(bus_spec: Dictionary) -> void:
	_viewport_container = SubViewportContainer.new()
	_viewport_container.name = "ShowcaseViewportContainer"
	_viewport_container.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_viewport_container.stretch = true
	_viewport_container.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_host.add_child(_viewport_container)

	sub_viewport = SubViewport.new()
	sub_viewport.name = "ShowcaseViewport"
	sub_viewport.transparent_bg = true
	sub_viewport.own_world_3d = true
	sub_viewport.handle_input_locally = false
	sub_viewport.positional_shadow_atlas_size = 0
	sub_viewport.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	apply_viewport_quality()
	_viewport_container.add_child(sub_viewport)

	var world_root: Node3D = Node3D.new()
	world_root.name = "GarageWorld3D"
	sub_viewport.add_child(world_root)

	_garage_sky_mat = ProceduralSkyMaterial.new()
	_garage_sky_mat.sky_top_color = Color(0.88, 0.93, 1.0, 1.0)
	_garage_sky_mat.sky_horizon_color = Color(0.62, 0.68, 0.76, 1.0)
	_garage_sky_mat.ground_horizon_color = Color(0.28, 0.27, 0.26, 1.0)
	_garage_sky_mat.ground_bottom_color = Color(0.14, 0.14, 0.15, 1.0)
	_garage_sky_mat.sky_energy_multiplier = 1.05

	_garage_sky = Sky.new()
	_garage_sky.sky_material = _garage_sky_mat
	_garage_sky.process_mode = Sky.PROCESS_MODE_QUALITY

	_lut_3d = _EnvColorLut.create_filmic_toe3_lut_3d()
	_env_res = Environment.new()
	_env_res.background_mode = Environment.BG_CLEAR_COLOR
	_env_res.sky = _garage_sky
	_env_res.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	_env_res.tonemap_mode = Environment.TONE_MAPPER_AGX
	_env_res.tonemap_exposure = 1.00
	_env_res.tonemap_white = 6.5
	_env_res.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	_env_res.ambient_light_energy = 0.35
	_env_res.adjustment_enabled = true
	_env_res.adjustment_contrast = 1.05
	_env_res.adjustment_saturation = 0.99
	_env_res.adjustment_color_correction = _lut_3d
	_env_res.glow_enabled = false
	_env_res.ssao_enabled = false
	_env_res.ssil_enabled = false
	_env_res.sdfgi_enabled = false
	_env_res.volumetric_fog_enabled = false

	_world_env = WorldEnvironment.new()
	_world_env.name = "GarageWorldEnv"
	_world_env.environment = _env_res
	world_root.add_child(_world_env)

	for spec: Array in [
		["KeyLight", Color(1.0, 0.96, 0.90, 1.0), 1.42, Vector3(-36.0, 146.0, 0.0)],
		["FillLight", Color(0.90, 0.95, 1.0, 1.0), 0.44, Vector3(-16.0, -138.0, 0.0)],
		["RimLight", Color(1.0, 0.97, 0.92, 1.0), 0.72, Vector3(-28.0, 22.0, 0.0)],
	]:
		var dl: DirectionalLight3D = DirectionalLight3D.new()
		dl.name = str(spec[0])
		dl.light_color = spec[1] as Color
		dl.light_energy = float(spec[2])
		dl.shadow_enabled = false
		dl.rotation_degrees = spec[3] as Vector3
		world_root.add_child(dl)

	_camera = Camera3D.new()
	_camera.name = "ShowcaseCamera"
	_camera.fov = 34.0
	_camera.near = 0.2
	_camera.far = 80.0
	_camera.current = true
	world_root.add_child(_camera)
	update_camera_framing(_host.get_viewport_rect().size)

	_turntable_pivot = Node3D.new()
	_turntable_pivot.name = "TurntablePivot"
	_turntable_pivot.rotation_degrees = Vector3(0.0, HERO_YAW_DEG, 0.0)
	world_root.add_child(_turntable_pivot)

	var quad: QuadMesh = QuadMesh.new()
	quad.size = Vector2(3.15, 12.85)
	_contact_shadow_mat = StandardMaterial3D.new()
	_contact_shadow_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_contact_shadow_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_contact_shadow_mat.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
	_contact_shadow_mat.cull_mode = BaseMaterial3D.CULL_BACK
	_contact_shadow_mat.render_priority = -1
	_contact_shadow = MeshInstance3D.new()
	_contact_shadow.name = "ContactShadowAO"
	_contact_shadow.mesh = quad
	_contact_shadow.material_override = _contact_shadow_mat
	_contact_shadow.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_contact_shadow.position = Vector3(0.0, 0.02, 0.05)
	_contact_shadow.rotation_degrees = Vector3(-90.0, 0.0, 0.0)
	_turntable_pivot.add_child(_contact_shadow)
	load_bus_spec(bus_spec)

func _update_contact_shadow_tex(ao_path: String) -> void:
	if _contact_shadow_mat == null:
		return
	_contact_ao_tex = ResourceLoader.load(ao_path, "Texture2D") as Texture2D if ResourceLoader.exists(ao_path) else null
	_contact_shadow_mat.albedo_texture = _contact_ao_tex
	_contact_shadow_mat.albedo_color = Color(1.0, 1.0, 1.0, 0.94) if _contact_ao_tex != null else Color(0.04, 0.05, 0.07, 0.50)

func _teardown_bus_visual() -> void:
	for entry: Dictionary in _bound_overrides:
		var mi: MeshInstance3D = entry.get("mi", null) as MeshInstance3D
		if mi != null and is_instance_valid(mi):
			mi.set_surface_override_material(int(entry["surf"]), null)
	_bound_overrides.clear()
	for mv: Variant in _shared_mats.values():
		_clear_material_textures(mv as StandardMaterial3D)
	_shared_mats.clear()
	for grp: Dictionary in _light_groups:
		for lmv: Variant in (grp.get("mats", []) as Array):
			_clear_material_textures(lmv as StandardMaterial3D)
	_light_groups.clear()
	for mmi: MultiMeshInstance3D in _cabin_multimesh_nodes:
		if mmi != null and is_instance_valid(mmi):
			if mmi.multimesh != null:
				mmi.multimesh.instance_count = 0
				mmi.multimesh.mesh = null
			mmi.multimesh = null
	_cabin_multimesh_nodes.clear()
	cabin_multimesh_stats.clear()
	for i: int in range(_luggage_nodes.size()):
		_luggage_nodes[i] = null
	_door_front = null
	_door_front_arm = null
	default_livery_tex = null
	if _bus_visual != null and is_instance_valid(_bus_visual):
		if _bus_visual.get_parent() != null:
			_bus_visual.get_parent().remove_child(_bus_visual)
		_bus_visual.free()
	_bus_visual = null
	_loaded_glb_path = ""


func _clear_material_textures(m: StandardMaterial3D) -> void:
	if m == null:
		return
	m.albedo_texture = null
	m.normal_texture = null
	m.ao_texture = null
	m.roughness_texture = null
	m.metallic_texture = null
	m.emission_texture = null

func _optimize_cabin_multimesh(root_3d: Node3D) -> void:
	var cabin_root: Node3D = root_3d.find_child("Socket_CabinInterior", true, false) as Node3D
	var search_root: Node3D = cabin_root if cabin_root != null else root_3d
	var seats: Array[MeshInstance3D] = []
	var cl: Array[MeshInstance3D] = []
	var cr: Array[MeshInstance3D] = []
	_collect_cabin_meshes(search_root, seats, cl, cr)
	_build_multimesh_batch(search_root, "CabinSeatsMultiMesh", seats)
	_build_multimesh_batch(search_root, "CabinCurtainsLMultiMesh", cl)
	_build_multimesh_batch(search_root, "CabinCurtainsRMultiMesh", cr)
	cabin_multimesh_stats = {"seats_merged": seats.size(), "curtains_l_merged": cl.size(), "curtains_r_merged": cr.size()}

func _collect_cabin_meshes(node: Node, seats: Array[MeshInstance3D], cl: Array[MeshInstance3D], cr: Array[MeshInstance3D]) -> void:
	for child: Node in node.get_children():
		if child is MeshInstance3D:
			var nm: String = child.name
			if (nm.begins_with("Seat_L") or nm.begins_with("Seat_R")) and nm != "Seat_RearBench_5":
				seats.append(child as MeshInstance3D)
			elif nm.begins_with("Cabin_Curtain_L"):
				cl.append(child as MeshInstance3D)
			elif nm.begins_with("Cabin_Curtain_R"):
				cr.append(child as MeshInstance3D)
		_collect_cabin_meshes(child, seats, cl, cr)

func _build_multimesh_batch(parent_root: Node3D, mm_name: String, nodes: Array[MeshInstance3D]) -> void:
	if nodes.is_empty() or nodes[0].mesh == null:
		return
	var mm: MultiMesh = MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = nodes[0].mesh
	mm.instance_count = nodes.size()
	for i: int in range(nodes.size()):
		var xf: Transform3D = nodes[i].transform
		var cur: Node = nodes[i].get_parent()
		while cur != null and cur != parent_root:
			if cur is Node3D:
				xf = (cur as Node3D).transform * xf
			cur = cur.get_parent()
		mm.set_instance_transform(i, xf)
	var mmi: MultiMeshInstance3D = MultiMeshInstance3D.new()
	mmi.name = mm_name
	mmi.multimesh = mm
	mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent_root.add_child(mmi)
	_cabin_multimesh_nodes.append(mmi)
	for n: MeshInstance3D in nodes:
		if n.get_parent() != null:
			n.get_parent().remove_child(n)
		n.free()

func _calibrate_bus_materials(node: Node) -> void:
	if node is MeshInstance3D:
		var mi: MeshInstance3D = node as MeshInstance3D
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		if mi.mesh != null:
			_calibrate_mesh_surfaces(mi, mi.mesh)
	elif node is MultiMeshInstance3D:
		(node as MultiMeshInstance3D).cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	for child: Node in node.get_children():
		_calibrate_bus_materials(child)

func _calibrate_mesh_surfaces(mi: MeshInstance3D, mesh_res: Mesh) -> void:
	for s_idx: int in range(mesh_res.get_surface_count()):
		var mat: Material = mi.get_surface_override_material(s_idx)
		if mat == null:
			mat = mesh_res.surface_get_material(s_idx)
		if not (mat is StandardMaterial3D):
			continue
		var std: StandardMaterial3D = mat as StandardMaterial3D
		var mn: String = std.resource_name.strip_edges()
		var key: String = ""
		for prefix: String in ["livery_body", "mat_glass_windshield", "mat_glass_tinted", "mat_dash_vinyl", "mat_trim_black"]:
			if mn.begins_with(prefix):
				key = prefix
				break
		if key.is_empty():
			continue
		if not _shared_mats.has(key):
			_shared_mats[key] = _make_calibrated_mat(key, std)
			if key == "livery_body":
				default_livery_tex = (_shared_mats[key] as StandardMaterial3D).albedo_texture
		var ov: StandardMaterial3D = _shared_mats[key] as StandardMaterial3D
		var fmt: int = mesh_res.surface_get_format(s_idx)
		if ov.vertex_color_use_as_albedo and (fmt & Mesh.ARRAY_FORMAT_COLOR) == 0:
			ov.vertex_color_use_as_albedo = false
		if ov.ao_enabled and ov.ao_on_uv2 and (fmt & Mesh.ARRAY_FORMAT_TEX_UV2) == 0:
			ov.ao_on_uv2 = false
		if (ov.normal_enabled or ov.clearcoat_enabled) and (fmt & Mesh.ARRAY_FORMAT_TANGENT) == 0:
			ov.normal_enabled = false
			ov.clearcoat_enabled = false
		mi.set_surface_override_material(s_idx, ov)
		_bound_overrides.append({"mi": mi, "surf": s_idx})

func _make_calibrated_mat(key: String, src: StandardMaterial3D) -> StandardMaterial3D:
	var m: StandardMaterial3D = src.duplicate() as StandardMaterial3D
	m.cull_mode = BaseMaterial3D.CULL_BACK
	if key == "livery_body":
		m.resource_name = "livery_body"
		m.metallic = 0.20
		m.roughness = 0.18
		m.metallic_specular = 0.65
		m.clearcoat_enabled = true
		m.clearcoat = 1.0
		m.clearcoat_roughness = 0.04
		m.ao_light_affect = maxf(m.ao_light_affect, 0.78)
	elif key == "mat_glass_windshield" or key == "mat_glass_tinted":
		m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		m.albedo_color = Color(0.05, 0.07, 0.08, 0.19) if key == "mat_glass_windshield" else Color(0.04, 0.06, 0.08, 0.35)
		m.roughness = 0.025
		m.metallic = 0.05
		m.metallic_specular = 0.92
		m.clearcoat_enabled = true
		m.clearcoat = 0.95
		m.clearcoat_roughness = 0.02
	else:
		m.albedo_color = Color(0.25, 0.25, 0.255, 1.0) if key == "mat_dash_vinyl" else Color(0.22, 0.22, 0.225, 1.0)
		m.roughness = 0.74 if key == "mat_dash_vinyl" else 0.72
		m.metallic = 0.0
	return m

func _bind_bus_anim_nodes(root_3d: Node3D) -> void:
	_door_front = root_3d.find_child("Door_Front", true, false) as Node3D
	_door_front_arm = root_3d.find_child("Door_Front_Arm", true, false) as Node3D
	if _door_front != null:
		_door_front_rest_pos = _door_front.position
		_door_front_rest_basis = _door_front.basis
		_door_front_open_angle_deg = _read_extra_float(_door_front, "open_angle_deg", FRONT_DOOR_DEFAULT_ANGLE_DEG)
	if _door_front_arm != null:
		_door_front_arm_rest_basis = _door_front_arm.basis
	for i: int in range(LUGGAGE_NAMES.size()):
		var ln: Node3D = root_3d.find_child(LUGGAGE_NAMES[i], true, false) as Node3D
		_luggage_nodes[i] = ln
		if ln != null:
			_luggage_rest_basis[i] = ln.basis
			_luggage_open_angles[i] = _read_extra_float(ln, "open_angle_deg", LUGGAGE_DEFAULT_ANGLE_DEG)

	_light_groups.clear()
	for spec: Dictionary in LIGHT_GROUP_SPECS:
		var mats: Array[StandardMaterial3D] = []
		var prefix: String = str(spec["prefix"])
		for nm_v: Variant in (spec["names"] as Array):
			var lm: MeshInstance3D = root_3d.find_child(str(nm_v), true, false) as MeshInstance3D
			if lm == null or lm.mesh == null or lm.mesh.get_surface_count() <= 0:
				continue
			var target_s: int = 0
			for s_idx: int in range(lm.mesh.get_surface_count()):
				var sm: Material = lm.mesh.surface_get_material(s_idx)
				if sm != null and sm.resource_name.strip_edges().begins_with(prefix):
					target_s = s_idx
					break
			var src: Material = lm.get_active_material(target_s)
			var dup: StandardMaterial3D = (src as StandardMaterial3D).duplicate() as StandardMaterial3D if src is StandardMaterial3D else StandardMaterial3D.new()
			dup.cull_mode = BaseMaterial3D.CULL_BACK
			dup.emission_enabled = false
			dup.emission_energy_multiplier = 0.0
			lm.set_surface_override_material(target_s, dup)
			_bound_overrides.append({"mi": lm, "surf": target_s})
			mats.append(dup)
		_light_groups.append({"mats": mats})

func _read_extra_float(node: Node, key: String, fallback: float) -> float:
	if node == null:
		return fallback
	var v: Variant = node.get_meta(key) if node.has_meta(key) else null
	if v == null and node.has_meta("extras") and node.get_meta("extras") is Dictionary:
		v = (node.get_meta("extras") as Dictionary).get(key, null)
	return float(v) if (typeof(v) == TYPE_FLOAT or typeof(v) == TYPE_INT) else fallback

func _update_front_door_anim(dt: float) -> void:
	var target: float = 1.0 if door_front_open else 0.0
	if not is_equal_approx(_door_front_progress, target):
		_door_front_progress = move_toward(_door_front_progress, target, dt / FRONT_DOOR_DURATION_SEC)
	if is_equal_approx(_door_front_progress, _door_front_applied):
		return
	_door_front_applied = _door_front_progress
	var sp: float = _door_front_progress * _door_front_progress * (3.0 - 2.0 * _door_front_progress)
	var rot_y: Basis = Basis(Vector3.UP, sp * deg_to_rad(_door_front_open_angle_deg))
	if _door_front_arm != null:
		_door_front_arm.basis = rot_y * _door_front_arm_rest_basis
	if _door_front != null:
		var dr: Vector3 = rot_y * DOOR_FRONT_ARM_R0 - DOOR_FRONT_ARM_R0
		_door_front.position = _door_front_rest_pos + Vector3(dr.x, 0.0, dr.z)
		_door_front.basis = _door_front_rest_basis

func _update_luggage_anim(dt: float) -> void:
	var target: float = 1.0 if luggage_open else 0.0
	for i: int in range(6):
		var ln: Node3D = _luggage_nodes[i]
		if ln == null:
			continue
		if _luggage_delay[i] > 0.0:
			_luggage_delay[i] = maxf(_luggage_delay[i] - dt, 0.0)
			continue
		if not is_equal_approx(_luggage_progress[i], target):
			_luggage_progress[i] = move_toward(_luggage_progress[i], target, dt / LUGGAGE_DURATION_SEC)
		if is_equal_approx(_luggage_progress[i], _luggage_applied[i]):
			continue
		_luggage_applied[i] = _luggage_progress[i]
		var p: float = _luggage_progress[i]
		var ang_rad: float = p * p * (3.0 - 2.0 * p) * deg_to_rad(_luggage_open_angles[i])
		ln.basis = _luggage_rest_basis[i] * Basis(Vector3.BACK, -ang_rad if i < 3 else ang_rad)

func _set_group_emission(mats: Array, is_on: bool, col: Color, energy: float) -> void:
	for mv: Variant in mats:
		var m: StandardMaterial3D = mv as StandardMaterial3D
		if m != null:
			m.emission_enabled = is_on
			m.emission = col
			m.emission_energy_multiplier = energy if is_on else 0.0

func _on_drag_area_gui_input(event: InputEvent) -> void:
	if event is InputEventScreenTouch:
		var st: InputEventScreenTouch = event as InputEventScreenTouch
		if st.pressed and _drag_touch_id == -1:
			_drag_touch_id = st.index
			_is_dragging = true
			_snapping_yaw = false
			_user_has_dragged = true
			_turntable_angular_vel = 0.0
		elif not st.pressed and st.index == _drag_touch_id:
			_drag_touch_id = -1
			_is_dragging = false
	elif event is InputEventScreenDrag:
		var sd: InputEventScreenDrag = event as InputEventScreenDrag
		if sd.index == _drag_touch_id:
			_apply_drag_delta(sd.relative.x)
	elif event.device == InputEvent.DEVICE_ID_EMULATION:
		return
	elif event is InputEventMouseButton:
		var mb: InputEventMouseButton = event as InputEventMouseButton
		if mb.button_index == MOUSE_BUTTON_LEFT:
			_is_dragging = mb.pressed
			if mb.pressed:
				_snapping_yaw = false
				_user_has_dragged = true
				_turntable_angular_vel = 0.0
	elif event is InputEventMouseMotion:
		var mm: InputEventMouseMotion = event as InputEventMouseMotion
		if _is_dragging:
			_apply_drag_delta(mm.relative.x)
		elif _host != null:
			_target_parallax_x = clampf(-((mm.position.x / maxf(_host.get_viewport_rect().size.x, 1.0)) * 2.0 - 1.0) * 9.0, -10.0, 10.0)

func _apply_drag_delta(dx: float) -> void:
	var yaw_step: float = dx * 0.34
	turntable_yaw_deg = wrapf(turntable_yaw_deg + yaw_step, -180.0, 180.0)
	_turntable_angular_vel = clampf(yaw_step * 28.0, -240.0, 240.0)
	_target_parallax_x = clampf(_target_parallax_x - dx * 0.09, -18.0, 18.0)
