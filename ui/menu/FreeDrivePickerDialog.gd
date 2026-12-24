extends RefCounted

# Free Mode ("Lái Tự Do") Departure Picker Modal wired to DataCatalog.get_all_routes()
# Submodule of scenes/MainMenu.gd (ADR-0007 Thin Facade Refactor).
# Selects route dynamically from DataCatalog (defaulting to rt00_test_corridor), departure zone,
# time preset, and road wetness, then transitions via BootSplash.launch_scene_transition().

const _TopBarScript := preload("res://ui/menu/MenuTopBar.gd")
const _SoonDialogsScript := preload("res://ui/menu/MenuSoonDialogs.gd")

const MAIN_SCENE_PATH: String = "res://scenes/Main.tscn"
const DEFAULT_ROUTE_ID: String = "rt00_test_corridor"
const ZONE_IDS: Array[String] = ["yard", "bumps", "mountain", "highway"]

var _modal: Control = null
var _card: PanelContainer = null
var _lbl_title: Label = null
var _lbl_route_k: Label = null
var _lbl_route_v: Label = null
var _btn_route_prev: Button = null
var _btn_route_next: Button = null
var _lbl_zone: Label = null
var _lbl_time: Label = null
var _lbl_weather: Label = null
var _zone_btns: Array[Button] = []
var _time_btns: Array[Button] = []
var _weather_btns: Array[Button] = []
var _btn_cancel: Button = null
var _btn_go: Button = null

var _routes: Array[Dictionary] = []
var _sel_route_idx: int = 0
var _sel_zone_idx: int = 0
var _sel_time_idx: int = GameConstants.TimePreset.DAY
var _sel_wet: bool = false
var _launching_scene: bool = false

var _host: Control = null
var _styles: Dictionary = {}
var _callbacks: Dictionary = {}
var _panels: Array[PanelContainer] = []
var _buttons: Array[Button] = []


