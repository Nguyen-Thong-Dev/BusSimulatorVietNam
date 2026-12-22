class_name EnvironmentLighting
extends Node3D

# Vietnamese Tropical Lighting, Sky Shader, ReflectionProbe & Quality Controller (v0.1.11)
# Forward Mobile Vulkan/Metal Safe — tuned strictly to ADR-0004 luminance readability targets:
#   - DAY / SUNSET: clipped > 0.98 < 1.5%, crushed < 0.06 < 5.0%, mean_luma ~ 0.44-0.54
#   - NIGHT: readable cobalt moonlit silhouette with dramatic bus dual-headlight contrast

const SKY_SHADER_PATH: String = "res://shaders/vn_tropical_sky.gdshader"
const SKY_TEX_DAY_PATH: String = "res://assets/textures/sky/sky_vn_day.jpg"
const SKY_TEX_SUNSET_PATH: String = "res://assets/textures/sky/sky_vn_sunset.jpg"
const SKY_TEX_NIGHT_PATH: String = "res://assets/textures/sky/sky_vn_night.jpg"

const PROBE_HEIGHT_OFFSET_M: float = 12.0
const PROBE_MOVE_THRESHOLD_M: float = 75.0
const PROBE_MOVE_THRESHOLD_SQ: float = PROBE_MOVE_THRESHOLD_M * PROBE_MOVE_THRESHOLD_M
const WET_ACTIVE_THRESHOLD: float = 0.15

var _world_env: WorldEnvironment = null
var _env: Environment = null
var _sky: Sky = null
var _sky_shader: Shader = null
var _sky_shader_mat: ShaderMaterial = null
var _fallback_sky_mat: ProceduralSkyMaterial = null
var _active_sky_tex: Texture2D = null
var _active_sky_preset: int = -1

var _sun_light: DirectionalLight3D = null
var _reflection_probe: ReflectionProbe = null

var _current_preset: int = GameConstants.TimePreset.DAY
var _graphics_quality: String = "high"
var _wetness: float = 0.0

var _has_probe_pos: bool = false
var _last_probe_focus_pos: Vector3 = Vector3.ZERO
var _probe_initial_placed: bool = false
var _sky_refresh_pending: bool = false
var _initial_boot_frames_settled: bool = false


func _ready() -> void:
	_initial_boot_frames_settled = not OS.has_feature("mobile")
	set_process(not _initial_boot_frames_settled)
	_ensure_nodes()
	_connect_signals()
	var initial_quality: String = ProfileState.graphics_quality if ProfileState != null else "high"
	_graphics_quality = _sanitize_quality(initial_quality)
	_apply_quality_hardware_settings(_graphics_quality)
	set_time_preset(GameConstants.TimePreset.DAY)
	if _sky_refresh_pending or not _initial_boot_frames_settled:
		set_process(true)


func _process(_delta: float) -> void:
	if _sky_refresh_pending:
		# Frame 0 finished refreshing the Sky radiance cubemap in REALTIME mode; return to
		# cached QUALITY mode with zero per-frame sky cubemap baking. ReflectionProbe stays
		# permanently in UPDATE_ONCE (never toggled to UPDATE_ALWAYS — avoids Vulkan MSAA_2X
		# VK_ERROR_DEVICE_LOST / framebuffer corruption, BUG-V017-001).
		if _sky != null:
			_sky.process_mode = Sky.PROCESS_MODE_QUALITY
		_sky_refresh_pending = false
	if not _initial_boot_frames_settled:
		_initial_boot_frames_settled = true
		if _reflection_probe != null and is_instance_valid(_reflection_probe):
			_reflection_probe.visible = (_graphics_quality != "low")
	if not _sky_refresh_pending and _initial_boot_frames_settled:
		set_process(false)


func _exit_tree() -> void:
	_disconnect_signals()
	_sky_refresh_pending = false
	_initial_boot_frames_settled = true
	set_process(false)
	if _reflection_probe != null and is_instance_valid(_reflection_probe):
		_reflection_probe.visible = false
	if _world_env != null and is_instance_valid(_world_env):
		_world_env.environment = null
	if _env != null:
		_env.sky = null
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
	_active_sky_preset = -1
	_sky = null
	_env = null


