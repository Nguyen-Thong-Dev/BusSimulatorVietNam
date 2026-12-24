extends RefCounted

# Commercial BUSSID Top Header Bar, Batched Chrome Painter & 0-Emoji Vector Icon Atlas
# Submodule of scenes/MainMenu.gd (ADR-0007 Thin Facade Refactor).
# Preserves full-bleed 0..vp_sz.x layout with safe-area padding strictly on inner margin (BUG-V0116-P1-02)
# and single-draw-call filled draw_rect batching (< 80 total Menu Draw Calls).

const TOP_BAR_HEIGHT_PX: float = 50.0
const ICON_SLOT_ONLINE: int = 0
const ICON_SLOT_AVATAR: int = 1
const ICON_SLOT_PENCIL: int = 2
const ICON_SLOT_COIN: int = 3
const ICON_SLOT_PLUS: int = 4
const ICON_SLOT_GIFT: int = 5
const ICON_SLOT_TROPHY: int = 6
const ICON_SLOT_SETTINGS: int = 7
const ICON_SLOT_CLOSE_X: int = 8
const ICON_SLOT_COUNT: int = 9
const ICON_CELL_PX: int = 32


# Single-Draw-Call Batched Bevel Panel & Button Backdrop Painter (cuts 2D UI DC by ~35)
class BatchChromePainter extends Control:
	var panel_bg: Color = GameTheme.COL_PANEL_MATTE
	var panel_border: Color = GameTheme.COL_AMBER_BORDER
	var panel_border_w: float = 2.0
	var bottom_border_only: bool = false
	var extra_rects: Array[Dictionary] = []
	var button_specs: Array[Dictionary] = []

	func _ready() -> void:
		mouse_filter = Control.MOUSE_FILTER_IGNORE

	func _draw() -> void:
		var r: Rect2 = Rect2(Vector2.ZERO, size)
		if r.size.x <= 1.0 or r.size.y <= 1.0:
			return
		# Strictly filled draw_rect(..., true) calls so Vulkan/Metal batches every rect into 1 Draw Call
		if bottom_border_only:
			draw_rect(r, panel_bg, true)
			draw_rect(Rect2(0.0, r.size.y - panel_border_w, r.size.x, panel_border_w), panel_border, true)
		elif panel_border_w > 0.0:
			draw_rect(r, panel_border, true)
			draw_rect(r.grow(-panel_border_w), panel_bg, true)
		else:
			draw_rect(r, panel_bg, true)

		for ex: Dictionary in extra_rects:
			var ctrl: Control = ex.get("ctrl", null) as Control
			var er: Rect2 = Rect2()
			if ctrl != null and is_instance_valid(ctrl):
				if not ctrl.is_visible_in_tree():
					continue
				er = Rect2(ctrl.global_position - global_position, ctrl.size)
			else:
				er = ex.get("rect", Rect2()) as Rect2
			if er.size.x <= 0.5 or er.size.y <= 0.5:
				continue
			var bg_c: Color = ex.get("bg", GameTheme.COL_PANEL_INSET) as Color
			var bd_c: Color = ex.get("border", Color(0.0, 0.0, 0.0, 0.0)) as Color
			if bd_c.a > 0.01:
				draw_rect(er, bd_c, true)
				draw_rect(er.grow(-1.0), bg_c, true)
			else:
				draw_rect(er, bg_c, true)

		for spec: Dictionary in button_specs:
			var btn: Button = spec.get("btn", null) as Button
			if btn == null or not is_instance_valid(btn) or not btn.is_visible_in_tree():
				continue
			var br: Rect2 = Rect2(btn.global_position - global_position, btn.size)
			var is_hl: bool = btn.is_hovered() or btn.button_pressed
			var bg: Color = (spec["hover_bg"] as Color) if is_hl else (spec["bg"] as Color)
			var bd: Color = (spec["hover_border"] as Color) if is_hl else (spec["border"] as Color)
			draw_rect(br, bd, true)
			var inner: Rect2 = br.grow(-1.0)
			draw_rect(inner, bg.darkened(0.34), true)
			draw_rect(Rect2(inner.position.x, inner.position.y, inner.size.x, maxf(inner.size.y - 3.0, 1.0)), bg, true)
			draw_rect(Rect2(inner.position.x, inner.position.y, inner.size.x, 1.5), bd.lightened(0.18), true)


