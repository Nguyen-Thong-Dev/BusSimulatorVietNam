extends RefCounted

# Pre-Baked Binary Route Cache (.scn) Fast-Mount & Runtime Rebinding.
# Restores GPU MultiMesh transform buffers + custom AABBs from CPU metadata (BUG-V0111-P1-001),
# rebinds live shared materials & pooled lamp lights, and discovers 16 spatial subchunks.

const _GC := preload("res://core/GameConstants.gd")
const _SplineMath := preload("res://world/road/RoadSplineMath.gd")
const _Mats := preload("res://world/road/RoadMaterialsFactory.gd")
const _Guardrails := preload("res://world/road/RoadGuardrailsSigns.gd")


func resolve_baked_route_path(owner_node: Node, route_id: String) -> String:
	if owner_node != null:
		var dc: Node = owner_node.get_node_or_null("/root/DataCatalog")
		if dc != null:
			if dc.has_method("get_route_baked_path"):
				var custom_path: String = str(dc.call("get_route_baked_path", route_id)).strip_edges()
				if not custom_path.is_empty():
					return custom_path
			elif dc.has_method("get_baked_cache_path"):
				var alt_path: String = str(dc.call("get_baked_cache_path", route_id)).strip_edges()
				if not alt_path.is_empty():
					return alt_path
	return "%s/%s.scn" % [_GC.BAKED_ROUTE_CACHE_DIR, route_id]


func mount_baked_route_cache(
	owner_node: Node3D,
	route_id: String,
	baked_path: String,
	total_length_m: float,
	mats: _Mats,
	guardrails_signs: _Guardrails,
	out_state: Dictionary,
	shadow_tier: String = "high"
) -> bool:
	var loaded: Resource = ResourceLoader.load(baked_path, "PackedScene")
	if not (loaded is PackedScene):
		return false
	var inst: Node = (loaded as PackedScene).instantiate()
	if not (inst is Node3D):
		if inst != null:
			inst.free()
		return false

	var world_root: Node3D = inst as Node3D
	world_root.name = "GeneratedRoute_%s" % route_id
	world_root.process_mode = Node.PROCESS_MODE_PAUSABLE
	owner_node.add_child(world_root)

	var total_chunks: int = _GC.ROUTE_TOTAL_SUBCHUNKS
	var subs_per_zone: int = _GC.ROUTE_SUBCHUNKS_PER_ZONE
	var zone_visual_roots: Dictionary = {}
	var subchunk_roots: Array[Node3D] = []
	subchunk_roots.resize(total_chunks)

	for z_idx: int in range(_SplineMath.ZONE_ORDER.size()):
		var z_key: String = str(_SplineMath.ZONE_ORDER[z_idx])
		var z_vis: Node3D = world_root.get_node_or_null("Zone_%s/Visuals" % z_key) as Node3D
		if z_vis == null:
			_abort_mount(world_root)
			return false
		zone_visual_roots[z_key] = z_vis
		for sub: int in range(subs_per_zone):
			var sc_node: Node3D = z_vis.get_node_or_null("SubChunk_%d" % sub) as Node3D
			if sc_node == null:
				_abort_mount(world_root)
				return false
			subchunk_roots[z_idx * subs_per_zone + sub] = sc_node

	var subchunk_aabbs: Array[AABB] = []
	subchunk_aabbs.resize(total_chunks)
	for ci: int in range(total_chunks):
		subchunk_aabbs[ci] = AABB()
	var raw_sc_aabbs: Variant = world_root.get_meta("bsvn_subchunk_aabbs", [])
	if raw_sc_aabbs is Array:
		var src_arr: Array = raw_sc_aabbs as Array
		for ci: int in range(mini(src_arr.size(), total_chunks)):
			if src_arr[ci] is AABB:
				subchunk_aabbs[ci] = src_arr[ci] as AABB

	var zone_aabbs: Dictionary = {}
	var raw_z_aabbs: Variant = world_root.get_meta("bsvn_zone_aabbs", {})
	if raw_z_aabbs is Dictionary:
		zone_aabbs = (raw_z_aabbs as Dictionary).duplicate(true)

	var build_stats: Dictionary = {}
	var raw_stats: Variant = world_root.get_meta("bsvn_build_stats", {})
	if raw_stats is Dictionary:
		build_stats = (raw_stats as Dictionary).duplicate(true)
	build_stats["route_id"] = route_id
	build_stats["total_length_m"] = total_length_m
	build_stats["subchunk_count"] = total_chunks
	build_stats["total_subchunks"] = total_chunks
	build_stats["loaded_from_baked_cache"] = true

	guardrails_signs.clear()
	_rebind_baked_world_tree(world_root, mats, guardrails_signs)
	apply_selective_shadows_to_tree(world_root, shadow_tier)

	var raw_lamp_pos: Variant = world_root.get_meta("bsvn_lamp_positions", PackedVector3Array())
	if (
		raw_lamp_pos is PackedVector3Array
		and (raw_lamp_pos as PackedVector3Array).size() == guardrails_signs.pooled_lamp_lights.size()
	):
		guardrails_signs.lamp_light_positions = (raw_lamp_pos as PackedVector3Array).duplicate()

	out_state["world_root"] = world_root
	out_state["zone_visual_roots"] = zone_visual_roots
	out_state["zone_aabbs"] = zone_aabbs
	out_state["subchunk_roots"] = subchunk_roots
	out_state["subchunk_aabbs"] = subchunk_aabbs
	out_state["build_stats"] = build_stats
	return true


