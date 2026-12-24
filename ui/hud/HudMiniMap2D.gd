extends RefCounted

# Live Heading-Up 2D Route-Spline Mini-Map Builder, Clipping Renderer & Zoom Controls (v0.1.17)
# Resamples route JSON once at startup (zero per-frame heap allocation) and clips
# segments cleanly via inline Liang-Barsky inside the Mini-Map viewport.

const _BatcherScript := preload("res://ui/hud/HudSdfBatcher.gd")
const _LayoutScript := preload("res://ui/hud/HudLayout.gd")

const DEFAULT_ROUTE_JSON_PATH: String = "res://data/routes/rt00_test_corridor.json"

var route_pts: PackedVector2Array = PackedVector2Array()
var route_closed: bool = true
var route_loaded: bool = false

var zone_id: String = "yard"
var zone_label: String = "Sân Bến Xe"
var route_progress_ratio: float = 0.0


func cleanup() -> void:
	route_pts.clear()


func load_route_once() -> void:
	if route_loaded:
		return
	route_loaded = true
	route_pts.clear()
	if not FileAccess.file_exists(DEFAULT_ROUTE_JSON_PATH):
		return
	var f: FileAccess = FileAccess.open(DEFAULT_ROUTE_JSON_PATH, FileAccess.READ)
	if f == null:
		return
	var raw: String = f.get_as_text()
	f.close()
	var parsed: Variant = JSON.parse_string(raw)
	if not (parsed is Dictionary):
		return
	var root: Dictionary = parsed as Dictionary
	route_closed = bool(root.get("is_closed_loop", true))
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


func refresh_zone_label() -> void:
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
	GameTheme.emit_ui_sfx("ui_click")
	if ProfileState != null:
		ProfileState.minimap_zoom = clampf(ProfileState.minimap_zoom + delta_z, 0.60, 1.80)
		ProfileState.save_profile()


func try_pointer_down(finger_id: int, pos: Vector2, lay: _LayoutScript, active_fingers: Dictionary, hud: Control) -> String:
	if lay.hit_circle(lay.rect_minimap_zoom_in, pos, 4.0):
		active_fingers[finger_id] = {"role": "ui_btn"}
		adjust_zoom(0.25)
		hud.call("_mark_dynamic_dirty")
		return "zoom_in"
	if lay.hit_circle(lay.rect_minimap_zoom_out, pos, 4.0):
		active_fingers[finger_id] = {"role": "ui_btn"}
		adjust_zoom(-0.25)
		hud.call("_mark_dynamic_dirty")
		return "zoom_out"
	if lay.rect_minimap.has_point(pos) or lay.rect_cluster_pill.has_point(pos) or lay.rect_clock.has_point(pos):
		active_fingers[finger_id] = {"role": "consumed"}
		return "consumed"
	return ""


func sample_quantized_pose(bus_phys: Node3D) -> Vector4i:
	var qx: int = 0
	var qz: int = 0
	var qyaw: int = 0
	if bus_phys != null and is_instance_valid(bus_phys):
		var bp: Vector3 = bus_phys.global_position
		var bf: Vector3 = -bus_phys.global_transform.basis.z
		qx = int(round(bp.x * 2.0))
		qz = int(round(bp.z * 2.0))
		qyaw = int(round(atan2(bf.x, -bf.z) * 57.2958))
	var map_zoom: float = ProfileState.minimap_zoom if ProfileState != null else 1.0
	var qzoom: int = int(round(map_zoom * 50.0))
	return Vector4i(qx, qz, qyaw, qzoom)


func draw_static_atlas(canvas: CanvasItem, b: _BatcherScript, lay: _LayoutScript, ga: float) -> void:
	b.draw_box_on(canvas, lay.rect_minimap, b.mod_a(_BatcherScript.COL_MAP_BG, ga), b.mod_a(_BatcherScript.COL_RIM_IDLE, ga), 8, 1)
	b.draw_solid_bar_on(
		canvas,
		Rect2(lay.rect_minimap_hdr.position.x + 2.0, lay.rect_minimap_hdr.position.y + 2.0, lay.rect_minimap_hdr.size.x - 4.0, lay.rect_minimap_hdr.size.y - 2.0),
		b.mod_a(_BatcherScript.COL_MAP_HDR, ga)
	)


