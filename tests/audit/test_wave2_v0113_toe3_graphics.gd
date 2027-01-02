extends SceneTree

# Wave 2 v0.1.13 - v0.1.15 Truckers of Europe 3 Graphics, Neutral Interior & Configurable AA Audit Suite
# Verifies all frozen TECH_CONTRACTS.md Sections 13 & 14 contracts inside Main.tscn & BootSplash.tscn:
#   1. project.godot v0.1.15 renderer=mobile, driver.ios=metal, driver.android=vulkan, msaa_3d=1 (Viewport.MSAA_2X),
#      reflection_size=256, reflection_count=4, positional_shadow=0, live boot MSAA/FXAA parity, SSAO/SSIL/SDFGI/Volumetric Fog all false
#   2. EnvironmentLighting across DAY, SUNSET, NIGHT (and wet_after_rain): AgX tonemap, balanced neutral sky+fill ambient
#      (Day [0.45..0.65] neutral warm fill, Sunset [0.55..0.75], Night [0.60..0.80]), sky AT_CUBEMAP_PASS ground bounce,
#      fog & aerial perspective, adjustments, Screen Glow on medium/high (OFF on low), SunMoonLight PSSM 2 Splits,
#      and 4-mode Anti-Aliasing matrix (off/fxaa/msaa_2x/msaa_2x_fxaa) + ProfileState + SettingsModal Tab 2 integration
#   3. Bus PBR materials & shadow casting: livery_body (with livery swap preservation), neutral clear mat_glass_windshield,
#      mat_glass_tinted, neutral charcoal mat_dash_vinyl & mat_trim_black (low specular), SteeringWheel cast_shadow ON,
#      Dash_LCD_Surface emission, 0 material attribute mismatches
#   4. Bus Child ReflectionProbe (under VehiclePhysics, UPDATE_ONCE, shadows OFF, AMBIENT_DISABLED,
#      origin_offset.y >= 4.0, sole ReflectionProbe in Main.tscn) & ContactShadowAO
#   5. Mirror SubViewport optimization: stripped AgX Camera3D.environment synced with ambient color/sky contribution
#      (no glow/fog/adjustments/heavy post-FX), positional_shadow_atlas_size == 0, adaptive viewport size (160x320/192x384/256x384)
#   6. Road/Yard/Terrain anti-tiling & calibrated normal_strength/roughness shaders;
#      BootSplash.tscn pure-2D, warms >= 55 shaders & 0 unwarmed StandardMaterial3D MaterialKey cold misses vs Main.tscn;
#      ProfileState & save-file restore & 0 leaked orphan nodes

const SHADER_ROAD_ASPHALT_PATH: String = "res://shaders/vn_road_asphalt.gdshader"
const SHADER_TERRAIN_SPLAT_PATH: String = "res://shaders/vn_terrain_splat.gdshader"

var _passed: int = 0
var _failed: int = 0
var _settings_changed_count: int = 0


func _on_settings_changed_audit() -> void:
	_settings_changed_count += 1


func _check(label: String, cond: bool, detail: String = "") -> void:
	if cond:
		_passed += 1
		print("  [PASS] %s" % label)
	else:
		_failed += 1
		print("  [FAIL] %s :: %s" % [label, detail])


func _parse_project_godot() -> Dictionary:
	var out: Dictionary = {}
	var f: FileAccess = FileAccess.open("res://project.godot", FileAccess.READ)
	if f == null:
		return out
	var section: String = ""
	while not f.eof_reached():
		var line: String = f.get_line().strip_edges()
		if line.is_empty() or line.begins_with(";"):
			continue
		if line.begins_with("[") and line.ends_with("]"):
			section = line.substr(1, line.length() - 2).strip_edges()
			continue
		var eq_idx: int = line.find("=")
		if eq_idx <= 0:
			continue
		var k: String = line.substr(0, eq_idx).strip_edges()
		var v: String = line.substr(eq_idx + 1).strip_edges()
		if v.length() >= 2 and v.begins_with("\"") and v.ends_with("\""):
			v = v.substr(1, v.length() - 2)
		var full_key: String = ("%s/%s" % [section, k]) if not section.is_empty() else k
		out[full_key] = v
	f.close()
	return out


func _find_active_std_material(node: Node, target_name: String) -> StandardMaterial3D:
	if node == null:
		return null
	if node is MeshInstance3D:
		var mi: MeshInstance3D = node as MeshInstance3D
		if mi.mesh != null:
			for s_idx: int in range(mi.mesh.get_surface_count()):
				var active_mat: Material = mi.get_active_material(s_idx)
				var base_mat: Material = mi.mesh.surface_get_material(s_idx)
				var active_nm: String = active_mat.resource_name.strip_edges() if active_mat != null else ""
				var base_nm: String = base_mat.resource_name.strip_edges() if base_mat != null else ""
				if (
					active_nm == target_name
					or active_nm.begins_with(target_name)
					or base_nm == target_name
					or base_nm.begins_with(target_name)
				):
					if active_mat is StandardMaterial3D:
						return active_mat as StandardMaterial3D
	elif node is MultiMeshInstance3D:
		var mmi: MultiMeshInstance3D = node as MultiMeshInstance3D
		if mmi.multimesh != null and mmi.multimesh.mesh != null:
			var mm_mesh: Mesh = mmi.multimesh.mesh
			for s_idx: int in range(mm_mesh.get_surface_count()):
				var smat: Material = mmi.material_override if mmi.material_override != null else mm_mesh.surface_get_material(s_idx)
				var base_m: Material = mm_mesh.surface_get_material(s_idx)
				var active_nm: String = smat.resource_name.strip_edges() if smat != null else ""
				var base_nm: String = base_m.resource_name.strip_edges() if base_m != null else ""
				if (
					active_nm == target_name
					or active_nm.begins_with(target_name)
					or base_nm == target_name
					or base_nm.begins_with(target_name)
				):
					if smat is StandardMaterial3D:
						return smat as StandardMaterial3D
	for child: Node in node.get_children():
		var found: StandardMaterial3D = _find_active_std_material(child, target_name)
		if found != null:
			return found
	return null


func _count_reflection_probes(node: Node) -> int:
	if node == null:
		return 0
	var count: int = 1 if (node is ReflectionProbe) else 0
	for child: Node in node.get_children():
		count += _count_reflection_probes(child)
	return count


func _count_3d_and_subviewport(node: Node, counts: Array[int]) -> void:
	if node == null:
		return
	if node is Node3D:
		counts[0] += 1
	if node is SubViewport:
		counts[1] += 1
	for child: Node in node.get_children():
		_count_3d_and_subviewport(child, counts)


func _collect_world_shader_materials(node: Node, out: Dictionary) -> void:
	if node == null:
		return
	if node is MeshInstance3D:
		var mi: MeshInstance3D = node as MeshInstance3D
		if mi.mesh != null:
			for s_idx: int in range(mi.mesh.get_surface_count()):
				var mat: Material = mi.get_active_material(s_idx)
				if mat is ShaderMaterial:
					var sm: ShaderMaterial = mat as ShaderMaterial
					if sm.shader != null:
						var spath: String = sm.shader.resource_path
						if spath == SHADER_ROAD_ASPHALT_PATH:
							var is_yard_v: Variant = _get_shader_float_param(sm, "is_concrete_yard")
							var is_yard: bool = (is_yard_v != null and float(is_yard_v) >= 0.5)
							if is_yard and not out.has("yard"):
								out["yard"] = sm
							elif (not is_yard) and not out.has("asphalt"):
								out["asphalt"] = sm
						elif spath == SHADER_TERRAIN_SPLAT_PATH and not out.has("terrain"):
							out["terrain"] = sm
	if out.has("asphalt") and out.has("yard") and out.has("terrain"):
		return
	for child: Node in node.get_children():
		_collect_world_shader_materials(child, out)


func _is_semver_at_least(ver: String, min_major: int, min_minor: int, min_patch: int) -> bool:
	var parts: PackedStringArray = ver.strip_edges().split(".")
	if parts.size() < 3:
		return false
	if not (parts[0].is_valid_int() and parts[1].is_valid_int() and parts[2].is_valid_int()):
		return false
	var maj: int = int(parts[0])
	var mn: int = int(parts[1])
	var pat: int = int(parts[2])
	if maj != min_major:
		return maj > min_major
	if mn != min_minor:
		return mn > min_minor
	return pat >= min_patch


func _get_shader_float_param(sm: ShaderMaterial, param_name: String) -> Variant:
	if sm == null:
		return null
	var v: Variant = sm.get_shader_parameter(param_name)
	if typeof(v) == TYPE_FLOAT or typeof(v) == TYPE_INT:
		return float(v)
	if sm.shader == null:
		return null
	var def_v: Variant = RenderingServer.shader_get_parameter_default(sm.shader.get_rid(), param_name)
	if typeof(def_v) == TYPE_FLOAT or typeof(def_v) == TYPE_INT:
		return float(def_v)
	return null


func _get_shader_float_or(sm: ShaderMaterial, param_name: String, fallback: float) -> float:
	var v: Variant = _get_shader_float_param(sm, param_name)
	return float(v) if v != null else fallback


func _shader_has_uniform(sm: ShaderMaterial, uniform_name: String) -> bool:
	if sm == null or sm.shader == null:
		return false
	for item: Variant in sm.shader.get_shader_uniform_list():
		if item is Dictionary and str((item as Dictionary).get("name", "")) == uniform_name:
			return true
	return false


func _env_has_heavy_postfx_disabled(env: Environment) -> bool:
	if env == null:
		return false
	return (
		(not env.ssao_enabled)
		and (not env.ssil_enabled)
		and (not env.sdfgi_enabled)
		and (not env.volumetric_fog_enabled)
	)


