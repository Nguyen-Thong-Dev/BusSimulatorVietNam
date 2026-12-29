class_name HudFullRouteMap
extends Control

# Interactive Full-Screen Route Map Overlay (v0.1.23 - BSVN-0123)
# Direct viewport-centered sculpted card (no CenterContainer trap, never sets self.size),
# batched 3-DC 2D canvas, zone-colored spline, QCVN speed signs, bilingual POIs, live bus arrow,
# pan/pinch/wheel zoom, and tap-to-pin waypoint (no teleport) synced to live 2D Mini-Map.

signal map_visibility_changed(is_open: bool)

const _BatcherScript := preload("res://ui/hud/HudSdfBatcher.gd")
const DEFAULT_ROUTE_JSON_PATH: String = "res://data/routes/rt00_test_corridor.json"
const MIN_ZOOM: float = 0.6
const MAX_ZOOM: float = 4.5
const MOUSE_FINGER_ID: int = -100
const DRAG_THRESHOLD_PX: float = 10.0
const ZONE_ORDER: PackedStringArray = ["yard", "bumps", "mountain", "highway"]
const ZONE_COLORS: Dictionary = {
	"yard": Color(0.24, 0.84, 0.48, 1.0), "bumps": Color(0.96, 0.68, 0.18, 1.0), "mountain": Color(0.95, 0.34, 0.18, 1.0), "highway": Color(0.26, 0.62, 0.98, 1.0),
	"bxmd_moi": Color(0.22, 0.86, 0.52, 1.0), "xa_lo_ha_noi": Color(0.28, 0.66, 0.98, 1.0), "binh_an_fuel": Color(0.98, 0.78, 0.20, 1.0),
	"tan_van": Color(0.96, 0.48, 0.20, 1.0), "cau_dong_nai": Color(0.20, 0.86, 0.92, 1.0), "dong_nai_east": Color(0.68, 0.54, 0.98, 1.0),
}
const POI_COLORS: Dictionary = {"terminal": Color(0.22, 0.86, 0.46, 1.0), "fuel": Color(0.98, 0.80, 0.22, 1.0), "bot": Color(0.28, 0.64, 0.98, 1.0), "pass": Color(0.96, 0.40, 0.20, 1.0), "hazard": Color(0.96, 0.64, 0.16, 1.0)}

var _bus: Node = null
var _bus_phys: Node3D = null
var _st: Dictionary = {"id": "", "name": "", "closed": true, "len_m": 0.0, "bmin": Vector2(-100.0, -100.0), "bmax": Vector2(100.0, 100.0), "center": Vector2.ZERO, "zoom": 1.0, "pan": Vector2.ZERO, "fit": 0.4, "pinch": -1.0, "arm": 0, "clean": false, "woff": Vector2.ZERO}
var _pts: PackedVector2Array = PackedVector2Array()
var _pt_s: PackedFloat32Array = PackedFloat32Array()
var _pt_zones: PackedStringArray = PackedStringArray()
var _zones: Dictionary = {}
var _zone_limits: Dictionary = {}
var _zone_signs: Array[Dictionary] = []
var _pois: Array[Dictionary] = []
var _wp: Dictionary = {"active": false, "world_xz": Vector2.ZERO, "s_m": 0.0, "distance_m": 0.0, "label": "", "zone_id": "", "poi_idx": -1}
var _pointers: Dictionary = {}
var _batcher: _BatcherScript = _BatcherScript.new()
var _card: PanelContainer = null
var _map_canvas: Control = null
var _ui: Dictionary = {}
var _sb: Dictionary = {}
var _buttons: Array[Button] = []
var _panels: Array[PanelContainer] = []
var _atlases: Array[AtlasTexture] = []

func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS; set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT); mouse_filter = Control.MOUSE_FILTER_STOP; visible = false
	_ui["f_disp"] = GameTheme.get_font_display_bold(); _ui["f_body"] = GameTheme.get_font_body_semibold(); _init_styles(); _build_ui(); _wire_signals(true)
	if _pts.is_empty(): load_route(str(_st["id"]))
	apply_translations(); _apply_layout(get_viewport_rect().size)
func _exit_tree() -> void: cleanup()
func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_SIZE_CHANGED and not bool(_st["clean"]): _apply_layout(get_viewport_rect().size)
func _input(event: InputEvent) -> void:
	if visible and event is InputEventKey:
		var kev: InputEventKey = event as InputEventKey
		if kev.pressed and not kev.echo and (kev.keycode == KEY_ESCAPE or kev.keycode == KEY_M):
			close_map(); get_viewport().set_input_as_handled()
func cleanup() -> void:
	if bool(_st["clean"]): return
	_st["clean"] = true; _st["arm"] = int(_st["arm"]) + 1; _st["woff"] = Vector2.ZERO
	if visible:
		visible = false
		if is_inside_tree() and get_tree() != null: get_tree().paused = false
	_wire_signals(false)
	if _map_canvas != null and is_instance_valid(_map_canvas):
		for pair: Array in [[_map_canvas.draw, _on_map_canvas_draw], [_map_canvas.gui_input, _on_map_canvas_gui_input], [_map_canvas.resized, _on_map_canvas_resized]]:
			if (pair[0] as Signal).is_connected(pair[1] as Callable): (pair[0] as Signal).disconnect(pair[1] as Callable)
	for b: Button in _buttons:
		if b != null and is_instance_valid(b):
			for c: Dictionary in b.pressed.get_connections(): b.pressed.disconnect(c["callable"])
			b.icon = null
			for k: String in ["normal", "hover", "pressed", "disabled"]: b.remove_theme_stylebox_override(k)
	for p: PanelContainer in _panels:
		if p != null and is_instance_valid(p): p.remove_theme_stylebox_override("panel")
	if _batcher != null: _batcher.cleanup(); _batcher = null
	for arr: Array in [_buttons, _panels, _atlases, _zone_signs, _pois]: arr.clear()
	for dct: Dictionary in [_sb, _ui, _pointers, _zones, _zone_limits]: dct.clear()
	_pts.clear(); _pt_s.clear(); _pt_zones.clear(); _bus = null; _bus_phys = null; _card = null; _map_canvas = null
func bind_context(bus_ctrl: Node, route_id: String = "") -> void:
	_bus = bus_ctrl; _bus_phys = null
	if _bus != null and is_instance_valid(_bus):
		var phys: Variant = _bus.call("get_physics") if _bus.has_method("get_physics") else _bus
		if phys is Node3D and is_instance_valid(phys): _bus_phys = phys as Node3D
	var cid: String = route_id.strip_edges()
	if not cid.is_empty() or _pts.is_empty(): load_route(cid)
	else: _refresh_status_and_legend(); _queue_canvas_redraw()
