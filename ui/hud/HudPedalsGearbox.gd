extends RefCounted

# Progressive Analog Vertical-Swipe Metallic Pedals (0.18 -> 1.00),
# AUTO P/R/N/D & MANUAL M+/M- Shifter + Retarder Logic & Renderer (v0.1.17)

const _BatcherScript := preload("res://ui/hud/HudSdfBatcher.gd")
const _LayoutScript := preload("res://ui/hud/HudLayout.gd")
const _TopClusterScript := preload("res://ui/hud/HudTopCluster.gd")

var touch_throttle: float = 0.0
var touch_brake: float = 0.0
var key_throttle: float = 0.0
var key_brake: float = 0.0
var final_throttle: float = 0.0
var final_brake: float = 0.0


func clear_inputs() -> void:
	touch_throttle = 0.0
	touch_brake = 0.0
	key_throttle = 0.0
	key_brake = 0.0
	final_throttle = 0.0
	final_brake = 0.0


func compute_analog_pedal(pos: Vector2, rect: Rect2) -> float:
	if rect.size.y <= 1.0:
		return 1.0
	var norm_y: float = clampf((rect.end.y - pos.y) / rect.size.y, 0.0, 1.0)
	var scaled: float = clampf(norm_y / 0.90, 0.0, 1.0)
	return clampf(0.18 + 0.82 * pow(scaled, 1.25), 0.18, 1.0)


func update_pedals(dt: float) -> void:
	var kb_gas_target: float = 1.0 if (Input.is_key_pressed(KEY_W) or Input.is_key_pressed(KEY_UP)) else 0.0
	var kb_brk_target: float = 1.0 if (Input.is_key_pressed(KEY_S) or Input.is_key_pressed(KEY_DOWN)) else 0.0
	key_throttle = move_toward(key_throttle, kb_gas_target, 5.5 * dt)
	key_brake = move_toward(key_brake, kb_brk_target, 7.0 * dt)
	final_throttle = clampf(maxf(touch_throttle, key_throttle), 0.0, 1.0)
	final_brake = clampf(maxf(touch_brake, key_brake), 0.0, 1.0)


func step_retarder(delta_step: int, bus: Node, bus_phys: Node3D, top: _TopClusterScript) -> void:
	var next_lvl: int = clampi(top.retarder_level + delta_step, 0, GameConstants.RETARDER_MAX_LEVEL)
	if bus != null and is_instance_valid(bus):
		if bus.has_method("set_retarder_level"):
			bus.call("set_retarder_level", next_lvl)
			return
		if bus_phys != null and is_instance_valid(bus_phys) and bus_phys.has_method("set_retarder_level"):
			bus_phys.call("set_retarder_level", next_lvl)
			return
		if bus.has_method("cycle_retarder") and delta_step > 0:
			bus.call("cycle_retarder")


func cycle_retarder(bus: Node, bus_phys: Node3D, top: _TopClusterScript) -> void:
	var next_lvl: int = (top.retarder_level + 1) % (GameConstants.RETARDER_MAX_LEVEL + 1)
	if bus != null and is_instance_valid(bus):
		if bus.has_method("set_retarder_level"):
			bus.call("set_retarder_level", next_lvl)
			return
		if bus.has_method("cycle_retarder"):
			bus.call("cycle_retarder")
			return
		if bus_phys != null and is_instance_valid(bus_phys) and bus_phys.has_method("set_retarder_level"):
			bus_phys.call("set_retarder_level", next_lvl)


