extends RefCounted

# Heavy Coach Engine, Turbo, Retarder & Cold-Start Starter Audio Layer (v0.1.21)
# Owns 5 dedicated AudioStreamPlayers (bound ONCE, zero .stream hot-swaps per BUG-V0112-WASAPI-LEAK):
#   - DieselIdlePlayer   (diesel_idle.wav, looped)
#   - DieselLoadPlayer   (diesel_load.wav, looped)
#   - TurboWhistlePlayer (turbo_whistle.wav, looped)
#   - RetarderWhinePlayer(retarder_whine.wav, looped)
#   - EngineStarterPlayer(engine_starter.wav, one-shot)
# Cold-start aware: silent (MUTED_DB = -80 dB) when OFF, plays starter one-shot on CRANKING,
# and crossfades diesel/turbo/retarder smoothly with RPM/load when RUNNING.

const MIN_AUDIBLE_LIN: float = 0.001
const MUTED_DB: float = -80.0
const ENGINE_IDLE_RPM: float = 620.0
const ENGINE_MAX_RPM: float = 2250.0
const TURBO_MAX_BAR: float = 2.1
const ENGINE_FADE_RATE: float = 4.5
const STARTER_BASE_LIN: float = 0.68

var _is_headless_dummy: bool = false
var _engine_volume: float = 0.85

var _idle_player: AudioStreamPlayer = null
var _load_player: AudioStreamPlayer = null
var _turbo_player: AudioStreamPlayer = null
var _retarder_player: AudioStreamPlayer = null
var _starter_player: AudioStreamPlayer = null

# Cold-start & live telemetry inputs
var _engine_state: int = GameConstants.EngineState.OFF
var _speed_kmh: float = 0.0
var _rpm: float = 0.0
var _throttle: float = 0.0
var _turbo_bar: float = 0.0
var _has_explicit_turbo: bool = false
var _retarder_level: int = 0

# Smooth modulation state
var _engine_run_gain: float = 0.0
var _smooth_rpm: float = ENGINE_IDLE_RPM
var _smooth_throttle: float = 0.0
var _smooth_turbo: float = 0.0
var _turbo_gain: float = 0.0
var _retarder_gain: float = 0.0

var _last_idle_lin: float = 0.0
var _last_load_lin: float = 0.0
var _last_turbo_lin: float = 0.0
var _last_retarder_lin: float = 0.0
var _starter_trigger_count: int = 0


func setup(owner_node: Node, streams: Dictionary, is_headless_dummy: bool) -> void:
	_is_headless_dummy = is_headless_dummy
	_engine_state = GameConstants.EngineState.OFF
	_engine_run_gain = 0.0
	_last_idle_lin = 0.0
	_last_load_lin = 0.0
	_last_turbo_lin = 0.0
	_last_retarder_lin = 0.0
	_starter_trigger_count = 0

	_idle_player = _make_player(owner_node, "DieselIdlePlayer", streams.get("diesel_idle", null) as AudioStream)
	_load_player = _make_player(owner_node, "DieselLoadPlayer", streams.get("diesel_load", null) as AudioStream)
	_turbo_player = _make_player(owner_node, "TurboWhistlePlayer", streams.get("turbo_whistle", null) as AudioStream)
	_retarder_player = _make_player(owner_node, "RetarderWhinePlayer", streams.get("retarder_whine", null) as AudioStream)
	_starter_player = _make_player(owner_node, "EngineStarterPlayer", streams.get("engine_starter", null) as AudioStream)

	# Keep all engine loops silent at MUTED_DB until engine transitions to RUNNING
	_mute_all_loops(true)


func get_engine_state() -> int:
	return _engine_state


func get_starter_player() -> AudioStreamPlayer:
	return _starter_player


func get_idle_player() -> AudioStreamPlayer:
	return _idle_player


func get_load_player() -> AudioStreamPlayer:
	return _load_player


func get_turbo_player() -> AudioStreamPlayer:
	return _turbo_player


func get_retarder_player() -> AudioStreamPlayer:
	return _retarder_player


func get_starter_trigger_count() -> int:
	return _starter_trigger_count


func is_loops_muted() -> bool:
	var players: Array[AudioStreamPlayer] = [_idle_player, _load_player, _turbo_player, _retarder_player]
	for p: AudioStreamPlayer in players:
		if p != null and is_instance_valid(p):
			if p.volume_db > MUTED_DB + 0.1:
				return false
	return true


func set_speed_and_rpm(speed_kmh: float, rpm: float) -> void:
	_speed_kmh = speed_kmh
	_rpm = rpm


func set_retarder_level(retarder_level: int) -> void:
	_retarder_level = clampi(retarder_level, 0, GameConstants.RETARDER_MAX_LEVEL)


