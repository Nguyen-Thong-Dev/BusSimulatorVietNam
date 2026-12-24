class_name EnvironmentLighting
extends Node3D

# Vietnamese Tropical AgX Lighting, Neutral Interior Calibration, Sky Shader, Bus ReflectionProbe,
# Mirror Environment & Configurable Mobile Anti-Aliasing Controller (v0.1.14)
# Forward Mobile Metal (iOS) / Vulkan (Android) Safe:
#   - AgX filmic tonemapping (white = 6.0) + balanced sky/neutral ambient eliminating canopy cyan veil
#   - Physical ground-bounce cubemap separation & 2K equirectangular sky + HDRI drop-in API
#   - Configurable AA across ALL platforms ("off" | "fxaa" | "msaa_2x" | "msaa_2x_fxaa")
#   - Oblique 40 deg raking Day sun casting crisp A-pillar & SteeringWheel shadows onto dashboard
#   - Stripped Mirror Environment (AgX + synced ambient, zero Glow/Fog/Adjustments/SSAO/SSIL/SDFGI/VolFog)
#   - Sole Bus Child ReflectionProbe bound via register_bus_reflection_probe() (zero duplicate probe,
#     strictly locked to UPDATE_ONCE per BUG-V017-001)

const SKY_SHADER_PATH: String = "res://shaders/vn_tropical_sky.gdshader"
const SKY_TEX_DAY_PATH: String = "res://assets/textures/sky/sky_vn_day.jpg"
const SKY_TEX_SUNSET_PATH: String = "res://assets/textures/sky/sky_vn_sunset.jpg"
const SKY_TEX_NIGHT_PATH: String = "res://assets/textures/sky/sky_vn_night.jpg"

const WET_ACTIVE_THRESHOLD: float = 0.15
const VALID_AA_MODES: Array[String] = ["off", "fxaa", "msaa_2x", "msaa_2x_fxaa"]

var _world_env: WorldEnvironment = null
var _env: Environment = null
var _mirror_env: Environment = null
var _sky: Sky = null
var _sky_shader: Shader = null
var _sky_shader_mat: ShaderMaterial = null
var _fallback_sky_mat: ProceduralSkyMaterial = null
var _active_sky_tex: Texture2D = null
var _custom_hdri_tex: Texture2D = null
var _active_sky_preset: int = -1

var _sun_light: DirectionalLight3D = null
var _reflection_probe: ReflectionProbe = null

var _current_preset: int = GameConstants.TimePreset.DAY
var _graphics_quality: String = "high"
var _anti_aliasing_mode: String = "msaa_2x_fxaa"
var _wetness: float = 0.0

var _sky_refresh_pending: bool = false
var _initial_boot_frames_settled: bool = false


func _ready() -> void:
	_initial_boot_frames_settled = not OS.has_feature("mobile")
	set_process(not _initial_boot_frames_settled)
	_ensure_nodes()
	_connect_signals()
	var initial_quality: String = ProfileState.graphics_quality if ProfileState != null else "high"
	_graphics_quality = _sanitize_quality(initial_quality)
	_anti_aliasing_mode = _read_profile_aa_mode(_graphics_quality)
	_apply_quality_hardware_settings(_graphics_quality)
	set_time_preset(GameConstants.TimePreset.DAY)
	if _sky_refresh_pending or not _initial_boot_frames_settled:
		set_process(true)


func _process(_delta: float) -> void:
	if _sky_refresh_pending:
		# Frame 0 finished refreshing the Sky radiance cubemap in REALTIME mode; return to
		# cached QUALITY mode with zero per-frame sky cubemap baking. Registered bus
		# ReflectionProbe stays permanently in UPDATE_ONCE (BUG-V017-001 safety).
		if _sky != null:
			_sky.process_mode = Sky.PROCESS_MODE_QUALITY
		_sky_refresh_pending = false
	if not _initial_boot_frames_settled:
		_initial_boot_frames_settled = true
		_sync_registered_probe_state()
	if not _sky_refresh_pending and _initial_boot_frames_settled:
		set_process(false)


