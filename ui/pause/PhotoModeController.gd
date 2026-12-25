class_name PhotoModeController
extends Control

# Mobile Photo Studio Mode Controller (v0.1.23 -- BSVN-0123)
# Zero extra SubViewports (+0 MB VRAM): reuses MainCamera while paused with 360-deg anti-clip
# orbit (ellipsoidal hull + OBB + ground clamp), touch drag/pinch, DEVICE_ID_EMULATION-guarded
# mouse orbit/wheel, compact charcoal/amber studio bars (>70% open frame) & real PNG capture.

signal photo_mode_closed(return_to_pause: bool)
signal photo_saved(path: String, ok: bool)

const CAM_DEFAULTS: Dictionary = {"yaw": 36.0, "pitch": 10.0, "dist": 12.5, "height": 1.65, "fov": 46.0}
const PITCH_RANGE_RAD: Vector2 = Vector2(deg_to_rad(-10.0), deg_to_rad(62.0))
const DIST_RANGE_M: Vector2 = Vector2(5.5, 28.0)
const HEIGHT_RANGE_M: Vector2 = Vector2(0.6, 6.5)
const FOV_RANGE_DEG: Vector2 = Vector2(24.0, 78.0)
const GROUND_CLEARANCE_M: float = 0.45
const HULL_ELLIPSOID: Vector3 = Vector3(5.0, 3.3, 8.2)
const MOUSE_POINTER_ID: int = -100

var _bus_ctrl: Node = null
var _env_lighting: Node = null
var _world_streamer: Node = null
var _cam_ray_query: PhysicsRayQueryParameters3D = null
var _open: bool = false
var _ui_hidden: bool = false
var _capturing: bool = false
var _updating_ui: bool = false
var _prev_cam_mode: int = GameConstants.CameraMode.COCKPIT_1P
var _arm_seq: int = 0
var _capture_seq: int = 0
var _sky_flush_frames: int = 0
var _toast_timer: float = 0.0
var _hint_timer: float = 0.0
var _orbit_yaw_rad: float = deg_to_rad(36.0)
var _orbit_pitch_rad: float = deg_to_rad(10.0)
var _distance_m: float = 12.5
var _height_m: float = 1.65
var _fov_deg: float = 46.0
var _hour_24: float = 9.75
var _is_wet: bool = false
var _touches: Dictionary = {}
var _prev_pinch_dist: float = -1.0
var _drag_area: Control = null
var _ui: Dictionary = {}
var _styles: Dictionary = {}
var _tex_grabber: Texture2D = null

func _init() -> void: process_mode = Node.PROCESS_MODE_ALWAYS
func _exit_tree() -> void: cleanup()
func is_open() -> bool: return _open and visible
func is_ui_hidden() -> bool: return _ui_hidden
func save_photo_async() -> void: save_photo("")
func bind_context(bus_ctrl: Node, env_lighting: Node, world_streamer: Node) -> void:
	_bus_ctrl = bus_ctrl; _env_lighting = env_lighting; _world_streamer = world_streamer; _ensure_ray_query()
func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS; set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_STOP; visible = false
	_init_styles(); _build_ui()
	if not resized.is_connected(_on_resized): resized.connect(_on_resized)
	if EventBus != null and not EventBus.language_changed.is_connected(_on_language_changed):
		EventBus.language_changed.connect(_on_language_changed)
	apply_translations(); _update_layout(get_viewport_rect().size)
func cleanup() -> void:
	_arm_seq += 1; _capture_seq += 1; _capturing = false
	if _open:
		_open = false
		if is_inside_tree() and get_tree() != null: get_tree().paused = false
	if resized.is_connected(_on_resized): resized.disconnect(_on_resized)
	if EventBus != null and EventBus.language_changed.is_connected(_on_language_changed):
		EventBus.language_changed.disconnect(_on_language_changed)
	if _valid(_drag_area) and _drag_area.gui_input.is_connected(_on_drag_area_gui_input):
		_drag_area.gui_input.disconnect(_on_drag_area_gui_input)
	for v: Variant in _ui.values():
		if v is PanelContainer and _valid(v as Node):
			(v as PanelContainer).remove_theme_stylebox_override("panel")
		elif v is Button and _valid(v as Node):
			var btn: Button = v as Button
			for c: Dictionary in btn.pressed.get_connections(): btn.pressed.disconnect(c["callable"])
			btn.icon = null
			for k: String in ["normal", "hover", "pressed", "disabled"]: btn.remove_theme_stylebox_override(k)
		elif v is HSlider and _valid(v as Node):
			var sl: HSlider = v as HSlider
			for c: Dictionary in sl.value_changed.get_connections(): sl.value_changed.disconnect(c["callable"])
			for c: Dictionary in sl.drag_ended.get_connections(): sl.drag_ended.disconnect(c["callable"])
			for k: String in ["slider", "grabber_area", "grabber_area_highlight"]: sl.remove_theme_stylebox_override(k)
			sl.remove_theme_icon_override("grabber"); sl.remove_theme_icon_override("grabber_highlight")
	_styles.clear(); _ui.clear(); _touches.clear(); _tex_grabber = null; _cam_ray_query = null
	_drag_area = null; _bus_ctrl = null; _env_lighting = null; _world_streamer = null

