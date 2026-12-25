class_name SettingsModal
extends Control

# Commercial 5-Tab Roomy Scrollable Mobile Sculpted Settings Modal Thin Facade (v0.1.22)
# Shared by Main.tscn (in-game pause) and MainMenu.tscn (non-pausing garage);
# Responsive mobile sizing (900x640 on 19.5:9 wide mobile, 840x624 on 16:9), scrollable 5 tabs + sub-modals.

signal modal_visibility_changed(is_open: bool)

const _ToggleSwitchScript := preload("res://ui/ToggleSwitch.gd")
const _LiveryValidatorScript := preload("res://ui/settings/LiveryPngValidator.gd")
const _TabSteerScript := preload("res://ui/settings/SettingsTabSteer.gd")
const _TabVehicleScript := preload("res://ui/settings/SettingsTabVehicle.gd")
const _TabVisualScript := preload("res://ui/settings/SettingsTabVisual.gd")
const _TabSoundScript := preload("res://ui/settings/SettingsTabSound.gd")
const _TabOtherScript := preload("res://ui/settings/SettingsTabOther.gd")
const _SubModalsScript := preload("res://ui/settings/SettingsSubModals.gd")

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
var _center: CenterContainer = null
var _card: PanelContainer = null
var _arm_seq: int = 0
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
var _sub_modals: RefCounted = null
var _all_styled_buttons: Array[Button] = []
var _all_styled_sliders: Array[HSlider] = []
var _styles: Dictionary = {}
var _tex_grabber: Texture2D = null

func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_STOP
	visible = false
	_init_styles()
	_build_ui()
	_update_responsive_card_size()
	if not resized.is_connected(_update_responsive_card_size):
		resized.connect(_update_responsive_card_size)
	_set_signals_connected(true)
	_tab_list[TAB_OTHER].call("init_from_profile")
	select_tab(TAB_DRIVING)
	_apply_translations()
	_sync_from_profile()

func _process(delta: float) -> void:
	if visible and _sub_modals != null: _sub_modals.call("tick", clampf(delta, 0.0, 0.1))

func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_SIZE_CHANGED: _update_responsive_card_size()

func _exit_tree() -> void:
	_arm_seq += 1
	_set_signals_connected(false)
	if resized.is_connected(_update_responsive_card_size): resized.disconnect(_update_responsive_card_size)
	if _in_game_mode and visible and is_inside_tree() and get_tree() != null: get_tree().paused = false
	if _card != null and is_instance_valid(_card): _card.remove_theme_stylebox_override("panel")
	for b: Button in _all_styled_buttons:
		if b != null and is_instance_valid(b):
			_disconnect_all(b.pressed); b.icon = null
			for k: String in ["normal", "hover", "pressed", "disabled"]: b.remove_theme_stylebox_override(k)
	for sl: HSlider in _all_styled_sliders:
		if sl != null and is_instance_valid(sl):
			for sig: Signal in [sl.value_changed, sl.drag_ended]: _disconnect_all(sig)
			for k: String in ["slider", "grabber_area", "grabber_area_highlight"]: sl.remove_theme_stylebox_override(k)
			for ik: String in ["grabber", "grabber_highlight"]: sl.remove_theme_icon_override(ik)
	for tab: RefCounted in _tab_list: tab.call("cleanup")
	if _sub_modals != null: _sub_modals.call("cleanup"); _sub_modals = null
	for arr: Array in [_tab_list, _all_styled_buttons, _all_styled_sliders, _tab_btns, _tab_pages, _quality_btns, _aa_btns]: arr.clear()
	_styles.clear()
	_btn_esc = null; _btn_apply_close = null; _lbl_title = null; _center = null; _card = null; _bus_ref = null; _tex_grabber = null

func set_in_game_mode(in_game: bool) -> void:
	_in_game_mode = in_game
	if _tab_list.size() > TAB_OTHER:
		_tab_list[TAB_OTHER].call("set_in_game_mode", _in_game_mode)
	_apply_translations()
	_sync_from_profile()

