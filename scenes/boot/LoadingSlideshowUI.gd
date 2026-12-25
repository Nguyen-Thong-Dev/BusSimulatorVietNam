extends RefCounted

# Pure-2D Full-Bleed Banana-3 Loading Slideshow & Floating Progress UI (v0.1.25 — ADR-0007 Submodule)
# Strictly 0 Node3D, 0 SubViewport, 0 emojis, <= 18 DC pure-2D layout:
# 3-slide crossfade + Ken Burns zoom, winged emblem, soft edge feather vignette,
# crisp outlined floating location/tips/status over full-bleed artwork & slim translucent bar.

const SLIDE_HOLD_SEC: float = 2.6
const SLIDE_FADE_SEC: float = 0.55
const KEN_BURNS_MIN_SCALE: float = 1.00
const KEN_BURNS_MAX_SCALE: float = 1.06
const BOTTOM_STRIP_HEIGHT: float = 128.0

const SLIDE_SPECS: Array[Dictionary] = [
	{"path": "res://assets/textures/loading/loading_01_da_lat.jpg", "caption_key": "loading_scene_1", "fallback": "Đèo Bảo Lộc - Lâm Đồng (Bình Minh)"},
	{"path": "res://assets/textures/loading/loading_02_mien_tay_sunset.jpg", "caption_key": "loading_scene_2", "fallback": "Cầu Dây Văng Miền Tây (Hoàng Hôn)"},
	{"path": "res://assets/textures/loading/loading_03_highway_night.jpg", "caption_key": "loading_scene_3", "fallback": "Cao Tốc Đêm & Trạm Thu Phí BOT"},
]

static var _next_slide_seed: int = -1
static var _next_tip_seed: int = -1

var _host: Control = null
var _progress: float = 0.0
var _slide_textures: Dictionary = {}
var _emblem_tex: Texture2D = null
var _owned_resources: Array[Resource] = []
var _tex_rects: Array[TextureRect] = []
var _styled_panels: Array[PanelContainer] = []
var _styled_labels: Array[Label] = []
var _slide_dots: Array[ColorRect] = []
var _ui: Dictionary = {}

var _slide_index: int = 0
var _slide_timer: float = 0.0
var _is_fading: bool = false
var _fade_elapsed: float = 0.0
var _active_slide_elapsed: float = 0.0
var _outgoing_slide_elapsed: float = 0.0
var _front_is_a: bool = true
var _tip_index: int = 0

func setup(host: Control) -> void:
	_host = host
	_progress = 0.0
	_ensure_ui()
	_init_slideshow_and_tips()
	apply_safe_area_layout()

func get_slide_textures() -> Dictionary: return _slide_textures
func get_emblem_texture() -> Texture2D: return _emblem_tex
func get_progress() -> float: return _progress

func warm_remaining_slide_textures() -> void:
	for i: int in range(SLIDE_SPECS.size()):
		if not _slide_textures.has(i):
			_ensure_slide_texture(i)

