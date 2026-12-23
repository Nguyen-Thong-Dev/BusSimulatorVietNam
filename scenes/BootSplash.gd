class_name BootSplash
extends Control

# Commercial Banana-3 Key-Art Boot Loader, 57-Shader Pre-Warmer & Reusable Scene Transition (v0.1.16)
# - Strictly 100% pure 2D Control (0 Node3D, 0 SubViewports, 0 emojis at all times)
# - Stage 0 (0%): Presents Frame 1 immediately (< 50 ms) to dismiss native Godot splash
#   and yield to iOS CADisplayLink / UIKit run loop (#105921).
# - Stage 1 (4%): On normal boot, checks ProfileState.was_shader_cache_cold_on_boot(), builds the
#   57-entry SceneForwardMobileShaderRD catalog (2 custom spatial .gdshader + 55 StandardMaterial3D
#   MaterialKey specs -> 0 cold misses in Main.tscn), and queues MainMenu.tscn + core 3D/world/audio
#   assets. In transition mode, skips shader warmup and streams target_scene_path smoothly.
# - Stage 2 (6% -> 52%): Warm-vs-Cold 2-frame shader warmup (batch_size 20 warm/headless, 4 cold).
# - Stage 3 (54% -> 94% on boot; 0% -> 96% on transition): 6-lane concurrent ResourceLoader pipeline.
# - Stage 4 -> 5 (97% -> 100%): Warm in-memory handover attaching target scene cleanly with
#   tree.current_scene guard (BUG-V019-P2-01), full resource release & 0 leaked orphans.

const BOOT_SPLASH_SCENE_PATH: String = "res://scenes/BootSplash.tscn"
const MAIN_MENU_SCENE_PATH: String = "res://scenes/MainMenu.tscn"
const MAIN_SCENE_PATH: String = "res://scenes/Main.tscn"
const SHADER_ROAD_ASPHALT_PATH: String = "res://shaders/vn_road_asphalt.gdshader"
const SHADER_TERRAIN_SPLAT_PATH: String = "res://shaders/vn_terrain_splat.gdshader"
const MAX_THREAD_WAIT_MSEC: int = 15000
const WARM_OR_HEADLESS_SHADER_BATCH_SIZE: int = 20
const COLD_SHADER_BATCH_SIZE: int = 4
const MAX_CONCURRENT_THREAD_LOADS: int = 6

const SLIDE_HOLD_SEC: float = 2.6
const SLIDE_FADE_SEC: float = 0.55
const KEN_BURNS_MIN_SCALE: float = 1.00
const KEN_BURNS_MAX_SCALE: float = 1.06
const BOTTOM_STRIP_HEIGHT: float = 172.0

const SLIDE_SPECS: Array[Dictionary] = [
	{
		"path": "res://assets/textures/loading/loading_01_da_lat.jpg",
		"caption_key": "loading_scene_1",
		"fallback": "Đèo Bảo Lộc - Lâm Đồng (Bình Minh)",
	},
	{
		"path": "res://assets/textures/loading/loading_02_mien_tay_sunset.jpg",
		"caption_key": "loading_scene_2",
		"fallback": "Cầu Dây Văng Miền Tây (Hoàng Hôn)",
	},
	{
		"path": "res://assets/textures/loading/loading_03_highway_night.jpg",
		"caption_key": "loading_scene_3",
		"fallback": "Cao Tốc Đêm & Trạm Thu Phí BOT",
	},
]

static var _next_slide_seed: int = -1
static var _next_tip_seed: int = -1

var _transition_mode: bool = false
var _target_scene_path: String = ""
var _transition_status_key: String = "boot_open_map"
var _min_display_sec: float = 0.0
var _transition_elapsed: float = 0.0

var _stage: int = 0
var _progress: float = 0.0
var _warmed_shader_count: int = 0
var _preloaded_asset_count: int = 0
var _is_cold_shader_cache: bool = true

var _dummy_tex: ImageTexture = null
var _shader_catalog: Array[Material] = []
var _warm_materials: Array[Material] = []
var _warm_meshes: Array[ArrayMesh] = []
var _warm_multimeshes: Array[MultiMesh] = []
var _shader_idx: int = 0
var _shader_subphase: int = 0

var _asset_queue: Array[String] = []
var _preloaded_resources: Array[Resource] = []
var _next_request_idx: int = 0
var _completed_assets: int = 0
var _active_loads: Array[Dictionary] = []
var _loaded_scene: PackedScene = null

# Slideshow & Ken Burns state
var _slide_textures: Dictionary = {}
var _emblem_tex: Texture2D = null
var _top_grad_tex: GradientTexture2D = null
var _bottom_grad_tex: GradientTexture2D = null
var _progress_grad_tex: GradientTexture2D = null
var _slide_index: int = 0
var _slide_timer: float = 0.0
var _is_fading: bool = false
var _fade_elapsed: float = 0.0
var _active_slide_elapsed: float = 0.0
var _outgoing_slide_elapsed: float = 0.0
var _front_is_a: bool = true
var _tip_index: int = 0

# Dynamic StyleBoxes (cleared cleanly on _exit_tree)
var _strip_style: StyleBoxFlat = null
var _pill_style: StyleBoxFlat = null
var _tip_style: StyleBoxFlat = null
var _track_style: StyleBoxFlat = null

# UI node references
var _slide_clip: Control = null
var _slide_a: TextureRect = null
var _slide_b: TextureRect = null
var _top_vignette: TextureRect = null
var _bottom_fade: TextureRect = null
var _emblem_logo: TextureRect = null
var _bottom_strip: PanelContainer = null
var _strip_margin: MarginContainer = null
var _location_pill: PanelContainer = null
var _location_label: Label = null
var _slide_dots: Array[ColorRect] = []
var _subtitle_label: Label = null
var _tip_panel: PanelContainer = null
var _tip_prefix_label: Label = null
var _tip_body_label: Label = null
var _status_label: Label = null
var _pct_label: Label = null
var _progress_track: PanelContainer = null
var _progress_fill: TextureRect = null


static func launch_scene_transition(
	tree: SceneTree,
	target_scene_path: String,
	status_key: String = "boot_open_map",
	min_display_sec: float = 0.9
) -> void:
	if tree == null or tree.root == null:
		return
	tree.paused = false

	var clean_target: String = target_scene_path.strip_edges()
	if clean_target.is_empty():
		clean_target = MAIN_MENU_SCENE_PATH

	var splash_ps: PackedScene = ResourceLoader.load(BOOT_SPLASH_SCENE_PATH, "PackedScene") as PackedScene
	if splash_ps == null:
		tree.change_scene_to_file(clean_target)
		return

	var splash_inst: BootSplash = splash_ps.instantiate() as BootSplash
	if splash_inst == null:
		tree.change_scene_to_file(clean_target)
		return

	splash_inst.configure_transition(clean_target, status_key, min_display_sec)

	var old_scene: Node = tree.current_scene
	if old_scene != null and is_instance_valid(old_scene):
		var old_parent: Node = old_scene.get_parent()
		if old_parent != null:
			old_parent.remove_child(old_scene)
		old_scene.queue_free()

	tree.root.add_child(splash_inst)
	tree.current_scene = splash_inst


func configure_transition(
	target_scene_path: String,
	status_key: String = "boot_open_map",
	min_display_sec: float = 0.9
) -> void:
	_transition_mode = true
	var clean_target: String = target_scene_path.strip_edges()
	_target_scene_path = clean_target if not clean_target.is_empty() else MAIN_MENU_SCENE_PATH
	var clean_key: String = status_key.strip_edges()
	_transition_status_key = clean_key if not clean_key.is_empty() else "boot_open_map"
	_min_display_sec = maxf(min_display_sec, 0.0)


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_ensure_ui()
	_init_slideshow_and_tips()
	_apply_safe_area_layout()

	var vp: Viewport = get_viewport()
	if vp != null and not vp.size_changed.is_connected(_on_viewport_size_changed):
		vp.size_changed.connect(_on_viewport_size_changed)
	if not resized.is_connected(_on_viewport_size_changed):
		resized.connect(_on_viewport_size_changed)

	_stage = 0
	_transition_elapsed = 0.0
	_warmed_shader_count = 0
	_preloaded_asset_count = 0
	_is_cold_shader_cache = true
	_shader_idx = 0
	_shader_subphase = 0
	_next_request_idx = 0
	_completed_assets = 0
	_active_loads.clear()
	_loaded_scene = null

	if not _transition_mode:
		_target_scene_path = _resolve_default_boot_target()
		_set_boot_status(_tr("boot_init", "Đang khởi tạo hệ thống..."), 0.0)
	else:
		_set_boot_status(_tr(_transition_status_key, "Đang mở tuyến đường lái xe..."), 0.0)
	set_process(true)


