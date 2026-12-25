extends Node

# Leak-Free Original Electronic Menu & Garage BGM Manager (Autoload: MenuBgm)
# - Strictly PROCESS_MODE_ALWAYS; plays ONLY in MainMenu / 2.5D Garage (silent on BootSplash & Main)
# - 3 dedicated AudioStreamPlayers bound ONCE on _ready() (BUG-V0112-WASAPI-LEAK compliant)
# - Supports no-repeat shuffle, locked repeat, equal-power crossfade, live preview & OS pause
# - Guarded cleanly on headless/Dummy drivers while updating logical state deterministically for CI

const AUDIO_DIR: String = "res://assets/audio/"
const TRACK_FILES: Array[String] = ["bgm_menu_empire.ogg", "bgm_menu_pulse.ogg", "bgm_menu_terminal.ogg"]
const TRACK_MODES: Array[String] = ["track_1", "track_2", "track_3"]
const MODE_SHUFFLE: String = "shuffle"
const FADE_IN_SEC: float = 0.65
const FADE_OUT_SEC: float = 0.80
const CROSSFADE_SEC: float = 1.50
const PREVIEW_CROSSFADE_SEC: float = 0.45
const DEFAULT_MUSIC_VOLUME: float = 0.55
const MIN_AUDIBLE_LIN: float = 0.005
const STOP_FADE_EPSILON: float = 0.001
const MUTED_DB: float = -80.0
const MIN_TRACK_LENGTH_SEC: float = 2.0
const LOCKED_LOOP_MARGIN_SEC: float = 0.06

var _streams: Array[AudioStream] = []
var _players: Array[AudioStreamPlayer] = []
var _track_weights: Array[float] = [0.0, 0.0, 0.0]
var _is_headless_dummy: bool = false
var _rng: RandomNumberGenerator = RandomNumberGenerator.new()

var _in_menu: bool = false
var _fading_out: bool = false
var _app_paused: bool = false
var _active_idx: int = -1
var _last_played_idx: int = -1
var _music_volume: float = DEFAULT_MUSIC_VOLUME
var _track_mode: String = MODE_SHUFFLE
var _fade_gain: float = 0.0
var _target_fade_gain: float = 0.0
var _fade_duration: float = FADE_IN_SEC

var _crossfade_active: bool = false
var _crossfade_from_idx: int = -1
var _crossfade_to_idx: int = -1
var _crossfade_from_w0: float = 0.0
var _crossfade_to_w0: float = 0.0
var _crossfade_elapsed: float = 0.0
var _crossfade_duration: float = CROSSFADE_SEC

func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	_is_headless_dummy = (AudioServer.get_driver_name() == "Dummy" or DisplayServer.get_name() == "headless")
	_rng.randomize()
	_init_audio_rig()
	_sync_profile_values()
	if EventBus != null and not EventBus.settings_changed.is_connected(sync_from_profile):
		EventBus.settings_changed.connect(sync_from_profile)
	set_process(true)

func _process(delta: float) -> void: step_simulation(clampf(delta, 0.0, 0.1))
func _exit_tree() -> void: _teardown(true)
func stop_immediate() -> void: _in_menu = false; _finish_fade_out_stop()

func _notification(what: int) -> void:
	if what == NOTIFICATION_APPLICATION_PAUSED or what == NOTIFICATION_APPLICATION_FOCUS_OUT: _set_app_paused(true)
	elif what == NOTIFICATION_APPLICATION_RESUMED or what == NOTIFICATION_APPLICATION_FOCUS_IN: _set_app_paused(false)
	elif what == NOTIFICATION_WM_CLOSE_REQUEST: _teardown(true)

func enter_menu() -> void:
	_sync_profile_values()
	if _in_menu and not _fading_out and _active_idx >= 0:
		_target_fade_gain = 1.0
		_fade_duration = FADE_IN_SEC
		if not _app_paused and _music_volume > MIN_AUDIBLE_LIN:
			_play_idx(_active_idx, false)
		_apply_player_volumes()
		return
	_in_menu = true
	_fading_out = false
	var locked_idx: int = TRACK_MODES.find(_track_mode) if _track_mode != MODE_SHUFFLE else -1
	var target_idx: int = locked_idx if (locked_idx >= 0 and locked_idx < TRACK_FILES.size()) else pick_next_shuffle_index(_last_played_idx)
	_fade_gain = 0.0
	_target_fade_gain = 1.0
	_fade_duration = FADE_IN_SEC
	_activate_track(target_idx)

