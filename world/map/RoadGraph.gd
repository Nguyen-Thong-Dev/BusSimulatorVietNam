extends RefCounted

# Hybrid Real-World Road Graph & Multi-Sector Catmull-Rom Spline Evaluator (v0.2.0 — ADR-0008).
# Loads format_version = 2 route_manifest.json + sector JSONs (mainline + off-mainline branches,
# ramps, aprons, turnarounds), caches per-edge LUTs for v0.3.0 Traffic AI, and exposes exact
# RoadBuilder / WorldStreamer parity queries plus O(1) drivable-surface lookup for DEM stitching.

const _GC := preload("res://core/GameConstants.gd")
const LUT_SUBSTEPS: int = 6
const SPAWN_SETTLE_CLEARANCE_M: float = 0.25
const LOCAL_CURSOR_MAX_SQ: float = 3600.0
const LOCAL_CURSOR_HALF_WIN: int = 32
const LOCAL_CURSOR_FB_SQ: float = 1600.0
const SPATIAL_CELL_M: float = 48.0

var _route_id: String = ""
var _manifest: Dictionary = {}
var _sector_ids: PackedStringArray = PackedStringArray()
var _sector_meta: Dictionary = {}
var _sector_json_cache: Dictionary = {}
var _sector_edges: Dictionary = {}
var _sector_nodes: Dictionary = {}
var _sector_interacts: Dictionary = {}
var _zones: Dictionary = {}
var _pois: Array[Dictionary] = []
var _default_spawn_zone: String = ""
var _total_length_m: float = 0.0
var _edges: Dictionary = {}
var _edge_order: Array[String] = []
var _main_s: PackedFloat32Array = PackedFloat32Array()
var _main_pos: PackedVector3Array = PackedVector3Array()
var _main_fwd: PackedVector3Array = PackedVector3Array()
var _main_width: PackedFloat32Array = PackedFloat32Array()
var _main_bank: PackedFloat32Array = PackedFloat32Array()
var _main_zone: PackedStringArray = PackedStringArray()
var _main_sector: PackedStringArray = PackedStringArray()
var _main_edge: PackedStringArray = PackedStringArray()
var _main_speed: PackedFloat32Array = PackedFloat32Array()
var _main_bridge: PackedByteArray = PackedByteArray()
var _surf_pos: PackedVector3Array = PackedVector3Array()
var _surf_half_w: PackedFloat32Array = PackedFloat32Array()
var _surf_bridge: PackedByteArray = PackedByteArray(); var _surf_mainline: PackedByteArray = PackedByteArray()
var _surf_edge_idx: PackedInt32Array = PackedInt32Array()
var _surf_grid: Dictionary = {}
var _flat_terrace_lots: Array[Dictionary] = []
var _last_lut_idx: int = -1; var _last_query_pos: Vector3 = Vector3(INF, INF, INF)

func clear() -> void:
	_route_id = ""; _default_spawn_zone = ""; _total_length_m = 0.0
	_manifest.clear(); _sector_meta.clear(); _sector_json_cache.clear()
	_sector_edges.clear(); _sector_nodes.clear(); _sector_interacts.clear()
	_zones.clear(); _pois.clear(); _edges.clear(); _edge_order.clear(); _surf_grid.clear(); _flat_terrace_lots.clear()
	_sector_ids = PackedStringArray()
	_main_s = PackedFloat32Array(); _main_pos = PackedVector3Array(); _main_fwd = PackedVector3Array()
	_main_width = PackedFloat32Array(); _main_bank = PackedFloat32Array()
	_main_zone = PackedStringArray(); _main_sector = PackedStringArray(); _main_edge = PackedStringArray()
	_main_speed = PackedFloat32Array(); _main_bridge = PackedByteArray()
	_surf_pos = PackedVector3Array(); _surf_half_w = PackedFloat32Array()
	_surf_bridge = PackedByteArray(); _surf_mainline = PackedByteArray(); _surf_edge_idx = PackedInt32Array()
	_last_lut_idx = -1; _last_query_pos = Vector3(INF, INF, INF)

