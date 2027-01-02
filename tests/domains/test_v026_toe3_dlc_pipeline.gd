extends SceneTree

# Domain Regression Suite: v0.2.6 (Build 32, ADR-0008 Rev 6.0) TOE3 Modular Kit,
# Spherical Foliage Normals, MultiMesh Vertex-Color Tinting, Shared 256x256 Detail Normal
# & Mobile-Only DLC .pck Runtime Contract.
# Runs cleanly on BOTH --headless Dummy and Live Forward Mobile Vulkan (optional --capture-dir <path>).

const _Catalog := preload("res://world/map/SectorAssetCatalog.gd")
const _Batcher := preload("res://world/map/SectorAssetBatcher.gd")
const _RoadGraph := preload("res://world/map/RoadGraph.gd")
const _DemMesher := preload("res://world/map/DemTerrainMesher.gd")
const _Mats := preload("res://world/road/RoadMaterialsFactory.gd")

const TEX_MICRO_NORMAL: String = "res://assets/world_vn/textures/vn_detail_micro_normal.png"
const DLC_MANIFEST_PATH: String = "res://dlc_manifest.json"
const DLC_PCK_PATH: String = "res://dist/dlc/pack_rt01_saigon_dalat.pck"
const DLC_MOBILE_MAX_BYTES: int = 262144000

const EXPECTED_TOE3_GLBS: Dictionary = {
	"kit_toe3_facade_wall_4m": "res://assets/world_vn/modular/kit_toe3_facade_wall_4m.glb",
	"kit_toe3_roof_tin_gable": "res://assets/world_vn/modular/kit_toe3_roof_tin_gable.glb",
	"kit_toe3_awning_corrugated": "res://assets/world_vn/modular/kit_toe3_awning_corrugated.glb",
	"kit_toe3_balcony_rail": "res://assets/world_vn/modular/kit_toe3_balcony_rail.glb",
	"tree_vn_toe3_spherical_canopy": "res://assets/world_vn/foliage/tree_vn_toe3_spherical_canopy.glb",
}
const FOLIAGE_TINTS: Array = [
	[0.75, 0.92, 0.72], [0.83, 0.97, 0.76], [0.91, 1.02, 0.80],
	[0.99, 1.07, 0.83], [1.07, 1.12, 0.86], [1.14, 1.16, 0.88],
]
const BLDG_TINT_A: Array = [1.08, 1.02, 0.90]
const BLDG_TINT_B: Array = [0.86, 0.96, 0.88]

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
		print("  [FAIL] %s%s" % [label, (" :: " + detail) if not detail.is_empty() else ""])


static func _parse_capture_dir() -> String:
	var args: PackedStringArray = OS.get_cmdline_user_args()
	args.append_array(OS.get_cmdline_args())
	for i: int in range(args.size()):
		var a: String = args[i]
		if a == "--capture-dir" and i + 1 < args.size(): return args[i + 1].strip_edges()
		if a.begins_with("--capture-dir="): return a.substr("--capture-dir=".length()).strip_edges()
	return ""


static func _count_mesh_surfaces(node: Node) -> int:
	if node == null: return 0
	var cnt: int = (node as MeshInstance3D).mesh.get_surface_count() if (node is MeshInstance3D and (node as MeshInstance3D).mesh != null) else 0
	for ch: Node in node.get_children(): cnt += _count_mesh_surfaces(ch)
	return cnt


static func _collect_multimeshes(node: Node, out: Array[MultiMeshInstance3D]) -> void:
	if node == null: return
	if node is MultiMeshInstance3D: out.append(node as MultiMeshInstance3D)
	for ch: Node in node.get_children(): _collect_multimeshes(ch, out)


