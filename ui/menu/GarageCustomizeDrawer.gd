extends RefCounted

# Live 3D Garage Customization Side Drawer & Safe Pre-Decode Custom PNG Livery Loader
# Submodule of scenes/MainMenu.gd (ADR-0007 Thin Facade Refactor).
# Handles default/UV-template/user://liveries/*.png validation (<= 2048x2048, <= 16 MB pre-decode),
# live 3D door/6-luggage/lights/hazard inspection, payload presets, DataCatalog fleet switching & Drive Now.

const _TopBarScript := preload("res://ui/menu/MenuTopBar.gd")

const MAX_CUSTOM_LIVERY_BYTES: int = 16777216
const MAX_CUSTOM_LIVERY_DIM: int = 2048
const PASSENGER_PRESETS: Array[int] = [0, 15, 28, 45]
const LUGGAGE_PRESETS: Array[float] = [0.0, 420.0, 900.0]
const FUEL_PRESETS: Array[float] = [0.25, 0.50, 0.85, 1.0]

var _btn_back: Button = null
var _drawer: PanelContainer = null
var _lbl_title: Label = null
var _fleet_row: HBoxContainer = null
var _lbl_fleet_name: Label = null
var _lbl_sec_livery: Label = null
var _lbl_sec_inspect: Label = null
var _lbl_sec_load: Label = null
var _lbl_livery_status: Label = null
var _lbl_mass_status: Label = null
var _livery_btns: Array[Button] = []
var _btn_door: Button = null
var _btn_luggage: Button = null
var _btn_lights: Button = null
var _btn_hazard: Button = null
var _btn_reset_angle: Button = null
var _lbl_pax: Label = null
var _lbl_lug: Label = null
var _lbl_fuel: Label = null
var _pax_btns: Array[Button] = []
var _lug_btns: Array[Button] = []
var _fuel_btns: Array[Button] = []
var _btn_drive: Button = null

var _custom_livery_tex: ImageTexture = null
var _user_livery_cursor: int = 0
var _styles: Dictionary = {}
var _callbacks: Dictionary = {}
var _buttons: Array[Button] = []
var _panels: Array[PanelContainer] = []


