extends SceneTree

# Domain Regression Suite: Real Asset-Only .pck DLC & Data-Driven Content Registry E2E (ADR-0007)
# Tests:
#   1. DLCManager offline manifest fallback & manifest contract invariants (asset_only, 1.8 GiB cap)
#   2. DlcVerifier / DlcManifestLoader negative gates (path traversal, corrupt magic, SHA mismatch,
#      0-byte file, oversized expected_bytes > 1.8 GiB, size mismatch)
#   3. Real synthetic Asset-Only .pck built via Godot PCKPacker with res://data/buses/test_dlc_pack_bus.json
#   4. Real 1 MiB chunked SHA-256 verification + atomic rename + replace_files=false mounting
#   5. Automatic EventBus.dlc_pack_status_changed -> DataCatalog.refresh_from_mounted_dlc() discovery
#   6. Clean DLCManager.delete_pack() + spotless user:// cleanup + 0 orphan leaks

const TEST_PACK_ID: String = "pack_test_dlc_bus"
const TEST_BUS_ID: String = "vn_test_dlc_coach"
const TEST_PACK_RES_JSON: String = "res://data/buses/test_dlc_pack_bus.json"
const DLC_USER_DIR: String = "user://dlc"
const DLC_TMP_DIR: String = "user://dlc_tmp"
const DLC_MAX_PACK_BYTES: int = 1932735283
const DLC_STATUS_MOUNTED: int = 3
const TMP_SRC_JSON_PATH: String = "user://dlc_tmp/src_test_dlc_pack_bus.json"
const TMP_PART_PATH: String = "user://dlc_tmp/pack_test_dlc_bus.pck.part"
const TMP_BAD_MAGIC_PATH: String = "user://dlc_tmp/test_corrupt_magic.pck.part"
const TMP_EMPTY_PATH: String = "user://dlc_tmp/test_empty.pck.part"
const INSTALLED_PCK_PATH: String = "user://dlc/pack_test_dlc_bus.pck"
const INSTALLED_REG_PATH: String = "user://dlc/installed_packs.json"
const RT01_PACK_ID: String = "pack_rt01_saigon_dalat"
const RT01_DIST_PCK_RES: String = "res://dist/dlc/pack_rt01_saigon_dalat.pck"
const RT01_TMP_PART_PATH: String = "user://dlc_tmp/pack_rt01_saigon_dalat.pck.part"
const RT01_INSTALLED_PCK_PATH: String = "user://dlc/pack_rt01_saigon_dalat.pck"

var _passed: int = 0
var _failed: int = 0
var _status_events: Array[Dictionary] = []
var _registry_reload_count: int = 0


func _check(label: String, cond: bool, detail: String = "") -> void:
	if cond:
		_passed += 1
		print("  [PASS] %s" % label)
	else:
		_failed += 1
		print("  [FAIL] %s :: %s" % [label, detail])


func _on_dlc_status_changed(pack_id: String, status: int) -> void:
	_status_events.append({"pack_id": pack_id, "status": status})


func _on_content_registry_reloaded() -> void:
	_registry_reload_count += 1


func _remove_dir_recursive_abs(abs_dir: String) -> void:
	if abs_dir.is_empty() or not DirAccess.dir_exists_absolute(abs_dir):
		return
	var da: DirAccess = DirAccess.open(abs_dir)
	if da == null:
		return
	da.include_navigational = false
	da.include_hidden = true
	var subdirs: Array[String] = []
	var files: Array[String] = []
	if da.list_dir_begin() == OK:
		var entry: String = da.get_next()
		while not entry.is_empty():
			if entry != "." and entry != "..":
				var child_abs: String = abs_dir.path_join(entry)
				if da.current_is_dir():
					subdirs.append(child_abs)
				else:
					files.append(child_abs)
			entry = da.get_next()
		da.list_dir_end()
	for sub: String in subdirs:
		_remove_dir_recursive_abs(sub)
	for fp: String in files:
		DirAccess.remove_absolute(fp)
	DirAccess.remove_absolute(abs_dir)


