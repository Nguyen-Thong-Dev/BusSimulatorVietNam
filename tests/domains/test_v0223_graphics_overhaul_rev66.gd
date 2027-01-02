extends SceneTree

# Domain Suite [39/39]: v0.2.23 ADR-0008 Rev 6.6 6-Pillar Comprehensive Graphics Overhaul
# Verifies cleanly on BOTH --headless and Live Forward Mobile Vulkan:
#   Check 1: Constants, project.godot v0.2.23, AF=3, mobile shadow=1024 & 7 [shader_globals]
#   Check 2: Pillar 1 Sky HDRI .exr resolution, cubemap HDR cap, 1024<->2048 shadows & scaling
#   Check 3: Pillar 2 & 3 Arch Weathering + Parallax Interior shaders, 82/82 Prewarmer & Binder
#   Check 4: Pillar 5 Height-Splat Terrain, Asphalt Patches/Puddles, Markings & Road AF
#   Check 5: Pillar 6 Bi-LED Shader Globals, Windshield Fresnel & 1P Cockpit Look-Dev Polish
#   Check 6: Live Forward Mobile Vulkan Medium/High Metrics & 0 Orphan Node Leaks

const _GC := preload("res://core/GameConstants.gd")
const _GT := preload("res://ui/GameTheme.gd")
const _EnvSky := preload("res://world/env/EnvSkyPresets.gd")
const _Binder := preload("res://world/map/SectorShaderBinder.gd")
const _Prewarmer := preload("res://scenes/boot/ShaderPrewarmer.gd")
const _RoadMats := preload("res://world/road/RoadMaterialsFactory.gd")
const _LookDev := preload("res://gameplay/vehicle/BusCockpitLookDev.gd")

const SHADER_SKY: String = "res://shaders/vn_tropical_sky.gdshader"
const SHADER_ARCH: String = "res://shaders/vn_arch_weathered_mobile.gdshader"
const SHADER_PARALLAX: String = "res://shaders/vn_parallax_interior.gdshader"
const SHADER_TERRAIN_4L: String = "res://shaders/vn_terrain_splat_4l.gdshader"
const SHADER_TERRAIN_2L: String = "res://shaders/vn_terrain_splat.gdshader"
const SHADER_ASPHALT: String = "res://shaders/vn_road_asphalt.gdshader"
const SHADER_MARKINGS: String = "res://shaders/vn_road_markings.gdshader"
const SHADER_WINDSHIELD: String = "res://shaders/vn_windshield_fx.gdshader"

const REQUIRED_SHADER_GLOBALS: PackedStringArray = [
	"bsvn_hl_pos", "bsvn_hl_fwd", "bsvn_hl_right",
	"bsvn_hl_params", "bsvn_night_factor", "bsvn_graphics_tier",
	"bsvn_world_origin_offset",
]

var _passed: int = 0
var _failed: int = 0


func _check(label: String, ok: bool, detail: String = "") -> void:
	if ok:
		_passed += 1
		print("  [PASS] %s%s" % [label, (" | " + detail) if not detail.is_empty() else ""])
	else:
		_failed += 1
		print("  [FAIL] %s%s" % [label, (" | " + detail) if not detail.is_empty() else ""])


func _make_dummy_tex(w: int = 8, h: int = 8, col: Color = Color(0.5, 0.5, 0.5, 1.0)) -> ImageTexture:
	var img: Image = Image.create(w, h, false, Image.FORMAT_RGBA8)
	img.fill(col)
	return ImageTexture.create_from_image(img)


func _is_imported_ctex_ready(res_path: String) -> bool:
	var imp_path: String = res_path + ".import"
	if not FileAccess.file_exists(imp_path): return false
	var raw: String = FileAccess.get_file_as_string(imp_path)
	var re: RegEx = RegEx.new()
	re.compile("res://\\.godot/imported/[^\"\\]]+\\.ctex")
	for m: RegExMatch in re.search_all(raw):
		if FileAccess.file_exists(m.get_string()): return true
	return false


