extends RefCounted

# BusVisual Single-Pass PBR Material Calibrator, Vertex-Attribute Sanitizer & Visual Attachments (v0.2.5)
# Calibrates livery_body clearcoat/metallic/roughness, neutral glazing & charcoal cabin PBR
# (v0.1.14 Anti-Blue-Veil), preserves authored Cockpit v2 PBR (mat_cpv2_*), procedural grain normal,
# selective SteeringWheel shadows, 5-layer VISUAL_LAYER_* isolation, single central Bi-LED + twin beam mesh.

const WINDSHIELD_FX_SHADER_PATH: String = "res://shaders/vn_windshield_fx.gdshader"
const HEADLIGHT_BEAM_SHADER_PATH: String = "res://shaders/vn_headlight_beam.gdshader"

const COCKPIT_NODE_NAMES: Array[String] = [
	"Cockpit_Interior", "Dash_Trim_Inlay", "SteeringWheel", "Stalk_Left", "Stalk_Right",
	"Pedal_Gas", "Pedal_Brake", "GearLever", "ParkingBrakeLever", "Needle_Speed", "Needle_RPM",
	"Dash_LCD_Surface", "Dash_Backlight", "Btn_Headlights", "Btn_HighBeam", "Btn_Hazard",
	"Btn_Wiper", "Btn_DoorFront", "Btn_DoorMid", "Btn_ParkingBrake", "Btn_Retarder", "Seat_Driver",
]

var _shared_livery_material: StandardMaterial3D = null
var _shared_trim_black_mat: StandardMaterial3D = null
var _shared_dash_vinyl_mat: StandardMaterial3D = null
var _shared_dash_trim_mat: StandardMaterial3D = null
var _shared_glass_windshield_mat: StandardMaterial3D = null
var _shared_glass_tinted_mat: StandardMaterial3D = null
var _cabin_led_emissive_mat: StandardMaterial3D = null
var _procedural_cabin_grain_normal: NoiseTexture2D = null
var _livery_bound_meshes: Array[MeshInstance3D] = []
var _livery_bound_surfaces: PackedInt32Array = PackedInt32Array()
var _calibrated_override_meshes: Array[MeshInstance3D] = []
var _calibrated_override_surfaces: PackedInt32Array = PackedInt32Array()
var _cabin_led_meshes: Array[MeshInstance3D] = []
var _cabin_led_surfaces: PackedInt32Array = PackedInt32Array()
var _default_livery_texture: Texture2D = null

var _contact_shadow: MeshInstance3D = null
var _contact_shadow_mat: StandardMaterial3D = null
var _reflection_probe: ReflectionProbe = null
var _headlight_center: SpotLight3D = null
var _headlight_beams_node: MeshInstance3D = null
var _headlight_beams_mesh: ArrayMesh = null
var _headlight_beams_mat: Material = null
var _graphics_quality: String = "medium"
var _last_hl_on: bool = false
var _last_hl_high: bool = false
var _last_hl_flash: bool = false
var _headlight_beams_1p_mode: bool = false
var _cabin_light_driver: OmniLight3D = null
var _cabin_light_passenger: OmniLight3D = null
var _cockpit_day_fill: OmniLight3D = null
var _windshield_fx_node: MeshInstance3D = null
var _windshield_fx_mesh: ArrayMesh = null
var _windshield_fx_mat: ShaderMaterial = null
var _ws_last_wet: float = -1.0
var _ws_last_ang: float = -1.0
var _ws_last_lvl: int = -1
var _ws_last_clr: float = -1.0
var _ws_last_nf: float = -1.0


func cleanup() -> void:
	clear_livery_bindings()
	if _procedural_cabin_grain_normal != null:
		_procedural_cabin_grain_normal.noise = null
		_procedural_cabin_grain_normal = null
	_default_livery_texture = null
	if _contact_shadow_mat != null: _contact_shadow_mat.albedo_texture = null
	_contact_shadow_mat = null; _contact_shadow = null
	if _reflection_probe != null and is_instance_valid(_reflection_probe): _reflection_probe.visible = false
	_reflection_probe = null
	if _headlight_center != null and is_instance_valid(_headlight_center):
		_headlight_center.light_projector = null
		_headlight_center.visible = false
		_headlight_center.light_energy = 0.0
	_headlight_center = null
	_last_hl_on = false; _last_hl_high = false; _last_hl_flash = false
	_release_headlight_beams(false)
	for ol: OmniLight3D in [_cabin_light_driver, _cabin_light_passenger, _cockpit_day_fill]:
		if ol != null and is_instance_valid(ol):
			ol.visible = false
			ol.light_energy = 0.0
	_cabin_light_driver = null; _cabin_light_passenger = null; _cockpit_day_fill = null
	_release_windshield_fx(false)

