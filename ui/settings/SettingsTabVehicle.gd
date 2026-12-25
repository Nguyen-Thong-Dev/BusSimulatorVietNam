extends RefCounted

# SettingsModal Tab 1: Scrollable Coach Specs, Realism Presets, Units, Dynamic Load,
# Driver Assists & Livery (SpecsLoadTab -- v0.1.22).
# Touch-scrollable vertical ScrollContainer with 100% data-driven bus specs/presets,
# Realism/Basic/Custom preset + 3 rule ToggleSwitches, km/h vs mph selector,
# 5 Driver Assist ToggleSwitches (preserving _btn_esc), and LiveryPngValidator guard.

const _LiveryValidatorScript := preload("res://ui/settings/LiveryPngValidator.gd")

const PASSENGER_PRESETS: Array[int] = [0, 15, 28, 45]
const LUGGAGE_PRESETS: Array[float] = [0.0, 420.0, 900.0]
const FUEL_PRESETS: Array[float] = [0.25, 0.50, 0.85, 1.0]
const REALISM_PRESETS: Array[String] = ["realistic", "basic", "custom"]
const LABEL_W: float = 162.0

var _modal: Node = null
var _spec_panel: PanelContainer = null
var _lbl_spec_line1: Label = null
var _lbl_spec_line2: Label = null
var _lbl_spec_mass: Label = null
var _lbl_realism_row: Label = null
var _realism_btns: Array[Button] = []
var _lbl_rules_row: Label = null
var _btn_rule_fuel: Button = null
var _btn_rule_air: Button = null
var _btn_rule_fines: Button = null
var _lbl_speed_unit_row: Label = null
var _speed_unit_btns: Array[Button] = []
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
var _active_pax_presets: Array[int] = [0, 15, 28, 45]
var _active_lug_presets: Array[float] = [0.0, 420.0, 900.0]
var _active_max_pax: int = 45
var _active_max_lug_kg: float = 900.0
var _user_livery_cursor: int = 0
var _livery_error_msg: String = ""

