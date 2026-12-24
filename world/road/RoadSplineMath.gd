extends RefCounted

# Catmull-Rom Spline LUT, Surface Perturbation Math, O(1) Local-Cursor Progress,
# Adaptive Station Generation & Non-Adjacent Road Clearance Table.

const _GC := preload("res://core/GameConstants.gd")

const ZONE_ORDER: Array = ["yard", "bumps", "mountain", "highway"]
const ROAD_STEP_DEFAULT: float = 3.0
const ROAD_STEP_HAIRPIN: float = 2.0
const ROAD_STEP_FEATURES: float = 0.75
const ROAD_STEP_SPEEDBUMP: float = 0.35
const SPEEDBUMP_MARGIN_M: float = 1.6
const LUT_SUBSTEPS_PER_CP: int = 8
const LOCAL_CURSOR_MAX_DIST_SQ: float = 2500.0
const LOCAL_CURSOR_LUT_HALF_WINDOW: int = 28
const LOCAL_CURSOR_FALLBACK_DIST_SQ: float = 900.0

var is_closed_loop: bool = true
var total_length_m: float = 0.0
var control_points: Array[Dictionary] = []
var zones: Dictionary = {}
var surface_features: Array[Dictionary] = []

var _lut_s: PackedFloat32Array = PackedFloat32Array()
var _lut_pos: PackedVector3Array = PackedVector3Array()
var _lut_forward: PackedVector3Array = PackedVector3Array()
var _lut_right: PackedVector3Array = PackedVector3Array()
var _lut_up: PackedVector3Array = PackedVector3Array()
var _lut_width: PackedFloat32Array = PackedFloat32Array()
var _lut_bank: PackedFloat32Array = PackedFloat32Array()
var _lut_zone: PackedStringArray = PackedStringArray()

var _coarse_pos: PackedVector3Array = PackedVector3Array()
var _coarse_s: PackedFloat32Array = PackedFloat32Array()
var _coarse_half_w: PackedFloat32Array = PackedFloat32Array()
var _coarse_grid: Dictionary = {}

var _last_nearest_lut_idx: int = -1
var _last_nearest_query_pos: Vector3 = Vector3(INF, INF, INF)


func clear() -> void:
	is_closed_loop = true
	total_length_m = 0.0
	control_points.clear()
	zones.clear()
	surface_features.clear()

	_lut_s = PackedFloat32Array()
	_lut_pos = PackedVector3Array()
	_lut_forward = PackedVector3Array()
	_lut_right = PackedVector3Array()
	_lut_up = PackedVector3Array()
	_lut_width = PackedFloat32Array()
	_lut_bank = PackedFloat32Array()
	_lut_zone = PackedStringArray()

	_coarse_pos = PackedVector3Array()
	_coarse_s = PackedFloat32Array()
	_coarse_half_w = PackedFloat32Array()
	_coarse_grid.clear()

	_last_nearest_lut_idx = -1
	_last_nearest_query_pos = Vector3(INF, INF, INF)


func setup_route_data(
	closed_loop: bool,
	zones_in: Dictionary,
	cps_in: Array[Dictionary],
	features_in: Array[Dictionary]
) -> bool:
	clear()
	is_closed_loop = closed_loop
	zones = zones_in.duplicate(true)
	control_points = cps_in
	surface_features = features_in
	build_spline_lut()
	return total_length_m > 1.0


func get_zones_info() -> Dictionary:
	return zones.duplicate(true)


func get_route_total_length() -> float:
	return total_length_m


func get_zone_spawn_transform(zone_id: String) -> Transform3D:
	if _lut_s.is_empty():
		return Transform3D(Basis.IDENTITY, Vector3(0.0, 0.35, 0.0))

	var zone_key: String = zone_id.strip_edges()
	if not zones.has(zone_key):
		zone_key = "yard" if zones.has("yard") else (str(zones.keys()[0]) if not zones.is_empty() else "")

	var s_m: float = 55.0
	var lateral_m: float = 0.0
	if not zone_key.is_empty() and zones.has(zone_key):
		var zinfo: Dictionary = zones[zone_key] as Dictionary
		s_m = float(zinfo.get("s_m", 0.0))
		lateral_m = float(zinfo.get("lateral_offset_m", 0.0))

	return get_clear_lane_transform(s_m, lateral_m)