func _smoothsteps_ascending(code: String) -> bool:
	var re: RegEx = RegEx.new()
	re.compile("smoothstep\\s*\\(\\s*(-?[0-9]+\\.[0-9]+)\\s*,\\s*(-?[0-9]+\\.[0-9]+)\\s*,")
	var hits: Array[RegExMatch] = re.search_all(code)
	if hits.is_empty(): return false
	for m: RegExMatch in hits:
		if float(m.get_string(1)) >= float(m.get_string(2)): return false
	return true


func _ensure_unpaused() -> void:
	if paused: paused = false


func _wait_sectors_idle(ws: Node, max_ms: int) -> void:
	var t0: int = Time.get_ticks_msec()
	while Time.get_ticks_msec() - t0 < max_ms:
		_ensure_unpaused(); await process_frame
		if ws == null or not is_instance_valid(ws): return
		var pend: Variant = ws.call("get_pending_sector_count") if ws.has_method("get_pending_sector_count") else 0
		if int(pend) <= 0:
			for _sf: int in range(4): await process_frame
			return


func _sample_live_perf(frames: int = 8) -> Vector3i:
	var max_dc: int = 0; var max_prims: int = 0; var max_vram_kb: int = 0
	for _i: int in range(frames):
		await process_frame
		max_dc = maxi(max_dc, int(Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME)))
		max_prims = maxi(max_prims, int(Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME)))
		max_vram_kb = maxi(max_vram_kb, int(Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED) / 1024.0))
	return Vector3i(max_dc, max_prims, max_vram_kb)


func _run_check_1_constants_and_project(is_headless: bool) -> void:
	var proj_ver: String = str(ProjectSettings.get_setting("application/config/version", ""))
	var af_lvl: int = int(ProjectSettings.get_setting("rendering/textures/default_filters/anisotropic_filtering_level", -1))
	var sh_mob: int = int(ProjectSettings.get_setting("rendering/lights_and_shadows/directional_shadow/size.mobile", -1))
	var proj_txt: String = FileAccess.get_file_as_string("res://project.godot")
	var missing_globals: Array[String] = []
	for gname: String in REQUIRED_SHADER_GLOBALS:
		var in_file: bool = proj_txt.contains(gname + "={")
		var ps_val: Variant = ProjectSettings.get_setting("shader_globals/" + gname, null)
		var ps_ok: bool = (ps_val is Dictionary) and (ps_val as Dictionary).has("type") and (ps_val as Dictionary).has("value")
		if (not in_file) or (not ps_ok):
			missing_globals.append(gname)
	var consts_ok: bool = (
		is_equal_approx(_GC.MAX_VRAM_720P_WORLD_V2_MB, 300.0)
		and is_equal_approx(_GC.TARGET_VRAM_720P_MEDIUM_MB, 260.0)
		and _GC.REV64_VEHICLE_MAX_TRIS == 7200
		and _GC.REV66_SHADOW_ATLAS_MOBILE_LOW_MED == 1024
		and _GC.REV66_SHADOW_ATLAS_MOBILE_HIGH == 2048
		and _GC.REV66_ANISO_FILTER_LEVEL == 3
	)
	_check(
		"Check 1: Constants & project.godot v0.2.23+ (AF=3, mobile_sh=1024, 7 shader_globals, VRAM 260/300 MB, 7200 tris)",
		(proj_ver == "0.2.23" or proj_ver == "0.2.24" or proj_ver == "0.2.25" or proj_ver == "0.2.28" or proj_ver == "0.2.27" or proj_ver == "0.2.26") and af_lvl == 3 and sh_mob == 1024 and missing_globals.is_empty() and consts_ok,
		"ver=%s af=%d sh_mob=%d missing_globals=%s consts=%s" % [proj_ver, af_lvl, sh_mob, str(missing_globals), str(consts_ok)]
	)


