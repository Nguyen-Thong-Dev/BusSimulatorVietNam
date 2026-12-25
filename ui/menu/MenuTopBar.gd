extends RefCounted

# Commercial Sculpted 72px Top Header Bar, 9-Slice Skin Batcher & HD Icon Atlas Helper (v0.1.25)
# Submodule of scenes/MainMenu.gd (ADR-0007 Thin Facade Refactor).
# - Full-bleed 0..vp.x satin-slate TopBar with safe-area padding strictly on inner TopBarMargin
# - SkinBatchLayer draws all 9-slice StyleBoxTexture panels/buttons grouped by texture + ALL
#   solid-fill HD icons from hud_icons_atlas.png in 1 atlas pass, keeping MainMenu < 80 DC!

const TOP_BAR_HEIGHT_PX: float = 72.0


# Batched 9-Slice Sculpted Skin + Solid-Fill HD Retina Icon Atlas Renderer
class SkinBatchLayer extends Control:
	var panel_specs: Array[Dictionary] = []
	var button_specs: Array[Dictionary] = []
	var overlay_specs: Array[Dictionary] = []
	var rect_specs: Array[Dictionary] = []
	var icon_specs: Array[Dictionary] = []
	var text_specs: Array[Dictionary] = []
	var icon_atlas: Texture2D = null

	func _ready() -> void:
		mouse_filter = Control.MOUSE_FILTER_IGNORE
		icon_atlas = GameTheme.get_icon_atlas()

	func register_panel(ctrl: Control, sb: StyleBox, expand: Vector2 = Vector2.ZERO) -> void:
		if ctrl == null or sb == null:
			return
		panel_specs.append({"ctrl": ctrl, "sb": sb, "expand": expand})

	func register_overlay_panel(ctrl: Control, sb: StyleBox, expand: Vector2 = Vector2.ZERO) -> void:
		if ctrl == null or sb == null:
			return
		overlay_specs.append({"ctrl": ctrl, "sb": sb, "expand": expand})

	func register_button(btn: Button, norm: StyleBox, hov: StyleBox, prs: StyleBox, active_norm: StyleBox = null, active_hov: StyleBox = null) -> void:
		if btn == null or norm == null:
			return
		button_specs.append({
			"btn": btn,
			"norm": norm,
			"hov": hov if hov != null else norm,
			"prs": prs if prs != null else norm,
			"active_norm": active_norm,
			"active_hov": active_hov if active_hov != null else active_norm,
			"active": false,
		})
		btn.mouse_entered.connect(queue_redraw)
		btn.mouse_exited.connect(queue_redraw)
		btn.button_down.connect(queue_redraw)
		btn.button_up.connect(queue_redraw)

	func set_button_active(btn: Button, is_active: bool) -> void:
		for spec: Dictionary in button_specs:
			if spec.get("btn", null) == btn:
				if bool(spec.get("active", false)) != is_active:
					spec["active"] = is_active
					queue_redraw()
				return

	func register_rect(ctrl: Control, col: Color) -> void:
		if ctrl == null:
			return
		rect_specs.append({"ctrl": ctrl, "col": col})

	func register_icon(ctrl: Control, icon_name: String, tint: Color, mode: String = "center", pad: float = 10.0, icon_sz: float = 24.0) -> void:
		if ctrl == null:
			return
		var reg: Rect2 = GameTheme.get_icon_region(icon_name)
		if reg.size.x <= 0.0:
			return
		icon_specs.append({"ctrl": ctrl, "reg": reg, "tint": tint, "mode": mode, "pad": pad, "sz": icon_sz})

	func register_text(ctrl: Control, text: String, font_sz: int = 13, col: Color = GameTheme.COL_TEXT_PRIMARY) -> void:
		if ctrl == null or text.is_empty():
			return
		text_specs.append({"ctrl": ctrl, "text": text, "sz": font_sz, "col": col})

	func clear_all() -> void:
		for spec: Dictionary in button_specs:
			var b: Button = spec.get("btn", null) as Button
			if b != null and is_instance_valid(b):
				if b.mouse_entered.is_connected(queue_redraw):
					b.mouse_entered.disconnect(queue_redraw)
				if b.mouse_exited.is_connected(queue_redraw):
					b.mouse_exited.disconnect(queue_redraw)
				if b.button_down.is_connected(queue_redraw):
					b.button_down.disconnect(queue_redraw)
				if b.button_up.is_connected(queue_redraw):
					b.button_up.disconnect(queue_redraw)
		panel_specs.clear()
		button_specs.clear()
		overlay_specs.clear()
		rect_specs.clear()
		icon_specs.clear()
		text_specs.clear()
		icon_atlas = null

	func _draw_panel_list(ci: RID, list: Array[Dictionary]) -> void:
		for pspec: Dictionary in list:
			var ctrl: Control = pspec.get("ctrl", null) as Control
			if ctrl == null or not is_instance_valid(ctrl) or not ctrl.is_visible_in_tree():
				continue
			var r: Rect2 = Rect2(ctrl.global_position - global_position, ctrl.size)
			if r.size.x <= 1.0 or r.size.y <= 1.0:
				continue
			var exp_v: Vector2 = pspec.get("expand", Vector2.ZERO) as Vector2
			if exp_v != Vector2.ZERO:
				r = r.grow_individual(exp_v.x, exp_v.y, exp_v.x, exp_v.y)
			var sb: StyleBox = pspec.get("sb", null) as StyleBox
			if sb != null:
				sb.draw(ci, r)

	func _draw() -> void:
		var ci: RID = get_canvas_item()
		# Pass 1a: Sculpted 9-slice panels (shared runtime atlas -> batches with 1b & 1c into 1 DC!)
		_draw_panel_list(ci, panel_specs)

		# Pass 1b: Sculpted 9-slice buttons
		for bspec: Dictionary in button_specs:
			var btn: Button = bspec.get("btn", null) as Button
			if btn == null or not is_instance_valid(btn) or not btn.is_visible_in_tree():
				continue
			var r: Rect2 = Rect2(btn.global_position - global_position, btn.size)
			if r.size.x <= 1.0 or r.size.y <= 1.0:
				continue
			var is_act: bool = bool(bspec.get("active", false))
			var sb: StyleBox = null
			if is_act and bspec.get("active_norm", null) != null:
				sb = (bspec["active_hov"] as StyleBox) if btn.is_hovered() else (bspec["active_norm"] as StyleBox)
			elif btn.button_pressed:
				sb = bspec["prs"] as StyleBox
			elif btn.is_hovered():
				sb = bspec["hov"] as StyleBox
			else:
				sb = bspec["norm"] as StyleBox
			if sb != null:
				sb.draw(ci, r)

		# Pass 1c: Overlay pill badges drawn strictly ON TOP of buttons (same runtime atlas -> 0 extra DC!)
		_draw_panel_list(ci, overlay_specs)

		# Pass 2: Draw solid accent bars/tracks in 1 batched DC
		for rspec: Dictionary in rect_specs:
			var ctrl: Control = rspec.get("ctrl", null) as Control
			if ctrl == null or not is_instance_valid(ctrl) or not ctrl.is_visible_in_tree():
				continue
			var r: Rect2 = Rect2(ctrl.global_position - global_position, ctrl.size)
			if r.size.x > 0.5 and r.size.y > 0.5:
				draw_rect(r, rspec["col"] as Color, true)

		# Pass 3: Draw ALL solid-fill HD Retina icons from hud_icons_atlas.png in 1 single DC
		if icon_atlas == null:
			icon_atlas = GameTheme.get_icon_atlas()
		if icon_atlas != null:
			for ispec: Dictionary in icon_specs:
				var ctrl: Control = ispec.get("ctrl", null) as Control
				if ctrl == null or not is_instance_valid(ctrl) or not ctrl.is_visible_in_tree():
					continue
				var r: Rect2 = Rect2(ctrl.global_position - global_position, ctrl.size)
				if r.size.x <= 1.0 or r.size.y <= 1.0:
					continue
				var mode: String = str(ispec.get("mode", "center"))
				var pad: float = float(ispec.get("pad", 10.0))
				var dst: Rect2 = r
				if mode == "center":
					var side: float = maxf(minf(r.size.x, r.size.y) - pad * 2.0, 8.0)
					dst = Rect2(r.position + (r.size - Vector2(side, side)) * 0.5, Vector2(side, side))
				elif mode == "left":
					var side: float = float(ispec.get("sz", 24.0))
					dst = Rect2(r.position.x + pad, r.position.y + (r.size.y - side) * 0.5, side, side)
				draw_texture_rect_region(icon_atlas, dst, ispec["reg"] as Rect2, ispec["tint"] as Color)

		# Pass 4: Draw batched centered short button labels in 1 font-atlas pass
		if not text_specs.is_empty():
			var f: Font = GameTheme.get_font_body_bold()
			if f != null:
				for tspec: Dictionary in text_specs:
					var ctrl: Control = tspec.get("ctrl", null) as Control
					if ctrl == null or not is_instance_valid(ctrl) or not ctrl.is_visible_in_tree():
						continue
					var r: Rect2 = Rect2(ctrl.global_position - global_position, ctrl.size)
					if r.size.x <= 1.0 or r.size.y <= 1.0:
						continue
					var sz: int = int(tspec.get("sz", 13))
					var by: float = r.position.y + (r.size.y + f.get_ascent(sz) - f.get_descent(sz)) * 0.5
					draw_string(f, Vector2(r.position.x, by), str(tspec.get("text", "")), HORIZONTAL_ALIGNMENT_CENTER, r.size.x, sz, tspec["col"] as Color)


