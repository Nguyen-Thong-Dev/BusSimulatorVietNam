extends RefCounted

# Auto Reverse Camera PiP Overlay (v0.1.21)
# Sculpted glass_card PanelContainer + TextureRect + procedural Green/Amber/Red
# perspective reversing distance guide lines + localized "CAMERA LÙI" / "REVERSE CAM" header.
# Strictly hidden (0 DC) whenever gear != "R" or Reverse Cam SubViewport is inactive.

const COL_HDR_BG: Color = Color(0.06, 0.07, 0.09, 0.72)
const COL_HDR_TXT: Color = Color(0.97, 0.98, 0.99, 0.98)
const COL_REC_DOT: Color = Color(0.96, 0.22, 0.20, 0.96)
const COL_GUIDE_RED: Color = Color(1.0, 0.24, 0.20, 0.94)
const COL_GUIDE_AMBER: Color = Color(1.0, 0.72, 0.14, 0.90)
const COL_GUIDE_GREEN: Color = Color(0.28, 0.92, 0.42, 0.86)
const COL_GUIDE_CENTER: Color = Color(0.96, 0.98, 1.0, 0.42)
const COL_CORNER_FRAME: Color = Color(0.95, 0.97, 1.0, 0.50)

var _panel: PanelContainer = null
var _inner: Control = null
var _tex_rect: TextureRect = null
var _guide_ctrl: Control = null
var _panel_sb: StyleBox = null
var _font_hdr: Font = null
var _is_showing: bool = false


func build(parent_ctrl: Control) -> void:
	if parent_ctrl == null or not is_instance_valid(parent_ctrl):
		return
	_panel_sb = GameTheme.make_skin_panel("glass_card", 5.0, 5.0)
	_font_hdr = GameTheme.get_font_display_bold()

	_panel = PanelContainer.new()
	_panel.name = "ReverseCamOverlayPanel"
	_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_panel.visible = false
	_panel.add_theme_stylebox_override("panel", _panel_sb)
	parent_ctrl.add_child(_panel)

	_inner = Control.new()
	_inner.name = "ReverseCamInner"
	_inner.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_inner.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_inner.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_inner.clip_contents = true
	_panel.add_child(_inner)

	_tex_rect = TextureRect.new()
	_tex_rect.name = "ReverseCamTex"
	_tex_rect.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_tex_rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_tex_rect.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_tex_rect.stretch_mode = TextureRect.STRETCH_SCALE
	_inner.add_child(_tex_rect)

	_guide_ctrl = Control.new()
	_guide_ctrl.name = "ReverseCamGuides"
	_guide_ctrl.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_guide_ctrl.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_guide_ctrl.draw.connect(_draw_guides)
	_inner.add_child(_guide_ctrl)


func update_layout(rect: Rect2) -> void:
	if _panel == null or not is_instance_valid(_panel):
		return
	_panel.position = rect.position
	_panel.size = rect.size
	if _panel.visible and _guide_ctrl != null and is_instance_valid(_guide_ctrl):
		_guide_ctrl.queue_redraw()


func refresh(hud_visible: bool, hidden_for_modal: bool, is_reverse_gear: bool, cam_rig: Node) -> void:
	if _panel == null or not is_instance_valid(_panel) or _tex_rect == null:
		return
	var want_rev: bool = hud_visible and (not hidden_for_modal) and is_reverse_gear
	var rig_ok: bool = (cam_rig != null and is_instance_valid(cam_rig))
	if rig_ok and cam_rig.has_method("set_reverse_cam_active"):
		cam_rig.call("set_reverse_cam_active", want_rev)
	var rendering: bool = false
	if want_rev and rig_ok and cam_rig.has_method("is_reverse_cam_rendering"):
		rendering = bool(cam_rig.call("is_reverse_cam_rendering"))
	if want_rev and rendering and cam_rig.has_method("get_reverse_cam_texture"):
		var tex_var: Variant = cam_rig.call("get_reverse_cam_texture")
		if tex_var is Texture2D:
			_tex_rect.texture = tex_var as Texture2D
			_panel.visible = true
			if not _is_showing:
				_is_showing = true
				if _guide_ctrl != null and is_instance_valid(_guide_ctrl):
					_guide_ctrl.queue_redraw()
			return
	_panel.visible = false
	_is_showing = false
	_tex_rect.texture = null


func is_overlay_visible() -> bool:
	return _panel != null and is_instance_valid(_panel) and _panel.visible


func queue_guides_redraw() -> void:
	if _panel != null and is_instance_valid(_panel) and _panel.visible:
		if _guide_ctrl != null and is_instance_valid(_guide_ctrl):
			_guide_ctrl.queue_redraw()


func cleanup() -> void:
	if _guide_ctrl != null and is_instance_valid(_guide_ctrl):
		if _guide_ctrl.draw.is_connected(_draw_guides):
			_guide_ctrl.draw.disconnect(_draw_guides)
	if _tex_rect != null and is_instance_valid(_tex_rect):
		_tex_rect.texture = null
	if _panel != null and is_instance_valid(_panel):
		_panel.remove_theme_stylebox_override("panel")
	_guide_ctrl = null
	_tex_rect = null
	_inner = null
	_panel = null
	_panel_sb = null
	_font_hdr = null
	_is_showing = false