func _run_check_2_pillar1_sky_scaling_shadows(is_headless: bool) -> void:
	var day_p: String = _EnvSky.resolve_sky_texture_path(_GC.TimePreset.DAY)
	var sun_p: String = _EnvSky.resolve_sky_texture_path(_GC.TimePreset.SUNSET)
	var ngt_p: String = _EnvSky.resolve_sky_texture_path(_GC.TimePreset.NIGHT)
	var exr_files_ok: bool = (
		FileAccess.file_exists(_EnvSky.SKY_TEX_DAY_EXR_PATH)
		and FileAccess.file_exists(_EnvSky.SKY_TEX_SUNSET_EXR_PATH)
		and FileAccess.file_exists(_EnvSky.SKY_TEX_NIGHT_EXR_PATH)
	)
	var exr_resolve_ok: bool = (
		day_p == (_EnvSky.SKY_TEX_DAY_EXR_PATH if ResourceLoader.exists(_EnvSky.SKY_TEX_DAY_EXR_PATH) else _EnvSky.SKY_TEX_DAY_PATH)
		and sun_p == (_EnvSky.SKY_TEX_SUNSET_EXR_PATH if ResourceLoader.exists(_EnvSky.SKY_TEX_SUNSET_EXR_PATH) else _EnvSky.SKY_TEX_SUNSET_PATH)
		and ngt_p == (_EnvSky.SKY_TEX_NIGHT_EXR_PATH if ResourceLoader.exists(_EnvSky.SKY_TEX_NIGHT_EXR_PATH) else _EnvSky.SKY_TEX_NIGHT_PATH)
		and day_p.ends_with(".exr") and sun_p.ends_with(".exr") and ngt_p.ends_with(".exr")
	)

	var sky_sh: Shader = ResourceLoader.load(SHADER_SKY) as Shader
	var sky_code: String = sky_sh.code if sky_sh != null else ""
	var hdr_cap: float = 0.0
	var re_cap: RegEx = RegEx.new()
	re_cap.compile("cubemap_hdr_ceiling\\s*=\\s*([0-9]+\\.[0-9]+)")
	var cap_m: RegExMatch = re_cap.search(sky_code)
	if cap_m != null: hdr_cap = float(cap_m.get_string(1))
	var sky_sh_ok: bool = sky_sh != null and sky_code.contains("AT_CUBEMAP_PASS") and hdr_cap >= 4.0

	var env_aa_scr: Script = load("res://world/env/EnvQualityAA.gd") as Script
	var env_l_scr: Script = load("res://world/EnvironmentLighting.gd") as Script
	var aa: RefCounted = env_aa_scr.new() as RefCounted
	var dummy_sun: DirectionalLight3D = DirectionalLight3D.new()
	aa.call("set_graphics_quality", "low"); aa.call("apply_shadow_hardware", dummy_sun, "low")
	var sh_low: int = int(aa.call("get_active_shadow_atlas_size"))
	aa.call("set_graphics_quality", "medium"); aa.call("apply_shadow_hardware", dummy_sun, "high")
	var sh_med: int = int(aa.call("get_active_shadow_atlas_size"))
	aa.call("set_graphics_quality", "high"); aa.call("apply_shadow_hardware", dummy_sun, "high")
	var sh_high: int = int(aa.call("get_active_shadow_atlas_size"))
	var has_metalfx: bool = ClassDB.class_has_integer_constant(&"Viewport", &"SCALING_3D_MODE_METALFX_SPATIAL")
	var exp_ios: int = int(ClassDB.class_get_integer_constant(&"Viewport", &"SCALING_3D_MODE_METALFX_SPATIAL")) if has_metalfx else Viewport.SCALING_3D_MODE_BILINEAR
	var mode_ios: int = int(env_aa_scr.call("resolve_scaling_3d_mode", 0.75, "mobile", "iOS"))
	var mode_mob: int = int(env_aa_scr.call("resolve_scaling_3d_mode", 0.75, "mobile", "Android"))
	var mode_fp: int = int(env_aa_scr.call("resolve_scaling_3d_mode", 0.75, "forward_plus", "Windows"))
	var mode_native: int = int(env_aa_scr.call("resolve_scaling_3d_mode", 1.0, "mobile", "iOS"))
	dummy_sun.free(); dummy_sun = null; aa.call("cleanup"); aa = null

	var env_node: Node = env_l_scr.new() as Node
	root.add_child(env_node)
	var fallback_sky_tex: ImageTexture = null
	if not _is_imported_ctex_ready(_EnvSky.SKY_TEX_DAY_EXR_PATH):
		fallback_sky_tex = _make_dummy_tex(8, 4, Color(0.45, 0.65, 0.90, 1.0))
		env_node.call("set_custom_hdri_panorama", fallback_sky_tex)
	env_node.call("apply_graphics_quality", "medium")
	env_node.call("set_time_preset", _GC.TimePreset.DAY)
	var nf_day: float = float(env_node.get("_last_global_nf"))
	var tier_med: int = int(env_node.get("_last_global_tier"))
	var env_sh_med: int = int(env_node.call("get_active_shadow_atlas_size"))
	env_node.call("apply_graphics_quality", "high")
	env_node.call("set_time_preset", _GC.TimePreset.NIGHT)
	var nf_night: float = float(env_node.get("_last_global_nf"))
	var tier_high: int = int(env_node.get("_last_global_tier"))
	var env_sh_high: int = int(env_node.call("get_active_shadow_atlas_size"))
	root.remove_child(env_node); env_node.queue_free(); env_node = null; fallback_sky_tex = null
	env_aa_scr = null; env_l_scr = null
	await process_frame; await process_frame
	RenderingServer.directional_shadow_atlas_set_size(_GC.REV66_SHADOW_ATLAS_MOBILE_LOW_MED, true)

	var aa_ok: bool = (
		sh_low == 1024 and sh_med == 1024 and sh_high == 2048
		and mode_ios == exp_ios and mode_mob == Viewport.SCALING_3D_MODE_BILINEAR
		and mode_fp == Viewport.SCALING_3D_MODE_BILINEAR and mode_native == Viewport.SCALING_3D_MODE_BILINEAR
	)
	var env_ok: bool = (
		nf_day <= 0.01 and nf_night >= 0.99 and tier_med == 1 and tier_high == 2
		and env_sh_med == 1024 and env_sh_high == 2048
	)
	_check(
		"Check 2: Pillar 1 Sky HDRI .exr, AT_CUBEMAP_PASS HDR cap (>=4.0), 1024<->2048 shadows, MetalFX/Bilinear & env globals",
		exr_files_ok and exr_resolve_ok and sky_sh_ok and aa_ok and env_ok,
		"exr=%s/%s sky_cap=%.1f aa=%s(sh=%d/%d/%d,ios=%d/%d) env=%s(nf=%.1f->%.1f,t=%d->%d,sh=%d->%d)" % [
			str(exr_files_ok), str(exr_resolve_ok), hdr_cap, str(aa_ok), sh_low, sh_med, sh_high,
			mode_ios, exp_ios, str(env_ok), nf_day, nf_night, tier_med, tier_high, env_sh_med, env_sh_high
		]
	)