func push_dynamic_vectors(
	b: _BatcherScript,
	lay: _LayoutScript,
	bus_phys: Node3D,
	pressed_btn_id: String,
	ga: float
) -> void:
	var view: Rect2 = lay.rect_minimap_view
	if view.size.x > 10.0 and view.size.y > 10.0:
		var clip: Rect2 = view.grow(-3.0)
		var anchor: Vector2 = Vector2(view.position.x + view.size.x * 0.46, view.position.y + view.size.y * 0.64)

		var grid_col: Color = b.mod_a(Color(0.55, 0.60, 0.68, 0.12), ga)
		b.push_seg(Vector2(clip.position.x, anchor.y), Vector2(clip.end.x, anchor.y), 1.0, grid_col)
		b.push_seg(Vector2(anchor.x, clip.position.y), Vector2(anchor.x, clip.end.y), 1.0, grid_col)

		var bus_xz: Vector2 = Vector2.ZERO
		var fwd_xz: Vector2 = Vector2(0.0, -1.0)
		if bus_phys != null and is_instance_valid(bus_phys):
			var bp: Vector3 = bus_phys.global_position
			bus_xz = Vector2(bp.x, bp.z)
			var bf: Vector3 = -bus_phys.global_transform.basis.z
			var f2: Vector2 = Vector2(bf.x, bf.z)
			if f2.length_squared() > 0.0001:
				fwd_xz = f2.normalized()
		var right_xz: Vector2 = Vector2(-fwd_xz.y, fwd_xz.x)

		var zoom: float = clampf(ProfileState.minimap_zoom if ProfileState != null else 1.0, 0.60, 1.80)
		var px_per_m: float = 0.46 * zoom
		var casing_w: float = clampf(9.2 * zoom, 6.2, 13.0)
		var road_w: float = clampf(6.2 * zoom, 4.2, 9.2)
		var center_w: float = clampf(2.0 * zoom, 1.4, 3.0)
		var col_casing: Color = b.mod_a(Color(0.24, 0.27, 0.32, 0.92), ga)
		var col_road: Color = b.mod_a(Color(0.64, 0.68, 0.74, 0.94), ga)
		var col_gps: Color = b.mod_a(_BatcherScript.COL_AMBER_HI, ga)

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

		var tip: Vector2 = anchor + Vector2(0.0, -9.5)
		var wing_l: Vector2 = anchor + Vector2(-7.2, 6.5)
		var wing_r: Vector2 = anchor + Vector2(7.2, 6.5)
		var notch: Vector2 = anchor + Vector2(0.0, 2.8)
		b.push_tri(tip + Vector2(0.0, -1.8), wing_r + Vector2(1.8, 1.4), notch + Vector2(0.0, 1.4), b.mod_a(_BatcherScript.COL_WHITE, ga))
		b.push_tri(tip + Vector2(0.0, -1.8), notch + Vector2(0.0, 1.4), wing_l + Vector2(-1.8, 1.4), b.mod_a(_BatcherScript.COL_WHITE, ga))
		b.push_tri(tip, wing_r, notch, b.mod_a(_BatcherScript.COL_CRIMSON_HI, ga))
		b.push_tri(tip, notch, wing_l, b.mod_a(_BatcherScript.COL_AMBER_HI, ga))

	# Floating Zoom +/- Buttons rendered on Layer 1 above road spline
	b.push_disc(lay.rect_minimap_zoom_in.get_center(), lay.rect_minimap_zoom_in.size.x * 0.48, 16, b.mod_a(Color(0.08, 0.09, 0.11, 0.88), ga))
	b.push_arc(lay.rect_minimap_zoom_in.get_center(), lay.rect_minimap_zoom_in.size.x * 0.48, 0.0, TAU, 16, 1.4, b.mod_a(_BatcherScript.COL_AMBER_HI if pressed_btn_id == "zoom_in" else _BatcherScript.COL_RIM_IDLE, ga))
	b.push_icon(lay.rect_minimap_zoom_in.grow(-5.0), "zoom_in", b.mod_a(_BatcherScript.COL_WHITE, ga), 1.15)
	b.push_disc(lay.rect_minimap_zoom_out.get_center(), lay.rect_minimap_zoom_out.size.x * 0.48, 16, b.mod_a(Color(0.08, 0.09, 0.11, 0.88), ga))
	b.push_arc(lay.rect_minimap_zoom_out.get_center(), lay.rect_minimap_zoom_out.size.x * 0.48, 0.0, TAU, 16, 1.4, b.mod_a(_BatcherScript.COL_AMBER_HI if pressed_btn_id == "zoom_out" else _BatcherScript.COL_RIM_IDLE, ga))
	b.push_icon(lay.rect_minimap_zoom_out.grow(-5.0), "zoom_out", b.mod_a(_BatcherScript.COL_WHITE, ga), 1.15)


func draw_dynamic_text_body(dyn_canvas: CanvasItem, f_body: Font, b: _BatcherScript, lay: _LayoutScript, ga: float) -> void:
	dyn_canvas.draw_string(
		f_body,
		Vector2(lay.rect_minimap_hdr.position.x + 6.0, lay.rect_minimap_hdr.position.y + 14.0),
		zone_label,
		HORIZONTAL_ALIGNMENT_CENTER,
		lay.rect_minimap_hdr.size.x - 12.0,
		11,
		b.mod_a(_BatcherScript.COL_WHITE, ga)
	)
