extends SceneTree

# Domain Regression Suite [34/34]: v0.2.18 ADR-0008 Rev 6.5 Engine-Enforced Realism Gate.
# 1. Runtime Look-Dev Invariants (EnvSkyPresets, EnvQualityAA, EnvColorLut, Garage3DTurntable)
# 2. Mobile Foliage Shader (vn_foliage_mobile.gdshader), ShaderPrewarmer (>=76) & bind_foliage_shader()
# 3. Engine Auto-Ground-Snapping (DEM + flat_terrace + 4-corner wide forest) & Material Sanitizer
# 4. Synchronized Pole-Wire Auto-Snap (StreetDetailMesher pole_span) & Auto-Clamped Horizon25DBackdrop
# 5. AUDIT-V0218-P1-01 Elevated Non-Bridge Approach Deck Guard (poles, lamps, pole_span wires, floating pole)

const _GC := preload("res://core/GameConstants.gd")
const _GT := preload("res://ui/GameTheme.gd")
const _Prewarmer := preload("res://scenes/boot/ShaderPrewarmer.gd")
const _Batcher := preload("res://world/map/SectorAssetBatcher.gd")
const _Sanitizer := preload("res://world/map/SectorAssetSanitizer.gd")
const _RoadGraph := preload("res://world/map/RoadGraph.gd")
const _StreetDetail := preload("res://world/map/StreetDetailMesher.gd")
const _Horizon := preload("res://world/map/Horizon25DBackdrop.gd")

const SHADER_FOLIAGE_PATH: String = "res://shaders/vn_foliage_mobile.gdshader"
const SEG03_JSON_PATH: String = "res://data/routes/rt01_saigon_dalat/sectors/seg_03_ql20_langa.json"

var _passed: int = 0
var _failed: int = 0


class _MockSlopeDem extends RefCounted:
	func sample_ground_y(x: float, _z: float) -> float:
		return 10.0 + 0.1 * x


class _MockFlatDem extends RefCounted:
	var _road_graph: RefCounted = null
	func sample_ground_y(_x: float, _z: float) -> float:
		return 4.00


class _MockElevatedRoadGraph extends RefCounted:
	func query_nearest_drivable_surface(_pt2: Vector2, _ignore_edge_id: String = "", _exclude_mainline: bool = false) -> Dictionary:
		return {"found": true, "bridge": false, "dist_m": 10.5, "half_w": 8.0, "road_y": 8.20}


func _initialize() -> void:
	call_deferred("_run_suite")


func _check(label: String, cond: bool, detail: String = "") -> void:
	if cond:
		_passed += 1
		print("  [PASS] %s" % label)
	else:
		_failed += 1
		print("  [FAIL] %s%s" % [label, (" :: " + detail) if not detail.is_empty() else ""])


static func _load_json(path: String) -> Dictionary:
	if not FileAccess.file_exists(path):
		return {}
	var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	return parsed as Dictionary if parsed is Dictionary else {}


static func _pt_seg_dist_xz(px: float, pz: float, ax: float, az: float, bx: float, bz: float) -> float:
	var abx: float = bx - ax
	var abz: float = bz - az
	var l2: float = abx * abx + abz * abz
	if l2 < 1e-9:
		return Vector2(px - ax, pz - az).length()
	var t: float = clampf(((px - ax) * abx + (pz - az) * abz) / l2, 0.0, 1.0)
	return Vector2(px - (ax + abx * t), pz - (az + abz * t)).length()


static func _make_surface_mesh(mat_specs: Array) -> ArrayMesh:
	var am: ArrayMesh = ArrayMesh.new()
	for spec_v: Variant in mat_specs:
		var spec: Array = spec_v as Array
		var st: SurfaceTool = SurfaceTool.new()
		st.begin(Mesh.PRIMITIVE_TRIANGLES)
		for vp: Array in [[Vector3(0, 0, 0), Vector2(0, 0)], [Vector3(1, 0, 0), Vector2(1, 0)], [Vector3(0, 0, 1), Vector2(0, 1)]]:
			st.set_normal(Vector3.UP)
			st.set_uv(vp[1] as Vector2)
			st.add_vertex(vp[0] as Vector3)
		var si: int = am.get_surface_count()
		st.commit(am)
		am.surface_set_material(si, spec[1] as Material)
		am.surface_set_name(si, str(spec[0]))
	return am


