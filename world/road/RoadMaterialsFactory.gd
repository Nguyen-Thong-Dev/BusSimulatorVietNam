extends RefCounted

# Shared Road, Yard, Terrain, Curb, Guardrail & Lamp PBR/Shader Material Factory
# plus Runtime Wetness, Quality Tier & Night-Lighting Updates.

const _GC := preload("res://core/GameConstants.gd")

const SHADER_ROAD_ASPHALT: String = "res://shaders/vn_road_asphalt.gdshader"
const SHADER_ROAD_MARKINGS: String = "res://shaders/vn_road_markings.gdshader"
const SHADER_TERRAIN_SPLAT: String = "res://shaders/vn_terrain_splat.gdshader"

const TEX_ASPHALT_ALBEDO: String = "res://assets/textures/world/asphalt_albedo.jpg"
const TEX_ASPHALT_NORMAL: String = "res://assets/textures/world/asphalt_normal.png"
const TEX_ASPHALT_ROUGH_PUDDLE: String = "res://assets/textures/world/asphalt_rough_puddle.png"
const TEX_ASPHALT_ROUGH: String = "res://assets/textures/world/asphalt_roughness.png"
const TEX_YARD_CONCRETE_ALBEDO: String = "res://assets/textures/world/yard_concrete_albedo.jpg"
const TEX_YARD_CONCRETE_NORMAL: String = "res://assets/textures/world/yard_concrete_normal.png"
const TEX_SIDEWALK_ALBEDO: String = "res://assets/textures/world/sidewalk_terrazzo_albedo.jpg"
const TEX_SIDEWALK_NORMAL: String = "res://assets/textures/world/sidewalk_terrazzo_normal.png"
const TEX_CURB_ALBEDO: String = "res://assets/textures/world/curb_concrete_albedo.jpg"
const TEX_GRASS_ALBEDO: String = "res://assets/textures/world/grass_tropical_albedo.jpg"
const TEX_DIRT_ALBEDO: String = "res://assets/textures/world/dirt_laterite_albedo.jpg"
const TEX_ROCK_ALBEDO: String = "res://assets/textures/world/rock_cliff_albedo.jpg"
const TEX_ROCK_NORMAL: String = "res://assets/textures/world/rock_cliff_normal.png"
const TEX_TERRAIN_DETAIL_NORMAL: String = "res://assets/textures/world/terrain_detail_normal.png"
const TEX_VN_BRICK_SW_ALBEDO: String = "res://assets/world_vn/textures/vn_sidewalk_brick_albedo.jpg"
const TEX_VN_BRICK_SW_NORMAL: String = "res://assets/world_vn/textures/vn_sidewalk_brick_normal.png"
const TEX_LAMP_ROAD_GLOW: String = "res://assets/textures/world/lamp_road_glow.png"

const VIS_RANGE_FINE_DETAILS_M: float = 210.0
const VIS_RANGE_EDGE_BARRIERS_M: float = 280.0
const VIS_RANGE_TALL_PROPS_M: float = 310.0
const VIS_RANGE_CANOPY_M: float = 420.0
const VIS_RANGE_ROAD_TERRAIN_M: float = 520.0
const VIS_RANGE_INFINITE_M: float = 0.0

const DRAW_DIST_SCALE_NEAR: float = 0.72
const DRAW_DIST_SCALE_MEDIUM: float = 1.00
const DRAW_DIST_SCALE_FAR: float = 1.35
const META_BASE_VIS_RANGE_END: StringName = &"bsvn_base_vis_range_end"

var mat_asphalt: Material = null
var mat_yard_concrete: Material = null
var mat_markings: Material = null
var mat_speed_bump: StandardMaterial3D = null
var mat_median: StandardMaterial3D = null
var mat_terrain: Material = null
var mat_curb: StandardMaterial3D = null
var mat_sidewalk: StandardMaterial3D = null
var mat_vn_brick_sidewalk: StandardMaterial3D = null
var mat_gravel_shoulder: StandardMaterial3D = null
var mat_gutter: StandardMaterial3D = null
var mat_guardrail: StandardMaterial3D = null
var mat_delineator: StandardMaterial3D = null
var mat_lamp_emissive: StandardMaterial3D = null
var mat_lamp_road_glow: StandardMaterial3D = null

