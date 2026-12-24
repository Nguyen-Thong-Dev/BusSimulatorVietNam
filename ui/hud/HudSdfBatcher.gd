extends RefCounted

# Procedural 160x32 SDF UI Atlas, Dual-Layer Triangle Array Batcher,
# 7-Segment LCD Digit Renderer & 0-Emoji Vector Icon Pushers (v0.1.17)
# Keeps Static (Layer 0) and Dynamic (Layer 1) HUD geometry strictly batched
# into single RenderingServer.canvas_item_add_triangle_array calls (<= 16 HUD DC).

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

# 7-segment bitmasks: bit0=a(top), bit1=b(TR), bit2=c(BR), bit3=d(bot), bit4=e(BL), bit5=f(TL), bit6=g(mid)
const SEVEN_SEG_MASKS: Array[int] = [63, 6, 91, 79, 102, 109, 125, 7, 127, 111]

var ui_atlas_tex: ImageTexture = null
var _tri_pts: PackedVector2Array = PackedVector2Array()
var _tri_cols: PackedColorArray = PackedColorArray()
var _tri_idx: PackedInt32Array = PackedInt32Array()

var _dyn_tri_pts: PackedVector2Array = PackedVector2Array()
var _dyn_tri_cols: PackedColorArray = PackedColorArray()
var _dyn_tri_idx: PackedInt32Array = PackedInt32Array()
var _building_dynamic_tris: bool = false


func build_atlas() -> void:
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
	ui_atlas_tex = ImageTexture.create_from_image(img)


func cleanup() -> void:
	ui_atlas_tex = null
	_tri_pts.clear()
	_tri_cols.clear()
	_tri_idx.clear()
	_dyn_tri_pts.clear()
	_dyn_tri_cols.clear()
	_dyn_tri_idx.clear()


func mod_a(col: Color, alpha_mult: float) -> Color:
	return Color(col.r, col.g, col.b, col.a * alpha_mult)


func draw_9slice_on(target: CanvasItem, rect: Rect2, tile_x: float, corner_px: float, col: Color, draw_center: bool) -> void:
	if ui_atlas_tex == null:
		return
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

	target.draw_texture_rect_region(ui_atlas_tex, Rect2(x0, y0, m, m), Rect2(sx0, 0.0, sm, sm), col)
	target.draw_texture_rect_region(ui_atlas_tex, Rect2(x2, y0, m, m), Rect2(sx2, 0.0, sm, sm), col)
	target.draw_texture_rect_region(ui_atlas_tex, Rect2(x0, y2, m, m), Rect2(sx0, ATLAS_TILE_SIZE - sm, sm, sm), col)
	target.draw_texture_rect_region(ui_atlas_tex, Rect2(x2, y2, m, m), Rect2(sx2, ATLAS_TILE_SIZE - sm, sm, sm), col)
	if mid_w > 0.2:
		target.draw_texture_rect_region(ui_atlas_tex, Rect2(x1, y0, mid_w, m), Rect2(sx1, 0.0, smid, sm), col)
		target.draw_texture_rect_region(ui_atlas_tex, Rect2(x1, y2, mid_w, m), Rect2(sx1, ATLAS_TILE_SIZE - sm, smid, sm), col)
	if mid_h > 0.2:
		target.draw_texture_rect_region(ui_atlas_tex, Rect2(x0, y1, m, mid_h), Rect2(sx0, sm, sm, smid), col)
		target.draw_texture_rect_region(ui_atlas_tex, Rect2(x2, y1, m, mid_h), Rect2(sx2, sm, sm, smid), col)
	if draw_center and mid_w > 0.2 and mid_h > 0.2:
		target.draw_texture_rect_region(ui_atlas_tex, Rect2(x1, y1, mid_w, mid_h), Rect2(sx1, sm, smid, smid), col)


