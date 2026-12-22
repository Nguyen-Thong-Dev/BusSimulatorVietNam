class_name DrivingHUD
extends Control

# BUSSID-Grade Vietnamese Mobile Driving HUD (v0.1.11, iOS + Android + Desktop)
# - Dynamic DisplayServer.get_display_safe_area() layout (16:9 1280x720 & 19.5:9 notched)
# - Split 2-Layer Dirty-Checked 3-Pass Mobile 2D Renderer (v0.1.11 + BUG-V010-P2-A):
#     Layer 0 (Parent DrivingHUD): Static/state-toggled cards, borders, icons & labels (0 Hz redraw at cruise/idle!)
#     Layer 1 (Child _dyn_canvas): Fast-changing telemetry digits, bars, wheel/gyro, active pedal fill & toast banner
#     Each layer uses: Pass 1 (128x32 SDF atlas) + Pass 2 (single triangle array) + Pass 3 (batched font strings) -> <= 10 DC!
# - True multi-touch finger tracking: simultaneous Wheel/Buttons/Gyro + Analog Swipe Pedals + Horn
# - Strict InputEvent.DEVICE_ID_EMULATION suppression (zero iOS double-taps)
# - 1P Cockpit tap-through to 3D dashboard switches & optional aux HUD auto-hide
# - Full additive desktop keyboard controls (WASD, E/Q, M, R, Space, C, L/K, Z/X/H, V, O/P, F, T, N, 1-4, Backspace, Esc)

const MOUSE_FINGER_ID: int = -100
const WHEEL_MAX_VISUAL_DEG: float = 450.0
const TAP_MAX_DIST_PX: float = 14.0
const TAP_MAX_TIME_SEC: float = 0.25

const ATLAS_TILE_SIZE: float = 32.0
const ATLAS_SLICE_MARGIN: float = 10.0
const ATLAS_FILL_X: float = 0.0
const ATLAS_BORDER_X: float = 32.0
const ATLAS_CIRCLE_SRC: Rect2 = Rect2(64.0, 0.0, 32.0, 32.0)
const ATLAS_WHITE_SRC: Rect2 = Rect2(104.0, 8.0, 16.0, 16.0)

const ZONE_ITEMS: Array[Dictionary] = [
	{"id": "yard", "short": "1. San Ben", "label": "San Ben Xe & Lui Chuong"},
	{"id": "bumps", "short": "2. Duong Xau", "label": "Duong Loi Lom & Giam Xoc"},
	{"id": "mountain", "short": "3. Doc Deo", "label": "Doc Deo 10% & Cua Tay Ao"},
	{"id": "highway", "short": "4. Quoc Lo", "label": "Quoc Lo 4 Lan Toc Do Cao"},
]

const TOP_BTN_ORDER: Array[Dictionary] = [
	{"id": "camera", "aux": false},
	{"id": "lights", "aux": true},
	{"id": "wiper", "aux": true},
	{"id": "door_front", "aux": true},
	{"id": "door_mid", "aux": true},
	{"id": "time", "aux": false},
	{"id": "teleport", "aux": false},
	{"id": "rescue", "aux": false},
	{"id": "telemetry", "aux": false},
	{"id": "settings", "aux": false},
]

# Bound scene systems
var _bus: Node = null
var _world_streamer: Node = null
var _env_lighting: Node = null

# Single shared procedural SDF UI atlas & disjoint Static / Dynamic Pass-2 triangle mesh buffers (zero per-frame allocs)
var _ui_atlas_tex: ImageTexture = null
var _tri_pts: PackedVector2Array = PackedVector2Array()
var _tri_cols: PackedColorArray = PackedColorArray()
var _tri_idx: PackedInt32Array = PackedInt32Array()

var _dyn_canvas: Control = null
var _dyn_tri_pts: PackedVector2Array = PackedVector2Array()
var _dyn_tri_cols: PackedColorArray = PackedColorArray()
var _dyn_tri_idx: PackedInt32Array = PackedInt32Array()
var _building_dynamic_tris: bool = false

# Computed responsive layout rects (logical viewport coords)
var _safe_margins: Vector4 = Vector4.ZERO # left, top, right, bottom
var _rect_cluster_pill: Rect2 = Rect2()
var _rect_top_bar: Rect2 = Rect2()
var _top_btn_rects: Dictionary = {} # bid -> Rect2 (only visible buttons)
var _top_visible_ids: Array[String] = []
var _rect_teleport_panel: Rect2 = Rect2()
var _rect_teleport_items: Array[Rect2] = []
var _teleport_open: bool = false
var _pressed_top_btn_id: String = ""

var _rect_banner: Rect2 = Rect2()
var _rect_steer_box: Rect2 = Rect2()
var _rect_btn_steer_l: Rect2 = Rect2()
var _rect_btn_steer_r: Rect2 = Rect2()
var _rect_gyro_bar: Rect2 = Rect2()
var _rect_gyro_cal: Rect2 = Rect2()
var _rect_turn_l: Rect2 = Rect2()
var _rect_hazard: Rect2 = Rect2()
var _rect_turn_r: Rect2 = Rect2()
var _rect_horn: Rect2 = Rect2()
var _rect_gas: Rect2 = Rect2()
var _rect_brake: Rect2 = Rect2()
var _rect_am_toggle: Rect2 = Rect2()
var _rect_auto_gears: Array[Rect2] = [] # P, R, N, D
var _rect_manual_up: Rect2 = Rect2()
var _rect_manual_disp: Rect2 = Rect2()
var _rect_manual_down: Rect2 = Rect2()
var _rect_parking: Rect2 = Rect2()
var _rect_retarder: Rect2 = Rect2()

# Multi-touch active finger dictionary: finger_id -> Dictionary
var _active_fingers: Dictionary = {}

# Driving control state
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

# Cached vehicle & route telemetry for HUD rendering
var _speed_kmh: float = 0.0
var _rpm: float = 650.0
var _gear_label: String = "P"
var _gearbox_mode: int = GameConstants.GearboxMode.AUTO
var _auto_gear: int = GameConstants.AutoGear.PARK
var _current_gear: int = 0
var _retarder_level: int = 0
var _parking_brake: bool = true
var _air_bar: float = GameConstants.AIR_PRESSURE_MAX_BAR
var _is_tipped: bool = false

var _headlights_on: bool = false
var _high_beam_on: bool = false
var _turn_dir: int = 0
var _hazard_on: bool = false
var _wiper_level: int = 0
var _door_front_open: bool = false
var _door_mid_open: bool = false
var _camera_mode_id: String = "COCKPIT_1P"
var _is_cockpit_1p: bool = true

var _zone_label_vi: String = "San Ben Xe & Lui Chuong"
var _route_progress_ratio: float = 0.0
var _route_distance_km: float = 0.0
var _route_total_km: float = 4.54

var _blink_time: float = 0.0
var _toast_text: String = ""
var _toast_timer: float = 0.0
var _was_paused: bool = false

# Zero-allocation banner cache & dirty-check tracking state for Static + Dynamic CanvasItems
var _banner_kind: int = 0
var _banner_pulse: bool = false
var _banner_alpha_q: int = 0
var _banner_msg: String = ""
var _banner_bg: Color = Color(0.06, 0.12, 0.20, 0.86)
var _banner_border: Color = Color(0.42, 0.82, 1.0, 0.90)
var _banner_txt_col: Color = Color(0.95, 0.98, 1.0, 1.0)
var _banner_border_w: int = 1

var _static_dirty: bool = true
var _dynamic_dirty: bool = true
var _drawn_hide_aux: bool = false
var _drawn_steer_mode: int = -1
var _drawn_tlm_on: bool = false
var _drawn_time_lbl: String = ""
var _drawn_cam_id: String = ""
var _drawn_teleport_open: bool = false
var _drawn_pressed_top_id: String = ""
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
var _drawn_door_mid: bool = false
var _drawn_low_air_blink: bool = false
var _drawn_tl_lit: bool = false
var _drawn_hz_lit: bool = false
var _drawn_tr_lit: bool = false
var _drawn_horn_on: bool = false
var _drawn_gas_on: bool = false
var _drawn_brk_on: bool = false
var _drawn_btn_l_on: bool = false
var _drawn_btn_r_on: bool = false

var _drawn_dyn_steer_mode: int = -1
var _drawn_speed_int: int = -1
var _drawn_pct_int: int = -1
var _drawn_zone_label: String = ""
var _drawn_rpm_quant: int = -1
var _drawn_air_quant: int = -1
var _drawn_dyn_low_air: bool = false
var _drawn_dyn_low_air_blink: bool = false
var _drawn_steer: float = -99.0
var _drawn_touch_steer_active: bool = false
var _drawn_throttle: float = -99.0
var _drawn_brake: float = -99.0
var _drawn_gas_fill_active: bool = false
var _drawn_brk_fill_active: bool = false
var _drawn_banner_kind: int = -1
var _drawn_banner_pulse: bool = false
var _drawn_banner_alpha_q: int = -1
var _drawn_banner_msg: String = ""


func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	_build_ui_atlas_texture()
	_dyn_canvas = Control.new()
	_dyn_canvas.name = "DynamicOverlay"
	_dyn_canvas.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_dyn_canvas.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_dyn_canvas.draw.connect(_draw_dynamic_overlay)
	add_child(_dyn_canvas)
	_connect_signals()
	resized.connect(_update_layout)
	_sync_from_profile()
	_update_layout()


func _exit_tree() -> void:
	_disconnect_signals()
	_clear_active_touches()
	if _dyn_canvas != null and is_instance_valid(_dyn_canvas):
		if _dyn_canvas.draw.is_connected(_draw_dynamic_overlay):
			_dyn_canvas.draw.disconnect(_draw_dynamic_overlay)
	_dyn_canvas = null
	_ui_atlas_tex = null
	_tri_pts.clear()
	_tri_cols.clear()
	_tri_idx.clear()
	_dyn_tri_pts.clear()
	_dyn_tri_cols.clear()
	_dyn_tri_idx.clear()
	_bus = null
	_world_streamer = null
	_env_lighting = null


func _build_ui_atlas_texture() -> void:
	# Generates one 128x32 RGBA8 texture (4 crisp 32x32 SDF tiles):
	#   Tile 0 (0..32):   Antialiased rounded-rect fill (r=8.0, flat middle 10..22 for 9-slice)
	#   Tile 1 (32..64):  Antialiased rounded-rect border (r=8.0, thickness 1.7px)
	#   Tile 2 (64..96):  Antialiased circle disc (r=14.5)
	#   Tile 3 (96..128): Solid opaque white swatch for progress bars & pedal fills
	var w: int = 128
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

			# Tile 0: Rounded fill
			var a_fill: int = clampi(int(round(clampf(0.5 - sd_box, 0.0, 1.0) * 255.0)), 0, 255)
			var i0: int = row_off + x * 4
			bytes[i0] = 255
			bytes[i0 + 1] = 255
			bytes[i0 + 2] = 255
			bytes[i0 + 3] = a_fill

			# Tile 1: Rounded border
			var sd_ring: float = absf(sd_box + 0.85) - 0.85
			var a_ring: int = clampi(int(round(clampf(0.5 - sd_ring, 0.0, 1.0) * 255.0)), 0, 255)
			var i1: int = row_off + (32 + x) * 4
			bytes[i1] = 255
			bytes[i1 + 1] = 255
			bytes[i1 + 2] = 255
			bytes[i1 + 3] = a_ring

			# Tile 2: Circle disc
			var sd_circ: float = sqrt(dx * dx + dy * dy) - 14.5
			var a_circ: int = clampi(int(round(clampf(0.5 - sd_circ, 0.0, 1.0) * 255.0)), 0, 255)
			var i2: int = row_off + (64 + x) * 4
			bytes[i2] = 255
			bytes[i2 + 1] = 255
			bytes[i2 + 2] = 255
			bytes[i2 + 3] = a_circ

			# Tile 3: Solid white
			var i3: int = row_off + (96 + x) * 4
			bytes[i3] = 255
			bytes[i3 + 1] = 255
			bytes[i3 + 2] = 255
			bytes[i3 + 3] = 255

	var img: Image = Image.create_from_data(w, h, false, Image.FORMAT_RGBA8, bytes)
	_ui_atlas_tex = ImageTexture.create_from_image(img)


func bind_context(bus: Node, world_streamer: Node, env_lighting: Node) -> void:
	_bus = bus
	_world_streamer = world_streamer
	_env_lighting = env_lighting
	_sync_from_profile()
	if _bus != null and _bus.has_method("get_telemetry_snapshot"):
		var snap: Variant = _bus.call("get_telemetry_snapshot")
		if snap is Dictionary:
			_on_bus_telemetry_updated(snap as Dictionary)
	_update_layout()
	_mark_static_dirty()
	_mark_dynamic_dirty()


