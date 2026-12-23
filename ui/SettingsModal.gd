class_name SettingsModal
extends Control

# Commercial 5-Tab BUSSID-Grade Settings Modal (v0.1.16)
# - Shared by Main.tscn (in-game pause mode) and MainMenu.tscn (non-pausing garage mode)
# - Matte Industrial Charcoal + 2px Warm Amber bezel, 692x492 zero-scroll on 1280x720 & 1560x720
# - Tab 0 (TAB_DRIVING / DrivingTab): Steer Mode, Steer Position, Sensitivity, Gearbox, 1P Air Seat
# - Tab 1 (TAB_SPECS_LOAD / SpecsLoadTab): Live BlueSky 45 Specs, Dynamic Load, Assists (incl. _btn_esc), Livery
# - Tab 2 (TAB_GRAPHICS / GraphicsEnvTab): FPS Limit, Graphics Quality (_quality_btns), Anti-Aliasing (_aa_btns), Mirrors, HUD
# - Tab 3 (TAB_SOUND / SoundTab): Master/Engine/SFX Sliders, UI Click SFX, Default Horn 1/2/3
# - Tab 4 (TAB_OTHER / OtherMapsTab): Language VI/EN, Time of Day, Road Weather, Quick Teleport, Rescue

signal modal_visibility_changed(is_open: bool)

const TAB_DRIVING: int = 0
const TAB_SPECS_LOAD: int = 1
const TAB_GRAPHICS: int = 2
const TAB_SOUND: int = 3
const TAB_OTHER: int = 4

const ZONE_IDS: Array[String] = ["yard", "bumps", "mountain", "highway"]
const AA_MODES: Array[String] = ["off", "fxaa", "msaa_2x", "msaa_2x_fxaa"]
const STEER_MODE_VALUES: Array[int] = [
	GameConstants.SteeringMode.WHEEL,
	GameConstants.SteeringMode.TILT_GYRO,
	GameConstants.SteeringMode.BUTTONS,
]
const PASSENGER_PRESETS: Array[int] = [0, 15, 28, 45]
const LUGGAGE_PRESETS: Array[float] = [0.0, 420.0, 900.0]
const FUEL_PRESETS: Array[float] = [0.25, 0.50, 0.85, 1.0]
const MAX_CUSTOM_LIVERY_BYTES: int = 16 * 1024 * 1024
const MAX_CUSTOM_LIVERY_DIM: int = 2048

var _bus_ref: Node = null
var _in_game_mode: bool = true
var _backdrop: ColorRect = null
var _card: PanelContainer = null
var _spec_panel: PanelContainer = null

var _lbl_title: Label = null
var _btn_close_x: Button = null
var _btn_apply_close: Button = null

var _tab_btns: Array[Button] = []
var _tab_pages: Array[Control] = []
var _active_tab: int = TAB_DRIVING

# Tab 0: Driving controls
var _lbl_steer_mode: Label = null
var _lbl_steer_pos: Label = null
var _lbl_steer_sens: Label = null
var _lbl_steer_sens_val: Label = null
var _lbl_gearbox: Label = null
var _lbl_cockpit_seat: Label = null
var _steer_btns: Array[Button] = []
var _steer_pos_btns: Array[Button] = []
var _slider_steer_sens: HSlider = null
var _gearbox_btns: Array[Button] = []
var _seat_susp_btns: Array[Button] = []

# Tab 1: Specs, Dynamic Load, Assists & Livery
var _lbl_spec_line1: Label = null
var _lbl_spec_line2: Label = null
var _lbl_spec_mass: Label = null
var _lbl_pax_row: Label = null
var _lbl_pax_val: Label = null
var _lbl_luggage_row: Label = null
var _lbl_fuel_row: Label = null
var _lbl_assists_row: Label = null
var _lbl_livery_row: Label = null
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
var _livery_error_msg: String = ""

# Tab 2: Graphics & Visual
var _lbl_fps_row: Label = null
var _lbl_quality_row: Label = null
var _lbl_aa_row: Label = null
var _lbl_mirrors_row: Label = null
var _lbl_hud_row: Label = null
var _fps_btns: Array[Button] = []
var _quality_btns: Array[Button] = []
var _aa_btns: Array[Button] = []
var _btn_mirrors: Button = null
var _btn_pip_mirror: Button = null
var _btn_hide_aux: Button = null
var _btn_telemetry: Button = null

# Tab 3: Sound
var _lbl_vol_master: Label = null
var _lbl_vol_master_val: Label = null
var _slider_vol_master: HSlider = null
var _lbl_vol_engine: Label = null
var _lbl_vol_engine_val: Label = null
var _slider_vol_engine: HSlider = null
var _lbl_vol_sfx: Label = null
var _lbl_vol_sfx_val: Label = null
var _slider_vol_sfx: HSlider = null
var _lbl_ui_sfx: Label = null
var _ui_sfx_btns: Array[Button] = []
var _lbl_default_horn: Label = null
var _horn_btns: Array[Button] = []

# Tab 4: Other & Maps
var _lbl_language: Label = null
var _lang_btns: Array[Button] = []
var _lbl_time_row: Label = null
var _time_preset_btns: Array[Button] = []
var _lbl_weather_row: Label = null
var _weather_btns: Array[Button] = []
var _lbl_zone_row: Label = null
var _zone_btns: Array[Button] = []
var _rescue_row: HBoxContainer = null
var _lbl_rescue_row: Label = null
var _btn_rescue: Button = null

var _current_wet_enabled: bool = false
var _current_time_preset: int = GameConstants.TimePreset.DAY
var _current_zone_idx: int = 0

var _all_styled_buttons: Array[Button] = []
var _all_styled_sliders: Array[HSlider] = []
var _updating_ui: bool = false

# Theme resources (cleaned strictly in _exit_tree for 0 orphan leaks)
var _sb_card: StyleBoxFlat = null
var _sb_spec_box: StyleBoxFlat = null
var _sb_tab_normal: StyleBoxFlat = null
var _sb_tab_hover: StyleBoxFlat = null
var _sb_tab_active: StyleBoxFlat = null
var _sb_btn_normal: StyleBoxFlat = null
var _sb_btn_hover: StyleBoxFlat = null
var _sb_btn_active: StyleBoxFlat = null
var _sb_btn_active_hover: StyleBoxFlat = null
var _sb_btn_compact_normal: StyleBoxFlat = null
var _sb_btn_compact_hover: StyleBoxFlat = null
var _sb_btn_compact_active: StyleBoxFlat = null
var _sb_btn_close: StyleBoxFlat = null
var _sb_btn_close_hover: StyleBoxFlat = null
var _sb_btn_apply: StyleBoxFlat = null
var _sb_btn_apply_hover: StyleBoxFlat = null
var _sb_btn_rescue: StyleBoxFlat = null
var _sb_btn_rescue_hover: StyleBoxFlat = null
var _sb_slider_track: StyleBoxFlat = null
var _sb_slider_fill: StyleBoxFlat = null
var _sb_slider_fill_hl: StyleBoxFlat = null
var _tex_grabber: ImageTexture = null
var _tex_grabber_hl: ImageTexture = null


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_STOP
	visible = false
	_init_styles()
	_build_ui()
	_connect_signals()
	if ProfileState != null:
		_current_time_preset = clampi(ProfileState.departure_time_preset, GameConstants.TimePreset.DAY, GameConstants.TimePreset.NIGHT)
		_current_wet_enabled = ProfileState.departure_weather_wet
		var init_z: int = ZONE_IDS.find(ProfileState.departure_zone_id)
		_current_zone_idx = init_z if init_z >= 0 else 0
	select_tab(TAB_DRIVING)
	_apply_translations()
	_sync_from_profile()


func _exit_tree() -> void:
	_disconnect_signals()
	if _in_game_mode and visible and is_inside_tree() and get_tree() != null:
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
			b.remove_theme_stylebox_override("disabled")
	for sl: HSlider in _all_styled_sliders:
		if sl != null and is_instance_valid(sl):
			sl.remove_theme_stylebox_override("slider")
			sl.remove_theme_stylebox_override("grabber_area")
			sl.remove_theme_stylebox_override("grabber_area_highlight")
			sl.remove_theme_icon_override("grabber")
			sl.remove_theme_icon_override("grabber_highlight")
	_all_styled_buttons.clear()
	_all_styled_sliders.clear()
	_tab_btns.clear()
	_tab_pages.clear()
	_steer_btns.clear()
	_steer_pos_btns.clear()
	_gearbox_btns.clear()
	_seat_susp_btns.clear()
	_pax_btns.clear()
	_luggage_btns.clear()
	_fuel_btns.clear()
	_livery_btns.clear()
	_fps_btns.clear()
	_quality_btns.clear()
	_aa_btns.clear()
	_ui_sfx_btns.clear()
	_horn_btns.clear()
	_lang_btns.clear()
	_time_preset_btns.clear()
	_weather_btns.clear()
	_zone_btns.clear()
	_btn_abs = null
	_btn_tcs = null
	_btn_esc = null
	_btn_hill = null
	_btn_auto_kneel = null
	_btn_mirrors = null
	_btn_pip_mirror = null
	_btn_hide_aux = null
	_btn_telemetry = null
	_btn_rescue = null
	_btn_close_x = null
	_btn_apply_close = null
	_slider_steer_sens = null
	_slider_vol_master = null
	_slider_vol_engine = null
	_slider_vol_sfx = null
	_bus_ref = null
	_sb_card = null
	_sb_spec_box = null
	_sb_tab_normal = null
	_sb_tab_hover = null
	_sb_tab_active = null
	_sb_btn_normal = null
	_sb_btn_hover = null
	_sb_btn_active = null
	_sb_btn_active_hover = null
	_sb_btn_compact_normal = null
	_sb_btn_compact_hover = null
	_sb_btn_compact_active = null
	_sb_btn_close = null
	_sb_btn_close_hover = null
	_sb_btn_apply = null
	_sb_btn_apply_hover = null
	_sb_btn_rescue = null
	_sb_btn_rescue_hover = null
	_sb_slider_track = null
	_sb_slider_fill = null
	_sb_slider_fill_hl = null
	_tex_grabber = null
	_tex_grabber_hl = null