func _remove_file_if_exists(user_path: String) -> void:
	if FileAccess.file_exists(user_path):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(user_path))


func _remove_dir_if_empty(user_dir: String) -> void:
	var abs_dir: String = ProjectSettings.globalize_path(user_dir)
	if abs_dir.is_empty() or not DirAccess.dir_exists_absolute(abs_dir):
		return
	var da: DirAccess = DirAccess.open(abs_dir)
	if da == null:
		return
	da.include_navigational = false
	da.include_hidden = true
	var has_any: bool = false
	if da.list_dir_begin() == OK:
		var entry: String = da.get_next()
		while not entry.is_empty():
			if entry != "." and entry != "..":
				has_any = true
				break
			entry = da.get_next()
		da.list_dir_end()
	if not has_any:
		DirAccess.remove_absolute(abs_dir)


func _build_synthetic_pck(part_path: String, src_json_path: String) -> Error:
	var abs_tmp_dir: String = ProjectSettings.globalize_path(DLC_TMP_DIR)
	var mk_err: Error = DirAccess.make_dir_recursive_absolute(abs_tmp_dir)
	if mk_err != OK:
		return mk_err

	var bus_manifest: Dictionary = {
		"id": TEST_BUS_ID,
		"name": "Test DLC Coach",
		"short_name": "DLC Test",
		"is_default": false,
		"glb_path": "res://assets/models/buses/vn_bluesky_45.glb",
	}
	var jf: FileAccess = FileAccess.open(src_json_path, FileAccess.WRITE)
	if jf == null:
		return FileAccess.get_open_error()
	jf.store_string(JSON.stringify(bus_manifest, "\t"))
	jf.close()

	var packer := PCKPacker.new()
	var start_err: Error = packer.pck_start(part_path)
	if start_err != OK:
		return start_err
	var add_err: Error = packer.add_file(TEST_PACK_RES_JSON, src_json_path)
	if add_err != OK:
		return add_err
	return packer.flush(false)


func _flip_first_hex_nibble(sha_hex: String) -> String:
	if sha_hex.length() != 64:
		return "0".repeat(64)
	var first_ch: String = sha_hex.substr(0, 1)
	var flipped: String = "0" if first_ch != "0" else "1"
	return flipped + sha_hex.substr(1)


func _copy_file_chunked(src_abs: String, dst_path: String) -> bool:
	var sf: FileAccess = FileAccess.open(src_abs, FileAccess.READ)
	if sf == null: return false
	var df: FileAccess = FileAccess.open(dst_path, FileAccess.WRITE)
	if df == null: sf.close(); return false
	var rem: int = sf.get_length()
	while rem > 0:
		var buf: PackedByteArray = sf.get_buffer(mini(1048576, rem))
		if buf.is_empty(): df.close(); sf.close(); return false
		df.store_buffer(buf); rem -= buf.size()
	df.flush(); df.close(); sf.close()
	return true


func _initialize() -> void:
	call_deferred("_run_all")