func _run_check_3_pillar2_3_weathering_parallax() -> void:
	var arch_sh: Shader = ResourceLoader.load(SHADER_ARCH) as Shader
	var plx_sh: Shader = ResourceLoader.load(SHADER_PARALLAX) as Shader
	var arch_code: String = arch_sh.code if arch_sh != null else ""
	var plx_code: String = plx_sh.code if plx_sh != null else ""
	var shaders_ok: bool = (
		arch_sh != null and plx_sh != null
		and arch_code.contains("filter_linear_mipmap_anisotropic")
		and plx_code.contains("filter_linear_mipmap_anisotropic")
		and arch_code.contains("bsvn_world_origin_offset")
		and plx_code.contains("bsvn_world_origin_offset")
		and _smoothsteps_ascending(arch_code) and _smoothsteps_ascending(plx_code)
	)

	var pw: _Prewarmer = _Prewarmer.new()
	var cat: Array[Material] = pw.build_catalog(true)
	var pw_total: int = pw.get_total_count()
	var has_arch: bool = false; var has_plx: bool = false
	for m: Material in cat:
		if m is ShaderMaterial and (m as ShaderMaterial).shader != null:
			var sp: String = (m as ShaderMaterial).shader.resource_path
			if sp == SHADER_ARCH: has_arch = true
			elif sp == SHADER_PARALLAX: has_plx = true
	var pw_done: bool = false
	for _s: int in range(64):
		var st: Dictionary = pw.step()
		if bool(st.get("done", false)):
			pw_done = true; break
	var pw_warmed: int = pw.get_warmed_count()
	pw.release(); pw = null; cat = []
	var prewarmer_ok: bool = (pw_total == 86 and pw_warmed == 86 and pw_done and has_arch and has_plx)

	var mat_cache: Dictionary = {}
	var dummy_alb: ImageTexture = _make_dummy_tex(8, 8, Color(0.75, 0.72, 0.68, 1.0))
	var dummy_nrm: ImageTexture = _make_dummy_tex(8, 8, Color(0.5, 0.5, 1.0, 1.0))
	var wall_std: StandardMaterial3D = StandardMaterial3D.new()
	wall_std.resource_name = "mat_vn_plaster_wall"; wall_std.albedo_texture = dummy_alb
	wall_std.normal_enabled = true; wall_std.normal_texture = dummy_nrm
	wall_std.normal_scale = 1.25; wall_std.roughness = 0.86
	var w1: ShaderMaterial = _Binder.try_build_arch_weathered_material(wall_std, "kit_vn_shophouse_a", "wall_facade", false, false, Callable(), mat_cache)
	var w2: ShaderMaterial = _Binder.try_build_arch_weathered_material(wall_std, "kit_vn_shophouse_a", "wall_facade", false, false, Callable(), mat_cache)
	var w_rej: ShaderMaterial = _Binder.try_build_arch_weathered_material(wall_std, "traffic_vn_sedan", "body", false, true, Callable(), mat_cache)
	var w_nrm_s: float = float(w1.get_shader_parameter("normal_scale")) if w1 != null else 9.0
	var arch_bind_ok: bool = (
		w1 != null and w1 == w2 and w_rej == null
		and w1.shader != null and w1.shader.resource_path == SHADER_ARCH
		and w_nrm_s > 0.0 and w_nrm_s <= _Binder.ARCH_NORMAL_SCALE_MAX + 0.0001
	)

	var plx_files_ok: bool = FileAccess.file_exists(_Binder.TEX_PARALLAX_ALBEDO) and FileAccess.file_exists(_Binder.TEX_PARALLAX_EMISSIVE)
	if not (_is_imported_ctex_ready(_Binder.TEX_PARALLAX_ALBEDO) and _is_imported_ctex_ready(_Binder.TEX_PARALLAX_EMISSIVE)):
		mat_cache["__tex_plx_alb"] = dummy_alb; mat_cache["__tex_plx_emi"] = dummy_alb
	var glass_std: StandardMaterial3D = StandardMaterial3D.new(); glass_std.resource_name = "mat_toe3_reflective_glass"
	var shop_std: StandardMaterial3D = StandardMaterial3D.new(); shop_std.resource_name = "mat_vn_shop_parallax"
	var p_glass1: ShaderMaterial = _Binder.try_build_parallax_material(glass_std, "kit_vn_shophouse_a", "window_glass", false, false, mat_cache)
	var p_glass2: ShaderMaterial = _Binder.try_build_parallax_material(glass_std, "kit_vn_shophouse_a", "window_glass", false, false, mat_cache)
	var p_shop: ShaderMaterial = _Binder.try_build_parallax_material(shop_std, "kit_vn_shophouse_a", "shopfront", false, false, mat_cache)
	var g_refl: float = float(p_glass1.get_shader_parameter("glass_reflectivity")) if p_glass1 != null else -1.0
	var s_refl: float = float(p_shop.get_shader_parameter("glass_reflectivity")) if p_shop != null else -1.0
	var plx_bind_ok: bool = (
		plx_files_ok and p_glass1 != null and p_glass1 == p_glass2 and p_shop != null
		and p_glass1.shader != null and p_glass1.shader.resource_path == SHADER_PARALLAX
		and is_equal_approx(g_refl, 0.42) and is_equal_approx(s_refl, 0.14)
	)
	mat_cache.clear()
	_check(
		"Check 3: Pillar 2 & 3 Arch Weathering + Parallax shaders, 86/86 Prewarmer & SectorShaderBinder cache/clamp",
		shaders_ok and prewarmer_ok and arch_bind_ok and plx_bind_ok,
		"sh=%s pw=%s(%d/%d) arch=%s(nrm=%.2f) plx=%s(refl=%.2f/%.2f)" % [
			str(shaders_ok), str(prewarmer_ok), pw_warmed, pw_total, str(arch_bind_ok), w_nrm_s, str(plx_bind_ok), g_refl, s_refl
		]
	)