func set_in_game_mode(in_game: bool) -> void:
	_in_game_mode = in_game
	if _rescue_row != null and is_instance_valid(_rescue_row):
		_rescue_row.visible = _in_game_mode
	_apply_translations()
	_sync_from_profile()


func bind_bus(bus_ctrl: Node) -> void:
	_bus_ref = bus_ctrl
	_refresh_specs_and_load_ui()


func select_tab(tab_idx: int) -> void:
	_active_tab = clampi(tab_idx, TAB_DRIVING, TAB_OTHER)
	for i: int in range(_tab_pages.size()):
		if _tab_pages[i] != null:
			_tab_pages[i].visible = (i == _active_tab)
	for i: int in range(_tab_btns.size()):
		var is_sel: bool = (i == _active_tab)
		_tab_btns[i].add_theme_stylebox_override("normal", _sb_tab_active if is_sel else _sb_tab_normal)
		_tab_btns[i].add_theme_stylebox_override("hover", _sb_tab_active if is_sel else _sb_tab_hover)
		_tab_btns[i].add_theme_color_override(
			"font_color",
			Color(1.0, 1.0, 1.0, 1.0) if is_sel else GameTheme.COL_TEXT_MUTED
		)
	if _active_tab == TAB_SPECS_LOAD:
		_refresh_specs_and_load_ui()


func is_open() -> bool:
	return visible


func open_modal() -> void:
	_livery_error_msg = ""
	_apply_translations()
	_sync_from_profile()
	visible = true
	if _in_game_mode and is_inside_tree() and get_tree() != null:
		get_tree().paused = true
	modal_visibility_changed.emit(true)


func close_modal() -> void:
	visible = false
	if _in_game_mode and is_inside_tree() and get_tree() != null:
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
	if not EventBus.language_changed.is_connected(_on_language_changed):
		EventBus.language_changed.connect(_on_language_changed)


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
	if EventBus.language_changed.is_connected(_on_language_changed):
		EventBus.language_changed.disconnect(_on_language_changed)


func _init_styles() -> void:
	_sb_card = GameTheme.make_panel_box(
		GameTheme.COL_BG_DARK,
		GameTheme.COL_AMBER_BORDER,
		8,
		2,
		16.0,
		12.0,
		10
	)
	_sb_spec_box = GameTheme.make_panel_box(
		GameTheme.COL_PANEL_INSET,
		Color(0.34, 0.37, 0.42, 0.90),
		6,
		1,
		10.0,
		6.0,
		0
	)
	_sb_tab_normal = GameTheme.make_tab_box(false)
	_sb_tab_hover = GameTheme.make_tab_box(false)
	_sb_tab_hover.bg_color = Color(0.25, 0.27, 0.31, 0.98)
	_sb_tab_hover.border_color = GameTheme.COL_AMBER_BORDER
	_sb_tab_active = GameTheme.make_tab_box(true)

	_sb_btn_normal = GameTheme.make_bevel_button(GameTheme.COL_STEEL_BTN, GameTheme.COL_STEEL_BORDER, 5, 8.0, 4.0, 3)
	_sb_btn_hover = GameTheme.make_bevel_button(GameTheme.COL_STEEL_HOVER, GameTheme.COL_AMBER_BORDER, 5, 8.0, 4.0, 3)
	_sb_btn_active = GameTheme.make_bevel_button(GameTheme.COL_AMBER, GameTheme.COL_AMBER_BRIGHT, 5, 8.0, 4.0, 3)
	_sb_btn_active_hover = GameTheme.make_bevel_button(GameTheme.COL_AMBER_BRIGHT, Color(1.0, 0.78, 0.32, 1.0), 5, 8.0, 4.0, 3)

	_sb_btn_compact_normal = GameTheme.make_bevel_button(GameTheme.COL_STEEL_BTN, GameTheme.COL_STEEL_BORDER, 5, 5.0, 3.0, 2)
	_sb_btn_compact_hover = GameTheme.make_bevel_button(GameTheme.COL_STEEL_HOVER, GameTheme.COL_AMBER_BORDER, 5, 5.0, 3.0, 2)
	_sb_btn_compact_active = GameTheme.make_bevel_button(GameTheme.COL_AMBER, GameTheme.COL_AMBER_BRIGHT, 5, 5.0, 3.0, 2)

	_sb_btn_close = GameTheme.make_bevel_button(GameTheme.COL_RED_CLOSE, Color(0.95, 0.34, 0.34, 1.0), 5, 4.0, 2.0, 2)
	_sb_btn_close_hover = GameTheme.make_bevel_button(GameTheme.COL_RED_CLOSE_HL, Color(1.0, 0.48, 0.48, 1.0), 5, 4.0, 2.0, 2)

	_sb_btn_apply = GameTheme.make_bevel_button(GameTheme.COL_PLAY_FREE, GameTheme.COL_PLAY_FREE_HL, 6, 16.0, 6.0, 3)
	_sb_btn_apply_hover = GameTheme.make_bevel_button(GameTheme.COL_PLAY_FREE_HL, Color(0.42, 0.88, 0.42, 1.0), 6, 16.0, 6.0, 3)

	_sb_btn_rescue = GameTheme.make_bevel_button(Color(0.32, 0.24, 0.14, 0.98), GameTheme.COL_AMBER_BORDER, 6, 12.0, 5.0, 3)
	_sb_btn_rescue_hover = GameTheme.make_bevel_button(Color(0.46, 0.32, 0.14, 1.0), GameTheme.COL_AMBER_BRIGHT, 6, 12.0, 5.0, 3)

	_sb_slider_track = GameTheme.make_slider_track()
	_sb_slider_fill = GameTheme.make_slider_fill()
	_sb_slider_fill_hl = GameTheme.make_slider_fill()
	_sb_slider_fill_hl.bg_color = GameTheme.COL_AMBER_BRIGHT

	_tex_grabber = _create_slider_grabber_tex(GameTheme.COL_AMBER, GameTheme.COL_AMBER_BRIGHT)
	_tex_grabber_hl = _create_slider_grabber_tex(GameTheme.COL_AMBER_BRIGHT, Color(1.0, 0.88, 0.56, 1.0))


func _create_slider_grabber_tex(fill_col: Color, rim_col: Color) -> ImageTexture:
	var sz: int = 18
	var img: Image = Image.create(sz, sz, false, Image.FORMAT_RGBA8)
	var center: Vector2 = Vector2(float(sz - 1) * 0.5, float(sz - 1) * 0.5)
	var r_outer: float = 8.0
	var r_rim: float = 6.2
	var r_core: float = 2.4
	for y: int in range(sz):
		for x: int in range(sz):
			var d: float = Vector2(float(x), float(y)).distance_to(center)
			if d <= r_core:
				img.set_pixel(x, y, Color(0.14, 0.15, 0.18, 1.0))
			elif d <= r_rim:
				img.set_pixel(x, y, fill_col)
			elif d <= r_outer:
				var alpha: float = clampf(r_outer - d + 0.5, 0.0, 1.0)
				img.set_pixel(x, y, Color(rim_col.r, rim_col.g, rim_col.b, alpha))
			else:
				img.set_pixel(x, y, Color(0.0, 0.0, 0.0, 0.0))
	return ImageTexture.create_from_image(img)