var top_bar: Control = null
var btn_lang: Button = null
var btn_settings: Button = null

var _painter: BatchChromePainter = null
var _margin: MarginContainer = null
var _lbl_player_name: Label = null
var _lbl_balance: Label = null
var _icon_atlas_tex: ImageTexture = null
var _atlas_slices: Array[AtlasTexture] = []
var _icon_rects: Array[TextureRect] = []
var _buttons: Array[Button] = []
var _sb_empty: StyleBoxEmpty = null


static func create_shared_styles() -> Dictionary:
	return {
		"empty": StyleBoxEmpty.new(),
		"drawer": GameTheme.make_panel_box(Color(0.115, 0.125, 0.145, 0.94), GameTheme.COL_AMBER_BORDER, 8, 2, 12.0, 10.0, 0),
		"modal": GameTheme.make_panel_box(GameTheme.COL_PANEL_MATTE, GameTheme.COL_AMBER, 10, 2, 18.0, 14.0, 0),
		"inset": GameTheme.make_panel_box(GameTheme.COL_PANEL_INSET, Color(0.32, 0.35, 0.40, 0.85), 6, 1, 8.0, 4.0, 0),
		"hint": GameTheme.make_panel_box(Color(0.09, 0.10, 0.12, 0.72), Color(0.75, 0.48, 0.12, 0.55), 10, 1, 14.0, 4.0, 0),
		"toast": GameTheme.make_panel_box(Color(0.11, 0.12, 0.15, 0.95), GameTheme.COL_AMBER, 8, 2, 16.0, 8.0, 0),
		"input": GameTheme.make_panel_box(GameTheme.COL_PANEL_INSET, GameTheme.COL_STEEL_BORDER, 6, 1, 10.0, 8.0, 0),
		"input_focus": GameTheme.make_panel_box(Color(0.12, 0.135, 0.16, 1.0), GameTheme.COL_AMBER_BRIGHT, 6, 2, 10.0, 8.0, 0),
		"btn_steel": GameTheme.make_bevel_button(GameTheme.COL_STEEL_BTN, GameTheme.COL_STEEL_BORDER, 6, 8.0, 4.0, 3),
		"btn_steel_hover": GameTheme.make_bevel_button(GameTheme.COL_STEEL_HOVER, GameTheme.COL_AMBER_BRIGHT, 6, 8.0, 4.0, 3),
		"btn_amber": GameTheme.make_bevel_button(GameTheme.COL_AMBER, GameTheme.COL_AMBER_BRIGHT, 6, 10.0, 5.0, 3),
		"btn_amber_hover": GameTheme.make_bevel_button(GameTheme.COL_AMBER_BRIGHT, Color(1.0, 0.82, 0.45, 1.0), 6, 10.0, 5.0, 3),
		"btn_free": GameTheme.make_bevel_button(GameTheme.COL_PLAY_FREE, GameTheme.COL_PLAY_FREE_HL, 6, 10.0, 5.0, 3),
		"btn_free_hover": GameTheme.make_bevel_button(GameTheme.COL_PLAY_FREE_HL, Color(0.56, 0.95, 0.56, 1.0), 6, 10.0, 5.0, 3),
		"btn_red": GameTheme.make_bevel_button(GameTheme.COL_RED_CLOSE, GameTheme.COL_RED_CLOSE_HL, 6, 4.0, 3.0, 3),
		"btn_red_hover": GameTheme.make_bevel_button(GameTheme.COL_RED_CLOSE_HL, Color(1.0, 0.55, 0.55, 1.0), 6, 4.0, 3.0, 3),
		"btn_toggle_on": GameTheme.make_bevel_button(GameTheme.COL_AMBER, Color(1.0, 0.80, 0.36, 1.0), 6, 8.0, 4.0, 3),
	}


