class_name VectorIconDrawer
extends Control

# Reusable Crisp Procedural Vector Icon Renderer (0-Emoji Compliant)
# Supports both standalone Control usage and static CanvasItem drawing.

@export var icon_name: String = "":
	set(value):
		if icon_name != value:
			icon_name = value
			queue_redraw()

@export var icon_color: Color = Color(0.95, 0.97, 1.0, 1.0):
	set(value):
		if icon_color != value:
			icon_color = value
			queue_redraw()

@export var active_color: Color = Color(1.0, 0.78, 0.22, 1.0):
	set(value):
		if active_color != value:
			active_color = value
			queue_redraw()

@export var active: bool = false:
	set(value):
		if active != value:
			active = value
			queue_redraw()

@export var stroke_scale: float = 1.0:
	set(value):
		if not is_equal_approx(stroke_scale, value):
			stroke_scale = maxf(value, 0.4)
			queue_redraw()


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE


func _draw() -> void:
	if icon_name.is_empty():
		return
	var col: Color = active_color if active else icon_color
	draw_icon(self, Rect2(Vector2.ZERO, size), icon_name, col, stroke_scale)


static func draw_icon(
	canvas: CanvasItem,
	rect: Rect2,
	name: String,
	col: Color,
	width_scale: float = 1.0
) -> void:
	var side: float = minf(rect.size.x, rect.size.y)
	if side <= 2.0:
		return
	var c: Vector2 = rect.position + rect.size * 0.5
	var r: float = side * 0.42
	var w: float = maxf(1.4, side * 0.085 * width_scale)

	match name:
		"wheel":
			_draw_wheel(canvas, c, r, col, w)
		"arrow_left":
			_draw_arrow(canvas, c, r, col, w, -1.0)
		"arrow_right":
			_draw_arrow(canvas, c, r, col, w, 1.0)
		"gyro":
			_draw_gyro(canvas, c, r, col, w)
		"camera":
			_draw_camera(canvas, c, r, col, w)
		"headlight":
			_draw_headlight(canvas, c, r, col, w, false)
		"high_beam":
			_draw_headlight(canvas, c, r, col, w, true)
		"hazard":
			_draw_hazard(canvas, c, r, col, w)
		"wiper":
			_draw_wiper(canvas, c, r, col, w)
		"door_front":
			_draw_door_front(canvas, c, r, col, w)
		"door_mid":
			_draw_door_mid(canvas, c, r, col, w)
		"horn":
			_draw_horn(canvas, c, r, col, w)
		"retarder":
			_draw_retarder(canvas, c, r, col, w)
		"parking_brake":
			_draw_parking_brake(canvas, c, r, col, w)
		"rescue":
			_draw_rescue(canvas, c, r, col, w)
		"teleport":
			_draw_teleport(canvas, c, r, col, w)
		"sun_moon":
			_draw_sun_moon(canvas, c, r, col, w)
		"telemetry":
			_draw_telemetry(canvas, c, r, col, w)
		"settings":
			_draw_settings(canvas, c, r, col, w)
		"turn_left":
			_draw_turn(canvas, c, r, col, w, -1.0)
		"turn_right":
			_draw_turn(canvas, c, r, col, w, 1.0)
		"pedal_gas":
			_draw_pedal_gas(canvas, c, r, col, w)
		"pedal_brake":
			_draw_pedal_brake(canvas, c, r, col, w)
		"gear_up":
			_draw_gear_shift(canvas, c, r, col, w, -1.0)
		"gear_down":
			_draw_gear_shift(canvas, c, r, col, w, 1.0)
		"pause":
			_draw_pause(canvas, c, r, col, w)
		"eye_open":
			_draw_eye(canvas, c, r, col, w, false)
		"eye_slash":
			_draw_eye(canvas, c, r, col, w, true)
		"fuel":
			_draw_fuel(canvas, c, r, col, w)
		"heart":
			_draw_heart(canvas, c, r, col, w)
		"air_gauge":
			_draw_air_gauge(canvas, c, r, col, w)
		"luggage":
			_draw_luggage(canvas, c, r, col, w)
		"kneel":
			_draw_kneel(canvas, c, r, col, w)
		"mirror":
			_draw_mirror(canvas, c, r, col, w)
		"cabin_led", "dome_light":
			_draw_cabin_led(canvas, c, r, col, w)
		"quick_look", "look_right":
			_draw_quick_look(canvas, c, r, col, w)
		"grid_drawer":
			_draw_grid_drawer(canvas, c, r, col)
		"dots_drawer":
			_draw_dots_drawer(canvas, c, r, col)
		"chevron_left":
			_draw_chevron(canvas, c, r, col, -1.0)
		"chevron_right":
			_draw_chevron(canvas, c, r, col, 1.0)
		"zoom_in":
			_draw_zoom(canvas, c, r, col, w, true)
		"zoom_out":
			_draw_zoom(canvas, c, r, col, w, false)
		"gear_edit":
			_draw_gear_edit(canvas, c, r, col, w)
		"trophy":
			_draw_trophy(canvas, c, r, col, w)
		"gift":
			_draw_gift(canvas, c, r, col, w)
		"podium":
			_draw_podium(canvas, c, r, col, w)
		"exit_x":
			_draw_exit_x(canvas, c, r, col, w)
		_:
			canvas.draw_arc(c, r * 0.75, 0.0, TAU, 20, col, w, true)


