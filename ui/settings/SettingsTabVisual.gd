extends RefCounted

# SettingsModal Tab 2: Scrollable Graphics, Shadows, Draw Distance, Traffic, HUD & Mirrors (v0.1.22)
# Wraps thumb-sized 46-48px rows in a vertical ScrollContainer ("GraphicsEnvTab").
# Backward compatibility: preserves AA_MODES, get_quality_buttons() (size 3), get_aa_buttons() (size 4),
# and keeps HUD Scale (80..130%) as the VERY FIRST HSlider inside GraphicsEnvTab.

const AA_MODES: Array[String] = ["off", "fxaa", "msaa_2x", "msaa_2x_fxaa"]
const SHADOW_MODES: Array[String] = ["off", "low", "high"]
const DRAW_DIST_MODES: Array[String] = ["near", "medium", "far"]
const TRAFFIC_MODES: Array[String] = ["off", "low", "medium", "high"]

var _modal: Node = null
var _lbl_fps_row: Label = null
var _lbl_quality_row: Label = null
var _lbl_aa_row: Label = null
var _lbl_shadow_row: Label = null
var _lbl_draw_dist_row: Label = null
var _lbl_traffic_row: Label = null
var _lbl_hud_scale: Label = null
var _lbl_hud_scale_val: Label = null
var _slider_hud_scale: HSlider = null
var _lbl_hud_opacity: Label = null
var _lbl_hud_opacity_val: Label = null
var _slider_hud_opacity: HSlider = null
var _lbl_res_scale: Label = null
var _lbl_res_scale_val: Label = null
var _slider_res_scale: HSlider = null
var _lbl_mirrors_row: Label = null
var _lbl_hud_row: Label = null
var _lbl_fps_counter_row: Label = null

var _fps_btns: Array[Button] = []
var _quality_btns: Array[Button] = []
var _aa_btns: Array[Button] = []
var _shadow_btns: Array[Button] = []
var _draw_dist_btns: Array[Button] = []
var _traffic_btns: Array[Button] = []
var _btn_mirrors: Button = null
var _btn_pip_mirror: Button = null
var _btn_hide_aux: Button = null
var _btn_telemetry: Button = null
var _sw_fps_counter: Button = null