func bind_bus(bus_ctrl: Node) -> void:
	_bus_ref = bus_ctrl
	if _tab_list.size() > TAB_SPECS_LOAD: _tab_list[TAB_SPECS_LOAD].call("refresh_specs_and_load_ui")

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

func is_open() -> bool: return visible
func is_submodal_open() -> bool: return _sub_modals != null and bool(_sub_modals.call("is_any_open"))
func close_top_submodal() -> bool: return _sub_modals != null and bool(_sub_modals.call("close_top_submodal"))
func close_modal() -> void:
	while is_submodal_open():
		if not close_top_submodal(): break
	_set_modal_visible(false)
func toggle_modal() -> void: close_modal() if visible else open_modal()
func get_style(key: String) -> StyleBox: return _styles.get(key) as StyleBox
func open_controls_guide() -> void:
	if _sub_modals != null: _sub_modals.call("open_controls_guide")
func open_about_privacy() -> void:
	if _sub_modals != null: _sub_modals.call("open_about_privacy")
func open_reset_settings_confirm() -> void:
	if _sub_modals != null: _sub_modals.call("open_reset_settings_confirm")
func open_reset_save_confirm() -> void:
	if _sub_modals != null: _sub_modals.call("open_reset_save_confirm")
func show_inline_toast(msg: String, duration_sec: float = 2.0) -> void:
	if _sub_modals != null: _sub_modals.call("show_toast", msg, duration_sec)

func open_modal() -> void:
	_update_responsive_card_size(); on_language_changed(); _set_modal_visible(true)

func commit_settings_change() -> void:
	if ProfileState != null: ProfileState.save_profile()
	if EventBus != null: EventBus.settings_changed.emit()

func on_language_changed(_lang_code: String = "") -> void:
	if _tab_list.size() > TAB_SPECS_LOAD: _tab_list[TAB_SPECS_LOAD].call("clear_livery_error")
	_apply_translations(); _sync_from_profile()

func create_segment_button(text: String, min_w: float, min_h: float, font_sz: int = 15, compact: bool = false) -> Button:
	var p: String = "btn_c_" if compact else "btn_"
	var btn: Button = create_action_button(text, p + "normal", p + "hover", min_w, min_h, font_sz, false, p + "active", GameTheme.COL_TEXT_PRIMARY)
	btn.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	return btn

func create_action_button(text: String, n_key: String, h_key: String, min_w: float, min_h: float, font_sz: int = 15, use_disp: bool = false, p_key: String = "", col: Color = Color.WHITE) -> Button:
	var btn: Button = Button.new()
	btn.text = text
	btn.custom_minimum_size = Vector2(min_w, min_h)
	GameTheme.style_button_fonts(btn, font_sz, use_disp, true, col)
	var p_sb: StyleBox = get_style(h_key if p_key.is_empty() else p_key)
	for kv: Array in [["normal", get_style(n_key)], ["hover", get_style(h_key)], ["pressed", p_sb], ["disabled", get_style(n_key)]]:
		btn.add_theme_stylebox_override(kv[0], kv[1])
	_all_styled_buttons.append(btn)
	return btn

func apply_button_icon(btn: Button, icon_name: String, max_icon_px: int = 24) -> void:
	var at: AtlasTexture = GameTheme.make_icon_atlas_texture(icon_name) if btn != null else null
	if at != null:
		btn.icon = at; btn.expand_icon = true
		btn.add_theme_constant_override("icon_max_width", max_icon_px)
		btn.add_theme_constant_override("h_separation", 8)

