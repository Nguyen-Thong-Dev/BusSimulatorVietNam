class_name SettingsModal
extends Control

# Pause, Driving Settings, Modular Bus & Graphics/Environment Modal (v0.1.11, PROCESS_MODE_ALWAYS)
# 3-Tab compact zero-scroll modal fitting 16:9 (1280x720) & 19.5:9 (1560x720):
#   Tab 0: CAI DAT LAI XE (7 driving & audio settings)
#   Tab 1: TUY BIEN XE (MODULAR) (5 live 3D modular sleeper bus customization variants)
#   Tab 2: DO HOA & MOI TRUONG (Graphics quality tier, dry/wet road weather, time of day)

signal modal_visibility_changed(is_open: bool)

const TAB_DRIVING: int = 0
const TAB_MODULAR: int = 1
const TAB_GRAPHICS: int = 2

var _backdrop: ColorRect = null
var _card: PanelContainer = null

var _tab_btns: Array[Button] = []
var _active_tab: int = TAB_DRIVING
var _driving_tab_box: VBoxContainer = null
var _modular_tab_box: VBoxContainer = null
var _graphics_tab_box: VBoxContainer = null

# Tab 0: Driving Settings buttons
var _steer_btns: Array[Button] = []
var _gearbox_btns: Array[Button] = []
var _mirrors_btns: Array[Button] = []
var _seat_susp_btns: Array[Button] = []
var _hide_aux_btns: Array[Button] = []
var _telemetry_btns: Array[Button] = []
var _volume_slider: HSlider = null
var _volume_value_label: Label = null

# Tab 1: Modular Bus Customization buttons
var _grille_btns: Array[Button] = []
var _visor_btns: Array[Button] = []
var _led_board_btns: Array[Button] = []
var _rim_btns: Array[Button] = []
var _dash_trim_btns: Array[Button] = []

# Tab 2: Graphics & Environment buttons + live tracked state
var _quality_btns: Array[Button] = []
var _weather_btns: Array[Button] = []
var _time_preset_btns: Array[Button] = []
var _current_wet_enabled: bool = false
var _current_time_preset: int = GameConstants.TimePreset.DAY

var _updating_ui: bool = false

var _sb_card: StyleBoxFlat = null
var _sb_tab_normal: StyleBoxFlat = null
var _sb_tab_active: StyleBoxFlat = null
var _sb_btn_normal: StyleBoxFlat = null
var _sb_btn_active: StyleBoxFlat = null
var _sb_btn_hover: StyleBoxFlat = null
var _sb_btn_primary: StyleBoxFlat = null
var _sb_btn_warn: StyleBoxFlat = null
var _sb_btn_danger: StyleBoxFlat = null


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_STOP
	visible = false
	_init_styles()
	_build_ui()
	_connect_signals()
	_sync_from_profile()
	select_tab(TAB_DRIVING)


func _exit_tree() -> void:
	_disconnect_signals()
	if visible and is_inside_tree() and get_tree() != null:
		get_tree().paused = false


func _connect_signals() -> void:
	if EventBus == null:
		return
	if not EventBus.weather_changed.is_connected(_on_event_weather_changed):
		EventBus.weather_changed.connect(_on_event_weather_changed)
	if not EventBus.time_of_day_changed.is_connected(_on_event_time_of_day_changed):
		EventBus.time_of_day_changed.connect(_on_event_time_of_day_changed)


func _disconnect_signals() -> void:
	if EventBus == null:
		return
	if EventBus.weather_changed.is_connected(_on_event_weather_changed):
		EventBus.weather_changed.disconnect(_on_event_weather_changed)
	if EventBus.time_of_day_changed.is_connected(_on_event_time_of_day_changed):
		EventBus.time_of_day_changed.disconnect(_on_event_time_of_day_changed)


func is_open() -> bool:
	return visible


func get_active_tab() -> int:
	return _active_tab


