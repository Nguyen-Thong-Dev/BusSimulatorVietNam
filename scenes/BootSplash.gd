class_name BootSplash
extends Control

# Commercial Banana-3 Key-Art Boot Loader, 57-Shader Pre-Warmer & Reusable Scene Transition
# Thin Facade (v0.1.17 — ADR-0007): delegates to scenes/boot/{ShaderPrewarmer,
# ThreadedAssetQueue, LoadingSlideshowUI}.gd while preserving 100% pure-2D boot
# (0 Node3D, 0 SubViewport, 18 DC), < 50 ms Frame 1, 57/57 Forward Mobile shaders,
# 6-lane DataCatalog-driven asset loading, and BUG-V019-P2-01 root handover guard.

const _ShaderPrewarmerScript := preload("res://scenes/boot/ShaderPrewarmer.gd")
const _ThreadedAssetQueueScript := preload("res://scenes/boot/ThreadedAssetQueue.gd")
const _LoadingSlideshowUIScript := preload("res://scenes/boot/LoadingSlideshowUI.gd")

const BOOT_SPLASH_SCENE_PATH: String = "res://scenes/BootSplash.tscn"
const MAIN_MENU_SCENE_PATH: String = _ThreadedAssetQueueScript.MAIN_MENU_SCENE_PATH
const MAIN_SCENE_PATH: String = _ThreadedAssetQueueScript.MAIN_SCENE_PATH
const SHADER_ROAD_ASPHALT_PATH: String = _ShaderPrewarmerScript.SHADER_ROAD_ASPHALT_PATH
const SHADER_TERRAIN_SPLAT_PATH: String = _ShaderPrewarmerScript.SHADER_TERRAIN_SPLAT_PATH
const MAX_THREAD_WAIT_MSEC: int = _ThreadedAssetQueueScript.MAX_THREAD_WAIT_MSEC
const WARM_OR_HEADLESS_SHADER_BATCH_SIZE: int = _ShaderPrewarmerScript.WARM_OR_HEADLESS_SHADER_BATCH_SIZE
const COLD_SHADER_BATCH_SIZE: int = _ShaderPrewarmerScript.COLD_SHADER_BATCH_SIZE
const MAX_CONCURRENT_THREAD_LOADS: int = _ThreadedAssetQueueScript.MAX_CONCURRENT_THREAD_LOADS

const SLIDE_HOLD_SEC: float = _LoadingSlideshowUIScript.SLIDE_HOLD_SEC
const SLIDE_FADE_SEC: float = _LoadingSlideshowUIScript.SLIDE_FADE_SEC
const KEN_BURNS_MIN_SCALE: float = _LoadingSlideshowUIScript.KEN_BURNS_MIN_SCALE
const KEN_BURNS_MAX_SCALE: float = _LoadingSlideshowUIScript.KEN_BURNS_MAX_SCALE
const BOTTOM_STRIP_HEIGHT: float = _LoadingSlideshowUIScript.BOTTOM_STRIP_HEIGHT
const SLIDE_SPECS: Array[Dictionary] = _LoadingSlideshowUIScript.SLIDE_SPECS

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

# Directly exposed members preserved for audit/regression introspection parity
var _shader_catalog: Array[Material] = []
var _asset_queue: Array[String] = []
var _slide_textures: Dictionary = {}
var _emblem_tex: Texture2D = null

var _shader_prewarmer: _ShaderPrewarmerScript = null
var _asset_loader: _ThreadedAssetQueueScript = null
var _slideshow_ui: _LoadingSlideshowUIScript = null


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

	_shader_prewarmer = _ShaderPrewarmerScript.new()
	_asset_loader = _ThreadedAssetQueueScript.new()
	_slideshow_ui = _LoadingSlideshowUIScript.new()
	_slideshow_ui.setup(self)
	_slide_textures = _slideshow_ui.get_slide_textures()
	_emblem_tex = _slideshow_ui.get_emblem_texture()

	var vp: Viewport = get_viewport()
	if vp != null and not vp.size_changed.is_connected(_on_viewport_size_changed):
		vp.size_changed.connect(_on_viewport_size_changed)
	if not resized.is_connected(_on_viewport_size_changed):
		resized.connect(_on_viewport_size_changed)

	_stage = 0
	_progress = 0.0
	_transition_elapsed = 0.0
	_warmed_shader_count = 0
	_preloaded_asset_count = 0
	_is_cold_shader_cache = true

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
	if _slideshow_ui != null:
		_slideshow_ui.release()
		_slideshow_ui = null
	_slide_textures.clear()
	_emblem_tex = null
	_shader_prewarmer = null
	_asset_loader = null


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
	if _slideshow_ui != null:
		_slideshow_ui.update(dt)
	if _transition_mode and _stage >= 1:
		_transition_elapsed += dt

	match _stage:
		0:
			# Frame 1 has entered the tree and queued its pure-2D draw pass;
			# yield this frame to CADisplayLink/UIKit before touching shaders/assets.
			_stage = 1
		1:
			_prepare_boot_pipelines()
		2:
			_step_shader_prewarm()
		3:
			_step_asset_preload()
		4:
			_set_boot_status(_get_final_open_status_text(), 0.98)
			_stage = 5
		5:
			set_process(false)
			_transition_to_target_scene()
		_:
			set_process(false)