var night_factor: float = 0.0
var wetness: float = 0.0
var graphics_quality: String = "high"
var quality_tier: int = 2
var draw_distance_mode: String = "medium"
var draw_distance_scale: float = DRAW_DIST_SCALE_MEDIUM
var world_origin_offset: Vector3 = Vector3.ZERO


func clear_materials() -> void:
	mat_asphalt = null; mat_yard_concrete = null; mat_markings = null; mat_speed_bump = null
	mat_median = null; mat_terrain = null; mat_curb = null; mat_sidewalk = null
	mat_vn_brick_sidewalk = null; mat_gravel_shoulder = null; mat_gutter = null
	mat_guardrail = null; mat_delineator = null; mat_lamp_emissive = null; mat_lamp_road_glow = null
	world_origin_offset = Vector3.ZERO


func init_shared_materials() -> void:
	var road_shader: Shader = _load_shader_safe(SHADER_ROAD_ASPHALT)
	var markings_shader: Shader = _load_shader_safe(SHADER_ROAD_MARKINGS)
	var terrain_shader: Shader = _load_shader_safe(SHADER_TERRAIN_SPLAT)

	var asphalt_alb: Texture2D = _load_texture_safe(TEX_ASPHALT_ALBEDO)
	var asphalt_nrm: Texture2D = _load_texture_safe(TEX_ASPHALT_NORMAL)
	var asphalt_rp: Texture2D = _load_texture_safe(TEX_ASPHALT_ROUGH_PUDDLE)
	var asphalt_rough: Texture2D = _load_texture_safe(TEX_ASPHALT_ROUGH)
	var yard_alb: Texture2D = _load_texture_safe(TEX_YARD_CONCRETE_ALBEDO)
	var yard_nrm: Texture2D = _load_texture_safe(TEX_YARD_CONCRETE_NORMAL)
	var sidewalk_alb: Texture2D = _load_texture_safe(TEX_SIDEWALK_ALBEDO)
	var sidewalk_nrm: Texture2D = _load_texture_safe(TEX_SIDEWALK_NORMAL)
	var curb_alb: Texture2D = _load_texture_safe(TEX_CURB_ALBEDO)
	var grass_alb: Texture2D = _load_texture_safe(TEX_GRASS_ALBEDO)
	var dirt_alb: Texture2D = _load_texture_safe(TEX_DIRT_ALBEDO)
	var rock_alb: Texture2D = _load_texture_safe(TEX_ROCK_ALBEDO)
	var rock_nrm: Texture2D = _load_texture_safe(TEX_ROCK_NORMAL)
	var detail_nrm: Texture2D = _load_texture_safe(TEX_TERRAIN_DETAIL_NORMAL)

	mat_asphalt = _build_road_material(
		road_shader, asphalt_alb, asphalt_nrm, asphalt_rp, asphalt_rough,
		0.0, 0.60, 0.84, 0.06, Color(1.0, 1.0, 1.0, 1.0), Color(0.28, 0.29, 0.31, 1.0)
	)
	mat_yard_concrete = _build_road_material(
		road_shader, yard_alb, yard_nrm, asphalt_rp, asphalt_rough,
		1.0, 0.56, 0.84, 0.045, Color(1.0, 1.0, 0.98, 1.0), Color(0.54, 0.53, 0.50, 1.0)
	)
	mat_terrain = _build_terrain_material(
		terrain_shader, dirt_alb, grass_alb, rock_alb, detail_nrm, rock_nrm, asphalt_rough
	)

	mat_curb = _build_textured_std_mat(
		curb_alb, yard_nrm, 0.89, 0.48, Color(0.98, 0.98, 0.96, 1.0), Color(0.76, 0.75, 0.72, 1.0), 0.22
	)
	mat_sidewalk = _build_textured_std_mat(
		sidewalk_alb, sidewalk_nrm, 0.87, 0.52, Color(0.98, 0.98, 0.96, 1.0), Color(0.62, 0.60, 0.56, 1.0), 0.23
	)
	mat_vn_brick_sidewalk = make_vn_brick_sidewalk_material()
	mat_gravel_shoulder = make_gravel_shoulder_material()
	mat_gutter = _build_textured_std_mat(
		yard_alb, yard_nrm, 0.90, 0.52, Color(0.84, 0.81, 0.75, 1.0), Color(0.46, 0.44, 0.40, 1.0), 0.22
	)
	mat_median = _build_textured_std_mat(
		yard_alb, yard_nrm, 0.91, 0.50, Color(0.98, 0.96, 0.93, 1.0), Color(0.86, 0.84, 0.80, 1.0), 0.21
	)

	mat_markings = _build_markings_material(markings_shader, asphalt_nrm, asphalt_rp)

	mat_speed_bump = StandardMaterial3D.new()
	mat_speed_bump.vertex_color_use_as_albedo = true; mat_speed_bump.albedo_color = Color.WHITE
	mat_speed_bump.metallic = 0.04; mat_speed_bump.roughness = 0.54; mat_speed_bump.emission_enabled = true
	mat_speed_bump.emission = Color(0.42, 0.34, 0.04, 1.0); mat_speed_bump.emission_energy_multiplier = 0.14

	mat_guardrail = StandardMaterial3D.new()
	mat_guardrail.vertex_color_use_as_albedo = true; mat_guardrail.albedo_color = Color(0.74, 0.76, 0.78, 1.0)
	mat_guardrail.metallic = 0.68; mat_guardrail.roughness = 0.42

	mat_delineator = StandardMaterial3D.new()
	mat_delineator.vertex_color_use_as_albedo = true; mat_delineator.albedo_color = Color.WHITE
	mat_delineator.metallic = 0.05; mat_delineator.roughness = 0.25; mat_delineator.emission_enabled = true
	mat_delineator.emission = Color(0.95, 0.30, 0.18, 1.0); mat_delineator.emission_energy_multiplier = 0.10

	mat_lamp_emissive = StandardMaterial3D.new()
	mat_lamp_emissive.albedo_color = Color(1.0, 0.94, 0.78, 1.0); mat_lamp_emissive.roughness = 0.20
	mat_lamp_emissive.emission_enabled = true; mat_lamp_emissive.emission = Color(1.0, 0.86, 0.56, 1.0)
	mat_lamp_emissive.emission_energy_multiplier = 1.2

	mat_lamp_road_glow = StandardMaterial3D.new()
	mat_lamp_road_glow.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat_lamp_road_glow.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat_lamp_road_glow.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	mat_lamp_road_glow.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
	mat_lamp_road_glow.cull_mode = BaseMaterial3D.CULL_BACK
	mat_lamp_road_glow.render_priority = 1
	mat_lamp_road_glow.albedo_texture = _load_texture_safe(TEX_LAMP_ROAD_GLOW)
	mat_lamp_road_glow.albedo_color = Color(1.0, 0.85, 0.56, 0.0)


