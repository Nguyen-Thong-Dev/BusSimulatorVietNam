extends RefCounted

# PauseMenu Trip Summary Strip & Direct-Centered Return-to-Garage Confirmation Dialog (v0.1.23)
# Submodule of ui/PauseMenu.gd (ADR-0007 Thin Facade).
# - Compact 4-column sculpted inset strip: Trip Distance (km/mi), Fuel Used (L),
#   Coach Health (color-coded %) & Infractions count
# - Direct-viewport-centered ConfirmGarageDialog (NO CenterContainer + autowrap Label trap,
#   never mutates PRESET_FULL_RECT dlg.size, hides parent PauseCard while open for < 120 DC,
#   and uses deferred button arming against mobile touch press-through)

const CONFIRM_BASE_W: float = 480.0
const CONFIRM_BASE_H: float = 264.0
const SUMMARY_MIN_H: float = 54.0

var _pause_root: Control = null
var _parent_card: Control = null
var _on_confirmed_cb: Callable = Callable()

var _summary_panel: PanelContainer = null
var _cap_labels: Array[Label] = []
var _val_labels: Array[Label] = []
var _last_summary: Dictionary = {
	"trip_distance_m": 0.0, "fuel_consumed_l": 0.0, "integrity_ratio": 1.0,
	"violation_count": 0, "overspeed_count": 0, "elapsed_drive_sec": 0.0, "start_zone_id": "yard",
}

var _confirm_dlg: Control = null
var _confirm_dim: ColorRect = null
var _confirm_card: PanelContainer = null
var _lbl_confirm_title: Label = null
var _lbl_confirm_body: Label = null
var _btn_cancel: Button = null
var _btn_confirm: Button = null
var _confirm_arm_seq: int = 0

var _owned_styles: Dictionary = {}
var _tracked_panels: Array[PanelContainer] = []
var _tracked_buttons: Array[Button] = []

func build_summary_strip(parent_vbox: VBoxContainer) -> PanelContainer:
	if parent_vbox == null:
		return null
	if not _owned_styles.has("inset"):
		_owned_styles["inset"] = GameTheme.make_skin_panel("inset", 10.0, 5.0)
	_summary_panel = PanelContainer.new()
	_summary_panel.name = "TripSummaryPanel"
	_summary_panel.custom_minimum_size = Vector2(0.0, SUMMARY_MIN_H)
	_summary_panel.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_summary_panel.add_theme_stylebox_override("panel", _owned_styles["inset"] as StyleBox)
	_tracked_panels.append(_summary_panel)
	parent_vbox.add_child(_summary_panel)

	var row: HBoxContainer = HBoxContainer.new()
	row.add_theme_constant_override("separation", 6)
	row.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_summary_panel.add_child(row)

	var col_names: Array[String] = ["DistCol", "FuelCol", "CondCol", "ViolCol"]
	_cap_labels.clear()
	_val_labels.clear()
	for i: int in range(4):
		if i > 0:
			var vsep: ColorRect = ColorRect.new()
			vsep.custom_minimum_size = Vector2(1.0, 32.0)
			vsep.size_flags_vertical = Control.SIZE_SHRINK_CENTER
			vsep.color = Color(0.34, 0.38, 0.46, 0.48)
			vsep.mouse_filter = Control.MOUSE_FILTER_IGNORE
			row.add_child(vsep)
		var col: VBoxContainer = VBoxContainer.new()
		col.name = col_names[i]
		col.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		col.alignment = BoxContainer.ALIGNMENT_CENTER
		col.add_theme_constant_override("separation", 1)
		row.add_child(col)
		var cap: Label = _make_strip_label(col, 11, GameTheme.COL_TEXT_MUTED, false, false)
		var val: Label = _make_strip_label(col, 15, GameTheme.COL_TEXT_PRIMARY, true, true)
		_cap_labels.append(cap)
		_val_labels.append(val)

	apply_translations()
	update_summary(_last_summary)
	return _summary_panel