func update(dt: float) -> void:
	var slide_clip: Control = _ui.get("slide_clip") as Control
	var slide_a: TextureRect = _ui.get("slide_a") as TextureRect
	var slide_b: TextureRect = _ui.get("slide_b") as TextureRect
	if slide_clip == null or slide_a == null or slide_b == null:
		return

	var half_sz: Vector2 = slide_clip.size * 0.5
	if half_sz.x > 1.0 and half_sz.y > 1.0:
		slide_a.pivot_offset = half_sz
		slide_b.pivot_offset = half_sz

	var active_rect: TextureRect = slide_a if _front_is_a else slide_b
	var other_rect: TextureRect = slide_b if _front_is_a else slide_a
	var kb_span: float = SLIDE_HOLD_SEC + SLIDE_FADE_SEC

	if not _is_fading:
		_slide_timer += dt
		_active_slide_elapsed += dt
		var s_act: float = lerpf(KEN_BURNS_MIN_SCALE, KEN_BURNS_MAX_SCALE, clampf(_active_slide_elapsed / kb_span, 0.0, 1.0))
		active_rect.scale = Vector2(s_act, s_act)
		if _slide_timer >= SLIDE_HOLD_SEC and SLIDE_SPECS.size() > 1:
			_slide_index = (_slide_index + 1) % SLIDE_SPECS.size()
			_set_slide_rect(other_rect, _ensure_slide_texture(_slide_index), true, 0.0)
			slide_clip.move_child(other_rect, -1)
			_outgoing_slide_elapsed = _active_slide_elapsed
			_active_slide_elapsed = 0.0
			_fade_elapsed = 0.0
			_is_fading = true
			_refresh_slide_caption_and_dots()
			var tips: Array[String] = _get_loading_tips()
			if not tips.is_empty():
				_tip_index = (_tip_index + 1) % tips.size()
				_next_tip_seed = _tip_index
				_refresh_tip_text()
		return

	_fade_elapsed += dt
	_active_slide_elapsed += dt
	_outgoing_slide_elapsed += dt
	var raw_t: float = clampf(_fade_elapsed / SLIDE_FADE_SEC, 0.0, 1.0)
	var smooth_t: float = raw_t * raw_t * (3.0 - 2.0 * raw_t)
	other_rect.modulate = Color(1.0, 1.0, 1.0, smooth_t)
	active_rect.modulate = Color(1.0, 1.0, 1.0, 1.0)
	var s_in: float = lerpf(KEN_BURNS_MIN_SCALE, KEN_BURNS_MAX_SCALE, clampf(_active_slide_elapsed / kb_span, 0.0, 1.0))
	var s_out: float = lerpf(KEN_BURNS_MIN_SCALE, KEN_BURNS_MAX_SCALE, clampf(_outgoing_slide_elapsed / kb_span, 0.0, 1.0))
	other_rect.scale = Vector2(s_in, s_in)
	active_rect.scale = Vector2(s_out, s_out)
	if _fade_elapsed >= SLIDE_FADE_SEC:
		other_rect.modulate = Color(1.0, 1.0, 1.0, 1.0)
		active_rect.visible = false
		active_rect.modulate = Color(1.0, 1.0, 1.0, 0.0)
		_front_is_a = not _front_is_a
		_is_fading = false
		_slide_timer = 0.0

func apply_safe_area_layout() -> void:
	if _host == null or not is_instance_valid(_host):
		return
	var vp_size: Vector2 = _host.size
	if vp_size.x <= 1.0 or vp_size.y <= 1.0:
		vp_size = _host.get_viewport_rect().size
	if vp_size.x <= 1.0 or vp_size.y <= 1.0:
		vp_size = Vector2(1280.0, 720.0)

	# Guard DisplayServer.get_display_safe_area() strictly to mobile (SCEN-v0.1.6-P2-01).
	var safe: Vector4 = Vector4.ZERO
	if OS.has_feature("mobile") and DisplayServer.get_name() != "headless":
		var win_size: Vector2i = DisplayServer.window_get_size()
		var sr: Rect2i = DisplayServer.get_display_safe_area()
		if win_size.x > 0 and win_size.y > 0 and sr.size.x > 0 and sr.size.y > 0:
			var sx: float = vp_size.x / float(win_size.x)
			var sy: float = vp_size.y / float(win_size.y)
			safe = Vector4(
				clampf(float(sr.position.x) * sx, 0.0, vp_size.x * 0.12),
				clampf(float(sr.position.y) * sy, 0.0, vp_size.y * 0.10),
				clampf(float(win_size.x - sr.end.x) * sx, 0.0, vp_size.x * 0.12),
				clampf(float(win_size.y - sr.end.y) * sy, 0.0, vp_size.y * 0.10)
			)

	var wide_pad: float = 44.0 if (vp_size.x / maxf(vp_size.y, 1.0)) >= 2.0 else 28.0
	var pad_l: float = maxf(wide_pad, safe.x + 16.0)
	var pad_t: float = maxf(16.0, safe.y + 10.0)
	var pad_r: float = maxf(wide_pad, safe.z + 16.0)
	var pad_b: float = maxf(12.0, safe.w + 8.0)
	var strip_h: float = BOTTOM_STRIP_HEIGHT + maxf(0.0, safe.w * 0.65)
	_set_bottom_offsets(_ui.get("bottom_strip") as Control, -strip_h, 0.0)
	_set_bottom_offsets(_ui.get("bottom_fade") as Control, -(strip_h + 68.0), 0.0)
	var strip_margin: MarginContainer = _ui.get("strip_margin") as MarginContainer
	if strip_margin != null:
		strip_margin.add_theme_constant_override("margin_left", int(round(pad_l)))
		strip_margin.add_theme_constant_override("margin_right", int(round(pad_r)))
		strip_margin.add_theme_constant_override("margin_top", 8)
		strip_margin.add_theme_constant_override("margin_bottom", int(round(pad_b)))
	var emblem_logo: TextureRect = _ui.get("emblem_logo") as TextureRect
	if emblem_logo != null:
		var logo_w: float = clampf(vp_size.x * 0.275, 300.0, 368.0)
		_set_offsets(emblem_logo, pad_l, pad_t, pad_l + logo_w, pad_t + round(logo_w * 0.48))
	var slide_a: TextureRect = _ui.get("slide_a") as TextureRect
	var slide_b: TextureRect = _ui.get("slide_b") as TextureRect
	if slide_a != null and slide_b != null:
		slide_a.pivot_offset = vp_size * 0.5; slide_b.pivot_offset = vp_size * 0.5