func build(modal: Node, parent: Control) -> Control:
	_modal = modal
	var scroll: ScrollContainer = ScrollContainer.new()
	scroll.name = "GraphicsEnvTab"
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
	box.add_theme_constant_override("separation", 10)
	margin.add_child(box)

	# Row 1: FPS Limit (30 / 60)
	var r1: Dictionary = _modal.call("add_segmented_row", box, 2, _on_fps_selected, 48.0, 186.0, 16)
	_lbl_fps_row = r1["label"] as Label
	_fps_btns = r1["buttons"] as Array[Button]
	_fps_btns[0].text = "30 FPS"
	_fps_btns[1].text = "60 FPS"

	# Row 2: Graphics Quality (Low / Med / High -> _quality_btns size 3)
	var r2: Dictionary = _modal.call("add_segmented_row", box, 3, _on_quality_selected, 48.0, 186.0, 16)
	_lbl_quality_row = r2["label"] as Label
	_quality_btns = r2["buttons"] as Array[Button]

	# Row 3: Anti-Aliasing (Off / FXAA / MSAA 2x / MSAA 2x+FXAA -> _aa_btns size 4)
	var r3: Dictionary = _modal.call("add_segmented_row", box, 4, _on_aa_selected, 48.0, 186.0, 14, true)
	_lbl_aa_row = r3["label"] as Label
	_aa_btns = r3["buttons"] as Array[Button]

	# Row 4: 3D Shadows (Off / Low / High -> ProfileState.shadow_quality)
	var r4: Dictionary = _modal.call("add_segmented_row", box, 3, _on_shadow_selected, 46.0, 186.0, 15)
	_lbl_shadow_row = r4["label"] as Label
	_shadow_btns = r4["buttons"] as Array[Button]

	# Row 5: Draw Distance (Near / Medium / Far -> ProfileState.draw_distance_mode)
	var r5: Dictionary = _modal.call("add_segmented_row", box, 3, _on_draw_dist_selected, 46.0, 186.0, 15)
	_lbl_draw_dist_row = r5["label"] as Label
	_draw_dist_btns = r5["buttons"] as Array[Button]

	# Row 6: Traffic Density (Off / Low / Medium / High -> ProfileState.traffic_density)
	var r6: Dictionary = _modal.call("add_segmented_row", box, 4, _on_traffic_density_selected, 46.0, 186.0, 14, true)
	_lbl_traffic_row = r6["label"] as Label
	_traffic_btns = r6["buttons"] as Array[Button]

	# Row 7: HUD Scale (80..130%, step 5% -> MUST stay the VERY FIRST HSlider in GraphicsEnvTab!)
	var r7: Dictionary = _modal.call("add_slider_row", box, 80.0, 130.0, 5.0, _on_hud_scale_changed, 186.0, 48.0, 17)
	_lbl_hud_scale = r7["label"] as Label
	_lbl_hud_scale_val = r7["value_label"] as Label
	_slider_hud_scale = r7["slider"] as HSlider

	# Row 8: HUD Opacity (35..100%, step 5% -> ProfileState.hud_opacity)
	var r8: Dictionary = _modal.call("add_slider_row", box, 35.0, 100.0, 5.0, _on_hud_opacity_changed, 186.0, 48.0, 17)
	_lbl_hud_opacity = r8["label"] as Label
	_lbl_hud_opacity_val = r8["value_label"] as Label
	_slider_hud_opacity = r8["slider"] as HSlider

	# Row 9: Resolution Scale (60..100%, step 5% -> ProfileState.resolution_scale + custom flag)
	var r9: Dictionary = _modal.call("add_slider_row", box, 60.0, 100.0, 5.0, _on_res_scale_changed, 186.0, 48.0, 17)
	_lbl_res_scale = r9["label"] as Label
	_lbl_res_scale_val = r9["value_label"] as Label
	_slider_res_scale = r9["slider"] as HSlider

	# Row 10: Mirrors (3D Mirrors / Right PiP ToggleSwitches)
	var mr: Dictionary = _build_dual_switch_row(
		box,
		_on_toggle_bool.bind("mirrors_enabled", "set_mirror_3d"),
		_on_toggle_bool.bind("right_pip_mirror_enabled", "set_mirror_pip")
	)
	_lbl_mirrors_row = mr["label"] as Label
	_btn_mirrors = mr["sw1"] as Button
	_btn_pip_mirror = mr["sw2"] as Button

	# Row 11: HUD Display (Compact 1P / Physics Telemetry) + dedicated Show FPS Counter toggle row
	var hr: Dictionary = _build_dual_switch_row(
		box,
		_on_toggle_bool.bind("hide_aux_hud_in_cockpit", "set_hide_aux"),
		_on_toggle_bool.bind("telemetry_overlay_enabled", "set_telemetry")
	)
	_lbl_hud_row = hr["label"] as Label
	_btn_hide_aux = hr["sw1"] as Button
	_btn_telemetry = hr["sw2"] as Button

	var r_fps_cnt: Dictionary = _modal.call(
		"add_toggle_row", box, _on_toggle_bool.bind("show_fps_counter", ""), 186.0, 48.0
	)
	_lbl_fps_counter_row = r_fps_cnt["label"] as Label
	_sw_fps_counter = r_fps_cnt["toggle"] as Button
	if _sw_fps_counter != null:
		_sw_fps_counter.name = "FpsCounterToggle"

	return scroll


func get_quality_buttons() -> Array[Button]:
	return _quality_btns.duplicate()


func get_aa_buttons() -> Array[Button]:
	return _aa_btns.duplicate()