func open_photo_mode() -> void:
	_arm_seq += 1
	var seq: int = _arm_seq
	_touches.clear(); _prev_pinch_dist = -1.0
	_set_controls_mouse_filter(Control.MOUSE_FILTER_IGNORE); _ensure_ray_query()
	var rig: Node = _get_camera_rig()
	_prev_cam_mode = int(rig.call("get_camera_mode")) if (rig != null and rig.has_method("get_camera_mode")) else GameConstants.CameraMode.COCKPIT_1P
	_open = true; _ui_hidden = false; _capturing = false; _toast_timer = 0.0; _hint_timer = 0.0; _sky_flush_frames = 0
	if is_inside_tree() and get_tree() != null: get_tree().paused = true
	if _valid(_bus_ctrl) and _bus_ctrl.has_method("set_photo_mode_active"): _bus_ctrl.call("set_photo_mode_active", true)
	if _valid(_env_lighting) and _env_lighting.has_method("get_current_hour_24"): _hour_24 = fposmod(float(_env_lighting.call("get_current_hour_24")), 24.0)
	if _valid(_world_streamer) and _world_streamer.has_method("get_wetness"): _is_wet = float(_world_streamer.call("get_wetness")) > 0.15
	elif _valid(_env_lighting) and _env_lighting.has_method("is_wet_weather_active"): _is_wet = bool(_env_lighting.call("is_wet_weather_active"))
	_reset_camera_defaults(false); apply_translations(); _sync_sliders_from_state()
	visible = true; _sync_chrome_visibility()
	var vp: Vector2 = get_viewport_rect().size
	if vp.x > 1.0 and vp.y > 1.0:
		_update_layout(vp)
	if get_viewport() != null: get_viewport().gui_release_focus()
	_apply_photo_camera()
	if EventBus != null and EventBus.has_signal("photo_mode_changed"): EventBus.photo_mode_changed.emit(true)
	GameTheme.emit_ui_sfx("ui_click"); call_deferred("_arm_controls", seq)
func close_photo_mode(return_to_pause: bool = true) -> void:
	if not _open and not visible: return
	_arm_seq += 1; _capture_seq += 1; _capturing = false; _sky_flush_frames = 0
	_touches.clear(); _prev_pinch_dist = -1.0
	if _valid(_env_lighting) and _env_lighting.has_method("flush_pending_sky_refresh"): _env_lighting.call("flush_pending_sky_refresh")
	_open = false; _ui_hidden = false; _toast_timer = 0.0; _hint_timer = 0.0; visible = false
	if _valid(_bus_ctrl) and _bus_ctrl.has_method("set_photo_mode_active"): _bus_ctrl.call("set_photo_mode_active", false)
	var rig: Node = _get_camera_rig()
	if rig != null:
		if rig.has_method("set_camera_mode"): rig.call("set_camera_mode", _prev_cam_mode)
		if rig.has_method("sync_immediate"): rig.call("sync_immediate")
	if not return_to_pause and is_inside_tree() and get_tree() != null: get_tree().paused = false
	if EventBus != null and EventBus.has_signal("photo_mode_changed"): EventBus.photo_mode_changed.emit(false)
	photo_mode_closed.emit(return_to_pause)
func set_ui_hidden(hidden: bool) -> void:
	_ui_hidden = hidden
	if hidden: _toast_timer = 0.0
	_hint_timer = 2.5 if hidden else 0.0
	if not _capturing: _sync_chrome_visibility()
func set_orbit_angles(yaw_deg: float, pitch_deg: float, dist_m: float, height_m: float, fov_deg: float) -> void:
	_orbit_yaw_rad = wrapf(deg_to_rad(yaw_deg), -PI, PI)
	_orbit_pitch_rad = clampf(deg_to_rad(pitch_deg), PITCH_RANGE_RAD.x, PITCH_RANGE_RAD.y)
	_distance_m = clampf(dist_m, DIST_RANGE_M.x, DIST_RANGE_M.y)
	_height_m = clampf(height_m, HEIGHT_RANGE_M.x, HEIGHT_RANGE_M.y)
	_fov_deg = clampf(fov_deg, FOV_RANGE_DEG.x, FOV_RANGE_DEG.y)
	_sync_sliders_from_state(); _apply_photo_camera()
func get_camera_state() -> Dictionary:
	var cam: Camera3D = _get_main_camera(); var phys: Node3D = _get_bus_physics()
	return {
		"yaw_deg": rad_to_deg(_orbit_yaw_rad), "pitch_deg": rad_to_deg(_orbit_pitch_rad), "distance_m": _distance_m,
		"height_m": _height_m, "fov_deg": _fov_deg, "hour_24": _hour_24, "is_wet": _is_wet, "ui_hidden": _ui_hidden,
		"is_open": _open, "camera_pos": cam.global_position if cam != null else Vector3.ZERO, "bus_pos": phys.global_position if phys != null else Vector3.ZERO,
	}
func show_toast(msg: String, duration_sec: float = 2.4) -> void:
	var tp: PanelContainer = _ui.get("toast", null) as PanelContainer; var tl: Label = _ui.get("toast_lbl", null) as Label
	if tp == null or tl == null or msg.is_empty(): return
	tl.text = msg; _toast_timer = maxf(duration_sec, 0.6); tp.modulate = Color.WHITE
	tp.visible = (not _capturing and not _ui_hidden); _update_layout(get_viewport_rect().size)
