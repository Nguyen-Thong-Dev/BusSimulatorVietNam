extends RefCounted

# Modular Asset-Only .pck DLC Streaming HTTP Downloader
# Uses 64 KiB chunked streaming directly to user://dlc_tmp/<pack_id>.pck.part
# with use_threads = false (mobile/headless safe) and zero orphan leaks on cleanup.

const DlcManifestLoaderScript = preload("res://core/dlc/DlcManifestLoader.gd")

const MANIFEST_BODY_LIMIT_BYTES: int = 1048576 # 1 MiB cap for remote manifest JSON
const MANIFEST_TIMEOUT_SEC: float = 15.0
const PACK_TIMEOUT_SEC: float = 600.0
const MAX_REDIRECTS: int = 5

var _owner: Node = null
var _tmp_dir: String = ""
var _on_progress: Callable = Callable()
var _on_completed: Callable = Callable()
var _active_downloads: Dictionary = {}
var _manifest_req: HTTPRequest = null
var _manifest_cb: Callable = Callable()
var _manifest_req_cb: Callable = Callable()


func _init() -> void:
	_tmp_dir = GameConstants.DLC_TMP_DIR


func configure(tmp_dir: String = "") -> void:
	var clean_tmp: String = tmp_dir.strip_edges().trim_suffix("/")
	if not clean_tmp.is_empty() and not clean_tmp.contains(".."):
		_tmp_dir = clean_tmp


func bind_owner(owner: Node, on_progress: Callable = Callable(), on_completed: Callable = Callable()) -> void:
	_owner = owner
	_on_progress = on_progress
	_on_completed = on_completed


func is_downloading(pack_id: String) -> bool:
	return _active_downloads.has(pack_id)


func has_active_downloads() -> bool:
	return not _active_downloads.is_empty()


func select_pack_url(pack_entry: Dictionary, stage: String = "stage_a_market_test") -> String:
	var url_a: String = str(pack_entry.get("url_stage_a", pack_entry.get("url", ""))).strip_edges()
	var url_b: String = str(pack_entry.get("url_stage_b", "")).strip_edges()
	if stage.to_lower().contains("stage_b"):
		if not url_b.is_empty():
			return url_b
		return url_a
	if not url_a.is_empty():
		return url_a
	return url_b


func start_download(pack_entry: Dictionary, stage: String = "stage_a_market_test") -> Error:
	if _owner == null or not is_instance_valid(_owner) or not _owner.is_inside_tree():
		return ERR_UNAVAILABLE
	var pack_id: String = str(pack_entry.get("id", "")).strip_edges()
	if not DlcManifestLoaderScript.is_valid_pack_id(pack_id):
		return ERR_INVALID_PARAMETER
	if _active_downloads.has(pack_id):
		return ERR_ALREADY_IN_USE

	var url: String = select_pack_url(pack_entry, stage)
	if not DlcManifestLoaderScript.is_valid_url(url, false):
		return ERR_INVALID_PARAMETER

	var expected_bytes: int = int(pack_entry.get("bytes", 0))
	if expected_bytes <= 0 or expected_bytes > GameConstants.DLC_MAX_PACK_BYTES:
		return ERR_INVALID_DATA

	var part_path: String = _tmp_dir.path_join(pack_id + ".pck.part")
	var abs_tmp_dir: String = _to_abs_path(_tmp_dir)
	if abs_tmp_dir.is_empty():
		return ERR_CANT_CREATE
	var mk_err: Error = DirAccess.make_dir_recursive_absolute(abs_tmp_dir)
	if mk_err != OK and mk_err != ERR_ALREADY_EXISTS:
		return mk_err
	_remove_file_if_exists(part_path)

	var req := HTTPRequest.new()
	req.name = "DlcHttp_" + pack_id
	req.use_threads = false
	req.accept_gzip = false
	req.download_chunk_size = GameConstants.DLC_STREAM_CHUNK_BYTES
	req.download_file = part_path
	req.body_size_limit = GameConstants.DLC_MAX_PACK_BYTES
	req.max_redirects = MAX_REDIRECTS
	req.timeout = PACK_TIMEOUT_SEC

	var cb: Callable = _on_pack_request_completed.bind(pack_id)
	req.request_completed.connect(cb)
	_owner.add_child(req)

	var req_err: Error = req.request(url)
	if req_err != OK:
		if req.request_completed.is_connected(cb):
			req.request_completed.disconnect(cb)
		req.queue_free()
		_remove_file_if_exists(part_path)
		return req_err

	_active_downloads[pack_id] = {
		"pack_id": pack_id,
		"req": req,
		"callback": cb,
		"url": url,
		"part_path": part_path,
		"total_bytes": expected_bytes,
		"last_downloaded": 0,
	}
	return OK


