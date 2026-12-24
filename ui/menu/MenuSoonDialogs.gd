extends RefCounted

# Coming-Soon Roadmap Preview Modal, Driver Rename Modal & Ephemeral Toast Banner
# Submodule of scenes/MainMenu.gd (ADR-0007 Thin Facade Refactor).

const _TopBarScript := preload("res://ui/menu/MenuTopBar.gd")

var _rename_modal: Control = null
var _rename_card: PanelContainer = null
var _lbl_rename_title: Label = null
var _lbl_rename_hint: Label = null
var _rename_input: LineEdit = null
var _btn_rename_cancel: Button = null
var _btn_rename_save: Button = null

var _soon_modal: Control = null
var _soon_card: PanelContainer = null
var _lbl_soon_title: Label = null
var _lbl_soon_body: Label = null
var _btn_soon_close: Button = null
var _active_soon_key: String = "soon_career_desc"

var _toast_panel: PanelContainer = null
var _lbl_toast: Label = null
var _toast_timer: float = 0.0

var _callbacks: Dictionary = {}
var _panels: Array[PanelContainer] = []
var _buttons: Array[Button] = []


static func create_modal_backdrop(host: Control, modal_name: String) -> Control:
	var wrap: Control = Control.new()
	wrap.name = modal_name
	wrap.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	wrap.mouse_filter = Control.MOUSE_FILTER_STOP
	wrap.visible = false
	host.add_child(wrap)

	var dim: ColorRect = ColorRect.new()
	dim.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	dim.color = Color(0.03, 0.04, 0.05, 0.68)
	dim.mouse_filter = Control.MOUSE_FILTER_STOP
	wrap.add_child(dim)

	var center: CenterContainer = CenterContainer.new()
	center.name = "Center"
	center.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	wrap.add_child(center)
	return wrap


func build(host: Control, styles: Dictionary, callbacks: Dictionary) -> void:
	_callbacks = callbacks
	_build_rename_modal(host, styles)
	_build_soon_modal(host, styles)
	_build_toast(host, styles)


func open_rename() -> void:
	GameTheme.emit_ui_sfx("ui_click")
	_invoke_cb("cancel_drag")
	if _rename_input != null and ProfileState != null:
		_rename_input.text = ProfileState.player_name
		_rename_input.caret_column = _rename_input.text.length()
	if _rename_modal != null:
		_rename_modal.visible = true
	if _rename_input != null:
		_rename_input.grab_focus()


func close_rename() -> void:
	GameTheme.emit_ui_sfx("ui_back")
	if _rename_modal != null:
		_rename_modal.visible = false


func is_rename_open() -> bool:
	return _rename_modal != null and _rename_modal.visible


func open_soon(desc_key: String) -> void:
	GameTheme.emit_ui_sfx("ui_click")
	_invoke_cb("cancel_drag")
	_active_soon_key = desc_key
	if _lbl_soon_title != null:
		_lbl_soon_title.text = _loc("menu_coming_soon_title")
	if _lbl_soon_body != null:
		_lbl_soon_body.text = _loc(desc_key)
	if _soon_modal != null:
		_soon_modal.visible = true


func close_soon() -> void:
	GameTheme.emit_ui_sfx("ui_back")
	if _soon_modal != null:
		_soon_modal.visible = false


func is_soon_open() -> bool:
	return _soon_modal != null and _soon_modal.visible


func show_toast(msg: String, duration_sec: float = 2.0) -> void:
	if _lbl_toast != null:
		_lbl_toast.text = msg
	if _toast_panel != null:
		_toast_panel.visible = true
	_toast_timer = maxf(duration_sec, 0.5)


func tick(dt: float) -> void:
	if _toast_timer > 0.0:
		_toast_timer -= dt
		if _toast_timer <= 0.0 and _toast_panel != null:
			_toast_panel.visible = false


func apply_layout(vp_sz: Vector2, safe_bottom: float) -> void:
	if _toast_panel != null:
		var tw: float = 360.0
		_toast_panel.position = Vector2((vp_sz.x - tw) * 0.5, vp_sz.y - safe_bottom - 58.0)
		_toast_panel.size = Vector2(tw, 36.0)