func build(modal: Node, parent: Control) -> Control:
	_modal = modal
	var scroll: ScrollContainer = ScrollContainer.new()
	scroll.name = "SpecsLoadTab"
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	scroll.vertical_scroll_mode = ScrollContainer.SCROLL_MODE_AUTO
	scroll.follow_focus = true
	scroll.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	parent.add_child(scroll)

	var margin: MarginContainer = MarginContainer.new()
	margin.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	for kv: Array in [["margin_right", 10], ["margin_top", 4], ["margin_bottom", 6]]:
		margin.add_theme_constant_override(kv[0], kv[1])
	scroll.add_child(margin)

	var box: VBoxContainer = VBoxContainer.new()
	box.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	box.add_theme_constant_override("separation", 8)
	margin.add_child(box)

	# Dynamic inset coach specs summary card
	_spec_panel = PanelContainer.new()
	_spec_panel.add_theme_stylebox_override("panel", _modal.call("get_style", "spec_box") as StyleBox)
	box.add_child(_spec_panel)
	var spec_v: VBoxContainer = VBoxContainer.new()
	spec_v.add_theme_constant_override("separation", 2)
	_spec_panel.add_child(spec_v)
	_lbl_spec_line1 = _make_spec_label(spec_v, 15, GameTheme.COL_TEXT_AMBER, true, true)
	_lbl_spec_line2 = _make_spec_label(spec_v, 13, GameTheme.COL_TEXT_MUTED, false, false)
	_lbl_spec_mass = _make_spec_label(spec_v, 14, GameTheme.COL_TEXT_PRIMARY, false, true)

	var r_real: Dictionary = _modal.call("add_segmented_row", box, 3, _on_realism_preset_selected, 48.0, LABEL_W, 15, true)
	_lbl_realism_row = r_real["label"] as Label; _realism_btns = r_real["buttons"] as Array[Button]
	var rules_strip: Dictionary = _add_two_row_strip(box)
	_lbl_rules_row = rules_strip["label"] as Label
	_btn_rule_fuel = _add_switch(rules_strip["top"] as Control, "", 44.0, 15, _on_toggle_realism_rule.bind("realism_fuel_burn"))
	_btn_rule_air = _add_switch(rules_strip["top"] as Control, "", 44.0, 15, _on_toggle_realism_rule.bind("realism_air_brake_overheat"))
	_btn_rule_fines = _add_switch(rules_strip["bot"] as Control, "", 44.0, 15, _on_toggle_realism_rule.bind("realism_traffic_fines"))
	var rules_spacer: Control = Control.new(); rules_spacer.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	(rules_strip["bot"] as Control).add_child(rules_spacer)
	var r_unit: Dictionary = _modal.call("add_segmented_row", box, 2, _on_speed_unit_selected, 48.0, LABEL_W, 16, true)
	_lbl_speed_unit_row = r_unit["label"] as Label; _speed_unit_btns = r_unit["buttons"] as Array[Button]
	var pax_row: HBoxContainer = HBoxContainer.new(); pax_row.add_theme_constant_override("separation", 6); box.add_child(pax_row)
	_lbl_pax_row = _make_row_label(pax_row, LABEL_W)
	for pi: int in range(4):
		var pb: Button = _modal.call("create_segment_button", str(_active_pax_presets[pi]), 46.0, 48.0, 16, true) as Button
		pb.pressed.connect(_on_pax_preset_selected.bind(pi)); pax_row.add_child(pb); _pax_btns.append(pb)
	for step_val: int in [-5, 5]:
		var sb: Button = _modal.call("create_segment_button", "%+d" % step_val, 50.0, 48.0, 15, true) as Button
		sb.size_flags_horizontal = Control.SIZE_FILL; sb.pressed.connect(_on_pax_step.bind(step_val)); pax_row.add_child(sb)
	_lbl_pax_val = _make_row_label(pax_row, 64.0); _lbl_pax_val.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	GameTheme.style_label(_lbl_pax_val, 16, GameTheme.COL_TEXT_AMBER, true, true)
	var r_lug: Dictionary = _modal.call("add_segmented_row", box, 3, _on_luggage_selected, 48.0, LABEL_W, 16, true)
	_lbl_luggage_row = r_lug["label"] as Label; _luggage_btns = r_lug["buttons"] as Array[Button]
	var r_fuel: Dictionary = _modal.call("add_segmented_row", box, 4, _on_fuel_selected, 48.0, LABEL_W, 16, true)
	_lbl_fuel_row = r_fuel["label"] as Label; _fuel_btns = r_fuel["buttons"] as Array[Button]
	for fi: int in range(mini(_fuel_btns.size(), FUEL_PRESETS.size())):
		_fuel_btns[fi].text = "%d%%" % int(round(FUEL_PRESETS[fi] * 100.0))
	var ast_strip: Dictionary = _add_two_row_strip(box)
	_lbl_assists_row = ast_strip["label"] as Label
	_btn_abs = _add_switch(ast_strip["top"] as Control, "ABS", 46.0, 15, _on_toggle_assist.bind("abs_enabled", "ABS", true))
	_btn_tcs = _add_switch(ast_strip["top"] as Control, "TCS", 46.0, 15, _on_toggle_assist.bind("tcs_enabled", "TCS", true))
	_btn_esc = _add_switch(ast_strip["top"] as Control, "ESC", 46.0, 15, _on_toggle_assist.bind("esc_enabled", "ESC", true))
	_btn_hill = _add_switch(ast_strip["bot"] as Control, "", 46.0, 15, _on_toggle_assist.bind("hill_assist_enabled", "set_assist_hill", true))
	_btn_auto_kneel = _add_switch(ast_strip["bot"] as Control, "", 46.0, 15, _on_toggle_assist.bind("auto_kneel_on_door", "set_assist_kneel", false))
	var r_liv: Dictionary = _modal.call("add_segmented_row", box, 3, _on_livery_selected, 48.0, LABEL_W, 16, true)
	_lbl_livery_row = r_liv["label"] as Label; _livery_btns = r_liv["buttons"] as Array[Button]
	_lbl_livery_status = _make_spec_label(box, 13, GameTheme.COL_TEXT_MUTED, false, false)
	return scroll