static func _collect_foliage_verts_normals(node: Node, px: Transform3D, out_v: PackedVector3Array, out_n: PackedVector3Array, scnt: Array[int]) -> void:
	var xf: Transform3D = px * (node as Node3D).transform if node is Node3D else px
	if node is MeshInstance3D and (node as MeshInstance3D).mesh != null:
		var mi: MeshInstance3D = node as MeshInstance3D
		var nb: Basis = xf.basis.inverse().transposed()
		for si: int in range(mi.mesh.get_surface_count()):
			var mat: Material = mi.get_active_material(si)
			if not (mat is BaseMaterial3D) or (mat as BaseMaterial3D).transparency != BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR:
				continue
			var arrs: Array = mi.mesh.surface_get_arrays(si)
			if arrs.size() <= Mesh.ARRAY_NORMAL: continue
			var vs: Variant = arrs[Mesh.ARRAY_VERTEX]; var ns: Variant = arrs[Mesh.ARRAY_NORMAL]
			if not (vs is PackedVector3Array) or not (ns is PackedVector3Array): continue
			var vp: PackedVector3Array = vs as PackedVector3Array; var np: PackedVector3Array = ns as PackedVector3Array
			var n_cnt: int = mini(vp.size(), np.size())
			if n_cnt <= 0: continue
			scnt[0] += 1
			for vi: int in range(n_cnt):
				out_v.append(xf * vp[vi]); out_n.append((nb * np[vi]).normalized())
	for ch: Node in node.get_children(): _collect_foliage_verts_normals(ch, xf, out_v, out_n, scnt)


static func _measure_glb_aabb(glb_path: String, fallback: AABB) -> AABB:
	if not ResourceLoader.exists(glb_path): return fallback
	var packed: Resource = ResourceLoader.load(glb_path)
	if not (packed is PackedScene): return fallback
	var inst: Node = (packed as PackedScene).instantiate()
	if inst == null: return fallback
	var res: AABB = _Batcher._compute_node_aabb(inst)
	inst.free()
	return res if res.size.length_squared() > 1e-4 else fallback


static func _color_key(c: Color) -> String:
	return "%d_%d_%d" % [int(round(c.r * 1000.0)), int(round(c.g * 1000.0)), int(round(c.b * 1000.0))]


func _run_check_1_catalog_and_assets() -> void:
	var cat: Dictionary = _Catalog.get_asset_catalog()
	var missing_keys: Array[String] = []; var failed_loads: Array[String] = []
	for k_v: Variant in EXPECTED_TOE3_GLBS.keys():
		var k: String = str(k_v); var exp_path: String = str(EXPECTED_TOE3_GLBS[k])
		if str(cat.get(k, "")) != exp_path: missing_keys.append(k); continue
		if not ResourceLoader.exists(exp_path): failed_loads.append("%s(missing)" % k); continue
		var res: Resource = ResourceLoader.load(exp_path)
		if not (res is PackedScene): failed_loads.append("%s(not_scene)" % k); continue
		var inst: Node = (res as PackedScene).instantiate()
		var surfs: int = _count_mesh_surfaces(inst)
		if inst != null: inst.free()
		if surfs <= 0: failed_loads.append("%s(0_surfs)" % k)

	var bldg_kw: PackedStringArray = _Catalog.get_building_keywords()
	var nocol_kw: PackedStringArray = _Catalog.get_no_collider_keywords()
	var kw_ok: bool = (
		bldg_kw.has("kit_toe3")
		and nocol_kw.has("kit_toe3_awning_corrugated")
		and nocol_kw.has("kit_toe3_balcony_rail")
		and nocol_kw.has("kit_toe3_roof_tin_gable")
		and not nocol_kw.has("kit_toe3_facade_wall_4m")
	)
	var vis_kit_ok: bool = false; var vis_tree_ok: bool = false
	for ov_v: Variant in _Catalog.get_vis_range_overrides():
		var ov: Array = ov_v as Array
		if str(ov[0]) == "kit_toe3_" and float(ov[1]) >= 300.0 and float(ov[1]) <= 360.0: vis_kit_ok = true
		elif str(ov[0]) == "tree_vn_toe3_spherical_canopy" and is_equal_approx(float(ov[1]), 290.0): vis_tree_ok = true

	var tex_ok: bool = false; var tex_sz: Vector2i = Vector2i.ZERO
	if ResourceLoader.exists(TEX_MICRO_NORMAL):
		var tres: Resource = ResourceLoader.load(TEX_MICRO_NORMAL)
		if tres is Texture2D:
			var t2d: Texture2D = tres as Texture2D
			tex_sz = Vector2i(t2d.get_width(), t2d.get_height())
			tex_ok = (tex_sz == Vector2i(256, 256))

	_check(
		"Check 1: Catalog & Asset Presence (5 TOE3 GLBs + 256x256 vn_detail_micro_normal.png + catalog rules)",
		missing_keys.is_empty() and failed_loads.is_empty() and kw_ok and vis_kit_ok and vis_tree_ok and tex_ok,
		"missing=%s loads=%s kw=%s vis=%s/%s tex=%s(%dx%d)" % [
			str(missing_keys), str(failed_loads), str(kw_ok), str(vis_kit_ok), str(vis_tree_ok), str(tex_ok), tex_sz.x, tex_sz.y
		]
	)