static func _draw_wheel(canvas: CanvasItem, c: Vector2, r: float, col: Color, w: float) -> void:
	canvas.draw_arc(c, r, 0.0, TAU, 28, col, w * 1.15, true)
	canvas.draw_circle(c, r * 0.24, col)
	canvas.draw_line(c + Vector2(-r * 0.92, -r * 0.14), c + Vector2(r * 0.92, -r * 0.14), col, w, true)
	canvas.draw_line(c + Vector2(0.0, r * 0.18), c + Vector2(0.0, r * 0.94), col, w, true)


static func _draw_arrow(canvas: CanvasItem, c: Vector2, r: float, col: Color, w: float, dir: float) -> void:
	var tip: Vector2 = c + Vector2(dir * r * 0.85, 0.0)
	var tail: Vector2 = c + Vector2(-dir * r * 0.80, 0.0)
	var wing_top: Vector2 = c + Vector2(dir * r * 0.12, -r * 0.68)
	var wing_bot: Vector2 = c + Vector2(dir * r * 0.12, r * 0.68)
	canvas.draw_line(tail, tip, col, w * 1.15, true)
	canvas.draw_polyline(PackedVector2Array([wing_top, tip, wing_bot]), col, w * 1.15, true)


static func _draw_gyro(canvas: CanvasItem, c: Vector2, r: float, col: Color, w: float) -> void:
	# Tilted phone silhouette
	var half: Vector2 = Vector2(r * 0.56, r * 0.34)
	var ang: float = -0.26
	var pts: PackedVector2Array = PackedVector2Array([
		c + Vector2(-half.x, -half.y).rotated(ang),
		c + Vector2(half.x, -half.y).rotated(ang),
		c + Vector2(half.x, half.y).rotated(ang),
		c + Vector2(-half.x, half.y).rotated(ang),
		c + Vector2(-half.x, -half.y).rotated(ang),
	])
	canvas.draw_polyline(pts, col, w, true)
	# Curved left & right tilt arrows
	canvas.draw_arc(c, r * 0.94, PI * 0.72, PI * 1.28, 12, col, w * 0.85, true)
	canvas.draw_arc(c, r * 0.94, -PI * 0.28, PI * 0.28, 12, col, w * 0.85, true)
	canvas.draw_circle(c, r * 0.11, col)


static func _draw_camera(canvas: CanvasItem, c: Vector2, r: float, col: Color, w: float) -> void:
	var body: Rect2 = Rect2(c + Vector2(-r * 0.92, -r * 0.44), Vector2(r * 1.84, r * 1.16))
	canvas.draw_rect(body, col, false, w, true)
	# Top viewfinder hump
	var hump: PackedVector2Array = PackedVector2Array([
		c + Vector2(-r * 0.45, -r * 0.44),
		c + Vector2(-r * 0.28, -r * 0.76),
		c + Vector2(r * 0.28, -r * 0.76),
		c + Vector2(r * 0.45, -r * 0.44),
	])
	canvas.draw_polyline(hump, col, w, true)
	canvas.draw_arc(c + Vector2(0.0, r * 0.14), r * 0.36, 0.0, TAU, 20, col, w, true)
	canvas.draw_circle(c + Vector2(r * 0.58, -r * 0.20), r * 0.09, col)


static func _draw_headlight(canvas: CanvasItem, c: Vector2, r: float, col: Color, w: float, high: bool) -> void:
	# D-shaped reflector facing left
	var lamp_c: Vector2 = c + Vector2(r * 0.12, 0.0)
	canvas.draw_arc(lamp_c, r * 0.62, -PI * 0.5, PI * 0.5, 16, col, w, true)
	canvas.draw_line(lamp_c + Vector2(0.0, -r * 0.62), lamp_c + Vector2(0.0, r * 0.62), col, w, true)
	# Beam rays extending to the left
	var ray_count: int = 4 if high else 3
	for i: int in range(ray_count):
		var frac: float = (float(i) / float(ray_count - 1)) * 2.0 - 1.0
		var y0: float = frac * r * 0.48
		var dy: float = 0.0 if high else r * 0.28
		var p0: Vector2 = c + Vector2(-r * 0.14, y0)
		var p1: Vector2 = c + Vector2(-r * 0.92, y0 + dy)
		canvas.draw_line(p0, p1, col, w * 0.92, true)


static func _draw_hazard(canvas: CanvasItem, c: Vector2, r: float, col: Color, w: float) -> void:
	var outer: PackedVector2Array = PackedVector2Array([
		c + Vector2(0.0, -r * 0.86),
		c + Vector2(r * 0.92, r * 0.72),
		c + Vector2(-r * 0.92, r * 0.72),
		c + Vector2(0.0, -r * 0.86),
	])
	var inner: PackedVector2Array = PackedVector2Array([
		c + Vector2(0.0, -r * 0.36),
		c + Vector2(r * 0.44, r * 0.44),
		c + Vector2(-r * 0.44, r * 0.44),
		c + Vector2(0.0, -r * 0.36),
	])
	canvas.draw_polyline(outer, col, w, true)
	canvas.draw_polyline(inner, col, w * 0.85, true)


