extends SceneTree

# Native Godot 4.7.2 Asset-Only .pck DLC Pack Builder for rt01_saigon_dalat (ADR-0002 / ADR-0007)
# Packs route manifest, route JSONs, baked sectors, assets/world_vn/, and every res://.godot/imported/
# artifact referenced by included .import files (iOS/Android .etc2.ctex + Desktop QA .s3tc.ctex).
# Optional CLI arg: --out <abs_or_res_path> (defaults to res://dist/dlc/pack_rt01_saigon_dalat.pck)

const DEFAULT_OUT_RES: String = "res://dist/dlc/pack_rt01_saigon_dalat.pck"
const ROUTE_MANIFEST_RES: String = "res://data/route_manifests/rt01_saigon_dalat.json"
const INCLUDE_DIRS: Array[String] = [
	"res://data/routes/rt01_saigon_dalat",
	"res://assets/routes_baked/rt01_saigon_dalat",
	"res://assets/world_vn",
]
const FORBIDDEN_EXTS: Array[String] = [
	".gd", ".gdc", ".gde", ".gdshader", ".gdextension", ".cs",
	".py", ".sh", ".ps1", ".dylib", ".so", ".dll", ".exe",
]
const SKIP_FILENAMES: Array[String] = [".gdignore", ".ds_store", "thumbs.db", ".gitkeep"]
const SKIP_DIRS: Array[String] = [".git", ".godot", "__pycache__"]
const FALLBACK_MAX_PACK_BYTES: int = 1932735283
const HASH_CHUNK_BYTES: int = 1048576

func _initialize() -> void:
	call_deferred("_run_build")

