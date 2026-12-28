extends Node

# Central Data-Driven Content Catalog Thin Facade (Autoload: DataCatalog)
# Delegates manifest discovery, deduplication, and DLC refresh to core/registry/*.
# Frozen API contract: docs/studio/contracts/core_events.md (ADR-0007).

const _ContentRegistryScript := preload("res://core/registry/ContentRegistry.gd")
const _SectorAssetCatalogScript := preload("res://world/map/SectorAssetCatalog.gd")

var buses: Dictionary = {}
var routes: Dictionary = {}
var economy: Dictionary = {}
var traffic: Dictionary = {}

var _registry: _ContentRegistryScript = null


func _ready() -> void:
	_ensure_registry()
	if EventBus != null and is_instance_valid(EventBus):
		if not EventBus.dlc_pack_status_changed.is_connected(_on_dlc_pack_status_changed):
			EventBus.dlc_pack_status_changed.connect(_on_dlc_pack_status_changed)
	reload_all()


func _exit_tree() -> void:
	if EventBus != null and is_instance_valid(EventBus):
		if EventBus.dlc_pack_status_changed.is_connected(_on_dlc_pack_status_changed):
			EventBus.dlc_pack_status_changed.disconnect(_on_dlc_pack_status_changed)


func reload_all() -> void:
	_ensure_registry()
	_registry.reload_all()
	buses = _registry.get_buses_catalog_dict()
	routes = _registry.get_routes_catalog_dict()
	economy = _registry.economy
	traffic = _registry.traffic
	_reload_sector_asset_catalog()
	if EventBus != null and is_instance_valid(EventBus):
		EventBus.content_registry_reloaded.emit()


func refresh_from_mounted_dlc() -> void:
	reload_all()


func get_default_bus() -> Dictionary:
	_ensure_registry()
	return _registry.get_default_bus(GameConstants.DEFAULT_PRIMARY_BUS_ID)


func get_bus_by_id(bus_id: String) -> Dictionary:
	_ensure_registry()
	return _registry.get_bus_by_id(bus_id)


func get_all_buses() -> Array[Dictionary]:
	_ensure_registry()
	return _registry.get_all_buses()


func get_route_by_id(route_id: String) -> Dictionary:
	_ensure_registry()
	return _registry.get_route_by_id(route_id)


func get_all_routes() -> Array[Dictionary]:
	_ensure_registry()
	return _registry.get_all_routes()


func load_route_detail(route_id: String) -> Dictionary:
	_ensure_registry()
	return _registry.load_route_detail(route_id)


func get_route_baked_path(route_id: String) -> String:
	_ensure_registry()
	return _registry.get_route_baked_path(route_id)


func get_preload_asset_paths() -> PackedStringArray:
	_ensure_registry()
	return _registry.get_preload_asset_paths()


func get_registry_summary() -> Dictionary:
	_ensure_registry()
	return _registry.get_summary()


func _ensure_registry() -> void:
	if _registry == null:
		_registry = _ContentRegistryScript.new()


func _reload_sector_asset_catalog() -> void:
	var catalog_script: GDScript = _SectorAssetCatalogScript
	if catalog_script == null:
		return
	for target_fn: String in ["reload_catalogs", "reload"]:
		for method_info: Dictionary in catalog_script.get_script_method_list():
			if str(method_info.get("name", "")) == target_fn:
				catalog_script.call(target_fn)
				return


func _on_dlc_pack_status_changed(pack_id: String, status: int) -> void:
	if status == GameConstants.DlcPackStatus.MOUNTED:
		refresh_from_mounted_dlc()
	elif status == GameConstants.DlcPackStatus.UPDATE_AVAILABLE and DLCManager != null and DLCManager.is_pack_mounted(pack_id):
		refresh_from_mounted_dlc()