func _test_1_runtime_lookdev_invariants() -> Array:
	var lut_scr: GDScript = load("res://world/env/EnvColorLut.gd") as GDScript
	var sky_scr: GDScript = load("res://world/env/EnvSkyPresets.gd") as GDScript
	var qa_scr: GDScript = load("res://world/env/EnvQualityAA.gd") as GDScript
	var gar_scr: GDScript = load("res://ui/menu/Garage3DTurntable.gd") as GDScript
	if lut_scr == null or sky_scr == null or qa_scr == null or gar_scr == null:
		return [false, "failed_load_lookdev_scripts"]

	var lut: ImageTexture3D = lut_scr.call("create_filmic_toe3_lut_3d") as ImageTexture3D
	var lut_ok: bool = lut != null and lut is ImageTexture3D
	lut = null
	var we: WorldEnvironment = WorldEnvironment.new(); var sun: DirectionalLight3D = DirectionalLight3D.new()
	var sky: RefCounted = sky_scr.new() as RefCounted
	sky.call("ensure_resources", we)
	var day_state: Dictionary = sky.call("build_preset_state", _GC.TimePreset.DAY, 0.0) as Dictionary
	sky.call("apply_preset", _GC.TimePreset.DAY, 0.0, "medium", sun)
	var env: Environment = sky.call("get_environment") as Environment
	var env_lut_ok: bool = env != null and env.adjustment_enabled and env.adjustment_color_correction is ImageTexture3D
	var c_val: float = env.adjustment_contrast if env != null else -1.0
	var s_val: float = env.adjustment_saturation if env != null else -1.0
	var contrast_ok: bool = c_val >= _GC.LOOKDEV_DAY_CONTRAST_MIN and c_val <= _GC.LOOKDEV_DAY_CONTRAST_MAX and is_equal_approx(c_val, float(day_state.get("adjustment_contrast", -1.0)))
	var sat_ok: bool = s_val >= _GC.LOOKDEV_DAY_SATURATION_MIN and s_val <= _GC.LOOKDEV_DAY_SATURATION_MAX and is_equal_approx(s_val, float(day_state.get("adjustment_saturation", -1.0)))
	var postfx_ok: bool = env != null and (not env.ssao_enabled) and (not env.ssil_enabled) and (not env.sdfgi_enabled) and (not env.volumetric_fog_enabled)
	var qa: RefCounted = qa_scr.new() as RefCounted
	qa.call("set_graphics_quality", "medium"); qa.call("set_shadow_quality", "high"); qa.call("apply_shadow_hardware", sun, "high")
	var blur_med: float = sun.shadow_blur
	var pssm_med_ok: bool = sun.directional_shadow_mode == DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS and blur_med >= _GC.LOOKDEV_SHADOW_BLUR_MIN
	qa.call("set_graphics_quality", "high"); qa.call("apply_shadow_hardware", sun, "high")
	var blur_hi: float = sun.shadow_blur
	var pssm_hi_ok: bool = sun.directional_shadow_mode == DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS and blur_hi >= _GC.LOOKDEV_SHADOW_BLUR_MIN
	qa.call("cleanup"); sky.call("cleanup", we); we.free(); sun.free()
	var host: Control = Control.new(); host.name = "Rev65GarageLutHost"; host.size = Vector2(1280.0, 720.0); root.add_child(host)
	var tt: RefCounted = gar_scr.new() as RefCounted
	tt.call("build", host, {"glb_path": "res://__rev65_skip_bus__.glb", "contact_ao_path": ""})
	var gwe: WorldEnvironment = host.find_child("GarageWorldEnv", true, false) as WorldEnvironment
	var genv: Environment = gwe.environment if gwe != null else null
	var garage_ok: bool = genv != null and genv.adjustment_enabled and genv.adjustment_color_correction is ImageTexture3D and (not genv.ssao_enabled) and (not genv.ssil_enabled) and (not genv.sdfgi_enabled) and (not genv.volumetric_fog_enabled)
	tt.call("cleanup"); root.remove_child(host); host.free()

	var ok: bool = lut_ok and env_lut_ok and contrast_ok and sat_ok and postfx_ok and pssm_med_ok and pssm_hi_ok and garage_ok
	return [ok, "lut=%s env=%s c=%.3f s=%.3f fx=%s blur=(%.2f,%.2f) gar=%s" % [
		str(lut_ok), str(env_lut_ok), c_val, s_val, str(postfx_ok), blur_med, blur_hi, str(garage_ok),
	]]