func select_tab(tab_index: int) -> void:
	_active_tab = clampi(tab_index, TAB_DRIVING, TAB_GRAPHICS)
	if _driving_tab_box != null:
		_driving_tab_box.visible = (_active_tab == TAB_DRIVING)
	if _modular_tab_box != null:
		_modular_tab_box.visible = (_active_tab == TAB_MODULAR)
	if _graphics_tab_box != null:
		_graphics_tab_box.visible = (_active_tab == TAB_GRAPHICS)
	for i: int in range(_tab_btns.size()):
		var is_sel: bool = (i == _active_tab)
		_tab_btns[i].add_theme_stylebox_override("normal", _sb_tab_active if is_sel else _sb_tab_normal)
		_tab_btns[i].add_theme_stylebox_override("hover", _sb_tab_active if is_sel else _sb_btn_hover)


func open_modal() -> void:
	_sync_from_profile()
	visible = true
	if is_inside_tree() and get_tree() != null:
		get_tree().paused = true
	modal_visibility_changed.emit(true)


func close_modal() -> void:
	visible = false
	if is_inside_tree() and get_tree() != null:
		get_tree().paused = false
	modal_visibility_changed.emit(false)


func toggle_modal() -> void:
	if visible:
		close_modal()
	else:
		open_modal()


func _init_styles() -> void:
	_sb_card = StyleBoxFlat.new()
	_sb_card.bg_color = Color(0.06, 0.09, 0.14, 0.96)
	_sb_card.border_color = Color(0.32, 0.50, 0.68, 0.88)
	_sb_card.set_border_width_all(2)
	_sb_card.set_corner_radius_all(12)
	_sb_card.content_margin_left = 20.0
	_sb_card.content_margin_right = 20.0
	_sb_card.content_margin_top = 14.0
	_sb_card.content_margin_bottom = 14.0

	_sb_tab_normal = _make_btn_style(Color(0.09, 0.13, 0.19, 0.96), Color(0.26, 0.36, 0.48, 0.80))
	_sb_tab_active = _make_btn_style(Color(0.14, 0.42, 0.64, 1.0), Color(0.46, 0.88, 1.0, 1.0))
	_sb_tab_active.set_border_width_all(2)

	_sb_btn_normal = _make_btn_style(Color(0.12, 0.17, 0.24, 0.95), Color(0.28, 0.38, 0.50, 0.80))
	_sb_btn_hover = _make_btn_style(Color(0.18, 0.25, 0.35, 0.98), Color(0.45, 0.62, 0.78, 0.90))
	_sb_btn_active = _make_btn_style(Color(0.12, 0.44, 0.66, 1.0), Color(0.42, 0.84, 1.0, 1.0))
	_sb_btn_primary = _make_btn_style(Color(0.11, 0.52, 0.34, 1.0), Color(0.34, 0.90, 0.62, 1.0))
	_sb_btn_warn = _make_btn_style(Color(0.64, 0.42, 0.10, 1.0), Color(1.0, 0.78, 0.26, 1.0))
	_sb_btn_danger = _make_btn_style(Color(0.48, 0.16, 0.18, 1.0), Color(0.96, 0.42, 0.42, 1.0))


func _make_btn_style(bg: Color, border: Color) -> StyleBoxFlat:
	var sb: StyleBoxFlat = StyleBoxFlat.new()
	sb.bg_color = bg
	sb.border_color = border
	sb.set_border_width_all(1)
	sb.set_corner_radius_all(7)
	sb.content_margin_left = 10.0
	sb.content_margin_right = 10.0
	sb.content_margin_top = 5.0
	sb.content_margin_bottom = 5.0
	return sb


