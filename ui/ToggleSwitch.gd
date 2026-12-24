class_name ToggleSwitch
extends Button

# Smooth Commercial Mobile Toggle Switch Control (v0.1.18)
# - Inherits Button so existing `.pressed` signal hooks & tests work seamlessly
# - Renders sculpted 9-slice pill track (skin_toggle_off / skin_toggle_on) + smooth shaded
#   metallic circular knob (skin_toggle_knob) + optional crisp left caption label
# - Zero flat boxed-text toggle clutter; crisp tactile feel on iPhone & Android

var _is_on: bool = false
var _anim_t: float = 0.0
var _label_text: String = ""
var _font_size: int = 15
var _track_width: float = 64.0
var _track_height: float = 34.0

var _tex_off: Texture2D = null
var _tex_on: Texture2D = null
var _tex_knob: Texture2D = null
var _font_lbl: Font = null
var _empty_sb: StyleBoxEmpty = null


func _init(caption: String = "", initial_on: bool = false, font_px: int = 15) -> void:
	_label_text = caption
	_is_on = initial_on
	_anim_t = 1.0 if initial_on else 0.0
	_font_size = font_px
	focus_mode = Control.FOCUS_NONE
	flat = true
	text = ""
	custom_minimum_size = Vector2(72.0 if caption.is_empty() else 148.0, 42.0)


func _ready() -> void:
	_empty_sb = StyleBoxEmpty.new()
	add_theme_stylebox_override("normal", _empty_sb)
	add_theme_stylebox_override("hover", _empty_sb)
	add_theme_stylebox_override("pressed", _empty_sb)
	add_theme_stylebox_override("focus", _empty_sb)
	add_theme_stylebox_override("disabled", _empty_sb)
	_tex_off = GameTheme.get_skin_texture("skin_toggle_off.png")
	_tex_on = GameTheme.get_skin_texture("skin_toggle_on.png")
	_tex_knob = GameTheme.get_skin_texture("skin_toggle_knob.png")
	_font_lbl = GameTheme.get_font_body_semibold()
	set_process(false)
	queue_redraw()


func _exit_tree() -> void:
	set_process(false)
	remove_theme_stylebox_override("normal")
	remove_theme_stylebox_override("hover")
	remove_theme_stylebox_override("pressed")
	remove_theme_stylebox_override("focus")
	remove_theme_stylebox_override("disabled")
	_empty_sb = null
	_tex_off = null
	_tex_on = null
	_tex_knob = null
	_font_lbl = null


func set_on(state: bool, animate: bool = true) -> void:
	var target: float = 1.0 if state else 0.0
	var changed: bool = (_is_on != state)
	_is_on = state
	if not animate or DisplayServer.get_name() == "headless":
		_anim_t = target
		set_process(false)
		queue_redraw()
		return
	if changed or not is_equal_approx(_anim_t, target):
		set_process(true)
	queue_redraw()


func is_on() -> bool:
	return _is_on


func set_caption(caption: String) -> void:
	if _label_text != caption:
		_label_text = caption
		queue_redraw()


func _process(delta: float) -> void:
	var target: float = 1.0 if _is_on else 0.0
	_anim_t = move_toward(_anim_t, target, clampf(delta, 0.0, 0.05) * 9.0)
	queue_redraw()
	if is_equal_approx(_anim_t, target):
		set_process(false)


func _draw() -> void:
	var w: float = size.x
	var h: float = size.y
	if w < 16.0 or h < 16.0:
		return

	var tw: float = minf(_track_width, w)
	var th: float = minf(_track_height, h - 4.0)
	var ty: float = (h - th) * 0.5
	var tx: float = w - tw - 2.0 if not _label_text.is_empty() else (w - tw) * 0.5
	var track_rect: Rect2 = Rect2(tx, ty, tw, th)

	# Optional crisp caption on left
	if not _label_text.is_empty() and _font_lbl != null:
		var col: Color = GameTheme.COL_TEXT_PRIMARY if _is_on else GameTheme.COL_TEXT_MUTED
		var asc: float = _font_lbl.get_ascent(_font_size)
		var desc: float = _font_lbl.get_descent(_font_size)
		var baseline_y: float = (h + asc - desc) * 0.5
		var avail_w: float = maxf(tx - 10.0, 20.0)
		draw_string(_font_lbl, Vector2(4.0, baseline_y), _label_text, HORIZONTAL_ALIGNMENT_LEFT, avail_w, _font_size, col)

	# Sculpted pill track (crossfading off -> on cleanly)
	if _tex_off != null and _tex_on != null:
		draw_texture_rect(_tex_off, track_rect, false, Color(1.0, 1.0, 1.0, 1.0))
		if _anim_t > 0.01:
			draw_texture_rect(_tex_on, track_rect, false, Color(1.0, 1.0, 1.0, _anim_t))
	else:
		var bg: Color = Color(0.20, 0.22, 0.26, 1.0).lerp(GameTheme.COL_AMBER, _anim_t)
		draw_rect(track_rect, bg, true)

	# Shaded circular metallic thumb knob
	var knob_sz: float = th - 2.0
	var pad_x: float = 3.0
	var travel: float = maxf(tw - knob_sz - pad_x * 2.0, 0.0)
	var kx: float = tx + pad_x + travel * _anim_t
	var ky: float = ty + (th - knob_sz) * 0.5
	var knob_rect: Rect2 = Rect2(kx, ky, knob_sz, knob_sz)
	if _tex_knob != null:
		draw_texture_rect(_tex_knob, knob_rect, false, Color(1.0, 1.0, 1.0, 1.0))
	else:
		draw_circle(knob_rect.get_center(), knob_sz * 0.44, Color(0.96, 0.97, 0.99, 1.0))