func _ensure_nodes() -> void:
	_world_env = get_node_or_null("WorldEnvironment") as WorldEnvironment
	if _world_env == null:
		_world_env = WorldEnvironment.new()
		_world_env.name = "WorldEnvironment"
		add_child(_world_env)

	_load_sky_assets()

	_fallback_sky_mat = ProceduralSkyMaterial.new()
	if _sky_shader != null:
		_sky_shader_mat = ShaderMaterial.new()
		_sky_shader_mat.shader = _sky_shader
	else:
		_sky_shader_mat = null

	_sky = Sky.new()
	_sky.sky_material = _sky_shader_mat if _sky_shader_mat != null else _fallback_sky_mat
	_sky.process_mode = Sky.PROCESS_MODE_QUALITY

	_env = Environment.new()
	_env.background_mode = Environment.BG_SKY
	_env.sky = _sky
	_env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	_env.tonemap_mode = Environment.TONE_MAPPER_ACES
	_env.tonemap_white = 4.5
	_env.adjustment_enabled = true
	_env.adjustment_brightness = 1.0
	_env.adjustment_contrast = 1.04
	_env.adjustment_saturation = 1.03
	_env.sdfgi_enabled = false
	_env.ssao_enabled = false
	_env.ssil_enabled = false
	_env.fog_mode = Environment.FOG_MODE_EXPONENTIAL
	_env.fog_aerial_perspective = 0.48
	_world_env.environment = _env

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
	_sun_light.directional_shadow_split_1 = 0.25
	_sun_light.directional_shadow_max_distance = 150.0
	_sun_light.directional_shadow_blend_splits = true
	_sun_light.directional_shadow_fade_start = 0.85
	_sun_light.shadow_bias = 0.04
	_sun_light.shadow_normal_bias = 1.2
	_sun_light.shadow_blur = 1.4

	_reflection_probe = get_node_or_null("BusEnvReflectionProbe") as ReflectionProbe
	if _reflection_probe == null:
		_reflection_probe = ReflectionProbe.new()
		_reflection_probe.name = "BusEnvReflectionProbe"
		add_child(_reflection_probe)

	# Corridor-wide static UPDATE_ONCE probe (NEVER switched to UPDATE_ALWAYS at runtime,
	# avoiding Forward Mobile Vulkan MSAA_2X framebuffer corruption / VK_ERROR_DEVICE_LOST).
	# AMBIENT_DISABLED lets live Sky radiance drive diffuse ambient across Day/Sunset/Night cleanly.
	_reflection_probe.size = Vector3(3200.0, 220.0, 3200.0)
	_reflection_probe.blend_distance = 0.0
	_reflection_probe.enable_shadows = false
	_reflection_probe.cull_mask = GameConstants.VISUAL_LAYER_WORLD
	_reflection_probe.update_mode = ReflectionProbe.UPDATE_ONCE
	_reflection_probe.ambient_mode = ReflectionProbe.AMBIENT_DISABLED
	_reflection_probe.interior = false
	_reflection_probe.box_projection = false
	_reflection_probe.max_distance = 150.0
	_reflection_probe.intensity = 0.95


func _load_sky_assets() -> void:
	if _sky_shader == null and ResourceLoader.exists(SKY_SHADER_PATH):
		_sky_shader = ResourceLoader.load(SKY_SHADER_PATH) as Shader


func _get_or_load_sky_texture(preset: int) -> Texture2D:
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
	if _env == null or _sun_light == null or _reflection_probe == null:
		_ensure_nodes()

	_graphics_quality = _sanitize_quality(quality)
	_apply_quality_hardware_settings(_graphics_quality)
	_apply_current_lighting_state(false)


func get_graphics_quality() -> String:
	return _graphics_quality


func get_reflection_probe() -> ReflectionProbe:
	return _reflection_probe


func is_wet_weather_active() -> bool:
	return _wetness > WET_ACTIVE_THRESHOLD


