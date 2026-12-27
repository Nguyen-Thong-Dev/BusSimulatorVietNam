extends RefCounted

# Chunk-Local MultiMeshInstance3D Prop Batching, CPU 12-Float Transform Buffer Metadata
# (BUG-V0111-P1-001), Palm Foliage Reinforcement (BUG-V017-002), GLB Extraction & Shared Colliders.

const _GC := preload("res://core/GameConstants.gd")
const _SplineMath := preload("res://world/road/RoadSplineMath.gd")
const _Mats := preload("res://world/road/RoadMaterialsFactory.gd")
const _Mesher := preload("res://world/road/RoadSurfaceMesher.gd")
const _CurbsTerrain := preload("res://world/road/RoadCurbsTerrain.gd")
const _Guardrails := preload("res://world/road/RoadGuardrailsSigns.gd")
const _LampPools := preload("res://world/map/SectorLampPoolBuilder.gd")

var _shared_prop_shapes: Dictionary = {}


func clear() -> void:
	_shared_prop_shapes.clear()


func build_instanced_props(
	spline: _SplineMath,
	mats: _Mats,
	curbs_terrain: _CurbsTerrain,
	guardrails_signs: _Guardrails,
	ctx: Dictionary,
	props_data: Array[Dictionary]
) -> void:
	if props_data.is_empty():
		return

	var total_chunks: int = _GC.ROUTE_TOTAL_SUBCHUNKS
	var grouped: Dictionary = {}
	for p: Dictionary in props_data:
		var ptype: String = str(p.get("prop_type", "")).strip_edges()
		if ptype.is_empty():
			continue
		if not grouped.has(ptype):
			grouped[ptype] = []
		(grouped[ptype] as Array).append(p)

	var world_root: Node3D = ctx["world_root"] as Node3D
	var subchunk_roots: Array = ctx["subchunk_roots"] as Array
	var stats: Dictionary = ctx["build_stats"] as Dictionary

	var props_root: Node3D = Node3D.new()
	props_root.name = "InstancedProps"
	world_root.add_child(props_root)

	var col_body: StaticBody3D = StaticBody3D.new()
	col_body.name = "PropsCollision"
	col_body.collision_layer = _GC.LAYER_STATIC_PROPS
	col_body.collision_mask = 0
	props_root.add_child(col_body)

	_shared_prop_shapes.clear()
	var total_instances: int = 0
	var total_multimeshes: int = 0
	var lamp_transforms: Array[Transform3D] = []
	var lamp_s_list: PackedFloat32Array = PackedFloat32Array()

	for ptype_var: Variant in grouped.keys():
		var ptype: String = str(ptype_var)
		var items: Array = grouped[ptype] as Array
		if items.is_empty():
			continue

		var prop_mesh: Mesh = _load_or_build_prop_mesh(ptype, mats)
		if prop_mesh == null:
			continue
		if ptype == "street_lamp" or ptype == "terminal_canopy":
			mats.bind_lamp_emissive_to_prop_mesh(prop_mesh)

		var prop_aabb: AABB = prop_mesh.get_aabb()
		if prop_aabb.size.length_squared() <= 1e-6:
			prop_aabb = AABB(Vector3(-0.5, 0.0, -0.5), Vector3(1.0, 2.0, 1.0))

		var chunk_xforms: Array = []
		chunk_xforms.resize(total_chunks)
		for ci: int in range(total_chunks):
			chunk_xforms[ci] = []

		for idx: int in range(items.size()):
			var item: Dictionary = items[idx] as Dictionary
			var s_m: float = float(item.get("s_m", 0.0))
			var lat_m: float = float(item.get("lateral_m", 0.0))
			var yaw_deg: float = float(item.get("yaw_offset_deg", 0.0))

			var xform: Transform3D = _compute_prop_transform(spline, curbs_terrain, ptype, s_m, lat_m, yaw_deg)
			var chunk_idx: int = spline.get_subchunk_index_at_s(s_m)
			(chunk_xforms[chunk_idx] as Array).append(xform)
			_add_prop_collider(col_body, ptype, xform, prop_aabb)

			if ptype == "street_lamp":
				lamp_transforms.append(xform)
				lamp_s_list.append(s_m)

		var vis_range: float = _get_prop_visibility_range_end(ptype)
		var shadow_mode: GeometryInstance3D.ShadowCastingSetting = (
			GeometryInstance3D.SHADOW_CASTING_SETTING_ON
			if (ptype == "palm_tree" or ptype == "terminal_canopy")
			else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		)
		var surf_cnt: int = maxi(1, prop_mesh.get_surface_count())

		for ci: int in range(total_chunks):
			var xf_list: Array = chunk_xforms[ci] as Array
			if xf_list.is_empty():
				continue

			var inst_cnt: int = xf_list.size()
			var packed_buf: PackedFloat32Array = PackedFloat32Array()
			packed_buf.resize(inst_cnt * 12)
			var chunk_prop_aabb: AABB = AABB()
			var has_chunk_prop_aabb: bool = false

			for inst_i: int in range(inst_cnt):
				var xf: Transform3D = xf_list[inst_i] as Transform3D
				var base_off: int = inst_i * 12
				# Godot 4 MultiMesh TRANSFORM_3D 3x4 row-major buffer layout
				packed_buf[base_off + 0] = xf.basis.x.x
				packed_buf[base_off + 1] = xf.basis.y.x
				packed_buf[base_off + 2] = xf.basis.z.x
				packed_buf[base_off + 3] = xf.origin.x
				packed_buf[base_off + 4] = xf.basis.x.y
				packed_buf[base_off + 5] = xf.basis.y.y
				packed_buf[base_off + 6] = xf.basis.z.y
				packed_buf[base_off + 7] = xf.origin.y
				packed_buf[base_off + 8] = xf.basis.x.z
				packed_buf[base_off + 9] = xf.basis.y.z
				packed_buf[base_off + 10] = xf.basis.z.z
				packed_buf[base_off + 11] = xf.origin.z

				for corner_i: int in range(8):
					var world_corner: Vector3 = xf * prop_aabb.get_endpoint(corner_i)
					if not has_chunk_prop_aabb:
						chunk_prop_aabb = AABB(world_corner, Vector3.ZERO)
						has_chunk_prop_aabb = true
					else:
						chunk_prop_aabb = chunk_prop_aabb.expand(world_corner)

			chunk_prop_aabb = chunk_prop_aabb.grow(0.5)

			var mm: MultiMesh = MultiMesh.new()
			mm.transform_format = MultiMesh.TRANSFORM_3D
			mm.mesh = prop_mesh
			mm.instance_count = inst_cnt
			mm.buffer = packed_buf
			mm.custom_aabb = chunk_prop_aabb

			var mmi: MultiMeshInstance3D = MultiMeshInstance3D.new()
			mmi.name = "MM_%s_c%d" % [ptype, ci]
			mmi.multimesh = mm
			_Mats.configure_geometry_lod(mmi, vis_range, shadow_mode)
			mmi.set_meta("bsvn_prop_type", ptype)
			# Persist CPU transform buffer & custom AABB for --headless bake parity (BUG-V0111-P1-001)
			mmi.set_meta("bsvn_mm_buffer", packed_buf)
			mmi.set_meta("bsvn_mm_aabb", chunk_prop_aabb)

			var sc_parent: Node3D = subchunk_roots[ci] as Node3D if ci < subchunk_roots.size() else null
			if sc_parent == null:
				sc_parent = props_root
			sc_parent.add_child(mmi)

			total_instances += inst_cnt
			total_multimeshes += 1
			stats["estimated_world_draw_calls"] = int(stats["estimated_world_draw_calls"]) + surf_cnt

	guardrails_signs.build_pooled_street_lights(props_root, lamp_transforms, lamp_s_list)
	var all_lamp_bulbs: PackedVector3Array = PackedVector3Array()
	all_lamp_bulbs.resize(lamp_transforms.size())
	for li: int in range(lamp_transforms.size()):
		all_lamp_bulbs[li] = lamp_transforms[li] * Vector3(0.0, 8.05, -2.20)
	_LampPools.build_route_lamp_pools(world_root, all_lamp_bulbs, spline, mats, stats)
	stats["prop_instances"] = total_instances
	stats["prop_multimeshes"] = total_multimeshes


