class_name AudioManager
extends Node

# Heavy Sleeper Coach Multi-Layer Synthesized Audio Manager (v0.1.16)
# - 9.5L I6 diesel RPM/load crossfade (620..2250 RPM)
# - Turbocharger boost spool whistle (turbo_bar 0.0..2.1 bar)
# - 3-level heavy-coach hydraulic/eddy-current retarder whine
# - Pneumatic service/parking air-brake hiss, front door, luggage bay latch & ECAS kneeling
# - Air-bellows suspension bump thump, turn relay tick, low-air dashboard buzzer
# - 3 Distinct Vietnamese Air Horn modes (horn_1 Standard 1.00, horn_2 High Melody 1.14/1.28/1.42, horn_3 Deep Dual 0.78)
# - Separate Master / Engine / SFX volume mix (strictly keeping 12/12 streams in _streams)
# - Strict BUG-V010-006 / BUG-V0112-WASAPI-LEAK teardown on Dummy, headless & live audio drivers

const AUDIO_DIR: String = "res://assets/audio/"
const ONE_SHOT_KEYS: Array[String] = [
	"air_brake_hiss",
	"parking_brake_pssh",
	"door_pneumatic",
	"luggage_latch",
	"suspension_thump",
	"low_air_beep",
	"turn_tick",
]
const ENGINE_ONE_SHOT_KEYS: Array[String] = [
	"air_brake_hiss",
	"parking_brake_pssh",
]
const HORN_1_PITCH: float = 1.00
const HORN_2_MELODY_PITCHES: Array[float] = [1.14, 1.28, 1.42, 1.28]
const HORN_2_STEP_SEC: float = 0.16
const HORN_3_PITCH: float = 0.78
const MIN_AUDIBLE_LIN: float = 0.001
const MUTED_DB: float = -80.0
const ENGINE_IDLE_RPM: float = 620.0
const ENGINE_MAX_RPM: float = 2250.0
const TURBO_MAX_BAR: float = 2.1
const TURN_TICK_INTERVAL_SEC: float = 0.42
const LOW_AIR_BEEP_INTERVAL_SEC: float = 1.25
const BUMP_COOLDOWN_SEC: float = 0.08
const LUGGAGE_COOLDOWN_SEC: float = 0.12

var _streams: Dictionary = {}
var _added_limiter: AudioEffectLimiter = null
var _is_headless_dummy: bool = false

var _idle_player: AudioStreamPlayer = null
var _load_player: AudioStreamPlayer = null
var _turbo_player: AudioStreamPlayer = null
var _retarder_player: AudioStreamPlayer = null
var _horn_player: AudioStreamPlayer = null
var _sfx_players: Dictionary = {}

# Live telemetry inputs (updated via EventBus)
var _speed_kmh: float = 0.0
var _rpm: float = ENGINE_IDLE_RPM
var _throttle: float = 0.0
var _turbo_bar: float = 0.0
var _has_explicit_turbo: bool = false
var _retarder_level: int = 0
var _air_pressure_bar: float = GameConstants.AIR_PRESSURE_MAX_BAR
var _turn_dir: int = 0
var _hazard_on: bool = false
var _door_front_open: bool = false
var _door_mid_open: bool = false
var _luggage_mode_id: String = "CLOSED"
var _luggage_states_sig: String = ""
var _luggage_initialized: bool = false
var _is_kneeling: bool = false
var _kneel_initialized: bool = false
var _horn_active: bool = false
var _active_horn_id: String = "horn_1"
var _horn_melody_timer: float = 0.0

# Separate Engine & SFX volume scales (Master applied on Master bus)
var _engine_volume: float = 0.85
var _sfx_volume: float = 0.85
var _last_idle_lin: float = 0.32
var _last_load_lin: float = 0.06
var _last_turbo_lin: float = 0.0
var _last_retarder_lin: float = 0.0
var _last_horn_lin: float = 0.0

# Smooth modulation state
var _smooth_rpm: float = ENGINE_IDLE_RPM
var _smooth_throttle: float = 0.0
var _smooth_turbo: float = 0.0
var _retarder_gain: float = 0.0
var _turbo_gain: float = 0.0
var _horn_gain: float = 0.0
var _turn_timer: float = 0.0
var _turn_tick_phase: bool = false
var _low_air_timer: float = 0.0
var _bump_cooldown: float = 0.0
var _luggage_cooldown: float = 0.0
var _was_paused: bool = false


