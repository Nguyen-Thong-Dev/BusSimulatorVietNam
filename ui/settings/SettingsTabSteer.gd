extends RefCounted

# SettingsModal Tab 0: Driving Controls (DrivingTab — v0.1.19 Thumb-Sized Mobile Layout)
# Steering mode (58px sculpted icon buttons), steering side (52px Left/Right),
# sensitivity slider (48px metallic knob), gearbox mode (52px Auto/Manual), and 48px 1P air-seat ToggleSwitch.

const STEER_MODE_VALUES: Array[int] = [
	GameConstants.SteeringMode.WHEEL,
	GameConstants.SteeringMode.TILT_GYRO,
	GameConstants.SteeringMode.BUTTONS,
]
const STEER_ICON_NAMES: Array[String] = ["wheel", "gyro", "arrows_lr"]

var _modal: Node = null
var _lbl_steer_mode: Label = null
var _lbl_steer_pos: Label = null
var _lbl_steer_sens: Label = null
var _lbl_steer_sens_val: Label = null
var _lbl_gearbox: Label = null
var _lbl_cockpit_seat: Label = null
var _steer_btns: Array[Button] = []
var _steer_pos_btns: Array[Button] = []
var _slider_steer_sens: HSlider = null
var _gearbox_btns: Array[Button] = []
var _sw_seat_susp: Button = null


func build(modal: Node, parent: Control) -> Control:
	_modal = modal
	var box: VBoxContainer = VBoxContainer.new()
	box.name = "DrivingTab"
	box.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	box.size_flags_vertical = Control.SIZE_EXPAND_FILL
	box.add_theme_constant_override("separation", 12)
	parent.add_child(box)

	var r1: Dictionary = _modal.call("add_segmented_row", box, 3, _on_steer_mode_selected, 58.0, 186.0, 16)
	_lbl_steer_mode = r1["label"] as Label
	_steer_btns = r1["buttons"] as Array[Button]
	for si: int in range(mini(_steer_btns.size(), STEER_ICON_NAMES.size())):
		_modal.call("apply_button_icon", _steer_btns[si], STEER_ICON_NAMES[si], 28)

	var r2: Dictionary = _modal.call("add_segmented_row", box, 2, _on_steer_pos_selected, 52.0, 186.0, 16)
	_lbl_steer_pos = r2["label"] as Label
	_steer_pos_btns = r2["buttons"] as Array[Button]

	var r3: Dictionary = _modal.call("add_slider_row", box, 10.0, 100.0, 5.0, _on_steer_sens_changed, 186.0, 48.0, 18)
	_lbl_steer_sens = r3["label"] as Label
	_lbl_steer_sens_val = r3["value_label"] as Label
	_slider_steer_sens = r3["slider"] as HSlider

	var r4: Dictionary = _modal.call("add_segmented_row", box, 2, _on_gearbox_mode_selected, 52.0, 186.0, 16)
	_lbl_gearbox = r4["label"] as Label
	_gearbox_btns = r4["buttons"] as Array[Button]

	var r5: Dictionary = _modal.call("add_toggle_row", box, _on_seat_susp_toggled, 186.0, 48.0)
	_lbl_cockpit_seat = r5["label"] as Label
	_sw_seat_susp = r5["toggle"] as Button

	return box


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
	if _lbl_gearbox != null:
		_lbl_gearbox.text = _loc("set_gearbox")
	if _gearbox_btns.size() == 2:
		_gearbox_btns[0].text = _loc("set_gear_auto")
		_gearbox_btns[1].text = _loc("set_gear_manual")
	if _lbl_cockpit_seat != null:
		_lbl_cockpit_seat.text = _loc("set_cockpit_seat")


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
	_modal.call("set_active_index", _gearbox_btns, clampi(ProfileState.gearbox_mode, 0, 1))
	if _sw_seat_susp != null:
		_modal.call("set_toggle_visual", _sw_seat_susp, "", ProfileState.cockpit_seat_suspension)


func cleanup() -> void:
	_steer_btns.clear()
	_steer_pos_btns.clear()
	_gearbox_btns.clear()
	_sw_seat_susp = null
	_slider_steer_sens = null
	_lbl_steer_mode = null
	_lbl_steer_pos = null
	_lbl_steer_sens = null
	_lbl_steer_sens_val = null
	_lbl_gearbox = null
	_lbl_cockpit_seat = null
	_modal = null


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
