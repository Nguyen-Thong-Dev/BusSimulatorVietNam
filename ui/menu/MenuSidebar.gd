extends RefCounted

# Full-Height Docked Commercial Left Rail, Vehicle Status Card & Drag Hint (v0.1.19)
# Submodule of scenes/MainMenu.gd (ADR-0007 Thin Facade Refactor).
# - 286px wide full-height satin-glass sidebar rail stretching from TopBar+10 to vp.y-12
# - Renders all 9-slice skins, pills, divider/condition bar & solid HD icons through shared
#   SkinBatchLayer so total MainMenu Live Forward Mobile Vulkan Draw Calls stay well < 80 DC!

const _TopBarScript := preload("res://ui/menu/MenuTopBar.gd")

const SIDEBAR_WIDTH_PX: float = 286.0
const VCARD_WIDTH_PX: float = 310.0

# Public references exposed to MainMenu Thin Facade (inspected by Wave 4 & facade tests)
var btn_free_mode: Button = null
var btn_garage: Button = null
var btn_dlc: Button = null

var _left_sidebar: PanelContainer = null
var _lbl_sec_play: Label = null
var _btn_career_mode: Button = null
var _btn_tour_mode: Button = null
var _btn_multi_mode: Button = null
var _lbl_sec_mgmt: Label = null
var _btn_shop: Button = null
var _btn_driver: Button = null
var _soon_badges: Array[Label] = []

var _vehicle_card: PanelContainer = null
var _lbl_bus_title: Label = null
var _lbl_health_val: Label = null
var _cond_track: Control = null
var _cond_fill: Control = null
var _lbl_bus_load: Label = null

var _drag_hint_panel: PanelContainer = null
var _lbl_drag_hint: Label = null

var _batcher: _TopBarScript.SkinBatchLayer = null
var _last_bus_id: String = ""
var _buttons: Array[Button] = []
var _panels: Array[PanelContainer] = []


