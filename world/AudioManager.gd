class_name AudioManager
extends Node

# Heavy Sleeper Bus Multi-Layer Audio Manager (v0.1.0)
# Loads generated PCM WAVs safely, drives RPM/load diesel synthesis crossfade,
# mountain retarder whine, pneumatic air brakes, iconic VN air horn, doors,
# turn-signal relay tick, and low-air cockpit chime with zero leaks on exit.

const AUDIO_DIR: String = "res://assets/audio/"
const SFX_POOL_SIZE: int = 6
const TURN_TICK_INTERVAL_SEC: float = 0.42
const LOW_AIR_BEEP_INTERVAL_SEC: float = 1.25
const BUMP_COOLDOWN_SEC: float = 0.075

var _streams: Dictionary = {}
var _added_limiter: AudioEffectLimiter = null
var _is_headless_dummy: bool = false

var _idle_player: AudioStreamPlayer = null
var _load_player: AudioStreamPlayer = null
var _retarder_player: AudioStreamPlayer = null
var _horn_player: AudioStreamPlayer = null
var _sfx_pool: Array[AudioStreamPlayer] = []
var _sfx_pool_cursor: int = 0

# Live vehicle telemetry state (fed by EventBus)
var _speed_kmh: float = 0.0
var _rpm: float = 650.0
var _throttle: float = 0.0
var _retarder_level: int = 0
var _air_pressure_bar: float = GameConstants.AIR_PRESSURE_MAX_BAR
var _turn_dir: int = 0
var _hazard_on: bool = false
var _door_front_open: bool = false
var _door_mid_open: bool = false
var _horn_active: bool = false

# Smooth audio modulation state
var _smooth_rpm: float = 650.0
var _smooth_throttle: float = 0.0
var _retarder_gain: float = 0.0
var _horn_gain: float = 0.0
var _turn_timer: float = 0.0
var _turn_tick_phase: bool = false
var _low_air_timer: float = 0.0
var _bump_cooldown: float = 0.0
var _was_paused: bool = false


func _ready() -> void:
	# Keep manager active so SettingsModal volume sliders update AudioServer immediately,
	# while all child AudioStreamPlayers use PROCESS_MODE_PAUSABLE to freeze playback on pause.
	process_mode = Node.PROCESS_MODE_ALWAYS
	_is_headless_dummy = (AudioServer.get_driver_name() == "Dummy" and DisplayServer.get_name() == "headless")
	_configure_audio_bus()
	_load_all_streams()
	_create_players()
	_connect_signals()
	_apply_master_volume()
	_start_engine_loops()


func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_CLOSE_REQUEST:
		_stop_all_players()
		_remove_audio_bus_limiter()


func _exit_tree() -> void:
	_disconnect_signals()
	_stop_all_players()
	_streams.clear()
	_sfx_pool.clear()
	_idle_player = null
	_load_player = null
	_retarder_player = null
	_horn_player = null
	_remove_audio_bus_limiter()


func _configure_audio_bus() -> void:
	var master_idx: int = AudioServer.get_bus_index("Master")
	if master_idx < 0:
		return
	var has_limiter: bool = false
	var effect_count: int = AudioServer.get_bus_effect_count(master_idx)
	for i: int in range(effect_count):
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
	_streams["retarder_whine"] = _load_wav("retarder_whine.wav", true)
	_streams["air_horn_vn"] = _load_wav("air_horn_vn.wav", true)
	_streams["air_brake_hiss"] = _load_wav("air_brake_hiss.wav", false)
	_streams["parking_brake_pssh"] = _load_wav("parking_brake_pssh.wav", false)
	_streams["suspension_thump"] = _load_wav("suspension_thump.wav", false)
	_streams["door_pneumatic"] = _load_wav("door_pneumatic.wav", false)
	_streams["turn_tick"] = _load_wav("turn_tick.wav", false)
	_streams["low_air_beep"] = _load_wav("low_air_beep.wav", false)


func _load_wav(filename: String, enable_loop: bool) -> AudioStream:
	var path: String = AUDIO_DIR + filename
	if not ResourceLoader.exists(path):
		return null
	var res: Resource = ResourceLoader.load(path)
	if not (res is AudioStream):
		return null
	if enable_loop and res is AudioStreamWAV:
		var wav: AudioStreamWAV = (res as AudioStreamWAV).duplicate() as AudioStreamWAV
		wav.loop_mode = AudioStreamWAV.LOOP_FORWARD
		wav.loop_begin = 0
		var mix_rate: int = maxi(wav.mix_rate, 1)
		var sample_count: int = int(round(wav.get_length() * float(mix_rate)))
		if sample_count <= 0 and wav.data.size() > 0:
			sample_count = int(wav.data.size() / 2)
		wav.loop_end = maxi(sample_count, 1)
		return wav
	return res as AudioStream


