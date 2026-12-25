extends RefCounted

# Heavy Coach Real 3-Horn, Synchronized Wiper, 1P/3P Monsoon Rain & Pneumatic SFX Layer (v0.1.24)
# Owns 15 dedicated fixed AudioStreamPlayers bound ONCE (zero .stream hot-swaps per BUG-V0112-WASAPI-LEAK):
#   - 3 Distinct Real Horn Players (Bus_Exterior):
#       * horn_1 -> HornAirPlayer  (horn_air.ogg  — Coi Hoi Xe Khach)
#       * horn_2 -> HornNganPlayer (horn_ngan.ogg — Coi Ngan VN)
#       * horn_3 -> HornCityPlayer (horn_city.ogg — Coi Pho)
#   - 2 Synchronized Real Wiper Players (Bus_Cockpit): wiper_up.ogg & wiper_down.ogg
#   - 2 Stereo Monsoon Rain Loops: rain_exterior_3p.ogg (Master) & rain_interior_1p.ogg (Bus_Cockpit)
#   - 8 Coach Pneumatic / Cabin / Collision One-Shots routed cleanly to Bus_Exterior or Bus_Cockpit.

const ONE_SHOT_KEYS: Array[String] = [
	"air_brake_hiss", "parking_brake_pssh", "door_pneumatic", "luggage_latch",
	"suspension_thump", "low_air_beep", "turn_tick", "collision_impact",
	"wiper_up", "wiper_down",
]
const ENGINE_ONE_SHOT_KEYS: Array[String] = ["air_brake_hiss", "parking_brake_pssh"]
const COCKPIT_ONE_SHOT_KEYS: Array[String] = ["turn_tick", "low_air_beep", "suspension_thump", "wiper_up", "wiper_down"]
const HORN_IDS: Array[String] = ["horn_1", "horn_2", "horn_3"]
const HORN_STREAM_KEYS: Dictionary = {
	"horn_1": "horn_air",
	"horn_2": "horn_ngan",
	"horn_3": "horn_city",
}
const HORN_BASE_GAINS: Dictionary = {
	"horn_1": 0.78,
	"horn_2": 0.78,
	"horn_3": 0.72,
}

const MIN_AUDIBLE_LIN: float = 0.002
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
var _ext_bus_name: String = "Master"
var _cockpit_bus_name: String = "Master"

var _horn_players: Dictionary = {}  # "horn_1"|"horn_2"|"horn_3" -> AudioStreamPlayer
var _horn_gains: Dictionary = {"horn_1": 0.0, "horn_2": 0.0, "horn_3": 0.0}
var _sfx_players: Dictionary = {}
var _rain_ext_player: AudioStreamPlayer = null
var _rain_int_player: AudioStreamPlayer = null

# Horn, wiper, rain & pneumatic state
var _horn_active: bool = false
var _active_horn_id: String = "horn_1"

var _wiper_level: int = 0
var _wiper_phase: float = 0.0
var _wiper_prev_half: int = -1
var _wiper_trigger_count: int = 0

var _rain_target_intensity: float = 0.0
var _rain_smooth_intensity: float = 0.0
var _last_rain_ext_lin: float = 0.0
var _last_rain_int_lin: float = 0.0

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


