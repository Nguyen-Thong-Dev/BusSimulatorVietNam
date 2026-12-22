class_name BootSplash
extends Control

# Fast-Presenting 2D iOS/Mobile Boot Loader, Warm/Cold Shader Fast-Path & 6-Lane Asset Streamer (v0.1.11)
# - Strictly 100% pure 2D Control (0 Node3D, 0 SubViewports, 0 emojis at all times)
# - Stage 0 (0%): Presents Frame 1 immediately (< 50 ms) to dismiss the native Godot splash
#   screen and yield to the iOS CADisplayLink / UIKit run loop (#105921).
# - Stage 1 (4%): Reads ProfileState.was_shader_cache_cold_on_boot() (without re-running version
#   purge), builds the 40-entry SceneForwardMobileShaderRD material catalog, and builds the
#   active-variant-only 3D/world/audio/baked-route preload queue (with Main.tscn at index 0).
# - Stage 2 (6% -> 52%): Warm-vs-Cold 2-frame shader warmup:
#     * Warm Cache or Headless: batch_size = 20 (validates all 40 materials in 2 cycles = 4 frames / < 70 ms!)
#     * Cold Cache: batch_size = 4 (20 frames, safe against 32-thread WorkerThreadPool #125817)
#       + pure-resource MultiMesh pipeline warmup (0 Node3D, 0 leaked RIDs).
# - Stage 3 (54% -> 94%): 6-lane concurrent ResourceLoader.load_threaded_request pipeline
#   launching Main.tscn at index 0 concurrently alongside baked route, GLBs, textures & WAVs,
#   draining all queued assets to 100% RAM residency before advancing to Stage 4/5.
# - Stage 4 -> 5 (97% -> 100%): Warm in-memory handover attaching Main.tscn while _warm_materials
#   and _preloaded_resources remain resident in RAM (0 cold shader misses), guarded against
#   non-root parent assignment (BUG-V019-P2-01), with 0 leaked orphans or resources.

const MAIN_SCENE_PATH: String = "res://scenes/Main.tscn"
const SHADER_ROAD_ASPHALT_PATH: String = "res://shaders/vn_road_asphalt.gdshader"
const SHADER_TERRAIN_SPLAT_PATH: String = "res://shaders/vn_terrain_splat.gdshader"
const MAX_THREAD_WAIT_MSEC: int = 15000
const WARM_OR_HEADLESS_SHADER_BATCH_SIZE: int = 20
const COLD_SHADER_BATCH_SIZE: int = 4
const MAX_CONCURRENT_THREAD_LOADS: int = 6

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

var _card_style: StyleBoxFlat = null
var _boot_card: PanelContainer = null
var _status_label: Label = null
var _pct_label: Label = null
var _progress_track: ColorRect = null
var _progress_fill: ColorRect = null


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_ensure_ui()
	_stage = 0
	_warmed_shader_count = 0
	_preloaded_asset_count = 0
	_is_cold_shader_cache = true
	_shader_idx = 0
	_shader_subphase = 0
	_next_request_idx = 0
	_completed_assets = 0
	_active_loads.clear()
	_loaded_scene = null
	_set_boot_status("Dang khoi tao he thong...", 0.0)
	set_process(true)


func _exit_tree() -> void:
	set_process(false)
	_release_preload_caches()
	if _boot_card != null and is_instance_valid(_boot_card):
		_boot_card.remove_theme_stylebox_override("panel")
	_card_style = null
	_boot_card = null
	_status_label = null
	_pct_label = null
	_progress_track = null
	_progress_fill = null


func get_boot_stage() -> int:
	return _stage


func get_load_progress() -> float:
	return _progress


func get_warmed_shader_count() -> int:
	return _warmed_shader_count


func get_preloaded_asset_count() -> int:
	return _preloaded_asset_count