static func _draw_wiper(canvas: CanvasItem, c: Vector2, r: float, col: Color, w: float) -> void:
	var pivot: Vector2 = c + Vector2(0.0, r * 0.62)
	# Windshield fan arc
	canvas.draw_arc(pivot, r * 1.15, -PI * 0.82, -PI * 0.18, 20, col, w, true)
	canvas.draw_arc(pivot, r * 0.46, -PI * 0.82, -PI * 0.18, 12, col, w * 0.75, true)
	# Wiper arm angled right-up
	var tip: Vector2 = pivot + Vector2(r * 0.56, -r * 1.06)
	canvas.draw_line(pivot, tip, col, w * 1.1, true)
	canvas.draw_circle(pivot, r * 0.14, col)


static func _draw_door_front(canvas: CanvasItem, c: Vector2, r: float, col: Color, w: float) -> void:
	var frame: Rect2 = Rect2(c + Vector2(-r * 0.72, -r * 0.82), Vector2(r * 1.44, r * 1.64))
	canvas.draw_rect(frame, col, false, w, true)
	# Bi-fold front door panel + window pane
	canvas.draw_line(c + Vector2(-r * 0.08, -r * 0.82), c + Vector2(-r * 0.08, r * 0.82), col, w * 0.85, true)
	canvas.draw_rect(Rect2(c + Vector2(-r * 0.54, -r * 0.60), Vector2(r * 0.32, r * 0.62)), col, false, w * 0.75, true)
	# Open arrow pointing outward right
	canvas.draw_line(c + Vector2(r * 0.14, 0.0), c + Vector2(r * 0.56, 0.0), col, w * 0.9, true)
	canvas.draw_polyline(PackedVector2Array([
		c + Vector2(r * 0.36, -r * 0.22),
		c + Vector2(r * 0.56, 0.0),
		c + Vector2(r * 0.36, r * 0.22),
	]), col, w * 0.9, true)


static func _draw_door_mid(canvas: CanvasItem, c: Vector2, r: float, col: Color, w: float) -> void:
	var frame: Rect2 = Rect2(c + Vector2(-r * 0.84, -r * 0.82), Vector2(r * 1.68, r * 1.64))
	canvas.draw_rect(frame, col, false, w, true)
	canvas.draw_line(c + Vector2(0.0, -r * 0.82), c + Vector2(0.0, r * 0.82), col, w * 0.85, true)
	# Outward double-door arrows (< >)
	canvas.draw_polyline(PackedVector2Array([
		c + Vector2(-r * 0.24, -r * 0.24),
		c + Vector2(-r * 0.54, 0.0),
		c + Vector2(-r * 0.24, r * 0.24),
	]), col, w * 0.95, true)
	canvas.draw_polyline(PackedVector2Array([
		c + Vector2(r * 0.24, -r * 0.24),
		c + Vector2(r * 0.54, 0.0),
		c + Vector2(r * 0.24, r * 0.24),
	]), col, w * 0.95, true)


static func _draw_horn(canvas: CanvasItem, c: Vector2, r: float, col: Color, w: float) -> void:
	# Vietnamese trumpet air-horn silhouette
	var bell: PackedVector2Array = PackedVector2Array([
		c + Vector2(-r * 0.82, -r * 0.16),
		c + Vector2(-r * 0.16, -r * 0.18),
		c + Vector2(r * 0.42, -r * 0.62),
		c + Vector2(r * 0.42, r * 0.62),
		c + Vector2(-r * 0.16, r * 0.18),
		c + Vector2(-r * 0.82, r * 0.16),
	])
	canvas.draw_colored_polygon(bell, col)
	# Sound wave arcs
	canvas.draw_arc(c + Vector2(r * 0.42, 0.0), r * 0.34, -0.78, 0.78, 10, col, w * 0.95, true)
	canvas.draw_arc(c + Vector2(r * 0.42, 0.0), r * 0.62, -0.78, 0.78, 12, col, w * 0.90, true)


static func _draw_retarder(canvas: CanvasItem, c: Vector2, r: float, col: Color, w: float) -> void:
	# Eddy-current/hydraulic brake rotor with twin outer shoes and turbine blades
	canvas.draw_arc(c, r * 0.56, 0.0, TAU, 22, col, w, true)
	canvas.draw_arc(c, r * 0.94, -PI * 0.34, PI * 0.34, 12, col, w * 1.15, true)
	canvas.draw_arc(c, r * 0.94, PI * 0.66, PI * 1.34, 12, col, w * 1.15, true)
	for i: int in range(3):
		var a: float = float(i) * (TAU / 3.0) - PI * 0.5
		canvas.draw_line(c, c + Vector2(cos(a), sin(a)) * (r * 0.50), col, w * 0.85, true)
	canvas.draw_circle(c, r * 0.14, col)


