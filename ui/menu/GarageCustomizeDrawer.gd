extends RefCounted

# Live 3D Garage Customization Side Drawer, Maintenance & Safe PNG Livery Loader (v0.1.21)
# Submodule of scenes/MainMenu.gd (ADR-0007 Thin Facade Refactor).
# - 352px full-height sculpted matte right drawer (TopBar+10 to vp.y-12) via shared SkinBatchLayer
# - Livery chips, 4 ToggleSwitch 3D controls, payload presets, Refuel/Repair row & Drive Now CTA

const _TopBarScript := preload("res://ui/menu/MenuTopBar.gd")
const _ToggleSwitchScript := preload("res://ui/ToggleSwitch.gd")

const DRAWER_WIDTH_PX: float = 352.0
const MAX_CUSTOM_LIVERY_BYTES: int = 16777216
const MAX_CUSTOM_LIVERY_DIM: int = 2048
const PASSENGER_PRESETS: Array[int] = [0, 15, 28, 45]
const LUGGAGE_PRESETS: Array[float] = [0.0, 420.0, 900.0]
const FUEL_PRESETS: Array[float] = [0.25, 0.50, 0.85, 1.0]

var _btn_back: Button = null
var _drawer: PanelContainer = null
var _drawer_vbox: VBoxContainer = null
var _lbl_title: Label = null
var _fleet_row: HBoxContainer = null
var _lbl_fleet_name: Label = null
var _lbl_sec_livery: Label = null
var _lbl_sec_inspect: Label = null
var _lbl_sec_load: Label = null
var _lbl_livery_status: Label = null
var _lbl_mass_status: Label = null
var _livery_btns: Array[Button] = []
var _tgl_door: _ToggleSwitchScript = null
var _tgl_luggage: _ToggleSwitchScript = null
var _tgl_lights: _ToggleSwitchScript = null
var _tgl_hazard: _ToggleSwitchScript = null
var _btn_reset_angle: Button = null
var _lbl_pax: Label = null
var _lbl_lug: Label = null
var _lbl_fuel: Label = null
var _pax_btns: Array[Button] = []
var _lug_btns: Array[Button] = []
var _fuel_btns: Array[Button] = []
var _maint_row: HBoxContainer = null
var _btn_refuel: Button = null
var _btn_repair: Button = null
var _btn_drive: Button = null

var _active_bus_spec: Dictionary = {}
var _custom_livery_tex: ImageTexture = null
var _user_livery_cursor: int = 0
var _fleet_compact_mode: bool = false
var _batcher: _TopBarScript.SkinBatchLayer = null
var _styles: Dictionary = {}
var _callbacks: Dictionary = {}
var _buttons: Array[Button] = []
var _panels: Array[PanelContainer] = []