func request_reflection_probe_update(focus_pos: Vector3, force: bool = false) -> void:
	if _reflection_probe == null or not is_instance_valid(_reflection_probe):
		return
	if not focus_pos.is_finite():
		return

	var should_update: bool = force or not _has_probe_pos
	if not should_update:
		should_update = focus_pos.distance_squared_to(_last_probe_focus_pos) >= PROBE_MOVE_THRESHOLD_SQ
	if not should_update:
		return

	_last_probe_focus_pos = focus_pos
	_has_probe_pos = true

	# Position the corridor-wide UPDATE_ONCE probe ONCE on initial spawn; never trigger
	# mid-drive cubemap reallocations or UPDATE_ALWAYS flips under Vulkan Forward Mobile MSAA_2X.
	if not _probe_initial_placed:
		_probe_initial_placed = true
		var target_pos: Vector3 = focus_pos + Vector3(0.0, PROBE_HEIGHT_OFFSET_M, 0.0)
		if _reflection_probe.is_inside_tree():
			_reflection_probe.global_position = target_pos
		else:
			_reflection_probe.position = target_pos


func _schedule_sky_radiance_refresh() -> void:
	if _sky == null:
		return
	# Pulse Sky PROCESS_MODE_REALTIME for 1 frame so aerial-perspective fog and live sky IBL
	# match the new Day/Sunset/Night/Wet state immediately without touching ReflectionProbe.
	_sky.process_mode = Sky.PROCESS_MODE_REALTIME
	_sky_refresh_pending = true
	set_process(true)


func _compute_probe_intensity() -> float:
	var wet_boost: float = lerpf(1.0, 1.14, clampf(_wetness / 0.85, 0.0, 1.0)) if is_wet_weather_active() else 1.0
	match _current_preset:
		GameConstants.TimePreset.SUNSET:
			return 0.48 * wet_boost
		GameConstants.TimePreset.NIGHT:
			return 0.14 * wet_boost
		_:
			return 0.95 * wet_boost


func compute_target_3d_scale(quality: String, is_mobile: bool = OS.has_feature("mobile")) -> float:
	match _sanitize_quality(quality):
		"low":
			return 0.55 if is_mobile else 0.75
		"medium":
			return 0.68 if is_mobile else 1.0
		_:
			return 0.80 if is_mobile else 1.0


func _apply_quality_hardware_settings(quality: String) -> void:
	if _sun_light == null or _reflection_probe == null:
		return

	var vp: Viewport = get_viewport() if is_inside_tree() else null
	var is_ios: bool = (OS.get_name() == "iOS")
	var is_mobile: bool = OS.has_feature("mobile")
	var defer_probe_on_boot: bool = is_mobile and (not _initial_boot_frames_settled)
	if vp != null:
		vp.positional_shadow_atlas_size = 0
		vp.scaling_3d_scale = compute_target_3d_scale(quality, is_mobile)
	match quality:
		"low":
			_sun_light.directional_shadow_mode = DirectionalLight3D.SHADOW_ORTHOGONAL
			_sun_light.directional_shadow_max_distance = 75.0
			_sun_light.shadow_blur = 0.8
			if vp != null:
				vp.msaa_3d = Viewport.MSAA_DISABLED
			_reflection_probe.visible = false
		"medium":
			_sun_light.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
			_sun_light.directional_shadow_max_distance = 115.0
			_sun_light.shadow_blur = 1.1
			if vp != null:
				vp.msaa_3d = Viewport.MSAA_DISABLED if is_ios else Viewport.MSAA_2X
			_reflection_probe.visible = false if defer_probe_on_boot else true
		_:
			_sun_light.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
			_sun_light.directional_shadow_max_distance = 150.0
			_sun_light.shadow_blur = 1.4
			if vp != null:
				vp.msaa_3d = Viewport.MSAA_DISABLED if is_ios else Viewport.MSAA_2X
			_reflection_probe.visible = false if defer_probe_on_boot else true
	if _sky_refresh_pending or not _initial_boot_frames_settled:
		set_process(true)


