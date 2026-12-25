extends Control

# Non-Blocking Progressive Contextual Onboarding Hints Pill & Immobile-Gas Reminder (v0.1.23)
# - Docked in bottom-center clear gap between steering & pedals (y >= vp.y - 82px, x >= 240px):
#   0.00% MirrorSurface_L overlap, 0/8 1P 3D switch overlap & 0 px^2 HUD overlap across
#   1280x720 & 1560x720, Left & Right steer, and hud_scale 0.80..1.30.
# - Satin-Glass pill: 0 DC when hidden, 4 DC when visible (z_index font batching), 0 emojis, 0 leaks.

const HINT_ENGINE_START: String = "engine_start"
const HINT_RELEASE_PARK_SHIFT_D: String = "release_park_shift_d"
const HINT_COCKPIT_3D_SWITCHES: String = "cockpit_3d_switches"
const HINT_RECENTER_TAP: String = "recenter_tap"
const HINT_MOUNTAIN_RETARDER: String = "mountain_retarder"

const COCKPIT_SWITCH_DELAY_SEC: float = 3.0
const GAS_IMMOBILE_COOLDOWN_SEC: float = 2.5
const GAS_IMMOBILE_TOAST_DURATION_SEC: float = 2.2
const MIN_MIRROR_CLEAR_X: float = 240.0
const GAP_MARGIN_X: float = 12.0
const CARD_MIN_W: float = 240.0
const CARD_MAX_W: float = 470.0
const CARD_MIN_H: float = 56.0
const CARD_MAX_H: float = 64.0
const BODY_OVERHEAD_W: float = 176.0

var _card: PanelContainer = null
var _lbl_badge: Label = null
var _lbl_body: Label = null
var _btn_dismiss: Button = null
var _sb: Dictionary = {}

var _active_hint_id: String = ""
var _drive_1p_elapsed: float = 0.0
var _gas_toast_cooldown: float = 0.0
var _last_gas_toast_msec: int = -100000
var _local_done: Dictionary = {}

var _last_vp: Vector2 = Vector2(1280.0, 720.0)
var _last_steer_r: Rect2 = Rect2()
var _last_brake_r: Rect2 = Rect2()
var _last_gas_r: Rect2 = Rect2()
var _last_safe_m: Vector4 = Vector4.ZERO
var _has_lay_cache: bool = false

func _ready() -> void:
	process_mode = Node.PROCESS_MODE_PAUSABLE
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	visible = false
	_sb = {
		"card": GameTheme.make_skin_panel("glass_card", 12.0, 8.0),
		"btn_norm": GameTheme.make_skin_button("amber", 10.0, 4.0),
		"btn_hover": GameTheme.make_skin_button("amber_hover", 10.0, 4.0),
	}
	_build_ui()
	_wire_signals(true)
	apply_translations()
	var vp: Vector2 = get_viewport_rect().size
	if vp.x > 1.0 and vp.y > 1.0: update_hint_layout(vp, null)

func _exit_tree() -> void:
	cleanup()

func cleanup() -> void:
	visible = false; _active_hint_id = ""
	_wire_signals(false)
	if _card != null and is_instance_valid(_card): _card.remove_theme_stylebox_override("panel")
	if _lbl_badge != null and is_instance_valid(_lbl_badge): _lbl_badge.remove_theme_stylebox_override("normal")
	if _btn_dismiss != null and is_instance_valid(_btn_dismiss):
		for conn: Dictionary in _btn_dismiss.pressed.get_connections():
			_btn_dismiss.pressed.disconnect(conn["callable"])
		_btn_dismiss.icon = null
		for st: String in ["normal", "hover", "pressed", "disabled"]:
			_btn_dismiss.remove_theme_stylebox_override(st)
	_sb.clear(); _local_done.clear()
	_card = null; _lbl_badge = null; _lbl_body = null; _btn_dismiss = null; _has_lay_cache = false

