extends SceneTree

# Native Godot 4.7.2 Asset-Only .pck DLC Pack Builder (ADR-0002 / ADR-0007 / ADR-0008 Rev 6.1)
# Packs route manifest, route JSONs, route world_catalogs, baked sectors, assets/world_vn* imports, and imported artifacts.
# CLI args:
#   --mode <mobile|desktop-qa>             (default: mobile; strips PC .s3tc/.bptc & raw .glb/textures with valid imports)
#   --route <route_id>                     (default: rt01_saigon_dalat)
#   --out <abs_or_res_path>                (default: res://dist/dlc/pack_<route_id>.pck or ..._desktop_qa.pck)
#   --include-shared-world-vn <true|false> (default: true; always included for rt01 or when not "false")

const DEFAULT_ROUTE_ID: String = "rt01_saigon_dalat"
const DEFAULT_MODE: String = "mobile"
const MODE_MOBILE: String = "mobile"
const MODE_DESKTOP_QA: String = "desktop-qa"
const FORBIDDEN_EXTS: Array[String] = [
	".gd", ".gdc", ".gde", ".gdshader", ".gdextension", ".cs",
	".py", ".sh", ".ps1", ".dylib", ".so", ".dll", ".exe",
]
const PC_ONLY_CTEX_EXTS: Array[String] = [".s3tc.ctex", ".bptc.ctex"]
const ALLOWED_MOBILE_IMPORTED_EXTS: Array[String] = [
	".etc2.ctex", ".astc.ctex", ".scn", ".mesh", ".res", ".ctex",
]
const RAW_TEX_EXTS: Array[String] = [".jpg", ".jpeg", ".png"]
const SKIP_FILENAMES: Array[String] = [".gdignore", ".ds_store", "thumbs.db", ".gitkeep"]
const SKIP_DIRS: Array[String] = [".git", ".godot", "__pycache__"]
const FALLBACK_MAX_PACK_BYTES: int = 1932735283
const HASH_CHUNK_BYTES: int = 1048576

func _initialize() -> void:
	call_deferred("_run_build")