func set_status(status_text: String, progress_value: float) -> void:
	var status_lbl: Label = _ui.get("status_label") as Label
	if status_lbl != null: status_lbl.text = status_text
	set_progress(progress_value)

func set_progress(progress_value: float) -> void:
	_progress = clampf(progress_value, 0.0, 1.0)
	var prog_fill: TextureRect = _ui.get("progress_fill") as TextureRect
	if prog_fill != null:
		prog_fill.anchor_left = 0.0; prog_fill.anchor_top = 0.0
		prog_fill.anchor_right = _progress; prog_fill.anchor_bottom = 1.0
		_set_offsets(prog_fill, 0.0, 0.0, 0.0, 0.0)
	var pct_lbl: Label = _ui.get("pct_label") as Label
	if pct_lbl != null: pct_lbl.text = "%d%%" % int(round(_progress * 100.0))

func show_error(error_text: String) -> void:
	var status_lbl: Label = _ui.get("status_label") as Label
	if status_lbl != null:
		status_lbl.add_theme_color_override("font_color", GameTheme.COL_TEXT_DANGER)
		status_lbl.text = error_text

func tr_text(key: String, fallback: String) -> String:
	var loc: Node = _get_localization()
	if loc != null and loc.has_method("t"):
		var txt: String = str(loc.call("t", key))
		if txt != key: return txt
	return fallback

func tr_format(key: String, args: Array, fallback: String) -> String:
	var loc: Node = _get_localization()
	if loc != null and loc.has_method("tf"):
		var txt: String = str(loc.call("tf", key, args))
		if txt != key: return txt
	return fallback if args.is_empty() else (fallback % args)

func release() -> void:
	for rect: TextureRect in _tex_rects:
		if rect != null and is_instance_valid(rect): rect.texture = null
	for panel: PanelContainer in _styled_panels:
		if panel != null and is_instance_valid(panel): panel.remove_theme_stylebox_override("panel")
	for lbl: Label in _styled_labels:
		if lbl == null or not is_instance_valid(lbl): continue
		lbl.remove_theme_font_override("font")
		lbl.remove_theme_font_size_override("font_size")
		for col_key: String in ["font_color", "font_outline_color", "font_shadow_color"]:
			lbl.remove_theme_color_override(col_key)
		for const_key: String in ["outline_size", "shadow_offset_x", "shadow_offset_y", "shadow_outline_size"]:
			lbl.remove_theme_constant_override(const_key)
	_tex_rects.clear(); _styled_panels.clear(); _styled_labels.clear()
	_owned_resources.clear(); _slide_textures.clear(); _slide_dots.clear()
	_ui.clear(); _emblem_tex = null; _host = null

func _init_slideshow_and_tips() -> void:
	_next_slide_seed = int(Time.get_ticks_usec() % SLIDE_SPECS.size()) if _next_slide_seed < 0 else (_next_slide_seed + 1) % SLIDE_SPECS.size()
	_slide_index = _next_slide_seed
	_slide_timer = 0.0; _is_fading = false; _fade_elapsed = 0.0
	_active_slide_elapsed = 0.0; _outgoing_slide_elapsed = 0.0; _front_is_a = true

	var tips: Array[String] = _get_loading_tips()
	_tip_index = 0
	if not tips.is_empty():
		_next_tip_seed = int(Time.get_ticks_usec() % tips.size()) if _next_tip_seed < 0 else (_next_tip_seed + 1) % tips.size()
		_tip_index = _next_tip_seed

	_set_slide_rect(_ui.get("slide_a") as TextureRect, _ensure_slide_texture(_slide_index), true, 1.0)
	_set_slide_rect(_ui.get("slide_b") as TextureRect, null, false, 0.0)
	var emblem_logo: TextureRect = _ui.get("emblem_logo") as TextureRect
	if emblem_logo != null and ResourceLoader.exists(GameTheme.TEX_EMBLEM_LOGO_PATH):
		_emblem_tex = ResourceLoader.load(GameTheme.TEX_EMBLEM_LOGO_PATH) as Texture2D
		emblem_logo.texture = _emblem_tex
	_refresh_slide_caption_and_dots()
	_refresh_tip_text()

