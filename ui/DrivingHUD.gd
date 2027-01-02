class_name DrivingHUD
extends Control

# Commercial BUSSID x ToE3 Mobile Driving HUD Thin Facade (v0.1.18)
# Coordinates 7 RefCounted submodules under ui/hud/ with 9-slice sculpted frosted glass,
# Banana-3 steering wheel & brushed-aluminum pedals, 40-slot Retina HD icon atlas (<= 24 HUD DC),
# live ProfileState.hud_scale (0.80..1.30), 0.00% Left Mirror & 0/8 1P 3D switch overlap,
# guarded mobile safe-area margins, and DEVICE_ID_EMULATION suppression.

const _BatcherScript := preload("res://ui/hud/HudSdfBatcher.gd")
const _LayoutScript := preload("res://ui/hud/HudLayout.gd")
const _TopClusterScript := preload("res://ui/hud/HudTopCluster.gd")
const _MiniMapScript := preload("res://ui/hud/HudMiniMap2D.gd")
const _SteeringScript := preload("res://ui/hud/HudSteeringControls.gd")
const _PedalsScript := preload("res://ui/hud/HudPedalsGearbox.gd")
const _ActionsScript := preload("res://ui/hud/HudActionClusters.gd")
const _SeatPanelScript := preload("res://ui/hud/HudSeatMirrorPanel.gd")
const _ReverseCamScript := preload("res://ui/hud/HudReverseCamOverlay.gd")
const _SpeedSignScript := preload("res://ui/hud/HudSpeedSignOdometer.gd")
const _OnboardingScript := preload("res://ui/hud/HudOnboardingHints.gd")
const _FieldPillScript := preload("res://ui/hud/HudFieldInteractPill.gd")

var _bus: Node = null
var _bus_phys: Node3D = null
var _world_streamer: Node = null
var _env_lighting: Node = null

var _font_display: Font = null
var _font_body: Font = null
var _dyn_canvas: Control = null
var _seat_panel: Control = null
var _onboarding: Control = null
var _field_pill: Control = null
var _hud_hidden_for_modal: bool = false
var _blink_time: float = 0.0
var _was_paused: bool = false

# Synchronized test-inspected members (tests/audit/test_wave4_v0116_ui_overhaul.gd)
var _hud_clean_mode: bool = false
var _minimap_route_pts: PackedVector2Array = PackedVector2Array()
var _tex_steering_wheel: Texture2D = null
var _tex_pedal_brake: Texture2D = null
var _tex_pedal_gas: Texture2D = null

var _batcher: _BatcherScript = _BatcherScript.new()
var _layout: _LayoutScript = _LayoutScript.new()
var _top: _TopClusterScript = _TopClusterScript.new()
var _minimap: _MiniMapScript = _MiniMapScript.new()
var _steering: _SteeringScript = _SteeringScript.new()
var _pedals: _PedalsScript = _PedalsScript.new()
var _actions: _ActionsScript = _ActionsScript.new()
var _reverse_cam: _ReverseCamScript = _ReverseCamScript.new()
var _speed_sign: _SpeedSignScript = _SpeedSignScript.new()
var _last_rev_gear: bool = false
var _last_show_fps: bool = false
var _world_origin_offset: Vector3 = Vector3.ZERO

func _ready() -> void:
	process_mode = Node.PROCESS_MODE_PAUSABLE
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	_font_display = GameTheme.get_font_display_bold(); _font_body = GameTheme.get_font_body_semibold()
	_steering.load_texture(); _tex_steering_wheel = _steering.tex_steering_wheel
	_pedals.load_textures(); _tex_pedal_brake = _pedals.tex_pedal_brake; _tex_pedal_gas = _pedals.tex_pedal_gas
	_batcher.build_atlas(); _minimap.load_route_once(); _minimap_route_pts = _minimap.route_pts
	_speed_sign.load_route_limits(_minimap.loaded_route_id)
	_actions.setup(self, _layout, _top, _minimap, _steering, _pedals, _speed_sign)
	_dyn_canvas = Control.new(); _dyn_canvas.name = "DynamicOverlay"
	_dyn_canvas.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT); _dyn_canvas.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_dyn_canvas.draw.connect(_draw_dynamic_overlay); add_child(_dyn_canvas)
	_top.build_pip_mirror_panel(self); _reverse_cam.build(self)
	_seat_panel = _SeatPanelScript.new() as Control; _seat_panel.name = "HudSeatMirrorPanel"
	_seat_panel.connect("panel_visibility_changed", _on_seat_panel_visibility_changed); add_child(_seat_panel)
	_onboarding = _OnboardingScript.new() as Control; _onboarding.name = "HudOnboardingHints"; add_child(_onboarding)
	_field_pill = _FieldPillScript.new() as Control; _field_pill.name = "HudFieldInteractPill"; add_child(_field_pill)
	_wire_signals(true); resized.connect(_update_layout); _sync_from_profile()
	_top.sync_clock_from_environment(_env_lighting); _minimap.refresh_zone_label(); _update_layout()
	if _world_origin_offset != Vector3.ZERO: set_world_origin_offset(_world_origin_offset)

