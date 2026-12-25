extends RefCounted

# SettingsModal Tab 3: Scrollable Audio & Horns (SoundTab — v0.1.22 Mobile Layout)
# Wraps the 5 thumb-sized sound/horn rows in a vertical ScrollContainer ("SoundTab"):
# Master/Engine/SFX sliders (48px metallic grabber + 18px % readout), 48px UI Click ToggleSwitch,
# and 52px sculpted Default VN Air Horn 1/2/3 selector with 100% parity.

var _modal: Node = null
var _lbl_vol_master: Label = null
var _lbl_vol_master_val: Label = null
var _slider_vol_master: HSlider = null
var _lbl_vol_engine: Label = null
var _lbl_vol_engine_val: Label = null
var _slider_vol_engine: HSlider = null
var _lbl_vol_sfx: Label = null
var _lbl_vol_sfx_val: Label = null
var _slider_vol_sfx: HSlider = null
var _lbl_ui_sfx: Label = null
var _sw_ui_sfx: Button = null
var _lbl_default_horn: Label = null
var _horn_btns: Array[Button] = []


func build(modal: Node, parent: Control) -> Control:
	_modal = modal
	var scroll: ScrollContainer = ScrollContainer.new()
	scroll.name = "SoundTab"
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	scroll.vertical_scroll_mode = ScrollContainer.SCROLL_MODE_AUTO
	scroll.follow_focus = true
	scroll.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	parent.add_child(scroll)

	var margin: MarginContainer = MarginContainer.new()
	margin.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	margin.add_theme_constant_override("margin_right", 10)
	margin.add_theme_constant_override("margin_top", 4)
	margin.add_theme_constant_override("margin_bottom", 6)
	scroll.add_child(margin)

	var box: VBoxContainer = VBoxContainer.new()
	box.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	box.add_theme_constant_override("separation", 12)
	margin.add_child(box)

	var r1: Dictionary = _modal.call("add_slider_row", box, 0.0, 100.0, 5.0, _on_master_vol_changed, 196.0, 48.0, 18)
	_lbl_vol_master = r1["label"] as Label
	_lbl_vol_master_val = r1["value_label"] as Label
	_slider_vol_master = r1["slider"] as HSlider

	var r2: Dictionary = _modal.call("add_slider_row", box, 0.0, 100.0, 5.0, _on_engine_vol_changed, 196.0, 48.0, 18)
	_lbl_vol_engine = r2["label"] as Label
	_lbl_vol_engine_val = r2["value_label"] as Label
	_slider_vol_engine = r2["slider"] as HSlider

	var r3: Dictionary = _modal.call("add_slider_row", box, 0.0, 100.0, 5.0, _on_sfx_vol_changed, 196.0, 48.0, 18)
	_lbl_vol_sfx = r3["label"] as Label
	_lbl_vol_sfx_val = r3["value_label"] as Label
	_slider_vol_sfx = r3["slider"] as HSlider

	var r4: Dictionary = _modal.call("add_toggle_row", box, _on_ui_sfx_toggled, 196.0, 48.0)
	_lbl_ui_sfx = r4["label"] as Label
	_sw_ui_sfx = r4["toggle"] as Button

	var r5: Dictionary = _modal.call("add_segmented_row", box, 3, _on_horn_selected, 52.0, 196.0, 15, true)
	_lbl_default_horn = r5["label"] as Label
	_horn_btns = r5["buttons"] as Array[Button]

	return scroll


func apply_translations() -> void:
	if _modal == null:
		return
	if _lbl_vol_master != null:
		_lbl_vol_master.text = _loc("set_vol_master")
	if _lbl_vol_engine != null:
		_lbl_vol_engine.text = _loc("set_vol_engine")
	if _lbl_vol_sfx != null:
		_lbl_vol_sfx.text = _loc("set_vol_sfx")
	if _lbl_ui_sfx != null:
		_lbl_ui_sfx.text = _loc("set_ui_sfx")
	if _lbl_default_horn != null:
		_lbl_default_horn.text = _loc("set_default_horn")
	if _horn_btns.size() == 3:
		_horn_btns[0].text = _loc("horn_1_label")
		_horn_btns[1].text = _loc("horn_2_label")
		_horn_btns[2].text = _loc("horn_3_label")


