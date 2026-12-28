extends RefCounted

# Data-Driven World Asset Catalog Loader for Real-World Vietnam Map Engine v2 (v0.2.9, ADR-0007 / ADR-0008).
# Discovers and merges res://data/world_catalogs/*.json via PCK-safe ResourceLoader.list_directory()
# sorted by (priority ascending, filename ascending) so Base stays route-agnostic while route DLC .pck
# packs register their own GLB paths, DEM pads, colliders, VIS rules, and night lamps with zero code edits.

const CATALOGS_DIR: String = "res://data/world_catalogs"
const BASE_CATALOG_PATH: String = "res://data/world_catalogs/base_props.json"

static var _loaded: bool = false
static var _loaded_catalog_paths: PackedStringArray = PackedStringArray()
static var _asset_catalog: Dictionary = {}
static var _hero_glb_map: Dictionary = {}
static var _batch_glb_map: Dictionary = {}
static var _hero_pad_rules: Array = []
static var _building_keywords: PackedStringArray = PackedStringArray()
static var _no_collider_keywords: PackedStringArray = PackedStringArray()
static var _batch_skip_collider_keywords: PackedStringArray = PackedStringArray()
static var _bridge_river_vis_keywords: PackedStringArray = PackedStringArray()
static var _vis_range_overrides: Array = []
static var _vis_range_hero_rules: Array = []
static var _vis_range_batch_rules: Array = []
static var _custom_box_colliders: Array = []
static var _custom_cyl_colliders: Array = []
static var _hero_aabb_box_specs: Array = []
static var _hero_lamp_rules: Array = []


static func reload_catalogs(catalog_dir: String = CATALOGS_DIR) -> int:
	return reload(catalog_dir)


static func reload(catalog_dir: String = CATALOGS_DIR) -> int:
	clear_cache()
	var clean_dir: String = catalog_dir.strip_edges().trim_suffix("/")
	var paths: PackedStringArray = _list_json_files(clean_dir)
	var entries: Array[Dictionary] = []
	for path: String in paths:
		var doc: Dictionary = _load_json_dict(path)
		if doc.is_empty():
			continue
		entries.append({
			"path": path,
			"priority": int(doc.get("priority", 0)),
			"filename": path.get_file().to_lower(),
			"doc": doc,
		})
	entries.sort_custom(func(a: Dictionary, b: Dictionary) -> bool:
		var pa: int = int(a["priority"])
		var pb: int = int(b["priority"])
		return pa < pb if pa != pb else str(a["filename"]) < str(b["filename"])
	)
	var loaded_paths: Array[String] = []
	var bldg_kw: Array[String] = []; var bldg_seen: Dictionary = {}
	var nocol_kw: Array[String] = []; var nocol_seen: Dictionary = {}
	var bskip_kw: Array[String] = []; var bskip_seen: Dictionary = {}
	var brvis_kw: Array[String] = []; var brvis_seen: Dictionary = {}
	for entry: Dictionary in entries:
		loaded_paths.append(str(entry["path"]))
		var doc: Dictionary = entry["doc"] as Dictionary
		_merge_string_dict(_asset_catalog, doc.get("asset_catalog", null))
		_merge_string_dict(_hero_glb_map, doc.get("hero_glb_map", null))
		_merge_string_dict(_batch_glb_map, doc.get("batch_glb_map", null))
		_merge_keywords(bldg_kw, bldg_seen, doc.get("building_keywords", null))
		_merge_keywords(nocol_kw, nocol_seen, doc.get("no_collider_keywords", null))
		_merge_keywords(bskip_kw, bskip_seen, doc.get("batch_skip_collider_keywords", null))
		_merge_keywords(brvis_kw, brvis_seen, doc.get("bridge_river_vis_keywords", null))
	_loaded_catalog_paths = PackedStringArray(loaded_paths)
	_building_keywords = PackedStringArray(bldg_kw)
	_no_collider_keywords = PackedStringArray(nocol_kw)
	_batch_skip_collider_keywords = PackedStringArray(bskip_kw)
	_bridge_river_vis_keywords = PackedStringArray(brvis_kw)

	# Merge first-match rule arrays highest-priority catalog first (preserving exact internal order).
	var seen_pad: Dictionary = {}; var seen_vo: Dictionary = {}; var seen_vh: Dictionary = {}; var seen_vb: Dictionary = {}
	var seen_box: Dictionary = {}; var seen_cyl: Dictionary = {}; var seen_aabb: Dictionary = {}; var seen_lamp: Dictionary = {}
	for i: int in range(entries.size() - 1, -1, -1):
		var doc: Dictionary = entries[i]["doc"] as Dictionary
		_merge_float_rules(_hero_pad_rules, seen_pad, doc.get("hero_pad_rules", null))
		_merge_float_rules(_vis_range_overrides, seen_vo, doc.get("vis_range_overrides", null))
		_merge_float_rules(_vis_range_hero_rules, seen_vh, doc.get("vis_range_hero_rules", null))
		_merge_float_rules(_vis_range_batch_rules, seen_vb, doc.get("vis_range_batch_rules", null))
		_merge_box_colliders(_custom_box_colliders, seen_box, doc.get("custom_box_colliders", null))
		_merge_cyl_colliders(_custom_cyl_colliders, seen_cyl, doc.get("custom_cyl_colliders", null))
		_merge_aabb_specs(_hero_aabb_box_specs, seen_aabb, doc.get("hero_aabb_box_specs", null))
		_merge_lamp_rules(_hero_lamp_rules, seen_lamp, doc.get("hero_lamp_rules", null))

	_loaded = true
	return _loaded_catalog_paths.size()


