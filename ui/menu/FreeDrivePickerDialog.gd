extends RefCounted

# Free Mode ("Lái Tự Do") Departure Picker Modal wired to DataCatalog.get_all_routes() (v0.2.11)
# Submodule of scenes/MainMenu.gd (ADR-0007 Thin Facade Refactor).
# - Responsive sculpted matte modal: min(840, vp.x - 48) x min(570, vp.y - 44)
# - Dynamic horizontal ScrollContainer zone chips supporting up to 16 selectable zones (0 truncation)

const _TopBarScript := preload("res://ui/menu/MenuTopBar.gd")
const _SoonDialogsScript := preload("res://ui/menu/MenuSoonDialogs.gd")

const MAIN_SCENE_PATH: String = "res://scenes/Main.tscn"
const DEFAULT_ROUTE_ID: String = "rt00_test_corridor"
const ZONE_IDS: Array[String] = ["yard", "bumps", "mountain", "highway"]
const MAX_ZONE_CHIPS: int = 16
const ZONE_SCROLL_CHIP_MIN_W: float = 138.0

var _modal: Control = null
var _card: PanelContainer = null
var _lbl_title: Label = null
var _lbl_route_k: Label = null
var _lbl_route_v: Label = null
var _btn_route_prev: Button = null
var _btn_route_next: Button = null
var _lbl_zone: Label = null
var _zone_scroll: ScrollContainer = null
var _zone_row: HBoxContainer = null
var _lbl_time: Label = null
var _lbl_weather: Label = null
var _zone_btns: Array[Button] = []
var _time_btns: Array[Button] = []
var _weather_btns: Array[Button] = []
var _btn_cancel: Button = null
var _btn_go: Button = null

var _routes: Array[Dictionary] = []
var _active_zone_ids: Array[String] = ["yard", "bumps", "mountain", "highway"]
var _active_zone_meta: Dictionary = {}
var _sel_route_idx: int = 0
var _sel_zone_idx: int = 0
var _sel_time_idx: int = GameConstants.TimePreset.DAY
var _sel_wet: bool = false
var _launching_scene: bool = false

var _host: Control = null
var _styles: Dictionary = {}
var _zone_styles: Dictionary = {}
var _callbacks: Dictionary = {}
var _panels: Array[PanelContainer] = []
var _buttons: Array[Button] = []
var _atlas_textures: Array[AtlasTexture] = []