func apply_translations() -> void:
	if _modal == null:
		return
	for pair: Array in [
		[_lbl_fps_row, "set_fps"], [_lbl_quality_row, "set_quality"], [_lbl_aa_row, "set_aa"],
		[_lbl_shadow_row, "set_shadows"], [_lbl_draw_dist_row, "set_draw_distance"],
		[_lbl_traffic_row, "set_traffic_density"], [_lbl_hud_scale, "set_hud_scale"],
		[_lbl_hud_opacity, "set_hud_opacity"], [_lbl_res_scale, "set_res_scale"],
		[_lbl_mirrors_row, "set_mirrors"], [_lbl_hud_row, "set_hud_opts"],
		[_lbl_fps_counter_row, "set_fps_counter"],
	]:
		var lbl: Label = pair[0] as Label
		if lbl != null:
			lbl.text = _loc(str(pair[1]))
	_set_btn_texts(_quality_btns, [_loc("set_qual_low"), _loc("set_qual_med"), _loc("set_qual_high")])
	_set_btn_texts(_aa_btns, [_loc("set_aa_off"), "FXAA", "MSAA 2x", "MSAA 2x+FXAA"])
	_set_btn_texts(_shadow_btns, [_loc("set_shadow_off"), _loc("set_shadow_low"), _loc("set_shadow_high")])
	_set_btn_texts(_draw_dist_btns, [_loc("set_dist_near"), _loc("set_dist_med"), _loc("set_dist_far")])
	_set_btn_texts(_traffic_btns, [
		_loc("set_traffic_off"), _loc("set_traffic_low"), _loc("set_traffic_med"), _loc("set_traffic_high")
	])
	for sp: Array in [
		[_btn_mirrors, "set_mirror_3d"], [_btn_pip_mirror, "set_mirror_pip"],
		[_btn_hide_aux, "set_hide_aux"], [_btn_telemetry, "set_telemetry"],
	]:
		var sw: Button = sp[0] as Button
		if sw != null and sw.has_method("set_caption"):
			sw.call("set_caption", _loc(str(sp[1])))


func sync_from_profile() -> void:
	if _modal == null or ProfileState == null:
		return
	_modal.call("set_active_index", _fps_btns, 0 if ProfileState.target_fps <= 30 else 1)
	_modal.call("set_active_index", _quality_btns, _quality_to_index(ProfileState.graphics_quality))
	var raw_aa: Variant = ProfileState.get("anti_aliasing_mode")
	var cur_aa: String = str(raw_aa) if (raw_aa != null and not str(raw_aa).strip_edges().is_empty()) else _recommended_aa_for_quality(ProfileState.graphics_quality)
	_modal.call("set_active_index", _aa_btns, _mode_to_index(AA_MODES, cur_aa, 2), true)
	_modal.call("set_active_index", _shadow_btns, _mode_to_index(SHADOW_MODES, ProfileState.shadow_quality, 2))
	_modal.call("set_active_index", _draw_dist_btns, _mode_to_index(DRAW_DIST_MODES, ProfileState.draw_distance_mode, 1))
	_modal.call("set_active_index", _traffic_btns, _mode_to_index(TRAFFIC_MODES, ProfileState.traffic_density, 2), true)
	_sync_pct_slider(_slider_hud_scale, _lbl_hud_scale_val, clampi(int(round(ProfileState.hud_scale * 100.0)), 80, 130))
	_sync_pct_slider(_slider_hud_opacity, _lbl_hud_opacity_val, clampi(int(round(ProfileState.hud_opacity * 100.0)), 35, 100))
	_sync_pct_slider(_slider_res_scale, _lbl_res_scale_val, clampi(int(round(ProfileState.resolution_scale * 100.0)), 60, 100))
	_modal.call("set_toggle_visual", _btn_mirrors, _loc("set_mirror_3d"), ProfileState.mirrors_enabled)
	_modal.call("set_toggle_visual", _btn_pip_mirror, _loc("set_mirror_pip"), ProfileState.right_pip_mirror_enabled)
	_modal.call("set_toggle_visual", _btn_hide_aux, _loc("set_hide_aux"), ProfileState.hide_aux_hud_in_cockpit)
	_modal.call("set_toggle_visual", _btn_telemetry, _loc("set_telemetry"), ProfileState.telemetry_overlay_enabled)
	if _sw_fps_counter != null:
		_modal.call("set_toggle_visual", _sw_fps_counter, "", ProfileState.show_fps_counter)


func cleanup() -> void:
	for arr: Array in [_fps_btns, _quality_btns, _aa_btns, _shadow_btns, _draw_dist_btns, _traffic_btns]:
		arr.clear()
	_slider_hud_scale = null; _slider_hud_opacity = null; _slider_res_scale = null
	_btn_mirrors = null; _btn_pip_mirror = null; _btn_hide_aux = null
	_btn_telemetry = null; _sw_fps_counter = null
	_lbl_fps_row = null; _lbl_quality_row = null; _lbl_aa_row = null
	_lbl_shadow_row = null; _lbl_draw_dist_row = null; _lbl_traffic_row = null
	_lbl_hud_scale = null; _lbl_hud_scale_val = null
	_lbl_hud_opacity = null; _lbl_hud_opacity_val = null
	_lbl_res_scale = null; _lbl_res_scale_val = null
	_lbl_mirrors_row = null; _lbl_hud_row = null; _lbl_fps_counter_row = null
	_modal = null


