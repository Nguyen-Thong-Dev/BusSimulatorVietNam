class_name AudioManager
extends Node

# Heavy Sleeper Coach Real-Sample Multi-RPM & 1P/3P Audio Manager Thin Facade (v0.1.24)
# Delegates:
#   - world/audio/AudioBusRig.gd     : Real-time 1P Cabin vs 3P Exterior DSP Bus routing (LPF/EQ6/Reverb)
#   - world/audio/AudioEngineLayer.gd: 17 players (6 RPM + 5 Load + Decel + Soft Turbo + Flutter + Retarder + Start + Stop)
#   - world/audio/AudioSfxLayer.gd   : 15 players (3 real Horns + Wipers + 1P/3P Rain + 8 pneumatic/cabin/impact SFX)
# All 32 streams (23 OGG + 9 WAV) are bound ONCE with 0 runtime .stream swaps (BUG-V0112-WASAPI-LEAK)
# and torn down cleanly on _exit_tree() / NOTIFICATION_WM_CLOSE_REQUEST with 0 leaks.

const _AudioBusRigScript := preload("res://world/audio/AudioBusRig.gd")
const _AudioEngineLayerScript := preload("res://world/audio/AudioEngineLayer.gd")
const _AudioSfxLayerScript := preload("res://world/audio/AudioSfxLayer.gd")

