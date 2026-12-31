extends RefCounted

# 1P Cockpit Material Look-Dev Polish Helper (v0.2.23 — ADR-0008 Rev 6.6 Pillar 6)
# Enhances vn_bluesky_45 Cockpit v2 surfaces non-destructively without touching the GLB:
#   - In-place mat_cpv2_* tactile calibration (preserves 0 surface_override_material for v0.1.20/v0.1.28
#     regression parity, preserves authored albedo/ORM/normal/AO textures & UV1=1.0, snapshots originals
#     and restores cleanly on cleanup() for 0 Resource/ObjectDB leaks).
#   - Fine stitched-leather / soft-touch vinyl micro-grain detail_normal blended via BLEND_MODE_MUL
#     with a 0.11 neutral detail_mask (preserves 89% authored stitching/bevel normals + 0% albedo shift).
#   - Glossy protective acrylic clearcoat on mat_cpv2_glass, Dash_Backlight & Dash_LCD_Surface so HDRI
#     sky & BusReflectionProbe subtly glint across the curved gauge lens while dials stay 100% readable.

var _detail_mask_tex: ImageTexture = null
var _leather_grain_normal: NoiseTexture2D = null
var _gauge_dial_mat: StandardMaterial3D = null
var _lens_clear_mat: StandardMaterial3D = null
var _mutated_cpv2: Array[Dictionary] = []
var _mutated_cpv2_ids: Dictionary = {}


func calibrate_cpv2_material(std: StandardMaterial3D, mat_name: String, fmt: int) -> void:
	if std == null:
		return
	var iid: int = std.get_instance_id()
	if _mutated_cpv2_ids.has(iid):
		return
	_snapshot_cpv2(std, iid)

	var has_tangent: bool = (fmt & Mesh.ARRAY_FORMAT_TANGENT) != 0
	match mat_name:
		"mat_cpv2_cockpit":
			# ORM G channel mean ~0.577 (leather wheel rim + brushed metallic trim inlays):
			# 0.94 multiplier yields clean satin stitched-leather wheel (~0.54) & crisp metallic trim (~0.28)
			# with zero glossy wax blotches under strong HDRI sunlight.
			std.roughness = 0.94
			std.metallic_specular = 0.42
			std.normal_scale = 0.95
			std.ao_light_affect = maxf(std.ao_light_affect, 0.72)
			if has_tangent:
				_bind_detail_grain(std)
		"mat_cpv2_pad":
			# ORM G channel mean ~0.898: 0.88 multiplier yields tactile matte soft-touch dash (~0.79).
			std.roughness = 0.88
			std.metallic_specular = 0.30
			std.normal_scale = 0.72
			if has_tangent:
				_bind_detail_grain(std)
		"mat_cpv2_grain":
			# Wrap-around lower/side grained dash vinyl (ORM G mean ~0.70).
			std.roughness = 1.0
			std.metallic_specular = 0.30
			std.normal_scale = 0.92
			if has_tangent:
				_bind_detail_grain(std)
		"mat_cpv2_glass":
			# Protective curved acrylic gauge cluster cover: crisp HDRI glint, clear dial legibility.
			std.roughness = 0.04
			std.metallic = 0.0
			std.metallic_specular = 0.88
			std.albedo_color = Color(0.012, 0.014, 0.018, 0.095)
			if has_tangent:
				std.clearcoat_enabled = true
				std.clearcoat = 0.92
				std.clearcoat_roughness = 0.035


func apply_dash_vinyl_grain(mat: StandardMaterial3D, base_grain: Texture2D, has_tangent: bool = true) -> void:
	if mat == null:
		return
	mat.roughness = 0.78
	mat.metallic = 0.0
	mat.metallic_specular = 0.28
	if mat.normal_texture == null and base_grain != null:
		mat.normal_texture = base_grain
	if has_tangent:
		mat.normal_enabled = true
		mat.normal_scale = 0.44
		_bind_detail_grain(mat)


func get_or_build_gauge_dial_mat(std: StandardMaterial3D, fmt: int) -> StandardMaterial3D:
	if _gauge_dial_mat == null and std != null:
		_gauge_dial_mat = std.duplicate() as StandardMaterial3D
		_gauge_dial_mat.resource_name = "mat_dash_backlight_acrylic"
		_gauge_dial_mat.cull_mode = BaseMaterial3D.CULL_BACK
		_gauge_dial_mat.roughness = 0.05
		_gauge_dial_mat.metallic = 0.0
		_gauge_dial_mat.metallic_specular = 0.86
		if (fmt & Mesh.ARRAY_FORMAT_TANGENT) != 0:
			_gauge_dial_mat.clearcoat_enabled = true
			_gauge_dial_mat.clearcoat = 0.90
			_gauge_dial_mat.clearcoat_roughness = 0.038
	return _gauge_dial_mat


