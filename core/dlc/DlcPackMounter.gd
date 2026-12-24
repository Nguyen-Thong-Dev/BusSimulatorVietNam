extends RefCounted

# Modular Asset-Only .pck DLC Pack Mounter & Installed Registry
# Tracks mounted pack IDs/paths, persists user://dlc/installed_packs.json,
# verifies pack integrity via DlcVerifier before mounting, and mounts strictly
# with replace_files = false so Base scripts/shaders/assets can never be shadowed.

const DlcManifestLoaderScript = preload("res://core/dlc/DlcManifestLoader.gd")
const DlcVerifierScript = preload("res://core/dlc/DlcVerifier.gd")

const INSTALLED_REGISTRY_FILENAME: String = "installed_packs.json"

var _dlc_dir: String = ""
var _tmp_dir: String = ""
var _verifier: RefCounted = null
var _mounted_packs: Dictionary = {}
var _mounted_paths: Dictionary = {}
var _installed_meta: Dictionary = {}


func _init() -> void:
	_dlc_dir = GameConstants.DLC_USER_DIR
	_tmp_dir = GameConstants.DLC_TMP_DIR
	_verifier = DlcVerifierScript.new()


func configure(dlc_dir: String = "", tmp_dir: String = "") -> void:
	var clean_dlc: String = dlc_dir.strip_edges().trim_suffix("/")
	var clean_tmp: String = tmp_dir.strip_edges().trim_suffix("/")
	if not clean_dlc.is_empty() and not clean_dlc.contains(".."):
		_dlc_dir = clean_dlc
	if not clean_tmp.is_empty() and not clean_tmp.contains(".."):
		_tmp_dir = clean_tmp


func set_verifier(verifier: RefCounted) -> void:
	if verifier != null:
		_verifier = verifier


func get_pack_path(pack_id: String) -> String:
	if not DlcManifestLoaderScript.is_valid_pack_id(pack_id):
		return ""
	return _dlc_dir.path_join(pack_id + ".pck")


func get_temp_part_path(pack_id: String) -> String:
	if not DlcManifestLoaderScript.is_valid_pack_id(pack_id):
		return ""
	return _tmp_dir.path_join(pack_id + ".pck.part")


func get_installed_registry_path() -> String:
	return _dlc_dir.path_join(INSTALLED_REGISTRY_FILENAME)


func is_mounted(pack_id: String) -> bool:
	return bool(_mounted_packs.get(pack_id, false))


func get_mounted_packs() -> Dictionary:
	return _mounted_packs.duplicate()


func get_mounted_path(pack_id: String) -> String:
	return str(_mounted_paths.get(pack_id, ""))


func is_installed_on_disk(pack_id: String) -> bool:
	var pck_path: String = get_pack_path(pack_id)
	if pck_path.is_empty():
		return false
	return FileAccess.file_exists(pck_path)


func get_installed_meta(pack_id: String) -> Dictionary:
	if not DlcManifestLoaderScript.is_valid_pack_id(pack_id):
		return {}
	if not _installed_meta.has(pack_id):
		return {}
	if not is_mounted(pack_id) and not is_installed_on_disk(pack_id):
		return {}
	var raw: Variant = _installed_meta.get(pack_id, {})
	return (raw as Dictionary).duplicate(true) if raw is Dictionary else {}


func load_installed_registry() -> Dictionary:
	_installed_meta.clear()
	var reg_path: String = get_installed_registry_path()
	if not FileAccess.file_exists(reg_path):
		return {}
	var f: FileAccess = FileAccess.open(reg_path, FileAccess.READ)
	if f == null:
		return {}
	var raw_text: String = f.get_as_text()
	f.close()
	var parser := JSON.new()
	if parser.parse(raw_text) != OK or not (parser.data is Dictionary):
		return {}
	var root: Dictionary = parser.data as Dictionary
	var packs_node: Variant = root.get("packs", {})
	if not (packs_node is Dictionary):
		return {}
	for key: Variant in (packs_node as Dictionary).keys():
		var pid: String = str(key)
		if not DlcManifestLoaderScript.is_valid_pack_id(pid):
			continue
		var entry: Variant = (packs_node as Dictionary)[key]
		if not (entry is Dictionary):
			continue
		var e_dict: Dictionary = entry as Dictionary
		var stored_path: String = str(e_dict.get("path", get_pack_path(pid)))
		if not stored_path.is_empty() and FileAccess.file_exists(stored_path):
			_installed_meta[pid] = {
				"id": pid,
				"version": str(e_dict.get("version", "")),
				"sha256": str(e_dict.get("sha256", "")).to_lower(),
				"bytes": int(e_dict.get("bytes", 0)),
				"path": stored_path,
				"installed_unix": int(e_dict.get("installed_unix", 0)),
			}
	return _installed_meta.duplicate(true)