func _get_prop_visibility_range_end(ptype: String) -> float:
	if ptype == "terminal_canopy":
		return _Mats.VIS_RANGE_CANOPY_M
	if ptype == "palm_tree" or ptype == "street_lamp":
		return _Mats.VIS_RANGE_TALL_PROPS_M
	if ptype == "slalom_cone" or ptype == "convex_mirror" or ptype.begins_with("qcvn_sign"):
		return _Mats.VIS_RANGE_FINE_DETAILS_M
	return _Mats.VIS_RANGE_EDGE_BARRIERS_M


func _compute_prop_transform(
	spline: _SplineMath,
	curbs_terrain: _CurbsTerrain,
	ptype: String,
	s_m: float,
	lat_m: float,
	yaw_deg: float
) -> Transform3D:
	var smp: Dictionary = spline.get_spline_sample_at_s(s_m)
	var fwd: Vector3 = smp["forward"]
	var flat_fwd: Vector3 = Vector3(fwd.x, 0.0, fwd.z)
	flat_fwd = flat_fwd.normalized() if flat_fwd.length_squared() >= 1e-6 else Vector3(0.0, 0.0, -1.0)
	var flat_right: Vector3 = flat_fwd.cross(Vector3.UP).normalized()

	var ground_pos: Vector3 = curbs_terrain.eval_terrain_point_at_s(spline, s_m, lat_m)
	if ptype == "palm_tree":
		ground_pos.y -= 0.25

	var basis: Basis = Basis(flat_right, Vector3.UP, -flat_fwd).orthonormalized()
	var model_yaw_bias_deg: float = 0.0
	if ptype == "qcvn_sign_steep" or ptype == "qcvn_sign_curve" or ptype == "convex_mirror":
		model_yaw_bias_deg = 180.0
	elif ptype == "street_lamp":
		model_yaw_bias_deg = 90.0
	basis = basis.rotated(Vector3.UP, deg_to_rad(yaw_deg + model_yaw_bias_deg))

	if ptype == "palm_tree":
		var h: float = sin(s_m * 0.37 + lat_m * 1.13)
		var sc: float = lerpf(0.88, 1.16, 0.5 + 0.5 * h)
		var lean: float = h * deg_to_rad(3.5)
		basis = basis.rotated(flat_fwd, lean).scaled(Vector3(sc, sc, sc))

	return Transform3D(basis, ground_pos)