func create_toggle_switch(caption: String, min_h: float = 48.0, font_sz: int = 15, callback: Callable = Callable(), min_w: float = 0.0) -> Button:
	var sw: Button = _ToggleSwitchScript.new(caption, false, font_sz) as Button
	sw.custom_minimum_size = Vector2(min_w if min_w > 0.0 else (72.0 if caption.is_empty() else 132.0), min_h)
	sw.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	if callback.is_valid():
		sw.pressed.connect(callback)
	_all_styled_buttons.append(sw)
	return sw

func add_segmented_row(parent: VBoxContainer, count: int, callback: Callable, btn_height: float = 48.0, label_w: float = 186.0, font_sz: int = 15, compact: bool = false) -> Dictionary:
	var row: HBoxContainer = _add_box(parent, HBoxContainer.new(), 10) as HBoxContainer
	var lbl: Label = _make_row_label(row, label_w, 16)
	var group: HBoxContainer = _add_box(row, HBoxContainer.new(), 6 if compact else 8, true) as HBoxContainer
	var btns: Array[Button] = []
	for idx: int in range(count):
		var b: Button = create_segment_button("", 44.0, btn_height, font_sz, compact)
		b.pressed.connect(callback.bind(idx))
		group.add_child(b)
		btns.append(b)
	return {"label": lbl, "buttons": btns, "row": row}

func add_slider_row(parent: VBoxContainer, min_val: float, max_val: float, step_val: float, callback: Callable, label_w: float = 186.0, row_h: float = 48.0, val_font_sz: int = 17) -> Dictionary:
	var row: HBoxContainer = _add_box(parent, HBoxContainer.new(), 12) as HBoxContainer
	var lbl: Label = _make_row_label(row, label_w, 16)
	var sl: HSlider = HSlider.new()
	sl.min_value = min_val; sl.max_value = max_val; sl.step = step_val
	sl.custom_minimum_size = Vector2(200.0, row_h); sl.focus_mode = Control.FOCUS_NONE
	sl.size_flags_horizontal = Control.SIZE_EXPAND_FILL; sl.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	for kv: Array in [["slider", "slider_track"], ["grabber_area", "slider_fill"], ["grabber_area_highlight", "slider_fill_hl"]]:
		sl.add_theme_stylebox_override(kv[0], get_style(kv[1]))
	if _tex_grabber != null:
		sl.add_theme_icon_override("grabber", _tex_grabber); sl.add_theme_icon_override("grabber_highlight", _tex_grabber)
	sl.value_changed.connect(callback); sl.drag_ended.connect(_on_slider_drag_ended)
	row.add_child(sl); _all_styled_sliders.append(sl)
	var val_lbl: Label = _make_row_label(row, 64.0, val_font_sz, GameTheme.COL_TEXT_AMBER, true, true)
	val_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	return {"label": lbl, "slider": sl, "value_label": val_lbl, "row": row}

func add_toggle_row(parent: VBoxContainer, callback: Callable, label_w: float = 186.0, row_h: float = 48.0) -> Dictionary:
	var row: HBoxContainer = _add_box(parent, HBoxContainer.new(), 10) as HBoxContainer
	var lbl: Label = _make_row_label(row, label_w, 16)
	_add_pad(row, Vector2.ZERO, Color(0.0, 0.0, 0.0, 0.0), true)
	var sw: Button = create_toggle_switch("", row_h, 15, callback, 72.0)
	row.add_child(sw)
	return {"label": lbl, "toggle": sw, "row": row}

func set_active_index(btns: Array[Button], active_idx: int, compact: bool = false) -> void:
	for i: int in range(btns.size()):
		var is_sel: bool = (i == active_idx)
		_apply_btn_state(btns[i], is_sel, compact)
		btns[i].add_theme_color_override("font_color", Color.WHITE if is_sel else GameTheme.COL_TEXT_PRIMARY)

func set_toggle_visual(btn: Button, base_text: String, is_on: bool, compact: bool = false) -> void:
	if btn == null: return
	if btn is _ToggleSwitchScript:
		btn.call("set_caption", base_text); btn.call("set_on", is_on, is_inside_tree() and visible); return
	var state_key: String = "set_on" if is_on else "set_off"
	btn.text = "%s: %s" % [base_text, Localization.t(state_key) if Localization != null else state_key]
	_apply_btn_state(btn, is_on, compact)

