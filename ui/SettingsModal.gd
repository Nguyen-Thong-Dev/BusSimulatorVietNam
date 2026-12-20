class_name SettingsModal
extends Control

# Pause & Driving Settings Modal (v0.1.0, PROCESS_MODE_ALWAYS)
# Pauses WorldContainer cleanly while open and immediately persists changes to ProfileState.

signal modal_visibility_changed(is_open: bool)

var _backdrop: ColorRect = null
var _card: PanelContainer = null

var _steer_btns: Array[Button] = []
var _gearbox_btns: Array[Button] = []
var _mirrors_btns: Array[Button] = []
var _seat_susp_btns: Array[Button] = []
var _hide_aux_btns: Array[Button] = []
var _telemetry_btns: Array[Button] = []

var _volume_slider: HSlider = null
var _volume_value_label: Label = null
var _updating_ui: bool = false

var _sb_card: StyleBoxFlat = null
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
	_sync_from_profile()


func _exit_tree() -> void:
	if visible and is_inside_tree() and get_tree() != null:
		get_tree().paused = false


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


func _init_styles() -> void:
	_sb_card = StyleBoxFlat.new()
	_sb_card.bg_color = Color(0.06, 0.09, 0.14, 0.96)
	_sb_card.border_color = Color(0.32, 0.50, 0.68, 0.85)
	_sb_card.set_border_width_all(2)
	_sb_card.set_corner_radius_all(12)
	_sb_card.content_margin_left = 20.0
	_sb_card.content_margin_right = 20.0
	_sb_card.content_margin_top = 16.0
	_sb_card.content_margin_bottom = 16.0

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
	sb.content_margin_top = 6.0
	sb.content_margin_bottom = 6.0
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
	_card.custom_minimum_size = Vector2(580.0, 490.0)
	_card.add_theme_stylebox_override("panel", _sb_card)
	center.add_child(_card)

	var root_vbox: VBoxContainer = VBoxContainer.new()
	root_vbox.add_theme_constant_override("separation", 10)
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
	title.add_theme_font_size_override("font_size", 18)
	title.add_theme_color_override("font_color", Color(0.95, 0.98, 1.0, 1.0))
	title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	header.add_child(title)

	var close_x: Button = _create_styled_button("X", _sb_btn_normal, 36.0, 32.0)
	close_x.pressed.connect(close_modal)
	header.add_child(close_x)

	var sep_top: HSeparator = HSeparator.new()
	root_vbox.add_child(sep_top)

	# Scroll container for mobile aspect safety
	var scroll: ScrollContainer = ScrollContainer.new()
	scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	scroll.custom_minimum_size = Vector2(536.0, 340.0)
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	root_vbox.add_child(scroll)

	var body: VBoxContainer = VBoxContainer.new()
	body.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	body.add_theme_constant_override("separation", 11)
	scroll.add_child(body)

	# 1. Steering Mode
	_steer_btns = _add_segmented_row(
		body,
		"Che do lai",
		["Vo lang", "Nut bam", "Nghieng Gyro"],
		_on_steering_mode_selected
	)

	# 2. Gearbox Mode
	_gearbox_btns = _add_segmented_row(
		body,
		"Hop so",
		["Tu dong P/R/N/D", "Ban tu dong M1-M6"],
		_on_gearbox_mode_selected
	)

	# 3. 3D Mirrors
	_mirrors_btns = _add_bool_row(body, "Guong chieu hau 3D", _on_mirrors_selected)

	# 4. 1P Air-Seat Suspension
	_seat_susp_btns = _add_bool_row(body, "Ghe hoi giam xoc 1P", _on_seat_susp_selected)

	# 5. Hide Aux HUD in 1P Cockpit
	_hide_aux_btns = _add_bool_row(body, "An nut phu trong Buong lai 1P", _on_hide_aux_selected)

	# 6. Telemetry Overlay
	_telemetry_btns = _add_bool_row(body, "Bang thong so ky thuat", _on_telemetry_selected)

	# 7. Master Volume Slider
	var vol_row: HBoxContainer = HBoxContainer.new()
	vol_row.add_theme_constant_override("separation", 12)
	body.add_child(vol_row)

	var vol_lbl: Label = Label.new()
	vol_lbl.text = "Am luong tong"
	vol_lbl.custom_minimum_size = Vector2(210.0, 0.0)
	vol_lbl.add_theme_font_size_override("font_size", 14)
	vol_lbl.add_theme_color_override("font_color", Color(0.86, 0.91, 0.96, 1.0))
	vol_row.add_child(vol_lbl)

	_volume_slider = HSlider.new()
	_volume_slider.min_value = 0.0
	_volume_slider.max_value = 100.0
	_volume_slider.step = 1.0
	_volume_slider.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_volume_slider.custom_minimum_size = Vector2(180.0, 28.0)
	_volume_slider.focus_mode = Control.FOCUS_NONE
	_volume_slider.value_changed.connect(_on_volume_changed)
	vol_row.add_child(_volume_slider)

	_volume_value_label = Label.new()
	_volume_value_label.text = "85%"
	_volume_value_label.custom_minimum_size = Vector2(48.0, 0.0)
	_volume_value_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	_volume_value_label.add_theme_font_size_override("font_size", 14)
	_volume_value_label.add_theme_color_override("font_color", Color(0.56, 0.88, 1.0, 1.0))
	vol_row.add_child(_volume_value_label)

	var sep_bot: HSeparator = HSeparator.new()
	root_vbox.add_child(sep_bot)

	# Bottom Quick Buttons
	var footer: HBoxContainer = HBoxContainer.new()
	footer.add_theme_constant_override("separation", 10)
	root_vbox.add_child(footer)

	var btn_resume: Button = _create_styled_button("Tiep tuc lai", _sb_btn_primary, 175.0, 42.0)
	btn_resume.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	btn_resume.pressed.connect(close_modal)
	footer.add_child(btn_resume)

	var btn_rescue: Button = _create_styled_button("Cuu ho xe", _sb_btn_warn, 140.0, 42.0)
	btn_rescue.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	btn_rescue.pressed.connect(_on_rescue_pressed)
	footer.add_child(btn_rescue)

	var btn_reset: Button = _create_styled_button("Dat lai mac dinh", _sb_btn_danger, 150.0, 42.0)
	btn_reset.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	btn_reset.pressed.connect(_on_reset_defaults_pressed)
	footer.add_child(btn_reset)