func _get_or_create_prop_cylinder_shape(shape_key: String, radius: float, height: float) -> CylinderShape3D:
	if _shared_prop_shapes.has(shape_key):
		return _shared_prop_shapes[shape_key] as CylinderShape3D
	var cyl: CylinderShape3D = CylinderShape3D.new()
	cyl.radius = radius
	cyl.height = height
	_shared_prop_shapes[shape_key] = cyl
	return cyl


func _add_prop_collider(col_body: StaticBody3D, ptype: String, xform: Transform3D, mesh_aabb: AABB) -> void:
	if ptype == "terminal_canopy":
		var pillar_x: float = maxf(3.65, mesh_aabb.size.x * 0.5 - 0.35)
		var pillar_h: float = 5.20
		var box_shape: BoxShape3D = null
		if _shared_prop_shapes.has("terminal_canopy_pillar"):
			box_shape = _shared_prop_shapes["terminal_canopy_pillar"] as BoxShape3D
		else:
			box_shape = BoxShape3D.new()
			box_shape.size = Vector3(0.58, pillar_h, 0.58)
			_shared_prop_shapes["terminal_canopy_pillar"] = box_shape
		for sx: float in [-pillar_x, pillar_x]:
			for cz: float in [-7.5, -2.5, 2.5, 7.5]:
				var cs: CollisionShape3D = CollisionShape3D.new()
				cs.shape = box_shape
				cs.transform = Transform3D(xform.basis.orthonormalized(), xform * Vector3(sx, pillar_h * 0.5, cz))
				col_body.add_child(cs)
		return

	var shape_key: String = ptype
	var height: float = 2.6
	var radius: float = 0.14
	if ptype == "palm_tree":
		radius = 0.28
		height = 5.2
	elif ptype == "street_lamp":
		radius = 0.15
		height = 6.2
	elif ptype == "slalom_cone":
		radius = 0.20
		height = 0.68
	elif ptype == "qcvn_sign_steep" or ptype == "qcvn_sign_curve" or ptype == "convex_mirror" or ptype.begins_with("qcvn_sign"):
		shape_key = "qcvn_sign"
		radius = 0.08
		height = 2.7
	else:
		return

	var cyl: CylinderShape3D = _get_or_create_prop_cylinder_shape(shape_key, radius, height)
	var cs: CollisionShape3D = CollisionShape3D.new()
	cs.shape = cyl
	cs.transform = Transform3D(Basis.IDENTITY, xform.origin + Vector3(0.0, height * 0.5, 0.0))
	col_body.add_child(cs)


