extends RefCounted

# Graphics Quality Hardware Controller, Live 4-Mode Anti-Aliasing, Dynamic 2048/1024 PSSM Shadows,
# Night Directional Shadow Suppression, Spatial Upscaling & BusReflectionProbe Gating (v0.2.23 Rev 6.6).

const WET_ACTIVE_THRESHOLD: float = 0.15
const VALID_QUALITIES: Array[String] = ["low", "medium", "high"]
const VALID_AA_MODES: Array[String] = ["off", "fxaa", "msaa_2x", "msaa_2x_fxaa"]
const VALID_SHADOW_QUALITIES: Array[String] = ["off", "low", "high"]

var _graphics_quality: String = "high"
var _anti_aliasing_mode: String = "msaa_2x_fxaa"
var _shadow_quality: String = "high"
var _night_shadow_suppressed: bool = false
var _reflection_probe: ReflectionProbe = null
var _probe_rebake_countdown: int = 0
var _probe_dirty_while_hidden: bool = false
var _active_shadow_atlas_size: int = GameConstants.REV66_SHADOW_ATLAS_MOBILE_LOW_MED
var _applied_shadow_atlas_size: int = -1
var _active_scaling_mode: int = Viewport.SCALING_3D_MODE_BILINEAR

# Optional granular override hooks (< 0 keeps exact quality-tier auto parity)
var _resolution_scale_override: float = -1.0
var _shadow_distance_override: float = -1.0
var _shadow_mode_override: int = -1


func sanitize_quality(quality: String) -> String:
	var clean: String = quality.strip_edges().to_lower()
	if clean in VALID_QUALITIES:
		return clean
	return "high"


func recommended_aa_for_quality(quality: String) -> String:
	if ProfileState != null and ProfileState.has_method("get_recommended_aa_for_quality"):
		return str(ProfileState.call("get_recommended_aa_for_quality", quality))
	match sanitize_quality(quality):
		"low":
			return "off"
		"medium":
			return "msaa_2x"
		_:
			return "msaa_2x_fxaa"


func sanitize_aa_mode(mode: String, fallback_quality: String = "") -> String:
	var fb_q: String = sanitize_quality(fallback_quality) if not fallback_quality.strip_edges().is_empty() else _graphics_quality
	if ProfileState != null and ProfileState.has_method("sanitize_anti_aliasing_mode"):
		return str(ProfileState.call("sanitize_anti_aliasing_mode", mode, fb_q))
	var clean: String = mode.strip_edges().to_lower()
	if clean in VALID_AA_MODES:
		return clean
	return recommended_aa_for_quality(fb_q)


func read_profile_aa_mode(fallback_quality: String) -> String:
	if ProfileState != null:
		var raw_v: Variant = ProfileState.get("anti_aliasing_mode")
		if raw_v != null and not str(raw_v).strip_edges().is_empty():
			return sanitize_aa_mode(str(raw_v), fallback_quality)
	return recommended_aa_for_quality(fallback_quality)


func recommended_shadow_for_quality(quality: String) -> String:
	if ProfileState != null and ProfileState.has_method("get_recommended_shadow_for_quality"):
		return str(ProfileState.call("get_recommended_shadow_for_quality", quality))
	return "low" if sanitize_quality(quality) == "low" else "high"


func sanitize_shadow_quality(mode: String, fallback_quality: String = "") -> String:
	var clean: String = mode.strip_edges().to_lower()
	if clean in VALID_SHADOW_QUALITIES:
		return clean
	var fb_q: String = sanitize_quality(fallback_quality) if not fallback_quality.strip_edges().is_empty() else _graphics_quality
	return recommended_shadow_for_quality(fb_q)


func read_profile_shadow_quality(fallback_quality: String) -> String:
	if ProfileState != null:
		var raw_v: Variant = ProfileState.get("shadow_quality")
		if raw_v != null and not str(raw_v).strip_edges().is_empty():
			return sanitize_shadow_quality(str(raw_v), fallback_quality)
	return recommended_shadow_for_quality(fallback_quality)


func initialize_from_profile() -> void:
	var initial_quality: String = ProfileState.graphics_quality if ProfileState != null else "high"
	_graphics_quality = sanitize_quality(initial_quality)
	_anti_aliasing_mode = read_profile_aa_mode(_graphics_quality)
	_shadow_quality = read_profile_shadow_quality(_graphics_quality)


func get_graphics_quality() -> String:
	return _graphics_quality