func _create_players() -> void:
	_idle_player = _make_player("DieselIdlePlayer", _streams.get("diesel_idle", null) as AudioStream)
	_load_player = _make_player("DieselLoadPlayer", _streams.get("diesel_load", null) as AudioStream)
	_retarder_player = _make_player("RetarderWhinePlayer", _streams.get("retarder_whine", null) as AudioStream)
	_horn_player = _make_player("AirHornPlayer", _streams.get("air_horn_vn", null) as AudioStream)

	_sfx_pool.clear()
	for i: int in range(SFX_POOL_SIZE):
		var p: AudioStreamPlayer = _make_player("SfxPool_%d" % i, null)
		_sfx_pool.append(p)


func _make_player(node_name: String, stream: AudioStream) -> AudioStreamPlayer:
	var p: AudioStreamPlayer = AudioStreamPlayer.new()
	p.name = node_name
	p.bus = "Master"
	p.process_mode = Node.PROCESS_MODE_PAUSABLE
	p.stream = stream
	p.volume_db = -80.0
	add_child(p)
	return p


func _start_engine_loops() -> void:
	if _is_headless_dummy:
		return
	if _idle_player != null and _idle_player.stream != null:
		_idle_player.volume_db = linear_to_db(0.45)
		_idle_player.play()
	if _load_player != null and _load_player.stream != null:
		_load_player.volume_db = linear_to_db(0.05)
		_load_player.play()


func _stop_all_players() -> void:
	for p: AudioStreamPlayer in [_idle_player, _load_player, _retarder_player, _horn_player]:
		if p != null and is_instance_valid(p):
			p.stop()
			p.stream = null
	for p: AudioStreamPlayer in _sfx_pool:
		if p != null and is_instance_valid(p):
			p.stop()
			p.stream = null


func _set_all_players_paused(paused_state: bool) -> void:
	for p: AudioStreamPlayer in [_idle_player, _load_player, _retarder_player, _horn_player]:
		if p != null and is_instance_valid(p):
			p.stream_paused = paused_state
	for p: AudioStreamPlayer in _sfx_pool:
		if p != null and is_instance_valid(p):
			p.stream_paused = paused_state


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
	if EventBus.bus_horn_triggered.is_connected(_on_bus_horn_triggered):
		EventBus.bus_horn_triggered.disconnect(_on_bus_horn_triggered)
	if EventBus.bus_suspension_bump.is_connected(_on_bus_suspension_bump):
		EventBus.bus_suspension_bump.disconnect(_on_bus_suspension_bump)
	if EventBus.bus_air_brake_release.is_connected(_on_bus_air_brake_release):
		EventBus.bus_air_brake_release.disconnect(_on_bus_air_brake_release)
	if EventBus.settings_changed.is_connected(_on_settings_changed):
		EventBus.settings_changed.disconnect(_on_settings_changed)


func _apply_master_volume() -> void:
	var master_idx: int = AudioServer.get_bus_index("Master")
	if master_idx < 0:
		return
	var vol: float = clampf(ProfileState.master_volume, 0.0, 1.0) if ProfileState != null else 0.85
	if vol <= 0.001:
		AudioServer.set_bus_mute(master_idx, true)
	else:
		AudioServer.set_bus_mute(master_idx, false)
		AudioServer.set_bus_volume_db(master_idx, linear_to_db(vol))


func _process(delta: float) -> void:
	var paused_now: bool = get_tree().paused
	if paused_now != _was_paused:
		_was_paused = paused_now
		_set_all_players_paused(paused_now)
		if paused_now:
			_horn_active = false
	if paused_now:
		return

	var dt: float = clampf(delta, 0.0, 0.1)
	if _bump_cooldown > 0.0:
		_bump_cooldown = maxf(0.0, _bump_cooldown - dt)

	_update_engine_audio(dt)
	_update_retarder_audio(dt)
	_update_horn_audio(dt)
	_update_turn_relay_tick(dt)
	_update_low_air_chime(dt)