func _exit_tree() -> void:
	set_process(false)
	var vp: Viewport = get_viewport()
	if vp != null and vp.size_changed.is_connected(_on_viewport_size_changed):
		vp.size_changed.disconnect(_on_viewport_size_changed)
	if resized.is_connected(_on_viewport_size_changed):
		resized.disconnect(_on_viewport_size_changed)

	_release_preload_caches()
	_release_ui_resources()


func get_boot_stage() -> int:
	return _stage


func get_load_progress() -> float:
	return _progress


func get_warmed_shader_count() -> int:
	return _warmed_shader_count


func get_preloaded_asset_count() -> int:
	return _preloaded_asset_count


func _process(delta: float) -> void:
	var dt: float = clampf(delta, 0.0, 0.1)
	_update_slideshow(dt)
	if _transition_mode and _stage >= 1:
		_transition_elapsed += dt

	match _stage:
		0:
			# Frame 1 has entered the tree and queued its pure-2D draw pass;
			# yield this frame to CADisplayLink/UIKit before touching shaders/assets.
			_stage = 1
			return
		1:
			_warm_remaining_slide_textures()
			_shader_idx = 0
			_shader_subphase = 0
			_warmed_shader_count = 0
			_next_request_idx = 0
			_completed_assets = 0
			_preloaded_asset_count = 0
			_active_loads.clear()

			if _transition_mode:
				_build_transition_asset_queue()
				_set_boot_status(_tr(_transition_status_key, "Đang mở tuyến đường lái xe..."), 0.06)
				_stage = 3
				return

			_set_boot_status(_tr("boot_shader_check", "Đang kiểm tra bộ nhớ đệm đồ họa..."), 0.04)
			_is_cold_shader_cache = true
			var prof_state: Node = _get_profile_state()
			if prof_state != null:
				if prof_state.has_method("was_shader_cache_cold_on_boot"):
					_is_cold_shader_cache = bool(prof_state.call("was_shader_cache_cold_on_boot"))
				elif prof_state.has_method("ensure_shader_cache_version_currency"):
					_is_cold_shader_cache = bool(prof_state.call("ensure_shader_cache_version_currency"))
			_build_shader_catalog()
			_build_asset_queue()
			_stage = 2
			return
		2:
			_step_shader_prewarm()
			return
		3:
			_step_asset_preload()
			return
		4:
			_set_boot_status(_get_final_open_status_text(), 0.98)
			_stage = 5
			return
		5:
			set_process(false)
			_transition_to_target_scene()
			return
		_:
			set_process(false)


func _resolve_default_boot_target() -> String:
	if ResourceLoader.exists(MAIN_MENU_SCENE_PATH):
		return MAIN_MENU_SCENE_PATH
	return MAIN_SCENE_PATH


func _get_final_open_status_text() -> String:
	if _transition_mode:
		return _tr(_transition_status_key, "Đang mở tuyến đường lái xe...")
	if _target_scene_path == MAIN_MENU_SCENE_PATH:
		return _tr("boot_open_menu", "Đang vào Gara chính...")
	return _tr("boot_open_map", "Đang mở tuyến đường lái xe...")


func _build_shader_catalog() -> void:
	_shader_catalog.clear()
	_warm_materials.clear()
	_warm_meshes.clear()
	_clear_warm_multimeshes()

	var img: Image = Image.create(4, 4, false, Image.FORMAT_RGBA8)
	img.fill(Color(0.8, 0.8, 0.8, 1.0))
	_dummy_tex = ImageTexture.create_from_image(img)

	for shader_path: String in [SHADER_ROAD_ASPHALT_PATH, SHADER_TERRAIN_SPLAT_PATH]:
		if ResourceLoader.exists(shader_path):
			var sh: Shader = ResourceLoader.load(shader_path, "Shader") as Shader
			if sh != null:
				var sm: ShaderMaterial = ShaderMaterial.new()
				sm.shader = sh
				_shader_catalog.append(sm)
				_warm_materials.append(sm)

	# 55 StandardMaterial3D MaterialKey permutations (total 57 entries -> 0 cold misses in Main.tscn)
	var specs: Array[Dictionary] = [
		{},
		{"vcol": true},
		{"cm": 2, "vcol": true},
		{"albT": true},
		{"albT": true, "vcol": true},
		{"albT": true, "cm": 2},
		{"albT": true, "cm": 2, "vcol": true},
		{"albT": true, "tr": 2, "cm": 2},
		{"albT": true, "tr": 1, "sh": 0, "dd": 2},
		{"albT": true, "sh": 0, "flt": 1},
		{"albT": true, "sh": 0, "cm": 2},
		{"sh": 0, "cm": 2},
		{"emis": true},
		{"emis": true, "vcol": true},
		{"emis": true, "cm": 2},
		{"emis": true, "cm": 2, "vcol": true},
		{"albT": true, "emis": true, "emisT": true, "eo": 1},
		{"albT": true, "emis": true, "emisT": true, "eo": 1, "vcol": true},
		{"albT": true, "emis": true, "emisT": true, "eo": 1, "cm": 2},
		{"albT": true, "emis": true, "emisT": true, "eo": 1, "cm": 2, "vcol": true},
		{"albT": true, "norm": true},
		{"albT": true, "norm": true, "vcol": true},
		{"albT": true, "norm": true, "cm": 2, "vcol": true},
		{"ao": true, "uv2": false},
		{"ao": true, "uv2": false, "vcol": true},
		{"albT": true, "ao": true, "uv2": true, "cm": 2},
		{"albT": true, "ao": true, "uv2": true, "cm": 2, "vcol": true},
		{"albT": true, "norm": true, "ao": true, "uv2": true},
		{"albT": true, "norm": true, "ao": true, "uv2": true, "vcol": true},
		{"albT": true, "norm": true, "ao": true, "uv2": true, "cm": 2},
		{"albT": true, "norm": true, "ao": true, "uv2": true, "cm": 2, "vcol": true},
		{"albT": true, "norm": true, "ao": true, "uv2": false, "cm": 2},
		{"albT": true, "norm": true, "ao": true, "uv2": false, "cm": 2, "vcol": true},
		{"albT": true, "norm": true, "ao": true, "uv2": false, "cc": true, "cm": 2},
		{"albT": true, "norm": true, "ao": true, "uv2": false, "cc": true},
		{"albT": true, "sh": 0},
		{"tr": 1},
		{"tr": 1, "cc": true},
		{"tr": 1, "emis": true},
		{"tr": 1, "sh": 0, "dd": 2},
		{"emis": true, "cc": true},
		{"emis": true, "emisT": true, "eo": 0},
		{"norm": true},
		{"norm": true, "cc": true},
		{"norm": true, "ao": true, "uv2": false},
		{"albT": true, "norm": true, "cc": true},
		{"albT": true, "norm": true, "ao": true, "uv2": false},
		{"cc": true},
		{"albT": true, "emis": true, "emisT": true, "eo": 0},
		{"tr": 4},
		{"tr": 4, "cc": true},
		{"tr": 4, "cm": 2},
		{"tr": 4, "cm": 2, "vcol": true},
		{"tr": 4, "cc": true, "cm": 2},
		{"tr": 4, "cc": true, "cm": 2, "vcol": true},
	]

	for spec: Dictionary in specs:
		var mat: StandardMaterial3D = _create_standard_material_from_spec(spec)
		_shader_catalog.append(mat)
		_warm_materials.append(mat)