func set_graphics_quality(quality: String) -> String:
	_graphics_quality = sanitize_quality(quality)
	return _graphics_quality


func get_anti_aliasing_mode() -> String:
	return _anti_aliasing_mode


func set_anti_aliasing_mode(mode: String) -> String:
	_anti_aliasing_mode = sanitize_aa_mode(mode, _graphics_quality)
	return _anti_aliasing_mode


func get_shadow_quality() -> String:
	return _shadow_quality


func set_shadow_quality(mode: String) -> String:
	_shadow_quality = sanitize_shadow_quality(mode, _graphics_quality)
	return _shadow_quality


func set_night_shadow_suppressed(suppressed: bool, sun_light: DirectionalLight3D = null) -> void:
	var changed: bool = (_night_shadow_suppressed != suppressed)
	_night_shadow_suppressed = suppressed
	if sun_light != null:
		var want_enabled: bool = (_shadow_quality != "off") and (not _night_shadow_suppressed)
		if changed or sun_light.shadow_enabled != want_enabled:
			apply_shadow_hardware(sun_light, _shadow_quality)


func is_night_shadow_suppressed() -> bool:
	return _night_shadow_suppressed


func compute_target_3d_scale(quality: String, is_mobile: bool = OS.has_feature("mobile")) -> float:
	if _resolution_scale_override > 0.0:
		return clampf(_resolution_scale_override, 0.70, 1.0)
	match sanitize_quality(quality):
		"low":
			return 0.55 if is_mobile else 0.75
		"medium":
			return 0.70 if is_mobile else 1.0
		_:
			return 0.80 if is_mobile else 1.0


func resolve_active_3d_scale(quality: String, is_mobile: bool = OS.has_feature("mobile")) -> float:
	if ProfileState != null and bool(ProfileState.get("resolution_scale_custom")):
		return clampf(float(ProfileState.get("resolution_scale")), 0.70, 1.00)
	return compute_target_3d_scale(quality, is_mobile)


static func quality_to_tier_int(quality: String) -> int:
	match quality.strip_edges().to_lower():
		"low":
			return 0
		"medium":
			return 1
		_:
			return 2


static func resolve_scaling_3d_mode(target_scale: float, render_method: String = "", os_name: String = "") -> int:
	if target_scale >= 0.999:
		return Viewport.SCALING_3D_MODE_BILINEAR
	var rm: String = render_method.strip_edges().to_lower()
	if rm.is_empty():
		rm = RenderingServer.get_current_rendering_method().strip_edges().to_lower()
	var osn: String = os_name.strip_edges()
	if osn.is_empty():
		osn = OS.get_name()
	if osn == "iOS" and rm != "gl_compatibility" and ClassDB.class_has_integer_constant(&"Viewport", &"SCALING_3D_MODE_METALFX_SPATIAL"):
		return int(ClassDB.class_get_integer_constant(&"Viewport", &"SCALING_3D_MODE_METALFX_SPATIAL"))
	# Godot 4.7.2 Forward Mobile rejects SCALING_3D_MODE_FSR (Forward+ only); gracefully fall back
	# to Bilinear on Forward Mobile Vulkan/Android/Desktop to guarantee 0 runtime engine warnings.
	if rm == "forward_plus":
		return Viewport.SCALING_3D_MODE_FSR
	return Viewport.SCALING_3D_MODE_BILINEAR


func get_active_shadow_atlas_size() -> int:
	return _active_shadow_atlas_size


func get_active_scaling_mode() -> int:
	return _active_scaling_mode


func apply_resolution_scale_hardware(vp: Viewport, quality: String = "") -> void:
	if vp == null:
		return
	var clean_q: String = sanitize_quality(quality) if not quality.is_empty() else _graphics_quality
	vp.positional_shadow_atlas_size = 0
	var target_scale: float = resolve_active_3d_scale(clean_q, OS.has_feature("mobile"))
	vp.scaling_3d_scale = target_scale
	var target_mode: int = resolve_scaling_3d_mode(target_scale)
	vp.scaling_3d_mode = target_mode as Viewport.Scaling3DMode
	if target_mode == Viewport.SCALING_3D_MODE_FSR:
		vp.fsr_sharpness = GameConstants.REV66_FSR_SHARPNESS_DEFAULT
	_active_scaling_mode = target_mode