func setup(
	owner_node: Node,
	streams: Dictionary,
	is_headless_dummy: bool,
	ext_bus_name: String = "Master",
	cockpit_bus_name: String = "Master"
) -> void:
	_is_headless_dummy = is_headless_dummy
	_ext_bus_name = ext_bus_name
	_cockpit_bus_name = cockpit_bus_name
	_collision_trigger_count = 0
	_wiper_trigger_count = 0
	_wiper_level = 0
	_wiper_phase = 0.0
	_wiper_prev_half = -1
	_rain_target_intensity = 0.0
	_rain_smooth_intensity = 0.0
	_last_rain_ext_lin = 0.0
	_last_rain_int_lin = 0.0

	_horn_players.clear()
	_horn_players["horn_1"] = _make_player(owner_node, "HornAirPlayer", streams.get("horn_air", null) as AudioStream, _ext_bus_name)
	_horn_players["horn_2"] = _make_player(owner_node, "HornNganPlayer", streams.get("horn_ngan", null) as AudioStream, _ext_bus_name)
	_horn_players["horn_3"] = _make_player(owner_node, "HornCityPlayer", streams.get("horn_city", null) as AudioStream, _ext_bus_name)
	_horn_gains = {"horn_1": 0.0, "horn_2": 0.0, "horn_3": 0.0}

	# Rain 3P routes directly to Master (avoid double-LPF); Rain 1P routes to Bus_Cockpit!
	_rain_ext_player = _make_player(owner_node, "RainExteriorPlayer", streams.get("rain_exterior_3p", null) as AudioStream, "Master")
	_rain_int_player = _make_player(owner_node, "RainInteriorPlayer", streams.get("rain_interior_1p", null) as AudioStream, _cockpit_bus_name)

	_sfx_players.clear()
	for key: String in ONE_SHOT_KEYS:
		var target_bus: String = _cockpit_bus_name if COCKPIT_ONE_SHOT_KEYS.has(key) else _ext_bus_name
		_sfx_players[key] = _make_player(owner_node, "Sfx_" + key, streams.get(key, null) as AudioStream, target_bus)


func get_horn_player() -> AudioStreamPlayer:
	return _horn_players.get("horn_1", null) as AudioStreamPlayer

func get_horn_player_by_id(horn_id: String) -> AudioStreamPlayer:
	var nid: String = _normalize_horn_id(horn_id)
	return _horn_players.get(nid, null) as AudioStreamPlayer

func get_sfx_player(stream_key: String) -> AudioStreamPlayer:
	return _sfx_players.get(stream_key, null) as AudioStreamPlayer

func get_rain_exterior_player() -> AudioStreamPlayer: return _rain_ext_player
func get_rain_interior_player() -> AudioStreamPlayer: return _rain_int_player
func get_active_horn_id() -> String: return _active_horn_id
func is_horn_active() -> bool: return _horn_active
func get_collision_trigger_count() -> int: return _collision_trigger_count
func get_wiper_level() -> int: return _wiper_level
func get_wiper_trigger_count() -> int: return _wiper_trigger_count
func get_rain_intensity() -> float: return _rain_target_intensity
func get_last_rain_ext_lin() -> float: return _last_rain_ext_lin
func get_last_rain_int_lin() -> float: return _last_rain_int_lin


func sync_default_horn_from_profile() -> void:
	_active_horn_id = _profile_horn_id()


func apply_volume_mix(engine_vol: float, sfx_vol: float) -> void:
	_engine_volume = clampf(engine_vol, 0.0, 1.0)
	_sfx_volume = clampf(sfx_vol, 0.0, 1.0)
	for hid: String in HORN_IDS:
		var p: AudioStreamPlayer = _horn_players.get(hid, null) as AudioStreamPlayer
		if p != null and is_instance_valid(p):
			p.volume_db = _scaled_lin_to_db(float(_horn_gains.get(hid, 0.0)), _sfx_volume)
	if _rain_ext_player != null and is_instance_valid(_rain_ext_player):
		_rain_ext_player.volume_db = _scaled_lin_to_db(_last_rain_ext_lin, _sfx_volume)
	if _rain_int_player != null and is_instance_valid(_rain_int_player):
		_rain_int_player.volume_db = _scaled_lin_to_db(_last_rain_int_lin, _sfx_volume)


func on_pause_changed(paused_now: bool) -> void:
	if paused_now:
		_horn_active = false
		for hid: String in HORN_IDS:
			_horn_gains[hid] = 0.0
			_stop_player_safe(_horn_players.get(hid, null) as AudioStreamPlayer, false)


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


func on_wipers_changed(wiper_level: int) -> void:
	var clamped: int = clampi(wiper_level, 0, 3)
	if clamped == _wiper_level:
		return
	var was_off: bool = (_wiper_level == 0)
	_wiper_level = clamped
	if _wiper_level == 0:
		_wiper_phase = 0.0
		_wiper_prev_half = -1
	elif was_off:
		_wiper_phase = 0.0
		_wiper_prev_half = -1


