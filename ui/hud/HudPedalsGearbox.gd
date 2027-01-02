extends RefCounted

# Banana-3 Brushed-Aluminum Progressive Analog Pedals (0.18 -> 1.00) on Frosted Pads,
# Horizontal Sculpted D/R + A/M & Manual M-/M3/M+ Shifter Above Pedals & Retarder Logic (v0.1.18)

const _BatcherScript := preload("res://ui/hud/HudSdfBatcher.gd")
const _LayoutScript := preload("res://ui/hud/HudLayout.gd")
const _TopClusterScript := preload("res://ui/hud/HudTopCluster.gd")

const BRAKE_SRC_RECT: Rect2 = Rect2(10.0, 56.0, 236.0, 144.0)
const GAS_SRC_RECT: Rect2 = Rect2(72.0, 8.0, 112.0, 240.0)

var tex_pedal_brake: Texture2D = null
var tex_pedal_gas: Texture2D = null

var touch_throttle: float = 0.0
var touch_brake: float = 0.0
var key_throttle: float = 0.0
var key_brake: float = 0.0
var final_throttle: float = 0.0
var final_brake: float = 0.0


func load_textures() -> void:
	if ResourceLoader.exists(GameTheme.TEX_PEDAL_BRAKE_PATH):
		tex_pedal_brake = ResourceLoader.load(GameTheme.TEX_PEDAL_BRAKE_PATH) as Texture2D
	if ResourceLoader.exists(GameTheme.TEX_PEDAL_GAS_PATH):
		tex_pedal_gas = ResourceLoader.load(GameTheme.TEX_PEDAL_GAS_PATH) as Texture2D


func cleanup() -> void:
	tex_pedal_brake = null
	tex_pedal_gas = null
	clear_inputs()


func clear_inputs() -> void:
	touch_throttle = 0.0
	touch_brake = 0.0
	key_throttle = 0.0
	key_brake = 0.0
	final_throttle = 0.0
	final_brake = 0.0


func get_pedal_sensitivity() -> float:
	return clampf(ProfileState.pedal_sensitivity if ProfileState != null else 1.00, 0.40, 1.60)


func compute_analog_pedal(pos: Vector2, rect: Rect2) -> float:
	if rect.size.y <= 1.0:
		return 1.0
	var norm_y: float = clampf((rect.end.y - pos.y) / rect.size.y, 0.0, 1.0)
	var scaled: float = clampf(norm_y / 0.90, 0.0, 1.0)
	var exp_v: float = clampf(1.25 / get_pedal_sensitivity(), 0.65, 2.20)
	return clampf(0.18 + 0.82 * pow(scaled, exp_v), 0.18, 1.0)


func update_pedals(dt: float) -> void:
	var psens: float = get_pedal_sensitivity()
	var dev_kb: bool = GameConstants.allow_dev_desktop_input()
	var kb_gas_target: float = 1.0 if (dev_kb and (Input.is_key_pressed(KEY_W) or Input.is_key_pressed(KEY_UP))) else 0.0
	var kb_brk_target: float = 1.0 if (dev_kb and (Input.is_key_pressed(KEY_S) or Input.is_key_pressed(KEY_DOWN))) else 0.0
	key_throttle = move_toward(key_throttle, kb_gas_target, 5.5 * psens * dt)
	key_brake = move_toward(key_brake, kb_brk_target, 7.0 * psens * dt)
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