func _free_node_safe(node: Node) -> void:
	if node == null or not is_instance_valid(node): return
	var p: Node = node.get_parent()
	if p != null: p.remove_child(node)
	node.free()

func _release_headlight_beams(free_node: bool) -> void:
	if _headlight_beams_node != null and is_instance_valid(_headlight_beams_node):
		_headlight_beams_node.visible = false
		_headlight_beams_node.material_override = null
		_headlight_beams_node.mesh = null
		if free_node: _free_node_safe(_headlight_beams_node)
	if _headlight_beams_mat is ShaderMaterial:
		(_headlight_beams_mat as ShaderMaterial).shader = null
	_headlight_beams_mat = null; _headlight_beams_mesh = null; _headlight_beams_node = null

func _release_windshield_fx(free_node: bool) -> void:
	if _windshield_fx_node != null and is_instance_valid(_windshield_fx_node):
		_windshield_fx_node.visible = false
		_windshield_fx_node.material_override = null
		_windshield_fx_node.mesh = null
		if free_node: _free_node_safe(_windshield_fx_node)
	if _windshield_fx_mat != null: _windshield_fx_mat.shader = null
	_windshield_fx_mat = null; _windshield_fx_mesh = null; _windshield_fx_node = null
	_ws_last_wet = -1.0; _ws_last_ang = -1.0; _ws_last_lvl = -1; _ws_last_clr = -1.0; _ws_last_nf = -1.0

func clear_livery_bindings() -> void:
	for pair: Array in [
		[_livery_bound_meshes, _livery_bound_surfaces],
		[_calibrated_override_meshes, _calibrated_override_surfaces],
		[_cabin_led_meshes, _cabin_led_surfaces],
	]:
		var meshes: Array = pair[0] as Array
		var surfs: PackedInt32Array = pair[1] as PackedInt32Array
		for i: int in range(meshes.size()):
			var mi: MeshInstance3D = meshes[i] as MeshInstance3D
			if mi != null and is_instance_valid(mi): mi.set_surface_override_material(surfs[i], null)
		meshes.clear(); surfs.clear()
	if _shared_trim_black_mat != null: _shared_trim_black_mat.normal_texture = null
	if _shared_dash_vinyl_mat != null: _shared_dash_vinyl_mat.normal_texture = null
	if _shared_dash_trim_mat != null: _shared_dash_trim_mat.albedo_texture = null
	_shared_livery_material = null; _shared_trim_black_mat = null; _shared_dash_vinyl_mat = null
	_shared_dash_trim_mat = null; _shared_glass_windshield_mat = null; _shared_glass_tinted_mat = null
	_cabin_led_emissive_mat = null


func calibrate_bus_visual(bus_visual: Node3D) -> void:
	if bus_visual == null: return
	clear_livery_bindings()
	var cockpit_set: Dictionary = {}
	for cn: String in COCKPIT_NODE_NAMES: cockpit_set[cn] = true
	_calibrate_recursive(bus_visual, false, false, cockpit_set)

func count_material_attribute_mismatches(bus_visual: Node3D) -> int:
	return _count_mismatches_recursive(bus_visual) if bus_visual != null else 0

func setup_reflection_probe(physics: Node3D) -> ReflectionProbe:
	if physics == null: return null
	_free_node_safe(_reflection_probe); _reflection_probe = null
	_free_node_safe(physics.get_node_or_null("BusReflectionProbe"))
	_reflection_probe = ReflectionProbe.new()
	_reflection_probe.name = "BusReflectionProbe"
	_reflection_probe.position = Vector3(0.0, 1.85, 0.0)
	_reflection_probe.size = Vector3(16.0, 9.2, 22.0)
	_reflection_probe.origin_offset = Vector3(0.0, 4.5, 0.0)
	# LOCKED permanently to UPDATE_ONCE (BUG-V017-001 safety under Forward Mobile MSAA_2X)
	_reflection_probe.update_mode = ReflectionProbe.UPDATE_ONCE
	_reflection_probe.enable_shadows = false; _reflection_probe.box_projection = false
	_reflection_probe.interior = false; _reflection_probe.ambient_mode = ReflectionProbe.AMBIENT_DISABLED
	_reflection_probe.cull_mask = GameConstants.VISUAL_LAYER_WORLD
	_reflection_probe.max_distance = 160.0; _reflection_probe.intensity = 1.05
	physics.add_child(_reflection_probe)
	return _reflection_probe

