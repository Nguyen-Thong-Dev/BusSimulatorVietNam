class_name DrivingHUD
extends Control

# Commercial BUSSID-Grade Vietnamese Mobile Driving HUD (v0.1.16, iOS + Android + Desktop)
# - Split 2-Layer Dirty-Checked Batched Renderer (<= 16 DC total, 0 per-frame heap allocations, 0 orphan leaks):
#     Layer 0 (DrivingHUD): 0 Hz static translucent dark-charcoal cards/circles, borders, metallic pedal plates & icons
#     Layer 1 (_dyn_canvas): Banana-3 rotated leather steering wheel (1 DC), 7-segment LCD speedometer,
#                            live heading-up 2D route-spline Mini-Map, analog swipe pedal fills, telemetry & banner
# - Zero AI navy-cyan: industrial dark charcoal rgba(18,21,26,0.74) + Warm Amber #F08200/#FF9A1F + Crimson #D92B2B
# - Top-Left Pause + Eye-Slash Clean/Ghost HUD Toggle + Digital In-Game Clock
# - Top-Center-Right 7-Segment LCD Speedometer + Gear + Air/Fuel/VND strip (0% Left Mirror overlap on 1280x720 & 1560x720)
# - Top-Right Live 2D Spline Mini-Map (rt00_test_corridor.json, resampled once, heading-up clipped ribbon + zoom +/-)
# - Left & Right Tactile Circular Action Stacks (respecting steer_position Left/Right & steer_sensitivity)
# - BUG-V0112-P1-01 / AUDIT-V0112-P1-02 guarantee: 0/8 1P 3D Btn_* switch overlap on 1280x720 & 1560x720
# - Strict InputEvent.DEVICE_ID_EMULATION suppression, simultaneous multi-touch, 1P Ray-OBB & Orbit luggage tap passthrough

const MOUSE_FINGER_ID: int = -100
const WHEEL_MAX_VISUAL_DEG: float = 450.0
const TAP_MAX_DIST_PX: float = 10.0
const TAP_MAX_TIME_SEC: float = 0.28
const QUICK_LOOK_TAP_SEC: float = 0.22
const BRAKE_TEMP_SHOW_C: float = 220.0
const BRAKE_TEMP_WARN_C: float = 280.0
const BRAKE_TEMP_CRIT_C: float = 360.0
const DEFAULT_ROUTE_JSON_PATH: String = "res://data/routes/rt00_test_corridor.json"

const ATLAS_TILE_SIZE: float = 32.0
const ATLAS_SLICE_MARGIN: float = 10.0
const ATLAS_FILL_X: float = 0.0
const ATLAS_BORDER_X: float = 32.0
const ATLAS_CIRCLE_SRC: Rect2 = Rect2(64.0, 0.0, 32.0, 32.0)
const ATLAS_WHITE_SRC: Rect2 = Rect2(104.0, 8.0, 16.0, 16.0)
const ATLAS_CIRCLE_RING_SRC: Rect2 = Rect2(128.0, 0.0, 32.0, 32.0)

# BUSSID Industrial Charcoal + Warm Amber + Crimson Palette (ZERO navy-cyan)
const COL_CHARCOAL_BG: Color = Color(0.071, 0.082, 0.102, 0.74)
const COL_STRIP_BG: Color = Color(0.068, 0.078, 0.098, 0.80)
const COL_MAP_BG: Color = Color(0.082, 0.094, 0.114, 0.84)
const COL_MAP_HDR: Color = Color(0.20, 0.22, 0.26, 0.94)
const COL_RIM_IDLE: Color = Color(0.60, 0.64, 0.70, 0.44)
const COL_RIM_SUBTLE: Color = Color(0.46, 0.50, 0.56, 0.36)
const COL_AMBER: Color = Color(0.941, 0.510, 0.0, 0.92)
const COL_AMBER_HI: Color = Color(1.0, 0.604, 0.122, 1.0)
const COL_AMBER_DEEP: Color = Color(0.56, 0.29, 0.02, 0.92)
const COL_CRIMSON: Color = Color(0.851, 0.169, 0.169, 0.92)
const COL_CRIMSON_HI: Color = Color(1.0, 0.34, 0.30, 1.0)
const COL_CRIMSON_DEEP: Color = Color(0.54, 0.10, 0.10, 0.92)
const COL_WHITE: Color = Color(0.96, 0.97, 0.98, 1.0)
const COL_MUTED: Color = Color(0.74, 0.77, 0.82, 1.0)
const COL_GOLD: Color = Color(1.0, 0.80, 0.26, 1.0)
const COL_GOOD: Color = Color(0.44, 0.86, 0.36, 1.0)

const HORN_IDS: Array[String] = ["horn_1", "horn_2", "horn_3"]
# 7-segment bitmasks: bit0=a(top), bit1=b(TR), bit2=c(BR), bit3=d(bot), bit4=e(BL), bit5=f(TL), bit6=g(mid)
const SEVEN_SEG_MASKS: Array[int] = [63, 6, 91, 79, 102, 109, 125, 7, 127, 111]

# Bound scene systems
var _bus: Node = null
var _bus_phys: Node3D = null
var _world_streamer: Node = null
var _env_lighting: Node = null

# Shared UI fonts & Banana-3 steering wheel texture (cached once, freed on _exit_tree)
var _font_display: Font = null
var _font_body: Font = null
var _tex_steering_wheel: Texture2D = null

# Shared procedural 160x32 SDF UI atlas & disjoint Static / Dynamic triangle arrays
var _ui_atlas_tex: ImageTexture = null
var _tri_pts: PackedVector2Array = PackedVector2Array()
var _tri_cols: PackedColorArray = PackedColorArray()
var _tri_idx: PackedInt32Array = PackedInt32Array()

var _dyn_canvas: Control = null
var _dyn_tri_pts: PackedVector2Array = PackedVector2Array()
var _dyn_tri_cols: PackedColorArray = PackedColorArray()
var _dyn_tri_idx: PackedInt32Array = PackedInt32Array()
var _building_dynamic_tris: bool = false

# Cached 2D Route Spline for Live Heading-Up Mini-Map (0 per-frame allocation)
var _minimap_route_pts: PackedVector2Array = PackedVector2Array()
var _minimap_route_closed: bool = true
var _minimap_route_loaded: bool = false

# Optional Right PiP Mirror Panel (COCKPIT_1P only when enabled)
var _pip_panel: PanelContainer = null
var _pip_tex_rect: TextureRect = null
var _pip_sb: StyleBoxFlat = null
var _hud_hidden_for_modal: bool = false

# BUSSID Clean/Ghost Mode & Drawer Collapse State
var _hud_clean_mode: bool = false
var _clean_expand_left: bool = false
var _clean_expand_right: bool = false
var _horn_row_expanded: bool = true
var _right_drawer_expanded: bool = true
var _steer_side_left: bool = true
var _selected_horn_idx: int = 0
var _active_horn_id: String = "horn_1"

# Responsive layout rectangles
var _safe_margins: Vector4 = Vector4.ZERO
var _rect_pause: Rect2 = Rect2()
var _rect_eye_clean: Rect2 = Rect2()
var _rect_clock: Rect2 = Rect2()
var _rect_cluster_pill: Rect2 = Rect2()
var _rect_minimap: Rect2 = Rect2()
var _rect_minimap_hdr: Rect2 = Rect2()
var _rect_minimap_view: Rect2 = Rect2()
var _rect_minimap_zoom_in: Rect2 = Rect2()
var _rect_minimap_zoom_out: Rect2 = Rect2()
var _rect_top_bar: Rect2 = Rect2()
var _top_btn_rects: Dictionary = {}
var _rect_banner: Rect2 = Rect2()

var _rect_steer_box: Rect2 = Rect2()
var _rect_btn_steer_l: Rect2 = Rect2()
var _rect_btn_steer_r: Rect2 = Rect2()
var _rect_gyro_bar: Rect2 = Rect2()
var _rect_gyro_cal: Rect2 = Rect2()
var _rect_turn_l: Rect2 = Rect2()
var _rect_turn_r: Rect2 = Rect2()

# Left vertical circular stack rects
var _rect_rescue: Rect2 = Rect2()
var _rect_mirror: Rect2 = Rect2()
var _rect_lights: Rect2 = Rect2()
var _rect_hazard: Rect2 = Rect2()
var _rect_horn_btns: Array[Rect2] = [Rect2(), Rect2(), Rect2()]
var _rect_horn: Rect2 = Rect2()
var _rect_horn_toggle: Rect2 = Rect2()
var _rect_clean_drawer_left: Rect2 = Rect2()

# Right upper circular stack rects (Y <= 238 -> 200+ px above 1P 3D Btn_* switches)
var _rect_camera: Rect2 = Rect2()
var _rect_parking: Rect2 = Rect2()
var _rect_wiper: Rect2 = Rect2()
var _rect_retarder: Rect2 = Rect2()
var _rect_door_front: Rect2 = Rect2()
var _rect_luggage: Rect2 = Rect2()
var _rect_kneel: Rect2 = Rect2()
var _rect_quick_look: Rect2 = Rect2()
var _rect_telemetry: Rect2 = Rect2()
var _rect_right_drawer_toggle: Rect2 = Rect2()
var _rect_clean_drawer_right: Rect2 = Rect2()

# Bottom-right (or mirrored bottom-left) pedals & shifter (Y >= 580 on 1280x720)
var _rect_gas: Rect2 = Rect2()
var _rect_brake: Rect2 = Rect2()
var _rect_am_toggle: Rect2 = Rect2()
var _rect_auto_gears: Array[Rect2] = []
var _rect_manual_up: Rect2 = Rect2()
var _rect_manual_disp: Rect2 = Rect2()
var _rect_manual_down: Rect2 = Rect2()
var _rect_pip_mirror: Rect2 = Rect2()

# Multi-touch finger state
var _active_fingers: Dictionary = {}
var _pressed_btn_id: String = ""

# Driving control inputs
var _touch_steer: float = 0.0
var _touch_steer_active: bool = false
var _touch_btn_left: bool = false
var _touch_btn_right: bool = false
var _gyro_zero_offset: float = 0.0
var _gyro_steer: float = 0.0
var _key_steer: float = 0.0
var _final_steer: float = 0.0

var _touch_throttle: float = 0.0
var _touch_brake: float = 0.0
var _key_throttle: float = 0.0
var _key_brake: float = 0.0
var _final_throttle: float = 0.0
var _final_brake: float = 0.0

var _touch_horn_active: bool = false
var _key_horn_active: bool = false
var _sent_horn_active: bool = false
var _sent_horn_id: String = "horn_1"

var _quick_look_hold_touch: bool = false
var _quick_look_hold_key: bool = false
var _quick_look_toggled: bool = false
var _sent_quick_look_dir: int = 0

# Live vehicle, route & time telemetry
var _speed_kmh: float = 0.0
var _rpm: float = 620.0
var _gear_label: String = "P"
var _gearbox_mode: int = GameConstants.GearboxMode.AUTO
var _auto_gear: int = GameConstants.AutoGear.PARK
var _current_gear: int = 0
var _retarder_level: int = 0
var _parking_brake: bool = true
var _air_bar: float = GameConstants.AIR_PRESSURE_MAX_BAR
var _fuel_liters: float = 323.0
var _max_fuel_liters: float = 380.0
var _brake_temp_c: float = GameConstants.BRAKE_TEMP_AMBIENT_C
var _is_tipped: bool = false

var _headlights_on: bool = false
var _high_beam_on: bool = false
var _turn_dir: int = 0
var _hazard_on: bool = false
var _wiper_level: int = 0
var _door_front_open: bool = false
var _luggage_mode_id: String = "CLOSED"
var _luggage_any_open: bool = false
var _is_kneeling: bool = false
var _camera_mode_id: String = "COCKPIT_1P"
var _is_cockpit_1p: bool = true
var _is_orbit_cam: bool = false

var _zone_id: String = "yard"
var _zone_label: String = "Sân Bến Xe"
var _route_progress_ratio: float = 0.0
var _game_hour_24: float = 10.20
var _clock_accum_sec: float = 0.0

var _blink_time: float = 0.0
var _toast_text: String = ""
var _toast_timer: float = 0.0
var _was_paused: bool = false

# Zero-alloc banner & dirty-check tracking
var _banner_kind: int = 0
var _banner_pulse: bool = false
var _banner_alpha_q: int = 0
var _banner_msg: String = ""
var _banner_bg: Color = Color(0.08, 0.09, 0.11, 0.88)
var _banner_border: Color = Color(0.94, 0.51, 0.02, 0.94)
var _banner_txt_col: Color = Color(0.97, 0.97, 0.98, 1.0)
var _banner_border_w: int = 1

var _static_dirty: bool = true
var _dynamic_dirty: bool = true
var _drawn_hide_aux: bool = false
var _drawn_clean_mode: bool = false
var _drawn_clean_exp_l: bool = false
var _drawn_clean_exp_r: bool = false
var _drawn_horn_exp: bool = true
var _drawn_right_exp: bool = true
var _drawn_steer_side_l: bool = true
var _drawn_steer_mode: int = -1
var _drawn_tlm_on: bool = false
var _drawn_mirrors_on: bool = false
var _drawn_pip_on: bool = false
var _drawn_cam_id: String = ""
var _drawn_pressed_id: String = ""
var _drawn_gear_label: String = ""
var _drawn_gearbox_mode: int = -1
var _drawn_auto_gear: int = -1
var _drawn_retarder_level: int = -1
var _drawn_parking_brake: bool = true
var _drawn_headlights_on: bool = false
var _drawn_high_beam_on: bool = false
var _drawn_turn_dir: int = 99
var _drawn_hazard_on: bool = false
var _drawn_wiper_level: int = -1
var _drawn_door_front: bool = false
var _drawn_luggage_mode: String = ""
var _drawn_luggage_open: bool = false
var _drawn_kneeling: bool = false
var _drawn_quick_look_on: bool = false
var _drawn_low_air_blink: bool = false
var _drawn_tl_lit: bool = false
var _drawn_hz_lit: bool = false
var _drawn_tr_lit: bool = false
var _drawn_horn_on: bool = false
var _drawn_horn_idx: int = -1
var _drawn_gas_on: bool = false
var _drawn_brk_on: bool = false
var _drawn_btn_l_on: bool = false
var _drawn_btn_r_on: bool = false

var _drawn_dyn_steer_mode: int = -1
var _drawn_dyn_clean_mode: bool = false
var _drawn_speed_int: int = -1
var _drawn_zone_label: String = ""
var _drawn_clock_min: int = -1
var _drawn_rpm_quant: int = -1
var _drawn_air_quant: int = -1
var _drawn_fuel_int: int = -1
var _drawn_balance_vnd: int = -1
var _drawn_brk_temp_int: int = -1
var _drawn_dyn_low_air: bool = false
var _drawn_dyn_low_air_blink: bool = false
var _drawn_dyn_brk_warn_blink: bool = false
var _drawn_steer: float = -99.0
var _drawn_touch_steer_active: bool = false
var _drawn_throttle: float = -99.0
var _drawn_brake: float = -99.0
var _drawn_gas_fill_active: bool = false
var _drawn_brk_fill_active: bool = false
var _drawn_map_qx: int = -999999
var _drawn_map_qz: int = -999999
var _drawn_map_qyaw: int = -999
var _drawn_map_qzoom: int = -1
var _drawn_banner_kind: int = -1
var _drawn_banner_pulse: bool = false
var _drawn_banner_alpha_q: int = -1
var _drawn_banner_msg: String = ""


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_PAUSABLE
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE

	_font_display = GameTheme.get_font_display_bold()
	_font_body = GameTheme.get_font_body_semibold()
	if ResourceLoader.exists(GameTheme.TEX_STEERING_WHEEL_PATH):
		_tex_steering_wheel = ResourceLoader.load(GameTheme.TEX_STEERING_WHEEL_PATH) as Texture2D

	_build_ui_atlas_texture()
	_load_minimap_route_once()

	_dyn_canvas = Control.new()
	_dyn_canvas.name = "DynamicOverlay"
	_dyn_canvas.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_dyn_canvas.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_dyn_canvas.draw.connect(_draw_dynamic_overlay)
	add_child(_dyn_canvas)

	_build_pip_mirror_panel()
	_connect_signals()
	resized.connect(_update_layout)
	_sync_from_profile()
	_sync_clock_from_environment()
	_refresh_zone_label()
	_update_layout()


func _exit_tree() -> void:
	_disconnect_signals()
	_clear_active_touches()
	if resized.is_connected(_update_layout):
		resized.disconnect(_update_layout)
	if _dyn_canvas != null and is_instance_valid(_dyn_canvas):
		if _dyn_canvas.draw.is_connected(_draw_dynamic_overlay):
			_dyn_canvas.draw.disconnect(_draw_dynamic_overlay)
	if _pip_tex_rect != null and is_instance_valid(_pip_tex_rect):
		_pip_tex_rect.texture = null
	if _pip_panel != null and is_instance_valid(_pip_panel):
		_pip_panel.remove_theme_stylebox_override("panel")
	_pip_tex_rect = null
	_pip_panel = null
	_pip_sb = null
	_dyn_canvas = null
	_ui_atlas_tex = null
	_tex_steering_wheel = null
	_font_display = null
	_font_body = null
	_tri_pts.clear()
	_tri_cols.clear()
	_tri_idx.clear()
	_dyn_tri_pts.clear()
	_dyn_tri_cols.clear()
	_dyn_tri_idx.clear()
	_minimap_route_pts.clear()
	_top_btn_rects.clear()
	_rect_auto_gears.clear()
	_rect_horn_btns.clear()
	_bus = null
	_bus_phys = null
	_world_streamer = null
	_env_lighting = null


func _build_pip_mirror_panel() -> void:
	_pip_sb = StyleBoxFlat.new()
	_pip_sb.bg_color = Color(0.08, 0.09, 0.11, 0.94)
	_pip_sb.border_color = Color(0.90, 0.50, 0.05, 0.88)
	_pip_sb.set_border_width_all(2)
	_pip_sb.set_corner_radius_all(6)
	_pip_sb.content_margin_left = 2.0
	_pip_sb.content_margin_right = 2.0
	_pip_sb.content_margin_top = 2.0
	_pip_sb.content_margin_bottom = 2.0

	_pip_panel = PanelContainer.new()
	_pip_panel.name = "RightPipMirrorPanel"
	_pip_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_pip_panel.visible = false
	_pip_panel.add_theme_stylebox_override("panel", _pip_sb)
	add_child(_pip_panel)

	_pip_tex_rect = TextureRect.new()
	_pip_tex_rect.name = "RightPipMirrorTex"
	_pip_tex_rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_pip_tex_rect.custom_minimum_size = Vector2(112.0, 168.0)
	_pip_tex_rect.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_pip_tex_rect.stretch_mode = TextureRect.STRETCH_SCALE
	_pip_tex_rect.flip_h = true
	_pip_panel.add_child(_pip_tex_rect)


func _build_ui_atlas_texture() -> void:
	# 160x32 5-tile SDF UI atlas (20 KB RGBA8):
	# [0..32) rounded rect fill | [32..64) rounded rect border | [64..96) filled disc |
	# [96..128) solid white | [128..160) circular ring rim
	var w: int = 160
	var h: int = 32
	var bytes: PackedByteArray = PackedByteArray()
	bytes.resize(w * h * 4)

	for y: int in range(32):
		var dy: float = absf(float(y) - 15.5)
		var qy: float = dy - 6.5
		var max_qy: float = maxf(qy, 0.0)
		var row_off: int = y * w * 4
		for x: int in range(32):
			var dx: float = absf(float(x) - 15.5)
			var qx: float = dx - 6.5
			var max_qx: float = maxf(qx, 0.0)
			var sd_box: float = sqrt(max_qx * max_qx + max_qy * max_qy) + minf(maxf(qx, qy), 0.0) - 8.0

			var a_fill: int = clampi(int(round(clampf(0.5 - sd_box, 0.0, 1.0) * 255.0)), 0, 255)
			var i0: int = row_off + x * 4
			bytes[i0] = 255
			bytes[i0 + 1] = 255
			bytes[i0 + 2] = 255
			bytes[i0 + 3] = a_fill

			var sd_ring: float = absf(sd_box + 0.85) - 0.85
			var a_ring: int = clampi(int(round(clampf(0.5 - sd_ring, 0.0, 1.0) * 255.0)), 0, 255)
			var i1: int = row_off + (32 + x) * 4
			bytes[i1] = 255
			bytes[i1 + 1] = 255
			bytes[i1 + 2] = 255
			bytes[i1 + 3] = a_ring

			var dist_c: float = sqrt(dx * dx + dy * dy)
			var sd_circ: float = dist_c - 14.5
			var a_circ: int = clampi(int(round(clampf(0.5 - sd_circ, 0.0, 1.0) * 255.0)), 0, 255)
			var i2: int = row_off + (64 + x) * 4
			bytes[i2] = 255
			bytes[i2 + 1] = 255
			bytes[i2 + 2] = 255
			bytes[i2 + 3] = a_circ

			var i3: int = row_off + (96 + x) * 4
			bytes[i3] = 255
			bytes[i3 + 1] = 255
			bytes[i3 + 2] = 255
			bytes[i3 + 3] = 255

			var sd_c_ring: float = absf(dist_c - 13.8) - 0.95
			var a_c_ring: int = clampi(int(round(clampf(0.5 - sd_c_ring, 0.0, 1.0) * 255.0)), 0, 255)
			var i4: int = row_off + (128 + x) * 4
			bytes[i4] = 255
			bytes[i4 + 1] = 255
			bytes[i4 + 2] = 255
			bytes[i4 + 3] = a_c_ring

	var img: Image = Image.create_from_data(w, h, false, Image.FORMAT_RGBA8, bytes)
	_ui_atlas_tex = ImageTexture.create_from_image(img)


func _load_minimap_route_once() -> void:
	if _minimap_route_loaded:
		return
	_minimap_route_loaded = true
	_minimap_route_pts.clear()
	if not FileAccess.file_exists(DEFAULT_ROUTE_JSON_PATH):
		return
	var f: FileAccess = FileAccess.open(DEFAULT_ROUTE_JSON_PATH, FileAccess.READ)
	if f == null:
		return
	var raw: String = f.get_as_text()
	f.close()
	var parsed: Variant = JSON.parse_string(raw)
	if not (parsed is Dictionary):
		return
	var root: Dictionary = parsed as Dictionary
	_minimap_route_closed = bool(root.get("is_closed_loop", true))
	var cps: Variant = root.get("control_points", null)
	if not (cps is Array):
		return
	var cp_arr: Array = cps as Array
	var n: int = cp_arr.size()
	if n < 2:
		return
	# Resample cleanly to ~126 points so 2D mini-map spline is smooth & zero-alloc at runtime
	var step: int = maxi(1, int(round(float(n) / 126.0)))
	var idx: int = 0
	while idx < n:
		var pt_v: Variant = cp_arr[idx]
		if pt_v is Dictionary:
			var d: Dictionary = pt_v as Dictionary
			_minimap_route_pts.append(Vector2(float(d.get("x", 0.0)), float(d.get("z", 0.0))))
		idx += step


func bind_bus(bus_ctrl: Node) -> void:
	_bus = bus_ctrl
	_bus_phys = null
	_sync_from_profile()
	if _bus != null and is_instance_valid(_bus):
		if _bus.has_method("get_physics"):
			var phys: Variant = _bus.call("get_physics")
			if phys is Node3D and is_instance_valid(phys):
				_bus_phys = phys as Node3D
		if _bus.has_method("get_telemetry_snapshot"):
			var snap: Variant = _bus.call("get_telemetry_snapshot")
			if snap is Dictionary:
				_on_bus_telemetry_updated(snap as Dictionary)
		elif _bus_phys != null and _bus_phys.has_method("get_telemetry_snapshot"):
			var psnap: Variant = _bus_phys.call("get_telemetry_snapshot")
			if psnap is Dictionary:
				_on_bus_telemetry_updated(psnap as Dictionary)
	_refresh_pip_mirror()
	_update_layout()
	_mark_static_dirty()
	_mark_dynamic_dirty()


func bind_context(bus_ctrl: Node, world_streamer: Node = null, env_lighting: Node = null) -> void:
	_world_streamer = world_streamer
	_env_lighting = env_lighting
	_load_minimap_route_once()
	_sync_clock_from_environment()
	bind_bus(bus_ctrl)


func set_hud_visible_for_modal(is_visible: bool) -> void:
	_hud_hidden_for_modal = not is_visible
	visible = is_visible
	if not is_visible:
		_clear_active_touches()
		if _bus != null and is_instance_valid(_bus) and _bus.has_method("set_control_inputs"):
			_bus.call("set_control_inputs", 0.0, 0.0, 0.0)
	_refresh_pip_mirror()
	if is_visible:
		_mark_static_dirty()
		_mark_dynamic_dirty()


