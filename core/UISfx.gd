extends Node

# Global Leak-Free Tactile UI Sound Effects Manager (Autoload: UISfx)
# - Runs across BootSplash, MainMenu, 2.5D Garage, SettingsModal, PauseMenu & DrivingHUD
# - Strictly PROCESS_MODE_ALWAYS so UI clicks sound responsive even while Driving is paused
# - Uses dedicated per-SFX AudioStreamPlayers bound ONCE (BUG-V0112-WASAPI-LEAK compliant)
# - Guarded cleanly on headless/Dummy audio drivers and drains completely on _exit_tree()

const AUDIO_DIR: String = "res://assets/audio/"
const UI_SFX_KEYS: Array[String] = ["ui_click", "ui_toggle", "ui_tab", "ui_back", "ui_confirm"]
const HORN_PREVIEW_FILES: Array[String] = ["horn_air.ogg", "horn_ngan.ogg", "horn_city.ogg"]
const HORN_PREVIEW_FADE_SEC: float = 0.06

var _streams: Dictionary = {}
var _players: Dictionary = {}
var _horn_streams: Array[AudioStream] = []
var _horn_players: Array[AudioStreamPlayer] = []
var _horn_preview_idx: int = -1
var _horn_preview_remaining: float = 0.0
var _horn_preview_base_gain: float = 0.0
var _last_preview_horn_idx: int = -1
var _is_headless_dummy: bool = false


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	_is_headless_dummy = (
		AudioServer.get_driver_name() == "Dummy"
		or DisplayServer.get_name() == "headless"
	)
	_load_streams()
	_create_players()
	sync_master_bus_volume()
	if EventBus != null:
		if not EventBus.ui_sfx_requested.is_connected(_on_ui_sfx_requested):
			EventBus.ui_sfx_requested.connect(_on_ui_sfx_requested)
		if not EventBus.settings_changed.is_connected(_on_settings_changed):
			EventBus.settings_changed.connect(_on_settings_changed)
	set_process(true)


func _process(delta: float) -> void:
	if _horn_preview_idx < 0:
		return
	_horn_preview_remaining -= clampf(delta, 0.0, 0.05)
	if _horn_preview_remaining <= 0.0:
		stop_horn_preview()
		return
	if not _is_headless_dummy and _horn_preview_idx < _horn_players.size():
		var p: AudioStreamPlayer = _horn_players[_horn_preview_idx]
		if p != null and is_instance_valid(p):
			var fade_t: float = clampf(_horn_preview_remaining / HORN_PREVIEW_FADE_SEC, 0.0, 1.0) if _horn_preview_remaining < HORN_PREVIEW_FADE_SEC else 1.0
			p.volume_db = linear_to_db(maxf(_horn_preview_base_gain * fade_t, 0.0001))


func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_CLOSE_REQUEST:
		_stop_all(true)
	elif what == NOTIFICATION_APPLICATION_PAUSED or what == NOTIFICATION_APPLICATION_FOCUS_OUT:
		stop_horn_preview()


func _exit_tree() -> void:
	if EventBus != null:
		if EventBus.ui_sfx_requested.is_connected(_on_ui_sfx_requested):
			EventBus.ui_sfx_requested.disconnect(_on_ui_sfx_requested)
		if EventBus.settings_changed.is_connected(_on_settings_changed):
			EventBus.settings_changed.disconnect(_on_settings_changed)
	_stop_all(true)
	_players.clear()
	_streams.clear()
	_horn_players.clear()
	_horn_streams.clear()


func sync_master_bus_volume() -> void:
	var master_idx: int = AudioServer.get_bus_index("Master")
	if master_idx < 0:
		return
	var vol: float = clampf(ProfileState.master_volume if ProfileState != null else 0.85, 0.0, 1.0)
	AudioServer.set_bus_mute(master_idx, vol <= 0.001)
	if vol > 0.001:
		AudioServer.set_bus_volume_db(master_idx, linear_to_db(vol))


func play(sfx_id: String = "ui_click") -> void:
	if _is_headless_dummy:
		return
	var master_vol: float = 0.85
	var sfx_vol: float = 0.85
	if ProfileState != null:
		if not ProfileState.ui_sfx_enabled:
			return
		master_vol = clampf(ProfileState.master_volume, 0.0, 1.0)
		sfx_vol = clampf(ProfileState.sfx_volume, 0.0, 1.0)
	# Master bus already applies master_vol globally; scale UI player strictly by sfx_vol (no master_vol^2)
	if master_vol <= 0.005 or sfx_vol <= 0.005:
		return
	var key: String = _normalize_key(sfx_id)
	var p: AudioStreamPlayer = _players.get(key, null) as AudioStreamPlayer
	if p == null or not is_instance_valid(p) or p.stream == null:
		return
	p.stop()
	p.volume_db = linear_to_db(clampf(sfx_vol * 0.65, 0.0001, 1.0))
	p.pitch_scale = _pitch_for_key(sfx_id)
	p.play()