func _env_glow_in_toe3_band(env: Environment) -> bool:
	if env == null:
		return false
	return (
		env.glow_enabled
		and env.glow_blend_mode == Environment.GLOW_BLEND_MODE_SCREEN
		and env.glow_intensity >= 0.28
		and env.glow_intensity <= 0.48
		and env.glow_bloom >= 0.03
		and env.glow_bloom <= 0.08
		and env.glow_hdr_threshold >= 0.95
		and env.glow_hdr_threshold <= 1.10
	)


func _is_stripped_mirror_env(m_env: Environment) -> bool:
	if m_env == null:
		return false
	return (
		m_env.tonemap_mode == Environment.TONE_MAPPER_AGX
		and m_env.sky != null
		and (not m_env.glow_enabled)
		and (not m_env.fog_enabled)
		and (not m_env.adjustment_enabled)
		and _env_has_heavy_postfx_disabled(m_env)
	)


func _std_material_key_signature(mat: StandardMaterial3D) -> String:
	if mat == null:
		return ""
	var has_alb_t: int = 1 if (mat.albedo_texture != null) else 0
	var has_norm: int = 1 if mat.normal_enabled else 0
	var has_ao: int = 1 if mat.ao_enabled else 0
	var has_uv2: int = 1 if (mat.ao_enabled and mat.ao_on_uv2) else 0
	var has_cc: int = 1 if mat.clearcoat_enabled else 0
	var has_emis: int = 1 if mat.emission_enabled else 0
	var has_emis_t: int = 1 if (mat.emission_enabled and mat.emission_texture != null) else 0
	var eo_val: int = int(mat.emission_operator) if mat.emission_enabled else 0
	var has_vcol: int = 1 if mat.vertex_color_use_as_albedo else 0
	return "tr=%d|sh=%d|dd=%d|cm=%d|flt=%d|albT=%d|norm=%d|ao=%d|uv2=%d|cc=%d|emis=%d|emisT=%d|eo=%d|vcol=%d" % [
		int(mat.transparency),
		int(mat.shading_mode),
		int(mat.depth_draw_mode),
		int(mat.cull_mode),
		int(mat.texture_filter),
		has_alb_t,
		has_norm,
		has_ao,
		has_uv2,
		has_cc,
		has_emis,
		has_emis_t,
		eo_val,
		has_vcol,
	]


func _collect_std_material_signatures(node: Node, out_sigs: Dictionary) -> void:
	if node == null:
		return
	if node is MeshInstance3D:
		var mi: MeshInstance3D = node as MeshInstance3D
		if mi.material_override is StandardMaterial3D:
			var ov_mat: StandardMaterial3D = mi.material_override as StandardMaterial3D
			var ov_sig: String = _std_material_key_signature(ov_mat)
			if not out_sigs.has(ov_sig):
				out_sigs[ov_sig] = "%s[override:%s]" % [mi.name, ov_mat.resource_name]
		elif mi.mesh != null:
			for s_idx: int in range(mi.mesh.get_surface_count()):
				var act_mat: Material = mi.get_active_material(s_idx)
				if act_mat is StandardMaterial3D:
					var sm: StandardMaterial3D = act_mat as StandardMaterial3D
					var sig: String = _std_material_key_signature(sm)
					if not out_sigs.has(sig):
						out_sigs[sig] = "%s[s%d:%s]" % [mi.name, s_idx, sm.resource_name]
	elif node is MultiMeshInstance3D:
		var mmi: MultiMeshInstance3D = node as MultiMeshInstance3D
		if mmi.material_override is StandardMaterial3D:
			var mov_mat: StandardMaterial3D = mmi.material_override as StandardMaterial3D
			var mov_sig: String = _std_material_key_signature(mov_mat)
			if not out_sigs.has(mov_sig):
				out_sigs[mov_sig] = "%s[override:%s]" % [mmi.name, mov_mat.resource_name]
		elif mmi.multimesh != null and mmi.multimesh.mesh != null:
			var mm_mesh: Mesh = mmi.multimesh.mesh
			for s_idx: int in range(mm_mesh.get_surface_count()):
				var m_mat: Material = mm_mesh.surface_get_material(s_idx)
				if m_mat is StandardMaterial3D:
					var sm2: StandardMaterial3D = m_mat as StandardMaterial3D
					var sig2: String = _std_material_key_signature(sm2)
					if not out_sigs.has(sig2):
						out_sigs[sig2] = "%s[s%d:%s]" % [mmi.name, s_idx, sm2.resource_name]
	for child: Node in node.get_children():
		_collect_std_material_signatures(child, out_sigs)


func _initialize() -> void:
	call_deferred("_run_all")