func start_manifest_fetch(url: String, on_manifest_fetched: Callable) -> Error:
	if _owner == null or not is_instance_valid(_owner) or not _owner.is_inside_tree():
		return ERR_UNAVAILABLE
	var clean_url: String = url.strip_edges()
	if not DlcManifestLoaderScript.is_valid_url(clean_url, true):
		return ERR_INVALID_PARAMETER
	_cancel_manifest_request()

	var req := HTTPRequest.new()
	req.name = "DlcManifestHttp"
	req.use_threads = false
	req.body_size_limit = MANIFEST_BODY_LIMIT_BYTES
	req.max_redirects = MAX_REDIRECTS
	req.timeout = MANIFEST_TIMEOUT_SEC

	_manifest_cb = on_manifest_fetched
	_manifest_req_cb = Callable(self, "_on_manifest_request_completed")
	req.request_completed.connect(_manifest_req_cb)
	_owner.add_child(req)

	var req_err: Error = req.request(clean_url)
	if req_err != OK:
		if req.request_completed.is_connected(_manifest_req_cb):
			req.request_completed.disconnect(_manifest_req_cb)
		req.queue_free()
		_manifest_cb = Callable()
		_manifest_req_cb = Callable()
		return req_err

	_manifest_req = req
	return OK


func cancel_download(pack_id: String) -> bool:
	if not _active_downloads.has(pack_id):
		return false
	var rec: Dictionary = _active_downloads[pack_id] as Dictionary
	_active_downloads.erase(pack_id)
	var req: HTTPRequest = rec.get("req", null) as HTTPRequest
	var cb: Callable = rec.get("callback", Callable()) as Callable
	var part_path: String = str(rec.get("part_path", ""))
	if req != null and is_instance_valid(req):
		if cb.is_valid() and req.request_completed.is_connected(cb):
			req.request_completed.disconnect(cb)
		req.cancel_request()
		req.queue_free()
	_remove_file_if_exists(part_path)
	return true


func poll_progress() -> void:
	if _active_downloads.is_empty():
		return
	for pid: Variant in _active_downloads.keys():
		var rec: Dictionary = _active_downloads[pid] as Dictionary
		var req: HTTPRequest = rec.get("req", null) as HTTPRequest
		if req == null or not is_instance_valid(req):
			continue
		var downloaded: int = maxi(req.get_downloaded_bytes(), 0)
		var body_size: int = req.get_body_size()
		var total: int = body_size if body_size > 0 else int(rec.get("total_bytes", 0))
		if downloaded != int(rec.get("last_downloaded", -1)):
			rec["last_downloaded"] = downloaded
			if _on_progress.is_valid():
				_on_progress.call(str(pid), downloaded, total)