func _exit_tree() -> void:
	_wire_signals(false); _clear_active_touches()
	if resized.is_connected(_update_layout): resized.disconnect(_update_layout)
	if _dyn_canvas != null and is_instance_valid(_dyn_canvas) and _dyn_canvas.draw.is_connected(_draw_dynamic_overlay):
		_dyn_canvas.draw.disconnect(_draw_dynamic_overlay)
	if _seat_panel != null and is_instance_valid(_seat_panel):
		if _seat_panel.is_connected("panel_visibility_changed", _on_seat_panel_visibility_changed):
			_seat_panel.disconnect("panel_visibility_changed", _on_seat_panel_visibility_changed)
		_seat_panel.call("cleanup")
	if _onboarding != null and is_instance_valid(_onboarding): _onboarding.call("cleanup")
	if _field_pill != null and is_instance_valid(_field_pill): _field_pill.call("cleanup")
	for mod: RefCounted in [_actions, _top, _batcher, _layout, _minimap, _steering, _pedals, _reverse_cam, _speed_sign]:
		if mod != null: mod.call("cleanup")
	_actions = null; _top = null; _batcher = null; _layout = null; _minimap = null; _steering = null; _pedals = null; _reverse_cam = null; _speed_sign = null
	_dyn_canvas = null; _seat_panel = null; _onboarding = null; _field_pill = null; _tex_steering_wheel = null; _tex_pedal_brake = null; _tex_pedal_gas = null
	_font_display = null; _font_body = null; _bus = null; _bus_phys = null; _world_streamer = null; _env_lighting = null; _minimap_route_pts.clear(); _world_origin_offset = Vector3.ZERO

func bind_bus(bus_ctrl: Node) -> void:
	_bus = bus_ctrl; _bus_phys = null; _sync_from_profile()
	if _bus != null and is_instance_valid(_bus):
		if _bus.has_method("get_physics"):
			var phys: Variant = _bus.call("get_physics")
			if phys is Node3D and is_instance_valid(phys): _bus_phys = phys as Node3D
		if _bus.has_method("get_telemetry_snapshot"):
			var snap: Variant = _bus.call("get_telemetry_snapshot")
			if snap is Dictionary: _on_bus_telemetry_updated(snap as Dictionary)
		elif _bus_phys != null and _bus_phys.has_method("get_telemetry_snapshot"):
			var psnap: Variant = _bus_phys.call("get_telemetry_snapshot")
			if psnap is Dictionary: _on_bus_telemetry_updated(psnap as Dictionary)
	_refresh_pip_mirror(); _update_layout(); _mark_both_dirty()

func bind_context(bus_ctrl: Node, world_streamer: Node = null, env_lighting: Node = null, route_id: String = "") -> void:
	_world_streamer = world_streamer; _env_lighting = env_lighting
	if not route_id.strip_edges().is_empty(): _minimap.load_route_for_id(route_id)
	else: _minimap.load_route_once()
	_minimap_route_pts = _minimap.route_pts
	if _speed_sign != null:
		_speed_sign.load_route_limits(route_id); _top.speed_limit_kmh = _speed_sign.speed_limit_kmh
	_top.sync_clock_from_environment(_env_lighting)
	if _world_origin_offset != Vector3.ZERO: set_world_origin_offset(_world_origin_offset)
	bind_bus(bus_ctrl)

func set_world_origin_offset(offset: Vector3) -> void:
	var safe: Vector3 = offset if offset.is_finite() else Vector3.ZERO
	var changed: bool = not safe.is_equal_approx(_world_origin_offset)
	_world_origin_offset = safe
	if _minimap != null: _minimap.set_world_origin_offset(safe)
	var fm: Node = get_node_or_null("HudFullRouteMap")
	if fm == null and get_parent() != null: fm = get_parent().get_node_or_null("HudFullRouteMap")
	if fm != null and is_instance_valid(fm) and fm.has_method("set_world_origin_offset"): fm.call("set_world_origin_offset", safe)
	if changed and visible: _mark_dynamic_dirty()