var top_bar: PanelContainer = null
var btn_dlc: Button = null
var btn_lang: Button = null
var btn_settings: Button = null

var _margin: MarginContainer = null
var _lbl_player_name: Label = null
var _lbl_balance: Label = null
var _buttons: Array[Button] = []
var _panels: Array[PanelContainer] = []

static func create_shared_styles() -> Dictionary:
	var packed: Dictionary = _build_runtime_skin_atlas()
	var atlas_tex: Texture2D = packed.get("tex", null) as Texture2D
	var regions: Dictionary = packed.get("regions", {}) as Dictionary
	var styles: Dictionary = {
		"_skin_atlas": atlas_tex,
		"empty": StyleBoxEmpty.new(),
		"empty_pad_14_14": make_empty_pad(14.0, 14.0, 14.0, 14.0),
		"empty_pad_14_8": make_empty_pad(14.0, 8.0, 14.0, 8.0),
		"empty_pad_16_12": make_empty_pad(16.0, 12.0, 16.0, 12.0),
		"empty_pad_14_6": make_empty_pad(14.0, 6.0, 14.0, 6.0),
		"empty_pad_18_7": make_empty_pad(18.0, 7.0, 18.0, 7.0),
		"empty_pad_12_6": make_empty_pad(12.0, 6.0, 12.0, 6.0),
		"empty_pad_12_3": make_empty_pad(12.0, 3.0, 12.0, 3.0),
		"empty_btn_left": make_empty_pad(44.0, 6.0, 10.0, 6.0),
		"empty_btn_left_wide": make_empty_pad(48.0, 6.0, 12.0, 6.0),
		"empty_btn_center": make_empty_pad(8.0, 6.0, 8.0, 6.0),
		"panel_matte": _make_atlas_panel(atlas_tex, regions, "skin_panel_matte.png", "matte", 24.0, 4.0, 22.0, 18.0),
		"panel_drawer": _make_atlas_panel(atlas_tex, regions, "skin_panel_matte.png", "matte", 24.0, 4.0, 16.0, 12.0),
		"panel_sidebar": _make_atlas_panel(atlas_tex, regions, "skin_panel_sidebar.png", "sidebar", 24.0, 4.0, 14.0, 14.0),
		"panel_vcard": _make_atlas_panel(atlas_tex, regions, "skin_panel_sidebar.png", "sidebar", 24.0, 4.0, 16.0, 12.0),
		"panel_inset": _make_atlas_panel(atlas_tex, regions, "skin_panel_inset.png", "inset", 16.0, 1.0, 14.0, 10.0),
		"panel_inset_tight": _make_atlas_panel(atlas_tex, regions, "skin_panel_inset.png", "inset", 16.0, 1.0, 14.0, 6.0),
		"panel_topbar": _make_atlas_panel(atlas_tex, regions, "skin_topbar.png", "topbar", 8.0, 0.0, 0.0, 0.0),
		"panel_glass_card": _make_atlas_panel(atlas_tex, regions, "skin_hud_glass_card.png", "glass_card", 18.0, 2.0, 18.0, 7.0),
		"panel_toast": _make_atlas_panel(atlas_tex, regions, "skin_panel_matte.png", "matte", 24.0, 4.0, 20.0, 10.0),
		"input": _make_atlas_panel(atlas_tex, regions, "skin_panel_inset.png", "inset", 16.0, 1.0, 14.0, 10.0),
		"input_focus": _make_atlas_panel(atlas_tex, regions, "skin_hud_glass_card.png", "glass_card", 18.0, 2.0, 14.0, 10.0),
		"pill_soon": _make_soon_pill_style(atlas_tex, regions),
	}
	for variant: String in ["steel", "steel_hover", "steel_pressed", "amber", "amber_hover", "emerald", "emerald_hover", "cobalt", "violet", "magenta", "crimson", "crimson_hover"]:
		styles["btn_" + variant] = _make_atlas_button(atlas_tex, regions, variant, 12.0, 8.0)
	return styles