func shift_gear_step(dir: int, bus: Node, bus_phys: Node3D, top: _TopClusterScript) -> void:
	if top.gearbox_mode == GameConstants.GearboxMode.MANUAL:
		if bus != null and is_instance_valid(bus):
			if bus.has_method("shift_manual_gear"):
				bus.call("shift_manual_gear", dir)
				return
			if bus_phys != null and is_instance_valid(bus_phys) and bus_phys.has_method("shift_manual_gear"):
				bus_phys.call("shift_manual_gear", dir)
				return
			var method_name: String = "shift_manual_up" if dir > 0 else "shift_manual_down"
			if bus.has_method(method_name):
				bus.call(method_name)
	else:
		var next_g: int = clampi(top.auto_gear + dir, GameConstants.AutoGear.PARK, GameConstants.AutoGear.DRIVE)
		if bus != null and is_instance_valid(bus) and bus.has_method("set_auto_gear"):
			bus.call("set_auto_gear", next_g)


func toggle_gearbox_mode_and_save(bus: Node, top: _TopClusterScript, is_en: bool) -> String:
	# Compute next_mode BEFORE calling set_gearbox_mode (BUG-V010-005)
	var next_mode: int = GameConstants.GearboxMode.MANUAL if top.gearbox_mode == GameConstants.GearboxMode.AUTO else GameConstants.GearboxMode.AUTO
	top.gearbox_mode = next_mode
	if bus != null and is_instance_valid(bus) and bus.has_method("set_gearbox_mode"):
		bus.call("set_gearbox_mode", next_mode)
	if ProfileState != null:
		ProfileState.gearbox_mode = next_mode
		ProfileState.save_profile()
	if EventBus != null:
		EventBus.settings_changed.emit()
	if is_en:
		return "Gearbox: Manual (M1-M6)" if next_mode == GameConstants.GearboxMode.MANUAL else "Gearbox: Auto (P/R/N/D)"
	return "Hộp số: Số sàn (M1-M6)" if next_mode == GameConstants.GearboxMode.MANUAL else "Hộp số: Tự động (P/R/N/D)"


func try_pointer_down(
	finger_id: int,
	pos: Vector2,
	lay: _LayoutScript,
	active_fingers: Dictionary,
	hud: Control,
	bus: Node,
	bus_phys: Node3D,
	top: _TopClusterScript,
	is_en: bool
) -> bool:
	if lay.rect_gas.grow(8.0).has_point(pos):
		active_fingers[finger_id] = {"role": "gas"}
		touch_throttle = compute_analog_pedal(pos, lay.rect_gas)
		return true
	if lay.rect_brake.grow(8.0).has_point(pos):
		active_fingers[finger_id] = {"role": "brake"}
		touch_brake = compute_analog_pedal(pos, lay.rect_brake)
		return true
	if lay.rect_am_toggle.grow(3.0).has_point(pos):
		GameTheme.emit_ui_sfx("ui_toggle")
		hud.call("show_toast", toggle_gearbox_mode_and_save(bus, top, is_en), 1.5)
		active_fingers[finger_id] = {"role": "consumed"}
		return true

	if top.gearbox_mode == GameConstants.GearboxMode.AUTO:
		for idx: int in range(lay.rect_auto_gears.size()):
			if lay.rect_auto_gears[idx].has_point(pos):
				GameTheme.emit_ui_sfx("ui_click")
				if bus != null and is_instance_valid(bus) and bus.has_method("set_auto_gear"):
					bus.call("set_auto_gear", idx)
				active_fingers[finger_id] = {"role": "consumed"}
				return true
	else:
		if lay.rect_manual_up.has_point(pos):
			GameTheme.emit_ui_sfx("ui_click")
			shift_gear_step(1, bus, bus_phys, top)
			active_fingers[finger_id] = {"role": "consumed"}
			return true
		if lay.rect_manual_down.has_point(pos):
			GameTheme.emit_ui_sfx("ui_click")
			shift_gear_step(-1, bus, bus_phys, top)
			active_fingers[finger_id] = {"role": "consumed"}
			return true
	return false


# --- Static Layer 0 Draw Passes ---

