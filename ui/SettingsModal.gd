class_name SettingsModal
extends Control

# Commercial 5-Tab BUSSID-Grade Settings Modal Thin Facade (v0.1.17)
# Shared by Main.tscn (in-game pause) and MainMenu.tscn (non-pausing garage); 692x492 zero-scroll.

signal modal_visibility_changed(is_open: bool)

const _LiveryValidatorScript := preload("res://ui/settings/LiveryPngValidator.gd")
const _TabSteerScript := preload("res://ui/settings/SettingsTabSteer.gd")
const _TabVehicleScript := preload("res://ui/settings/SettingsTabVehicle.gd")
const _TabVisualScript := preload("res://ui/settings/SettingsTabVisual.gd")
const _TabSoundScript := preload("res://ui/settings/SettingsTabSound.gd")
const _TabOtherScript := preload("res://ui/settings/SettingsTabOther.gd")

const TAB_DRIVING: int = 0
const TAB_SPECS_LOAD: int = 1
const TAB_GRAPHICS: int = 2
const TAB_SOUND: int = 3
const TAB_OTHER: int = 4

const ZONE_IDS: Array[String] = _TabOtherScript.ZONE_IDS
const AA_MODES: Array[String] = _TabVisualScript.AA_MODES
const STEER_MODE_VALUES: Array[int] = _TabSteerScript.STEER_MODE_VALUES
const PASSENGER_PRESETS: Array[int] = _TabVehicleScript.PASSENGER_PRESETS
const LUGGAGE_PRESETS: Array[float] = _TabVehicleScript.LUGGAGE_PRESETS
const FUEL_PRESETS: Array[float] = _TabVehicleScript.FUEL_PRESETS
const MAX_CUSTOM_LIVERY_BYTES: int = _LiveryValidatorScript.MAX_CUSTOM_LIVERY_BYTES
const MAX_CUSTOM_LIVERY_DIM: int = _LiveryValidatorScript.MAX_CUSTOM_LIVERY_DIM

var _bus_ref: Node = null
var _in_game_mode: bool = true
var _card: PanelContainer = null
var _lbl_title: Label = null
var _btn_apply_close: Button = null
var _tab_btns: Array[Button] = []
var _tab_pages: Array[Control] = []
var _active_tab: int = TAB_DRIVING
var _updating_ui: bool = false
# Test-inspected direct widget references preserved on facade (Wave 2 AA & Wave 3 ESC)
var _btn_esc: Button = null
var _quality_btns: Array[Button] = []
var _aa_btns: Array[Button] = []
var _tab_list: Array[RefCounted] = []
var _all_styled_buttons: Array[Button] = []
var _all_styled_sliders: Array[HSlider] = []
var _styles: Dictionary = {}
var _tex_grabber: ImageTexture = null
var _tex_grabber_hl: ImageTexture = null

func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_STOP
	visible = false
	_init_styles()
	_build_ui()
	_set_signals_connected(true)
	_tab_list[TAB_OTHER].call("init_from_profile")
	select_tab(TAB_DRIVING)
	_apply_translations()
	_sync_from_profile()

func _exit_tree() -> void:
	_set_signals_connected(false)
	if _in_game_mode and visible and is_inside_tree() and get_tree() != null:
		get_tree().paused = false
	if _card != null and is_instance_valid(_card):
		_card.remove_theme_stylebox_override("panel")
	for b: Button in _all_styled_buttons:
		if b != null and is_instance_valid(b):
			_disconnect_all(b.pressed)
			for k: String in ["normal", "hover", "pressed", "disabled"]:
				b.remove_theme_stylebox_override(k)
	for sl: HSlider in _all_styled_sliders:
		if sl != null and is_instance_valid(sl):
			for sig: Signal in [sl.value_changed, sl.drag_ended]:
				_disconnect_all(sig)
			for k: String in ["slider", "grabber_area", "grabber_area_highlight"]:
				sl.remove_theme_stylebox_override(k)
			for ik: String in ["grabber", "grabber_highlight"]:
				sl.remove_theme_icon_override(ik)
	for tab: RefCounted in _tab_list:
		tab.call("cleanup")
	for arr: Array in [_tab_list, _all_styled_buttons, _all_styled_sliders, _tab_btns, _tab_pages, _quality_btns, _aa_btns]:
		arr.clear()
	_styles.clear()
	_btn_esc = null
	_btn_apply_close = null
	_lbl_title = null
	_card = null
	_bus_ref = null
	_tex_grabber = null
	_tex_grabber_hl = null