static func _build_runtime_skin_atlas() -> Dictionary:
	var names: Array[String] = [
		"skin_panel_matte.png", "skin_panel_sidebar.png", "skin_panel_inset.png",
		"skin_topbar.png", "skin_hud_glass_card.png",
		"skin_btn_steel.png", "skin_btn_steel_hover.png", "skin_btn_steel_pressed.png",
		"skin_btn_amber.png", "skin_btn_amber_hover.png",
		"skin_btn_emerald.png", "skin_btn_emerald_hover.png",
		"skin_btn_cobalt.png", "skin_btn_violet.png", "skin_btn_magenta.png",
		"skin_btn_crimson.png", "skin_btn_crimson_hover.png",
	]
	var atlas_img: Image = Image.create(512, 512, false, Image.FORMAT_RGBA8)
	atlas_img.fill(Color(0.0, 0.0, 0.0, 0.0))
	var regions: Dictionary = {}
	var cursor_x: int = 4
	var cursor_y: int = 4
	var row_h: int = 0
	for fn: String in names:
		var tex: Texture2D = GameTheme.get_skin_texture(fn)
		if tex == null:
			continue
		var src: Image = tex.get_image()
		if src == null or src.is_empty():
			continue
		if src.is_compressed():
			src.decompress()
		if src.get_format() != Image.FORMAT_RGBA8:
			src.convert(Image.FORMAT_RGBA8)
		var w: int = src.get_width()
		var h: int = src.get_height()
		if cursor_x + w + 4 > 512:
			cursor_x = 4
			cursor_y += row_h + 4
			row_h = 0
		if cursor_y + h + 4 > 512:
			continue
		atlas_img.blit_rect(src, Rect2i(0, 0, w, h), Vector2i(cursor_x, cursor_y))
		regions[fn] = Rect2(float(cursor_x), float(cursor_y), float(w), float(h))
		cursor_x += w + 4
		row_h = maxi(row_h, h)
	if regions.is_empty():
		return {"tex": null, "regions": {}}
	return {"tex": ImageTexture.create_from_image(atlas_img), "regions": regions}

