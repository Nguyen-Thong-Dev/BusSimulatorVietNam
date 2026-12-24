extends RefCounted

# Left BUSSID Play/Management Sidebar, Bottom-Right Vehicle Status Card & Drag Hint
# Submodule of scenes/MainMenu.gd (ADR-0007 Thin Facade Refactor).
# Uses single-draw-call BatchChromePainter and DataCatalog-driven bus display metadata.

const _TopBarScript := preload("res://ui/menu/MenuTopBar.gd")

# Public references exposed to MainMenu Thin Facade (inspected by Wave 4 audit tests)
var btn_free_mode: Button = null
var btn_garage: Button = null

var _left_sidebar: Control = null
var _sidebar_painter: _TopBarScript.BatchChromePainter = null
var _lbl_sec_play: Label = null
var _btn_career_mode: Button = null
var _btn_tour_mode: Button = null
var _btn_multi_mode: Button = null
var _lbl_sec_mgmt: Label = null
var _btn_shop: Button = null
var _btn_driver: Button = null
var _soon_badges: Array[Label] = []

var _vehicle_card: Control = null
var _vcard_painter: _TopBarScript.BatchChromePainter = null
var _lbl_bus_title: Label = null
var _lbl_health_val: Label = null
var _lbl_bus_load: Label = null

var _drag_hint_panel: PanelContainer = null
var _lbl_drag_hint: Label = null

var _sb_empty: StyleBoxEmpty = null
var _buttons: Array[Button] = []
var _panels: Array[PanelContainer] = []