func load_route(route_id: String) -> void:
	var req_id: String = route_id.strip_edges()
	if req_id.is_empty() and ProfileState != null and ProfileState.pending_launch_config is Dictionary:
		req_id = str(ProfileState.pending_launch_config.get("route_id", "")).strip_edges()
	var prev_id: String = str(_st["id"]); var root: Dictionary = _resolve_route_dict(req_id)
	_pts.clear(); _pt_s.clear(); _pt_zones.clear(); _zones.clear(); _zone_limits.clear(); _zone_signs.clear(); _pois.clear()
	for zk: Variant in GameConstants.ZONE_SPEED_LIMITS_KMH.keys(): _zone_limits[str(zk)] = float(GameConstants.ZONE_SPEED_LIMITS_KMH[zk])
	if root.is_empty():
		_st["id"] = req_id if not req_id.is_empty() else "rt00_test_corridor"; _st["name"] = _st["id"]; apply_translations(); return
	_st["id"] = str(root.get("id", req_id if not req_id.is_empty() else "rt00_test_corridor")).strip_edges()
	_st["name"] = str(root.get("display_name", _st["id"])).strip_edges()
	_st["closed"] = bool(root.get("is_closed_loop", true)); _st["len_m"] = float(root.get("total_length_m", 0.0))
	if root.get("zones", null) is Dictionary:
		var rz: Dictionary = root["zones"] as Dictionary
		for zv: Variant in rz.keys():
			if not (rz[zv] is Dictionary): continue
			var zid: String = str(zv).strip_edges().to_lower(); var zd: Dictionary = rz[zv] as Dictionary
			var lim: float = float(zd.get("speed_limit_kmh", _zone_limits.get(zid, 50.0))); _zone_limits[zid] = lim
			_zones[zid] = {"id": zid, "label_vi": str(zd.get("label_vi", "")), "label_en": str(zd.get("label_en", "")), "s_m": float(zd.get("s_m", zd.get("s_start", 0.0))), "s_start": float(zd.get("s_start", 0.0)), "s_end": float(zd.get("s_end", 0.0)), "speed_limit_kmh": lim}
	var bmin: Vector2 = Vector2(INF, INF); var bmax: Vector2 = Vector2(-INF, -INF)
	if root.get("control_points", null) is Array and (root["control_points"] as Array).size() >= 2:
		var cps: Array = root["control_points"] as Array; var n: int = cps.size()
		var step: int = maxi(1, int(floor(float(n) / 190.0))); var cum_s: float = 0.0; var prev_p: Vector2 = Vector2.ZERO; var has_p: bool = false
		for i: int in range(n):
			if not (cps[i] is Dictionary): continue
			var d: Dictionary = cps[i] as Dictionary; var p: Vector2 = Vector2(float(d.get("x", 0.0)), float(d.get("z", 0.0)))
			if has_p: cum_s += prev_p.distance_to(p)
			prev_p = p; has_p = true
			if (i % step == 0) or (i == n - 1 and not bool(_st["closed"])):
				var zid: String = str(d.get("zone", d.get("zone_id", ""))).strip_edges().to_lower()
				_pts.append(p); _pt_s.append(cum_s); _pt_zones.append(_deduce_zone_for_s(cum_s) if zid.is_empty() else zid); bmin = bmin.min(p); bmax = bmax.max(p)
		if float(_st["len_m"]) <= 0.1:
			_st["len_m"] = cum_s + (_pts[_pts.size() - 1].distance_to(_pts[0]) if (bool(_st["closed"]) and _pts.size() >= 2) else 0.0)
	if root.get("pois", null) is Array:
		for pv: Variant in (root["pois"] as Array):
			if not (pv is Dictionary): continue
			var pd: Dictionary = pv as Dictionary; var sm: float = float(pd.get("s_m", 0.0))
			var xz: Vector2 = Vector2(float(pd.get("x", 0.0)), float(pd.get("z", 0.0))) if (pd.has("x") and pd.has("z")) else _sample_world_at_s(sm)
			_pois.append({"id": str(pd.get("id", "poi")), "kind": str(pd.get("kind", "terminal")).strip_edges().to_lower(), "label_vi": str(pd.get("label_vi", "")), "label_en": str(pd.get("label_en", "")), "s_m": sm, "x": xz.x, "z": xz.y, "zone_id": str(pd.get("zone_id", _deduce_zone_for_s(sm))).strip_edges().to_lower()})
			bmin = bmin.min(xz); bmax = bmax.max(xz)
	if _pois.is_empty() and not _zones.is_empty(): _synthesize_pois_from_zones()
	if bmin.x < INF: _st["bmin"] = bmin; _st["bmax"] = bmax
	_st["center"] = ((_st["bmin"] as Vector2) + (_st["bmax"] as Vector2)) * 0.5; _build_zone_signs()
	if not prev_id.is_empty() and prev_id != str(_st["id"]) and bool(_wp["active"]): clear_waypoint()
	fit_full_route(); apply_translations()

# --- Public Control, Camera & Waypoint APIs ---
func is_open() -> bool: return visible
func get_zoom() -> float: return float(_st["zoom"])
func get_pan_offset() -> Vector2: return _st["pan"] as Vector2
func has_waypoint() -> bool: return bool(_wp["active"])
func get_poi_count() -> int: return _pois.size()
func set_world_origin_offset(offset: Vector3) -> void:
	var nw: Vector2 = Vector2(offset.x, offset.z) if offset.is_finite() else Vector2.ZERO
	var prev: Vector2 = _st.get("woff", Vector2.ZERO) as Vector2; _st["woff"] = nw
	if visible and not nw.is_equal_approx(prev): _refresh_status_and_legend(); _queue_canvas_redraw()
func toggle_map() -> void:
	if visible: close_map()
	else: open_map()
func get_card_rect() -> Rect2: return (_card.get_global_rect() if _card.is_inside_tree() else Rect2(_card.position, _card.size)) if (_card != null and is_instance_valid(_card)) else Rect2()
func get_canvas_rect() -> Rect2: return (_map_canvas.get_global_rect() if _map_canvas.is_inside_tree() else Rect2(_map_canvas.position, _map_canvas.size)) if (_map_canvas != null and is_instance_valid(_map_canvas)) else Rect2()
func get_waypoint_info() -> Dictionary: return {"active": bool(_wp["active"]), "world_xz": _wp["world_xz"] as Vector2, "s_m": float(_wp["s_m"]), "distance_m": float(_wp["distance_m"]), "label": str(_wp["label"]), "zone_id": str(_wp["zone_id"])}
func pan_by_screen_delta(delta: Vector2) -> void: _st["pan"] = _clamp_pan((_st["pan"] as Vector2) + delta); _queue_canvas_redraw()
func fit_full_route() -> void: _recompute_base_fit_scale(); _st["zoom"] = 1.0; _st["pan"] = Vector2.ZERO; _queue_canvas_redraw()
func pin_waypoint_at_screen_pos(canvas_local_pos: Vector2) -> bool: _recompute_base_fit_scale(); return pin_waypoint_at_world(_canvas_to_world(canvas_local_pos))
func open_map(emit_bus: bool = true) -> void:
	if visible: return
	if _pts.is_empty(): load_route(str(_st["id"]))
	_st["arm"] = int(_st["arm"]) + 1; var seq: int = int(_st["arm"]); _pointers.clear(); _st["pinch"] = -1.0
	_set_buttons_mouse_filter(Control.MOUSE_FILTER_IGNORE); visible = true
	_apply_layout(get_viewport_rect().size); _refresh_status_and_legend(); apply_translations()
	if get_viewport() != null: get_viewport().gui_release_focus()
	if is_inside_tree() and get_tree() != null: get_tree().paused = true
	GameTheme.emit_ui_sfx("ui_click"); map_visibility_changed.emit(true)
	if emit_bus and EventBus != null and EventBus.has_signal("full_route_map_toggled"): EventBus.full_route_map_toggled.emit(true)
	_queue_canvas_redraw(); call_deferred("_arm_buttons", seq)