func on_weather_changed(weather_id: String, rain_intensity: float) -> void:
	var clean_id: String = weather_id.strip_edges().to_lower()
	var target: float = clampf(rain_intensity, 0.0, 1.0)
	if clean_id == "dry_sunny" or clean_id == "dry":
		target = 0.0
	elif (clean_id == "monsoon_rain" or clean_id == "wet_after_rain" or clean_id == "rain") and target <= 0.01:
		target = 0.75
	_rain_target_intensity = target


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
		play_one_shot("door_pneumatic", -8.0, 0.78 if is_kneeling else 0.90, is_paused)


func on_horn_triggered(horn_id: String, active: bool) -> void:
	var raw: String = horn_id.strip_edges()
	var norm_id: String = _normalize_horn_id(raw)
	if active:
		_active_horn_id = norm_id
		_horn_active = true
	else:
		if raw.is_empty() or norm_id == _active_horn_id:
			_horn_active = false


func on_suspension_bump(impact_intensity: float, is_paused: bool) -> void:
	if _bump_cooldown > 0.0:
		return
	var intensity: float = clampf(impact_intensity, 0.12, 1.0)
	_bump_cooldown = BUMP_COOLDOWN_SEC
	play_one_shot("suspension_thump", linear_to_db(0.18 + 0.56 * intensity), 0.88 + 0.24 * randf(), is_paused)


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
	play_one_shot("collision_impact", linear_to_db(0.25 + 0.72 * k), lerpf(COLLISION_PITCH_MIN, COLLISION_PITCH_MAX, randf()), is_paused)


func update(dt: float, is_paused: bool, cam_1p_blend: float = 1.0) -> void:
	if _bump_cooldown > 0.0:
		_bump_cooldown = maxf(0.0, _bump_cooldown - dt)
	if _luggage_cooldown > 0.0:
		_luggage_cooldown = maxf(0.0, _luggage_cooldown - dt)
	if _collision_cooldown > 0.0:
		_collision_cooldown = maxf(0.0, _collision_cooldown - dt)

	_update_horn_audio(dt)
	_update_wipers_audio(dt, is_paused)
	_update_rain_audio(dt, cam_1p_blend)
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
	chosen.stop()
	chosen.play()


func stop_all(clear_streams: bool = false) -> void:
	for hid: String in HORN_IDS:
		_stop_player_safe(_horn_players.get(hid, null) as AudioStreamPlayer, clear_streams)
	_stop_player_safe(_rain_ext_player, clear_streams)
	_stop_player_safe(_rain_int_player, clear_streams)
	for key: Variant in _sfx_players.keys():
		_stop_player_safe(_sfx_players[key] as AudioStreamPlayer, clear_streams)


func cleanup() -> void:
	stop_all(true)
	for hid: String in HORN_IDS:
		var hp: AudioStreamPlayer = _horn_players.get(hid, null) as AudioStreamPlayer
		if hp != null and is_instance_valid(hp): hp.bus = "Master"
	if _rain_ext_player != null and is_instance_valid(_rain_ext_player): _rain_ext_player.bus = "Master"
	if _rain_int_player != null and is_instance_valid(_rain_int_player): _rain_int_player.bus = "Master"
	for key: Variant in _sfx_players.keys():
		var sp: AudioStreamPlayer = _sfx_players[key] as AudioStreamPlayer
		if sp != null and is_instance_valid(sp): sp.bus = "Master"
	_horn_players.clear()
	_sfx_players.clear()
	_rain_ext_player = null
	_rain_int_player = null


func _make_player(owner_node: Node, node_name: String, stream: AudioStream, bus_name: String) -> AudioStreamPlayer:
	var p: AudioStreamPlayer = AudioStreamPlayer.new()
	p.name = node_name
	p.bus = bus_name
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
		1: return "horn_2"
		2: return "horn_3"
		_: return "horn_1"


func _normalize_horn_id(raw_id: String) -> String:
	var clean: String = raw_id.strip_edges().to_lower()
	if clean.is_empty():
		return _profile_horn_id()
	match clean:
		"horn_2", "2", "melody", "high_melody", "vn_melody", "ngan", "coi_ngan":
			return "horn_2"
		"horn_3", "3", "city", "deep", "deep_dual", "vn_deep", "coi_pho":
			return "horn_3"
		_:
			return "horn_1"