func _process(delta: float) -> void:
	if not _open or not visible: return
	var dt: float = clampf(delta, 0.0001, 0.05)
	if _sky_flush_frames > 0:
		_sky_flush_frames -= 1
		if _sky_flush_frames == 0 and _valid(_env_lighting) and _env_lighting.has_method("flush_pending_sky_refresh"):
			_env_lighting.call("flush_pending_sky_refresh")
	if _valid(_bus_ctrl) and _bus_ctrl.has_method("step_photo_mode_animation"): _bus_ctrl.call("step_photo_mode_animation", dt)
	var tp: PanelContainer = _ui.get("toast", null) as PanelContainer
	if _toast_timer > 0.0 and tp != null:
		_toast_timer = maxf(_toast_timer - dt, 0.0)
		if _toast_timer <= 0.0: tp.visible = false
		elif not _capturing and not _ui_hidden: tp.modulate.a = clampf(_toast_timer / 0.45, 0.0, 1.0)
	var hp: PanelContainer = _ui.get("hint", null) as PanelContainer
	if _ui_hidden and _hint_timer > 0.0 and hp != null:
		_hint_timer = maxf(_hint_timer - dt, 0.0)
		if _hint_timer <= 0.0: hp.visible = false
		elif not _capturing: hp.modulate.a = clampf(_hint_timer / 0.85, 0.0, 1.0) * 0.85

# --- 360-Deg Anti-Clip Orbit Camera (Zero SubViewports -> +0 MB VRAM) ---
func _apply_photo_camera() -> void:
	var cam: Camera3D = _get_main_camera(); var phys: Node3D = _get_bus_physics()
	if cam == null or phys == null: return
	var bus_xf: Transform3D = phys.global_transform; var bus_pos: Vector3 = bus_xf.origin
	var fwd: Vector3 = Vector3(-bus_xf.basis.z.x, 0.0, -bus_xf.basis.z.z)
	fwd = fwd.normalized() if fwd.length_squared() >= 0.0001 else Vector3.FORWARD
	var right: Vector3 = Vector3(-fwd.z, 0.0, fwd.x)
	var cp: float = cos(_orbit_pitch_rad); var sp: float = sin(_orbit_pitch_rad)
	var ev: Vector3 = Vector3(cp * sin(_orbit_yaw_rad) / HULL_ELLIPSOID.x, sp / HULL_ELLIPSOID.y, cp * cos(_orbit_yaw_rad) / HULL_ELLIPSOID.z)
	var r_min: float = HULL_ELLIPSOID.z if ev.length_squared() <= 0.000001 else (1.0 / ev.length())
	var eff_d: float = clampf(maxf(_distance_m, r_min), r_min, DIST_RANGE_M.y)
	var desired: Vector3 = bus_pos + (fwd * cos(_orbit_yaw_rad) + right * sin(_orbit_yaw_rad)) * (cp * eff_d) + Vector3(0.0, _height_m + sp * eff_d, 0.0)
	var floor_y: float = bus_pos.y + GROUND_CLEARANCE_M; var min_y: float = floor_y
	var w3d: World3D = phys.get_world_3d()
	if _cam_ray_query != null and w3d != null and w3d.direct_space_state != null:
		_cam_ray_query.from = Vector3(desired.x, desired.y + 4.5, desired.z); _cam_ray_query.to = Vector3(desired.x, desired.y - 14.0, desired.z)
		var hit: Dictionary = w3d.direct_space_state.intersect_ray(_cam_ray_query)
		if not hit.is_empty(): min_y = maxf(min_y, (hit["position"] as Vector3).y + GROUND_CLEARANCE_M)
	var safe_pos: Vector3 = Vector3(desired.x, maxf(desired.y, min_y), desired.z)
	var loc: Vector3 = bus_xf.affine_inverse() * safe_pos
	if absf(loc.x) < 1.55 and loc.y > -0.10 and loc.y < 3.85 and loc.z > -6.35 and loc.z < 6.45:
		if Vector2(loc.x, loc.z).length_squared() < 0.01: loc.y = 4.05
		else:
			var push: float = minf(1.65 / maxf(absf(loc.x), 0.001), 6.55 / maxf(absf(loc.z), 0.001))
			loc.x *= push; loc.z *= push
		safe_pos = bus_xf * loc; safe_pos.y = maxf(safe_pos.y, floor_y)
	var target: Vector3 = bus_pos + Vector3(0.0, clampf(1.55 + (_height_m - float(CAM_DEFAULTS["height"])) * 0.25, 1.15, 2.55), 0.0)
	cam.near = 0.15; cam.fov = _fov_deg; cam.current = true; cam.global_position = safe_pos
	var diff: Vector3 = target - safe_pos
	if diff.length_squared() >= 0.0001:
		var dn: Vector3 = diff.normalized(); var up_v: Vector3 = Vector3.UP
		if absf(dn.dot(up_v)) > 0.995: up_v = Vector3.FORWARD if absf(dn.dot(Vector3.FORWARD)) < 0.95 else Vector3.RIGHT
		cam.look_at(target, up_v)
func _reset_camera_defaults(apply_now: bool = true) -> void:
	_orbit_yaw_rad = deg_to_rad(float(CAM_DEFAULTS["yaw"])); _orbit_pitch_rad = deg_to_rad(float(CAM_DEFAULTS["pitch"]))
	_distance_m = float(CAM_DEFAULTS["dist"]); _height_m = float(CAM_DEFAULTS["height"]); _fov_deg = float(CAM_DEFAULTS["fov"])
	_sync_sliders_from_state()
	if apply_now: _apply_photo_camera()

