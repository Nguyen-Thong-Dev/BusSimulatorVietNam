extends RefCounted
# Vietnamese Tropical AgX Lighting Presets, Dynamic Day/Night, Highland Altitude Mist, Global 3D LUT, Night Shadow Fade & Mirror Sync (v0.2.24).
const _EnvColorLut := preload("res://world/env/EnvColorLut.gd")
const SKY_SHADER_PATH: String = "res://shaders/vn_tropical_sky.gdshader"
const SKY_TEX_DAY_PATH: String = "res://assets/textures/sky/sky_vn_day.jpg"
const SKY_TEX_SUNSET_PATH: String = "res://assets/textures/sky/sky_vn_sunset.jpg"
const SKY_TEX_NIGHT_PATH: String = "res://assets/textures/sky/sky_vn_night.jpg"
const SKY_TEX_DAY_EXR_PATH: String = "res://assets/textures/sky/sky_vn_day.exr"
const SKY_TEX_SUNSET_EXR_PATH: String = "res://assets/textures/sky/sky_vn_sunset.exr"
const SKY_TEX_NIGHT_EXR_PATH: String = "res://assets/textures/sky/sky_vn_night.exr"
const PRESET_HOUR_DAY: float = 9.75; const PRESET_HOUR_SUNSET: float = 17.33; const PRESET_HOUR_NIGHT: float = 21.50
const HIGHLAND_MIST_START_ALT_M: float = 130.0; const HIGHLAND_MIST_FULL_ALT_M: float = 235.0
const HIGH_PASS_START_ALT_M: float = 260.0; const HIGH_PASS_FULL_ALT_M: float = 620.0
var _env: Environment = null; var _mirror_env: Environment = null; var _lut_3d: ImageTexture3D = null
var _sky: Sky = null; var _sky_shader: Shader = null; var _sky_shader_mat: ShaderMaterial = null
var _fallback_sky_mat: ProceduralSkyMaterial = null; var _active_sky_tex: Texture2D = null
var _bound_sky_tex: Texture2D = null; var _custom_hdri_tex: Texture2D = null; var _active_sky_preset: int = -1
var _highland_mist_factor: float = 0.0; var _high_pass_factor: float = 0.0; var _base_fog_density: float = 0.00046
var _base_fog_color: Color = Color(0.46, 0.66, 0.89, 1.0); var _base_fog_aerial: float = 0.56
var _base_haze_strength: float = 0.12; var _sky_hp_tinted: bool = false

func ensure_resources(world_env: WorldEnvironment) -> void:
	_load_sky_assets()
	if _fallback_sky_mat == null: _fallback_sky_mat = ProceduralSkyMaterial.new()
	if _sky_shader != null and _sky_shader_mat == null:
		_sky_shader_mat = ShaderMaterial.new(); _sky_shader_mat.shader = _sky_shader
	if _sky == null:
		_sky = Sky.new()
		_sky.sky_material = _sky_shader_mat if _sky_shader_mat != null else _fallback_sky_mat
		_sky.process_mode = Sky.PROCESS_MODE_QUALITY
	if _lut_3d == null: _lut_3d = _EnvColorLut.create_filmic_toe3_lut_3d()

	if _env == null:
		_env = Environment.new()
		_env.background_mode = Environment.BG_SKY; _env.sky = _sky
		_env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
		_env.ambient_light_color = Color(0.84, 0.87, 0.92, 1.0)
		_env.ambient_light_sky_contribution = 0.48
		_env.tonemap_mode = Environment.TONE_MAPPER_AGX; _env.tonemap_white = 6.5
		_env.adjustment_enabled = true; _env.adjustment_brightness = 1.0
		_env.adjustment_contrast = 1.05; _env.adjustment_saturation = 0.98
		_env.adjustment_color_correction = _lut_3d
		_env.ssao_enabled = false; _env.ssil_enabled = false
		_env.sdfgi_enabled = false; _env.volumetric_fog_enabled = false
		_env.fog_enabled = true; _env.fog_mode = Environment.FOG_MODE_EXPONENTIAL
		_env.fog_aerial_perspective = 0.56
		_env.glow_blend_mode = Environment.GLOW_BLEND_MODE_SCREEN
		_env.glow_hdr_threshold = 1.02; _env.glow_bloom = 0.05
		_env.glow_strength = 0.68; _env.glow_intensity = 0.34
	if world_env != null and is_instance_valid(world_env): world_env.environment = _env
	if _mirror_env == null: _mirror_env = Environment.new(); sync_mirror_environment()

func has_environment() -> bool: return _env != null and _sky != null
func get_environment() -> Environment: return _env