func update_route_progress(info: Dictionary) -> void:
	if info.is_empty():
		return
	var z_label: String = str(info.get("zone_label_vi", info.get("label_vi", "")))
	if not z_label.is_empty():
		_zone_label_vi = z_label
	elif info.has("zone_id"):
		var zid: String = str(info["zone_id"])
		for item: Dictionary in ZONE_ITEMS:
			if str(item["id"]) == zid:
				_zone_label_vi = str(item["label"])
				break
	if info.has("s_m"):
		_route_distance_km = maxf(0.0, float(info["s_m"]) / 1000.0)
	if info.has("total_length_m"):
		_route_total_km = maxf(0.1, float(info["total_length_m"]) / 1000.0)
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
		"cluster_pill": _rect_cluster_pill,
		"steer_box": _rect_steer_box,
		"steer_left": _rect_btn_steer_l,
		"steer_right": _rect_btn_steer_r,
		"gyro_bar": _rect_gyro_bar,
		"gyro_cal": _rect_gyro_cal,
		"turn_l": _rect_turn_l,
		"hazard": _rect_hazard,
		"turn_r": _rect_turn_r,
		"horn": _rect_horn,
		"gas": _rect_gas,
		"brake": _rect_brake,
		"retarder": _rect_retarder,
		"parking": _rect_parking,
		"am_toggle": _rect_am_toggle,
		"top_bar": _rect_top_bar,
		"top_buttons": _top_btn_rects.duplicate(),
		"teleport_panel": _rect_teleport_panel,
	}
	for d: Dictionary in TOP_BTN_ORDER:
		var bid: String = str(d["id"])
		out["btn_" + bid] = _top_btn_rects.get(bid, Rect2())
	return out


func _connect_signals() -> void:
	if EventBus == null:
		return
	if not EventBus.bus_speed_changed.is_connected(_on_bus_speed_changed):
		EventBus.bus_speed_changed.connect(_on_bus_speed_changed)
	if not EventBus.bus_drivetrain_changed.is_connected(_on_bus_drivetrain_changed):
		EventBus.bus_drivetrain_changed.connect(_on_bus_drivetrain_changed)
	if not EventBus.bus_lights_changed.is_connected(_on_bus_lights_changed):
		EventBus.bus_lights_changed.connect(_on_bus_lights_changed)
	if not EventBus.bus_wipers_changed.is_connected(_on_bus_wipers_changed):
		EventBus.bus_wipers_changed.connect(_on_bus_wipers_changed)
	if not EventBus.bus_doors_state_changed.is_connected(_on_bus_doors_state_changed):
		EventBus.bus_doors_state_changed.connect(_on_bus_doors_state_changed)
	if not EventBus.bus_camera_mode_changed.is_connected(_on_bus_camera_mode_changed):
		EventBus.bus_camera_mode_changed.connect(_on_bus_camera_mode_changed)
	if not EventBus.bus_telemetry_updated.is_connected(_on_bus_telemetry_updated):
		EventBus.bus_telemetry_updated.connect(_on_bus_telemetry_updated)
	if not EventBus.settings_changed.is_connected(_on_settings_changed):
		EventBus.settings_changed.connect(_on_settings_changed)
	if not EventBus.time_of_day_changed.is_connected(_on_time_of_day_changed):
		EventBus.time_of_day_changed.connect(_on_time_of_day_changed)


func _disconnect_signals() -> void:
	if EventBus == null:
		return
	if EventBus.bus_speed_changed.is_connected(_on_bus_speed_changed):
		EventBus.bus_speed_changed.disconnect(_on_bus_speed_changed)
	if EventBus.bus_drivetrain_changed.is_connected(_on_bus_drivetrain_changed):
		EventBus.bus_drivetrain_changed.disconnect(_on_bus_drivetrain_changed)
	if EventBus.bus_lights_changed.is_connected(_on_bus_lights_changed):
		EventBus.bus_lights_changed.disconnect(_on_bus_lights_changed)
	if EventBus.bus_wipers_changed.is_connected(_on_bus_wipers_changed):
		EventBus.bus_wipers_changed.disconnect(_on_bus_wipers_changed)
	if EventBus.bus_doors_state_changed.is_connected(_on_bus_doors_state_changed):
		EventBus.bus_doors_state_changed.disconnect(_on_bus_doors_state_changed)
	if EventBus.bus_camera_mode_changed.is_connected(_on_bus_camera_mode_changed):
		EventBus.bus_camera_mode_changed.disconnect(_on_bus_camera_mode_changed)
	if EventBus.bus_telemetry_updated.is_connected(_on_bus_telemetry_updated):
		EventBus.bus_telemetry_updated.disconnect(_on_bus_telemetry_updated)
	if EventBus.settings_changed.is_connected(_on_settings_changed):
		EventBus.settings_changed.disconnect(_on_settings_changed)
	if EventBus.time_of_day_changed.is_connected(_on_time_of_day_changed):
		EventBus.time_of_day_changed.disconnect(_on_time_of_day_changed)


func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_SIZE_CHANGED:
		_update_layout()
	elif what == NOTIFICATION_VISIBILITY_CHANGED and visible:
		_mark_static_dirty()
		_mark_dynamic_dirty()


func _compute_safe_margins(vp: Vector2) -> Vector4:
	# Desktop DisplayServer.get_display_safe_area() returns global monitor work-area
	# (screen_get_usable_rect) rather than window-local mobile notch/cutout insets.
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


func _update_layout() -> void:
	var vp: Vector2 = get_viewport_rect().size
	if vp.x <= 1.0 or vp.y <= 1.0:
		return
	_safe_margins = _compute_safe_margins(vp)

	var pad_l: float = maxf(14.0, _safe_margins.x + 10.0)
	var pad_top: float = maxf(10.0, _safe_margins.y + 8.0)
	var pad_r: float = maxf(14.0, _safe_margins.z + 10.0)
	var pad_b: float = maxf(12.0, _safe_margins.w + 10.0)

	# 1. Left-top Digital Cluster Pill (408px wide so all 4 full Vietnamese zone names fit cleanly!)
	var pill_w: float = minf(408.0, vp.x * 0.34)
	_rect_cluster_pill = Rect2(pad_l, pad_top, pill_w, 66.0)

	# 2. Right-top Action Bar (batched directly in _draw, compacted right when aux hidden in 1P)
	var hide_aux: bool = (ProfileState != null and ProfileState.hide_aux_hud_in_cockpit and _is_cockpit_1p)
	_top_visible_ids.clear()
	_top_btn_rects.clear()
	for d: Dictionary in TOP_BTN_ORDER:
		var bid: String = str(d["id"])
		if hide_aux and bool(d["aux"]):
			continue
		_top_visible_ids.append(bid)

	var btn_count: int = _top_visible_ids.size()
	var btn_gap: float = 6.0
	var max_bar_w: float = maxf(260.0, vp.x - pad_l - pad_r - pill_w - 18.0)
	var btn_w: float = minf(48.0, floorf((max_bar_w - btn_gap * float(maxi(btn_count - 1, 0))) / float(maxi(btn_count, 1))))
	var btn_h: float = 46.0
	var total_bar_w: float = float(btn_count) * btn_w + float(maxi(btn_count - 1, 0)) * btn_gap
	var bar_x: float = vp.x - pad_r - total_bar_w
	_rect_top_bar = Rect2(bar_x, pad_top, total_bar_w, btn_h)
	for i: int in range(btn_count):
		var bid: String = _top_visible_ids[i]
		_top_btn_rects[bid] = Rect2(bar_x + float(i) * (btn_w + btn_gap), pad_top, btn_w, btn_h)

	# 3. Teleport Dropdown anchored right below the Teleport ("Khu") button
	var drop_w: float = 166.0
	var drop_item_h: float = 32.0
	var drop_gap: float = 5.0
	var drop_hdr_h: float = 20.0
	var drop_pad: float = 7.0
	var drop_h: float = drop_pad * 2.0 + drop_hdr_h + float(ZONE_ITEMS.size()) * drop_item_h + float(ZONE_ITEMS.size() - 1) * drop_gap
	var anchor_x: float = vp.x - pad_r - drop_w - 60.0
	if _top_btn_rects.has("teleport"):
		var tb_r: Rect2 = _top_btn_rects["teleport"] as Rect2
		anchor_x = clampf(tb_r.position.x + tb_r.size.x * 0.5 - drop_w * 0.5, pad_l, vp.x - pad_r - drop_w)
	_rect_teleport_panel = Rect2(anchor_x, pad_top + btn_h + 6.0, drop_w, drop_h)
	_rect_teleport_items.clear()
	for zi: int in range(ZONE_ITEMS.size()):
		var iy: float = _rect_teleport_panel.position.y + drop_pad + drop_hdr_h + float(zi) * (drop_item_h + drop_gap)
		_rect_teleport_items.append(Rect2(_rect_teleport_panel.position.x + drop_pad, iy, drop_w - drop_pad * 2.0, drop_item_h))

	# 4. Center-top non-blocking Alert/Toast Banner
	var banner_w: float = minf(430.0, vp.x * 0.44)
	_rect_banner = Rect2((vp.x - banner_w) * 0.5, pad_top + 70.0, banner_w, 34.0)

	# 5. Left Driving Cluster
	var steer_size: float = clampf(vp.y * 0.285, 168.0, 208.0)
	var steer_x: float = pad_l + 4.0
	var steer_y: float = vp.y - pad_b - steer_size
	_rect_steer_box = Rect2(steer_x, steer_y, steer_size, steer_size)

	# Buttons steering mode sub-rects
	var btn_pad_w: float = (steer_size - 10.0) * 0.5
	var btn_pad_h: float = 108.0
	var btn_pad_y: float = _rect_steer_box.end.y - btn_pad_h
	_rect_btn_steer_l = Rect2(steer_x, btn_pad_y, btn_pad_w, btn_pad_h)
	_rect_btn_steer_r = Rect2(steer_x + btn_pad_w + 10.0, btn_pad_y, btn_pad_w, btn_pad_h)

	# Tilt Gyro mode sub-rects
	_rect_gyro_bar = Rect2(steer_x, _rect_steer_box.end.y - 78.0, steer_size, 78.0)
	_rect_gyro_cal = Rect2(steer_x, _rect_gyro_bar.position.y - 52.0, steer_size, 44.0)

	# Indicators row above steering cluster (Turn L, Hazard, Turn R)
	var ind_size: float = 48.0
	var ind_y: float = steer_y - ind_size - 10.0
	_rect_turn_l = Rect2(steer_x, ind_y, ind_size, ind_size)
	_rect_hazard = Rect2(steer_x + ind_size + 8.0, ind_y, ind_size, ind_size)
	_rect_turn_r = Rect2(steer_x + (ind_size + 8.0) * 2.0, ind_y, ind_size, ind_size)

	# Air Horn hold button (right of steering cluster, easy thumb reach)
	var horn_size: float = 72.0
	_rect_horn = Rect2(_rect_steer_box.end.x + 12.0, vp.y - pad_b - horn_size - 14.0, horn_size, horn_size)

	# 6. Right Driving Cluster (compact horizontal footprint on < 1.90 16:9 viewports
	#    so gear_x >= 1054 on 1280x720, keeping >= 74px clear of 1P 3D switches [700..980])
	var compact_right: bool = (vp.x / maxf(vp.y, 1.0)) < 1.90
	var gas_w: float = 70.0 if compact_right else 76.0
	var gas_h: float = clampf(vp.y * 0.245, 148.0, 178.0)
	var brake_w: float = 70.0 if compact_right else 76.0
	var brake_h: float = clampf(vp.y * 0.215, 132.0, 156.0)
	var pedal_gap: float = 10.0 if compact_right else 14.0
	var gear_gap: float = 10.0 if compact_right else 14.0

	var gas_x: float = vp.x - pad_r - gas_w
	var gas_y: float = vp.y - pad_b - gas_h
	_rect_gas = Rect2(gas_x, gas_y, gas_w, gas_h)

	var brake_x: float = gas_x - pedal_gap - brake_w
	var brake_y: float = vp.y - pad_b - brake_h
	_rect_brake = Rect2(brake_x, brake_y, brake_w, brake_h)

	# Retarder (above Gas) & Parking Brake (above Brake, sized for clean icon + PHANH/TAY spacing)
	var aux_h: float = 54.0
	_rect_retarder = Rect2(gas_x, gas_y - aux_h - 12.0, gas_w, aux_h)
	var parking_w: float = 76.0 if compact_right else 82.0
	_rect_parking = Rect2(_rect_brake.end.x - parking_w, brake_y - aux_h - 14.0, parking_w, aux_h)

	# Gearbox Shifter Strip (left of Brake)
	var gear_w: float = 52.0 if compact_right else 58.0
	var gear_x: float = brake_x - gear_gap - gear_w
	var shifter_h: float = gas_h
	var shifter_top: float = vp.y - pad_b - shifter_h
	_rect_am_toggle = Rect2(gear_x, shifter_top - 40.0, gear_w, 34.0)

	_rect_auto_gears.clear()
	var slot_gap: float = 4.0
	var slot_h: float = (shifter_h - slot_gap * 3.0) / 4.0
	for i: int in range(4):
		_rect_auto_gears.append(Rect2(gear_x, shifter_top + float(i) * (slot_h + slot_gap), gear_w, slot_h))

	var man_disp_h: float = 34.0
	var man_btn_h: float = (shifter_h - man_disp_h - 8.0) * 0.5
	_rect_manual_up = Rect2(gear_x, shifter_top, gear_w, man_btn_h)
	_rect_manual_disp = Rect2(gear_x, shifter_top + man_btn_h + 4.0, gear_w, man_disp_h)
	_rect_manual_down = Rect2(gear_x, shifter_top + man_btn_h + man_disp_h + 8.0, gear_w, man_btn_h)

	_drawn_hide_aux = hide_aux
	_mark_static_dirty()
	_mark_dynamic_dirty()


