class_name PauseMenu
extends Control

# Dedicated Commercial Sculpted Mobile In-Game Pause Menu Pro Thin Facade (v0.2.11)
# - PROCESS_MODE_ALWAYS, PRESET_FULL_RECT, exact 552x536 satin-matte PauseCard (< 400 L, ADR-0007)
# - Horizontal ScrollContainer quick-teleport strip up to 16 zones (0 truncation, SCEN-v0.2.7-P2-03)
# - Mobile touch press-through protection (_arm_seq), Trip Summary, Photo Mode, Restart Trip, 0 leaks

signal pause_visibility_changed(is_open: bool)
signal open_settings_requested()
signal return_to_garage_requested()
signal restart_trip_requested()
signal photo_mode_requested()

const _PauseTripSummaryScript := preload("res://ui/pause/PauseTripSummary.gd")
const MAX_TELEPORT_BTNS: int = 16
const ZONE_SCROLL_BTN_MIN_W: float = 124.0
const ZONE_IDS: Array[String] = ["yard", "bumps", "mountain", "highway"]
const ZONE_LABELS_VI: Array[String] = ["Sân Bến Xe", "Lồi Lõm", "Đèo 10%", "Quốc Lộ"]
const ZONE_LABELS_EN: Array[String] = ["Terminal", "Bumps", "Pass 10%", "Highway"]

var _backdrop: ColorRect = null
var _center: CenterContainer = null
var _card: PanelContainer = null
var _arm_seq: int = 0
var _lbl_title: Label = null
var _btn_close_x: Button = null
var _btn_resume: Button = null
var _btn_photo_mode: Button = null
var _btn_seat_mirror: Button = null
var _btn_settings: Button = null
var _btn_rescue: Button = null
var _lbl_teleport: Label = null
var _tp_scroll: ScrollContainer = null
var _tp_row: HBoxContainer = null
var _zone_btns: Array[Button] = []
var _btn_restart: Button = null
var _btn_garage: Button = null

var _trip_summary: _PauseTripSummaryScript = null
var _active_route_id: String = "rt00_test_corridor"
var _active_zone_ids: Array[String] = ["yard", "bumps", "mountain", "highway"]
var _active_zone_meta: Dictionary = {}
var _all_styled_buttons: Array[Button] = []
var _styles: Dictionary = {}

func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_STOP
	visible = false
	_init_styles()
	_build_ui()
	if not resized.is_connected(_on_viewport_resized):
		resized.connect(_on_viewport_resized)
	_set_signals_connected(true)
	_apply_translations()

func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_SIZE_CHANGED: _on_viewport_resized()

func _exit_tree() -> void:
	_arm_seq += 1
	_set_signals_connected(false)
	if resized.is_connected(_on_viewport_resized): resized.disconnect(_on_viewport_resized)
	if visible and is_inside_tree() and get_tree() != null: get_tree().paused = false
	if _trip_summary != null: _trip_summary.cleanup(); _trip_summary = null
	if _card != null and is_instance_valid(_card): _card.remove_theme_stylebox_override("panel")
	for b: Button in _all_styled_buttons:
		if b != null and is_instance_valid(b):
			for conn: Dictionary in b.pressed.get_connections(): b.pressed.disconnect(conn["callable"])
			b.icon = null
			for k: String in ["normal", "hover", "pressed", "disabled"]: b.remove_theme_stylebox_override(k)
	_all_styled_buttons.clear(); _zone_btns.clear(); _styles.clear(); _active_zone_ids.clear(); _active_zone_meta.clear()
	_backdrop = null; _center = null; _card = null; _lbl_title = null; _lbl_teleport = null; _tp_scroll = null; _tp_row = null
	_btn_close_x = null; _btn_resume = null; _btn_photo_mode = null; _btn_seat_mirror = null
	_btn_settings = null; _btn_rescue = null; _btn_restart = null; _btn_garage = null

func is_open() -> bool: return visible

