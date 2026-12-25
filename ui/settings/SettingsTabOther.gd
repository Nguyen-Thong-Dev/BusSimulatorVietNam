extends RefCounted

# SettingsModal Tab 4: Scrollable Language, Dynamic Day/Night Cycle, Time/Weather,
# Quick Teleport, Tow/Rescue, Data Management & Credits/Privacy (OtherMapsTab — v0.1.22).

const ZONE_IDS: Array[String] = ["yard", "bumps", "mountain", "highway"]

var _modal: Node = null
var _lbl_language: Label = null
var _lang_btns: Array[Button] = []
var _lbl_day_night: Label = null
var _sw_day_night: Button = null
var _lbl_time_row: Label = null
var _time_preset_btns: Array[Button] = []
var _lbl_weather_row: Label = null
var _weather_btns: Array[Button] = []
var _lbl_zone_row: Label = null
var _zone_btns: Array[Button] = []
var _rescue_row: HBoxContainer = null
var _lbl_rescue_row: Label = null
var _btn_rescue: Button = null
var _lbl_data_mgmt: Label = null
var _btn_reset_settings: Button = null
var _btn_reset_save: Button = null
var _lbl_about_row: Label = null
var _btn_about: Button = null

var _current_wet_enabled: bool = false
var _current_time_preset: int = GameConstants.TimePreset.DAY
var _current_zone_idx: int = 0


func build(modal: Node, parent: Control) -> Control:
	_modal = modal
	var scroll: ScrollContainer = ScrollContainer.new()
	scroll.name = "OtherMapsTab"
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

	# Row 1: Language (Tieng Viet / English)
	var r1: Dictionary = _modal.call("add_segmented_row", box, 2, _on_language_selected, 50.0, 186.0, 16)
	_lbl_language = r1["label"] as Label
	_lang_btns = r1["buttons"] as Array[Button]
	_lang_btns[0].text = "Tiếng Việt"
	_lang_btns[1].text = "English"

	# Row 2: Dynamic Day/Night Cycle ToggleSwitch (ProfileState.dynamic_day_night_cycle)
	var r2: Dictionary = _modal.call("add_toggle_row", box, _on_day_night_toggled, 186.0, 48.0)
	_lbl_day_night = r2["label"] as Label
	_sw_day_night = r2["toggle"] as Button
	if _sw_day_night != null:
		_sw_day_night.name = "DayNightCycleToggle"

	# Row 3: Time of Day (Day / Sunset / Night — snaps immediately & updates live cycle anchor)
	var r3: Dictionary = _modal.call("add_segmented_row", box, 3, _on_time_preset_selected, 48.0, 186.0, 16)
	_lbl_time_row = r3["label"] as Label
	_time_preset_btns = r3["buttons"] as Array[Button]

	# Row 4: Road Surface / Weather (Dry / Wet)
	var r4: Dictionary = _modal.call("add_segmented_row", box, 2, _on_weather_selected, 48.0, 186.0, 16)
	_lbl_weather_row = r4["label"] as Label
	_weather_btns = r4["buttons"] as Array[Button]

	# Row 5: Quick Teleport / Default Spawn Zone
	var r5: Dictionary = _modal.call("add_segmented_row", box, 4, _on_zone_selected, 48.0, 186.0, 14, true)
	_lbl_zone_row = r5["label"] as Label
	_zone_btns = r5["buttons"] as Array[Button]

	# Row 6 (in-game only): Tow / Rescue
	_rescue_row = _make_labeled_row(box)
	_rescue_row.visible = bool(_modal.get("_in_game_mode"))
	_lbl_rescue_row = _rescue_row.get_child(0) as Label
	_btn_rescue = _make_full_button(_rescue_row, "RescueButton", "btn_rescue", "btn_rescue_hover", 50.0, 16, _on_rescue_pressed)
	_modal.call("apply_button_icon", _btn_rescue, "rescue", 24)

	# Row 7: Data & Defaults (Reset Settings [steel] + Reset Save Data [crimson])
	var data_row: HBoxContainer = _make_labeled_row(box)
	_lbl_data_mgmt = data_row.get_child(0) as Label
	var data_group: HBoxContainer = HBoxContainer.new()
	data_group.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	data_group.add_theme_constant_override("separation", 8)
	data_row.add_child(data_group)
	_btn_reset_settings = _make_full_button(
		data_group, "ResetSettingsButton", "btn_normal", "btn_hover", 48.0, 15, _on_reset_settings_pressed
	)
	_btn_reset_save = _make_full_button(
		data_group, "ResetSaveButton", "btn_close", "btn_close_hover", 48.0, 15, _on_reset_save_pressed
	)

	# Row 8: About & Legal (Credits & Privacy Policy)
	var about_row: HBoxContainer = _make_labeled_row(box)
	_lbl_about_row = about_row.get_child(0) as Label
	_btn_about = _make_full_button(
		about_row, "AboutPrivacyButton", "btn_normal", "btn_hover", 48.0, 15, _on_about_pressed
	)
	_modal.call("apply_button_icon", _btn_about, "telemetry", 22)

	return scroll