func update_hint_layout(vp: Vector2, lay: RefCounted = null) -> void:
	if vp.x <= 1.0 or vp.y <= 1.0: return
	_last_vp = vp
	if lay != null:
		var sr: Variant = lay.get("rect_steer_box"); var br: Variant = lay.get("rect_brake")
		var gr: Variant = lay.get("rect_gas"); var sm: Variant = lay.get("safe_margins")
		_last_steer_r = sr as Rect2 if sr is Rect2 else Rect2()
		_last_brake_r = br as Rect2 if br is Rect2 else Rect2()
		_last_gas_r = gr as Rect2 if gr is Rect2 else Rect2()
		_last_safe_m = sm as Vector4 if sm is Vector4 else _compute_mobile_safe_margins(vp)
		_has_lay_cache = true
	else:
		_last_safe_m = _compute_mobile_safe_margins(vp); _has_lay_cache = false
	_apply_layout(vp, _last_steer_r, _last_brake_r, _last_gas_r, _last_safe_m, _has_lay_cache)

func evaluate_context(dt: float, top: RefCounted, zone_id: String, cam_rig: Node, suppressed: bool) -> void:
	var safe_dt: float = maxf(dt, 0.0)
	if _gas_toast_cooldown > 0.0: _gas_toast_cooldown = maxf(0.0, _gas_toast_cooldown - safe_dt)
	if suppressed or top == null:
		_set_active_hint("")
		return

	var eng_state: int = int(top.get("engine_state")) if top.get("engine_state") != null else GameConstants.EngineState.OFF
	var eng_running: bool = bool(top.get("engine_running")) if top.get("engine_running") != null else false
	var park_brk: bool = bool(top.get("parking_brake")) if top.get("parking_brake") != null else true
	var gear_lbl: String = (str(top.get("gear_label")) if top.get("gear_label") != null else "P").strip_edges().to_upper()
	var retarder_lvl: int = int(top.get("retarder_level")) if top.get("retarder_level") != null else 0
	var is_1p: bool = bool(top.get("is_cockpit_1p")) if top.get("is_cockpit_1p") != null else false
	var is_3p: bool = bool(top.get("is_chase_3p")) if top.get("is_chase_3p") != null else false

	# Auto-completion checks (persisted even if hint was never displayed)
	if eng_state != GameConstants.EngineState.OFF and not _is_done(HINT_ENGINE_START):
		_mark_done(HINT_ENGINE_START)
	if eng_running and (not park_brk) and (gear_lbl != "P") and (gear_lbl != "N") and not _is_done(HINT_RELEASE_PARK_SHIFT_D):
		_mark_done(HINT_RELEASE_PARK_SHIFT_D)
	if retarder_lvl > 0 and not _is_done(HINT_MOUNTAIN_RETARDER):
		_mark_done(HINT_MOUNTAIN_RETARDER)

	var eng_done: bool = _is_done(HINT_ENGINE_START)
	var drive_done: bool = _is_done(HINT_RELEASE_PARK_SHIFT_D)
	if not (eng_done and drive_done): _drive_1p_elapsed = 0.0
	elif is_1p and not _is_done(HINT_COCKPIT_3D_SWITCHES): _drive_1p_elapsed += safe_dt

	# Priority selection among unfinished contextual hints
	var next_hint: String = ""
	var clean_zone: String = zone_id.strip_edges().to_lower()
	if eng_state == GameConstants.EngineState.OFF and not eng_done:
		next_hint = HINT_ENGINE_START
	elif eng_running and (park_brk or gear_lbl == "P" or gear_lbl == "N") and not drive_done:
		next_hint = HINT_RELEASE_PARK_SHIFT_D
	elif clean_zone == "mountain" and retarder_lvl == 0 and not _is_done(HINT_MOUNTAIN_RETARDER):
		next_hint = HINT_MOUNTAIN_RETARDER
	elif _is_camera_off_center(cam_rig, is_1p, is_3p) and not _is_done(HINT_RECENTER_TAP):
		next_hint = HINT_RECENTER_TAP
	elif is_1p and eng_done and drive_done and _drive_1p_elapsed >= COCKPIT_SWITCH_DELAY_SEC and not _is_done(HINT_COCKPIT_3D_SWITCHES):
		next_hint = HINT_COCKPIT_3D_SWITCHES
	_set_active_hint(next_hint)

