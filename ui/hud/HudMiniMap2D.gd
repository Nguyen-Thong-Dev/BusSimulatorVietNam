extends RefCounted

# Live Heading-Up 2D Route-Spline Mini-Map Builder, Clipping Renderer & HD Zoom Controls (v0.1.18)
# Resamples route JSON once at startup (zero per-frame heap allocation) and clips
# segments cleanly via inline Liang-Barsky inside the frosted glass Mini-Map viewport.

const _BatcherScript := preload("res://ui/hud/HudSdfBatcher.gd")
const _LayoutScript := preload("res://ui/hud/HudLayout.gd")

const DEFAULT_ROUTE_JSON_PATH: String = "res://data/routes/rt00_test_corridor.json"

var route_pts: PackedVector2Array = PackedVector2Array()
var route_closed: bool = true
var route_loaded: bool = false
var loaded_route_id: String = ""

var zone_id: String = "yard"
var zone_label: String = "Sân Bến Xe"
var _zone_meta: Dictionary = {}
var route_progress_ratio: float = 0.0
var waypoint_active: bool = false
var waypoint_xz: Vector2 = Vector2.ZERO
var route_world_offset: Vector3 = Vector3.ZERO


func cleanup() -> void:
	route_pts.clear()
	_zone_meta.clear()
	route_loaded = false
	loaded_route_id = ""
	waypoint_active = false
	waypoint_xz = Vector2.ZERO
	route_world_offset = Vector3.ZERO


func set_world_origin_offset(offset: Vector3) -> void:
	route_world_offset = offset if offset.is_finite() else Vector3.ZERO


func set_waypoint(active: bool, world_xz: Vector2) -> void:
	waypoint_active = active
	waypoint_xz = world_xz if active else Vector2.ZERO


func load_route_once() -> void:
	if route_loaded and not route_pts.is_empty():
		return
	var rid: String = ""
	if ProfileState != null and ProfileState.pending_launch_config is Dictionary:
		rid = str(ProfileState.pending_launch_config.get("route_id", "")).strip_edges()
	load_route_for_id(rid)


func load_route_for_id(route_id: String) -> void:
	var clean_id: String = route_id.strip_edges()
	if route_loaded and not route_pts.is_empty() and clean_id == loaded_route_id:
		return
	route_loaded = true
	loaded_route_id = clean_id
	route_pts.clear()
	var root: Dictionary = {}
	if not clean_id.is_empty() and DataCatalog != null and DataCatalog.has_method("load_route_detail"):
		var detail_v: Variant = DataCatalog.call("load_route_detail", clean_id)
		if detail_v is Dictionary and not (detail_v as Dictionary).is_empty():
			root = detail_v as Dictionary
	if root.is_empty():
		var route_path: String = _resolve_route_json_path(clean_id)
		if not FileAccess.file_exists(route_path):
			route_path = DEFAULT_ROUTE_JSON_PATH
		if not FileAccess.file_exists(route_path):
			return
		var f: FileAccess = FileAccess.open(route_path, FileAccess.READ)
		if f == null:
			return
		var raw: String = f.get_as_text()
		f.close()
		var parsed: Variant = JSON.parse_string(raw)
		if not (parsed is Dictionary):
			return
		root = parsed as Dictionary
	route_closed = bool(root.get("is_closed_loop", true))
	_zone_meta.clear()
	var raw_z: Variant = root.get("zones", null)
	if raw_z is Dictionary:
		for zk: Variant in (raw_z as Dictionary).keys():
			var zv: Variant = (raw_z as Dictionary)[zk]
			if zv is Dictionary:
				_zone_meta[str(zk).strip_edges().to_lower()] = (zv as Dictionary).duplicate(true)
	var def_z: String = str(root.get("default_spawn_zone", "")).strip_edges().to_lower()
	if not def_z.is_empty():
		zone_id = def_z
		refresh_zone_label()
	var cps: Variant = root.get("control_points", null)
	if not (cps is Array):
		return
	var cp_arr: Array = cps as Array
	var n: int = cp_arr.size()
	if n < 2:
		return
	var step: int = maxi(1, int(round(float(n) / 126.0)))
	var idx: int = 0
	while idx < n:
		var pt_v: Variant = cp_arr[idx]
		if pt_v is Dictionary:
			var d: Dictionary = pt_v as Dictionary
			route_pts.append(Vector2(float(d.get("x", 0.0)), float(d.get("z", 0.0))))
		idx += step
	if (not route_closed) and ((n - 1) % step != 0):
		var last_v: Variant = cp_arr[n - 1]
		if last_v is Dictionary:
			var ld: Dictionary = last_v as Dictionary
			route_pts.append(Vector2(float(ld.get("x", 0.0)), float(ld.get("z", 0.0))))