func set_in_game_mode(in_game: bool) -> void:
	_in_game_mode = in_game
	if _tab_list.size() > TAB_OTHER:
		_tab_list[TAB_OTHER].call("set_in_game_mode", _in_game_mode)
	_apply_translations()
	_sync_from_profile()

func bind_bus(bus_ctrl: Node) -> void:
	_bus_ref = bus_ctrl
	if _tab_list.size() > TAB_SPECS_LOAD:
		_tab_list[TAB_SPECS_LOAD].call("refresh_specs_and_load_ui")

func select_tab(tab_idx: int) -> void:
	_active_tab = clampi(tab_idx, TAB_DRIVING, TAB_OTHER)
	for i: int in range(_tab_btns.size()):
		var is_sel: bool = (i == _active_tab)
		if i < _tab_pages.size() and _tab_pages[i] != null:
			_tab_pages[i].visible = is_sel
		_tab_btns[i].add_theme_stylebox_override("normal", get_style("tab_active" if is_sel else "tab_normal"))
		_tab_btns[i].add_theme_stylebox_override("hover", get_style("tab_active" if is_sel else "tab_hover"))
		_tab_btns[i].add_theme_color_override("font_color", Color.WHITE if is_sel else GameTheme.COL_TEXT_MUTED)
	if _active_tab == TAB_SPECS_LOAD and _tab_list.size() > TAB_SPECS_LOAD:
		_tab_list[TAB_SPECS_LOAD].call("refresh_specs_and_load_ui")

func is_open() -> bool:
	return visible

func open_modal() -> void:
	on_language_changed()
	_set_modal_visible(true)

func close_modal() -> void:
	_set_modal_visible(false)

func toggle_modal() -> void:
	if visible:
		close_modal()
	else:
		open_modal()

func get_style(key: String) -> StyleBoxFlat:
	return _styles.get(key) as StyleBoxFlat

func commit_settings_change() -> void:
	if ProfileState != null:
		ProfileState.save_profile()
	if EventBus != null:
		EventBus.settings_changed.emit()

func on_language_changed(_lang_code: String = "") -> void:
	if _tab_list.size() > TAB_SPECS_LOAD:
		_tab_list[TAB_SPECS_LOAD].call("clear_livery_error")
	_apply_translations()
	_sync_from_profile()

func create_segment_button(text: String, min_w: float, min_h: float, font_sz: int = 12, compact: bool = false) -> Button:
	var p: String = "btn_c_" if compact else "btn_"
	var btn: Button = create_action_button(text, p + "normal", p + "hover", min_w, min_h, font_sz, false, p + "active", GameTheme.COL_TEXT_PRIMARY)
	btn.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	return btn

func create_action_button(text: String, n_key: String, h_key: String, min_w: float, min_h: float, font_sz: int = 13, use_disp: bool = false, p_key: String = "", col: Color = Color.WHITE) -> Button:
	var btn: Button = Button.new()
	btn.text = text
	btn.custom_minimum_size = Vector2(min_w, min_h)
	GameTheme.style_button_fonts(btn, font_sz, use_disp, true, col)
	btn.add_theme_stylebox_override("normal", get_style(n_key))
	btn.add_theme_stylebox_override("hover", get_style(h_key))
	btn.add_theme_stylebox_override("pressed", get_style(h_key if p_key.is_empty() else p_key))
	_all_styled_buttons.append(btn)
	return btn