func get_mirror_environment() -> Environment:
	sync_mirror_environment()
	return _mirror_env

func set_custom_hdri_panorama(tex: Texture2D) -> void:
	_custom_hdri_tex = tex; _bound_sky_tex = null
	if _custom_hdri_tex == null: _active_sky_preset = -1

func set_sky_realtime_refresh(enabled: bool) -> void:
	if _sky != null: _sky.process_mode = Sky.PROCESS_MODE_REALTIME if enabled else Sky.PROCESS_MODE_QUALITY

func get_active_sky_preset() -> int: return _active_sky_preset
func get_highland_mist_factor() -> float: return _highland_mist_factor
func get_high_pass_factor() -> float: return _high_pass_factor

func set_highland_mist_factor(mist: float) -> void:
	_highland_mist_factor = clampf(mist, 0.0, 1.0) if is_finite(mist) else 0.0
	if _highland_mist_factor < 0.999: _high_pass_factor = 0.0

func set_high_pass_factor(hp: float) -> void:
	_high_pass_factor = clampf(hp, 0.0, 1.0) if is_finite(hp) else 0.0

static func compute_highland_mist_factor(altitude_m: float) -> float:
	if (not is_finite(altitude_m)) or altitude_m <= HIGHLAND_MIST_START_ALT_M: return 0.0
	return clampf(smoothstep(HIGHLAND_MIST_START_ALT_M, HIGHLAND_MIST_FULL_ALT_M, altitude_m), 0.0, 1.0)

static func compute_high_pass_factor(altitude_m: float) -> float:
	if (not is_finite(altitude_m)) or altitude_m <= HIGH_PASS_START_ALT_M: return 0.0
	return clampf(smoothstep(HIGH_PASS_START_ALT_M, HIGH_PASS_FULL_ALT_M, altitude_m), 0.0, 1.0)

static func get_preset_hour(preset: int) -> float:
	match posmod(preset, 3):
		GameConstants.TimePreset.SUNSET: return PRESET_HOUR_SUNSET
		GameConstants.TimePreset.NIGHT: return PRESET_HOUR_NIGHT
		_: return PRESET_HOUR_DAY

static func get_sky_preset_for_hour(hour_24: float) -> int:
	var h: float = fposmod(hour_24, 24.0)
	if h < 5.5 or h >= 19.0: return GameConstants.TimePreset.NIGHT
	if h < 6.5 or h >= 16.5: return GameConstants.TimePreset.SUNSET
	return GameConstants.TimePreset.DAY

static func compute_night_factor(hour_24: float) -> float:
	var h: float = fposmod(hour_24, 24.0)
	if h < 5.0 or h >= 20.0: return 1.0
	if h < 7.0: return clampf(1.0 - (h - 5.0) * 0.5, 0.0, 1.0)
	if h < 17.0: return 0.0
	return clampf((h - 17.0) / 3.0, 0.0, 1.0)

static func _eval_day_sun_rot(hour_24: float) -> Vector3:
	if is_equal_approx(hour_24, PRESET_HOUR_DAY):
		return Vector3(-38.0, -36.0, 0.0)
	if hour_24 < PRESET_HOUR_DAY:
		var u_am: float = clampf((hour_24 - 7.0) / (PRESET_HOUR_DAY - 7.0), 0.0, 1.0)
		return Vector3(lerpf(-20.0, -38.0, u_am), lerpf(-18.0, -36.0, u_am), 0.0)
	if hour_24 <= 12.5:
		var u_mid: float = clampf((hour_24 - PRESET_HOUR_DAY) / (12.5 - PRESET_HOUR_DAY), 0.0, 1.0)
		return Vector3(lerpf(-38.0, -64.0, u_mid), lerpf(-36.0, -48.0, u_mid), 0.0)
	var u_pm: float = clampf((hour_24 - 12.5) / (16.0 - 12.5), 0.0, 1.0)
	return Vector3(lerpf(-64.0, -30.0, u_pm), lerpf(-48.0, -60.0, u_pm), 0.0)

func get_time_preset_label_vi(preset: int) -> String:
	match preset:
		GameConstants.TimePreset.SUNSET: return "Chieu"
		GameConstants.TimePreset.NIGHT: return "Dem"
		_: return "Ngay"