func _update_responsive_card_size() -> void:
	if _card == null or not is_instance_valid(_card): return
	var vp: Vector2 = get_viewport_rect().size
	if vp.x <= 1.0 or vp.y <= 1.0: vp = Vector2(1280.0, 720.0)
	var w: float = minf(900.0 if vp.x >= 1400.0 else 840.0, maxf(680.0, vp.x - 32.0))
	var h: float = minf(640.0 if vp.x >= 1400.0 else 624.0, maxf(520.0, vp.y - 28.0))
	_card.custom_minimum_size = Vector2(w, h)
	if _sub_modals != null: _sub_modals.call("apply_layout", vp)

func _set_modal_visible(open_flag: bool) -> void:
	_arm_seq += 1
	var arm_seq: int = _arm_seq
	if open_flag: _set_controls_mouse_filter(Control.MOUSE_FILTER_IGNORE)
	visible = open_flag
	if open_flag:
		var vp_sz: Vector2 = get_viewport_rect().size
		if vp_sz.x > 1.0 and vp_sz.y > 1.0: size = vp_sz
		if _center != null and is_instance_valid(_center): _center.size = size; _center.queue_sort()
		if get_viewport() != null: get_viewport().gui_release_focus()
	if _in_game_mode and is_inside_tree() and get_tree() != null: get_tree().paused = open_flag
	modal_visibility_changed.emit(open_flag)
	if open_flag: call_deferred("_arm_modal_buttons", arm_seq)

func _set_controls_mouse_filter(filter_mode: Control.MouseFilter) -> void:
	for b: Button in _all_styled_buttons:
		if b != null and is_instance_valid(b): b.mouse_filter = filter_mode
	for sl: HSlider in _all_styled_sliders:
		if sl != null and is_instance_valid(sl): sl.mouse_filter = filter_mode

func _arm_modal_buttons(seq: int) -> void:
	if seq == _arm_seq and visible: _set_controls_mouse_filter(Control.MOUSE_FILTER_STOP)

func _disconnect_all(sig: Signal) -> void:
	for conn: Dictionary in sig.get_connections(): sig.disconnect(conn["callable"])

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

func _make_row_label(parent: Control, min_w: float, font_sz: int, col: Color = GameTheme.COL_TEXT_PRIMARY, use_disp: bool = false, bold: bool = true) -> Label:
	var lbl: Label = Label.new()
	lbl.custom_minimum_size = Vector2(min_w, 0.0)
	lbl.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	GameTheme.style_label(lbl, font_sz, col, use_disp, bold)
	parent.add_child(lbl)
	return lbl

func _init_styles() -> void:
	var slider_hl: StyleBoxFlat = GameTheme.make_slider_fill()
	slider_hl.bg_color = GameTheme.COL_AMBER_BRIGHT
	var tab_inact: StyleBox = GameTheme.make_skin_tab(false, 12.0, 8.0)
	_styles = {
		"card": GameTheme.make_skin_panel("matte", 24.0, 16.0), "spec_box": GameTheme.make_skin_panel("inset", 14.0, 5.0),
		"tab_normal": tab_inact, "tab_hover": tab_inact, "tab_active": GameTheme.make_skin_tab(true, 12.0, 8.0),
		"slider_track": GameTheme.make_slider_track(), "slider_fill": GameTheme.make_slider_fill(), "slider_fill_hl": slider_hl,
	}
	for d: Array in [
		["btn_normal", "btn_hover", "steel", 12.0, 6.0], ["btn_active", "btn_active_hover", "amber", 12.0, 6.0],
		["btn_c_normal", "btn_c_hover", "steel", 8.0, 4.0], ["btn_c_active", "btn_c_active_hover", "amber", 8.0, 4.0],
		["btn_close", "btn_close_hover", "crimson", 6.0, 6.0], ["btn_apply", "btn_apply_hover", "emerald", 22.0, 8.0],
		["btn_rescue", "btn_rescue_hover", "steel", 14.0, 6.0],
	]:
		_styles[d[0]] = GameTheme.make_skin_button(d[2], d[3], d[4])
		_styles[d[1]] = GameTheme.make_skin_button(str(d[2]) + "_hover", d[3], d[4])
	_tex_grabber = GameTheme.get_skin_texture("skin_toggle_knob.png")