static func make_text_button(text: String, sb_norm: StyleBoxFlat, sb_hov: StyleBoxFlat, min_sz: Vector2, font_sz: int, use_display: bool, track_list: Array[Button]) -> Button:
	var btn: Button = Button.new()
	btn.text = text
	btn.custom_minimum_size = min_sz
	GameTheme.style_button_fonts(btn, font_sz, use_display, true, GameTheme.COL_TEXT_PRIMARY)
	btn.add_theme_stylebox_override("normal", sb_norm)
	btn.add_theme_stylebox_override("hover", sb_hov)
	btn.add_theme_stylebox_override("pressed", sb_hov)
	track_list.append(btn)
	return btn


static func create_batched_text_button(
	painter: BatchChromePainter, sb_empty: StyleBoxEmpty, text: String,
	bg_col: Color, hov_col: Color, bd_col: Color, hov_bd: Color,
	min_sz: Vector2, font_sz: int, use_display: bool, track_list: Array[Button]
) -> Button:
	var btn: Button = Button.new()
	btn.text = text
	btn.flat = true
	btn.custom_minimum_size = min_sz
	GameTheme.style_button_fonts(btn, font_sz, use_display, true, GameTheme.COL_TEXT_PRIMARY)
	for st: String in ["normal", "hover", "pressed", "focus"]:
		btn.add_theme_stylebox_override(st, sb_empty)
	track_list.append(btn)
	if painter != null:
		painter.button_specs.append({"btn": btn, "bg": bg_col, "hover_bg": hov_col, "border": bd_col, "hover_border": hov_bd})
		btn.mouse_entered.connect(painter.queue_redraw)
		btn.mouse_exited.connect(painter.queue_redraw)
		btn.button_down.connect(painter.queue_redraw)
		btn.button_up.connect(painter.queue_redraw)
	return btn


static func set_segmented_highlight(btns: Array[Button], active_idx: int, styles: Dictionary) -> void:
	var sb_on: StyleBoxFlat = styles.get("btn_amber", null) as StyleBoxFlat
	var sb_on_h: StyleBoxFlat = styles.get("btn_amber_hover", null) as StyleBoxFlat
	var sb_off: StyleBoxFlat = styles.get("btn_steel", null) as StyleBoxFlat
	var sb_off_h: StyleBoxFlat = styles.get("btn_steel_hover", null) as StyleBoxFlat
	for i: int in range(btns.size()):
		var active: bool = (i == active_idx)
		btns[i].add_theme_stylebox_override("normal", sb_on if active else sb_off)
		btns[i].add_theme_stylebox_override("hover", sb_on_h if active else sb_off_h)


static func clear_tracked_buttons(btns: Array[Button]) -> void:
	for b: Button in btns:
		if b != null and is_instance_valid(b):
			b.icon = null
			for st: String in ["normal", "hover", "pressed", "disabled", "focus"]:
				b.remove_theme_stylebox_override(st)
	btns.clear()


static func clear_tracked_panels(panels: Array[PanelContainer]) -> void:
	for p: PanelContainer in panels:
		if p != null and is_instance_valid(p):
			p.remove_theme_stylebox_override("panel")
	panels.clear()


static func toggle_language() -> void:
	GameTheme.emit_ui_sfx("ui_toggle")
	if Localization != null:
		var next_lang: String = Localization.LANG_EN if Localization.get_language() == Localization.LANG_VI else Localization.LANG_VI
		Localization.set_language(next_lang, true)