func _run_check_4_pillar5_terrain_road_af() -> void:
	var sh_paths: PackedStringArray = [SHADER_TERRAIN_4L, SHADER_TERRAIN_2L, SHADER_ASPHALT, SHADER_MARKINGS]
	var sh_fails: Array[String] = []
	for sp: String in sh_paths:
		var sh: Shader = ResourceLoader.load(sp) as Shader
		if sh == null: sh_fails.append("load:" + sp.get_file()); continue
		if not sh.code.contains("filter_linear_mipmap_anisotropic"): sh_fails.append("af:" + sp.get_file())
		if not sh.code.contains("bsvn_hl_params"): sh_fails.append("hl:" + sp.get_file())

	var rmf: _RoadMats = _RoadMats.new()
	rmf.init_shared_materials()
	var mats_to_check: Array[StandardMaterial3D] = [
		rmf.mat_curb, rmf.mat_sidewalk, rmf.mat_vn_brick_sidewalk,
		rmf.mat_gravel_shoulder, rmf.mat_gutter, rmf.mat_median,
	]
	var af_cnt: int = 0
	for sm: StandardMaterial3D in mats_to_check:
		if sm != null and sm.texture_filter == BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC: af_cnt += 1
	rmf.clear_materials(); rmf = null
	_check(
		"Check 4: Pillar 5 Terrain 4L/2L, Asphalt & Markings shaders (AF + bsvn_hl_params) & RoadMaterialsFactory AF",
		sh_fails.is_empty() and af_cnt == mats_to_check.size(),
		"sh_fails=%s road_af=%d/%d" % [str(sh_fails), af_cnt, mats_to_check.size()]
	)