func _resolve_route_json_path(route_id: String) -> String:
	if not route_id.is_empty():
		if DataCatalog != null and DataCatalog.has_method("get_route_by_id"):
			var rmeta: Variant = DataCatalog.call("get_route_by_id", route_id)
			if rmeta is Dictionary:
				var d: Dictionary = rmeta as Dictionary
				var p: String = str(d.get("detail_path", d.get("route_json_path", ""))).strip_edges()
				if not p.is_empty() and FileAccess.file_exists(p):
					return p
		var direct: String = "res://data/routes/%s.json" % route_id
		if FileAccess.file_exists(direct):
			return direct
		var manifest: String = "res://data/routes/%s/route_manifest.json" % route_id
		if FileAccess.file_exists(manifest):
			return manifest
	return DEFAULT_ROUTE_JSON_PATH


func refresh_zone_label() -> void:
	var zid_low: String = zone_id.strip_edges().to_lower()
	if _zone_meta.has(zid_low):
		var zm: Dictionary = _zone_meta[zid_low] as Dictionary
		var is_en: bool = Localization != null and Localization.get_language() == Localization.LANG_EN
		var prim: String = str(zm.get("label_en" if is_en else "label_vi", "")).strip_edges()
		var sec: String = str(zm.get("label_vi" if is_en else "label_en", "")).strip_edges()
		if not prim.is_empty():
			zone_label = prim; return
		if not sec.is_empty():
			zone_label = sec; return
	if Localization != null:
		zone_label = Localization.get_zone_label(zone_id)
	else:
		match zone_id:
			"bumps":
				zone_label = "Đường Lồi Lõm"
			"mountain":
				zone_label = "Dốc Đèo 10%"
			"highway":
				zone_label = "Quốc Lộ 4 Làn"
			"bxmd_moi":
				zone_label = "BX Miền Đông Mới"
			"xa_lo_ha_noi":
				zone_label = "Xa Lộ Hà Nội"
			"binh_an_fuel":
				zone_label = "Cây Xăng Bình An"
			"tan_van":
				zone_label = "Ngã Ba Tân Vạn"
			"cau_dong_nai":
				zone_label = "Cầu Sông Đồng Nai"
			"dong_nai_east":
				zone_label = "Bờ Đông Đồng Nai"
			_:
				zone_label = "Sân Bến Xe"


func update_route_progress(info: Dictionary) -> void:
	if info.is_empty():
		return
	if info.has("zone_id"):
		zone_id = str(info["zone_id"]).strip_edges().to_lower()
		refresh_zone_label()
	else:
		var z_label: String = str(info.get("zone_label_vi", info.get("label_vi", "")))
		if not z_label.is_empty():
			zone_label = z_label
	if info.has("progress_ratio"):
		route_progress_ratio = clampf(float(info["progress_ratio"]), 0.0, 1.0)
	elif info.has("progress"):
		route_progress_ratio = clampf(float(info["progress"]), 0.0, 1.0)
	elif info.has("s_m") and info.has("total_length_m") and float(info["total_length_m"]) > 0.1:
		route_progress_ratio = clampf(float(info["s_m"]) / float(info["total_length_m"]), 0.0, 1.0)


func adjust_zoom(delta_z: float) -> void:
	if ProfileState != null:
		ProfileState.minimap_zoom = clampf(ProfileState.minimap_zoom + delta_z, 0.60, 1.80)
		ProfileState.save_profile()


