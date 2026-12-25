extends RefCounted

# Heavy Coach Multi-RPM Real-Sample Diesel Engine v4 Layer (v0.1.24)
# Owns 17 dedicated AudioStreamPlayers routed to Bus_Exterior (bound ONCE, zero .stream hot-swaps):
#   - 6 Unloaded RPM bands (602 / 850 / 1150 / 1500 / 1900 / 2200 RPM, raised-cosine crossfade)
#   - 5 Heavy-Load / Exhaust Bark bands (602 / 900 / 1250 / 1650 / 2050 RPM, active on throttle & N/P rev)
#   - 1 Off-throttle Exhaust / Engine Brake deceleration loop (ref 1450 RPM)
#   - 1 Ultra-Soft Airflow Turbo Spool loop (max gain 0.14, zero harsh whistle)
#   - 1 Soft Lift-Off Air Exhale one-shot (turbo_flutter)
#   - 1 Heavy Coach Retarder Whine loop (3-level)
#   - 1 Real Adapted Startup one-shot (engine_start.ogg, 3.20s -> seamless catch/flare handoff)
#   - 1 Real Compression Shutdown one-shot (engine_stop.ogg, 2.20s -> triggered strictly on RUNNING->OFF)

const MIN_AUDIBLE_LIN: float = 0.0025
const MUTED_DB: float = -80.0
const ENGINE_IDLE_RPM: float = 602.0
const ENGINE_MAX_RPM: float = 2250.0
const TURBO_MAX_BAR: float = 2.1
const TURBO_SOFT_MAX_GAIN: float = 0.14
const TURBO_FLUTTER_COOLDOWN_SEC: float = 1.05
const DECEL_REF_RPM: float = 1450.0
const START_CLIP_HANDOFF_BEGIN_SEC: float = 1.55
const START_CLIP_HANDOFF_END_SEC: float = 2.75
const STARTER_BASE_LIN: float = 0.74
const STOP_BASE_LIN: float = 0.74

# [stream_key, node_name, ref_rpm, lo_rpm, hi_rpm]
const UNLOADED_BAND_SPECS: Array[Array] = [
	["engine_rpm_0600_idle", "EngineRpm0600Player",  602.0,  300.0,  850.0],
	["engine_rpm_0850",      "EngineRpm0850Player",  850.0,  602.0, 1150.0],
	["engine_rpm_1150",      "EngineRpm1150Player", 1150.0,  850.0, 1500.0],
	["engine_rpm_1500",      "EngineRpm1500Player", 1500.0, 1150.0, 1900.0],
	["engine_rpm_1900",      "EngineRpm1900Player", 1900.0, 1500.0, 2250.0],
	["engine_rpm_2200",      "EngineRpm2200Player", 2200.0, 1900.0, 2700.0],
]

const LOADED_BAND_SPECS: Array[Array] = [
	["load_rpm_0600", "LoadRpm0600Player",  602.0,  300.0,  900.0],
	["load_rpm_0900", "LoadRpm0900Player",  900.0,  602.0, 1250.0],
	["load_rpm_1250", "LoadRpm1250Player", 1250.0,  900.0, 1650.0],
	["load_rpm_1650", "LoadRpm1650Player", 1650.0, 1250.0, 2050.0],
	["load_rpm_2050", "LoadRpm2050Player", 2050.0, 1650.0, 2700.0],
]

var _is_headless_dummy: bool = false
var _engine_volume: float = 0.85
var _bus_name: String = "Master"

var _unloaded_players: Array[AudioStreamPlayer] = []
var _loaded_players: Array[AudioStreamPlayer] = []
var _decel_player: AudioStreamPlayer = null
var _turbo_player: AudioStreamPlayer = null
var _flutter_player: AudioStreamPlayer = null
var _retarder_player: AudioStreamPlayer = null
var _starter_player: AudioStreamPlayer = null
var _stop_player: AudioStreamPlayer = null