func close_map(emit_bus: bool = true) -> void:
	if not visible: return
	_st["arm"] = int(_st["arm"]) + 1; _pointers.clear(); _st["pinch"] = -1.0
	visible = false; _set_buttons_mouse_filter(Control.MOUSE_FILTER_IGNORE)
	if is_inside_tree() and get_tree() != null: get_tree().paused = false
	GameTheme.emit_ui_sfx("ui_back"); map_visibility_changed.emit(false)
	if emit_bus and EventBus != null and EventBus.has_signal("full_route_map_toggled"): EventBus.full_route_map_toggled.emit(false)
func set_zoom(z: float) -> void:
	var old_z: float = float(_st["zoom"]); var new_z: float = clampf(z, MIN_ZOOM, MAX_ZOOM)
	if absf(new_z - old_z) < 0.0001: return
	_st["zoom"] = new_z; _st["pan"] = _clamp_pan((_st["pan"] as Vector2) * (new_z / maxf(old_z, 0.01))); _queue_canvas_redraw()
func center_on_bus() -> void:
	_recompute_base_fit_scale(); _st["pan"] = _clamp_pan(((_st["center"] as Vector2) - _get_bus_world_xz()) * (float(_st["fit"]) * float(_st["zoom"])))
	_refresh_status_and_legend(); _queue_canvas_redraw()
func pin_waypoint_at_world(world_xz: Vector2) -> bool:
	if _pts.size() < 2: return false
	var snap: Dictionary = _project_world_to_spline(world_xz); var sxz: Vector2 = snap["world_xz"] as Vector2
	var poi_idx: int = -1; var best_d: float = 95.0
	for i: int in range(_pois.size()):
		var d: float = sxz.distance_to(Vector2(float(_pois[i]["x"]), float(_pois[i]["z"])))
		if d < best_d: best_d = d; poi_idx = i
	_wp = {"active": true, "world_xz": sxz, "s_m": float(snap["s_m"]), "distance_m": 0.0, "label": "", "zone_id": str(snap["zone_id"]), "poi_idx": poi_idx}
	_wp["label"] = _resolve_waypoint_label(); _wp["distance_m"] = _compute_route_distance_m(float(_project_world_to_spline(_get_bus_world_xz())["s_m"]), float(_wp["s_m"]))
	_refresh_status_and_legend(); GameTheme.emit_ui_sfx("ui_confirm")
	if EventBus != null and EventBus.has_signal("route_waypoint_changed"): EventBus.route_waypoint_changed.emit(true, sxz, float(_wp["distance_m"]), str(_wp["label"]))
	_queue_canvas_redraw(); return true
func clear_waypoint() -> void:
	var was: bool = bool(_wp["active"])
	_wp = {"active": false, "world_xz": Vector2.ZERO, "s_m": 0.0, "distance_m": 0.0, "label": "", "zone_id": "", "poi_idx": -1}
	_refresh_status_and_legend()
	if was: GameTheme.emit_ui_sfx("ui_click")
	if EventBus != null and EventBus.has_signal("route_waypoint_changed"): EventBus.route_waypoint_changed.emit(false, Vector2.ZERO, 0.0, "")
	_queue_canvas_redraw()
func apply_translations() -> void:
	for kv: Array in [["title", _loc("map_title")], ["route", str(_st["name"])], ["hint", _loc("map_hint")], ["btn_center", _loc("map_btn_center")], ["btn_fit", _loc("map_btn_fit")], ["btn_clear", _loc("map_btn_clear_pin")], ["btn_close", _loc("menu_close")]]:
		_set_txt(str(kv[0]), str(kv[1]))
	if bool(_wp["active"]): _wp["label"] = _resolve_waypoint_label()
	_refresh_status_and_legend(); _queue_canvas_redraw()

# --- Direct Viewport-Centered Sculpted UI (No CenterContainer) ---
func _init_styles() -> void:
	_sb = {"card": GameTheme.make_skin_panel("matte", 18.0, 14.0), "inset": GameTheme.make_skin_panel("inset", 6.0, 6.0), "pill": GameTheme.make_panel_box(Color(0.11, 0.13, 0.16, 0.94), Color(0.95, 0.56, 0.10, 0.65), 8, 1, 12.0, 4.0, 0)}
	for v: Array in [["steel", 12.0], ["amber", 12.0], ["emerald", 14.0], ["crimson", 6.0]]:
		_sb[str(v[0])] = GameTheme.make_skin_button(str(v[0]), float(v[1]), 6.0); _sb[str(v[0]) + "_hl"] = GameTheme.make_skin_button(str(v[0]) + "_hover", float(v[1]), 6.0)