func build(chrome_root: Control, batcher: _TopBarScript.SkinBatchLayer, styles: Dictionary, callbacks: Dictionary) -> void:
	_batcher = batcher
	_styles = styles
	_callbacks = callbacks

	_btn_back = _TopBarScript.make_batched_btn(batcher, styles, "< Quay Lại", "amber", Vector2(164.0, 54.0), 17, true, _buttons)
	_btn_back.name = "GarageBackButton"
	_btn_back.visible = false
	_btn_back.pressed.connect(_invoke_cb.bind("exit_garage"))
	chrome_root.add_child(_btn_back)

	_drawer = PanelContainer.new()
	_drawer.name = "GarageDrawer"
	_drawer.visible = false
	_drawer.add_theme_stylebox_override("panel", styles.get("empty_pad_14_8", null) as StyleBox)
	_panels.append(_drawer)
	chrome_root.add_child(_drawer)
	if batcher != null:
		batcher.register_panel(_drawer, styles.get("panel_drawer", null) as StyleBox)

	_drawer_vbox = VBoxContainer.new()
	_drawer_vbox.add_theme_constant_override("separation", 2)
	_drawer.add_child(_drawer_vbox)
	var dv: VBoxContainer = _drawer_vbox

	_lbl_title = Label.new()
	_lbl_title.text = "GARA BẢO DƯỠNG & TÙY BIẾN"
	GameTheme.style_label(_lbl_title, 15, GameTheme.COL_TEXT_AMBER, true, true)
	dv.add_child(_lbl_title)

	var sep1: Control = Control.new()
	sep1.custom_minimum_size = Vector2(0.0, 2.0)
	sep1.mouse_filter = Control.MOUSE_FILTER_IGNORE
	dv.add_child(sep1)
	if batcher != null:
		batcher.register_rect(sep1, Color(0.95, 0.56, 0.08, 0.72))

	# Data-Driven Fleet Selector (visible automatically when DataCatalog registers > 1 bus)
	_fleet_row = HBoxContainer.new()
	_fleet_row.name = "GarageFleetRow"
	_fleet_row.add_theme_constant_override("separation", 6)
	_fleet_row.visible = false
	dv.add_child(_fleet_row)

	var btn_prev_bus: Button = _TopBarScript.make_batched_btn(batcher, styles, "", "steel", Vector2(46.0, 40.0), 16, true, _buttons)
	btn_prev_bus.pressed.connect(_on_cycle_bus.bind(-1))
	_fleet_row.add_child(btn_prev_bus)
	if batcher != null:
		batcher.register_text(btn_prev_bus, "<", 16)

	_lbl_fleet_name = Label.new()
	_lbl_fleet_name.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_lbl_fleet_name.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_lbl_fleet_name.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	GameTheme.style_label(_lbl_fleet_name, 14, GameTheme.COL_TEXT_PRIMARY, true, true)
	_fleet_row.add_child(_lbl_fleet_name)

	var btn_next_bus: Button = _TopBarScript.make_batched_btn(batcher, styles, "", "steel", Vector2(46.0, 40.0), 16, true, _buttons)
	btn_next_bus.pressed.connect(_on_cycle_bus.bind(1))
	_fleet_row.add_child(btn_next_bus)
	if batcher != null:
		batcher.register_text(btn_next_bus, ">", 16)

	# --- Livery Section ---
	_lbl_sec_livery = Label.new()
	_lbl_sec_livery.text = "Sơn & Skin Nhà Xe (PNG)"
	GameTheme.style_label(_lbl_sec_livery, 13, GameTheme.COL_TEXT_PRIMARY, false, true)
	dv.add_child(_lbl_sec_livery)

	var liv_row: HBoxContainer = HBoxContainer.new()
	liv_row.add_theme_constant_override("separation", 6)
	dv.add_child(liv_row)
	var def_liv_labels: Array[String] = ["Mặc Định", "Khung UV", "Skin user://"]
	for i: int in range(3):
		var lb: Button = _TopBarScript.make_batched_btn(batcher, styles, def_liv_labels[i], "steel", Vector2(88.0, 42.0), 13, false, _buttons, "empty_btn_center", true)
		lb.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		lb.pressed.connect(_on_livery_btn.bind(i))
		liv_row.add_child(lb)
		_livery_btns.append(lb)

	_lbl_livery_status = Label.new()
	GameTheme.style_label(_lbl_livery_status, 11, GameTheme.COL_TEXT_MUTED, false, true)
	_lbl_livery_status.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	dv.add_child(_lbl_livery_status)

	# --- Live 3D Inspection Switches (Smooth ToggleSwitch Controls) ---
	_lbl_sec_inspect = Label.new()
	_lbl_sec_inspect.text = "Kiểm Tra Xe 3D Trực Tiếp"
	GameTheme.style_label(_lbl_sec_inspect, 13, GameTheme.COL_TEXT_PRIMARY, false, true)
	dv.add_child(_lbl_sec_inspect)

	var insp_box: PanelContainer = PanelContainer.new()
	insp_box.add_theme_stylebox_override("panel", styles.get("empty_pad_12_3", null) as StyleBox)
	_panels.append(insp_box)
	dv.add_child(insp_box)
	if batcher != null:
		batcher.register_panel(insp_box, styles.get("panel_inset_tight", null) as StyleBox)

	var insp_v: VBoxContainer = VBoxContainer.new()
	insp_v.add_theme_constant_override("separation", 0)
	insp_box.add_child(insp_v)

	_tgl_door = _add_toggle_row(insp_v, "Cửa Trước", false, "toggle_door")
	_tgl_luggage = _add_toggle_row(insp_v, "6 Cốp Hông", false, "toggle_luggage")
	_tgl_lights = _add_toggle_row(insp_v, "Đèn Chiếu Sáng", true, "toggle_lights")
	_tgl_hazard = _add_toggle_row(insp_v, "Đèn Khẩn Cấp", false, "toggle_hazard")

	_btn_reset_angle = _TopBarScript.make_batched_btn(batcher, styles, "Góc Chuẩn", "steel", Vector2(220.0, 42.0), 15, true, _buttons, "empty_btn_center")
	_btn_reset_angle.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_btn_reset_angle.pressed.connect(_on_inspect_action.bind("reset_angle"))
	dv.add_child(_btn_reset_angle)
	if batcher != null:
		batcher.register_icon(_btn_reset_angle, "camera", Color(0.95, 0.97, 1.0, 0.95), "left", 16.0, 22.0)

	# --- Payload & Coach Specs ---
	_lbl_sec_load = Label.new()
	_lbl_sec_load.text = "Tải Trọng & Thông Số Xe"
	GameTheme.style_label(_lbl_sec_load, 13, GameTheme.COL_TEXT_PRIMARY, false, true)
	dv.add_child(_lbl_sec_load)

	_lbl_mass_status = Label.new()
	GameTheme.style_label(_lbl_mass_status, 12, Color(1.0, 0.86, 0.44, 1.0), false, true)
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

	# --- Maintenance Row: Refuel Full & Repair 100% (v0.1.21) ---
	_maint_row = HBoxContainer.new()
	_maint_row.name = "GarageMaintenanceRow"
	_maint_row.add_theme_constant_override("separation", 6)
	dv.add_child(_maint_row)

	_btn_refuel = _TopBarScript.make_batched_btn(batcher, styles, "Đổ Đầy Dầu", "steel", Vector2(140.0, 44.0), 11, false, _buttons, "empty_pad_12_3", true)
	_btn_refuel.name = "GarageRefuelButton"
	_btn_refuel.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_btn_refuel.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	_btn_refuel.pressed.connect(_on_maintenance_pressed.bind(true))
	_maint_row.add_child(_btn_refuel)

	_btn_repair = _TopBarScript.make_batched_btn(batcher, styles, "Sửa Xe 100%", "steel", Vector2(140.0, 44.0), 11, false, _buttons, "empty_pad_12_3", true)
	_btn_repair.name = "GarageRepairButton"
	_btn_repair.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_btn_repair.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	_btn_repair.pressed.connect(_on_maintenance_pressed.bind(false))
	_maint_row.add_child(_btn_repair)

	var cta_spacer: Control = Control.new()
	cta_spacer.size_flags_vertical = Control.SIZE_EXPAND_FILL
	cta_spacer.mouse_filter = Control.MOUSE_FILTER_IGNORE
	dv.add_child(cta_spacer)

	_btn_drive = _TopBarScript.make_batched_btn(batcher, styles, "Lái Thử Ngay", "emerald", Vector2(280.0, 52.0), 18, true, _buttons, "empty_btn_center")
	_btn_drive.name = "GarageDriveNowButton"
	_btn_drive.pressed.connect(_invoke_cb.bind("drive_now"))
	dv.add_child(_btn_drive)
	if batcher != null:
		batcher.register_icon(_btn_drive, "play_drive", Color(0.98, 1.0, 0.98, 1.0), "left", 18.0, 24.0)