var _unloaded_last_lin: PackedFloat32Array = PackedFloat32Array()
var _loaded_last_lin: PackedFloat32Array = PackedFloat32Array()
var _last_decel_lin: float = 0.0
var _last_turbo_lin: float = 0.0
var _last_retarder_lin: float = 0.0

# Cold-start & live telemetry inputs
var _engine_state: int = GameConstants.EngineState.OFF
var _has_ever_started: bool = false
var _speed_kmh: float = 0.0
var _rpm: float = 0.0
var _throttle: float = 0.0
var _engine_load: float = 0.0
var _turbo_bar: float = 0.0
var _has_explicit_turbo: bool = false
var _retarder_level: int = 0
var _is_shifting: bool = false

# Smooth modulation state
var _engine_run_gain: float = 0.0
var _start_handoff_elapsed: float = 99.0
var _start_handoff_active: bool = false
var _smooth_rpm: float = ENGINE_IDLE_RPM
var _prev_smooth_rpm: float = ENGINE_IDLE_RPM
var _smooth_throttle: float = 0.0
var _prev_throttle: float = 0.0
var _smooth_load: float = 0.0
var _smooth_turbo: float = 0.0
var _decel_gain: float = 0.0
var _turbo_gain: float = 0.0
var _retarder_gain: float = 0.0
var _flutter_cooldown: float = 0.0
var _peak_recent_throttle: float = 0.0

var _starter_trigger_count: int = 0
var _stop_trigger_count: int = 0
var _flutter_trigger_count: int = 0
var _active_rpm_band_count: int = 0


func setup(owner_node: Node, streams: Dictionary, is_headless_dummy: bool, bus_name: String = "Master") -> void:
	_is_headless_dummy = is_headless_dummy; _bus_name = bus_name
	_engine_state = GameConstants.EngineState.OFF; _has_ever_started = false
	_engine_run_gain = 0.0; _start_handoff_elapsed = 99.0; _start_handoff_active = false
	_starter_trigger_count = 0; _stop_trigger_count = 0; _flutter_trigger_count = 0; _active_rpm_band_count = 0

	_unloaded_players.clear()
	_unloaded_last_lin.resize(UNLOADED_BAND_SPECS.size())
	_unloaded_last_lin.fill(0.0)
	for spec: Array in UNLOADED_BAND_SPECS:
		var st: AudioStream = streams.get(str(spec[0]), null) as AudioStream
		_unloaded_players.append(_make_player(owner_node, str(spec[1]), st))

	_loaded_players.clear()
	_loaded_last_lin.resize(LOADED_BAND_SPECS.size())
	_loaded_last_lin.fill(0.0)
	for spec: Array in LOADED_BAND_SPECS:
		var st: AudioStream = streams.get(str(spec[0]), null) as AudioStream
		_loaded_players.append(_make_player(owner_node, str(spec[1]), st))

	_decel_player = _make_player(owner_node, "EngineBrakeDecelPlayer", streams.get("engine_brake_decel", null) as AudioStream)
	_turbo_player = _make_player(owner_node, "TurboSpoolPlayer", streams.get("turbo_spool", null) as AudioStream)
	_flutter_player = _make_player(owner_node, "TurboFlutterPlayer", streams.get("turbo_flutter", null) as AudioStream)
	_retarder_player = _make_player(owner_node, "RetarderWhinePlayer", streams.get("retarder_whine", null) as AudioStream)
	_starter_player = _make_player(owner_node, "EngineStarterPlayer", streams.get("engine_start", null) as AudioStream)
	_stop_player = _make_player(owner_node, "EngineStopPlayer", streams.get("engine_stop", null) as AudioStream)

	_mute_all_loops(true)