func load_route_manifest(route_id: String, route_dict: Dictionary = {}) -> bool:
	clear()
	var clean_id: String = route_id.strip_edges()
	if clean_id.is_empty(): return false
	_route_id = clean_id; _manifest = _resolve_manifest_dict(clean_id, route_dict)
	if _manifest.is_empty(): return false
	_default_spawn_zone = str(_manifest.get("default_spawn_zone", _manifest.get("spawn_zone", ""))).strip_edges()
	_merge_zones(_manifest.get("zones", {}), ""); _append_dict_list(_manifest.get("pois", []), _pois)
	var raw_sectors: Variant = _manifest.get("sectors", [])
	if not (raw_sectors is Array) or (raw_sectors as Array).is_empty(): return false
	var running_s: float = 0.0
	for raw_s: Variant in (raw_sectors as Array):
		if not (raw_s is Dictionary): continue
		var sd: Dictionary = (raw_s as Dictionary).duplicate(true); var sid: String = str(sd.get("id", sd.get("sector_id", ""))).strip_edges()
		if sid.is_empty(): continue
		var jp: String = str(sd.get("json_path", sd.get("data_path", sd.get("path", "")))).strip_edges()
		sd["json_path"] = jp if not jp.is_empty() else "res://data/routes/%s/sectors/%s.json" % [clean_id, sid]
		var bp: String = str(sd.get("baked_path", "")).strip_edges()
		sd["baked_path"] = bp if not bp.is_empty() else "%s/%s/%s.scn" % [_GC.BAKED_ROUTE_CACHE_DIR, clean_id, sid]
		sd["sector_index"] = _sector_ids.size(); _sector_ids.append(sid); _sector_meta[sid] = sd
		var sec_json: Dictionary = load_sector_json(sid)
		if sec_json.is_empty(): continue
		var s0: float = float(sd.get("s_start_m", sd.get("s_start", sec_json.get("s_start_m", running_s))))
		running_s = _ingest_sector_graph(sid, sec_json, s0)
		sd["s_start_m"] = s0; sd["s_end_m"] = maxf(running_s, float(sd.get("s_end_m", sd.get("s_end", running_s))))
		sd["length_m"] = maxf(0.0, float(sd["s_end_m"]) - s0); _sector_meta[sid] = sd
	_total_length_m = _main_s[_main_s.size() - 1] if _main_s.size() >= 2 else float(_manifest.get("total_length_m", 0.0))
	if _default_spawn_zone.is_empty() and not _zones.is_empty(): _default_spawn_zone = str(_zones.keys()[0])
	_build_drivable_surface_grid()
	return _main_s.size() >= 2 and _total_length_m > 1.0

func get_route_id() -> String: return _route_id
func get_default_spawn_zone() -> String: return _default_spawn_zone
func get_sector_ids() -> PackedStringArray: return _sector_ids.duplicate()
func get_sector_index(sector_id: String) -> int: return _sector_ids.find(sector_id)
func get_sector_meta(sector_id: String) -> Dictionary: return (_sector_meta[sector_id] as Dictionary).duplicate(true) if _sector_meta.has(sector_id) else {}
func get_zones_info() -> Dictionary: return _zones.duplicate(true)
func get_pois() -> Array[Dictionary]: return _pois.duplicate(true)
func get_route_total_length() -> float: return _total_length_m
func get_edge_meta(edge_id: String) -> Dictionary: return (_edges[edge_id] as Dictionary) if _edges.has(edge_id) else {}
func get_edge_length(edge_id: String) -> float: return float((_edges[edge_id] as Dictionary).get("length_m", 0.0)) if _edges.has(edge_id) else 0.0

func load_sector_json(sector_id: String) -> Dictionary:
	var sid: String = sector_id.strip_edges()
	if sid.is_empty():
		return {}
	if _sector_json_cache.has(sid):
		return _sector_json_cache[sid] as Dictionary
	var meta: Dictionary = _sector_meta.get(sid, {}) as Dictionary
	var jp: String = str(meta.get("json_path", meta.get("data_path", ""))).strip_edges()
	var data: Dictionary = _load_json_dict(jp if not jp.is_empty() else "res://data/routes/%s/sectors/%s.json" % [_route_id, sid])
	if not data.is_empty():
		_sector_json_cache[sid] = data
	return data

func get_active_sector_id_at_s(s_m: float) -> String:
	if _sector_ids.is_empty():
		return ""
	for sid: String in _sector_ids:
		var m: Dictionary = _sector_meta.get(sid, {}) as Dictionary
		if s_m >= float(m.get("s_start_m", 0.0)) - 0.5 and s_m <= float(m.get("s_end_m", _total_length_m)) + 0.5:
			return sid
	return _sector_ids[0] if s_m <= 0.0 else _sector_ids[_sector_ids.size() - 1]

func get_zone_spawn_transform(zone_id: String) -> Transform3D:
	var zk: String = zone_id.strip_edges()
	if zk.is_empty() or not _zones.has(zk):
		zk = _default_spawn_zone if _zones.has(_default_spawn_zone) else (str(_zones.keys()[0]) if not _zones.is_empty() else "")
	if not zk.is_empty() and _zones.has(zk):
		var zi: Dictionary = _zones[zk] as Dictionary
		var rp: Variant = zi.get("spawn_pos", null)
		if rp is Array and (rp as Array).size() >= 3:
			var sp: Vector3 = Vector3(float((rp as Array)[0]), float((rp as Array)[1]), float((rp as Array)[2]))
			var fr: Array[Vector3] = _compute_banked_frame(_resolve_spawn_forward(zi, sp), 0.0)
			return Transform3D(Basis(fr[1], fr[2], -fr[0]).orthonormalized(), sp + fr[2] * SPAWN_SETTLE_CLEARANCE_M)
		var eid: String = str(zi.get("spawn_edge_id", zi.get("edge_id", ""))).strip_edges()
		if not eid.is_empty() and _edges.has(eid):
			var smp: Dictionary = sample_edge_frame(eid, float(zi.get("edge_s_m", zi.get("spawn_s_m", zi.get("local_s_m", 12.0)))))
			var lat: float = float(zi.get("lateral_offset_m", zi.get("lateral_m", 0.0)))
			var p: Vector3 = (smp["pos"] as Vector3) + (smp["right"] as Vector3) * lat + (smp["up"] as Vector3) * SPAWN_SETTLE_CLEARANCE_M
			return Transform3D(Basis(smp["right"] as Vector3, smp["up"] as Vector3, -(smp["forward"] as Vector3)).orthonormalized(), p)
		return get_clear_lane_transform(float(zi.get("spawn_s_m", zi.get("s_m", zi.get("s_start_m", 20.0)))), float(zi.get("lateral_offset_m", zi.get("lateral_m", 3.5))))
	return get_clear_lane_transform(20.0, 3.5)

