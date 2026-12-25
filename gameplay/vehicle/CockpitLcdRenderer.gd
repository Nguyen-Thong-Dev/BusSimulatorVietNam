extends RefCounted

# Live 224x240 Dashboard TFT SubViewport Renderer (v0.1.17)
# Owns DashLCDViewport setup, 10 Hz dirty-checked portrait LCD drawing,
# PER_PIXEL emission 1.32 surface binding on Dash_LCD_Surface, and zero-leak cleanup.

const LCD_WIDTH: int = 224
const LCD_HEIGHT: int = 240
const LCD_UPDATE_INTERVAL_SEC: float = 0.10

var _max_passengers: int = 45
var _is_cockpit_1p: bool = true
var _lcd_mesh: MeshInstance3D = null
var _lcd_surface_idx: int = 0
var _lcd_viewport: SubViewport = null
var _lcd_canvas: _DashLCDCanvas = null
var _lcd_material: StandardMaterial3D = null
var _lcd_timer: float = 0.0
var _lcd_last_hash: int = -1


class _DashLCDCanvas extends Control:
	var speed_kmh: int = 0
	var speed_display: int = 0
	var speed_unit_lbl: String = "KM/H"
	var gear_label: String = "N"
	var air_bar: float = 9.2
	var air_max_bar: float = 10.0
	var brake_temp_c: int = 45
	var retarder_level: int = 0
	var passengers: int = 28
	var max_passengers: int = 45
	var fuel_pct: int = 85
	var park_on: bool = true
	var door_open: bool = false
	var luggage_open: bool = false
	var kneel_on: bool = false
	var low_air: bool = false
	var abs_active: bool = false
	var tcs_active: bool = false
	var fade_warn: bool = false

	func _draw() -> void:
		var w: float = size.x
		var h: float = size.y
		var font: Font = ThemeDB.fallback_font

		# Dark blue TFT backdrop & crisp cyan border
		draw_rect(Rect2(0.0, 0.0, w, h), Color(0.025, 0.055, 0.105, 1.0), true)
		draw_rect(Rect2(2.0, 2.0, w - 4.0, h - 4.0), Color(0.20, 0.64, 0.92, 1.0), false, 2.0)

		# Header strip
		draw_rect(Rect2(4.0, 4.0, w - 8.0, 24.0), Color(0.045, 0.14, 0.26, 1.0), true)
		draw_string(font, Vector2(12.0, 21.0), "BLUESKY 45", HORIZONTAL_ALIGNMENT_LEFT, -1, 13, Color(0.92, 0.97, 1.0, 1.0))
		draw_string(font, Vector2(w - 64.0, 21.0), "R%d" % retarder_level, HORIZONTAL_ALIGNMENT_RIGHT, 52.0, 13, Color(0.98, 0.68, 0.18, 1.0) if retarder_level > 0 else Color(0.45, 0.62, 0.78, 1.0))

		# Gear badge (left) + Digital Speed (right)
		draw_rect(Rect2(10.0, 34.0, 62.0, 56.0), Color(0.04, 0.18, 0.15, 1.0), true)
		draw_rect(Rect2(10.0, 34.0, 62.0, 56.0), Color(0.22, 0.86, 0.56, 1.0), false, 1.5)
		draw_string(font, Vector2(12.0, 74.0), gear_label, HORIZONTAL_ALIGNMENT_CENTER, 58.0, 30, Color(0.24, 0.96, 0.56, 1.0))

		draw_string(font, Vector2(78.0, 70.0), "%03d" % speed_display, HORIZONTAL_ALIGNMENT_RIGHT, 132.0, 36, Color(0.96, 0.99, 1.0, 1.0))
		draw_string(font, Vector2(78.0, 88.0), speed_unit_lbl, HORIZONTAL_ALIGNMENT_RIGHT, 132.0, 11, Color(0.32, 0.84, 1.0, 1.0))

		# Air Pressure bar
		var air_col: Color = Color(0.96, 0.24, 0.24, 1.0) if low_air else Color(0.24, 0.82, 1.0, 1.0)
		draw_string(font, Vector2(12.0, 112.0), "AIR %.1f BAR" % air_bar, HORIZONTAL_ALIGNMENT_LEFT, -1, 12, air_col)
		draw_rect(Rect2(12.0, 117.0, w - 24.0, 10.0), Color(0.06, 0.10, 0.16, 1.0), true)
		var air_frac: float = clampf(air_bar / maxf(air_max_bar, 1.0), 0.0, 1.0)
		draw_rect(Rect2(13.0, 118.0, (w - 26.0) * air_frac, 8.0), air_col, true)

		# Brake temperature bar
		var tmp_col: Color = Color(0.96, 0.22, 0.22, 1.0) if fade_warn else (Color(0.98, 0.68, 0.18, 1.0) if brake_temp_c > 220 else Color(0.26, 0.88, 0.52, 1.0))
		draw_string(font, Vector2(12.0, 146.0), "PHANH %d C" % brake_temp_c, HORIZONTAL_ALIGNMENT_LEFT, -1, 12, tmp_col)
		if fade_warn:
			draw_string(font, Vector2(w - 74.0, 146.0), "QUA NHIET", HORIZONTAL_ALIGNMENT_RIGHT, 62.0, 11, Color(1.0, 0.30, 0.26, 1.0))
		draw_rect(Rect2(12.0, 151.0, w - 24.0, 8.0), Color(0.06, 0.10, 0.16, 1.0), true)
		var tmp_frac: float = clampf(float(brake_temp_c - 45) / 605.0, 0.0, 1.0)
		draw_rect(Rect2(13.0, 152.0, (w - 26.0) * tmp_frac, 6.0), tmp_col, true)

		# Warning pill row (PARK, DOOR, LUGG, KNEEL / ABS / TCS)
		_draw_pill(font, Rect2(10.0, 168.0, 48.0, 22.0), "PARK", park_on, Color(0.92, 0.22, 0.24, 1.0))
		_draw_pill(font, Rect2(62.0, 168.0, 48.0, 22.0), "CUA", door_open, Color(0.96, 0.60, 0.14, 1.0))
		_draw_pill(font, Rect2(114.0, 168.0, 48.0, 22.0), "HAM", luggage_open, Color(0.96, 0.60, 0.14, 1.0))
		var right_pill_lbl: String = "ABS" if abs_active else ("TCS" if tcs_active else "HA")
		var right_pill_on: bool = abs_active or tcs_active or kneel_on
		var right_pill_col: Color = Color(0.98, 0.72, 0.16, 1.0) if (abs_active or tcs_active) else Color(0.24, 0.78, 0.98, 1.0)
		_draw_pill(font, Rect2(166.0, 168.0, 48.0, 22.0), right_pill_lbl, right_pill_on, right_pill_col)

		# Footer: Passengers & Fuel
		draw_rect(Rect2(4.0, 198.0, w - 8.0, 38.0), Color(0.03, 0.08, 0.15, 1.0), true)
		draw_string(font, Vector2(12.0, 216.0), "KHACH %02d/%02d" % [passengers, max_passengers], HORIZONTAL_ALIGNMENT_LEFT, -1, 12, Color(0.88, 0.94, 1.0, 1.0))
		draw_string(font, Vector2(w - 78.0, 216.0), "DAU %d%%" % fuel_pct, HORIZONTAL_ALIGNMENT_RIGHT, 66.0, 12, Color(0.32, 0.92, 0.62, 1.0) if fuel_pct > 18 else Color(0.96, 0.26, 0.24, 1.0))
		draw_rect(Rect2(12.0, 223.0, w - 24.0, 7.0), Color(0.06, 0.10, 0.16, 1.0), true)
		var fuel_frac: float = clampf(float(fuel_pct) * 0.01, 0.0, 1.0)
		draw_rect(Rect2(13.0, 224.0, (w - 26.0) * fuel_frac, 5.0), Color(0.28, 0.88, 0.56, 1.0) if fuel_pct > 18 else Color(0.96, 0.26, 0.24, 1.0), true)

	func _draw_pill(font: Font, rect: Rect2, label: String, active: bool, active_col: Color) -> void:
		var bg: Color = active_col if active else Color(0.06, 0.10, 0.16, 1.0)
		var fg: Color = Color(0.03, 0.05, 0.08, 1.0) if active else Color(0.34, 0.42, 0.52, 1.0)
		draw_rect(rect, bg, true)
		draw_rect(rect, active_col if active else Color(0.18, 0.26, 0.36, 1.0), false, 1.0)
		draw_string(font, Vector2(rect.position.x, rect.position.y + 15.0), label, HORIZONTAL_ALIGNMENT_CENTER, rect.size.x, 11, fg)


