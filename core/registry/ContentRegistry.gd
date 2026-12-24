extends RefCounted

# Unified Data-Driven Content Registry Coordinator (ADR-0007)
# Coordinates BusRegistry, RouteRegistry, economy rules (res://data/economy.json),
# and optional traffic archetypes (res://data/traffic.json) with silent safe JSON parsing.

const _BusRegistryScript := preload("res://core/registry/BusRegistry.gd")
const _RouteRegistryScript := preload("res://core/registry/RouteRegistry.gd")

const ECONOMY_MANIFEST_PATH: String = "res://data/economy.json"
const TRAFFIC_MANIFEST_PATH: String = "res://data/traffic.json"
const TRAFFIC_COLLECTION_KEYS: Array[String] = ["archetypes", "vehicles", "traffic", "entries"]

var bus_registry: _BusRegistryScript = null
var route_registry: _RouteRegistryScript = null
var economy: Dictionary = {}
var traffic: Dictionary = {}


func _init() -> void:
	_ensure_subregistries()


func reload_all() -> void:
	_ensure_subregistries()
	bus_registry.reload()
	route_registry.reload()
	economy = _load_json_dict(ECONOMY_MANIFEST_PATH)
	traffic = _load_json_dict(TRAFFIC_MANIFEST_PATH)


func get_buses_catalog_dict() -> Dictionary:
	_ensure_subregistries()
	return bus_registry.to_catalog_dict()


func get_routes_catalog_dict() -> Dictionary:
	_ensure_subregistries()
	return route_registry.to_catalog_dict()


func get_all_buses() -> Array[Dictionary]:
	_ensure_subregistries()
	return bus_registry.get_all()


func get_bus_by_id(bus_id: String) -> Dictionary:
	_ensure_subregistries()
	return bus_registry.get_by_id(bus_id)


func get_default_bus(primary_id: String = "") -> Dictionary:
	_ensure_subregistries()
	return bus_registry.get_default(primary_id)


func get_all_routes() -> Array[Dictionary]:
	_ensure_subregistries()
	return route_registry.get_all()


func get_route_by_id(route_id: String) -> Dictionary:
	_ensure_subregistries()
	return route_registry.get_by_id(route_id)


func load_route_detail(route_id: String) -> Dictionary:
	_ensure_subregistries()
	return route_registry.load_detail(route_id)


func get_route_baked_path(route_id: String) -> String:
	_ensure_subregistries()
	return route_registry.get_baked_cache_path(route_id)


func get_preload_asset_paths() -> PackedStringArray:
	_ensure_subregistries()
	var seen: Dictionary = {}
	var collected: Array[String] = []
	_append_unique_paths(collected, bus_registry.collect_preload_paths(), seen)
	_append_unique_paths(collected, route_registry.collect_preload_paths(), seen)
	_append_unique_paths(collected, _collect_traffic_preload_paths(), seen)
	return PackedStringArray(collected)


func get_summary() -> Dictionary:
	_ensure_subregistries()
	return {
		"bus_count": bus_registry.count(),
		"route_count": route_registry.count(),
		"traffic_count": _count_traffic_entries(traffic),
		"has_economy": not economy.is_empty(),
	}


func _ensure_subregistries() -> void:
	if bus_registry == null:
		bus_registry = _BusRegistryScript.new()
	if route_registry == null:
		route_registry = _RouteRegistryScript.new()


func _load_json_dict(res_path: String) -> Dictionary:
	if res_path.is_empty() or not FileAccess.file_exists(res_path):
		return {}
	var f: FileAccess = FileAccess.open(res_path, FileAccess.READ)
	if f == null:
		return {}
	var raw_text: String = f.get_as_text()
	f.close()
	var parser := JSON.new()
	if parser.parse(raw_text) != OK:
		return {}
	var parsed: Variant = parser.data
	return parsed as Dictionary if parsed is Dictionary else {}


func _count_traffic_entries(traffic_dict: Dictionary) -> int:
	if traffic_dict.is_empty():
		return 0
	for key: String in TRAFFIC_COLLECTION_KEYS:
		var raw: Variant = traffic_dict.get(key, null)
		if raw is Array:
			return (raw as Array).size()
		if raw is Dictionary:
			return (raw as Dictionary).size()
	return 0


func _collect_traffic_preload_paths() -> PackedStringArray:
	if traffic.is_empty():
		return PackedStringArray()
	var seen: Dictionary = {}
	var collected: Array[String] = []
	for key: String in TRAFFIC_COLLECTION_KEYS:
		var raw: Variant = traffic.get(key, null)
		if not (raw is Array):
			continue
		for item: Variant in (raw as Array):
			if not (item is Dictionary):
				continue
			var raw_glb: Variant = (item as Dictionary).get("glb_path", "")
			if not (raw_glb is String):
				continue
			var glb_path: String = (raw_glb as String).strip_edges()
			if not _is_safe_asset_path(glb_path) or seen.has(glb_path):
				continue
			if ResourceLoader.exists(glb_path) or FileAccess.file_exists(glb_path):
				seen[glb_path] = true
				collected.append(glb_path)
	return PackedStringArray(collected)


func _append_unique_paths(
	target: Array[String],
	source: PackedStringArray,
	seen: Dictionary
) -> void:
	for p: String in source:
		if not p.is_empty() and not seen.has(p):
			seen[p] = true
			target.append(p)


func _is_safe_asset_path(path: String) -> bool:
	if path.is_empty() or path.contains("..") or path.contains("\\"):
		return false
	return path.begins_with("res://") or path.begins_with("user://")
