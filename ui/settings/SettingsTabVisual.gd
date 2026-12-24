extends RefCounted

# SettingsModal Tab 2: Graphics, Anti-Aliasing, HUD Scale, Mirrors & HUD (GraphicsEnvTab — v0.1.19)
# Exposes _quality_btns (size 3) & _aa_btns (size 4) to SettingsModal, uniform 48px thumb-sized rows,
# live HUD Scale (80% - 130%) slider mapped to ProfileState.hud_scale, and 48px ToggleSwitch controls.

const AA_MODES: Array[String] = ["off", "fxaa", "msaa_2x", "msaa_2x_fxaa"]

var _modal: Node = null
var _lbl_fps_row: Label = null
var _lbl_quality_row: Label = null
var _lbl_aa_row: Label = null
var _lbl_hud_scale: Label = null
var _lbl_hud_scale_val: Label = null
var _slider_hud_scale: HSlider = null
var _lbl_mirrors_row: Label = null
var _lbl_hud_row: Label = null
var _fps_btns: Array[Button] = []
var _quality_btns: Array[Button] = []
var _aa_btns: Array[Button] = []
var _btn_mirrors: Button = null
var _btn_pip_mirror: Button = null
var _btn_hide_aux: Button = null
var _btn_telemetry: Button = null


func build(modal: Node, parent: Control) -> Control:
	_modal = modal
	var box: VBoxContainer = VBoxContainer.new()
	box.name = "GraphicsEnvTab"
	box.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	box.size_flags_vertical = Control.SIZE_EXPAND_FILL
	box.add_theme_constant_override("separation", 10)
	parent.add_child(box)

	# Row 1: FPS Limit (30 / 60)
	var r1: Dictionary = _modal.call("add_segmented_row", box, 2, _on_fps_selected, 48.0, 186.0, 16)
	_lbl_fps_row = r1["label"] as Label
	_fps_btns = r1["buttons"] as Array[Button]
	_fps_btns[0].text = "30 FPS"
	_fps_btns[1].text = "60 FPS"

	# Row 2: Graphics Quality (3 buttons: Low / Mid / High -> _quality_btns)
	var r2: Dictionary = _modal.call("add_segmented_row", box, 3, _on_quality_selected, 48.0, 186.0, 16)
	_lbl_quality_row = r2["label"] as Label
	_quality_btns = r2["buttons"] as Array[Button]

	# Row 3: Anti-Aliasing (4 buttons: Off / FXAA / MSAA 2x / MSAA 2x+FXAA -> _aa_btns)
	var r3: Dictionary = _modal.call("add_segmented_row", box, 4, _on_aa_selected, 48.0, 186.0, 14, true)
	_lbl_aa_row = r3["label"] as Label
	_aa_btns = r3["buttons"] as Array[Button]

	# Row 4: HUD Scale (80% - 130% live mobile thumb sizing)
	var r4: Dictionary = _modal.call("add_slider_row", box, 80.0, 130.0, 5.0, _on_hud_scale_changed, 186.0, 48.0, 17)
	_lbl_hud_scale = r4["label"] as Label
	_lbl_hud_scale_val = r4["value_label"] as Label
	_slider_hud_scale = r4["slider"] as HSlider

	# Row 5: Mirrors (3D Mirrors / Right PiP ToggleSwitches)
	var mirror_row: HBoxContainer = HBoxContainer.new()
	mirror_row.add_theme_constant_override("separation", 10)
	box.add_child(mirror_row)
	_lbl_mirrors_row = _make_row_label(mirror_row, 186.0)

	var mirror_group: HBoxContainer = HBoxContainer.new()
	mirror_group.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	mirror_group.add_theme_constant_override("separation", 18)
	mirror_row.add_child(mirror_group)

	_btn_mirrors = _add_switch(mirror_group, _on_toggle_mirrors)
	_btn_pip_mirror = _add_switch(mirror_group, _on_toggle_pip_mirror)

	# Row 6: HUD Display (Compact 1P / Physics Telemetry ToggleSwitches)
	var hud_row: HBoxContainer = HBoxContainer.new()
	hud_row.add_theme_constant_override("separation", 10)
	box.add_child(hud_row)
	_lbl_hud_row = _make_row_label(hud_row, 186.0)

	var hud_group: HBoxContainer = HBoxContainer.new()
	hud_group.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	hud_group.add_theme_constant_override("separation", 18)
	hud_row.add_child(hud_group)

	_btn_hide_aux = _add_switch(hud_group, _on_toggle_hide_aux)
	_btn_telemetry = _add_switch(hud_group, _on_toggle_telemetry)

	return box