func setup_contact_shadow_ao(physics: Node3D, bus_data: Dictionary) -> MeshInstance3D:
	if physics == null: return null
	_free_node_safe(_contact_shadow); _contact_shadow = null
	_free_node_safe(physics.get_node_or_null("ContactShadowAO"))
	var ao_path: String = str(bus_data.get("contact_ao_path", "res://assets/textures/vehicles/bus_contact_ao.png"))
	var ao_tex: Texture2D = ResourceLoader.load(ao_path, "Texture2D") as Texture2D if ResourceLoader.exists(ao_path) else null
	var quad := QuadMesh.new()
	quad.size = Vector2(3.05, 12.75)
	_contact_shadow_mat = StandardMaterial3D.new()
	_contact_shadow_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_contact_shadow_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_contact_shadow_mat.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
	_contact_shadow_mat.cull_mode = BaseMaterial3D.CULL_BACK; _contact_shadow_mat.render_priority = -1
	_contact_shadow_mat.albedo_texture = ao_tex
	_contact_shadow_mat.albedo_color = Color(1.0, 1.0, 1.0, 0.98) if ao_tex != null else Color(0.04, 0.05, 0.07, 0.45)
	_contact_shadow = MeshInstance3D.new()
	_contact_shadow.name = "ContactShadowAO"; _contact_shadow.mesh = quad
	_contact_shadow.material_override = _contact_shadow_mat
	_contact_shadow.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_contact_shadow.layers = GameConstants.VISUAL_LAYER_WORLD
	_contact_shadow.position = Vector3(0.0, 0.03, 0.05); _contact_shadow.rotation_degrees = Vector3(-90.0, 0.0, 0.0)
	physics.add_child(_contact_shadow)
	return _contact_shadow

func setup_headlight_spotlights(physics: Node3D, bus_data: Dictionary) -> void:
	if physics == null: return
	_free_node_safe(physics.get_node_or_null("HeadlightSpot_L"))
	_free_node_safe(physics.get_node_or_null("HeadlightSpot_R"))
	var optics: Dictionary = bus_data.get("optics", {}) as Dictionary if bus_data.get("optics") is Dictionary else {}
	var pos_l: Vector3 = _as_vec3(optics.get("headlight_l"), Vector3(-0.95, 0.78, -5.92))
	var pos_r: Vector3 = _as_vec3(optics.get("headlight_r"), Vector3(0.95, 0.78, -5.92))
	var center_pos := Vector3(0.0, maxf(0.84, 0.5 * (pos_l.y + pos_r.y) + 0.08), minf(pos_l.z, pos_r.z))
	_headlight_center = _ensure_headlight_center_node(physics, center_pos)
	_setup_headlight_beams_mesh(physics, pos_l, pos_r)
	_last_hl_on = false; _last_hl_high = false; _last_hl_flash = false

func set_graphics_quality(quality: String) -> void:
	var clean_q: String = quality.strip_edges().to_lower()
	_graphics_quality = clean_q if clean_q in ["low", "medium", "high"] else "medium"
	if _headlight_center != null and is_instance_valid(_headlight_center):
		if _graphics_quality == "low": _headlight_center.light_projector = null
		sync_headlights(_last_hl_on, _last_hl_high, _last_hl_flash)

func set_headlight_beams_1p_mode(is_1p: bool) -> void:
	_headlight_beams_1p_mode = is_1p
	_sync_headlight_beams_state()

func get_headlight_center() -> SpotLight3D: return _headlight_center if (_headlight_center != null and is_instance_valid(_headlight_center)) else null
func get_headlight_beams_mesh() -> MeshInstance3D: return _headlight_beams_node if (_headlight_beams_node != null and is_instance_valid(_headlight_beams_node)) else null

func sync_headlights(headlights_on: bool, high_beam_on: bool, flash_high_beam: bool = false) -> void:
	_last_hl_on = headlights_on; _last_hl_high = high_beam_on; _last_hl_flash = flash_high_beam
	var beam_on: bool = headlights_on or flash_high_beam
	var is_high: bool = flash_high_beam or (headlights_on and high_beam_on)
	if _headlight_center != null and is_instance_valid(_headlight_center):
		_headlight_center.visible = beam_on
		if not beam_on:
			_headlight_center.light_energy = 0.0
		else:
			# Godot 4.7.2 Forward Mobile does not support SpotLight3D.light_projector (sets output dark);
			# keep light_projector = null for crisp full-brightness mobile road illumination + 0 atlas cost.
			_headlight_center.spot_range = 125.0 if is_high else 72.0
			_headlight_center.spot_angle = 48.0 if is_high else 44.0
			_headlight_center.light_energy = 21.0 if is_high else 12.5
			_headlight_center.spot_attenuation = 0.74 if is_high else 0.88
			_headlight_center.rotation_degrees.x = -2.2 if is_high else -5.5
			_headlight_center.light_color = Color(1.0, 0.988, 0.96, 1.0) if is_high else Color(1.0, 0.975, 0.91, 1.0)
			_headlight_center.light_projector = null
	_sync_headlight_beams_state()