func _load_or_build_prop_mesh(ptype: String, mats: _Mats) -> Mesh:
	var glb_path: String = "res://assets/models/props/prop_%s.glb" % ptype
	var extracted: Mesh = _extract_merged_mesh_from_glb(glb_path)
	if extracted != null:
		return _reinforce_palm_tree_mesh(extracted) if ptype == "palm_tree" else extracted
	if ptype == "palm_tree":
		return _build_fallback_palm_tree()
	return _Guardrails.build_fallback_sign_or_structure_mesh(ptype, mats.mat_lamp_emissive)


func _reinforce_palm_tree_mesh(src_mesh: Mesh) -> Mesh:
	# BUG-V017-002 runtime reinforcement: strip auto-generated LODs so palm fronds never decimate
	# away at 50-220m, and enforce double-sided alpha-scissor threshold <= 0.22 without mutating
	# shared cached GLB materials.
	var scount: int = src_mesh.get_surface_count()
	if scount <= 0:
		return src_mesh

	var clean_mesh: ArrayMesh = ArrayMesh.new()
	var dup_mat_cache: Dictionary = {}
	var src_arr_mesh: ArrayMesh = src_mesh as ArrayMesh

	for si: int in range(scount):
		var arrays: Array = src_mesh.surface_get_arrays(si)
		if arrays.is_empty():
			continue
		var prim: Mesh.PrimitiveType = src_mesh.surface_get_primitive_type(si)
		var new_si: int = clean_mesh.get_surface_count()
		clean_mesh.add_surface_from_arrays(prim, arrays)
		if src_arr_mesh != null:
			var sname: String = src_arr_mesh.surface_get_name(si)
			if not sname.is_empty():
				clean_mesh.surface_set_name(new_si, sname)

		var mat: Material = src_mesh.surface_get_material(si)
		if mat is BaseMaterial3D:
			var bm: BaseMaterial3D = mat as BaseMaterial3D
			if bm.transparency == BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR:
				var mat_id: int = bm.get_instance_id()
				if not dup_mat_cache.has(mat_id):
					var dup_mat: BaseMaterial3D = bm.duplicate() as BaseMaterial3D
					if dup_mat != null:
						dup_mat.alpha_scissor_threshold = minf(dup_mat.alpha_scissor_threshold, 0.22)
						dup_mat.cull_mode = BaseMaterial3D.CULL_DISABLED
						dup_mat_cache[mat_id] = dup_mat
					else:
						dup_mat_cache[mat_id] = bm
				mat = dup_mat_cache[mat_id] as Material
		if mat != null:
			clean_mesh.surface_set_material(new_si, mat)

	return clean_mesh if clean_mesh.get_surface_count() > 0 else src_mesh


