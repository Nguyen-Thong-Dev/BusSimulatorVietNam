extends RefCounted

# 6-Lane Concurrent Threaded Asset Preloader (v0.1.17 — ADR-0007 BootSplash Submodule)
# - Merges DataCatalog.get_preload_asset_paths() dynamically with target scene at index 0,
#   MainMenu.tscn, Main.tscn, and core UI/audio/sky/prop/world textures (deduplicated).
# - Drives up to 6 concurrent ResourceLoader.load_threaded_request lanes with timeout guard
#   and deterministic synchronous fallback, retaining preloaded resources until handover cleanup.

const MAIN_MENU_SCENE_PATH: String = "res://scenes/MainMenu.tscn"
const MAIN_SCENE_PATH: String = "res://scenes/Main.tscn"
const MAX_THREAD_WAIT_MSEC: int = 15000
const MAX_CONCURRENT_THREAD_LOADS: int = 6

const FALLBACK_BUS_ROUTE_ASSETS: Array[String] = [
	"res://assets/models/buses/vn_bluesky_45.glb",
	"res://assets/textures/liveries/vn_bluesky_45_default.png",
	"res://assets/textures/vehicles/bus_contact_ao.png",
	"res://assets/routes_baked/rt00_test_corridor.scn",
	"res://assets/routes_baked/rt00_test_corridor.res",
]

const CORE_AUDIO_ASSETS: Array[String] = [
	# Engine v4 (16 real-sample OGGs)
	"res://assets/audio/engine_rpm_0600_idle.ogg",
	"res://assets/audio/engine_rpm_0850.ogg",
	"res://assets/audio/engine_rpm_1150.ogg",
	"res://assets/audio/engine_rpm_1500.ogg",
	"res://assets/audio/engine_rpm_1900.ogg",
	"res://assets/audio/engine_rpm_2200.ogg",
	"res://assets/audio/load_rpm_0600.ogg",
	"res://assets/audio/load_rpm_0900.ogg",
	"res://assets/audio/load_rpm_1250.ogg",
	"res://assets/audio/load_rpm_1650.ogg",
	"res://assets/audio/load_rpm_2050.ogg",
	"res://assets/audio/engine_brake_decel.ogg",
	"res://assets/audio/turbo_spool.ogg",
	"res://assets/audio/turbo_flutter.ogg",
	"res://assets/audio/engine_start.ogg",
	"res://assets/audio/engine_stop.ogg",
	# 3 Distinct Real Horns, Wipers & 1P/3P Monsoon Rain (7 OGGs)
	"res://assets/audio/horn_air.ogg",
	"res://assets/audio/horn_ngan.ogg",
	"res://assets/audio/horn_city.ogg",
	"res://assets/audio/wiper_up.ogg",
	"res://assets/audio/wiper_down.ogg",
	"res://assets/audio/rain_exterior_3p.ogg",
	"res://assets/audio/rain_interior_1p.ogg",
	# Preserved Coach Pneumatic, Retarder, Cabin & Collision SFX (9 WAVs)
	"res://assets/audio/retarder_whine.wav",
	"res://assets/audio/air_brake_hiss.wav",
	"res://assets/audio/parking_brake_pssh.wav",
	"res://assets/audio/door_pneumatic.wav",
	"res://assets/audio/luggage_latch.wav",
	"res://assets/audio/suspension_thump.wav",
	"res://assets/audio/low_air_beep.wav",
	"res://assets/audio/turn_tick.wav",
	"res://assets/audio/collision_impact.wav",
]

const SKY_TEX_DAY_EXR_PATH: String = "res://assets/textures/sky/sky_vn_day.exr"
const SKY_TEX_DAY_JPG_PATH: String = "res://assets/textures/sky/sky_vn_day.jpg"

const CORE_SKY_ASSETS: Array[String] = [
	"res://shaders/vn_tropical_sky.gdshader",
]

const CORE_PROP_ASSETS: Array[String] = [
	"res://assets/models/props/prop_palm_tree.glb",
	"res://assets/models/props/prop_street_lamp.glb",
	"res://assets/models/props/prop_terminal_canopy.glb",
	"res://assets/models/props/prop_qcvn_sign_curve.glb",
	"res://assets/models/props/prop_qcvn_sign_steep.glb",
	"res://assets/models/props/prop_convex_mirror.glb",
	"res://assets/models/props/prop_slalom_cone.glb",
]