func add_segmented_row(parent: VBoxContainer, count: int, callback: Callable, btn_height: float = 38.0, label_w: float = 152.0, font_sz: int = 12, compact: bool = false) -> Dictionary:
	var row: HBoxContainer = _add_box(parent, HBoxContainer.new(), 8) as HBoxContainer
	var lbl: Label = _make_row_label(row, label_w, 12 if compact else 13)
	var group: HBoxContainer = _add_box(row, HBoxContainer.new(), 6, true) as HBoxContainer
	var btns: Array[Button] = []
	for idx: int in range(count):
		var b: Button = create_segment_button("", 40.0, btn_height, font_sz, compact)
		b.pressed.connect(callback.bind(idx))
		group.add_child(b)
		btns.append(b)
	return {"label": lbl, "buttons": btns, "row": row}

func add_slider_row(parent: VBoxContainer, min_val: float, max_val: float, step_val: float, callback: Callable, label_w: float = 152.0) -> Dictionary:
	var row: HBoxContainer = _add_box(parent, HBoxContainer.new(), 10) as HBoxContainer
	var lbl: Label = _make_row_label(row, label_w, 13)
	var sl: HSlider = HSlider.new()
	sl.min_value = min_val
	sl.max_value = max_val
	sl.step = step_val
	sl.custom_minimum_size = Vector2(180.0, 32.0)
	sl.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	sl.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	sl.focus_mode = Control.FOCUS_NONE
	for kv: Array in [["slider", "slider_track"], ["grabber_area", "slider_fill"], ["grabber_area_highlight", "slider_fill_hl"]]:
		sl.add_theme_stylebox_override(kv[0], get_style(kv[1]))
	sl.add_theme_icon_override("grabber", _tex_grabber)
	sl.add_theme_icon_override("grabber_highlight", _tex_grabber_hl)
	sl.value_changed.connect(callback)
	sl.drag_ended.connect(_on_slider_drag_ended)
	row.add_child(sl)
	_all_styled_sliders.append(sl)
	var val_lbl: Label = _make_row_label(row, 54.0, 14, GameTheme.COL_TEXT_AMBER, true, true)
	val_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	return {"label": lbl, "slider": sl, "value_label": val_lbl, "row": row}

func set_active_index(btns: Array[Button], active_idx: int, compact: bool = false) -> void:
	for i: int in range(btns.size()):
		var is_sel: bool = (i == active_idx)
		_apply_btn_state(btns[i], is_sel, compact)
		btns[i].add_theme_color_override("font_color", Color.WHITE if is_sel else GameTheme.COL_TEXT_PRIMARY)

func set_toggle_visual(btn: Button, base_text: String, is_on: bool, compact: bool = false) -> void:
	if btn == null:
		return
	var state_key: String = "set_on" if is_on else "set_off"
	btn.text = "%s: %s" % [base_text, Localization.t(state_key) if Localization != null else state_key]
	_apply_btn_state(btn, is_on, compact)

func _set_modal_visible(open_flag: bool) -> void:
	visible = open_flag
	if _in_game_mode and is_inside_tree() and get_tree() != null:
		get_tree().paused = open_flag
	modal_visibility_changed.emit(open_flag)

func _disconnect_all(sig: Signal) -> void:
	for conn: Dictionary in sig.get_connections():
		sig.disconnect(conn["callable"])

func _apply_btn_state(btn: Button, active: bool, compact: bool) -> void:
	var p: String = "btn_c_" if compact else "btn_"
	btn.add_theme_stylebox_override("normal", get_style(p + ("active" if active else "normal")))
	btn.add_theme_stylebox_override("hover", get_style(p + ("active_hover" if active else "hover")))

func _add_box(parent: Control, box: BoxContainer, sep: int, exp_h: bool = false) -> BoxContainer:
	box.add_theme_constant_override("separation", sep)
	if exp_h:
		box.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	parent.add_child(box)
	return box