func _run_build() -> void:
	await process_frame
	var max_pack_bytes: int = _get_max_pack_bytes()
	var out_arg: String = _parse_out_arg()
	var abs_out: String = _resolve_abs_out(out_arg)
	if abs_out.is_empty():
		_fail("Invalid output path: '%s'" % out_arg); return

	var entries: Dictionary = {}
	var import_files: Array[String] = []
	var errors: Array[String] = []

	if FileAccess.file_exists(ROUTE_MANIFEST_RES):
		entries[ROUTE_MANIFEST_RES] = ProjectSettings.globalize_path(ROUTE_MANIFEST_RES)
	for dir_res: String in INCLUDE_DIRS:
		_collect_dir_recursive(dir_res, entries, import_files, errors)

	var source_count: int = entries.size()
	import_files.sort()
	var imported_added: int = 0
	for imp_res: String in import_files:
		var refs: Array[String] = []
		_parse_import_refs(imp_res, str(entries.get(imp_res, "")), refs, errors)
		for ref_res: String in refs:
			if ref_res.contains(".."):
				errors.append("Unsafe path traversal in %s -> %s" % [imp_res, ref_res])
				continue
			var abs_ref: String = ProjectSettings.globalize_path(ref_res)
			if not FileAccess.file_exists(abs_ref):
				errors.append("Missing imported artifact on disk: %s (from %s)" % [ref_res, imp_res])
				continue
			if not entries.has(ref_res):
				entries[ref_res] = abs_ref
				imported_added += 1

	var res_paths: Array = entries.keys()
	res_paths.sort()
	if res_paths.is_empty():
		errors.append("No files collected for pack_rt01_saigon_dalat.pck")

	var raw_bytes_total: int = 0
	for rp_v: Variant in res_paths:
		var rp: String = str(rp_v)
		var ap: String = str(entries[rp])
		if rp.contains("..") or _is_forbidden_path(rp) or _is_forbidden_path(ap):
			errors.append("Asset-Only DLC violation: forbidden entry '%s'" % rp)
			continue
		if not FileAccess.file_exists(ap):
			errors.append("Source file missing on disk: '%s' (%s)" % [rp, ap])
			continue
		var rf: FileAccess = FileAccess.open(ap, FileAccess.READ)
		if rf == null:
			errors.append("Unreadable source file: '%s'" % ap)
			continue
		raw_bytes_total += rf.get_length()
		rf.close()

	if raw_bytes_total >= max_pack_bytes:
		errors.append("Raw payload %d B >= %d B (1.8 GiB DLC cap)" % [raw_bytes_total, max_pack_bytes])
	if not errors.is_empty():
		for e: String in errors:
			print("[RT01_PCK_FAIL] %s" % e)
		quit(1); return

	var out_dir: String = abs_out.get_base_dir()
	var mk_err: Error = DirAccess.make_dir_recursive_absolute(out_dir)
	if mk_err != OK:
		_fail("Failed creating output dir '%s' (err=%d)" % [out_dir, mk_err]); return

	var tmp_out: String = abs_out + ".tmp"
	_cleanup_file(tmp_out)

	var packer := PCKPacker.new()
	var start_err: Error = packer.pck_start(tmp_out)
	if start_err != OK:
		_fail("PCKPacker.pck_start failed on '%s' (err=%d)" % [tmp_out, start_err]); return
	for rp_v: Variant in res_paths:
		var rp: String = str(rp_v)
		var add_err: Error = packer.add_file(rp, str(entries[rp]))
		if add_err != OK:
			_cleanup_file(tmp_out)
			_fail("PCKPacker.add_file failed for '%s' (err=%d)" % [rp, add_err]); return
	var flush_err: Error = packer.flush(false)
	packer = null
	if flush_err != OK or not FileAccess.file_exists(tmp_out):
		_cleanup_file(tmp_out)
		_fail("PCKPacker.flush failed (err=%d)" % flush_err); return

	var check_f: FileAccess = FileAccess.open(tmp_out, FileAccess.READ)
	if check_f == null:
		_cleanup_file(tmp_out)
		_fail("Cannot open built pack '%s' for verification" % tmp_out); return
	var pck_bytes: int = check_f.get_length()
	var magic: PackedByteArray = check_f.get_buffer(4)
	check_f.close()

	if pck_bytes <= 0 or pck_bytes >= max_pack_bytes:
		_cleanup_file(tmp_out)
		_fail("Built .pck size out of bounds: %d B (cap %d B)" % [pck_bytes, max_pack_bytes]); return
	if magic.size() != 4 or magic[0] != 0x47 or magic[1] != 0x44 or magic[2] != 0x50 or magic[3] != 0x43:
		_cleanup_file(tmp_out)
		_fail("Built .pck missing GDPC magic header"); return

	_cleanup_file(abs_out)
	var ren_err: Error = DirAccess.rename_absolute(tmp_out, abs_out)
	if ren_err != OK:
		_cleanup_file(tmp_out)
		_fail("Failed atomic rename '%s' -> '%s' (err=%d)" % [tmp_out, abs_out, ren_err]); return

	var sha256_hex: String = _compute_sha256_chunked(abs_out)
	if sha256_hex.length() != 64:
		_fail("Failed computing 1 MiB chunked SHA-256 for '%s'" % abs_out); return

	print("[RT01_PCK_INFO] sources=%d imports=%d imported_artifacts=%d raw_mb=%.2f pck_mb=%.2f" % [
		source_count, import_files.size(), imported_added,
		float(raw_bytes_total) / 1048576.0, float(pck_bytes) / 1048576.0,
	])
	print("[RT01_PCK_OK] path=%s files=%d bytes=%d sha256=%s" % [abs_out, res_paths.size(), pck_bytes, sha256_hex])
	quit(0)

func _get_max_pack_bytes() -> int:
	var gc: Node = root.get_node_or_null("GameConstants")
	if gc != null:
		var v: Variant = gc.get("DLC_MAX_PACK_BYTES")
		if typeof(v) == TYPE_INT and int(v) > 0:
			return int(v)
	return FALLBACK_MAX_PACK_BYTES

func _parse_out_arg() -> String:
	for args_arr: PackedStringArray in [OS.get_cmdline_user_args(), OS.get_cmdline_args()]:
		for i: int in range(args_arr.size()):
			var tok: String = args_arr[i].strip_edges()
			if tok == "--out" and i + 1 < args_arr.size():
				var val: String = args_arr[i + 1].strip_edges()
				if not val.is_empty(): return val
			elif tok.begins_with("--out="):
				var val: String = tok.substr("--out=".length()).strip_edges()
				if not val.is_empty(): return val
	return DEFAULT_OUT_RES