func open_pause() -> void:
	_arm_seq += 1
	var arm_seq: int = _arm_seq
	_set_buttons_mouse_filter(Control.MOUSE_FILTER_IGNORE)
	if _trip_summary != null: _trip_summary.close_confirm()
	_apply_translations()
	visible = true
	var vp_sz: Vector2 = get_viewport_rect().size
	if vp_sz.x > 1.0 and vp_sz.y > 1.0: size = vp_sz
	if _center != null and is_instance_valid(_center): _center.size = size; _center.queue_sort()
	if get_viewport() != null: get_viewport().gui_release_focus()
	if is_inside_tree() and get_tree() != null: get_tree().paused = true
	GameTheme.emit_ui_sfx("ui_click")
	pause_visibility_changed.emit(true)
	call_deferred("_arm_modal_buttons", arm_seq)

func close_pause() -> void:
	_arm_seq += 1
	if _trip_summary != null: _trip_summary.close_confirm()
	visible = false
	if is_inside_tree() and get_tree() != null: get_tree().paused = false
	pause_visibility_changed.emit(false)

func toggle_pause() -> void:
	if visible:
		GameTheme.emit_ui_sfx("ui_back")
		if is_confirm_open(): close_confirm()
		else: close_pause()
	else:
		open_pause()

func set_trip_summary(summary: Dictionary) -> void:
	if _trip_summary != null: _trip_summary.update_summary(summary)

func get_active_zone_ids() -> Array[String]: return _active_zone_ids.duplicate()

func set_route_zones(route_id: String, zones_dict: Dictionary) -> void:
	_active_route_id = route_id.strip_edges()
	_active_zone_meta.clear()
	var picked: Array[String] = []
	if _active_route_id != "rt00_test_corridor" and not zones_dict.is_empty():
		var sel: Array[Dictionary] = []; var all_z: Array[Dictionary] = []
		for zk: Variant in zones_dict.keys():
			var zv: Variant = zones_dict[zk]
			if not (zv is Dictionary): continue
			var zd: Dictionary = zv as Dictionary
			var entry: Dictionary = {"id": str(zk).strip_edges().to_lower(), "s": float(zd.get("s_start", zd.get("s_m", 0.0))), "meta": zd}
			all_z.append(entry)
			if bool(zd.get("selectable", false)): sel.append(entry)
		var src: Array[Dictionary] = sel if not sel.is_empty() else all_z
		src.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return float(a["s"]) < float(b["s"]))
		for i: int in range(mini(src.size(), MAX_TELEPORT_BTNS)):
			var zid: String = str(src[i]["id"])
			picked.append(zid); _active_zone_meta[zid] = src[i]["meta"] as Dictionary
	_active_zone_ids = picked if not picked.is_empty() else ZONE_IDS.duplicate()
	_ensure_zone_buttons(_active_zone_ids.size())
	if _tp_scroll != null and is_instance_valid(_tp_scroll): _tp_scroll.scroll_horizontal = 0
	_apply_translations()

func open_return_confirm() -> void:
	if _trip_summary == null: confirm_return_to_garage(); return
	_trip_summary.open_confirm(get_viewport_rect().size)

func close_confirm() -> void:
	if _trip_summary != null: _trip_summary.close_confirm()

func is_confirm_open() -> bool: return _trip_summary != null and _trip_summary.is_confirm_open()
func get_confirm_card_rect() -> Rect2: return _trip_summary.get_confirm_card_rect() if _trip_summary != null else Rect2()

func confirm_return_to_garage() -> void:
	_arm_seq += 1
	if _trip_summary != null: _trip_summary.close_confirm()
	GameTheme.emit_ui_sfx("ui_back")
	visible = false
	if is_inside_tree() and get_tree() != null: get_tree().paused = false
	pause_visibility_changed.emit(false)
	return_to_garage_requested.emit()

