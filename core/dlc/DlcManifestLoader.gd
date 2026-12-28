extends RefCounted

# Modular Asset-Only .pck DLC Manifest Loader & Schema Validator
# Enforces ADR-0002 / ADR-0007 / Contract 5 (docs/studio/contracts/dlc_store.md).

const PACK_ID_MAX_LEN: int = 64
const DEFAULT_STAGE: String = "stage_a_market_test"
const VALID_PACK_KINDS: Array[String] = ["route", "fleet", "media"]
const STATUS_LABELS: Array[String] = [
	"not_installed", "downloading", "verifying", "mounted", "update_available", "error",
]


static func is_valid_pack_id(pack_id: String) -> bool:
	var clean: String = pack_id.strip_edges()
	if clean.is_empty() or clean != pack_id or clean.length() > PACK_ID_MAX_LEN:
		return false
	if clean.contains("..") or clean.contains("/") or clean.contains("\\") or clean.contains(":"):
		return false
	for i: int in range(clean.length()):
		var c: int = clean.unicode_at(i)
		var alnum: bool = (c >= 48 and c <= 57) or (c >= 65 and c <= 90) or (c >= 97 and c <= 122)
		if i == 0 and not alnum:
			return false
		if not alnum and c != 95 and c != 45:
			return false
	return true


static func is_valid_sha256(hex_str: String) -> bool:
	var clean: String = hex_str.strip_edges()
	if clean.length() != 64:
		return false
	for i: int in range(64):
		var c: int = clean.unicode_at(i)
		if not ((c >= 48 and c <= 57) or (c >= 65 and c <= 70) or (c >= 97 and c <= 102)):
			return false
	return true


static func is_valid_url(url: String, require_https: bool = false) -> bool:
	var clean: String = url.strip_edges()
	if clean.is_empty() or clean.length() > 2048:
		return false
	for i: int in range(clean.length()):
		var c: int = clean.unicode_at(i)
		if c <= 32 or c == 127:
			return false
	var low: String = clean.to_lower()
	if require_https:
		return low.begins_with("https://") and clean.length() > 8
	return (low.begins_with("https://") and clean.length() > 8) or (low.begins_with("http://") and clean.length() > 7)


static func compare_semver(ver_a: String, ver_b: String) -> int:
	var pa: PackedStringArray = ver_a.strip_edges().split(".")
	var pb: PackedStringArray = ver_b.strip_edges().split(".")
	for i: int in range(maxi(pa.size(), pb.size())):
		var na: int = _parse_ver_part(pa[i]) if i < pa.size() else 0
		var nb: int = _parse_ver_part(pb[i]) if i < pb.size() else 0
		if na != nb:
			return -1 if na < nb else 1
	return 0


static func status_to_string(code: int) -> String:
	return STATUS_LABELS[code] if (code >= 0 and code < STATUS_LABELS.size()) else "not_installed"

static func get_project_version() -> String:
	var ver: String = str(ProjectSettings.get_setting("application/config/version", "0.1.16")).strip_edges()
	return ver if not ver.is_empty() else "0.1.16"

static func find_pack_entry(manifest: Dictionary, pack_id: String) -> Dictionary:
	var raw_packs: Variant = manifest.get("packs", [])
	if raw_packs is Array:
		for item: Variant in (raw_packs as Array):
			if item is Dictionary and str((item as Dictionary).get("id", "")) == pack_id:
				return item as Dictionary
	return {}

