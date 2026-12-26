extends RefCounted

# Data-Driven Route Manifest Registry (ADR-0007)
# Loads res://data/routes.json plus optional extra manifests under res://data/route_manifests/*.json
# (distinct from route spline detail files in res://data/routes/<route_id>.json).
# Deduplicates and overrides entries deterministically by "id".

const PRIMARY_MANIFEST_PATH: String = "res://data/routes.json"
const EXTRA_MANIFESTS_DIR: String = "res://data/route_manifests"
const ROUTE_DETAILS_DIR: String = "res://data/routes"

var _meta: Dictionary = {}
var _ordered_ids: Array[String] = []
var _by_id: Dictionary = {}


func reload(
	primary_path: String = PRIMARY_MANIFEST_PATH,
	extra_dir: String = EXTRA_MANIFESTS_DIR
) -> void:
	_meta.clear()
	_ordered_ids.clear()
	_by_id.clear()

	var clean_primary: String = primary_path.strip_edges()
	if not clean_primary.is_empty():
		_ingest_manifest(clean_primary, true)

	var extra_files: PackedStringArray = _list_json_files(extra_dir)
	for manifest_path: String in extra_files:
		if manifest_path == clean_primary:
			continue
		_ingest_manifest(manifest_path, false)


func get_all() -> Array[Dictionary]:
	var out: Array[Dictionary] = []
	for route_id: String in _ordered_ids:
		var raw: Variant = _by_id.get(route_id, null)
		if raw is Dictionary:
			out.append((raw as Dictionary).duplicate(true))
	return out


func get_by_id(id: String) -> Dictionary:
	var clean_id: String = id.strip_edges()
	if clean_id.is_empty() or not _by_id.has(clean_id):
		return {}
	var raw: Variant = _by_id.get(clean_id, null)
	return (raw as Dictionary).duplicate(true) if raw is Dictionary else {}


func load_detail(route_id: String) -> Dictionary:
	var clean_id: String = route_id.strip_edges()
	if not _is_safe_route_id(clean_id):
		return {}

	var route_dict: Dictionary = get_by_id(clean_id)
	if not route_dict.is_empty():
		var raw_detail_path: Variant = route_dict.get("detail_path", "")
		if raw_detail_path is String:
			var manifest_detail_path: String = (raw_detail_path as String).strip_edges()
			if _is_safe_res_path(manifest_detail_path) and FileAccess.file_exists(manifest_detail_path):
				var from_manifest: Dictionary = _load_json_dict(manifest_detail_path)
				if not from_manifest.is_empty():
					return from_manifest

	return _load_json_dict("%s/%s.json" % [ROUTE_DETAILS_DIR, clean_id])


func get_baked_cache_path(route_id: String) -> String:
	var clean_id: String = route_id.strip_edges()
	if not _is_safe_route_id(clean_id):
		return ""

	var route_dict: Dictionary = get_by_id(clean_id)
	if not route_dict.is_empty():
		var raw_baked: Variant = route_dict.get("baked_cache_path", "")
		if raw_baked is String:
			var manifest_baked: String = (raw_baked as String).strip_edges()
			if _is_safe_res_path(manifest_baked):
				return manifest_baked

	return "%s/%s.scn" % [GameConstants.BAKED_ROUTE_CACHE_DIR, clean_id]


func collect_preload_paths() -> PackedStringArray:
	var seen: Dictionary = {}
	var collected: Array[String] = []
	for route_id: String in _ordered_ids:
		var baked_path: String = get_baked_cache_path(route_id)
		if not _is_safe_res_path(baked_path):
			continue
		if seen.has(baked_path):
			continue
		if _asset_exists(baked_path):
			seen[baked_path] = true
			collected.append(baked_path)
	return PackedStringArray(collected)


func to_catalog_dict() -> Dictionary:
	var out: Dictionary = _meta.duplicate(true)
	var raw_list: Array = []
	for route_id: String in _ordered_ids:
		var raw: Variant = _by_id.get(route_id, null)
		if raw is Dictionary:
			raw_list.append((raw as Dictionary).duplicate(true))
	out["routes"] = raw_list
	return out


func count() -> int:
	return _ordered_ids.size()