func build(host: Control, styles: Dictionary, callbacks: Dictionary) -> void:
	_host = host
	_styles = styles
	_zone_styles = _build_compact_zone_styles(styles)
	_callbacks = callbacks

	var sb_modal: StyleBox = styles.get("panel_matte", null) as StyleBox
	var sb_inset: StyleBox = styles.get("panel_inset", null) as StyleBox

	_modal = _SoonDialogsScript.create_modal_backdrop(host, "FreeLaunchDialog")
	var center: CenterContainer = _modal.get_node("Center") as CenterContainer

	_card = PanelContainer.new()
	_card.name = "LaunchCard"
	_card.custom_minimum_size = Vector2(840.0, 570.0)
	if sb_modal != null:
		_card.add_theme_stylebox_override("panel", sb_modal)
	_panels.append(_card)
	center.add_child(_card)

	var v: VBoxContainer = VBoxContainer.new()
	v.add_theme_constant_override("separation", 14)
	_card.add_child(v)

	var hdr: HBoxContainer = HBoxContainer.new()
	hdr.add_theme_constant_override("separation", 12)
	hdr.alignment = BoxContainer.ALIGNMENT_CENTER
	v.add_child(hdr)

	_lbl_title = Label.new()
	_lbl_title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	GameTheme.style_label(_lbl_title, 20, GameTheme.COL_TEXT_AMBER, true, true)
	hdr.add_child(_lbl_title)

	var btn_x: Button = _TopBarScript.make_icon_btn("exit_x", "crimson", Vector2(50.0, 50.0), 11.0, _buttons, _atlas_textures)
	btn_x.name = "CloseLaunchButton"
	btn_x.pressed.connect(close)
	hdr.add_child(btn_x)

	var hdr_sep: ColorRect = ColorRect.new()
	hdr_sep.custom_minimum_size = Vector2(0.0, 2.0)
	hdr_sep.color = Color(0.95, 0.56, 0.08, 0.72)
	hdr_sep.mouse_filter = Control.MOUSE_FILTER_IGNORE
	v.add_child(hdr_sep)

	# Data-Driven Route Selector Panel (sculpted inset)
	var route_box: PanelContainer = PanelContainer.new()
	if sb_inset != null:
		route_box.add_theme_stylebox_override("panel", sb_inset)
	_panels.append(route_box)
	v.add_child(route_box)

	var rv: VBoxContainer = VBoxContainer.new()
	rv.add_theme_constant_override("separation", 4)
	route_box.add_child(rv)

	var rhdr: HBoxContainer = HBoxContainer.new()
	rhdr.add_theme_constant_override("separation", 8)
	rhdr.alignment = BoxContainer.ALIGNMENT_CENTER
	rv.add_child(rhdr)

	_lbl_route_k = Label.new()
	_lbl_route_k.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	GameTheme.style_label(_lbl_route_k, 14, GameTheme.COL_TEXT_MUTED, false, true)
	rhdr.add_child(_lbl_route_k)

	_btn_route_prev = _TopBarScript.make_skin_btn("<", "steel", Vector2(48.0, 44.0), 16, true, _buttons, 10.0, 6.0)
	_btn_route_prev.name = "RoutePrevButton"
	_btn_route_prev.pressed.connect(_on_cycle_route.bind(-1))
	rhdr.add_child(_btn_route_prev)

	_btn_route_next = _TopBarScript.make_skin_btn(">", "steel", Vector2(48.0, 44.0), 16, true, _buttons, 10.0, 6.0)
	_btn_route_next.name = "RouteNextButton"
	_btn_route_next.pressed.connect(_on_cycle_route.bind(1))
	rhdr.add_child(_btn_route_next)

	_lbl_route_v = Label.new()
	_lbl_route_v.clip_text = true
	GameTheme.style_label(_lbl_route_v, 15, GameTheme.COL_TEXT_PRIMARY, false, true)
	rv.add_child(_lbl_route_v)

	_build_zone_row(v)

	var t_pair: Array = _add_option_row(v, 3, _on_time_selected)
	_lbl_time = t_pair[0] as Label
	_time_btns = t_pair[1] as Array[Button]

	var w_pair: Array = _add_option_row(v, 2, _on_weather_selected)
	_lbl_weather = w_pair[0] as Label
	_weather_btns = w_pair[1] as Array[Button]

	var ftr_spacer: Control = Control.new()
	ftr_spacer.size_flags_vertical = Control.SIZE_EXPAND_FILL
	ftr_spacer.mouse_filter = Control.MOUSE_FILTER_IGNORE
	v.add_child(ftr_spacer)

	var ftr: HBoxContainer = HBoxContainer.new()
	ftr.add_theme_constant_override("separation", 12)
	v.add_child(ftr)

	_btn_cancel = _TopBarScript.make_skin_btn("Hủy", "steel", Vector2(164.0, 58.0), 17, false, _buttons, 18.0, 10.0)
	_btn_cancel.pressed.connect(close)
	ftr.add_child(_btn_cancel)

	_btn_go = _TopBarScript.make_skin_btn("XUẤT BẾN NGAY", "emerald", Vector2(280.0, 58.0), 19, true, _buttons, 18.0, 11.0)
	_btn_go.name = "LaunchStartDrivingButton"
	_btn_go.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_TopBarScript.attach_left_icon(_btn_go, "play_drive", _atlas_textures, 12)
	_btn_go.pressed.connect(_on_confirm_pressed)
	ftr.add_child(_btn_go)

	if EventBus != null and not EventBus.content_registry_reloaded.is_connected(_on_content_registry_reloaded):
		EventBus.content_registry_reloaded.connect(_on_content_registry_reloaded)
	refresh_routes_from_catalog()
	apply_localized_texts()


func apply_layout(vp_sz: Vector2) -> void:
	if _card == null: return
	var sz: Vector2 = vp_sz if (vp_sz.x > 1.0 and vp_sz.y > 1.0) else Vector2(1280.0, 720.0)
	_card.custom_minimum_size = Vector2(clampf(minf(840.0, sz.x - 48.0), 540.0, 840.0), clampf(minf(570.0, sz.y - 44.0), 460.0, 570.0))