static func _draw_parking_brake(canvas: CanvasItem, c: Vector2, r: float, col: Color, w: float) -> void:
	# Circle + outer brake shoes + bold geometric "P"
	canvas.draw_arc(c, r * 0.66, 0.0, TAU, 24, col, w * 0.95, true)
	canvas.draw_arc(c, r * 0.98, -PI * 0.32, PI * 0.32, 10, col, w * 1.1, true)
	canvas.draw_arc(c, r * 0.98, PI * 0.68, PI * 1.32, 10, col, w * 1.1, true)
	# Letter P
	var x_l: float = c.x - r * 0.18
	canvas.draw_line(Vector2(x_l, c.y + r * 0.36), Vector2(x_l, c.y - r * 0.36), col, w * 1.1, true)
	canvas.draw_line(Vector2(x_l, c.y - r * 0.36), Vector2(c.x + r * 0.10, c.y - r * 0.36), col, w * 1.1, true)
	canvas.draw_line(Vector2(x_l, c.y + r * 0.02), Vector2(c.x + r * 0.10, c.y + r * 0.02), col, w * 1.1, true)
	canvas.draw_arc(Vector2(c.x + r * 0.10, c.y - r * 0.17), r * 0.19, -PI * 0.5, PI * 0.5, 10, col, w * 1.1, true)


static func _draw_rescue(canvas: CanvasItem, c: Vector2, r: float, col: Color, w: float) -> void:
	# Circular upright reset arrow
	canvas.draw_arc(c, r * 0.74, -PI * 0.25, PI * 1.35, 22, col, w * 1.05, true)
	var tip: Vector2 = c + Vector2(cos(-PI * 0.25), sin(-PI * 0.25)) * (r * 0.74)
	canvas.draw_polyline(PackedVector2Array([
		tip + Vector2(-r * 0.36, -r * 0.06),
		tip,
		tip + Vector2(r * 0.04, -r * 0.38),
	]), col, w * 1.05, true)
	# Upright bar in center
	canvas.draw_line(c + Vector2(0.0, r * 0.28), c + Vector2(0.0, -r * 0.26), col, w * 0.9, true)
	canvas.draw_polyline(PackedVector2Array([
		c + Vector2(-r * 0.20, -r * 0.06),
		c + Vector2(0.0, -r * 0.26),
		c + Vector2(r * 0.20, -r * 0.06),
	]), col, w * 0.9, true)


static func _draw_teleport(canvas: CanvasItem, c: Vector2, r: float, col: Color, w: float) -> void:
	# Map pin teardrop + ground ellipse
	var head_c: Vector2 = c + Vector2(0.0, -r * 0.22)
	var head_r: float = r * 0.52
	canvas.draw_arc(head_c, head_r, PI * 0.85, PI * 2.15, 18, col, w, true)
	var tip: Vector2 = c + Vector2(0.0, r * 0.78)
	canvas.draw_line(head_c + Vector2(-head_r * 0.88, head_r * 0.44), tip, col, w, true)
	canvas.draw_line(head_c + Vector2(head_r * 0.88, head_r * 0.44), tip, col, w, true)
	canvas.draw_circle(head_c, r * 0.18, col)
	canvas.draw_line(c + Vector2(-r * 0.55, r * 0.88), c + Vector2(r * 0.55, r * 0.88), col, w * 0.85, true)


static func _draw_sun_moon(canvas: CanvasItem, c: Vector2, r: float, col: Color, w: float) -> void:
	# Left half sun + right crescent moon
	canvas.draw_arc(c, r * 0.46, PI * 0.5, PI * 1.5, 14, col, w, true)
	canvas.draw_line(c + Vector2(0.0, -r * 0.46), c + Vector2(0.0, r * 0.46), col, w * 0.85, true)
	for i: int in range(5):
		var a: float = PI * 0.60 + float(i) * (PI * 0.20)
		var dir: Vector2 = Vector2(cos(a), sin(a))
		canvas.draw_line(c + dir * (r * 0.64), c + dir * (r * 0.94), col, w * 0.85, true)
	# Crescent on right
	canvas.draw_arc(c + Vector2(r * 0.18, 0.0), r * 0.54, -PI * 0.42, PI * 0.42, 14, col, w, true)
	canvas.draw_arc(c + Vector2(r * 0.46, 0.0), r * 0.44, PI * 0.62, PI * 1.38, 12, col, w * 0.85, true)


static func _draw_telemetry(canvas: CanvasItem, c: Vector2, r: float, col: Color, w: float) -> void:
	var frame: Rect2 = Rect2(c + Vector2(-r * 0.88, -r * 0.74), Vector2(r * 1.76, r * 1.48))
	canvas.draw_rect(frame, col, false, w * 0.9, true)
	var wave: PackedVector2Array = PackedVector2Array([
		c + Vector2(-r * 0.68, r * 0.18),
		c + Vector2(-r * 0.34, r * 0.18),
		c + Vector2(-r * 0.16, -r * 0.44),
		c + Vector2(r * 0.08, r * 0.42),
		c + Vector2(r * 0.30, -r * 0.18),
		c + Vector2(r * 0.68, -r * 0.18),
	])
	canvas.draw_polyline(wave, col, w, true)