func apply_shadow_hardware(sun_light: DirectionalLight3D, mode: String = "") -> void:
	if sun_light == null:
		return
	var atlas_size: int = (
		GameConstants.REV66_SHADOW_ATLAS_MOBILE_HIGH
		if _graphics_quality == "high"
		else GameConstants.REV66_SHADOW_ATLAS_MOBILE_LOW_MED
	)
	_active_shadow_atlas_size = atlas_size
	if _applied_shadow_atlas_size != atlas_size:
		_applied_shadow_atlas_size = atlas_size
		RenderingServer.directional_shadow_atlas_set_size(atlas_size, true)
	var target_sh: String = sanitize_shadow_quality(mode, _graphics_quality) if not mode.is_empty() else _shadow_quality
	sun_light.shadow_bias = 0.035
	sun_light.shadow_normal_bias = 1.25
	sun_light.directional_shadow_fade_start = 0.84
	if target_sh == "off" or _night_shadow_suppressed:
		sun_light.shadow_enabled = false
		return
	sun_light.shadow_enabled = true
	var use_low_shadows: bool = (
		target_sh == "low"
		or _shadow_mode_override == DirectionalLight3D.SHADOW_ORTHOGONAL
	)
	if use_low_shadows:
		sun_light.directional_shadow_mode = DirectionalLight3D.SHADOW_ORTHOGONAL
		sun_light.directional_shadow_max_distance = _shadow_distance_override if _shadow_distance_override > 0.0 else 62.0
		sun_light.shadow_blur = 1.05
	else:
		# Both "medium" (mobile default) and "high" run PSSM 2-splits across all platforms.
		# "medium" extends Split 2 to 100 m (REV63_PSSM_MEDIUM_MAX_DIST_M, split_1 = 0.25) for crisp
		# Belt-1 awning/gantry/tree shadows; "high" extends Split 2 to full 106 m (split_1 = 0.24).
		var is_medium_tier: bool = (_graphics_quality == "medium")
		var default_max_d: float = GameConstants.REV63_PSSM_MEDIUM_MAX_DIST_M if is_medium_tier else GameConstants.SHADOW_CASTER_NEAR_RANGE_M
		sun_light.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
		sun_light.directional_shadow_split_1 = 0.25 if is_medium_tier else 0.24
		sun_light.directional_shadow_max_distance = _shadow_distance_override if _shadow_distance_override > 0.0 else default_max_d
		sun_light.directional_shadow_blend_splits = true
		sun_light.shadow_blur = GameConstants.REV63_SHADOW_BLUR_DEFAULT


func configure_sun_light_defaults(sun_light: DirectionalLight3D) -> void:
	if sun_light == null:
		return
	# Exclude directional shadow cascade rendering from MirrorCam_L/R (cull_mask = 1)
	# while keeping full sun + shadows in MainCamera (cull_mask = 31).
	sun_light.layers = GameConstants.VISUAL_LAYER_MIRROR_SURFACE
	sun_light.shadow_enabled = (not _night_shadow_suppressed) and (_shadow_quality != "off")
	sun_light.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
	sun_light.directional_shadow_split_1 = 0.24
	sun_light.directional_shadow_max_distance = GameConstants.SHADOW_CASTER_NEAR_RANGE_M
	sun_light.directional_shadow_blend_splits = true
	sun_light.directional_shadow_fade_start = 0.84
	sun_light.shadow_bias = 0.035
	sun_light.shadow_normal_bias = 1.25
	sun_light.shadow_blur = GameConstants.REV63_SHADOW_BLUR_DEFAULT


func apply_anti_aliasing_hardware(vp: Viewport, mode: String = "") -> void:
	if vp == null:
		return
	var target_mode: String = sanitize_aa_mode(mode, _graphics_quality) if not mode.is_empty() else _anti_aliasing_mode
	match target_mode:
		"off":
			vp.msaa_3d = Viewport.MSAA_DISABLED
			vp.screen_space_aa = Viewport.SCREEN_SPACE_AA_DISABLED
		"fxaa":
			vp.msaa_3d = Viewport.MSAA_DISABLED
			vp.screen_space_aa = Viewport.SCREEN_SPACE_AA_FXAA
		"msaa_2x":
			vp.msaa_3d = Viewport.MSAA_2X
			vp.screen_space_aa = Viewport.SCREEN_SPACE_AA_DISABLED
		_:
			vp.msaa_3d = Viewport.MSAA_2X
			vp.screen_space_aa = Viewport.SCREEN_SPACE_AA_FXAA


