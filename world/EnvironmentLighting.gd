class_name EnvironmentLighting
extends Node3D

# Vietnamese Tropical AgX Lighting, Dynamic Day/Night Cycle, Night Shadow Suppression,
# Sky Shader, Bus ReflectionProbe, Mirror Env & Quality/AA/Shadows Thin Facade (v0.2.5, ADR-0007).
# Delegates sky/preset/blend calibration to world/env/EnvSkyPresets.gd and hardware
# quality/AA/shadow/resolution/probe gating to world/env/EnvQualityAA.gd.

const _EnvSkyPresetsScript := preload("res://world/env/EnvSkyPresets.gd")
const _EnvQualityAAScript := preload("res://world/env/EnvQualityAA.gd")

const SKY_SHADER_PATH: String = _EnvSkyPresetsScript.SKY_SHADER_PATH
const SKY_TEX_DAY_PATH: String = _EnvSkyPresetsScript.SKY_TEX_DAY_PATH
const SKY_TEX_SUNSET_PATH: String = _EnvSkyPresetsScript.SKY_TEX_SUNSET_PATH
const SKY_TEX_NIGHT_PATH: String = _EnvSkyPresetsScript.SKY_TEX_NIGHT_PATH

const WET_ACTIVE_THRESHOLD: float = _EnvQualityAAScript.WET_ACTIVE_THRESHOLD
const VALID_AA_MODES: Array[String] = _EnvQualityAAScript.VALID_AA_MODES
const DYNAMIC_CYCLE_UPDATE_INTERVAL_SEC: float = 0.25
const DYNAMIC_CYCLE_EMIT_INTERVAL_SEC: float = 1.0

var _world_env: WorldEnvironment = null
var _sun_light: DirectionalLight3D = null
var _sky_presets: _EnvSkyPresetsScript = _EnvSkyPresetsScript.new()
var _quality_aa: _EnvQualityAAScript = _EnvQualityAAScript.new()

var _current_preset: int = GameConstants.TimePreset.DAY
var _last_sky_preset: int = -1
var _current_hour_24: float = _EnvSkyPresetsScript.PRESET_HOUR_DAY
var _wetness: float = 0.0
var _dynamic_cycle_enabled: bool = true
var _cycle_lighting_accum: float = 0.0
var _cycle_emit_accum: float = 0.0

var _sky_refresh_pending: bool = false
var _initial_boot_frames_settled: bool = false
var _last_global_nf: float = -1.0
var _last_global_tier: int = -1
var _player_altitude_m: float = 0.0
var _last_applied_altitude_m: float = 0.0


func _init() -> void:
	process_mode = Node.PROCESS_MODE_PAUSABLE


func _ready() -> void:
	_initial_boot_frames_settled = false
	_dynamic_cycle_enabled = bool(ProfileState.dynamic_day_night_cycle) if ProfileState != null else true
	_ensure_nodes()
	_connect_signals()
	_quality_aa.initialize_from_profile()
	_apply_quality_hardware_settings(_quality_aa.get_graphics_quality())
	set_time_preset(GameConstants.TimePreset.DAY)
	_sync_process_state()