func build(chrome_root: Control, batcher: _TopBarScript.SkinBatchLayer, styles: Dictionary, callbacks: Dictionary) -> void:
	_batcher = batcher
	var sb_pill: StyleBox = styles.get("pill_soon", null) as StyleBox

	# --- Full-Height Docked Left Sidebar Rail (286px wide, ~87% screen height) ---
	_left_sidebar = PanelContainer.new()
	_left_sidebar.name = "LeftSidebar"
	_left_sidebar.add_theme_stylebox_override("panel", styles.get("empty_pad_14_14", null) as StyleBox)
	_panels.append(_left_sidebar)
	chrome_root.add_child(_left_sidebar)
	if batcher != null:
		batcher.register_panel(_left_sidebar, styles.get("panel_sidebar", null) as StyleBox)

	var side_v: VBoxContainer = VBoxContainer.new()
	side_v.add_theme_constant_override("separation", 5)
	_left_sidebar.add_child(side_v)

	_lbl_sec_play = _add_section_header(side_v, "CHƠI GAME")

	btn_free_mode = _TopBarScript.make_batched_btn(
		batcher, styles, "Lái Tự Do", "emerald", Vector2(256.0, 52.0), 17, true, _buttons, "empty_btn_left_wide"
	)
	btn_free_mode.name = "FreeModeButton"
	btn_free_mode.alignment = HORIZONTAL_ALIGNMENT_LEFT
	_connect_cb(btn_free_mode, callbacks, "free_mode")
	side_v.add_child(btn_free_mode)
	if batcher != null:
		batcher.register_icon(btn_free_mode, "play_drive", Color(0.98, 1.0, 0.98, 1.0), "left", 14.0, 25.0)

	_btn_career_mode = _create_badged_btn(
		side_v, batcher, styles, "CareerModeButton", "Sự Nghiệp", "cobalt", "career_brief",
		46.0, "soon_career_desc", sb_pill, callbacks
	)
	_btn_tour_mode = _create_badged_btn(
		side_v, batcher, styles, "TourModeButton", "Tuyến Du Lịch", "violet", "tour_route",
		46.0, "soon_tour_desc", sb_pill, callbacks
	)
	_btn_multi_mode = _create_badged_btn(
		side_v, batcher, styles, "MultiplayerModeButton", "Đa Người Chơi", "magenta", "multiplayer",
		46.0, "soon_multi_desc", sb_pill, callbacks
	)

	var sec_gap: Control = Control.new()
	sec_gap.custom_minimum_size = Vector2(0.0, 4.0)
	sec_gap.mouse_filter = Control.MOUSE_FILTER_IGNORE
	side_v.add_child(sec_gap)

	_lbl_sec_mgmt = _add_section_header(side_v, "QUẢN LÝ")

	btn_garage = _TopBarScript.make_batched_btn(
		batcher, styles, "Gara Xe", "amber", Vector2(256.0, 50.0), 17, true, _buttons, "empty_btn_left_wide"
	)
	btn_garage.name = "GarageButton"
	btn_garage.alignment = HORIZONTAL_ALIGNMENT_LEFT
	_connect_cb(btn_garage, callbacks, "enter_garage")
	side_v.add_child(btn_garage)
	if batcher != null:
		batcher.register_icon(btn_garage, "garage_wrench", Color(1.0, 0.99, 0.95, 1.0), "left", 14.0, 25.0)

	btn_dlc = _TopBarScript.make_batched_btn(
		batcher, styles, "Gói Mở Rộng / DLC", "cobalt", Vector2(256.0, 48.0), 15, true, _buttons, "empty_btn_left_wide"
	)
	btn_dlc.name = "DlcPacksButton"
	btn_dlc.alignment = HORIZONTAL_ALIGNMENT_LEFT
	_connect_cb(btn_dlc, callbacks, "open_dlc")
	side_v.add_child(btn_dlc)
	if batcher != null:
		batcher.register_icon(btn_dlc, "tour_route", Color(0.96, 0.98, 1.0, 1.0), "left", 14.0, 24.0)

	_btn_shop = _create_badged_btn(
		side_v, batcher, styles, "ShopButton", "Cửa Hàng", "steel", "gift",
		44.0, "soon_shop_desc", sb_pill, callbacks
	)
	_btn_driver = _create_badged_btn(
		side_v, batcher, styles, "DriverButton", "Tài Xế", "steel", "driver_user",
		44.0, "soon_driver_desc", sb_pill, callbacks
	)

	var bottom_spacer: Control = Control.new()
	bottom_spacer.size_flags_vertical = Control.SIZE_EXPAND_FILL
	bottom_spacer.mouse_filter = Control.MOUSE_FILTER_IGNORE
	side_v.add_child(bottom_spacer)

	var app_ver: String = str(ProjectSettings.get_setting("application/config/version", "0.1.22")).strip_edges()
	var lbl_ver: Label = Label.new()
	lbl_ver.name = "VersionLabel"
	lbl_ver.text = "BSVN v%s" % (app_ver if not app_ver.is_empty() else "0.1.22")
	lbl_ver.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	GameTheme.style_label(lbl_ver, 12, Color(0.58, 0.62, 0.70, 0.85), true, true)
	side_v.add_child(lbl_ver)

	# --- Bottom-Right Vehicle Info Card (310px wide sculpted satin-glass card) ---
	_vehicle_card = PanelContainer.new()
	_vehicle_card.name = "VehicleInfoCard"
	_vehicle_card.add_theme_stylebox_override("panel", styles.get("empty_pad_16_12", null) as StyleBox)
	_panels.append(_vehicle_card)
	chrome_root.add_child(_vehicle_card)
	if batcher != null:
		batcher.register_panel(_vehicle_card, styles.get("panel_sidebar", null) as StyleBox)

	var vcard_v: VBoxContainer = VBoxContainer.new()
	vcard_v.add_theme_constant_override("separation", 6)
	_vehicle_card.add_child(vcard_v)

	_lbl_bus_title = Label.new()
	_lbl_bus_title.name = "BusTitleLabel"
	_lbl_bus_title.text = "BlueSky 45 Touring"
	_lbl_bus_title.clip_text = true
	GameTheme.style_label(_lbl_bus_title, 19, GameTheme.COL_TEXT_PRIMARY, true, true)
	vcard_v.add_child(_lbl_bus_title)

	var vcard_div: Control = Control.new()
	vcard_div.custom_minimum_size = Vector2(0.0, 2.0)
	vcard_div.mouse_filter = Control.MOUSE_FILTER_IGNORE
	vcard_v.add_child(vcard_div)
	if batcher != null:
		batcher.register_rect(vcard_div, Color(0.95, 0.56, 0.08, 0.72))

	_lbl_health_val = Label.new()
	_lbl_health_val.text = "Tình trạng xe: 100% (Tốt)"
	GameTheme.style_label(_lbl_health_val, 13, GameTheme.COL_TEXT_GOOD, false, true)
	vcard_v.add_child(_lbl_health_val)

	_cond_track = Control.new()
	_cond_track.name = "ConditionBar"
	_cond_track.custom_minimum_size = Vector2(0.0, 7.0)
	_cond_track.mouse_filter = Control.MOUSE_FILTER_IGNORE
	vcard_v.add_child(_cond_track)
	if batcher != null:
		batcher.register_rect(_cond_track, Color(0.10, 0.12, 0.16, 0.90))

	_cond_fill = Control.new()
	_cond_fill.name = "ConditionBarFill"
	_cond_fill.anchor_left = 0.0
	_cond_fill.anchor_top = 0.0
	_cond_fill.anchor_right = 1.0
	_cond_fill.anchor_bottom = 1.0
	_cond_fill.offset_left = 0.0
	_cond_fill.offset_top = 0.0
	_cond_fill.offset_right = 0.0
	_cond_fill.offset_bottom = 0.0
	_cond_fill.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_cond_track.add_child(_cond_fill)
	if batcher != null:
		batcher.register_rect(_cond_fill, Color(0.24, 0.86, 0.40, 1.0))

	_lbl_bus_load = Label.new()
	_lbl_bus_load.name = "BusLoadSummaryLabel"
	_lbl_bus_load.text = "28/45 khách | 15.3 tấn | 323 L dầu"
	GameTheme.style_label(_lbl_bus_load, 14, Color(0.84, 0.88, 0.92, 1.0), false, true)
	vcard_v.add_child(_lbl_bus_load)

	# --- Bottom-Center Sleek Dark-Glass 360-deg Drag Hint Pill ---
	_drag_hint_panel = PanelContainer.new()
	_drag_hint_panel.name = "DragHintPanel"
	_drag_hint_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_drag_hint_panel.add_theme_stylebox_override("panel", styles.get("empty_pad_18_7", null) as StyleBox)
	_panels.append(_drag_hint_panel)
	chrome_root.add_child(_drag_hint_panel)
	if batcher != null:
		batcher.register_panel(_drag_hint_panel, styles.get("panel_glass_card", null) as StyleBox)

	_lbl_drag_hint = Label.new()
	_lbl_drag_hint.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_lbl_drag_hint.text = "Vuốt ngang trên xe để xoay 360 độ"
	_lbl_drag_hint.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	GameTheme.style_label(_lbl_drag_hint, 14, Color(0.94, 0.96, 0.99, 0.94), false, true)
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
	var top_y: float = safe_top + _TopBarScript.TOP_BAR_HEIGHT_PX + 10.0
	var side_h: float = maxf(vp_sz.y - top_y - safe_bottom - 12.0, 480.0)
	if _left_sidebar != null:
		_left_sidebar.position = Vector2(safe_left + 14.0, top_y)
		_left_sidebar.size = Vector2(SIDEBAR_WIDTH_PX, side_h)

	if _vehicle_card != null:
		var card_h: float = 122.0
		_vehicle_card.position = Vector2(
			vp_sz.x - safe_right - VCARD_WIDTH_PX - 16.0,
			vp_sz.y - safe_bottom - card_h - 14.0
		)
		_vehicle_card.size = Vector2(VCARD_WIDTH_PX, card_h)

	if _drag_hint_panel != null:
		var hint_w: float = 326.0
		var hint_h: float = 36.0
		var open_left: float = safe_left + (14.0 if in_garage_mode else (SIDEBAR_WIDTH_PX + 24.0))
		var open_right: float = vp_sz.x - safe_right - (376.0 if in_garage_mode else (VCARD_WIDTH_PX + 24.0))
		var center_x: float = (open_left + open_right) * 0.5
		_drag_hint_panel.position = Vector2(center_x - hint_w * 0.5, vp_sz.y - safe_bottom - hint_h - 14.0)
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
	if btn_dlc != null:
		btn_dlc.text = _loc("menu_dlc_packs")
	if _btn_shop != null:
		_btn_shop.text = _loc("menu_shop")
	if _btn_driver != null:
		_btn_driver.text = _loc("menu_driver")
	for b_lbl: Label in _soon_badges:
		if b_lbl != null:
			b_lbl.text = _loc("menu_coming_soon")
	_refresh_condition_display(_last_bus_id)
	if _lbl_drag_hint != null:
		_lbl_drag_hint.text = _loc("menu_drag_rotate_hint")