func update_route_progress(info: Dictionary) -> void:
	if info.is_empty():
		return
	if info.has("zone_id"):
		_zone_id = str(info["zone_id"]).strip_edges().to_lower()
		_refresh_zone_label()
	else:
		var z_label: String = str(info.get("zone_label_vi", info.get("label_vi", "")))
		if not z_label.is_empty():
			_zone_label = z_label
	if info.has("progress_ratio"):
		_route_progress_ratio = clampf(float(info["progress_ratio"]), 0.0, 1.0)
	elif info.has("progress"):
		_route_progress_ratio = clampf(float(info["progress"]), 0.0, 1.0)
	elif info.has("s_m") and info.has("total_length_m") and float(info["total_length_m"]) > 0.1:
		_route_progress_ratio = clampf(float(info["s_m"]) / float(info["total_length_m"]), 0.0, 1.0)
	if visible:
		_check_and_queue_dirty_layers()


func show_toast(msg: String, duration: float = 1.8) -> void:
	_toast_text = msg
	_toast_timer = duration
	_mark_dynamic_dirty()


func get_hud_layout_rects() -> Dictionary:
	var out: Dictionary = {
		"pause": _rect_pause,
		"eye_clean": _rect_eye_clean,
		"clock": _rect_clock,
		"cluster_pill": _rect_cluster_pill,
		"minimap": _rect_minimap,
		"minimap_zoom_in": _rect_minimap_zoom_in,
		"minimap_zoom_out": _rect_minimap_zoom_out,
		"banner": _rect_banner,
		"steer_box": _rect_steer_box,
		"steer_left": _rect_btn_steer_l,
		"steer_right": _rect_btn_steer_r,
		"gyro_bar": _rect_gyro_bar,
		"gyro_cal": _rect_gyro_cal,
		"turn_l": _rect_turn_l,
		"hazard": _rect_hazard,
		"turn_r": _rect_turn_r,
		"quick_look": _rect_quick_look,
		"lights": _rect_lights,
		"wiper": _rect_wiper,
		"mirror": _rect_mirror,
		"horn": _rect_horn,
		"horn_1": _rect_horn_btns[0] if _rect_horn_btns.size() > 0 else Rect2(),
		"horn_2": _rect_horn_btns[1] if _rect_horn_btns.size() > 1 else Rect2(),
		"horn_3": _rect_horn_btns[2] if _rect_horn_btns.size() > 2 else Rect2(),
		"horn_toggle": _rect_horn_toggle,
		"clean_drawer_left": _rect_clean_drawer_left,
		"clean_drawer_right": _rect_clean_drawer_right,
		"right_drawer_toggle": _rect_right_drawer_toggle,
		"gas": _rect_gas,
		"brake": _rect_brake,
		"retarder": _rect_retarder,
		"parking": _rect_parking,
		"am_toggle": _rect_am_toggle,
		"auto_gears": _rect_auto_gears.duplicate(),
		"auto_P": _rect_auto_gears[0] if _rect_auto_gears.size() > 0 else Rect2(),
		"auto_R": _rect_auto_gears[1] if _rect_auto_gears.size() > 1 else Rect2(),
		"auto_N": _rect_auto_gears[2] if _rect_auto_gears.size() > 2 else Rect2(),
		"auto_D": _rect_auto_gears[3] if _rect_auto_gears.size() > 3 else Rect2(),
		"manual_up": _rect_manual_up,
		"manual_disp": _rect_manual_disp,
		"manual_down": _rect_manual_down,
		"top_bar": _rect_top_bar,
		"pip_mirror": _rect_pip_mirror,
		"top_buttons": _top_btn_rects.duplicate(),
		"btn_door_front": _rect_door_front,
		"btn_luggage": _rect_luggage,
		"btn_kneel": _rect_kneel,
		"btn_camera": _rect_camera,
		"btn_rescue": _rect_rescue,
		"btn_telemetry": _rect_telemetry,
		"btn_settings": _rect_pause,
	}
	return out


func _connect_signals() -> void:
	if EventBus == null:
		return
	if not EventBus.bus_speed_changed.is_connected(_on_bus_speed_changed):
		EventBus.bus_speed_changed.connect(_on_bus_speed_changed)
	if not EventBus.bus_drivetrain_changed.is_connected(_on_bus_drivetrain_changed):
		EventBus.bus_drivetrain_changed.connect(_on_bus_drivetrain_changed)
	if not EventBus.bus_fuel_changed.is_connected(_on_bus_fuel_changed):
		EventBus.bus_fuel_changed.connect(_on_bus_fuel_changed)
	if not EventBus.bus_lights_changed.is_connected(_on_bus_lights_changed):
		EventBus.bus_lights_changed.connect(_on_bus_lights_changed)
	if not EventBus.bus_wipers_changed.is_connected(_on_bus_wipers_changed):
		EventBus.bus_wipers_changed.connect(_on_bus_wipers_changed)
	if not EventBus.bus_doors_state_changed.is_connected(_on_bus_doors_state_changed):
		EventBus.bus_doors_state_changed.connect(_on_bus_doors_state_changed)
	if not EventBus.bus_luggage_doors_changed.is_connected(_on_bus_luggage_doors_changed):
		EventBus.bus_luggage_doors_changed.connect(_on_bus_luggage_doors_changed)
	if not EventBus.bus_kneeling_changed.is_connected(_on_bus_kneeling_changed):
		EventBus.bus_kneeling_changed.connect(_on_bus_kneeling_changed)
	if not EventBus.bus_camera_mode_changed.is_connected(_on_bus_camera_mode_changed):
		EventBus.bus_camera_mode_changed.connect(_on_bus_camera_mode_changed)
	if not EventBus.bus_telemetry_updated.is_connected(_on_bus_telemetry_updated):
		EventBus.bus_telemetry_updated.connect(_on_bus_telemetry_updated)
	if not EventBus.time_of_day_changed.is_connected(_on_time_of_day_changed):
		EventBus.time_of_day_changed.connect(_on_time_of_day_changed)
	if not EventBus.settings_changed.is_connected(_on_settings_changed):
		EventBus.settings_changed.connect(_on_settings_changed)
	if EventBus.has_signal("language_changed") and not EventBus.language_changed.is_connected(_on_language_changed):
		EventBus.language_changed.connect(_on_language_changed)
	if EventBus.has_signal("player_profile_updated") and not EventBus.player_profile_updated.is_connected(_on_player_profile_updated):
		EventBus.player_profile_updated.connect(_on_player_profile_updated)


func _disconnect_signals() -> void:
	if EventBus == null:
		return
	if EventBus.bus_speed_changed.is_connected(_on_bus_speed_changed):
		EventBus.bus_speed_changed.disconnect(_on_bus_speed_changed)
	if EventBus.bus_drivetrain_changed.is_connected(_on_bus_drivetrain_changed):
		EventBus.bus_drivetrain_changed.disconnect(_on_bus_drivetrain_changed)
	if EventBus.bus_fuel_changed.is_connected(_on_bus_fuel_changed):
		EventBus.bus_fuel_changed.disconnect(_on_bus_fuel_changed)
	if EventBus.bus_lights_changed.is_connected(_on_bus_lights_changed):
		EventBus.bus_lights_changed.disconnect(_on_bus_lights_changed)
	if EventBus.bus_wipers_changed.is_connected(_on_bus_wipers_changed):
		EventBus.bus_wipers_changed.disconnect(_on_bus_wipers_changed)
	if EventBus.bus_doors_state_changed.is_connected(_on_bus_doors_state_changed):
		EventBus.bus_doors_state_changed.disconnect(_on_bus_doors_state_changed)
	if EventBus.bus_luggage_doors_changed.is_connected(_on_bus_luggage_doors_changed):
		EventBus.bus_luggage_doors_changed.disconnect(_on_bus_luggage_doors_changed)
	if EventBus.bus_kneeling_changed.is_connected(_on_bus_kneeling_changed):
		EventBus.bus_kneeling_changed.disconnect(_on_bus_kneeling_changed)
	if EventBus.bus_camera_mode_changed.is_connected(_on_bus_camera_mode_changed):
		EventBus.bus_camera_mode_changed.disconnect(_on_bus_camera_mode_changed)
	if EventBus.bus_telemetry_updated.is_connected(_on_bus_telemetry_updated):
		EventBus.bus_telemetry_updated.disconnect(_on_bus_telemetry_updated)
	if EventBus.time_of_day_changed.is_connected(_on_time_of_day_changed):
		EventBus.time_of_day_changed.disconnect(_on_time_of_day_changed)
	if EventBus.settings_changed.is_connected(_on_settings_changed):
		EventBus.settings_changed.disconnect(_on_settings_changed)
	if EventBus.has_signal("language_changed") and EventBus.language_changed.is_connected(_on_language_changed):
		EventBus.language_changed.disconnect(_on_language_changed)
	if EventBus.has_signal("player_profile_updated") and EventBus.player_profile_updated.is_connected(_on_player_profile_updated):
		EventBus.player_profile_updated.disconnect(_on_player_profile_updated)


func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_SIZE_CHANGED:
		_update_layout()
	elif what == NOTIFICATION_VISIBILITY_CHANGED and visible:
		_refresh_pip_mirror()
		_mark_static_dirty()
		_mark_dynamic_dirty()


func _compute_safe_margins(vp: Vector2) -> Vector4:
	# Strictly guard DisplayServer.get_display_safe_area() to mobile so desktop 1280x720
	# never adds false work-area margins (SCEN-v0.1.6-P2-01).
	if not OS.has_feature("mobile"):
		return Vector4.ZERO
	var win_size: Vector2i = DisplayServer.window_get_size()
	if win_size.x <= 0 or win_size.y <= 0:
		return Vector4.ZERO
	var safe: Rect2i = DisplayServer.get_display_safe_area()
	if safe.size.x <= 0 or safe.size.y <= 0:
		return Vector4.ZERO
	var sx: float = vp.x / float(win_size.x)
	var sy: float = vp.y / float(win_size.y)
	var left: float = clampf(float(safe.position.x) * sx, 0.0, vp.x * 0.12)
	var top: float = clampf(float(safe.position.y) * sy, 0.0, vp.y * 0.10)
	var right: float = clampf(float(win_size.x - safe.end.x) * sx, 0.0, vp.x * 0.12)
	var bottom: float = clampf(float(win_size.y - safe.end.y) * sy, 0.0, vp.y * 0.10)
	return Vector4(left, top, right, bottom)


func _get_camera_rig() -> Node:
	if _bus == null or not is_instance_valid(_bus):
		return null
	if _bus.has_method("get_camera_rig"):
		var rig: Variant = _bus.call("get_camera_rig")
		if rig is Node and is_instance_valid(rig):
			return rig as Node
	return null


func _is_en() -> bool:
	return Localization != null and Localization.get_language() == Localization.LANG_EN


func _t(key: String, fallback: String) -> String:
	if Localization != null:
		var out: String = Localization.t(key)
		if out != key:
			return out
	return fallback


func _refresh_zone_label() -> void:
	if Localization != null:
		_zone_label = Localization.get_zone_label(_zone_id)
	else:
		match _zone_id:
			"bumps":
				_zone_label = "Đường Lồi Lõm"
			"mountain":
				_zone_label = "Dốc Đèo 10%"
			"highway":
				_zone_label = "Quốc Lộ 4 Làn"
			_:
				_zone_label = "Sân Bến Xe"


func _sync_clock_from_environment() -> void:
	var preset: int = GameConstants.TimePreset.DAY
	if _env_lighting != null and is_instance_valid(_env_lighting) and _env_lighting.has_method("get_time_preset"):
		preset = int(_env_lighting.call("get_time_preset"))
	elif ProfileState != null:
		preset = ProfileState.departure_time_preset
	match preset:
		GameConstants.TimePreset.SUNSET:
			_game_hour_24 = 17.75
		GameConstants.TimePreset.NIGHT:
			_game_hour_24 = 21.50
		_:
			_game_hour_24 = 10.20
	_clock_accum_sec = 0.0


func _get_clock_total_minutes() -> int:
	var total_m: int = int(floor(_game_hour_24 * 60.0)) + int(floor(_clock_accum_sec / 20.0))
	return posmod(total_m, 1440)


func _get_clock_text() -> String:
	var tm: int = _get_clock_total_minutes()
	@warning_ignore("integer_division")
	var hh: int = tm / 60
	var mm: int = tm % 60
	return "%02d:%02d" % [hh, mm]


func _is_left_stack_visible() -> bool:
	return (not _hud_clean_mode) or _clean_expand_left


func _is_right_stack_visible() -> bool:
	return (not _hud_clean_mode) or _clean_expand_right


func _refresh_pip_mirror() -> void:
	if _pip_panel == null or not is_instance_valid(_pip_panel) or _pip_tex_rect == null:
		return
	var mirrors_pref: bool = ProfileState.mirrors_enabled if ProfileState != null else true
	var pip_pref: bool = ProfileState.right_pip_mirror_enabled if ProfileState != null else false
	var show_pip: bool = visible and not _hud_hidden_for_modal and _is_cockpit_1p and mirrors_pref and pip_pref
	var cam_rig: Node = _get_camera_rig()
	if cam_rig != null and cam_rig.has_method("set_right_pip_enabled"):
		cam_rig.call("set_right_pip_enabled", pip_pref and mirrors_pref)
	if show_pip and cam_rig != null and cam_rig.has_method("is_right_mirror_rendering"):
		if not bool(cam_rig.call("is_right_mirror_rendering")):
			show_pip = false
	if show_pip and cam_rig != null and cam_rig.has_method("get_right_mirror_texture"):
		var tex_var: Variant = cam_rig.call("get_right_mirror_texture")
		if tex_var is Texture2D:
			_pip_tex_rect.texture = tex_var as Texture2D
			_pip_panel.visible = true
			return
	_pip_panel.visible = false
	if not show_pip:
		_pip_tex_rect.texture = null


func _update_layout() -> void:
	var vp: Vector2 = get_viewport_rect().size
	if vp.x <= 1.0 or vp.y <= 1.0:
		return
	_safe_margins = _compute_safe_margins(vp)

	var pad_l: float = maxf(14.0, _safe_margins.x + 10.0)
	var pad_top: float = maxf(10.0, _safe_margins.y + 8.0)
	var pad_r: float = maxf(14.0, _safe_margins.z + 10.0)
	var pad_b: float = maxf(12.0, _safe_margins.w + 10.0)
	var compact_aspect: bool = (vp.x / maxf(vp.y, 1.0)) < 1.90
	var hide_aux: bool = (ProfileState != null and ProfileState.hide_aux_hud_in_cockpit and _is_cockpit_1p)
	_steer_side_left = (ProfileState == null or ProfileState.steer_position != "right")

	# 1. Top-Left Control Cluster stacked vertically at left margin (end.x <= 68px -> 0.00% MirrorSurface_L overlap on 1280x720 & 1560x720!)
	var top_btn_sz: float = 40.0
	_rect_pause = Rect2(pad_l, pad_top, top_btn_sz, top_btn_sz)
	_rect_eye_clean = Rect2(pad_l, pad_top + top_btn_sz + 6.0, top_btn_sz, top_btn_sz)
	_rect_clock = Rect2(pad_l, pad_top + (top_btn_sz + 6.0) * 2.0, 54.0, 20.0)

	# 2. Top-Right Live 2D Route Mini-Map (188x94) + right-rim Zoom +/- buttons
	var map_w: float = 188.0
	var map_h: float = 94.0
	var map_x: float = vp.x - pad_r - map_w
	_rect_minimap = Rect2(map_x, pad_top, map_w, map_h)
	_rect_minimap_hdr = Rect2(map_x, pad_top, map_w, 20.0)
	_rect_minimap_view = Rect2(map_x, pad_top + 20.0, map_w, map_h - 20.0)
	var zoom_sz: float = 24.0
	_rect_minimap_zoom_in = Rect2(_rect_minimap.end.x - zoom_sz - 4.0, _rect_minimap_view.position.y + 6.0, zoom_sz, zoom_sz)
	_rect_minimap_zoom_out = Rect2(_rect_minimap.end.x - zoom_sz - 4.0, _rect_minimap_view.end.y - zoom_sz - 6.0, zoom_sz, zoom_sz)

	# 3. Top-Center-Right Telemetry Strip (strictly RIGHT of MirrorSurface_L and LEFT of Mini-Map)
	var strip_w: float = 344.0
	var strip_h: float = 62.0
	var mirror_clear_x: float = maxf(pad_l + 98.0, 240.0 if compact_aspect else 380.0)
	var strip_x: float = maxf(mirror_clear_x, _rect_minimap.position.x - 10.0 - strip_w)
	strip_w = minf(strip_w, maxf(240.0, _rect_minimap.position.x - 10.0 - strip_x))
	_rect_cluster_pill = Rect2(strip_x, pad_top, strip_w, strip_h)

	# 4. Center-Top Alert / Toast Banner (strictly clear of MirrorSurface_L, TelemetryOverlay Y>=84 & Telemetry Strip)
	var banner_left: float = mirror_clear_x + 8.0
	var banner_avail_w: float = maxf(210.0, _rect_cluster_pill.position.x - 12.0 - banner_left)
	var banner_w: float = minf(420.0, banner_avail_w)
	var banner_x: float = banner_left + (banner_avail_w - banner_w) * 0.5
	_rect_banner = Rect2(banner_x, pad_top + 12.0, banner_w, 34.0)

	# 5. Optional Right PiP Mirror Panel (116x172 docked left of Mini-Map below Telemetry Strip)
	var pip_w: float = 116.0
	var pip_h: float = 172.0
	_rect_pip_mirror = Rect2(_rect_minimap.position.x - pip_w - 8.0, _rect_cluster_pill.end.y + 8.0, pip_w, pip_h)
	if _pip_panel != null and is_instance_valid(_pip_panel):
		_pip_panel.position = _rect_pip_mirror.position
		_pip_panel.size = _rect_pip_mirror.size

	# 6. Steering + Turn Arrows & Pedals + Shifter (mirrored cleanly when steer_position == "right")
	#    SCEN-v0.1.16-P1-01: On 16:9 (<1.90) Right-Hand Steering, compact wheel/arrows/gyro & turn pills
	#    strictly into X >= 1130 (even with grow(10) slop >= 1120) / Y >= 572 so ALL 8 1P 3D Btn_* switches
	#    (up to Btn_Retarder @ 1106,544) stay 100% clear with 0/8 overlap & 8/8 Ray-OBB passthrough hits!
	var compact_right_steer: bool = compact_aspect and (not _steer_side_left)
	var steer_size: float = 136.0 if compact_right_steer else clampf(vp.y * 0.258, 166.0, 192.0)
	var steer_y: float = vp.y - pad_b - steer_size
	var steer_x: float = (pad_l + 4.0) if _steer_side_left else (vp.x - pad_r - steer_size - (0.0 if compact_right_steer else 4.0))
	_rect_steer_box = Rect2(steer_x, steer_y, steer_size, steer_size)

	var btn_pad_gap: float = 8.0 if compact_right_steer else 10.0
	var btn_pad_w: float = (steer_size - btn_pad_gap) * 0.5
	var btn_pad_h: float = 92.0 if compact_right_steer else 100.0
	var btn_pad_y: float = _rect_steer_box.end.y - btn_pad_h
	_rect_btn_steer_l = Rect2(steer_x, btn_pad_y, btn_pad_w, btn_pad_h)
	_rect_btn_steer_r = Rect2(steer_x + btn_pad_w + btn_pad_gap, btn_pad_y, btn_pad_w, btn_pad_h)

	var gyro_bar_h: float = 66.0 if compact_right_steer else 74.0
	var gyro_cal_h: float = 34.0 if compact_right_steer else 38.0
	_rect_gyro_bar = Rect2(steer_x, _rect_steer_box.end.y - gyro_bar_h, steer_size, gyro_bar_h)
	_rect_gyro_cal = Rect2(steer_x, _rect_gyro_bar.position.y - gyro_cal_h - 8.0, steer_size, gyro_cal_h)

	var turn_w: float = 56.0 if compact_right_steer else 52.0
	var turn_h: float = 32.0 if compact_right_steer else 34.0
	var turn_y: float = (steer_y - turn_h - 12.0) if compact_right_steer else (steer_y - turn_h - 6.0)
	var turn_inset: float = 0.0 if compact_right_steer else 8.0
	_rect_turn_l = Rect2(steer_x + turn_inset, turn_y, turn_w, turn_h)
	_rect_turn_r = Rect2(steer_x + steer_size - turn_inset - turn_w, turn_y, turn_w, turn_h)

	# Bottom Pedals (BUSSID wider square-ish Brake + taller tapered Gas) & Shifter:
	# Strictly Y >= 580 on 1280x720 -> 0/8 overlap with 1P 3D Btn_* switches [X=870..1120, Y=445..575]!
	var gas_w: float = 66.0 if compact_aspect else 72.0
	var gas_h: float = 124.0 if compact_aspect else 132.0
	var brake_w: float = 84.0 if compact_aspect else 90.0
	var brake_h: float = 98.0 if compact_aspect else 104.0
	var pedal_gap: float = 12.0 if compact_aspect else 14.0
	var gear_w: float = 50.0 if compact_aspect else 56.0
	var gear_gap: float = 10.0 if compact_aspect else 12.0
	var shifter_h: float = gas_h
	var shifter_top: float = vp.y - pad_b - shifter_h

	var gas_x: float = 0.0
	var brake_x: float = 0.0
	var gear_x: float = 0.0
	var am_x: float = 0.0
	var am_w: float = 66.0
	if _steer_side_left:
		gas_x = vp.x - pad_r - gas_w
		brake_x = gas_x - pedal_gap - brake_w
		gear_x = brake_x - gear_gap - gear_w
		# A/M toggle sits strictly at X >= 1122 & Y = 580..604 on 1280x720 (0 overlap with 3D switches!)
		am_x = brake_x + brake_w - am_w
	else:
		brake_x = pad_l
		gas_x = brake_x + brake_w + pedal_gap
		gear_x = gas_x + gas_w + gear_gap
		am_x = brake_x

	_rect_gas = Rect2(gas_x, vp.y - pad_b - gas_h, gas_w, gas_h)
	_rect_brake = Rect2(brake_x, vp.y - pad_b - brake_h, brake_w, brake_h)
	_rect_am_toggle = Rect2(am_x, _rect_brake.position.y - 30.0, am_w, 24.0)

	_rect_auto_gears.clear()
	var slot_gap: float = 4.0
	var slot_h: float = (shifter_h - slot_gap * 3.0) / 4.0
	for i: int in range(4):
		_rect_auto_gears.append(Rect2(gear_x, shifter_top + float(i) * (slot_h + slot_gap), gear_w, slot_h))

	var man_disp_h: float = 28.0 if compact_aspect else 32.0
	var man_btn_h: float = (shifter_h - man_disp_h - 8.0) * 0.5
	_rect_manual_up = Rect2(gear_x, shifter_top, gear_w, man_btn_h)
	_rect_manual_disp = Rect2(gear_x, shifter_top + man_btn_h + 4.0, gear_w, man_disp_h)
	_rect_manual_down = Rect2(gear_x, shifter_top + man_btn_h + man_disp_h + 8.0, gear_w, man_btn_h)

	# 7. Left Vertical Tactile Circular Action Stack (above Turn Arrows / Bottom-Left Pedals, cleanly below _rect_clock)
	var circ: float = 38.0
	var cgap: float = 6.0
	var left_anchor_y: float = (turn_y if _steer_side_left else _rect_am_toggle.position.y) - 8.0
	var row3_y: float = left_anchor_y - circ
	var row2_y: float = row3_y - circ - cgap
	var row1_y: float = row2_y - circ - cgap

	_rect_clean_drawer_left = Rect2(pad_l, row3_y - 1.0, 40.0, 40.0)
	_rect_rescue = Rect2(pad_l, row1_y, circ, circ)
	_rect_mirror = Rect2(pad_l + circ + cgap, row1_y, circ, circ)
	_rect_lights = Rect2() if hide_aux else Rect2(pad_l, row2_y, circ, circ)
	_rect_hazard = Rect2(pad_l + (0.0 if hide_aux else (circ + cgap)), row2_y, circ, circ)

	if _rect_horn_btns.size() != 3:
		_rect_horn_btns = [Rect2(), Rect2(), Rect2()]
	var horn_base_x: float = pad_l + (46.0 if (_hud_clean_mode and _clean_expand_left) else 0.0)
	if _horn_row_expanded:
		for hi: int in range(3):
			_rect_horn_btns[hi] = Rect2(horn_base_x + float(hi) * (circ + cgap), row3_y, circ, circ)
		_rect_horn_toggle = Rect2(horn_base_x + 3.0 * (circ + cgap), row3_y + 5.0, 28.0, 28.0)
		_rect_horn = _rect_horn_btns[clampi(_selected_horn_idx, 0, 2)]
	else:
		_rect_horn_btns[0] = Rect2(horn_base_x, row3_y, circ, circ)
		_rect_horn_btns[1] = Rect2()
		_rect_horn_btns[2] = Rect2()
		_rect_horn_toggle = Rect2(horn_base_x + circ + cgap, row3_y + 5.0, 28.0, 28.0)
		_rect_horn = _rect_horn_btns[0]

	# 8. Right Upper Tactile Circular Action Stack (directly below Mini-Map, Y = 112..238 -> 207+ px above 3D switches!)
	var r_y1: float = _rect_minimap.end.y + 8.0
	var r_y2: float = r_y1 + circ + cgap
	var r_y3: float = r_y2 + circ + cgap
	var r_col_w: float = 4.0 * circ + 3.0 * cgap
	var r_x0: float = vp.x - pad_r - r_col_w

	_rect_clean_drawer_right = Rect2(vp.x - pad_r - 40.0, r_y1, 40.0, 40.0)

	# Row 1: Camera (1/5), Handbrake (!), Wiper, Retarder (R0-R3)
	_rect_camera = Rect2(r_x0, r_y1, circ, circ)
	_rect_parking = Rect2(r_x0 + (circ + cgap), r_y1, circ, circ)
	_rect_wiper = Rect2(r_x0 + (circ + cgap) * 2.0, r_y1, circ, circ)
	_rect_retarder = Rect2(r_x0 + (circ + cgap) * 3.0, r_y1, circ, circ)

	# Row 2 (expandable): Front Door, 6 Luggage Bays, Kneel, Quick-Look Right
	var show_row2: bool = _right_drawer_expanded and (not hide_aux)
	if show_row2:
		_rect_door_front = Rect2(r_x0, r_y2, circ, circ)
		_rect_luggage = Rect2(r_x0 + (circ + cgap), r_y2, circ, circ)
		_rect_kneel = Rect2(r_x0 + (circ + cgap) * 2.0, r_y2, circ, circ)
		_rect_quick_look = Rect2(r_x0 + (circ + cgap) * 3.0, r_y2, circ, circ)
	else:
		_rect_door_front = Rect2()
		_rect_luggage = Rect2()
		_rect_kneel = Rect2()
		_rect_quick_look = Rect2(r_x0 + (circ + cgap) * 1.0, r_y2, circ, circ) if hide_aux else Rect2()

	# Row 3 (or Row 2 when collapsed): Telemetry (F3) + Drawer Toggle Chevron
	var util_y: float = r_y3 if show_row2 else r_y2
	_rect_telemetry = Rect2(r_x0 + (circ + cgap) * 2.0, util_y, circ, circ)
	_rect_right_drawer_toggle = Rect2(r_x0 + (circ + cgap) * 3.0, util_y, circ, circ)

	_rect_top_bar = Rect2(r_x0, r_y1, r_col_w, (util_y + circ) - r_y1)
	_top_btn_rects = {
		"door_front": _rect_door_front,
		"luggage": _rect_luggage,
		"kneel": _rect_kneel,
		"camera": _rect_camera,
		"rescue": _rect_rescue,
		"telemetry": _rect_telemetry,
		"settings": _rect_pause,
	}

	_drawn_hide_aux = hide_aux
	_refresh_pip_mirror()
	_mark_static_dirty()
	_mark_dynamic_dirty()