func _build_ui() -> void:
	var bg: ColorRect = ColorRect.new(); bg.name = "Backdrop"; bg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT); bg.color = Color(0.02, 0.025, 0.04, 0.78); bg.mouse_filter = Control.MOUSE_FILTER_STOP; add_child(bg)
	_card = PanelContainer.new(); _card.name = "RouteMapCard"; _card.mouse_filter = Control.MOUSE_FILTER_STOP; _card.add_theme_stylebox_override("panel", _sb["card"] as StyleBox); _panels.append(_card); add_child(_card)
	var root_v: VBoxContainer = VBoxContainer.new(); root_v.add_theme_constant_override("separation", 8); _card.add_child(root_v)
	var hdr: HBoxContainer = HBoxContainer.new(); hdr.custom_minimum_size = Vector2(0.0, 48.0); hdr.add_theme_constant_override("separation", 10); hdr.alignment = BoxContainer.ALIGNMENT_CENTER; root_v.add_child(hdr)
	_ui["title"] = _make_lbl(hdr, "MapTitleLabel", 19, GameTheme.COL_TEXT_AMBER, true, true)
	var lr: Label = _make_lbl(hdr, "MapRouteNameLabel", 14, GameTheme.COL_TEXT_PRIMARY, false, true, true); lr.custom_minimum_size = Vector2(80.0, 0.0); _ui["route"] = lr
	var pill: PanelContainer = PanelContainer.new(); pill.name = "SpeedLegendPill"; pill.add_theme_stylebox_override("panel", _sb["pill"] as StyleBox); _panels.append(pill); hdr.add_child(pill)
	_ui["legend"] = _make_lbl(pill, "SpeedLegendLabel", 13, GameTheme.COL_AMBER_BRIGHT, true, true)
	var bx: Button = _make_btn("", "crimson", Vector2(48.0, 48.0), 18, true, close_map); bx.name = "CloseRouteMapButton"
	var at_x: AtlasTexture = GameTheme.make_icon_atlas_texture("exit_x")
	if at_x != null: _atlases.append(at_x); bx.icon = at_x; bx.expand_icon = true; bx.icon_alignment = HORIZONTAL_ALIGNMENT_CENTER; bx.add_theme_constant_override("icon_max_width", 22)
	else: bx.text = "X"
	hdr.add_child(bx)
	var div: ColorRect = ColorRect.new(); div.custom_minimum_size = Vector2(0.0, 2.0); div.color = Color(0.95, 0.56, 0.10, 0.72); div.mouse_filter = Control.MOUSE_FILTER_IGNORE; root_v.add_child(div)
	var mf: PanelContainer = PanelContainer.new(); mf.name = "MapCanvasFrame"; mf.size_flags_horizontal = Control.SIZE_EXPAND_FILL; mf.size_flags_vertical = Control.SIZE_EXPAND_FILL
	mf.add_theme_stylebox_override("panel", _sb["inset"] as StyleBox); _panels.append(mf); root_v.add_child(mf)
	_map_canvas = Control.new(); _map_canvas.name = "MapCanvas"; _map_canvas.clip_contents = true; _map_canvas.mouse_filter = Control.MOUSE_FILTER_STOP; _map_canvas.size_flags_horizontal = Control.SIZE_EXPAND_FILL; _map_canvas.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_map_canvas.draw.connect(_on_map_canvas_draw); _map_canvas.gui_input.connect(_on_map_canvas_gui_input); _map_canvas.resized.connect(_on_map_canvas_resized); mf.add_child(_map_canvas)
	for zs: Array in [["zoom_in", "MapZoomInButton", "+", 1.25], ["zoom_out", "MapZoomOutButton", "-", 0.8]]:
		var zb: Button = _make_btn(str(zs[2]), "steel", Vector2(44.0, 44.0), 22, true, _on_zoom_step.bind(float(zs[3])))
		zb.name = str(zs[1]); zb.size = Vector2(44.0, 44.0); _map_canvas.add_child(zb); _ui[str(zs[0])] = zb
	var ftr: HBoxContainer = HBoxContainer.new(); ftr.custom_minimum_size = Vector2(0.0, 52.0); ftr.add_theme_constant_override("separation", 8); ftr.alignment = BoxContainer.ALIGNMENT_CENTER; root_v.add_child(ftr)
	var fl: VBoxContainer = VBoxContainer.new(); fl.size_flags_horizontal = Control.SIZE_EXPAND_FILL; fl.custom_minimum_size = Vector2(120.0, 0.0); fl.alignment = BoxContainer.ALIGNMENT_CENTER; fl.add_theme_constant_override("separation", 2); ftr.add_child(fl)
	_ui["waypoint"] = _make_lbl(fl, "MapWaypointStatusLabel", 14, GameTheme.COL_TEXT_PRIMARY, false, true, true)
	_ui["hint"] = _make_lbl(fl, "MapHintLabel", 12, GameTheme.COL_TEXT_MUTED, false, false, true)
	for bs: Array in [["btn_center", "MapCenterBusButton", "amber", 102.0, _on_action_btn.bind("center")], ["btn_fit", "MapFitRouteButton", "steel", 102.0, _on_action_btn.bind("fit")], ["btn_clear", "MapClearPinButton", "steel", 96.0, clear_waypoint], ["btn_close", "MapFooterCloseButton", "emerald", 90.0, close_map]]:
		var btn: Button = _make_btn("", str(bs[2]), Vector2(float(bs[3]), 46.0), 14, true, bs[4] as Callable); btn.name = str(bs[1]); ftr.add_child(btn); _ui[str(bs[0])] = btn
func _apply_layout(vp_raw: Vector2) -> void:
	if _card == null or not is_instance_valid(_card): return
	var vp: Vector2 = vp_raw if (vp_raw.x > 1.0 and vp_raw.y > 1.0) else Vector2(1280.0, 720.0)
	var csz: Vector2 = Vector2(floor(clampf(minf(vp.x * 0.92, 1140.0), minf(520.0, vp.x - 16.0), vp.x - 16.0)), floor(clampf(minf(vp.y * 0.88, 640.0), minf(400.0, vp.y - 16.0), vp.y - 16.0)))
	_card.custom_minimum_size = csz; _card.size = csz; _card.position = ((vp - csz) * 0.5).floor()
	_layout_zoom_buttons(); _recompute_base_fit_scale(); _queue_canvas_redraw()
func _layout_zoom_buttons() -> void:
	if _map_canvas == null: return
	var cs: Vector2 = _map_canvas.size; var bi: Button = _ui.get("zoom_in") as Button; var bo: Button = _ui.get("zoom_out") as Button
	if cs.x > 64.0 and cs.y > 110.0 and bi != null and bo != null: bi.position = Vector2(cs.x - 56.0, cs.y - 104.0); bo.position = Vector2(cs.x - 56.0, cs.y - 54.0)

# --- Route Spline Math, Projection & POI Synthesis ---
func _resolve_route_dict(cid: String) -> Dictionary:
	if not cid.is_empty() and DataCatalog != null and DataCatalog.has_method("load_route_detail"):
		var dv: Variant = DataCatalog.call("load_route_detail", cid)
		if dv is Dictionary and not (dv as Dictionary).is_empty(): return dv as Dictionary
	var path: String = ""
	if not cid.is_empty() and DataCatalog != null and DataCatalog.has_method("get_route_by_id"):
		var rm: Variant = DataCatalog.call("get_route_by_id", cid)
		if rm is Dictionary: path = str((rm as Dictionary).get("detail_path", "")).strip_edges()
	if path.is_empty() or not FileAccess.file_exists(path):
		var p_man: String = "res://data/routes/%s/route_manifest.json" % cid; var p_flat: String = "res://data/routes/%s.json" % cid
		if not cid.is_empty() and FileAccess.file_exists(p_man): path = p_man
		elif not cid.is_empty() and FileAccess.file_exists(p_flat): path = p_flat
		else: path = DEFAULT_ROUTE_JSON_PATH
	var f: FileAccess = FileAccess.open(path, FileAccess.READ) if FileAccess.file_exists(path) else null
	if f == null: return {}
	var parsed: Variant = JSON.parse_string(f.get_as_text()); f.close()
	return parsed as Dictionary if parsed is Dictionary else {}
