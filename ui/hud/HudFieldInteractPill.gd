class_name HudFieldInteractPill
extends Control

# Compact Field POI Interactivity HUD Pill (v0.2.0 — ADR-0008).
# - Docked dead-clear top-center (Y = 96..148, width <= 420px): 0.00% MirrorSurface_L/R overlap,
#   0/8 1P 3D dashboard switch overlap, 0.0 px^2 ReverseCamOverlayPanel overlap (suppressed in R),
#   and clear of rect_cluster_pill & rect_banner across 1280x720 & 1560x720, L/R steer, hs 0.80..1.30.
# - Strictly visible = false (+0 DC, MOUSE_FILTER_IGNORE) when inactive, reverse gear, or suppressed.
# - Clickable emerald/amber CTA button when can_trigger == true with 1.5s monotonic tap debounce.

const PILL_MAX_W: float = 420.0
const PILL_MIN_W: float = 260.0
const PILL_H: float = 52.0
const PILL_BASE_Y: float = 96.0
const PILL_MAX_Y: float = 108.0
const ACTION_DEBOUNCE_MSEC: int = 1500
const ACTION_BTN_MIN_W: float = 138.0
const ACTION_BTN_MIN_H: float = 36.0
const ACTION_BTN_TEXT_MAX_W: float = 122.0

var _card: PanelContainer = null
var _lbl_title: Label = null
var _lbl_hint: Label = null
var _btn_action: Button = null
var _font_btn: Font = null
var _font_title: Font = null
var _font_hint: Font = null
var _sb: Dictionary = {}

var _active: bool = false
var _suppressed: bool = false
var _reverse_suppressed: bool = false
var _info: Dictionary = {}
var _signals_wired: bool = false
var _last_vp: Vector2 = Vector2(1280.0, 720.0)
var _last_cluster_end_y: float = 80.0
var _last_press_msec: int = -100000
var _last_trigger_id: String = ""


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_PAUSABLE
	set_process(false)
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	visible = false
	_font_btn = GameTheme.get_font_display_bold()
	_font_title = GameTheme.get_font_display_bold()
	_font_hint = GameTheme.get_font_body_semibold()
	_sb = {
		"card": GameTheme.make_skin_panel("glass_card", 12.0, 6.0),
		"emerald": GameTheme.make_skin_button("emerald", 8.0, 4.0),
		"emerald_hl": GameTheme.make_skin_button("emerald_hover", 8.0, 4.0),
		"amber": GameTheme.make_skin_button("amber", 8.0, 4.0),
		"amber_hl": GameTheme.make_skin_button("amber_hover", 8.0, 4.0),
	}
	_build_ui()
	_wire_signals(true)
	var vp: Vector2 = get_viewport_rect().size
	if vp.x > 1.0 and vp.y > 1.0: update_pill_layout(vp, null)
	_apply_state()


func _process(_delta: float) -> void:
	if (Time.get_ticks_msec() - _last_press_msec) >= ACTION_DEBOUNCE_MSEC:
		set_process(false)
		if _btn_action != null and is_instance_valid(_btn_action) and is_pill_visible():
			_btn_action.disabled = not bool(_info.get("can_trigger", false))


func _exit_tree() -> void: cleanup()


func cleanup() -> void:
	set_process(false)
	_active = false; _suppressed = false; _reverse_suppressed = false; visible = false
	_last_press_msec = -100000; _last_trigger_id = ""
	_wire_signals(false)
	if _card != null and is_instance_valid(_card):
		_card.visible = false; _card.mouse_filter = Control.MOUSE_FILTER_IGNORE
		_card.remove_theme_stylebox_override("panel")
	if _btn_action != null and is_instance_valid(_btn_action):
		for conn: Dictionary in _btn_action.pressed.get_connections():
			_btn_action.pressed.disconnect(conn["callable"])
		_btn_action.icon = null
		for st: String in ["normal", "hover", "pressed", "disabled"]:
			_btn_action.remove_theme_stylebox_override(st)
	_sb.clear(); _info.clear()
	_card = null; _lbl_title = null; _lbl_hint = null; _btn_action = null
	_font_btn = null; _font_title = null; _font_hint = null


