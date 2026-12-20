extends Node

# Player Career, Fleet, Livery & Settings Persistence (Autoload: ProfileState)

const SAVE_VERSION: int = 1

var balance_vnd: int = 25000000
var owned_buses: Array[String] = ["vn_sleeper_40"]
var active_bus_id: String = "vn_sleeper_40"
var active_livery_path: String = ""
var steering_mode: int = 0
var graphics_quality: String = "high"
var target_fps: int = 60


func _ready() -> void:
	load_profile()


func load_profile() -> void:
	if not FileAccess.file_exists(GameConstants.SAVE_FILE_PATH):
		return
	var f: FileAccess = FileAccess.open(GameConstants.SAVE_FILE_PATH, FileAccess.READ)
	if f == null:
		return
	var parsed: Variant = JSON.parse_string(f.get_as_text())
	f.close()
	if not (parsed is Dictionary):
		return
	var d: Dictionary = parsed as Dictionary
	balance_vnd = int(d.get("balance_vnd", balance_vnd))
	active_bus_id = str(d.get("active_bus_id", active_bus_id))
	active_livery_path = str(d.get("active_livery_path", ""))
	steering_mode = int(d.get("steering_mode", steering_mode))
	graphics_quality = str(d.get("graphics_quality", graphics_quality))
	target_fps = int(d.get("target_fps", target_fps))


func save_profile() -> bool:
	var f: FileAccess = FileAccess.open(GameConstants.SAVE_FILE_PATH, FileAccess.WRITE)
	if f == null:
		return false
	var payload: Dictionary = {
		"save_version": SAVE_VERSION,
		"balance_vnd": balance_vnd,
		"owned_buses": owned_buses,
		"active_bus_id": active_bus_id,
		"active_livery_path": active_livery_path,
		"steering_mode": steering_mode,
		"graphics_quality": graphics_quality,
		"target_fps": target_fps,
	}
	f.store_string(JSON.stringify(payload, "\t"))
	f.close()
	return true