func build_confirm_dialog(pause_root: Control, parent_card: Control, on_confirmed_cb: Callable) -> void:
	_pause_root = pause_root
	_parent_card = parent_card
	_on_confirmed_cb = on_confirmed_cb
	if _pause_root == null:
		return
	_ensure_confirm_styles()

	_confirm_dlg = Control.new()
	_confirm_dlg.name = "ConfirmGarageDialog"
	_confirm_dlg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_confirm_dlg.mouse_filter = Control.MOUSE_FILTER_STOP
	_confirm_dlg.visible = false
	_pause_root.add_child(_confirm_dlg)

	_confirm_dim = ColorRect.new()
	_confirm_dim.name = "ConfirmBackdrop"
	_confirm_dim.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_confirm_dim.color = Color(0.02, 0.03, 0.045, 0.76)
	_confirm_dim.mouse_filter = Control.MOUSE_FILTER_STOP
	_confirm_dlg.add_child(_confirm_dim)

	_confirm_card = PanelContainer.new()
	_confirm_card.name = "ConfirmGarageCard"
	_confirm_card.custom_minimum_size = Vector2(CONFIRM_BASE_W, CONFIRM_BASE_H)
	_confirm_card.size = Vector2(CONFIRM_BASE_W, CONFIRM_BASE_H)
	_confirm_card.add_theme_stylebox_override("panel", _owned_styles["card"] as StyleBox)
	_tracked_panels.append(_confirm_card)
	_confirm_dlg.add_child(_confirm_card)

	var vbox: VBoxContainer = VBoxContainer.new()
	vbox.add_theme_constant_override("separation", 12)
	_confirm_card.add_child(vbox)

	var inner_w: float = CONFIRM_BASE_W - 56.0
	_lbl_confirm_title = _make_wrap_label(vbox, "ConfirmGarageTitle", 19, GameTheme.COL_TEXT_AMBER, true, true, HORIZONTAL_ALIGNMENT_CENTER, inner_w)
	var rule: ColorRect = ColorRect.new()
	rule.custom_minimum_size = Vector2(0.0, 2.0)
	rule.color = GameTheme.COL_AMBER
	rule.mouse_filter = Control.MOUSE_FILTER_IGNORE
	vbox.add_child(rule)
	_lbl_confirm_body = _make_wrap_label(vbox, "ConfirmGarageBody", 15, GameTheme.COL_TEXT_PRIMARY, false, false, HORIZONTAL_ALIGNMENT_LEFT, inner_w)
	_lbl_confirm_body.size_flags_vertical = Control.SIZE_EXPAND_FILL

	var ftr: HBoxContainer = HBoxContainer.new()
	ftr.add_theme_constant_override("separation", 10)
	vbox.add_child(ftr)
	_btn_cancel = _make_btn("ConfirmGarageCancelButton", "steel", "steel_hover", 136.0, 50.0, 15, false, _on_cancel_pressed)
	ftr.add_child(_btn_cancel)
	_btn_confirm = _make_btn("ConfirmGarageYesButton", "crimson", "crimson_hover", 168.0, 50.0, 15, true, _on_confirm_pressed)
	ftr.add_child(_btn_confirm)

	apply_translations()
	recenter_confirm(_resolve_viewport_size(Vector2.ZERO))

func update_summary(summary: Dictionary) -> void:
	if not summary.is_empty():
		_last_summary = summary.duplicate()
	if _val_labels.size() < 4:
		return
	var dist_km: float = maxf(float(_last_summary.get("trip_distance_m", 0.0)), 0.0) * 0.001
	var use_mph: bool = (ProfileState != null and str(ProfileState.speed_unit).strip_edges().to_lower() == "mph")
	_val_labels[0].text = ("%.2f mi" % (dist_km * GameConstants.KM_TO_MILES)) if use_mph else ("%.2f km" % dist_km)
	_val_labels[0].add_theme_color_override("font_color", GameTheme.COL_TEXT_PRIMARY)

	var fuel_l: float = maxf(float(_last_summary.get("fuel_consumed_l", 0.0)), 0.0)
	_val_labels[1].text = "%.1f L" % fuel_l
	_val_labels[1].add_theme_color_override("font_color", GameTheme.COL_TEXT_AMBER)

	var integ: float = clampf(float(_last_summary.get("integrity_ratio", 1.0)), 0.0, 1.0)
	_val_labels[2].text = "%d%%" % int(round(integ * 100.0))
	var cond_col: Color = GameTheme.COL_TEXT_DANGER if integ < GameConstants.HEAVY_DAMAGE_WARN_RATIO else (GameTheme.COL_TEXT_WARN if integ < 0.70 else GameTheme.COL_TEXT_GOOD)
	_val_labels[2].add_theme_color_override("font_color", cond_col)

	var viol: int = maxi(int(_last_summary.get("violation_count", 0)), 0)
	_val_labels[3].text = "%d" % viol
	_val_labels[3].add_theme_color_override("font_color", GameTheme.COL_TEXT_GOOD if viol == 0 else GameTheme.COL_TEXT_DANGER)

