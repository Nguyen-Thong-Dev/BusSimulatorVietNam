extends RefCounted

# SettingsModal Tab 0: Scrollable Driving Controls (DrivingTab — v0.1.22 Mobile Overhaul)
# Smooth vertical ScrollContainer wrapping 11 thumb-sized (48-56px) sculpted driving rows:
# Steering Mode/Side, Sensitivity, Auto-Center Speed, Pedal Sensitivity, Gearbox,
# 1P Air Seat, Auto-Cancel Blinker, Invert Tilt Gyro, Calibrate 0° Gyro & Controls Guide.

const STEER_MODE_VALUES: Array[int] = [
	GameConstants.SteeringMode.WHEEL,
	GameConstants.SteeringMode.TILT_GYRO,
	GameConstants.SteeringMode.BUTTONS,
]
const STEER_ICON_NAMES: Array[String] = ["wheel", "gyro", "arrows_lr"]
const LABEL_COL_W: float = 196.0

var _modal: Node = null
var _scroll: ScrollContainer = null
var _lbl_steer_mode: Label = null
var _lbl_steer_pos: Label = null
var _lbl_steer_sens: Label = null
var _lbl_steer_sens_val: Label = null
var _lbl_auto_center: Label = null
var _lbl_auto_center_val: Label = null
var _lbl_pedal_sens: Label = null
var _lbl_pedal_sens_val: Label = null
var _lbl_gearbox: Label = null
var _lbl_cockpit_seat: Label = null
var _lbl_auto_blinker: Label = null
var _lbl_gyro_invert: Label = null
var _lbl_gyro_cal: Label = null
var _lbl_controls_guide: Label = null

var _steer_btns: Array[Button] = []
var _steer_pos_btns: Array[Button] = []
var _slider_steer_sens: HSlider = null
var _slider_auto_center: HSlider = null
var _slider_pedal_sens: HSlider = null
var _gearbox_btns: Array[Button] = []
var _sw_seat_susp: Button = null
var _sw_auto_blinker: Button = null
var _sw_gyro_invert: Button = null
var _btn_gyro_cal: Button = null
var _btn_controls_guide: Button = null


func build(modal: Node, parent: Control) -> Control:
	_modal = modal
	_scroll = ScrollContainer.new()
	_scroll.name = "DrivingTab"
	_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	_scroll.vertical_scroll_mode = ScrollContainer.SCROLL_MODE_AUTO
	_scroll.follow_focus = true
	_scroll.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	parent.add_child(_scroll)

	var margin: MarginContainer = MarginContainer.new()
	margin.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	margin.add_theme_constant_override("margin_right", 10)
	margin.add_theme_constant_override("margin_top", 4)
	margin.add_theme_constant_override("margin_bottom", 6)
	_scroll.add_child(margin)

	var box: VBoxContainer = VBoxContainer.new()
	box.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	box.add_theme_constant_override("separation", 10)
	margin.add_child(box)

	# 1. Steering Mode (56px w/ HD icons)
	var r1: Dictionary = _modal.call("add_segmented_row", box, 3, _on_steer_mode_selected, 56.0, LABEL_COL_W, 16)
	_lbl_steer_mode = r1["label"] as Label
	_steer_btns = r1["buttons"] as Array[Button]
	for si: int in range(mini(_steer_btns.size(), STEER_ICON_NAMES.size())):
		_modal.call("apply_button_icon", _steer_btns[si], STEER_ICON_NAMES[si], 26)

	# 2. Steering Side (Left / Right 50px)
	var r2: Dictionary = _modal.call("add_segmented_row", box, 2, _on_steer_pos_selected, 50.0, LABEL_COL_W, 16)
	_lbl_steer_pos = r2["label"] as Label
	_steer_pos_btns = r2["buttons"] as Array[Button]

	# 3. Steering Sensitivity (10..100, step 5, 48px)
	var r3: Dictionary = _modal.call("add_slider_row", box, 10.0, 100.0, 5.0, _on_steer_sens_changed, LABEL_COL_W, 48.0, 17)
	_lbl_steer_sens = r3["label"] as Label
	_lbl_steer_sens_val = r3["value_label"] as Label
	_slider_steer_sens = r3["slider"] as HSlider

	# 4. Auto-Center Speed (30..200%, step 10, 48px)
	var r4: Dictionary = _modal.call("add_slider_row", box, 30.0, 200.0, 10.0, _on_auto_center_changed, LABEL_COL_W, 48.0, 17)
	_lbl_auto_center = r4["label"] as Label
	_lbl_auto_center_val = r4["value_label"] as Label
	_slider_auto_center = r4["slider"] as HSlider
	_slider_auto_center.name = "AutoCenterSlider"

	# 5. Pedal Sensitivity (40..160%, step 10, 48px)
	var r5: Dictionary = _modal.call("add_slider_row", box, 40.0, 160.0, 10.0, _on_pedal_sens_changed, LABEL_COL_W, 48.0, 17)
	_lbl_pedal_sens = r5["label"] as Label
	_lbl_pedal_sens_val = r5["value_label"] as Label
	_slider_pedal_sens = r5["slider"] as HSlider
	_slider_pedal_sens.name = "PedalSensSlider"

	# 6. Gearbox Mode (Auto / Manual 50px)
	var r6: Dictionary = _modal.call("add_segmented_row", box, 2, _on_gearbox_mode_selected, 50.0, LABEL_COL_W, 16)
	_lbl_gearbox = r6["label"] as Label
	_gearbox_btns = r6["buttons"] as Array[Button]

	# 7. 1P Air Seat Suspension (48px toggle)
	var r7: Dictionary = _modal.call("add_toggle_row", box, _on_seat_susp_toggled, LABEL_COL_W, 48.0)
	_lbl_cockpit_seat = r7["label"] as Label
	_sw_seat_susp = r7["toggle"] as Button

	# 8. Auto-Cancel Blinker (48px toggle)
	var r8: Dictionary = _modal.call("add_toggle_row", box, _on_auto_blinker_toggled, LABEL_COL_W, 48.0)
	_lbl_auto_blinker = r8["label"] as Label
	_sw_auto_blinker = r8["toggle"] as Button

	# 9. Invert Tilt Gyro (48px toggle)
	var r9: Dictionary = _modal.call("add_toggle_row", box, _on_gyro_invert_toggled, LABEL_COL_W, 48.0)
	_lbl_gyro_invert = r9["label"] as Label
	_sw_gyro_invert = r9["toggle"] as Button

	# 10. Calibrate 0° Gyro (48px sculpted steel action button)
	var cal_row: Dictionary = _add_action_row(
		box, "ZeroGyroSettingsButton", "btn_normal", "btn_hover", 48.0, 15, false, "gyro", _on_gyro_cal_pressed
	)
	_lbl_gyro_cal = cal_row["label"] as Label
	_btn_gyro_cal = cal_row["button"] as Button

	# 11. Controls Guide (50px sculpted amber action button)
	var guide_row: Dictionary = _add_action_row(
		box, "ControlsGuideButton", "btn_active", "btn_active_hover", 50.0, 16, true, "grid_drawer", _on_controls_guide_pressed
	)
	_lbl_controls_guide = guide_row["label"] as Label
	_btn_controls_guide = guide_row["button"] as Button

	return _scroll


