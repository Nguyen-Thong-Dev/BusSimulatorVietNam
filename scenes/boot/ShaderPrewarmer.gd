extends RefCounted

# Forward Mobile Shader Pre-Warmer (v0.2.28 — ADR-0007/ADR-0008 BootSplash Submodule)
# - Pure resource/RID pre-warmer: strictly 0 Node3D, 0 SubViewport, 0 scene-tree side effects.
# - Builds the Forward Mobile SceneForwardMobileShaderRD catalog:
#   up to 14 custom spatial .gdshader materials (asphalt, road markings, 3L splat, 4L splat,
#   river water, traffic countdown LED, 2.5D layered horizon, valley mist sheet, 1P windshield FX,
#   3P Fresnel volumetric headlight beam, mobile foliage wind/backlight, granite triplanar rock,
#   weathered architecture, and parallax interior windows via ResourceLoader.exists guard)
#   + 72 StandardMaterial3D MaterialKey permutations (incl. tr=4 CULL_BACK per BUG-V0113-P1-01,
#   rt01 photoreal GLBs, PBR fences/MSE walls, tinted MultiMeshes, v0.2.5 unlit additive lamp
#   glow pools, v0.2.23 AF-8x road/curb materials, clearcoat Dash_Backlight & v0.2.24 cockpit
#   detail_enabled micro-grain per AUDIT-V0223-P2-02 -> 86 warmed shaders, 0 cold misses).
# - 2-subphase Warm-vs-Cold batching (batch_size 20 warm/headless, 4 cold) so Frame draw
#   runs BaseMaterial3D::flush_changes() before SurfaceTool 1-tri pipeline commits.

const SHADER_ROAD_ASPHALT_PATH: String = "res://shaders/vn_road_asphalt.gdshader"
const SHADER_ROAD_MARKINGS_PATH: String = "res://shaders/vn_road_markings.gdshader"
const SHADER_TERRAIN_SPLAT_PATH: String = "res://shaders/vn_terrain_splat.gdshader"
const SHADER_TERRAIN_SPLAT_4L_PATH: String = "res://shaders/vn_terrain_splat_4l.gdshader"
const SHADER_RIVER_WATER_PATH: String = "res://shaders/vn_river_water.gdshader"
const SHADER_TRAFFIC_COUNTDOWN_PATH: String = "res://shaders/vn_traffic_countdown.gdshader"
const SHADER_HORIZON_25D_PATH: String = "res://shaders/vn_horizon_25d.gdshader"
const SHADER_VALLEY_MIST_PATH: String = "res://shaders/vn_valley_mist.gdshader"
const SHADER_WINDSHIELD_FX_PATH: String = "res://shaders/vn_windshield_fx.gdshader"
const SHADER_HEADLIGHT_BEAM_PATH: String = "res://shaders/vn_headlight_beam.gdshader"
const SHADER_FOLIAGE_MOBILE_PATH: String = "res://shaders/vn_foliage_mobile.gdshader"
const SHADER_GRANITE_TRIPLANAR_PATH: String = "res://shaders/vn_granite_triplanar.gdshader"
const SHADER_ARCH_WEATHERED_PATH: String = "res://shaders/vn_arch_weathered_mobile.gdshader"
const SHADER_PARALLAX_INTERIOR_PATH: String = "res://shaders/vn_parallax_interior.gdshader"
const WARM_OR_HEADLESS_SHADER_BATCH_SIZE: int = 20
const COLD_SHADER_BATCH_SIZE: int = 4