func _build_ui() -> void:
	_backdrop = ColorRect.new()
	_backdrop.name = "Backdrop"
	_backdrop.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_backdrop.color = Color(0.02, 0.04, 0.07, 0.72)
	_backdrop.mouse_filter = Control.MOUSE_FILTER_STOP
	add_child(_backdrop)

	var center: CenterContainer = CenterContainer.new()
	center.name = "CenterContainer"
	center.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(center)

	_card = PanelContainer.new()
	_card.name = "SettingsCard"
	_card.custom_minimum_size = Vector2(652.0, 472.0)
	_card.add_theme_stylebox_override("panel", _sb_card)
	center.add_child(_card)

	var root_vbox: VBoxContainer = VBoxContainer.new()
	root_vbox.add_theme_constant_override("separation", 9)
	_card.add_child(root_vbox)

	# Title bar
	var header: HBoxContainer = HBoxContainer.new()
	header.add_theme_constant_override("separation", 10)
	root_vbox.add_child(header)

	var icon: VectorIconDrawer = VectorIconDrawer.new()
	icon.icon_name = "settings"
	icon.icon_color = Color(0.46, 0.86, 1.0, 1.0)
	icon.custom_minimum_size = Vector2(24.0, 24.0)
	header.add_child(icon)

	var title: Label = Label.new()
	title.text = "TAM DUNG & CAI DAT LAI XE"
	title.add_theme_font_size_override("font_size", 17)
	title.add_theme_color_override("font_color", Color(0.95, 0.98, 1.0, 1.0))
	title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	header.add_child(title)

	var close_x: Button = _create_styled_button("X", _sb_btn_normal, 36.0, 30.0)
	close_x.pressed.connect(close_modal)
	header.add_child(close_x)

	# 3-Button Segmented Tab Switcher
	var tab_bar: HBoxContainer = HBoxContainer.new()
	tab_bar.name = "TabSwitcher"
	tab_bar.add_theme_constant_override("separation", 8)
	root_vbox.add_child(tab_bar)

	_tab_btns.clear()
	var tab_titles: Array[String] = [
		"CAI DAT LAI XE",
		"TUY BIEN XE (MODULAR)",
		"DO HOA & MOI TRUONG",
	]
	for tidx: int in range(tab_titles.size()):
		var tb: Button = _create_styled_button(tab_titles[tidx], _sb_tab_normal, 160.0, 34.0)
		tb.name = "TabBtn_%d" % tidx
		tb.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		tb.add_theme_font_size_override("font_size", 12)
		tb.pressed.connect(select_tab.bind(tidx))
		tab_bar.add_child(tb)
		_tab_btns.append(tb)

	var sep_top: HSeparator = HSeparator.new()
	root_vbox.add_child(sep_top)

	# Fixed-height content container (zero-scroll, steady height across all 3 tabs)
	var content_holder: VBoxContainer = VBoxContainer.new()
	content_holder.name = "TabContentHolder"
	content_holder.custom_minimum_size = Vector2(612.0, 286.0)
	content_holder.size_flags_vertical = Control.SIZE_EXPAND_FILL
	root_vbox.add_child(content_holder)

	# --- TAB 0: DRIVING SETTINGS ---
	_driving_tab_box = VBoxContainer.new()
	_driving_tab_box.name = "DrivingSettingsTab"
	_driving_tab_box.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_driving_tab_box.add_theme_constant_override("separation", 8)
	content_holder.add_child(_driving_tab_box)

	_steer_btns = _add_segmented_row(
		_driving_tab_box,
		"Che do lai",
		["Vo lang", "Nut bam", "Nghieng Gyro"],
		_on_steering_mode_selected,
		32.0
	)
	_gearbox_btns = _add_segmented_row(
		_driving_tab_box,
		"Hop so",
		["Tu dong P/R/N/D", "Ban tu dong M1-M6"],
		_on_gearbox_mode_selected,
		32.0
	)
	_mirrors_btns = _add_bool_row(_driving_tab_box, "Guong chieu hau 3D", _on_mirrors_selected, 32.0)
	_seat_susp_btns = _add_bool_row(_driving_tab_box, "Ghe hoi giam xoc 1P", _on_seat_susp_selected, 32.0)
	_hide_aux_btns = _add_bool_row(_driving_tab_box, "An nut phu trong Buong lai 1P", _on_hide_aux_selected, 32.0)
	_telemetry_btns = _add_bool_row(_driving_tab_box, "Bang thong so ky thuat", _on_telemetry_selected, 32.0)

	var vol_row: HBoxContainer = HBoxContainer.new()
	vol_row.add_theme_constant_override("separation", 10)
	_driving_tab_box.add_child(vol_row)

	var vol_lbl: Label = Label.new()
	vol_lbl.text = "Am luong tong"
	vol_lbl.custom_minimum_size = Vector2(218.0, 0.0)
	vol_lbl.add_theme_font_size_override("font_size", 13)
	vol_lbl.add_theme_color_override("font_color", Color(0.86, 0.91, 0.96, 1.0))
	vol_row.add_child(vol_lbl)

	_volume_slider = HSlider.new()
	_volume_slider.min_value = 0.0
	_volume_slider.max_value = 100.0
	_volume_slider.step = 1.0
	_volume_slider.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_volume_slider.custom_minimum_size = Vector2(180.0, 26.0)
	_volume_slider.focus_mode = Control.FOCUS_NONE
	_volume_slider.value_changed.connect(_on_volume_changed)
	vol_row.add_child(_volume_slider)

	_volume_value_label = Label.new()
	_volume_value_label.text = "85%"
	_volume_value_label.custom_minimum_size = Vector2(46.0, 0.0)
	_volume_value_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	_volume_value_label.add_theme_font_size_override("font_size", 13)
	_volume_value_label.add_theme_color_override("font_color", Color(0.56, 0.88, 1.0, 1.0))
	vol_row.add_child(_volume_value_label)

	# --- TAB 1: MODULAR BUS CUSTOMIZATION ---
	_modular_tab_box = VBoxContainer.new()
	_modular_tab_box.name = "ModularCustomizationTab"
	_modular_tab_box.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_modular_tab_box.add_theme_constant_override("separation", 11)
	_modular_tab_box.visible = false
	content_holder.add_child(_modular_tab_box)

	var mod_hint: Label = Label.new()
	mod_hint.text = "Tuy bien module 3D truc tiep tren xe giuong nam (luu tu dong):"
	mod_hint.add_theme_font_size_override("font_size", 12)
	mod_hint.add_theme_color_override("font_color", Color(0.62, 0.84, 0.98, 1.0))
	_modular_tab_box.add_child(mod_hint)

	_grille_btns = _add_segmented_row(
		_modular_tab_box,
		"Mat ca-lang dau xe",
		["Hien dai (Chrome)", "The thao (Den nham)"],
		_on_grille_style_selected,
		36.0
	)
	_visor_btns = _add_segmented_row(
		_modular_tab_box,
		"Tam che nang kinh lai",
		["Bat", "Tat"],
		_on_sun_visor_selected,
		36.0
	)
	_led_board_btns = _add_segmented_row(
		_modular_tab_box,
		"Bang LED lo trinh",
		["Bat (TP.HCM - DA LAT)", "Tat"],
		_on_led_board_selected,
		36.0
	)
	_rim_btns = _add_segmented_row(
		_modular_tab_box,
		"Mam banh xe",
		["Mam duc hop kim", "Mam chup tieu chuan"],
		_on_wheel_rim_selected,
		36.0
	)
	_dash_trim_btns = _add_segmented_row(
		_modular_tab_box,
		"Op tap-lo buong lai",
		["Van go bong", "Van Carbon"],
		_on_dash_trim_selected,
		36.0
	)

	# --- TAB 2: GRAPHICS & ENVIRONMENT ---
	_graphics_tab_box = VBoxContainer.new()
	_graphics_tab_box.name = "GraphicsEnvTab"
	_graphics_tab_box.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_graphics_tab_box.add_theme_constant_override("separation", 14)
	_graphics_tab_box.visible = false
	content_holder.add_child(_graphics_tab_box)

	var gfx_hint: Label = Label.new()
	gfx_hint.text = "Tuy chinh chat luong do hoa, mat duong sau mua va khung gio lai xe:"
	gfx_hint.add_theme_font_size_override("font_size", 12)
	gfx_hint.add_theme_color_override("font_color", Color(0.62, 0.84, 0.98, 1.0))
	_graphics_tab_box.add_child(gfx_hint)

	_quality_btns = _add_segmented_row(
		_graphics_tab_box,
		"Chat luong do hoa",
		["Thap", "Vua", "Cao"],
		_on_quality_selected,
		40.0
	)
	_weather_btns = _add_segmented_row(
		_graphics_tab_box,
		"Mat duong & Thoi tiet",
		["Kho rao", "Uot sau mua"],
		_on_weather_selected,
		40.0
	)
	_time_preset_btns = _add_segmented_row(
		_graphics_tab_box,
		"Khung gio lai xe",
		["Ngay", "Chieu", "Dem"],
		_on_time_preset_selected,
		40.0
	)

	var gfx_note: Label = Label.new()
	gfx_note.text = "Cao: 80% Retina + Phan chieu + Glow | Vua: 68% Retina 60FPS mat may | Thap: 55% tiet kiem pin"
	gfx_note.add_theme_font_size_override("font_size", 12)
	gfx_note.add_theme_color_override("font_color", Color(0.68, 0.76, 0.84, 0.92))
	_graphics_tab_box.add_child(gfx_note)

	var sep_bot: HSeparator = HSeparator.new()
	root_vbox.add_child(sep_bot)

	# Bottom Quick Buttons
	var footer: HBoxContainer = HBoxContainer.new()
	footer.add_theme_constant_override("separation", 10)
	root_vbox.add_child(footer)

	var btn_resume: Button = _create_styled_button("Tiep tuc lai", _sb_btn_primary, 175.0, 40.0)
	btn_resume.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	btn_resume.pressed.connect(close_modal)
	footer.add_child(btn_resume)

	var btn_rescue: Button = _create_styled_button("Cuu ho xe", _sb_btn_warn, 140.0, 40.0)
	btn_rescue.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	btn_rescue.pressed.connect(_on_rescue_pressed)
	footer.add_child(btn_rescue)

	var btn_reset: Button = _create_styled_button("Dat lai mac dinh", _sb_btn_danger, 150.0, 40.0)
	btn_reset.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	btn_reset.pressed.connect(_on_reset_defaults_pressed)
	footer.add_child(btn_reset)