func init_from_profile() -> void:
	if ProfileState == null:
		return
	_current_time_preset = clampi(
		ProfileState.departure_time_preset,
		GameConstants.TimePreset.DAY,
		GameConstants.TimePreset.NIGHT
	)
	_current_wet_enabled = ProfileState.departure_weather_wet
	var init_z: int = ZONE_IDS.find(ProfileState.departure_zone_id)
	_current_zone_idx = init_z if init_z >= 0 else 0


func set_in_game_mode(in_game: bool) -> void:
	if _rescue_row != null and is_instance_valid(_rescue_row):
		_rescue_row.visible = in_game


func apply_translations() -> void:
	if _modal == null:
		return
	var in_game: bool = bool(_modal.get("_in_game_mode"))
	for pair: Array in [
		[_lbl_language, "set_language"], [_lbl_day_night, "set_day_night_cycle"],
		[_lbl_time_row, "set_departure_time"], [_lbl_weather_row, "set_road_weather"],
		[_lbl_rescue_row, "set_rescue_btn"], [_lbl_data_mgmt, "set_data_mgmt"],
		[_lbl_about_row, "set_about_row"],
	]:
		var lbl: Label = pair[0] as Label
		if lbl != null:
			lbl.text = _loc(str(pair[1]))
	if _lbl_zone_row != null:
		_lbl_zone_row.text = _loc("set_teleport_zone") if in_game else _loc("launch_zone_label").trim_suffix(":")
	if _time_preset_btns.size() == 3:
		_time_preset_btns[0].text = _loc("time_day")
		_time_preset_btns[1].text = _loc("time_sunset")
		_time_preset_btns[2].text = _loc("time_night")
	if _weather_btns.size() == 2:
		_weather_btns[0].text = _loc("weather_dry")
		_weather_btns[1].text = _loc("weather_wet")
	if _zone_btns.size() == 4:
		_zone_btns[0].text = _loc("zone_yard")
		_zone_btns[1].text = _loc("zone_bumps")
		_zone_btns[2].text = _loc("zone_mountain")
		_zone_btns[3].text = _loc("zone_highway")
	if _btn_rescue != null:
		_btn_rescue.text = _loc("pause_rescue")
	if _btn_reset_settings != null:
		_btn_reset_settings.text = _loc("set_reset_settings_btn")
	if _btn_reset_save != null:
		_btn_reset_save.text = _loc("set_reset_save_btn")
	if _btn_about != null:
		_btn_about.text = _loc("set_about_btn")


func sync_from_profile() -> void:
	if _modal == null:
		return
	var in_game: bool = bool(_modal.get("_in_game_mode"))
	if ProfileState != null:
		_modal.call("set_active_index", _lang_btns, 1 if ProfileState.language == "en" else 0)
		if _sw_day_night != null:
			_modal.call("set_toggle_visual", _sw_day_night, "", ProfileState.dynamic_day_night_cycle)
		if not in_game:
			_current_time_preset = clampi(
				ProfileState.departure_time_preset,
				GameConstants.TimePreset.DAY,
				GameConstants.TimePreset.NIGHT
			)
			_current_wet_enabled = ProfileState.departure_weather_wet
			var z_idx: int = ZONE_IDS.find(ProfileState.departure_zone_id)
			_current_zone_idx = z_idx if z_idx >= 0 else 0

	_modal.call("set_active_index", _time_preset_btns, _current_time_preset)
	_modal.call("set_active_index", _weather_btns, 1 if _current_wet_enabled else 0)
	_modal.call("set_active_index", _zone_btns, _current_zone_idx, true)
	if _rescue_row != null:
		_rescue_row.visible = in_game


func on_event_weather_changed(weather_id: String, rain_intensity: float) -> void:
	var clean_id: String = weather_id.strip_edges().to_lower()
	_current_wet_enabled = (rain_intensity > 0.15) or (clean_id == "wet_after_rain" and rain_intensity >= 0.0)
	if _modal != null:
		_modal.call("set_active_index", _weather_btns, 1 if _current_wet_enabled else 0)


func on_event_time_of_day_changed(hour_24: float) -> void:
	var h: float = fposmod(hour_24, 24.0)
	if h >= 19.0 or h < 5.5:
		_current_time_preset = GameConstants.TimePreset.NIGHT
	elif h < 6.5 or h >= 16.5:
		_current_time_preset = GameConstants.TimePreset.SUNSET
	else:
		_current_time_preset = GameConstants.TimePreset.DAY
	if _modal != null:
		_modal.call("set_active_index", _time_preset_btns, _current_time_preset)


func cleanup() -> void:
	for arr: Array in [_lang_btns, _time_preset_btns, _weather_btns, _zone_btns]:
		arr.clear()
	_sw_day_night = null; _btn_rescue = null; _btn_reset_settings = null
	_btn_reset_save = null; _btn_about = null; _rescue_row = null
	_lbl_language = null; _lbl_day_night = null; _lbl_time_row = null
	_lbl_weather_row = null; _lbl_zone_row = null; _lbl_rescue_row = null
	_lbl_data_mgmt = null; _lbl_about_row = null
	_modal = null