func set_visible_mode(enabled: bool) -> void:
	if _btn_back != null:
		_btn_back.visible = enabled
	if _drawer != null:
		_drawer.visible = enabled

func apply_layout(vp_sz: Vector2, safe_left: float, safe_right: float, safe_top: float, safe_bottom: float = 0.0) -> void:
	var top_y: float = safe_top + _TopBarScript.TOP_BAR_HEIGHT_PX + 10.0
	if _btn_back != null:
		_btn_back.position = Vector2(safe_left + 14.0, top_y + 2.0)
		_btn_back.size = Vector2(164.0, 54.0)
	if _drawer != null:
		var drawer_h: float = maxf(vp_sz.y - top_y - safe_bottom - 12.0, 540.0)
		_drawer.position = Vector2(vp_sz.x - safe_right - DRAWER_WIDTH_PX - 14.0, top_y)
		_drawer.size = Vector2(DRAWER_WIDTH_PX, drawer_h)

func apply_localized_texts() -> void:
	if _btn_back != null:
		_btn_back.text = "< " + _loc("menu_back")
	for pair: Array in [
		[_lbl_title, "garage_title"], [_lbl_sec_livery, "garage_section_livery"],
		[_lbl_sec_inspect, "garage_section_inspect"], [_lbl_sec_load, "garage_section_load"],
		[_btn_reset_angle, "garage_btn_reset_angle"], [_lbl_pax, "set_passengers"],
		[_lbl_lug, "set_luggage"], [_lbl_fuel, "set_fuel"], [_btn_drive, "garage_drive_now"],
	]:
		if pair[0] != null:
			(pair[0] as Object).set("text", _loc(str(pair[1])))
	if _tgl_door != null:
		_tgl_door.set_caption(_loc("garage_btn_door"))
	if _tgl_luggage != null:
		_tgl_luggage.set_caption(_loc("garage_btn_luggage"))
	if _tgl_lights != null:
		_tgl_lights.set_caption(_loc("garage_btn_lights"))
	if _tgl_hazard != null:
		_tgl_hazard.set_caption(_loc("garage_btn_hazard"))
	if _livery_btns.size() == 3:
		_livery_btns[0].text = _loc("garage_livery_default")
		_livery_btns[1].text = _loc("garage_livery_template")
		_livery_btns[2].text = _loc("garage_livery_user")
	_refresh_maintenance_buttons(_active_bus_spec)