func _synthesize_pois_from_zones() -> void:
	for zid: String in _ordered_zone_ids():
		var zd: Dictionary = _zones[zid] as Dictionary; var sm: float = float(zd.get("s_m", zd.get("s_start", 0.0))); var p: Vector2 = _sample_world_at_s(sm)
		var kind: String = "hazard" if zid == "bumps" else ("pass" if zid == "mountain" else ("bot" if zid == "highway" else "terminal"))
		var le: String = str(zd.get("label_en", "")).strip_edges(); var lv: String = str(zd.get("label_vi", "")).strip_edges()
		if le.is_empty(): le = _loc("map_poi_" + kind)
		_pois.append({"id": "poi_zone_" + zid, "kind": kind, "label_vi": le if lv.is_empty() else lv, "label_en": le, "s_m": sm, "x": p.x, "z": p.y, "zone_id": zid})
func _build_zone_signs() -> void:
	_zone_signs.clear()
	if _pts.size() < 2: return
	for zid: String in _ordered_zone_ids():
		var zd: Dictionary = _zones[zid] as Dictionary; var s0: float = float(zd.get("s_start", 0.0)); var s1: float = float(zd.get("s_end", s0))
		var mid: float = (s0 + s1) * 0.5 if s1 > s0 + 1.0 else float(zd.get("s_m", s0))
		for pd: Dictionary in _pois:
			if absf(mid - float(pd["s_m"])) < 130.0 and s1 > s0 + 260.0: mid = s0 + (s1 - s0) * 0.28; break
		var xz: Vector2 = _sample_world_at_s(mid); var t: Vector2 = (_sample_world_at_s(mid + 20.0) - xz).normalized()
		_zone_signs.append({"zone_id": zid, "world_xz": xz, "normal": Vector2(-t.y, t.x) if t.length_squared() > 0.01 else Vector2(0.0, -1.0), "limit_kmh": float(zd.get("speed_limit_kmh", _zone_limits.get(zid, 50.0)))})
func _ordered_zone_ids() -> Array[String]:
	var out: Array[String] = []; var extra: Array[String] = []
	for k: String in ZONE_ORDER:
		if _zones.has(k): out.append(k)
	for kv: Variant in _zones.keys():
		if not (str(kv) in out): extra.append(str(kv))
	extra.sort_custom(func(a: String, b: String) -> bool:
		var da: Dictionary = _zones.get(a, {}) as Dictionary; var db: Dictionary = _zones.get(b, {}) as Dictionary
		return float(da.get("s_start", da.get("s_m", 0.0))) < float(db.get("s_start", db.get("s_m", 0.0))))
	out.append_array(extra); return out
func _deduce_zone_for_s(s_m: float) -> String:
	var ordered: Array[String] = _ordered_zone_ids()
	for zid: String in ordered:
		var zd: Dictionary = _zones[zid] as Dictionary
		if s_m >= float(zd.get("s_start", 0.0)) and s_m <= float(zd.get("s_end", 0.0)): return zid
	return ordered[0] if not ordered.is_empty() else "yard"
func _sample_world_at_s(target_s: float) -> Vector2:
	var n: int = _pts.size(); var tot: float = float(_st["len_m"]); var cl: bool = bool(_st["closed"])
	if n <= 1: return _pts[0] if n == 1 else Vector2.ZERO
	var sq: float = fposmod(target_s, tot) if (cl and tot > 1.0) else clampf(target_s, 0.0, _pt_s[n - 1])
	for i: int in range(n - 1):
		if sq >= _pt_s[i] and sq <= _pt_s[i + 1]: return _pts[i].lerp(_pts[i + 1], clampf((sq - _pt_s[i]) / maxf(_pt_s[i + 1] - _pt_s[i], 0.001), 0.0, 1.0))
	return _pts[n - 1].lerp(_pts[0], clampf((sq - _pt_s[n - 1]) / maxf(tot - _pt_s[n - 1], 0.001), 0.0, 1.0)) if (cl and sq >= _pt_s[n - 1] and tot > _pt_s[n - 1] + 0.001) else _pts[n - 1]
func _project_world_to_spline(world_xz: Vector2) -> Dictionary:
	var n: int = _pts.size(); var tot: float = float(_st["len_m"]); var cl: bool = bool(_st["closed"])
	if n <= 1: return {"world_xz": _pts[0] if n == 1 else world_xz, "s_m": _pt_s[0] if n == 1 else 0.0, "zone_id": _pt_zones[0] if n == 1 else "yard"}
	var best_sq: float = INF; var bpt: Vector2 = _pts[0]; var bs: float = _pt_s[0]; var bz: String = _pt_zones[0]
	for i: int in range(n if cl else (n - 1)):
		var j: int = (i + 1) % n; var a: Vector2 = _pts[i]; var ab: Vector2 = _pts[j] - a; var lsq: float = ab.length_squared()
		var t: float = clampf((world_xz - a).dot(ab) / lsq, 0.0, 1.0) if lsq > 0.0001 else 0.0
		var proj: Vector2 = a + ab * t; var dsq: float = proj.distance_squared_to(world_xz)
		if dsq < best_sq:
			best_sq = dsq; bpt = proj; bz = _pt_zones[i]
			var s_end: float = tot if (j == 0 and cl and tot > _pt_s[i]) else _pt_s[j]
			bs = fposmod(lerpf(_pt_s[i], s_end, t), tot) if (cl and tot > 1.0) else lerpf(_pt_s[i], s_end, t)
	return {"world_xz": bpt, "s_m": bs, "zone_id": bz}
func _compute_route_distance_m(from_s: float, to_s: float) -> float:
	var tot: float = float(_st["len_m"])
	return minf(fposmod(to_s - from_s, tot), tot - fposmod(to_s - from_s, tot)) if (bool(_st["closed"]) and tot > 1.0) else absf(to_s - from_s)
func _get_bus_world_xz() -> Vector2: return (Vector2(_bus_phys.global_position.x, _bus_phys.global_position.z) + (_st.get("woff", Vector2.ZERO) as Vector2)) if (_bus_phys != null and is_instance_valid(_bus_phys)) else (_pts[0] if not _pts.is_empty() else Vector2.ZERO)
func _get_bus_heading_xz() -> Vector2:
	if _bus_phys != null and is_instance_valid(_bus_phys):
		var f2: Vector2 = Vector2(-_bus_phys.global_transform.basis.z.x, -_bus_phys.global_transform.basis.z.z)
		if f2.length_squared() > 0.0001: return f2.normalized()
	return Vector2(0.0, -1.0)
func _get_canvas_size() -> Vector2: return _map_canvas.size if (_map_canvas != null and is_instance_valid(_map_canvas) and _map_canvas.size.x > 10.0 and _map_canvas.size.y > 10.0) else Vector2(1060.0, 480.0)
func _recompute_base_fit_scale() -> void:
	var cs: Vector2 = _get_canvas_size(); var span: Vector2 = ((_st["bmax"] as Vector2) - (_st["bmin"] as Vector2)).max(Vector2(50.0, 50.0))
	_st["fit"] = minf(maxf(cs.x - 136.0, 64.0) / span.x, maxf(cs.y - 116.0, 64.0) / span.y)