func _process(delta: float) -> void:
	var sky_was_pending: bool = _sky_refresh_pending
	if _sky_refresh_pending:
		# Frame 0 finished refreshing the Sky radiance cubemap in REALTIME mode; return to
		# cached QUALITY mode with zero per-frame sky cubemap baking.
		if _sky_presets != null:
			_sky_presets.set_sky_realtime_refresh(false)
		_sky_refresh_pending = false
	if not _initial_boot_frames_settled:
		_initial_boot_frames_settled = true
		if _quality_aa != null:
			_quality_aa.sync_registered_probe_state(_current_preset, _wetness, _initial_boot_frames_settled)
	if _quality_aa != null:
		_quality_aa.step_probe_rebake(sky_was_pending, _initial_boot_frames_settled)
	if not _dynamic_cycle_enabled:
		_sync_process_state()
		return
	if is_inside_tree() and get_tree() != null and get_tree().paused:
		return
	var dt: float = maxf(delta, 0.0)
	if dt <= 0.0:
		return
	_current_hour_24 = fposmod(_current_hour_24 + dt * GameConstants.DYNAMIC_CYCLE_GAME_HOURS_PER_REAL_SEC, 24.0)
	_cycle_lighting_accum += dt
	if _cycle_lighting_accum >= DYNAMIC_CYCLE_UPDATE_INTERVAL_SEC:
		_cycle_lighting_accum = fmod(_cycle_lighting_accum, DYNAMIC_CYCLE_UPDATE_INTERVAL_SEC)
		_apply_lighting_for_current_hour(false, false)
	_cycle_emit_accum += dt
	if _cycle_emit_accum >= DYNAMIC_CYCLE_EMIT_INTERVAL_SEC:
		_cycle_emit_accum = fmod(_cycle_emit_accum, DYNAMIC_CYCLE_EMIT_INTERVAL_SEC)
		if EventBus != null:
			EventBus.time_of_day_changed.emit(_current_hour_24)


func _exit_tree() -> void:
	_disconnect_signals()
	_sky_refresh_pending = false; _initial_boot_frames_settled = true; _last_sky_preset = -1
	_cycle_lighting_accum = 0.0; _cycle_emit_accum = 0.0
	_last_global_nf = -1.0; _last_global_tier = -1
	_player_altitude_m = 0.0; _last_applied_altitude_m = 0.0
	RenderingServer.global_shader_parameter_set(&"bsvn_night_factor", 0.0)
	RenderingServer.global_shader_parameter_set(&"bsvn_graphics_tier", 1)
	set_process(false)
	if _quality_aa != null: _quality_aa.cleanup(); _quality_aa = null
	if _sky_presets != null: _sky_presets.cleanup(_world_env); _sky_presets = null
	_world_env = null; _sun_light = null


func _ensure_submodules() -> void:
	if _sky_presets == null: _sky_presets = _EnvSkyPresetsScript.new()
	if _quality_aa == null: _quality_aa = _EnvQualityAAScript.new()

func _ensure_ready_nodes() -> void:
	_ensure_submodules()
	if not _sky_presets.has_environment() or _sun_light == null: _ensure_nodes()


func _ensure_nodes() -> void:
	_ensure_submodules()
	_world_env = get_node_or_null("WorldEnvironment") as WorldEnvironment
	if _world_env == null:
		_world_env = WorldEnvironment.new()
		_world_env.name = "WorldEnvironment"
		add_child(_world_env)

	_sky_presets.ensure_resources(_world_env)

	_sun_light = get_node_or_null("SunMoonLight") as DirectionalLight3D
	if _sun_light == null:
		_sun_light = DirectionalLight3D.new()
		_sun_light.name = "SunMoonLight"
		add_child(_sun_light)
	_quality_aa.configure_sun_light_defaults(_sun_light)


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


func _get_active_viewport() -> Viewport:
	return get_viewport() if is_inside_tree() else null


# ---------------------------------------------------------------------------
# Frozen Public APIs (docs/studio/contracts/ui_av.md Section 2 & 7)
# ---------------------------------------------------------------------------
func apply_anti_aliasing_mode(mode: String) -> void:
	_ensure_ready_nodes()
	var applied_mode: String = _quality_aa.set_anti_aliasing_mode(mode)
	_quality_aa.apply_anti_aliasing_hardware(_get_active_viewport(), applied_mode)


func get_anti_aliasing_mode() -> String: return _quality_aa.get_anti_aliasing_mode() if _quality_aa != null else "msaa_2x"

func set_custom_hdri_panorama(tex: Texture2D) -> void:
	_ensure_ready_nodes()
	_sky_presets.set_custom_hdri_panorama(tex)
	_apply_lighting_for_current_hour(false, true)