func draw_static_atlas(
	canvas: CanvasItem,
	b: _BatcherScript,
	lay: _LayoutScript,
	ga: float,
	gearbox_mode: int,
	auto_gear: int
) -> void:
	var gas_on: bool = final_throttle > 0.02
	b.draw_box_on(canvas, lay.rect_gas, b.mod_a(_BatcherScript.COL_CHARCOAL_BG, ga), b.mod_a(_BatcherScript.COL_AMBER_HI if gas_on else _BatcherScript.COL_RIM_IDLE, ga), 10, 2 if gas_on else 1)
	var brk_on: bool = final_brake > 0.02
	b.draw_box_on(canvas, lay.rect_brake, b.mod_a(_BatcherScript.COL_CHARCOAL_BG, ga), b.mod_a(_BatcherScript.COL_CRIMSON_HI if brk_on else _BatcherScript.COL_RIM_IDLE, ga), 10, 2 if brk_on else 1)

	var is_manual: bool = (gearbox_mode == GameConstants.GearboxMode.MANUAL)
	b.draw_box_on(canvas, lay.rect_am_toggle, b.mod_a(_BatcherScript.COL_AMBER if is_manual else _BatcherScript.COL_CHARCOAL_BG, ga), b.mod_a(_BatcherScript.COL_AMBER_HI if is_manual else _BatcherScript.COL_RIM_IDLE, ga), 7, 1)

	if not is_manual:
		for i: int in range(mini(4, lay.rect_auto_gears.size())):
			var gr: Rect2 = lay.rect_auto_gears[i]
			var active_g: bool = (auto_gear == i)
			var g_bg: Color = _BatcherScript.COL_CHARCOAL_BG
			var g_bd: Color = _BatcherScript.COL_RIM_SUBTLE
			if active_g:
				if i == GameConstants.AutoGear.REVERSE:
					g_bg = _BatcherScript.COL_CRIMSON
					g_bd = _BatcherScript.COL_CRIMSON_HI
				else:
					g_bg = _BatcherScript.COL_AMBER
					g_bd = _BatcherScript.COL_AMBER_HI
			b.draw_box_on(canvas, gr, b.mod_a(g_bg, ga), b.mod_a(g_bd, ga), 7, 2 if active_g else 1)
	else:
		b.draw_box_on(canvas, lay.rect_manual_up, b.mod_a(_BatcherScript.COL_CHARCOAL_BG, ga), b.mod_a(_BatcherScript.COL_AMBER_HI, ga), 8, 1)
		b.draw_box_on(canvas, lay.rect_manual_disp, b.mod_a(_BatcherScript.COL_AMBER, ga), b.mod_a(_BatcherScript.COL_AMBER_HI, ga), 7, 1)
		b.draw_box_on(canvas, lay.rect_manual_down, b.mod_a(_BatcherScript.COL_CHARCOAL_BG, ga), b.mod_a(_BatcherScript.COL_AMBER_HI, ga), 8, 1)


func push_static_vectors(b: _BatcherScript, lay: _LayoutScript, ga: float, gearbox_mode: int) -> void:
	_push_pedal_metallic_treads(b, lay.rect_gas, true, ga)
	_push_pedal_metallic_treads(b, lay.rect_brake, false, ga)
	if gearbox_mode == GameConstants.GearboxMode.MANUAL:
		var man_arrow_x: float = (lay.rect_manual_up.size.x - 22.0) * 0.5
		b.push_icon(Rect2(lay.rect_manual_up.position + Vector2(man_arrow_x, 4.0), Vector2(22.0, 18.0)), "gear_up", b.mod_a(_BatcherScript.COL_AMBER_HI, ga), 1.1)
		b.push_icon(Rect2(lay.rect_manual_down.position + Vector2(man_arrow_x, 4.0), Vector2(22.0, 18.0)), "gear_down", b.mod_a(_BatcherScript.COL_AMBER_HI, ga), 1.1)