static func _make_atlas_panel(atlas_tex: Texture2D, regions: Dictionary, fn: String, kind: String, margin_px: float, expand_px: float, pad_x: float, pad_y: float) -> StyleBox:
	if atlas_tex != null and regions.has(fn):
		var sbt: StyleBoxTexture = StyleBoxTexture.new()
		sbt.texture = atlas_tex
		sbt.region_rect = regions[fn] as Rect2
		sbt.texture_margin_left = margin_px; sbt.texture_margin_right = margin_px
		sbt.texture_margin_top = margin_px; sbt.texture_margin_bottom = margin_px
		sbt.expand_margin_left = expand_px; sbt.expand_margin_right = expand_px
		sbt.expand_margin_top = expand_px; sbt.expand_margin_bottom = expand_px
		sbt.content_margin_left = pad_x; sbt.content_margin_right = pad_x
		sbt.content_margin_top = pad_y; sbt.content_margin_bottom = pad_y
		return sbt
	return GameTheme.make_skin_panel(kind, pad_x, pad_y)

static func _make_atlas_button(atlas_tex: Texture2D, regions: Dictionary, variant: String, pad_x: float, pad_y: float) -> StyleBox:
	var fn: String = "skin_btn_" + variant + ".png"
	if atlas_tex != null and regions.has(fn):
		var sbt: StyleBoxTexture = StyleBoxTexture.new()
		sbt.texture = atlas_tex
		sbt.region_rect = regions[fn] as Rect2
		sbt.texture_margin_left = 16.0; sbt.texture_margin_right = 16.0
		sbt.texture_margin_top = 14.0; sbt.texture_margin_bottom = 14.0
		sbt.expand_margin_left = 2.0; sbt.expand_margin_right = 2.0
		sbt.expand_margin_top = 2.0; sbt.expand_margin_bottom = 2.0
		sbt.content_margin_left = pad_x; sbt.content_margin_right = pad_x
		sbt.content_margin_top = pad_y; sbt.content_margin_bottom = pad_y
		return sbt
	return GameTheme.make_skin_button(variant, pad_x, pad_y)

