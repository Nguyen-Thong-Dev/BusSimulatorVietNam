class_name AudioManager
extends Node

# Heavy Sleeper Coach Multi-Layer Synthesized Audio Manager Thin Facade (v0.1.21)
# Delegates 5 cold-start diesel/turbo/retarder/starter players to world/audio/AudioEngineLayer.gd
# and 9 horn/pneumatic/collision SFX players to world/audio/AudioSfxLayer.gd.
# Keeps all 14 streams bound ONCE with zero .stream hot-swaps (BUG-V0112-WASAPI-LEAK),
# Master bus AudioEffectLimiter, PROCESS_MODE_ALWAYS manager / PROCESS_MODE_PAUSABLE children,
# headless Dummy safety, and clean teardown on _exit_tree() / NOTIFICATION_WM_CLOSE_REQUEST.

const _AudioEngineLayerScript := preload("res://world/audio/AudioEngineLayer.gd")
const _AudioSfxLayerScript := preload("res://world/audio/AudioSfxLayer.gd")

const AUDIO_DIR: String = "res://assets/audio/"
const STREAM_SPECS: Array[Array] = [
	["diesel_idle", "diesel_idle.wav", true],
	["diesel_load", "diesel_load.wav", true],
	["turbo_whistle", "turbo_whistle.wav", true],
	["retarder_whine", "retarder_whine.wav", true],
	["engine_starter", "engine_starter.wav", false],
	["air_horn_vn", "air_horn_vn.wav", true],
	["air_brake_hiss", "air_brake_hiss.wav", false],
	["parking_brake_pssh", "parking_brake_pssh.wav", false],
	["door_pneumatic", "door_pneumatic.wav", false],
	["luggage_latch", "luggage_latch.wav", false],
	["suspension_thump", "suspension_thump.wav", false],
	["low_air_beep", "low_air_beep.wav", false],
	["turn_tick", "turn_tick.wav", false],
	["collision_impact", "collision_impact.wav", false],
]

var _streams: Dictionary = {}
var _added_limiter: AudioEffectLimiter = null
var _is_headless_dummy: bool = false

var _engine_layer: _AudioEngineLayerScript = null
var _sfx_layer: _AudioSfxLayerScript = null
# Compatibility mirror for audit tests inspecting _horn_player directly (cleared in _exit_tree)
var _horn_player: AudioStreamPlayer = null

var _engine_volume: float = 0.85
var _sfx_volume: float = 0.85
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

	_engine_layer = _AudioEngineLayerScript.new()
	_engine_layer.setup(self, _streams, _is_headless_dummy)

	_sfx_layer = _AudioSfxLayerScript.new()
	_sfx_layer.setup(self, _streams, _is_headless_dummy)
	_horn_player = _sfx_layer.get_horn_player()

	_connect_signals()
	_sfx_layer.sync_default_horn_from_profile()
	_apply_volume_mix()


func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_CLOSE_REQUEST:
		_stop_all_layers(true)
		_remove_audio_bus_limiter()


func _exit_tree() -> void:
	_disconnect_signals()
	if _engine_layer != null:
		_engine_layer.cleanup()
		_engine_layer = null
	if _sfx_layer != null:
		_sfx_layer.cleanup()
		_sfx_layer = null
	_horn_player = null
	_streams.clear()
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
	if _sfx_layer != null:
		return _sfx_layer.get_active_horn_id()
	return "horn_1"


func get_engine_state() -> int:
	if _engine_layer != null:
		return _engine_layer.get_engine_state()
	return GameConstants.EngineState.OFF


func get_engine_layer() -> _AudioEngineLayerScript:
	return _engine_layer


func get_sfx_layer() -> _AudioSfxLayerScript:
	return _sfx_layer


func _is_paused() -> bool:
	return is_inside_tree() and get_tree() != null and get_tree().paused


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
	_streams.clear()
	for spec: Array in STREAM_SPECS:
		var key: String = str(spec[0])
		var filename: String = str(spec[1])
		var enable_loop: bool = bool(spec[2])
		_streams[key] = _load_wav(filename, enable_loop)


func _load_wav(filename: String, enable_loop: bool) -> AudioStream:
	var path: String = AUDIO_DIR + filename
	var loaded_stream: AudioStream = null
	if ResourceLoader.exists(path):
		var res: Resource = ResourceLoader.load(path)
		if res is AudioStream:
			loaded_stream = res as AudioStream
	if loaded_stream == null and FileAccess.file_exists(path):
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


func _stop_all_layers(clear_streams: bool = false) -> void:
	if _engine_layer != null:
		_engine_layer.stop_all(clear_streams)
	if _sfx_layer != null:
		_sfx_layer.stop_all(clear_streams)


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
	if _engine_layer != null:
		_engine_layer.apply_volume_mix(_engine_volume)
	if _sfx_layer != null:
		_sfx_layer.apply_volume_mix(_engine_volume, _sfx_volume)