func setup_cabin_lights(physics: Node3D) -> void:
	if physics == null: return
	_cabin_light_driver = _ensure_cabin_light_node(physics, "CabinLight_Driver", Vector3(-0.35, 2.78, -4.35), Color(1.0, 0.93, 0.80, 1.0), 4.4, 1.05, GameConstants.VISUAL_LAYER_COCKPIT)
	_cabin_light_passenger = _ensure_cabin_light_node(physics, "CabinLight_Passenger", Vector3(0.0, 2.85, 0.20), Color(1.0, 0.94, 0.84, 1.0), 9.5, 0.95, GameConstants.VISUAL_LAYER_CABIN)
	_cockpit_day_fill = _ensure_cabin_light_node(physics, "CockpitDayFillLight", Vector3(-0.35, 2.38, -4.65), Color(0.98, 0.96, 0.93, 1.0), 3.4, 1.15, GameConstants.VISUAL_LAYER_COCKPIT)
	sync_cabin_lights(GameConstants.CabinLightMode.OFF)
	sync_cockpit_day_fill(0.0)

func sync_cockpit_day_fill(night_factor: float) -> void:
	if _cockpit_day_fill == null or not is_instance_valid(_cockpit_day_fill): return
	var nf: float = clampf(night_factor, 0.0, 1.0)
	if nf >= GameConstants.NIGHT_SHADOW_OFF_THRESHOLD:
		_cockpit_day_fill.light_energy = 0.0; _cockpit_day_fill.visible = false
		return
	var t: float = clampf((nf - 0.25) / maxf(GameConstants.NIGHT_SHADOW_OFF_THRESHOLD - 0.25, 0.001), 0.0, 1.0)
	var fill_e: float = lerpf(0.322, 0.0, t)
	_cockpit_day_fill.light_energy = fill_e; _cockpit_day_fill.visible = (fill_e > 0.005)

func setup_windshield_fx(physics: Node3D, bus_visual: Node3D) -> MeshInstance3D:
	_release_windshield_fx(true)
	if physics == null or bus_visual == null: return null
	_free_node_safe(physics.get_node_or_null("WindshieldFxOverlay"))
	if not ResourceLoader.exists(WINDSHIELD_FX_SHADER_PATH): return null
	var glass_mi: MeshInstance3D = bus_visual.find_child("Glass_Exterior", true, false) as MeshInstance3D
	if glass_mi == null or glass_mi.mesh == null: return null
	var ws_surf: int = -1
	for s_idx: int in range(glass_mi.mesh.get_surface_count()):
		var sm: Material = glass_mi.mesh.surface_get_material(s_idx)
		if sm != null and sm.resource_name.strip_edges().begins_with("mat_glass_windshield"):
			ws_surf = s_idx
			break
	if ws_surf < 0 and glass_mi.mesh.get_surface_count() > 1: ws_surf = 1
	if ws_surf < 0: return null
	var built_mesh: ArrayMesh = _extract_windshield_fx_mesh(glass_mi.mesh, ws_surf, _compute_transform_to_ancestor(glass_mi, physics))
	if built_mesh == null: return null
	var sh: Shader = ResourceLoader.load(WINDSHIELD_FX_SHADER_PATH, "Shader") as Shader
	if sh == null: return null
	_windshield_fx_mesh = built_mesh
	_windshield_fx_mat = ShaderMaterial.new()
	_windshield_fx_mat.shader = sh
	_windshield_fx_mat.render_priority = 2
	_windshield_fx_node = MeshInstance3D.new()
	_windshield_fx_node.name = "WindshieldFxOverlay"
	_windshield_fx_node.mesh = _windshield_fx_mesh
	_windshield_fx_node.material_override = _windshield_fx_mat
	_windshield_fx_node.layers = GameConstants.VISUAL_LAYER_COCKPIT
	_windshield_fx_node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	physics.add_child(_windshield_fx_node)
	update_windshield_fx(0.0, 0.0, 0, 0.0, 0.0)
	return _windshield_fx_node

func set_windshield_fx_visible(is_visible: bool) -> void:
	if _windshield_fx_node != null and is_instance_valid(_windshield_fx_node): _windshield_fx_node.visible = is_visible

func update_windshield_fx(wetness: float, wiper_angle_deg: float, wiper_level: int, wiper_clear_mask: float, night_factor: float) -> void:
	if _windshield_fx_mat == null: return
	var w: float = clampf(wetness, 0.0, 1.0)
	var ang: float = clampf(wiper_angle_deg, 0.0, 73.0)
	var lvl: int = clampi(wiper_level, 0, 3)
	var clr: float = clampf(wiper_clear_mask, 0.0, 1.0)
	var nf: float = clampf(night_factor, 0.0, 1.0)
	if not is_equal_approx(w, _ws_last_wet): _ws_last_wet = w; _windshield_fx_mat.set_shader_parameter("wetness", w)
	if not is_equal_approx(ang, _ws_last_ang): _ws_last_ang = ang; _windshield_fx_mat.set_shader_parameter("wiper_angle_deg", ang)
	if lvl != _ws_last_lvl: _ws_last_lvl = lvl; _windshield_fx_mat.set_shader_parameter("wiper_level", float(lvl))
	if not is_equal_approx(clr, _ws_last_clr): _ws_last_clr = clr; _windshield_fx_mat.set_shader_parameter("wiper_clear_mask", clr)
	if not is_equal_approx(nf, _ws_last_nf): _ws_last_nf = nf; _windshield_fx_mat.set_shader_parameter("night_factor", nf)