func _set_slide_rect(rect: TextureRect, tex: Texture2D, vis: bool, alpha: float) -> void:
	if rect == null: return
	rect.texture = tex; rect.visible = vis
	rect.modulate = Color(1.0, 1.0, 1.0, alpha)
	rect.scale = Vector2(KEN_BURNS_MIN_SCALE, KEN_BURNS_MIN_SCALE)

func _ensure_slide_texture(idx: int) -> Texture2D:
	var safe_idx: int = posmod(idx, SLIDE_SPECS.size())
	if _slide_textures.has(safe_idx):
		return _slide_textures[safe_idx] as Texture2D
	var path: String = str(SLIDE_SPECS[safe_idx].get("path", ""))
	var tex: Texture2D = ResourceLoader.load(path) as Texture2D if (not path.is_empty() and ResourceLoader.exists(path)) else null
	_slide_textures[safe_idx] = tex
	return tex

func _refresh_slide_caption_and_dots() -> void:
	var safe_idx: int = posmod(_slide_index, SLIDE_SPECS.size())
	var spec: Dictionary = SLIDE_SPECS[safe_idx]
	var loc_lbl: Label = _ui.get("location_label") as Label
	if loc_lbl != null:
		loc_lbl.text = tr_text(str(spec.get("caption_key", "")), str(spec.get("fallback", "")))
	for i: int in range(_slide_dots.size()):
		var dot: ColorRect = _slide_dots[i]
		if dot == null or not is_instance_valid(dot):
			continue
		dot.custom_minimum_size = Vector2(24.0 if i == safe_idx else 12.0, 4.0)
		dot.color = GameTheme.COL_AMBER_BRIGHT if i == safe_idx else Color(0.88, 0.92, 0.98, 0.55)

func _refresh_tip_text() -> void:
	var prefix_lbl: Label = _ui.get("tip_prefix_label") as Label
	if prefix_lbl != null:
		prefix_lbl.text = tr_text("loading_tip_prefix", "MẸO LÁI XE:")
	var body_lbl: Label = _ui.get("tip_body_label") as Label
	var tips: Array[String] = _get_loading_tips()
	if body_lbl != null and not tips.is_empty():
		body_lbl.text = tips[posmod(_tip_index, tips.size())]

func _get_localization() -> Node:
	if _host != null and is_instance_valid(_host) and _host.get_tree() != null and _host.get_tree().root != null:
		return _host.get_tree().root.get_node_or_null("Localization")
	return null

func _get_loading_tips() -> Array[String]:
	var loc: Node = _get_localization()
	if loc != null and loc.has_method("get_loading_tips"):
		var raw_tips: Variant = loc.call("get_loading_tips")
		if raw_tips is Array:
			var out: Array[String] = []
			for item: Variant in (raw_tips as Array):
				out.append(str(item))
			if not out.is_empty():
				return out
	return ["Khi đổ dốc đèo 10%, hãy bật Phanh Cúp Pô (Retarder R1-R3) để hãm tốc mà không làm cháy má phanh."]

func _make_grad_tex(from_uv: Vector2, to_uv: Vector2, offsets: PackedFloat32Array, colors: PackedColorArray, w: int, h: int) -> GradientTexture2D:
	var grad: Gradient = Gradient.new()
	grad.offsets = offsets; grad.colors = colors
	var tex: GradientTexture2D = GradientTexture2D.new()
	tex.gradient = grad; tex.fill = GradientTexture2D.FILL_LINEAR
	tex.fill_from = from_uv; tex.fill_to = to_uv
	tex.width = w; tex.height = h
	_owned_resources.append(tex)
	return tex