func refresh_ui(bus_spec: Dictionary, load_line: String, door_open: bool, lug_open: bool, lights_on: bool, hazard_on: bool) -> void:
	_active_bus_spec = bus_spec
	var all_buses: Array[Dictionary] = DataCatalog.get_all_buses() if DataCatalog != null else []
	var multi_bus: bool = all_buses.size() > 1
	if _fleet_row != null:
		_fleet_row.visible = multi_bus
	_apply_fleet_density(multi_bus)
	if _lbl_fleet_name != null:
		_lbl_fleet_name.text = str(bus_spec.get("short_name", bus_spec.get("name", "BlueSky 45"))).strip_edges()

	var def_liv: String = _bus_livery(bus_spec, "default_livery_path", GameConstants.DEFAULT_LIVERY_PATH)
	var tpl_liv: String = _bus_livery(bus_spec, "template_livery_path", GameConstants.TEMPLATE_LIVERY_PATH)
	var active_liv: String = ProfileState.active_livery_path if ProfileState != null else def_liv
	var liv_idx: int = 1 if (active_liv == tpl_liv or active_liv == GameConstants.TEMPLATE_LIVERY_PATH) else (2 if active_liv.begins_with(GameConstants.LIVERY_USER_DIR + "/") else 0)
	_TopBarScript.set_batched_segmented_highlight(_batcher, _livery_btns, liv_idx)

	if _lbl_livery_status != null:
		_lbl_livery_status.text = _loc("hud_livery_default_lbl") if liv_idx == 0 else (_loc("hud_livery_tpl_lbl") if liv_idx == 1 else _loc_f("hud_livery_custom_fmt", [active_liv.get_file()]))
	if _lbl_mass_status != null:
		_lbl_mass_status.text = load_line

	if _tgl_door != null:
		_tgl_door.set_on(door_open, true)
	if _tgl_luggage != null:
		_tgl_luggage.set_on(lug_open, true)
	if _tgl_lights != null:
		_tgl_lights.set_on(lights_on, true)
	if _tgl_hazard != null:
		_tgl_hazard.set_on(hazard_on, true)

	if ProfileState != null:
		var bus_id: String = _get_active_bus_id(bus_spec)
		_TopBarScript.set_batched_segmented_highlight(_batcher, _pax_btns, PASSENGER_PRESETS.find(ProfileState.passenger_count))
		_TopBarScript.set_batched_segmented_highlight(_batcher, _lug_btns, _nearest_float_idx(LUGGAGE_PRESETS, ProfileState.luggage_mass_kg))
		_TopBarScript.set_batched_segmented_highlight(_batcher, _fuel_btns, _nearest_float_idx(FUEL_PRESETS, ProfileState.get_bus_fuel_ratio(bus_id)))
	_refresh_maintenance_buttons(bus_spec)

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
	_active_bus_spec.clear()
	_custom_livery_tex = null
	_batcher = null
	_styles = {}
	_callbacks.clear()
	_btn_back = null; _drawer = null; _drawer_vbox = null; _fleet_row = null; _lbl_fleet_name = null
	_lbl_title = null; _lbl_sec_livery = null; _lbl_sec_inspect = null; _lbl_sec_load = null
	_lbl_livery_status = null; _lbl_mass_status = null; _tgl_door = null; _tgl_luggage = null
	_tgl_lights = null; _tgl_hazard = null; _btn_reset_angle = null
	_lbl_pax = null; _lbl_lug = null; _lbl_fuel = null
	_maint_row = null; _btn_refuel = null; _btn_repair = null; _btn_drive = null