func open_confirm(vp: Vector2) -> void:
	if _confirm_dlg == null or not is_instance_valid(_confirm_dlg):
		return
	_confirm_arm_seq += 1
	var seq: int = _confirm_arm_seq
	_set_confirm_buttons_filter(Control.MOUSE_FILTER_IGNORE)
	apply_translations()
	if _parent_card != null and is_instance_valid(_parent_card):
		_parent_card.visible = false
	_confirm_dlg.visible = true
	recenter_confirm(vp)
	if _pause_root != null and is_instance_valid(_pause_root) and _pause_root.get_viewport() != null:
		_pause_root.get_viewport().gui_release_focus()
	GameTheme.emit_ui_sfx("ui_click")
	call_deferred("_arm_confirm_buttons", seq)

func close_confirm() -> void:
	_confirm_arm_seq += 1
	if _confirm_dlg != null and is_instance_valid(_confirm_dlg):
		_confirm_dlg.visible = false
	if _parent_card != null and is_instance_valid(_parent_card):
		_parent_card.visible = true

func is_confirm_open() -> bool:
	return _confirm_dlg != null and is_instance_valid(_confirm_dlg) and _confirm_dlg.visible

func confirm_now() -> void:
	_confirm_arm_seq += 1
	if _confirm_dlg != null and is_instance_valid(_confirm_dlg):
		_confirm_dlg.visible = false
	if _parent_card != null and is_instance_valid(_parent_card):
		_parent_card.visible = true
	if _on_confirmed_cb.is_valid():
		_on_confirmed_cb.call()

func get_confirm_card_rect() -> Rect2:
	if _confirm_card != null and is_instance_valid(_confirm_card):
		return _confirm_card.get_global_rect()
	return Rect2()

func apply_translations() -> void:
	var cap_keys: Array[String] = ["pause_trip_dist", "pause_trip_fuel", "pause_trip_cond", "pause_trip_viol"]
	for i: int in range(mini(_cap_labels.size(), cap_keys.size())):
		if _cap_labels[i] != null and is_instance_valid(_cap_labels[i]):
			_cap_labels[i].text = _loc(cap_keys[i])
	update_summary(_last_summary)
	if _lbl_confirm_title != null and is_instance_valid(_lbl_confirm_title):
		_lbl_confirm_title.text = _loc("pause_confirm_garage_title")
	if _lbl_confirm_body != null and is_instance_valid(_lbl_confirm_body):
		_lbl_confirm_body.text = _loc("pause_confirm_garage_body")
	if _btn_cancel != null and is_instance_valid(_btn_cancel):
		_btn_cancel.text = _loc("menu_cancel")
	if _btn_confirm != null and is_instance_valid(_btn_confirm):
		_btn_confirm.text = _loc("pause_confirm_garage_yes")

func recenter_confirm(vp: Vector2) -> void:
	if _confirm_card == null or not is_instance_valid(_confirm_card):
		return
	var safe_vp: Vector2 = _resolve_viewport_size(vp)
	var card_w: float = clampf(minf(CONFIRM_BASE_W, safe_vp.x - 48.0), 320.0, CONFIRM_BASE_W)
	var card_h: float = clampf(minf(CONFIRM_BASE_H, safe_vp.y - 48.0), 220.0, CONFIRM_BASE_H)
	var clamped: Vector2 = Vector2(card_w, card_h)
	var inner_w: float = maxf(200.0, card_w - 56.0)
	if _lbl_confirm_title != null and is_instance_valid(_lbl_confirm_title):
		_lbl_confirm_title.custom_minimum_size = Vector2(inner_w, 0.0)
	if _lbl_confirm_body != null and is_instance_valid(_lbl_confirm_body):
		_lbl_confirm_body.custom_minimum_size = Vector2(inner_w, 0.0)
	_confirm_card.custom_minimum_size = clamped
	_confirm_card.size = clamped
	_confirm_card.position = ((safe_vp - clamped) * 0.5).floor()