func toggle_auto_drive_or_reverse(target_gear: int, bus: Node, top: _TopClusterScript) -> void:
	if bus == null or not is_instance_valid(bus):
		return
	if top.auto_gear == target_gear:
		if bus.has_method("set_auto_gear"):
			bus.call("set_auto_gear", GameConstants.AutoGear.NEUTRAL)
	else:
		if bus.has_method("set_auto_gear"):
			bus.call("set_auto_gear", target_gear)
		if top.parking_brake and bus.has_method("set_parking_brake"):
			bus.call("set_parking_brake", false)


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
		return "Gearbox: Manual (M1-M6)" if next_mode == GameConstants.GearboxMode.MANUAL else "Gearbox: Auto (D / R)"
	return "Hộp số: Số sàn (M1-M6)" if next_mode == GameConstants.GearboxMode.MANUAL else "Hộp số: Tự động (D / R)"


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
	# Cap top & inward touch slop on brake pedal so 3D cockpit Btn_Retarder stays 100% unobstructed (SCEN-v0.1.25-P2-01)
	var brk_hit: Rect2 = lay.rect_brake.grow_individual(3.0 if lay.steer_side_left else 8.0, 2.0, 8.0 if lay.steer_side_left else 3.0, 8.0)
	if brk_hit.has_point(pos):
		active_fingers[finger_id] = {"role": "brake"}
		touch_brake = compute_analog_pedal(pos, lay.rect_brake)
		return true
	if lay.rect_am_toggle.grow(3.0).has_point(pos):
		hud.call("show_toast", toggle_gearbox_mode_and_save(bus, top, is_en), 1.5)
		active_fingers[finger_id] = {"role": "consumed"}
		return true

	if top.gearbox_mode == GameConstants.GearboxMode.AUTO:
		if lay.rect_auto_d.grow(3.0).has_point(pos):
			toggle_auto_drive_or_reverse(GameConstants.AutoGear.DRIVE, bus, top)
			active_fingers[finger_id] = {"role": "consumed"}
			return true
		if lay.rect_auto_r.grow(3.0).has_point(pos):
			toggle_auto_drive_or_reverse(GameConstants.AutoGear.REVERSE, bus, top)
			active_fingers[finger_id] = {"role": "consumed"}
			return true
	else:
		if lay.rect_manual_up.grow(3.0).has_point(pos):
			shift_gear_step(1, bus, bus_phys, top)
			active_fingers[finger_id] = {"role": "consumed"}
			return true
		if lay.rect_manual_down.grow(3.0).has_point(pos):
			shift_gear_step(-1, bus, bus_phys, top)
			active_fingers[finger_id] = {"role": "consumed"}
			return true
		if lay.rect_manual_disp.has_point(pos):
			active_fingers[finger_id] = {"role": "consumed"}
			return true
	return false


# --- Static Layer 0 Draw Passes ---

func queue_static_skins(
	b: _BatcherScript,
	lay: _LayoutScript,
	ga: float,
	gearbox_mode: int,
	auto_gear: int,
	gear_label: String
) -> void:
	var c_ga: Color = Color(1.0, 1.0, 1.0, ga)
	b.queue_pedal_pad(lay.rect_brake, c_ga)
	b.queue_pedal_pad(lay.rect_gas, c_ga)

	var is_manual: bool = (gearbox_mode == GameConstants.GearboxMode.MANUAL)
	if is_manual:
		b.queue_amber_tile(lay.rect_am_toggle, c_ga)
		b.queue_glass_card(lay.rect_manual_down, c_ga)
		if gear_label == "R":
			b.queue_crimson_tile(lay.rect_manual_disp, c_ga)
		else:
			b.queue_amber_tile(lay.rect_manual_disp, c_ga)
		b.queue_glass_card(lay.rect_manual_up, c_ga)
	else:
		b.queue_glass_card(lay.rect_am_toggle, c_ga)
		if auto_gear == GameConstants.AutoGear.DRIVE:
			b.queue_amber_tile(lay.rect_auto_d, c_ga)
		else:
			b.queue_glass_card(lay.rect_auto_d, c_ga)
		if auto_gear == GameConstants.AutoGear.REVERSE:
			b.queue_crimson_tile(lay.rect_auto_r, c_ga)
		else:
			b.queue_glass_card(lay.rect_auto_r, c_ga)


func draw_static_pedal_sprites(canvas: CanvasItem, lay: _LayoutScript, ga: float) -> void:
	if final_brake <= 0.01:
		_draw_brake_sprite(canvas, lay.rect_brake, 0.0, ga)
	if final_throttle <= 0.01:
		_draw_gas_sprite(canvas, lay.rect_gas, 0.0, ga)