func apply_quality_hardware_settings(
	vp: Viewport,
	sun_light: DirectionalLight3D,
	quality: String,
	preset: int,
	wetness: float,
	boot_settled: bool
) -> void:
	if sun_light == null:
		return

	var clean_q: String = sanitize_quality(quality)
	_graphics_quality = clean_q
	apply_resolution_scale_hardware(vp, clean_q)
	apply_shadow_hardware(sun_light, _shadow_quality)
	apply_anti_aliasing_hardware(vp, _anti_aliasing_mode)
	sync_registered_probe_state(preset, wetness, boot_settled)


func register_bus_reflection_probe(
	probe: ReflectionProbe,
	preset: int,
	wetness: float,
	boot_settled: bool
) -> void:
	_reflection_probe = probe
	sync_registered_probe_state(preset, wetness, boot_settled)


func get_reflection_probe() -> ReflectionProbe:
	if _reflection_probe != null and is_instance_valid(_reflection_probe):
		return _reflection_probe
	return null


func compute_probe_intensity(preset: int, wetness: float) -> float:
	var wet_boost: float = lerpf(1.0, 1.22, clampf(wetness / 0.85, 0.0, 1.0)) if wetness > WET_ACTIVE_THRESHOLD else 1.0
	match preset:
		GameConstants.TimePreset.SUNSET:
			return 0.85 * wet_boost
		GameConstants.TimePreset.NIGHT:
			return 0.35 * wet_boost
		_:
			return 1.10 * wet_boost


func sync_registered_probe_state(preset: int, wetness: float, boot_settled: bool) -> void:
	# BusReflectionProbe rides under VehiclePhysics in UPDATE_ONCE mode (BUG-V017-001 safety).
	# Keep visibility/intensity synced and queue a single rebake if waking from hidden dirty state.
	if _reflection_probe == null or not is_instance_valid(_reflection_probe):
		return
	var defer_probe_on_boot: bool = OS.has_feature("mobile") and (not boot_settled)
	var was_visible: bool = _reflection_probe.visible
	var want_visible: bool = not (defer_probe_on_boot or _graphics_quality == "low")
	_reflection_probe.visible = want_visible
	_reflection_probe.intensity = compute_probe_intensity(preset, wetness)
	if want_visible and (not was_visible) and _probe_dirty_while_hidden:
		_probe_dirty_while_hidden = false
		schedule_probe_rebake(1)


func schedule_probe_rebake(delay_frames: int = 1) -> void:
	_probe_rebake_countdown = maxi(_probe_rebake_countdown, maxi(delay_frames, 1))


func has_pending_probe_rebake() -> bool:
	return _probe_rebake_countdown > 0


func trigger_registered_probe_single_rebake() -> bool:
	# Synchronously invalidates Godot 4.7 ReflectionAtlas so UPDATE_ONCE captures one fresh
	# cubemap on the next draw without ever spending a rendered frame in UPDATE_ALWAYS
	# (preserves BUG-V017-001 MSAA_2X safety & test_wave2/test_v0122 UPDATE_ONCE invariants).
	if _reflection_probe == null or not is_instance_valid(_reflection_probe):
		return false
	if not _reflection_probe.visible:
		_probe_dirty_while_hidden = true
		return false
	_probe_dirty_while_hidden = false
	_reflection_probe.update_mode = ReflectionProbe.UPDATE_ALWAYS
	_reflection_probe.update_mode = ReflectionProbe.UPDATE_ONCE
	return true


func step_probe_rebake(sky_was_pending: bool, boot_settled: bool) -> bool:
	if _probe_rebake_countdown <= 0:
		return false
	if sky_was_pending or (OS.has_feature("mobile") and not boot_settled):
		return false
	_probe_rebake_countdown -= 1
	if _probe_rebake_countdown > 0:
		return false
	return trigger_registered_probe_single_rebake()


func flush_pending_probe_rebake() -> bool:
	if _probe_rebake_countdown <= 0:
		return false
	_probe_rebake_countdown = 0
	return trigger_registered_probe_single_rebake()


func cleanup() -> void:
	if _reflection_probe != null and is_instance_valid(_reflection_probe):
		_reflection_probe.visible = false
	_reflection_probe = null
	_probe_rebake_countdown = 0
	_probe_dirty_while_hidden = false
	_shadow_quality = "high"
	_night_shadow_suppressed = false
	_active_shadow_atlas_size = GameConstants.REV66_SHADOW_ATLAS_MOBILE_LOW_MED
	_applied_shadow_atlas_size = -1
	_active_scaling_mode = Viewport.SCALING_3D_MODE_BILINEAR
	_resolution_scale_override = -1.0
	_shadow_distance_override = -1.0
	_shadow_mode_override = -1
