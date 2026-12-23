class_name BusController
extends Node3D

# Flagship Coach Orchestrator (v0.1.14 — vn_bluesky_45 BlueSky 45 Touring)
# Owns VehiclePhysics, BusVisual GLB, MultiMesh 40-Seat + 14-Curtain Cabin Optimizer,
# Single-Pass Visual Layer & Vertex-Attribute Parity Sanitizer, Neutral Cabin PBR Calibration,
# Bus Child ReflectionProbe + ContactShadowAO, 2K BUSSID Livery Swapper,
# 10 Attachment Sockets, Front Swing-Plug Door + 6 Luggage Bays + Kneeling,
# Zero-Node 3D Ray-OBB Cockpit & Exterior Interaction, Headlights, CockpitAnimator & CameraRig.

const TURN_BLINK_INTERVAL_SEC: float = 0.42
const MAX_CUSTOM_LIVERY_BYTES: int = 16777216  # 16 MB hard cap
const MAX_CUSTOM_LIVERY_DIM: int = 2048
const DOOR_SPEED_LOCK_KMH: float = 5.0

const _VehiclePhysicsScript := preload("res://gameplay/VehiclePhysics.gd")
const _CockpitAnimatorScript := preload("res://gameplay/CockpitAnimator.gd")
const _CameraRigScript := preload("res://gameplay/CameraRig.gd")

const COCKPIT_NODE_NAMES: Array[String] = [
	"Cockpit_Interior",
	"Dash_Trim_Inlay",
	"SteeringWheel",
	"Stalk_Left",
	"Stalk_Right",
	"Pedal_Gas",
	"Pedal_Brake",
	"GearLever",
	"ParkingBrakeLever",
	"Needle_Speed",
	"Needle_RPM",
	"Dash_LCD_Surface",
	"Dash_Backlight",
	"Btn_Headlights",
	"Btn_HighBeam",
	"Btn_Hazard",
	"Btn_Wiper",
	"Btn_DoorFront",
	"Btn_DoorMid",
	"Btn_ParkingBrake",
	"Btn_Retarder",
	"Seat_Driver",
]

const REQUIRED_SOCKETS: Array[String] = [
	"Socket_Emblem_Front",
	"Socket_Emblem_Rear",
	"Socket_CabinInterior",
	"Socket_Grille",
	"Socket_SunVisor",
	"Socket_LedBoard",
	"Socket_PlateFront",
	"Socket_PlateRear",
	"Socket_Mirrors",
	"Socket_RoofAC",
]

const COCKPIT_BTN_NAMES: Array[String] = [
	"Btn_Headlights",
	"Btn_HighBeam",
	"Btn_Hazard",
	"Btn_Wiper",
	"Btn_DoorFront",
	"Btn_DoorMid",
	"Btn_ParkingBrake",
	"Btn_Retarder",
]

const COCKPIT_BTN_ACTIONS: Array[String] = [
	"headlights",
	"high_beam",
	"hazard",
	"wiper",
	"door_front",
	"luggage_all",
	"parking_brake",
	"retarder",
]

const LUGGAGE_DOOR_NAMES: Array[String] = [
	"LuggageDoor_L1",
	"LuggageDoor_L2",
	"LuggageDoor_L3",
	"LuggageDoor_R1",
	"LuggageDoor_R2",
	"LuggageDoor_R3",
]

const REAR_BENCH_SEAT_XS: Array[float] = [-0.92, -0.46, 0.0, 0.46, 0.92]
const REAR_BENCH_SEAT_Y: float = 1.44
const REAR_BENCH_SEAT_Z: float = 5.06

var _bus_id: String = GameConstants.DEFAULT_PRIMARY_BUS_ID
var _bus_data: Dictionary = {}
var _last_profile_pax: int = -1
var _last_profile_luggage: float = -1.0
var _last_profile_fuel_ratio: float = -1.0
var _physics: _VehiclePhysicsScript = null
var _bus_visual: Node3D = null
var _cockpit_animator: _CockpitAnimatorScript = null
var _camera_rig: _CameraRigScript = null
var _contact_shadow: MeshInstance3D = null
var _contact_shadow_mat: StandardMaterial3D = null
var _reflection_probe: ReflectionProbe = null
var _headlight_l: SpotLight3D = null
var _headlight_r: SpotLight3D = null

var _sockets: Dictionary = {}
var _cabin_socket: Node3D = null
var _passenger_seat_anchors: Array[Transform3D] = []
var _cabin_multimesh_stats: Dictionary = {}

# Livery PBR preservation & shared material calibration (v0.1.14 Neutral Cabin PBR)
var _shared_livery_material: StandardMaterial3D = null
var _shared_trim_black_mat: StandardMaterial3D = null
var _shared_dash_vinyl_mat: StandardMaterial3D = null
var _shared_dash_trim_mat: StandardMaterial3D = null
var _shared_glass_windshield_mat: StandardMaterial3D = null
var _shared_glass_tinted_mat: StandardMaterial3D = null
var _procedural_cabin_grain_normal: NoiseTexture2D = null
var _livery_bound_meshes: Array[MeshInstance3D] = []
var _livery_bound_surfaces: PackedInt32Array = PackedInt32Array()
var _calibrated_override_meshes: Array[MeshInstance3D] = []
var _calibrated_override_surfaces: PackedInt32Array = PackedInt32Array()
var _default_livery_texture: Texture2D = null
var _custom_livery_texture: ImageTexture = null
var _active_livery_path: String = GameConstants.DEFAULT_LIVERY_PATH

# Zero-node Ray-OBB interactive caches
var _cockpit_btn_nodes: Array[Node3D] = []
var _cockpit_btn_aabbs: Array[AABB] = []
var _exterior_door_nodes: Array[Node3D] = []
var _exterior_door_aabbs: Array[AABB] = []
var _exterior_door_ids: PackedStringArray = PackedStringArray()

# Door, Luggage, Kneeling, Lights, Wipers & Horn State
var _front_door_open: bool = false
var _luggage_mode: int = GameConstants.LuggageDoorMode.CLOSED
var _luggage_door_states: Array[bool] = [false, false, false, false, false, false]
var _auto_kneel_active: bool = false
var _last_reported_kneeling: bool = false

var _headlights_on: bool = false
var _high_beam_on: bool = false
var _turn_dir: int = 0
var _hazard_on: bool = false
var _blink_timer: float = 0.0
var _blink_on: bool = false
var _wiper_level: int = 0
var _horn_active: bool = false
var _signals_connected: bool = false


func _init() -> void:
	process_mode = Node.PROCESS_MODE_PAUSABLE


func _ready() -> void:
	_connect_signals()


func _exit_tree() -> void:
	_disconnect_signals()
	_clear_livery_bindings()
	if _procedural_cabin_grain_normal != null:
		_procedural_cabin_grain_normal.noise = null
		_procedural_cabin_grain_normal = null
	_custom_livery_texture = null
	_default_livery_texture = null
	_shared_livery_material = null
	_shared_trim_black_mat = null
	_shared_dash_vinyl_mat = null
	_shared_dash_trim_mat = null
	_shared_glass_windshield_mat = null
	_shared_glass_tinted_mat = null
	if _contact_shadow_mat != null:
		_contact_shadow_mat.albedo_texture = null
	_contact_shadow_mat = null
	_contact_shadow = null
	if _reflection_probe != null and is_instance_valid(_reflection_probe):
		_reflection_probe.visible = false
	_reflection_probe = null
	_headlight_l = null
	_headlight_r = null
	_sockets.clear()
	_cabin_socket = null
	_passenger_seat_anchors.clear()
	_cabin_multimesh_stats.clear()
	_cockpit_btn_nodes.clear()
	_cockpit_btn_aabbs.clear()
	_exterior_door_nodes.clear()
	_exterior_door_aabbs.clear()
	_exterior_door_ids.clear()
	_bus_visual = null
	_cockpit_animator = null
	_camera_rig = null
	_physics = null


func _connect_signals() -> void:
	if _signals_connected or EventBus == null:
		return
	if not EventBus.settings_changed.is_connected(_on_settings_changed):
		EventBus.settings_changed.connect(_on_settings_changed)
	if not EventBus.weather_changed.is_connected(_on_weather_changed):
		EventBus.weather_changed.connect(_on_weather_changed)
	if not EventBus.bus_camera_mode_changed.is_connected(_on_bus_camera_mode_changed):
		EventBus.bus_camera_mode_changed.connect(_on_bus_camera_mode_changed)
	_signals_connected = true