func _sync_from_profile() -> void:
	if ProfileState != null:
		_gearbox_mode = ProfileState.gearbox_mode
	_update_layout()


func _get_camera_short_label(mode_id: String) -> String:
	var u: String = mode_id.to_upper()
	if u.contains("COCKPIT") or u.contains("1P"):
		return "1P"
	if u.contains("FAR"):
		return "XA"
	if u.contains("ORBIT"):
		return "XOAY"
	if u.contains("REVERSE") or u.contains("REV"):
		return "LUI"
	return "3P"


func _get_time_short_label() -> String:
	if _env_lighting != null and _env_lighting.has_method("get_time_preset_label_vi"):
		return str(_env_lighting.call("get_time_preset_label_vi"))
	return "Ngay"


func _clear_active_touches() -> void:
	_active_fingers.clear()
	_pressed_top_btn_id = ""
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
	if _sent_horn_active:
		_sent_horn_active = false
		if _bus != null and is_instance_valid(_bus) and _bus.has_method("set_horn_active"):
			_bus.call("set_horn_active", false)


func _process(delta: float) -> void:
	var paused_now: bool = get_tree().paused
	if paused_now != _was_paused:
		_was_paused = paused_now
		if paused_now:
			_clear_active_touches()
			_teleport_open = false
			if _bus != null and is_instance_valid(_bus) and _bus.has_method("set_control_inputs"):
				_bus.call("set_control_inputs", 0.0, 0.0, 0.0)
	if paused_now:
		return

	var dt: float = clampf(delta, 0.0, 0.1)
	_blink_time += dt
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
		# Mobile landscape steering tilts around the screen vertical axis (gravity Y),
		# inverting cleanly when device is held in reverse-landscape orientation.
		var orient: int = DisplayServer.screen_get_orientation()
		var sign_dir: float = -1.0 if orient == DisplayServer.SCREEN_REVERSE_LANDSCAPE else 1.0
		return (g.y * sign_dir) / 6.2
	return g.x / 6.2


func _update_driving_inputs(dt: float) -> void:
	var steer_mode: int = ProfileState.steering_mode if ProfileState != null else GameConstants.SteeringMode.WHEEL

	# 1. Keyboard analog polling (100% additive with mobile touch)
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

	_key_horn_active = Input.is_key_pressed(KEY_F)

	# 2. Mobile Steering Mode resolution
	var mobile_steer: float = 0.0
	if steer_mode == GameConstants.SteeringMode.WHEEL:
		if not _touch_steer_active:
			_touch_steer = move_toward(_touch_steer, 0.0, 3.8 * dt)
		mobile_steer = _touch_steer
	elif steer_mode == GameConstants.SteeringMode.BUTTONS:
		var btn_target: float = 0.0
		if _touch_btn_left:
			btn_target -= 1.0
		if _touch_btn_right:
			btn_target += 1.0
		var rate: float = 4.5 if absf(btn_target) > 0.01 else 5.2
		_touch_steer = move_toward(_touch_steer, btn_target, rate * dt)
		mobile_steer = _touch_steer
	else:
		# TILT_GYRO mode (mobile orientation-aware Y axis, desktop X fallback)
		var g: Vector3 = Input.get_gravity()
		if g.length_squared() < 0.01:
			g = Input.get_accelerometer()
		if g.length_squared() > 0.01:
			var raw_tilt: float = clampf(_sample_gyro_raw_tilt() - _gyro_zero_offset, -1.0, 1.0)
			if absf(raw_tilt) < 0.04:
				raw_tilt = 0.0
			_gyro_steer = lerpf(_gyro_steer, raw_tilt, clampf(dt * 10.0, 0.0, 1.0))
		else:
			_gyro_steer = move_toward(_gyro_steer, 0.0, 4.0 * dt)
		mobile_steer = _gyro_steer

	# Combine mobile steering & desktop keyboard seamlessly
	if absf(kb_steer_target) > 0.01 or absf(_key_steer) > 0.02:
		_final_steer = clampf(mobile_steer + _key_steer, -1.0, 1.0)
	else:
		_final_steer = clampf(mobile_steer, -1.0, 1.0)

	_final_throttle = clampf(maxf(_touch_throttle, _key_throttle), 0.0, 1.0)
	_final_brake = clampf(maxf(_touch_brake, _key_brake), 0.0, 1.0)

	if _bus != null and is_instance_valid(_bus) and _bus.has_method("set_control_inputs"):
		_bus.call("set_control_inputs", _final_throttle, _final_brake, _final_steer)

	var desired_horn: bool = _touch_horn_active or _key_horn_active
	if desired_horn != _sent_horn_active:
		_sent_horn_active = desired_horn
		if _bus != null and is_instance_valid(_bus) and _bus.has_method("set_horn_active"):
			_bus.call("set_horn_active", _sent_horn_active)


func _input(event: InputEvent) -> void:
	# Escape always toggles Pause/Settings even while tree is paused or HUD is hidden
	if event is InputEventKey:
		var kev: InputEventKey = event as InputEventKey
		if kev.pressed and not kev.echo and kev.keycode == KEY_ESCAPE:
			if EventBus != null:
				EventBus.request_pause_toggle.emit()
			get_viewport().set_input_as_handled()
			return

	if get_tree().paused or not visible:
		return

	# Multi-touch ScreenTouch & ScreenDrag (iOS + Android)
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
	if get_tree().paused:
		return
	if not (event is InputEventKey):
		return
	var kev: InputEventKey = event as InputEventKey
	if not kev.pressed or kev.echo:
		return

	match kev.keycode:
		KEY_SPACE:
			_call_bus("toggle_parking_brake")
		KEY_E:
			_shift_gear_step(1)
		KEY_Q:
			_shift_gear_step(-1)
		KEY_M:
			_toggle_gearbox_mode_and_save()
		KEY_R:
			_call_bus("cycle_retarder")
		KEY_C:
			_call_bus("cycle_camera_mode")
		KEY_L:
			_call_bus("toggle_headlights")
		KEY_K:
			_call_bus("toggle_high_beam")
		KEY_Z:
			_call_bus("toggle_turn_signal", [-1])
		KEY_X:
			_call_bus("toggle_turn_signal", [1])
		KEY_H:
			_call_bus("toggle_hazard")
		KEY_V:
			_call_bus("cycle_wipers")
		KEY_O:
			_call_bus("toggle_door_front")
		KEY_P:
			_call_bus("toggle_door_mid")
		KEY_T:
			_on_btn_telemetry()
		KEY_N:
			_on_btn_time()
		KEY_1:
			_request_zone_teleport("yard", "San Ben Xe & Lui Chuong")
		KEY_2:
			_request_zone_teleport("bumps", "Duong Loi Lom & Giam Xoc")
		KEY_3:
			_request_zone_teleport("mountain", "Doc Deo 10% & Cua Tay Ao")
		KEY_4:
			_request_zone_teleport("highway", "Quoc Lo 4 Lan Toc Do Cao")
		KEY_BACKSPACE:
			_on_btn_rescue()


func _on_pointer_down(finger_id: int, pos: Vector2) -> void:
	# 0. Open Teleport Dropdown hit check first
	if _teleport_open:
		for zi: int in range(mini(ZONE_ITEMS.size(), _rect_teleport_items.size())):
			if _rect_teleport_items[zi].has_point(pos):
				var z: Dictionary = ZONE_ITEMS[zi]
				_on_zone_selected(str(z["id"]), str(z["label"]))
				_active_fingers[finger_id] = {"role": "consumed"}
				get_viewport().set_input_as_handled()
				return
		if _rect_teleport_panel.has_point(pos):
			_active_fingers[finger_id] = {"role": "consumed"}
			get_viewport().set_input_as_handled()
			return

	# 1. Top Action Bar direct batched buttons
	for bid: String in _top_visible_ids:
		var br: Rect2 = _top_btn_rects[bid] as Rect2
		if br.has_point(pos):
			if bid != "teleport" and _teleport_open:
				_teleport_open = false
			_pressed_top_btn_id = bid
			_active_fingers[finger_id] = {"role": "top_btn", "bid": bid}
			_trigger_top_button(bid)
			get_viewport().set_input_as_handled()
			return

	# Dismiss teleport dropdown if tapping anywhere outside dropdown & top bar
	if _teleport_open:
		_teleport_open = false
		_mark_static_dirty()

	# 2. Digital Cluster Pill (non-interactive backdrop)
	if _rect_cluster_pill.has_point(pos):
		_active_fingers[finger_id] = {"role": "consumed"}
		get_viewport().set_input_as_handled()
		return

	var steer_mode: int = ProfileState.steering_mode if ProfileState != null else GameConstants.SteeringMode.WHEEL

	# 3. Steering Controls
	if steer_mode == GameConstants.SteeringMode.WHEEL and _rect_steer_box.grow(10.0).has_point(pos):
		_active_fingers[finger_id] = {
			"role": "wheel",
			"start_pos": pos,
			"start_steer": _touch_steer,
		}
		_touch_steer_active = true
		_update_wheel_from_pos(finger_id, pos)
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

	# 4. Left Auxiliary: Indicators & Air Horn
	if _rect_turn_l.has_point(pos):
		_call_bus("toggle_turn_signal", [-1])
		_active_fingers[finger_id] = {"role": "consumed"}
		get_viewport().set_input_as_handled()
		return
	if _rect_hazard.has_point(pos):
		_call_bus("toggle_hazard")
		_active_fingers[finger_id] = {"role": "consumed"}
		get_viewport().set_input_as_handled()
		return
	if _rect_turn_r.has_point(pos):
		_call_bus("toggle_turn_signal", [1])
		_active_fingers[finger_id] = {"role": "consumed"}
		get_viewport().set_input_as_handled()
		return
	if _rect_horn.grow(6.0).has_point(pos):
		_active_fingers[finger_id] = {"role": "horn"}
		_touch_horn_active = true
		get_viewport().set_input_as_handled()
		return

	# 5. Right Pedals (Analog Vertical Swipe!)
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

	# 6. Right Retarder & Parking Brake
	if _rect_retarder.has_point(pos):
		_call_bus("cycle_retarder")
		_active_fingers[finger_id] = {"role": "consumed"}
		get_viewport().set_input_as_handled()
		return
	if _rect_parking.has_point(pos):
		_call_bus("toggle_parking_brake")
		_active_fingers[finger_id] = {"role": "consumed"}
		get_viewport().set_input_as_handled()
		return

	# 7. Gearbox A/M Toggle & Shifter Slots
	if _rect_am_toggle.has_point(pos):
		_toggle_gearbox_mode_and_save()
		_active_fingers[finger_id] = {"role": "consumed"}
		get_viewport().set_input_as_handled()
		return

	if _gearbox_mode == GameConstants.GearboxMode.AUTO:
		for idx: int in range(_rect_auto_gears.size()):
			if _rect_auto_gears[idx].has_point(pos):
				_call_bus("set_auto_gear", [idx])
				_active_fingers[finger_id] = {"role": "consumed"}
				get_viewport().set_input_as_handled()
				return
	else:
		if _rect_manual_up.has_point(pos):
			_call_bus("shift_manual_up")
			_active_fingers[finger_id] = {"role": "consumed"}
			get_viewport().set_input_as_handled()
			return
		if _rect_manual_down.has_point(pos):
			_call_bus("shift_manual_down")
			_active_fingers[finger_id] = {"role": "consumed"}
			get_viewport().set_input_as_handled()
			return

	# 8. Empty Center Screen -> Camera Look Drag & 1P 3D Dashboard Tap
	_active_fingers[finger_id] = {
		"role": "camera_look",
		"start_pos": pos,
		"start_time_ms": Time.get_ticks_msec(),
		"drag_dist": 0.0,
	}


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
			state["drag_dist"] = float(state.get("drag_dist", 0.0)) + rel.length()
			if _bus != null and is_instance_valid(_bus) and _bus.has_method("add_camera_look_delta"):
				_bus.call("add_camera_look_delta", rel)