func leave_menu(fade_out_sec: float = FADE_OUT_SEC) -> void:
	_in_menu = false
	_crossfade_active = false; _crossfade_from_idx = -1; _crossfade_to_idx = -1
	if _fade_gain <= STOP_FADE_EPSILON: _finish_fade_out_stop(); return
	var clean_dur: float = maxf(fade_out_sec, 0.05)
	_fade_duration = minf(_fade_duration, clean_dur) if _fading_out else clean_dur
	_fading_out = true
	_target_fade_gain = 0.0

func preview_track_mode(mode: String) -> void:
	_track_mode = _normalize_mode(mode)
	_music_volume = clampf(float(ProfileState.music_volume), 0.0, 1.0) if ProfileState != null else DEFAULT_MUSIC_VOLUME
	if not _in_menu:
		return
	var target_idx: int = pick_next_shuffle_index(_active_idx) if _track_mode == MODE_SHUFFLE else TRACK_MODES.find(_track_mode)
	if target_idx < 0:
		return
	if _active_idx < 0:
		_activate_track(target_idx)
		return
	if target_idx == _active_idx:
		if not _crossfade_active:
			_track_weights.fill(0.0)
			_track_weights[target_idx] = 1.0
			if not _app_paused and _music_volume > MIN_AUDIBLE_LIN:
				_play_idx(target_idx, false)
			_apply_player_volumes()
		return
	_start_crossfade(target_idx, PREVIEW_CROSSFADE_SEC)

func sync_from_profile() -> void:
	_sync_profile_values()
	if _music_volume <= MIN_AUDIBLE_LIN:
		_stop_all_players(false)
		return
	if not _in_menu or _fading_out:
		_apply_player_volumes()
		return
	if _track_mode != MODE_SHUFFLE:
		var locked_idx: int = TRACK_MODES.find(_track_mode)
		if locked_idx >= 0 and locked_idx != _active_idx:
			if _active_idx < 0: _activate_track(locked_idx)
			else: _start_crossfade(locked_idx, PREVIEW_CROSSFADE_SEC)
			return
	if not _app_paused and _active_idx >= 0:
		_play_idx(_active_idx, false)
	_apply_player_volumes()

func step_simulation(dt: float) -> void:
	if dt <= 0.0 or _app_paused:
		return
	if not is_equal_approx(_fade_gain, _target_fade_gain):
		var step: float = dt / maxf(_fade_duration, 0.05)
		_fade_gain = minf(_fade_gain + step, _target_fade_gain) if _fade_gain < _target_fade_gain else maxf(_fade_gain - step, _target_fade_gain)
	if _fading_out and _fade_gain <= STOP_FADE_EPSILON:
		_finish_fade_out_stop()
		return
	if _crossfade_active:
		_step_crossfade(dt)
	if not _is_headless_dummy and _in_menu and not _fading_out and not _crossfade_active and _active_idx >= 0 and _music_volume > MIN_AUDIBLE_LIN:
		_update_track_progression()
	_apply_player_volumes()

# --- Inspection & Test Helper APIs ---
func get_loaded_track_count() -> int:
	var n: int = 0
	for st: AudioStream in _streams:
		if st != null: n += 1
	return n

func get_player_count() -> int:
	var n: int = 0
	for p: AudioStreamPlayer in _players:
		if p != null and is_instance_valid(p): n += 1
	return n

func get_active_track_index() -> int: return _active_idx
func get_active_track_id() -> String: return TRACK_MODES[_active_idx] if (_active_idx >= 0 and _active_idx < TRACK_MODES.size()) else ""
func get_track_mode() -> String: return _track_mode
func is_in_menu() -> bool: return _in_menu
func is_fading_out() -> bool: return _fading_out
func get_fade_gain() -> float: return _fade_gain
func get_player_weight(idx: int) -> float: return _track_weights[idx] if (idx >= 0 and idx < _track_weights.size()) else 0.0
func get_effective_music_gain() -> float:
	if _app_paused or _music_volume <= MIN_AUDIBLE_LIN: return 0.0
	return clampf(_music_volume * _fade_gain, 0.0, 1.0)

func pick_next_shuffle_index(exclude_idx: int) -> int:
	var count: int = TRACK_FILES.size()
	if count <= 1: return 0 if count == 1 else -1
	var candidates: Array[int] = []
	for i: int in range(count):
		if i != exclude_idx: candidates.append(i)
	return candidates[_rng.randi_range(0, candidates.size() - 1)] if not candidates.is_empty() else 0