func _update_horn_audio(dt: float) -> void:
	for hid: String in HORN_IDS:
		var p: AudioStreamPlayer = _horn_players.get(hid, null) as AudioStreamPlayer
		if p == null or not is_instance_valid(p) or p.stream == null:
			continue
		var is_this_active: bool = (_horn_active and _active_horn_id == hid)
		var target: float = float(HORN_BASE_GAINS.get(hid, 0.76)) if is_this_active else 0.0
		var rate: float = 34.0 if is_this_active else 20.0
		var cur_g: float = lerpf(float(_horn_gains.get(hid, 0.0)), target, clampf(dt * rate, 0.0, 1.0))
		_horn_gains[hid] = cur_g
		var eff: float = cur_g * _sfx_volume
		if eff > 0.01:
			p.pitch_scale = 1.0
			p.volume_db = linear_to_db(eff)
			if not _is_headless_dummy and not p.playing:
				p.play()
		else:
			p.volume_db = MUTED_DB
			if p.playing:
				p.stop()


func _update_wipers_audio(dt: float, is_paused: bool) -> void:
	if _wiper_level <= 0:
		return
	# Exact phase synchronization with CockpitAnimator._update_wipers() (0.45 / 1.05 / 1.65 Hz)
	var freq: float = 0.45 if _wiper_level == 1 else (1.05 if _wiper_level == 2 else 1.65)
	_wiper_phase = fposmod(_wiper_phase + dt * freq * TAU, TAU)
	var cur_half: int = 0 if _wiper_phase < PI else 1
	if cur_half != _wiper_prev_half:
		_wiper_prev_half = cur_half
		_wiper_trigger_count += 1
		var pitch: float = 0.94 if _wiper_level == 1 else (1.00 if _wiper_level == 2 else 1.12)
		var key: String = "wiper_up" if cur_half == 0 else "wiper_down"
		play_one_shot(key, -4.5, pitch, is_paused)


func _update_rain_audio(dt: float, cam_1p_blend: float) -> void:
	_rain_smooth_intensity = move_toward(_rain_smooth_intensity, _rain_target_intensity, dt * 1.4)
	var b1p: float = clampf(cam_1p_blend, 0.0, 1.0)
	var ext_lin: float = _rain_smooth_intensity * (1.0 - b1p) * 0.56
	var int_lin: float = _rain_smooth_intensity * b1p * 0.70
	_last_rain_ext_lin = ext_lin
	_last_rain_int_lin = int_lin
	_apply_loop_player(_rain_ext_player, ext_lin * _sfx_volume)
	_apply_loop_player(_rain_int_player, int_lin * _sfx_volume)


func _apply_loop_player(p: AudioStreamPlayer, eff_lin: float) -> void:
	if p == null or not is_instance_valid(p) or p.stream == null:
		return
	if eff_lin > MIN_AUDIBLE_LIN:
		p.volume_db = linear_to_db(eff_lin)
		if not _is_headless_dummy and not p.playing:
			p.play()
	else:
		p.volume_db = MUTED_DB
		if p.playing:
			p.stop()


func _update_turn_relay_tick(dt: float, is_paused: bool) -> void:
	if _turn_dir == 0 and not _hazard_on:
		_turn_timer = 0.0
		_turn_tick_phase = false
		return
	_turn_timer -= dt
	if _turn_timer <= 0.0:
		_turn_timer = TURN_TICK_INTERVAL_SEC
		_turn_tick_phase = not _turn_tick_phase
		play_one_shot("turn_tick", -11.0, 1.04 if _turn_tick_phase else 0.90, is_paused)


func _update_low_air_chime(dt: float, is_paused: bool) -> void:
	if _air_pressure_bar >= GameConstants.AIR_PRESSURE_LOW_BAR:
		_low_air_timer = 0.0
		return
	_low_air_timer -= dt
	if _low_air_timer <= 0.0:
		_low_air_timer = LOW_AIR_BEEP_INTERVAL_SEC
		play_one_shot("low_air_beep", -9.0, 1.0, is_paused)