func refresh_vehicle_card(bus_spec: Dictionary, load_line: String) -> void:
	_last_bus_id = str(bus_spec.get("id", "")).strip_edges()
	if _lbl_bus_title != null:
		_lbl_bus_title.text = format_bus_display_title(bus_spec)
	_refresh_condition_display(_last_bus_id)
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
	var bus_id: String = str(bus_spec.get("id", "")).strip_edges()
	var pax: int = ProfileState.passenger_count if ProfileState != null else 28
	var lug_kg: float = ProfileState.luggage_mass_kg if ProfileState != null else 420.0
	var fuel_ratio: float = ProfileState.get_bus_fuel_ratio(bus_id) if ProfileState != null else 0.85
	var fuel_l: float = fuel_cap_l * fuel_ratio
	var total_tons: float = (curb_kg + float(pax) * GameConstants.PASSENGER_AVG_MASS_KG + lug_kg + fuel_l * GameConstants.DIESEL_DENSITY_KG_PER_L) * 0.001
	var line: String = Localization.tf("menu_bus_load_fmt", [pax, total_tons, fuel_l]) if Localization != null else ("%d/%d | %.1f t | %.0f L" % [pax, max_pax, total_tons, fuel_l])
	return line.replace("/45", "/%d" % max_pax) if max_pax != 45 else line