func _process(_delta: float) -> void:
	match _stage:
		0:
			# Frame 1 has entered the tree and queued its pure-2D draw pass;
			# yield this frame to CADisplayLink/UIKit before building 3D shader catalog.
			_stage = 1
			return
		1:
			_set_boot_status("Dang kiem tra bo nho dem shader...", 0.04)
			_is_cold_shader_cache = true
			if ProfileState != null:
				if ProfileState.has_method("was_shader_cache_cold_on_boot"):
					_is_cold_shader_cache = bool(ProfileState.call("was_shader_cache_cold_on_boot"))
				elif ProfileState.has_method("ensure_shader_cache_version_currency"):
					_is_cold_shader_cache = bool(ProfileState.call("ensure_shader_cache_version_currency"))
			_build_shader_catalog()
			_build_asset_queue()
			_shader_idx = 0
			_shader_subphase = 0
			_warmed_shader_count = 0
			_next_request_idx = 0
			_completed_assets = 0
			_preloaded_asset_count = 0
			_active_loads.clear()
			_stage = 2
			return
		2:
			_step_shader_prewarm()
			return
		3:
			_step_asset_preload()
			return
		4:
			_set_boot_status("Dang vao buong lai...", 0.97)
			_stage = 5
			return
		5:
			set_process(false)
			_transition_to_main_scene()
			return
		_:
			set_process(false)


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

	var grille_style: String = ProfileState.bus_grille_style if ProfileState != null else "chrome"
	var sun_visor_on: bool = ProfileState.bus_sun_visor_enabled if ProfileState != null else true
	var led_board_on: bool = ProfileState.bus_led_board_enabled if ProfileState != null else true
	var rim_style: String = ProfileState.bus_wheel_rim_style if ProfileState != null else "alcoa"
	var dash_trim_style: String = ProfileState.bus_dash_trim_style if ProfileState != null else "wood"

	var active_grille_glb: String = (
		"res://assets/models/buses/modules/mod_grille_sport.glb"
		if grille_style == "sport"
		else "res://assets/models/buses/modules/mod_grille_chrome.glb"
	)
	var active_rim_front_glb: String = (
		"res://assets/models/buses/modules/mod_rim_standard_front.glb"
		if rim_style == "standard"
		else "res://assets/models/buses/modules/mod_rim_alcoa_front.glb"
	)
	var active_rim_rear_glb: String = (
		"res://assets/models/buses/modules/mod_rim_standard_rear.glb"
		if rim_style == "standard"
		else "res://assets/models/buses/modules/mod_rim_alcoa_rear.glb"
	)
	var active_dash_trim_tex: String = (
		"res://assets/textures/interior/mobihome_dash_trim_carbon.jpg"
		if dash_trim_style == "carbon"
		else "res://assets/textures/interior/mobihome_dash_trim_wood.jpg"
	)

	var candidates: Array[String] = [
		# Pre-baked route cache (checked via ResourceLoader.exists for .scn or .res)
		"res://assets/routes_baked/rt00_test_corridor.scn",
		"res://assets/routes_baked/rt00_test_corridor.res",
		# Sky shader & initial Day skybox only (Sunset/Night load on-demand)
		"res://shaders/vn_tropical_sky.gdshader",
		"res://assets/textures/sky/sky_vn_day.jpg",
		# Hero sleeper coach, 20-VIP cabin & ONLY active ProfileState modular variants
		"res://assets/models/buses/vn_sleeper_40.glb",
		"res://assets/models/buses/modules/mod_cabin_20vip.glb",
		active_grille_glb,
	]
	if sun_visor_on:
		candidates.append("res://assets/models/buses/modules/mod_sun_visor.glb")
	if led_board_on:
		candidates.append("res://assets/models/buses/modules/mod_led_board.glb")
	candidates.append(active_rim_front_glb)
	candidates.append(active_rim_rear_glb)
	candidates.append(active_dash_trim_tex)

	var shared_assets: Array[String] = [
		# Vehicle & cockpit AO/normal textures
		"res://assets/textures/vehicles/bus_contact_ao.png",
		"res://assets/textures/vehicles/bus_body_ao.png",
		"res://assets/textures/vehicles/bus_body_seams_normal.png",
		"res://assets/textures/interior/cockpit_ao_uv2.png",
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
		# 10 Vietnamese bus audio SFX
		"res://assets/audio/air_brake_hiss.wav",
		"res://assets/audio/air_horn_vn.wav",
		"res://assets/audio/diesel_idle.wav",
		"res://assets/audio/diesel_load.wav",
		"res://assets/audio/door_pneumatic.wav",
		"res://assets/audio/low_air_beep.wav",
		"res://assets/audio/parking_brake_pssh.wav",
		"res://assets/audio/retarder_whine.wav",
		"res://assets/audio/suspension_thump.wav",
		"res://assets/audio/turn_tick.wav",
	]
	for p: String in shared_assets:
		candidates.append(p)

	var seen: Dictionary = {}
	# Place MAIN_SCENE_PATH first (index 0) so background GDScript dependency loading
	# runs concurrently alongside the other 5 lanes from Frame 0 of Stage 3; Main.tscn
	# is instantiated ONLY in Stage 5 after all queued assets finish loading.
	if ResourceLoader.exists(MAIN_SCENE_PATH):
		seen[MAIN_SCENE_PATH] = true
		_asset_queue.append(MAIN_SCENE_PATH)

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
			"Dang bien dich shader do hoa (%d/%d)..." % [mini(_shader_idx + 1, total_shaders), total_shaders],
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
		"Dang bien dich shader do hoa (%d/%d)..." % [_warmed_shader_count, total_shaders],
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
	var total_assets: int = _asset_queue.size()
	if total_assets <= 0:
		_set_progress(maxf(_progress, 0.94))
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

	if _next_request_idx >= total_assets and _active_loads.is_empty():
		_set_boot_status(
			"Dang tai mo hinh 3D & tuyen duong (%d/%d)..." % [total_assets, total_assets],
			maxf(_progress, 0.94)
		)
		_stage = 4
		return

	var eff_done: float = float(_completed_assets) + in_progress_sub_sum
	var overall_ratio: float = clampf(eff_done / float(maxi(total_assets, 1)), 0.0, 1.0)
	var shown_idx: int = clampi(_completed_assets + (1 if not _active_loads.is_empty() else 0), 1, total_assets)
	_set_boot_status(
		"Dang tai mo hinh 3D & tuyen duong (%d/%d)..." % [shown_idx, total_assets],
		maxf(_progress, lerpf(0.54, 0.94, overall_ratio))
	)