func _on_pointer_up(finger_id: int, pos: Vector2) -> void:
	if not _active_fingers.has(finger_id):
		return
	var state: Dictionary = _active_fingers[finger_id] as Dictionary
	var role: String = str(state.get("role", ""))
	_active_fingers.erase(finger_id)

	match role:
		"top_btn":
			if not _has_any_finger_role("top_btn"):
				_pressed_top_btn_id = ""
		"wheel":
			_touch_steer_active = _has_any_finger_role("wheel")
		"steer_l":
			_touch_btn_left = _has_any_finger_role("steer_l")
		"steer_r":
			_touch_btn_right = _has_any_finger_role("steer_r")
		"horn":
			_touch_horn_active = _has_any_finger_role("horn")
		"gas":
			if not _has_any_finger_role("gas"):
				_touch_throttle = 0.0
		"brake":
			if not _has_any_finger_role("brake"):
				_touch_brake = 0.0
		"camera_look":
			var drag_dist: float = float(state.get("drag_dist", 0.0))
			var elapsed_sec: float = float(Time.get_ticks_msec() - int(state.get("start_time_ms", 0))) / 1000.0
			if _is_cockpit_1p and drag_dist < TAP_MAX_DIST_PX and elapsed_sec < TAP_MAX_TIME_SEC:
				if _bus != null and is_instance_valid(_bus) and _bus.has_method("try_interact_cockpit_screen_pos"):
					_bus.call("try_interact_cockpit_screen_pos", pos)


func _has_any_finger_role(role_name: String) -> bool:
	for k: Variant in _active_fingers.keys():
		var st: Dictionary = _active_fingers[k] as Dictionary
		if str(st.get("role", "")) == role_name:
			return true
	return false


func _update_wheel_from_pos(finger_id: int, pos: Vector2) -> void:
	var state: Dictionary = _active_fingers.get(finger_id, {}) as Dictionary
	var start_pos: Vector2 = state.get("start_pos", pos) as Vector2
	var start_steer: float = float(state.get("start_steer", 0.0))
	var full_lock_px: float = maxf(88.0, _rect_steer_box.size.x * 0.50)
	var dx: float = pos.x - start_pos.x
	_touch_steer = clampf(start_steer + dx / full_lock_px, -1.0, 1.0)


func _compute_analog_pedal(pos: Vector2, rect: Rect2) -> float:
	# Bottom edge = ~35% light modulation, sliding upward smoothly ramps to 100% full stroke
	if rect.size.y <= 1.0:
		return 1.0
	var norm_y: float = clampf((rect.end.y - pos.y) / rect.size.y, 0.0, 1.0)
	var scaled: float = clampf(norm_y / 0.88, 0.0, 1.0)
	return clampf(0.35 + scaled * 0.65, 0.35, 1.0)


func _calibrate_gyro_zero() -> void:
	_gyro_zero_offset = _sample_gyro_raw_tilt()
	_gyro_steer = 0.0
	show_toast("Da can bang nghieng Gyro ve 0", 1.6)


func _call_bus(method_name: String, args: Array = []) -> void:
	if _bus == null or not is_instance_valid(_bus):
		return
	if _bus.has_method(method_name):
		_bus.callv(method_name, args)


func _shift_gear_step(dir: int) -> void:
	if _gearbox_mode == GameConstants.GearboxMode.MANUAL:
		if dir > 0:
			_call_bus("shift_manual_up")
		else:
			_call_bus("shift_manual_down")
	else:
		var next_g: int = clampi(_auto_gear + dir, GameConstants.AutoGear.PARK, GameConstants.AutoGear.DRIVE)
		_call_bus("set_auto_gear", [next_g])


func _toggle_gearbox_mode_and_save() -> void:
	var next_mode: int = GameConstants.GearboxMode.MANUAL if _gearbox_mode == GameConstants.GearboxMode.AUTO else GameConstants.GearboxMode.AUTO
	_gearbox_mode = next_mode
	_call_bus("set_gearbox_mode", [next_mode])
	if ProfileState != null:
		ProfileState.gearbox_mode = next_mode
		ProfileState.save_profile()
	if EventBus != null:
		EventBus.settings_changed.emit()
	show_toast("Hop so: Ban tu dong (M)" if next_mode == GameConstants.GearboxMode.MANUAL else "Hop so: Tu dong (P/R/N/D)", 1.5)


func _request_zone_teleport(zone_id: String, label_vi: String) -> void:
	if EventBus != null:
		EventBus.sandbox_teleport_requested.emit(zone_id)
	show_toast("Dich chuyen: " + label_vi, 1.8)


# --- Top Bar Button Dispatch ---

func _trigger_top_button(bid: String) -> void:
	match bid:
		"camera":
			_on_btn_camera()
		"lights":
			_on_btn_lights()
		"wiper":
			_on_btn_wiper()
		"door_front":
			_on_btn_door_front()
		"door_mid":
			_on_btn_door_mid()
		"time":
			_on_btn_time()
		"teleport":
			_on_btn_teleport_toggle()
		"rescue":
			_on_btn_rescue()
		"telemetry":
			_on_btn_telemetry()
		"settings":
			_on_btn_settings()


func _on_btn_camera() -> void:
	_call_bus("cycle_camera_mode")


func _on_btn_lights() -> void:
	# Cycles Off -> Low Beam -> High Beam -> Off cleanly
	if not _headlights_on:
		_call_bus("toggle_headlights")
	elif not _high_beam_on:
		_call_bus("toggle_high_beam")
	else:
		_call_bus("toggle_headlights")


func _on_btn_wiper() -> void:
	_call_bus("cycle_wipers")


func _on_btn_door_front() -> void:
	_call_bus("toggle_door_front")


func _on_btn_door_mid() -> void:
	_call_bus("toggle_door_mid")


func _on_btn_time() -> void:
	var next_p: int = GameConstants.TimePreset.SUNSET
	if _env_lighting != null and _env_lighting.has_method("get_time_preset"):
		next_p = (int(_env_lighting.call("get_time_preset")) + 1) % 3
	if EventBus != null:
		EventBus.sandbox_time_preset_requested.emit(next_p)
	var names: Array[String] = ["Ban ngay (10:30)", "Hoang hon (17:20)", "Ban dem (21:30)"]
	show_toast("Thoi gian: " + names[next_p], 1.6)


func _on_btn_teleport_toggle() -> void:
	_teleport_open = not _teleport_open
	_mark_static_dirty()


func _on_zone_selected(zone_id: String, label_vi: String) -> void:
	_teleport_open = false
	_request_zone_teleport(zone_id, label_vi)


func _on_btn_rescue() -> void:
	if EventBus != null:
		EventBus.sandbox_rescue_requested.emit()
	show_toast("Da cuu ho xe thang dung", 1.5)


func _on_btn_telemetry() -> void:
	if ProfileState == null:
		return
	ProfileState.telemetry_overlay_enabled = not ProfileState.telemetry_overlay_enabled
	ProfileState.save_profile()
	if EventBus != null:
		EventBus.settings_changed.emit()


func _on_btn_settings() -> void:
	if EventBus != null:
		EventBus.request_pause_toggle.emit()


# --- EventBus Receivers ---

func _on_bus_speed_changed(speed_kmh: float, rpm: float, gear_label: String) -> void:
	_speed_kmh = speed_kmh
	_rpm = rpm
	_gear_label = gear_label
	if visible and not is_processing():
		_check_and_queue_dirty_layers()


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
	if visible and not is_processing():
		_check_and_queue_dirty_layers()


func _on_bus_lights_changed(headlights_on: bool, high_beam_on: bool, turn_dir: int, hazard_on: bool) -> void:
	_headlights_on = headlights_on
	_high_beam_on = high_beam_on
	_turn_dir = turn_dir
	_hazard_on = hazard_on
	_mark_static_dirty()


func _on_bus_wipers_changed(wiper_level: int) -> void:
	_wiper_level = wiper_level
	_mark_static_dirty()


func _on_bus_doors_state_changed(front_open: bool, mid_open: bool) -> void:
	_door_front_open = front_open
	_door_mid_open = mid_open
	_mark_static_dirty()


func _on_bus_camera_mode_changed(mode_id: String) -> void:
	_camera_mode_id = mode_id
	var u: String = mode_id.to_upper()
	var next_is_1p: bool = (u.contains("COCKPIT") or u == "1P" or u == "0")
	if next_is_1p != _is_cockpit_1p:
		_is_cockpit_1p = next_is_1p
		_update_layout()
	else:
		_mark_static_dirty()


func _on_bus_telemetry_updated(telemetry: Dictionary) -> void:
	if telemetry.has("speed_kmh"):
		_speed_kmh = float(telemetry["speed_kmh"])
	if telemetry.has("rpm"):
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
	if telemetry.has("retarder_level"):
		_retarder_level = int(telemetry["retarder_level"])
	if telemetry.has("parking_brake"):
		_parking_brake = bool(telemetry["parking_brake"])
	if telemetry.has("is_tipped"):
		_is_tipped = bool(telemetry["is_tipped"])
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
	if telemetry.has("door_mid_open"):
		_door_mid_open = bool(telemetry["door_mid_open"])
	if telemetry.has("camera_mode_id"):
		var cid: String = str(telemetry["camera_mode_id"])
		if cid != _camera_mode_id:
			_on_bus_camera_mode_changed(cid)
	if visible and not is_processing():
		_check_and_queue_dirty_layers()


func _on_settings_changed() -> void:
	_sync_from_profile()
	_mark_static_dirty()
	_mark_dynamic_dirty()


func _on_time_of_day_changed(_hour_24: float) -> void:
	_mark_static_dirty()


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
	_banner_bg = Color(0.06, 0.12, 0.20, 0.86)
	_banner_border = Color(0.42, 0.82, 1.0, 0.90)
	_banner_txt_col = Color(0.95, 0.98, 1.0, 1.0)
	_banner_border_w = 1
	_banner_kind = 0
	_banner_pulse = false
	_banner_alpha_q = 0

	if _is_tipped:
		_banner_kind = 1
		_banner_pulse = fmod(_blink_time, 0.76) < 0.42
		_banner_msg = "XE BI LAT - BAM CUU HO"
		_banner_bg = Color(0.58, 0.12, 0.10, 0.92 if _banner_pulse else 0.72)
		_banner_border = Color(1.0, 0.50, 0.24, 1.0)
		_banner_txt_col = Color(1.0, 0.96, 0.88, 1.0)
		_banner_border_w = 2
	elif _air_bar < GameConstants.AIR_PRESSURE_LOW_BAR:
		_banner_kind = 2
		_banner_pulse = fmod(_blink_time, 0.76) < 0.42
		_banner_msg = "AP SUAT HOI THAP - DUNG RETARDER"
		_banner_bg = Color(0.52, 0.18, 0.08, 0.90 if _banner_pulse else 0.72)
		_banner_border = Color(1.0, 0.72, 0.22, 1.0)
		_banner_txt_col = Color(1.0, 0.95, 0.82, 1.0)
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
	var hide_aux: bool = (ProfileState != null and ProfileState.hide_aux_hud_in_cockpit and _is_cockpit_1p)
	if hide_aux != _drawn_hide_aux:
		_update_layout()

	var time_lbl: String = _get_time_short_label()
	var blink_fast: bool = fmod(_blink_time, 0.70) < 0.35
	var blink_turn: bool = fmod(_blink_time, 0.84) < 0.42
	var low_air: bool = _air_bar < GameConstants.AIR_PRESSURE_LOW_BAR
	var low_air_blink: bool = low_air and blink_fast
	var tl_lit: bool = (_turn_dir < 0 or _hazard_on) and blink_turn
	var hz_lit: bool = _hazard_on and blink_turn
	var tr_lit: bool = (_turn_dir > 0 or _hazard_on) and blink_turn
	var horn_on: bool = _sent_horn_active
	var gas_on: bool = _final_throttle > 0.02
	var brk_on: bool = _final_brake > 0.02
	var btn_l_on: bool = (steer_mode == GameConstants.SteeringMode.BUTTONS) and (_touch_btn_left or _final_steer < -0.15)
	var btn_r_on: bool = (steer_mode == GameConstants.SteeringMode.BUTTONS) and (_touch_btn_right or _final_steer > 0.15)

	var need_static: bool = (
		_static_dirty
		or steer_mode != _drawn_steer_mode
		or tlm_on != _drawn_tlm_on
		or time_lbl != _drawn_time_lbl
		or _camera_mode_id != _drawn_cam_id
		or _teleport_open != _drawn_teleport_open
		or _pressed_top_btn_id != _drawn_pressed_top_id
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
		or _door_mid_open != _drawn_door_mid
		or low_air_blink != _drawn_low_air_blink
		or tl_lit != _drawn_tl_lit
		or hz_lit != _drawn_hz_lit
		or tr_lit != _drawn_tr_lit
		or horn_on != _drawn_horn_on
		or gas_on != _drawn_gas_on
		or brk_on != _drawn_brk_on
		or btn_l_on != _drawn_btn_l_on
		or btn_r_on != _drawn_btn_r_on
	)
	if need_static:
		_static_dirty = false
		_drawn_steer_mode = steer_mode
		_drawn_tlm_on = tlm_on
		_drawn_time_lbl = time_lbl
		_drawn_cam_id = _camera_mode_id
		_drawn_teleport_open = _teleport_open
		_drawn_pressed_top_id = _pressed_top_btn_id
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
		_drawn_door_mid = _door_mid_open
		_drawn_low_air_blink = low_air_blink
		_drawn_tl_lit = tl_lit
		_drawn_hz_lit = hz_lit
		_drawn_tr_lit = tr_lit
		_drawn_horn_on = horn_on
		_drawn_gas_on = gas_on
		_drawn_brk_on = brk_on
		_drawn_btn_l_on = btn_l_on
		_drawn_btn_r_on = btn_r_on
		queue_redraw()

	var speed_int: int = int(round(absf(_speed_kmh)))
	var pct_int: int = int(round(_route_progress_ratio * 100.0))
	var rpm_quant: int = int(round(clampf((_rpm - 500.0) / 1900.0, 0.0, 1.0) * 200.0))
	var air_quant: int = int(round(clampf(_air_bar, 0.0, GameConstants.AIR_PRESSURE_MAX_BAR) * 20.0))
	_refresh_banner_scalars()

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

	var need_dynamic: bool = (
		_dynamic_dirty
		or speed_int != _drawn_speed_int
		or pct_int != _drawn_pct_int
		or _zone_label_vi != _drawn_zone_label
		or rpm_quant != _drawn_rpm_quant
		or air_quant != _drawn_air_quant
		or low_air != _drawn_dyn_low_air
		or low_air_blink != _drawn_dyn_low_air_blink
		or steer_changed
		or pedal_changed
		or banner_changed
	)
	if need_dynamic:
		_dynamic_dirty = false
		_drawn_dyn_steer_mode = steer_mode
		_drawn_speed_int = speed_int
		_drawn_pct_int = pct_int
		_drawn_zone_label = _zone_label_vi
		_drawn_rpm_quant = rpm_quant
		_drawn_air_quant = air_quant
		_drawn_dyn_low_air = low_air
		_drawn_dyn_low_air_blink = low_air_blink
		_drawn_steer = _final_steer
		_drawn_touch_steer_active = _touch_steer_active
		_drawn_throttle = _final_throttle
		_drawn_brake = _final_brake
		_drawn_gas_fill_active = gas_fill_active
		_drawn_brk_fill_active = brk_fill_active
		_drawn_banner_kind = _banner_kind
		_drawn_banner_pulse = _banner_pulse
		_drawn_banner_alpha_q = _banner_alpha_q
		_drawn_banner_msg = _banner_msg
		if _dyn_canvas != null and is_instance_valid(_dyn_canvas):
			_dyn_canvas.queue_redraw()


