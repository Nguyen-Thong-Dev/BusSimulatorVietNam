extends RefCounted

# Modular Asset-Only .pck DLC Verifier & Atomic Installer
# Implements 1 MiB chunked SHA-256 verification, GDPC magic header validation,
# 1.8 GiB hard size cap, 1.25x free-space check, and rollback-safe atomic rename.

const PCK_MAGIC_G: int = 0x47 # 'G'
const PCK_MAGIC_D: int = 0x44 # 'D'
const PCK_MAGIC_P: int = 0x50 # 'P'
const PCK_MAGIC_C: int = 0x43 # 'C'


func compute_file_sha256(path: String) -> String:
	var clean_path: String = path.strip_edges()
	if clean_path.is_empty() or not FileAccess.file_exists(clean_path):
		return ""
	var f: FileAccess = FileAccess.open(clean_path, FileAccess.READ)
	if f == null:
		return ""
	var ctx := HashingContext.new()
	if ctx.start(HashingContext.HASH_SHA256) != OK:
		f.close()
		return ""
	var chunk_size: int = maxi(GameConstants.DLC_HASH_CHUNK_BYTES, 65536)
	var total_len: int = f.get_length()
	var remaining: int = total_len
	while remaining > 0:
		var to_read: int = mini(chunk_size, remaining)
		var buf: PackedByteArray = f.get_buffer(to_read)
		if buf.is_empty():
			f.close()
			return ""
		if ctx.update(buf) != OK:
			f.close()
			return ""
		remaining -= buf.size()
	f.close()
	var digest: PackedByteArray = ctx.finish()
	if digest.size() != 32:
		return ""
	return digest.hex_encode().to_lower()


func has_valid_pck_header(path: String) -> bool:
	var info: Dictionary = parse_pck_header(path)
	return bool(info.get("valid_magic", false))


func parse_pck_header(path: String) -> Dictionary:
	var result: Dictionary = {
		"valid_magic": false,
		"format_version": 0,
		"engine_major": 0,
		"engine_minor": 0,
		"engine_patch": 0,
	}
	var clean_path: String = path.strip_edges()
	if clean_path.is_empty() or not FileAccess.file_exists(clean_path):
		return result
	var f: FileAccess = FileAccess.open(clean_path, FileAccess.READ)
	if f == null:
		return result
	var flen: int = f.get_length()
	if flen < 4:
		f.close()
		return result
	var magic: PackedByteArray = f.get_buffer(4)
	if magic.size() != 4:
		f.close()
		return result
	var is_gdpc: bool = (
		magic[0] == PCK_MAGIC_G
		and magic[1] == PCK_MAGIC_D
		and magic[2] == PCK_MAGIC_P
		and magic[3] == PCK_MAGIC_C
	)
	result["valid_magic"] = is_gdpc
	if is_gdpc and flen >= 20:
		result["format_version"] = int(f.get_32())
		result["engine_major"] = int(f.get_32())
		result["engine_minor"] = int(f.get_32())
		result["engine_patch"] = int(f.get_32())
	f.close()
	return result


func verify_pack_file(path: String, expected_sha256: String, expected_bytes: int) -> Dictionary:
	var clean_path: String = path.strip_edges()
	if clean_path.is_empty() or clean_path.contains(".."):
		return {"ok": false, "reason": "invalid_path", "sha256": "", "bytes": 0}
	if not FileAccess.file_exists(clean_path):
		return {"ok": false, "reason": "file_missing", "sha256": "", "bytes": 0}

	var f: FileAccess = FileAccess.open(clean_path, FileAccess.READ)
	if f == null:
		return {"ok": false, "reason": "file_unreadable", "sha256": "", "bytes": 0}
	var actual_bytes: int = f.get_length()
	f.close()

	if actual_bytes <= 0:
		return {"ok": false, "reason": "empty_file", "sha256": "", "bytes": actual_bytes}
	if actual_bytes > GameConstants.DLC_MAX_PACK_BYTES:
		return {"ok": false, "reason": "exceeds_max_pack_bytes", "sha256": "", "bytes": actual_bytes}
	if expected_bytes > 0 and actual_bytes != expected_bytes:
		return {"ok": false, "reason": "size_mismatch", "sha256": "", "bytes": actual_bytes}
	if not has_valid_pck_header(clean_path):
		return {"ok": false, "reason": "invalid_pck_magic", "sha256": "", "bytes": actual_bytes}

	var actual_sha: String = compute_file_sha256(clean_path)
	if actual_sha.length() != 64:
		return {"ok": false, "reason": "sha256_compute_failed", "sha256": "", "bytes": actual_bytes}

	var clean_expected: String = expected_sha256.strip_edges().to_lower()
	if not clean_expected.is_empty():
		if not _is_hex64(clean_expected):
			return {"ok": false, "reason": "invalid_expected_sha256", "sha256": actual_sha, "bytes": actual_bytes}
		if actual_sha != clean_expected:
			return {"ok": false, "reason": "sha256_mismatch", "sha256": actual_sha, "bytes": actual_bytes}

	return {
		"ok": true,
		"reason": "ok",
		"sha256": actual_sha,
		"bytes": actual_bytes,
	}


