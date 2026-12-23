class_name MainMenu
extends Control

# Commercial BUSSID-Style 2.5D Hybrid Garage Main Menu Hub (v0.1.16)
# - Layer 0: Banana-3 garage_25d_backdrop.jpg (subtle parallax) + hanging bsvn_emblem_logo.png
# - Layer 1: Transparent SubViewport rendering live vn_bluesky_45.glb on interactive 360-deg
#   turntable with MultiMesh seat/curtain batching & exterior showcase culling (< 80 total DC),
#   ContactShadowAO grounding, AgX hangar studio lighting, and live Door/Luggage/Lights/Hazard
# - Layer 2: Safe-area aware Industrial Charcoal + Warm Amber (#F08200) BUSSID chrome,
#   single-atlas batched 0-Emoji vector icons, Free Mode Launch Picker, Live 3D Garage Drawer,
#   Rename Driver, Roadmap Preview, and shared SettingsModal (in_game_mode = false)
# - Strictly 0 emoji glyphs, iOS DEVICE_ID_EMULATION guarded, 0 orphan / 0 RID leaks on exit.

const BUS_GLB_PATH: String = GameConstants.DEFAULT_PRIMARY_BUS_GLB
const CONTACT_AO_PATH: String = "res://assets/textures/vehicles/bus_contact_ao.png"
const MAIN_SCENE_PATH: String = "res://scenes/Main.tscn"

const MAX_CUSTOM_LIVERY_BYTES: int = 16777216
const MAX_CUSTOM_LIVERY_DIM: int = 2048

const HERO_YAW_DEG: float = -32.0
const CURBSIDE_DOOR_YAW_DEG: float = 36.0
const FRONT_DOOR_DEFAULT_ANGLE_DEG: float = -118.0
const FRONT_DOOR_DURATION_SEC: float = 1.15
const DOOR_FRONT_ARM_R0: Vector3 = Vector3(0.125, 0.180, -0.450)
const LUGGAGE_DEFAULT_ANGLE_DEG: float = 62.0
const LUGGAGE_DURATION_SEC: float = 0.78
const LUGGAGE_BAY_STAGGER_SEC: float = 0.08
const HAZARD_BLINK_SEC: float = 0.44

const CAM_POS_MENU: Vector3 = Vector3(1.12, 2.48, -16.4)
const CAM_LOOK_MENU: Vector3 = Vector3(1.12, 1.84, 0.0)
const CAM_POS_GARAGE: Vector3 = Vector3(-1.32, 2.44, -17.0)
const CAM_LOOK_GARAGE: Vector3 = Vector3(-1.32, 1.82, 0.0)

const ZONE_IDS: Array[String] = ["yard", "bumps", "mountain", "highway"]
const PASSENGER_PRESETS: Array[int] = [0, 15, 28, 45]
const LUGGAGE_PRESETS: Array[float] = [0.0, 420.0, 900.0]
const FUEL_PRESETS: Array[float] = [0.25, 0.50, 0.85, 1.0]

const LUGGAGE_NAMES: Array[String] = [
	"LuggageDoor_L1", "LuggageDoor_L2", "LuggageDoor_L3",
	"LuggageDoor_R1", "LuggageDoor_R2", "LuggageDoor_R3",
]
const HEADLIGHT_NAMES: Array[String] = ["Light_Head_L", "Light_Head_R"]
const TAILLIGHT_NAMES: Array[String] = ["Light_Brake_L", "Light_Brake_R"]
const TURN_LIGHT_NAMES: Array[String] = [
	"Light_Turn_FL", "Light_Turn_FR", "Light_Turn_RL", "Light_Turn_RR",
]

# Sub-pixel cockpit / ceiling micro-meshes hidden in 16m exterior garage turntable to keep < 80 DC
const GARAGE_HIDDEN_INTERIOR_NODES: Array[String] = [
	"Btn_DoorFront", "Btn_DoorMid", "Btn_Hazard", "Btn_Headlights",
	"Btn_HighBeam", "Btn_ParkingBrake", "Btn_Retarder", "Btn_Wiper",
	"Needle_RPM", "Needle_Speed", "Dash_Backlight", "Dash_LCD_Surface",
	"Dash_Trim_Inlay", "GearLever", "ParkingBrakeLever", "Pedal_Brake",
	"Pedal_Gas", "Stalk_Left", "Stalk_Right",
	"MirrorSurface_L", "MirrorSurface_R",
	"Cabin_Ceiling_LED", "Cabin_Overhead_Racks", "Cabin_Overhead_TV",
]

const ICON_SLOT_ONLINE: int = 0
const ICON_SLOT_AVATAR: int = 1
const ICON_SLOT_PENCIL: int = 2
const ICON_SLOT_COIN: int = 3
const ICON_SLOT_PLUS: int = 4
const ICON_SLOT_GIFT: int = 5
const ICON_SLOT_TROPHY: int = 6
const ICON_SLOT_SETTINGS: int = 7
const ICON_SLOT_CLOSE_X: int = 8
const ICON_SLOT_COUNT: int = 9
const ICON_CELL_PX: int = 32


# Single-Draw-Call Batched Bevel Panel & Button Backdrop Painter (cuts 2D UI DC by ~35)
class _BatchChromePainter extends Control:
	var panel_bg: Color = GameTheme.COL_PANEL_MATTE
	var panel_border: Color = GameTheme.COL_AMBER_BORDER
	var panel_border_w: float = 2.0
	var bottom_border_only: bool = false
	var extra_rects: Array[Dictionary] = []
	var button_specs: Array[Dictionary] = []

	func _ready() -> void:
		mouse_filter = Control.MOUSE_FILTER_IGNORE

	func _draw() -> void:
		var r: Rect2 = Rect2(Vector2.ZERO, size)
		if r.size.x <= 1.0 or r.size.y <= 1.0:
			return
		# Strictly filled draw_rect(..., true) calls only so Godot 4 Vulkan batches EVERY rect into 1 Draw Call!
		if bottom_border_only:
			draw_rect(r, panel_bg, true)
			draw_rect(Rect2(0.0, r.size.y - panel_border_w, r.size.x, panel_border_w), panel_border, true)
		elif panel_border_w > 0.0:
			draw_rect(r, panel_border, true)
			draw_rect(r.grow(-panel_border_w), panel_bg, true)
		else:
			draw_rect(r, panel_bg, true)

		for ex: Dictionary in extra_rects:
			var ctrl: Control = ex.get("ctrl", null) as Control
			var er: Rect2 = Rect2()
			if ctrl != null and is_instance_valid(ctrl):
				if not ctrl.is_visible_in_tree():
					continue
				er = Rect2(ctrl.global_position - global_position, ctrl.size)
			else:
				er = ex.get("rect", Rect2()) as Rect2
			if er.size.x <= 0.5 or er.size.y <= 0.5:
				continue
			var bg_c: Color = ex.get("bg", GameTheme.COL_PANEL_INSET) as Color
			var bd_c: Color = ex.get("border", Color(0.0, 0.0, 0.0, 0.0)) as Color
			if bd_c.a > 0.01:
				draw_rect(er, bd_c, true)
				draw_rect(er.grow(-1.0), bg_c, true)
			else:
				draw_rect(er, bg_c, true)

		for spec: Dictionary in button_specs:
			var btn: Button = spec.get("btn", null) as Button
			if btn == null or not is_instance_valid(btn) or not btn.is_visible_in_tree():
				continue
			var br: Rect2 = Rect2(btn.global_position - global_position, btn.size)
			var is_hl: bool = btn.is_hovered() or btn.button_pressed
			var bg: Color = (spec["hover_bg"] as Color) if is_hl else (spec["bg"] as Color)
			var bd: Color = (spec["hover_border"] as Color) if is_hl else (spec["border"] as Color)
			# Crisp beveled tactile button using 100% filled rects (single batch!)
			draw_rect(br, bd, true)
			var inner: Rect2 = br.grow(-1.0)
			draw_rect(inner, bg.darkened(0.34), true)
			draw_rect(Rect2(inner.position.x, inner.position.y, inner.size.x, maxf(inner.size.y - 3.0, 1.0)), bg, true)
			draw_rect(Rect2(inner.position.x, inner.position.y, inner.size.x, 1.5), bd.lightened(0.18), true)


# --- Layer 0: Backdrop & Hanging Emblem ---
var _backdrop_rect: TextureRect = null
var _emblem_rect: TextureRect = null
var _backdrop_tex: Texture2D = null
var _emblem_tex: Texture2D = null

# --- Single Pre-Baked Vector Icon Atlas (0-Emoji, 1 Texture RID, Batched 2D Draw Calls) ---
var _icon_atlas_tex: ImageTexture = null
var _atlas_slices: Array[AtlasTexture] = []

# --- Layer 1: Live 3D Turntable Showcase ---
var _viewport_container: SubViewportContainer = null
var _sub_viewport: SubViewport = null
var _world_env: WorldEnvironment = null
var _env_res: Environment = null
var _camera: Camera3D = null
var _turntable_pivot: Node3D = null
var _bus_visual: Node3D = null
var _contact_shadow: MeshInstance3D = null
var _contact_shadow_mat: StandardMaterial3D = null
var _contact_ao_tex: Texture2D = null
var _cabin_multimesh_nodes: Array[MultiMeshInstance3D] = []
var _cabin_multimesh_stats: Dictionary = {}

# Bus material caches & cleanup lists
var _shared_livery_mat: StandardMaterial3D = null
var _shared_glass_windshield_mat: StandardMaterial3D = null
var _shared_glass_tinted_mat: StandardMaterial3D = null
var _shared_dash_vinyl_mat: StandardMaterial3D = null
var _shared_trim_black_mat: StandardMaterial3D = null
var _default_livery_tex: Texture2D = null
var _custom_livery_tex: ImageTexture = null
var _livery_bound_meshes: Array[MeshInstance3D] = []
var _livery_bound_surfaces: PackedInt32Array = PackedInt32Array()
var _override_bound_meshes: Array[MeshInstance3D] = []
var _override_bound_surfaces: PackedInt32Array = PackedInt32Array()

# 3D Animation nodes & state
var _door_front: Node3D = null
var _door_front_arm: Node3D = null
var _door_front_rest_pos: Vector3 = Vector3.ZERO
var _door_front_rest_basis: Basis = Basis.IDENTITY
var _door_front_arm_rest_basis: Basis = Basis.IDENTITY
var _door_front_open_angle_deg: float = FRONT_DOOR_DEFAULT_ANGLE_DEG
var _door_front_open: bool = false
var _door_front_progress: float = 0.0
var _door_front_applied: float = -1.0

var _luggage_nodes: Array[Node3D] = [null, null, null, null, null, null]
var _luggage_rest_basis: Array[Basis] = [
	Basis.IDENTITY, Basis.IDENTITY, Basis.IDENTITY,
	Basis.IDENTITY, Basis.IDENTITY, Basis.IDENTITY,
]
var _luggage_open_angles: PackedFloat32Array = PackedFloat32Array([62.0, 62.0, 62.0, 62.0, 62.0, 62.0])
var _luggage_open: bool = false
var _luggage_progress: PackedFloat32Array = PackedFloat32Array([0.0, 0.0, 0.0, 0.0, 0.0, 0.0])
var _luggage_delay: PackedFloat32Array = PackedFloat32Array([0.0, 0.0, 0.0, 0.0, 0.0, 0.0])
var _luggage_applied: PackedFloat32Array = PackedFloat32Array([-1.0, -1.0, -1.0, -1.0, -1.0, -1.0])

var _headlight_meshes: Array[MeshInstance3D] = []
var _headlight_mats: Array[StandardMaterial3D] = []
var _headlight_surfs: PackedInt32Array = PackedInt32Array()
var _taillight_meshes: Array[MeshInstance3D] = []
var _taillight_mats: Array[StandardMaterial3D] = []
var _taillight_surfs: PackedInt32Array = PackedInt32Array()
var _turn_meshes: Array[MeshInstance3D] = []
var _turn_mats: Array[StandardMaterial3D] = []
var _turn_surfs: PackedInt32Array = PackedInt32Array()

var _lights_on: bool = true
var _hazard_on: bool = false
var _hazard_timer: float = 0.0
var _hazard_blink_state: bool = false
var _last_light_mask: int = -1

# Interactive Turntable & Camera State
var _drag_area: Control = null
var _turntable_yaw_deg: float = HERO_YAW_DEG
var _turntable_angular_vel: float = 0.0
var _is_dragging: bool = false
var _drag_touch_id: int = -1
var _user_has_dragged: bool = false
var _snapping_yaw: bool = false
var _target_snap_yaw_deg: float = HERO_YAW_DEG
var _idle_sway_time: float = 0.0
var _parallax_x: float = 0.0
var _target_parallax_x: float = 0.0
var _in_garage_mode: bool = false
var _garage_cam_blend: float = 0.0
var _launching_scene: bool = false

# --- Layer 2: BUSSID Chrome Controls ---
var _chrome_root: Control = null
var _top_bar: Control = null
var _top_bar_painter: _BatchChromePainter = null
var _top_bar_margin: MarginContainer = null
var _lbl_player_name: Label = null
var _lbl_balance: Label = null
var _btn_lang: Button = null

var _left_sidebar: Control = null
var _sidebar_painter: _BatchChromePainter = null
var _lbl_sec_play: Label = null
var _btn_free_mode: Button = null
var _btn_career_mode: Button = null
var _btn_tour_mode: Button = null
var _btn_multi_mode: Button = null
var _lbl_sec_mgmt: Label = null
var _btn_garage: Button = null
var _btn_shop: Button = null
var _btn_driver: Button = null
var _soon_badges: Array[Label] = []

var _vehicle_card: Control = null
var _vcard_painter: _BatchChromePainter = null
var _lbl_bus_title: Label = null
var _lbl_health_val: Label = null
var _lbl_bus_load: Label = null

var _drag_hint_panel: PanelContainer = null
var _lbl_drag_hint: Label = null

# --- Live 3D Garage Drawer ---
var _btn_garage_back: Button = null
var _garage_drawer: PanelContainer = null
var _lbl_garage_title: Label = null
var _lbl_gsec_livery: Label = null
var _lbl_gsec_inspect: Label = null
var _lbl_gsec_load: Label = null
var _lbl_garage_livery_status: Label = null
var _lbl_garage_mass_status: Label = null
var _garage_livery_btns: Array[Button] = []
var _btn_g_door: Button = null
var _btn_g_luggage: Button = null
var _btn_g_lights: Button = null
var _btn_g_hazard: Button = null
var _btn_g_reset_angle: Button = null
var _lbl_g_pax: Label = null
var _lbl_g_lug: Label = null
var _lbl_g_fuel: Label = null
var _garage_pax_btns: Array[Button] = []
var _garage_lug_btns: Array[Button] = []
var _garage_fuel_btns: Array[Button] = []
var _btn_garage_drive: Button = null
var _user_livery_cursor: int = 0

# --- Modals ---
var _launch_modal: Control = null
var _launch_card: PanelContainer = null
var _lbl_launch_title: Label = null
var _lbl_launch_route_k: Label = null
var _lbl_launch_route_v: Label = null
var _lbl_launch_zone: Label = null
var _lbl_launch_time: Label = null
var _lbl_launch_weather: Label = null
var _launch_zone_btns: Array[Button] = []
var _launch_time_btns: Array[Button] = []
var _launch_weather_btns: Array[Button] = []
var _btn_launch_cancel: Button = null
var _btn_launch_go: Button = null
var _sel_zone_idx: int = 0
var _sel_time_idx: int = GameConstants.TimePreset.DAY
var _sel_wet: bool = false

var _rename_modal: Control = null
var _rename_card: PanelContainer = null
var _lbl_rename_title: Label = null
var _lbl_rename_hint: Label = null
var _rename_input: LineEdit = null
var _btn_rename_cancel: Button = null
var _btn_rename_save: Button = null

var _soon_modal: Control = null
var _soon_card: PanelContainer = null
var _lbl_soon_title: Label = null
var _lbl_soon_body: Label = null
var _btn_soon_close: Button = null
var _active_soon_key: String = "soon_career_desc"

var _settings_modal: SettingsModal = null

# Toast
var _toast_panel: PanelContainer = null
var _lbl_toast: Label = null
var _toast_timer: float = 0.0

# Cached StyleBoxes & Cleanup Tracking
var _styled_panels: Array[PanelContainer] = []
var _styled_buttons: Array[Button] = []
var _icon_rects: Array[TextureRect] = []
var _sb_empty: StyleBoxEmpty = null

var _sb_topbar: StyleBoxFlat = null
var _sb_sidebar: StyleBoxFlat = null
var _sb_vehicle_card: StyleBoxFlat = null
var _sb_drawer: StyleBoxFlat = null
var _sb_modal: StyleBoxFlat = null
var _sb_inset: StyleBoxFlat = null
var _sb_hint: StyleBoxFlat = null
var _sb_toast: StyleBoxFlat = null
var _sb_input: StyleBoxFlat = null
var _sb_input_focus: StyleBoxFlat = null

var _sb_btn_steel: StyleBoxFlat = null
var _sb_btn_steel_hover: StyleBoxFlat = null
var _sb_btn_amber: StyleBoxFlat = null
var _sb_btn_amber_hover: StyleBoxFlat = null
var _sb_btn_garage: StyleBoxFlat = null
var _sb_btn_garage_hover: StyleBoxFlat = null
var _sb_btn_free: StyleBoxFlat = null
var _sb_btn_free_hover: StyleBoxFlat = null
var _sb_btn_career: StyleBoxFlat = null
var _sb_btn_career_hover: StyleBoxFlat = null
var _sb_btn_tour: StyleBoxFlat = null
var _sb_btn_tour_hover: StyleBoxFlat = null
var _sb_btn_multi: StyleBoxFlat = null
var _sb_btn_multi_hover: StyleBoxFlat = null
var _sb_btn_red: StyleBoxFlat = null
var _sb_btn_red_hover: StyleBoxFlat = null
var _sb_btn_toggle_on: StyleBoxFlat = null