func _create_standard_material_from_spec(spec: Dictionary) -> StandardMaterial3D:
	var mat: StandardMaterial3D = StandardMaterial3D.new()
	mat.texture_filter = int(spec.get("flt", BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS)) as BaseMaterial3D.TextureFilter
	mat.transparency = int(spec.get("tr", BaseMaterial3D.TRANSPARENCY_DISABLED)) as BaseMaterial3D.Transparency
	mat.shading_mode = int(spec.get("sh", BaseMaterial3D.SHADING_MODE_PER_PIXEL)) as BaseMaterial3D.ShadingMode
	mat.depth_draw_mode = int(spec.get("dd", BaseMaterial3D.DEPTH_DRAW_OPAQUE_ONLY)) as BaseMaterial3D.DepthDrawMode
	mat.cull_mode = int(spec.get("cm", BaseMaterial3D.CULL_BACK)) as BaseMaterial3D.CullMode
	mat.emission_operator = int(spec.get("eo", BaseMaterial3D.EMISSION_OP_ADD)) as BaseMaterial3D.EmissionOperator

	if bool(spec.get("albT", false)):
		mat.albedo_texture = _dummy_tex
	if bool(spec.get("norm", false)):
		mat.normal_enabled = true
		mat.normal_texture = _dummy_tex
	if bool(spec.get("ao", false)):
		mat.ao_enabled = true
		mat.ao_texture = _dummy_tex
		mat.ao_on_uv2 = bool(spec.get("uv2", false))
	if bool(spec.get("cc", false)):
		mat.clearcoat_enabled = true
	if bool(spec.get("emis", false)):
		mat.emission_enabled = true
		if bool(spec.get("emisT", false)):
			mat.emission_texture = _dummy_tex
	if bool(spec.get("vcol", false)):
		mat.vertex_color_use_as_albedo = true
	return mat


func _build_asset_queue() -> void:
	_asset_queue.clear()
	_preloaded_resources.clear()

	var candidates: Array[String] = [
		# 2.5D Garage & HUD key art
		GameTheme.TEX_GARAGE_BG_PATH,
		GameTheme.TEX_STEERING_WHEEL_PATH,
		# Primary flagship bus GLB, default 2K livery & contact shadow AO
		"res://assets/models/buses/vn_bluesky_45.glb",
		"res://assets/textures/liveries/vn_bluesky_45_default.png",
		"res://assets/textures/vehicles/bus_contact_ao.png",
		# Pre-baked route cache so entering Driving from MainMenu is near-instant
		"res://assets/routes_baked/rt00_test_corridor.scn",
		"res://assets/routes_baked/rt00_test_corridor.res",
		# 12 Synthesized Bus Audio WAVs
		"res://assets/audio/diesel_idle.wav",
		"res://assets/audio/diesel_load.wav",
		"res://assets/audio/turbo_whistle.wav",
		"res://assets/audio/retarder_whine.wav",
		"res://assets/audio/air_brake_hiss.wav",
		"res://assets/audio/parking_brake_pssh.wav",
		"res://assets/audio/door_pneumatic.wav",
		"res://assets/audio/luggage_latch.wav",
		"res://assets/audio/suspension_thump.wav",
		"res://assets/audio/low_air_beep.wav",
		"res://assets/audio/turn_tick.wav",
		"res://assets/audio/air_horn_vn.wav",
		# Sky shader & initial Day skybox only (Sunset/Night load on-demand)
		"res://shaders/vn_tropical_sky.gdshader",
		"res://assets/textures/sky/sky_vn_day.jpg",
		# 7 Roadside VN props
		"res://assets/models/props/prop_palm_tree.glb",
		"res://assets/models/props/prop_street_lamp.glb",
		"res://assets/models/props/prop_terminal_canopy.glb",
		"res://assets/models/props/prop_qcvn_sign_curve.glb",
		"res://assets/models/props/prop_qcvn_sign_steep.glb",
		"res://assets/models/props/prop_convex_mirror.glb",
		"res://assets/models/props/prop_slalom_cone.glb",
		# 14 World PBR textures
		"res://assets/textures/world/asphalt_albedo.jpg",
		"res://assets/textures/world/asphalt_normal.png",
		"res://assets/textures/world/asphalt_rough_puddle.png",
		"res://assets/textures/world/asphalt_roughness.png",
		"res://assets/textures/world/yard_concrete_albedo.jpg",
		"res://assets/textures/world/yard_concrete_normal.png",
		"res://assets/textures/world/sidewalk_terrazzo_albedo.jpg",
		"res://assets/textures/world/sidewalk_terrazzo_normal.png",
		"res://assets/textures/world/curb_concrete_albedo.jpg",
		"res://assets/textures/world/grass_tropical_albedo.jpg",
		"res://assets/textures/world/dirt_laterite_albedo.jpg",
		"res://assets/textures/world/rock_cliff_albedo.jpg",
		"res://assets/textures/world/rock_cliff_normal.png",
		"res://assets/textures/world/terrain_detail_normal.png",
	]

	var prof_state: Node = _get_profile_state()
	if prof_state != null:
		var prof_livery: String = str(prof_state.get("active_livery_path")).strip_edges()
		if prof_livery.begins_with("res://") and ResourceLoader.exists(prof_livery):
			candidates.append(prof_livery)

	var seen: Dictionary = {}
	# Place target scene (MainMenu.tscn on normal boot) at index 0 so dependency loading
	# runs concurrently alongside the other 5 lanes from Frame 0 of Stage 3.
	if not _target_scene_path.is_empty() and ResourceLoader.exists(_target_scene_path):
		seen[_target_scene_path] = true
		_asset_queue.append(_target_scene_path)

	for path: String in candidates:
		if seen.has(path):
			continue
		if ResourceLoader.exists(path):
			seen[path] = true
			_asset_queue.append(path)


func _build_transition_asset_queue() -> void:
	_asset_queue.clear()
	_preloaded_resources.clear()

	var candidates: Array[String] = []
	if not _target_scene_path.is_empty():
		candidates.append(_target_scene_path)
	if _target_scene_path == MAIN_SCENE_PATH:
		candidates.append("res://assets/routes_baked/rt00_test_corridor.scn")
		candidates.append("res://assets/routes_baked/rt00_test_corridor.res")
		candidates.append("res://assets/models/buses/vn_bluesky_45.glb")
		candidates.append("res://assets/textures/liveries/vn_bluesky_45_default.png")
		var prof_state: Node = _get_profile_state()
		if prof_state != null:
			var prof_livery: String = str(prof_state.get("active_livery_path")).strip_edges()
			if prof_livery.begins_with("res://") and ResourceLoader.exists(prof_livery):
				candidates.append(prof_livery)
	elif _target_scene_path == MAIN_MENU_SCENE_PATH:
		candidates.append(GameTheme.TEX_GARAGE_BG_PATH)
		candidates.append("res://assets/models/buses/vn_bluesky_45.glb")

	var seen: Dictionary = {}
	for path: String in candidates:
		if seen.has(path):
			continue
		if ResourceLoader.exists(path):
			seen[path] = true
			_asset_queue.append(path)


func _step_shader_prewarm() -> void:
	var total_shaders: int = _shader_catalog.size()
	if total_shaders <= 0 or _shader_idx >= total_shaders:
		_set_progress(maxf(_progress, 0.52))
		_next_request_idx = 0
		_completed_assets = 0
		_active_loads.clear()
		_stage = 3
		return

	var is_headless: bool = (DisplayServer.get_name() == "headless")
	var batch_size: int = WARM_OR_HEADLESS_SHADER_BATCH_SIZE
	if not is_headless and _is_cold_shader_cache:
		batch_size = COLD_SHADER_BATCH_SIZE
	var end_idx: int = mini(_shader_idx + batch_size, total_shaders)

	if _shader_subphase == 0:
		var start_ratio: float = float(_shader_idx) / float(maxi(total_shaders, 1))
		_set_boot_status(
			_trf("boot_shader_warm", [mini(_shader_idx + 1, total_shaders), total_shaders], "Đang làm ấm shader (%d/%d)..."),
			maxf(_progress, lerpf(0.06, 0.52, start_ratio))
		)
		for i: int in range(_shader_idx, end_idx):
			var mat: Material = _shader_catalog[i]
			if mat != null:
				var _mat_rid: RID = mat.get_rid()
		# Yield 1 rendered frame so BaseMaterial3D::flush_changes() runs at frame draw
		# and dispatches ShaderRD::version_set_code before mesh pipeline generation.
		_shader_subphase = 1
		return

	for i: int in range(_shader_idx, end_idx):
		var mat: Material = _shader_catalog[i]
		if mat != null:
			var wm: ArrayMesh = _create_warmup_mesh(mat)
			if wm != null:
				_warm_meshes.append(wm)
				if _is_cold_shader_cache and _warm_multimeshes.is_empty() and mat is StandardMaterial3D:
					if (mat as StandardMaterial3D).transparency == BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR:
						var mm: MultiMesh = MultiMesh.new()
						mm.transform_format = MultiMesh.TRANSFORM_3D
						mm.mesh = wm
						mm.instance_count = 1
						mm.set_instance_transform(0, Transform3D.IDENTITY)
						_warm_multimeshes.append(mm)
			_warmed_shader_count += 1

	_shader_idx = end_idx
	_shader_subphase = 0
	var done_ratio: float = float(_warmed_shader_count) / float(maxi(total_shaders, 1))
	_set_boot_status(
		_trf("boot_shader_warm", [_warmed_shader_count, total_shaders], "Đang làm ấm shader (%d/%d)..."),
		maxf(_progress, lerpf(0.06, 0.52, done_ratio))
	)

	if _shader_idx >= total_shaders:
		_next_request_idx = 0
		_completed_assets = 0
		_active_loads.clear()
		_stage = 3


