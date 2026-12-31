extends SceneTree

# Domain Regression & Live Vulkan Suite [31/31]: v0.2.15 ADR-0008 Rev 6.4
# Anti-Crumpled-Paper PBR Normals, UV2-Gated Detail Normal, Paint-Only Vehicle Tinting,
# 7 Hybrid 3D Base Traffic GLBs, 13 Rebuilt Machinery/Crane/Barge/Yard GLBs & Main.gd Thin Facade.
# Runs cleanly on BOTH --headless Dummy and Live Forward Mobile Vulkan (optional --capture-dir <path>).

const _GC := preload("res://core/GameConstants.gd"); const _GT := preload("res://ui/GameTheme.gd")
const _Catalog := preload("res://world/map/SectorAssetCatalog.gd"); const _Batcher := preload("res://world/map/SectorAssetBatcher.gd")
const ROUTE_RT01: String = "rt01_saigon_dalat"
const MAIN_SUBMODULES: PackedStringArray = ["res://scenes/main/MainWorldSession.gd", "res://scenes/main/MainModalCoordinator.gd", "res://scenes/main/MainRescueAndTrip.gd"]
const BASE_TRAFFIC_SPECS: Array[Dictionary] = [
	{"id": "traffic_vn_motorbike", "nodes": ["Body", "Wheel_F", "Wheel_R"], "glass": false, "vis": 120.0},
	{"id": "traffic_vn_sedan", "nodes": ["Body", "Wheel_FL", "Wheel_FR", "Wheel_RL", "Wheel_RR"], "glass": true, "vis": 120.0},
	{"id": "traffic_vn_suv_pickup", "nodes": ["Body", "Wheel_FL", "Wheel_FR", "Wheel_RL", "Wheel_RR"], "glass": true, "vis": 120.0},
	{"id": "traffic_vn_box_truck", "nodes": ["Body", "Wheel_FL", "Wheel_FR", "Wheel_RL", "Wheel_RR"], "glass": true, "vis": 200.0},
	{"id": "traffic_vn_flatbed_truck", "nodes": ["Body", "Wheel_FL", "Wheel_FR", "Wheel_RL", "Wheel_RR"], "glass": true, "vis": 200.0},
	{"id": "traffic_vn_container_tractor", "nodes": ["Body", "Wheel_FL", "Wheel_FR", "Wheel_RL", "Wheel_RR"], "glass": true, "vis": 200.0},
	{"id": "traffic_vn_coach_45", "nodes": ["Body", "Wheel_FL", "Wheel_FR", "Wheel_RL", "Wheel_RR"], "glass": true, "vis": 200.0},
]
const REBUILT_REV64_ASSETS: PackedStringArray = [
	"prop_vn_motorbike_row", "prop_vn_reach_stacker_port", "prop_vn_tower_crane",
	"hero_port_jib_crane_yellow", "hero_port_jib_crane_pair", "hero_rtg_gantry_crane_orange",
	"hero_river_barge_cargo", "hero_river_crane_barge", "hero_river_tug_barge",
	"kit_vn_excavator_yard_orange", "kit_vn_excavator_yard_teal",
	"kit_vn_truck_showroom_lot", "kit_vn_warehouse_rusty_crane",
]
const PARKED_TRAFFIC_ALIASES: Dictionary = {
	"prop_vn_parking_car_sedan": "res://assets/models/traffic/traffic_vn_sedan.glb",
	"prop_vn_parking_suv_pickup": "res://assets/models/traffic/traffic_vn_suv_pickup.glb",
	"prop_vn_parked_box_truck": "res://assets/models/traffic/traffic_vn_box_truck.glb",
	"prop_vn_parked_flatbed_truck": "res://assets/models/traffic/traffic_vn_flatbed_truck.glb",
	"prop_vn_parked_chassis_flatbed": "res://assets/models/traffic/traffic_vn_flatbed_truck.glb",
	"prop_vn_parked_container_tractor": "res://assets/models/traffic/traffic_vn_container_tractor.glb",
	"prop_vn_port_trailer_convoy": "res://assets/models/traffic/traffic_vn_container_tractor.glb",
	"prop_vn_parked_coach": "res://assets/models/traffic/traffic_vn_coach_45.glb",
}

var _passed: int = 0; var _failed: int = 0
func _initialize() -> void: call_deferred("_run_suite")
func _check(label: String, cond: bool, detail: String = "") -> void:
	if cond: _passed += 1; print("  [PASS] %s" % label)
	else: _failed += 1; print("  [FAIL] %s%s" % [label, (" :: " + detail) if not detail.is_empty() else ""])

static func _parse_capture_dir() -> String:
	var args: PackedStringArray = OS.get_cmdline_user_args()
	args.append_array(OS.get_cmdline_args())
	for i: int in range(args.size()):
		if args[i] == "--capture-dir" and i + 1 < args.size(): return args[i + 1].strip_edges()
		if args[i].begins_with("--capture-dir="): return args[i].substr("--capture-dir=".length()).strip_edges()
	return ""