func _test_2_foliage_shader_and_prewarmer() -> Array:
	var sh: Shader = ResourceLoader.load(SHADER_FOLIAGE_PATH, "Shader") as Shader if ResourceLoader.exists(SHADER_FOLIAGE_PATH) else null
	var pre: _Prewarmer = _Prewarmer.new()
	var cat: Array[Material] = pre.build_catalog(false)
	var cat_size: int = cat.size()
	var has_fol_pre: bool = false
	for m: Material in cat:
		if m is ShaderMaterial and (m as ShaderMaterial).shader != null and (m as ShaderMaterial).shader.resource_path == SHADER_FOLIAGE_PATH:
			has_fol_pre = true
			break
	pre.release()

	var img: Image = Image.create(4, 4, false, Image.FORMAT_RGBA8)
	img.fill(Color(0.35, 0.52, 0.28, 1.0))
	var dummy_tex: ImageTexture = ImageTexture.create_from_image(img)
	var std: StandardMaterial3D = StandardMaterial3D.new()
	std.resource_name = "mat_test_canopy"
	std.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR
	std.alpha_scissor_threshold = 0.45
	std.albedo_texture = dummy_tex
	std.albedo_color = Color(0.84, 0.91, 0.78, 1.0)
	var fol_mesh: ArrayMesh = _make_surface_mesh([["mat_test_canopy", std]])

	var bound: int = _Sanitizer.bind_foliage_shader(fol_mesh, 0.65)
	var out_sm: ShaderMaterial = fol_mesh.surface_get_material(0) as ShaderMaterial
	var tint_p: Variant = out_sm.get_shader_parameter("albedo_tint") if out_sm != null else null
	var bind_ok: bool = (
		bound == 1 and out_sm != null and out_sm.resource_name.begins_with("mat_vn_foliage_live_")
		and out_sm.shader != null and out_sm.shader.resource_path == SHADER_FOLIAGE_PATH
		and out_sm.get_shader_parameter("albedo_tex") == dummy_tex
		and tint_p is Color and (tint_p as Color).is_equal_approx(std.albedo_color)
	)

	var w_low: float = _Sanitizer.resolve_wind_strength("low")
	var w_med: float = _Sanitizer.resolve_wind_strength("medium")
	var w_hi: float = _Sanitizer.resolve_wind_strength("high")
	var wind_ok: bool = is_equal_approx(w_low, 0.0) and is_equal_approx(w_med, 0.65) and is_equal_approx(w_hi, 1.0)

	var ok: bool = sh != null and cat_size >= 76 and has_fol_pre and bind_ok and wind_ok
	return [ok, "sh=%s cat=%d pre=%s bind=%s(n=%d,%s) wind=(%.2f,%.2f,%.2f)" % [
		str(sh != null), cat_size, str(has_fol_pre), str(bind_ok), bound,
		out_sm.resource_name if out_sm != null else "null", w_low, w_med, w_hi,
	]]