func _create_warmup_mesh(mat: Material) -> ArrayMesh:
	var st: SurfaceTool = SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	st.set_material(mat)

	var verts: Array[Vector3] = [
		Vector3(0.0, 0.0, 0.0),
		Vector3(0.05, 0.0, 0.0),
		Vector3(0.0, 0.0, 0.05),
	]
	var uvs: Array[Vector2] = [
		Vector2(0.0, 0.0),
		Vector2(1.0, 0.0),
		Vector2(0.0, 1.0),
	]
	var tang: Plane = Plane(1.0, 0.0, 0.0, 1.0)
	for vi: int in range(3):
		st.set_normal(Vector3.UP)
		st.set_tangent(tang)
		st.set_color(Color.WHITE)
		st.set_uv(uvs[vi])
		st.set_uv2(uvs[vi])
		st.add_vertex(verts[vi])

	return st.commit()


func _step_asset_preload() -> void:
	var is_headless: bool = (DisplayServer.get_name() == "headless")
	var eff_min_sec: float = 0.0 if (not _transition_mode or is_headless) else _min_display_sec
	var total_assets: int = _asset_queue.size()

	if total_assets <= 0:
		if _transition_mode and eff_min_sec > 0.001 and _transition_elapsed < eff_min_sec:
			var t_ratio: float = clampf(_transition_elapsed / eff_min_sec, 0.0, 1.0)
			_set_boot_status(_tr(_transition_status_key, "Đang mở tuyến đường lái xe..."), maxf(_progress, lerpf(0.06, 0.96, t_ratio)))
			return
		_set_progress(maxf(_progress, 0.96 if _transition_mode else 0.94))
		_stage = 4
		return

	# 1. Poll ALL active concurrent loads and collect every completed/failed item in the SAME frame.
	var now_msec: int = Time.get_ticks_msec()
	var in_progress_sub_sum: float = 0.0
	var idx: int = 0
	while idx < _active_loads.size():
		var entry: Dictionary = _active_loads[idx]
		var cur_path: String = str(entry["path"])
		var start_ms: int = int(entry["start_msec"])
		var prog: Array = []
		var st: ResourceLoader.ThreadLoadStatus = ResourceLoader.load_threaded_get_status(cur_path, prog)
		if st == ResourceLoader.THREAD_LOAD_IN_PROGRESS:
			if (now_msec - start_ms) > MAX_THREAD_WAIT_MSEC:
				var joined_res: Resource = ResourceLoader.load_threaded_get(cur_path)
				if joined_res == null:
					joined_res = ResourceLoader.load(cur_path)
				_active_loads.remove_at(idx)
				_record_completed_asset(cur_path, joined_res)
				continue
			var sub_ratio: float = clampf(float(prog[0]), 0.0, 1.0) if prog.size() > 0 else 0.0
			in_progress_sub_sum += sub_ratio
			idx += 1
		elif st == ResourceLoader.THREAD_LOAD_LOADED:
			var loaded_res: Resource = ResourceLoader.load_threaded_get(cur_path)
			_active_loads.remove_at(idx)
			_record_completed_asset(cur_path, loaded_res)
		else:
			# THREAD_LOAD_FAILED or THREAD_LOAD_INVALID_RESOURCE -> deterministic sync fallback
			_active_loads.remove_at(idx)
			var fb_res: Resource = ResourceLoader.load(cur_path)
			_record_completed_asset(cur_path, fb_res)

	# 2. Backfill up to MAX_CONCURRENT_THREAD_LOADS (6) requests immediately in the SAME frame.
	while _active_loads.size() < MAX_CONCURRENT_THREAD_LOADS and _next_request_idx < total_assets:
		var req_path: String = _asset_queue[_next_request_idx]
		_next_request_idx += 1
		var err: Error = ResourceLoader.load_threaded_request(req_path)
		if err == OK:
			_active_loads.append({
				"path": req_path,
				"start_msec": Time.get_ticks_msec(),
			})
		else:
			var sync_res: Resource = ResourceLoader.load(req_path)
			_record_completed_asset(req_path, sync_res)

	var all_loads_done: bool = (_next_request_idx >= total_assets and _active_loads.is_empty())
	var eff_done: float = float(_completed_assets) + in_progress_sub_sum
	var asset_ratio: float = clampf(eff_done / float(maxi(total_assets, 1)), 0.0, 1.0)

	if _transition_mode:
		var time_ratio: float = 1.0 if eff_min_sec <= 0.001 else clampf(_transition_elapsed / eff_min_sec, 0.0, 1.0)
		var display_ratio: float = minf(asset_ratio, time_ratio)
		var target_prog: float = lerpf(0.06, 0.96, display_ratio)
		_set_boot_status(_tr(_transition_status_key, "Đang mở tuyến đường lái xe..."), maxf(_progress, target_prog))
		if all_loads_done and _transition_elapsed >= eff_min_sec:
			_set_progress(maxf(_progress, 0.96))
			_stage = 4
		return

	if all_loads_done:
		_set_boot_status(
			_trf("boot_assets", [total_assets, total_assets], "Đang tải tài nguyên xe & bản đồ (%d/%d)..."),
			maxf(_progress, 0.94)
		)
		_stage = 4
		return

	var shown_idx: int = clampi(_completed_assets + (1 if not _active_loads.is_empty() else 0), 1, total_assets)
	_set_boot_status(
		_trf("boot_assets", [shown_idx, total_assets], "Đang tải tài nguyên xe & bản đồ (%d/%d)..."),
		maxf(_progress, lerpf(0.54, 0.94, asset_ratio))
	)


func _record_completed_asset(path: String, res: Resource) -> void:
	_completed_assets += 1
	if res != null:
		_preloaded_resources.append(res)
		if path == _target_scene_path and res is PackedScene:
			_loaded_scene = res as PackedScene
		_preloaded_asset_count += 1


func _transition_to_target_scene() -> void:
	var target_path: String = _target_scene_path if not _target_scene_path.is_empty() else _resolve_default_boot_target()
	var next_scene: PackedScene = _loaded_scene
	if next_scene == null and ResourceLoader.exists(target_path):
		next_scene = ResourceLoader.load(target_path, "PackedScene") as PackedScene
	if next_scene == null and target_path != MAIN_SCENE_PATH and ResourceLoader.exists(MAIN_SCENE_PATH):
		target_path = MAIN_SCENE_PATH
		next_scene = ResourceLoader.load(MAIN_SCENE_PATH, "PackedScene") as PackedScene
	if next_scene == null:
		_release_preload_caches()
		_show_boot_error("Không thể tải cảnh: %s" % target_path)
		return

	var target_node: Node = next_scene.instantiate()
	if target_node == null:
		_release_preload_caches()
		_show_boot_error("Lỗi khởi tạo cảnh: %s" % target_path)
		return

	var tree: SceneTree = get_tree()
	var parent_node: Node = get_parent()
	if parent_node == null and tree != null:
		parent_node = tree.root
	if parent_node == null:
		target_node.free()
		_release_preload_caches()
		_show_boot_error("Không tìm thấy nút cha SceneTree")
		return

	_set_boot_status(_get_final_open_status_text(), 1.0)
	parent_node.add_child(target_node)
	if tree != null and parent_node == tree.root:
		tree.current_scene = target_node
	_release_preload_caches()
	parent_node.remove_child(self)
	queue_free()