func try_pointer_down(finger_id: int, pos: Vector2, lay: _LayoutScript, active_fingers: Dictionary, hud: Control) -> String:
	if lay.hit_circle(lay.rect_minimap_zoom_in, pos, 3.0):
		active_fingers[finger_id] = {"role": "ui_btn"}
		adjust_zoom(0.25)
		hud.call("_mark_dynamic_dirty")
		return "zoom_in"
	if lay.hit_circle(lay.rect_minimap_zoom_out, pos, 3.0):
		active_fingers[finger_id] = {"role": "ui_btn"}
		adjust_zoom(-0.25)
		hud.call("_mark_dynamic_dirty")
		return "zoom_out"
	if lay.rect_minimap.has_point(pos):
		active_fingers[finger_id] = {"role": "ui_btn"}
		return "open_full_map"
	if lay.rect_cluster_pill.has_point(pos) or lay.rect_clock.has_point(pos):
		active_fingers[finger_id] = {"role": "consumed"}
		return "consumed"
	return ""


func sample_quantized_pose(bus_phys: Node3D) -> Vector4i:
	var qx: int = 0
	var qz: int = 0
	var qyaw: int = 0
	if bus_phys != null and is_instance_valid(bus_phys):
		var bp: Vector3 = bus_phys.global_position + route_world_offset
		var bf: Vector3 = -bus_phys.global_transform.basis.z
		qx = int(round(bp.x * 2.0))
		qz = int(round(bp.z * 2.0))
		qyaw = int(round(atan2(bf.x, -bf.z) * 57.2958))
	var map_zoom: float = ProfileState.minimap_zoom if ProfileState != null else 1.0
	var qzoom: int = int(round(map_zoom * 50.0))
	return Vector4i(qx, qz, qyaw, qzoom)


func queue_static_skins(b: _BatcherScript, lay: _LayoutScript, ga: float) -> void:
	b.queue_glass_card(lay.rect_minimap, Color(1.0, 1.0, 1.0, ga))


func draw_static_bars(canvas: CanvasItem, b: _BatcherScript, lay: _LayoutScript, ga: float) -> void:
	b.draw_solid_bar_on(
		canvas,
		Rect2(lay.rect_minimap_hdr.position.x + 4.0, lay.rect_minimap_hdr.position.y + 3.0, lay.rect_minimap_hdr.size.x - 8.0, lay.rect_minimap_hdr.size.y - 3.0),
		b.mod_a(_BatcherScript.COL_MAP_HDR, ga)
	)