func _apply_fleet_density(multi_bus: bool) -> void:
	if _fleet_compact_mode == multi_bus:
		return
	_fleet_compact_mode = multi_bus
	if _drawer_vbox != null:
		_drawer_vbox.add_theme_constant_override("separation", 2)
	var liv_h: float = 36.0 if multi_bus else 42.0
	for lb: Button in _livery_btns:
		if lb != null:
			lb.custom_minimum_size.y = liv_h
	var tgl_h: float = 30.0 if multi_bus else 34.0
	for tgl: _ToggleSwitchScript in [_tgl_door, _tgl_luggage, _tgl_lights, _tgl_hazard]:
		if tgl != null:
			tgl.custom_minimum_size.y = tgl_h
	if _btn_reset_angle != null:
		_btn_reset_angle.custom_minimum_size.y = 36.0 if multi_bus else 42.0
	var preset_h: float = 34.0 if multi_bus else 40.0
	for grp: Array[Button] in [_pax_btns, _lug_btns, _fuel_btns]:
		for b: Button in grp:
			if b != null:
				b.custom_minimum_size.y = preset_h
	var maint_h: float = 38.0 if multi_bus else 44.0
	for mb: Button in [_btn_refuel, _btn_repair]:
		if mb != null:
			mb.custom_minimum_size.y = maint_h
	if _btn_drive != null:
		_btn_drive.custom_minimum_size.y = 46.0 if multi_bus else 52.0
	if _batcher != null:
		_batcher.call_deferred("queue_redraw")

func _add_toggle_row(parent: VBoxContainer, caption: String, initial_on: bool, action_id: String) -> _ToggleSwitchScript:
	var tgl: _ToggleSwitchScript = _ToggleSwitchScript.new(caption, initial_on, 14)
	tgl.custom_minimum_size = Vector2(260.0, 34.0)
	tgl.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	tgl.pressed.connect(_on_inspect_action.bind(action_id))
	parent.add_child(tgl)
	return tgl

func _add_preset_row(parent: VBoxContainer, label_txt: String, opts: Array[String], kind: String) -> Array:
	var row: HBoxContainer = HBoxContainer.new()
	row.add_theme_constant_override("separation", 5)
	parent.add_child(row)
	var lbl: Label = Label.new()
	lbl.text = label_txt
	lbl.custom_minimum_size = Vector2(82.0, 0.0)
	GameTheme.style_label(lbl, 12, GameTheme.COL_TEXT_MUTED, false, true)
	row.add_child(lbl)
	var btns: Array[Button] = []
	for i: int in range(opts.size()):
		var b: Button = _TopBarScript.make_batched_btn(_batcher, _styles, "", "steel", Vector2(46.0, 40.0), 13, false, _buttons, "empty_btn_center", true)
		b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		b.pressed.connect(_on_load_selected.bind(i, kind))
		row.add_child(b)
		if _batcher != null:
			_batcher.register_text(b, opts[i], 13)
		btns.append(b)
	return [lbl, btns]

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
		ProfileState.set_bus_fuel_ratio(FUEL_PRESETS[idx], _get_active_bus_id(_active_bus_spec))
	ProfileState.save_profile()
	if EventBus != null:
		EventBus.settings_changed.emit()

