extends Node

# Modular Asset-Only .pck DLC Manager Stub (Autoload: DLCManager)
# Enforces ADR-0002: 64 KiB streaming, SHA-256 verification, zero code inside assets/packs/.

var mounted_packs: Dictionary = {}


func is_pack_mounted(pack_id: String) -> bool:
	return bool(mounted_packs.get(pack_id, false))


func resolve_asset_path(res_path: String) -> String:
	return res_path