func _set_buttons_mouse_filter(filter_mode: Control.MouseFilter) -> void:
	for b: Button in _all_styled_buttons:
		if b != null and is_instance_valid(b):
			b.mouse_filter = Control.MOUSE_FILTER_PASS if (filter_mode == Control.MOUSE_FILTER_STOP and _zone_btns.has(b)) else filter_mode

func _arm_modal_buttons(seq: int) -> void:
	if seq == _arm_seq and visible: _set_buttons_mouse_filter(Control.MOUSE_FILTER_STOP)

func _on_viewport_resized() -> void:
	var vp_sz: Vector2 = get_viewport_rect().size
	if vp_sz.x > 1.0 and vp_sz.y > 1.0 and _trip_summary != null: _trip_summary.recenter_confirm(vp_sz)

func _set_signals_connected(do_connect: bool) -> void:
	if EventBus == null: return
	for pair: Array in [[EventBus.language_changed, _on_language_changed], [EventBus.settings_changed, _on_settings_changed]]:
		var sig: Signal = pair[0] as Signal; var cb: Callable = pair[1] as Callable
		if do_connect and not sig.is_connected(cb): sig.connect(cb)
		elif (not do_connect) and sig.is_connected(cb): sig.disconnect(cb)

func _init_styles() -> void:
	_styles = {
		"card": GameTheme.make_skin_panel("matte", 20.0, 14.0),
		"close": GameTheme.make_skin_button("crimson", 6.0, 6.0),
		"close_hl": GameTheme.make_skin_button("crimson_hover", 6.0, 6.0),
		"resume": GameTheme.make_skin_button("emerald", 16.0, 8.0),
		"resume_hl": GameTheme.make_skin_button("emerald_hover", 16.0, 8.0),
		"cobalt": GameTheme.make_skin_button("cobalt", 12.0, 6.0),
		"amber": GameTheme.make_skin_button("amber", 12.0, 6.0),
		"amber_hl": GameTheme.make_skin_button("amber_hover", 12.0, 6.0),
		"steel": GameTheme.make_skin_button("steel", 12.0, 6.0),
		"steel_hl": GameTheme.make_skin_button("steel_hover", 12.0, 6.0),
		"zone": GameTheme.make_skin_button("steel", 10.0, 6.0),
		"zone_hl": GameTheme.make_skin_button("steel_hover", 10.0, 6.0),
		"crimson": GameTheme.make_skin_button("crimson", 12.0, 8.0),
		"crimson_hl": GameTheme.make_skin_button("crimson_hover", 12.0, 8.0),
	}