func get_or_build_lens_clear_mat(std: StandardMaterial3D, fmt: int) -> StandardMaterial3D:
	if _lens_clear_mat == null and std != null:
		_lens_clear_mat = std.duplicate() as StandardMaterial3D
		_lens_clear_mat.resource_name = "mat_dash_lcd_acrylic"
		_lens_clear_mat.cull_mode = BaseMaterial3D.CULL_BACK
		_lens_clear_mat.roughness = 0.04
		_lens_clear_mat.metallic = 0.0
		_lens_clear_mat.metallic_specular = 0.86
		if (fmt & Mesh.ARRAY_FORMAT_TANGENT) != 0:
			_lens_clear_mat.clearcoat_enabled = true
			_lens_clear_mat.clearcoat = 0.90
			_lens_clear_mat.clearcoat_roughness = 0.038
	return _lens_clear_mat


func cleanup() -> void:
	for snap: Dictionary in _mutated_cpv2:
		var mat: StandardMaterial3D = snap.get("mat") as StandardMaterial3D
		if mat == null:
			continue
		mat.detail_normal = null
		mat.detail_mask = null
		mat.detail_albedo = null
		mat.detail_enabled = bool(snap["detail_enabled"])
		mat.detail_uv_layer = int(snap["detail_uv_layer"]) as BaseMaterial3D.DetailUV
		mat.detail_blend_mode = int(snap["detail_blend_mode"]) as BaseMaterial3D.BlendMode
		mat.detail_normal = snap["detail_normal"] as Texture2D
		mat.detail_mask = snap["detail_mask"] as Texture2D
		mat.detail_albedo = snap["detail_albedo"] as Texture2D
		mat.roughness = float(snap["roughness"])
		mat.metallic = float(snap["metallic"])
		mat.metallic_specular = float(snap["metallic_specular"])
		mat.normal_scale = float(snap["normal_scale"])
		mat.ao_light_affect = float(snap["ao_light_affect"])
		mat.clearcoat_enabled = bool(snap["clearcoat_enabled"])
		mat.clearcoat = float(snap["clearcoat"])
		mat.clearcoat_roughness = float(snap["clearcoat_roughness"])
		mat.albedo_color = snap["albedo_color"] as Color
	_mutated_cpv2.clear()
	_mutated_cpv2_ids.clear()

	if _gauge_dial_mat != null:
		_gauge_dial_mat.albedo_texture = null
		_gauge_dial_mat.emission_texture = null
		_gauge_dial_mat = null
	if _lens_clear_mat != null:
		_lens_clear_mat.albedo_texture = null
		_lens_clear_mat = null
	if _leather_grain_normal != null:
		_leather_grain_normal.noise = null
		_leather_grain_normal = null
	_detail_mask_tex = null


func _snapshot_cpv2(mat: StandardMaterial3D, iid: int) -> void:
	_mutated_cpv2_ids[iid] = true
	_mutated_cpv2.append({
		"mat": mat,
		"roughness": mat.roughness,
		"metallic": mat.metallic,
		"metallic_specular": mat.metallic_specular,
		"normal_scale": mat.normal_scale,
		"ao_light_affect": mat.ao_light_affect,
		"clearcoat_enabled": mat.clearcoat_enabled,
		"clearcoat": mat.clearcoat,
		"clearcoat_roughness": mat.clearcoat_roughness,
		"albedo_color": mat.albedo_color,
		"detail_enabled": mat.detail_enabled,
		"detail_uv_layer": int(mat.detail_uv_layer),
		"detail_blend_mode": int(mat.detail_blend_mode),
		"detail_normal": mat.detail_normal,
		"detail_mask": mat.detail_mask,
		"detail_albedo": mat.detail_albedo,
	})


func _bind_detail_grain(mat: StandardMaterial3D) -> void:
	mat.detail_enabled = true
	mat.detail_uv_layer = BaseMaterial3D.DETAIL_UV_1
	# BLEND_MODE_MUL with detail_albedo=null (default white 1.0) guarantees 0% albedo shift
	# while detail_mask (0.11) blends fine micro-grain over 89% of authored stitching/bevel normals.
	mat.detail_blend_mode = BaseMaterial3D.BLEND_MODE_MUL
	mat.detail_albedo = null
	mat.detail_normal = _get_or_create_leather_grain_normal()
	mat.detail_mask = _get_or_create_detail_mask()


