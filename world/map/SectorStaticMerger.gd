extends RefCounted

# Post-Assembly Static Mesh Merger for Real-World Map Engine v2 (v0.2.5).
# Safely merges static MeshInstance3D chunks across RoadNetwork, RoadJunctionsAndApproaches,
# UrbanGroundLayers, StreetDetailLayers & BuildingFoundationPlinths by
# (mat_key, layers, cast_shadow, vis_bucket, surface_format, mat_id, spatial_tile)
# while guaranteeing 0 self-culling on Near (0.72x), preserving all StaticBody3D colliders,
# keeping RoadJunctionsAndApproaches / BuildingFoundationPlinths node-count invariants intact,
# and freeing replaced source MeshInstance3D nodes with 0 orphan leaks.

const _Mats := preload("res://world/road/RoadMaterialsFactory.gd")

const TILE_SPAN_LARGE_M: float = 420.0
const TILE_SPAN_MED_M: float = 220.0
const LARGE_VIS_THRESHOLD_M: float = 360.0
const SELF_CULL_SAFETY_MULT: float = 0.72 * 0.85

const ALLOWED_CONTAINERS: PackedStringArray = [
	"RoadNetwork", "RoadJunctionsAndApproaches", "RoadJunctions", "UrbanGroundLayers",
	"UrbanGroundLots", "StreetDetailLayers", "StreetDetails", "BuildingFoundationPlinths", "BuildingPlinths",
]
const PRESERVE_LOCAL_PARENTS: PackedStringArray = ["RoadJunctionsAndApproaches", "BuildingFoundationPlinths"]
const SKIP_EXACT_NAMES: PackedStringArray = [
	"HeroPOIs", "BatchedMultiMeshes", "RiverWaterSurface", "Horizon25DBackdrop",
	"DemNearTerrain", "DemFarVistaSkirt", "LampRoadGlowPools", "MergedStaticWorld",
]
const SKIP_SUBSTRINGS_LOWER: PackedStringArray = ["bridge", "river", "water", "horizon", "dem"]


static func merge_sector_static_meshes(sector_root: Node3D, stats: Dictionary) -> Dictionary:
	var summary: Dictionary = {"merged_groups": 0, "source_meshes_freed": 0, "draw_calls_saved": 0}
	if sector_root == null or not is_instance_valid(sector_root):
		return summary

	var containers: Array[Node3D] = _find_allowed_containers(sector_root)
	if containers.is_empty():
		return summary

	var groups: Dictionary = {}
	for cont: Node3D in containers:
		_collect_candidates(cont, sector_root, Transform3D.IDENTITY, groups)

	if groups.is_empty():
		return summary

	var merged_root: Node3D = sector_root.get_node_or_null("MergedStaticWorld") as Node3D
	var gkeys: Array = groups.keys()
	gkeys.sort()

	var total_groups: int = 0
	var total_freed: int = 0
	var out_serial: int = 0

	for gk_v: Variant in gkeys:
		var entries: Array = groups[gk_v] as Array
		if entries.size() < 2:
			continue
		entries.sort_custom(_sort_entries_spatial)
		var first: Dictionary = entries[0] as Dictionary
		var vis_r: float = float(first["vis_r"])
		var max_hd: float = (vis_r * SELF_CULL_SAFETY_MULT) if vis_r > 0.0 else INF
		var clusters: Array = _pack_safe_clusters(entries, max_hd)

		for cl_v: Variant in clusters:
			var cl: Array = cl_v as Array
			if cl.size() < 2:
				continue
			var target_parent: Node3D = _resolve_cluster_parent(cl, sector_root, merged_root)
			if target_parent == null:
				merged_root = Node3D.new()
				merged_root.name = "MergedStaticWorld"
				sector_root.add_child(merged_root)
				target_parent = merged_root
			var parent_inv_xf: Transform3D = _compute_rel_transform(target_parent, sector_root).affine_inverse()
			if _commit_merged_cluster(cl, target_parent, parent_inv_xf, out_serial):
				out_serial += 1
				total_groups += 1
				total_freed += cl.size()

	var dc_saved: int = maxi(0, total_freed - total_groups)
	if stats != null:
		stats["estimated_world_draw_calls"] = maxi(0, int(stats.get("estimated_world_draw_calls", 0)) - dc_saved)
		stats["static_merged_groups"] = total_groups
		stats["static_merged_sources"] = total_freed
		stats["static_draw_calls_saved"] = dc_saved
	summary["merged_groups"] = total_groups
	summary["source_meshes_freed"] = total_freed
	summary["draw_calls_saved"] = dc_saved
	return summary