func get_clear_lane_transform(s_m: float, lateral_m: float = 0.0) -> Transform3D:
	if _main_s.size() < 2:
		return Transform3D(Basis.IDENTITY, Vector3(0.0, SPAWN_SETTLE_CLEARANCE_M, 0.0))
	var smp: Dictionary = get_spline_sample_at_s(s_m)
	var up: Vector3 = smp["up"] as Vector3
	return Transform3D(Basis(smp["right"] as Vector3, up, -(smp["forward"] as Vector3)).orthonormalized(), (smp["pos"] as Vector3) + (smp["right"] as Vector3) * lateral_m + up * SPAWN_SETTLE_CLEARANCE_M)

func get_spline_sample_at_s(s_m: float) -> Dictionary:
	if _main_s.size() < 2 or _total_length_m <= 0.0:
		return {"pos": Vector3.ZERO, "forward": Vector3(0.0, 0.0, -1.0), "right": Vector3.RIGHT, "up": Vector3.UP, "width_m": 16.0, "bank_deg": 0.0, "zone": _default_spawn_zone, "speed_limit_kmh": 60.0, "sector_id": _sector_ids[0] if not _sector_ids.is_empty() else "", "is_on_bridge": false, "edge_id": ""}
	var sq: float = clampf(s_m, 0.0, _total_length_m)
	var lo: int = _bsearch_s(_main_s, sq)
	var t: float = clampf((sq - _main_s[lo]) / maxf(_main_s[lo + 1] - _main_s[lo], 1e-6), 0.0, 1.0)
	var fwd: Vector3 = _main_fwd[lo].lerp(_main_fwd[lo + 1], t).normalized()
	var bank: float = lerpf(_main_bank[lo], _main_bank[lo + 1], t)
	var fr: Array[Vector3] = _compute_banked_frame(fwd if fwd.length_squared() > 0.01 else Vector3(0.0, 0.0, -1.0), bank)
	var pk: int = lo if t < 0.5 else (lo + 1)
	return {
		"pos": _main_pos[lo].lerp(_main_pos[lo + 1], t), "forward": fr[0], "right": fr[1], "up": fr[2],
		"width_m": lerpf(_main_width[lo], _main_width[lo + 1], t), "bank_deg": bank, "zone": _main_zone[pk],
		"speed_limit_kmh": _main_speed[pk], "sector_id": _main_sector[pk], "is_on_bridge": _main_bridge[pk] != 0, "edge_id": _main_edge[pk],
	}

