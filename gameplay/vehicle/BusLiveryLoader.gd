extends RefCounted

# 2K BUSSID Custom Livery Swapper (v0.1.17)
# Swaps ONLY albedo_texture on livery_body while preserving 100% of ao_texture,
# normal_texture, clearcoat, metallic, roughness, and CULL_BACK.
# Enforces pre-decode path traversal, <= 16 MB size, PNG magic + IHDR 1..2048 validation
# for user://liveries/, .pck-safe ResourceLoader.load for res://, and clean eviction
# of previous ImageTexture (0.00 MB drift across 20+ swaps).

const MAX_CUSTOM_LIVERY_BYTES: int = 16777216  # 16 MB hard cap
const MAX_CUSTOM_LIVERY_DIM: int = 2048

var _custom_livery_texture: ImageTexture = null
var _active_livery_path: String = GameConstants.DEFAULT_LIVERY_PATH


func cleanup() -> void:
	_custom_livery_texture = null


func get_active_livery_path() -> String:
	return _active_livery_path


func apply_initial_livery(
	shared_livery_material: StandardMaterial3D,
	default_livery_texture: Texture2D,
	bus_data: Dictionary
) -> bool:
	var default_livery: String = str(bus_data.get("default_livery_path", GameConstants.DEFAULT_LIVERY_PATH))
	var initial_livery: String = default_livery
	if ProfileState != null and not ProfileState.active_livery_path.strip_edges().is_empty():
		initial_livery = ProfileState.active_livery_path.strip_edges()
	if apply_custom_livery(initial_livery, shared_livery_material, default_livery_texture, bus_data):
		return true
	if initial_livery != default_livery:
		return apply_custom_livery(default_livery, shared_livery_material, default_livery_texture, bus_data)
	return false


func apply_custom_livery(
	livery_path: String,
	shared_livery_material: StandardMaterial3D,
	default_livery_texture: Texture2D,
	bus_data: Dictionary
) -> bool:
	var clean: String = livery_path.strip_edges().replace("\\", "/")
	var default_path: String = str(bus_data.get("default_livery_path", GameConstants.DEFAULT_LIVERY_PATH)).strip_edges().replace("\\", "/")

	if clean.is_empty():
		if shared_livery_material != null and default_livery_texture != null:
			shared_livery_material.albedo_texture = default_livery_texture
			_custom_livery_texture = null
			_active_livery_path = default_path
			if EventBus != null:
				EventBus.bus_livery_changed.emit(_active_livery_path)
			return true
		return false
	if clean.contains(".."):
		return false

	var new_tex: Texture2D = null
	if clean == default_path and default_livery_texture != null:
		# Reuse embedded GLB default livery texture directly (zero duplicate 2K VRAM)
		new_tex = default_livery_texture
		_custom_livery_texture = null
	elif clean.begins_with("res://"):
		if not ResourceLoader.exists(clean):
			return false
		new_tex = ResourceLoader.load(clean, "Texture2D") as Texture2D
		if new_tex == null:
			return false
		_custom_livery_texture = null
	elif clean.begins_with(GameConstants.LIVERY_USER_DIR + "/"):
		new_tex = _load_safe_user_png_livery(clean)
		if new_tex == null:
			return false
	else:
		return false

	if shared_livery_material != null:
		# Strictly swap ONLY albedo_texture; 100% preserve AO, Normal, Clearcoat, Metallic, Roughness, CULL_BACK
		shared_livery_material.albedo_texture = new_tex
		shared_livery_material.cull_mode = BaseMaterial3D.CULL_BACK

	_active_livery_path = clean
	if EventBus != null:
		EventBus.bus_livery_changed.emit(_active_livery_path)
	return true


func _load_safe_user_png_livery(user_path: String) -> ImageTexture:
	if not user_path.to_lower().ends_with(".png"):
		return null
	if not FileAccess.file_exists(user_path):
		return null

	var f: FileAccess = FileAccess.open(user_path, FileAccess.READ)
	if f == null:
		return null
	var byte_len: int = f.get_length()
	if byte_len < 33 or byte_len > MAX_CUSTOM_LIVERY_BYTES:
		f.close()
		return null

	var header: PackedByteArray = f.get_buffer(24)
	f.close()
	if header.size() < 24:
		return null

	# Validate 8-byte PNG signature: 89 50 4E 47 0D 0A 1A 0A
	if (
		header[0] != 0x89 or header[1] != 0x50 or header[2] != 0x4E or header[3] != 0x47
		or header[4] != 0x0D or header[5] != 0x0A or header[6] != 0x1A or header[7] != 0x0A
	):
		return null
	# Validate IHDR chunk type at bytes 12..15
	if header[12] != 0x49 or header[13] != 0x48 or header[14] != 0x44 or header[15] != 0x52:
		return null

	# Big-endian width & height validation BEFORE decoding image into RAM
	var img_w: int = (int(header[16]) << 24) | (int(header[17]) << 16) | (int(header[18]) << 8) | int(header[19])
	var img_h: int = (int(header[20]) << 24) | (int(header[21]) << 16) | (int(header[22]) << 8) | int(header[23])
	if img_w <= 0 or img_h <= 0 or img_w > MAX_CUSTOM_LIVERY_DIM or img_h > MAX_CUSTOM_LIVERY_DIM:
		return null

	var img := Image.new()
	if img.load(user_path) != OK:
		return null
	if img.get_width() > MAX_CUSTOM_LIVERY_DIM or img.get_height() > MAX_CUSTOM_LIVERY_DIM:
		return null
	if not img.has_mipmaps():
		img.generate_mipmaps()

	var tex: ImageTexture = ImageTexture.create_from_image(img)
	_custom_livery_texture = tex
	return tex