static func _count_mesh_surfaces(node: Node) -> int:
	if node == null: return 0
	var c: int = (node as MeshInstance3D).mesh.get_surface_count() if (node is MeshInstance3D and (node as MeshInstance3D).mesh != null) else 0
	for ch: Node in node.get_children(): c += _count_mesh_surfaces(ch)
	return c

static func _collect_materials_by_name(node: Node, out: Dictionary) -> void:
	if node == null: return
	if node is MeshInstance3D and (node as MeshInstance3D).mesh != null:
		var mi: MeshInstance3D = node as MeshInstance3D
		for si: int in range(mi.mesh.get_surface_count()):
			var m: Material = mi.get_active_material(si)
			if m is BaseMaterial3D:
				var key: String = m.resource_name.strip_edges().to_lower()
				if key.is_empty() and mi.mesh is ArrayMesh:
					key = (mi.mesh as ArrayMesh).surface_get_name(si).strip_edges().to_lower()
				if not key.is_empty(): out[key] = m as BaseMaterial3D
	for ch: Node in node.get_children(): _collect_materials_by_name(ch, out)

static func _count_self_culling_mm(node: Node) -> int:
	if node == null or not is_instance_valid(node): return 0
	var bad: int = 0
	if node is MultiMeshInstance3D:
		var mmi: MultiMeshInstance3D = node as MultiMeshInstance3D
		if mmi.multimesh != null and mmi.multimesh.instance_count > 0 and mmi.visibility_range_end > 0.0:
			var ab: Variant = mmi.get_meta("bsvn_mm_aabb", mmi.multimesh.custom_aabb)
			if ab is AABB and (ab as AABB).size.length_squared() > 0.01:
				var hd: float = (ab as AABB).size.length() * 0.5
				var lim: float = mmi.visibility_range_end * (0.72 if mmi.multimesh.instance_count > 1 else 1.0)
				if hd >= lim: bad += 1
	for ch: Node in node.get_children(): bad += _count_self_culling_mm(ch)
	return bad

static func _build_tri_mesh(with_uv2: bool, mat: StandardMaterial3D) -> ArrayMesh:
	var am: ArrayMesh = ArrayMesh.new()
	var st: SurfaceTool = SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var pts: Array[Vector3] = [Vector3(0, 0, 0), Vector3(4, 0, 0), Vector3(0, 4, 0)]
	var uvs: Array[Vector2] = [Vector2(0, 0), Vector2(1, 0), Vector2(0, 1)]
	for i: int in range(3):
		st.set_normal(Vector3(0, 0, 1)); st.set_uv(uvs[i])
		if with_uv2: st.set_uv2(uvs[i] * 2.0)
		st.add_vertex(pts[i])
	st.commit(am); am.surface_set_material(0, mat)
	return am

func _ensure_unpaused() -> void:
	if current_scene != null:
		var pm: Node = current_scene.find_child("PauseMenu", true, false)
		if pm != null and pm.has_method("close_pause") and (pm is CanvasItem and (pm as CanvasItem).visible):
			pm.call("close_pause")
	if paused: paused = false

func _wait_sectors_idle(ws: Node, timeout_ms: int = 8000) -> void:
	var t0: int = Time.get_ticks_msec()
	while Time.get_ticks_msec() - t0 < timeout_ms:
		await process_frame
		var st: Dictionary = ws.call("get_world_stats") as Dictionary
		if int(st.get("pending_sector_loads", 0)) == 0 and int(st.get("loaded_sectors", 0)) >= 1: return
		OS.delay_msec(10)

func _sample_live_perf(frames: int = 6) -> Vector3i:
	var dc: int = 0; var prims: int = 0; var vram_kb: int = 0
	for _i: int in range(frames):
		await process_frame
		dc = maxi(dc, int(Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME)))
		prims = maxi(prims, int(Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME)))
		vram_kb = maxi(vram_kb, int(Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED) / 1024.0))
	return Vector3i(dc, prims, vram_kb)

func _capture_png(out_path: String) -> bool:
	for _f: int in range(4): await process_frame
	await RenderingServer.frame_post_draw
	var img: Image = root.get_texture().get_image()
	if img == null or img.save_png(out_path) != OK: return false
	return FileAccess.file_exists(out_path) and FileAccess.get_file_as_bytes(out_path).size() > 10240