func get_engine_state() -> int: return _engine_state
func get_starter_player() -> AudioStreamPlayer: return _starter_player
func get_stop_player() -> AudioStreamPlayer: return _stop_player
func get_idle_player() -> AudioStreamPlayer: return _unloaded_players[0] if _unloaded_players.size() > 0 else null
func get_load_player() -> AudioStreamPlayer: return _loaded_players[2] if _loaded_players.size() > 2 else null
func get_decel_player() -> AudioStreamPlayer: return _decel_player
func get_turbo_player() -> AudioStreamPlayer: return _turbo_player
func get_flutter_player() -> AudioStreamPlayer: return _flutter_player
func get_retarder_player() -> AudioStreamPlayer: return _retarder_player
func get_starter_trigger_count() -> int: return _starter_trigger_count
func get_stop_trigger_count() -> int: return _stop_trigger_count
func get_flutter_trigger_count() -> int: return _flutter_trigger_count
func get_active_rpm_band_count() -> int: return _active_rpm_band_count
func get_last_decel_lin() -> float: return _last_decel_lin
func get_last_turbo_lin() -> float: return _last_turbo_lin


func is_loops_muted() -> bool:
	for arr: Array in [_unloaded_players, _loaded_players, [_decel_player, _turbo_player, _retarder_player]]:
		for pv: Variant in arr:
			var p: AudioStreamPlayer = pv as AudioStreamPlayer
			if p != null and is_instance_valid(p) and p.volume_db > MUTED_DB + 0.1:
				return false
	return true

func set_speed_and_rpm(speed_kmh: float, rpm: float) -> void:
	_speed_kmh = speed_kmh; _rpm = rpm

func set_retarder_level(retarder_level: int) -> void:
	_retarder_level = clampi(retarder_level, 0, GameConstants.RETARDER_MAX_LEVEL)


func set_engine_state(new_state: int, _is_running: bool, is_paused: bool) -> void:
	var clamped_state: int = clampi(new_state, GameConstants.EngineState.OFF, GameConstants.EngineState.RUNNING)
	if clamped_state == _engine_state:
		return
	var prev_state: int = _engine_state
	_engine_state = clamped_state

	if _engine_state == GameConstants.EngineState.CRANKING:
		_has_ever_started = true
		_start_handoff_elapsed = 0.0
		_start_handoff_active = true
		_stop_player_safe(_stop_player, false)
		_trigger_starter(is_paused)
	elif _engine_state == GameConstants.EngineState.RUNNING:
		_has_ever_started = true
		_stop_player_safe(_stop_player, false)
		if prev_state == GameConstants.EngineState.OFF:
			# Direct instant start (teleport / debug / test): bring loops in immediately without crank
			_start_handoff_active = false
			_start_handoff_elapsed = 99.0
			_smooth_rpm = maxf(_rpm, ENGINE_IDLE_RPM)
			_engine_run_gain = 1.0
		else:
			# Came from CRANKING (~1.0s): let engine_start.ogg finish real catch & flare seamlessly!
			_smooth_rpm = maxf(_rpm, ENGINE_IDLE_RPM)
	else:
		# Engine OFF: abort crank if cranking, or play real compression shutdown if previously running
		_start_handoff_active = false
		_start_handoff_elapsed = 99.0
		_stop_player_safe(_starter_player, false)
		if prev_state == GameConstants.EngineState.RUNNING and _has_ever_started:
			_trigger_stop(is_paused)


func apply_telemetry(telemetry: Dictionary, is_paused: bool) -> void:
	if telemetry.has("speed_kmh"): _speed_kmh = float(telemetry["speed_kmh"])
	if telemetry.has("engine_rpm"): _rpm = float(telemetry["engine_rpm"])
	elif telemetry.has("rpm"): _rpm = float(telemetry["rpm"])
	if telemetry.has("throttle_input"): _throttle = clampf(float(telemetry["throttle_input"]), 0.0, 1.0)
	elif telemetry.has("throttle"): _throttle = clampf(float(telemetry["throttle"]), 0.0, 1.0)
	if telemetry.has("engine_load"): _engine_load = clampf(float(telemetry["engine_load"]), 0.0, 1.0)
	if telemetry.has("turbo_bar"): _turbo_bar = clampf(float(telemetry["turbo_bar"]), 0.0, TURBO_MAX_BAR); _has_explicit_turbo = true
	elif telemetry.has("turbo_boost_bar"): _turbo_bar = clampf(float(telemetry["turbo_boost_bar"]), 0.0, TURBO_MAX_BAR); _has_explicit_turbo = true
	elif telemetry.has("boost_bar"): _turbo_bar = clampf(float(telemetry["boost_bar"]), 0.0, TURBO_MAX_BAR); _has_explicit_turbo = true
	if telemetry.has("retarder_level"): _retarder_level = clampi(int(telemetry["retarder_level"]), 0, GameConstants.RETARDER_MAX_LEVEL)
	if telemetry.has("is_shifting"): _is_shifting = bool(telemetry["is_shifting"])
	if telemetry.has("engine_state"):
		var st: int = int(telemetry["engine_state"])
		set_engine_state(st, st == GameConstants.EngineState.RUNNING, is_paused)