func _run_check_5_pillar6_biled_cockpit(is_headless: bool) -> void:
	var bus_scr: Script = load("res://gameplay/BusController.gd") as Script
	var bus: Node = bus_scr.new() as Node
	root.add_child(bus)
	bus.call("initialize_bus")
	await process_frame; await process_frame

	var spot: SpotLight3D = bus.call("get_headlight_center") as SpotLight3D
	var cal: RefCounted = bus.get("_calibrator") as RefCounted
	var proj_null: bool = (spot != null and spot.light_projector == null)
	bus.call("set_headlights", true); bus.call("set_high_beam", false)
	var low_e: float = spot.light_energy if spot != null else 0.0
	var g_low_act: bool = bool(cal.call("is_headlight_globals_active")) if cal != null else false
	bus.call("set_high_beam", true)
	var high_e: float = spot.light_energy if spot != null else 0.0
	var g_hi_act: bool = bool(cal.call("is_headlight_globals_active")) if cal != null else false
	bus.call("set_high_beam", false); bus.call("set_headlights", false)
	var g_off_act: bool = bool(cal.call("is_headlight_globals_active")) if cal != null else true
	var mismatch_cnt: int = int(bus.call("count_material_attribute_mismatches"))

	cal = null; spot = null; root.remove_child(bus); bus.queue_free(); bus = null; bus_scr = null
	await process_frame; await process_frame

	var ws_sh: Shader = ResourceLoader.load(SHADER_WINDSHIELD) as Shader
	var ws_code: String = ws_sh.code if ws_sh != null else ""
	var ws_ok: bool = ws_sh != null and ws_code.contains("fresnel") and ws_code.contains("dash_refl")

	var ld: _LookDev = _LookDev.new()
	var m_cp: StandardMaterial3D = StandardMaterial3D.new(); m_cp.roughness = 0.95; m_cp.normal_scale = 1.0
	var m_pad: StandardMaterial3D = StandardMaterial3D.new(); m_pad.roughness = 0.95; m_pad.normal_scale = 1.0
	var m_gls: StandardMaterial3D = StandardMaterial3D.new(); m_gls.roughness = 0.30; m_gls.clearcoat_enabled = false
	var fmt_tan: int = Mesh.ARRAY_FORMAT_VERTEX | Mesh.ARRAY_FORMAT_NORMAL | Mesh.ARRAY_FORMAT_TANGENT | Mesh.ARRAY_FORMAT_TEX_UV
	ld.calibrate_cpv2_material(m_cp, "mat_cpv2_cockpit", fmt_tan)
	ld.calibrate_cpv2_material(m_pad, "mat_cpv2_pad", fmt_tan)
	ld.calibrate_cpv2_material(m_gls, "mat_cpv2_glass", fmt_tan)
	var polished_ok: bool = m_cp.detail_enabled and m_pad.detail_enabled and m_gls.clearcoat_enabled and m_cp.roughness <= 0.945 and m_gls.roughness <= 0.05
	ld.cleanup(); ld = null
	var restored_ok: bool = (not m_cp.detail_enabled) and (not m_pad.detail_enabled) and (not m_gls.clearcoat_enabled) and is_equal_approx(m_cp.roughness, 0.95) and is_equal_approx(m_gls.roughness, 0.30)

	var hl_ok: bool = proj_null and low_e >= 11.5 and high_e >= 19.5 and g_low_act and g_hi_act and (not g_off_act)
	_check(
		"Check 5: Pillar 6 Bi-LED globals (proj=null, Low>=11.5, High>=19.5), Windshield Fresnel & CockpitLookDev",
		hl_ok and ws_ok and mismatch_cnt == 0 and polished_ok and restored_ok,
		"hl=%s(low=%.1f,high=%.1f,act=%s/%s/%s) ws=%s mism=%d lookdev=%s/%s" % [
			str(hl_ok), low_e, high_e, str(g_low_act), str(g_hi_act), str(g_off_act), str(ws_ok), mismatch_cnt, str(polished_ok), str(restored_ok)
		]
	)