func get_world_origin_offset() -> Vector3: return _world_origin_offset

func set_hud_visible_for_modal(is_visible: bool) -> void:
	_hud_hidden_for_modal = not is_visible; visible = is_visible
	if not is_visible:
		close_seat_mirror_panel(); _clear_active_touches()
		if _bus != null and is_instance_valid(_bus) and _bus.has_method("set_control_inputs"): _bus.call("set_control_inputs", 0.0, 0.0, 0.0)
	_sync_field_pill_visibility(); _refresh_pip_mirror()
	if is_visible: _mark_both_dirty()

func update_route_progress(info: Dictionary) -> void:
	_minimap.update_route_progress(info)
	if _speed_sign != null and not info.is_empty():
		var raw_lim: float = float(info.get("speed_limit_kmh", 0.0))
		var edge_lim: float = raw_lim if (raw_lim > 0.0 and (bool(info.get("is_on_side_road", true)) or not _speed_sign.has_zone_limit(_minimap.zone_id))) else 0.0
		_speed_sign.set_active_edge_speed_limit_kmh(edge_lim, _minimap.zone_id)
		_top.speed_limit_kmh = _speed_sign.speed_limit_kmh
	if visible: _check_and_queue_dirty_layers()
func show_toast(msg: String, duration: float = 1.8) -> void:
	_top.show_toast(msg, duration); _mark_dynamic_dirty()
func get_hud_layout_rects() -> Dictionary: return _layout.get_layout_rects_dict() if _layout != null else {}
func is_more_drawer_open() -> bool: return _actions != null and _actions.right_drawer_expanded
func toggle_more_drawer() -> void:
	if _actions != null: _actions.right_drawer_expanded = not _actions.right_drawer_expanded; _update_layout()
func is_seat_mirror_panel_open() -> bool: return _seat_panel != null and is_instance_valid(_seat_panel) and bool(_seat_panel.call("is_panel_open"))
func is_point_in_seat_mirror_panel(pos: Vector2) -> bool: return _seat_panel != null and is_instance_valid(_seat_panel) and bool(_seat_panel.call("is_point_inside", pos))
func open_seat_mirror_panel() -> void:
	if _seat_panel == null or not is_instance_valid(_seat_panel): return
	if _actions != null and _actions.right_drawer_expanded: _actions.right_drawer_expanded = false
	_seat_panel.call("open_panel", _get_camera_rig()); _update_layout()
func close_seat_mirror_panel() -> void:
	if _seat_panel != null and is_instance_valid(_seat_panel): _seat_panel.call("close_panel")
func toggle_seat_mirror_panel() -> void:
	if is_seat_mirror_panel_open(): close_seat_mirror_panel()
	else: open_seat_mirror_panel()

func get_onboarding_hints() -> Control: return _onboarding
func is_point_in_onboarding_hint(pos: Vector2) -> bool: return _onboarding != null and is_instance_valid(_onboarding) and bool(_onboarding.call("is_point_inside", pos))
func get_field_interact_pill() -> Control: return _field_pill
func is_point_in_field_interact_pill(pos: Vector2) -> bool: return _field_pill != null and is_instance_valid(_field_pill) and bool(_field_pill.call("is_point_inside", pos))
func _sync_field_pill_visibility() -> void:
	if _field_pill == null or not is_instance_valid(_field_pill): return
	_field_pill.call("set_reverse_suppressed", _top != null and _top.gear_label == "R")
	_field_pill.call("set_suppressed", _hud_hidden_for_modal or _hud_clean_mode or not visible)
func _is_press_in_field_pill(event: InputEvent) -> bool:
	if _field_pill == null or not is_instance_valid(_field_pill): return false
	if event is InputEventScreenTouch and (event as InputEventScreenTouch).pressed: return bool(_field_pill.call("is_point_inside", (event as InputEventScreenTouch).position))
	if GameConstants.allow_dev_desktop_input() and event is InputEventMouseButton:
		var mev: InputEventMouseButton = event as InputEventMouseButton
		if mev.device != InputEvent.DEVICE_ID_EMULATION and mev.button_index == MOUSE_BUTTON_LEFT and mev.pressed: return bool(_field_pill.call("is_point_inside", mev.position))
	return false
func notify_gas_while_immobile() -> void:
	if _onboarding != null and is_instance_valid(_onboarding): _onboarding.call("notify_gas_while_immobile", _top, self)
