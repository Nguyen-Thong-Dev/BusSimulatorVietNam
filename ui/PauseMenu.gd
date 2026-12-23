class_name PauseMenu
extends Control

# Dedicated Commercial BUSSID-Grade In-Game Pause Menu (v0.1.16)
# - PROCESS_MODE_ALWAYS, PRESET_FULL_RECT, centered 440x380 matte charcoal + 2px Warm Amber bezel
# - Quick Actions: Resume, Settings (hands off without unpausing), Tow/Rescue, 4-Zone Quick Teleport, Return to Garage
# - Bilingual VI/EN auto-refresh on EventBus.language_changed, tactile UISfx, strict 0-orphan cleanup

signal pause_visibility_changed(is_open: bool)
signal open_settings_requested()
signal return_to_garage_requested()

const ZONE_IDS: Array[String] = ["yard", "bumps", "mountain", "highway"]

var _backdrop: ColorRect = null
var _card: PanelContainer = null
var _lbl_title: Label = null
var _btn_close_x: Button = null
var _btn_resume: Button = null
var _btn_settings: Button = null
var _btn_rescue: Button = null
var _lbl_teleport: Label = null
var _zone_btns: Array[Button] = []
var _btn_garage: Button = null

var _all_styled_buttons: Array[Button] = []

var _sb_card: StyleBoxFlat = null
var _sb_close: StyleBoxFlat = null
var _sb_close_hl: StyleBoxFlat = null
var _sb_resume: StyleBoxFlat = null
var _sb_resume_hl: StyleBoxFlat = null
var _sb_settings: StyleBoxFlat = null
var _sb_settings_hl: StyleBoxFlat = null
var _sb_rescue: StyleBoxFlat = null
var _sb_rescue_hl: StyleBoxFlat = null
var _sb_zone: StyleBoxFlat = null
var _sb_zone_hl: StyleBoxFlat = null
var _sb_garage: StyleBoxFlat = null
var _sb_garage_hl: StyleBoxFlat = null


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_STOP
	visible = false
	_init_styles()
	_build_ui()
	_connect_signals()
	_apply_translations()


func _exit_tree() -> void:
	_disconnect_signals()
	if visible and is_inside_tree() and get_tree() != null:
		get_tree().paused = false
	if _card != null and is_instance_valid(_card):
		_card.remove_theme_stylebox_override("panel")
	for b: Button in _all_styled_buttons:
		if b != null and is_instance_valid(b):
			b.remove_theme_stylebox_override("normal")
			b.remove_theme_stylebox_override("hover")
			b.remove_theme_stylebox_override("pressed")
			b.remove_theme_stylebox_override("disabled")
	_all_styled_buttons.clear()
	_zone_btns.clear()
	_backdrop = null
	_card = null
	_lbl_title = null
	_btn_close_x = null
	_btn_resume = null
	_btn_settings = null
	_btn_rescue = null
	_lbl_teleport = null
	_btn_garage = null
	_sb_card = null
	_sb_close = null
	_sb_close_hl = null
	_sb_resume = null
	_sb_resume_hl = null
	_sb_settings = null
	_sb_settings_hl = null
	_sb_rescue = null
	_sb_rescue_hl = null
	_sb_zone = null
	_sb_zone_hl = null
	_sb_garage = null
	_sb_garage_hl = null


func is_open() -> bool:
	return visible


func open_pause() -> void:
	_apply_translations()
	visible = true
	if is_inside_tree() and get_tree() != null:
		get_tree().paused = true
	GameTheme.emit_ui_sfx("ui_click")
	pause_visibility_changed.emit(true)


func close_pause() -> void:
	visible = false
	if is_inside_tree() and get_tree() != null:
		get_tree().paused = false
	pause_visibility_changed.emit(false)


func toggle_pause() -> void:
	if visible:
		GameTheme.emit_ui_sfx("ui_back")
		close_pause()
	else:
		open_pause()


func _connect_signals() -> void:
	if EventBus == null:
		return
	if not EventBus.language_changed.is_connected(_on_language_changed):
		EventBus.language_changed.connect(_on_language_changed)


func _disconnect_signals() -> void:
	if EventBus == null:
		return
	if EventBus.language_changed.is_connected(_on_language_changed):
		EventBus.language_changed.disconnect(_on_language_changed)