func _update_engine_audio(dt: float) -> void:
	var alpha: float = clampf(dt * 9.0, 0.0, 1.0)
	_smooth_rpm = lerpf(_smooth_rpm, clampf(_rpm, 580.0, 2500.0), alpha)
	_smooth_throttle = lerpf(_smooth_throttle, clampf(_throttle, 0.0, 1.0), alpha)

	var rpm_norm: float = clampf((_smooth_rpm - 620.0) / 1600.0, 0.0, 1.0)
	var load_mix: float = clampf(rpm_norm * 0.65 + _smooth_throttle * 0.55, 0.0, 1.0)

	if _idle_player != null and _idle_player.stream != null:
		if not _is_headless_dummy and not _idle_player.playing:
			_idle_player.play()
		_idle_player.pitch_scale = clampf(0.86 + rpm_norm * 0.72, 0.75, 1.85)
		var idle_gain: float = lerpf(0.54, 0.18, load_mix)
		_idle_player.volume_db = linear_to_db(maxf(idle_gain, 0.001))

	if _load_player != null and _load_player.stream != null:
		if not _is_headless_dummy and not _load_player.playing:
			_load_player.play()
		_load_player.pitch_scale = clampf(0.68 + rpm_norm * 0.80, 0.58, 1.90)
		var load_gain: float = lerpf(0.05, 0.62, load_mix)
		_load_player.volume_db = linear_to_db(maxf(load_gain, 0.001))


func _update_retarder_audio(dt: float) -> void:
	if _retarder_player == null or _retarder_player.stream == null:
		return
	var abs_speed: float = absf(_speed_kmh)
	var target_gain: float = 0.0
	var speed_factor: float = clampf((abs_speed - 8.0) / 72.0, 0.0, 1.0)
	var level_factor: float = clampf(float(_retarder_level) / float(GameConstants.RETARDER_MAX_LEVEL), 0.0, 1.0)
	if _retarder_level > 0 and abs_speed > 8.0:
		target_gain = (0.12 + 0.34 * level_factor) * (0.28 + 0.72 * speed_factor)

	_retarder_gain = lerpf(_retarder_gain, target_gain, clampf(dt * 8.0, 0.0, 1.0))
	if _retarder_gain > 0.008:
		if not _is_headless_dummy and not _retarder_player.playing:
			_retarder_player.play()
		_retarder_player.pitch_scale = clampf(0.76 + speed_factor * 0.66 + level_factor * 0.14, 0.65, 1.80)
		_retarder_player.volume_db = linear_to_db(_retarder_gain)
	elif _retarder_player.playing:
		_retarder_player.stop()


func _update_horn_audio(dt: float) -> void:
	if _horn_player == null or _horn_player.stream == null:
		return
	var target: float = 0.76 if _horn_active else 0.0
	var rate: float = 28.0 if _horn_active else 16.0
	_horn_gain = lerpf(_horn_gain, target, clampf(dt * rate, 0.0, 1.0))
	if _horn_gain > 0.01:
		if not _is_headless_dummy and not _horn_player.playing:
			_horn_player.pitch_scale = 1.0
			_horn_player.play()
		_horn_player.volume_db = linear_to_db(_horn_gain)
	elif _horn_player.playing:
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
	var stream: AudioStream = _streams.get(stream_key, null) as AudioStream
	if stream == null or _sfx_pool.is_empty():
		return

	var chosen: AudioStreamPlayer = null
	for p: AudioStreamPlayer in _sfx_pool:
		if not p.playing:
			chosen = p
			break
	if chosen == null:
		chosen = _sfx_pool[_sfx_pool_cursor % _sfx_pool.size()]
		_sfx_pool_cursor = (_sfx_pool_cursor + 1) % _sfx_pool.size()

	if chosen.playing:
		chosen.stop()
	chosen.stream = stream
	chosen.volume_db = volume_db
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
	if telemetry.has("rpm"):
		_rpm = float(telemetry["rpm"])
	if telemetry.has("throttle_input"):
		_throttle = clampf(float(telemetry["throttle_input"]), 0.0, 1.0)
	elif telemetry.has("throttle"):
		_throttle = clampf(float(telemetry["throttle"]), 0.0, 1.0)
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


func _on_bus_horn_triggered(_horn_id: String, active: bool) -> void:
	_horn_active = active


func _on_bus_suspension_bump(_wheel_index: int, impact_intensity: float) -> void:
	if _bump_cooldown > 0.0:
		return
	var intensity: float = clampf(impact_intensity, 0.12, 1.0)
	_bump_cooldown = BUMP_COOLDOWN_SEC
	var vol_db: float = linear_to_db(0.18 + 0.58 * intensity)
	var pitch: float = 0.88 + 0.24 * randf()
	_play_one_shot("suspension_thump", vol_db, pitch)


func _on_bus_air_brake_release(is_parking: bool, intensity: float) -> void:
	var k: float = clampf(intensity, 0.2, 1.0)
	if is_parking:
		_play_one_shot("parking_brake_pssh", linear_to_db(0.32 + 0.42 * k), 0.96 + 0.08 * randf())
	else:
		_play_one_shot("air_brake_hiss", linear_to_db(0.24 + 0.36 * k), 0.94 + 0.12 * randf())


func _on_settings_changed() -> void:
	_apply_master_volume()
