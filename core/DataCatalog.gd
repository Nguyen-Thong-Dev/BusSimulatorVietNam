extends Node

# Central JSON Catalog Loader (Autoload: DataCatalog)
# Loads buses, routes, traffic archetypes, and economy rules from res://data/.

var buses: Dictionary = {}
var routes: Dictionary = {}
var economy: Dictionary = {}


func _ready() -> void:
	reload_all()


func reload_all() -> void:
	buses = _load_json_dict("res://data/buses.json")
	routes = _load_json_dict("res://data/routes.json")
	economy = _load_json_dict("res://data/economy.json")


func get_default_bus() -> Dictionary:
	var primary: Dictionary = get_bus_by_id(GameConstants.DEFAULT_PRIMARY_BUS_ID)
	if not primary.is_empty():
		return primary
	var raw_list: Variant = buses.get("buses", [])
	if raw_list is Array and not (raw_list as Array).is_empty():
		var first: Variant = (raw_list as Array)[0]
		if first is Dictionary:
			return first as Dictionary
	return {}


func get_bus_by_id(bus_id: String) -> Dictionary:
	var clean_id: String = bus_id.strip_edges()
	if clean_id.is_empty():
		return {}
	var raw_list: Variant = buses.get("buses", [])
	if not (raw_list is Array):
		return {}
	for item: Variant in raw_list:
		if item is Dictionary and str((item as Dictionary).get("id", "")) == clean_id:
			return item as Dictionary
	return {}


func get_route_by_id(route_id: String) -> Dictionary:
	var clean_id: String = route_id.strip_edges()
	if clean_id.is_empty():
		return {}
	var raw_list: Variant = routes.get("routes", [])
	if not (raw_list is Array):
		return {}
	for item: Variant in raw_list:
		if item is Dictionary and str((item as Dictionary).get("id", "")) == clean_id:
			return item as Dictionary
	return {}


func load_route_detail(route_id: String) -> Dictionary:
	var clean_id: String = route_id.strip_edges()
	if clean_id.is_empty() or clean_id.contains("..") or clean_id.contains("/") or clean_id.contains("\\"):
		return {}
	return _load_json_dict("res://data/routes/%s.json" % clean_id)


func _load_json_dict(res_path: String) -> Dictionary:
	if not FileAccess.file_exists(res_path):
		return {}
	var f: FileAccess = FileAccess.open(res_path, FileAccess.READ)
	if f == null:
		return {}
	var parsed: Variant = JSON.parse_string(f.get_as_text())
	f.close()
	return parsed as Dictionary if parsed is Dictionary else {}