func _apply_panel_style(panel: PanelContainer, bg: Color, border: Color, b: Vector4i, radius: int, m: Vector4) -> void:
	var sb: StyleBoxFlat = StyleBoxFlat.new()
	sb.bg_color = bg; sb.border_color = border
	sb.border_width_left = b.x; sb.border_width_top = b.y; sb.border_width_right = b.z; sb.border_width_bottom = b.w
	sb.set_corner_radius_all(radius)
	if m != Vector4.ZERO:
		sb.content_margin_left = m.x; sb.content_margin_top = m.y; sb.content_margin_right = m.z; sb.content_margin_bottom = m.w
	panel.add_theme_stylebox_override("panel", sb)
	_owned_resources.append(sb); _styled_panels.append(panel)

func _apply_empty_panel(panel: PanelContainer, pad_x: float = 0.0, pad_y: float = 0.0) -> void:
	var sb: StyleBoxEmpty = StyleBoxEmpty.new()
	sb.content_margin_left = pad_x; sb.content_margin_right = pad_x
	sb.content_margin_top = pad_y; sb.content_margin_bottom = pad_y
	panel.add_theme_stylebox_override("panel", sb)
	_owned_resources.append(sb); _styled_panels.append(panel)

func _apply_floating_text_outline(lbl: Label, outline_px: int = 4) -> void:
	if lbl == null: return
	lbl.add_theme_constant_override("outline_size", outline_px)
	lbl.add_theme_color_override("font_outline_color", Color(0.03, 0.04, 0.06, 0.94))
	lbl.add_theme_constant_override("shadow_offset_x", 0)
	lbl.add_theme_constant_override("shadow_offset_y", 2)
	lbl.add_theme_constant_override("shadow_outline_size", outline_px)
	lbl.add_theme_color_override("font_shadow_color", Color(0.0, 0.0, 0.0, 0.72))

func _ensure_ui() -> void:
	if _host == null:
		return
	var backdrop: ColorRect = _ensure_ctrl(_host, "Backdrop", "ColorRect") as ColorRect
	backdrop.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	backdrop.mouse_filter = Control.MOUSE_FILTER_IGNORE
	backdrop.color = Color(0.08, 0.09, 0.11, 1.0)

	var slide_clip: Control = _ensure_ctrl(_host, "SlideClip", "Control")
	slide_clip.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	slide_clip.clip_contents = true
	slide_clip.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_ui["slide_clip"] = slide_clip
	_ui["slide_a"] = _ensure_tex_rect(slide_clip, "SlideA", TextureRect.STRETCH_KEEP_ASPECT_COVERED, true)
	_ui["slide_b"] = _ensure_tex_rect(slide_clip, "SlideB", TextureRect.STRETCH_KEEP_ASPECT_COVERED, true)

	var top_vig: TextureRect = _ensure_tex_rect(_host, "TopVignette", TextureRect.STRETCH_SCALE, false)
	top_vig.anchor_right = 1.0
	top_vig.offset_bottom = 148.0
	top_vig.texture = _make_grad_tex(
		Vector2(0.5, 0.0), Vector2(0.5, 1.0), PackedFloat32Array([0.0, 0.55, 1.0]),
		PackedColorArray([Color(0.04, 0.05, 0.07, 0.44), Color(0.04, 0.05, 0.07, 0.14), Color(0.04, 0.05, 0.07, 0.0)]), 16, 128
	)

	var bottom_fade: TextureRect = _ensure_tex_rect(_host, "BottomFade", TextureRect.STRETCH_SCALE, false)
	_anchor_bottom_band(bottom_fade, -(BOTTOM_STRIP_HEIGHT + 68.0), 0.0)
	bottom_fade.texture = _make_grad_tex(
		Vector2(0.5, 0.0), Vector2(0.5, 1.0), PackedFloat32Array([0.0, 0.55, 1.0]),
		PackedColorArray([Color(0.04, 0.05, 0.07, 0.0), Color(0.04, 0.05, 0.07, 0.16), Color(0.04, 0.05, 0.07, 0.46)]), 16, 128
	)
	_ui["bottom_fade"] = bottom_fade

	var emblem_logo: TextureRect = _ensure_tex_rect(_host, "EmblemLogo", TextureRect.STRETCH_KEEP_ASPECT_CENTERED, false)
	if emblem_logo.offset_right <= 0.0:
		_set_offsets(emblem_logo, 28.0, 16.0, 368.0, 178.0)
	_ui["emblem_logo"] = emblem_logo
	_ensure_bottom_strip()