func _add_segmented_row(
	parent: VBoxContainer,
	label_text: String,
	options: Array[String],
	callback: Callable,
	btn_height: float = 34.0
) -> Array[Button]:
	var row: HBoxContainer = HBoxContainer.new()
	row.add_theme_constant_override("separation", 10)
	parent.add_child(row)

	var lbl: Label = Label.new()
	lbl.text = label_text
	lbl.custom_minimum_size = Vector2(218.0, 0.0)
	lbl.add_theme_font_size_override("font_size", 13)
	lbl.add_theme_color_override("font_color", Color(0.86, 0.91, 0.96, 1.0))
	row.add_child(lbl)

	var group: HBoxContainer = HBoxContainer.new()
	group.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	group.add_theme_constant_override("separation", 6)
	row.add_child(group)

	var btns: Array[Button] = []
	for idx: int in range(options.size()):
		var b: Button = _create_styled_button(options[idx], _sb_btn_normal, 72.0, btn_height)
		b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		b.pressed.connect(callback.bind(idx))
		group.add_child(b)
		btns.append(b)
	return btns


func _add_bool_row(
	parent: VBoxContainer,
	label_text: String,
	callback: Callable,
	btn_height: float = 32.0
) -> Array[Button]:
	return _add_segmented_row(parent, label_text, ["Bat", "Tat"], callback, btn_height)


