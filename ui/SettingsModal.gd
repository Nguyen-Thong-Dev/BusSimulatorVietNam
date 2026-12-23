class_name SettingsModal
extends Control

# Compact Zero-Scroll 3-Tab Settings, Bus Specs & Dynamic Load Modal (v0.1.15)
# - PROCESS_MODE_ALWAYS (pauses gameplay tree cleanly while open)
# - Fits 680 x 460 centered cleanly inside 16:9 (1280x720) & 19.5:9 (1560x720)
# - Tab 0 (TAB_DRIVING): Steering mode, Gearbox, Mirrors/PiP/Seat/HUD/Telemetry toggles, Volume, Rescue
# - Tab 1 (TAB_SPECS_LOAD): Live BlueSky 45 specs, dynamic load (Passengers/Luggage/Fuel), Assists (ABS/TCS/ESC/Hill/Auto-Kneel) & Livery switcher
# - Tab 2 (TAB_GRAPHICS): Graphics quality, Anti-Aliasing (Tat/FXAA/MSAA 2x/MSAA 2x+FXAA), Weather, Time, Zone teleport

signal modal_visibility_changed(is_open: bool)

const TAB_DRIVING: int = 0
const TAB_SPECS_LOAD: int = 1
const TAB_GRAPHICS: int = 2

const ZONE_IDS: Array[String] = ["yard", "bumps", "mountain", "highway"]
const AA_MODES: Array[String] = ["off", "fxaa", "msaa_2x", "msaa_2x_fxaa"]
const VOLUME_PRESETS: Array[float] = [0.0, 0.40, 0.85, 1.0]
const PASSENGER_PRESETS: Array[int] = [0, 15, 28, 45]
const LUGGAGE_PRESETS: Array[float] = [0.0, 420.0, 900.0]
const FUEL_PRESETS: Array[float] = [0.25, 0.50, 0.85, 1.0]

var _bus_ref: Node = null
var _backdrop: ColorRect = null
var _card: PanelContainer = null
var _spec_panel: PanelContainer = null

var _tab_btns: Array[Button] = []
var _tab_pages: Array[Control] = []
var _active_tab: int = TAB_DRIVING

# Tab 0: Driving controls
var _steer_btns: Array[Button] = []
var _gearbox_btns: Array[Button] = []
var _volume_btns: Array[Button] = []
var _btn_mirrors: Button = null
var _btn_pip_mirror: Button = null
var _btn_seat_susp: Button = null
var _btn_hide_aux: Button = null
var _btn_telemetry: Button = null

# Tab 1: Specs, Dynamic Load, Assists & Livery
var _lbl_spec_name: Label = null
var _lbl_spec_engine: Label = null
var _lbl_spec_drive: Label = null
var _lbl_spec_dims: Label = null
var _lbl_spec_mass: Label = null
var _lbl_pax_val: Label = null
var _lbl_livery_status: Label = null
var _pax_btns: Array[Button] = []
var _luggage_btns: Array[Button] = []
var _fuel_btns: Array[Button] = []
var _btn_abs: Button = null
var _btn_tcs: Button = null
var _btn_esc: Button = null
var _btn_hill: Button = null
var _btn_auto_kneel: Button = null
var _livery_btns: Array[Button] = []
var _user_livery_cursor: int = 0

# Tab 2: Graphics & Environment
var _quality_btns: Array[Button] = []
var _aa_btns: Array[Button] = []
var _weather_btns: Array[Button] = []
var _time_preset_btns: Array[Button] = []
var _zone_btns: Array[Button] = []
var _current_wet_enabled: bool = false
var _current_time_preset: int = GameConstants.TimePreset.DAY
var _current_zone_idx: int = 0

var _all_styled_buttons: Array[Button] = []
var _updating_ui: bool = false

var _sb_card: StyleBoxFlat = null
var _sb_spec_box: StyleBoxFlat = null
var _sb_tab_normal: StyleBoxFlat = null
var _sb_tab_active: StyleBoxFlat = null
var _sb_btn_normal: StyleBoxFlat = null
var _sb_btn_active: StyleBoxFlat = null
var _sb_btn_hover: StyleBoxFlat = null
var _sb_btn_toggle_on: StyleBoxFlat = null
var _sb_btn_primary: StyleBoxFlat = null
var _sb_btn_danger: StyleBoxFlat = null
var _sb_btn_rescue: StyleBoxFlat = null


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_STOP
	visible = false
	_init_styles()
	_build_ui()
	_connect_signals()
	select_tab(TAB_DRIVING)
	_sync_from_profile()


func _exit_tree() -> void:
	_disconnect_signals()
	if visible and is_inside_tree() and get_tree() != null:
		get_tree().paused = false
	if _card != null and is_instance_valid(_card):
		_card.remove_theme_stylebox_override("panel")
	if _spec_panel != null and is_instance_valid(_spec_panel):
		_spec_panel.remove_theme_stylebox_override("panel")
	for b: Button in _all_styled_buttons:
		if b != null and is_instance_valid(b):
			b.remove_theme_stylebox_override("normal")
			b.remove_theme_stylebox_override("hover")
			b.remove_theme_stylebox_override("pressed")
	_all_styled_buttons.clear()
	_tab_btns.clear()
	_tab_pages.clear()
	_steer_btns.clear()
	_gearbox_btns.clear()
	_volume_btns.clear()
	_pax_btns.clear()
	_luggage_btns.clear()
	_fuel_btns.clear()
	_livery_btns.clear()
	_quality_btns.clear()
	_aa_btns.clear()
	_weather_btns.clear()
	_time_preset_btns.clear()
	_zone_btns.clear()
	_btn_abs = null
	_btn_tcs = null
	_btn_esc = null
	_btn_hill = null
	_btn_auto_kneel = null
	_bus_ref = null
	_sb_card = null
	_sb_spec_box = null
	_sb_tab_normal = null
	_sb_tab_active = null
	_sb_btn_normal = null
	_sb_btn_active = null
	_sb_btn_hover = null
	_sb_btn_toggle_on = null
	_sb_btn_primary = null
	_sb_btn_danger = null
	_sb_btn_rescue = null


func bind_bus(bus_ctrl: Node) -> void:
	_bus_ref = bus_ctrl
	_refresh_specs_and_load_ui()


func select_tab(tab_idx: int) -> void:
	_active_tab = clampi(tab_idx, TAB_DRIVING, TAB_GRAPHICS)
	for i: int in range(_tab_pages.size()):
		if _tab_pages[i] != null:
			_tab_pages[i].visible = (i == _active_tab)
	for i: int in range(_tab_btns.size()):
		var is_sel: bool = (i == _active_tab)
		_tab_btns[i].add_theme_stylebox_override("normal", _sb_tab_active if is_sel else _sb_tab_normal)
		_tab_btns[i].add_theme_stylebox_override("hover", _sb_tab_active if is_sel else _sb_btn_hover)
	if _active_tab == TAB_SPECS_LOAD:
		_refresh_specs_and_load_ui()