func _exit_tree() -> void:
	_disconnect_signals()
	_sky_refresh_pending = false
	_initial_boot_frames_settled = true
	set_process(false)
	if _reflection_probe != null and is_instance_valid(_reflection_probe):
		_reflection_probe.visible = false
	_reflection_probe = null
	if _world_env != null and is_instance_valid(_world_env):
		_world_env.environment = null
	if _env != null:
		_env.sky = null
	if _mirror_env != null:
		_mirror_env.sky = null
	if _sky != null:
		_sky.process_mode = Sky.PROCESS_MODE_QUALITY
		_sky.sky_material = null
	if _sky_shader_mat != null:
		_sky_shader_mat.set_shader_parameter("sky_panorama", null)
		_sky_shader_mat.shader = null
	_sky_shader_mat = null
	_fallback_sky_mat = null
	_sky_shader = null
	_active_sky_tex = null
	_custom_hdri_tex = null
	_active_sky_preset = -1
	_sky = null
	_env = null
	_mirror_env = null
	_world_env = null
	_sun_light = null


func _ensure_nodes() -> void:
	_world_env = get_node_or_null("WorldEnvironment") as WorldEnvironment
	if _world_env == null:
		_world_env = WorldEnvironment.new()
		_world_env.name = "WorldEnvironment"
		add_child(_world_env)

	_load_sky_assets()

	if _fallback_sky_mat == null:
		_fallback_sky_mat = ProceduralSkyMaterial.new()
	if _sky_shader != null and _sky_shader_mat == null:
		_sky_shader_mat = ShaderMaterial.new()
		_sky_shader_mat.shader = _sky_shader

	if _sky == null:
		_sky = Sky.new()
		_sky.sky_material = _sky_shader_mat if _sky_shader_mat != null else _fallback_sky_mat
		_sky.process_mode = Sky.PROCESS_MODE_QUALITY

	if _env == null:
		_env = Environment.new()
		_env.background_mode = Environment.BG_SKY
		_env.sky = _sky
		_env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
		_env.ambient_light_color = Color(0.88, 0.86, 0.82, 1.0)
		_env.ambient_light_sky_contribution = 0.55
		_env.tonemap_mode = Environment.TONE_MAPPER_AGX
		_env.tonemap_white = 6.0
		_env.adjustment_enabled = true
		_env.adjustment_brightness = 1.0
		_env.adjustment_contrast = 1.08
		_env.adjustment_saturation = 1.06
		_env.ssao_enabled = false
		_env.ssil_enabled = false
		_env.sdfgi_enabled = false
		_env.volumetric_fog_enabled = false
		_env.fog_enabled = true
		_env.fog_mode = Environment.FOG_MODE_EXPONENTIAL
		_env.fog_aerial_perspective = 0.65
		_env.glow_blend_mode = Environment.GLOW_BLEND_MODE_SCREEN
		_env.glow_hdr_threshold = 1.0
		_env.glow_bloom = 0.05
		_env.glow_strength = 0.65
		_env.glow_intensity = 0.35
	_world_env.environment = _env

	if _mirror_env == null:
		_mirror_env = Environment.new()
		_sync_mirror_environment()

	_sun_light = get_node_or_null("SunMoonLight") as DirectionalLight3D
	if _sun_light == null:
		_sun_light = DirectionalLight3D.new()
		_sun_light.name = "SunMoonLight"
		add_child(_sun_light)

	# Exclude directional shadow cascade rendering from MirrorCam_L/R (cull_mask = 1)
	# while keeping full sun + shadows in MainCamera (cull_mask = 7 = 1 | 2 | 4).
	_sun_light.layers = GameConstants.VISUAL_LAYER_MIRROR_SURFACE
	_sun_light.shadow_enabled = true
	_sun_light.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
	_sun_light.directional_shadow_split_1 = 0.28
	_sun_light.directional_shadow_max_distance = 70.0
	_sun_light.directional_shadow_blend_splits = true
	_sun_light.directional_shadow_fade_start = 0.82
	_sun_light.shadow_bias = 0.05
	_sun_light.shadow_normal_bias = 1.5
	_sun_light.shadow_blur = 1.2


func _load_sky_assets() -> void:
	if _sky_shader == null and ResourceLoader.exists(SKY_SHADER_PATH):
		_sky_shader = ResourceLoader.load(SKY_SHADER_PATH) as Shader


func _get_or_load_sky_texture(preset: int) -> Texture2D:
	if _custom_hdri_tex != null:
		return _custom_hdri_tex

	var norm_preset: int = posmod(preset, 3)
	if _active_sky_tex != null and _active_sky_preset == norm_preset:
		return _active_sky_tex

	var path: String = SKY_TEX_DAY_PATH
	match norm_preset:
		GameConstants.TimePreset.SUNSET:
			path = SKY_TEX_SUNSET_PATH
		GameConstants.TimePreset.NIGHT:
			path = SKY_TEX_NIGHT_PATH
		_:
			path = SKY_TEX_DAY_PATH

	_active_sky_tex = null
	_active_sky_preset = -1
	if _sky_shader_mat != null:
		_sky_shader_mat.set_shader_parameter("sky_panorama", null)

	if ResourceLoader.exists(path):
		_active_sky_tex = ResourceLoader.load(path, "Texture2D") as Texture2D
		if _active_sky_tex != null:
			_active_sky_preset = norm_preset
	return _active_sky_tex