func _audit_check_1_constants_facade_batcher() -> Array:
	var consts_ok: bool = (
		is_equal_approx(_GC.REV64_WALL_NORMAL_SCALE_MAX, 0.45)
		and is_equal_approx(_GC.REV64_WALL_NORMAL_MEAN_SLOPE_MAX, 0.08)
		and is_equal_approx(_GC.REV64_DETAIL_MICRO_SLOPE_MAX, 0.05)
		and _GC.REV64_VEHICLE_MIN_TRIS == 1200 and _GC.REV64_VEHICLE_MAX_TRIS == 7200
		and _GC.MAIN_FACADE_MAX_LINES == 400 and _GC.TARGET_PRIMITIVES_1P_SEG01_MEDIUM == 335000
	)
	var main_txt: String = FileAccess.get_file_as_string("res://scenes/Main.gd")
	var main_lines: int = main_txt.split("\n", true).size()
	var subs_ok: bool = main_lines > 0 and main_lines <= _GC.MAIN_FACADE_MAX_LINES
	for sp: String in MAIN_SUBMODULES:
		var scr: Script = load(sp) as Script
		if scr == null or not scr.can_instantiate(): subs_ok = false

	var batcher: _Batcher = _Batcher.new()
	var dummy_tex: ImageTexture = ImageTexture.create_from_image(Image.create(4, 4, false, Image.FORMAT_RGB8))
	# 1a. UV1-only textured atlas MUST be skipped (0 bound)
	var m_uv1_tex: StandardMaterial3D = StandardMaterial3D.new(); m_uv1_tex.albedo_texture = dummy_tex; m_uv1_tex.normal_scale = 0.80
	var mesh_uv1_tex: ArrayMesh = _build_tri_mesh(false, m_uv1_tex)
	var uv1_skip_ok: bool = batcher.apply_shared_detail_normal(mesh_uv1_tex, 6.0) == 0 and not (mesh_uv1_tex.surface_get_material(0) as StandardMaterial3D).detail_enabled
	# 1b. UV1+UV2 textured mesh MUST bind DETAIL_UV_2 & cap normal_scale <= 0.45
	var m_uv2_tex: StandardMaterial3D = StandardMaterial3D.new(); m_uv2_tex.albedo_texture = dummy_tex; m_uv2_tex.normal_scale = 0.80
	var mesh_uv2_tex: ArrayMesh = _build_tri_mesh(true, m_uv2_tex); var b_uv2_tex: int = batcher.apply_shared_detail_normal(mesh_uv2_tex, 6.0)
	var r_uv2: StandardMaterial3D = mesh_uv2_tex.surface_get_material(0) as StandardMaterial3D
	var uv2_bind_ok: bool = b_uv2_tex == 1 and r_uv2 != null and r_uv2.detail_enabled and r_uv2.detail_normal != null and r_uv2.detail_uv_layer == BaseMaterial3D.DETAIL_UV_2 and r_uv2.normal_scale <= 0.451
	# 1c. Untextured mesh MUST bind DETAIL_UV_1
	var mesh_untex: ArrayMesh = _build_tri_mesh(false, StandardMaterial3D.new()); var b_untex: int = batcher.apply_shared_detail_normal(mesh_untex, 6.0)
	var r_untex: StandardMaterial3D = mesh_untex.surface_get_material(0) as StandardMaterial3D
	var untex_bind_ok: bool = b_untex == 1 and r_untex != null and r_untex.detail_enabled and r_untex.detail_normal != null and r_untex.detail_uv_layer == BaseMaterial3D.DETAIL_UV_1

	# 1d. Vehicle paint-only tinting: mat_veh_paint tinted; glass/rubber/chrome/headlight skipped!
	var veh_mesh: ArrayMesh = ArrayMesh.new()
	var veh_specs: Array = [
		["mat_veh_paint", 0.26, 0.10, false, true],
		["mat_veh_glass", 0.08, 0.05, false, false],
		["mat_veh_rubber", 0.86, 0.00, false, false],
		["mat_veh_chrome_trim", 0.20, 0.90, false, false],
		["mat_veh_headlight", 0.10, 0.00, true, false],
	]
	for vs: Array in veh_specs:
		var st: SurfaceTool = SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
		st.add_vertex(Vector3.ZERO); st.add_vertex(Vector3.RIGHT); st.add_vertex(Vector3.UP)
		var si: int = veh_mesh.get_surface_count(); st.commit(veh_mesh)
		var vm: StandardMaterial3D = StandardMaterial3D.new()
		vm.resource_name = str(vs[0]); vm.roughness = float(vs[1]); vm.metallic = float(vs[2])
		vm.emission_enabled = bool(vs[3])
		veh_mesh.surface_set_material(si, vm); veh_mesh.surface_set_name(si, str(vs[0]))
	_Batcher._enable_vertex_color_albedo(veh_mesh, false, true)
	var tint_ok: bool = true; var tint_bad: Array[String] = []
	for i: int in range(veh_specs.size()):
		var bm: BaseMaterial3D = veh_mesh.surface_get_material(i) as BaseMaterial3D
		var exp_vcol: bool = bool((veh_specs[i] as Array)[4])
		if bm == null or bm.vertex_color_use_as_albedo != exp_vcol:
			tint_ok = false; tint_bad.append("%s=%s" % [str((veh_specs[i] as Array)[0]), str(bm.vertex_color_use_as_albedo if bm != null else false)])
	batcher.clear()

	var ok: bool = consts_ok and subs_ok and uv1_skip_ok and uv2_bind_ok and untex_bind_ok and tint_ok
	# 1e. QA-V0215-P1-01 regression guard: heavy compound yards & Belt-2 alley rows OFF on medium Belt-1; true Belt-1 ON
	var sh_bad: Array[String] = []
	for sh_off: String in ["kit_vn_excavator_yard_teal", "kit_vn_excavator_yard_orange", "kit_vn_warehouse_rusty_crane", "kit_vn_truck_showroom_lot", "kit_vn_alley_shophouse_row_b"]:
		if _Batcher.resolve_batch_shadow_mode(sh_off, "medium", 1) != GeometryInstance3D.SHADOW_CASTING_SETTING_OFF:
			sh_bad.append("off:%s" % sh_off)
	for sh_on: String in ["kit_vn_shophouse_3f_balcony", "tree_vn_oil_shade"]:
		if _Batcher.resolve_batch_shadow_mode(sh_on, "medium", 1) != GeometryInstance3D.SHADOW_CASTING_SETTING_ON:
			sh_bad.append("on:%s" % sh_on)
	var sh_ok: bool = sh_bad.is_empty()
	ok = ok and sh_ok
	return [ok, "consts=%s main=%dL/subs=%s uv1_skip=%s uv2_bind=%s untex=%s tint=%s(%s) sh=%s(%s)" % [
		str(consts_ok), main_lines, str(subs_ok), str(uv1_skip_ok), str(uv2_bind_ok), str(untex_bind_ok), str(tint_ok), str(tint_bad), str(sh_ok), str(sh_bad),
	]]


