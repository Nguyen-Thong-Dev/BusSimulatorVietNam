extends RefCounted

# OTA Shader Cache Currency Helper (extracted from core/ProfileState.gd, ADR-0007).
# Keeps user://shader_cache/ synchronized with application/config/version across OTA updates
# without deleting the directory root used by Godot 4.7.2 ShaderRD.

const SHADER_CACHE_DIR_PATH: String = "user://shader_cache"
const SHADER_CACHE_VERSION_FILE: String = "user://shader_cache_version.txt"


static func count_persisted_shader_cache_files(cache_dir_override: String = "") -> int:
	var raw_cache_dir: String = cache_dir_override.strip_edges()
	var cache_dir: String = (raw_cache_dir if not raw_cache_dir.is_empty() else SHADER_CACHE_DIR_PATH).replace("\\", "/")
	if not cache_dir.begins_with("user://") or cache_dir.contains(".."):
		return 0
	var abs_cache_dir: String = ProjectSettings.globalize_path(cache_dir)
	if abs_cache_dir.is_empty() or not DirAccess.dir_exists_absolute(abs_cache_dir):
		return 0
	return _count_cache_files_recursive(abs_cache_dir)


static func _count_cache_files_recursive(abs_dir: String) -> int:
	var da: DirAccess = DirAccess.open(abs_dir)
	if da == null:
		return 0
	da.include_navigational = false
	da.include_hidden = true
	var count: int = 0
	if da.list_dir_begin() == OK:
		var entry: String = da.get_next()
		while not entry.is_empty():
			if entry != "." and entry != "..":
				var child_abs: String = abs_dir.path_join(entry)
				if da.current_is_dir():
					count += _count_cache_files_recursive(child_abs)
				elif entry.to_lower().ends_with(".cache"):
					count += 1
			entry = da.get_next()
		da.list_dir_end()
	return count


static func ensure_shader_cache_version_currency(
	target_version: String = "",
	cache_dir_override: String = "",
	stamp_file_override: String = ""
) -> bool:
	var ver: String = target_version.strip_edges()
	if ver.is_empty():
		ver = str(ProjectSettings.get_setting("application/config/version", "0.1.22")).strip_edges()
	if ver.is_empty():
		ver = "0.1.22"

	var raw_cache_dir: String = cache_dir_override.strip_edges()
	var cache_dir: String = (raw_cache_dir if not raw_cache_dir.is_empty() else SHADER_CACHE_DIR_PATH).replace("\\", "/")
	if not cache_dir.begins_with("user://") or cache_dir.contains(".."):
		push_warning("[ProfileState] Rejected unsafe shader_cache path: %s" % cache_dir)
		return false
	var cache_rel: String = cache_dir.trim_prefix("user://").trim_suffix("/").strip_edges()
	if cache_rel.is_empty():
		push_warning("[ProfileState] Rejected root user:// as shader_cache path")
		return false

	var raw_stamp_file: String = stamp_file_override.strip_edges()
	var stamp_file: String = (raw_stamp_file if not raw_stamp_file.is_empty() else SHADER_CACHE_VERSION_FILE).replace("\\", "/")
	if not stamp_file.begins_with("user://") or stamp_file.contains(".."):
		push_warning("[ProfileState] Rejected unsafe shader_cache stamp file: %s" % stamp_file)
		return false
	var stamp_rel: String = stamp_file.trim_prefix("user://").trim_suffix("/").strip_edges()
	if stamp_rel.is_empty():
		push_warning("[ProfileState] Rejected empty shader_cache stamp filename")
		return false

	if FileAccess.file_exists(stamp_file):
		var f_read: FileAccess = FileAccess.open(stamp_file, FileAccess.READ)
		if f_read != null:
			var current_ver: String = f_read.get_as_text().strip_edges()
			f_read.close()
			if current_ver == ver:
				return false

	var abs_cache_dir: String = ProjectSettings.globalize_path(cache_dir)
	if not abs_cache_dir.is_empty() and DirAccess.dir_exists_absolute(abs_cache_dir):
		_remove_dir_contents_recursive(abs_cache_dir)

	var stamp_base_dir: String = stamp_file.get_base_dir()
	if not stamp_base_dir.is_empty():
		var abs_stamp_dir: String = ProjectSettings.globalize_path(stamp_base_dir)
		if not abs_stamp_dir.is_empty():
			DirAccess.make_dir_recursive_absolute(abs_stamp_dir)

	var f_write: FileAccess = FileAccess.open(stamp_file, FileAccess.WRITE)
	if f_write == null:
		return false
	f_write.store_string(ver)
	f_write.close()
	return true


static func _remove_dir_contents_recursive(abs_dir: String) -> void:
	if abs_dir.is_empty() or not DirAccess.dir_exists_absolute(abs_dir):
		return
	var da: DirAccess = DirAccess.open(abs_dir)
	if da == null:
		return
	da.include_navigational = false
	da.include_hidden = true
	var child_dirs: Array[String] = []
	var child_files: Array[String] = []
	if da.list_dir_begin() == OK:
		var entry: String = da.get_next()
		while not entry.is_empty():
			if entry != "." and entry != "..":
				var child_abs: String = abs_dir.path_join(entry)
				if da.current_is_dir():
					child_dirs.append(child_abs)
				else:
					child_files.append(child_abs)
			entry = da.get_next()
		da.list_dir_end()
	for sub_abs: String in child_dirs:
		_remove_dir_contents_recursive(sub_abs)
	for file_abs: String in child_files:
		DirAccess.remove_absolute(file_abs)