func _build_dual_switch_row(parent: Control, cb1: Callable, cb2: Callable) -> Dictionary:
	var row: HBoxContainer = HBoxContainer.new()
	row.add_theme_constant_override("separation", 10)
	parent.add_child(row)
	var lbl: Label = Label.new()
	lbl.custom_minimum_size = Vector2(186.0, 0.0)
	lbl.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	GameTheme.style_label(lbl, 16, GameTheme.COL_TEXT_PRIMARY, false, true)
	row.add_child(lbl)
	var grp: HBoxContainer = HBoxContainer.new()
	grp.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	grp.add_theme_constant_override("separation", 18)
	row.add_child(grp)
	var sw1: Button = _modal.call("create_toggle_switch", "", 48.0, 16, cb1, 160.0) as Button
	sw1.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	grp.add_child(sw1)
	var sw2: Button = _modal.call("create_toggle_switch", "", 48.0, 16, cb2, 160.0) as Button
	sw2.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	grp.add_child(sw2)
	return {"label": lbl, "sw1": sw1, "sw2": sw2}


func _set_btn_texts(btns: Array[Button], texts: Array[String]) -> void:
	for i: int in range(mini(btns.size(), texts.size())):
		btns[i].text = texts[i]


func _sync_pct_slider(slider: HSlider, lbl: Label, pct: int) -> void:
	if slider != null:
		slider.set_value_no_signal(float(pct))
	if lbl != null:
		lbl.text = "%d%%" % pct


func _loc(key: String) -> String:
	return Localization.t(key) if Localization != null else key


func _is_updating() -> bool:
	return _modal == null or bool(_modal.get("_updating_ui"))


func _quality_to_index(quality: String) -> int:
	match quality.strip_edges().to_lower():
		"low": return 0
		"medium": return 1
		_: return 2


func _index_to_quality(idx: int) -> String:
	match idx:
		0: return "low"
		1: return "medium"
		_: return "high"


func _mode_to_index(modes: Array[String], value: String, fallback_idx: int) -> int:
	var idx: int = modes.find(value.strip_edges().to_lower())
	return idx if idx >= 0 else fallback_idx


func _recommended_aa_for_quality(quality: String) -> String:
	if ProfileState != null and ProfileState.has_method("get_recommended_aa_for_quality"):
		return str(ProfileState.call("get_recommended_aa_for_quality", quality))
	match quality.strip_edges().to_lower():
		"low": return "off"
		"medium": return "msaa_2x"
		_: return "msaa_2x_fxaa"


func _recommended_shadow_for_quality(quality: String) -> String:
	if ProfileState != null and ProfileState.has_method("get_recommended_shadow_for_quality"):
		return str(ProfileState.call("get_recommended_shadow_for_quality", quality))
	return "low" if quality.strip_edges().to_lower() == "low" else "high"


func _recommended_res_scale_for_quality(quality: String) -> float:
	if ProfileState != null and ProfileState.has_method("get_recommended_resolution_scale_for_quality"):
		return float(ProfileState.call("get_recommended_resolution_scale_for_quality", quality))
	match quality.strip_edges().to_lower():
		"low": return GameConstants.MOBILE_RES_SCALE_LOW
		"medium": return GameConstants.MOBILE_RES_SCALE_MEDIUM
		_: return GameConstants.MOBILE_RES_SCALE_HIGH


func _on_fps_selected(idx: int) -> void:
	if _is_updating() or ProfileState == null:
		return
	ProfileState.target_fps = 30 if idx == 0 else 60
	Engine.max_fps = ProfileState.target_fps
	_modal.call("set_active_index", _fps_btns, 0 if idx == 0 else 1)
	GameTheme.emit_ui_sfx("ui_toggle")
	_modal.call("commit_settings_change")


