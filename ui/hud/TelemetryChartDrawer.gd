extends RefCounted

# Heavy-Coach 4-Wheel ECAS Telemetry Renderer & Wheel State Module (v0.1.17)
# Renders the BUSSID Charcoal-Amber telemetry panel (left metrics + system flag pills,
# right 4-corner independent bus chassis & ECAS air-bellows schematic + G-force CoG dot)
# delegated from ui/TelemetryOverlay.gd with zero per-frame heap allocations.

const FLAG_WIDTHS: Array[float] = [40.0, 40.0, 40.0, 41.0, 47.0, 41.0]
const WHEEL_LABELS: Array[String] = ["FL", "FR", "RL", "RR"]

# 4-Corner Wheel Telemetry (FL=0, FR=1, RL=2, RR=3)
var w_grounded: Array[bool] = [true, true, true, true]
var w_comp_ratio: Array[float] = [0.42, 0.42, 0.42, 0.42]
var w_comp_mm: Array[float] = [84.0, 84.0, 84.0, 84.0]
var w_bellows_bar: Array[float] = [6.2, 6.2, 6.8, 6.8]
var w_load_kn: Array[float] = [28.0, 28.0, 46.0, 46.0]
var w_steer_deg: Array[float] = [0.0, 0.0, 0.0, 0.0]
var w_slip_pct: Array[float] = [0.0, 0.0, 0.0, 0.0]
var w_torque_nm: Array[float] = [0.0, 0.0, 0.0, 0.0]

# Pre-allocated reusable buffers to guarantee zero per-frame allocations in _draw()
var _flag_states: Array[bool] = [false, false, false, false, false, false]
var _flag_cols: Array[Color] = [
	GameTheme.COL_AMBER_BRIGHT,
	Color(1.0, 0.48, 0.16),
	Color(0.94, 0.62, 0.14),
	GameTheme.COL_AMBER,
	Color(0.88, 0.72, 0.28),
	GameTheme.COL_TEXT_GOOD,
]
var _nose_pts: PackedVector2Array = PackedVector2Array([Vector2.ZERO, Vector2.ZERO, Vector2.ZERO])
var _wheel_quad: PackedVector2Array = PackedVector2Array([Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO])
var _wheel_poly: PackedVector2Array = PackedVector2Array([Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO])
var _wheel_centers: Array[Vector2] = [Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO]


func cleanup() -> void:
	w_grounded.clear()
	w_comp_ratio.clear()
	w_comp_mm.clear()
	w_bellows_bar.clear()
	w_load_kn.clear()
	w_steer_deg.clear()
	w_slip_pct.clear()
	w_torque_nm.clear()
	_flag_states.clear()
	_flag_cols.clear()
	_nose_pts.clear()
	_wheel_quad.clear()
	_wheel_poly.clear()
	_wheel_centers.clear()


func apply_susp_fallback(d: Dictionary) -> void:
	w_comp_ratio[0] = clampf(float(d.get("susp_fl", 0.0)), 0.0, 1.0)
	w_comp_ratio[1] = clampf(float(d.get("susp_fr", 0.0)), 0.0, 1.0)
	w_comp_ratio[2] = clampf(float(d.get("susp_rl", 0.0)), 0.0, 1.0)
	w_comp_ratio[3] = clampf(float(d.get("susp_rr", 0.0)), 0.0, 1.0)
	for i: int in range(4):
		w_comp_mm[i] = w_comp_ratio[i] * 200.0