# 72 StandardMaterial3D MaterialKey permutations (+ 14 custom spatial shaders = 86 entries)
const STANDARD_MATERIAL_SPECS: Array[Dictionary] = [
	{},
	{"vcol": true},
	{"cm": 2, "vcol": true},
	{"albT": true},
	{"albT": true, "vcol": true},
	{"albT": true, "cm": 2},
	{"albT": true, "cm": 2, "vcol": true},
	{"albT": true, "tr": 2, "cm": 2},
	{"albT": true, "tr": 1, "sh": 0, "dd": 2},
	{"albT": true, "sh": 0, "flt": 1},
	{"albT": true, "sh": 0, "cm": 2},
	{"sh": 0, "cm": 2},
	{"emis": true},
	{"emis": true, "vcol": true},
	{"emis": true, "cm": 2},
	{"emis": true, "cm": 2, "vcol": true},
	{"albT": true, "emis": true, "emisT": true, "eo": 1},
	{"albT": true, "emis": true, "emisT": true, "eo": 1, "vcol": true},
	{"albT": true, "emis": true, "emisT": true, "eo": 1, "cm": 2},
	{"albT": true, "emis": true, "emisT": true, "eo": 1, "cm": 2, "vcol": true},
	{"albT": true, "norm": true},
	{"albT": true, "norm": true, "vcol": true},
	{"albT": true, "norm": true, "cm": 2, "vcol": true},
	{"ao": true, "uv2": false},
	{"ao": true, "uv2": false, "vcol": true},
	{"albT": true, "ao": true, "uv2": true, "cm": 2},
	{"albT": true, "ao": true, "uv2": true, "cm": 2, "vcol": true},
	{"albT": true, "norm": true, "ao": true, "uv2": true},
	{"albT": true, "norm": true, "ao": true, "uv2": true, "vcol": true},
	{"albT": true, "norm": true, "ao": true, "uv2": true, "cm": 2},
	{"albT": true, "norm": true, "ao": true, "uv2": true, "cm": 2, "vcol": true},
	{"albT": true, "norm": true, "ao": true, "uv2": false, "cm": 2},
	{"albT": true, "norm": true, "ao": true, "uv2": false, "cm": 2, "vcol": true},
	{"albT": true, "norm": true, "ao": true, "uv2": false, "cc": true, "cm": 2},
	{"albT": true, "norm": true, "ao": true, "uv2": false, "cc": true},
	{"albT": true, "sh": 0},
	{"tr": 1},
	{"tr": 1, "cc": true},
	{"tr": 1, "emis": true},
	{"tr": 1, "sh": 0, "dd": 2},
	{"emis": true, "cc": true},
	{"emis": true, "emisT": true, "eo": 0},
	{"norm": true},
	{"norm": true, "cc": true},
	{"norm": true, "ao": true, "uv2": false},
	{"albT": true, "norm": true, "cc": true},
	{"albT": true, "norm": true, "ao": true, "uv2": false},
	{"cc": true},
	{"albT": true, "emis": true, "emisT": true, "eo": 0},
	{"tr": 4},
	{"tr": 4, "cc": true},
	{"tr": 4, "cm": 2},
	{"tr": 4, "cm": 2, "vcol": true},
	{"tr": 4, "cc": true, "cm": 2},
	{"tr": 4, "cc": true, "cm": 2, "vcol": true},
	{"tr": 1, "sh": 0, "cm": 2},
	{"albT": true, "norm": true, "ao": true, "uv2": false, "emis": true, "emisT": true, "eo": 1},
	{"albT": true, "norm": true, "ao": true, "uv2": false, "emis": true, "emisT": true, "eo": 1, "vcol": true},
	{"albT": true, "norm": true, "ao": true, "uv2": false, "emis": true, "emisT": true, "eo": 1, "cm": 2},
	{"albT": true, "norm": true, "ao": true, "uv2": false, "vcol": true},
	{"albT": true, "norm": true, "emis": true, "emisT": true, "eo": 1},
	{"albT": true, "norm": true, "emis": true, "emisT": true, "eo": 1, "vcol": true},
	{"albT": true, "norm": true, "cm": 2},
	{"albT": true, "tr": 2, "cm": 2, "vcol": true},
	{"albT": true, "ao": true, "uv2": false},
	{"albT": true, "tr": 1, "sh": 0, "dd": 2, "bm": 1},
	{"albT": true, "norm": true, "flt": 5, "vcol": true},
	{"albT": true, "flt": 5, "vcol": true},
	{"albT": true, "cc": true, "emis": true, "emisT": true, "eo": 1},
	{"albT": true, "norm": true, "ao": true, "uv2": false, "det": true},
	{"albT": true, "norm": true, "det": true},
	{"norm": true, "det": true},
]

var _dummy_tex: ImageTexture = null
var _shader_catalog: Array[Material] = []
var _warm_materials: Array[Material] = []
var _warm_meshes: Array[ArrayMesh] = []
var _warm_multimeshes: Array[MultiMesh] = []
var _shader_idx: int = 0
var _shader_subphase: int = 0
var _warmed_shader_count: int = 0
var _is_cold_shader_cache: bool = true


func reset_counters() -> void:
	_shader_idx = 0
	_shader_subphase = 0
	_warmed_shader_count = 0