func _extract_merged_mesh_from_glb(glb_path: String) -> Mesh:
	if not ResourceLoader.exists(glb_path):
		return null
	var packed: Resource = ResourceLoader.load(glb_path)
	if not (packed is PackedScene):
		return null
	var root: Node = (packed as PackedScene).instantiate()
	if root == null:
		return null

	var mesh_entries: Array[Dictionary] = []
	_collect_glb_meshes(root, Transform3D.IDENTITY, mesh_entries)
	if mesh_entries.is_empty():
		root.free()
		return null

	if mesh_entries.size() == 1:
		var single_xf: Transform3D = mesh_entries[0]["xform"]
		var single_mesh: Mesh = mesh_entries[0]["mesh"]
		var single_mats: Array = mesh_entries[0]["materials"]
		if single_xf.is_equal_approx(Transform3D.IDENTITY):
			var dup_mesh: Mesh = single_mesh.duplicate() as Mesh
			if dup_mesh != null:
				for si: int in range(dup_mesh.get_surface_count()):
					if dup_mesh.surface_get_material(si) == null and si < single_mats.size() and single_mats[si] != null:
						dup_mesh.surface_set_material(si, single_mats[si] as Material)
				root.free()
				return dup_mesh

	var surf_tools: Dictionary = {}
	var surf_mats: Dictionary = {}
	var surf_keys: Array[String] = []

	for entry: Dictionary in mesh_entries:
		var src_mesh: Mesh = entry["mesh"]
		var xf: Transform3D = entry["xform"]
		var mats: Array = entry["materials"]
		for si: int in range(src_mesh.get_surface_count()):
			if src_mesh.surface_get_primitive_type(si) != Mesh.PRIMITIVE_TRIANGLES:
				continue
			var mat: Material = mats[si] as Material
			var mat_id: int = mat.get_instance_id() if mat != null else 0
			var fmt: int = src_mesh.surface_get_format(si)
			var key: String = "%d_%d" % [mat_id, fmt]
			if not surf_tools.has(key):
				var st: SurfaceTool = SurfaceTool.new()
				st.begin(Mesh.PRIMITIVE_TRIANGLES)
				surf_tools[key] = st
				surf_mats[key] = mat
				surf_keys.append(key)
			(surf_tools[key] as SurfaceTool).append_from(src_mesh, si, xf)

	var combined: ArrayMesh = ArrayMesh.new()
	for key: String in surf_keys:
		var st: SurfaceTool = surf_tools[key] as SurfaceTool
		st.index()
		var prev_count: int = combined.get_surface_count()
		st.commit(combined)
		if combined.get_surface_count() > prev_count and surf_mats[key] != null:
			combined.surface_set_material(prev_count, surf_mats[key] as Material)

	root.free()
	return combined if combined.get_surface_count() > 0 else null


func _collect_glb_meshes(node: Node, parent_xf: Transform3D, out_list: Array[Dictionary]) -> void:
	var local_xf: Transform3D = parent_xf * (node as Node3D).transform if node is Node3D else parent_xf
	if node is MeshInstance3D:
		var mi: MeshInstance3D = node as MeshInstance3D
		if mi.mesh != null and mi.mesh.get_surface_count() > 0:
			var mats: Array = []
			for si: int in range(mi.mesh.get_surface_count()):
				mats.append(mi.get_active_material(si))
			out_list.append({"mesh": mi.mesh, "xform": local_xf, "materials": mats})
	for child: Node in node.get_children():
		_collect_glb_meshes(child, local_xf, out_list)