func sync_mirror_environment() -> void:
	if _mirror_env == null or _env == null:
		return
	_mirror_env.background_mode = Environment.BG_SKY; _mirror_env.sky = _sky
	_mirror_env.tonemap_mode = Environment.TONE_MAPPER_AGX
	_mirror_env.tonemap_exposure = _env.tonemap_exposure; _mirror_env.tonemap_white = _env.tonemap_white
	_mirror_env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	_mirror_env.ambient_light_color = _env.ambient_light_color
	_mirror_env.ambient_light_sky_contribution = _env.ambient_light_sky_contribution
	_mirror_env.ambient_light_energy = _env.ambient_light_energy
	# Strictly strip all expensive post-FX, 3D LUT & fog from live side mirrors
	_mirror_env.glow_enabled = false; _mirror_env.fog_enabled = false
	_mirror_env.adjustment_enabled = false; _mirror_env.adjustment_color_correction = null
	_mirror_env.ssao_enabled = false; _mirror_env.ssil_enabled = false
	_mirror_env.sdfgi_enabled = false; _mirror_env.volumetric_fog_enabled = false

func apply_preset(
	preset: int,
	wetness: float,
	graphics_quality: String,
	sun_light: DirectionalLight3D
) -> float:
	var norm_preset: int = posmod(preset, 3)
	var state: Dictionary = build_preset_state(norm_preset, wetness)
	return apply_lighting_state(state, sun_light, wetness, graphics_quality, norm_preset)

func build_preset_state(preset: int, wetness: float) -> Dictionary:
	var norm_preset: int = posmod(preset, 3)
	var wet_sun_scale: float = lerpf(1.0, 0.78, wetness)
	var wet_shadow_scale: float = lerpf(1.0, 0.76, wetness)
	var wet_fog_scale: float = lerpf(1.0, 1.35, wetness)
	match norm_preset:
		GameConstants.TimePreset.SUNSET:
			return _build_sunset_state(wetness, wet_sun_scale, wet_shadow_scale, wet_fog_scale)
		GameConstants.TimePreset.NIGHT:
			return _build_night_state(wetness, wet_sun_scale, wet_shadow_scale, wet_fog_scale)
		_:
			return _build_day_state(wetness, wet_sun_scale, wet_shadow_scale, wet_fog_scale)


func blend_lighting_states(state_a: Dictionary, state_b: Dictionary, weight: float) -> Dictionary:
	# Prepared for v0.1.22 continuous Dynamic Day/Night interpolation.
	var t: float = clampf(weight, 0.0, 1.0)
	if t <= 0.0:
		return state_a.duplicate()
	if t >= 1.0:
		return state_b.duplicate()
	var blended: Dictionary = {}
	for key: Variant in state_a.keys():
		var va: Variant = state_a[key]
		if not state_b.has(key):
			blended[key] = va
			continue
		var vb: Variant = state_b[key]
		if va is float and vb is float:
			blended[key] = lerpf(float(va), float(vb), t)
		elif va is Color and vb is Color:
			blended[key] = (va as Color).lerp(vb as Color, t)
		elif va is Vector3 and vb is Vector3:
			blended[key] = (va as Vector3).lerp(vb as Vector3, t)
		else:
			blended[key] = vb if t >= 0.5 else va
	return blended


func evaluate_state_for_hour(hour_24: float, wetness: float) -> Dictionary:
	var h: float = fposmod(hour_24, 24.0)
	var sky_preset: int = get_sky_preset_for_hour(h)
	var state: Dictionary
	if h < 5.0 or h >= 20.0:
		state = build_preset_state(GameConstants.TimePreset.NIGHT, wetness)
	elif h < 6.0:
		var night_s: Dictionary = build_preset_state(GameConstants.TimePreset.NIGHT, wetness)
		var sunset_s: Dictionary = build_preset_state(GameConstants.TimePreset.SUNSET, wetness)
		state = blend_lighting_states(night_s, sunset_s, clampf(h - 5.0, 0.0, 1.0))
	elif h < 7.0:
		var sunset_s: Dictionary = build_preset_state(GameConstants.TimePreset.SUNSET, wetness)
		var day_am: Dictionary = build_preset_state(GameConstants.TimePreset.DAY, wetness)
		day_am["sun_rot"] = _eval_day_sun_rot(7.0)
		state = blend_lighting_states(sunset_s, day_am, clampf(h - 6.0, 0.0, 1.0))
	elif h < 16.0:
		state = build_preset_state(GameConstants.TimePreset.DAY, wetness)
		state["sun_rot"] = _eval_day_sun_rot(h)
	elif h < 18.0:
		var day_pm: Dictionary = build_preset_state(GameConstants.TimePreset.DAY, wetness)
		day_pm["sun_rot"] = _eval_day_sun_rot(16.0)
		var sunset_s: Dictionary = build_preset_state(GameConstants.TimePreset.SUNSET, wetness)
		var t_sunset: float = clampf((h - 16.0) / (PRESET_HOUR_SUNSET - 16.0), 0.0, 1.0)
		state = blend_lighting_states(day_pm, sunset_s, t_sunset)
	else:
		var sunset_s: Dictionary = build_preset_state(GameConstants.TimePreset.SUNSET, wetness)
		var night_s: Dictionary = build_preset_state(GameConstants.TimePreset.NIGHT, wetness)
		state = blend_lighting_states(sunset_s, night_s, clampf((h - 18.0) / 2.0, 0.0, 1.0))
	state["hour_of_day"] = h
	state["sky_preset"] = sky_preset
	return state