func build_catalog(is_cold_shader_cache: bool) -> Array[Material]:
	_is_cold_shader_cache = is_cold_shader_cache
	reset_counters()
	_shader_catalog.clear()
	_warm_materials.clear()
	_warm_meshes.clear()
	_clear_warm_multimeshes()

	var img: Image = Image.create(4, 4, false, Image.FORMAT_RGBA8)
	img.fill(Color(0.8, 0.8, 0.8, 1.0))
	_dummy_tex = ImageTexture.create_from_image(img)

	for shader_path: String in [
		SHADER_ROAD_ASPHALT_PATH,
		SHADER_ROAD_MARKINGS_PATH,
		SHADER_TERRAIN_SPLAT_PATH,
		SHADER_TERRAIN_SPLAT_4L_PATH,
		SHADER_RIVER_WATER_PATH,
		SHADER_TRAFFIC_COUNTDOWN_PATH,
		SHADER_HORIZON_25D_PATH,
		SHADER_VALLEY_MIST_PATH,
		SHADER_WINDSHIELD_FX_PATH,
		SHADER_HEADLIGHT_BEAM_PATH,
		SHADER_FOLIAGE_MOBILE_PATH,
		SHADER_GRANITE_TRIPLANAR_PATH,
		SHADER_ARCH_WEATHERED_PATH,
		SHADER_PARALLAX_INTERIOR_PATH,
	]:
		if ResourceLoader.exists(shader_path):
			var sh: Shader = ResourceLoader.load(shader_path, "Shader") as Shader
			if sh != null:
				var sm: ShaderMaterial = ShaderMaterial.new()
				sm.shader = sh
				if shader_path == SHADER_FOLIAGE_MOBILE_PATH:
					sm.set_shader_parameter("albedo_tex", _dummy_tex)
				elif shader_path == SHADER_GRANITE_TRIPLANAR_PATH:
					sm.set_shader_parameter("albedo_tex", _dummy_tex)
					sm.set_shader_parameter("normal_tex", _dummy_tex)
				elif shader_path == SHADER_ARCH_WEATHERED_PATH:
					sm.set_shader_parameter("albedo_tex", _dummy_tex)
					sm.set_shader_parameter("normal_tex", _dummy_tex)
					sm.set_shader_parameter("orm_tex", _dummy_tex)
					sm.set_shader_parameter("emissive_tex", _dummy_tex)
				elif shader_path == SHADER_PARALLAX_INTERIOR_PATH:
					sm.set_shader_parameter("interior_albedo_tex", _dummy_tex)
					sm.set_shader_parameter("interior_emissive_tex", _dummy_tex)
				_shader_catalog.append(sm)
				_warm_materials.append(sm)

	for spec: Dictionary in STANDARD_MATERIAL_SPECS:
		var mat: StandardMaterial3D = _create_standard_material_from_spec(spec)
		_shader_catalog.append(mat)
		_warm_materials.append(mat)

	return _shader_catalog


func get_catalog() -> Array[Material]:
	return _shader_catalog


func get_warmed_count() -> int:
	return _warmed_shader_count


func get_total_count() -> int:
	return _shader_catalog.size()


func step() -> Dictionary:
	var total_shaders: int = _shader_catalog.size()
	if total_shaders <= 0 or _shader_idx >= total_shaders:
		return {
			"done": true,
			"shown_idx": total_shaders,
			"total": total_shaders,
			"progress": 0.52,
		}

	var is_headless: bool = (DisplayServer.get_name() == "headless")
	var batch_size: int = WARM_OR_HEADLESS_SHADER_BATCH_SIZE
	if not is_headless and _is_cold_shader_cache:
		batch_size = COLD_SHADER_BATCH_SIZE
	var end_idx: int = mini(_shader_idx + batch_size, total_shaders)

	if _shader_subphase == 0:
		var start_ratio: float = float(_shader_idx) / float(maxi(total_shaders, 1))
		for i: int in range(_shader_idx, end_idx):
			var mat: Material = _shader_catalog[i]
			if mat != null:
				var _mat_rid: RID = mat.get_rid()
		# Yield 1 rendered frame so BaseMaterial3D::flush_changes() runs at frame draw
		# and dispatches ShaderRD::version_set_code before mesh pipeline generation.
		_shader_subphase = 1
		return {
			"done": false,
			"shown_idx": mini(_shader_idx + 1, total_shaders),
			"total": total_shaders,
			"progress": lerpf(0.06, 0.52, start_ratio),
		}

	for i: int in range(_shader_idx, end_idx):
		var mat: Material = _shader_catalog[i]
		if mat != null:
			var wm: ArrayMesh = _create_warmup_mesh(mat)
			if wm != null:
				_warm_meshes.append(wm)
				if _is_cold_shader_cache and _warm_multimeshes.is_empty() and mat is StandardMaterial3D:
					if (mat as StandardMaterial3D).transparency == BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR:
						var mm: MultiMesh = MultiMesh.new()
						mm.transform_format = MultiMesh.TRANSFORM_3D
						mm.mesh = wm
						mm.instance_count = 1
						mm.set_instance_transform(0, Transform3D.IDENTITY)
						_warm_multimeshes.append(mm)
			_warmed_shader_count += 1

	_shader_idx = end_idx
	_shader_subphase = 0
	var done_ratio: float = float(_warmed_shader_count) / float(maxi(total_shaders, 1))
	return {
		"done": _shader_idx >= total_shaders,
		"shown_idx": _warmed_shader_count,
		"total": total_shaders,
		"progress": lerpf(0.06, 0.52, done_ratio),
	}