func is_open() -> bool:
	return visible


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


func _connect_signals() -> void:
	if EventBus == null:
		return
	if not EventBus.weather_changed.is_connected(_on_event_weather_changed):
		EventBus.weather_changed.connect(_on_event_weather_changed)
	if not EventBus.time_of_day_changed.is_connected(_on_event_time_of_day_changed):
		EventBus.time_of_day_changed.connect(_on_event_time_of_day_changed)
	if not EventBus.bus_specs_updated.is_connected(_on_bus_specs_updated):
		EventBus.bus_specs_updated.connect(_on_bus_specs_updated)
	if not EventBus.bus_load_changed.is_connected(_on_bus_load_changed):
		EventBus.bus_load_changed.connect(_on_bus_load_changed)
	if not EventBus.bus_livery_changed.is_connected(_on_bus_livery_changed):
		EventBus.bus_livery_changed.connect(_on_bus_livery_changed)


func _disconnect_signals() -> void:
	if EventBus == null:
		return
	if EventBus.weather_changed.is_connected(_on_event_weather_changed):
		EventBus.weather_changed.disconnect(_on_event_weather_changed)
	if EventBus.time_of_day_changed.is_connected(_on_event_time_of_day_changed):
		EventBus.time_of_day_changed.disconnect(_on_event_time_of_day_changed)
	if EventBus.bus_specs_updated.is_connected(_on_bus_specs_updated):
		EventBus.bus_specs_updated.disconnect(_on_bus_specs_updated)
	if EventBus.bus_load_changed.is_connected(_on_bus_load_changed):
		EventBus.bus_load_changed.disconnect(_on_bus_load_changed)
	if EventBus.bus_livery_changed.is_connected(_on_bus_livery_changed):
		EventBus.bus_livery_changed.disconnect(_on_bus_livery_changed)


func _init_styles() -> void:
	_sb_card = StyleBoxFlat.new()
	_sb_card.bg_color = Color(0.06, 0.09, 0.14, 0.96)
	_sb_card.border_color = Color(0.32, 0.52, 0.72, 0.90)
	_sb_card.set_border_width_all(2)
	_sb_card.set_corner_radius_all(12)
	_sb_card.content_margin_left = 16.0
	_sb_card.content_margin_right = 16.0
	_sb_card.content_margin_top = 12.0
	_sb_card.content_margin_bottom = 12.0

	_sb_spec_box = StyleBoxFlat.new()
	_sb_spec_box.bg_color = Color(0.09, 0.13, 0.20, 0.94)
	_sb_spec_box.border_color = Color(0.26, 0.42, 0.58, 0.78)
	_sb_spec_box.set_border_width_all(1)
	_sb_spec_box.set_corner_radius_all(8)
	_sb_spec_box.content_margin_left = 10.0
	_sb_spec_box.content_margin_right = 10.0
	_sb_spec_box.content_margin_top = 6.0
	_sb_spec_box.content_margin_bottom = 6.0

	_sb_tab_normal = _make_btn_style(Color(0.10, 0.14, 0.21, 0.92), Color(0.26, 0.36, 0.48, 0.76), 7, 8.0, 4.0)
	_sb_tab_active = _make_btn_style(Color(0.14, 0.42, 0.64, 1.0), Color(0.46, 0.88, 1.0, 1.0), 7, 8.0, 4.0)
	_sb_btn_normal = _make_btn_style(Color(0.12, 0.17, 0.24, 0.95), Color(0.28, 0.38, 0.50, 0.80), 6, 8.0, 4.0)
	_sb_btn_hover = _make_btn_style(Color(0.18, 0.25, 0.35, 0.98), Color(0.45, 0.62, 0.78, 0.90), 6, 8.0, 4.0)
	_sb_btn_active = _make_btn_style(Color(0.12, 0.44, 0.66, 1.0), Color(0.42, 0.84, 1.0, 1.0), 6, 8.0, 4.0)
	_sb_btn_toggle_on = _make_btn_style(Color(0.11, 0.46, 0.32, 1.0), Color(0.36, 0.92, 0.64, 1.0), 6, 8.0, 4.0)
	_sb_btn_primary = _make_btn_style(Color(0.11, 0.52, 0.34, 1.0), Color(0.34, 0.90, 0.62, 1.0), 7, 10.0, 5.0)
	_sb_btn_danger = _make_btn_style(Color(0.48, 0.16, 0.18, 1.0), Color(0.96, 0.42, 0.42, 1.0), 7, 10.0, 5.0)
	_sb_btn_rescue = _make_btn_style(Color(0.48, 0.30, 0.08, 1.0), Color(1.0, 0.78, 0.28, 1.0), 7, 10.0, 5.0)


func _make_btn_style(bg: Color, border: Color, radius: int = 6, pad_x: float = 8.0, pad_y: float = 4.0) -> StyleBoxFlat:
	var sb: StyleBoxFlat = StyleBoxFlat.new()
	sb.bg_color = bg
	sb.border_color = border
	sb.set_border_width_all(1)
	sb.set_corner_radius_all(radius)
	sb.content_margin_left = pad_x
	sb.content_margin_right = pad_x
	sb.content_margin_top = pad_y
	sb.content_margin_bottom = pad_y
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
	_card.custom_minimum_size = Vector2(680.0, 460.0)
	_card.add_theme_stylebox_override("panel", _sb_card)
	center.add_child(_card)

	var root_vbox: VBoxContainer = VBoxContainer.new()
	root_vbox.add_theme_constant_override("separation", 8)
	_card.add_child(root_vbox)

	# --- Header ---
	var header: HBoxContainer = HBoxContainer.new()
	header.add_theme_constant_override("separation", 8)
	root_vbox.add_child(header)

	var icon: VectorIconDrawer = VectorIconDrawer.new()
	icon.icon_name = "settings"
	icon.icon_color = Color(0.46, 0.86, 1.0, 1.0)
	icon.custom_minimum_size = Vector2(22.0, 22.0)
	header.add_child(icon)

	var title: Label = Label.new()
	title.text = "CAI DAT & THONG SO XE KHACH"
	title.add_theme_font_size_override("font_size", 15)
	title.add_theme_color_override("font_color", Color(0.95, 0.98, 1.0, 1.0))
	title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	header.add_child(title)

	var close_x: Button = _create_styled_button("X", _sb_btn_normal, 34.0, 28.0, 12)
	close_x.pressed.connect(close_modal)
	header.add_child(close_x)

	# --- 3-Tab Switcher Bar ---
	var tab_bar: HBoxContainer = HBoxContainer.new()
	tab_bar.add_theme_constant_override("separation", 6)
	root_vbox.add_child(tab_bar)

	var tab_titles: Array[String] = ["LAI XE", "THONG SO & TAI TRONG", "DO HOA & MOI TRUONG"]
	for ti: int in range(tab_titles.size()):
		var tb: Button = _create_styled_button(tab_titles[ti], _sb_tab_normal, 120.0, 32.0, 12)
		tb.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		tb.pressed.connect(select_tab.bind(ti))
		tab_bar.add_child(tb)
		_tab_btns.append(tb)

	var sep_top: HSeparator = HSeparator.new()
	root_vbox.add_child(sep_top)

	# --- Tab Content Stack ---
	var content_holder: VBoxContainer = VBoxContainer.new()
	content_holder.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	content_holder.size_flags_vertical = Control.SIZE_EXPAND_FILL
	root_vbox.add_child(content_holder)

	_tab_pages.append(_build_tab_driving(content_holder))
	_tab_pages.append(_build_tab_specs_load(content_holder))
	_tab_pages.append(_build_tab_graphics(content_holder))

	var sep_bot: HSeparator = HSeparator.new()
	root_vbox.add_child(sep_bot)

	# --- Footer ---
	var footer: HBoxContainer = HBoxContainer.new()
	footer.add_theme_constant_override("separation", 10)
	root_vbox.add_child(footer)

	var btn_resume: Button = _create_styled_button("Tiep tuc", _sb_btn_primary, 180.0, 36.0, 13)
	btn_resume.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	btn_resume.pressed.connect(close_modal)
	footer.add_child(btn_resume)

	var btn_reset: Button = _create_styled_button("Dat lai mac dinh", _sb_btn_danger, 160.0, 36.0, 13)
	btn_reset.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	btn_reset.pressed.connect(_on_reset_defaults_pressed)
	footer.add_child(btn_reset)