func _disconnect_signals() -> void:
	if not _signals_connected or EventBus == null:
		return
	if EventBus.settings_changed.is_connected(_on_settings_changed):
		EventBus.settings_changed.disconnect(_on_settings_changed)
	if EventBus.weather_changed.is_connected(_on_weather_changed):
		EventBus.weather_changed.disconnect(_on_weather_changed)
	if EventBus.bus_camera_mode_changed.is_connected(_on_bus_camera_mode_changed):
		EventBus.bus_camera_mode_changed.disconnect(_on_bus_camera_mode_changed)
	_signals_connected = false


# ---------------------------------------------------------------------------
# Bus Boot, MultiMesh Optimization, Visual Calibration & Asset Binding
# ---------------------------------------------------------------------------
func initialize_bus(bus_id: String = "") -> bool:
	_connect_signals()
	var req_id: String = bus_id.strip_edges()
	if req_id.is_empty():
		req_id = ProfileState.active_bus_id if ProfileState != null else GameConstants.DEFAULT_PRIMARY_BUS_ID
	if req_id.is_empty():
		req_id = GameConstants.DEFAULT_PRIMARY_BUS_ID

	var data: Dictionary = {}
	if DataCatalog != null:
		data = DataCatalog.get_bus_by_id(req_id)
		if data.is_empty():
			data = DataCatalog.get_default_bus()
	if data.is_empty():
		data = _load_fallback_bus_data(req_id)

	_bus_data = data
	_bus_id = str(data.get("id", GameConstants.DEFAULT_PRIMARY_BUS_ID))

	_ensure_subsystems()
	_physics.configure_from_bus_data(_bus_data)
	_load_bus_visual_glb()
	_optimize_cabin_multimesh()
	_calibrate_visual_and_sanitize_materials()
	_register_sockets()
	_cache_interactive_obb_targets()
	_setup_bus_reflection_probe()
	_setup_contact_shadow_ao()
	_setup_headlight_spotlights()

	_cockpit_animator.bind_bus_nodes(_bus_visual, _physics, _bus_data)
	_camera_rig.setup(_physics, _bus_visual, _bus_data)

	apply_profile_settings()

	var initial_livery: String = str(_bus_data.get("default_livery_path", GameConstants.DEFAULT_LIVERY_PATH))
	if ProfileState != null and not ProfileState.active_livery_path.strip_edges().is_empty():
		initial_livery = ProfileState.active_livery_path.strip_edges()
	if not apply_custom_livery(initial_livery):
		var default_livery: String = str(_bus_data.get("default_livery_path", GameConstants.DEFAULT_LIVERY_PATH))
		if initial_livery != default_livery:
			apply_custom_livery(default_livery)

	_update_cabin_visibility_for_camera(_camera_rig.get_camera_mode())
	_sync_headlights_to_spotlights()
	_sync_animator_button_states()

	if EventBus != null:
		EventBus.bus_specs_updated.emit(get_specs_summary())
		EventBus.bus_lights_changed.emit(_headlights_on, _high_beam_on, _turn_dir, _hazard_on)
		EventBus.bus_wipers_changed.emit(_wiper_level)
		EventBus.bus_doors_changed.emit(_front_door_open)
		EventBus.bus_doors_state_changed.emit(_front_door_open, is_any_luggage_door_open())
		EventBus.bus_luggage_doors_changed.emit(_luggage_mode_to_id(_luggage_mode), _luggage_door_states.duplicate())
		EventBus.bus_kneeling_changed.emit(false, 0.0)

	return _bus_visual != null


func _ensure_subsystems() -> void:
	_physics = get_node_or_null("VehiclePhysics") as _VehiclePhysicsScript
	if _physics == null:
		_physics = _VehiclePhysicsScript.new()
		_physics.name = "VehiclePhysics"
		add_child(_physics)

	_cockpit_animator = get_node_or_null("CockpitAnimator") as _CockpitAnimatorScript
	if _cockpit_animator == null:
		_cockpit_animator = _CockpitAnimatorScript.new()
		_cockpit_animator.name = "CockpitAnimator"
		add_child(_cockpit_animator)

	_camera_rig = get_node_or_null("CameraRig") as _CameraRigScript
	if _camera_rig == null:
		_camera_rig = _CameraRigScript.new()
		_camera_rig.name = "CameraRig"
		add_child(_camera_rig)


func _load_bus_visual_glb() -> void:
	_clear_livery_bindings()
	if _bus_visual != null and is_instance_valid(_bus_visual):
		var p: Node = _bus_visual.get_parent()
		if p != null:
			p.remove_child(_bus_visual)
		_bus_visual.free()
		_bus_visual = null

	var glb_path: String = str(_bus_data.get("glb_path", GameConstants.DEFAULT_PRIMARY_BUS_GLB))
	if ResourceLoader.exists(glb_path):
		var packed: Resource = ResourceLoader.load(glb_path)
		if packed is PackedScene:
			var inst: Node = (packed as PackedScene).instantiate()
			if inst is Node3D:
				_bus_visual = inst as Node3D
	if _bus_visual == null:
		push_warning("[BusController] GLB asset missing or failed to load: %s" % glb_path)
		_bus_visual = Node3D.new()
	_bus_visual.name = "BusVisual"
	_physics.add_child(_bus_visual)


func _optimize_cabin_multimesh() -> void:
	_passenger_seat_anchors.clear()
	_cabin_multimesh_stats = {
		"seats_merged": 0,
		"curtains_l_merged": 0,
		"curtains_r_merged": 0,
		"seat_anchors": 0,
		"draw_calls_before": 0,
		"draw_calls_after": 0,
	}
	if _bus_visual == null:
		return

	_cabin_socket = _bus_visual.find_child("Socket_CabinInterior", true, false) as Node3D
	var search_root: Node3D = _cabin_socket if _cabin_socket != null else _bus_visual

	var seat_nodes: Array[MeshInstance3D] = []
	var curt_l_nodes: Array[MeshInstance3D] = []
	var curt_r_nodes: Array[MeshInstance3D] = []
	_collect_cabin_instanced_meshes(search_root, seat_nodes, curt_l_nodes, curt_r_nodes)

	seat_nodes.sort_custom(func(a: MeshInstance3D, b: MeshInstance3D) -> bool: return a.name < b.name)
	curt_l_nodes.sort_custom(func(a: MeshInstance3D, b: MeshInstance3D) -> bool: return a.name < b.name)
	curt_r_nodes.sort_custom(func(a: MeshInstance3D, b: MeshInstance3D) -> bool: return a.name < b.name)

	# Record all 40 individual passenger seat transforms + 5 derived Rear Bench anchors = 45 total
	for sn: MeshInstance3D in seat_nodes:
		_passenger_seat_anchors.append(_compute_transform_in_ancestor(sn, _bus_visual))
	for x_seat: float in REAR_BENCH_SEAT_XS:
		_passenger_seat_anchors.append(Transform3D(Basis.IDENTITY, Vector3(x_seat, REAR_BENCH_SEAT_Y, REAR_BENCH_SEAT_Z)))

	var dc_before: int = 0
	var dc_after: int = 0

	if not seat_nodes.is_empty():
		var seat_surfs: int = seat_nodes[0].mesh.get_surface_count() if seat_nodes[0].mesh != null else 1
		dc_before += seat_nodes.size() * seat_surfs
		if _build_multimesh_from_nodes(search_root, "CabinSeatsMultiMesh", seat_nodes):
			dc_after += seat_surfs

	if not curt_l_nodes.is_empty():
		var cl_surfs: int = curt_l_nodes[0].mesh.get_surface_count() if curt_l_nodes[0].mesh != null else 1
		dc_before += curt_l_nodes.size() * cl_surfs
		if _build_multimesh_from_nodes(search_root, "CabinCurtainsLMultiMesh", curt_l_nodes):
			dc_after += cl_surfs

	if not curt_r_nodes.is_empty():
		var cr_surfs: int = curt_r_nodes[0].mesh.get_surface_count() if curt_r_nodes[0].mesh != null else 1
		dc_before += curt_r_nodes.size() * cr_surfs
		if _build_multimesh_from_nodes(search_root, "CabinCurtainsRMultiMesh", curt_r_nodes):
			dc_after += cr_surfs

	_cabin_multimesh_stats = {
		"seats_merged": seat_nodes.size(),
		"curtains_l_merged": curt_l_nodes.size(),
		"curtains_r_merged": curt_r_nodes.size(),
		"seat_anchors": _passenger_seat_anchors.size(),
		"draw_calls_before": dc_before,
		"draw_calls_after": dc_after,
	}


func _collect_cabin_instanced_meshes(
	node: Node,
	seat_nodes: Array[MeshInstance3D],
	curt_l_nodes: Array[MeshInstance3D],
	curt_r_nodes: Array[MeshInstance3D]
) -> void:
	for child: Node in node.get_children():
		if child is MeshInstance3D:
			var nm: String = child.name
			if (nm.begins_with("Seat_L") or nm.begins_with("Seat_R")) and nm != "Seat_RearBench_5":
				seat_nodes.append(child as MeshInstance3D)
			elif nm.begins_with("Cabin_Curtain_L"):
				curt_l_nodes.append(child as MeshInstance3D)
			elif nm.begins_with("Cabin_Curtain_R"):
				curt_r_nodes.append(child as MeshInstance3D)
		_collect_cabin_instanced_meshes(child, seat_nodes, curt_l_nodes, curt_r_nodes)