func _build_ui() -> void:
	_backdrop = ColorRect.new()
	_backdrop.name = "Backdrop"
	_backdrop.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_backdrop.color = Color(0.0, 0.0, 0.0, 0.58)
	_backdrop.mouse_filter = Control.MOUSE_FILTER_STOP
	add_child(_backdrop)

	var center: CenterContainer = CenterContainer.new()
	center.name = "CenterContainer"
	center.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(center)

	_card = PanelContainer.new()
	_card.name = "SettingsCard"
	_card.custom_minimum_size = Vector2(692.0, 492.0)
	_card.add_theme_stylebox_override("panel", _sb_card)
	center.add_child(_card)

	var root_vbox: VBoxContainer = VBoxContainer.new()
	root_vbox.add_theme_constant_override("separation", 7)
	_card.add_child(root_vbox)

	# --- Header: Balanced Centered Amber Title + Red Square X Close ---
	var header: HBoxContainer = HBoxContainer.new()
	header.add_theme_constant_override("separation", 8)
	root_vbox.add_child(header)

	var left_spacer: Control = Control.new()
	left_spacer.custom_minimum_size = Vector2(32.0, 32.0)
	header.add_child(left_spacer)

	_lbl_title = Label.new()
	_lbl_title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_lbl_title.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_lbl_title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	GameTheme.style_label(_lbl_title, 19, GameTheme.COL_TEXT_AMBER, true, true)
	header.add_child(_lbl_title)

	_btn_close_x = _create_action_button("X", _sb_btn_close, _sb_btn_close_hover, 32.0, 32.0, 14, true)
	_btn_close_x.pressed.connect(_on_close_x_pressed)
	header.add_child(_btn_close_x)

	# --- 5-Tab Bar flush above 2px Warm Amber Divider Line ---
	var tab_wrap: VBoxContainer = VBoxContainer.new()
	tab_wrap.add_theme_constant_override("separation", 0)
	root_vbox.add_child(tab_wrap)

	var tab_bar: HBoxContainer = HBoxContainer.new()
	tab_bar.add_theme_constant_override("separation", 3)
	tab_wrap.add_child(tab_bar)

	for ti: int in range(5):
		var tb: Button = _create_tab_button(ti)
		tab_bar.add_child(tb)
		_tab_btns.append(tb)

	var amber_rule: ColorRect = ColorRect.new()
	amber_rule.custom_minimum_size = Vector2(0.0, 2.0)
	amber_rule.color = GameTheme.COL_AMBER
	tab_wrap.add_child(amber_rule)

	# --- Tab Content Stack ---
	var content_margin: MarginContainer = MarginContainer.new()
	content_margin.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	content_margin.size_flags_vertical = Control.SIZE_EXPAND_FILL
	content_margin.add_theme_constant_override("margin_top", 4)
	content_margin.add_theme_constant_override("margin_bottom", 2)
	root_vbox.add_child(content_margin)

	var content_holder: VBoxContainer = VBoxContainer.new()
	content_holder.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	content_holder.size_flags_vertical = Control.SIZE_EXPAND_FILL
	content_margin.add_child(content_holder)

	_tab_pages.append(_build_tab_driving(content_holder))
	_tab_pages.append(_build_tab_specs_load(content_holder))
	_tab_pages.append(_build_tab_graphics(content_holder))
	_tab_pages.append(_build_tab_sound(content_holder))
	_tab_pages.append(_build_tab_other(content_holder))

	# --- Subtle Footer Divider + Single-Row Right-Aligned Apply & Close ---
	var footer_rule: ColorRect = ColorRect.new()
	footer_rule.custom_minimum_size = Vector2(0.0, 1.0)
	footer_rule.color = Color(0.28, 0.30, 0.35, 0.85)
	root_vbox.add_child(footer_rule)

	var footer: HBoxContainer = HBoxContainer.new()
	footer.add_theme_constant_override("separation", 10)
	root_vbox.add_child(footer)

	var foot_spacer: Control = Control.new()
	foot_spacer.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	footer.add_child(foot_spacer)

	_btn_apply_close = _create_action_button("", _sb_btn_apply, _sb_btn_apply_hover, 196.0, 36.0, 14, true)
	_btn_apply_close.pressed.connect(_on_apply_close_pressed)
	footer.add_child(_btn_apply_close)


func _build_tab_driving(parent: Control) -> Control:
	var box: VBoxContainer = VBoxContainer.new()
	box.name = "DrivingTab"
	box.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	box.size_flags_vertical = Control.SIZE_EXPAND_FILL
	box.add_theme_constant_override("separation", 12)
	parent.add_child(box)

	var r1: Dictionary = _add_segmented_row(box, 3, _on_steer_mode_selected, 38.0, 152.0, 12)
	_lbl_steer_mode = r1["label"] as Label
	_steer_btns = r1["buttons"] as Array[Button]

	var r2: Dictionary = _add_segmented_row(box, 2, _on_steer_pos_selected, 38.0, 152.0, 12)
	_lbl_steer_pos = r2["label"] as Label
	_steer_pos_btns = r2["buttons"] as Array[Button]

	var r3: Dictionary = _add_slider_row(box, 10.0, 100.0, 5.0, _on_steer_sens_changed, 152.0)
	_lbl_steer_sens = r3["label"] as Label
	_lbl_steer_sens_val = r3["value_label"] as Label
	_slider_steer_sens = r3["slider"] as HSlider

	var r4: Dictionary = _add_segmented_row(box, 2, _on_gearbox_mode_selected, 38.0, 152.0, 12)
	_lbl_gearbox = r4["label"] as Label
	_gearbox_btns = r4["buttons"] as Array[Button]

	var r5: Dictionary = _add_segmented_row(box, 2, _on_seat_susp_selected, 38.0, 152.0, 12)
	_lbl_cockpit_seat = r5["label"] as Label
	_seat_susp_btns = r5["buttons"] as Array[Button]

	return box


func _build_tab_specs_load(parent: Control) -> Control:
	var box: VBoxContainer = VBoxContainer.new()
	box.name = "SpecsLoadTab"
	box.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	box.size_flags_vertical = Control.SIZE_EXPAND_FILL
	box.add_theme_constant_override("separation", 7)
	parent.add_child(box)

	# Compact inset spec summary box (zero scroll)
	_spec_panel = PanelContainer.new()
	_spec_panel.add_theme_stylebox_override("panel", _sb_spec_box)
	box.add_child(_spec_panel)

	var spec_v: VBoxContainer = VBoxContainer.new()
	spec_v.add_theme_constant_override("separation", 2)
	_spec_panel.add_child(spec_v)

	_lbl_spec_line1 = Label.new()
	_lbl_spec_line1.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	GameTheme.style_label(_lbl_spec_line1, 12, GameTheme.COL_TEXT_AMBER, true, true)
	_lbl_spec_line2 = Label.new()
	_lbl_spec_line2.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	GameTheme.style_label(_lbl_spec_line2, 11, GameTheme.COL_TEXT_MUTED, false, false)
	_lbl_spec_mass = Label.new()
	_lbl_spec_mass.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	GameTheme.style_label(_lbl_spec_mass, 11, GameTheme.COL_TEXT_PRIMARY, false, true)
	spec_v.add_child(_lbl_spec_line1)
	spec_v.add_child(_lbl_spec_line2)
	spec_v.add_child(_lbl_spec_mass)

	# Row: Passengers (0 / 15 / 28 / 45 + -5 / +5 stepper + live count)
	var pax_row: HBoxContainer = HBoxContainer.new()
	pax_row.add_theme_constant_override("separation", 6)
	box.add_child(pax_row)

	_lbl_pax_row = Label.new()
	_lbl_pax_row.custom_minimum_size = Vector2(108.0, 0.0)
	_lbl_pax_row.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	GameTheme.style_label(_lbl_pax_row, 12, GameTheme.COL_TEXT_PRIMARY, false, false)
	pax_row.add_child(_lbl_pax_row)

	var pax_labels: Array[String] = ["0", "15", "28", "45"]
	for pi: int in range(pax_labels.size()):
		var pb: Button = _create_segment_button(pax_labels[pi], 42.0, 30.0, 12, true)
		pb.pressed.connect(_on_pax_preset_selected.bind(pi))
		pax_row.add_child(pb)
		_pax_btns.append(pb)

	var btn_pax_minus: Button = _create_segment_button("-5", 36.0, 30.0, 11, true)
	btn_pax_minus.size_flags_horizontal = Control.SIZE_FILL
	btn_pax_minus.pressed.connect(_on_pax_step.bind(-5))
	pax_row.add_child(btn_pax_minus)

	var btn_pax_plus: Button = _create_segment_button("+5", 36.0, 30.0, 11, true)
	btn_pax_plus.size_flags_horizontal = Control.SIZE_FILL
	btn_pax_plus.pressed.connect(_on_pax_step.bind(5))
	pax_row.add_child(btn_pax_plus)

	_lbl_pax_val = Label.new()
	_lbl_pax_val.custom_minimum_size = Vector2(54.0, 0.0)
	_lbl_pax_val.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	_lbl_pax_val.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	GameTheme.style_label(_lbl_pax_val, 12, GameTheme.COL_TEXT_AMBER, true, true)
	pax_row.add_child(_lbl_pax_val)

	# Row: Luggage (0 kg / 420 kg / 900 kg)
	var r_lug: Dictionary = _add_segmented_row(box, 3, _on_luggage_selected, 30.0, 108.0, 12, true)
	_lbl_luggage_row = r_lug["label"] as Label
	_luggage_btns = r_lug["buttons"] as Array[Button]
	_luggage_btns[0].text = "0 kg"
	_luggage_btns[1].text = "420 kg"
	_luggage_btns[2].text = "900 kg"

	# Row: Fuel (25% / 50% / 85% / 100%)
	var r_fuel: Dictionary = _add_segmented_row(box, 4, _on_fuel_selected, 30.0, 108.0, 12, true)
	_lbl_fuel_row = r_fuel["label"] as Label
	_fuel_btns = r_fuel["buttons"] as Array[Button]
	_fuel_btns[0].text = "25%"
	_fuel_btns[1].text = "50%"
	_fuel_btns[2].text = "85%"
	_fuel_btns[3].text = "100%"

	# Row: Driver Assists (5 compact toggles: ABS, TCS, ESC (_btn_esc), Hill-Assist, Auto-Kneel)
	var assist_row: HBoxContainer = HBoxContainer.new()
	assist_row.add_theme_constant_override("separation", 5)
	box.add_child(assist_row)

	_lbl_assists_row = Label.new()
	_lbl_assists_row.custom_minimum_size = Vector2(108.0, 0.0)
	_lbl_assists_row.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	GameTheme.style_label(_lbl_assists_row, 12, GameTheme.COL_TEXT_PRIMARY, false, false)
	assist_row.add_child(_lbl_assists_row)

	var assist_group: HBoxContainer = HBoxContainer.new()
	assist_group.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	assist_group.add_theme_constant_override("separation", 5)
	assist_row.add_child(assist_group)

	_btn_abs = _create_segment_button("ABS", 52.0, 30.0, 11, true)
	_btn_abs.pressed.connect(_on_toggle_abs)
	_btn_tcs = _create_segment_button("TCS", 52.0, 30.0, 11, true)
	_btn_tcs.pressed.connect(_on_toggle_tcs)
	_btn_esc = _create_segment_button("ESC", 52.0, 30.0, 11, true)
	_btn_esc.pressed.connect(_on_toggle_esc)
	_btn_hill = _create_segment_button("", 72.0, 30.0, 11, true)
	_btn_hill.pressed.connect(_on_toggle_hill)
	_btn_auto_kneel = _create_segment_button("", 76.0, 30.0, 11, true)
	_btn_auto_kneel.pressed.connect(_on_toggle_auto_kneel)
	assist_group.add_child(_btn_abs)
	assist_group.add_child(_btn_tcs)
	assist_group.add_child(_btn_esc)
	assist_group.add_child(_btn_hill)
	assist_group.add_child(_btn_auto_kneel)

	# Row: Livery (Default / UV Template / Custom PNG)
	var r_liv: Dictionary = _add_segmented_row(box, 3, _on_livery_selected, 30.0, 108.0, 12, true)
	_lbl_livery_row = r_liv["label"] as Label
	_livery_btns = r_liv["buttons"] as Array[Button]

	_lbl_livery_status = Label.new()
	GameTheme.style_label(_lbl_livery_status, 11, GameTheme.COL_TEXT_MUTED, false, false)
	box.add_child(_lbl_livery_status)

	return box