func save_installed_registry() -> Error:
	var reg_path: String = get_installed_registry_path()
	var abs_reg: String = _to_abs_path(reg_path)
	if abs_reg.is_empty():
		return ERR_INVALID_PARAMETER
	var parent_dir: String = abs_reg.get_base_dir()
	if not parent_dir.is_empty():
		var mk_err: Error = DirAccess.make_dir_recursive_absolute(parent_dir)
		if mk_err != OK:
			return mk_err
	var payload: Dictionary = {
		"schema_version": 1,
		"packs": _installed_meta,
	}
	var tmp_path: String = reg_path + ".tmp"
	var f: FileAccess = FileAccess.open(tmp_path, FileAccess.WRITE)
	if f == null:
		return FileAccess.get_open_error()
	f.store_string(JSON.stringify(payload, "\t"))
	f.close()
	var abs_tmp: String = _to_abs_path(tmp_path)
	if FileAccess.file_exists(reg_path):
		DirAccess.remove_absolute(abs_reg)
	var ren_err: Error = DirAccess.rename_absolute(abs_tmp, abs_reg)
	if ren_err != OK:
		DirAccess.remove_absolute(abs_tmp)
		return ren_err
	return OK


func mount_local_pck(
	pack_id: String,
	pck_path: String,
	expected_sha256: String = "",
	expected_bytes: int = 0,
	version: String = ""
) -> Dictionary:
	if not DlcManifestLoaderScript.is_valid_pack_id(pack_id):
		return {"ok": false, "reason": "invalid_pack_id", "mounted": false, "sha256": "", "bytes": 0, "path": ""}
	var clean_path: String = pck_path.strip_edges()
	if clean_path.is_empty() or clean_path.contains(".."):
		return {"ok": false, "reason": "invalid_pck_path", "mounted": false, "sha256": "", "bytes": 0, "path": ""}
	if _verifier == null:
		_verifier = DlcVerifierScript.new()

	var verify_res: Dictionary = _verifier.call("verify_pack_file", clean_path, expected_sha256, expected_bytes) as Dictionary
	if not bool(verify_res.get("ok", false)):
		return {
			"ok": false,
			"reason": str(verify_res.get("reason", "verify_failed")),
			"mounted": false,
			"sha256": str(verify_res.get("sha256", "")),
			"bytes": int(verify_res.get("bytes", 0)),
			"path": clean_path,
		}

	# Strictly replace_files = false so DLC packs can never shadow Base scripts/shaders.
	var mounted_ok: bool = ProjectSettings.load_resource_pack(clean_path, false)
	if not mounted_ok:
		return {
			"ok": false,
			"reason": "load_resource_pack_failed",
			"mounted": false,
			"sha256": str(verify_res.get("sha256", "")),
			"bytes": int(verify_res.get("bytes", 0)),
			"path": clean_path,
		}

	var actual_sha: String = str(verify_res.get("sha256", ""))
	var actual_bytes: int = int(verify_res.get("bytes", 0))
	_mounted_packs[pack_id] = true
	_mounted_paths[pack_id] = clean_path
	_installed_meta[pack_id] = {
		"id": pack_id,
		"version": version.strip_edges(),
		"sha256": actual_sha,
		"bytes": actual_bytes,
		"path": clean_path,
		"installed_unix": int(Time.get_unix_time_from_system()),
	}
	save_installed_registry()

	return {
		"ok": true,
		"reason": "ok",
		"mounted": true,
		"sha256": actual_sha,
		"bytes": actual_bytes,
		"path": clean_path,
	}


