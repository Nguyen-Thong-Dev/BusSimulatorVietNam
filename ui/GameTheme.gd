class_name GameTheme
extends RefCounted

# Commercial Sculpted Satin-Glass Game UI Theme Factory (v0.1.18 — BUSSID x ToE3 Standard)
# - Real 4x-supersampled 9-slice StyleBoxTexture skins (satin metallic gradients, top specular
#   hairline highlights, soft outer drop shadows — zero crude flat boxes or harsh orange frames)
# - Unified 40-slot solid-fill HD Retina Icon Atlas (1024x640, 1 Draw Call)
# - Banana-3 realistic leather steering wheel + brushed-aluminum brake/gas pedal sprites
# - Commercial-safe SIL OFL 1.1 Vietnamese fonts (Chakra Petch + Be Vietnam Pro)

const FONT_DISPLAY_BOLD_PATH: String = "res://assets/fonts/ChakraPetch-Bold.ttf"
const FONT_DISPLAY_SEMIBOLD_PATH: String = "res://assets/fonts/ChakraPetch-SemiBold.ttf"
const FONT_BODY_BOLD_PATH: String = "res://assets/fonts/BeVietnamPro-Bold.ttf"
const FONT_BODY_SEMIBOLD_PATH: String = "res://assets/fonts/BeVietnamPro-SemiBold.ttf"

const TEX_EMBLEM_LOGO_PATH: String = "res://assets/textures/ui/bsvn_emblem_logo.png"
const TEX_GARAGE_BG_PATH: String = "res://assets/textures/ui/garage_25d_backdrop.jpg"
const TEX_STEERING_WHEEL_PATH: String = "res://assets/textures/ui/hud_steering_wheel.png"
const TEX_PEDAL_BRAKE_PATH: String = "res://assets/textures/ui/hud_pedal_brake.png"
const TEX_PEDAL_GAS_PATH: String = "res://assets/textures/ui/hud_pedal_gas.png"
const TEX_ICON_ATLAS_PATH: String = "res://assets/textures/ui/hud_icons_atlas.png"
const SKINS_DIR: String = "res://assets/textures/ui/skins/"

const ICON_CELL_PX: int = 128
const ICON_COLS: int = 8
const ICON_INDICES: Dictionary = {
	"pause": 0, "eye_open": 1, "eye_slash": 2, "headlight": 3, "high_beam": 4,
	"hazard": 5, "horn": 6, "camera": 7,
	"parking_brake": 8, "wiper": 9, "retarder": 10, "door_front": 11,
	"luggage": 12, "kneel": 13, "more_dots": 14, "dots_drawer": 14, "rescue": 15,
	"mirror": 16, "cabin_led": 17, "dome_light": 17, "quick_look": 17, "look_right": 17, "telemetry": 18,
	"turn_left": 19, "arrow_left": 19, "turn_right": 20, "arrow_right": 20,
	"grid_drawer": 21, "zoom_in": 22, "zoom_out": 23,
	"wheel": 24, "gyro": 25, "arrows_lr": 26, "settings": 27,
	"garage_wrench": 28, "garage": 28, "play_drive": 29, "trophy": 30, "gift": 31,
	"edit_pencil": 32, "gear_edit": 32, "exit_x": 33, "fuel": 34, "air_gauge": 35,
	"career_brief": 36, "tour_route": 37, "multiplayer": 38, "driver_user": 39,
}

# --- Master Industrial Charcoal & Warm Amber Palette ---
const COL_BG_DARK: Color = Color(0.10, 0.11, 0.135, 0.96)
const COL_PANEL_MATTE: Color = Color(0.135, 0.148, 0.175, 0.96)
const COL_PANEL_HEADER: Color = Color(0.10, 0.11, 0.132, 0.97)
const COL_PANEL_INSET: Color = Color(0.085, 0.095, 0.115, 0.94)
const COL_TOPBAR_BG: Color = Color(0.11, 0.12, 0.145, 0.95)