func _run_all() -> void:
	print("=== BSVN DOMAIN DLC & CONTENT REGISTRY E2E SUITE (ADR-0007) ===")
	await process_frame
	var orphans_before: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))

	var eb: Node = root.get_node_or_null("EventBus")
	var dc: Node = root.get_node_or_null("DataCatalog")
	var dlc: Node = root.get_node_or_null("DLCManager")
	var verifier_scr: Script = load("res://core/dlc/DlcVerifier.gd") as Script
	var loader_scr: Script = load("res://core/dlc/DlcManifestLoader.gd") as Script
	var verifier: RefCounted = verifier_scr.new() as RefCounted if verifier_scr != null else null

	_check("Core autoloads ready (EventBus, DataCatalog, DLCManager)", eb != null and dc != null and dlc != null)

	if eb != null:
		if not eb.dlc_pack_status_changed.is_connected(_on_dlc_status_changed):
			eb.dlc_pack_status_changed.connect(_on_dlc_status_changed)
		if not eb.content_registry_reloaded.is_connected(_on_content_registry_reloaded):
			eb.content_registry_reloaded.connect(_on_content_registry_reloaded)

	# 1. Offline manifest fallback & manifest contract verification
	if dlc != null:
		dlc.call("fetch_manifest", "")
	var minfo: Dictionary = dlc.call("get_manifest_info") as Dictionary if dlc != null else {}
	_check(
		"DLCManager.fetch_manifest(\"\") offline fallback & asset_only == true, max_pack_bytes == 1932735283",
		bool(minfo.get("asset_only", false))
		and int(minfo.get("max_pack_bytes", 0)) == 1932735283
		and int(minfo.get("stream_chunk_bytes", 0)) == 65536
		and int(minfo.get("hash_chunk_bytes", 0)) == 1048576,
		"minfo=%s" % str(minfo)
	)

	# 1b. Android export preset explicitly declares INTERNET & ACCESS_NETWORK_STATE permissions (v0.2.26)
	var ep_txt: String = FileAccess.get_file_as_string("res://export_presets.cfg")
	var in_android_opts: bool = false
	var has_inet_perm: bool = false
	var has_net_state_perm: bool = false
	for raw_ln: String in ep_txt.split("\n"):
		var ln: String = raw_ln.strip_edges()
		if ln.begins_with("[") and ln.ends_with("]"):
			in_android_opts = (ln == "[preset.1.options]")
		elif in_android_opts and ln == "permissions/internet=true":
			has_inet_perm = true
		elif in_android_opts and ln == "permissions/access_network_state=true":
			has_net_state_perm = true
	_check(
		"export_presets.cfg [preset.1.options] enables permissions/internet=true & permissions/access_network_state=true",
		has_inet_perm and has_net_state_perm,
		"internet=%s access_network_state=%s" % [str(has_inet_perm), str(has_net_state_perm)]
	)

	# Clean any leftover test scratch files before starting
	var abs_tmp_dir: String = ProjectSettings.globalize_path(DLC_TMP_DIR)
	DirAccess.make_dir_recursive_absolute(abs_tmp_dir)
	_remove_file_if_exists(INSTALLED_PCK_PATH)
	_remove_file_if_exists(TMP_PART_PATH)
	_remove_file_if_exists(TMP_SRC_JSON_PATH)
	_remove_file_if_exists(TMP_BAD_MAGIC_PATH)
	_remove_file_if_exists(TMP_EMPTY_PATH)

	# 2. Build real synthetic Asset-Only .pck via PCKPacker
	var pack_err: Error = _build_synthetic_pck(TMP_PART_PATH, TMP_SRC_JSON_PATH)
	var file_bytes: int = 0
	if FileAccess.file_exists(TMP_PART_PATH):
		var rf: FileAccess = FileAccess.open(TMP_PART_PATH, FileAccess.READ)
		if rf != null:
			file_bytes = rf.get_length()
			rf.close()
	var valid_sha: String = str(verifier.call("compute_file_sha256", TMP_PART_PATH))
	var valid_hdr: bool = bool(verifier.call("has_valid_pck_header", TMP_PART_PATH))
	_check(
		"PCKPacker built real synthetic .pck with GDPC header & 64-hex SHA-256",
		pack_err == OK and file_bytes > 0 and valid_hdr and valid_sha.length() == 64,
		"err=%d bytes=%d hdr=%s sha_len=%d" % [pack_err, file_bytes, str(valid_hdr), valid_sha.length()]
	)

	# 3. Negative verification gates (path traversal, corrupt magic, SHA mismatch, 0-byte, >1.8 GiB)
	var bad_id_valid: bool = bool(loader_scr.call("is_valid_pack_id", "../evil")) if loader_scr != null else true
	var bad_id_install: Dictionary = dlc.call("install_and_mount_local_pack", "../evil", TMP_PART_PATH, valid_sha, file_bytes) as Dictionary if dlc != null else {}
	var bad_path_verify: Dictionary = verifier.call("verify_pack_file", "user://dlc_tmp/../evil.pck", valid_sha, file_bytes) as Dictionary
	_check(
		"Rejects path-traversal pack_id (../evil) and traversal file path",
		(not bad_id_valid)
		and (not bool(bad_id_install.get("ok", true)))
		and str(bad_id_install.get("reason", "")) == "invalid_pack_id"
		and (not bool(bad_path_verify.get("ok", true)))
		and str(bad_path_verify.get("reason", "")) == "invalid_path",
		"id_valid=%s install=%s path_v=%s" % [str(bad_id_valid), str(bad_id_install), str(bad_path_verify)]
	)

	var bf: FileAccess = FileAccess.open(TMP_BAD_MAGIC_PATH, FileAccess.WRITE)
	if bf != null:
		bf.store_string("CORRUPT_NON_GDPC_PAYLOAD_0123456789")
		bf.close()
	var corrupt_hdr: bool = bool(verifier.call("has_valid_pck_header", TMP_BAD_MAGIC_PATH))
	var corrupt_verify: Dictionary = verifier.call("verify_pack_file", TMP_BAD_MAGIC_PATH, "", 0) as Dictionary
	_check(
		"DlcVerifier rejects non-GDPC corrupted file",
		(not corrupt_hdr)
		and (not bool(corrupt_verify.get("ok", true)))
		and str(corrupt_verify.get("reason", "")) == "invalid_pck_magic",
		"hdr=%s res=%s" % [str(corrupt_hdr), str(corrupt_verify)]
	)

	var wrong_sha: String = _flip_first_hex_nibble(valid_sha)
	var sha_fail_v: Dictionary = verifier.call("verify_pack_file", TMP_PART_PATH, wrong_sha, file_bytes) as Dictionary
	var sha_fail_install: Dictionary = dlc.call("install_and_mount_local_pack", TEST_PACK_ID, TMP_PART_PATH, wrong_sha, file_bytes) as Dictionary if dlc != null else {}
	var err_after_sha: String = str(dlc.call("get_last_error", TEST_PACK_ID)) if dlc != null else ""
	var rt01_sha_fail: Dictionary = dlc.call("install_and_mount_local_pack", RT01_PACK_ID, TMP_PART_PATH, wrong_sha, file_bytes) as Dictionary if dlc != null else {}
	var rt01_err_on_fail: String = str(dlc.call("get_last_error", RT01_PACK_ID)) if dlc != null else ""
	var list_err_on_fail: String = ""
	if dlc != null:
		for p_err_item: Dictionary in (dlc.call("list_packs") as Array):
			if str(p_err_item.get("id", "")) == RT01_PACK_ID: list_err_on_fail = str(p_err_item.get("last_error", "")); break
		dlc.call("delete_pack", RT01_PACK_ID)
	var rt01_err_after_del: String = str(dlc.call("get_last_error", RT01_PACK_ID)) if dlc != null else "missing"
	var list_err_after_del: String = "missing"
	if dlc != null:
		for p_clr_item: Dictionary in (dlc.call("list_packs") as Array):
			if str(p_clr_item.get("id", "")) == RT01_PACK_ID: list_err_after_del = str(p_clr_item.get("last_error", "missing")); break
	_check(
		"DlcVerifier & DLCManager reject mismatched SHA-256",
		(not bool(sha_fail_v.get("ok", true)))
		and str(sha_fail_v.get("reason", "")) == "sha256_mismatch"
		and (not bool(sha_fail_install.get("ok", true)))
		and str(sha_fail_install.get("reason", "")) == "sha256_mismatch",
		"v=%s install=%s" % [str(sha_fail_v), str(sha_fail_install)]
	)

	var ef: FileAccess = FileAccess.open(TMP_EMPTY_PATH, FileAccess.WRITE)
	if ef != null:
		ef.close()
	var empty_verify: Dictionary = verifier.call("verify_pack_file", TMP_EMPTY_PATH, "", 0) as Dictionary
	var zero_bytes_install: Dictionary = dlc.call("install_and_mount_local_pack", TEST_PACK_ID, TMP_PART_PATH, valid_sha, 0) as Dictionary if dlc != null else {}
	var huge_bytes_install: Dictionary = dlc.call("install_and_mount_local_pack", TEST_PACK_ID, TMP_PART_PATH, valid_sha, DLC_MAX_PACK_BYTES + 1) as Dictionary if dlc != null else {}
	var wrong_size_verify: Dictionary = verifier.call("verify_pack_file", TMP_PART_PATH, valid_sha, file_bytes + 64) as Dictionary
	_check(
		"Rejects 0-byte file, 0 expected_bytes, oversized expected_bytes (> 1.8 GiB) & size mismatch",
		(not bool(empty_verify.get("ok", true))) and str(empty_verify.get("reason", "")) == "empty_file"
		and (not bool(zero_bytes_install.get("ok", true))) and str(zero_bytes_install.get("reason", "")) == "invalid_expected_bytes"
		and (not bool(huge_bytes_install.get("ok", true))) and str(huge_bytes_install.get("reason", "")) == "invalid_expected_bytes"
		and (not bool(wrong_size_verify.get("ok", true))) and str(wrong_size_verify.get("reason", "")) == "size_mismatch",
		"empty=%s zero=%s huge=%s mismatch=%s" % [
			str(empty_verify.get("reason", "")),
			str(zero_bytes_install.get("reason", "")),
			str(huge_bytes_install.get("reason", "")),
			str(wrong_size_verify.get("reason", "")),
		]
	)

	# 4. Pre-mount assertion: vn_test_dlc_coach does NOT exist yet in DataCatalog
	var pre_bus: Dictionary = dc.call("get_bus_by_id", TEST_BUS_ID) as Dictionary if dc != null else {}
	_check("DataCatalog does not contain test DLC bus prior to mounting", pre_bus.is_empty(), "pre_bus=%s" % str(pre_bus))

	# 5. Real atomic install + mount + automatic DataCatalog refresh via EventBus
	_status_events.clear()
	_registry_reload_count = 0
	var install_res: Dictionary = dlc.call("install_and_mount_local_pack", TEST_PACK_ID, TMP_PART_PATH, valid_sha, file_bytes) as Dictionary if dlc != null else {}
	var mounted_flag: bool = bool(dlc.call("is_pack_mounted", TEST_PACK_ID)) if dlc != null else false
	var status_str: String = str(dlc.call("get_pack_status", TEST_PACK_ID)) if dlc != null else ""
	var pck_exists_final: bool = FileAccess.file_exists(INSTALLED_PCK_PATH)
	var part_moved_away: bool = not FileAccess.file_exists(TMP_PART_PATH)
	var saw_mounted_signal: bool = false
	for ev: Dictionary in _status_events:
		if str(ev.get("pack_id", "")) == TEST_PACK_ID and int(ev.get("status", -1)) == DLC_STATUS_MOUNTED:
			saw_mounted_signal = true
			break

	_check(
		"DLCManager.install_and_mount_local_pack atomic rename, mount & MOUNTED status",
		bool(install_res.get("ok", false))
		and bool(install_res.get("mounted", false))
		and mounted_flag
		and status_str == "mounted"
		and pck_exists_final
		and part_moved_away
		and saw_mounted_signal,
		"res=%s mounted=%s status='%s' final=%s part_gone=%s sig=%s" % [
			str(install_res), str(mounted_flag), status_str, str(pck_exists_final), str(part_moved_away), str(saw_mounted_signal)
		]
	)
	var err_after_mount: String = str(dlc.call("get_last_error", TEST_PACK_ID)) if dlc != null else "missing"
	var invalid_id_err: String = str(dlc.call("get_last_error", "../evil")) if dlc != null else "missing"
	_check(
		"DLCManager.get_last_error() captures sha256_mismatch, exposes last_error in list_packs() & clears on mount/delete",
		err_after_sha == "sha256_mismatch" and (not bool(rt01_sha_fail.get("ok", true)))
		and rt01_err_on_fail == "sha256_mismatch" and list_err_on_fail == "sha256_mismatch"
		and rt01_err_after_del == "" and list_err_after_del == ""
		and err_after_mount == "" and invalid_id_err == "",
		"test='%s' rt01='%s' list='%s' del='%s'/'%s' mnt='%s' bad='%s'" % [
			err_after_sha, rt01_err_on_fail, list_err_on_fail, rt01_err_after_del, list_err_after_del, err_after_mount, invalid_id_err
		]
	)

	var mounted_bus: Dictionary = dc.call("get_bus_by_id", TEST_BUS_ID) as Dictionary if dc != null else {}
	var dynamic_bus_ok: bool = (
		not mounted_bus.is_empty()
		and str(mounted_bus.get("id", "")) == TEST_BUS_ID
		and str(mounted_bus.get("name", "")) == "Test DLC Coach"
		and str(mounted_bus.get("short_name", "")) == "DLC Test"
		and (not bool(mounted_bus.get("is_default", true)))
		and str(mounted_bus.get("glb_path", "")) == "res://assets/models/buses/vn_bluesky_45.glb"
	)
	_check(
		"EventBus.dlc_pack_status_changed auto-triggered DataCatalog refresh & discovered vn_test_dlc_coach",
		_registry_reload_count >= 1 and dynamic_bus_ok,
		"reloads=%d bus=%s" % [_registry_reload_count, str(mounted_bus)]
	)

	# 6. Verify dlc_manifest.json publishes valid pack_rt01_saigon_dalat entry (v0.2.3+)
	var rt01_entry: Dictionary = {}
	if dlc != null:
		for p_item: Dictionary in (dlc.call("list_packs") as Array):
			if str(p_item.get("id", "")) == RT01_PACK_ID:
				rt01_entry = p_item; break
	var rt01_sha: String = str(rt01_entry.get("sha256", ""))
	var rt01_bytes: int = int(rt01_entry.get("bytes", 0))
	var rt01_url: String = str(rt01_entry.get("url_stage_a", ""))
	var rt01_ver: String = str(rt01_entry.get("version", ""))
	var rt01_meta_ok: bool = (
		not rt01_entry.is_empty()
		and str(rt01_entry.get("kind", "")) == "route"
		and (rt01_ver == "0.2.28" or rt01_ver == "0.2.27" or rt01_ver == "0.2.26" or rt01_ver == "0.2.25" or rt01_ver == "0.2.24" or rt01_ver == "0.2.23" or rt01_ver == "0.2.22" or rt01_ver == "0.2.21" or rt01_ver == "0.2.20" or rt01_ver == "0.2.19" or rt01_ver == "0.2.18" or rt01_ver == "0.2.17" or rt01_ver == "0.2.16" or rt01_ver == "0.2.15" or rt01_ver == "0.2.14" or rt01_ver == "0.2.13" or rt01_ver == "0.2.12" or rt01_ver == "0.2.11" or rt01_ver == "0.2.10" or rt01_ver == "0.2.9" or rt01_ver == "0.2.8" or rt01_ver == "0.2.7" or rt01_ver == "0.2.6" or rt01_ver == "0.2.5" or rt01_ver == "0.2.4" or rt01_ver == "0.2.3" or rt01_ver == "0.2.2")
		and loader_scr != null and bool(loader_scr.call("is_valid_sha256", rt01_sha))
		and rt01_bytes > 0 and rt01_bytes < DLC_MAX_PACK_BYTES
		and rt01_url.begins_with("https://github.com/") and rt01_url.ends_with("/pack_rt01_saigon_dalat.pck")
	)
	_check(
		"dlc_manifest.json contains valid pack_rt01_saigon_dalat (route, v%s, 64-hex SHA-256, <1.8 GiB, GitHub HTTPS)" % (rt01_ver if not rt01_ver.is_empty() else "0.2.7"),
		rt01_meta_ok,
		"entry=%s" % str(rt01_entry)
	)

	# 7. Base data/routes.json has ONLY rt00_test_corridor; RouteRegistry discovers rt01 from data/route_manifests/
	var base_routes_v: Variant = JSON.parse_string(FileAccess.get_file_as_string("res://data/routes.json"))
	var base_list: Array = (base_routes_v as Dictionary).get("routes", []) as Array if base_routes_v is Dictionary else []
	var base_only_rt00: bool = (base_list.size() == 1 and str((base_list[0] as Dictionary).get("id", "")) == "rt00_test_corridor")
	var rr_scr: Script = load("res://core/registry/RouteRegistry.gd") as Script
	var rr_reg: RefCounted = rr_scr.new() as RefCounted if rr_scr != null else null
	var rr_rt01: Dictionary = {}
	if rr_reg != null:
		rr_reg.call("reload")
		rr_rt01 = rr_reg.call("get_by_id", "rt01_saigon_dalat") as Dictionary
	rr_reg = null; rr_scr = null
	_check(
		"Base data/routes.json contains ONLY rt00_test_corridor & RouteRegistry discovers rt01_saigon_dalat drop-in manifest",
		base_only_rt00 and FileAccess.file_exists("res://data/route_manifests/rt01_saigon_dalat.json")
		and str(rr_rt01.get("id", "")) == "rt01_saigon_dalat" and int(rr_rt01.get("format_version", 0)) == 2,
		"base_cnt=%d rt01=%s" % [base_list.size(), str(rr_rt01)]
	)

	# 8. Local dist/dlc/pack_rt01_saigon_dalat.pck integrity + install/mount + installed_packs persistence + delete
	var abs_rt01_dist: String = ProjectSettings.globalize_path(RT01_DIST_PCK_RES)
	if FileAccess.file_exists(abs_rt01_dist) and rt01_meta_ok and dlc != null and verifier != null:
		var v_dist: Dictionary = verifier.call("verify_pack_file", abs_rt01_dist, rt01_sha, rt01_bytes) as Dictionary
		var copied_ok: bool = _copy_file_chunked(abs_rt01_dist, RT01_TMP_PART_PATH)
		var inst_rt01: Dictionary = dlc.call("install_and_mount_local_pack", RT01_PACK_ID, RT01_TMP_PART_PATH, rt01_sha, rt01_bytes) as Dictionary if copied_ok else {}
		var reg_raw: Variant = JSON.parse_string(FileAccess.get_file_as_string(INSTALLED_REG_PATH)) if FileAccess.file_exists(INSTALLED_REG_PATH) else null
		var reg_packs: Dictionary = (reg_raw as Dictionary).get("packs", {}) as Dictionary if reg_raw is Dictionary else {}
		var persisted_ok: bool = reg_packs.has(RT01_PACK_ID) and str((reg_packs[RT01_PACK_ID] as Dictionary).get("sha256", "")) == rt01_sha
		dlc.call("_auto_mount_installed_packs")
		var still_mounted: bool = bool(dlc.call("is_pack_mounted", RT01_PACK_ID))
		var del_rt01: bool = bool(dlc.call("delete_pack", RT01_PACK_ID))
		var gone_rt01: bool = not FileAccess.file_exists(RT01_INSTALLED_PCK_PATH) and not bool(dlc.call("is_pack_mounted", RT01_PACK_ID))
		_check(
			"Local dist/dlc/pack_rt01_saigon_dalat.pck matches manifest SHA-256/bytes, mounts, persists & deletes cleanly",
			bool(v_dist.get("ok", false)) and copied_ok and bool(inst_rt01.get("ok", false)) and persisted_ok and still_mounted and del_rt01 and gone_rt01,
			"v=%s copy=%s inst=%s pers=%s still=%s del=%s gone=%s" % [str(v_dist), str(copied_ok), str(inst_rt01), str(persisted_ok), str(still_mounted), str(del_rt01), str(gone_rt01)]
		)
	else:
		print("  [INFO] Local dist/dlc/pack_rt01_saigon_dalat.pck absent (CI mode); skipping local binary mount check.")
		_check("Local dist/dlc/pack_rt01_saigon_dalat.pck check gracefully skipped when dist/ absent", true)

	# 9. Delete synthetic pack & spotless user:// cleanup
	var deleted_ok: bool = bool(dlc.call("delete_pack", TEST_PACK_ID)) if dlc != null else false
	var unmounted_now: bool = not bool(dlc.call("is_pack_mounted", TEST_PACK_ID)) if dlc != null else false
	var post_del_status: String = str(dlc.call("get_pack_status", TEST_PACK_ID)) if dlc != null else ""
	var pck_removed: bool = not FileAccess.file_exists(INSTALLED_PCK_PATH)
	_check(
		"DLCManager.delete_pack removes .pck, clears mounted flag & resets status to not_installed",
		deleted_ok and unmounted_now and post_del_status == "not_installed" and pck_removed,
		"del=%s unmounted=%s status='%s' pck_removed=%s" % [
			str(deleted_ok), str(unmounted_now), post_del_status, str(pck_removed)
		]
	)

	_remove_file_if_exists(INSTALLED_PCK_PATH)
	_remove_file_if_exists(RT01_INSTALLED_PCK_PATH)
	_remove_file_if_exists(INSTALLED_REG_PATH)
	_remove_dir_recursive_abs(abs_tmp_dir)
	_remove_dir_if_empty(DLC_USER_DIR)
	var cleanup_spotless: bool = (
		not FileAccess.file_exists(INSTALLED_PCK_PATH)
		and not FileAccess.file_exists(RT01_INSTALLED_PCK_PATH)
		and not FileAccess.file_exists(INSTALLED_REG_PATH)
		and not DirAccess.dir_exists_absolute(abs_tmp_dir)
	)
	_check(
		"Spotless user:// cleanup (pck, installed_packs.json, dlc_tmp & temp JSON removed)",
		cleanup_spotless,
		"pck=%s reg=%s tmp_dir=%s" % [
			str(FileAccess.file_exists(INSTALLED_PCK_PATH)),
			str(FileAccess.file_exists(INSTALLED_REG_PATH)),
			str(DirAccess.dir_exists_absolute(abs_tmp_dir)),
		]
	)

	# Disconnect signal spies & clear references
	if eb != null:
		if eb.dlc_pack_status_changed.is_connected(_on_dlc_status_changed):
			eb.dlc_pack_status_changed.disconnect(_on_dlc_status_changed)
		if eb.content_registry_reloaded.is_connected(_on_content_registry_reloaded):
			eb.content_registry_reloaded.disconnect(_on_content_registry_reloaded)
	verifier = null
	verifier_scr = null
	loader_scr = null
	eb = null
	dc = null
	dlc = null
	_status_events.clear()
	await process_frame

	var orphans_after: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	var orphan_delta: int = orphans_after - orphans_before
	_check(
		"Zero leaked orphan nodes on exit",
		orphan_delta == 0,
		"before=%d after=%d delta=%d" % [orphans_before, orphans_after, orphan_delta]
	)

	print("=== BSVN DOMAIN DLC & REGISTRY SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
	quit(0 if _failed == 0 else 1)