func _run_check_2_spherical_normals() -> void:
	var tree_path: String = str(EXPECTED_TOE3_GLBS["tree_vn_toe3_spherical_canopy"])
	var mean_dot: float = -1.0; var valid_n: int = 0; var scnt: Array[int] = [0]
	if ResourceLoader.exists(tree_path):
		var res: Resource = ResourceLoader.load(tree_path)
		if res is PackedScene:
			var inst: Node = (res as PackedScene).instantiate()
			if inst != null:
				var verts: PackedVector3Array = PackedVector3Array(); var norms: PackedVector3Array = PackedVector3Array()
				_collect_foliage_verts_normals(inst, Transform3D.IDENTITY, verts, norms, scnt)
				inst.free()
				if verts.size() > 0:
					var c_sum: Vector3 = Vector3.ZERO
					for v: Vector3 in verts: c_sum += v
					var centroid: Vector3 = c_sum / float(verts.size()); var dot_sum: float = 0.0
					for i: int in range(verts.size()):
						var d: Vector3 = verts[i] - centroid
						if d.length_squared() > 1e-6:
							dot_sum += norms[i].dot(d.normalized()); valid_n += 1
					if valid_n > 0: mean_dot = dot_sum / float(valid_n)
	print("  [INFO] Spherical canopy normals: foliage_surfs=%d verts=%d mean_radial_dot=%.4f" % [scnt[0], valid_n, mean_dot])
	_check(
		"Check 2: Spherical normals on tree_vn_toe3_spherical_canopy (mean radial dot >= 0.60)",
		scnt[0] > 0 and valid_n > 0 and mean_dot >= 0.60,
		"surfs=%d verts=%d mean_dot=%.4f" % [scnt[0], valid_n, mean_dot]
	)


