extends RefCounted

# SettingsModal Tab 3: Audio & Horns (SoundTab)
# Master, Engine, and SFX volume sliders, UI Click SFX toggle,
# and Default Vietnamese Air Horn 1/2/3 selector.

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
var _ui_sfx_btns: Array[Button] = []
var _lbl_default_horn: Label = null
var _horn_btns: Array[Button] = []


func build(modal: Node, parent: Control) -> Control:
	_modal = modal
	var box: VBoxContainer = VBoxContainer.new()
	box.name = "SoundTab"
	box.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	box.size_flags_vertical = Control.SIZE_EXPAND_FILL
	box.add_theme_constant_override("separation", 12)
	parent.add_child(box)

	var r1: Dictionary = _modal.call("add_slider_row", box, 0.0, 100.0, 5.0, _on_master_vol_changed, 160.0)
	_lbl_vol_master = r1["label"] as Label
	_lbl_vol_master_val = r1["value_label"] as Label
	_slider_vol_master = r1["slider"] as HSlider

	var r2: Dictionary = _modal.call("add_slider_row", box, 0.0, 100.0, 5.0, _on_engine_vol_changed, 160.0)
	_lbl_vol_engine = r2["label"] as Label
	_lbl_vol_engine_val = r2["value_label"] as Label
	_slider_vol_engine = r2["slider"] as HSlider

	var r3: Dictionary = _modal.call("add_slider_row", box, 0.0, 100.0, 5.0, _on_sfx_vol_changed, 160.0)
	_lbl_vol_sfx = r3["label"] as Label
	_lbl_vol_sfx_val = r3["value_label"] as Label
	_slider_vol_sfx = r3["slider"] as HSlider

	var r4: Dictionary = _modal.call("add_segmented_row", box, 2, _on_ui_sfx_selected, 36.0, 160.0, 12)
	_lbl_ui_sfx = r4["label"] as Label
	_ui_sfx_btns = r4["buttons"] as Array[Button]

	var r5: Dictionary = _modal.call("add_segmented_row", box, 3, _on_horn_selected, 38.0, 160.0, 11)
	_lbl_default_horn = r5["label"] as Label
	_horn_btns = r5["buttons"] as Array[Button]

	return box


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
	if _ui_sfx_btns.size() == 2:
		_ui_sfx_btns[0].text = _loc("set_on")
		_ui_sfx_btns[1].text = _loc("set_off")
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
		_slider_vol_master.value = float(m_pct)
	if _lbl_vol_master_val != null:
		_lbl_vol_master_val.text = "%d%%" % m_pct
	if _slider_vol_engine != null:
		_slider_vol_engine.value = float(e_pct)
	if _lbl_vol_engine_val != null:
		_lbl_vol_engine_val.text = "%d%%" % e_pct
	if _slider_vol_sfx != null:
		_slider_vol_sfx.value = float(s_pct)
	if _lbl_vol_sfx_val != null:
		_lbl_vol_sfx_val.text = "%d%%" % s_pct
	_modal.call("set_active_index", _ui_sfx_btns, 0 if ProfileState.ui_sfx_enabled else 1)
	_modal.call("set_active_index", _horn_btns, clampi(ProfileState.selected_horn_idx, 0, 2))


func cleanup() -> void:
	_ui_sfx_btns.clear()
	_horn_btns.clear()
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


func _on_ui_sfx_selected(idx: int) -> void:
	if _is_updating() or ProfileState == null:
		return
	ProfileState.ui_sfx_enabled = (idx == 0)
	_modal.call("set_active_index", _ui_sfx_btns, 0 if ProfileState.ui_sfx_enabled else 1)
	if ProfileState.ui_sfx_enabled:
		GameTheme.emit_ui_sfx("ui_toggle")
	_modal.call("commit_settings_change")


func _on_horn_selected(idx: int) -> void:
	if _is_updating() or ProfileState == null:
		return
	ProfileState.selected_horn_idx = clampi(idx, 0, 2)
	_modal.call("set_active_index", _horn_btns, ProfileState.selected_horn_idx)
	GameTheme.emit_ui_sfx("ui_toggle")
	_modal.call("commit_settings_change")