func _resolve_abs_out(out_arg: String) -> String:
	var clean: String = out_arg.strip_edges()
	if clean.is_empty() or clean.contains(".."):
		return ""
	return ProjectSettings.globalize_path(clean) if (clean.begins_with("res://") or clean.begins_with("user://")) else clean

func _collect_dir_recursive(dir_res: String, entries: Dictionary, import_files: Array[String], errors: Array[String]) -> void:
	var clean_res: String = dir_res.trim_suffix("/")
	var abs_dir: String = ProjectSettings.globalize_path(clean_res)
	if not DirAccess.dir_exists_absolute(abs_dir):
		return
	var da: DirAccess = DirAccess.open(abs_dir)
	if da == null:
		errors.append("Failed opening directory: %s" % clean_res); return
	da.include_navigational = false
	da.include_hidden = true
	if da.list_dir_begin() != OK:
		errors.append("Failed listing directory: %s" % clean_res); return
	var subdirs: Array[String] = []
	var files: Array[String] = []
	var name_entry: String = da.get_next()
	while not name_entry.is_empty():
		if name_entry != "." and name_entry != "..":
			var low: String = name_entry.to_lower()
			if da.current_is_dir():
				if not (low in SKIP_DIRS): subdirs.append(name_entry)
			elif not (low in SKIP_FILENAMES):
				files.append(name_entry)
		name_entry = da.get_next()
	da.list_dir_end()

	files.sort()
	for fn: String in files:
		var child_res: String = "%s/%s" % [clean_res, fn]
		entries[child_res] = abs_dir.path_join(fn)
		if fn.to_lower().ends_with(".import"):
			import_files.append(child_res)
	subdirs.sort()
	for sd: String in subdirs:
		_collect_dir_recursive("%s/%s" % [clean_res, sd], entries, import_files, errors)

func _parse_import_refs(imp_res: String, abs_imp: String, out_refs: Array[String], errors: Array[String]) -> void:
	var cfg := ConfigFile.new()
	var err: Error = cfg.load(abs_imp)
	if err != OK:
		errors.append("Failed parsing .import ConfigFile: %s (err=%d)" % [imp_res, err]); return
	var found: Dictionary = {}
	if cfg.has_section("deps") and cfg.has_section_key("deps", "dest_files"):
		var raw_dest: Variant = cfg.get_value("deps", "dest_files", [])
		if raw_dest is Array:
			for item: Variant in (raw_dest as Array):
				var p: String = str(item).strip_edges()
				if p.begins_with("res://.godot/imported/"): found[p] = true
	if cfg.has_section("remap"):
		for key: String in cfg.get_section_keys("remap"):
			if key == "path" or key.begins_with("path."):
				var p: String = str(cfg.get_value("remap", key, "")).strip_edges()
				if p.begins_with("res://.godot/imported/"): found[p] = true
	if found.is_empty():
		errors.append("No res://.godot/imported/ targets found in %s" % imp_res); return
	var sorted_refs: Array = found.keys()
	sorted_refs.sort()
	for r_v: Variant in sorted_refs:
		out_refs.append(str(r_v))

func _is_forbidden_path(path: String) -> bool:
	var low: String = path.to_lower()
	for ext: String in FORBIDDEN_EXTS:
		if low.ends_with(ext): return true
	return false

func _compute_sha256_chunked(abs_path: String) -> String:
	var f: FileAccess = FileAccess.open(abs_path, FileAccess.READ)
	if f == null: return ""
	var ctx := HashingContext.new()
	if ctx.start(HashingContext.HASH_SHA256) != OK:
		f.close(); return ""
	var remaining: int = f.get_length()
	while remaining > 0:
		var chunk: PackedByteArray = f.get_buffer(mini(HASH_CHUNK_BYTES, remaining))
		if chunk.is_empty() or ctx.update(chunk) != OK:
			f.close(); return ""
		remaining -= chunk.size()
	f.close()
	var digest: PackedByteArray = ctx.finish()
	return digest.hex_encode().to_lower() if digest.size() == 32 else ""

func _cleanup_file(abs_path: String) -> void:
	if not abs_path.is_empty() and FileAccess.file_exists(abs_path):
		DirAccess.remove_absolute(abs_path)

func _fail(msg: String) -> void:
	print("[RT01_PCK_FAIL] %s" % msg)
	quit(1)
