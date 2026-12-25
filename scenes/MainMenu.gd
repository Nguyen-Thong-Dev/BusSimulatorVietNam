class_name MainMenu
extends Control

# Commercial Sculpted 2.5D Hybrid Garage Main Menu Thin Facade (v0.1.25 — ADR-0007)
# Orchestrates 7 RefCounted submodules under ui/menu/ wired to DataCatalog & DLCManager.

const _MenuTopBarScript := preload("res://ui/menu/MenuTopBar.gd")
const _MenuSidebarScript := preload("res://ui/menu/MenuSidebar.gd")
const _Garage3DTurntableScript := preload("res://ui/menu/Garage3DTurntable.gd")
const _GarageCustomizeDrawerScript := preload("res://ui/menu/GarageCustomizeDrawer.gd")
const _FreeDrivePickerScript := preload("res://ui/menu/FreeDrivePickerDialog.gd")
const _DlcDialogScript := preload("res://ui/menu/DlcManagerDialog.gd")
const _MenuSoonDialogsScript := preload("res://ui/menu/MenuSoonDialogs.gd")

# Test-inspected private members preserved directly on MainMenu (Wave 4 UI overhaul audit)
var _btn_free_mode: Button = null
var _btn_garage: Button = null
var _btn_lang: Button = null
var _btn_settings: Button = null

var _chrome_root: Control = null
var _skin_batcher: _MenuTopBarScript.SkinBatchLayer = null
var _settings_modal: SettingsModal = null
var _styles: Dictionary = {}
var _turntable: _Garage3DTurntableScript = null
var _top_bar_ui: _MenuTopBarScript = null
var _sidebar_ui: _MenuSidebarScript = null
var _garage_drawer: _GarageCustomizeDrawerScript = null
var _free_picker: _FreeDrivePickerScript = null
var _dlc_dialog: _DlcDialogScript = null
var _soon_dialogs: _MenuSoonDialogsScript = null

var _in_garage_mode: bool = false
var _signals_connected: bool = false
var _last_viewport_size: Vector2 = Vector2.ZERO
var _safe_left: float = 0.0
var _safe_right: float = 0.0
var _safe_top: float = 0.0
var _safe_bottom: float = 0.0

func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	if is_inside_tree() and get_tree() != null:
		get_tree().paused = false

	_styles = _MenuTopBarScript.create_shared_styles()
	var bus_spec: Dictionary = get_active_bus_spec()

	_turntable = _Garage3DTurntableScript.new()
	_turntable.build(self, bus_spec)

	_chrome_root = Control.new()
	_chrome_root.name = "UIChrome"
	_chrome_root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_chrome_root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_chrome_root)

	_skin_batcher = _MenuTopBarScript.SkinBatchLayer.new()
	_skin_batcher.name = "SkinBatchLayer"
	_skin_batcher.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_chrome_root.add_child(_skin_batcher)

	_top_bar_ui = _MenuTopBarScript.new()
	_top_bar_ui.build(_chrome_root, _skin_batcher, _styles, {
		"rename": _on_open_rename_pressed,
		"open_dlc": open_dlc_manager,
		"soon": _on_open_soon_pressed,
		"settings": _on_open_settings_pressed,
		"quit": _on_quit_pressed,
	})
	_btn_lang = _top_bar_ui.btn_lang
	_btn_settings = _top_bar_ui.btn_settings

	_sidebar_ui = _MenuSidebarScript.new()
	_sidebar_ui.build(_chrome_root, _skin_batcher, _styles, {
		"free_mode": open_free_launch_dialog,
		"enter_garage": _on_toggle_garage_pressed.bind(true),
		"soon": _on_open_soon_pressed,
	})
	_btn_free_mode = _sidebar_ui.btn_free_mode
	_btn_garage = _sidebar_ui.btn_garage

	_garage_drawer = _GarageCustomizeDrawerScript.new()
	_garage_drawer.build(_chrome_root, _skin_batcher, _styles, {
		"exit_garage": _on_toggle_garage_pressed.bind(false),
		"select_livery": _on_garage_livery_selected,
		"cycle_bus": _on_garage_cycle_bus,
		"inspect": _on_garage_inspect_action,
		"drive_now": _on_garage_drive_now_pressed,
		"toast": _show_toast,
	})

	_free_picker = _FreeDrivePickerScript.new()
	_free_picker.build(self, _styles, {
		"cancel_drag": _cancel_active_drag,
		"toast": _show_toast,
	})

	_dlc_dialog = _DlcDialogScript.new()
	_dlc_dialog.build(self, _styles, {
		"cancel_drag": _cancel_active_drag,
		"toast": _show_toast,
	})

	_soon_dialogs = _MenuSoonDialogsScript.new()
	_soon_dialogs.build(self, _styles, {
		"cancel_drag": _cancel_active_drag,
		"profile_updated": _refresh_all_ui,
	})

	_settings_modal = SettingsModal.new()
	_settings_modal.name = "SettingsModal"
	add_child(_settings_modal)
	_settings_modal.set_in_game_mode(false)

	_toggle_eventbus_signals(true)
	_garage_drawer.apply_initial_livery(bus_spec, _turntable)
	_free_picker.sync_from_profile()
	_apply_safe_area_layout()
	_apply_localized_texts()
	_refresh_all_ui()
	set_process(true)
	if MenuBgm != null:
		MenuBgm.enter_menu()