static func clear_cache() -> void:
	_loaded = false
	_loaded_catalog_paths = PackedStringArray()
	_asset_catalog.clear(); _hero_glb_map.clear(); _batch_glb_map.clear()
	_hero_pad_rules.clear()
	_building_keywords = PackedStringArray(); _no_collider_keywords = PackedStringArray()
	_batch_skip_collider_keywords = PackedStringArray(); _bridge_river_vis_keywords = PackedStringArray()
	_vis_range_overrides.clear(); _vis_range_hero_rules.clear(); _vis_range_batch_rules.clear()
	_custom_box_colliders.clear(); _custom_cyl_colliders.clear()
	_hero_aabb_box_specs.clear(); _hero_lamp_rules.clear()


static func get_loaded_catalog_paths() -> PackedStringArray: _ensure_loaded(); return _loaded_catalog_paths
static func get_asset_catalog() -> Dictionary: _ensure_loaded(); return _asset_catalog
static func get_hero_glb_map() -> Dictionary: _ensure_loaded(); return _hero_glb_map
static func get_batch_glb_map() -> Dictionary: _ensure_loaded(); return _batch_glb_map
static func get_hero_pad_rules() -> Array: _ensure_loaded(); return _hero_pad_rules
static func get_building_keywords() -> PackedStringArray: _ensure_loaded(); return _building_keywords
static func get_no_collider_keywords() -> PackedStringArray: _ensure_loaded(); return _no_collider_keywords
static func get_batch_skip_collider_keywords() -> PackedStringArray: _ensure_loaded(); return _batch_skip_collider_keywords
static func get_bridge_river_vis_keywords() -> PackedStringArray: _ensure_loaded(); return _bridge_river_vis_keywords
static func get_vis_range_overrides() -> Array: _ensure_loaded(); return _vis_range_overrides
static func get_vis_range_hero_rules() -> Array: _ensure_loaded(); return _vis_range_hero_rules
static func get_vis_range_batch_rules() -> Array: _ensure_loaded(); return _vis_range_batch_rules
static func get_custom_box_colliders() -> Array: _ensure_loaded(); return _custom_box_colliders
static func get_custom_cyl_colliders() -> Array: _ensure_loaded(); return _custom_cyl_colliders
static func get_hero_aabb_box_specs() -> Array: _ensure_loaded(); return _hero_aabb_box_specs
static func get_hero_lamp_rules() -> Array: _ensure_loaded(); return _hero_lamp_rules


static func _ensure_loaded() -> void:
	if not _loaded:
		reload(CATALOGS_DIR)


static func _to_vec3(raw: Variant) -> Vector3:
	if raw is Vector3: return raw as Vector3
	if raw is Array and (raw as Array).size() >= 3:
		var a: Array = raw as Array
		return Vector3(float(a[0]), float(a[1]), float(a[2]))
	return Vector3.ZERO


static func _merge_string_dict(dst: Dictionary, raw: Variant) -> void:
	if not (raw is Dictionary): return
	for kv: Variant in (raw as Dictionary).keys():
		var k: String = str(kv).strip_edges(); var v: String = str((raw as Dictionary)[kv]).strip_edges()
		if not k.is_empty() and not v.is_empty(): dst[k] = v


static func _merge_keywords(dst: Array[String], seen: Dictionary, raw: Variant) -> void:
	if not (raw is Array): return
	for v: Variant in (raw as Array):
		var kw: String = str(v).strip_edges()
		if not kw.is_empty() and not seen.has(kw): seen[kw] = true; dst.append(kw)


static func _merge_float_rules(dst: Array, seen: Dictionary, raw: Variant) -> void:
	if not (raw is Array): return
	for rv: Variant in (raw as Array):
		if not (rv is Array) or (rv as Array).size() < 2: continue
		var a: Array = rv as Array; var k: String = str(a[0]).strip_edges()
		if k.is_empty() or seen.has(k): continue
		seen[k] = true; dst.append([k, float(a[1])])


