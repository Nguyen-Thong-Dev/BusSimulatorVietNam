extends Control

# Live Translucent 1P Seat & Dual Mirror Floating Adjuster Panel (v0.1.19)
# - Docked bottom-center (~480x254px) with satin-glass backdrop (0.92 alpha) so windshield,
#   steering wheel, Left Mirror & Right Mirror remain 100% unobstructed while adjusting.
# - 3 Tabs: 1P Seat (X/Y/Z/Pitch/FOV), Left Mirror (Yaw/Pitch), Right Mirror (auto glance + Yaw/Pitch).
# - Auto-saves every nudge to ProfileState, pushes live to CameraRig, strict 0-Emoji & 0-orphan leaks.

signal panel_visibility_changed(is_open: bool)

const TAB_SEAT: int = 0
const TAB_MIRROR_L: int = 1
const TAB_MIRROR_R: int = 2
const PANEL_WIDTH: float = 480.0
const PANEL_HEIGHT: float = 254.0

const STEP_SEAT_POS_M: float = 0.02
const STEP_SEAT_PITCH_DEG: float = 1.5
const STEP_SEAT_FOV_DEG: float = 2.0
const STEP_MIRROR_DEG: float = 1.5

var _cam_rig: Node = null
var _active_tab: int = TAB_SEAT
var _card: PanelContainer = null
var _seat_page: GridContainer = null
var _mirror_page: HBoxContainer = null
var _tab_btns: Array[Button] = []
var _all_buttons: Array[Button] = []
var _all_panels: Array[PanelContainer] = []
var _seat_axis_labels: Dictionary = {}
var _seat_val_labels: Dictionary = {}
var _ui: Dictionary = {}
var _sb: Dictionary = {}

func _ready() -> void:
	process_mode = Node.PROCESS_MODE_PAUSABLE
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	visible = false
	_init_styles()
	_build_ui()
	_wire_signals(true)
	apply_translations()
	_refresh_values()
	update_panel_layout(get_viewport_rect().size)

func _exit_tree() -> void:
	cleanup()

func cleanup() -> void:
	if visible:
		visible = false
		_push_mirror_preview_mode("")
	_wire_signals(false)
	for pnl: PanelContainer in _all_panels:
		if pnl != null and is_instance_valid(pnl):
			pnl.remove_theme_stylebox_override("panel")
	for btn: Button in _all_buttons:
		if btn != null and is_instance_valid(btn):
			for conn: Dictionary in btn.pressed.get_connections():
				btn.pressed.disconnect(conn["callable"])
			btn.icon = null
			for st: String in ["normal", "hover", "pressed", "disabled"]:
				btn.remove_theme_stylebox_override(st)
	_all_panels.clear(); _all_buttons.clear(); _tab_btns.clear()
	_seat_axis_labels.clear(); _seat_val_labels.clear(); _ui.clear(); _sb.clear()
	_cam_rig = null; _card = null; _seat_page = null; _mirror_page = null

func open_panel(cam_rig: Node) -> void:
	_cam_rig = cam_rig
	if _cam_rig != null and is_instance_valid(_cam_rig):
		if _cam_rig.has_method("get_camera_mode") and int(_cam_rig.call("get_camera_mode")) != GameConstants.CameraMode.COCKPIT_1P:
			if _cam_rig.has_method("set_camera_mode"):
				_cam_rig.call("set_camera_mode", GameConstants.CameraMode.COCKPIT_1P)
	# Defensively disarm buttons & clear focus during opening input flush (SCEN-v0.1.19-P0-01)
	for btn: Button in _all_buttons:
		if btn != null and is_instance_valid(btn):
			btn.mouse_filter = Control.MOUSE_FILTER_IGNORE
	if get_viewport() != null:
		get_viewport().gui_release_focus()
	visible = true
	apply_translations()
	update_panel_layout(get_viewport_rect().size)
	select_tab(_active_tab)
	call_deferred("_arm_panel_buttons")
	panel_visibility_changed.emit(true)

func _arm_panel_buttons() -> void:
	if not visible or not is_inside_tree():
		return
	for btn: Button in _all_buttons:
		if btn != null and is_instance_valid(btn):
			btn.mouse_filter = Control.MOUSE_FILTER_STOP

func close_panel() -> void:
	var was_open: bool = visible
	visible = false
	for btn: Button in _all_buttons:
		if btn != null and is_instance_valid(btn):
			btn.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_push_mirror_preview_mode("")
	if was_open:
		panel_visibility_changed.emit(false)