func push_dynamic_vectors(
	b: _BatcherScript,
	lay: _LayoutScript,
	bus_phys: Node3D,
	ga: float
) -> void:
	var view: Rect2 = lay.rect_minimap_view
	if view.size.x <= 10.0 or view.size.y <= 10.0:
		return
	var clip: Rect2 = view.grow(-4.0)
	var anchor: Vector2 = Vector2(view.position.x + view.size.x * 0.42, view.position.y + view.size.y * 0.64)

	var grid_col: Color = b.mod_a(Color(0.62, 0.68, 0.76, 0.14), ga)
	b.push_seg(Vector2(clip.position.x, anchor.y), Vector2(clip.end.x, anchor.y), 1.0, grid_col)
	b.push_seg(Vector2(anchor.x, clip.position.y), Vector2(anchor.x, clip.end.y), 1.0, grid_col)

	var bus_xz: Vector2 = Vector2.ZERO
	var fwd_xz: Vector2 = Vector2(0.0, -1.0)
	if bus_phys != null and is_instance_valid(bus_phys):
		var bp: Vector3 = bus_phys.global_position + route_world_offset
		bus_xz = Vector2(bp.x, bp.z)
		var bf: Vector3 = -bus_phys.global_transform.basis.z
		var f2: Vector2 = Vector2(bf.x, bf.z)
		if f2.length_squared() > 0.0001:
			fwd_xz = f2.normalized()
	var right_xz: Vector2 = Vector2(-fwd_xz.y, fwd_xz.x)

	var zoom: float = clampf(ProfileState.minimap_zoom if ProfileState != null else 1.0, 0.60, 1.80)
	var scale_adj: float = clampf(view.size.x / 216.0, 0.85, 1.30)
	var px_per_m: float = 0.48 * zoom * scale_adj
	var casing_w: float = clampf(10.6 * zoom, 7.2, 15.0)
	var road_w: float = clampf(7.4 * zoom, 5.0, 10.8)
	var center_w: float = clampf(2.4 * zoom, 1.6, 3.6)
	var col_casing: Color = b.mod_a(Color(0.18, 0.21, 0.26, 0.94), ga)
	var col_road: Color = b.mod_a(Color(0.76, 0.80, 0.86, 0.96), ga)
	var col_gps: Color = b.mod_a(Color(1.0, 0.68, 0.16, 1.0), ga)

	var n: int = route_pts.size()
	if n >= 2:
		var seg_count: int = n if route_closed else (n - 1)
		var x_min: float = clip.position.x
		var x_max: float = clip.end.x
		var y_min: float = clip.position.y
		var y_max: float = clip.end.y
		for i: int in range(seg_count):
			var wa: Vector2 = route_pts[i]
			var wb: Vector2 = route_pts[(i + 1) % n]
			var ra: Vector2 = wa - bus_xz
			var rb: Vector2 = wb - bus_xz
			var pa: Vector2 = Vector2(anchor.x + ra.dot(right_xz) * px_per_m, anchor.y - ra.dot(fwd_xz) * px_per_m)
			var pb: Vector2 = Vector2(anchor.x + rb.dot(right_xz) * px_per_m, anchor.y - rb.dot(fwd_xz) * px_per_m)
			if maxf(pa.x, pb.x) < x_min or minf(pa.x, pb.x) > x_max or maxf(pa.y, pb.y) < y_min or minf(pa.y, pb.y) > y_max:
				continue
			var dx: float = pb.x - pa.x
			var dy: float = pb.y - pa.y
			var t0: float = 0.0
			var t1: float = 1.0
			var accept: bool = true
			for edge: int in range(4):
				var p_val: float = 0.0
				var q_val: float = 0.0
				match edge:
					0:
						p_val = -dx
						q_val = pa.x - x_min
					1:
						p_val = dx
						q_val = x_max - pa.x
					2:
						p_val = -dy
						q_val = pa.y - y_min
					3:
						p_val = dy
						q_val = y_max - pa.y
				if absf(p_val) < 0.00001:
					if q_val < 0.0:
						accept = false
						break
				else:
					var r_t: float = q_val / p_val
					if p_val < 0.0:
						if r_t > t1:
							accept = false
							break
						if r_t > t0:
							t0 = r_t
					else:
						if r_t < t0:
							accept = false
							break
						if r_t < t1:
							t1 = r_t
			if accept and t1 >= t0:
				var ca: Vector2 = Vector2(pa.x + t0 * dx, pa.y + t0 * dy)
				var cb: Vector2 = Vector2(pa.x + t1 * dx, pa.y + t1 * dy)
				b.push_seg(ca, cb, casing_w, col_casing)
				b.push_seg(ca, cb, road_w, col_road)
				b.push_seg(ca, cb, center_w, col_gps)

	if waypoint_active:
		_push_waypoint_pin(b, clip, anchor, bus_xz, fwd_xz, right_xz, px_per_m, ga)

	# Crisp red-amber bus navigation arrow with bright halo
	var tip: Vector2 = anchor + Vector2(0.0, -11.5)
	var wing_l: Vector2 = anchor + Vector2(-8.6, 7.6)
	var wing_r: Vector2 = anchor + Vector2(8.6, 7.6)
	var notch: Vector2 = anchor + Vector2(0.0, 3.2)
	b.push_tri(tip + Vector2(0.0, -2.0), wing_r + Vector2(2.0, 1.6), notch + Vector2(0.0, 1.6), b.mod_a(_BatcherScript.COL_WHITE, ga))
	b.push_tri(tip + Vector2(0.0, -2.0), notch + Vector2(0.0, 1.6), wing_l + Vector2(-2.0, 1.6), b.mod_a(_BatcherScript.COL_WHITE, ga))
	b.push_tri(tip, wing_r, notch, b.mod_a(_BatcherScript.COL_CRIMSON_HI, ga))
	b.push_tri(tip, notch, wing_l, b.mod_a(_BatcherScript.COL_AMBER_HI, ga))