func get_esc_button() -> Button: return _btn_esc
func clear_livery_error() -> void: _livery_error_msg = ""
func on_bus_specs_updated(_specs: Dictionary) -> void: refresh_specs_and_load_ui()
func on_bus_load_changed(_pax: int, _lug: float, _fuel: float, _mass: float) -> void: refresh_specs_and_load_ui()
func on_bus_livery_changed(livery_path: String) -> void: _livery_error_msg = ""; sync_livery_selection_ui(livery_path)

func apply_translations() -> void:
	if _modal == null: return
	for pair: Array in [
		[_lbl_realism_row, "set_realism_preset"], [_lbl_rules_row, "set_realism_rules"],
		[_lbl_speed_unit_row, "set_speed_unit"], [_lbl_pax_row, "set_passengers"],
		[_lbl_luggage_row, "set_luggage"], [_lbl_fuel_row, "set_fuel"],
		[_lbl_assists_row, "set_assists"], [_lbl_livery_row, "set_livery"],
	]:
		if pair[0] != null: (pair[0] as Label).text = _loc(str(pair[1]))
	if _realism_btns.size() == 3:
		_realism_btns[0].text = _loc("set_realism_real"); _realism_btns[1].text = _loc("set_realism_basic"); _realism_btns[2].text = _loc("set_realism_custom")
	if _speed_unit_btns.size() == 2:
		_speed_unit_btns[0].text = _loc("unit_kmh"); _speed_unit_btns[1].text = _loc("unit_mph")
	if _livery_btns.size() == 3:
		_livery_btns[0].text = _loc("garage_livery_default"); _livery_btns[1].text = _loc("garage_livery_template"); _livery_btns[2].text = _loc("garage_livery_user")
	for swp: Array in [
		[_btn_rule_fuel, "set_rule_fuel"], [_btn_rule_air, "set_rule_air"],
		[_btn_rule_fines, "set_rule_fines"], [_btn_hill, "set_assist_hill"], [_btn_auto_kneel, "set_assist_kneel"],
	]:
		var sw: Button = swp[0] as Button
		if sw != null and sw.has_method("set_caption"): sw.call("set_caption", _loc(str(swp[1])))

func sync_from_profile() -> void:
	if _modal == null: return
	if ProfileState != null:
		_sync_realism_ui()
		_modal.call("set_active_index", _speed_unit_btns, 1 if ProfileState.speed_unit == "mph" else 0, true)
		_modal.call("set_active_index", _fuel_btns, _nearest_float_idx(FUEL_PRESETS, ProfileState.get_bus_fuel_ratio()), true)
		_modal.call("set_toggle_visual", _btn_abs, "ABS", ProfileState.abs_enabled, true)
		_modal.call("set_toggle_visual", _btn_tcs, "TCS", ProfileState.tcs_enabled, true)
		_modal.call("set_toggle_visual", _btn_esc, "ESC", _get_profile_esc_enabled(), true)
		_modal.call("set_toggle_visual", _btn_hill, _loc("set_assist_hill"), ProfileState.hill_assist_enabled, true)
		_modal.call("set_toggle_visual", _btn_auto_kneel, _loc("set_assist_kneel"), ProfileState.auto_kneel_on_door, true)
		sync_livery_selection_ui(ProfileState.active_livery_path)
	refresh_specs_and_load_ui()