func set_suppressed(suppressed: bool) -> void:
	if _suppressed == suppressed: return
	_suppressed = suppressed
	_apply_state()


func set_reverse_suppressed(is_reverse: bool) -> void:
	if _reverse_suppressed == is_reverse: return
	_reverse_suppressed = is_reverse
	_apply_state()


func update_pill_layout(vp: Vector2, lay: RefCounted = null) -> void:
	if vp.x <= 1.0 or vp.y <= 1.0: return
	_last_vp = vp
	if lay != null:
		var cr: Variant = lay.get("rect_cluster_pill")
		if cr is Rect2 and (cr as Rect2).size.y > 1.0: _last_cluster_end_y = (cr as Rect2).end.y
	if _card == null or not is_instance_valid(_card): return
	var compact: bool = (vp.x / maxf(vp.y, 1.0)) < 1.90
	var mirror_clear_x: float = 244.0 if compact else 384.0
	var max_safe_w: float = maxf(PILL_MIN_W, vp.x - mirror_clear_x * 2.0)
	var pill_w: float = clampf(minf(PILL_MAX_W, max_safe_w), PILL_MIN_W, PILL_MAX_W)
	var pill_x: float = floor(clampf((vp.x - pill_w) * 0.5, mirror_clear_x, vp.x - mirror_clear_x - pill_w))
	var pill_y: float = clampf(maxf(PILL_BASE_Y, _last_cluster_end_y + 4.0), PILL_BASE_Y, PILL_MAX_Y)
	_card.size = Vector2(pill_w, PILL_H)
	_card.position = Vector2(pill_x, pill_y)
	_fit_pill_text_sizes(pill_w, bool(_info.get("can_trigger", false)))


func is_pill_visible() -> bool:
	return visible and _card != null and is_instance_valid(_card) and _card.visible and _active and not _suppressed and not _reverse_suppressed


func is_point_inside(pos: Vector2) -> bool:
	return is_pill_visible() and bool(_info.get("can_trigger", false)) and get_card_rect().has_point(pos)


func get_card_rect() -> Rect2:
	return Rect2(_card.position, _card.size) if is_pill_visible() else Rect2()


func get_active_info() -> Dictionary: return _info.duplicate(true) if _active else {}
func apply_translations() -> void: _apply_state()


func _build_ui() -> void:
	_card = PanelContainer.new()
	_card.name = "FieldInteractCard"; _card.mouse_filter = Control.MOUSE_FILTER_IGNORE; _card.visible = false
	_card.add_theme_stylebox_override("panel", _sb["card"] as StyleBox)
	add_child(_card)

	var hbox: HBoxContainer = HBoxContainer.new()
	hbox.mouse_filter = Control.MOUSE_FILTER_IGNORE; hbox.alignment = BoxContainer.ALIGNMENT_CENTER
	hbox.add_theme_constant_override("separation", 10)
	_card.add_child(hbox)

	var vbox: VBoxContainer = VBoxContainer.new()
	vbox.mouse_filter = Control.MOUSE_FILTER_IGNORE; vbox.alignment = BoxContainer.ALIGNMENT_CENTER
	vbox.size_flags_horizontal = Control.SIZE_EXPAND_FILL; vbox.add_theme_constant_override("separation", 1)
	hbox.add_child(vbox)

	_lbl_title = Label.new()
	_lbl_title.name = "FieldInteractTitle"; _lbl_title.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_lbl_title.z_index = 1; _lbl_title.clip_text = true; _lbl_title.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	GameTheme.style_label(_lbl_title, 13, GameTheme.COL_TEXT_AMBER, true, true)
	vbox.add_child(_lbl_title)

	_lbl_hint = Label.new()
	_lbl_hint.name = "FieldInteractHint"; _lbl_hint.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_lbl_hint.z_index = 1; _lbl_hint.clip_text = true; _lbl_hint.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	GameTheme.style_label(_lbl_hint, 12, GameTheme.COL_TEXT_MUTED, false, false)
	vbox.add_child(_lbl_hint)

	_btn_action = Button.new()
	_btn_action.name = "BtnFieldInteractAction"; _btn_action.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_btn_action.visible = false; _btn_action.custom_minimum_size = Vector2(ACTION_BTN_MIN_W, ACTION_BTN_MIN_H)
	_btn_action.size_flags_vertical = Control.SIZE_SHRINK_CENTER; _btn_action.clip_text = true
	_btn_action.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	GameTheme.style_button_fonts(_btn_action, 13, true, true, GameTheme.COL_TEXT_PRIMARY)
	_btn_action.pressed.connect(_on_action_pressed)
	hbox.add_child(_btn_action)