# --- Touch Drag, 2-Finger Pinch & DEVICE_ID_EMULATION-Guarded Mouse Orbit ---
func _on_drag_area_gui_input(event: InputEvent) -> void:
	if not _open or _capturing: return
	if event is InputEventScreenTouch:
		var st: InputEventScreenTouch = event as InputEventScreenTouch
		_handle_pointer_button(st.index, st.position, st.pressed); return
	if event is InputEventScreenDrag:
		var sd: InputEventScreenDrag = event as InputEventScreenDrag
		_handle_pointer_move(sd.index, sd.position, sd.relative); return
	if event.device == InputEvent.DEVICE_ID_EMULATION: return
	if event is InputEventMouseButton:
		var mb: InputEventMouseButton = event as InputEventMouseButton
		if mb.pressed and (mb.button_index == MOUSE_BUTTON_WHEEL_UP or mb.button_index == MOUSE_BUTTON_WHEEL_DOWN):
			_distance_m = clampf(_distance_m + (-0.90 if mb.button_index == MOUSE_BUTTON_WHEEL_UP else 0.90), DIST_RANGE_M.x, DIST_RANGE_M.y)
			_sync_sliders_from_state(); _apply_photo_camera()
		elif mb.button_index == MOUSE_BUTTON_LEFT: _handle_pointer_button(MOUSE_POINTER_ID, mb.position, mb.pressed)
	elif event is InputEventMouseMotion and _touches.has(MOUSE_POINTER_ID):
		var mm: InputEventMouseMotion = event as InputEventMouseMotion
		_handle_pointer_move(MOUSE_POINTER_ID, mm.position, mm.relative)
func _handle_pointer_button(pid: int, pos: Vector2, pressed: bool) -> void:
	if pressed:
		_touches[pid] = {"pos": pos, "dist": 0.0}
		if _touches.size() >= 2: _prev_pinch_dist = _calc_pinch_dist()
	else:
		var tap: bool = (_touches.size() == 1 and _prev_pinch_dist < 0.0 and float((_touches.get(pid, {}) as Dictionary).get("dist", 99.0)) < 12.0)
		_touches.erase(pid)
		if _touches.size() < 2: _prev_pinch_dist = -1.0
		if tap and _ui_hidden: set_ui_hidden(false); GameTheme.emit_ui_sfx("ui_click")
func _handle_pointer_move(pid: int, pos: Vector2, rel: Vector2) -> void:
	if not _touches.has(pid): _touches[pid] = {"pos": pos, "dist": 0.0}
	var td: Dictionary = _touches[pid] as Dictionary
	td["pos"] = pos; td["dist"] = float(td.get("dist", 0.0)) + rel.length()
	if _touches.size() >= 2:
		var cur_d: float = _calc_pinch_dist()
		if _prev_pinch_dist > 0.0 and cur_d > 0.0:
			_distance_m = clampf(_distance_m + (_prev_pinch_dist - cur_d) * 0.035, DIST_RANGE_M.x, DIST_RANGE_M.y)
			_sync_sliders_from_state(); _apply_photo_camera()
		_prev_pinch_dist = cur_d
	else:
		_orbit_yaw_rad = wrapf(_orbit_yaw_rad + rel.x * 0.0055, -PI, PI)
		_orbit_pitch_rad = clampf(_orbit_pitch_rad + rel.y * 0.0055, PITCH_RANGE_RAD.x, PITCH_RANGE_RAD.y)
		_apply_photo_camera()
func _calc_pinch_dist() -> float:
	var ks: Array = _touches.keys()
	return -1.0 if ks.size() < 2 else ((_touches[ks[0]] as Dictionary).get("pos", Vector2.ZERO) as Vector2).distance_to((_touches[ks[1]] as Dictionary).get("pos", Vector2.ZERO) as Vector2)

# --- Real PNG Screenshot Capture (user://screenshots/) ---
func save_photo(override_path: String = "") -> String:
	if _capturing: return ""
	var user_path: String = _resolve_screenshot_path(override_path)
	if user_path.is_empty(): show_toast(_loc("photo_save_fail"), 2.4); photo_saved.emit("", false); return ""
	_capturing = true; _capture_seq += 1; _sky_flush_frames = 0
	var seq: int = _capture_seq
	for k: String in ["top_bar", "dock", "toast", "hint"]:
		var p: PanelContainer = _ui.get(k, null) as PanelContainer
		if p != null: p.visible = false
	if is_inside_tree() and DisplayServer.get_name() != "headless": await RenderingServer.frame_post_draw
	if not is_inside_tree() or seq != _capture_seq: _capturing = false; return ""
	if _valid(_env_lighting) and _env_lighting.has_method("flush_pending_sky_refresh"): _env_lighting.call("flush_pending_sky_refresh")
	var ok: bool = _write_viewport_png(user_path)
	_capturing = false; _sync_chrome_visibility(); _emit_capture_feedback(user_path, ok)
	return user_path if ok else ""
func capture_photo_sync(target_path: String = "") -> bool:
	var user_path: String = _resolve_screenshot_path(target_path)
	if user_path.is_empty(): show_toast(_loc("photo_save_fail"), 2.4); photo_saved.emit("", false); return false
	var ok: bool = _write_viewport_png(user_path)
	_emit_capture_feedback(user_path, ok); return ok