func _run_checks_3_and_4_batcher() -> void:
	var host: Node3D = Node3D.new(); host.name = "Toe3BatcherTestHost"; root.add_child(host)
	var rg: _RoadGraph = _RoadGraph.new(); var dem: _DemMesher = _DemMesher.new()
	var road_mats: _Mats = _Mats.new(); road_mats.init_shared_materials()
	var batcher: _Batcher = _Batcher.new()

	var fol_items: Array = []
	for i: int in range(FOLIAGE_TINTS.size()):
		fol_items.append({
			"asset_type": "tree_vn_toe3_spherical_canopy",
			"pos": [10.0 + float(i) * 8.0, 6.0, 12.0], "yaw_rad": float(i) * 0.65, "tint_rgb": FOLIAGE_TINTS[i],
		})
	fol_items.append({"asset_type": "tree_vn_oil_shade", "pos": [14.0, 6.0, 32.0], "yaw_rad": 0.0})
	fol_items.append({"asset_type": "tree_vn_oil_shade", "pos": [24.0, 6.0, 32.0], "yaw_rad": 1.1})
	var bldg_items: Array = [
		{"asset_type": "kit_toe3_facade_wall_4m", "pos": [12.0, 6.0, 22.0], "yaw_rad": 0.0, "tint_rgb": BLDG_TINT_A},
		{"asset_type": "kit_toe3_facade_wall_4m", "pos": [16.0, 6.0, 22.0], "yaw_rad": 0.0, "tint_rgb": BLDG_TINT_B},
		{"asset_type": "kit_toe3_roof_tin_gable", "pos": [14.0, 9.5, 22.0], "yaw_rad": 0.0, "tint_rgb": BLDG_TINT_A},
		{"asset_type": "kit_toe3_balcony_rail", "pos": [12.0, 9.2, 24.0], "yaw_rad": 0.0, "tint_rgb": BLDG_TINT_B},
	]
	batcher.build_sector_assets(host, {"foliage": fol_items, "buildings": bldg_items}, rg, dem, road_mats, PackedVector3Array(), {})

	var mms: Array[MultiMeshInstance3D] = []
	_collect_multimeshes(host, mms)
	var t_cnt: int = 0; var t_use_col: bool = true; var t_vcol_mat: bool = true; var t_surfs: int = 0
	var t_colors: Dictionary = {}; var t_rng_ok: bool = true; var fol_detail_off: bool = true
	var oil_cnt: int = 0; var oil_untinted_ok: bool = true
	var b_cnt: int = 0; var b_use_col: bool = true; var b_vcol_mat: bool = true; var b_colors: Dictionary = {}
	var wall_uv1_skipped: bool = true

	for mmi: MultiMeshInstance3D in mms:
		var mm: MultiMesh = mmi.multimesh
		if mm == null or mm.mesh == null: continue
		if mmi.name.begins_with("MM_tree_vn_toe3_spherical_canopy_"):
			t_cnt += mm.instance_count
			t_use_col = t_use_col and mm.use_colors and mmi.has_meta("bsvn_mm_colors")
			for c: Color in (mmi.get_meta("bsvn_mm_colors", PackedColorArray()) as PackedColorArray):
				t_colors[_color_key(c)] = true
				if c.r < 0.719 or c.r > 1.181 or c.g < 0.719 or c.g > 1.181 or c.b < 0.719 or c.b > 1.181: t_rng_ok = false
			for si: int in range(mm.mesh.get_surface_count()):
				var sm: Material = mm.mesh.surface_get_material(si)
				if sm is BaseMaterial3D:
					var bm: BaseMaterial3D = sm as BaseMaterial3D
					t_surfs += 1
					if not bm.vertex_color_use_as_albedo: t_vcol_mat = false
					if bm.detail_enabled: fol_detail_off = false
		elif mmi.name.begins_with("MM_tree_vn_oil_shade_"):
			oil_cnt += mm.instance_count
			if mm.use_colors or mmi.has_meta("bsvn_mm_colors"): oil_untinted_ok = false
			for si: int in range(mm.mesh.get_surface_count()):
				var sm: Material = mm.mesh.surface_get_material(si)
				if sm is BaseMaterial3D and (sm as BaseMaterial3D).detail_enabled: fol_detail_off = false
		elif mmi.name.begins_with("MM_kit_toe3_"):
			b_cnt += mm.instance_count
			b_use_col = b_use_col and mm.use_colors and mmi.has_meta("bsvn_mm_colors")
			for c: Color in (mmi.get_meta("bsvn_mm_colors", PackedColorArray()) as PackedColorArray): b_colors[_color_key(c)] = true
			for si: int in range(mm.mesh.get_surface_count()):
				var sm: Material = mm.mesh.surface_get_material(si)
				if sm is BaseMaterial3D:
					var bm: BaseMaterial3D = sm as BaseMaterial3D
					var sn: String = (mm.mesh as ArrayMesh).surface_get_name(si) if mm.mesh is ArrayMesh else ""
					var ml: String = (bm.resource_name + " " + sn).to_lower()
					var is_glass: bool = ml.contains("glass") or ml.contains("window") or ml.contains("glaze")
					if not is_glass and not bm.vertex_color_use_as_albedo: b_vcol_mat = false
					if mmi.name.begins_with("MM_kit_toe3_facade_wall_4m_") and bm is StandardMaterial3D:
						var std: StandardMaterial3D = bm as StandardMaterial3D
						if std.albedo_texture != null and (mm.mesh.surface_get_format(si) & Mesh.ARRAY_FORMAT_TEX_UV2) == 0 and std.detail_enabled:
							wall_uv1_skipped = false

	var col_body: StaticBody3D = host.find_child("SectorPropsCollision", true, false) as StaticBody3D
	var col_cnt: int = col_body.get_child_count() if col_body != null else -1
	_check(
		"Check 3: MultiMesh tint_rgb on foliage (6 distinct greens) & modular kit_toe3 (2 tints), untinted oil_shade unchanged",
		t_cnt == 6 and t_use_col and t_surfs > 0 and t_vcol_mat and t_colors.size() == 6 and t_rng_ok
		and b_cnt == 4 and b_use_col and b_vcol_mat and b_colors.size() == 2
		and oil_cnt == 2 and oil_untinted_ok and col_cnt == 10,
		"tree=%d(col=%s,vmat=%s,s=%d,uniq=%d,rng=%s) bldg=%d(col=%s,vmat=%s,uniq=%d) oil=%d(untint=%s) cols=%d" % [
			t_cnt, str(t_use_col), str(t_vcol_mat), t_surfs, t_colors.size(), str(t_rng_ok),
			b_cnt, str(b_use_col), str(b_vcol_mat), b_colors.size(), oil_cnt, str(oil_untinted_ok), col_cnt
		]
	)

	var dummy_tex: ImageTexture = ImageTexture.create_from_image(Image.create(4, 4, false, Image.FORMAT_RGB8))
	var uv2_mesh: ArrayMesh = ArrayMesh.new()
	var st_u2: SurfaceTool = SurfaceTool.new(); st_u2.begin(Mesh.PRIMITIVE_TRIANGLES)
	for vi: int in range(3):
		var vpos: Vector3 = [Vector3.ZERO, Vector3.RIGHT, Vector3.UP][vi]
		st_u2.set_uv(Vector2(float(vi & 1), float(vi >> 1))); st_u2.set_uv2(Vector2(float(vi & 1), float(vi >> 1))); st_u2.add_vertex(vpos)
	st_u2.commit(uv2_mesh)
	var m_u2: StandardMaterial3D = StandardMaterial3D.new(); m_u2.albedo_texture = dummy_tex; m_u2.normal_scale = 0.75
	uv2_mesh.surface_set_material(0, m_u2)
	var u2_bound: int = batcher.apply_shared_detail_normal(uv2_mesh)
	var rm_u2: StandardMaterial3D = uv2_mesh.surface_get_material(0) as StandardMaterial3D
	var uv2_detail_sz: Vector2i = Vector2i(rm_u2.detail_normal.get_width(), rm_u2.detail_normal.get_height()) if (rm_u2 != null and rm_u2.detail_normal != null) else Vector2i.ZERO
	var uv2_ok: bool = u2_bound == 1 and rm_u2 != null and rm_u2.detail_enabled and rm_u2.detail_uv_layer == BaseMaterial3D.DETAIL_UV_2 and rm_u2.normal_scale <= 0.451 and uv2_detail_sz == Vector2i(256, 256)

	var untex_mesh: ArrayMesh = ArrayMesh.new()
	var st_ut: SurfaceTool = SurfaceTool.new(); st_ut.begin(Mesh.PRIMITIVE_TRIANGLES)
	st_ut.add_vertex(Vector3.ZERO); st_ut.add_vertex(Vector3.RIGHT); st_ut.add_vertex(Vector3.UP)
	st_ut.commit(untex_mesh); untex_mesh.surface_set_material(0, StandardMaterial3D.new())
	var ut_bound: int = batcher.apply_shared_detail_normal(untex_mesh)
	var rm_ut: StandardMaterial3D = untex_mesh.surface_get_material(0) as StandardMaterial3D
	var untex_ok: bool = ut_bound == 1 and rm_ut != null and rm_ut.detail_enabled and rm_ut.detail_uv_layer == BaseMaterial3D.DETAIL_UV_1

	var guard_mesh: ArrayMesh = ArrayMesh.new()
	for gi: int in range(2):
		var st: SurfaceTool = SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
		st.add_vertex(Vector3.ZERO); st.add_vertex(Vector3.RIGHT); st.add_vertex(Vector3.UP)
		st.commit(guard_mesh)
		var gm: StandardMaterial3D = StandardMaterial3D.new()
		if gi == 0: gm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR
		else: gm.emission_enabled = true
		guard_mesh.surface_set_material(gi, gm)
	var guard_bound: int = batcher.apply_shared_detail_normal(guard_mesh)
	_check(
		"Check 4: Rev 6.4 UV2-gated 256x256 micro-detail normal (UV1 atlas skipped, UV2->DETAIL_UV_2, untextured->DETAIL_UV_1, foliage/lamp excluded)",
		wall_uv1_skipped and uv2_ok and untex_ok and fol_detail_off and guard_bound == 0,
		"uv1_skip=%s uv2=%s(%dx%d) untex=%s fol_off=%s guard_bound=%d" % [
			str(wall_uv1_skipped), str(uv2_ok), uv2_detail_sz.x, uv2_detail_sz.y, str(untex_ok), str(fol_detail_off), guard_bound
		]
	)

	root.remove_child(host); host.free()
	batcher.clear(); road_mats.clear_materials(); dem.clear(); rg.clear()