func apply_translations() -> void:
	if _modal == null:
		return
	if _lbl_steer_mode != null:
		_lbl_steer_mode.text = _loc("set_steer_mode")
	if _steer_btns.size() == 3:
		_steer_btns[0].text = _loc("set_steer_wheel")
		_steer_btns[1].text = _loc("set_steer_gyro")
		_steer_btns[2].text = _loc("set_steer_arrows")
	if _lbl_steer_pos != null:
		_lbl_steer_pos.text = _loc("set_steer_pos")
	if _steer_pos_btns.size() == 2:
		_steer_pos_btns[0].text = _loc("set_left")
		_steer_pos_btns[1].text = _loc("set_right")
	if _lbl_steer_sens != null:
		_lbl_steer_sens.text = _loc("set_steer_sens")
	if _lbl_auto_center != null:
		_lbl_auto_center.text = _loc("set_auto_center")
	if _lbl_pedal_sens != null:
		_lbl_pedal_sens.text = _loc("set_pedal_sens")
	if _lbl_gearbox != null:
		_lbl_gearbox.text = _loc("set_gearbox")
	if _gearbox_btns.size() == 2:
		_gearbox_btns[0].text = _loc("set_gear_auto")
		_gearbox_btns[1].text = _loc("set_gear_manual")
	if _lbl_cockpit_seat != null:
		_lbl_cockpit_seat.text = _loc("set_cockpit_seat")
	if _lbl_auto_blinker != null:
		_lbl_auto_blinker.text = _loc("set_auto_blinker")
	if _lbl_gyro_invert != null:
		_lbl_gyro_invert.text = _loc("set_gyro_invert")
	if _lbl_gyro_cal != null:
		_lbl_gyro_cal.text = _loc("set_gyro_calibrate")
	if _btn_gyro_cal != null:
		_btn_gyro_cal.text = _loc("set_gyro_cal_btn")
	if _lbl_controls_guide != null:
		_lbl_controls_guide.text = _loc("set_controls_guide")
	if _btn_controls_guide != null:
		_btn_controls_guide.text = _loc("set_controls_guide_btn")