func _apply_current_lighting_state(emit_time_signal: bool) -> void:
	if _env == null or _sky == null or _sun_light == null:
		_ensure_nodes()

	match _current_preset:
		GameConstants.TimePreset.DAY:
			_apply_day_preset(emit_time_signal)
		GameConstants.TimePreset.SUNSET:
			_apply_sunset_preset(emit_time_signal)
		GameConstants.TimePreset.NIGHT:
			_apply_night_preset(emit_time_signal)

	if _reflection_probe != null and is_instance_valid(_reflection_probe):
		_reflection_probe.intensity = _compute_probe_intensity()


func _configure_sky_shader(
	sky_tex: Texture2D,
	drift_speed: float,
	sky_energy: float,
	sky_tint: Color,
	horizon_haze: Color,
	haze_strength: float,
	sun_disc_col: Color,
	sun_disc_sz: float,
	sun_halo_str: float
) -> bool:
	if _sky_shader_mat == null or sky_tex == null:
		if _sky != null and _fallback_sky_mat != null:
			_sky.sky_material = _fallback_sky_mat
		return false

	if _sky != null and _sky.sky_material != _sky_shader_mat:
		_sky.sky_material = _sky_shader_mat

	_sky_shader_mat.set_shader_parameter("sky_panorama", sky_tex)
	_sky_shader_mat.set_shader_parameter("cloud_drift_speed", drift_speed)
	_sky_shader_mat.set_shader_parameter("sky_energy", sky_energy)
	_sky_shader_mat.set_shader_parameter("sky_tint", sky_tint)
	_sky_shader_mat.set_shader_parameter("horizon_haze_color", horizon_haze)
	_sky_shader_mat.set_shader_parameter("horizon_haze_strength", haze_strength)
	_sky_shader_mat.set_shader_parameter("sun_disc_color", sun_disc_col)
	_sky_shader_mat.set_shader_parameter("sun_disc_size", sun_disc_sz)
	_sky_shader_mat.set_shader_parameter("sun_halo_strength", sun_halo_str)
	_sky_shader_mat.set_shader_parameter("wetness_overcast", _wetness)
	return true


func _apply_day_preset(emit_time_signal: bool) -> void:
	# Tropical Vietnam Sun (10:30 AM) — natural raking angle sculpting asphalt normals & cliffs
	var wet_sun_scale: float = lerpf(1.0, 0.78, _wetness)
	var wet_shadow_scale: float = lerpf(1.0, 0.76, _wetness)
	var wet_fog_scale: float = lerpf(1.0, 1.35, _wetness)

	_sun_light.rotation_degrees = Vector3(-48.0, -32.0, 0.0)
	_sun_light.light_color = Color(1.0, 0.96, 0.89, 1.0).lerp(Color(0.86, 0.91, 0.96, 1.0), _wetness * 0.25)
	_sun_light.light_energy = 1.38 * wet_sun_scale
	_sun_light.shadow_opacity = 0.74 * wet_shadow_scale

	var horizon_col: Color = Color(0.64, 0.76, 0.86, 1.0).lerp(Color(0.54, 0.63, 0.71, 1.0), _wetness * 0.35)
	var day_sky_tex: Texture2D = _get_or_load_sky_texture(GameConstants.TimePreset.DAY)
	if not _configure_sky_shader(
		day_sky_tex,
		0.0022,
		lerpf(0.95, 0.78, _wetness),
		Color(0.96, 0.99, 1.03, 1.0),
		horizon_col,
		0.36,
		Color(1.0, 0.95, 0.84, 1.0),
		0.017,
		0.28
	):
		_fallback_sky_mat.sky_top_color = Color(0.18, 0.48, 0.82, 1.0)
		_fallback_sky_mat.sky_horizon_color = horizon_col
		_fallback_sky_mat.sky_curve = 0.14
		_fallback_sky_mat.sky_energy_multiplier = 0.94
		_fallback_sky_mat.ground_bottom_color = Color(0.22, 0.26, 0.20, 1.0)
		_fallback_sky_mat.ground_horizon_color = Color(0.46, 0.56, 0.54, 1.0)
		_fallback_sky_mat.ground_curve = 0.04
		_fallback_sky_mat.ground_energy_multiplier = 0.86
		_fallback_sky_mat.sun_angle_max = 16.0
		_fallback_sky_mat.sun_curve = 0.08

	_env.tonemap_mode = Environment.TONE_MAPPER_ACES
	_env.tonemap_exposure = lerpf(0.91, 0.85, _wetness)
	_env.tonemap_white = 4.5
	_env.adjustment_enabled = true
	_env.adjustment_brightness = 1.0
	_env.adjustment_contrast = 1.04
	_env.adjustment_saturation = lerpf(1.03, 0.96, _wetness)
	_env.ambient_light_color = Color(0.45, 0.52, 0.58, 1.0)
	_env.ambient_light_sky_contribution = 0.68
	_env.ambient_light_energy = lerpf(0.96, 0.80, _wetness)
	_env.fog_enabled = true
	_env.fog_aerial_perspective = 0.48
	_env.fog_light_color = horizon_col
	_env.fog_light_energy = 0.84
	_env.fog_density = 0.00055 * wet_fog_scale
	_env.fog_sky_affect = 0.18

	if _graphics_quality == "high":
		_env.glow_enabled = true
		_env.glow_hdr_threshold = 1.48
		_env.glow_intensity = 0.16
		_env.glow_strength = 0.45
		_env.glow_bloom = 0.025
	else:
		_env.glow_enabled = false

	if emit_time_signal and EventBus != null:
		EventBus.time_of_day_changed.emit(10.5)