func get_clear_lane_transform(s_m: float, lateral_m: float = 0.0) -> Transform3D:
	if _lut_s.is_empty():
		return Transform3D(Basis.IDENTITY, Vector3(0.0, 0.35, 0.0))

	var sample: Dictionary = get_spline_sample_at_s(s_m)
	var pos: Vector3 = sample["pos"]
	var forward: Vector3 = sample["forward"]
	var right: Vector3 = sample["right"]
	var up: Vector3 = sample["up"]
	var width_m: float = float(sample["width_m"])

	var pert: float = eval_surface_perturbation(s_m, lateral_m, width_m)
	var surface_pos: Vector3 = pos + right * lateral_m + up * pert
	var spawn_pos: Vector3 = surface_pos + up * 0.35
	var basis: Basis = Basis(right, up, -forward).orthonormalized()
	return Transform3D(basis, spawn_pos)


func get_nearest_route_progress(world_pos: Vector3) -> Dictionary:
	var n: int = _lut_pos.size()
	if n < 2 or total_length_m <= 0.0:
		return {
			"s_m": 0.0,
			"zone_id": "yard",
			"zone_label_vi": "",
			"total_length_m": total_length_m,
			"lateral_m": 0.0,
		}

	var best_idx: int = 0
	var best_dist_sq: float = INF
	var used_local_cursor: bool = false

	# O(1) local-cursor window scan when query moved <= 50m from previous frame
	if (
		_last_nearest_lut_idx >= 0
		and _last_nearest_lut_idx < n
		and _last_nearest_query_pos.is_finite()
		and world_pos.distance_squared_to(_last_nearest_query_pos) <= LOCAL_CURSOR_MAX_DIST_SQ
	):
		for offset: int in range(-LOCAL_CURSOR_LUT_HALF_WINDOW, LOCAL_CURSOR_LUT_HALF_WINDOW + 1):
			var idx: int = _last_nearest_lut_idx + offset
			idx = posmod(idx, n - 1) if is_closed_loop else clampi(idx, 0, n - 1)
			var d_sq: float = world_pos.distance_squared_to(_lut_pos[idx])
			if d_sq < best_dist_sq:
				best_dist_sq = d_sq
				best_idx = idx
		if best_dist_sq <= LOCAL_CURSOR_FALLBACK_DIST_SQ:
			used_local_cursor = true

	if not used_local_cursor:
		var stride: int = 8
		var best_coarse_idx: int = 0
		best_dist_sq = INF
		var i: int = 0
		while i < n:
			var d_sq: float = world_pos.distance_squared_to(_lut_pos[i])
			if d_sq < best_dist_sq:
				best_dist_sq = d_sq
				best_coarse_idx = i
			i += stride

		best_idx = best_coarse_idx
		best_dist_sq = INF
		for offset: int in range(-stride, stride + 1):
			var idx: int = best_coarse_idx + offset
			idx = posmod(idx, n - 1) if is_closed_loop else clampi(idx, 0, n - 1)
			var d_sq: float = world_pos.distance_squared_to(_lut_pos[idx])
			if d_sq < best_dist_sq:
				best_dist_sq = d_sq
				best_idx = idx

	_last_nearest_lut_idx = best_idx
	_last_nearest_query_pos = world_pos

	# Refine continuously onto the adjacent LUT segments
	var best_s: float = _lut_s[best_idx]
	var best_proj: Vector3 = _lut_pos[best_idx]
	var min_seg_dist_sq: float = best_dist_sq

	for seg_off: int in range(-1, 1):
		var idx_a: int = best_idx + seg_off
		var idx_b: int = idx_a + 1
		if is_closed_loop:
			idx_a = posmod(idx_a, n - 1)
			idx_b = idx_a + 1
		elif idx_a < 0 or idx_b >= n:
			continue
		var pa: Vector3 = _lut_pos[idx_a]
		var pb: Vector3 = _lut_pos[idx_b]
		var ab: Vector3 = pb - pa
		var ab_len_sq: float = ab.length_squared()
		if ab_len_sq < 1e-8:
			continue
		var t: float = clampf((world_pos - pa).dot(ab) / ab_len_sq, 0.0, 1.0)
		var proj: Vector3 = pa + ab * t
		var d_sq: float = world_pos.distance_squared_to(proj)
		if d_sq < min_seg_dist_sq:
			min_seg_dist_sq = d_sq
			best_proj = proj
			best_s = lerpf(_lut_s[idx_a], _lut_s[idx_b], t)

	best_s = fposmod(best_s, total_length_m) if is_closed_loop else clampf(best_s, 0.0, total_length_m)

	var sample: Dictionary = get_spline_sample_at_s(best_s)
	var right_vec: Vector3 = sample["right"]
	var lateral_m: float = (world_pos - best_proj).dot(right_vec)
	var zone_id: String = resolve_zone_id_at_s(best_s, str(sample["zone"]))
	var zone_label_vi: String = ""
	if zones.has(zone_id):
		zone_label_vi = str((zones[zone_id] as Dictionary).get("label_vi", zone_id))

	return {
		"s_m": best_s,
		"zone_id": zone_id,
		"zone_label_vi": zone_label_vi,
		"total_length_m": total_length_m,
		"lateral_m": lateral_m,
	}