func apply_localized_texts() -> void:
	if _lbl_rename_title != null:
		_lbl_rename_title.text = _loc("menu_edit_name_title")
	if _lbl_rename_hint != null:
		_lbl_rename_hint.text = _loc("menu_edit_name_hint")
	if _btn_rename_cancel != null:
		_btn_rename_cancel.text = _loc("menu_cancel")
	if _btn_rename_save != null:
		_btn_rename_save.text = _loc("menu_save")
	if _lbl_soon_title != null:
		_lbl_soon_title.text = _loc("menu_coming_soon_title")
	if _lbl_soon_body != null:
		_lbl_soon_body.text = _loc(_active_soon_key)
	if _btn_soon_close != null:
		_btn_soon_close.text = _loc("menu_close")


func cleanup() -> void:
	if _rename_input != null and is_instance_valid(_rename_input):
		_rename_input.remove_theme_stylebox_override("normal")
		_rename_input.remove_theme_stylebox_override("focus")
	_TopBarScript.clear_tracked_panels(_panels)
	_TopBarScript.clear_tracked_buttons(_buttons)
	_callbacks.clear()
	_rename_modal = null
	_rename_card = null
	_lbl_rename_title = null
	_lbl_rename_hint = null
	_rename_input = null
	_btn_rename_cancel = null
	_btn_rename_save = null
	_soon_modal = null
	_soon_card = null
	_lbl_soon_title = null
	_lbl_soon_body = null
	_btn_soon_close = null
	_toast_panel = null
	_lbl_toast = null


func _build_rename_modal(host: Control, styles: Dictionary) -> void:
	var sb_modal: StyleBoxFlat = styles.get("modal", null) as StyleBoxFlat
	var sb_input: StyleBoxFlat = styles.get("input", null) as StyleBoxFlat
	var sb_focus: StyleBoxFlat = styles.get("input_focus", null) as StyleBoxFlat
	var sb_steel: StyleBoxFlat = styles.get("btn_steel", null) as StyleBoxFlat
	var sb_steel_h: StyleBoxFlat = styles.get("btn_steel_hover", null) as StyleBoxFlat
	var sb_amber: StyleBoxFlat = styles.get("btn_amber", null) as StyleBoxFlat
	var sb_amber_h: StyleBoxFlat = styles.get("btn_amber_hover", null) as StyleBoxFlat

	_rename_modal = create_modal_backdrop(host, "RenameDialog")
	var center: CenterContainer = _rename_modal.get_node("Center") as CenterContainer

	_rename_card = PanelContainer.new()
	_rename_card.custom_minimum_size = Vector2(420.0, 180.0)
	if sb_modal != null:
		_rename_card.add_theme_stylebox_override("panel", sb_modal)
	_panels.append(_rename_card)
	center.add_child(_rename_card)

	var v: VBoxContainer = VBoxContainer.new()
	v.add_theme_constant_override("separation", 10)
	_rename_card.add_child(v)

	_lbl_rename_title = Label.new()
	GameTheme.style_label(_lbl_rename_title, 15, GameTheme.COL_TEXT_AMBER, true, true)
	v.add_child(_lbl_rename_title)

	_lbl_rename_hint = Label.new()
	GameTheme.style_label(_lbl_rename_hint, 12, GameTheme.COL_TEXT_MUTED, false, false)
	v.add_child(_lbl_rename_hint)

	_rename_input = LineEdit.new()
	_rename_input.name = "RenameLineEdit"
	_rename_input.max_length = 24
	_rename_input.custom_minimum_size = Vector2(360.0, 36.0)
	_rename_input.add_theme_font_override("font", GameTheme.get_font_body_bold())
	_rename_input.add_theme_font_size_override("font_size", 14)
	_rename_input.add_theme_color_override("font_color", GameTheme.COL_TEXT_PRIMARY)
	if sb_input != null:
		_rename_input.add_theme_stylebox_override("normal", sb_input)
	if sb_focus != null:
		_rename_input.add_theme_stylebox_override("focus", sb_focus)
	_rename_input.text_submitted.connect(_on_rename_submitted)
	v.add_child(_rename_input)

	var ftr: HBoxContainer = HBoxContainer.new()
	ftr.add_theme_constant_override("separation", 10)
	v.add_child(ftr)

	_btn_rename_cancel = _TopBarScript.make_text_button("Hủy", sb_steel, sb_steel_h, Vector2(110.0, 36.0), 13, false, _buttons)
	_btn_rename_cancel.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_btn_rename_cancel.pressed.connect(close_rename)
	ftr.add_child(_btn_rename_cancel)

	_btn_rename_save = _TopBarScript.make_text_button("Lưu Lại", sb_amber, sb_amber_h, Vector2(140.0, 36.0), 13, true, _buttons)
	_btn_rename_save.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_btn_rename_save.pressed.connect(_on_rename_save_pressed)
	ftr.add_child(_btn_rename_save)


