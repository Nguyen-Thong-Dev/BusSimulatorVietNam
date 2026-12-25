extends RefCounted

# Heavy Coach Horn, Pneumatic One-Shots & Collision Impact SFX Layer (v0.1.21)
# Owns 9 dedicated AudioStreamPlayers bound ONCE (zero .stream hot-swaps per BUG-V0112-WASAPI-LEAK):
# AirHornPlayer (3-mode VN horn) + 7 pneumatic/cabin one-shots + Sfx_collision_impact.

const ONE_SHOT_KEYS: Array[String] = [
	"air_brake_hiss", "parking_brake_pssh", "door_pneumatic", "luggage_latch",
	"suspension_thump", "low_air_beep", "turn_tick", "collision_impact",
]
const ENGINE_ONE_SHOT_KEYS: Array[String] = ["air_brake_hiss", "parking_brake_pssh"]
const HORN_1_PITCH: float = 1.00
const HORN_2_MELODY_PITCHES: Array[float] = [1.14, 1.28, 1.42, 1.28]
const HORN_2_STEP_SEC: float = 0.16
const HORN_3_PITCH: float = 0.78
const MIN_AUDIBLE_LIN: float = 0.001
const MUTED_DB: float = -80.0
const TURN_TICK_INTERVAL_SEC: float = 0.42
const LOW_AIR_BEEP_INTERVAL_SEC: float = 1.25
const BUMP_COOLDOWN_SEC: float = 0.08
const LUGGAGE_COOLDOWN_SEC: float = 0.12
const COLLISION_COOLDOWN_SEC: float = 0.30
const COLLISION_PITCH_MIN: float = 0.88
const COLLISION_PITCH_MAX: float = 1.08

var _is_headless_dummy: bool = false
var _engine_volume: float = 0.85
var _sfx_volume: float = 0.85

var _horn_player: AudioStreamPlayer = null
var _sfx_players: Dictionary = {}

# Horn & indicator / pneumatic state
var _horn_active: bool = false
var _active_horn_id: String = "horn_1"
var _horn_melody_timer: float = 0.0
var _horn_gain: float = 0.0
var _last_horn_lin: float = 0.0

var _air_pressure_bar: float = GameConstants.AIR_PRESSURE_MAX_BAR
var _turn_dir: int = 0
var _hazard_on: bool = false
var _turn_timer: float = 0.0
var _turn_tick_phase: bool = false
var _low_air_timer: float = 0.0

var _door_front_open: bool = false
var _door_mid_open: bool = false
var _luggage_states_sig: String = ""
var _luggage_initialized: bool = false
var _is_kneeling: bool = false
var _kneel_initialized: bool = false

var _bump_cooldown: float = 0.0
var _luggage_cooldown: float = 0.0
var _collision_cooldown: float = 0.0
var _collision_trigger_count: int = 0


func setup(owner_node: Node, streams: Dictionary, is_headless_dummy: bool) -> void:
	_is_headless_dummy = is_headless_dummy
	_collision_trigger_count = 0
	_horn_player = _make_player(owner_node, "AirHornPlayer", streams.get("air_horn_vn", null) as AudioStream)
	_sfx_players.clear()
	for key: String in ONE_SHOT_KEYS:
		_sfx_players[key] = _make_player(owner_node, "Sfx_" + key, streams.get(key, null) as AudioStream)


func get_horn_player() -> AudioStreamPlayer:
	return _horn_player

func get_sfx_player(stream_key: String) -> AudioStreamPlayer:
	return _sfx_players.get(stream_key, null) as AudioStreamPlayer

func get_active_horn_id() -> String:
	return _active_horn_id

func is_horn_active() -> bool:
	return _horn_active

func get_collision_trigger_count() -> int:
	return _collision_trigger_count


func sync_default_horn_from_profile() -> void:
	_active_horn_id = _profile_horn_id()


func apply_volume_mix(engine_vol: float, sfx_vol: float) -> void:
	_engine_volume = clampf(engine_vol, 0.0, 1.0)
	_sfx_volume = clampf(sfx_vol, 0.0, 1.0)
	if _horn_player != null and is_instance_valid(_horn_player):
		_horn_player.volume_db = _scaled_lin_to_db(_last_horn_lin, _sfx_volume)


func on_pause_changed(paused_now: bool) -> void:
	if paused_now:
		_horn_active = false
		_horn_gain = 0.0
		_last_horn_lin = 0.0
		_horn_melody_timer = 0.0
		_stop_player_safe(_horn_player, false)