func get_spline_sample_at_s(s_m: float) -> Dictionary:
	var n: int = _lut_s.size()
	if n < 2 or total_length_m <= 0.0:
		return {
			"pos": Vector3.ZERO,
			"forward": Vector3(0.0, 0.0, -1.0),
			"right": Vector3(1.0, 0.0, 0.0),
			"up": Vector3(0.0, 1.0, 0.0),
			"width_m": 12.0,
			"bank_deg": 0.0,
			"zone": "yard",
		}

	var s_q: float = fposmod(s_m, total_length_m) if is_closed_loop else clampf(s_m, 0.0, total_length_m)

	var lo: int = 0
	var hi: int = n - 2
	while lo < hi:
		var mid: int = (lo + hi + 1) >> 1
		if _lut_s[mid] <= s_q:
			lo = mid
		else:
			hi = mid - 1

	var s0: float = _lut_s[lo]
	var s1: float = _lut_s[lo + 1]
	var t: float = clampf((s_q - s0) / maxf(s1 - s0, 1e-6), 0.0, 1.0)

	var pos: Vector3 = _lut_pos[lo].lerp(_lut_pos[lo + 1], t)
	var forward: Vector3 = _lut_forward[lo].lerp(_lut_forward[lo + 1], t).normalized()
	if forward.length_squared() < 0.01:
		forward = Vector3(0.0, 0.0, -1.0)
	var width_m: float = lerpf(_lut_width[lo], _lut_width[lo + 1], t)
	var bank_deg: float = lerpf(_lut_bank[lo], _lut_bank[lo + 1], t)
	var frame: Array[Vector3] = _compute_banked_frame(forward, bank_deg)
	var zone_id: String = resolve_zone_id_at_s(s_q, _lut_zone[lo])

	return {
		"pos": pos,
		"forward": frame[0],
		"right": frame[1],
		"up": frame[2],
		"width_m": width_m,
		"bank_deg": bank_deg,
		"zone": zone_id,
	}


func compute_signed_kappa_at_s(s_m: float) -> float:
	var f_prev: Vector3 = get_spline_sample_at_s(s_m - 4.0)["forward"] as Vector3
	var f_next: Vector3 = get_spline_sample_at_s(s_m + 4.0)["forward"] as Vector3
	var flat_p: Vector2 = Vector2(f_prev.x, f_prev.z).normalized()
	var flat_n: Vector2 = Vector2(f_next.x, f_next.z).normalized()
	var cross_2d: float = flat_p.x * flat_n.y - flat_p.y * flat_n.x
	var dot_2d: float = clampf(flat_p.dot(flat_n), -1.0, 1.0)
	# Positive kappa = turning RIGHT (+right), Negative kappa = turning LEFT (-right)
	return atan2(cross_2d, dot_2d) / 8.0