func _ready() -> void:
	# Keep AudioManager active during Pause so SettingsModal volume changes apply immediately;
	# child AudioStreamPlayers use PROCESS_MODE_PAUSABLE so sound freezes cleanly when paused.
	process_mode = Node.PROCESS_MODE_ALWAYS
	_is_headless_dummy = (
		AudioServer.get_driver_name() == "Dummy"
		or DisplayServer.get_name() == "headless"
	)
	_configure_audio_bus()
	_load_all_streams()
	_create_players()
	_connect_signals()
	_sync_default_horn_from_profile()
	_apply_volume_mix()
	_start_engine_loops()


func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_CLOSE_REQUEST:
		_stop_all_players(true)
		_remove_audio_bus_limiter()


func _exit_tree() -> void:
	_disconnect_signals()
	_stop_all_players(true)
	_streams.clear()
	_sfx_players.clear()
	_idle_player = null
	_load_player = null
	_turbo_player = null
	_retarder_player = null
	_horn_player = null
	_remove_audio_bus_limiter()


func get_loaded_stream_count() -> int:
	var n: int = 0
	for k: Variant in _streams.keys():
		if _streams[k] != null:
			n += 1
	return n


func get_engine_volume() -> float:
	return _engine_volume


func get_sfx_volume() -> float:
	return _sfx_volume


func get_active_horn_id() -> String:
	return _active_horn_id


func _configure_audio_bus() -> void:
	var master_idx: int = AudioServer.get_bus_index("Master")
	if master_idx < 0:
		return
	var has_limiter: bool = false
	for i: int in range(AudioServer.get_bus_effect_count(master_idx)):
		if AudioServer.get_bus_effect(master_idx, i) is AudioEffectLimiter:
			has_limiter = true
			break
	if not has_limiter:
		var limiter: AudioEffectLimiter = AudioEffectLimiter.new()
		limiter.ceiling_db = -1.0
		limiter.threshold_db = -3.0
		AudioServer.add_bus_effect(master_idx, limiter)
		_added_limiter = limiter


func _remove_audio_bus_limiter() -> void:
	if _added_limiter == null:
		return
	var master_idx: int = AudioServer.get_bus_index("Master")
	if master_idx >= 0:
		for i: int in range(AudioServer.get_bus_effect_count(master_idx) - 1, -1, -1):
			if AudioServer.get_bus_effect(master_idx, i) == _added_limiter:
				AudioServer.remove_bus_effect(master_idx, i)
	_added_limiter = null


func _load_all_streams() -> void:
	_streams["diesel_idle"] = _load_wav("diesel_idle.wav", true)
	_streams["diesel_load"] = _load_wav("diesel_load.wav", true)
	_streams["turbo_whistle"] = _load_wav("turbo_whistle.wav", true)
	_streams["retarder_whine"] = _load_wav("retarder_whine.wav", true)
	_streams["air_horn_vn"] = _load_wav("air_horn_vn.wav", true)
	_streams["air_brake_hiss"] = _load_wav("air_brake_hiss.wav", false)
	_streams["parking_brake_pssh"] = _load_wav("parking_brake_pssh.wav", false)
	_streams["door_pneumatic"] = _load_wav("door_pneumatic.wav", false)
	_streams["luggage_latch"] = _load_wav("luggage_latch.wav", false)
	_streams["suspension_thump"] = _load_wav("suspension_thump.wav", false)
	_streams["low_air_beep"] = _load_wav("low_air_beep.wav", false)
	_streams["turn_tick"] = _load_wav("turn_tick.wav", false)


