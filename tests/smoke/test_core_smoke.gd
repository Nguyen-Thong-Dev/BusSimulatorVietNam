extends SceneTree

# Fast Core Smoke Suite (ADR-0007 Tier 1: tests/smoke/, target < 10s)
# Verifies all 8 studio autoloads, dynamic project.godot <-> dlc_manifest.json semver
# parity, DataCatalog content registry summary, ProfileState SAVE_VERSION == 3 &
# isolated OTA shader-cache currency purge, Localization VI/EN + format_vnd,
# UISfx 5 UI + 3 horn preview & MenuBgm 3 PROCESS_MODE_ALWAYS players, pure-2D BootSplash.tscn, and 0 orphan leaks.

const TMP_SC_ROOT: String = "user://test_v0117_smoke_sc"
const TMP_SC_CACHE_DIR: String = "user://test_v0117_smoke_sc/cache"
const TMP_SC_STAMP_FILE: String = "user://test_v0117_smoke_sc/shader_cache_version.txt"

var _passed: int = 0
var _failed: int = 0


func _check(label: String, cond: bool, detail: String = "") -> void:
	if cond:
		_passed += 1
		print("  [PASS] %s" % label)
	else:
		_failed += 1
		print("  [FAIL] %s :: %s" % [label, detail])


func _is_valid_semver(ver: String) -> bool:
	var clean: String = ver.strip_edges()
	if clean.is_empty():
		return false
	var core: String = clean.split("-")[0].split("+")[0]
	var parts: PackedStringArray = core.split(".")
	if parts.size() < 3:
		return false
	for p: String in parts:
		if p.is_empty() or not p.is_valid_int() or p.to_int() < 0:
			return false
	return true


func _read_project_version() -> String:
	var setting_ver: String = str(ProjectSettings.get_setting("application/config/version", "")).strip_edges()
	if not setting_ver.is_empty():
		return setting_ver
	var f: FileAccess = FileAccess.open("res://project.godot", FileAccess.READ)
	if f == null:
		return ""
	var in_app: bool = false
	var found: String = ""
	while not f.eof_reached():
		var line: String = f.get_line().strip_edges()
		if line.begins_with("[") and line.ends_with("]"):
			in_app = (line == "[application]")
			continue
		if in_app and line.begins_with("config/version="):
			found = line.substr("config/version=".length()).strip_edges().trim_prefix("\"").trim_suffix("\"")
			break
	f.close()
	return found


func _read_dlc_manifest_base_version() -> String:
	if not FileAccess.file_exists("res://dlc_manifest.json"):
		return ""
	var f: FileAccess = FileAccess.open("res://dlc_manifest.json", FileAccess.READ)
	if f == null:
		return ""
	var raw_text: String = f.get_as_text()
	f.close()
	var parser := JSON.new()
	if parser.parse(raw_text) != OK or not (parser.data is Dictionary):
		return ""
	return str((parser.data as Dictionary).get("base_version", "")).strip_edges()


func _remove_dir_recursive_abs(abs_dir: String) -> void:
	if abs_dir.is_empty() or not DirAccess.dir_exists_absolute(abs_dir):
		return
	var da: DirAccess = DirAccess.open(abs_dir)
	if da == null:
		return
	da.include_navigational = false
	da.include_hidden = true
	var subdirs: Array[String] = []
	var files: Array[String] = []
	if da.list_dir_begin() == OK:
		var entry: String = da.get_next()
		while not entry.is_empty():
			if entry != "." and entry != "..":
				var child_abs: String = abs_dir.path_join(entry)
				if da.current_is_dir():
					subdirs.append(child_abs)
				else:
					files.append(child_abs)
			entry = da.get_next()
		da.list_dir_end()
	for sub: String in subdirs:
		_remove_dir_recursive_abs(sub)
	for fp: String in files:
		DirAccess.remove_absolute(fp)
	DirAccess.remove_absolute(abs_dir)


func _count_3d_and_subviewport(node: Node, counts: Array[int]) -> void:
	if node == null:
		return
	if node is Node3D:
		counts[0] += 1
	if node is SubViewport:
		counts[1] += 1
	for child: Node in node.get_children():
		_count_3d_and_subviewport(child, counts)


func _initialize() -> void:
	call_deferred("_run_all")