static func request_quit(host: Node, show_toast_cb: Callable) -> void:
	GameTheme.emit_ui_sfx("ui_back")
	if OS.has_feature("ios") or OS.get_name() == "iOS":
		var msg: String = "Vuốt từ cạnh dưới lên để thoát ứng dụng trên iOS" if (Localization == null or Localization.get_language() == "vi") else "Swipe up from bottom edge to close on iOS"
		if show_toast_cb.is_valid():
			show_toast_cb.call(msg, 2.4)
		return
	if host != null and host.is_inside_tree() and host.get_tree() != null:
		host.get_tree().quit()


func build(chrome_root: Control, styles: Dictionary, callbacks: Dictionary) -> void:
	_sb_empty = styles.get("empty", null) as StyleBoxEmpty
	_build_icon_atlas()

	top_bar = Control.new()
	top_bar.name = "TopBar"
	chrome_root.add_child(top_bar)

	_painter = BatchChromePainter.new()
	_painter.name = "TopBarPainter"
	_painter.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_painter.panel_bg = GameTheme.COL_TOPBAR_BG
	_painter.panel_border = GameTheme.COL_AMBER_BORDER
	_painter.panel_border_w = 2.0
	_painter.bottom_border_only = true
	top_bar.add_child(_painter)

	_margin = MarginContainer.new()
	_margin.name = "TopBarMargin"
	_margin.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_margin.add_theme_constant_override("margin_left", 12)
	_margin.add_theme_constant_override("margin_right", 12)
	_margin.add_theme_constant_override("margin_top", 6)
	_margin.add_theme_constant_override("margin_bottom", 8)
	top_bar.add_child(_margin)

	var top_row: HBoxContainer = HBoxContainer.new()
	top_row.add_theme_constant_override("separation", 7)
	top_row.alignment = BoxContainer.ALIGNMENT_CENTER
	_margin.add_child(top_row)

	top_row.add_child(_create_icon_rect(ICON_SLOT_ONLINE, Vector2(14.0, 14.0)))
	top_row.add_child(_create_icon_rect(ICON_SLOT_AVATAR, Vector2(26.0, 26.0)))

	_lbl_player_name = Label.new()
	_lbl_player_name.name = "DriverNameLabel"
	_lbl_player_name.text = ProfileState.DEFAULT_PLAYER_NAME
	GameTheme.style_label(_lbl_player_name, 14, GameTheme.COL_TEXT_PRIMARY, false, true)
	top_row.add_child(_lbl_player_name)

	var btn_edit: Button = _create_icon_btn(ICON_SLOT_PENCIL, GameTheme.COL_STEEL_BTN, GameTheme.COL_STEEL_HOVER, GameTheme.COL_STEEL_BORDER, GameTheme.COL_AMBER_BRIGHT, Vector2(30.0, 30.0))
	btn_edit.name = "EditNameButton"
	_connect_cb(btn_edit, callbacks, "rename")
	top_row.add_child(btn_edit)

	var bal_margin: MarginContainer = MarginContainer.new()
	bal_margin.name = "BalancePanel"
	bal_margin.add_theme_constant_override("margin_left", 8)
	bal_margin.add_theme_constant_override("margin_right", 8)
	bal_margin.add_theme_constant_override("margin_top", 4)
	bal_margin.add_theme_constant_override("margin_bottom", 4)
	top_row.add_child(bal_margin)
	_painter.extra_rects.append({"ctrl": bal_margin, "bg": GameTheme.COL_PANEL_INSET, "border": Color(0.42, 0.45, 0.50, 0.85)})

	var bal_row: HBoxContainer = HBoxContainer.new()
	bal_row.add_theme_constant_override("separation", 5)
	bal_margin.add_child(bal_row)
	bal_row.add_child(_create_icon_rect(ICON_SLOT_COIN, Vector2(18.0, 18.0)))

	_lbl_balance = Label.new()
	_lbl_balance.name = "BalanceLabel"
	_lbl_balance.text = "25.000.000 đ"
	GameTheme.style_label(_lbl_balance, 13, Color(1.0, 0.86, 0.44, 1.0), true, true)
	bal_row.add_child(_lbl_balance)

	var btn_add_vnd: Button = _create_icon_btn(ICON_SLOT_PLUS, GameTheme.COL_PLAY_FREE, GameTheme.COL_PLAY_FREE_HL, GameTheme.COL_PLAY_FREE_HL, Color(0.56, 0.95, 0.56, 1.0), Vector2(28.0, 28.0))
	btn_add_vnd.name = "AddVndButton"
	_connect_soon_cb(btn_add_vnd, callbacks, "soon_career_desc")
	top_row.add_child(btn_add_vnd)

	var top_spacer: Control = Control.new()
	top_spacer.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	top_spacer.mouse_filter = Control.MOUSE_FILTER_IGNORE
	top_row.add_child(top_spacer)

	btn_lang = create_batched_text_button(_painter, _sb_empty, "VI", GameTheme.COL_AMBER, GameTheme.COL_AMBER_BRIGHT, GameTheme.COL_AMBER_BRIGHT, Color(1.0, 0.85, 0.45, 1.0), Vector2(44.0, 32.0), 12, true, _buttons)
	btn_lang.name = "LanguageToggleButton"
	btn_lang.pressed.connect(toggle_language)
	top_row.add_child(btn_lang)

	var btn_events: Button = _create_icon_btn(ICON_SLOT_GIFT, GameTheme.COL_STEEL_BTN, GameTheme.COL_STEEL_HOVER, GameTheme.COL_STEEL_BORDER, GameTheme.COL_AMBER_BRIGHT, Vector2(34.0, 32.0))
	btn_events.name = "EventsButton"
	_connect_soon_cb(btn_events, callbacks, "soon_events_desc")
	top_row.add_child(btn_events)

	var btn_trophy: Button = _create_icon_btn(ICON_SLOT_TROPHY, GameTheme.COL_STEEL_BTN, GameTheme.COL_STEEL_HOVER, GameTheme.COL_STEEL_BORDER, GameTheme.COL_AMBER_BRIGHT, Vector2(34.0, 32.0))
	btn_trophy.name = "AchievementsButton"
	_connect_soon_cb(btn_trophy, callbacks, "soon_driver_desc")
	top_row.add_child(btn_trophy)

	btn_settings = _create_icon_btn(ICON_SLOT_SETTINGS, GameTheme.COL_STEEL_BTN, GameTheme.COL_STEEL_HOVER, GameTheme.COL_STEEL_BORDER, GameTheme.COL_AMBER_BRIGHT, Vector2(34.0, 32.0))
	btn_settings.name = "SettingsButton"
	_connect_cb(btn_settings, callbacks, "settings")
	top_row.add_child(btn_settings)

	var btn_quit: Button = _create_icon_btn(ICON_SLOT_CLOSE_X, GameTheme.COL_RED_CLOSE, GameTheme.COL_RED_CLOSE_HL, GameTheme.COL_RED_CLOSE_HL, Color(1.0, 0.55, 0.55, 1.0), Vector2(34.0, 32.0))
	btn_quit.name = "QuitButton"
	_connect_cb(btn_quit, callbacks, "quit")
	top_row.add_child(btn_quit)