func _build_multimesh_from_nodes(parent_root: Node3D, mm_name: String, nodes: Array[MeshInstance3D]) -> bool:
	if nodes.is_empty() or nodes[0].mesh == null:
		return false
	var shared_mesh: Mesh = nodes[0].mesh
	var base_aabb: AABB = shared_mesh.get_aabb()
	var count: int = nodes.size()

	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = shared_mesh
	mm.instance_count = count

	var combined_aabb := AABB()
	var has_aabb: bool = false
	for i: int in range(count):
		var xf_rel: Transform3D = _compute_transform_in_ancestor(nodes[i], parent_root)
		mm.set_instance_transform(i, xf_rel)
		var inst_aabb: AABB = _transform_aabb(base_aabb, xf_rel)
		if not has_aabb:
			combined_aabb = inst_aabb
			has_aabb = true
		else:
			combined_aabb = combined_aabb.merge(inst_aabb)

	var mmi := MultiMeshInstance3D.new()
	mmi.name = mm_name
	mmi.multimesh = mm
	mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mmi.layers = GameConstants.VISUAL_LAYER_WORLD
	if has_aabb:
		mmi.custom_aabb = combined_aabb
	parent_root.add_child(mmi)

	# Immediately detach and free the individual source MeshInstance3D nodes (0 orphans)
	for n: MeshInstance3D in nodes:
		var p: Node = n.get_parent()
		if p != null:
			p.remove_child(n)
		n.free()
	return true


func _calibrate_visual_and_sanitize_materials() -> void:
	if _bus_visual == null:
		return
	_clear_livery_bindings()
	var cockpit_set: Dictionary = {}
	for cn: String in COCKPIT_NODE_NAMES:
		cockpit_set[cn] = true
	_calibrate_recursive(_bus_visual, false, false, cockpit_set)


func _calibrate_recursive(node: Node, under_cockpit: bool, under_cabin: bool, cockpit_set: Dictionary) -> void:
	var nm: String = node.name
	var is_cockpit: bool = under_cockpit or cockpit_set.has(nm)
	var is_cabin: bool = under_cabin or (nm == "Socket_CabinInterior")
	var is_mirror: bool = (nm == "MirrorSurface_L" or nm == "MirrorSurface_R")

	if node is MeshInstance3D:
		var mi: MeshInstance3D = node as MeshInstance3D
		if is_mirror:
			mi.layers = GameConstants.VISUAL_LAYER_MIRROR_SURFACE
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		elif is_cockpit:
			mi.layers = GameConstants.VISUAL_LAYER_COCKPIT
			if nm == "SteeringWheel":
				mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
			else:
				mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		elif is_cabin:
			mi.layers = GameConstants.VISUAL_LAYER_WORLD
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		else:
			mi.layers = GameConstants.VISUAL_LAYER_WORLD
			if nm == "Glass_Exterior" or nm.begins_with("Light_"):
				mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF

		if mi.mesh != null:
			_bind_livery_and_sanitize_mesh(mi, mi.mesh)
	elif node is MultiMeshInstance3D:
		var mmi: MultiMeshInstance3D = node as MultiMeshInstance3D
		mmi.layers = GameConstants.VISUAL_LAYER_WORLD
		mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		if mmi.multimesh != null and mmi.multimesh.mesh != null:
			_sanitize_mesh_resource_materials(mmi.multimesh.mesh)

	for child: Node in node.get_children():
		_calibrate_recursive(child, is_cockpit, is_cabin, cockpit_set)


func _get_or_create_cabin_grain_normal() -> NoiseTexture2D:
	if _procedural_cabin_grain_normal != null:
		return _procedural_cabin_grain_normal
	var fnl := FastNoiseLite.new()
	fnl.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
	fnl.frequency = 0.12
	fnl.fractal_octaves = 3
	var tex := NoiseTexture2D.new()
	tex.width = 256
	tex.height = 256
	tex.seamless = true
	tex.as_normal_map = true
	tex.bump_strength = 4.0
	tex.noise = fnl
	_procedural_cabin_grain_normal = tex
	return _procedural_cabin_grain_normal


func _bind_livery_and_sanitize_mesh(mi: MeshInstance3D, mesh_res: Mesh) -> void:
	var surf_count: int = mesh_res.get_surface_count()
	for s_idx: int in range(surf_count):
		var mat: Material = mi.get_surface_override_material(s_idx)
		if mat == null:
			mat = mesh_res.surface_get_material(s_idx)
		if mat == null:
			continue

		if mat is StandardMaterial3D:
			var std: StandardMaterial3D = mat as StandardMaterial3D
			var mat_name: String = std.resource_name.strip_edges()
			var fmt: int = mesh_res.surface_get_format(s_idx)
			if mat_name == "livery_body" or mat_name.begins_with("livery_body"):
				if _shared_livery_material == null:
					_shared_livery_material = std.duplicate() as StandardMaterial3D
					_shared_livery_material.resource_name = "livery_body"
					_shared_livery_material.cull_mode = BaseMaterial3D.CULL_BACK
					_shared_livery_material.metallic = 0.18
					_shared_livery_material.roughness = 0.22
					_shared_livery_material.metallic_specular = 0.50
					_shared_livery_material.clearcoat_enabled = true
					_shared_livery_material.clearcoat = 1.0
					_shared_livery_material.clearcoat_roughness = 0.06
					_shared_livery_material.ao_light_affect = maxf(_shared_livery_material.ao_light_affect, 0.72)
					_default_livery_texture = _shared_livery_material.albedo_texture
				_sanitize_single_material(_shared_livery_material, fmt)
				mi.set_surface_override_material(s_idx, _shared_livery_material)
				_livery_bound_meshes.append(mi)
				_livery_bound_surfaces.append(s_idx)
				continue

			if mat_name == "mat_glass_windshield" or mat_name.begins_with("mat_glass_windshield"):
				if _shared_glass_windshield_mat == null:
					_shared_glass_windshield_mat = std.duplicate() as StandardMaterial3D
					_shared_glass_windshield_mat.resource_name = "mat_glass_windshield"
					_shared_glass_windshield_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
					_shared_glass_windshield_mat.albedo_color = Color(0.08, 0.09, 0.10, 0.14)
					_shared_glass_windshield_mat.roughness = 0.04
					_shared_glass_windshield_mat.metallic = 0.04
					_shared_glass_windshield_mat.metallic_specular = 0.85
					_shared_glass_windshield_mat.clearcoat_enabled = true
					_shared_glass_windshield_mat.clearcoat = 0.80
					_shared_glass_windshield_mat.clearcoat_roughness = 0.04
					_shared_glass_windshield_mat.cull_mode = BaseMaterial3D.CULL_BACK
				_sanitize_single_material(_shared_glass_windshield_mat, fmt)
				mi.set_surface_override_material(s_idx, _shared_glass_windshield_mat)
				_calibrated_override_meshes.append(mi)
				_calibrated_override_surfaces.append(s_idx)
				continue

			if mat_name == "mat_glass_tinted" or mat_name.begins_with("mat_glass_tinted"):
				if _shared_glass_tinted_mat == null:
					_shared_glass_tinted_mat = std.duplicate() as StandardMaterial3D
					_shared_glass_tinted_mat.resource_name = "mat_glass_tinted"
					_shared_glass_tinted_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
					_shared_glass_tinted_mat.albedo_color = Color(0.06, 0.08, 0.09, 0.32)
					_shared_glass_tinted_mat.roughness = 0.04
					_shared_glass_tinted_mat.metallic = 0.04
					_shared_glass_tinted_mat.metallic_specular = 0.85
					_shared_glass_tinted_mat.clearcoat_enabled = true
					_shared_glass_tinted_mat.clearcoat = 0.80
					_shared_glass_tinted_mat.clearcoat_roughness = 0.04
					_shared_glass_tinted_mat.cull_mode = BaseMaterial3D.CULL_BACK
				_sanitize_single_material(_shared_glass_tinted_mat, fmt)
				mi.set_surface_override_material(s_idx, _shared_glass_tinted_mat)
				_calibrated_override_meshes.append(mi)
				_calibrated_override_surfaces.append(s_idx)
				continue

			if mat_name == "mat_trim_black" or mat_name.begins_with("mat_trim_black"):
				if _shared_trim_black_mat == null:
					_shared_trim_black_mat = std.duplicate() as StandardMaterial3D
					_shared_trim_black_mat.resource_name = "mat_trim_black"
					_shared_trim_black_mat.cull_mode = BaseMaterial3D.CULL_BACK
					_shared_trim_black_mat.albedo_color = Color(0.22, 0.22, 0.225, 1.0)
					_shared_trim_black_mat.roughness = 0.72
					_shared_trim_black_mat.metallic = 0.0
					_shared_trim_black_mat.metallic_specular = 0.28
					_shared_trim_black_mat.normal_enabled = true
					_shared_trim_black_mat.normal_texture = _get_or_create_cabin_grain_normal()
					_shared_trim_black_mat.normal_scale = 0.38
					_shared_trim_black_mat.uv1_scale = Vector3(12.0, 12.0, 12.0)
				_sanitize_single_material(_shared_trim_black_mat, fmt)
				mi.set_surface_override_material(s_idx, _shared_trim_black_mat)
				_calibrated_override_meshes.append(mi)
				_calibrated_override_surfaces.append(s_idx)
				continue

			if mat_name == "mat_dash_vinyl" or mat_name.begins_with("mat_dash_vinyl"):
				if _shared_dash_vinyl_mat == null:
					_shared_dash_vinyl_mat = std.duplicate() as StandardMaterial3D
					_shared_dash_vinyl_mat.resource_name = "mat_dash_vinyl"
					_shared_dash_vinyl_mat.cull_mode = BaseMaterial3D.CULL_BACK
					_shared_dash_vinyl_mat.albedo_color = Color(0.25, 0.25, 0.255, 1.0)
					_shared_dash_vinyl_mat.roughness = 0.74
					_shared_dash_vinyl_mat.metallic = 0.0
					_shared_dash_vinyl_mat.metallic_specular = 0.26
					if _shared_dash_vinyl_mat.normal_texture == null:
						_shared_dash_vinyl_mat.normal_texture = _get_or_create_cabin_grain_normal()
					_shared_dash_vinyl_mat.normal_enabled = true
					_shared_dash_vinyl_mat.normal_scale = 0.42
				_sanitize_single_material(_shared_dash_vinyl_mat, fmt)
				mi.set_surface_override_material(s_idx, _shared_dash_vinyl_mat)
				_calibrated_override_meshes.append(mi)
				_calibrated_override_surfaces.append(s_idx)
				continue

			if mat_name == "mat_dash_trim" or mat_name.begins_with("mat_dash_trim"):
				if _shared_dash_trim_mat == null:
					_shared_dash_trim_mat = std.duplicate() as StandardMaterial3D
					_shared_dash_trim_mat.resource_name = "mat_dash_trim"
					_shared_dash_trim_mat.cull_mode = BaseMaterial3D.CULL_BACK
					if _shared_dash_trim_mat.albedo_texture == null:
						_shared_dash_trim_mat.albedo_color = Color(0.39, 0.39, 0.395, 1.0)
					else:
						_shared_dash_trim_mat.albedo_color = Color.WHITE
					_shared_dash_trim_mat.metallic = 0.12
					_shared_dash_trim_mat.roughness = 0.44
					_shared_dash_trim_mat.metallic_specular = 0.35
				_sanitize_single_material(_shared_dash_trim_mat, fmt)
				mi.set_surface_override_material(s_idx, _shared_dash_trim_mat)
				_calibrated_override_meshes.append(mi)
				_calibrated_override_surfaces.append(s_idx)
				continue

			if _material_has_attr_mismatch(std, fmt):
				var fixed: StandardMaterial3D = std.duplicate() as StandardMaterial3D
				_sanitize_single_material(fixed, fmt)
				mi.set_surface_override_material(s_idx, fixed)
				_calibrated_override_meshes.append(mi)
				_calibrated_override_surfaces.append(s_idx)