func refresh_specs_and_load_ui() -> void:
	if _modal == null: return
	var s: Dictionary = _resolve_active_bus_specs()
	_active_max_pax = maxi(int(s["max_pax"]), 1)
	_active_max_lug_kg = maxf(float(s["max_lug_kg"]), 0.0)
	_active_pax_presets = [0, int(round(float(_active_max_pax) * 0.33)), int(round(float(_active_max_pax) * 0.62)), _active_max_pax]
	_active_lug_presets = [0.0, round(_active_max_lug_kg * 0.47 / 10.0) * 10.0, _active_max_lug_kg]
	for pi: int in range(mini(_pax_btns.size(), _active_pax_presets.size())):
		_pax_btns[pi].text = str(_active_pax_presets[pi])
	for li: int in range(mini(_luggage_btns.size(), _active_lug_presets.size())):
		_luggage_btns[li].text = "%d kg" % int(round(_active_lug_presets[li]))

	var pax: int = clampi(ProfileState.passenger_count if ProfileState != null else _active_pax_presets[2], 0, _active_max_pax)
	var lug_kg: float = clampf(ProfileState.luggage_mass_kg if ProfileState != null else _active_lug_presets[1], 0.0, _active_max_lug_kg)
	var fuel_r: float = ProfileState.get_bus_fuel_ratio() if ProfileState != null else 0.85
	_modal.call("set_active_index", _pax_btns, _active_pax_presets.find(pax), true)
	_modal.call("set_active_index", _luggage_btns, _nearest_float_idx(_active_lug_presets, lug_kg), true)
	_modal.call("set_active_index", _fuel_btns, _nearest_float_idx(FUEL_PRESETS, fuel_r), true)

	var curb_kg: float = float(s["curb"]); var gvw_cap_kg: float = float(s["gvw"])
	var fuel_l: float = float(s["fuel_cap"]) * fuel_r
	var payload_kg: float = float(pax) * float(s["pax_mass_kg"]) + lug_kg + fuel_l * float(s["fuel_density"])
	if _lbl_spec_line1 != null:
		_lbl_spec_line1.text = "%s | %d HP / %d Nm | %.1f-%.1ft" % [str(s["name"]), int(s["hp"]), int(s["nm"]), curb_kg / 1000.0, gvw_cap_kg / 1000.0]
	if _lbl_spec_line2 != null:
		_lbl_spec_line2.text = _format_spec_line2(s)
	if _lbl_spec_mass != null:
		var mass_fmt: String = (
			"Live Weight: Curb %.0f kg + Load %.0f kg = %.0f kg / %.0f kg (%.0f L)"
			if _is_english() else "Tổng tải trọng: Tự trọng %.0f kg + Tải %.0f kg = %.0f kg / %.0f kg (%.0f L)"
		)
		_lbl_spec_mass.text = mass_fmt % [curb_kg, payload_kg, curb_kg + payload_kg, gvw_cap_kg, fuel_l]
	if _lbl_pax_val != null:
		_lbl_pax_val.text = "%d/%d" % [pax, _active_max_pax]

func sync_livery_selection_ui(path: String) -> void:
	if _modal == null: return
	var p: String = path.strip_edges()
	var can_msg: bool = _lbl_livery_status != null and _livery_error_msg.is_empty()
	if can_msg: _lbl_livery_status.add_theme_color_override("font_color", GameTheme.COL_TEXT_MUTED)
	if p == GameConstants.TEMPLATE_LIVERY_PATH:
		_modal.call("set_active_index", _livery_btns, 1, true)
		if can_msg: _lbl_livery_status.text = _loc("hud_livery_tpl_lbl")
	elif p.begins_with(GameConstants.LIVERY_USER_DIR):
		_modal.call("set_active_index", _livery_btns, 2, true)
		if can_msg: _lbl_livery_status.text = Localization.tf("hud_livery_custom_fmt", [p.get_file()]) if Localization != null else p.get_file()
	else:
		_modal.call("set_active_index", _livery_btns, 0, true)
		if can_msg: _lbl_livery_status.text = _loc("hud_livery_default_lbl")

func apply_livery_path(livery_path: String) -> void:
	if _modal == null: return
	_livery_error_msg = ""
	var clean: String = livery_path.strip_edges().replace("\\", "/")
	var bus_ref: Node = _modal.get("_bus_ref") as Node
	var applied: bool = (
		bool(bus_ref.call("apply_custom_livery", clean))
		if (bus_ref != null and is_instance_valid(bus_ref) and bus_ref.has_method("apply_custom_livery"))
		else _LiveryValidatorScript.validate_livery_path(clean)
	)
	if applied and ProfileState != null:
		ProfileState.active_livery_path = clean
		sync_livery_selection_ui(clean)
		_modal.call("commit_settings_change")
	elif not applied:
		_livery_error_msg = _LiveryValidatorScript.format_invalid_error(clean, _is_english())
		if _lbl_livery_status != null:
			_lbl_livery_status.add_theme_color_override("font_color", GameTheme.COL_TEXT_DANGER)
			_lbl_livery_status.text = _livery_error_msg
		if ProfileState != null: sync_livery_selection_ui(ProfileState.active_livery_path)