# ============================================================================
# SPLIT 2-LAYER DIRTY-CHECKED 3-PASS MOBILE 2D HUD RENDERER (v0.1.11)
# ============================================================================

func _draw() -> void:
	var font: Font = get_theme_default_font()
	if font == null or _ui_atlas_tex == null:
		return

	var steer_mode: int = ProfileState.steering_mode if ProfileState != null else GameConstants.SteeringMode.WHEEL
	var blink_fast: bool = fmod(_blink_time, 0.70) < 0.35
	var blink_turn: bool = fmod(_blink_time, 0.84) < 0.42
	var low_air: bool = _air_bar < GameConstants.AIR_PRESSURE_LOW_BAR

	# LAYER 0 (STATIC / BUTTON-STATE BACKDROP):
	#   Pass 1 (~1 DC): Static cards, borders, empty bar tracks, wheel backdrop disc & pedal ribs
	#   Pass 2 (1 DC): Static button vector icons & gyro track
	#   Pass 3 (~1-2 DC): Static button labels & gear badge label
	_draw_static_pass1_atlas_rects(steer_mode, blink_fast, blink_turn, low_air)
	_draw_static_pass2_batched_vectors(steer_mode, blink_turn)
	_draw_static_pass3_text(font, steer_mode, blink_fast, low_air)


func _draw_dynamic_overlay() -> void:
	if _dyn_canvas == null or not is_instance_valid(_dyn_canvas):
		return
	var font: Font = get_theme_default_font()
	if font == null or _ui_atlas_tex == null:
		return

	var steer_mode: int = ProfileState.steering_mode if ProfileState != null else GameConstants.SteeringMode.WHEEL
	var blink_fast: bool = fmod(_blink_time, 0.70) < 0.35
	var low_air: bool = _air_bar < GameConstants.AIR_PRESSURE_LOW_BAR
	_refresh_banner_scalars()

	# LAYER 1 (FAST-CHANGING TELEMETRY, WHEEL/GYRO, ACTIVE PEDALS & BANNER):
	#   Pass 1 (~1 DC): RPM/Air fill bars, active pedal fill + ribs, center alert/toast banner
	#   Pass 2 (1 DC): Rotating steering wheel / gyro indicator dot (+ active pedal icon overlay)
	#   Pass 3 (~1 DC): Speed integer, zone + route %, air bar digits, active pedal %, banner text
	_draw_dynamic_pass1_atlas_rects(low_air)
	_draw_dynamic_pass2_batched_vectors(steer_mode)
	_draw_dynamic_pass3_text(font, blink_fast, low_air)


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

	# 4 Corners
	target.draw_texture_rect_region(_ui_atlas_tex, Rect2(x0, y0, m, m), Rect2(sx0, 0.0, sm, sm), col)
	target.draw_texture_rect_region(_ui_atlas_tex, Rect2(x2, y0, m, m), Rect2(sx2, 0.0, sm, sm), col)
	target.draw_texture_rect_region(_ui_atlas_tex, Rect2(x0, y2, m, m), Rect2(sx0, ATLAS_TILE_SIZE - sm, sm, sm), col)
	target.draw_texture_rect_region(_ui_atlas_tex, Rect2(x2, y2, m, m), Rect2(sx2, ATLAS_TILE_SIZE - sm, sm, sm), col)

	# Top & bottom edges
	if mid_w > 0.2:
		target.draw_texture_rect_region(_ui_atlas_tex, Rect2(x1, y0, mid_w, m), Rect2(sx1, 0.0, smid, sm), col)
		target.draw_texture_rect_region(_ui_atlas_tex, Rect2(x1, y2, mid_w, m), Rect2(sx1, ATLAS_TILE_SIZE - sm, smid, sm), col)
	# Left & right edges
	if mid_h > 0.2:
		target.draw_texture_rect_region(_ui_atlas_tex, Rect2(x0, y1, m, mid_h), Rect2(sx0, sm, sm, smid), col)
		target.draw_texture_rect_region(_ui_atlas_tex, Rect2(x2, y1, m, mid_h), Rect2(sx2, sm, sm, smid), col)
	# Center fill
	if draw_center and mid_w > 0.2 and mid_h > 0.2:
		target.draw_texture_rect_region(_ui_atlas_tex, Rect2(x1, y1, mid_w, mid_h), Rect2(sx1, sm, smid, smid), col)


func _draw_box_on(target: CanvasItem, rect: Rect2, bg: Color, border: Color, radius: int = 10, border_w: int = 1) -> void:
	var corner_px: float = float(radius) + 1.5
	_draw_9slice_on(target, rect, ATLAS_FILL_X, corner_px, bg, true)
	_draw_9slice_on(target, rect, ATLAS_BORDER_X, corner_px, border, false)
	if border_w >= 2:
		_draw_9slice_on(target, rect.grow(-0.9), ATLAS_BORDER_X, maxf(corner_px - 0.9, 3.0), border, false)


func _draw_solid_bar_on(target: CanvasItem, rect: Rect2, col: Color) -> void:
	if rect.size.x <= 0.1 or rect.size.y <= 0.1 or col.a <= 0.002:
		return
	target.draw_texture_rect_region(_ui_atlas_tex, rect, ATLAS_WHITE_SRC, col)


func _draw_box(rect: Rect2, bg: Color, border: Color, radius: int = 10, border_w: int = 1) -> void:
	_draw_box_on(self, rect, bg, border, radius, border_w)


func _draw_solid_bar(rect: Rect2, col: Color) -> void:
	_draw_solid_bar_on(self, rect, col)


func _draw_atlas_circle(center: Vector2, radius: float, col: Color) -> void:
	var d: float = radius * 2.0
	draw_texture_rect_region(_ui_atlas_tex, Rect2(center.x - radius, center.y - radius, d, d), ATLAS_CIRCLE_SRC, col)


func _is_top_btn_active(bid: String) -> bool:
	match bid:
		"lights":
			return _headlights_on or _high_beam_on
		"wiper":
			return _wiper_level > 0
		"door_front":
			return _door_front_open
		"door_mid":
			return _door_mid_open
		"teleport":
			return _teleport_open
		"telemetry":
			return ProfileState.telemetry_overlay_enabled if ProfileState != null else false
		_:
			return false