func _create_styled_button(text: String, style: StyleBoxFlat, min_w: float, min_h: float) -> Button:
	var btn: Button = Button.new()
	btn.text = text
	btn.focus_mode = Control.FOCUS_NONE
	btn.custom_minimum_size = Vector2(min_w, min_h)
	btn.add_theme_font_size_override("font_size", 13)
	btn.add_theme_color_override("font_color", Color(0.95, 0.98, 1.0, 1.0))
	btn.add_theme_color_override("font_hover_color", Color(1.0, 1.0, 1.0, 1.0))
	btn.add_theme_color_override("font_pressed_color", Color(1.0, 0.95, 0.80, 1.0))
	btn.add_theme_stylebox_override("normal", style)
	btn.add_theme_stylebox_override("hover", _sb_btn_hover if style == _sb_btn_normal else style)
	btn.add_theme_stylebox_override("pressed", _sb_btn_active if style == _sb_btn_normal else style)
	return btn


func _set_active_index(btns: Array[Button], active_idx: int) -> void:
	for i: int in range(btns.size()):
		var is_sel: bool = (i == active_idx)
		btns[i].add_theme_stylebox_override("normal", _sb_btn_active if is_sel else _sb_btn_normal)
		btns[i].add_theme_stylebox_override("hover", _sb_btn_active if is_sel else _sb_btn_hover)