func _build_tab_driving(parent: Control) -> Control:
	var box: VBoxContainer = VBoxContainer.new()
	box.name = "DrivingTab"
	box.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	box.size_flags_vertical = Control.SIZE_EXPAND_FILL
	box.add_theme_constant_override("separation", 10)
	parent.add_child(box)

	_steer_btns = _add_segmented_row(box, "Che do lai", ["Vo lang", "Phim", "Nghieng"], _on_steer_mode_selected, 34.0, 148.0)
	_gearbox_btns = _add_segmented_row(box, "Hop so", ["Tu dong", "So san"], _on_gearbox_mode_selected, 34.0, 148.0)

	# Toggle Row A: Guong 3D | Guong phu PiP Phai | Ghe hoi 1P
	var row_a: HBoxContainer = HBoxContainer.new()
	row_a.add_theme_constant_override("separation", 8)
	box.add_child(row_a)
	_btn_mirrors = _create_toggle_button("Guong 3D", _on_toggle_mirrors)
	_btn_pip_mirror = _create_toggle_button("Guong phu PiP Phai", _on_toggle_pip_mirror)
	_btn_seat_susp = _create_toggle_button("Ghe hoi 1P", _on_toggle_seat_susp)
	row_a.add_child(_btn_mirrors)
	row_a.add_child(_btn_pip_mirror)
	row_a.add_child(_btn_seat_susp)

	# Toggle Row B: An HUD phu 1P | Telemetry Vat ly
	var row_b: HBoxContainer = HBoxContainer.new()
	row_b.add_theme_constant_override("separation", 8)
	box.add_child(row_b)
	_btn_hide_aux = _create_toggle_button("An HUD phu 1P", _on_toggle_hide_aux)
	_btn_telemetry = _create_toggle_button("Telemetry Vat ly", _on_toggle_telemetry)
	row_b.add_child(_btn_hide_aux)
	row_b.add_child(_btn_telemetry)

	_volume_btns = _add_segmented_row(box, "Am luong", ["0%", "40%", "85%", "100%"], _on_volume_selected, 34.0, 148.0)

	# Rescue action button
	var btn_rescue: Button = _create_styled_button("Cuu ho xe len lan duong (Rescue)", _sb_btn_rescue, 240.0, 36.0, 13)
	btn_rescue.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	btn_rescue.pressed.connect(_on_rescue_pressed)
	box.add_child(btn_rescue)

	return box