static func build_manifest_info(manifest: Dictionary, mounted_count: int) -> Dictionary:
	var packs_arr: Variant = manifest.get("packs", [])
	return {
		"schema_version": int(manifest.get("schema_version", 1)), "stage": str(manifest.get("stage", DEFAULT_STAGE)),
		"engine_version": str(manifest.get("engine_version", GameConstants.TARGET_ENGINE_VERSION)),
		"base_version": str(manifest.get("base_version", get_project_version())), "asset_only": bool(manifest.get("asset_only", true)),
		"max_pack_bytes": int(manifest.get("max_pack_bytes", GameConstants.DLC_MAX_PACK_BYTES)),
		"stream_chunk_bytes": int(manifest.get("stream_chunk_bytes", GameConstants.DLC_STREAM_CHUNK_BYTES)),
		"hash_chunk_bytes": int(manifest.get("hash_chunk_bytes", GameConstants.DLC_HASH_CHUNK_BYTES)),
		"size_thresholds_mb": (manifest.get("size_thresholds_mb", {}) as Dictionary).duplicate(true),
		"pack_count": (packs_arr as Array).size() if packs_arr is Array else 0, "mounted_count": mounted_count,
	}

static func _parse_ver_part(raw: String) -> int:
	var digits: String = ""
	for i: int in range(raw.length()):
		var c: int = raw.unicode_at(i)
		if c >= 48 and c <= 57:
			digits += raw.substr(i, 1)
		else:
			break
	return digits.to_int() if not digits.is_empty() else 0


func load_bundled_manifest(res_path: String = "") -> Dictionary:
	var target: String = res_path.strip_edges()
	if target.is_empty():
		target = GameConstants.DLC_MANIFEST_RES_PATH
	var parsed: Dictionary = _load_manifest_file(target)
	return parsed if not parsed.is_empty() else _build_fallback_manifest()


func load_cached_manifest(cache_path: String = "") -> Dictionary:
	var target: String = cache_path.strip_edges()
	if target.is_empty():
		target = GameConstants.DLC_MANIFEST_CACHE_PATH
	return _load_manifest_file(target)


func parse_manifest_text(raw_text: String) -> Dictionary:
	if raw_text.strip_edges().is_empty():
		return {}
	var parser := JSON.new()
	if parser.parse(raw_text) != OK:
		return {}
	var checked: Dictionary = validate_manifest(parser.data)
	return checked.get("manifest", {}) as Dictionary if bool(checked.get("ok", false)) else {}


func save_cached_manifest(manifest: Dictionary, cache_path: String = "") -> Error:
	var checked: Dictionary = validate_manifest(manifest)
	if not bool(checked.get("ok", false)):
		return ERR_INVALID_DATA
	var target: String = cache_path.strip_edges()
	if target.is_empty():
		target = GameConstants.DLC_MANIFEST_CACHE_PATH
	if target.contains(".."):
		return ERR_INVALID_PARAMETER
	var abs_target: String = _to_abs_path(target)
	if abs_target.is_empty():
		return ERR_INVALID_PARAMETER
	var parent_dir: String = abs_target.get_base_dir()
	if not parent_dir.is_empty():
		var mk_err: Error = DirAccess.make_dir_recursive_absolute(parent_dir)
		if mk_err != OK:
			return mk_err
	var tmp_target: String = target + ".tmp"
	var f: FileAccess = FileAccess.open(tmp_target, FileAccess.WRITE)
	if f == null:
		return FileAccess.get_open_error()
	f.store_string(JSON.stringify(checked.get("manifest", {}), "\t"))
	f.close()
	var abs_tmp: String = _to_abs_path(tmp_target)
	if FileAccess.file_exists(target):
		DirAccess.remove_absolute(abs_target)
	var ren_err: Error = DirAccess.rename_absolute(abs_tmp, abs_target)
	if ren_err != OK:
		DirAccess.remove_absolute(abs_tmp)
	return ren_err


