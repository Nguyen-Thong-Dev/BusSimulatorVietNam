extends RefCounted

# BusVisual Single-Pass PBR Material Calibrator, Vertex-Attribute Sanitizer & Visual Attachments (v0.1.20)
# Calibrates livery_body clearcoat/metallic/roughness, neutral glazing & charcoal cabin PBR
# (v0.1.14 Anti-Blue-Veil), preserves authored Cockpit v2 PBR (mat_cpv2_*), procedural grain normal,
# selective SteeringWheel shadows, VISUAL_LAYER_* masks, 0 mismatches, BusReflectionProbe & Bi-LED.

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
var _headlight_l: SpotLight3D = null
var _headlight_r: SpotLight3D = null
var _cabin_light_driver: OmniLight3D = null
var _cabin_light_passenger: OmniLight3D = null


func cleanup() -> void:
	clear_livery_bindings()
	if _procedural_cabin_grain_normal != null:
		_procedural_cabin_grain_normal.noise = null
		_procedural_cabin_grain_normal = null
	_default_livery_texture = null
	if _contact_shadow_mat != null:
		_contact_shadow_mat.albedo_texture = null
	_contact_shadow_mat = null
	_contact_shadow = null
	if _reflection_probe != null and is_instance_valid(_reflection_probe):
		_reflection_probe.visible = false
	_reflection_probe = null
	_headlight_l = null
	_headlight_r = null
	if _cabin_light_driver != null and is_instance_valid(_cabin_light_driver):
		_cabin_light_driver.visible = false
		_cabin_light_driver.light_energy = 0.0
	_cabin_light_driver = null
	if _cabin_light_passenger != null and is_instance_valid(_cabin_light_passenger):
		_cabin_light_passenger.visible = false
		_cabin_light_passenger.light_energy = 0.0
	_cabin_light_passenger = null


func clear_livery_bindings() -> void:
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
	for i: int in range(_cabin_led_meshes.size()):
		var lmi: MeshInstance3D = _cabin_led_meshes[i]
		if lmi != null and is_instance_valid(lmi):
			lmi.set_surface_override_material(_cabin_led_surfaces[i], null)
	_cabin_led_meshes.clear()
	_cabin_led_surfaces.clear()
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
	_cabin_led_emissive_mat = null


func calibrate_bus_visual(bus_visual: Node3D) -> void:
	if bus_visual == null:
		return
	clear_livery_bindings()
	var cockpit_set: Dictionary = {}
	for cn: String in COCKPIT_NODE_NAMES:
		cockpit_set[cn] = true
	_calibrate_recursive(bus_visual, false, false, cockpit_set)


func count_material_attribute_mismatches(bus_visual: Node3D) -> int:
	if bus_visual == null:
		return 0
	return _count_mismatches_recursive(bus_visual)


func setup_reflection_probe(physics: Node3D) -> ReflectionProbe:
	if physics == null:
		return null
	if _reflection_probe != null and is_instance_valid(_reflection_probe):
		var prev_p: Node = _reflection_probe.get_parent()
		if prev_p != null:
			prev_p.remove_child(_reflection_probe)
		_reflection_probe.free()
		_reflection_probe = null

	var existing: Node = physics.get_node_or_null("BusReflectionProbe")
	if existing != null and is_instance_valid(existing):
		physics.remove_child(existing)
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
	physics.add_child(_reflection_probe)
	return _reflection_probe


func setup_contact_shadow_ao(physics: Node3D, bus_data: Dictionary) -> MeshInstance3D:
	if physics == null:
		return null
	if _contact_shadow != null and is_instance_valid(_contact_shadow):
		var p: Node = _contact_shadow.get_parent()
		if p != null:
			p.remove_child(_contact_shadow)
		_contact_shadow.free()
		_contact_shadow = null
	var existing: Node = physics.get_node_or_null("ContactShadowAO")
	if existing != null and is_instance_valid(existing):
		physics.remove_child(existing)
		existing.free()

	var ao_path: String = str(bus_data.get("contact_ao_path", "res://assets/textures/vehicles/bus_contact_ao.png"))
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
	physics.add_child(_contact_shadow)
	return _contact_shadow


func setup_headlight_spotlights(physics: Node3D, bus_data: Dictionary) -> void:
	if physics == null:
		return
	var optics: Dictionary = bus_data.get("optics", {}) as Dictionary if bus_data.get("optics") is Dictionary else {}
	var pos_l: Vector3 = _as_vec3(optics.get("headlight_l"), Vector3(-0.95, 0.78, -5.92))
	var pos_r: Vector3 = _as_vec3(optics.get("headlight_r"), Vector3(0.95, 0.78, -5.92))
	_headlight_l = _ensure_headlight_node(physics, "HeadlightSpot_L", pos_l, -2.5)
	_headlight_r = _ensure_headlight_node(physics, "HeadlightSpot_R", pos_r, 2.5)