func _build_tab_specs_load(parent: Control) -> Control:
	var box: VBoxContainer = VBoxContainer.new()
	box.name = "SpecsLoadTab"
	box.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	box.size_flags_vertical = Control.SIZE_EXPAND_FILL
	box.add_theme_constant_override("separation", 5)
	parent.add_child(box)

	# Compact Spec Sheet Panel
	_spec_panel = PanelContainer.new()
	_spec_panel.add_theme_stylebox_override("panel", _sb_spec_box)
	box.add_child(_spec_panel)

	var spec_v: VBoxContainer = VBoxContainer.new()
	spec_v.add_theme_constant_override("separation", 1)
	_spec_panel.add_child(spec_v)

	_lbl_spec_name = _make_spec_label("BlueSky 45 Touring (BS-120S) | Treo: Bau hoi ECAS 6 bong", 12, Color(0.54, 0.88, 1.0))
	_lbl_spec_engine = _make_spec_label("Dong co: BS-D950 9.5L I6 Turbo Intercooler - 375 HP / 1,800 Nm", 11, Color(0.92, 0.96, 1.0))
	_lbl_spec_drive = _make_spec_label("Truyen dong: Cau sau day RWD - BS-6MT 6 cap", 11, Color(0.84, 0.90, 0.96))
	_lbl_spec_dims = _make_spec_label("Kich thuoc & Truc: 12.18x2.50x3.56m | Truc 6.20m | Lop 295/80R22.5", 11, Color(0.76, 0.84, 0.92))
	_lbl_spec_mass = _make_spec_label("Trong luong dong: Tu trong 12,800 kg + Tai 2,511 kg = Tong 15,311 kg / 17,200 kg", 11, Color(1.0, 0.88, 0.44))
	spec_v.add_child(_lbl_spec_name)
	spec_v.add_child(_lbl_spec_engine)
	spec_v.add_child(_lbl_spec_drive)
	spec_v.add_child(_lbl_spec_dims)
	spec_v.add_child(_lbl_spec_mass)

	# Dynamic Load Row 1: Hanh khach (presets + -5 / +5 stepper)
	var pax_row: HBoxContainer = HBoxContainer.new()
	pax_row.add_theme_constant_override("separation", 6)
	box.add_child(pax_row)

	var pax_lbl: Label = Label.new()
	pax_lbl.text = "Hanh khach"
	pax_lbl.custom_minimum_size = Vector2(102.0, 0.0)
	pax_lbl.add_theme_font_size_override("font_size", 12)
	pax_lbl.add_theme_color_override("font_color", Color(0.86, 0.91, 0.96))
	pax_row.add_child(pax_lbl)

	var pax_labels: Array[String] = ["0", "15", "28", "45"]
	for pi: int in range(pax_labels.size()):
		var pb: Button = _create_styled_button(pax_labels[pi], _sb_btn_normal, 46.0, 26.0, 12)
		pb.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		pb.pressed.connect(_on_pax_preset_selected.bind(pi))
		pax_row.add_child(pb)
		_pax_btns.append(pb)

	var btn_pax_minus: Button = _create_styled_button("-5", _sb_btn_normal, 42.0, 26.0, 12)
	btn_pax_minus.pressed.connect(_on_pax_step.bind(-5))
	pax_row.add_child(btn_pax_minus)

	var btn_pax_plus: Button = _create_styled_button("+5", _sb_btn_normal, 42.0, 26.0, 12)
	btn_pax_plus.pressed.connect(_on_pax_step.bind(5))
	pax_row.add_child(btn_pax_plus)

	_lbl_pax_val = Label.new()
	_lbl_pax_val.text = "28/45 khach"
	_lbl_pax_val.custom_minimum_size = Vector2(78.0, 0.0)
	_lbl_pax_val.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	_lbl_pax_val.add_theme_font_size_override("font_size", 11)
	_lbl_pax_val.add_theme_color_override("font_color", Color(0.56, 0.92, 1.0))
	pax_row.add_child(_lbl_pax_val)

	# Dynamic Load Row 2 & 3: Hanh ly cop & Nhien lieu
	_luggage_btns = _add_segmented_row(box, "Hanh ly cop", ["0 kg", "420 kg", "900 kg"], _on_luggage_selected, 26.0, 102.0)
	_fuel_btns = _add_segmented_row(box, "Nhien lieu", ["25%", "50%", "85%", "100%"], _on_fuel_selected, 26.0, 102.0)

	# Driver Assist Toggles Row (5 compact toggles fitting zero-scroll inside 680x460)
	var assist_row: HBoxContainer = HBoxContainer.new()
	assist_row.add_theme_constant_override("separation", 6)
	box.add_child(assist_row)
	_btn_abs = _create_toggle_button("ABS", _on_toggle_abs, 26.0, 11)
	_btn_abs.custom_minimum_size = Vector2(68.0, 26.0)
	_btn_abs.size_flags_horizontal = Control.SIZE_FILL
	_btn_tcs = _create_toggle_button("TCS", _on_toggle_tcs, 26.0, 11)
	_btn_tcs.custom_minimum_size = Vector2(68.0, 26.0)
	_btn_tcs.size_flags_horizontal = Control.SIZE_FILL
	_btn_esc = _create_toggle_button("ESC", _on_toggle_esc, 26.0, 11)
	_btn_esc.custom_minimum_size = Vector2(68.0, 26.0)
	_btn_esc.size_flags_horizontal = Control.SIZE_FILL
	_btn_hill = _create_toggle_button("Ngang doc", _on_toggle_hill, 26.0, 11)
	_btn_auto_kneel = _create_toggle_button("Tu ha gam", _on_toggle_auto_kneel, 26.0, 11)
	assist_row.add_child(_btn_abs)
	assist_row.add_child(_btn_tcs)
	assist_row.add_child(_btn_esc)
	assist_row.add_child(_btn_hill)
	assist_row.add_child(_btn_auto_kneel)

	# Livery Quick-Switcher Row
	_livery_btns = _add_segmented_row(
		box,
		"Skin / Livery",
		["Mac dinh BlueSky", "Khung UV Template", "Skin PNG user://"],
		_on_livery_selected,
		26.0,
		102.0
	)

	_lbl_livery_status = _make_spec_label("Skin dang dung: Mac dinh BlueSky", 10, Color(0.66, 0.80, 0.92))
	box.add_child(_lbl_livery_status)

	return box


func _build_tab_graphics(parent: Control) -> Control:
	var box: VBoxContainer = VBoxContainer.new()
	box.name = "GraphicsEnvTab"
	box.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	box.size_flags_vertical = Control.SIZE_EXPAND_FILL
	box.add_theme_constant_override("separation", 7)
	parent.add_child(box)

	var gfx_hint: Label = Label.new()
	gfx_hint.text = "Tuy chinh chat luong do hoa, khu rang cua, mat duong, khung gio va khu vuc tuyen duong:"
	gfx_hint.add_theme_font_size_override("font_size", 12)
	gfx_hint.add_theme_color_override("font_color", Color(0.62, 0.84, 0.98, 1.0))
	box.add_child(gfx_hint)

	_quality_btns = _add_segmented_row(box, "Chat luong do hoa", ["Thap", "Vua", "Cao"], _on_quality_selected, 32.0, 168.0)
	_aa_btns = _add_segmented_row(box, "Khu rang cua", ["Tat", "FXAA", "MSAA 2x", "MSAA 2x+FXAA"], _on_aa_selected, 32.0, 168.0, 11)
	_weather_btns = _add_segmented_row(box, "Mat duong & Thoi tiet", ["Kho rao", "Uot sau mua"], _on_weather_selected, 32.0, 168.0)
	_time_preset_btns = _add_segmented_row(box, "Khung gio", ["Ngay", "Chieu", "Dem"], _on_time_preset_selected, 32.0, 168.0)
	_zone_btns = _add_segmented_row(box, "Khu vuc ban do", ["Ben xe", "Duong xoc", "Doc deo", "Quoc lo"], _on_zone_selected, 32.0, 168.0)

	var gfx_note: Label = Label.new()
	gfx_note.text = "Khu rang cua hoat dong ca iOS (Metal) & Android (Vulkan). Doi Chat luong tu goi y AA, van chinh tay tu do."
	gfx_note.add_theme_font_size_override("font_size", 11)
	gfx_note.add_theme_color_override("font_color", Color(0.68, 0.76, 0.84, 0.92))
	box.add_child(gfx_note)

	return box


func _make_spec_label(text: String, font_size: int, col: Color) -> Label:
	var lbl: Label = Label.new()
	lbl.text = text
	lbl.add_theme_font_size_override("font_size", font_size)
	lbl.add_theme_color_override("font_color", col)
	return lbl


func _add_segmented_row(
	parent: VBoxContainer,
	label_text: String,
	options: Array[String],
	callback: Callable,
	btn_height: float = 34.0,
	label_w: float = 160.0,
	font_sz: int = 12
) -> Array[Button]:
	var row: HBoxContainer = HBoxContainer.new()
	row.add_theme_constant_override("separation", 8)
	parent.add_child(row)

	var lbl: Label = Label.new()
	lbl.text = label_text
	lbl.custom_minimum_size = Vector2(label_w, 0.0)
	lbl.add_theme_font_size_override("font_size", 12)
	lbl.add_theme_color_override("font_color", Color(0.86, 0.91, 0.96, 1.0))
	row.add_child(lbl)

	var group: HBoxContainer = HBoxContainer.new()
	group.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	group.add_theme_constant_override("separation", 6)
	row.add_child(group)

	var btns: Array[Button] = []
	for idx: int in range(options.size()):
		var b: Button = _create_styled_button(options[idx], _sb_btn_normal, 54.0, btn_height, font_sz)
		b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		b.pressed.connect(callback.bind(idx))
		group.add_child(b)
		btns.append(b)
	return btns