func _exit_tree() -> void:
	if MenuBgm != null:
		MenuBgm.leave_menu(0.80)
	set_process(false)
	_toggle_eventbus_signals(false)
	for sub: RefCounted in [_soon_dialogs, _dlc_dialog, _free_picker, _garage_drawer, _sidebar_ui, _top_bar_ui, _turntable]:
		if sub != null: sub.call("cleanup")
	if _skin_batcher != null and is_instance_valid(_skin_batcher): _skin_batcher.clear_all()
	_skin_batcher = null; _soon_dialogs = null; _dlc_dialog = null; _free_picker = null
	_garage_drawer = null; _sidebar_ui = null; _top_bar_ui = null; _turntable = null
	_btn_free_mode = null; _btn_garage = null; _btn_lang = null; _btn_settings = null
	_settings_modal = null; _chrome_root = null; _styles.clear()

func _process(delta: float) -> void:
	var dt: float = clampf(delta, 0.001, 0.05)
	if get_viewport_rect().size.distance_squared_to(_last_viewport_size) > 4.0:
		_apply_safe_area_layout()
	if _turntable != null:
		_turntable.tick(dt, _last_viewport_size, _safe_top)
	if _soon_dialogs != null:
		_soon_dialogs.tick(dt)

func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_GO_BACK_REQUEST:
		_handle_back_navigation(true)

func _handle_back_navigation(allow_quit_at_root: bool = false) -> bool:
	if _settings_modal != null and _settings_modal.is_open():
		if _settings_modal.is_submodal_open(): _settings_modal.close_top_submodal()
		else: _settings_modal.close_modal()
		return true
	if _dlc_dialog != null and _dlc_dialog.is_open():
		_dlc_dialog.close(); return true
	if _free_picker != null and _free_picker.is_open():
		_free_picker.close(); return true
	if _soon_dialogs != null and _soon_dialogs.is_rename_open():
		_soon_dialogs.close_rename(); return true
	if _soon_dialogs != null and _soon_dialogs.is_soon_open():
		_soon_dialogs.close_soon(); return true
	if _in_garage_mode:
		_set_garage_mode(false); return true
	if allow_quit_at_root:
		_on_quit_pressed(); return true
	return false

func _unhandled_input(event: InputEvent) -> void:
	if not (event is InputEventKey):
		return
	var kev: InputEventKey = event as InputEventKey
	if not kev.pressed or kev.echo or kev.keycode != KEY_ESCAPE:
		return
	if _handle_back_navigation(false):
		get_viewport().set_input_as_handled()

# --- Frozen Public Inspection & Navigation APIs ---
func is_in_garage_mode() -> bool: return _in_garage_mode
func get_turntable_yaw_deg() -> float: return _turntable.turntable_yaw_deg if _turntable != null else 0.0
func get_cabin_multimesh_stats() -> Dictionary: return _turntable.cabin_multimesh_stats.duplicate() if _turntable != null else {}
func get_showcase_viewport() -> SubViewport: return _turntable.sub_viewport if _turntable != null else null
func get_settings_modal() -> SettingsModal: return _settings_modal
func get_dlc_manager_dialog() -> RefCounted: return _dlc_dialog
func enter_garage_mode() -> void: _set_garage_mode(true)
func exit_garage_mode() -> void: _set_garage_mode(false)
func open_free_launch_dialog() -> void:
	if _free_picker != null: _free_picker.open()
