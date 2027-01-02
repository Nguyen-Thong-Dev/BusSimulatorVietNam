extends RefCounted

# Greedy 2D AABB Multi-Slot Label Placer for HudFullRouteMap (UI-FULLMAP-LABELS-P2)
# Guarantees 0 overlapping POI / waypoint label boxes across all zoom levels (0.6x..4.5x)
# and all mobile aspect ratios (4:3, 16:9, 19.5:9, 20:9), culls off-screen POI labels to
# prevent edge-clamp pileups, keeps Zoom buttons unobstructed, and emits thin leader lines
# whenever a label shifts away from its default anchor slot.

const MARGIN_PX: float = 6.0
const LABEL_GAP_PX: float = 4.0
const OFFSCREEN_PAD_PX: float = 12.0
const MAX_POI_LEADER_PX: float = 112.0
const MARKER_RING_R: float = 7.5
const KIND_PRIORITY: Dictionary = {
	"waypoint": 100, "terminal": 80, "fuel": 72, "bot": 70, "pass": 64,
	"repair": 60, "rest": 56, "bridge": 52, "hazard": 48, "landmark": 42,
}


static func priority_for_kind(kind: String, is_waypoint: bool = false) -> int:
	return 100 if is_waypoint else int(KIND_PRIORITY.get(kind.strip_edges().to_lower(), 40))


static func build_and_place(
	pois: Array[Dictionary],
	wp: Dictionary,
	to_canvas: Callable,
	poi_label_fn: Callable,
	f_body: Font,
	cs: Vector2,
	ui: Dictionary
) -> Array[Dictionary]:
	var max_lbl_w: float = minf(248.0, maxf(120.0, cs.x - 12.0))
	var obs: Array[Rect2] = []
	for zk: String in ["zoom_in", "zoom_out"]:
		var zb: Button = ui.get(zk) as Button
		if zb != null and is_instance_valid(zb) and zb.visible and zb.size.x > 1.0:
			obs.append(Rect2(zb.position, zb.size).grow(6.0))
	var cands: Array[Dictionary] = []
	for pd: Dictionary in pois:
		var pc: Vector2 = to_canvas.call(Vector2(float(pd["x"]), float(pd["z"]))) as Vector2
		var ltxt: String = str(poi_label_fn.call(pd))
		var lsw: float = f_body.get_string_size(ltxt, HORIZONTAL_ALIGNMENT_LEFT, -1, 11).x
		cands.append({"anchor": pc, "txt": ltxt, "sw": lsw, "box_w": clampf(lsw + 14.0, 44.0, max_lbl_w), "box_h": 18.0, "col": Color(0.96, 0.97, 0.99, 1.0), "bg_col": Color(0.06, 0.075, 0.10, 0.86), "kind": str(pd["kind"]), "is_waypoint": false})
	if bool(wp.get("active", false)):
		var wc: Vector2 = to_canvas.call(wp["world_xz"] as Vector2) as Vector2
		var wtxt: String = str(wp.get("label", ""))
		var wsw: float = f_body.get_string_size(wtxt, HORIZONTAL_ALIGNMENT_LEFT, -1, 11).x
		cands.append({"anchor": wc, "txt": wtxt, "sw": wsw, "box_w": clampf(wsw + 14.0, 56.0, max_lbl_w), "box_h": 19.0, "col": Color(0.68, 1.0, 0.88, 1.0), "bg_col": Color(0.06, 0.14, 0.13, 0.92), "kind": "waypoint", "is_waypoint": true})
	return place_labels(cands, cs, obs)


static func extract_poi_rects(placed: Array[Dictionary]) -> Array[Rect2]:
	var out: Array[Rect2] = []
	for pl: Dictionary in placed:
		if not bool(pl.get("is_waypoint", false)):
			out.append(pl["box"] as Rect2)
	return out


static func queue_batch_shapes(b: RefCounted, placed: Array[Dictionary]) -> void:
	for ld: Dictionary in placed:
		var box: Rect2 = ld["box"] as Rect2
		if bool(ld.get("has_leader", false)):
			var lcol: Color = ld["col"] as Color
			b.call("push_seg", ld["leader_a"] as Vector2, ld["leader_b"] as Vector2, 1.4, Color(lcol.r, lcol.g, lcol.b, 0.72))
		b.call("push_quad", box.position, Vector2(box.end.x, box.position.y), box.end, Vector2(box.position.x, box.end.y), ld["bg_col"] as Color)