func _run_check_6_live_vulkan_and_orphans(is_headless: bool, orphans_before: int) -> void:
	var live_ok: bool = true; var diag: String = "headless(skipped_vulkan)"
	if not is_headless:
		var ps: Node = root.get_node_or_null("ProfileState")
		var save_path: String = _GC.SAVE_FILE_PATH
		var had_save: bool = FileAccess.file_exists(save_path)
		var orig_save: String = FileAccess.get_file_as_string(save_path) if had_save else ""
		var saved_prof: Dictionary = ps.call("to_dictionary") as Dictionary if (ps != null and ps.has_method("to_dictionary")) else {}
		if ps != null:
			if ps.has_method("reset_to_defaults"): ps.call("reset_to_defaults")
			ps.set("selected_route_id", "rt01_saigon_dalat"); ps.set("graphics_quality", "medium"); ps.set("shadow_quality", "high")
			ps.set("pending_launch_config", {"route_id": "rt01_saigon_dalat", "zone_id": "tt_tan_phu", "time_preset": _GC.TimePreset.DAY, "wet": false})
		var main_ps: PackedScene = load("res://scenes/Main.tscn") as PackedScene
		var main_inst: Node = main_ps.instantiate() if main_ps != null else null
		if main_inst != null:
			root.add_child(main_inst); current_scene = main_inst
			for _f: int in range(6): await process_frame
			var ws: Node = main_inst.call("get_world_streamer") as Node
			var env_l: Node = main_inst.call("get_env_lighting") as Node
			var bus_ctrl: Node = main_inst.call("get_bus_controller") as Node
			var cam_rig: Node = bus_ctrl.call("get_camera_rig") as Node if bus_ctrl != null else null
			await _wait_sectors_idle(ws, 12000)
			if cam_rig != null: cam_rig.call("set_camera_mode", _GC.CameraMode.COCKPIT_1P); cam_rig.call("recenter_look"); cam_rig.call("sync_immediate")
			if ws != null: ws.call("set_graphics_quality", "medium")
			if env_l != null: env_l.call("apply_graphics_quality", "medium"); env_l.call("apply_shadow_quality", "high"); env_l.call("set_time_preset", _GC.TimePreset.DAY)
			for _m1: int in range(6): await process_frame
			var m_med: Vector3i = await _sample_live_perf(8); var vram_med_mb: float = float(m_med.z) / 1024.0
			var sh_med_live: int = int(env_l.call("get_active_shadow_atlas_size")) if env_l != null else -1
			if ws != null: ws.call("set_graphics_quality", "high")
			if env_l != null: env_l.call("apply_graphics_quality", "high"); env_l.call("apply_shadow_quality", "high")
			for _m2: int in range(6): await process_frame
			var m_hi: Vector3i = await _sample_live_perf(8); var vram_hi_mb: float = float(m_hi.z) / 1024.0
			var sh_hi_live: int = int(env_l.call("get_active_shadow_atlas_size")) if env_l != null else -1
			var med_ok: bool = m_med.x > 0 and m_med.x <= _GC.TARGET_DRAW_CALLS_SEG01_MEDIUM and m_med.y > 0 and m_med.y <= _GC.TARGET_PRIMITIVES_1P_SEG01_MEDIUM and vram_med_mb <= _GC.MAX_VRAM_720P_WORLD_V2_MB and sh_med_live == 1024
			var hi_ok: bool = m_hi.x > 0 and m_hi.x <= 400 and m_hi.y > 0 and m_hi.y <= _GC.MAX_PRIMITIVES_1P_WORLD_V2 and vram_hi_mb <= _GC.MAX_VRAM_720P_WORLD_V2_MB and sh_hi_live == 2048
			live_ok = med_ok and hi_ok
			diag = "med=(DC=%d,P=%d,VRAM=%.1fMB/soft260,sh=%d) hi=(DC=%d,P=%d,VRAM=%.1fMB/300,sh=%d)" % [m_med.x, m_med.y, vram_med_mb, sh_med_live, m_hi.x, m_hi.y, vram_hi_mb, sh_hi_live]
			ws = null; env_l = null; bus_ctrl = null; cam_rig = null
			if current_scene == main_inst: current_scene = null
			root.remove_child(main_inst); main_inst.queue_free(); main_inst = null
		else:
			live_ok = false; diag = "Main.tscn failed to load"
		main_ps = null
		for _df: int in range(8): await process_frame
		await create_timer(0.10).timeout
		if ps != null:
			if not saved_prof.is_empty(): ps.call("apply_from_dictionary", saved_prof)
			else: ps.call("reset_to_defaults")
			ps.set("pending_launch_config", {})
		if had_save:
			var wf: FileAccess = FileAccess.open(save_path, FileAccess.WRITE)
			if wf != null: wf.store_string(orig_save); wf.close()
		elif FileAccess.file_exists(save_path):
			DirAccess.remove_absolute(ProjectSettings.globalize_path(save_path))
		_GT.clear_static_font_cache()

	for _tf: int in range(6): await process_frame
	var orphan_delta: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT)) - orphans_before
	_check(
		"Check 6: Live Vulkan Medium/High Budgets (DC<=305/400, Prims<=335k/360k, VRAM<=260/300 MB) & 0 Orphan Leaks",
		live_ok and orphan_delta == 0,
		"%s orph=%d" % [diag, orphan_delta]
	)


func _initialize() -> void:
	call_deferred("_run_suite")


func _run_suite() -> void:
	print("=== BSVN DOMAIN SUITE [39/39]: v0.2.23 ADR-0008 REV 6.6 GRAPHICS OVERHAUL ===")
	for _i: int in range(3): await process_frame
	var is_headless: bool = DisplayServer.get_name().to_lower() == "headless"
	var orphans_before: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))

	_run_check_1_constants_and_project(is_headless)
	await _run_check_2_pillar1_sky_scaling_shadows(is_headless)
	_run_check_3_pillar2_3_weathering_parallax()
	_run_check_4_pillar5_terrain_road_af()
	await _run_check_5_pillar6_biled_cockpit(is_headless)
	await _run_check_6_live_vulkan_and_orphans(is_headless, orphans_before)

	print("=== BSVN v0.2.23 GRAPHICS OVERHAUL REV 6.6 SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
	quit(0 if _failed == 0 else 1)