func _create_toggle_button(label_text: String, callback: Callable, btn_h: float = 34.0, font_sz: int = 12) -> Button:
	var btn: Button = _create_styled_button(label_text, _sb_btn_normal, 80.0, btn_h, font_sz)
	btn.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	btn.pressed.connect(callback)
	return btn


func _create_styled_button(text: String, style: StyleBoxFlat, min_w: float, min_h: float, font_sz: int = 12) -> Button:
	var btn: Button = Button.new()
	btn.text = text
	btn.focus_mode = Control.FOCUS_NONE
	btn.custom_minimum_size = Vector2(min_w, min_h)
	btn.add_theme_font_size_override("font_size", font_sz)
	btn.add_theme_color_override("font_color", Color(0.95, 0.98, 1.0, 1.0))
	btn.add_theme_color_override("font_hover_color", Color(1.0, 1.0, 1.0, 1.0))
	btn.add_theme_color_override("font_pressed_color", Color(1.0, 0.95, 0.80, 1.0))
	btn.add_theme_stylebox_override("normal", style)
	btn.add_theme_stylebox_override("hover", _sb_btn_hover if style == _sb_btn_normal else style)
	btn.add_theme_stylebox_override("pressed", _sb_btn_active if style == _sb_btn_normal else style)
	_all_styled_buttons.append(btn)
	return btn


func _set_active_index(btns: Array[Button], active_idx: int) -> void:
	for i: int in range(btns.size()):
		var is_sel: bool = (i == active_idx)
		btns[i].add_theme_stylebox_override("normal", _sb_btn_active if is_sel else _sb_btn_normal)
		btns[i].add_theme_stylebox_override("hover", _sb_btn_active if is_sel else _sb_btn_hover)


func _set_toggle_visual(btn: Button, base_text: String, is_on: bool) -> void:
	if btn == null:
		return
	btn.text = "%s: %s" % [base_text, "BAT" if is_on else "TAT"]
	btn.add_theme_stylebox_override("normal", _sb_btn_toggle_on if is_on else _sb_btn_normal)
	btn.add_theme_stylebox_override("hover", _sb_btn_toggle_on if is_on else _sb_btn_hover)


func _sync_from_profile() -> void:
	_updating_ui = true
	if ProfileState != null:
		# Tab 0
		_set_active_index(_steer_btns, clampi(ProfileState.steering_mode, 0, 2))
		_set_active_index(_gearbox_btns, clampi(ProfileState.gearbox_mode, 0, 1))
		_set_toggle_visual(_btn_mirrors, "Guong 3D", ProfileState.mirrors_enabled)
		_set_toggle_visual(_btn_pip_mirror, "Guong phu PiP Phai", ProfileState.right_pip_mirror_enabled)
		_set_toggle_visual(_btn_seat_susp, "Ghe hoi 1P", ProfileState.cockpit_seat_suspension)
		_set_toggle_visual(_btn_hide_aux, "An HUD phu 1P", ProfileState.hide_aux_hud_in_cockpit)
		_set_toggle_visual(_btn_telemetry, "Telemetry Vat ly", ProfileState.telemetry_overlay_enabled)
		_set_active_index(_volume_btns, _nearest_float_idx(VOLUME_PRESETS, ProfileState.master_volume))

		# Tab 1
		_set_toggle_visual(_btn_abs, "ABS", ProfileState.abs_enabled)
		_set_toggle_visual(_btn_tcs, "TCS", ProfileState.tcs_enabled)
		_set_toggle_visual(_btn_esc, "ESC", _get_profile_esc_enabled())
		_set_toggle_visual(_btn_hill, "Ngang doc", ProfileState.hill_assist_enabled)
		_set_toggle_visual(_btn_auto_kneel, "Tu ha gam", ProfileState.auto_kneel_on_door)

		var pax_idx: int = PASSENGER_PRESETS.find(ProfileState.passenger_count)
		_set_active_index(_pax_btns, pax_idx)
		_set_active_index(_luggage_btns, _nearest_float_idx(LUGGAGE_PRESETS, ProfileState.luggage_mass_kg))
		_set_active_index(_fuel_btns, _nearest_float_idx(FUEL_PRESETS, ProfileState.fuel_fill_ratio))
		_sync_livery_selection_ui(ProfileState.active_livery_path)

		# Tab 2
		_set_active_index(_quality_btns, _quality_to_index(ProfileState.graphics_quality))
		var raw_aa: Variant = ProfileState.get("anti_aliasing_mode")
		var cur_aa: String = str(raw_aa) if (raw_aa != null and not str(raw_aa).strip_edges().is_empty()) else _recommended_aa_for_quality(ProfileState.graphics_quality)
		_set_active_index(_aa_btns, _aa_mode_to_index(cur_aa))

	_set_active_index(_weather_btns, 1 if _current_wet_enabled else 0)
	_set_active_index(_time_preset_btns, _current_time_preset)
	_set_active_index(_zone_btns, _current_zone_idx)
	_refresh_specs_and_load_ui()
	_updating_ui = false