func _audit_check_2_traffic_machinery_catalog() -> Array:
	var cat_map: Dictionary = _Catalog.get_asset_catalog()
	var issues: Array[String] = []

	for tspec: Dictionary in BASE_TRAFFIC_SPECS:
		var tid: String = str(tspec["id"])
		var path: String = "res://assets/models/traffic/%s.glb" % tid
		if str(cat_map.get(tid, "")) != path: issues.append("cat:%s" % tid)
		if not ResourceLoader.exists(path): issues.append("missing:%s" % tid); continue
		var res: Resource = ResourceLoader.load(path)
		if not (res is PackedScene): issues.append("not_scene:%s" % tid); continue
		var inst: Node = (res as PackedScene).instantiate()
		if inst == null: issues.append("null_inst:%s" % tid); continue
		for req_n: Variant in (tspec["nodes"] as Array):
			if inst.find_child(str(req_n), true, false) == null:
				issues.append("%s:no_node(%s)" % [tid, str(req_n)])
		var mats: Dictionary = {}; _collect_materials_by_name(inst, mats)
		var pm: BaseMaterial3D = mats.get("mat_veh_paint", null) as BaseMaterial3D
		if pm == null or pm.roughness < 0.199 or pm.roughness > 0.381:
			issues.append("%s:paint(%.2f)" % [tid, pm.roughness if pm != null else -1.0])
		var gm: BaseMaterial3D = mats.get("mat_veh_glass", null) as BaseMaterial3D
		if bool(tspec["glass"]) and (gm == null or gm.roughness > 0.121):
			issues.append("%s:glass(%.2f)" % [tid, gm.roughness if gm != null else -1.0])
		var rm: BaseMaterial3D = mats.get("mat_veh_rubber", null) as BaseMaterial3D
		if rm == null or rm.roughness < 0.799:
			issues.append("%s:rubber(%.2f)" % [tid, rm.roughness if rm != null else -1.0])
		inst.free()
		var vr: float = _Batcher._resolve_vis_range(tid)
		if not is_equal_approx(vr, float(tspec["vis"])):
			issues.append("%s:vis(%.0f!=%.0f)" % [tid, vr, float(tspec["vis"])])

	for rk: String in REBUILT_REV64_ASSETS:
		var rp: String = str(cat_map.get(rk, "")).strip_edges()
		if rp.is_empty() or not ResourceLoader.exists(rp): issues.append("miss_reb:%s" % rk); continue
		var rres: Resource = ResourceLoader.load(rp)
		if not (rres is PackedScene): issues.append("bad_reb:%s" % rk); continue
		var rinst: Node = (rres as PackedScene).instantiate()
		var sc: int = _count_mesh_surfaces(rinst)
		if rinst != null: rinst.free()
		if sc < 1: issues.append("0surf:%s" % rk)

	for ak_v: Variant in PARKED_TRAFFIC_ALIASES.keys():
		var ak: String = str(ak_v); var exp_p: String = str(PARKED_TRAFFIC_ALIASES[ak])
		if str(cat_map.get(ak, "")) != exp_p: issues.append("alias:%s->%s" % [ak, str(cat_map.get(ak, ""))])

	var vis_tiers_ok: bool = (
		is_equal_approx(_Batcher._resolve_vis_range("prop_vn_parking_car_sedan"), 120.0)
		and is_equal_approx(_Batcher._resolve_vis_range("prop_vn_parking_suv_pickup"), 120.0)
		and is_equal_approx(_Batcher._resolve_vis_range("prop_vn_motorbike_row"), 120.0)
		and is_equal_approx(_Batcher._resolve_vis_range("prop_vn_parked_box_truck"), 200.0)
		and is_equal_approx(_Batcher._resolve_vis_range("prop_vn_parked_coach"), 200.0)
		and is_equal_approx(_Batcher._resolve_vis_range("prop_vn_reach_stacker_port"), 380.0)
		and is_equal_approx(_Batcher._resolve_hero_lod("hero_port_jib_crane_yellow"), 380.0)
		and is_equal_approx(_Batcher._resolve_hero_lod("hero_river_crane_barge"), 380.0)
	)
	if not vis_tiers_ok: issues.append("vis_tiers_120_200_380_mismatch")
	return [issues.is_empty(), "cat=%d issues=%s" % [cat_map.size(), str(issues)]]