func build(chrome_root: Control, styles: Dictionary, callbacks: Dictionary) -> void:
	_sb_empty = styles.get("empty", null) as StyleBoxEmpty
	var sb_hint: StyleBoxFlat = styles.get("hint", null) as StyleBoxFlat

	# --- Left Sidebar Panel (width = 204px, 1 batched bevel painter for all 7 buttons) ---
	_left_sidebar = Control.new()
	_left_sidebar.name = "LeftSidebar"
	chrome_root.add_child(_left_sidebar)

	_sidebar_painter = _TopBarScript.BatchChromePainter.new()
	_sidebar_painter.name = "SidebarPainter"
	_sidebar_painter.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_sidebar_painter.panel_bg = Color(0.115, 0.125, 0.145, 0.93)
	_sidebar_painter.panel_border = GameTheme.COL_AMBER_BORDER
	_sidebar_painter.panel_border_w = 2.0
	_left_sidebar.add_child(_sidebar_painter)

	var side_margin: MarginContainer = MarginContainer.new()
	side_margin.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	side_margin.add_theme_constant_override("margin_left", 10)
	side_margin.add_theme_constant_override("margin_right", 10)
	side_margin.add_theme_constant_override("margin_top", 10)
	side_margin.add_theme_constant_override("margin_bottom", 8)
	_left_sidebar.add_child(side_margin)

	var side_v: VBoxContainer = VBoxContainer.new()
	side_v.add_theme_constant_override("separation", 6)
	side_margin.add_child(side_v)

	_lbl_sec_play = _add_section_header(side_v, "CHƠI GAME")

	btn_free_mode = _TopBarScript.create_batched_text_button(
		_sidebar_painter, _sb_empty, "Lái Tự Do",
		GameTheme.COL_PLAY_FREE, GameTheme.COL_PLAY_FREE_HL,
		GameTheme.COL_PLAY_FREE_HL, Color(0.56, 0.95, 0.56, 1.0),
		Vector2(184.0, 38.0), 14, true, _buttons
	)
	btn_free_mode.name = "FreeModeButton"
	_connect_cb(btn_free_mode, callbacks, "free_mode")
	side_v.add_child(btn_free_mode)

	_btn_career_mode = _create_badged_btn(side_v, "CareerModeButton", "Sự Nghiệp", GameTheme.COL_PLAY_CAREER, GameTheme.COL_PLAY_CAREER_HL, GameTheme.COL_PLAY_CAREER_HL, 38.0, "soon_career_desc", callbacks)
	_btn_tour_mode = _create_badged_btn(side_v, "TourModeButton", "Tuyến Du Lịch", GameTheme.COL_PLAY_TOUR, GameTheme.COL_PLAY_TOUR_HL, GameTheme.COL_PLAY_TOUR_HL, 38.0, "soon_tour_desc", callbacks)
	_btn_multi_mode = _create_badged_btn(side_v, "MultiplayerModeButton", "Đa Người Chơi", GameTheme.COL_PLAY_MULTI, GameTheme.COL_PLAY_MULTI_HL, GameTheme.COL_PLAY_MULTI_HL, 38.0, "soon_multi_desc", callbacks)

	_lbl_sec_mgmt = _add_section_header(side_v, "QUẢN LÝ")

	btn_garage = _TopBarScript.create_batched_text_button(
		_sidebar_painter, _sb_empty, "Gara Xe",
		Color(0.26, 0.25, 0.24, 0.98), Color(0.36, 0.31, 0.24, 1.0),
		GameTheme.COL_AMBER_BRIGHT, Color(1.0, 0.80, 0.35, 1.0),
		Vector2(184.0, 38.0), 14, true, _buttons
	)
	btn_garage.name = "GarageButton"
	_connect_cb(btn_garage, callbacks, "enter_garage")
	side_v.add_child(btn_garage)

	_btn_shop = _create_badged_btn(side_v, "ShopButton", "Cửa Hàng", GameTheme.COL_STEEL_BTN, GameTheme.COL_STEEL_HOVER, GameTheme.COL_STEEL_BORDER, 36.0, "soon_shop_desc", callbacks)
	_btn_driver = _create_badged_btn(side_v, "DriverButton", "Tài Xế", GameTheme.COL_STEEL_BTN, GameTheme.COL_STEEL_HOVER, GameTheme.COL_STEEL_BORDER, 36.0, "soon_driver_desc", callbacks)

	var app_ver: String = str(ProjectSettings.get_setting("application/config/version", "0.1.16")).strip_edges()
	var lbl_ver: Label = Label.new()
	lbl_ver.name = "VersionLabel"
	lbl_ver.text = "BSVN v%s" % (app_ver if not app_ver.is_empty() else "0.1.16")
	lbl_ver.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	GameTheme.style_label(lbl_ver, 10, GameTheme.COL_TEXT_MUTED, true, false)
	side_v.add_child(lbl_ver)

	# --- Bottom-Right Vehicle Info Card (width = 252px, batched painter) ---
	_vehicle_card = Control.new()
	_vehicle_card.name = "VehicleInfoCard"
	chrome_root.add_child(_vehicle_card)

	_vcard_painter = _TopBarScript.BatchChromePainter.new()
	_vcard_painter.name = "VCardPainter"
	_vcard_painter.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_vcard_painter.panel_bg = Color(0.105, 0.115, 0.135, 0.90)
	_vcard_painter.panel_border = Color(0.76, 0.48, 0.12, 0.88)
	_vcard_painter.panel_border_w = 1.5
	_vcard_painter.extra_rects.append({"rect": Rect2(12.0, 33.0, 228.0, 2.0), "bg": GameTheme.COL_AMBER})
	_vehicle_card.add_child(_vcard_painter)

	var vcard_margin: MarginContainer = MarginContainer.new()
	vcard_margin.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	vcard_margin.add_theme_constant_override("margin_left", 12)
	vcard_margin.add_theme_constant_override("margin_right", 12)
	vcard_margin.add_theme_constant_override("margin_top", 8)
	vcard_margin.add_theme_constant_override("margin_bottom", 8)
	_vehicle_card.add_child(vcard_margin)

	var vcard_v: VBoxContainer = VBoxContainer.new()
	vcard_v.add_theme_constant_override("separation", 6)
	vcard_margin.add_child(vcard_v)

	_lbl_bus_title = Label.new()
	_lbl_bus_title.name = "BusTitleLabel"
	_lbl_bus_title.text = "BlueSky 45 Touring"
	_lbl_bus_title.clip_text = true
	GameTheme.style_label(_lbl_bus_title, 16, GameTheme.COL_TEXT_PRIMARY, true, true)
	vcard_v.add_child(_lbl_bus_title)

	_lbl_health_val = Label.new()
	_lbl_health_val.text = "Tình trạng xe: 100% (Rất Tốt)"
	GameTheme.style_label(_lbl_health_val, 12, GameTheme.COL_TEXT_GOOD, false, true)
	vcard_v.add_child(_lbl_health_val)

	_lbl_bus_load = Label.new()
	_lbl_bus_load.name = "BusLoadSummaryLabel"
	_lbl_bus_load.text = "28/45 khách | 15.3 tấn | 323 L dầu"
	GameTheme.style_label(_lbl_bus_load, 11, GameTheme.COL_TEXT_MUTED, false, false)
	vcard_v.add_child(_lbl_bus_load)

	# --- Bottom-Center Subtle 360-deg Drag Hint ---
	_drag_hint_panel = PanelContainer.new()
	_drag_hint_panel.name = "DragHintPanel"
	_drag_hint_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	if sb_hint != null:
		_drag_hint_panel.add_theme_stylebox_override("panel", sb_hint)
	_panels.append(_drag_hint_panel)
	chrome_root.add_child(_drag_hint_panel)

	_lbl_drag_hint = Label.new()
	_lbl_drag_hint.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_lbl_drag_hint.text = "Vuốt ngang trên xe để xoay 360 độ"
	_lbl_drag_hint.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	GameTheme.style_label(_lbl_drag_hint, 11, Color(0.92, 0.90, 0.86, 0.92), false, false)
	_drag_hint_panel.add_child(_lbl_drag_hint)