func _push_waypoint_pin(b: _BatcherScript, clip: Rect2, anchor: Vector2, bus_xz: Vector2, fwd_xz: Vector2, right_xz: Vector2, px_per_m: float, ga: float) -> void:
	var inner: Rect2 = clip.grow(-6.0)
	if inner.size.x <= 4.0 or inner.size.y <= 4.0:
		return
	var rw: Vector2 = waypoint_xz - bus_xz
	var pw: Vector2 = Vector2(anchor.x + rw.dot(right_xz) * px_per_m, anchor.y - rw.dot(fwd_xz) * px_per_m)
	var col_halo: Color = b.mod_a(Color(0.20, 0.94, 0.68, 0.34), ga)
	var col_rim: Color = b.mod_a(_BatcherScript.COL_WHITE, ga)
	var col_gold: Color = b.mod_a(_BatcherScript.COL_GOLD, ga)
	var col_em: Color = b.mod_a(Color(0.18, 0.88, 0.56, 1.0), ga)
	if inner.has_point(pw):
		b.push_disc(pw, 10.5, 12, col_halo)
		_push_diamond(b, pw, 7.2, col_rim)
		_push_diamond(b, pw, 5.4, col_gold)
		_push_diamond(b, pw, 2.8, col_em)
		return
	var d: Vector2 = pw - anchor
	if d.length_squared() < 0.0001:
		return
	var t: float = 1.0
	if d.x > 0.0001: t = minf(t, (inner.end.x - anchor.x) / d.x)
	elif d.x < -0.0001: t = minf(t, (inner.position.x - anchor.x) / d.x)
	if d.y > 0.0001: t = minf(t, (inner.end.y - anchor.y) / d.y)
	elif d.y < -0.0001: t = minf(t, (inner.position.y - anchor.y) / d.y)
	var ep: Vector2 = anchor + d * clampf(t, 0.0, 1.0)
	var dir: Vector2 = d.normalized()
	var perp: Vector2 = Vector2(-dir.y, dir.x)
	b.push_disc(ep, 9.5, 10, col_halo)
	var tip: Vector2 = ep + dir * 8.2
	var back: Vector2 = ep - dir * 5.2
	var side_l: Vector2 = ep - perp * 5.8
	var side_r: Vector2 = ep + perp * 5.8
	b.push_quad(tip + dir * 1.6, side_r + perp * 1.5, back - dir * 1.3, side_l - perp * 1.5, col_rim)
	b.push_quad(tip, side_r, back, side_l, col_gold)
	b.push_tri(tip - dir * 1.6, ep + perp * 3.0, ep - perp * 3.0, col_em)


func _push_diamond(b: _BatcherScript, c: Vector2, r: float, col: Color) -> void:
	b.push_quad(c + Vector2(0.0, -r), c + Vector2(r, 0.0), c + Vector2(0.0, r), c + Vector2(-r, 0.0), col)


func queue_dynamic_zoom_skins(b: _BatcherScript, lay: _LayoutScript, pressed_btn_id: String, ga: float) -> void:
	var c: Color = Color(1.0, 1.0, 1.0, ga)
	b.queue_disc(lay.rect_minimap_zoom_in, _BatcherScript.DISC_ACTIVE if pressed_btn_id == "zoom_in" else _BatcherScript.DISC_IDLE, c)
	b.queue_disc_icon(lay.rect_minimap_zoom_in, "zoom_in", b.mod_a(_BatcherScript.COL_WHITE, ga), false, 0.56)
	b.queue_disc(lay.rect_minimap_zoom_out, _BatcherScript.DISC_ACTIVE if pressed_btn_id == "zoom_out" else _BatcherScript.DISC_IDLE, c)
	b.queue_disc_icon(lay.rect_minimap_zoom_out, "zoom_out", b.mod_a(_BatcherScript.COL_WHITE, ga), false, 0.56)


func draw_dynamic_text_body(dyn_canvas: CanvasItem, f_body: Font, b: _BatcherScript, lay: _LayoutScript, ga: float) -> void:
	var fs: int = 11 if lay.is_compact_aspect else 13
	dyn_canvas.draw_string(
		f_body,
		Vector2(lay.rect_minimap_hdr.position.x + 8.0, lay.rect_minimap_hdr.position.y + lay.rect_minimap_hdr.size.y * 0.5 + float(fs) * 0.36),
		zone_label,
		HORIZONTAL_ALIGNMENT_CENTER,
		lay.rect_minimap_hdr.size.x - 16.0,
		fs,
		b.mod_a(_BatcherScript.COL_WHITE, ga)
	)