func _build_tab_graphics(parent: Control) -> Control:
	var box: VBoxContainer = VBoxContainer.new()
	box.name = "GraphicsEnvTab"
	box.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	box.size_flags_vertical = Control.SIZE_EXPAND_FILL
	box.add_theme_constant_override("separation", 12)
	parent.add_child(box)

	# Row 1: FPS Limit (30 / 60)
	var r1: Dictionary = _add_segmented_row(box, 2, _on_fps_selected, 38.0, 156.0, 12)
	_lbl_fps_row = r1["label"] as Label
	_fps_btns = r1["buttons"] as Array[Button]
	_fps_btns[0].text = "30 FPS"
	_fps_btns[1].text = "60 FPS"

	# Row 2: Graphics Quality (3 buttons: Low / Mid / High -> _quality_btns)
	var r2: Dictionary = _add_segmented_row(box, 3, _on_quality_selected, 38.0, 156.0, 12)
	_lbl_quality_row = r2["label"] as Label
	_quality_btns = r2["buttons"] as Array[Button]

	# Row 3: Anti-Aliasing (4 buttons: Off / FXAA / MSAA 2x / MSAA 2x+FXAA -> _aa_btns)
	var r3: Dictionary = _add_segmented_row(box, 4, _on_aa_selected, 38.0, 156.0, 11, true)
	_lbl_aa_row = r3["label"] as Label
	_aa_btns = r3["buttons"] as Array[Button]

	# Row 4: Mirrors (3D Mirrors / Right PiP)
	var mirror_row: HBoxContainer = HBoxContainer.new()
	mirror_row.add_theme_constant_override("separation", 8)
	box.add_child(mirror_row)

	_lbl_mirrors_row = Label.new()
	_lbl_mirrors_row.custom_minimum_size = Vector2(156.0, 0.0)
	_lbl_mirrors_row.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	GameTheme.style_label(_lbl_mirrors_row, 13, GameTheme.COL_TEXT_PRIMARY, false, false)
	mirror_row.add_child(_lbl_mirrors_row)

	var mirror_group: HBoxContainer = HBoxContainer.new()
	mirror_group.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	mirror_group.add_theme_constant_override("separation", 6)
	mirror_row.add_child(mirror_group)

	_btn_mirrors = _create_segment_button("", 80.0, 38.0, 12)
	_btn_mirrors.pressed.connect(_on_toggle_mirrors)
	_btn_pip_mirror = _create_segment_button("", 80.0, 38.0, 12)
	_btn_pip_mirror.pressed.connect(_on_toggle_pip_mirror)
	mirror_group.add_child(_btn_mirrors)
	mirror_group.add_child(_btn_pip_mirror)

	# Row 5: HUD Display (Compact 1P / Physics Telemetry)
	var hud_row: HBoxContainer = HBoxContainer.new()
	hud_row.add_theme_constant_override("separation", 8)
	box.add_child(hud_row)

	_lbl_hud_row = Label.new()
	_lbl_hud_row.custom_minimum_size = Vector2(156.0, 0.0)
	_lbl_hud_row.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	GameTheme.style_label(_lbl_hud_row, 13, GameTheme.COL_TEXT_PRIMARY, false, false)
	hud_row.add_child(_lbl_hud_row)

	var hud_group: HBoxContainer = HBoxContainer.new()
	hud_group.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	hud_group.add_theme_constant_override("separation", 6)
	hud_row.add_child(hud_group)

	_btn_hide_aux = _create_segment_button("", 80.0, 38.0, 12)
	_btn_hide_aux.pressed.connect(_on_toggle_hide_aux)
	_btn_telemetry = _create_segment_button("", 80.0, 38.0, 12)
	_btn_telemetry.pressed.connect(_on_toggle_telemetry)
	hud_group.add_child(_btn_hide_aux)
	hud_group.add_child(_btn_telemetry)

	return box


func _build_tab_sound(parent: Control) -> Control:
	var box: VBoxContainer = VBoxContainer.new()
	box.name = "SoundTab"
	box.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	box.size_flags_vertical = Control.SIZE_EXPAND_FILL
	box.add_theme_constant_override("separation", 12)
	parent.add_child(box)

	var r1: Dictionary = _add_slider_row(box, 0.0, 100.0, 5.0, _on_master_vol_changed, 160.0)
	_lbl_vol_master = r1["label"] as Label
	_lbl_vol_master_val = r1["value_label"] as Label
	_slider_vol_master = r1["slider"] as HSlider

	var r2: Dictionary = _add_slider_row(box, 0.0, 100.0, 5.0, _on_engine_vol_changed, 160.0)
	_lbl_vol_engine = r2["label"] as Label
	_lbl_vol_engine_val = r2["value_label"] as Label
	_slider_vol_engine = r2["slider"] as HSlider

	var r3: Dictionary = _add_slider_row(box, 0.0, 100.0, 5.0, _on_sfx_vol_changed, 160.0)
	_lbl_vol_sfx = r3["label"] as Label
	_lbl_vol_sfx_val = r3["value_label"] as Label
	_slider_vol_sfx = r3["slider"] as HSlider

	var r4: Dictionary = _add_segmented_row(box, 2, _on_ui_sfx_selected, 36.0, 160.0, 12)
	_lbl_ui_sfx = r4["label"] as Label
	_ui_sfx_btns = r4["buttons"] as Array[Button]

	var r5: Dictionary = _add_segmented_row(box, 3, _on_horn_selected, 38.0, 160.0, 11)
	_lbl_default_horn = r5["label"] as Label
	_horn_btns = r5["buttons"] as Array[Button]

	return box


func _build_tab_other(parent: Control) -> Control:
	var box: VBoxContainer = VBoxContainer.new()
	box.name = "OtherMapsTab"
	box.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	box.size_flags_vertical = Control.SIZE_EXPAND_FILL
	box.add_theme_constant_override("separation", 12)
	parent.add_child(box)

	# Row 1: Language (Tieng Viet / English)
	var r1: Dictionary = _add_segmented_row(box, 2, _on_language_selected, 38.0, 152.0, 12)
	_lbl_language = r1["label"] as Label
	_lang_btns = r1["buttons"] as Array[Button]
	_lang_btns[0].text = "Tiếng Việt"
	_lang_btns[1].text = "English"

	# Row 2: Time of Day
	var r2: Dictionary = _add_segmented_row(box, 3, _on_time_preset_selected, 38.0, 152.0, 12)
	_lbl_time_row = r2["label"] as Label
	_time_preset_btns = r2["buttons"] as Array[Button]

	# Row 3: Road Surface / Weather
	var r3: Dictionary = _add_segmented_row(box, 2, _on_weather_selected, 38.0, 152.0, 12)
	_lbl_weather_row = r3["label"] as Label
	_weather_btns = r3["buttons"] as Array[Button]

	# Row 4: Quick Teleport / Default Spawn Zone
	var r4: Dictionary = _add_segmented_row(box, 4, _on_zone_selected, 38.0, 146.0, 11, true)
	_lbl_zone_row = r4["label"] as Label
	_zone_btns = r4["buttons"] as Array[Button]

	# Row 5 (in-game only): Tow / Rescue
	_rescue_row = HBoxContainer.new()
	_rescue_row.add_theme_constant_override("separation", 8)
	_rescue_row.visible = _in_game_mode
	box.add_child(_rescue_row)

	_lbl_rescue_row = Label.new()
	_lbl_rescue_row.custom_minimum_size = Vector2(152.0, 0.0)
	_lbl_rescue_row.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	GameTheme.style_label(_lbl_rescue_row, 13, GameTheme.COL_TEXT_PRIMARY, false, false)
	_rescue_row.add_child(_lbl_rescue_row)

	_btn_rescue = _create_action_button("", _sb_btn_rescue, _sb_btn_rescue_hover, 160.0, 38.0, 13, true)
	_btn_rescue.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_btn_rescue.pressed.connect(_on_rescue_pressed)
	_rescue_row.add_child(_btn_rescue)

	return box


func _create_tab_button(tab_idx: int) -> Button:
	var btn: Button = Button.new()
	btn.custom_minimum_size = Vector2(96.0, 32.0)
	btn.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	GameTheme.style_button_fonts(btn, 12, true, true, GameTheme.COL_TEXT_MUTED)
	btn.add_theme_stylebox_override("normal", _sb_tab_normal)
	btn.add_theme_stylebox_override("hover", _sb_tab_hover)
	btn.add_theme_stylebox_override("pressed", _sb_tab_active)
	btn.pressed.connect(_on_tab_button_pressed.bind(tab_idx))
	_all_styled_buttons.append(btn)
	return btn