const CORE_WORLD_TEXTURE_ASSETS: Array[String] = [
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

var _target_scene_path: String = ""
var _asset_queue: Array[String] = []
var _preloaded_resources: Array[Resource] = []
var _next_request_idx: int = 0
var _completed_assets: int = 0
var _preloaded_asset_count: int = 0
var _active_loads: Array[Dictionary] = []
var _loaded_scene: PackedScene = null


func reset_streaming_state() -> void:
	_next_request_idx = 0
	_completed_assets = 0
	_preloaded_asset_count = 0
	_active_loads.clear()
	_loaded_scene = null


func build_boot_queue(
	target_scene_path: String,
	profile_state: Node = null,
	data_catalog: Node = null
) -> Array[String]:
	release()
	reset_streaming_state()
	_target_scene_path = target_scene_path.strip_edges()

	var seen: Dictionary = {}
	# Place target scene (MainMenu.tscn on normal boot) at index 0 so dependency loading
	# runs concurrently alongside the other 5 lanes from Frame 0 of Stage 3.
	_enqueue_if_loadable(_target_scene_path, seen)

	var candidates: Array[String] = [
		MAIN_MENU_SCENE_PATH,
		MAIN_SCENE_PATH,
		GameTheme.TEX_GARAGE_BG_PATH,
		GameTheme.TEX_STEERING_WHEEL_PATH,
	]

	var catalog_paths: PackedStringArray = _collect_catalog_preload_paths(data_catalog)
	if not catalog_paths.is_empty():
		for path: String in catalog_paths:
			candidates.append(path)
			if path.ends_with(".scn"):
				candidates.append(path.trim_suffix(".scn") + ".res")
	else:
		candidates.append_array(FALLBACK_BUS_ROUTE_ASSETS)

	candidates.append_array(CORE_AUDIO_ASSETS)
	candidates.append_array(CORE_SKY_ASSETS)
	candidates.append(SKY_TEX_DAY_EXR_PATH if ResourceLoader.exists(SKY_TEX_DAY_EXR_PATH) else SKY_TEX_DAY_JPG_PATH)
	candidates.append_array(CORE_PROP_ASSETS)
	candidates.append_array(CORE_WORLD_TEXTURE_ASSETS)

	_append_profile_livery(candidates, profile_state)

	for path: String in candidates:
		_enqueue_if_loadable(path, seen)

	return _asset_queue


func build_transition_queue(
	target_scene_path: String,
	profile_state: Node = null,
	data_catalog: Node = null
) -> Array[String]:
	release()
	reset_streaming_state()
	_target_scene_path = target_scene_path.strip_edges()

	var seen: Dictionary = {}
	_enqueue_if_loadable(_target_scene_path, seen)

	var candidates: Array[String] = []
	var catalog: Node = _resolve_catalog(data_catalog)

	if _target_scene_path == MAIN_SCENE_PATH:
		var active_route_id: String = _read_profile_string(profile_state, "active_route_id")
		if catalog != null and not active_route_id.is_empty() and catalog.has_method("get_route_baked_path"):
			var baked_path: String = str(catalog.call("get_route_baked_path", active_route_id)).strip_edges()
			if not baked_path.is_empty():
				candidates.append(baked_path)
				if baked_path.ends_with(".scn"):
					candidates.append(baked_path.trim_suffix(".scn") + ".res")

		var catalog_paths: PackedStringArray = _collect_catalog_preload_paths(catalog)
		if not catalog_paths.is_empty():
			for path: String in catalog_paths:
				candidates.append(path)
				if path.ends_with(".scn"):
					candidates.append(path.trim_suffix(".scn") + ".res")
		else:
			candidates.append_array(FALLBACK_BUS_ROUTE_ASSETS)

		_append_profile_livery(candidates, profile_state)
	elif _target_scene_path == MAIN_MENU_SCENE_PATH:
		candidates.append(GameTheme.TEX_GARAGE_BG_PATH)
		var bus_dict: Dictionary = _resolve_active_bus_dict(catalog, profile_state)
		var bus_glb: String = str(bus_dict.get("glb_path", "")).strip_edges()
		if not bus_glb.is_empty():
			candidates.append(bus_glb)
		else:
			candidates.append("res://assets/models/buses/vn_bluesky_45.glb")
		var def_liv: String = str(bus_dict.get("default_livery_path", "")).strip_edges()
		if not def_liv.is_empty():
			candidates.append(def_liv)

	for path: String in candidates:
		_enqueue_if_loadable(path, seen)

	return _asset_queue


func get_asset_queue() -> Array[String]:
	return _asset_queue


func get_preloaded_asset_count() -> int:
	return _preloaded_asset_count


func get_loaded_scene() -> PackedScene:
	return _loaded_scene


func step(
	transition_mode: bool,
	transition_elapsed: float,
	min_display_sec: float
) -> Dictionary:
	var is_headless: bool = (DisplayServer.get_name() == "headless")
	var eff_min_sec: float = 0.0 if (not transition_mode or is_headless) else min_display_sec
	var total_assets: int = _asset_queue.size()

	if total_assets <= 0:
		if transition_mode and eff_min_sec > 0.001 and transition_elapsed < eff_min_sec:
			var t_ratio: float = clampf(transition_elapsed / eff_min_sec, 0.0, 1.0)
			return {
				"done": false,
				"progress": lerpf(0.06, 0.96, t_ratio),
				"shown_idx": 0,
				"total": 0,
			}
		return {
			"done": true,
			"progress": 0.96 if transition_mode else 0.94,
			"shown_idx": 0,
			"total": 0,
		}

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

	if transition_mode:
		var time_ratio: float = 1.0 if eff_min_sec <= 0.001 else clampf(transition_elapsed / eff_min_sec, 0.0, 1.0)
		var display_ratio: float = minf(asset_ratio, time_ratio)
		var done_transition: bool = (all_loads_done and transition_elapsed >= eff_min_sec)
		return {
			"done": done_transition,
			"progress": 0.96 if done_transition else lerpf(0.06, 0.96, display_ratio),
			"shown_idx": _completed_assets,
			"total": total_assets,
		}

	if all_loads_done:
		return {
			"done": true,
			"progress": 0.94,
			"shown_idx": total_assets,
			"total": total_assets,
		}

	var shown_idx: int = clampi(_completed_assets + (1 if not _active_loads.is_empty() else 0), 1, total_assets)
	return {
		"done": false,
		"progress": lerpf(0.54, 0.94, asset_ratio),
		"shown_idx": shown_idx,
		"total": total_assets,
	}


func release() -> void:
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
	_asset_queue.clear()


func _record_completed_asset(path: String, res: Resource) -> void:
	_completed_assets += 1
	if res != null:
		_preloaded_resources.append(res)
		if path == _target_scene_path and res is PackedScene:
			_loaded_scene = res as PackedScene
		_preloaded_asset_count += 1


func _enqueue_if_loadable(raw_path: String, seen: Dictionary) -> void:
	var path: String = raw_path.strip_edges()
	if path.is_empty() or not path.begins_with("res://") or seen.has(path):
		return
	if ResourceLoader.exists(path):
		seen[path] = true
		_asset_queue.append(path)


func _resolve_catalog(data_catalog: Node) -> Node:
	if data_catalog != null and is_instance_valid(data_catalog):
		return data_catalog
	var loop: MainLoop = Engine.get_main_loop()
	if loop is SceneTree:
		var tree: SceneTree = loop as SceneTree
		if tree.root != null:
			return tree.root.get_node_or_null("DataCatalog")
	return null


func _collect_catalog_preload_paths(data_catalog: Node) -> PackedStringArray:
	var catalog: Node = _resolve_catalog(data_catalog)
	if catalog == null or not catalog.has_method("get_preload_asset_paths"):
		return PackedStringArray()
	var raw_paths: Variant = catalog.call("get_preload_asset_paths")
	if raw_paths is PackedStringArray:
		return raw_paths as PackedStringArray
	if raw_paths is Array:
		var out: Array[String] = []
		for item: Variant in (raw_paths as Array):
			out.append(str(item))
		return PackedStringArray(out)
	return PackedStringArray()


func _resolve_active_bus_dict(catalog: Node, profile_state: Node) -> Dictionary:
	if catalog == null:
		return {}
	var active_bus_id: String = _read_profile_string(profile_state, "active_bus_id")
	if not active_bus_id.is_empty() and catalog.has_method("get_bus_by_id"):
		var raw_bus: Variant = catalog.call("get_bus_by_id", active_bus_id)
		if raw_bus is Dictionary and not (raw_bus as Dictionary).is_empty():
			return raw_bus as Dictionary
	if catalog.has_method("get_default_bus"):
		var raw_def: Variant = catalog.call("get_default_bus")
		if raw_def is Dictionary:
			return raw_def as Dictionary
	return {}


func _append_profile_livery(candidates: Array[String], profile_state: Node) -> void:
	var prof_livery: String = _read_profile_string(profile_state, "active_livery_path")
	if prof_livery.begins_with("res://") and ResourceLoader.exists(prof_livery):
		candidates.append(prof_livery)


func _read_profile_string(profile_state: Node, prop_name: String) -> String:
	if profile_state == null:
		return ""
	var raw_val: Variant = profile_state.get(prop_name)
	return str(raw_val).strip_edges() if raw_val != null else ""