func open_dlc_manager() -> void:
	if _dlc_dialog != null: _dlc_dialog.open()

func get_active_bus_spec() -> Dictionary:
	if DataCatalog == null:
		return {}
	if ProfileState != null and not ProfileState.active_bus_id.strip_edges().is_empty():
		var by_id: Dictionary = DataCatalog.get_bus_by_id(ProfileState.active_bus_id)
		if not by_id.is_empty():
			return by_id
	return DataCatalog.get_default_bus()

# --- Safe-Area Layout (BUG-V0116-P1-02 Guarded) & Live Sync ---
func _apply_safe_area_layout() -> void:
	var vp_sz: Vector2 = get_viewport_rect().size
	if vp_sz.x <= 1.0 or vp_sz.y <= 1.0:
		vp_sz = Vector2(1280.0, 720.0)
	_last_viewport_size = vp_sz

	_safe_left = 0.0
	_safe_right = 0.0
	_safe_top = 0.0
	_safe_bottom = 0.0
	if OS.has_feature("mobile") and DisplayServer.get_name() != "headless":
		var win_sz: Vector2i = DisplayServer.window_get_size()
		var safe: Rect2i = DisplayServer.get_display_safe_area()
		if win_sz.x > 0 and win_sz.y > 0 and safe.size.x > 0 and safe.size.y > 0:
			var sx: float = vp_sz.x / float(win_sz.x)
			var sy: float = vp_sz.y / float(win_sz.y)
			_safe_left = clampf(float(safe.position.x) * sx, 0.0, 64.0)
			_safe_top = clampf(float(safe.position.y) * sy, 0.0, 32.0)
			_safe_right = clampf(float(maxi(win_sz.x - (safe.position.x + safe.size.x), 0)) * sx, 0.0, 64.0)
			_safe_bottom = clampf(float(maxi(win_sz.y - (safe.position.y + safe.size.y), 0)) * sy, 0.0, 32.0)

	if _top_bar_ui != null:
		_top_bar_ui.apply_layout(vp_sz, _safe_left, _safe_right, _safe_top)
	if _sidebar_ui != null:
		_sidebar_ui.apply_layout(vp_sz, _safe_left, _safe_right, _safe_top, _safe_bottom, _in_garage_mode)
	if _garage_drawer != null:
		_garage_drawer.apply_layout(vp_sz, _safe_left, _safe_right, _safe_top, _safe_bottom)
	if _free_picker != null: _free_picker.apply_layout(vp_sz)
	if _dlc_dialog != null: _dlc_dialog.apply_layout(vp_sz)
	if _soon_dialogs != null: _soon_dialogs.apply_layout(vp_sz, _safe_bottom)
	if _turntable != null:
		_turntable.update_camera_framing(vp_sz)
		_turntable.apply_backdrop_parallax(vp_sz, _safe_top)
	if _skin_batcher != null:
		_skin_batcher.call_deferred("queue_redraw")

func _toggle_eventbus_signals(do_connect: bool) -> void:
	if EventBus == null or _signals_connected == do_connect:
		return
	for pair: Array in [
		[EventBus.settings_changed, _on_global_settings_changed],
		[EventBus.language_changed, _on_language_changed],
		[EventBus.player_profile_updated, _refresh_all_ui],
		[EventBus.content_registry_reloaded, _on_content_registry_reloaded],
	]:
		var sig: Signal = pair[0] as Signal
		var cb: Callable = pair[1] as Callable
		if do_connect and not sig.is_connected(cb):
			sig.connect(cb)
		elif not do_connect and sig.is_connected(cb):
			sig.disconnect(cb)
	_signals_connected = do_connect

func _on_global_settings_changed() -> void:
	var bus_spec: Dictionary = get_active_bus_spec()
	if _turntable != null:
		_turntable.apply_viewport_quality()
		_turntable.load_bus_spec(bus_spec)
	if ProfileState != null and _garage_drawer != null:
		_garage_drawer.apply_livery_path(ProfileState.active_livery_path, bus_spec, _turntable)
	_refresh_all_ui()

func _on_language_changed(_lang_code: String) -> void:
	_apply_localized_texts()
	_refresh_all_ui()