func get_nearest_route_progress(world_pos: Vector3) -> Dictionary:
	var n: int = _main_pos.size()
	if n < 2 or _total_length_m <= 0.0:
		return {"s_m": 0.0, "lateral_m": 0.0, "zone_id": _default_spawn_zone, "zone_label_vi": "", "total_length_m": _total_length_m, "speed_limit_kmh": 60.0, "progress_ratio": 0.0, "sector_id": _sector_ids[0] if not _sector_ids.is_empty() else "", "is_on_bridge": false, "tangent": Vector3(0.0, 0.0, -1.0), "road_pos": Vector3.ZERO, "edge_id": "", "is_on_side_road": false}
	var best_idx: int = _find_nearest_main_idx(world_pos)
	var best_s: float = _main_s[best_idx]; var best_proj: Vector3 = _main_pos[best_idx]
	var min_sq: float = world_pos.distance_squared_to(best_proj)
	for seg_off: int in [-1, 0]:
		var ia: int = best_idx + seg_off
		if ia < 0 or ia + 1 >= n:
			continue
		var pa: Vector3 = _main_pos[ia]; var ab: Vector3 = _main_pos[ia + 1] - pa; var ab_sq: float = ab.length_squared()
		if ab_sq < 1e-8:
			continue
		var t: float = clampf((world_pos - pa).dot(ab) / ab_sq, 0.0, 1.0)
		var proj: Vector3 = pa + ab * t; var d_sq: float = world_pos.distance_squared_to(proj)
		if d_sq < min_sq:
			min_sq = d_sq; best_proj = proj; best_s = lerpf(_main_s[ia], _main_s[ia + 1], t)
	best_s = clampf(best_s, 0.0, _total_length_m)
	var smp: Dictionary = get_spline_sample_at_s(best_s)
	var lat_m: float = (world_pos - best_proj).dot(smp["right"] as Vector3)
	var zone_id: String = str(smp["zone"]); var speed_lim: float = float(smp["speed_limit_kmh"])
	var is_br: bool = bool(smp["is_on_bridge"]); var edge_id: String = str(smp["edge_id"]); var on_side: bool = false
	var main_hw: float = float(smp["width_m"]) * 0.5
	var main_xz_dist: float = Vector2(world_pos.x - best_proj.x, world_pos.z - best_proj.z).length()
	var off_xz: bool = absf(lat_m) > main_hw + 2.0 or main_xz_dist > main_hw + 2.0
	var under_br: bool = (not off_xz) and is_br and (best_proj.y - world_pos.y) > 2.5
	var over_tunnel: bool = (not off_xz) and (world_pos.y - best_proj.y) > 2.5
	if off_xz or under_br or over_tunnel:
		var ns: Dictionary = query_nearest_drivable_surface(Vector2(world_pos.x, world_pos.z), edge_id, true)
		var neid: String = str(ns.get("edge_id", ""))
		if bool(ns.get("found", false)) and _edges.has(neid) and float(ns["dist_m"]) <= float(ns["half_w"]) + 3.5:
			var ed: Dictionary = _edges[neid] as Dictionary
			if not bool(ed["is_mainline"]) and (off_xz or absf(world_pos.y - float(ns["road_y"])) <= 3.0):
				if str(ed.get("profile", "")) != "frontage_2lane":
					zone_id = str(ed["zone_id"]) if not str(ed["zone_id"]).is_empty() else zone_id
				speed_lim = float(ed["speed_limit_kmh"]); is_br = bool(ed["bridge"]); edge_id = neid; on_side = true
	var lvi: String = str((_zones[zone_id] as Dictionary).get("label_vi", zone_id)) if _zones.has(zone_id) else zone_id
	return {
		"s_m": best_s, "lateral_m": lat_m, "zone_id": zone_id, "zone_label_vi": lvi, "total_length_m": _total_length_m,
		"speed_limit_kmh": speed_lim, "progress_ratio": clampf(best_s / maxf(_total_length_m, 1.0), 0.0, 1.0),
		"sector_id": str(smp["sector_id"]), "is_on_bridge": is_br, "tangent": smp["forward"] as Vector3, "road_pos": smp["pos"] as Vector3,
		"edge_id": edge_id, "is_on_side_road": on_side,
	}

func get_sector_edges(sector_id: String) -> Array[Dictionary]:
	var out: Array[Dictionary] = []
	for eid_v: Variant in (_sector_edges.get(sector_id, []) as Array):
		if _edges.has(str(eid_v)):
			out.append(_edges[str(eid_v)] as Dictionary)
	return out

func get_sector_nodes(sector_id: String) -> Array[Dictionary]:
	var out: Array[Dictionary] = []; _append_dict_list(_sector_nodes.get(sector_id, []), out); return out

func get_sector_interact_zones(sector_id: String) -> Array[Dictionary]:
	var out: Array[Dictionary] = []; _append_dict_list(_sector_interacts.get(sector_id, []), out); return out

func sample_edge_frame(edge_id: String, local_s_m: float) -> Dictionary:
	if not _edges.has(edge_id):
		return get_spline_sample_at_s(local_s_m)
	var ed: Dictionary = _edges[edge_id] as Dictionary
	var ls: PackedFloat32Array = ed["lut_s"]; var lpos: PackedVector3Array = ed["lut_pos"]
	var lfwd: PackedVector3Array = ed["lut_fwd"]; var lw: PackedFloat32Array = ed["lut_width"]; var lb: PackedFloat32Array = ed["lut_bank"]
	if ls.size() < 2:
		return get_spline_sample_at_s(0.0)
	var sq: float = clampf(local_s_m, 0.0, ls[ls.size() - 1])
	var lo: int = _bsearch_s(ls, sq)
	var t: float = clampf((sq - ls[lo]) / maxf(ls[lo + 1] - ls[lo], 1e-6), 0.0, 1.0)
	var fwd: Vector3 = lfwd[lo].lerp(lfwd[lo + 1], t).normalized()
	var bank: float = lerpf(lb[lo], lb[lo + 1], t)
	var fr: Array[Vector3] = _compute_banked_frame(fwd if fwd.length_squared() > 0.01 else Vector3(0.0, 0.0, -1.0), bank)
	return {
		"pos": lpos[lo].lerp(lpos[lo + 1], t), "forward": fr[0], "right": fr[1], "up": fr[2],
		"width_m": lerpf(lw[lo], lw[lo + 1], t), "bank_deg": bank, "s_local": sq,
		"s_global": float(ed["s_global_start"]) + sq, "profile": str(ed["profile"]), "zone": str(ed["zone_id"]), "bridge": bool(ed["bridge"]),
	}