func _clamp_pan(p: Vector2) -> Vector2:
	var cs: Vector2 = _get_canvas_size(); var lim: Vector2 = ((_st["bmax"] as Vector2) - (_st["bmin"] as Vector2)).max(Vector2(50.0, 50.0)) * (0.65 * float(_st["fit"]) * float(_st["zoom"])) + cs * 0.35
	return Vector2(clampf(p.x, -lim.x, lim.x), clampf(p.y, -lim.y, lim.y))
func _world_to_canvas(w: Vector2) -> Vector2: return _get_canvas_size() * 0.5 + (w - (_st["center"] as Vector2)) * (float(_st["fit"]) * float(_st["zoom"])) + (_st["pan"] as Vector2)
func _canvas_to_world(c: Vector2) -> Vector2: return (_st["center"] as Vector2) + (c - _get_canvas_size() * 0.5 - (_st["pan"] as Vector2)) / maxf(float(_st["fit"]) * float(_st["zoom"]), 0.0001)

# --- Batched 3-DC Map Canvas Renderer (1 Triangle Array + 2 Font Passes) ---
func _on_map_canvas_draw() -> void:
	if _map_canvas == null or _batcher == null: return
	var cs: Vector2 = _map_canvas.size
	if cs.x <= 8.0 or cs.y <= 8.0: return
	_recompute_base_fit_scale()
	var f_disp: Font = (_ui.get("f_disp") as Font) if (_ui.get("f_disp") is Font) else get_theme_default_font()
	var f_body: Font = (_ui.get("f_body") as Font) if (_ui.get("f_body") is Font) else get_theme_default_font()
	var b: _BatcherScript = _batcher; b.begin_static()
	b.push_quad(Vector2.ZERO, Vector2(cs.x, 0.0), cs, Vector2(0.0, cs.y), Color(0.055, 0.064, 0.080, 1.0))
	var zoom: float = float(_st["zoom"]); var eff: float = float(_st["fit"]) * zoom; var gs: float = 250.0 if eff < 0.35 else (100.0 if eff < 0.90 else 50.0)
	var w_tl: Vector2 = _canvas_to_world(Vector2.ZERO); var w_br: Vector2 = _canvas_to_world(cs); var gc: Color = Color(0.34, 0.40, 0.48, 0.16)
	var gx: float = floor(w_tl.x / gs) * gs; var gz: float = floor(w_tl.y / gs) * gs
	while gx <= w_br.x: var sx: float = _world_to_canvas(Vector2(gx, 0.0)).x; b.push_seg(Vector2(sx, 0.0), Vector2(sx, cs.y), 1.0, gc); gx += gs
	while gz <= w_br.y: var sy: float = _world_to_canvas(Vector2(0.0, gz)).y; b.push_seg(Vector2(0.0, sy), Vector2(cs.x, sy), 1.0, gc); gz += gs
	var n: int = _pts.size()
	if n >= 2:
		var segs: int = n if bool(_st["closed"]) else (n - 1); var szm: float = sqrt(zoom)
		for i: int in range(segs): b.push_seg(_world_to_canvas(_pts[i]), _world_to_canvas(_pts[(i + 1) % n]), clampf(9.2 * szm, 7.0, 17.0), Color(0.02, 0.025, 0.035, 0.95))
		for i: int in range(segs): b.push_seg(_world_to_canvas(_pts[i]), _world_to_canvas(_pts[(i + 1) % n]), clampf(4.4 * szm, 3.2, 8.6), ZONE_COLORS.get(_pt_zones[i], Color(0.84, 0.86, 0.90, 1.0)) as Color)
	var sign_draws: Array[Dictionary] = []; var label_draws: Array[Dictionary] = []
	for sd: Dictionary in _zone_signs:
		var sc: Vector2 = _world_to_canvas(sd["world_xz"] as Vector2) + (sd["normal"] as Vector2) * 20.0
		b.push_disc(sc + Vector2(0.0, 1.5), 15.0, 16, Color(0.0, 0.0, 0.0, 0.42)); b.push_disc(sc, 14.2, 16, Color(0.98, 0.98, 0.99, 1.0)); b.push_disc(sc, 13.0, 16, Color(0.84, 0.12, 0.14, 1.0)); b.push_disc(sc, 9.8, 16, Color(0.98, 0.98, 0.99, 1.0))
		sign_draws.append({"pos": sc, "txt": str(_display_speed_limit(float(sd["limit_kmh"])))})
	var max_lbl_w: float = minf(248.0, maxf(120.0, cs.x - 12.0))
	for pd: Dictionary in _pois:
		var pc: Vector2 = _world_to_canvas(Vector2(float(pd["x"]), float(pd["z"]))); var pcol: Color = POI_COLORS.get(str(pd["kind"]), GameTheme.COL_AMBER_BRIGHT) as Color
		b.push_disc(pc, 11.0, 12, Color(pcol.r, pcol.g, pcol.b, 0.28)); b.push_disc(pc, 7.2, 12, Color(0.98, 0.99, 1.0, 1.0)); b.push_disc(pc, 5.2, 12, pcol)
		var ltxt: String = _poi_label(pd); var lsw: float = f_body.get_string_size(ltxt, HORIZONTAL_ALIGNMENT_LEFT, -1, 11).x; var tw: float = clampf(lsw + 14.0, 44.0, max_lbl_w)
		var bx: float = clampf(pc.x - tw * 0.5, 6.0, maxf(6.0, cs.x - tw - 6.0)); var by: float = clampf(pc.y - 28.0, 6.0, maxf(6.0, cs.y - 24.0))
		var box: Rect2 = Rect2(bx, by, tw, 18.0)
		b.push_quad(box.position, Vector2(box.end.x, box.position.y), box.end, Vector2(box.position.x, box.end.y), Color(0.06, 0.075, 0.10, 0.86)); label_draws.append({"box": box, "txt": ltxt, "col": Color(0.96, 0.97, 0.99, 1.0), "sw": lsw})
	if bool(_wp["active"]):
		var wc: Vector2 = _world_to_canvas(_wp["world_xz"] as Vector2)
		b.push_disc(wc, 18.0, 18, Color(0.18, 0.94, 0.72, 0.24)); b.push_arc(wc, 14.5, 0.0, TAU, 18, 2.0, Color(0.32, 0.96, 0.80, 0.90))
		for dm: Array in [[10.2, Color(0.98, 0.99, 1.0, 1.0)], [7.8, GameTheme.COL_AMBER_BRIGHT], [4.0, Color(0.18, 0.92, 0.68, 1.0)]]:
			var dr: float = float(dm[0]); b.push_quad(wc + Vector2(0.0, -dr), wc + Vector2(dr, 0.0), wc + Vector2(0.0, dr), wc + Vector2(-dr, 0.0), dm[1] as Color)
		var wtxt: String = str(_wp["label"]); var wsw: float = f_body.get_string_size(wtxt, HORIZONTAL_ALIGNMENT_LEFT, -1, 11).x; var wtw: float = clampf(wsw + 14.0, 56.0, max_lbl_w)
		var wx: float = clampf(wc.x - wtw * 0.5, 6.0, maxf(6.0, cs.x - wtw - 6.0)); var wy: float = clampf(wc.y + 15.0, 6.0, maxf(6.0, cs.y - 25.0))
		var wbox: Rect2 = Rect2(wx, wy, wtw, 19.0)
		b.push_quad(wbox.position, Vector2(wbox.end.x, wbox.position.y), wbox.end, Vector2(wbox.position.x, wbox.end.y), Color(0.06, 0.14, 0.13, 0.92)); label_draws.append({"box": wbox, "txt": wtxt, "col": Color(0.68, 1.0, 0.88, 1.0), "sw": wsw})
	var bc: Vector2 = _world_to_canvas(_get_bus_world_xz()); var fwd: Vector2 = _get_bus_heading_xz(); var rgt: Vector2 = Vector2(-fwd.y, fwd.x); b.push_disc(bc, 16.5, 16, Color(1.0, 0.50, 0.12, 0.28))
	var tip: Vector2 = bc + fwd * 14.0; var wl: Vector2 = bc - fwd * 9.5 - rgt * 9.5; var wr: Vector2 = bc - fwd * 9.5 + rgt * 9.5; var notch: Vector2 = bc - fwd * 3.8
	b.push_tri(tip + fwd * 2.2, wr + rgt * 2.0 - fwd * 1.4, notch - fwd * 1.6, Color(0.98, 0.99, 1.0, 1.0)); b.push_tri(tip + fwd * 2.2, notch - fwd * 1.6, wl - rgt * 2.0 - fwd * 1.4, Color(0.98, 0.99, 1.0, 1.0))
	b.push_tri(tip, wr, notch, _BatcherScript.COL_CRIMSON_HI); b.push_tri(tip, notch, wl, _BatcherScript.COL_AMBER_HI)
	b.flush_static(_map_canvas.get_canvas_item())
	for sd_d: Dictionary in sign_draws: _map_canvas.draw_string(f_disp, (sd_d["pos"] as Vector2) + Vector2(-16.0, 4.5), str(sd_d["txt"]), HORIZONTAL_ALIGNMENT_CENTER, 32.0, 12, Color(0.06, 0.07, 0.09, 1.0))
	for ld: Dictionary in label_draws:
		var r: Rect2 = ld["box"] as Rect2
		var tx_off: float = clampf((r.size.x - float(ld.get("sw", r.size.x))) * 0.5, 6.0, r.size.x * 0.5)
		_map_canvas.draw_string(f_body, Vector2(r.position.x + tx_off, r.position.y + 13.0), str(ld["txt"]), HORIZONTAL_ALIGNMENT_LEFT, r.size.x - 10.0, 11, ld["col"] as Color)