static func make_empty_pad(l: float, t: float, r: float, b: float) -> StyleBoxEmpty:
	var sb: StyleBoxEmpty = StyleBoxEmpty.new()
	sb.content_margin_left = l
	sb.content_margin_top = t
	sb.content_margin_right = r
	sb.content_margin_bottom = b
	return sb

static func _make_soon_pill_style(atlas_tex: Texture2D, regions: Dictionary) -> StyleBox:
	var fn: String = "skin_panel_inset.png"
	if atlas_tex != null and regions.has(fn):
		var sbt: StyleBoxTexture = StyleBoxTexture.new()
		sbt.texture = atlas_tex
		sbt.region_rect = regions[fn] as Rect2
		sbt.texture_margin_left = 8.0; sbt.texture_margin_right = 8.0
		sbt.texture_margin_top = 6.0; sbt.texture_margin_bottom = 6.0
		sbt.modulate_color = Color(0.08, 0.10, 0.14, 0.76)
		return sbt
	return GameTheme.make_panel_box(Color(0.06, 0.08, 0.12, 0.65), Color(1.0, 1.0, 1.0, 0.18), 6, 1, 7.0, 2.0, 0)

static func make_batched_btn(
	batcher: SkinBatchLayer,
	styles: Dictionary,
	text: String,
	variant: String,
	min_sz: Vector2,
	font_sz: int,
	use_display: bool,
	track_list: Array[Button],
	pad_key: String = "empty_btn_center",
	allow_active_amber: bool = false
) -> Button:
	var btn: Button = Button.new()
	btn.text = text
	btn.flat = true
	btn.custom_minimum_size = min_sz
	GameTheme.style_button_fonts(btn, font_sz, use_display, true, GameTheme.COL_TEXT_PRIMARY)
	var sb_pad: StyleBox = styles.get(pad_key, styles.get("empty", null)) as StyleBox
	for st: String in ["normal", "hover", "pressed", "disabled", "focus"]:
		btn.add_theme_stylebox_override(st, sb_pad)
	track_list.append(btn)
	if batcher != null:
		var norm: StyleBox = styles.get("btn_" + variant, styles.get("btn_steel", null)) as StyleBox
		var hov: StyleBox = styles.get("btn_" + variant + "_hover", norm) as StyleBox
		var prs: StyleBox = styles.get("btn_steel_pressed", norm) as StyleBox if variant == "steel" else norm
		var act_n: StyleBox = styles.get("btn_amber", null) as StyleBox if allow_active_amber else null
		var act_h: StyleBox = styles.get("btn_amber_hover", null) as StyleBox if allow_active_amber else null
		batcher.register_button(btn, norm, hov, prs, act_n, act_h)
	return btn

static func make_skin_btn(
	text: String,
	variant: String,
	min_sz: Vector2,
	font_sz: int,
	use_display: bool,
	track_list: Array[Button],
	pad_x: float = 14.0,
	pad_y: float = 8.0
) -> Button:
	var btn: Button = Button.new()
	btn.text = text
	btn.custom_minimum_size = min_sz
	GameTheme.apply_skin_button(btn, variant, font_sz, use_display, pad_x, pad_y)
	track_list.append(btn)
	return btn