func set_air_pressure(air_pressure_bar: float) -> void:
	_air_pressure_bar = clampf(air_pressure_bar, 0.0, GameConstants.AIR_PRESSURE_MAX_BAR)


func apply_telemetry(telemetry: Dictionary) -> void:
	if telemetry.has("air_pressure_bar"):
		_air_pressure_bar = clampf(float(telemetry["air_pressure_bar"]), 0.0, GameConstants.AIR_PRESSURE_MAX_BAR)
	elif telemetry.has("air_bar"):
		_air_pressure_bar = clampf(float(telemetry["air_bar"]), 0.0, GameConstants.AIR_PRESSURE_MAX_BAR)


func on_lights_changed(turn_dir: int, hazard_on: bool) -> void:
	var was_blinking: bool = (_turn_dir != 0 or _hazard_on)
	_turn_dir = turn_dir
	_hazard_on = hazard_on
	var is_blinking: bool = (_turn_dir != 0 or _hazard_on)
	if is_blinking and not was_blinking:
		_turn_timer = 0.0


func on_doors_state_changed(front_open: bool, mid_open: bool, is_paused: bool) -> void:
	if front_open != _door_front_open or mid_open != _door_mid_open:
		_door_front_open = front_open
		_door_mid_open = mid_open
		play_one_shot("door_pneumatic", -6.5, 1.0, is_paused)


func on_luggage_doors_changed(mode_id: String, door_states: Array, is_paused: bool) -> void:
	var sig: String = mode_id + ":" + str(door_states)
	if not _luggage_initialized:
		_luggage_initialized = true
		_luggage_states_sig = sig
		return
	if sig != _luggage_states_sig and _luggage_cooldown <= 0.0:
		_luggage_states_sig = sig
		_luggage_cooldown = LUGGAGE_COOLDOWN_SEC
		play_one_shot("luggage_latch", -6.5, 0.96 + 0.08 * randf(), is_paused)


func on_kneeling_changed(is_kneeling: bool, is_paused: bool) -> void:
	if not _kneel_initialized:
		_kneel_initialized = true
		_is_kneeling = is_kneeling
		return
	if is_kneeling != _is_kneeling:
		_is_kneeling = is_kneeling
		var pitch: float = 0.78 if is_kneeling else 0.90
		play_one_shot("door_pneumatic", -8.0, pitch, is_paused)


func on_horn_triggered(horn_id: String, active: bool) -> void:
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


func on_suspension_bump(impact_intensity: float, is_paused: bool) -> void:
	if _bump_cooldown > 0.0:
		return
	var intensity: float = clampf(impact_intensity, 0.12, 1.0)
	_bump_cooldown = BUMP_COOLDOWN_SEC
	var vol_db: float = linear_to_db(0.18 + 0.56 * intensity)
	var pitch: float = 0.88 + 0.24 * randf()
	play_one_shot("suspension_thump", vol_db, pitch, is_paused)


func on_air_brake_release(is_parking: bool, intensity: float, is_paused: bool) -> void:
	var k: float = clampf(intensity, 0.2, 1.0)
	if is_parking:
		play_one_shot("parking_brake_pssh", linear_to_db(0.32 + 0.42 * k), 0.96 + 0.08 * randf(), is_paused)
	else:
		play_one_shot("air_brake_hiss", linear_to_db(0.24 + 0.36 * k), 0.94 + 0.12 * randf(), is_paused)


func on_collision_impact(intensity: float, _integrity_ratio: float, _impact_pos: Vector3, is_paused: bool) -> void:
	if is_paused or _collision_cooldown > 0.0:
		return
	var k: float = clampf(intensity, 0.15, 1.0)
	_collision_cooldown = COLLISION_COOLDOWN_SEC
	_collision_trigger_count += 1
	var vol_db: float = linear_to_db(0.25 + 0.72 * k)
	var pitch: float = lerpf(COLLISION_PITCH_MIN, COLLISION_PITCH_MAX, randf())
	play_one_shot("collision_impact", vol_db, pitch, is_paused)