func refresh_routes_from_catalog() -> void:
	var prev_id: String = get_selected_route_id()
	_routes.clear()
	if DataCatalog != null: _routes = DataCatalog.get_all_routes()
	if _routes.is_empty():
		_routes.append({"id": DEFAULT_ROUTE_ID, "display_name": _loc("launch_route_val"), "distance_km": 4.54})
	var target_id: String = prev_id if not prev_id.is_empty() else DEFAULT_ROUTE_ID
	_sel_route_idx = 0
	for i: int in range(_routes.size()):
		if str(_routes[i].get("id", "")) == target_id: _sel_route_idx = i; break
	var multi: bool = _routes.size() > 1
	if _btn_route_prev != null: _btn_route_prev.visible = multi
	if _btn_route_next != null: _btn_route_next.visible = multi
	_rebuild_zones_for_selected_route()
	_refresh_route_label()

func sync_from_profile() -> void:
	if ProfileState == null: return
	var z_idx: int = _active_zone_ids.find(ProfileState.departure_zone_id)
	_sel_zone_idx = z_idx if z_idx >= 0 else 0
	_sel_time_idx = clampi(ProfileState.departure_time_preset, GameConstants.TimePreset.DAY, GameConstants.TimePreset.NIGHT)
	_sel_wet = ProfileState.departure_weather_wet

func open() -> void:
	GameTheme.emit_ui_sfx("ui_click")
	_invoke_cb("cancel_drag")
	sync_from_profile()
	refresh_routes_from_catalog()
	apply_localized_texts()
	_refresh_selection()
	if _host != null: apply_layout(_host.get_viewport_rect().size)
	if _modal != null: _modal.visible = true

func close() -> void:
	GameTheme.emit_ui_sfx("ui_back")
	if _modal != null: _modal.visible = false

func is_open() -> bool: return _modal != null and _modal.visible

func get_selected_route_id() -> String:
	if _routes.is_empty(): return DEFAULT_ROUTE_ID
	var rid: String = str(_routes[clampi(_sel_route_idx, 0, _routes.size() - 1)].get("id", DEFAULT_ROUTE_ID)).strip_edges()
	return rid if not rid.is_empty() else DEFAULT_ROUTE_ID

func get_available_route_ids() -> Array[String]:
	var ids: Array[String] = []
	for r: Dictionary in _routes:
		var rid: String = str(r.get("id", "")).strip_edges()
		if not rid.is_empty(): ids.append(rid)
	return ids

func get_active_zone_ids() -> Array[String]: return _active_zone_ids.duplicate()
func get_selected_zone_id() -> String:
	return _active_zone_ids[clampi(_sel_zone_idx, 0, _active_zone_ids.size() - 1)] if not _active_zone_ids.is_empty() else ZONE_IDS[0]

func apply_localized_texts() -> void:
	if _lbl_title != null: _lbl_title.text = _loc("launch_title")
	if _lbl_route_k != null: _lbl_route_k.text = _loc("launch_route_label")
	_refresh_route_label()
	if _lbl_zone != null: _lbl_zone.text = _loc("launch_zone_label")
	if _lbl_time != null: _lbl_time.text = _loc("launch_time_label")
	if _lbl_weather != null: _lbl_weather.text = _loc("launch_weather_label")
	_apply_zone_chip_texts_and_visibility()
	if _time_btns.size() == 3:
		_time_btns[0].text = _loc("time_day"); _time_btns[1].text = _loc("time_sunset"); _time_btns[2].text = _loc("time_night")
	if _weather_btns.size() == 2:
		_weather_btns[0].text = _loc("weather_dry"); _weather_btns[1].text = _loc("weather_wet")
	if _btn_cancel != null: _btn_cancel.text = _loc("menu_cancel")
	if _btn_go != null: _btn_go.text = _loc("launch_go_btn")

func launch_quick_drive() -> void:
	sync_from_profile(); _sel_route_idx = _find_route_idx(DEFAULT_ROUTE_ID)
	_rebuild_zones_for_selected_route(); _launch_driving_scene()