func _apply_state() -> void:
	if _card == null or not is_instance_valid(_card):
		visible = false; return
	if not (_active and (not _suppressed) and (not _reverse_suppressed) and (not _info.is_empty())):
		visible = false; _card.visible = false; _card.mouse_filter = Control.MOUSE_FILTER_IGNORE
		if _btn_action != null and is_instance_valid(_btn_action):
			_btn_action.visible = false; _btn_action.mouse_filter = Control.MOUSE_FILTER_IGNORE
		return

	var is_en: bool = Localization != null and Localization.get_language() == Localization.LANG_EN
	var can_trig: bool = bool(_info.get("can_trigger", false))
	var kind: String = str(_info.get("kind", "")).strip_edges().to_lower()
	var title: String = _pick_bilingual("label_vi", "label_en", is_en)
	var hint: String = _pick_bilingual("hint_vi", "hint_en", is_en)
	var action_lbl: String = _resolve_action_label(kind, _pick_bilingual("action_vi", "action_en", is_en), is_en, title)
	var in_debounce: bool = (Time.get_ticks_msec() - _last_press_msec) < ACTION_DEBOUNCE_MSEC

	if _lbl_title != null and is_instance_valid(_lbl_title):
		_lbl_title.text = title
		_lbl_title.add_theme_color_override("font_color", GameTheme.COL_TEXT_GOOD if can_trig else GameTheme.COL_TEXT_AMBER)
	if _lbl_hint != null and is_instance_valid(_lbl_hint):
		_lbl_hint.text = hint; _lbl_hint.visible = not hint.is_empty()
		_lbl_hint.add_theme_color_override("font_color", GameTheme.COL_TEXT_PRIMARY if can_trig else GameTheme.COL_TEXT_MUTED)
	if _btn_action != null and is_instance_valid(_btn_action):
		var variant: String = "amber" if kind == "rest" else ("emerald" if (kind == "repair" or kind == "fuel") else "emerald")
		var sb_n: StyleBox = _sb.get(variant, _sb.get("emerald")) as StyleBox
		var sb_h: StyleBox = _sb.get(variant + "_hl", sb_n) as StyleBox
		for kv: Array in [["normal", sb_n], ["hover", sb_h], ["pressed", sb_h], ["disabled", sb_n]]:
			_btn_action.add_theme_stylebox_override(str(kv[0]), kv[1] as StyleBox)
		_btn_action.text = action_lbl
		_btn_action.visible = can_trig; _btn_action.disabled = (not can_trig) or in_debounce
		_btn_action.mouse_filter = Control.MOUSE_FILTER_STOP if can_trig else Control.MOUSE_FILTER_IGNORE

	_card.self_modulate = Color(1.0, 1.0, 1.0, 0.96 if can_trig else 0.86)
	_card.mouse_filter = Control.MOUSE_FILTER_STOP if can_trig else Control.MOUSE_FILTER_IGNORE
	_card.visible = true; visible = true
	var vp: Vector2 = get_viewport_rect().size
	update_pill_layout(vp if (vp.x > 1.0 and vp.y > 1.0) else _last_vp, null)