var _signals_connected: bool = false
var _last_viewport_size: Vector2 = Vector2.ZERO
var _safe_left: float = 0.0
var _safe_right: float = 0.0
var _safe_top: float = 0.0
var _safe_bottom: float = 0.0


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	if is_inside_tree() and get_tree() != null:
		get_tree().paused = false

	_build_icon_atlas()
	_init_styles()
	_build_layer0_backdrop()
	_build_layer1_3d_turntable()
	_build_drag_capture_layer()
	_build_layer2_chrome()
	_build_garage_drawer()
	_build_launch_modal()
	_build_rename_modal()
	_build_soon_modal()
	_build_toast()
	_mount_shared_settings_modal()
	_connect_signals()

	_sync_departure_defaults_from_profile()
	_apply_safe_area_layout()
	_apply_localized_texts()
	_refresh_profile_ui()
	_refresh_garage_ui()
	_update_lights_dirty(true)
	set_process(true)


func _exit_tree() -> void:
	set_process(false)
	_disconnect_signals()

	if _sub_viewport != null and is_instance_valid(_sub_viewport):
		_sub_viewport.render_target_update_mode = SubViewport.UPDATE_DISABLED
	if _world_env != null and is_instance_valid(_world_env):
		_world_env.environment = null
	_env_res = null

	_clear_3d_material_overrides()
	for mmi: MultiMeshInstance3D in _cabin_multimesh_nodes:
		if mmi != null and is_instance_valid(mmi) and mmi.multimesh != null:
			mmi.multimesh.instance_count = 0
			mmi.multimesh.mesh = null
	_cabin_multimesh_nodes.clear()
	_cabin_multimesh_stats.clear()

	if _contact_shadow != null and is_instance_valid(_contact_shadow):
		_contact_shadow.material_override = null
	if _contact_shadow_mat != null:
		_contact_shadow_mat.albedo_texture = null
	_contact_shadow_mat = null
	_contact_shadow = null
	_contact_ao_tex = null

	if _backdrop_rect != null and is_instance_valid(_backdrop_rect):
		_backdrop_rect.texture = null
	if _emblem_rect != null and is_instance_valid(_emblem_rect):
		_emblem_rect.texture = null
	for tr: TextureRect in _icon_rects:
		if tr != null and is_instance_valid(tr):
			tr.texture = null
	_icon_rects.clear()
	_backdrop_tex = null
	_emblem_tex = null
	_default_livery_tex = null
	_custom_livery_tex = null

	for p: PanelContainer in _styled_panels:
		if p != null and is_instance_valid(p):
			p.remove_theme_stylebox_override("panel")
	_styled_panels.clear()

	for b: Button in _styled_buttons:
		if b != null and is_instance_valid(b):
			b.icon = null
			b.remove_theme_stylebox_override("normal")
			b.remove_theme_stylebox_override("hover")
			b.remove_theme_stylebox_override("pressed")
			b.remove_theme_stylebox_override("disabled")
	_styled_buttons.clear()

	for sl: AtlasTexture in _atlas_slices:
		if sl != null:
			sl.atlas = null
	_atlas_slices.clear()
	_icon_atlas_tex = null

	if _rename_input != null and is_instance_valid(_rename_input):
		_rename_input.remove_theme_stylebox_override("normal")
		_rename_input.remove_theme_stylebox_override("focus")

	for painter: _BatchChromePainter in [_top_bar_painter, _sidebar_painter, _vcard_painter]:
		if painter != null and is_instance_valid(painter):
			painter.button_specs.clear()
			painter.extra_rects.clear()
	_top_bar_painter = null
	_top_bar_margin = null
	_sidebar_painter = null
	_vcard_painter = null
	_sb_empty = null

	_soon_badges.clear()
	_garage_livery_btns.clear()
	_garage_pax_btns.clear()
	_garage_lug_btns.clear()
	_garage_fuel_btns.clear()
	_launch_zone_btns.clear()
	_launch_time_btns.clear()
	_launch_weather_btns.clear()

	_headlight_meshes.clear()
	_headlight_mats.clear()
	_headlight_surfs.clear()
	_taillight_meshes.clear()
	_taillight_mats.clear()
	_taillight_surfs.clear()
	_turn_meshes.clear()
	_turn_mats.clear()
	_turn_surfs.clear()
	for i: int in range(_luggage_nodes.size()):
		_luggage_nodes[i] = null
	_door_front = null
	_door_front_arm = null
	_bus_visual = null
	_turntable_pivot = null
	_camera = null
	_world_env = null
	_sub_viewport = null
	_viewport_container = null
	_settings_modal = null

	_sb_topbar = null
	_sb_sidebar = null
	_sb_vehicle_card = null
	_sb_drawer = null
	_sb_modal = null
	_sb_inset = null
	_sb_hint = null
	_sb_toast = null
	_sb_input = null
	_sb_input_focus = null
	_sb_btn_steel = null
	_sb_btn_steel_hover = null
	_sb_btn_amber = null
	_sb_btn_amber_hover = null
	_sb_btn_garage = null
	_sb_btn_garage_hover = null
	_sb_btn_free = null
	_sb_btn_free_hover = null
	_sb_btn_career = null
	_sb_btn_career_hover = null
	_sb_btn_tour = null
	_sb_btn_tour_hover = null
	_sb_btn_multi = null
	_sb_btn_multi_hover = null
	_sb_btn_red = null
	_sb_btn_red_hover = null
	_sb_btn_toggle_on = null


# ---------------------------------------------------------------------------
# Public Inspection APIs (QA / Automated Verification)
# ---------------------------------------------------------------------------
func is_in_garage_mode() -> bool:
	return _in_garage_mode


func get_turntable_yaw_deg() -> float:
	return _turntable_yaw_deg


func get_cabin_multimesh_stats() -> Dictionary:
	return _cabin_multimesh_stats.duplicate()


func get_showcase_viewport() -> SubViewport:
	return _sub_viewport


func get_settings_modal() -> SettingsModal:
	return _settings_modal


func enter_garage_mode() -> void:
	_set_garage_mode(true)


func exit_garage_mode() -> void:
	_set_garage_mode(false)


func open_free_launch_dialog() -> void:
	_open_launch_modal()


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventKey:
		var kev: InputEventKey = event as InputEventKey
		if kev.pressed and not kev.echo and kev.keycode == KEY_ESCAPE:
			if _settings_modal != null and _settings_modal.is_open():
				_settings_modal.close_modal()
				get_viewport().set_input_as_handled()
			elif _launch_modal != null and _launch_modal.visible:
				_close_launch_modal()
				get_viewport().set_input_as_handled()
			elif _rename_modal != null and _rename_modal.visible:
				_close_rename_modal()
				get_viewport().set_input_as_handled()
			elif _soon_modal != null and _soon_modal.visible:
				_close_soon_modal()
				get_viewport().set_input_as_handled()
			elif _in_garage_mode:
				_set_garage_mode(false)
				get_viewport().set_input_as_handled()


# ---------------------------------------------------------------------------
# Pre-Baked 0-Emoji Vector Icon Atlas (9 Crisp 32x32 Icons in 1 Texture)
# ---------------------------------------------------------------------------
func _build_icon_atlas() -> void:
	var img: Image = Image.create(ICON_SLOT_COUNT * ICON_CELL_PX, ICON_CELL_PX, false, Image.FORMAT_RGBA8)
	img.fill(Color(0.0, 0.0, 0.0, 0.0))

	var c_white: Color = Color(0.97, 0.98, 1.0, 1.0)
	var c_amber: Color = GameTheme.COL_AMBER_BRIGHT
	var c_green: Color = GameTheme.COL_TEXT_GOOD
	var c_red_dot: Color = Color(0.96, 0.24, 0.18, 1.0)

	# Slot 0: Online dot
	_draw_img_disc(img, ICON_SLOT_ONLINE, Vector2(16.0, 16.0), 7.2, c_green)
	_draw_img_ring(img, ICON_SLOT_ONLINE, Vector2(16.0, 16.0), 8.6, 1.2, Color(1.0, 1.0, 1.0, 0.45))

	# Slot 1: Driver Avatar silhouette
	_draw_img_disc(img, ICON_SLOT_AVATAR, Vector2(16.0, 10.5), 5.0, c_amber)
	_draw_img_arc(img, ICON_SLOT_AVATAR, Vector2(16.0, 27.5), 10.2, 2.8, PI * 1.16, PI * 1.84, c_amber)

	# Slot 2: Edit Pencil
	_draw_img_line(img, ICON_SLOT_PENCIL, Vector2(8.5, 23.5), Vector2(22.5, 9.5), 3.0, c_amber)
	_draw_img_line(img, ICON_SLOT_PENCIL, Vector2(7.5, 24.5), Vector2(13.0, 23.2), 2.2, c_amber)
	_draw_img_line(img, ICON_SLOT_PENCIL, Vector2(7.5, 24.5), Vector2(8.8, 19.0), 2.2, c_amber)

	# Slot 3: Gold Coin
	_draw_img_ring(img, ICON_SLOT_COIN, Vector2(16.0, 16.0), 10.0, 2.4, c_amber)
	_draw_img_ring(img, ICON_SLOT_COIN, Vector2(16.0, 16.0), 5.8, 1.6, Color(1.0, 0.86, 0.44, 1.0))

	# Slot 4: Plus
	_draw_img_line(img, ICON_SLOT_PLUS, Vector2(8.0, 16.0), Vector2(24.0, 16.0), 3.2, c_white)
	_draw_img_line(img, ICON_SLOT_PLUS, Vector2(16.0, 8.0), Vector2(16.0, 24.0), 3.2, c_white)

	# Slot 5: Gift Box + Notification Dot
	_draw_img_rect_outline(img, ICON_SLOT_GIFT, 7, 13, 18, 12, 2, c_white)
	_draw_img_line(img, ICON_SLOT_GIFT, Vector2(6.0, 13.0), Vector2(26.0, 13.0), 2.4, c_white)
	_draw_img_line(img, ICON_SLOT_GIFT, Vector2(16.0, 13.0), Vector2(16.0, 25.0), 2.2, c_white)
	_draw_img_ring(img, ICON_SLOT_GIFT, Vector2(12.2, 9.8), 3.0, 1.7, c_white)
	_draw_img_ring(img, ICON_SLOT_GIFT, Vector2(19.8, 9.8), 3.0, 1.7, c_white)
	_draw_img_disc(img, ICON_SLOT_GIFT, Vector2(26.0, 6.2), 3.6, c_red_dot)

	# Slot 6: Trophy
	_draw_img_line(img, ICON_SLOT_TROPHY, Vector2(9.0, 7.5), Vector2(23.0, 7.5), 2.2, c_white)
	_draw_img_line(img, ICON_SLOT_TROPHY, Vector2(9.5, 7.5), Vector2(11.5, 17.5), 2.2, c_white)
	_draw_img_line(img, ICON_SLOT_TROPHY, Vector2(22.5, 7.5), Vector2(20.5, 17.5), 2.2, c_white)
	_draw_img_line(img, ICON_SLOT_TROPHY, Vector2(11.5, 17.5), Vector2(20.5, 17.5), 2.2, c_white)
	_draw_img_arc(img, ICON_SLOT_TROPHY, Vector2(9.0, 12.0), 3.6, 1.8, PI * 0.45, PI * 1.55, c_white)
	_draw_img_arc(img, ICON_SLOT_TROPHY, Vector2(23.0, 12.0), 3.6, 1.8, -PI * 0.55, PI * 0.55, c_white)
	_draw_img_line(img, ICON_SLOT_TROPHY, Vector2(16.0, 17.5), Vector2(16.0, 23.5), 2.4, c_white)
	_draw_img_line(img, ICON_SLOT_TROPHY, Vector2(10.0, 24.5), Vector2(22.0, 24.5), 2.8, c_white)

	# Slot 7: Settings Gear (6 teeth + inner/outer ring)
	_draw_img_ring(img, ICON_SLOT_SETTINGS, Vector2(16.0, 16.0), 7.2, 2.3, c_white)
	_draw_img_ring(img, ICON_SLOT_SETTINGS, Vector2(16.0, 16.0), 2.8, 1.6, c_white)
	for ti: int in range(6):
		var a: float = float(ti) * (TAU / 6.0)
		var dir: Vector2 = Vector2(cos(a), sin(a))
		_draw_img_line(img, ICON_SLOT_SETTINGS, Vector2(16.0, 16.0) + dir * 7.2, Vector2(16.0, 16.0) + dir * 11.4, 2.9, c_white)

	# Slot 8: Bold Close X
	_draw_img_line(img, ICON_SLOT_CLOSE_X, Vector2(9.0, 9.0), Vector2(23.0, 23.0), 3.2, c_white)
	_draw_img_line(img, ICON_SLOT_CLOSE_X, Vector2(23.0, 9.0), Vector2(9.0, 23.0), 3.2, c_white)

	_icon_atlas_tex = ImageTexture.create_from_image(img)
	_atlas_slices.clear()
	for si: int in range(ICON_SLOT_COUNT):
		var at: AtlasTexture = AtlasTexture.new()
		at.atlas = _icon_atlas_tex
		at.region = Rect2(float(si * ICON_CELL_PX), 0.0, float(ICON_CELL_PX), float(ICON_CELL_PX))
		_atlas_slices.append(at)


func _blend_px(img: Image, x: int, y: int, col: Color, alpha_mul: float) -> void:
	if x < 0 or y < 0 or x >= img.get_width() or y >= img.get_height():
		return
	var a: float = clampf(col.a * alpha_mul, 0.0, 1.0)
	if a <= 0.01:
		return
	var dst: Color = img.get_pixel(x, y)
	var out_a: float = a + dst.a * (1.0 - a)
	if out_a <= 0.001:
		return
	var out_rgb: Color = Color(
		(col.r * a + dst.r * dst.a * (1.0 - a)) / out_a,
		(col.g * a + dst.g * dst.a * (1.0 - a)) / out_a,
		(col.b * a + dst.b * dst.a * (1.0 - a)) / out_a,
		out_a
	)
	img.set_pixel(x, y, out_rgb)


func _draw_img_disc(img: Image, slot: int, center: Vector2, radius: float, col: Color) -> void:
	var ox: int = slot * ICON_CELL_PX
	for py: int in range(ICON_CELL_PX):
		for px: int in range(ICON_CELL_PX):
			var d: float = Vector2(float(px) + 0.5, float(py) + 0.5).distance_to(center)
			var cov: float = clampf(radius + 0.65 - d, 0.0, 1.0)
			if cov > 0.0:
				_blend_px(img, ox + px, py, col, cov)


func _draw_img_ring(img: Image, slot: int, center: Vector2, radius: float, thickness: float, col: Color) -> void:
	var ox: int = slot * ICON_CELL_PX
	var half_t: float = thickness * 0.5
	for py: int in range(ICON_CELL_PX):
		for px: int in range(ICON_CELL_PX):
			var d: float = absf(Vector2(float(px) + 0.5, float(py) + 0.5).distance_to(center) - radius)
			var cov: float = clampf(half_t + 0.65 - d, 0.0, 1.0)
			if cov > 0.0:
				_blend_px(img, ox + px, py, col, cov)


func _draw_img_arc(img: Image, slot: int, center: Vector2, radius: float, thickness: float, a0: float, a1: float, col: Color) -> void:
	var steps: int = 24
	var prev: Vector2 = center + Vector2(cos(a0), sin(a0)) * radius
	for i: int in range(1, steps + 1):
		var ang: float = lerpf(a0, a1, float(i) / float(steps))
		var cur: Vector2 = center + Vector2(cos(ang), sin(ang)) * radius
		_draw_img_line(img, slot, prev, cur, thickness, col)
		prev = cur


func _draw_img_line(img: Image, slot: int, p0: Vector2, p1: Vector2, thickness: float, col: Color) -> void:
	var ox: int = slot * ICON_CELL_PX
	var ab: Vector2 = p1 - p0
	var ab_len_sq: float = maxf(ab.length_squared(), 0.0001)
	var half_t: float = thickness * 0.5
	for py: int in range(ICON_CELL_PX):
		for px: int in range(ICON_CELL_PX):
			var pt: Vector2 = Vector2(float(px) + 0.5, float(py) + 0.5)
			var t: float = clampf((pt - p0).dot(ab) / ab_len_sq, 0.0, 1.0)
			var d: float = pt.distance_to(p0 + ab * t)
			var cov: float = clampf(half_t + 0.65 - d, 0.0, 1.0)
			if cov > 0.0:
				_blend_px(img, ox + px, py, col, cov)


func _draw_img_rect_outline(img: Image, slot: int, rx: int, ry: int, rw: int, rh: int, t: int, col: Color) -> void:
	var x0: float = float(rx)
	var y0: float = float(ry)
	var x1: float = float(rx + rw)
	var y1: float = float(ry + rh)
	var ft: float = float(t)
	_draw_img_line(img, slot, Vector2(x0, y0), Vector2(x1, y0), ft, col)
	_draw_img_line(img, slot, Vector2(x0, y1), Vector2(x1, y1), ft, col)
	_draw_img_line(img, slot, Vector2(x0, y0), Vector2(x0, y1), ft, col)
	_draw_img_line(img, slot, Vector2(x1, y0), Vector2(x1, y1), ft, col)