func make_vn_brick_sidewalk_material() -> StandardMaterial3D:
	var alb: Texture2D = _load_texture_safe(TEX_VN_BRICK_SW_ALBEDO)
	var nrm: Texture2D = _load_texture_safe(TEX_VN_BRICK_SW_NORMAL)
	if alb == null:
		alb = _load_texture_safe(TEX_SIDEWALK_ALBEDO)
		nrm = _load_texture_safe(TEX_SIDEWALK_NORMAL)
	var m: StandardMaterial3D = _build_textured_std_mat(
		alb, nrm, 0.90, 0.58, Color(0.94, 0.92, 0.90, 1.0), Color(0.76, 0.50, 0.45, 1.0), 0.22
	)
	m.uv1_scale = Vector3(0.38, 0.38, 1.0)
	return m


func make_gravel_shoulder_material() -> StandardMaterial3D:
	var alb: Texture2D = _load_texture_safe(TEX_ROCK_ALBEDO)
	if alb == null:
		alb = _load_texture_safe(TEX_YARD_CONCRETE_ALBEDO)
	var nrm: Texture2D = _load_texture_safe(TEX_TERRAIN_DETAIL_NORMAL)
	var m: StandardMaterial3D = _build_textured_std_mat(
		alb, nrm, 0.92, 0.65, Color(0.86, 0.84, 0.79, 1.0), Color(0.58, 0.56, 0.52, 1.0), 0.21
	)
	m.uv1_scale = Vector3(1.10, 1.10, 1.0)
	return m