func _refresh_maintenance_buttons(bus_spec: Dictionary) -> void:
	var bus_id: String = _get_active_bus_id(bus_spec)
	var fuel_r: float = ProfileState.get_bus_fuel_ratio(bus_id) if ProfileState != null else 1.0
	var dmg_r: float = ProfileState.get_bus_integrity_ratio(bus_id) if ProfileState != null else 1.0
	_update_maint_btn(_btn_refuel, "garage_btn_refuel", fuel_r < 0.995, _compute_refuel_cost(bus_spec, fuel_r))
	_update_maint_btn(_btn_repair, "garage_btn_repair", dmg_r < 0.995, _compute_repair_cost(dmg_r))

func _update_maint_btn(btn: Button, title_key: String, needs_svc: bool, cost: int) -> void:
	if btn == null:
		return
	var sub: String = "100%" if not needs_svc else (_loc("garage_free_tag") if cost <= 0 else Localization.format_vnd(cost, true))
	btn.text = "%s\n%s" % [_loc(title_key), sub]
	btn.disabled = not needs_svc
	if _batcher != null:
		_batcher.set_button_active(btn, needs_svc)

func _on_maintenance_pressed(is_refuel: bool) -> void:
	if ProfileState == null:
		return
	var bus_id: String = _get_active_bus_id(_active_bus_spec)
	var ratio: float = ProfileState.get_bus_fuel_ratio(bus_id) if is_refuel else ProfileState.get_bus_integrity_ratio(bus_id)
	if ratio >= 0.995:
		return
	var cost: int = _compute_refuel_cost(_active_bus_spec, ratio) if is_refuel else _compute_repair_cost(ratio)
	if cost > 0 and ProfileState.balance_vnd < cost:
		GameTheme.emit_ui_sfx("ui_back")
		_show_toast(_loc("garage_not_enough_vnd"), 2.4)
		return
	if cost > 0:
		ProfileState.balance_vnd = maxi(ProfileState.balance_vnd - cost, 0)
	if is_refuel:
		ProfileState.set_bus_fuel_ratio(1.0, bus_id)
	else:
		ProfileState.set_bus_integrity_ratio(1.0, bus_id)
	ProfileState.save_profile()
	GameTheme.emit_ui_sfx("ui_confirm")
	if EventBus != null:
		EventBus.player_profile_updated.emit()
		EventBus.settings_changed.emit()
	_refresh_maintenance_buttons(_active_bus_spec)
	_show_toast(_loc("garage_refuel_done" if is_refuel else "garage_repair_done"), 2.2)

func _compute_refuel_cost(bus_spec: Dictionary, fuel_ratio: float) -> int:
	if ProfileState == null or not ProfileState.is_realism_economy_active():
		return 0
	var fuel_cap_l: float = 380.0
	var ml: Variant = bus_spec.get("mass_and_load", null)
	if ml is Dictionary:
		fuel_cap_l = maxf(float((ml as Dictionary).get("fuel_capacity_l", fuel_cap_l)), 1.0)
	var missing_l: float = maxf((1.0 - clampf(fuel_ratio, 0.0, 1.0)) * fuel_cap_l, 0.0)
	return int(ceil(maxf(missing_l * float(GameConstants.GARAGE_FUEL_PRICE_PER_L_VND) - 0.001, 0.0)))

func _compute_repair_cost(integrity_ratio: float) -> int:
	if ProfileState == null or not ProfileState.is_realism_economy_active():
		return 0
	var raw_cost: float = maxf(1.0 - clampf(integrity_ratio, 0.0, 1.0), 0.0) * float(GameConstants.GARAGE_REPAIR_MAX_VND)
	return int(ceil(maxf(raw_cost - 0.001, 0.0)))

func _get_active_bus_id(bus_spec: Dictionary) -> String:
	var bid: String = str(bus_spec.get("id", "")).strip_edges()
	return bid if not bid.is_empty() else (ProfileState.active_bus_id if ProfileState != null else "")

func _show_toast(msg: String, duration_sec: float = 2.2) -> void:
	var cb: Variant = _callbacks.get("toast", null)
	if cb is Callable and (cb as Callable).is_valid():
		(cb as Callable).call(msg, duration_sec)
		return
	if _drawer != null and is_instance_valid(_drawer) and _drawer.get_parent() != null:
		var host: Node = _drawer.get_parent().get_parent()
		if host != null and is_instance_valid(host) and host.has_method("_show_toast"):
			host.call("_show_toast", msg, duration_sec)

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
