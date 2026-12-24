extends RefCounted

# SettingsModal Tab 1: Coach Specs, Dynamic Load, Driver Assists & Livery (SpecsLoadTab — v0.1.19)
# Zero ScrollContainer; compact sculpted inset coach specs header, 48px touch rows (50x48 steppers),
# 5 smooth 42px ToggleSwitch assists (exposing _btn_esc to SettingsModal), and LiveryPngValidator guard.

const _LiveryValidatorScript := preload("res://ui/settings/LiveryPngValidator.gd")

const PASSENGER_PRESETS: Array[int] = [0, 15, 28, 45]
const LUGGAGE_PRESETS: Array[float] = [0.0, 420.0, 900.0]
const FUEL_PRESETS: Array[float] = [0.25, 0.50, 0.85, 1.0]

var _modal: Node = null
var _spec_panel: PanelContainer = null
var _lbl_spec_line1: Label = null
var _lbl_spec_line2: Label = null
var _lbl_spec_mass: Label = null
var _lbl_pax_row: Label = null
var _lbl_pax_val: Label = null
var _lbl_luggage_row: Label = null
var _lbl_fuel_row: Label = null
var _lbl_assists_row: Label = null
var _lbl_livery_row: Label = null
var _lbl_livery_status: Label = null
var _pax_btns: Array[Button] = []
var _luggage_btns: Array[Button] = []
var _fuel_btns: Array[Button] = []
var _btn_abs: Button = null
var _btn_tcs: Button = null
var _btn_esc: Button = null
var _btn_hill: Button = null
var _btn_auto_kneel: Button = null
var _livery_btns: Array[Button] = []
var _user_livery_cursor: int = 0
var _livery_error_msg: String = ""