func _resolve_screenshot_path(override_path: String) -> String:
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(GameConstants.SCREENSHOTS_USER_DIR))
	var clean: String = override_path.strip_edges()
	if not clean.is_empty():
		if not clean.begins_with("user://") or clean.contains("..") or clean.contains("\\"): return ""
		if not clean.get_base_dir().is_empty(): DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(clean.get_base_dir()))
		return clean
	var dt: Dictionary = Time.get_datetime_dict_from_system()
	var base: String = "bsvn_photo_%04d%02d%02d_%02d%02d%02d" % [int(dt.get("year", 2026)), int(dt.get("month", 1)), int(dt.get("day", 1)), int(dt.get("hour", 0)), int(dt.get("minute", 0)), int(dt.get("second", 0))]
	var cand: String = "%s/%s.png" % [GameConstants.SCREENSHOTS_USER_DIR, base]
	var idx: int = 1
	while FileAccess.file_exists(cand) and idx < 100:
		cand = "%s/%s_%d.png" % [GameConstants.SCREENSHOTS_USER_DIR, base, idx]; idx += 1
	return cand
func _write_viewport_png(user_path: String) -> bool:
	var vp: Viewport = get_viewport() if (is_inside_tree() and DisplayServer.get_name() != "headless") else null
	if vp == null or vp.get_texture() == null: return false
	var img: Image = vp.get_texture().get_image()
	return img != null and not img.is_empty() and img.save_png(ProjectSettings.globalize_path(user_path)) == OK
func _emit_capture_feedback(user_path: String, ok: bool) -> void:
	GameTheme.emit_ui_sfx("ui_confirm" if ok else "ui_back")
	var msg: String = (Localization.tf("photo_saved_fmt", [user_path.get_file()]) if Localization != null else user_path.get_file()) if ok else _loc("photo_save_fail")
	show_toast(msg, 2.8 if ok else 2.4); photo_saved.emit(user_path, ok)

# --- UI Construction, Styling, Safe-Area Layout & Translations ---
func _init_styles() -> void:
	var sl_hl: StyleBoxFlat = GameTheme.make_slider_fill(); sl_hl.bg_color = GameTheme.COL_AMBER_BRIGHT
	_styles = {
		"bar": GameTheme.make_skin_panel("glass_card", 14.0, 6.0), "dock": GameTheme.make_skin_panel("glass_card", 14.0, 8.0),
		"pill": GameTheme.make_skin_panel("glass_card", 16.0, 6.0), "steel_prs": GameTheme.make_skin_button("steel_pressed", 10.0, 6.0),
		"sl_track": GameTheme.make_slider_track(), "sl_fill": GameTheme.make_slider_fill(), "sl_hl": sl_hl,
	}
	for k: String in ["steel", "amber", "emerald", "crimson"]:
		var px: float = 14.0 if k == "emerald" else (12.0 if k == "crimson" else 10.0)
		_styles[k] = GameTheme.make_skin_button(k, px, 6.0); _styles[k + "_hl"] = GameTheme.make_skin_button(k + "_hover", px, 6.0)
	_tex_grabber = GameTheme.get_skin_texture("skin_toggle_knob.png")
func _build_ui() -> void:
	_drag_area = Control.new(); _drag_area.name = "PhotoDragArea"
	_drag_area.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT); _drag_area.mouse_filter = Control.MOUSE_FILTER_STOP
	_drag_area.gui_input.connect(_on_drag_area_gui_input); add_child(_drag_area)
	var top_bar: PanelContainer = _add_panel("PhotoTopBar", "bar", 0.90); _ui["top_bar"] = top_bar
	var top_hb: HBoxContainer = HBoxContainer.new(); top_hb.add_theme_constant_override("separation", 10); top_bar.add_child(top_hb)
	_ui["title"] = _make_lbl(18, GameTheme.COL_TEXT_AMBER, true); top_hb.add_child(_ui["title"] as Label)
	var dh: Label = _make_lbl(12, GameTheme.COL_TEXT_MUTED, false); dh.size_flags_horizontal = Control.SIZE_EXPAND_FILL; dh.clip_text = true
	_ui["drag_hint"] = dh; top_hb.add_child(dh)
	for sp: Array in [["btn_hide", "steel", 118.0, "eye_slash", "hide"], ["btn_reset", "steel", 112.0, "camera", "reset"], ["btn_exit", "crimson", 96.0, "exit_x", "exit"]]:
		var b: Button = _make_btn(sp[1], sp[2], 44.0, 14, true, sp[3], _on_action.bind(sp[4])); _ui[sp[0]] = b; top_hb.add_child(b)
	var dock: PanelContainer = _add_panel("PhotoBottomDock", "dock", 0.91); _ui["dock"] = dock
	var dvb: VBoxContainer = VBoxContainer.new(); dvb.add_theme_constant_override("separation", 8); dock.add_child(dvb)
	var sl_row: HBoxContainer = HBoxContainer.new(); sl_row.add_theme_constant_override("separation", 12); dvb.add_child(sl_row)
	for s: Array in [["dist", DIST_RANGE_M.x, DIST_RANGE_M.y, 0.1], ["height", HEIGHT_RANGE_M.x, HEIGHT_RANGE_M.y, 0.05], ["fov", FOV_RANGE_DEG.x, FOV_RANGE_DEG.y, 1.0], ["time", 0.0, 24.0, 0.05]]:
		_add_slider_cell(sl_row, s[0], s[1], s[2], s[3])
	var act_row: HBoxContainer = HBoxContainer.new(); act_row.add_theme_constant_override("separation", 8); dvb.add_child(act_row)
	for bs: Array in [
		["btn_weather", "steel", 112.0, 14, false, "", "weather"], ["btn_lights", "steel", 116.0, 14, false, "headlight", "lights"],
		["btn_cabin", "steel", 116.0, 14, false, "", "cabin"], ["btn_door", "steel", 112.0, 14, false, "door_front", "door"],
		["btn_save", "emerald", 172.0, 15, true, "camera", "save"],
	]:
		var btn: Button = _make_btn(bs[1], bs[2], 46.0, bs[3], bs[4], bs[5], _on_action.bind(bs[6]))
		btn.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		if str(bs[0]) == "btn_save": btn.size_flags_stretch_ratio = 1.25
		_ui[bs[0]] = btn; act_row.add_child(btn)
	for pf: Array in [["PhotoToast", "toast", "toast_lbl", 0.94, GameTheme.COL_TEXT_PRIMARY], ["PhotoRestoreHint", "hint", "hint_lbl", 0.85, GameTheme.COL_TEXT_AMBER]]:
		var p: PanelContainer = _add_panel(pf[0], "pill", pf[3], Control.MOUSE_FILTER_IGNORE); p.visible = false; _ui[pf[1]] = p
		var l: Label = _make_lbl(14, pf[4], false, HORIZONTAL_ALIGNMENT_CENTER); l.clip_text = true; p.add_child(l); _ui[pf[2]] = l