func apply_lighting_state(
	state: Dictionary,
	sun_light: DirectionalLight3D,
	wetness: float,
	graphics_quality: String,
	sky_preset: int
) -> float:
	if _env == null or _sky == null or sun_light == null:
		return float(state.get("hour_of_day", 9.75))

	# Strictly disable heavy mobile post-FX across all presets
	_env.ssao_enabled = false
	_env.ssil_enabled = false
	_env.sdfgi_enabled = false
	_env.volumetric_fog_enabled = false

	var hour_val: float = float(state.get("hour_of_day", PRESET_HOUR_DAY))
	var nf: float = compute_night_factor(hour_val)
	var sh_fade: float = 0.0 if nf >= GameConstants.NIGHT_SHADOW_OFF_THRESHOLD else (
		1.0 - smoothstep(GameConstants.NIGHT_SHADOW_FADE_START, GameConstants.NIGHT_SHADOW_OFF_THRESHOLD, nf)
	)
	sun_light.rotation_degrees = state["sun_rot"] as Vector3
	sun_light.light_color = state["sun_color"] as Color
	sun_light.light_energy = float(state["sun_energy"])
	sun_light.shadow_opacity = float(state["shadow_opacity"]) * sh_fade

	var sky_tex: Texture2D = _get_or_load_sky_texture(sky_preset)
	if not _configure_sky_shader(sky_tex, state, wetness):
		_apply_fallback_sky_material(state)

	if _lut_3d == null:
		_lut_3d = _EnvColorLut.create_filmic_toe3_lut_3d()
	_env.tonemap_mode = Environment.TONE_MAPPER_AGX
	_env.tonemap_exposure = float(state["tonemap_exposure"])
	_env.tonemap_white = 6.5
	_env.adjustment_enabled = true
	_env.adjustment_brightness = 1.0
	_env.adjustment_contrast = float(state.get("adjustment_contrast", 1.05))
	_env.adjustment_saturation = float(state["adjustment_saturation"])
	_env.adjustment_color_correction = _lut_3d
	_env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	_env.ambient_light_color = state["ambient_light_color"] as Color
	_env.ambient_light_sky_contribution = float(state["ambient_light_sky_contribution"])
	_env.ambient_light_energy = float(state["ambient_light_energy"])

	_env.fog_enabled = true; _env.fog_mode = Environment.FOG_MODE_EXPONENTIAL
	_base_fog_aerial = float(state["fog_aerial_perspective"]); _base_fog_color = state["horizon_col"] as Color
	_base_fog_density = float(state["fog_density"]); _base_haze_strength = float(state["haze_strength"]); _sky_hp_tinted = false
	_env.fog_light_energy = float(state["fog_light_energy"]); _env.fog_sky_affect = float(state["fog_sky_affect"])
	_apply_highland_mist_fog(_highland_mist_factor, _base_fog_density, _base_fog_color, _base_fog_aerial, hour_val, _high_pass_factor)

	var clean_q: String = graphics_quality.strip_edges().to_lower()
	_env.glow_enabled = false if clean_q == "low" else ((nf >= 0.45) if clean_q == "medium" else true)
	_env.glow_blend_mode = Environment.GLOW_BLEND_MODE_SCREEN; _env.glow_intensity = float(state["glow_intensity"])
	_env.glow_bloom = 0.05; _env.glow_hdr_threshold = 1.02; _env.glow_strength = 0.68
	sync_mirror_environment()
	return hour_val

func apply_highland_mist(altitude_m: float, state: Dictionary, hour_24: float) -> float:
	_highland_mist_factor = compute_highland_mist_factor(altitude_m)
	_high_pass_factor = compute_high_pass_factor(altitude_m)
	if _env == null: return _highland_mist_factor
	var base_dens: float = float(state.get("fog_density", _base_fog_density))
	var base_col: Color = state.get("horizon_col", _base_fog_color) as Color
	var base_aer: float = float(state.get("fog_aerial_perspective", _base_fog_aerial))
	_base_haze_strength = float(state.get("haze_strength", _base_haze_strength))
	_apply_highland_mist_fog(_highland_mist_factor, base_dens, base_col, base_aer, hour_24, _high_pass_factor)
	return _highland_mist_factor