func draw_box_on(target: CanvasItem, rect: Rect2, bg: Color, border: Color, radius: int = 8, border_w: int = 1) -> void:
	if rect.size.x <= 1.0 or rect.size.y <= 1.0:
		return
	var corner_px: float = float(radius) + 1.5
	draw_9slice_on(target, rect, ATLAS_FILL_X, corner_px, bg, true)
	draw_9slice_on(target, rect, ATLAS_BORDER_X, corner_px, border, false)
	if border_w >= 2:
		draw_9slice_on(target, rect.grow(-0.9), ATLAS_BORDER_X, maxf(corner_px - 0.9, 3.0), border, false)


func draw_solid_bar_on(target: CanvasItem, rect: Rect2, col: Color) -> void:
	if ui_atlas_tex == null or rect.size.x <= 0.1 or rect.size.y <= 0.1 or col.a <= 0.002:
		return
	target.draw_texture_rect_region(ui_atlas_tex, rect, ATLAS_WHITE_SRC, col)


func draw_circle_btn_on(target: CanvasItem, rect: Rect2, bg: Color, rim: Color, thick_rim: bool = false) -> void:
	if ui_atlas_tex == null or rect.size.x <= 1.0 or rect.size.y <= 1.0:
		return
	target.draw_texture_rect_region(ui_atlas_tex, rect, ATLAS_CIRCLE_SRC, bg)
	target.draw_texture_rect_region(ui_atlas_tex, rect, ATLAS_CIRCLE_RING_SRC, rim)
	if thick_rim:
		target.draw_texture_rect_region(ui_atlas_tex, rect.grow(-1.0), ATLAS_CIRCLE_RING_SRC, rim)


func begin_static() -> void:
	_building_dynamic_tris = false
	_tri_pts.clear()
	_tri_cols.clear()
	_tri_idx.clear()


func flush_static(canvas_item_rid: RID) -> void:
	if _tri_idx.size() >= 3:
		RenderingServer.canvas_item_add_triangle_array(canvas_item_rid, _tri_idx, _tri_pts, _tri_cols)


func begin_dynamic() -> void:
	_building_dynamic_tris = true
	_dyn_tri_pts.clear()
	_dyn_tri_cols.clear()
	_dyn_tri_idx.clear()


func flush_dynamic(canvas_item_rid: RID) -> void:
	_building_dynamic_tris = false
	if _dyn_tri_idx.size() >= 3:
		RenderingServer.canvas_item_add_triangle_array(canvas_item_rid, _dyn_tri_idx, _dyn_tri_pts, _dyn_tri_cols)


# --- Batched Triangle-Array Primitive Pushers (0 Heap Allocations, CoW-Safe) ---

func _v_count() -> int:
	return _dyn_tri_pts.size() if _building_dynamic_tris else _tri_pts.size()


func _v_push(p: Vector2, col: Color) -> void:
	if _building_dynamic_tris:
		_dyn_tri_pts.append(p)
		_dyn_tri_cols.append(col)
	else:
		_tri_pts.append(p)
		_tri_cols.append(col)


func _i_push3(a: int, b: int, c: int) -> void:
	if _building_dynamic_tris:
		_dyn_tri_idx.append(a)
		_dyn_tri_idx.append(b)
		_dyn_tri_idx.append(c)
	else:
		_tri_idx.append(a)
		_tri_idx.append(b)
		_tri_idx.append(c)


func push_quad(p0: Vector2, p1: Vector2, p2: Vector2, p3: Vector2, col: Color) -> void:
	var base: int = _v_count()
	_v_push(p0, col)
	_v_push(p1, col)
	_v_push(p2, col)
	_v_push(p3, col)
	_i_push3(base, base + 1, base + 2)
	_i_push3(base, base + 2, base + 3)


func push_tri(p0: Vector2, p1: Vector2, p2: Vector2, col: Color) -> void:
	var base: int = _v_count()
	_v_push(p0, col)
	_v_push(p1, col)
	_v_push(p2, col)
	_i_push3(base, base + 1, base + 2)