func _sync_from_profile() -> void:
	if ProfileState != null:
		_gearbox_mode = ProfileState.gearbox_mode
		_hud_clean_mode = ProfileState.hud_clean_mode
		_selected_horn_idx = clampi(ProfileState.selected_horn_idx, 0, 2)
		_active_horn_id = HORN_IDS[_selected_horn_idx]
		_fuel_liters = clampf(ProfileState.fuel_fill_ratio, 0.05, 1.0) * _max_fuel_liters
	_refresh_pip_mirror()
	_update_layout()


func _get_camera_index_label(mode_id: String) -> String:
	var u: String = mode_id.to_upper()
	if u.contains("COCKPIT") or u.contains("1P"):
		return "1/5"
	if u.contains("FAR"):
		return "3/5"
	if u.contains("ORBIT"):
		return "4/5"
	if u.contains("REVERSE") or u.contains("REV"):
		return "5/5"
	return "2/5"


func _get_steer_sensitivity_mult() -> float:
	var sens: float = ProfileState.steer_sensitivity if ProfileState != null else 0.50
	sens = clampf(sens, 0.10, 1.00)
	if sens <= 0.50:
		return lerpf(0.55, 1.00, (sens - 0.10) / 0.40)
	return lerpf(1.00, 1.55, (sens - 0.50) / 0.50)


func _clear_active_touches() -> void:
	_active_fingers.clear()
	_pressed_btn_id = ""
	_touch_steer_active = false
	_touch_btn_left = false
	_touch_btn_right = false
	_touch_steer = 0.0
	_gyro_steer = 0.0
	_key_steer = 0.0
	_final_steer = 0.0
	_touch_throttle = 0.0
	_touch_brake = 0.0
	_key_throttle = 0.0
	_key_brake = 0.0
	_final_throttle = 0.0
	_final_brake = 0.0
	_touch_horn_active = false
	_key_horn_active = false
	_quick_look_hold_touch = false
	_quick_look_hold_key = false
	_quick_look_toggled = false
	if _sent_horn_active:
		_emit_horn_state(false, _sent_horn_id)
	if _sent_quick_look_dir != 0:
		_sent_quick_look_dir = 0
		var cam_rig: Node = _get_camera_rig()
		if cam_rig != null and cam_rig.has_method("set_quick_look"):
			cam_rig.call("set_quick_look", 0)


func _emit_horn_state(active: bool, horn_id: String) -> void:
	if _sent_horn_active == active and _sent_horn_id == horn_id:
		return
	if _sent_horn_active and active and _sent_horn_id != horn_id:
		# Release prior horn tone cleanly before switching to the new tone
		_call_bus("set_horn_active", [false, _sent_horn_id])
		if (_bus == null or not is_instance_valid(_bus)) and EventBus != null:
			EventBus.bus_horn_triggered.emit(_sent_horn_id, false)
	_sent_horn_active = active
	_sent_horn_id = horn_id
	if _bus != null and is_instance_valid(_bus) and _bus.has_method("set_horn_active"):
		_bus.call("set_horn_active", active, horn_id)
	elif EventBus != null:
		EventBus.bus_horn_triggered.emit(horn_id, active)


func _process(delta: float) -> void:
	var paused_now: bool = get_tree().paused or _hud_hidden_for_modal
	if paused_now != _was_paused:
		_was_paused = paused_now
		if paused_now:
			_clear_active_touches()
			if _bus != null and is_instance_valid(_bus) and _bus.has_method("set_control_inputs"):
				_bus.call("set_control_inputs", 0.0, 0.0, 0.0)
	if paused_now:
		return

	var dt: float = clampf(delta, 0.0, 0.1)
	_blink_time += dt
	_clock_accum_sec += dt
	if _toast_timer > 0.0:
		_toast_timer = maxf(0.0, _toast_timer - dt)

	_update_driving_inputs(dt)
	if visible:
		_check_and_queue_dirty_layers()


func _sample_gyro_raw_tilt() -> float:
	var g: Vector3 = Input.get_gravity()
	if g.length_squared() < 0.01:
		g = Input.get_accelerometer()
	if g.length_squared() < 0.01:
		return 0.0
	if OS.has_feature("mobile"):
		var orient: int = DisplayServer.screen_get_orientation()
		var sign_dir: float = -1.0 if orient == DisplayServer.SCREEN_REVERSE_LANDSCAPE else 1.0
		return (g.y * sign_dir) / 6.2
	return g.x / 6.2


func _update_driving_inputs(dt: float) -> void:
	var steer_mode: int = ProfileState.steering_mode if ProfileState != null else GameConstants.SteeringMode.WHEEL
	var sens_mult: float = _get_steer_sensitivity_mult()

	# 1. Desktop Keyboard analog polling
	var kb_steer_target: float = 0.0
	if Input.is_key_pressed(KEY_A) or Input.is_key_pressed(KEY_LEFT):
		kb_steer_target -= 1.0
	if Input.is_key_pressed(KEY_D) or Input.is_key_pressed(KEY_RIGHT):
		kb_steer_target += 1.0
	var kb_steer_rate: float = 5.5 if absf(kb_steer_target) > 0.01 else 6.0
	_key_steer = move_toward(_key_steer, kb_steer_target, kb_steer_rate * dt)

	var kb_gas_target: float = 1.0 if (Input.is_key_pressed(KEY_W) or Input.is_key_pressed(KEY_UP)) else 0.0
	var kb_brk_target: float = 1.0 if (Input.is_key_pressed(KEY_S) or Input.is_key_pressed(KEY_DOWN)) else 0.0
	_key_throttle = move_toward(_key_throttle, kb_gas_target, 5.5 * dt)
	_key_brake = move_toward(_key_brake, kb_brk_target, 7.0 * dt)

	var prev_key_horn: bool = _key_horn_active
	_key_horn_active = Input.is_key_pressed(KEY_H)
	if _key_horn_active and not prev_key_horn:
		_active_horn_id = HORN_IDS[clampi(_selected_horn_idx, 0, 2)]
	_quick_look_hold_key = Input.is_key_pressed(KEY_TAB)

	# 2. Mobile Steering Mode resolution (v0.1.15 heavy-coach feel + v0.1.16 sensitivity curve)
	var mobile_steer: float = 0.0
	if steer_mode == GameConstants.SteeringMode.WHEEL:
		if not _touch_steer_active:
			_touch_steer = move_toward(_touch_steer, 0.0, 2.6 * dt)
		mobile_steer = _touch_steer
	elif steer_mode == GameConstants.SteeringMode.BUTTONS:
		var btn_target: float = 0.0
		if _touch_btn_left:
			btn_target -= 1.0
		if _touch_btn_right:
			btn_target += 1.0
		var rate: float = (3.2 * sens_mult) if absf(btn_target) > 0.01 else (4.2 * clampf(sens_mult, 0.85, 1.25))
		_touch_steer = move_toward(_touch_steer, btn_target, rate * dt)
		mobile_steer = _touch_steer
	else:
		var g: Vector3 = Input.get_gravity()
		if g.length_squared() < 0.01:
			g = Input.get_accelerometer()
		if g.length_squared() > 0.01:
			var raw_tilt: float = clampf((_sample_gyro_raw_tilt() - _gyro_zero_offset) * sens_mult, -1.0, 1.0)
			if absf(raw_tilt) < 0.04:
				raw_tilt = 0.0
			_gyro_steer = lerpf(_gyro_steer, raw_tilt, clampf(dt * 10.0, 0.0, 1.0))
		else:
			_gyro_steer = move_toward(_gyro_steer, 0.0, 4.0 * dt)
		mobile_steer = _gyro_steer

	if absf(kb_steer_target) > 0.01 or absf(_key_steer) > 0.02:
		_final_steer = clampf(mobile_steer + _key_steer, -1.0, 1.0)
	else:
		_final_steer = clampf(mobile_steer, -1.0, 1.0)

	_final_throttle = clampf(maxf(_touch_throttle, _key_throttle), 0.0, 1.0)
	_final_brake = clampf(maxf(_touch_brake, _key_brake), 0.0, 1.0)

	if _bus != null and is_instance_valid(_bus) and _bus.has_method("set_control_inputs"):
		_bus.call("set_control_inputs", _final_throttle, _final_brake, _final_steer)

	var desired_horn: bool = _touch_horn_active or _key_horn_active
	if desired_horn != _sent_horn_active or (desired_horn and _active_horn_id != _sent_horn_id):
		_emit_horn_state(desired_horn, _active_horn_id)

	var desired_look: int = 1 if (_quick_look_hold_touch or _quick_look_hold_key or _quick_look_toggled) else 0
	if desired_look != _sent_quick_look_dir:
		_sent_quick_look_dir = desired_look
		var cam_rig: Node = _get_camera_rig()
		if cam_rig != null and cam_rig.has_method("set_quick_look"):
			cam_rig.call("set_quick_look", _sent_quick_look_dir)


func _input(event: InputEvent) -> void:
	if event is InputEventKey:
		var kev: InputEventKey = event as InputEventKey
		if kev.pressed and not kev.echo and kev.keycode == KEY_ESCAPE:
			if EventBus != null:
				EventBus.request_pause_toggle.emit()
			get_viewport().set_input_as_handled()
			return

	if get_tree().paused or not visible or _hud_hidden_for_modal:
		return

	if event is InputEventScreenTouch:
		var tev: InputEventScreenTouch = event as InputEventScreenTouch
		if tev.pressed:
			_on_pointer_down(tev.index, tev.position)
		else:
			_on_pointer_up(tev.index, tev.position)
		return

	if event is InputEventScreenDrag:
		var dev: InputEventScreenDrag = event as InputEventScreenDrag
		_on_pointer_move(dev.index, dev.position, dev.relative)
		return

	# Guarded desktop Mouse handling — STRICTLY reject iOS/Android emulated mouse events!
	if event is InputEventMouseButton:
		var mev: InputEventMouseButton = event as InputEventMouseButton
		if mev.device == InputEvent.DEVICE_ID_EMULATION:
			return
		if mev.button_index == MOUSE_BUTTON_LEFT:
			if mev.pressed:
				_on_pointer_down(MOUSE_FINGER_ID, mev.position)
			else:
				_on_pointer_up(MOUSE_FINGER_ID, mev.position)
		return

	if event is InputEventMouseMotion:
		var mmev: InputEventMouseMotion = event as InputEventMouseMotion
		if mmev.device == InputEvent.DEVICE_ID_EMULATION:
			return
		if _active_fingers.has(MOUSE_FINGER_ID):
			_on_pointer_move(MOUSE_FINGER_ID, mmev.position, mmev.relative)
		return


func _unhandled_key_input(event: InputEvent) -> void:
	if get_tree().paused or _hud_hidden_for_modal:
		return
	if not (event is InputEventKey):
		return
	var kev: InputEventKey = event as InputEventKey
	if not kev.pressed or kev.echo:
		return

	match kev.keycode:
		KEY_SPACE:
			_call_bus("toggle_parking_brake")
		KEY_C:
			_cycle_camera_mode()
		KEY_O:
			_on_btn_door_front()
		KEY_U:
			_on_btn_luggage()
		KEY_N:
			_on_btn_kneel()
		KEY_R:
			_step_retarder(1)
		KEY_F:
			_step_retarder(-1)
		KEY_B:
			_cycle_retarder()
		KEY_T:
			_shift_gear_step(1)
		KEY_G:
			_shift_gear_step(-1)
		KEY_P:
			_call_bus("set_auto_gear", [GameConstants.AutoGear.PARK])
		KEY_1:
			_toggle_gearbox_mode_and_save()
		KEY_L:
			_call_bus("toggle_headlights")
		KEY_K:
			_call_bus("toggle_high_beam")
		KEY_Q:
			_toggle_turn_signal(-1)
		KEY_E:
			_toggle_turn_signal(1)
		KEY_X:
			_call_bus("toggle_hazard")
		KEY_V:
			_call_bus("cycle_wipers")
		KEY_Z:
			_on_btn_toggle_clean_hud()
		KEY_F3:
			_on_btn_telemetry()
		KEY_BACKSPACE:
			_on_btn_rescue()


func _hit_circle(rect: Rect2, pos: Vector2, pad: float = 3.0) -> bool:
	if rect.size.x <= 1.0 or rect.size.y <= 1.0:
		return false
	return rect.grow(pad).has_point(pos)


func _on_pointer_down(finger_id: int, pos: Vector2) -> void:
	# 1. Top-Left Pause & Eye-Slash Clean/Ghost HUD Toggle
	if _hit_circle(_rect_pause, pos, 4.0):
		_pressed_btn_id = "pause"
		_active_fingers[finger_id] = {"role": "ui_btn"}
		GameTheme.emit_ui_sfx("ui_click")
		if EventBus != null:
			EventBus.request_pause_toggle.emit()
		get_viewport().set_input_as_handled()
		return
	if _hit_circle(_rect_eye_clean, pos, 4.0):
		_pressed_btn_id = "eye_clean"
		_active_fingers[finger_id] = {"role": "ui_btn"}
		_on_btn_toggle_clean_hud()
		get_viewport().set_input_as_handled()
		return

	# 2. Top-Right Mini-Map Zoom +/- & Mini-Map tap absorb
	if _hit_circle(_rect_minimap_zoom_in, pos, 4.0):
		_pressed_btn_id = "zoom_in"
		_active_fingers[finger_id] = {"role": "ui_btn"}
		_adjust_minimap_zoom(0.25)
		get_viewport().set_input_as_handled()
		return
	if _hit_circle(_rect_minimap_zoom_out, pos, 4.0):
		_pressed_btn_id = "zoom_out"
		_active_fingers[finger_id] = {"role": "ui_btn"}
		_adjust_minimap_zoom(-0.25)
		get_viewport().set_input_as_handled()
		return
	if _rect_minimap.has_point(pos) or _rect_cluster_pill.has_point(pos) or _rect_clock.has_point(pos):
		_active_fingers[finger_id] = {"role": "consumed"}
		get_viewport().set_input_as_handled()
		return

	# 3. Clean Mode Left & Right Drawer Expand/Collapse Buttons
	if _hud_clean_mode and _hit_circle(_rect_clean_drawer_left, pos, 4.0):
		_clean_expand_left = not _clean_expand_left
		GameTheme.emit_ui_sfx("ui_click")
		_active_fingers[finger_id] = {"role": "consumed"}
		_update_layout()
		get_viewport().set_input_as_handled()
		return
	if _hud_clean_mode and (not _clean_expand_right) and _hit_circle(_rect_clean_drawer_right, pos, 4.0):
		_clean_expand_right = true
		GameTheme.emit_ui_sfx("ui_click")
		_active_fingers[finger_id] = {"role": "consumed"}
		_update_layout()
		get_viewport().set_input_as_handled()
		return

	# 4. Steering Controls (Wheel / Buttons / Tilt Gyro)
	var steer_mode: int = ProfileState.steering_mode if ProfileState != null else GameConstants.SteeringMode.WHEEL
	if steer_mode == GameConstants.SteeringMode.WHEEL and _rect_steer_box.grow(10.0).has_point(pos):
		var wc: Vector2 = _rect_steer_box.get_center()
		var off: Vector2 = pos - wc
		var use_angle: bool = off.length() >= 22.0
		_active_fingers[finger_id] = {
			"role": "wheel",
			"start_pos": pos,
			"last_pos": pos,
			"start_steer": _touch_steer,
			"prev_angle": atan2(off.y, off.x),
			"use_angle": use_angle,
		}
		_touch_steer_active = true
		get_viewport().set_input_as_handled()
		return
	elif steer_mode == GameConstants.SteeringMode.BUTTONS:
		if _rect_btn_steer_l.grow(6.0).has_point(pos):
			_active_fingers[finger_id] = {"role": "steer_l"}
			_touch_btn_left = true
			get_viewport().set_input_as_handled()
			return
		if _rect_btn_steer_r.grow(6.0).has_point(pos):
			_active_fingers[finger_id] = {"role": "steer_r"}
			_touch_btn_right = true
			get_viewport().set_input_as_handled()
			return
	elif steer_mode == GameConstants.SteeringMode.TILT_GYRO:
		if _rect_gyro_cal.has_point(pos):
			_calibrate_gyro_zero()
			_active_fingers[finger_id] = {"role": "consumed"}
			get_viewport().set_input_as_handled()
			return

	# 5. Turn Signal Arrow Pills (always accessible in both Full & Clean mode)
	if _rect_turn_l.grow(3.0).has_point(pos):
		GameTheme.emit_ui_sfx("ui_click")
		_toggle_turn_signal(-1)
		_active_fingers[finger_id] = {"role": "consumed"}
		get_viewport().set_input_as_handled()
		return
	if _rect_turn_r.grow(3.0).has_point(pos):
		GameTheme.emit_ui_sfx("ui_click")
		_toggle_turn_signal(1)
		_active_fingers[finger_id] = {"role": "consumed"}
		get_viewport().set_input_as_handled()
		return

	# 6. Left Vertical Circular Action Stack (when visible)
	if _is_left_stack_visible():
		if _hit_circle(_rect_rescue, pos):
			_pressed_btn_id = "rescue"
			_active_fingers[finger_id] = {"role": "ui_btn"}
			GameTheme.emit_ui_sfx("ui_click")
			_on_btn_rescue()
			get_viewport().set_input_as_handled()
			return
		if _hit_circle(_rect_mirror, pos):
			_pressed_btn_id = "mirror"
			_active_fingers[finger_id] = {"role": "ui_btn"}
			_on_btn_mirrors()
			get_viewport().set_input_as_handled()
			return
		if _hit_circle(_rect_lights, pos):
			_pressed_btn_id = "lights"
			_active_fingers[finger_id] = {"role": "ui_btn"}
			GameTheme.emit_ui_sfx("ui_click")
			_on_btn_lights()
			get_viewport().set_input_as_handled()
			return
		if _hit_circle(_rect_hazard, pos):
			_pressed_btn_id = "hazard"
			_active_fingers[finger_id] = {"role": "ui_btn"}
			GameTheme.emit_ui_sfx("ui_click")
			_call_bus("toggle_hazard")
			get_viewport().set_input_as_handled()
			return
		if _hit_circle(_rect_horn_toggle, pos, 4.0):
			_horn_row_expanded = not _horn_row_expanded
			GameTheme.emit_ui_sfx("ui_click")
			_active_fingers[finger_id] = {"role": "consumed"}
			_update_layout()
			get_viewport().set_input_as_handled()
			return
		if _horn_row_expanded:
			for hi: int in range(3):
				if _hit_circle(_rect_horn_btns[hi], pos):
					_select_and_press_horn(finger_id, hi)
					get_viewport().set_input_as_handled()
					return
		elif _hit_circle(_rect_horn, pos, 4.0):
			_select_and_press_horn(finger_id, _selected_horn_idx)
			get_viewport().set_input_as_handled()
			return

	# 7. Right Upper Circular Action Stack (when visible)
	if _is_right_stack_visible():
		if _hit_circle(_rect_camera, pos):
			_pressed_btn_id = "camera"
			_active_fingers[finger_id] = {"role": "ui_btn"}
			GameTheme.emit_ui_sfx("ui_click")
			_cycle_camera_mode()
			get_viewport().set_input_as_handled()
			return
		if _hit_circle(_rect_parking, pos):
			_pressed_btn_id = "parking"
			_active_fingers[finger_id] = {"role": "ui_btn"}
			GameTheme.emit_ui_sfx("ui_toggle")
			_call_bus("toggle_parking_brake")
			get_viewport().set_input_as_handled()
			return
		if _hit_circle(_rect_wiper, pos):
			_pressed_btn_id = "wiper"
			_active_fingers[finger_id] = {"role": "ui_btn"}
			GameTheme.emit_ui_sfx("ui_click")
			_call_bus("cycle_wipers")
			get_viewport().set_input_as_handled()
			return
		if _hit_circle(_rect_retarder, pos):
			_pressed_btn_id = "retarder"
			_active_fingers[finger_id] = {"role": "ui_btn"}
			GameTheme.emit_ui_sfx("ui_click")
			_cycle_retarder()
			get_viewport().set_input_as_handled()
			return
		if _hit_circle(_rect_door_front, pos):
			_pressed_btn_id = "door_front"
			_active_fingers[finger_id] = {"role": "ui_btn"}
			GameTheme.emit_ui_sfx("ui_click")
			_on_btn_door_front()
			get_viewport().set_input_as_handled()
			return
		if _hit_circle(_rect_luggage, pos):
			_pressed_btn_id = "luggage"
			_active_fingers[finger_id] = {"role": "ui_btn"}
			GameTheme.emit_ui_sfx("ui_click")
			_on_btn_luggage()
			get_viewport().set_input_as_handled()
			return
		if _hit_circle(_rect_kneel, pos):
			_pressed_btn_id = "kneel"
			_active_fingers[finger_id] = {"role": "ui_btn"}
			GameTheme.emit_ui_sfx("ui_click")
			_on_btn_kneel()
			get_viewport().set_input_as_handled()
			return
		if _hit_circle(_rect_quick_look, pos):
			_active_fingers[finger_id] = {
				"role": "quick_look",
				"start_time_ms": Time.get_ticks_msec(),
				"was_toggled": _quick_look_toggled,
			}
			_quick_look_hold_touch = true
			get_viewport().set_input_as_handled()
			return
		if _hit_circle(_rect_telemetry, pos):
			_pressed_btn_id = "telemetry"
			_active_fingers[finger_id] = {"role": "ui_btn"}
			GameTheme.emit_ui_sfx("ui_toggle")
			_on_btn_telemetry()
			get_viewport().set_input_as_handled()
			return
		if _hit_circle(_rect_right_drawer_toggle, pos):
			GameTheme.emit_ui_sfx("ui_click")
			if _hud_clean_mode and _clean_expand_right:
				_clean_expand_right = false
			else:
				_right_drawer_expanded = not _right_drawer_expanded
			_active_fingers[finger_id] = {"role": "consumed"}
			_update_layout()
			get_viewport().set_input_as_handled()
			return

	# 8. Pedals (Simultaneous Multi-Touch Analog Vertical Swipe 0.18 -> 1.00)
	if _rect_gas.grow(8.0).has_point(pos):
		_active_fingers[finger_id] = {"role": "gas"}
		_touch_throttle = _compute_analog_pedal(pos, _rect_gas)
		get_viewport().set_input_as_handled()
		return
	if _rect_brake.grow(8.0).has_point(pos):
		_active_fingers[finger_id] = {"role": "brake"}
		_touch_brake = _compute_analog_pedal(pos, _rect_brake)
		get_viewport().set_input_as_handled()
		return

	# 9. Gearbox A/M Toggle & Shifter Slots
	if _rect_am_toggle.grow(3.0).has_point(pos):
		GameTheme.emit_ui_sfx("ui_toggle")
		_toggle_gearbox_mode_and_save()
		_active_fingers[finger_id] = {"role": "consumed"}
		get_viewport().set_input_as_handled()
		return

	if _gearbox_mode == GameConstants.GearboxMode.AUTO:
		for idx: int in range(_rect_auto_gears.size()):
			if _rect_auto_gears[idx].has_point(pos):
				GameTheme.emit_ui_sfx("ui_click")
				_call_bus("set_auto_gear", [idx])
				_active_fingers[finger_id] = {"role": "consumed"}
				get_viewport().set_input_as_handled()
				return
	else:
		if _rect_manual_up.has_point(pos):
			GameTheme.emit_ui_sfx("ui_click")
			_shift_gear_step(1)
			_active_fingers[finger_id] = {"role": "consumed"}
			get_viewport().set_input_as_handled()
			return
		if _rect_manual_down.has_point(pos):
			GameTheme.emit_ui_sfx("ui_click")
			_shift_gear_step(-1)
			_active_fingers[finger_id] = {"role": "consumed"}
			get_viewport().set_input_as_handled()
			return

	# 10. Non-HUD Viewport Area -> Camera Drag (>10px) or 1P Cockpit / Orbit Exterior Tap
	_active_fingers[finger_id] = {
		"role": "camera_look",
		"start_pos": pos,
		"start_time_ms": Time.get_ticks_msec(),
		"drag_dist": 0.0,
		"dragging": false,
	}