func _apply_highland_mist_fog(mist: float, base_dens: float, base_col: Color, base_aer: float, hour_24: float, high_pass: float = 0.0) -> void:
	if _env == null: return
	var hp: float = clampf(high_pass, 0.0, 1.0)
	if mist <= 0.0 and hp <= 0.0:
		_env.fog_density = base_dens; _env.fog_light_color = base_col; _env.fog_aerial_perspective = base_aer
		if _sky_hp_tinted and _sky_shader_mat != null:
			_sky_shader_mat.set_shader_parameter("horizon_haze_color", base_col)
			_sky_shader_mat.set_shader_parameter("horizon_haze_strength", _base_haze_strength)
			_sky_hp_tinted = false
		return
	var h: float = fposmod(hour_24, 24.0); var w_day: float = 0.0; var w_sun: float = 0.0; var w_night: float = 0.0
	if h < 5.4 or h >= 19.4: w_night = 1.0
	elif h < 6.0: w_sun = clampf((h - 5.4) / 0.6, 0.0, 1.0); w_night = 1.0 - w_sun
	elif h < 7.0: w_day = clampf(h - 6.0, 0.0, 1.0); w_sun = 1.0 - w_day
	elif h <= 16.0: w_day = 1.0
	elif h < PRESET_HOUR_SUNSET: w_sun = clampf((h - 16.0) / (PRESET_HOUR_SUNSET - 16.0), 0.0, 1.0); w_day = 1.0 - w_sun
	elif h <= 18.0: w_sun = 1.0
	else: w_night = clampf((h - 18.0) / 1.4, 0.0, 1.0); w_sun = 1.0 - w_night
	_env.fog_density = base_dens + (0.00028 * w_day + 0.00022 * w_sun + 0.00008 * w_night) * mist + (0.00016 * w_day + 0.00012 * w_sun + 0.00004 * w_night) * hp
	var col_w: float = (0.28 * w_day + 0.22 * w_sun) * mist; var sun_r: float = w_sun / maxf(w_day + w_sun, 0.0001)
	var fog_col: Color = base_col.lerp(Color(0.76, 0.84, 0.90, 1.0).lerp(Color(0.78, 0.72, 0.78, 1.0), sun_r), col_w) if col_w > 0.0 else base_col
	if hp > 0.0:
		var hp_w: float = (0.24 * w_day + 0.18 * w_sun) * hp
		if hp_w > 0.0: fog_col = fog_col.lerp(Color(0.72, 0.83, 0.94, 1.0).lerp(Color(0.76, 0.72, 0.82, 1.0), sun_r), hp_w)
	_env.fog_light_color = fog_col
	var aer_t1: float = lerpf(base_aer, 0.62 * w_day + 0.56 * w_sun + base_aer * w_night, mist)
	_env.fog_aerial_perspective = lerpf(aer_t1, 0.68 * w_day + 0.62 * w_sun + base_aer * w_night, hp)
	if _sky_shader_mat != null:
		if hp > 0.0:
			_sky_shader_mat.set_shader_parameter("horizon_haze_color", base_col.lerp(fog_col, hp * 0.65))
			_sky_shader_mat.set_shader_parameter("horizon_haze_strength", _base_haze_strength + (0.08 * w_day + 0.06 * w_sun) * hp)
			_sky_hp_tinted = true
		elif _sky_hp_tinted:
			_sky_shader_mat.set_shader_parameter("horizon_haze_color", base_col)
			_sky_shader_mat.set_shader_parameter("horizon_haze_strength", _base_haze_strength)
			_sky_hp_tinted = false

func cleanup(world_env: WorldEnvironment) -> void:
	if world_env != null and is_instance_valid(world_env): world_env.environment = null
	if _env != null: _env.adjustment_color_correction = null; _env.sky = null
	if _mirror_env != null: _mirror_env.adjustment_color_correction = null; _mirror_env.sky = null
	_lut_3d = null
	if _sky != null: _sky.process_mode = Sky.PROCESS_MODE_QUALITY; _sky.sky_material = null
	if _sky_shader_mat != null: _sky_shader_mat.set_shader_parameter("sky_panorama", null); _sky_shader_mat.shader = null
	_sky_shader_mat = null; _fallback_sky_mat = null; _sky_shader = null
	_active_sky_tex = null; _bound_sky_tex = null; _custom_hdri_tex = null; _active_sky_preset = -1
	_highland_mist_factor = 0.0; _high_pass_factor = 0.0; _base_fog_density = 0.00046
	_base_fog_color = Color(0.46, 0.66, 0.89, 1.0); _base_fog_aerial = 0.56; _base_haze_strength = 0.12; _sky_hp_tinted = false
	_sky = null; _env = null; _mirror_env = null