func atomic_install_part(part_path: String, final_path: String) -> Error:
	var clean_part: String = part_path.strip_edges()
	var clean_final: String = final_path.strip_edges()
	if clean_part.is_empty() or clean_final.is_empty():
		return ERR_INVALID_PARAMETER
	if clean_part.contains("..") or clean_final.contains(".."):
		return ERR_INVALID_PARAMETER
	if not FileAccess.file_exists(clean_part):
		return ERR_FILE_NOT_FOUND

	var abs_part: String = _to_abs_path(clean_part)
	var abs_final: String = _to_abs_path(clean_final)
	if abs_part.is_empty() or abs_final.is_empty():
		return ERR_INVALID_PARAMETER
	if abs_part == abs_final:
		return OK

	var target_dir: String = abs_final.get_base_dir()
	if not target_dir.is_empty():
		var mk_err: Error = DirAccess.make_dir_recursive_absolute(target_dir)
		if mk_err != OK:
			return mk_err

	var abs_bak: String = abs_final + ".bak"
	var had_backup: bool = false
	if FileAccess.file_exists(abs_bak):
		DirAccess.remove_absolute(abs_bak)
	if FileAccess.file_exists(abs_final):
		var bak_err: Error = DirAccess.rename_absolute(abs_final, abs_bak)
		if bak_err != OK:
			var rm_err: Error = DirAccess.remove_absolute(abs_final)
			if rm_err != OK:
				return rm_err
		else:
			had_backup = true

	var move_err: Error = DirAccess.rename_absolute(abs_part, abs_final)
	if move_err != OK:
		# Fallback for cross-volume moves: stream copy into target dir, then atomic rename.
		var abs_staging: String = abs_final + ".staging"
		var copy_err: Error = _copy_file_chunked(abs_part, abs_staging)
		if copy_err == OK:
			move_err = DirAccess.rename_absolute(abs_staging, abs_final)
			if move_err == OK:
				DirAccess.remove_absolute(abs_part)
			else:
				DirAccess.remove_absolute(abs_staging)
		else:
			DirAccess.remove_absolute(abs_staging)

	if move_err != OK:
		if had_backup and FileAccess.file_exists(abs_bak):
			DirAccess.rename_absolute(abs_bak, abs_final)
		return move_err

	if had_backup and FileAccess.file_exists(abs_bak):
		DirAccess.remove_absolute(abs_bak)
	return OK


func check_free_space(dir_path: String, required_pack_bytes: int) -> Dictionary:
	var required_total: int = int(ceil(float(maxi(required_pack_bytes, 0)) * GameConstants.DLC_FREE_SPACE_MULT))
	var clean_dir: String = dir_path.strip_edges()
	if clean_dir.is_empty():
		clean_dir = GameConstants.DLC_USER_DIR
	var abs_dir: String = _to_abs_path(clean_dir)
	if abs_dir.is_empty():
		return {"ok": false, "reason": "invalid_dir", "free_bytes": 0, "required_bytes": required_total}
	DirAccess.make_dir_recursive_absolute(abs_dir)
	var da: DirAccess = DirAccess.open(abs_dir)
	if da == null:
		return {"ok": false, "reason": "dir_unreadable", "free_bytes": 0, "required_bytes": required_total}
	var free_bytes: int = da.get_space_left()
	if free_bytes > 0 and free_bytes < required_total:
		return {
			"ok": false,
			"reason": "insufficient_space",
			"free_bytes": free_bytes,
			"required_bytes": required_total,
		}
	return {
		"ok": true,
		"reason": "ok",
		"free_bytes": free_bytes,
		"required_bytes": required_total,
	}


func _copy_file_chunked(abs_src: String, abs_dst: String) -> Error:
	var src_f: FileAccess = FileAccess.open(abs_src, FileAccess.READ)
	if src_f == null:
		return FileAccess.get_open_error()
	var dst_f: FileAccess = FileAccess.open(abs_dst, FileAccess.WRITE)
	if dst_f == null:
		src_f.close()
		return FileAccess.get_open_error()
	var chunk_size: int = maxi(GameConstants.DLC_HASH_CHUNK_BYTES, 65536)
	var remaining: int = src_f.get_length()
	while remaining > 0:
		var to_read: int = mini(chunk_size, remaining)
		var buf: PackedByteArray = src_f.get_buffer(to_read)
		if buf.is_empty():
			dst_f.close()
			src_f.close()
			return ERR_FILE_CANT_READ
		dst_f.store_buffer(buf)
		remaining -= buf.size()
	dst_f.flush()
	dst_f.close()
	src_f.close()
	return OK


func _is_hex64(s: String) -> bool:
	if s.length() != 64:
		return false
	for i: int in range(64):
		var c: int = s.unicode_at(i)
		var ok_char: bool = (c >= 48 and c <= 57) or (c >= 97 and c <= 102)
		if not ok_char:
			return false
	return true


func _to_abs_path(path: String) -> String:
	if path.begins_with("user://") or path.begins_with("res://"):
		return ProjectSettings.globalize_path(path)
	return path