const COL_AMBER: Color = Color(0.95, 0.52, 0.03, 1.0)
const COL_AMBER_BRIGHT: Color = Color(1.0, 0.66, 0.15, 1.0)
const COL_AMBER_DARK: Color = Color(0.64, 0.31, 0.01, 1.0)
const COL_AMBER_BORDER: Color = Color(0.92, 0.54, 0.08, 0.68)

const COL_STEEL_BTN: Color = Color(0.22, 0.245, 0.285, 0.97)
const COL_STEEL_HOVER: Color = Color(0.29, 0.32, 0.37, 0.99)
const COL_STEEL_BORDER: Color = Color(0.46, 0.50, 0.57, 0.55)
const COL_STEEL_DARK: Color = Color(0.15, 0.165, 0.195, 0.96)

const COL_PLAY_FREE: Color = Color(0.12, 0.56, 0.21, 1.0)
const COL_PLAY_FREE_HL: Color = Color(0.22, 0.72, 0.32, 1.0)
const COL_PLAY_CAREER: Color = Color(0.09, 0.38, 0.68, 1.0)
const COL_PLAY_CAREER_HL: Color = Color(0.18, 0.52, 0.84, 1.0)
const COL_PLAY_TOUR: Color = Color(0.41, 0.16, 0.66, 1.0)
const COL_PLAY_TOUR_HL: Color = Color(0.54, 0.26, 0.80, 1.0)
const COL_PLAY_MULTI: Color = Color(0.56, 0.13, 0.48, 1.0)
const COL_PLAY_MULTI_HL: Color = Color(0.70, 0.22, 0.60, 1.0)

const COL_RED_CLOSE: Color = Color(0.78, 0.14, 0.16, 1.0)
const COL_RED_CLOSE_HL: Color = Color(0.92, 0.22, 0.24, 1.0)

const COL_TEXT_PRIMARY: Color = Color(0.96, 0.97, 0.99, 1.0)
const COL_TEXT_MUTED: Color = Color(0.72, 0.76, 0.82, 1.0)
const COL_TEXT_AMBER: Color = Color(1.0, 0.64, 0.14, 1.0)
const COL_TEXT_GOOD: Color = Color(0.44, 0.90, 0.44, 1.0)
const COL_TEXT_WARN: Color = Color(1.0, 0.78, 0.22, 1.0)
const COL_TEXT_DANGER: Color = Color(1.0, 0.38, 0.34, 1.0)

static var _font_display_bold: Font = null
static var _font_display_semibold: Font = null
static var _font_body_bold: Font = null
static var _font_body_semibold: Font = null
static var _skin_tex_cache: Dictionary = {}
static var _icon_atlas_tex: Texture2D = null


static func _load_font_batched(path: String) -> Font:
	if not ResourceLoader.exists(path): return null
	var f: Font = ResourceLoader.load(path) as Font
	if f is FontFile:
		(f as FontFile).subpixel_positioning = TextServer.SUBPIXEL_POSITIONING_DISABLED
	return f


static func get_font_display_bold() -> Font:
	if _font_display_bold == null: _font_display_bold = _load_font_batched(FONT_DISPLAY_BOLD_PATH)
	return _font_display_bold if _font_display_bold != null else ThemeDB.fallback_font


static func get_font_display_semibold() -> Font:
	if _font_display_semibold == null: _font_display_semibold = _load_font_batched(FONT_DISPLAY_SEMIBOLD_PATH)
	return _font_display_semibold if _font_display_semibold != null else ThemeDB.fallback_font


static func get_font_body_bold() -> Font:
	if _font_body_bold == null: _font_body_bold = _load_font_batched(FONT_BODY_BOLD_PATH)
	return _font_body_bold if _font_body_bold != null else ThemeDB.fallback_font


static func get_font_body_semibold() -> Font:
	if _font_body_semibold == null: _font_body_semibold = _load_font_batched(FONT_BODY_SEMIBOLD_PATH)
	return _font_body_semibold if _font_body_semibold != null else ThemeDB.fallback_font