func cleanup() -> void:
	if _spec_panel != null and is_instance_valid(_spec_panel):
		_spec_panel.remove_theme_stylebox_override("panel")
	_spec_panel = null
	for arr: Array in [_realism_btns, _speed_unit_btns, _pax_btns, _luggage_btns, _fuel_btns, _livery_btns, _active_pax_presets, _active_lug_presets]:
		arr.clear()
	_btn_rule_fuel = null; _btn_rule_air = null; _btn_rule_fines = null
	_btn_abs = null; _btn_tcs = null; _btn_esc = null; _btn_hill = null; _btn_auto_kneel = null
	_lbl_spec_line1 = null; _lbl_spec_line2 = null; _lbl_spec_mass = null
	_lbl_realism_row = null; _lbl_rules_row = null; _lbl_speed_unit_row = null
	_lbl_pax_row = null; _lbl_pax_val = null; _lbl_luggage_row = null
	_lbl_fuel_row = null; _lbl_assists_row = null; _lbl_livery_row = null; _lbl_livery_status = null
	_modal = null

func _make_spec_label(parent: Control, font_sz: int, col: Color, use_disp: bool, bold: bool) -> Label:
	var lbl: Label = Label.new()
	lbl.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	GameTheme.style_label(lbl, font_sz, col, use_disp, bold); parent.add_child(lbl); return lbl

func _make_row_label(parent: Control, width: float) -> Label:
	var lbl: Label = Label.new()
	lbl.custom_minimum_size = Vector2(width, 0.0); lbl.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	GameTheme.style_label(lbl, 16, GameTheme.COL_TEXT_PRIMARY, false, true); parent.add_child(lbl); return lbl

func _add_two_row_strip(parent: Control) -> Dictionary:
	var row: HBoxContainer = HBoxContainer.new(); row.add_theme_constant_override("separation", 10); parent.add_child(row)
	var lbl: Label = _make_row_label(row, LABEL_W)
	var col_v: VBoxContainer = VBoxContainer.new()
	col_v.size_flags_horizontal = Control.SIZE_EXPAND_FILL; col_v.add_theme_constant_override("separation", 4); row.add_child(col_v)
	var top: HBoxContainer = HBoxContainer.new(); var bot: HBoxContainer = HBoxContainer.new()
	for hb: HBoxContainer in [top, bot]:
		hb.size_flags_horizontal = Control.SIZE_EXPAND_FILL; hb.add_theme_constant_override("separation", 14); col_v.add_child(hb)
	return {"label": lbl, "top": top, "bot": bot}

func _add_switch(parent: Control, caption: String, min_h: float, font_sz: int, cb: Callable) -> Button:
	var sw: Button = _modal.call("create_toggle_switch", caption, min_h, font_sz, cb, 128.0) as Button
	sw.size_flags_horizontal = Control.SIZE_EXPAND_FILL; parent.add_child(sw); return sw

func _resolve_active_bus_specs() -> Dictionary:
	var s: Dictionary = {
		"name": "Coach", "hp": 375, "nm": 1800, "curb": 12800.0, "gvw": 17200.0, "fuel_cap": 380.0,
		"max_pax": PASSENGER_PRESETS[PASSENGER_PRESETS.size() - 1], "max_lug_kg": LUGGAGE_PRESETS[LUGGAGE_PRESETS.size() - 1],
		"pax_mass_kg": GameConstants.PASSENGER_AVG_MASS_KG, "fuel_density": GameConstants.DIESEL_DENSITY_KG_PER_L,
		"length_m": 0.0, "width_m": 0.0, "height_m": 0.0,
		"tire_spec": "", "drive_layout": "", "gearbox_model": "", "suspension_name": "",
	}
	var active_id: String = ProfileState.active_bus_id.strip_edges() if ProfileState != null else ""
	var catalog_matches_active: bool = false
	if DataCatalog != null:
		var catalog_bus: Dictionary = DataCatalog.get_bus_by_id(active_id) if not active_id.is_empty() else {}
		catalog_matches_active = not catalog_bus.is_empty()
		if catalog_bus.is_empty(): catalog_bus = DataCatalog.get_default_bus()
		if not catalog_bus.is_empty(): _merge_spec_dict(s, catalog_bus)
	var bus_ref: Node = _modal.get("_bus_ref") as Node if _modal != null else null
	if bus_ref != null and is_instance_valid(bus_ref) and bus_ref.has_method("get_specs_summary"):
		var sv: Variant = bus_ref.call("get_specs_summary")
		if sv is Dictionary and not (sv as Dictionary).is_empty():
			var sv_d: Dictionary = sv as Dictionary
			var sv_id: String = str(sv_d.get("bus_id", "")).strip_edges()
			if (not catalog_matches_active) or sv_id.is_empty() or sv_id == active_id or active_id == GameConstants.DEFAULT_PRIMARY_BUS_ID:
				_merge_spec_dict(s, sv_d)
	return s