# --- Touch & Mouse Input (DEVICE_ID_EMULATION Guarded) ---
func _on_map_canvas_gui_input(event: InputEvent) -> void:
	if not visible or _map_canvas == null: return
	if event is InputEventScreenTouch:
		var tev: InputEventScreenTouch = event as InputEventScreenTouch; _on_ptr_btn(tev.index, tev.pressed, tev.position); _map_canvas.accept_event()
	elif event is InputEventScreenDrag:
		var dev: InputEventScreenDrag = event as InputEventScreenDrag
		if _pointers.has(dev.index): _pointer_move(dev.index, dev.position, dev.relative)
		_map_canvas.accept_event()
	elif event is InputEventMouseButton:
		var mev: InputEventMouseButton = event as InputEventMouseButton
		if mev.device == InputEvent.DEVICE_ID_EMULATION: return
		if mev.pressed and (mev.button_index == MOUSE_BUTTON_WHEEL_UP or mev.button_index == MOUSE_BUTTON_WHEEL_DOWN):
			set_zoom(float(_st["zoom"]) * (1.18 if mev.button_index == MOUSE_BUTTON_WHEEL_UP else (1.0 / 1.18))); _map_canvas.accept_event()
		elif mev.button_index == MOUSE_BUTTON_LEFT: _on_ptr_btn(MOUSE_FINGER_ID, mev.pressed, mev.position); _map_canvas.accept_event()
	elif event is InputEventMouseMotion:
		var mmev: InputEventMouseMotion = event as InputEventMouseMotion
		if mmev.device != InputEvent.DEVICE_ID_EMULATION and _pointers.has(MOUSE_FINGER_ID): _pointer_move(MOUSE_FINGER_ID, mmev.position, mmev.relative); _map_canvas.accept_event()
func _on_ptr_btn(fid: int, pressed: bool, pos: Vector2) -> void:
	if pressed:
		if _is_in_zoom_buttons(pos): return
		_pointers[fid] = {"pos": pos, "drag_dist": 0.0, "dragged": false, "pinched": false}
		if _pointers.size() >= 2:
			var ks: Array = _pointers.keys()
			_st["pinch"] = ((_pointers[ks[0]] as Dictionary)["pos"] as Vector2).distance_to((_pointers[ks[1]] as Dictionary)["pos"] as Vector2)
			(_pointers[ks[0]] as Dictionary)["pinched"] = true; (_pointers[ks[1]] as Dictionary)["pinched"] = true
	elif _pointers.has(fid):
		var st: Dictionary = _pointers[fid] as Dictionary; _pointers.erase(fid)
		if _pointers.size() < 2: _st["pinch"] = -1.0
		if (not bool(st["pinched"])) and float(st["drag_dist"]) <= DRAG_THRESHOLD_PX and (not _is_in_zoom_buttons(pos)) and Rect2(Vector2.ZERO, _get_canvas_size()).has_point(pos):
			pin_waypoint_at_screen_pos(pos)
func _pointer_move(fid: int, pos: Vector2, rel: Vector2) -> void:
	var st: Dictionary = _pointers[fid] as Dictionary; st["pos"] = pos
	if _pointers.size() >= 2:
		var ks: Array = _pointers.keys(); var cd: float = ((_pointers[ks[0]] as Dictionary)["pos"] as Vector2).distance_to((_pointers[ks[1]] as Dictionary)["pos"] as Vector2)
		if float(_st["pinch"]) > 1.0 and cd > 1.0: set_zoom(float(_st["zoom"]) * (cd / float(_st["pinch"])))
		_st["pinch"] = cd; return
	_st["pinch"] = -1.0; st["drag_dist"] = float(st["drag_dist"]) + rel.length()
	if float(st["drag_dist"]) > DRAG_THRESHOLD_PX or bool(st["dragged"]): st["dragged"] = true; pan_by_screen_delta(rel)