func _load_wav(filename: String, enable_loop: bool) -> AudioStream:
	var path: String = AUDIO_DIR + filename
	var loaded_stream: AudioStream = null
	if ResourceLoader.exists(path):
		var res: Resource = ResourceLoader.load(path)
		if res is AudioStream:
			loaded_stream = res as AudioStream
	elif FileAccess.file_exists(path):
		# Pre-import dev fallback (Godot 4.4+ AudioStreamWAV.load_from_file)
		var wav_raw: AudioStreamWAV = AudioStreamWAV.load_from_file(path)
		if wav_raw != null:
			loaded_stream = wav_raw
	if loaded_stream == null:
		return null
	if enable_loop and loaded_stream is AudioStreamWAV:
		var wav: AudioStreamWAV = (loaded_stream as AudioStreamWAV).duplicate() as AudioStreamWAV
		wav.loop_mode = AudioStreamWAV.LOOP_FORWARD
		wav.loop_begin = 0
		var mix_rate: int = maxi(wav.mix_rate, 1)
		var sample_count: int = int(round(wav.get_length() * float(mix_rate)))
		if sample_count <= 0 and wav.data.size() > 0:
			sample_count = int(wav.data.size() / 2)
		wav.loop_end = maxi(sample_count, 1)
		return wav
	return loaded_stream


func _make_player(node_name: String, stream_key: String = "") -> AudioStreamPlayer:
	var p: AudioStreamPlayer = AudioStreamPlayer.new()
	p.name = node_name
	p.bus = "Master"
	p.process_mode = Node.PROCESS_MODE_PAUSABLE
	if not stream_key.is_empty():
		var st: AudioStream = _streams.get(stream_key, null) as AudioStream
		if st != null:
			p.stream = st
	add_child(p)
	return p


func _create_players() -> void:
	_idle_player = _make_player("DieselIdlePlayer", "diesel_idle")
	_load_player = _make_player("DieselLoadPlayer", "diesel_load")
	_turbo_player = _make_player("TurboWhistlePlayer", "turbo_whistle")
	_retarder_player = _make_player("RetarderWhinePlayer", "retarder_whine")
	_horn_player = _make_player("AirHornPlayer", "air_horn_vn")

	# Dedicated fixed one-shot AudioStreamPlayers bound ONCE (never swap .stream at runtime)
	_sfx_players.clear()
	for key: String in ONE_SHOT_KEYS:
		_sfx_players[key] = _make_player("Sfx_" + key, key)


func _start_engine_loops() -> void:
	if _is_headless_dummy:
		return
	if _idle_player != null and _idle_player.stream != null:
		_last_idle_lin = db_to_linear(-10.0)
		_idle_player.volume_db = _scaled_lin_to_db(_last_idle_lin, _engine_volume)
		_idle_player.pitch_scale = 1.0
		_idle_player.play()
	if _load_player != null and _load_player.stream != null:
		_last_load_lin = db_to_linear(-36.0)
		_load_player.volume_db = _scaled_lin_to_db(_last_load_lin, _engine_volume)
		_load_player.pitch_scale = 0.62
		_load_player.play()


func _stop_player_safe(p: AudioStreamPlayer, clear_stream: bool) -> void:
	if p == null or not is_instance_valid(p):
		return
	p.stream_paused = false
	# Always call stop() unconditionally so Godot 4.7.2 drains internal stream_playbacks cleanly
	p.stop()
	if clear_stream:
		p.stream = null


func _stop_all_players(clear_streams: bool = false) -> void:
	_stop_player_safe(_idle_player, clear_streams)
	_stop_player_safe(_load_player, clear_streams)
	_stop_player_safe(_turbo_player, clear_streams)
	_stop_player_safe(_retarder_player, clear_streams)
	_stop_player_safe(_horn_player, clear_streams)
	for key: Variant in _sfx_players.keys():
		var p: AudioStreamPlayer = _sfx_players[key] as AudioStreamPlayer
		_stop_player_safe(p, clear_streams)