func cleanup() -> void:
	_TopBarScript.clear_tracked_panels(_panels)
	_TopBarScript.clear_tracked_buttons(_buttons)
	_soon_badges.clear()
	_batcher = null
	_last_bus_id = ""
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
	_cond_track = null
	_cond_fill = null
	_lbl_bus_load = null
	_lbl_drag_hint = null
	btn_free_mode = null
	btn_garage = null
	btn_dlc = null


func _refresh_condition_display(bus_id: String) -> void:
	var integrity_ratio: float = ProfileState.get_bus_integrity_ratio(bus_id) if ProfileState != null else 1.0
	var pct: int = clampi(int(round(integrity_ratio * 100.0)), 0, 100)
	var cond_key: String = "menu_bus_cond_good"
	var txt_col: Color = GameTheme.COL_TEXT_GOOD
	var bar_col: Color = Color(0.24, 0.86, 0.40, 1.0)
	if pct < 35:
		cond_key = "menu_bus_cond_crit"
		txt_col = GameTheme.COL_TEXT_DANGER
		bar_col = Color(0.94, 0.28, 0.24, 1.0)
	elif pct < 70:
		cond_key = "menu_bus_cond_warn"
		txt_col = GameTheme.COL_TEXT_WARN
		bar_col = Color(0.98, 0.72, 0.14, 1.0)
	if _lbl_health_val != null:
		_lbl_health_val.text = "%s %d%% (%s)" % [_loc("menu_bus_health"), pct, _loc(cond_key)]
		_lbl_health_val.add_theme_color_override("font_color", txt_col)
	if _cond_fill != null:
		_cond_fill.anchor_right = clampf(integrity_ratio, 0.0, 1.0)
		_cond_fill.offset_right = 0.0
	if _batcher != null and is_instance_valid(_batcher):
		for rspec: Dictionary in _batcher.rect_specs:
			if rspec.get("ctrl", null) == _cond_fill:
				rspec["col"] = bar_col
				break
		_batcher.call_deferred("queue_redraw")


func _add_section_header(parent: VBoxContainer, text: String) -> Label:
	var lbl: Label = Label.new()
	lbl.text = text
	GameTheme.style_label(lbl, 13, GameTheme.COL_TEXT_AMBER, true, true)
	parent.add_child(lbl)
	return lbl


func _create_badged_btn(
	parent: VBoxContainer,
	batcher: _TopBarScript.SkinBatchLayer,
	styles: Dictionary,
	btn_name: String,
	label_text: String,
	variant: String,
	icon_name: String,
	height_px: float,
	soon_key: String,
	sb_pill: StyleBox,
	callbacks: Dictionary
) -> Button:
	var btn: Button = _TopBarScript.make_batched_btn(
		batcher, styles, label_text, variant, Vector2(256.0, height_px), 15, true, _buttons, "empty_btn_left"
	)
	btn.name = btn_name
	btn.alignment = HORIZONTAL_ALIGNMENT_LEFT
	var soon_cb: Variant = callbacks.get("soon", null)
	if soon_cb is Callable and (soon_cb as Callable).is_valid():
		btn.pressed.connect((soon_cb as Callable).bind(soon_key))
	parent.add_child(btn)
	if batcher != null:
		batcher.register_icon(btn, icon_name, Color(0.95, 0.97, 1.0, 0.94), "left", 12.0, 24.0)

	# Clean subtle translucent right-aligned "SẮP RA MẮT" pill vertically centered (1 batched DC)
	var badge: Label = Label.new()
	badge.text = "SẮP RA MẮT"
	badge.mouse_filter = Control.MOUSE_FILTER_IGNORE
	badge.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	badge.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	badge.anchor_left = 1.0
	badge.anchor_right = 1.0
	badge.anchor_top = 0.5
	badge.anchor_bottom = 0.5
	badge.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	badge.grow_vertical = Control.GROW_DIRECTION_BOTH
	badge.offset_left = -14.0
	badge.offset_right = -14.0
	badge.offset_top = -7.0
	badge.offset_bottom = 7.0
	GameTheme.style_label(badge, 8, Color(1.0, 0.86, 0.46, 0.96), true, true)
	btn.add_child(badge)
	_soon_badges.append(badge)
	if batcher != null and sb_pill != null:
		batcher.register_overlay_panel(badge, sb_pill, Vector2(6.0, 2.0))
	return btn


func _connect_cb(btn: Button, callbacks: Dictionary, key: String) -> void:
	var cb: Variant = callbacks.get(key, null)
	if cb is Callable and (cb as Callable).is_valid():
		btn.pressed.connect(cb as Callable)


func _loc(key: String) -> String:
	return Localization.t(key) if Localization != null else key