func cleanup() -> void:
	if EventBus != null and EventBus.content_registry_reloaded.is_connected(_on_content_registry_reloaded):
		EventBus.content_registry_reloaded.disconnect(_on_content_registry_reloaded)
	for b: Button in _buttons:
		if b != null and is_instance_valid(b):
			for conn: Dictionary in b.pressed.get_connections(): b.pressed.disconnect(conn["callable"])
	_TopBarScript.clear_tracked_panels(_panels)
	_TopBarScript.clear_tracked_buttons(_buttons)
	_TopBarScript.clear_tracked_atlases(_atlas_textures)
	_zone_btns.clear(); _time_btns.clear(); _weather_btns.clear()
	_routes.clear(); _active_zone_ids.clear(); _active_zone_meta.clear()
	_styles = {}; _zone_styles.clear(); _callbacks.clear()
	_host = null; _modal = null; _card = null
	_lbl_title = null; _lbl_route_k = null; _lbl_route_v = null
	_btn_route_prev = null; _btn_route_next = null
	_lbl_zone = null; _zone_scroll = null; _zone_row = null
	_lbl_time = null; _lbl_weather = null; _btn_cancel = null; _btn_go = null

func _build_compact_zone_styles(src: Dictionary) -> Dictionary:
	var out: Dictionary = {}
	for k: String in ["btn_amber", "btn_amber_hover", "btn_steel", "btn_steel_hover", "btn_steel_pressed"]:
		var sb: StyleBox = src.get(k, null) as StyleBox
		if sb != null:
			var dup: StyleBox = sb.duplicate() as StyleBox
			dup.content_margin_left = 10.0; dup.content_margin_right = 10.0
			out[k] = dup
	return out

func _build_zone_row(parent: VBoxContainer) -> void:
	var row: HBoxContainer = HBoxContainer.new()
	row.add_theme_constant_override("separation", 10)
	row.alignment = BoxContainer.ALIGNMENT_CENTER
	parent.add_child(row)
	_lbl_zone = Label.new()
	_lbl_zone.custom_minimum_size = Vector2(134.0, 0.0)
	GameTheme.style_label(_lbl_zone, 15, GameTheme.COL_TEXT_MUTED, false, true)
	row.add_child(_lbl_zone)
	_zone_scroll = ScrollContainer.new()
	_zone_scroll.name = "ZoneChipsScroll"
	_zone_scroll.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_zone_scroll.custom_minimum_size = Vector2(0.0, 58.0)
	_zone_scroll.vertical_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	_zone_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_AUTO
	_zone_scroll.scroll_deadzone = 8
	_zone_scroll.follow_focus = false
	_zone_scroll.clip_contents = true
	row.add_child(_zone_scroll)
	_zone_row = HBoxContainer.new()
	_zone_row.name = "ZoneChipsRow"
	_zone_row.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_zone_row.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	_zone_row.add_theme_constant_override("separation", 8)
	_zone_scroll.add_child(_zone_row)
	_ensure_zone_buttons(ZONE_IDS.size())

func _ensure_zone_buttons(target_count: int) -> void:
	if _zone_row == null or not is_instance_valid(_zone_row): return
	var want: int = clampi(target_count, 0, MAX_ZONE_CHIPS)
	while _zone_btns.size() < want:
		var idx: int = _zone_btns.size()
		var b: Button = _TopBarScript.make_skin_btn("", "steel", Vector2(96.0, 54.0), 14, false, _buttons, 10.0, 8.0)
		b.mouse_filter = Control.MOUSE_FILTER_PASS
		b.pressed.connect(_on_zone_selected.bind(idx))
		_zone_row.add_child(b); _zone_btns.append(b)