func _select_and_press_horn(finger_id: int, horn_idx: int) -> void:
	var idx: int = clampi(horn_idx, 0, 2)
	var changed_idx: bool = (_selected_horn_idx != idx)
	_selected_horn_idx = idx
	_active_horn_id = HORN_IDS[idx]
	if ProfileState != null and changed_idx:
		ProfileState.selected_horn_idx = idx
		ProfileState.save_profile()
	_active_fingers[finger_id] = {"role": "horn", "horn_idx": idx}
	_touch_horn_active = true
	_emit_horn_state(true, _active_horn_id)
	_mark_static_dirty()


func _on_pointer_move(finger_id: int, pos: Vector2, rel: Vector2) -> void:
	if not _active_fingers.has(finger_id):
		return
	var state: Dictionary = _active_fingers[finger_id] as Dictionary
	var role: String = str(state.get("role", ""))

	match role:
		"wheel":
			_update_wheel_from_pos(finger_id, pos)
		"gas":
			_touch_throttle = _compute_analog_pedal(pos, _rect_gas)
		"brake":
			_touch_brake = _compute_analog_pedal(pos, _rect_brake)
		"camera_look":
			var new_dist: float = float(state.get("drag_dist", 0.0)) + rel.length()
			state["drag_dist"] = new_dist
			if new_dist > TAP_MAX_DIST_PX or bool(state.get("dragging", false)):
				state["dragging"] = true
				var cam_rig: Node = _get_camera_rig()
				if cam_rig != null and cam_rig.has_method("apply_look_drag"):
					cam_rig.call("apply_look_drag", rel)
				elif _bus != null and is_instance_valid(_bus) and _bus.has_method("add_camera_look_delta"):
					_bus.call("add_camera_look_delta", rel)


func _on_pointer_up(finger_id: int, pos: Vector2) -> void:
	if not _active_fingers.has(finger_id):
		return
	var state: Dictionary = _active_fingers[finger_id] as Dictionary
	var role: String = str(state.get("role", ""))
	_active_fingers.erase(finger_id)

	match role:
		"ui_btn":
			if not _has_any_finger_role("ui_btn"):
				_pressed_btn_id = ""
		"wheel":
			_touch_steer_active = _has_any_finger_role("wheel")
		"steer_l":
			_touch_btn_left = _has_any_finger_role("steer_l")
		"steer_r":
			_touch_btn_right = _has_any_finger_role("steer_r")
		"horn":
			_touch_horn_active = _has_any_finger_role("horn")
			if not _touch_horn_active and not _key_horn_active:
				_emit_horn_state(false, _sent_horn_id)
		"quick_look":
			_quick_look_hold_touch = _has_any_finger_role("quick_look")
			var ql_elapsed: float = float(Time.get_ticks_msec() - int(state.get("start_time_ms", 0))) / 1000.0
			if ql_elapsed < QUICK_LOOK_TAP_SEC:
				_quick_look_toggled = not bool(state.get("was_toggled", false))
			else:
				_quick_look_toggled = false
		"gas":
			if not _has_any_finger_role("gas"):
				_touch_throttle = 0.0
		"brake":
			if not _has_any_finger_role("brake"):
				_touch_brake = 0.0
		"camera_look":
			var drag_dist: float = float(state.get("drag_dist", 0.0))
			var elapsed_sec: float = float(Time.get_ticks_msec() - int(state.get("start_time_ms", 0))) / 1000.0
			if drag_dist <= TAP_MAX_DIST_PX and elapsed_sec < TAP_MAX_TIME_SEC:
				_dispatch_world_tap(pos)


func _dispatch_world_tap(screen_pos: Vector2) -> void:
	if _bus == null or not is_instance_valid(_bus):
		return
	var cam: Camera3D = null
	var cam_rig: Node = _get_camera_rig()
	if cam_rig != null and cam_rig.has_method("get_active_camera"):
		var cam_var: Variant = cam_rig.call("get_active_camera")
		if cam_var is Camera3D:
			cam = cam_var as Camera3D
	if cam == null and get_viewport() != null:
		cam = get_viewport().get_camera_3d()

	if _is_cockpit_1p and _bus.has_method("try_interact_cockpit_screen_pos"):
		_bus.call("try_interact_cockpit_screen_pos", screen_pos, cam)
	elif _is_orbit_cam and _bus.has_method("try_interact_exterior_screen_pos"):
		_bus.call("try_interact_exterior_screen_pos", screen_pos, cam)


func _has_any_finger_role(role_name: String) -> bool:
	for k: Variant in _active_fingers.keys():
		var st: Dictionary = _active_fingers[k] as Dictionary
		if str(st.get("role", "")) == role_name:
			return true
	return false


func _update_wheel_from_pos(finger_id: int, pos: Vector2) -> void:
	var state: Dictionary = _active_fingers.get(finger_id, {}) as Dictionary
	var wc: Vector2 = _rect_steer_box.get_center()
	var off: Vector2 = pos - wc
	var last_pos: Vector2 = state.get("last_pos", pos) as Vector2
	var dx_step: float = pos.x - last_pos.x
	state["last_pos"] = pos
	var sens_mult: float = _get_steer_sensitivity_mult()

	var dist: float = off.length()
	if bool(state.get("use_angle", false)):
		if dist >= 18.0:
			var cur_ang: float = atan2(off.y, off.x)
			var prev_ang: float = float(state.get("prev_angle", cur_ang))
			var delta_ang: float = wrapf(cur_ang - prev_ang, -PI, PI)
			state["prev_angle"] = cur_ang
			# ~382 deg rim rotation at 0.50 sensitivity -> full lock (-1..+1)
			var max_rad: float = deg_to_rad(WHEEL_MAX_VISUAL_DEG * 0.85)
			_touch_steer = clampf(_touch_steer + (delta_ang / maxf(max_rad, 0.5)) * sens_mult, -1.0, 1.0)
	else:
		var full_lock_px: float = maxf(120.0, _rect_steer_box.size.x * 0.68)
		_touch_steer = clampf(_touch_steer + (dx_step / full_lock_px) * sens_mult, -1.0, 1.0)


func _compute_analog_pedal(pos: Vector2, rect: Rect2) -> float:
	if rect.size.y <= 1.0:
		return 1.0
	var norm_y: float = clampf((rect.end.y - pos.y) / rect.size.y, 0.0, 1.0)
	var scaled: float = clampf(norm_y / 0.90, 0.0, 1.0)
	return clampf(0.18 + 0.82 * pow(scaled, 1.25), 0.18, 1.0)


func _calibrate_gyro_zero() -> void:
	_gyro_zero_offset = _sample_gyro_raw_tilt()
	_gyro_steer = 0.0
	GameTheme.emit_ui_sfx("ui_click")
	show_toast("Gyro calibrated to 0" if _is_en() else "Đã cân bằng nghiêng Gyro về 0", 1.6)


func _call_bus(method_name: String, args: Array = []) -> void:
	if _bus == null or not is_instance_valid(_bus):
		return
	if _bus.has_method(method_name):
		_bus.callv(method_name, args)


func _cycle_camera_mode() -> void:
	if _bus != null and is_instance_valid(_bus) and _bus.has_method("cycle_camera_mode"):
		_bus.call("cycle_camera_mode")
		return
	var cam_rig: Node = _get_camera_rig()
	if cam_rig != null and cam_rig.has_method("cycle_camera_mode"):
		cam_rig.call("cycle_camera_mode")


func _toggle_turn_signal(dir: int) -> void:
	if _bus == null or not is_instance_valid(_bus):
		return
	if dir < 0 and _bus.has_method("toggle_turn_left"):
		_bus.call("toggle_turn_left")
	elif dir > 0 and _bus.has_method("toggle_turn_right"):
		_bus.call("toggle_turn_right")
	elif _bus.has_method("toggle_turn_signal"):
		_bus.call("toggle_turn_signal", dir)
	elif _bus.has_method("set_turn_signal"):
		_bus.call("set_turn_signal", 0 if _turn_dir == dir else dir)


func _step_retarder(delta_step: int) -> void:
	var next_lvl: int = clampi(_retarder_level + delta_step, 0, GameConstants.RETARDER_MAX_LEVEL)
	if _bus != null and is_instance_valid(_bus):
		if _bus.has_method("set_retarder_level"):
			_bus.call("set_retarder_level", next_lvl)
			return
		if _bus_phys != null and is_instance_valid(_bus_phys) and _bus_phys.has_method("set_retarder_level"):
			_bus_phys.call("set_retarder_level", next_lvl)
			return
		if _bus.has_method("cycle_retarder") and delta_step > 0:
			_bus.call("cycle_retarder")


func _cycle_retarder() -> void:
	var next_lvl: int = (_retarder_level + 1) % (GameConstants.RETARDER_MAX_LEVEL + 1)
	if _bus != null and is_instance_valid(_bus):
		if _bus.has_method("set_retarder_level"):
			_bus.call("set_retarder_level", next_lvl)
			return
		if _bus.has_method("cycle_retarder"):
			_bus.call("cycle_retarder")
			return
		if _bus_phys != null and is_instance_valid(_bus_phys) and _bus_phys.has_method("set_retarder_level"):
			_bus_phys.call("set_retarder_level", next_lvl)


func _shift_gear_step(dir: int) -> void:
	if _gearbox_mode == GameConstants.GearboxMode.MANUAL:
		if _bus != null and is_instance_valid(_bus):
			if _bus.has_method("shift_manual_gear"):
				_bus.call("shift_manual_gear", dir)
				return
			if _bus_phys != null and is_instance_valid(_bus_phys) and _bus_phys.has_method("shift_manual_gear"):
				_bus_phys.call("shift_manual_gear", dir)
				return
			if dir > 0:
				_call_bus("shift_manual_up")
			else:
				_call_bus("shift_manual_down")
	else:
		var next_g: int = clampi(_auto_gear + dir, GameConstants.AutoGear.PARK, GameConstants.AutoGear.DRIVE)
		_call_bus("set_auto_gear", [next_g])


func _toggle_gearbox_mode_and_save() -> void:
	# Compute next_mode BEFORE calling set_gearbox_mode (BUG-V010-005)
	var next_mode: int = GameConstants.GearboxMode.MANUAL if _gearbox_mode == GameConstants.GearboxMode.AUTO else GameConstants.GearboxMode.AUTO
	_gearbox_mode = next_mode
	_call_bus("set_gearbox_mode", [next_mode])
	if ProfileState != null:
		ProfileState.gearbox_mode = next_mode
		ProfileState.save_profile()
	if EventBus != null:
		EventBus.settings_changed.emit()
	if _is_en():
		show_toast("Gearbox: Manual (M1-M6)" if next_mode == GameConstants.GearboxMode.MANUAL else "Gearbox: Auto (P/R/N/D)", 1.5)
	else:
		show_toast("Hộp số: Số sàn (M1-M6)" if next_mode == GameConstants.GearboxMode.MANUAL else "Hộp số: Tự động (P/R/N/D)", 1.5)


# --- Action Handlers ---

func _on_btn_toggle_clean_hud() -> void:
	_hud_clean_mode = not _hud_clean_mode
	_clean_expand_left = false
	_clean_expand_right = false
	GameTheme.emit_ui_sfx("ui_toggle")
	if ProfileState != null:
		ProfileState.hud_clean_mode = _hud_clean_mode
		ProfileState.save_profile()
	if EventBus != null:
		EventBus.settings_changed.emit()
	show_toast(_t("hud_clean_on" if _hud_clean_mode else "hud_clean_off", "Clean HUD"), 1.6)
	_update_layout()


func _adjust_minimap_zoom(delta_z: float) -> void:
	GameTheme.emit_ui_sfx("ui_click")
	if ProfileState != null:
		ProfileState.minimap_zoom = clampf(ProfileState.minimap_zoom + delta_z, 0.60, 1.80)
		ProfileState.save_profile()
	_mark_dynamic_dirty()


func _on_btn_mirrors() -> void:
	GameTheme.emit_ui_sfx("ui_toggle")
	if ProfileState == null:
		return
	if _is_cockpit_1p:
		if not ProfileState.mirrors_enabled:
			ProfileState.mirrors_enabled = true
			ProfileState.right_pip_mirror_enabled = true
		else:
			ProfileState.right_pip_mirror_enabled = not ProfileState.right_pip_mirror_enabled
		ProfileState.save_profile()
		if EventBus != null:
			EventBus.settings_changed.emit()
		if _is_en():
			show_toast("Right PiP Mirror: ON" if ProfileState.right_pip_mirror_enabled else "Right PiP Mirror: OFF", 1.4)
		else:
			show_toast("Gương phụ PiP: Bật" if ProfileState.right_pip_mirror_enabled else "Gương phụ PiP: Tắt", 1.4)
	else:
		ProfileState.mirrors_enabled = not ProfileState.mirrors_enabled
		ProfileState.save_profile()
		if EventBus != null:
			EventBus.settings_changed.emit()
		if _is_en():
			show_toast("Side Mirrors: ON" if ProfileState.mirrors_enabled else "Side Mirrors: OFF", 1.4)
		else:
			show_toast("Gương chiếu hậu: Bật" if ProfileState.mirrors_enabled else "Gương chiếu hậu: Tắt", 1.4)


func _on_btn_lights() -> void:
	if not _headlights_on:
		_call_bus("toggle_headlights")
	elif not _high_beam_on:
		_call_bus("toggle_high_beam")
	else:
		_call_bus("toggle_headlights")


func _on_btn_door_front() -> void:
	if _bus != null and is_instance_valid(_bus):
		if _bus.has_method("toggle_front_door"):
			_bus.call("toggle_front_door")
		elif _bus.has_method("toggle_door_front"):
			_bus.call("toggle_door_front")


func _on_btn_luggage() -> void:
	_call_bus("cycle_luggage_doors")


func _on_btn_kneel() -> void:
	_call_bus("toggle_kneeling")


func _on_btn_rescue() -> void:
	if EventBus != null:
		EventBus.sandbox_rescue_requested.emit()
	show_toast(_t("hud_rescue_done", "Đã cứu hộ xe về làn an toàn"), 1.5)


func _on_btn_telemetry() -> void:
	if ProfileState == null:
		return
	ProfileState.telemetry_overlay_enabled = not ProfileState.telemetry_overlay_enabled
	ProfileState.save_profile()
	if EventBus != null:
		EventBus.settings_changed.emit()


# --- EventBus Receivers ---

func _on_bus_speed_changed(speed_kmh: float, rpm: float, gear_label: String) -> void:
	_speed_kmh = speed_kmh
	_rpm = rpm
	_gear_label = gear_label


func _on_bus_drivetrain_changed(
	gearbox_mode: int,
	auto_gear: int,
	current_gear: int,
	retarder_level: int,
	parking_brake: bool,
	air_pressure_bar: float
) -> void:
	_gearbox_mode = gearbox_mode
	_auto_gear = auto_gear
	_current_gear = current_gear
	_retarder_level = clampi(retarder_level, 0, GameConstants.RETARDER_MAX_LEVEL)
	_parking_brake = parking_brake
	_air_bar = clampf(air_pressure_bar, 0.0, GameConstants.AIR_PRESSURE_MAX_BAR)
	_mark_static_dirty()


func _on_bus_fuel_changed(fuel_liters: float, max_fuel_liters: float) -> void:
	_fuel_liters = maxf(fuel_liters, 0.0)
	_max_fuel_liters = maxf(max_fuel_liters, 50.0)


func _on_bus_lights_changed(headlights_on: bool, high_beam_on: bool, turn_dir: int, hazard_on: bool) -> void:
	_headlights_on = headlights_on
	_high_beam_on = high_beam_on
	_turn_dir = turn_dir
	_hazard_on = hazard_on
	_mark_static_dirty()


func _on_bus_wipers_changed(wiper_level: int) -> void:
	_wiper_level = wiper_level
	_mark_static_dirty()


func _on_bus_doors_state_changed(front_open: bool, _mid_open: bool) -> void:
	_door_front_open = front_open
	_mark_static_dirty()


func _on_bus_luggage_doors_changed(mode_id: String, door_states: Array) -> void:
	_luggage_mode_id = mode_id
	var any_open: bool = false
	for st: Variant in door_states:
		if bool(st):
			any_open = true
			break
	_luggage_any_open = any_open or (mode_id.to_upper() != "CLOSED" and not mode_id.is_empty())
	_mark_static_dirty()


func _on_bus_kneeling_changed(is_kneeling: bool, _kneel_offset_m: float) -> void:
	_is_kneeling = is_kneeling
	_mark_static_dirty()


func _on_bus_camera_mode_changed(mode_id: String) -> void:
	_camera_mode_id = mode_id
	var u: String = mode_id.to_upper()
	var next_1p: bool = (u.contains("COCKPIT") or u == "1P" or u == "0")
	var next_orbit: bool = u.contains("ORBIT")
	_is_orbit_cam = next_orbit
	if next_1p != _is_cockpit_1p:
		_is_cockpit_1p = next_1p
		if not _is_cockpit_1p:
			_quick_look_toggled = false
		_update_layout()
	else:
		_refresh_pip_mirror()
		_mark_static_dirty()


func _on_bus_telemetry_updated(telemetry: Dictionary) -> void:
	if telemetry.has("speed_kmh"):
		_speed_kmh = float(telemetry["speed_kmh"])
	if telemetry.has("engine_rpm"):
		_rpm = float(telemetry["engine_rpm"])
	elif telemetry.has("rpm"):
		_rpm = float(telemetry["rpm"])
	if telemetry.has("gear_label"):
		_gear_label = str(telemetry["gear_label"])
	if telemetry.has("gearbox_mode"):
		_gearbox_mode = int(telemetry["gearbox_mode"])
	if telemetry.has("auto_gear"):
		_auto_gear = int(telemetry["auto_gear"])
	if telemetry.has("current_gear"):
		_current_gear = int(telemetry["current_gear"])
	if telemetry.has("air_pressure_bar"):
		_air_bar = float(telemetry["air_pressure_bar"])
	elif telemetry.has("air_bar"):
		_air_bar = float(telemetry["air_bar"])
	if telemetry.has("fuel_liters"):
		_fuel_liters = maxf(float(telemetry["fuel_liters"]), 0.0)
	if telemetry.has("max_fuel_liters"):
		_max_fuel_liters = maxf(float(telemetry["max_fuel_liters"]), 50.0)
	if telemetry.has("brake_temp_c"):
		_brake_temp_c = float(telemetry["brake_temp_c"])
	elif telemetry.has("brake_temp"):
		_brake_temp_c = float(telemetry["brake_temp"])
	if telemetry.has("retarder_level"):
		_retarder_level = int(telemetry["retarder_level"])
	if telemetry.has("parking_brake"):
		_parking_brake = bool(telemetry["parking_brake"])
	if telemetry.has("is_rolled_over"):
		_is_tipped = bool(telemetry["is_rolled_over"])
	elif telemetry.has("is_tipped"):
		_is_tipped = bool(telemetry["is_tipped"])
	if telemetry.has("kneeling_enabled"):
		_is_kneeling = bool(telemetry["kneeling_enabled"])
	elif telemetry.has("is_kneeling"):
		_is_kneeling = bool(telemetry["is_kneeling"])
	elif telemetry.has("kneeling"):
		_is_kneeling = bool(telemetry["kneeling"])
	if telemetry.has("headlights_on"):
		_headlights_on = bool(telemetry["headlights_on"])
	if telemetry.has("high_beam_on"):
		_high_beam_on = bool(telemetry["high_beam_on"])
	if telemetry.has("turn_signal_dir"):
		_turn_dir = int(telemetry["turn_signal_dir"])
	if telemetry.has("hazard_on"):
		_hazard_on = bool(telemetry["hazard_on"])
	if telemetry.has("wiper_level"):
		_wiper_level = int(telemetry["wiper_level"])
	if telemetry.has("door_front_open"):
		_door_front_open = bool(telemetry["door_front_open"])
	if telemetry.has("camera_mode_id"):
		var cid: String = str(telemetry["camera_mode_id"])
		if cid != _camera_mode_id:
			_on_bus_camera_mode_changed(cid)
	elif telemetry.has("camera_mode"):
		var cm: int = int(telemetry["camera_mode"])
		var cm_names: Array[String] = ["COCKPIT_1P", "CHASE_3P", "CHASE_FAR", "ORBIT_CINEMATIC", "REVERSE_CAM"]
		if cm >= 0 and cm < cm_names.size() and cm_names[cm] != _camera_mode_id:
			_on_bus_camera_mode_changed(cm_names[cm])


func _on_time_of_day_changed(hour_24: float) -> void:
	_game_hour_24 = fposmod(hour_24, 24.0)
	_clock_accum_sec = 0.0
	_mark_dynamic_dirty()


func _on_settings_changed() -> void:
	_sync_from_profile()
	_refresh_zone_label()
	_mark_static_dirty()
	_mark_dynamic_dirty()


func _on_language_changed(_lang_code: String) -> void:
	_refresh_zone_label()
	_mark_static_dirty()
	_mark_dynamic_dirty()


func _on_player_profile_updated() -> void:
	_mark_dynamic_dirty()


func _mark_static_dirty() -> void:
	_static_dirty = true
	if is_inside_tree():
		queue_redraw()


func _mark_dynamic_dirty() -> void:
	_dynamic_dirty = true
	if _dyn_canvas != null and is_instance_valid(_dyn_canvas) and _dyn_canvas.is_inside_tree():
		_dyn_canvas.queue_redraw()


func _refresh_banner_scalars() -> void:
	_banner_msg = ""
	_banner_bg = Color(0.08, 0.09, 0.11, 0.88)
	_banner_border = COL_AMBER_HI
	_banner_txt_col = COL_WHITE
	_banner_border_w = 1
	_banner_kind = 0
	_banner_pulse = false
	_banner_alpha_q = 0

	if _is_tipped:
		_banner_kind = 1
		_banner_pulse = fmod(_blink_time, 0.76) < 0.42
		_banner_msg = _t("hud_tipped", "XE BỊ NGHIÊNG LẬT! BẤM NÚT CỨU HỘ BÊN TRÁI")
		_banner_bg = Color(0.62, 0.11, 0.11, 0.94 if _banner_pulse else 0.76)
		_banner_border = COL_CRIMSON_HI
		_banner_txt_col = Color(1.0, 0.96, 0.90, 1.0)
		_banner_border_w = 2
	elif _air_bar < 3.5:
		_banner_kind = 5
		_banner_pulse = fmod(_blink_time, 0.76) < 0.42
		_banner_msg = _t("hud_low_air_lock", "KHÓA PHANH HƠI! (<3.5 BAR) ĐẠP GA NẠP HƠI")
		_banner_bg = Color(0.60, 0.12, 0.10, 0.94 if _banner_pulse else 0.76)
		_banner_border = COL_CRIMSON_HI
		_banner_txt_col = Color(1.0, 0.96, 0.88, 1.0)
		_banner_border_w = 2
	elif _air_bar < GameConstants.AIR_PRESSURE_LOW_BAR:
		_banner_kind = 2
		_banner_pulse = fmod(_blink_time, 0.76) < 0.42
		_banner_msg = _t("hud_low_air_warn", "ÁP SUẤT HƠI THẤP (<4.5 BAR)")
		_banner_bg = Color(0.56, 0.25, 0.04, 0.92 if _banner_pulse else 0.74)
		_banner_border = COL_AMBER_HI
		_banner_txt_col = Color(1.0, 0.95, 0.84, 1.0)
		_banner_border_w = 2
	elif _brake_temp_c >= BRAKE_TEMP_CRIT_C:
		_banner_kind = 4
		_banner_pulse = fmod(_blink_time, 0.76) < 0.42
		if Localization != null:
			_banner_msg = Localization.tf("hud_brake_hot", [int(round(_brake_temp_c))])
		else:
			_banner_msg = "PHANH QUÁ NHIỆT (%d C) - BẬT RETARDER!" % int(round(_brake_temp_c))
		_banner_bg = Color(0.60, 0.12, 0.10, 0.94 if _banner_pulse else 0.76)
		_banner_border = COL_CRIMSON_HI
		_banner_txt_col = Color(1.0, 0.95, 0.88, 1.0)
		_banner_border_w = 2
	elif _toast_timer > 0.0 and not _toast_text.is_empty():
		_banner_kind = 3
		var alpha: float = clampf(_toast_timer / 0.35, 0.0, 1.0)
		_banner_alpha_q = int(round(alpha * 50.0))
		_banner_msg = _toast_text
		_banner_bg.a *= alpha
		_banner_border.a *= alpha
		_banner_txt_col.a *= alpha