func draw_static_text_disp(
	canvas: CanvasItem,
	f_disp: Font,
	b: _BatcherScript,
	lay: _LayoutScript,
	ga: float,
	gearbox_mode: int,
	auto_gear: int,
	gear_label: String
) -> void:
	var is_manual: bool = (gearbox_mode == GameConstants.GearboxMode.MANUAL)
	var am_fs: int = 12 if lay.is_compact_aspect else 14
	var am_y: float = lay.rect_am_toggle.position.y + lay.rect_am_toggle.size.y * 0.5 + float(am_fs) * 0.36
	canvas.draw_string(f_disp, Vector2(lay.rect_am_toggle.position.x, am_y), "A/M", HORIZONTAL_ALIGNMENT_CENTER, lay.rect_am_toggle.size.x, am_fs, b.mod_a(_BatcherScript.COL_WHITE if is_manual else _BatcherScript.COL_MUTED, ga))

	if not is_manual:
		var g_fs: int = 16 if lay.is_compact_aspect else 19
		var d_on: bool = (auto_gear == GameConstants.AutoGear.DRIVE)
		var r_on: bool = (auto_gear == GameConstants.AutoGear.REVERSE)
		var d_y: float = lay.rect_auto_d.position.y + lay.rect_auto_d.size.y * 0.5 + float(g_fs) * 0.36
		var r_y: float = lay.rect_auto_r.position.y + lay.rect_auto_r.size.y * 0.5 + float(g_fs) * 0.36
		canvas.draw_string(f_disp, Vector2(lay.rect_auto_d.position.x, d_y), "D", HORIZONTAL_ALIGNMENT_CENTER, lay.rect_auto_d.size.x, g_fs, b.mod_a(_BatcherScript.COL_WHITE if d_on else Color(0.86, 0.89, 0.94, 0.90), ga))
		canvas.draw_string(f_disp, Vector2(lay.rect_auto_r.position.x, r_y), "R", HORIZONTAL_ALIGNMENT_CENTER, lay.rect_auto_r.size.x, g_fs, b.mod_a(_BatcherScript.COL_WHITE if r_on else Color(0.86, 0.89, 0.94, 0.90), ga))
	else:
		var m_fs: int = 12 if lay.is_compact_aspect else 15
		var d_fs: int = 13 if lay.is_compact_aspect else 16
		var my: float = lay.rect_manual_disp.position.y + lay.rect_manual_disp.size.y * 0.5 + float(m_fs) * 0.36
		canvas.draw_string(f_disp, Vector2(lay.rect_manual_down.position.x, my), "M-", HORIZONTAL_ALIGNMENT_CENTER, lay.rect_manual_down.size.x, m_fs, b.mod_a(_BatcherScript.COL_WHITE, ga))
		canvas.draw_string(f_disp, Vector2(lay.rect_manual_disp.position.x, lay.rect_manual_disp.position.y + lay.rect_manual_disp.size.y * 0.5 + float(d_fs) * 0.36), gear_label, HORIZONTAL_ALIGNMENT_CENTER, lay.rect_manual_disp.size.x, d_fs, b.mod_a(_BatcherScript.COL_WHITE, ga))
		canvas.draw_string(f_disp, Vector2(lay.rect_manual_up.position.x, my), "M+", HORIZONTAL_ALIGNMENT_CENTER, lay.rect_manual_up.size.x, m_fs, b.mod_a(_BatcherScript.COL_WHITE, ga))


# --- Dynamic Layer 1 Draw Passes (Analog Glow + Depressed Banana-3 Pedal Sprite) ---

func draw_dynamic_bars(dyn_canvas: CanvasItem, b: _BatcherScript, lay: _LayoutScript, ga: float) -> void:
	if final_brake > 0.01:
		_draw_pedal_glow_fill(dyn_canvas, b, lay.rect_brake, final_brake, Color(0.92, 0.16, 0.18, 0.56 * ga), Color(1.0, 0.48, 0.44, 0.90 * ga))
	if final_throttle > 0.01:
		_draw_pedal_glow_fill(dyn_canvas, b, lay.rect_gas, final_throttle, Color(0.96, 0.54, 0.04, 0.56 * ga), Color(1.0, 0.80, 0.30, 0.92 * ga))


func draw_dynamic_pedal_sprites(dyn_canvas: CanvasItem, lay: _LayoutScript, ga: float) -> void:
	if final_brake > 0.01:
		_draw_brake_sprite(dyn_canvas, lay.rect_brake, final_brake, ga)
	if final_throttle > 0.01:
		_draw_gas_sprite(dyn_canvas, lay.rect_gas, final_throttle, ga)