func _connect_signals() -> void:
	if EventBus == null:
		return
	if not EventBus.sandbox_time_preset_requested.is_connected(_on_time_preset_requested):
		EventBus.sandbox_time_preset_requested.connect(_on_time_preset_requested)
	if not EventBus.weather_changed.is_connected(_on_weather_changed):
		EventBus.weather_changed.connect(_on_weather_changed)
	if not EventBus.settings_changed.is_connected(_on_settings_changed):
		EventBus.settings_changed.connect(_on_settings_changed)


func _disconnect_signals() -> void:
	if EventBus == null:
		return
	if EventBus.sandbox_time_preset_requested.is_connected(_on_time_preset_requested):
		EventBus.sandbox_time_preset_requested.disconnect(_on_time_preset_requested)
	if EventBus.weather_changed.is_connected(_on_weather_changed):
		EventBus.weather_changed.disconnect(_on_weather_changed)
	if EventBus.settings_changed.is_connected(_on_settings_changed):
		EventBus.settings_changed.disconnect(_on_settings_changed)


func _sanitize_quality(quality: String) -> String:
	var clean: String = quality.strip_edges().to_lower()
	if clean in ["low", "medium", "high"]:
		return clean
	return "high"


func _recommended_aa_for_quality(quality: String) -> String:
	if ProfileState != null and ProfileState.has_method("get_recommended_aa_for_quality"):
		return str(ProfileState.call("get_recommended_aa_for_quality", quality))
	match _sanitize_quality(quality):
		"low":
			return "off"
		"medium":
			return "msaa_2x"
		_:
			return "msaa_2x_fxaa"


func _sanitize_aa_mode(mode: String, fallback_quality: String = "") -> String:
	var fb_q: String = _sanitize_quality(fallback_quality) if not fallback_quality.strip_edges().is_empty() else _graphics_quality
	if ProfileState != null and ProfileState.has_method("sanitize_anti_aliasing_mode"):
		return str(ProfileState.call("sanitize_anti_aliasing_mode", mode, fb_q))
	var clean: String = mode.strip_edges().to_lower()
	if clean in VALID_AA_MODES:
		return clean
	return _recommended_aa_for_quality(fb_q)


func _read_profile_aa_mode(fallback_quality: String) -> String:
	if ProfileState != null:
		var raw_v: Variant = ProfileState.get("anti_aliasing_mode")
		if raw_v != null and not str(raw_v).strip_edges().is_empty():
			return _sanitize_aa_mode(str(raw_v), fallback_quality)
	return _recommended_aa_for_quality(fallback_quality)


# ---------------------------------------------------------------------------
# Frozen Public APIs (TECH_CONTRACTS.md Section 13.2 & Section 14.2)
# ---------------------------------------------------------------------------
func apply_anti_aliasing_mode(mode: String) -> void:
	if _env == null or _sun_light == null:
		_ensure_nodes()
	_anti_aliasing_mode = _sanitize_aa_mode(mode, _graphics_quality)
	_apply_anti_aliasing_hardware(_anti_aliasing_mode)


func get_anti_aliasing_mode() -> String:
	return _anti_aliasing_mode


func set_custom_hdri_panorama(tex: Texture2D) -> void:
	if _env == null or _sky == null or _sun_light == null:
		_ensure_nodes()
	_custom_hdri_tex = tex
	if _custom_hdri_tex == null:
		_active_sky_preset = -1
	_apply_current_lighting_state(false)
	_schedule_sky_radiance_refresh()


func get_mirror_environment() -> Environment:
	if _mirror_env == null or _env == null:
		_ensure_nodes()
	_sync_mirror_environment()
	return _mirror_env


func register_bus_reflection_probe(probe: ReflectionProbe) -> void:
	_reflection_probe = probe
	_sync_registered_probe_state()
	if not _initial_boot_frames_settled:
		set_process(true)


func get_reflection_probe() -> ReflectionProbe:
	if _reflection_probe != null and is_instance_valid(_reflection_probe):
		return _reflection_probe
	return null