static func _collect_vehicle_mmis(node: Node, out: Array[MultiMeshInstance3D]) -> void:
	if node == null or not is_instance_valid(node): return
	if node is MultiMeshInstance3D:
		var mmi: MultiMeshInstance3D = node as MultiMeshInstance3D
		var ptype: String = str(mmi.get_meta("bsvn_prop_type", mmi.name)).to_lower()
		if mmi.multimesh != null and mmi.multimesh.instance_count > 0 and _Batcher._is_vehicle_type(ptype):
			out.append(mmi)
	for ch: Node in node.get_children(): _collect_vehicle_mmis(ch, out)

static func _collect_ground_tris(node: Node, roff: Vector3, out: Array[Vector3]) -> void:
	if node == null or not is_instance_valid(node): return
	if node is MeshInstance3D:
		var mi: MeshInstance3D = node as MeshInstance3D
		var mk: String = str(mi.get_meta("bsvn_mat_key", "")).strip_edges().to_lower()
		if mi.mesh != null and (mk == "yard_concrete" or mk == "vn_brick_sidewalk" or mk == "asphalt"):
			var xf: Transform3D = mi.global_transform
			var ab: AABB = xf * mi.mesh.get_aabb(); var r0: Vector3 = ab.position + roff; var r1: Vector3 = ab.end + roff
			if r1.x >= -45.0 and r0.x <= 125.0 and r1.z >= -65.0 and r0.z <= 85.0:
				var faces: PackedVector3Array = mi.mesh.get_faces()
				for i: int in range(0, faces.size() - 2, 3):
					var a: Vector3 = xf * faces[i]; var b: Vector3 = xf * faces[i + 1]; var c: Vector3 = xf * faces[i + 2]
					if maxf(a.x, maxf(b.x, c.x)) + roff.x < -45.0 or minf(a.x, minf(b.x, c.x)) + roff.x > 125.0: continue
					if maxf(a.z, maxf(b.z, c.z)) + roff.z < -65.0 or minf(a.z, minf(b.z, c.z)) + roff.z > 85.0: continue
					var n: Vector3 = (b - a).cross(c - a)
					if n.length_squared() <= 1e-8 or absf(n.y) < 0.5 * n.length(): continue
					out.append(a); out.append(b); out.append(c)
	for ch: Node in node.get_children(): _collect_ground_tris(ch, roff, out)

static func _sample_ground_tris_y(tris: Array[Vector3], px: float, pz: float, ref_y: float) -> float:
	var best_y: float = -INF
	for i: int in range(0, tris.size() - 2, 3):
		var a: Vector3 = tris[i]; var b: Vector3 = tris[i + 1]; var c: Vector3 = tris[i + 2]
		if px < minf(a.x, minf(b.x, c.x)) - 0.02 or px > maxf(a.x, maxf(b.x, c.x)) + 0.02: continue
		if pz < minf(a.z, minf(b.z, c.z)) - 0.02 or pz > maxf(a.z, maxf(b.z, c.z)) + 0.02: continue
		var v0x: float = b.x - a.x; var v0z: float = b.z - a.z; var v1x: float = c.x - a.x; var v1z: float = c.z - a.z
		var det: float = v0x * v1z - v1x * v0z
		if absf(det) < 1e-6: continue
		var dx: float = px - a.x; var dz: float = pz - a.z
		var u: float = (dx * v1z - v1x * dz) / det; var v: float = (v0x * dz - dx * v0z) / det
		if u >= -0.005 and v >= -0.005 and (u + v) <= 1.005:
			var ty: float = a.y + u * (b.y - a.y) + v * (c.y - a.y)
			if absf(ty - ref_y) <= 1.5: best_y = maxf(best_y, ty)
	return best_y