func _refresh_specs_and_load_ui() -> void:
	var bus_name: String = "BlueSky 45 Touring (BS-120S)"
	var engine_str: String = "BS-D950 9.5L I6 Turbo Intercooler - 375 HP / 1,800 Nm"
	var drive_str: String = "Cau sau day RWD - BS-6MT 6 cap"
	var dims_str: String = "12.18x2.50x3.56m | Truc 6.20m | Lop 295/80R22.5"
	var susp_str: String = "Bau hoi ECAS 6 bong"
	var curb_kg: float = 12800.0
	var gvw_cap_kg: float = 17200.0
	var fuel_cap_l: float = 380.0

	# 1. Try DataCatalog.get_default_bus() first
	var catalog_bus: Dictionary = DataCatalog.get_default_bus() if DataCatalog != null else {}
	if not catalog_bus.is_empty():
		bus_name = str(catalog_bus.get("name", catalog_bus.get("display_name", bus_name)))
		var mass_d: Variant = catalog_bus.get("mass_and_load", null)
		if mass_d is Dictionary:
			var md: Dictionary = mass_d as Dictionary
			curb_kg = float(md.get("curb_mass_kg", curb_kg))
			gvw_cap_kg = float(md.get("max_gvw_kg", gvw_cap_kg))
			fuel_cap_l = float(md.get("fuel_capacity_l", fuel_cap_l))
		if catalog_bus.has("curb_mass_kg"):
			curb_kg = float(catalog_bus["curb_mass_kg"])
		if catalog_bus.has("max_gvw_kg"):
			gvw_cap_kg = float(catalog_bus["max_gvw_kg"])
		elif catalog_bus.has("gvw_max_kg"):
			gvw_cap_kg = float(catalog_bus["gvw_max_kg"])
		if catalog_bus.has("fuel_capacity_liters"):
			fuel_cap_l = float(catalog_bus["fuel_capacity_liters"])
		var eng_d: Variant = catalog_bus.get("engine", null)
		if eng_d is Dictionary:
			var ed: Dictionary = eng_d as Dictionary
			var ename: String = str(ed.get("model", ed.get("label", ed.get("name", "BS-D950 9.5L I6 Turbo Intercooler"))))
			var ehp: int = int(round(float(ed.get("max_power_hp", ed.get("max_hp", 375)))))
			var enm: int = int(round(float(ed.get("max_torque_nm", 1800))))
			engine_str = "%s - %d HP / %d Nm" % [ename, ehp, enm]
		var drv_d: Variant = catalog_bus.get("drivetrain", null)
		if drv_d is Dictionary:
			var dd: Dictionary = drv_d as Dictionary
			var layout: String = str(dd.get("layout", dd.get("drive_layout", "RWD")))
			var gbox: String = str(dd.get("gearbox_model", dd.get("gearbox_name", "BS-6MT 6-Cap")))
			drive_str = "Cau sau day %s - %s" % [layout, gbox]
		var dim_d: Variant = catalog_bus.get("dimensions", null)
		if dim_d is Dictionary:
			var dmd: Dictionary = dim_d as Dictionary
			dims_str = "%.2fx%.2fx%.2fm | Truc %.2fm | Lop %s" % [
				float(dmd.get("length", 12.18)),
				float(dmd.get("width", 2.50)),
				float(dmd.get("height", 3.56)),
				float(dmd.get("wheelbase", 6.20)),
				str(dmd.get("tire_spec", "295/80R22.5")),
			]
		var susp_d: Variant = catalog_bus.get("suspension", null)
		if susp_d is Dictionary:
			susp_str = str((susp_d as Dictionary).get("system_name", susp_str))

	# 2. Override with live bus_ctrl.get_specs_summary() if bound
	if _bus_ref != null and is_instance_valid(_bus_ref) and _bus_ref.has_method("get_specs_summary"):
		var sv: Variant = _bus_ref.call("get_specs_summary")
		if sv is Dictionary and not (sv as Dictionary).is_empty():
			var sd: Dictionary = sv as Dictionary
			if sd.has("bus_name"):
				bus_name = str(sd["bus_name"])
			elif sd.has("display_name"):
				bus_name = str(sd["display_name"])
			elif sd.has("name"):
				bus_name = str(sd["name"])
			if sd.has("engine_summary"):
				engine_str = str(sd["engine_summary"])
			elif sd.has("engine_model"):
				engine_str = "%s - %d HP / %d Nm" % [
					str(sd["engine_model"]),
					int(round(float(sd.get("max_power_hp", 375)))),
					int(round(float(sd.get("max_torque_nm", 1800)))),
				]
			if sd.has("drivetrain_summary"):
				drive_str = str(sd["drivetrain_summary"])
			elif sd.has("gearbox_model"):
				drive_str = "Cau sau day %s - %s" % [
					str(sd.get("drivetrain_layout", "RWD")),
					str(sd["gearbox_model"]),
				]
			if sd.has("dimensions_summary"):
				dims_str = str(sd["dimensions_summary"])
			elif sd.has("length_m"):
				dims_str = "%.2fx%.2fx%.2fm | Truc %.2fm | Lop %s" % [
					float(sd.get("length_m", 12.18)),
					float(sd.get("width_m", 2.50)),
					float(sd.get("height_m", 3.56)),
					float(sd.get("wheelbase_m", 6.20)),
					str(sd.get("tire_spec", "295/80R22.5")),
				]
			if sd.has("suspension_summary"):
				susp_str = str(sd["suspension_summary"])
			elif sd.has("suspension_system"):
				susp_str = str(sd["suspension_system"])
			if sd.has("curb_mass_kg"):
				curb_kg = float(sd["curb_mass_kg"])
			if sd.has("max_gvw_kg"):
				gvw_cap_kg = float(sd["max_gvw_kg"])
			elif sd.has("gvw_max_kg"):
				gvw_cap_kg = float(sd["gvw_max_kg"])
			if sd.has("fuel_capacity_l"):
				fuel_cap_l = float(sd["fuel_capacity_l"])
			elif sd.has("fuel_capacity_liters"):
				fuel_cap_l = float(sd["fuel_capacity_liters"])

	var pax: int = ProfileState.passenger_count if ProfileState != null else 28
	var lug_kg: float = ProfileState.luggage_mass_kg if ProfileState != null else 420.0
	var fuel_r: float = ProfileState.fuel_fill_ratio if ProfileState != null else 0.85
	var pax_kg: float = float(pax) * GameConstants.PASSENGER_AVG_MASS_KG
	var fuel_kg: float = fuel_cap_l * fuel_r * GameConstants.DIESEL_DENSITY_KG_PER_L
	var payload_kg: float = pax_kg + lug_kg + fuel_kg
	var total_kg: float = curb_kg + payload_kg

	if _lbl_spec_name != null:
		_lbl_spec_name.text = "%s | Treo: %s" % [bus_name, susp_str]
	if _lbl_spec_engine != null:
		_lbl_spec_engine.text = "Dong co: %s" % engine_str
	if _lbl_spec_drive != null:
		_lbl_spec_drive.text = "Truyen dong: %s" % drive_str
	if _lbl_spec_dims != null:
		_lbl_spec_dims.text = "Kich thuoc & Truc: %s" % dims_str
	if _lbl_spec_mass != null:
		_lbl_spec_mass.text = "Trong luong dong: Tu trong %.0f kg + Tai %.0f kg = Tong %.0f kg / %.0f kg" % [
			curb_kg, payload_kg, total_kg, gvw_cap_kg
		]
	if _lbl_pax_val != null:
		_lbl_pax_val.text = "%d/45 khach" % pax


func _nearest_float_idx(arr: Array[float], value: float) -> int:
	var best_i: int = 0
	var best_d: float = 999999.0
	for i: int in range(arr.size()):
		var d: float = absf(arr[i] - value)
		if d < best_d:
			best_d = d
			best_i = i
	return best_i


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


