class_name PauseMenu
extends Control

# Dedicated Commercial Sculpted Mobile In-Game Pause Menu (v0.1.19)
# - PROCESS_MODE_ALWAYS, PRESET_FULL_RECT, roomy 552x536 satin-matte card (zero harsh orange frame)
# - Uniform D/R mobile thumb-sized 50-58px sculpted buttons with HD atlas icons, 1P Seat & Mirrors
#   shortcut, and zero-flicker Settings handoff
# - Bilingual VI/EN auto-refresh on EventBus.language_changed, tactile UISfx, strict 0-orphan cleanup

signal pause_visibility_changed(is_open: bool)
signal open_settings_requested()
signal return_to_garage_requested()

const ZONE_IDS: Array[String] = ["yard", "bumps", "mountain", "highway"]

var _backdrop: ColorRect = null
var _center: CenterContainer = null
var _card: PanelContainer = null
var _arm_seq: int = 0
var _lbl_title: Label = null
var _btn_close_x: Button = null
var _btn_resume: Button = null
var _btn_seat_mirror: Button = null
var _btn_settings: Button = null
var _btn_rescue: Button = null
var _lbl_teleport: Label = null
var _zone_btns: Array[Button] = []
var _btn_garage: Button = null

var _all_styled_buttons: Array[Button] = []

var _sb_card: StyleBox = null
var _sb_close: StyleBox = null
var _sb_close_hl: StyleBox = null
var _sb_resume: StyleBox = null
var _sb_resume_hl: StyleBox = null
var _sb_seat_mirror: StyleBox = null
var _sb_seat_mirror_hl: StyleBox = null
var _sb_settings: StyleBox = null
var _sb_settings_hl: StyleBox = null
var _sb_rescue: StyleBox = null
var _sb_rescue_hl: StyleBox = null
var _sb_zone: StyleBox = null
var _sb_zone_hl: StyleBox = null
var _sb_garage: StyleBox = null
var _sb_garage_hl: StyleBox = null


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
	_arm_seq += 1
	_disconnect_signals()
	if visible and is_inside_tree() and get_tree() != null:
		get_tree().paused = false
	if _card != null and is_instance_valid(_card):
		_card.remove_theme_stylebox_override("panel")
	for b: Button in _all_styled_buttons:
		if b != null and is_instance_valid(b):
			for conn: Dictionary in b.pressed.get_connections():
				b.pressed.disconnect(conn["callable"])
			b.icon = null
			for k: String in ["normal", "hover", "pressed", "disabled"]:
				b.remove_theme_stylebox_override(k)
	_all_styled_buttons.clear()
	_zone_btns.clear()
	_backdrop = null; _center = null; _card = null; _lbl_title = null; _lbl_teleport = null
	_btn_close_x = null; _btn_resume = null; _btn_seat_mirror = null
	_btn_settings = null; _btn_rescue = null; _btn_garage = null
	_sb_card = null; _sb_close = null; _sb_close_hl = null
	_sb_resume = null; _sb_resume_hl = null; _sb_seat_mirror = null; _sb_seat_mirror_hl = null
	_sb_settings = null; _sb_settings_hl = null; _sb_rescue = null; _sb_rescue_hl = null
	_sb_zone = null; _sb_zone_hl = null; _sb_garage = null; _sb_garage_hl = null


func is_open() -> bool:
	return visible


func open_pause() -> void:
	_arm_seq += 1
	var arm_seq: int = _arm_seq
	_set_buttons_mouse_filter(Control.MOUSE_FILTER_IGNORE)
	_apply_translations()
	visible = true
	var vp_sz: Vector2 = get_viewport_rect().size
	if vp_sz.x > 1.0 and vp_sz.y > 1.0:
		size = vp_sz
	if _center != null and is_instance_valid(_center):
		_center.size = size
		_center.queue_sort()
	if get_viewport() != null:
		get_viewport().gui_release_focus()
	if is_inside_tree() and get_tree() != null:
		get_tree().paused = true
	GameTheme.emit_ui_sfx("ui_click")
	pause_visibility_changed.emit(true)
	call_deferred("_arm_modal_buttons", arm_seq)


func close_pause() -> void:
	_arm_seq += 1
	visible = false
	if is_inside_tree() and get_tree() != null:
		get_tree().paused = false
	pause_visibility_changed.emit(false)


func _set_buttons_mouse_filter(filter_mode: Control.MouseFilter) -> void:
	for b: Button in _all_styled_buttons:
		if b != null and is_instance_valid(b):
			b.mouse_filter = filter_mode