func _is_in_zoom_buttons(p: Vector2) -> bool:
	var bi: Button = _ui.get("zoom_in") as Button; var bo: Button = _ui.get("zoom_out") as Button
	return (bi != null and bi.get_rect().grow(4.0).has_point(p)) or (bo != null and bo.get_rect().grow(4.0).has_point(p))

# --- Helpers, Translations & Callbacks ---
func _refresh_status_and_legend() -> void:
	var bp: Dictionary = _project_world_to_spline(_get_bus_world_xz()); var cz: String = str(bp["zone_id"])
	var lim: float = float(_zone_limits.get(cz, GameConstants.ZONE_SPEED_LIMITS_KMH.get(cz, 50.0)))
	_set_txt("legend", _locf("map_legend_limit_fmt", [_display_speed_limit(lim), _loc("unit_mph") if _is_mph() else _loc("unit_kmh")]))
	var lw: Label = _ui.get("waypoint") as Label
	if bool(_wp["active"]):
		_wp["distance_m"] = _compute_route_distance_m(float(bp["s_m"]), float(_wp["s_m"]))
		var dd: float = (float(_wp["distance_m"]) / 1000.0) * (GameConstants.KM_TO_MILES if _is_mph() else 1.0)
		if lw != null: lw.text = _locf("map_waypoint_dist_fmt", [str(_wp["label"]), dd, "mi" if _is_mph() else "km"]); lw.add_theme_color_override("font_color", GameTheme.COL_TEXT_GOOD)
	elif lw != null: lw.text = _loc("map_waypoint_none"); lw.add_theme_color_override("font_color", GameTheme.COL_TEXT_PRIMARY)
	var bc: Button = _ui.get("btn_clear") as Button
	if bc != null: bc.disabled = not bool(_wp["active"])
func _resolve_waypoint_label() -> String:
	var idx: int = int(_wp["poi_idx"])
	if idx >= 0 and idx < _pois.size(): return _poi_label(_pois[idx])
	var zid: String = str(_wp["zone_id"]).strip_edges().to_lower()
	var zl: String = _bilingual_label(_zones[zid] as Dictionary) if (not zid.is_empty() and _zones.get(zid, null) is Dictionary) else ""
	return zl if not zl.is_empty() else (Localization.get_zone_label(zid) if (not zid.is_empty() and Localization != null) else _loc("map_waypoint_pinned"))
func _poi_label(pd: Dictionary) -> String:
	var lbl: String = _bilingual_label(pd); return lbl if not lbl.is_empty() else _loc("map_poi_" + str(pd.get("kind", "terminal")))
func _bilingual_label(d: Dictionary) -> String:
	var en: bool = Localization != null and Localization.get_language() == Localization.LANG_EN; var p: String = str(d.get("label_en" if en else "label_vi", "")).strip_edges()
	return p if not p.is_empty() else str(d.get("label_vi" if en else "label_en", "")).strip_edges()
func _make_lbl(parent: Control, nm: String, fs: int, col: Color, use_disp: bool, bold: bool, exp_clip: bool = false) -> Label:
	var l: Label = Label.new(); l.name = nm; l.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	if exp_clip: l.size_flags_horizontal = Control.SIZE_EXPAND_FILL; l.clip_text = true; l.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	GameTheme.style_label(l, fs, col, use_disp, bold); parent.add_child(l); return l
func _make_btn(txt: String, variant: String, min_sz: Vector2, fs: int, use_disp: bool, cb: Callable) -> Button:
	var b: Button = Button.new(); b.text = txt; b.custom_minimum_size = min_sz; GameTheme.style_button_fonts(b, fs, use_disp, true, GameTheme.COL_TEXT_PRIMARY)
	var sn: StyleBox = _sb.get(variant, _sb["steel"]) as StyleBox; var sh: StyleBox = _sb.get(variant + "_hl", sn) as StyleBox
	for kv: Array in [["normal", sn], ["hover", sh], ["pressed", sh], ["disabled", sn]]: b.add_theme_stylebox_override(kv[0], kv[1])
	if cb.is_valid(): b.pressed.connect(cb)
	_buttons.append(b); return b
func _set_txt(key: String, txt: String) -> void:
	var n: Variant = _ui.get(key)
	if n is Label: (n as Label).text = txt
	elif n is Button: (n as Button).text = txt
func _set_buttons_mouse_filter(mode: Control.MouseFilter) -> void:
	for b: Button in _buttons:
		if b != null and is_instance_valid(b): b.mouse_filter = mode
func _arm_buttons(seq: int) -> void:
	if seq == int(_st["arm"]) and visible and not bool(_st["clean"]): _set_buttons_mouse_filter(Control.MOUSE_FILTER_STOP)
func _wire_signals(do_conn: bool) -> void:
	if do_conn and not resized.is_connected(_on_resized): resized.connect(_on_resized)
	elif not do_conn and resized.is_connected(_on_resized): resized.disconnect(_on_resized)
	if EventBus == null: return
	for pair: Array in [["language_changed", _on_language_changed], ["settings_changed", _on_settings_changed], ["world_origin_rebased", _on_world_origin_rebased]]:
		var sn: String = str(pair[0]); var cb: Callable = pair[1] as Callable
		if not EventBus.has_signal(sn): continue
		if do_conn and not EventBus.is_connected(sn, cb): EventBus.connect(sn, cb)
		elif not do_conn and EventBus.is_connected(sn, cb): EventBus.disconnect(sn, cb)
func _queue_canvas_redraw() -> void:
	if _map_canvas != null and is_instance_valid(_map_canvas) and _map_canvas.is_inside_tree(): _map_canvas.queue_redraw()
func _is_mph() -> bool: return ProfileState != null and ProfileState.speed_unit == "mph"
func _display_speed_limit(lim: float) -> int: return int(round(lim * GameConstants.KMH_TO_MPH if _is_mph() else lim))
func _loc(key: String) -> String: return Localization.t(key) if Localization != null else key
func _locf(key: String, args: Array) -> String: return Localization.tf(key, args) if Localization != null else (key % args if not args.is_empty() else key)
func _on_resized() -> void: _apply_layout(get_viewport_rect().size)
func _on_map_canvas_resized() -> void: _layout_zoom_buttons(); _recompute_base_fit_scale(); _queue_canvas_redraw()
func _on_language_changed(_lang: String) -> void: apply_translations()
func _on_settings_changed() -> void: _refresh_status_and_legend(); _queue_canvas_redraw()
func _on_world_origin_rebased(_d: Vector3, total_offset: Vector3) -> void: set_world_origin_offset(total_offset)
func _on_zoom_step(mult: float) -> void: GameTheme.emit_ui_sfx("ui_click"); set_zoom(float(_st["zoom"]) * mult)
func _on_action_btn(kind: String) -> void:
	GameTheme.emit_ui_sfx("ui_click")
	if kind == "center": center_on_bus()
	else: fit_full_route()