func _clear_warm_multimeshes() -> void:
	for mm: MultiMesh in _warm_multimeshes:
		if mm != null:
			mm.instance_count = 0
			mm.mesh = null
	_warm_multimeshes.clear()


func _release_preload_caches() -> void:
	for entry: Dictionary in _active_loads:
		var p: String = str(entry.get("path", ""))
		if not p.is_empty():
			var st: ResourceLoader.ThreadLoadStatus = ResourceLoader.load_threaded_get_status(p)
			if st == ResourceLoader.THREAD_LOAD_IN_PROGRESS or st == ResourceLoader.THREAD_LOAD_LOADED:
				var _discard: Resource = ResourceLoader.load_threaded_get(p)
				_discard = null
	_active_loads.clear()
	_loaded_scene = null
	_preloaded_resources.clear()
	_clear_warm_multimeshes()
	_warm_meshes.clear()
	_warm_materials.clear()
	_shader_catalog.clear()
	_asset_queue.clear()
	_dummy_tex = null


func _release_ui_resources() -> void:
	if _slide_a != null and is_instance_valid(_slide_a):
		_slide_a.texture = null
	if _slide_b != null and is_instance_valid(_slide_b):
		_slide_b.texture = null
	if _emblem_logo != null and is_instance_valid(_emblem_logo):
		_emblem_logo.texture = null
	if _top_vignette != null and is_instance_valid(_top_vignette):
		_top_vignette.texture = null
	if _bottom_fade != null and is_instance_valid(_bottom_fade):
		_bottom_fade.texture = null
	if _progress_fill != null and is_instance_valid(_progress_fill):
		_progress_fill.texture = null

	if _bottom_strip != null and is_instance_valid(_bottom_strip):
		_bottom_strip.remove_theme_stylebox_override("panel")
	if _location_pill != null and is_instance_valid(_location_pill):
		_location_pill.remove_theme_stylebox_override("panel")
	if _tip_panel != null and is_instance_valid(_tip_panel):
		_tip_panel.remove_theme_stylebox_override("panel")
	if _progress_track != null and is_instance_valid(_progress_track):
		_progress_track.remove_theme_stylebox_override("panel")

	for lbl: Label in [
		_location_label,
		_subtitle_label,
		_tip_prefix_label,
		_tip_body_label,
		_status_label,
		_pct_label,
	]:
		if lbl != null and is_instance_valid(lbl):
			lbl.remove_theme_font_override("font")

	_slide_textures.clear()
	_slide_dots.clear()
	_emblem_tex = null
	_top_grad_tex = null
	_bottom_grad_tex = null
	_progress_grad_tex = null
	_strip_style = null
	_pill_style = null
	_tip_style = null
	_track_style = null

	_slide_clip = null
	_slide_a = null
	_slide_b = null
	_top_vignette = null
	_bottom_fade = null
	_emblem_logo = null
	_bottom_strip = null
	_strip_margin = null
	_location_pill = null
	_location_label = null
	_subtitle_label = null
	_tip_panel = null
	_tip_prefix_label = null
	_tip_body_label = null
	_status_label = null
	_pct_label = null
	_progress_track = null
	_progress_fill = null


func _init_slideshow_and_tips() -> void:
	if _next_slide_seed < 0:
		_next_slide_seed = int(Time.get_ticks_usec() % SLIDE_SPECS.size())
	else:
		_next_slide_seed = (_next_slide_seed + 1) % SLIDE_SPECS.size()
	_slide_index = _next_slide_seed
	_slide_timer = 0.0
	_is_fading = false
	_fade_elapsed = 0.0
	_active_slide_elapsed = 0.0
	_outgoing_slide_elapsed = 0.0
	_front_is_a = true

	var tips: Array[String] = _get_loading_tips()
	if not tips.is_empty():
		if _next_tip_seed < 0:
			_next_tip_seed = int(Time.get_ticks_usec() % tips.size())
		else:
			_next_tip_seed = (_next_tip_seed + 1) % tips.size()
		_tip_index = _next_tip_seed
	else:
		_tip_index = 0

	var first_tex: Texture2D = _ensure_slide_texture(_slide_index)
	if _slide_a != null:
		_slide_a.texture = first_tex
		_slide_a.visible = true
		_slide_a.modulate = Color(1.0, 1.0, 1.0, 1.0)
		_slide_a.scale = Vector2(KEN_BURNS_MIN_SCALE, KEN_BURNS_MIN_SCALE)
	if _slide_b != null:
		_slide_b.texture = null
		_slide_b.visible = false
		_slide_b.modulate = Color(1.0, 1.0, 1.0, 0.0)
		_slide_b.scale = Vector2(KEN_BURNS_MIN_SCALE, KEN_BURNS_MIN_SCALE)

	if _emblem_logo != null and ResourceLoader.exists(GameTheme.TEX_EMBLEM_LOGO_PATH):
		_emblem_tex = ResourceLoader.load(GameTheme.TEX_EMBLEM_LOGO_PATH) as Texture2D
		_emblem_logo.texture = _emblem_tex

	_refresh_slide_caption_and_dots()
	_refresh_tip_text()


func _ensure_slide_texture(idx: int) -> Texture2D:
	var safe_idx: int = posmod(idx, SLIDE_SPECS.size())
	if _slide_textures.has(safe_idx):
		return _slide_textures[safe_idx] as Texture2D
	var spec: Dictionary = SLIDE_SPECS[safe_idx]
	var path: String = str(spec.get("path", ""))
	var tex: Texture2D = null
	if not path.is_empty() and ResourceLoader.exists(path):
		tex = ResourceLoader.load(path) as Texture2D
	_slide_textures[safe_idx] = tex
	return tex


func _warm_remaining_slide_textures() -> void:
	for i: int in range(SLIDE_SPECS.size()):
		if not _slide_textures.has(i):
			_ensure_slide_texture(i)


func _update_slideshow(dt: float) -> void:
	if _slide_clip == null or _slide_a == null or _slide_b == null:
		return

	var half_sz: Vector2 = _slide_clip.size * 0.5
	if half_sz.x > 1.0 and half_sz.y > 1.0:
		_slide_a.pivot_offset = half_sz
		_slide_b.pivot_offset = half_sz

	var active_rect: TextureRect = _slide_a if _front_is_a else _slide_b
	var other_rect: TextureRect = _slide_b if _front_is_a else _slide_a
	var kb_span_sec: float = SLIDE_HOLD_SEC + SLIDE_FADE_SEC

	if not _is_fading:
		_slide_timer += dt
		_active_slide_elapsed += dt
		var s_act: float = lerpf(KEN_BURNS_MIN_SCALE, KEN_BURNS_MAX_SCALE, clampf(_active_slide_elapsed / kb_span_sec, 0.0, 1.0))
		active_rect.scale = Vector2(s_act, s_act)

		if _slide_timer >= SLIDE_HOLD_SEC and SLIDE_SPECS.size() > 1:
			_slide_index = (_slide_index + 1) % SLIDE_SPECS.size()
			var next_tex: Texture2D = _ensure_slide_texture(_slide_index)
			other_rect.texture = next_tex
			other_rect.visible = true
			other_rect.modulate = Color(1.0, 1.0, 1.0, 0.0)
			other_rect.scale = Vector2(KEN_BURNS_MIN_SCALE, KEN_BURNS_MIN_SCALE)
			_slide_clip.move_child(other_rect, -1)

			_outgoing_slide_elapsed = _active_slide_elapsed
			_active_slide_elapsed = 0.0
			_fade_elapsed = 0.0
			_is_fading = true
			_refresh_slide_caption_and_dots()
			_advance_tip()
		return

	_fade_elapsed += dt
	_active_slide_elapsed += dt
	_outgoing_slide_elapsed += dt

	var raw_t: float = clampf(_fade_elapsed / SLIDE_FADE_SEC, 0.0, 1.0)
	var smooth_t: float = raw_t * raw_t * (3.0 - 2.0 * raw_t)
	other_rect.modulate = Color(1.0, 1.0, 1.0, smooth_t)
	active_rect.modulate = Color(1.0, 1.0, 1.0, 1.0)

	var s_in: float = lerpf(KEN_BURNS_MIN_SCALE, KEN_BURNS_MAX_SCALE, clampf(_active_slide_elapsed / kb_span_sec, 0.0, 1.0))
	var s_out: float = lerpf(KEN_BURNS_MIN_SCALE, KEN_BURNS_MAX_SCALE, clampf(_outgoing_slide_elapsed / kb_span_sec, 0.0, 1.0))
	other_rect.scale = Vector2(s_in, s_in)
	active_rect.scale = Vector2(s_out, s_out)

	if _fade_elapsed >= SLIDE_FADE_SEC:
		other_rect.modulate = Color(1.0, 1.0, 1.0, 1.0)
		active_rect.visible = false
		active_rect.modulate = Color(1.0, 1.0, 1.0, 0.0)
		_front_is_a = not _front_is_a
		_is_fading = false
		_slide_timer = 0.0