func _check_and_queue_dirty_layers() -> void:
	var steer_mode: int = ProfileState.steering_mode if ProfileState != null else GameConstants.SteeringMode.WHEEL
	var tlm_on: bool = ProfileState.telemetry_overlay_enabled if ProfileState != null else false
	var mirrors_on: bool = ProfileState.mirrors_enabled if ProfileState != null else true
	var pip_on: bool = ProfileState.right_pip_mirror_enabled if ProfileState != null else false
	var hide_aux: bool = (ProfileState != null and ProfileState.hide_aux_hud_in_cockpit and _is_cockpit_1p)
	var clean_pref: bool = ProfileState.hud_clean_mode if ProfileState != null else false
	var want_left: bool = (ProfileState == null or ProfileState.steer_position != "right")
	if hide_aux != _drawn_hide_aux or clean_pref != _hud_clean_mode or want_left != _steer_side_left:
		_hud_clean_mode = clean_pref
		_update_layout()

	var blink_fast: bool = fmod(_blink_time, 0.70) < 0.35
	var blink_turn: bool = fmod(_blink_time, 0.84) < 0.42
	var low_air: bool = _air_bar < GameConstants.AIR_PRESSURE_LOW_BAR
	var low_air_blink: bool = low_air and blink_fast
	var brk_warn_blink: bool = (_brake_temp_c > BRAKE_TEMP_WARN_C) and blink_fast
	var tl_lit: bool = (_turn_dir < 0 or _hazard_on) and blink_turn
	var hz_lit: bool = _hazard_on and blink_turn
	var tr_lit: bool = (_turn_dir > 0 or _hazard_on) and blink_turn
	var horn_on: bool = _sent_horn_active
	var ql_on: bool = (_sent_quick_look_dir != 0)
	var gas_on: bool = _final_throttle > 0.02
	var brk_on: bool = _final_brake > 0.02
	var btn_l_on: bool = (steer_mode == GameConstants.SteeringMode.BUTTONS) and (_touch_btn_left or _final_steer < -0.15)
	var btn_r_on: bool = (steer_mode == GameConstants.SteeringMode.BUTTONS) and (_touch_btn_right or _final_steer > 0.15)

	var need_static: bool = (
		_static_dirty
		or steer_mode != _drawn_steer_mode
		or _hud_clean_mode != _drawn_clean_mode
		or _clean_expand_left != _drawn_clean_exp_l
		or _clean_expand_right != _drawn_clean_exp_r
		or _horn_row_expanded != _drawn_horn_exp
		or _right_drawer_expanded != _drawn_right_exp
		or _steer_side_left != _drawn_steer_side_l
		or tlm_on != _drawn_tlm_on
		or mirrors_on != _drawn_mirrors_on
		or pip_on != _drawn_pip_on
		or _camera_mode_id != _drawn_cam_id
		or _pressed_btn_id != _drawn_pressed_id
		or _gear_label != _drawn_gear_label
		or _gearbox_mode != _drawn_gearbox_mode
		or _auto_gear != _drawn_auto_gear
		or _retarder_level != _drawn_retarder_level
		or _parking_brake != _drawn_parking_brake
		or _headlights_on != _drawn_headlights_on
		or _high_beam_on != _drawn_high_beam_on
		or _turn_dir != _drawn_turn_dir
		or _hazard_on != _drawn_hazard_on
		or _wiper_level != _drawn_wiper_level
		or _door_front_open != _drawn_door_front
		or _luggage_mode_id != _drawn_luggage_mode
		or _luggage_any_open != _drawn_luggage_open
		or _is_kneeling != _drawn_kneeling
		or ql_on != _drawn_quick_look_on
		or low_air_blink != _drawn_low_air_blink
		or tl_lit != _drawn_tl_lit
		or hz_lit != _drawn_hz_lit
		or tr_lit != _drawn_tr_lit
		or horn_on != _drawn_horn_on
		or _selected_horn_idx != _drawn_horn_idx
		or gas_on != _drawn_gas_on
		or brk_on != _drawn_brk_on
		or btn_l_on != _drawn_btn_l_on
		or btn_r_on != _drawn_btn_r_on
	)
	if need_static:
		var zoom_press_changed: bool = (_pressed_btn_id != _drawn_pressed_id) and (_pressed_btn_id == "zoom_in" or _pressed_btn_id == "zoom_out" or _drawn_pressed_id == "zoom_in" or _drawn_pressed_id == "zoom_out")
		if zoom_press_changed:
			_dynamic_dirty = true
		_static_dirty = false
		_drawn_steer_mode = steer_mode
		_drawn_clean_mode = _hud_clean_mode
		_drawn_clean_exp_l = _clean_expand_left
		_drawn_clean_exp_r = _clean_expand_right
		_drawn_horn_exp = _horn_row_expanded
		_drawn_right_exp = _right_drawer_expanded
		_drawn_steer_side_l = _steer_side_left
		_drawn_tlm_on = tlm_on
		_drawn_mirrors_on = mirrors_on
		_drawn_pip_on = pip_on
		_drawn_cam_id = _camera_mode_id
		_drawn_pressed_id = _pressed_btn_id
		_drawn_gear_label = _gear_label
		_drawn_gearbox_mode = _gearbox_mode
		_drawn_auto_gear = _auto_gear
		_drawn_retarder_level = _retarder_level
		_drawn_parking_brake = _parking_brake
		_drawn_headlights_on = _headlights_on
		_drawn_high_beam_on = _high_beam_on
		_drawn_turn_dir = _turn_dir
		_drawn_hazard_on = _hazard_on
		_drawn_wiper_level = _wiper_level
		_drawn_door_front = _door_front_open
		_drawn_luggage_mode = _luggage_mode_id
		_drawn_luggage_open = _luggage_any_open
		_drawn_kneeling = _is_kneeling
		_drawn_quick_look_on = ql_on
		_drawn_low_air_blink = low_air_blink
		_drawn_tl_lit = tl_lit
		_drawn_hz_lit = hz_lit
		_drawn_tr_lit = tr_lit
		_drawn_horn_on = horn_on
		_drawn_horn_idx = _selected_horn_idx
		_drawn_gas_on = gas_on
		_drawn_brk_on = brk_on
		_drawn_btn_l_on = btn_l_on
		_drawn_btn_r_on = btn_r_on
		queue_redraw()

	var speed_int: int = int(round(absf(_speed_kmh)))
	var clock_min: int = _get_clock_total_minutes()
	var rpm_quant: int = int(round(clampf((_rpm - 500.0) / 1900.0, 0.0, 1.0) * 180.0))
	var air_quant: int = int(round(clampf(_air_bar, 0.0, GameConstants.AIR_PRESSURE_MAX_BAR) * 10.0))
	var fuel_int: int = int(round(_fuel_liters))
	var bal_vnd: int = ProfileState.balance_vnd if ProfileState != null else 25000000
	var brk_temp_int: int = int(round(_brake_temp_c))
	_refresh_banner_scalars()

	# Quantized bus world pose for zero-idle-redraw Mini-Map
	var map_qx: int = 0
	var map_qz: int = 0
	var map_qyaw: int = 0
	if _bus_phys != null and is_instance_valid(_bus_phys):
		var bp: Vector3 = _bus_phys.global_position
		var bf: Vector3 = -_bus_phys.global_transform.basis.z
		map_qx = int(round(bp.x * 2.0))
		map_qz = int(round(bp.z * 2.0))
		map_qyaw = int(round(atan2(bf.x, -bf.z) * 57.2958))
	var map_zoom: float = ProfileState.minimap_zoom if ProfileState != null else 1.0
	var map_qzoom: int = int(round(map_zoom * 50.0))

	var steer_changed: bool = (steer_mode != _drawn_dyn_steer_mode)
	if steer_mode == GameConstants.SteeringMode.WHEEL:
		steer_changed = steer_changed or (absf(_final_steer - _drawn_steer) > 0.002) or (_touch_steer_active != _drawn_touch_steer_active)
	elif steer_mode == GameConstants.SteeringMode.TILT_GYRO:
		steer_changed = steer_changed or (absf(_final_steer - _drawn_steer) > 0.002)

	var gas_fill_active: bool = _final_throttle > 0.01
	var brk_fill_active: bool = _final_brake > 0.01
	var pedal_changed: bool = (
		gas_fill_active != _drawn_gas_fill_active
		or brk_fill_active != _drawn_brk_fill_active
		or absf(_final_throttle - _drawn_throttle) > 0.004
		or absf(_final_brake - _drawn_brake) > 0.004
	)
	var banner_changed: bool = (
		_banner_kind != _drawn_banner_kind
		or _banner_pulse != _drawn_banner_pulse
		or _banner_alpha_q != _drawn_banner_alpha_q
		or _banner_msg != _drawn_banner_msg
	)
	var map_changed: bool = (
		map_qx != _drawn_map_qx
		or map_qz != _drawn_map_qz
		or map_qyaw != _drawn_map_qyaw
		or map_qzoom != _drawn_map_qzoom
	)

	var need_dynamic: bool = (
		_dynamic_dirty
		or _hud_clean_mode != _drawn_dyn_clean_mode
		or speed_int != _drawn_speed_int
		or _zone_label != _drawn_zone_label
		or clock_min != _drawn_clock_min
		or rpm_quant != _drawn_rpm_quant
		or air_quant != _drawn_air_quant
		or fuel_int != _drawn_fuel_int
		or bal_vnd != _drawn_balance_vnd
		or brk_temp_int != _drawn_brk_temp_int
		or low_air != _drawn_dyn_low_air
		or low_air_blink != _drawn_dyn_low_air_blink
		or brk_warn_blink != _drawn_dyn_brk_warn_blink
		or steer_changed
		or pedal_changed
		or map_changed
		or banner_changed
	)
	if need_dynamic:
		_dynamic_dirty = false
		_drawn_dyn_steer_mode = steer_mode
		_drawn_dyn_clean_mode = _hud_clean_mode
		_drawn_speed_int = speed_int
		_drawn_zone_label = _zone_label
		_drawn_clock_min = clock_min
		_drawn_rpm_quant = rpm_quant
		_drawn_air_quant = air_quant
		_drawn_fuel_int = fuel_int
		_drawn_balance_vnd = bal_vnd
		_drawn_brk_temp_int = brk_temp_int
		_drawn_dyn_low_air = low_air
		_drawn_dyn_low_air_blink = low_air_blink
		_drawn_dyn_brk_warn_blink = brk_warn_blink
		_drawn_steer = _final_steer
		_drawn_touch_steer_active = _touch_steer_active
		_drawn_throttle = _final_throttle
		_drawn_brake = _final_brake
		_drawn_gas_fill_active = gas_fill_active
		_drawn_brk_fill_active = brk_fill_active
		_drawn_map_qx = map_qx
		_drawn_map_qz = map_qz
		_drawn_map_qyaw = map_qyaw
		_drawn_map_qzoom = map_qzoom
		_drawn_banner_kind = _banner_kind
		_drawn_banner_pulse = _banner_pulse
		_drawn_banner_alpha_q = _banner_alpha_q
		_drawn_banner_msg = _banner_msg
		if _dyn_canvas != null and is_instance_valid(_dyn_canvas):
			_dyn_canvas.queue_redraw()


# ============================================================================
# SPLIT 2-LAYER DIRTY-CHECKED BATCHED MOBILE 2D RENDERER
# ============================================================================

func _mod_a(col: Color, alpha_mult: float) -> Color:
	return Color(col.r, col.g, col.b, col.a * alpha_mult)


func _ghost_alpha() -> float:
	return 0.50 if _hud_clean_mode else 1.0


func _draw() -> void:
	if _ui_atlas_tex == null:
		return
	var f_disp: Font = _font_display if _font_display != null else get_theme_default_font()
	var f_body: Font = _font_body if _font_body != null else get_theme_default_font()
	if f_disp == null or f_body == null:
		return
	var steer_mode: int = ProfileState.steering_mode if ProfileState != null else GameConstants.SteeringMode.WHEEL
	var blink_fast: bool = fmod(_blink_time, 0.70) < 0.35
	var blink_turn: bool = fmod(_blink_time, 0.84) < 0.42
	var low_air: bool = _air_bar < GameConstants.AIR_PRESSURE_LOW_BAR

	_draw_static_pass1_atlas_rects(steer_mode, blink_fast, blink_turn, low_air)
	_draw_static_pass2_batched_vectors(steer_mode, blink_turn)
	_draw_static_pass3_text(f_disp, f_body, steer_mode)


func _draw_dynamic_overlay() -> void:
	if _dyn_canvas == null or not is_instance_valid(_dyn_canvas) or _ui_atlas_tex == null:
		return
	var f_disp: Font = _font_display if _font_display != null else get_theme_default_font()
	var f_body: Font = _font_body if _font_body != null else get_theme_default_font()
	if f_disp == null or f_body == null:
		return
	var steer_mode: int = ProfileState.steering_mode if ProfileState != null else GameConstants.SteeringMode.WHEEL
	var blink_fast: bool = fmod(_blink_time, 0.70) < 0.35
	var low_air: bool = _air_bar < GameConstants.AIR_PRESSURE_LOW_BAR
	_refresh_banner_scalars()

	_draw_dynamic_pass1_atlas_rects(low_air, blink_fast)
	_draw_dynamic_pass1b_steering_wheel(steer_mode)
	_draw_dynamic_pass2_batched_vectors(steer_mode)
	_draw_dynamic_pass3_text(f_disp, f_body, blink_fast, low_air)


func _draw_9slice_on(target: CanvasItem, rect: Rect2, tile_x: float, corner_px: float, col: Color, draw_center: bool) -> void:
	var w: float = rect.size.x
	var h: float = rect.size.y
	if w <= 1.0 or h <= 1.0 or col.a <= 0.002:
		return
	var m: float = clampf(corner_px, 2.0, minf(w * 0.48, h * 0.48))
	var mid_w: float = maxf(0.0, w - m * 2.0)
	var mid_h: float = maxf(0.0, h - m * 2.0)
	var x0: float = rect.position.x
	var x1: float = x0 + m
	var x2: float = x0 + w - m
	var y0: float = rect.position.y
	var y1: float = y0 + m
	var y2: float = y0 + h - m

	var sm: float = ATLAS_SLICE_MARGIN
	var smid: float = ATLAS_TILE_SIZE - sm * 2.0
	var sx0: float = tile_x
	var sx1: float = tile_x + sm
	var sx2: float = tile_x + ATLAS_TILE_SIZE - sm

	target.draw_texture_rect_region(_ui_atlas_tex, Rect2(x0, y0, m, m), Rect2(sx0, 0.0, sm, sm), col)
	target.draw_texture_rect_region(_ui_atlas_tex, Rect2(x2, y0, m, m), Rect2(sx2, 0.0, sm, sm), col)
	target.draw_texture_rect_region(_ui_atlas_tex, Rect2(x0, y2, m, m), Rect2(sx0, ATLAS_TILE_SIZE - sm, sm, sm), col)
	target.draw_texture_rect_region(_ui_atlas_tex, Rect2(x2, y2, m, m), Rect2(sx2, ATLAS_TILE_SIZE - sm, sm, sm), col)
	if mid_w > 0.2:
		target.draw_texture_rect_region(_ui_atlas_tex, Rect2(x1, y0, mid_w, m), Rect2(sx1, 0.0, smid, sm), col)
		target.draw_texture_rect_region(_ui_atlas_tex, Rect2(x1, y2, mid_w, m), Rect2(sx1, ATLAS_TILE_SIZE - sm, smid, sm), col)
	if mid_h > 0.2:
		target.draw_texture_rect_region(_ui_atlas_tex, Rect2(x0, y1, m, mid_h), Rect2(sx0, sm, sm, smid), col)
		target.draw_texture_rect_region(_ui_atlas_tex, Rect2(x2, y1, m, mid_h), Rect2(sx2, sm, sm, smid), col)
	if draw_center and mid_w > 0.2 and mid_h > 0.2:
		target.draw_texture_rect_region(_ui_atlas_tex, Rect2(x1, y1, mid_w, mid_h), Rect2(sx1, sm, smid, smid), col)


func _draw_box_on(target: CanvasItem, rect: Rect2, bg: Color, border: Color, radius: int = 8, border_w: int = 1) -> void:
	if rect.size.x <= 1.0 or rect.size.y <= 1.0:
		return
	var corner_px: float = float(radius) + 1.5
	_draw_9slice_on(target, rect, ATLAS_FILL_X, corner_px, bg, true)
	_draw_9slice_on(target, rect, ATLAS_BORDER_X, corner_px, border, false)
	if border_w >= 2:
		_draw_9slice_on(target, rect.grow(-0.9), ATLAS_BORDER_X, maxf(corner_px - 0.9, 3.0), border, false)


func _draw_solid_bar_on(target: CanvasItem, rect: Rect2, col: Color) -> void:
	if rect.size.x <= 0.1 or rect.size.y <= 0.1 or col.a <= 0.002:
		return
	target.draw_texture_rect_region(_ui_atlas_tex, rect, ATLAS_WHITE_SRC, col)


func _draw_circle_btn(rect: Rect2, bg: Color, rim: Color, thick_rim: bool = false) -> void:
	if rect.size.x <= 1.0 or rect.size.y <= 1.0:
		return
	draw_texture_rect_region(_ui_atlas_tex, rect, ATLAS_CIRCLE_SRC, bg)
	draw_texture_rect_region(_ui_atlas_tex, rect, ATLAS_CIRCLE_RING_SRC, rim)
	if thick_rim:
		draw_texture_rect_region(_ui_atlas_tex, rect.grow(-1.0), ATLAS_CIRCLE_RING_SRC, rim)


func _draw_box(rect: Rect2, bg: Color, border: Color, radius: int = 8, border_w: int = 1) -> void:
	_draw_box_on(self, rect, bg, border, radius, border_w)


func _draw_solid_bar(rect: Rect2, col: Color) -> void:
	_draw_solid_bar_on(self, rect, col)