func get_time_preset() -> int:
	return _current_preset


func get_time_preset_label_vi() -> String:
	match _current_preset:
		GameConstants.TimePreset.SUNSET:
			return "Chieu"
		GameConstants.TimePreset.NIGHT:
			return "Dem"
		_:
			return "Ngay"


func cycle_time_preset() -> void:
	var next_preset: int = (_current_preset + 1) % 3
	set_time_preset(next_preset)


func set_time_preset(preset: int) -> void:
	if _env == null or _sky == null or _sun_light == null:
		_ensure_nodes()

	_current_preset = posmod(preset, 3)
	_apply_current_lighting_state(true)
	_schedule_sky_radiance_refresh()


func apply_graphics_quality(quality: String) -> void:
	if _env == null or _sun_light == null:
		_ensure_nodes()

	_graphics_quality = _sanitize_quality(quality)
	_apply_quality_hardware_settings(_graphics_quality)
	_apply_current_lighting_state(false)


func get_graphics_quality() -> String:
	return _graphics_quality


func is_wet_weather_active() -> bool:
	return _wetness > WET_ACTIVE_THRESHOLD


func request_reflection_probe_update(_focus_pos: Vector3, _force: bool = false) -> void:
	# BusReflectionProbe is a child of VehiclePhysics that rides with the bus permanently
	# in UPDATE_ONCE mode (BUG-V017-001 safety). Keep visibility/intensity synced without
	# overriding the child probe's local transform or update_mode.
	_sync_registered_probe_state()


func _schedule_sky_radiance_refresh() -> void:
	if _sky == null:
		return
	# Pulse Sky PROCESS_MODE_REALTIME for 1 frame so aerial-perspective fog and live sky IBL
	# match the new Day/Sunset/Night/Wet/HDRI state immediately without touching ReflectionProbe.
	_sky.process_mode = Sky.PROCESS_MODE_REALTIME
	_sky_refresh_pending = true
	set_process(true)


func _compute_probe_intensity() -> float:
	var wet_boost: float = lerpf(1.0, 1.14, clampf(_wetness / 0.85, 0.0, 1.0)) if is_wet_weather_active() else 1.0
	match _current_preset:
		GameConstants.TimePreset.SUNSET:
			return 0.62 * wet_boost
		GameConstants.TimePreset.NIGHT:
			return 0.20 * wet_boost
		_:
			return 0.85 * wet_boost


func _sync_registered_probe_state() -> void:
	if _reflection_probe == null or not is_instance_valid(_reflection_probe):
		return
	var defer_probe_on_boot: bool = OS.has_feature("mobile") and (not _initial_boot_frames_settled)
	_reflection_probe.visible = false if (defer_probe_on_boot or _graphics_quality == "low") else true
	_reflection_probe.intensity = _compute_probe_intensity()


func _sync_mirror_environment() -> void:
	if _mirror_env == null or _env == null:
		return
	_mirror_env.background_mode = Environment.BG_SKY
	_mirror_env.sky = _sky
	_mirror_env.tonemap_mode = Environment.TONE_MAPPER_AGX
	_mirror_env.tonemap_exposure = _env.tonemap_exposure
	_mirror_env.tonemap_white = _env.tonemap_white
	_mirror_env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	_mirror_env.ambient_light_color = _env.ambient_light_color
	_mirror_env.ambient_light_sky_contribution = _env.ambient_light_sky_contribution
	_mirror_env.ambient_light_energy = _env.ambient_light_energy
	# Strictly strip all expensive post-FX & fog from live side mirrors
	_mirror_env.glow_enabled = false
	_mirror_env.fog_enabled = false
	_mirror_env.adjustment_enabled = false
	_mirror_env.ssao_enabled = false
	_mirror_env.ssil_enabled = false
	_mirror_env.sdfgi_enabled = false
	_mirror_env.volumetric_fog_enabled = false


func _apply_anti_aliasing_hardware(mode: String) -> void:
	var vp: Viewport = get_viewport() if is_inside_tree() else null
	if vp == null:
		return
	match _sanitize_aa_mode(mode, _graphics_quality):
		"off":
			vp.msaa_3d = Viewport.MSAA_DISABLED
			vp.screen_space_aa = Viewport.SCREEN_SPACE_AA_DISABLED
		"fxaa":
			vp.msaa_3d = Viewport.MSAA_DISABLED
			vp.screen_space_aa = Viewport.SCREEN_SPACE_AA_FXAA
		"msaa_2x":
			vp.msaa_3d = Viewport.MSAA_2X
			vp.screen_space_aa = Viewport.SCREEN_SPACE_AA_DISABLED
		_:
			vp.msaa_3d = Viewport.MSAA_2X
			vp.screen_space_aa = Viewport.SCREEN_SPACE_AA_FXAA