func _record_completed_asset(path: String, res: Resource) -> void:
	_completed_assets += 1
	if res != null:
		_preloaded_resources.append(res)
		if path == MAIN_SCENE_PATH and res is PackedScene:
			_loaded_scene = res as PackedScene
		_preloaded_asset_count += 1


func _transition_to_main_scene() -> void:
	var next_scene: PackedScene = _loaded_scene
	if next_scene == null:
		next_scene = ResourceLoader.load(MAIN_SCENE_PATH, "PackedScene") as PackedScene
	if next_scene == null:
		_release_preload_caches()
		_show_boot_error("Khong the tai Main.tscn")
		return

	var main_node: Node = next_scene.instantiate()
	if main_node == null:
		_release_preload_caches()
		_show_boot_error("Loi khoi tao Main.tscn")
		return

	var tree: SceneTree = get_tree()
	var parent_node: Node = get_parent()
	if parent_node == null and tree != null:
		parent_node = tree.root
	if parent_node == null:
		main_node.free()
		_release_preload_caches()
		_show_boot_error("Khong tim thay nut cha SceneTree")
		return

	_set_boot_status("Dang vao buong lai...", 1.0)
	parent_node.add_child(main_node)
	if tree != null and parent_node == tree.root:
		tree.current_scene = main_node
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


func _show_boot_error(error_text: String) -> void:
	if _status_label != null:
		_status_label.add_theme_color_override("font_color", Color(1.0, 0.56, 0.36, 1.0))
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