func get_material_by_key(mat_key: String) -> Material:
	match mat_key:
		"asphalt": return mat_asphalt
		"yard_concrete": return mat_yard_concrete
		"markings": return mat_markings
		"speed_bump": return mat_speed_bump
		"median": return mat_median
		"terrain": return mat_terrain
		"curb": return mat_curb
		"sidewalk": return mat_sidewalk
		"vn_brick_sidewalk": return mat_vn_brick_sidewalk
		"gravel_shoulder": return mat_gravel_shoulder
		"gutter": return mat_gutter
		"guardrail": return mat_guardrail
		"delineator": return mat_delineator
		"lamp_road_glow": return mat_lamp_road_glow
		_: return null


func set_wetness(wet: float) -> void:
	wetness = clampf(wet, 0.0, 1.0)
	if mat_asphalt is ShaderMaterial:
		(mat_asphalt as ShaderMaterial).set_shader_parameter("wetness", wetness)
	elif mat_asphalt is StandardMaterial3D:
		var m_a: StandardMaterial3D = mat_asphalt as StandardMaterial3D
		m_a.roughness = lerpf(0.84, 0.30, wetness)
		m_a.metallic = lerpf(0.0, 0.08, wetness)
	if mat_yard_concrete is ShaderMaterial:
		(mat_yard_concrete as ShaderMaterial).set_shader_parameter("wetness", wetness)
	elif mat_yard_concrete is StandardMaterial3D:
		(mat_yard_concrete as StandardMaterial3D).roughness = lerpf(0.82, 0.32, wetness)
	if mat_terrain is ShaderMaterial:
		(mat_terrain as ShaderMaterial).set_shader_parameter("wetness", wetness)
	elif mat_terrain is StandardMaterial3D:
		(mat_terrain as StandardMaterial3D).roughness = lerpf(0.85, 0.50, wetness)
	if mat_markings is ShaderMaterial:
		(mat_markings as ShaderMaterial).set_shader_parameter("wetness", wetness)
	elif mat_markings is StandardMaterial3D:
		(mat_markings as StandardMaterial3D).roughness = lerpf(0.76, 0.32, wetness)
	_set_std_wet_pbr(mat_curb, 0.89, 0.42, 0.22, 0.46)
	_set_std_wet_pbr(mat_sidewalk, 0.87, 0.34, 0.23, 0.48)
	_set_std_wet_pbr(mat_vn_brick_sidewalk, 0.90, 0.40, 0.22, 0.46)
	_set_std_wet_pbr(mat_gravel_shoulder, 0.92, 0.54, 0.21, 0.38)
	_set_std_wet_pbr(mat_gutter, 0.90, 0.38, 0.22, 0.46)
	_set_std_wet_pbr(mat_median, 0.91, 0.48, 0.21, 0.42)


func _set_std_wet_pbr(m: StandardMaterial3D, dry_r: float, wet_r: float, dry_s: float, wet_s: float) -> void:
	if m == null:
		return
	m.roughness = lerpf(dry_r, wet_r, wetness)
	m.metallic_specular = lerpf(dry_s, wet_s, wetness)


func set_world_origin_offset(off: Vector3) -> void:
	world_origin_offset = off
	if mat_markings is ShaderMaterial:
		(mat_markings as ShaderMaterial).set_shader_parameter("world_origin_offset", world_origin_offset)
	if mat_terrain is ShaderMaterial:
		(mat_terrain as ShaderMaterial).set_shader_parameter("world_origin_offset", world_origin_offset)


func get_wetness() -> float: return wetness


func set_graphics_quality(quality: String) -> void:
	match quality.strip_edges().to_lower():
		"low": graphics_quality = "low"; quality_tier = 0
		"medium": graphics_quality = "medium"; quality_tier = 1
		_: graphics_quality = "high"; quality_tier = 2
	apply_shader_quality_uniforms()