static func make_icon_btn(
	icon_name: String,
	variant: String,
	min_sz: Vector2,
	pad_px: float,
	track_list: Array[Button],
	atlas_list: Array[AtlasTexture],
	icon_tint: Color = Color(0.97, 0.98, 1.0, 1.0)
) -> Button:
	var btn: Button = Button.new()
	btn.text = ""
	btn.custom_minimum_size = min_sz
	GameTheme.apply_skin_button(btn, variant, 14, false, pad_px, pad_px)
	btn.icon_alignment = HORIZONTAL_ALIGNMENT_CENTER
	btn.expand_icon = true
	var at: AtlasTexture = GameTheme.make_icon_atlas_texture(icon_name)
	if at != null:
		btn.icon = at
		atlas_list.append(at)
	btn.add_theme_color_override("icon_normal_color", icon_tint)
	btn.add_theme_color_override("icon_hover_color", Color(1.0, 1.0, 1.0, 1.0))
	btn.add_theme_color_override("icon_pressed_color", Color(1.0, 0.96, 0.88, 1.0))
	track_list.append(btn)
	return btn

static func attach_left_icon(
	btn: Button,
	icon_name: String,
	atlas_list: Array[AtlasTexture],
	sep_px: int = 10,
	icon_tint: Color = Color(0.97, 0.98, 1.0, 1.0)
) -> void:
	if btn == null:
		return
	var at: AtlasTexture = GameTheme.make_icon_atlas_texture(icon_name)
	if at != null:
		btn.icon = at
		atlas_list.append(at)
	btn.icon_alignment = HORIZONTAL_ALIGNMENT_LEFT
	btn.expand_icon = true
	btn.add_theme_constant_override("h_separation", sep_px)
	btn.add_theme_color_override("icon_normal_color", icon_tint)
	btn.add_theme_color_override("icon_hover_color", Color(1.0, 1.0, 1.0, 1.0))
	btn.add_theme_color_override("icon_pressed_color", Color(1.0, 0.96, 0.88, 1.0))

static func set_segmented_highlight(btns: Array[Button], active_idx: int, styles: Dictionary) -> void:
	var sb_on: StyleBox = styles.get("btn_amber", null) as StyleBox
	var sb_on_h: StyleBox = styles.get("btn_amber_hover", null) as StyleBox
	var sb_off: StyleBox = styles.get("btn_steel", null) as StyleBox
	var sb_off_h: StyleBox = styles.get("btn_steel_hover", null) as StyleBox
	var sb_off_p: StyleBox = styles.get("btn_steel_pressed", null) as StyleBox
	for i: int in range(btns.size()):
		var active: bool = (i == active_idx)
		btns[i].add_theme_stylebox_override("normal", sb_on if active else sb_off)
		btns[i].add_theme_stylebox_override("hover", sb_on_h if active else sb_off_h)
		btns[i].add_theme_stylebox_override("pressed", sb_on if active else sb_off_p)

static func set_batched_segmented_highlight(batcher: SkinBatchLayer, btns: Array[Button], active_idx: int) -> void:
	if batcher == null:
		return
	for i: int in range(btns.size()):
		batcher.set_button_active(btns[i], i == active_idx)

static func clear_tracked_buttons(btns: Array[Button]) -> void:
	for b: Button in btns:
		if b != null and is_instance_valid(b):
			b.icon = null
			for st: String in ["normal", "hover", "pressed", "disabled", "focus"]:
				b.remove_theme_stylebox_override(st)
	btns.clear()

static func clear_tracked_panels(panels: Array[PanelContainer]) -> void:
	for p: PanelContainer in panels:
		if p != null and is_instance_valid(p):
			p.remove_theme_stylebox_override("panel")
	panels.clear()

static func clear_tracked_atlases(atlases: Array[AtlasTexture]) -> void:
	for at: AtlasTexture in atlases:
		if at != null:
			at.atlas = null
	atlases.clear()

static func toggle_language() -> void:
	GameTheme.emit_ui_sfx("ui_toggle")
	if Localization != null:
		var next_lang: String = Localization.LANG_EN if Localization.get_language() == Localization.LANG_VI else Localization.LANG_VI
		Localization.set_language(next_lang, true)

static func request_quit(host: Node, show_toast_cb: Callable) -> void:
	GameTheme.emit_ui_sfx("ui_back")
	if OS.has_feature("ios") or OS.get_name() == "iOS":
		var msg: String = "Vuốt từ cạnh dưới lên để thoát ứng dụng trên iOS" if (Localization == null or Localization.get_language() == "vi") else "Swipe up from bottom edge to close on iOS"
		if show_toast_cb.is_valid():
			show_toast_cb.call(msg, 2.4)
		return
	if host != null and host.is_inside_tree() and host.get_tree() != null:
		host.get_tree().quit()