func compute_target_3d_scale(quality: String, is_mobile: bool = OS.has_feature("mobile")) -> float:
	match _sanitize_quality(quality):
		"low":
			return 0.55 if is_mobile else 0.75
		"medium":
			return 0.68 if is_mobile else 1.0
		_:
			return 0.80 if is_mobile else 1.0


func _apply_quality_hardware_settings(quality: String) -> void:
	if _sun_light == null:
		return

	var vp: Viewport = get_viewport() if is_inside_tree() else null
	var is_mobile: bool = OS.has_feature("mobile")
	if vp != null:
		vp.positional_shadow_atlas_size = 0
		vp.scaling_3d_scale = compute_target_3d_scale(quality, is_mobile)

	_sun_light.shadow_bias = 0.05
	_sun_light.shadow_normal_bias = 1.5
	_sun_light.directional_shadow_fade_start = 0.82

	match quality:
		"low":
			_sun_light.directional_shadow_mode = DirectionalLight3D.SHADOW_ORTHOGONAL
			_sun_light.directional_shadow_max_distance = 50.0
			_sun_light.shadow_blur = 0.8
		_:
			# Both "medium" (mobile default) and "high" run PSSM 2-splits across all platforms
			_sun_light.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
			_sun_light.directional_shadow_split_1 = 0.28
			_sun_light.directional_shadow_max_distance = 70.0
			_sun_light.directional_shadow_blend_splits = true
			_sun_light.shadow_blur = 1.2

	_apply_anti_aliasing_hardware(_anti_aliasing_mode)
	_sync_registered_probe_state()
	if _sky_refresh_pending or not _initial_boot_frames_settled:
		set_process(true)


func _apply_current_lighting_state(emit_time_signal: bool) -> void:
	if _env == null or _sky == null or _sun_light == null:
		_ensure_nodes()

	# Strictly disable heavy mobile post-FX across all presets
	_env.ssao_enabled = false
	_env.ssil_enabled = false
	_env.sdfgi_enabled = false
	_env.volumetric_fog_enabled = false

	match _current_preset:
		GameConstants.TimePreset.DAY:
			_apply_day_preset(emit_time_signal)
		GameConstants.TimePreset.SUNSET:
			_apply_sunset_preset(emit_time_signal)
		GameConstants.TimePreset.NIGHT:
			_apply_night_preset(emit_time_signal)

	_sync_mirror_environment()
	_sync_registered_probe_state()


func _configure_sky_shader(
	sky_tex: Texture2D,
	drift_speed: float,
	yaw_offset: float,
	sky_energy: float,
	sky_tint: Color,
	zenith_tint: Color,
	zenith_tint_str: float,
	sky_vibrancy: float,
	horizon_haze: Color,
	haze_strength: float,
	sun_disc_col: Color,
	sun_disc_sz: float,
	sun_halo_str: float,
	cubemap_ground_col: Color,
	cubemap_blue_bal: float
) -> bool:
	if _sky_shader_mat == null or sky_tex == null:
		if _sky != null and _fallback_sky_mat != null:
			_sky.sky_material = _fallback_sky_mat
		return false

	if _sky != null and _sky.sky_material != _sky_shader_mat:
		_sky.sky_material = _sky_shader_mat

	_sky_shader_mat.set_shader_parameter("sky_panorama", sky_tex)
	_sky_shader_mat.set_shader_parameter("cloud_drift_speed", drift_speed)
	_sky_shader_mat.set_shader_parameter("sky_yaw_offset", yaw_offset)
	_sky_shader_mat.set_shader_parameter("sky_energy", sky_energy)
	_sky_shader_mat.set_shader_parameter("sky_tint", sky_tint)
	_sky_shader_mat.set_shader_parameter("zenith_tint", zenith_tint)
	_sky_shader_mat.set_shader_parameter("zenith_tint_strength", zenith_tint_str)
	_sky_shader_mat.set_shader_parameter("sky_vibrancy", sky_vibrancy)
	_sky_shader_mat.set_shader_parameter("horizon_haze_color", horizon_haze)
	_sky_shader_mat.set_shader_parameter("horizon_haze_strength", haze_strength)
	_sky_shader_mat.set_shader_parameter("sun_disc_color", sun_disc_col)
	_sky_shader_mat.set_shader_parameter("sun_disc_size", sun_disc_sz)
	_sky_shader_mat.set_shader_parameter("sun_halo_strength", sun_halo_str)
	_sky_shader_mat.set_shader_parameter("wetness_overcast", _wetness)
	_sky_shader_mat.set_shader_parameter("cubemap_ground_color", cubemap_ground_col)
	_sky_shader_mat.set_shader_parameter("cubemap_blue_balance", cubemap_blue_bal)
	return true