func draw_dynamic_text_disp(dyn_canvas: CanvasItem, f_disp: Font, b: _BatcherScript, lay: _LayoutScript, ga: float) -> void:
	if final_throttle > 0.02:
		dyn_canvas.draw_string(f_disp, Vector2(lay.rect_gas.position.x, lay.rect_gas.position.y + 14.0), "%d%%" % int(round(final_throttle * 100.0)), HORIZONTAL_ALIGNMENT_CENTER, lay.rect_gas.size.x, 11, b.mod_a(_BatcherScript.COL_WHITE, ga * 0.94))
	if final_brake > 0.02:
		dyn_canvas.draw_string(f_disp, Vector2(lay.rect_brake.position.x, lay.rect_brake.position.y + 15.0), "%d%%" % int(round(final_brake * 100.0)), HORIZONTAL_ALIGNMENT_CENTER, lay.rect_brake.size.x, 11, b.mod_a(_BatcherScript.COL_WHITE, ga * 0.94))


func _draw_pedal_glow_fill(target: CanvasItem, b: _BatcherScript, rect: Rect2, amount: float, fill_col: Color, rim_col: Color) -> void:
	var pad: float = 5.0
	var max_h: float = maxf(4.0, rect.size.y - pad * 2.0)
	var fill_h: float = clampf(max_h * amount, 8.0, max_h)
	var fill_r: Rect2 = Rect2(rect.position.x + pad, rect.end.y - pad - fill_h, rect.size.x - pad * 2.0, fill_h)
	b.draw_rounded_fill_on(target, fill_r, fill_col, 9.0)
	b.draw_solid_bar_on(target, Rect2(fill_r.position.x + 6.0, fill_r.position.y, maxf(2.0, fill_r.size.x - 12.0), 2.5), rim_col)


func _draw_brake_sprite(target: CanvasItem, pad_rect: Rect2, press_amt: float, ga: float) -> void:
	if tex_pedal_brake == null or pad_rect.size.x <= 8.0:
		return
	var aspect: float = BRAKE_SRC_RECT.size.x / BRAKE_SRC_RECT.size.y
	var scale_press: float = lerpf(1.0, 0.94, press_amt)
	var w: float = pad_rect.size.x * 0.86 * scale_press
	var h: float = w / aspect
	if h > pad_rect.size.y * 0.72:
		h = pad_rect.size.y * 0.72
		w = h * aspect
	var y_press: float = press_amt * 3.0
	var dst: Rect2 = Rect2(pad_rect.position.x + (pad_rect.size.x - w) * 0.5, pad_rect.position.y + (pad_rect.size.y - h) * 0.5 + y_press, w, h)
	var tint: Color = Color(1.0, 0.92, 0.92, ga * 0.98) if press_amt > 0.01 else Color(0.96, 0.97, 0.99, ga * 0.94)
	target.draw_texture_rect_region(tex_pedal_brake, dst, BRAKE_SRC_RECT, tint)


func _draw_gas_sprite(target: CanvasItem, pad_rect: Rect2, press_amt: float, ga: float) -> void:
	if tex_pedal_gas == null or pad_rect.size.x <= 8.0:
		return
	var aspect: float = GAS_SRC_RECT.size.x / GAS_SRC_RECT.size.y
	var scale_press: float = lerpf(1.0, 0.94, press_amt)
	var h: float = pad_rect.size.y * (0.78 if press_amt > 0.01 else 0.82) * scale_press
	var w: float = h * aspect
	if w > pad_rect.size.x * 0.68:
		w = pad_rect.size.x * 0.68
		h = w / aspect
	var y_press: float = 5.0 + press_amt * 3.0 if press_amt > 0.01 else 0.0
	var dst: Rect2 = Rect2(pad_rect.position.x + (pad_rect.size.x - w) * 0.5, pad_rect.position.y + (pad_rect.size.y - h) * 0.5 + y_press, w, h)
	var tint: Color = Color(1.0, 0.96, 0.88, ga * 0.98) if press_amt > 0.01 else Color(0.96, 0.97, 0.99, ga * 0.94)
	target.draw_texture_rect_region(tex_pedal_gas, dst, GAS_SRC_RECT, tint)
