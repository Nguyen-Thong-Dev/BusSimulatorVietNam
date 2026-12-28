extends RefCounted

# Driving Scene Modal, Pause, Photo Mode, Full Route Map, Lifecycle & Return-to-Garage
# Coordinator Submodule for scenes/Main.gd (v0.2.15 -- ADR-0007 + ADR-0008 Rev 6.4)

const MAIN_MENU_SCENE_PATH: String = "res://scenes/MainMenu.tscn"

var _main: Node = null
var _bus_controller: Node = null
var _driving_hud: Control = null
var _telemetry_overlay: Control = null
var _settings_modal: Control = null
var _pause_menu: Control = null
var _photo_mode: Control = null
var _full_route_map: Control = null
var _returning_to_garage: bool = false


func bind_context(
	main_node: Node,
	bus_controller: Node,
	driving_hud: Control,
	telemetry_overlay: Control,
	settings_modal: Control,
	pause_menu: Control,
	photo_mode: Control,
	full_route_map: Control
) -> void:
	_main = main_node
	_bus_controller = bus_controller
	_driving_hud = driving_hud
	_telemetry_overlay = telemetry_overlay
	_settings_modal = settings_modal
	_pause_menu = pause_menu
	_photo_mode = photo_mode
	_full_route_map = full_route_map
	_returning_to_garage = false


func cleanup() -> void:
	_returning_to_garage = false
	_main = null
	_bus_controller = null
	_driving_hud = null
	_telemetry_overlay = null
	_settings_modal = null
	_pause_menu = null
	_photo_mode = null
	_full_route_map = null


func _is_modal_open(modal: Control) -> bool:
	return modal != null and is_instance_valid(modal) and bool(modal.call("is_open"))


func _zero_bus_inputs() -> void:
	if _bus_controller != null and is_instance_valid(_bus_controller):
		_bus_controller.call("set_control_inputs", 0.0, 0.0, 0.0)


func _persist_bus_state(save_to_disk: bool) -> void:
	if _bus_controller != null and is_instance_valid(_bus_controller):
		_bus_controller.call("sync_state_to_profile", save_to_disk)


func _get_trip_summary() -> Dictionary:
	if _main != null and is_instance_valid(_main) and _main.has_method("get_trip_summary"):
		return _main.call("get_trip_summary") as Dictionary
	return {}


func sync_hud_visibility_for_modals() -> void:
	var any_modal_open: bool = (
		_is_modal_open(_settings_modal)
		or _is_modal_open(_pause_menu)
		or _is_modal_open(_photo_mode)
		or _is_modal_open(_full_route_map)
	)
	if _driving_hud != null and is_instance_valid(_driving_hud):
		_driving_hud.call("set_hud_visible_for_modal", not any_modal_open)
	if _telemetry_overlay != null and is_instance_valid(_telemetry_overlay):
		_telemetry_overlay.call("set_hud_visible_for_modal", not any_modal_open)


func close_all_modals_for_restart() -> void:
	if _is_modal_open(_photo_mode):
		_photo_mode.call("close_photo_mode", false)
	if _full_route_map != null and is_instance_valid(_full_route_map):
		if bool(_full_route_map.call("is_open")):
			_full_route_map.call("close_map")
		_full_route_map.call("clear_waypoint")
	if _is_modal_open(_pause_menu):
		_pause_menu.call("close_pause")
	if _main != null and is_instance_valid(_main) and _main.is_inside_tree() and _main.get_tree() != null:
		_main.get_tree().paused = false


func on_request_pause_toggle() -> void:
	if _is_modal_open(_photo_mode):
		if bool(_photo_mode.call("is_ui_hidden")):
			_photo_mode.call("set_ui_hidden", false)
		else:
			_photo_mode.call("close_photo_mode", true)
		return
	if _is_modal_open(_full_route_map):
		_full_route_map.call("close_map")
		return
	if _is_modal_open(_settings_modal):
		if bool(_settings_modal.call("is_submodal_open")):
			_settings_modal.call("close_top_submodal")
		else:
			_settings_modal.call("close_modal")
		return
	if _pause_menu != null and is_instance_valid(_pause_menu):
		if not bool(_pause_menu.call("is_open")):
			_zero_bus_inputs()
			_pause_menu.call("set_trip_summary", _get_trip_summary())
		_pause_menu.call("toggle_pause")
		return
	if _settings_modal != null and is_instance_valid(_settings_modal):
		if not bool(_settings_modal.call("is_open")):
			_zero_bus_inputs()
		_settings_modal.call("toggle_modal")