func _draw_static_pass1_atlas_rects(
	steer_mode: int,
	blink_fast: bool,
	blink_turn: bool,
	low_air: bool
) -> void:
	var ga: float = _ghost_alpha()

	# 1. Top-Left Pause, Eye-Slash Clean Toggle & Clock Pill
	var p_on: bool = (_pressed_btn_id == "pause")
	_draw_circle_btn(_rect_pause, COL_AMBER if p_on else COL_CHARCOAL_BG, COL_AMBER_HI if p_on else COL_RIM_IDLE, p_on)
	_draw_circle_btn(
		_rect_eye_clean,
		COL_AMBER if _hud_clean_mode else COL_CHARCOAL_BG,
		COL_AMBER_HI if _hud_clean_mode else COL_RIM_IDLE,
		_hud_clean_mode
	)
	_draw_box(_rect_clock, _mod_a(COL_STRIP_BG, ga), _mod_a(COL_RIM_SUBTLE, ga), 6, 1)

	# 2. Top-Center-Right Telemetry Strip (7-seg LCD speed backdrop + Amber gear box + Air/Fuel tracks)
	var r: Rect2 = _rect_cluster_pill
	if r.size.x > 10.0:
		var strip_bd: Color = COL_CRIMSON_HI if (low_air and blink_fast) else _mod_a(COL_RIM_IDLE, ga)
		_draw_box(r, _mod_a(COL_STRIP_BG, ga), strip_bd, 9, 2 if (low_air and blink_fast) else 1)

		# Amber Gear Box (Crimson when Reverse)
		var gear_rect: Rect2 = Rect2(r.position.x + 104.0, r.position.y + 8.0, 42.0, 42.0)
		var gear_bg: Color = COL_CRIMSON if _gear_label == "R" else (COL_AMBER_DEEP if (_gear_label == "P" or _gear_label == "N") else COL_AMBER)
		var gear_bd: Color = COL_CRIMSON_HI if _gear_label == "R" else COL_AMBER_HI
		_draw_box(gear_rect, _mod_a(gear_bg, ga), _mod_a(gear_bd, ga), 7, 1)

		# Thin RPM track under LCD + Gear
		_draw_solid_bar(Rect2(r.position.x + 10.0, r.end.y - 7.0, 136.0, 3.5), _mod_a(Color(0.18, 0.20, 0.24, 0.90), ga))

		# Right sub-strip tracks: Air bar & Fuel bar
		var sub_x: float = r.position.x + 174.0
		var bar_w: float = maxf(36.0, r.end.x - sub_x - 56.0)
		_draw_solid_bar(Rect2(sub_x, r.position.y + 12.0, bar_w, 6.0), _mod_a(Color(0.18, 0.20, 0.24, 0.90), ga))
		_draw_solid_bar(Rect2(sub_x, r.position.y + 30.0, bar_w, 6.0), _mod_a(Color(0.18, 0.20, 0.24, 0.90), ga))

	# 3. Top-Right Live 2D Route Mini-Map Frame + Header Pill (Zoom +/- float on Layer 1 above road)
	_draw_box(_rect_minimap, _mod_a(COL_MAP_BG, ga), _mod_a(COL_RIM_IDLE, ga), 8, 1)
	_draw_solid_bar(Rect2(_rect_minimap_hdr.position.x + 2.0, _rect_minimap_hdr.position.y + 2.0, _rect_minimap_hdr.size.x - 4.0, _rect_minimap_hdr.size.y - 2.0), _mod_a(COL_MAP_HDR, ga))

	# 4. Steering Backdrop (Buttons / Gyro; Banana-3 wheel texture draws on DynamicOverlay)
	if steer_mode == GameConstants.SteeringMode.BUTTONS:
		var l_active: bool = _touch_btn_left or _final_steer < -0.15
		var r_active: bool = _touch_btn_right or _final_steer > 0.15
		_draw_box(_rect_btn_steer_l, _mod_a(COL_AMBER if l_active else COL_CHARCOAL_BG, ga), _mod_a(COL_AMBER_HI if l_active else COL_RIM_IDLE, ga), 10, 2 if l_active else 1)
		_draw_box(_rect_btn_steer_r, _mod_a(COL_AMBER if r_active else COL_CHARCOAL_BG, ga), _mod_a(COL_AMBER_HI if r_active else COL_RIM_IDLE, ga), 10, 2 if r_active else 1)
	elif steer_mode == GameConstants.SteeringMode.TILT_GYRO:
		_draw_box(_rect_gyro_cal, _mod_a(COL_CHARCOAL_BG, ga), _mod_a(COL_AMBER_HI, ga), 8, 1)
		_draw_box(_rect_gyro_bar, _mod_a(COL_CHARCOAL_BG, ga), _mod_a(COL_RIM_IDLE, ga), 8, 1)

	# 5. Turn Signal Arrow Pills straddling above Steering Wheel
	var tl_active: bool = (_turn_dir < 0 or _hazard_on)
	var tl_lit: bool = tl_active and blink_turn
	_draw_box(_rect_turn_l, _mod_a(COL_AMBER if tl_lit else COL_CHARCOAL_BG, ga), _mod_a(COL_AMBER_HI if tl_active else COL_RIM_IDLE, ga), 9, 2 if tl_active else 1)
	var tr_active: bool = (_turn_dir > 0 or _hazard_on)
	var tr_lit: bool = tr_active and blink_turn
	_draw_box(_rect_turn_r, _mod_a(COL_AMBER if tr_lit else COL_CHARCOAL_BG, ga), _mod_a(COL_AMBER_HI if tr_active else COL_RIM_IDLE, ga), 9, 2 if tr_active else 1)

	# 6. Clean Mode Left/Right Drawer Buttons (:::, ...)
	if _hud_clean_mode:
		_draw_circle_btn(
			_rect_clean_drawer_left,
			COL_AMBER if _clean_expand_left else _mod_a(COL_CHARCOAL_BG, 0.72),
			COL_AMBER_HI if _clean_expand_left else _mod_a(COL_RIM_IDLE, 0.75),
			_clean_expand_left
		)
		if not _clean_expand_right:
			_draw_circle_btn(_rect_clean_drawer_right, _mod_a(COL_CHARCOAL_BG, 0.72), _mod_a(COL_RIM_IDLE, 0.75), false)

	# 7. Left Vertical Tactile Circular Action Stack
	if _is_left_stack_visible():
		var resc_on: bool = (_pressed_btn_id == "rescue") or _is_tipped
		_draw_circle_btn(_rect_rescue, COL_CRIMSON if _is_tipped else (COL_AMBER if resc_on else COL_CHARCOAL_BG), COL_CRIMSON_HI if _is_tipped else (COL_AMBER_HI if resc_on else COL_RIM_IDLE), resc_on)

		var mir_on: bool = (ProfileState != null and ProfileState.right_pip_mirror_enabled) if _is_cockpit_1p else (ProfileState != null and ProfileState.mirrors_enabled)
		_draw_circle_btn(_rect_mirror, COL_AMBER if mir_on else COL_CHARCOAL_BG, COL_AMBER_HI if mir_on else COL_RIM_IDLE, mir_on)

		if _rect_lights.size.x > 1.0:
			var l_on: bool = _headlights_on or _high_beam_on
			_draw_circle_btn(_rect_lights, COL_AMBER_HI if _high_beam_on else (COL_AMBER if _headlights_on else COL_CHARCOAL_BG), COL_AMBER_HI if l_on else COL_RIM_IDLE, l_on)

		var hz_lit: bool = _hazard_on and blink_turn
		_draw_circle_btn(_rect_hazard, COL_CRIMSON if hz_lit else COL_CHARCOAL_BG, COL_CRIMSON_HI if _hazard_on else COL_RIM_IDLE, _hazard_on)

		# Expandable Horn Row (1 / 2 / 3 + chevron)
		if _horn_row_expanded:
			for hi: int in range(3):
				var h_active: bool = _sent_horn_active and (_selected_horn_idx == hi)
				var h_sel: bool = (_selected_horn_idx == hi)
				_draw_circle_btn(
					_rect_horn_btns[hi],
					COL_AMBER if h_active else (Color(0.24, 0.16, 0.06, 0.84) if h_sel else COL_CHARCOAL_BG),
					COL_AMBER_HI if (h_active or h_sel) else COL_RIM_IDLE,
					h_active or h_sel
				)
		else:
			_draw_circle_btn(
				_rect_horn,
				COL_AMBER if _sent_horn_active else COL_CHARCOAL_BG,
				COL_AMBER_HI if _sent_horn_active else COL_RIM_IDLE,
				_sent_horn_active
			)
		_draw_circle_btn(_rect_horn_toggle, Color(0.10, 0.12, 0.15, 0.72), COL_RIM_SUBTLE, false)

	# 8. Right Upper Tactile Circular Action Stack (Y <= 238, clear of all 3D switches!)
	if _is_right_stack_visible():
		var cam_on: bool = (_pressed_btn_id == "camera")
		_draw_circle_btn(_rect_camera, COL_AMBER if cam_on else COL_CHARCOAL_BG, COL_AMBER_HI if cam_on else COL_RIM_IDLE, cam_on)

		_draw_circle_btn(_rect_parking, COL_CRIMSON if _parking_brake else COL_CHARCOAL_BG, COL_CRIMSON_HI if _parking_brake else COL_RIM_IDLE, _parking_brake)

		var wip_on: bool = _wiper_level > 0
		_draw_circle_btn(_rect_wiper, COL_AMBER if wip_on else COL_CHARCOAL_BG, COL_AMBER_HI if wip_on else COL_RIM_IDLE, wip_on)

		var ret_on: bool = _retarder_level > 0
		_draw_circle_btn(_rect_retarder, COL_AMBER if ret_on else COL_CHARCOAL_BG, COL_AMBER_HI if ret_on else COL_RIM_IDLE, ret_on)

		if _rect_door_front.size.x > 1.0:
			_draw_circle_btn(_rect_door_front, COL_AMBER if _door_front_open else COL_CHARCOAL_BG, COL_AMBER_HI if _door_front_open else COL_RIM_IDLE, _door_front_open)
		if _rect_luggage.size.x > 1.0:
			_draw_circle_btn(_rect_luggage, COL_AMBER if _luggage_any_open else COL_CHARCOAL_BG, COL_AMBER_HI if _luggage_any_open else COL_RIM_IDLE, _luggage_any_open)
		if _rect_kneel.size.x > 1.0:
			_draw_circle_btn(_rect_kneel, COL_AMBER if _is_kneeling else COL_CHARCOAL_BG, COL_AMBER_HI if _is_kneeling else COL_RIM_IDLE, _is_kneeling)
		if _rect_quick_look.size.x > 1.0:
			var ql_on: bool = (_sent_quick_look_dir != 0)
			_draw_circle_btn(_rect_quick_look, COL_AMBER if ql_on else COL_CHARCOAL_BG, COL_AMBER_HI if ql_on else COL_RIM_IDLE, ql_on)

		var tlm_on: bool = ProfileState != null and ProfileState.telemetry_overlay_enabled
		_draw_circle_btn(_rect_telemetry, COL_AMBER if tlm_on else COL_CHARCOAL_BG, COL_AMBER_HI if tlm_on else COL_RIM_IDLE, tlm_on)
		_draw_circle_btn(_rect_right_drawer_toggle, Color(0.10, 0.12, 0.15, 0.74), COL_RIM_SUBTLE, false)

	# 9. BUSSID Metallic-Tread Brake & Gas Pedals
	var gas_on: bool = _final_throttle > 0.02
	_draw_box(_rect_gas, _mod_a(COL_CHARCOAL_BG, ga), _mod_a(COL_AMBER_HI if gas_on else COL_RIM_IDLE, ga), 10, 2 if gas_on else 1)
	var brk_on: bool = _final_brake > 0.02
	_draw_box(_rect_brake, _mod_a(COL_CHARCOAL_BG, ga), _mod_a(COL_CRIMSON_HI if brk_on else COL_RIM_IDLE, ga), 10, 2 if brk_on else 1)

	# 10. Gearbox A/M Toggle & Shifter Slots
	var is_manual: bool = (_gearbox_mode == GameConstants.GearboxMode.MANUAL)
	_draw_box(_rect_am_toggle, _mod_a(COL_AMBER if is_manual else COL_CHARCOAL_BG, ga), _mod_a(COL_AMBER_HI if is_manual else COL_RIM_IDLE, ga), 7, 1)

	if not is_manual:
		for i: int in range(mini(4, _rect_auto_gears.size())):
			var gr: Rect2 = _rect_auto_gears[i]
			var active_g: bool = (_auto_gear == i)
			var g_bg: Color = COL_CHARCOAL_BG
			var g_bd: Color = COL_RIM_SUBTLE
			if active_g:
				if i == GameConstants.AutoGear.REVERSE:
					g_bg = COL_CRIMSON
					g_bd = COL_CRIMSON_HI
				else:
					g_bg = COL_AMBER
					g_bd = COL_AMBER_HI
			_draw_box(gr, _mod_a(g_bg, ga), _mod_a(g_bd, ga), 7, 2 if active_g else 1)
	else:
		_draw_box(_rect_manual_up, _mod_a(COL_CHARCOAL_BG, ga), _mod_a(COL_AMBER_HI, ga), 8, 1)
		_draw_box(_rect_manual_disp, _mod_a(COL_AMBER, ga), _mod_a(COL_AMBER_HI, ga), 7, 1)
		_draw_box(_rect_manual_down, _mod_a(COL_CHARCOAL_BG, ga), _mod_a(COL_AMBER_HI, ga), 8, 1)


func _draw_dynamic_pass1_atlas_rects(low_air: bool, blink_fast: bool) -> void:
	var ga: float = _ghost_alpha()

	# 1. Dynamic RPM, Air, Fuel Bars & Warm/Hot Brake Temp Pill inside Telemetry Strip
	var r: Rect2 = _rect_cluster_pill
	if r.size.x > 10.0:
		var rpm_ratio: float = clampf((_rpm - 500.0) / 1750.0, 0.0, 1.0)
		var rpm_col: Color = COL_GOOD if rpm_ratio < 0.70 else (COL_AMBER_HI if rpm_ratio < 0.88 else COL_CRIMSON_HI)
		_draw_solid_bar_on(_dyn_canvas, Rect2(r.position.x + 10.0, r.end.y - 7.0, maxf(2.0, 136.0 * rpm_ratio), 3.5), _mod_a(rpm_col, ga))

		var sub_x: float = r.position.x + 174.0
		var bar_w: float = maxf(36.0, r.end.x - sub_x - 56.0)
		var air_ratio: float = clampf(_air_bar / GameConstants.AIR_PRESSURE_MAX_BAR, 0.0, 1.0)
		var air_col: Color = COL_CRIMSON_HI if low_air else COL_AMBER_HI
		_draw_solid_bar_on(_dyn_canvas, Rect2(sub_x, r.position.y + 12.0, maxf(2.0, bar_w * air_ratio), 6.0), _mod_a(air_col, ga))

		var fuel_ratio: float = clampf(_fuel_liters / maxf(_max_fuel_liters, 1.0), 0.0, 1.0)
		var fuel_col: Color = COL_CRIMSON_HI if _fuel_liters < 45.0 else (COL_AMBER_HI if _fuel_liters < 100.0 else COL_GOOD)
		_draw_solid_bar_on(_dyn_canvas, Rect2(sub_x, r.position.y + 30.0, maxf(2.0, bar_w * fuel_ratio), 6.0), _mod_a(fuel_col, ga))

		# Compact Brake Temp Badge ONLY when warm/hot (> 220 C)
		if _brake_temp_c >= BRAKE_TEMP_SHOW_C:
			var bt_rect: Rect2 = Rect2(r.end.x - 52.0, r.end.y - 18.0, 46.0, 14.0)
			var bt_bg: Color = (COL_CRIMSON if blink_fast else COL_CRIMSON_DEEP) if _brake_temp_c >= BRAKE_TEMP_CRIT_C else (COL_AMBER if _brake_temp_c > BRAKE_TEMP_WARN_C else COL_AMBER_DEEP)
			_draw_solid_bar_on(_dyn_canvas, bt_rect, _mod_a(bt_bg, ga))

	# 2. Active Gas (Warm Amber) & Brake (Crimson) Analog Swipe Fill Bars
	if _final_throttle > 0.01:
		_draw_pedal_fill_bar_on(_dyn_canvas, _rect_gas, _final_throttle, _mod_a(Color(0.94, 0.51, 0.02, 0.86), ga))
	if _final_brake > 0.01:
		_draw_pedal_fill_bar_on(_dyn_canvas, _rect_brake, _final_brake, _mod_a(Color(0.85, 0.17, 0.17, 0.86), ga))

	# 3. Center Alert / Toast Banner
	if not _banner_msg.is_empty():
		_draw_box_on(_dyn_canvas, _rect_banner, _banner_bg, _banner_border, 8, _banner_border_w)


func _draw_dynamic_pass1b_steering_wheel(steer_mode: int) -> void:
	if steer_mode != GameConstants.SteeringMode.WHEEL or _tex_steering_wheel == null:
		return
	var wc: Vector2 = _rect_steer_box.get_center()
	var half_sz: Vector2 = _rect_steer_box.size * 0.5
	var visual_rad: float = deg_to_rad(_final_steer * WHEEL_MAX_VISUAL_DEG)
	var alpha: float = 0.48 if _hud_clean_mode else (0.98 if _touch_steer_active else 0.90)
	_dyn_canvas.draw_set_transform(wc, visual_rad, Vector2.ONE)
	_dyn_canvas.draw_texture_rect(_tex_steering_wheel, Rect2(-half_sz, _rect_steer_box.size), false, Color(1.0, 1.0, 1.0, alpha))
	_dyn_canvas.draw_set_transform(Vector2.ZERO, 0.0, Vector2.ONE)


func _draw_pedal_fill_bar_on(target: CanvasItem, rect: Rect2, amount: float, fill_col: Color) -> void:
	if amount > 0.01:
		var inner_pad: float = 4.0
		var max_h: float = rect.size.y - inner_pad * 2.0
		var fill_h: float = clampf(max_h * amount, 4.0, max_h)
		_draw_solid_bar_on(target, Rect2(rect.position.x + inner_pad, rect.end.y - inner_pad - fill_h, rect.size.x - inner_pad * 2.0, fill_h), fill_col)


# --- Pass 2: Single-Draw-Call Batched Triangle Arrays ---

func _draw_static_pass2_batched_vectors(steer_mode: int, blink_turn: bool) -> void:
	_building_dynamic_tris = false
	_tri_pts.clear()
	_tri_cols.clear()
	_tri_idx.clear()
	var ga: float = _ghost_alpha()

	# 1. Top-Left Pause & Eye Icons
	_push_icon(_rect_pause.grow(-10.0), "pause", COL_WHITE, 1.05)
	_push_icon(_rect_eye_clean.grow(-9.0), "eye_slash" if _hud_clean_mode else "eye_open", COL_WHITE, 1.0)

	# 2. Telemetry Strip Tiny Icons (Air Gauge + Fuel Pump)
	var r: Rect2 = _rect_cluster_pill
	if r.size.x > 10.0:
		_push_icon(Rect2(r.position.x + 154.0, r.position.y + 7.0, 16.0, 16.0), "air_gauge", _mod_a(COL_AMBER_HI, ga), 1.05)
		_push_icon(Rect2(r.position.x + 154.0, r.position.y + 25.0, 16.0, 16.0), "fuel", _mod_a(COL_GOOD, ga), 1.05)

	# 3. Steering Static Vectors (Buttons / Gyro)
	if steer_mode == GameConstants.SteeringMode.BUTTONS:
		_push_icon(Rect2(_rect_btn_steer_l.position + Vector2(16.0, 12.0), Vector2(_rect_btn_steer_l.size.x - 32.0, 48.0)), "arrow_left", _mod_a(COL_WHITE, ga), 1.2)
		_push_icon(Rect2(_rect_btn_steer_r.position + Vector2(16.0, 12.0), Vector2(_rect_btn_steer_r.size.x - 32.0, 48.0)), "arrow_right", _mod_a(COL_WHITE, ga), 1.2)
	elif steer_mode == GameConstants.SteeringMode.TILT_GYRO:
		var gy_ic_sz: float = minf(24.0, _rect_gyro_cal.size.y - 10.0)
		_push_icon(Rect2(_rect_gyro_cal.position + Vector2(8.0, (_rect_gyro_cal.size.y - gy_ic_sz) * 0.5), Vector2(gy_ic_sz, gy_ic_sz)), "gyro", _mod_a(COL_AMBER_HI, ga), 1.0)
		var track_y: float = _rect_gyro_bar.position.y + _rect_gyro_bar.size.y * 0.62
		var x_l: float = _rect_gyro_bar.position.x + 14.0
		var x_r: float = _rect_gyro_bar.end.x - 14.0
		var x_mid: float = (x_l + x_r) * 0.5
		_push_seg(Vector2(x_l, track_y), Vector2(x_r, track_y), 4.0, _mod_a(Color(0.32, 0.35, 0.40, 0.90), ga))
		_push_seg(Vector2(x_mid, track_y - 9.0), Vector2(x_mid, track_y + 9.0), 2.0, _mod_a(COL_MUTED, ga))

	# 5. Turn Signal Arrows
	var tl_lit: bool = (_turn_dir < 0 or _hazard_on) and blink_turn
	var tr_lit: bool = (_turn_dir > 0 or _hazard_on) and blink_turn
	_push_icon(_rect_turn_l.grow(-7.0), "turn_left", _mod_a(COL_WHITE if tl_lit else Color(0.88, 0.90, 0.94, 0.92), ga), 1.0)
	_push_icon(_rect_turn_r.grow(-7.0), "turn_right", _mod_a(COL_WHITE if tr_lit else Color(0.88, 0.90, 0.94, 0.92), ga), 1.0)

	# 6. Clean Mode Drawer Icons
	if _hud_clean_mode:
		_push_icon(_rect_clean_drawer_left.grow(-9.0), "grid_drawer", COL_WHITE, 1.0)
		if not _clean_expand_right:
			_push_icon(_rect_clean_drawer_right.grow(-9.0), "dots_drawer", COL_WHITE, 1.0)

	# 7. Left Circular Action Stack Icons
	if _is_left_stack_visible():
		_push_icon(_rect_rescue.grow(-8.0), "rescue", COL_WHITE, 1.0)
		_push_icon(_rect_mirror.grow(-8.0), "mirror", COL_WHITE, 1.0)
		if _rect_lights.size.x > 1.0:
			var l_pad: Rect2 = Rect2(_rect_lights.position.x + 8.0, _rect_lights.position.y + 5.0, _rect_lights.size.x - 16.0, _rect_lights.size.y - 16.0) if (_headlights_on or _high_beam_on) else _rect_lights.grow(-8.0)
			_push_icon(l_pad, "high_beam" if _high_beam_on else "headlight", COL_WHITE, 1.0)
		_push_icon(_rect_hazard.grow(-8.0), "hazard", COL_WHITE if _hazard_on else Color(0.98, 0.72, 0.68, 0.95), 1.0)
		if _horn_row_expanded:
			for hi: int in range(3):
				var hr: Rect2 = _rect_horn_btns[hi]
				_push_icon(Rect2(hr.position.x + 8.0, hr.position.y + 5.0, hr.size.x - 16.0, hr.size.y - 17.0), "horn", COL_WHITE, 1.0)
			_push_icon(_rect_horn_toggle.grow(-7.0), "chevron_left", COL_MUTED, 1.0)
		else:
			_push_icon(Rect2(_rect_horn.position.x + 8.0, _rect_horn.position.y + 5.0, _rect_horn.size.x - 16.0, _rect_horn.size.y - 17.0), "horn", COL_WHITE, 1.0)
			_push_icon(_rect_horn_toggle.grow(-7.0), "chevron_right", COL_MUTED, 1.0)

	# 8. Right Upper Circular Action Stack Icons
	if _is_right_stack_visible():
		_push_icon(Rect2(_rect_camera.position.x + 8.0, _rect_camera.position.y + 5.0, _rect_camera.size.x - 16.0, _rect_camera.size.y - 16.0), "camera", COL_WHITE, 1.0)
		_push_icon(_rect_parking.grow(-8.0), "parking_brake", COL_WHITE, 1.0)
		_push_icon(Rect2(_rect_wiper.position.x + 8.0, _rect_wiper.position.y + 5.0, _rect_wiper.size.x - 16.0, _rect_wiper.size.y - 16.0) if _wiper_level > 0 else _rect_wiper.grow(-8.0), "wiper", COL_WHITE, 1.0)
		_push_icon(Rect2(_rect_retarder.position.x + 8.0, _rect_retarder.position.y + 5.0, _rect_retarder.size.x - 16.0, _rect_retarder.size.y - 16.0), "retarder", COL_WHITE, 1.0)
		if _rect_door_front.size.x > 1.0:
			_push_icon(_rect_door_front.grow(-8.0), "door_front", COL_WHITE, 1.0)
		if _rect_luggage.size.x > 1.0:
			_push_icon(_rect_luggage.grow(-8.0), "luggage", COL_WHITE, 1.0)
		if _rect_kneel.size.x > 1.0:
			_push_icon(_rect_kneel.grow(-8.0), "kneel", COL_WHITE, 1.0)
		if _rect_quick_look.size.x > 1.0:
			_push_icon(_rect_quick_look.grow(-8.0), "quick_look", COL_WHITE, 1.0)
		_push_icon(_rect_telemetry.grow(-8.0), "telemetry", COL_WHITE, 1.0)
		_push_icon(_rect_right_drawer_toggle.grow(-10.0), "chevron_right" if (_right_drawer_expanded or (_hud_clean_mode and _clean_expand_right)) else "chevron_left", COL_MUTED, 1.0)

	# 9. Metallic-Tread BUSSID Pedals (tapered Gas plate + wider Brake plate + brushed treads)
	_push_pedal_metallic_treads(_rect_gas, true, ga)
	_push_pedal_metallic_treads(_rect_brake, false, ga)

	# 10. Manual Gearbox Shift Chevrons
	if _gearbox_mode == GameConstants.GearboxMode.MANUAL:
		var man_arrow_x: float = (_rect_manual_up.size.x - 22.0) * 0.5
		_push_icon(Rect2(_rect_manual_up.position + Vector2(man_arrow_x, 4.0), Vector2(22.0, 18.0)), "gear_up", _mod_a(COL_AMBER_HI, ga), 1.1)
		_push_icon(Rect2(_rect_manual_down.position + Vector2(man_arrow_x, 4.0), Vector2(22.0, 18.0)), "gear_down", _mod_a(COL_AMBER_HI, ga), 1.1)

	if _tri_idx.size() >= 3:
		RenderingServer.canvas_item_add_triangle_array(get_canvas_item(), _tri_idx, _tri_pts, _tri_cols)


func _draw_dynamic_pass2_batched_vectors(steer_mode: int) -> void:
	_building_dynamic_tris = true
	_dyn_tri_pts.clear()
	_dyn_tri_cols.clear()
	_dyn_tri_idx.clear()
	var ga: float = _ghost_alpha()

	# 1. Procedural 7-Segment Digital LCD Speedometer (000 + dim 888 ghost)
	var r: Rect2 = _rect_cluster_pill
	if r.size.x > 10.0:
		var spd: int = clampi(int(round(absf(_speed_kmh))), 0, 999)
		var lit_col: Color = COL_WHITE if spd < 85 else (COL_AMBER_HI if spd < 105 else COL_CRIMSON_HI)
		_push_7seg_speedometer(Vector2(r.position.x + 12.0, r.position.y + 9.0), 22.0, 34.0, 8.0, spd, _mod_a(lit_col, ga), _mod_a(Color(0.88, 0.90, 0.94, 0.11), ga))

	# 2. Live Heading-Up 2D Spline Mini-Map Road Ribbon, Bus Chevron & Floating Zoom +/- Buttons
	_push_minimap_vectors(ga)
	_push_disc(_rect_minimap_zoom_in.get_center(), _rect_minimap_zoom_in.size.x * 0.48, 16, _mod_a(Color(0.08, 0.09, 0.11, 0.88), ga))
	_push_arc(_rect_minimap_zoom_in.get_center(), _rect_minimap_zoom_in.size.x * 0.48, 0.0, TAU, 16, 1.4, _mod_a(COL_AMBER_HI if _pressed_btn_id == "zoom_in" else COL_RIM_IDLE, ga))
	_push_icon(_rect_minimap_zoom_in.grow(-5.0), "zoom_in", _mod_a(COL_WHITE, ga), 1.15)
	_push_disc(_rect_minimap_zoom_out.get_center(), _rect_minimap_zoom_out.size.x * 0.48, 16, _mod_a(Color(0.08, 0.09, 0.11, 0.88), ga))
	_push_arc(_rect_minimap_zoom_out.get_center(), _rect_minimap_zoom_out.size.x * 0.48, 0.0, TAU, 16, 1.4, _mod_a(COL_AMBER_HI if _pressed_btn_id == "zoom_out" else COL_RIM_IDLE, ga))
	_push_icon(_rect_minimap_zoom_out.grow(-5.0), "zoom_out", _mod_a(COL_WHITE, ga), 1.15)

	# 3. Steering Wheel Rim Angle Arc (or procedural fallback wheel if texture absent) / Gyro Indicator
	if steer_mode == GameConstants.SteeringMode.WHEEL:
		if _tex_steering_wheel == null:
			_push_steering_wheel_fallback_vectors(ga)
		else:
			var wc: Vector2 = _rect_steer_box.get_center()
			var wr: float = _rect_steer_box.size.x * 0.5 + 3.0
			_push_arc(wc, wr, 0.0, TAU, 32, 1.5, _mod_a(COL_RIM_SUBTLE, ga))
			if absf(_final_steer) > 0.02:
				var a0: float = -PI * 0.5
				var a1: float = a0 + _final_steer * (PI * 0.48)
				_push_arc(wc, wr, minf(a0, a1), maxf(a0, a1), 18, 3.2, _mod_a(COL_AMBER_HI, ga))
	elif steer_mode == GameConstants.SteeringMode.TILT_GYRO:
		var track_y: float = _rect_gyro_bar.position.y + _rect_gyro_bar.size.y * 0.62
		var x_l: float = _rect_gyro_bar.position.x + 14.0
		var x_r: float = _rect_gyro_bar.end.x - 14.0
		var x_mid: float = (x_l + x_r) * 0.5
		var dot_x: float = lerpf(x_l, x_r, (_final_steer + 1.0) * 0.5)
		_push_seg(Vector2(x_mid, track_y), Vector2(dot_x, track_y), 5.0, _mod_a(COL_AMBER_HI, ga))
		_push_disc(Vector2(dot_x, track_y), 8.5, 16, _mod_a(COL_WHITE, ga))

	# 4. Crisp metallic tread overlays over active analog pedal fills
	if _final_throttle > 0.01:
		_push_pedal_metallic_treads(_rect_gas, true, ga)
	if _final_brake > 0.01:
		_push_pedal_metallic_treads(_rect_brake, false, ga)

	_building_dynamic_tris = false
	if _dyn_tri_idx.size() >= 3:
		RenderingServer.canvas_item_add_triangle_array(_dyn_canvas.get_canvas_item(), _dyn_tri_idx, _dyn_tri_pts, _dyn_tri_cols)