func _add_segmented_row(
	parent: VBoxContainer,
	label_text: String,
	options: Array[String],
	callback: Callable
) -> Array[Button]:
	var row: HBoxContainer = HBoxContainer.new()
	row.add_theme_constant_override("separation", 10)
	parent.add_child(row)

	var lbl: Label = Label.new()
	lbl.text = label_text
	lbl.custom_minimum_size = Vector2(210.0, 0.0)
	lbl.add_theme_font_size_override("font_size", 14)
	lbl.add_theme_color_override("font_color", Color(0.86, 0.91, 0.96, 1.0))
	row.add_child(lbl)

	var group: HBoxContainer = HBoxContainer.new()
	group.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	group.add_theme_constant_override("separation", 6)
	row.add_child(group)

	var btns: Array[Button] = []
	for idx: int in range(options.size()):
		var b: Button = _create_styled_button(options[idx], _sb_btn_normal, 72.0, 34.0)
		b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		b.pressed.connect(callback.bind(idx))
		group.add_child(b)
		btns.append(b)
	return btns


func _add_bool_row(parent: VBoxContainer, label_text: String, callback: Callable) -> Array[Button]:
	return _add_segmented_row(parent, label_text, ["Bat", "Tat"], callback)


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
	_updating_ui = false


func _commit_settings_change() -> void:
	if ProfileState != null:
		ProfileState.save_profile()
	if EventBus != null:
		EventBus.settings_changed.emit()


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


func _on_rescue_pressed() -> void:
	close_modal()
	if EventBus != null:
		EventBus.sandbox_rescue_requested.emit()


func _on_reset_defaults_pressed() -> void:
	if ProfileState == null:
		return
	ProfileState.reset_to_defaults()
	_sync_from_profile()
	_commit_settings_change()