func _get_title_text() -> String:
	if Localization != null:
		var out: String = Localization.t("hud_reverse_cam_title")
		if out != "hud_reverse_cam_title":
			return out
	return "CAMERA LÙI"


func _draw_guides() -> void:
	if _guide_ctrl == null or not is_instance_valid(_guide_ctrl):
		return
	var sz: Vector2 = _guide_ctrl.size
	if sz.x < 40.0 or sz.y < 30.0:
		return

	var w: float = sz.x
	var h: float = sz.y
	var hdr_h: float = clampf(h * 0.165, 18.0, 24.0)

	# Top translucent header strip with status indicator dot & localized title
	_guide_ctrl.draw_rect(Rect2(0.0, 0.0, w, hdr_h), COL_HDR_BG, true)
	_guide_ctrl.draw_circle(Vector2(10.0, hdr_h * 0.5), 3.6, COL_REC_DOT)
	var f_hdr: Font = _font_hdr if _font_hdr != null else ThemeDB.fallback_font
	var fs: int = 11 if w >= 230.0 else 10
	_guide_ctrl.draw_string(
		f_hdr,
		Vector2(0.0, hdr_h * 0.5 + float(fs) * 0.36),
		_get_title_text(),
		HORIZONTAL_ALIGNMENT_CENTER,
		w,
		fs,
		COL_HDR_TXT
	)

	# Perspective reversing guide corridor (Bottom -> Horizon)
	var y_bot: float = h - 4.0
	var y_top: float = maxf(hdr_h + 14.0, h * 0.42)
	var bl: Vector2 = Vector2(w * 0.13, y_bot)
	var br: Vector2 = Vector2(w * 0.87, y_bot)
	var tl: Vector2 = Vector2(w * 0.33, y_top)
	var tr: Vector2 = Vector2(w * 0.67, y_top)

	# Zone split points along rails: 0.00..0.34 Red (close), 0.34..0.68 Amber (mid), 0.68..1.00 Green (far)
	var rl1: Vector2 = bl.lerp(tl, 0.34)
	var rr1: Vector2 = br.lerp(tr, 0.34)
	var al2: Vector2 = bl.lerp(tl, 0.68)
	var ar2: Vector2 = br.lerp(tr, 0.68)

	# Red close danger zone + full stop crossbar
	_guide_ctrl.draw_line(bl, rl1, COL_GUIDE_RED, 2.8, true)
	_guide_ctrl.draw_line(br, rr1, COL_GUIDE_RED, 2.8, true)
	var red_bar_l: Vector2 = bl.lerp(tl, 0.32)
	var red_bar_r: Vector2 = br.lerp(tr, 0.32)
	_guide_ctrl.draw_line(red_bar_l, red_bar_r, COL_GUIDE_RED, 2.0, true)

	# Amber caution zone + inward ticks
	_guide_ctrl.draw_line(rl1, al2, COL_GUIDE_AMBER, 2.4, true)
	_guide_ctrl.draw_line(rr1, ar2, COL_GUIDE_AMBER, 2.4, true)
	var amb_span: float = (ar2.x - al2.x) * 0.22
	_guide_ctrl.draw_line(al2, al2 + Vector2(amb_span, 0.0), COL_GUIDE_AMBER, 2.0, true)
	_guide_ctrl.draw_line(ar2, ar2 - Vector2(amb_span, 0.0), COL_GUIDE_AMBER, 2.0, true)

	# Green safe zone + top boundary ticks
	_guide_ctrl.draw_line(al2, tl, COL_GUIDE_GREEN, 2.0, true)
	_guide_ctrl.draw_line(ar2, tr, COL_GUIDE_GREEN, 2.0, true)
	var grn_span: float = (tr.x - tl.x) * 0.24
	_guide_ctrl.draw_line(tl, tl + Vector2(grn_span, 0.0), COL_GUIDE_GREEN, 1.8, true)
	_guide_ctrl.draw_line(tr, tr - Vector2(grn_span, 0.0), COL_GUIDE_GREEN, 1.8, true)

	# Subtle dashed center alignment guide
	var cx: float = w * 0.5
	for si: int in range(4):
		var t0: float = float(si) * 0.25 + 0.04
		var t1: float = t0 + 0.12
		_guide_ctrl.draw_line(Vector2(cx, lerpf(y_bot, y_top, t0)), Vector2(cx, lerpf(y_bot, y_top, t1)), COL_GUIDE_CENTER, 1.3, true)

	# Crisp corner reticle ticks at bottom corners
	var tk: float = 9.0
	_guide_ctrl.draw_line(Vector2(5.0, h - 5.0), Vector2(5.0 + tk, h - 5.0), COL_CORNER_FRAME, 1.4)
	_guide_ctrl.draw_line(Vector2(5.0, h - 5.0), Vector2(5.0, h - 5.0 - tk), COL_CORNER_FRAME, 1.4)
	_guide_ctrl.draw_line(Vector2(w - 5.0, h - 5.0), Vector2(w - 5.0 - tk, h - 5.0), COL_CORNER_FRAME, 1.4)
	_guide_ctrl.draw_line(Vector2(w - 5.0, h - 5.0), Vector2(w - 5.0, h - 5.0 - tk), COL_CORNER_FRAME, 1.4)