func _pick_str(target: Dictionary, dst: String, src: Dictionary, keys: Array[String]) -> void:
	for k: String in keys:
		if src.has(k):
			var v: String = str(src[k]).strip_edges()
			if not v.is_empty(): target[dst] = v; return

func _merge_mass_dict(target: Dictionary, src: Dictionary) -> void:
	if src.has("curb_mass_kg"): target["curb"] = float(src["curb_mass_kg"])
	if src.has("max_gvw_kg") or src.has("gvw_max_kg"): target["gvw"] = float(src.get("max_gvw_kg", src.get("gvw_max_kg", target["gvw"])))
	if src.has("fuel_capacity_l") or src.has("fuel_capacity_liters"): target["fuel_cap"] = float(src.get("fuel_capacity_l", src.get("fuel_capacity_liters", target["fuel_cap"])))
	if src.has("max_passengers"): target["max_pax"] = maxi(int(src["max_passengers"]), 1)
	if src.has("max_luggage_kg"): target["max_lug_kg"] = maxf(float(src["max_luggage_kg"]), 0.0)
	if src.has("passenger_mass_kg"): target["pax_mass_kg"] = maxf(float(src["passenger_mass_kg"]), 30.0)
	if src.has("fuel_density_kg_l"): target["fuel_density"] = maxf(float(src["fuel_density_kg_l"]), 0.5)

func _merge_spec_dict(target: Dictionary, src: Dictionary) -> void:
	_pick_str(target, "name", src, ["bus_name", "display_name", "name"])
	if src.get("dimensions") is Dictionary:
		var dd: Dictionary = src["dimensions"] as Dictionary
		target["length_m"] = float(dd.get("length", target["length_m"]))
		target["width_m"] = float(dd.get("width", target["width_m"]))
		target["height_m"] = float(dd.get("height", target["height_m"]))
		_pick_str(target, "tire_spec", dd, ["tire_spec"])
	for dk: String in ["length_m", "width_m", "height_m"]:
		if src.has(dk): target[dk] = float(src[dk])
	_pick_str(target, "tire_spec", src, ["tire_spec"])
	if src.get("drivetrain") is Dictionary:
		var drd: Dictionary = src["drivetrain"] as Dictionary
		_pick_str(target, "drive_layout", drd, ["layout"]); _pick_str(target, "gearbox_model", drd, ["gearbox_model"])
	_pick_str(target, "drive_layout", src, ["drive_layout", "drivetrain_layout"])
	_pick_str(target, "gearbox_model", src, ["gearbox_model"])
	if src.get("suspension") is Dictionary:
		_pick_str(target, "suspension_name", src["suspension"] as Dictionary, ["system_name"])
	_pick_str(target, "suspension_name", src, ["suspension_name", "suspension_system"])
	if src.get("mass_and_load") is Dictionary: _merge_mass_dict(target, src["mass_and_load"] as Dictionary)
	_merge_mass_dict(target, src)
	if src.get("engine") is Dictionary:
		var ed: Dictionary = src["engine"] as Dictionary
		target["hp"] = int(round(float(ed.get("max_power_hp", ed.get("max_hp", target["hp"])))))
		target["nm"] = int(round(float(ed.get("max_torque_nm", target["nm"]))))
	if src.has("max_power_hp"): target["hp"] = int(round(float(src["max_power_hp"])))
	if src.has("max_torque_nm"): target["nm"] = int(round(float(src["max_torque_nm"])))