func _init_styles() -> void:
	_sb_card = GameTheme.make_panel_box(
		GameTheme.COL_BG_DARK,
		GameTheme.COL_AMBER_BORDER,
		8,
		2,
		18.0,
		14.0,
		12
	)
	_sb_close = GameTheme.make_bevel_button(GameTheme.COL_RED_CLOSE, Color(0.95, 0.34, 0.34, 1.0), 5, 4.0, 2.0, 2)
	_sb_close_hl = GameTheme.make_bevel_button(GameTheme.COL_RED_CLOSE_HL, Color(1.0, 0.48, 0.48, 1.0), 5, 4.0, 2.0, 2)

	_sb_resume = GameTheme.make_bevel_button(GameTheme.COL_PLAY_FREE, GameTheme.COL_PLAY_FREE_HL, 6, 14.0, 6.0, 3)
	_sb_resume_hl = GameTheme.make_bevel_button(GameTheme.COL_PLAY_FREE_HL, Color(0.42, 0.88, 0.42, 1.0), 6, 14.0, 6.0, 3)

	_sb_settings = GameTheme.make_bevel_button(GameTheme.COL_AMBER, GameTheme.COL_AMBER_BRIGHT, 6, 14.0, 6.0, 3)
	_sb_settings_hl = GameTheme.make_bevel_button(GameTheme.COL_AMBER_BRIGHT, Color(1.0, 0.80, 0.34, 1.0), 6, 14.0, 6.0, 3)

	_sb_rescue = GameTheme.make_bevel_button(Color(0.28, 0.24, 0.17, 0.98), GameTheme.COL_AMBER_BORDER, 6, 12.0, 5.0, 3)
	_sb_rescue_hl = GameTheme.make_bevel_button(Color(0.40, 0.32, 0.19, 1.0), GameTheme.COL_AMBER_BRIGHT, 6, 12.0, 5.0, 3)

	_sb_zone = GameTheme.make_bevel_button(GameTheme.COL_STEEL_BTN, GameTheme.COL_STEEL_BORDER, 5, 4.0, 4.0, 2)
	_sb_zone_hl = GameTheme.make_bevel_button(GameTheme.COL_STEEL_HOVER, GameTheme.COL_AMBER_BORDER, 5, 4.0, 4.0, 2)

	_sb_garage = GameTheme.make_bevel_button(GameTheme.COL_RED_CLOSE, Color(0.95, 0.32, 0.32, 1.0), 6, 14.0, 6.0, 3)
	_sb_garage_hl = GameTheme.make_bevel_button(GameTheme.COL_RED_CLOSE_HL, Color(1.0, 0.48, 0.46, 1.0), 6, 14.0, 6.0, 3)


func _build_ui() -> void:
	_backdrop = ColorRect.new()
	_backdrop.name = "Backdrop"
	_backdrop.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_backdrop.color = Color(0.0, 0.0, 0.0, 0.62)
	_backdrop.mouse_filter = Control.MOUSE_FILTER_STOP
	add_child(_backdrop)

	var center: CenterContainer = CenterContainer.new()
	center.name = "CenterContainer"
	center.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(center)

	_card = PanelContainer.new()
	_card.name = "PauseCard"
	_card.custom_minimum_size = Vector2(440.0, 380.0)
	_card.add_theme_stylebox_override("panel", _sb_card)
	center.add_child(_card)

	var root_vbox: VBoxContainer = VBoxContainer.new()
	root_vbox.add_theme_constant_override("separation", 9)
	_card.add_child(root_vbox)

	# --- Header + Crisp 2px Warm Amber Accent Divider ---
	var hdr_wrap: VBoxContainer = VBoxContainer.new()
	hdr_wrap.add_theme_constant_override("separation", 6)
	root_vbox.add_child(hdr_wrap)

	var header: HBoxContainer = HBoxContainer.new()
	header.add_theme_constant_override("separation", 8)
	hdr_wrap.add_child(header)

	var left_sp: Control = Control.new()
	left_sp.custom_minimum_size = Vector2(32.0, 32.0)
	header.add_child(left_sp)

	_lbl_title = Label.new()
	_lbl_title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_lbl_title.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_lbl_title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	GameTheme.style_label(_lbl_title, 20, GameTheme.COL_TEXT_AMBER, true, true)
	header.add_child(_lbl_title)

	_btn_close_x = _create_button("X", _sb_close, _sb_close_hl, 32.0, 32.0, 14, true)
	_btn_close_x.pressed.connect(_on_close_x_pressed)
	header.add_child(_btn_close_x)

	var amber_rule: ColorRect = ColorRect.new()
	amber_rule.custom_minimum_size = Vector2(0.0, 2.0)
	amber_rule.color = GameTheme.COL_AMBER
	hdr_wrap.add_child(amber_rule)

	# --- Primary Action Buttons ---
	_btn_resume = _create_button("", _sb_resume, _sb_resume_hl, 200.0, 44.0, 15, true)
	_btn_resume.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_btn_resume.pressed.connect(_on_resume_pressed)
	root_vbox.add_child(_btn_resume)

	_btn_settings = _create_button("", _sb_settings, _sb_settings_hl, 200.0, 42.0, 14, true)
	_btn_settings.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_btn_settings.pressed.connect(_on_settings_pressed)
	root_vbox.add_child(_btn_settings)

	_btn_rescue = _create_button("", _sb_rescue, _sb_rescue_hl, 200.0, 38.0, 13, false)
	_btn_rescue.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_btn_rescue.pressed.connect(_on_rescue_pressed)
	root_vbox.add_child(_btn_rescue)

	# --- Compact 4-Zone Quick Teleport Row ---
	var div_top: ColorRect = ColorRect.new()
	div_top.custom_minimum_size = Vector2(0.0, 1.0)
	div_top.color = Color(0.28, 0.30, 0.35, 0.85)
	root_vbox.add_child(div_top)

	var tp_wrap: VBoxContainer = VBoxContainer.new()
	tp_wrap.add_theme_constant_override("separation", 5)
	root_vbox.add_child(tp_wrap)

	_lbl_teleport = Label.new()
	GameTheme.style_label(_lbl_teleport, 12, GameTheme.COL_TEXT_MUTED, false, true)
	tp_wrap.add_child(_lbl_teleport)

	var tp_row: HBoxContainer = HBoxContainer.new()
	tp_row.add_theme_constant_override("separation", 5)
	tp_wrap.add_child(tp_row)

	for zi: int in range(ZONE_IDS.size()):
		var zb: Button = _create_button("", _sb_zone, _sb_zone_hl, 48.0, 32.0, 11, false)
		zb.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		zb.pressed.connect(_on_zone_pressed.bind(ZONE_IDS[zi]))
		tp_row.add_child(zb)
		_zone_btns.append(zb)

	var div_bot: ColorRect = ColorRect.new()
	div_bot.custom_minimum_size = Vector2(0.0, 1.0)
	div_bot.color = Color(0.28, 0.30, 0.35, 0.85)
	root_vbox.add_child(div_bot)

	# --- Return to Garage (Main Menu) ---
	_btn_garage = _create_button("", _sb_garage, _sb_garage_hl, 200.0, 42.0, 14, true)
	_btn_garage.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_btn_garage.pressed.connect(_on_return_garage_pressed)
	root_vbox.add_child(_btn_garage)