func build(chrome_root: Control, styles: Dictionary, callbacks: Dictionary) -> void:
	_styles = styles
	_callbacks = callbacks
	var sb_drawer: StyleBoxFlat = styles.get("drawer", null) as StyleBoxFlat
	var sb_steel: StyleBoxFlat = styles.get("btn_steel", null) as StyleBoxFlat
	var sb_steel_h: StyleBoxFlat = styles.get("btn_steel_hover", null) as StyleBoxFlat
	var sb_amber: StyleBoxFlat = styles.get("btn_amber", null) as StyleBoxFlat
	var sb_amber_h: StyleBoxFlat = styles.get("btn_amber_hover", null) as StyleBoxFlat
	var sb_free: StyleBoxFlat = styles.get("btn_free", null) as StyleBoxFlat
	var sb_free_h: StyleBoxFlat = styles.get("btn_free_hover", null) as StyleBoxFlat

	_btn_back = _TopBarScript.make_text_button("< Quay Lại", sb_amber, sb_amber_h, Vector2(118.0, 36.0), 13, true, _buttons)
	_btn_back.name = "GarageBackButton"
	_btn_back.visible = false
	_btn_back.pressed.connect(_invoke_cb.bind("exit_garage"))
	chrome_root.add_child(_btn_back)

	_drawer = PanelContainer.new()
	_drawer.name = "GarageDrawer"
	_drawer.visible = false
	if sb_drawer != null:
		_drawer.add_theme_stylebox_override("panel", sb_drawer)
	_panels.append(_drawer)
	chrome_root.add_child(_drawer)

	var dv: VBoxContainer = VBoxContainer.new()
	dv.add_theme_constant_override("separation", 6)
	_drawer.add_child(dv)

	_lbl_title = Label.new()
	_lbl_title.text = "GARA BẢO DƯỠNG & TÙY BIẾN"
	GameTheme.style_label(_lbl_title, 13, GameTheme.COL_TEXT_AMBER, true, true)
	dv.add_child(_lbl_title)

	var sep1: ColorRect = ColorRect.new()
	sep1.custom_minimum_size = Vector2(0.0, 2.0)
	sep1.color = GameTheme.COL_AMBER
	dv.add_child(sep1)

	# Data-Driven Fleet Selector (visible automatically when DataCatalog registers > 1 bus)
	_fleet_row = HBoxContainer.new()
	_fleet_row.name = "GarageFleetRow"
	_fleet_row.add_theme_constant_override("separation", 5)
	_fleet_row.visible = false
	dv.add_child(_fleet_row)

	var btn_prev_bus: Button = _TopBarScript.make_text_button("<", sb_steel, sb_steel_h, Vector2(28.0, 26.0), 11, true, _buttons)
	btn_prev_bus.pressed.connect(_on_cycle_bus.bind(-1))
	_fleet_row.add_child(btn_prev_bus)

	_lbl_fleet_name = Label.new()
	_lbl_fleet_name.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_lbl_fleet_name.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_lbl_fleet_name.clip_text = true
	GameTheme.style_label(_lbl_fleet_name, 11, GameTheme.COL_TEXT_PRIMARY, true, true)
	_fleet_row.add_child(_lbl_fleet_name)

	var btn_next_bus: Button = _TopBarScript.make_text_button(">", sb_steel, sb_steel_h, Vector2(28.0, 26.0), 11, true, _buttons)
	btn_next_bus.pressed.connect(_on_cycle_bus.bind(1))
	_fleet_row.add_child(btn_next_bus)

	_lbl_sec_livery = Label.new()
	GameTheme.style_label(_lbl_sec_livery, 11, GameTheme.COL_TEXT_PRIMARY, false, true)
	dv.add_child(_lbl_sec_livery)

	var liv_row: HBoxContainer = HBoxContainer.new()
	liv_row.add_theme_constant_override("separation", 5)
	dv.add_child(liv_row)
	for i: int in range(3):
		var lb: Button = _TopBarScript.make_text_button("", sb_steel, sb_steel_h, Vector2(68.0, 30.0), 11, false, _buttons)
		lb.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		lb.pressed.connect(_on_livery_btn.bind(i))
		liv_row.add_child(lb)
		_livery_btns.append(lb)

	_lbl_livery_status = Label.new()
	GameTheme.style_label(_lbl_livery_status, 10, GameTheme.COL_TEXT_MUTED, false, false)
	_lbl_livery_status.clip_text = true
	dv.add_child(_lbl_livery_status)

	_lbl_sec_inspect = Label.new()
	GameTheme.style_label(_lbl_sec_inspect, 11, GameTheme.COL_TEXT_PRIMARY, false, true)
	dv.add_child(_lbl_sec_inspect)

	var insp_grid: GridContainer = GridContainer.new()
	insp_grid.columns = 2
	insp_grid.add_theme_constant_override("h_separation", 6)
	insp_grid.add_theme_constant_override("v_separation", 5)
	dv.add_child(insp_grid)

	_btn_door = _add_grid_btn(insp_grid, "Cửa Trước", sb_steel, sb_steel_h, "toggle_door")
	_btn_luggage = _add_grid_btn(insp_grid, "6 Cốp Hông", sb_steel, sb_steel_h, "toggle_luggage")
	_btn_lights = _add_grid_btn(insp_grid, "Đèn Chiếu Sáng", sb_steel, sb_steel_h, "toggle_lights")
	_btn_hazard = _add_grid_btn(insp_grid, "Đèn Khẩn Cấp", sb_steel, sb_steel_h, "toggle_hazard")

	_btn_reset_angle = _TopBarScript.make_text_button("Góc Chuẩn", sb_steel, sb_steel_h, Vector2(180.0, 28.0), 11, false, _buttons)
	_btn_reset_angle.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_btn_reset_angle.pressed.connect(_on_inspect_action.bind("reset_angle"))
	dv.add_child(_btn_reset_angle)

	_lbl_sec_load = Label.new()
	GameTheme.style_label(_lbl_sec_load, 11, GameTheme.COL_TEXT_PRIMARY, false, true)
	dv.add_child(_lbl_sec_load)

	_lbl_mass_status = Label.new()
	GameTheme.style_label(_lbl_mass_status, 11, Color(1.0, 0.86, 0.44, 1.0), false, true)
	dv.add_child(_lbl_mass_status)

	var pax_pair: Array = _add_preset_row(dv, "Hành khách", ["0", "15", "28", "45"], "pax")
	_lbl_pax = pax_pair[0] as Label
	_pax_btns = pax_pair[1] as Array[Button]

	var lug_pair: Array = _add_preset_row(dv, "Hành lý", ["0 kg", "420", "900"], "lug")
	_lbl_lug = lug_pair[0] as Label
	_lug_btns = lug_pair[1] as Array[Button]

	var fuel_pair: Array = _add_preset_row(dv, "Nhiên liệu", ["25%", "50%", "85%", "100%"], "fuel")
	_lbl_fuel = fuel_pair[0] as Label
	_fuel_btns = fuel_pair[1] as Array[Button]

	var cta_gap: Control = Control.new()
	cta_gap.custom_minimum_size = Vector2(0.0, 4.0)
	cta_gap.mouse_filter = Control.MOUSE_FILTER_IGNORE
	dv.add_child(cta_gap)

	_btn_drive = _TopBarScript.make_text_button("Lái Thử Ngay", sb_free, sb_free_h, Vector2(220.0, 40.0), 14, true, _buttons)
	_btn_drive.name = "GarageDriveNowButton"
	_btn_drive.pressed.connect(_invoke_cb.bind("drive_now"))
	dv.add_child(_btn_drive)