func _draw_static_pass1_atlas_rects(
	steer_mode: int,
	blink_fast: bool,
	blink_turn: bool,
	low_air: bool
) -> void:
	# 1. Digital Cluster Pill + Gear Badge + Empty Bar Tracks
	var r: Rect2 = _rect_cluster_pill
	if r.size.x > 10.0:
		var border_col: Color = Color(1.0, 0.36, 0.28, 0.95) if (low_air and blink_fast) else Color(0.32, 0.46, 0.62, 0.78)
		_draw_box(r, Color(0.05, 0.08, 0.13, 0.82), border_col, 10, 2 if (low_air and blink_fast) else 1)

		var gear_rect: Rect2 = Rect2(r.position.x + 82.0, r.position.y + 13.0, 40.0, 40.0)
		var gear_bg: Color = Color(0.10, 0.36, 0.24, 0.95)
		var gear_bd: Color = Color(0.36, 0.90, 0.60, 0.95)
		if _gear_label == "R":
			gear_bg = Color(0.46, 0.14, 0.16, 0.95)
			gear_bd = Color(1.0, 0.42, 0.40, 0.95)
		elif _gear_label == "P" or _gear_label == "N":
			gear_bg = Color(0.34, 0.24, 0.08, 0.95)
			gear_bd = Color(1.0, 0.78, 0.28, 0.95)
		_draw_box(gear_rect, gear_bg, gear_bd, 7, 1)

		var rx: float = r.position.x + 132.0
		var rw: float = r.end.x - rx - 10.0
		var bar_x: float = rx + 28.0
		var bar_w: float = rw - 28.0
		var rpm_y: float = r.position.y + 26.0
		_draw_solid_bar(Rect2(bar_x, rpm_y + 1.0, bar_w, 9.0), Color(0.12, 0.16, 0.22, 0.95))
		var air_y: float = r.position.y + 44.0
		var air_bar_w: float = bar_w - 44.0
		_draw_solid_bar(Rect2(bar_x, air_y + 2.0, air_bar_w, 9.0), Color(0.12, 0.16, 0.22, 0.95))

	# 2. Top Action Bar Cards
	for bid: String in _top_visible_ids:
		var br: Rect2 = _top_btn_rects[bid] as Rect2
		var is_on: bool = _is_top_btn_active(bid) or (_pressed_top_btn_id == bid)
		_draw_box(
			br,
			Color(0.14, 0.36, 0.52, 0.92) if is_on else Color(0.05, 0.08, 0.13, 0.80),
			Color(0.45, 0.88, 1.0, 1.0) if is_on else Color(0.32, 0.45, 0.58, 0.72),
			8,
			2 if is_on else 1
		)

	# 3. Left Steering Backdrop (Wheel disc / Buttons pads / Gyro boxes)
	if steer_mode == GameConstants.SteeringMode.WHEEL:
		var wc: Vector2 = _rect_steer_box.position + _rect_steer_box.size * 0.5
		var wr: float = _rect_steer_box.size.x * 0.45
		_draw_atlas_circle(wc, wr + 7.5, Color(0.04, 0.07, 0.11, 0.56))
	elif steer_mode == GameConstants.SteeringMode.BUTTONS:
		var l_active: bool = _touch_btn_left or _final_steer < -0.15
		var r_active: bool = _touch_btn_right or _final_steer > 0.15
		_draw_box(
			_rect_btn_steer_l,
			Color(0.12, 0.42, 0.62, 0.90) if l_active else Color(0.05, 0.08, 0.13, 0.78),
			Color(0.45, 0.90, 1.0, 1.0) if l_active else Color(0.32, 0.46, 0.60, 0.75),
			11,
			2 if l_active else 1
		)
		_draw_box(
			_rect_btn_steer_r,
			Color(0.12, 0.42, 0.62, 0.90) if r_active else Color(0.05, 0.08, 0.13, 0.78),
			Color(0.45, 0.90, 1.0, 1.0) if r_active else Color(0.32, 0.46, 0.60, 0.75),
			11,
			2 if r_active else 1
		)
	else:
		_draw_box(_rect_gyro_cal, Color(0.08, 0.18, 0.28, 0.86), Color(0.42, 0.80, 1.0, 0.88), 9, 1)
		_draw_box(_rect_gyro_bar, Color(0.05, 0.08, 0.13, 0.80), Color(0.34, 0.48, 0.62, 0.78), 9, 1)

	# 4. Left Aux: Turn L, Hazard, Turn R, Horn
	var tl_active: bool = (_turn_dir < 0 or _hazard_on)
	var tl_lit: bool = tl_active and blink_turn
	_draw_box(_rect_turn_l, Color(0.56, 0.36, 0.06, 0.92) if tl_lit else Color(0.05, 0.08, 0.13, 0.78), Color(1.0, 0.80, 0.22, 1.0) if tl_active else Color(0.32, 0.45, 0.58, 0.72), 9, 2 if tl_active else 1)

	var hz_lit: bool = _hazard_on and blink_turn
	_draw_box(_rect_hazard, Color(0.58, 0.12, 0.12, 0.92) if hz_lit else Color(0.05, 0.08, 0.13, 0.78), Color(1.0, 0.36, 0.30, 1.0) if _hazard_on else Color(0.32, 0.45, 0.58, 0.72), 9, 2 if _hazard_on else 1)

	var tr_active: bool = (_turn_dir > 0 or _hazard_on)
	var tr_lit: bool = tr_active and blink_turn
	_draw_box(_rect_turn_r, Color(0.56, 0.36, 0.06, 0.92) if tr_lit else Color(0.05, 0.08, 0.13, 0.78), Color(1.0, 0.80, 0.22, 1.0) if tr_active else Color(0.32, 0.45, 0.58, 0.72), 9, 2 if tr_active else 1)

	var horn_on: bool = _sent_horn_active
	_draw_box(
		_rect_horn,
		Color(0.68, 0.44, 0.08, 0.95) if horn_on else Color(0.06, 0.09, 0.14, 0.82),
		Color(1.0, 0.84, 0.26, 1.0) if horn_on else Color(0.82, 0.64, 0.26, 0.82),
		14,
		2
	)

	# 5. Right Gas & Brake Pedal Cards + Static Grip Ribs
	var gas_on: bool = _final_throttle > 0.02
	_draw_box(_rect_gas, Color(0.06, 0.09, 0.14, 0.84), Color(0.38, 0.95, 0.62, 1.0) if gas_on else Color(0.34, 0.46, 0.60, 0.78), 11, 2 if gas_on else 1)
	var brk_on: bool = _final_brake > 0.02
	_draw_box(_rect_brake, Color(0.06, 0.09, 0.14, 0.84), Color(1.0, 0.44, 0.38, 1.0) if brk_on else Color(0.34, 0.46, 0.60, 0.78), 11, 2 if brk_on else 1)

	for rib_i: int in range(5):
		var ryg: float = lerpf(_rect_gas.position.y + 34.0, _rect_gas.end.y - 42.0, float(rib_i) / 4.0)
		_draw_solid_bar(Rect2(_rect_gas.position.x + 12.0, ryg - 1.0, _rect_gas.size.x - 24.0, 2.0), Color(0.90, 0.95, 1.0, 0.22))
		var ryb: float = lerpf(_rect_brake.position.y + 34.0, _rect_brake.end.y - 42.0, float(rib_i) / 4.0)
		_draw_solid_bar(Rect2(_rect_brake.position.x + 12.0, ryb - 1.0, _rect_brake.size.x - 24.0, 2.0), Color(0.90, 0.95, 1.0, 0.22))

	# 6. Right Retarder & Parking Brake Cards + Status Pips
	var ret_on: bool = _retarder_level > 0
	_draw_box(
		_rect_retarder,
		Color(0.36, 0.22, 0.05, 0.92) if ret_on else Color(0.05, 0.08, 0.13, 0.82),
		Color(1.0, 0.74, 0.20, 1.0) if ret_on else Color(0.36, 0.48, 0.62, 0.75),
		9,
		2 if ret_on else 1
	)
	_draw_box(
		_rect_parking,
		Color(0.58, 0.12, 0.14, 0.94) if _parking_brake else Color(0.05, 0.08, 0.13, 0.82),
		Color(1.0, 0.40, 0.36, 1.0) if _parking_brake else Color(0.36, 0.48, 0.62, 0.75),
		9,
		2 if _parking_brake else 1
	)

	var step_w: float = (_rect_retarder.size.x - 20.0) / 3.0
	for lvl: int in range(1, 4):
		var sx: float = _rect_retarder.position.x + 7.0 + float(lvl - 1) * (step_w + 3.0)
		var sy: float = _rect_retarder.end.y - 12.0
		_draw_solid_bar(Rect2(sx, sy, step_w, 6.0), Color(1.0, 0.76, 0.18, 1.0) if _retarder_level >= lvl else Color(0.18, 0.24, 0.32, 0.90))

	_draw_solid_bar(
		Rect2(_rect_parking.position.x + 8.0, _rect_parking.end.y - 9.0, _rect_parking.size.x - 16.0, 4.0),
		Color(1.0, 0.42, 0.36, 1.0) if _parking_brake else Color(0.18, 0.24, 0.32, 0.90)
	)

	# 7. Right Gearbox Cards
	var is_manual: bool = (_gearbox_mode == GameConstants.GearboxMode.MANUAL)
	_draw_box(_rect_am_toggle, Color(0.14, 0.36, 0.56, 0.92) if is_manual else Color(0.07, 0.12, 0.19, 0.86), Color(0.46, 0.86, 1.0, 0.95), 8, 1)

	if not is_manual:
		for i: int in range(mini(4, _rect_auto_gears.size())):
			var gr: Rect2 = _rect_auto_gears[i]
			var active_g: bool = (_auto_gear == i)
			var g_bg: Color = Color(0.05, 0.08, 0.13, 0.80)
			var g_bd: Color = Color(0.28, 0.40, 0.54, 0.70)
			if active_g:
				if i == GameConstants.AutoGear.DRIVE:
					g_bg = Color(0.10, 0.44, 0.28, 0.95)
					g_bd = Color(0.36, 0.94, 0.62, 1.0)
				elif i == GameConstants.AutoGear.REVERSE:
					g_bg = Color(0.52, 0.14, 0.16, 0.95)
					g_bd = Color(1.0, 0.42, 0.40, 1.0)
				else:
					g_bg = Color(0.44, 0.28, 0.08, 0.95)
					g_bd = Color(1.0, 0.80, 0.26, 1.0)
			_draw_box(gr, g_bg, g_bd, 8, 2 if active_g else 1)
	else:
		_draw_box(_rect_manual_up, Color(0.07, 0.16, 0.26, 0.88), Color(0.40, 0.82, 1.0, 0.85), 9, 1)
		_draw_box(_rect_manual_disp, Color(0.12, 0.30, 0.22, 0.95), Color(0.38, 0.92, 0.62, 0.95), 7, 1)
		_draw_box(_rect_manual_down, Color(0.07, 0.16, 0.26, 0.88), Color(0.40, 0.82, 1.0, 0.85), 9, 1)

	# 8. Teleport Dropdown Panel & Items
	if _teleport_open:
		_draw_box(_rect_teleport_panel, Color(0.05, 0.08, 0.13, 0.95), Color(0.38, 0.62, 0.84, 0.90), 9, 1)
		for zr: Rect2 in _rect_teleport_items:
			_draw_box(zr, Color(0.09, 0.14, 0.21, 0.92), Color(0.32, 0.46, 0.62, 0.78), 7, 1)


func _draw_dynamic_pass1_atlas_rects(low_air: bool) -> void:
	# 1. Active RPM & Air Fill Bars inside Digital Cluster Pill
	var r: Rect2 = _rect_cluster_pill
	if r.size.x > 10.0:
		var rx: float = r.position.x + 132.0
		var rw: float = r.end.x - rx - 10.0
		var bar_x: float = rx + 28.0
		var bar_w: float = rw - 28.0

		var rpm_ratio: float = clampf((_rpm - 500.0) / 1900.0, 0.0, 1.0)
		var rpm_y: float = r.position.y + 26.0
		var rpm_col: Color = Color(0.32, 0.88, 0.54) if rpm_ratio < 0.72 else (Color(1.0, 0.76, 0.22) if rpm_ratio < 0.88 else Color(1.0, 0.34, 0.30))
		_draw_solid_bar_on(_dyn_canvas, Rect2(bar_x + 1.0, rpm_y + 2.0, maxf(2.0, (bar_w - 2.0) * rpm_ratio), 7.0), rpm_col)

		var air_ratio: float = clampf(_air_bar / GameConstants.AIR_PRESSURE_MAX_BAR, 0.0, 1.0)
		var air_y: float = r.position.y + 44.0
		var air_bar_w: float = bar_w - 44.0
		var air_fill_col: Color = Color(1.0, 0.30, 0.26) if low_air else Color(0.30, 0.82, 0.98)
		_draw_solid_bar_on(_dyn_canvas, Rect2(bar_x + 1.0, air_y + 3.0, maxf(2.0, (air_bar_w - 2.0) * air_ratio), 7.0), air_fill_col)

	# 2. Active Gas & Brake Pedal Fill Bars (+ grip ribs when depressed so ribs stay visible above fill)
	if _final_throttle > 0.01:
		_draw_pedal_fill_bar_on(_dyn_canvas, _rect_gas, _final_throttle, Color(0.22, 0.84, 0.46, 0.88))
		for rib_i: int in range(5):
			var ryg: float = lerpf(_rect_gas.position.y + 34.0, _rect_gas.end.y - 42.0, float(rib_i) / 4.0)
			_draw_solid_bar_on(_dyn_canvas, Rect2(_rect_gas.position.x + 12.0, ryg - 1.0, _rect_gas.size.x - 24.0, 2.0), Color(0.90, 0.95, 1.0, 0.22))

	if _final_brake > 0.01:
		_draw_pedal_fill_bar_on(_dyn_canvas, _rect_brake, _final_brake, Color(0.88, 0.24, 0.22, 0.88))
		for rib_i: int in range(5):
			var ryb: float = lerpf(_rect_brake.position.y + 34.0, _rect_brake.end.y - 42.0, float(rib_i) / 4.0)
			_draw_solid_bar_on(_dyn_canvas, Rect2(_rect_brake.position.x + 12.0, ryb - 1.0, _rect_brake.size.x - 24.0, 2.0), Color(0.90, 0.95, 1.0, 0.22))

	# 3. Center Alert / Toast Banner
	if not _banner_msg.is_empty():
		_draw_box_on(_dyn_canvas, _rect_banner, _banner_bg, _banner_border, 9, _banner_border_w)


func _draw_pedal_fill_bar_on(target: CanvasItem, rect: Rect2, amount: float, fill_col: Color) -> void:
	if amount > 0.01:
		var inner_pad: float = 4.0
		var max_h: float = rect.size.y - inner_pad * 2.0
		var fill_h: float = clampf(max_h * amount, 4.0, max_h)
		_draw_solid_bar_on(target, Rect2(rect.position.x + inner_pad, rect.end.y - inner_pad - fill_h, rect.size.x - inner_pad * 2.0, fill_h), fill_col)


# --- Pass 2: Disjoint Single-Draw-Call Batched Triangle Arrays for Static vs Dynamic Vectors ---