func _add_panel(nm: String, style_k: String, alpha: float, mf: Control.MouseFilter = Control.MOUSE_FILTER_STOP) -> PanelContainer:
	var p: PanelContainer = PanelContainer.new(); p.name = nm; p.mouse_filter = mf; p.self_modulate = Color(1.0, 1.0, 1.0, alpha)
	p.add_theme_stylebox_override("panel", _styles[style_k] as StyleBox); add_child(p); return p
func _add_slider_cell(parent: HBoxContainer, key: String, min_v: float, max_v: float, step_v: float) -> void:
	var vb: VBoxContainer = VBoxContainer.new(); vb.size_flags_horizontal = Control.SIZE_EXPAND_FILL; vb.add_theme_constant_override("separation", 2); parent.add_child(vb)
	var hdr: HBoxContainer = HBoxContainer.new(); vb.add_child(hdr)
	var cap: Label = _make_lbl(12, GameTheme.COL_TEXT_MUTED, false); cap.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	var val: Label = _make_lbl(13, GameTheme.COL_TEXT_AMBER, true, HORIZONTAL_ALIGNMENT_RIGHT); hdr.add_child(cap); hdr.add_child(val)
	var sl: HSlider = HSlider.new(); sl.min_value = min_v; sl.max_value = max_v; sl.step = step_v; sl.custom_minimum_size = Vector2(0.0, 30.0)
	sl.focus_mode = Control.FOCUS_NONE; sl.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	sl.add_theme_stylebox_override("slider", _styles["sl_track"] as StyleBox); sl.add_theme_stylebox_override("grabber_area", _styles["sl_fill"] as StyleBox)
	sl.add_theme_stylebox_override("grabber_area_highlight", _styles["sl_hl"] as StyleBox)
	if _tex_grabber != null: sl.add_theme_icon_override("grabber", _tex_grabber); sl.add_theme_icon_override("grabber_highlight", _tex_grabber)
	sl.value_changed.connect(_on_slider_changed.bind(key)); sl.drag_ended.connect(_on_slider_drag_ended)
	vb.add_child(sl); _ui["cap_" + key] = cap; _ui["val_" + key] = val; _ui["sl_" + key] = sl
func _make_btn(kind: String, mw: float, mh: float, fs: int, disp: bool, icon_nm: String, cb: Callable) -> Button:
	var b: Button = Button.new(); b.custom_minimum_size = Vector2(mw, mh)
	GameTheme.style_button_fonts(b, fs, disp, true, Color.WHITE); _apply_btn_skin(b, kind)
	if not icon_nm.is_empty():
		var at: AtlasTexture = GameTheme.make_icon_atlas_texture(icon_nm)
		if at != null: b.icon = at; b.expand_icon = true; b.add_theme_constant_override("icon_max_width", 20); b.add_theme_constant_override("h_separation", 6)
	b.pressed.connect(cb); return b
func _apply_btn_skin(b: Button, kind: String) -> void:
	if b == null: return
	var sn: StyleBox = _styles.get(kind, _styles["steel"]) as StyleBox; var sh: StyleBox = _styles.get(kind + "_hl", sn) as StyleBox
	var sp: StyleBox = _styles.get("steel_prs" if kind == "steel" else kind + "_hl", sh) as StyleBox
	b.add_theme_stylebox_override("normal", sn); b.add_theme_stylebox_override("hover", sh)
	b.add_theme_stylebox_override("pressed", sp); b.add_theme_stylebox_override("disabled", sn)
func _make_lbl(fs: int, col: Color, disp: bool, h_align: HorizontalAlignment = HORIZONTAL_ALIGNMENT_LEFT) -> Label:
	var l: Label = Label.new(); l.horizontal_alignment = h_align; l.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	GameTheme.style_label(l, fs, col, disp, true); return l
