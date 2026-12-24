extends RefCounted

# Procedural 160x32 SDF UI Atlas, 9-Slice Sculpted Skin & HD Icon Atlas Batcher,
# Dual-Layer Triangle Array Batcher & 7-Segment LCD Digit Renderer (v0.1.18)
# Groups all skinned cards, borderless glass discs & 40-slot Retina HD icons by texture
# so the entire 2-layer DrivingHUD stays ultra-lean (<= 24 HUD DC, 0 per-frame heap allocs).

const ATLAS_TILE_SIZE: float = 32.0
const ATLAS_SLICE_MARGIN: float = 10.0
const ATLAS_FILL_X: float = 0.0
const ATLAS_BORDER_X: float = 32.0
const ATLAS_CIRCLE_SRC: Rect2 = Rect2(64.0, 0.0, 32.0, 32.0)
const ATLAS_WHITE_SRC: Rect2 = Rect2(104.0, 8.0, 16.0, 16.0)
const ATLAS_CIRCLE_RING_SRC: Rect2 = Rect2(128.0, 0.0, 32.0, 32.0)

const DISC_IDLE: int = 0
const DISC_ACTIVE: int = 1
const DISC_DANGER: int = 2

# BUSSID Industrial Charcoal + Warm Amber + Crimson Palette (ZERO navy-cyan)
const COL_CHARCOAL_BG: Color = Color(0.071, 0.082, 0.102, 0.78)
const COL_STRIP_BG: Color = Color(0.068, 0.078, 0.098, 0.84)
const COL_MAP_BG: Color = Color(0.082, 0.094, 0.114, 0.84)
const COL_MAP_HDR: Color = Color(0.14, 0.16, 0.20, 0.62)
const COL_RIM_IDLE: Color = Color(0.60, 0.64, 0.70, 0.36)
const COL_RIM_SUBTLE: Color = Color(0.46, 0.50, 0.56, 0.28)
const COL_AMBER: Color = Color(0.941, 0.510, 0.0, 0.94)
const COL_AMBER_HI: Color = Color(1.0, 0.64, 0.16, 1.0)
const COL_AMBER_DEEP: Color = Color(0.56, 0.29, 0.02, 0.92)
const COL_CRIMSON: Color = Color(0.851, 0.169, 0.169, 0.94)
const COL_CRIMSON_HI: Color = Color(1.0, 0.34, 0.30, 1.0)
const COL_CRIMSON_DEEP: Color = Color(0.54, 0.10, 0.10, 0.92)
const COL_WHITE: Color = Color(0.97, 0.98, 0.99, 1.0)
const COL_MUTED: Color = Color(0.76, 0.79, 0.84, 1.0)
const COL_GOLD: Color = Color(1.0, 0.82, 0.28, 1.0)
const COL_GOOD: Color = Color(0.42, 0.88, 0.38, 1.0)

# 7-segment bitmasks: bit0=a(top), bit1=b(TR), bit2=c(BR), bit3=d(bot), bit4=e(BL), bit5=f(TL), bit6=g(mid)
const SEVEN_SEG_MASKS: Array[int] = [63, 6, 91, 79, 102, 109, 125, 7, 127, 111]

var ui_atlas_tex: ImageTexture = null
var tex_disc_idle: Texture2D = null
var tex_disc_active: Texture2D = null
var tex_disc_danger: Texture2D = null
var tex_glass_card: Texture2D = null
var tex_pedal_pad: Texture2D = null
var tex_btn_amber: Texture2D = null
var tex_btn_crimson: Texture2D = null
var tex_icon_atlas: Texture2D = null

# Reusable texture-sorted batch queues (zero per-frame heap allocations)
var _q_glass_r: Array[Rect2] = []
var _q_glass_c: Array[Color] = []
var _q_pad_r: Array[Rect2] = []
var _q_pad_c: Array[Color] = []
var _q_amber_r: Array[Rect2] = []
var _q_amber_c: Array[Color] = []
var _q_crim_r: Array[Rect2] = []
var _q_crim_c: Array[Color] = []
var _q_disc0_r: Array[Rect2] = []
var _q_disc0_c: Array[Color] = []
var _q_disc1_r: Array[Rect2] = []
var _q_disc1_c: Array[Color] = []
var _q_disc2_r: Array[Rect2] = []
var _q_disc2_c: Array[Color] = []
var _q_icon_dst: Array[Rect2] = []
var _q_icon_src: Array[Rect2] = []
var _q_icon_col: Array[Color] = []

var _tri_pts: PackedVector2Array = PackedVector2Array()
var _tri_cols: PackedColorArray = PackedColorArray()
var _tri_idx: PackedInt32Array = PackedInt32Array()