# ---------------------------------------------------------------------------
# Per-Frame Turntable, Parallax, Camera Framing & 3D Garage Animations
# ---------------------------------------------------------------------------
func _process(delta: float) -> void:
	var dt: float = clampf(delta, 0.001, 0.05)

	var vp_sz: Vector2 = get_viewport_rect().size
	if vp_sz.distance_squared_to(_last_viewport_size) > 4.0:
		_apply_safe_area_layout()

	# 1. Interactive 360-deg turntable rotation + gentle inertia / idle micro-sway
	if _snapping_yaw:
		var diff: float = wrapf(_target_snap_yaw_deg - _turntable_yaw_deg, -180.0, 180.0)
		_turntable_yaw_deg = wrapf(_turntable_yaw_deg + diff * clampf(dt * 8.5, 0.0, 1.0), -180.0, 180.0)
		_turntable_angular_vel = 0.0
		if absf(diff) < 0.15:
			_turntable_yaw_deg = _target_snap_yaw_deg
			_snapping_yaw = false
	elif not _is_dragging:
		if absf(_turntable_angular_vel) > 0.05:
			_turntable_yaw_deg = wrapf(_turntable_yaw_deg + _turntable_angular_vel * dt, -180.0, 180.0)
			_turntable_angular_vel = lerpf(_turntable_angular_vel, 0.0, clampf(dt * 5.2, 0.0, 1.0))
		elif not _user_has_dragged:
			_idle_sway_time += dt
			_turntable_yaw_deg = HERO_YAW_DEG + sin(_idle_sway_time * 0.48) * 2.2

	if _turntable_pivot != null:
		_turntable_pivot.rotation_degrees.y = _turntable_yaw_deg

	# 2. Smooth 2.5D garage backdrop & emblem parallax + Garage Mode camera glide
	var target_blend: float = 1.0 if _in_garage_mode else 0.0
	if not is_equal_approx(_garage_cam_blend, target_blend):
		_garage_cam_blend = move_toward(_garage_cam_blend, target_blend, dt * 3.4)
		_update_camera_framing()

	if not _is_dragging:
		_target_parallax_x = lerpf(_target_parallax_x, 0.0, clampf(dt * 2.2, 0.0, 1.0))
	_parallax_x = lerpf(_parallax_x, _target_parallax_x, clampf(dt * 7.5, 0.0, 1.0))
	_apply_backdrop_parallax()

	# 3. Live 3D front door, 6 luggage hatches & hazard blink
	_update_front_door_anim(dt)
	_update_luggage_anim(dt)
	if _hazard_on:
		_hazard_timer += dt
		if _hazard_timer >= HAZARD_BLINK_SEC:
			_hazard_timer = fposmod(_hazard_timer, HAZARD_BLINK_SEC)
			_hazard_blink_state = not _hazard_blink_state
			_update_lights_dirty(false)

	# 4. Toast auto-hide
	if _toast_timer > 0.0:
		_toast_timer -= dt
		if _toast_timer <= 0.0 and _toast_panel != null:
			_toast_panel.visible = false


func _update_camera_framing() -> void:
	if _camera == null:
		return
	var vp_sz: Vector2 = get_viewport_rect().size
	if vp_sz.x <= 1.0 or vp_sz.y <= 1.0:
		vp_sz = Vector2(1280.0, 720.0)
	var aspect: float = vp_sz.x / vp_sz.y
	# Adapt distance & horizontal offset gracefully on narrower viewports so bus NEVER clips
	var z_mult: float = clampf(1.66 / maxf(aspect, 0.85), 1.0, 1.48)
	var x_mult: float = clampf(aspect / 1.65, 0.40, 1.05)

	var s: float = _garage_cam_blend * _garage_cam_blend * (3.0 - 2.0 * _garage_cam_blend)
	var base_pos: Vector3 = CAM_POS_MENU.lerp(CAM_POS_GARAGE, s)
	var base_tgt: Vector3 = CAM_LOOK_MENU.lerp(CAM_LOOK_GARAGE, s)

	var pos: Vector3 = Vector3(base_pos.x * x_mult, base_pos.y, base_pos.z * z_mult)
	var tgt: Vector3 = Vector3(base_tgt.x * x_mult, base_tgt.y, base_tgt.z)
	_camera.position = pos
	_camera.look_at(tgt, Vector3.UP)


func _apply_backdrop_parallax() -> void:
	var mode_shift: float = lerpf(0.0, -14.0, _garage_cam_blend)
	var shift: float = clampf(_parallax_x + mode_shift, -22.0, 22.0)
	if _backdrop_rect != null:
		_backdrop_rect.offset_left = -28.0 + shift
		_backdrop_rect.offset_right = 28.0 + shift
		_backdrop_rect.offset_top = -18.0
		_backdrop_rect.offset_bottom = 18.0
	if _emblem_rect != null:
		var vp_sz: Vector2 = get_viewport_rect().size
		if vp_sz.x <= 1.0:
			vp_sz = Vector2(1280.0, 720.0)
		var emb_w: float = clampf(vp_sz.x * 0.27, 250.0, 385.0)
		var emb_h: float = emb_w * 0.44
		var center_ratio: float = lerpf(0.57, 0.40, _garage_cam_blend)
		var cx: float = vp_sz.x * center_ratio + shift * 0.42
		var top_y: float = _safe_top + 54.0
		_emblem_rect.position = Vector2(cx - emb_w * 0.5, top_y)
		_emblem_rect.size = Vector2(emb_w, emb_h)


# ---------------------------------------------------------------------------
# Styles & Theme Factory (100% GameTheme Charcoal + Warm Amber, Batched-Friendly)
# ---------------------------------------------------------------------------
func _init_styles() -> void:
	_sb_empty = StyleBoxEmpty.new()
	_sb_topbar = StyleBoxFlat.new()
	_sb_topbar.bg_color = GameTheme.COL_TOPBAR_BG
	_sb_topbar.border_color = GameTheme.COL_AMBER_BORDER
	_sb_topbar.border_width_bottom = 2
	_sb_topbar.content_margin_left = 12.0
	_sb_topbar.content_margin_right = 12.0
	_sb_topbar.content_margin_top = 6.0
	_sb_topbar.content_margin_bottom = 6.0

	_sb_sidebar = GameTheme.make_panel_box(Color(0.115, 0.125, 0.145, 0.93), GameTheme.COL_AMBER_BORDER, 8, 2, 10.0, 10.0, 0)
	_sb_vehicle_card = GameTheme.make_panel_box(Color(0.105, 0.115, 0.135, 0.90), Color(0.70, 0.46, 0.14, 0.85), 8, 1, 14.0, 10.0, 0)
	_sb_drawer = GameTheme.make_panel_box(Color(0.115, 0.125, 0.145, 0.94), GameTheme.COL_AMBER_BORDER, 8, 2, 12.0, 10.0, 0)
	_sb_modal = GameTheme.make_panel_box(GameTheme.COL_PANEL_MATTE, GameTheme.COL_AMBER, 10, 2, 18.0, 14.0, 0)
	_sb_inset = GameTheme.make_panel_box(GameTheme.COL_PANEL_INSET, Color(0.32, 0.35, 0.40, 0.85), 6, 1, 8.0, 4.0, 0)
	_sb_hint = GameTheme.make_panel_box(Color(0.09, 0.10, 0.12, 0.72), Color(0.75, 0.48, 0.12, 0.55), 10, 1, 14.0, 4.0, 0)
	_sb_toast = GameTheme.make_panel_box(Color(0.11, 0.12, 0.15, 0.95), GameTheme.COL_AMBER, 8, 2, 16.0, 8.0, 0)

	_sb_input = GameTheme.make_panel_box(GameTheme.COL_PANEL_INSET, GameTheme.COL_STEEL_BORDER, 6, 1, 10.0, 8.0, 0)
	_sb_input_focus = GameTheme.make_panel_box(Color(0.12, 0.135, 0.16, 1.0), GameTheme.COL_AMBER_BRIGHT, 6, 2, 10.0, 8.0, 0)

	_sb_btn_steel = GameTheme.make_bevel_button(GameTheme.COL_STEEL_BTN, GameTheme.COL_STEEL_BORDER, 6, 8.0, 4.0, 3)
	_sb_btn_steel_hover = GameTheme.make_bevel_button(GameTheme.COL_STEEL_HOVER, GameTheme.COL_AMBER_BRIGHT, 6, 8.0, 4.0, 3)
	_sb_btn_amber = GameTheme.make_bevel_button(GameTheme.COL_AMBER, GameTheme.COL_AMBER_BRIGHT, 6, 10.0, 5.0, 3)
	_sb_btn_amber_hover = GameTheme.make_bevel_button(GameTheme.COL_AMBER_BRIGHT, Color(1.0, 0.82, 0.45, 1.0), 6, 10.0, 5.0, 3)
	_sb_btn_garage = GameTheme.make_bevel_button(Color(0.26, 0.25, 0.24, 0.98), GameTheme.COL_AMBER_BRIGHT, 6, 10.0, 5.0, 3)
	_sb_btn_garage_hover = GameTheme.make_bevel_button(Color(0.36, 0.31, 0.24, 1.0), Color(1.0, 0.78, 0.32, 1.0), 6, 10.0, 5.0, 3)

	_sb_btn_free = GameTheme.make_bevel_button(GameTheme.COL_PLAY_FREE, GameTheme.COL_PLAY_FREE_HL, 6, 10.0, 5.0, 3)
	_sb_btn_free_hover = GameTheme.make_bevel_button(GameTheme.COL_PLAY_FREE_HL, Color(0.56, 0.95, 0.56, 1.0), 6, 10.0, 5.0, 3)
	_sb_btn_career = GameTheme.make_bevel_button(GameTheme.COL_PLAY_CAREER, GameTheme.COL_PLAY_CAREER_HL, 6, 8.0, 5.0, 3)
	_sb_btn_career_hover = GameTheme.make_bevel_button(GameTheme.COL_PLAY_CAREER_HL, Color(0.50, 0.80, 1.0, 1.0), 6, 8.0, 5.0, 3)
	_sb_btn_tour = GameTheme.make_bevel_button(GameTheme.COL_PLAY_TOUR, GameTheme.COL_PLAY_TOUR_HL, 6, 8.0, 5.0, 3)
	_sb_btn_tour_hover = GameTheme.make_bevel_button(GameTheme.COL_PLAY_TOUR_HL, Color(0.76, 0.56, 1.0, 1.0), 6, 8.0, 5.0, 3)
	_sb_btn_multi = GameTheme.make_bevel_button(GameTheme.COL_PLAY_MULTI, GameTheme.COL_PLAY_MULTI_HL, 6, 8.0, 5.0, 3)
	_sb_btn_multi_hover = GameTheme.make_bevel_button(GameTheme.COL_PLAY_MULTI_HL, Color(0.95, 0.52, 0.88, 1.0), 6, 8.0, 5.0, 3)
	_sb_btn_red = GameTheme.make_bevel_button(GameTheme.COL_RED_CLOSE, GameTheme.COL_RED_CLOSE_HL, 6, 4.0, 3.0, 3)
	_sb_btn_red_hover = GameTheme.make_bevel_button(GameTheme.COL_RED_CLOSE_HL, Color(1.0, 0.55, 0.55, 1.0), 6, 4.0, 3.0, 3)
	_sb_btn_toggle_on = GameTheme.make_bevel_button(GameTheme.COL_AMBER, Color(1.0, 0.80, 0.36, 1.0), 6, 8.0, 4.0, 3)


# ---------------------------------------------------------------------------
# Layer 0: 2.5D Garage Hangar Backdrop & Hanging Emblem Banner
# ---------------------------------------------------------------------------
func _build_layer0_backdrop() -> void:
	var bg_layer: Control = Control.new()
	bg_layer.name = "BackdropLayer"
	bg_layer.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	bg_layer.clip_contents = true
	bg_layer.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(bg_layer)

	_backdrop_rect = TextureRect.new()
	_backdrop_rect.name = "GarageBackdrop"
	_backdrop_rect.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_backdrop_rect.offset_left = -28.0
	_backdrop_rect.offset_top = -18.0
	_backdrop_rect.offset_right = 28.0
	_backdrop_rect.offset_bottom = 18.0
	_backdrop_rect.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_backdrop_rect.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	_backdrop_rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
	if ResourceLoader.exists(GameTheme.TEX_GARAGE_BG_PATH):
		_backdrop_tex = ResourceLoader.load(GameTheme.TEX_GARAGE_BG_PATH, "Texture2D") as Texture2D
		_backdrop_rect.texture = _backdrop_tex
	bg_layer.add_child(_backdrop_rect)

	_emblem_rect = TextureRect.new()
	_emblem_rect.name = "EmblemBanner"
	_emblem_rect.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_emblem_rect.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	_emblem_rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
	if ResourceLoader.exists(GameTheme.TEX_EMBLEM_LOGO_PATH):
		_emblem_tex = ResourceLoader.load(GameTheme.TEX_EMBLEM_LOGO_PATH, "Texture2D") as Texture2D
		_emblem_rect.texture = _emblem_tex
	bg_layer.add_child(_emblem_rect)


# ---------------------------------------------------------------------------
# Layer 1: Live 3D vn_bluesky_45 Showcase Turntable (Own World3D + Transparent BG)
# ---------------------------------------------------------------------------
func _build_layer1_3d_turntable() -> void:
	_viewport_container = SubViewportContainer.new()
	_viewport_container.name = "ShowcaseViewportContainer"
	_viewport_container.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_viewport_container.stretch = true
	_viewport_container.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_viewport_container)

	_sub_viewport = SubViewport.new()
	_sub_viewport.name = "ShowcaseViewport"
	_sub_viewport.transparent_bg = true
	_sub_viewport.own_world_3d = true
	_sub_viewport.handle_input_locally = false
	_sub_viewport.positional_shadow_atlas_size = 0
	_sub_viewport.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	_apply_viewport_quality()
	_viewport_container.add_child(_sub_viewport)

	var world_root: Node3D = Node3D.new()
	world_root.name = "GarageWorld3D"
	_sub_viewport.add_child(world_root)

	# AgX Warm-Neutral Industrial Hangar Studio Environment (0 blue cast, 0 crushed blacks)
	_env_res = Environment.new()
	_env_res.background_mode = Environment.BG_CLEAR_COLOR
	_env_res.tonemap_mode = Environment.TONE_MAPPER_AGX
	_env_res.tonemap_white = 6.0
	_env_res.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	_env_res.ambient_light_color = Color(0.85, 0.84, 0.82, 1.0)
	_env_res.ambient_light_energy = 0.72
	_env_res.adjustment_enabled = true
	_env_res.adjustment_contrast = 1.04
	_env_res.adjustment_saturation = 1.06
	_env_res.glow_enabled = false
	_env_res.ssao_enabled = false
	_env_res.ssil_enabled = false
	_env_res.sdfgi_enabled = false
	_env_res.volumetric_fog_enabled = false

	_world_env = WorldEnvironment.new()
	_world_env.name = "GarageWorldEnv"
	_world_env.environment = _env_res
	world_root.add_child(_world_env)

	# Overhead Warm Hangar Skylight Key Light (angled down-front-right)
	var key_light: DirectionalLight3D = DirectionalLight3D.new()
	key_light.name = "KeyLight"
	key_light.light_color = Color(1.0, 0.96, 0.90, 1.0)
	key_light.light_energy = 1.48
	key_light.shadow_enabled = false
	key_light.rotation_degrees = Vector3(-36.0, 146.0, 0.0)
	world_root.add_child(key_light)

	# Soft Cool-Neutral Fill Light (keeps shadow flank crisp & readable)
	var fill_light: DirectionalLight3D = DirectionalLight3D.new()
	fill_light.name = "FillLight"
	fill_light.light_color = Color(0.94, 0.96, 1.0, 1.0)
	fill_light.light_energy = 0.48
	fill_light.shadow_enabled = false
	fill_light.rotation_degrees = Vector3(-16.0, -138.0, 0.0)
	world_root.add_child(fill_light)

	# Subtle Rear Rim Highlight for 360-deg Roofline & Chrome Specular
	var rim_light: DirectionalLight3D = DirectionalLight3D.new()
	rim_light.name = "RimLight"
	rim_light.light_color = Color(1.0, 0.97, 0.92, 1.0)
	rim_light.light_energy = 0.34
	rim_light.shadow_enabled = false
	rim_light.rotation_degrees = Vector3(-28.0, 22.0, 0.0)
	world_root.add_child(rim_light)

	# Hero 3/4 Showcase Camera (FOV = 34, aimed slightly left so coach frames center-right)
	_camera = Camera3D.new()
	_camera.name = "ShowcaseCamera"
	_camera.fov = 34.0
	_camera.near = 0.2
	_camera.far = 80.0
	_camera.current = true
	world_root.add_child(_camera)
	_update_camera_framing()

	# Interactive 360-deg Turntable Pivot
	_turntable_pivot = Node3D.new()
	_turntable_pivot.name = "TurntablePivot"
	_turntable_pivot.position = Vector3.ZERO
	_turntable_pivot.rotation_degrees = Vector3(0.0, HERO_YAW_DEG, 0.0)
	world_root.add_child(_turntable_pivot)

	_setup_contact_shadow_ao(_turntable_pivot)
	_load_showcase_bus(_turntable_pivot)


func _apply_viewport_quality() -> void:
	if _sub_viewport == null:
		return
	var qual: String = ProfileState.graphics_quality if ProfileState != null else "medium"
	var is_mobile: bool = OS.has_feature("mobile")
	if qual == "low":
		_sub_viewport.msaa_3d = Viewport.MSAA_DISABLED
		_sub_viewport.scaling_3d_scale = 0.72 if is_mobile else 0.85
	else:
		_sub_viewport.msaa_3d = Viewport.MSAA_2X
		_sub_viewport.scaling_3d_scale = 0.85 if is_mobile else 1.0


func _setup_contact_shadow_ao(parent_node: Node3D) -> void:
	if ResourceLoader.exists(CONTACT_AO_PATH):
		_contact_ao_tex = ResourceLoader.load(CONTACT_AO_PATH, "Texture2D") as Texture2D

	var quad: QuadMesh = QuadMesh.new()
	quad.size = Vector2(3.15, 12.85)

	_contact_shadow_mat = StandardMaterial3D.new()
	_contact_shadow_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_contact_shadow_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_contact_shadow_mat.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
	_contact_shadow_mat.cull_mode = BaseMaterial3D.CULL_BACK
	_contact_shadow_mat.render_priority = -1
	if _contact_ao_tex != null:
		_contact_shadow_mat.albedo_texture = _contact_ao_tex
		_contact_shadow_mat.albedo_color = Color(1.0, 1.0, 1.0, 0.94)
	else:
		_contact_shadow_mat.albedo_color = Color(0.04, 0.05, 0.07, 0.50)

	_contact_shadow = MeshInstance3D.new()
	_contact_shadow.name = "ContactShadowAO"
	_contact_shadow.mesh = quad
	_contact_shadow.material_override = _contact_shadow_mat
	_contact_shadow.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_contact_shadow.position = Vector3(0.0, 0.02, 0.05)
	_contact_shadow.rotation_degrees = Vector3(-90.0, 0.0, 0.0)
	parent_node.add_child(_contact_shadow)