func push_seg(a: Vector2, b: Vector2, width: float, col: Color) -> void:
	var d: Vector2 = b - a
	var len_sq: float = d.length_squared()
	if len_sq < 0.0001:
		return
	var n: Vector2 = Vector2(-d.y, d.x) * (width * 0.5 / sqrt(len_sq))
	push_quad(a - n, b - n, b + n, a + n, col)


func push_polyline(pts: PackedVector2Array, width: float, col: Color) -> void:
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
		push_quad(a - ext - n, b + ext - n, b + ext + n, a - ext + n, col)


func push_rect_outline(rect: Rect2, width: float, col: Color) -> void:
	var x0: float = rect.position.x
	var y0: float = rect.position.y
	var x1: float = rect.end.x
	var y1: float = rect.end.y
	var hw: float = width * 0.5
	push_quad(Vector2(x0 - hw, y0 - hw), Vector2(x1 + hw, y0 - hw), Vector2(x1 + hw, y0 + hw), Vector2(x0 - hw, y0 + hw), col)
	push_quad(Vector2(x0 - hw, y1 - hw), Vector2(x1 + hw, y1 - hw), Vector2(x1 + hw, y1 + hw), Vector2(x0 - hw, y1 + hw), col)
	push_quad(Vector2(x0 - hw, y0 + hw), Vector2(x0 + hw, y0 + hw), Vector2(x0 + hw, y1 - hw), Vector2(x0 - hw, y1 - hw), col)
	push_quad(Vector2(x1 - hw, y0 + hw), Vector2(x1 + hw, y0 + hw), Vector2(x1 + hw, y1 - hw), Vector2(x1 - hw, y1 - hw), col)


func push_arc(c: Vector2, radius: float, a0: float, a1: float, segs: int, width: float, col: Color) -> void:
	var n: int = maxi(segs, 3)
	var r_in: float = maxf(0.1, radius - width * 0.5)
	var r_out: float = radius + width * 0.5
	var base: int = _v_count()
	for i: int in range(n + 1):
		var a: float = lerpf(a0, a1, float(i) / float(n))
		var dir: Vector2 = Vector2(cos(a), sin(a))
		_v_push(c + dir * r_in, col)
		_v_push(c + dir * r_out, col)
	for i: int in range(n):
		var v: int = base + i * 2
		_i_push3(v, v + 1, v + 3)
		_i_push3(v, v + 3, v + 2)


func push_disc(c: Vector2, radius: float, segs: int, col: Color) -> void:
	var n: int = maxi(segs, 6)
	var base: int = _v_count()
	_v_push(c, col)
	for i: int in range(n):
		var a: float = float(i) * (TAU / float(n))
		_v_push(c + Vector2(cos(a), sin(a)) * radius, col)
	for i: int in range(n):
		_i_push3(base, base + 1 + i, base + 1 + ((i + 1) % n))


# --- 7-Segment Digital LCD Speedometer ---