func _run_build() -> void:
	await process_frame
	var max_pack_bytes: int = _get_max_pack_bytes()
	var mode: String = _parse_cli_arg("--mode", DEFAULT_MODE).to_lower()
	if mode != MODE_MOBILE and mode != MODE_DESKTOP_QA:
		_fail("Invalid --mode '%s' (expected 'mobile' or 'desktop-qa')" % mode); return

	var route_id: String = _parse_cli_arg("--route", DEFAULT_ROUTE_ID)
	if not _is_valid_route_id(route_id):
		_fail("Invalid --route '%s'" % route_id); return

	var default_out_res: String = (
		"res://dist/dlc/pack_%s.pck" % route_id
		if mode == MODE_MOBILE
		else "res://dist/dlc/pack_%s_desktop_qa.pck" % route_id
	)
	var out_arg: String = _parse_cli_arg("--out", default_out_res)
	var abs_out: String = _resolve_abs_out(out_arg)
	if abs_out.is_empty():
		_fail("Invalid output path: '%s'" % out_arg); return

	var route_prefix: String = route_id.split("_")[0].strip_edges()
	var route_prefix_low: String = route_prefix.to_lower()
	var include_shared_arg: String = _parse_cli_arg("--include-shared-world-vn", "true").to_lower()
	var include_shared_world_vn: bool = (route_prefix_low == "rt01") or (include_shared_arg != "false")

	var route_manifest_res: String = "res://data/route_manifests/%s.json" % route_id
	var include_dirs: Array[String] = [
		"res://data/routes/%s" % route_id,
		"res://assets/routes_baked/%s" % route_id,
	]
	if include_shared_world_vn:
		include_dirs.append("res://assets/world_vn")
	if not route_prefix.is_empty():
		var scoped_world_dir: String = "res://assets/world_vn_%s" % route_prefix
		if DirAccess.dir_exists_absolute(ProjectSettings.globalize_path(scoped_world_dir)):
			include_dirs.append(scoped_world_dir)

	var entries: Dictionary = {}
	var import_files: Array[String] = []
	var errors: Array[String] = []

	if FileAccess.file_exists(route_manifest_res):
		entries[route_manifest_res] = ProjectSettings.globalize_path(route_manifest_res)
	var world_catalogs_added: int = _collect_route_world_catalogs(route_id, route_prefix, entries, errors)
	for dir_res: String in include_dirs:
		_collect_dir_recursive(dir_res, entries, import_files, errors)

	var source_count: int = entries.size()
	import_files.sort()
	var imported_added: int = 0
	var stripped_s3tc: int = 0
	var valid_scn_sources: Dictionary = {}
	var valid_mobile_ctex_sources: Dictionary = {}

	for imp_res: String in import_files:
		var imp_info: Dictionary = _parse_import_refs(imp_res, str(entries.get(imp_res, "")), errors)
		var refs: Array = imp_info.get("refs", [])
		var importer_type: String = str(imp_info.get("importer", ""))
		var src_res: String = str(imp_info.get("source_file", ""))
		if src_res.is_empty():
			src_res = imp_res.trim_suffix(".import")
		var is_tex_import: bool = (importer_type == "texture") or _is_raw_texture_path(src_res)
		var mobile_ctex_for_imp: int = 0

		for ref_v: Variant in refs:
			var ref_res: String = str(ref_v)
			if ref_res.contains(".."):
				errors.append("Unsafe path traversal in %s -> %s" % [imp_res, ref_res])
				continue
			if mode == MODE_MOBILE:
				if _is_pc_only_ctex(ref_res):
					stripped_s3tc += 1
					continue
				if not _is_mobile_or_universal_imported(ref_res):
					continue
			var abs_ref: String = ProjectSettings.globalize_path(ref_res)
			if not FileAccess.file_exists(abs_ref):
				errors.append("Missing imported artifact on disk: %s (from %s)" % [ref_res, imp_res])
				continue
			if not entries.has(ref_res):
				entries[ref_res] = abs_ref
				imported_added += 1
			var low_ref: String = ref_res.to_lower()
			if low_ref.ends_with(".scn"):
				valid_scn_sources[src_res] = true
			if _is_mobile_ctex(ref_res):
				valid_mobile_ctex_sources[src_res] = true
				mobile_ctex_for_imp += 1

		if mode == MODE_MOBILE and is_tex_import and mobile_ctex_for_imp < 1:
			errors.append("Texture .import yields 0 mobile .ctex artifacts: %s" % imp_res)

	var stripped_raw_glb: int = 0
	var stripped_raw_tex: int = 0
	if mode == MODE_MOBILE:
		var current_keys: Array = entries.keys()
		for rp_v: Variant in current_keys:
			var rp: String = str(rp_v)
			if rp.begins_with("res://.godot/imported/"):
				continue
			var low_rp: String = rp.to_lower()
			var sibling_imp: String = rp + ".import"
			if not entries.has(sibling_imp):
				continue
			if low_rp.ends_with(".glb") and valid_scn_sources.has(rp):
				entries.erase(rp)
				stripped_raw_glb += 1
			elif _is_world_vn_texture(rp) and valid_mobile_ctex_sources.has(rp):
				entries.erase(rp)
				stripped_raw_tex += 1

	var res_paths: Array = entries.keys()
	res_paths.sort()
	if res_paths.is_empty():
		errors.append("No files collected for pack_%s.pck" % route_id)

	var raw_bytes_total: int = 0
	var mobile_ctex_bytes: int = 0
	var pc_ctex_bytes: int = 0
	var baked_scn_bytes: int = 0
	var imported_scn_bytes: int = 0
	var import_meta_bytes: int = 0
	var data_json_bytes: int = 0
	var other_bytes: int = 0

	for rp_v: Variant in res_paths:
		var rp: String = str(rp_v)
		var ap: String = str(entries[rp])
		if rp.contains("..") or _is_forbidden_path(rp) or _is_forbidden_path(ap):
			errors.append("Asset-Only DLC violation: forbidden entry '%s'" % rp)
			continue
		if mode == MODE_MOBILE and _is_pc_only_ctex(rp):
			errors.append("Mobile-Only violation: PC-only texture leaked into entries '%s'" % rp)
			continue
		if not FileAccess.file_exists(ap):
			errors.append("Source file missing on disk: '%s' (%s)" % [rp, ap])
			continue
		var rf: FileAccess = FileAccess.open(ap, FileAccess.READ)
		if rf == null:
			errors.append("Unreadable source file: '%s'" % ap)
			continue
		var sz: int = rf.get_length()
		rf.close()
		raw_bytes_total += sz
		var low_rp: String = rp.to_lower()
		if _is_pc_only_ctex(low_rp):
			pc_ctex_bytes += sz
		elif _is_mobile_ctex(low_rp):
			mobile_ctex_bytes += sz
		elif low_rp.begins_with("res://assets/routes_baked/") and low_rp.ends_with(".scn"):
			baked_scn_bytes += sz
		elif low_rp.begins_with("res://.godot/imported/") and low_rp.ends_with(".scn"):
			imported_scn_bytes += sz
		elif low_rp.ends_with(".import"):
			import_meta_bytes += sz
		elif low_rp.begins_with("res://data/") and low_rp.ends_with(".json"):
			data_json_bytes += sz
		else:
			other_bytes += sz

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

	var mb: float = 1048576.0
	print(
		"[RT01_PCK_INFO] mode=%s route=%s sources=%d world_catalogs=%d imports=%d imported_artifacts=%d " % [
			mode, route_id, source_count, world_catalogs_added, import_files.size(), imported_added,
		]
		+ "mobile_ctex_mb=%.2f pc_ctex_mb=%.2f baked_scn_mb=%.2f imported_scn_mb=%.2f " % [
			float(mobile_ctex_bytes) / mb, float(pc_ctex_bytes) / mb,
			float(baked_scn_bytes) / mb, float(imported_scn_bytes) / mb,
		]
		+ "import_meta_mb=%.2f data_json_mb=%.2f other_mb=%.2f " % [
			float(import_meta_bytes) / mb, float(data_json_bytes) / mb, float(other_bytes) / mb,
		]
		+ "stripped_s3tc=%d stripped_raw_tex=%d stripped_raw_glb=%d raw_mb=%.2f pck_mb=%.2f" % [
			stripped_s3tc, stripped_raw_tex, stripped_raw_glb,
			float(raw_bytes_total) / mb, float(pck_bytes) / mb,
		]
	)
	print("[RT01_PCK_OK] path=%s files=%d bytes=%d sha256=%s" % [abs_out, res_paths.size(), pck_bytes, sha256_hex])
	quit(0)