# --- Internal Audio & State Helpers ---
func _init_audio_rig() -> void:
	_streams.clear()
	_players.clear()
	for i: int in range(TRACK_FILES.size()):
		var path: String = AUDIO_DIR + TRACK_FILES[i]
		var loaded: AudioStream = null
		if ResourceLoader.exists(path):
			var res: Resource = ResourceLoader.load(path)
			if res is AudioStream: loaded = res as AudioStream
		if loaded == null and FileAccess.file_exists(path):
			loaded = AudioStreamOggVorbis.load_from_file(path)
		if loaded is AudioStreamOggVorbis and (loaded as AudioStreamOggVorbis).loop:
			var ogg: AudioStreamOggVorbis = (loaded as AudioStreamOggVorbis).duplicate() as AudioStreamOggVorbis
			ogg.loop = false
			loaded = ogg
		_streams.append(loaded)
		var p: AudioStreamPlayer = AudioStreamPlayer.new()
		p.name = "Player_bgm_%d" % i
		p.bus = "Master"
		p.process_mode = Node.PROCESS_MODE_ALWAYS
		p.volume_db = MUTED_DB
		if loaded != null:
			p.stream = loaded
		add_child(p)
		_players.append(p)

func _activate_track(target_idx: int) -> void:
	_stop_all_players(false)
	_track_weights.fill(0.0)
	_crossfade_active = false; _crossfade_from_idx = -1; _crossfade_to_idx = -1
	_active_idx = target_idx
	if target_idx >= 0 and target_idx < _track_weights.size():
		_last_played_idx = target_idx
		_track_weights[target_idx] = 1.0
	_apply_player_volumes()
	if target_idx >= 0 and not _app_paused and _music_volume > MIN_AUDIBLE_LIN:
		_play_idx(target_idx, true)

func _start_crossfade(to_idx: int, duration_sec: float) -> void:
	if to_idx < 0 or to_idx >= TRACK_FILES.size(): return
	var from_idx: int = _active_idx
	for i: int in range(_players.size()):
		if i != from_idx and i != to_idx:
			_track_weights[i] = 0.0
			var po: AudioStreamPlayer = _player_at(i)
			if po != null: po.stream_paused = false; po.stop(); po.volume_db = MUTED_DB
	_crossfade_from_idx = from_idx
	_crossfade_to_idx = to_idx
	_crossfade_from_w0 = clampf(_track_weights[from_idx], 0.0, 1.0) if from_idx >= 0 else 0.0
	_crossfade_to_w0 = clampf(_track_weights[to_idx], 0.0, 1.0)
	_crossfade_elapsed = 0.0
	_crossfade_duration = maxf(duration_sec, 0.05)
	_crossfade_active = true
	_active_idx = to_idx
	_last_played_idx = to_idx
	_apply_player_volumes()
	if not _app_paused and _music_volume > MIN_AUDIBLE_LIN:
		var p_to: AudioStreamPlayer = _player_at(to_idx)
		if _crossfade_to_w0 <= 0.001 or p_to == null or not p_to.playing or p_to.stream_paused:
			_play_idx(to_idx, true)

func _step_crossfade(dt: float) -> void:
	_crossfade_elapsed += dt
	var t: float = clampf(_crossfade_elapsed / maxf(_crossfade_duration, 0.05), 0.0, 1.0)
	if _crossfade_from_idx >= 0 and _crossfade_from_idx < _track_weights.size():
		_track_weights[_crossfade_from_idx] = _crossfade_from_w0 * cos(t * PI * 0.5)
	if _crossfade_to_idx >= 0 and _crossfade_to_idx < _track_weights.size():
		_track_weights[_crossfade_to_idx] = lerpf(_crossfade_to_w0, 1.0, sin(t * PI * 0.5))
	if t >= 1.0:
		if _crossfade_from_idx >= 0 and _crossfade_from_idx < _track_weights.size() and _crossfade_from_idx != _crossfade_to_idx:
			_track_weights[_crossfade_from_idx] = 0.0
			var pf: AudioStreamPlayer = _player_at(_crossfade_from_idx)
			if pf != null: pf.stream_paused = false; pf.stop(); pf.volume_db = MUTED_DB
		if _crossfade_to_idx >= 0 and _crossfade_to_idx < _track_weights.size():
			_track_weights[_crossfade_to_idx] = 1.0
		_crossfade_active = false; _crossfade_from_idx = -1; _crossfade_to_idx = -1