func _build_ui() -> void:
	_backdrop = ColorRect.new(); _backdrop.name = "Backdrop"
	_backdrop.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_backdrop.color = Color(0.0, 0.0, 0.0, 0.64); _backdrop.mouse_filter = Control.MOUSE_FILTER_STOP
	add_child(_backdrop)

	_center = CenterContainer.new(); _center.name = "CenterContainer"
	_center.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(_center)

	_card = PanelContainer.new(); _card.name = "PauseCard"
	_card.custom_minimum_size = Vector2(552.0, 536.0)
	_card.add_theme_stylebox_override("panel", _styles["card"] as StyleBox)
	_center.add_child(_card)

	var root_vbox: VBoxContainer = VBoxContainer.new()
	root_vbox.add_theme_constant_override("separation", 8)
	_card.add_child(root_vbox)

	# --- Header + Crisp 2px Warm Amber Rule ---
	var hdr_wrap: VBoxContainer = VBoxContainer.new(); hdr_wrap.add_theme_constant_override("separation", 6)
	root_vbox.add_child(hdr_wrap)
	var header: HBoxContainer = HBoxContainer.new(); header.add_theme_constant_override("separation", 10)
	hdr_wrap.add_child(header)
	var left_sp: Control = Control.new(); left_sp.custom_minimum_size = Vector2(50.0, 50.0)
	header.add_child(left_sp)
	_lbl_title = Label.new()
	_lbl_title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER; _lbl_title.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_lbl_title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	GameTheme.style_label(_lbl_title, 22, GameTheme.COL_TEXT_AMBER, true, true)
	header.add_child(_lbl_title)
	_btn_close_x = _create_button("", "close", "close_hl", 50.0, 50.0, 18, true, "exit_x", 24, _on_close_x_pressed, false)
	_btn_close_x.icon_alignment = HORIZONTAL_ALIGNMENT_CENTER
	if _btn_close_x.icon == null: _btn_close_x.text = "X"
	header.add_child(_btn_close_x)
	_add_rule(hdr_wrap, 2.0, GameTheme.COL_AMBER)

	# --- 4-Column Sculpted Inset Trip Summary Strip ---
	_trip_summary = _PauseTripSummaryScript.new()
	_trip_summary.build_summary_strip(root_vbox)

	# --- Full-Width Emerald Resume Button (52px) ---
	_btn_resume = _create_button("", "resume", "resume_hl", 220.0, 52.0, 18, true, "play_drive", 24, _on_resume_pressed)
	root_vbox.add_child(_btn_resume)

	# --- 2x2 Thumb-Sized Action Grid ---
	var grid: GridContainer = GridContainer.new(); grid.name = "PauseActionGrid"; grid.columns = 2
	grid.add_theme_constant_override("h_separation", 8); grid.add_theme_constant_override("v_separation", 6)
	grid.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	root_vbox.add_child(grid)
	_btn_photo_mode = _create_button("PhotoModeButton", "cobalt", "amber_hl", 160.0, 48.0, 15, true, "camera", 22, _on_photo_mode_pressed)
	grid.add_child(_btn_photo_mode)
	_btn_seat_mirror = _create_button("", "steel", "amber_hl", 160.0, 48.0, 15, true, "mirror", 22, _on_seat_mirror_pressed)
	_btn_seat_mirror.add_theme_color_override("font_color", GameTheme.COL_TEXT_AMBER)
	grid.add_child(_btn_seat_mirror)
	_btn_settings = _create_button("", "amber", "amber_hl", 160.0, 48.0, 15, true, "settings", 22, _on_settings_pressed)
	grid.add_child(_btn_settings)
	_btn_rescue = _create_button("", "steel", "steel_hl", 160.0, 48.0, 15, false, "rescue", 22, _on_rescue_pressed)
	grid.add_child(_btn_rescue)

	# --- Divider + Scrollable Quick Teleport Row (up to 16 Zones) + Divider ---
	_add_rule(root_vbox)
	var tp_wrap: VBoxContainer = VBoxContainer.new()
	tp_wrap.add_theme_constant_override("separation", 5); tp_wrap.size_flags_vertical = Control.SIZE_EXPAND_FILL; tp_wrap.alignment = BoxContainer.ALIGNMENT_CENTER
	root_vbox.add_child(tp_wrap)
	_lbl_teleport = Label.new(); GameTheme.style_label(_lbl_teleport, 14, GameTheme.COL_TEXT_MUTED, false, true)
	tp_wrap.add_child(_lbl_teleport)
	_tp_scroll = ScrollContainer.new(); _tp_scroll.name = "TeleportZonesScroll"
	_tp_scroll.custom_minimum_size = Vector2(0.0, 52.0); _tp_scroll.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_tp_scroll.vertical_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED; _tp_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_AUTO
	_tp_scroll.scroll_deadzone = 8; _tp_scroll.follow_focus = false; _tp_scroll.clip_contents = true
	tp_wrap.add_child(_tp_scroll)
	_tp_row = HBoxContainer.new(); _tp_row.name = "TeleportZonesRow"
	_tp_row.size_flags_horizontal = Control.SIZE_EXPAND_FILL; _tp_row.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	_tp_row.add_theme_constant_override("separation", 6)
	_tp_scroll.add_child(_tp_row)
	_ensure_zone_buttons(maxi(ZONE_IDS.size(), _active_zone_ids.size()))
	_add_rule(root_vbox)

	# --- Bottom 2-Button HBox (Restart Trip | Return to Garage) ---
	var bot_row: HBoxContainer = HBoxContainer.new(); bot_row.name = "PauseBottomRow"; bot_row.add_theme_constant_override("separation", 8)
	root_vbox.add_child(bot_row)
	_btn_restart = _create_button("RestartTripButton", "steel", "steel_hl", 160.0, 50.0, 15, true, "rescue", 22, _on_restart_pressed)
	bot_row.add_child(_btn_restart)
	_btn_garage = _create_button("", "crimson", "crimson_hl", 160.0, 50.0, 15, true, "garage_wrench", 22, _on_return_garage_pressed)
	bot_row.add_child(_btn_garage)

	# --- Sibling Direct-Centered Return-to-Garage Confirmation Dialog ---
	_trip_summary.build_confirm_dialog(self, _card, confirm_return_to_garage)