func _apply_day_preset(emit_time_signal: bool) -> void:
	# Tropical Vietnam Sun (09:45 AM) — 40 deg oblique raking angle casting crisp A-pillar
	# & SteeringWheel shadows onto dashboard with balanced neutral interior fill (v0.1.14)
	var wet_sun_scale: float = lerpf(1.0, 0.78, _wetness)
	var wet_shadow_scale: float = lerpf(1.0, 0.76, _wetness)
	var wet_fog_scale: float = lerpf(1.0, 1.35, _wetness)

	_sun_light.rotation_degrees = Vector3(-40.0, -34.0, 0.0)
	_sun_light.light_color = Color("#FFF4E2").lerp(Color(0.87, 0.92, 0.97, 1.0), _wetness * 0.24)
	_sun_light.light_energy = 1.60 * wet_sun_scale
	_sun_light.shadow_opacity = 0.84 * wet_shadow_scale

	var horizon_col: Color = Color(0.62, 0.75, 0.88, 1.0).lerp(Color(0.54, 0.62, 0.70, 1.0), _wetness * 0.44)
	var day_sky_tex: Texture2D = _get_or_load_sky_texture(GameConstants.TimePreset.DAY)
	var use_default_day_grade: bool = (_custom_hdri_tex == null)
	if not _configure_sky_shader(
		day_sky_tex,
		0.0022,
		0.30 if use_default_day_grade else 0.0,
		lerpf(1.08, 0.84, _wetness),
		Color(0.99, 0.995, 1.01, 1.0) if use_default_day_grade else Color(1.0, 1.0, 1.0, 1.0),
		Color(0.76, 0.91, 1.15, 1.0) if use_default_day_grade else Color(1.0, 1.0, 1.0, 1.0),
		0.28 if use_default_day_grade else 0.0,
		1.14 if use_default_day_grade else 1.06,
		horizon_col,
		0.24,
		Color(1.0, 0.95, 0.85, 1.0),
		0.017,
		0.30,
		Color(0.44, 0.43, 0.40, 1.0),
		0.44
	):
		_fallback_sky_mat.sky_top_color = Color(0.14, 0.46, 0.84, 1.0)
		_fallback_sky_mat.sky_horizon_color = horizon_col
		_fallback_sky_mat.sky_curve = 0.14
		_fallback_sky_mat.sky_energy_multiplier = 1.02
		_fallback_sky_mat.ground_bottom_color = Color(0.36, 0.35, 0.32, 1.0)
		_fallback_sky_mat.ground_horizon_color = Color(0.46, 0.45, 0.42, 1.0)
		_fallback_sky_mat.ground_curve = 0.04
		_fallback_sky_mat.ground_energy_multiplier = 0.86
		_fallback_sky_mat.sun_angle_max = 16.0
		_fallback_sky_mat.sun_curve = 0.08

	_env.tonemap_mode = Environment.TONE_MAPPER_AGX
	_env.tonemap_exposure = lerpf(1.02, 0.96, _wetness)
	_env.tonemap_white = 6.0
	_env.adjustment_enabled = true
	_env.adjustment_brightness = 1.0
	_env.adjustment_contrast = 1.08
	_env.adjustment_saturation = lerpf(1.06, 1.01, _wetness)
	_env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	_env.ambient_light_color = Color(0.88, 0.86, 0.82, 1.0)
	_env.ambient_light_sky_contribution = 0.55
	_env.ambient_light_energy = lerpf(0.44, 0.46, _wetness)

	_env.fog_enabled = true
	_env.fog_mode = Environment.FOG_MODE_EXPONENTIAL
	_env.fog_aerial_perspective = 0.65
	_env.fog_light_color = horizon_col
	_env.fog_light_energy = 0.86
	_env.fog_density = 0.00052 * wet_fog_scale
	_env.fog_sky_affect = 0.16

	_env.glow_enabled = (_graphics_quality != "low")
	_env.glow_blend_mode = Environment.GLOW_BLEND_MODE_SCREEN
	_env.glow_intensity = 0.35
	_env.glow_bloom = 0.05
	_env.glow_hdr_threshold = 1.0
	_env.glow_strength = 0.65

	if emit_time_signal and EventBus != null:
		EventBus.time_of_day_changed.emit(9.75)