func _make_row_label(parent: Control, min_w: float, font_sz: int, col: Color = GameTheme.COL_TEXT_PRIMARY, use_disp: bool = false, bold: bool = false) -> Label:
	var lbl: Label = Label.new()
	lbl.custom_minimum_size = Vector2(min_w, 0.0)
	lbl.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	GameTheme.style_label(lbl, font_sz, col, use_disp, bold)
	parent.add_child(lbl)
	return lbl

func _init_styles() -> void:
	var tab_hover: StyleBoxFlat = GameTheme.make_tab_box(false)
	tab_hover.bg_color = Color(0.25, 0.27, 0.31, 0.98)
	tab_hover.border_color = GameTheme.COL_AMBER_BORDER
	var slider_hl: StyleBoxFlat = GameTheme.make_slider_fill()
	slider_hl.bg_color = GameTheme.COL_AMBER_BRIGHT
	var btn_c_active: StyleBoxFlat = GameTheme.make_bevel_button(GameTheme.COL_AMBER, GameTheme.COL_AMBER_BRIGHT, 5, 5.0, 3.0, 2)
	_styles = {
		"card": GameTheme.make_panel_box(GameTheme.COL_BG_DARK, GameTheme.COL_AMBER_BORDER, 8, 2, 16.0, 12.0, 10),
		"spec_box": GameTheme.make_panel_box(GameTheme.COL_PANEL_INSET, Color(0.34, 0.37, 0.42, 0.90), 6, 1, 10.0, 6.0, 0),
		"tab_normal": GameTheme.make_tab_box(false), "tab_hover": tab_hover, "tab_active": GameTheme.make_tab_box(true),
		"btn_c_active": btn_c_active, "btn_c_active_hover": btn_c_active,
		"slider_track": GameTheme.make_slider_track(), "slider_fill": GameTheme.make_slider_fill(), "slider_fill_hl": slider_hl,
	}
	for d: Array in [
		["btn_normal", "btn_hover", GameTheme.COL_STEEL_BTN, GameTheme.COL_STEEL_BORDER, GameTheme.COL_STEEL_HOVER, GameTheme.COL_AMBER_BORDER, 5, 8.0, 4.0, 3],
		["btn_active", "btn_active_hover", GameTheme.COL_AMBER, GameTheme.COL_AMBER_BRIGHT, GameTheme.COL_AMBER_BRIGHT, Color(1.0, 0.78, 0.32, 1.0), 5, 8.0, 4.0, 3],
		["btn_c_normal", "btn_c_hover", GameTheme.COL_STEEL_BTN, GameTheme.COL_STEEL_BORDER, GameTheme.COL_STEEL_HOVER, GameTheme.COL_AMBER_BORDER, 5, 5.0, 3.0, 2],
		["btn_close", "btn_close_hover", GameTheme.COL_RED_CLOSE, Color(0.95, 0.34, 0.34, 1.0), GameTheme.COL_RED_CLOSE_HL, Color(1.0, 0.48, 0.48, 1.0), 5, 4.0, 2.0, 2],
		["btn_apply", "btn_apply_hover", GameTheme.COL_PLAY_FREE, GameTheme.COL_PLAY_FREE_HL, GameTheme.COL_PLAY_FREE_HL, Color(0.42, 0.88, 0.42, 1.0), 6, 16.0, 6.0, 3],
		["btn_rescue", "btn_rescue_hover", Color(0.32, 0.24, 0.14, 0.98), GameTheme.COL_AMBER_BORDER, Color(0.46, 0.32, 0.14, 1.0), GameTheme.COL_AMBER_BRIGHT, 6, 12.0, 5.0, 3],
	]:
		_styles[d[0]] = GameTheme.make_bevel_button(d[2], d[3], d[6], d[7], d[8], d[9])
		_styles[d[1]] = GameTheme.make_bevel_button(d[4], d[5], d[6], d[7], d[8], d[9])
	_tex_grabber = _create_slider_grabber_tex(GameTheme.COL_AMBER, GameTheme.COL_AMBER_BRIGHT)
	_tex_grabber_hl = _create_slider_grabber_tex(GameTheme.COL_AMBER_BRIGHT, Color(1.0, 0.88, 0.56, 1.0))