func _add_option_row(parent: VBoxContainer, count: int, cb: Callable) -> Array:
	var row: HBoxContainer = HBoxContainer.new()
	row.add_theme_constant_override("separation", 10)
	row.alignment = BoxContainer.ALIGNMENT_CENTER
	parent.add_child(row)
	var lbl: Label = Label.new()
	lbl.custom_minimum_size = Vector2(134.0, 0.0)
	GameTheme.style_label(lbl, 15, GameTheme.COL_TEXT_MUTED, false, true)
	row.add_child(lbl)
	var btns: Array[Button] = []
	for i: int in range(count):
		var b: Button = _TopBarScript.make_skin_btn("", "steel", Vector2(96.0, 54.0), 16, false, _buttons, 8.0, 8.0)
		b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		b.pressed.connect(cb.bind(i))
		row.add_child(b); btns.append(b)
	return [lbl, btns]


func _on_content_registry_reloaded() -> void:
	if _host == null or _modal == null or not is_instance_valid(_modal): return
	refresh_routes_from_catalog()
	apply_localized_texts()

func _on_cycle_route(step: int) -> void:
	if _routes.size() <= 1: return
	GameTheme.emit_ui_sfx("ui_click")
	_sel_route_idx = posmod(_sel_route_idx + step, _routes.size())
	_rebuild_zones_for_selected_route()
	_refresh_route_label()

func _on_zone_selected(idx: int) -> void:
	GameTheme.emit_ui_sfx("ui_click")
	_sel_zone_idx = clampi(idx, 0, maxi(_active_zone_ids.size() - 1, 0))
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
		if toast_cb is Callable and (toast_cb as Callable).is_valid(): (toast_cb as Callable).call(_loc("soon_tour_desc"), 2.4)
		return
	GameTheme.emit_ui_sfx("ui_confirm")
	_launch_driving_scene()

func _launch_driving_scene() -> void:
	if _launching_scene or _host == null: return
	_launching_scene = true
	var route_id: String = get_selected_route_id()
	var zone_id: String = get_selected_zone_id()
	var launch_cfg: Dictionary = {"route_id": route_id, "zone_id": zone_id, "time_preset": _sel_time_idx, "wet": _sel_wet}
	if ProfileState != null:
		ProfileState.departure_zone_id = zone_id
		ProfileState.departure_time_preset = _sel_time_idx
		ProfileState.departure_weather_wet = _sel_wet
		ProfileState.pending_launch_config = launch_cfg
		ProfileState.save_profile()
	if EventBus != null: EventBus.request_start_driving.emit(launch_cfg)
	var tree: SceneTree = _host.get_tree()
	if tree == null: _launching_scene = false; return
	BootSplash.launch_scene_transition(tree, MAIN_SCENE_PATH, "boot_open_map")

func _rebuild_zones_for_selected_route() -> void:
	var prev_zone: String = get_selected_zone_id() if not _active_zone_ids.is_empty() else ""
	var rid: String = get_selected_route_id()
	_active_zone_meta.clear()
	var picked_ids: Array[String] = []
	var def_spawn: String = ""
	if rid != DEFAULT_ROUTE_ID and DataCatalog != null and DataCatalog.has_method("load_route_detail"):
		var detail: Dictionary = DataCatalog.load_route_detail(rid)
		def_spawn = str(detail.get("default_spawn_zone", "")).strip_edges().to_lower()
		var raw_zones: Variant = detail.get("zones", null)
		if raw_zones is Dictionary:
			var sortable: Array[Dictionary] = []
			for zk: Variant in (raw_zones as Dictionary).keys():
				var zv: Variant = (raw_zones as Dictionary)[zk]
				if zv is Dictionary and bool((zv as Dictionary).get("selectable", false)):
					var zd: Dictionary = zv as Dictionary
					sortable.append({"id": str(zk).strip_edges().to_lower(), "s": float(zd.get("s_start", zd.get("s_m", 0.0))), "meta": zd})
			sortable.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return float(a["s"]) < float(b["s"]))
			for i: int in range(mini(sortable.size(), MAX_ZONE_CHIPS)):
				var entry: Dictionary = sortable[i]
				var zid: String = str(entry["id"])
				picked_ids.append(zid)
				_active_zone_meta[zid] = entry["meta"] as Dictionary
	_active_zone_ids = picked_ids if not picked_ids.is_empty() else ZONE_IDS.duplicate()
	_ensure_zone_buttons(_active_zone_ids.size())
	var new_idx: int = _active_zone_ids.find(prev_zone) if not prev_zone.is_empty() else -1
	if new_idx < 0 and ProfileState != null: new_idx = _active_zone_ids.find(ProfileState.departure_zone_id)
	if new_idx < 0 and not def_spawn.is_empty(): new_idx = _active_zone_ids.find(def_spawn)
	_sel_zone_idx = new_idx if new_idx >= 0 else 0
	if _zone_scroll != null and is_instance_valid(_zone_scroll): _zone_scroll.scroll_horizontal = 0
	_apply_zone_chip_texts_and_visibility()
	_refresh_selection()