func _test_3_ground_snapping_and_material_sanitizer() -> Array:
	var dem: _MockSlopeDem = _MockSlopeDem.new()
	var rg: _RoadGraph = _RoadGraph.new()
	var terrace_poly: PackedVector2Array = PackedVector2Array([Vector2(10, -10), Vector2(30, -10), Vector2(30, 10), Vector2(10, 10)])
	var paved_lots: Array = [{
		"id": "lot_flat_test", "is_flat": true, "flat_terrace": true,
		"top_y": 14.5, "y": 14.5, "poly": terrace_poly,
		"min_x": 10.0, "max_x": 30.0, "min_z": -10.0, "max_z": 10.0,
	}]

	var tree_aabb: AABB = AABB(Vector3(-2, 0, -2), Vector3(4, 10, 4))
	var pole_aabb: AABB = AABB(Vector3(-0.3, 0, -0.3), Vector3(0.6, 9.0, 0.6))
	var forest_aabb: AABB = AABB(Vector3(-8, 0, -3), Vector3(16, 14, 6))
	var xf_tree: Transform3D = _Sanitizer.snap_instance_transform("tree_vn_rubber_single", {}, Transform3D(Basis.IDENTITY, Vector3(0, 25, 0)), tree_aabb, rg, dem, paved_lots)
	var xf_pole_dem: Transform3D = _Sanitizer.snap_instance_transform("prop_vn_utility_pole", {}, Transform3D(Basis.IDENTITY, Vector3(0, 25, 0)), pole_aabb, rg, dem, paved_lots)
	var xf_pole_lot: Transform3D = _Sanitizer.snap_instance_transform("prop_vn_utility_pole", {}, Transform3D(Basis.IDENTITY, Vector3(20, 25, 0)), pole_aabb, rg, dem, paved_lots)
	var xf_forest: Transform3D = _Sanitizer.snap_instance_transform("forest_vn_rubber_row_3t", {}, Transform3D(Basis.IDENTITY, Vector3(0, 25, 0)), forest_aabb, rg, dem, paved_lots)
	var xf_hya: Transform3D = _Sanitizer.snap_instance_transform("foliage_vn_water_hyacinth_patch", {}, Transform3D(Basis.IDENTITY, Vector3(0, 25, 0)), tree_aabb, rg, dem, paved_lots)
	var xf_optout: Transform3D = _Sanitizer.snap_instance_transform("tree_vn_rubber_single", {"no_ground_snap": true}, Transform3D(Basis.IDENTITY, Vector3(0, 25, 0)), tree_aabb, rg, dem, paved_lots)
	rg.clear()

	var tree_ok: bool = absf(xf_tree.origin.y - 9.82) <= 0.005
	var pole_ok: bool = absf(xf_pole_dem.origin.y - 10.0) <= 0.005 and absf(xf_pole_lot.origin.y - 14.5) <= 0.005
	var exp_forest_y: float = (10.0 + 0.1 * (-8.0 * 0.85)) - 0.35
	var forest_ok: bool = absf(xf_forest.origin.y - exp_forest_y) <= 0.02 and xf_forest.origin.y < 9.65
	var skip_ok: bool = is_equal_approx(xf_hya.origin.y, 25.0) and is_equal_approx(xf_optout.origin.y, 25.0)

	var m_wall: StandardMaterial3D = StandardMaterial3D.new()
	m_wall.resource_name = "mat_facades_res"; m_wall.normal_enabled = true; m_wall.normal_scale = 0.90; m_wall.vertex_color_use_as_albedo = true
	var m_bark: StandardMaterial3D = StandardMaterial3D.new()
	m_bark.resource_name = "mat_ql20_rubber_bark"; m_bark.normal_enabled = true; m_bark.normal_scale = 0.62; m_bark.vertex_color_use_as_albedo = true
	var m_glass: StandardMaterial3D = StandardMaterial3D.new()
	m_glass.resource_name = "mat_veh_glass"; m_glass.roughness = 0.08; m_glass.vertex_color_use_as_albedo = true
	var m_tire: StandardMaterial3D = StandardMaterial3D.new()
	m_tire.resource_name = "mat_veh_rubber"; m_tire.roughness = 0.86; m_tire.vertex_color_use_as_albedo = true
	var m_chrome: StandardMaterial3D = StandardMaterial3D.new()
	m_chrome.resource_name = "mat_veh_chrome"; m_chrome.metallic = 0.92; m_chrome.roughness = 0.18; m_chrome.vertex_color_use_as_albedo = true

	var mat_mesh: ArrayMesh = _make_surface_mesh([
		["mat_facades_res", m_wall], ["mat_ql20_rubber_bark", m_bark],
		["mat_veh_glass", m_glass], ["mat_veh_rubber", m_tire], ["mat_veh_chrome", m_chrome],
	])
	_Sanitizer.sanitize_mesh_materials(mat_mesh, "kit_vn_townhouse_a", false, false, Callable(_Batcher, "_is_vcol_skip_mat"))

	var rw: StandardMaterial3D = mat_mesh.surface_get_material(0) as StandardMaterial3D
	var rb: StandardMaterial3D = mat_mesh.surface_get_material(1) as StandardMaterial3D
	var rg_m: StandardMaterial3D = mat_mesh.surface_get_material(2) as StandardMaterial3D
	var rt: StandardMaterial3D = mat_mesh.surface_get_material(3) as StandardMaterial3D
	var rc: StandardMaterial3D = mat_mesh.surface_get_material(4) as StandardMaterial3D
	var mat_ok: bool = (
		rw != null and rw.normal_scale <= 0.451
		and rb != null and rb.normal_scale >= 0.60 and rb.normal_scale <= 0.651
		and rg_m != null and (not rg_m.vertex_color_use_as_albedo)
		and rt != null and (not rt.vertex_color_use_as_albedo)
		and rc != null and (not rc.vertex_color_use_as_albedo)
	)

	var ok: bool = tree_ok and pole_ok and forest_ok and skip_ok and mat_ok
	return [ok, "tree=%.2f pole=(%.2f,%.2f) forest=%.2f(exp=%.2f) skip=(%.1f,%.1f) mat=(w=%.2f,b=%.2f,vc=%s/%s/%s)" % [
		xf_tree.origin.y, xf_pole_dem.origin.y, xf_pole_lot.origin.y, xf_forest.origin.y, exp_forest_y,
		xf_hya.origin.y, xf_optout.origin.y, rw.normal_scale if rw != null else -1.0,
		rb.normal_scale if rb != null else -1.0, str(rg_m.vertex_color_use_as_albedo if rg_m != null else true),
		str(rt.vertex_color_use_as_albedo if rt != null else true), str(rc.vertex_color_use_as_albedo if rc != null else true),
	]]