func _ensure_zone_buttons(target_count: int) -> void:
	if _tp_row == null or not is_instance_valid(_tp_row): return
	var want: int = clampi(target_count, 0, MAX_TELEPORT_BTNS)
	while _zone_btns.size() < want:
		var zi: int = _zone_btns.size()
		var zb: Button = _create_button("", "zone", "zone_hl", ZONE_SCROLL_BTN_MIN_W, 44.0, 13, false, "", 20, _on_zone_idx_pressed.bind(zi), false)
		zb.mouse_filter = Control.MOUSE_FILTER_PASS
		_tp_row.add_child(zb); _zone_btns.append(zb)

func _add_rule(parent: VBoxContainer, h_px: float = 1.0, col: Color = Color(0.32, 0.35, 0.42, 0.65)) -> void:
	var div: ColorRect = ColorRect.new(); div.custom_minimum_size = Vector2(0.0, h_px); div.color = col; div.mouse_filter = Control.MOUSE_FILTER_IGNORE
	parent.add_child(div)

func _create_button(
	node_name: String, normal_key: String, hover_key: String, min_w: float, min_h: float,
	font_sz: int, use_display: bool, icon_name: String = "", icon_max_px: int = 24,
	cb: Callable = Callable(), expand_h: bool = true
) -> Button:
	var btn: Button = Button.new()
	if not node_name.is_empty(): btn.name = node_name
	btn.custom_minimum_size = Vector2(min_w, min_h)
	if expand_h: btn.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	btn.clip_text = true
	btn.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	GameTheme.style_button_fonts(btn, font_sz, use_display, true, Color.WHITE)
	var sb_n: StyleBox = _styles[normal_key] as StyleBox
	var sb_h: StyleBox = _styles[hover_key] as StyleBox
	for kv: Array in [["normal", sb_n], ["hover", sb_h], ["pressed", sb_h], ["disabled", sb_n]]:
		btn.add_theme_stylebox_override(kv[0], kv[1])
	if not icon_name.is_empty():
		var at: AtlasTexture = GameTheme.make_icon_atlas_texture(icon_name)
		if at != null:
			btn.icon = at; btn.expand_icon = true
			btn.add_theme_constant_override("icon_max_width", icon_max_px)
			btn.add_theme_constant_override("h_separation", 8)
	if cb.is_valid(): btn.pressed.connect(cb)
	_all_styled_buttons.append(btn)
	return btn

func _loc(key: String) -> String:
	return Localization.t(key) if Localization != null else key

