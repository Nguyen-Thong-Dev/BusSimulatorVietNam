extends RefCounted

# SettingsModal Tab 4: Language, Time/Weather, Quick Teleport & Rescue (OtherMapsTab — v0.1.19)
# Bilingual VI/EN switcher (52px sculpted buttons), Time/Weather (50px),
# 4-zone quick spawn/teleport (50px), and 52px in-game Tow/Rescue action with HD icon.

const ZONE_IDS: Array[String] = ["yard", "bumps", "mountain", "highway"]

var _modal: Node = null
var _lbl_language: Label = null
var _lang_btns: Array[Button] = []
var _lbl_time_row: Label = null
var _time_preset_btns: Array[Button] = []
var _lbl_weather_row: Label = null
var _weather_btns: Array[Button] = []
var _lbl_zone_row: Label = null
var _zone_btns: Array[Button] = []
var _rescue_row: HBoxContainer = null
var _lbl_rescue_row: Label = null
var _btn_rescue: Button = null

var _current_wet_enabled: bool = false
var _current_time_preset: int = GameConstants.TimePreset.DAY
var _current_zone_idx: int = 0


func build(modal: Node, parent: Control) -> Control:
	_modal = modal
	var box: VBoxContainer = VBoxContainer.new()
	box.name = "OtherMapsTab"
	box.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	box.size_flags_vertical = Control.SIZE_EXPAND_FILL
	box.add_theme_constant_override("separation", 12)
	parent.add_child(box)

	# Row 1: Language (Tieng Viet / English)
	var r1: Dictionary = _modal.call("add_segmented_row", box, 2, _on_language_selected, 52.0, 184.0, 16)
	_lbl_language = r1["label"] as Label
	_lang_btns = r1["buttons"] as Array[Button]
	_lang_btns[0].text = "Tiếng Việt"
	_lang_btns[1].text = "English"

	# Row 2: Time of Day
	var r2: Dictionary = _modal.call("add_segmented_row", box, 3, _on_time_preset_selected, 50.0, 184.0, 16)
	_lbl_time_row = r2["label"] as Label
	_time_preset_btns = r2["buttons"] as Array[Button]

	# Row 3: Road Surface / Weather
	var r3: Dictionary = _modal.call("add_segmented_row", box, 2, _on_weather_selected, 50.0, 184.0, 16)
	_lbl_weather_row = r3["label"] as Label
	_weather_btns = r3["buttons"] as Array[Button]

	# Row 4: Quick Teleport / Default Spawn Zone
	var r4: Dictionary = _modal.call("add_segmented_row", box, 4, _on_zone_selected, 50.0, 184.0, 14, true)
	_lbl_zone_row = r4["label"] as Label
	_zone_btns = r4["buttons"] as Array[Button]

	# Row 5 (in-game only): Tow / Rescue
	_rescue_row = HBoxContainer.new()
	_rescue_row.add_theme_constant_override("separation", 10)
	_rescue_row.visible = bool(_modal.get("_in_game_mode"))
	box.add_child(_rescue_row)

	_lbl_rescue_row = Label.new()
	_lbl_rescue_row.custom_minimum_size = Vector2(184.0, 0.0)
	_lbl_rescue_row.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	GameTheme.style_label(_lbl_rescue_row, 16, GameTheme.COL_TEXT_PRIMARY, false, true)
	_rescue_row.add_child(_lbl_rescue_row)

	_btn_rescue = _modal.call(
		"create_action_button", "", "btn_rescue", "btn_rescue_hover", 180.0, 52.0, 16, true
	) as Button
	_btn_rescue.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_modal.call("apply_button_icon", _btn_rescue, "rescue", 24)
	_btn_rescue.pressed.connect(_on_rescue_pressed)
	_rescue_row.add_child(_btn_rescue)

	return box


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
	if _lbl_language != null:
		_lbl_language.text = _loc("set_language")
	if _lbl_time_row != null:
		_lbl_time_row.text = _loc("set_departure_time")
	if _time_preset_btns.size() == 3:
		_time_preset_btns[0].text = _loc("time_day")
		_time_preset_btns[1].text = _loc("time_sunset")
		_time_preset_btns[2].text = _loc("time_night")
	if _lbl_weather_row != null:
		_lbl_weather_row.text = _loc("set_road_weather")
	if _weather_btns.size() == 2:
		_weather_btns[0].text = _loc("weather_dry")
		_weather_btns[1].text = _loc("weather_wet")
	if _lbl_zone_row != null:
		_lbl_zone_row.text = _loc("set_teleport_zone") if in_game else _loc("launch_zone_label").trim_suffix(":")
	if _zone_btns.size() == 4:
		_zone_btns[0].text = _loc("zone_yard")
		_zone_btns[1].text = _loc("zone_bumps")
		_zone_btns[2].text = _loc("zone_mountain")
		_zone_btns[3].text = _loc("zone_highway")
	if _lbl_rescue_row != null:
		_lbl_rescue_row.text = _loc("set_rescue_btn")
	if _btn_rescue != null:
		_btn_rescue.text = _loc("pause_rescue")


func sync_from_profile() -> void:
	if _modal == null:
		return
	var in_game: bool = bool(_modal.get("_in_game_mode"))
	if ProfileState != null:
		_modal.call("set_active_index", _lang_btns, 1 if ProfileState.language == "en" else 0)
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
	if hour_24 >= 19.5 or hour_24 < 5.0:
		_current_time_preset = GameConstants.TimePreset.NIGHT
	elif hour_24 >= 15.5:
		_current_time_preset = GameConstants.TimePreset.SUNSET
	else:
		_current_time_preset = GameConstants.TimePreset.DAY
	if _modal != null:
		_modal.call("set_active_index", _time_preset_btns, _current_time_preset)


func cleanup() -> void:
	_lang_btns.clear()
	_time_preset_btns.clear()
	_weather_btns.clear()
	_zone_btns.clear()
	_btn_rescue = null
	_rescue_row = null
	_lbl_language = null
	_lbl_time_row = null
	_lbl_weather_row = null
	_lbl_zone_row = null
	_lbl_rescue_row = null
	_modal = null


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