func _get_max_pack_bytes() -> int:
	var gc: Node = root.get_node_or_null("GameConstants")
	if gc != null:
		var v: Variant = gc.get("DLC_MAX_PACK_BYTES")
		if typeof(v) == TYPE_INT and int(v) > 0:
			return int(v)
	return FALLBACK_MAX_PACK_BYTES

func _parse_cli_arg(flag: String, default_val: String) -> String:
	var eq_prefix: String = flag + "="
	for args_arr: PackedStringArray in [OS.get_cmdline_user_args(), OS.get_cmdline_args()]:
		for i: int in range(args_arr.size()):
			var tok: String = args_arr[i].strip_edges()
			if tok == flag and i + 1 < args_arr.size():
				var val: String = args_arr[i + 1].strip_edges()
				if not val.is_empty(): return val
			elif tok.begins_with(eq_prefix):
				var val: String = tok.substr(eq_prefix.length()).strip_edges()
				if not val.is_empty(): return val
	return default_val

func _is_valid_route_id(route_id: String) -> bool:
	var clean: String = route_id.strip_edges()
	if clean.is_empty() or clean.contains("..") or clean.contains("/") or clean.contains("\\"):
		return false
	return true

func _resolve_abs_out(out_arg: String) -> String:
	var clean: String = out_arg.strip_edges()
	if clean.is_empty() or clean.contains(".."):
		return ""
	return ProjectSettings.globalize_path(clean) if (clean.begins_with("res://") or clean.begins_with("user://")) else clean