func _apply_zone_chip_texts_and_visibility() -> void:
	_ensure_zone_buttons(_active_zone_ids.size())
	var is_en: bool = Localization != null and Localization.get_language() == Localization.LANG_EN
	var scroll_mode: bool = _active_zone_ids.size() >= 5
	if _zone_scroll != null and is_instance_valid(_zone_scroll):
		_zone_scroll.custom_minimum_size = Vector2(0.0, 64.0 if scroll_mode else 58.0)
		if not scroll_mode: _zone_scroll.scroll_horizontal = 0
	for i: int in range(_zone_btns.size()):
		var btn: Button = _zone_btns[i]
		if btn == null or not is_instance_valid(btn): continue
		if i < _active_zone_ids.size():
			btn.visible = true
			btn.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN if scroll_mode else Control.SIZE_EXPAND_FILL
			btn.custom_minimum_size = Vector2(ZONE_SCROLL_CHIP_MIN_W if scroll_mode else 96.0, 54.0)
			btn.clip_text = not scroll_mode
			btn.text_overrun_behavior = TextServer.OVERRUN_NO_TRIMMING if scroll_mode else TextServer.OVERRUN_TRIM_ELLIPSIS
			var zid: String = _active_zone_ids[i]
			if _active_zone_meta.has(zid):
				var meta: Dictionary = _active_zone_meta[zid] as Dictionary
				var prim: String = str(meta.get("label_en" if is_en else "label_vi", "")).strip_edges()
				var sec: String = str(meta.get("label_vi" if is_en else "label_en", "")).strip_edges()
				btn.text = prim if not prim.is_empty() else (sec if not sec.is_empty() else (Localization.get_zone_label(zid) if Localization != null else zid))
			else:
				btn.text = _loc("zone_" + zid)
		else:
			btn.visible = false

func _refresh_selection() -> void:
	_TopBarScript.set_segmented_highlight(_zone_btns, _sel_zone_idx, _zone_styles if not _zone_styles.is_empty() else _styles)
	_TopBarScript.set_segmented_highlight(_time_btns, _sel_time_idx, _styles)
	_TopBarScript.set_segmented_highlight(_weather_btns, 1 if _sel_wet else 0, _styles)

func _refresh_route_label() -> void:
	if _lbl_route_v == null: return
	var rid: String = get_selected_route_id()
	if rid == DEFAULT_ROUTE_ID: _lbl_route_v.text = _loc("launch_route_val"); return
	var r: Dictionary = _routes[clampi(_sel_route_idx, 0, _routes.size() - 1)]
	var dname: String = str(r.get("display_name", rid)).strip_edges()
	var km: float = float(r.get("distance_km", 0.0))
	var dname_low: String = dname.to_lower()
	var has_km: bool = dname_low.ends_with("km)") or dname_low.contains(" km)")
	var txt: String = "%s (%.1f km)" % [dname, km] if (km > 0.0 and not has_km) else dname
	if not _is_route_playable(rid): txt += " [%s]" % _loc("menu_coming_soon")
	_lbl_route_v.text = txt

func _is_route_playable(route_id: String) -> bool:
	if route_id == DEFAULT_ROUTE_ID: return true
	return DataCatalog != null and not DataCatalog.load_route_detail(route_id).is_empty()

func _find_route_idx(route_id: String) -> int:
	for i: int in range(_routes.size()):
		if str(_routes[i].get("id", "")) == route_id: return i
	return 0

func _invoke_cb(key: String) -> void:
	var cb: Variant = _callbacks.get(key, null)
	if cb is Callable and (cb as Callable).is_valid(): (cb as Callable).call()

func _loc(key: String) -> String: return Localization.t(key) if Localization != null else key