func _apply_sunset_preset(emit_time_signal: bool) -> void:
	# Golden Tropical Afternoon (17:20) — warm amber-coral sunlight & rich horizon mist
	var wet_sun_scale: float = lerpf(1.0, 0.78, _wetness)
	var wet_shadow_scale: float = lerpf(1.0, 0.76, _wetness)
	var wet_fog_scale: float = lerpf(1.0, 1.35, _wetness)

	_sun_light.rotation_degrees = Vector3(-15.0, -70.0, 0.0)
	_sun_light.light_color = Color(1.0, 0.68, 0.42, 1.0).lerp(Color(0.84, 0.68, 0.56, 1.0), _wetness * 0.25)
	_sun_light.light_energy = 1.15 * wet_sun_scale
	_sun_light.shadow_opacity = 0.70 * wet_shadow_scale

	var horizon_col: Color = Color(0.80, 0.56, 0.40, 1.0).lerp(Color(0.60, 0.52, 0.48, 1.0), _wetness * 0.30)
	var sunset_sky_tex: Texture2D = _get_or_load_sky_texture(GameConstants.TimePreset.SUNSET)
	if not _configure_sky_shader(
		sunset_sky_tex,
		0.0020,
		lerpf(0.98, 0.80, _wetness),
		Color(1.0, 0.97, 0.94, 1.0),
		horizon_col,
		0.40,
		Color(1.0, 0.72, 0.42, 1.0),
		0.020,
		0.36
	):
		_fallback_sky_mat.sky_top_color = Color(0.18, 0.28, 0.52, 1.0)
		_fallback_sky_mat.sky_horizon_color = horizon_col
		_fallback_sky_mat.sky_curve = 0.16
		_fallback_sky_mat.sky_energy_multiplier = 0.90
		_fallback_sky_mat.ground_bottom_color = Color(0.20, 0.18, 0.16, 1.0)
		_fallback_sky_mat.ground_horizon_color = Color(0.55, 0.40, 0.30, 1.0)
		_fallback_sky_mat.ground_curve = 0.05
		_fallback_sky_mat.ground_energy_multiplier = 0.85
		_fallback_sky_mat.sun_angle_max = 20.0
		_fallback_sky_mat.sun_curve = 0.10

	_env.tonemap_mode = Environment.TONE_MAPPER_ACES
	_env.tonemap_exposure = lerpf(1.01, 0.92, _wetness)
	_env.tonemap_white = 4.5
	_env.adjustment_enabled = true
	_env.adjustment_brightness = 1.0
	_env.adjustment_contrast = 1.05
	_env.adjustment_saturation = lerpf(1.04, 0.97, _wetness)
	_env.ambient_light_color = Color(0.48, 0.40, 0.37, 1.0)
	_env.ambient_light_sky_contribution = 0.62
	_env.ambient_light_energy = lerpf(0.94, 0.80, _wetness)
	_env.fog_enabled = true
	_env.fog_aerial_perspective = 0.52
	_env.fog_light_color = horizon_col
	_env.fog_light_energy = 0.82
	_env.fog_density = 0.00080 * wet_fog_scale
	_env.fog_sky_affect = 0.22

	if _graphics_quality == "high":
		_env.glow_enabled = true
		_env.glow_hdr_threshold = 1.45
		_env.glow_intensity = 0.18
		_env.glow_strength = 0.46
		_env.glow_bloom = 0.028
	else:
		_env.glow_enabled = false

	if emit_time_signal and EventBus != null:
		EventBus.time_of_day_changed.emit(17.33)