func _load_showcase_bus(parent_node: Node3D) -> void:
	if ResourceLoader.exists(BUS_GLB_PATH):
		var packed: Resource = ResourceLoader.load(BUS_GLB_PATH)
		if packed is PackedScene:
			var inst: Node = (packed as PackedScene).instantiate()
			if inst is Node3D:
				_bus_visual = inst as Node3D
	if _bus_visual == null:
		_bus_visual = Node3D.new()
	_bus_visual.name = "BusVisual"
	parent_node.add_child(_bus_visual)

	_optimize_cabin_multimesh(_bus_visual)
	_hide_micro_interior_nodes(_bus_visual)
	_calibrate_bus_materials(_bus_visual)
	_bind_bus_anim_nodes(_bus_visual)

	var initial_livery: String = GameConstants.DEFAULT_LIVERY_PATH
	if ProfileState != null and not ProfileState.active_livery_path.strip_edges().is_empty():
		initial_livery = ProfileState.active_livery_path.strip_edges()
	if not _apply_livery_to_showcase(initial_livery):
		_apply_livery_to_showcase(GameConstants.DEFAULT_LIVERY_PATH)


func _hide_micro_interior_nodes(root_3d: Node3D) -> void:
	for nm: String in GARAGE_HIDDEN_INTERIOR_NODES:
		var child_n: Node3D = root_3d.find_child(nm, true, false) as Node3D
		if child_n != null:
			child_n.visible = false


func _optimize_cabin_multimesh(root_3d: Node3D) -> void:
	_cabin_multimesh_nodes.clear()
	_cabin_multimesh_stats = {"seats_merged": 0, "curtains_l_merged": 0, "curtains_r_merged": 0}
	var cabin_root: Node3D = root_3d.find_child("Socket_CabinInterior", true, false) as Node3D
	var search_root: Node3D = cabin_root if cabin_root != null else root_3d

	var seat_nodes: Array[MeshInstance3D] = []
	var curt_l_nodes: Array[MeshInstance3D] = []
	var curt_r_nodes: Array[MeshInstance3D] = []
	_collect_cabin_meshes(search_root, seat_nodes, curt_l_nodes, curt_r_nodes)

	if not seat_nodes.is_empty():
		_build_multimesh_batch(search_root, "CabinSeatsMultiMesh", seat_nodes)
	if not curt_l_nodes.is_empty():
		_build_multimesh_batch(search_root, "CabinCurtainsLMultiMesh", curt_l_nodes)
	if not curt_r_nodes.is_empty():
		_build_multimesh_batch(search_root, "CabinCurtainsRMultiMesh", curt_r_nodes)

	_cabin_multimesh_stats = {
		"seats_merged": seat_nodes.size(),
		"curtains_l_merged": curt_l_nodes.size(),
		"curtains_r_merged": curt_r_nodes.size(),
	}


func _collect_cabin_meshes(
	node: Node,
	seat_nodes: Array[MeshInstance3D],
	curt_l_nodes: Array[MeshInstance3D],
	curt_r_nodes: Array[MeshInstance3D]
) -> void:
	for child: Node in node.get_children():
		if child is MeshInstance3D:
			var nm: String = child.name
			if (nm.begins_with("Seat_L") or nm.begins_with("Seat_R")) and nm != "Seat_RearBench_5":
				seat_nodes.append(child as MeshInstance3D)
			elif nm.begins_with("Cabin_Curtain_L"):
				curt_l_nodes.append(child as MeshInstance3D)
			elif nm.begins_with("Cabin_Curtain_R"):
				curt_r_nodes.append(child as MeshInstance3D)
		_collect_cabin_meshes(child, seat_nodes, curt_l_nodes, curt_r_nodes)


func _build_multimesh_batch(parent_root: Node3D, mm_name: String, nodes: Array[MeshInstance3D]) -> void:
	if nodes.is_empty() or nodes[0].mesh == null:
		return
	var shared_mesh: Mesh = nodes[0].mesh
	var mm: MultiMesh = MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = shared_mesh
	mm.instance_count = nodes.size()

	for i: int in range(nodes.size()):
		var xf_rel: Transform3D = _compute_transform_in_ancestor(nodes[i], parent_root)
		mm.set_instance_transform(i, xf_rel)

	var mmi: MultiMeshInstance3D = MultiMeshInstance3D.new()
	mmi.name = mm_name
	mmi.multimesh = mm
	mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent_root.add_child(mmi)
	_cabin_multimesh_nodes.append(mmi)

	for n: MeshInstance3D in nodes:
		var p: Node = n.get_parent()
		if p != null:
			p.remove_child(n)
		n.free()


func _compute_transform_in_ancestor(node: Node3D, ancestor: Node3D) -> Transform3D:
	var xf: Transform3D = node.transform
	var cur: Node = node.get_parent()
	while cur != null and cur != ancestor:
		if cur is Node3D:
			xf = (cur as Node3D).transform * xf
		cur = cur.get_parent()
	return xf


func _calibrate_bus_materials(node: Node) -> void:
	if node is MeshInstance3D:
		var mi: MeshInstance3D = node as MeshInstance3D
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		if mi.mesh != null:
			_calibrate_mesh_surfaces(mi, mi.mesh)
	elif node is MultiMeshInstance3D:
		var mmi: MultiMeshInstance3D = node as MultiMeshInstance3D
		mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	for child: Node in node.get_children():
		_calibrate_bus_materials(child)


func _calibrate_mesh_surfaces(mi: MeshInstance3D, mesh_res: Mesh) -> void:
	var surf_count: int = mesh_res.get_surface_count()
	for s_idx: int in range(surf_count):
		var mat: Material = mi.get_surface_override_material(s_idx)
		if mat == null:
			mat = mesh_res.surface_get_material(s_idx)
		if not (mat is StandardMaterial3D):
			continue
		var std: StandardMaterial3D = mat as StandardMaterial3D
		var mat_name: String = std.resource_name.strip_edges()
		var fmt: int = mesh_res.surface_get_format(s_idx)

		if mat_name == "livery_body" or mat_name.begins_with("livery_body"):
			if _shared_livery_mat == null:
				_shared_livery_mat = std.duplicate() as StandardMaterial3D
				_shared_livery_mat.resource_name = "livery_body"
				_shared_livery_mat.cull_mode = BaseMaterial3D.CULL_BACK
				_shared_livery_mat.metallic = 0.18
				_shared_livery_mat.roughness = 0.22
				_shared_livery_mat.metallic_specular = 0.55
				_shared_livery_mat.clearcoat_enabled = true
				_shared_livery_mat.clearcoat = 1.0
				_shared_livery_mat.clearcoat_roughness = 0.06
				_shared_livery_mat.ao_light_affect = maxf(_shared_livery_mat.ao_light_affect, 0.72)
				_default_livery_tex = _shared_livery_mat.albedo_texture
			_sanitize_material_attrs(_shared_livery_mat, fmt)
			mi.set_surface_override_material(s_idx, _shared_livery_mat)
			_livery_bound_meshes.append(mi)
			_livery_bound_surfaces.append(s_idx)
		elif mat_name == "mat_glass_windshield" or mat_name.begins_with("mat_glass_windshield"):
			if _shared_glass_windshield_mat == null:
				_shared_glass_windshield_mat = std.duplicate() as StandardMaterial3D
				_shared_glass_windshield_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
				_shared_glass_windshield_mat.albedo_color = Color(0.08, 0.09, 0.10, 0.20)
				_shared_glass_windshield_mat.roughness = 0.04
				_shared_glass_windshield_mat.metallic = 0.05
				_shared_glass_windshield_mat.metallic_specular = 0.85
				_shared_glass_windshield_mat.clearcoat_enabled = true
				_shared_glass_windshield_mat.clearcoat = 0.80
				_shared_glass_windshield_mat.clearcoat_roughness = 0.04
				_shared_glass_windshield_mat.cull_mode = BaseMaterial3D.CULL_BACK
			_sanitize_material_attrs(_shared_glass_windshield_mat, fmt)
			mi.set_surface_override_material(s_idx, _shared_glass_windshield_mat)
			_override_bound_meshes.append(mi)
			_override_bound_surfaces.append(s_idx)
		elif mat_name == "mat_glass_tinted" or mat_name.begins_with("mat_glass_tinted"):
			if _shared_glass_tinted_mat == null:
				_shared_glass_tinted_mat = std.duplicate() as StandardMaterial3D
				_shared_glass_tinted_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
				_shared_glass_tinted_mat.albedo_color = Color(0.06, 0.08, 0.09, 0.36)
				_shared_glass_tinted_mat.roughness = 0.04
				_shared_glass_tinted_mat.metallic = 0.05
				_shared_glass_tinted_mat.metallic_specular = 0.85
				_shared_glass_tinted_mat.clearcoat_enabled = true
				_shared_glass_tinted_mat.clearcoat = 0.80
				_shared_glass_tinted_mat.clearcoat_roughness = 0.04
				_shared_glass_tinted_mat.cull_mode = BaseMaterial3D.CULL_BACK
			_sanitize_material_attrs(_shared_glass_tinted_mat, fmt)
			mi.set_surface_override_material(s_idx, _shared_glass_tinted_mat)
			_override_bound_meshes.append(mi)
			_override_bound_surfaces.append(s_idx)
		elif mat_name == "mat_dash_vinyl" or mat_name.begins_with("mat_dash_vinyl"):
			if _shared_dash_vinyl_mat == null:
				_shared_dash_vinyl_mat = std.duplicate() as StandardMaterial3D
				_shared_dash_vinyl_mat.albedo_color = Color(0.25, 0.25, 0.255, 1.0)
				_shared_dash_vinyl_mat.roughness = 0.74
				_shared_dash_vinyl_mat.metallic = 0.0
				_shared_dash_vinyl_mat.cull_mode = BaseMaterial3D.CULL_BACK
			_sanitize_material_attrs(_shared_dash_vinyl_mat, fmt)
			mi.set_surface_override_material(s_idx, _shared_dash_vinyl_mat)
			_override_bound_meshes.append(mi)
			_override_bound_surfaces.append(s_idx)
		elif mat_name == "mat_trim_black" or mat_name.begins_with("mat_trim_black"):
			if _shared_trim_black_mat == null:
				_shared_trim_black_mat = std.duplicate() as StandardMaterial3D
				_shared_trim_black_mat.albedo_color = Color(0.22, 0.22, 0.225, 1.0)
				_shared_trim_black_mat.roughness = 0.72
				_shared_trim_black_mat.metallic = 0.0
				_shared_trim_black_mat.cull_mode = BaseMaterial3D.CULL_BACK
			_sanitize_material_attrs(_shared_trim_black_mat, fmt)
			mi.set_surface_override_material(s_idx, _shared_trim_black_mat)
			_override_bound_meshes.append(mi)
			_override_bound_surfaces.append(s_idx)


func _sanitize_material_attrs(mat: StandardMaterial3D, fmt: int) -> void:
	if mat.vertex_color_use_as_albedo and (fmt & Mesh.ARRAY_FORMAT_COLOR) == 0:
		mat.vertex_color_use_as_albedo = false
	if mat.ao_enabled and mat.ao_on_uv2 and (fmt & Mesh.ARRAY_FORMAT_TEX_UV2) == 0:
		mat.ao_on_uv2 = false
	if (mat.normal_enabled or mat.clearcoat_enabled) and (fmt & Mesh.ARRAY_FORMAT_TANGENT) == 0:
		mat.normal_enabled = false
		mat.clearcoat_enabled = false


func _clear_3d_material_overrides() -> void:
	for i: int in range(_livery_bound_meshes.size()):
		var mi: MeshInstance3D = _livery_bound_meshes[i]
		if mi != null and is_instance_valid(mi):
			mi.set_surface_override_material(_livery_bound_surfaces[i], null)
	_livery_bound_meshes.clear()
	_livery_bound_surfaces.clear()

	for i: int in range(_override_bound_meshes.size()):
		var omi: MeshInstance3D = _override_bound_meshes[i]
		if omi != null and is_instance_valid(omi):
			omi.set_surface_override_material(_override_bound_surfaces[i], null)
	_override_bound_meshes.clear()
	_override_bound_surfaces.clear()

	for i: int in range(_headlight_meshes.size()):
		var hm: MeshInstance3D = _headlight_meshes[i]
		if hm != null and is_instance_valid(hm):
			hm.set_surface_override_material(_headlight_surfs[i], null)
	for i: int in range(_taillight_meshes.size()):
		var tm: MeshInstance3D = _taillight_meshes[i]
		if tm != null and is_instance_valid(tm):
			tm.set_surface_override_material(_taillight_surfs[i], null)
	for i: int in range(_turn_meshes.size()):
		var trm: MeshInstance3D = _turn_meshes[i]
		if trm != null and is_instance_valid(trm):
			trm.set_surface_override_material(_turn_surfs[i], null)

	if _shared_livery_mat != null:
		_shared_livery_mat.albedo_texture = null
	_shared_livery_mat = null
	_shared_glass_windshield_mat = null
	_shared_glass_tinted_mat = null
	_shared_dash_vinyl_mat = null
	_shared_trim_black_mat = null


func _bind_bus_anim_nodes(root_3d: Node3D) -> void:
	_door_front = root_3d.find_child("Door_Front", true, false) as Node3D
	_door_front_arm = root_3d.find_child("Door_Front_Arm", true, false) as Node3D
	if _door_front != null:
		_door_front_rest_pos = _door_front.position
		_door_front_rest_basis = _door_front.basis
		_door_front_open_angle_deg = _read_extra_float(_door_front, "open_angle_deg", FRONT_DOOR_DEFAULT_ANGLE_DEG)
	if _door_front_arm != null:
		_door_front_arm_rest_basis = _door_front_arm.basis

	for i: int in range(LUGGAGE_NAMES.size()):
		var ln: Node3D = root_3d.find_child(LUGGAGE_NAMES[i], true, false) as Node3D
		_luggage_nodes[i] = ln
		if ln != null:
			_luggage_rest_basis[i] = ln.basis
			_luggage_open_angles[i] = _read_extra_float(ln, "open_angle_deg", LUGGAGE_DEFAULT_ANGLE_DEG)

	_bind_light_group(root_3d, HEADLIGHT_NAMES, "mat_led_white", _headlight_meshes, _headlight_mats, _headlight_surfs)
	_bind_light_group(root_3d, TAILLIGHT_NAMES, "mat_lens_red", _taillight_meshes, _taillight_mats, _taillight_surfs)
	_bind_light_group(root_3d, TURN_LIGHT_NAMES, "mat_lens_amber", _turn_meshes, _turn_mats, _turn_surfs)


func _bind_light_group(
	root_3d: Node3D,
	names: Array[String],
	preferred_mat_prefix: String,
	out_meshes: Array[MeshInstance3D],
	out_mats: Array[StandardMaterial3D],
	out_surfs: PackedInt32Array
) -> void:
	out_meshes.clear()
	out_mats.clear()
	out_surfs.clear()
	for nm: String in names:
		var lm: MeshInstance3D = root_3d.find_child(nm, true, false) as MeshInstance3D
		if lm == null or lm.mesh == null or lm.mesh.get_surface_count() <= 0:
			continue
		var target_s: int = 0
		for s_idx: int in range(lm.mesh.get_surface_count()):
			var sm: Material = lm.mesh.surface_get_material(s_idx)
			if sm != null and sm.resource_name.strip_edges().begins_with(preferred_mat_prefix):
				target_s = s_idx
				break
		var src: Material = lm.get_active_material(target_s)
		var dup: StandardMaterial3D = (src as StandardMaterial3D).duplicate() as StandardMaterial3D if src is StandardMaterial3D else StandardMaterial3D.new()
		dup.cull_mode = BaseMaterial3D.CULL_BACK
		dup.emission_enabled = false
		dup.emission_energy_multiplier = 0.0
		lm.set_surface_override_material(target_s, dup)
		out_meshes.append(lm)
		out_mats.append(dup)
		out_surfs.append(target_s)


func _read_extra_float(node: Node, key: String, fallback: float) -> float:
	if node == null:
		return fallback
	if node.has_meta(key):
		var v: Variant = node.get_meta(key)
		if typeof(v) == TYPE_FLOAT or typeof(v) == TYPE_INT:
			return float(v)
	if node.has_meta("extras"):
		var ex: Variant = node.get_meta("extras")
		if ex is Dictionary and (ex as Dictionary).has(key):
			var ev: Variant = (ex as Dictionary)[key]
			if typeof(ev) == TYPE_FLOAT or typeof(ev) == TYPE_INT:
				return float(ev)
	return fallback


func _update_front_door_anim(dt: float) -> void:
	var target: float = 1.0 if _door_front_open else 0.0
	if not is_equal_approx(_door_front_progress, target):
		_door_front_progress = move_toward(_door_front_progress, target, dt / FRONT_DOOR_DURATION_SEC)
	if is_equal_approx(_door_front_progress, _door_front_applied):
		return
	_door_front_applied = _door_front_progress

	var p: float = _door_front_progress
	var smooth_p: float = p * p * (3.0 - 2.0 * p)
	var rot_y: Basis = Basis(Vector3.UP, smooth_p * deg_to_rad(_door_front_open_angle_deg))
	if _door_front_arm != null:
		_door_front_arm.basis = rot_y * _door_front_arm_rest_basis
	if _door_front != null:
		var delta_r: Vector3 = rot_y * DOOR_FRONT_ARM_R0 - DOOR_FRONT_ARM_R0
		_door_front.position = _door_front_rest_pos + Vector3(delta_r.x, 0.0, delta_r.z)
		_door_front.basis = _door_front_rest_basis


func _update_luggage_anim(dt: float) -> void:
	var target: float = 1.0 if _luggage_open else 0.0
	for i: int in range(6):
		var ln: Node3D = _luggage_nodes[i]
		if ln == null:
			continue
		if _luggage_delay[i] > 0.0:
			_luggage_delay[i] = maxf(_luggage_delay[i] - dt, 0.0)
			continue
		if not is_equal_approx(_luggage_progress[i], target):
			_luggage_progress[i] = move_toward(_luggage_progress[i], target, dt / LUGGAGE_DURATION_SEC)
		if is_equal_approx(_luggage_progress[i], _luggage_applied[i]):
			continue
		_luggage_applied[i] = _luggage_progress[i]
		var p: float = _luggage_progress[i]
		var smooth_p: float = p * p * (3.0 - 2.0 * p)
		var ang_rad: float = smooth_p * deg_to_rad(_luggage_open_angles[i])
		var signed_ang: float = -ang_rad if i < 3 else ang_rad
		ln.basis = _luggage_rest_basis[i] * Basis(Vector3.BACK, signed_ang)