static func _audit_bxmd_vehicle_grounding(ws: Node, phys: Node3D) -> Array:
	var mmis: Array[MultiMeshInstance3D] = []; _collect_vehicle_mmis(ws, mmis)
	var space: PhysicsDirectSpaceState3D = phys.get_world_3d().direct_space_state
	var roff: Vector3 = ws.call("get_route_world_offset") as Vector3
	var gtris: Array[Vector3] = []; _collect_ground_tris(ws, roff, gtris)
	var checked: int = 0; var min_dy: float = 999.0; var max_dy: float = -999.0; var bad: Array[String] = []
	for mmi: MultiMeshInstance3D in mmis:
		var mm: MultiMesh = mmi.multimesh; var cnt: int = mm.instance_count
		var ptype: String = str(mmi.get_meta("bsvn_prop_type", mmi.name))
		var rb: Variant = mmi.get_meta("bsvn_mm_buffer", null)
		var buf: PackedFloat32Array = rb as PackedFloat32Array if (rb is PackedFloat32Array and (rb as PackedFloat32Array).size() == cnt * 12) else PackedFloat32Array()
		for j: int in range(cnt):
			var lorg: Vector3 = Vector3(buf[j * 12 + 3], buf[j * 12 + 7], buf[j * 12 + 11]) if not buf.is_empty() else mm.get_instance_transform(j).origin
			var wpos: Vector3 = mmi.global_transform * lorg; var raw_p: Vector3 = wpos + roff
			if raw_p.x < -40.0 or raw_p.x > 120.0 or raw_p.z < -60.0 or raw_p.z > 80.0: continue
			checked += 1
			var q: PhysicsRayQueryParameters3D = PhysicsRayQueryParameters3D.create(wpos + Vector3.UP * 1.5, wpos - Vector3.UP * 1.5, _GC.LAYER_ROAD_TERRAIN)
			q.collide_with_areas = false; q.collide_with_bodies = true
			var hit: Dictionary = space.intersect_ray(q)
			var vis_y: float = (hit["position"] as Vector3).y if not hit.is_empty() else -INF
			var lot_y: float = _sample_ground_tris_y(gtris, wpos.x, wpos.z, wpos.y)
			if lot_y > -1e8: vis_y = maxf(vis_y, lot_y)
			if vis_y <= -1e8: bad.append("%s@(%.1f,%.1f):no_hit" % [ptype, raw_p.x, raw_p.z]); continue
			var dy: float = wpos.y - vis_y
			min_dy = minf(min_dy, dy); max_dy = maxf(max_dy, dy)
			if absf(dy) > 0.08: bad.append("%s@(%.1f,%.1f):dy=%.3f" % [ptype, raw_p.x, raw_p.z, dy])
	var ok: bool = checked > 0 and bad.is_empty()
	return [ok, "n=%d gtris=%d dy=[%.3f..%.3f] bad=%s" % [checked, gtris.size() / 3, min_dy if checked > 0 else 0.0, max_dy if checked > 0 else 0.0, str(bad.slice(0, 6))]]

func _capture_rev64_closeups(capture_dir: String, ws: Node, bus_ctrl: Node, phys: Node3D, hud: Control, cam_rig: Node) -> bool:
	DirAccess.make_dir_recursive_absolute(capture_dir)
	var prev_cam: Camera3D = cam_rig.call("get_active_camera") as Camera3D if cam_rig.has_method("get_active_camera") else null
	var insp_cam: Camera3D = Camera3D.new()
	insp_cam.name = "Rev64CloseupInspectCam"; insp_cam.fov = 46.0; insp_cam.near = 0.2; insp_cam.far = 1600.0
	insp_cam.cull_mask = _GC.VISUAL_MASK_MAIN_CAM
	ws.get_parent().add_child(insp_cam)
	var had_hud: bool = hud != null and hud.visible
	if hud != null: hud.visible = false

	# 8 crisp oblique sunlit close-ups across seg_01, seg_02 & seg_02b:
	# [filename, s_m, raw_target_pos, raw_eye_offset_from_target]
	var shots: Array = [
		["01_cu_wall_suoilinh.png", 8958.0, Vector3(5796.76, 21.0, -6184.45), Vector3(-16.0, 2.2, 11.5)],
		["02_cu_wall_bonnuoc_warehouse.png", 7127.0, Vector3(5213.38, 19.0, -4461.29), Vector3(-18.0, 2.5, -14.0)],
		["03_cu_wall_shophouse_seg01.png", 1064.5, Vector3(549.55, 7.2, -806.82), Vector3(-15.5, 1.8, 11.0)],
		["04_cu_veh_sedan_suv_bikes.png", 62.0, Vector3(-5.0, 20.5, 31.0), Vector3(-7.8, 2.4, 7.2)],
		["05_cu_veh_trucks_coach_bxmd.png", 68.0, Vector3(17.5, 21.0, 38.5), Vector3(-12.5, 2.8, 10.5)],
		["06_cu_mach_excavator_yard.png", 1296.0, Vector3(686.98, 5.2, -993.35), Vector3(-16.5, 4.5, 12.0)],
		["07_cu_mach_port_cranes_stacker.png", 2582.0, Vector3(1515.0, 6.0, -1916.62), Vector3(-14.0, 4.2, 16.0)],
		["08_cu_barge_dongnai_river.png", 3862.0, Vector3(2705.02, 5.5, -2364.09), Vector3(-28.0, 7.5, 20.0)],
	]
	var all_ok: bool = true
	for sh: Array in shots:
		_ensure_unpaused()
		var sp_xf: Transform3D = ws.call("get_clear_lane_transform", float(sh[1]), 4.5) as Transform3D
		bus_ctrl.call("teleport_to_transform", sp_xf)
		ws.call("update_focus_position", phys.global_position, true)
		await _wait_sectors_idle(ws, 8000)
		var roff: Vector3 = ws.call("get_route_world_offset") as Vector3
		var tgt: Vector3 = (sh[2] as Vector3) - roff
		var eye: Vector3 = tgt + (sh[3] as Vector3)
		ws.call("update_focus_position", eye, true)
		insp_cam.current = true
		insp_cam.look_at_from_position(eye, tgt, Vector3.UP)
		for _f: int in range(4): await process_frame
		var ok_png: bool = await _capture_png(capture_dir.path_join(str(sh[0])))
		print("  [INFO] Close-up capture %s: %s" % [str(sh[0]), "OK" if ok_png else "FAIL"])
		all_ok = all_ok and ok_png

	if prev_cam != null and is_instance_valid(prev_cam): prev_cam.current = true
	if hud != null: hud.visible = had_hud
	insp_cam.get_parent().remove_child(insp_cam); insp_cam.free()
	return all_ok