func build_spline_lut() -> void:
	var cp_count: int = control_points.size()
	var seg_count: int = cp_count if is_closed_loop else (cp_count - 1)
	var total_samples: int = seg_count * LUT_SUBSTEPS_PER_CP + 1

	_lut_s.resize(total_samples)
	_lut_pos.resize(total_samples)
	_lut_forward.resize(total_samples)
	_lut_right.resize(total_samples)
	_lut_up.resize(total_samples)
	_lut_width.resize(total_samples)
	_lut_bank.resize(total_samples)
	_lut_zone.resize(total_samples)

	var cp_pos: PackedVector3Array = PackedVector3Array()
	var cp_w: PackedFloat32Array = PackedFloat32Array()
	var cp_b: PackedFloat32Array = PackedFloat32Array()
	var cp_z: PackedStringArray = PackedStringArray()
	cp_pos.resize(cp_count)
	cp_w.resize(cp_count)
	cp_b.resize(cp_count)
	cp_z.resize(cp_count)

	for i: int in range(cp_count):
		var d: Dictionary = control_points[i]
		cp_pos[i] = Vector3(float(d.get("x", 0.0)), float(d.get("y", 0.0)), float(d.get("z", 0.0)))
		cp_w[i] = maxf(float(d.get("width_m", 10.0)), 4.0)
		cp_b[i] = float(d.get("bank_deg", 0.0))
		cp_z[i] = str(d.get("zone", "yard"))

	var idx: int = 0
	var accum_s: float = 0.0
	var prev_p: Vector3 = Vector3.ZERO

	for seg: int in range(seg_count):
		var i0: int = posmod(seg - 1, cp_count) if is_closed_loop else maxi(seg - 1, 0)
		var i1: int = seg
		var i2: int = posmod(seg + 1, cp_count) if is_closed_loop else mini(seg + 1, cp_count - 1)
		var i3: int = posmod(seg + 2, cp_count) if is_closed_loop else mini(seg + 2, cp_count - 1)

		var p0: Vector3 = cp_pos[i0]
		var p1: Vector3 = cp_pos[i1]
		var p2: Vector3 = cp_pos[i2]
		var p3: Vector3 = cp_pos[i3]

		var sub_end: int = LUT_SUBSTEPS_PER_CP if seg < seg_count - 1 else (LUT_SUBSTEPS_PER_CP + 1)
		for sub: int in range(sub_end):
			var t: float = float(sub) / float(LUT_SUBSTEPS_PER_CP)
			var pt: Vector3 = _catmull_rom_vec3(p0, p1, p2, p3, t)
			var tan_vec: Vector3 = _catmull_rom_tangent(p0, p1, p2, p3, t)
			if tan_vec.length_squared() < 1e-6:
				tan_vec = (p2 - p1)
			var fwd: Vector3 = tan_vec.normalized()
			var w: float = lerpf(cp_w[i1], cp_w[i2], t)
			var b: float = lerpf(cp_b[i1], cp_b[i2], t)
			var frame: Array[Vector3] = _compute_banked_frame(fwd, b)

			if idx > 0:
				accum_s += prev_p.distance_to(pt)
			prev_p = pt

			_lut_s[idx] = accum_s
			_lut_pos[idx] = pt
			_lut_forward[idx] = frame[0]
			_lut_right[idx] = frame[1]
			_lut_up[idx] = frame[2]
			_lut_width[idx] = w
			_lut_bank[idx] = b
			_lut_zone[idx] = cp_z[i1] if t < 0.5 else cp_z[i2]
			idx += 1

	total_length_m = accum_s


func resolve_zone_id_at_s(s_m: float, fallback_zone: String) -> String:
	for z_key: String in ZONE_ORDER:
		if not zones.has(z_key):
			continue
		var zd: Dictionary = zones[z_key] as Dictionary
		var zs: float = float(zd.get("s_start", -1.0))
		var ze: float = float(zd.get("s_end", -1.0))
		if zs >= 0.0 and ze > zs:
			if s_m >= zs and (s_m < ze or (z_key == "highway" and s_m <= maxf(ze, total_length_m) + 1.0)):
				return z_key
	return fallback_zone if not fallback_zone.is_empty() else "yard"


func get_zone_s_range(zone_id: String) -> Vector2:
	var z_idx: int = maxi(0, ZONE_ORDER.find(zone_id))
	var z_count: int = maxi(1, ZONE_ORDER.size())
	var default_span: float = maxf(total_length_m, 1.0) / float(z_count)
	var zs: float = float(z_idx) * default_span
	var ze: float = float(z_idx + 1) * default_span
	if zones.has(zone_id):
		var zd: Dictionary = zones[zone_id] as Dictionary
		var raw_s: float = float(zd.get("s_start", -1.0))
		var raw_e: float = float(zd.get("s_end", -1.0))
		if raw_s >= 0.0 and raw_e > raw_s:
			zs = raw_s
			ze = raw_e
			if z_idx == z_count - 1 and total_length_m > ze:
				ze = total_length_m
	return Vector2(zs, maxf(ze, zs + 1.0))