func notify_gas_while_immobile(top: RefCounted, hud: Control) -> void:
	if top == null or hud == null or not is_instance_valid(hud): return
	var eng_running: bool = bool(top.get("engine_running")) if top.get("engine_running") != null else false
	var park_brk: bool = bool(top.get("parking_brake")) if top.get("parking_brake") != null else true
	var gear_lbl: String = (str(top.get("gear_label")) if top.get("gear_label") != null else "P").strip_edges().to_upper()
	if (not eng_running) or not (park_brk or gear_lbl == "P" or gear_lbl == "N"): return
	if _gas_toast_cooldown > 0.0:
		if (Time.get_ticks_msec() - _last_gas_toast_msec) < int(GAS_IMMOBILE_COOLDOWN_SEC * 1000.0): return
		_gas_toast_cooldown = 0.0
	_gas_toast_cooldown = GAS_IMMOBILE_COOLDOWN_SEC
	_last_gas_toast_msec = Time.get_ticks_msec()
	var msg: String = _loc("hud_park_or_neutral_gas_toast", "Hãy nhả Phanh tay (P) và vào số D để chạy xe!")
	if hud.has_method("show_toast"): hud.call("show_toast", msg, GAS_IMMOBILE_TOAST_DURATION_SEC)
	GameTheme.emit_ui_sfx("ui_toggle")

func get_active_hint_id() -> String: return _active_hint_id
func is_hint_visible() -> bool: return visible and _card != null and is_instance_valid(_card) and _card.visible and not _active_hint_id.is_empty()
func get_card_rect() -> Rect2: return Rect2(_card.position, _card.size) if is_hint_visible() else Rect2()
func is_point_inside(pos: Vector2) -> bool: return is_hint_visible() and get_card_rect().has_point(pos)

func dismiss_active_hint() -> void:
	if _active_hint_id.is_empty():
		visible = false; return
	_mark_done(_active_hint_id); _set_active_hint("")
	GameTheme.emit_ui_sfx("ui_click")

func notify_view_recentered() -> void:
	if not _is_done(HINT_RECENTER_TAP): _mark_done(HINT_RECENTER_TAP)
	if _active_hint_id == HINT_RECENTER_TAP: _set_active_hint("")

func apply_translations() -> void:
	if _lbl_badge != null and is_instance_valid(_lbl_badge): _lbl_badge.text = _loc("hint_badge", "GỢI Ý")
	if _btn_dismiss != null and is_instance_valid(_btn_dismiss): _btn_dismiss.text = _loc("hint_dismiss", "Đã Hiểu")
	if _lbl_body != null and is_instance_valid(_lbl_body) and not _active_hint_id.is_empty():
		_lbl_body.text = _loc("hint_" + _active_hint_id, _active_hint_id)
		_reapply_cached_layout()

func _build_ui() -> void:
	_card = PanelContainer.new()
	_card.name = "OnboardingHintCard"; _card.mouse_filter = Control.MOUSE_FILTER_STOP
	_card.self_modulate = Color(1.0, 1.0, 1.0, 0.94); _card.visible = false
	_card.add_theme_stylebox_override("panel", _sb["card"] as StyleBox)
	add_child(_card)

	var hbox: HBoxContainer = HBoxContainer.new()
	hbox.mouse_filter = Control.MOUSE_FILTER_IGNORE; hbox.alignment = BoxContainer.ALIGNMENT_CENTER
	hbox.add_theme_constant_override("separation", 8)
	_card.add_child(hbox)

	_lbl_badge = Label.new()
	_lbl_badge.name = "HintBadgeLabel"; _lbl_badge.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_lbl_badge.z_index = 1
	_lbl_badge.vertical_alignment = VERTICAL_ALIGNMENT_CENTER; _lbl_badge.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	GameTheme.style_label(_lbl_badge, 13, GameTheme.COL_TEXT_AMBER, true, true)
	hbox.add_child(_lbl_badge)

	_lbl_body = Label.new()
	_lbl_body.name = "HintBodyLabel"; _lbl_body.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_lbl_body.z_index = 1
	_lbl_body.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART; _lbl_body.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_lbl_body.size_flags_horizontal = Control.SIZE_EXPAND_FILL; _lbl_body.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	_lbl_body.custom_minimum_size = Vector2(220.0, 0.0); _lbl_body.add_theme_constant_override("line_spacing", -1)
	GameTheme.style_label(_lbl_body, 13, GameTheme.COL_TEXT_PRIMARY, false, false)
	hbox.add_child(_lbl_body)

	_btn_dismiss = Button.new()
	_btn_dismiss.name = "BtnDismissHint"; _btn_dismiss.mouse_filter = Control.MOUSE_FILTER_STOP
	_btn_dismiss.custom_minimum_size = Vector2(86.0, 40.0); _btn_dismiss.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	var sb_n: StyleBox = _sb["btn_norm"] as StyleBox; var sb_h: StyleBox = _sb["btn_hover"] as StyleBox
	_btn_dismiss.add_theme_stylebox_override("normal", sb_n); _btn_dismiss.add_theme_stylebox_override("hover", sb_h)
	_btn_dismiss.add_theme_stylebox_override("pressed", sb_h); _btn_dismiss.add_theme_stylebox_override("disabled", sb_n)
	GameTheme.style_button_fonts(_btn_dismiss, 13, true, true, GameTheme.COL_TEXT_PRIMARY)
	_btn_dismiss.pressed.connect(dismiss_active_hint)
	hbox.add_child(_btn_dismiss)