func build(modal: Node, parent: Control) -> Control:
	_modal = modal
	var box: VBoxContainer = VBoxContainer.new()
	box.name = "SpecsLoadTab"
	box.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	box.size_flags_vertical = Control.SIZE_EXPAND_FILL
	box.add_theme_constant_override("separation", 5)
	parent.add_child(box)

	# Sleek sculpted inset spec summary card (zero scroll)
	_spec_panel = PanelContainer.new()
	_spec_panel.add_theme_stylebox_override("panel", _modal.call("get_style", "spec_box") as StyleBox)
	box.add_child(_spec_panel)

	var spec_v: VBoxContainer = VBoxContainer.new()
	spec_v.add_theme_constant_override("separation", 1)
	_spec_panel.add_child(spec_v)
	_lbl_spec_line1 = _make_spec_label(spec_v, 15, GameTheme.COL_TEXT_AMBER, true, true)
	_lbl_spec_line2 = _make_spec_label(spec_v, 13, GameTheme.COL_TEXT_MUTED, false, false)
	_lbl_spec_mass = _make_spec_label(spec_v, 14, GameTheme.COL_TEXT_PRIMARY, false, true)

	# Row: Passengers (0 / 15 / 28 / 45 + -5 / +5 stepper + live count)
	var pax_row: HBoxContainer = HBoxContainer.new()
	pax_row.add_theme_constant_override("separation", 6)
	box.add_child(pax_row)
	_lbl_pax_row = _make_row_label(pax_row, 136.0)

	for pi: int in range(PASSENGER_PRESETS.size()):
		var pb: Button = _modal.call("create_segment_button", str(PASSENGER_PRESETS[pi]), 46.0, 48.0, 16, true) as Button
		pb.pressed.connect(_on_pax_preset_selected.bind(pi))
		pax_row.add_child(pb)
		_pax_btns.append(pb)

	for step_val: int in [-5, 5]:
		var sb: Button = _modal.call("create_segment_button", "%+d" % step_val, 50.0, 48.0, 15, true) as Button
		sb.size_flags_horizontal = Control.SIZE_FILL
		sb.pressed.connect(_on_pax_step.bind(step_val))
		pax_row.add_child(sb)

	_lbl_pax_val = Label.new()
	_lbl_pax_val.custom_minimum_size = Vector2(58.0, 0.0)
	_lbl_pax_val.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	_lbl_pax_val.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	GameTheme.style_label(_lbl_pax_val, 16, GameTheme.COL_TEXT_AMBER, true, true)
	pax_row.add_child(_lbl_pax_val)

	# Row: Luggage (0 kg / 420 kg / 900 kg)
	var r_lug: Dictionary = _modal.call("add_segmented_row", box, 3, _on_luggage_selected, 48.0, 136.0, 16, true)
	_lbl_luggage_row = r_lug["label"] as Label
	_luggage_btns = r_lug["buttons"] as Array[Button]
	_luggage_btns[0].text = "0 kg"
	_luggage_btns[1].text = "420 kg"
	_luggage_btns[2].text = "900 kg"

	# Row: Fuel (25% / 50% / 85% / 100%)
	var r_fuel: Dictionary = _modal.call("add_segmented_row", box, 4, _on_fuel_selected, 48.0, 136.0, 16, true)
	_lbl_fuel_row = r_fuel["label"] as Label
	_fuel_btns = r_fuel["buttons"] as Array[Button]
	_fuel_btns[0].text = "25%"
	_fuel_btns[1].text = "50%"
	_fuel_btns[2].text = "85%"
	_fuel_btns[3].text = "100%"

	# Row: Driver Assists (5 smooth ToggleSwitch controls in clean 2-row strip; _btn_esc preserved)
	var assist_row: HBoxContainer = HBoxContainer.new()
	assist_row.add_theme_constant_override("separation", 10)
	box.add_child(assist_row)
	_lbl_assists_row = _make_row_label(assist_row, 136.0)

	var assist_v: VBoxContainer = VBoxContainer.new()
	assist_v.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	assist_v.add_theme_constant_override("separation", 4)
	assist_row.add_child(assist_v)

	var assist_top: HBoxContainer = HBoxContainer.new()
	assist_top.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	assist_top.add_theme_constant_override("separation", 14)
	assist_v.add_child(assist_top)

	var assist_bot: HBoxContainer = HBoxContainer.new()
	assist_bot.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	assist_bot.add_theme_constant_override("separation", 14)
	assist_v.add_child(assist_bot)

	_btn_abs = _add_assist_toggle(assist_top, "ABS", _on_toggle_assist.bind("abs_enabled", "ABS", true))
	_btn_tcs = _add_assist_toggle(assist_top, "TCS", _on_toggle_assist.bind("tcs_enabled", "TCS", true))
	_btn_esc = _add_assist_toggle(assist_top, "ESC", _on_toggle_assist.bind("esc_enabled", "ESC", true))
	_btn_hill = _add_assist_toggle(assist_bot, "", _on_toggle_assist.bind("hill_assist_enabled", "set_assist_hill", true))
	_btn_auto_kneel = _add_assist_toggle(assist_bot, "", _on_toggle_assist.bind("auto_kneel_on_door", "set_assist_kneel", false))

	# Row: Livery (Default / UV Template / Custom PNG)
	var r_liv: Dictionary = _modal.call("add_segmented_row", box, 3, _on_livery_selected, 48.0, 136.0, 16, true)
	_lbl_livery_row = r_liv["label"] as Label
	_livery_btns = r_liv["buttons"] as Array[Button]

	_lbl_livery_status = Label.new()
	_lbl_livery_status.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	GameTheme.style_label(_lbl_livery_status, 13, GameTheme.COL_TEXT_MUTED, false, false)
	box.add_child(_lbl_livery_status)

	return box

func get_esc_button() -> Button:
	return _btn_esc

func clear_livery_error() -> void:
	_livery_error_msg = ""

func apply_translations() -> void:
	if _modal == null:
		return
	if _lbl_pax_row != null:
		_lbl_pax_row.text = _loc("set_passengers")
	if _lbl_luggage_row != null:
		_lbl_luggage_row.text = _loc("set_luggage")
	if _lbl_fuel_row != null:
		_lbl_fuel_row.text = _loc("set_fuel")
	if _lbl_assists_row != null:
		_lbl_assists_row.text = _loc("set_assists")
	if _lbl_livery_row != null:
		_lbl_livery_row.text = _loc("set_livery")
	if _livery_btns.size() == 3:
		_livery_btns[0].text = _loc("garage_livery_default")
		_livery_btns[1].text = _loc("garage_livery_template")
		_livery_btns[2].text = "Custom PNG" if _is_english() else "Skin PNG"
	if _btn_hill != null and _btn_hill.has_method("set_caption"):
		_btn_hill.call("set_caption", _loc("set_assist_hill"))
	if _btn_auto_kneel != null and _btn_auto_kneel.has_method("set_caption"):
		_btn_auto_kneel.call("set_caption", _loc("set_assist_kneel"))