func _make_labeled_row(parent: Control) -> HBoxContainer:
	var row: HBoxContainer = HBoxContainer.new()
	row.add_theme_constant_override("separation", 10)
	parent.add_child(row)
	var lbl: Label = Label.new()
	lbl.custom_minimum_size = Vector2(186.0, 0.0)
	lbl.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	GameTheme.style_label(lbl, 16, GameTheme.COL_TEXT_PRIMARY, false, true)
	row.add_child(lbl)
	return row


func _make_full_button(
	parent: Control, node_name: String, n_key: String, h_key: String,
	min_h: float, font_sz: int, cb: Callable
) -> Button:
	var btn: Button = _modal.call("create_action_button", "", n_key, h_key, 140.0, min_h, font_sz, true) as Button
	btn.name = node_name
	btn.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	btn.pressed.connect(cb)
	parent.add_child(btn)
	return btn


func _loc(key: String) -> String:
	return Localization.t(key) if Localization != null else key


func _is_updating() -> bool:
	return _modal == null or bool(_modal.get("_updating_ui"))


func _on_language_selected(idx: int) -> void:
	if _is_updating():
		return
	var next_lang: String = "en" if idx == 1 else "vi"
	if Localization != null:
		Localization.set_language(next_lang, true)
	elif ProfileState != null:
		ProfileState.language = next_lang
		ProfileState.save_profile()
	_modal.call("set_active_index", _lang_btns, 1 if next_lang == "en" else 0)
	_modal.call("on_language_changed")
	GameTheme.emit_ui_sfx("ui_toggle")


func _on_day_night_toggled() -> void:
	if _is_updating() or ProfileState == null:
		return
	ProfileState.dynamic_day_night_cycle = not ProfileState.dynamic_day_night_cycle
	if _sw_day_night != null:
		_modal.call("set_toggle_visual", _sw_day_night, "", ProfileState.dynamic_day_night_cycle)
	GameTheme.emit_ui_sfx("ui_toggle")
	_modal.call("commit_settings_change")


func _on_time_preset_selected(idx: int) -> void:
	if _is_updating():
		return
	var preset: int = clampi(idx, GameConstants.TimePreset.DAY, GameConstants.TimePreset.NIGHT)
	_current_time_preset = preset
	if ProfileState != null:
		ProfileState.departure_time_preset = preset
	_modal.call("set_active_index", _time_preset_btns, preset)
	GameTheme.emit_ui_sfx("ui_toggle")
	_modal.call("commit_settings_change")
	if bool(_modal.get("_in_game_mode")) and EventBus != null:
		EventBus.sandbox_time_preset_requested.emit(preset)


func _on_weather_selected(idx: int) -> void:
	if _is_updating():
		return
	var is_wet: bool = (idx == 1)
	_current_wet_enabled = is_wet
	if ProfileState != null:
		ProfileState.departure_weather_wet = is_wet
	_modal.call("set_active_index", _weather_btns, 1 if is_wet else 0)
	GameTheme.emit_ui_sfx("ui_toggle")
	_modal.call("commit_settings_change")
	if bool(_modal.get("_in_game_mode")) and EventBus != null:
		EventBus.weather_changed.emit(
			"wet_after_rain" if is_wet else "dry_sunny",
			0.85 if is_wet else 0.0
		)


func _on_zone_selected(idx: int) -> void:
	if _is_updating():
		return
	_current_zone_idx = clampi(idx, 0, ZONE_IDS.size() - 1)
	var zid: String = ZONE_IDS[_current_zone_idx]
	if ProfileState != null:
		ProfileState.departure_zone_id = zid
	_modal.call("set_active_index", _zone_btns, _current_zone_idx, true)
	GameTheme.emit_ui_sfx("ui_click")
	_modal.call("commit_settings_change")
	if bool(_modal.get("_in_game_mode")) and EventBus != null:
		EventBus.sandbox_teleport_requested.emit(zid)


func _on_rescue_pressed() -> void:
	GameTheme.emit_ui_sfx("ui_confirm")
	if _modal != null and bool(_modal.get("_in_game_mode")) and EventBus != null:
		EventBus.sandbox_rescue_requested.emit()
	if _modal != null:
		_modal.call("close_modal")


func _on_reset_settings_pressed() -> void:
	GameTheme.emit_ui_sfx("ui_click")
	if _modal != null and _modal.has_method("open_reset_settings_confirm"):
		_modal.call("open_reset_settings_confirm")


func _on_reset_save_pressed() -> void:
	GameTheme.emit_ui_sfx("ui_click")
	if _modal != null and _modal.has_method("open_reset_save_confirm"):
		_modal.call("open_reset_save_confirm")


func _on_about_pressed() -> void:
	GameTheme.emit_ui_sfx("ui_click")
	if _modal != null and _modal.has_method("open_about_privacy"):
		_modal.call("open_about_privacy")