static func _draw_settings(canvas: CanvasItem, c: Vector2, r: float, col: Color, w: float) -> void:
	canvas.draw_arc(c, r * 0.56, 0.0, TAU, 20, col, w, true)
	canvas.draw_arc(c, r * 0.22, 0.0, TAU, 14, col, w * 0.9, true)
	for i: int in range(6):
		var a: float = float(i) * (TAU / 6.0)
		var dir: Vector2 = Vector2(cos(a), sin(a))
		canvas.draw_line(c + dir * (r * 0.58), c + dir * (r * 0.92), col, w * 1.25, true)


static func _draw_turn(canvas: CanvasItem, c: Vector2, r: float, col: Color, _w: float, dir: float) -> void:
	var poly: PackedVector2Array = PackedVector2Array([
		c + Vector2(dir * r * 0.88, 0.0),
		c + Vector2(dir * r * 0.04, -r * 0.72),
		c + Vector2(dir * r * 0.04, -r * 0.30),
		c + Vector2(-dir * r * 0.82, -r * 0.30),
		c + Vector2(-dir * r * 0.82, r * 0.30),
		c + Vector2(dir * r * 0.04, r * 0.30),
		c + Vector2(dir * r * 0.04, r * 0.72),
	])
	canvas.draw_colored_polygon(poly, col)


static func _draw_pedal_gas(canvas: CanvasItem, c: Vector2, r: float, col: Color, w: float) -> void:
	var pad: Rect2 = Rect2(c + Vector2(-r * 0.48, -r * 0.88), Vector2(r * 0.96, r * 1.76))
	canvas.draw_rect(pad, col, false, w, true)
	for i: int in range(4):
		var y: float = lerpf(-r * 0.52, r * 0.52, float(i) / 3.0)
		canvas.draw_line(c + Vector2(-r * 0.28, y + r * 0.10), c + Vector2(r * 0.28, y - r * 0.10), col, w * 0.85, true)


static func _draw_pedal_brake(canvas: CanvasItem, c: Vector2, r: float, col: Color, w: float) -> void:
	var pad: Rect2 = Rect2(c + Vector2(-r * 0.78, -r * 0.54), Vector2(r * 1.56, r * 1.08))
	canvas.draw_rect(pad, col, false, w, true)
	for i: int in range(4):
		var x: float = lerpf(-r * 0.46, r * 0.46, float(i) / 3.0)
		canvas.draw_line(c + Vector2(x, -r * 0.32), c + Vector2(x, r * 0.32), col, w * 0.85, true)


static func _draw_gear_shift(canvas: CanvasItem, c: Vector2, r: float, col: Color, w: float, y_dir: float) -> void:
	# Double chevron pointing up (y_dir = -1) or down (y_dir = +1)
	for offset_idx: int in range(2):
		var y_off: float = (float(offset_idx) - 0.5) * r * 0.62
		var apex: Vector2 = c + Vector2(0.0, y_off + y_dir * r * 0.32)
		var left_pt: Vector2 = c + Vector2(-r * 0.62, y_off - y_dir * r * 0.20)
		var right_pt: Vector2 = c + Vector2(r * 0.62, y_off - y_dir * r * 0.20)
		canvas.draw_polyline(PackedVector2Array([left_pt, apex, right_pt]), col, w * 1.15, true)


static func _draw_pause(canvas: CanvasItem, c: Vector2, r: float, col: Color, w: float) -> void:
	# Two vertical rounded pill bars
	var bar_w: float = maxf(w * 1.45, r * 0.34)
	var bar_h: float = r * 1.12
	var dx: float = r * 0.38
	var cap_r: float = bar_w * 0.5
	for side_s: float in [-1.0, 1.0]:
		var bx: float = c.x + side_s * dx
		var top_y: float = c.y - bar_h * 0.5 + cap_r
		var bot_y: float = c.y + bar_h * 0.5 - cap_r
		canvas.draw_rect(Rect2(bx - cap_r, top_y, bar_w, maxf(1.0, bot_y - top_y)), col, true)
		canvas.draw_circle(Vector2(bx, top_y), cap_r, col)
		canvas.draw_circle(Vector2(bx, bot_y), cap_r, col)


static func _draw_eye(canvas: CanvasItem, c: Vector2, r: float, col: Color, w: float, slashed: bool) -> void:
	# Clean almond eye silhouette + centered pupil + optional diagonal slash
	var top_arc_c: Vector2 = c + Vector2(0.0, r * 0.64)
	var bot_arc_c: Vector2 = c + Vector2(0.0, -r * 0.64)
	var arc_r: float = r * 1.12
	canvas.draw_arc(top_arc_c, arc_r, -PI * 0.80, -PI * 0.20, 16, col, w, true)
	canvas.draw_arc(bot_arc_c, arc_r, PI * 0.20, PI * 0.80, 16, col, w, true)
	canvas.draw_arc(c, r * 0.34, 0.0, TAU, 16, col, w * 0.9, true)
	canvas.draw_circle(c, r * 0.16, col)
	if slashed:
		canvas.draw_line(c + Vector2(-r * 0.82, r * 0.72), c + Vector2(r * 0.82, -r * 0.72), col, w * 1.18, true)


