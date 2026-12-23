class_name GameTheme
extends RefCounted

# Unified Commercial BUSSID-Grade Game UI Theme Factory (v0.1.16)
# - Industrial Charcoal / Gunmetal matte surfaces + Warm Amber-Orange (#F08200) accents
# - Tactile beveled game buttons, color-coded Play Mode styles, bold red close X
# - Bundles commercial-safe OFL Vietnamese-complete fonts (Chakra Petch + Be Vietnam Pro)
# - Eliminates 100% of generic AI dark-navy/cyan glassmorphism styling

const FONT_DISPLAY_BOLD_PATH: String = "res://assets/fonts/ChakraPetch-Bold.ttf"
const FONT_DISPLAY_SEMIBOLD_PATH: String = "res://assets/fonts/ChakraPetch-SemiBold.ttf"
const FONT_BODY_BOLD_PATH: String = "res://assets/fonts/BeVietnamPro-Bold.ttf"
const FONT_BODY_SEMIBOLD_PATH: String = "res://assets/fonts/BeVietnamPro-SemiBold.ttf"

const TEX_EMBLEM_LOGO_PATH: String = "res://assets/textures/ui/bsvn_emblem_logo.png"
const TEX_GARAGE_BG_PATH: String = "res://assets/textures/ui/garage_25d_backdrop.jpg"
const TEX_STEERING_WHEEL_PATH: String = "res://assets/textures/ui/hud_steering_wheel.png"

# --- Master Industrial Charcoal & Warm Amber Palette ---
const COL_BG_DARK: Color = Color(0.11, 0.12, 0.14, 0.96)          # #1C1E24
const COL_PANEL_MATTE: Color = Color(0.145, 0.157, 0.180, 0.96)   # #25282E
const COL_PANEL_HEADER: Color = Color(0.105, 0.115, 0.135, 0.97)  # #1B1D22
const COL_PANEL_INSET: Color = Color(0.10, 0.11, 0.13, 0.94)      # #1A1C21
const COL_TOPBAR_BG: Color = Color(0.12, 0.13, 0.15, 0.94)        # #1F2126

const COL_AMBER: Color = Color(0.94, 0.51, 0.02, 1.0)             # #F08200 (BUSSID Active Amber)
const COL_AMBER_BRIGHT: Color = Color(1.0, 0.63, 0.12, 1.0)       # #FFA11F
const COL_AMBER_DARK: Color = Color(0.64, 0.31, 0.01, 1.0)        # #A34F03
const COL_AMBER_BORDER: Color = Color(0.90, 0.49, 0.04, 0.92)     # #E67D0A

const COL_STEEL_BTN: Color = Color(0.24, 0.26, 0.29, 0.97)        # #3D424A
const COL_STEEL_HOVER: Color = Color(0.31, 0.34, 0.38, 0.99)      # #4F5761
const COL_STEEL_BORDER: Color = Color(0.40, 0.43, 0.48, 0.85)     # #666E7A
const COL_STEEL_DARK: Color = Color(0.16, 0.175, 0.20, 0.96)      # #292D33

# Play Mode Color-Coded Tactile Buttons (BUSSID reference)
const COL_PLAY_FREE: Color = Color(0.12, 0.52, 0.13, 1.0)         # #1F8521 (Green)
const COL_PLAY_FREE_HL: Color = Color(0.22, 0.68, 0.22, 1.0)
const COL_PLAY_CAREER: Color = Color(0.08, 0.36, 0.62, 1.0)       # #145C9E (Blue)
const COL_PLAY_CAREER_HL: Color = Color(0.16, 0.48, 0.78, 1.0)
const COL_PLAY_TOUR: Color = Color(0.40, 0.14, 0.64, 1.0)         # #6624A3 (Purple)
const COL_PLAY_TOUR_HL: Color = Color(0.52, 0.24, 0.78, 1.0)
const COL_PLAY_MULTI: Color = Color(0.54, 0.11, 0.48, 1.0)        # #8A1C7A (Magenta)
const COL_PLAY_MULTI_HL: Color = Color(0.68, 0.20, 0.60, 1.0)

const COL_RED_CLOSE: Color = Color(0.75, 0.13, 0.15, 1.0)         # #BF2126
const COL_RED_CLOSE_HL: Color = Color(0.90, 0.20, 0.22, 1.0)

const COL_TEXT_PRIMARY: Color = Color(0.96, 0.97, 0.98, 1.0)
const COL_TEXT_MUTED: Color = Color(0.72, 0.75, 0.80, 1.0)
const COL_TEXT_AMBER: Color = Color(1.0, 0.60, 0.08, 1.0)
const COL_TEXT_GOOD: Color = Color(0.54, 0.90, 0.36, 1.0)
const COL_TEXT_WARN: Color = Color(1.0, 0.78, 0.22, 1.0)
const COL_TEXT_DANGER: Color = Color(1.0, 0.36, 0.32, 1.0)