func set_garage_mode(enabled: bool) -> void:
	if _left_sidebar != null:
		_left_sidebar.visible = not enabled
	if _vehicle_card != null:
		_vehicle_card.visible = not enabled


func apply_layout(
	vp_sz: Vector2,
	safe_left: float,
	safe_right: float,
	safe_top: float,
	safe_bottom: float,
	in_garage_mode: bool
) -> void:
	var top_bar_h: float = _TopBarScript.TOP_BAR_HEIGHT_PX
	if _left_sidebar != null:
		_left_sidebar.position = Vector2(safe_left + 14.0, safe_top + top_bar_h + 12.0)
		_left_sidebar.size = Vector2(204.0, 386.0)

	if _vehicle_card != null:
		var card_w: float = 252.0
		var card_h: float = 92.0
		_vehicle_card.position = Vector2(vp_sz.x - safe_right - card_w - 16.0, vp_sz.y - safe_bottom - card_h - 14.0)
		_vehicle_card.size = Vector2(card_w, card_h)

	if _sidebar_painter != null:
		_sidebar_painter.call_deferred("queue_redraw")
	if _vcard_painter != null:
		_vcard_painter.call_deferred("queue_redraw")

	if _drag_hint_panel != null:
		var hint_w: float = 270.0
		var hint_h: float = 26.0
		var center_x: float = vp_sz.x * (0.40 if in_garage_mode else 0.56)
		_drag_hint_panel.position = Vector2(center_x - hint_w * 0.5, vp_sz.y - safe_bottom - hint_h - 12.0)
		_drag_hint_panel.size = Vector2(hint_w, hint_h)


func apply_localized_texts() -> void:
	if _lbl_sec_play != null:
		_lbl_sec_play.text = _loc("menu_play")
	if btn_free_mode != null:
		btn_free_mode.text = _loc("menu_free_mode")
	if _btn_career_mode != null:
		_btn_career_mode.text = _loc("menu_career_mode")
	if _btn_tour_mode != null:
		_btn_tour_mode.text = _loc("menu_tour_mode")
	if _btn_multi_mode != null:
		_btn_multi_mode.text = _loc("menu_multiplayer_mode")
	if _lbl_sec_mgmt != null:
		_lbl_sec_mgmt.text = _loc("menu_management")
	if btn_garage != null:
		btn_garage.text = _loc("menu_garage")
	if _btn_shop != null:
		_btn_shop.text = _loc("menu_shop")
	if _btn_driver != null:
		_btn_driver.text = _loc("menu_driver")
	for b_lbl: Label in _soon_badges:
		if b_lbl != null:
			b_lbl.text = _loc("menu_coming_soon")
	if _lbl_health_val != null:
		_lbl_health_val.text = "%s %s" % [_loc("menu_bus_health"), _loc("menu_bus_good")]
	if _lbl_drag_hint != null:
		_lbl_drag_hint.text = _loc("menu_drag_rotate_hint")


func refresh_vehicle_card(bus_spec: Dictionary, load_line: String) -> void:
	if _lbl_bus_title != null:
		_lbl_bus_title.text = format_bus_display_title(bus_spec)
	if _lbl_bus_load != null:
		_lbl_bus_load.text = load_line


static func format_bus_display_title(bus_spec: Dictionary) -> String:
	var raw_name: String = str(bus_spec.get("name", "")).strip_edges()
	if not raw_name.is_empty():
		var paren_idx: int = raw_name.find(" (")
		return raw_name.substr(0, paren_idx).strip_edges() if paren_idx > 0 else raw_name
	var short_name: String = str(bus_spec.get("short_name", "")).strip_edges()
	if not short_name.is_empty():
		return short_name
	return "BlueSky 45 Touring"