static func _draw_fuel(canvas: CanvasItem, c: Vector2, r: float, col: Color, w: float) -> void:
	# Commercial diesel fuel pump silhouette
	var body: Rect2 = Rect2(c + Vector2(-r * 0.72, -r * 0.78), Vector2(r * 0.96, r * 1.56))
	canvas.draw_rect(body, col, false, w, true)
	# Display screen window
	var win: Rect2 = Rect2(c + Vector2(-r * 0.54, -r * 0.56), Vector2(r * 0.60, r * 0.44))
	canvas.draw_rect(win, col, false, w * 0.85, true)
	# Base plinth
	canvas.draw_line(c + Vector2(-r * 0.86, r * 0.78), c + Vector2(r * 0.38, r * 0.78), col, w * 1.1, true)
	# Hose & nozzle on right side
	var hose: PackedVector2Array = PackedVector2Array([
		c + Vector2(r * 0.24, -r * 0.16),
		c + Vector2(r * 0.56, -r * 0.16),
		c + Vector2(r * 0.56, r * 0.48),
		c + Vector2(r * 0.80, r * 0.48),
		c + Vector2(r * 0.80, -r * 0.42),
		c + Vector2(r * 0.58, -r * 0.68),
	])
	canvas.draw_polyline(hose, col, w * 0.9, true)


static func _draw_heart(canvas: CanvasItem, c: Vector2, r: float, col: Color, w: float) -> void:
	# Clean vector heart
	var pts: PackedVector2Array = PackedVector2Array([
		c + Vector2(0.0, r * 0.82),
		c + Vector2(-r * 0.82, r * 0.04),
		c + Vector2(-r * 0.86, -r * 0.38),
		c + Vector2(-r * 0.52, -r * 0.74),
		c + Vector2(-r * 0.14, -r * 0.68),
		c + Vector2(0.0, -r * 0.42),
		c + Vector2(r * 0.14, -r * 0.68),
		c + Vector2(r * 0.52, -r * 0.74),
		c + Vector2(r * 0.86, -r * 0.38),
		c + Vector2(r * 0.82, r * 0.04),
		c + Vector2(0.0, r * 0.82),
	])
	canvas.draw_polyline(pts, col, w * 1.05, true)


static func _draw_air_gauge(canvas: CanvasItem, c: Vector2, r: float, col: Color, w: float) -> void:
	# Pneumatic air pressure dial with ticks and needle
	canvas.draw_arc(c, r * 0.88, PI * 0.78, TAU + PI * 0.22, 24, col, w, true)
	for i: int in range(5):
		var a: float = lerpf(PI * 0.86, PI * 2.14, float(i) / 4.0)
		var dir: Vector2 = Vector2(cos(a), sin(a))
		canvas.draw_line(c + dir * (r * 0.58), c + dir * (r * 0.80), col, w * 0.8, true)
	# Needle pointing into healthy high-bar zone
	var n_ang: float = -PI * 0.22
	canvas.draw_line(c, c + Vector2(cos(n_ang), sin(n_ang)) * (r * 0.66), col, w * 1.05, true)
	canvas.draw_circle(c, r * 0.16, col)


static func _draw_luggage(canvas: CanvasItem, c: Vector2, r: float, col: Color, w: float) -> void:
	# Coach suitcase / under-floor baggage compartment icon
	var body: Rect2 = Rect2(c + Vector2(-r * 0.84, -r * 0.44), Vector2(r * 1.68, r * 1.18))
	canvas.draw_rect(body, col, false, w, true)
	# Top carry handle
	var handle: PackedVector2Array = PackedVector2Array([
		c + Vector2(-r * 0.34, -r * 0.44),
		c + Vector2(-r * 0.34, -r * 0.80),
		c + Vector2(r * 0.34, -r * 0.80),
		c + Vector2(r * 0.34, -r * 0.44),
	])
	canvas.draw_polyline(handle, col, w * 0.95, true)
	# Vertical straps / bay dividers
	canvas.draw_line(c + Vector2(-r * 0.34, -r * 0.44), c + Vector2(-r * 0.34, r * 0.74), col, w * 0.85, true)
	canvas.draw_line(c + Vector2(r * 0.34, -r * 0.44), c + Vector2(r * 0.34, r * 0.74), col, w * 0.85, true)


static func _draw_kneel(canvas: CanvasItem, c: Vector2, r: float, col: Color, w: float) -> void:
	# Bus chassis profile + downward ECAS kneeling arrow + tarmac line
	canvas.draw_rect(Rect2(c + Vector2(-r * 0.84, -r * 0.80), Vector2(r * 1.68, r * 0.70)), col, false, w, true)
	canvas.draw_line(c + Vector2(-r * 0.92, r * 0.80), c + Vector2(r * 0.92, r * 0.80), col, w * 0.95, true)
	canvas.draw_line(c + Vector2(0.0, -r * 0.02), c + Vector2(0.0, r * 0.60), col, w * 1.05, true)
	canvas.draw_polyline(PackedVector2Array([
		c + Vector2(-r * 0.34, r * 0.28),
		c + Vector2(0.0, r * 0.62),
		c + Vector2(r * 0.34, r * 0.28),
	]), col, w * 1.05, true)