func _run_all() -> void:
	print("=== BSVN WAVE 2 GRAPHICS, NEUTRAL INTERIOR & ANTI-ALIASING AUDIT ===")
	await process_frame
	var orphans_before: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))

	var ps: Node = root.get_node_or_null("ProfileState")
	var eb: Node = root.get_node_or_null("EventBus")
	var gc: Node = root.get_node_or_null("GameConstants")
	var gc_script: Script = gc.get_script() as Script if gc != null else null
	var gc_consts: Dictionary = gc_script.get_script_constant_map() if gc_script != null else {}
	var time_presets: Dictionary = gc_consts.get("TimePreset", {}) as Dictionary if gc_consts.get("TimePreset") is Dictionary else {}
	var time_day: int = int(time_presets.get("DAY", 0))
	var time_sunset: int = int(time_presets.get("SUNSET", 1))
	var time_night: int = int(time_presets.get("NIGHT", 2))
	var default_livery_path: String = str(gc_consts.get("DEFAULT_LIVERY_PATH", "res://assets/textures/liveries/vn_bluesky_45_default.png"))
	var template_livery_path: String = str(gc_consts.get("TEMPLATE_LIVERY_PATH", "res://assets/textures/liveries/vn_bluesky_45_template.png"))
	var save_file_path: String = str(gc_consts.get("SAVE_FILE_PATH", "user://bsvn_profile_save.json"))
	var had_save_file_before: bool = FileAccess.file_exists(save_file_path)
	gc_script = null

	var saved_profile: Dictionary = ps.call("to_dictionary") as Dictionary if (ps != null and ps.has_method("to_dictionary")) else {}
	if ps != null and ps.has_method("reset_to_defaults"):
		ps.call("reset_to_defaults")

	# =========================================================================
	# CHECK 1a: project.godot Renderer, Drivers, MSAA 2x, 256px Atlas & Shadows
	# =========================================================================
	var cfg: Dictionary = _parse_project_godot()
	var cfg_ver: String = str(cfg.get("application/config/version", ""))
	var cfg_rm: String = str(cfg.get("rendering/renderer/rendering_method", ""))
	var cfg_rm_mob: String = str(cfg.get("rendering/renderer/rendering_method.mobile", ""))
	var cfg_ios: String = str(cfg.get("rendering/rendering_device/driver.ios", ""))
	var cfg_and: String = str(cfg.get("rendering/rendering_device/driver.android", ""))
	var cfg_msaa: int = int(str(cfg.get("rendering/anti_aliasing/quality/msaa_3d", "-1")))
	var cfg_refl_sz: int = int(str(cfg.get("rendering/reflections/reflection_atlas/reflection_size", "-1")))
	var cfg_refl_cnt: int = int(str(cfg.get("rendering/reflections/reflection_atlas/reflection_count", "-1")))
	var cfg_dir_sh: int = int(str(cfg.get("rendering/lights_and_shadows/directional_shadow/size", "-1")))
	var cfg_dir_sh_mob: int = int(str(cfg.get("rendering/lights_and_shadows/directional_shadow/size.mobile", "-1")))
	var cfg_pos_sh: int = int(str(cfg.get("rendering/lights_and_shadows/positional_shadow/atlas_size", "-1")))
	var cfg_pos_sh_mob: int = int(str(cfg.get("rendering/lights_and_shadows/positional_shadow/atlas_size.mobile", "-1")))

	var c1a_ok: bool = (
		_is_semver_at_least(cfg_ver, 0, 1, 28)
		and cfg_rm == "mobile"
		and cfg_rm_mob == "mobile"
		and cfg_ios == "metal"
		and cfg_and == "vulkan"
		and cfg_msaa == 1
		and cfg_refl_sz == 256
		and cfg_refl_cnt == 4
		and cfg_dir_sh == 1024
		and cfg_dir_sh_mob == 1024
		and cfg_pos_sh == 0
		and cfg_pos_sh_mob == 0
	)
	_check(
		"Check 1a (AUDIT-V0113-P1-01): project.godot mobile renderer, iOS metal, Android vulkan, msaa_3d=1 (MSAA_2X), 256px/4 atlas, dir_shadow=1024, positional_shadow=0",
		c1a_ok,
		"ver=%s rm=%s/%s ios=%s and=%s msaa=%d refl=%d/%d dir_sh=%d/%d pos_sh=%d/%d" % [
			cfg_ver, cfg_rm, cfg_rm_mob, cfg_ios, cfg_and,
			cfg_msaa, cfg_refl_sz, cfg_refl_cnt, cfg_dir_sh, cfg_dir_sh_mob, cfg_pos_sh, cfg_pos_sh_mob
		]
	)

	# =========================================================================
	# Load & Instantiate Main.tscn
	# =========================================================================
	var main_ps: PackedScene = load("res://scenes/Main.tscn") as PackedScene
	_check("Setup: Main.tscn loads cleanly", main_ps != null)
	if main_ps == null:
		_finish_and_quit(ps, saved_profile, had_save_file_before, save_file_path, orphans_before)
		return

	var main_inst: Node = main_ps.instantiate()
	root.add_child(main_inst)
	for _f: int in range(4):
		await process_frame
	for _p: int in range(6):
		await physics_frame

	var env_l: Node = main_inst.get_node_or_null("WorldContainer/EnvironmentLighting")
	var world_streamer: Node = main_inst.get_node_or_null("WorldContainer/WorldStreamer")
	var bus_ctrl: Node = main_inst.get_node_or_null("WorldContainer/BusController")
	var phys: Node3D = bus_ctrl.call("get_physics") as Node3D if (bus_ctrl != null and bus_ctrl.has_method("get_physics")) else null
	var cam_rig: Node3D = bus_ctrl.call("get_camera_rig") as Node3D if (bus_ctrl != null and bus_ctrl.has_method("get_camera_rig")) else null
	var bus_visual: Node3D = bus_ctrl.call("get_bus_visual") as Node3D if (bus_ctrl != null and bus_ctrl.has_method("get_bus_visual")) else null
	var world_env: WorldEnvironment = env_l.get_node_or_null("WorldEnvironment") as WorldEnvironment if env_l != null else null
	var env: Environment = world_env.environment if world_env != null else null
	var sun: DirectionalLight3D = env_l.get_node_or_null("SunMoonLight") as DirectionalLight3D if env_l != null else null

	var setup_ok: bool = (
		env_l != null
		and world_streamer != null
		and bus_ctrl != null
		and phys != null
		and cam_rig != null
		and bus_visual != null
		and env != null
		and sun != null
	)
	_check(
		"Setup: Main.tscn lighting, world, physics, camera & bus visual subsystems active",
		setup_ok,
		"env_l=%s ws=%s bus=%s phys=%s cam=%s vis=%s env=%s sun=%s" % [
			str(env_l != null), str(world_streamer != null), str(bus_ctrl != null),
			str(phys != null), str(cam_rig != null), str(bus_visual != null),
			str(env != null), str(sun != null)
		]
	)
	if not setup_ok:
		env = null
		world_env = null
		sun = null
		env_l = null
		world_streamer = null
		bus_ctrl = null
		phys = null
		cam_rig = null
		bus_visual = null
		root.remove_child(main_inst)
		main_inst.queue_free()
		main_inst = null
		main_ps = null
		for _i: int in range(4):
			await process_frame
		_finish_and_quit(ps, saved_profile, had_save_file_before, save_file_path, orphans_before)
		return

	# Check 1b: Heavy post-FX strictly disabled & unified mobile boot defaults (medium, msaa_2x, dir_shadow=1024)
	var boot_q: String = str(env_l.call("get_graphics_quality")) if env_l.has_method("get_graphics_quality") else ""
	var boot_aa: String = str(env_l.call("get_anti_aliasing_mode")) if env_l.has_method("get_anti_aliasing_mode") else ""
	var boot_sh: int = int(env_l.call("get_active_shadow_atlas_size")) if env_l.has_method("get_active_shadow_atlas_size") else -1
	var boot_msaa_ok: bool = (root.msaa_3d == Viewport.MSAA_2X)
	var boot_ssaa_ok: bool = (root.screen_space_aa == Viewport.SCREEN_SPACE_AA_DISABLED)
	var boot_mobile_ok: bool = (boot_q == "medium" and boot_aa == "msaa_2x" and boot_sh == 1024)
	_check(
		"Check 1b: SSAO/SSIL/SDFGI/Volumetric Fog disabled & unified mobile boot (medium, msaa_2x, dir_shadow=1024, SCREEN_SPACE_AA_DISABLED)",
		_env_has_heavy_postfx_disabled(env) and boot_msaa_ok and boot_ssaa_ok and boot_mobile_ok,
		"ssao=%s ssil=%s sdfgi=%s volfog=%s q=%s aa=%s sh=%d root_msaa=%d(exp=%d) root_ssaa=%d(exp=%d)" % [
			str(env.ssao_enabled), str(env.ssil_enabled),
			str(env.sdfgi_enabled), str(env.volumetric_fog_enabled),
			boot_q, boot_aa, boot_sh,
			root.msaa_3d, Viewport.MSAA_2X, root.screen_space_aa, Viewport.SCREEN_SPACE_AA_DISABLED
		]
	)

	# =========================================================================
	# CHECK 2: EnvironmentLighting (AgX, Neutral Sky+Fill Ambient, Ground Bounce, Fog, Glow, SunMoonLight, AA Matrix)
	# =========================================================================
	if eb != null:
		eb.emit_signal("weather_changed", "dry_sunny", 0.0)
	env_l.call("apply_graphics_quality", "high")
	env_l.call("set_time_preset", time_day)
	await process_frame

	var day_amb_neutral_ok: bool = (
		env.ambient_light_color.r >= 0.80
		and absf(env.ambient_light_color.b - env.ambient_light_color.r) <= 0.12
	)
	var day_env_ok: bool = (
		env.tonemap_mode == Environment.TONE_MAPPER_AGX
		and env.ambient_light_source == Environment.AMBIENT_SOURCE_SKY
		and env.ambient_light_sky_contribution >= 0.42
		and env.ambient_light_sky_contribution <= 0.65
		and day_amb_neutral_ok
		and env.ambient_light_energy >= 0.22
		and env.ambient_light_energy <= 0.46
		and env.fog_enabled
		and env.fog_aerial_perspective >= 0.35
		and env.fog_aerial_perspective <= 0.65
		and env.adjustment_enabled
		and env.adjustment_contrast >= 1.02
		and env.adjustment_saturation >= 0.94
		and _env_glow_in_toe3_band(env)
		and _env_has_heavy_postfx_disabled(env)
	)
	_check(
		"Check 2a: DAY (high) AgX, Crisp Sky+Fill Ambient (sky_c [0.42..0.65], neutral-cool color, energy [0.22..0.46]), Fog AP [0.35..0.65], Look-Dev Adjustments, Screen Glow",
		day_env_ok,
		"tm=%d amb_src=%d sky_c=%.2f amb_col=(%.2f,%.2f,%.2f) amb_e=%.2f fog=%s ap=%.2f adj=%s c=%.2f s=%.2f glow=%s/%d i=%.2f b=%.3f thr=%.2f" % [
			env.tonemap_mode, env.ambient_light_source, env.ambient_light_sky_contribution,
			env.ambient_light_color.r, env.ambient_light_color.g, env.ambient_light_color.b,
			env.ambient_light_energy, str(env.fog_enabled), env.fog_aerial_perspective,
			str(env.adjustment_enabled), env.adjustment_contrast, env.adjustment_saturation,
			str(env.glow_enabled), env.glow_blend_mode, env.glow_intensity,
			env.glow_bloom, env.glow_hdr_threshold
		]
	)

	var sky_sm: ShaderMaterial = env.sky.sky_material as ShaderMaterial if (env.sky != null and env.sky.sky_material is ShaderMaterial) else null
	var sky_shader_valid: bool = (
		sky_sm != null
		and sky_sm.shader != null
		and sky_sm.shader.get_mode() == Shader.MODE_SKY
		and sky_sm.shader.resource_path.ends_with("vn_tropical_sky.gdshader")
	)
	var sky_ground_v: Variant = sky_sm.get_shader_parameter("cubemap_ground_color") if sky_sm != null else null
	var sky_ground_bound_ok: bool = false
	if sky_ground_v is Color:
		var gc_col: Color = sky_ground_v as Color
		sky_ground_bound_ok = (gc_col.r >= 0.05 and gc_col.r <= 0.45 and gc_col.g >= 0.05 and gc_col.g <= 0.45 and gc_col.b >= 0.05 and gc_col.b <= 0.45)
	elif sky_ground_v is Vector3:
		var gc_vec: Vector3 = sky_ground_v as Vector3
		sky_ground_bound_ok = (gc_vec.x >= 0.05 and gc_vec.x <= 0.45 and gc_vec.y >= 0.05 and gc_vec.y <= 0.45 and gc_vec.z >= 0.05 and gc_vec.z <= 0.45)
	var sky_blue_v: Variant = _get_shader_float_param(sky_sm, "cubemap_blue_balance")
	var sky_blue_bound_ok: bool = (sky_blue_v != null and float(sky_blue_v) >= 0.10 and float(sky_blue_v) <= 0.85)
	var sky_tex_ok: bool = (sky_sm != null and sky_sm.get_shader_parameter("sky_panorama") is Texture2D)
	var sky_cubemap_active: bool = (env.sky != null and env.sky.process_mode != Sky.PROCESS_MODE_INCREMENTAL)
	var sky_ground_bounce_ok: bool = (
		sky_shader_valid
		and _shader_has_uniform(sky_sm, "cubemap_ground_color")
		and _shader_has_uniform(sky_sm, "cubemap_blue_balance")
		and _shader_has_uniform(sky_sm, "cubemap_hdr_ceiling")
		and sky_ground_bound_ok
		and sky_blue_bound_ok
		and sky_tex_ok
		and sky_cubemap_active
	)
	_check(
		"Check 2a-Sky: vn_tropical_sky.gdshader compiles (MODE_SKY) and binds cubemap_ground_color, cubemap_blue_balance & panorama for ground-bounce cubemap pass",
		sky_ground_bounce_ok,
		"valid=%s u_ground=%s u_blue=%s u_hdr=%s ground_val=%s blue_val=%s tex=%s cm_active=%s" % [
			str(sky_shader_valid),
			str(_shader_has_uniform(sky_sm, "cubemap_ground_color")),
			str(_shader_has_uniform(sky_sm, "cubemap_blue_balance")),
			str(_shader_has_uniform(sky_sm, "cubemap_hdr_ceiling")),
			str(sky_ground_v),
			str(sky_blue_v),
			str(sky_tex_ok),
			str(sky_cubemap_active)
		]
	)
	sky_sm = null

	var sun_high_ok: bool = (
		sun.directional_shadow_mode == DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
		and sun.directional_shadow_max_distance >= 105.0
		and sun.directional_shadow_max_distance <= 125.0
		and sun.directional_shadow_blend_splits
		and sun.shadow_bias >= 0.025
		and sun.shadow_bias <= 0.05
		and sun.light_energy >= 1.90
		and sun.light_energy <= 2.35
		and sun.rotation_degrees.x >= -45.0
		and sun.rotation_degrees.x <= -35.0
	)
	_check(
		"Check 2b: SunMoonLight DAY PSSM 2 Splits, max_dist [105..125], blend_splits, bias [0.025..0.05], energy [1.90..2.35], pitch [-45..-35]",
		sun_high_ok,
		"mode=%d max_d=%.1f blend=%s bias=%.3f energy=%.2f pitch=%.1f" % [
			sun.directional_shadow_mode, sun.directional_shadow_max_distance,
			str(sun.directional_shadow_blend_splits), sun.shadow_bias,
			sun.light_energy, sun.rotation_degrees.x
		]
	)

	# SUNSET (dry, high)
	env_l.call("set_time_preset", time_sunset)
	await process_frame
	var sunset_ok: bool = (
		env.tonemap_mode == Environment.TONE_MAPPER_AGX
		and env.ambient_light_source == Environment.AMBIENT_SOURCE_SKY
		and env.ambient_light_sky_contribution >= 0.42
		and env.ambient_light_sky_contribution <= 0.65
		and env.fog_enabled
		and env.fog_aerial_perspective >= 0.40
		and env.fog_aerial_perspective <= 0.65
		and env.adjustment_enabled
		and env.adjustment_contrast >= 1.05
		and env.adjustment_saturation >= 1.05
		and _env_glow_in_toe3_band(env)
		and _env_has_heavy_postfx_disabled(env)
	)
	_check(
		"Check 2c: SUNSET AgX, Sky Ambient (sky_c [0.42..0.65]), Fog AP [0.40..0.65], Adjustments>=1.05, Screen Glow",
		sunset_ok,
		"tm=%d amb_src=%d sky_c=%.2f fog=%s ap=%.2f adj=%s c=%.2f s=%.2f glow=%s/%d i=%.2f b=%.3f thr=%.2f" % [
			env.tonemap_mode, env.ambient_light_source, env.ambient_light_sky_contribution,
			str(env.fog_enabled), env.fog_aerial_perspective, str(env.adjustment_enabled),
			env.adjustment_contrast, env.adjustment_saturation, str(env.glow_enabled),
			env.glow_blend_mode, env.glow_intensity, env.glow_bloom, env.glow_hdr_threshold
		]
	)

	# NIGHT (dry, high)
	env_l.call("set_time_preset", time_night)
	await process_frame
	var night_ok: bool = (
		env.tonemap_mode == Environment.TONE_MAPPER_AGX
		and env.ambient_light_source == Environment.AMBIENT_SOURCE_SKY
		and env.ambient_light_sky_contribution >= 0.60
		and env.ambient_light_sky_contribution <= 0.80
		and env.fog_enabled
		and env.adjustment_enabled
		and env.adjustment_contrast >= 1.02
		and env.adjustment_saturation >= 1.00
		and _env_glow_in_toe3_band(env)
		and _env_has_heavy_postfx_disabled(env)
	)
	_check(
		"Check 2d: NIGHT AgX, Sky Ambient (sky_c [0.60..0.80]), Fog, Adjustments, Screen Glow",
		night_ok,
		"tm=%d amb_src=%d sky_c=%.2f fog=%s ap=%.2f adj=%s c=%.2f s=%.2f glow=%s/%d i=%.2f b=%.3f thr=%.2f" % [
			env.tonemap_mode, env.ambient_light_source, env.ambient_light_sky_contribution,
			str(env.fog_enabled), env.fog_aerial_perspective, str(env.adjustment_enabled),
			env.adjustment_contrast, env.adjustment_saturation, str(env.glow_enabled),
			env.glow_blend_mode, env.glow_intensity, env.glow_bloom, env.glow_hdr_threshold
		]
	)

	# Glow & SunMoonLight quality tier parity (v0.2.5 Smart Glow):
	# medium = OFF by day / ON at night (+ PSSM 2 Splits by day), low = OFF always, high = ON always
	env_l.call("set_time_preset", time_day)
	env_l.call("apply_graphics_quality", "medium")
	await process_frame
	var med_day_glow_off: bool = (not env.glow_enabled)
	var med_sun_ok: bool = (
		sun.directional_shadow_mode == DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
		and sun.directional_shadow_max_distance >= 80.0
		and sun.directional_shadow_max_distance <= 125.0
	)
	env_l.call("set_time_preset", time_night)
	await process_frame
	var med_night_glow_on: bool = _env_glow_in_toe3_band(env)
	env_l.call("set_time_preset", time_day)
	env_l.call("apply_graphics_quality", "low")
	await process_frame
	var low_glow_off: bool = (not env.glow_enabled)

	env_l.call("apply_graphics_quality", "high")
	await process_frame
	var high_glow_ok: bool = _env_glow_in_toe3_band(env)

	_check(
		"Check 2e: Quality tier Smart Glow parity (med=OFF day/ON night, high=ON, low=OFF) & medium SunMoonLight PSSM 2 Splits",
		med_day_glow_off and med_night_glow_on and med_sun_ok and low_glow_off and high_glow_ok,
		"med_day_off=%s med_night_on=%s med_sun=%s low_glow_off=%s high_glow=%s" % [
			str(med_day_glow_off), str(med_night_glow_on), str(med_sun_ok), str(low_glow_off), str(high_glow_ok)
		]
	)

	# wet_after_rain lighting state
	if eb != null:
		eb.emit_signal("weather_changed", "wet_after_rain", 0.85)
	await process_frame
	var wet_active: bool = bool(env_l.call("is_wet_weather_active")) if env_l.has_method("is_wet_weather_active") else false
	var wet_env_ok: bool = (
		wet_active
		and env.tonemap_mode == Environment.TONE_MAPPER_AGX
		and env.ambient_light_source == Environment.AMBIENT_SOURCE_SKY
		and env.ambient_light_sky_contribution >= 0.42
		and env.ambient_light_sky_contribution <= 0.65
		and env.fog_enabled
		and env.fog_aerial_perspective >= 0.35
		and env.fog_aerial_perspective <= 0.65
		and env.adjustment_enabled
		and env.adjustment_contrast >= 1.02
		and env.adjustment_saturation >= 0.88
		and _env_glow_in_toe3_band(env)
		and _env_has_heavy_postfx_disabled(env)
	)
	_check(
		"Check 2f: wet_after_rain preserves AgX, Balanced Sky Ambient [0.42..0.65], Fog AP [0.35..0.65], Adjustments & Screen Glow",
		wet_env_ok,
		"wet=%s tm=%d sky_c=%.2f fog=%s ap=%.2f c=%.2f s=%.2f glow=%s" % [
			str(wet_active), env.tonemap_mode, env.ambient_light_sky_contribution,
			str(env.fog_enabled), env.fog_aerial_perspective, env.adjustment_contrast,
			env.adjustment_saturation, str(env.glow_enabled)
		]
	)
	if eb != null:
		eb.emit_signal("weather_changed", "dry_sunny", 0.0)
	env_l.call("set_time_preset", time_day)
	await process_frame

	# Check 2g: 4-Mode Anti-Aliasing Matrix, ProfileState Persistence/Migration & SettingsModal Tab 2 Integration
	var aa_matrix_ok: bool = true
	var aa_matrix_diag: Array[String] = []
	var aa_cases: Array[Dictionary] = [
		{"mode": "off", "msaa": Viewport.MSAA_DISABLED, "ssaa": Viewport.SCREEN_SPACE_AA_DISABLED},
		{"mode": "fxaa", "msaa": Viewport.MSAA_DISABLED, "ssaa": Viewport.SCREEN_SPACE_AA_FXAA},
		{"mode": "msaa_2x", "msaa": Viewport.MSAA_2X, "ssaa": Viewport.SCREEN_SPACE_AA_DISABLED},
		{"mode": "msaa_2x_fxaa", "msaa": Viewport.MSAA_2X, "ssaa": Viewport.SCREEN_SPACE_AA_FXAA},
	]
	if env_l.has_method("apply_anti_aliasing_mode"):
		for ac: Dictionary in aa_cases:
			var m_str: String = str(ac["mode"])
			var exp_m: int = int(ac["msaa"])
			var exp_s: int = int(ac["ssaa"])
			env_l.call("apply_anti_aliasing_mode", m_str)
			await process_frame
			var got_m: int = root.msaa_3d
			var got_s: int = root.screen_space_aa
			var got_mode: String = str(env_l.call("get_anti_aliasing_mode")) if env_l.has_method("get_anti_aliasing_mode") else ""
			var ok_case: bool = (got_m == exp_m and got_s == exp_s and got_mode == m_str)
			if not ok_case:
				aa_matrix_ok = false
				aa_matrix_diag.append("%s(msaa=%d/%d ssaa=%d/%d mode=%s)" % [m_str, got_m, exp_m, got_s, exp_s, got_mode])
	else:
		aa_matrix_ok = false
		aa_matrix_diag.append("missing apply_anti_aliasing_mode")

	var ps_aa_ok: bool = false
	var ps_aa_diag: String = "no ProfileState"
	if ps != null and ps.has_method("get_recommended_aa_for_quality") and ps.has_method("sanitize_anti_aliasing_mode"):
		var rec_low: String = str(ps.call("get_recommended_aa_for_quality", "low"))
		var rec_med: String = str(ps.call("get_recommended_aa_for_quality", "medium"))
		var rec_high: String = str(ps.call("get_recommended_aa_for_quality", "high"))
		var san_valid: String = str(ps.call("sanitize_anti_aliasing_mode", "fxaa", "high"))
		var san_invalid: String = str(ps.call("sanitize_anti_aliasing_mode", "invalid_aa", "medium"))

		ps.set("graphics_quality", "medium")
		ps.set("anti_aliasing_mode", "fxaa")
		var rt_dict: Dictionary = ps.call("to_dictionary") as Dictionary
		var rt_has_key: bool = (str(rt_dict.get("anti_aliasing_mode", "")) == "fxaa")
		ps.call("reset_to_defaults")
		ps.call("apply_from_dictionary", rt_dict)
		var rt_restored_ok: bool = (str(ps.get("graphics_quality")) == "medium" and str(ps.get("anti_aliasing_mode")) == "fxaa")

		# Legacy save migration without "anti_aliasing_mode" inherits quality recommendation
		ps.call("apply_from_dictionary", {"save_version": 2, "graphics_quality": "low"})
		var leg_low: String = str(ps.get("anti_aliasing_mode"))
		ps.call("apply_from_dictionary", {"save_version": 2, "graphics_quality": "medium"})
		var leg_med: String = str(ps.get("anti_aliasing_mode"))
		ps.call("apply_from_dictionary", {"save_version": 2, "graphics_quality": "high"})
		var leg_high: String = str(ps.get("anti_aliasing_mode"))

		ps_aa_ok = (
			rec_low == "off"
			and rec_med == "msaa_2x"
			and rec_high == "msaa_2x_fxaa"
			and san_valid == "fxaa"
			and san_invalid == "msaa_2x"
			and rt_has_key
			and rt_restored_ok
			and leg_low == "off"
			and leg_med == "msaa_2x"
			and leg_high == "msaa_2x_fxaa"
		)
		ps_aa_diag = "rec=%s/%s/%s san=%s/%s rt=%s/%s leg=%s/%s/%s" % [
			rec_low, rec_med, rec_high, san_valid, san_invalid,
			str(rt_has_key), str(rt_restored_ok), leg_low, leg_med, leg_high
		]
		ps.call("reset_to_defaults")

	# SettingsModal Tab 2 AA Row & Live Update Verification
	var modal_aa_ok: bool = false
	var modal_aa_diag: String = "no SettingsModal"
	var settings_modal: Control = main_inst.get_node_or_null("UILayer/SettingsModal") as Control
	if settings_modal != null and ps != null:
		_settings_changed_count = 0
		if eb != null and not eb.is_connected("settings_changed", _on_settings_changed_audit):
			eb.connect("settings_changed", _on_settings_changed_audit)

		settings_modal.call("open_modal")
		settings_modal.call("select_tab", 1)
		await process_frame

		var q_btns_var: Variant = settings_modal.get("_quality_btns")
		var aa_btns_var: Variant = settings_modal.get("_aa_btns")
		var q_arr: Array = q_btns_var as Array if q_btns_var is Array else []
		var aa_arr: Array = aa_btns_var as Array if aa_btns_var is Array else []
		if q_arr.size() == 3 and aa_arr.size() == 4:
			var sig_before: int = _settings_changed_count
			# 1. Select Quality "low" -> recommends AA "off"
			(q_arr[0] as Button).pressed.emit()
			await process_frame
			var step1_ok: bool = (
				str(ps.get("graphics_quality")) == "low"
				and str(ps.get("anti_aliasing_mode")) == "off"
				and root.msaa_3d == Viewport.MSAA_DISABLED
				and root.screen_space_aa == Viewport.SCREEN_SPACE_AA_DISABLED
			)
			# 2. Select Quality "medium" -> recommends AA "msaa_2x"
			(q_arr[1] as Button).pressed.emit()
			await process_frame
			var step2_ok: bool = (
				str(ps.get("graphics_quality")) == "medium"
				and str(ps.get("anti_aliasing_mode")) == "msaa_2x"
				and root.msaa_3d == Viewport.MSAA_2X
				and root.screen_space_aa == Viewport.SCREEN_SPACE_AA_DISABLED
			)
			# 3. Override AA manually to "fxaa" -> keeps Quality "medium" intact & updates live Viewport
			(aa_arr[1] as Button).pressed.emit()
			await process_frame
			var step3_ok: bool = (
				str(ps.get("graphics_quality")) == "medium"
				and str(ps.get("anti_aliasing_mode")) == "fxaa"
				and root.msaa_3d == Viewport.MSAA_DISABLED
				and root.screen_space_aa == Viewport.SCREEN_SPACE_AA_FXAA
			)
			# 4. Select Quality "high" -> recommends AA "msaa_2x_fxaa"
			(q_arr[2] as Button).pressed.emit()
			await process_frame
			var step4_ok: bool = (
				str(ps.get("graphics_quality")) == "high"
				and str(ps.get("anti_aliasing_mode")) == "msaa_2x_fxaa"
				and root.msaa_3d == Viewport.MSAA_2X
				and root.screen_space_aa == Viewport.SCREEN_SPACE_AA_FXAA
				and _settings_changed_count >= sig_before + 4
			)
			modal_aa_ok = step1_ok and step2_ok and step3_ok and step4_ok
			modal_aa_diag = "btns=%d/%d steps=%s/%s/%s/%s signals=%d" % [
				q_arr.size(), aa_arr.size(), str(step1_ok), str(step2_ok),
				str(step3_ok), str(step4_ok), _settings_changed_count - sig_before
			]
		else:
			modal_aa_diag = "unexpected button counts q=%d aa=%d" % [q_arr.size(), aa_arr.size()]

		q_arr = []
		aa_arr = []
		q_btns_var = null
		aa_btns_var = null
		settings_modal.call("close_modal")
		await process_frame
		if eb != null and eb.is_connected("settings_changed", _on_settings_changed_audit):
			eb.disconnect("settings_changed", _on_settings_changed_audit)
	settings_modal = null

	_check(
		"Check 2g (v0.1.14 AA): 4-mode AA live Viewport matrix, ProfileState defaults/roundtrip/legacy migration & SettingsModal Tab 2 AA override",
		aa_matrix_ok and ps_aa_ok and modal_aa_ok,
		"matrix=%s(%s) profile=%s(%s) modal=%s(%s)" % [
			str(aa_matrix_ok), ";".join(aa_matrix_diag),
			str(ps_aa_ok), ps_aa_diag,
			str(modal_aa_ok), modal_aa_diag
		]
	)
	env_l.call("apply_graphics_quality", "high")
	if env_l.has_method("apply_anti_aliasing_mode"):
		env_l.call("apply_anti_aliasing_mode", "msaa_2x_fxaa")
	env_l.call("set_time_preset", time_day)
	await process_frame

	# =========================================================================
	# CHECK 3: Bus PBR Materials, Shadow Casting, Emissive LCD & 0 Mismatches
	# =========================================================================
	var liv_mat: StandardMaterial3D = bus_ctrl.call("get_shared_livery_material") as StandardMaterial3D if bus_ctrl.has_method("get_shared_livery_material") else null
	if liv_mat == null:
		liv_mat = _find_active_std_material(bus_visual, "livery_body")

	var orig_alb: Texture2D = liv_mat.albedo_texture if liv_mat != null else null
	var orig_ao: Texture2D = liv_mat.ao_texture if liv_mat != null else null
	var orig_nrm: Texture2D = liv_mat.normal_texture if liv_mat != null else null

	var liv_pbr_ok: bool = (
		liv_mat != null
		and liv_mat.metallic >= 0.15 and liv_mat.metallic <= 0.22
		and liv_mat.roughness >= 0.18 and liv_mat.roughness <= 0.26
		and liv_mat.clearcoat_enabled
		and liv_mat.clearcoat >= 0.95
		and liv_mat.clearcoat_roughness <= 0.08
		and orig_alb != null
		and orig_ao != null
		and orig_nrm != null
	)

	var swap_tpl_ok: bool = bool(bus_ctrl.call("apply_custom_livery", template_livery_path))
	var tpl_preserves_ok: bool = (
		liv_mat != null
		and liv_mat.albedo_texture != null
		and liv_mat.albedo_texture != orig_alb
		and liv_mat.ao_texture == orig_ao
		and liv_mat.normal_texture == orig_nrm
		and liv_mat.clearcoat_enabled
		and liv_mat.clearcoat >= 0.95
	)
	var swap_def_ok: bool = bool(bus_ctrl.call("apply_custom_livery", default_livery_path))
	var def_preserves_ok: bool = (
		liv_mat != null
		and liv_mat.albedo_texture != null
		and liv_mat.ao_texture == orig_ao
		and liv_mat.normal_texture == orig_nrm
	)
	_check(
		"Check 3a: livery_body PBR (metal [0.15..0.22], rough [0.18..0.26], clearcoat>=0.95, cc_rough<=0.08) & swap preserves albedo/AO/normal",
		liv_pbr_ok and swap_tpl_ok and tpl_preserves_ok and swap_def_ok and def_preserves_ok,
		"mat=%s m=%.2f r=%.2f cc=%s/%.2f ccr=%.2f tex=%s/%s/%s swap=%s/%s/%s/%s" % [
			str(liv_mat != null),
			liv_mat.metallic if liv_mat != null else -1.0,
			liv_mat.roughness if liv_mat != null else -1.0,
			str(liv_mat.clearcoat_enabled) if liv_mat != null else "null",
			liv_mat.clearcoat if liv_mat != null else -1.0,
			liv_mat.clearcoat_roughness if liv_mat != null else -1.0,
			str(orig_alb != null), str(orig_ao != null), str(orig_nrm != null),
			str(swap_tpl_ok), str(tpl_preserves_ok), str(swap_def_ok), str(def_preserves_ok)
		]
	)
	liv_mat = null
	orig_alb = null
	orig_ao = null
	orig_nrm = null

	var ws_glass: StandardMaterial3D = _find_active_std_material(bus_visual, "mat_glass_windshield")
	var ws_glass_ok: bool = (
		ws_glass != null
		and ws_glass.transparency == BaseMaterial3D.TRANSPARENCY_ALPHA
		and ws_glass.albedo_color.a >= 0.12 and ws_glass.albedo_color.a <= 0.16
		and absf(ws_glass.albedo_color.b - ws_glass.albedo_color.r) <= 0.04
		and ws_glass.roughness <= 0.06
		and ws_glass.metallic_specular >= 0.80
		and ws_glass.clearcoat_enabled
		and ws_glass.clearcoat >= 0.75
	)
	_check(
		"Check 3b: mat_glass_windshield neutral clear smoke (ALPHA, a [0.12..0.16], |B-R|<=0.04, rough<=0.06, spec>=0.80, clearcoat>=0.75)",
		ws_glass_ok,
		"found=%s tr=%d col=(%.3f,%.3f,%.3f,%.3f) r=%.2f spec=%.2f cc=%s/%.2f" % [
			str(ws_glass != null),
			ws_glass.transparency if ws_glass != null else -1,
			ws_glass.albedo_color.r if ws_glass != null else -1.0,
			ws_glass.albedo_color.g if ws_glass != null else -1.0,
			ws_glass.albedo_color.b if ws_glass != null else -1.0,
			ws_glass.albedo_color.a if ws_glass != null else -1.0,
			ws_glass.roughness if ws_glass != null else -1.0,
			ws_glass.metallic_specular if ws_glass != null else -1.0,
			str(ws_glass.clearcoat_enabled) if ws_glass != null else "null",
			ws_glass.clearcoat if ws_glass != null else -1.0
		]
	)
	ws_glass = null

	var tint_glass: StandardMaterial3D = _find_active_std_material(bus_visual, "mat_glass_tinted")
	var tint_glass_ok: bool = (
		tint_glass != null
		and tint_glass.transparency == BaseMaterial3D.TRANSPARENCY_ALPHA
		and tint_glass.albedo_color.a >= 0.20 and tint_glass.albedo_color.a <= 0.40
		and tint_glass.roughness <= 0.06
		and tint_glass.metallic_specular >= 0.80
		and tint_glass.clearcoat_enabled
		and tint_glass.clearcoat >= 0.75
	)
	_check(
		"Check 3c: mat_glass_tinted (ALPHA, a [0.20..0.40], rough<=0.06, spec>=0.80, clearcoat>=0.75)",
		tint_glass_ok,
		"found=%s tr=%d a=%.2f r=%.2f spec=%.2f cc=%s/%.2f" % [
			str(tint_glass != null),
			tint_glass.transparency if tint_glass != null else -1,
			tint_glass.albedo_color.a if tint_glass != null else -1.0,
			tint_glass.roughness if tint_glass != null else -1.0,
			tint_glass.metallic_specular if tint_glass != null else -1.0,
			str(tint_glass.clearcoat_enabled) if tint_glass != null else "null",
			tint_glass.clearcoat if tint_glass != null else -1.0
		]
	)
	tint_glass = null

	var dash_vinyl: StandardMaterial3D = _find_active_std_material(bus_visual, "mat_dash_vinyl")
	var dash_vinyl_ok: bool = (
		dash_vinyl != null
		and dash_vinyl.normal_enabled
		and dash_vinyl.normal_texture != null
		and dash_vinyl.normal_scale >= 0.35 and dash_vinyl.normal_scale <= 0.52
		and dash_vinyl.roughness >= 0.68 and dash_vinyl.roughness <= 0.78
		and is_equal_approx(dash_vinyl.metallic, 0.0)
		and absf(dash_vinyl.albedo_color.b - dash_vinyl.albedo_color.r) <= 0.02
		and dash_vinyl.metallic_specular <= 0.30
	)
	_check(
		"Check 3d: mat_dash_vinyl neutral charcoal (normal ON, scale [0.35..0.52], rough [0.68..0.78], metal==0.0, |B-R|<=0.02, spec<=0.30)",
		dash_vinyl_ok,
		"found=%s nrm=%s/%s nscale=%.2f r=%.2f m=%.2f spec=%.2f col=(%.3f,%.3f,%.3f)" % [
			str(dash_vinyl != null),
			str(dash_vinyl.normal_enabled) if dash_vinyl != null else "null",
			str(dash_vinyl.normal_texture != null) if dash_vinyl != null else "null",
			dash_vinyl.normal_scale if dash_vinyl != null else -1.0,
			dash_vinyl.roughness if dash_vinyl != null else -1.0,
			dash_vinyl.metallic if dash_vinyl != null else -1.0,
			dash_vinyl.metallic_specular if dash_vinyl != null else -1.0,
			dash_vinyl.albedo_color.r if dash_vinyl != null else -1.0,
			dash_vinyl.albedo_color.g if dash_vinyl != null else -1.0,
			dash_vinyl.albedo_color.b if dash_vinyl != null else -1.0
		]
	)
	dash_vinyl = null

	var trim_black: StandardMaterial3D = _find_active_std_material(bus_visual, "mat_trim_black")
	var trim_black_ok: bool = (
		trim_black != null
		and trim_black.normal_enabled
		and trim_black.normal_texture != null
		and trim_black.normal_scale >= 0.35 and trim_black.normal_scale <= 0.52
		and trim_black.roughness >= 0.68 and trim_black.roughness <= 0.78
		and is_equal_approx(trim_black.metallic, 0.0)
		and absf(trim_black.albedo_color.b - trim_black.albedo_color.r) <= 0.02
		and trim_black.metallic_specular <= 0.30
	)
	_check(
		"Check 3e: mat_trim_black neutral charcoal (normal ON, scale [0.35..0.52], rough [0.68..0.78], metal==0.0, |B-R|<=0.02, spec<=0.30)",
		trim_black_ok,
		"found=%s nrm=%s/%s nscale=%.2f r=%.2f m=%.2f spec=%.2f col=(%.3f,%.3f,%.3f)" % [
			str(trim_black != null),
			str(trim_black.normal_enabled) if trim_black != null else "null",
			str(trim_black.normal_texture != null) if trim_black != null else "null",
			trim_black.normal_scale if trim_black != null else -1.0,
			trim_black.roughness if trim_black != null else -1.0,
			trim_black.metallic if trim_black != null else -1.0,
			trim_black.metallic_specular if trim_black != null else -1.0,
			trim_black.albedo_color.r if trim_black != null else -1.0,
			trim_black.albedo_color.g if trim_black != null else -1.0,
			trim_black.albedo_color.b if trim_black != null else -1.0
		]
	)
	trim_black = null

	var sw_node: Node = bus_visual.find_child("SteeringWheel", true, false)
	var sw_shadow_ok: bool = false
	var sw_shadow_val: int = -1
	if sw_node is GeometryInstance3D:
		sw_shadow_val = (sw_node as GeometryInstance3D).cast_shadow
		sw_shadow_ok = (sw_shadow_val == GeometryInstance3D.SHADOW_CASTING_SETTING_ON)
	elif sw_node != null:
		for c_node: Node in sw_node.get_children():
			if c_node is GeometryInstance3D:
				sw_shadow_val = (c_node as GeometryInstance3D).cast_shadow
				if sw_shadow_val == GeometryInstance3D.SHADOW_CASTING_SETTING_ON:
					sw_shadow_ok = true
					break
	sw_node = null

	var lcd_mesh: MeshInstance3D = bus_visual.find_child("Dash_LCD_Surface", true, false) as MeshInstance3D
	var lcd_mat: StandardMaterial3D = null
	if lcd_mesh != null and lcd_mesh.mesh != null and lcd_mesh.mesh.get_surface_count() > 0:
		var lcd_s_idx: int = 0
		for s_idx: int in range(lcd_mesh.mesh.get_surface_count()):
			var base_m: Material = lcd_mesh.mesh.surface_get_material(s_idx)
			if base_m != null and base_m.resource_name.strip_edges() == "mat_lens_clear":
				lcd_s_idx = s_idx
				break
		lcd_mat = lcd_mesh.get_active_material(lcd_s_idx) as StandardMaterial3D
	var lcd_ok: bool = (
		lcd_mat != null
		and lcd_mat.emission_enabled
		and lcd_mat.emission_energy_multiplier >= 1.10
		and lcd_mat.emission_texture != null
	)
	var attr_mismatches: int = int(bus_ctrl.call("count_material_attribute_mismatches"))
	_check(
		"Check 3f: SteeringWheel cast_shadow ON, Dash_LCD_Surface emissive>=1.10 & 0 material attribute mismatches",
		sw_shadow_ok and lcd_ok and attr_mismatches == 0,
		"sw_shadow=%d lcd_mat=%s emis=%s e=%.2f etex=%s mismatches=%d" % [
			sw_shadow_val, str(lcd_mat != null),
			str(lcd_mat.emission_enabled) if lcd_mat != null else "null",
			lcd_mat.emission_energy_multiplier if lcd_mat != null else -1.0,
			str(lcd_mat.emission_texture != null) if lcd_mat != null else "null",
			attr_mismatches
		]
	)
	lcd_mat = null
	lcd_mesh = null

	# =========================================================================
	# CHECK 4: Bus Child ReflectionProbe & ContactShadowAO
	# =========================================================================
	var bus_probe: ReflectionProbe = bus_ctrl.call("get_reflection_probe") as ReflectionProbe if bus_ctrl.has_method("get_reflection_probe") else null
	var env_probe: ReflectionProbe = env_l.call("get_reflection_probe") as ReflectionProbe if env_l.has_method("get_reflection_probe") else null
	var total_probes: int = _count_reflection_probes(main_inst)
	var probe_ok: bool = (
		bus_probe != null
		and bus_probe.get_parent() == phys
		and bus_probe.update_mode == ReflectionProbe.UPDATE_ONCE
		and (not bus_probe.enable_shadows)
		and bus_probe.ambient_mode == ReflectionProbe.AMBIENT_DISABLED
		and bus_probe.origin_offset.y >= 4.0
		and env_probe == bus_probe
		and total_probes == 1
	)
	_check(
		"Check 4a: Sole Bus Child ReflectionProbe (under VehiclePhysics, UPDATE_ONCE, shadows OFF, AMBIENT_DISABLED, offset.y>=4.0, shared with EnvironmentLighting)",
		probe_ok,
		"bus_p=%s parent_phys=%s upd=%d sh=%s amb=%d off_y=%.2f same=%s total=%d" % [
			str(bus_probe != null),
			str(bus_probe.get_parent() == phys) if bus_probe != null else "false",
			bus_probe.update_mode if bus_probe != null else -1,
			str(bus_probe.enable_shadows) if bus_probe != null else "null",
			bus_probe.ambient_mode if bus_probe != null else -1,
			bus_probe.origin_offset.y if bus_probe != null else -1.0,
			str(env_probe == bus_probe),
			total_probes
		]
	)
	bus_probe = null
	env_probe = null

	var contact_ao: MeshInstance3D = phys.find_child("ContactShadowAO", true, false) as MeshInstance3D
	var ao_mat: StandardMaterial3D = null
	if contact_ao != null:
		ao_mat = contact_ao.material_override as StandardMaterial3D
		if ao_mat == null and contact_ao.mesh != null and contact_ao.mesh.get_surface_count() > 0:
			ao_mat = contact_ao.get_active_material(0) as StandardMaterial3D
	var ao_ok: bool = (
		contact_ao != null
		and contact_ao.position.y >= 0.025 and contact_ao.position.y <= 0.035
		and contact_ao.cast_shadow == GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		and ao_mat != null
		and ao_mat.shading_mode == BaseMaterial3D.SHADING_MODE_UNSHADED
		and ao_mat.transparency == BaseMaterial3D.TRANSPARENCY_ALPHA
		and ao_mat.depth_draw_mode == BaseMaterial3D.DEPTH_DRAW_DISABLED
	)
	_check(
		"Check 4b: ContactShadowAO (y [0.025..0.035], UNSHADED, TRANSPARENCY_ALPHA, DEPTH_DRAW_DISABLED, cast_shadow OFF)",
		ao_ok,
		"found=%s y=%.4f sh=%d mat=%s sm=%d tr=%d dd=%d" % [
			str(contact_ao != null),
			contact_ao.position.y if contact_ao != null else -1.0,
			contact_ao.cast_shadow if contact_ao != null else -1,
			str(ao_mat != null),
			ao_mat.shading_mode if ao_mat != null else -1,
			ao_mat.transparency if ao_mat != null else -1,
			ao_mat.depth_draw_mode if ao_mat != null else -1
		]
	)
	ao_mat = null
	contact_ao = null

	# =========================================================================
	# CHECK 5: Mirror SubViewport Optimization
	# =========================================================================
	var vp_l: SubViewport = cam_rig.get_node_or_null("MirrorViewport_L") as SubViewport
	var vp_r: SubViewport = cam_rig.get_node_or_null("MirrorViewport_R") as SubViewport
	var cam_l: Camera3D = vp_l.get_node_or_null("MirrorCam_L") as Camera3D if vp_l != null else null
	var cam_r: Camera3D = vp_r.get_node_or_null("MirrorCam_R") as Camera3D if vp_r != null else null
	var m_env_l: Environment = cam_l.environment if cam_l != null else null
	var m_env_r: Environment = cam_r.environment if cam_r != null else null
	var shared_m_env: Environment = env_l.call("get_mirror_environment") as Environment if env_l.has_method("get_mirror_environment") else null
	var env_match_ok: bool = (shared_m_env != null and m_env_l == shared_m_env and m_env_r == shared_m_env)
	var mirror_amb_sync_ok: bool = (
		shared_m_env != null
		and shared_m_env.ambient_light_color.is_equal_approx(env.ambient_light_color)
		and is_equal_approx(shared_m_env.ambient_light_sky_contribution, env.ambient_light_sky_contribution)
	)

	var mirror_env_ok: bool = (
		_is_stripped_mirror_env(m_env_l)
		and _is_stripped_mirror_env(m_env_r)
		and env_match_ok
		and mirror_amb_sync_ok
	)
	var valid_sizes: Array[Vector2i] = [Vector2i(160, 320), Vector2i(192, 384), Vector2i(256, 384)]
	var adaptive_ok: bool = (
		vp_l != null
		and vp_r != null
		and vp_l.positional_shadow_atlas_size == 0
		and vp_r.positional_shadow_atlas_size == 0
		and vp_l.msaa_3d == Viewport.MSAA_DISABLED
		and vp_r.msaa_3d == Viewport.MSAA_DISABLED
		and vp_l.size == vp_r.size
		and valid_sizes.has(vp_l.size)
	)
	if adaptive_ok and cam_rig.has_method("get_mirror_viewport_size"):
		var reported_sz: Vector2i = cam_rig.call("get_mirror_viewport_size") as Vector2i
		adaptive_ok = (vp_l.size == reported_sz)

	_check(
		"Check 5: Mirror SubViewports stripped AgX Environment synced with ambient color/sky_c (no glow/fog/adj/post-FX), pos_shadow=0, MSAA OFF, adaptive 160x320/192x384/256x384",
		mirror_env_ok and adaptive_ok,
		"env_l=%s env_r=%s shared=%s amb_sync=%s vp_l=%s(pos=%d msaa=%d) vp_r=%s(pos=%d msaa=%d)" % [
			str(_is_stripped_mirror_env(m_env_l)),
			str(_is_stripped_mirror_env(m_env_r)),
			str(env_match_ok),
			str(mirror_amb_sync_ok),
			str(vp_l.size) if vp_l != null else "null",
			vp_l.positional_shadow_atlas_size if vp_l != null else -1,
			vp_l.msaa_3d if vp_l != null else -1,
			str(vp_r.size) if vp_r != null else "null",
			vp_r.positional_shadow_atlas_size if vp_r != null else -1,
			vp_r.msaa_3d if vp_r != null else -1
		]
	)
	m_env_l = null
	m_env_r = null
	shared_m_env = null
	cam_l = null
	cam_r = null
	vp_l = null
	vp_r = null

	# =========================================================================
	# CHECK 6a: Road / Yard / Terrain Anti-Tiling & Calibrated Shader Uniforms
	# =========================================================================
	var world_mats: Dictionary = {}
	_collect_world_shader_materials(world_streamer, world_mats)
	var sm_asphalt: ShaderMaterial = world_mats.get("asphalt", null) as ShaderMaterial
	var sm_yard: ShaderMaterial = world_mats.get("yard", null) as ShaderMaterial
	var sm_terrain: ShaderMaterial = world_mats.get("terrain", null) as ShaderMaterial

	world_streamer.call("set_graphics_quality", "low")
	await process_frame
	var tier_low_ok: bool = (
		sm_asphalt != null and int(_get_shader_float_or(sm_asphalt, "quality_tier", -1.0)) == 0
		and sm_yard != null and int(_get_shader_float_or(sm_yard, "quality_tier", -1.0)) == 0
		and sm_terrain != null and int(_get_shader_float_or(sm_terrain, "quality_tier", -1.0)) == 0
	)
	world_streamer.call("set_graphics_quality", "medium")
	await process_frame
	var tier_med_ok: bool = (
		sm_asphalt != null and int(_get_shader_float_or(sm_asphalt, "quality_tier", -1.0)) == 1
		and sm_yard != null and int(_get_shader_float_or(sm_yard, "quality_tier", -1.0)) == 1
		and sm_terrain != null and int(_get_shader_float_or(sm_terrain, "quality_tier", -1.0)) == 1
	)
	world_streamer.call("set_graphics_quality", "high")
	await process_frame
	var tier_high_ok: bool = (
		sm_asphalt != null and int(_get_shader_float_or(sm_asphalt, "quality_tier", -1.0)) == 2
		and sm_yard != null and int(_get_shader_float_or(sm_yard, "quality_tier", -1.0)) == 2
		and sm_terrain != null and int(_get_shader_float_or(sm_terrain, "quality_tier", -1.0)) == 2
	)

	var asp_nrm_v: Variant = _get_shader_float_param(sm_asphalt, "normal_strength")
	var yard_nrm_v: Variant = _get_shader_float_param(sm_yard, "normal_strength")
	var asp_macro_v: Variant = _get_shader_float_param(sm_asphalt, "macro_scale")
	var yard_macro_v: Variant = _get_shader_float_param(sm_yard, "macro_scale")
	var asp_nrm_ok: bool = (asp_nrm_v != null and float(asp_nrm_v) >= 0.45 and float(asp_nrm_v) <= 0.62)
	var yard_nrm_ok: bool = (yard_nrm_v != null and float(yard_nrm_v) >= 0.45 and float(yard_nrm_v) <= 0.62)
	var macro_ok: bool = (asp_macro_v != null and float(asp_macro_v) > 0.0 and yard_macro_v != null and float(yard_macro_v) > 0.0)

	var shaders_compiled_ok: bool = (
		sm_asphalt != null and sm_asphalt.shader != null and sm_asphalt.shader.get_mode() == Shader.MODE_SPATIAL
		and sm_yard != null and sm_yard.shader != null and sm_yard.shader.get_mode() == Shader.MODE_SPATIAL
		and sm_terrain != null and sm_terrain.shader != null and sm_terrain.shader.get_mode() == Shader.MODE_SPATIAL
	)
	var road_uniforms_ok: bool = (
		_shader_has_uniform(sm_asphalt, "quality_tier")
		and _shader_has_uniform(sm_asphalt, "wetness")
		and _shader_has_uniform(sm_asphalt, "normal_strength")
		and _shader_has_uniform(sm_asphalt, "macro_scale")
		and _shader_has_uniform(sm_asphalt, "is_concrete_yard")
		and _shader_has_uniform(sm_asphalt, "rough_puddle_tex")
		and sm_asphalt.get_shader_parameter("albedo_tex") is Texture2D
		and sm_asphalt.get_shader_parameter("normal_tex") is Texture2D
		and sm_asphalt.get_shader_parameter("rough_puddle_tex") is Texture2D
		and _shader_has_uniform(sm_yard, "quality_tier")
		and _shader_has_uniform(sm_yard, "wetness")
		and _shader_has_uniform(sm_yard, "normal_strength")
		and _shader_has_uniform(sm_yard, "macro_scale")
		and sm_yard.get_shader_parameter("albedo_tex") is Texture2D
		and sm_yard.get_shader_parameter("normal_tex") is Texture2D
		and sm_yard.get_shader_parameter("rough_puddle_tex") is Texture2D
	)
	var terr_uv_g: Variant = _get_shader_float_param(sm_terrain, "ground_uv_scale")
	var terr_uv_r: Variant = _get_shader_float_param(sm_terrain, "rock_uv_scale")
	var terr_uniforms_ok: bool = (
		_shader_has_uniform(sm_terrain, "quality_tier")
		and _shader_has_uniform(sm_terrain, "wetness")
		and _shader_has_uniform(sm_terrain, "ground_uv_scale")
		and _shader_has_uniform(sm_terrain, "rock_uv_scale")
		and terr_uv_g != null and float(terr_uv_g) > 0.0
		and terr_uv_r != null and float(terr_uv_r) > 0.0
		and sm_terrain.get_shader_parameter("dirt_albedo") is Texture2D
		and sm_terrain.get_shader_parameter("grass_albedo") is Texture2D
		and sm_terrain.get_shader_parameter("rock_albedo") is Texture2D
	)

	var terr_nrm_ok: bool = true
	var terr_nrm_str: String = "shader_depth"
	if sm_terrain != null and _shader_has_uniform(sm_terrain, "normal_strength"):
		var tn_v: Variant = _get_shader_float_param(sm_terrain, "normal_strength")
		terr_nrm_ok = (tn_v != null and float(tn_v) >= 0.45 and float(tn_v) <= 0.65)
		terr_nrm_str = "%.2f" % float(tn_v) if tn_v != null else "null"
	var terr_nrm_tex_ok: bool = (
		sm_terrain != null
		and sm_terrain.get_shader_parameter("detail_normal") != null
		and sm_terrain.get_shader_parameter("rock_normal") != null
	)

	# Verify any explicit dry roughness uniforms stay calibrated inside [0.72..0.90]
	var rough_uniform_ok: bool = true
	var rough_diag: Array[String] = []
	for sm_entry: ShaderMaterial in [sm_asphalt, sm_yard, sm_terrain]:
		if sm_entry == null or sm_entry.shader == null:
			continue
		for u_item: Variant in sm_entry.shader.get_shader_uniform_list():
			if not (u_item is Dictionary):
				continue
			var u_name: String = str((u_item as Dictionary).get("name", ""))
			var u_type: int = int((u_item as Dictionary).get("type", TYPE_NIL))
			var u_low: String = u_name.to_lower()
			if u_type == TYPE_FLOAT and (u_low.contains("dry_rough") or u_low == "roughness" or u_low == "base_roughness"):
				var rv: Variant = _get_shader_float_param(sm_entry, u_name)
				if rv != null:
					var rf: float = float(rv)
					rough_diag.append("%s=%.2f" % [u_name, rf])
					if rf < 0.72 or rf > 0.90:
						rough_uniform_ok = false

	# Verify dynamic wetness propagates cleanly across Road, Yard & Terrain shaders
	if eb != null:
		eb.emit_signal("weather_changed", "wet_after_rain", 0.85)
	await process_frame
	var wet_prop_ok: bool = (
		sm_asphalt != null and _get_shader_float_or(sm_asphalt, "wetness", -1.0) >= 0.80
		and sm_yard != null and _get_shader_float_or(sm_yard, "wetness", -1.0) >= 0.80
		and sm_terrain != null and _get_shader_float_or(sm_terrain, "wetness", -1.0) >= 0.80
	)
	if eb != null:
		eb.emit_signal("weather_changed", "dry_sunny", 0.0)
	await process_frame
	var dry_prop_ok: bool = (
		sm_asphalt != null and _get_shader_float_or(sm_asphalt, "wetness", 1.0) <= 0.05
		and sm_yard != null and _get_shader_float_or(sm_yard, "wetness", 1.0) <= 0.05
		and sm_terrain != null and _get_shader_float_or(sm_terrain, "wetness", 1.0) <= 0.05
	)

	_check(
		"Check 6a: Road/Yard/Terrain shaders compile, propagate low/med/high quality_tier, expose anti-tiling/normal/roughness uniforms & sync wetness",
		shaders_compiled_ok and tier_low_ok and tier_med_ok and tier_high_ok and asp_nrm_ok and yard_nrm_ok and macro_ok and road_uniforms_ok and terr_uniforms_ok and terr_nrm_ok and terr_nrm_tex_ok and rough_uniform_ok and wet_prop_ok and dry_prop_ok,
		"compiled=%s tiers=%s/%s/%s nrm(asp=%s yard=%s terr=%s) macro=%s uniforms=%s/%s ntex=%s rough=%s(%s) wet=%s/%s" % [
			str(shaders_compiled_ok), str(tier_low_ok), str(tier_med_ok), str(tier_high_ok),
			str(asp_nrm_v), str(yard_nrm_v), terr_nrm_str,
			str(macro_ok), str(road_uniforms_ok), str(terr_uniforms_ok),
			str(terr_nrm_tex_ok), str(rough_uniform_ok), ",".join(rough_diag),
			str(wet_prop_ok), str(dry_prop_ok)
		]
	)

	# Collect all live StandardMaterial3D MaterialKey signatures inside Main.tscn BEFORE teardown
	# (String-only dictionary so zero Node/Material references persist past Main.tscn free)
	var main_std_sigs: Dictionary = {}
	_collect_std_material_signatures(main_inst, main_std_sigs)

	# Release all Main.tscn references before clean teardown
	world_mats.clear()
	sm_asphalt = null
	sm_yard = null
	sm_terrain = null
	env = null
	world_env = null
	sun = null
	env_l = null
	world_streamer = null
	bus_ctrl = null
	phys = null
	cam_rig = null
	bus_visual = null

	root.remove_child(main_inst)
	main_inst.queue_free()
	main_inst = null
	main_ps = null

	for _t1: int in range(4):
		await process_frame
	await create_timer(0.10).timeout

	# =========================================================================
	# CHECK 6b: BootSplash.tscn Pure-2D, Warms >= 55 Shaders & 0 Cold MaterialKey Misses
	# =========================================================================
	var splash_ps: PackedScene = load("res://scenes/BootSplash.tscn") as PackedScene
	var splash_pure_2d_init: bool = false
	var splash_pure_2d_post: bool = false
	var warmed_shaders: int = 0
	var boot_stage_reached: int = -1
	var warmed_std_sigs: Dictionary = {}
	var missing_cold_sigs: Array[String] = []

	if splash_ps != null:
		var splash_inst: Node = splash_ps.instantiate()
		if splash_inst != null:
			var pre_counts: Array[int] = [0, 0]
			_count_3d_and_subviewport(splash_inst, pre_counts)
			splash_pure_2d_init = (pre_counts[0] == 0 and pre_counts[1] == 0)

			root.add_child(splash_inst)
			for _wf: int in range(240):
				await process_frame
				boot_stage_reached = int(splash_inst.call("get_boot_stage")) if splash_inst.has_method("get_boot_stage") else -1
				if boot_stage_reached >= 3:
					break
			splash_inst.set_process(false)

			var post_counts: Array[int] = [0, 0]
			_count_3d_and_subviewport(splash_inst, post_counts)
			splash_pure_2d_post = (post_counts[0] == 0 and post_counts[1] == 0)
			warmed_shaders = int(splash_inst.call("get_warmed_shader_count")) if splash_inst.has_method("get_warmed_shader_count") else 0

			var catalog_var: Variant = splash_inst.get("_shader_catalog")
			if catalog_var is Array:
				for item: Variant in (catalog_var as Array):
					if item is StandardMaterial3D:
						var w_sig: String = _std_material_key_signature(item as StandardMaterial3D)
						warmed_std_sigs[w_sig] = true
			catalog_var = null

			root.remove_child(splash_inst)
			splash_inst.queue_free()
			splash_inst = null
	splash_ps = null

	for sig_key: Variant in main_std_sigs.keys():
		var sk: String = str(sig_key)
		if not warmed_std_sigs.has(sk):
			missing_cold_sigs.append("%s => %s" % [str(main_std_sigs[sk]), sk])

	for _t2: int in range(4):
		await process_frame
	await create_timer(0.10).timeout

	_check(
		"Check 6b (AUDIT-V0113-P1-02 / BUG-V0113-P1-01): BootSplash pure-2D, warms >= 55 shaders & 0 unwarmed StandardMaterial3D MaterialKey misses vs Main.tscn",
		splash_pure_2d_init and splash_pure_2d_post and boot_stage_reached >= 3 and warmed_shaders >= 55 and main_std_sigs.size() > 0 and missing_cold_sigs.is_empty(),
		"pure2d=%s/%s stage=%d warmed=%d main_sigs=%d catalog_sigs=%d missing(%d)=%s" % [
			str(splash_pure_2d_init), str(splash_pure_2d_post), boot_stage_reached,
			warmed_shaders, main_std_sigs.size(), warmed_std_sigs.size(),
			missing_cold_sigs.size(), "; ".join(missing_cold_sigs.slice(0, 6))
		]
	)

	_finish_and_quit(ps, saved_profile, had_save_file_before, save_file_path, orphans_before)


func _finish_and_quit(
	ps: Node,
	saved_profile: Dictionary,
	had_save_file_before: bool,
	save_file_path: String,
	orphans_before: int
) -> void:
	if ps != null and not saved_profile.is_empty() and ps.has_method("apply_from_dictionary"):
		ps.call("apply_from_dictionary", saved_profile)
		if had_save_file_before and ps.has_method("save_profile"):
			ps.call("save_profile")
		elif not had_save_file_before and FileAccess.file_exists(save_file_path):
			var abs_save: String = ProjectSettings.globalize_path(save_file_path)
			if not abs_save.is_empty():
				DirAccess.remove_absolute(abs_save)

	var orphans_after: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	_check(
		"Check 6c: Zero leaked orphan nodes on full Main.tscn & BootSplash.tscn teardown",
		orphans_after - orphans_before == 0,
		"before=%d after=%d" % [orphans_before, orphans_after]
	)
	print("=== BSVN WAVE 2 GRAPHICS, NEUTRAL INTERIOR & ANTI-ALIASING AUDIT SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
	quit(0 if _failed == 0 else 1)