func _create_segment_button(
	text: String,
	min_w: float,
	min_h: float,
	font_sz: int = 12,
	compact: bool = false
) -> Button:
	var btn: Button = Button.new()
	btn.text = text
	btn.custom_minimum_size = Vector2(min_w, min_h)
	btn.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	GameTheme.style_button_fonts(btn, font_sz, false, true, GameTheme.COL_TEXT_PRIMARY)
	var n_sb: StyleBoxFlat = _sb_btn_compact_normal if compact else _sb_btn_normal
	var h_sb: StyleBoxFlat = _sb_btn_compact_hover if compact else _sb_btn_hover
	var p_sb: StyleBoxFlat = _sb_btn_compact_active if compact else _sb_btn_active
	btn.add_theme_stylebox_override("normal", n_sb)
	btn.add_theme_stylebox_override("hover", h_sb)
	btn.add_theme_stylebox_override("pressed", p_sb)
	_all_styled_buttons.append(btn)
	return btn


func _create_action_button(
	text: String,
	normal_sb: StyleBoxFlat,
	hover_sb: StyleBoxFlat,
	min_w: float,
	min_h: float,
	font_sz: int = 13,
	use_display: bool = false
) -> Button:
	var btn: Button = Button.new()
	btn.text = text
	btn.custom_minimum_size = Vector2(min_w, min_h)
	GameTheme.style_button_fonts(btn, font_sz, use_display, true, Color(1.0, 1.0, 1.0, 1.0))
	btn.add_theme_stylebox_override("normal", normal_sb)
	btn.add_theme_stylebox_override("hover", hover_sb)
	btn.add_theme_stylebox_override("pressed", hover_sb)
	_all_styled_buttons.append(btn)
	return btn


func _add_segmented_row(
	parent: VBoxContainer,
	count: int,
	callback: Callable,
	btn_height: float = 38.0,
	label_w: float = 152.0,
	font_sz: int = 12,
	compact: bool = false
) -> Dictionary:
	var row: HBoxContainer = HBoxContainer.new()
	row.add_theme_constant_override("separation", 8)
	parent.add_child(row)

	var lbl: Label = Label.new()
	lbl.custom_minimum_size = Vector2(label_w, 0.0)
	lbl.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	GameTheme.style_label(lbl, 12 if compact else 13, GameTheme.COL_TEXT_PRIMARY, false, false)
	row.add_child(lbl)

	var group: HBoxContainer = HBoxContainer.new()
	group.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	group.add_theme_constant_override("separation", 6)
	row.add_child(group)

	var btns: Array[Button] = []
	for idx: int in range(count):
		var b: Button = _create_segment_button("", 40.0, btn_height, font_sz, compact)
		b.pressed.connect(callback.bind(idx))
		group.add_child(b)
		btns.append(b)
	return {"label": lbl, "buttons": btns, "row": row}


func _add_slider_row(
	parent: VBoxContainer,
	min_val: float,
	max_val: float,
	step_val: float,
	callback: Callable,
	label_w: float = 152.0
) -> Dictionary:
	var row: HBoxContainer = HBoxContainer.new()
	row.add_theme_constant_override("separation", 10)
	parent.add_child(row)

	var lbl: Label = Label.new()
	lbl.custom_minimum_size = Vector2(label_w, 0.0)
	lbl.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	GameTheme.style_label(lbl, 13, GameTheme.COL_TEXT_PRIMARY, false, false)
	row.add_child(lbl)

	var sl: HSlider = HSlider.new()
	sl.min_value = min_val
	sl.max_value = max_val
	sl.step = step_val
	sl.custom_minimum_size = Vector2(180.0, 32.0)
	sl.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	sl.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	sl.focus_mode = Control.FOCUS_NONE
	sl.add_theme_stylebox_override("slider", _sb_slider_track)
	sl.add_theme_stylebox_override("grabber_area", _sb_slider_fill)
	sl.add_theme_stylebox_override("grabber_area_highlight", _sb_slider_fill_hl)
	sl.add_theme_icon_override("grabber", _tex_grabber)
	sl.add_theme_icon_override("grabber_highlight", _tex_grabber_hl)
	sl.value_changed.connect(callback)
	sl.drag_ended.connect(_on_slider_drag_ended)
	row.add_child(sl)
	_all_styled_sliders.append(sl)

	var val_lbl: Label = Label.new()
	val_lbl.custom_minimum_size = Vector2(54.0, 0.0)
	val_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	val_lbl.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	GameTheme.style_label(val_lbl, 14, GameTheme.COL_TEXT_AMBER, true, true)
	row.add_child(val_lbl)

	return {"label": lbl, "slider": sl, "value_label": val_lbl, "row": row}


func _set_active_index(btns: Array[Button], active_idx: int, compact: bool = false) -> void:
	var n_sb: StyleBoxFlat = _sb_btn_compact_normal if compact else _sb_btn_normal
	var h_sb: StyleBoxFlat = _sb_btn_compact_hover if compact else _sb_btn_hover
	var a_sb: StyleBoxFlat = _sb_btn_compact_active if compact else _sb_btn_active
	var ah_sb: StyleBoxFlat = _sb_btn_compact_active if compact else _sb_btn_active_hover
	for i: int in range(btns.size()):
		var is_sel: bool = (i == active_idx)
		btns[i].add_theme_stylebox_override("normal", a_sb if is_sel else n_sb)
		btns[i].add_theme_stylebox_override("hover", ah_sb if is_sel else h_sb)
		btns[i].add_theme_color_override(
			"font_color",
			Color(1.0, 1.0, 1.0, 1.0) if is_sel else GameTheme.COL_TEXT_PRIMARY
		)


func _set_toggle_visual(btn: Button, base_text: String, is_on: bool, compact: bool = false) -> void:
	if btn == null:
		return
	var state_str: String = _loc("set_on") if is_on else _loc("set_off")
	btn.text = "%s: %s" % [base_text, state_str]
	var n_sb: StyleBoxFlat = _sb_btn_compact_normal if compact else _sb_btn_normal
	var h_sb: StyleBoxFlat = _sb_btn_compact_hover if compact else _sb_btn_hover
	var a_sb: StyleBoxFlat = _sb_btn_compact_active if compact else _sb_btn_active
	var ah_sb: StyleBoxFlat = _sb_btn_compact_active if compact else _sb_btn_active_hover
	btn.add_theme_stylebox_override("normal", a_sb if is_on else n_sb)
	btn.add_theme_stylebox_override("hover", ah_sb if is_on else h_sb)


func _loc(key: String) -> String:
	if Localization != null:
		return Localization.t(key)
	return key


func _is_english() -> bool:
	return Localization != null and Localization.get_language() == Localization.LANG_EN


func _apply_translations() -> void:
	if _lbl_title != null:
		_lbl_title.text = _loc("settings_title")
	if _btn_apply_close != null:
		_btn_apply_close.text = _loc("set_continue_btn")

	var tab_keys: Array[String] = ["tab_steer", "tab_vehicle", "tab_visual", "tab_sound", "tab_other"]
	for i: int in range(mini(_tab_btns.size(), tab_keys.size())):
		_tab_btns[i].text = _loc(tab_keys[i])

	# Tab 0: Driving
	if _lbl_steer_mode != null:
		_lbl_steer_mode.text = _loc("set_steer_mode")
	if _steer_btns.size() == 3:
		_steer_btns[0].text = _loc("set_steer_wheel")
		_steer_btns[1].text = _loc("set_steer_gyro")
		_steer_btns[2].text = _loc("set_steer_arrows")
	if _lbl_steer_pos != null:
		_lbl_steer_pos.text = _loc("set_steer_pos")
	if _steer_pos_btns.size() == 2:
		_steer_pos_btns[0].text = _loc("set_left")
		_steer_pos_btns[1].text = _loc("set_right")
	if _lbl_steer_sens != null:
		_lbl_steer_sens.text = _loc("set_steer_sens")
	if _lbl_gearbox != null:
		_lbl_gearbox.text = _loc("set_gearbox")
	if _gearbox_btns.size() == 2:
		_gearbox_btns[0].text = _loc("set_gear_auto")
		_gearbox_btns[1].text = _loc("set_gear_manual")
	if _lbl_cockpit_seat != null:
		_lbl_cockpit_seat.text = _loc("set_cockpit_seat")
	if _seat_susp_btns.size() == 2:
		_seat_susp_btns[0].text = _loc("set_on")
		_seat_susp_btns[1].text = _loc("set_off")

	# Tab 1: Vehicle & Load
	if _lbl_pax_row != null:
		_lbl_pax_row.text = _loc("set_passengers")
	if _lbl_luggage_row != null:
		_lbl_luggage_row.text = _loc("set_luggage")
	if _lbl_fuel_row != null:
		_lbl_fuel_row.text = _loc("set_fuel")
	if _lbl_assists_row != null:
		_lbl_assists_row.text = _loc("set_assists")
	if _lbl_livery_row != null:
		_lbl_livery_row.text = _loc("set_livery")
	if _livery_btns.size() == 3:
		_livery_btns[0].text = _loc("garage_livery_default")
		_livery_btns[1].text = _loc("garage_livery_template")
		_livery_btns[2].text = "Custom PNG" if _is_english() else "Skin PNG"

	# Tab 2: Graphics
	if _lbl_fps_row != null:
		_lbl_fps_row.text = _loc("set_fps")
	if _lbl_quality_row != null:
		_lbl_quality_row.text = _loc("set_quality")
	if _quality_btns.size() == 3:
		_quality_btns[0].text = _loc("set_qual_low")
		_quality_btns[1].text = _loc("set_qual_med")
		_quality_btns[2].text = _loc("set_qual_high")
	if _lbl_aa_row != null:
		_lbl_aa_row.text = _loc("set_aa")
	if _aa_btns.size() == 4:
		_aa_btns[0].text = _loc("set_aa_off")
		_aa_btns[1].text = "FXAA"
		_aa_btns[2].text = "MSAA 2x"
		_aa_btns[3].text = "MSAA 2x+FXAA"
	if _lbl_mirrors_row != null:
		_lbl_mirrors_row.text = _loc("set_mirrors")
	if _lbl_hud_row != null:
		_lbl_hud_row.text = _loc("set_hud_opts")

	# Tab 3: Sound
	if _lbl_vol_master != null:
		_lbl_vol_master.text = _loc("set_vol_master")
	if _lbl_vol_engine != null:
		_lbl_vol_engine.text = _loc("set_vol_engine")
	if _lbl_vol_sfx != null:
		_lbl_vol_sfx.text = _loc("set_vol_sfx")
	if _lbl_ui_sfx != null:
		_lbl_ui_sfx.text = _loc("set_ui_sfx")
	if _ui_sfx_btns.size() == 2:
		_ui_sfx_btns[0].text = _loc("set_on")
		_ui_sfx_btns[1].text = _loc("set_off")
	if _lbl_default_horn != null:
		_lbl_default_horn.text = _loc("set_default_horn")
	if _horn_btns.size() == 3:
		_horn_btns[0].text = _loc("horn_1_label")
		_horn_btns[1].text = _loc("horn_2_label")
		_horn_btns[2].text = _loc("horn_3_label")

	# Tab 4: Other & Maps
	if _lbl_language != null:
		_lbl_language.text = _loc("set_language")
	if _lbl_time_row != null:
		_lbl_time_row.text = _loc("set_departure_time")
	if _time_preset_btns.size() == 3:
		_time_preset_btns[0].text = _loc("time_day")
		_time_preset_btns[1].text = _loc("time_sunset")
		_time_preset_btns[2].text = _loc("time_night")
	if _lbl_weather_row != null:
		_lbl_weather_row.text = _loc("set_road_weather")
	if _weather_btns.size() == 2:
		_weather_btns[0].text = _loc("weather_dry")
		_weather_btns[1].text = _loc("weather_wet")
	if _lbl_zone_row != null:
		_lbl_zone_row.text = _loc("set_teleport_zone") if _in_game_mode else _loc("launch_zone_label").trim_suffix(":")
	if _zone_btns.size() == 4:
		_zone_btns[0].text = _loc("zone_yard")
		_zone_btns[1].text = _loc("zone_bumps")
		_zone_btns[2].text = _loc("zone_mountain")
		_zone_btns[3].text = _loc("zone_highway")
	if _lbl_rescue_row != null:
		_lbl_rescue_row.text = _loc("set_rescue_btn")
	if _btn_rescue != null:
		_btn_rescue.text = _loc("pause_rescue")