func build(host: Control, styles: Dictionary, close_icon: Texture2D, callbacks: Dictionary) -> void:
	_host = host
	_styles = styles
	_callbacks = callbacks

	var sb_modal: StyleBoxFlat = styles.get("modal", null) as StyleBoxFlat
	var sb_inset: StyleBoxFlat = styles.get("inset", null) as StyleBoxFlat
	var sb_steel: StyleBoxFlat = styles.get("btn_steel", null) as StyleBoxFlat
	var sb_steel_h: StyleBoxFlat = styles.get("btn_steel_hover", null) as StyleBoxFlat
	var sb_free: StyleBoxFlat = styles.get("btn_free", null) as StyleBoxFlat
	var sb_free_h: StyleBoxFlat = styles.get("btn_free_hover", null) as StyleBoxFlat
	var sb_red: StyleBoxFlat = styles.get("btn_red", null) as StyleBoxFlat
	var sb_red_h: StyleBoxFlat = styles.get("btn_red_hover", null) as StyleBoxFlat

	_modal = _SoonDialogsScript.create_modal_backdrop(host, "FreeLaunchDialog")
	var center: CenterContainer = _modal.get_node("Center") as CenterContainer

	_card = PanelContainer.new()
	_card.name = "LaunchCard"
	_card.custom_minimum_size = Vector2(580.0, 320.0)
	if sb_modal != null:
		_card.add_theme_stylebox_override("panel", sb_modal)
	_panels.append(_card)
	center.add_child(_card)

	var v: VBoxContainer = VBoxContainer.new()
	v.add_theme_constant_override("separation", 10)
	_card.add_child(v)

	var hdr: HBoxContainer = HBoxContainer.new()
	v.add_child(hdr)
	_lbl_title = Label.new()
	_lbl_title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	GameTheme.style_label(_lbl_title, 16, GameTheme.COL_TEXT_AMBER, true, true)
	hdr.add_child(_lbl_title)

	var btn_x: Button = _TopBarScript.make_text_button("", sb_red, sb_red_h, Vector2(30.0, 28.0), 12, false, _buttons)
	btn_x.icon_alignment = HORIZONTAL_ALIGNMENT_CENTER
	btn_x.expand_icon = true
	btn_x.icon = close_icon
	btn_x.pressed.connect(close)
	hdr.add_child(btn_x)

	# Data-Driven Route Selector Panel
	var route_box: PanelContainer = PanelContainer.new()
	if sb_inset != null:
		route_box.add_theme_stylebox_override("panel", sb_inset)
	_panels.append(route_box)
	v.add_child(route_box)

	var rv: VBoxContainer = VBoxContainer.new()
	rv.add_theme_constant_override("separation", 2)
	route_box.add_child(rv)

	var rhdr: HBoxContainer = HBoxContainer.new()
	rhdr.add_theme_constant_override("separation", 4)
	rv.add_child(rhdr)

	_lbl_route_k = Label.new()
	_lbl_route_k.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	GameTheme.style_label(_lbl_route_k, 11, GameTheme.COL_TEXT_MUTED, false, false)
	rhdr.add_child(_lbl_route_k)

	_btn_route_prev = _TopBarScript.make_text_button("<", sb_steel, sb_steel_h, Vector2(24.0, 20.0), 10, true, _buttons)
	_btn_route_prev.name = "RoutePrevButton"
	_btn_route_prev.pressed.connect(_on_cycle_route.bind(-1))
	rhdr.add_child(_btn_route_prev)

	_btn_route_next = _TopBarScript.make_text_button(">", sb_steel, sb_steel_h, Vector2(24.0, 20.0), 10, true, _buttons)
	_btn_route_next.name = "RouteNextButton"
	_btn_route_next.pressed.connect(_on_cycle_route.bind(1))
	rhdr.add_child(_btn_route_next)

	_lbl_route_v = Label.new()
	_lbl_route_v.clip_text = true
	GameTheme.style_label(_lbl_route_v, 12, GameTheme.COL_TEXT_PRIMARY, false, true)
	rv.add_child(_lbl_route_v)

	var z_pair: Array = _add_option_row(v, 4, _on_zone_selected)
	_lbl_zone = z_pair[0] as Label
	_zone_btns = z_pair[1] as Array[Button]

	var t_pair: Array = _add_option_row(v, 3, _on_time_selected)
	_lbl_time = t_pair[0] as Label
	_time_btns = t_pair[1] as Array[Button]

	var w_pair: Array = _add_option_row(v, 2, _on_weather_selected)
	_lbl_weather = w_pair[0] as Label
	_weather_btns = w_pair[1] as Array[Button]

	var ftr: HBoxContainer = HBoxContainer.new()
	ftr.add_theme_constant_override("separation", 10)
	v.add_child(ftr)

	_btn_cancel = _TopBarScript.make_text_button("Hủy", sb_steel, sb_steel_h, Vector2(110.0, 40.0), 13, false, _buttons)
	_btn_cancel.pressed.connect(close)
	ftr.add_child(_btn_cancel)

	_btn_go = _TopBarScript.make_text_button("XUẤT BẾN NGAY", sb_free, sb_free_h, Vector2(240.0, 40.0), 15, true, _buttons)
	_btn_go.name = "LaunchStartDrivingButton"
	_btn_go.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_btn_go.pressed.connect(_on_confirm_pressed)
	ftr.add_child(_btn_go)

	refresh_routes_from_catalog()


func refresh_routes_from_catalog() -> void:
	var prev_id: String = get_selected_route_id()
	_routes.clear()
	if DataCatalog != null:
		_routes = DataCatalog.get_all_routes()
	if _routes.is_empty():
		_routes.append({"id": DEFAULT_ROUTE_ID, "display_name": _loc("launch_route_val"), "distance_km": 4.54})

	var target_id: String = prev_id if not prev_id.is_empty() else DEFAULT_ROUTE_ID
	_sel_route_idx = 0
	for i: int in range(_routes.size()):
		if str(_routes[i].get("id", "")) == target_id:
			_sel_route_idx = i
			break

	var multi: bool = _routes.size() > 1
	if _btn_route_prev != null:
		_btn_route_prev.visible = multi
	if _btn_route_next != null:
		_btn_route_next.visible = multi
	_refresh_route_label()


func sync_from_profile() -> void:
	if ProfileState == null:
		return
	var z_idx: int = ZONE_IDS.find(ProfileState.departure_zone_id)
	_sel_zone_idx = z_idx if z_idx >= 0 else 0
	_sel_time_idx = clampi(ProfileState.departure_time_preset, GameConstants.TimePreset.DAY, GameConstants.TimePreset.NIGHT)
	_sel_wet = ProfileState.departure_weather_wet