func _arm_modal_buttons(seq: int) -> void:
	if seq != _arm_seq or not visible:
		return
	_set_buttons_mouse_filter(Control.MOUSE_FILTER_STOP)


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
	_sb_card = GameTheme.make_skin_panel("matte", 20.0, 16.0)
	_sb_close = GameTheme.make_skin_button("crimson", 6.0, 6.0)
	_sb_close_hl = GameTheme.make_skin_button("crimson_hover", 6.0, 6.0)
	_sb_resume = GameTheme.make_skin_button("emerald", 18.0, 8.0)
	_sb_resume_hl = GameTheme.make_skin_button("emerald_hover", 18.0, 8.0)
	_sb_seat_mirror = GameTheme.make_skin_button("steel", 18.0, 8.0)
	_sb_seat_mirror_hl = GameTheme.make_skin_button("amber_hover", 18.0, 8.0)
	_sb_settings = GameTheme.make_skin_button("amber", 18.0, 8.0)
	_sb_settings_hl = GameTheme.make_skin_button("amber_hover", 18.0, 8.0)
	_sb_rescue = GameTheme.make_skin_button("steel", 16.0, 8.0)
	_sb_rescue_hl = GameTheme.make_skin_button("steel_hover", 16.0, 8.0)
	_sb_zone = GameTheme.make_skin_button("steel", 8.0, 6.0)
	_sb_zone_hl = GameTheme.make_skin_button("steel_hover", 8.0, 6.0)
	_sb_garage = GameTheme.make_skin_button("crimson", 18.0, 8.0)
	_sb_garage_hl = GameTheme.make_skin_button("crimson_hover", 18.0, 8.0)


func _build_ui() -> void:
	_backdrop = ColorRect.new()
	_backdrop.name = "Backdrop"
	_backdrop.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_backdrop.color = Color(0.0, 0.0, 0.0, 0.64)
	_backdrop.mouse_filter = Control.MOUSE_FILTER_STOP
	add_child(_backdrop)

	_center = CenterContainer.new()
	_center.name = "CenterContainer"
	_center.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(_center)

	_card = PanelContainer.new()
	_card.name = "PauseCard"
	_card.custom_minimum_size = Vector2(552.0, 536.0)
	_card.add_theme_stylebox_override("panel", _sb_card)
	_center.add_child(_card)

	var root_vbox: VBoxContainer = VBoxContainer.new()
	root_vbox.add_theme_constant_override("separation", 8)
	_card.add_child(root_vbox)

	# --- Header + Crisp 2px Warm Amber Accent Divider ---
	var hdr_wrap: VBoxContainer = VBoxContainer.new()
	hdr_wrap.add_theme_constant_override("separation", 6)
	root_vbox.add_child(hdr_wrap)

	var header: HBoxContainer = HBoxContainer.new()
	header.add_theme_constant_override("separation", 10)
	hdr_wrap.add_child(header)

	var left_sp: Control = Control.new()
	left_sp.custom_minimum_size = Vector2(50.0, 50.0)
	header.add_child(left_sp)

	_lbl_title = Label.new()
	_lbl_title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_lbl_title.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_lbl_title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	GameTheme.style_label(_lbl_title, 22, GameTheme.COL_TEXT_AMBER, true, true)
	header.add_child(_lbl_title)

	_btn_close_x = _create_button("", _sb_close, _sb_close_hl, 50.0, 50.0, 18, true, "exit_x", 24)
	_btn_close_x.icon_alignment = HORIZONTAL_ALIGNMENT_CENTER
	if _btn_close_x.icon == null:
		_btn_close_x.text = "X"
	_btn_close_x.pressed.connect(_on_close_x_pressed)
	header.add_child(_btn_close_x)

	var amber_rule: ColorRect = ColorRect.new()
	amber_rule.custom_minimum_size = Vector2(0.0, 2.0)
	amber_rule.color = GameTheme.COL_AMBER
	hdr_wrap.add_child(amber_rule)

	# --- Primary Thumb-Friendly Action Buttons ---
	_btn_resume = _create_button("", _sb_resume, _sb_resume_hl, 220.0, 58.0, 18, true, "play_drive", 24)
	_btn_resume.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_btn_resume.pressed.connect(_on_resume_pressed)
	root_vbox.add_child(_btn_resume)

	_btn_seat_mirror = _create_button("", _sb_seat_mirror, _sb_seat_mirror_hl, 220.0, 52.0, 16, true, "mirror", 24)
	_btn_seat_mirror.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_btn_seat_mirror.add_theme_color_override("font_color", GameTheme.COL_TEXT_AMBER)
	_btn_seat_mirror.pressed.connect(_on_seat_mirror_pressed)
	root_vbox.add_child(_btn_seat_mirror)

	_btn_settings = _create_button("", _sb_settings, _sb_settings_hl, 220.0, 54.0, 17, true, "settings", 24)
	_btn_settings.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_btn_settings.pressed.connect(_on_settings_pressed)
	root_vbox.add_child(_btn_settings)

	_btn_rescue = _create_button("", _sb_rescue, _sb_rescue_hl, 220.0, 52.0, 16, false, "rescue", 24)
	_btn_rescue.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_btn_rescue.pressed.connect(_on_rescue_pressed)
	root_vbox.add_child(_btn_rescue)

	# --- 4-Zone Quick Teleport Row ---
	var div_top: ColorRect = ColorRect.new()
	div_top.custom_minimum_size = Vector2(0.0, 1.0)
	div_top.color = Color(0.32, 0.35, 0.42, 0.65)
	root_vbox.add_child(div_top)

	var tp_wrap: VBoxContainer = VBoxContainer.new()
	tp_wrap.add_theme_constant_override("separation", 5)
	root_vbox.add_child(tp_wrap)

	_lbl_teleport = Label.new()
	GameTheme.style_label(_lbl_teleport, 14, GameTheme.COL_TEXT_MUTED, false, true)
	tp_wrap.add_child(_lbl_teleport)

	var tp_row: HBoxContainer = HBoxContainer.new()
	tp_row.add_theme_constant_override("separation", 6)
	tp_wrap.add_child(tp_row)

	for zi: int in range(ZONE_IDS.size()):
		var zb: Button = _create_button("", _sb_zone, _sb_zone_hl, 64.0, 50.0, 15, false)
		zb.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		zb.pressed.connect(_on_zone_pressed.bind(ZONE_IDS[zi]))
		tp_row.add_child(zb)
		_zone_btns.append(zb)

	var div_bot: ColorRect = ColorRect.new()
	div_bot.custom_minimum_size = Vector2(0.0, 1.0)
	div_bot.color = Color(0.32, 0.35, 0.42, 0.65)
	root_vbox.add_child(div_bot)

	# --- Return to Garage (Main Menu) ---
	_btn_garage = _create_button("", _sb_garage, _sb_garage_hl, 220.0, 54.0, 17, true, "garage_wrench", 24)
	_btn_garage.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_btn_garage.pressed.connect(_on_return_garage_pressed)
	root_vbox.add_child(_btn_garage)