const AUDIO_DIR: String = "res://assets/audio/"
const STREAM_SPECS: Array[Array] = [
	# Engine v4 (16 mastered real-sample OGGs)
	["engine_rpm_0600_idle", "engine_rpm_0600_idle.ogg", true],
	["engine_rpm_0850", "engine_rpm_0850.ogg", true],
	["engine_rpm_1150", "engine_rpm_1150.ogg", true],
	["engine_rpm_1500", "engine_rpm_1500.ogg", true],
	["engine_rpm_1900", "engine_rpm_1900.ogg", true],
	["engine_rpm_2200", "engine_rpm_2200.ogg", true],
	["load_rpm_0600", "load_rpm_0600.ogg", true],
	["load_rpm_0900", "load_rpm_0900.ogg", true],
	["load_rpm_1250", "load_rpm_1250.ogg", true],
	["load_rpm_1650", "load_rpm_1650.ogg", true],
	["load_rpm_2050", "load_rpm_2050.ogg", true],
	["engine_brake_decel", "engine_brake_decel.ogg", true],
	["turbo_spool", "turbo_spool.ogg", true],
	["turbo_flutter", "turbo_flutter.ogg", false],
	["engine_start", "engine_start.ogg", false],
	["engine_stop", "engine_stop.ogg", false],
	# 3 Distinct Real Horns, Synchronized Wipers & 1P/3P Rain (7 mastered OGGs)
	["horn_air", "horn_air.ogg", true],
	["horn_ngan", "horn_ngan.ogg", true],
	["horn_city", "horn_city.ogg", true],
	["wiper_up", "wiper_up.ogg", false],
	["wiper_down", "wiper_down.ogg", false],
	["rain_exterior_3p", "rain_exterior_3p.ogg", true],
	["rain_interior_1p", "rain_interior_1p.ogg", true],
	# Preserved Coach Pneumatic, Retarder, Cabin & Collision SFX (9 WAVs)
	["retarder_whine", "retarder_whine.wav", true],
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

var _bus_rig: _AudioBusRigScript = null
var _engine_layer: _AudioEngineLayerScript = null
var _sfx_layer: _AudioSfxLayerScript = null
# Compatibility mirror pointing to dedicated HornAirPlayer (bound ONCE, cleared in _exit_tree)
var _horn_player: AudioStreamPlayer = null

var _engine_volume: float = 0.85
var _sfx_volume: float = 0.85
var _was_paused: bool = false


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	_is_headless_dummy = (
		AudioServer.get_driver_name() == "Dummy"
		or DisplayServer.get_name() == "headless"
	)
	_configure_audio_bus()
	_load_all_streams()

	_bus_rig = _AudioBusRigScript.new()
	_bus_rig.setup(true)

	var ext_bus: String = _bus_rig.get_exterior_bus_name()
	var cp_bus: String = _bus_rig.get_cockpit_bus_name()

	_engine_layer = _AudioEngineLayerScript.new()
	_engine_layer.setup(self, _streams, _is_headless_dummy, ext_bus)

	_sfx_layer = _AudioSfxLayerScript.new()
	_sfx_layer.setup(self, _streams, _is_headless_dummy, ext_bus, cp_bus)
	_horn_player = _sfx_layer.get_horn_player()

	_connect_signals()
	_sfx_layer.sync_default_horn_from_profile()
	_apply_volume_mix()


func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_CLOSE_REQUEST:
		_teardown_audio()


func _exit_tree() -> void:
	_teardown_audio()


func _teardown_audio() -> void:
	set_process(false)
	_disconnect_signals()
	if _engine_layer != null:
		_engine_layer.cleanup()
		_engine_layer = null
	if _sfx_layer != null:
		_sfx_layer.cleanup()
		_sfx_layer = null
	_horn_player = null
	if _bus_rig != null:
		_bus_rig.cleanup()
		_bus_rig = null
	_streams.clear()
	_remove_audio_bus_limiter()


func get_loaded_stream_count() -> int:
	var n: int = 0
	for k: Variant in _streams.keys():
		if _streams[k] != null:
			n += 1
	return n

func get_engine_volume() -> float: return _engine_volume
func get_sfx_volume() -> float: return _sfx_volume
func get_active_horn_id() -> String: return _sfx_layer.get_active_horn_id() if _sfx_layer != null else "horn_1"
func get_engine_state() -> int: return _engine_layer.get_engine_state() if _engine_layer != null else GameConstants.EngineState.OFF
func get_engine_layer() -> _AudioEngineLayerScript: return _engine_layer
func get_sfx_layer() -> _AudioSfxLayerScript: return _sfx_layer
func get_bus_rig() -> _AudioBusRigScript: return _bus_rig
func is_cockpit_1p_mix() -> bool: return _bus_rig.is_cockpit_1p() if _bus_rig != null else true
func get_rain_intensity() -> float: return _sfx_layer.get_rain_intensity() if _sfx_layer != null else 0.0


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
		_streams[str(spec[0])] = _load_audio_stream(str(spec[1]), bool(spec[2]))


func _load_audio_stream(filename: String, enable_loop: bool) -> AudioStream:
	var path: String = AUDIO_DIR + filename
	var loaded: AudioStream = null
	if ResourceLoader.exists(path):
		var res: Resource = ResourceLoader.load(path)
		if res is AudioStream:
			loaded = res as AudioStream
	if loaded == null and FileAccess.file_exists(path):
		if filename.ends_with(".ogg"):
			loaded = AudioStreamOggVorbis.load_from_file(path)
		elif filename.ends_with(".wav"):
			loaded = AudioStreamWAV.load_from_file(path)
	if loaded == null:
		return null
	if loaded is AudioStreamOggVorbis:
		var ogg: AudioStreamOggVorbis = loaded as AudioStreamOggVorbis
		if ogg.loop != enable_loop:
			ogg = ogg.duplicate() as AudioStreamOggVorbis
			ogg.loop = enable_loop
		return ogg
	if enable_loop and loaded is AudioStreamWAV:
		var wav: AudioStreamWAV = (loaded as AudioStreamWAV).duplicate() as AudioStreamWAV
		wav.loop_mode = AudioStreamWAV.LOOP_FORWARD
		wav.loop_begin = 0
		var mix_rate: int = maxi(wav.mix_rate, 1)
		var sample_count: int = int(round(wav.get_length() * float(mix_rate)))
		if sample_count <= 0 and wav.data.size() > 0:
			sample_count = int(wav.data.size() / 2)
		wav.loop_end = maxi(sample_count, 1)
		return wav
	return loaded


func _stop_all_layers(clear_streams: bool = false) -> void:
	if _engine_layer != null: _engine_layer.stop_all(clear_streams)
	if _sfx_layer != null: _sfx_layer.stop_all(clear_streams)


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
	if _engine_layer != null: _engine_layer.apply_volume_mix(_engine_volume)
	if _sfx_layer != null: _sfx_layer.apply_volume_mix(_engine_volume, _sfx_volume)


func _process(delta: float) -> void:
	var paused_now: bool = _is_paused()
	if paused_now != _was_paused:
		_was_paused = paused_now
		if _engine_layer != null: _engine_layer.on_pause_changed(paused_now)
		if _sfx_layer != null: _sfx_layer.on_pause_changed(paused_now)
	if paused_now:
		return

	var dt: float = clampf(delta, 0.0, 0.1)
	var cam_blend: float = 1.0
	if _bus_rig != null:
		_bus_rig.update(dt)
		cam_blend = _bus_rig.get_cam_1p_blend()
	if _engine_layer != null: _engine_layer.update(dt)
	if _sfx_layer != null: _sfx_layer.update(dt, false, cam_blend)


func _signal_pairs() -> Array[Array]:
	if EventBus == null:
		return []
	return [
		[EventBus.bus_speed_changed, _on_bus_speed_changed],
		[EventBus.bus_drivetrain_changed, _on_bus_drivetrain_changed],
		[EventBus.bus_telemetry_updated, _on_bus_telemetry_updated],
		[EventBus.bus_engine_state_changed, _on_bus_engine_state_changed],
		[EventBus.bus_collision_impact, _on_bus_collision_impact],
		[EventBus.bus_lights_changed, _on_bus_lights_changed],
		[EventBus.bus_wipers_changed, _on_bus_wipers_changed],
		[EventBus.bus_doors_state_changed, _on_bus_doors_state_changed],
		[EventBus.bus_luggage_doors_changed, _on_bus_luggage_doors_changed],
		[EventBus.bus_kneeling_changed, _on_bus_kneeling_changed],
		[EventBus.bus_horn_triggered, _on_bus_horn_triggered],
		[EventBus.bus_camera_mode_changed, _on_bus_camera_mode_changed],
		[EventBus.bus_suspension_bump, _on_bus_suspension_bump],
		[EventBus.bus_air_brake_release, _on_bus_air_brake_release],
		[EventBus.weather_changed, _on_weather_changed],
		[EventBus.settings_changed, _on_settings_changed],
	]


func _connect_signals() -> void:
	for pair: Array in _signal_pairs():
		var sig: Signal = pair[0] as Signal
		var cb: Callable = pair[1] as Callable
		if not sig.is_connected(cb):
			sig.connect(cb)


func _disconnect_signals() -> void:
	for pair: Array in _signal_pairs():
		var sig: Signal = pair[0] as Signal
		var cb: Callable = pair[1] as Callable
		if sig.is_connected(cb):
			sig.disconnect(cb)


func _on_bus_speed_changed(speed_kmh: float, rpm: float, _gear_label: String) -> void:
	if _engine_layer != null: _engine_layer.set_speed_and_rpm(speed_kmh, rpm)

func _on_bus_drivetrain_changed(_gm: int, _ag: int, _cg: int, retarder_level: int, _pb: bool, air_bar: float) -> void:
	if _engine_layer != null: _engine_layer.set_retarder_level(retarder_level)
	if _sfx_layer != null: _sfx_layer.set_air_pressure(air_bar)

func _on_bus_telemetry_updated(telemetry: Dictionary) -> void:
	if _engine_layer != null: _engine_layer.apply_telemetry(telemetry, _is_paused())
	if _sfx_layer != null: _sfx_layer.apply_telemetry(telemetry)

func _on_bus_engine_state_changed(engine_state: int, is_running: bool) -> void:
	if _engine_layer != null: _engine_layer.set_engine_state(engine_state, is_running, _is_paused())

func _on_bus_collision_impact(intensity: float, integrity_ratio: float, impact_pos: Vector3) -> void:
	if _sfx_layer != null: _sfx_layer.on_collision_impact(intensity, integrity_ratio, impact_pos, _is_paused())

func _on_bus_lights_changed(_hl: bool, _hb: bool, turn_dir: int, hazard_on: bool) -> void:
	if _sfx_layer != null: _sfx_layer.on_lights_changed(turn_dir, hazard_on)

func _on_bus_wipers_changed(wiper_level: int) -> void:
	if _sfx_layer != null: _sfx_layer.on_wipers_changed(wiper_level)

func _on_bus_doors_state_changed(front_open: bool, mid_open: bool) -> void:
	if _sfx_layer != null: _sfx_layer.on_doors_state_changed(front_open, mid_open, _is_paused())

func _on_bus_luggage_doors_changed(mode_id: String, door_states: Array) -> void:
	if _sfx_layer != null: _sfx_layer.on_luggage_doors_changed(mode_id, door_states, _is_paused())

func _on_bus_kneeling_changed(is_kneeling: bool, _kneel_offset_m: float) -> void:
	if _sfx_layer != null: _sfx_layer.on_kneeling_changed(is_kneeling, _is_paused())

func _on_bus_horn_triggered(horn_id: String, active: bool) -> void:
	if _sfx_layer != null: _sfx_layer.on_horn_triggered(horn_id, active)

func _on_bus_camera_mode_changed(mode_id: String) -> void:
	if _bus_rig != null: _bus_rig.set_camera_mode(mode_id, false)

func _on_bus_suspension_bump(_wheel_index: int, impact_intensity: float) -> void:
	if _sfx_layer != null: _sfx_layer.on_suspension_bump(impact_intensity, _is_paused())

func _on_bus_air_brake_release(is_parking: bool, intensity: float) -> void:
	if _sfx_layer != null: _sfx_layer.on_air_brake_release(is_parking, intensity, _is_paused())

func _on_weather_changed(weather_id: String, rain_intensity: float) -> void:
	if _sfx_layer != null: _sfx_layer.on_weather_changed(weather_id, rain_intensity)

func _on_settings_changed() -> void:
	_apply_volume_mix()
	if _sfx_layer != null and not _sfx_layer.is_horn_active():
		_sfx_layer.sync_default_horn_from_profile()