func _create_slider_grabber_tex(fill_col: Color, rim_col: Color) -> ImageTexture:
	var img: Image = Image.create(18, 18, false, Image.FORMAT_RGBA8)
	for y: int in range(18):
		for x: int in range(18):
			var d: float = Vector2(float(x), float(y)).distance_to(Vector2(8.5, 8.5))
			img.set_pixel(x, y, Color(0.14, 0.15, 0.18, 1.0) if d <= 2.4 else (fill_col if d <= 6.2 else (Color(rim_col.r, rim_col.g, rim_col.b, clampf(8.5 - d, 0.0, 1.0)) if d <= 8.0 else Color(0.0, 0.0, 0.0, 0.0))))
	return ImageTexture.create_from_image(img)

func _build_ui() -> void:
	var backdrop: ColorRect = ColorRect.new()
	backdrop.name = "Backdrop"
	backdrop.color = Color(0.0, 0.0, 0.0, 0.58)
	backdrop.mouse_filter = Control.MOUSE_FILTER_STOP
	var center: CenterContainer = CenterContainer.new()
	center.name = "CenterContainer"
	for c: Control in [backdrop, center]:
		c.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		add_child(c)
	_card = PanelContainer.new()
	_card.name = "SettingsCard"
	_card.custom_minimum_size = Vector2(692.0, 492.0)
	_card.add_theme_stylebox_override("panel", get_style("card"))
	center.add_child(_card)
	var root_vbox: VBoxContainer = _add_box(_card, VBoxContainer.new(), 7) as VBoxContainer
	var header: HBoxContainer = _add_box(root_vbox, HBoxContainer.new(), 8) as HBoxContainer
	_add_pad(header, Vector2(32.0, 32.0))
	_lbl_title = _make_row_label(header, 0.0, 19, GameTheme.COL_TEXT_AMBER, true, true)
	_lbl_title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_lbl_title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	var btn_close_x: Button = create_action_button("X", "btn_close", "btn_close_hover", 32.0, 32.0, 14, true)
	btn_close_x.pressed.connect(_on_close_btn_pressed.bind("ui_back"))
	header.add_child(btn_close_x)
	var tab_wrap: VBoxContainer = _add_box(root_vbox, VBoxContainer.new(), 0) as VBoxContainer
	var tab_bar: HBoxContainer = _add_box(tab_wrap, HBoxContainer.new(), 3) as HBoxContainer
	for ti: int in range(5):
		var tb: Button = create_action_button("", "tab_normal", "tab_hover", 96.0, 32.0, 12, true, "tab_active", GameTheme.COL_TEXT_MUTED)
		tb.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		tb.pressed.connect(_on_tab_button_pressed.bind(ti))
		tab_bar.add_child(tb)
		_tab_btns.append(tb)
	_add_pad(tab_wrap, Vector2(0.0, 2.0), GameTheme.COL_AMBER)
	var content_margin: MarginContainer = MarginContainer.new()
	content_margin.add_theme_constant_override("margin_top", 4)
	content_margin.add_theme_constant_override("margin_bottom", 2)
	root_vbox.add_child(content_margin)
	var content_holder: VBoxContainer = _add_box(content_margin, VBoxContainer.new(), 4, true) as VBoxContainer
	for c: Control in [content_margin, content_holder]:
		c.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		c.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_tab_list = [_TabSteerScript.new(), _TabVehicleScript.new(), _TabVisualScript.new(), _TabSoundScript.new(), _TabOtherScript.new()]
	for tab: RefCounted in _tab_list:
		_tab_pages.append(tab.call("build", self, content_holder) as Control)
	_btn_esc = _tab_list[TAB_SPECS_LOAD].call("get_esc_button") as Button
	_quality_btns = _tab_list[TAB_GRAPHICS].call("get_quality_buttons") as Array[Button]
	_aa_btns = _tab_list[TAB_GRAPHICS].call("get_aa_buttons") as Array[Button]
	_add_pad(root_vbox, Vector2(0.0, 1.0), Color(0.28, 0.30, 0.35, 0.85))
	var footer: HBoxContainer = _add_box(root_vbox, HBoxContainer.new(), 10) as HBoxContainer
	_add_pad(footer, Vector2.ZERO, Color(0.0, 0.0, 0.0, 0.0), true)
	_btn_apply_close = create_action_button("", "btn_apply", "btn_apply_hover", 196.0, 36.0, 14, true)
	_btn_apply_close.pressed.connect(_on_close_btn_pressed.bind("ui_confirm"))
	footer.add_child(_btn_apply_close)