func _connect_signals() -> void:
	if EventBus == null:
		return
	if not EventBus.bus_speed_changed.is_connected(_on_bus_speed_changed):
		EventBus.bus_speed_changed.connect(_on_bus_speed_changed)
	if not EventBus.bus_drivetrain_changed.is_connected(_on_bus_drivetrain_changed):
		EventBus.bus_drivetrain_changed.connect(_on_bus_drivetrain_changed)
	if not EventBus.bus_telemetry_updated.is_connected(_on_bus_telemetry_updated):
		EventBus.bus_telemetry_updated.connect(_on_bus_telemetry_updated)
	if not EventBus.bus_lights_changed.is_connected(_on_bus_lights_changed):
		EventBus.bus_lights_changed.connect(_on_bus_lights_changed)
	if not EventBus.bus_doors_state_changed.is_connected(_on_bus_doors_state_changed):
		EventBus.bus_doors_state_changed.connect(_on_bus_doors_state_changed)
	if not EventBus.bus_luggage_doors_changed.is_connected(_on_bus_luggage_doors_changed):
		EventBus.bus_luggage_doors_changed.connect(_on_bus_luggage_doors_changed)
	if not EventBus.bus_kneeling_changed.is_connected(_on_bus_kneeling_changed):
		EventBus.bus_kneeling_changed.connect(_on_bus_kneeling_changed)
	if not EventBus.bus_horn_triggered.is_connected(_on_bus_horn_triggered):
		EventBus.bus_horn_triggered.connect(_on_bus_horn_triggered)
	if not EventBus.bus_suspension_bump.is_connected(_on_bus_suspension_bump):
		EventBus.bus_suspension_bump.connect(_on_bus_suspension_bump)
	if not EventBus.bus_air_brake_release.is_connected(_on_bus_air_brake_release):
		EventBus.bus_air_brake_release.connect(_on_bus_air_brake_release)
	if not EventBus.settings_changed.is_connected(_on_settings_changed):
		EventBus.settings_changed.connect(_on_settings_changed)


func _disconnect_signals() -> void:
	if EventBus == null:
		return
	if EventBus.bus_speed_changed.is_connected(_on_bus_speed_changed):
		EventBus.bus_speed_changed.disconnect(_on_bus_speed_changed)
	if EventBus.bus_drivetrain_changed.is_connected(_on_bus_drivetrain_changed):
		EventBus.bus_drivetrain_changed.disconnect(_on_bus_drivetrain_changed)
	if EventBus.bus_telemetry_updated.is_connected(_on_bus_telemetry_updated):
		EventBus.bus_telemetry_updated.disconnect(_on_bus_telemetry_updated)
	if EventBus.bus_lights_changed.is_connected(_on_bus_lights_changed):
		EventBus.bus_lights_changed.disconnect(_on_bus_lights_changed)
	if EventBus.bus_doors_state_changed.is_connected(_on_bus_doors_state_changed):
		EventBus.bus_doors_state_changed.disconnect(_on_bus_doors_state_changed)
	if EventBus.bus_luggage_doors_changed.is_connected(_on_bus_luggage_doors_changed):
		EventBus.bus_luggage_doors_changed.disconnect(_on_bus_luggage_doors_changed)
	if EventBus.bus_kneeling_changed.is_connected(_on_bus_kneeling_changed):
		EventBus.bus_kneeling_changed.disconnect(_on_bus_kneeling_changed)
	if EventBus.bus_horn_triggered.is_connected(_on_bus_horn_triggered):
		EventBus.bus_horn_triggered.disconnect(_on_bus_horn_triggered)
	if EventBus.bus_suspension_bump.is_connected(_on_bus_suspension_bump):
		EventBus.bus_suspension_bump.disconnect(_on_bus_suspension_bump)
	if EventBus.bus_air_brake_release.is_connected(_on_bus_air_brake_release):
		EventBus.bus_air_brake_release.disconnect(_on_bus_air_brake_release)
	if EventBus.settings_changed.is_connected(_on_settings_changed):
		EventBus.settings_changed.disconnect(_on_settings_changed)


func _sync_default_horn_from_profile() -> void:
	if ProfileState == null:
		_active_horn_id = "horn_1"
		return
	match clampi(int(ProfileState.selected_horn_idx), 0, 2):
		1:
			_active_horn_id = "horn_2"
		2:
			_active_horn_id = "horn_3"
		_:
			_active_horn_id = "horn_1"


func _normalize_horn_id(raw_id: String) -> String:
	var clean: String = raw_id.strip_edges().to_lower()
	if clean.is_empty():
		if ProfileState != null:
			match clampi(int(ProfileState.selected_horn_idx), 0, 2):
				1:
					return "horn_2"
				2:
					return "horn_3"
		return "horn_1"
	match clean:
		"horn_2", "2", "melody", "high_melody", "vn_melody":
			return "horn_2"
		"horn_3", "3", "deep", "deep_dual", "vn_deep":
			return "horn_3"
		"horn_1", "1", "vn_3tone", "standard":
			return "horn_1"
		_:
			return "horn_1"