func sync_headlights(headlights_on: bool, high_beam_on: bool, flash_high_beam: bool = false) -> void:
	var beam_on: bool = headlights_on or flash_high_beam
	var is_high: bool = flash_high_beam or (headlights_on and high_beam_on)
	var energy: float = 22.0 if is_high else (10.0 if beam_on else 0.0)
	var range_m: float = 185.0 if is_high else 85.0
	var angle_deg: float = 50.0 if is_high else 42.0
	var atten: float = 0.68 if is_high else 0.85
	var col: Color = Color(1.0, 0.985, 0.95, 1.0) if is_high else Color(1.0, 0.97, 0.91, 1.0)
	var pitch_deg: float = -1.6 if is_high else -4.5
	_apply_headlight_beam(_headlight_l, beam_on, energy, range_m, angle_deg, atten, col, pitch_deg)
	_apply_headlight_beam(_headlight_r, beam_on, energy, range_m, angle_deg, atten, col, pitch_deg)


func setup_cabin_lights(physics: Node3D) -> void:
	if physics == null:
		return
	_cabin_light_driver = _ensure_cabin_light_node(
		physics, "CabinLight_Driver", Vector3(-0.35, 2.78, -4.35),
		Color(1.0, 0.93, 0.80, 1.0), 4.4, 1.05,
		GameConstants.VISUAL_LAYER_COCKPIT | GameConstants.VISUAL_LAYER_WORLD
	)
	_cabin_light_passenger = _ensure_cabin_light_node(
		physics, "CabinLight_Passenger", Vector3(0.0, 2.85, 0.20),
		Color(1.0, 0.94, 0.84, 1.0), 9.5, 0.95,
		GameConstants.VISUAL_LAYER_WORLD
	)
	sync_cabin_lights(GameConstants.CabinLightMode.OFF)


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


func _apply_headlight_beam(sl: SpotLight3D, on: bool, energy: float, range_m: float, angle_deg: float, atten: float, col: Color, pitch_deg: float) -> void:
	if sl == null or not is_instance_valid(sl):
		return
	sl.visible = on
	sl.light_energy = energy
	if not on:
		return
	sl.spot_range = range_m
	sl.spot_angle = angle_deg
	sl.spot_attenuation = atten
	sl.light_color = col
	sl.rotation_degrees.x = pitch_deg


func get_shared_livery_material() -> StandardMaterial3D:
	return _shared_livery_material


func get_cabin_led_emissive_material() -> StandardMaterial3D:
	return _cabin_led_emissive_mat


func get_default_livery_texture() -> Texture2D:
	return _default_livery_texture


func get_reflection_probe() -> ReflectionProbe:
	return _reflection_probe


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
				_shared_glass_windshield_mat = _build_glass_mat(std, "mat_glass_windshield", Color(0.08, 0.09, 0.10, 0.14))
			_apply_calibrated_override(mi, s_idx, _shared_glass_windshield_mat, fmt)
			continue

		if mat_name == "mat_glass_tinted" or mat_name.begins_with("mat_glass_tinted"):
			if _shared_glass_tinted_mat == null:
				_shared_glass_tinted_mat = _build_glass_mat(std, "mat_glass_tinted", Color(0.06, 0.08, 0.09, 0.32))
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
	mat.roughness = 0.04
	mat.metallic = 0.04
	mat.metallic_specular = 0.85
	mat.clearcoat_enabled = true
	mat.clearcoat = 0.80
	mat.clearcoat_roughness = 0.04
	mat.cull_mode = BaseMaterial3D.CULL_BACK
	return mat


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


func _ensure_headlight_node(physics: Node3D, node_name: String, local_pos: Vector3, yaw_deg: float) -> SpotLight3D:
	var sl: SpotLight3D = physics.get_node_or_null(node_name) as SpotLight3D
	if sl == null:
		sl = SpotLight3D.new()
		sl.name = node_name
		physics.add_child(sl)
	sl.position = local_pos
	sl.rotation_degrees = Vector3(-4.5, yaw_deg, 0.0)
	sl.shadow_enabled = false
	sl.light_color = Color(1.0, 0.97, 0.91, 1.0)
	sl.spot_range = 85.0
	sl.spot_angle = 42.0
	sl.spot_attenuation = 0.85
	sl.light_energy = 0.0
	sl.visible = false
	return sl


func _ensure_cabin_light_node(
	physics: Node3D,
	node_name: String,
	local_pos: Vector3,
	col: Color,
	range_m: float,
	atten: float,
	cull_mask: int
) -> OmniLight3D:
	var ol: OmniLight3D = physics.get_node_or_null(node_name) as OmniLight3D
	if ol == null:
		ol = OmniLight3D.new()
		ol.name = node_name
		physics.add_child(ol)
	ol.position = local_pos
	ol.shadow_enabled = false
	ol.light_color = col
	ol.omni_range = range_m
	ol.omni_attenuation = atten
	ol.light_cull_mask = cull_mask
	ol.light_energy = 0.0
	ol.visible = false
	return ol


func _as_vec3(v: Variant, fallback: Vector3) -> Vector3:
	if v is Array and (v as Array).size() >= 3:
		var a: Array = v as Array
		return Vector3(float(a[0]), float(a[1]), float(a[2]))
	return fallback