func _sync_from_profile() -> void:
	if ProfileState == null:
		return
	_updating_ui = true
	# Tab 0: Driving Settings
	_set_active_index(_steer_btns, ProfileState.steering_mode)
	_set_active_index(_gearbox_btns, ProfileState.gearbox_mode)
	_set_active_index(_mirrors_btns, 0 if ProfileState.mirrors_enabled else 1)
	_set_active_index(_seat_susp_btns, 0 if ProfileState.cockpit_seat_suspension else 1)
	_set_active_index(_hide_aux_btns, 0 if ProfileState.hide_aux_hud_in_cockpit else 1)
	_set_active_index(_telemetry_btns, 0 if ProfileState.telemetry_overlay_enabled else 1)
	var pct: float = round(clampf(ProfileState.master_volume, 0.0, 1.0) * 100.0)
	if _volume_slider != null:
		_volume_slider.value = pct
	if _volume_value_label != null:
		_volume_value_label.text = "%d%%" % int(pct)

	# Tab 1: Modular Bus Customization
	_set_active_index(_grille_btns, 0 if ProfileState.bus_grille_style == "chrome" else 1)
	_set_active_index(_visor_btns, 0 if ProfileState.bus_sun_visor_enabled else 1)
	_set_active_index(_led_board_btns, 0 if ProfileState.bus_led_board_enabled else 1)
	_set_active_index(_rim_btns, 0 if ProfileState.bus_wheel_rim_style == "alcoa" else 1)
	_set_active_index(_dash_trim_btns, 0 if ProfileState.bus_dash_trim_style == "wood" else 1)

	# Tab 2: Graphics & Environment
	_set_active_index(_quality_btns, _quality_to_index(ProfileState.graphics_quality))
	_set_active_index(_weather_btns, 1 if _current_wet_enabled else 0)
	_set_active_index(_time_preset_btns, _current_time_preset)
	_updating_ui = false


func _quality_to_index(quality: String) -> int:
	match quality.strip_edges().to_lower():
		"low":
			return 0
		"medium":
			return 1
		_:
			return 2


func _index_to_quality(idx: int) -> String:
	match idx:
		0:
			return "low"
		1:
			return "medium"
		_:
			return "high"


func _commit_settings_change() -> void:
	if ProfileState != null:
		ProfileState.save_profile()
	if EventBus != null:
		EventBus.settings_changed.emit()


func _commit_modular_change() -> void:
	if ProfileState != null:
		ProfileState.save_profile()
	if EventBus != null:
		if ProfileState != null:
			EventBus.bus_customization_changed.emit(ProfileState.get_bus_modular_config())
		EventBus.settings_changed.emit()


# --- Tab 0 Handlers ---

func _on_steering_mode_selected(idx: int) -> void:
	if _updating_ui or ProfileState == null:
		return
	ProfileState.steering_mode = clampi(idx, GameConstants.SteeringMode.WHEEL, GameConstants.SteeringMode.TILT_GYRO)
	_set_active_index(_steer_btns, ProfileState.steering_mode)
	_commit_settings_change()


func _on_gearbox_mode_selected(idx: int) -> void:
	if _updating_ui or ProfileState == null:
		return
	ProfileState.gearbox_mode = clampi(idx, GameConstants.GearboxMode.AUTO, GameConstants.GearboxMode.MANUAL)
	_set_active_index(_gearbox_btns, ProfileState.gearbox_mode)
	_commit_settings_change()


func _on_mirrors_selected(idx: int) -> void:
	if _updating_ui or ProfileState == null:
		return
	ProfileState.mirrors_enabled = (idx == 0)
	_set_active_index(_mirrors_btns, idx)
	_commit_settings_change()


func _on_seat_susp_selected(idx: int) -> void:
	if _updating_ui or ProfileState == null:
		return
	ProfileState.cockpit_seat_suspension = (idx == 0)
	_set_active_index(_seat_susp_btns, idx)
	_commit_settings_change()


func _on_hide_aux_selected(idx: int) -> void:
	if _updating_ui or ProfileState == null:
		return
	ProfileState.hide_aux_hud_in_cockpit = (idx == 0)
	_set_active_index(_hide_aux_btns, idx)
	_commit_settings_change()