func _on_quality_selected(idx: int) -> void:
	if _is_updating() or ProfileState == null:
		return
	var clamped: int = clampi(idx, 0, 2)
	var quality: String = _index_to_quality(clamped)
	var suggested_aa: String = _recommended_aa_for_quality(quality)
	var suggested_shadow: String = _recommended_shadow_for_quality(quality)
	var suggested_res: float = clampf(_recommended_res_scale_for_quality(quality), GameConstants.MOBILE_RES_SCALE_MIN, GameConstants.MOBILE_RES_SCALE_MAX)
	ProfileState.graphics_quality = quality
	ProfileState.set("anti_aliasing_mode", suggested_aa)
	ProfileState.shadow_quality = suggested_shadow
	ProfileState.resolution_scale = suggested_res
	ProfileState.resolution_scale_custom = false
	_modal.call("set_active_index", _quality_btns, clamped)
	_modal.call("set_active_index", _aa_btns, _mode_to_index(AA_MODES, suggested_aa, 2), true)
	_modal.call("set_active_index", _shadow_btns, _mode_to_index(SHADOW_MODES, suggested_shadow, 2))
	_sync_pct_slider(_slider_res_scale, _lbl_res_scale_val, clampi(int(round(suggested_res * 100.0)), 60, 100))
	GameTheme.emit_ui_sfx("ui_toggle")
	_modal.call("commit_settings_change")


func _apply_mode_choice(idx: int, modes: Array[String], prop_name: String, btns: Array[Button], compact: bool = false) -> void:
	if _is_updating() or ProfileState == null:
		return
	var clamped: int = clampi(idx, 0, modes.size() - 1)
	ProfileState.set(prop_name, modes[clamped])
	_modal.call("set_active_index", btns, clamped, compact)
	GameTheme.emit_ui_sfx("ui_toggle")
	_modal.call("commit_settings_change")


func _on_aa_selected(idx: int) -> void:
	_apply_mode_choice(idx, AA_MODES, "anti_aliasing_mode", _aa_btns, true)


func _on_shadow_selected(idx: int) -> void:
	_apply_mode_choice(idx, SHADOW_MODES, "shadow_quality", _shadow_btns)


func _on_draw_dist_selected(idx: int) -> void:
	_apply_mode_choice(idx, DRAW_DIST_MODES, "draw_distance_mode", _draw_dist_btns)


func _on_traffic_density_selected(idx: int) -> void:
	_apply_mode_choice(idx, TRAFFIC_MODES, "traffic_density", _traffic_btns, true)


func _on_hud_scale_changed(val: float) -> void:
	var pct: int = clampi(int(round(val)), 80, 130)
	if _lbl_hud_scale_val != null:
		_lbl_hud_scale_val.text = "%d%%" % pct
	if _is_updating() or ProfileState == null:
		return
	ProfileState.hud_scale = clampf(float(pct) / 100.0, 0.80, 1.30)
	_modal.call("commit_settings_change")


func _on_hud_opacity_changed(val: float) -> void:
	var pct: int = clampi(int(round(val)), 35, 100)
	if _lbl_hud_opacity_val != null:
		_lbl_hud_opacity_val.text = "%d%%" % pct
	if _is_updating() or ProfileState == null:
		return
	ProfileState.hud_opacity = clampf(float(pct) / 100.0, 0.35, 1.00)
	_modal.call("commit_settings_change")


func _on_res_scale_changed(val: float) -> void:
	var pct: int = clampi(int(round(val)), 60, 100)
	if _lbl_res_scale_val != null:
		_lbl_res_scale_val.text = "%d%%" % pct
	if _is_updating() or ProfileState == null:
		return
	ProfileState.resolution_scale = clampf(float(pct) / 100.0, GameConstants.MOBILE_RES_SCALE_MIN, GameConstants.MOBILE_RES_SCALE_MAX)
	ProfileState.resolution_scale_custom = true
	_modal.call("commit_settings_change")


func _on_toggle_bool(prop_name: String, caption_key: String) -> void:
	if _is_updating() or ProfileState == null:
		return
	var next_val: bool = not bool(ProfileState.get(prop_name))
	ProfileState.set(prop_name, next_val)
	var btn_map: Dictionary = {
		"mirrors_enabled": _btn_mirrors,
		"right_pip_mirror_enabled": _btn_pip_mirror,
		"hide_aux_hud_in_cockpit": _btn_hide_aux,
		"telemetry_overlay_enabled": _btn_telemetry,
		"show_fps_counter": _sw_fps_counter,
	}
	var target_btn: Button = btn_map.get(prop_name) as Button
	if target_btn != null:
		_modal.call("set_toggle_visual", target_btn, "" if caption_key.is_empty() else _loc(caption_key), next_val)
	GameTheme.emit_ui_sfx("ui_toggle")
	_modal.call("commit_settings_change")