func draw_static_text_disp(
	canvas: CanvasItem,
	f_disp: Font,
	b: _BatcherScript,
	lay: _LayoutScript,
	ga: float,
	is_en: bool,
	gearbox_mode: int,
	auto_gear: int,
	gear_label: String
) -> void:
	canvas.draw_string(f_disp, Vector2(lay.rect_gas.position.x, lay.rect_gas.end.y - 8.0), "GAS" if is_en else "GA", HORIZONTAL_ALIGNMENT_CENTER, lay.rect_gas.size.x, 11, b.mod_a(_BatcherScript.COL_WHITE, ga))
	canvas.draw_string(f_disp, Vector2(lay.rect_brake.position.x, lay.rect_brake.end.y - 8.0), "BRAKE" if is_en else "PHANH", HORIZONTAL_ALIGNMENT_CENTER, lay.rect_brake.size.x, 11, b.mod_a(_BatcherScript.COL_WHITE, ga))

	var is_manual: bool = (gearbox_mode == GameConstants.GearboxMode.MANUAL)
	canvas.draw_string(f_disp, Vector2(lay.rect_am_toggle.position.x, lay.rect_am_toggle.position.y + 16.0), "M" if is_manual else "AUTO", HORIZONTAL_ALIGNMENT_CENTER, lay.rect_am_toggle.size.x, 11, b.mod_a(_BatcherScript.COL_WHITE, ga))

	if not is_manual:
		var labels: Array[String] = ["P", "R", "N", "D"]
		for i: int in range(mini(4, lay.rect_auto_gears.size())):
			var gr: Rect2 = lay.rect_auto_gears[i]
			var active_g: bool = (auto_gear == i)
			canvas.draw_string(f_disp, Vector2(gr.position.x, gr.position.y + gr.size.y * 0.5 + 5.0), labels[i], HORIZONTAL_ALIGNMENT_CENTER, gr.size.x, 14, b.mod_a(_BatcherScript.COL_WHITE if active_g else _BatcherScript.COL_MUTED, ga))
	else:
		canvas.draw_string(f_disp, Vector2(lay.rect_manual_up.position.x, lay.rect_manual_up.end.y - 6.0), "M+", HORIZONTAL_ALIGNMENT_CENTER, lay.rect_manual_up.size.x, 11, b.mod_a(_BatcherScript.COL_WHITE, ga))
		canvas.draw_string(f_disp, Vector2(lay.rect_manual_disp.position.x, lay.rect_manual_disp.position.y + 20.0), gear_label, HORIZONTAL_ALIGNMENT_CENTER, lay.rect_manual_disp.size.x, 13, b.mod_a(_BatcherScript.COL_WHITE, ga))
		canvas.draw_string(f_disp, Vector2(lay.rect_manual_down.position.x, lay.rect_manual_down.end.y - 6.0), "M-", HORIZONTAL_ALIGNMENT_CENTER, lay.rect_manual_down.size.x, 11, b.mod_a(_BatcherScript.COL_WHITE, ga))


# --- Dynamic Layer 1 Draw Passes ---

func draw_dynamic_atlas(dyn_canvas: CanvasItem, b: _BatcherScript, lay: _LayoutScript, ga: float) -> void:
	if final_throttle > 0.01:
		_draw_pedal_fill_bar_on(dyn_canvas, b, lay.rect_gas, final_throttle, b.mod_a(Color(0.94, 0.51, 0.02, 0.86), ga))
	if final_brake > 0.01:
		_draw_pedal_fill_bar_on(dyn_canvas, b, lay.rect_brake, final_brake, b.mod_a(Color(0.85, 0.17, 0.17, 0.86), ga))


func push_dynamic_vectors(b: _BatcherScript, lay: _LayoutScript, ga: float) -> void:
	if final_throttle > 0.01:
		_push_pedal_metallic_treads(b, lay.rect_gas, true, ga)
	if final_brake > 0.01:
		_push_pedal_metallic_treads(b, lay.rect_brake, false, ga)