func get_local_sub_at_s(zone_id: String, s_m: float) -> int:
	var subs_per_zone: int = _GC.ROUTE_SUBCHUNKS_PER_ZONE
	var z_range: Vector2 = get_zone_s_range(zone_id)
	var span: float = maxf(z_range.y - z_range.x, 1.0)
	var rel: float = (s_m - z_range.x) / span
	return clampi(int(floor(rel * float(subs_per_zone))), 0, subs_per_zone - 1)


func get_subchunk_index_at_s(s_m: float, zone_hint: String = "") -> int:
	var s_q: float = s_m
	if total_length_m > 0.0:
		s_q = fposmod(s_m, total_length_m) if is_closed_loop else clampf(s_m, 0.0, total_length_m)
	var z_key: String = zone_hint if ZONE_ORDER.has(zone_hint) else resolve_zone_id_at_s(s_q, "yard")
	var z_idx: int = maxi(0, ZONE_ORDER.find(z_key))
	var sub: int = get_local_sub_at_s(z_key, s_q)
	return z_idx * _GC.ROUTE_SUBCHUNKS_PER_ZONE + sub


func collect_all_subchunk_boundaries() -> Array[float]:
	var bounds: Array[float] = []
	var subs_per_zone: int = _GC.ROUTE_SUBCHUNKS_PER_ZONE
	for z_key: String in ZONE_ORDER:
		var z_range: Vector2 = get_zone_s_range(z_key)
		var span: float = z_range.y - z_range.x
		for sub: int in range(subs_per_zone):
			var b_s: float = z_range.x + span * (float(sub) / float(subs_per_zone))
			if b_s > 0.05 and b_s < total_length_m - 0.05:
				bounds.append(b_s)
	bounds.sort()
	return bounds


func insert_subchunk_boundaries_into_span(base_pts: Array[float], s_start: float, s_end: float) -> Array[float]:
	var merged: Array[float] = base_pts.duplicate()
	for b_s: float in collect_all_subchunk_boundaries():
		if b_s > s_start + 0.10 and b_s < s_end - 0.10:
			merged.append(b_s)
	merged.sort()
	var clean: Array[float] = []
	for v: float in merged:
		if clean.is_empty() or absf(v - clean[clean.size() - 1]) > 0.05:
			clean.append(v)
	if not clean.is_empty():
		clean[clean.size() - 1] = s_end
	return clean


func build_coarse_clearance_table() -> void:
	var step_m: float = 16.0
	var count: int = maxi(4, int(ceil(total_length_m / step_m)))
	_coarse_pos.resize(count)
	_coarse_s.resize(count)
	_coarse_half_w.resize(count)
	_coarse_grid.clear()
	for i: int in range(count):
		var s: float = (float(i) / float(count)) * total_length_m
		var smp: Dictionary = get_spline_sample_at_s(s)
		var cp: Vector3 = smp["pos"]
		_coarse_s[i] = s
		_coarse_pos[i] = cp
		_coarse_half_w[i] = float(smp["width_m"]) * 0.5
		var cell: Vector2i = Vector2i(int(floor(cp.x / 64.0)), int(floor(cp.z / 64.0)))
		if not _coarse_grid.has(cell):
			_coarse_grid[cell] = PackedInt32Array()
		var bucket: PackedInt32Array = _coarse_grid[cell]
		bucket.append(i)
		_coarse_grid[cell] = bucket


func arc_distance_closed(sa: float, sb: float) -> float:
	var diff: float = absf(sa - sb)
	return minf(diff, total_length_m - diff) if is_closed_loop else diff


func clamp_terrain_y_against_other_roads(wx: float, wy: float, wz: float, own_s: float) -> float:
	var cx: int = int(floor(wx / 64.0))
	var cz: int = int(floor(wz / 64.0))
	var out_y: float = wy
	for dz: int in range(-1, 2):
		for dx: int in range(-1, 2):
			var cell: Vector2i = Vector2i(cx + dx, cz + dz)
			if not _coarse_grid.has(cell):
				continue
			var bucket: PackedInt32Array = _coarse_grid[cell]
			for k: int in bucket:
				if arc_distance_closed(own_s, _coarse_s[k]) < 75.0:
					continue
				var cp: Vector3 = _coarse_pos[k]
				var ddx: float = wx - cp.x
				var ddz: float = wz - cp.z
				var clear_r: float = _coarse_half_w[k] + 18.0
				var taper_r: float = clear_r + 14.0
				var dist_sq: float = ddx * ddx + ddz * ddz
				if dist_sq < clear_r * clear_r:
					var safe_y: float = cp.y - 1.6
					if out_y > safe_y:
						out_y = safe_y
				elif dist_sq < taper_r * taper_r:
					var dist_m: float = sqrt(dist_sq)
					var t: float = clampf((dist_m - clear_r) / 14.0, 0.0, 1.0)
					var max_y: float = lerpf(cp.y - 1.6, cp.y + 5.0, t)
					if out_y > max_y:
						out_y = max_y
	return out_y


