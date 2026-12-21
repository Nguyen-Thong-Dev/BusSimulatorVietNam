extends SceneTree

# Wave 4 v0.1.7 Graphics Overhaul Pillars 1-2 Integration Gate
# Boots real res://scenes/Main.tscn (--headless --audio-driver Dummy --fixed-fps 60)
# and verifies:
# 1. All 18 Wave 1 texture assets (3 skyboxes, 14 world PBR maps, bus_contact_ao.png)
#    and all 3 Forward Mobile shaders load cleanly
# 2. EnvironmentLighting uses ShaderMaterial sky, valid ReflectionProbe
#    (enable_shadows=false, cull_mask=VISUAL_LAYER_WORLD), Day/Sunset/Night cycling,
#    and apply_graphics_quality("low" -> "medium" -> "high") scalability
# 3. RoadBuilder 4-zone ShaderMaterials (RoadSurface_yard, RoadSurface_highway),
#    curb/sidewalk visual meshes in yard & highway, and EventBus.weather_changed wetness sync
# 4. Physical 13cm mountable curb & Terrazzo sidewalk raycast profile at yard s=150m
# 5. BusController ContactShadowAO mount & exterior livery_body clearcoat preservation
# 6. SettingsModal 3-tab switching (0 -> 1 -> 2 -> 0), SettingsCard zero-scroll bounds
#    (<= 580px), and ProfileState.graphics_quality persistence + corrupt JSON fallback
# 7. Clean teardown with 0 leaked orphan nodes (orphan_delta == 0)

var _passed: int = 0
var _failed: int = 0


func _check(label: String, cond: bool, detail: String = "") -> void:
	if cond:
		_passed += 1
		print("  [PASS] %s" % label)
	else:
		_failed += 1
		print("  [FAIL] %s :: %s" % [label, detail])


func _initialize() -> void:
	call_deferred("_run_all")


func _step_process(frames: int) -> void:
	for _i: int in range(frames):
		await process_frame


func _step_physics(frames: int) -> void:
	for _i: int in range(frames):
		await physics_frame


func _restore_profile_save(gc: Node, had_existing_save: bool, existing_save_bytes: PackedByteArray, save_abs_path: String) -> void:
	if had_existing_save:
		var f_restore: FileAccess = FileAccess.open(gc.SAVE_FILE_PATH, FileAccess.WRITE)
		if f_restore != null:
			f_restore.store_buffer(existing_save_bytes)
			f_restore.close()
	elif FileAccess.file_exists(gc.SAVE_FILE_PATH):
		DirAccess.remove_absolute(save_abs_path)


func _get_mesh_active_material(mi: MeshInstance3D) -> Material:
	if mi == null:
		return null
	if mi.material_override != null:
		return mi.material_override
	if mi.mesh != null and mi.mesh.get_surface_count() > 0:
		return mi.get_active_material(0)
	return null


func _find_livery_body_material(node: Node) -> StandardMaterial3D:
	if node == null:
		return null
	if node is MeshInstance3D:
		var mi: MeshInstance3D = node as MeshInstance3D
		if mi.material_override is StandardMaterial3D and mi.material_override.resource_name.to_lower() == "livery_body":
			return mi.material_override as StandardMaterial3D
		var surf_count: int = mi.get_surface_override_material_count()
		for s: int in range(surf_count):
			var m: Material = mi.get_active_material(s)
			if m is StandardMaterial3D and m.resource_name.to_lower() == "livery_body":
				return m as StandardMaterial3D
	for child: Node in node.get_children():
		var found: StandardMaterial3D = _find_livery_body_material(child)
		if found != null:
			return found
	return null


func _is_edge_mesh_name(lower_name: String) -> bool:
	return (
		lower_name.contains("curb")
		or lower_name.contains("sidewalk")
		or lower_name.contains("terrazzo")
		or lower_name.contains("gutter")
		or lower_name.contains("edge")
	)


func _collect_matching_meshes(node: Node, require_zone: String, out: Array[MeshInstance3D]) -> void:
	if node == null:
		return
	if node is MeshInstance3D:
		var mi: MeshInstance3D = node as MeshInstance3D
		var lname: String = mi.name.to_lower()
		var zone_match: bool = require_zone.is_empty() or lname.contains(require_zone)
		if zone_match and _is_edge_mesh_name(lname) and mi.mesh != null and mi.mesh.get_surface_count() > 0:
			if not out.has(mi):
				out.append(mi)
	for child: Node in node.get_children():
		_collect_matching_meshes(child, require_zone, out)