static func get_skin_texture(skin_name: String) -> Texture2D:
	if _skin_tex_cache.has(skin_name):
		return _skin_tex_cache[skin_name] as Texture2D
	var path: String = SKINS_DIR + skin_name
	if not path.ends_with(".png"):
		path += ".png"
	if ResourceLoader.exists(path):
		var tex: Texture2D = ResourceLoader.load(path) as Texture2D
		if tex != null:
			_skin_tex_cache[skin_name] = tex
			return tex
	return null


static func get_icon_atlas() -> Texture2D:
	if _icon_atlas_tex == null and ResourceLoader.exists(TEX_ICON_ATLAS_PATH):
		_icon_atlas_tex = ResourceLoader.load(TEX_ICON_ATLAS_PATH) as Texture2D
	return _icon_atlas_tex


static func get_icon_region(icon_name: String) -> Rect2:
	var idx: int = int(ICON_INDICES.get(icon_name, -1))
	if idx < 0:
		return Rect2()
	var col: int = idx % ICON_COLS
	var row: int = idx / ICON_COLS
	return Rect2(float(col * ICON_CELL_PX), float(row * ICON_CELL_PX), float(ICON_CELL_PX), float(ICON_CELL_PX))


static func make_icon_atlas_texture(icon_name: String) -> AtlasTexture:
	var atlas: Texture2D = get_icon_atlas()
	var reg: Rect2 = get_icon_region(icon_name)
	if atlas == null or reg.size.x <= 0.0:
		return null
	var at: AtlasTexture = AtlasTexture.new()
	at.atlas = atlas
	at.region = reg
	return at


static func clear_static_skin_cache() -> void:
	_skin_tex_cache.clear()
	_icon_atlas_tex = null


static func clear_static_font_cache() -> void:
	_font_display_bold = null
	_font_display_semibold = null
	_font_body_bold = null
	_font_body_semibold = null
	clear_static_skin_cache()


static func make_skin_panel(
	kind: String = "matte",
	pad_x: float = 18.0,
	pad_y: float = 14.0
) -> StyleBox:
	var skin_file: String = "skin_panel_matte.png"
	var margin_px: float = 24.0
	var expand_px: float = 4.0
	match kind:
		"sidebar":
			skin_file = "skin_panel_sidebar.png"
			margin_px = 24.0
			expand_px = 4.0
		"inset":
			skin_file = "skin_panel_inset.png"
			margin_px = 16.0
			expand_px = 1.0
		"topbar":
			skin_file = "skin_topbar.png"
			margin_px = 8.0
			expand_px = 0.0
		"glass_card":
			skin_file = "skin_hud_glass_card.png"
			margin_px = 18.0
			expand_px = 2.0
		"pedal_pad":
			skin_file = "skin_hud_pedal_pad.png"
			margin_px = 22.0
			expand_px = 2.0
		_:
			skin_file = "skin_panel_matte.png"
			margin_px = 24.0
			expand_px = 4.0

	var tex: Texture2D = get_skin_texture(skin_file)
	if tex != null:
		var sbt: StyleBoxTexture = StyleBoxTexture.new()
		sbt.texture = tex
		sbt.texture_margin_left = margin_px
		sbt.texture_margin_right = margin_px
		sbt.texture_margin_top = margin_px
		sbt.texture_margin_bottom = margin_px
		sbt.expand_margin_left = expand_px
		sbt.expand_margin_right = expand_px
		sbt.expand_margin_top = expand_px
		sbt.expand_margin_bottom = expand_px
		sbt.content_margin_left = pad_x
		sbt.content_margin_right = pad_x
		sbt.content_margin_top = pad_y
		sbt.content_margin_bottom = pad_y
		return sbt
	return make_panel_box(COL_PANEL_MATTE, COL_STEEL_BORDER, 12, 1, pad_x, pad_y, 8)