func get_quality_buttons() -> Array[Button]:
	return _quality_btns.duplicate()


func get_aa_buttons() -> Array[Button]:
	return _aa_btns.duplicate()


func apply_translations() -> void:
	if _modal == null:
		return
	if _lbl_fps_row != null:
		_lbl_fps_row.text = _loc("set_fps")
	if _lbl_quality_row != null:
		_lbl_quality_row.text = _loc("set_quality")
	if _quality_btns.size() == 3:
		_quality_btns[0].text = _loc("set_qual_low")
		_quality_btns[1].text = _loc("set_qual_med")
		_quality_btns[2].text = _loc("set_qual_high")
	if _lbl_aa_row != null:
		_lbl_aa_row.text = _loc("set_aa")
	if _aa_btns.size() == 4:
		_aa_btns[0].text = _loc("set_aa_off")
		_aa_btns[1].text = "FXAA"
		_aa_btns[2].text = "MSAA 2x"
		_aa_btns[3].text = "MSAA 2x+FXAA"
	if _lbl_hud_scale != null:
		_lbl_hud_scale.text = _loc("set_hud_scale")
	if _lbl_mirrors_row != null:
		_lbl_mirrors_row.text = _loc("set_mirrors")
	if _lbl_hud_row != null:
		_lbl_hud_row.text = _loc("set_hud_opts")
	if _btn_mirrors != null and _btn_mirrors.has_method("set_caption"):
		_btn_mirrors.call("set_caption", _loc("set_mirror_3d"))
	if _btn_pip_mirror != null and _btn_pip_mirror.has_method("set_caption"):
		_btn_pip_mirror.call("set_caption", _loc("set_mirror_pip"))
	if _btn_hide_aux != null and _btn_hide_aux.has_method("set_caption"):
		_btn_hide_aux.call("set_caption", _loc("set_hide_aux"))
	if _btn_telemetry != null and _btn_telemetry.has_method("set_caption"):
		_btn_telemetry.call("set_caption", _loc("set_telemetry"))


func sync_from_profile() -> void:
	if _modal == null or ProfileState == null:
		return
	_modal.call("set_active_index", _fps_btns, 0 if ProfileState.target_fps <= 30 else 1)
	_modal.call("set_active_index", _quality_btns, _quality_to_index(ProfileState.graphics_quality))
	var raw_aa: Variant = ProfileState.get("anti_aliasing_mode")
	var cur_aa: String = str(raw_aa) if (raw_aa != null and not str(raw_aa).strip_edges().is_empty()) else _recommended_aa_for_quality(ProfileState.graphics_quality)
	_modal.call("set_active_index", _aa_btns, _aa_mode_to_index(cur_aa), true)
	var hud_pct: int = clampi(int(round(ProfileState.hud_scale * 100.0)), 80, 130)
	if _slider_hud_scale != null:
		_slider_hud_scale.value = float(hud_pct)
	if _lbl_hud_scale_val != null:
		_lbl_hud_scale_val.text = "%d%%" % hud_pct
	_modal.call("set_toggle_visual", _btn_mirrors, _loc("set_mirror_3d"), ProfileState.mirrors_enabled)
	_modal.call("set_toggle_visual", _btn_pip_mirror, _loc("set_mirror_pip"), ProfileState.right_pip_mirror_enabled)
	_modal.call("set_toggle_visual", _btn_hide_aux, _loc("set_hide_aux"), ProfileState.hide_aux_hud_in_cockpit)
	_modal.call("set_toggle_visual", _btn_telemetry, _loc("set_telemetry"), ProfileState.telemetry_overlay_enabled)


func cleanup() -> void:
	_fps_btns.clear()
	_quality_btns.clear()
	_aa_btns.clear()
	_slider_hud_scale = null
	_btn_mirrors = null
	_btn_pip_mirror = null
	_btn_hide_aux = null
	_btn_telemetry = null
	_lbl_fps_row = null
	_lbl_quality_row = null
	_lbl_aa_row = null
	_lbl_hud_scale = null
	_lbl_hud_scale_val = null
	_lbl_mirrors_row = null
	_lbl_hud_row = null
	_modal = null


func _make_row_label(parent: Control, min_w: float) -> Label:
	var lbl: Label = Label.new()
	lbl.custom_minimum_size = Vector2(min_w, 0.0)
	lbl.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	GameTheme.style_label(lbl, 16, GameTheme.COL_TEXT_PRIMARY, false, true)
	parent.add_child(lbl)
	return lbl