func get_icon_slice(slot_idx: int) -> AtlasTexture:
	return _atlas_slices[slot_idx] if (slot_idx >= 0 and slot_idx < _atlas_slices.size()) else null


func apply_layout(vp_sz: Vector2, safe_left: float, safe_right: float, safe_top: float) -> void:
	# BUG-V0116-P1-02: full-bleed 0..vp_sz.x TopBar; safe padding strictly on inner MarginContainer
	if top_bar != null:
		top_bar.position = Vector2(0.0, safe_top)
		top_bar.size = Vector2(maxf(vp_sz.x, 320.0), TOP_BAR_HEIGHT_PX)
	if _margin != null:
		_margin.add_theme_constant_override("margin_left", 12 + int(round(safe_left)))
		_margin.add_theme_constant_override("margin_right", 12 + int(round(safe_right)))
	if _painter != null:
		_painter.call_deferred("queue_redraw")


func apply_localized_texts(lang: String) -> void:
	if btn_lang != null:
		btn_lang.text = "VI" if lang == "vi" else "EN"


func refresh_profile(player_name: String, balance_vnd: int) -> void:
	if _lbl_player_name != null:
		_lbl_player_name.text = player_name
	if _lbl_balance != null:
		_lbl_balance.text = Localization.format_vnd(balance_vnd, true)