func release() -> void:
	_clear_warm_multimeshes()
	_warm_meshes.clear()
	_warm_materials.clear()
	_shader_catalog.clear()
	_dummy_tex = null


func _clear_warm_multimeshes() -> void:
	for mm: MultiMesh in _warm_multimeshes:
		if mm != null:
			mm.instance_count = 0
			mm.mesh = null
	_warm_multimeshes.clear()


func _create_standard_material_from_spec(spec: Dictionary) -> StandardMaterial3D:
	var mat: StandardMaterial3D = StandardMaterial3D.new()
	mat.texture_filter = int(spec.get("flt", BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS)) as BaseMaterial3D.TextureFilter
	mat.transparency = int(spec.get("tr", BaseMaterial3D.TRANSPARENCY_DISABLED)) as BaseMaterial3D.Transparency
	mat.blend_mode = int(spec.get("bm", BaseMaterial3D.BLEND_MODE_MIX)) as BaseMaterial3D.BlendMode
	mat.shading_mode = int(spec.get("sh", BaseMaterial3D.SHADING_MODE_PER_PIXEL)) as BaseMaterial3D.ShadingMode
	mat.depth_draw_mode = int(spec.get("dd", BaseMaterial3D.DEPTH_DRAW_OPAQUE_ONLY)) as BaseMaterial3D.DepthDrawMode
	mat.cull_mode = int(spec.get("cm", BaseMaterial3D.CULL_BACK)) as BaseMaterial3D.CullMode
	mat.emission_operator = int(spec.get("eo", BaseMaterial3D.EMISSION_OP_ADD)) as BaseMaterial3D.EmissionOperator

	if bool(spec.get("albT", false)):
		mat.albedo_texture = _dummy_tex
	if bool(spec.get("norm", false)):
		mat.normal_enabled = true
		mat.normal_texture = _dummy_tex
	if bool(spec.get("ao", false)):
		mat.ao_enabled = true
		mat.ao_texture = _dummy_tex
		mat.ao_on_uv2 = bool(spec.get("uv2", false))
	if bool(spec.get("cc", false)):
		mat.clearcoat_enabled = true
	if bool(spec.get("emis", false)):
		mat.emission_enabled = true
		if bool(spec.get("emisT", false)):
			mat.emission_texture = _dummy_tex
	if bool(spec.get("vcol", false)):
		mat.vertex_color_use_as_albedo = true
	if bool(spec.get("det", false)):
		mat.detail_enabled = true
		mat.detail_uv_layer = BaseMaterial3D.DETAIL_UV_1
		mat.detail_blend_mode = BaseMaterial3D.BLEND_MODE_MUL
		mat.detail_normal = _dummy_tex
		mat.detail_mask = _dummy_tex
	return mat


func _create_warmup_mesh(mat: Material) -> ArrayMesh:
	var st: SurfaceTool = SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	st.set_material(mat)

	var verts: Array[Vector3] = [
		Vector3(0.0, 0.0, 0.0),
		Vector3(0.05, 0.0, 0.0),
		Vector3(0.0, 0.0, 0.05),
	]
	var uvs: Array[Vector2] = [
		Vector2(0.0, 0.0),
		Vector2(1.0, 0.0),
		Vector2(0.0, 1.0),
	]
	var tang: Plane = Plane(1.0, 0.0, 0.0, 1.0)
	for vi: int in range(3):
		st.set_normal(Vector3.UP)
		st.set_tangent(tang)
		st.set_color(Color.WHITE)
		st.set_uv(uvs[vi])
		st.set_uv2(uvs[vi])
		st.add_vertex(verts[vi])

	return st.commit()