func set_engine_state(new_state: int, _is_running: bool, is_paused: bool) -> void:
	var clamped_state: int = clampi(
		new_state,
		GameConstants.EngineState.OFF,
		GameConstants.EngineState.RUNNING
	)
	if clamped_state == _engine_state:
		return
	var prev_state: int = _engine_state
	_engine_state = clamped_state

	if _engine_state == GameConstants.EngineState.CRANKING:
		_trigger_starter(is_paused)
	elif _engine_state == GameConstants.EngineState.RUNNING:
		if prev_state != GameConstants.EngineState.RUNNING:
			_smooth_rpm = maxf(_rpm, ENGINE_IDLE_RPM)
	else:
		# Engine OFF (shutdown / stall / crank abort): stop starter immediately; loops smoothly mute
		_stop_player_safe(_starter_player, false)


func apply_telemetry(telemetry: Dictionary, is_paused: bool) -> void:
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
	if telemetry.has("engine_state"):
		var st: int = int(telemetry["engine_state"])
		set_engine_state(st, st == GameConstants.EngineState.RUNNING, is_paused)


func apply_volume_mix(engine_vol: float) -> void:
	_engine_volume = clampf(engine_vol, 0.0, 1.0)
	if _idle_player != null and is_instance_valid(_idle_player):
		_idle_player.volume_db = _scaled_lin_to_db(_last_idle_lin, _engine_volume)
	if _load_player != null and is_instance_valid(_load_player):
		_load_player.volume_db = _scaled_lin_to_db(_last_load_lin, _engine_volume)
	if _turbo_player != null and is_instance_valid(_turbo_player):
		_turbo_player.volume_db = _scaled_lin_to_db(_last_turbo_lin, _engine_volume)
	if _retarder_player != null and is_instance_valid(_retarder_player):
		_retarder_player.volume_db = _scaled_lin_to_db(_last_retarder_lin, _engine_volume)
	if _starter_player != null and is_instance_valid(_starter_player) and _starter_player.playing:
		_starter_player.volume_db = _scaled_lin_to_db(STARTER_BASE_LIN, _engine_volume)


func on_pause_changed(_paused_now: bool) -> void:
	# Child AudioStreamPlayers use PROCESS_MODE_PAUSABLE so Godot freezes/resumes cleanly.
	pass


func update(dt: float) -> void:
	var target_run_gain: float = 1.0 if _engine_state == GameConstants.EngineState.RUNNING else 0.0
	_engine_run_gain = move_toward(_engine_run_gain, target_run_gain, dt * ENGINE_FADE_RATE)

	if _engine_run_gain <= MIN_AUDIBLE_LIN:
		_turbo_gain = move_toward(_turbo_gain, 0.0, dt * 8.0)
		_retarder_gain = move_toward(_retarder_gain, 0.0, dt * 8.0)
		_mute_all_loops(true)
		return

	_update_engine_loops(dt)
	_update_turbo_audio(dt)
	_update_retarder_audio(dt)


func stop_all(clear_streams: bool = false) -> void:
	_stop_player_safe(_idle_player, clear_streams)
	_stop_player_safe(_load_player, clear_streams)
	_stop_player_safe(_turbo_player, clear_streams)
	_stop_player_safe(_retarder_player, clear_streams)
	_stop_player_safe(_starter_player, clear_streams)


func cleanup() -> void:
	stop_all(true)
	_idle_player = null
	_load_player = null
	_turbo_player = null
	_retarder_player = null
	_starter_player = null


func _make_player(owner_node: Node, node_name: String, stream: AudioStream) -> AudioStreamPlayer:
	var p: AudioStreamPlayer = AudioStreamPlayer.new()
	p.name = node_name
	p.bus = "Master"
	p.process_mode = Node.PROCESS_MODE_PAUSABLE
	p.volume_db = MUTED_DB
	if stream != null:
		p.stream = stream
	owner_node.add_child(p)
	return p


func _stop_player_safe(p: AudioStreamPlayer, clear_stream: bool) -> void:
	if p == null or not is_instance_valid(p):
		return
	p.stream_paused = false
	# Always call stop() unconditionally so Godot 4.7.2 drains internal stream_playbacks cleanly
	p.stop()
	if clear_stream:
		p.stream = null


func _mute_all_loops(stop_if_playing: bool) -> void:
	_last_idle_lin = 0.0
	_last_load_lin = 0.0
	_last_turbo_lin = 0.0
	_last_retarder_lin = 0.0
	var players: Array[AudioStreamPlayer] = [_idle_player, _load_player, _turbo_player, _retarder_player]
	for p: AudioStreamPlayer in players:
		if p != null and is_instance_valid(p):
			p.volume_db = MUTED_DB
			if stop_if_playing and p.playing:
				p.stop()