func is_panel_open() -> bool:
	return visible

func get_panel_rect() -> Rect2:
	return Rect2(_card.position, _card.size) if (visible and _card != null and is_instance_valid(_card)) else Rect2()

func is_point_inside(pos: Vector2) -> bool:
	return visible and get_panel_rect().has_point(pos)

func select_tab(tab_idx: int) -> void:
	_active_tab = clampi(tab_idx, TAB_SEAT, TAB_MIRROR_R)
	if _seat_page != null: _seat_page.visible = (_active_tab == TAB_SEAT)
	if _mirror_page != null: _mirror_page.visible = (_active_tab != TAB_SEAT)
	for i: int in range(_tab_btns.size()):
		var b: Button = _tab_btns[i]
		var on: bool = (i == _active_tab)
		b.add_theme_stylebox_override("normal", _sb["tab_on" if on else "steel"] as StyleBox)
		b.add_theme_stylebox_override("hover", _sb["tab_on_hl" if on else "steel_hl"] as StyleBox)
		b.add_theme_stylebox_override("pressed", _sb["tab_on_hl" if on else "steel_prs"] as StyleBox)
		b.add_theme_stylebox_override("disabled", _sb["tab_on" if on else "steel"] as StyleBox)
	_refresh_values()
	if visible:
		_push_mirror_preview_mode("left" if _active_tab == TAB_MIRROR_L else ("right" if _active_tab == TAB_MIRROR_R else "seat"))

func update_panel_layout(vp: Vector2) -> void:
	if _card == null or not is_instance_valid(_card) or vp.x <= 1.0 or vp.y <= 1.0:
		return
	var pad_b: float = 14.0
	if OS.has_feature("mobile") and DisplayServer.get_name() != "headless":
		var win_sz: Vector2i = DisplayServer.window_get_size()
		var safe: Rect2i = DisplayServer.get_display_safe_area()
		if win_sz.y > 0 and safe.size.y > 0:
			pad_b = maxf(14.0, clampf(float(win_sz.y - safe.end.y) * (vp.y / float(win_sz.y)), 0.0, vp.y * 0.08) + 8.0)
	var w: float = minf(PANEL_WIDTH, vp.x - 24.0)
	var h: float = minf(PANEL_HEIGHT, vp.y - pad_b - 24.0)
	var eff_h: float = maxf(h, _card.get_combined_minimum_size().y)
	_card.size = Vector2(w, eff_h)
	_card.position = Vector2((vp.x - w) * 0.5, vp.y - eff_h - pad_b)

func apply_translations() -> void:
	if _tab_btns.size() == 3:
		_tab_btns[0].text = _loc("seat_tab_seat", "Ghế 1P")
		_tab_btns[1].text = _loc("seat_tab_mirror_l", "Gương Trái")
		_tab_btns[2].text = _loc("seat_tab_mirror_r", "Gương Phải")
	var key_map: Dictionary = {
		"fb": ["seat_pos_fb", "Tiến / Lùi"], "ud": ["seat_pos_ud", "Cao / Thấp"],
		"lr": ["seat_pos_lr", "Trái / Phải"], "pitch": ["seat_pitch", "Ngước / Cúi"],
		"fov": ["seat_fov", "Góc Rộng FOV"],
	}
	for k: String in key_map.keys():
		if _seat_axis_labels.has(k):
			var pair: Array = key_map[k] as Array
			(_seat_axis_labels[k] as Label).text = _loc(str(pair[0]), str(pair[1]))
	var en: bool = _is_en()
	_set_txt("seat_badge", _loc("hud_cam_1p", "Buồng Lái 1P"))
	_set_txt("mir_up", "Up" if en else "Lên")
	_set_txt("mir_down", "Down" if en else "Xuống")
	_set_txt("mir_left", "Left" if en else "Trái")
	_set_txt("mir_right", "Right" if en else "Phải")
	_set_txt("mir_pitch_name", _loc("mirror_pitch", "Nâng / Hạ Gương"))
	_set_txt("mir_yaw_name", _loc("mirror_yaw", "Xoay Trái / Phải"))
	_set_txt("btn_reset", _loc("seat_reset_tab", "Mặc Định"))
	_set_txt("btn_done", _loc("seat_done", "Xong"))
	_refresh_values()