func _build_ui() -> void:
	var backdrop: ColorRect = ColorRect.new()
	backdrop.name = "Backdrop"; backdrop.color = Color(0.0, 0.0, 0.0, 0.62); backdrop.mouse_filter = Control.MOUSE_FILTER_STOP
	_center = CenterContainer.new()
	_center.name = "CenterContainer"
	for c: Control in [backdrop, _center]:
		c.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		add_child(c)
	_card = PanelContainer.new()
	_card.name = "SettingsCard"; _card.custom_minimum_size = Vector2(840.0, 624.0)
	_card.add_theme_stylebox_override("panel", get_style("card")); _center.add_child(_card)
	var root_vbox: VBoxContainer = _add_box(_card, VBoxContainer.new(), 6) as VBoxContainer
	var header: HBoxContainer = _add_box(root_vbox, HBoxContainer.new(), 10) as HBoxContainer
	_add_pad(header, Vector2(50.0, 50.0))
	_lbl_title = _make_row_label(header, 0.0, 22, GameTheme.COL_TEXT_AMBER, true, true)
	_lbl_title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER; _lbl_title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	var btn_close_x: Button = create_action_button("", "btn_close", "btn_close_hover", 50.0, 50.0, 18, true)
	btn_close_x.icon_alignment = HORIZONTAL_ALIGNMENT_CENTER; apply_button_icon(btn_close_x, "exit_x", 24)
	if btn_close_x.icon == null:
		btn_close_x.text = "X"
	btn_close_x.pressed.connect(_on_close_btn_pressed.bind("ui_back")); header.add_child(btn_close_x)
	var tab_wrap: VBoxContainer = _add_box(root_vbox, VBoxContainer.new(), 0) as VBoxContainer
	var tab_bar: HBoxContainer = _add_box(tab_wrap, HBoxContainer.new(), 4) as HBoxContainer
	for ti: int in range(5):
		var tb: Button = create_action_button("", "tab_normal", "tab_hover", 104.0, 52.0, 16, true, "tab_active", GameTheme.COL_TEXT_MUTED)
		tb.size_flags_horizontal = Control.SIZE_EXPAND_FILL; tb.pressed.connect(_on_tab_button_pressed.bind(ti))
		tab_bar.add_child(tb); _tab_btns.append(tb)
	_add_pad(tab_wrap, Vector2(0.0, 2.0), GameTheme.COL_AMBER)
	var content_margin: MarginContainer = MarginContainer.new()
	content_margin.add_theme_constant_override("margin_top", 2); content_margin.add_theme_constant_override("margin_bottom", 2)
	root_vbox.add_child(content_margin)
	var content_holder: VBoxContainer = _add_box(content_margin, VBoxContainer.new(), 4, true) as VBoxContainer
	for c: Control in [content_margin, content_holder]:
		c.size_flags_horizontal = Control.SIZE_EXPAND_FILL; c.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_tab_list = [_TabSteerScript.new(), _TabVehicleScript.new(), _TabVisualScript.new(), _TabSoundScript.new(), _TabOtherScript.new()]
	for tab: RefCounted in _tab_list:
		_tab_pages.append(tab.call("build", self, content_holder) as Control)
	_btn_esc = _tab_list[TAB_SPECS_LOAD].call("get_esc_button") as Button
	_quality_btns = _tab_list[TAB_GRAPHICS].call("get_quality_buttons") as Array[Button]
	_aa_btns = _tab_list[TAB_GRAPHICS].call("get_aa_buttons") as Array[Button]
	_add_pad(root_vbox, Vector2(0.0, 1.0), Color(0.32, 0.35, 0.42, 0.65))
	var footer: HBoxContainer = _add_box(root_vbox, HBoxContainer.new(), 10) as HBoxContainer
	_add_pad(footer, Vector2.ZERO, Color(0.0, 0.0, 0.0, 0.0), true)
	_btn_apply_close = create_action_button("", "btn_apply", "btn_apply_hover", 260.0, 54.0, 17, true)
	_btn_apply_close.pressed.connect(_on_close_btn_pressed.bind("ui_confirm"))
	footer.add_child(_btn_apply_close)
	_sub_modals = _SubModalsScript.new()
	_sub_modals.call("build", self, self, _styles)