func _update_layout(vp: Vector2) -> void:
	if vp.x <= 1.0 or vp.y <= 1.0: return
	var ml: float = 14.0; var mt: float = 8.0; var mr: float = 14.0; var mb: float = 8.0
	if OS.has_feature("mobile") and DisplayServer.get_name() != "headless":
		var ws: Vector2i = DisplayServer.window_get_size(); var sa: Rect2i = DisplayServer.get_display_safe_area()
		if ws.x > 0 and ws.y > 0 and sa.size.x > 0 and sa.size.y > 0:
			var sx: float = vp.x / float(ws.x); var sy: float = vp.y / float(ws.y)
			ml = maxf(ml, clampf(float(sa.position.x) * sx, 0.0, vp.x * 0.08) + 8.0); mt = maxf(mt, clampf(float(sa.position.y) * sy, 0.0, vp.y * 0.06) + 6.0)
			mr = maxf(mr, clampf(float(ws.x - sa.end.x) * sx, 0.0, vp.x * 0.08) + 8.0); mb = maxf(mb, clampf(float(ws.y - sa.end.y) * sy, 0.0, vp.y * 0.08) + 6.0)
	var usable_w: float = maxf(vp.x - ml - mr, 320.0); var tb: PanelContainer = _ui.get("top_bar", null) as PanelContainer
	if tb != null: tb.position = Vector2(ml, mt); tb.size = Vector2(usable_w, maxf(54.0, tb.get_combined_minimum_size().y))
	var dk: PanelContainer = _ui.get("dock", null) as PanelContainer
	if dk != null:
		var dw: float = minf(usable_w, 1180.0); var dh: float = maxf(130.0, dk.get_combined_minimum_size().y)
		dk.position = Vector2((vp.x - dw) * 0.5, vp.y - dh - mb); dk.size = Vector2(dw, dh)
	var tp: PanelContainer = _ui.get("toast", null) as PanelContainer
	if tp != null:
		var tw: float = minf(520.0, maxf(vp.x - 48.0, 260.0))
		tp.size = Vector2(tw, 42.0); tp.position = Vector2((vp.x - tw) * 0.5, (tb.position.y + tb.size.y if tb != null else 64.0) + 10.0)
	var hp: PanelContainer = _ui.get("hint", null) as PanelContainer
	if hp != null:
		var hw: float = minf(440.0, usable_w)
		hp.size = Vector2(hw, 42.0); hp.position = Vector2((vp.x - hw) * 0.5, vp.y - 42.0 - mb - 10.0)
func apply_translations() -> void:
	for pair: Array in [["title", "photo_title"], ["drag_hint", "photo_drag_hint"], ["hint_lbl", "photo_tap_restore_ui"], ["cap_dist", "photo_zoom"], ["cap_height", "photo_height"], ["cap_fov", "photo_fov"], ["cap_time", "photo_time"], ["btn_hide", "photo_hide_ui"], ["btn_reset", "photo_reset"], ["btn_exit", "photo_exit"], ["btn_save", "photo_save"]]:
		var ctrl: Variant = _ui.get(pair[0], null)
		if ctrl is Label: (ctrl as Label).text = _loc(pair[1])
		elif ctrl is Button: (ctrl as Button).text = _loc(pair[1])
	_sync_toggle_buttons()

# --- Sync, Callbacks & Helpers ---
func _sync_sliders_from_state() -> void:
	_updating_ui = true
	for item: Array in [["dist", _distance_m, "%.1f m" % _distance_m], ["height", _height_m, "%.2f m" % _height_m], ["fov", _fov_deg, "%d°" % int(round(_fov_deg))], ["time", _hour_24, _format_hour(_hour_24)]]:
		var sl: HSlider = _ui.get("sl_" + str(item[0]), null) as HSlider; var vl: Label = _ui.get("val_" + str(item[0]), null) as Label
		if sl != null: sl.set_value_no_signal(float(item[1]))
		if vl != null: vl.text = str(item[2])
	_updating_ui = false
func _sync_toggle_buttons() -> void:
	var hl: bool = _valid(_bus_ctrl) and _bus_ctrl.has_method("is_headlights_on") and bool(_bus_ctrl.call("is_headlights_on"))
	var hb: bool = _valid(_bus_ctrl) and _bus_ctrl.has_method("is_high_beam_on") and bool(_bus_ctrl.call("is_high_beam_on"))
	var cab: int = int(_bus_ctrl.call("get_cabin_light_mode")) if (_valid(_bus_ctrl) and _bus_ctrl.has_method("get_cabin_light_mode")) else 0
	var d_op: bool = _valid(_bus_ctrl) and _bus_ctrl.has_method("is_front_door_open") and bool(_bus_ctrl.call("is_front_door_open"))
	for row: Array in [
		["btn_weather", "photo_weather_wet" if _is_wet else "photo_weather_dry", _is_wet],
		["btn_lights", "photo_lights_high" if hb else ("photo_lights_low" if hl else "photo_lights_off"), hl or hb],
		["btn_cabin", "photo_cabin_2" if cab >= 2 else ("photo_cabin_1" if cab == 1 else "photo_cabin_off"), cab > 0],
		["btn_door", "photo_door_open" if d_op else "photo_door_closed", d_op],
	]:
		var b: Button = _ui.get(row[0], null) as Button
		if b != null: b.text = _loc(row[1]); _apply_btn_skin(b, "amber" if bool(row[2]) else "steel")
func _sync_chrome_visibility() -> void:
	var show_bars: bool = not _ui_hidden and not _capturing
	for k: String in ["top_bar", "dock"]:
		var p: PanelContainer = _ui.get(k, null) as PanelContainer
		if p != null: p.visible = show_bars
	var tp: PanelContainer = _ui.get("toast", null) as PanelContainer
	if tp != null: tp.visible = show_bars and _toast_timer > 0.0
	var hp: PanelContainer = _ui.get("hint", null) as PanelContainer
	if hp != null: hp.visible = _ui_hidden and not _capturing and _hint_timer > 0.0; hp.modulate = Color(1.0, 1.0, 1.0, 0.85)