func apply_volume_mix(engine_vol: float) -> void:
	_engine_volume = clampf(engine_vol, 0.0, 1.0)
	for i: int in range(_unloaded_players.size()):
		var p: AudioStreamPlayer = _unloaded_players[i]
		if p != null and is_instance_valid(p):
			p.volume_db = _scaled_lin_to_db(_unloaded_last_lin[i], _engine_volume)
	for i: int in range(_loaded_players.size()):
		var p: AudioStreamPlayer = _loaded_players[i]
		if p != null and is_instance_valid(p):
			p.volume_db = _scaled_lin_to_db(_loaded_last_lin[i], _engine_volume)
	if _decel_player != null and is_instance_valid(_decel_player):
		_decel_player.volume_db = _scaled_lin_to_db(_last_decel_lin, _engine_volume)
	if _turbo_player != null and is_instance_valid(_turbo_player):
		_turbo_player.volume_db = _scaled_lin_to_db(_last_turbo_lin, _engine_volume)
	if _retarder_player != null and is_instance_valid(_retarder_player):
		_retarder_player.volume_db = _scaled_lin_to_db(_last_retarder_lin, _engine_volume)
	if _starter_player != null and is_instance_valid(_starter_player) and _starter_player.playing:
		_starter_player.volume_db = _scaled_lin_to_db(STARTER_BASE_LIN, _engine_volume)
	if _stop_player != null and is_instance_valid(_stop_player) and _stop_player.playing:
		_stop_player.volume_db = _scaled_lin_to_db(STOP_BASE_LIN, _engine_volume)


func on_pause_changed(_paused_now: bool) -> void:
	pass


func update(dt: float) -> void:
	if _flutter_cooldown > 0.0:
		_flutter_cooldown = maxf(0.0, _flutter_cooldown - dt)

	if _start_handoff_active:
		_start_handoff_elapsed += dt
		if _start_handoff_elapsed >= START_CLIP_HANDOFF_END_SEC + 0.60:
			_start_handoff_active = false

	# Determine target loop run gain (seamless handoff from real engine_start.ogg flare into loops!)
	var target_run_gain: float = 0.0
	if _engine_state == GameConstants.EngineState.RUNNING:
		if _start_handoff_active and _throttle < 0.22 and _rpm < 860.0:
			var u: float = clampf(
				(_start_handoff_elapsed - START_CLIP_HANDOFF_BEGIN_SEC)
				/ maxf(START_CLIP_HANDOFF_END_SEC - START_CLIP_HANDOFF_BEGIN_SEC, 0.2),
				0.0,
				1.0
			)
			target_run_gain = 0.5 - 0.5 * cos(PI * u)
			_engine_run_gain = target_run_gain
			if _starter_player != null and is_instance_valid(_starter_player) and _starter_player.playing:
				_starter_player.volume_db = _scaled_lin_to_db(STARTER_BASE_LIN * (1.0 - target_run_gain), _engine_volume)
		else:
			_start_handoff_active = false
			target_run_gain = 1.0
			_engine_run_gain = move_toward(_engine_run_gain, 1.0, dt * 5.2)
			if _starter_player != null and is_instance_valid(_starter_player) and _starter_player.playing:
				_starter_player.stop()
	else:
		# Fast clean fade when engine stops so engine_stop.ogg compression shudder leads cleanly
		_engine_run_gain = move_toward(_engine_run_gain, 0.0, dt * 6.5)

	if _engine_run_gain <= MIN_AUDIBLE_LIN:
		_decel_gain = move_toward(_decel_gain, 0.0, dt * 8.0)
		_turbo_gain = move_toward(_turbo_gain, 0.0, dt * 8.0)
		_retarder_gain = move_toward(_retarder_gain, 0.0, dt * 8.0)
		_mute_all_loops(true)
		return

	_update_multi_rpm_loops(dt)
	_update_decel_audio(dt)
	_update_turbo_audio(dt)
	_update_retarder_audio(dt)