func _init_styles() -> void:
	_sb = {
		"card": GameTheme.make_skin_panel("glass_card", 14.0, 10.0),
		"inset": GameTheme.make_skin_panel("inset", 8.0, 4.0),
		"tab_on": GameTheme.make_skin_button("amber", 10.0, 6.0),
		"tab_on_hl": GameTheme.make_skin_button("amber_hover", 10.0, 6.0),
		"steel": GameTheme.make_skin_button("steel", 8.0, 4.0),
		"steel_hl": GameTheme.make_skin_button("steel_hover", 8.0, 4.0),
		"steel_prs": GameTheme.make_skin_button("steel_pressed", 8.0, 4.0),
		"done": GameTheme.make_skin_button("emerald", 14.0, 6.0),
		"done_hl": GameTheme.make_skin_button("emerald_hover", 14.0, 6.0),
	}

func _build_ui() -> void:
	_card = PanelContainer.new()
	_card.name = "SeatMirrorCard"
	_card.mouse_filter = Control.MOUSE_FILTER_STOP
	_card.self_modulate = Color(1.0, 1.0, 1.0, 0.92)
	_card.custom_minimum_size = Vector2(PANEL_WIDTH, PANEL_HEIGHT)
	_card.add_theme_stylebox_override("panel", _sb["card"] as StyleBox)
	_all_panels.append(_card)
	add_child(_card)

	var vbox: VBoxContainer = VBoxContainer.new()
	vbox.add_theme_constant_override("separation", 6)
	_card.add_child(vbox)

	# 1. 3 Thumb-Friendly Tab Buttons (44px tall)
	var tab_row: HBoxContainer = HBoxContainer.new()
	tab_row.add_theme_constant_override("separation", 6)
	vbox.add_child(tab_row)
	for ti: int in range(3):
		var tb: Button = _make_btn("", "steel", 96.0, 44.0, 14, true)
		tb.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		tb.pressed.connect(_on_tab_pressed.bind(ti))
		tab_row.add_child(tb)
		_tab_btns.append(tb)

	# 2. Tab 0: 2-Column Compact Stepper Grid for All 5 1P Seat Axes
	_seat_page = GridContainer.new()
	_seat_page.name = "SeatPage"; _seat_page.columns = 2
	_seat_page.custom_minimum_size = Vector2(0.0, 136.0)
	_seat_page.add_theme_constant_override("h_separation", 10)
	_seat_page.add_theme_constant_override("v_separation", 6)
	vbox.add_child(_seat_page)
	for axis_key: String in ["fb", "ud", "lr", "pitch", "fov"]:
		_add_seat_stepper(axis_key)

	var badge_box: PanelContainer = PanelContainer.new()
	badge_box.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	badge_box.custom_minimum_size = Vector2(0.0, 40.0)
	badge_box.add_theme_stylebox_override("panel", _sb["inset"] as StyleBox)
	_all_panels.append(badge_box); _seat_page.add_child(badge_box)
	var badge_lbl: Label = _make_lbl(12, GameTheme.COL_TEXT_AMBER, true, HORIZONTAL_ALIGNMENT_CENTER)
	badge_lbl.clip_text = true
	badge_box.add_child(badge_lbl); _ui["seat_badge"] = badge_lbl

	# 3. Tab 1 & Tab 2: 4-Way Mirror Directional Stepper Pad + Live Degree Readout
	_mirror_page = HBoxContainer.new()
	_mirror_page.name = "MirrorPage"; _mirror_page.visible = false
	_mirror_page.custom_minimum_size = Vector2(0.0, 136.0)
	_mirror_page.add_theme_constant_override("separation", 14)
	vbox.add_child(_mirror_page)

	var dpad: GridContainer = GridContainer.new()
	dpad.columns = 3
	dpad.add_theme_constant_override("h_separation", 4); dpad.add_theme_constant_override("v_separation", 2)
	_mirror_page.add_child(dpad)
	_add_dpad_cell(dpad, "", 0.0, 0.0)
	_add_dpad_cell(dpad, "mir_up", 0.0, STEP_MIRROR_DEG)
	_add_dpad_cell(dpad, "", 0.0, 0.0)
	_add_dpad_cell(dpad, "mir_left", -STEP_MIRROR_DEG, 0.0)
	var c_lbl: Label = _make_lbl(15, GameTheme.COL_TEXT_AMBER, true, HORIZONTAL_ALIGNMENT_CENTER)
	c_lbl.custom_minimum_size = Vector2(56.0, 44.0)
	dpad.add_child(c_lbl); _ui["mir_center"] = c_lbl
	_add_dpad_cell(dpad, "mir_right", STEP_MIRROR_DEG, 0.0)
	_add_dpad_cell(dpad, "", 0.0, 0.0)
	_add_dpad_cell(dpad, "mir_down", 0.0, -STEP_MIRROR_DEG)
	_add_dpad_cell(dpad, "", 0.0, 0.0)

	var r_col: VBoxContainer = VBoxContainer.new()
	r_col.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	r_col.alignment = BoxContainer.ALIGNMENT_CENTER
	r_col.add_theme_constant_override("separation", 8)
	_mirror_page.add_child(r_col)
	_ui["mir_title"] = _make_lbl(15, GameTheme.COL_TEXT_AMBER, true)
	r_col.add_child(_ui["mir_title"] as Label)

	var mir_box: PanelContainer = PanelContainer.new()
	mir_box.add_theme_stylebox_override("panel", _sb["inset"] as StyleBox)
	_all_panels.append(mir_box); r_col.add_child(mir_box)
	var mir_rows: VBoxContainer = VBoxContainer.new()
	mir_rows.add_theme_constant_override("separation", 6)
	mir_box.add_child(mir_rows)
	for rk: Array in [["mir_pitch_name", "mir_pitch_val"], ["mir_yaw_name", "mir_yaw_val"]]:
		var hb: HBoxContainer = HBoxContainer.new()
		mir_rows.add_child(hb)
		var ln: Label = _make_lbl(13, GameTheme.COL_TEXT_MUTED, false)
		ln.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		var lv: Label = _make_lbl(14, GameTheme.COL_TEXT_PRIMARY, true)
		hb.add_child(ln); hb.add_child(lv)
		_ui[str(rk[0])] = ln; _ui[str(rk[1])] = lv

	# 4. Footer Row: Reset Current Tab + Emerald Done Button
	var foot: HBoxContainer = HBoxContainer.new()
	foot.add_theme_constant_override("separation", 10)
	vbox.add_child(foot)
	var b_rst: Button = _make_btn("", "steel", 140.0, 42.0, 14, true)
	b_rst.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	b_rst.pressed.connect(_on_reset_pressed); foot.add_child(b_rst); _ui["btn_reset"] = b_rst
	var b_done: Button = _make_btn("", "done", 160.0, 42.0, 15, true)
	b_done.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	b_done.pressed.connect(_on_done_pressed); foot.add_child(b_done); _ui["btn_done"] = b_done