func _get_or_create_leather_grain_normal() -> NoiseTexture2D:
	if _leather_grain_normal != null:
		return _leather_grain_normal
	var fnl := FastNoiseLite.new()
	fnl.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
	fnl.frequency = 0.92
	fnl.fractal_octaves = 3
	var tex := NoiseTexture2D.new()
	tex.width = 512
	tex.height = 512
	tex.seamless = true
	tex.as_normal_map = true
	tex.bump_strength = 1.15
	tex.noise = fnl
	_leather_grain_normal = tex
	return _leather_grain_normal


func _get_or_create_detail_mask() -> ImageTexture:
	if _detail_mask_tex != null:
		return _detail_mask_tex
	var img: Image = Image.create(4, 4, false, Image.FORMAT_RGBA8)
	img.fill(Color(0.11, 0.11, 0.11, 0.11))
	_detail_mask_tex = ImageTexture.create_from_image(img)
	return _detail_mask_tex


static func compute_transform_to_ancestor(node: Node3D, ancestor: Node3D) -> Transform3D:
	var xf: Transform3D = Transform3D.IDENTITY
	var cur: Node = node
	while cur != null and cur != ancestor:
		if cur is Node3D:
			xf = (cur as Node3D).transform * xf
		cur = cur.get_parent()
	return xf


static func extract_windshield_fx_mesh(mesh_res: Mesh, surf_idx: int, rel_xf: Transform3D) -> ArrayMesh:
	var arrays: Array = mesh_res.surface_get_arrays(surf_idx)
	if arrays.size() <= Mesh.ARRAY_VERTEX:
		return null
	var verts: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX] as PackedVector3Array
	if verts.is_empty():
		return null
	var norms: PackedVector3Array = arrays[Mesh.ARRAY_NORMAL] as PackedVector3Array if arrays[Mesh.ARRAY_NORMAL] is PackedVector3Array else PackedVector3Array()
	var indices: PackedInt32Array = arrays[Mesh.ARRAY_INDEX] as PackedInt32Array if arrays[Mesh.ARRAY_INDEX] is PackedInt32Array else PackedInt32Array()
	var tri_total: int = (indices.size() / 3) if not indices.is_empty() else (verts.size() / 3)
	if tri_total <= 0:
		return null
	var n_basis: Basis = rel_xf.basis.inverse().transposed()
	for pass_idx: int in range(2):
		var st := SurfaceTool.new()
		st.begin(Mesh.PRIMITIVE_TRIANGLES)
		var added_tris: int = 0
		for ti: int in range(tri_total):
			var i0: int = indices[ti * 3] if not indices.is_empty() else ti * 3
			var i1: int = indices[ti * 3 + 1] if not indices.is_empty() else ti * 3 + 1
			var i2: int = indices[ti * 3 + 2] if not indices.is_empty() else ti * 3 + 2
			var v0: Vector3 = rel_xf * verts[i0]
			var v1: Vector3 = rel_xf * verts[i1]
			var v2: Vector3 = rel_xf * verts[i2]
			if v0.z >= -5.25 or v1.z >= -5.25 or v2.z >= -5.25:
				continue
			var n0: Vector3 = (n_basis * norms[i0]).normalized() if i0 < norms.size() else Vector3.BACK
			var n1: Vector3 = (n_basis * norms[i1]).normalized() if i1 < norms.size() else Vector3.BACK
			var n2: Vector3 = (n_basis * norms[i2]).normalized() if i2 < norms.size() else Vector3.BACK
			var avg_nz: float = (n0.z + n1.z + n2.z) / 3.0
			# Pass 0 isolates inner (+Z) single-layer windshield pane (no double-layer raindrop ghosting)
			if pass_idx == 0 and avg_nz <= 0.35:
				continue
			if pass_idx == 1 and absf(avg_nz) <= 0.35:
				continue
			for k: int in range(3):
				var vp: Vector3 = (v0 if k == 0 else (v1 if k == 1 else v2)) + Vector3(0.0, 0.0, 0.006)
				var np: Vector3 = n0 if k == 0 else (n1 if k == 1 else n2)
				if np.z < 0.0:
					np = -np
				st.set_normal(np)
				st.set_uv(Vector2(clampf((vp.x + 1.18) / 2.36, 0.0, 1.0), clampf((vp.y - 1.25) / 1.52, 0.0, 1.0)))
				st.add_vertex(vp)
			added_tris += 1
		if added_tris > 0:
			return st.commit()
	return null