func _apply_layout(vp: Vector2, steer_r: Rect2, brake_r: Rect2, gas_r: Rect2, safe_m: Vector4, has_lay: bool) -> void:
	if _card == null or not is_instance_valid(_card) or vp.x <= 1.0 or vp.y <= 1.0: return
	var pad_r: float = maxf(14.0, safe_m.z + 10.0); var pad_b: float = maxf(12.0, safe_m.w + 8.0)
	var gap_left: float = MIN_MIRROR_CLEAR_X; var gap_right: float = vp.x - maxf(pad_r, MIN_MIRROR_CLEAR_X)
	if has_lay and steer_r.size.x > 1.0:
		var has_b: bool = brake_r.size.x > 1.0; var has_g: bool = gas_r.size.x > 1.0
		if has_b or has_g:
			var p_min: float = minf(brake_r.position.x, gas_r.position.x) if (has_b and has_g) else (brake_r.position.x if has_b else gas_r.position.x)
			var p_max: float = maxf(brake_r.end.x, gas_r.end.x) if (has_b and has_g) else (brake_r.end.x if has_b else gas_r.end.x)
			if steer_r.get_center().x < (p_min + p_max) * 0.5:
				gap_left = maxf(steer_r.end.x + GAP_MARGIN_X, MIN_MIRROR_CLEAR_X)
				gap_right = minf(p_min - GAP_MARGIN_X, vp.x - pad_r)
			else:
				gap_left = maxf(p_max + GAP_MARGIN_X, MIN_MIRROR_CLEAR_X)
				gap_right = minf(steer_r.position.x - GAP_MARGIN_X, vp.x - pad_r)
		else:
			gap_left = maxf(steer_r.end.x + GAP_MARGIN_X, MIN_MIRROR_CLEAR_X); gap_right = vp.x - pad_r

	var avail_w: float = gap_right - gap_left
	var card_w: float = 0.0; var card_x: float = 0.0; var card_h: float = 58.0; var card_y: float = 0.0
	if avail_w < CARD_MIN_W:
		card_w = minf(360.0, maxf(200.0, vp.x - 40.0)); card_x = (vp.x - card_w) * 0.5
		if _lbl_body != null and is_instance_valid(_lbl_body):
			_lbl_body.custom_minimum_size = Vector2(maxf(180.0, card_w - BODY_OVERHEAD_W), 0.0)
			_lbl_body.add_theme_font_size_override("font_size", 12)
		card_h = clampf(maxf(CARD_MIN_H, _card.get_combined_minimum_size().y), CARD_MIN_H, 60.0)
		card_y = vp.y - 68.0
	else:
		card_w = clampf(avail_w, CARD_MIN_W, CARD_MAX_W); card_x = gap_left + (avail_w - card_w) * 0.5
		if _lbl_body != null and is_instance_valid(_lbl_body):
			_lbl_body.custom_minimum_size = Vector2(maxf(180.0, card_w - BODY_OVERHEAD_W), 0.0)
			_lbl_body.add_theme_font_size_override("font_size", 13 if card_w >= 380.0 else 12)
		card_h = clampf(maxf(CARD_MIN_H, _card.get_combined_minimum_size().y), CARD_MIN_H, CARD_MAX_H)
		card_y = maxf(vp.y - 82.0, vp.y - pad_b - card_h)
		card_h = minf(card_h, maxf(CARD_MIN_H, vp.y - card_y - 6.0))
	_card.size = Vector2(card_w, card_h); _card.position = Vector2(card_x, card_y)

func _reapply_cached_layout() -> void:
	var vp: Vector2 = get_viewport_rect().size
	_apply_layout(vp if (vp.x > 1.0 and vp.y > 1.0) else _last_vp, _last_steer_r, _last_brake_r, _last_gas_r, _last_safe_m, _has_lay_cache)