static func _ellipsize_label(f_body: Font, raw: String, max_w: float) -> String:
	if f_body == null or raw.is_empty() or f_body.get_string_size(raw, HORIZONTAL_ALIGNMENT_LEFT, -1, 11).x <= max_w: return raw
	var s: String = raw
	while s.length() > 3 and f_body.get_string_size(s + "...", HORIZONTAL_ALIGNMENT_LEFT, -1, 11).x > max_w: s = s.substr(0, s.length() - 1)
	return s.strip_edges(false, true) + "..."

static func draw_labels_text(canvas: CanvasItem, f_body: Font, placed: Array[Dictionary]) -> void:
	for ld: Dictionary in placed:
		var r: Rect2 = ld["box"] as Rect2; var avail_w: float = maxf(24.0, r.size.x - 10.0)
		var txt: String = _ellipsize_label(f_body, str(ld["txt"]), avail_w)
		var sw: float = f_body.get_string_size(txt, HORIZONTAL_ALIGNMENT_LEFT, -1, 11).x if f_body != null else float(ld.get("sw", r.size.x))
		canvas.draw_string(f_body, Vector2(r.position.x + clampf((r.size.x - sw) * 0.5, 5.0, r.size.x * 0.5), r.position.y + 13.0), txt, HORIZONTAL_ALIGNMENT_LEFT, avail_w, 11, ld["col"] as Color)


static func place_labels(items: Array[Dictionary], canvas_size: Vector2, obstacles: Array[Rect2]) -> Array[Dictionary]:
	var placed: Array[Dictionary] = []
	if items.is_empty() or canvas_size.x < 64.0 or canvas_size.y < 48.0:
		return placed
	var work: Array[Dictionary] = []
	for idx: int in range(items.size()):
		var it: Dictionary = items[idx]
		var is_wp: bool = bool(it.get("is_waypoint", false))
		var a: Vector2 = it.get("anchor", Vector2.ZERO) as Vector2
		if (not is_wp) and (a.x < -OFFSCREEN_PAD_PX or a.x > canvas_size.x + OFFSCREEN_PAD_PX or a.y < -OFFSCREEN_PAD_PX or a.y > canvas_size.y + OFFSCREEN_PAD_PX):
			continue
		var entry: Dictionary = it.duplicate()
		entry["_prio"] = int(it.get("priority", priority_for_kind(str(it.get("kind", "")), is_wp)))
		entry["_ord"] = idx
		work.append(entry)
	work.sort_custom(func(x: Dictionary, y: Dictionary) -> bool:
		return int(x["_prio"]) > int(y["_prio"]) if int(x["_prio"]) != int(y["_prio"]) else int(x["_ord"]) < int(y["_ord"]))

	var used_rects: Array[Rect2] = []
	var half_gap: float = LABEL_GAP_PX * 0.5
	var max_xb: float = maxf(MARGIN_PX, canvas_size.x - MARGIN_PX)
	var max_yb: float = maxf(MARGIN_PX, canvas_size.y - MARGIN_PX)
	for it: Dictionary in work:
		var is_wp: bool = bool(it.get("is_waypoint", false))
		var anchor: Vector2 = it.get("anchor", Vector2.ZERO) as Vector2
		var bw: float = clampf(float(it.get("box_w", 60.0)), 36.0, maxf(36.0, canvas_size.x - MARGIN_PX * 2.0))
		var bh: float = maxf(14.0, float(it.get("box_h", 18.0)))
		var slots: Array[Vector2] = _candidate_origins(anchor, bw, bh, is_wp)
		var def_pos: Vector2 = slots[0]
		var chosen: Rect2 = Rect2()
		var chosen_slot: int = -1
		for si: int in range(slots.size()):
			var raw_p: Vector2 = slots[si]
			var cand: Rect2 = Rect2(floor(clampf(raw_p.x, MARGIN_PX, maxf(MARGIN_PX, max_xb - bw))), floor(clampf(raw_p.y, MARGIN_PX, maxf(MARGIN_PX, max_yb - bh))), ceil(bw), ceil(bh))
			if (not is_wp) and _dist_point_to_rect(anchor, cand) > MAX_POI_LEADER_PX:
				continue
			if _hits_any(cand, obstacles, half_gap) or _hits_any(cand, used_rects, half_gap):
				continue
			chosen = cand; chosen_slot = si; break
		if chosen_slot < 0 and is_wp:
			chosen = Rect2(floor(clampf(def_pos.x, MARGIN_PX, maxf(MARGIN_PX, max_xb - bw))), floor(clampf(def_pos.y, MARGIN_PX, maxf(MARGIN_PX, max_yb - bh))), ceil(bw), ceil(bh))
			chosen_slot = 0
		if chosen_slot < 0:
			continue
		used_rects.append(chosen)
		var shifted: bool = (chosen_slot > 0) or (absf(chosen.position.x - def_pos.x) > 4.0) or (absf(chosen.position.y - def_pos.y) > 4.0)
		var leader_a: Vector2 = Vector2.ZERO; var leader_b: Vector2 = Vector2.ZERO; var has_leader: bool = false
		if shifted:
			var edge_pt: Vector2 = Vector2(clampf(anchor.x, chosen.position.x, chosen.end.x), clampf(anchor.y, chosen.position.y, chosen.end.y))
			var delta: Vector2 = edge_pt - anchor
			var dlen: float = delta.length()
			if dlen > MARKER_RING_R + 2.0:
				leader_a = anchor + (delta / dlen) * MARKER_RING_R; leader_b = edge_pt; has_leader = true
		placed.append({
			"box": chosen, "txt": str(it.get("txt", "")), "col": it.get("col", Color.WHITE) as Color,
			"bg_col": it.get("bg_col", Color(0.06, 0.075, 0.10, 0.86)) as Color, "sw": float(it.get("sw", bw)),
			"is_waypoint": is_wp, "has_leader": has_leader, "leader_a": leader_a, "leader_b": leader_b,
		})
	return placed