var _dyn_tri_pts: PackedVector2Array = PackedVector2Array()
var _dyn_tri_cols: PackedColorArray = PackedColorArray()
var _dyn_tri_idx: PackedInt32Array = PackedInt32Array()
var _building_dynamic_tris: bool = false


func build_atlas() -> void:
	# 160x32 5-tile SDF UI atlas (20 KB RGBA8) for smooth solid bars & fallbacks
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
	load_skins()


func load_skins() -> void:
	tex_disc_idle = GameTheme.get_skin_texture("skin_hud_disc.png")
	tex_disc_active = GameTheme.get_skin_texture("skin_hud_disc_active.png")
	tex_disc_danger = GameTheme.get_skin_texture("skin_hud_disc_danger.png")
	tex_glass_card = GameTheme.get_skin_texture("skin_hud_glass_card.png")
	tex_pedal_pad = GameTheme.get_skin_texture("skin_hud_pedal_pad.png")
	tex_btn_amber = GameTheme.get_skin_texture("skin_btn_amber.png")
	tex_btn_crimson = GameTheme.get_skin_texture("skin_btn_crimson.png")
	tex_icon_atlas = GameTheme.get_icon_atlas()


func cleanup() -> void:
	ui_atlas_tex = null
	tex_disc_idle = null
	tex_disc_active = null
	tex_disc_danger = null
	tex_glass_card = null
	tex_pedal_pad = null
	tex_btn_amber = null
	tex_btn_crimson = null
	tex_icon_atlas = null
	begin_skins()
	_tri_pts.clear()
	_tri_cols.clear()
	_tri_idx.clear()
	_dyn_tri_pts.clear()
	_dyn_tri_cols.clear()
	_dyn_tri_idx.clear()


func mod_a(col: Color, alpha_mult: float) -> Color:
	return Color(col.r, col.g, col.b, col.a * alpha_mult)


# --- Batched 9-Slice Sculpted Skins, Borderless Discs & Retina HD Icon Atlas ---

func begin_skins() -> void:
	_q_glass_r.clear()
	_q_glass_c.clear()
	_q_pad_r.clear()
	_q_pad_c.clear()
	_q_amber_r.clear()
	_q_amber_c.clear()
	_q_crim_r.clear()
	_q_crim_c.clear()
	_q_disc0_r.clear()
	_q_disc0_c.clear()
	_q_disc1_r.clear()
	_q_disc1_c.clear()
	_q_disc2_r.clear()
	_q_disc2_c.clear()
	_q_icon_dst.clear()
	_q_icon_src.clear()
	_q_icon_col.clear()


func queue_glass_card(rect: Rect2, col: Color = Color.WHITE) -> void:
	if rect.size.x > 1.0 and rect.size.y > 1.0 and col.a > 0.002:
		_q_glass_r.append(rect)
		_q_glass_c.append(col)


func queue_pedal_pad(rect: Rect2, col: Color = Color.WHITE) -> void:
	if rect.size.x > 1.0 and rect.size.y > 1.0 and col.a > 0.002:
		_q_pad_r.append(rect)
		_q_pad_c.append(col)


func queue_amber_tile(rect: Rect2, col: Color = Color.WHITE) -> void:
	if rect.size.x > 1.0 and rect.size.y > 1.0 and col.a > 0.002:
		_q_amber_r.append(rect)
		_q_amber_c.append(col)


func queue_crimson_tile(rect: Rect2, col: Color = Color.WHITE) -> void:
	if rect.size.x > 1.0 and rect.size.y > 1.0 and col.a > 0.002:
		_q_crim_r.append(rect)
		_q_crim_c.append(col)


func queue_disc(rect: Rect2, variant: int = DISC_IDLE, col: Color = Color.WHITE) -> void:
	if rect.size.x <= 1.0 or rect.size.y <= 1.0 or col.a <= 0.002:
		return
	match variant:
		DISC_ACTIVE:
			_q_disc1_r.append(rect)
			_q_disc1_c.append(col)
		DISC_DANGER:
			_q_disc2_r.append(rect)
			_q_disc2_c.append(col)
		_:
			_q_disc0_r.append(rect)
			_q_disc0_c.append(col)


func queue_atlas_icon(rect: Rect2, icon_name: String, col: Color = COL_WHITE) -> void:
	if tex_icon_atlas == null or rect.size.x <= 1.0 or rect.size.y <= 1.0 or col.a <= 0.002:
		return
	var reg: Rect2 = GameTheme.get_icon_region(icon_name)
	if reg.size.x <= 0.0:
		return
	_q_icon_dst.append(rect)
	_q_icon_src.append(reg)
	_q_icon_col.append(col)