func _run_check_5_dlc_contract() -> void:
	var manifest_ok: bool = false; var man_diag: String = "missing dlc_manifest.json"
	if FileAccess.file_exists(DLC_MANIFEST_PATH):
		var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(DLC_MANIFEST_PATH))
		if parsed is Dictionary:
			var md: Dictionary = parsed as Dictionary
			var rt01: Dictionary = {}
			for pv: Variant in (md.get("packs", []) as Array):
				if pv is Dictionary and str((pv as Dictionary).get("id", "")) == "pack_rt01_saigon_dalat":
					rt01 = pv as Dictionary; break
			var sha: String = str(rt01.get("sha256", "")); var bsz: int = int(rt01.get("bytes", 0))
			var max_b: int = int(md.get("max_pack_bytes", 1932735283))
			var rver: String = str(rt01.get("version", ""))
			manifest_ok = (
				bool(md.get("asset_only", false)) and not rt01.is_empty()
				and (rver == "0.2.28" or rver == "0.2.27" or rver == "0.2.26" or rver == "0.2.25" or rver == "0.2.24" or rver == "0.2.23" or rver == "0.2.22" or rver == "0.2.21" or rver == "0.2.20" or rver == "0.2.19" or rver == "0.2.18" or rver == "0.2.17" or rver == "0.2.16" or rver == "0.2.15" or rver == "0.2.14" or rver == "0.2.13" or rver == "0.2.12" or rver == "0.2.11" or rver == "0.2.10" or rver == "0.2.9" or rver == "0.2.8" or rver == "0.2.7" or rver == "0.2.6") and not str(rt01.get("min_base_version", "")).is_empty()
				and sha.length() == 64 and bsz > 0 and bsz <= max_b
				and str(rt01.get("url_stage_a", "")).begins_with("https://")
			)
			man_diag = "ver=%s bytes=%d sha=%d" % [rver, bsz, sha.length()]

	var pck_ok: bool = true; var pck_diag: String = "absent(CI-ok)"
	var pck_abs: String = ProjectSettings.globalize_path(DLC_PCK_PATH)
	if FileAccess.file_exists(pck_abs):
		var f: FileAccess = FileAccess.open(pck_abs, FileAccess.READ)
		if f != null:
			var fsz: int = f.get_length(); var magic: String = f.get_buffer(4).get_string_from_ascii(); f.close()
			pck_ok = (fsz > 0 and fsz < DLC_MOBILE_MAX_BYTES and magic == "GDPC")
			pck_diag = "%.2fMB(<250MB) magic=%s" % [float(fsz) / 1048576.0, magic]
		else:
			pck_ok = false; pck_diag = "open_failed"
	print("  [INFO] DLC contract: manifest(%s) | pck(%s)" % [man_diag, pck_diag])
	_check(
		"Check 5: Mobile-only DLC .pck runtime contract (<250 MB + GDPC magic if present; valid dlc_manifest.json)",
		manifest_ok and pck_ok,
		"manifest=%s(%s) pck=%s(%s)" % [str(manifest_ok), man_diag, str(pck_ok), pck_diag]
	)