static func resolve_draw_distance_scale(mode: String) -> float:
	match mode.strip_edges().to_lower():
		"near": return DRAW_DIST_SCALE_NEAR
		"far": return DRAW_DIST_SCALE_FAR
		_: return DRAW_DIST_SCALE_MEDIUM


func set_draw_distance_mode(mode: String, world_root: Node = null) -> void:
	var clean: String = mode.strip_edges().to_lower()
	draw_distance_mode = clean if (clean == "near" or clean == "far") else "medium"
	draw_distance_scale = resolve_draw_distance_scale(draw_distance_mode)
	if world_root != null and is_instance_valid(world_root):
		apply_draw_distance_to_tree(world_root, draw_distance_scale)


func get_draw_distance_mode() -> String: return draw_distance_mode


static func apply_draw_distance_to_tree(node: Node, scale_mult: float) -> void:
	if node == null or not is_instance_valid(node):
		return
	if node is GeometryInstance3D:
		var gi: GeometryInstance3D = node as GeometryInstance3D
		var base_range: float = gi.visibility_range_end
		if gi.has_meta(META_BASE_VIS_RANGE_END):
			base_range = float(gi.get_meta(META_BASE_VIS_RANGE_END))
		else:
			gi.set_meta(META_BASE_VIS_RANGE_END, base_range)
		if base_range > 0.0:
			gi.visibility_range_end = clampf(base_range * scale_mult, 60.0, 1600.0)
	for child: Node in node.get_children():
		apply_draw_distance_to_tree(child, scale_mult)


func apply_shader_quality_uniforms() -> void:
	var use_normals: bool = quality_tier >= 1
	for mat_v: Material in [mat_asphalt, mat_yard_concrete, mat_terrain, mat_markings]:
		if mat_v is ShaderMaterial:
			(mat_v as ShaderMaterial).set_shader_parameter("quality_tier", quality_tier)
		elif mat_v is StandardMaterial3D:
			var fb: StandardMaterial3D = mat_v as StandardMaterial3D
			fb.normal_enabled = use_normals and (fb.normal_texture != null)
			fb.detail_enabled = use_normals and (fb.detail_albedo != null)
	for std_m: StandardMaterial3D in [mat_curb, mat_sidewalk, mat_vn_brick_sidewalk, mat_gravel_shoulder, mat_gutter, mat_median]:
		if std_m != null:
			std_m.normal_enabled = use_normals and (std_m.normal_texture != null)


func set_time_lighting_factor(night_val: float, pooled_lamp_lights: Array[OmniLight3D]) -> void:
	night_factor = clampf(night_val, 0.0, 1.0)
	if mat_lamp_emissive != null:
		mat_lamp_emissive.emission_energy_multiplier = lerpf(0.35, 3.2, night_factor)
	if mat_delineator != null:
		mat_delineator.emission_energy_multiplier = lerpf(0.05, 0.95, night_factor)
	if mat_lamp_road_glow != null:
		mat_lamp_road_glow.albedo_color.a = lerpf(0.0, 0.30, clampf((night_factor - 0.22) / 0.65, 0.0, 1.0))
	if mat_markings is ShaderMaterial:
		(mat_markings as ShaderMaterial).set_shader_parameter("night_factor", night_factor)
	elif mat_markings is StandardMaterial3D:
		(mat_markings as StandardMaterial3D).emission_energy_multiplier = lerpf(0.0, 0.14, night_factor)
	var lamp_e: float = lerpf(0.0, 2.8, clampf((night_factor - 0.30) / 0.70, 0.0, 1.0))
	for lamp: OmniLight3D in pooled_lamp_lights:
		if not is_instance_valid(lamp): continue
		if night_factor <= 0.30: lamp.visible = false; lamp.light_energy = 0.0
		elif lamp.visible: lamp.light_energy = lamp_e


func bind_lamp_emissive_to_prop_mesh(mesh: Mesh) -> void:
	if mesh == null or mat_lamp_emissive == null:
		return
	for si: int in range(mesh.get_surface_count()):
		var smat: Material = mesh.surface_get_material(si)
		if smat == mat_lamp_emissive:
			continue
		if smat is StandardMaterial3D:
			var std_m: StandardMaterial3D = smat as StandardMaterial3D
			if std_m.emission_enabled and std_m.albedo_texture == null:
				mesh.surface_set_material(si, mat_lamp_emissive)