func generate_edge_stations(edge_id: String, step_m: float = 4.0) -> Array[Dictionary]:
	var out: Array[Dictionary] = []; var lm: float = get_edge_length(edge_id)
	if lm <= 0.1:
		return out
	var s: float = 0.0; var step: float = maxf(step_m, 1.0)
	while s < lm - 0.15:
		out.append(sample_edge_frame(edge_id, s)); s += step
	out.append(sample_edge_frame(edge_id, lm))
	return out

func query_nearest_drivable_surface(world_xz: Vector2, ignore_edge_id: String = "", exclude_mainline: bool = false) -> Dictionary:
	if _surf_pos.is_empty():
		return {"found": false, "dist_m": INF, "road_y": 0.0, "half_w": 0.0, "bridge": false, "edge_id": "", "center_xz": Vector2.ZERO}
	var cx: int = int(floor(world_xz.x / SPATIAL_CELL_M)); var cz: int = int(floor(world_xz.y / SPATIAL_CELL_M))
	var best_sq: float = INF; var best_i: int = -1
	for dz: int in range(-1, 2):
		for dx: int in range(-1, 2):
			var cell: Vector2i = Vector2i(cx + dx, cz + dz)
			if not _surf_grid.has(cell):
				continue
			for idx: int in (_surf_grid[cell] as PackedInt32Array):
				if exclude_mainline and _surf_mainline[idx] != 0:
					continue
				if not ignore_edge_id.is_empty() and _edge_order[_surf_edge_idx[idx]] == ignore_edge_id:
					continue
				var p: Vector3 = _surf_pos[idx]
				var d_sq: float = (world_xz.x - p.x) * (world_xz.x - p.x) + (world_xz.y - p.z) * (world_xz.y - p.z)
				if d_sq < best_sq:
					best_sq = d_sq; best_i = idx
	if best_i < 0:
		return {"found": false, "dist_m": INF, "road_y": 0.0, "half_w": 0.0, "bridge": false, "edge_id": "", "center_xz": Vector2.ZERO}
	return {"found": true, "dist_m": sqrt(best_sq), "road_y": _surf_pos[best_i].y, "half_w": _surf_half_w[best_i], "bridge": _surf_bridge[best_i] != 0, "edge_id": _edge_order[_surf_edge_idx[best_i]], "center_xz": Vector2(_surf_pos[best_i].x, _surf_pos[best_i].z)}

func is_point_on_flat_terrace(world_xz: Vector2) -> bool:
	for lot: Dictionary in _flat_terrace_lots:
		if (lot["rect"] as Rect2).has_point(world_xz) and Geometry2D.is_point_in_polygon(world_xz, lot["poly"] as PackedVector2Array):
			return true
	return false

func _find_nearest_main_idx(wp: Vector3) -> int:
	var n: int = _main_pos.size(); var best_i: int = 0; var best_sq: float = INF; var local_ok: bool = false
	if _last_lut_idx >= 0 and _last_lut_idx < n and _last_query_pos.is_finite() and wp.distance_squared_to(_last_query_pos) <= LOCAL_CURSOR_MAX_SQ:
		for off: int in range(-LOCAL_CURSOR_HALF_WIN, LOCAL_CURSOR_HALF_WIN + 1):
			var idx: int = clampi(_last_lut_idx + off, 0, n - 1); var d_sq: float = wp.distance_squared_to(_main_pos[idx])
			if d_sq < best_sq:
				best_sq = d_sq; best_i = idx
		local_ok = best_sq <= LOCAL_CURSOR_FB_SQ
	if not local_ok:
		var c_idx: int = 0; best_sq = INF; var i: int = 0
		while i < n:
			var d_sq: float = wp.distance_squared_to(_main_pos[i])
			if d_sq < best_sq:
				best_sq = d_sq; c_idx = i
			i += 8
		best_i = c_idx; best_sq = INF
		for off: int in range(-8, 9):
			var idx: int = clampi(c_idx + off, 0, n - 1); var d_sq: float = wp.distance_squared_to(_main_pos[idx])
			if d_sq < best_sq:
				best_sq = d_sq; best_i = idx
	_last_lut_idx = best_i; _last_query_pos = wp
	return best_i