func _compute_horn_pitch() -> float:
	match _active_horn_id:
		"horn_2":
			var step_idx: int = int(floor(_horn_melody_timer / HORN_2_STEP_SEC)) % HORN_2_MELODY_PITCHES.size()
			return HORN_2_MELODY_PITCHES[step_idx]
		"horn_3":
			return HORN_3_PITCH
		_:
			return HORN_1_PITCH


func _scaled_lin_to_db(base_lin: float, mix_scale: float) -> float:
	var eff: float = base_lin * clampf(mix_scale, 0.0, 1.0)
	if eff <= MIN_AUDIBLE_LIN:
		return MUTED_DB
	return linear_to_db(eff)


func _apply_master_volume() -> void:
	var master_idx: int = AudioServer.get_bus_index("Master")
	if master_idx < 0:
		return
	var vol: float = clampf(ProfileState.master_volume if ProfileState != null else 0.85, 0.0, 1.0)
	AudioServer.set_bus_mute(master_idx, vol <= 0.001)
	if vol > 0.001:
		AudioServer.set_bus_volume_db(master_idx, linear_to_db(vol))


func _apply_volume_mix() -> void:
	_apply_master_volume()
	if ProfileState != null:
		_engine_volume = clampf(float(ProfileState.engine_volume), 0.0, 1.0)
		_sfx_volume = clampf(float(ProfileState.sfx_volume), 0.0, 1.0)
	else:
		_engine_volume = 0.85
		_sfx_volume = 0.85

	if _idle_player != null and is_instance_valid(_idle_player):
		_idle_player.volume_db = _scaled_lin_to_db(_last_idle_lin, _engine_volume)
	if _load_player != null and is_instance_valid(_load_player):
		_load_player.volume_db = _scaled_lin_to_db(_last_load_lin, _engine_volume)
	if _turbo_player != null and is_instance_valid(_turbo_player):
		_turbo_player.volume_db = _scaled_lin_to_db(_last_turbo_lin, _engine_volume)
	if _retarder_player != null and is_instance_valid(_retarder_player):
		_retarder_player.volume_db = _scaled_lin_to_db(_last_retarder_lin, _engine_volume)
	if _horn_player != null and is_instance_valid(_horn_player):
		_horn_player.volume_db = _scaled_lin_to_db(_last_horn_lin, _sfx_volume)


func _process(delta: float) -> void:
	var paused_now: bool = get_tree().paused
	if paused_now != _was_paused:
		_was_paused = paused_now
		if paused_now:
			_horn_active = false
			_horn_gain = 0.0
			_last_horn_lin = 0.0
			_horn_melody_timer = 0.0
			_stop_player_safe(_horn_player, false)
	if paused_now:
		return

	var dt: float = clampf(delta, 0.0, 0.1)
	if _bump_cooldown > 0.0:
		_bump_cooldown = maxf(0.0, _bump_cooldown - dt)
	if _luggage_cooldown > 0.0:
		_luggage_cooldown = maxf(0.0, _luggage_cooldown - dt)

	_update_engine_audio(dt)
	_update_turbo_audio(dt)
	_update_retarder_audio(dt)
	_update_horn_audio(dt)
	_update_turn_relay_tick(dt)
	_update_low_air_chime(dt)


func _update_engine_audio(dt: float) -> void:
	var rpm_clamped: float = clampf(_rpm, ENGINE_IDLE_RPM * 0.85, ENGINE_MAX_RPM * 1.08)
	_smooth_rpm = lerpf(_smooth_rpm, rpm_clamped, clampf(dt * 9.5, 0.0, 1.0))
	_smooth_throttle = lerpf(_smooth_throttle, _throttle, clampf(dt * 7.5, 0.0, 1.0))

	var rpm_norm: float = clampf(
		(_smooth_rpm - ENGINE_IDLE_RPM) / (ENGINE_MAX_RPM - ENGINE_IDLE_RPM),
		0.0,
		1.0
	)
	var load_blend: float = clampf(rpm_norm * 0.64 + _smooth_throttle * 0.56, 0.0, 1.0)

	if _idle_player != null and _idle_player.stream != null:
		if not _is_headless_dummy and not _idle_player.playing:
			_idle_player.play()
		var idle_pitch: float = clampf(_smooth_rpm / ENGINE_IDLE_RPM, 0.78, 2.25)
		var idle_lin: float = clampf(0.42 * (1.0 - load_blend * 0.62) + 0.06, 0.04, 0.55)
		_last_idle_lin = idle_lin
		_idle_player.pitch_scale = lerpf(0.85, 1.85, clampf((idle_pitch - 0.85) / 1.4, 0.0, 1.0))
		_idle_player.volume_db = _scaled_lin_to_db(idle_lin, _engine_volume)

	if _load_player != null and _load_player.stream != null:
		if not _is_headless_dummy and not _load_player.playing:
			_load_player.play()
		var load_pitch: float = clampf(0.56 + rpm_norm * 1.06 + _smooth_throttle * 0.08, 0.52, 1.85)
		var load_lin: float = clampf(0.06 + load_blend * 0.52, 0.02, 0.64)
		_last_load_lin = load_lin
		_load_player.pitch_scale = load_pitch
		_load_player.volume_db = _scaled_lin_to_db(load_lin, _engine_volume)