static func make_skin_button(
	variant: String = "steel",
	pad_x: float = 14.0,
	pad_y: float = 8.0
) -> StyleBox:
	var tex: Texture2D = get_skin_texture("skin_btn_" + variant + ".png")
	if tex != null:
		var sbt: StyleBoxTexture = StyleBoxTexture.new()
		sbt.texture = tex
		sbt.texture_margin_left = 16.0
		sbt.texture_margin_right = 16.0
		sbt.texture_margin_top = 14.0
		sbt.texture_margin_bottom = 14.0
		sbt.expand_margin_left = 2.0
		sbt.expand_margin_right = 2.0
		sbt.expand_margin_top = 2.0
		sbt.expand_margin_bottom = 2.0
		sbt.content_margin_left = pad_x
		sbt.content_margin_right = pad_x
		sbt.content_margin_top = pad_y
		sbt.content_margin_bottom = pad_y
		return sbt
	return make_bevel_button(COL_STEEL_BTN, COL_STEEL_BORDER, 10, pad_x, pad_y, 2)


static func make_skin_tab(is_active: bool, pad_x: float = 14.0, pad_y: float = 8.0) -> StyleBox:
	var tex: Texture2D = get_skin_texture("skin_tab_active.png" if is_active else "skin_tab_inactive.png")
	if tex != null:
		var sbt: StyleBoxTexture = StyleBoxTexture.new()
		sbt.texture = tex
		sbt.texture_margin_left = 14.0
		sbt.texture_margin_right = 14.0
		sbt.texture_margin_top = 12.0
		sbt.texture_margin_bottom = 6.0
		sbt.content_margin_left = pad_x
		sbt.content_margin_right = pad_x
		sbt.content_margin_top = pad_y
		sbt.content_margin_bottom = pad_y
		return sbt
	return make_tab_box(is_active)


static func apply_skin_button(
	btn: Button,
	variant: String = "steel",
	font_size: int = 16,
	use_display: bool = false,
	pad_x: float = 14.0,
	pad_y: float = 8.0
) -> void:
	if btn == null:
		return
	var sb_norm: StyleBox = make_skin_button(variant, pad_x, pad_y)
	var hover_var: String = variant + "_hover"
	if get_skin_texture("skin_btn_" + hover_var + ".png") == null:
		hover_var = variant
	var sb_hov: StyleBox = make_skin_button(hover_var, pad_x, pad_y)
	var press_var: String = "steel_pressed" if variant == "steel" else variant
	var sb_prs: StyleBox = make_skin_button(press_var, pad_x, pad_y)
	btn.add_theme_stylebox_override("normal", sb_norm)
	btn.add_theme_stylebox_override("hover", sb_hov)
	btn.add_theme_stylebox_override("pressed", sb_prs)
	btn.add_theme_stylebox_override("disabled", sb_norm)
	style_button_fonts(btn, font_size, use_display, true, COL_TEXT_PRIMARY)


static func make_panel_box(bg: Color = COL_PANEL_MATTE, border: Color = COL_STEEL_BORDER, radius: int = 12, border_w: int = 1, pad_x: float = 16.0, pad_y: float = 12.0, shadow_sz: int = 8) -> StyleBoxFlat:
	var sb: StyleBoxFlat = StyleBoxFlat.new()
	sb.bg_color = bg
	sb.border_color = border
	sb.set_border_width_all(border_w)
	sb.set_corner_radius_all(radius)
	sb.content_margin_left = pad_x
	sb.content_margin_right = pad_x
	sb.content_margin_top = pad_y
	sb.content_margin_bottom = pad_y
	if shadow_sz > 0:
		sb.shadow_color = Color(0.0, 0.0, 0.0, 0.45)
		sb.shadow_size = shadow_sz
		sb.shadow_offset = Vector2(0.0, 3.0)
	return sb