func _ingest_sector_graph(sector_id: String, sec_json: Dictionary, s_base: float) -> float:
	_merge_zones(sec_json.get("zones", {}), sector_id); _append_dict_list(sec_json.get("pois", []), _pois); _ingest_flat_terrace_lots(sec_json.get("paved_lots", []))
	var iz: Array[Dictionary] = []; _append_dict_list(sec_json.get("interact_zones", []), iz); _sector_interacts[sector_id] = iz
	var gsrc: Dictionary = sec_json.get("road_graph", sec_json) as Dictionary
	var nodes_arr: Array[Dictionary] = []; _append_dict_list(gsrc.get("nodes", sec_json.get("nodes", [])), nodes_arr); _sector_nodes[sector_id] = nodes_arr
	var sec_eids: Array[String] = []; var run_s: float = s_base
	var raw_edges: Variant = gsrc.get("edges", sec_json.get("edges", []))
	if raw_edges is Array:
		for ev: Variant in (raw_edges as Array):
			if not (ev is Dictionary): continue
			var ed: Dictionary = _build_edge_entry(sector_id, ev as Dictionary, run_s)
			if ed.is_empty(): continue
			var eid: String = str(ed["id"])
			_edges[eid] = ed; _edge_order.append(eid); sec_eids.append(eid)
			if bool(ed["is_mainline"]):
				_append_edge_to_mainline(ed, run_s); run_s += float(ed["length_m"])
	_sector_edges[sector_id] = sec_eids
	return run_s

func _ingest_flat_terrace_lots(raw_lots: Variant) -> void:
	if not (raw_lots is Array): return
	for lv: Variant in (raw_lots as Array):
		if not (lv is Dictionary) or not bool((lv as Dictionary).get("flat_terrace", false)): continue
		var rpts: Variant = (lv as Dictionary).get("points_xz", (lv as Dictionary).get("polygon_xz", (lv as Dictionary).get("pts", [])))
		if not (rpts is Array): continue
		var poly: PackedVector2Array = PackedVector2Array(); var pmin: Vector2 = Vector2(INF, INF); var pmax: Vector2 = Vector2(-INF, -INF)
		for pv: Variant in (rpts as Array):
			if pv is Array and (pv as Array).size() >= 2:
				var a: Array = pv as Array; var p: Vector2 = Vector2(float(a[0]), float(a[2])) if a.size() >= 3 else Vector2(float(a[0]), float(a[1]))
				if poly.is_empty() or poly[poly.size() - 1].distance_squared_to(p) > 0.04:
					poly.append(p); pmin = Vector2(minf(pmin.x, p.x), minf(pmin.y, p.y)); pmax = Vector2(maxf(pmax.x, p.x), maxf(pmax.y, p.y))
		if poly.size() >= 2 and poly[0].distance_squared_to(poly[poly.size() - 1]) <= 0.04: poly.remove_at(poly.size() - 1)
		if poly.size() >= 3: _flat_terrace_lots.append({"rect": Rect2(pmin, pmax - pmin).grow(0.5), "poly": poly})

func _build_edge_entry(sector_id: String, raw_e: Dictionary, s_base: float) -> Dictionary:
	var raw_cps: Variant = raw_e.get("control_points", [])
	if not (raw_cps is Array) or (raw_cps as Array).size() < 2:
		return {}
	var def_w: float = maxf(float(raw_e.get("width_m", 16.0)), 4.0)
	var cp_pos: PackedVector3Array = PackedVector3Array(); var cp_w: PackedFloat32Array = PackedFloat32Array(); var cp_b: PackedFloat32Array = PackedFloat32Array()
	for cpv: Variant in (raw_cps as Array):
		if cpv is Array and (cpv as Array).size() >= 3:
			var a: Array = cpv as Array
			cp_pos.append(Vector3(float(a[0]), float(a[1]), float(a[2])))
			cp_b.append(float(a[3]) if a.size() >= 4 else 0.0); cp_w.append(float(a[4]) if a.size() >= 5 else def_w)
		elif cpv is Dictionary:
			var d: Dictionary = cpv as Dictionary
			cp_pos.append(Vector3(float(d.get("x", 0.0)), float(d.get("y", 0.0)), float(d.get("z", 0.0))))
			cp_b.append(float(d.get("bank_deg", 0.0))); cp_w.append(maxf(float(d.get("width_m", def_w)), 4.0))
	if cp_pos.size() < 2:
		return {}
	var seg_cnt: int = cp_pos.size() - 1; var tot_n: int = seg_cnt * LUT_SUBSTEPS + 1
	var ls: PackedFloat32Array = PackedFloat32Array(); var lpos: PackedVector3Array = PackedVector3Array()
	var lfwd: PackedVector3Array = PackedVector3Array(); var lw: PackedFloat32Array = PackedFloat32Array(); var lb: PackedFloat32Array = PackedFloat32Array()
	ls.resize(tot_n); lpos.resize(tot_n); lfwd.resize(tot_n); lw.resize(tot_n); lb.resize(tot_n)
	var idx: int = 0; var acc_s: float = 0.0; var prev_p: Vector3 = cp_pos[0]
	for seg: int in range(seg_cnt):
		var p0: Vector3 = cp_pos[maxi(seg - 1, 0)]; var p1: Vector3 = cp_pos[seg]
		var p2: Vector3 = cp_pos[mini(seg + 1, cp_pos.size() - 1)]; var p3: Vector3 = cp_pos[mini(seg + 2, cp_pos.size() - 1)]
		for sub: int in range(LUT_SUBSTEPS if seg < seg_cnt - 1 else (LUT_SUBSTEPS + 1)):
			var t: float = float(sub) / float(LUT_SUBSTEPS)
			var pt: Vector3 = _catmull_rom(p0, p1, p2, p3, t); var tv: Vector3 = _catmull_rom_tan(p0, p1, p2, p3, t)
			if tv.length_squared() < 1e-6:
				tv = p2 - p1
			if idx > 0:
				acc_s += prev_p.distance_to(pt)
			prev_p = pt; ls[idx] = acc_s; lpos[idx] = pt
			lfwd[idx] = tv.normalized() if tv.length_squared() > 1e-8 else Vector3(0.0, 0.0, -1.0)
			lw[idx] = lerpf(cp_w[seg], cp_w[seg + 1], t); lb[idx] = lerpf(cp_b[seg], cp_b[seg + 1], t)
			idx += 1
	var eid: String = str(raw_e.get("id", "edge_%d" % _edge_order.size())).strip_edges()
	var prof: String = str(raw_e.get("profile", "urban_4lane")).strip_edges()
	var zid: String = str(raw_e.get("zone_id", raw_e.get("zone", _default_spawn_zone))).strip_edges()
	return {
		"id": eid, "sector_id": sector_id, "from": str(raw_e.get("from", "")), "to": str(raw_e.get("to", "")),
		"profile": prof, "lanes_fwd": int(raw_e.get("lanes_fwd", 2)), "lanes_rev": int(raw_e.get("lanes_rev", 2)),
		"width_m": def_w, "speed_limit_kmh": float(raw_e.get("speed_limit_kmh", _GC.ZONE_SPEED_LIMITS_KMH.get(zid, 60.0))),
		"bridge": bool(raw_e.get("bridge", prof == "bridge_4lane")), "is_mainline": bool(raw_e.get("is_mainline", false)),
		"zone_id": zid, "s_global_start": float(raw_e.get("s_start_m", s_base)), "length_m": acc_s,
		"lut_s": ls, "lut_pos": lpos, "lut_fwd": lfwd, "lut_width": lw, "lut_bank": lb,
	}