func _update_track_progression() -> void:
	var p: AudioStreamPlayer = _player_at(_active_idx)
	if p == null or p.stream == null or p.stream_paused: return
	var track_len: float = p.stream.get_length()
	if track_len <= MIN_TRACK_LENGTH_SEC: return
	var is_playing: bool = p.playing
	var remaining: float = maxf(track_len - p.get_playback_position(), 0.0) if is_playing else 0.0
	if _track_mode == MODE_SHUFFLE:
		if (not is_playing) or remaining <= CROSSFADE_SEC:
			var next_idx: int = pick_next_shuffle_index(_active_idx)
			if next_idx >= 0 and next_idx != _active_idx:
				_start_crossfade(next_idx, CROSSFADE_SEC)
	elif (not is_playing) or remaining <= LOCKED_LOOP_MARGIN_SEC:
		_apply_player_volumes()
		p.play(0.0)

func _finish_fade_out_stop() -> void:
	_fading_out = false; _fade_gain = 0.0; _target_fade_gain = 0.0; _active_idx = -1
	_crossfade_active = false; _crossfade_from_idx = -1; _crossfade_to_idx = -1
	_track_weights.fill(0.0)
	_stop_all_players(false)

func _player_at(idx: int) -> AudioStreamPlayer:
	if idx < 0 or idx >= _players.size(): return null
	var p: AudioStreamPlayer = _players[idx]
	return p if (p != null and is_instance_valid(p)) else null

func _play_idx(idx: int, restart: bool) -> void:
	if _is_headless_dummy: return
	var p: AudioStreamPlayer = _player_at(idx)
	if p == null or p.stream == null: return
	if restart: p.stream_paused = false; p.play(0.0)
	elif p.stream_paused: p.stream_paused = false
	elif not p.playing: _apply_player_volumes(); p.play(0.0)

func _stop_all_players(clear_streams: bool) -> void:
	for p: AudioStreamPlayer in _players:
		if p != null and is_instance_valid(p):
			p.stream_paused = false; p.stop(); p.volume_db = MUTED_DB
			if clear_streams: p.stream = null

func _apply_player_volumes() -> void:
	if _is_headless_dummy: return
	var base_gain: float = get_effective_music_gain()
	for i: int in range(_players.size()):
		var p: AudioStreamPlayer = _player_at(i)
		if p == null: continue
		var lin: float = base_gain * clampf(_track_weights[i] if i < _track_weights.size() else 0.0, 0.0, 1.0)
		p.volume_db = linear_to_db(clampf(lin, 0.0001, 1.0)) if lin > 0.0005 else MUTED_DB

func _set_app_paused(paused: bool) -> void:
	if _app_paused == paused: return
	_app_paused = paused
	if _app_paused:
		for p: AudioStreamPlayer in _players:
			if p != null and is_instance_valid(p) and p.playing: p.stream_paused = true
		return
	if not _in_menu:
		_finish_fade_out_stop()
		return
	var can_resume: bool = not _is_headless_dummy and not _fading_out and _music_volume > MIN_AUDIBLE_LIN
	for i: int in range(_players.size()):
		var p: AudioStreamPlayer = _player_at(i)
		if p == null: continue
		if can_resume and i < _track_weights.size() and _track_weights[i] > 0.001:
			if p.stream_paused: p.stream_paused = false
			elif i == _active_idx and not p.playing: p.play(0.0)
		else:
			p.stream_paused = false
	_apply_player_volumes()

func _sync_profile_values() -> void:
	_music_volume = clampf(float(ProfileState.music_volume), 0.0, 1.0) if ProfileState != null else DEFAULT_MUSIC_VOLUME
	_track_mode = _normalize_mode(str(ProfileState.music_track_mode)) if ProfileState != null else MODE_SHUFFLE

func _normalize_mode(raw: String) -> String:
	var clean: String = raw.strip_edges().to_lower()
	return clean if clean in TRACK_MODES else MODE_SHUFFLE

func _teardown(clear_streams: bool) -> void:
	set_process(false)
	if EventBus != null and EventBus.settings_changed.is_connected(sync_from_profile):
		EventBus.settings_changed.disconnect(sync_from_profile)
	_in_menu = false; _app_paused = false
	_finish_fade_out_stop()
	_stop_all_players(clear_streams)
	if clear_streams: _players.clear(); _streams.clear()