func _apply_night_preset(emit_time_signal: bool) -> void:
	# Vietnamese Night Highway (21:30) — readable cobalt moonlight with strong headlight contrast
	var wet_sun_scale: float = lerpf(1.0, 0.78, _wetness)
	var wet_shadow_scale: float = lerpf(1.0, 0.76, _wetness)
	var wet_fog_scale: float = lerpf(1.0, 1.35, _wetness)

	_sun_light.rotation_degrees = Vector3(-40.0, 145.0, 0.0)
	_sun_light.light_color = Color(0.58, 0.72, 0.96, 1.0)
	_sun_light.light_energy = 0.30 * wet_sun_scale
	_sun_light.shadow_opacity = 0.55 * wet_shadow_scale

	var horizon_col: Color = Color(0.08, 0.13, 0.22, 1.0)
	var night_sky_tex: Texture2D = _get_or_load_sky_texture(GameConstants.TimePreset.NIGHT)
	if not _configure_sky_shader(
		night_sky_tex,
		0.0014,
		lerpf(0.92, 0.82, _wetness),
		Color(0.92, 0.96, 1.0, 1.0),
		horizon_col,
		0.38,
		Color(0.76, 0.86, 1.0, 1.0),
		0.014,
		0.20
	):
		_fallback_sky_mat.sky_top_color = Color(0.03, 0.06, 0.14, 1.0)
		_fallback_sky_mat.sky_horizon_color = horizon_col
		_fallback_sky_mat.sky_curve = 0.20
		_fallback_sky_mat.sky_energy_multiplier = 0.70
		_fallback_sky_mat.ground_bottom_color = Color(0.05, 0.06, 0.09, 1.0)
		_fallback_sky_mat.ground_horizon_color = Color(0.08, 0.11, 0.17, 1.0)
		_fallback_sky_mat.ground_curve = 0.06
		_fallback_sky_mat.ground_energy_multiplier = 0.65
		_fallback_sky_mat.sun_angle_max = 8.0
		_fallback_sky_mat.sun_curve = 0.04

	_env.tonemap_mode = Environment.TONE_MAPPER_ACES
	_env.tonemap_exposure = 1.04
	_env.tonemap_white = 4.5
	_env.adjustment_enabled = true
	_env.adjustment_brightness = 1.0
	_env.adjustment_contrast = 1.03
	_env.adjustment_saturation = 1.02
	_env.ambient_light_color = Color(0.18, 0.25, 0.39, 1.0)
	_env.ambient_light_sky_contribution = 0.50
	_env.ambient_light_energy = 0.44
	_env.fog_enabled = true
	_env.fog_aerial_perspective = 0.38
	_env.fog_light_color = horizon_col
	_env.fog_light_energy = 0.62
	_env.fog_density = 0.00085 * wet_fog_scale
	_env.fog_sky_affect = 0.15

	if _graphics_quality == "high":
		_env.glow_enabled = true
		_env.glow_intensity = 0.30
		_env.glow_strength = 0.52
		_env.glow_bloom = 0.05
		_env.glow_hdr_threshold = 1.25
	else:
		_env.glow_enabled = false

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
	if target_q != _graphics_quality:
		apply_graphics_quality(target_q)