func _push_pedal_metallic_treads(rect: Rect2, is_gas: bool, alpha_mult: float) -> void:
	if rect.size.x <= 8.0 or rect.size.y <= 16.0:
		return
	var top_in: float = 10.0 if is_gas else 7.0
	var bot_in: float = 7.0
	var p0: Vector2 = Vector2(rect.position.x + top_in, rect.position.y + 9.0)
	var p1: Vector2 = Vector2(rect.end.x - top_in, rect.position.y + 9.0)
	var p2: Vector2 = Vector2(rect.end.x - bot_in, rect.end.y - 26.0)
	var p3: Vector2 = Vector2(rect.position.x + bot_in, rect.end.y - 26.0)
	_push_quad(p0, p1, p2, p3, _mod_a(Color(0.22, 0.24, 0.28, 0.42), alpha_mult))
	var rib_count: int = 6 if is_gas else 5
	for i: int in range(rib_count):
		var frac: float = float(i) / float(maxi(rib_count - 1, 1))
		var y: float = lerpf(p0.y + 7.0, p2.y - 7.0, frac)
		var inset_x: float = lerpf(top_in + 5.0, bot_in + 5.0, frac)
		var xl: float = rect.position.x + inset_x
		var xr: float = rect.end.x - inset_x
		_push_quad(Vector2(xl, y - 1.6), Vector2(xr, y - 1.6), Vector2(xr, y + 0.4), Vector2(xl, y + 0.4), _mod_a(Color(0.84, 0.87, 0.92, 0.34), alpha_mult))
		_push_quad(Vector2(xl, y + 0.4), Vector2(xr, y + 0.4), Vector2(xr, y + 2.0), Vector2(xl, y + 2.0), _mod_a(Color(0.05, 0.06, 0.08, 0.48), alpha_mult))


func _push_7seg_speedometer(origin: Vector2, digit_w: float, digit_h: float, gap: float, speed_val: int, lit_col: Color, ghost_col: Color) -> void:
	@warning_ignore("integer_division")
	var d_h: int = (speed_val / 100) % 10
	@warning_ignore("integer_division")
	var d_t: int = (speed_val / 10) % 10
	var d_o: int = speed_val % 10
	var show_h: bool = speed_val >= 100
	var show_t: bool = speed_val >= 10

	_push_7seg_digit(origin, digit_w, digit_h, d_h if show_h else -1, lit_col, ghost_col)
	_push_7seg_digit(origin + Vector2(digit_w + gap, 0.0), digit_w, digit_h, d_t if show_t else -1, lit_col, ghost_col)
	_push_7seg_digit(origin + Vector2((digit_w + gap) * 2.0, 0.0), digit_w, digit_h, d_o, lit_col, ghost_col)


func _push_7seg_digit(pos: Vector2, w: float, h: float, digit: int, lit_col: Color, ghost_col: Color) -> void:
	var mask: int = SEVEN_SEG_MASKS[digit] if (digit >= 0 and digit <= 9) else 0
	var t: float = maxf(2.6, w * 0.16)
	var half_t: float = t * 0.5
	var slant: float = 2.2
	var mid_y: float = pos.y + h * 0.5
	var bot_y: float = pos.y + h
	var x0: float = pos.x
	var x1: float = pos.x + w

	# Horizontal segments: a (bit 0, top), g (bit 6, mid), d (bit 3, bot)
	_push_7seg_h_bar(x0 + slant + half_t + 1.0, x1 + slant - half_t - 1.0, pos.y + half_t, half_t, lit_col if (mask & 1) != 0 else ghost_col)
	_push_7seg_h_bar(x0 + slant * 0.5 + half_t + 1.0, x1 + slant * 0.5 - half_t - 1.0, mid_y, half_t, lit_col if (mask & 64) != 0 else ghost_col)
	_push_7seg_h_bar(x0 + half_t + 1.0, x1 - half_t - 1.0, bot_y - half_t, half_t, lit_col if (mask & 8) != 0 else ghost_col)

	# Vertical segments: f (bit 5, TL), b (bit 1, TR), e (bit 4, BL), c (bit 2, BR)
	_push_7seg_v_bar(x0 + slant + half_t, x0 + slant * 0.5 + half_t, pos.y + t + 0.6, mid_y - half_t - 0.6, half_t, lit_col if (mask & 32) != 0 else ghost_col)
	_push_7seg_v_bar(x1 + slant - half_t, x1 + slant * 0.5 - half_t, pos.y + t + 0.6, mid_y - half_t - 0.6, half_t, lit_col if (mask & 2) != 0 else ghost_col)
	_push_7seg_v_bar(x0 + slant * 0.5 + half_t, x0 + half_t, mid_y + half_t + 0.6, bot_y - t - 0.6, half_t, lit_col if (mask & 16) != 0 else ghost_col)
	_push_7seg_v_bar(x1 + slant * 0.5 - half_t, x1 - half_t, mid_y + half_t + 0.6, bot_y - t - 0.6, half_t, lit_col if (mask & 4) != 0 else ghost_col)


func _push_7seg_h_bar(xl: float, xr: float, yc: float, ht: float, col: Color) -> void:
	if xr - xl <= ht * 2.0:
		return
	var p_l: Vector2 = Vector2(xl, yc)
	var p_tl: Vector2 = Vector2(xl + ht, yc - ht)
	var p_tr: Vector2 = Vector2(xr - ht, yc - ht)
	var p_r: Vector2 = Vector2(xr, yc)
	var p_br: Vector2 = Vector2(xr - ht, yc + ht)
	var p_bl: Vector2 = Vector2(xl + ht, yc + ht)
	_push_quad(p_tl, p_tr, p_br, p_bl, col)
	_push_tri(p_l, p_tl, p_bl, col)
	_push_tri(p_r, p_br, p_tr, col)


func _push_7seg_v_bar(x_top: float, x_bot: float, yt: float, yb: float, ht: float, col: Color) -> void:
	if yb - yt <= ht * 2.0:
		return
	var p_t: Vector2 = Vector2(x_top, yt)
	var p_b: Vector2 = Vector2(x_bot, yb)
	var x_ti: float = lerpf(x_top, x_bot, ht / (yb - yt))
	var x_bi: float = lerpf(x_bot, x_top, ht / (yb - yt))
	var p_tl: Vector2 = Vector2(x_ti - ht, yt + ht)
	var p_tr: Vector2 = Vector2(x_ti + ht, yt + ht)
	var p_br: Vector2 = Vector2(x_bi + ht, yb - ht)
	var p_bl: Vector2 = Vector2(x_bi - ht, yb - ht)
	_push_quad(p_tl, p_tr, p_br, p_bl, col)
	_push_tri(p_t, p_tr, p_tl, col)
	_push_tri(p_b, p_bl, p_br, col)


func _push_minimap_vectors(alpha_mult: float) -> void:
	var view: Rect2 = _rect_minimap_view
	if view.size.x <= 10.0 or view.size.y <= 10.0:
		return
	var clip: Rect2 = view.grow(-3.0)
	var anchor: Vector2 = Vector2(view.position.x + view.size.x * 0.46, view.position.y + view.size.y * 0.64)

	# Subtle tactical grid lines inside mini-map viewport
	var grid_col: Color = _mod_a(Color(0.55, 0.60, 0.68, 0.12), alpha_mult)
	_push_seg(Vector2(clip.position.x, anchor.y), Vector2(clip.end.x, anchor.y), 1.0, grid_col)
	_push_seg(Vector2(anchor.x, clip.position.y), Vector2(anchor.x, clip.end.y), 1.0, grid_col)

	var bus_xz: Vector2 = Vector2.ZERO
	var fwd_xz: Vector2 = Vector2(0.0, -1.0)
	if _bus_phys != null and is_instance_valid(_bus_phys):
		var bp: Vector3 = _bus_phys.global_position
		bus_xz = Vector2(bp.x, bp.z)
		var bf: Vector3 = -_bus_phys.global_transform.basis.z
		var f2: Vector2 = Vector2(bf.x, bf.z)
		if f2.length_squared() > 0.0001:
			fwd_xz = f2.normalized()
	var right_xz: Vector2 = Vector2(-fwd_xz.y, fwd_xz.x)

	var zoom: float = clampf(ProfileState.minimap_zoom if ProfileState != null else 1.0, 0.60, 1.80)
	var px_per_m: float = 0.46 * zoom
	var casing_w: float = clampf(9.2 * zoom, 6.2, 13.0)
	var road_w: float = clampf(6.2 * zoom, 4.2, 9.2)
	var center_w: float = clampf(2.0 * zoom, 1.4, 3.0)
	var col_casing: Color = _mod_a(Color(0.24, 0.27, 0.32, 0.92), alpha_mult)
	var col_road: Color = _mod_a(Color(0.64, 0.68, 0.74, 0.94), alpha_mult)
	var col_gps: Color = _mod_a(COL_AMBER_HI, alpha_mult)

	var n: int = _minimap_route_pts.size()
	if n >= 2:
		var seg_count: int = n if _minimap_route_closed else (n - 1)
		var x_min: float = clip.position.x
		var x_max: float = clip.end.x
		var y_min: float = clip.position.y
		var y_max: float = clip.end.y
		for i: int in range(seg_count):
			var wa: Vector2 = _minimap_route_pts[i]
			var wb: Vector2 = _minimap_route_pts[(i + 1) % n]
			var ra: Vector2 = wa - bus_xz
			var rb: Vector2 = wb - bus_xz
			var pa: Vector2 = Vector2(anchor.x + ra.dot(right_xz) * px_per_m, anchor.y - ra.dot(fwd_xz) * px_per_m)
			var pb: Vector2 = Vector2(anchor.x + rb.dot(right_xz) * px_per_m, anchor.y - rb.dot(fwd_xz) * px_per_m)
			# Fast AABB reject before Liang-Barsky exact clip
			if maxf(pa.x, pb.x) < x_min or minf(pa.x, pb.x) > x_max or maxf(pa.y, pb.y) < y_min or minf(pa.y, pb.y) > y_max:
				continue
			# Zero-alloc inline Liang-Barsky clip to map viewport
			var dx: float = pb.x - pa.x
			var dy: float = pb.y - pa.y
			var t0: float = 0.0
			var t1: float = 1.0
			var accept: bool = true
			for edge: int in range(4):
				var p_val: float = 0.0
				var q_val: float = 0.0
				match edge:
					0:
						p_val = -dx
						q_val = pa.x - x_min
					1:
						p_val = dx
						q_val = x_max - pa.x
					2:
						p_val = -dy
						q_val = pa.y - y_min
					3:
						p_val = dy
						q_val = y_max - pa.y
				if absf(p_val) < 0.00001:
					if q_val < 0.0:
						accept = false
						break
				else:
					var r_t: float = q_val / p_val
					if p_val < 0.0:
						if r_t > t1:
							accept = false
							break
						if r_t > t0:
							t0 = r_t
					else:
						if r_t < t0:
							accept = false
							break
						if r_t < t1:
							t1 = r_t
			if accept and t1 >= t0:
				var ca: Vector2 = Vector2(pa.x + t0 * dx, pa.y + t0 * dy)
				var cb: Vector2 = Vector2(pa.x + t1 * dx, pa.y + t1 * dy)
				_push_seg(ca, cb, casing_w, col_casing)
				_push_seg(ca, cb, road_w, col_road)
				_push_seg(ca, cb, center_w, col_gps)

	# Directional Bus Chevron Marker (crimson-amber with crisp white outline)
	var tip: Vector2 = anchor + Vector2(0.0, -9.5)
	var wing_l: Vector2 = anchor + Vector2(-7.2, 6.5)
	var wing_r: Vector2 = anchor + Vector2(7.2, 6.5)
	var notch: Vector2 = anchor + Vector2(0.0, 2.8)
	_push_tri(tip + Vector2(0.0, -1.8), wing_r + Vector2(1.8, 1.4), notch + Vector2(0.0, 1.4), _mod_a(COL_WHITE, alpha_mult))
	_push_tri(tip + Vector2(0.0, -1.8), notch + Vector2(0.0, 1.4), wing_l + Vector2(-1.8, 1.4), _mod_a(COL_WHITE, alpha_mult))
	_push_tri(tip, wing_r, notch, _mod_a(COL_CRIMSON_HI, alpha_mult))
	_push_tri(tip, notch, wing_l, _mod_a(COL_AMBER_HI, alpha_mult))


func _push_steering_wheel_fallback_vectors(alpha_mult: float) -> void:
	var c: Vector2 = _rect_steer_box.get_center()
	var radius: float = _rect_steer_box.size.x * 0.45
	var ang: float = deg_to_rad(_final_steer * WHEEL_MAX_VISUAL_DEG)
	_push_arc(c, radius + 6.0, 0.0, TAU, 32, 1.5, _mod_a(COL_RIM_SUBTLE, alpha_mult))
	if absf(_final_steer) > 0.02:
		var a0: float = -PI * 0.5
		var a1: float = a0 + _final_steer * (PI * 0.48)
		_push_arc(c, radius + 6.0, minf(a0, a1), maxf(a0, a1), 18, 3.4, _mod_a(COL_AMBER_HI, alpha_mult))
	var spoke_angles: Array[float] = [-0.14, PI + 0.14, PI * 0.5]
	for sa: float in spoke_angles:
		var a: float = sa + ang
		_push_seg(c + Vector2(cos(a), sin(a)) * (radius * 0.24), c + Vector2(cos(a), sin(a)) * (radius * 0.92), 11.0, _mod_a(Color(0.24, 0.26, 0.30, 0.94), alpha_mult))
	_push_arc(c, radius, 0.0, TAU, 36, 13.0, _mod_a(Color(0.14, 0.15, 0.18, 0.96), alpha_mult))
	var top_a: float = -PI * 0.5 + ang
	_push_arc(c, radius, top_a - 0.12, top_a + 0.12, 8, 13.0, _mod_a(COL_AMBER_HI, alpha_mult))
	_push_disc(c, radius * 0.28, 20, _mod_a(Color(0.12, 0.13, 0.16, 0.98), alpha_mult))
	_push_arc(c, radius * 0.28, 0.0, TAU, 20, 2.0, _mod_a(COL_AMBER_HI, alpha_mult))


# --- Shared Batched Primitive Pushers (0 Heap Allocations) ---

func _push_quad(p0: Vector2, p1: Vector2, p2: Vector2, p3: Vector2, col: Color) -> void:
	if _building_dynamic_tris:
		var dbase: int = _dyn_tri_pts.size()
		_dyn_tri_pts.append(p0)
		_dyn_tri_pts.append(p1)
		_dyn_tri_pts.append(p2)
		_dyn_tri_pts.append(p3)
		_dyn_tri_cols.append(col)
		_dyn_tri_cols.append(col)
		_dyn_tri_cols.append(col)
		_dyn_tri_cols.append(col)
		_dyn_tri_idx.append(dbase)
		_dyn_tri_idx.append(dbase + 1)
		_dyn_tri_idx.append(dbase + 2)
		_dyn_tri_idx.append(dbase)
		_dyn_tri_idx.append(dbase + 2)
		_dyn_tri_idx.append(dbase + 3)
		return
	var base: int = _tri_pts.size()
	_tri_pts.append(p0)
	_tri_pts.append(p1)
	_tri_pts.append(p2)
	_tri_pts.append(p3)
	_tri_cols.append(col)
	_tri_cols.append(col)
	_tri_cols.append(col)
	_tri_cols.append(col)
	_tri_idx.append(base)
	_tri_idx.append(base + 1)
	_tri_idx.append(base + 2)
	_tri_idx.append(base)
	_tri_idx.append(base + 2)
	_tri_idx.append(base + 3)


func _push_tri(p0: Vector2, p1: Vector2, p2: Vector2, col: Color) -> void:
	if _building_dynamic_tris:
		var dbase: int = _dyn_tri_pts.size()
		_dyn_tri_pts.append(p0)
		_dyn_tri_pts.append(p1)
		_dyn_tri_pts.append(p2)
		_dyn_tri_cols.append(col)
		_dyn_tri_cols.append(col)
		_dyn_tri_cols.append(col)
		_dyn_tri_idx.append(dbase)
		_dyn_tri_idx.append(dbase + 1)
		_dyn_tri_idx.append(dbase + 2)
		return
	var base: int = _tri_pts.size()
	_tri_pts.append(p0)
	_tri_pts.append(p1)
	_tri_pts.append(p2)
	_tri_cols.append(col)
	_tri_cols.append(col)
	_tri_cols.append(col)
	_tri_idx.append(base)
	_tri_idx.append(base + 1)
	_tri_idx.append(base + 2)


func _push_seg(a: Vector2, b: Vector2, width: float, col: Color) -> void:
	var d: Vector2 = b - a
	var len_sq: float = d.length_squared()
	if len_sq < 0.0001:
		return
	var n: Vector2 = Vector2(-d.y, d.x) * (width * 0.5 / sqrt(len_sq))
	_push_quad(a - n, b - n, b + n, a + n, col)


func _push_polyline(pts: PackedVector2Array, width: float, col: Color) -> void:
	var count: int = pts.size()
	if count < 2:
		return
	var hw: float = width * 0.5
	for i: int in range(count - 1):
		var a: Vector2 = pts[i]
		var b: Vector2 = pts[i + 1]
		var d: Vector2 = b - a
		var l: float = d.length()
		if l < 0.001:
			continue
		var dir: Vector2 = d / l
		var n: Vector2 = Vector2(-dir.y, dir.x) * hw
		var ext: Vector2 = dir * (hw * 0.45)
		_push_quad(a - ext - n, b + ext - n, b + ext + n, a - ext + n, col)


func _push_rect_outline(rect: Rect2, width: float, col: Color) -> void:
	var x0: float = rect.position.x
	var y0: float = rect.position.y
	var x1: float = rect.end.x
	var y1: float = rect.end.y
	var hw: float = width * 0.5
	_push_quad(Vector2(x0 - hw, y0 - hw), Vector2(x1 + hw, y0 - hw), Vector2(x1 + hw, y0 + hw), Vector2(x0 - hw, y0 + hw), col)
	_push_quad(Vector2(x0 - hw, y1 - hw), Vector2(x1 + hw, y1 - hw), Vector2(x1 + hw, y1 + hw), Vector2(x0 - hw, y1 + hw), col)
	_push_quad(Vector2(x0 - hw, y0 + hw), Vector2(x0 + hw, y0 + hw), Vector2(x0 + hw, y1 - hw), Vector2(x0 - hw, y1 - hw), col)
	_push_quad(Vector2(x1 - hw, y0 + hw), Vector2(x1 + hw, y0 + hw), Vector2(x1 + hw, y1 - hw), Vector2(x1 - hw, y1 - hw), col)


func _push_arc(c: Vector2, radius: float, a0: float, a1: float, segs: int, width: float, col: Color) -> void:
	var n: int = maxi(segs, 3)
	var r_in: float = maxf(0.1, radius - width * 0.5)
	var r_out: float = radius + width * 0.5
	if _building_dynamic_tris:
		var dbase: int = _dyn_tri_pts.size()
		for i: int in range(n + 1):
			var a: float = lerpf(a0, a1, float(i) / float(n))
			var dir: Vector2 = Vector2(cos(a), sin(a))
			_dyn_tri_pts.append(c + dir * r_in)
			_dyn_tri_pts.append(c + dir * r_out)
			_dyn_tri_cols.append(col)
			_dyn_tri_cols.append(col)
		for i: int in range(n):
			var v: int = dbase + i * 2
			_dyn_tri_idx.append(v)
			_dyn_tri_idx.append(v + 1)
			_dyn_tri_idx.append(v + 3)
			_dyn_tri_idx.append(v)
			_dyn_tri_idx.append(v + 3)
			_dyn_tri_idx.append(v + 2)
		return
	var base: int = _tri_pts.size()
	for i: int in range(n + 1):
		var a: float = lerpf(a0, a1, float(i) / float(n))
		var dir: Vector2 = Vector2(cos(a), sin(a))
		_tri_pts.append(c + dir * r_in)
		_tri_pts.append(c + dir * r_out)
		_tri_cols.append(col)
		_tri_cols.append(col)
	for i: int in range(n):
		var v: int = base + i * 2
		_tri_idx.append(v)
		_tri_idx.append(v + 1)
		_tri_idx.append(v + 3)
		_tri_idx.append(v)
		_tri_idx.append(v + 3)
		_tri_idx.append(v + 2)


func _push_disc(c: Vector2, radius: float, segs: int, col: Color) -> void:
	var n: int = maxi(segs, 6)
	if _building_dynamic_tris:
		var dbase: int = _dyn_tri_pts.size()
		_dyn_tri_pts.append(c)
		_dyn_tri_cols.append(col)
		for i: int in range(n):
			var a: float = float(i) * (TAU / float(n))
			_dyn_tri_pts.append(c + Vector2(cos(a), sin(a)) * radius)
			_dyn_tri_cols.append(col)
		for i: int in range(n):
			var next_i: int = (i + 1) % n
			_dyn_tri_idx.append(dbase)
			_dyn_tri_idx.append(dbase + 1 + i)
			_dyn_tri_idx.append(dbase + 1 + next_i)
		return
	var base: int = _tri_pts.size()
	_tri_pts.append(c)
	_tri_cols.append(col)
	for i: int in range(n):
		var a: float = float(i) * (TAU / float(n))
		_tri_pts.append(c + Vector2(cos(a), sin(a)) * radius)
		_tri_cols.append(col)
	for i: int in range(n):
		var next_i: int = (i + 1) % n
		_tri_idx.append(base)
		_tri_idx.append(base + 1 + i)
		_tri_idx.append(base + 1 + next_i)


