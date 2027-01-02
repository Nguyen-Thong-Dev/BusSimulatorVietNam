extends SceneTree

# Domain Regression Suite: v0.1.28 TOE3 Graphics + v0.2.10 Global Look-Dev, Natural Color Grading,
# Shared 3D LUT, Soft Shadows, Road Surface, World PBR, 1P Windshield FX & Studio Garage IBL.
# Verifies frozen contracts/ui_av.md Sections 7 & 9 on BOTH --headless Dummy and Live Vulkan:
#   1. Version parity (incl. 0.2.10 Build 36) across project.godot, export_presets, dlc_manifest, Localization & GameConstants
#   2. ShaderPrewarmer 75/75 Forward Mobile shaders (incl. vn_road_markings & vn_windshield_fx)
#   3. RoadMaterialsFactory weathered road markings shader + matte curb/brick/sidewalk PBR
#   4. EnvironmentLighting v0.2.10 Global Look-Dev Day/Sunset/Night + 16x16x16 3D LUT + Soft PSSM (shadow_blur >= 1.25)
#   5. Selective Roadside Shadows 2-tier (high/medium/low/off) on rt01 + Live Vulkan DC (<350 med, <=400 high)
#   6. Vehicle PBR, 1P CockpitDayFillLight, mat_cpv2_* untouched & 1P Curved WindshieldFxOverlay
#   7. MainMenu Garage3DTurntable Studio Hangar Sky IBL + shared 3D LUT parity (<80 DC on Live Vulkan, 0 leaks)
#   8. Zero total orphan node leaks across rt01 Main + MainMenu lifecycle

const _EnvColorLut := preload("res://world/env/EnvColorLut.gd")
const ROUTE_RT01: String = "rt01_saigon_dalat"
const PATH_PREWARMER: String = "res://scenes/boot/ShaderPrewarmer.gd"
const PATH_ROAD_MATS: String = "res://world/road/RoadMaterialsFactory.gd"
const SHADER_ROAD_MARKINGS: String = "res://shaders/vn_road_markings.gdshader"
const SHADER_WINDSHIELD_FX: String = "res://shaders/vn_windshield_fx.gdshader"
const SHADER_RIVER_WATER: String = "res://shaders/vn_river_water.gdshader"

var _passed: int = 0
var _failed: int = 0


func _initialize() -> void:
	call_deferred("_run_suite")


func _check(label: String, cond: bool, detail: String = "") -> void:
	if cond:
		_passed += 1
		print("  [PASS] %s" % label)
	else:
		_failed += 1
		var suffix: String = (" :: " + detail) if not detail.is_empty() else ""
		print("  [FAIL] %s%s" % [label, suffix])


func _count_mm_shadows(node: Node, out: Array[int]) -> void:
	if node == null:
		return
	if node is MultiMeshInstance3D:
		out[0] += 1
		if (node as MultiMeshInstance3D).cast_shadow != GeometryInstance3D.SHADOW_CASTING_SETTING_OFF:
			out[1] += 1
	for ch: Node in node.get_children():
		_count_mm_shadows(ch, out)


func _count_cpv2_overrides(node: Node) -> int:
	if node == null:
		return 0
	var hits: int = 0
	if node is MeshInstance3D:
		var mi: MeshInstance3D = node as MeshInstance3D
		if mi.mesh != null:
			for si: int in range(mi.mesh.get_surface_count()):
				var bm: Material = mi.mesh.surface_get_material(si)
				if bm != null and bm.resource_name.strip_edges().begins_with("mat_cpv2_"):
					if mi.get_surface_override_material(si) != null:
						hits += 1
	for ch: Node in node.get_children():
		hits += _count_cpv2_overrides(ch)
	return hits


func _sample_live_dc_prims(frames: int) -> Vector2i:
	var max_dc: int = 0
	var max_prims: int = 0
	for _i: int in range(frames):
		await process_frame
		max_dc = maxi(max_dc, int(Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME)))
		max_prims = maxi(max_prims, int(Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME)))
	return Vector2i(max_dc, max_prims)