func _find_zone_edge_meshes(world_streamer: Node, zone_key: String) -> Array[MeshInstance3D]:
	var found: Array[MeshInstance3D] = []
	if world_streamer == null:
		return found
	var zone_node: Node = world_streamer.find_child("Zone_%s" % zone_key, true, false)
	if zone_node != null:
		_collect_matching_meshes(zone_node, "", found)
	_collect_matching_meshes(world_streamer, zone_key.to_lower(), found)
	return found


func _raycast_road_y(space_state: PhysicsDirectSpaceState3D, world_pt: Vector3, layer_mask: int) -> Dictionary:
	var ray_from: Vector3 = world_pt + Vector3.UP * 5.0
	var ray_to: Vector3 = world_pt + Vector3.DOWN * 3.0
	var query: PhysicsRayQueryParameters3D = PhysicsRayQueryParameters3D.create(ray_from, ray_to, layer_mask)
	query.collide_with_areas = false
	query.collide_with_bodies = true
	var hit: Dictionary = space_state.intersect_ray(query)
	if hit.is_empty():
		return {"hit": false, "y": -999.0}
	var hit_pos: Vector3 = hit.get("position", Vector3.ZERO) as Vector3
	return {"hit": true, "y": hit_pos.y}


func _teardown_main(main_node: Node) -> void:
	paused = false
	if main_node != null and is_instance_valid(main_node):
		if main_node.get_parent() != null:
			main_node.get_parent().remove_child(main_node)
		main_node.queue_free()
	await _step_process(4)
	await create_timer(0.08).timeout