func sync_from_profile() -> void:
	if _modal == null:
		return
	if ProfileState != null:
		_modal.call("set_active_index", _pax_btns, PASSENGER_PRESETS.find(ProfileState.passenger_count), true)
		_modal.call("set_active_index", _luggage_btns, _nearest_float_idx(LUGGAGE_PRESETS, ProfileState.luggage_mass_kg), true)
		_modal.call("set_active_index", _fuel_btns, _nearest_float_idx(FUEL_PRESETS, ProfileState.fuel_fill_ratio), true)
		_modal.call("set_toggle_visual", _btn_abs, "ABS", ProfileState.abs_enabled, true)
		_modal.call("set_toggle_visual", _btn_tcs, "TCS", ProfileState.tcs_enabled, true)
		_modal.call("set_toggle_visual", _btn_esc, "ESC", _get_profile_esc_enabled(), true)
		_modal.call("set_toggle_visual", _btn_hill, _loc("set_assist_hill"), ProfileState.hill_assist_enabled, true)
		_modal.call("set_toggle_visual", _btn_auto_kneel, _loc("set_assist_kneel"), ProfileState.auto_kneel_on_door, true)
		sync_livery_selection_ui(ProfileState.active_livery_path)
	refresh_specs_and_load_ui()

func refresh_specs_and_load_ui() -> void:
	if _modal == null:
		return
	var s: Dictionary = {"name": "BlueSky 45 Touring (BS-120S)", "hp": 375, "nm": 1800, "curb": 12800.0, "gvw": 17200.0, "fuel_cap": 380.0}
	var catalog_bus: Dictionary = DataCatalog.get_default_bus() if DataCatalog != null else {}
	if not catalog_bus.is_empty():
		_merge_spec_dict(s, catalog_bus)
	var bus_ref: Node = _modal.get("_bus_ref") as Node
	if bus_ref != null and is_instance_valid(bus_ref) and bus_ref.has_method("get_specs_summary"):
		var sv: Variant = bus_ref.call("get_specs_summary")
		if sv is Dictionary and not (sv as Dictionary).is_empty():
			_merge_spec_dict(s, sv as Dictionary)

	var drive_str: String = "RWD BS-6MT 6-Speed" if _is_english() else "RWD BS-6MT 6 cấp"
	var susp_str: String = "ECAS 6 Air-Ride" if _is_english() else "Bầu hơi ECAS 6 bóng"
	var pax: int = ProfileState.passenger_count if ProfileState != null else 28
	var lug_kg: float = ProfileState.luggage_mass_kg if ProfileState != null else 420.0
	var fuel_r: float = ProfileState.fuel_fill_ratio if ProfileState != null else 0.85
	var curb_kg: float = float(s["curb"])
	var gvw_cap_kg: float = float(s["gvw"])
	var fuel_l: float = float(s["fuel_cap"]) * fuel_r
	var payload_kg: float = float(pax) * GameConstants.PASSENGER_AVG_MASS_KG + lug_kg + fuel_l * GameConstants.DIESEL_DENSITY_KG_PER_L
	var total_kg: float = curb_kg + payload_kg

	if _lbl_spec_line1 != null:
		_lbl_spec_line1.text = "%s | %d HP / %d Nm | %.1f-%.1ft" % [str(s["name"]), int(s["hp"]), int(s["nm"]), curb_kg / 1000.0, gvw_cap_kg / 1000.0]
	if _lbl_spec_line2 != null:
		_lbl_spec_line2.text = "%s | %s | 12.18x2.50x3.56m | 295/80R22.5" % [drive_str, susp_str]
	if _lbl_spec_mass != null:
		var mass_fmt: String = (
			"Live Weight: Curb %.0f kg + Load %.0f kg = %.0f kg / %.0f kg (%.0f L)"
			if _is_english()
			else "Tổng tải trọng: Tự trọng %.0f kg + Tải %.0f kg = %.0f kg / %.0f kg (%.0f L)"
		)
		_lbl_spec_mass.text = mass_fmt % [curb_kg, payload_kg, total_kg, gvw_cap_kg, fuel_l]
	if _lbl_pax_val != null:
		_lbl_pax_val.text = "%d/45" % pax