func cleanup() -> void:
	for tr: TextureRect in _icon_rects:
		if tr != null and is_instance_valid(tr):
			tr.texture = null
	_icon_rects.clear()
	clear_tracked_buttons(_buttons)
	if _painter != null and is_instance_valid(_painter):
		_painter.button_specs.clear()
		_painter.extra_rects.clear()
	for sl: AtlasTexture in _atlas_slices:
		if sl != null:
			sl.atlas = null
	_atlas_slices.clear()
	_icon_atlas_tex = null
	_painter = null
	_margin = null
	_lbl_player_name = null
	_lbl_balance = null
	_sb_empty = null
	top_bar = null
	btn_lang = null
	btn_settings = null


func _connect_cb(btn: Button, callbacks: Dictionary, key: String) -> void:
	var cb: Variant = callbacks.get(key, null)
	if cb is Callable and (cb as Callable).is_valid():
		btn.pressed.connect(cb as Callable)


func _connect_soon_cb(btn: Button, callbacks: Dictionary, desc_key: String) -> void:
	var cb: Variant = callbacks.get("soon", null)
	if cb is Callable and (cb as Callable).is_valid():
		btn.pressed.connect((cb as Callable).bind(desc_key))


func _create_icon_rect(slot_idx: int, min_sz: Vector2) -> TextureRect:
	var tr: TextureRect = TextureRect.new()
	tr.custom_minimum_size = min_sz
	tr.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	tr.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	tr.mouse_filter = Control.MOUSE_FILTER_IGNORE
	tr.texture = get_icon_slice(slot_idx)
	_icon_rects.append(tr)
	return tr


func _create_icon_btn(slot_idx: int, bg: Color, hov: Color, bd: Color, hov_bd: Color, min_sz: Vector2) -> Button:
	var btn: Button = create_batched_text_button(_painter, _sb_empty, "", bg, hov, bd, hov_bd, min_sz, 12, false, _buttons)
	btn.icon_alignment = HORIZONTAL_ALIGNMENT_CENTER
	btn.expand_icon = true
	btn.icon = get_icon_slice(slot_idx)
	return btn