static func configure_geometry_lod(
	gi: GeometryInstance3D,
	range_end: float,
	shadow_mode: GeometryInstance3D.ShadowCastingSetting
) -> void:
	gi.layers = _GC.VISUAL_LAYER_WORLD
	gi.cast_shadow = shadow_mode
	gi.visibility_range_begin = 0.0
	gi.visibility_range_begin_margin = 0.0
	gi.visibility_range_end = range_end
	gi.visibility_range_end_margin = 0.0
	gi.visibility_range_fade_mode = GeometryInstance3D.VISIBILITY_RANGE_FADE_DISABLED
	gi.set_meta(META_BASE_VIS_RANGE_END, range_end)


static func make_simple_mat(
	col: Color,
	rough: float = 0.78,
	metal: float = 0.0,
	double_sided: bool = false
) -> StandardMaterial3D:
	var m: StandardMaterial3D = StandardMaterial3D.new()
	m.vertex_color_use_as_albedo = true
	m.albedo_color = col
	m.roughness = rough
	m.metallic = metal
	if double_sided:
		m.cull_mode = BaseMaterial3D.CULL_DISABLED
	return m


func _build_road_material(
	road_shader: Shader,
	alb: Texture2D,
	nrm: Texture2D,
	rp: Texture2D,
	rough_tex: Texture2D,
	is_yard: float,
	nrm_str: float,
	fb_rough: float,
	uv2_scale_val: float,
	tex_tint: Color,
	flat_col: Color
) -> Material:
	if road_shader != null and alb != null and rp != null:
		var sm: ShaderMaterial = ShaderMaterial.new()
		sm.shader = road_shader
		sm.set_shader_parameter("albedo_tex", alb)
		if nrm != null:
			sm.set_shader_parameter("normal_tex", nrm)
		sm.set_shader_parameter("rough_puddle_tex", rp)
		sm.set_shader_parameter("is_concrete_yard", is_yard)
		sm.set_shader_parameter("wetness", wetness)
		sm.set_shader_parameter("quality_tier", quality_tier)
		sm.set_shader_parameter("normal_strength", nrm_str)
		sm.set_shader_parameter("macro_scale", 0.17)
		return sm

	var fb: StandardMaterial3D = StandardMaterial3D.new()
	fb.vertex_color_use_as_albedo = true
	fb.metallic = 0.0
	fb.roughness = fb_rough
	if alb != null:
		fb.albedo_texture = alb
		fb.albedo_color = tex_tint
		fb.detail_enabled = quality_tier >= 1
		fb.detail_uv_layer = BaseMaterial3D.DETAIL_UV_2
		fb.uv2_triplanar = true
		fb.uv2_world_triplanar = true
		fb.uv2_scale = Vector3(uv2_scale_val, uv2_scale_val, uv2_scale_val)
		fb.detail_blend_mode = BaseMaterial3D.BLEND_MODE_MUL
		fb.detail_albedo = rough_tex if rough_tex != null else alb
	else:
		fb.albedo_color = flat_col
	if is_yard < 0.5 and rough_tex != null:
		fb.roughness_texture = rough_tex
	if nrm != null:
		fb.normal_texture = nrm
		fb.normal_scale = nrm_str
		fb.normal_enabled = quality_tier >= 1
	return fb