func _run_all() -> void:
	var t_start_ms: int = Time.get_ticks_msec()
	print("=== BSVN WAVE 4 v0.1.7 GRAPHICS OVERHAUL PILLARS 1-2 GATE ===")
	root.size = Vector2i(1280, 720)
	if DisplayServer.get_name() == "headless":
		root.content_scale_size = Vector2i(1280, 720)
		root.content_scale_aspect = Window.CONTENT_SCALE_ASPECT_IGNORE
	else:
		DisplayServer.window_set_size(Vector2i(1280, 720))
	await _step_process(2)

	var eb: Node = root.get_node_or_null("EventBus")
	var gc: Node = root.get_node_or_null("GameConstants")
	var dc: Node = root.get_node_or_null("DataCatalog")
	var ps: Node = root.get_node_or_null("ProfileState")
	var dlc: Node = root.get_node_or_null("DLCManager")
	_check(
		"Boot 0a: Core autoloads active (EventBus, GameConstants, DataCatalog, ProfileState, DLCManager)",
		eb != null and gc != null and dc != null and ps != null and dlc != null
	)
	if eb == null or gc == null or dc == null or ps == null:
		print("=== BSVN WAVE 4 v0.1.7 SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
		quit(1)
		return

	# Preserve any existing user profile save cleanly
	var save_abs_path: String = ProjectSettings.globalize_path(gc.SAVE_FILE_PATH)
	var had_existing_save: bool = FileAccess.file_exists(gc.SAVE_FILE_PATH)
	var existing_save_bytes: PackedByteArray = FileAccess.get_file_as_bytes(gc.SAVE_FILE_PATH) if had_existing_save else PackedByteArray()

	if ps.has_method("reset_to_defaults"):
		ps.call("reset_to_defaults")

	# ------------------------------------------------------------------------
	# Check 1: All 18 Wave 1 Texture Assets & 3 Forward Mobile Shaders Load Cleanly
	# ------------------------------------------------------------------------
	var required_textures: Array[String] = [
		# 3 Skyboxes
		"res://assets/textures/sky/sky_vn_day.jpg",
		"res://assets/textures/sky/sky_vn_sunset.jpg",
		"res://assets/textures/sky/sky_vn_night.jpg",
		# 14 World PBR maps
		"res://assets/textures/world/asphalt_albedo.jpg",
		"res://assets/textures/world/asphalt_normal.png",
		"res://assets/textures/world/asphalt_rough_puddle.png",
		"res://assets/textures/world/asphalt_roughness.png",
		"res://assets/textures/world/yard_concrete_albedo.jpg",
		"res://assets/textures/world/yard_concrete_normal.png",
		"res://assets/textures/world/sidewalk_terrazzo_albedo.jpg",
		"res://assets/textures/world/sidewalk_terrazzo_normal.png",
		"res://assets/textures/world/curb_concrete_albedo.jpg",
		"res://assets/textures/world/grass_tropical_albedo.jpg",
		"res://assets/textures/world/dirt_laterite_albedo.jpg",
		"res://assets/textures/world/rock_cliff_albedo.jpg",
		"res://assets/textures/world/rock_cliff_normal.png",
		"res://assets/textures/world/terrain_detail_normal.png",
		# 1 Under-Bus Contact AO
		"res://assets/textures/vehicles/bus_contact_ao.png",
	]
	var bad_textures: Array[String] = []
	for tpath: String in required_textures:
		if not ResourceLoader.exists(tpath):
			bad_textures.append("%s:missing" % tpath)
			continue
		var tres: Resource = ResourceLoader.load(tpath)
		if tres == null or not (tres is Texture2D):
			bad_textures.append("%s:load_failed" % tpath)
			continue
		var tex2d: Texture2D = tres as Texture2D
		if tex2d.get_width() <= 0 or tex2d.get_height() <= 0:
			bad_textures.append("%s:empty_dim" % tpath)
	_check(
		"Check 1a: All 18/18 Wave 1 texture assets exist and load as valid Texture2D",
		required_textures.size() == 18 and bad_textures.is_empty(),
		"count=%d failures=%s" % [required_textures.size() - bad_textures.size(), str(bad_textures)]
	)

	var required_shaders: Array[String] = [
		"res://shaders/vn_tropical_sky.gdshader",
		"res://shaders/vn_road_asphalt.gdshader",
		"res://shaders/vn_terrain_splat.gdshader",
	]
	var bad_shaders: Array[String] = []
	for spath: String in required_shaders:
		if not ResourceLoader.exists(spath):
			bad_shaders.append("%s:missing" % spath)
			continue
		var sres: Resource = ResourceLoader.load(spath)
		if sres == null or not (sres is Shader):
			bad_shaders.append("%s:load_failed" % spath)
			continue
		var sh: Shader = sres as Shader
		if sh.code.strip_edges().is_empty():
			bad_shaders.append("%s:empty_code" % spath)
	_check(
		"Check 1b: All 3/3 Forward Mobile shaders exist and load cleanly",
		required_shaders.size() == 3 and bad_shaders.is_empty(),
		"count=%d failures=%s" % [required_shaders.size() - bad_shaders.size(), str(bad_shaders)]
	)

	# ------------------------------------------------------------------------
	# Boot Real Main.tscn & Capture Baseline Orphan Node Count
	# ------------------------------------------------------------------------
	var orphans_before: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))

	var main_ps: PackedScene = load("res://scenes/Main.tscn") as PackedScene
	_check("Boot 0b: res://scenes/Main.tscn loads cleanly", main_ps != null)
	if main_ps == null:
		_restore_profile_save(gc, had_existing_save, existing_save_bytes, save_abs_path)
		print("=== BSVN WAVE 4 v0.1.7 SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
		quit(1)
		return

	var main_node: Node = main_ps.instantiate()
	root.add_child(main_node)
	await _step_process(3)
	await _step_physics(3)

	var env_lighting: Node3D = main_node.get_node_or_null("WorldContainer/EnvironmentLighting") as Node3D
	var world_streamer: Node3D = main_node.get_node_or_null("WorldContainer/WorldStreamer") as Node3D
	var player_bus: RigidBody3D = main_node.get_node_or_null("WorldContainer/PlayerBus") as RigidBody3D
	var bus_visual: Node3D = player_bus.get_node_or_null("BusVisual") as Node3D if player_bus != null else null
	var settings_modal: Control = main_node.get_node_or_null("UILayer/SettingsModal") as Control
	_check(
		"Boot 0c: EnvironmentLighting, WorldStreamer, PlayerBus, BusVisual, and SettingsModal active",
		env_lighting != null and world_streamer != null and player_bus != null and bus_visual != null and settings_modal != null
	)
	if env_lighting == null or world_streamer == null or player_bus == null or bus_visual == null or settings_modal == null:
		await _teardown_main(main_node)
		_restore_profile_save(gc, had_existing_save, existing_save_bytes, save_abs_path)
		print("=== BSVN WAVE 4 v0.1.7 SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
		quit(1)
		return

	# ------------------------------------------------------------------------
	# Check 2: EnvironmentLighting Sky Shader, ReflectionProbe & Quality Scalability
	# ------------------------------------------------------------------------
	var world_env: WorldEnvironment = env_lighting.find_child("WorldEnvironment", true, false) as WorldEnvironment
	var sky_mat: Material = null
	if world_env != null and world_env.environment != null and world_env.environment.sky != null:
		sky_mat = world_env.environment.sky.sky_material
	var sky_shader_mat: ShaderMaterial = sky_mat as ShaderMaterial
	var sky_is_shader_ok: bool = (sky_shader_mat != null and sky_shader_mat.shader != null)

	var probe: ReflectionProbe = null
	if env_lighting.has_method("get_reflection_probe"):
		probe = env_lighting.call("get_reflection_probe") as ReflectionProbe
	var probe_cfg_ok: bool = (
		probe != null
		and probe.enable_shadows == false
		and probe.cull_mask == gc.VISUAL_LAYER_WORLD
		and probe.update_mode == ReflectionProbe.UPDATE_ONCE
	)
	_check(
		"Check 2a: EnvironmentLighting uses ShaderMaterial sky + ReflectionProbe (no shadows, VISUAL_LAYER_WORLD, UPDATE_ONCE)",
		sky_is_shader_ok and probe_cfg_ok,
		"sky_cls=%s probe=%s shadows=%s cull=%d mode=%d" % [
			sky_mat.get_class() if sky_mat != null else "null",
			str(probe != null),
			str(probe.enable_shadows) if probe != null else "n/a",
			probe.cull_mask if probe != null else -1,
			int(probe.update_mode) if probe != null else -1,
		]
	)

	var presets_ok: bool = true
	var preset_trace: Array[String] = []
	var preset_seq: Array[int] = [
		gc.TimePreset.DAY,
		gc.TimePreset.SUNSET,
		gc.TimePreset.NIGHT,
		gc.TimePreset.DAY,
	]
	for p_idx: int in preset_seq:
		env_lighting.call("set_time_preset", p_idx)
		await _step_process(1)
		var got_p: int = int(env_lighting.call("get_time_preset"))
		var cur_sky: Material = world_env.environment.sky.sky_material if (world_env != null and world_env.environment != null and world_env.environment.sky != null) else null
		if got_p != p_idx or not (cur_sky is ShaderMaterial):
			presets_ok = false
		preset_trace.append("%d->%d(%s)" % [p_idx, got_p, cur_sky.get_class() if cur_sky != null else "null"])
	var has_probe_update_api: bool = env_lighting.has_method("request_reflection_probe_update")
	if has_probe_update_api:
		env_lighting.call("request_reflection_probe_update", player_bus.global_position)
		await _step_process(1)
	_check(
		"Check 2b: EnvironmentLighting cycles Day/Sunset/Night/Day cleanly & supports request_reflection_probe_update",
		presets_ok and has_probe_update_api,
		"trace=%s probe_api=%s" % [str(preset_trace), str(has_probe_update_api)]
	)

	var has_gfx_api: bool = env_lighting.has_method("apply_graphics_quality") and env_lighting.has_method("get_graphics_quality")
	var q_low_str: String = ""
	var q_med_str: String = ""
	var q_high_str: String = ""
	var probe_vis_low: bool = true
	var probe_vis_high: bool = false
	if has_gfx_api:
		env_lighting.call("apply_graphics_quality", "low")
		await _step_process(1)
		q_low_str = str(env_lighting.call("get_graphics_quality"))
		probe_vis_low = probe.visible if probe != null else true

		env_lighting.call("apply_graphics_quality", "medium")
		await _step_process(1)
		q_med_str = str(env_lighting.call("get_graphics_quality"))

		env_lighting.call("apply_graphics_quality", "high")
		await _step_process(1)
		q_high_str = str(env_lighting.call("get_graphics_quality"))
		probe_vis_high = probe.visible if probe != null else false

	if world_streamer.has_method("set_graphics_quality"):
		world_streamer.call("set_graphics_quality", "low")
		world_streamer.call("set_graphics_quality", "medium")
		world_streamer.call("set_graphics_quality", "high")

	_check(
		"Check 2c: apply_graphics_quality(low -> medium -> high) scales cleanly (ReflectionProbe hidden on low, visible on high)",
		has_gfx_api
		and q_low_str == "low"
		and q_med_str == "medium"
		and q_high_str == "high"
		and probe != null
		and probe_vis_low == false
		and probe_vis_high == true,
		"api=%s tiers=(%s,%s,%s) probe_vis=(low:%s,high:%s)" % [
			str(has_gfx_api), q_low_str, q_med_str, q_high_str, str(probe_vis_low), str(probe_vis_high)
		]
	)

	# ------------------------------------------------------------------------
	# Check 3: RoadBuilder 4-Zone Materials, Wetness & Edge Geometry
	# ------------------------------------------------------------------------
	var road_yard: MeshInstance3D = world_streamer.find_child("RoadSurface_yard", true, false) as MeshInstance3D
	var road_hwy: MeshInstance3D = world_streamer.find_child("RoadSurface_highway", true, false) as MeshInstance3D
	var mat_yard: Material = _get_mesh_active_material(road_yard)
	var mat_hwy: Material = _get_mesh_active_material(road_hwy)
	var yard_is_shader: bool = (mat_yard is ShaderMaterial) and ((mat_yard as ShaderMaterial).shader != null)
	var hwy_is_shader: bool = (mat_hwy is ShaderMaterial) and ((mat_hwy as ShaderMaterial).shader != null)
	_check(
		"Check 3a: RoadSurface_yard and RoadSurface_highway use valid ShaderMaterial",
		road_yard != null and road_hwy != null and yard_is_shader and hwy_is_shader,
		"yard=%s(%s) highway=%s(%s)" % [
			str(road_yard != null), mat_yard.get_class() if mat_yard != null else "null",
			str(road_hwy != null), mat_hwy.get_class() if mat_hwy != null else "null",
		]
	)

	var yard_edges: Array[MeshInstance3D] = _find_zone_edge_meshes(world_streamer, "yard")
	var hwy_edges: Array[MeshInstance3D] = _find_zone_edge_meshes(world_streamer, "highway")
	var yard_edge_names: Array[String] = []
	for em: MeshInstance3D in yard_edges:
		yard_edge_names.append(em.name)
	var hwy_edge_names: Array[String] = []
	for em: MeshInstance3D in hwy_edges:
		hwy_edge_names.append(em.name)
	_check(
		"Check 3b: Curb/sidewalk visual meshes exist in both yard and highway zones",
		not yard_edges.is_empty() and not hwy_edges.is_empty(),
		"yard=%s highway=%s" % [str(yard_edge_names), str(hwy_edge_names)]
	)

	var has_wet_apis: bool = world_streamer.has_method("get_wetness") and env_lighting.has_method("is_wet_weather_active")
	eb.emit_signal("weather_changed", "wet_after_rain", 0.85)
	await _step_process(2)
	var wet_val_on: float = float(world_streamer.call("get_wetness")) if world_streamer.has_method("get_wetness") else -1.0
	var env_wet_on: bool = bool(env_lighting.call("is_wet_weather_active")) if env_lighting.has_method("is_wet_weather_active") else false

	eb.emit_signal("weather_changed", "dry_sunny", 0.0)
	await _step_process(2)
	var wet_val_off: float = float(world_streamer.call("get_wetness")) if world_streamer.has_method("get_wetness") else -1.0
	var env_wet_off: bool = bool(env_lighting.call("is_wet_weather_active")) if env_lighting.has_method("is_wet_weather_active") else true

	_check(
		"Check 3c: EventBus.weather_changed(wet_after_rain, 0.85 -> dry_sunny, 0.0) syncs WorldStreamer & EnvironmentLighting wetness",
		has_wet_apis and wet_val_on >= 0.80 and env_wet_on == true and wet_val_off <= 0.05 and env_wet_off == false,
		"apis=%s wet_on=(%.2f,%s) wet_off=(%.2f,%s)" % [
			str(has_wet_apis), wet_val_on, str(env_wet_on), wet_val_off, str(env_wet_off)
		]
	)

	# ------------------------------------------------------------------------
	# Check 4: Physical 13cm Mountable Curb & Terrazzo Sidewalk Geometry Raycast
	# ------------------------------------------------------------------------
	var space_state: PhysicsDirectSpaceState3D = player_bus.get_world_3d().direct_space_state if player_bus.get_world_3d() != null else null
	var smp_150: Dictionary = world_streamer.call("get_spline_sample_at_s", 150.0) as Dictionary if world_streamer.has_method("get_spline_sample_at_s") else {}
	var raycast_ok: bool = false
	var raycast_detail: String = "missing_space_or_sample"
	if space_state != null and not smp_150.is_empty():
		var base_pos: Vector3 = smp_150.get("pos", Vector3.ZERO) as Vector3
		var right_vec: Vector3 = smp_150.get("right", Vector3.RIGHT) as Vector3
		var width_m: float = float(smp_150.get("width_m", 24.0))
		var half_w: float = width_m * 0.5

		var r_center: Dictionary = _raycast_road_y(space_state, base_pos, gc.LAYER_ROAD_TERRAIN)
		var r_curb_top: Dictionary = _raycast_road_y(space_state, base_pos + right_vec * (half_w + 0.20), gc.LAYER_ROAD_TERRAIN)
		var r_sidewalk: Dictionary = _raycast_road_y(space_state, base_pos + right_vec * (half_w + 1.50), gc.LAYER_ROAD_TERRAIN)

		var dy_center: float = float(r_center["y"]) - base_pos.y
		var dy_curb: float = float(r_curb_top["y"]) - base_pos.y
		var dy_sidewalk: float = float(r_sidewalk["y"]) - base_pos.y

		var center_flat_ok: bool = bool(r_center["hit"]) and absf(dy_center) <= 0.03
		var curb_top_ok: bool = bool(r_curb_top["hit"]) and dy_curb >= 0.09 and dy_curb <= 0.16
		var sidewalk_ok: bool = bool(r_sidewalk["hit"]) and dy_sidewalk >= 0.09 and dy_sidewalk <= 0.16

		# Sweep cross-section across road edge -> 45-deg bevel -> curb top -> sidewalk to verify zero cliff spikes
		var sweep_lats: Array[float] = [
			0.0,
			half_w - 0.10,
			half_w + 0.05,
			half_w + 0.10,
			half_w + 0.15,
			half_w + 0.20,
			half_w + 0.80,
			half_w + 1.50,
		]
		var sweep_ok: bool = true
		var prev_dy: float = dy_center
		var max_dy: float = -999.0
		var min_dy: float = 999.0
		var max_step: float = 0.0
		for idx: int in range(sweep_lats.size()):
			var lat_m: float = sweep_lats[idx]
			var r_probe: Dictionary = _raycast_road_y(space_state, base_pos + right_vec * lat_m, gc.LAYER_ROAD_TERRAIN)
			if not bool(r_probe["hit"]):
				sweep_ok = false
				break
			var p_dy: float = float(r_probe["y"]) - base_pos.y
			max_dy = maxf(max_dy, p_dy)
			min_dy = minf(min_dy, p_dy)
			if idx > 0:
				max_step = maxf(max_step, absf(p_dy - prev_dy))
			prev_dy = p_dy
		if max_dy > 0.18 or min_dy < -0.04 or max_step > 0.165:
			sweep_ok = false

		raycast_ok = center_flat_ok and curb_top_ok and sidewalk_ok and sweep_ok
		raycast_detail = "half_w=%.2f center=%.3f(ok=%s) curb+0.20=%.3f(ok=%s) sw+1.50=%.3f(ok=%s) sweep=[%.3f..%.3f,max_step=%.3f,ok=%s]" % [
			half_w, dy_center, str(center_flat_ok), dy_curb, str(curb_top_ok),
			dy_sidewalk, str(sidewalk_ok), min_dy, max_dy, max_step, str(sweep_ok)
		]

	_check(
		"Check 4: Yard s=150m LAYER_ROAD_TERRAIN raycast verifies flat road (Y~0), smooth 13cm mountable curb & sidewalk (+0.09..+0.16m), zero cliff spikes",
		raycast_ok,
		raycast_detail
	)

	# ------------------------------------------------------------------------
	# Check 5: BusController ContactShadowAO & Clearcoat Calibration
	# ------------------------------------------------------------------------
	var ao_node: MeshInstance3D = player_bus.find_child("ContactShadowAO", true, false) as MeshInstance3D
	var ao_local_y: float = player_bus.to_local(ao_node.global_position).y if ao_node != null else -999.0
	var ao_ok: bool = (
		ao_node != null
		and ao_node.mesh != null
		and ao_node.layers == gc.VISUAL_LAYER_WORLD
		and ao_node.cast_shadow == GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		and ao_local_y >= 0.005
		and ao_local_y <= 0.12
	)
	_check(
		"Check 5a: PlayerBus mounts ContactShadowAO MeshInstance3D (VISUAL_LAYER_WORLD, cast_shadow=OFF, ground-hugging Y)",
		ao_ok,
		"exists=%s mesh=%s layers=%d shadow=%d local_y=%.4f" % [
			str(ao_node != null),
			str(ao_node != null and ao_node.mesh != null),
			ao_node.layers if ao_node != null else -1,
			int(ao_node.cast_shadow) if ao_node != null else -1,
			ao_local_y,
		]
	)

	var mat_liv_boot: StandardMaterial3D = _find_livery_body_material(bus_visual)
	var clearcoat_boot: bool = mat_liv_boot != null and mat_liv_boot.clearcoat_enabled
	var default_livery_path: String = "res://assets/textures/liveries/vn_sleeper_40_default.png"
	var reapplied_ok: bool = bool(player_bus.call("apply_custom_livery", default_livery_path)) if player_bus.has_method("apply_custom_livery") else false
	await _step_process(1)
	var mat_liv_after: StandardMaterial3D = _find_livery_body_material(bus_visual)
	var clearcoat_after: bool = mat_liv_after != null and mat_liv_after.clearcoat_enabled
	_check(
		"Check 5b: Exterior livery_body has clearcoat_enabled == true on boot and after re-applying default livery",
		clearcoat_boot and reapplied_ok and clearcoat_after,
		"boot_mat=%s boot_cc=%s reapplied=%s after_mat=%s after_cc=%s" % [
			str(mat_liv_boot != null), str(clearcoat_boot), str(reapplied_ok),
			str(mat_liv_after != null), str(clearcoat_after)
		]
	)

	# ------------------------------------------------------------------------
	# Check 6: SettingsModal 3-Tab (0 -> 1 -> 2 -> 0), Zero-Scroll Bounds & ProfileState Persistence
	# ------------------------------------------------------------------------
	var sm_script: Script = settings_modal.get_script() as Script
	var sm_consts: Dictionary = sm_script.get_script_constant_map() if sm_script != null else {}
	var tab_gfx_const: int = int(sm_consts.get("TAB_GRAPHICS", -1))

	var settings_card: Control = settings_modal.find_child("SettingsCard", true, false) as Control
	if settings_modal.has_method("open_modal"):
		settings_modal.call("open_modal")
		await _step_process(1)

	var tab_0: int = int(settings_modal.call("get_active_tab"))
	var h_tab_0: float = settings_card.get_combined_minimum_size().y if settings_card != null else 9999.0

	settings_modal.call("select_tab", 1)
	await _step_process(1)
	var tab_1: int = int(settings_modal.call("get_active_tab"))
	var h_tab_1: float = settings_card.get_combined_minimum_size().y if settings_card != null else 9999.0

	settings_modal.call("select_tab", 2)
	await _step_process(1)
	var tab_2: int = int(settings_modal.call("get_active_tab"))
	var h_tab_2: float = settings_card.get_combined_minimum_size().y if settings_card != null else 9999.0

	settings_modal.call("select_tab", 0)
	await _step_process(1)
	var tab_back: int = int(settings_modal.call("get_active_tab"))

	if settings_modal.has_method("close_modal"):
		settings_modal.call("close_modal")
		await _step_process(1)
	paused = false

	var max_card_h: float = maxf(h_tab_0, maxf(h_tab_1, h_tab_2))
	_check(
		"Check 6a: SettingsModal 3-tab switching (0 -> 1 -> 2 -> 0) activates TAB_GRAPHICS=2 with SettingsCard min height <= 580px",
		tab_gfx_const == 2
		and tab_0 == 0 and tab_1 == 1 and tab_2 == 2 and tab_back == 0
		and settings_card != null and max_card_h <= 580.0,
		"TAB_GRAPHICS=%d seq=(%d,%d,%d,%d) card_min_h=(%.1f,%.1f,%.1f)" % [
			tab_gfx_const, tab_0, tab_1, tab_2, tab_back, h_tab_0, h_tab_1, h_tab_2
		]
	)

	var qa_tmp_dir: String = "user://_qa_wave4_gfx_tmp"
	var qa_tmp_abs: String = ProjectSettings.globalize_path(qa_tmp_dir)
	DirAccess.make_dir_recursive_absolute(qa_tmp_abs)
	var gfx_save_path: String = qa_tmp_dir + "/gfx_roundtrip.json"
	var gfx_bad_val_path: String = qa_tmp_dir + "/gfx_bad_val.json"
	var gfx_bad_type_path: String = qa_tmp_dir + "/gfx_bad_type.json"
	var gfx_corrupt_json_path: String = qa_tmp_dir + "/gfx_corrupt.json"

	var tiers_rt_ok: bool = true
	var tiers_rt_log: Array[String] = []
	for tier: String in ["low", "medium", "high"]:
		ps.set("graphics_quality", tier)
		var saved_ok: bool = bool(ps.call("save_profile_to", gfx_save_path))
		ps.call("reset_to_defaults")
		var loaded_ok: bool = bool(ps.call("load_profile_from", gfx_save_path))
		var got_tier: String = str(ps.get("graphics_quality"))
		if not saved_ok or not loaded_ok or got_tier != tier:
			tiers_rt_ok = false
		tiers_rt_log.append("%s->%s" % [tier, got_tier])
	_check(
		"Check 6b: ProfileState.graphics_quality persists and reloads cleanly across low, medium, high",
		tiers_rt_ok,
		str(tiers_rt_log)
	)

	var f_bad_val: FileAccess = FileAccess.open(gfx_bad_val_path, FileAccess.WRITE)
	if f_bad_val != null:
		f_bad_val.store_string('{"graphics_quality":"ultra_raytraced_999"}')
		f_bad_val.close()
	ps.set("graphics_quality", "low")
	var bad_val_loaded: bool = bool(ps.call("load_profile_from", gfx_bad_val_path))
	var after_bad_val: String = str(ps.get("graphics_quality"))

	var f_bad_type: FileAccess = FileAccess.open(gfx_bad_type_path, FileAccess.WRITE)
	if f_bad_type != null:
		f_bad_type.store_string('{"graphics_quality":[123,true]}')
		f_bad_type.close()
	ps.set("graphics_quality", "low")
	var bad_type_loaded: bool = bool(ps.call("load_profile_from", gfx_bad_type_path))
	var after_bad_type: String = str(ps.get("graphics_quality"))

	var f_corrupt: FileAccess = FileAccess.open(gfx_corrupt_json_path, FileAccess.WRITE)
	if f_corrupt != null:
		f_corrupt.store_string('{not_valid_json:::')
		f_corrupt.close()
	ps.call("reset_to_defaults")
	var corrupt_rejected: bool = not bool(ps.call("load_profile_from", gfx_corrupt_json_path))
	var after_corrupt: String = str(ps.get("graphics_quality"))

	# Clean up all temp JSON files & directory
	for tmp_p: String in [gfx_save_path, gfx_bad_val_path, gfx_bad_type_path, gfx_corrupt_json_path]:
		if FileAccess.file_exists(tmp_p):
			DirAccess.remove_absolute(ProjectSettings.globalize_path(tmp_p))
	DirAccess.remove_absolute(qa_tmp_abs)

	_check(
		"Check 6c: ProfileState.graphics_quality falls back safely to high on invalid values, wrong types & corrupt JSON",
		bad_val_loaded and after_bad_val == "high"
		and bad_type_loaded and after_bad_type == "high"
		and corrupt_rejected and after_corrupt == "high",
		"bad_val=(%s,%s) bad_type=(%s,%s) corrupt=(%s,%s)" % [
			str(bad_val_loaded), after_bad_val,
			str(bad_type_loaded), after_bad_type,
			str(corrupt_rejected), after_corrupt,
		]
	)

	# ------------------------------------------------------------------------
	# Check 7: Clean Teardown & Zero Leaked Orphan Nodes
	# ------------------------------------------------------------------------
	if ps.has_method("reset_to_defaults"):
		ps.call("reset_to_defaults")
	_restore_profile_save(gc, had_existing_save, existing_save_bytes, save_abs_path)

	await _teardown_main(main_node)

	var orphans_after: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	var orphan_delta: int = orphans_after - orphans_before
	_check(
		"Check 7: Clean teardown with 0 leaked orphan nodes",
		orphan_delta == 0,
		"before=%d after=%d delta=%d" % [orphans_before, orphans_after, orphan_delta]
	)

	var elapsed_sec: float = float(Time.get_ticks_msec() - t_start_ms) / 1000.0
	print("=== BSVN WAVE 4 v0.1.7 SUMMARY: PASSED=%d FAILED=%d TIME=%.2fs ===" % [_passed, _failed, elapsed_sec])
	quit(0 if _failed == 0 else 1)