func apply_wheel_array(arr: Array) -> void:
	for i: int in range(mini(4, arr.size())):
		var item: Variant = arr[i]
		if not (item is Dictionary):
			continue
		var wd: Dictionary = item as Dictionary
		if wd.has("grounded"):
			w_grounded[i] = bool(wd["grounded"])
		elif wd.has("in_contact"):
			w_grounded[i] = bool(wd["in_contact"])
		elif wd.has("is_grounded"):
			w_grounded[i] = bool(wd["is_grounded"])

		if wd.has("compression_ratio"):
			w_comp_ratio[i] = clampf(float(wd["compression_ratio"]), 0.0, 1.0)
		elif wd.has("compression"):
			w_comp_ratio[i] = clampf(float(wd["compression"]), 0.0, 1.0)

		if wd.has("compression_mm"):
			w_comp_mm[i] = float(wd["compression_mm"])
		elif wd.has("compression_m"):
			w_comp_mm[i] = float(wd["compression_m"]) * 1000.0
		elif wd.has("travel_mm"):
			w_comp_mm[i] = float(wd["travel_mm"])
		else:
			w_comp_mm[i] = w_comp_ratio[i] * 220.0

		if wd.has("bellows_bar"):
			w_bellows_bar[i] = float(wd["bellows_bar"])
		elif wd.has("air_bellows_bar"):
			w_bellows_bar[i] = float(wd["air_bellows_bar"])
		elif wd.has("pressure_bar"):
			w_bellows_bar[i] = float(wd["pressure_bar"])

		if wd.has("load_kn"):
			w_load_kn[i] = float(wd["load_kn"])
		elif wd.has("normal_load_kn"):
			w_load_kn[i] = float(wd["normal_load_kn"])
		elif wd.has("normal_force_n"):
			w_load_kn[i] = float(wd["normal_force_n"]) / 1000.0

		if wd.has("steer_deg"):
			w_steer_deg[i] = float(wd["steer_deg"])
		elif wd.has("steer_angle_deg"):
			w_steer_deg[i] = float(wd["steer_angle_deg"])

		if wd.has("slip_pct"):
			w_slip_pct[i] = float(wd["slip_pct"])
		elif wd.has("slip_ratio"):
			w_slip_pct[i] = absf(float(wd["slip_ratio"])) * 100.0
		elif wd.has("longitudinal_slip"):
			w_slip_pct[i] = absf(float(wd["longitudinal_slip"])) * 100.0

		if wd.has("drive_torque_nm"):
			w_torque_nm[i] = float(wd["drive_torque_nm"])
		elif wd.has("torque_nm"):
			w_torque_nm[i] = float(wd["torque_nm"])


func draw_overlay(
	canvas: CanvasItem,
	r: Rect2,
	bg_sb: StyleBoxFlat,
	font: Font,
	font_hdr: Font,
	flag_names: Array[String],
	st: Dictionary
) -> void:
	if bg_sb != null:
		canvas.draw_style_box(bg_sb, r)

	var col_hdr: Color = GameTheme.COL_TEXT_AMBER
	var col_lbl: Color = GameTheme.COL_TEXT_MUTED
	var col_val: Color = GameTheme.COL_TEXT_PRIMARY
	var col_div: Color = Color(0.90, 0.49, 0.04, 0.45)

	var x0: float = r.position.x + 10.0
	var split_x: float = r.position.x + 286.0
	var y: float = r.position.y + 17.0

	var is_en: bool = Localization != null and Localization.get_language() == Localization.LANG_EN
	var hdr_left: String = "COACH PHYSICS TELEMETRY (4W ECAS)" if is_en else "THÔNG SỐ VẬT LÝ XE (4-BÁNH ECAS)"
	var hdr_right: String = "CHASSIS & ECAS" if is_en else "KHUNG & BẦU HƠI"

	canvas.draw_string(font_hdr, Vector2(x0, y), hdr_left, HORIZONTAL_ALIGNMENT_LEFT, -1, 11, col_hdr)
	canvas.draw_string(font_hdr, Vector2(split_x, y), hdr_right, HORIZONTAL_ALIGNMENT_LEFT, -1, 10, col_hdr)
	y += 5.0
	canvas.draw_line(Vector2(x0, y), Vector2(r.end.x - 10.0, y), col_div, 1.2)
	canvas.draw_line(Vector2(split_x - 8.0, y + 4.0), Vector2(split_x - 8.0, r.end.y - 8.0), col_div, 1.0)

	_draw_left_metrics(canvas, font, font_hdr, flag_names, x0, y, is_en, col_lbl, col_val, st)
	_draw_4wheel_schematic(
		canvas,
		font,
		Rect2(split_x, y + 6.0, r.end.x - split_x - 8.0, r.end.y - y - 12.0),
		float(st.get("g_lat", 0.0)),
		float(st.get("g_lon", 0.0)),
		float(st.get("engine_nm", 0.0))
	)