func set_visible_mode(enabled: bool) -> void:
	if _btn_back != null:
		_btn_back.visible = enabled
	if _drawer != null:
		_drawer.visible = enabled


func apply_layout(vp_sz: Vector2, safe_left: float, safe_right: float, safe_top: float) -> void:
	var top_bar_h: float = _TopBarScript.TOP_BAR_HEIGHT_PX
	if _btn_back != null:
		_btn_back.position = Vector2(safe_left + 14.0, safe_top + top_bar_h + 12.0)
		_btn_back.size = Vector2(118.0, 36.0)
	if _drawer != null:
		var drawer_w: float = 276.0
		_drawer.position = Vector2(vp_sz.x - safe_right - drawer_w - 14.0, safe_top + top_bar_h + 10.0)
		_drawer.size = Vector2(drawer_w, 0.0)


func apply_localized_texts() -> void:
	if _btn_back != null:
		_btn_back.text = "< " + _loc("menu_back")
	for pair: Array in [
		[_lbl_title, "garage_title"], [_lbl_sec_livery, "garage_section_livery"],
		[_lbl_sec_inspect, "garage_section_inspect"], [_lbl_sec_load, "garage_section_load"],
		[_btn_door, "garage_btn_door"], [_btn_luggage, "garage_btn_luggage"],
		[_btn_lights, "garage_btn_lights"], [_btn_hazard, "garage_btn_hazard"],
		[_btn_reset_angle, "garage_btn_reset_angle"], [_lbl_pax, "set_passengers"],
		[_lbl_lug, "set_luggage"], [_lbl_fuel, "set_fuel"], [_btn_drive, "garage_drive_now"],
	]:
		if pair[0] != null:
			(pair[0] as Object).set("text", _loc(str(pair[1])))
	if _livery_btns.size() == 3:
		_livery_btns[0].text = _loc("garage_livery_default")
		_livery_btns[1].text = _loc("garage_livery_template")
		_livery_btns[2].text = _loc("garage_livery_user")


func refresh_ui(bus_spec: Dictionary, load_line: String, door_open: bool, lug_open: bool, lights_on: bool, hazard_on: bool) -> void:
	var all_buses: Array[Dictionary] = DataCatalog.get_all_buses() if DataCatalog != null else []
	if _fleet_row != null:
		_fleet_row.visible = all_buses.size() > 1
	if _lbl_fleet_name != null:
		_lbl_fleet_name.text = str(bus_spec.get("short_name", bus_spec.get("name", "BlueSky 45"))).strip_edges()

	var def_liv: String = _bus_livery(bus_spec, "default_livery_path", GameConstants.DEFAULT_LIVERY_PATH)
	var tpl_liv: String = _bus_livery(bus_spec, "template_livery_path", GameConstants.TEMPLATE_LIVERY_PATH)
	var active_liv: String = ProfileState.active_livery_path if ProfileState != null else def_liv
	var liv_idx: int = 1 if (active_liv == tpl_liv or active_liv == GameConstants.TEMPLATE_LIVERY_PATH) else (2 if active_liv.begins_with(GameConstants.LIVERY_USER_DIR + "/") else 0)
	_TopBarScript.set_segmented_highlight(_livery_btns, liv_idx, _styles)

	if _lbl_livery_status != null:
		_lbl_livery_status.text = _loc("hud_livery_default_lbl") if liv_idx == 0 else (_loc("hud_livery_tpl_lbl") if liv_idx == 1 else _loc_f("hud_livery_custom_fmt", [active_liv.get_file()]))
	if _lbl_mass_status != null:
		_lbl_mass_status.text = load_line

	_set_toggle_highlight(_btn_door, door_open)
	_set_toggle_highlight(_btn_luggage, lug_open)
	_set_toggle_highlight(_btn_lights, lights_on)
	_set_toggle_highlight(_btn_hazard, hazard_on)

	if ProfileState != null:
		_TopBarScript.set_segmented_highlight(_pax_btns, PASSENGER_PRESETS.find(ProfileState.passenger_count), _styles)
		_TopBarScript.set_segmented_highlight(_lug_btns, _nearest_float_idx(LUGGAGE_PRESETS, ProfileState.luggage_mass_kg), _styles)
		_TopBarScript.set_segmented_highlight(_fuel_btns, _nearest_float_idx(FUEL_PRESETS, ProfileState.fuel_fill_ratio), _styles)