func _sync_from_profile() -> void:
	_updating_ui = true
	if ProfileState != null:
		# Tab 0
		var steer_btn_idx: int = STEER_MODE_VALUES.find(ProfileState.steering_mode)
		_set_active_index(_steer_btns, steer_btn_idx if steer_btn_idx >= 0 else 0)
		_set_active_index(_steer_pos_btns, 1 if ProfileState.steer_position == "right" else 0)
		var sens_int: int = clampi(int(round(ProfileState.steer_sensitivity * 100.0)), 10, 100)
		if _slider_steer_sens != null:
			_slider_steer_sens.value = float(sens_int)
		if _lbl_steer_sens_val != null:
			_lbl_steer_sens_val.text = str(sens_int)
		_set_active_index(_gearbox_btns, clampi(ProfileState.gearbox_mode, 0, 1))
		_set_active_index(_seat_susp_btns, 0 if ProfileState.cockpit_seat_suspension else 1)

		# Tab 1
		var pax_idx: int = PASSENGER_PRESETS.find(ProfileState.passenger_count)
		_set_active_index(_pax_btns, pax_idx, true)
		_set_active_index(_luggage_btns, _nearest_float_idx(LUGGAGE_PRESETS, ProfileState.luggage_mass_kg), true)
		_set_active_index(_fuel_btns, _nearest_float_idx(FUEL_PRESETS, ProfileState.fuel_fill_ratio), true)
		_set_toggle_visual(_btn_abs, "ABS", ProfileState.abs_enabled, true)
		_set_toggle_visual(_btn_tcs, "TCS", ProfileState.tcs_enabled, true)
		_set_toggle_visual(_btn_esc, "ESC", _get_profile_esc_enabled(), true)
		_set_toggle_visual(_btn_hill, _loc("set_assist_hill"), ProfileState.hill_assist_enabled, true)
		_set_toggle_visual(_btn_auto_kneel, _loc("set_assist_kneel"), ProfileState.auto_kneel_on_door, true)
		_sync_livery_selection_ui(ProfileState.active_livery_path)

		# Tab 2
		_set_active_index(_fps_btns, 0 if ProfileState.target_fps <= 30 else 1)
		_set_active_index(_quality_btns, _quality_to_index(ProfileState.graphics_quality))
		var raw_aa: Variant = ProfileState.get("anti_aliasing_mode")
		var cur_aa: String = str(raw_aa) if (raw_aa != null and not str(raw_aa).strip_edges().is_empty()) else _recommended_aa_for_quality(ProfileState.graphics_quality)
		_set_active_index(_aa_btns, _aa_mode_to_index(cur_aa), true)
		_set_toggle_visual(_btn_mirrors, _loc("set_mirror_3d"), ProfileState.mirrors_enabled)
		_set_toggle_visual(_btn_pip_mirror, _loc("set_mirror_pip"), ProfileState.right_pip_mirror_enabled)
		_set_toggle_visual(_btn_hide_aux, _loc("set_hide_aux"), ProfileState.hide_aux_hud_in_cockpit)
		_set_toggle_visual(_btn_telemetry, _loc("set_telemetry"), ProfileState.telemetry_overlay_enabled)

		# Tab 3
		var m_pct: int = clampi(int(round(ProfileState.master_volume * 100.0)), 0, 100)
		var e_pct: int = clampi(int(round(ProfileState.engine_volume * 100.0)), 0, 100)
		var s_pct: int = clampi(int(round(ProfileState.sfx_volume * 100.0)), 0, 100)
		if _slider_vol_master != null:
			_slider_vol_master.value = float(m_pct)
		if _lbl_vol_master_val != null:
			_lbl_vol_master_val.text = "%d%%" % m_pct
		if _slider_vol_engine != null:
			_slider_vol_engine.value = float(e_pct)
		if _lbl_vol_engine_val != null:
			_lbl_vol_engine_val.text = "%d%%" % e_pct
		if _slider_vol_sfx != null:
			_slider_vol_sfx.value = float(s_pct)
		if _lbl_vol_sfx_val != null:
			_lbl_vol_sfx_val.text = "%d%%" % s_pct
		_set_active_index(_ui_sfx_btns, 0 if ProfileState.ui_sfx_enabled else 1)
		_set_active_index(_horn_btns, clampi(ProfileState.selected_horn_idx, 0, 2))

		# Tab 4
		_set_active_index(_lang_btns, 1 if ProfileState.language == "en" else 0)
		if not _in_game_mode:
			_current_time_preset = clampi(ProfileState.departure_time_preset, GameConstants.TimePreset.DAY, GameConstants.TimePreset.NIGHT)
			_current_wet_enabled = ProfileState.departure_weather_wet
			var z_idx: int = ZONE_IDS.find(ProfileState.departure_zone_id)
			_current_zone_idx = z_idx if z_idx >= 0 else 0

	_set_active_index(_time_preset_btns, _current_time_preset)
	_set_active_index(_weather_btns, 1 if _current_wet_enabled else 0)
	_set_active_index(_zone_btns, _current_zone_idx, true)
	if _rescue_row != null:
		_rescue_row.visible = _in_game_mode
	_refresh_specs_and_load_ui()
	_updating_ui = false


func _refresh_specs_and_load_ui() -> void:
	var bus_name: String = "BlueSky 45 Touring (BS-120S)"
	var hp_val: int = 375
	var nm_val: int = 1800
	var drive_str: String = "RWD BS-6MT 6-Speed" if _is_english() else "RWD BS-6MT 6 cấp"
	var susp_str: String = "ECAS 6 Air-Ride" if _is_english() else "Bầu hơi ECAS 6 bóng"
	var curb_kg: float = 12800.0
	var gvw_cap_kg: float = 17200.0
	var fuel_cap_l: float = 380.0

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
			hp_val = int(round(float(ed.get("max_power_hp", ed.get("max_hp", hp_val)))))
			nm_val = int(round(float(ed.get("max_torque_nm", nm_val))))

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
			if sd.has("max_power_hp"):
				hp_val = int(round(float(sd["max_power_hp"])))
			if sd.has("max_torque_nm"):
				nm_val = int(round(float(sd["max_torque_nm"])))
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
	var fuel_l: float = fuel_cap_l * fuel_r
	var fuel_kg: float = fuel_l * GameConstants.DIESEL_DENSITY_KG_PER_L
	var payload_kg: float = pax_kg + lug_kg + fuel_kg
	var total_kg: float = curb_kg + payload_kg

	if _lbl_spec_line1 != null:
		_lbl_spec_line1.text = "%s | %d HP / %d Nm | %.1f-%.1ft" % [
			bus_name, hp_val, nm_val, curb_kg / 1000.0, gvw_cap_kg / 1000.0
		]
	if _lbl_spec_line2 != null:
		_lbl_spec_line2.text = "%s | %s | 12.18x2.50x3.56m | 295/80R22.5" % [drive_str, susp_str]
	if _lbl_spec_mass != null:
		if _is_english():
			_lbl_spec_mass.text = "Live Weight: Curb %.0f kg + Load %.0f kg = %.0f kg / %.0f kg (%.0f L)" % [
				curb_kg, payload_kg, total_kg, gvw_cap_kg, fuel_l
			]
		else:
			_lbl_spec_mass.text = "Tổng tải trọng: Tự trọng %.0f kg + Tải %.0f kg = %.0f kg / %.0f kg (%.0f L)" % [
				curb_kg, payload_kg, total_kg, gvw_cap_kg, fuel_l
			]
	if _lbl_pax_val != null:
		_lbl_pax_val.text = "%d/45" % pax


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


