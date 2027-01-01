extends Node

# Modular Asset-Only .pck DLC Manager Thin Facade (Autoload: DLCManager)
# Enforces ADR-0002 / ADR-0007 / Contract 5 (docs/studio/contracts/dlc_store.md):
# 64 KiB streaming downloads, 1 MiB chunked SHA-256 verification, atomic install,
# replace_files = false mounting, and zero code/shaders/binaries inside assets/packs/.

const DlcManifestLoaderScript = preload("res://core/dlc/DlcManifestLoader.gd")
const DlcVerifierScript = preload("res://core/dlc/DlcVerifier.gd")
const DlcPackMounterScript = preload("res://core/dlc/DlcPackMounter.gd")
const DlcDownloaderScript = preload("res://core/dlc/DlcDownloader.gd")

var mounted_packs: Dictionary = {}

var _manifest_loader: RefCounted = null
var _verifier: RefCounted = null
var _mounter: RefCounted = null
var _downloader: RefCounted = null
var _manifest: Dictionary = {}
var _pack_statuses: Dictionary = {}
var _pack_errors: Dictionary = {}

func _ready() -> void:
	set_process(false)
	_ensure_initialized()
	fetch_manifest()
	_auto_mount_installed_packs()

func _process(_delta: float) -> void:
	if _downloader == null:
		set_process(false)
		return
	_downloader.call("poll_progress")
	if not bool(_downloader.call("has_active_downloads")):
		set_process(false)

func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_CLOSE_REQUEST:
		_cleanup_submodules()

func _exit_tree() -> void:
	_cleanup_submodules()

func is_pack_mounted(pack_id: String) -> bool:
	return bool(mounted_packs.get(pack_id, false))

func resolve_asset_path(res_path: String) -> String:
	return res_path

func fetch_manifest(url_override: String = "") -> void:
	_ensure_initialized()
	var bundled: Dictionary = _manifest_loader.call("load_bundled_manifest") as Dictionary
	var cached: Dictionary = _manifest_loader.call("load_cached_manifest") as Dictionary
	_manifest = _manifest_loader.call("merge_manifests", bundled, cached) as Dictionary
	_mounter.call("load_installed_registry")
	_refresh_pack_statuses()
	var clean_url: String = url_override.strip_edges()
	if not clean_url.is_empty() and DlcManifestLoaderScript.is_valid_url(clean_url, true):
		_downloader.call("start_manifest_fetch", clean_url, Callable(self, "_on_remote_manifest_fetched"))

func list_packs() -> Array[Dictionary]:
	_ensure_initialized()
	var result: Array[Dictionary] = []
	var raw_packs: Variant = _manifest.get("packs", [])
	if not (raw_packs is Array):
		return result
	for item: Variant in (raw_packs as Array):
		if not (item is Dictionary):
			continue
		var entry: Dictionary = (item as Dictionary).duplicate(true)
		var pid: String = str(entry.get("id", ""))
		var code: int = get_pack_status_code(pid)
		var meta: Dictionary = _mounter.call("get_installed_meta", pid) as Dictionary
		entry["status_code"] = code
		entry["status"] = DlcManifestLoaderScript.status_to_string(code)
		entry["mounted"] = is_pack_mounted(pid)
		entry["installed"] = bool(_mounter.call("is_installed_on_disk", pid))
		entry["installed_version"] = str(meta.get("version", ""))
		entry["last_error"] = get_last_error(pid)
		result.append(entry)
	return result

func get_last_error(pack_id: String) -> String:
	if not DlcManifestLoaderScript.is_valid_pack_id(pack_id):
		return ""
	return str(_pack_errors.get(pack_id, ""))

func get_pack_status(pack_id: String) -> String:
	return DlcManifestLoaderScript.status_to_string(get_pack_status_code(pack_id))

func get_pack_status_code(pack_id: String) -> int:
	_ensure_initialized()
	if not DlcManifestLoaderScript.is_valid_pack_id(pack_id):
		return GameConstants.DlcPackStatus.ERROR
	return int(_pack_statuses[pack_id]) if _pack_statuses.has(pack_id) else _compute_idle_status(pack_id)