func build(chrome_root: Control, batcher: SkinBatchLayer, styles: Dictionary, callbacks: Dictionary) -> void:
	var sb_empty: StyleBox = styles.get("empty", null) as StyleBox

	top_bar = PanelContainer.new()
	top_bar.name = "TopBar"
	top_bar.add_theme_stylebox_override("panel", sb_empty)
	_panels.append(top_bar)
	chrome_root.add_child(top_bar)
	if batcher != null:
		batcher.register_panel(top_bar, styles.get("panel_topbar", null) as StyleBox)

	_margin = MarginContainer.new()
	_margin.name = "TopBarMargin"
	_margin.add_theme_constant_override("margin_left", 16)
	_margin.add_theme_constant_override("margin_right", 16)
	_margin.add_theme_constant_override("margin_top", 7)
	_margin.add_theme_constant_override("margin_bottom", 8)
	top_bar.add_child(_margin)

	var top_row: HBoxContainer = HBoxContainer.new()
	top_row.add_theme_constant_override("separation", 10)
	top_row.alignment = BoxContainer.ALIGNMENT_CENTER
	_margin.add_child(top_row)

	var driver_icon_slot: Control = Control.new()
	driver_icon_slot.custom_minimum_size = Vector2(30.0, 30.0)
	driver_icon_slot.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	driver_icon_slot.mouse_filter = Control.MOUSE_FILTER_IGNORE
	top_row.add_child(driver_icon_slot)
	if batcher != null:
		batcher.register_icon(driver_icon_slot, "driver_user", GameTheme.COL_AMBER_BRIGHT, "full")

	_lbl_player_name = Label.new()
	_lbl_player_name.name = "DriverNameLabel"
	_lbl_player_name.text = ProfileState.DEFAULT_PLAYER_NAME
	GameTheme.style_label(_lbl_player_name, 18, GameTheme.COL_TEXT_PRIMARY, false, true)
	top_row.add_child(_lbl_player_name)

	var btn_edit: Button = _make_batched_icon_btn(batcher, styles, "edit_pencil", "steel", Vector2(52.0, 52.0), 11.0, GameTheme.COL_AMBER_BRIGHT)
	btn_edit.name = "EditNameButton"
	btn_edit.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	_connect_cb(btn_edit, callbacks, "rename")
	top_row.add_child(btn_edit)

	var bal_panel: PanelContainer = PanelContainer.new()
	bal_panel.name = "BalancePanel"
	bal_panel.custom_minimum_size = Vector2(0.0, 50.0)
	bal_panel.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	bal_panel.add_theme_stylebox_override("panel", styles.get("empty_pad_14_6", sb_empty) as StyleBox)
	_panels.append(bal_panel)
	top_row.add_child(bal_panel)
	if batcher != null:
		batcher.register_panel(bal_panel, styles.get("panel_inset_tight", null) as StyleBox)

	_lbl_balance = Label.new()
	_lbl_balance.name = "BalanceLabel"
	_lbl_balance.text = "25.000.000 đ"
	_lbl_balance.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	GameTheme.style_label(_lbl_balance, 18, Color(1.0, 0.84, 0.36, 1.0), true, true)
	bal_panel.add_child(_lbl_balance)

	var btn_add_vnd: Button = _make_batched_icon_btn(batcher, styles, "zoom_in", "emerald", Vector2(52.0, 52.0), 11.0, Color(0.98, 1.0, 0.98, 1.0))
	btn_add_vnd.name = "AddVndButton"
	btn_add_vnd.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	_connect_soon_cb(btn_add_vnd, callbacks, "soon_career_desc")
	top_row.add_child(btn_add_vnd)

	var top_spacer: Control = Control.new()
	top_spacer.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	top_spacer.mouse_filter = Control.MOUSE_FILTER_IGNORE
	top_row.add_child(top_spacer)

	btn_dlc = make_batched_btn(batcher, styles, "DLC", "cobalt", Vector2(98.0, 54.0), 16, true, _buttons, "empty_btn_left")
	btn_dlc.name = "DlcPacksButton"
	btn_dlc.alignment = HORIZONTAL_ALIGNMENT_LEFT
	btn_dlc.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	_connect_cb(btn_dlc, callbacks, "open_dlc")
	top_row.add_child(btn_dlc)
	if batcher != null:
		batcher.register_icon(btn_dlc, "tour_route", Color(0.97, 0.99, 1.0, 1.0), "left", 12.0, 22.0)

	btn_lang = make_batched_btn(batcher, styles, "VI", "amber", Vector2(60.0, 54.0), 17, true, _buttons)
	btn_lang.name = "LanguageToggleButton"
	btn_lang.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	btn_lang.pressed.connect(toggle_language)
	top_row.add_child(btn_lang)

	var btn_events: Button = _make_batched_icon_btn(batcher, styles, "gift", "steel", Vector2(54.0, 54.0), 11.0)
	btn_events.name = "EventsButton"
	btn_events.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	_connect_soon_cb(btn_events, callbacks, "soon_events_desc")
	top_row.add_child(btn_events)

	var btn_trophy: Button = _make_batched_icon_btn(batcher, styles, "trophy", "steel", Vector2(54.0, 54.0), 11.0)
	btn_trophy.name = "AchievementsButton"
	btn_trophy.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	_connect_soon_cb(btn_trophy, callbacks, "soon_driver_desc")
	top_row.add_child(btn_trophy)

	btn_settings = _make_batched_icon_btn(batcher, styles, "settings", "steel", Vector2(54.0, 54.0), 11.0)
	btn_settings.name = "SettingsButton"
	btn_settings.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	_connect_cb(btn_settings, callbacks, "settings")
	top_row.add_child(btn_settings)

	var btn_quit: Button = _make_batched_icon_btn(batcher, styles, "exit_x", "crimson", Vector2(54.0, 54.0), 11.0)
	btn_quit.name = "QuitButton"
	btn_quit.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	_connect_cb(btn_quit, callbacks, "quit")
	top_row.add_child(btn_quit)