func _recommended_aa_for_quality(quality: String) -> String:
	if ProfileState != null and ProfileState.has_method("get_recommended_aa_for_quality"):
		return str(ProfileState.call("get_recommended_aa_for_quality", quality))
	match quality.strip_edges().to_lower():
		"low":
			return "off"
		"medium":
			return "msaa_2x"
		_:
			return "msaa_2x_fxaa"


func _aa_mode_to_index(mode: String) -> int:
	var clean: String = mode.strip_edges().to_lower()
	var idx: int = AA_MODES.find(clean)
	return idx if idx >= 0 else 2


func _commit_settings_change() -> void:
	if ProfileState != null:
		ProfileState.save_profile()
	if EventBus != null:
		EventBus.settings_changed.emit()


func _apply_live_load_to_bus() -> void:
	if ProfileState == null:
		return
	if _bus_ref != null and is_instance_valid(_bus_ref) and _bus_ref.has_method("set_dynamic_load"):
		_bus_ref.call("set_dynamic_load", ProfileState.passenger_count, ProfileState.luggage_mass_kg, ProfileState.fuel_fill_ratio)
	_refresh_specs_and_load_ui()
	_commit_settings_change()


func _get_profile_esc_enabled() -> bool:
	if ProfileState == null:
		return true
	var raw_esc: Variant = ProfileState.get("esc_enabled")
	return true if raw_esc == null else bool(raw_esc)


func _call_set_driver_assists(target: Object, abs_on: bool, tcs_on: bool, hill_on: bool, esc_on: bool) -> void:
	if target == null or not target.has_method("set_driver_assists"):
		return
	var supports_esc: bool = false
	for m: Dictionary in target.get_method_list():
		if str(m.get("name", "")) == "set_driver_assists":
			var args: Variant = m.get("args", [])
			if args is Array and (args as Array).size() >= 4:
				supports_esc = true
			break
	if supports_esc:
		target.call("set_driver_assists", abs_on, tcs_on, hill_on, esc_on)
	else:
		target.call("set_driver_assists", abs_on, tcs_on, hill_on)


func _apply_driver_assists_to_bus() -> void:
	if ProfileState == null:
		return
	var esc_on: bool = _get_profile_esc_enabled()
	if _bus_ref != null and is_instance_valid(_bus_ref):
		if _bus_ref.has_method("set_driver_assists"):
			_call_set_driver_assists(_bus_ref, ProfileState.abs_enabled, ProfileState.tcs_enabled, ProfileState.hill_assist_enabled, esc_on)
		elif _bus_ref.has_method("get_physics"):
			var phys: Variant = _bus_ref.call("get_physics")
			if phys != null and is_instance_valid(phys) and (phys as Object).has_method("set_driver_assists"):
				_call_set_driver_assists(phys as Object, ProfileState.abs_enabled, ProfileState.tcs_enabled, ProfileState.hill_assist_enabled, esc_on)
	_commit_settings_change()


# --- Tab 0 Handlers ---

func _on_steer_mode_selected(idx: int) -> void:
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
	if _bus_ref != null and is_instance_valid(_bus_ref) and _bus_ref.has_method("set_gearbox_mode"):
		_bus_ref.call("set_gearbox_mode", ProfileState.gearbox_mode)
	_commit_settings_change()


func _on_toggle_mirrors() -> void:
	if _updating_ui or ProfileState == null:
		return
	ProfileState.mirrors_enabled = not ProfileState.mirrors_enabled
	_set_toggle_visual(_btn_mirrors, "Guong 3D", ProfileState.mirrors_enabled)
	_commit_settings_change()


func _on_toggle_pip_mirror() -> void:
	if _updating_ui or ProfileState == null:
		return
	ProfileState.right_pip_mirror_enabled = not ProfileState.right_pip_mirror_enabled
	_set_toggle_visual(_btn_pip_mirror, "Guong phu PiP Phai", ProfileState.right_pip_mirror_enabled)
	_commit_settings_change()


func _on_toggle_seat_susp() -> void:
	if _updating_ui or ProfileState == null:
		return
	ProfileState.cockpit_seat_suspension = not ProfileState.cockpit_seat_suspension
	_set_toggle_visual(_btn_seat_susp, "Ghe hoi 1P", ProfileState.cockpit_seat_suspension)
	_commit_settings_change()


func _on_toggle_hide_aux() -> void:
	if _updating_ui or ProfileState == null:
		return
	ProfileState.hide_aux_hud_in_cockpit = not ProfileState.hide_aux_hud_in_cockpit
	_set_toggle_visual(_btn_hide_aux, "An HUD phu 1P", ProfileState.hide_aux_hud_in_cockpit)
	_commit_settings_change()


func _on_toggle_telemetry() -> void:
	if _updating_ui or ProfileState == null:
		return
	ProfileState.telemetry_overlay_enabled = not ProfileState.telemetry_overlay_enabled
	_set_toggle_visual(_btn_telemetry, "Telemetry Vat ly", ProfileState.telemetry_overlay_enabled)
	_commit_settings_change()


func _on_volume_selected(idx: int) -> void:
	if _updating_ui or ProfileState == null:
		return
	var ci: int = clampi(idx, 0, VOLUME_PRESETS.size() - 1)
	ProfileState.master_volume = VOLUME_PRESETS[ci]
	_set_active_index(_volume_btns, ci)
	_commit_settings_change()


func _on_rescue_pressed() -> void:
	if EventBus != null:
		EventBus.sandbox_rescue_requested.emit()
	close_modal()


# --- Tab 1 Handlers ---

func _on_pax_preset_selected(idx: int) -> void:
	if _updating_ui or ProfileState == null:
		return
	var ci: int = clampi(idx, 0, PASSENGER_PRESETS.size() - 1)
	ProfileState.passenger_count = PASSENGER_PRESETS[ci]
	_set_active_index(_pax_btns, ci)
	_apply_live_load_to_bus()


func _on_pax_step(delta_pax: int) -> void:
	if _updating_ui or ProfileState == null:
		return
	ProfileState.passenger_count = clampi(ProfileState.passenger_count + delta_pax, 0, 45)
	_set_active_index(_pax_btns, PASSENGER_PRESETS.find(ProfileState.passenger_count))
	_apply_live_load_to_bus()


func _on_luggage_selected(idx: int) -> void:
	if _updating_ui or ProfileState == null:
		return
	var ci: int = clampi(idx, 0, LUGGAGE_PRESETS.size() - 1)
	ProfileState.luggage_mass_kg = LUGGAGE_PRESETS[ci]
	_set_active_index(_luggage_btns, ci)
	_apply_live_load_to_bus()


func _on_fuel_selected(idx: int) -> void:
	if _updating_ui or ProfileState == null:
		return
	var ci: int = clampi(idx, 0, FUEL_PRESETS.size() - 1)
	ProfileState.fuel_fill_ratio = FUEL_PRESETS[ci]
	_set_active_index(_fuel_btns, ci)
	_apply_live_load_to_bus()