func sync_from_profile() -> void:
	if _modal == null or ProfileState == null:
		return
	var steer_btn_idx: int = STEER_MODE_VALUES.find(ProfileState.steering_mode)
	_modal.call("set_active_index", _steer_btns, steer_btn_idx if steer_btn_idx >= 0 else 0)
	_modal.call("set_active_index", _steer_pos_btns, 1 if ProfileState.steer_position == "right" else 0)

	var sens_int: int = clampi(int(round(ProfileState.steer_sensitivity * 100.0)), 10, 100)
	if _slider_steer_sens != null:
		_slider_steer_sens.value = float(sens_int)
	if _lbl_steer_sens_val != null:
		_lbl_steer_sens_val.text = str(sens_int)

	var ac_pct: int = clampi(int(round(ProfileState.steer_auto_center_speed * 100.0)), 30, 200)
	if _slider_auto_center != null:
		_slider_auto_center.value = float(ac_pct)
	if _lbl_auto_center_val != null:
		_lbl_auto_center_val.text = "%d%%" % ac_pct

	var ped_pct: int = clampi(int(round(ProfileState.pedal_sensitivity * 100.0)), 40, 160)
	if _slider_pedal_sens != null:
		_slider_pedal_sens.value = float(ped_pct)
	if _lbl_pedal_sens_val != null:
		_lbl_pedal_sens_val.text = "%d%%" % ped_pct

	_modal.call("set_active_index", _gearbox_btns, clampi(ProfileState.gearbox_mode, 0, 1))
	if _sw_seat_susp != null:
		_modal.call("set_toggle_visual", _sw_seat_susp, "", ProfileState.cockpit_seat_suspension)
	if _sw_auto_blinker != null:
		_modal.call("set_toggle_visual", _sw_auto_blinker, "", ProfileState.auto_cancel_blinker)
	if _sw_gyro_invert != null:
		_modal.call("set_toggle_visual", _sw_gyro_invert, "", ProfileState.gyro_invert)


func cleanup() -> void:
	_steer_btns.clear()
	_steer_pos_btns.clear()
	_gearbox_btns.clear()
	_scroll = null
	_slider_steer_sens = null
	_slider_auto_center = null
	_slider_pedal_sens = null
	_sw_seat_susp = null
	_sw_auto_blinker = null
	_sw_gyro_invert = null
	_btn_gyro_cal = null
	_btn_controls_guide = null
	_lbl_steer_mode = null
	_lbl_steer_pos = null
	_lbl_steer_sens = null
	_lbl_steer_sens_val = null
	_lbl_auto_center = null
	_lbl_auto_center_val = null
	_lbl_pedal_sens = null
	_lbl_pedal_sens_val = null
	_lbl_gearbox = null
	_lbl_cockpit_seat = null
	_lbl_auto_blinker = null
	_lbl_gyro_invert = null
	_lbl_gyro_cal = null
	_lbl_controls_guide = null
	_modal = null


func _add_action_row(
	parent: VBoxContainer,
	btn_name: String,
	n_key: String,
	h_key: String,
	btn_h: float,
	font_sz: int,
	use_disp: bool,
	icon_name: String,
	cb: Callable
) -> Dictionary:
	var row: HBoxContainer = HBoxContainer.new()
	row.add_theme_constant_override("separation", 10)
	parent.add_child(row)

	var lbl: Label = Label.new()
	lbl.custom_minimum_size = Vector2(LABEL_COL_W, 0.0)
	lbl.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	GameTheme.style_label(lbl, 16, GameTheme.COL_TEXT_PRIMARY, false, true)
	row.add_child(lbl)

	var btn: Button = _modal.call(
		"create_action_button", "", n_key, h_key, 180.0, btn_h, font_sz, use_disp
	) as Button
	btn.name = btn_name
	btn.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	if not icon_name.is_empty():
		_modal.call("apply_button_icon", btn, icon_name, 24)
	btn.pressed.connect(cb)
	row.add_child(btn)
	return {"label": lbl, "button": btn, "row": row}


func _sample_gyro_raw_tilt() -> float:
	var g: Vector3 = Input.get_gravity()
	if g.length_squared() < 0.01:
		g = Input.get_accelerometer()
	if g.length_squared() < 0.01:
		return 0.0
	if OS.has_feature("mobile"):
		var orient: int = DisplayServer.screen_get_orientation()
		var sign_dir: float = -1.0 if orient == DisplayServer.SCREEN_REVERSE_LANDSCAPE else 1.0
		return (g.y * sign_dir) / 6.2
	return g.x / 6.2


func _loc(key: String) -> String:
	return Localization.t(key) if Localization != null else key


func _is_updating() -> bool:
	return _modal == null or bool(_modal.get("_updating_ui"))