func stop_all(clear_streams: bool = false) -> void:
	for p: AudioStreamPlayer in _unloaded_players:
		_stop_player_safe(p, clear_streams)
	for p: AudioStreamPlayer in _loaded_players:
		_stop_player_safe(p, clear_streams)
	for p: AudioStreamPlayer in [_decel_player, _turbo_player, _flutter_player, _retarder_player, _starter_player, _stop_player]:
		_stop_player_safe(p, clear_streams)


func cleanup() -> void:
	stop_all(true)
	for arr: Array in [_unloaded_players, _loaded_players, [_decel_player, _turbo_player, _flutter_player, _retarder_player, _starter_player, _stop_player]]:
		for pv: Variant in arr:
			var p: AudioStreamPlayer = pv as AudioStreamPlayer
			if p != null and is_instance_valid(p): p.bus = "Master"
	_unloaded_players.clear(); _loaded_players.clear()
	_decel_player = null; _turbo_player = null; _flutter_player = null
	_retarder_player = null; _starter_player = null; _stop_player = null


func _make_player(owner_node: Node, node_name: String, stream: AudioStream) -> AudioStreamPlayer:
	var p: AudioStreamPlayer = AudioStreamPlayer.new()
	p.name = node_name; p.bus = _bus_name; p.process_mode = Node.PROCESS_MODE_PAUSABLE; p.volume_db = MUTED_DB
	if stream != null: p.stream = stream
	owner_node.add_child(p)
	return p

func _stop_player_safe(p: AudioStreamPlayer, clear_stream: bool) -> void:
	if p == null or not is_instance_valid(p): return
	p.stream_paused = false; p.stop()
	if clear_stream: p.stream = null


func _mute_all_loops(stop_if_playing: bool) -> void:
	_unloaded_last_lin.fill(0.0); _loaded_last_lin.fill(0.0)
	_last_decel_lin = 0.0; _last_turbo_lin = 0.0; _last_retarder_lin = 0.0; _active_rpm_band_count = 0
	for arr: Array in [_unloaded_players, _loaded_players, [_decel_player, _turbo_player, _retarder_player]]:
		for pv: Variant in arr:
			var p: AudioStreamPlayer = pv as AudioStreamPlayer
			if p != null and is_instance_valid(p):
				p.volume_db = MUTED_DB
				if stop_if_playing and p.playing: p.stop()


func _scaled_lin_to_db(base_lin: float, mix_scale: float) -> float:
	var eff: float = base_lin * clampf(mix_scale, 0.0, 1.0)
	if eff <= MIN_AUDIBLE_LIN:
		return MUTED_DB
	return linear_to_db(eff)


func _trigger_starter(is_paused: bool) -> void:
	if is_paused or _starter_player == null or not is_instance_valid(_starter_player) or _starter_player.stream == null:
		return
	_starter_trigger_count += 1
	_starter_player.pitch_scale = 0.99 + 0.02 * randf()
	_starter_player.volume_db = _scaled_lin_to_db(STARTER_BASE_LIN, _engine_volume)
	if _is_headless_dummy or _engine_volume <= MIN_AUDIBLE_LIN:
		return
	_starter_player.stop()
	_starter_player.play()