func _add_dpad_cell(dpad: GridContainer, key: String, dyaw: float, dpitch: float) -> void:
	if key.is_empty():
		var sp: Control = Control.new()
		sp.custom_minimum_size = Vector2(64.0, 44.0); sp.mouse_filter = Control.MOUSE_FILTER_IGNORE
		dpad.add_child(sp); return
	var b: Button = _make_btn("", "steel", 64.0, 44.0, 13, true)
	b.pressed.connect(_on_mirror_nudge.bind(dyaw, dpitch))
	dpad.add_child(b); _ui[key] = b

func _add_seat_stepper(axis_key: String) -> void:
	var row: HBoxContainer = HBoxContainer.new()
	row.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	row.add_theme_constant_override("separation", 4)
	_seat_page.add_child(row)
	var b_m: Button = _make_btn("-", "steel", 44.0, 40.0, 18, true)
	b_m.pressed.connect(_on_seat_nudge.bind(axis_key, -1.0)); row.add_child(b_m)
	var mid: VBoxContainer = VBoxContainer.new()
	mid.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	mid.alignment = BoxContainer.ALIGNMENT_CENTER; mid.add_theme_constant_override("separation", 0)
	row.add_child(mid)
	_seat_axis_labels[axis_key] = _make_lbl(11, GameTheme.COL_TEXT_MUTED, false, HORIZONTAL_ALIGNMENT_CENTER)
	_seat_val_labels[axis_key] = _make_lbl(13, GameTheme.COL_TEXT_PRIMARY, true, HORIZONTAL_ALIGNMENT_CENTER)
	mid.add_child(_seat_axis_labels[axis_key] as Label); mid.add_child(_seat_val_labels[axis_key] as Label)
	var b_p: Button = _make_btn("+", "steel", 44.0, 40.0, 18, true)
	b_p.pressed.connect(_on_seat_nudge.bind(axis_key, 1.0)); row.add_child(b_p)