static func make_bevel_button(bg: Color, border_top: Color, radius: int = 9, pad_x: float = 12.0, pad_y: float = 7.0, bottom_depth: int = 2) -> StyleBoxFlat:
	var sb: StyleBoxFlat = StyleBoxFlat.new()
	sb.bg_color = bg
	sb.border_color = border_top
	sb.border_width_left = 1
	sb.border_width_right = 1
	sb.border_width_top = 1
	sb.border_width_bottom = maxi(bottom_depth, 1)
	sb.set_corner_radius_all(radius)
	sb.content_margin_left = pad_x
	sb.content_margin_right = pad_x
	sb.content_margin_top = pad_y
	sb.content_margin_bottom = pad_y + float(maxi(bottom_depth - 1, 0)) * 0.4
	return sb


static func make_tab_box(is_active: bool) -> StyleBoxFlat:
	var sb: StyleBoxFlat = StyleBoxFlat.new()
	sb.bg_color = COL_AMBER if is_active else Color(0.18, 0.20, 0.24, 0.96)
	sb.border_color = COL_AMBER_BRIGHT if is_active else Color(0.32, 0.36, 0.42, 0.72)
	sb.border_width_left = 1
	sb.border_width_right = 1
	sb.border_width_top = 1
	sb.border_width_bottom = 0
	sb.corner_radius_top_left = 8
	sb.corner_radius_top_right = 8
	sb.content_margin_left = 14.0
	sb.content_margin_right = 14.0
	sb.content_margin_top = 8.0
	sb.content_margin_bottom = 8.0
	return sb


static func make_slider_track() -> StyleBoxFlat:
	var sb: StyleBoxFlat = StyleBoxFlat.new()
	sb.bg_color = Color(0.24, 0.27, 0.32, 1.0)
	sb.border_color = Color(0.12, 0.14, 0.17, 1.0)
	sb.set_border_width_all(1)
	sb.set_corner_radius_all(6)
	sb.content_margin_top = 6.0
	sb.content_margin_bottom = 6.0
	return sb


static func make_slider_fill() -> StyleBoxFlat:
	var sb: StyleBoxFlat = StyleBoxFlat.new()
	sb.bg_color = COL_AMBER
	sb.set_corner_radius_all(6)
	sb.content_margin_top = 6.0
	sb.content_margin_bottom = 6.0
	return sb


static func style_label(lbl: Label, size_px: int = 15, col: Color = COL_TEXT_PRIMARY, use_display: bool = false, bold: bool = true) -> void:
	if lbl == null:
		return
	var f: Font = (get_font_display_bold() if bold else get_font_display_semibold()) if use_display else (get_font_body_bold() if bold else get_font_body_semibold())
	lbl.add_theme_font_override("font", f)
	lbl.add_theme_font_size_override("font_size", size_px)
	lbl.add_theme_color_override("font_color", col)


static func style_button_fonts(btn: Button, size_px: int = 15, use_display: bool = false, bold: bool = true, col: Color = COL_TEXT_PRIMARY) -> void:
	if btn == null:
		return
	var f: Font = (get_font_display_bold() if bold else get_font_display_semibold()) if use_display else (get_font_body_bold() if bold else get_font_body_semibold())
	btn.add_theme_font_override("font", f)
	btn.add_theme_font_size_override("font_size", size_px)
	btn.add_theme_color_override("font_color", col)
	btn.add_theme_color_override("font_hover_color", Color(1.0, 1.0, 1.0, 1.0))
	btn.add_theme_color_override("font_pressed_color", Color(1.0, 0.96, 0.88, 1.0))
	btn.add_theme_color_override("font_disabled_color", Color(0.55, 0.58, 0.62, 0.90))
	btn.focus_mode = Control.FOCUS_NONE


static func emit_ui_sfx(sfx_id: String = "ui_click") -> void:
	var loop: MainLoop = Engine.get_main_loop()
	if loop is SceneTree and (loop as SceneTree).root != null:
		var eb: Node = (loop as SceneTree).root.get_node_or_null("EventBus")
		if eb != null and eb.has_signal("ui_sfx_requested"):
			eb.emit_signal("ui_sfx_requested", sfx_id)