func _append_edge_to_mainline(ed: Dictionary, s_off: float) -> void:
	var ls: PackedFloat32Array = ed["lut_s"]; var lpos: PackedVector3Array = ed["lut_pos"]
	var lfwd: PackedVector3Array = ed["lut_fwd"]; var lw: PackedFloat32Array = ed["lut_width"]; var lb: PackedFloat32Array = ed["lut_bank"]
	var i0: int = 1 if (not _main_s.is_empty() and _main_pos[_main_pos.size() - 1].distance_to(lpos[0]) < 0.25) else 0
	var br_b: int = 1 if bool(ed["bridge"]) else 0
	for i: int in range(i0, ls.size()):
		var gs: float = s_off + ls[i]
		_main_s.append(gs); _main_pos.append(lpos[i]); _main_fwd.append(lfwd[i]); _main_width.append(lw[i]); _main_bank.append(lb[i])
		_main_zone.append(_resolve_zone_at_s(gs, str(ed["zone_id"]))); _main_sector.append(str(ed["sector_id"]))
		_main_edge.append(str(ed["id"])); _main_speed.append(float(ed["speed_limit_kmh"])); _main_bridge.append(br_b)

func _build_drivable_surface_grid() -> void:
	_surf_pos = PackedVector3Array(); _surf_half_w = PackedFloat32Array(); _surf_bridge = PackedByteArray(); _surf_mainline = PackedByteArray(); _surf_edge_idx = PackedInt32Array(); _surf_grid.clear()
	for ei: int in range(_edge_order.size()):
		var eid: String = _edge_order[ei]; var ed: Dictionary = _edges[eid] as Dictionary
		var lm: float = float(ed["length_m"]); var br_b: int = 1 if bool(ed["bridge"]) else 0; var ml_b: int = 1 if bool(ed["is_mainline"]) else 0; var s: float = 0.0
		while s <= lm + 0.05:
			var smp: Dictionary = sample_edge_frame(eid, minf(s, lm)); var p: Vector3 = smp["pos"] as Vector3
			var idx: int = _surf_pos.size()
			_surf_pos.append(p); _surf_half_w.append(float(smp["width_m"]) * 0.5); _surf_bridge.append(br_b); _surf_mainline.append(ml_b); _surf_edge_idx.append(ei)
			var cell: Vector2i = Vector2i(int(floor(p.x / SPATIAL_CELL_M)), int(floor(p.z / SPATIAL_CELL_M)))
			var bk: PackedInt32Array = _surf_grid.get(cell, PackedInt32Array()); bk.append(idx); _surf_grid[cell] = bk
			if s >= lm:
				break
			s = minf(s + 5.0, lm)