func get_mirror_environment() -> Environment:
	_ensure_ready_nodes()
	return _sky_presets.get_mirror_environment()

func register_bus_reflection_probe(probe: ReflectionProbe) -> void:
	_ensure_submodules()
	_quality_aa.register_bus_reflection_probe(probe, _current_preset, _wetness, _initial_boot_frames_settled)
	_sync_process_state()

func get_reflection_probe() -> ReflectionProbe: return _quality_aa.get_reflection_probe() if _quality_aa != null else null
func get_time_preset() -> int: return _current_preset
func get_current_hour_24() -> float: return _current_hour_24
func is_dynamic_cycle_enabled() -> bool: return _dynamic_cycle_enabled

func set_dynamic_cycle_enabled(enabled: bool) -> void:
	_dynamic_cycle_enabled = enabled; _cycle_lighting_accum = 0.0; _cycle_emit_accum = 0.0
	_sync_process_state()

func set_hour_of_day(hour_24: float, emit_signal: bool = true) -> void:
	_ensure_ready_nodes()
	var prev_nf: float = _EnvSkyPresetsScript.compute_night_factor(_current_hour_24)
	_current_hour_24 = fposmod(hour_24, 24.0)
	_cycle_lighting_accum = 0.0; _cycle_emit_accum = 0.0
	var nf_jump: bool = absf(_EnvSkyPresetsScript.compute_night_factor(_current_hour_24) - prev_nf) >= 0.20
	_apply_lighting_for_current_hour(emit_signal, nf_jump)

func flush_pending_sky_refresh() -> void:
	if not _initial_boot_frames_settled:
		_initial_boot_frames_settled = true
		if _quality_aa != null: _quality_aa.sync_registered_probe_state(_current_preset, _wetness, true)
	if _sky_refresh_pending and _sky_presets != null:
		_sky_presets.set_sky_realtime_refresh(false); _sky_refresh_pending = false
	if _quality_aa != null and _quality_aa.has_pending_probe_rebake(): _quality_aa.flush_pending_probe_rebake()
	_sync_process_state()

func get_time_preset_label_vi() -> String:
	_ensure_submodules()
	return _sky_presets.get_time_preset_label_vi(_current_preset)

func cycle_time_preset() -> void: set_time_preset((_current_preset + 1) % 3)

func set_player_altitude_m(altitude_m: float, force: bool = false) -> void:
	if not is_finite(altitude_m):
		return
	_player_altitude_m = altitude_m
	var crossed_lowland: bool = (altitude_m <= _EnvSkyPresetsScript.HIGHLAND_MIST_START_ALT_M and _last_applied_altitude_m > _EnvSkyPresetsScript.HIGHLAND_MIST_START_ALT_M) or (altitude_m <= _EnvSkyPresetsScript.HIGH_PASS_START_ALT_M and _last_applied_altitude_m > _EnvSkyPresetsScript.HIGH_PASS_START_ALT_M)
	if not force and not crossed_lowland and absf(altitude_m - _last_applied_altitude_m) < 3.0:
		return
	var target_mist: float = _EnvSkyPresetsScript.compute_highland_mist_factor(_player_altitude_m)
	var prev_mist: float = _sky_presets.get_highland_mist_factor() if _sky_presets != null else 0.0
	_last_applied_altitude_m = altitude_m
	if not force and target_mist <= 0.0 and prev_mist <= 0.0:
		return
	_ensure_ready_nodes()
	var state: Dictionary = _sky_presets.evaluate_state_for_hour(_current_hour_24, _wetness)
	_sky_presets.apply_highland_mist(_player_altitude_m, state, _current_hour_24)

func get_highland_mist_factor() -> float:
	return _EnvSkyPresetsScript.compute_highland_mist_factor(_player_altitude_m)

func get_high_pass_factor() -> float:
	return _EnvSkyPresetsScript.compute_high_pass_factor(_player_altitude_m)