func generate_adaptive_stations() -> Array[Dictionary]:
	var stations: Array[Dictionary] = []

	var mandatory_s: Array[float] = [0.0]
	for b_s: float in collect_all_subchunk_boundaries():
		mandatory_s.append(b_s)
	for feat: Dictionary in surface_features:
		var fs: float = float(feat.get("s_start", 0.0))
		var fe: float = float(feat.get("s_end", 0.0))
		if fs > 0.0 and fs < total_length_m:
			mandatory_s.append(fs)
		if fe > 0.0 and fe < total_length_m:
			mandatory_s.append(fe)

	mandatory_s.sort()
	var dedup_mandatory: Array[float] = []
	for m_val: float in mandatory_s:
		if dedup_mandatory.is_empty() or absf(m_val - dedup_mandatory[dedup_mandatory.size() - 1]) > 0.05:
			dedup_mandatory.append(m_val)

	var s_vals: Array[float] = []
	var s_curr: float = 0.0
	while s_curr < total_length_m - 0.05:
		s_vals.append(s_curr)
		var next_s: float = s_curr + _desired_step_at_s(s_curr)
		for m_s: float in dedup_mandatory:
			if m_s > s_curr + 0.02 and m_s <= next_s + 0.02:
				next_s = m_s
				break
		s_curr = next_s

	if is_closed_loop:
		s_vals.append(total_length_m)
	elif s_vals.is_empty() or absf(s_vals[s_vals.size() - 1] - total_length_m) > 0.05:
		s_vals.append(total_length_m)

	var st_count: int = s_vals.size()
	stations.resize(st_count)
	for i: int in range(st_count):
		var s: float = s_vals[i]
		var is_wrap_end: bool = is_closed_loop and i == st_count - 1
		var s_query: float = 0.0 if is_wrap_end else s
		var smp: Dictionary = get_spline_sample_at_s(s_query)
		var signed_kappa: float = compute_signed_kappa_at_s(s_query)
		var zone_id: String = resolve_zone_id_at_s(
			s_query if not is_wrap_end else (total_length_m - 0.01),
			str(smp["zone"])
		)
		stations[i] = {
			"s_m": s,
			"s_query": s_query,
			"pos": smp["pos"],
			"forward": smp["forward"],
			"right": smp["right"],
			"up": smp["up"],
			"width_m": float(smp["width_m"]),
			"bank_deg": float(smp["bank_deg"]),
			"zone": zone_id,
			"kappa": signed_kappa,
		}

	return stations