func _make_btn(txt: String, kind: String, mw: float, mh: float, fs: int, use_disp: bool) -> Button:
	var b: Button = Button.new()
	b.text = txt; b.custom_minimum_size = Vector2(mw, mh)
	GameTheme.style_button_fonts(b, fs, use_disp, true, GameTheme.COL_TEXT_PRIMARY)
	var sb_n: StyleBox = _sb["done" if kind == "done" else "steel"] as StyleBox
	var sb_h: StyleBox = _sb["done_hl" if kind == "done" else "steel_hl"] as StyleBox
	var sb_p: StyleBox = _sb["done_hl" if kind == "done" else "steel_prs"] as StyleBox
	b.add_theme_stylebox_override("normal", sb_n); b.add_theme_stylebox_override("hover", sb_h)
	b.add_theme_stylebox_override("pressed", sb_p); b.add_theme_stylebox_override("disabled", sb_n)
	_all_buttons.append(b)
	return b

func _make_lbl(fs: int, col: Color, use_disp: bool, h_align: HorizontalAlignment = HORIZONTAL_ALIGNMENT_LEFT) -> Label:
	var l: Label = Label.new()
	l.horizontal_alignment = h_align; l.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	GameTheme.style_label(l, fs, col, use_disp, true)
	return l

func _set_txt(key: String, txt: String) -> void:
	var ctrl: Variant = _ui.get(key, null)
	if ctrl is Label: (ctrl as Label).text = txt
	elif ctrl is Button: (ctrl as Button).text = txt

func _wire_signals(do_connect: bool) -> void:
	if do_connect:
		if not resized.is_connected(_on_resized): resized.connect(_on_resized)
		if EventBus != null and not EventBus.language_changed.is_connected(_on_language_changed):
			EventBus.language_changed.connect(_on_language_changed)
	else:
		if resized.is_connected(_on_resized): resized.disconnect(_on_resized)
		if EventBus != null and EventBus.language_changed.is_connected(_on_language_changed):
			EventBus.language_changed.disconnect(_on_language_changed)

func _on_resized() -> void: update_panel_layout(get_viewport_rect().size)
func _on_language_changed(_lang: String) -> void: apply_translations()
func _on_tab_pressed(tab_idx: int) -> void: GameTheme.emit_ui_sfx("ui_tab"); select_tab(tab_idx)
func _on_done_pressed() -> void: GameTheme.emit_ui_sfx("ui_confirm"); close_panel()

func _on_seat_nudge(axis_key: String, dir_sign: float) -> void:
	if ProfileState == null: return
	match axis_key:
		"fb": # Forward is -Z in Godot local space: "+" (Tiến) decreases Z, "-" (Lùi) increases Z
			ProfileState.seat_offset_z_m = clampf(ProfileState.seat_offset_z_m - dir_sign * STEP_SEAT_POS_M, -GameConstants.SEAT_OFFSET_Z_MAX_M, GameConstants.SEAT_OFFSET_Z_MAX_M)
		"ud":
			ProfileState.seat_offset_y_m = clampf(ProfileState.seat_offset_y_m + dir_sign * STEP_SEAT_POS_M, -GameConstants.SEAT_OFFSET_Y_MAX_M, GameConstants.SEAT_OFFSET_Y_MAX_M)
		"lr":
			ProfileState.seat_offset_x_m = clampf(ProfileState.seat_offset_x_m + dir_sign * STEP_SEAT_POS_M, -GameConstants.SEAT_OFFSET_X_MAX_M, GameConstants.SEAT_OFFSET_X_MAX_M)
		"pitch":
			ProfileState.seat_pitch_offset_deg = clampf(ProfileState.seat_pitch_offset_deg + dir_sign * STEP_SEAT_PITCH_DEG, -GameConstants.SEAT_PITCH_OFFSET_MAX_DEG, GameConstants.SEAT_PITCH_OFFSET_MAX_DEG)
		"fov":
			ProfileState.seat_fov_deg = clampf(ProfileState.seat_fov_deg + dir_sign * STEP_SEAT_FOV_DEG, GameConstants.SEAT_FOV_MIN_DEG, GameConstants.SEAT_FOV_MAX_DEG)
	_apply_and_save("ui_click")