static func _merge_box_colliders(dst: Array, seen: Dictionary, raw: Variant) -> void:
	if not (raw is Array): return
	for rv: Variant in (raw as Array):
		if not (rv is Array) or (rv as Array).size() < 2 or not ((rv as Array)[1] is Array): continue
		var k: String = str((rv as Array)[0]).strip_edges()
		if k.is_empty() or seen.has(k): continue
		var boxes: Array = []
		for bv: Variant in ((rv as Array)[1] as Array):
			if bv is Array and (bv as Array).size() >= 3:
				var b: Array = bv as Array
				boxes.append([str(b[0]), _to_vec3(b[1]), _to_vec3(b[2])])
		if not boxes.is_empty(): seen[k] = true; dst.append([k, boxes])


static func _merge_cyl_colliders(dst: Array, seen: Dictionary, raw: Variant) -> void:
	if not (raw is Array): return
	for rv: Variant in (raw as Array):
		if not (rv is Array) or (rv as Array).size() < 5: continue
		var a: Array = rv as Array; var k: String = str(a[0]).strip_edges()
		if k.is_empty() or seen.has(k): continue
		seen[k] = true; dst.append([k, str(a[1]), float(a[2]), float(a[3]), float(a[4])])


static func _merge_aabb_specs(dst: Array, seen: Dictionary, raw: Variant) -> void:
	if not (raw is Array): return
	for rv: Variant in (raw as Array):
		if not (rv is Array) or (rv as Array).size() < 2: continue
		var a: Array = rv as Array; var k: String = str(a[0]).strip_edges()
		if k.is_empty() or seen.has(k): continue
		seen[k] = true; dst.append([k, _to_vec3(a[1])])


static func _merge_lamp_rules(dst: Array, seen: Dictionary, raw: Variant) -> void:
	if not (raw is Array): return
	for rv: Variant in (raw as Array):
		if not (rv is Array) or (rv as Array).size() < 2 or not ((rv as Array)[1] is Array): continue
		var k: String = str((rv as Array)[0]).strip_edges()
		if k.is_empty() or seen.has(k): continue
		var offs: Array = []
		for ov: Variant in ((rv as Array)[1] as Array): offs.append(_to_vec3(ov))
		if not offs.is_empty(): seen[k] = true; dst.append([k, offs])


static func _load_json_dict(res_path: String) -> Dictionary:
	if res_path.is_empty() or not FileAccess.file_exists(res_path): return {}
	var f: FileAccess = FileAccess.open(res_path, FileAccess.READ)
	if f == null: return {}
	var raw_text: String = f.get_as_text(); f.close()
	var parser := JSON.new()
	if parser.parse(raw_text) != OK: return {}
	return parser.data as Dictionary if parser.data is Dictionary else {}


static func _list_json_files(dir_path: String) -> PackedStringArray:
	var clean_dir: String = dir_path.strip_edges().trim_suffix("/")
	if clean_dir.is_empty(): return PackedStringArray()
	var seen: Dictionary = {}; var collected: Array[String] = []
	if clean_dir.begins_with("res://"):
		_collect_json_from_res_loader(clean_dir, seen, collected)
	_collect_json_from_dir(clean_dir, clean_dir, seen, collected)
	if clean_dir.begins_with("res://"):
		var abs_dir: String = ProjectSettings.globalize_path(clean_dir).trim_suffix("/")
		if not abs_dir.is_empty() and abs_dir != clean_dir:
			_collect_json_from_dir(abs_dir, clean_dir, seen, collected)
	if clean_dir == CATALOGS_DIR and not seen.has(BASE_CATALOG_PATH) and FileAccess.file_exists(BASE_CATALOG_PATH):
		seen[BASE_CATALOG_PATH] = true; collected.append(BASE_CATALOG_PATH)
	collected.sort()
	return PackedStringArray(collected)


static func _collect_json_from_res_loader(res_dir: String, seen: Dictionary, out: Array[String]) -> void:
	for entry: String in ResourceLoader.list_directory(res_dir):
		if entry.is_empty() or entry.ends_with("/"): continue
		if entry.to_lower().ends_with(".json"):
			var lp: String = "%s/%s" % [res_dir, entry]
			if not seen.has(lp): seen[lp] = true; out.append(lp)


static func _collect_json_from_dir(scan_dir: String, logical_prefix: String, seen: Dictionary, out: Array[String]) -> void:
	if not scan_dir.begins_with("res://") and not DirAccess.dir_exists_absolute(scan_dir): return
	var da: DirAccess = DirAccess.open(scan_dir)
	if da == null or da.list_dir_begin() != OK: return
	var entry: String = da.get_next()
	while not entry.is_empty():
		if entry != "." and entry != ".." and not da.current_is_dir() and entry.to_lower().ends_with(".json"):
			var lp: String = "%s/%s" % [logical_prefix, entry]
			if not seen.has(lp): seen[lp] = true; out.append(lp)
		entry = da.get_next()
	da.list_dir_end()