func eval_surface_perturbation(s_m: float, lateral_m: float, width_m: float) -> float:
	if surface_features.is_empty():
		return 0.0
	var lat_frac: float = clampf(lateral_m / maxf(width_m, 1.0), -0.5, 0.5)
	var h: float = 0.0

	for feat: Dictionary in surface_features:
		var fs: float = float(feat.get("s_start", 0.0))
		var fe: float = float(feat.get("s_end", 0.0))
		if s_m < fs or s_m > fe:
			continue
		var f_type: String = str(feat.get("type", ""))
		var amp: float = float(feat.get("amplitude_m", 0.1))
		var wl: float = maxf(float(feat.get("wavelength_m", 16.0)), 1.0)
		var side: String = str(feat.get("side", "both"))

		if f_type == "speed_bump":
			var bw: float = maxf(float(feat.get("bump_width_m", 1.8)), 0.4)
			var loc: float = fposmod(s_m - fs, wl)
			if loc <= bw:
				var edge_taper: float = clampf((0.50 - absf(lat_frac)) / 0.04, 0.0, 1.0)
				h += amp * sin(PI * loc / bw) * edge_taper
		elif f_type == "washboard":
			var fade_in: float = clampf((s_m - fs) / 15.0, 0.0, 1.0)
			var fade_out: float = clampf((fe - s_m) / 15.0, 0.0, 1.0)
			var env: float = 0.5 * (1.0 - cos(PI * minf(fade_in, fade_out)))
			h += env * amp * sin(TAU * (s_m - fs) / wl)
		elif f_type == "asymmetric_pothole":
			var fade_in: float = clampf((s_m - fs) / 15.0, 0.0, 1.0)
			var fade_out: float = clampf((fe - s_m) / 15.0, 0.0, 1.0)
			var env: float = 0.5 * (1.0 - cos(PI * minf(fade_in, fade_out)))
			var edge_fade: float = clampf((0.50 - absf(lat_frac)) / 0.14, 0.0, 1.0)
			var phase: float = TAU * (s_m - fs) / wl
			if side == "alternating":
				var track_w: float = clampf(absf(lat_frac) / 0.16, 0.0, 1.0) * edge_fade
				var side_phase: float = phase if lat_frac < 0.0 else (phase + PI)
				var wave: float = sin(side_phase) - 0.30 * maxf(0.0, sin(side_phase * 2.0))
				h += env * amp * track_w * wave
			elif side == "left":
				var track_w: float = clampf(-lat_frac / 0.16, 0.0, 1.0) * edge_fade
				h += env * amp * track_w * sin(phase)
			elif side == "right":
				var track_w: float = clampf(lat_frac / 0.16, 0.0, 1.0) * edge_fade
				h += env * amp * track_w * sin(phase)
			else:
				h += env * amp * edge_fade * sin(phase)

	return h


func _desired_step_at_s(s_m: float) -> float:
	for feat: Dictionary in surface_features:
		var f_type: String = str(feat.get("type", ""))
		var fs: float = float(feat.get("s_start", 0.0))
		var fe: float = float(feat.get("s_end", 0.0))
		if f_type == "speed_bump" and s_m >= fs - SPEEDBUMP_MARGIN_M and s_m <= fe + SPEEDBUMP_MARGIN_M:
			var wl: float = maxf(float(feat.get("wavelength_m", 32.0)), 4.0)
			var bw: float = maxf(float(feat.get("bump_width_m", 1.8)), 0.5)
			var loc: float = fposmod(s_m - fs, wl)
			if loc <= bw + 0.6 or loc >= wl - 0.6:
				return ROAD_STEP_SPEEDBUMP

	if s_m >= 595.0 and s_m <= 1605.0:
		return ROAD_STEP_FEATURES
	for feat: Dictionary in surface_features:
		var fs: float = float(feat.get("s_start", 0.0))
		var fe: float = float(feat.get("s_end", 0.0))
		if s_m >= fs - 10.0 and s_m <= fe + 10.0:
			return ROAD_STEP_FEATURES

	if s_m >= 2580.0 and s_m <= 3140.0:
		return ROAD_STEP_HAIRPIN

	return ROAD_STEP_DEFAULT


func _catmull_rom_vec3(p0: Vector3, p1: Vector3, p2: Vector3, p3: Vector3, t: float) -> Vector3:
	var t2: float = t * t
	var t3: float = t2 * t
	return 0.5 * (
		(2.0 * p1)
		+ (-p0 + p2) * t
		+ (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
		+ (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
	)


func _catmull_rom_tangent(p0: Vector3, p1: Vector3, p2: Vector3, p3: Vector3, t: float) -> Vector3:
	var t2: float = t * t
	return 0.5 * (
		(-p0 + p2)
		+ (4.0 * p0 - 10.0 * p1 + 8.0 * p2 - 2.0 * p3) * t
		+ (-3.0 * p0 + 9.0 * p1 - 9.0 * p2 + 3.0 * p3) * t2
	)


func _compute_banked_frame(forward: Vector3, bank_deg: float) -> Array[Vector3]:
	var fwd: Vector3 = forward.normalized()
	var flat_right: Vector3 = fwd.cross(Vector3.UP)
	if flat_right.length_squared() < 1e-6:
		flat_right = Vector3(1.0, 0.0, 0.0)
	else:
		flat_right = flat_right.normalized()

	var right_vec: Vector3 = flat_right
	if absf(bank_deg) > 0.001:
		right_vec = flat_right.rotated(fwd, deg_to_rad(bank_deg)).normalized()
	var up_vec: Vector3 = right_vec.cross(fwd).normalized()
	return [fwd, right_vec, up_vec]