func _update_turbo_audio(dt: float) -> void:
	if _turbo_player == null or _turbo_player.stream == null:
		return
	var rpm_norm: float = clampf(
		(_smooth_rpm - ENGINE_IDLE_RPM) / (ENGINE_MAX_RPM - ENGINE_IDLE_RPM),
		0.0,
		1.0
	)
	var target_bar: float = _turbo_bar if _has_explicit_turbo else (rpm_norm * _smooth_throttle * TURBO_MAX_BAR)
	_smooth_turbo = lerpf(_smooth_turbo, clampf(target_bar, 0.0, TURBO_MAX_BAR), clampf(dt * 6.5, 0.0, 1.0))
	var boost_norm: float = clampf((_smooth_turbo - 0.18) / (TURBO_MAX_BAR - 0.18), 0.0, 1.0)
	var target_gain: float = boost_norm * 0.24
	_turbo_gain = lerpf(_turbo_gain, target_gain, clampf(dt * 7.0, 0.0, 1.0))
	_last_turbo_lin = _turbo_gain

	var eff_turbo: float = _turbo_gain * _engine_volume
	if eff_turbo > 0.008:
		if not _is_headless_dummy and not _turbo_player.playing:
			_turbo_player.play()
		_turbo_player.pitch_scale = clampf(0.76 + boost_norm * 0.68, 0.72, 1.55)
		_turbo_player.volume_db = linear_to_db(eff_turbo)
	else:
		_turbo_player.volume_db = MUTED_DB
		if _turbo_player.playing:
			_turbo_player.stop()


func _update_retarder_audio(dt: float) -> void:
	if _retarder_player == null or _retarder_player.stream == null:
		return
	var abs_speed: float = absf(_speed_kmh)
	var active: bool = (_retarder_level > 0 and abs_speed > 4.0)
	var level_factor: float = float(_retarder_level) / float(GameConstants.RETARDER_MAX_LEVEL)
	var speed_factor: float = clampf(abs_speed / 85.0, 0.0, 1.0)
	var target_gain: float = (0.12 + 0.34 * level_factor) * (0.25 + 0.75 * speed_factor) if active else 0.0
	_retarder_gain = lerpf(_retarder_gain, target_gain, clampf(dt * 8.0, 0.0, 1.0))
	_last_retarder_lin = _retarder_gain

	var eff_retarder: float = _retarder_gain * _engine_volume
	if eff_retarder > 0.008:
		if not _is_headless_dummy and not _retarder_player.playing:
			_retarder_player.play()
		_retarder_player.pitch_scale = clampf(0.76 + speed_factor * 0.66 + level_factor * 0.14, 0.65, 1.80)
		_retarder_player.volume_db = linear_to_db(eff_retarder)
	else:
		_retarder_player.volume_db = MUTED_DB
		if _retarder_player.playing:
			_retarder_player.stop()