func _load_sky_assets() -> void:
	if _sky_shader == null and ResourceLoader.exists(SKY_SHADER_PATH):
		_sky_shader = ResourceLoader.load(SKY_SHADER_PATH) as Shader


static func resolve_sky_texture_path(preset: int) -> String:
	var exr_path: String = SKY_TEX_DAY_EXR_PATH
	var jpg_path: String = SKY_TEX_DAY_PATH
	match posmod(preset, 3):
		GameConstants.TimePreset.SUNSET:
			exr_path = SKY_TEX_SUNSET_EXR_PATH; jpg_path = SKY_TEX_SUNSET_PATH
		GameConstants.TimePreset.NIGHT:
			exr_path = SKY_TEX_NIGHT_EXR_PATH; jpg_path = SKY_TEX_NIGHT_PATH
	return exr_path if ResourceLoader.exists(exr_path) else jpg_path

func _get_or_load_sky_texture(preset: int) -> Texture2D:
	if _custom_hdri_tex != null:
		return _custom_hdri_tex
	var norm_preset: int = posmod(preset, 3)
	if _active_sky_tex != null and _active_sky_preset == norm_preset:
		return _active_sky_tex
	var path: String = resolve_sky_texture_path(norm_preset)
	var jpg_fallback: String = SKY_TEX_SUNSET_PATH if norm_preset == GameConstants.TimePreset.SUNSET else (SKY_TEX_NIGHT_PATH if norm_preset == GameConstants.TimePreset.NIGHT else SKY_TEX_DAY_PATH)
	# Always unload prior active sky texture before loading the new one (single active sky in VRAM).
	_active_sky_tex = null; _bound_sky_tex = null; _active_sky_preset = -1
	if _sky_shader_mat != null: _sky_shader_mat.set_shader_parameter("sky_panorama", null)
	if ResourceLoader.exists(path):
		_active_sky_tex = ResourceLoader.load(path, "Texture2D") as Texture2D
	if _active_sky_tex == null and path != jpg_fallback and ResourceLoader.exists(jpg_fallback):
		_active_sky_tex = ResourceLoader.load(jpg_fallback, "Texture2D") as Texture2D
	if _active_sky_tex != null: _active_sky_preset = norm_preset
	return _active_sky_tex


func _configure_sky_shader(sky_tex: Texture2D, state: Dictionary, wetness: float) -> bool:
	if _sky_shader_mat == null or sky_tex == null:
		if _sky != null and _fallback_sky_mat != null:
			_sky.sky_material = _fallback_sky_mat
		return false
	if _sky != null and _sky.sky_material != _sky_shader_mat:
		_sky.sky_material = _sky_shader_mat
	if _bound_sky_tex != sky_tex:
		_sky_shader_mat.set_shader_parameter("sky_panorama", sky_tex)
		_bound_sky_tex = sky_tex
	var is_exr_sky: bool = sky_tex.resource_path.to_lower().ends_with(".exr")
	var exr_mul: float = (0.36 if _active_sky_preset == GameConstants.TimePreset.SUNSET else (0.48 if _active_sky_preset == GameConstants.TimePreset.NIGHT else 0.90)) if is_exr_sky else 1.0
	_sky_shader_mat.set_shader_parameter("cloud_drift_speed", float(state["drift_speed"]))
	_sky_shader_mat.set_shader_parameter("sky_yaw_offset", float(state["yaw_offset"]))
	_sky_shader_mat.set_shader_parameter("sky_energy", float(state["sky_energy"]) * exr_mul)
	_sky_shader_mat.set_shader_parameter("sky_tint", state["sky_tint"] as Color)
	_sky_shader_mat.set_shader_parameter("zenith_tint", state["zenith_tint"] as Color)
	_sky_shader_mat.set_shader_parameter("zenith_tint_strength", float(state["zenith_tint_str"]))
	_sky_shader_mat.set_shader_parameter("sky_vibrancy", float(state["sky_vibrancy"]))
	_sky_shader_mat.set_shader_parameter("horizon_haze_color", state["horizon_col"] as Color)
	_sky_shader_mat.set_shader_parameter("horizon_haze_strength", float(state["haze_strength"]))
	_sky_shader_mat.set_shader_parameter("sun_disc_color", state["sun_disc_col"] as Color)
	_sky_shader_mat.set_shader_parameter("sun_disc_size", float(state["sun_disc_sz"]))
	_sky_shader_mat.set_shader_parameter("sun_halo_strength", float(state["sun_halo_str"]))
	_sky_shader_mat.set_shader_parameter("wetness_overcast", wetness)
	_sky_shader_mat.set_shader_parameter("cubemap_ground_color", state["cubemap_ground_col"] as Color)
	_sky_shader_mat.set_shader_parameter("cubemap_blue_balance", float(state["cubemap_blue_bal"]))
	return true