func _on_content_registry_reloaded() -> void:
	var bus_spec: Dictionary = get_active_bus_spec()
	if _turntable != null:
		_turntable.load_bus_spec(bus_spec)
	if _garage_drawer != null:
		_garage_drawer.apply_initial_livery(bus_spec, _turntable)
	if _free_picker != null: _free_picker.refresh_routes_from_catalog()
	if _dlc_dialog != null: _dlc_dialog.refresh_packs()
	_refresh_all_ui()

func _apply_localized_texts() -> void:
	var lang: String = Localization.get_language() if Localization != null else "vi"
	if _top_bar_ui != null: _top_bar_ui.apply_localized_texts(lang)
	if _sidebar_ui != null: _sidebar_ui.apply_localized_texts()
	if _garage_drawer != null: _garage_drawer.apply_localized_texts()
	if _free_picker != null: _free_picker.apply_localized_texts()
	if _dlc_dialog != null: _dlc_dialog.apply_localized_texts()
	if _soon_dialogs != null: _soon_dialogs.apply_localized_texts()
	if _skin_batcher != null: _skin_batcher.call_deferred("queue_redraw")

func _refresh_all_ui() -> void:
	var pname: String = ProfileState.player_name if ProfileState != null else ProfileState.DEFAULT_PLAYER_NAME
	var vnd: int = ProfileState.balance_vnd if ProfileState != null else ProfileState.DEFAULT_BALANCE_VND
	if _top_bar_ui != null:
		_top_bar_ui.refresh_profile(pname, vnd)
	var bus_spec: Dictionary = get_active_bus_spec()
	var load_line: String = _MenuSidebarScript.format_load_summary(bus_spec)
	if _sidebar_ui != null:
		_sidebar_ui.refresh_vehicle_card(bus_spec, load_line)
	if _garage_drawer != null and _turntable != null:
		_garage_drawer.refresh_ui(bus_spec, load_line, _turntable.door_front_open, _turntable.luggage_open, _turntable.lights_on, _turntable.hazard_on)

# --- Action Delegation ---
func _set_garage_mode(enabled: bool) -> void:
	_in_garage_mode = enabled
	if _turntable != null:
		_turntable.in_garage_mode = enabled
	if _sidebar_ui != null:
		_sidebar_ui.set_garage_mode(enabled)
	if _garage_drawer != null:
		_garage_drawer.set_visible_mode(enabled)
	_apply_safe_area_layout()
	_refresh_all_ui()

func _on_toggle_garage_pressed(enabled: bool) -> void:
	GameTheme.emit_ui_sfx("ui_confirm" if enabled else "ui_back")
	_set_garage_mode(enabled)

func _on_open_settings_pressed() -> void:
	GameTheme.emit_ui_sfx("ui_click")
	_cancel_active_drag()
	if _settings_modal != null and is_instance_valid(_settings_modal):
		_settings_modal.set_in_game_mode(false)
		_settings_modal.open_modal()

func _on_quit_pressed() -> void:
	_MenuTopBarScript.request_quit(self, _show_toast)

func _on_garage_livery_selected(idx: int) -> void:
	if _garage_drawer != null and _garage_drawer.handle_livery_selection(idx, get_active_bus_spec(), _turntable, _show_toast):
		_refresh_all_ui()

func _on_garage_cycle_bus(step: int) -> void:
	if _garage_drawer != null and not _garage_drawer.cycle_active_bus(step, _turntable).is_empty():
		_refresh_all_ui()

func _on_garage_inspect_action(action_id: String) -> void:
	GameTheme.emit_ui_sfx("ui_click" if action_id == "reset_angle" else "ui_toggle")
	if _turntable != null:
		_turntable.handle_inspect_action(action_id)
	_refresh_all_ui()

func _on_garage_drive_now_pressed() -> void:
	GameTheme.emit_ui_sfx("ui_confirm")
	if _free_picker != null:
		_free_picker.launch_quick_drive()

func _on_open_rename_pressed() -> void:
	if _soon_dialogs != null:
		_soon_dialogs.open_rename()

func _on_open_soon_pressed(desc_key: String) -> void:
	if _soon_dialogs != null:
		_soon_dialogs.open_soon(desc_key)

func _cancel_active_drag() -> void:
	if _turntable != null:
		_turntable.cancel_active_drag()

func _show_toast(msg: String, duration_sec: float = 2.0) -> void:
	if _soon_dialogs != null:
		_soon_dialogs.show_toast(msg, duration_sec)