func _on_slider_changed(val: float, key: String) -> void:
	var vl: Label = _ui.get("val_" + key, null) as Label; var txt: String = ""
	if key == "dist": _distance_m = clampf(val, DIST_RANGE_M.x, DIST_RANGE_M.y); txt = "%.1f m" % _distance_m
	elif key == "height": _height_m = clampf(val, HEIGHT_RANGE_M.x, HEIGHT_RANGE_M.y); txt = "%.2f m" % _height_m
	elif key == "fov": _fov_deg = clampf(val, FOV_RANGE_DEG.x, FOV_RANGE_DEG.y); txt = "%d°" % int(round(_fov_deg))
	elif key == "time":
		_hour_24 = clampf(val, 0.0, 24.0); txt = _format_hour(_hour_24)
		if vl != null: vl.text = txt
		if not _updating_ui and _valid(_env_lighting) and _env_lighting.has_method("set_hour_of_day"):
			_env_lighting.call("set_hour_of_day", fposmod(_hour_24, 24.0), true); _sky_flush_frames = 2
		return
	if vl != null: vl.text = txt
	if not _updating_ui: _apply_photo_camera()
func _on_action(act: String) -> void:
	match act:
		"hide": GameTheme.emit_ui_sfx("ui_click"); set_ui_hidden(true)
		"reset": GameTheme.emit_ui_sfx("ui_toggle"); _reset_camera_defaults(true)
		"exit": GameTheme.emit_ui_sfx("ui_back"); close_photo_mode(true)
		"save": save_photo_async()
		"weather":
			_is_wet = not _is_wet
			if EventBus != null: EventBus.weather_changed.emit("wet_after_rain" if _is_wet else "dry_sunny", 0.85 if _is_wet else 0.0)
			_sky_flush_frames = 2; _sync_toggle_buttons(); GameTheme.emit_ui_sfx("ui_toggle")
		"lights":
			if not _valid(_bus_ctrl): return
			var hl: bool = _bus_ctrl.has_method("is_headlights_on") and bool(_bus_ctrl.call("is_headlights_on"))
			var hb: bool = _bus_ctrl.has_method("is_high_beam_on") and bool(_bus_ctrl.call("is_high_beam_on"))
			if _bus_ctrl.has_method("set_headlights"): _bus_ctrl.call("set_headlights", not (hl and hb))
			if _bus_ctrl.has_method("set_high_beam"): _bus_ctrl.call("set_high_beam", hl and not hb)
			if _bus_ctrl.has_method("step_photo_mode_animation"): _bus_ctrl.call("step_photo_mode_animation", 0.016)
			_sync_toggle_buttons(); GameTheme.emit_ui_sfx("ui_toggle")
		"cabin":
			if _valid(_bus_ctrl) and _bus_ctrl.has_method("cycle_cabin_lights"): _bus_ctrl.call("cycle_cabin_lights")
			_sync_toggle_buttons(); GameTheme.emit_ui_sfx("ui_toggle")
		"door":
			if not _valid(_bus_ctrl) or not _bus_ctrl.has_method("toggle_front_door"): return
			if not bool(_bus_ctrl.call("toggle_front_door")): show_toast(_loc("photo_door_locked_moving"), 2.4); GameTheme.emit_ui_sfx("ui_back"); return
			_sync_toggle_buttons(); GameTheme.emit_ui_sfx("ui_toggle")
func _set_controls_mouse_filter(mode: Control.MouseFilter) -> void:
	for v: Variant in _ui.values():
		if (v is Button or v is HSlider) and _valid(v as Node): (v as Control).mouse_filter = mode
func _arm_controls(seq: int) -> void:
	if seq == _arm_seq and _open and visible: _set_controls_mouse_filter(Control.MOUSE_FILTER_STOP)
func _ensure_ray_query() -> void:
	if _cam_ray_query == null:
		_cam_ray_query = PhysicsRayQueryParameters3D.new(); _cam_ray_query.collision_mask = GameConstants.LAYER_ROAD_TERRAIN
		_cam_ray_query.collide_with_areas = false; _cam_ray_query.collide_with_bodies = true
	var phys: Node3D = _get_bus_physics()
	if phys is CollisionObject3D and (phys as CollisionObject3D).get_rid().is_valid(): _cam_ray_query.exclude = [(phys as CollisionObject3D).get_rid()]
func _valid(n: Node) -> bool: return n != null and is_instance_valid(n)
func _get_camera_rig() -> Node: return (_bus_ctrl.call("get_camera_rig") as Node) if (_valid(_bus_ctrl) and _bus_ctrl.has_method("get_camera_rig")) else null
func _get_main_camera() -> Camera3D:
	var rig: Node = _get_camera_rig()
	return (rig.call("get_active_camera") as Camera3D) if (rig != null and rig.has_method("get_active_camera")) else null
func _get_bus_physics() -> Node3D: return (_bus_ctrl.call("get_physics") as Node3D) if (_valid(_bus_ctrl) and _bus_ctrl.has_method("get_physics")) else null
func _on_resized() -> void: _update_layout(get_viewport_rect().size)
func _on_language_changed(_lang: String) -> void: apply_translations()
func _on_slider_drag_ended(_changed: bool) -> void: GameTheme.emit_ui_sfx("ui_click")
func _format_hour(h: float) -> String:
	var tm: int = int(round(clampf(h, 0.0, 24.0) * 60.0))
	return "24:00" if tm >= 1440 else ("%02d:%02d" % [tm / 60, tm % 60])
func _loc(key: String) -> String: return Localization.t(key) if Localization != null else key