func download_pack(pack_id: String) -> Error:
	_ensure_initialized()
	if not DlcManifestLoaderScript.is_valid_pack_id(pack_id):
		return ERR_INVALID_PARAMETER
	var entry: Dictionary = DlcManifestLoaderScript.find_pack_entry(_manifest, pack_id)
	if entry.is_empty():
		return ERR_DOES_NOT_EXIST
	if DlcManifestLoaderScript.compare_semver(DlcManifestLoaderScript.get_project_version(), str(entry.get("min_base_version", "0.1.0"))) < 0:
		_record_pack_error(pack_id, "base_version_too_old")
		_set_pack_status(pack_id, GameConstants.DlcPackStatus.ERROR)
		return ERR_UNAVAILABLE
	var pack_bytes: int = int(entry.get("bytes", 0))
	if pack_bytes <= 0 or pack_bytes > GameConstants.DLC_MAX_PACK_BYTES:
		_record_pack_error(pack_id, "invalid_pack_bytes")
		_set_pack_status(pack_id, GameConstants.DlcPackStatus.ERROR)
		return ERR_INVALID_DATA
	var space_check: Dictionary = _verifier.call("check_free_space", GameConstants.DLC_USER_DIR, pack_bytes) as Dictionary
	if not bool(space_check.get("ok", false)):
		_record_pack_error(pack_id, str(space_check.get("reason", "insufficient_space")))
		_set_pack_status(pack_id, GameConstants.DlcPackStatus.ERROR)
		return ERR_OUT_OF_MEMORY
	var start_err: Error = _downloader.call("start_download", entry, str(_manifest.get("stage", "stage_a_market_test"))) as Error
	if start_err != OK:
		_record_pack_error(pack_id, "start_download_err_%d" % int(start_err))
		_set_pack_status(pack_id, GameConstants.DlcPackStatus.ERROR)
		return start_err
	_pack_errors.erase(pack_id)
	set_process(true)
	_set_pack_status(pack_id, GameConstants.DlcPackStatus.DOWNLOADING)
	_emit_progress(pack_id, 0, pack_bytes)
	return OK

func cancel_download(pack_id: String) -> void:
	_ensure_initialized()
	if not DlcManifestLoaderScript.is_valid_pack_id(pack_id):
		return
	var cancelled: bool = bool(_downloader.call("cancel_download", pack_id))
	if not bool(_downloader.call("has_active_downloads")):
		set_process(false)
	if cancelled:
		_pack_errors.erase(pack_id)
		_set_pack_status(pack_id, _compute_idle_status(pack_id))

func mount_pack(pack_id: String) -> bool:
	_ensure_initialized()
	if not DlcManifestLoaderScript.is_valid_pack_id(pack_id):
		return false
	if bool(_mounter.call("is_mounted", pack_id)):
		mounted_packs[pack_id] = true
		_pack_errors.erase(pack_id)
		return true
	if not bool(_mounter.call("is_installed_on_disk", pack_id)):
		return false
	var entry: Dictionary = DlcManifestLoaderScript.find_pack_entry(_manifest, pack_id)
	if not entry.is_empty() and DlcManifestLoaderScript.compare_semver(DlcManifestLoaderScript.get_project_version(), str(entry.get("min_base_version", "0.1.0"))) < 0:
		_record_pack_error(pack_id, "base_version_too_old")
		_set_pack_status(pack_id, GameConstants.DlcPackStatus.ERROR)
		return false
	var meta: Dictionary = _mounter.call("get_installed_meta", pack_id) as Dictionary
	var pck_path: String = str(_mounter.call("get_pack_path", pack_id))
	_set_pack_status(pack_id, GameConstants.DlcPackStatus.VERIFYING)
	var res: Dictionary = _mounter.call(
		"mount_local_pck", pack_id, pck_path,
		str(meta.get("sha256", entry.get("sha256", ""))),
		int(meta.get("bytes", entry.get("bytes", 0))),
		str(meta.get("version", entry.get("version", "0.1.0")))
	) as Dictionary
	if not bool(res.get("ok", false)):
		_record_pack_error(pack_id, str(res.get("reason", "mount_failed")))
		_set_pack_status(pack_id, GameConstants.DlcPackStatus.ERROR)
		return false
	mounted_packs[pack_id] = true
	_pack_errors.erase(pack_id)
	_set_pack_status(pack_id, _compute_idle_status(pack_id))
	return true

func install_and_mount_local_pack(pack_id: String, part_path: String, expected_sha256: String, expected_bytes: int) -> Dictionary:
	_ensure_initialized()
	if not DlcManifestLoaderScript.is_valid_pack_id(pack_id):
		return {"ok": false, "reason": "invalid_pack_id", "mounted": false, "sha256": "", "bytes": 0, "path": ""}
	_set_pack_status(pack_id, GameConstants.DlcPackStatus.VERIFYING)
	var version: String = str(DlcManifestLoaderScript.find_pack_entry(_manifest, pack_id).get("version", "0.1.0"))
	var res: Dictionary = _mounter.call("install_and_mount_part", pack_id, part_path, expected_sha256, expected_bytes, version) as Dictionary
	if not bool(res.get("ok", false)):
		_record_pack_error(pack_id, str(res.get("reason", "install_failed")))
		_set_pack_status(pack_id, GameConstants.DlcPackStatus.ERROR)
		return res
	mounted_packs[pack_id] = true
	_pack_errors.erase(pack_id)
	_set_pack_status(pack_id, GameConstants.DlcPackStatus.MOUNTED)
	return res

func delete_pack(pack_id: String) -> bool:
	_ensure_initialized()
	if not DlcManifestLoaderScript.is_valid_pack_id(pack_id):
		return false
	cancel_download(pack_id)
	var deleted: bool = bool(_mounter.call("delete_pack_files", pack_id))
	mounted_packs.erase(pack_id)
	_pack_errors.erase(pack_id)
	_set_pack_status(pack_id, GameConstants.DlcPackStatus.NOT_INSTALLED)
	return deleted