func _add_switch(parent: Control, cb: Callable) -> Button:
	var sw: Button = _modal.call("create_toggle_switch", "", 48.0, 16, cb, 160.0) as Button
	sw.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	parent.add_child(sw)
	return sw


func _loc(key: String) -> String:
	return Localization.t(key) if Localization != null else key


func _is_updating() -> bool:
	return _modal == null or bool(_modal.get("_updating_ui"))


func _quality_to_index(quality: String) -> int:
	match quality.strip_edges().to_lower():
		"low":
			return 0
		"medium":
			return 1
		_:
			return 2


func _index_to_quality(idx: int) -> String:
	match idx:
		0:
			return "low"
		1:
			return "medium"
		_:
			return "high"


func _recommended_aa_for_quality(quality: String) -> String:
	if ProfileState != null and ProfileState.has_method("get_recommended_aa_for_quality"):
		return str(ProfileState.call("get_recommended_aa_for_quality", quality))
	match quality.strip_edges().to_lower():
		"low":
			return "off"
		"medium":
			return "msaa_2x"
		_:
			return "msaa_2x_fxaa"


func _aa_mode_to_index(mode: String) -> int:
	var clean: String = mode.strip_edges().to_lower()
	var idx: int = AA_MODES.find(clean)
	return idx if idx >= 0 else 2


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
	ProfileState.graphics_quality = _index_to_quality(clamped)
	var suggested_aa: String = _recommended_aa_for_quality(ProfileState.graphics_quality)
	ProfileState.set("anti_aliasing_mode", suggested_aa)
	_modal.call("set_active_index", _quality_btns, clamped)
	_modal.call("set_active_index", _aa_btns, _aa_mode_to_index(suggested_aa), true)
	GameTheme.emit_ui_sfx("ui_toggle")
	_modal.call("commit_settings_change")


func _on_aa_selected(idx: int) -> void:
	if _is_updating() or ProfileState == null:
		return
	var clamped: int = clampi(idx, 0, AA_MODES.size() - 1)
	ProfileState.set("anti_aliasing_mode", AA_MODES[clamped])
	_modal.call("set_active_index", _aa_btns, clamped, true)
	GameTheme.emit_ui_sfx("ui_toggle")
	_modal.call("commit_settings_change")


func _on_hud_scale_changed(val: float) -> void:
	var pct: int = clampi(int(round(val)), 80, 130)
	if _lbl_hud_scale_val != null:
		_lbl_hud_scale_val.text = "%d%%" % pct
	if _is_updating() or ProfileState == null:
		return
	ProfileState.hud_scale = clampf(float(pct) / 100.0, 0.80, 1.30)
	_modal.call("commit_settings_change")


func _on_toggle_mirrors() -> void:
	if _is_updating() or ProfileState == null:
		return
	ProfileState.mirrors_enabled = not ProfileState.mirrors_enabled
	_modal.call("set_toggle_visual", _btn_mirrors, _loc("set_mirror_3d"), ProfileState.mirrors_enabled)
	GameTheme.emit_ui_sfx("ui_toggle")
	_modal.call("commit_settings_change")


func _on_toggle_pip_mirror() -> void:
	if _is_updating() or ProfileState == null:
		return
	ProfileState.right_pip_mirror_enabled = not ProfileState.right_pip_mirror_enabled
	_modal.call("set_toggle_visual", _btn_pip_mirror, _loc("set_mirror_pip"), ProfileState.right_pip_mirror_enabled)
	GameTheme.emit_ui_sfx("ui_toggle")
	_modal.call("commit_settings_change")


func _on_toggle_hide_aux() -> void:
	if _is_updating() or ProfileState == null:
		return
	ProfileState.hide_aux_hud_in_cockpit = not ProfileState.hide_aux_hud_in_cockpit
	_modal.call("set_toggle_visual", _btn_hide_aux, _loc("set_hide_aux"), ProfileState.hide_aux_hud_in_cockpit)
	GameTheme.emit_ui_sfx("ui_toggle")
	_modal.call("commit_settings_change")


func _on_toggle_telemetry() -> void:
	if _is_updating() or ProfileState == null:
		return
	ProfileState.telemetry_overlay_enabled = not ProfileState.telemetry_overlay_enabled
	_modal.call("set_toggle_visual", _btn_telemetry, _loc("set_telemetry"), ProfileState.telemetry_overlay_enabled)
	GameTheme.emit_ui_sfx("ui_toggle")
	_modal.call("commit_settings_change")