func on_pause_visibility_changed(is_open: bool) -> void:
	if is_open:
		_zero_bus_inputs()
		if _pause_menu != null and is_instance_valid(_pause_menu):
			_pause_menu.call("set_trip_summary", _get_trip_summary())
		_persist_bus_state(true)
	sync_hud_visibility_for_modals()


func open_photo_mode() -> void:
	if _photo_mode == null or not is_instance_valid(_photo_mode):
		return
	_zero_bus_inputs()
	if _pause_menu != null and is_instance_valid(_pause_menu):
		_pause_menu.visible = false
	if _is_modal_open(_full_route_map):
		_full_route_map.call("close_map")
	_photo_mode.call("open_photo_mode")
	sync_hud_visibility_for_modals()


func on_photo_mode_closed(return_to_pause: bool) -> void:
	if return_to_pause and _pause_menu != null and is_instance_valid(_pause_menu):
		_pause_menu.call("set_trip_summary", _get_trip_summary())
		_pause_menu.call("open_pause")
	else:
		sync_hud_visibility_for_modals()


func open_full_route_map(emit_bus: bool = true) -> void:
	if _full_route_map == null or not is_instance_valid(_full_route_map) or bool(_full_route_map.call("is_open")):
		return
	if _is_modal_open(_photo_mode) or _is_modal_open(_pause_menu) or _is_modal_open(_settings_modal):
		return
	_zero_bus_inputs()
	_full_route_map.call("open_map", emit_bus)
	sync_hud_visibility_for_modals()


func on_event_full_route_map_toggled(should_open: bool) -> void:
	if should_open:
		if _full_route_map != null and is_instance_valid(_full_route_map) and not bool(_full_route_map.call("is_open")):
			open_full_route_map(false)
	elif _is_modal_open(_full_route_map):
		_full_route_map.call("close_map", false)


func on_full_map_visibility_changed(is_open: bool) -> void:
	if is_open:
		_zero_bus_inputs()
	sync_hud_visibility_for_modals()


func on_pause_open_settings() -> void:
	if _pause_menu != null and is_instance_valid(_pause_menu):
		_pause_menu.visible = false
	if _settings_modal != null and is_instance_valid(_settings_modal):
		_settings_modal.call("set_in_game_mode", true)
		_settings_modal.call("open_modal")


func on_settings_modal_visibility_changed(is_open: bool) -> void:
	if is_open:
		_zero_bus_inputs()
	sync_hud_visibility_for_modals()


func on_app_lifecycle_background() -> void:
	if _returning_to_garage:
		return
	_zero_bus_inputs()
	_persist_bus_state(true)
	var any_open: bool = (
		_is_modal_open(_settings_modal)
		or _is_modal_open(_pause_menu)
		or _is_modal_open(_photo_mode)
		or _is_modal_open(_full_route_map)
	)
	if not any_open and _pause_menu != null and is_instance_valid(_pause_menu):
		_pause_menu.call("set_trip_summary", _get_trip_summary())
		_pause_menu.call("open_pause")


func on_android_back_pressed() -> void:
	if _is_modal_open(_photo_mode):
		if bool(_photo_mode.call("is_ui_hidden")):
			_photo_mode.call("set_ui_hidden", false)
		else:
			_photo_mode.call("close_photo_mode", true)
		return
	if _is_modal_open(_full_route_map):
		_full_route_map.call("close_map")
		return
	if _driving_hud != null and is_instance_valid(_driving_hud) and bool(_driving_hud.call("is_seat_mirror_panel_open")):
		_driving_hud.call("close_seat_mirror_panel")
		return
	on_request_pause_toggle()


func on_return_to_garage() -> void:
	if _returning_to_garage:
		return
	_returning_to_garage = true
	_zero_bus_inputs()
	_persist_bus_state(true)
	if _pause_menu != null and is_instance_valid(_pause_menu):
		_pause_menu.visible = false
	if _settings_modal != null and is_instance_valid(_settings_modal):
		_settings_modal.visible = false
	var tree: SceneTree = _main.get_tree() if (_main != null and is_instance_valid(_main) and _main.is_inside_tree()) else null
	if tree == null:
		_returning_to_garage = false
		return
	tree.paused = false
	BootSplash.launch_scene_transition(tree, MAIN_MENU_SCENE_PATH, "boot_return_garage")