func _sanitize_mesh_resource_materials(mesh_res: Mesh) -> void:
	var surf_count: int = mesh_res.get_surface_count()
	for s_idx: int in range(surf_count):
		var mat: Material = mesh_res.surface_get_material(s_idx)
		if mat is StandardMaterial3D:
			var std: StandardMaterial3D = mat as StandardMaterial3D
			var fmt: int = mesh_res.surface_get_format(s_idx)
			if _material_has_attr_mismatch(std, fmt):
				var fixed: StandardMaterial3D = std.duplicate() as StandardMaterial3D
				_sanitize_single_material(fixed, fmt)
				mesh_res.surface_set_material(s_idx, fixed)


func _material_has_attr_mismatch(mat: StandardMaterial3D, fmt: int) -> bool:
	if mat.vertex_color_use_as_albedo and (fmt & Mesh.ARRAY_FORMAT_COLOR) == 0:
		return true
	if mat.ao_enabled and mat.ao_on_uv2 and (fmt & Mesh.ARRAY_FORMAT_TEX_UV2) == 0:
		return true
	if (mat.normal_enabled or mat.clearcoat_enabled) and (fmt & Mesh.ARRAY_FORMAT_TANGENT) == 0:
		return true
	return false


func _sanitize_single_material(mat: StandardMaterial3D, fmt: int) -> void:
	if mat.vertex_color_use_as_albedo and (fmt & Mesh.ARRAY_FORMAT_COLOR) == 0:
		mat.vertex_color_use_as_albedo = false
	if mat.ao_enabled and mat.ao_on_uv2 and (fmt & Mesh.ARRAY_FORMAT_TEX_UV2) == 0:
		mat.ao_on_uv2 = false
	if (mat.normal_enabled or mat.clearcoat_enabled) and (fmt & Mesh.ARRAY_FORMAT_TANGENT) == 0:
		mat.normal_enabled = false
		mat.clearcoat_enabled = false


func count_material_attribute_mismatches() -> int:
	if _bus_visual == null:
		return 0
	return _count_mismatches_recursive(_bus_visual)


func _count_mismatches_recursive(node: Node) -> int:
	var count: int = 0
	if node is MeshInstance3D:
		var mi: MeshInstance3D = node as MeshInstance3D
		if mi.mesh != null:
			for s_idx: int in range(mi.mesh.get_surface_count()):
				var mat: Material = mi.get_surface_override_material(s_idx)
				if mat == null:
					mat = mi.mesh.surface_get_material(s_idx)
				if mat is StandardMaterial3D:
					if _material_has_attr_mismatch(mat as StandardMaterial3D, mi.mesh.surface_get_format(s_idx)):
						count += 1
	elif node is MultiMeshInstance3D:
		var mmi: MultiMeshInstance3D = node as MultiMeshInstance3D
		if mmi.multimesh != null and mmi.multimesh.mesh != null:
			var mm_mesh: Mesh = mmi.multimesh.mesh
			for s_idx: int in range(mm_mesh.get_surface_count()):
				var mat: Material = mm_mesh.surface_get_material(s_idx)
				if mat is StandardMaterial3D:
					if _material_has_attr_mismatch(mat as StandardMaterial3D, mm_mesh.surface_get_format(s_idx)):
						count += 1
	for child: Node in node.get_children():
		count += _count_mismatches_recursive(child)
	return count


func _clear_livery_bindings() -> void:
	for i: int in range(_livery_bound_meshes.size()):
		var mi: MeshInstance3D = _livery_bound_meshes[i]
		if mi != null and is_instance_valid(mi):
			mi.set_surface_override_material(_livery_bound_surfaces[i], null)
	_livery_bound_meshes.clear()
	_livery_bound_surfaces.clear()
	for i: int in range(_calibrated_override_meshes.size()):
		var cmi: MeshInstance3D = _calibrated_override_meshes[i]
		if cmi != null and is_instance_valid(cmi):
			cmi.set_surface_override_material(_calibrated_override_surfaces[i], null)
	_calibrated_override_meshes.clear()
	_calibrated_override_surfaces.clear()
	if _shared_trim_black_mat != null:
		_shared_trim_black_mat.normal_texture = null
	if _shared_dash_vinyl_mat != null:
		_shared_dash_vinyl_mat.normal_texture = null
	if _shared_dash_trim_mat != null:
		_shared_dash_trim_mat.albedo_texture = null
	_shared_livery_material = null
	_shared_trim_black_mat = null
	_shared_dash_vinyl_mat = null
	_shared_dash_trim_mat = null
	_shared_glass_windshield_mat = null
	_shared_glass_tinted_mat = null


func _register_sockets() -> void:
	_sockets.clear()
	if _bus_visual == null:
		return
	for s_name: String in REQUIRED_SOCKETS:
		var sn: Node3D = _bus_visual.find_child(s_name, true, false) as Node3D
		if sn != null:
			_sockets[s_name] = sn