func _draw_static_pass2_batched_vectors(steer_mode: int, blink_turn: bool) -> void:
	_building_dynamic_tris = false
	_tri_pts.clear()
	_tri_cols.clear()
	_tri_idx.clear()

	# 1. Top Action Bar Vector Icons
	for bid: String in _top_visible_ids:
		var br: Rect2 = _top_btn_rects[bid] as Rect2
		var icon_id: String = _get_top_btn_icon_name(bid)
		var ic_col: Color = _get_top_btn_icon_color(bid)
		var ic_rect: Rect2 = Rect2(br.position.x + (br.size.x - 22.0) * 0.5, br.position.y + 5.0, 22.0, 22.0)
		_push_icon(ic_rect, icon_id, ic_col, 1.0)

	# 2. Left Steering Cluster Static Vectors (BUTTONS arrows or GYRO icon + static track)
	if steer_mode == GameConstants.SteeringMode.BUTTONS:
		_push_icon(Rect2(_rect_btn_steer_l.position + Vector2(20.0, 16.0), Vector2(_rect_btn_steer_l.size.x - 40.0, 52.0)), "arrow_left", Color(0.96, 0.99, 1.0), 1.2)
		_push_icon(Rect2(_rect_btn_steer_r.position + Vector2(20.0, 16.0), Vector2(_rect_btn_steer_r.size.x - 40.0, 52.0)), "arrow_right", Color(0.96, 0.99, 1.0), 1.2)
	elif steer_mode == GameConstants.SteeringMode.TILT_GYRO:
		_push_icon(Rect2(_rect_gyro_cal.position + Vector2(12.0, 8.0), Vector2(28.0, 28.0)), "gyro", Color(0.48, 0.88, 1.0), 1.0)
		var track_y: float = _rect_gyro_bar.position.y + 48.0
		var x_l: float = _rect_gyro_bar.position.x + 18.0
		var x_r: float = _rect_gyro_bar.end.x - 18.0
		var x_mid: float = (x_l + x_r) * 0.5
		_push_seg(Vector2(x_l, track_y), Vector2(x_r, track_y), 4.0, Color(0.28, 0.40, 0.52, 0.90))
		_push_seg(Vector2(x_mid, track_y - 10.0), Vector2(x_mid, track_y + 10.0), 2.0, Color(0.65, 0.75, 0.85, 0.80))

	# 3. Left Aux Icons (Turn L, Hazard, Turn R, Horn)
	var tl_lit: bool = (_turn_dir < 0 or _hazard_on) and blink_turn
	var hz_lit: bool = _hazard_on and blink_turn
	var tr_lit: bool = (_turn_dir > 0 or _hazard_on) and blink_turn
	_push_icon(_rect_turn_l.grow(-10.0), "turn_left", Color(1.0, 0.84, 0.22) if tl_lit else Color(0.84, 0.90, 0.96), 1.0)
	_push_icon(_rect_hazard.grow(-10.0), "hazard", Color(1.0, 0.42, 0.34) if hz_lit else Color(0.92, 0.72, 0.68), 1.0)
	_push_icon(_rect_turn_r.grow(-10.0), "turn_right", Color(1.0, 0.84, 0.22) if tr_lit else Color(0.84, 0.90, 0.96), 1.0)
	_push_icon(Rect2(_rect_horn.position + Vector2(14.0, 8.0), Vector2(_rect_horn.size.x - 28.0, 38.0)), "horn", Color(1.0, 0.96, 0.82) if _sent_horn_active else Color(1.0, 0.82, 0.32), 1.1)

	# 4. Right Pedal Icons
	_push_icon(Rect2(_rect_gas.position.x + (_rect_gas.size.x - 32.0) * 0.5, _rect_gas.position.y + 10.0, 32.0, 32.0), "pedal_gas", Color(1.0, 1.0, 1.0, 0.96), 1.0)
	_push_icon(Rect2(_rect_brake.position.x + (_rect_brake.size.x - 32.0) * 0.5, _rect_brake.position.y + 10.0, 32.0, 32.0), "pedal_brake", Color(1.0, 1.0, 1.0, 0.96), 1.0)

	# 5. Retarder & Parking Brake Icons
	var ret_on: bool = _retarder_level > 0
	var compact_ret: bool = _rect_retarder.size.x < 74.0
	var ret_ic_pos: Vector2 = Vector2(5.0, 6.0) if compact_ret else Vector2(6.0, 5.0)
	var ret_ic_sz: Vector2 = Vector2(24.0, 24.0) if compact_ret else Vector2(26.0, 26.0)
	_push_icon(Rect2(_rect_retarder.position + ret_ic_pos, ret_ic_sz), "retarder", Color(1.0, 0.80, 0.24) if ret_on else Color(0.84, 0.90, 0.96), 1.0)
	var compact_pk: bool = _rect_parking.size.x < 80.0
	var pk_ic_pos: Vector2 = Vector2(5.0, 11.0) if compact_pk else Vector2(7.0, 10.0)
	var pk_ic_sz: Vector2 = Vector2(22.0, 22.0) if compact_pk else Vector2(24.0, 24.0)
	_push_icon(Rect2(_rect_parking.position + pk_ic_pos, pk_ic_sz), "parking_brake", Color(1.0, 0.92, 0.90) if _parking_brake else Color(0.82, 0.88, 0.96), 1.0)

	# 6. Manual Gearbox Shift Arrows
	if _gearbox_mode == GameConstants.GearboxMode.MANUAL:
		var man_arrow_x: float = (_rect_manual_up.size.x - 32.0) * 0.5
		_push_icon(Rect2(_rect_manual_up.position + Vector2(man_arrow_x, 8.0), Vector2(32.0, 28.0)), "gear_up", Color(0.52, 0.92, 1.0), 1.1)
		_push_icon(Rect2(_rect_manual_down.position + Vector2(man_arrow_x, 8.0), Vector2(32.0, 28.0)), "gear_down", Color(1.0, 0.78, 0.34), 1.1)

	if _tri_idx.size() >= 3:
		RenderingServer.canvas_item_add_triangle_array(get_canvas_item(), _tri_idx, _tri_pts, _tri_cols)


func _draw_dynamic_pass2_batched_vectors(steer_mode: int) -> void:
	_building_dynamic_tris = true
	_dyn_tri_pts.clear()
	_dyn_tri_cols.clear()
	_dyn_tri_idx.clear()

	if steer_mode == GameConstants.SteeringMode.WHEEL:
		_push_steering_wheel_vectors()
	elif steer_mode == GameConstants.SteeringMode.TILT_GYRO:
		var track_y: float = _rect_gyro_bar.position.y + 48.0
		var x_l: float = _rect_gyro_bar.position.x + 18.0
		var x_r: float = _rect_gyro_bar.end.x - 18.0
		var x_mid: float = (x_l + x_r) * 0.5
		var dot_x: float = lerpf(x_l, x_r, (_final_steer + 1.0) * 0.5)
		_push_seg(Vector2(x_mid, track_y), Vector2(dot_x, track_y), 5.0, Color(0.36, 0.88, 1.0, 0.95))
		_push_disc(Vector2(dot_x, track_y), 9.0, 18, Color(1.0, 0.80, 0.24, 1.0))

	if _final_throttle > 0.01:
		_push_icon(Rect2(_rect_gas.position.x + (_rect_gas.size.x - 32.0) * 0.5, _rect_gas.position.y + 10.0, 32.0, 32.0), "pedal_gas", Color(1.0, 1.0, 1.0, 0.96), 1.0)
	if _final_brake > 0.01:
		_push_icon(Rect2(_rect_brake.position.x + (_rect_brake.size.x - 32.0) * 0.5, _rect_brake.position.y + 10.0, 32.0, 32.0), "pedal_brake", Color(1.0, 1.0, 1.0, 0.96), 1.0)

	_building_dynamic_tris = false
	if _dyn_tri_idx.size() >= 3:
		RenderingServer.canvas_item_add_triangle_array(_dyn_canvas.get_canvas_item(), _dyn_tri_idx, _dyn_tri_pts, _dyn_tri_cols)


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
		# Slight 0.35*hw end-cap extension seals corner miter notches cleanly on crisp HUD icons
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


func _push_steering_wheel_vectors() -> void:
	var c: Vector2 = _rect_steer_box.position + _rect_steer_box.size * 0.5
	var radius: float = _rect_steer_box.size.x * 0.45
	var ang: float = deg_to_rad(_final_steer * WHEEL_MAX_VISUAL_DEG)

	_push_arc(c, radius + 7.0, 0.0, TAU, 36, 1.6, Color(0.32, 0.48, 0.64, 0.50))

	if absf(_final_steer) > 0.02:
		var a0: float = -PI * 0.5
		var a1: float = a0 + _final_steer * (PI * 0.48)
		_push_arc(c, radius + 7.0, minf(a0, a1), maxf(a0, a1), 20, 3.6, Color(0.36, 0.88, 1.0, 0.92))

	var spoke_col: Color = Color(0.24, 0.30, 0.38, 0.96)
	var spoke_hi: Color = Color(0.55, 0.65, 0.76, 0.90)
	var spoke_angles: Array[float] = [-0.14, PI + 0.14, PI * 0.5]
	for sa: float in spoke_angles:
		var a: float = sa + ang
		var p_in: Vector2 = c + Vector2(cos(a), sin(a)) * (radius * 0.24)
		var p_out: Vector2 = c + Vector2(cos(a), sin(a)) * (radius * 0.92)
		_push_seg(p_in, p_out, 13.0, spoke_col)
		_push_seg(p_in, p_out, 2.0, spoke_hi)

	var grip_col: Color = Color(0.86, 0.92, 0.98, 0.80) if _touch_steer_active else Color(0.48, 0.58, 0.70, 0.72)
	_push_arc(c, radius, 0.0, TAU, 40, 14.0, Color(0.14, 0.18, 0.24, 0.96))
	_push_arc(c, radius + 6.0, 0.0, TAU, 40, 1.8, grip_col)
	_push_arc(c, radius - 6.0, 0.0, TAU, 40, 1.4, Color(0.28, 0.36, 0.46, 0.80))

	var top_a: float = -PI * 0.5 + ang
	_push_arc(c, radius, top_a - 0.12, top_a + 0.12, 8, 14.0, Color(1.0, 0.76, 0.20, 1.0))

	_push_disc(c, radius * 0.28, 22, Color(0.10, 0.14, 0.20, 0.98))
	_push_arc(c, radius * 0.28, 0.0, TAU, 22, 2.0, Color(0.55, 0.78, 0.96, 0.88))
	_push_disc(c, radius * 0.10, 12, Color(0.36, 0.82, 1.0, 0.90))


func _push_icon(rect: Rect2, icon_name: String, col: Color, width_scale: float = 1.0) -> void:
	var side: float = minf(rect.size.x, rect.size.y)
	if side <= 2.0:
		return
	var c: Vector2 = rect.position + rect.size * 0.5
	var r: float = side * 0.42
	var w: float = maxf(1.6, side * 0.088 * width_scale)

	match icon_name:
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
		"door_mid":
			_push_rect_outline(Rect2(c + Vector2(-r * 0.84, -r * 0.82), Vector2(r * 1.68, r * 1.64)), w, col)
			_push_seg(c + Vector2(0.0, -r * 0.82), c + Vector2(0.0, r * 0.82), w * 0.85, col)
			_push_polyline(PackedVector2Array([
				c + Vector2(-r * 0.24, -r * 0.24),
				c + Vector2(-r * 0.54, 0.0),
				c + Vector2(-r * 0.24, r * 0.24),
			]), w * 0.95, col)
			_push_polyline(PackedVector2Array([
				c + Vector2(r * 0.24, -r * 0.24),
				c + Vector2(r * 0.54, 0.0),
				c + Vector2(r * 0.24, r * 0.24),
			]), w * 0.95, col)
		"horn":
			# Convex decomposition: tube quad + flared bell trapezoid + sound arcs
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
		"teleport":
			var head_c: Vector2 = c + Vector2(0.0, -r * 0.22)
			var head_r: float = r * 0.52
			_push_arc(head_c, head_r, PI * 0.85, PI * 2.15, 12, w, col)
			var tip_pt: Vector2 = c + Vector2(0.0, r * 0.78)
			_push_seg(head_c + Vector2(-head_r * 0.88, head_r * 0.44), tip_pt, w, col)
			_push_seg(head_c + Vector2(head_r * 0.88, head_r * 0.44), tip_pt, w, col)
			_push_disc(head_c, r * 0.18, 8, col)
			_push_seg(c + Vector2(-r * 0.55, r * 0.88), c + Vector2(r * 0.55, r * 0.88), w * 0.85, col)
		"sun_moon":
			_push_arc(c, r * 0.46, PI * 0.5, PI * 1.5, 10, w, col)
			_push_seg(c + Vector2(0.0, -r * 0.46), c + Vector2(0.0, r * 0.46), w * 0.85, col)
			for i: int in range(5):
				var a: float = PI * 0.60 + float(i) * (PI * 0.20)
				var dir: Vector2 = Vector2(cos(a), sin(a))
				_push_seg(c + dir * (r * 0.64), c + dir * (r * 0.94), w * 0.85, col)
			_push_arc(c + Vector2(r * 0.18, 0.0), r * 0.54, -PI * 0.42, PI * 0.42, 10, w, col)
			_push_arc(c + Vector2(r * 0.46, 0.0), r * 0.44, PI * 0.62, PI * 1.38, 8, w * 0.85, col)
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
		"settings":
			_push_arc(c, r * 0.56, 0.0, TAU, 14, w, col)
			_push_arc(c, r * 0.22, 0.0, TAU, 10, w * 0.9, col)
			for i: int in range(6):
				var a: float = float(i) * (TAU / 6.0)
				var dir: Vector2 = Vector2(cos(a), sin(a))
				_push_seg(c + dir * (r * 0.58), c + dir * (r * 0.92), w * 1.25, col)
		"turn_left":
			_push_icon_turn(c, r, col, -1.0)
		"turn_right":
			_push_icon_turn(c, r, col, 1.0)
		"pedal_gas":
			_push_rect_outline(Rect2(c + Vector2(-r * 0.48, -r * 0.88), Vector2(r * 0.96, r * 1.76)), w, col)
			for i: int in range(4):
				var y: float = lerpf(-r * 0.52, r * 0.52, float(i) / 3.0)
				_push_seg(c + Vector2(-r * 0.28, y + r * 0.10), c + Vector2(r * 0.28, y - r * 0.10), w * 0.85, col)
		"pedal_brake":
			_push_rect_outline(Rect2(c + Vector2(-r * 0.78, -r * 0.54), Vector2(r * 1.56, r * 1.08)), w, col)
			for i: int in range(4):
				var x: float = lerpf(-r * 0.46, r * 0.46, float(i) / 3.0)
				_push_seg(c + Vector2(x, -r * 0.32), c + Vector2(x, r * 0.32), w * 0.85, col)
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
	# Convex decomposition: rectangular shaft + triangular head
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


func _get_top_btn_icon_name(bid: String) -> String:
	match bid:
		"camera":
			return "camera"
		"lights":
			return "high_beam" if _high_beam_on else "headlight"
		"wiper":
			return "wiper"
		"door_front":
			return "door_front"
		"door_mid":
			return "door_mid"
		"time":
			return "sun_moon"
		"teleport":
			return "teleport"
		"rescue":
			return "rescue"
		"telemetry":
			return "telemetry"
		_:
			return "settings"


func _get_top_btn_icon_color(bid: String) -> Color:
	if bid == "lights":
		if _high_beam_on:
			return Color(0.42, 0.78, 1.0, 1.0)
		if _headlights_on:
			return Color(0.42, 0.95, 0.58, 1.0)
	if _is_top_btn_active(bid):
		return Color(1.0, 0.80, 0.24, 1.0)
	return Color(0.92, 0.96, 1.0, 1.0)