func get_windshield_fx_node() -> MeshInstance3D: return _windshield_fx_node if (_windshield_fx_node != null and is_instance_valid(_windshield_fx_node)) else null
func get_windshield_fx_material() -> ShaderMaterial: return _windshield_fx_mat
func get_cockpit_day_fill_light() -> OmniLight3D: return _cockpit_day_fill if (_cockpit_day_fill != null and is_instance_valid(_cockpit_day_fill)) else null


func sync_cabin_lights(mode: int) -> void:
	var m: int = clampi(mode, GameConstants.CabinLightMode.OFF, GameConstants.CabinLightMode.FULL_CABIN)
	var driver_on: bool = (m >= GameConstants.CabinLightMode.DRIVER_DOME)
	var pax_on: bool = (m == GameConstants.CabinLightMode.FULL_CABIN)
	if _cabin_light_driver != null and is_instance_valid(_cabin_light_driver):
		_cabin_light_driver.visible = driver_on
		_cabin_light_driver.light_energy = 1.55 if driver_on else 0.0
	if _cabin_light_passenger != null and is_instance_valid(_cabin_light_passenger):
		_cabin_light_passenger.visible = pax_on
		_cabin_light_passenger.light_energy = 2.20 if pax_on else 0.0
	if _cabin_led_emissive_mat != null:
		_cabin_led_emissive_mat.emission_enabled = pax_on
		_cabin_led_emissive_mat.emission_energy_multiplier = 2.6 if pax_on else 0.0


func _sync_headlight_beams_state() -> void:
	if _headlight_beams_node == null or not is_instance_valid(_headlight_beams_node):
		return
	var beam_on: bool = _last_hl_on or _last_hl_flash
	var is_high: bool = _last_hl_flash or (_last_hl_on and _last_hl_high)
	_headlight_beams_node.visible = beam_on and (not _headlight_beams_1p_mode)
	if not _headlight_beams_node.visible:
		return
	var col: Color = Color(1.0, 0.985, 0.94, 0.21) if is_high else Color(1.0, 0.96, 0.88, 0.13)
	if _headlight_beams_mat is ShaderMaterial:
		var sm: ShaderMaterial = _headlight_beams_mat as ShaderMaterial
		sm.set_shader_parameter("beam_color", col)
		sm.set_shader_parameter("fresnel_power", 2.5 if is_high else 2.8)
	elif _headlight_beams_mat is StandardMaterial3D:
		(_headlight_beams_mat as StandardMaterial3D).albedo_color = Color(col.r, col.g, col.b, 0.42 if is_high else 0.28)
	_headlight_beams_node.scale = Vector3(1.06, 1.06, 1.28) if is_high else Vector3.ONE