func push_7seg_speedometer(origin: Vector2, digit_w: float, digit_h: float, gap: float, speed_val: int, lit_col: Color, ghost_col: Color) -> void:
	@warning_ignore("integer_division")
	var d_h: int = (speed_val / 100) % 10
	@warning_ignore("integer_division")
	var d_t: int = (speed_val / 10) % 10
	var d_o: int = speed_val % 10
	_push_7seg_digit(origin, digit_w, digit_h, d_h if speed_val >= 100 else -1, lit_col, ghost_col)
	_push_7seg_digit(origin + Vector2(digit_w + gap, 0.0), digit_w, digit_h, d_t if speed_val >= 10 else -1, lit_col, ghost_col)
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

	_push_7seg_h_bar(x0 + slant + half_t + 1.0, x1 + slant - half_t - 1.0, pos.y + half_t, half_t, lit_col if (mask & 1) != 0 else ghost_col)
	_push_7seg_h_bar(x0 + slant * 0.5 + half_t + 1.0, x1 + slant * 0.5 - half_t - 1.0, mid_y, half_t, lit_col if (mask & 64) != 0 else ghost_col)
	_push_7seg_h_bar(x0 + half_t + 1.0, x1 - half_t - 1.0, bot_y - half_t, half_t, lit_col if (mask & 8) != 0 else ghost_col)

	_push_7seg_v_bar(x0 + slant + half_t, x0 + slant * 0.5 + half_t, pos.y + t + 0.6, mid_y - half_t - 0.6, half_t, lit_col if (mask & 32) != 0 else ghost_col)
	_push_7seg_v_bar(x1 + slant - half_t, x1 + slant * 0.5 - half_t, pos.y + t + 0.6, mid_y - half_t - 0.6, half_t, lit_col if (mask & 2) != 0 else ghost_col)
	_push_7seg_v_bar(x0 + slant * 0.5 + half_t, x0 + half_t, mid_y + half_t + 0.6, bot_y - t - 0.6, half_t, lit_col if (mask & 16) != 0 else ghost_col)
	_push_7seg_v_bar(x1 + slant * 0.5 - half_t, x1 - half_t, mid_y + half_t + 0.6, bot_y - t - 0.6, half_t, lit_col if (mask & 4) != 0 else ghost_col)


func _push_7seg_h_bar(xl: float, xr: float, yc: float, ht: float, col: Color) -> void:
	if xr - xl <= ht * 2.0:
		return
	var p_tl: Vector2 = Vector2(xl + ht, yc - ht)
	var p_tr: Vector2 = Vector2(xr - ht, yc - ht)
	var p_br: Vector2 = Vector2(xr - ht, yc + ht)
	var p_bl: Vector2 = Vector2(xl + ht, yc + ht)
	push_quad(p_tl, p_tr, p_br, p_bl, col)
	push_tri(Vector2(xl, yc), p_tl, p_bl, col)
	push_tri(Vector2(xr, yc), p_br, p_tr, col)


func _push_7seg_v_bar(x_top: float, x_bot: float, yt: float, yb: float, ht: float, col: Color) -> void:
	if yb - yt <= ht * 2.0:
		return
	var x_ti: float = lerpf(x_top, x_bot, ht / (yb - yt))
	var x_bi: float = lerpf(x_bot, x_top, ht / (yb - yt))
	var p_tl: Vector2 = Vector2(x_ti - ht, yt + ht)
	var p_tr: Vector2 = Vector2(x_ti + ht, yt + ht)
	var p_br: Vector2 = Vector2(x_bi + ht, yb - ht)
	var p_bl: Vector2 = Vector2(x_bi - ht, yb - ht)
	push_quad(p_tl, p_tr, p_br, p_bl, col)
	push_tri(Vector2(x_top, yt), p_tr, p_tl, col)
	push_tri(Vector2(x_bot, yb), p_bl, p_br, col)


# --- 0-Emoji Batched Vector Icon Library ---