func notify_view_recentered() -> void:
	if _onboarding != null and is_instance_valid(_onboarding): _onboarding.call("notify_view_recentered")
func set_trip_distance_m(dist_m: float) -> void:
	if _speed_sign != null: _speed_sign.set_trip_distance_m(dist_m)
	if _top != null: _top.trip_distance_m = maxf(dist_m, 0.0)
func reset_trip_hud() -> void:
	if _speed_sign != null: _speed_sign.set_trip_distance_m(0.0); _speed_sign.reset_trip_alerts()
	if _top != null: _top.trip_distance_m = 0.0; _top.is_overspeed = false
	_mark_both_dirty()
func get_speed_sign_state() -> Dictionary:
	return {"limit_kmh": _speed_sign.speed_limit_kmh, "display_limit": _speed_sign.get_display_limit(), "is_overspeed": _speed_sign.is_overspeed, "low_fuel": _speed_sign.low_fuel_active, "heavy_damage": _speed_sign.heavy_damage_active, "trip_distance_m": _speed_sign.trip_distance_m, "trip_text": _speed_sign.format_trip_text()} if _speed_sign != null else {}

func _is_left_stack_visible() -> bool: return (not _hud_clean_mode) or (_actions != null and _actions.clean_expand_left)
func _is_right_stack_visible() -> bool: return (not _hud_clean_mode) or (_actions != null and _actions.clean_expand_right)

func _on_btn_toggle_clean_hud() -> void:
	_hud_clean_mode = not _hud_clean_mode
	if _actions != null: _actions.clean_expand_left = false; _actions.clean_expand_right = false
	if ProfileState != null: ProfileState.hud_clean_mode = _hud_clean_mode; ProfileState.save_profile()
	if EventBus != null: EventBus.settings_changed.emit()
	var toast_key: String = "hud_clean_on" if _hud_clean_mode else "hud_clean_off"
	var msg: String = Localization.t(toast_key) if Localization != null else "Clean HUD"
	show_toast(msg if msg != toast_key else "Clean HUD", 1.6); _update_layout()

func _get_camera_rig() -> Node:
	if _bus != null and is_instance_valid(_bus) and _bus.has_method("get_camera_rig"):
		var rig: Variant = _bus.call("get_camera_rig")
		if rig is Node and is_instance_valid(rig): return rig as Node
	return null

func _refresh_pip_mirror() -> void:
	var rig: Node = _get_camera_rig()
	_last_rev_gear = (_top != null and _top.gear_label == "R")
	if _top != null: _top.refresh_pip_mirror(visible, _hud_hidden_for_modal, rig, _last_rev_gear)
	if _reverse_cam != null and _top != null:
		_reverse_cam.refresh(visible, _hud_hidden_for_modal, _last_rev_gear, rig)
	_sync_field_pill_visibility()

func _update_layout() -> void:
	if _layout == null or _top == null or _actions == null: return
	var vp: Vector2 = get_viewport_rect().size
	if vp.x <= 1.0 or vp.y <= 1.0: return
	var is_rev: bool = (_top.gear_label == "R")
	_last_show_fps = (ProfileState != null and ProfileState.show_fps_counter)
	_layout.update_layout(vp, _top.is_cockpit_1p, _hud_clean_mode, _actions.clean_expand_left, _actions.horn_row_expanded, _actions.right_drawer_expanded, _actions.selected_horn_idx, _top.is_tipped, _top.needs_emergency_rescue(), _top.engine_state != GameConstants.EngineState.RUNNING, _top.cruise_active, is_rev)
	_top.sync_pip_rect(_layout.rect_pip_mirror)
	if _reverse_cam != null: _reverse_cam.update_layout(_layout.rect_reverse_cam)
	if _seat_panel != null and is_instance_valid(_seat_panel): _seat_panel.call("update_panel_layout", vp)
	if _onboarding != null and is_instance_valid(_onboarding): _onboarding.call("update_hint_layout", vp, _layout)
	if _field_pill != null and is_instance_valid(_field_pill): _field_pill.call("set_reverse_suppressed", is_rev); _field_pill.call("update_pill_layout", vp, _layout)
	_sync_field_pill_visibility()
	_refresh_pip_mirror()
	_mark_both_dirty()

func _sync_from_profile() -> void:
	if ProfileState != null:
		_top.gearbox_mode = ProfileState.gearbox_mode; _hud_clean_mode = ProfileState.hud_clean_mode
		_top.fuel_liters = clampf(ProfileState.get_bus_fuel_ratio(), 0.0, 1.0) * _top.max_fuel_liters
	_actions.sync_from_profile(); _refresh_pip_mirror(); _update_layout()