func _build_terrain_material(
	terrain_shader: Shader,
	dirt_alb: Texture2D,
	grass_alb: Texture2D,
	rock_alb: Texture2D,
	detail_nrm: Texture2D,
	rock_nrm: Texture2D,
	asphalt_rough: Texture2D
) -> Material:
	if terrain_shader != null and dirt_alb != null and grass_alb != null and rock_alb != null:
		var sm: ShaderMaterial = ShaderMaterial.new()
		sm.shader = terrain_shader
		sm.set_shader_parameter("dirt_albedo", dirt_alb)
		sm.set_shader_parameter("grass_albedo", grass_alb)
		sm.set_shader_parameter("rock_albedo", rock_alb)
		if detail_nrm != null:
			sm.set_shader_parameter("detail_normal", detail_nrm)
		if rock_nrm != null:
			sm.set_shader_parameter("rock_normal", rock_nrm)
		sm.set_shader_parameter("wetness", wetness)
		sm.set_shader_parameter("quality_tier", quality_tier)
		sm.set_shader_parameter("rock_uv_scale", 0.14)
		sm.set_shader_parameter("ground_uv_scale", 0.09)
		sm.set_shader_parameter("world_origin_offset", world_origin_offset)
		return sm

	var fb: StandardMaterial3D = StandardMaterial3D.new()
	fb.vertex_color_use_as_albedo = true
	fb.metallic = 0.0
	fb.roughness = 0.85
	if grass_alb != null:
		fb.albedo_texture = grass_alb
		fb.albedo_color = Color(0.98, 1.0, 0.94, 1.0)
		fb.detail_enabled = quality_tier >= 1
		fb.detail_uv_layer = BaseMaterial3D.DETAIL_UV_2
		fb.uv2_triplanar = true
		fb.uv2_world_triplanar = true
		fb.uv2_scale = Vector3(0.028, 0.028, 0.028)
		fb.detail_blend_mode = BaseMaterial3D.BLEND_MODE_MUL
		fb.detail_albedo = asphalt_rough if asphalt_rough != null else grass_alb
	else:
		fb.albedo_color = Color(0.28, 0.38, 0.20, 1.0)
	if detail_nrm != null:
		fb.normal_texture = detail_nrm
		fb.normal_scale = 0.50
		fb.normal_enabled = quality_tier >= 1
	return fb


func _build_markings_material(mark_shader: Shader, asphalt_nrm: Texture2D, asphalt_rp: Texture2D) -> Material:
	if mark_shader != null:
		var sm: ShaderMaterial = ShaderMaterial.new(); sm.shader = mark_shader
		if asphalt_nrm != null: sm.set_shader_parameter("asphalt_normal_tex", asphalt_nrm)
		if asphalt_rp != null: sm.set_shader_parameter("rough_puddle_tex", asphalt_rp)
		sm.set_shader_parameter("wetness", wetness); sm.set_shader_parameter("night_factor", night_factor)
		sm.set_shader_parameter("quality_tier", quality_tier); sm.set_shader_parameter("world_origin_offset", world_origin_offset)
		return sm
	var fb: StandardMaterial3D = StandardMaterial3D.new()
	fb.vertex_color_use_as_albedo = true; fb.albedo_color = Color(1.0, 1.0, 1.0, 1.0)
	fb.metallic = 0.0; fb.metallic_specular = 0.24; fb.roughness = lerpf(0.76, 0.32, wetness)
	fb.emission_enabled = true; fb.emission = Color(0.84, 0.82, 0.74, 1.0)
	fb.emission_energy_multiplier = lerpf(0.0, 0.14, night_factor)
	return fb


func _build_textured_std_mat(alb: Texture2D, nrm: Texture2D, rough_val: float, nrm_scale: float, tex_tint: Color, flat_col: Color, spec_val: float = 0.22) -> StandardMaterial3D:
	var m: StandardMaterial3D = StandardMaterial3D.new()
	m.vertex_color_use_as_albedo = true; m.metallic = 0.0; m.metallic_specular = spec_val; m.roughness = rough_val; m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	if alb != null: m.albedo_texture = alb; m.albedo_color = tex_tint
	else: m.albedo_color = flat_col
	if nrm != null: m.normal_texture = nrm; m.normal_scale = nrm_scale; m.normal_enabled = quality_tier >= 1
	return m


func _load_texture_safe(res_path: String) -> Texture2D:
	if not ResourceLoader.exists(res_path): return null
	var loaded: Resource = ResourceLoader.load(res_path)
	return loaded as Texture2D if loaded is Texture2D else null


func _load_shader_safe(res_path: String) -> Shader:
	if not ResourceLoader.exists(res_path): return null
	var loaded: Resource = ResourceLoader.load(res_path)
	return loaded as Shader if loaded is Shader else null