func _get_top_btn_label(bid: String) -> String:
	match bid:
		"camera":
			return _get_camera_short_label(_camera_mode_id)
		"lights":
			return "Pha" if _high_beam_on else ("Cos" if _headlights_on else "Den")
		"wiper":
			return "Gat" if _wiper_level == 0 else ("G%d" % _wiper_level)
		"door_front":
			return "C.Tr"
		"door_mid":
			return "C.Gi"
		"time":
			return _get_time_short_label()
		"teleport":
			return "Khu"
		"rescue":
			return "Cuu"
		"telemetry":
			return "Tlm"
		_:
			return "Cai"


# --- Pass 3: Consecutive Batched Font Text Rendering (Static vs Dynamic Layers) ---

func _draw_static_pass3_text(
	font: Font,
	steer_mode: int,
	blink_fast: bool,
	low_air: bool
) -> void:
	# 1. Digital Cluster Pill Static Labels & Gear Badge
	var r: Rect2 = _rect_cluster_pill
	if r.size.x > 10.0:
		draw_string(font, Vector2(r.position.x + 28.0, r.position.y + 56.0), "km/h", HORIZONTAL_ALIGNMENT_LEFT, -1, 10, Color(0.68, 0.78, 0.88, 1.0))

		var gear_rect: Rect2 = Rect2(r.position.x + 82.0, r.position.y + 13.0, 40.0, 40.0)
		draw_string(font, Vector2(gear_rect.position.x, gear_rect.position.y + 27.0), _gear_label, HORIZONTAL_ALIGNMENT_CENTER, gear_rect.size.x, 18, Color(1.0, 1.0, 1.0, 1.0))

		var rx: float = r.position.x + 132.0
		var rpm_y: float = r.position.y + 26.0
		draw_string(font, Vector2(rx, rpm_y + 9.0), "RPM", HORIZONTAL_ALIGNMENT_LEFT, -1, 9, Color(0.72, 0.78, 0.86, 1.0))

		var air_y: float = r.position.y + 44.0
		var air_lbl_col: Color = Color(1.0, 0.36, 0.30) if (low_air and blink_fast) else Color(0.50, 0.88, 1.0, 1.0)
		draw_string(font, Vector2(rx, air_y + 10.0), "AIR", HORIZONTAL_ALIGNMENT_LEFT, -1, 9, air_lbl_col)

	# 2. Top Action Bar Micro-Labels
	for bid: String in _top_visible_ids:
		var br: Rect2 = _top_btn_rects[bid] as Rect2
		var lbl_col: Color = Color(1.0, 0.95, 0.80, 1.0) if _is_top_btn_active(bid) else Color(0.84, 0.90, 0.96, 1.0)
		draw_string(font, Vector2(br.position.x, br.end.y - 6.0), _get_top_btn_label(bid), HORIZONTAL_ALIGNMENT_CENTER, br.size.x, 10, lbl_col)

	# 3. Left Steering Labels (BUTTONS / TILT_GYRO)
	if steer_mode == GameConstants.SteeringMode.BUTTONS:
		draw_string(font, Vector2(_rect_btn_steer_l.position.x, _rect_btn_steer_l.end.y - 12.0), "TRAI", HORIZONTAL_ALIGNMENT_CENTER, _rect_btn_steer_l.size.x, 12, Color(0.86, 0.93, 1.0))
		draw_string(font, Vector2(_rect_btn_steer_r.position.x, _rect_btn_steer_r.end.y - 12.0), "PHAI", HORIZONTAL_ALIGNMENT_CENTER, _rect_btn_steer_r.size.x, 12, Color(0.86, 0.93, 1.0))
	elif steer_mode == GameConstants.SteeringMode.TILT_GYRO:
		draw_string(font, Vector2(_rect_gyro_cal.position.x + 36.0, _rect_gyro_cal.position.y + 27.0), "CAN BANG 0", HORIZONTAL_ALIGNMENT_CENTER, _rect_gyro_cal.size.x - 44.0, 13, Color(0.95, 0.98, 1.0))
		draw_string(font, Vector2(_rect_gyro_bar.position.x, _rect_gyro_bar.position.y + 18.0), "NGHIENG MAY (GYRO)", HORIZONTAL_ALIGNMENT_CENTER, _rect_gyro_bar.size.x, 11, Color(0.70, 0.84, 0.96))

	# 4. Left Horn Label
	draw_string(font, Vector2(_rect_horn.position.x, _rect_horn.end.y - 8.0), "COI", HORIZONTAL_ALIGNMENT_CENTER, _rect_horn.size.x, 12, Color(1.0, 0.94, 0.78))

	# 5. Right Pedals Static Labels
	draw_string(font, Vector2(_rect_gas.position.x, _rect_gas.end.y - 10.0), "GA", HORIZONTAL_ALIGNMENT_CENTER, _rect_gas.size.x, 12, Color(0.96, 0.98, 1.0))
	draw_string(font, Vector2(_rect_brake.position.x, _rect_brake.end.y - 10.0), "PHANH", HORIZONTAL_ALIGNMENT_CENTER, _rect_brake.size.x, 12, Color(0.96, 0.98, 1.0))

	# 6. Retarder Text
	var ret_on: bool = _retarder_level > 0
	var ret_tx_off: float = 31.0 if _rect_retarder.size.x < 74.0 else 34.0
	var ret_tx_w: float = maxf(34.0, _rect_retarder.size.x - ret_tx_off - 3.0)
	draw_string(font, Vector2(_rect_retarder.position.x + ret_tx_off, _rect_retarder.position.y + 23.0), "RET %d" % _retarder_level, HORIZONTAL_ALIGNMENT_LEFT, ret_tx_w, 11, Color(1.0, 0.90, 0.56) if ret_on else Color(0.86, 0.90, 0.96))

	# 7. Parking Brake Text (cleanly spaced right of (P) icon)
	var pk_col: Color = Color(1.0, 0.94, 0.92) if _parking_brake else Color(0.84, 0.90, 0.96)
	var pk_tx_off: float = 29.0 if _rect_parking.size.x < 80.0 else 35.0
	var pk_tx_w: float = maxf(40.0, _rect_parking.size.x - pk_tx_off - 3.0)
	draw_string(font, Vector2(_rect_parking.position.x + pk_tx_off, _rect_parking.position.y + 20.0), "PHANH", HORIZONTAL_ALIGNMENT_CENTER, pk_tx_w, 10, pk_col)
	draw_string(font, Vector2(_rect_parking.position.x + pk_tx_off, _rect_parking.position.y + 35.0), "TAY", HORIZONTAL_ALIGNMENT_CENTER, pk_tx_w, 10, Color(1.0, 0.78, 0.72) if _parking_brake else Color(0.68, 0.78, 0.88))

	# 8. Gearbox A/M + Shifter Text
	var is_manual: bool = (_gearbox_mode == GameConstants.GearboxMode.MANUAL)
	draw_string(font, Vector2(_rect_am_toggle.position.x, _rect_am_toggle.position.y + 22.0), "M" if is_manual else "AUTO", HORIZONTAL_ALIGNMENT_CENTER, _rect_am_toggle.size.x, 12, Color(0.96, 0.99, 1.0))

	if not is_manual:
		var labels: Array[String] = ["P", "R", "N", "D"]
		for i: int in range(mini(4, _rect_auto_gears.size())):
			var gr: Rect2 = _rect_auto_gears[i]
			var active_g: bool = (_auto_gear == i)
			draw_string(font, Vector2(gr.position.x, gr.position.y + gr.size.y * 0.5 + 6.0), labels[i], HORIZONTAL_ALIGNMENT_CENTER, gr.size.x, 16, Color(1.0, 1.0, 1.0) if active_g else Color(0.74, 0.82, 0.90))
	else:
		draw_string(font, Vector2(_rect_manual_up.position.x, _rect_manual_up.end.y - 10.0), "M+", HORIZONTAL_ALIGNMENT_CENTER, _rect_manual_up.size.x, 13, Color(0.95, 0.98, 1.0))
		draw_string(font, Vector2(_rect_manual_disp.position.x, _rect_manual_disp.position.y + 23.0), _gear_label, HORIZONTAL_ALIGNMENT_CENTER, _rect_manual_disp.size.x, 15, Color(1.0, 1.0, 1.0))
		draw_string(font, Vector2(_rect_manual_down.position.x, _rect_manual_down.end.y - 10.0), "M-", HORIZONTAL_ALIGNMENT_CENTER, _rect_manual_down.size.x, 13, Color(0.95, 0.98, 1.0))

	# 9. Teleport Dropdown Header + Zone Labels
	if _teleport_open:
		draw_string(font, Vector2(_rect_teleport_panel.position.x, _rect_teleport_panel.position.y + 19.0), "DICH CHUYEN KHU VUC", HORIZONTAL_ALIGNMENT_CENTER, _rect_teleport_panel.size.x, 10, Color(0.54, 0.84, 1.0, 1.0))
		for zi: int in range(mini(ZONE_ITEMS.size(), _rect_teleport_items.size())):
			var zr: Rect2 = _rect_teleport_items[zi]
			draw_string(font, Vector2(zr.position.x + 10.0, zr.position.y + 21.0), str(ZONE_ITEMS[zi]["short"]), HORIZONTAL_ALIGNMENT_LEFT, zr.size.x - 16.0, 12, Color(0.95, 0.98, 1.0, 1.0))


func _draw_dynamic_pass3_text(
	font: Font,
	blink_fast: bool,
	low_air: bool
) -> void:
	# 1. Digital Cluster Pill Live Telemetry Strings (Speed, Zone + Route %, Air Pressure)
	var r: Rect2 = _rect_cluster_pill
	if r.size.x > 10.0:
		var spd_str: String = "%d" % int(round(absf(_speed_kmh)))
		_dyn_canvas.draw_string(font, Vector2(r.position.x + 12.0, r.position.y + 39.0), spd_str, HORIZONTAL_ALIGNMENT_RIGHT, 62.0, 30, Color(0.97, 0.99, 1.0, 1.0))

		var rx: float = r.position.x + 132.0
		var rw: float = r.end.x - rx - 10.0
		var pct: int = int(round(_route_progress_ratio * 100.0))
		_dyn_canvas.draw_string(font, Vector2(rx, r.position.y + 18.0), _zone_label_vi, HORIZONTAL_ALIGNMENT_LEFT, rw - 34.0, 11, Color(0.66, 0.90, 1.0, 1.0))
		_dyn_canvas.draw_string(font, Vector2(rx + rw - 36.0, r.position.y + 18.0), "%d%%" % pct, HORIZONTAL_ALIGNMENT_RIGHT, 36.0, 11, Color(0.95, 0.88, 0.56, 1.0))

		var bar_x: float = rx + 28.0
		var bar_w: float = rw - 28.0
		var air_bar_w: float = bar_w - 44.0
		var air_y: float = r.position.y + 44.0
		var air_lbl_col: Color = Color(1.0, 0.36, 0.30) if (low_air and blink_fast) else Color(0.50, 0.88, 1.0, 1.0)
		_dyn_canvas.draw_string(font, Vector2(bar_x + air_bar_w + 4.0, air_y + 10.0), "%.1fb" % _air_bar, HORIZONTAL_ALIGNMENT_RIGHT, 40.0, 10, air_lbl_col)

	# 2. Active Pedal Live Analog % (+ GA/PHANH label overlay above green/red fill bar)
	if _final_throttle > 0.01:
		if _final_throttle > 0.02:
			_dyn_canvas.draw_string(font, Vector2(_rect_gas.position.x, _rect_gas.end.y - 26.0), "%d%%" % int(round(_final_throttle * 100.0)), HORIZONTAL_ALIGNMENT_CENTER, _rect_gas.size.x, 12, Color(1.0, 1.0, 1.0))
		_dyn_canvas.draw_string(font, Vector2(_rect_gas.position.x, _rect_gas.end.y - 10.0), "GA", HORIZONTAL_ALIGNMENT_CENTER, _rect_gas.size.x, 12, Color(0.96, 0.98, 1.0))

	if _final_brake > 0.01:
		if _final_brake > 0.02:
			_dyn_canvas.draw_string(font, Vector2(_rect_brake.position.x, _rect_brake.end.y - 26.0), "%d%%" % int(round(_final_brake * 100.0)), HORIZONTAL_ALIGNMENT_CENTER, _rect_brake.size.x, 12, Color(1.0, 1.0, 1.0))
		_dyn_canvas.draw_string(font, Vector2(_rect_brake.position.x, _rect_brake.end.y - 10.0), "PHANH", HORIZONTAL_ALIGNMENT_CENTER, _rect_brake.size.x, 12, Color(0.96, 0.98, 1.0))

	# 3. Center Banner Text
	if not _banner_msg.is_empty():
		_dyn_canvas.draw_string(font, Vector2(_rect_banner.position.x, _rect_banner.position.y + 22.0), _banner_msg, HORIZONTAL_ALIGNMENT_CENTER, _rect_banner.size.x, 13, _banner_txt_col)