func _process(delta: float) -> void:
	var paused_now: bool = _is_paused()
	if paused_now != _was_paused:
		_was_paused = paused_now
		if _engine_layer != null:
			_engine_layer.on_pause_changed(paused_now)
		if _sfx_layer != null:
			_sfx_layer.on_pause_changed(paused_now)
	if paused_now:
		return

	var dt: float = clampf(delta, 0.0, 0.1)
	if _engine_layer != null:
		_engine_layer.update(dt)
	if _sfx_layer != null:
		_sfx_layer.update(dt, false)


func _connect_signals() -> void:
	if EventBus == null:
		return
	if not EventBus.bus_speed_changed.is_connected(_on_bus_speed_changed):
		EventBus.bus_speed_changed.connect(_on_bus_speed_changed)
	if not EventBus.bus_drivetrain_changed.is_connected(_on_bus_drivetrain_changed):
		EventBus.bus_drivetrain_changed.connect(_on_bus_drivetrain_changed)
	if not EventBus.bus_telemetry_updated.is_connected(_on_bus_telemetry_updated):
		EventBus.bus_telemetry_updated.connect(_on_bus_telemetry_updated)
	if not EventBus.bus_engine_state_changed.is_connected(_on_bus_engine_state_changed):
		EventBus.bus_engine_state_changed.connect(_on_bus_engine_state_changed)
	if not EventBus.bus_collision_impact.is_connected(_on_bus_collision_impact):
		EventBus.bus_collision_impact.connect(_on_bus_collision_impact)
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
	if EventBus.bus_engine_state_changed.is_connected(_on_bus_engine_state_changed):
		EventBus.bus_engine_state_changed.disconnect(_on_bus_engine_state_changed)
	if EventBus.bus_collision_impact.is_connected(_on_bus_collision_impact):
		EventBus.bus_collision_impact.disconnect(_on_bus_collision_impact)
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


func _on_bus_speed_changed(speed_kmh: float, rpm: float, _gear_label: String) -> void:
	if _engine_layer != null:
		_engine_layer.set_speed_and_rpm(speed_kmh, rpm)


func _on_bus_drivetrain_changed(
	_gearbox_mode: int,
	_auto_gear: int,
	_current_gear: int,
	retarder_level: int,
	_parking_brake: bool,
	air_pressure_bar: float
) -> void:
	if _engine_layer != null:
		_engine_layer.set_retarder_level(retarder_level)
	if _sfx_layer != null:
		_sfx_layer.set_air_pressure(air_pressure_bar)


func _on_bus_telemetry_updated(telemetry: Dictionary) -> void:
	if _engine_layer != null:
		_engine_layer.apply_telemetry(telemetry, _is_paused())
	if _sfx_layer != null:
		_sfx_layer.apply_telemetry(telemetry)


func _on_bus_engine_state_changed(engine_state: int, is_running: bool) -> void:
	if _engine_layer != null:
		_engine_layer.set_engine_state(engine_state, is_running, _is_paused())


func _on_bus_collision_impact(intensity: float, integrity_ratio: float, impact_pos: Vector3) -> void:
	if _sfx_layer != null:
		_sfx_layer.on_collision_impact(intensity, integrity_ratio, impact_pos, _is_paused())


func _on_bus_lights_changed(_headlights_on: bool, _high_beam_on: bool, turn_dir: int, hazard_on: bool) -> void:
	if _sfx_layer != null:
		_sfx_layer.on_lights_changed(turn_dir, hazard_on)


func _on_bus_doors_state_changed(front_open: bool, mid_open: bool) -> void:
	if _sfx_layer != null:
		_sfx_layer.on_doors_state_changed(front_open, mid_open, _is_paused())


func _on_bus_luggage_doors_changed(mode_id: String, door_states: Array) -> void:
	if _sfx_layer != null:
		_sfx_layer.on_luggage_doors_changed(mode_id, door_states, _is_paused())


func _on_bus_kneeling_changed(is_kneeling: bool, _kneel_offset_m: float) -> void:
	if _sfx_layer != null:
		_sfx_layer.on_kneeling_changed(is_kneeling, _is_paused())


func _on_bus_horn_triggered(horn_id: String, active: bool) -> void:
	if _sfx_layer != null:
		_sfx_layer.on_horn_triggered(horn_id, active)


func _on_bus_suspension_bump(_wheel_index: int, impact_intensity: float) -> void:
	if _sfx_layer != null:
		_sfx_layer.on_suspension_bump(impact_intensity, _is_paused())


func _on_bus_air_brake_release(is_parking: bool, intensity: float) -> void:
	if _sfx_layer != null:
		_sfx_layer.on_air_brake_release(is_parking, intensity, _is_paused())


func _on_settings_changed() -> void:
	_apply_volume_mix()
	if _sfx_layer != null and not _sfx_layer.is_horn_active():
		_sfx_layer.sync_default_horn_from_profile()
