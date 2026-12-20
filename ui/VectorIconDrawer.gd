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