static func _draw_mirror(canvas: CanvasItem, c: Vector2, r: float, col: Color, w: float) -> void:
	# Coach side wing mirror silhouette + mounting arm + reflection gloss lines
	var housing: Rect2 = Rect2(c + Vector2(-r * 0.34, -r * 0.76), Vector2(r * 1.04, r * 1.52))
	canvas.draw_rect(housing, col, false, w, true)
	# Mounting bracket arm extending left-top
	canvas.draw_polyline(PackedVector2Array([
		c + Vector2(-r * 0.92, -r * 0.44),
		c + Vector2(-r * 0.56, -r * 0.44),
		c + Vector2(-r * 0.34, -r * 0.22),
	]), col, w, true)
	canvas.draw_line(c + Vector2(-r * 0.92, r * 0.36), c + Vector2(-r * 0.34, r * 0.36), col, w * 0.9, true)
	# Diagonal glass specular accents
	canvas.draw_line(c + Vector2(-r * 0.08, -r * 0.42), c + Vector2(r * 0.38, -r * 0.04), col, w * 0.78, true)
	canvas.draw_line(c + Vector2(-r * 0.08, r * 0.04), c + Vector2(r * 0.28, r * 0.34), col, w * 0.78, true)


static func _draw_cabin_led(canvas: CanvasItem, c: Vector2, r: float, col: Color, w: float) -> void:
	# Ceiling mount bar + glowing dome hemisphere + 5 downward radial light rays
	var bar_y: float = c.y - r * 0.62
	canvas.draw_line(Vector2(c.x - r * 0.76, bar_y), Vector2(c.x + r * 0.76, bar_y), col, w * 1.35, true)
	var dome_c: Vector2 = c + Vector2(0.0, -r * 0.34)
	var dome_r: float = r * 0.50
	canvas.draw_arc(dome_c, dome_r, 0.0, PI, 18, col, w * 1.1, true)
	canvas.draw_line(dome_c + Vector2(-dome_r, 0.0), dome_c + Vector2(dome_r, 0.0), col, w * 0.95, true)
	for deg: float in [34.0, 62.0, 90.0, 118.0, 146.0]:
		var a: float = deg_to_rad(deg)
		var dir: Vector2 = Vector2(cos(a), sin(a))
		canvas.draw_line(dome_c + dir * (r * 0.74), dome_c + dir * (r * 1.08), col, w * 0.95, true)


static func _draw_quick_look(canvas: CanvasItem, c: Vector2, r: float, col: Color, w: float) -> void:
	# Curved look-right arrow
	var arc_c: Vector2 = c + Vector2(0.0, r * 0.28)
	canvas.draw_arc(arc_c, r * 0.76, -PI * 0.92, -PI * 0.14, 16, col, w * 1.1, true)
	var tip: Vector2 = arc_c + Vector2(cos(-PI * 0.14), sin(-PI * 0.14)) * (r * 0.76)
	canvas.draw_polyline(PackedVector2Array([
		tip + Vector2(-r * 0.38, -r * 0.18),
		tip,
		tip + Vector2(-r * 0.08, -r * 0.42),
	]), col, w * 1.1, true)
	canvas.draw_circle(c + Vector2(-r * 0.54, r * 0.36), r * 0.14, col)


static func _draw_grid_drawer(canvas: CanvasItem, c: Vector2, r: float, col: Color) -> void:
	# 6-dot BUSSID collapse grid (3 columns x 2 rows)
	var dot_r: float = maxf(1.6, r * 0.19)
	var sx: float = r * 0.58
	var sy: float = r * 0.40
	for row: int in range(2):
		var py: float = c.y + (float(row) - 0.5) * (sy * 2.0)
		for col_i: int in range(3):
			var px: float = c.x + (float(col_i) - 1.0) * sx
			canvas.draw_circle(Vector2(px, py), dot_r, col)


static func _draw_dots_drawer(canvas: CanvasItem, c: Vector2, r: float, col: Color) -> void:
	# 3 horizontal dots
	var dot_r: float = maxf(1.8, r * 0.22)
	var sx: float = r * 0.64
	for i: int in range(-1, 2):
		canvas.draw_circle(c + Vector2(float(i) * sx, 0.0), dot_r, col)


static func _draw_chevron(canvas: CanvasItem, c: Vector2, r: float, col: Color, dir: float) -> void:
	# Crisp filled triangular drawer toggle arrow
	var poly: PackedVector2Array = PackedVector2Array([
		c + Vector2(dir * r * 0.62, 0.0),
		c + Vector2(-dir * r * 0.46, -r * 0.66),
		c + Vector2(-dir * r * 0.46, r * 0.66),
	])
	canvas.draw_colored_polygon(poly, col)


static func _draw_zoom(canvas: CanvasItem, c: Vector2, r: float, col: Color, w: float, is_plus: bool) -> void:
	var arm: float = r * 0.68
	canvas.draw_line(c + Vector2(-arm, 0.0), c + Vector2(arm, 0.0), col, w * 1.25, true)
	if is_plus:
		canvas.draw_line(c + Vector2(0.0, -arm), c + Vector2(0.0, arm), col, w * 1.25, true)