func _on_telemetry_selected(idx: int) -> void:
	if _updating_ui or ProfileState == null:
		return
	ProfileState.telemetry_overlay_enabled = (idx == 0)
	_set_active_index(_telemetry_btns, idx)
	_commit_settings_change()


func _on_volume_changed(val: float) -> void:
	if _volume_value_label != null:
		_volume_value_label.text = "%d%%" % int(round(val))
	if _updating_ui or ProfileState == null:
		return
	ProfileState.master_volume = clampf(val / 100.0, 0.0, 1.0)
	_commit_settings_change()


# --- Tab 1 Handlers (Modular Bus Customization) ---

func _on_grille_style_selected(idx: int) -> void:
	if _updating_ui or ProfileState == null:
		return
	ProfileState.bus_grille_style = "chrome" if idx == 0 else "sport"
	_set_active_index(_grille_btns, idx)
	_commit_modular_change()


func _on_sun_visor_selected(idx: int) -> void:
	if _updating_ui or ProfileState == null:
		return
	ProfileState.bus_sun_visor_enabled = (idx == 0)
	_set_active_index(_visor_btns, idx)
	_commit_modular_change()


func _on_led_board_selected(idx: int) -> void:
	if _updating_ui or ProfileState == null:
		return
	ProfileState.bus_led_board_enabled = (idx == 0)
	_set_active_index(_led_board_btns, idx)
	_commit_modular_change()


func _on_wheel_rim_selected(idx: int) -> void:
	if _updating_ui or ProfileState == null:
		return
	ProfileState.bus_wheel_rim_style = "alcoa" if idx == 0 else "standard"
	_set_active_index(_rim_btns, idx)
	_commit_modular_change()


func _on_dash_trim_selected(idx: int) -> void:
	if _updating_ui or ProfileState == null:
		return
	ProfileState.bus_dash_trim_style = "wood" if idx == 0 else "carbon"
	_set_active_index(_dash_trim_btns, idx)
	_commit_modular_change()


# --- Tab 2 Handlers (Graphics & Environment) ---

func _on_quality_selected(idx: int) -> void:
	if _updating_ui or ProfileState == null:
		return
	var clamped: int = clampi(idx, 0, 2)
	ProfileState.graphics_quality = _index_to_quality(clamped)
	_set_active_index(_quality_btns, clamped)
	_commit_settings_change()


func _on_weather_selected(idx: int) -> void:
	if _updating_ui:
		return
	var is_wet: bool = (idx == 1)
	_current_wet_enabled = is_wet
	_set_active_index(_weather_btns, 1 if is_wet else 0)
	if EventBus != null:
		EventBus.weather_changed.emit(
			"wet_after_rain" if is_wet else "dry_sunny",
			0.85 if is_wet else 0.0
		)


func _on_time_preset_selected(idx: int) -> void:
	if _updating_ui:
		return
	var preset: int = clampi(idx, GameConstants.TimePreset.DAY, GameConstants.TimePreset.NIGHT)
	_current_time_preset = preset
	_set_active_index(_time_preset_btns, preset)
	if EventBus != null:
		EventBus.sandbox_time_preset_requested.emit(preset)


func _on_event_weather_changed(weather_id: String, rain_intensity: float) -> void:
	var clean_id: String = weather_id.strip_edges().to_lower()
	_current_wet_enabled = (rain_intensity > 0.15) or (clean_id == "wet_after_rain" and rain_intensity >= 0.0)
	_set_active_index(_weather_btns, 1 if _current_wet_enabled else 0)


func _on_event_time_of_day_changed(hour_24: float) -> void:
	if hour_24 >= 19.5 or hour_24 < 5.0:
		_current_time_preset = GameConstants.TimePreset.NIGHT
	elif hour_24 >= 15.5:
		_current_time_preset = GameConstants.TimePreset.SUNSET
	else:
		_current_time_preset = GameConstants.TimePreset.DAY
	_set_active_index(_time_preset_btns, _current_time_preset)


# --- Footer Handlers ---

func _on_rescue_pressed() -> void:
	close_modal()
	if EventBus != null:
		EventBus.sandbox_rescue_requested.emit()


func _on_reset_defaults_pressed() -> void:
	if ProfileState == null:
		return
	ProfileState.reset_to_defaults()
	_sync_from_profile()
	_commit_modular_change()