func sync_livery_selection_ui(path: String) -> void:
	if _modal == null:
		return
	var p: String = path.strip_edges()
	var can_set_msg: bool = _lbl_livery_status != null and _livery_error_msg.is_empty()
	if can_set_msg:
		_lbl_livery_status.add_theme_color_override("font_color", GameTheme.COL_TEXT_MUTED)
	if p == GameConstants.TEMPLATE_LIVERY_PATH:
		_modal.call("set_active_index", _livery_btns, 1, true)
		if can_set_msg:
			_lbl_livery_status.text = _loc("hud_livery_tpl_lbl")
	elif p.begins_with(GameConstants.LIVERY_USER_DIR):
		_modal.call("set_active_index", _livery_btns, 2, true)
		if can_set_msg:
			_lbl_livery_status.text = Localization.tf("hud_livery_custom_fmt", [p.get_file()]) if Localization != null else p.get_file()
	else:
		_modal.call("set_active_index", _livery_btns, 0, true)
		if can_set_msg:
			_lbl_livery_status.text = _loc("hud_livery_default_lbl")

func apply_livery_path(livery_path: String) -> void:
	if _modal == null:
		return
	_livery_error_msg = ""
	var clean: String = livery_path.strip_edges().replace("\\", "/")
	var applied: bool = false
	var bus_ref: Node = _modal.get("_bus_ref") as Node
	if bus_ref != null and is_instance_valid(bus_ref) and bus_ref.has_method("apply_custom_livery"):
		applied = bool(bus_ref.call("apply_custom_livery", clean))
	else:
		applied = _LiveryValidatorScript.validate_livery_path(clean)
	if applied and ProfileState != null:
		ProfileState.active_livery_path = clean
		sync_livery_selection_ui(clean)
		_modal.call("commit_settings_change")
	elif not applied:
		_livery_error_msg = _LiveryValidatorScript.format_invalid_error(clean, _is_english())
		if _lbl_livery_status != null:
			_lbl_livery_status.add_theme_color_override("font_color", GameTheme.COL_TEXT_DANGER)
			_lbl_livery_status.text = _livery_error_msg
		if ProfileState != null:
			sync_livery_selection_ui(ProfileState.active_livery_path)

func on_bus_specs_updated(_specs: Dictionary) -> void:
	refresh_specs_and_load_ui()

func on_bus_load_changed(_passengers: int, _luggage_kg: float, _fuel_liters: float, _total_mass_kg: float) -> void:
	refresh_specs_and_load_ui()

func on_bus_livery_changed(livery_path: String) -> void:
	_livery_error_msg = ""
	sync_livery_selection_ui(livery_path)

func cleanup() -> void:
	if _spec_panel != null and is_instance_valid(_spec_panel):
		_spec_panel.remove_theme_stylebox_override("panel")
	_spec_panel = null
	for arr: Array in [_pax_btns, _luggage_btns, _fuel_btns, _livery_btns]:
		arr.clear()
	_btn_abs = null
	_btn_tcs = null
	_btn_esc = null
	_btn_hill = null
	_btn_auto_kneel = null
	_lbl_spec_line1 = null
	_lbl_spec_line2 = null
	_lbl_spec_mass = null
	_lbl_pax_row = null
	_lbl_pax_val = null
	_lbl_luggage_row = null
	_lbl_fuel_row = null
	_lbl_assists_row = null
	_lbl_livery_row = null
	_lbl_livery_status = null
	_modal = null

func _make_spec_label(parent: Control, font_sz: int, col: Color, use_disp: bool, bold: bool) -> Label:
	var lbl: Label = Label.new()
	lbl.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	GameTheme.style_label(lbl, font_sz, col, use_disp, bold)
	parent.add_child(lbl)
	return lbl

func _make_row_label(parent: Control, width: float) -> Label:
	var lbl: Label = Label.new()
	lbl.custom_minimum_size = Vector2(width, 0.0)
	lbl.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	GameTheme.style_label(lbl, 16, GameTheme.COL_TEXT_PRIMARY, false, true)
	parent.add_child(lbl)
	return lbl