static func format_load_summary(bus_spec: Dictionary) -> String:
	var curb_kg: float = 12800.0
	var fuel_cap_l: float = 380.0
	var max_pax: int = 45
	var ml: Variant = bus_spec.get("mass_and_load", null)
	if ml is Dictionary:
		curb_kg = float((ml as Dictionary).get("curb_mass_kg", curb_kg))
		fuel_cap_l = float((ml as Dictionary).get("fuel_capacity_l", fuel_cap_l))
		max_pax = int((ml as Dictionary).get("max_passengers", max_pax))
	var pax: int = ProfileState.passenger_count if ProfileState != null else 28
	var lug_kg: float = ProfileState.luggage_mass_kg if ProfileState != null else 420.0
	var fuel_l: float = fuel_cap_l * (ProfileState.fuel_fill_ratio if ProfileState != null else 0.85)
	var total_tons: float = (curb_kg + float(pax) * GameConstants.PASSENGER_AVG_MASS_KG + lug_kg + fuel_l * GameConstants.DIESEL_DENSITY_KG_PER_L) * 0.001
	var line: String = Localization.tf("menu_bus_load_fmt", [pax, total_tons, fuel_l]) if Localization != null else ("%d/%d | %.1f t | %.0f L" % [pax, max_pax, total_tons, fuel_l])
	return line.replace("/45", "/%d" % max_pax) if max_pax != 45 else line


func cleanup() -> void:
	_TopBarScript.clear_tracked_panels(_panels)
	_TopBarScript.clear_tracked_buttons(_buttons)
	for painter: _TopBarScript.BatchChromePainter in [_sidebar_painter, _vcard_painter]:
		if painter != null and is_instance_valid(painter):
			painter.button_specs.clear()
			painter.extra_rects.clear()
	_soon_badges.clear()
	_sidebar_painter = null
	_vcard_painter = null
	_left_sidebar = null
	_vehicle_card = null
	_drag_hint_panel = null
	_lbl_sec_play = null
	_lbl_sec_mgmt = null
	_btn_career_mode = null
	_btn_tour_mode = null
	_btn_multi_mode = null
	_btn_shop = null
	_btn_driver = null
	_lbl_bus_title = null
	_lbl_health_val = null
	_lbl_bus_load = null
	_lbl_drag_hint = null
	_sb_empty = null
	btn_free_mode = null
	btn_garage = null


func _add_section_header(parent: VBoxContainer, text: String) -> Label:
	var lbl: Label = Label.new()
	lbl.text = text
	GameTheme.style_label(lbl, 12, GameTheme.COL_TEXT_AMBER, true, true)
	parent.add_child(lbl)
	return lbl


func _create_badged_btn(
	parent: VBoxContainer,
	btn_name: String,
	label_text: String,
	bg_col: Color,
	hov_col: Color,
	bd_col: Color,
	height_px: float,
	soon_key: String,
	callbacks: Dictionary
) -> Button:
	var btn: Button = _TopBarScript.create_batched_text_button(
		_sidebar_painter, _sb_empty, label_text, bg_col, hov_col, bd_col,
		GameTheme.COL_AMBER_BRIGHT, Vector2(184.0, height_px), 12, true, _buttons
	)
	btn.name = btn_name
	btn.alignment = HORIZONTAL_ALIGNMENT_LEFT
	var soon_cb: Variant = callbacks.get("soon", null)
	if soon_cb is Callable and (soon_cb as Callable).is_valid():
		btn.pressed.connect((soon_cb as Callable).bind(soon_key))
	parent.add_child(btn)

	var badge: Label = Label.new()
	badge.text = "SẮP RA MẮT"
	badge.mouse_filter = Control.MOUSE_FILTER_IGNORE
	badge.set_anchors_and_offsets_preset(Control.PRESET_TOP_RIGHT)
	badge.offset_left = -68.0
	badge.offset_right = -5.0
	badge.offset_top = 1.0
	badge.offset_bottom = 13.0
	badge.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	GameTheme.style_label(badge, 8, Color(1.0, 0.86, 0.44, 0.96), true, true)
	btn.add_child(badge)
	_soon_badges.append(badge)
	return btn


func _connect_cb(btn: Button, callbacks: Dictionary, key: String) -> void:
	var cb: Variant = callbacks.get(key, null)
	if cb is Callable and (cb as Callable).is_valid():
		btn.pressed.connect(cb as Callable)


func _loc(key: String) -> String:
	return Localization.t(key) if Localization != null else key