# --- Header / Tab / Footer Handlers ---

func _on_tab_button_pressed(tab_idx: int) -> void:
	GameTheme.emit_ui_sfx("ui_tab")
	select_tab(tab_idx)


func _on_close_x_pressed() -> void:
	GameTheme.emit_ui_sfx("ui_back")
	close_modal()


func _on_apply_close_pressed() -> void:
	GameTheme.emit_ui_sfx("ui_confirm")
	close_modal()


func _on_slider_drag_ended(_value_changed: bool) -> void:
	GameTheme.emit_ui_sfx("ui_click")


# --- Tab 0 Handlers ---

func _on_steer_mode_selected(idx: int) -> void:
	if _updating_ui or ProfileState == null:
		return
	var ci: int = clampi(idx, 0, STEER_MODE_VALUES.size() - 1)
	ProfileState.steering_mode = STEER_MODE_VALUES[ci]
	_set_active_index(_steer_btns, ci)
	GameTheme.emit_ui_sfx("ui_toggle")
	_commit_settings_change()


func _on_steer_pos_selected(idx: int) -> void:
	if _updating_ui or ProfileState == null:
		return
	ProfileState.steer_position = "right" if idx == 1 else "left"
	_set_active_index(_steer_pos_btns, 1 if idx == 1 else 0)
	GameTheme.emit_ui_sfx("ui_toggle")
	_commit_settings_change()


func _on_steer_sens_changed(val: float) -> void:
	var iv: int = clampi(int(round(val)), 10, 100)
	if _lbl_steer_sens_val != null:
		_lbl_steer_sens_val.text = str(iv)
	if _updating_ui or ProfileState == null:
		return
	ProfileState.steer_sensitivity = float(iv) / 100.0
	_commit_settings_change()


func _on_gearbox_mode_selected(idx: int) -> void:
	if _updating_ui or ProfileState == null:
		return
	ProfileState.gearbox_mode = clampi(idx, GameConstants.GearboxMode.AUTO, GameConstants.GearboxMode.MANUAL)
	_set_active_index(_gearbox_btns, ProfileState.gearbox_mode)
	if _bus_ref != null and is_instance_valid(_bus_ref) and _bus_ref.has_method("set_gearbox_mode"):
		_bus_ref.call("set_gearbox_mode", ProfileState.gearbox_mode)
	GameTheme.emit_ui_sfx("ui_toggle")
	_commit_settings_change()


func _on_seat_susp_selected(idx: int) -> void:
	if _updating_ui or ProfileState == null:
		return
	ProfileState.cockpit_seat_suspension = (idx == 0)
	_set_active_index(_seat_susp_btns, 0 if ProfileState.cockpit_seat_suspension else 1)
	GameTheme.emit_ui_sfx("ui_toggle")
	_commit_settings_change()


# --- Tab 1 Handlers ---

func _on_pax_preset_selected(idx: int) -> void:
	if _updating_ui or ProfileState == null:
		return
	var ci: int = clampi(idx, 0, PASSENGER_PRESETS.size() - 1)
	ProfileState.passenger_count = PASSENGER_PRESETS[ci]
	_set_active_index(_pax_btns, ci, true)
	GameTheme.emit_ui_sfx("ui_click")
	_apply_live_load_to_bus()


func _on_pax_step(delta_pax: int) -> void:
	if _updating_ui or ProfileState == null:
		return
	ProfileState.passenger_count = clampi(ProfileState.passenger_count + delta_pax, 0, 45)
	_set_active_index(_pax_btns, PASSENGER_PRESETS.find(ProfileState.passenger_count), true)
	GameTheme.emit_ui_sfx("ui_click")
	_apply_live_load_to_bus()


func _on_luggage_selected(idx: int) -> void:
	if _updating_ui or ProfileState == null:
		return
	var ci: int = clampi(idx, 0, LUGGAGE_PRESETS.size() - 1)
	ProfileState.luggage_mass_kg = LUGGAGE_PRESETS[ci]
	_set_active_index(_luggage_btns, ci, true)
	GameTheme.emit_ui_sfx("ui_click")
	_apply_live_load_to_bus()


func _on_fuel_selected(idx: int) -> void:
	if _updating_ui or ProfileState == null:
		return
	var ci: int = clampi(idx, 0, FUEL_PRESETS.size() - 1)
	ProfileState.fuel_fill_ratio = FUEL_PRESETS[ci]
	_set_active_index(_fuel_btns, ci, true)
	GameTheme.emit_ui_sfx("ui_click")
	_apply_live_load_to_bus()


func _on_toggle_abs() -> void:
	if _updating_ui or ProfileState == null:
		return
	ProfileState.abs_enabled = not ProfileState.abs_enabled
	_set_toggle_visual(_btn_abs, "ABS", ProfileState.abs_enabled, true)
	GameTheme.emit_ui_sfx("ui_toggle")
	_apply_driver_assists_to_bus()


func _on_toggle_tcs() -> void:
	if _updating_ui or ProfileState == null:
		return
	ProfileState.tcs_enabled = not ProfileState.tcs_enabled
	_set_toggle_visual(_btn_tcs, "TCS", ProfileState.tcs_enabled, true)
	GameTheme.emit_ui_sfx("ui_toggle")
	_apply_driver_assists_to_bus()


func _on_toggle_esc() -> void:
	if _updating_ui or ProfileState == null:
		return
	var next_esc: bool = not _get_profile_esc_enabled()
	ProfileState.set("esc_enabled", next_esc)
	_set_toggle_visual(_btn_esc, "ESC", next_esc, true)
	GameTheme.emit_ui_sfx("ui_toggle")
	_apply_driver_assists_to_bus()


func _on_toggle_hill() -> void:
	if _updating_ui or ProfileState == null:
		return
	ProfileState.hill_assist_enabled = not ProfileState.hill_assist_enabled
	_set_toggle_visual(_btn_hill, _loc("set_assist_hill"), ProfileState.hill_assist_enabled, true)
	GameTheme.emit_ui_sfx("ui_toggle")
	_apply_driver_assists_to_bus()


func _on_toggle_auto_kneel() -> void:
	if _updating_ui or ProfileState == null:
		return
	ProfileState.auto_kneel_on_door = not ProfileState.auto_kneel_on_door
	_set_toggle_visual(_btn_auto_kneel, _loc("set_assist_kneel"), ProfileState.auto_kneel_on_door, true)
	GameTheme.emit_ui_sfx("ui_toggle")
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


func _validate_user_png_livery(raw_path: String) -> bool:
	var clean: String = raw_path.strip_edges().replace("\\", "/")
	if clean.is_empty() or clean.contains(".."):
		return false
	if not clean.begins_with(GameConstants.LIVERY_USER_DIR + "/"):
		return false
	if not clean.to_lower().ends_with(".png"):
		return false
	if not FileAccess.file_exists(clean):
		return false
	var f: FileAccess = FileAccess.open(clean, FileAccess.READ)
	if f == null:
		return false
	var byte_len: int = f.get_length()
	if byte_len <= 24 or byte_len > MAX_CUSTOM_LIVERY_BYTES:
		f.close()
		return false
	var header: PackedByteArray = f.get_buffer(24)
	f.close()
	if header.size() < 24:
		return false
	# Exact 8-byte PNG signature: \x89PNG\r\n\x1a\n
	if (
		header[0] != 0x89 or header[1] != 0x50 or header[2] != 0x4E or header[3] != 0x47
		or header[4] != 0x0D or header[5] != 0x0A or header[6] != 0x1A or header[7] != 0x0A
	):
		return false
	# IHDR chunk type at offset 12..15
	if header[12] != 0x49 or header[13] != 0x48 or header[14] != 0x44 or header[15] != 0x52:
		return false
	# Big-endian width & height in 1..2048 before decoding into RAM
	var img_w: int = (int(header[16]) << 24) | (int(header[17]) << 16) | (int(header[18]) << 8) | int(header[19])
	var img_h: int = (int(header[20]) << 24) | (int(header[21]) << 16) | (int(header[22]) << 8) | int(header[23])
	if img_w < 1 or img_h < 1 or img_w > MAX_CUSTOM_LIVERY_DIM or img_h > MAX_CUSTOM_LIVERY_DIM:
		return false
	return true


func _sync_livery_selection_ui(path: String) -> void:
	var p: String = path.strip_edges()
	if _lbl_livery_status != null and _livery_error_msg.is_empty():
		_lbl_livery_status.add_theme_color_override("font_color", GameTheme.COL_TEXT_MUTED)
	if p == GameConstants.TEMPLATE_LIVERY_PATH:
		_set_active_index(_livery_btns, 1, true)
		if _lbl_livery_status != null and _livery_error_msg.is_empty():
			_lbl_livery_status.text = _loc("hud_livery_tpl_lbl")
	elif p.begins_with(GameConstants.LIVERY_USER_DIR):
		_set_active_index(_livery_btns, 2, true)
		if _lbl_livery_status != null and _livery_error_msg.is_empty():
			_lbl_livery_status.text = Localization.tf("hud_livery_custom_fmt", [p.get_file()]) if Localization != null else p.get_file()
	else:
		_set_active_index(_livery_btns, 0, true)
		if _lbl_livery_status != null and _livery_error_msg.is_empty():
			_lbl_livery_status.text = _loc("hud_livery_default_lbl")