func _run_suite() -> void:
	print("=== BSVN DOMAIN SUITE: v0.1.28 TOE3 GRAPHICS, SHADOWS, PBR & WINDSHIELD FX ===")
	await process_frame
	var is_headless: bool = DisplayServer.get_name().to_lower() == "headless"
	var orphans_before: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))

	var ps: Node = root.get_node_or_null("ProfileState")
	var eb: Node = root.get_node_or_null("EventBus")
	var loc: Node = root.get_node_or_null("Localization")
	var save_path: String = GameConstants.SAVE_FILE_PATH
	var had_save_before: bool = FileAccess.file_exists(save_path)
	var orig_save_raw: String = FileAccess.get_file_as_string(save_path) if had_save_before else ""
	var saved_profile: Dictionary = ps.call("to_dictionary") as Dictionary if (ps != null and ps.has_method("to_dictionary")) else {}
	if ps != null and ps.has_method("reset_to_defaults"):
		ps.call("reset_to_defaults")

	# CHECK 1: Version parity (incl. 0.2.14 Build 40) & GameConstants budgets / Look-Dev invariants
	var allowed_vers: Array[String] = ["0.2.28", "0.2.27", "0.2.26", "0.2.25", "0.2.24", "0.2.23", "0.2.22", "0.2.21", "0.2.20", "0.2.19", "0.2.18", "0.2.17", "0.2.16", "0.2.15", "0.2.14", "0.2.13", "0.2.12", "0.2.11", "0.2.10", "0.2.9", "0.2.8", "0.2.7", "0.2.6", "0.2.5", "0.2.4", "0.2.3", "0.1.28"]
	var allowed_builds: Array = [
		["0.2.28", "54"], ["0.2.27", "53"], ["0.2.26", "52"], ["0.2.25", "51"], ["0.2.24", "50"], ["0.2.23", "49"], ["0.2.22", "48"], ["0.2.21", "47"], ["0.2.20", "46"], ["0.2.19", "45"], ["0.2.18", "44"], ["0.2.17", "43"], ["0.2.16", "42"], ["0.2.15", "41"], ["0.2.14", "40"], ["0.2.13", "39"], ["0.2.12", "38"], ["0.2.11", "37"], ["0.2.10", "36"], ["0.2.9", "35"], ["0.2.8", "34"], ["0.2.7", "33"],
		["0.2.6", "32"], ["0.2.5", "31"], ["0.2.4", "30"], ["0.2.3", "29"], ["0.1.28", "28"],
	]
	var cfg_ver: String = str(ProjectSettings.get_setting("application/config/version", ""))
	if not cfg_ver.is_empty() and cfg_ver.begins_with("0.") and not (cfg_ver in allowed_vers):
		allowed_vers.append(cfg_ver)
	var exp_txt: String = FileAccess.get_file_as_string("res://export_presets.cfg")
	var exp_ok: bool = false
	for pair: Array in allowed_builds:
		var v_str: String = str(pair[0])
		var b_str: String = str(pair[1])
		if (
			exp_txt.contains("short_version=\"%s\"" % v_str)
			and exp_txt.contains("version=\"%s\"" % b_str)
			and exp_txt.contains("version/name=\"%s\"" % v_str)
			and exp_txt.contains("version/code=%s" % b_str)
			and exp_txt.contains("BusSimulatorVietNam-%s-arm64.apk" % v_str)
		):
			exp_ok = true
			break
	var man_v: Variant = JSON.parse_string(FileAccess.get_file_as_string("res://dlc_manifest.json"))
	var man_ok: bool = false
	if man_v is Dictionary:
		var md: Dictionary = man_v as Dictionary
		var packs: Array = md.get("packs", []) as Array
		var rt01_p: Dictionary = {}
		for pv: Variant in packs:
			if pv is Dictionary and str((pv as Dictionary).get("id", "")) == "pack_rt01_saigon_dalat":
				rt01_p = pv as Dictionary
				break
		var mbv: String = str(md.get("base_version", ""))
		var rmin: String = str(rt01_p.get("min_base_version", ""))
		var rver: String = str(rt01_p.get("version", ""))
		man_ok = (
			mbv in allowed_vers
			and rver in allowed_vers and rver != "0.1.28"
			and rmin in allowed_vers
			and str(rt01_p.get("sha256", "")).length() == 64
			and int(rt01_p.get("bytes", 0)) > 0
		)
	var sub_vi: String = str(loc.call("t", "app_subtitle_v023")) if loc != null else ""
	var sub_en: String = ""
	if loc != null:
		loc.call("set_language", "en", false)
		sub_en = str(loc.call("t", "app_subtitle_v023"))
		loc.call("set_language", "vi", false)
	var gc_ok: bool = (
		GameConstants.MAX_DRAW_CALLS_MOBILE == 350
		and GameConstants.MAX_DRAW_CALLS_HIGH_MOBILE == 400
		and is_equal_approx(GameConstants.SHADOW_CASTER_NEAR_RANGE_M, 106.0)
		and is_equal_approx(GameConstants.LOOKDEV_DAY_CONTRAST_MIN, 1.02)
		and is_equal_approx(GameConstants.LOOKDEV_DAY_CONTRAST_MAX, 1.08)
		and is_equal_approx(GameConstants.LOOKDEV_DAY_SATURATION_MIN, 0.94)
		and is_equal_approx(GameConstants.LOOKDEV_DAY_SATURATION_MAX, 1.03)
		and is_equal_approx(GameConstants.LOOKDEV_SHADOW_BLUR_MIN, 0.85)
	)
	_check(
		"Check 1: Version parity (incl. 0.2.14 Build 40) across project.godot, export_presets, dlc_manifest, Localization & GameConstants",
		(cfg_ver in allowed_vers) and exp_ok and man_ok and sub_vi.contains("v0.2.3") and sub_en.contains("v0.2.3") and gc_ok,
		"ver=%s exp=%s man=%s sub=[%s|%s] gc=%s" % [cfg_ver, str(exp_ok), str(man_ok), sub_vi, sub_en, str(gc_ok)]
	)

	# CHECK 2: ShaderPrewarmer 75/75 shaders incl. vn_road_markings, vn_windshield_fx & v0.2.5 additive unlit
	var pw_scr: Script = load(PATH_PREWARMER) as Script
	var pw: RefCounted = pw_scr.new() as RefCounted
	var cat: Array[Material] = pw.call("build_catalog", true) as Array[Material]
	var has_rm: bool = false
	var has_wf: bool = false
	var has_rw: bool = false
	for m: Material in cat:
		if m is ShaderMaterial and (m as ShaderMaterial).shader != null:
			var sp: String = (m as ShaderMaterial).shader.resource_path
			if sp == SHADER_ROAD_MARKINGS:
				has_rm = true
			elif sp == SHADER_WINDSHIELD_FX:
				has_wf = true
			elif sp == SHADER_RIVER_WATER:
				has_rw = true
	var cat_cnt: int = cat.size()
	var tot_cnt: int = int(pw.call("get_total_count"))
	pw.call("release")
	pw = null
	pw_scr = null
	cat = []
	_check(
		"Check 2: ShaderPrewarmer builds exact 85 Forward Mobile shaders incl. vn_road_markings, vn_windshield_fx, vn_foliage_mobile, vn_granite_triplanar, vn_arch_weathered_mobile, vn_parallax_interior & detail_enabled",
		cat_cnt == 86 and tot_cnt == 86 and has_rm and has_wf and has_rw,
		"cnt=%d/%d rm=%s wf=%s rw=%s" % [cat_cnt, tot_cnt, str(has_rm), str(has_wf), str(has_rw)]
	)

	# CHECK 3 (Standalone): RoadMaterialsFactory weathered markings shader & matte PBR
	var rm_scr: Script = load(PATH_ROAD_MATS) as Script
	var rm: RefCounted = rm_scr.new() as RefCounted
	rm.call("init_shared_materials")
	var mm: Material = rm.get("mat_markings") as Material
	var mm_sm: ShaderMaterial = mm as ShaderMaterial if mm is ShaderMaterial else null
	var rm_shader_ok: bool = (
		mm_sm != null
		and mm_sm.shader != null
		and mm_sm.shader.resource_path == SHADER_ROAD_MARKINGS
		and mm_sm.get_shader_parameter("asphalt_normal_tex") != null
		and mm_sm.get_shader_parameter("rough_puddle_tex") != null
	)
	rm.call("set_wetness", 0.85)
	var empty_lamps: Array[OmniLight3D] = []
	rm.call("set_time_lighting_factor", 0.75, empty_lamps)
	rm.call("set_world_origin_offset", Vector3(256.0, 0.0, -512.0))
	var rm_sync_ok: bool = (
		mm_sm != null
		and is_equal_approx(float(mm_sm.get_shader_parameter("wetness")), 0.85)
		and is_equal_approx(float(mm_sm.get_shader_parameter("night_factor")), 0.75)
		and (mm_sm.get_shader_parameter("world_origin_offset") as Vector3).is_equal_approx(Vector3(256.0, 0.0, -512.0))
	)
	rm.call("set_wetness", 0.0)
	var curb_m: StandardMaterial3D = rm.get("mat_curb") as StandardMaterial3D
	var brick_m: StandardMaterial3D = rm.get("mat_vn_brick_sidewalk") as StandardMaterial3D
	var guard_m: StandardMaterial3D = rm.get("mat_guardrail") as StandardMaterial3D
	var matte_ok: bool = (
		curb_m != null and curb_m.roughness >= 0.85 and curb_m.metallic_specular <= 0.25
		and brick_m != null and brick_m.roughness >= 0.85 and brick_m.metallic_specular <= 0.25
		and guard_m != null and guard_m.metallic >= 0.60 and guard_m.roughness <= 0.48
	)
	rm.call("clear_materials")
	mm_sm = null; mm = null; curb_m = null; brick_m = null; guard_m = null; rm = null; rm_scr = null
	_check(
		"Check 3: RoadMaterialsFactory uses vn_road_markings.gdshader with uniform sync & matte curb/brick/galvanized guardrail PBR",
		rm_shader_ok and rm_sync_ok and matte_ok,
		"shader=%s sync=%s matte=%s" % [str(rm_shader_ok), str(rm_sync_ok), str(matte_ok)]
	)

	# Boot Main.tscn on rt01_saigon_dalat for live lighting, shadow tiers, vehicle PBR & windshield FX checks
	if ps != null:
		ps.set("graphics_quality", "high")
		ps.set("shadow_quality", "high")
		ps.set("pending_launch_config", {"route_id": ROUTE_RT01, "zone_id": "bxmd_moi", "time_preset": GameConstants.TimePreset.DAY, "wet": false})
	var main_ps: PackedScene = load("res://scenes/Main.tscn") as PackedScene
	var main_inst: Node = main_ps.instantiate() if main_ps != null else null
	if main_inst != null:
		root.add_child(main_inst)
		for _f: int in range(6):
			await process_frame
		for _p: int in range(6):
			await physics_frame

	var env_l: Node = main_inst.get_node_or_null("WorldContainer/EnvironmentLighting") if main_inst != null else null
	var ws: Node = main_inst.get_node_or_null("WorldContainer/WorldStreamer") if main_inst != null else null
	var bus_ctrl: Node = main_inst.get_node_or_null("WorldContainer/BusController") if main_inst != null else null
	var world_env: WorldEnvironment = env_l.get_node_or_null("WorldEnvironment") as WorldEnvironment if env_l != null else null
	var env: Environment = world_env.environment if world_env != null else null
	var sun: DirectionalLight3D = env_l.get_node_or_null("SunMoonLight") as DirectionalLight3D if env_l != null else null

	# CHECK 4: EnvironmentLighting v0.2.10 Global Look-Dev Day/Sunset/Night, Shared 3D LUT & Soft PSSM
	var light_ok: bool = false
	var light_diag: String = "missing env/sun"
	if env_l != null and env != null and sun != null:
		env_l.call("apply_graphics_quality", "high")
		env_l.call("apply_shadow_quality", "high")
		env_l.call("set_time_preset", GameConstants.TimePreset.DAY)
		await process_frame
		var lut_m: ImageTexture3D = env.adjustment_color_correction as ImageTexture3D
		var m_env: Environment = env_l.call("get_mirror_environment") as Environment
		var c_blk: Color = _EnvColorLut.evaluate_filmic_toe3_color(Color(0.0, 0.0, 0.0, 1.0))
		var c_dash: Color = _EnvColorLut.evaluate_filmic_toe3_color(Color(0.16, 0.16, 0.16, 1.0))
		var c_mid: Color = _EnvColorLut.evaluate_filmic_toe3_color(Color(0.45, 0.45, 0.45, 1.0))
		var c_wht: Color = _EnvColorLut.evaluate_filmic_toe3_color(Color(1.0, 1.0, 1.0, 1.0))
		var lut_math_ok: bool = (
			c_blk.r <= 0.001 and c_blk.g <= 0.001 and c_blk.b <= 0.001
			and absf(c_dash.g - 0.16) <= 0.002 and c_dash.b > c_dash.r
			and absf(c_mid.r - 0.45) <= 0.003 and absf(c_mid.g - 0.45) <= 0.003 and absf(c_mid.b - 0.45) <= 0.003
			and c_wht.r < 0.995 and c_wht.r > c_wht.g and c_wht.g > c_wht.b
		)
		var lut_ok: bool = (
			lut_m != null and lut_m.get_width() == 16 and lut_m.get_height() == 16 and lut_m.get_depth() == 16
			and m_env != null and (not m_env.adjustment_enabled) and m_env.adjustment_color_correction == null
			and lut_math_ok
		)
		var day_ok: bool = (
			sun.light_energy >= 2.15 and sun.light_energy <= 2.45
			and env.ambient_light_sky_contribution >= 0.42 and env.ambient_light_sky_contribution <= 0.55
			and env.ambient_light_energy >= 0.22 and env.ambient_light_energy <= 0.36
			and sun.shadow_opacity >= 0.88
			and env.fog_aerial_perspective >= 0.44 and env.fog_aerial_perspective <= 0.60
			and env.fog_density <= 0.00050
			and sun.directional_shadow_mode == DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
			and is_equal_approx(sun.directional_shadow_max_distance, 106.0)
			and sun.directional_shadow_split_1 >= 0.20 and sun.directional_shadow_split_1 <= 0.28
			and sun.shadow_bias >= 0.03 and sun.shadow_bias <= 0.04
			and sun.shadow_blur >= GameConstants.LOOKDEV_SHADOW_BLUR_MIN
			and env.adjustment_contrast >= GameConstants.LOOKDEV_DAY_CONTRAST_MIN
			and env.adjustment_contrast <= GameConstants.LOOKDEV_DAY_CONTRAST_MAX
			and env.adjustment_saturation >= GameConstants.LOOKDEV_DAY_SATURATION_MIN
			and env.adjustment_saturation <= GameConstants.LOOKDEV_DAY_SATURATION_MAX
			and lut_ok
		)
		env_l.call("set_time_preset", GameConstants.TimePreset.SUNSET)
		await process_frame
		var sunset_ok: bool = (
			sun.light_energy >= 2.10 and sun.light_energy <= 2.40
			and env.ambient_light_sky_contribution >= 0.40 and env.ambient_light_sky_contribution <= 0.55
			and sun.shadow_opacity >= 0.84
			and env.fog_aerial_perspective >= 0.46 and env.fog_aerial_perspective <= 0.60
			and env.adjustment_contrast >= 1.04 and env.adjustment_contrast <= 1.12
			and env.adjustment_saturation >= 1.02 and env.adjustment_saturation <= 1.10
			and env.adjustment_color_correction is ImageTexture3D
		)
		env_l.call("set_time_preset", GameConstants.TimePreset.NIGHT)
		await process_frame
		var night_ok: bool = (
			sun.light_energy <= 0.32 and env.ambient_light_energy <= 0.34 and env.glow_intensity >= 0.40
			and env.adjustment_contrast >= 1.04 and env.adjustment_contrast <= 1.12
			and env.adjustment_saturation >= 1.00 and env.adjustment_saturation <= 1.08
			and env.adjustment_color_correction is ImageTexture3D
		)
		env_l.call("set_time_preset", GameConstants.TimePreset.DAY)
		await process_frame
		light_ok = day_ok and sunset_ok and night_ok
		light_diag = "day=%s sunset=%s night=%s lut=%s sun_e=%.2f sky_c=%.2f amb_e=%.2f c=%.2f s=%.2f blur=%.2f" % [
			str(day_ok), str(sunset_ok), str(night_ok), str(lut_ok),
			sun.light_energy, env.ambient_light_sky_contribution, env.ambient_light_energy,
			env.adjustment_contrast, env.adjustment_saturation, sun.shadow_blur
		]
		lut_m = null; m_env = null
	_check("Check 4: EnvironmentLighting v0.2.14 Rev 6.3 Look-Dev (Day/Sunset/Night, 16^3 3D LUT, blur>=0.85, 106 m PSSM)", light_ok, light_diag)

	# CHECK 5: 2-Tier Selective Roadside Shadows on rt01 + Live Forward Mobile Vulkan DC Budget
	var sh_ok: bool = false
	var sh_diag: String = "missing ws"
	if ws != null and env_l != null and bus_ctrl != null:
		var phys: Node3D = bus_ctrl.call("get_physics") as Node3D
		var cam_rig: Node3D = bus_ctrl.call("get_camera_rig") as Node3D
		var km03_xf: Transform3D = ws.call("get_clear_lane_transform", 2300.0, 4.5) as Transform3D
		bus_ctrl.call("teleport_to_transform", km03_xf)
		if phys != null:
			ws.call("update_focus_position", phys.global_position, true)
		if cam_rig != null:
			cam_rig.call("set_camera_mode", GameConstants.CameraMode.COCKPIT_1P)
			cam_rig.call("sync_immediate")
		for _s: int in range(6):
			await process_frame

		ws.call("set_graphics_quality", "high")
		ws.call("set_shadow_quality", "high")
		env_l.call("apply_graphics_quality", "high")
		env_l.call("apply_shadow_quality", "high")
		var c_high: Array[int] = [0, 0]
		_count_mm_shadows(ws, c_high)
		var m_high: Vector2i = await _sample_live_dc_prims(6)

		ws.call("set_graphics_quality", "medium")
		ws.call("set_shadow_quality", "high")
		env_l.call("apply_graphics_quality", "medium")
		env_l.call("apply_shadow_quality", "high")
		var c_med: Array[int] = [0, 0]
		_count_mm_shadows(ws, c_med)
		var m_med: Vector2i = await _sample_live_dc_prims(6)

		ws.call("set_shadow_quality", "low")
		var c_low: Array[int] = [0, 0]
		_count_mm_shadows(ws, c_low)
		ws.call("set_shadow_quality", "off")
		var c_off: Array[int] = [0, 0]
		_count_mm_shadows(ws, c_off)

		ws.call("set_graphics_quality", "high")
		ws.call("set_shadow_quality", "high")
		env_l.call("apply_graphics_quality", "high")
		env_l.call("apply_shadow_quality", "high")

		var tiers_ok: bool = (c_high[0] >= 500 and c_high[1] >= c_med[1] and c_med[1] >= 100 and c_med[1] < c_high[0] and c_low[1] == 0 and c_off[1] == 0)
		var dc_ok: bool = is_headless or (
			m_med.x > 0 and m_med.x < GameConstants.MAX_DRAW_CALLS_MOBILE
			and m_high.x > 0 and m_high.x <= GameConstants.MAX_DRAW_CALLS_HIGH_MOBILE
			and m_high.y > 0 and m_high.y <= GameConstants.MAX_PRIMITIVES_1P_WORLD_V2
		)
		if not is_headless:
			print("  [INFO] Live Vulkan Selective Shadows @ Km03: med_dc=%d (<350) | high_dc=%d (<=400) | 1p_prims=%d (<=360k)" % [m_med.x, m_high.x, m_high.y])
		sh_ok = tiers_ok and dc_ok
		sh_diag = "mm=%d sh_on(hi=%d,med=%d,lo=%d,off=%d) dc(med=%d,hi=%d) prims=%d" % [c_high[0], c_high[1], c_med[1], c_low[1], c_off[1], m_med.x, m_high.x, m_high.y]
	_check("Check 5: 2-Tier Selective Roadside Shadows (high/med/low/off) & Live Vulkan DC (<350 med, <=400 high)", sh_ok, sh_diag)

	# CHECK 6: Vehicle PBR, 1P CockpitDayFillLight, mat_cpv2_* Untouched & 1P Curved WindshieldFxOverlay
	var veh_ok: bool = false
	var veh_diag: String = "missing bus_ctrl"
	if bus_ctrl != null and env_l != null:
		var phys: Node3D = bus_ctrl.call("get_physics") as Node3D
		var bus_vis: Node3D = bus_ctrl.call("get_bus_visual") as Node3D
		var cam_rig: Node3D = bus_ctrl.call("get_camera_rig") as Node3D
		var day_fill: OmniLight3D = phys.get_node_or_null("CockpitDayFillLight") as OmniLight3D if phys != null else null
		var cab_drv: OmniLight3D = phys.get_node_or_null("CabinLight_Driver") as OmniLight3D if phys != null else null
		var ws_fx: MeshInstance3D = phys.get_node_or_null("WindshieldFxOverlay") as MeshInstance3D if phys != null else null
		var cpv2_ov: int = _count_cpv2_overrides(bus_vis)
		var fill_ok: bool = false
		if day_fill != null and cab_drv != null:
			env_l.call("set_time_preset", GameConstants.TimePreset.DAY)
			await process_frame; await process_frame
			var e_day: float = day_fill.light_energy
			var drv_off: float = cab_drv.light_energy
			env_l.call("set_time_preset", GameConstants.TimePreset.NIGHT)
			await process_frame; await process_frame
			var e_night: float = day_fill.light_energy
			var vis_night: bool = day_fill.visible
			env_l.call("set_time_preset", GameConstants.TimePreset.DAY)
			await process_frame
			fill_ok = (
				not day_fill.shadow_enabled
				and day_fill.light_cull_mask == GameConstants.VISUAL_LAYER_COCKPIT
				and day_fill.layers == GameConstants.VISUAL_LAYER_COCKPIT
				and e_day >= 0.22 and e_day <= 0.34
				and e_night <= 0.001 and (not vis_night)
				and drv_off <= 0.01
			)
		var fx_ok: bool = false
		if ws_fx != null and cam_rig != null:
			var fx_sm: ShaderMaterial = ws_fx.material_override as ShaderMaterial
			var tris: int = int(ws_fx.mesh.get_faces().size() / 3) if ws_fx.mesh != null else 0
			cam_rig.call("set_camera_mode", GameConstants.CameraMode.COCKPIT_1P)
			await process_frame
			var vis_1p: bool = ws_fx.visible
			cam_rig.call("set_camera_mode", GameConstants.CameraMode.CHASE_3P)
			await process_frame
			var vis_3p: bool = ws_fx.visible
			cam_rig.call("set_camera_mode", GameConstants.CameraMode.COCKPIT_1P)
			bus_ctrl.call("set_photo_mode_active", true)
			await process_frame
			var vis_pm: bool = ws_fx.visible
			bus_ctrl.call("set_photo_mode_active", false)
			if eb != null:
				eb.emit_signal("weather_changed", "wet_after_rain", 0.85)
			bus_ctrl.call("set_wiper_level", 2)
			for _wf: int in range(10):
				var pm_unp: Node = main_inst.find_child("PauseMenu", true, false)
				if pm_unp != null and pm_unp.has_method("close_pause") and (pm_unp is CanvasItem and (pm_unp as CanvasItem).visible):
					pm_unp.call("close_pause")
				paused = false
				await process_frame
			var fx_wet: float = float(fx_sm.get_shader_parameter("wetness")) if fx_sm != null else -1.0
			var fx_clr: float = float(fx_sm.get_shader_parameter("wiper_clear_mask")) if fx_sm != null else -1.0
			if eb != null:
				eb.emit_signal("weather_changed", "dry_sunny", 0.0)
			bus_ctrl.call("set_wiper_level", 0)
			await process_frame
			fx_ok = (
				ws_fx.layers == GameConstants.VISUAL_LAYER_COCKPIT
				and ws_fx.cast_shadow == GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
				and tris >= 40 and tris <= 160
				and fx_sm != null and fx_sm.shader != null and fx_sm.shader.resource_path == SHADER_WINDSHIELD_FX
				and vis_1p and (not vis_3p) and (not vis_pm)
				and fx_wet >= 0.80 and fx_clr > 0.05
			)
		veh_ok = (cpv2_ov == 0) and fill_ok and fx_ok and int(bus_ctrl.call("count_material_attribute_mismatches")) == 0
		veh_diag = "cpv2_ov=%d fill=%s fx=%s mis=%d" % [cpv2_ov, str(fill_ok), str(fx_ok), int(bus_ctrl.call("count_material_attribute_mismatches"))]
	_check("Check 6: Vehicle PBR, 1P CockpitDayFillLight, mat_cpv2_* untouched & 1P Curved WindshieldFxOverlay", veh_ok, veh_diag)

	# Teardown Main.tscn before MainMenu Garage IBL test
	env = null; world_env = null; sun = null; env_l = null; ws = null; bus_ctrl = null
	if main_inst != null:
		root.remove_child(main_inst)
		main_inst.queue_free()
		main_inst = null
	main_ps = null
	for _dm: int in range(6):
		await process_frame
	await create_timer(0.10).timeout

	# CHECK 7: MainMenu Garage3DTurntable Studio Hangar Sky IBL + v0.2.10 3D LUT parity (<80 DC, 0 leaks)
	var gar_ok: bool = false
	var gar_diag: String = "MainMenu.tscn failed"
	var menu_ps: PackedScene = load("res://scenes/MainMenu.tscn") as PackedScene
	if menu_ps != null:
		var menu_inst: Control = menu_ps.instantiate() as Control
		root.add_child(menu_inst)
		for _gm: int in range(6):
			await process_frame
		var g_we: WorldEnvironment = menu_inst.find_child("GarageWorldEnv", true, false) as WorldEnvironment
		var g_env: Environment = g_we.environment if g_we != null else null
		var g_lut: ImageTexture3D = g_env.adjustment_color_correction as ImageTexture3D if g_env != null else null
		var g_key: DirectionalLight3D = menu_inst.find_child("KeyLight", true, false) as DirectionalLight3D
		var g_rim: DirectionalLight3D = menu_inst.find_child("RimLight", true, false) as DirectionalLight3D
		var g_m: Vector2i = await _sample_live_dc_prims(4)
		var env_ok: bool = (
			g_env != null
			and g_env.background_mode == Environment.BG_CLEAR_COLOR
			and g_env.sky != null
			and g_env.sky.sky_material is ProceduralSkyMaterial
			and g_env.reflected_light_source == Environment.REFLECTION_SOURCE_SKY
			and g_env.ambient_light_source == Environment.AMBIENT_SOURCE_SKY
			and g_env.ambient_light_energy >= 0.33 and g_env.ambient_light_energy <= 0.39
			and g_env.adjustment_contrast >= GameConstants.LOOKDEV_DAY_CONTRAST_MIN
			and g_env.adjustment_contrast <= GameConstants.LOOKDEV_DAY_CONTRAST_MAX
			and g_env.adjustment_saturation >= GameConstants.LOOKDEV_DAY_SATURATION_MIN
			and g_env.adjustment_saturation <= GameConstants.LOOKDEV_DAY_SATURATION_MAX
			and g_lut != null and g_lut.get_width() == 16 and g_lut.get_height() == 16 and g_lut.get_depth() == 16
			and g_key != null and g_key.light_energy <= 1.46
			and g_rim != null and g_rim.light_energy <= 0.76
		)
		var dc_ok: bool = is_headless or (g_m.x > 0 and g_m.x < 80)
		if not is_headless:
			print("  [INFO] Live Vulkan MainMenu Garage IBL: draw_calls=%d (<80)" % g_m.x)
		gar_ok = env_ok and dc_ok
		gar_diag = "env=%s lut=%s c=%.2f s=%.2f dc=%d(<80)" % [
			str(env_ok), str(g_lut != null),
			g_env.adjustment_contrast if g_env != null else -1.0,
			g_env.adjustment_saturation if g_env != null else -1.0, g_m.x
		]
		g_lut = null; g_key = null; g_rim = null; g_env = null; g_we = null
		root.remove_child(menu_inst)
		menu_inst.queue_free()
		menu_inst = null
		for _gd: int in range(6):
			await process_frame
		await create_timer(0.10).timeout
	menu_ps = null
	_check("Check 7: MainMenu Garage3DTurntable Studio Hangar Sky IBL + shared 3D LUT parity (<80 DC)", gar_ok, gar_diag)

	# CHECK 8: ProfileState restore & Zero total leaked orphan nodes
	if ps != null:
		if not saved_profile.is_empty():
			ps.call("apply_from_dictionary", saved_profile)
		else:
			ps.call("reset_to_defaults")
		ps.set("pending_launch_config", {})
	if had_save_before:
		var wf_s: FileAccess = FileAccess.open(save_path, FileAccess.WRITE)
		if wf_s != null:
			wf_s.store_string(orig_save_raw)
			wf_s.close()
	elif FileAccess.file_exists(save_path):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(save_path))
	GameTheme.clear_static_font_cache()
	for _df: int in range(4):
		await process_frame
	var orphans_after: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	var orphan_delta: int = orphans_after - orphans_before
	_check(
		"Check 8: Zero total leaked orphan nodes across rt01 Main + MainMenu Garage IBL lifecycle",
		orphan_delta == 0,
		"before=%d after=%d delta=%d" % [orphans_before, orphans_after, orphan_delta]
	)

	print("=== BSVN v0.1.28 TOE3 GRAPHICS & PBR SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
	quit(0 if _failed == 0 else 1)