func _create_button(
	text: String,
	normal_sb: StyleBoxFlat,
	hover_sb: StyleBoxFlat,
	min_w: float,
	min_h: float,
	font_sz: int,
	use_display: bool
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


func _loc(key: String) -> String:
	if Localization != null:
		return Localization.t(key)
	return key


func _is_english() -> bool:
	return Localization != null and Localization.get_language() == Localization.LANG_EN


func _apply_translations() -> void:
	if _lbl_title != null:
		_lbl_title.text = _loc("pause_title")
	if _btn_resume != null:
		_btn_resume.text = _loc("pause_resume")
	if _btn_settings != null:
		_btn_settings.text = _loc("pause_settings")
	if _btn_rescue != null:
		_btn_rescue.text = _loc("pause_rescue")
	if _lbl_teleport != null:
		_lbl_teleport.text = _loc("pause_teleport_lbl")
	if _btn_garage != null:
		_btn_garage.text = _loc("pause_garage")
	if _zone_btns.size() == 4:
		if _is_english():
			_zone_btns[0].text = "Terminal"
			_zone_btns[1].text = "Bumps"
			_zone_btns[2].text = "Pass 10%"
			_zone_btns[3].text = "Highway"
		else:
			_zone_btns[0].text = "Sân Bến Xe"
			_zone_btns[1].text = "Lồi Lõm"
			_zone_btns[2].text = "Đèo 10%"
			_zone_btns[3].text = "Quốc Lộ"


func _on_close_x_pressed() -> void:
	GameTheme.emit_ui_sfx("ui_back")
	close_pause()


func _on_resume_pressed() -> void:
	GameTheme.emit_ui_sfx("ui_confirm")
	close_pause()


func _on_settings_pressed() -> void:
	GameTheme.emit_ui_sfx("ui_click")
	visible = false
	open_settings_requested.emit()


func _on_rescue_pressed() -> void:
	GameTheme.emit_ui_sfx("ui_confirm")
	if EventBus != null:
		EventBus.sandbox_rescue_requested.emit()
	close_pause()


func _on_zone_pressed(zone_id: String) -> void:
	GameTheme.emit_ui_sfx("ui_click")
	if EventBus != null:
		EventBus.sandbox_teleport_requested.emit(zone_id)
	close_pause()


func _on_return_garage_pressed() -> void:
	GameTheme.emit_ui_sfx("ui_back")
	visible = false
	if is_inside_tree() and get_tree() != null:
		get_tree().paused = false
	pause_visibility_changed.emit(false)
	return_to_garage_requested.emit()


func _on_language_changed(_lang_code: String) -> void:
	_apply_translations()