func _build_soon_modal(host: Control, styles: Dictionary) -> void:
	var sb_modal: StyleBoxFlat = styles.get("modal", null) as StyleBoxFlat
	var sb_amber: StyleBoxFlat = styles.get("btn_amber", null) as StyleBoxFlat
	var sb_amber_h: StyleBoxFlat = styles.get("btn_amber_hover", null) as StyleBoxFlat

	_soon_modal = create_modal_backdrop(host, "ComingSoonDialog")
	var center: CenterContainer = _soon_modal.get_node("Center") as CenterContainer

	_soon_card = PanelContainer.new()
	_soon_card.custom_minimum_size = Vector2(460.0, 190.0)
	if sb_modal != null:
		_soon_card.add_theme_stylebox_override("panel", sb_modal)
	_panels.append(_soon_card)
	center.add_child(_soon_card)

	var v: VBoxContainer = VBoxContainer.new()
	v.add_theme_constant_override("separation", 10)
	_soon_card.add_child(v)

	_lbl_soon_title = Label.new()
	GameTheme.style_label(_lbl_soon_title, 15, GameTheme.COL_TEXT_AMBER, true, true)
	v.add_child(_lbl_soon_title)

	var sep: ColorRect = ColorRect.new()
	sep.custom_minimum_size = Vector2(0.0, 2.0)
	sep.color = GameTheme.COL_AMBER
	v.add_child(sep)

	_lbl_soon_body = Label.new()
	_lbl_soon_body.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_lbl_soon_body.custom_minimum_size = Vector2(410.0, 74.0)
	GameTheme.style_label(_lbl_soon_body, 13, GameTheme.COL_TEXT_PRIMARY, false, false)
	v.add_child(_lbl_soon_body)

	_btn_soon_close = _TopBarScript.make_text_button("Đóng", sb_amber, sb_amber_h, Vector2(140.0, 36.0), 13, true, _buttons)
	_btn_soon_close.pressed.connect(close_soon)
	v.add_child(_btn_soon_close)


func _build_toast(host: Control, styles: Dictionary) -> void:
	var sb_toast: StyleBoxFlat = styles.get("toast", null) as StyleBoxFlat
	_toast_panel = PanelContainer.new()
	_toast_panel.name = "ToastPanel"
	_toast_panel.visible = false
	_toast_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	if sb_toast != null:
		_toast_panel.add_theme_stylebox_override("panel", sb_toast)
	_panels.append(_toast_panel)
	host.add_child(_toast_panel)

	_lbl_toast = Label.new()
	_lbl_toast.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	GameTheme.style_label(_lbl_toast, 12, GameTheme.COL_TEXT_PRIMARY, false, true)
	_toast_panel.add_child(_lbl_toast)


func _on_rename_submitted(_new_text: String) -> void:
	_on_rename_save_pressed()


func _on_rename_save_pressed() -> void:
	GameTheme.emit_ui_sfx("ui_confirm")
	if ProfileState != null and _rename_input != null:
		var clean: String = _rename_input.text.strip_edges()
		if clean.is_empty():
			clean = ProfileState.DEFAULT_PLAYER_NAME
		elif clean.length() > 24:
			clean = clean.substr(0, 24)
		ProfileState.player_name = clean
		ProfileState.save_profile()
		if EventBus != null:
			EventBus.player_profile_updated.emit()
	_invoke_cb("profile_updated")
	if _rename_modal != null:
		_rename_modal.visible = false


func _invoke_cb(key: String) -> void:
	var cb: Variant = _callbacks.get(key, null)
	if cb is Callable and (cb as Callable).is_valid():
		(cb as Callable).call()


func _loc(key: String) -> String:
	return Localization.t(key) if Localization != null else key