func _cache_interactive_obb_targets() -> void:
	_cockpit_btn_nodes.clear()
	_cockpit_btn_aabbs.clear()
	_exterior_door_nodes.clear()
	_exterior_door_aabbs.clear()
	_exterior_door_ids.clear()
	if _bus_visual == null:
		return

	for b_name: String in COCKPIT_BTN_NAMES:
		var bn: Node3D = _bus_visual.find_child(b_name, true, false) as Node3D
		_cockpit_btn_nodes.append(bn)
		if bn is MeshInstance3D and (bn as MeshInstance3D).mesh != null:
			_cockpit_btn_aabbs.append((bn as MeshInstance3D).mesh.get_aabb().grow(0.014))
		else:
			_cockpit_btn_aabbs.append(AABB(Vector3(-0.025, -0.025, -0.025), Vector3(0.05, 0.05, 0.05)))

	var df: Node3D = _bus_visual.find_child("Door_Front", true, false) as Node3D
	if df != null:
		_exterior_door_nodes.append(df)
		_exterior_door_ids.append("Door_Front")
		if df is MeshInstance3D and (df as MeshInstance3D).mesh != null:
			_exterior_door_aabbs.append((df as MeshInstance3D).mesh.get_aabb().grow(0.03))
		else:
			_exterior_door_aabbs.append(AABB(Vector3(-0.2, -1.2, -0.9), Vector3(0.4, 2.4, 1.8)))

	for l_name: String in LUGGAGE_DOOR_NAMES:
		var ln: Node3D = _bus_visual.find_child(l_name, true, false) as Node3D
		if ln != null:
			_exterior_door_nodes.append(ln)
			_exterior_door_ids.append(l_name)
			if ln is MeshInstance3D and (ln as MeshInstance3D).mesh != null:
				_exterior_door_aabbs.append((ln as MeshInstance3D).mesh.get_aabb().grow(0.03))
			else:
				_exterior_door_aabbs.append(AABB(Vector3(-0.15, -1.05, -0.76), Vector3(0.30, 1.08, 1.52)))


func _setup_bus_reflection_probe() -> void:
	if _reflection_probe != null and is_instance_valid(_reflection_probe):
		var prev_p: Node = _reflection_probe.get_parent()
		if prev_p != null:
			prev_p.remove_child(_reflection_probe)
		_reflection_probe.free()
		_reflection_probe = null

	var existing: Node = _physics.get_node_or_null("BusReflectionProbe")
	if existing != null and is_instance_valid(existing):
		_physics.remove_child(existing)
		existing.free()

	_reflection_probe = ReflectionProbe.new()
	_reflection_probe.name = "BusReflectionProbe"
	_reflection_probe.position = Vector3(0.0, 1.85, 0.0)
	_reflection_probe.size = Vector3(16.0, 9.2, 22.0)
	_reflection_probe.origin_offset = Vector3(0.0, 4.5, 0.0)
	# LOCKED permanently to UPDATE_ONCE (BUG-V017-001 safety under Forward Mobile MSAA_2X)
	_reflection_probe.update_mode = ReflectionProbe.UPDATE_ONCE
	_reflection_probe.enable_shadows = false
	_reflection_probe.box_projection = false
	_reflection_probe.interior = false
	_reflection_probe.ambient_mode = ReflectionProbe.AMBIENT_DISABLED
	_reflection_probe.cull_mask = GameConstants.VISUAL_LAYER_WORLD
	_reflection_probe.max_distance = 160.0
	_reflection_probe.intensity = 0.85
	_physics.add_child(_reflection_probe)


func _setup_contact_shadow_ao() -> void:
	if _contact_shadow != null and is_instance_valid(_contact_shadow):
		var p: Node = _contact_shadow.get_parent()
		if p != null:
			p.remove_child(_contact_shadow)
		_contact_shadow.free()
		_contact_shadow = null

	var ao_path: String = str(_bus_data.get("contact_ao_path", "res://assets/textures/vehicles/bus_contact_ao.png"))
	var ao_tex: Texture2D = null
	if ResourceLoader.exists(ao_path):
		ao_tex = ResourceLoader.load(ao_path, "Texture2D") as Texture2D

	var quad := QuadMesh.new()
	quad.size = Vector2(3.05, 12.75)

	_contact_shadow_mat = StandardMaterial3D.new()
	_contact_shadow_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_contact_shadow_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_contact_shadow_mat.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
	_contact_shadow_mat.cull_mode = BaseMaterial3D.CULL_BACK
	_contact_shadow_mat.render_priority = -1
	if ao_tex != null:
		_contact_shadow_mat.albedo_texture = ao_tex
		_contact_shadow_mat.albedo_color = Color(1.0, 1.0, 1.0, 0.94)
	else:
		_contact_shadow_mat.albedo_color = Color(0.04, 0.05, 0.07, 0.45)

	_contact_shadow = MeshInstance3D.new()
	_contact_shadow.name = "ContactShadowAO"
	_contact_shadow.mesh = quad
	_contact_shadow.material_override = _contact_shadow_mat
	_contact_shadow.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_contact_shadow.layers = GameConstants.VISUAL_LAYER_WORLD
	_contact_shadow.position = Vector3(0.0, 0.03, 0.05)
	_contact_shadow.rotation_degrees = Vector3(-90.0, 0.0, 0.0)
	_physics.add_child(_contact_shadow)


func _setup_headlight_spotlights() -> void:
	var optics: Dictionary = _bus_data.get("optics", {}) as Dictionary if _bus_data.get("optics") is Dictionary else {}
	var pos_l: Vector3 = _as_vec3(optics.get("headlight_l"), Vector3(-0.95, 0.78, -5.92))
	var pos_r: Vector3 = _as_vec3(optics.get("headlight_r"), Vector3(0.95, 0.78, -5.92))

	_headlight_l = _ensure_headlight_node("HeadlightSpot_L", pos_l, -2.5)
	_headlight_r = _ensure_headlight_node("HeadlightSpot_R", pos_r, 2.5)


func _ensure_headlight_node(node_name: String, local_pos: Vector3, yaw_deg: float) -> SpotLight3D:
	var sl: SpotLight3D = _physics.get_node_or_null(node_name) as SpotLight3D
	if sl == null:
		sl = SpotLight3D.new()
		sl.name = node_name
		_physics.add_child(sl)
	sl.position = local_pos
	sl.rotation_degrees = Vector3(-5.0, yaw_deg, 0.0)
	sl.shadow_enabled = false
	sl.light_color = Color(1.0, 0.96, 0.88, 1.0)
	sl.spot_attenuation = 1.15
	sl.light_energy = 0.0
	sl.visible = false
	return sl


# ---------------------------------------------------------------------------
# 2K BUSSID Custom Livery Swapper (Preserves AO, Normal, Clearcoat, Metallic, Roughness)
# ---------------------------------------------------------------------------
func apply_custom_livery(livery_path: String) -> bool:
	var clean: String = livery_path.strip_edges().replace("\\", "/")
	if clean.is_empty():
		if _shared_livery_material != null and _default_livery_texture != null:
			_shared_livery_material.albedo_texture = _default_livery_texture
			_custom_livery_texture = null
			_active_livery_path = str(_bus_data.get("default_livery_path", GameConstants.DEFAULT_LIVERY_PATH))
			if EventBus != null:
				EventBus.bus_livery_changed.emit(_active_livery_path)
			return true
		return false
	if clean.contains(".."):
		return false

	var default_path: String = str(_bus_data.get("default_livery_path", GameConstants.DEFAULT_LIVERY_PATH)).strip_edges().replace("\\", "/")
	var new_tex: Texture2D = null
	if clean == default_path and _default_livery_texture != null:
		# Reuse embedded GLB default livery texture directly (zero duplicate 2K VRAM)
		new_tex = _default_livery_texture
		_custom_livery_texture = null
	elif clean.begins_with("res://"):
		if not ResourceLoader.exists(clean):
			return false
		new_tex = ResourceLoader.load(clean, "Texture2D") as Texture2D
		if new_tex == null:
			return false
		_custom_livery_texture = null
	elif clean.begins_with(GameConstants.LIVERY_USER_DIR + "/"):
		new_tex = _load_safe_user_png_livery(clean)
		if new_tex == null:
			return false
	else:
		return false

	if _shared_livery_material != null:
		# Strictly swap ONLY albedo_texture; 100% preserve AO, Normal, Clearcoat, Metallic, Roughness, CULL_BACK
		_shared_livery_material.albedo_texture = new_tex
		_shared_livery_material.cull_mode = BaseMaterial3D.CULL_BACK

	_active_livery_path = clean
	if EventBus != null:
		EventBus.bus_livery_changed.emit(_active_livery_path)
	return true