func cleanup() -> void:
	_confirm_arm_seq += 1
	for b: Button in _tracked_buttons:
		if b != null and is_instance_valid(b):
			for conn: Dictionary in b.pressed.get_connections():
				b.pressed.disconnect(conn["callable"])
			b.icon = null
			for k: String in ["normal", "hover", "pressed", "disabled"]:
				b.remove_theme_stylebox_override(k)
	for p: PanelContainer in _tracked_panels:
		if p != null and is_instance_valid(p):
			p.remove_theme_stylebox_override("panel")
	_tracked_buttons.clear(); _tracked_panels.clear()
	_cap_labels.clear(); _val_labels.clear(); _owned_styles.clear()
	_on_confirmed_cb = Callable()
	_pause_root = null; _parent_card = null; _summary_panel = null
	_confirm_dlg = null; _confirm_dim = null; _confirm_card = null
	_lbl_confirm_title = null; _lbl_confirm_body = null
	_btn_cancel = null; _btn_confirm = null

func _ensure_confirm_styles() -> void:
	if not _owned_styles.has("card"):
		_owned_styles["card"] = GameTheme.make_skin_panel("matte", 22.0, 18.0)
	for k: String in ["steel", "steel_hover", "crimson", "crimson_hover"]:
		if not _owned_styles.has(k):
			_owned_styles[k] = GameTheme.make_skin_button(k, 12.0, 8.0)

func _make_strip_label(parent: Control, font_sz: int, col: Color, use_disp: bool, bold: bool) -> Label:
	var lbl: Label = Label.new()
	lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	lbl.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	lbl.clip_text = true
	lbl.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	GameTheme.style_label(lbl, font_sz, col, use_disp, bold)
	parent.add_child(lbl)
	return lbl

func _make_wrap_label(parent: Control, node_name: String, font_sz: int, col: Color, use_disp: bool, bold: bool, align: HorizontalAlignment, min_w: float) -> Label:
	var lbl: Label = Label.new()
	lbl.name = node_name
	lbl.horizontal_alignment = align
	lbl.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	lbl.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	lbl.custom_minimum_size = Vector2(min_w, 0.0)
	GameTheme.style_label(lbl, font_sz, col, use_disp, bold)
	parent.add_child(lbl)
	return lbl

func _make_btn(node_name: String, n_key: String, h_key: String, min_w: float, min_h: float, font_sz: int, use_disp: bool, cb: Callable) -> Button:
	var btn: Button = Button.new()
	btn.name = node_name
	btn.custom_minimum_size = Vector2(min_w, min_h)
	btn.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	btn.clip_text = true
	btn.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	GameTheme.style_button_fonts(btn, font_sz, use_disp, true, Color.WHITE)
	var sb_n: StyleBox = _owned_styles[n_key] as StyleBox
	var sb_h: StyleBox = _owned_styles[h_key] as StyleBox
	for kv: Array in [["normal", sb_n], ["hover", sb_h], ["pressed", sb_h], ["disabled", sb_n]]:
		btn.add_theme_stylebox_override(kv[0], kv[1])
	if cb.is_valid():
		btn.pressed.connect(cb)
	_tracked_buttons.append(btn)
	return btn

func _set_confirm_buttons_filter(filter_mode: Control.MouseFilter) -> void:
	if _btn_cancel != null and is_instance_valid(_btn_cancel):
		_btn_cancel.mouse_filter = filter_mode
	if _btn_confirm != null and is_instance_valid(_btn_confirm):
		_btn_confirm.mouse_filter = filter_mode

func _arm_confirm_buttons(seq: int) -> void:
	if seq != _confirm_arm_seq or not is_confirm_open():
		return
	_set_confirm_buttons_filter(Control.MOUSE_FILTER_STOP)

func _resolve_viewport_size(vp_in: Vector2) -> Vector2:
	if vp_in.x > 1.0 and vp_in.y > 1.0:
		return vp_in
	if _pause_root != null and is_instance_valid(_pause_root):
		var cur: Vector2 = _pause_root.get_viewport_rect().size
		if cur.x > 1.0 and cur.y > 1.0:
			return cur
	return Vector2(1280.0, 720.0)

func _on_cancel_pressed() -> void:
	GameTheme.emit_ui_sfx("ui_back")
	close_confirm()

func _on_confirm_pressed() -> void:
	confirm_now()

func _loc(key: String) -> String:
	return Localization.t(key) if Localization != null else key