func _clear_active_touches() -> void:
	if _actions != null: _actions.clear_touches(_bus, _get_camera_rig())
	if _steering != null: _steering.clear_inputs()
	if _pedals != null: _pedals.clear_inputs()
func _mark_static_dirty() -> void:
	if _layout != null: _layout.static_dirty = true
	if is_inside_tree(): queue_redraw()
func _mark_dynamic_dirty() -> void:
	if _layout != null: _layout.dynamic_dirty = true
	if _dyn_canvas != null and is_instance_valid(_dyn_canvas) and _dyn_canvas.is_inside_tree(): _dyn_canvas.queue_redraw()
func _mark_both_dirty() -> void: _mark_static_dirty(); _mark_dynamic_dirty()

func _wire_signals(do_connect: bool) -> void:
	if _top != null:
		if do_connect: _top.connect_bus_signals(_mark_static_dirty, _mark_dynamic_dirty)
		else: _top.disconnect_bus_signals()
	if EventBus == null: return
	for pair: Array in [
		["bus_camera_mode_changed", _on_bus_camera_mode_changed],
		["bus_telemetry_updated", _on_bus_telemetry_updated],
		["settings_changed", _on_settings_changed],
		["language_changed", _on_language_changed],
		["request_seat_mirror_adjuster", open_seat_mirror_panel],
		["route_waypoint_changed", _on_route_waypoint_changed],
		["world_origin_rebased", _on_world_origin_rebased],
	]:
		var sig: String = str(pair[0])
		var cb: Callable = pair[1] as Callable
		if not EventBus.has_signal(sig): continue
		if do_connect and not EventBus.is_connected(sig, cb): EventBus.connect(sig, cb)
		elif (not do_connect) and EventBus.is_connected(sig, cb): EventBus.disconnect(sig, cb)

func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_SIZE_CHANGED: _update_layout()
	elif what == NOTIFICATION_VISIBILITY_CHANGED:
		_sync_field_pill_visibility()
		if visible: _refresh_pip_mirror(); _mark_both_dirty()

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
	_blink_time += dt; _top.tick(dt)
	if _speed_sign != null:
		_speed_sign.update_state(dt, _top.speed_kmh, _minimap.zone_id, _top.fuel_liters / maxf(_top.max_fuel_liters, 1.0), _top.integrity_ratio, self)
		_top.speed_limit_kmh = _speed_sign.speed_limit_kmh; _top.is_overspeed = _speed_sign.is_overspeed; _top.trip_distance_m = _speed_sign.trip_distance_m
	var steer_mode: int = ProfileState.steering_mode if ProfileState != null else GameConstants.SteeringMode.WHEEL
	_steering.update_steering(dt, steer_mode); _pedals.update_pedals(dt)
	if _bus != null and is_instance_valid(_bus) and _bus.has_method("set_control_inputs"):
		_bus.call("set_control_inputs", _pedals.final_throttle, _pedals.final_brake, _steering.final_steer)
	var rig_now: Node = _get_camera_rig()
	_actions.update_horn_and_look(_bus, rig_now)
	if _onboarding != null and is_instance_valid(_onboarding):
		_onboarding.call("evaluate_context", dt, _top, _minimap.zone_id, rig_now, _hud_clean_mode or _hud_hidden_for_modal or is_seat_mirror_panel_open())
	if visible: _check_and_queue_dirty_layers()

func _check_and_queue_dirty_layers() -> void:
	var hide_aux: bool = (ProfileState != null and ProfileState.hide_aux_hud_in_cockpit and _top.is_cockpit_1p)
	var clean_pref: bool = ProfileState.hud_clean_mode if ProfileState != null else false
	var want_left: bool = (ProfileState == null or ProfileState.steer_position != "right")
	var cur_scale: float = clampf(ProfileState.hud_scale if ProfileState != null else 1.00, 0.80, 1.30)
	var rev_now: bool = (_top.gear_label == "R")
	var fps_now: bool = (ProfileState != null and ProfileState.show_fps_counter)
	var pip_now: bool = _top.is_cockpit_1p and (not rev_now) and ProfileState != null and ProfileState.mirrors_enabled and ProfileState.right_pip_mirror_enabled
	if hide_aux != _layout.drawn_hide_aux or clean_pref != _hud_clean_mode or want_left != _layout.steer_side_left or absf(cur_scale - _layout.drawn_hud_scale) > 0.005 or _top.is_tipped != _layout.drawn_is_tipped or _top.cruise_active != _layout.drawn_cruise_active or pip_now != _layout.drawn_pip_active or rev_now != _last_rev_gear or fps_now != _last_show_fps:
		_hud_clean_mode = clean_pref
		_update_layout()
	var mask: int = _layout.evaluate_dirty_layers(_blink_time, _hud_clean_mode, _top, _minimap, _steering, _pedals, _actions, _bus_phys)
	if (mask & _LayoutScript.DIRTY_STATIC) != 0: queue_redraw()
	if (mask & _LayoutScript.DIRTY_DYNAMIC) != 0 and _dyn_canvas != null and is_instance_valid(_dyn_canvas): _dyn_canvas.queue_redraw()