func get_shared_livery_material() -> StandardMaterial3D: return _shared_livery_material
func get_cabin_led_emissive_material() -> StandardMaterial3D: return _cabin_led_emissive_mat
func get_default_livery_texture() -> Texture2D: return _default_livery_texture
func get_reflection_probe() -> ReflectionProbe: return _reflection_probe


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
			mi.layers = GameConstants.VISUAL_LAYER_CABIN
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		else:
			mi.layers = GameConstants.VISUAL_LAYER_WORLD
			if (
				nm == "Glass_Exterior"
				or nm.begins_with("Light_")
				or nm.begins_with("Wheel_")
				or nm.begins_with("Wiper_")
				or nm.begins_with("Emblem_")
				or nm.begins_with("Plate_")
				or nm.begins_with("LedBoard_")
				or nm.begins_with("Grille_")
			):
				mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF

		if mi.mesh != null:
			_bind_livery_and_sanitize_mesh(mi, mi.mesh)
	elif node is MultiMeshInstance3D:
		var mmi: MultiMeshInstance3D = node as MultiMeshInstance3D
		mmi.layers = GameConstants.VISUAL_LAYER_CABIN if (is_cabin or mmi.name.begins_with("Cabin")) else GameConstants.VISUAL_LAYER_WORLD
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
		if not (mat is StandardMaterial3D):
			continue

		var std: StandardMaterial3D = mat as StandardMaterial3D
		var mat_name: String = std.resource_name.strip_edges()
		var fmt: int = mesh_res.surface_get_format(s_idx)

		if mat_name.begins_with("mat_cpv2_"):
			if _material_has_attr_mismatch(std, fmt):
				_apply_calibrated_override(mi, s_idx, std.duplicate() as StandardMaterial3D, fmt)
			continue

		if (mi.name == "Cabin_Ceiling_LED" or mi.name == "Cabin_Overhead_Racks") and mat_name == "mat_cockpit_ui_atlas":
			if _cabin_led_emissive_mat == null:
				_cabin_led_emissive_mat = std.duplicate() as StandardMaterial3D
				_cabin_led_emissive_mat.resource_name = "mat_cabin_ceiling_led"
				_cabin_led_emissive_mat.cull_mode = BaseMaterial3D.CULL_BACK
				_cabin_led_emissive_mat.emission_enabled = false
				_cabin_led_emissive_mat.emission_energy_multiplier = 0.0
			_sanitize_single_material(_cabin_led_emissive_mat, fmt)
			mi.set_surface_override_material(s_idx, _cabin_led_emissive_mat)
			_cabin_led_meshes.append(mi)
			_cabin_led_surfaces.append(s_idx)
			continue

		if mat_name == "livery_body" or mat_name.begins_with("livery_body"):
			if _shared_livery_material == null:
				_shared_livery_material = std.duplicate() as StandardMaterial3D
				_shared_livery_material.resource_name = "livery_body"
				_shared_livery_material.cull_mode = BaseMaterial3D.CULL_BACK
				_shared_livery_material.metallic = 0.20
				_shared_livery_material.roughness = 0.19
				_shared_livery_material.metallic_specular = 0.62
				_shared_livery_material.clearcoat_enabled = true
				_shared_livery_material.clearcoat = 1.0
				_shared_livery_material.clearcoat_roughness = 0.04
				_shared_livery_material.ao_light_affect = maxf(_shared_livery_material.ao_light_affect, 0.78)
				_default_livery_texture = _shared_livery_material.albedo_texture
			_sanitize_single_material(_shared_livery_material, fmt)
			mi.set_surface_override_material(s_idx, _shared_livery_material)
			_livery_bound_meshes.append(mi)
			_livery_bound_surfaces.append(s_idx)
			continue

		if mat_name == "mat_glass_windshield" or mat_name.begins_with("mat_glass_windshield"):
			if _shared_glass_windshield_mat == null:
				_shared_glass_windshield_mat = _build_glass_mat(std, "mat_glass_windshield", Color(0.05, 0.07, 0.08, 0.135))
			_apply_calibrated_override(mi, s_idx, _shared_glass_windshield_mat, fmt)
			continue

		if mat_name == "mat_glass_tinted" or mat_name.begins_with("mat_glass_tinted"):
			if _shared_glass_tinted_mat == null:
				_shared_glass_tinted_mat = _build_glass_mat(std, "mat_glass_tinted", Color(0.04, 0.06, 0.08, 0.34))
			_apply_calibrated_override(mi, s_idx, _shared_glass_tinted_mat, fmt)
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
			_apply_calibrated_override(mi, s_idx, _shared_trim_black_mat, fmt)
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
			_apply_calibrated_override(mi, s_idx, _shared_dash_vinyl_mat, fmt)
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
			_apply_calibrated_override(mi, s_idx, _shared_dash_trim_mat, fmt)
			continue

		if _material_has_attr_mismatch(std, fmt):
			var fixed: StandardMaterial3D = std.duplicate() as StandardMaterial3D
			_apply_calibrated_override(mi, s_idx, fixed, fmt)


func _build_glass_mat(src: StandardMaterial3D, res_name: String, col: Color) -> StandardMaterial3D:
	var mat: StandardMaterial3D = src.duplicate() as StandardMaterial3D
	mat.resource_name = res_name
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.albedo_color = col
	mat.roughness = 0.025
	mat.metallic = 0.04
	mat.metallic_specular = 0.92
	mat.clearcoat_enabled = true
	mat.clearcoat = 0.95
	mat.clearcoat_roughness = 0.02
	mat.cull_mode = BaseMaterial3D.CULL_BACK
	return mat


func _compute_transform_to_ancestor(node: Node3D, ancestor: Node3D) -> Transform3D:
	var xf: Transform3D = Transform3D.IDENTITY
	var cur: Node = node
	while cur != null and cur != ancestor:
		if cur is Node3D:
			xf = (cur as Node3D).transform * xf
		cur = cur.get_parent()
	return xf