func _apply_sunset_preset(emit_time_signal: bool) -> void:
	# Golden Tropical Afternoon (17:20) — warm amber-coral sunlight & natural horizon fade
	var wet_sun_scale: float = lerpf(1.0, 0.78, _wetness)
	var wet_shadow_scale: float = lerpf(1.0, 0.76, _wetness)
	var wet_fog_scale: float = lerpf(1.0, 1.35, _wetness)

	_sun_light.rotation_degrees = Vector3(-18.0, -68.0, 0.0)
	_sun_light.light_color = Color(1.0, 0.72, 0.46, 1.0).lerp(Color(0.85, 0.70, 0.58, 1.0), _wetness * 0.24)
	_sun_light.light_energy = 1.38 * wet_sun_scale
	_sun_light.shadow_opacity = 0.78 * wet_shadow_scale

	var horizon_col: Color = Color(0.84, 0.62, 0.44, 1.0).lerp(Color(0.60, 0.52, 0.48, 1.0), _wetness * 0.32)
	var sunset_sky_tex: Texture2D = _get_or_load_sky_texture(GameConstants.TimePreset.SUNSET)
	if not _configure_sky_shader(
		sunset_sky_tex,
		0.0020,
		0.0,
		lerpf(1.08, 0.86, _wetness),
		Color(1.0, 0.98, 0.95, 1.0),
		Color(1.0, 1.0, 1.0, 1.0),
		0.0,
		1.10,
		horizon_col,
		0.36,
		Color(1.0, 0.74, 0.44, 1.0),
		0.020,
		0.38,
		Color(0.50, 0.44, 0.38, 1.0),
		0.28
	):
		_fallback_sky_mat.sky_top_color = Color(0.16, 0.28, 0.56, 1.0)
		_fallback_sky_mat.sky_horizon_color = horizon_col
		_fallback_sky_mat.sky_curve = 0.16
		_fallback_sky_mat.sky_energy_multiplier = 0.98
		_fallback_sky_mat.ground_bottom_color = Color(0.20, 0.18, 0.16, 1.0)
		_fallback_sky_mat.ground_horizon_color = Color(0.55, 0.40, 0.30, 1.0)
		_fallback_sky_mat.ground_curve = 0.05
		_fallback_sky_mat.ground_energy_multiplier = 0.85
		_fallback_sky_mat.sun_angle_max = 20.0
		_fallback_sky_mat.sun_curve = 0.10

	_env.tonemap_mode = Environment.TONE_MAPPER_AGX
	_env.tonemap_exposure = lerpf(1.06, 0.98, _wetness)
	_env.tonemap_white = 6.0
	_env.adjustment_enabled = true
	_env.adjustment_brightness = 1.0
	_env.adjustment_contrast = 1.08
	_env.adjustment_saturation = lerpf(1.08, 1.02, _wetness)
	_env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	_env.ambient_light_color = Color(0.95, 0.85, 0.75, 1.0)
	_env.ambient_light_sky_contribution = 0.56
	_env.ambient_light_energy = lerpf(0.75, 0.94, _wetness)

	_env.fog_enabled = true
	_env.fog_mode = Environment.FOG_MODE_EXPONENTIAL
	_env.fog_aerial_perspective = 0.70
	_env.fog_light_color = horizon_col
	_env.fog_light_energy = 0.86
	_env.fog_density = 0.00075 * wet_fog_scale
	_env.fog_sky_affect = 0.20

	_env.glow_enabled = (_graphics_quality != "low")
	_env.glow_blend_mode = Environment.GLOW_BLEND_MODE_SCREEN
	_env.glow_intensity = 0.35
	_env.glow_bloom = 0.05
	_env.glow_hdr_threshold = 1.0
	_env.glow_strength = 0.65

	if emit_time_signal and EventBus != null:
		EventBus.time_of_day_changed.emit(17.33)