func _input(event: InputEvent) -> void:
	if GameConstants.allow_dev_desktop_input() and event is InputEventKey:
		var kev: InputEventKey = event as InputEventKey
		if kev.pressed and not kev.echo and kev.keycode == KEY_ESCAPE:
			if EventBus != null:
				EventBus.request_pause_toggle.emit()
			get_viewport().set_input_as_handled()
			return
	if get_tree().paused or not visible or _hud_hidden_for_modal:
		return
	if _is_press_in_field_pill(event):
		return
	_actions.handle_input_event(event, get_viewport(), _bus, _bus_phys, _get_camera_rig(), _hud_clean_mode)

func _unhandled_key_input(event: InputEvent) -> void:
	if (not GameConstants.allow_dev_desktop_input()) or get_tree().paused or _hud_hidden_for_modal:
		return
	_actions.handle_unhandled_key(event, _bus, _bus_phys, _get_camera_rig())

# --- Split 2-Layer Dirty-Checked Batched Mobile 2D Renderer ---

func _draw() -> void:
	if _batcher == null or _batcher.ui_atlas_tex == null or _actions == null: return
	var f_disp: Font = _font_display if _font_display != null else get_theme_default_font()
	var f_body: Font = _font_body if _font_body != null else get_theme_default_font()
	if f_disp != null and f_body != null: _actions.render_static_layer(self, _batcher, f_disp, f_body, _blink_time, _hud_clean_mode)

func _draw_dynamic_overlay() -> void:
	if _dyn_canvas == null or not is_instance_valid(_dyn_canvas) or _batcher == null or _batcher.ui_atlas_tex == null or _actions == null: return
	var f_disp: Font = _font_display if _font_display != null else get_theme_default_font()
	var f_body: Font = _font_body if _font_body != null else get_theme_default_font()
	if f_disp != null and f_body != null: _actions.render_dynamic_layer(_dyn_canvas, _batcher, f_disp, f_body, _blink_time, _hud_clean_mode, _bus_phys)

func _on_cockpit_mode_changed() -> void:
	if not _top.is_cockpit_1p: close_seat_mirror_panel()
	_update_layout()
func _on_seat_panel_visibility_changed(_is_open: bool) -> void: _mark_static_dirty()
func _on_bus_camera_mode_changed(mode_id: String) -> void:
	if _top.apply_camera_mode(mode_id): _on_cockpit_mode_changed()
	else: _refresh_pip_mirror(); _mark_static_dirty()
func _on_bus_telemetry_updated(telemetry: Dictionary) -> void:
	var prev_rev: bool = (_top.gear_label == "R")
	if _top.apply_telemetry_dict(telemetry): _on_cockpit_mode_changed()
	elif (_top.gear_label == "R") != prev_rev: _refresh_pip_mirror()
func _on_settings_changed() -> void:
	_sync_from_profile(); _minimap.refresh_zone_label(); _mark_both_dirty()

func _on_route_waypoint_changed(active: bool, world_xz: Vector2, _dist_m: float, _lbl: String) -> void:
	if _minimap != null: _minimap.set_waypoint(active, world_xz)
	_mark_dynamic_dirty()
func _on_world_origin_rebased(_delta: Vector3, total_offset: Vector3) -> void: set_world_origin_offset(total_offset)

func _on_language_changed(_lang_code: String) -> void:
	_minimap.refresh_zone_label()
	if _reverse_cam != null: _reverse_cam.queue_guides_redraw()
	if _seat_panel != null and is_instance_valid(_seat_panel): _seat_panel.call("apply_translations")
	if _onboarding != null and is_instance_valid(_onboarding): _onboarding.call("apply_translations")
	_mark_both_dirty()