func _refresh_slide_caption_and_dots() -> void:
	var safe_idx: int = posmod(_slide_index, SLIDE_SPECS.size())
	var spec: Dictionary = SLIDE_SPECS[safe_idx]
	if _location_label != null:
		_location_label.text = _tr(str(spec.get("caption_key", "")), str(spec.get("fallback", "")))
	for i: int in range(_slide_dots.size()):
		var dot: ColorRect = _slide_dots[i]
		if dot == null or not is_instance_valid(dot):
			continue
		if i == safe_idx:
			dot.custom_minimum_size = Vector2(24.0, 4.0)
			dot.color = GameTheme.COL_AMBER_BRIGHT
		else:
			dot.custom_minimum_size = Vector2(12.0, 4.0)
			dot.color = Color(0.40, 0.44, 0.50, 0.78)


func _advance_tip() -> void:
	var tips: Array[String] = _get_loading_tips()
	if tips.is_empty():
		return
	_tip_index = (_tip_index + 1) % tips.size()
	_next_tip_seed = _tip_index
	_refresh_tip_text()


func _refresh_tip_text() -> void:
	if _tip_prefix_label != null:
		_tip_prefix_label.text = _tr("loading_tip_prefix", "MẸO LÁI XE:")
	var tips: Array[String] = _get_loading_tips()
	if _tip_body_label != null and not tips.is_empty():
		_tip_body_label.text = tips[posmod(_tip_index, tips.size())]


func _get_profile_state() -> Node:
	var tree: SceneTree = get_tree()
	if tree != null and tree.root != null:
		return tree.root.get_node_or_null("ProfileState")
	return null


func _get_localization() -> Node:
	var tree: SceneTree = get_tree()
	if tree != null and tree.root != null:
		return tree.root.get_node_or_null("Localization")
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
	return [
		"Khi đổ dốc đèo 10%, hãy bật Phanh Cúp Pô (Retarder R1-R3) để hãm tốc mà không làm cháy má phanh.",
	]


func _tr(key: String, fallback: String) -> String:
	var loc: Node = _get_localization()
	if loc != null and loc.has_method("t"):
		var txt: String = str(loc.call("t", key))
		if txt != key:
			return txt
	return fallback


func _trf(key: String, args: Array, fallback: String) -> String:
	var loc: Node = _get_localization()
	if loc != null and loc.has_method("tf"):
		var txt: String = str(loc.call("tf", key, args))
		if txt != key:
			return txt
	if args.is_empty():
		return fallback
	return fallback % args


func _on_viewport_size_changed() -> void:
	_apply_safe_area_layout()


func _apply_safe_area_layout() -> void:
	var vp_size: Vector2 = size
	if vp_size.x <= 1.0 or vp_size.y <= 1.0:
		vp_size = get_viewport_rect().size
	if vp_size.x <= 1.0 or vp_size.y <= 1.0:
		vp_size = Vector2(1280.0, 720.0)

	# Strictly guard DisplayServer.get_display_safe_area() to mobile so desktop 1280x720 / 1560x720
	# never adds false monitor work-area margins (SCEN-v0.1.6-P2-01).
	var safe_left: float = 0.0
	var safe_right: float = 0.0
	var safe_top: float = 0.0
	var safe_bottom: float = 0.0
	if OS.has_feature("mobile") and DisplayServer.get_name() != "headless":
		var win_size: Vector2i = DisplayServer.window_get_size()
		var safe_rect: Rect2i = DisplayServer.get_display_safe_area()
		if win_size.x > 0 and win_size.y > 0 and safe_rect.size.x > 0 and safe_rect.size.y > 0:
			var sx: float = vp_size.x / float(win_size.x)
			var sy: float = vp_size.y / float(win_size.y)
			safe_left = clampf(float(safe_rect.position.x) * sx, 0.0, vp_size.x * 0.12)
			safe_top = clampf(float(safe_rect.position.y) * sy, 0.0, vp_size.y * 0.10)
			safe_right = clampf(float(win_size.x - safe_rect.end.x) * sx, 0.0, vp_size.x * 0.12)
			safe_bottom = clampf(float(win_size.y - safe_rect.end.y) * sy, 0.0, vp_size.y * 0.10)

	# Extra horizontal cushion on 19.5:9 ultra-wide notched mobile viewports
	var aspect: float = vp_size.x / maxf(vp_size.y, 1.0)
	var wide_pad: float = 44.0 if aspect >= 2.0 else 28.0
	var pad_left: float = maxf(wide_pad, safe_left + 16.0)
	var pad_right: float = maxf(wide_pad, safe_right + 16.0)
	var pad_top: float = maxf(16.0, safe_top + 10.0)
	var pad_bottom: float = maxf(12.0, safe_bottom + 8.0)

	var strip_h: float = BOTTOM_STRIP_HEIGHT + maxf(0.0, safe_bottom * 0.65)
	if _bottom_strip != null:
		_bottom_strip.offset_top = -strip_h
		_bottom_strip.offset_bottom = 0.0
	if _bottom_fade != null:
		_bottom_fade.offset_top = -(strip_h + 96.0)
		_bottom_fade.offset_bottom = -strip_h

	if _strip_margin != null:
		_strip_margin.add_theme_constant_override("margin_left", int(round(pad_left)))
		_strip_margin.add_theme_constant_override("margin_right", int(round(pad_right)))
		_strip_margin.add_theme_constant_override("margin_top", 12)
		_strip_margin.add_theme_constant_override("margin_bottom", int(round(pad_bottom)))

	if _emblem_logo != null:
		var logo_w: float = clampf(vp_size.x * 0.275, 300.0, 368.0)
		var logo_h: float = round(logo_w * 0.48)
		_emblem_logo.offset_left = pad_left
		_emblem_logo.offset_top = pad_top
		_emblem_logo.offset_right = pad_left + logo_w
		_emblem_logo.offset_bottom = pad_top + logo_h

	if _slide_clip != null and _slide_a != null and _slide_b != null:
		var half_sz: Vector2 = vp_size * 0.5
		_slide_a.pivot_offset = half_sz
		_slide_b.pivot_offset = half_sz


func _show_boot_error(error_text: String) -> void:
	if _status_label != null:
		_status_label.add_theme_color_override("font_color", GameTheme.COL_TEXT_DANGER)
		_status_label.text = error_text


func _set_boot_status(status_text: String, progress_value: float) -> void:
	if _status_label != null:
		_status_label.text = status_text
	_set_progress(progress_value)


func _set_progress(progress_value: float) -> void:
	_progress = clampf(progress_value, 0.0, 1.0)
	if _progress_fill != null:
		_progress_fill.anchor_left = 0.0
		_progress_fill.anchor_top = 0.0
		_progress_fill.anchor_right = _progress
		_progress_fill.anchor_bottom = 1.0
		_progress_fill.offset_left = 0.0
		_progress_fill.offset_top = 0.0
		_progress_fill.offset_right = 0.0
		_progress_fill.offset_bottom = 0.0
	if _pct_label != null:
		_pct_label.text = "%d%%" % int(round(_progress * 100.0))