func push_icon(rect: Rect2, icon_name: String, col: Color, width_scale: float = 1.0) -> void:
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
			push_quad(Vector2(c.x - dx - hbw, c.y - hbh), Vector2(c.x - dx + hbw, c.y - hbh), Vector2(c.x - dx + hbw, c.y + hbh), Vector2(c.x - dx - hbw, c.y + hbh), col)
			push_quad(Vector2(c.x + dx - hbw, c.y - hbh), Vector2(c.x + dx + hbw, c.y - hbh), Vector2(c.x + dx + hbw, c.y + hbh), Vector2(c.x + dx - hbw, c.y + hbh), col)
		"eye_open", "eye_slash":
			push_arc(c + Vector2(0.0, r * 0.64), r * 1.12, -PI * 0.80, -PI * 0.20, 10, w, col)
			push_arc(c + Vector2(0.0, -r * 0.64), r * 1.12, PI * 0.20, PI * 0.80, 10, w, col)
			push_arc(c, r * 0.34, 0.0, TAU, 12, w * 0.9, col)
			push_disc(c, r * 0.16, 8, col)
			if icon_name == "eye_slash":
				push_seg(c + Vector2(-r * 0.82, r * 0.72), c + Vector2(r * 0.82, -r * 0.72), w * 1.18, col)
		"air_gauge":
			push_arc(c, r * 0.86, PI * 0.78, TAU + PI * 0.22, 14, w, col)
			var n_a: float = -PI * 0.22
			push_seg(c, c + Vector2(cos(n_a), sin(n_a)) * (r * 0.66), w * 1.05, col)
			push_disc(c, r * 0.18, 8, col)
		"fuel":
			push_rect_outline(Rect2(c + Vector2(-r * 0.72, -r * 0.78), Vector2(r * 0.96, r * 1.56)), w, col)
			push_rect_outline(Rect2(c + Vector2(-r * 0.52, -r * 0.56), Vector2(r * 0.56, r * 0.42)), w * 0.82, col)
			push_polyline(PackedVector2Array([
				c + Vector2(r * 0.24, -r * 0.16), c + Vector2(r * 0.58, -r * 0.16),
				c + Vector2(r * 0.58, r * 0.48), c + Vector2(r * 0.82, r * 0.48),
				c + Vector2(r * 0.82, -r * 0.44),
			]), w * 0.85, col)
		"mirror":
			push_rect_outline(Rect2(c + Vector2(-r * 0.32, -r * 0.76), Vector2(r * 1.02, r * 1.52)), w, col)
			push_polyline(PackedVector2Array([
				c + Vector2(-r * 0.92, -r * 0.44), c + Vector2(-r * 0.54, -r * 0.44), c + Vector2(-r * 0.32, -r * 0.22),
			]), w, col)
			push_seg(c + Vector2(-r * 0.92, r * 0.36), c + Vector2(-r * 0.32, r * 0.36), w * 0.9, col)
			push_seg(c + Vector2(-r * 0.08, -r * 0.42), c + Vector2(r * 0.38, -r * 0.04), w * 0.78, col)
		"grid_drawer":
			var dr: float = maxf(1.6, r * 0.20)
			for row: int in range(2):
				var py: float = c.y + (float(row) - 0.5) * (r * 0.82)
				for ci: int in range(3):
					push_disc(Vector2(c.x + (float(ci) - 1.0) * (r * 0.60), py), dr, 8, col)
		"dots_drawer":
			var dr: float = maxf(1.8, r * 0.22)
			for i: int in range(-1, 2):
				push_disc(c + Vector2(float(i) * (r * 0.64), 0.0), dr, 8, col)
		"chevron_left":
			push_tri(c + Vector2(-r * 0.62, 0.0), c + Vector2(r * 0.46, -r * 0.66), c + Vector2(r * 0.46, r * 0.66), col)
		"chevron_right":
			push_tri(c + Vector2(r * 0.62, 0.0), c + Vector2(-r * 0.46, r * 0.66), c + Vector2(-r * 0.46, -r * 0.66), col)
		"zoom_in":
			push_seg(c + Vector2(-r * 0.68, 0.0), c + Vector2(r * 0.68, 0.0), w * 1.25, col)
			push_seg(c + Vector2(0.0, -r * 0.68), c + Vector2(0.0, r * 0.68), w * 1.25, col)
		"zoom_out":
			push_seg(c + Vector2(-r * 0.68, 0.0), c + Vector2(r * 0.68, 0.0), w * 1.25, col)
		"arrow_left":
			_push_icon_arrow(c, r, col, w, -1.0)
		"arrow_right":
			_push_icon_arrow(c, r, col, w, 1.0)
		"gyro":
			var half: Vector2 = Vector2(r * 0.56, r * 0.34)
			var ang: float = -0.26
			push_polyline(PackedVector2Array([
				c + Vector2(-half.x, -half.y).rotated(ang), c + Vector2(half.x, -half.y).rotated(ang),
				c + Vector2(half.x, half.y).rotated(ang), c + Vector2(-half.x, half.y).rotated(ang),
				c + Vector2(-half.x, -half.y).rotated(ang),
			]), w, col)
			push_arc(c, r * 0.94, PI * 0.72, PI * 1.28, 8, w * 0.85, col)
			push_arc(c, r * 0.94, -PI * 0.28, PI * 0.28, 8, w * 0.85, col)
			push_disc(c, r * 0.12, 8, col)
		"camera":
			push_rect_outline(Rect2(c + Vector2(-r * 0.92, -r * 0.44), Vector2(r * 1.84, r * 1.16)), w, col)
			push_polyline(PackedVector2Array([
				c + Vector2(-r * 0.45, -r * 0.44), c + Vector2(-r * 0.28, -r * 0.76),
				c + Vector2(r * 0.28, -r * 0.76), c + Vector2(r * 0.45, -r * 0.44),
			]), w, col)
			push_arc(c + Vector2(0.0, r * 0.14), r * 0.36, 0.0, TAU, 14, w, col)
			push_disc(c + Vector2(r * 0.58, -r * 0.20), r * 0.10, 8, col)
		"headlight":
			_push_icon_headlight(c, r, col, w, false)
		"high_beam":
			_push_icon_headlight(c, r, col, w, true)
		"hazard":
			push_polyline(PackedVector2Array([
				c + Vector2(0.0, -r * 0.86), c + Vector2(r * 0.92, r * 0.72),
				c + Vector2(-r * 0.92, r * 0.72), c + Vector2(0.0, -r * 0.86),
			]), w, col)
			push_polyline(PackedVector2Array([
				c + Vector2(0.0, -r * 0.36), c + Vector2(r * 0.44, r * 0.44),
				c + Vector2(-r * 0.44, r * 0.44), c + Vector2(0.0, -r * 0.36),
			]), w * 0.85, col)
		"wiper":
			var pivot: Vector2 = c + Vector2(0.0, r * 0.62)
			push_arc(pivot, r * 1.15, -PI * 0.82, -PI * 0.18, 12, w, col)
			push_arc(pivot, r * 0.46, -PI * 0.82, -PI * 0.18, 8, w * 0.8, col)
			push_seg(pivot, pivot + Vector2(r * 0.56, -r * 1.06), w * 1.1, col)
			push_disc(pivot, r * 0.15, 8, col)
		"door_front":
			push_rect_outline(Rect2(c + Vector2(-r * 0.72, -r * 0.82), Vector2(r * 1.44, r * 1.64)), w, col)
			push_seg(c + Vector2(-r * 0.08, -r * 0.82), c + Vector2(-r * 0.08, r * 0.82), w * 0.85, col)
			push_rect_outline(Rect2(c + Vector2(-r * 0.54, -r * 0.60), Vector2(r * 0.32, r * 0.62)), w * 0.78, col)
			push_seg(c + Vector2(r * 0.14, 0.0), c + Vector2(r * 0.56, 0.0), w * 0.9, col)
			push_polyline(PackedVector2Array([
				c + Vector2(r * 0.36, -r * 0.22), c + Vector2(r * 0.56, 0.0), c + Vector2(r * 0.36, r * 0.22),
			]), w * 0.9, col)
		"luggage":
			push_rect_outline(Rect2(c + Vector2(-r * 0.84, -r * 0.40), Vector2(r * 1.68, r * 1.14)), w, col)
			push_polyline(PackedVector2Array([
				c + Vector2(-r * 0.34, -r * 0.40), c + Vector2(-r * 0.34, -r * 0.78),
				c + Vector2(r * 0.34, -r * 0.78), c + Vector2(r * 0.34, -r * 0.40),
			]), w * 0.9, col)
			push_seg(c + Vector2(-r * 0.32, -r * 0.40), c + Vector2(-r * 0.32, r * 0.74), w * 0.8, col)
			push_seg(c + Vector2(r * 0.32, -r * 0.40), c + Vector2(r * 0.32, r * 0.74), w * 0.8, col)
		"kneel":
			push_rect_outline(Rect2(c + Vector2(-r * 0.84, -r * 0.78), Vector2(r * 1.68, r * 0.72)), w, col)
			push_seg(c + Vector2(-r * 0.92, r * 0.78), c + Vector2(r * 0.92, r * 0.78), w * 0.9, col)
			push_seg(c + Vector2(0.0, 0.0), c + Vector2(0.0, r * 0.62), w * 1.05, col)
			push_polyline(PackedVector2Array([
				c + Vector2(-r * 0.34, r * 0.30), c + Vector2(0.0, r * 0.64), c + Vector2(r * 0.34, r * 0.30),
			]), w * 1.05, col)
		"quick_look":
			var arc_c: Vector2 = c + Vector2(0.0, r * 0.28)
			push_arc(arc_c, r * 0.76, -PI * 0.92, -PI * 0.14, 12, w * 1.1, col)
			var tip: Vector2 = arc_c + Vector2(cos(-PI * 0.14), sin(-PI * 0.14)) * (r * 0.76)
			push_polyline(PackedVector2Array([
				tip + Vector2(-r * 0.38, -r * 0.18), tip, tip + Vector2(-r * 0.08, -r * 0.42),
			]), w * 1.1, col)
			push_disc(c + Vector2(-r * 0.54, r * 0.36), r * 0.15, 8, col)
		"horn":
			push_quad(c + Vector2(-r * 0.82, -r * 0.16), c + Vector2(-r * 0.16, -r * 0.18), c + Vector2(-r * 0.16, r * 0.18), c + Vector2(-r * 0.82, r * 0.16), col)
			push_quad(c + Vector2(-r * 0.16, -r * 0.18), c + Vector2(r * 0.42, -r * 0.62), c + Vector2(r * 0.42, r * 0.62), c + Vector2(-r * 0.16, r * 0.18), col)
			push_arc(c + Vector2(r * 0.42, 0.0), r * 0.34, -0.78, 0.78, 8, w * 0.95, col)
			push_arc(c + Vector2(r * 0.42, 0.0), r * 0.62, -0.78, 0.78, 10, w * 0.90, col)
		"retarder":
			push_arc(c, r * 0.56, 0.0, TAU, 16, w, col)
			push_arc(c, r * 0.94, -PI * 0.34, PI * 0.34, 8, w * 1.15, col)
			push_arc(c, r * 0.94, PI * 0.66, PI * 1.34, 8, w * 1.15, col)
			for i: int in range(3):
				var a: float = float(i) * (TAU / 3.0) - PI * 0.5
				push_seg(c, c + Vector2(cos(a), sin(a)) * (r * 0.50), w * 0.85, col)
			push_disc(c, r * 0.15, 8, col)
		"parking_brake":
			push_arc(c, r * 0.66, 0.0, TAU, 16, w * 0.95, col)
			push_arc(c, r * 0.98, -PI * 0.32, PI * 0.32, 8, w * 1.1, col)
			push_arc(c, r * 0.98, PI * 0.68, PI * 1.32, 8, w * 1.1, col)
			var x_l: float = c.x - r * 0.18
			push_seg(Vector2(x_l, c.y + r * 0.36), Vector2(x_l, c.y - r * 0.36), w * 1.1, col)
			push_seg(Vector2(x_l, c.y - r * 0.36), Vector2(c.x + r * 0.10, c.y - r * 0.36), w * 1.1, col)
			push_seg(Vector2(x_l, c.y + r * 0.02), Vector2(c.x + r * 0.10, c.y + r * 0.02), w * 1.1, col)
			push_arc(Vector2(c.x + r * 0.10, c.y - r * 0.17), r * 0.19, -PI * 0.5, PI * 0.5, 8, w * 1.1, col)
		"rescue":
			push_arc(c, r * 0.74, -PI * 0.25, PI * 1.35, 16, w * 1.05, col)
			var tip: Vector2 = c + Vector2(cos(-PI * 0.25), sin(-PI * 0.25)) * (r * 0.74)
			push_polyline(PackedVector2Array([
				tip + Vector2(-r * 0.36, -r * 0.06), tip, tip + Vector2(r * 0.04, -r * 0.38),
			]), w * 1.05, col)
			push_seg(c + Vector2(0.0, r * 0.28), c + Vector2(0.0, -r * 0.26), w * 0.9, col)
			push_polyline(PackedVector2Array([
				c + Vector2(-r * 0.20, -r * 0.06), c + Vector2(0.0, -r * 0.26), c + Vector2(r * 0.20, -r * 0.06),
			]), w * 0.9, col)
		"telemetry":
			push_rect_outline(Rect2(c + Vector2(-r * 0.88, -r * 0.74), Vector2(r * 1.76, r * 1.48)), w * 0.9, col)
			push_polyline(PackedVector2Array([
				c + Vector2(-r * 0.68, r * 0.18), c + Vector2(-r * 0.34, r * 0.18),
				c + Vector2(-r * 0.16, -r * 0.44), c + Vector2(r * 0.08, r * 0.42),
				c + Vector2(r * 0.30, -r * 0.18), c + Vector2(r * 0.68, -r * 0.18),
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
			push_arc(c, r * 0.75, 0.0, TAU, 14, w, col)


func _push_icon_arrow(c: Vector2, r: float, col: Color, w: float, dir: float) -> void:
	var tip: Vector2 = c + Vector2(dir * r * 0.85, 0.0)
	var tail: Vector2 = c + Vector2(-dir * r * 0.80, 0.0)
	push_seg(tail, tip, w * 1.15, col)
	push_polyline(PackedVector2Array([
		c + Vector2(dir * r * 0.12, -r * 0.68), tip, c + Vector2(dir * r * 0.12, r * 0.68),
	]), w * 1.15, col)


func _push_icon_headlight(c: Vector2, r: float, col: Color, w: float, high: bool) -> void:
	var lamp_c: Vector2 = c + Vector2(r * 0.12, 0.0)
	push_arc(lamp_c, r * 0.62, -PI * 0.5, PI * 0.5, 10, w, col)
	push_seg(lamp_c + Vector2(0.0, -r * 0.62), lamp_c + Vector2(0.0, r * 0.62), w, col)
	var ray_count: int = 4 if high else 3
	for i: int in range(ray_count):
		var frac: float = (float(i) / float(ray_count - 1)) * 2.0 - 1.0
		var y0: float = frac * r * 0.48
		var dy: float = 0.0 if high else r * 0.28
		push_seg(c + Vector2(-r * 0.14, y0), c + Vector2(-r * 0.92, y0 + dy), w * 0.92, col)


func _push_icon_turn(c: Vector2, r: float, col: Color, dir: float) -> void:
	push_quad(
		c + Vector2(-dir * r * 0.82, -r * 0.30),
		c + Vector2(dir * r * 0.04, -r * 0.30),
		c + Vector2(dir * r * 0.04, r * 0.30),
		c + Vector2(-dir * r * 0.82, r * 0.30),
		col
	)
	push_tri(
		c + Vector2(dir * r * 0.04, -r * 0.72),
		c + Vector2(dir * r * 0.88, 0.0),
		c + Vector2(dir * r * 0.04, r * 0.72),
		col
	)


func _push_icon_gear_shift(c: Vector2, r: float, col: Color, w: float, y_dir: float) -> void:
	for offset_idx: int in range(2):
		var y_off: float = (float(offset_idx) - 0.5) * r * 0.62
		var apex: Vector2 = c + Vector2(0.0, y_off + y_dir * r * 0.32)
		push_polyline(PackedVector2Array([
			c + Vector2(-r * 0.62, y_off - y_dir * r * 0.20), apex, c + Vector2(r * 0.62, y_off - y_dir * r * 0.20),
		]), w * 1.15, col)