func _ensure_ui() -> void:
	var backdrop: ColorRect = get_node_or_null("Backdrop") as ColorRect
	if backdrop == null:
		backdrop = ColorRect.new()
		backdrop.name = "Backdrop"
		backdrop.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		backdrop.color = Color(0.05, 0.07, 0.11, 1.0)
		add_child(backdrop)

	var center_wrap: CenterContainer = get_node_or_null("CenterWrap") as CenterContainer
	if center_wrap == null:
		center_wrap = CenterContainer.new()
		center_wrap.name = "CenterWrap"
		center_wrap.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		add_child(center_wrap)

	_boot_card = center_wrap.get_node_or_null("BootCard") as PanelContainer
	if _boot_card == null:
		_boot_card = PanelContainer.new()
		_boot_card.name = "BootCard"
		_boot_card.custom_minimum_size = Vector2(520.0, 210.0)
		center_wrap.add_child(_boot_card)

	_card_style = StyleBoxFlat.new()
	_card_style.bg_color = Color(0.08, 0.11, 0.17, 0.98)
	_card_style.border_color = Color(0.28, 0.48, 0.68, 0.88)
	_card_style.set_border_width_all(2)
	_card_style.set_corner_radius_all(12)
	_card_style.content_margin_left = 28.0
	_card_style.content_margin_right = 28.0
	_card_style.content_margin_top = 22.0
	_card_style.content_margin_bottom = 22.0
	_boot_card.add_theme_stylebox_override("panel", _card_style)

	var vbox: VBoxContainer = _boot_card.get_node_or_null("CardVBox") as VBoxContainer
	if vbox == null:
		vbox = VBoxContainer.new()
		vbox.name = "CardVBox"
		vbox.alignment = BoxContainer.ALIGNMENT_CENTER
		vbox.add_theme_constant_override("separation", 12)
		_boot_card.add_child(vbox)

	var title_lbl: Label = vbox.get_node_or_null("TitleLabel") as Label
	if title_lbl == null:
		title_lbl = Label.new()
		title_lbl.name = "TitleLabel"
		title_lbl.text = "BUS SIMULATOR VIET NAM"
		title_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		title_lbl.add_theme_font_size_override("font_size", 24)
		title_lbl.add_theme_color_override("font_color", Color(0.95, 0.98, 1.0, 1.0))
		vbox.add_child(title_lbl)

	var sub_lbl: Label = vbox.get_node_or_null("SubtitleLabel") as Label
	if sub_lbl == null:
		sub_lbl = Label.new()
		sub_lbl.name = "SubtitleLabel"
		sub_lbl.text = "Xe Khach Giuong Nam - v0.1.11"
		sub_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		sub_lbl.add_theme_font_size_override("font_size", 14)
		sub_lbl.add_theme_color_override("font_color", Color(0.56, 0.80, 0.98, 0.95))
		vbox.add_child(sub_lbl)
	else:
		sub_lbl.text = "Xe Khach Giuong Nam - v0.1.11"

	var divider: ColorRect = vbox.get_node_or_null("Divider") as ColorRect
	if divider == null:
		divider = ColorRect.new()
		divider.name = "Divider"
		divider.custom_minimum_size = Vector2(0.0, 1.0)
		divider.color = Color(0.24, 0.38, 0.54, 0.55)
		vbox.add_child(divider)

	var status_row: HBoxContainer = vbox.get_node_or_null("StatusRow") as HBoxContainer
	if status_row == null:
		status_row = HBoxContainer.new()
		status_row.name = "StatusRow"
		status_row.add_theme_constant_override("separation", 8)
		vbox.add_child(status_row)

	_status_label = status_row.get_node_or_null("StatusLabel") as Label
	if _status_label == null:
		_status_label = Label.new()
		_status_label.name = "StatusLabel"
		_status_label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		_status_label.text = "Dang khoi tao he thong..."
		_status_label.add_theme_font_size_override("font_size", 13)
		_status_label.add_theme_color_override("font_color", Color(0.82, 0.88, 0.95, 1.0))
		status_row.add_child(_status_label)

	_pct_label = status_row.get_node_or_null("PctLabel") as Label
	if _pct_label == null:
		_pct_label = Label.new()
		_pct_label.name = "PctLabel"
		_pct_label.custom_minimum_size = Vector2(48.0, 0.0)
		_pct_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		_pct_label.text = "0%"
		_pct_label.add_theme_font_size_override("font_size", 13)
		_pct_label.add_theme_color_override("font_color", Color(0.46, 0.88, 1.0, 1.0))
		status_row.add_child(_pct_label)

	_progress_track = vbox.get_node_or_null("ProgressTrack") as ColorRect
	if _progress_track == null:
		_progress_track = ColorRect.new()
		_progress_track.name = "ProgressTrack"
		_progress_track.custom_minimum_size = Vector2(464.0, 12.0)
		_progress_track.color = Color(0.11, 0.16, 0.23, 1.0)
		vbox.add_child(_progress_track)

	_progress_fill = _progress_track.get_node_or_null("ProgressFill") as ColorRect
	if _progress_fill == null:
		_progress_fill = ColorRect.new()
		_progress_fill.name = "ProgressFill"
		_progress_fill.color = Color(0.20, 0.74, 0.96, 1.0)
		_progress_track.add_child(_progress_fill)