func _format_spec_line2(s: Dictionary) -> String:
	var parts: Array[String] = []
	var drv_seg: String = ("%s %s" % [str(s["drive_layout"]), str(s["gearbox_model"])]).strip_edges()
	if not drv_seg.is_empty(): parts.append(drv_seg)
	var sus_str: String = str(s["suspension_name"]).strip_edges()
	if not sus_str.is_empty(): parts.append(sus_str)
	if float(s["length_m"]) > 0.0 and float(s["width_m"]) > 0.0 and float(s["height_m"]) > 0.0:
		parts.append("%.2fx%.2fx%.2fm" % [float(s["length_m"]), float(s["width_m"]), float(s["height_m"])])
	var tire_str: String = str(s["tire_spec"]).strip_edges()
	if not tire_str.is_empty(): parts.append(tire_str)
	return " | ".join(parts)

func _sync_realism_ui() -> void:
	if _modal == null or ProfileState == null: return
	var p_idx: int = REALISM_PRESETS.find(ProfileState.simulation_realism.strip_edges().to_lower())
	_modal.call("set_active_index", _realism_btns, p_idx if p_idx >= 0 else 0, true)
	_modal.call("set_toggle_visual", _btn_rule_fuel, _loc("set_rule_fuel"), ProfileState.realism_fuel_burn, true)
	_modal.call("set_toggle_visual", _btn_rule_air, _loc("set_rule_air"), ProfileState.realism_air_brake_overheat, true)
	_modal.call("set_toggle_visual", _btn_rule_fines, _loc("set_rule_fines"), ProfileState.realism_traffic_fines, true)

func _resolve_active_default_livery_path() -> String:
	if DataCatalog != null and ProfileState != null:
		var bus_d: Dictionary = DataCatalog.get_bus_by_id(ProfileState.active_bus_id)
		if bus_d.is_empty(): bus_d = DataCatalog.get_default_bus()
		var p: String = str(bus_d.get("default_livery_path", "")).strip_edges()
		if not p.is_empty(): return p
	return GameConstants.DEFAULT_LIVERY_PATH

func _loc(key: String) -> String: return Localization.t(key) if Localization != null else key
func _is_english() -> bool: return Localization != null and Localization.get_language() == Localization.LANG_EN
func _is_updating() -> bool: return _modal == null or bool(_modal.get("_updating_ui"))

func _nearest_float_idx(arr: Array[float], value: float) -> int:
	var best_i: int = 0; var best_d: float = 999999.0
	for i: int in range(arr.size()):
		var d: float = absf(arr[i] - value)
		if d < best_d: best_d = d; best_i = i
	return best_i

func _get_profile_esc_enabled() -> bool:
	if ProfileState == null: return true
	var raw_esc: Variant = ProfileState.get("esc_enabled")
	return true if raw_esc == null else bool(raw_esc)

func _apply_live_load_to_bus() -> void:
	if ProfileState == null or _modal == null: return
	var bus_ref: Node = _modal.get("_bus_ref") as Node
	if bus_ref != null and is_instance_valid(bus_ref) and bus_ref.has_method("set_dynamic_load"):
		bus_ref.call("set_dynamic_load", ProfileState.passenger_count, ProfileState.luggage_mass_kg, ProfileState.get_bus_fuel_ratio())
	refresh_specs_and_load_ui(); _modal.call("commit_settings_change")

func _call_set_driver_assists(target: Object, abs_on: bool, tcs_on: bool, hill_on: bool, esc_on: bool) -> void:
	if target == null or not target.has_method("set_driver_assists"): return
	var supports_esc: bool = false
	for m: Dictionary in target.get_method_list():
		if str(m.get("name", "")) == "set_driver_assists":
			supports_esc = (m.get("args", []) is Array and (m.get("args", []) as Array).size() >= 4); break
	if supports_esc: target.call("set_driver_assists", abs_on, tcs_on, hill_on, esc_on)
	else: target.call("set_driver_assists", abs_on, tcs_on, hill_on)

func _apply_driver_assists_to_bus() -> void:
	if ProfileState == null or _modal == null: return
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