func set_time_preset(preset: int) -> void:
	_ensure_ready_nodes()
	_current_preset = posmod(preset, 3); _last_sky_preset = _current_preset
	_cycle_lighting_accum = 0.0; _cycle_emit_accum = 0.0
	_last_applied_altitude_m = _player_altitude_m
	_sky_presets.set_highland_mist_factor(_EnvSkyPresetsScript.compute_highland_mist_factor(_player_altitude_m))
	_sky_presets.set_high_pass_factor(_EnvSkyPresetsScript.compute_high_pass_factor(_player_altitude_m))
	_current_hour_24 = _sky_presets.apply_preset(_current_preset, _wetness, _quality_aa.get_graphics_quality(), _sun_light)
	_sync_night_shadow_suppression()
	_quality_aa.sync_registered_probe_state(_current_preset, _wetness, _initial_boot_frames_settled)
	_schedule_sky_radiance_refresh()
	if EventBus != null: EventBus.time_of_day_changed.emit(_current_hour_24)

func is_night_shadow_suppressed() -> bool: return _quality_aa.is_night_shadow_suppressed() if _quality_aa != null else false

func apply_shadow_quality(mode: String) -> void:
	_ensure_ready_nodes()
	var applied_sh: String = _quality_aa.set_shadow_quality(mode)
	_sync_night_shadow_suppression()
	_quality_aa.apply_shadow_hardware(_sun_light, applied_sh)

func get_shadow_quality() -> String: return _quality_aa.get_shadow_quality() if _quality_aa != null else "high"

func apply_graphics_quality(quality: String) -> void:
	_ensure_ready_nodes()
	var clean_q: String = _quality_aa.set_graphics_quality(quality)
	if _quality_aa.get_shadow_quality() != "off":
		_quality_aa.set_shadow_quality(_quality_aa.recommended_shadow_for_quality(clean_q))
	_sync_night_shadow_suppression()
	_apply_quality_hardware_settings(clean_q)
	_apply_lighting_for_current_hour(false, false)

func get_graphics_quality() -> String: return _quality_aa.get_graphics_quality() if _quality_aa != null else "medium"


func get_active_shadow_atlas_size() -> int: return _quality_aa.get_active_shadow_atlas_size() if _quality_aa != null else GameConstants.REV66_SHADOW_ATLAS_MOBILE_LOW_MED
func get_active_scaling_mode() -> int: return _quality_aa.get_active_scaling_mode() if _quality_aa != null else Viewport.SCALING_3D_MODE_BILINEAR

func is_wet_weather_active() -> bool: return _wetness > WET_ACTIVE_THRESHOLD


func request_reflection_probe_update(_focus_pos: Vector3, force: bool = false) -> void:
	if _quality_aa == null: return
	_quality_aa.sync_registered_probe_state(_current_preset, _wetness, _initial_boot_frames_settled)
	if force:
		_quality_aa.schedule_probe_rebake(1)
		_sync_process_state()

func compute_target_3d_scale(quality: String, _is_mobile: bool = true) -> float:
	_ensure_submodules()
	return _quality_aa.compute_target_3d_scale(quality, _is_mobile)

# ---------------------------------------------------------------------------
# Internal Delegation Helpers & EventBus Handlers
# ---------------------------------------------------------------------------
func _sync_process_state() -> void:
	var probe_pending: bool = _quality_aa != null and _quality_aa.has_pending_probe_rebake()
	set_process(_dynamic_cycle_enabled or _sky_refresh_pending or probe_pending or not _initial_boot_frames_settled)

func _schedule_sky_radiance_refresh() -> void:
	if _sky_presets == null or not _sky_presets.has_environment(): return
	# Pulse Sky PROCESS_MODE_REALTIME for 1 frame so sky IBL updates, then trigger a single
	# UPDATE_ONCE BusReflectionProbe rebake 1 settled frame later (SCEN-v0.2.23-P2-01 fix).
	_sky_presets.set_sky_realtime_refresh(true)
	_sky_refresh_pending = true
	if _quality_aa != null: _quality_aa.schedule_probe_rebake(1)
	set_process(true)