func _apply_fallback_sky_material(state: Dictionary) -> void:
	if _fallback_sky_mat == null: return
	_fallback_sky_mat.sky_top_color = state["fb_sky_top"] as Color
	_fallback_sky_mat.sky_horizon_color = state["horizon_col"] as Color
	_fallback_sky_mat.sky_curve = float(state["fb_sky_curve"])
	_fallback_sky_mat.sky_energy_multiplier = float(state["fb_sky_energy"])
	_fallback_sky_mat.ground_bottom_color = state["fb_ground_bottom"] as Color
	_fallback_sky_mat.ground_horizon_color = state["fb_ground_horizon"] as Color
	_fallback_sky_mat.ground_curve = float(state["fb_ground_curve"])
	_fallback_sky_mat.ground_energy_multiplier = float(state["fb_ground_energy"])
	_fallback_sky_mat.sun_angle_max = float(state["fb_sun_angle_max"])
	_fallback_sky_mat.sun_curve = float(state["fb_sun_curve"])


func _build_day_state(wet: float, w_sun: float, w_sh: float, _w_fog: float) -> Dictionary:
	# Natural Neutral TOE3/ETS2 Vietnamese Tropical Day (09:45) - crisp sunlit depth, 3D LUT, zero white clip (v0.2.14 Rev 6.3)
	var horizon_col: Color = Color(0.46, 0.66, 0.89, 1.0).lerp(Color(0.44, 0.50, 0.57, 1.0), wet * 0.58)
	var def_grade: bool = (_custom_hdri_tex == null)
	return {
		"sun_rot": Vector3(-38.0, -36.0, 0.0),
		"sun_color": Color("#FFF3DC").lerp(Color(0.84, 0.90, 0.96, 1.0), wet * 0.28),
		"sun_energy": 2.30 * w_sun, "shadow_opacity": 0.94 * w_sh, "horizon_col": horizon_col,
		"drift_speed": 0.0022, "yaw_offset": 0.30 if def_grade else 0.0,
		"sky_energy": lerpf(1.12, 0.80, wet),
		"sky_tint": Color(0.99, 0.995, 1.01, 1.0) if def_grade else Color(1.0, 1.0, 1.0, 1.0),
		"zenith_tint": Color(0.70, 0.88, 1.18, 1.0) if def_grade else Color(1.0, 1.0, 1.0, 1.0),
		"zenith_tint_str": 0.22 if def_grade else 0.0, "sky_vibrancy": 1.18 if def_grade else 1.08,
		"haze_strength": 0.12, "sun_disc_col": Color(1.0, 0.95, 0.84, 1.0),
		"sun_disc_sz": 0.016, "sun_halo_str": 0.28,
		"cubemap_ground_col": Color(0.17, 0.16, 0.15, 1.0), "cubemap_blue_bal": 0.26,
		"fb_sky_top": Color(0.10, 0.42, 0.86, 1.0), "fb_sky_curve": 0.13, "fb_sky_energy": 1.08,
		"fb_ground_bottom": Color(0.24, 0.23, 0.21, 1.0), "fb_ground_horizon": Color(0.32, 0.31, 0.29, 1.0),
		"fb_ground_curve": 0.04, "fb_ground_energy": 0.78, "fb_sun_angle_max": 14.0, "fb_sun_curve": 0.07,
		"tonemap_exposure": lerpf(1.00, 0.95, wet), "adjustment_contrast": 1.05,
		"adjustment_saturation": lerpf(0.98, 0.92, wet),
		"ambient_light_color": Color(0.84, 0.87, 0.92, 1.0),
		"ambient_light_sky_contribution": 0.48, "ambient_light_energy": lerpf(0.26, 0.34, wet),
		"fog_aerial_perspective": 0.56, "fog_light_energy": 0.88,
		"fog_density": 0.00046 * lerpf(1.0, 1.80, wet), "fog_sky_affect": 0.08,
		"glow_intensity": 0.34, "hour_of_day": 9.75,
	}