func _apply_translations() -> void:
	if _lbl_title != null: _lbl_title.text = _loc("pause_title")
	if _btn_resume != null: _btn_resume.text = _loc("pause_resume")
	if _btn_photo_mode != null: _btn_photo_mode.text = _loc("pause_photo_mode")
	if _btn_seat_mirror != null: _btn_seat_mirror.text = _loc("pause_seat_mirror")
	if _btn_settings != null: _btn_settings.text = _loc("pause_settings")
	if _btn_rescue != null: _btn_rescue.text = _loc("pause_rescue")
	if _lbl_teleport != null: _lbl_teleport.text = _loc("pause_teleport_lbl")
	if _btn_restart != null: _btn_restart.text = _loc("pause_restart")
	if _btn_garage != null: _btn_garage.text = _loc("pause_garage")
	_ensure_zone_buttons(_active_zone_ids.size())
	var scroll_mode: bool = _active_zone_ids.size() >= 5
	if not scroll_mode and _tp_scroll != null and is_instance_valid(_tp_scroll): _tp_scroll.scroll_horizontal = 0
	var is_en: bool = Localization != null and Localization.get_language() == Localization.LANG_EN
	var zlabels: Array[String] = ZONE_LABELS_EN if is_en else ZONE_LABELS_VI
	for i: int in range(_zone_btns.size()):
		var zb: Button = _zone_btns[i]
		if zb == null or not is_instance_valid(zb): continue
		if i >= _active_zone_ids.size(): zb.visible = false; continue
		zb.visible = true
		zb.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN if scroll_mode else Control.SIZE_EXPAND_FILL
		zb.custom_minimum_size = Vector2(ZONE_SCROLL_BTN_MIN_W if scroll_mode else 56.0, 44.0)
		zb.clip_text = not scroll_mode
		zb.text_overrun_behavior = TextServer.OVERRUN_NO_TRIMMING if scroll_mode else TextServer.OVERRUN_TRIM_ELLIPSIS
		var zid: String = _active_zone_ids[i]
		if _active_zone_meta.has(zid):
			var zm: Dictionary = _active_zone_meta[zid] as Dictionary
			var prim: String = str(zm.get("label_en" if is_en else "label_vi", "")).strip_edges()
			var sec: String = str(zm.get("label_vi" if is_en else "label_en", "")).strip_edges()
			zb.text = prim if not prim.is_empty() else (sec if not sec.is_empty() else (Localization.get_zone_label(zid) if Localization != null else zid))
		elif i < zlabels.size() and zid == ZONE_IDS[i]: zb.text = zlabels[i]
		else: zb.text = Localization.get_zone_label(zid) if Localization != null else zid
	if _trip_summary != null: _trip_summary.apply_translations()

func _on_close_x_pressed() -> void: GameTheme.emit_ui_sfx("ui_back"); close_pause()
func _on_resume_pressed() -> void: GameTheme.emit_ui_sfx("ui_confirm"); close_pause()
func _on_photo_mode_pressed() -> void:
	_arm_seq += 1
	if _trip_summary != null: _trip_summary.close_confirm()
	GameTheme.emit_ui_sfx("ui_click"); visible = false; photo_mode_requested.emit()

func _on_seat_mirror_pressed() -> void:
	GameTheme.emit_ui_sfx("ui_click"); close_pause()
	if EventBus != null: EventBus.request_seat_mirror_adjuster.emit()

func _on_settings_pressed() -> void:
	_arm_seq += 1
	if _trip_summary != null: _trip_summary.close_confirm()
	GameTheme.emit_ui_sfx("ui_click"); visible = false; open_settings_requested.emit()

func _on_rescue_pressed() -> void:
	GameTheme.emit_ui_sfx("ui_confirm")
	if EventBus != null: EventBus.sandbox_rescue_requested.emit()
	close_pause()

func _on_zone_idx_pressed(idx: int) -> void:
	if idx >= 0 and idx < _active_zone_ids.size(): _on_zone_pressed(_active_zone_ids[idx])

func _on_zone_pressed(zone_id: String) -> void:
	GameTheme.emit_ui_sfx("ui_click")
	if EventBus != null: EventBus.sandbox_teleport_requested.emit(zone_id)
	close_pause()
func _on_restart_pressed() -> void: GameTheme.emit_ui_sfx("ui_confirm"); close_pause(); restart_trip_requested.emit()
func _on_return_garage_pressed() -> void: open_return_confirm()
func _on_language_changed(_lang_code: String) -> void: _apply_translations()
func _on_settings_changed() -> void:
	if _trip_summary != null: _trip_summary.apply_translations()