func bind(host_node: Node, bus_visual: Node3D, max_passengers: int) -> void:
	_max_passengers = maxi(max_passengers, 1)
	if _lcd_mesh != null and is_instance_valid(_lcd_mesh):
		_lcd_mesh.set_surface_override_material(_lcd_surface_idx, null)
	_lcd_mesh = null
	if bus_visual == null or host_node == null:
		return

	_lcd_mesh = bus_visual.find_child("Dash_LCD_Surface", true, false) as MeshInstance3D
	if _lcd_mesh == null or _lcd_mesh.mesh == null or _lcd_mesh.mesh.get_surface_count() <= 0:
		_lcd_mesh = null
		return

	_lcd_surface_idx = 0
	for s_idx: int in range(_lcd_mesh.mesh.get_surface_count()):
		var mat: Material = _lcd_mesh.mesh.surface_get_material(s_idx)
		if mat != null and mat.resource_name == "mat_lens_clear":
			_lcd_surface_idx = s_idx
			break

	if _lcd_viewport == null:
		_lcd_viewport = SubViewport.new()
		_lcd_viewport.name = "DashLCDViewport"
		_lcd_viewport.size = Vector2i(LCD_WIDTH, LCD_HEIGHT)
		_lcd_viewport.disable_3d = true
		_lcd_viewport.transparent_bg = false
		_lcd_viewport.positional_shadow_atlas_size = 0
		_lcd_viewport.render_target_update_mode = SubViewport.UPDATE_ONCE
		host_node.add_child(_lcd_viewport)

		_lcd_canvas = _DashLCDCanvas.new()
		_lcd_canvas.name = "DashLCDCanvas"
		_lcd_canvas.position = Vector2.ZERO
		_lcd_canvas.size = Vector2(float(LCD_WIDTH), float(LCD_HEIGHT))
		_lcd_canvas.max_passengers = _max_passengers
		_lcd_viewport.add_child(_lcd_canvas)
	elif _lcd_canvas != null:
		_lcd_canvas.max_passengers = _max_passengers

	if _lcd_material != null:
		_lcd_material.emission_texture = null
		_lcd_material.albedo_texture = null

	_lcd_material = StandardMaterial3D.new()
	_lcd_material.shading_mode = BaseMaterial3D.SHADING_MODE_PER_PIXEL
	_lcd_material.cull_mode = BaseMaterial3D.CULL_BACK
	_lcd_material.transparency = BaseMaterial3D.TRANSPARENCY_DISABLED
	_lcd_material.albedo_color = Color(0.04, 0.05, 0.07, 1.0)
	_lcd_material.roughness = 0.14
	_lcd_material.metallic = 0.0
	_lcd_material.metallic_specular = 0.60
	_lcd_material.emission_enabled = true
	_lcd_material.emission = Color(0.0, 0.0, 0.0, 1.0)
	_lcd_material.emission_operator = BaseMaterial3D.EMISSION_OP_ADD
	_lcd_material.emission_texture = _lcd_viewport.get_texture()
	_lcd_material.emission_energy_multiplier = 1.32
	_lcd_mesh.set_surface_override_material(_lcd_surface_idx, _lcd_material)
	_lcd_last_hash = -1