func queue_disc_icon(disc_rect: Rect2, icon_name: String, col: Color = COL_WHITE, has_bottom_badge: bool = false, icon_scale: float = 0.0) -> void:
	if disc_rect.size.x <= 2.0 or disc_rect.size.y <= 2.0:
		return
	var side: float = minf(disc_rect.size.x, disc_rect.size.y)
	var frac: float = icon_scale if icon_scale > 0.01 else (0.50 if has_bottom_badge else 0.58)
	var sz: float = side * frac
	var cx: float = disc_rect.position.x + (disc_rect.size.x - sz) * 0.5
	var cy_off: float = (-side * 0.09) if has_bottom_badge else 0.0
	var cy: float = disc_rect.position.y + (disc_rect.size.y - sz) * 0.5 + cy_off
	queue_atlas_icon(Rect2(cx, cy, sz, sz), icon_name, col)


func draw_tex_9slice_on(target: CanvasItem, tex: Texture2D, rect: Rect2, src_margin: float, dst_margin: float, col: Color, expand_px: float = 2.0) -> void:
	if tex == null or rect.size.x <= 1.0 or rect.size.y <= 1.0 or col.a <= 0.002:
		return
	var r: Rect2 = rect.grow(expand_px) if expand_px > 0.0 else rect
	var tw: float = float(tex.get_width())
	var th: float = float(tex.get_height())
	var smx: float = minf(src_margin, tw * 0.45)
	var smy: float = minf(src_margin, th * 0.45)
	var dm: float = minf(dst_margin, minf(r.size.x * 0.48, r.size.y * 0.48))
	var mid_w: float = maxf(0.0, r.size.x - dm * 2.0)
	var mid_h: float = maxf(0.0, r.size.y - dm * 2.0)
	var x0: float = r.position.x
	var x1: float = x0 + dm
	var x2: float = r.end.x - dm
	var y0: float = r.position.y
	var y1: float = y0 + dm
	var y2: float = r.end.y - dm
	var smw: float = maxf(1.0, tw - smx * 2.0)
	var smh: float = maxf(1.0, th - smy * 2.0)

	target.draw_texture_rect_region(tex, Rect2(x0, y0, dm, dm), Rect2(0.0, 0.0, smx, smy), col)
	target.draw_texture_rect_region(tex, Rect2(x2, y0, dm, dm), Rect2(tw - smx, 0.0, smx, smy), col)
	target.draw_texture_rect_region(tex, Rect2(x0, y2, dm, dm), Rect2(0.0, th - smy, smx, smy), col)
	target.draw_texture_rect_region(tex, Rect2(x2, y2, dm, dm), Rect2(tw - smx, th - smy, smx, smy), col)
	if mid_w > 0.2:
		target.draw_texture_rect_region(tex, Rect2(x1, y0, mid_w, dm), Rect2(smx, 0.0, smw, smy), col)
		target.draw_texture_rect_region(tex, Rect2(x1, y2, mid_w, dm), Rect2(smx, th - smy, smw, smy), col)
	if mid_h > 0.2:
		target.draw_texture_rect_region(tex, Rect2(x0, y1, dm, mid_h), Rect2(0.0, smy, smx, smh), col)
		target.draw_texture_rect_region(tex, Rect2(x2, y1, dm, mid_h), Rect2(tw - smx, smy, smx, smh), col)
	if mid_w > 0.2 and mid_h > 0.2:
		target.draw_texture_rect_region(tex, Rect2(x1, y1, mid_w, mid_h), Rect2(smx, smy, smw, smh), col)