func _run_all() -> void:
	var start_ms: int = Time.get_ticks_msec()
	print("=== BSVN CORE SMOKE SUITE (ADR-0007) ===")
	await process_frame
	var orphans_before: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))

	# 1. Verify all 8 core autoloads
	var autoload_names: Array[String] = [
		"EventBus",
		"GameConstants",
		"DataCatalog",
		"ProfileState",
		"DLCManager",
		"Localization",
		"UISfx",
		"MenuBgm",
	]
	var autoloads: Dictionary = {}
	var missing_autoloads: Array[String] = []
	for aname: String in autoload_names:
		var node: Node = root.get_node_or_null(aname)
		autoloads[aname] = node
		if node == null:
			missing_autoloads.append(aname)
	_check(
		"All 8 core autoloads registered and active",
		missing_autoloads.is_empty(),
		"missing=%s" % str(missing_autoloads)
	)

	var gc: Node = autoloads.get("GameConstants", null) as Node
	var dc: Node = autoloads.get("DataCatalog", null) as Node
	var ps: Node = autoloads.get("ProfileState", null) as Node
	var loc: Node = autoloads.get("Localization", null) as Node
	var uis: Node = autoloads.get("UISfx", null) as Node
	var bgm: Node = autoloads.get("MenuBgm", null) as Node

	# 2. Dynamic semver version parity between project.godot and dlc_manifest.json
	var cfg_ver: String = _read_project_version()
	var dlc_base_ver: String = _read_dlc_manifest_base_version()
	_check(
		"project.godot version is valid semver",
		_is_valid_semver(cfg_ver),
		"cfg_ver='%s'" % cfg_ver
	)
	_check(
		"project.godot version matches dlc_manifest.json base_version",
		not cfg_ver.is_empty() and cfg_ver == dlc_base_ver,
		"cfg_ver='%s' dlc_base_ver='%s'" % [cfg_ver, dlc_base_ver]
	)
	_check(
		"GameConstants budgets intact (350 DC, 150 MB base, 1.8 GiB DLC)",
		gc != null
		and int(gc.get("MAX_DRAW_CALLS_MOBILE")) == 350
		and int(gc.get("BASE_PACKAGE_TARGET_MB")) == 150
		and int(gc.get("DLC_MAX_PACK_BYTES")) == 1932735283,
		"constants mismatch"
	)

	# 3. DataCatalog registry summary & contract APIs
	var summary: Dictionary = dc.call("get_registry_summary") as Dictionary if (dc != null and dc.has_method("get_registry_summary")) else {}
	var bus_count: int = int(summary.get("bus_count", 0))
	var route_count: int = int(summary.get("route_count", 0))
	var has_economy: bool = bool(summary.get("has_economy", false))
	_check(
		"DataCatalog registry summary valid (bus_count>=1, route_count>=1, has_economy==true)",
		bus_count >= 1 and route_count >= 1 and has_economy,
		"summary=%s" % str(summary)
	)

	var def_bus: Dictionary = dc.call("get_default_bus") as Dictionary if (dc != null and dc.has_method("get_default_bus")) else {}
	var def_bus_id: String = str(def_bus.get("id", ""))
	_check(
		"DataCatalog.get_default_bus().id == vn_bluesky_45",
		def_bus_id == "vn_bluesky_45",
		"got='%s'" % def_bus_id
	)

	var preload_paths: PackedStringArray = dc.call("get_preload_asset_paths") as PackedStringArray if (dc != null and dc.has_method("get_preload_asset_paths")) else PackedStringArray()
	_check(
		"DataCatalog.get_preload_asset_paths().size() >= 4",
		preload_paths.size() >= 4,
		"size=%d" % preload_paths.size()
	)

	var baked_path: String = str(dc.call("get_route_baked_path", "rt00_test_corridor")) if (dc != null and dc.has_method("get_route_baked_path")) else ""
	_check(
		"DataCatalog.get_route_baked_path(rt00_test_corridor) ends with .scn",
		baked_path.begins_with("res://") and baked_path.ends_with(".scn"),
		"baked_path='%s'" % baked_path
	)

	# 4. ProfileState SAVE_VERSION == 3 & isolated OTA shader-cache currency purge
	var save_ver: int = int(ps.get("SAVE_VERSION")) if ps != null else -1
	_check("ProfileState.SAVE_VERSION == 3", save_ver == 3, "save_ver=%d" % save_ver)

	var abs_sc_root: String = ProjectSettings.globalize_path(TMP_SC_ROOT)
	var abs_sc_cache: String = ProjectSettings.globalize_path(TMP_SC_CACHE_DIR)
	_remove_dir_recursive_abs(abs_sc_root)
	DirAccess.make_dir_recursive_absolute(abs_sc_cache)

	var stale_file: String = TMP_SC_CACHE_DIR.path_join("stale_v0115.cache")
	var wf_cache: FileAccess = FileAccess.open(stale_file, FileAccess.WRITE)
	if wf_cache != null:
		wf_cache.store_string("stale_shader_pipeline_entry")
		wf_cache.close()
	var wf_stamp: FileAccess = FileAccess.open(TMP_SC_STAMP_FILE, FileAccess.WRITE)
	if wf_stamp != null:
		wf_stamp.store_string("0.1.15")
		wf_stamp.close()

	var pre_cache_cnt: int = int(ps.call("count_persisted_shader_cache_files", TMP_SC_CACHE_DIR)) if ps != null else -1
	var purged_first: bool = bool(ps.call("ensure_shader_cache_version_currency", cfg_ver, TMP_SC_CACHE_DIR, TMP_SC_STAMP_FILE)) if ps != null else false
	var post_cache_cnt: int = int(ps.call("count_persisted_shader_cache_files", TMP_SC_CACHE_DIR)) if ps != null else -1
	var purged_second: bool = bool(ps.call("ensure_shader_cache_version_currency", cfg_ver, TMP_SC_CACHE_DIR, TMP_SC_STAMP_FILE)) if ps != null else true

	var stamp_after: String = ""
	if FileAccess.file_exists(TMP_SC_STAMP_FILE):
		var rf_stamp: FileAccess = FileAccess.open(TMP_SC_STAMP_FILE, FileAccess.READ)
		if rf_stamp != null:
			stamp_after = rf_stamp.get_as_text().strip_edges()
			rf_stamp.close()

	_remove_dir_recursive_abs(abs_sc_root)
	var sc_cleaned: bool = not DirAccess.dir_exists_absolute(abs_sc_root)
	_check(
		"ProfileState isolated OTA shader-cache purge (0.1.15 -> current) & cleanup",
		pre_cache_cnt == 1 and purged_first and post_cache_cnt == 0 and (not purged_second) and stamp_after == cfg_ver and sc_cleaned,
		"pre=%d purged1=%s post=%d purged2=%s stamp='%s' cleaned=%s" % [
			pre_cache_cnt, str(purged_first), post_cache_cnt, str(purged_second), stamp_after, str(sc_cleaned)
		]
	)

	# 5. Localization VI/EN switching + format_vnd + UISfx 5 PROCESS_MODE_ALWAYS players
	var orig_lang: String = str(loc.call("get_language")) if loc != null else "vi"
	var vi_ok: bool = false
	var en_ok: bool = false
	var vnd_ok: bool = false
	if loc != null:
		loc.call("set_language", "vi", false)
		var vi_lbl: String = str(loc.call("t", "menu_free_mode"))
		vi_ok = (str(loc.call("get_language")) == "vi" and not vi_lbl.is_empty() and vi_lbl != "menu_free_mode")
		loc.call("set_language", "en", false)
		var en_lbl: String = str(loc.call("t", "menu_free_mode"))
		en_ok = (str(loc.call("get_language")) == "en" and en_lbl == "Free Mode")
		loc.call("set_language", orig_lang, false)
		var vnd_plain: String = str(loc.call("format_vnd", 25000000, false))
		var vnd_sym: String = str(loc.call("format_vnd", 25000000, true))
		var vnd_neg: String = str(loc.call("format_vnd", -1500, false))
		vnd_ok = (vnd_plain == "25.000.000" and vnd_sym.begins_with("25.000.000 ") and vnd_neg == "-1.500")
	_check(
		"Localization VI/EN runtime switch & format_vnd formatting",
		vi_ok and en_ok and vnd_ok,
		"vi=%s en=%s vnd=%s" % [str(vi_ok), str(en_ok), str(vnd_ok)]
	)

	var uis_stream_cnt: int = int(uis.call("get_loaded_ui_stream_count")) if uis != null else 0
	var uis_horn_cnt: int = int(uis.call("get_loaded_horn_preview_count")) if (uis != null and uis.has_method("get_loaded_horn_preview_count")) else 0
	var uis_players_ok: int = 0
	var uis_all_always: bool = (uis != null and uis.process_mode == Node.PROCESS_MODE_ALWAYS)
	if uis != null:
		for ch: Node in uis.get_children():
			if ch is AudioStreamPlayer:
				uis_players_ok += 1
				if ch.process_mode != Node.PROCESS_MODE_ALWAYS:
					uis_all_always = false
	_check(
		"UISfx 5/5 UI + 3/3 horn preview streams & 8 AudioStreamPlayers with PROCESS_MODE_ALWAYS",
		uis_stream_cnt == 5 and uis_horn_cnt == 3 and uis_players_ok == 8 and uis_all_always,
		"streams=%d horns=%d players=%d always=%s" % [uis_stream_cnt, uis_horn_cnt, uis_players_ok, str(uis_all_always)]
	)

	var bgm_tracks: int = int(bgm.call("get_loaded_track_count")) if bgm != null else 0
	var bgm_players: int = int(bgm.call("get_player_count")) if bgm != null else 0
	var bgm_always: bool = (bgm != null and bgm.process_mode == Node.PROCESS_MODE_ALWAYS)
	_check(
		"MenuBgm 3/3 OGG tracks & 3 AudioStreamPlayers with PROCESS_MODE_ALWAYS (silent cold start)",
		bgm_tracks == 3 and bgm_players == 3 and bgm_always and not bool(bgm.call("is_in_menu")),
		"tracks=%d players=%d always=%s in_menu=%s" % [bgm_tracks, bgm_players, str(bgm_always), str(bgm.call("is_in_menu")) if bgm != null else "null"]
	)

	# 6. BootSplash.tscn pure-2D instantiation (0 Node3D, 0 SubViewport) & 0 orphan leaks
	var orphans_pre_splash: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	var splash_ps: PackedScene = load("res://scenes/BootSplash.tscn") as PackedScene
	var splash_loaded: bool = (splash_ps != null)
	var splash_ready_ok: bool = false
	var counts: Array[int] = [-1, -1]
	if splash_ps != null:
		var splash_inst: Node = splash_ps.instantiate()
		if splash_inst != null:
			root.add_child(splash_inst)
			await process_frame
			counts = [0, 0]
			_count_3d_and_subviewport(splash_inst, counts)
			splash_ready_ok = (
				splash_inst.has_method("get_boot_stage")
				and splash_inst.get("_slideshow_ui") != null
				and splash_inst.find_child("SubtitleLabel", true, false) != null
			)
			splash_inst.set_process(false)
			root.remove_child(splash_inst)
			splash_inst.queue_free()
			splash_inst = null
			for _i: int in range(3):
				await process_frame
	splash_ps = null
	var orphans_post_splash: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	_check(
		"BootSplash.tscn instantiates pure-2D (0 Node3D, 0 SubViewport), builds UI & frees with 0 orphans",
		splash_loaded and splash_ready_ok and counts[0] == 0 and counts[1] == 0 and (orphans_post_splash - orphans_pre_splash == 0),
		"loaded=%s ready_ok=%s node3d=%d subvp=%d orphan_delta=%d" % [
			str(splash_loaded), str(splash_ready_ok), counts[0], counts[1], orphans_post_splash - orphans_pre_splash
		]
	)

	# Clear autoload refs before final leak delta check
	gc = null
	dc = null
	ps = null
	loc = null
	uis = null
	bgm = null
	autoloads.clear()
	await process_frame

	var orphans_after: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	var orphan_delta: int = orphans_after - orphans_before
	_check(
		"Zero total leaked orphan nodes on exit",
		orphan_delta == 0,
		"before=%d after=%d delta=%d" % [orphans_before, orphans_after, orphan_delta]
	)

	var elapsed_ms: int = Time.get_ticks_msec() - start_ms
	print("  [INFO] Core Smoke elapsed: %d ms" % elapsed_ms)
	print("=== BSVN CORE SMOKE SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
	quit(0 if _failed == 0 else 1)