func _apply_night_preset(emit_time_signal: bool) -> void:
	# Vietnamese Night Highway (21:30) — readable cobalt moonlight with strong headlight & LCD glow
	var wet_sun_scale: float = lerpf(1.0, 0.78, _wetness)
	var wet_shadow_scale: float = lerpf(1.0, 0.76, _wetness)
	var wet_fog_scale: float = lerpf(1.0, 1.35, _wetness)

	_sun_light.rotation_degrees = Vector3(-38.0, 145.0, 0.0)
	_sun_light.light_color = Color(0.56, 0.70, 0.96, 1.0)
	_sun_light.light_energy = 0.32 * wet_sun_scale
	_sun_light.shadow_opacity = 0.62 * wet_shadow_scale

	var horizon_col: Color = Color(0.08, 0.13, 0.23, 1.0)
	var night_sky_tex: Texture2D = _get_or_load_sky_texture(GameConstants.TimePreset.NIGHT)
	if not _configure_sky_shader(
		night_sky_tex,
		0.0014,
		0.0,
		lerpf(1.02, 0.88, _wetness),
		Color(0.94, 0.97, 1.0, 1.0),
		Color(1.0, 1.0, 1.0, 1.0),
		0.0,
		1.06,
		horizon_col,
		0.32,
		Color(0.78, 0.88, 1.0, 1.0),
		0.014,
		0.22,
		Color(0.06, 0.07, 0.08, 1.0),
		0.18
	):
		_fallback_sky_mat.sky_top_color = Color(0.03, 0.06, 0.15, 1.0)
		_fallback_sky_mat.sky_horizon_color = horizon_col
		_fallback_sky_mat.sky_curve = 0.20
		_fallback_sky_mat.sky_energy_multiplier = 0.78
		_fallback_sky_mat.ground_bottom_color = Color(0.05, 0.06, 0.09, 1.0)
		_fallback_sky_mat.ground_horizon_color = Color(0.08, 0.11, 0.17, 1.0)
		_fallback_sky_mat.ground_curve = 0.06
		_fallback_sky_mat.ground_energy_multiplier = 0.68
		_fallback_sky_mat.sun_angle_max = 8.0
		_fallback_sky_mat.sun_curve = 0.04

	_env.tonemap_mode = Environment.TONE_MAPPER_AGX
	_env.tonemap_exposure = 1.08
	_env.tonemap_white = 6.0
	_env.adjustment_enabled = true
	_env.adjustment_brightness = 1.0
	_env.adjustment_contrast = 1.08
	_env.adjustment_saturation = 1.06
	_env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	_env.ambient_light_color = Color(0.36, 0.42, 0.54, 1.0)
	_env.ambient_light_sky_contribution = 0.70
	_env.ambient_light_energy = 0.35

	_env.fog_enabled = true
	_env.fog_mode = Environment.FOG_MODE_EXPONENTIAL
	_env.fog_aerial_perspective = 0.55
	_env.fog_light_color = horizon_col
	_env.fog_light_energy = 0.65
	_env.fog_density = 0.00080 * wet_fog_scale
	_env.fog_sky_affect = 0.15

	_env.glow_enabled = (_graphics_quality != "low")
	_env.glow_blend_mode = Environment.GLOW_BLEND_MODE_SCREEN
	_env.glow_intensity = 0.42
	_env.glow_bloom = 0.05
	_env.glow_hdr_threshold = 1.0
	_env.glow_strength = 0.65

	if emit_time_signal and EventBus != null:
		EventBus.time_of_day_changed.emit(21.5)


func _on_time_preset_requested(preset: int) -> void:
	set_time_preset(preset)


func _on_weather_changed(weather_id: String, rain_intensity: float) -> void:
	var clean_id: String = weather_id.strip_edges().to_lower()
	var target_wet: float = clampf(rain_intensity, 0.0, 1.0)
	if clean_id == "wet_after_rain" and rain_intensity <= 0.0:
		target_wet = 0.85
	elif clean_id == "dry_sunny" and rain_intensity <= 0.0:
		target_wet = 0.0

	if not is_equal_approx(target_wet, _wetness):
		_wetness = target_wet
		_apply_current_lighting_state(false)
		_schedule_sky_radiance_refresh()


func _on_settings_changed() -> void:
	if ProfileState == null:
		return
	var target_q: String = _sanitize_quality(ProfileState.graphics_quality)
	var target_aa: String = _read_profile_aa_mode(target_q)
	if target_aa != _anti_aliasing_mode:
		_anti_aliasing_mode = target_aa
		if target_q == _graphics_quality:
			_apply_anti_aliasing_hardware(_anti_aliasing_mode)
	if target_q != _graphics_quality:
		apply_graphics_quality(target_q)