func _abort_mount(world_root: Node3D) -> void:
	if world_root != null and is_instance_valid(world_root):
		if world_root.get_parent() != null:
			world_root.get_parent().remove_child(world_root)
		world_root.free()


func _rebind_baked_world_tree(node: Node, mats: _Mats, guardrails_signs: _Guardrails) -> void:
	if node is MeshInstance3D:
		var mi: MeshInstance3D = node as MeshInstance3D
		if mi.has_meta("bsvn_mat_key"):
			var mat_key: String = str(mi.get_meta("bsvn_mat_key"))
			var live_mat: Material = mats.get_material_by_key(mat_key)
			if live_mat != null and mi.mesh != null and mi.mesh.get_surface_count() > 0:
				mi.mesh.surface_set_material(0, live_mat)
	elif node is MultiMeshInstance3D:
		var mmi: MultiMeshInstance3D = node as MultiMeshInstance3D
		if mmi.multimesh != null:
			if mmi.has_meta("bsvn_mm_buffer"):
				var raw_buf: Variant = mmi.get_meta("bsvn_mm_buffer")
				if raw_buf is PackedFloat32Array:
					var saved_buf: PackedFloat32Array = raw_buf as PackedFloat32Array
					if saved_buf.size() == mmi.multimesh.instance_count * 12:
						mmi.multimesh.buffer = saved_buf
			if mmi.has_meta("bsvn_mm_aabb"):
				var raw_aabb: Variant = mmi.get_meta("bsvn_mm_aabb")
				if raw_aabb is AABB:
					mmi.multimesh.custom_aabb = raw_aabb as AABB
			var ptype: String = str(mmi.get_meta("bsvn_prop_type", ""))
			if (
				ptype == "street_lamp"
				or ptype == "terminal_canopy"
				or mmi.name.begins_with("MM_street_lamp")
				or mmi.name.begins_with("MM_terminal_canopy")
			):
				if mmi.multimesh.mesh != null:
					mats.bind_lamp_emissive_to_prop_mesh(mmi.multimesh.mesh)
	elif node is OmniLight3D:
		var omni: OmniLight3D = node as OmniLight3D
		if omni.name.begins_with("PooledLampLight_"):
			omni.layers = _GC.VISUAL_LAYER_WORLD_DETAIL
			omni.light_cull_mask = _GC.VISUAL_LAYER_WORLD | _GC.VISUAL_LAYER_WORLD_DETAIL
			omni.shadow_enabled = false
			omni.visible = false
			omni.light_energy = 0.0
			guardrails_signs.pooled_lamp_lights.append(omni)
			guardrails_signs.lamp_light_positions.append(omni.position)

	for child: Node in node.get_children():
		_rebind_baked_world_tree(child, mats, guardrails_signs)


static func resolve_effective_shadow_tier(graphics_quality: String, shadow_mode: String) -> String:
	var gq: String = graphics_quality.strip_edges().to_lower()
	var sm: String = shadow_mode.strip_edges().to_lower()
	if sm == "off" or sm == "low" or gq == "low":
		return "low"
	if gq == "medium" or sm == "medium":
		return "medium"
	return "high"


static func resolve_legacy_prop_shadow_mode(
	node_name: String,
	prop_type: String,
	shadow_tier: String
) -> GeometryInstance3D.ShadowCastingSetting:
	var tier: String = shadow_tier.strip_edges().to_lower()
	if tier != "high" and tier != "medium":
		return GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var nm: String = node_name.strip_edges()
	var pt: String = prop_type.strip_edges().to_lower()
	if nm.begins_with("MM_tree_") or nm.begins_with("MM_palm_") or pt.begins_with("tree_") or pt.contains("palm"):
		return GeometryInstance3D.SHADOW_CASTING_SETTING_ON
	if tier == "high":
		if (
			nm.begins_with("MM_street_lamp")
			or nm.begins_with("MM_terminal_canopy")
			or nm.begins_with("MM_toll")
			or nm.begins_with("MM_building")
			or pt == "street_lamp"
			or pt == "terminal_canopy"
			or pt.contains("toll")
			or pt.contains("building")
		):
			return GeometryInstance3D.SHADOW_CASTING_SETTING_ON
	return GeometryInstance3D.SHADOW_CASTING_SETTING_OFF


static func apply_selective_shadows_to_tree(node: Node, shadow_tier: String) -> void:
	if node == null or not is_instance_valid(node):
		return
	if node is MultiMeshInstance3D:
		var mmi: MultiMeshInstance3D = node as MultiMeshInstance3D
		var pt: String = str(mmi.get_meta("bsvn_prop_type", ""))
		if not pt.is_empty() or mmi.name.begins_with("MM_"):
			mmi.cast_shadow = resolve_legacy_prop_shadow_mode(mmi.name, pt, shadow_tier)
	for child: Node in node.get_children():
		apply_selective_shadows_to_tree(child, shadow_tier)
