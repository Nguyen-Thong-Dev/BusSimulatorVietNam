extends Node

# Global Leak-Free Tactile UI Sound Effects Manager (Autoload: UISfx)
# - Runs across BootSplash, MainMenu, 2.5D Garage, SettingsModal, PauseMenu & DrivingHUD
# - Strictly PROCESS_MODE_ALWAYS so UI clicks sound responsive even while Driving is paused
# - Uses dedicated per-SFX AudioStreamPlayers bound ONCE (BUG-V0112-WASAPI-LEAK compliant)
# - Guarded cleanly on headless/Dummy audio drivers and drains completely on _exit_tree()

const AUDIO_DIR: String = "res://assets/audio/"
const UI_SFX_KEYS: Array[String] = [
	"ui_click",
	"ui_toggle",
	"ui_tab",
	"ui_back",
	"ui_confirm",
]

var _streams: Dictionary = {}
var _players: Dictionary = {}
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


func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_CLOSE_REQUEST:
		_stop_all(true)


func _exit_tree() -> void:
	if EventBus != null:
		if EventBus.ui_sfx_requested.is_connected(_on_ui_sfx_requested):
			EventBus.ui_sfx_requested.disconnect(_on_ui_sfx_requested)
		if EventBus.settings_changed.is_connected(_on_settings_changed):
			EventBus.settings_changed.disconnect(_on_settings_changed)
	_stop_all(true)
	_players.clear()
	_streams.clear()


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


func _normalize_key(raw: String) -> String:
	var k: String = raw.strip_edges().to_lower()
	match k:
		"click", "ui_click":
			return "ui_click"
		"toggle", "ui_toggle":
			return "ui_toggle"
		"tab", "ui_tab":
			return "ui_tab"
		"back", "close", "cancel", "ui_back":
			return "ui_back"
		"confirm", "start", "ui_confirm":
			return "ui_confirm"
		_:
			return "ui_click"


func _pitch_for_key(raw: String) -> float:
	match raw.strip_edges().to_lower():
		"tab", "ui_tab":
			return 1.06
		"back", "close", "cancel", "ui_back":
			return 0.94
		"confirm", "start", "ui_confirm":
			return 1.02
		_:
			return 1.0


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


func _create_players() -> void:
	_players.clear()
	for k: String in UI_SFX_KEYS:
		var p: AudioStreamPlayer = AudioStreamPlayer.new()
		p.name = "Player_" + k
		p.bus = "Master"
		p.process_mode = Node.PROCESS_MODE_ALWAYS
		var st: AudioStream = _streams.get(k, null) as AudioStream
		if st != null:
			p.stream = st
		add_child(p)
		_players[k] = p


func _stop_all(clear_streams: bool) -> void:
	for k: Variant in _players.keys():
		var p: AudioStreamPlayer = _players[k] as AudioStreamPlayer
		if p != null and is_instance_valid(p):
			p.stream_paused = false
			p.stop()
			if clear_streams:
				p.stream = null


func _on_ui_sfx_requested(sfx_id: String) -> void:
	play(sfx_id)


func _on_settings_changed() -> void:
	sync_master_bus_volume()