func _update_horn_audio(dt: float) -> void:
	if _horn_player == null or _horn_player.stream == null:
		return
	var target: float = 0.76 if _horn_active else 0.0
	var rate: float = 28.0 if _horn_active else 16.0
	_horn_gain = lerpf(_horn_gain, target, clampf(dt * rate, 0.0, 1.0))
	_last_horn_lin = _horn_gain

	if _horn_active or _horn_gain > 0.01:
		if _active_horn_id == "horn_2":
			_horn_melody_timer += dt
		else:
			_horn_melody_timer = 0.0
		var horn_pitch: float = _compute_horn_pitch()
		_horn_player.pitch_scale = horn_pitch

		var eff_horn: float = _horn_gain * _sfx_volume
		if eff_horn > 0.01:
			if not _is_headless_dummy and not _horn_player.playing:
				_horn_player.play()
			_horn_player.volume_db = linear_to_db(eff_horn)
		else:
			_horn_player.volume_db = MUTED_DB
			if _horn_player.playing:
				_horn_player.stop()
	else:
		_horn_melody_timer = 0.0
		_horn_player.volume_db = MUTED_DB
		if _horn_player.playing:
			_horn_player.stop()


func _update_turn_relay_tick(dt: float) -> void:
	if _turn_dir == 0 and not _hazard_on:
		_turn_timer = 0.0
		_turn_tick_phase = false
		return
	_turn_timer -= dt
	if _turn_timer <= 0.0:
		_turn_timer = TURN_TICK_INTERVAL_SEC
		_turn_tick_phase = not _turn_tick_phase
		var pitch: float = 1.04 if _turn_tick_phase else 0.90
		_play_one_shot("turn_tick", -11.0, pitch)


func _update_low_air_chime(dt: float) -> void:
	if _air_pressure_bar >= GameConstants.AIR_PRESSURE_LOW_BAR:
		_low_air_timer = 0.0
		return
	_low_air_timer -= dt
	if _low_air_timer <= 0.0:
		_low_air_timer = LOW_AIR_BEEP_INTERVAL_SEC
		_play_one_shot("low_air_beep", -9.0, 1.0)


func _play_one_shot(stream_key: String, volume_db: float, pitch_scale: float = 1.0) -> void:
	if get_tree().paused or _is_headless_dummy:
		return
	var mix_scale: float = _engine_volume if ENGINE_ONE_SHOT_KEYS.has(stream_key) else _sfx_volume
	if mix_scale <= MIN_AUDIBLE_LIN:
		return
	var chosen: AudioStreamPlayer = _sfx_players.get(stream_key, null) as AudioStreamPlayer
	if chosen == null or not is_instance_valid(chosen) or chosen.stream == null:
		return
	# Unconditional stop() prevents Godot 4.7.2 WASAPI stream_playbacks ObjectDB accumulation
	chosen.stop()
	chosen.volume_db = volume_db + linear_to_db(mix_scale)
	chosen.pitch_scale = clampf(pitch_scale, 0.5, 2.0)
	chosen.play()


func _on_bus_speed_changed(speed_kmh: float, rpm: float, _gear_label: String) -> void:
	_speed_kmh = speed_kmh
	_rpm = rpm


func _on_bus_drivetrain_changed(
	_gearbox_mode: int,
	_auto_gear: int,
	_current_gear: int,
	retarder_level: int,
	_parking_brake: bool,
	air_pressure_bar: float
) -> void:
	_retarder_level = clampi(retarder_level, 0, GameConstants.RETARDER_MAX_LEVEL)
	_air_pressure_bar = clampf(air_pressure_bar, 0.0, GameConstants.AIR_PRESSURE_MAX_BAR)


func _on_bus_telemetry_updated(telemetry: Dictionary) -> void:
	if telemetry.has("speed_kmh"):
		_speed_kmh = float(telemetry["speed_kmh"])
	if telemetry.has("engine_rpm"):
		_rpm = float(telemetry["engine_rpm"])
	elif telemetry.has("rpm"):
		_rpm = float(telemetry["rpm"])
	if telemetry.has("throttle_input"):
		_throttle = clampf(float(telemetry["throttle_input"]), 0.0, 1.0)
	elif telemetry.has("throttle"):
		_throttle = clampf(float(telemetry["throttle"]), 0.0, 1.0)
	if telemetry.has("turbo_bar"):
		_turbo_bar = clampf(float(telemetry["turbo_bar"]), 0.0, TURBO_MAX_BAR)
		_has_explicit_turbo = true
	elif telemetry.has("turbo_boost_bar"):
		_turbo_bar = clampf(float(telemetry["turbo_boost_bar"]), 0.0, TURBO_MAX_BAR)
		_has_explicit_turbo = true
	elif telemetry.has("boost_bar"):
		_turbo_bar = clampf(float(telemetry["boost_bar"]), 0.0, TURBO_MAX_BAR)
		_has_explicit_turbo = true
	if telemetry.has("retarder_level"):
		_retarder_level = clampi(int(telemetry["retarder_level"]), 0, GameConstants.RETARDER_MAX_LEVEL)
	if telemetry.has("air_pressure_bar"):
		_air_pressure_bar = clampf(float(telemetry["air_pressure_bar"]), 0.0, GameConstants.AIR_PRESSURE_MAX_BAR)
	elif telemetry.has("air_bar"):
		_air_pressure_bar = clampf(float(telemetry["air_bar"]), 0.0, GameConstants.AIR_PRESSURE_MAX_BAR)