func _build_fallback_palm_tree() -> ArrayMesh:
	var mesh: ArrayMesh = ArrayMesh.new()
	var st_trunk: SurfaceTool = SurfaceTool.new()
	st_trunk.begin(Mesh.PRIMITIVE_TRIANGLES)
	var col_bark: Color = Color(0.46, 0.36, 0.26, 1.0)
	var segs: int = 6
	var sides: int = 6
	var prev_ring: PackedVector3Array = PackedVector3Array()
	for s_i: int in range(segs + 1):
		var t: float = float(s_i) / float(segs)
		var y: float = t * 7.6
		var curve_x: float = sin(t * PI * 0.65) * 0.55
		var rad: float = lerpf(0.26, 0.12, t)
		var ring: PackedVector3Array = PackedVector3Array()
		ring.resize(sides)
		for k: int in range(sides):
			var ang: float = TAU * float(k) / float(sides)
			ring[k] = Vector3(curve_x + cos(ang) * rad, y, sin(ang) * rad)
		if s_i > 0:
			for k: int in range(sides):
				var kn: int = (k + 1) % sides
				var out_n: Vector3 = ((ring[k] + ring[kn]) * 0.5 - Vector3(curve_x, y, 0.0)).normalized()
				_Mesher.add_quad_oriented(st_trunk, prev_ring[k], ring[k], ring[kn], prev_ring[kn], Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, col_bark, col_bark, col_bark, col_bark, out_n)
		prev_ring = ring
	st_trunk.index()
	st_trunk.generate_normals()
	st_trunk.commit(mesh)
	mesh.surface_set_material(0, _Mats.make_simple_mat(Color(1.0, 1.0, 1.0), 0.90, 0.0, false))

	var st_leaf: SurfaceTool = SurfaceTool.new()
	st_leaf.begin(Mesh.PRIMITIVE_TRIANGLES)
	var crown: Vector3 = Vector3(sin(PI * 0.65) * 0.55, 7.55, 0.0)
	var col_frond_base: Color = Color(0.20, 0.48, 0.16, 1.0)
	var col_frond_tip: Color = Color(0.32, 0.60, 0.20, 1.0)
	for f_i: int in range(7):
		var ang: float = TAU * float(f_i) / 7.0 + 0.25
		var dir: Vector3 = Vector3(cos(ang), 0.0, sin(ang))
		var side: Vector3 = Vector3(-dir.z, 0.0, dir.x)
		var p0: Vector3 = crown
		var p1: Vector3 = crown + dir * 1.45 + Vector3(0.0, 0.65, 0.0)
		var p2: Vector3 = crown + dir * 2.95 + Vector3(0.0, -0.35, 0.0)
		var p3: Vector3 = crown + dir * 3.65 + Vector3(0.0, -1.25, 0.0)
		_Mesher.add_quad_oriented(st_leaf, p0 - side * 0.18, p1 - side * 0.55, p1 + side * 0.55, p0 + side * 0.18, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, col_frond_base, col_frond_tip, col_frond_tip, col_frond_base, Vector3.UP)
		_Mesher.add_quad_oriented(st_leaf, p1 - side * 0.55, p2 - side * 0.42, p2 + side * 0.42, p1 + side * 0.55, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, col_frond_tip, col_frond_tip, col_frond_tip, col_frond_tip, Vector3.UP)
		_Mesher.add_tri_oriented(st_leaf, p2 - side * 0.42, p3, p2 + side * 0.42, col_frond_tip, col_frond_tip, col_frond_tip, Vector3.UP)
	st_leaf.index()
	st_leaf.generate_normals()
	st_leaf.commit(mesh)
	mesh.surface_set_material(1, _Mats.make_simple_mat(Color(1.0, 1.0, 1.0), 0.80, 0.0, true))
	return mesh