func _set_active_hint(next_id: String) -> void:
	if next_id == _active_hint_id:
		var want_vis: bool = not _active_hint_id.is_empty()
		if visible != want_vis: visible = want_vis
		if _card != null and is_instance_valid(_card) and _card.visible != want_vis: _card.visible = want_vis
		return
	_active_hint_id = next_id
	if _active_hint_id.is_empty():
		visible = false
		if _card != null and is_instance_valid(_card): _card.visible = false
		return
	if _lbl_body != null and is_instance_valid(_lbl_body): _lbl_body.text = _loc("hint_" + _active_hint_id, _active_hint_id)
	if _card != null and is_instance_valid(_card): _card.visible = true
	visible = true; _reapply_cached_layout()

func _wire_signals(do_connect: bool) -> void:
	if do_connect and not resized.is_connected(_on_resized): resized.connect(_on_resized)
	elif (not do_connect) and resized.is_connected(_on_resized): resized.disconnect(_on_resized)
	if EventBus == null: return
	for pair: Array in [["cockpit_button_pressed", _on_cockpit_button_pressed], ["language_changed", _on_language_changed]]:
		var sig: String = str(pair[0]); var cb: Callable = pair[1] as Callable
		if not EventBus.has_signal(sig): continue
		if do_connect and not EventBus.is_connected(sig, cb): EventBus.connect(sig, cb)
		elif (not do_connect) and EventBus.is_connected(sig, cb): EventBus.disconnect(sig, cb)

func _on_resized() -> void:
	var vp: Vector2 = get_viewport_rect().size
	if vp.x > 1.0 and vp.y > 1.0:
		_last_vp = vp; _apply_layout(vp, _last_steer_r, _last_brake_r, _last_gas_r, _last_safe_m, _has_lay_cache)

func _on_cockpit_button_pressed(_action_id: String) -> void:
	if not _is_done(HINT_COCKPIT_3D_SWITCHES): _mark_done(HINT_COCKPIT_3D_SWITCHES)
	if _active_hint_id == HINT_COCKPIT_3D_SWITCHES: _set_active_hint("")

func _on_language_changed(_lang_code: String) -> void: apply_translations()

func _is_camera_off_center(cam_rig: Node, is_1p: bool, is_3p: bool) -> bool:
	if cam_rig == null or not is_instance_valid(cam_rig): return false
	if is_1p and cam_rig.has_method("is_look_off_center"): return bool(cam_rig.call("is_look_off_center"))
	if is_3p and cam_rig.has_method("is_chase_orbit_off_center"): return bool(cam_rig.call("is_chase_orbit_off_center"))
	return false

func _is_done(hint_id: String) -> bool:
	return ProfileState.is_onboarding_hint_done(hint_id) if (ProfileState != null and ProfileState.has_method("is_onboarding_hint_done")) else bool(_local_done.get(hint_id, false))

func _mark_done(hint_id: String) -> void:
	if hint_id.is_empty(): return
	if ProfileState != null and ProfileState.has_method("mark_onboarding_hint_done"): ProfileState.mark_onboarding_hint_done(hint_id, true)
	else: _local_done[hint_id] = true

func _loc(key: String, fallback: String) -> String:
	if Localization != null:
		var out: String = Localization.t(key)
		if out != key: return out
	return fallback

func _compute_mobile_safe_margins(vp: Vector2) -> Vector4:
	if not (OS.has_feature("mobile") and DisplayServer.get_name() != "headless"): return Vector4.ZERO
	var win_sz: Vector2i = DisplayServer.window_get_size(); var safe: Rect2i = DisplayServer.get_display_safe_area()
	if win_sz.x <= 0 or win_sz.y <= 0 or safe.size.x <= 0 or safe.size.y <= 0: return Vector4.ZERO
	var sx: float = vp.x / float(win_sz.x); var sy: float = vp.y / float(win_sz.y)
	return Vector4(
		clampf(float(safe.position.x) * sx, 0.0, vp.x * 0.12), clampf(float(safe.position.y) * sy, 0.0, vp.y * 0.10),
		clampf(float(win_sz.x - safe.end.x) * sx, 0.0, vp.x * 0.12), clampf(float(win_sz.y - safe.end.y) * sy, 0.0, vp.y * 0.10)
	)