func draw_dynamic_text_disp(dyn_canvas: CanvasItem, f_disp: Font, b: _BatcherScript, lay: _LayoutScript, ga: float, is_en: bool) -> void:
	if final_throttle > 0.01:
		if final_throttle > 0.02:
			dyn_canvas.draw_string(f_disp, Vector2(lay.rect_gas.position.x, lay.rect_gas.end.y - 23.0), "%d%%" % int(round(final_throttle * 100.0)), HORIZONTAL_ALIGNMENT_CENTER, lay.rect_gas.size.x, 11, b.mod_a(_BatcherScript.COL_WHITE, ga))
		dyn_canvas.draw_string(f_disp, Vector2(lay.rect_gas.position.x, lay.rect_gas.end.y - 8.0), "GAS" if is_en else "GA", HORIZONTAL_ALIGNMENT_CENTER, lay.rect_gas.size.x, 11, b.mod_a(_BatcherScript.COL_WHITE, ga))
	if final_brake > 0.01:
		if final_brake > 0.02:
			dyn_canvas.draw_string(f_disp, Vector2(lay.rect_brake.position.x, lay.rect_brake.end.y - 23.0), "%d%%" % int(round(final_brake * 100.0)), HORIZONTAL_ALIGNMENT_CENTER, lay.rect_brake.size.x, 11, b.mod_a(_BatcherScript.COL_WHITE, ga))
		dyn_canvas.draw_string(f_disp, Vector2(lay.rect_brake.position.x, lay.rect_brake.end.y - 8.0), "BRAKE" if is_en else "PHANH", HORIZONTAL_ALIGNMENT_CENTER, lay.rect_brake.size.x, 11, b.mod_a(_BatcherScript.COL_WHITE, ga))


func _draw_pedal_fill_bar_on(target: CanvasItem, b: _BatcherScript, rect: Rect2, amount: float, fill_col: Color) -> void:
	if amount > 0.01:
		var inner_pad: float = 4.0
		var max_h: float = rect.size.y - inner_pad * 2.0
		var fill_h: float = clampf(max_h * amount, 4.0, max_h)
		b.draw_solid_bar_on(target, Rect2(rect.position.x + inner_pad, rect.end.y - inner_pad - fill_h, rect.size.x - inner_pad * 2.0, fill_h), fill_col)


func _push_pedal_metallic_treads(b: _BatcherScript, rect: Rect2, is_gas: bool, alpha_mult: float) -> void:
	if rect.size.x <= 8.0 or rect.size.y <= 16.0:
		return
	var top_in: float = 10.0 if is_gas else 7.0
	var bot_in: float = 7.0
	var p0: Vector2 = Vector2(rect.position.x + top_in, rect.position.y + 9.0)
	var p1: Vector2 = Vector2(rect.end.x - top_in, rect.position.y + 9.0)
	var p2: Vector2 = Vector2(rect.end.x - bot_in, rect.end.y - 26.0)
	var p3: Vector2 = Vector2(rect.position.x + bot_in, rect.end.y - 26.0)
	b.push_quad(p0, p1, p2, p3, b.mod_a(Color(0.22, 0.24, 0.28, 0.42), alpha_mult))
	var rib_count: int = 6 if is_gas else 5
	for i: int in range(rib_count):
		var frac: float = float(i) / float(maxi(rib_count - 1, 1))
		var y: float = lerpf(p0.y + 7.0, p2.y - 7.0, frac)
		var inset_x: float = lerpf(top_in + 5.0, bot_in + 5.0, frac)
		var xl: float = rect.position.x + inset_x
		var xr: float = rect.end.x - inset_x
		b.push_quad(Vector2(xl, y - 1.6), Vector2(xr, y - 1.6), Vector2(xr, y + 0.4), Vector2(xl, y + 0.4), b.mod_a(Color(0.84, 0.87, 0.92, 0.34), alpha_mult))
		b.push_quad(Vector2(xl, y + 0.4), Vector2(xr, y + 0.4), Vector2(xr, y + 2.0), Vector2(xl, y + 2.0), b.mod_a(Color(0.05, 0.06, 0.08, 0.48), alpha_mult))