func _on_mirror_nudge(delta_yaw: float, delta_pitch: float) -> void:
	if ProfileState == null: return
	if _active_tab == TAB_MIRROR_L:
		ProfileState.mirror_l_yaw_offset_deg = clampf(ProfileState.mirror_l_yaw_offset_deg + delta_yaw, -GameConstants.MIRROR_YAW_OFFSET_MAX_DEG, GameConstants.MIRROR_YAW_OFFSET_MAX_DEG)
		ProfileState.mirror_l_pitch_offset_deg = clampf(ProfileState.mirror_l_pitch_offset_deg + delta_pitch, -GameConstants.MIRROR_PITCH_OFFSET_MAX_DEG, GameConstants.MIRROR_PITCH_OFFSET_MAX_DEG)
	elif _active_tab == TAB_MIRROR_R:
		ProfileState.mirror_r_yaw_offset_deg = clampf(ProfileState.mirror_r_yaw_offset_deg + delta_yaw, -GameConstants.MIRROR_YAW_OFFSET_MAX_DEG, GameConstants.MIRROR_YAW_OFFSET_MAX_DEG)
		ProfileState.mirror_r_pitch_offset_deg = clampf(ProfileState.mirror_r_pitch_offset_deg + delta_pitch, -GameConstants.MIRROR_PITCH_OFFSET_MAX_DEG, GameConstants.MIRROR_PITCH_OFFSET_MAX_DEG)
	_apply_and_save("ui_click")

func _on_reset_pressed() -> void:
	if ProfileState == null: return
	if _active_tab == TAB_SEAT: ProfileState.reset_seat_view_defaults()
	elif _active_tab == TAB_MIRROR_L: ProfileState.reset_mirror_angles_defaults("left")
	else: ProfileState.reset_mirror_angles_defaults("right")
	_apply_and_save("ui_toggle")

func _apply_and_save(sfx_id: String) -> void:
	if _cam_rig != null and is_instance_valid(_cam_rig) and _cam_rig.has_method("apply_profile_camera_settings"):
		_cam_rig.call("apply_profile_camera_settings")
	if ProfileState != null: ProfileState.save_profile()
	_refresh_values()
	GameTheme.emit_ui_sfx(sfx_id)

func _push_mirror_preview_mode(side_mode: String) -> void:
	if _cam_rig != null and is_instance_valid(_cam_rig) and _cam_rig.has_method("set_mirror_adjust_preview"):
		_cam_rig.call("set_mirror_adjust_preview", side_mode)

func _refresh_values() -> void:
	if ProfileState == null: return
	if _seat_val_labels.has("fb"): (_seat_val_labels["fb"] as Label).text = _fmt_cm(-ProfileState.seat_offset_z_m)
	if _seat_val_labels.has("ud"): (_seat_val_labels["ud"] as Label).text = _fmt_cm(ProfileState.seat_offset_y_m)
	if _seat_val_labels.has("lr"): (_seat_val_labels["lr"] as Label).text = _fmt_cm(ProfileState.seat_offset_x_m)
	if _seat_val_labels.has("pitch"): (_seat_val_labels["pitch"] as Label).text = _fmt_deg(ProfileState.seat_pitch_offset_deg)
	if _seat_val_labels.has("fov"): (_seat_val_labels["fov"] as Label).text = "%d°" % int(round(ProfileState.seat_fov_deg))
	var is_left: bool = (_active_tab == TAB_MIRROR_L)
	_set_txt("mir_center", "L" if is_left else "R")
	_set_txt("mir_title", _loc("seat_tab_mirror_l", "Gương Trái") if is_left else _loc("seat_tab_mirror_r", "Gương Phải"))
	_set_txt("mir_pitch_val", _fmt_deg(ProfileState.mirror_l_pitch_offset_deg if is_left else ProfileState.mirror_r_pitch_offset_deg))
	_set_txt("mir_yaw_val", _fmt_deg(ProfileState.mirror_l_yaw_offset_deg if is_left else ProfileState.mirror_r_yaw_offset_deg))

func _fmt_cm(meters: float) -> String:
	var cm: int = int(round(meters * 100.0))
	return ("+%d cm" % cm) if cm > 0 else (("%d cm" % cm) if cm < 0 else "0 cm")

func _fmt_deg(deg_val: float) -> String:
	return "0.0°" if absf(deg_val) < 0.05 else ("%+.1f°" % deg_val)

func _loc(key: String, fallback: String) -> String:
	if Localization != null:
		var out: String = Localization.t(key)
		if out != key: return out
	return fallback

func _is_en() -> bool:
	return Localization != null and Localization.get_language() == Localization.LANG_EN