func _draw_left_metrics(
	canvas: CanvasItem,
	font: Font,
	font_hdr: Font,
	flag_names: Array[String],
	x0: float,
	header_y: float,
	is_en: bool,
	col_lbl: Color,
	col_val: Color,
	st: Dictionary
) -> void:
	var ly: float = header_y + 16.0
	var line_h: float = 19.0

	var fps: int = int(st.get("fps", 60))
	var draw_calls: int = int(st.get("draw_calls", 0))
	var primitives: int = int(st.get("primitives", 0))
	var speed_kmh: float = float(st.get("speed_kmh", 0.0))
	var rpm: float = float(st.get("rpm", 620.0))
	var gear_label: String = str(st.get("gear_label", "P"))
	var engine_hp: float = float(st.get("engine_hp", 0.0))
	var engine_nm: float = float(st.get("engine_nm", 0.0))
	var turbo_bar: float = float(st.get("turbo_bar", 0.0))
	var curb_mass_kg: float = float(st.get("curb_mass_kg", 12800.0))
	var passengers: int = int(st.get("passengers", 28))
	var passenger_mass_kg: float = float(st.get("passenger_mass_kg", 1820.0))
	var luggage_kg: float = float(st.get("luggage_kg", 420.0))
	var fuel_mass_kg: float = float(st.get("fuel_mass_kg", 271.3))
	var total_mass_kg: float = float(st.get("total_mass_kg", 15311.3))
	var cog_y: float = float(st.get("cog_y", 1.18))
	var air_bar: float = float(st.get("air_bar", GameConstants.AIR_PRESSURE_MAX_BAR))
	var brake_temp_c: float = float(st.get("brake_temp_c", GameConstants.BRAKE_TEMP_AMBIENT_C))
	var brake_fade_pct: float = float(st.get("brake_fade_pct", 0.0))
	var wetness: float = float(st.get("wetness", 0.0))
	var grip_mu: float = float(st.get("grip_mu", 0.92))
	var g_lat: float = float(st.get("g_lat", 0.0))
	var g_lon: float = float(st.get("g_lon", 0.0))
	var roll_deg: float = float(st.get("roll_deg", 0.0))
	var pitch_deg: float = float(st.get("pitch_deg", 0.0))
	var retarder_level: int = int(st.get("retarder_level", 0))

	# 1. FPS / DC / Primitives
	var fps_col: Color = GameTheme.COL_TEXT_GOOD if fps >= 50 else (GameTheme.COL_TEXT_WARN if fps >= 30 else GameTheme.COL_TEXT_DANGER)
	var dc_col: Color = GameTheme.COL_TEXT_GOOD if draw_calls <= 280 else (GameTheme.COL_TEXT_WARN if draw_calls <= GameConstants.MAX_DRAW_CALLS_MOBILE else GameTheme.COL_TEXT_DANGER)
	canvas.draw_string(font_hdr, Vector2(x0, ly), "FPS:%d" % fps, HORIZONTAL_ALIGNMENT_LEFT, -1, 11, fps_col)
	canvas.draw_string(font_hdr, Vector2(x0 + 62.0, ly), "DC:%d/%d" % [draw_calls, GameConstants.MAX_DRAW_CALLS_MOBILE], HORIZONTAL_ALIGNMENT_LEFT, -1, 11, dc_col)
	canvas.draw_string(font, Vector2(x0 + 158.0, ly), "PRIM:%.1fk" % (float(primitives) / 1000.0), HORIZONTAL_ALIGNMENT_LEFT, -1, 11, col_lbl)
	ly += line_h

	# 2. Speed / RPM / Gear
	var spd_lbl: String = "SPD" if is_en else "TỐC ĐỘ"
	var gear_lbl: String = "G" if is_en else "SỐ"
	canvas.draw_string(font, Vector2(x0, ly), "%s: %.1f km/h" % [spd_lbl, absf(speed_kmh)], HORIZONTAL_ALIGNMENT_LEFT, -1, 11, col_val)
	canvas.draw_string(font, Vector2(x0 + 132.0, ly), "RPM:%d" % int(round(rpm)), HORIZONTAL_ALIGNMENT_LEFT, -1, 11, col_val)
	canvas.draw_string(font_hdr, Vector2(x0 + 216.0, ly), "%s:%s" % [gear_lbl, gear_label], HORIZONTAL_ALIGNMENT_LEFT, -1, 11, GameTheme.COL_AMBER_BRIGHT)
	ly += line_h

	# 3. Live Engine Output (HP / Nm / Turbo bar)
	var eng_lbl: String = "ENG" if is_en else "ĐỘNG CƠ"
	canvas.draw_string(font, Vector2(x0, ly), "%s: %d HP | %d Nm" % [eng_lbl, int(round(engine_hp)), int(round(engine_nm))], HORIZONTAL_ALIGNMENT_LEFT, -1, 11, GameTheme.COL_TEXT_GOOD)
	canvas.draw_string(font_hdr, Vector2(x0 + 178.0, ly), "TURBO:%.2fb" % turbo_bar, HORIZONTAL_ALIGNMENT_LEFT, -1, 11, GameTheme.COL_TEXT_AMBER)
	ly += line_h

	# 4. Dynamic Mass breakdown + CoG Y
	var load_lbl: String = "LOAD" if is_en else "TẢI"
	var tot_lbl: String = "TOTAL" if is_en else "TỔNG"
	canvas.draw_string(
		font,
		Vector2(x0, ly),
		"%s: %.0f + %dP(%.0f) + %.0fL + %.0fF" % [load_lbl, curb_mass_kg, passengers, passenger_mass_kg, luggage_kg, fuel_mass_kg],
		HORIZONTAL_ALIGNMENT_LEFT,
		-1,
		10,
		col_lbl
	)
	ly += 15.0
	canvas.draw_string(
		font,
		Vector2(x0, ly),
		"%s: %.0f kg | CoG Y: %.2f m" % [tot_lbl, total_mass_kg, cog_y],
		HORIZONTAL_ALIGNMENT_LEFT,
		-1,
		11,
		GameTheme.COL_TEXT_WARN
	)
	ly += line_h

	# 5. Air Pressure & Brake Temp + Fade
	var air_lbl: String = "AIR" if is_en else "HƠI"
	var brk_lbl: String = "BRK" if is_en else "PHANH"
	var air_col: Color = GameTheme.COL_TEXT_DANGER if air_bar < GameConstants.AIR_PRESSURE_LOW_BAR else Color(0.95, 0.80, 0.45)
	canvas.draw_string(font, Vector2(x0, ly), "%s: %.1f/%.0fb" % [air_lbl, air_bar, GameConstants.AIR_PRESSURE_MAX_BAR], HORIZONTAL_ALIGNMENT_LEFT, -1, 11, air_col)
	var brk_col: Color = GameTheme.COL_TEXT_DANGER if brake_temp_c >= 360.0 else (GameTheme.COL_TEXT_WARN if brake_temp_c > 280.0 else col_val)
	canvas.draw_string(font, Vector2(x0 + 102.0, ly), "%s: %dC (Fade %d%%)" % [brk_lbl, int(round(brake_temp_c)), int(round(brake_fade_pct))], HORIZONTAL_ALIGNMENT_LEFT, -1, 11, brk_col)
	ly += line_h

	# 6. Road Wetness / Grip mu
	var road_lbl: String = "ROAD" if is_en else "ĐƯỜNG"
	var wet_str: String = (("WET %.0f%%" if is_en else "ƯỚT %.0f%%") % (wetness * 100.0)) if wetness > 0.08 else ("DRY" if is_en else "KHÔ")
	var wet_col: Color = Color(0.46, 0.78, 0.96) if wetness > 0.08 else GameTheme.COL_TEXT_GOOD
	canvas.draw_string(font, Vector2(x0, ly), "%s: %s | Grip mu=%.2f" % [road_lbl, wet_str, grip_mu], HORIZONTAL_ALIGNMENT_LEFT, -1, 11, wet_col)
	ly += line_h

	# 7. G-Force (Lat / Lon)
	canvas.draw_string(font, Vector2(x0, ly), "G-FORCE: Lat %+.2fg | Lon %+.2fg" % [g_lat, g_lon], HORIZONTAL_ALIGNMENT_LEFT, -1, 11, col_val)
	ly += line_h

	# 8. Roll / Pitch
	var tilt_lbl: String = "BODY" if is_en else "NGHIÊNG"
	canvas.draw_string(font, Vector2(x0, ly), "%s: Roll %+.1fd | Pitch %+.1fd" % [tilt_lbl, roll_deg, pitch_deg], HORIZONTAL_ALIGNMENT_LEFT, -1, 10, col_lbl)
	ly += 18.0

	# 9. Active System Flag Pills (ABS, TCS, ESC, RET, KNEEL, HILL)
	_flag_states[0] = bool(st.get("abs_active", false))
	_flag_states[1] = bool(st.get("tcs_active", false))
	_flag_states[2] = bool(st.get("esc_active", false))
	_flag_states[3] = retarder_level > 0
	_flag_states[4] = bool(st.get("is_kneeling", false))
	_flag_states[5] = bool(st.get("hill_assist_active", false))

	var pill_x: float = x0
	var pill_h: float = 20.0
	for fi: int in range(mini(flag_names.size(), FLAG_WIDTHS.size())):
		var pw: float = FLAG_WIDTHS[fi]
		var pr: Rect2 = Rect2(pill_x, ly - 4.0, pw, pill_h)
		var is_on: bool = _flag_states[fi]
		var fc: Color = _flag_cols[fi]
		var bg: Color = Color(fc.r * 0.42, fc.g * 0.42, fc.b * 0.42, 0.96) if is_on else Color(0.16, 0.175, 0.20, 0.88)
		var bd: Color = fc if is_on else Color(0.36, 0.39, 0.44, 0.72)
		canvas.draw_rect(pr, bg, true)
		canvas.draw_rect(pr, bd, false, 1.3 if is_on else 1.0)
		var txt: String = ("RET%d" % retarder_level) if (fi == 3 and retarder_level > 0) else flag_names[fi]
		canvas.draw_string(font_hdr, Vector2(pr.position.x, pr.position.y + 14.0), txt, HORIZONTAL_ALIGNMENT_CENTER, pr.size.x, 10, Color(1.0, 1.0, 1.0) if is_on else Color(0.58, 0.62, 0.68))
		pill_x += pw + 3.0