func _add_assist_toggle(parent: Control, caption: String, cb: Callable) -> Button:
	var sw: Button = _modal.call("create_toggle_switch", caption, 42.0, 15, cb, 128.0) as Button
	sw.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	parent.add_child(sw)
	return sw

func _merge_spec_dict(target: Dictionary, src: Dictionary) -> void:
	for k: String in ["bus_name", "display_name", "name"]:
		if src.has(k):
			target["name"] = str(src[k])
			break
	var mass_d: Variant = src.get("mass_and_load", null)
	if mass_d is Dictionary:
		var md: Dictionary = mass_d as Dictionary
		target["curb"] = float(md.get("curb_mass_kg", target["curb"]))
		target["gvw"] = float(md.get("max_gvw_kg", target["gvw"]))
		target["fuel_cap"] = float(md.get("fuel_capacity_l", target["fuel_cap"]))
	if src.has("curb_mass_kg"):
		target["curb"] = float(src["curb_mass_kg"])
	if src.has("max_gvw_kg") or src.has("gvw_max_kg"):
		target["gvw"] = float(src.get("max_gvw_kg", src.get("gvw_max_kg", target["gvw"])))
	if src.has("fuel_capacity_l") or src.has("fuel_capacity_liters"):
		target["fuel_cap"] = float(src.get("fuel_capacity_l", src.get("fuel_capacity_liters", target["fuel_cap"])))
	var eng_d: Variant = src.get("engine", null)
	if eng_d is Dictionary:
		var ed: Dictionary = eng_d as Dictionary
		target["hp"] = int(round(float(ed.get("max_power_hp", ed.get("max_hp", target["hp"])))))
		target["nm"] = int(round(float(ed.get("max_torque_nm", target["nm"]))))
	if src.has("max_power_hp"):
		target["hp"] = int(round(float(src["max_power_hp"])))
	if src.has("max_torque_nm"):
		target["nm"] = int(round(float(src["max_torque_nm"])))

func _loc(key: String) -> String:
	return Localization.t(key) if Localization != null else key

func _is_english() -> bool:
	return Localization != null and Localization.get_language() == Localization.LANG_EN

func _is_updating() -> bool:
	return _modal == null or bool(_modal.get("_updating_ui"))

func _nearest_float_idx(arr: Array[float], value: float) -> int:
	var best_i: int = 0
	var best_d: float = 999999.0
	for i: int in range(arr.size()):
		var d: float = absf(arr[i] - value)
		if d < best_d:
			best_d = d
			best_i = i
	return best_i

func _get_profile_esc_enabled() -> bool:
	if ProfileState == null:
		return true
	var raw_esc: Variant = ProfileState.get("esc_enabled")
	return true if raw_esc == null else bool(raw_esc)

func _apply_live_load_to_bus() -> void:
	if ProfileState == null or _modal == null:
		return
	var bus_ref: Node = _modal.get("_bus_ref") as Node
	if bus_ref != null and is_instance_valid(bus_ref) and bus_ref.has_method("set_dynamic_load"):
		bus_ref.call("set_dynamic_load", ProfileState.passenger_count, ProfileState.luggage_mass_kg, ProfileState.fuel_fill_ratio)
	refresh_specs_and_load_ui()
	_modal.call("commit_settings_change")

func _call_set_driver_assists(target: Object, abs_on: bool, tcs_on: bool, hill_on: bool, esc_on: bool) -> void:
	if target == null or not target.has_method("set_driver_assists"):
		return
	var supports_esc: bool = false
	for m: Dictionary in target.get_method_list():
		if str(m.get("name", "")) == "set_driver_assists":
			var args: Variant = m.get("args", [])
			if args is Array and (args as Array).size() >= 4:
				supports_esc = true
			break
	if supports_esc:
		target.call("set_driver_assists", abs_on, tcs_on, hill_on, esc_on)
	else:
		target.call("set_driver_assists", abs_on, tcs_on, hill_on)