func _build_icon_atlas() -> void:
	var img: Image = Image.create(ICON_SLOT_COUNT * ICON_CELL_PX, ICON_CELL_PX, false, Image.FORMAT_RGBA8)
	img.fill(Color(0.0, 0.0, 0.0, 0.0))
	var cw: Color = Color(0.97, 0.98, 1.0, 1.0)
	var ca: Color = GameTheme.COL_AMBER_BRIGHT

	_draw_disc(img, ICON_SLOT_ONLINE, Vector2(16.0, 16.0), 7.2, GameTheme.COL_TEXT_GOOD)
	_draw_ring(img, ICON_SLOT_ONLINE, Vector2(16.0, 16.0), 8.6, 1.2, Color(1.0, 1.0, 1.0, 0.45))
	_draw_disc(img, ICON_SLOT_AVATAR, Vector2(16.0, 10.5), 5.0, ca)
	_draw_arc(img, ICON_SLOT_AVATAR, Vector2(16.0, 27.5), 10.2, 2.8, PI * 1.16, PI * 1.84, ca)
	_draw_line(img, ICON_SLOT_PENCIL, Vector2(8.5, 23.5), Vector2(22.5, 9.5), 3.0, ca)
	_draw_line(img, ICON_SLOT_PENCIL, Vector2(7.5, 24.5), Vector2(13.0, 23.2), 2.2, ca)
	_draw_line(img, ICON_SLOT_PENCIL, Vector2(7.5, 24.5), Vector2(8.8, 19.0), 2.2, ca)
	_draw_ring(img, ICON_SLOT_COIN, Vector2(16.0, 16.0), 10.0, 2.4, ca)
	_draw_ring(img, ICON_SLOT_COIN, Vector2(16.0, 16.0), 5.8, 1.6, Color(1.0, 0.86, 0.44, 1.0))
	_draw_line(img, ICON_SLOT_PLUS, Vector2(8.0, 16.0), Vector2(24.0, 16.0), 3.2, cw)
	_draw_line(img, ICON_SLOT_PLUS, Vector2(16.0, 8.0), Vector2(16.0, 24.0), 3.2, cw)
	for seg: Array in [[Vector2(7, 13), Vector2(25, 13)], [Vector2(7, 25), Vector2(25, 25)], [Vector2(7, 13), Vector2(7, 25)], [Vector2(25, 13), Vector2(25, 25)]]:
		_draw_line(img, ICON_SLOT_GIFT, seg[0] as Vector2, seg[1] as Vector2, 2.0, cw)
	_draw_line(img, ICON_SLOT_GIFT, Vector2(6.0, 13.0), Vector2(26.0, 13.0), 2.4, cw)
	_draw_line(img, ICON_SLOT_GIFT, Vector2(16.0, 13.0), Vector2(16.0, 25.0), 2.2, cw)
	_draw_ring(img, ICON_SLOT_GIFT, Vector2(12.2, 9.8), 3.0, 1.7, cw)
	_draw_ring(img, ICON_SLOT_GIFT, Vector2(19.8, 9.8), 3.0, 1.7, cw)
	_draw_disc(img, ICON_SLOT_GIFT, Vector2(26.0, 6.2), 3.6, Color(0.96, 0.24, 0.18, 1.0))
	_draw_line(img, ICON_SLOT_TROPHY, Vector2(9.0, 7.5), Vector2(23.0, 7.5), 2.2, cw)
	_draw_line(img, ICON_SLOT_TROPHY, Vector2(9.5, 7.5), Vector2(11.5, 17.5), 2.2, cw)
	_draw_line(img, ICON_SLOT_TROPHY, Vector2(22.5, 7.5), Vector2(20.5, 17.5), 2.2, cw)
	_draw_line(img, ICON_SLOT_TROPHY, Vector2(11.5, 17.5), Vector2(20.5, 17.5), 2.2, cw)
	_draw_arc(img, ICON_SLOT_TROPHY, Vector2(9.0, 12.0), 3.6, 1.8, PI * 0.45, PI * 1.55, cw)
	_draw_arc(img, ICON_SLOT_TROPHY, Vector2(23.0, 12.0), 3.6, 1.8, -PI * 0.55, PI * 0.55, cw)
	_draw_line(img, ICON_SLOT_TROPHY, Vector2(16.0, 17.5), Vector2(16.0, 23.5), 2.4, cw)
	_draw_line(img, ICON_SLOT_TROPHY, Vector2(10.0, 24.5), Vector2(22.0, 24.5), 2.8, cw)
	_draw_ring(img, ICON_SLOT_SETTINGS, Vector2(16.0, 16.0), 7.2, 2.3, cw)
	_draw_ring(img, ICON_SLOT_SETTINGS, Vector2(16.0, 16.0), 2.8, 1.6, cw)
	for ti: int in range(6):
		var dir: Vector2 = Vector2(cos(float(ti) * TAU / 6.0), sin(float(ti) * TAU / 6.0))
		_draw_line(img, ICON_SLOT_SETTINGS, Vector2(16.0, 16.0) + dir * 7.2, Vector2(16.0, 16.0) + dir * 11.4, 2.9, cw)
	_draw_line(img, ICON_SLOT_CLOSE_X, Vector2(9.0, 9.0), Vector2(23.0, 23.0), 3.2, cw)
	_draw_line(img, ICON_SLOT_CLOSE_X, Vector2(23.0, 9.0), Vector2(9.0, 23.0), 3.2, cw)

	_icon_atlas_tex = ImageTexture.create_from_image(img)
	_atlas_slices.clear()
	for si: int in range(ICON_SLOT_COUNT):
		var at: AtlasTexture = AtlasTexture.new()
		at.atlas = _icon_atlas_tex
		at.region = Rect2(float(si * ICON_CELL_PX), 0.0, float(ICON_CELL_PX), float(ICON_CELL_PX))
		_atlas_slices.append(at)