func _on_realism_preset_selected(idx: int) -> void:
	if _is_updating() or ProfileState == null: return
	ProfileState.apply_realism_preset(REALISM_PRESETS[clampi(idx, 0, REALISM_PRESETS.size() - 1)])
	_sync_realism_ui(); GameTheme.emit_ui_sfx("ui_toggle"); _modal.call("commit_settings_change")

func _on_toggle_realism_rule(prop_name: String) -> void:
	if _is_updating() or ProfileState == null: return
	ProfileState.set(prop_name, not bool(ProfileState.get(prop_name)))
	ProfileState.sync_realism_preset_from_flags()
	_sync_realism_ui(); GameTheme.emit_ui_sfx("ui_toggle"); _modal.call("commit_settings_change")

func _on_speed_unit_selected(idx: int) -> void:
	if _is_updating() or ProfileState == null: return
	var is_mph: bool = (idx == 1)
	ProfileState.speed_unit = "mph" if is_mph else "kmh"
	_modal.call("set_active_index", _speed_unit_btns, 1 if is_mph else 0, true)
	GameTheme.emit_ui_sfx("ui_toggle"); _modal.call("commit_settings_change")

func _on_pax_preset_selected(idx: int) -> void:
	if _is_updating() or ProfileState == null or _active_pax_presets.is_empty(): return
	var ci: int = clampi(idx, 0, _active_pax_presets.size() - 1)
	ProfileState.passenger_count = _active_pax_presets[ci]; _modal.call("set_active_index", _pax_btns, ci, true); GameTheme.emit_ui_sfx("ui_click"); _apply_live_load_to_bus()

func _on_pax_step(delta_pax: int) -> void:
	if _is_updating() or ProfileState == null: return
	ProfileState.passenger_count = clampi(clampi(ProfileState.passenger_count, 0, _active_max_pax) + delta_pax, 0, _active_max_pax)
	_modal.call("set_active_index", _pax_btns, _active_pax_presets.find(ProfileState.passenger_count), true); GameTheme.emit_ui_sfx("ui_click"); _apply_live_load_to_bus()

func _on_luggage_selected(idx: int) -> void:
	if _is_updating() or ProfileState == null or _active_lug_presets.is_empty(): return
	var ci: int = clampi(idx, 0, _active_lug_presets.size() - 1)
	ProfileState.luggage_mass_kg = _active_lug_presets[ci]; _modal.call("set_active_index", _luggage_btns, ci, true); GameTheme.emit_ui_sfx("ui_click"); _apply_live_load_to_bus()

func _on_fuel_selected(idx: int) -> void:
	if _is_updating() or ProfileState == null: return
	var ci: int = clampi(idx, 0, FUEL_PRESETS.size() - 1)
	ProfileState.set_bus_fuel_ratio(FUEL_PRESETS[ci]); _modal.call("set_active_index", _fuel_btns, ci, true); GameTheme.emit_ui_sfx("ui_click"); _apply_live_load_to_bus()

func _on_toggle_assist(prop_name: String, label_or_key: String, push_to_bus: bool) -> void:
	if _is_updating() or ProfileState == null: return
	var cur_val: bool = _get_profile_esc_enabled() if prop_name == "esc_enabled" else bool(ProfileState.get(prop_name))
	var next_val: bool = not cur_val
	ProfileState.set(prop_name, next_val)
	var btn_map: Dictionary = {
		"abs_enabled": _btn_abs, "tcs_enabled": _btn_tcs, "esc_enabled": _btn_esc,
		"hill_assist_enabled": _btn_hill, "auto_kneel_on_door": _btn_auto_kneel,
	}
	var base_txt: String = _loc(label_or_key) if label_or_key.begins_with("set_") else label_or_key
	_modal.call("set_toggle_visual", btn_map.get(prop_name) as Button, base_txt, next_val, true)
	GameTheme.emit_ui_sfx("ui_toggle")
	if push_to_bus: _apply_driver_assists_to_bus()
	else: _modal.call("commit_settings_change")

func _on_livery_selected(idx: int) -> void:
	if _is_updating(): return
	GameTheme.emit_ui_sfx("ui_click")
	match idx:
		0: apply_livery_path(_resolve_active_default_livery_path())
		1: apply_livery_path(GameConstants.TEMPLATE_LIVERY_PATH)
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