func _push_icon(rect: Rect2, icon_name: String, col: Color, width_scale: float = 1.0) -> void:
	var side: float = minf(rect.size.x, rect.size.y)
	if side <= 2.0:
		return
	var c: Vector2 = rect.position + rect.size * 0.5
	var r: float = side * 0.42
	var w: float = maxf(1.5, side * 0.088 * width_scale)

	match icon_name:
		"pause":
			var bw: float = maxf(w * 1.45, r * 0.34)
			var bh: float = r * 1.18
			var dx: float = r * 0.38
			var hbw: float = bw * 0.5
			var hbh: float = bh * 0.5
			_push_quad(Vector2(c.x - dx - hbw, c.y - hbh), Vector2(c.x - dx + hbw, c.y - hbh), Vector2(c.x - dx + hbw, c.y + hbh), Vector2(c.x - dx - hbw, c.y + hbh), col)
			_push_quad(Vector2(c.x + dx - hbw, c.y - hbh), Vector2(c.x + dx + hbw, c.y - hbh), Vector2(c.x + dx + hbw, c.y + hbh), Vector2(c.x + dx - hbw, c.y + hbh), col)
		"eye_open", "eye_slash":
			_push_arc(c + Vector2(0.0, r * 0.64), r * 1.12, -PI * 0.80, -PI * 0.20, 10, w, col)
			_push_arc(c + Vector2(0.0, -r * 0.64), r * 1.12, PI * 0.20, PI * 0.80, 10, w, col)
			_push_arc(c, r * 0.34, 0.0, TAU, 12, w * 0.9, col)
			_push_disc(c, r * 0.16, 8, col)
			if icon_name == "eye_slash":
				_push_seg(c + Vector2(-r * 0.82, r * 0.72), c + Vector2(r * 0.82, -r * 0.72), w * 1.18, col)
		"air_gauge":
			_push_arc(c, r * 0.86, PI * 0.78, TAU + PI * 0.22, 14, w, col)
			var n_a: float = -PI * 0.22
			_push_seg(c, c + Vector2(cos(n_a), sin(n_a)) * (r * 0.66), w * 1.05, col)
			_push_disc(c, r * 0.18, 8, col)
		"fuel":
			_push_rect_outline(Rect2(c + Vector2(-r * 0.72, -r * 0.78), Vector2(r * 0.96, r * 1.56)), w, col)
			_push_rect_outline(Rect2(c + Vector2(-r * 0.52, -r * 0.56), Vector2(r * 0.56, r * 0.42)), w * 0.82, col)
			_push_polyline(PackedVector2Array([
				c + Vector2(r * 0.24, -r * 0.16),
				c + Vector2(r * 0.58, -r * 0.16),
				c + Vector2(r * 0.58, r * 0.48),
				c + Vector2(r * 0.82, r * 0.48),
				c + Vector2(r * 0.82, -r * 0.44),
			]), w * 0.85, col)
		"mirror":
			_push_rect_outline(Rect2(c + Vector2(-r * 0.32, -r * 0.76), Vector2(r * 1.02, r * 1.52)), w, col)
			_push_polyline(PackedVector2Array([
				c + Vector2(-r * 0.92, -r * 0.44),
				c + Vector2(-r * 0.54, -r * 0.44),
				c + Vector2(-r * 0.32, -r * 0.22),
			]), w, col)
			_push_seg(c + Vector2(-r * 0.92, r * 0.36), c + Vector2(-r * 0.32, r * 0.36), w * 0.9, col)
			_push_seg(c + Vector2(-r * 0.08, -r * 0.42), c + Vector2(r * 0.38, -r * 0.04), w * 0.78, col)
		"grid_drawer":
			var dr: float = maxf(1.6, r * 0.20)
			for row: int in range(2):
				var py: float = c.y + (float(row) - 0.5) * (r * 0.82)
				for ci: int in range(3):
					_push_disc(Vector2(c.x + (float(ci) - 1.0) * (r * 0.60), py), dr, 8, col)
		"dots_drawer":
			var dr: float = maxf(1.8, r * 0.22)
			for i: int in range(-1, 2):
				_push_disc(c + Vector2(float(i) * (r * 0.64), 0.0), dr, 8, col)
		"chevron_left":
			_push_tri(c + Vector2(-r * 0.62, 0.0), c + Vector2(r * 0.46, -r * 0.66), c + Vector2(r * 0.46, r * 0.66), col)
		"chevron_right":
			_push_tri(c + Vector2(r * 0.62, 0.0), c + Vector2(-r * 0.46, r * 0.66), c + Vector2(-r * 0.46, -r * 0.66), col)
		"zoom_in":
			_push_seg(c + Vector2(-r * 0.68, 0.0), c + Vector2(r * 0.68, 0.0), w * 1.25, col)
			_push_seg(c + Vector2(0.0, -r * 0.68), c + Vector2(0.0, r * 0.68), w * 1.25, col)
		"zoom_out":
			_push_seg(c + Vector2(-r * 0.68, 0.0), c + Vector2(r * 0.68, 0.0), w * 1.25, col)
		"arrow_left":
			_push_icon_arrow(c, r, col, w, -1.0)
		"arrow_right":
			_push_icon_arrow(c, r, col, w, 1.0)
		"gyro":
			var half: Vector2 = Vector2(r * 0.56, r * 0.34)
			var ang: float = -0.26
			_push_polyline(PackedVector2Array([
				c + Vector2(-half.x, -half.y).rotated(ang),
				c + Vector2(half.x, -half.y).rotated(ang),
				c + Vector2(half.x, half.y).rotated(ang),
				c + Vector2(-half.x, half.y).rotated(ang),
				c + Vector2(-half.x, -half.y).rotated(ang),
			]), w, col)
			_push_arc(c, r * 0.94, PI * 0.72, PI * 1.28, 8, w * 0.85, col)
			_push_arc(c, r * 0.94, -PI * 0.28, PI * 0.28, 8, w * 0.85, col)
			_push_disc(c, r * 0.12, 8, col)
		"camera":
			_push_rect_outline(Rect2(c + Vector2(-r * 0.92, -r * 0.44), Vector2(r * 1.84, r * 1.16)), w, col)
			_push_polyline(PackedVector2Array([
				c + Vector2(-r * 0.45, -r * 0.44),
				c + Vector2(-r * 0.28, -r * 0.76),
				c + Vector2(r * 0.28, -r * 0.76),
				c + Vector2(r * 0.45, -r * 0.44),
			]), w, col)
			_push_arc(c + Vector2(0.0, r * 0.14), r * 0.36, 0.0, TAU, 14, w, col)
			_push_disc(c + Vector2(r * 0.58, -r * 0.20), r * 0.10, 8, col)
		"headlight":
			_push_icon_headlight(c, r, col, w, false)
		"high_beam":
			_push_icon_headlight(c, r, col, w, true)
		"hazard":
			_push_polyline(PackedVector2Array([
				c + Vector2(0.0, -r * 0.86),
				c + Vector2(r * 0.92, r * 0.72),
				c + Vector2(-r * 0.92, r * 0.72),
				c + Vector2(0.0, -r * 0.86),
			]), w, col)
			_push_polyline(PackedVector2Array([
				c + Vector2(0.0, -r * 0.36),
				c + Vector2(r * 0.44, r * 0.44),
				c + Vector2(-r * 0.44, r * 0.44),
				c + Vector2(0.0, -r * 0.36),
			]), w * 0.85, col)
		"wiper":
			var pivot: Vector2 = c + Vector2(0.0, r * 0.62)
			_push_arc(pivot, r * 1.15, -PI * 0.82, -PI * 0.18, 12, w, col)
			_push_arc(pivot, r * 0.46, -PI * 0.82, -PI * 0.18, 8, w * 0.8, col)
			_push_seg(pivot, pivot + Vector2(r * 0.56, -r * 1.06), w * 1.1, col)
			_push_disc(pivot, r * 0.15, 8, col)
		"door_front":
			_push_rect_outline(Rect2(c + Vector2(-r * 0.72, -r * 0.82), Vector2(r * 1.44, r * 1.64)), w, col)
			_push_seg(c + Vector2(-r * 0.08, -r * 0.82), c + Vector2(-r * 0.08, r * 0.82), w * 0.85, col)
			_push_rect_outline(Rect2(c + Vector2(-r * 0.54, -r * 0.60), Vector2(r * 0.32, r * 0.62)), w * 0.78, col)
			_push_seg(c + Vector2(r * 0.14, 0.0), c + Vector2(r * 0.56, 0.0), w * 0.9, col)
			_push_polyline(PackedVector2Array([
				c + Vector2(r * 0.36, -r * 0.22),
				c + Vector2(r * 0.56, 0.0),
				c + Vector2(r * 0.36, r * 0.22),
			]), w * 0.9, col)
		"luggage":
			_push_rect_outline(Rect2(c + Vector2(-r * 0.84, -r * 0.40), Vector2(r * 1.68, r * 1.14)), w, col)
			_push_polyline(PackedVector2Array([
				c + Vector2(-r * 0.34, -r * 0.40),
				c + Vector2(-r * 0.34, -r * 0.78),
				c + Vector2(r * 0.34, -r * 0.78),
				c + Vector2(r * 0.34, -r * 0.40),
			]), w * 0.9, col)
			_push_seg(c + Vector2(-r * 0.32, -r * 0.40), c + Vector2(-r * 0.32, r * 0.74), w * 0.8, col)
			_push_seg(c + Vector2(r * 0.32, -r * 0.40), c + Vector2(r * 0.32, r * 0.74), w * 0.8, col)
		"kneel":
			_push_rect_outline(Rect2(c + Vector2(-r * 0.84, -r * 0.78), Vector2(r * 1.68, r * 0.72)), w, col)
			_push_seg(c + Vector2(-r * 0.92, r * 0.78), c + Vector2(r * 0.92, r * 0.78), w * 0.9, col)
			_push_seg(c + Vector2(0.0, 0.0), c + Vector2(0.0, r * 0.62), w * 1.05, col)
			_push_polyline(PackedVector2Array([
				c + Vector2(-r * 0.34, r * 0.30),
				c + Vector2(0.0, r * 0.64),
				c + Vector2(r * 0.34, r * 0.30),
			]), w * 1.05, col)
		"quick_look":
			var arc_c: Vector2 = c + Vector2(0.0, r * 0.28)
			_push_arc(arc_c, r * 0.76, -PI * 0.92, -PI * 0.14, 12, w * 1.1, col)
			var tip: Vector2 = arc_c + Vector2(cos(-PI * 0.14), sin(-PI * 0.14)) * (r * 0.76)
			_push_polyline(PackedVector2Array([
				tip + Vector2(-r * 0.38, -r * 0.18),
				tip,
				tip + Vector2(-r * 0.08, -r * 0.42),
			]), w * 1.1, col)
			_push_disc(c + Vector2(-r * 0.54, r * 0.36), r * 0.15, 8, col)
		"horn":
			_push_quad(
				c + Vector2(-r * 0.82, -r * 0.16),
				c + Vector2(-r * 0.16, -r * 0.18),
				c + Vector2(-r * 0.16, r * 0.18),
				c + Vector2(-r * 0.82, r * 0.16),
				col
			)
			_push_quad(
				c + Vector2(-r * 0.16, -r * 0.18),
				c + Vector2(r * 0.42, -r * 0.62),
				c + Vector2(r * 0.42, r * 0.62),
				c + Vector2(-r * 0.16, r * 0.18),
				col
			)
			_push_arc(c + Vector2(r * 0.42, 0.0), r * 0.34, -0.78, 0.78, 8, w * 0.95, col)
			_push_arc(c + Vector2(r * 0.42, 0.0), r * 0.62, -0.78, 0.78, 10, w * 0.90, col)
		"retarder":
			_push_arc(c, r * 0.56, 0.0, TAU, 16, w, col)
			_push_arc(c, r * 0.94, -PI * 0.34, PI * 0.34, 8, w * 1.15, col)
			_push_arc(c, r * 0.94, PI * 0.66, PI * 1.34, 8, w * 1.15, col)
			for i: int in range(3):
				var a: float = float(i) * (TAU / 3.0) - PI * 0.5
				_push_seg(c, c + Vector2(cos(a), sin(a)) * (r * 0.50), w * 0.85, col)
			_push_disc(c, r * 0.15, 8, col)
		"parking_brake":
			_push_arc(c, r * 0.66, 0.0, TAU, 16, w * 0.95, col)
			_push_arc(c, r * 0.98, -PI * 0.32, PI * 0.32, 8, w * 1.1, col)
			_push_arc(c, r * 0.98, PI * 0.68, PI * 1.32, 8, w * 1.1, col)
			var x_l: float = c.x - r * 0.18
			_push_seg(Vector2(x_l, c.y + r * 0.36), Vector2(x_l, c.y - r * 0.36), w * 1.1, col)
			_push_seg(Vector2(x_l, c.y - r * 0.36), Vector2(c.x + r * 0.10, c.y - r * 0.36), w * 1.1, col)
			_push_seg(Vector2(x_l, c.y + r * 0.02), Vector2(c.x + r * 0.10, c.y + r * 0.02), w * 1.1, col)
			_push_arc(Vector2(c.x + r * 0.10, c.y - r * 0.17), r * 0.19, -PI * 0.5, PI * 0.5, 8, w * 1.1, col)
		"rescue":
			_push_arc(c, r * 0.74, -PI * 0.25, PI * 1.35, 16, w * 1.05, col)
			var tip: Vector2 = c + Vector2(cos(-PI * 0.25), sin(-PI * 0.25)) * (r * 0.74)
			_push_polyline(PackedVector2Array([
				tip + Vector2(-r * 0.36, -r * 0.06),
				tip,
				tip + Vector2(r * 0.04, -r * 0.38),
			]), w * 1.05, col)
			_push_seg(c + Vector2(0.0, r * 0.28), c + Vector2(0.0, -r * 0.26), w * 0.9, col)
			_push_polyline(PackedVector2Array([
				c + Vector2(-r * 0.20, -r * 0.06),
				c + Vector2(0.0, -r * 0.26),
				c + Vector2(r * 0.20, -r * 0.06),
			]), w * 0.9, col)
		"telemetry":
			_push_rect_outline(Rect2(c + Vector2(-r * 0.88, -r * 0.74), Vector2(r * 1.76, r * 1.48)), w * 0.9, col)
			_push_polyline(PackedVector2Array([
				c + Vector2(-r * 0.68, r * 0.18),
				c + Vector2(-r * 0.34, r * 0.18),
				c + Vector2(-r * 0.16, -r * 0.44),
				c + Vector2(r * 0.08, r * 0.42),
				c + Vector2(r * 0.30, -r * 0.18),
				c + Vector2(r * 0.68, -r * 0.18),
			]), w, col)
		"turn_left":
			_push_icon_turn(c, r, col, -1.0)
		"turn_right":
			_push_icon_turn(c, r, col, 1.0)
		"gear_up":
			_push_icon_gear_shift(c, r, col, w, -1.0)
		"gear_down":
			_push_icon_gear_shift(c, r, col, w, 1.0)
		_:
			_push_arc(c, r * 0.75, 0.0, TAU, 14, w, col)


func _push_icon_arrow(c: Vector2, r: float, col: Color, w: float, dir: float) -> void:
	var tip: Vector2 = c + Vector2(dir * r * 0.85, 0.0)
	var tail: Vector2 = c + Vector2(-dir * r * 0.80, 0.0)
	var wing_top: Vector2 = c + Vector2(dir * r * 0.12, -r * 0.68)
	var wing_bot: Vector2 = c + Vector2(dir * r * 0.12, r * 0.68)
	_push_seg(tail, tip, w * 1.15, col)
	_push_polyline(PackedVector2Array([wing_top, tip, wing_bot]), w * 1.15, col)


func _push_icon_headlight(c: Vector2, r: float, col: Color, w: float, high: bool) -> void:
	var lamp_c: Vector2 = c + Vector2(r * 0.12, 0.0)
	_push_arc(lamp_c, r * 0.62, -PI * 0.5, PI * 0.5, 10, w, col)
	_push_seg(lamp_c + Vector2(0.0, -r * 0.62), lamp_c + Vector2(0.0, r * 0.62), w, col)
	var ray_count: int = 4 if high else 3
	for i: int in range(ray_count):
		var frac: float = (float(i) / float(ray_count - 1)) * 2.0 - 1.0
		var y0: float = frac * r * 0.48
		var dy: float = 0.0 if high else r * 0.28
		_push_seg(c + Vector2(-r * 0.14, y0), c + Vector2(-r * 0.92, y0 + dy), w * 0.92, col)


func _push_icon_turn(c: Vector2, r: float, col: Color, dir: float) -> void:
	_push_quad(
		c + Vector2(-dir * r * 0.82, -r * 0.30),
		c + Vector2(dir * r * 0.04, -r * 0.30),
		c + Vector2(dir * r * 0.04, r * 0.30),
		c + Vector2(-dir * r * 0.82, r * 0.30),
		col
	)
	_push_tri(
		c + Vector2(dir * r * 0.04, -r * 0.72),
		c + Vector2(dir * r * 0.88, 0.0),
		c + Vector2(dir * r * 0.04, r * 0.72),
		col
	)


func _push_icon_gear_shift(c: Vector2, r: float, col: Color, w: float, y_dir: float) -> void:
	for offset_idx: int in range(2):
		var y_off: float = (float(offset_idx) - 0.5) * r * 0.62
		var apex: Vector2 = c + Vector2(0.0, y_off + y_dir * r * 0.32)
		var left_pt: Vector2 = c + Vector2(-r * 0.62, y_off - y_dir * r * 0.20)
		var right_pt: Vector2 = c + Vector2(r * 0.62, y_off - y_dir * r * 0.20)
		_push_polyline(PackedVector2Array([left_pt, apex, right_pt]), w * 1.15, col)


# --- Pass 3: Consecutive Font-Grouped Text Rendering (Minimizes Font Atlas Batch Breaks) ---

func _draw_static_pass3_text(f_disp: Font, f_body: Font, steer_mode: int) -> void:
	var ga: float = _ghost_alpha()
	var en: bool = _is_en()

	# Group A: Display Bold font (Gear badge, Shifter slots, Pedal labels, Horn numbers)
	var r: Rect2 = _rect_cluster_pill
	if r.size.x > 10.0:
		var gear_rect: Rect2 = Rect2(r.position.x + 104.0, r.position.y + 8.0, 42.0, 42.0)
		draw_string(f_disp, Vector2(gear_rect.position.x, gear_rect.position.y + 28.0), _gear_label, HORIZONTAL_ALIGNMENT_CENTER, gear_rect.size.x, 19, _mod_a(COL_WHITE, ga))

	if _is_left_stack_visible():
		if _rect_lights.size.x > 1.0 and (_headlights_on or _high_beam_on):
			var l_tag: String = ("HI" if en else "PHA") if _high_beam_on else ("LO" if en else "COS")
			draw_string(f_disp, Vector2(_rect_lights.position.x, _rect_lights.end.y - 4.0), l_tag, HORIZONTAL_ALIGNMENT_CENTER, _rect_lights.size.x, 8, COL_WHITE)
		if _horn_row_expanded:
			for hi: int in range(3):
				var hr: Rect2 = _rect_horn_btns[hi]
				draw_string(f_disp, Vector2(hr.position.x, hr.end.y - 4.0), "%d" % (hi + 1), HORIZONTAL_ALIGNMENT_CENTER, hr.size.x, 10, COL_GOLD if _selected_horn_idx == hi else COL_WHITE)
		else:
			draw_string(f_disp, Vector2(_rect_horn.position.x, _rect_horn.end.y - 4.0), "%d" % (_selected_horn_idx + 1), HORIZONTAL_ALIGNMENT_CENTER, _rect_horn.size.x, 10, COL_GOLD)

	if _is_right_stack_visible():
		draw_string(f_disp, Vector2(_rect_camera.position.x, _rect_camera.end.y - 4.0), _get_camera_index_label(_camera_mode_id), HORIZONTAL_ALIGNMENT_CENTER, _rect_camera.size.x, 9, COL_WHITE)
		if _wiper_level > 0:
			draw_string(f_disp, Vector2(_rect_wiper.position.x, _rect_wiper.end.y - 4.0), "W%d" % _wiper_level, HORIZONTAL_ALIGNMENT_CENTER, _rect_wiper.size.x, 8, COL_WHITE)
		draw_string(f_disp, Vector2(_rect_retarder.position.x, _rect_retarder.end.y - 4.0), "R%d" % _retarder_level, HORIZONTAL_ALIGNMENT_CENTER, _rect_retarder.size.x, 9, COL_WHITE if _retarder_level > 0 else COL_MUTED)

	draw_string(f_disp, Vector2(_rect_gas.position.x, _rect_gas.end.y - 8.0), "GAS" if en else "GA", HORIZONTAL_ALIGNMENT_CENTER, _rect_gas.size.x, 11, _mod_a(COL_WHITE, ga))
	draw_string(f_disp, Vector2(_rect_brake.position.x, _rect_brake.end.y - 8.0), "BRAKE" if en else "PHANH", HORIZONTAL_ALIGNMENT_CENTER, _rect_brake.size.x, 11, _mod_a(COL_WHITE, ga))

	var is_manual: bool = (_gearbox_mode == GameConstants.GearboxMode.MANUAL)
	draw_string(f_disp, Vector2(_rect_am_toggle.position.x, _rect_am_toggle.position.y + 16.0), "M" if is_manual else "AUTO", HORIZONTAL_ALIGNMENT_CENTER, _rect_am_toggle.size.x, 11, _mod_a(COL_WHITE, ga))

	if not is_manual:
		var labels: Array[String] = ["P", "R", "N", "D"]
		for i: int in range(mini(4, _rect_auto_gears.size())):
			var gr: Rect2 = _rect_auto_gears[i]
			var active_g: bool = (_auto_gear == i)
			draw_string(f_disp, Vector2(gr.position.x, gr.position.y + gr.size.y * 0.5 + 5.0), labels[i], HORIZONTAL_ALIGNMENT_CENTER, gr.size.x, 14, _mod_a(COL_WHITE if active_g else COL_MUTED, ga))
	else:
		draw_string(f_disp, Vector2(_rect_manual_up.position.x, _rect_manual_up.end.y - 6.0), "M+", HORIZONTAL_ALIGNMENT_CENTER, _rect_manual_up.size.x, 11, _mod_a(COL_WHITE, ga))
		draw_string(f_disp, Vector2(_rect_manual_disp.position.x, _rect_manual_disp.position.y + 20.0), _gear_label, HORIZONTAL_ALIGNMENT_CENTER, _rect_manual_disp.size.x, 13, _mod_a(COL_WHITE, ga))
		draw_string(f_disp, Vector2(_rect_manual_down.position.x, _rect_manual_down.end.y - 6.0), "M-", HORIZONTAL_ALIGNMENT_CENTER, _rect_manual_down.size.x, 11, _mod_a(COL_WHITE, ga))

	# Group B: Body SemiBold font (km/h unit, Steering button/gyro labels)
	if r.size.x > 10.0:
		draw_string(f_body, Vector2(r.position.x + 12.0, r.position.y + 52.0), "km/h", HORIZONTAL_ALIGNMENT_CENTER, 86.0, 10, _mod_a(COL_MUTED, ga))

	if steer_mode == GameConstants.SteeringMode.BUTTONS:
		draw_string(f_body, Vector2(_rect_btn_steer_l.position.x, _rect_btn_steer_l.end.y - 10.0), "LEFT" if en else "TRÁI", HORIZONTAL_ALIGNMENT_CENTER, _rect_btn_steer_l.size.x, 12, _mod_a(COL_WHITE, ga))
		draw_string(f_body, Vector2(_rect_btn_steer_r.position.x, _rect_btn_steer_r.end.y - 10.0), "RIGHT" if en else "PHẢI", HORIZONTAL_ALIGNMENT_CENTER, _rect_btn_steer_r.size.x, 12, _mod_a(COL_WHITE, ga))
	elif steer_mode == GameConstants.SteeringMode.TILT_GYRO:
		var gy_fs: int = 10 if _rect_gyro_cal.size.x < 150.0 else 11
		draw_string(f_body, Vector2(_rect_gyro_cal.position.x + 30.0, _rect_gyro_cal.position.y + _rect_gyro_cal.size.y * 0.5 + 4.5), "ZERO GYRO" if en else "CÂN BẰNG 0", HORIZONTAL_ALIGNMENT_CENTER, _rect_gyro_cal.size.x - 34.0, gy_fs, _mod_a(COL_WHITE, ga))
		draw_string(f_body, Vector2(_rect_gyro_bar.position.x, _rect_gyro_bar.position.y + 16.0), "TILT GYRO" if en else "NGHIÊNG MÁY", HORIZONTAL_ALIGNMENT_CENTER, _rect_gyro_bar.size.x, 10, _mod_a(COL_MUTED, ga))


func _draw_dynamic_pass3_text(f_disp: Font, f_body: Font, blink_fast: bool, low_air: bool) -> void:
	var ga: float = _ghost_alpha()

	# Group A: Display Bold font (Clock, Air/Fuel/VND/BrakeTemp readouts, Pedal %)
	_dyn_canvas.draw_string(f_disp, Vector2(_rect_clock.position.x, _rect_clock.position.y + 14.5), _get_clock_text(), HORIZONTAL_ALIGNMENT_CENTER, _rect_clock.size.x, 12, _mod_a(COL_WHITE, ga))

	var r: Rect2 = _rect_cluster_pill
	if r.size.x > 10.0:
		var air_col: Color = COL_CRIMSON_HI if (low_air and blink_fast) else COL_WHITE
		_dyn_canvas.draw_string(f_disp, Vector2(r.end.x - 52.0, r.position.y + 19.0), "%.1fb" % _air_bar, HORIZONTAL_ALIGNMENT_RIGHT, 44.0, 11, _mod_a(air_col, ga))

		var fuel_col: Color = COL_CRIMSON_HI if _fuel_liters < 45.0 else COL_WHITE
		_dyn_canvas.draw_string(f_disp, Vector2(r.end.x - 52.0, r.position.y + 37.0), "%d L" % int(round(_fuel_liters)), HORIZONTAL_ALIGNMENT_RIGHT, 44.0, 11, _mod_a(fuel_col, ga))

		var bal_vnd: int = ProfileState.balance_vnd if ProfileState != null else 25000000
		var vnd_str: String = Localization.format_vnd(bal_vnd, true) if Localization != null else ("%d đ" % bal_vnd)
		var vnd_w: float = (r.end.x - (r.position.x + 156.0) - (58.0 if _brake_temp_c >= BRAKE_TEMP_SHOW_C else 8.0))
		_dyn_canvas.draw_string(f_disp, Vector2(r.position.x + 156.0, r.end.y - 7.0), vnd_str, HORIZONTAL_ALIGNMENT_LEFT, maxf(64.0, vnd_w), 11, _mod_a(COL_GOLD, ga))

		if _brake_temp_c >= BRAKE_TEMP_SHOW_C:
			_dyn_canvas.draw_string(f_disp, Vector2(r.end.x - 52.0, r.end.y - 7.0), "%dC" % int(round(_brake_temp_c)), HORIZONTAL_ALIGNMENT_CENTER, 46.0, 10, _mod_a(COL_WHITE, ga))

	var en: bool = _is_en()
	if _final_throttle > 0.01:
		if _final_throttle > 0.02:
			_dyn_canvas.draw_string(f_disp, Vector2(_rect_gas.position.x, _rect_gas.end.y - 23.0), "%d%%" % int(round(_final_throttle * 100.0)), HORIZONTAL_ALIGNMENT_CENTER, _rect_gas.size.x, 11, _mod_a(COL_WHITE, ga))
		_dyn_canvas.draw_string(f_disp, Vector2(_rect_gas.position.x, _rect_gas.end.y - 8.0), "GAS" if en else "GA", HORIZONTAL_ALIGNMENT_CENTER, _rect_gas.size.x, 11, _mod_a(COL_WHITE, ga))
	if _final_brake > 0.01:
		if _final_brake > 0.02:
			_dyn_canvas.draw_string(f_disp, Vector2(_rect_brake.position.x, _rect_brake.end.y - 23.0), "%d%%" % int(round(_final_brake * 100.0)), HORIZONTAL_ALIGNMENT_CENTER, _rect_brake.size.x, 11, _mod_a(COL_WHITE, ga))
		_dyn_canvas.draw_string(f_disp, Vector2(_rect_brake.position.x, _rect_brake.end.y - 8.0), "BRAKE" if en else "PHANH", HORIZONTAL_ALIGNMENT_CENTER, _rect_brake.size.x, 11, _mod_a(COL_WHITE, ga))

	# Group B: Body SemiBold font (Mini-Map Zone Header, Center Alert/Toast Banner)
	_dyn_canvas.draw_string(f_body, Vector2(_rect_minimap_hdr.position.x + 6.0, _rect_minimap_hdr.position.y + 14.0), _zone_label, HORIZONTAL_ALIGNMENT_CENTER, _rect_minimap_hdr.size.x - 12.0, 11, _mod_a(COL_WHITE, ga))

	if not _banner_msg.is_empty():
		_dyn_canvas.draw_string(f_body, Vector2(_rect_banner.position.x + 8.0, _rect_banner.position.y + 22.0), _banner_msg, HORIZONTAL_ALIGNMENT_CENTER, _rect_banner.size.x - 16.0, 12, _banner_txt_col)