func _load_safe_user_png_livery(user_path: String) -> ImageTexture:
	if not user_path.to_lower().ends_with(".png"):
		return null
	if not FileAccess.file_exists(user_path):
		return null

	var f: FileAccess = FileAccess.open(user_path, FileAccess.READ)
	if f == null:
		return null
	var byte_len: int = f.get_length()
	if byte_len < 33 or byte_len > MAX_CUSTOM_LIVERY_BYTES:
		f.close()
		return null

	var header: PackedByteArray = f.get_buffer(24)
	f.close()
	if header.size() < 24:
		return null

	# Validate 8-byte PNG signature: 89 50 4E 47 0D 0A 1A 0A
	if (
		header[0] != 0x89 or header[1] != 0x50 or header[2] != 0x4E or header[3] != 0x47
		or header[4] != 0x0D or header[5] != 0x0A or header[6] != 0x1A or header[7] != 0x0A
	):
		return null
	# Validate IHDR chunk type at bytes 12..15
	if header[12] != 0x49 or header[13] != 0x48 or header[14] != 0x44 or header[15] != 0x52:
		return null

	# Big-endian width & height validation BEFORE decoding image into RAM
	var img_w: int = (int(header[16]) << 24) | (int(header[17]) << 16) | (int(header[18]) << 8) | int(header[19])
	var img_h: int = (int(header[20]) << 24) | (int(header[21]) << 16) | (int(header[22]) << 8) | int(header[23])
	if img_w <= 0 or img_h <= 0 or img_w > MAX_CUSTOM_LIVERY_DIM or img_h > MAX_CUSTOM_LIVERY_DIM:
		return null

	var img := Image.new()
	if img.load(user_path) != OK:
		return null
	if img.get_width() > MAX_CUSTOM_LIVERY_DIM or img.get_height() > MAX_CUSTOM_LIVERY_DIM:
		return null
	if not img.has_mipmaps():
		img.generate_mipmaps()

	var tex: ImageTexture = ImageTexture.create_from_image(img)
	_custom_livery_texture = tex
	return tex


func get_active_livery_path() -> String:
	return _active_livery_path


# ---------------------------------------------------------------------------
# Frozen Public Getters, Load, Doors, Luggage, Kneeling & Vehicle Sub-Systems
# ---------------------------------------------------------------------------
func get_physics() -> _VehiclePhysicsScript:
	return _physics


func get_camera_rig() -> _CameraRigScript:
	return _camera_rig


func get_cockpit_animator() -> _CockpitAnimatorScript:
	return _cockpit_animator


func get_bus_visual() -> Node3D:
	return _bus_visual


func get_bus_id() -> String:
	return _bus_id


func get_bus_data() -> Dictionary:
	return _bus_data


func get_shared_livery_material() -> StandardMaterial3D:
	return _shared_livery_material


func get_reflection_probe() -> ReflectionProbe:
	return _reflection_probe


func get_specs_summary() -> Dictionary:
	return _physics.get_specs_summary() if _physics != null else {}


func get_passenger_seat_anchors() -> Array[Transform3D]:
	return _passenger_seat_anchors


func get_cabin_multimesh_stats() -> Dictionary:
	return _cabin_multimesh_stats.duplicate()


func get_socket_node(socket_name: String) -> Node3D:
	var n: Variant = _sockets.get(socket_name, null)
	return n as Node3D if n is Node3D and is_instance_valid(n) else null


func get_all_socket_names() -> PackedStringArray:
	var out := PackedStringArray()
	for k: Variant in _sockets.keys():
		out.append(str(k))
	return out


func set_control_inputs(throttle: float, brake: float, steer: float) -> void:
	if _physics != null:
		_physics.set_control_inputs(throttle, brake, steer)


func set_dynamic_load(passengers: int, luggage_kg: float, fuel_ratio: float) -> void:
	if _physics != null:
		_physics.set_dynamic_load(passengers, luggage_kg, fuel_ratio)
		if EventBus != null:
			EventBus.bus_specs_updated.emit(get_specs_summary())


func set_wetness(wetness: float) -> void:
	if _physics != null:
		_physics.set_wetness(wetness)


func set_road_zone_id(zone_id: String) -> void:
	if _physics != null:
		_physics.set_road_zone_id(zone_id)


func toggle_front_door() -> bool:
	return set_front_door_open(not _front_door_open)


func set_front_door_open(open: bool) -> bool:
	if _physics != null and _physics.get_speed_kmh() > DOOR_SPEED_LOCK_KMH:
		return false
	if _front_door_open == open:
		return true
	_front_door_open = open
	if _physics != null:
		_physics.consume_air(0.15)
	if _cockpit_animator != null:
		_cockpit_animator.set_front_door_target(_front_door_open)

	# Auto-kneel at bus stop when opening front door if ProfileState.auto_kneel_on_door == true
	var auto_kneel_pref: bool = ProfileState.auto_kneel_on_door if ProfileState != null else true
	if _front_door_open and auto_kneel_pref and _physics != null and _physics.get_speed_kmh() < DOOR_SPEED_LOCK_KMH:
		if not _physics.is_kneeling():
			_auto_kneel_active = true
			set_kneeling(true)
	elif not _front_door_open and _auto_kneel_active:
		_auto_kneel_active = false
		set_kneeling(false)

	_sync_animator_button_states()
	if EventBus != null:
		var any_open: bool = _front_door_open or is_any_luggage_door_open()
		EventBus.bus_doors_changed.emit(any_open)
		EventBus.bus_doors_state_changed.emit(_front_door_open, is_any_luggage_door_open())
	return true


func is_front_door_open() -> bool:
	return _front_door_open


func cycle_luggage_doors() -> int:
	if _physics != null and _physics.get_speed_kmh() > DOOR_SPEED_LOCK_KMH:
		return _luggage_mode
	var next_mode: int = (_luggage_mode + 1) % 4
	set_luggage_doors_mode(next_mode)
	return _luggage_mode


func set_luggage_doors_mode(mode: int) -> bool:
	if _physics != null and _physics.get_speed_kmh() > DOOR_SPEED_LOCK_KMH:
		return false
	var clamped: int = clampi(mode, GameConstants.LuggageDoorMode.CLOSED, GameConstants.LuggageDoorMode.ALL_OPEN)
	_luggage_mode = clamped
	match _luggage_mode:
		GameConstants.LuggageDoorMode.CLOSED:
			for i: int in range(6):
				_luggage_door_states[i] = false
		GameConstants.LuggageDoorMode.RIGHT_ONLY:
			for i: int in range(3):
				_luggage_door_states[i] = false
			for i: int in range(3, 6):
				_luggage_door_states[i] = true
		GameConstants.LuggageDoorMode.LEFT_ONLY:
			for i: int in range(3):
				_luggage_door_states[i] = true
			for i: int in range(3, 6):
				_luggage_door_states[i] = false
		GameConstants.LuggageDoorMode.ALL_OPEN:
			for i: int in range(6):
				_luggage_door_states[i] = true

	if _physics != null:
		_physics.consume_air(0.08)
	if _cockpit_animator != null:
		_cockpit_animator.set_luggage_targets(_luggage_door_states, true)
	_sync_animator_button_states()
	_emit_luggage_and_door_signals()
	return true


func toggle_single_luggage_door(idx: int) -> bool:
	if idx < 0 or idx >= 6:
		return false
	if _physics != null and _physics.get_speed_kmh() > DOOR_SPEED_LOCK_KMH:
		return false
	_luggage_door_states[idx] = not _luggage_door_states[idx]
	_luggage_mode = _infer_luggage_mode()
	if _physics != null:
		_physics.consume_air(0.05)
	if _cockpit_animator != null:
		_cockpit_animator.set_luggage_targets(_luggage_door_states, false)
	_sync_animator_button_states()
	_emit_luggage_and_door_signals()
	return true


func toggle_all_luggage_doors() -> bool:
	if is_any_luggage_door_open():
		return set_luggage_doors_mode(GameConstants.LuggageDoorMode.CLOSED)
	return set_luggage_doors_mode(GameConstants.LuggageDoorMode.ALL_OPEN)


func get_luggage_doors_mode() -> int:
	return _luggage_mode


func get_luggage_door_states() -> Array[bool]:
	return _luggage_door_states.duplicate()


func is_any_luggage_door_open() -> bool:
	for s: bool in _luggage_door_states:
		if s:
			return true
	return false


func toggle_kneeling() -> bool:
	var cur: bool = _physics.is_kneeling() if _physics != null else false
	_auto_kneel_active = false
	return set_kneeling(not cur)


func set_kneeling(enabled: bool) -> bool:
	if _physics == null:
		return false
	if enabled and _physics.get_speed_kmh() > DOOR_SPEED_LOCK_KMH:
		return false
	_physics.set_kneeling(enabled)
	var active_now: bool = _physics.is_kneeling()
	_last_reported_kneeling = active_now
	if EventBus != null:
		EventBus.bus_kneeling_changed.emit(active_now, GameConstants.KNEEL_OFFSET_M if active_now else 0.0)
	return true