func install_and_mount_part(
	pack_id: String,
	part_path: String,
	expected_sha256: String,
	expected_bytes: int,
	version: String = "0.1.0"
) -> Dictionary:
	if not DlcManifestLoaderScript.is_valid_pack_id(pack_id):
		return {"ok": false, "reason": "invalid_pack_id", "mounted": false, "sha256": "", "bytes": 0, "path": ""}
	if not DlcManifestLoaderScript.is_valid_sha256(expected_sha256):
		return {"ok": false, "reason": "invalid_expected_sha256", "mounted": false, "sha256": "", "bytes": 0, "path": ""}
	if expected_bytes <= 0 or expected_bytes > GameConstants.DLC_MAX_PACK_BYTES:
		return {"ok": false, "reason": "invalid_expected_bytes", "mounted": false, "sha256": "", "bytes": 0, "path": ""}
	if _verifier == null:
		_verifier = DlcVerifierScript.new()

	var v: Dictionary = _verifier.call("verify_pack_file", part_path, expected_sha256, expected_bytes) as Dictionary
	if not bool(v.get("ok", false)):
		return {
			"ok": false, "reason": str(v.get("reason", "verify_failed")),
			"mounted": false, "sha256": str(v.get("sha256", "")),
			"bytes": int(v.get("bytes", 0)), "path": "",
		}

	var final_path: String = get_pack_path(pack_id)
	var install_err: Error = _verifier.call("atomic_install_part", part_path, final_path) as Error
	if install_err != OK:
		return {
			"ok": false, "reason": "atomic_install_failed", "error": install_err,
			"mounted": false, "sha256": str(v.get("sha256", "")),
			"bytes": int(v.get("bytes", 0)), "path": final_path,
		}
	return mount_local_pck(pack_id, final_path, str(v.get("sha256", "")), int(v.get("bytes", 0)), version)


func compute_idle_status(pack_id: String, manifest_entry: Dictionary, is_downloading_flag: bool) -> int:
	if is_downloading_flag:
		return GameConstants.DlcPackStatus.DOWNLOADING
	var meta: Dictionary = get_installed_meta(pack_id)
	var has_update: bool = (
		not manifest_entry.is_empty()
		and not meta.is_empty()
		and str(meta.get("sha256", "")) != str(manifest_entry.get("sha256", ""))
	)
	if is_mounted(pack_id):
		return GameConstants.DlcPackStatus.UPDATE_AVAILABLE if has_update else GameConstants.DlcPackStatus.MOUNTED
	if is_installed_on_disk(pack_id) and has_update:
		return GameConstants.DlcPackStatus.UPDATE_AVAILABLE
	return GameConstants.DlcPackStatus.NOT_INSTALLED


func delete_pack_files(pack_id: String) -> bool:
	if not DlcManifestLoaderScript.is_valid_pack_id(pack_id):
		return false
	var removed_any: bool = false
	var had_error: bool = false

	var candidates: Array[String] = [
		get_pack_path(pack_id),
		get_pack_path(pack_id) + ".bak",
		get_pack_path(pack_id) + ".staging",
		get_temp_part_path(pack_id),
	]
	for path: String in candidates:
		if path.is_empty() or not FileAccess.file_exists(path):
			continue
		var abs_p: String = _to_abs_path(path)
		if DirAccess.remove_absolute(abs_p) == OK:
			removed_any = true
		else:
			had_error = true

	if _mounted_packs.has(pack_id):
		_mounted_packs.erase(pack_id)
		removed_any = true
	if _mounted_paths.has(pack_id):
		_mounted_paths.erase(pack_id)
		removed_any = true
	if _installed_meta.has(pack_id):
		_installed_meta.erase(pack_id)
		removed_any = true
		save_installed_registry()

	return removed_any and not had_error


func cleanup() -> void:
	_mounted_packs.clear()
	_mounted_paths.clear()
	_installed_meta.clear()
	_verifier = null


func _to_abs_path(path: String) -> String:
	if path.begins_with("user://") or path.begins_with("res://"):
		return ProjectSettings.globalize_path(path)
	return path