static var _font_display_bold: Font = null
static var _font_display_semibold: Font = null
static var _font_body_bold: Font = null
static var _font_body_semibold: Font = null


static func get_font_display_bold() -> Font:
	if _font_display_bold == null and ResourceLoader.exists(FONT_DISPLAY_BOLD_PATH):
		_font_display_bold = ResourceLoader.load(FONT_DISPLAY_BOLD_PATH) as Font
	return _font_display_bold if _font_display_bold != null else ThemeDB.fallback_font


static func get_font_display_semibold() -> Font:
	if _font_display_semibold == null and ResourceLoader.exists(FONT_DISPLAY_SEMIBOLD_PATH):
		_font_display_semibold = ResourceLoader.load(FONT_DISPLAY_SEMIBOLD_PATH) as Font
	return _font_display_semibold if _font_display_semibold != null else ThemeDB.fallback_font


static func get_font_body_bold() -> Font:
	if _font_body_bold == null and ResourceLoader.exists(FONT_BODY_BOLD_PATH):
		_font_body_bold = ResourceLoader.load(FONT_BODY_BOLD_PATH) as Font
	return _font_body_bold if _font_body_bold != null else ThemeDB.fallback_font


static func get_font_body_semibold() -> Font:
	if _font_body_semibold == null and ResourceLoader.exists(FONT_BODY_SEMIBOLD_PATH):
		_font_body_semibold = ResourceLoader.load(FONT_BODY_SEMIBOLD_PATH) as Font
	return _font_body_semibold if _font_body_semibold != null else ThemeDB.fallback_font


static func clear_static_font_cache() -> void:
	_font_display_bold = null
	_font_display_semibold = null
	_font_body_bold = null
	_font_body_semibold = null


static func make_panel_box(
	bg: Color = COL_PANEL_MATTE,
	border: Color = COL_AMBER_BORDER,
	radius: int = 8,
	border_w: int = 2,
	pad_x: float = 14.0,
	pad_y: float = 10.0,
	shadow_sz: int = 6
) -> StyleBoxFlat:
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
		sb.shadow_offset = Vector2(0.0, 2.0)
	return sb


static func make_bevel_button(
	bg: Color,
	border_top: Color,
	radius: int = 6,
	pad_x: float = 10.0,
	pad_y: float = 5.0,
	bottom_depth: int = 3
) -> StyleBoxFlat:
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
	if is_active:
		sb.bg_color = COL_AMBER
		sb.border_color = COL_AMBER_BRIGHT
	else:
		sb.bg_color = Color(0.19, 0.21, 0.24, 0.96)
		sb.border_color = Color(0.32, 0.35, 0.39, 0.80)
	sb.border_width_left = 1
	sb.border_width_right = 1
	sb.border_width_top = 1
	sb.border_width_bottom = 0
	sb.corner_radius_top_left = 6
	sb.corner_radius_top_right = 6
	sb.corner_radius_bottom_left = 0
	sb.corner_radius_bottom_right = 0
	sb.content_margin_left = 12.0
	sb.content_margin_right = 12.0
	sb.content_margin_top = 6.0
	sb.content_margin_bottom = 6.0
	return sb


static func make_slider_track() -> StyleBoxFlat:
	var sb: StyleBoxFlat = StyleBoxFlat.new()
	sb.bg_color = Color(0.28, 0.30, 0.34, 1.0)
	sb.border_color = Color(0.14, 0.15, 0.18, 1.0)
	sb.set_border_width_all(1)
	sb.set_corner_radius_all(4)
	sb.content_margin_top = 4.0
	sb.content_margin_bottom = 4.0
	return sb


static func make_slider_fill() -> StyleBoxFlat:
	var sb: StyleBoxFlat = StyleBoxFlat.new()
	sb.bg_color = COL_AMBER
	sb.set_corner_radius_all(4)
	sb.content_margin_top = 4.0
	sb.content_margin_bottom = 4.0
	return sb


static func style_label(
	lbl: Label,
	size_px: int = 13,
	col: Color = COL_TEXT_PRIMARY,
	use_display: bool = false,
	bold: bool = true
) -> void:
	if lbl == null:
		return
	var f: Font = (get_font_display_bold() if bold else get_font_display_semibold()) if use_display else (get_font_body_bold() if bold else get_font_body_semibold())
	lbl.add_theme_font_override("font", f)
	lbl.add_theme_font_size_override("font_size", size_px)
	lbl.add_theme_color_override("font_color", col)


static func style_button_fonts(
	btn: Button,
	size_px: int = 13,
	use_display: bool = false,
	bold: bool = true,
	col: Color = COL_TEXT_PRIMARY
) -> void:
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
	if loop is SceneTree:
		var root_node: Window = (loop as SceneTree).root
		if root_node != null:
			var eb: Node = root_node.get_node_or_null("EventBus")
			if eb != null and eb.has_signal("ui_sfx_requested"):
				eb.emit_signal("ui_sfx_requested", sfx_id)