func _trigger_stop(is_paused: bool) -> void:
	if is_paused or _stop_player == null or not is_instance_valid(_stop_player) or _stop_player.stream == null:
		return
	_stop_trigger_count += 1
	_stop_player.pitch_scale = 0.99 + 0.02 * randf()
	_stop_player.volume_db = _scaled_lin_to_db(STOP_BASE_LIN, _engine_volume)
	if _is_headless_dummy or _engine_volume <= MIN_AUDIBLE_LIN:
		return
	_stop_player.stop()
	_stop_player.play()


func _band_weight(rpm_val: float, ref_rpm: float, lo_rpm: float, hi_rpm: float) -> float:
	if rpm_val < lo_rpm or rpm_val > hi_rpm:
		return 0.0
	if rpm_val < ref_rpm:
		if ref_rpm <= lo_rpm: return 1.0
		return sin(0.5 * PI * clampf((rpm_val - lo_rpm) / (ref_rpm - lo_rpm), 0.0, 1.0))
	if hi_rpm <= ref_rpm: return 1.0
	return sin(0.5 * PI * clampf((hi_rpm - rpm_val) / (hi_rpm - ref_rpm), 0.0, 1.0))


func _update_multi_rpm_loops(dt: float) -> void:
	var rpm_clamped: float = clampf(_rpm, ENGINE_IDLE_RPM * 0.85, ENGINE_MAX_RPM * 1.08)
	_prev_smooth_rpm = _smooth_rpm
	_smooth_rpm = lerpf(_smooth_rpm, rpm_clamped, clampf(dt * 10.0, 0.0, 1.0))
	_prev_throttle = _smooth_throttle
	_smooth_throttle = lerpf(_smooth_throttle, _throttle, clampf(dt * 8.5, 0.0, 1.0))
	_smooth_load = lerpf(_smooth_load, maxf(_smooth_throttle * 0.84, _engine_load * 0.92), clampf(dt * 7.5, 0.0, 1.0))

	var rpm_norm: float = clampf((_smooth_rpm - ENGINE_IDLE_RPM) / (ENGINE_MAX_RPM - ENGINE_IDLE_RPM), 0.0, 1.0)
	# Both stationary N/P free-revving AND uphill pulling bring in deep heavy exhaust bark!
	var load_blend: float = clampf(_smooth_load * 0.84 + rpm_norm * 0.14 * _smooth_throttle, 0.0, 0.90)
	var eng_gain: float = (0.58 + 0.28 * rpm_norm + 0.24 * _smooth_throttle) * _engine_run_gain
	var unloaded_scale: float = (1.0 - load_blend * 0.55) * eng_gain
	var loaded_scale: float = (load_blend * 0.92) * eng_gain

	var active_voices: int = 0
	for i: int in range(UNLOADED_BAND_SPECS.size()):
		var spec: Array = UNLOADED_BAND_SPECS[i]
		var ref_r: float = float(spec[2])
		var w: float = _band_weight(_smooth_rpm, ref_r, float(spec[3]), float(spec[4]))
		var base_lin: float = w * unloaded_scale
		_unloaded_last_lin[i] = base_lin
		if _apply_band_player(_unloaded_players[i], base_lin, clampf(_smooth_rpm / ref_r, 0.65, 1.48)):
			active_voices += 1

	for i: int in range(LOADED_BAND_SPECS.size()):
		var spec: Array = LOADED_BAND_SPECS[i]
		var ref_r: float = float(spec[2])
		var w: float = _band_weight(_smooth_rpm, ref_r, float(spec[3]), float(spec[4]))
		var base_lin: float = w * loaded_scale
		_loaded_last_lin[i] = base_lin
		if _apply_band_player(_loaded_players[i], base_lin, clampf(_smooth_rpm / ref_r, 0.65, 1.48)):
			active_voices += 1

	_active_rpm_band_count = active_voices


func _apply_band_player(p: AudioStreamPlayer, base_lin: float, pitch: float) -> bool:
	if p == null or not is_instance_valid(p) or p.stream == null:
		return false
	var eff: float = base_lin * _engine_volume
	if eff > MIN_AUDIBLE_LIN:
		p.pitch_scale = pitch
		p.volume_db = linear_to_db(eff)
		if not _is_headless_dummy and not p.playing:
			p.play()
		return true
	p.volume_db = MUTED_DB
	if p.playing:
		p.stop()
	return false