func _ensure_bottom_strip() -> void:
	var bottom_strip: PanelContainer = _ensure_ctrl(_host, "BottomStrip", "Panel") as PanelContainer
	_anchor_bottom_band(bottom_strip, -BOTTOM_STRIP_HEIGHT, 0.0)
	bottom_strip.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_apply_empty_panel(bottom_strip, 0.0, 0.0)
	_ui["bottom_strip"] = bottom_strip
	_ui["strip_margin"] = _ensure_ctrl(bottom_strip, "StripMargin", "Margin")

	var vbox: VBoxContainer = _ensure_box(_ui["strip_margin"] as Node, "StripVBox", true, 6, true) as VBoxContainer
	var header_row: HBoxContainer = _ensure_box(vbox, "HeaderRow", false, 12, false) as HBoxContainer

	var loc_pill: PanelContainer = _ensure_ctrl(header_row, "LocationPill", "Panel") as PanelContainer
	loc_pill.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_apply_empty_panel(loc_pill, 0.0, 0.0)
	_ui["location_label"] = _ensure_styled_label(loc_pill, "LocationLabel", 15, Color(1.0, 1.0, 1.0, 1.0), false, true)

	var dots_row: HBoxContainer = _ensure_box(header_row, "SlideDots", false, 6, false) as HBoxContainer
	dots_row.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	_slide_dots.clear()
	for i: int in range(SLIDE_SPECS.size()):
		var dot: ColorRect = _ensure_ctrl(dots_row, "Dot%d" % i, "ColorRect") as ColorRect
		dot.custom_minimum_size = Vector2(14.0, 5.0)
		_slide_dots.append(dot)

	_ensure_ctrl(header_row, "HeaderSpacer", "Control").size_flags_horizontal = Control.SIZE_EXPAND_FILL
	var sub_lbl: Label = _ensure_styled_label(header_row, "SubtitleLabel", 15, GameTheme.COL_TEXT_AMBER, true, true)
	sub_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	var app_ver: String = str(ProjectSettings.get_setting("application/config/version", "0.1.26")).strip_edges()
	if app_ver.is_empty(): app_ver = "0.1.26"
	var fmt_sub: String = tr_format("app_subtitle_fmt", [app_ver], "Xe Khách 45 Chỗ - v%s")
	sub_lbl.text = tr_text("app_subtitle_v0126", fmt_sub) if app_ver == "0.1.26" else fmt_sub

	var tip_panel: PanelContainer = _ensure_ctrl(vbox, "TipPanel", "Panel") as PanelContainer
	tip_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_apply_empty_panel(tip_panel, 0.0, 0.0)
	var tip_row: HBoxContainer = _ensure_box(tip_panel, "TipRow", false, 10, false) as HBoxContainer
	var tip_prefix: Label = _ensure_styled_label(tip_row, "TipPrefixLabel", 15, GameTheme.COL_AMBER_BRIGHT, true, true)
	tip_prefix.size_flags_vertical = Control.SIZE_SHRINK_BEGIN
	_ui["tip_prefix_label"] = tip_prefix
	var tip_body: Label = _ensure_styled_label(tip_row, "TipBodyLabel", 15, Color(0.99, 0.995, 1.0, 1.0), false, true)
	tip_body.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	tip_body.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_ui["tip_body_label"] = tip_body

	var prog_vbox: VBoxContainer = _ensure_box(vbox, "ProgressVBox", true, 5, false) as VBoxContainer
	var status_row: HBoxContainer = _ensure_box(prog_vbox, "StatusRow", false, 8, false) as HBoxContainer
	var status_lbl: Label = _ensure_styled_label(status_row, "StatusLabel", 14, Color(0.96, 0.97, 0.99, 1.0), false, true)
	status_lbl.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_ui["status_label"] = status_lbl
	var pct_lbl: Label = _ensure_styled_label(status_row, "PctLabel", 18, GameTheme.COL_AMBER_BRIGHT, true, true)
	pct_lbl.custom_minimum_size = Vector2(62.0, 0.0)
	pct_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	pct_lbl.text = "0%"
	_ui["pct_label"] = pct_lbl

	var prog_track: PanelContainer = _ensure_ctrl(prog_vbox, "ProgressTrack", "Panel") as PanelContainer
	prog_track.custom_minimum_size = Vector2(0.0, 12.0)
	_apply_panel_style(prog_track, Color(0.06, 0.08, 0.11, 0.56), Color(1.0, 1.0, 1.0, 0.24), Vector4i(1, 1, 1, 1), 6, Vector4(2.0, 2.0, 2.0, 2.0))

	var prog_clip: Control = _ensure_ctrl(prog_track, "ProgressClip", "Control")
	prog_clip.clip_contents = true
	prog_clip.mouse_filter = Control.MOUSE_FILTER_IGNORE

	var prog_fill: TextureRect = _ensure_tex_rect(prog_clip, "ProgressFill", TextureRect.STRETCH_SCALE, false)
	prog_fill.texture = _make_grad_tex(
		Vector2(0.0, 0.5), Vector2(1.0, 0.5), PackedFloat32Array([0.0, 0.65, 1.0]),
		PackedColorArray([GameTheme.COL_AMBER_DARK, GameTheme.COL_AMBER, GameTheme.COL_AMBER_BRIGHT]), 128, 16
	)
	_ui["progress_fill"] = prog_fill
	var hl: ColorRect = _ensure_ctrl(prog_fill, "ProgressHighlight", "ColorRect") as ColorRect
	hl.anchor_right = 1.0
	hl.offset_bottom = 2.0
	hl.mouse_filter = Control.MOUSE_FILTER_IGNORE
	hl.color = Color(1.0, 0.92, 0.72, 0.52)