func _capture_shot(cam: Camera3D, eye: Vector3, target: Vector3, out_path: String) -> bool:
	cam.look_at_from_position(eye, target, Vector3.UP)
	for _f: int in range(6): await process_frame
	await RenderingServer.frame_post_draw
	var img: Image = root.get_texture().get_image()
	if img == null or img.save_png(out_path) != OK: return false
	return FileAccess.file_exists(out_path) and FileAccess.get_file_as_bytes(out_path).size() > 10240


func _run_vulkan_diorama_capture(capture_dir: String) -> bool:
	DirAccess.make_dir_recursive_absolute(capture_dir)
	root.size = Vector2i(1280, 720)
	await process_frame

	var diorama: Node3D = Node3D.new(); diorama.name = "Toe3ShowcaseDiorama"; root.add_child(diorama)
	var we: WorldEnvironment = WorldEnvironment.new(); var env: Environment = Environment.new()
	var sky: Sky = Sky.new(); var psky: ProceduralSkyMaterial = ProceduralSkyMaterial.new()
	psky.sky_top_color = Color(0.16, 0.44, 0.82); psky.sky_horizon_color = Color(0.62, 0.78, 0.94)
	psky.ground_bottom_color = Color(0.24, 0.25, 0.23); psky.ground_horizon_color = Color(0.50, 0.54, 0.56)
	sky.sky_material = psky; env.background_mode = Environment.BG_SKY; env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY; env.ambient_light_energy = 0.35
	env.tonemap_mode = Environment.TONE_MAPPER_AGX; env.adjustment_enabled = true
	env.adjustment_contrast = 1.08; env.adjustment_saturation = 1.08
	we.environment = env; diorama.add_child(we)

	var sun: DirectionalLight3D = DirectionalLight3D.new()
	sun.light_energy = 2.15; sun.light_color = Color(1.0, 0.96, 0.90); sun.shadow_enabled = true
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
	sun.directional_shadow_max_distance = 80.0; sun.rotation_degrees = Vector3(-38.0, -34.0, 0.0)
	diorama.add_child(sun)

	var pad: MeshInstance3D = MeshInstance3D.new(); var pad_mesh: BoxMesh = BoxMesh.new()
	pad_mesh.size = Vector3(64.0, 0.2, 48.0); pad.mesh = pad_mesh; pad.position = Vector3(16.0, -0.1, 14.0)
	var pad_mat: StandardMaterial3D = StandardMaterial3D.new()
	pad_mat.albedo_color = Color(0.66, 0.65, 0.62); pad_mat.roughness = 0.90
	pad.material_override = pad_mat; diorama.add_child(pad)

	var wall_aabb: AABB = _measure_glb_aabb(str(EXPECTED_TOE3_GLBS["kit_toe3_facade_wall_4m"]), AABB(Vector3(-2, 0, -0.3), Vector3(4, 3.5, 0.6)))
	var wall_w: float = clampf(wall_aabb.size.x, 3.6, 4.4); var wall_h: float = clampf(wall_aabb.size.y, 3.0, 4.0)
	var wall_fz: float = wall_aabb.position.z + wall_aabb.size.z
	var x0: float = 12.0; var x1: float = x0 + wall_w; var bz: float = 10.0
	var bldgs: Array = [
		{"asset_type": "kit_toe3_facade_wall_4m", "pos": [x0, 0.0, bz], "yaw_rad": 0.0, "tint_rgb": BLDG_TINT_A},
		{"asset_type": "kit_toe3_facade_wall_4m", "pos": [x0, wall_h, bz], "yaw_rad": 0.0, "tint_rgb": BLDG_TINT_A},
		{"asset_type": "kit_toe3_facade_wall_4m", "pos": [x1, 0.0, bz], "yaw_rad": 0.0, "tint_rgb": BLDG_TINT_B},
		{"asset_type": "kit_toe3_facade_wall_4m", "pos": [x1, wall_h, bz], "yaw_rad": 0.0, "tint_rgb": BLDG_TINT_B},
		{"asset_type": "kit_toe3_awning_corrugated", "pos": [x0, 0.0, bz + wall_fz + 0.15], "yaw_rad": 0.0, "tint_rgb": [1.06, 0.90, 0.86]},
		{"asset_type": "kit_toe3_awning_corrugated", "pos": [x1, 0.0, bz + wall_fz + 0.15], "yaw_rad": 0.0, "tint_rgb": [0.84, 0.94, 1.06]},
		{"asset_type": "kit_toe3_balcony_rail", "pos": [x0, wall_h, bz + wall_fz + 0.12], "yaw_rad": 0.0, "tint_rgb": BLDG_TINT_A},
		{"asset_type": "kit_toe3_balcony_rail", "pos": [x1, wall_h, bz + wall_fz + 0.12], "yaw_rad": 0.0, "tint_rgb": BLDG_TINT_B},
		{"asset_type": "kit_toe3_roof_tin_gable", "pos": [x0, wall_h * 2.0, bz], "yaw_rad": 0.0, "tint_rgb": [1.04, 0.86, 0.82]},
		{"asset_type": "kit_toe3_roof_tin_gable", "pos": [x1, wall_h * 2.0, bz], "yaw_rad": 0.0, "tint_rgb": [0.86, 0.92, 1.02]},
	]
	var trees: Array = []
	for ts_v: Variant in [
		[4.5, 13.5, 0.92, 0.2, [0.74, 0.90, 0.72]], [8.0, 15.5, 1.04, 1.3, [0.84, 0.98, 0.76]],
		[20.2, 14.5, 1.08, 2.1, [0.95, 1.04, 0.80]], [24.5, 12.8, 0.96, 3.0, [1.04, 1.10, 0.84]],
		[28.5, 14.8, 1.12, 4.1, [1.14, 1.16, 0.88]],
	]:
		var ts: Array = ts_v as Array
		trees.append({"asset_type": "tree_vn_toe3_spherical_canopy", "pos": [float(ts[0]), 0.0, float(ts[1])], "scale": float(ts[2]), "yaw_rad": float(ts[3]), "tint_rgb": ts[4]})

	var rg: _RoadGraph = _RoadGraph.new(); var dem: _DemMesher = _DemMesher.new()
	var road_mats: _Mats = _Mats.new(); road_mats.init_shared_materials()
	var batcher: _Batcher = _Batcher.new()
	batcher.build_sector_assets(diorama, {"buildings": bldgs, "foliage": trees}, rg, dem, road_mats, PackedVector3Array(), {})

	var cam: Camera3D = Camera3D.new(); cam.fov = 48.0; cam.current = true; diorama.add_child(cam)
	var ok1: bool = await _capture_shot(cam, Vector3(16.0, 5.4, 27.5), Vector3(15.5, 3.6, 11.0), capture_dir.path_join("toe3_diorama_overview.png"))
	var ok2: bool = await _capture_shot(cam, Vector3(22.5, 4.2, 20.0), Vector3(17.5, 3.4, 12.2), capture_dir.path_join("toe3_foliage_closeup.png"))
	print("  [INFO] Live Vulkan TOE3 diorama captured: overview=%s closeup=%s dir=%s" % [str(ok1), str(ok2), capture_dir])

	root.remove_child(diorama); diorama.free()
	batcher.clear(); road_mats.clear_materials(); dem.clear(); rg.clear()
	return ok1 and ok2


func _run_suite() -> void:
	print("=== BSVN V0.2.6 TOE3 & DLC PIPELINE TEST ===")
	await process_frame
	var is_headless: bool = DisplayServer.get_name().to_lower().contains("headless")
	var capture_dir: String = _parse_capture_dir()
	var orphans_before: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))

	_run_check_1_catalog_and_assets()
	_run_check_2_spherical_normals()
	_run_checks_3_and_4_batcher()
	_run_check_5_dlc_contract()

	var capture_ok: bool = true; var capture_mode: String = "skipped"
	if not capture_dir.is_empty() and not is_headless:
		capture_mode = "captured"
		capture_ok = await _run_vulkan_diorama_capture(capture_dir)

	for _df: int in range(4): await process_frame
	var orphans_after: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	var orphan_delta: int = orphans_after - orphans_before
	_check(
		"Check 6: Live Vulkan visual showcase (%s) & zero orphan node leaks" % capture_mode,
		capture_ok and orphan_delta == 0,
		"capture=%s before=%d after=%d delta=%d" % [str(capture_ok), orphans_before, orphans_after, orphan_delta]
	)

	print("=== BSVN V0.2.6 TOE3 & DLC PIPELINE SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
	quit(0 if _failed == 0 else 1)