func apply_initial_livery(bus_spec: Dictionary, turntable: RefCounted) -> void:
	var def_liv: String = _bus_livery(bus_spec, "default_livery_path", GameConstants.DEFAULT_LIVERY_PATH)
	var init_liv: String = ProfileState.active_livery_path.strip_edges() if (ProfileState != null and not ProfileState.active_livery_path.strip_edges().is_empty()) else def_liv
	if not apply_livery_path(init_liv, bus_spec, turntable):
		apply_livery_path(def_liv, bus_spec, turntable)


func apply_livery_path(livery_path: String, bus_spec: Dictionary, turntable: RefCounted) -> bool:
	if turntable == null:
		return false
	var def_tex: Texture2D = turntable.get("default_livery_tex") as Texture2D
	var tex: Texture2D = resolve_livery_texture(livery_path, bus_spec, def_tex)
	return bool(turntable.call("apply_livery_texture", tex)) if tex != null else false


func handle_livery_selection(idx: int, bus_spec: Dictionary, turntable: RefCounted, toast_cb: Callable) -> bool:
	GameTheme.emit_ui_sfx("ui_toggle")
	var target_path: String = pick_livery_target_path(idx, bus_spec)
	if target_path.is_empty():
		if toast_cb.is_valid():
			toast_cb.call(_loc("hud_livery_none"), 2.4)
		return false
	if apply_livery_path(target_path, bus_spec, turntable):
		if ProfileState != null:
			ProfileState.active_livery_path = target_path
			ProfileState.save_profile()
		if EventBus != null:
			EventBus.bus_livery_changed.emit(target_path)
		return true
	if toast_cb.is_valid():
		toast_cb.call(_loc("hud_livery_none"), 2.2)
	return false


func cycle_active_bus(step: int, turntable: RefCounted) -> Dictionary:
	if DataCatalog == null or ProfileState == null:
		return {}
	var buses: Array[Dictionary] = DataCatalog.get_all_buses()
	if buses.size() <= 1:
		return {}
	GameTheme.emit_ui_sfx("ui_click")
	var cur_idx: int = 0
	for i: int in range(buses.size()):
		if str(buses[i].get("id", "")) == ProfileState.active_bus_id:
			cur_idx = i
			break
	var next_bus: Dictionary = buses[posmod(cur_idx + step, buses.size())]
	ProfileState.active_bus_id = str(next_bus.get("id", GameConstants.DEFAULT_PRIMARY_BUS_ID))
	var next_liv: String = _bus_livery(next_bus, "default_livery_path", GameConstants.DEFAULT_LIVERY_PATH)
	ProfileState.active_livery_path = next_liv
	ProfileState.save_profile()
	if turntable != null:
		turntable.call("load_bus_spec", next_bus)
	apply_initial_livery(next_bus, turntable)
	return next_bus


func resolve_livery_texture(livery_path: String, bus_spec: Dictionary, default_tex: Texture2D) -> Texture2D:
	var def_liv: String = _bus_livery(bus_spec, "default_livery_path", GameConstants.DEFAULT_LIVERY_PATH)
	var clean: String = livery_path.strip_edges().replace("\\", "/")
	if clean.is_empty():
		clean = def_liv
	if clean.contains(".."):
		return null
	if (clean == def_liv or clean == GameConstants.DEFAULT_LIVERY_PATH) and default_tex != null:
		_custom_livery_tex = null
		return default_tex
	if clean.begins_with("res://"):
		if not ResourceLoader.exists(clean):
			return null
		var loaded: Texture2D = ResourceLoader.load(clean, "Texture2D") as Texture2D
		if loaded != null:
			_custom_livery_tex = null
		return loaded
	return load_safe_user_png(clean) if clean.begins_with(GameConstants.LIVERY_USER_DIR + "/") else null