func _add_pad(parent: Control, min_sz: Vector2, col: Color = Color(0.0, 0.0, 0.0, 0.0), exp_h: bool = false) -> void:
	var c: Control = ColorRect.new() if col.a > 0.0 else Control.new()
	if c is ColorRect:
		(c as ColorRect).color = col
	c.custom_minimum_size = min_sz
	if exp_h:
		c.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	parent.add_child(c)

func _apply_translations() -> void:
	if _lbl_title != null:
		_lbl_title.text = Localization.t("settings_title") if Localization != null else "settings_title"
	if _btn_apply_close != null:
		_btn_apply_close.text = Localization.t("set_continue_btn") if Localization != null else "set_continue_btn"
	var tab_keys: Array[String] = ["tab_steer", "tab_vehicle", "tab_visual", "tab_sound", "tab_other"]
	for i: int in range(mini(_tab_btns.size(), tab_keys.size())):
		_tab_btns[i].text = Localization.t(tab_keys[i]) if Localization != null else tab_keys[i]
	for tab: RefCounted in _tab_list:
		tab.call("apply_translations")

func _sync_from_profile() -> void:
	_updating_ui = true
	for tab: RefCounted in _tab_list:
		tab.call("sync_from_profile")
	_updating_ui = false

func _set_signals_connected(bind: bool) -> void:
	if EventBus == null or _tab_list.size() < 5:
		return
	var veh: RefCounted = _tab_list[TAB_SPECS_LOAD]
	var oth: RefCounted = _tab_list[TAB_OTHER]
	var pairs: Array = [
		[EventBus.language_changed, on_language_changed],
		[EventBus.weather_changed, Callable(oth, "on_event_weather_changed")], [EventBus.time_of_day_changed, Callable(oth, "on_event_time_of_day_changed")],
		[EventBus.bus_specs_updated, Callable(veh, "on_bus_specs_updated")], [EventBus.bus_load_changed, Callable(veh, "on_bus_load_changed")],
		[EventBus.bus_livery_changed, Callable(veh, "on_bus_livery_changed")],
	]
	for p: Array in pairs:
		var sig: Signal = p[0]
		if bind and not sig.is_connected(p[1]):
			sig.connect(p[1])
		elif not bind and sig.is_connected(p[1]):
			sig.disconnect(p[1])

func _on_tab_button_pressed(tab_idx: int) -> void:
	GameTheme.emit_ui_sfx("ui_tab")
	select_tab(tab_idx)

func _on_close_btn_pressed(sfx_id: String) -> void:
	GameTheme.emit_ui_sfx(sfx_id)
	close_modal()

func _on_slider_drag_ended(_value_changed: bool) -> void:
	GameTheme.emit_ui_sfx("ui_click")

func _apply_livery_path(livery_path: String) -> void:
	if _tab_list.size() > TAB_SPECS_LOAD:
		_tab_list[TAB_SPECS_LOAD].call("apply_livery_path", livery_path)