func _extract_windshield_fx_mesh(mesh_res: Mesh, surf_idx: int, rel_xf: Transform3D) -> ArrayMesh:
	var arrays: Array = mesh_res.surface_get_arrays(surf_idx)
	if arrays.size() <= Mesh.ARRAY_VERTEX:
		return null
	var verts: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX] as PackedVector3Array
	if verts.is_empty():
		return null
	var norms: PackedVector3Array = arrays[Mesh.ARRAY_NORMAL] as PackedVector3Array if arrays[Mesh.ARRAY_NORMAL] is PackedVector3Array else PackedVector3Array()
	var indices: PackedInt32Array = arrays[Mesh.ARRAY_INDEX] as PackedInt32Array if arrays[Mesh.ARRAY_INDEX] is PackedInt32Array else PackedInt32Array()
	var tri_total: int = (indices.size() / 3) if not indices.is_empty() else (verts.size() / 3)
	if tri_total <= 0:
		return null
	var n_basis: Basis = rel_xf.basis.inverse().transposed()
	for pass_idx: int in range(2):
		var st := SurfaceTool.new()
		st.begin(Mesh.PRIMITIVE_TRIANGLES)
		var added_tris: int = 0
		for ti: int in range(tri_total):
			var i0: int = indices[ti * 3] if not indices.is_empty() else ti * 3
			var i1: int = indices[ti * 3 + 1] if not indices.is_empty() else ti * 3 + 1
			var i2: int = indices[ti * 3 + 2] if not indices.is_empty() else ti * 3 + 2
			var v0: Vector3 = rel_xf * verts[i0]
			var v1: Vector3 = rel_xf * verts[i1]
			var v2: Vector3 = rel_xf * verts[i2]
			if v0.z >= -5.25 or v1.z >= -5.25 or v2.z >= -5.25:
				continue
			var n0: Vector3 = (n_basis * norms[i0]).normalized() if i0 < norms.size() else Vector3.BACK
			var n1: Vector3 = (n_basis * norms[i1]).normalized() if i1 < norms.size() else Vector3.BACK
			var n2: Vector3 = (n_basis * norms[i2]).normalized() if i2 < norms.size() else Vector3.BACK
			var avg_nz: float = (n0.z + n1.z + n2.z) / 3.0
			# Pass 0 isolates inner (+Z) single-layer windshield pane (no double-layer raindrop ghosting)
			if pass_idx == 0 and avg_nz <= 0.35:
				continue
			if pass_idx == 1 and absf(avg_nz) <= 0.35:
				continue
			for k: int in range(3):
				var vp: Vector3 = (v0 if k == 0 else (v1 if k == 1 else v2)) + Vector3(0.0, 0.0, 0.006)
				var np: Vector3 = n0 if k == 0 else (n1 if k == 1 else n2)
				if np.z < 0.0:
					np = -np
				st.set_normal(np)
				st.set_uv(Vector2(clampf((vp.x + 1.18) / 2.36, 0.0, 1.0), clampf((vp.y - 1.25) / 1.52, 0.0, 1.0)))
				st.add_vertex(vp)
			added_tris += 1
		if added_tris > 0:
			return st.commit()
	return null


func _apply_calibrated_override(mi: MeshInstance3D, s_idx: int, mat: StandardMaterial3D, fmt: int) -> void:
	_sanitize_single_material(mat, fmt)
	mi.set_surface_override_material(s_idx, mat)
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


func _ensure_headlight_center_node(physics: Node3D, local_pos: Vector3) -> SpotLight3D:
	var sl: SpotLight3D = physics.get_node_or_null("HeadlightSpot_Center") as SpotLight3D
	if sl == null:
		sl = SpotLight3D.new(); sl.name = "HeadlightSpot_Center"; physics.add_child(sl)
	sl.position = local_pos; sl.rotation_degrees = Vector3(-5.0, 0.0, 0.0)
	sl.shadow_enabled = false; sl.layers = GameConstants.VISUAL_LAYER_WORLD_DETAIL
	sl.light_cull_mask = GameConstants.VISUAL_LAYER_WORLD | GameConstants.VISUAL_LAYER_WORLD_DETAIL
	sl.light_color = Color(1.0, 0.975, 0.92, 1.0); sl.spot_range = 70.0; sl.spot_angle = 44.0
	sl.spot_attenuation = 0.85; sl.light_energy = 0.0; sl.light_projector = null; sl.visible = false
	return sl