func validate_manifest(raw_data: Variant) -> Dictionary:
	if not (raw_data is Dictionary):
		return {"ok": false, "reason": "manifest_not_dictionary", "manifest": {}}
	var data: Dictionary = raw_data as Dictionary
	var schema_ver: int = _to_exact_int(data.get("schema_version", -1))
	if schema_ver < 1:
		return {"ok": false, "reason": "invalid_schema_version", "manifest": {}}
	var asset_only_val: Variant = data.get("asset_only", false)
	if typeof(asset_only_val) != TYPE_BOOL or not bool(asset_only_val):
		return {"ok": false, "reason": "asset_only_required", "manifest": {}}
	var hard_cap: int = GameConstants.DLC_MAX_PACK_BYTES
	var max_pack_bytes: int = _to_exact_int(data.get("max_pack_bytes", hard_cap))
	if max_pack_bytes <= 0 or max_pack_bytes > hard_cap:
		return {"ok": false, "reason": "max_pack_bytes_out_of_bounds", "manifest": {}}
	var raw_packs: Variant = data.get("packs", null)
	if not (raw_packs is Array):
		return {"ok": false, "reason": "packs_not_array", "manifest": {}}

	var clean_packs: Array[Dictionary] = []
	var seen_ids: Dictionary = {}
	for item: Variant in (raw_packs as Array):
		var pc: Dictionary = validate_pack_entry(item, max_pack_bytes)
		if not bool(pc.get("ok", false)):
			return {"ok": false, "reason": "invalid_pack:" + str(pc.get("reason", "")), "manifest": {}}
		var cp: Dictionary = pc.get("pack", {}) as Dictionary
		var pid: String = str(cp.get("id", ""))
		if seen_ids.has(pid):
			return {"ok": false, "reason": "duplicate_pack_id:" + pid, "manifest": {}}
		seen_ids[pid] = true
		clean_packs.append(cp)

	var stream_chunk: int = _to_exact_int_or(data.get("stream_chunk_bytes", GameConstants.DLC_STREAM_CHUNK_BYTES), GameConstants.DLC_STREAM_CHUNK_BYTES)
	var hash_chunk: int = _to_exact_int_or(data.get("hash_chunk_bytes", GameConstants.DLC_HASH_CHUNK_BYTES), GameConstants.DLC_HASH_CHUNK_BYTES)
	var clean_manifest: Dictionary = {
		"schema_version": schema_ver,
		"stage": _safe_str(data.get("stage", DEFAULT_STAGE), DEFAULT_STAGE),
		"engine_version": _safe_str(data.get("engine_version", GameConstants.TARGET_ENGINE_VERSION), GameConstants.TARGET_ENGINE_VERSION),
		"base_version": _safe_str(data.get("base_version", get_project_version()), get_project_version()),
		"asset_only": true,
		"size_thresholds_mb": _sanitize_thresholds(data.get("size_thresholds_mb", {})),
		"max_pack_bytes": max_pack_bytes,
		"stream_chunk_bytes": stream_chunk,
		"hash_chunk_bytes": hash_chunk,
		"packs": clean_packs,
	}
	return {"ok": true, "reason": "ok", "manifest": clean_manifest}