func _scaled_lin_to_db(base_lin: float, mix_scale: float) -> float:
	var eff: float = base_lin * clampf(mix_scale, 0.0, 1.0)
	if eff <= MIN_AUDIBLE_LIN:
		return MUTED_DB
	return linear_to_db(eff)


func _trigger_starter(is_paused: bool) -> void:
	if is_paused:
		return
	if _starter_player == null or not is_instance_valid(_starter_player) or _starter_player.stream == null:
		return
	_starter_trigger_count += 1
	_starter_player.pitch_scale = 0.98 + 0.04 * randf()
	_starter_player.volume_db = _scaled_lin_to_db(STARTER_BASE_LIN, _engine_volume)
	if _is_headless_dummy or _engine_volume <= MIN_AUDIBLE_LIN:
		return
	# Unconditional stop() prevents Godot 4.7.2 WASAPI stream_playbacks ObjectDB accumulation
	_starter_player.stop()
	_starter_player.play()


func _update_engine_loops(dt: float) -> void:
	var rpm_clamped: float = clampf(_rpm, ENGINE_IDLE_RPM * 0.85, ENGINE_MAX_RPM * 1.08)
	_smooth_rpm = lerpf(_smooth_rpm, rpm_clamped, clampf(dt * 9.5, 0.0, 1.0))
	_smooth_throttle = lerpf(_smooth_throttle, _throttle, clampf(dt * 7.5, 0.0, 1.0))

	var rpm_norm: float = clampf(
		(_smooth_rpm - ENGINE_IDLE_RPM) / (ENGINE_MAX_RPM - ENGINE_IDLE_RPM),
		0.0,
		1.0
	)
	var load_blend: float = clampf(rpm_norm * 0.64 + _smooth_throttle * 0.56, 0.0, 1.0)

	if _idle_player != null and is_instance_valid(_idle_player) and _idle_player.stream != null:
		var idle_pitch: float = clampf(_smooth_rpm / ENGINE_IDLE_RPM, 0.78, 2.25)
		var idle_lin: float = clampf(0.42 * (1.0 - load_blend * 0.62) + 0.06, 0.04, 0.55) * _engine_run_gain
		_last_idle_lin = idle_lin
		_idle_player.pitch_scale = lerpf(0.85, 1.85, clampf((idle_pitch - 0.85) / 1.4, 0.0, 1.0))
		_idle_player.volume_db = _scaled_lin_to_db(idle_lin, _engine_volume)
		if not _is_headless_dummy and not _idle_player.playing:
			_idle_player.play()

	if _load_player != null and is_instance_valid(_load_player) and _load_player.stream != null:
		var load_pitch: float = clampf(0.56 + rpm_norm * 1.06 + _smooth_throttle * 0.08, 0.52, 1.85)
		var load_lin: float = clampf(0.06 + load_blend * 0.52, 0.02, 0.64) * _engine_run_gain
		_last_load_lin = load_lin
		_load_player.pitch_scale = load_pitch
		_load_player.volume_db = _scaled_lin_to_db(load_lin, _engine_volume)
		if not _is_headless_dummy and not _load_player.playing:
			_load_player.play()


func _update_turbo_audio(dt: float) -> void:
	if _turbo_player == null or not is_instance_valid(_turbo_player) or _turbo_player.stream == null:
		return
	var rpm_norm: float = clampf(
		(_smooth_rpm - ENGINE_IDLE_RPM) / (ENGINE_MAX_RPM - ENGINE_IDLE_RPM),
		0.0,
		1.0
	)
	var target_bar: float = _turbo_bar if _has_explicit_turbo else (rpm_norm * _smooth_throttle * TURBO_MAX_BAR)
	_smooth_turbo = lerpf(_smooth_turbo, clampf(target_bar, 0.0, TURBO_MAX_BAR), clampf(dt * 6.5, 0.0, 1.0))
	var boost_norm: float = clampf((_smooth_turbo - 0.18) / (TURBO_MAX_BAR - 0.18), 0.0, 1.0)
	var target_gain: float = boost_norm * 0.24 * _engine_run_gain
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
	if _retarder_player == null or not is_instance_valid(_retarder_player) or _retarder_player.stream == null:
		return
	var abs_speed: float = absf(_speed_kmh)
	var active: bool = (_retarder_level > 0 and abs_speed > 4.0)
	var level_factor: float = float(_retarder_level) / float(GameConstants.RETARDER_MAX_LEVEL)
	var speed_factor: float = clampf(abs_speed / 85.0, 0.0, 1.0)
	var target_gain: float = (
		(0.12 + 0.34 * level_factor) * (0.25 + 0.75 * speed_factor) * _engine_run_gain
		if active else 0.0
	)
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