static func _measure_wire_endpoints(holder: Node3D, exp_mv: float, exp_tel: float) -> Dictionary:
	var out: Dictionary = {"verts": 0, "max_y": -INF, "end_min_y": INF, "mv": false, "tel": false}
	var wire_root: Node = holder.get_node_or_null("StreetDetailLayers")
	if wire_root == null:
		return out
	for ch: Node in wire_root.get_children():
		if ch is MeshInstance3D and ch.name.begins_with("OverheadWires") and (ch as MeshInstance3D).mesh != null:
			var faces: PackedVector3Array = (ch as MeshInstance3D).mesh.get_faces()
			out["verts"] = int(out["verts"]) + faces.size()
			for v: Vector3 in faces:
				out["max_y"] = maxf(float(out["max_y"]), v.y)
				if absf(v.z) <= 0.10 or absf(v.z + 30.0) <= 0.10:
					out["end_min_y"] = minf(float(out["end_min_y"]), v.y)
					if absf(v.y - exp_mv) <= 0.12:
						out["mv"] = true
					if absf(v.y - exp_tel) <= 0.15:
						out["tel"] = true
	return out


func _test_4_pole_wires_and_horizon_auto_enforcer() -> Array:
	var holder: Node3D = Node3D.new()
	holder.name = "Rev65WireHorizonSandbox"
	root.add_child(holder)

	# 4a. StreetDetailMesher mode="pole_span" snaps floating endpoints (y=99.0) to dem_y (10.0) + 8.35 / 6.05
	var dem: _MockSlopeDem = _MockSlopeDem.new()
	var sdm: _StreetDetail = _StreetDetail.new()
	var wire_stats: Dictionary = {}
	sdm.build_street_details(holder, "rev65_wire_test", {
		"overhead_wires": [{"p0": [0.0, 99.0, 0.0], "p1": [0.0, 99.0, -30.0], "sag_m": 0.45, "mode": "pole_span", "bundle": true}],
		"paved_lots": [],
	}, dem, null, wire_stats)
	var wm: Dictionary = _measure_wire_endpoints(holder, 18.35, 16.05)
	sdm.clear()
	var wire_ok: bool = int(wm["verts"]) > 0 and float(wm["max_y"]) < 20.0 and bool(wm["mv"]) and bool(wm["tel"])

	# 4b. Direct Horizon25DBackdrop.enforce_ribbon_clearance() + build_horizon_backdrop() + seg_03 forest-only ring
	var pushed: PackedVector2Array = _Horizon.enforce_ribbon_clearance(
		PackedVector2Array([Vector2(200.0, 0.0), Vector2(200.0, -400.0)]),
		[[Vector2(0.0, 0.0), Vector2(0.0, -400.0)]],
		650.0
	)
	var direct_push_ok: bool = pushed.size() == 2 and pushed[0].x >= 649.9 and pushed[1].x >= 649.9

	var hz_sector: Dictionary = {
		"bbox_metric_xz": {"x_min": -100.0, "x_max": 100.0, "z_min": -400.0, "z_max": 0.0},
		"road_graph": {"edges": [{"id": "e_main", "is_mainline": true, "width_m": 13.0, "control_points": [[0, 10, 0, 0], [0, 10, -400, 0]]}]},
		"horizon_25d_ribbons": [{"id": "rib_close", "band": "forest", "haze_factor": 0.20, "points_xz": [[200.0, 0.0], [200.0, -400.0]]}],
	}
	var hz_b: _Horizon = _Horizon.new()
	var hz_stats: Dictionary = {}
	hz_b.build_horizon_backdrop(holder, "rev65_hz_test", hz_sector, null, null, hz_stats)
	var mid_mi: MeshInstance3D = holder.find_child("HorizonMidRibbon", true, false) as MeshInstance3D
	var far_mi: MeshInstance3D = holder.find_child("HorizonFarRing360", true, false) as MeshInstance3D

	var min_rib_dist: float = INF
	var min_haze_g: float = 2.0
	if mid_mi != null and mid_mi.mesh != null and mid_mi.mesh.get_surface_count() > 0:
		var arrs: Array = mid_mi.mesh.surface_get_arrays(0)
		for v: Vector3 in (arrs[Mesh.ARRAY_VERTEX] as PackedVector3Array):
			min_rib_dist = minf(min_rib_dist, _pt_seg_dist_xz(v.x, v.z, 0.0, 0.0, 0.0, -400.0))
		for c: Color in (arrs[Mesh.ARRAY_COLOR] as PackedColorArray):
			min_haze_g = minf(min_haze_g, c.g)

	var far_min_r: float = 2.0
	if far_mi != null and far_mi.mesh != null and far_mi.mesh.get_surface_count() > 0:
		for c: Color in ((far_mi.mesh.surface_get_arrays(0))[Mesh.ARRAY_COLOR] as PackedColorArray):
			far_min_r = minf(far_min_r, c.r)

	var seg03_data: Dictionary = _load_json(SEG03_JSON_PATH)
	var seg03_forest_ok: bool = (
		(not seg03_data.is_empty())
		and _Horizon.should_use_forest_only_far_ring(seg03_data)
		and (not _Horizon.should_use_forest_only_far_ring({"horizon_25d_ribbons": [{"band": "urban", "points_xz": [[700, 0], [700, -400]]}]}))
	)
	hz_b.clear()
	root.remove_child(holder)
	holder.free()

	var hz_ok: bool = direct_push_ok and min_rib_dist >= 649.0 and min_haze_g >= 0.645 and far_min_r >= 0.99 and seg03_forest_ok
	var ok: bool = wire_ok and hz_ok
	return [ok, "wire=%s(max_y=%.2f,mv=%s,tel=%s) hz=%s(push=%s,dist=%.1f,haze=%.2f,far_r=%.2f,seg03=%s)" % [
		str(wire_ok), float(wm["max_y"]), str(wm["mv"]), str(wm["tel"]),
		str(hz_ok), str(direct_push_ok), min_rib_dist, min_haze_g, far_min_r, str(seg03_forest_ok),
	]]