func get_loaded_ui_stream_count() -> int:
	var n: int = 0
	for k: String in UI_SFX_KEYS:
		if _streams.get(k, null) != null:
			n += 1
	return n


func get_loaded_horn_preview_count() -> int:
	var n: int = 0
	for st: AudioStream in _horn_streams:
		if st != null:
			n += 1
	return n


func is_horn_preview_active() -> bool:
	return _horn_preview_idx >= 0 and _horn_preview_remaining > 0.0


func get_last_preview_horn_idx() -> int:
	return _last_preview_horn_idx


func preview_horn(horn_idx: int, duration_sec: float = 0.45) -> void:
	stop_horn_preview()
	var idx: int = clampi(horn_idx, 0, HORN_PREVIEW_FILES.size() - 1)
	_last_preview_horn_idx = idx
	var master_vol: float = clampf(ProfileState.master_volume, 0.0, 1.0) if ProfileState != null else 0.85
	var sfx_vol: float = clampf(ProfileState.sfx_volume, 0.0, 1.0) if ProfileState != null else 0.85
	if master_vol <= 0.005 or sfx_vol <= 0.005:
		return
	if idx < 0 or idx >= _horn_players.size():
		return
	var p: AudioStreamPlayer = _horn_players[idx]
	if p == null or not is_instance_valid(p) or p.stream == null:
		return
	_horn_preview_idx = idx
	_horn_preview_remaining = clampf(duration_sec, 0.10, 1.50)
	_horn_preview_base_gain = clampf(sfx_vol * 0.72, 0.0001, 1.0)
	if not _is_headless_dummy:
		p.volume_db = linear_to_db(_horn_preview_base_gain)
		p.pitch_scale = 1.0
		p.play(0.0)


func stop_horn_preview() -> void:
	_horn_preview_idx = -1
	_horn_preview_remaining = 0.0
	_horn_preview_base_gain = 0.0
	for p: AudioStreamPlayer in _horn_players:
		if p != null and is_instance_valid(p):
			p.stream_paused = false
			p.stop()


func _normalize_key(raw: String) -> String:
	match raw.strip_edges().to_lower():
		"click", "ui_click": return "ui_click"
		"toggle", "ui_toggle": return "ui_toggle"
		"tab", "ui_tab": return "ui_tab"
		"back", "close", "cancel", "ui_back": return "ui_back"
		"confirm", "start", "ui_confirm": return "ui_confirm"
		_: return "ui_click"


func _pitch_for_key(raw: String) -> float:
	match raw.strip_edges().to_lower():
		"tab", "ui_tab": return 1.06
		"back", "close", "cancel", "ui_back": return 0.94
		"confirm", "start", "ui_confirm": return 1.02
		_: return 1.0


func _load_streams() -> void:
	_streams.clear()
	for k: String in UI_SFX_KEYS:
		var path: String = AUDIO_DIR + k + ".wav"
		var st: AudioStream = null
		if ResourceLoader.exists(path):
			st = ResourceLoader.load(path) as AudioStream
		elif FileAccess.file_exists(path):
			st = AudioStreamWAV.load_from_file(path)
		_streams[k] = st
	_horn_streams.clear()
	for fn: String in HORN_PREVIEW_FILES:
		var h_path: String = AUDIO_DIR + fn
		var h_st: AudioStream = null
		if ResourceLoader.exists(h_path):
			h_st = ResourceLoader.load(h_path) as AudioStream
		elif FileAccess.file_exists(h_path):
			h_st = AudioStreamOggVorbis.load_from_file(h_path)
		_horn_streams.append(h_st)


func _make_fixed_player(node_name: String, st: AudioStream) -> AudioStreamPlayer:
	var p: AudioStreamPlayer = AudioStreamPlayer.new()
	p.name = node_name
	p.bus = "Master"
	p.process_mode = Node.PROCESS_MODE_ALWAYS
	if st != null:
		p.stream = st
	add_child(p)
	return p


func _create_players() -> void:
	_players.clear()
	for k: String in UI_SFX_KEYS:
		_players[k] = _make_fixed_player("Player_" + k, _streams.get(k, null) as AudioStream)
	_horn_players.clear()
	for i: int in range(HORN_PREVIEW_FILES.size()):
		var h_st: AudioStream = _horn_streams[i] if i < _horn_streams.size() else null
		_horn_players.append(_make_fixed_player("Player_horn_preview_%d" % i, h_st))


func _stop_all(clear_streams: bool) -> void:
	stop_horn_preview()
	for k: Variant in _players.keys():
		var p: AudioStreamPlayer = _players[k] as AudioStreamPlayer
		if p != null and is_instance_valid(p):
			p.stream_paused = false
			p.stop()
			if clear_streams:
				p.stream = null
	if clear_streams:
		for hp: AudioStreamPlayer in _horn_players:
			if hp != null and is_instance_valid(hp):
				hp.stream = null


func _on_ui_sfx_requested(sfx_id: String) -> void:
	play(sfx_id)


func _on_settings_changed() -> void:
	sync_master_bus_volume()