func set_cockpit_active(is_1p: bool) -> void:
	_is_cockpit_1p = is_1p
	if _is_cockpit_1p:
		_lcd_last_hash = -1


func get_viewport() -> SubViewport:
	return _lcd_viewport


func get_displayed_speed() -> int:
	return _lcd_canvas.speed_display if _lcd_canvas != null else 0


func get_speed_unit_label() -> String:
	return _lcd_canvas.speed_unit_lbl if _lcd_canvas != null else "KM/H"


func update(dt: float, telemetry: Dictionary, front_door_open: bool, luggage_open: bool) -> void:
	if _lcd_viewport == null or _lcd_canvas == null or telemetry.is_empty():
		return
	if not _is_cockpit_1p and _lcd_last_hash != -1:
		return
	_lcd_timer += dt
	if _lcd_timer < LCD_UPDATE_INTERVAL_SEC and _lcd_last_hash != -1:
		return
	_lcd_timer = 0.0

	var use_mph: bool = (ProfileState != null and ProfileState.speed_unit == "mph")
	var raw_spd_kmh: float = absf(float(telemetry.get("speed_kmh", 0.0)))
	var spd_i: int = int(round(raw_spd_kmh))
	var spd_disp: int = clampi(int(round(raw_spd_kmh * (GameConstants.KMH_TO_MPH if use_mph else 1.0))), 0, 999)
	var gear_s: String = str(telemetry.get("gear_label", "N"))
	var air_i: int = int(round(float(telemetry.get("air_pressure_bar", 9.2)) * 10.0))
	var tmp_i: int = int(round(float(telemetry.get("brake_temp_c", 45.0))))
	var ret_i: int = int(telemetry.get("retarder_level", 0))
	var pax_i: int = int(telemetry.get("passenger_count", 28))
	var fuel_i: int = int(round(float(telemetry.get("fuel_ratio", 0.85)) * 100.0))
	var park_b: bool = bool(telemetry.get("parking_brake", true))
	var kneel_b: bool = bool(telemetry.get("kneeling_enabled", false))
	var low_air_b: bool = bool(telemetry.get("air_low_warning", false))
	var abs_b: bool = bool(telemetry.get("abs_active", false))
	var tcs_b: bool = bool(telemetry.get("tcs_active", false))
	var fade_b: bool = float(telemetry.get("brake_fade_factor", 1.0)) < 0.98

	var flags: int = (
		(1 if park_b else 0)
		| ((1 if front_door_open else 0) << 1)
		| ((1 if luggage_open else 0) << 2)
		| ((1 if kneel_b else 0) << 3)
		| ((1 if low_air_b else 0) << 4)
		| ((1 if abs_b else 0) << 5)
		| ((1 if tcs_b else 0) << 6)
		| ((1 if fade_b else 0) << 7)
		| ((1 if use_mph else 0) << 8)
	)
	var state_hash: int = (
		spd_disp * 73856093
		^ gear_s.hash()
		^ (air_i * 19349663)
		^ (tmp_i * 83492791)
		^ (ret_i * 2654435761)
		^ (pax_i * 12582917)
		^ (fuel_i * 4256233)
		^ (flags * 97531)
	)
	if state_hash == _lcd_last_hash:
		return
	_lcd_last_hash = state_hash

	_lcd_canvas.speed_kmh = spd_i
	_lcd_canvas.speed_display = spd_disp
	_lcd_canvas.speed_unit_lbl = "MPH" if use_mph else "KM/H"
	_lcd_canvas.gear_label = gear_s
	_lcd_canvas.air_bar = float(air_i) * 0.1
	_lcd_canvas.air_max_bar = float(telemetry.get("air_max_bar", 10.0))
	_lcd_canvas.brake_temp_c = tmp_i
	_lcd_canvas.retarder_level = ret_i
	_lcd_canvas.passengers = pax_i
	_lcd_canvas.max_passengers = _max_passengers
	_lcd_canvas.fuel_pct = fuel_i
	_lcd_canvas.park_on = park_b
	_lcd_canvas.door_open = front_door_open
	_lcd_canvas.luggage_open = luggage_open
	_lcd_canvas.kneel_on = kneel_b
	_lcd_canvas.low_air = low_air_b
	_lcd_canvas.abs_active = abs_b
	_lcd_canvas.tcs_active = tcs_b
	_lcd_canvas.fade_warn = fade_b
	_lcd_canvas.queue_redraw()
	_lcd_viewport.render_target_update_mode = SubViewport.UPDATE_ONCE


func cleanup() -> void:
	if _lcd_mesh != null and is_instance_valid(_lcd_mesh):
		_lcd_mesh.set_surface_override_material(_lcd_surface_idx, null)
	if _lcd_material != null:
		_lcd_material.emission_texture = null
		_lcd_material.albedo_texture = null
	if _lcd_viewport != null and is_instance_valid(_lcd_viewport):
		_lcd_viewport.render_target_update_mode = SubViewport.UPDATE_DISABLED
	_lcd_material = null
	_lcd_mesh = null
	_lcd_canvas = null
	_lcd_viewport = null