func _apply_livery_path(livery_path: String) -> void:
	_livery_error_msg = ""
	var clean: String = livery_path.strip_edges().replace("\\", "/")
	var applied: bool = false
	if _bus_ref != null and is_instance_valid(_bus_ref) and _bus_ref.has_method("apply_custom_livery"):
		var res: Variant = _bus_ref.call("apply_custom_livery", clean)
		applied = bool(res)
	else:
		if clean.begins_with(GameConstants.LIVERY_USER_DIR):
			applied = _validate_user_png_livery(clean)
		elif clean.begins_with("res://") and not clean.contains(".."):
			applied = ResourceLoader.exists(clean)
		else:
			applied = false
	if applied and ProfileState != null:
		ProfileState.active_livery_path = clean
		_sync_livery_selection_ui(clean)
		_commit_settings_change()
	elif not applied:
		_livery_error_msg = (
			"Invalid PNG livery (<= 2048x2048 required): %s" % clean.get_file()
			if _is_english()
			else "Lỗi nạp PNG (cần PNG hợp lệ <= 2048x2048): %s" % clean.get_file()
		)
		if _lbl_livery_status != null:
			_lbl_livery_status.add_theme_color_override("font_color", GameTheme.COL_TEXT_DANGER)
			_lbl_livery_status.text = _livery_error_msg
		if ProfileState != null:
			_sync_livery_selection_ui(ProfileState.active_livery_path)


func _on_livery_selected(idx: int) -> void:
	if _updating_ui:
		return
	GameTheme.emit_ui_sfx("ui_click")
	match idx:
		0:
			_apply_livery_path(GameConstants.DEFAULT_LIVERY_PATH)
		1:
			_apply_livery_path(GameConstants.TEMPLATE_LIVERY_PATH)
		2:
			var skins: Array[String] = _scan_user_livery_pngs()
			if skins.is_empty():
				_livery_error_msg = _loc("hud_livery_none")
				if _lbl_livery_status != null:
					_lbl_livery_status.add_theme_color_override("font_color", GameTheme.COL_TEXT_DANGER)
					_lbl_livery_status.text = _livery_error_msg
				return
			var chosen: String = skins[_user_livery_cursor % skins.size()]
			_user_livery_cursor = (_user_livery_cursor + 1) % skins.size()
			_apply_livery_path(chosen)


# --- Tab 2 Handlers ---

func _on_fps_selected(idx: int) -> void:
	if _updating_ui or ProfileState == null:
		return
	ProfileState.target_fps = 30 if idx == 0 else 60
	Engine.max_fps = ProfileState.target_fps
	_set_active_index(_fps_btns, 0 if idx == 0 else 1)
	GameTheme.emit_ui_sfx("ui_toggle")
	_commit_settings_change()


func _on_quality_selected(idx: int) -> void:
	if _updating_ui or ProfileState == null:
		return
	var clamped: int = clampi(idx, 0, 2)
	ProfileState.graphics_quality = _index_to_quality(clamped)
	var suggested_aa: String = _recommended_aa_for_quality(ProfileState.graphics_quality)
	ProfileState.set("anti_aliasing_mode", suggested_aa)
	_set_active_index(_quality_btns, clamped)
	_set_active_index(_aa_btns, _aa_mode_to_index(suggested_aa), true)
	GameTheme.emit_ui_sfx("ui_toggle")
	_commit_settings_change()


func _on_aa_selected(idx: int) -> void:
	if _updating_ui or ProfileState == null:
		return
	var clamped: int = clampi(idx, 0, AA_MODES.size() - 1)
	ProfileState.set("anti_aliasing_mode", AA_MODES[clamped])
	_set_active_index(_aa_btns, clamped, true)
	GameTheme.emit_ui_sfx("ui_toggle")
	_commit_settings_change()


func _on_toggle_mirrors() -> void:
	if _updating_ui or ProfileState == null:
		return
	ProfileState.mirrors_enabled = not ProfileState.mirrors_enabled
	_set_toggle_visual(_btn_mirrors, _loc("set_mirror_3d"), ProfileState.mirrors_enabled)
	GameTheme.emit_ui_sfx("ui_toggle")
	_commit_settings_change()


func _on_toggle_pip_mirror() -> void:
	if _updating_ui or ProfileState == null:
		return
	ProfileState.right_pip_mirror_enabled = not ProfileState.right_pip_mirror_enabled
	_set_toggle_visual(_btn_pip_mirror, _loc("set_mirror_pip"), ProfileState.right_pip_mirror_enabled)
	GameTheme.emit_ui_sfx("ui_toggle")
	_commit_settings_change()


func _on_toggle_hide_aux() -> void:
	if _updating_ui or ProfileState == null:
		return
	ProfileState.hide_aux_hud_in_cockpit = not ProfileState.hide_aux_hud_in_cockpit
	_set_toggle_visual(_btn_hide_aux, _loc("set_hide_aux"), ProfileState.hide_aux_hud_in_cockpit)
	GameTheme.emit_ui_sfx("ui_toggle")
	_commit_settings_change()


func _on_toggle_telemetry() -> void:
	if _updating_ui or ProfileState == null:
		return
	ProfileState.telemetry_overlay_enabled = not ProfileState.telemetry_overlay_enabled
	_set_toggle_visual(_btn_telemetry, _loc("set_telemetry"), ProfileState.telemetry_overlay_enabled)
	GameTheme.emit_ui_sfx("ui_toggle")
	_commit_settings_change()


# --- Tab 3 Handlers ---

func _on_master_vol_changed(val: float) -> void:
	var iv: int = clampi(int(round(val)), 0, 100)
	if _lbl_vol_master_val != null:
		_lbl_vol_master_val.text = "%d%%" % iv
	if _updating_ui or ProfileState == null:
		return
	ProfileState.master_volume = float(iv) / 100.0
	_commit_settings_change()


func _on_engine_vol_changed(val: float) -> void:
	var iv: int = clampi(int(round(val)), 0, 100)
	if _lbl_vol_engine_val != null:
		_lbl_vol_engine_val.text = "%d%%" % iv
	if _updating_ui or ProfileState == null:
		return
	ProfileState.engine_volume = float(iv) / 100.0
	_commit_settings_change()


func _on_sfx_vol_changed(val: float) -> void:
	var iv: int = clampi(int(round(val)), 0, 100)
	if _lbl_vol_sfx_val != null:
		_lbl_vol_sfx_val.text = "%d%%" % iv
	if _updating_ui or ProfileState == null:
		return
	ProfileState.sfx_volume = float(iv) / 100.0
	_commit_settings_change()


func _on_ui_sfx_selected(idx: int) -> void:
	if _updating_ui or ProfileState == null:
		return
	ProfileState.ui_sfx_enabled = (idx == 0)
	_set_active_index(_ui_sfx_btns, 0 if ProfileState.ui_sfx_enabled else 1)
	if ProfileState.ui_sfx_enabled:
		GameTheme.emit_ui_sfx("ui_toggle")
	_commit_settings_change()


func _on_horn_selected(idx: int) -> void:
	if _updating_ui or ProfileState == null:
		return
	ProfileState.selected_horn_idx = clampi(idx, 0, 2)
	_set_active_index(_horn_btns, ProfileState.selected_horn_idx)
	GameTheme.emit_ui_sfx("ui_toggle")
	_commit_settings_change()


# --- Tab 4 Handlers ---

func _on_language_selected(idx: int) -> void:
	if _updating_ui:
		return
	var next_lang: String = "en" if idx == 1 else "vi"
	if Localization != null:
		Localization.set_language(next_lang, true)
	elif ProfileState != null:
		ProfileState.language = next_lang
		ProfileState.save_profile()
	_set_active_index(_lang_btns, 1 if next_lang == "en" else 0)
	_livery_error_msg = ""
	_apply_translations()
	_sync_from_profile()
	GameTheme.emit_ui_sfx("ui_toggle")


func _on_time_preset_selected(idx: int) -> void:
	if _updating_ui:
		return
	var preset: int = clampi(idx, GameConstants.TimePreset.DAY, GameConstants.TimePreset.NIGHT)
	_current_time_preset = preset
	if ProfileState != null:
		ProfileState.departure_time_preset = preset
	_set_active_index(_time_preset_btns, preset)
	GameTheme.emit_ui_sfx("ui_toggle")
	_commit_settings_change()
	if _in_game_mode and EventBus != null:
		EventBus.sandbox_time_preset_requested.emit(preset)


func _on_weather_selected(idx: int) -> void:
	if _updating_ui:
		return
	var is_wet: bool = (idx == 1)
	_current_wet_enabled = is_wet
	if ProfileState != null:
		ProfileState.departure_weather_wet = is_wet
	_set_active_index(_weather_btns, 1 if is_wet else 0)
	GameTheme.emit_ui_sfx("ui_toggle")
	_commit_settings_change()
	if _in_game_mode and EventBus != null:
		EventBus.weather_changed.emit(
			"wet_after_rain" if is_wet else "dry_sunny",
			0.85 if is_wet else 0.0
		)


func _on_zone_selected(idx: int) -> void:
	if _updating_ui:
		return
	_current_zone_idx = clampi(idx, 0, ZONE_IDS.size() - 1)
	var zid: String = ZONE_IDS[_current_zone_idx]
	if ProfileState != null:
		ProfileState.departure_zone_id = zid
	_set_active_index(_zone_btns, _current_zone_idx, true)
	GameTheme.emit_ui_sfx("ui_click")
	_commit_settings_change()
	if _in_game_mode and EventBus != null:
		EventBus.sandbox_teleport_requested.emit(zid)


func _on_rescue_pressed() -> void:
	GameTheme.emit_ui_sfx("ui_confirm")
	if _in_game_mode and EventBus != null:
		EventBus.sandbox_rescue_requested.emit()
	close_modal()


# --- External EventBus Listeners ---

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
	_livery_error_msg = ""
	_sync_livery_selection_ui(livery_path)


func _on_language_changed(_lang_code: String) -> void:
	_livery_error_msg = ""
	_apply_translations()
	_sync_from_profile()