func _ingest_manifest(res_path: String, capture_meta: bool) -> void:
	var parsed: Variant = _load_json_variant(res_path)
	if parsed == null:
		return

	if parsed is Dictionary:
		var d: Dictionary = parsed as Dictionary
		var raw_list: Variant = d.get("routes", null)
		if raw_list is Array:
			if capture_meta:
				for key: Variant in d.keys():
					var key_str: String = str(key)
					if key_str != "routes":
						_meta[key_str] = d[key]
			for item: Variant in (raw_list as Array):
				if item is Dictionary:
					_register_entry(item as Dictionary)
		elif d.has("id"):
			_register_entry(d)
	elif parsed is Array:
		for item: Variant in (parsed as Array):
			if item is Dictionary:
				_register_entry(item as Dictionary)


func _register_entry(entry: Dictionary) -> void:
	var raw_id: Variant = entry.get("id", "")
	if not (raw_id is String):
		return
	var route_id: String = (raw_id as String).strip_edges()
	if not _is_safe_route_id(route_id):
		return
	var normalized: Dictionary = entry.duplicate(true)
	normalized["id"] = route_id
	if not _by_id.has(route_id):
		_ordered_ids.append(route_id)
	_by_id[route_id] = normalized


func _is_safe_route_id(clean_id: String) -> bool:
	if clean_id.is_empty():
		return false
	if clean_id.contains("..") or clean_id.contains("/") or clean_id.contains("\\"):
		return false
	return true


func _is_safe_res_path(path: String) -> bool:
	if path.is_empty() or path.contains("..") or path.contains("\\"):
		return false
	return path.begins_with("res://") or path.begins_with("user://")


func _asset_exists(path: String) -> bool:
	return ResourceLoader.exists(path) or FileAccess.file_exists(path)


func _load_json_dict(res_path: String) -> Dictionary:
	var parsed: Variant = _load_json_variant(res_path)
	return parsed as Dictionary if parsed is Dictionary else {}


func _load_json_variant(res_path: String) -> Variant:
	if res_path.is_empty() or not FileAccess.file_exists(res_path):
		return null
	var f: FileAccess = FileAccess.open(res_path, FileAccess.READ)
	if f == null:
		return null
	var raw_text: String = f.get_as_text()
	f.close()
	var parser := JSON.new()
	if parser.parse(raw_text) != OK:
		return null
	return parser.data


func _list_json_files(dir_path: String) -> PackedStringArray:
	var clean_dir: String = dir_path.strip_edges().trim_suffix("/")
	if clean_dir.is_empty():
		return PackedStringArray()

	var seen: Dictionary = {}
	var collected: Array[String] = []
	if clean_dir.begins_with("res://"):
		_collect_json_from_res_loader(clean_dir, seen, collected)
	_collect_json_from_dir(clean_dir, clean_dir, seen, collected)

	if clean_dir.begins_with("res://"):
		var abs_dir: String = ProjectSettings.globalize_path(clean_dir).trim_suffix("/")
		if not abs_dir.is_empty() and abs_dir != clean_dir:
			_collect_json_from_dir(abs_dir, clean_dir, seen, collected)

	collected.sort()
	return PackedStringArray(collected)


func _collect_json_from_res_loader(
	res_dir: String,
	seen: Dictionary,
	out: Array[String]
) -> void:
	for entry: String in ResourceLoader.list_directory(res_dir):
		if entry.is_empty() or entry.ends_with("/"):
			continue
		if entry.to_lower().ends_with(".json"):
			var logical_path: String = "%s/%s" % [res_dir, entry]
			if not seen.has(logical_path):
				seen[logical_path] = true
				out.append(logical_path)


func _collect_json_from_dir(
	scan_dir: String,
	logical_prefix: String,
	seen: Dictionary,
	out: Array[String]
) -> void:
	if not scan_dir.begins_with("res://") and not DirAccess.dir_exists_absolute(scan_dir):
		return
	var da: DirAccess = DirAccess.open(scan_dir)
	if da == null:
		return
	if da.list_dir_begin() != OK:
		return
	var entry: String = da.get_next()
	while not entry.is_empty():
		if entry != "." and entry != ".." and not da.current_is_dir():
			if entry.to_lower().ends_with(".json"):
				var logical_path: String = "%s/%s" % [logical_prefix, entry]
				if not seen.has(logical_path):
					seen[logical_path] = true
					out.append(logical_path)
		entry = da.get_next()
	da.list_dir_end()