func _blend_px(img: Image, x: int, y: int, col: Color, alpha_mul: float) -> void:
	if x < 0 or y < 0 or x >= img.get_width() or y >= img.get_height():
		return
	var a: float = clampf(col.a * alpha_mul, 0.0, 1.0)
	if a <= 0.01:
		return
	var dst: Color = img.get_pixel(x, y)
	var out_a: float = a + dst.a * (1.0 - a)
	if out_a <= 0.001:
		return
	img.set_pixel(x, y, Color((col.r * a + dst.r * dst.a * (1.0 - a)) / out_a, (col.g * a + dst.g * dst.a * (1.0 - a)) / out_a, (col.b * a + dst.b * dst.a * (1.0 - a)) / out_a, out_a))


func _draw_disc(img: Image, slot: int, center: Vector2, radius: float, col: Color) -> void:
	var ox: int = slot * ICON_CELL_PX
	for py: int in range(ICON_CELL_PX):
		for px: int in range(ICON_CELL_PX):
			var cov: float = clampf(radius + 0.65 - Vector2(float(px) + 0.5, float(py) + 0.5).distance_to(center), 0.0, 1.0)
			if cov > 0.0:
				_blend_px(img, ox + px, py, col, cov)


func _draw_ring(img: Image, slot: int, center: Vector2, radius: float, thickness: float, col: Color) -> void:
	var ox: int = slot * ICON_CELL_PX
	var half_t: float = thickness * 0.5
	for py: int in range(ICON_CELL_PX):
		for px: int in range(ICON_CELL_PX):
			var cov: float = clampf(half_t + 0.65 - absf(Vector2(float(px) + 0.5, float(py) + 0.5).distance_to(center) - radius), 0.0, 1.0)
			if cov > 0.0:
				_blend_px(img, ox + px, py, col, cov)


func _draw_arc(img: Image, slot: int, center: Vector2, radius: float, thickness: float, a0: float, a1: float, col: Color) -> void:
	var prev: Vector2 = center + Vector2(cos(a0), sin(a0)) * radius
	for i: int in range(1, 25):
		var ang: float = lerpf(a0, a1, float(i) / 24.0)
		var cur: Vector2 = center + Vector2(cos(ang), sin(ang)) * radius
		_draw_line(img, slot, prev, cur, thickness, col)
		prev = cur


func _draw_line(img: Image, slot: int, p0: Vector2, p1: Vector2, thickness: float, col: Color) -> void:
	var ox: int = slot * ICON_CELL_PX
	var ab: Vector2 = p1 - p0
	var ab_len_sq: float = maxf(ab.length_squared(), 0.0001)
	var half_t: float = thickness * 0.5
	for py: int in range(ICON_CELL_PX):
		for px: int in range(ICON_CELL_PX):
			var pt: Vector2 = Vector2(float(px) + 0.5, float(py) + 0.5)
			var t: float = clampf((pt - p0).dot(ab) / ab_len_sq, 0.0, 1.0)
			var cov: float = clampf(half_t + 0.65 - pt.distance_to(p0 + ab * t), 0.0, 1.0)
			if cov > 0.0:
				_blend_px(img, ox + px, py, col, cov)