func _on_bus_lights_changed(_headlights_on: bool, _high_beam_on: bool, turn_dir: int, hazard_on: bool) -> void:
	var was_blinking: bool = (_turn_dir != 0 or _hazard_on)
	_turn_dir = turn_dir
	_hazard_on = hazard_on
	var is_blinking: bool = (_turn_dir != 0 or _hazard_on)
	if is_blinking and not was_blinking:
		_turn_timer = 0.0


func _on_bus_doors_state_changed(front_open: bool, mid_open: bool) -> void:
	if front_open != _door_front_open or mid_open != _door_mid_open:
		_door_front_open = front_open
		_door_mid_open = mid_open
		_play_one_shot("door_pneumatic", -6.5, 1.0)


func _on_bus_luggage_doors_changed(mode_id: String, door_states: Array) -> void:
	var sig: String = mode_id + ":" + str(door_states)
	if not _luggage_initialized:
		_luggage_initialized = true
		_luggage_mode_id = mode_id
		_luggage_states_sig = sig
		return
	if sig != _luggage_states_sig and _luggage_cooldown <= 0.0:
		_luggage_mode_id = mode_id
		_luggage_states_sig = sig
		_luggage_cooldown = LUGGAGE_COOLDOWN_SEC
		_play_one_shot("luggage_latch", -6.5, 0.96 + 0.08 * randf())


func _on_bus_kneeling_changed(is_kneeling: bool, _kneel_offset_m: float) -> void:
	if not _kneel_initialized:
		_kneel_initialized = true
		_is_kneeling = is_kneeling
		return
	if is_kneeling != _is_kneeling:
		_is_kneeling = is_kneeling
		# ECAS air-bellows venting/inflating pneumatic sound
		var pitch: float = 0.78 if is_kneeling else 0.90
		_play_one_shot("door_pneumatic", -8.0, pitch)


func _on_bus_horn_triggered(horn_id: String, active: bool) -> void:
	var raw: String = horn_id.strip_edges()
	var norm_id: String = _normalize_horn_id(raw)
	if active:
		if (not _horn_active) or (norm_id != _active_horn_id):
			_horn_melody_timer = 0.0
		_active_horn_id = norm_id
		_horn_active = true
		if _horn_player != null and is_instance_valid(_horn_player):
			_horn_player.pitch_scale = _compute_horn_pitch()
	else:
		if raw.is_empty() or norm_id == _active_horn_id:
			_horn_active = false


func _on_bus_suspension_bump(_wheel_index: int, impact_intensity: float) -> void:
	if _bump_cooldown > 0.0:
		return
	var intensity: float = clampf(impact_intensity, 0.12, 1.0)
	_bump_cooldown = BUMP_COOLDOWN_SEC
	var vol_db: float = linear_to_db(0.18 + 0.56 * intensity)
	var pitch: float = 0.88 + 0.24 * randf()
	_play_one_shot("suspension_thump", vol_db, pitch)


func _on_bus_air_brake_release(is_parking: bool, intensity: float) -> void:
	var k: float = clampf(intensity, 0.2, 1.0)
	if is_parking:
		_play_one_shot("parking_brake_pssh", linear_to_db(0.32 + 0.42 * k), 0.96 + 0.08 * randf())
	else:
		_play_one_shot("air_brake_hiss", linear_to_db(0.24 + 0.36 * k), 0.94 + 0.12 * randf())


func _on_settings_changed() -> void:
	_apply_volume_mix()
	if not _horn_active:
		_sync_default_horn_from_profile()
