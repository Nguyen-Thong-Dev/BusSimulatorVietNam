extends RefCounted

# Pre-Decode PNG Livery Validator & User Livery Scanner (v0.1.17)
# Guards against path traversal, oversized files (> 16 MB), non-PNG files,
# and oversized textures (> 2048x2048 IHDR) BEFORE decoding into RAM so both
# MainMenu (_bus_ref == null) and in-game SettingsModal stay JetSam-safe
# (AUDIT-V0116-P2-02 / SCEN-v0.1.16-P2-02).

const MAX_CUSTOM_LIVERY_BYTES: int = 16 * 1024 * 1024
const MAX_CUSTOM_LIVERY_DIM: int = 2048


static func scan_user_liveries() -> Array[String]:
	var found: Array[String] = []
	var abs_dir: String = ProjectSettings.globalize_path(GameConstants.LIVERY_USER_DIR)
	if abs_dir.is_empty():
		return found
	if not DirAccess.dir_exists_absolute(abs_dir):
		DirAccess.make_dir_recursive_absolute(abs_dir)
		return found
	var da: DirAccess = DirAccess.open(abs_dir)
	if da == null:
		return found
	da.include_navigational = false
	da.include_hidden = false
	if da.list_dir_begin() == OK:
		var fname: String = da.get_next()
		while not fname.is_empty():
			if not da.current_is_dir() and fname.to_lower().ends_with(".png"):
				found.append(GameConstants.LIVERY_USER_DIR.path_join(fname))
			fname = da.get_next()
		da.list_dir_end()
	found.sort()
	return found


static func validate_user_png(raw_path: String) -> bool:
	var clean: String = raw_path.strip_edges().replace("\\", "/")
	if clean.is_empty() or clean.contains(".."):
		return false
	if not clean.begins_with(GameConstants.LIVERY_USER_DIR + "/"):
		return false
	if not clean.to_lower().ends_with(".png"):
		return false
	if not FileAccess.file_exists(clean):
		return false
	var f: FileAccess = FileAccess.open(clean, FileAccess.READ)
	if f == null:
		return false
	var byte_len: int = f.get_length()
	if byte_len <= 24 or byte_len > MAX_CUSTOM_LIVERY_BYTES:
		f.close()
		return false
	var header: PackedByteArray = f.get_buffer(24)
	f.close()
	if header.size() < 24:
		return false
	# Exact 8-byte PNG signature: \x89PNG\r\n\x1a\n
	if (
		header[0] != 0x89 or header[1] != 0x50 or header[2] != 0x4E or header[3] != 0x47
		or header[4] != 0x0D or header[5] != 0x0A or header[6] != 0x1A or header[7] != 0x0A
	):
		return false
	# IHDR chunk type at offset 12..15
	if header[12] != 0x49 or header[13] != 0x48 or header[14] != 0x44 or header[15] != 0x52:
		return false
	# Big-endian width & height in 1..2048 before decoding into RAM
	var img_w: int = (int(header[16]) << 24) | (int(header[17]) << 16) | (int(header[18]) << 8) | int(header[19])
	var img_h: int = (int(header[20]) << 24) | (int(header[21]) << 16) | (int(header[22]) << 8) | int(header[23])
	if img_w < 1 or img_h < 1 or img_w > MAX_CUSTOM_LIVERY_DIM or img_h > MAX_CUSTOM_LIVERY_DIM:
		return false
	return true


static func validate_livery_path(raw_path: String) -> bool:
	var clean: String = raw_path.strip_edges().replace("\\", "/")
	if clean.begins_with(GameConstants.LIVERY_USER_DIR):
		return validate_user_png(clean)
	if clean.begins_with("res://") and not clean.contains(".."):
		return ResourceLoader.exists(clean)
	return false


static func format_invalid_error(clean_path: String, is_english: bool) -> String:
	var fname: String = clean_path.get_file()
	if is_english:
		return "Invalid PNG livery (<= 2048x2048 required): %s" % fname
	return "Lỗi nạp PNG (cần PNG hợp lệ <= 2048x2048): %s" % fname