func _on_steer_mode_selected(idx: int) -> void:
	if _is_updating() or ProfileState == null:
		return
	var ci: int = clampi(idx, 0, STEER_MODE_VALUES.size() - 1)
	ProfileState.steering_mode = STEER_MODE_VALUES[ci]
	_modal.call("set_active_index", _steer_btns, ci)
	GameTheme.emit_ui_sfx("ui_toggle")
	_modal.call("commit_settings_change")


func _on_steer_pos_selected(idx: int) -> void:
	if _is_updating() or ProfileState == null:
		return
	ProfileState.steer_position = "right" if idx == 1 else "left"
	_modal.call("set_active_index", _steer_pos_btns, 1 if idx == 1 else 0)
	GameTheme.emit_ui_sfx("ui_toggle")
	_modal.call("commit_settings_change")


func _on_steer_sens_changed(val: float) -> void:
	var iv: int = clampi(int(round(val)), 10, 100)
	if _lbl_steer_sens_val != null:
		_lbl_steer_sens_val.text = str(iv)
	if _is_updating() or ProfileState == null:
		return
	ProfileState.steer_sensitivity = float(iv) / 100.0
	_modal.call("commit_settings_change")


func _on_auto_center_changed(val: float) -> void:
	var pct: int = clampi(int(round(val)), 30, 200)
	if _lbl_auto_center_val != null:
		_lbl_auto_center_val.text = "%d%%" % pct
	if _is_updating() or ProfileState == null:
		return
	ProfileState.steer_auto_center_speed = clampf(float(pct) / 100.0, 0.30, 2.00)
	_modal.call("commit_settings_change")


func _on_pedal_sens_changed(val: float) -> void:
	var pct: int = clampi(int(round(val)), 40, 160)
	if _lbl_pedal_sens_val != null:
		_lbl_pedal_sens_val.text = "%d%%" % pct
	if _is_updating() or ProfileState == null:
		return
	ProfileState.pedal_sensitivity = clampf(float(pct) / 100.0, 0.40, 1.60)
	_modal.call("commit_settings_change")


func _on_gearbox_mode_selected(idx: int) -> void:
	if _is_updating() or ProfileState == null:
		return
	ProfileState.gearbox_mode = clampi(idx, GameConstants.GearboxMode.AUTO, GameConstants.GearboxMode.MANUAL)
	_modal.call("set_active_index", _gearbox_btns, ProfileState.gearbox_mode)
	var bus_ref: Node = _modal.get("_bus_ref") as Node
	if bus_ref != null and is_instance_valid(bus_ref) and bus_ref.has_method("set_gearbox_mode"):
		bus_ref.call("set_gearbox_mode", ProfileState.gearbox_mode)
	GameTheme.emit_ui_sfx("ui_toggle")
	_modal.call("commit_settings_change")


func _on_seat_susp_toggled() -> void:
	if _is_updating() or ProfileState == null:
		return
	ProfileState.cockpit_seat_suspension = not ProfileState.cockpit_seat_suspension
	if _sw_seat_susp != null:
		_modal.call("set_toggle_visual", _sw_seat_susp, "", ProfileState.cockpit_seat_suspension)
	GameTheme.emit_ui_sfx("ui_toggle")
	_modal.call("commit_settings_change")


func _on_auto_blinker_toggled() -> void:
	if _is_updating() or ProfileState == null:
		return
	ProfileState.auto_cancel_blinker = not ProfileState.auto_cancel_blinker
	if _sw_auto_blinker != null:
		_modal.call("set_toggle_visual", _sw_auto_blinker, "", ProfileState.auto_cancel_blinker)
	GameTheme.emit_ui_sfx("ui_toggle")
	_modal.call("commit_settings_change")


func _on_gyro_invert_toggled() -> void:
	if _is_updating() or ProfileState == null:
		return
	ProfileState.gyro_invert = not ProfileState.gyro_invert
	if _sw_gyro_invert != null:
		_modal.call("set_toggle_visual", _sw_gyro_invert, "", ProfileState.gyro_invert)
	GameTheme.emit_ui_sfx("ui_toggle")
	_modal.call("commit_settings_change")


func _on_gyro_cal_pressed() -> void:
	if _is_updating() or ProfileState == null:
		return
	ProfileState.gyro_zero_offset = clampf(_sample_gyro_raw_tilt(), -0.80, 0.80)
	GameTheme.emit_ui_sfx("ui_confirm")
	_modal.call("commit_settings_change")
	if _modal.has_method("show_inline_toast"):
		_modal.call("show_inline_toast", _loc("set_gyro_cal_done"))


func _on_controls_guide_pressed() -> void:
	if _modal == null:
		return
	GameTheme.emit_ui_sfx("ui_click")
	if _modal.has_method("open_controls_guide"):
		_modal.call("open_controls_guide")