func _create_button(
	text: String, normal_sb: StyleBox, hover_sb: StyleBox, min_w: float, min_h: float,
	font_sz: int, use_display: bool, icon_name: String = "", icon_max_px: int = 24
) -> Button:
	var btn: Button = Button.new()
	btn.text = text
	btn.custom_minimum_size = Vector2(min_w, min_h)
	GameTheme.style_button_fonts(btn, font_sz, use_display, true, Color(1.0, 1.0, 1.0, 1.0))
	btn.add_theme_stylebox_override("normal", normal_sb)
	btn.add_theme_stylebox_override("hover", hover_sb)
	btn.add_theme_stylebox_override("pressed", hover_sb)
	btn.add_theme_stylebox_override("disabled", normal_sb)
	if not icon_name.is_empty():
		var at: AtlasTexture = GameTheme.make_icon_atlas_texture(icon_name)
		if at != null:
			btn.icon = at
			btn.expand_icon = true
			btn.add_theme_constant_override("icon_max_width", icon_max_px)
			btn.add_theme_constant_override("h_separation", 10)
	_all_styled_buttons.append(btn)
	return btn


func _loc(key: String) -> String:
	return Localization.t(key) if Localization != null else key

func _is_english() -> bool:
	return Localization != null and Localization.get_language() == Localization.LANG_EN


func _apply_translations() -> void:
	if _lbl_title != null:
		_lbl_title.text = _loc("pause_title")
	if _btn_resume != null:
		_btn_resume.text = _loc("pause_resume")
	if _btn_seat_mirror != null:
		_btn_seat_mirror.text = _loc("pause_seat_mirror")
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

func _on_seat_mirror_pressed() -> void:
	GameTheme.emit_ui_sfx("ui_click")
	close_pause()
	if EventBus != null:
		EventBus.request_seat_mirror_adjuster.emit()

func _on_settings_pressed() -> void:
	_arm_seq += 1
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
	_arm_seq += 1
	GameTheme.emit_ui_sfx("ui_back")
	visible = false
	if is_inside_tree() and get_tree() != null:
		get_tree().paused = false
	pause_visibility_changed.emit(false)
	return_to_garage_requested.emit()

func _on_language_changed(_lang_code: String) -> void:
	_apply_translations()