func validate_pack_entry(raw_entry: Variant, max_pack_bytes: int = 0) -> Dictionary:
	if not (raw_entry is Dictionary):
		return {"ok": false, "reason": "entry_not_dictionary", "pack": {}}
	var entry: Dictionary = raw_entry as Dictionary
	var cap: int = mini(max_pack_bytes, GameConstants.DLC_MAX_PACK_BYTES) if max_pack_bytes > 0 else GameConstants.DLC_MAX_PACK_BYTES
	var pid: String = _safe_str(entry.get("id", ""), "")
	if not is_valid_pack_id(pid):
		return {"ok": false, "reason": "invalid_pack_id", "pack": {}}
	var byte_size: int = _to_exact_int(entry.get("bytes", -1))
	if byte_size <= 0 or byte_size > cap:
		return {"ok": false, "reason": "invalid_pack_bytes", "pack": {}}
	var sha_raw: String = _safe_str(entry.get("sha256", ""), "")
	if not is_valid_sha256(sha_raw):
		return {"ok": false, "reason": "invalid_sha256", "pack": {}}
	var kind: String = _safe_str(entry.get("kind", "media"), "media").to_lower()
	if not (kind in VALID_PACK_KINDS):
		kind = "media"
	var url_a: String = _safe_str(entry.get("url_stage_a", entry.get("url", "")), "")
	var url_b: String = _safe_str(entry.get("url_stage_b", ""), "")
	if not url_a.is_empty() and not is_valid_url(url_a, false):
		return {"ok": false, "reason": "invalid_url_stage_a", "pack": {}}
	if not url_b.is_empty() and not is_valid_url(url_b, false):
		return {"ok": false, "reason": "invalid_url_stage_b", "pack": {}}
	var clean_deps: Array[String] = []
	if entry.has("depends_on"):
		var raw_deps: Variant = entry.get("depends_on")
		if not (raw_deps is Array):
			return {"ok": false, "reason": "invalid_depends_on", "pack": {}}
		var seen_deps: Dictionary = {}
		for dep_item: Variant in (raw_deps as Array):
			if typeof(dep_item) != TYPE_STRING:
				return {"ok": false, "reason": "invalid_depends_on", "pack": {}}
			var dep_id: String = dep_item as String
			if not is_valid_pack_id(dep_id) or dep_id == pid:
				return {"ok": false, "reason": "invalid_depends_on", "pack": {}}
			if not seen_deps.has(dep_id):
				seen_deps[dep_id] = true
				clean_deps.append(dep_id)
	return {
		"ok": true,
		"reason": "ok",
		"pack": {
			"id": pid, "kind": kind,
			"version": _safe_str(entry.get("version", "0.1.0"), "0.1.0"),
			"min_base_version": _safe_str(entry.get("min_base_version", "0.1.0"), "0.1.0"),
			"bytes": byte_size, "sha256": sha_raw.to_lower(),
			"url_stage_a": url_a, "url_stage_b": url_b,
			"title_vi": _safe_str(entry.get("title_vi", pid), pid),
			"title_en": _safe_str(entry.get("title_en", pid), pid),
			"depends_on": clean_deps,
		},
	}


func merge_manifests(bundled: Dictionary, remote: Dictionary) -> Dictionary:
	var b_chk: Dictionary = validate_manifest(bundled)
	var r_chk: Dictionary = validate_manifest(remote)
	if not bool(b_chk.get("ok", false)) and not bool(r_chk.get("ok", false)):
		return _build_fallback_manifest()
	if not bool(r_chk.get("ok", false)):
		return (b_chk.get("manifest", {}) as Dictionary).duplicate(true)
	if not bool(b_chk.get("ok", false)):
		return (r_chk.get("manifest", {}) as Dictionary).duplicate(true)

	var b_man: Dictionary = b_chk.get("manifest", {}) as Dictionary
	var r_man: Dictionary = r_chk.get("manifest", {}) as Dictionary
	var merged: Dictionary = b_man.duplicate(true)
	var max_b: int = mini(int(r_man.get("max_pack_bytes", GameConstants.DLC_MAX_PACK_BYTES)), GameConstants.DLC_MAX_PACK_BYTES)
	merged["stage"] = str(r_man.get("stage", merged.get("stage", DEFAULT_STAGE)))
	merged["engine_version"] = str(r_man.get("engine_version", merged.get("engine_version", GameConstants.TARGET_ENGINE_VERSION)))
	var b_ver: String = str(b_man.get("base_version", get_project_version()))
	var r_ver: String = str(r_man.get("base_version", ""))
	merged["base_version"] = r_ver if (not r_ver.is_empty() and compare_semver(r_ver, b_ver) >= 0) else b_ver
	merged["asset_only"] = true
	merged["max_pack_bytes"] = max_b
	merged["stream_chunk_bytes"] = int(r_man.get("stream_chunk_bytes", GameConstants.DLC_STREAM_CHUNK_BYTES))
	merged["hash_chunk_bytes"] = int(r_man.get("hash_chunk_bytes", GameConstants.DLC_HASH_CHUNK_BYTES))
	merged["size_thresholds_mb"] = (r_man.get("size_thresholds_mb", merged.get("size_thresholds_mb", {})) as Dictionary).duplicate(true)

	var ordered_ids: Array[String] = []
	var by_id: Dictionary = {}
	for src: Variant in [b_man.get("packs", []), r_man.get("packs", [])]:
		if src is Array:
			for item: Variant in (src as Array):
				if item is Dictionary:
					var p: Dictionary = (item as Dictionary).duplicate(true)
					p["depends_on"] = _copy_string_array(p.get("depends_on", []))
					var pid: String = str(p.get("id", ""))
					if not pid.is_empty() and int(p.get("bytes", 0)) <= max_b:
						if not by_id.has(pid):
							ordered_ids.append(pid)
							by_id[pid] = p
						elif compare_semver(str(p.get("version", "0.0.0")), str((by_id[pid] as Dictionary).get("version", "0.0.0"))) >= 0:
							by_id[pid] = p
	var merged_packs: Array[Dictionary] = []
	for pid: String in ordered_ids:
		merged_packs.append(by_id[pid] as Dictionary)
	merged["packs"] = merged_packs
	return merged