func _apply_quality_hardware_settings(quality: String) -> void:
	if _sun_light == null or _quality_aa == null:
		return
	var tier_int: int = _EnvQualityAAScript.quality_to_tier_int(quality)
	if tier_int != _last_global_tier:
		_last_global_tier = tier_int
		RenderingServer.global_shader_parameter_set(&"bsvn_graphics_tier", tier_int)
	_quality_aa.apply_quality_hardware_settings(
		_get_active_viewport(), _sun_light, quality, _current_preset, _wetness, _initial_boot_frames_settled
	)
	_sync_process_state()


func _sync_night_shadow_suppression() -> void:
	if _quality_aa == null:
		return
	var nf: float = _EnvSkyPresetsScript.compute_night_factor(_current_hour_24)
	if not is_equal_approx(nf, _last_global_nf):
		_last_global_nf = nf
		RenderingServer.global_shader_parameter_set(&"bsvn_night_factor", nf)
	_quality_aa.set_night_shadow_suppressed(nf >= GameConstants.NIGHT_SHADOW_OFF_THRESHOLD, _sun_light)


func _apply_lighting_for_current_hour(emit_time_signal: bool, force_sky_refresh: bool) -> void:
	_ensure_ready_nodes()
	var state: Dictionary = _sky_presets.evaluate_state_for_hour(_current_hour_24, _wetness)
	var next_sky_preset: int = posmod(int(state.get("sky_preset", GameConstants.TimePreset.DAY)), 3)
	var sky_preset_changed: bool = (next_sky_preset != _last_sky_preset)
	_current_preset = next_sky_preset; _last_sky_preset = next_sky_preset
	_last_applied_altitude_m = _player_altitude_m
	_sky_presets.set_highland_mist_factor(_EnvSkyPresetsScript.compute_highland_mist_factor(_player_altitude_m))
	_sky_presets.set_high_pass_factor(_EnvSkyPresetsScript.compute_high_pass_factor(_player_altitude_m))
	_sky_presets.apply_lighting_state(state, _sun_light, _wetness, _quality_aa.get_graphics_quality(), next_sky_preset)
	_sync_night_shadow_suppression()
	_quality_aa.sync_registered_probe_state(_current_preset, _wetness, _initial_boot_frames_settled)
	if force_sky_refresh or sky_preset_changed: _schedule_sky_radiance_refresh()
	if emit_time_signal and EventBus != null: EventBus.time_of_day_changed.emit(_current_hour_24)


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
		_apply_lighting_for_current_hour(false, true)


func _on_settings_changed() -> void:
	if ProfileState == null:
		return
	_ensure_submodules()
	var vp: Viewport = _get_active_viewport()
	var current_q: String = _quality_aa.get_graphics_quality()
	var target_q: String = _quality_aa.sanitize_quality(ProfileState.graphics_quality)
	var target_aa: String = _quality_aa.read_profile_aa_mode(target_q)
	var target_sh: String = _quality_aa.read_profile_shadow_quality(target_q)
	var target_dyn: bool = bool(ProfileState.dynamic_day_night_cycle)

	if target_dyn != _dynamic_cycle_enabled:
		set_dynamic_cycle_enabled(target_dyn)
	if target_aa != _quality_aa.get_anti_aliasing_mode():
		_quality_aa.set_anti_aliasing_mode(target_aa)
		if target_q == current_q:
			_quality_aa.apply_anti_aliasing_hardware(vp, target_aa)
	if target_q != current_q:
		_quality_aa.set_shadow_quality(target_sh)
		apply_graphics_quality(target_q)
		if _quality_aa.get_shadow_quality() != target_sh:
			apply_shadow_quality(target_sh)
	else:
		if target_sh != _quality_aa.get_shadow_quality():
			apply_shadow_quality(target_sh)
		_quality_aa.apply_resolution_scale_hardware(vp, target_q)