static func _find_allowed_containers(sector_root: Node3D) -> Array[Node3D]:
	var out: Array[Node3D] = []
	var seen: Dictionary = {}
	for ch: Node in sector_root.get_children():
		if not (ch is Node3D):
			continue
		var n3: Node3D = ch as Node3D
		if _is_skipped_name(n3.name):
			continue
		if ALLOWED_CONTAINERS.has(n3.name) and not seen.has(n3.get_instance_id()):
			seen[n3.get_instance_id()] = true
			out.append(n3)
		elif n3.name == "SectorAssets":
			for sub: Node in n3.get_children():
				if sub is Node3D and ALLOWED_CONTAINERS.has(sub.name) and not _is_skipped_name(sub.name):
					if not seen.has(sub.get_instance_id()):
						seen[sub.get_instance_id()] = true
						out.append(sub as Node3D)
	return out


static func _collect_candidates(node: Node, sector_root: Node3D, _parent_xf: Transform3D, groups: Dictionary) -> void:
	if node == null or _is_skipped_name(node.name):
		return
	if node is MeshInstance3D:
		var mi: MeshInstance3D = node as MeshInstance3D
		if _is_mergeable_mesh_instance(mi):
			var rel_xf: Transform3D = _compute_rel_transform(mi, sector_root)
			var waabb: AABB = _transform_aabb(mi.mesh.get_aabb(), rel_xf)
			var vis_r: float = float(mi.get_meta(_Mats.META_BASE_VIS_RANGE_END, mi.visibility_range_end))
			var vis_bucket: int = 0 if vis_r <= 0.0 else int(round(vis_r))
			var tile_span: float = TILE_SPAN_LARGE_M if (vis_r <= 0.0 or vis_r > LARGE_VIS_THRESHOLD_M) else TILE_SPAN_MED_M
			var center: Vector3 = waabb.get_center()
			var tx: int = int(floor(center.x / tile_span))
			var tz: int = int(floor(center.z / tile_span))
			var mat_key: String = str(mi.get_meta("bsvn_mat_key", "")).strip_edges()
			var src_mat: Material = mi.mesh.surface_get_material(0)
			var mat_id: int = src_mat.get_instance_id() if src_mat != null else 0
			var surf_fmt: int = mi.mesh.surface_get_format(0)
			var gk: String = "%s|%d|%d|%d|%d|%d|%d_%d" % [
				mat_key, mi.layers, int(mi.cast_shadow), vis_bucket, surf_fmt, mat_id, tx, tz
			]
			if not groups.has(gk):
				groups[gk] = []
			(groups[gk] as Array).append({
				"mi": mi,
				"mesh": mi.mesh,
				"mat": src_mat,
				"mat_key": mat_key,
				"layers": mi.layers,
				"cast_shadow": mi.cast_shadow,
				"vis_r": vis_r,
				"rel_xf": rel_xf,
				"waabb": waabb,
				"center": center,
				"parent": mi.get_parent(),
			})
		return
	for ch: Node in node.get_children():
		_collect_candidates(ch, sector_root, Transform3D.IDENTITY, groups)


static func _is_mergeable_mesh_instance(mi: MeshInstance3D) -> bool:
	if mi == null or not is_instance_valid(mi) or mi.get_child_count() > 0 or mi.material_override != null: return false
	if mi.mesh == null or mi.mesh.get_surface_count() != 1 or mi.mesh.surface_get_primitive_type(0) != Mesh.PRIMITIVE_TRIANGLES: return false
	if mi.get_surface_override_material(0) != null or not mi.has_meta("bsvn_mat_key"): return false
	return not str(mi.get_meta("bsvn_mat_key", "")).strip_edges().is_empty()


static func _pack_safe_clusters(entries: Array, max_half_diag: float) -> Array:
	if not is_finite(max_half_diag):
		return [entries]
	var clusters: Array = []
	var cluster_aabbs: Array[AABB] = []
	for ev: Variant in entries:
		var e: Dictionary = ev as Dictionary
		var ea: AABB = e["waabb"] as AABB
		if ea.size.length() * 0.5 >= max_half_diag:
			continue
		var best_ci: int = -1
		var best_hd: float = INF
		for ci: int in range(clusters.size()):
			var cand_aabb: AABB = cluster_aabbs[ci].merge(ea)
			var hd: float = cand_aabb.size.length() * 0.5
			if hd < max_half_diag and hd < best_hd:
				best_hd = hd
				best_ci = ci
		if best_ci >= 0:
			(clusters[best_ci] as Array).append(e)
			cluster_aabbs[best_ci] = cluster_aabbs[best_ci].merge(ea)
		else:
			clusters.append([e])
			cluster_aabbs.append(ea)
	return clusters