func _draw_4wheel_schematic(
	canvas: CanvasItem,
	font: Font,
	area: Rect2,
	g_lat: float,
	g_lon: float,
	engine_nm: float
) -> void:
	var cx: float = area.position.x + area.size.x * 0.5
	var body_w: float = 34.0
	var body_h: float = minf(158.0, area.size.y - 54.0)
	var body_top: float = area.position.y + 20.0
	var body_rect: Rect2 = Rect2(cx - body_w * 0.5, body_top, body_w, body_h)

	canvas.draw_rect(body_rect, Color(0.16, 0.175, 0.20, 0.95), true)
	canvas.draw_rect(body_rect, GameTheme.COL_AMBER_BORDER, false, 1.4)
	canvas.draw_rect(Rect2(body_rect.position.x + 4.0, body_rect.position.y + 4.0, body_w - 8.0, 9.0), Color(0.32, 0.35, 0.40, 0.90), true)

	_nose_pts[0] = Vector2(cx - 7.0, body_top - 4.0)
	_nose_pts[1] = Vector2(cx, body_top - 11.0)
	_nose_pts[2] = Vector2(cx + 7.0, body_top - 4.0)
	canvas.draw_polyline(_nose_pts, GameTheme.COL_AMBER_BRIGHT, 1.8, true)

	var y_front: float = body_top + body_h * 0.24
	var y_rear: float = body_top + body_h * 0.74
	canvas.draw_line(Vector2(body_rect.position.x - 9.0, y_front), Vector2(body_rect.end.x + 9.0, y_front), Color(0.56, 0.60, 0.66, 0.88), 2.0)
	canvas.draw_line(Vector2(body_rect.position.x - 9.0, y_rear), Vector2(body_rect.end.x + 9.0, y_rear), Color(0.68, 0.71, 0.76, 0.92), 2.6)

	var cog_pt: Vector2 = Vector2(
		cx + clampf(g_lat * 12.0, -body_w * 0.36, body_w * 0.36),
		body_top + body_h * 0.54 + clampf(g_lon * 16.0, -22.0, 22.0)
	)
	canvas.draw_circle(Vector2(cx, body_top + body_h * 0.54), 2.6, Color(0.42, 0.45, 0.50, 0.75))
	canvas.draw_circle(cog_pt, 4.0, GameTheme.COL_AMBER_BRIGHT)

	_wheel_centers[0] = Vector2(body_rect.position.x - 9.0, y_front)
	_wheel_centers[1] = Vector2(body_rect.end.x + 9.0, y_front)
	_wheel_centers[2] = Vector2(body_rect.position.x - 10.0, y_rear)
	_wheel_centers[3] = Vector2(body_rect.end.x + 10.0, y_rear)

	for i: int in range(4):
		var wc: Vector2 = _wheel_centers[i]
		var is_left: bool = (i == 0 or i == 2)
		var is_rear: bool = (i >= 2)
		var grounded: bool = w_grounded[i]
		var comp_r: float = clampf(w_comp_ratio[i], 0.0, 1.0)
		var comp_mm: float = w_comp_mm[i]
		var b_bar: float = w_bellows_bar[i]
		var load_kn: float = w_load_kn[i]

		var steer_rad: float = -deg_to_rad(w_steer_deg[i]) if not is_rear else 0.0
		var w_col: Color = GameTheme.COL_TEXT_GOOD if grounded else GameTheme.COL_TEXT_DANGER
		if is_rear:
			_draw_rotated_wheel(canvas, wc + Vector2(-2.6, 0.0), 4.0, 20.0, 0.0, w_col)
			_draw_rotated_wheel(canvas, wc + Vector2(2.6, 0.0), 4.0, 20.0, 0.0, w_col)
		else:
			_draw_rotated_wheel(canvas, wc, 6.5, 20.0, steer_rad, w_col)

		canvas.draw_circle(Vector2(wc.x, wc.y - 14.0), 3.4, GameTheme.COL_TEXT_GOOD if grounded else GameTheme.COL_TEXT_DANGER)

		var bar_w: float = 7.0
		var bar_h: float = 34.0
		var bar_x: float = (wc.x - 16.0) if is_left else (wc.x + 9.0)
		var bar_y: float = wc.y - bar_h * 0.5
		var bar_rect: Rect2 = Rect2(bar_x, bar_y, bar_w, bar_h)
		canvas.draw_rect(bar_rect, Color(0.15, 0.165, 0.19, 0.96), true)
		canvas.draw_rect(bar_rect, GameTheme.COL_STEEL_BORDER, false, 1.0)

		var fill_h: float = maxf(2.0, (bar_h - 2.0) * comp_r)
		var fill_col: Color = GameTheme.COL_AMBER
		if comp_r > 0.82:
			fill_col = GameTheme.COL_TEXT_DANGER
		elif comp_r > 0.62:
			fill_col = GameTheme.COL_AMBER_BRIGHT
		elif comp_r > 0.28:
			fill_col = GameTheme.COL_TEXT_GOOD
		canvas.draw_rect(Rect2(bar_x + 1.0, bar_y + bar_h - 1.0 - fill_h, bar_w - 2.0, fill_h), fill_col, true)

		var tx: float = area.position.x if is_left else (bar_x + bar_w + 3.0)
		var tw: float = maxf(48.0, (bar_x - area.position.x - 3.0) if is_left else (area.end.x - tx))
		var align: HorizontalAlignment = HORIZONTAL_ALIGNMENT_RIGHT if is_left else HORIZONTAL_ALIGNMENT_LEFT
		canvas.draw_string(font, Vector2(tx, bar_y + 8.0), "%s %dmm" % [WHEEL_LABELS[i], int(round(comp_mm))], align, tw, 9, GameTheme.COL_TEXT_PRIMARY)
		canvas.draw_string(font, Vector2(tx, bar_y + 19.0), "%.1fb %.0fkN" % [b_bar, load_kn], align, tw, 8, GameTheme.COL_TEXT_MUTED)
		if not is_rear:
			canvas.draw_string(font, Vector2(tx, bar_y + 30.0), "%+.1fd" % w_steer_deg[i], align, tw, 9, GameTheme.COL_AMBER_BRIGHT)
		else:
			var slip_col: Color = GameTheme.COL_TEXT_DANGER if w_slip_pct[i] > 12.0 else GameTheme.COL_TEXT_GOOD
			canvas.draw_string(font, Vector2(tx, bar_y + 30.0), "S%d%%" % int(round(w_slip_pct[i])), align, tw, 9, slip_col)

	var rear_trq_total: float = absf(w_torque_nm[2]) + absf(w_torque_nm[3])
	if rear_trq_total < 0.5 and engine_nm > 1.0:
		rear_trq_total = engine_nm
	var foot_y: float = area.end.y - 16.0
	canvas.draw_string(
		font,
		Vector2(area.position.x, foot_y),
		"RWD: %d Nm | Slip L:%d%% R:%d%%" % [int(round(rear_trq_total)), int(round(w_slip_pct[2])), int(round(w_slip_pct[3]))],
		HORIZONTAL_ALIGNMENT_CENTER,
		area.size.x,
		9,
		GameTheme.COL_TEXT_PRIMARY
	)
	canvas.draw_string(
		font,
		Vector2(area.position.x, foot_y + 12.0),
		"Ackermann FL:%+.1fd FR:%+.1fd" % [w_steer_deg[0], w_steer_deg[1]],
		HORIZONTAL_ALIGNMENT_CENTER,
		area.size.x,
		9,
		GameTheme.COL_TEXT_AMBER
	)


func _draw_rotated_wheel(canvas: CanvasItem, center: Vector2, w: float, h: float, ang_rad: float, col: Color) -> void:
	var hw: float = w * 0.5
	var hh: float = h * 0.5
	var p0: Vector2 = center + Vector2(-hw, -hh).rotated(ang_rad)
	var p1: Vector2 = center + Vector2(hw, -hh).rotated(ang_rad)
	var p2: Vector2 = center + Vector2(hw, hh).rotated(ang_rad)
	var p3: Vector2 = center + Vector2(-hw, hh).rotated(ang_rad)
	_wheel_quad[0] = p0
	_wheel_quad[1] = p1
	_wheel_quad[2] = p2
	_wheel_quad[3] = p3
	canvas.draw_colored_polygon(_wheel_quad, Color(0.16, 0.175, 0.20, 0.96))
	_wheel_poly[0] = p0
	_wheel_poly[1] = p1
	_wheel_poly[2] = p2
	_wheel_poly[3] = p3
	_wheel_poly[4] = p0
	canvas.draw_polyline(_wheel_poly, col, 1.5, true)