func _test_5_elevated_approach_deck_guard() -> Array:
	var elev_rg: _MockElevatedRoadGraph = _MockElevatedRoadGraph.new()
	var flat_dem: _MockFlatDem = _MockFlatDem.new()
	flat_dem._road_graph = elev_rg
	var pole_aabb: AABB = AABB(Vector3(-0.3, 0.0, -0.3), Vector3(0.6, 9.0, 0.6))

	var xf_pole: Transform3D = _Sanitizer.snap_instance_transform(
		"prop_vn_utility_pole", {}, Transform3D(Basis.IDENTITY, Vector3(0.0, 8.20, 0.0)), pole_aabb, elev_rg, flat_dem, []
	)
	var xf_lamp: Transform3D = _Sanitizer.snap_instance_transform(
		"prop_vn_lamp_single_curved", {}, Transform3D(Basis.IDENTITY, Vector3(0.0, 8.20, 0.0)), pole_aabb, elev_rg, flat_dem, []
	)
	var xf_float: Transform3D = _Sanitizer.snap_instance_transform(
		"prop_vn_utility_pole", {}, Transform3D(Basis.IDENTITY, Vector3(0.0, 99.0, 0.0)), pole_aabb, elev_rg, flat_dem, []
	)

	var holder: Node3D = Node3D.new()
	holder.name = "Rev65ElevatedDeckWireSandbox"
	root.add_child(holder)
	var sdm: _StreetDetail = _StreetDetail.new()
	var w_stats: Dictionary = {}
	sdm.build_street_details(holder, "rev65_elev_wire", {
		"overhead_wires": [{"p0": [0.0, 8.20, 0.0], "p1": [0.0, 8.20, -30.0], "sag_m": 0.45, "mode": "pole_span", "bundle": true}],
		"paved_lots": [],
	}, flat_dem, null, w_stats)
	var wm: Dictionary = _measure_wire_endpoints(holder, 16.55, 14.25)
	sdm.clear()
	root.remove_child(holder)
	holder.free()
	flat_dem._road_graph = null

	var deck_props_ok: bool = absf(xf_pole.origin.y - 8.20) <= 0.06 and absf(xf_lamp.origin.y - 8.20) <= 0.06
	var deck_wire_ok: bool = (
		int(wm["verts"]) > 0 and bool(wm["mv"]) and bool(wm["tel"])
		and float(wm["end_min_y"]) >= 13.5 and float(wm["max_y"]) <= 16.80
	)
	var float_snap_ok: bool = absf(xf_float.origin.y - 4.00) <= 0.02
	var ok: bool = deck_props_ok and deck_wire_ok and float_snap_ok
	return [ok, "pole=%.2f lamp=%.2f wire=(mv=%s,tel=%s,min=%.2f,max=%.2f) float=%.2f" % [
		xf_pole.origin.y, xf_lamp.origin.y, str(wm["mv"]), str(wm["tel"]),
		float(wm["end_min_y"]), float(wm["max_y"]), xf_float.origin.y,
	]]