func open() -> void:
	GameTheme.emit_ui_sfx("ui_click")
	_invoke_cb("cancel_drag")
	sync_from_profile()
	refresh_routes_from_catalog()
	_refresh_selection()
	if _modal != null:
		_modal.visible = true


func close() -> void:
	GameTheme.emit_ui_sfx("ui_back")
	if _modal != null:
		_modal.visible = false


func is_open() -> bool:
	return _modal != null and _modal.visible


func get_selected_route_id() -> String:
	if _routes.is_empty():
		return DEFAULT_ROUTE_ID
	var idx: int = clampi(_sel_route_idx, 0, _routes.size() - 1)
	var rid: String = str(_routes[idx].get("id", DEFAULT_ROUTE_ID)).strip_edges()
	return rid if not rid.is_empty() else DEFAULT_ROUTE_ID


func get_available_route_ids() -> Array[String]:
	var ids: Array[String] = []
	for r: Dictionary in _routes:
		var rid: String = str(r.get("id", "")).strip_edges()
		if not rid.is_empty():
			ids.append(rid)
	return ids


func apply_localized_texts() -> void:
	if _lbl_title != null:
		_lbl_title.text = _loc("launch_title")
	if _lbl_route_k != null:
		_lbl_route_k.text = _loc("launch_route_label")
	_refresh_route_label()
	if _lbl_zone != null:
		_lbl_zone.text = _loc("launch_zone_label")
	if _lbl_time != null:
		_lbl_time.text = _loc("launch_time_label")
	if _lbl_weather != null:
		_lbl_weather.text = _loc("launch_weather_label")
	if _zone_btns.size() == 4:
		_zone_btns[0].text = _loc("zone_yard")
		_zone_btns[1].text = _loc("zone_bumps")
		_zone_btns[2].text = _loc("zone_mountain")
		_zone_btns[3].text = _loc("zone_highway")
	if _time_btns.size() == 3:
		_time_btns[0].text = _loc("time_day")
		_time_btns[1].text = _loc("time_sunset")
		_time_btns[2].text = _loc("time_night")
	if _weather_btns.size() == 2:
		_weather_btns[0].text = _loc("weather_dry")
		_weather_btns[1].text = _loc("weather_wet")
	if _btn_cancel != null:
		_btn_cancel.text = _loc("menu_cancel")
	if _btn_go != null:
		_btn_go.text = _loc("launch_go_btn")


func launch_quick_drive() -> void:
	sync_from_profile()
	_sel_route_idx = _find_route_idx(DEFAULT_ROUTE_ID)
	_launch_driving_scene()


func cleanup() -> void:
	_TopBarScript.clear_tracked_panels(_panels)
	_TopBarScript.clear_tracked_buttons(_buttons)
	_zone_btns.clear()
	_time_btns.clear()
	_weather_btns.clear()
	_routes.clear()
	_styles = {}
	_callbacks.clear()
	_host = null
	_modal = null
	_card = null
	_lbl_title = null
	_lbl_route_k = null
	_lbl_route_v = null
	_btn_route_prev = null
	_btn_route_next = null
	_lbl_zone = null
	_lbl_time = null
	_lbl_weather = null
	_btn_cancel = null
	_btn_go = null


func _add_option_row(parent: VBoxContainer, count: int, cb: Callable) -> Array:
	var row: HBoxContainer = HBoxContainer.new()
	row.add_theme_constant_override("separation", 8)
	parent.add_child(row)

	var lbl: Label = Label.new()
	lbl.custom_minimum_size = Vector2(112.0, 0.0)
	GameTheme.style_label(lbl, 12, GameTheme.COL_TEXT_MUTED, false, true)
	row.add_child(lbl)

	var sb_n: StyleBoxFlat = _styles.get("btn_steel", null) as StyleBoxFlat
	var sb_h: StyleBoxFlat = _styles.get("btn_steel_hover", null) as StyleBoxFlat
	var btns: Array[Button] = []
	for i: int in range(count):
		var b: Button = _TopBarScript.make_text_button("", sb_n, sb_h, Vector2(72.0, 34.0), 12, false, _buttons)
		b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		b.pressed.connect(cb.bind(i))
		row.add_child(b)
		btns.append(b)
	return [lbl, btns]


