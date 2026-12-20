class_name EnvironmentLighting
extends Node3D

# Vietnamese Tropical Lighting & Sky Controller (v0.1.0, Forward Mobile Vulkan/Metal Safe)
# Tuned strictly to ADR-0004 luminance readability targets:
#   - DAY / SUNSET: clipped > 0.98 < 1.5%, crushed < 0.06 < 5.0%, mean_luma ~ 0.44-0.54
#   - NIGHT: readable cobalt moonlit silhouette with dramatic bus dual-headlight contrast

var _world_env: WorldEnvironment = null
var _env: Environment = null
var _sky: Sky = null
var _sky_mat: ProceduralSkyMaterial = null
var _sun_light: DirectionalLight3D = null
var _current_preset: int = GameConstants.TimePreset.DAY


func _ready() -> void:
	_ensure_nodes()
	_connect_signals()
	set_time_preset(GameConstants.TimePreset.DAY)


func _exit_tree() -> void:
	_disconnect_signals()


func _ensure_nodes() -> void:
	_world_env = get_node_or_null("WorldEnvironment") as WorldEnvironment
	if _world_env == null:
		_world_env = WorldEnvironment.new()
		_world_env.name = "WorldEnvironment"
		add_child(_world_env)

	_sky_mat = ProceduralSkyMaterial.new()
	_sky = Sky.new()
	_sky.sky_material = _sky_mat
	_sky.process_mode = Sky.PROCESS_MODE_QUALITY

	_env = Environment.new()
	_env.background_mode = Environment.BG_SKY
	_env.sky = _sky
	_env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	_env.tonemap_mode = Environment.TONE_MAPPER_ACES
	_env.tonemap_white = 4.5
	_env.sdfgi_enabled = false
	_env.ssao_enabled = false
	_env.ssil_enabled = false
	_env.fog_mode = Environment.FOG_MODE_EXPONENTIAL
	_env.fog_aerial_perspective = 0.35
	_world_env.environment = _env

	_sun_light = get_node_or_null("SunMoonLight") as DirectionalLight3D
	if _sun_light == null:
		_sun_light = DirectionalLight3D.new()
		_sun_light.name = "SunMoonLight"
		add_child(_sun_light)

	_sun_light.shadow_enabled = true
	_sun_light.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
	_sun_light.directional_shadow_split_1 = 0.25
	_sun_light.directional_shadow_max_distance = 130.0
	_sun_light.directional_shadow_blend_splits = true
	_sun_light.directional_shadow_fade_start = 0.85
	_sun_light.shadow_bias = 0.04
	_sun_light.shadow_normal_bias = 1.2
	_sun_light.shadow_blur = 1.2


func _connect_signals() -> void:
	if EventBus != null and not EventBus.sandbox_time_preset_requested.is_connected(_on_time_preset_requested):
		EventBus.sandbox_time_preset_requested.connect(_on_time_preset_requested)


func _disconnect_signals() -> void:
	if EventBus != null and EventBus.sandbox_time_preset_requested.is_connected(_on_time_preset_requested):
		EventBus.sandbox_time_preset_requested.disconnect(_on_time_preset_requested)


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
	if _env == null or _sky_mat == null or _sun_light == null:
		_ensure_nodes()

	var clamped: int = posmod(preset, 3)
	_current_preset = clamped

	match clamped:
		GameConstants.TimePreset.DAY:
			_apply_day_preset()
		GameConstants.TimePreset.SUNSET:
			_apply_sunset_preset()
		GameConstants.TimePreset.NIGHT:
			_apply_night_preset()


func _apply_day_preset() -> void:
	# Tropical Vietnam Sun (10:30 AM) — crisp azure sky, zero whiteout, lifted shadows
	_sun_light.rotation_degrees = Vector3(-52.0, -35.0, 0.0)
	_sun_light.light_color = Color(1.0, 0.96, 0.88, 1.0)
	_sun_light.light_energy = 1.35
	_sun_light.shadow_opacity = 0.76

	_sky_mat.sky_top_color = Color(0.18, 0.48, 0.82, 1.0)
	_sky_mat.sky_horizon_color = Color(0.56, 0.72, 0.82, 1.0)
	_sky_mat.sky_curve = 0.14
	_sky_mat.sky_energy_multiplier = 0.94
	_sky_mat.ground_bottom_color = Color(0.22, 0.26, 0.20, 1.0)
	_sky_mat.ground_horizon_color = Color(0.46, 0.56, 0.54, 1.0)
	_sky_mat.ground_curve = 0.04
	_sky_mat.ground_energy_multiplier = 0.86
	_sky_mat.sun_angle_max = 16.0
	_sky_mat.sun_curve = 0.08

	_env.tonemap_mode = Environment.TONE_MAPPER_ACES
	_env.tonemap_exposure = 0.92
	_env.tonemap_white = 4.5
	_env.ambient_light_color = Color(0.44, 0.50, 0.56, 1.0)
	_env.ambient_light_sky_contribution = 0.62
	_env.ambient_light_energy = 0.95
	_env.fog_enabled = true
	_env.fog_light_color = Color(0.60, 0.73, 0.82, 1.0)
	_env.fog_light_energy = 0.82
	_env.fog_density = 0.00050
	_env.fog_sky_affect = 0.20
	_env.glow_enabled = false

	if EventBus != null:
		EventBus.time_of_day_changed.emit(10.5)