func _resolve_manifest_dict(route_id: String, route_dict: Dictionary) -> Dictionary:
	if not route_dict.is_empty() and route_dict.has("sectors"):
		return route_dict.duplicate(true)
	var mp: String = str(route_dict.get("manifest_path", route_dict.get("detail_path", ""))).strip_edges()
	if not mp.is_empty() and FileAccess.file_exists(mp):
		var ld: Dictionary = _load_json_dict(mp)
		if ld.has("sectors"):
			return ld
	return _load_json_dict("res://data/routes/%s/route_manifest.json" % route_id)

func _merge_zones(raw_zones: Variant, sector_id: String) -> void:
	if not (raw_zones is Dictionary):
		return
	for zk: Variant in (raw_zones as Dictionary).keys():
		var zv: Variant = (raw_zones as Dictionary)[zk]
		if zv is Dictionary:
			var zd: Dictionary = (zv as Dictionary).duplicate(true)
			if not sector_id.is_empty() and not zd.has("sector_id"):
				zd["sector_id"] = sector_id
			_zones[str(zk).strip_edges()] = zd

func _resolve_zone_at_s(s_m: float, fallback_z: String) -> String:
	for zk: Variant in _zones.keys():
		var zd: Dictionary = _zones[zk] as Dictionary
		var zs: float = float(zd.get("s_start_m", zd.get("s_start", -1.0)))
		var ze: float = float(zd.get("s_end_m", zd.get("s_end", -1.0)))
		if zs >= 0.0 and ze > zs and s_m >= zs and s_m <= ze:
			return str(zk)
	return fallback_z if not fallback_z.is_empty() else _default_spawn_zone

func _resolve_spawn_forward(zi: Dictionary, sp: Vector3) -> Vector3:
	var rf: Variant = zi.get("spawn_forward", null)
	if rf is Array and (rf as Array).size() >= 3:
		var v: Vector3 = Vector3(float((rf as Array)[0]), float((rf as Array)[1]), float((rf as Array)[2]))
		if v.length_squared() > 1e-4:
			return v.normalized()
	if zi.has("spawn_yaw_rad"):
		var yr: float = float(zi["spawn_yaw_rad"]); return Vector3(-sin(yr), 0.0, -cos(yr)).normalized()
	if zi.has("spawn_yaw_deg"):
		var yd: float = deg_to_rad(float(zi["spawn_yaw_deg"])); return Vector3(-sin(yd), 0.0, -cos(yd)).normalized()
	var eid: String = str(zi.get("spawn_edge_id", zi.get("edge_id", ""))).strip_edges()
	if not eid.is_empty() and _edges.has(eid):
		return sample_edge_frame(eid, float(zi.get("edge_s_m", zi.get("spawn_s_m", 0.0))))["forward"] as Vector3
	return get_nearest_route_progress(sp)["tangent"] as Vector3 if _main_s.size() >= 2 else Vector3(0.0, 0.0, -1.0)

static func _append_dict_list(raw: Variant, target: Array[Dictionary]) -> void:
	if raw is Array:
		for item: Variant in (raw as Array):
			if item is Dictionary:
				target.append((item as Dictionary).duplicate(true))

static func _bsearch_s(arr: PackedFloat32Array, sq: float) -> int:
	var lo: int = 0; var hi: int = arr.size() - 2
	while lo < hi:
		var mid: int = (lo + hi + 1) >> 1
		if arr[mid] <= sq: lo = mid
		else: hi = mid - 1
	return lo

static func _catmull_rom(p0: Vector3, p1: Vector3, p2: Vector3, p3: Vector3, t: float) -> Vector3:
	var t2: float = t * t
	return 0.5 * ((2.0 * p1) + (-p0 + p2) * t + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2 + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t2 * t)

static func _catmull_rom_tan(p0: Vector3, p1: Vector3, p2: Vector3, p3: Vector3, t: float) -> Vector3:
	return 0.5 * ((-p0 + p2) + (4.0 * p0 - 10.0 * p1 + 8.0 * p2 - 2.0 * p3) * t + (-3.0 * p0 + 9.0 * p1 - 9.0 * p2 + 3.0 * p3) * t * t)

static func _compute_banked_frame(forward: Vector3, bank_deg: float) -> Array[Vector3]:
	var fwd: Vector3 = forward.normalized(); var rv: Vector3 = fwd.cross(Vector3.UP)
	rv = rv.normalized() if rv.length_squared() >= 1e-6 else Vector3.RIGHT
	if absf(bank_deg) > 0.001: rv = rv.rotated(fwd, deg_to_rad(bank_deg)).normalized()
	return [fwd, rv, rv.cross(fwd).normalized()]

static func _load_json_dict(res_path: String) -> Dictionary:
	if res_path.is_empty() or not FileAccess.file_exists(res_path): return {}
	var f: FileAccess = FileAccess.open(res_path, FileAccess.READ)
	if f == null: return {}
	var parsed: Variant = JSON.parse_string(f.get_as_text()); f.close()
	return parsed as Dictionary if parsed is Dictionary else {}