func _make_linear_gradient_tex(
	from_uv: Vector2,
	to_uv: Vector2,
	offsets: PackedFloat32Array,
	colors: PackedColorArray,
	w: int = 32,
	h: int = 128
) -> GradientTexture2D:
	var grad: Gradient = Gradient.new()
	grad.offsets = offsets
	grad.colors = colors
	var tex: GradientTexture2D = GradientTexture2D.new()
	tex.gradient = grad
	tex.fill = GradientTexture2D.FILL_LINEAR
	tex.fill_from = from_uv
	tex.fill_to = to_uv
	tex.width = w
	tex.height = h
	return tex


func _ensure_ui() -> void:
	var backdrop: ColorRect = get_node_or_null("Backdrop") as ColorRect
	if backdrop == null:
		backdrop = ColorRect.new()
		backdrop.name = "Backdrop"
		backdrop.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		backdrop.mouse_filter = Control.MOUSE_FILTER_IGNORE
		add_child(backdrop)
	backdrop.color = Color(0.08, 0.09, 0.11, 1.0)

	_slide_clip = get_node_or_null("SlideClip") as Control
	if _slide_clip == null:
		_slide_clip = Control.new()
		_slide_clip.name = "SlideClip"
		_slide_clip.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		_slide_clip.clip_contents = true
		_slide_clip.mouse_filter = Control.MOUSE_FILTER_IGNORE
		add_child(_slide_clip)

	_slide_a = _slide_clip.get_node_or_null("SlideA") as TextureRect
	if _slide_a == null:
		_slide_a = TextureRect.new()
		_slide_a.name = "SlideA"
		_slide_a.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		_slide_clip.add_child(_slide_a)
	_slide_a.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_slide_a.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	_slide_a.mouse_filter = Control.MOUSE_FILTER_IGNORE

	_slide_b = _slide_clip.get_node_or_null("SlideB") as TextureRect
	if _slide_b == null:
		_slide_b = TextureRect.new()
		_slide_b.name = "SlideB"
		_slide_b.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		_slide_clip.add_child(_slide_b)
	_slide_b.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_slide_b.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	_slide_b.mouse_filter = Control.MOUSE_FILTER_IGNORE

	_top_vignette = get_node_or_null("TopVignette") as TextureRect
	if _top_vignette == null:
		_top_vignette = TextureRect.new()
		_top_vignette.name = "TopVignette"
		_top_vignette.anchor_left = 0.0
		_top_vignette.anchor_top = 0.0
		_top_vignette.anchor_right = 1.0
		_top_vignette.anchor_bottom = 0.0
		_top_vignette.offset_bottom = 216.0
		add_child(_top_vignette)
	_top_vignette.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_top_vignette.stretch_mode = TextureRect.STRETCH_SCALE
	_top_vignette.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_top_grad_tex = _make_linear_gradient_tex(
		Vector2(0.5, 0.0),
		Vector2(0.5, 1.0),
		PackedFloat32Array([0.0, 0.55, 1.0]),
		PackedColorArray([
			Color(0.05, 0.06, 0.08, 0.78),
			Color(0.05, 0.06, 0.08, 0.28),
			Color(0.05, 0.06, 0.08, 0.0),
		]),
		16,
		128
	)
	_top_vignette.texture = _top_grad_tex

	_bottom_fade = get_node_or_null("BottomFade") as TextureRect
	if _bottom_fade == null:
		_bottom_fade = TextureRect.new()
		_bottom_fade.name = "BottomFade"
		_bottom_fade.anchor_left = 0.0
		_bottom_fade.anchor_top = 1.0
		_bottom_fade.anchor_right = 1.0
		_bottom_fade.anchor_bottom = 1.0
		_bottom_fade.offset_top = -(BOTTOM_STRIP_HEIGHT + 96.0)
		_bottom_fade.offset_bottom = -BOTTOM_STRIP_HEIGHT
		add_child(_bottom_fade)
	_bottom_fade.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_bottom_fade.stretch_mode = TextureRect.STRETCH_SCALE
	_bottom_fade.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_bottom_grad_tex = _make_linear_gradient_tex(
		Vector2(0.5, 0.0),
		Vector2(0.5, 1.0),
		PackedFloat32Array([0.0, 0.65, 1.0]),
		PackedColorArray([
			Color(0.078, 0.086, 0.102, 0.0),
			Color(0.078, 0.086, 0.102, 0.48),
			Color(0.078, 0.086, 0.102, 0.88),
		]),
		16,
		96
	)
	_bottom_fade.texture = _bottom_grad_tex

	_emblem_logo = get_node_or_null("EmblemLogo") as TextureRect
	if _emblem_logo == null:
		_emblem_logo = TextureRect.new()
		_emblem_logo.name = "EmblemLogo"
		_emblem_logo.offset_left = 28.0
		_emblem_logo.offset_top = 16.0
		_emblem_logo.offset_right = 368.0
		_emblem_logo.offset_bottom = 178.0
		add_child(_emblem_logo)
	_emblem_logo.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_emblem_logo.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	_emblem_logo.mouse_filter = Control.MOUSE_FILTER_IGNORE

	_bottom_strip = get_node_or_null("BottomStrip") as PanelContainer
	if _bottom_strip == null:
		_bottom_strip = PanelContainer.new()
		_bottom_strip.name = "BottomStrip"
		_bottom_strip.anchor_left = 0.0
		_bottom_strip.anchor_top = 1.0
		_bottom_strip.anchor_right = 1.0
		_bottom_strip.anchor_bottom = 1.0
		_bottom_strip.offset_top = -BOTTOM_STRIP_HEIGHT
		_bottom_strip.offset_bottom = 0.0
		add_child(_bottom_strip)

	# Dark industrial charcoal bottom strip (#14161A) with thin Warm Amber top accent hairline (#F08200)
	_strip_style = StyleBoxFlat.new()
	_strip_style.bg_color = Color(0.078, 0.086, 0.102, 0.93)
	_strip_style.border_color = GameTheme.COL_AMBER
	_strip_style.border_width_top = 2
	_strip_style.border_width_left = 0
	_strip_style.border_width_right = 0
	_strip_style.border_width_bottom = 0
	_strip_style.set_corner_radius_all(0)
	_bottom_strip.add_theme_stylebox_override("panel", _strip_style)

	_strip_margin = _bottom_strip.get_node_or_null("StripMargin") as MarginContainer
	if _strip_margin == null:
		_strip_margin = MarginContainer.new()
		_strip_margin.name = "StripMargin"
		_bottom_strip.add_child(_strip_margin)

	var vbox: VBoxContainer = _strip_margin.get_node_or_null("StripVBox") as VBoxContainer
	if vbox == null:
		vbox = VBoxContainer.new()
		vbox.name = "StripVBox"
		vbox.alignment = BoxContainer.ALIGNMENT_CENTER
		vbox.add_theme_constant_override("separation", 8)
		_strip_margin.add_child(vbox)

	# Row 1: Location tag pill + slide dots + SubtitleLabel
	var header_row: HBoxContainer = vbox.get_node_or_null("HeaderRow") as HBoxContainer
	if header_row == null:
		header_row = HBoxContainer.new()
		header_row.name = "HeaderRow"
		header_row.add_theme_constant_override("separation", 10)
		vbox.add_child(header_row)

	_location_pill = header_row.get_node_or_null("LocationPill") as PanelContainer
	if _location_pill == null:
		_location_pill = PanelContainer.new()
		_location_pill.name = "LocationPill"
		header_row.add_child(_location_pill)

	_pill_style = StyleBoxFlat.new()
	_pill_style.bg_color = Color(0.145, 0.16, 0.19, 0.95)
	_pill_style.border_color = GameTheme.COL_AMBER
	_pill_style.border_width_left = 3
	_pill_style.border_width_top = 1
	_pill_style.border_width_right = 1
	_pill_style.border_width_bottom = 1
	_pill_style.set_corner_radius_all(4)
	_pill_style.content_margin_left = 10.0
	_pill_style.content_margin_right = 12.0
	_pill_style.content_margin_top = 3.0
	_pill_style.content_margin_bottom = 3.0
	_location_pill.add_theme_stylebox_override("panel", _pill_style)

	_location_label = _location_pill.get_node_or_null("LocationLabel") as Label
	if _location_label == null:
		_location_label = Label.new()
		_location_label.name = "LocationLabel"
		_location_pill.add_child(_location_label)
	GameTheme.style_label(_location_label, 13, GameTheme.COL_TEXT_PRIMARY, false, true)

	var dots_row: HBoxContainer = header_row.get_node_or_null("SlideDots") as HBoxContainer
	if dots_row == null:
		dots_row = HBoxContainer.new()
		dots_row.name = "SlideDots"
		dots_row.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		dots_row.add_theme_constant_override("separation", 5)
		header_row.add_child(dots_row)

	_slide_dots.clear()
	for i: int in range(SLIDE_SPECS.size()):
		var dot_name: String = "Dot%d" % i
		var dot: ColorRect = dots_row.get_node_or_null(dot_name) as ColorRect
		if dot == null:
			dot = ColorRect.new()
			dot.name = dot_name
			dot.custom_minimum_size = Vector2(12.0, 4.0)
			dots_row.add_child(dot)
		_slide_dots.append(dot)

	var spacer: Control = header_row.get_node_or_null("HeaderSpacer") as Control
	if spacer == null:
		spacer = Control.new()
		spacer.name = "HeaderSpacer"
		spacer.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		header_row.add_child(spacer)

	_subtitle_label = header_row.get_node_or_null("SubtitleLabel") as Label
	if _subtitle_label == null:
		_subtitle_label = Label.new()
		_subtitle_label.name = "SubtitleLabel"
		_subtitle_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		header_row.add_child(_subtitle_label)
	_subtitle_label.text = _tr("app_subtitle_v0116", "Xe Khách 45 Chỗ - v0.1.16")
	GameTheme.style_label(_subtitle_label, 14, GameTheme.COL_TEXT_AMBER, true, true)

	# Row 2: Driving Tip strip
	_tip_panel = vbox.get_node_or_null("TipPanel") as PanelContainer
	if _tip_panel == null:
		_tip_panel = PanelContainer.new()
		_tip_panel.name = "TipPanel"
		vbox.add_child(_tip_panel)

	_tip_style = StyleBoxFlat.new()
	_tip_style.bg_color = Color(0.055, 0.062, 0.076, 0.84)
	_tip_style.border_color = Color(0.26, 0.29, 0.34, 0.72)
	_tip_style.set_border_width_all(1)
	_tip_style.set_corner_radius_all(5)
	_tip_style.content_margin_left = 12.0
	_tip_style.content_margin_right = 12.0
	_tip_style.content_margin_top = 6.0
	_tip_style.content_margin_bottom = 6.0
	_tip_panel.add_theme_stylebox_override("panel", _tip_style)

	var tip_row: HBoxContainer = _tip_panel.get_node_or_null("TipRow") as HBoxContainer
	if tip_row == null:
		tip_row = HBoxContainer.new()
		tip_row.name = "TipRow"
		tip_row.add_theme_constant_override("separation", 8)
		_tip_panel.add_child(tip_row)

	_tip_prefix_label = tip_row.get_node_or_null("TipPrefixLabel") as Label
	if _tip_prefix_label == null:
		_tip_prefix_label = Label.new()
		_tip_prefix_label.name = "TipPrefixLabel"
		_tip_prefix_label.size_flags_vertical = Control.SIZE_SHRINK_BEGIN
		tip_row.add_child(_tip_prefix_label)
	GameTheme.style_label(_tip_prefix_label, 13, GameTheme.COL_AMBER_BRIGHT, true, true)

	_tip_body_label = tip_row.get_node_or_null("TipBodyLabel") as Label
	if _tip_body_label == null:
		_tip_body_label = Label.new()
		_tip_body_label.name = "TipBodyLabel"
		_tip_body_label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		_tip_body_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		tip_row.add_child(_tip_body_label)
	GameTheme.style_label(_tip_body_label, 13, Color(0.92, 0.94, 0.96, 1.0), false, false)

	# Row 3: Status + % + Beveled Warm Amber Progress Bar
	var prog_vbox: VBoxContainer = vbox.get_node_or_null("ProgressVBox") as VBoxContainer
	if prog_vbox == null:
		prog_vbox = VBoxContainer.new()
		prog_vbox.name = "ProgressVBox"
		prog_vbox.add_theme_constant_override("separation", 5)
		vbox.add_child(prog_vbox)

	var status_row: HBoxContainer = prog_vbox.get_node_or_null("StatusRow") as HBoxContainer
	if status_row == null:
		status_row = HBoxContainer.new()
		status_row.name = "StatusRow"
		status_row.add_theme_constant_override("separation", 8)
		prog_vbox.add_child(status_row)

	_status_label = status_row.get_node_or_null("StatusLabel") as Label
	if _status_label == null:
		_status_label = Label.new()
		_status_label.name = "StatusLabel"
		_status_label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		status_row.add_child(_status_label)
	GameTheme.style_label(_status_label, 13, Color(0.84, 0.87, 0.91, 1.0), false, true)

	_pct_label = status_row.get_node_or_null("PctLabel") as Label
	if _pct_label == null:
		_pct_label = Label.new()
		_pct_label.name = "PctLabel"
		_pct_label.custom_minimum_size = Vector2(56.0, 0.0)
		_pct_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		status_row.add_child(_pct_label)
	_pct_label.text = "0%"
	GameTheme.style_label(_pct_label, 16, GameTheme.COL_AMBER_BRIGHT, true, true)

	_progress_track = prog_vbox.get_node_or_null("ProgressTrack") as PanelContainer
	if _progress_track == null:
		_progress_track = PanelContainer.new()
		_progress_track.name = "ProgressTrack"
		_progress_track.custom_minimum_size = Vector2(0.0, 16.0)
		prog_vbox.add_child(_progress_track)

	_track_style = StyleBoxFlat.new()
	_track_style.bg_color = Color(0.06, 0.07, 0.085, 0.98)
	_track_style.border_color = Color(0.36, 0.40, 0.46, 0.90)
	_track_style.set_border_width_all(1)
	_track_style.set_corner_radius_all(4)
	_track_style.content_margin_left = 2.0
	_track_style.content_margin_right = 2.0
	_track_style.content_margin_top = 2.0
	_track_style.content_margin_bottom = 2.0
	_progress_track.add_theme_stylebox_override("panel", _track_style)

	var prog_clip: Control = _progress_track.get_node_or_null("ProgressClip") as Control
	if prog_clip == null:
		prog_clip = Control.new()
		prog_clip.name = "ProgressClip"
		prog_clip.clip_contents = true
		prog_clip.mouse_filter = Control.MOUSE_FILTER_IGNORE
		_progress_track.add_child(prog_clip)

	_progress_fill = prog_clip.get_node_or_null("ProgressFill") as TextureRect
	if _progress_fill == null:
		_progress_fill = TextureRect.new()
		_progress_fill.name = "ProgressFill"
		_progress_fill.mouse_filter = Control.MOUSE_FILTER_IGNORE
		prog_clip.add_child(_progress_fill)
	_progress_fill.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_progress_fill.stretch_mode = TextureRect.STRETCH_SCALE
	_progress_grad_tex = _make_linear_gradient_tex(
		Vector2(0.0, 0.5),
		Vector2(1.0, 0.5),
		PackedFloat32Array([0.0, 0.65, 1.0]),
		PackedColorArray([
			GameTheme.COL_AMBER_DARK,
			GameTheme.COL_AMBER,
			GameTheme.COL_AMBER_BRIGHT,
		]),
		128,
		16
	)
	_progress_fill.texture = _progress_grad_tex

	var hl: ColorRect = _progress_fill.get_node_or_null("ProgressHighlight") as ColorRect
	if hl == null:
		hl = ColorRect.new()
		hl.name = "ProgressHighlight"
		hl.anchor_left = 0.0
		hl.anchor_top = 0.0
		hl.anchor_right = 1.0
		hl.anchor_bottom = 0.0
		hl.offset_bottom = 2.0
		hl.mouse_filter = Control.MOUSE_FILTER_IGNORE
		hl.color = Color(1.0, 0.90, 0.68, 0.45)
		_progress_fill.add_child(hl)