func _load_manifest_file(path: String) -> Dictionary:
	if path.is_empty() or not FileAccess.file_exists(path):
		return {}
	var f: FileAccess = FileAccess.open(path, FileAccess.READ)
	if f == null:
		return {}
	var raw_text: String = f.get_as_text()
	f.close()
	return parse_manifest_text(raw_text)

func _build_fallback_manifest() -> Dictionary:
	return {
		"schema_version": 1, "stage": DEFAULT_STAGE,
		"engine_version": GameConstants.TARGET_ENGINE_VERSION, "base_version": get_project_version(), "asset_only": true,
		"size_thresholds_mb": {"green_max": GameConstants.SIZE_GREEN_MAX_MB, "amber_max": GameConstants.SIZE_AMBER_MAX_MB, "hard_max": GameConstants.SIZE_HARD_FAIL_MB},
		"max_pack_bytes": GameConstants.DLC_MAX_PACK_BYTES, "stream_chunk_bytes": GameConstants.DLC_STREAM_CHUNK_BYTES,
		"hash_chunk_bytes": GameConstants.DLC_HASH_CHUNK_BYTES, "packs": [] as Array[Dictionary],
	}

func _sanitize_thresholds(raw: Variant) -> Dictionary:
	var src: Dictionary = raw as Dictionary if raw is Dictionary else {}
	return {
		"green_max": _to_exact_int_or(src.get("green_max", GameConstants.SIZE_GREEN_MAX_MB), GameConstants.SIZE_GREEN_MAX_MB),
		"amber_max": _to_exact_int_or(src.get("amber_max", GameConstants.SIZE_AMBER_MAX_MB), GameConstants.SIZE_AMBER_MAX_MB),
		"hard_max": _to_exact_int_or(src.get("hard_max", GameConstants.SIZE_HARD_FAIL_MB), GameConstants.SIZE_HARD_FAIL_MB),
	}

func _to_exact_int(v: Variant) -> int:
	if typeof(v) == TYPE_INT:
		return int(v)
	if typeof(v) == TYPE_FLOAT:
		var fv: float = float(v)
		return int(fv) if (is_finite(fv) and floor(fv) == fv) else -1
	return -1

func _to_exact_int_or(v: Variant, fallback: int) -> int:
	var parsed: int = _to_exact_int(v)
	return parsed if parsed > 0 else fallback

func _safe_str(v: Variant, fallback: String) -> String:
	return (v as String).strip_edges() if typeof(v) == TYPE_STRING else fallback

func _copy_string_array(raw: Variant) -> Array[String]:
	var out: Array[String] = []
	if raw is Array:
		for item: Variant in (raw as Array):
			if typeof(item) == TYPE_STRING:
				out.append(item as String)
	return out

func _to_abs_path(path: String) -> String:
	return ProjectSettings.globalize_path(path) if (path.begins_with("user://") or path.begins_with("res://")) else path