func load_safe_user_png(user_path: String) -> ImageTexture:
	if not user_path.to_lower().ends_with(".png") or not FileAccess.file_exists(user_path):
		return null
	var f: FileAccess = FileAccess.open(user_path, FileAccess.READ)
	if f == null:
		return null
	var byte_len: int = f.get_length()
	if byte_len < 33 or byte_len > MAX_CUSTOM_LIVERY_BYTES:
		f.close()
		return null
	var hdr: PackedByteArray = f.get_buffer(24)
	f.close()
	if hdr.size() < 24 or hdr[0] != 0x89 or hdr[1] != 0x50 or hdr[2] != 0x4E or hdr[3] != 0x47 or hdr[4] != 0x0D or hdr[5] != 0x0A or hdr[6] != 0x1A or hdr[7] != 0x0A or hdr[12] != 0x49 or hdr[13] != 0x48 or hdr[14] != 0x44 or hdr[15] != 0x52:
		return null
	var w: int = (int(hdr[16]) << 24) | (int(hdr[17]) << 16) | (int(hdr[18]) << 8) | int(hdr[19])
	var h: int = (int(hdr[20]) << 24) | (int(hdr[21]) << 16) | (int(hdr[22]) << 8) | int(hdr[23])
	if w <= 0 or h <= 0 or w > MAX_CUSTOM_LIVERY_DIM or h > MAX_CUSTOM_LIVERY_DIM:
		return null
	var img: Image = Image.new()
	if img.load(user_path) != OK or img.get_width() > MAX_CUSTOM_LIVERY_DIM or img.get_height() > MAX_CUSTOM_LIVERY_DIM:
		return null
	if not img.has_mipmaps():
		img.generate_mipmaps()
	_custom_livery_tex = ImageTexture.create_from_image(img)
	return _custom_livery_tex


func list_user_liveries() -> Array[String]:
	var out: Array[String] = []
	var abs_dir: String = ProjectSettings.globalize_path(GameConstants.LIVERY_USER_DIR)
	if abs_dir.is_empty() or not DirAccess.dir_exists_absolute(abs_dir):
		return out
	var da: DirAccess = DirAccess.open(abs_dir)
	if da == null:
		return out
	da.include_navigational = false
	if da.list_dir_begin() == OK:
		var entry: String = da.get_next()
		while not entry.is_empty():
			if not da.current_is_dir() and entry.to_lower().ends_with(".png"):
				out.append(GameConstants.LIVERY_USER_DIR + "/" + entry)
			entry = da.get_next()
		da.list_dir_end()
	out.sort()
	return out


func pick_livery_target_path(idx: int, bus_spec: Dictionary) -> String:
	if idx == 1:
		return _bus_livery(bus_spec, "template_livery_path", GameConstants.TEMPLATE_LIVERY_PATH)
	if idx == 2:
		var user_pngs: Array[String] = list_user_liveries()
		if user_pngs.is_empty():
			return ""
		_user_livery_cursor = _user_livery_cursor % user_pngs.size()
		var chosen: String = user_pngs[_user_livery_cursor]
		_user_livery_cursor = (_user_livery_cursor + 1) % user_pngs.size()
		return chosen
	return _bus_livery(bus_spec, "default_livery_path", GameConstants.DEFAULT_LIVERY_PATH)


func cleanup() -> void:
	_TopBarScript.clear_tracked_panels(_panels)
	_TopBarScript.clear_tracked_buttons(_buttons)
	_livery_btns.clear()
	_pax_btns.clear()
	_lug_btns.clear()
	_fuel_btns.clear()
	_custom_livery_tex = null
	_styles = {}
	_callbacks.clear()
	_btn_back = null; _drawer = null; _fleet_row = null; _lbl_fleet_name = null
	_lbl_title = null; _lbl_sec_livery = null; _lbl_sec_inspect = null; _lbl_sec_load = null
	_lbl_livery_status = null; _lbl_mass_status = null; _btn_door = null; _btn_luggage = null
	_btn_lights = null; _btn_hazard = null; _btn_reset_angle = null
	_lbl_pax = null; _lbl_lug = null; _lbl_fuel = null; _btn_drive = null