func cleanup() -> void:
	var active_ids: Array = _active_downloads.keys()
	for pid: Variant in active_ids:
		var rec: Dictionary = _active_downloads[pid] as Dictionary
		var req: HTTPRequest = rec.get("req", null) as HTTPRequest
		var cb: Callable = rec.get("callback", Callable()) as Callable
		if req != null and is_instance_valid(req):
			if cb.is_valid() and req.request_completed.is_connected(cb):
				req.request_completed.disconnect(cb)
			req.cancel_request()
			if _owner != null and is_instance_valid(_owner) and _owner.is_inside_tree():
				req.queue_free()
	_active_downloads.clear()
	_cancel_manifest_request()
	_on_progress = Callable()
	_on_completed = Callable()
	_owner = null


func _cancel_manifest_request() -> void:
	if _manifest_req != null and is_instance_valid(_manifest_req):
		if _manifest_req_cb.is_valid() and _manifest_req.request_completed.is_connected(_manifest_req_cb):
			_manifest_req.request_completed.disconnect(_manifest_req_cb)
		_manifest_req.cancel_request()
		if _owner != null and is_instance_valid(_owner) and _owner.is_inside_tree():
			_manifest_req.queue_free()
	_manifest_req = null
	_manifest_cb = Callable()
	_manifest_req_cb = Callable()


func _on_pack_request_completed(
	result: int,
	response_code: int,
	_headers: PackedStringArray,
	_body: PackedByteArray,
	pack_id: String
) -> void:
	if not _active_downloads.has(pack_id):
		return
	var rec: Dictionary = _active_downloads[pack_id] as Dictionary
	_active_downloads.erase(pack_id)
	var req: HTTPRequest = rec.get("req", null) as HTTPRequest
	var cb: Callable = rec.get("callback", Callable()) as Callable
	var part_path: String = str(rec.get("part_path", ""))
	var downloaded: int = int(rec.get("last_downloaded", 0))
	var total: int = int(rec.get("total_bytes", 0))
	if req != null and is_instance_valid(req):
		downloaded = maxi(downloaded, req.get_downloaded_bytes())
		if cb.is_valid() and req.request_completed.is_connected(cb):
			req.request_completed.disconnect(cb)
		req.queue_free()

	var ok: bool = result == HTTPRequest.RESULT_SUCCESS and response_code >= 200 and response_code < 300
	var reason: String = "ok"
	if not ok:
		reason = "http_result_%d_status_%d" % [result, response_code]
		_remove_file_if_exists(part_path)
	elif _on_progress.is_valid():
		_on_progress.call(pack_id, maxi(downloaded, total), total)

	if _on_completed.is_valid():
		_on_completed.call({
			"ok": ok,
			"pack_id": pack_id,
			"part_path": part_path,
			"result": result,
			"response_code": response_code,
			"reason": reason,
		})


func _on_manifest_request_completed(
	result: int,
	response_code: int,
	_headers: PackedStringArray,
	body: PackedByteArray
) -> void:
	var user_cb: Callable = _manifest_cb
	if _manifest_req != null and is_instance_valid(_manifest_req):
		if _manifest_req_cb.is_valid() and _manifest_req.request_completed.is_connected(_manifest_req_cb):
			_manifest_req.request_completed.disconnect(_manifest_req_cb)
		_manifest_req.queue_free()
	_manifest_req = null
	_manifest_cb = Callable()
	_manifest_req_cb = Callable()

	var ok: bool = result == HTTPRequest.RESULT_SUCCESS and response_code >= 200 and response_code < 300
	if not ok:
		push_warning("[DlcDownloader] Remote manifest fetch failed: result=%d status=%d" % [result, response_code])
	if not user_cb.is_valid():
		return
	var raw_text: String = body.get_string_from_utf8() if ok else ""
	user_cb.call(ok, raw_text)


func _remove_file_if_exists(path: String) -> void:
	if path.is_empty() or not FileAccess.file_exists(path):
		return
	var abs_p: String = _to_abs_path(path)
	if not abs_p.is_empty():
		DirAccess.remove_absolute(abs_p)


func _to_abs_path(path: String) -> String:
	if path.begins_with("user://") or path.begins_with("res://"):
		return ProjectSettings.globalize_path(path)
	return path