func is_kneeling() -> bool:
	return _physics.is_kneeling() if _physics != null else false


func toggle_headlights() -> void:
	set_headlights(not _headlights_on)


func set_headlights(on: bool) -> void:
	_headlights_on = on
	if not _headlights_on:
		_high_beam_on = false
	_sync_headlights_to_spotlights()
	_sync_animator_button_states()
	if EventBus != null:
		EventBus.bus_lights_changed.emit(_headlights_on, _high_beam_on, _turn_dir, _hazard_on)


func is_headlights_on() -> bool:
	return _headlights_on


func toggle_high_beam() -> void:
	set_high_beam(not _high_beam_on)


func set_high_beam(on: bool) -> void:
	_high_beam_on = on
	if _high_beam_on and not _headlights_on:
		_headlights_on = true
	_sync_headlights_to_spotlights()
	_sync_animator_button_states()
	if EventBus != null:
		EventBus.bus_lights_changed.emit(_headlights_on, _high_beam_on, _turn_dir, _hazard_on)


func is_high_beam_on() -> bool:
	return _high_beam_on


func set_turn_signal(dir: int) -> void:
	var clamped: int = clampi(dir, -1, 1)
	_turn_dir = clamped
	if _turn_dir != 0:
		_blink_timer = 0.0
		_blink_on = true
	if EventBus != null:
		EventBus.bus_lights_changed.emit(_headlights_on, _high_beam_on, _turn_dir, _hazard_on)


func toggle_turn_left() -> void:
	set_turn_signal(0 if _turn_dir < 0 else -1)


func toggle_turn_right() -> void:
	set_turn_signal(0 if _turn_dir > 0 else 1)


func toggle_hazard() -> void:
	_hazard_on = not _hazard_on
	if _hazard_on:
		_blink_timer = 0.0
		_blink_on = true
	_sync_animator_button_states()
	if EventBus != null:
		EventBus.bus_lights_changed.emit(_headlights_on, _high_beam_on, _turn_dir, _hazard_on)


func is_hazard_on() -> bool:
	return _hazard_on


func cycle_wipers() -> void:
	set_wiper_level((_wiper_level + 1) % 4)


func set_wiper_level(level: int) -> void:
	_wiper_level = clampi(level, 0, 3)
	if _cockpit_animator != null:
		_cockpit_animator.set_wiper_level(_wiper_level)
	_sync_animator_button_states()
	if EventBus != null:
		EventBus.bus_wipers_changed.emit(_wiper_level)


func get_wiper_level() -> int:
	return _wiper_level


func set_horn_active(active: bool, horn_id: String = "air_horn") -> void:
	if _horn_active == active:
		return
	_horn_active = active
	if EventBus != null:
		EventBus.bus_horn_triggered.emit(horn_id, _horn_active)


func toggle_parking_brake() -> void:
	if _physics != null:
		_physics.set_parking_brake(not _physics.get_parking_brake())
		_sync_animator_button_states()


func set_parking_brake(enabled: bool) -> void:
	if _physics != null:
		_physics.set_parking_brake(enabled)
		_sync_animator_button_states()


func cycle_retarder() -> void:
	if _physics != null:
		var next_lvl: int = (_physics.get_retarder_level() + 1) % (GameConstants.RETARDER_MAX_LEVEL + 1)
		_physics.set_retarder_level(next_lvl)
		_sync_animator_button_states()


func set_retarder_level(level: int) -> void:
	if _physics != null:
		_physics.set_retarder_level(level)
		_sync_animator_button_states()


func set_gearbox_mode(mode: int) -> void:
	if _physics != null:
		_physics.set_gearbox_mode(mode)


func set_auto_gear(gear: int) -> void:
	if _physics != null:
		_physics.set_auto_gear(gear)


func shift_manual_gear(delta: int) -> void:
	if _physics != null:
		_physics.shift_manual_gear(delta)


func teleport_to_transform(xf: Transform3D) -> void:
	if _physics != null:
		_physics.teleport_pose(xf)
	if _camera_rig != null:
		_camera_rig.sync_immediate()


func rescue_upright(safe_xf: Transform3D) -> void:
	if _physics != null:
		_physics.rescue_upright(safe_xf)
	if _camera_rig != null:
		_camera_rig.sync_immediate()


func apply_profile_settings() -> void:
	if ProfileState == null:
		return
	if _physics != null:
		_physics.set_gearbox_mode(ProfileState.gearbox_mode)
		var esc_val: Variant = ProfileState.get("esc_enabled")
		var esc_on: bool = bool(esc_val) if esc_val != null else true
		_physics.set_driver_assists(
			ProfileState.abs_enabled,
			ProfileState.tcs_enabled,
			ProfileState.hill_assist_enabled,
			esc_on
		)
		var load_changed: bool = (
			_last_profile_pax != ProfileState.passenger_count
			or not is_equal_approx(_last_profile_luggage, ProfileState.luggage_mass_kg)
			or not is_equal_approx(_last_profile_fuel_ratio, ProfileState.fuel_fill_ratio)
		)
		if load_changed:
			_last_profile_pax = ProfileState.passenger_count
			_last_profile_luggage = ProfileState.luggage_mass_kg
			_last_profile_fuel_ratio = ProfileState.fuel_fill_ratio
			_physics.set_dynamic_load(
				ProfileState.passenger_count,
				ProfileState.luggage_mass_kg,
				ProfileState.fuel_fill_ratio
			)
	if _camera_rig != null:
		_camera_rig.set_mirrors_enabled(ProfileState.mirrors_enabled)
		_camera_rig.set_right_pip_enabled(ProfileState.right_pip_mirror_enabled)
		_camera_rig.apply_graphics_quality(ProfileState.graphics_quality)
	var desired_livery: String = ProfileState.active_livery_path.strip_edges()
	if not desired_livery.is_empty() and desired_livery != _active_livery_path:
		apply_custom_livery(desired_livery)


# ---------------------------------------------------------------------------
# Zero-Node 3D Ray-OBB Interaction (8 Cockpit Switches + 7 Exterior Doors)
# ---------------------------------------------------------------------------
func try_interact_cockpit_screen_pos(screen_pos: Vector2, cam: Camera3D) -> bool:
	if cam == null or _cockpit_btn_nodes.is_empty():
		return false
	var ray_orig: Vector3 = cam.project_ray_origin(screen_pos)
	var ray_dir: Vector3 = cam.project_ray_normal(screen_pos)

	var best_idx: int = -1
	var best_t: float = 2.4
	for i: int in range(_cockpit_btn_nodes.size()):
		var bn: Node3D = _cockpit_btn_nodes[i]
		if bn == null or not is_instance_valid(bn) or not bn.is_visible_in_tree():
			continue
		var inv_xf: Transform3D = bn.global_transform.affine_inverse()
		var loc_orig: Vector3 = inv_xf * ray_orig
		var loc_dir: Vector3 = (inv_xf.basis * ray_dir)
		var t_hit: float = _intersect_ray_aabb(loc_orig, loc_dir, _cockpit_btn_aabbs[i], best_t)
		if t_hit >= 0.0 and t_hit < best_t:
			best_t = t_hit
			best_idx = i

	if best_idx < 0:
		return false

	var btn_name: String = COCKPIT_BTN_NAMES[best_idx]
	var action_id: String = COCKPIT_BTN_ACTIONS[best_idx]
	match best_idx:
		0:
			toggle_headlights()
		1:
			toggle_high_beam()
		2:
			toggle_hazard()
		3:
			cycle_wipers()
		4:
			toggle_front_door()
		5:
			toggle_all_luggage_doors()
		6:
			toggle_parking_brake()
		7:
			cycle_retarder()

	if _cockpit_animator != null:
		_cockpit_animator.pulse_button(btn_name)
	if EventBus != null:
		EventBus.cockpit_button_pressed.emit(action_id)
	return true


func try_interact_exterior_screen_pos(screen_pos: Vector2, cam: Camera3D) -> bool:
	if cam == null or _exterior_door_nodes.is_empty():
		return false
	if _camera_rig != null and _camera_rig.get_camera_mode() != GameConstants.CameraMode.ORBIT_CINEMATIC:
		return false

	var ray_orig: Vector3 = cam.project_ray_origin(screen_pos)
	var ray_dir: Vector3 = cam.project_ray_normal(screen_pos)

	var best_idx: int = -1
	var best_t: float = 26.0
	for i: int in range(_exterior_door_nodes.size()):
		var dn: Node3D = _exterior_door_nodes[i]
		if dn == null or not is_instance_valid(dn) or not dn.is_visible_in_tree():
			continue
		var inv_xf: Transform3D = dn.global_transform.affine_inverse()
		var loc_orig: Vector3 = inv_xf * ray_orig
		var loc_dir: Vector3 = (inv_xf.basis * ray_dir)
		var t_hit: float = _intersect_ray_aabb(loc_orig, loc_dir, _exterior_door_aabbs[i], best_t)
		if t_hit >= 0.0 and t_hit < best_t:
			best_t = t_hit
			best_idx = i

	if best_idx < 0:
		return false

	var hit_id: String = _exterior_door_ids[best_idx]
	if hit_id == "Door_Front":
		return toggle_front_door()
	for l_idx: int in range(LUGGAGE_DOOR_NAMES.size()):
		if LUGGAGE_DOOR_NAMES[l_idx] == hit_id:
			return toggle_single_luggage_door(l_idx)
	return false