func _run_suite() -> void:
	print("=== BSVN DOMAIN SUITE [31/31]: v0.2.15 ADR-0008 REV 6.4 PBR NORMALS & HYBRID 3D VEHICLES ===")
	root.size = Vector2i(1280, 720); await process_frame
	var is_headless: bool = DisplayServer.get_name().to_lower().contains("headless")
	var capture_dir: String = _parse_capture_dir()
	var orphans_before: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))

	var ps: Node = root.get_node_or_null("ProfileState")
	var save_path: String = _GC.SAVE_FILE_PATH; var had_save: bool = FileAccess.file_exists(save_path)
	var orig_save: String = FileAccess.get_file_as_string(save_path) if had_save else ""
	var saved_prof: Dictionary = ps.call("to_dictionary") as Dictionary if (ps != null and ps.has_method("to_dictionary")) else {}
	if ps != null and ps.has_method("reset_to_defaults"): ps.call("reset_to_defaults")

	# Boot Main.tscn on rt01_saigon_dalat FIRST in clean medium+high shadows (zero Vulkan VMA fragmentation)
	if ps != null:
		ps.set("graphics_quality", "medium"); ps.set("shadow_quality", "high"); ps.set("dynamic_day_night_cycle", false)
		ps.set("pending_launch_config", {"route_id": ROUTE_RT01, "zone_id": "bxmd_moi", "time_preset": _GC.TimePreset.DAY, "wet": false})
	var main_ps: PackedScene = load("res://scenes/Main.tscn") as PackedScene
	var main_inst: Node = main_ps.instantiate() if main_ps != null else null
	if main_inst != null:
		root.add_child(main_inst); current_scene = main_inst
		for _f: int in range(6): await process_frame
		_ensure_unpaused()
		for _p: int in range(12): _ensure_unpaused(); await physics_frame

	var ws: Node = main_inst.call("get_world_streamer") as Node if main_inst != null else null
	var bus_ctrl: Node = main_inst.call("get_bus_controller") as Node if main_inst != null else null
	var phys: Node3D = bus_ctrl.call("get_physics") as Node3D if (bus_ctrl != null and bus_ctrl.has_method("get_physics")) else null
	var cam_rig: Node = bus_ctrl.call("get_camera_rig") as Node if (bus_ctrl != null and bus_ctrl.has_method("get_camera_rig")) else null
	var env_l: Node = main_inst.call("get_env_lighting") as Node if main_inst != null else null
	var hud: Control = main_inst.call("get_driving_hud") as Control if main_inst != null else null

	# CHECK 3 (Live): All 3 sectors (seg_01 + seg_02 + seg_02b) perf, 0 self-culling & optional 8 close-up captures
	var c3_ok: bool = false; var c3_diag: String = "missing Main subsystems"
	var peak_dc: int = 0; var peak_prims: int = 0; var peak_vram_mb: float = 0.0
	var max_self_cull: int = 0; var sectors_visited: int = 0; var cap_ok: bool = true
	if main_inst != null and ws != null and env_l != null and bus_ctrl != null and phys != null and cam_rig != null:
		ws.call("set_graphics_quality", "medium"); ws.call("set_shadow_quality", "high")
		env_l.call("apply_graphics_quality", "medium"); env_l.call("apply_shadow_quality", "high")
		env_l.call("set_time_preset", _GC.TimePreset.DAY)
		cam_rig.call("set_camera_mode", _GC.CameraMode.COCKPIT_1P)
		var checkpoints: Array = [
			["seg01_bxmd_moi", 35.0], ["seg01_cau_song_dong_nai", 3750.0], ["seg01_nga_tu_vung_tau", 4600.0],
			["seg02_nga_tu_bon_nuoc", 7800.0], ["seg02b_tram_xang_suoi_linh", 9548.0], ["seg02b_nga_tu_dau_giay", 12550.0],
		]
		var seen_sectors: Dictionary = {}; var gnd_ok: bool = false; var gnd_diag: String = "bxmd_not_audited"
		for cp: Array in checkpoints:
			_ensure_unpaused()
			var cp_xf: Transform3D = ws.call("get_clear_lane_transform", float(cp[1]), 4.5) as Transform3D
			bus_ctrl.call("teleport_to_transform", cp_xf)
			ws.call("update_focus_position", phys.global_position, true)
			await _wait_sectors_idle(ws, 8000)
			cp_xf = ws.call("get_clear_lane_transform", float(cp[1]), 4.5) as Transform3D
			bus_ctrl.call("teleport_to_transform", cp_xf)
			if hud != null: hud.call("update_route_progress", ws.call("get_nearest_route_progress", phys.global_position))
			cam_rig.call("recenter_look"); cam_rig.call("sync_immediate")
			for _sf: int in range(2): await process_frame
			if str(cp[0]) == "seg01_bxmd_moi":
				await physics_frame; await physics_frame
				var gr: Array = _audit_bxmd_vehicle_grounding(ws, phys)
				gnd_ok = bool(gr[0]); gnd_diag = str(gr[1])
				print("  [INFO] BXMD Moi parked vehicle grounding: ok=%s (%s)" % [str(gnd_ok), gnd_diag])
			var st: Dictionary = ws.call("get_world_stats") as Dictionary
			var asec: String = str(st.get("active_sector_id", ""))
			if not asec.is_empty(): seen_sectors[asec] = true
			max_self_cull = maxi(max_self_cull, _count_self_culling_mm(ws))
			if not is_headless:
				var m: Vector3i = await _sample_live_perf(6)
				peak_dc = maxi(peak_dc, m.x); peak_prims = maxi(peak_prims, m.y)
				peak_vram_mb = maxf(peak_vram_mb, float(m.z) / 1024.0)
		sectors_visited = seen_sectors.size()
		if (not is_headless) and (not capture_dir.is_empty()):
			cap_ok = await _capture_rev64_closeups(capture_dir, ws, bus_ctrl, phys, hud, cam_rig)
		var perf_ok: bool = true
		if not is_headless:
			perf_ok = (
				peak_dc > 0 and peak_dc < _GC.MAX_DRAW_CALLS_MOBILE and peak_dc <= _GC.TARGET_DRAW_CALLS_SEG01_MEDIUM
				and peak_prims > 0 and peak_prims <= _GC.TARGET_PRIMITIVES_1P_SEG01_MEDIUM
				and peak_prims <= _GC.MAX_PRIMITIVES_1P_WORLD_V2 and peak_vram_mb <= _GC.MAX_VRAM_720P_WORLD_V2_MB
			)
			print("  [INFO] Live Vulkan Rev 6.4 (6 spots, %d sectors): peak_DC=%d(<=305/<350) peak_1P_Prims=%d(<=335k) peak_VRAM=%.1fMB(<=230) self_cull=%d" % [
				sectors_visited, peak_dc, peak_prims, peak_vram_mb, max_self_cull,
			])
		c3_ok = perf_ok and max_self_cull == 0 and sectors_visited >= 3 and gnd_ok and cap_ok
		c3_diag = "headless=%s secs=%d perf=%s(dc=%d,prims=%d,vram=%.1f) self_cull=%d gnd=%s(%s) cap=%s" % [
			str(is_headless), sectors_visited, str(perf_ok), peak_dc, peak_prims, peak_vram_mb, max_self_cull, str(gnd_ok), gnd_diag, str(cap_ok),
		]

	# Clean teardown of Main.tscn & ProfileState restore before standalone Checks 1 & 2
	ws = null; bus_ctrl = null; phys = null; cam_rig = null; env_l = null; hud = null
	if main_inst != null:
		if current_scene == main_inst: current_scene = null
		root.remove_child(main_inst); main_inst.queue_free(); main_inst = null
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
	for _tf: int in range(4): await process_frame

	var c1_res: Array = _audit_check_1_constants_facade_batcher()
	var c2_res: Array = _audit_check_2_traffic_machinery_catalog()
	for _tf2: int in range(4): await process_frame
	var orphan_delta: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT)) - orphans_before

	_check("Check 1: Rev 6.4 GameConstants, Main.gd <=400L + 3 subs, UV2 detail_normal, paint-only tint & medium shadow guard", bool(c1_res[0]), str(c1_res[1]))
	_check("Check 2: 7 Base Traffic GLBs (nodes/PBR), 13 rebuilt Rev 6.4 assets, catalog aliases & 120/200/380m vis_range", bool(c2_res[0]), str(c2_res[1]))
	_check("Check 3: Live Main.tscn seg_01+seg_02+seg_02b (DC<=305, Prims<=335k, VRAM<=230MB, 0 self-cull, BXMD grounding, close-ups)", c3_ok, c3_diag)
	_check("Check 4: Zero total orphan node leaks on exit", orphan_delta == 0, "before=%d delta=%d" % [orphans_before, orphan_delta])

	print("=== BSVN v0.2.15 REV 6.4 PBR & VEHICLES SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
	quit(0 if _failed == 0 else 1)