func _apply_sunset_preset() -> void:
	# Golden Tropical Afternoon (17:20) — warm amber-coral sun, rich horizon, readable shadows
	_sun_light.rotation_degrees = Vector3(-16.0, -72.0, 0.0)
	_sun_light.light_color = Color(1.0, 0.66, 0.40, 1.0)
	_sun_light.light_energy = 1.10
	_sun_light.shadow_opacity = 0.70

	_sky_mat.sky_top_color = Color(0.18, 0.28, 0.52, 1.0)
	_sky_mat.sky_horizon_color = Color(0.84, 0.52, 0.32, 1.0)
	_sky_mat.sky_curve = 0.16
	_sky_mat.sky_energy_multiplier = 0.90
	_sky_mat.ground_bottom_color = Color(0.20, 0.18, 0.16, 1.0)
	_sky_mat.ground_horizon_color = Color(0.55, 0.40, 0.30, 1.0)
	_sky_mat.ground_curve = 0.05
	_sky_mat.ground_energy_multiplier = 0.85
	_sky_mat.sun_angle_max = 20.0
	_sky_mat.sun_curve = 0.10

	_env.tonemap_mode = Environment.TONE_MAPPER_ACES
	_env.tonemap_exposure = 0.96
	_env.tonemap_white = 4.5
	_env.ambient_light_color = Color(0.46, 0.39, 0.37, 1.0)
	_env.ambient_light_sky_contribution = 0.58
	_env.ambient_light_energy = 0.94
	_env.fog_enabled = true
	_env.fog_light_color = Color(0.76, 0.52, 0.38, 1.0)
	_env.fog_light_energy = 0.80
	_env.fog_density = 0.00075
	_env.fog_sky_affect = 0.25
	_env.glow_enabled = false

	if EventBus != null:
		EventBus.time_of_day_changed.emit(17.33)


func _apply_night_preset() -> void:
	# Vietnamese Night Highway (21:30) — deep cobalt moonlight so silhouettes stay legible
	# while dual bus headlights, glowing tail/turn lamps, and dashboard backlighting pop.
	_sun_light.rotation_degrees = Vector3(-42.0, 145.0, 0.0)
	_sun_light.light_color = Color(0.56, 0.70, 0.95, 1.0)
	_sun_light.light_energy = 0.28
	_sun_light.shadow_opacity = 0.55

	_sky_mat.sky_top_color = Color(0.03, 0.06, 0.14, 1.0)
	_sky_mat.sky_horizon_color = Color(0.09, 0.14, 0.25, 1.0)
	_sky_mat.sky_curve = 0.20
	_sky_mat.sky_energy_multiplier = 0.70
	_sky_mat.ground_bottom_color = Color(0.05, 0.06, 0.09, 1.0)
	_sky_mat.ground_horizon_color = Color(0.08, 0.11, 0.17, 1.0)
	_sky_mat.ground_curve = 0.06
	_sky_mat.ground_energy_multiplier = 0.65
	_sky_mat.sun_angle_max = 8.0
	_sky_mat.sun_curve = 0.04

	_env.tonemap_mode = Environment.TONE_MAPPER_ACES
	_env.tonemap_exposure = 1.04
	_env.tonemap_white = 4.5
	_env.ambient_light_color = Color(0.18, 0.24, 0.38, 1.0)
	_env.ambient_light_sky_contribution = 0.45
	_env.ambient_light_energy = 0.42
	_env.fog_enabled = true
	_env.fog_light_color = Color(0.08, 0.12, 0.20, 1.0)
	_env.fog_light_energy = 0.60
	_env.fog_density = 0.00085
	_env.fog_sky_affect = 0.15
	_env.glow_enabled = true
	_env.glow_intensity = 0.32
	_env.glow_strength = 0.55
	_env.glow_bloom = 0.06
	_env.glow_hdr_threshold = 1.25

	if EventBus != null:
		EventBus.time_of_day_changed.emit(21.5)


func _on_time_preset_requested(preset: int) -> void:
	set_time_preset(preset)