func _update_lights_dirty(force: bool = false) -> void:
	var turn_lit: bool = _hazard_on and _hazard_blink_state
	var mask: int = (1 if _lights_on else 0) | ((1 if turn_lit else 0) << 1)
	if not force and mask == _last_light_mask:
		return
	_last_light_mask = mask

	for hm: StandardMaterial3D in _headlight_mats:
		if hm != null:
			hm.emission_enabled = _lights_on
			hm.emission = Color(0.98, 0.98, 1.0, 1.0)
			hm.emission_energy_multiplier = 3.4 if _lights_on else 0.0
	for tm: StandardMaterial3D in _taillight_mats:
		if tm != null:
			tm.emission_enabled = _lights_on
			tm.emission = Color(1.0, 0.14, 0.10, 1.0)
			tm.emission_energy_multiplier = 1.4 if _lights_on else 0.0
	for trm: StandardMaterial3D in _turn_mats:
		if trm != null:
			trm.emission_enabled = turn_lit
			trm.emission = Color(1.0, 0.58, 0.05, 1.0)
			trm.emission_energy_multiplier = 4.2 if turn_lit else 0.0


# ---------------------------------------------------------------------------
# Safe Custom PNG Livery Loader (Preserves AO, Normal, Clearcoat, Metallic, Roughness)
# ---------------------------------------------------------------------------
func _apply_livery_to_showcase(livery_path: String) -> bool:
	var clean: String = livery_path.strip_edges().replace("\\", "/")
	if clean.is_empty():
		clean = GameConstants.DEFAULT_LIVERY_PATH
	if clean.contains(".."):
		return false

	var new_tex: Texture2D = null
	if clean == GameConstants.DEFAULT_LIVERY_PATH and _default_livery_tex != null:
		new_tex = _default_livery_tex
		_custom_livery_tex = null
	elif clean.begins_with("res://"):
		if not ResourceLoader.exists(clean):
			return false
		new_tex = ResourceLoader.load(clean, "Texture2D") as Texture2D
		if new_tex == null:
			return false
		_custom_livery_tex = null
	elif clean.begins_with(GameConstants.LIVERY_USER_DIR + "/"):
		new_tex = _load_safe_user_png(clean)
		if new_tex == null:
			return false
	else:
		return false

	if _shared_livery_mat != null:
		_shared_livery_mat.albedo_texture = new_tex
		_shared_livery_mat.cull_mode = BaseMaterial3D.CULL_BACK
	return true


func _load_safe_user_png(user_path: String) -> ImageTexture:
	if not user_path.to_lower().ends_with(".png") or not FileAccess.file_exists(user_path):
		return null
	var f: FileAccess = FileAccess.open(user_path, FileAccess.READ)
	if f == null:
		return null
	var byte_len: int = f.get_length()
	if byte_len < 33 or byte_len > MAX_CUSTOM_LIVERY_BYTES:
		f.close()
		return null
	var hdr: PackedByteArray = f.get_buffer(24)
	f.close()
	if hdr.size() < 24:
		return null
	if (
		hdr[0] != 0x89 or hdr[1] != 0x50 or hdr[2] != 0x4E or hdr[3] != 0x47
		or hdr[4] != 0x0D or hdr[5] != 0x0A or hdr[6] != 0x1A or hdr[7] != 0x0A
		or hdr[12] != 0x49 or hdr[13] != 0x48 or hdr[14] != 0x44 or hdr[15] != 0x52
	):
		return null
	var w: int = (int(hdr[16]) << 24) | (int(hdr[17]) << 16) | (int(hdr[18]) << 8) | int(hdr[19])
	var h: int = (int(hdr[20]) << 24) | (int(hdr[21]) << 16) | (int(hdr[22]) << 8) | int(hdr[23])
	if w <= 0 or h <= 0 or w > MAX_CUSTOM_LIVERY_DIM or h > MAX_CUSTOM_LIVERY_DIM:
		return null

	var img: Image = Image.new()
	if img.load(user_path) != OK:
		return null
	if img.get_width() > MAX_CUSTOM_LIVERY_DIM or img.get_height() > MAX_CUSTOM_LIVERY_DIM:
		return null
	if not img.has_mipmaps():
		img.generate_mipmaps()
	_custom_livery_tex = ImageTexture.create_from_image(img)
	return _custom_livery_tex


func _list_user_liveries() -> Array[String]:
	var out: Array[String] = []
	var abs_dir: String = ProjectSettings.globalize_path(GameConstants.LIVERY_USER_DIR)
	if abs_dir.is_empty() or not DirAccess.dir_exists_absolute(abs_dir):
		return out
	var da: DirAccess = DirAccess.open(abs_dir)
	if da == null:
		return out
	da.include_navigational = false
	if da.list_dir_begin() == OK:
		var entry: String = da.get_next()
		while not entry.is_empty():
			if not da.current_is_dir() and entry.to_lower().ends_with(".png"):
				out.append(GameConstants.LIVERY_USER_DIR + "/" + entry)
			entry = da.get_next()
		da.list_dir_end()
	out.sort()
	return out


# ---------------------------------------------------------------------------
# Turntable 360-deg Touch/Mouse Drag Capture (iOS DEVICE_ID_EMULATION Guarded)
# ---------------------------------------------------------------------------
func _build_drag_capture_layer() -> void:
	_drag_area = Control.new()
	_drag_area.name = "TurntableDragArea"
	_drag_area.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_drag_area.mouse_filter = Control.MOUSE_FILTER_STOP
	_drag_area.gui_input.connect(_on_drag_area_gui_input)
	add_child(_drag_area)


func _on_drag_area_gui_input(event: InputEvent) -> void:
	if event is InputEventScreenTouch:
		var st: InputEventScreenTouch = event as InputEventScreenTouch
		if st.pressed and _drag_touch_id == -1:
			_drag_touch_id = st.index
			_is_dragging = true
			_snapping_yaw = false
			_user_has_dragged = true
			_turntable_angular_vel = 0.0
		elif not st.pressed and st.index == _drag_touch_id:
			_drag_touch_id = -1
			_is_dragging = false
		return

	if event is InputEventScreenDrag:
		var sd: InputEventScreenDrag = event as InputEventScreenDrag
		if sd.index == _drag_touch_id:
			_apply_turntable_drag_delta(sd.relative.x)
		return

	if event.device == InputEvent.DEVICE_ID_EMULATION:
		return

	if event is InputEventMouseButton:
		var mb: InputEventMouseButton = event as InputEventMouseButton
		if mb.button_index == MOUSE_BUTTON_LEFT:
			if mb.pressed:
				_is_dragging = true
				_snapping_yaw = false
				_user_has_dragged = true
				_turntable_angular_vel = 0.0
			else:
				_is_dragging = false
		return

	if event is InputEventMouseMotion:
		var mm: InputEventMouseMotion = event as InputEventMouseMotion
		if _is_dragging:
			_apply_turntable_drag_delta(mm.relative.x)
		else:
			var vp_w: float = maxf(get_viewport_rect().size.x, 1.0)
			var norm_x: float = (mm.position.x / vp_w) * 2.0 - 1.0
			_target_parallax_x = clampf(-norm_x * 9.0, -10.0, 10.0)


func _apply_turntable_drag_delta(dx: float) -> void:
	var yaw_step: float = dx * 0.34
	_turntable_yaw_deg = wrapf(_turntable_yaw_deg + yaw_step, -180.0, 180.0)
	_turntable_angular_vel = clampf(yaw_step * 28.0, -240.0, 240.0)
	_target_parallax_x = clampf(_target_parallax_x - dx * 0.09, -18.0, 18.0)


func _cancel_active_drag() -> void:
	_is_dragging = false
	_drag_touch_id = -1


# ---------------------------------------------------------------------------
# Layer 2: BUSSID Commercial UI Chrome (Batched TopBar, LeftSidebar, VehicleCard)
# ---------------------------------------------------------------------------
func _build_layer2_chrome() -> void:
	_chrome_root = Control.new()
	_chrome_root.name = "UIChrome"
	_chrome_root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_chrome_root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_chrome_root)

	# --- Top Metallic Charcoal Header Bar (height = 50px, 1 batched backdrop painter) ---
	_top_bar = Control.new()
	_top_bar.name = "TopBar"
	_chrome_root.add_child(_top_bar)

	_top_bar_painter = _BatchChromePainter.new()
	_top_bar_painter.name = "TopBarPainter"
	_top_bar_painter.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_top_bar_painter.panel_bg = GameTheme.COL_TOPBAR_BG
	_top_bar_painter.panel_border = GameTheme.COL_AMBER_BORDER
	_top_bar_painter.panel_border_w = 2.0
	_top_bar_painter.bottom_border_only = true
	_top_bar.add_child(_top_bar_painter)

	_top_bar_margin = MarginContainer.new()
	_top_bar_margin.name = "TopBarMargin"
	_top_bar_margin.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_top_bar_margin.add_theme_constant_override("margin_left", 12)
	_top_bar_margin.add_theme_constant_override("margin_right", 12)
	_top_bar_margin.add_theme_constant_override("margin_top", 6)
	_top_bar_margin.add_theme_constant_override("margin_bottom", 8)
	_top_bar.add_child(_top_bar_margin)

	var top_row: HBoxContainer = HBoxContainer.new()
	top_row.add_theme_constant_override("separation", 7)
	top_row.alignment = BoxContainer.ALIGNMENT_CENTER
	_top_bar_margin.add_child(top_row)

	top_row.add_child(_create_atlas_icon_rect(ICON_SLOT_ONLINE, Vector2(14.0, 14.0)))
	top_row.add_child(_create_atlas_icon_rect(ICON_SLOT_AVATAR, Vector2(26.0, 26.0)))

	_lbl_player_name = Label.new()
	_lbl_player_name.name = "DriverNameLabel"
	_lbl_player_name.text = ProfileState.DEFAULT_PLAYER_NAME
	GameTheme.style_label(_lbl_player_name, 14, GameTheme.COL_TEXT_PRIMARY, false, true)
	top_row.add_child(_lbl_player_name)

	var btn_edit_name: Button = _create_batched_icon_button(_top_bar_painter, ICON_SLOT_PENCIL, GameTheme.COL_STEEL_BTN, GameTheme.COL_STEEL_HOVER, GameTheme.COL_STEEL_BORDER, GameTheme.COL_AMBER_BRIGHT, Vector2(30.0, 30.0))
	btn_edit_name.name = "EditNameButton"
	btn_edit_name.pressed.connect(_open_rename_modal)
	top_row.add_child(btn_edit_name)

	# Balance box drawn inside TopBarPainter (0 extra StyleBox DC)
	var bal_margin: MarginContainer = MarginContainer.new()
	bal_margin.name = "BalancePanel"
	bal_margin.add_theme_constant_override("margin_left", 8)
	bal_margin.add_theme_constant_override("margin_right", 8)
	bal_margin.add_theme_constant_override("margin_top", 4)
	bal_margin.add_theme_constant_override("margin_bottom", 4)
	top_row.add_child(bal_margin)
	_top_bar_painter.extra_rects.append({"ctrl": bal_margin, "bg": GameTheme.COL_PANEL_INSET, "border": Color(0.42, 0.45, 0.50, 0.85)})

	var bal_row: HBoxContainer = HBoxContainer.new()
	bal_row.add_theme_constant_override("separation", 5)
	bal_margin.add_child(bal_row)
	bal_row.add_child(_create_atlas_icon_rect(ICON_SLOT_COIN, Vector2(18.0, 18.0)))

	_lbl_balance = Label.new()
	_lbl_balance.name = "BalanceLabel"
	_lbl_balance.text = "25.000.000 đ"
	GameTheme.style_label(_lbl_balance, 13, Color(1.0, 0.86, 0.44, 1.0), true, true)
	bal_row.add_child(_lbl_balance)

	var btn_add_vnd: Button = _create_batched_icon_button(_top_bar_painter, ICON_SLOT_PLUS, GameTheme.COL_PLAY_FREE, GameTheme.COL_PLAY_FREE_HL, GameTheme.COL_PLAY_FREE_HL, Color(0.56, 0.95, 0.56, 1.0), Vector2(28.0, 28.0))
	btn_add_vnd.name = "AddVndButton"
	btn_add_vnd.pressed.connect(_open_soon_modal.bind("soon_career_desc"))
	top_row.add_child(btn_add_vnd)

	var top_spacer: Control = Control.new()
	top_spacer.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	top_spacer.mouse_filter = Control.MOUSE_FILTER_IGNORE
	top_row.add_child(top_spacer)

	_btn_lang = _create_batched_text_button(_top_bar_painter, "VI", GameTheme.COL_AMBER, GameTheme.COL_AMBER_BRIGHT, GameTheme.COL_AMBER_BRIGHT, Color(1.0, 0.85, 0.45, 1.0), Vector2(44.0, 32.0), 12, true)
	_btn_lang.name = "LanguageToggleButton"
	_btn_lang.pressed.connect(_on_toggle_language_pressed)
	top_row.add_child(_btn_lang)

	var btn_events: Button = _create_batched_icon_button(_top_bar_painter, ICON_SLOT_GIFT, GameTheme.COL_STEEL_BTN, GameTheme.COL_STEEL_HOVER, GameTheme.COL_STEEL_BORDER, GameTheme.COL_AMBER_BRIGHT, Vector2(34.0, 32.0))
	btn_events.name = "EventsButton"
	btn_events.pressed.connect(_open_soon_modal.bind("soon_events_desc"))
	top_row.add_child(btn_events)

	var btn_trophy: Button = _create_batched_icon_button(_top_bar_painter, ICON_SLOT_TROPHY, GameTheme.COL_STEEL_BTN, GameTheme.COL_STEEL_HOVER, GameTheme.COL_STEEL_BORDER, GameTheme.COL_AMBER_BRIGHT, Vector2(34.0, 32.0))
	btn_trophy.name = "AchievementsButton"
	btn_trophy.pressed.connect(_open_soon_modal.bind("soon_driver_desc"))
	top_row.add_child(btn_trophy)

	var btn_settings: Button = _create_batched_icon_button(_top_bar_painter, ICON_SLOT_SETTINGS, GameTheme.COL_STEEL_BTN, GameTheme.COL_STEEL_HOVER, GameTheme.COL_STEEL_BORDER, GameTheme.COL_AMBER_BRIGHT, Vector2(34.0, 32.0))
	btn_settings.name = "SettingsButton"
	btn_settings.pressed.connect(_on_open_settings_pressed)
	top_row.add_child(btn_settings)

	var btn_quit: Button = _create_batched_icon_button(_top_bar_painter, ICON_SLOT_CLOSE_X, GameTheme.COL_RED_CLOSE, GameTheme.COL_RED_CLOSE_HL, GameTheme.COL_RED_CLOSE_HL, Color(1.0, 0.55, 0.55, 1.0), Vector2(34.0, 32.0))
	btn_quit.name = "QuitButton"
	btn_quit.pressed.connect(_on_quit_pressed)
	top_row.add_child(btn_quit)

	# --- Left Sidebar Panel (width = 204px, 1 batched bevel painter for all 7 buttons!) ---
	_left_sidebar = Control.new()
	_left_sidebar.name = "LeftSidebar"
	_chrome_root.add_child(_left_sidebar)

	_sidebar_painter = _BatchChromePainter.new()
	_sidebar_painter.name = "SidebarPainter"
	_sidebar_painter.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_sidebar_painter.panel_bg = Color(0.115, 0.125, 0.145, 0.93)
	_sidebar_painter.panel_border = GameTheme.COL_AMBER_BORDER
	_sidebar_painter.panel_border_w = 2.0
	_left_sidebar.add_child(_sidebar_painter)

	var side_margin: MarginContainer = MarginContainer.new()
	side_margin.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	side_margin.add_theme_constant_override("margin_left", 10)
	side_margin.add_theme_constant_override("margin_right", 10)
	side_margin.add_theme_constant_override("margin_top", 10)
	side_margin.add_theme_constant_override("margin_bottom", 8)
	_left_sidebar.add_child(side_margin)

	var side_v: VBoxContainer = VBoxContainer.new()
	side_v.add_theme_constant_override("separation", 6)
	side_margin.add_child(side_v)

	_lbl_sec_play = _add_sidebar_section_header(side_v, "CHƠI GAME")

	_btn_free_mode = _create_batched_text_button(_sidebar_painter, "Lái Tự Do", GameTheme.COL_PLAY_FREE, GameTheme.COL_PLAY_FREE_HL, GameTheme.COL_PLAY_FREE_HL, Color(0.56, 0.95, 0.56, 1.0), Vector2(184.0, 38.0), 14, true)
	_btn_free_mode.name = "FreeModeButton"
	_btn_free_mode.pressed.connect(_open_launch_modal)
	side_v.add_child(_btn_free_mode)

	_btn_career_mode = _create_badged_sidebar_button(side_v, "CareerModeButton", "Sự Nghiệp", GameTheme.COL_PLAY_CAREER, GameTheme.COL_PLAY_CAREER_HL, GameTheme.COL_PLAY_CAREER_HL, 38.0, "soon_career_desc")
	_btn_tour_mode = _create_badged_sidebar_button(side_v, "TourModeButton", "Tuyến Du Lịch", GameTheme.COL_PLAY_TOUR, GameTheme.COL_PLAY_TOUR_HL, GameTheme.COL_PLAY_TOUR_HL, 38.0, "soon_tour_desc")
	_btn_multi_mode = _create_badged_sidebar_button(side_v, "MultiplayerModeButton", "Đa Người Chơi", GameTheme.COL_PLAY_MULTI, GameTheme.COL_PLAY_MULTI_HL, GameTheme.COL_PLAY_MULTI_HL, 38.0, "soon_multi_desc")

	_lbl_sec_mgmt = _add_sidebar_section_header(side_v, "QUẢN LÝ")

	_btn_garage = _create_batched_text_button(_sidebar_painter, "Gara Xe", Color(0.26, 0.25, 0.24, 0.98), Color(0.36, 0.31, 0.24, 1.0), GameTheme.COL_AMBER_BRIGHT, Color(1.0, 0.80, 0.35, 1.0), Vector2(184.0, 38.0), 14, true)
	_btn_garage.name = "GarageButton"
	_btn_garage.pressed.connect(_on_enter_garage_pressed)
	side_v.add_child(_btn_garage)

	_btn_shop = _create_badged_sidebar_button(side_v, "ShopButton", "Cửa Hàng", GameTheme.COL_STEEL_BTN, GameTheme.COL_STEEL_HOVER, GameTheme.COL_STEEL_BORDER, 36.0, "soon_shop_desc")
	_btn_driver = _create_badged_sidebar_button(side_v, "DriverButton", "Tài Xế", GameTheme.COL_STEEL_BTN, GameTheme.COL_STEEL_HOVER, GameTheme.COL_STEEL_BORDER, 36.0, "soon_driver_desc")

	var lbl_ver: Label = Label.new()
	lbl_ver.name = "VersionLabel"
	lbl_ver.text = "BSVN v0.1.16"
	lbl_ver.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	GameTheme.style_label(lbl_ver, 10, GameTheme.COL_TEXT_MUTED, true, false)
	side_v.add_child(lbl_ver)

	# --- Bottom-Right Vehicle Info Card (width = 252px, batched painter) ---
	_vehicle_card = Control.new()
	_vehicle_card.name = "VehicleInfoCard"
	_chrome_root.add_child(_vehicle_card)

	_vcard_painter = _BatchChromePainter.new()
	_vcard_painter.name = "VCardPainter"
	_vcard_painter.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_vcard_painter.panel_bg = Color(0.105, 0.115, 0.135, 0.90)
	_vcard_painter.panel_border = Color(0.76, 0.48, 0.12, 0.88)
	_vcard_painter.panel_border_w = 1.5
	_vcard_painter.extra_rects.append({"rect": Rect2(12.0, 33.0, 228.0, 2.0), "bg": GameTheme.COL_AMBER})
	_vehicle_card.add_child(_vcard_painter)

	var vcard_margin: MarginContainer = MarginContainer.new()
	vcard_margin.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	vcard_margin.add_theme_constant_override("margin_left", 12)
	vcard_margin.add_theme_constant_override("margin_right", 12)
	vcard_margin.add_theme_constant_override("margin_top", 8)
	vcard_margin.add_theme_constant_override("margin_bottom", 8)
	_vehicle_card.add_child(vcard_margin)

	var vcard_v: VBoxContainer = VBoxContainer.new()
	vcard_v.add_theme_constant_override("separation", 6)
	vcard_margin.add_child(vcard_v)

	_lbl_bus_title = Label.new()
	_lbl_bus_title.name = "BusTitleLabel"
	_lbl_bus_title.text = "BlueSky 45 Touring"
	GameTheme.style_label(_lbl_bus_title, 16, GameTheme.COL_TEXT_PRIMARY, true, true)
	vcard_v.add_child(_lbl_bus_title)

	_lbl_health_val = Label.new()
	_lbl_health_val.text = "Tình trạng xe: 100% (Rất Tốt)"
	GameTheme.style_label(_lbl_health_val, 12, GameTheme.COL_TEXT_GOOD, false, true)
	vcard_v.add_child(_lbl_health_val)

	_lbl_bus_load = Label.new()
	_lbl_bus_load.name = "BusLoadSummaryLabel"
	_lbl_bus_load.text = "28/45 khách | 15.3 tấn | 323 L dầu"
	GameTheme.style_label(_lbl_bus_load, 11, GameTheme.COL_TEXT_MUTED, false, false)
	vcard_v.add_child(_lbl_bus_load)

	# --- Bottom-Center Subtle 360-deg Drag Hint ---
	_drag_hint_panel = PanelContainer.new()
	_drag_hint_panel.name = "DragHintPanel"
	_drag_hint_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_drag_hint_panel.add_theme_stylebox_override("panel", _sb_hint)
	_styled_panels.append(_drag_hint_panel)
	_chrome_root.add_child(_drag_hint_panel)

	_lbl_drag_hint = Label.new()
	_lbl_drag_hint.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_lbl_drag_hint.text = "Vuốt ngang trên xe để xoay 360 độ"
	_lbl_drag_hint.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	GameTheme.style_label(_lbl_drag_hint, 11, Color(0.92, 0.90, 0.86, 0.92), false, false)
	_drag_hint_panel.add_child(_lbl_drag_hint)