func _on_cycle_route(step: int) -> void:
	if _routes.size() <= 1:
		return
	GameTheme.emit_ui_sfx("ui_click")
	_sel_route_idx = posmod(_sel_route_idx + step, _routes.size())
	_refresh_route_label()


func _on_zone_selected(idx: int) -> void:
	GameTheme.emit_ui_sfx("ui_click")
	_sel_zone_idx = clampi(idx, 0, ZONE_IDS.size() - 1)
	_refresh_selection()


func _on_time_selected(idx: int) -> void:
	GameTheme.emit_ui_sfx("ui_click")
	_sel_time_idx = clampi(idx, GameConstants.TimePreset.DAY, GameConstants.TimePreset.NIGHT)
	_refresh_selection()


func _on_weather_selected(idx: int) -> void:
	GameTheme.emit_ui_sfx("ui_click")
	_sel_wet = (idx == 1)
	_refresh_selection()


func _on_confirm_pressed() -> void:
	var route_id: String = get_selected_route_id()
	if not _is_route_playable(route_id):
		GameTheme.emit_ui_sfx("ui_back")
		var toast_cb: Variant = _callbacks.get("toast", null)
		if toast_cb is Callable and (toast_cb as Callable).is_valid():
			(toast_cb as Callable).call(_loc("soon_tour_desc"), 2.4)
		return
	GameTheme.emit_ui_sfx("ui_confirm")
	_launch_driving_scene()


func _launch_driving_scene() -> void:
	if _launching_scene or _host == null:
		return
	_launching_scene = true

	var route_id: String = get_selected_route_id()
	var zone_id: String = ZONE_IDS[clampi(_sel_zone_idx, 0, ZONE_IDS.size() - 1)]
	var launch_cfg: Dictionary = {
		"route_id": route_id,
		"zone_id": zone_id,
		"time_preset": _sel_time_idx,
		"wet": _sel_wet,
	}
	if ProfileState != null:
		ProfileState.departure_zone_id = zone_id
		ProfileState.departure_time_preset = _sel_time_idx
		ProfileState.departure_weather_wet = _sel_wet
		ProfileState.pending_launch_config = launch_cfg
		ProfileState.save_profile()
	if EventBus != null:
		EventBus.request_start_driving.emit(launch_cfg)

	var tree: SceneTree = _host.get_tree()
	if tree == null:
		_launching_scene = false
		return
	BootSplash.launch_scene_transition(tree, MAIN_SCENE_PATH, "boot_open_map")


func _refresh_selection() -> void:
	_TopBarScript.set_segmented_highlight(_zone_btns, _sel_zone_idx, _styles)
	_TopBarScript.set_segmented_highlight(_time_btns, _sel_time_idx, _styles)
	_TopBarScript.set_segmented_highlight(_weather_btns, 1 if _sel_wet else 0, _styles)


func _refresh_route_label() -> void:
	if _lbl_route_v == null:
		return
	var rid: String = get_selected_route_id()
	if rid == DEFAULT_ROUTE_ID:
		_lbl_route_v.text = _loc("launch_route_val")
		return
	var r: Dictionary = _routes[clampi(_sel_route_idx, 0, _routes.size() - 1)]
	var dname: String = str(r.get("display_name", rid)).strip_edges()
	var km: float = float(r.get("distance_km", 0.0))
	var txt: String = "%s (%.1f km)" % [dname, km] if km > 0.0 else dname
	if not _is_route_playable(rid):
		txt += " [%s]" % _loc("menu_coming_soon")
	_lbl_route_v.text = txt


func _is_route_playable(route_id: String) -> bool:
	if route_id == DEFAULT_ROUTE_ID:
		return true
	if DataCatalog == null:
		return false
	return not DataCatalog.load_route_detail(route_id).is_empty()


func _find_route_idx(route_id: String) -> int:
	for i: int in range(_routes.size()):
		if str(_routes[i].get("id", "")) == route_id:
			return i
	return 0


func _invoke_cb(key: String) -> void:
	var cb: Variant = _callbacks.get(key, null)
	if cb is Callable and (cb as Callable).is_valid():
		(cb as Callable).call()


func _loc(key: String) -> String:
	return Localization.t(key) if Localization != null else key