func _run_suite() -> void:
	print("=== BSVN DOMAIN SUITE [34/34]: v0.2.18 ADR-0008 REV 6.5 ENGINE-ENFORCED REALISM ===")
	await process_frame
	var orphans_before: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))

	var t1: Array = _test_1_runtime_lookdev_invariants()
	var t2: Array = _test_2_foliage_shader_and_prewarmer()
	var t3: Array = _test_3_ground_snapping_and_material_sanitizer()
	var t4: Array = _test_4_pole_wires_and_horizon_auto_enforcer()
	var t5: Array = _test_5_elevated_approach_deck_guard()

	_GT.clear_static_font_cache()
	for _i: int in range(4):
		await process_frame
	var orphan_delta: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT)) - orphans_before

	_check("Test 1: Runtime Look-Dev Invariants (EnvSkyPresets, EnvQualityAA, EnvColorLut, Garage3DTurntable)", bool(t1[0]), str(t1[1]))
	_check("Test 2: Mobile Foliage Shader (vn_foliage_mobile), ShaderPrewarmer (>=76) & bind_foliage_shader/wind", bool(t2[0]), str(t2[1]))
	_check("Test 3: Engine Auto-Ground-Snapping (DEM, flat_terrace, 4-corner forest, opt-out) & Material Sanitizer", bool(t3[0]), str(t3[1]))
	_check("Test 4: Synchronized Pole-Wire Auto-Snap (pole_span) & Auto-Clamped Horizon25DBackdrop (seg_03 forest)", bool(t4[0]), str(t4[1]))
	_check("Test 5: AUDIT-V0218-P1-01 Elevated Non-Bridge Approach Deck Guard (poles, lamps, pole_span wires, float snap)", bool(t5[0]), str(t5[1]))
	_check("Test 6: Zero total orphan node leaks on exit", orphan_delta == 0, "before=%d delta=%d" % [orphans_before, orphan_delta])

	print("=== BSVN v0.2.18 REV 6.5 ENGINE REALISM SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
	quit(0 if _failed == 0 else 1)