func get_manifest_info() -> Dictionary:
	_ensure_initialized()
	return DlcManifestLoaderScript.build_manifest_info(_manifest, mounted_packs.size())

func _ensure_initialized() -> void:
	if _manifest_loader != null:
		return
	_manifest_loader = DlcManifestLoaderScript.new()
	_verifier = DlcVerifierScript.new()
	_mounter = DlcPackMounterScript.new()
	_mounter.call("set_verifier", _verifier)
	_downloader = DlcDownloaderScript.new()
	_downloader.call("bind_owner", self, Callable(self, "_on_download_progress"), Callable(self, "_on_download_completed"))

func _cleanup_submodules() -> void:
	set_process(false)
	if _downloader != null:
		_downloader.call("cleanup")
	if _mounter != null:
		_mounter.call("cleanup")
	_downloader = null
	_mounter = null
	_verifier = null
	_manifest_loader = null
	_pack_statuses.clear()
	_pack_errors.clear()
	mounted_packs.clear()

func _on_download_progress(pack_id: String, downloaded: int, total: int) -> void:
	_emit_progress(pack_id, downloaded, total)

func _on_download_completed(result: Dictionary) -> void:
	if _downloader == null or not bool(_downloader.call("has_active_downloads")):
		set_process(false)
	var pack_id: String = str(result.get("pack_id", ""))
	if pack_id.is_empty():
		return
	if not bool(result.get("ok", false)):
		_record_pack_error(pack_id, str(result.get("reason", "download_failed")))
		_set_pack_status(pack_id, GameConstants.DlcPackStatus.ERROR)
		return
	var entry: Dictionary = DlcManifestLoaderScript.find_pack_entry(_manifest, pack_id)
	var part_path: String = str(result.get("part_path", ""))
	var res: Dictionary = install_and_mount_local_pack(pack_id, part_path, str(entry.get("sha256", "")), int(entry.get("bytes", 0)))
	if not bool(res.get("ok", false)) and not part_path.is_empty() and FileAccess.file_exists(part_path):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(part_path))

func _on_remote_manifest_fetched(ok: bool, raw_text: String) -> void:
	if not ok or _manifest_loader == null:
		return
	var remote: Dictionary = _manifest_loader.call("parse_manifest_text", raw_text) as Dictionary
	if remote.is_empty():
		return
	_manifest_loader.call("save_cached_manifest", remote)
	_manifest = _manifest_loader.call("merge_manifests", _manifest_loader.call("load_bundled_manifest"), remote) as Dictionary
	_refresh_pack_statuses(true)

func _auto_mount_installed_packs() -> void:
	if _mounter == null:
		return
	var installed_raw: Variant = _mounter.call("load_installed_registry")
	if not (installed_raw is Dictionary):
		return
	var installed: Dictionary = installed_raw as Dictionary
	if installed.is_empty():
		return
	var pack_ids: Array = installed.keys()
	pack_ids.sort()
	for raw_pid: Variant in pack_ids:
		var pid: String = str(raw_pid).strip_edges()
		if pid.is_empty() or not DlcManifestLoaderScript.is_valid_pack_id(pid):
			continue
		if not bool(_mounter.call("is_installed_on_disk", pid)):
			continue
		if is_pack_mounted(pid):
			continue
		mount_pack(pid)

func _refresh_pack_statuses(emit_changes: bool = false) -> void:
	var raw_packs: Variant = _manifest.get("packs", [])
	if raw_packs is Array:
		for item: Variant in (raw_packs as Array):
			if item is Dictionary:
				var pid: String = str((item as Dictionary).get("id", ""))
				if not pid.is_empty() and not bool(_downloader.call("is_downloading", pid)):
					var st: int = _compute_idle_status(pid)
					if emit_changes:
						_set_pack_status(pid, st)
					else:
						_pack_statuses[pid] = st

func _compute_idle_status(pack_id: String) -> int:
	var entry: Dictionary = DlcManifestLoaderScript.find_pack_entry(_manifest, pack_id)
	var active: bool = _downloader != null and bool(_downloader.call("is_downloading", pack_id))
	return int(_mounter.call("compute_idle_status", pack_id, entry, active)) if _mounter != null else GameConstants.DlcPackStatus.NOT_INSTALLED

func _set_pack_status(pack_id: String, status_code: int) -> void:
	var prev: int = int(_pack_statuses.get(pack_id, -1))
	_pack_statuses[pack_id] = status_code
	if prev != status_code and EventBus != null:
		EventBus.dlc_pack_status_changed.emit(pack_id, status_code)

func _record_pack_error(pack_id: String, reason: String) -> void:
	var clean_reason: String = reason.strip_edges()
	if clean_reason.is_empty():
		clean_reason = "unknown_error"
	if DlcManifestLoaderScript.is_valid_pack_id(pack_id):
		_pack_errors[pack_id] = clean_reason
	push_warning("[DLCManager] Pack '%s' failed: %s" % [pack_id, clean_reason])

func _emit_progress(pack_id: String, downloaded: int, total: int) -> void:
	if EventBus != null:
		EventBus.dlc_pack_progress.emit(pack_id, downloaded, total)