func _add_pad(parent: Control, min_sz: Vector2, col: Color = Color(0.0, 0.0, 0.0, 0.0), exp_h: bool = false) -> void:
	var c: Control = ColorRect.new() if col.a > 0.0 else Control.new()
	if c is ColorRect: (c as ColorRect).color = col
	c.custom_minimum_size = min_sz
	if exp_h: c.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	parent.add_child(c)

func _apply_translations() -> void:
	if _lbl_title != null: _lbl_title.text = Localization.t("settings_title") if Localization != null else "settings_title"
	if _btn_apply_close != null: _btn_apply_close.text = Localization.t("set_continue_btn") if Localization != null else "set_continue_btn"
	var tab_keys: Array[String] = ["tab_steer", "tab_vehicle", "tab_visual", "tab_sound", "tab_other"]
	for i: int in range(mini(_tab_btns.size(), tab_keys.size())):
		_tab_btns[i].text = Localization.t(tab_keys[i]) if Localization != null else tab_keys[i]
	for tab: RefCounted in _tab_list: tab.call("apply_translations")
	if _sub_modals != null: _sub_modals.call("apply_translations")

func _sync_from_profile() -> void:
	_updating_ui = true
	for tab: RefCounted in _tab_list: tab.call("sync_from_profile")
	_updating_ui = false

func _set_signals_connected(bind: bool) -> void:
	if EventBus == null or _tab_list.size() < 5: return
	var veh: RefCounted = _tab_list[TAB_SPECS_LOAD]; var oth: RefCounted = _tab_list[TAB_OTHER]
	for p: Array in [
		[EventBus.language_changed, on_language_changed],
		[EventBus.weather_changed, Callable(oth, "on_event_weather_changed")], [EventBus.time_of_day_changed, Callable(oth, "on_event_time_of_day_changed")],
		[EventBus.bus_specs_updated, Callable(veh, "on_bus_specs_updated")], [EventBus.bus_load_changed, Callable(veh, "on_bus_load_changed")],
		[EventBus.bus_livery_changed, Callable(veh, "on_bus_livery_changed")],
	]:
		var sig: Signal = p[0]
		if bind and not sig.is_connected(p[1]): sig.connect(p[1])
		elif not bind and sig.is_connected(p[1]): sig.disconnect(p[1])

func _on_tab_button_pressed(tab_idx: int) -> void: GameTheme.emit_ui_sfx("ui_tab"); select_tab(tab_idx)
func _on_close_btn_pressed(sfx_id: String) -> void: GameTheme.emit_ui_sfx(sfx_id); close_modal()
func _on_slider_drag_ended(_value_changed: bool) -> void: GameTheme.emit_ui_sfx("ui_click")
func _apply_livery_path(livery_path: String) -> void:
	if _tab_list.size() > TAB_SPECS_LOAD: _tab_list[TAB_SPECS_LOAD].call("apply_livery_path", livery_path)