func _collect_route_world_catalogs(route_id: String, route_prefix: String, entries: Dictionary, errors: Array[String]) -> int:
	var dir_res: String = "res://data/world_catalogs"
	var abs_dir: String = ProjectSettings.globalize_path(dir_res)
	if not DirAccess.dir_exists_absolute(abs_dir):
		return 0
	var da: DirAccess = DirAccess.open(abs_dir)
	if da == null:
		errors.append("Failed opening world catalogs directory: %s" % dir_res)
		return 0
	da.include_navigational = false
	da.include_hidden = false
	if da.list_dir_begin() != OK:
		errors.append("Failed listing world catalogs directory: %s" % dir_res)
		return 0
	var files: Array[String] = []
	var name_entry: String = da.get_next()
	while not name_entry.is_empty():
		if name_entry != "." and name_entry != ".." and not da.current_is_dir():
			files.append(name_entry)
		name_entry = da.get_next()
	da.list_dir_end()
	files.sort()
	var prefix_match: String = route_prefix.to_lower() + "_"
	var exact_match: String = route_id.to_lower() + ".json"
	var added: int = 0
	for fn: String in files:
		var low: String = fn.to_lower()
		if not low.ends_with(".json") or low == "base_props.json":
			continue
		if (not route_prefix.is_empty() and low.begins_with(prefix_match)) or low == exact_match:
			entries["%s/%s" % [dir_res, fn]] = abs_dir.path_join(fn)
			added += 1
	return added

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

func _parse_import_refs(imp_res: String, abs_imp: String, errors: Array[String]) -> Dictionary:
	var result: Dictionary = {"importer": "", "source_file": "", "refs": []}
	var cfg := ConfigFile.new()
	var err: Error = cfg.load(abs_imp)
	if err != OK:
		errors.append("Failed parsing .import ConfigFile: %s (err=%d)" % [imp_res, err])
		return result
	var found: Dictionary = {}
	if cfg.has_section("remap"):
		result["importer"] = str(cfg.get_value("remap", "importer", "")).strip_edges().to_lower()
		for key: String in cfg.get_section_keys("remap"):
			if key == "path" or key.begins_with("path."):
				var p: String = str(cfg.get_value("remap", key, "")).strip_edges()
				if p.begins_with("res://.godot/imported/"): found[p] = true
	if cfg.has_section("deps"):
		if cfg.has_section_key("deps", "source_file"):
			result["source_file"] = str(cfg.get_value("deps", "source_file", "")).strip_edges()
		if cfg.has_section_key("deps", "dest_files"):
			var raw_dest: Variant = cfg.get_value("deps", "dest_files", [])
			if raw_dest is Array:
				for item: Variant in (raw_dest as Array):
					var p: String = str(item).strip_edges()
					if p.begins_with("res://.godot/imported/"): found[p] = true
	if found.is_empty():
		errors.append("No res://.godot/imported/ targets found in %s" % imp_res)
		return result
	var sorted_refs: Array = found.keys()
	sorted_refs.sort()
	result["refs"] = sorted_refs
	return result

func _is_pc_only_ctex(path: String) -> bool:
	var low: String = path.to_lower()
	for ext: String in PC_ONLY_CTEX_EXTS:
		if low.ends_with(ext): return true
	return false

func _is_mobile_ctex(path: String) -> bool:
	var low: String = path.to_lower()
	return low.ends_with(".ctex") and not _is_pc_only_ctex(low)

func _is_mobile_or_universal_imported(path: String) -> bool:
	var low: String = path.to_lower()
	if _is_pc_only_ctex(low):
		return false
	for ext: String in ALLOWED_MOBILE_IMPORTED_EXTS:
		if low.ends_with(ext): return true
	return false

func _is_raw_texture_path(path: String) -> bool:
	var low: String = path.to_lower()
	for ext: String in RAW_TEX_EXTS:
		if low.ends_with(ext): return true
	return false

func _is_world_vn_texture(path: String) -> bool:
	var low: String = path.to_lower()
	return (low.begins_with("res://assets/world_vn/") or low.begins_with("res://assets/world_vn_")) and _is_raw_texture_path(low)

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