func _prepare_boot_pipelines() -> void:
	if _slideshow_ui != null:
		_slideshow_ui.warm_remaining_slide_textures()
	_warmed_shader_count = 0
	_preloaded_asset_count = 0

	var prof_state: Node = _get_root_autoload("ProfileState")
	var catalog: Node = _get_root_autoload("DataCatalog")

	if _transition_mode:
		_asset_queue = _asset_loader.build_transition_queue(_target_scene_path, prof_state, catalog)
		_set_boot_status(_tr(_transition_status_key, "Đang mở tuyến đường lái xe..."), 0.06)
		_stage = 3
		return

	_set_boot_status(_tr("boot_shader_check", "Đang kiểm tra bộ nhớ đệm đồ họa..."), 0.04)
	_is_cold_shader_cache = _detect_cold_shader_cache(prof_state)
	_shader_catalog = _shader_prewarmer.build_catalog(_is_cold_shader_cache)
	_asset_queue = _asset_loader.build_boot_queue(_target_scene_path, prof_state, catalog)
	_stage = 2


func _step_shader_prewarm() -> void:
	if _shader_prewarmer == null:
		_set_progress(maxf(_progress, 0.52))
		_stage = 3
		return

	var res: Dictionary = _shader_prewarmer.step()
	_warmed_shader_count = _shader_prewarmer.get_warmed_count()
	var total_shaders: int = int(res.get("total", 0))
	var shown_idx: int = int(res.get("shown_idx", _warmed_shader_count))
	var step_prog: float = float(res.get("progress", 0.52))

	if total_shaders > 0:
		_set_boot_status(
			_trf("boot_shader_warm", [shown_idx, total_shaders], "Đang làm ấm shader (%d/%d)..."),
			maxf(_progress, step_prog)
		)
	else:
		_set_progress(maxf(_progress, step_prog))

	if bool(res.get("done", false)):
		_asset_loader.reset_streaming_state()
		_stage = 3


func _step_asset_preload() -> void:
	if _asset_loader == null:
		_stage = 4
		return

	var res: Dictionary = _asset_loader.step(_transition_mode, _transition_elapsed, _min_display_sec)
	_preloaded_asset_count = _asset_loader.get_preloaded_asset_count()
	var total_assets: int = int(res.get("total", 0))
	var shown_idx: int = int(res.get("shown_idx", 0))
	var step_prog: float = float(res.get("progress", _progress))
	var is_done: bool = bool(res.get("done", false))

	if _transition_mode:
		_set_boot_status(_tr(_transition_status_key, "Đang mở tuyến đường lái xe..."), maxf(_progress, step_prog))
		if is_done:
			_stage = 4
		return

	if total_assets > 0:
		_set_boot_status(
			_trf("boot_assets", [shown_idx, total_assets], "Đang tải tài nguyên xe & bản đồ (%d/%d)..."),
			maxf(_progress, step_prog)
		)
	else:
		_set_progress(maxf(_progress, step_prog))

	if is_done:
		_stage = 4


func _transition_to_target_scene() -> void:
	var target_path: String = _target_scene_path if not _target_scene_path.is_empty() else _resolve_default_boot_target()
	var next_scene: PackedScene = _asset_loader.get_loaded_scene() if _asset_loader != null else null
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


func _release_preload_caches() -> void:
	if _asset_loader != null:
		_asset_loader.release()
	if _shader_prewarmer != null:
		_shader_prewarmer.release()
	_shader_catalog.clear()
	_asset_queue.clear()


func _detect_cold_shader_cache(prof_state: Node) -> bool:
	if prof_state != null:
		if prof_state.has_method("was_shader_cache_cold_on_boot"):
			return bool(prof_state.call("was_shader_cache_cold_on_boot"))
		if prof_state.has_method("ensure_shader_cache_version_currency"):
			return bool(prof_state.call("ensure_shader_cache_version_currency"))
	return true


func _resolve_default_boot_target() -> String:
	return MAIN_MENU_SCENE_PATH if ResourceLoader.exists(MAIN_MENU_SCENE_PATH) else MAIN_SCENE_PATH


func _get_final_open_status_text() -> String:
	if _transition_mode:
		return _tr(_transition_status_key, "Đang mở tuyến đường lái xe...")
	if _target_scene_path == MAIN_MENU_SCENE_PATH:
		return _tr("boot_open_menu", "Đang vào Gara chính...")
	return _tr("boot_open_map", "Đang mở tuyến đường lái xe...")


func _get_root_autoload(node_name: String) -> Node:
	var tree: SceneTree = get_tree()
	return tree.root.get_node_or_null(node_name) if (tree != null and tree.root != null) else null


func _on_viewport_size_changed() -> void:
	if _slideshow_ui != null:
		_slideshow_ui.apply_safe_area_layout()

func _set_boot_status(status_text: String, progress_value: float) -> void:
	_progress = clampf(progress_value, 0.0, 1.0)
	if _slideshow_ui != null:
		_slideshow_ui.set_status(status_text, _progress)

func _set_progress(progress_value: float) -> void:
	_progress = clampf(progress_value, 0.0, 1.0)
	if _slideshow_ui != null:
		_slideshow_ui.set_progress(_progress)

func _show_boot_error(error_text: String) -> void:
	if _slideshow_ui != null:
		_slideshow_ui.show_error(error_text)

func _tr(key: String, fallback: String) -> String:
	return _slideshow_ui.tr_text(key, fallback) if _slideshow_ui != null else fallback

func _trf(key: String, args: Array, fallback: String) -> String:
	if _slideshow_ui != null:
		return _slideshow_ui.tr_format(key, args, fallback)
	return fallback if args.is_empty() else (fallback % args)