func _anchor_bottom_band(ctrl: Control, top_off: float, bot_off: float) -> void:
	ctrl.anchor_left = 0.0; ctrl.anchor_top = 1.0; ctrl.anchor_right = 1.0; ctrl.anchor_bottom = 1.0
	ctrl.offset_left = 0.0; ctrl.offset_top = top_off; ctrl.offset_right = 0.0; ctrl.offset_bottom = bot_off

func _set_bottom_offsets(ctrl: Control, top_off: float, bot_off: float) -> void:
	if ctrl != null:
		ctrl.offset_top = top_off; ctrl.offset_bottom = bot_off

func _set_offsets(ctrl: Control, left: float, top: float, right: float, bottom: float) -> void:
	ctrl.offset_left = left; ctrl.offset_top = top; ctrl.offset_right = right; ctrl.offset_bottom = bottom

func _ensure_ctrl(parent: Node, node_name: String, kind: String) -> Control:
	var existing: Control = parent.get_node_or_null(node_name) as Control
	if existing != null:
		return existing
	var created: Control = ColorRect.new() if kind == "ColorRect" else (
		PanelContainer.new() if kind == "Panel" else (
			MarginContainer.new() if kind == "Margin" else Control.new()
		)
	)
	created.name = node_name
	parent.add_child(created)
	return created

func _ensure_tex_rect(parent: Node, node_name: String, stretch: TextureRect.StretchMode, full_rect: bool) -> TextureRect:
	var rect: TextureRect = parent.get_node_or_null(node_name) as TextureRect
	if rect == null:
		rect = TextureRect.new()
		rect.name = node_name
		if full_rect:
			rect.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		parent.add_child(rect)
	rect.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	rect.stretch_mode = stretch
	rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_tex_rects.append(rect)
	return rect

func _ensure_box(parent: Node, node_name: String, vertical: bool, sep: int, centered: bool) -> BoxContainer:
	var box: BoxContainer = parent.get_node_or_null(node_name) as BoxContainer
	if box == null:
		box = VBoxContainer.new() if vertical else HBoxContainer.new()
		box.name = node_name
		if centered:
			box.alignment = BoxContainer.ALIGNMENT_CENTER
		box.add_theme_constant_override("separation", sep)
		parent.add_child(box)
	return box

func _ensure_styled_label(parent: Node, node_name: String, font_size: int, color: Color, display_font: bool, bold: bool) -> Label:
	var lbl: Label = parent.get_node_or_null(node_name) as Label
	if lbl == null:
		lbl = Label.new()
		lbl.name = node_name
		parent.add_child(lbl)
	GameTheme.style_label(lbl, font_size, color, display_font, bold)
	_apply_floating_text_outline(lbl, 4)
	_styled_labels.append(lbl)
	return lbl