func flush_skinned_bases(target: CanvasItem) -> void:
	for i: int in range(_q_glass_r.size()):
		if tex_glass_card != null:
			draw_tex_9slice_on(target, tex_glass_card, _q_glass_r[i], 18.0, 14.0, _q_glass_c[i], 2.0)
		else:
			draw_box_on(target, _q_glass_r[i], mod_a(COL_STRIP_BG, _q_glass_c[i].a), mod_a(COL_RIM_SUBTLE, _q_glass_c[i].a), 10, 1)
	for i: int in range(_q_pad_r.size()):
		if tex_pedal_pad != null:
			draw_tex_9slice_on(target, tex_pedal_pad, _q_pad_r[i], 22.0, 18.0, _q_pad_c[i], 2.0)
		else:
			draw_box_on(target, _q_pad_r[i], mod_a(COL_CHARCOAL_BG, _q_pad_c[i].a), mod_a(COL_RIM_SUBTLE, _q_pad_c[i].a), 12, 1)
	for i: int in range(_q_amber_r.size()):
		if tex_btn_amber != null:
			draw_tex_9slice_on(target, tex_btn_amber, _q_amber_r[i], 16.0, 12.0, _q_amber_c[i], 2.0)
		else:
			draw_box_on(target, _q_amber_r[i], mod_a(COL_AMBER, _q_amber_c[i].a), mod_a(COL_AMBER_HI, _q_amber_c[i].a), 9, 1)
	for i: int in range(_q_crim_r.size()):
		if tex_btn_crimson != null:
			draw_tex_9slice_on(target, tex_btn_crimson, _q_crim_r[i], 16.0, 12.0, _q_crim_c[i], 2.0)
		else:
			draw_box_on(target, _q_crim_r[i], mod_a(COL_CRIMSON, _q_crim_c[i].a), mod_a(COL_CRIMSON_HI, _q_crim_c[i].a), 9, 1)
	for i: int in range(_q_disc0_r.size()):
		var dr: Rect2 = _q_disc0_r[i]
		if tex_disc_idle != null:
			target.draw_texture_rect(tex_disc_idle, dr.grow(dr.size.x * 0.045), false, _q_disc0_c[i])
		else:
			draw_circle_btn_on(target, dr, mod_a(COL_CHARCOAL_BG, _q_disc0_c[i].a), mod_a(COL_RIM_SUBTLE, _q_disc0_c[i].a), false)
	for i: int in range(_q_disc1_r.size()):
		var dr: Rect2 = _q_disc1_r[i]
		if tex_disc_active != null:
			target.draw_texture_rect(tex_disc_active, dr.grow(dr.size.x * 0.06), false, _q_disc1_c[i])
		else:
			draw_circle_btn_on(target, dr, mod_a(COL_AMBER, _q_disc1_c[i].a), mod_a(COL_AMBER_HI, _q_disc1_c[i].a), false)
	for i: int in range(_q_disc2_r.size()):
		var dr: Rect2 = _q_disc2_r[i]
		if tex_disc_danger != null:
			target.draw_texture_rect(tex_disc_danger, dr.grow(dr.size.x * 0.06), false, _q_disc2_c[i])
		else:
			draw_circle_btn_on(target, dr, mod_a(COL_CRIMSON, _q_disc2_c[i].a), mod_a(COL_CRIMSON_HI, _q_disc2_c[i].a), false)


func flush_atlas_icons(target: CanvasItem) -> void:
	if tex_icon_atlas == null:
		return
	for i: int in range(_q_icon_dst.size()):
		target.draw_texture_rect_region(tex_icon_atlas, _q_icon_dst[i], _q_icon_src[i], _q_icon_col[i])


# --- Procedural SDF Fallbacks & Solid Bars (1 Batched Atlas Texture) ---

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
	if border.a > 0.002 and border_w > 0:
		draw_9slice_on(target, rect, ATLAS_BORDER_X, corner_px, border, false)
		if border_w >= 2:
			draw_9slice_on(target, rect.grow(-0.9), ATLAS_BORDER_X, maxf(corner_px - 0.9, 3.0), border, false)


func draw_rounded_fill_on(target: CanvasItem, rect: Rect2, col: Color, radius: float = 8.0) -> void:
	if rect.size.x <= 1.0 or rect.size.y <= 1.0 or col.a <= 0.002:
		return
	draw_9slice_on(target, rect, ATLAS_FILL_X, radius, col, true)


func draw_solid_bar_on(target: CanvasItem, rect: Rect2, col: Color) -> void:
	if ui_atlas_tex == null or rect.size.x <= 0.1 or rect.size.y <= 0.1 or col.a <= 0.002:
		return
	target.draw_texture_rect_region(ui_atlas_tex, rect, ATLAS_WHITE_SRC, col)


func draw_circle_btn_on(target: CanvasItem, rect: Rect2, bg: Color, rim: Color, thick_rim: bool = false) -> void:
	if ui_atlas_tex == null or rect.size.x <= 1.0 or rect.size.y <= 1.0:
		return
	target.draw_texture_rect_region(ui_atlas_tex, rect, ATLAS_CIRCLE_SRC, bg)
	if rim.a > 0.002:
		target.draw_texture_rect_region(ui_atlas_tex, rect, ATLAS_CIRCLE_RING_SRC, rim)
		if thick_rim:
			target.draw_texture_rect_region(ui_atlas_tex, rect.grow(-1.0), ATLAS_CIRCLE_RING_SRC, rim)


# --- Dual-Layer Batched Triangle-Array Primitive Pushers ---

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
	var t: float = maxf(2.8, w * 0.165)
	var half_t: float = t * 0.5
	var slant: float = 2.4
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


func push_chevron(rect: Rect2, facing_right: bool, col: Color) -> void:
	var side: float = minf(rect.size.x, rect.size.y)
	if side <= 2.0:
		return
	var c: Vector2 = rect.position + rect.size * 0.5
	var r: float = side * 0.36
	if facing_right:
		push_tri(c + Vector2(r * 0.65, 0.0), c + Vector2(-r * 0.45, r * 0.68), c + Vector2(-r * 0.45, -r * 0.68), col)
	else:
		push_tri(c + Vector2(-r * 0.65, 0.0), c + Vector2(r * 0.45, -r * 0.68), c + Vector2(r * 0.45, r * 0.68), col)