func sync_from_profile() -> void:
	if _modal == null or ProfileState == null:
		return
	var m_pct: int = clampi(int(round(ProfileState.master_volume * 100.0)), 0, 100)
	var e_pct: int = clampi(int(round(ProfileState.engine_volume * 100.0)), 0, 100)
	var s_pct: int = clampi(int(round(ProfileState.sfx_volume * 100.0)), 0, 100)
	if _slider_vol_master != null:
		_slider_vol_master.set_value_no_signal(float(m_pct))
	if _lbl_vol_master_val != null:
		_lbl_vol_master_val.text = "%d%%" % m_pct
	if _slider_vol_engine != null:
		_slider_vol_engine.set_value_no_signal(float(e_pct))
	if _lbl_vol_engine_val != null:
		_lbl_vol_engine_val.text = "%d%%" % e_pct
	if _slider_vol_sfx != null:
		_slider_vol_sfx.set_value_no_signal(float(s_pct))
	if _lbl_vol_sfx_val != null:
		_lbl_vol_sfx_val.text = "%d%%" % s_pct
	if _sw_ui_sfx != null:
		_modal.call("set_toggle_visual", _sw_ui_sfx, "", ProfileState.ui_sfx_enabled)
	_modal.call("set_active_index", _horn_btns, clampi(ProfileState.selected_horn_idx, 0, 2), true)


func cleanup() -> void:
	_horn_btns.clear()
	_sw_ui_sfx = null
	_slider_vol_master = null
	_slider_vol_engine = null
	_slider_vol_sfx = null
	_lbl_vol_master = null
	_lbl_vol_master_val = null
	_lbl_vol_engine = null
	_lbl_vol_engine_val = null
	_lbl_vol_sfx = null
	_lbl_vol_sfx_val = null
	_lbl_ui_sfx = null
	_lbl_default_horn = null
	_modal = null


func _loc(key: String) -> String:
	return Localization.t(key) if Localization != null else key


func _is_updating() -> bool:
	return _modal == null or bool(_modal.get("_updating_ui"))


func _on_master_vol_changed(val: float) -> void:
	var iv: int = clampi(int(round(val)), 0, 100)
	if _lbl_vol_master_val != null:
		_lbl_vol_master_val.text = "%d%%" % iv
	if _is_updating() or ProfileState == null:
		return
	ProfileState.master_volume = float(iv) / 100.0
	_modal.call("commit_settings_change")


func _on_engine_vol_changed(val: float) -> void:
	var iv: int = clampi(int(round(val)), 0, 100)
	if _lbl_vol_engine_val != null:
		_lbl_vol_engine_val.text = "%d%%" % iv
	if _is_updating() or ProfileState == null:
		return
	ProfileState.engine_volume = float(iv) / 100.0
	_modal.call("commit_settings_change")


func _on_sfx_vol_changed(val: float) -> void:
	var iv: int = clampi(int(round(val)), 0, 100)
	if _lbl_vol_sfx_val != null:
		_lbl_vol_sfx_val.text = "%d%%" % iv
	if _is_updating() or ProfileState == null:
		return
	ProfileState.sfx_volume = float(iv) / 100.0
	_modal.call("commit_settings_change")


func _on_ui_sfx_toggled() -> void:
	if _is_updating() or ProfileState == null:
		return
	ProfileState.ui_sfx_enabled = not ProfileState.ui_sfx_enabled
	if _sw_ui_sfx != null:
		_modal.call("set_toggle_visual", _sw_ui_sfx, "", ProfileState.ui_sfx_enabled)
	if ProfileState.ui_sfx_enabled:
		GameTheme.emit_ui_sfx("ui_toggle")
	_modal.call("commit_settings_change")


func _on_horn_selected(idx: int) -> void:
	if _is_updating() or ProfileState == null:
		return
	ProfileState.selected_horn_idx = clampi(idx, 0, 2)
	_modal.call("set_active_index", _horn_btns, ProfileState.selected_horn_idx, true)
	GameTheme.emit_ui_sfx("ui_toggle")
	_modal.call("commit_settings_change")