func _resolve_action_label(kind: String, raw_lbl: String, is_en: bool, fallback_title: String) -> String:
	var candidate: String = raw_lbl if not raw_lbl.is_empty() else fallback_title
	var f_chk: Font = _font_btn if _font_btn != null else get_theme_default_font()
	var fits: bool = f_chk == null or f_chk.get_string_size(candidate, HORIZONTAL_ALIGNMENT_LEFT, -1, 13).x <= ACTION_BTN_TEXT_MAX_W
	if fits:
		return candidate
	if kind == "fuel":
		return "Refuel Diesel" if is_en else "Đổ Đầy Dầu"
	if kind == "repair":
		return "Repair 100%" if is_en else "Sửa Xe 100%"
	if kind == "rest":
		return "Rest (+6h)" if is_en else "Nghỉ (+6h)"
	return candidate


func _fit_pill_text_sizes(pill_w: float, can_trig: bool) -> void:
	var text_w: float = maxf(120.0, pill_w - 26.0 - ((ACTION_BTN_MIN_W + 10.0) if can_trig else 0.0))
	_fit_label_size(_lbl_title, _font_title, 13, 11, text_w)
	_fit_label_size(_lbl_hint, _font_hint, 12, 9, text_w)


func _fit_label_size(lbl: Label, fnt: Font, base_sz: int, min_sz: int, max_w: float) -> void:
	if lbl == null or not is_instance_valid(lbl) or not lbl.visible or lbl.text.is_empty():
		return
	var f: Font = fnt if fnt != null else get_theme_default_font()
	var sz: int = base_sz
	if f != null:
		while sz > min_sz and f.get_string_size(lbl.text, HORIZONTAL_ALIGNMENT_LEFT, -1, sz).x > max_w:
			sz -= 1
	lbl.add_theme_font_size_override("font_size", sz)


func _pick_bilingual(k_vi: String, k_en: String, is_en: bool) -> String:
	var prim: String = str(_info.get(k_en if is_en else k_vi, "")).strip_edges()
	var sec: String = str(_info.get(k_vi if is_en else k_en, "")).strip_edges()
	return prim if not prim.is_empty() else sec


func _on_action_pressed() -> void:
	if not is_pill_visible() or not bool(_info.get("can_trigger", false)): return
	var now_msec: int = Time.get_ticks_msec()
	if (now_msec - _last_press_msec) < ACTION_DEBOUNCE_MSEC: return
	_last_press_msec = now_msec
	if _btn_action != null and is_instance_valid(_btn_action):
		_btn_action.disabled = true
	set_process(true)
	var trig_id: String = str(_info.get("trigger_id", "")).strip_edges()
	var kind: String = str(_info.get("kind", "")).strip_edges().to_lower()
	if EventBus != null and EventBus.has_signal("field_interact_requested"):
		EventBus.call_deferred("emit_signal", "field_interact_requested", trig_id, kind)


func _on_field_interact_available(active: bool, info: Dictionary) -> void:
	_active = active and not info.is_empty()
	_info = info.duplicate(true) if _active else {}
	var next_tid: String = str(_info.get("trigger_id", "")).strip_edges() if _active else ""
	if not next_tid.is_empty() and next_tid != _last_trigger_id:
		_last_trigger_id = next_tid
		_last_press_msec = -100000
		set_process(false)
	_apply_state()


func _on_language_changed(_lang_code: String) -> void: apply_translations()


func _on_resized() -> void:
	var vp: Vector2 = get_viewport_rect().size
	if vp.x > 1.0 and vp.y > 1.0: update_pill_layout(vp, null)


func _wire_signals(do_connect: bool) -> void:
	if _signals_wired == do_connect: return
	if do_connect and not resized.is_connected(_on_resized): resized.connect(_on_resized)
	elif (not do_connect) and resized.is_connected(_on_resized): resized.disconnect(_on_resized)
	if EventBus != null:
		for pair: Array in [["field_interact_available", _on_field_interact_available], ["language_changed", _on_language_changed]]:
			var sig: String = str(pair[0]); var cb: Callable = pair[1] as Callable
			if not EventBus.has_signal(sig): continue
			if do_connect and not EventBus.is_connected(sig, cb): EventBus.connect(sig, cb)
			elif (not do_connect) and EventBus.is_connected(sig, cb): EventBus.disconnect(sig, cb)
	_signals_wired = do_connect
