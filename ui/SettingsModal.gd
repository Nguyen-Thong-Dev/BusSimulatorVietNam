class_name SettingsModal
extends Control

# Graphics, Weather, Time-of-Day & Zone Preview Modal (PROCESS_MODE_ALWAYS)
# Compact zero-scroll modal fitting 16:9 (1280x720) & 19.5:9 (1560x720).

signal modal_visibility_changed(is_open: bool)

const ZONE_IDS: Array[String] = ["yard", "bumps", "mountain", "highway"]

var _backdrop: ColorRect = null
var _card: PanelContainer = null

var _quality_btns: Array[Button] = []
var _weather_btns: Array[Button] = []
var _time_preset_btns: Array[Button] = []
var _zone_btns: Array[Button] = []
var _current_wet_enabled: bool = false
var _current_time_preset: int = GameConstants.TimePreset.DAY
var _current_zone_idx: int = 0

var _updating_ui: bool = false

var _sb_card: StyleBoxFlat = null
var _sb_btn_normal: StyleBoxFlat = null
var _sb_btn_active: StyleBoxFlat = null
var _sb_btn_hover: StyleBoxFlat = null
var _sb_btn_primary: StyleBoxFlat = null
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


func _exit_tree() -> void:
	_disconnect_signals()
	if visible and is_inside_tree() and get_tree() != null:
		get_tree().paused = false
	_sb_card = null
	_sb_btn_normal = null
	_sb_btn_active = null
	_sb_btn_hover = null
	_sb_btn_primary = null
	_sb_btn_danger = null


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

	_sb_btn_normal = _make_btn_style(Color(0.12, 0.17, 0.24, 0.95), Color(0.28, 0.38, 0.50, 0.80))
	_sb_btn_hover = _make_btn_style(Color(0.18, 0.25, 0.35, 0.98), Color(0.45, 0.62, 0.78, 0.90))
	_sb_btn_active = _make_btn_style(Color(0.12, 0.44, 0.66, 1.0), Color(0.42, 0.84, 1.0, 1.0))
	_sb_btn_primary = _make_btn_style(Color(0.11, 0.52, 0.34, 1.0), Color(0.34, 0.90, 0.62, 1.0))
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
	_card.custom_minimum_size = Vector2(640.0, 390.0)
	_card.add_theme_stylebox_override("panel", _sb_card)
	center.add_child(_card)

	var root_vbox: VBoxContainer = VBoxContainer.new()
	root_vbox.add_theme_constant_override("separation", 12)
	_card.add_child(root_vbox)

	var header: HBoxContainer = HBoxContainer.new()
	header.add_theme_constant_override("separation", 10)
	root_vbox.add_child(header)

	var icon: VectorIconDrawer = VectorIconDrawer.new()
	icon.icon_name = "settings"
	icon.icon_color = Color(0.46, 0.86, 1.0, 1.0)
	icon.custom_minimum_size = Vector2(24.0, 24.0)
	header.add_child(icon)

	var title: Label = Label.new()
	title.text = "CAI DAT DO HOA & MOI TRUONG"
	title.add_theme_font_size_override("font_size", 17)
	title.add_theme_color_override("font_color", Color(0.95, 0.98, 1.0, 1.0))
	title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	header.add_child(title)

	var close_x: Button = _create_styled_button("X", _sb_btn_normal, 36.0, 30.0)
	close_x.pressed.connect(close_modal)
	header.add_child(close_x)

	var sep_top: HSeparator = HSeparator.new()
	root_vbox.add_child(sep_top)

	var gfx_box: VBoxContainer = VBoxContainer.new()
	gfx_box.name = "GraphicsEnvTab"
	gfx_box.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	gfx_box.size_flags_vertical = Control.SIZE_EXPAND_FILL
	gfx_box.add_theme_constant_override("separation", 12)
	root_vbox.add_child(gfx_box)

	var gfx_hint: Label = Label.new()
	gfx_hint.text = "Tuy chinh chat luong do hoa, mat duong, khung gio va khu vuc tuyen duong:"
	gfx_hint.add_theme_font_size_override("font_size", 12)
	gfx_hint.add_theme_color_override("font_color", Color(0.62, 0.84, 0.98, 1.0))
	gfx_box.add_child(gfx_hint)

	_quality_btns = _add_segmented_row(
		gfx_box,
		"Chat luong do hoa",
		["Thap", "Vua", "Cao"],
		_on_quality_selected,
		38.0
	)
	_weather_btns = _add_segmented_row(
		gfx_box,
		"Mat duong & Thoi tiet",
		["Kho rao", "Uot sau mua"],
		_on_weather_selected,
		38.0
	)
	_time_preset_btns = _add_segmented_row(
		gfx_box,
		"Khung gio",
		["Ngay", "Chieu", "Dem"],
		_on_time_preset_selected,
		38.0
	)
	_zone_btns = _add_segmented_row(
		gfx_box,
		"Khu vuc ban do",
		["Ben xe", "Duong xoc", "Doc deo", "Quoc lo"],
		_on_zone_selected,
		38.0
	)

	var gfx_note: Label = Label.new()
	gfx_note.text = "Cao: 80% Retina + Phan chieu + Glow | Vua: 68% Retina 60FPS mat may | Thap: 55% tiet kiem pin"
	gfx_note.add_theme_font_size_override("font_size", 12)
	gfx_note.add_theme_color_override("font_color", Color(0.68, 0.76, 0.84, 0.92))
	gfx_box.add_child(gfx_note)

	var sep_bot: HSeparator = HSeparator.new()
	root_vbox.add_child(sep_bot)

	var footer: HBoxContainer = HBoxContainer.new()
	footer.add_theme_constant_override("separation", 10)
	root_vbox.add_child(footer)

	var btn_resume: Button = _create_styled_button("Tiep tuc", _sb_btn_primary, 180.0, 40.0)
	btn_resume.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	btn_resume.pressed.connect(close_modal)
	footer.add_child(btn_resume)

	var btn_reset: Button = _create_styled_button("Dat lai mac dinh", _sb_btn_danger, 160.0, 40.0)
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
	lbl.custom_minimum_size = Vector2(180.0, 0.0)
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
	_updating_ui = true
	if ProfileState != null:
		_set_active_index(_quality_btns, _quality_to_index(ProfileState.graphics_quality))
	_set_active_index(_weather_btns, 1 if _current_wet_enabled else 0)
	_set_active_index(_time_preset_btns, _current_time_preset)
	_set_active_index(_zone_btns, _current_zone_idx)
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


func _on_reset_defaults_pressed() -> void:
	if ProfileState == null:
		return
	ProfileState.reset_to_defaults()
	_sync_from_profile()
	_commit_settings_change()