func apply_layout(vp_sz: Vector2, safe_left: float, safe_right: float, safe_top: float) -> void:
	if top_bar != null:
		top_bar.position = Vector2(0.0, safe_top)
		top_bar.size = Vector2(maxf(vp_sz.x, 320.0), TOP_BAR_HEIGHT_PX)
	if _margin != null:
		_margin.add_theme_constant_override("margin_left", 16 + int(round(safe_left)))
		_margin.add_theme_constant_override("margin_right", 16 + int(round(safe_right)))

func apply_localized_texts(lang: String) -> void:
	if btn_dlc != null:
		var dlc_txt: String = Localization.t("menu_dlc_short") if Localization != null else "DLC"
		btn_dlc.text = "DLC" if (dlc_txt.is_empty() or dlc_txt == "menu_dlc_short") else dlc_txt
	if btn_lang != null:
		btn_lang.text = "VI" if lang == "vi" else "EN"

func refresh_profile(player_name: String, balance_vnd: int) -> void:
	if _lbl_player_name != null:
		_lbl_player_name.text = player_name
	if _lbl_balance != null:
		_lbl_balance.text = Localization.format_vnd(balance_vnd, true)

func cleanup() -> void:
	clear_tracked_buttons(_buttons)
	clear_tracked_panels(_panels)
	_margin = null
	_lbl_player_name = null
	_lbl_balance = null
	top_bar = null
	btn_dlc = null
	btn_lang = null
	btn_settings = null

func _make_batched_icon_btn(batcher: SkinBatchLayer, styles: Dictionary, icon_name: String, variant: String, min_sz: Vector2, pad_px: float, tint: Color = Color(0.97, 0.98, 1.0, 1.0)) -> Button:
	var btn: Button = make_batched_btn(batcher, styles, "", variant, min_sz, 14, false, _buttons, "empty")
	if batcher != null:
		batcher.register_icon(btn, icon_name, tint, "center", pad_px)
	return btn

func _connect_cb(btn: Button, callbacks: Dictionary, key: String) -> void:
	var cb: Variant = callbacks.get(key, null)
	if cb is Callable and (cb as Callable).is_valid():
		btn.pressed.connect(cb as Callable)

func _connect_soon_cb(btn: Button, callbacks: Dictionary, desc_key: String) -> void:
	var cb: Variant = callbacks.get("soon", null)
	if cb is Callable and (cb as Callable).is_valid():
		btn.pressed.connect((cb as Callable).bind(desc_key))