func _intersect_ray_aabb(orig: Vector3, dir: Vector3, box: AABB, max_t: float) -> float:
	var t_min: float = 0.0
	var t_max: float = max_t
	var b_min: Vector3 = box.position
	var b_max: Vector3 = box.position + box.size

	for axis: int in range(3):
		var d: float = dir[axis]
		var o: float = orig[axis]
		if absf(d) < 0.00001:
			if o < b_min[axis] or o > b_max[axis]:
				return -1.0
		else:
			var inv_d: float = 1.0 / d
			var t1: float = (b_min[axis] - o) * inv_d
			var t2: float = (b_max[axis] - o) * inv_d
			if t1 > t2:
				var tmp: float = t1
				t1 = t2
				t2 = tmp
			if t1 > t_min:
				t_min = t1
			if t2 < t_max:
				t_max = t2
			if t_min > t_max:
				return -1.0
	return t_min


# ---------------------------------------------------------------------------
# Per-Frame Light Blink, Kneel Auto-Cancel Sync & Animator Drive
# ---------------------------------------------------------------------------
func _process(delta: float) -> void:
	var dt: float = clampf(delta, 0.0001, 0.05)

	if _hazard_on or _turn_dir != 0:
		_blink_timer += dt
		if _blink_timer >= TURN_BLINK_INTERVAL_SEC:
			_blink_timer -= TURN_BLINK_INTERVAL_SEC
			_blink_on = not _blink_on
	else:
		_blink_timer = 0.0
		_blink_on = false

	if _physics != null:
		var cur_kneel: bool = _physics.is_kneeling()
		if cur_kneel != _last_reported_kneeling:
			_last_reported_kneeling = cur_kneel
			if not cur_kneel:
				_auto_kneel_active = false
			if EventBus != null:
				EventBus.bus_kneeling_changed.emit(cur_kneel, GameConstants.KNEEL_OFFSET_M if cur_kneel else 0.0)

		if _cockpit_animator != null:
			var tel: Dictionary = _physics.get_telemetry_snapshot()
			var brake_lit: bool = (float(tel.get("brake", 0.0)) > 0.05) or (int(tel.get("retarder_level", 0)) > 0 and float(tel.get("speed_kmh", 0.0)) > 6.0)
			var rev_lit: bool = str(tel.get("gear_label", "N")) == "R"
			_cockpit_animator.set_lights_state(
				_headlights_on,
				_high_beam_on,
				_turn_dir,
				_hazard_on,
				_blink_on,
				brake_lit,
				rev_lit
			)
			_cockpit_animator.update_animation(dt)


func _sync_headlights_to_spotlights() -> void:
	var energy: float = 6.8 if (_headlights_on and _high_beam_on) else (3.8 if _headlights_on else 0.0)
	var range_m: float = 95.0 if (_headlights_on and _high_beam_on) else 52.0
	var angle_deg: float = 42.0 if (_headlights_on and _high_beam_on) else 34.0
	for sl: SpotLight3D in [_headlight_l, _headlight_r]:
		if sl == null:
			continue
		sl.visible = _headlights_on
		sl.light_energy = energy
		sl.spot_range = range_m
		sl.spot_angle = angle_deg


func _sync_animator_button_states() -> void:
	if _cockpit_animator == null:
		return
	var park_on: bool = _physics.get_parking_brake() if _physics != null else true
	var ret_on: bool = (_physics.get_retarder_level() > 0) if _physics != null else false
	_cockpit_animator.set_button_active_states(
		_headlights_on,
		_high_beam_on,
		_hazard_on,
		_wiper_level > 0,
		_front_door_open,
		is_any_luggage_door_open(),
		park_on,
		ret_on
	)


func _emit_luggage_and_door_signals() -> void:
	if EventBus == null:
		return
	var any_lugg: bool = is_any_luggage_door_open()
	EventBus.bus_luggage_doors_changed.emit(_luggage_mode_to_id(_luggage_mode), _luggage_door_states.duplicate())
	EventBus.bus_doors_changed.emit(_front_door_open or any_lugg)
	EventBus.bus_doors_state_changed.emit(_front_door_open, any_lugg)


func _infer_luggage_mode() -> int:
	var any_l: bool = _luggage_door_states[0] or _luggage_door_states[1] or _luggage_door_states[2]
	var any_r: bool = _luggage_door_states[3] or _luggage_door_states[4] or _luggage_door_states[5]
	if any_l and any_r:
		return GameConstants.LuggageDoorMode.ALL_OPEN
	if any_r:
		return GameConstants.LuggageDoorMode.RIGHT_ONLY
	if any_l:
		return GameConstants.LuggageDoorMode.LEFT_ONLY
	return GameConstants.LuggageDoorMode.CLOSED


func _luggage_mode_to_id(mode: int) -> String:
	match mode:
		GameConstants.LuggageDoorMode.RIGHT_ONLY:
			return "RIGHT_ONLY"
		GameConstants.LuggageDoorMode.LEFT_ONLY:
			return "LEFT_ONLY"
		GameConstants.LuggageDoorMode.ALL_OPEN:
			return "ALL_OPEN"
		_:
			return "CLOSED"


func _update_cabin_visibility_for_camera(cam_mode: int) -> void:
	var is_1p: bool = (cam_mode == GameConstants.CameraMode.COCKPIT_1P)
	if _cabin_socket != null and is_instance_valid(_cabin_socket):
		_cabin_socket.visible = not is_1p
	if _cockpit_animator != null:
		_cockpit_animator.set_cockpit_active(is_1p)


func _on_settings_changed() -> void:
	apply_profile_settings()


func _on_weather_changed(weather_id: String, rain_intensity: float) -> void:
	var clean: String = weather_id.strip_edges().to_lower()
	var wet: float = clampf(rain_intensity, 0.0, 1.0)
	if (clean == "wet_after_rain" or clean == "monsoon_rain" or clean == "rain") and wet <= 0.0:
		wet = 0.85
	elif (clean == "dry_sunny" or clean == "dry") and rain_intensity <= 0.0:
		wet = 0.0
	set_wetness(wet)


func _on_bus_camera_mode_changed(_mode_id: String) -> void:
	if _camera_rig != null:
		_update_cabin_visibility_for_camera(_camera_rig.get_camera_mode())


func _compute_transform_in_ancestor(node: Node3D, ancestor: Node3D) -> Transform3D:
	var xf: Transform3D = Transform3D.IDENTITY
	var cur: Node = node
	while cur != null and cur != ancestor:
		if cur is Node3D:
			xf = (cur as Node3D).transform * xf
		cur = cur.get_parent()
	return xf


func _transform_aabb(box: AABB, xf: Transform3D) -> AABB:
	var p0: Vector3 = box.position
	var sz: Vector3 = box.size
	var out := AABB(xf * p0, Vector3.ZERO)
	for ix: int in range(2):
		for iy: int in range(2):
			for iz: int in range(2):
				var corner := Vector3(
					p0.x + (sz.x if ix == 1 else 0.0),
					p0.y + (sz.y if iy == 1 else 0.0),
					p0.z + (sz.z if iz == 1 else 0.0)
				)
				out = out.expand(xf * corner)
	return out


func _as_vec3(v: Variant, fallback: Vector3) -> Vector3:
	if v is Array and (v as Array).size() >= 3:
		var a: Array = v as Array
		return Vector3(float(a[0]), float(a[1]), float(a[2]))
	return fallback


func _load_fallback_bus_data(req_id: String) -> Dictionary:
	if not FileAccess.file_exists("res://data/buses.json"):
		return {}
	var f: FileAccess = FileAccess.open("res://data/buses.json", FileAccess.READ)
	if f == null:
		return {}
	var parsed: Variant = JSON.parse_string(f.get_as_text())
	f.close()
	if not (parsed is Dictionary):
		return {}
	var arr: Variant = (parsed as Dictionary).get("buses", [])
	if arr is Array:
		for item: Variant in (arr as Array):
			if item is Dictionary and str((item as Dictionary).get("id", "")) == req_id:
				return item as Dictionary
		if not (arr as Array).is_empty() and (arr as Array)[0] is Dictionary:
			return (arr as Array)[0] as Dictionary
	return {}