func _build_sunset_state(wet: float, w_sun: float, w_sh: float, _w_fog: float) -> Dictionary:
	# Dramatic TOE3 Golden Hour (17:20) - punchy raking warm sun harmonized with 3D LUT (v0.2.14 Rev 6.3)
	var horizon_col: Color = Color(0.86, 0.52, 0.30, 1.0).lerp(Color(0.56, 0.46, 0.42, 1.0), wet * 0.36)
	return {
		"sun_rot": Vector3(-14.0, -68.0, 0.0),
		"sun_color": Color(1.0, 0.64, 0.34, 1.0).lerp(Color(0.84, 0.66, 0.54, 1.0), wet * 0.24),
		"sun_energy": 2.25 * w_sun, "shadow_opacity": 0.90 * w_sh, "horizon_col": horizon_col,
		"drift_speed": 0.0020, "yaw_offset": 0.0, "sky_energy": lerpf(1.10, 0.82, wet),
		"sky_tint": Color(1.0, 0.98, 0.95, 1.0), "zenith_tint": Color(1.0, 1.0, 1.0, 1.0),
		"zenith_tint_str": 0.0, "sky_vibrancy": 1.14, "haze_strength": 0.20,
		"sun_disc_col": Color(1.0, 0.68, 0.36, 1.0), "sun_disc_sz": 0.020, "sun_halo_str": 0.42,
		"cubemap_ground_col": Color(0.22, 0.18, 0.15, 1.0), "cubemap_blue_bal": 0.26,
		"fb_sky_top": Color(0.14, 0.26, 0.54, 1.0), "fb_sky_curve": 0.15, "fb_sky_energy": 1.02,
		"fb_ground_bottom": Color(0.18, 0.16, 0.14, 1.0), "fb_ground_horizon": Color(0.54, 0.36, 0.24, 1.0),
		"fb_ground_curve": 0.05, "fb_ground_energy": 0.80, "fb_sun_angle_max": 18.0, "fb_sun_curve": 0.09,
		"tonemap_exposure": lerpf(1.08, 1.00, wet), "adjustment_contrast": 1.08,
		"adjustment_saturation": lerpf(1.06, 0.98, wet),
		"ambient_light_color": Color(0.95, 0.84, 0.72, 1.0),
		"ambient_light_sky_contribution": 0.45, "ambient_light_energy": lerpf(0.36, 0.44, wet),
		"fog_aerial_perspective": 0.56, "fog_light_energy": 0.88,
		"fog_density": 0.00044 * lerpf(1.0, 1.65, wet), "fog_sky_affect": 0.14,
		"glow_intensity": 0.34, "hour_of_day": 17.33,
	}


func _build_night_state(wet: float, w_sun: float, w_sh: float, w_fog: float) -> Dictionary:
	# Authentic Urban Highway Night (21:30) - crisp dark road/sky so Bi-LED headlights & city windows pop
	var horizon_col: Color = Color(0.04, 0.07, 0.13, 1.0)
	return {
		"sun_rot": Vector3(-38.0, 145.0, 0.0), "sun_color": Color(0.58, 0.72, 0.98, 1.0),
		"sun_energy": 0.28 * w_sun, "shadow_opacity": 0.54 * w_sh, "horizon_col": horizon_col,
		"drift_speed": 0.0014, "yaw_offset": 0.0, "sky_energy": lerpf(0.92, 0.76, wet),
		"sky_tint": Color(0.94, 0.97, 1.0, 1.0), "zenith_tint": Color(1.0, 1.0, 1.0, 1.0),
		"zenith_tint_str": 0.0, "sky_vibrancy": 1.08, "haze_strength": 0.22,
		"sun_disc_col": Color(0.78, 0.88, 1.0, 1.0), "sun_disc_sz": 0.014, "sun_halo_str": 0.20,
		"cubemap_ground_col": Color(0.06, 0.07, 0.09, 1.0), "cubemap_blue_bal": 0.20,
		"fb_sky_top": Color(0.02, 0.045, 0.11, 1.0), "fb_sky_curve": 0.20, "fb_sky_energy": 0.72,
		"fb_ground_bottom": Color(0.05, 0.06, 0.08, 1.0), "fb_ground_horizon": Color(0.06, 0.09, 0.15, 1.0),
		"fb_ground_curve": 0.06, "fb_ground_energy": 0.62, "fb_sun_angle_max": 8.0, "fb_sun_curve": 0.04,
		"tonemap_exposure": 1.12, "adjustment_contrast": 1.08, "adjustment_saturation": 1.04,
		"ambient_light_color": Color(0.36, 0.44, 0.58, 1.0),
		"ambient_light_sky_contribution": 0.64, "ambient_light_energy": 0.30,
		"fog_aerial_perspective": 0.38, "fog_light_energy": 0.60,
		"fog_density": 0.00048 * w_fog, "fog_sky_affect": 0.12,
		"glow_intensity": 0.46, "hour_of_day": 21.5,
	}