func _apply_driver_assists_to_bus() -> void:
	if ProfileState == null or _modal == null:
		return
	var esc_on: bool = _get_profile_esc_enabled()
	var bus_ref: Node = _modal.get("_bus_ref") as Node
	if bus_ref != null and is_instance_valid(bus_ref):
		if bus_ref.has_method("set_driver_assists"):
			_call_set_driver_assists(bus_ref, ProfileState.abs_enabled, ProfileState.tcs_enabled, ProfileState.hill_assist_enabled, esc_on)
		elif bus_ref.has_method("get_physics"):
			var phys: Variant = bus_ref.call("get_physics")
			if phys != null and is_instance_valid(phys) and (phys as Object).has_method("set_driver_assists"):
				_call_set_driver_assists(phys as Object, ProfileState.abs_enabled, ProfileState.tcs_enabled, ProfileState.hill_assist_enabled, esc_on)
	_modal.call("commit_settings_change")

func _on_pax_preset_selected(idx: int) -> void:
	if _is_updating() or ProfileState == null:
		return
	var ci: int = clampi(idx, 0, PASSENGER_PRESETS.size() - 1)
	ProfileState.passenger_count = PASSENGER_PRESETS[ci]
	_modal.call("set_active_index", _pax_btns, ci, true)
	GameTheme.emit_ui_sfx("ui_click")
	_apply_live_load_to_bus()

func _on_pax_step(delta_pax: int) -> void:
	if _is_updating() or ProfileState == null:
		return
	ProfileState.passenger_count = clampi(ProfileState.passenger_count + delta_pax, 0, 45)
	_modal.call("set_active_index", _pax_btns, PASSENGER_PRESETS.find(ProfileState.passenger_count), true)
	GameTheme.emit_ui_sfx("ui_click")
	_apply_live_load_to_bus()

func _on_luggage_selected(idx: int) -> void:
	if _is_updating() or ProfileState == null:
		return
	var ci: int = clampi(idx, 0, LUGGAGE_PRESETS.size() - 1)
	ProfileState.luggage_mass_kg = LUGGAGE_PRESETS[ci]
	_modal.call("set_active_index", _luggage_btns, ci, true)
	GameTheme.emit_ui_sfx("ui_click")
	_apply_live_load_to_bus()

func _on_fuel_selected(idx: int) -> void:
	if _is_updating() or ProfileState == null:
		return
	var ci: int = clampi(idx, 0, FUEL_PRESETS.size() - 1)
	ProfileState.fuel_fill_ratio = FUEL_PRESETS[ci]
	_modal.call("set_active_index", _fuel_btns, ci, true)
	GameTheme.emit_ui_sfx("ui_click")
	_apply_live_load_to_bus()

func _on_toggle_assist(prop_name: String, label_or_key: String, push_to_bus: bool) -> void:
	if _is_updating() or ProfileState == null:
		return
	var cur_val: bool = _get_profile_esc_enabled() if prop_name == "esc_enabled" else bool(ProfileState.get(prop_name))
	var next_val: bool = not cur_val
	ProfileState.set(prop_name, next_val)
	var btn_map: Dictionary = {"abs_enabled": _btn_abs, "tcs_enabled": _btn_tcs, "esc_enabled": _btn_esc, "hill_assist_enabled": _btn_hill, "auto_kneel_on_door": _btn_auto_kneel}
	var base_txt: String = _loc(label_or_key) if label_or_key.begins_with("set_") else label_or_key
	_modal.call("set_toggle_visual", btn_map.get(prop_name) as Button, base_txt, next_val, true)
	GameTheme.emit_ui_sfx("ui_toggle")
	if push_to_bus:
		_apply_driver_assists_to_bus()
	else:
		_modal.call("commit_settings_change")

func _on_livery_selected(idx: int) -> void:
	if _is_updating():
		return
	GameTheme.emit_ui_sfx("ui_click")
	match idx:
		0:
			apply_livery_path(GameConstants.DEFAULT_LIVERY_PATH)
		1:
			apply_livery_path(GameConstants.TEMPLATE_LIVERY_PATH)
		2:
			var skins: Array[String] = _LiveryValidatorScript.scan_user_liveries()
			if skins.is_empty():
				_livery_error_msg = _loc("hud_livery_none")
				if _lbl_livery_status != null:
					_lbl_livery_status.add_theme_color_override("font_color", GameTheme.COL_TEXT_DANGER)
					_lbl_livery_status.text = _livery_error_msg
				return
			var chosen: String = skins[_user_livery_cursor % skins.size()]
			_user_livery_cursor = (_user_livery_cursor + 1) % skins.size()
			apply_livery_path(chosen)