func _update_decel_audio(dt: float) -> void:
	if _decel_player == null or not is_instance_valid(_decel_player) or _decel_player.stream == null:
		return
	var rpm_falling: bool = (_smooth_rpm < _prev_smooth_rpm - 25.0 * dt)
	var off_throttle: bool = (_smooth_throttle < 0.08)
	var active: bool = off_throttle and _smooth_rpm > 880.0 and (absf(_speed_kmh) > 10.0 or _retarder_level > 0 or rpm_falling)
	var rpm_frac: float = clampf((_smooth_rpm - 780.0) / (ENGINE_MAX_RPM - 780.0), 0.0, 1.0)
	var target: float = (0.16 + 0.34 * rpm_frac) * _engine_run_gain if active else 0.0
	_decel_gain = lerpf(_decel_gain, target, clampf(dt * 7.5, 0.0, 1.0))
	_last_decel_lin = _decel_gain
	_apply_band_player(_decel_player, _decel_gain, clampf(_smooth_rpm / DECEL_REF_RPM, 0.58, 1.55))


func _update_turbo_audio(dt: float) -> void:
	var rpm_norm: float = clampf((_smooth_rpm - ENGINE_IDLE_RPM) / (ENGINE_MAX_RPM - ENGINE_IDLE_RPM), 0.0, 1.0)
	var target_bar: float = _turbo_bar if _has_explicit_turbo else (rpm_norm * _smooth_throttle * TURBO_MAX_BAR)
	_smooth_turbo = lerpf(_smooth_turbo, clampf(target_bar, 0.0, TURBO_MAX_BAR), clampf(dt * 6.5, 0.0, 1.0))

	# Track recent high throttle peak for soft off-throttle intake air exhale (turbo_flutter)
	if _smooth_throttle > _peak_recent_throttle:
		_peak_recent_throttle = _smooth_throttle
	else:
		_peak_recent_throttle = move_toward(_peak_recent_throttle, _smooth_throttle, dt * 0.9)

	var lift_off: bool = (_peak_recent_throttle > 0.62 and _throttle < 0.14 and (_smooth_turbo > 0.72 or _is_shifting))
	if lift_off and _flutter_cooldown <= 0.0 and _engine_run_gain > 0.5:
		_trigger_soft_flutter()
		_peak_recent_throttle = 0.0

	if _turbo_player == null or not is_instance_valid(_turbo_player) or _turbo_player.stream == null:
		return
	# Founder-selected ultra-soft airflow swell (zero harsh whistle, active only above 0.35 bar)
	var boost_norm: float = clampf((_smooth_turbo - 0.35) / (TURBO_MAX_BAR - 0.35), 0.0, 1.0)
	var target_gain: float = boost_norm * TURBO_SOFT_MAX_GAIN * _engine_run_gain
	_turbo_gain = lerpf(_turbo_gain, target_gain, clampf(dt * 6.5, 0.0, 1.0))
	_last_turbo_lin = _turbo_gain
	_apply_band_player(_turbo_player, _turbo_gain, clampf(0.78 + boost_norm * 0.42, 0.74, 1.24))


func _trigger_soft_flutter() -> void:
	_flutter_cooldown = TURBO_FLUTTER_COOLDOWN_SEC
	if _flutter_player == null or not is_instance_valid(_flutter_player) or _flutter_player.stream == null:
		return
	_flutter_trigger_count += 1
	var eff: float = 0.20 * _engine_volume
	if eff <= MIN_AUDIBLE_LIN:
		_flutter_player.volume_db = MUTED_DB
		return
	_flutter_player.pitch_scale = 0.95 + 0.10 * randf()
	_flutter_player.volume_db = linear_to_db(eff)
	if not _is_headless_dummy:
		_flutter_player.stop()
		_flutter_player.play()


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
	_apply_band_player(_retarder_player, _retarder_gain, clampf(0.76 + speed_factor * 0.66 + level_factor * 0.14, 0.65, 1.80))