static func _candidate_origins(pc: Vector2, bw: float, bh: float, is_wp: bool) -> Array[Vector2]:
	var hw: float = bw * 0.5; var hh: float = bh * 0.5
	var above: Vector2 = Vector2(pc.x - hw, pc.y - bh - 14.0)
	var below: Vector2 = Vector2(pc.x - hw, pc.y + 15.0)
	var right: Vector2 = Vector2(pc.x + 14.0, pc.y - hh)
	var left: Vector2 = Vector2(pc.x - bw - 14.0, pc.y - hh)
	var ur: Vector2 = Vector2(pc.x + 14.0, pc.y - bh - 14.0)
	var ul: Vector2 = Vector2(pc.x - bw - 14.0, pc.y - bh - 14.0)
	var lr: Vector2 = Vector2(pc.x + 14.0, pc.y + 15.0)
	var ll: Vector2 = Vector2(pc.x - bw - 14.0, pc.y + 15.0)
	var fu: Vector2 = Vector2(pc.x - hw, pc.y - bh * 2.0 - 19.0)
	var fd: Vector2 = Vector2(pc.x - hw, pc.y + bh + 20.0)
	var fur: Vector2 = Vector2(pc.x + 18.0, pc.y - bh * 2.0 - 19.0)
	var ful: Vector2 = Vector2(pc.x - bw - 18.0, pc.y - bh * 2.0 - 19.0)
	var flr: Vector2 = Vector2(pc.x + 18.0, pc.y + bh + 20.0)
	var fll: Vector2 = Vector2(pc.x - bw - 18.0, pc.y + bh + 20.0)
	if is_wp:
		var wp_slots: Array[Vector2] = [below, above, right, left, lr, ll, ur, ul, fd, fu, flr, fll, fur, ful]
		return wp_slots
	var poi_slots: Array[Vector2] = [above, below, right, left, ur, ul, lr, ll, fu, fd, fur, ful, flr, fll]
	return poi_slots


static func _hits_any(cand: Rect2, rects: Array[Rect2], pad: float) -> bool:
	var grown: Rect2 = cand.grow(pad)
	for r: Rect2 in rects:
		if grown.intersects(r.grow(pad)):
			return true
	return false


static func _dist_point_to_rect(pt: Vector2, r: Rect2) -> float:
	return pt.distance_to(Vector2(clampf(pt.x, r.position.x, r.end.x), clampf(pt.y, r.position.y, r.end.y)))