func _setup_headlight_beams_mesh(physics: Node3D, pos_l: Vector3, pos_r: Vector3) -> void:
	_release_headlight_beams(true)
	_free_node_safe(physics.get_node_or_null("HeadlightBeamsMesh"))
	var beam_origin := Vector3(0.0, 0.5 * (pos_l.y + pos_r.y), minf(pos_l.z, pos_r.z))
	_headlight_beams_mesh = _build_headlight_beams_mesh(pos_l, pos_r, beam_origin)
	if ResourceLoader.exists(HEADLIGHT_BEAM_SHADER_PATH):
		var sh: Shader = ResourceLoader.load(HEADLIGHT_BEAM_SHADER_PATH, "Shader") as Shader
		if sh != null:
			var sm := ShaderMaterial.new()
			sm.shader = sh; sm.render_priority = 1
			sm.set_shader_parameter("beam_color", Color(1.0, 0.96, 0.88, 0.13))
			sm.set_shader_parameter("fresnel_power", 2.8); sm.set_shader_parameter("length_power", 1.9)
			_headlight_beams_mat = sm
	if _headlight_beams_mat == null:
		var fb := StandardMaterial3D.new()
		fb.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA; fb.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		fb.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED; fb.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
		fb.cull_mode = BaseMaterial3D.CULL_BACK; fb.vertex_color_use_as_albedo = true; fb.render_priority = 1
		fb.albedo_color = Color(1.0, 0.96, 0.88, 0.28)
		_headlight_beams_mat = fb
	_headlight_beams_node = MeshInstance3D.new()
	_headlight_beams_node.name = "HeadlightBeamsMesh"; _headlight_beams_node.position = beam_origin
	_headlight_beams_node.mesh = _headlight_beams_mesh; _headlight_beams_node.material_override = _headlight_beams_mat
	_headlight_beams_node.layers = GameConstants.VISUAL_LAYER_WORLD_DETAIL
	_headlight_beams_node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_headlight_beams_node.visible = false
	physics.add_child(_headlight_beams_node)


func _build_headlight_beams_mesh(pos_l: Vector3, pos_r: Vector3, beam_origin: Vector3) -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var pitch_rad: float = deg_to_rad(5.0)
	var fwd := Vector3(0.0, -sin(pitch_rad), -cos(pitch_rad))
	var up := Vector3(0.0, cos(pitch_rad), -sin(pitch_rad))
	var ring_t: PackedFloat32Array = PackedFloat32Array([0.0, 0.14, 0.36, 0.68, 1.0])
	var ring_a: PackedFloat32Array = PackedFloat32Array([0.85, 1.0, 0.72, 0.34, 0.0])
	for origin_local: Vector3 in [pos_l - beam_origin, pos_r - beam_origin]:
		for seg: int in range(ring_t.size() - 1):
			var t0: float = ring_t[seg]; var t1: float = ring_t[seg + 1]
			var c0: Vector3 = origin_local + fwd * (11.5 * t0)
			var c1: Vector3 = origin_local + fwd * (11.5 * t1)
			var r0: float = lerpf(0.13, 0.86, t0); var r1: float = lerpf(0.13, 0.86, t1)
			var col0 := Color(1.0, 1.0, 1.0, ring_a[seg]); var col1 := Color(1.0, 1.0, 1.0, ring_a[seg + 1])
			for s: int in range(16):
				var u0: float = float(s) / 16.0; var u1: float = float(s + 1) / 16.0
				var a0: float = TAU * u0; var a1: float = TAU * float((s + 1) % 16) / 16.0
				var d0: Vector3 = Vector3.RIGHT * cos(a0) + up * sin(a0)
				var d1: Vector3 = Vector3.RIGHT * cos(a1) + up * sin(a1)
				var p00: Vector3 = c0 + d0 * r0; var p10: Vector3 = c0 + d1 * r0
				var p01: Vector3 = c1 + d0 * r1; var p11: Vector3 = c1 + d1 * r1
				# Outward-facing CW winding for CULL_BACK volumetric Fresnel fade
				st.set_color(col0); st.set_normal(d0); st.set_uv(Vector2(u0, t0)); st.add_vertex(p00)
				st.set_color(col0); st.set_normal(d1); st.set_uv(Vector2(u1, t0)); st.add_vertex(p10)
				st.set_color(col1); st.set_normal(d1); st.set_uv(Vector2(u1, t1)); st.add_vertex(p11)
				st.set_color(col0); st.set_normal(d0); st.set_uv(Vector2(u0, t0)); st.add_vertex(p00)
				st.set_color(col1); st.set_normal(d1); st.set_uv(Vector2(u1, t1)); st.add_vertex(p11)
				st.set_color(col1); st.set_normal(d0); st.set_uv(Vector2(u0, t1)); st.add_vertex(p01)
	return st.commit()


func _ensure_cabin_light_node(physics: Node3D, node_name: String, local_pos: Vector3, col: Color, range_m: float, atten: float, cull_mask: int) -> OmniLight3D:
	var ol: OmniLight3D = physics.get_node_or_null(node_name) as OmniLight3D
	if ol == null:
		ol = OmniLight3D.new()
		ol.name = node_name
		physics.add_child(ol)
	ol.position = local_pos; ol.shadow_enabled = false; ol.light_color = col
	ol.omni_range = range_m; ol.omni_attenuation = atten
	ol.layers = cull_mask; ol.light_cull_mask = cull_mask
	ol.light_energy = 0.0; ol.visible = false
	return ol


func _as_vec3(v: Variant, fallback: Vector3) -> Vector3:
	if v is Array and (v as Array).size() >= 3:
		var a: Array = v as Array
		return Vector3(float(a[0]), float(a[1]), float(a[2]))
	return fallback