static func _draw_gear_edit(canvas: CanvasItem, c: Vector2, r: float, col: Color, w: float) -> void:
	# Diagonal pencil body + ferrule + tip
	var dir: Vector2 = Vector2(0.7071, -0.7071)
	var perp: Vector2 = Vector2(0.7071, 0.7071)
	var hw: float = r * 0.24
	var p_tail: Vector2 = c + dir * (r * 0.76)
	var p_neck: Vector2 = c - dir * (r * 0.34)
	var p_tip: Vector2 = c - dir * (r * 0.84)
	var body_pts: PackedVector2Array = PackedVector2Array([
		p_tail - perp * hw,
		p_tail + perp * hw,
		p_neck + perp * hw,
		p_tip,
		p_neck - perp * hw,
		p_tail - perp * hw,
	])
	canvas.draw_polyline(body_pts, col, w, true)
	# Ferrule band near eraser end
	var p_ferr: Vector2 = c + dir * (r * 0.46)
	canvas.draw_line(p_ferr - perp * hw, p_ferr + perp * hw, col, w * 0.9, true)
	# Tip divider
	canvas.draw_line(p_neck - perp * hw, p_neck + perp * hw, col, w * 0.85, true)


static func _draw_trophy(canvas: CanvasItem, c: Vector2, r: float, col: Color, w: float) -> void:
	# Cup body
	var cup: PackedVector2Array = PackedVector2Array([
		c + Vector2(-r * 0.56, -r * 0.80),
		c + Vector2(r * 0.56, -r * 0.80),
		c + Vector2(r * 0.44, -r * 0.06),
		c + Vector2(0.0, r * 0.24),
		c + Vector2(-r * 0.44, -r * 0.06),
		c + Vector2(-r * 0.56, -r * 0.80),
	])
	canvas.draw_polyline(cup, col, w, true)
	# Left & right handles
	canvas.draw_arc(c + Vector2(-r * 0.56, -r * 0.46), r * 0.28, PI * 0.5, PI * 1.5, 10, col, w * 0.9, true)
	canvas.draw_arc(c + Vector2(r * 0.56, -r * 0.46), r * 0.28, -PI * 0.5, PI * 0.5, 10, col, w * 0.9, true)
	# Stem & pedestal
	canvas.draw_line(c + Vector2(0.0, r * 0.24), c + Vector2(0.0, r * 0.68), col, w * 1.05, true)
	canvas.draw_line(c + Vector2(-r * 0.46, r * 0.72), c + Vector2(r * 0.46, r * 0.72), col, w * 1.15, true)
	canvas.draw_line(c + Vector2(-r * 0.62, r * 0.86), c + Vector2(r * 0.62, r * 0.86), col, w * 1.0, true)


static func _draw_gift(canvas: CanvasItem, c: Vector2, r: float, col: Color, w: float) -> void:
	# Gift box lid + base + cross ribbon + top bow loops
	var lid: Rect2 = Rect2(c + Vector2(-r * 0.84, -r * 0.34), Vector2(r * 1.68, r * 0.34))
	var box: Rect2 = Rect2(c + Vector2(-r * 0.72, 0.0), Vector2(r * 1.44, r * 0.82))
	canvas.draw_rect(lid, col, false, w, true)
	canvas.draw_rect(box, col, false, w, true)
	canvas.draw_line(c + Vector2(0.0, -r * 0.34), c + Vector2(0.0, r * 0.82), col, w, true)
	# Ribbon bow loops
	canvas.draw_arc(c + Vector2(-r * 0.28, -r * 0.58), r * 0.24, 0.0, TAU, 12, col, w * 0.9, true)
	canvas.draw_arc(c + Vector2(r * 0.28, -r * 0.58), r * 0.24, 0.0, TAU, 12, col, w * 0.9, true)


static func _draw_podium(canvas: CanvasItem, c: Vector2, r: float, col: Color, w: float) -> void:
	# 3-step winner podium (2nd left, 1st center, 3rd right)
	var base_y: float = c.y + r * 0.78
	var col_w: float = r * 0.58
	# Left (2nd)
	canvas.draw_rect(Rect2(c.x - col_w * 1.5, base_y - r * 0.94, col_w, r * 0.94), col, false, w, true)
	# Center (1st)
	canvas.draw_rect(Rect2(c.x - col_w * 0.5, base_y - r * 1.44, col_w, r * 1.44), col, false, w, true)
	# Right (3rd)
	canvas.draw_rect(Rect2(c.x + col_w * 0.5, base_y - r * 0.64, col_w, r * 0.64), col, false, w, true)
	canvas.draw_line(Vector2(c.x - r * 0.94, base_y), Vector2(c.x + r * 0.94, base_y), col, w * 1.05, true)


static func _draw_exit_x(canvas: CanvasItem, c: Vector2, r: float, col: Color, w: float) -> void:
	var arm: float = r * 0.68
	canvas.draw_line(c + Vector2(-arm, -arm), c + Vector2(arm, arm), col, w * 1.25, true)
	canvas.draw_line(c + Vector2(arm, -arm), c + Vector2(-arm, arm), col, w * 1.25, true)