func update(dt: float, is_paused: bool) -> void:
	if _bump_cooldown > 0.0:
		_bump_cooldown = maxf(0.0, _bump_cooldown - dt)
	if _luggage_cooldown > 0.0:
		_luggage_cooldown = maxf(0.0, _luggage_cooldown - dt)
	if _collision_cooldown > 0.0:
		_collision_cooldown = maxf(0.0, _collision_cooldown - dt)

	_update_horn_audio(dt)
	_update_turn_relay_tick(dt, is_paused)
	_update_low_air_chime(dt, is_paused)


func play_one_shot(stream_key: String, volume_db: float, pitch_scale: float, is_paused: bool) -> void:
	if is_paused:
		return
	var mix_scale: float = _engine_volume if ENGINE_ONE_SHOT_KEYS.has(stream_key) else _sfx_volume
	var chosen: AudioStreamPlayer = _sfx_players.get(stream_key, null) as AudioStreamPlayer
	if chosen == null or not is_instance_valid(chosen) or chosen.stream == null:
		return
	chosen.pitch_scale = clampf(pitch_scale, 0.5, 2.0)
	if mix_scale <= MIN_AUDIBLE_LIN:
		chosen.volume_db = MUTED_DB
		return
	chosen.volume_db = volume_db + linear_to_db(mix_scale)
	if _is_headless_dummy:
		return
	# Unconditional stop() prevents Godot 4.7.2 WASAPI stream_playbacks ObjectDB accumulation
	chosen.stop()
	chosen.play()


func stop_all(clear_streams: bool = false) -> void:
	_stop_player_safe(_horn_player, clear_streams)
	for key: Variant in _sfx_players.keys():
		var p: AudioStreamPlayer = _sfx_players[key] as AudioStreamPlayer
		_stop_player_safe(p, clear_streams)


func cleanup() -> void:
	stop_all(true)
	_sfx_players.clear()
	_horn_player = null


func _make_player(owner_node: Node, node_name: String, stream: AudioStream) -> AudioStreamPlayer:
	var p: AudioStreamPlayer = AudioStreamPlayer.new()
	p.name = node_name
	p.bus = "Master"
	p.process_mode = Node.PROCESS_MODE_PAUSABLE
	if stream != null:
		p.stream = stream
	owner_node.add_child(p)
	return p


func _stop_player_safe(p: AudioStreamPlayer, clear_stream: bool) -> void:
	if p == null or not is_instance_valid(p):
		return
	p.stream_paused = false
	p.stop()
	if clear_stream:
		p.stream = null


func _scaled_lin_to_db(base_lin: float, mix_scale: float) -> float:
	var eff: float = base_lin * clampf(mix_scale, 0.0, 1.0)
	if eff <= MIN_AUDIBLE_LIN:
		return MUTED_DB
	return linear_to_db(eff)


func _profile_horn_id() -> String:
	if ProfileState == null:
		return "horn_1"
	match clampi(int(ProfileState.selected_horn_idx), 0, 2):
		1:
			return "horn_2"
		2:
			return "horn_3"
		_:
			return "horn_1"


func _normalize_horn_id(raw_id: String) -> String:
	var clean: String = raw_id.strip_edges().to_lower()
	if clean.is_empty():
		return _profile_horn_id()
	match clean:
		"horn_2", "2", "melody", "high_melody", "vn_melody":
			return "horn_2"
		"horn_3", "3", "deep", "deep_dual", "vn_deep":
			return "horn_3"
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


func _update_horn_audio(dt: float) -> void:
	if _horn_player == null or not is_instance_valid(_horn_player) or _horn_player.stream == null:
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
		_horn_player.pitch_scale = _compute_horn_pitch()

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


func _update_turn_relay_tick(dt: float, is_paused: bool) -> void:
	if _turn_dir == 0 and not _hazard_on:
		_turn_timer = 0.0
		_turn_tick_phase = false
		return
	_turn_timer -= dt
	if _turn_timer <= 0.0:
		_turn_timer = TURN_TICK_INTERVAL_SEC
		_turn_tick_phase = not _turn_tick_phase
		var pitch: float = 1.04 if _turn_tick_phase else 0.90
		play_one_shot("turn_tick", -11.0, pitch, is_paused)


func _update_low_air_chime(dt: float, is_paused: bool) -> void:
	if _air_pressure_bar >= GameConstants.AIR_PRESSURE_LOW_BAR:
		_low_air_timer = 0.0
		return
	_low_air_timer -= dt
	if _low_air_timer <= 0.0:
		_low_air_timer = LOW_AIR_BEEP_INTERVAL_SEC
		play_one_shot("low_air_beep", -9.0, 1.0, is_paused)