func _add_sidebar_section_header(parent: VBoxContainer, text: String) -> Label:
	var lbl: Label = Label.new()
	lbl.text = text
	GameTheme.style_label(lbl, 12, GameTheme.COL_TEXT_AMBER, true, true)
	parent.add_child(lbl)
	return lbl


func _create_badged_sidebar_button(
	parent: VBoxContainer,
	btn_name: String,
	label_text: String,
	bg_col: Color,
	hov_col: Color,
	bd_col: Color,
	height_px: float,
	soon_key: String
) -> Button:
	var btn: Button = _create_batched_text_button(_sidebar_painter, label_text, bg_col, hov_col, bd_col, GameTheme.COL_AMBER_BRIGHT, Vector2(184.0, height_px), 12, true)
	btn.name = btn_name
	btn.alignment = HORIZONTAL_ALIGNMENT_LEFT
	btn.pressed.connect(_open_soon_modal.bind(soon_key))
	parent.add_child(btn)

	# Clean corner label tag (zero overlap with left-aligned label)
	var badge: Label = Label.new()
	badge.text = "SẮP RA MẮT"
	badge.mouse_filter = Control.MOUSE_FILTER_IGNORE
	badge.set_anchors_and_offsets_preset(Control.PRESET_TOP_RIGHT)
	badge.offset_left = -68.0
	badge.offset_right = -5.0
	badge.offset_top = 1.0
	badge.offset_bottom = 13.0
	badge.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	GameTheme.style_label(badge, 8, Color(1.0, 0.86, 0.44, 0.96), true, true)
	btn.add_child(badge)
	_soon_badges.append(badge)
	return btn


# ---------------------------------------------------------------------------
# Live 3D Garage Customization Drawer (Right Side + Top-Left Back Button)
# ---------------------------------------------------------------------------
func _build_garage_drawer() -> void:
	_btn_garage_back = _create_text_button("< Quay Lại", _sb_btn_amber, _sb_btn_amber_hover, Vector2(118.0, 36.0), 13, true)
	_btn_garage_back.name = "GarageBackButton"
	_btn_garage_back.visible = false
	_btn_garage_back.pressed.connect(_on_exit_garage_pressed)
	_chrome_root.add_child(_btn_garage_back)

	_garage_drawer = PanelContainer.new()
	_garage_drawer.name = "GarageDrawer"
	_garage_drawer.visible = false
	_garage_drawer.add_theme_stylebox_override("panel", _sb_drawer)
	_styled_panels.append(_garage_drawer)
	_chrome_root.add_child(_garage_drawer)

	var dv: VBoxContainer = VBoxContainer.new()
	dv.add_theme_constant_override("separation", 6)
	_garage_drawer.add_child(dv)

	_lbl_garage_title = Label.new()
	_lbl_garage_title.text = "GARA BẢO DƯỠNG & TÙY BIẾN"
	GameTheme.style_label(_lbl_garage_title, 13, GameTheme.COL_TEXT_AMBER, true, true)
	dv.add_child(_lbl_garage_title)

	var sep1: ColorRect = ColorRect.new()
	sep1.custom_minimum_size = Vector2(0.0, 2.0)
	sep1.color = GameTheme.COL_AMBER
	dv.add_child(sep1)

	# Section 1: Paint & Custom PNG Livery
	_lbl_gsec_livery = Label.new()
	GameTheme.style_label(_lbl_gsec_livery, 11, GameTheme.COL_TEXT_PRIMARY, false, true)
	dv.add_child(_lbl_gsec_livery)

	var liv_row: HBoxContainer = HBoxContainer.new()
	liv_row.add_theme_constant_override("separation", 5)
	dv.add_child(liv_row)
	for i: int in range(3):
		var lb: Button = _create_text_button("", _sb_btn_steel, _sb_btn_steel_hover, Vector2(68.0, 30.0), 11, false)
		lb.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		lb.pressed.connect(_on_garage_livery_selected.bind(i))
		liv_row.add_child(lb)
		_garage_livery_btns.append(lb)

	_lbl_garage_livery_status = Label.new()
	GameTheme.style_label(_lbl_garage_livery_status, 10, GameTheme.COL_TEXT_MUTED, false, false)
	_lbl_garage_livery_status.clip_text = true
	dv.add_child(_lbl_garage_livery_status)

	# Section 2: Live 3D Coach Inspection
	_lbl_gsec_inspect = Label.new()
	GameTheme.style_label(_lbl_gsec_inspect, 11, GameTheme.COL_TEXT_PRIMARY, false, true)
	dv.add_child(_lbl_gsec_inspect)

	var insp_grid: GridContainer = GridContainer.new()
	insp_grid.columns = 2
	insp_grid.add_theme_constant_override("h_separation", 6)
	insp_grid.add_theme_constant_override("v_separation", 5)
	dv.add_child(insp_grid)

	_btn_g_door = _create_text_button("Cửa Trước", _sb_btn_steel, _sb_btn_steel_hover, Vector2(114.0, 32.0), 11, false)
	_btn_g_door.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_btn_g_door.pressed.connect(_on_garage_toggle_door)
	insp_grid.add_child(_btn_g_door)

	_btn_g_luggage = _create_text_button("6 Cốp Hông", _sb_btn_steel, _sb_btn_steel_hover, Vector2(114.0, 32.0), 11, false)
	_btn_g_luggage.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_btn_g_luggage.pressed.connect(_on_garage_toggle_luggage)
	insp_grid.add_child(_btn_g_luggage)

	_btn_g_lights = _create_text_button("Đèn Chiếu Sáng", _sb_btn_steel, _sb_btn_steel_hover, Vector2(114.0, 32.0), 11, false)
	_btn_g_lights.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_btn_g_lights.pressed.connect(_on_garage_toggle_lights)
	insp_grid.add_child(_btn_g_lights)

	_btn_g_hazard = _create_text_button("Đèn Khẩn Cấp", _sb_btn_steel, _sb_btn_steel_hover, Vector2(114.0, 32.0), 11, false)
	_btn_g_hazard.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_btn_g_hazard.pressed.connect(_on_garage_toggle_hazard)
	insp_grid.add_child(_btn_g_hazard)

	_btn_g_reset_angle = _create_text_button("Góc Chuẩn", _sb_btn_steel, _sb_btn_steel_hover, Vector2(180.0, 28.0), 11, false)
	_btn_g_reset_angle.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_btn_g_reset_angle.pressed.connect(_on_garage_reset_angle)
	dv.add_child(_btn_g_reset_angle)

	# Section 3: Payload & Quick Load
	_lbl_gsec_load = Label.new()
	GameTheme.style_label(_lbl_gsec_load, 11, GameTheme.COL_TEXT_PRIMARY, false, true)
	dv.add_child(_lbl_gsec_load)

	_lbl_garage_mass_status = Label.new()
	GameTheme.style_label(_lbl_garage_mass_status, 11, Color(1.0, 0.86, 0.44, 1.0), false, true)
	dv.add_child(_lbl_garage_mass_status)

	var pax_pair: Array = _add_garage_preset_row(dv, "Hành khách", ["0", "15", "28", "45"], _on_garage_pax_selected)
	_lbl_g_pax = pax_pair[0] as Label
	_garage_pax_btns = pax_pair[1] as Array[Button]

	var lug_pair: Array = _add_garage_preset_row(dv, "Hành lý", ["0 kg", "420", "900"], _on_garage_luggage_selected)
	_lbl_g_lug = lug_pair[0] as Label
	_garage_lug_btns = lug_pair[1] as Array[Button]

	var fuel_pair: Array = _add_garage_preset_row(dv, "Nhiên liệu", ["25%", "50%", "85%", "100%"], _on_garage_fuel_selected)
	_lbl_g_fuel = fuel_pair[0] as Label
	_garage_fuel_btns = fuel_pair[1] as Array[Button]

	var cta_gap: Control = Control.new()
	cta_gap.custom_minimum_size = Vector2(0.0, 4.0)
	cta_gap.mouse_filter = Control.MOUSE_FILTER_IGNORE
	dv.add_child(cta_gap)

	_btn_garage_drive = _create_text_button("Lái Thử Ngay", _sb_btn_free, _sb_btn_free_hover, Vector2(220.0, 40.0), 14, true)
	_btn_garage_drive.name = "GarageDriveNowButton"
	_btn_garage_drive.pressed.connect(_on_garage_drive_now_pressed)
	dv.add_child(_btn_garage_drive)


func _add_garage_preset_row(parent: VBoxContainer, label_txt: String, opts: Array[String], cb: Callable) -> Array:
	var row: HBoxContainer = HBoxContainer.new()
	row.add_theme_constant_override("separation", 4)
	parent.add_child(row)

	var lbl: Label = Label.new()
	lbl.text = label_txt
	lbl.custom_minimum_size = Vector2(68.0, 0.0)
	GameTheme.style_label(lbl, 10, GameTheme.COL_TEXT_MUTED, false, false)
	row.add_child(lbl)

	var btns: Array[Button] = []
	for i: int in range(opts.size()):
		var b: Button = _create_text_button(opts[i], _sb_btn_steel, _sb_btn_steel_hover, Vector2(36.0, 26.0), 10, false)
		b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		b.pressed.connect(cb.bind(i))
		row.add_child(b)
		btns.append(b)
	return [lbl, btns]


# ---------------------------------------------------------------------------
# Interactive Modals: Free Mode Launch Picker, Rename Driver, Coming Soon
# ---------------------------------------------------------------------------
func _build_launch_modal() -> void:
	_launch_modal = _create_modal_backdrop("FreeLaunchDialog")
	var center: CenterContainer = _launch_modal.get_node("Center") as CenterContainer

	_launch_card = PanelContainer.new()
	_launch_card.name = "LaunchCard"
	_launch_card.custom_minimum_size = Vector2(580.0, 320.0)
	_launch_card.add_theme_stylebox_override("panel", _sb_modal)
	_styled_panels.append(_launch_card)
	center.add_child(_launch_card)

	var v: VBoxContainer = VBoxContainer.new()
	v.add_theme_constant_override("separation", 10)
	_launch_card.add_child(v)

	var hdr: HBoxContainer = HBoxContainer.new()
	v.add_child(hdr)
	_lbl_launch_title = Label.new()
	_lbl_launch_title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	GameTheme.style_label(_lbl_launch_title, 16, GameTheme.COL_TEXT_AMBER, true, true)
	hdr.add_child(_lbl_launch_title)
	var btn_x: Button = _create_atlas_icon_button(ICON_SLOT_CLOSE_X, _sb_btn_red, _sb_btn_red_hover, Vector2(30.0, 28.0))
	btn_x.pressed.connect(_close_launch_modal)
	hdr.add_child(btn_x)

	var route_box: PanelContainer = PanelContainer.new()
	route_box.add_theme_stylebox_override("panel", _sb_inset)
	_styled_panels.append(route_box)
	v.add_child(route_box)
	var rv: VBoxContainer = VBoxContainer.new()
	rv.add_theme_constant_override("separation", 2)
	route_box.add_child(rv)
	_lbl_launch_route_k = Label.new()
	GameTheme.style_label(_lbl_launch_route_k, 11, GameTheme.COL_TEXT_MUTED, false, false)
	rv.add_child(_lbl_launch_route_k)
	_lbl_launch_route_v = Label.new()
	GameTheme.style_label(_lbl_launch_route_v, 12, GameTheme.COL_TEXT_PRIMARY, false, true)
	rv.add_child(_lbl_launch_route_v)

	var z_pair: Array = _add_modal_option_row(v, "", 4, _on_launch_zone_selected)
	_lbl_launch_zone = z_pair[0] as Label
	_launch_zone_btns = z_pair[1] as Array[Button]

	var t_pair: Array = _add_modal_option_row(v, "", 3, _on_launch_time_selected)
	_lbl_launch_time = t_pair[0] as Label
	_launch_time_btns = t_pair[1] as Array[Button]

	var w_pair: Array = _add_modal_option_row(v, "", 2, _on_launch_weather_selected)
	_lbl_launch_weather = w_pair[0] as Label
	_launch_weather_btns = w_pair[1] as Array[Button]

	var ftr: HBoxContainer = HBoxContainer.new()
	ftr.add_theme_constant_override("separation", 10)
	v.add_child(ftr)

	_btn_launch_cancel = _create_text_button("Hủy", _sb_btn_steel, _sb_btn_steel_hover, Vector2(110.0, 40.0), 13, false)
	_btn_launch_cancel.pressed.connect(_close_launch_modal)
	ftr.add_child(_btn_launch_cancel)

	_btn_launch_go = _create_text_button("XUẤT BẾN NGAY", _sb_btn_free, _sb_btn_free_hover, Vector2(240.0, 40.0), 15, true)
	_btn_launch_go.name = "LaunchStartDrivingButton"
	_btn_launch_go.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_btn_launch_go.pressed.connect(_on_launch_confirm_pressed)
	ftr.add_child(_btn_launch_go)


func _add_modal_option_row(parent: VBoxContainer, label_txt: String, count: int, cb: Callable) -> Array:
	var row: HBoxContainer = HBoxContainer.new()
	row.add_theme_constant_override("separation", 8)
	parent.add_child(row)

	var lbl: Label = Label.new()
	lbl.text = label_txt
	lbl.custom_minimum_size = Vector2(112.0, 0.0)
	GameTheme.style_label(lbl, 12, GameTheme.COL_TEXT_MUTED, false, true)
	row.add_child(lbl)

	var btns: Array[Button] = []
	for i: int in range(count):
		var b: Button = _create_text_button("", _sb_btn_steel, _sb_btn_steel_hover, Vector2(72.0, 34.0), 12, false)
		b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		b.pressed.connect(cb.bind(i))
		row.add_child(b)
		btns.append(b)
	return [lbl, btns]