static func _resolve_cluster_parent(cluster: Array, _sector_root: Node3D, merged_root: Node3D) -> Node3D:
	var first_p: Node = (cluster[0] as Dictionary)["parent"] as Node
	if first_p is Node3D and PRESERVE_LOCAL_PARENTS.has(first_p.name):
		var same_parent: bool = true
		for i: int in range(1, cluster.size()):
			if ((cluster[i] as Dictionary)["parent"] as Node) != first_p:
				same_parent = false
				break
		if same_parent:
			return first_p as Node3D
	return merged_root


static func _commit_merged_cluster(
	cluster: Array,
	target_parent: Node3D,
	parent_inv_xf: Transform3D,
	serial: int
) -> bool:
	var st: SurfaceTool = SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for ev: Variant in cluster:
		var e: Dictionary = ev as Dictionary
		var local_xf: Transform3D = parent_inv_xf * (e["rel_xf"] as Transform3D)
		st.append_from(e["mesh"] as Mesh, 0, local_xf)
	st.index()
	var merged_mesh: ArrayMesh = st.commit()
	if merged_mesh == null or merged_mesh.get_surface_count() <= 0:
		return false

	var first: Dictionary = cluster[0] as Dictionary
	var src_mat: Material = first["mat"] as Material
	var mat_key: String = str(first["mat_key"])
	var vis_r: float = float(first["vis_r"])
	var sh_mode: GeometryInstance3D.ShadowCastingSetting = first["cast_shadow"] as GeometryInstance3D.ShadowCastingSetting
	var layer_mask: int = int(first["layers"])

	if vis_r > 0.0 and merged_mesh.get_aabb().size.length() * 0.5 >= vis_r * SELF_CULL_SAFETY_MULT:
		return false

	if src_mat != null:
		merged_mesh.surface_set_material(0, src_mat)

	var out_mi: MeshInstance3D = MeshInstance3D.new()
	out_mi.name = "Merged_%s_%d" % [mat_key, serial]
	out_mi.mesh = merged_mesh
	_Mats.configure_geometry_lod(out_mi, vis_r, sh_mode)
	out_mi.layers = layer_mask
	out_mi.set_meta("bsvn_mat_key", mat_key)
	target_parent.add_child(out_mi)

	for ev: Variant in cluster:
		var mi: MeshInstance3D = (ev as Dictionary)["mi"] as MeshInstance3D
		if mi != null and is_instance_valid(mi):
			if mi.get_parent() != null:
				mi.get_parent().remove_child(mi)
			mi.free()
	return true


static func _compute_rel_transform(node: Node3D, root_node: Node3D) -> Transform3D:
	var xf: Transform3D = Transform3D.IDENTITY
	var cur: Node = node
	while cur != null and cur != root_node:
		if cur is Node3D:
			xf = (cur as Node3D).transform * xf
		cur = cur.get_parent()
	return xf


static func _transform_aabb(local_aabb: AABB, xf: Transform3D) -> AABB:
	var out: AABB = AABB(xf * local_aabb.get_endpoint(0), Vector3.ZERO)
	for i: int in range(1, 8):
		out = out.expand(xf * local_aabb.get_endpoint(i))
	return out


static func _is_skipped_name(node_name: String) -> bool:
	if SKIP_EXACT_NAMES.has(node_name) or node_name.begins_with("LampRoadGlow"):
		return true
	var low: String = node_name.to_lower()
	for kw: String in SKIP_SUBSTRINGS_LOWER:
		if low.contains(kw):
			return true
	return false


static func _sort_entries_spatial(a: Dictionary, b: Dictionary) -> bool:
	var ca: Vector3 = a["center"] as Vector3
	var cb: Vector3 = b["center"] as Vector3
	if not is_equal_approx(ca.x, cb.x):
		return ca.x < cb.x
	if not is_equal_approx(ca.z, cb.z):
		return ca.z < cb.z
	return (a["mi"] as Node).name < (b["mi"] as Node).name
