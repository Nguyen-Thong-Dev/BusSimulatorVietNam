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


func _load_json_dict(res_path: String) -> Dictionary:
	if not FileAccess.file_exists(res_path):
		return {}
	var f: FileAccess = FileAccess.open(res_path, FileAccess.READ)
	if f == null:
		return {}
	var parsed: Variant = JSON.parse_string(f.get_as_text())
	f.close()
	return parsed as Dictionary if parsed is Dictionary else {}