func _build_rename_modal() -> void:
	_rename_modal = _create_modal_backdrop("RenameDialog")
	var center: CenterContainer = _rename_modal.get_node("Center") as CenterContainer

	_rename_card = PanelContainer.new()
	_rename_card.custom_minimum_size = Vector2(420.0, 180.0)
	_rename_card.add_theme_stylebox_override("panel", _sb_modal)
	_styled_panels.append(_rename_card)
	center.add_child(_rename_card)

	var v: VBoxContainer = VBoxContainer.new()
	v.add_theme_constant_override("separation", 10)
	_rename_card.add_child(v)

	_lbl_rename_title = Label.new()
	GameTheme.style_label(_lbl_rename_title, 15, GameTheme.COL_TEXT_AMBER, true, true)
	v.add_child(_lbl_rename_title)

	_lbl_rename_hint = Label.new()
	GameTheme.style_label(_lbl_rename_hint, 12, GameTheme.COL_TEXT_MUTED, false, false)
	v.add_child(_lbl_rename_hint)

	_rename_input = LineEdit.new()
	_rename_input.name = "RenameLineEdit"
	_rename_input.max_length = 24
	_rename_input.custom_minimum_size = Vector2(360.0, 36.0)
	_rename_input.add_theme_font_override("font", GameTheme.get_font_body_bold())
	_rename_input.add_theme_font_size_override("font_size", 14)
	_rename_input.add_theme_color_override("font_color", GameTheme.COL_TEXT_PRIMARY)
	_rename_input.add_theme_stylebox_override("normal", _sb_input)
	_rename_input.add_theme_stylebox_override("focus", _sb_input_focus)
	_rename_input.text_submitted.connect(_on_rename_submitted)
	v.add_child(_rename_input)

	var ftr: HBoxContainer = HBoxContainer.new()
	ftr.add_theme_constant_override("separation", 10)
	v.add_child(ftr)

	_btn_rename_cancel = _create_text_button("Hủy", _sb_btn_steel, _sb_btn_steel_hover, Vector2(110.0, 36.0), 13, false)
	_btn_rename_cancel.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_btn_rename_cancel.pressed.connect(_close_rename_modal)
	ftr.add_child(_btn_rename_cancel)

	_btn_rename_save = _create_text_button("Lưu Lại", _sb_btn_amber, _sb_btn_amber_hover, Vector2(140.0, 36.0), 13, true)
	_btn_rename_save.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_btn_rename_save.pressed.connect(_on_rename_save_pressed)
	ftr.add_child(_btn_rename_save)


func _build_soon_modal() -> void:
	_soon_modal = _create_modal_backdrop("ComingSoonDialog")
	var center: CenterContainer = _soon_modal.get_node("Center") as CenterContainer

	_soon_card = PanelContainer.new()
	_soon_card.custom_minimum_size = Vector2(460.0, 190.0)
	_soon_card.add_theme_stylebox_override("panel", _sb_modal)
	_styled_panels.append(_soon_card)
	center.add_child(_soon_card)

	var v: VBoxContainer = VBoxContainer.new()
	v.add_theme_constant_override("separation", 10)
	_soon_card.add_child(v)

	_lbl_soon_title = Label.new()
	GameTheme.style_label(_lbl_soon_title, 15, GameTheme.COL_TEXT_AMBER, true, true)
	v.add_child(_lbl_soon_title)

	var sep: ColorRect = ColorRect.new()
	sep.custom_minimum_size = Vector2(0.0, 2.0)
	sep.color = GameTheme.COL_AMBER
	v.add_child(sep)

	_lbl_soon_body = Label.new()
	_lbl_soon_body.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_lbl_soon_body.custom_minimum_size = Vector2(410.0, 74.0)
	GameTheme.style_label(_lbl_soon_body, 13, GameTheme.COL_TEXT_PRIMARY, false, false)
	v.add_child(_lbl_soon_body)

	_btn_soon_close = _create_text_button("Đóng", _sb_btn_amber, _sb_btn_amber_hover, Vector2(140.0, 36.0), 13, true)
	_btn_soon_close.pressed.connect(_close_soon_modal)
	v.add_child(_btn_soon_close)


func _build_toast() -> void:
	_toast_panel = PanelContainer.new()
	_toast_panel.name = "ToastPanel"
	_toast_panel.visible = false
	_toast_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_toast_panel.add_theme_stylebox_override("panel", _sb_toast)
	_styled_panels.append(_toast_panel)
	add_child(_toast_panel)

	_lbl_toast = Label.new()
	_lbl_toast.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	GameTheme.style_label(_lbl_toast, 12, GameTheme.COL_TEXT_PRIMARY, false, true)
	_toast_panel.add_child(_lbl_toast)


func _mount_shared_settings_modal() -> void:
	_settings_modal = SettingsModal.new()
	_settings_modal.name = "SettingsModal"
	add_child(_settings_modal)
	_settings_modal.set_in_game_mode(false)


func _create_modal_backdrop(modal_name: String) -> Control:
	var wrap: Control = Control.new()
	wrap.name = modal_name
	wrap.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	wrap.mouse_filter = Control.MOUSE_FILTER_STOP
	wrap.visible = false
	add_child(wrap)

	var dim: ColorRect = ColorRect.new()
	dim.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	dim.color = Color(0.03, 0.04, 0.05, 0.68)
	dim.mouse_filter = Control.MOUSE_FILTER_STOP
	wrap.add_child(dim)

	var center: CenterContainer = CenterContainer.new()
	center.name = "Center"
	center.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	wrap.add_child(center)
	return wrap


# ---------------------------------------------------------------------------
# Batched Button & Atlas Icon Helpers
# ---------------------------------------------------------------------------
func _create_atlas_icon_rect(slot_idx: int, min_sz: Vector2) -> TextureRect:
	var tr: TextureRect = TextureRect.new()
	tr.custom_minimum_size = min_sz
	tr.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	tr.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	tr.mouse_filter = Control.MOUSE_FILTER_IGNORE
	if slot_idx >= 0 and slot_idx < _atlas_slices.size():
		tr.texture = _atlas_slices[slot_idx]
	_icon_rects.append(tr)
	return tr


func _create_batched_text_button(
	painter: _BatchChromePainter,
	text: String,
	bg_col: Color,
	hov_col: Color,
	bd_col: Color,
	hov_bd: Color,
	min_sz: Vector2,
	font_sz: int,
	use_display: bool
) -> Button:
	var btn: Button = Button.new()
	btn.text = text
	btn.flat = true
	btn.custom_minimum_size = min_sz
	GameTheme.style_button_fonts(btn, font_sz, use_display, true, GameTheme.COL_TEXT_PRIMARY)
	btn.add_theme_stylebox_override("normal", _sb_empty)
	btn.add_theme_stylebox_override("hover", _sb_empty)
	btn.add_theme_stylebox_override("pressed", _sb_empty)
	btn.add_theme_stylebox_override("focus", _sb_empty)
	_styled_buttons.append(btn)
	if painter != null:
		painter.button_specs.append({
			"btn": btn,
			"bg": bg_col,
			"hover_bg": hov_col,
			"border": bd_col,
			"hover_border": hov_bd,
		})
		btn.mouse_entered.connect(painter.queue_redraw)
		btn.mouse_exited.connect(painter.queue_redraw)
		btn.button_down.connect(painter.queue_redraw)
		btn.button_up.connect(painter.queue_redraw)
	return btn


func _create_batched_icon_button(
	painter: _BatchChromePainter,
	slot_idx: int,
	bg_col: Color,
	hov_col: Color,
	bd_col: Color,
	hov_bd: Color,
	min_sz: Vector2
) -> Button:
	var btn: Button = _create_batched_text_button(painter, "", bg_col, hov_col, bd_col, hov_bd, min_sz, 12, false)
	btn.icon_alignment = HORIZONTAL_ALIGNMENT_CENTER
	btn.expand_icon = true
	if slot_idx >= 0 and slot_idx < _atlas_slices.size():
		btn.icon = _atlas_slices[slot_idx]
	return btn


func _create_atlas_icon_button(
	slot_idx: int,
	sb_norm: StyleBoxFlat,
	sb_hov: StyleBoxFlat,
	min_sz: Vector2
) -> Button:
	var btn: Button = _create_text_button("", sb_norm, sb_hov, min_sz, 12, false)
	btn.icon_alignment = HORIZONTAL_ALIGNMENT_CENTER
	btn.expand_icon = true
	if slot_idx >= 0 and slot_idx < _atlas_slices.size():
		btn.icon = _atlas_slices[slot_idx]
	return btn


func _create_text_button(
	text: String,
	sb_norm: StyleBoxFlat,
	sb_hov: StyleBoxFlat,
	min_sz: Vector2,
	font_sz: int,
	use_display: bool
) -> Button:
	var btn: Button = Button.new()
	btn.text = text
	btn.custom_minimum_size = min_sz
	GameTheme.style_button_fonts(btn, font_sz, use_display, true, GameTheme.COL_TEXT_PRIMARY)
	btn.add_theme_stylebox_override("normal", sb_norm)
	btn.add_theme_stylebox_override("hover", sb_hov)
	btn.add_theme_stylebox_override("pressed", sb_hov)
	_styled_buttons.append(btn)
	return btn


func _set_segmented_highlight(btns: Array[Button], active_idx: int) -> void:
	for i: int in range(btns.size()):
		var active: bool = (i == active_idx)
		btns[i].add_theme_stylebox_override("normal", _sb_btn_amber if active else _sb_btn_steel)
		btns[i].add_theme_stylebox_override("hover", _sb_btn_amber_hover if active else _sb_btn_steel_hover)


func _set_toggle_highlight(btn: Button, is_on: bool) -> void:
	if btn == null:
		return
	btn.add_theme_stylebox_override("normal", _sb_btn_toggle_on if is_on else _sb_btn_steel)
	btn.add_theme_stylebox_override("hover", _sb_btn_amber_hover if is_on else _sb_btn_steel_hover)


# ---------------------------------------------------------------------------
# Mobile Safe-Area Responsive Layout (19.5:9 iPhone Notch & 16:9 Android)
# ---------------------------------------------------------------------------
func _apply_safe_area_layout() -> void:
	var vp_sz: Vector2 = get_viewport_rect().size
	if vp_sz.x <= 1.0 or vp_sz.y <= 1.0:
		vp_sz = Vector2(1280.0, 720.0)
	_last_viewport_size = vp_sz

	_safe_left = 0.0
	_safe_right = 0.0
	_safe_top = 0.0
	_safe_bottom = 0.0
	if OS.has_feature("mobile") and DisplayServer.get_name() != "headless":
		var win_sz: Vector2i = DisplayServer.window_get_size()
		var safe: Rect2i = DisplayServer.get_display_safe_area()
		if win_sz.x > 0 and win_sz.y > 0 and safe.size.x > 0 and safe.size.y > 0:
			var sx: float = vp_sz.x / float(win_sz.x)
			var sy: float = vp_sz.y / float(win_sz.y)
			_safe_left = clampf(float(safe.position.x) * sx, 0.0, 64.0)
			_safe_top = clampf(float(safe.position.y) * sy, 0.0, 32.0)
			_safe_right = clampf(float(maxi(win_sz.x - (safe.position.x + safe.size.x), 0)) * sx, 0.0, 64.0)
			_safe_bottom = clampf(float(maxi(win_sz.y - (safe.position.y + safe.size.y), 0)) * sy, 0.0, 32.0)

	var top_bar_h: float = 50.0
	if _top_bar != null:
		_top_bar.position = Vector2(0.0, _safe_top)
		_top_bar.size = Vector2(maxf(vp_sz.x, 320.0), top_bar_h)
	if _top_bar_margin != null:
		_top_bar_margin.add_theme_constant_override("margin_left", 12 + int(round(_safe_left)))
		_top_bar_margin.add_theme_constant_override("margin_right", 12 + int(round(_safe_right)))

	if _left_sidebar != null:
		_left_sidebar.position = Vector2(_safe_left + 14.0, _safe_top + top_bar_h + 12.0)
		_left_sidebar.size = Vector2(204.0, 386.0)

	if _vehicle_card != null:
		var card_w: float = 252.0
		var card_h: float = 92.0
		_vehicle_card.position = Vector2(vp_sz.x - _safe_right - card_w - 16.0, vp_sz.y - _safe_bottom - card_h - 14.0)
		_vehicle_card.size = Vector2(card_w, card_h)

	if _top_bar_painter != null:
		_top_bar_painter.call_deferred("queue_redraw")
	if _sidebar_painter != null:
		_sidebar_painter.call_deferred("queue_redraw")
	if _vcard_painter != null:
		_vcard_painter.call_deferred("queue_redraw")

	if _drag_hint_panel != null:
		var hint_w: float = 270.0
		var hint_h: float = 26.0
		var center_x: float = vp_sz.x * (0.40 if _in_garage_mode else 0.56)
		_drag_hint_panel.position = Vector2(center_x - hint_w * 0.5, vp_sz.y - _safe_bottom - hint_h - 12.0)
		_drag_hint_panel.size = Vector2(hint_w, hint_h)

	if _btn_garage_back != null:
		_btn_garage_back.position = Vector2(_safe_left + 14.0, _safe_top + top_bar_h + 12.0)
		_btn_garage_back.size = Vector2(118.0, 36.0)

	if _garage_drawer != null:
		var drawer_w: float = 276.0
		var drawer_top: float = _safe_top + top_bar_h + 10.0
		_garage_drawer.position = Vector2(vp_sz.x - _safe_right - drawer_w - 14.0, drawer_top)
		_garage_drawer.size = Vector2(drawer_w, 0.0)

	if _toast_panel != null:
		var tw: float = 360.0
		_toast_panel.position = Vector2((vp_sz.x - tw) * 0.5, vp_sz.y - _safe_bottom - 58.0)
		_toast_panel.size = Vector2(tw, 36.0)

	_update_camera_framing()
	_apply_backdrop_parallax()


# ---------------------------------------------------------------------------
# Signals & Live Profile / Localization Sync
# ---------------------------------------------------------------------------
func _connect_signals() -> void:
	if _signals_connected or EventBus == null:
		return
	if not EventBus.settings_changed.is_connected(_on_global_settings_changed):
		EventBus.settings_changed.connect(_on_global_settings_changed)
	if not EventBus.language_changed.is_connected(_on_language_changed):
		EventBus.language_changed.connect(_on_language_changed)
	if not EventBus.player_profile_updated.is_connected(_on_player_profile_updated):
		EventBus.player_profile_updated.connect(_on_player_profile_updated)
	_signals_connected = true


func _disconnect_signals() -> void:
	if not _signals_connected or EventBus == null:
		return
	if EventBus.settings_changed.is_connected(_on_global_settings_changed):
		EventBus.settings_changed.disconnect(_on_global_settings_changed)
	if EventBus.language_changed.is_connected(_on_language_changed):
		EventBus.language_changed.disconnect(_on_language_changed)
	if EventBus.player_profile_updated.is_connected(_on_player_profile_updated):
		EventBus.player_profile_updated.disconnect(_on_player_profile_updated)
	_signals_connected = false


func _on_global_settings_changed() -> void:
	_apply_viewport_quality()
	if ProfileState != null:
		_apply_livery_to_showcase(ProfileState.active_livery_path)
	_refresh_profile_ui()
	_refresh_garage_ui()


func _on_language_changed(_lang_code: String) -> void:
	_apply_localized_texts()
	_refresh_profile_ui()
	_refresh_garage_ui()


func _on_player_profile_updated() -> void:
	_refresh_profile_ui()


func _loc(key: String) -> String:
	return Localization.t(key) if Localization != null else key


func _loc_f(key: String, args: Array) -> String:
	return Localization.tf(key, args) if Localization != null else key