func _on_toggle_abs() -> void:
	if _updating_ui or ProfileState == null:
		return
	ProfileState.abs_enabled = not ProfileState.abs_enabled
	_set_toggle_visual(_btn_abs, "ABS", ProfileState.abs_enabled)
	_apply_driver_assists_to_bus()


func _on_toggle_tcs() -> void:
	if _updating_ui or ProfileState == null:
		return
	ProfileState.tcs_enabled = not ProfileState.tcs_enabled
	_set_toggle_visual(_btn_tcs, "TCS", ProfileState.tcs_enabled)
	_apply_driver_assists_to_bus()


func _on_toggle_esc() -> void:
	if _updating_ui or ProfileState == null:
		return
	var next_esc: bool = not _get_profile_esc_enabled()
	ProfileState.set("esc_enabled", next_esc)
	_set_toggle_visual(_btn_esc, "ESC", next_esc)
	_apply_driver_assists_to_bus()


func _on_toggle_hill() -> void:
	if _updating_ui or ProfileState == null:
		return
	ProfileState.hill_assist_enabled = not ProfileState.hill_assist_enabled
	_set_toggle_visual(_btn_hill, "Ngang doc", ProfileState.hill_assist_enabled)
	_apply_driver_assists_to_bus()


func _on_toggle_auto_kneel() -> void:
	if _updating_ui or ProfileState == null:
		return
	ProfileState.auto_kneel_on_door = not ProfileState.auto_kneel_on_door
	_set_toggle_visual(_btn_auto_kneel, "Tu ha gam", ProfileState.auto_kneel_on_door)
	_commit_settings_change()


func _scan_user_livery_pngs() -> Array[String]:
	var found: Array[String] = []
	var abs_dir: String = ProjectSettings.globalize_path(GameConstants.LIVERY_USER_DIR)
	if abs_dir.is_empty():
		return found
	if not DirAccess.dir_exists_absolute(abs_dir):
		DirAccess.make_dir_recursive_absolute(abs_dir)
		return found
	var da: DirAccess = DirAccess.open(abs_dir)
	if da == null:
		return found
	da.include_navigational = false
	da.include_hidden = false
	if da.list_dir_begin() == OK:
		var fname: String = da.get_next()
		while not fname.is_empty():
			if not da.current_is_dir() and fname.to_lower().ends_with(".png"):
				found.append(GameConstants.LIVERY_USER_DIR.path_join(fname))
			fname = da.get_next()
		da.list_dir_end()
	found.sort()
	return found


func _sync_livery_selection_ui(path: String) -> void:
	var p: String = path.strip_edges()
	if p == GameConstants.TEMPLATE_LIVERY_PATH:
		_set_active_index(_livery_btns, 1)
		if _lbl_livery_status != null:
			_lbl_livery_status.text = "Skin dang dung: Khung UV Template (2048x2048)"
	elif p.begins_with(GameConstants.LIVERY_USER_DIR):
		_set_active_index(_livery_btns, 2)
		if _lbl_livery_status != null:
			_lbl_livery_status.text = "Skin dang dung: %s" % p.get_file()
	else:
		_set_active_index(_livery_btns, 0)
		if _lbl_livery_status != null:
			_lbl_livery_status.text = "Skin dang dung: Mac dinh BlueSky"


func _apply_livery_path(livery_path: String) -> void:
	var applied: bool = true
	if _bus_ref != null and is_instance_valid(_bus_ref) and _bus_ref.has_method("apply_custom_livery"):
		var res: Variant = _bus_ref.call("apply_custom_livery", livery_path)
		applied = bool(res)
	if applied and ProfileState != null:
		ProfileState.active_livery_path = livery_path
		_sync_livery_selection_ui(livery_path)
		_commit_settings_change()
	elif not applied and _lbl_livery_status != null:
		_lbl_livery_status.text = "Loi nap skin PNG (kiem tra dinh dang PNG <= 2048x2048): %s" % livery_path.get_file()


func _on_livery_selected(idx: int) -> void:
	if _updating_ui:
		return
	match idx:
		0:
			_apply_livery_path(GameConstants.DEFAULT_LIVERY_PATH)
		1:
			_apply_livery_path(GameConstants.TEMPLATE_LIVERY_PATH)
		2:
			var skins: Array[String] = _scan_user_livery_pngs()
			if skins.is_empty():
				if _lbl_livery_status != null:
					_lbl_livery_status.text = "Chua co skin PNG trong %s/ (chep file PNG <= 2048px vao thu muc nay)" % GameConstants.LIVERY_USER_DIR
				return
			var chosen: String = skins[_user_livery_cursor % skins.size()]
			_user_livery_cursor = (_user_livery_cursor + 1) % skins.size()
			_apply_livery_path(chosen)


# --- Tab 2 Handlers ---

func _on_quality_selected(idx: int) -> void:
	if _updating_ui or ProfileState == null:
		return
	var clamped: int = clampi(idx, 0, 2)
	ProfileState.graphics_quality = _index_to_quality(clamped)
	var suggested_aa: String = _recommended_aa_for_quality(ProfileState.graphics_quality)
	ProfileState.set("anti_aliasing_mode", suggested_aa)
	_set_active_index(_quality_btns, clamped)
	_set_active_index(_aa_btns, _aa_mode_to_index(suggested_aa))
	_commit_settings_change()


func _on_aa_selected(idx: int) -> void:
	if _updating_ui or ProfileState == null:
		return
	var clamped: int = clampi(idx, 0, AA_MODES.size() - 1)
	ProfileState.set("anti_aliasing_mode", AA_MODES[clamped])
	_set_active_index(_aa_btns, clamped)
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


func _on_zone_selected(idx: int) -> void:
	if _updating_ui:
		return
	_current_zone_idx = clampi(idx, 0, ZONE_IDS.size() - 1)
	_set_active_index(_zone_btns, _current_zone_idx)
	if EventBus != null:
		EventBus.sandbox_teleport_requested.emit(ZONE_IDS[_current_zone_idx])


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


func _on_bus_specs_updated(_specs: Dictionary) -> void:
	_refresh_specs_and_load_ui()


func _on_bus_load_changed(_passengers: int, _luggage_kg: float, _fuel_liters: float, _total_mass_kg: float) -> void:
	_refresh_specs_and_load_ui()


func _on_bus_livery_changed(livery_path: String) -> void:
	_sync_livery_selection_ui(livery_path)


func _on_reset_defaults_pressed() -> void:
	if ProfileState == null:
		return
	ProfileState.reset_to_defaults()
	_sync_from_profile()
	_apply_live_load_to_bus()
	_apply_driver_assists_to_bus()
	_apply_livery_path(ProfileState.active_livery_path)