func _add_grid_btn(grid: GridContainer, txt: String, sb_n: StyleBoxFlat, sb_h: StyleBoxFlat, action_id: String) -> Button:
	var btn: Button = _TopBarScript.make_text_button(txt, sb_n, sb_h, Vector2(114.0, 32.0), 11, false, _buttons)
	btn.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	btn.pressed.connect(_on_inspect_action.bind(action_id))
	grid.add_child(btn)
	return btn


func _add_preset_row(parent: VBoxContainer, label_txt: String, opts: Array[String], kind: String) -> Array:
	var row: HBoxContainer = HBoxContainer.new()
	row.add_theme_constant_override("separation", 4)
	parent.add_child(row)
	var lbl: Label = Label.new()
	lbl.text = label_txt
	lbl.custom_minimum_size = Vector2(68.0, 0.0)
	GameTheme.style_label(lbl, 10, GameTheme.COL_TEXT_MUTED, false, false)
	row.add_child(lbl)
	var sb_n: StyleBoxFlat = _styles.get("btn_steel", null) as StyleBoxFlat
	var sb_h: StyleBoxFlat = _styles.get("btn_steel_hover", null) as StyleBoxFlat
	var btns: Array[Button] = []
	for i: int in range(opts.size()):
		var b: Button = _TopBarScript.make_text_button(opts[i], sb_n, sb_h, Vector2(36.0, 26.0), 10, false, _buttons)
		b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		b.pressed.connect(_on_load_selected.bind(i, kind))
		row.add_child(b)
		btns.append(b)
	return [lbl, btns]


func _set_toggle_highlight(btn: Button, is_on: bool) -> void:
	if btn == null:
		return
	btn.add_theme_stylebox_override("normal", (_styles.get("btn_toggle_on" if is_on else "btn_steel", null)) as StyleBoxFlat)
	btn.add_theme_stylebox_override("hover", (_styles.get("btn_amber_hover" if is_on else "btn_steel_hover", null)) as StyleBoxFlat)


func _on_inspect_action(action_id: String) -> void:
	_invoke_cb_arg("inspect", action_id)

func _on_livery_btn(idx: int) -> void:
	_invoke_cb_arg("select_livery", idx)

func _on_cycle_bus(step: int) -> void:
	_invoke_cb_arg("cycle_bus", step)

func _invoke_cb_arg(key: String, arg: Variant) -> void:
	var cb: Variant = _callbacks.get(key, null)
	if cb is Callable and (cb as Callable).is_valid():
		(cb as Callable).call(arg)


func _on_load_selected(idx: int, kind: String) -> void:
	GameTheme.emit_ui_sfx("ui_click")
	if ProfileState == null:
		return
	if kind == "pax" and idx >= 0 and idx < PASSENGER_PRESETS.size():
		ProfileState.passenger_count = PASSENGER_PRESETS[idx]
	elif kind == "lug" and idx >= 0 and idx < LUGGAGE_PRESETS.size():
		ProfileState.luggage_mass_kg = LUGGAGE_PRESETS[idx]
	elif kind == "fuel" and idx >= 0 and idx < FUEL_PRESETS.size():
		ProfileState.fuel_fill_ratio = FUEL_PRESETS[idx]
	ProfileState.save_profile()
	if EventBus != null:
		EventBus.settings_changed.emit()


func _invoke_cb(key: String) -> void:
	var cb: Variant = _callbacks.get(key, null)
	if cb is Callable and (cb as Callable).is_valid():
		(cb as Callable).call()


func _bus_livery(bus_spec: Dictionary, key: String, fallback: String) -> String:
	var p: String = str(bus_spec.get(key, "")).strip_edges()
	return p if not p.is_empty() else fallback


func _nearest_float_idx(arr: Array[float], val: float) -> int:
	var best_i: int = 0
	var best_d: float = 999999.0
	for i: int in range(arr.size()):
		var d: float = absf(arr[i] - val)
		if d < best_d:
			best_d = d
			best_i = i
	return best_i


func _loc(key: String) -> String:
	return Localization.t(key) if Localization != null else key


func _loc_f(key: String, args: Array) -> String:
	return Localization.tf(key, args) if Localization != null else key