func _apply_localized_texts() -> void:
	var lang: String = Localization.get_language() if Localization != null else "vi"
	if _btn_lang != null:
		_btn_lang.text = "VI" if lang == "vi" else "EN"

	if _lbl_sec_play != null:
		_lbl_sec_play.text = _loc("menu_play")
	if _btn_free_mode != null:
		_btn_free_mode.text = _loc("menu_free_mode")
	if _btn_career_mode != null:
		_btn_career_mode.text = _loc("menu_career_mode")
	if _btn_tour_mode != null:
		_btn_tour_mode.text = _loc("menu_tour_mode")
	if _btn_multi_mode != null:
		_btn_multi_mode.text = _loc("menu_multiplayer_mode")
	if _lbl_sec_mgmt != null:
		_lbl_sec_mgmt.text = _loc("menu_management")
	if _btn_garage != null:
		_btn_garage.text = _loc("menu_garage")
	if _btn_shop != null:
		_btn_shop.text = _loc("menu_shop")
	if _btn_driver != null:
		_btn_driver.text = _loc("menu_driver")
	for b_lbl: Label in _soon_badges:
		if b_lbl != null:
			b_lbl.text = _loc("menu_coming_soon")

	if _lbl_health_val != null:
		_lbl_health_val.text = "%s %s" % [_loc("menu_bus_health"), _loc("menu_bus_good")]
	if _lbl_drag_hint != null:
		_lbl_drag_hint.text = _loc("menu_drag_rotate_hint")

	# Garage Drawer labels
	if _btn_garage_back != null:
		_btn_garage_back.text = "< " + _loc("menu_back")
	if _lbl_garage_title != null:
		_lbl_garage_title.text = _loc("garage_title")
	if _lbl_gsec_livery != null:
		_lbl_gsec_livery.text = _loc("garage_section_livery")
	if _lbl_gsec_inspect != null:
		_lbl_gsec_inspect.text = _loc("garage_section_inspect")
	if _lbl_gsec_load != null:
		_lbl_gsec_load.text = _loc("garage_section_load")
	if _garage_livery_btns.size() == 3:
		_garage_livery_btns[0].text = _loc("garage_livery_default")
		_garage_livery_btns[1].text = _loc("garage_livery_template")
		_garage_livery_btns[2].text = _loc("garage_livery_user")
	if _btn_g_door != null:
		_btn_g_door.text = _loc("garage_btn_door")
	if _btn_g_luggage != null:
		_btn_g_luggage.text = _loc("garage_btn_luggage")
	if _btn_g_lights != null:
		_btn_g_lights.text = _loc("garage_btn_lights")
	if _btn_g_hazard != null:
		_btn_g_hazard.text = _loc("garage_btn_hazard")
	if _btn_g_reset_angle != null:
		_btn_g_reset_angle.text = _loc("garage_btn_reset_angle")
	if _lbl_g_pax != null:
		_lbl_g_pax.text = _loc("set_passengers")
	if _lbl_g_lug != null:
		_lbl_g_lug.text = _loc("set_luggage")
	if _lbl_g_fuel != null:
		_lbl_g_fuel.text = _loc("set_fuel")
	if _btn_garage_drive != null:
		_btn_garage_drive.text = _loc("garage_drive_now")

	# Free Launch Dialog
	if _lbl_launch_title != null:
		_lbl_launch_title.text = _loc("launch_title")
	if _lbl_launch_route_k != null:
		_lbl_launch_route_k.text = _loc("launch_route_label")
	if _lbl_launch_route_v != null:
		_lbl_launch_route_v.text = _loc("launch_route_val")
	if _lbl_launch_zone != null:
		_lbl_launch_zone.text = _loc("launch_zone_label")
	if _lbl_launch_time != null:
		_lbl_launch_time.text = _loc("launch_time_label")
	if _lbl_launch_weather != null:
		_lbl_launch_weather.text = _loc("launch_weather_label")
	if _launch_zone_btns.size() == 4:
		_launch_zone_btns[0].text = _loc("zone_yard")
		_launch_zone_btns[1].text = _loc("zone_bumps")
		_launch_zone_btns[2].text = _loc("zone_mountain")
		_launch_zone_btns[3].text = _loc("zone_highway")
	if _launch_time_btns.size() == 3:
		_launch_time_btns[0].text = _loc("time_day")
		_launch_time_btns[1].text = _loc("time_sunset")
		_launch_time_btns[2].text = _loc("time_night")
	if _launch_weather_btns.size() == 2:
		_launch_weather_btns[0].text = _loc("weather_dry")
		_launch_weather_btns[1].text = _loc("weather_wet")
	if _btn_launch_cancel != null:
		_btn_launch_cancel.text = _loc("menu_cancel")
	if _btn_launch_go != null:
		_btn_launch_go.text = _loc("launch_go_btn")

	# Rename & Coming Soon Dialogs
	if _lbl_rename_title != null:
		_lbl_rename_title.text = _loc("menu_edit_name_title")
	if _lbl_rename_hint != null:
		_lbl_rename_hint.text = _loc("menu_edit_name_hint")
	if _btn_rename_cancel != null:
		_btn_rename_cancel.text = _loc("menu_cancel")
	if _btn_rename_save != null:
		_btn_rename_save.text = _loc("menu_save")
	if _lbl_soon_title != null:
		_lbl_soon_title.text = _loc("menu_coming_soon_title")
	if _lbl_soon_body != null:
		_lbl_soon_body.text = _loc(_active_soon_key)
	if _btn_soon_close != null:
		_btn_soon_close.text = _loc("menu_close")


func _refresh_profile_ui() -> void:
	var pname: String = ProfileState.player_name if ProfileState != null else ProfileState.DEFAULT_PLAYER_NAME
	var vnd: int = ProfileState.balance_vnd if ProfileState != null else ProfileState.DEFAULT_BALANCE_VND
	if _lbl_player_name != null:
		_lbl_player_name.text = pname
	if _lbl_balance != null:
		_lbl_balance.text = Localization.format_vnd(vnd, true)

	var stats: Dictionary = _compute_live_mass_stats()
	var load_line: String = _loc_f("menu_bus_load_fmt", [
		int(stats["pax"]),
		float(stats["total_tons"]),
		float(stats["fuel_l"]),
	])
	if _lbl_bus_load != null:
		_lbl_bus_load.text = load_line
	if _lbl_garage_mass_status != null:
		_lbl_garage_mass_status.text = load_line


func _compute_live_mass_stats() -> Dictionary:
	var curb_kg: float = 12800.0
	var fuel_cap_l: float = 380.0
	if DataCatalog != null:
		var bus_d: Dictionary = DataCatalog.get_default_bus()
		var ml: Variant = bus_d.get("mass_and_load", null)
		if ml is Dictionary:
			curb_kg = float((ml as Dictionary).get("curb_mass_kg", curb_kg))
			fuel_cap_l = float((ml as Dictionary).get("fuel_capacity_l", fuel_cap_l))

	var pax: int = ProfileState.passenger_count if ProfileState != null else 28
	var lug_kg: float = ProfileState.luggage_mass_kg if ProfileState != null else 420.0
	var fuel_r: float = ProfileState.fuel_fill_ratio if ProfileState != null else 0.85
	var fuel_l: float = fuel_cap_l * fuel_r
	var total_kg: float = curb_kg + float(pax) * GameConstants.PASSENGER_AVG_MASS_KG + lug_kg + fuel_l * GameConstants.DIESEL_DENSITY_KG_PER_L
	return {
		"pax": pax,
		"lug_kg": lug_kg,
		"fuel_l": fuel_l,
		"total_kg": total_kg,
		"total_tons": total_kg * 0.001,
	}


func _refresh_garage_ui() -> void:
	var active_liv: String = ProfileState.active_livery_path if ProfileState != null else GameConstants.DEFAULT_LIVERY_PATH
	var liv_idx: int = 0
	if active_liv == GameConstants.TEMPLATE_LIVERY_PATH:
		liv_idx = 1
	elif active_liv.begins_with(GameConstants.LIVERY_USER_DIR + "/"):
		liv_idx = 2
	_set_segmented_highlight(_garage_livery_btns, liv_idx)

	if _lbl_garage_livery_status != null:
		if liv_idx == 0:
			_lbl_garage_livery_status.text = _loc("hud_livery_default_lbl")
		elif liv_idx == 1:
			_lbl_garage_livery_status.text = _loc("hud_livery_tpl_lbl")
		else:
			_lbl_garage_livery_status.text = _loc_f("hud_livery_custom_fmt", [active_liv.get_file()])

	_set_toggle_highlight(_btn_g_door, _door_front_open)
	_set_toggle_highlight(_btn_g_luggage, _luggage_open)
	_set_toggle_highlight(_btn_g_lights, _lights_on)
	_set_toggle_highlight(_btn_g_hazard, _hazard_on)

	if ProfileState != null:
		_set_segmented_highlight(_garage_pax_btns, PASSENGER_PRESETS.find(ProfileState.passenger_count))
		_set_segmented_highlight(_garage_lug_btns, _nearest_float_idx(LUGGAGE_PRESETS, ProfileState.luggage_mass_kg))
		_set_segmented_highlight(_garage_fuel_btns, _nearest_float_idx(FUEL_PRESETS, ProfileState.fuel_fill_ratio))


func _nearest_float_idx(arr: Array[float], val: float) -> int:
	var best_i: int = 0
	var best_d: float = 999999.0
	for i: int in range(arr.size()):
		var d: float = absf(arr[i] - val)
		if d < best_d:
			best_d = d
			best_i = i
	return best_i


# ---------------------------------------------------------------------------
# User Actions: TopBar, Sidebar, Garage Mode, Modals & Scene Launch
# ---------------------------------------------------------------------------
func _on_toggle_language_pressed() -> void:
	GameTheme.emit_ui_sfx("ui_toggle")
	if Localization != null:
		var next_lang: String = Localization.LANG_EN if Localization.get_language() == Localization.LANG_VI else Localization.LANG_VI
		Localization.set_language(next_lang, true)


func _on_open_settings_pressed() -> void:
	GameTheme.emit_ui_sfx("ui_click")
	_cancel_active_drag()
	if _settings_modal != null and is_instance_valid(_settings_modal):
		_settings_modal.set_in_game_mode(false)
		_settings_modal.open_modal()


func _on_quit_pressed() -> void:
	GameTheme.emit_ui_sfx("ui_back")
	if OS.has_feature("ios") or OS.get_name() == "iOS":
		var msg: String = "Vuốt từ cạnh dưới lên để thoát ứng dụng trên iOS" if (Localization == null or Localization.get_language() == "vi") else "Swipe up from bottom edge to close on iOS"
		_show_toast(msg, 2.4)
		return
	if is_inside_tree() and get_tree() != null:
		get_tree().quit()


func _on_enter_garage_pressed() -> void:
	GameTheme.emit_ui_sfx("ui_confirm")
	_set_garage_mode(true)


func _on_exit_garage_pressed() -> void:
	GameTheme.emit_ui_sfx("ui_back")
	_set_garage_mode(false)


func _set_garage_mode(enabled: bool) -> void:
	_in_garage_mode = enabled
	if _left_sidebar != null:
		_left_sidebar.visible = not enabled
	if _vehicle_card != null:
		_vehicle_card.visible = not enabled
	if _btn_garage_back != null:
		_btn_garage_back.visible = enabled
	if _garage_drawer != null:
		_garage_drawer.visible = enabled
	_apply_safe_area_layout()
	_refresh_garage_ui()


func _on_garage_livery_selected(idx: int) -> void:
	GameTheme.emit_ui_sfx("ui_toggle")
	var target_path: String = GameConstants.DEFAULT_LIVERY_PATH
	if idx == 1:
		target_path = GameConstants.TEMPLATE_LIVERY_PATH
	elif idx == 2:
		var user_pngs: Array[String] = _list_user_liveries()
		if user_pngs.is_empty():
			_show_toast(_loc("hud_livery_none"), 2.4)
			return
		_user_livery_cursor = _user_livery_cursor % user_pngs.size()
		target_path = user_pngs[_user_livery_cursor]
		_user_livery_cursor = (_user_livery_cursor + 1) % user_pngs.size()

	if _apply_livery_to_showcase(target_path):
		if ProfileState != null:
			ProfileState.active_livery_path = target_path
			ProfileState.save_profile()
		if EventBus != null:
			EventBus.bus_livery_changed.emit(target_path)
		_refresh_garage_ui()
	else:
		_show_toast(_loc("hud_livery_none"), 2.2)


func _on_garage_toggle_door() -> void:
	GameTheme.emit_ui_sfx("ui_toggle")
	_door_front_open = not _door_front_open
	if _door_front_open and _turntable_yaw_deg < 8.0 and _turntable_yaw_deg > -140.0:
		_target_snap_yaw_deg = CURBSIDE_DOOR_YAW_DEG
		_snapping_yaw = true
		_user_has_dragged = true
	_refresh_garage_ui()


func _on_garage_toggle_luggage() -> void:
	GameTheme.emit_ui_sfx("ui_toggle")
	_luggage_open = not _luggage_open
	for i: int in range(6):
		_luggage_delay[i] = float(i % 3) * LUGGAGE_BAY_STAGGER_SEC
	_refresh_garage_ui()


func _on_garage_toggle_lights() -> void:
	GameTheme.emit_ui_sfx("ui_toggle")
	_lights_on = not _lights_on
	_update_lights_dirty(false)
	_refresh_garage_ui()


func _on_garage_toggle_hazard() -> void:
	GameTheme.emit_ui_sfx("ui_toggle")
	_hazard_on = not _hazard_on
	_hazard_timer = 0.0
	_hazard_blink_state = _hazard_on
	_update_lights_dirty(false)
	_refresh_garage_ui()


func _on_garage_reset_angle() -> void:
	GameTheme.emit_ui_sfx("ui_click")
	_target_snap_yaw_deg = HERO_YAW_DEG
	_snapping_yaw = true
	_turntable_angular_vel = 0.0


func _on_garage_pax_selected(idx: int) -> void:
	GameTheme.emit_ui_sfx("ui_click")
	if ProfileState != null and idx >= 0 and idx < PASSENGER_PRESETS.size():
		ProfileState.passenger_count = PASSENGER_PRESETS[idx]
		ProfileState.save_profile()
		if EventBus != null:
			EventBus.settings_changed.emit()


func _on_garage_luggage_selected(idx: int) -> void:
	GameTheme.emit_ui_sfx("ui_click")
	if ProfileState != null and idx >= 0 and idx < LUGGAGE_PRESETS.size():
		ProfileState.luggage_mass_kg = LUGGAGE_PRESETS[idx]
		ProfileState.save_profile()
		if EventBus != null:
			EventBus.settings_changed.emit()


func _on_garage_fuel_selected(idx: int) -> void:
	GameTheme.emit_ui_sfx("ui_click")
	if ProfileState != null and idx >= 0 and idx < FUEL_PRESETS.size():
		ProfileState.fuel_fill_ratio = FUEL_PRESETS[idx]
		ProfileState.save_profile()
		if EventBus != null:
			EventBus.settings_changed.emit()


func _on_garage_drive_now_pressed() -> void:
	GameTheme.emit_ui_sfx("ui_confirm")
	_sync_departure_defaults_from_profile()
	_launch_driving_scene()


# --- Free Mode Launch Picker Dialog ---
func _sync_departure_defaults_from_profile() -> void:
	if ProfileState == null:
		return
	var z_idx: int = ZONE_IDS.find(ProfileState.departure_zone_id)
	_sel_zone_idx = z_idx if z_idx >= 0 else 0
	_sel_time_idx = clampi(ProfileState.departure_time_preset, GameConstants.TimePreset.DAY, GameConstants.TimePreset.NIGHT)
	_sel_wet = ProfileState.departure_weather_wet


func _open_launch_modal() -> void:
	GameTheme.emit_ui_sfx("ui_click")
	_cancel_active_drag()
	_sync_departure_defaults_from_profile()
	_refresh_launch_modal_selection()
	if _launch_modal != null:
		_launch_modal.visible = true


func _close_launch_modal() -> void:
	GameTheme.emit_ui_sfx("ui_back")
	if _launch_modal != null:
		_launch_modal.visible = false


func _on_launch_zone_selected(idx: int) -> void:
	GameTheme.emit_ui_sfx("ui_click")
	_sel_zone_idx = clampi(idx, 0, ZONE_IDS.size() - 1)
	_refresh_launch_modal_selection()


func _on_launch_time_selected(idx: int) -> void:
	GameTheme.emit_ui_sfx("ui_click")
	_sel_time_idx = clampi(idx, GameConstants.TimePreset.DAY, GameConstants.TimePreset.NIGHT)
	_refresh_launch_modal_selection()


func _on_launch_weather_selected(idx: int) -> void:
	GameTheme.emit_ui_sfx("ui_click")
	_sel_wet = (idx == 1)
	_refresh_launch_modal_selection()


func _refresh_launch_modal_selection() -> void:
	_set_segmented_highlight(_launch_zone_btns, _sel_zone_idx)
	_set_segmented_highlight(_launch_time_btns, _sel_time_idx)
	_set_segmented_highlight(_launch_weather_btns, 1 if _sel_wet else 0)


func _on_launch_confirm_pressed() -> void:
	GameTheme.emit_ui_sfx("ui_confirm")
	_launch_driving_scene()


func _launch_driving_scene() -> void:
	if _launching_scene:
		return
	_launching_scene = true

	var zone_id: String = ZONE_IDS[clampi(_sel_zone_idx, 0, ZONE_IDS.size() - 1)]
	var launch_cfg: Dictionary = {
		"zone_id": zone_id,
		"time_preset": _sel_time_idx,
		"wet": _sel_wet,
	}
	if ProfileState != null:
		ProfileState.departure_zone_id = zone_id
		ProfileState.departure_time_preset = _sel_time_idx
		ProfileState.departure_weather_wet = _sel_wet
		ProfileState.pending_launch_config = launch_cfg
		ProfileState.save_profile()
	if EventBus != null:
		EventBus.request_start_driving.emit(launch_cfg)

	var tree: SceneTree = get_tree()
	if tree == null:
		_launching_scene = false
		return

	BootSplash.launch_scene_transition(tree, MAIN_SCENE_PATH, "boot_open_map")


# --- Rename Driver Dialog ---
func _open_rename_modal() -> void:
	GameTheme.emit_ui_sfx("ui_click")
	_cancel_active_drag()
	if _rename_input != null and ProfileState != null:
		_rename_input.text = ProfileState.player_name
		_rename_input.caret_column = _rename_input.text.length()
	if _rename_modal != null:
		_rename_modal.visible = true
	if _rename_input != null:
		_rename_input.grab_focus()


func _close_rename_modal() -> void:
	GameTheme.emit_ui_sfx("ui_back")
	if _rename_modal != null:
		_rename_modal.visible = false


func _on_rename_submitted(_new_text: String) -> void:
	_on_rename_save_pressed()


func _on_rename_save_pressed() -> void:
	GameTheme.emit_ui_sfx("ui_confirm")
	if ProfileState != null and _rename_input != null:
		var clean: String = _rename_input.text.strip_edges()
		if clean.is_empty():
			clean = ProfileState.DEFAULT_PLAYER_NAME
		elif clean.length() > 24:
			clean = clean.substr(0, 24)
		ProfileState.player_name = clean
		ProfileState.save_profile()
		if EventBus != null:
			EventBus.player_profile_updated.emit()
	_refresh_profile_ui()
	if _rename_modal != null:
		_rename_modal.visible = false


# --- Coming Soon Roadmap Dialog ---
func _open_soon_modal(desc_key: String) -> void:
	GameTheme.emit_ui_sfx("ui_click")
	_cancel_active_drag()
	_active_soon_key = desc_key
	if _lbl_soon_title != null:
		_lbl_soon_title.text = _loc("menu_coming_soon_title")
	if _lbl_soon_body != null:
		_lbl_soon_body.text = _loc(desc_key)
	if _soon_modal != null:
		_soon_modal.visible = true


func _close_soon_modal() -> void:
	GameTheme.emit_ui_sfx("ui_back")
	if _soon_modal != null:
		_soon_modal.visible = false


func _show_toast(msg: String, duration_sec: float = 2.0) -> void:
	if _lbl_toast != null:
		_lbl_toast.text = msg
	if _toast_panel != null:
		_toast_panel.visible = true
	_toast_timer = maxf(duration_sec, 0.5)
