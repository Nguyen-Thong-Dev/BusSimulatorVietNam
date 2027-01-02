class_name MobileSafeArea
extends RefCounted

# Centralized Mobile Safe-Area Provider & Dev/QA Notch/Punch-Hole Simulator.
# Single source of truth for all UI screens on iOS/Android and Windows QA captures.

const _GC := preload("res://core/GameConstants.gd")

const QA_PRESETS: Dictionary = {
	"iphone_195_9": Vector4(59.0, 0.0, 59.0, 21.0),
	"android_20_9": Vector4(36.0, 0.0, 0.0, 16.0),
	"ipad_4_3": Vector4(0.0, 0.0, 0.0, 20.0),
	"flat_16_9": Vector4.ZERO,
}

static var _qa_override_active: bool = false
static var _qa_override_margins: Vector4 = Vector4.ZERO
static var _env_checked: bool = false


static func set_qa_override_preset(preset_id: String) -> void:
	_env_checked = true
	var key: String = preset_id.strip_edges().to_lower()
	if QA_PRESETS.has(key):
		_qa_override_margins = QA_PRESETS[key] as Vector4
		_qa_override_active = true
	elif key.is_empty() or key == "off" or key == "none":
		_qa_override_active = false
		_qa_override_margins = Vector4.ZERO


static func set_qa_override_margins(margins: Vector4) -> void:
	_env_checked = true
	_qa_override_margins = Vector4(
		maxf(margins.x, 0.0) if is_finite(margins.x) else 0.0,
		maxf(margins.y, 0.0) if is_finite(margins.y) else 0.0,
		maxf(margins.z, 0.0) if is_finite(margins.z) else 0.0,
		maxf(margins.w, 0.0) if is_finite(margins.w) else 0.0
	)
	_qa_override_active = true


static func clear_qa_override() -> void:
	_env_checked = true
	_qa_override_active = false
	_qa_override_margins = Vector4.ZERO


static func has_qa_override() -> bool:
	_ensure_env_checked()
	return _qa_override_active


static func get_margins(
	vp: Vector2,
	max_x_ratio: float = 0.12,
	max_y_ratio: float = 0.10,
	max_x_px: float = -1.0,
	max_y_px: float = -1.0
) -> Vector4:
	_ensure_env_checked()
	if vp.x <= 1.0 or vp.y <= 1.0:
		return Vector4.ZERO
	if _qa_override_active:
		return _clamp_margins(_qa_override_margins, vp, max_x_ratio, max_y_ratio, max_x_px, max_y_px)
	if OS.has_feature("mobile") and DisplayServer.get_name() != "headless":
		var win_sz: Vector2i = DisplayServer.window_get_size()
		var safe: Rect2i = DisplayServer.get_display_safe_area()
		if win_sz.x > 0 and win_sz.y > 0 and safe.size.x > 0 and safe.size.y > 0:
			var sx: float = vp.x / float(win_sz.x)
			var sy: float = vp.y / float(win_sz.y)
			var raw := Vector4(
				float(safe.position.x) * sx,
				float(safe.position.y) * sy,
				float(maxi(win_sz.x - safe.end.x, 0)) * sx,
				float(maxi(win_sz.y - safe.end.y, 0)) * sy
			)
			return _clamp_margins(raw, vp, max_x_ratio, max_y_ratio, max_x_px, max_y_px)
	return Vector4.ZERO


static func _ensure_env_checked() -> void:
	if _env_checked:
		return
	_env_checked = true
	if not _GC.allow_dev_desktop_input():
		return
	var preset_id: String = OS.get_environment("BSVN_QA_SAFE_AREA_PRESET").strip_edges().to_lower()
	for arg: String in OS.get_cmdline_args():
		if arg.begins_with("--qa-safe-area="):
			preset_id = arg.substr("--qa-safe-area=".length()).strip_edges().to_lower()
	for arg: String in OS.get_cmdline_user_args():
		if arg.begins_with("--qa-safe-area="):
			preset_id = arg.substr("--qa-safe-area=".length()).strip_edges().to_lower()
	if not preset_id.is_empty() and QA_PRESETS.has(preset_id):
		_qa_override_margins = QA_PRESETS[preset_id] as Vector4
		_qa_override_active = true


static func _clamp_margins(
	raw: Vector4,
	vp: Vector2,
	max_x_ratio: float,
	max_y_ratio: float,
	max_x_px: float,
	max_y_px: float
) -> Vector4:
	var cap_x: float = maxf(vp.x * maxf(max_x_ratio, 0.0), 0.0)
	var cap_y: float = maxf(vp.y * maxf(max_y_ratio, 0.0), 0.0)
	if max_x_px > 0.0:
		cap_x = minf(cap_x, max_x_px)
	if max_y_px > 0.0:
		cap_y = minf(cap_y, max_y_px)
	return Vector4(
		clampf(raw.x, 0.0, cap_x),
		clampf(raw.y, 0.0, cap_y),
		clampf(raw.z, 0.0, cap_x),
		clampf(raw.w, 0.0, cap_y)
	)
