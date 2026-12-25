extends RefCounted

# SettingsModal Tab 3: Scrollable Audio, Menu BGM & Horns (SoundTab — v0.1.26 Mobile Layout)
# Wraps the 7 thumb-sized sound/BGM/horn rows in a vertical ScrollContainer ("SoundTab"):
# Master/Engine/SFX/Music sliders (48px metallic grabber + 18px % readout),
# 52px 4-mode Menu Music Track selector (Shuffle / Track 1-3 with live preview in MainMenu),
# 48px UI Click ToggleSwitch, and 52px sculpted Default VN Air Horn 1/2/3 selector.

const MUSIC_TRACK_MODES: Array[String] = ["shuffle", "track_1", "track_2", "track_3"]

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
var _lbl_vol_music: Label = null
var _lbl_vol_music_val: Label = null
var _slider_vol_music: HSlider = null
var _lbl_music_track: Label = null
var _music_track_btns: Array[Button] = []
var _lbl_ui_sfx: Label = null
var _sw_ui_sfx: Button = null
var _lbl_default_horn: Label = null
var _horn_btns: Array[Button] = []


func get_music_volume_slider() -> HSlider:
	return _slider_vol_music


func get_music_track_buttons() -> Array[Button]:
	return _music_track_btns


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

	var r4: Dictionary = _modal.call("add_slider_row", box, 0.0, 100.0, 5.0, _on_music_vol_changed, 196.0, 48.0, 18)
	_lbl_vol_music = r4["label"] as Label
	_lbl_vol_music_val = r4["value_label"] as Label
	_slider_vol_music = r4["slider"] as HSlider
	if _slider_vol_music != null:
		_slider_vol_music.name = "MusicVolumeSlider"

	var r5: Dictionary = _modal.call("add_segmented_row", box, 4, _on_music_track_selected, 52.0, 196.0, 14, true)
	_lbl_music_track = r5["label"] as Label
	_music_track_btns = r5["buttons"] as Array[Button]
	for i: int in range(mini(_music_track_btns.size(), MUSIC_TRACK_MODES.size())):
		_music_track_btns[i].name = "MusicTrackBtn_%s" % MUSIC_TRACK_MODES[i]

	var r6: Dictionary = _modal.call("add_toggle_row", box, _on_ui_sfx_toggled, 196.0, 48.0)
	_lbl_ui_sfx = r6["label"] as Label
	_sw_ui_sfx = r6["toggle"] as Button

	var r7: Dictionary = _modal.call("add_segmented_row", box, 3, _on_horn_selected, 52.0, 196.0, 15, true)
	_lbl_default_horn = r7["label"] as Label
	_horn_btns = r7["buttons"] as Array[Button]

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
	if _lbl_vol_music != null:
		_lbl_vol_music.text = _loc("set_vol_music")
	if _lbl_music_track != null:
		_lbl_music_track.text = _loc("set_music_track")
	if _music_track_btns.size() == 4:
		_music_track_btns[0].text = _loc("music_mode_shuffle")
		_music_track_btns[1].text = _loc("music_track_1")
		_music_track_btns[2].text = _loc("music_track_2")
		_music_track_btns[3].text = _loc("music_track_3")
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
	var mu_pct: int = clampi(int(round(ProfileState.music_volume * 100.0)), 0, 100)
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
	if _slider_vol_music != null:
		_slider_vol_music.set_value_no_signal(float(mu_pct))
	if _lbl_vol_music_val != null:
		_lbl_vol_music_val.text = "%d%%" % mu_pct
	var clean_mode: String = ProfileState.sanitize_music_track_mode(ProfileState.music_track_mode)
	var mode_idx: int = MUSIC_TRACK_MODES.find(clean_mode)
	_modal.call("set_active_index", _music_track_btns, mode_idx if mode_idx >= 0 else 0, true)
	if _sw_ui_sfx != null:
		_modal.call("set_toggle_visual", _sw_ui_sfx, "", ProfileState.ui_sfx_enabled)
	_modal.call("set_active_index", _horn_btns, clampi(ProfileState.selected_horn_idx, 0, 2), true)


func cleanup() -> void:
	_horn_btns.clear()
	_music_track_btns.clear()
	_sw_ui_sfx = null
	_slider_vol_master = null
	_slider_vol_engine = null
	_slider_vol_sfx = null
	_slider_vol_music = null
	_lbl_vol_master = null
	_lbl_vol_master_val = null
	_lbl_vol_engine = null
	_lbl_vol_engine_val = null
	_lbl_vol_sfx = null
	_lbl_vol_sfx_val = null
	_lbl_vol_music = null
	_lbl_vol_music_val = null
	_lbl_music_track = null
	_lbl_ui_sfx = null
	_lbl_default_horn = null
	_modal = null


func _loc(key: String) -> String:
	return Localization.t(key) if Localization != null else key


func _is_updating() -> bool:
	return _modal == null or bool(_modal.get("_updating_ui"))


func _get_menu_bgm() -> Node:
	if _modal != null and is_instance_valid(_modal) and _modal.is_inside_tree():
		var tree: SceneTree = _modal.get_tree()
		if tree != null and tree.root != null:
			return tree.root.get_node_or_null("MenuBgm")
	var ml: MainLoop = Engine.get_main_loop()
	if ml is SceneTree:
		var st: SceneTree = ml as SceneTree
		if st.root != null:
			return st.root.get_node_or_null("MenuBgm")
	return null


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


func _on_music_vol_changed(val: float) -> void:
	var iv: int = clampi(int(round(val)), 0, 100)
	if _lbl_vol_music_val != null:
		_lbl_vol_music_val.text = "%d%%" % iv
	if _is_updating() or ProfileState == null:
		return
	ProfileState.music_volume = float(iv) / 100.0
	_modal.call("commit_settings_change")


func _on_music_track_selected(idx: int) -> void:
	if _is_updating() or ProfileState == null:
		return
	var clean_idx: int = clampi(idx, 0, MUSIC_TRACK_MODES.size() - 1)
	var mode: String = MUSIC_TRACK_MODES[clean_idx]
	ProfileState.music_track_mode = mode
	_modal.call("set_active_index", _music_track_btns, clean_idx, true)
	GameTheme.emit_ui_sfx("ui_toggle")
	_modal.call("commit_settings_change")
	var bgm: Node = _get_menu_bgm()
	if bgm != null and bgm.has_method("preview_track_mode") and bgm.has_method("is_in_menu") and bool(bgm.call("is_in_menu")):
		bgm.call("preview_track_mode", mode)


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
