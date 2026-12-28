extends RefCounted

# Vietnamese QCVN 41 P.127 Circular Speed Limit Sign, Overspeed Alert / Traffic Violation,
# One-Shot Low-Fuel (<15%) & Heavy-Damage (<40%) Warnings, and Trip Odometer (v0.1.23)
# Renders 100% through existing HudSdfBatcher passes (0 extra textures, 0 extra draw calls).

const _BatcherScript := preload("res://ui/hud/HudSdfBatcher.gd")
const _LayoutScript := preload("res://ui/hud/HudLayout.gd")

const DEFAULT_ROUTE_JSON_PATH: String = "res://data/routes/rt00_test_corridor.json"
const LOW_FUEL_HYSTERESIS: float = 0.03
const HEAVY_DAMAGE_HYSTERESIS: float = 0.05

const COL_QCVN_RED: Color = Color(0.839, 0.141, 0.141, 1.0)
const COL_QCVN_RED_PULSE: Color = Color(1.0, 0.24, 0.20, 1.0)
const COL_QCVN_HALO: Color = Color(0.96, 0.20, 0.16, 0.56)
const COL_QCVN_WHITE: Color = Color(0.976, 0.980, 0.988, 1.0)
const COL_QCVN_TEXT: Color = Color(0.10, 0.11, 0.13, 1.0)
const COL_QCVN_SHADOW: Color = Color(0.04, 0.05, 0.07, 0.42)

var loaded_route_id: String = ""
var zone_limits_kmh: Dictionary = {}
var active_zone_id: String = "yard"
var active_edge_speed_limit_kmh: float = 0.0
var speed_limit_kmh: float = 30.0
var is_overspeed: bool = false
var low_fuel_active: bool = false
var heavy_damage_active: bool = false
var trip_distance_m: float = 0.0

var _overspeed_hold_sec: float = 0.0
var _overspeed_cooldown_sec: float = 0.0
var _low_fuel_warned: bool = false
var _heavy_damage_warned: bool = false


func _init() -> void:
	_seed_default_limits()
	speed_limit_kmh = get_limit_kmh_for_zone(active_zone_id)


func _seed_default_limits() -> void:
	zone_limits_kmh.clear()
	for k: Variant in GameConstants.ZONE_SPEED_LIMITS_KMH.keys():
		zone_limits_kmh[str(k).strip_edges().to_lower()] = float(GameConstants.ZONE_SPEED_LIMITS_KMH[k])


func load_route_limits(route_id: String) -> void:
	_seed_default_limits()
	active_edge_speed_limit_kmh = 0.0
	var clean_id: String = route_id.strip_edges()
	if clean_id.is_empty() and ProfileState != null and ProfileState.pending_launch_config is Dictionary:
		clean_id = str(ProfileState.pending_launch_config.get("route_id", "")).strip_edges()
	loaded_route_id = clean_id

	var root: Dictionary = _load_route_dict(clean_id)
	var zones_v: Variant = root.get("zones", null)
	if zones_v is Dictionary:
		var zones_d: Dictionary = zones_v as Dictionary
		for zk: Variant in zones_d.keys():
			var zv: Variant = zones_d[zk]
			if zv is Dictionary:
				var zd: Dictionary = zv as Dictionary
				if zd.has("speed_limit_kmh"):
					var lim: float = float(zd.get("speed_limit_kmh", 0.0))
					if lim > 0.0:
						zone_limits_kmh[str(zk).strip_edges().to_lower()] = lim
	speed_limit_kmh = get_limit_kmh_for_zone(active_zone_id)


func _load_route_dict(clean_id: String) -> Dictionary:
	if not clean_id.is_empty() and DataCatalog != null and DataCatalog.has_method("load_route_detail"):
		var detail_v: Variant = DataCatalog.call("load_route_detail", clean_id)
		if detail_v is Dictionary and not (detail_v as Dictionary).is_empty():
			return detail_v as Dictionary
	var route_path: String = _resolve_route_json_path(clean_id)
	if not FileAccess.file_exists(route_path):
		route_path = DEFAULT_ROUTE_JSON_PATH
	if not FileAccess.file_exists(route_path):
		return {}
	var f: FileAccess = FileAccess.open(route_path, FileAccess.READ)
	if f == null:
		return {}
	var raw: String = f.get_as_text()
	f.close()
	var parsed: Variant = JSON.parse_string(raw)
	return parsed as Dictionary if parsed is Dictionary else {}


func _resolve_route_json_path(clean_id: String) -> String:
	if not clean_id.is_empty():
		if DataCatalog != null and DataCatalog.has_method("get_route_by_id"):
			var rmeta: Variant = DataCatalog.call("get_route_by_id", clean_id)
			if rmeta is Dictionary:
				var d: Dictionary = rmeta as Dictionary
				var p: String = str(d.get("detail_path", d.get("route_json_path", ""))).strip_edges()
				if not p.is_empty() and FileAccess.file_exists(p):
					return p
		var direct: String = "res://data/routes/%s.json" % clean_id
		if FileAccess.file_exists(direct):
			return direct
	return DEFAULT_ROUTE_JSON_PATH


func get_limit_kmh_for_zone(zone_id: String) -> float:
	var clean_z: String = zone_id.strip_edges().to_lower()
	if clean_z.is_empty():
		return float(zone_limits_kmh.get("yard", 30.0))
	if zone_limits_kmh.has(clean_z):
		return float(zone_limits_kmh[clean_z])
	if GameConstants.ZONE_SPEED_LIMITS_KMH.has(clean_z):
		return float(GameConstants.ZONE_SPEED_LIMITS_KMH[clean_z])
	return 50.0


func has_zone_limit(zone_id: String) -> bool:
	var clean_z: String = zone_id.strip_edges().to_lower()
	return not clean_z.is_empty() and (zone_limits_kmh.has(clean_z) or GameConstants.ZONE_SPEED_LIMITS_KMH.has(clean_z))


func set_active_edge_speed_limit_kmh(limit_kmh: float, zone_id: String = "") -> void:
	var clean_z: String = zone_id.strip_edges().to_lower()
	if not clean_z.is_empty():
		active_zone_id = clean_z
	active_edge_speed_limit_kmh = maxf(limit_kmh, 0.0) if is_finite(limit_kmh) else 0.0
	speed_limit_kmh = active_edge_speed_limit_kmh if active_edge_speed_limit_kmh > 0.0 else get_limit_kmh_for_zone(active_zone_id)


func update_state(dt: float, speed_kmh: float, zone_id: String, fuel_ratio: float, integrity_ratio: float, hud: Control = null) -> void:
	var clean_z: String = zone_id.strip_edges().to_lower()
	if not clean_z.is_empty():
		active_zone_id = clean_z
	speed_limit_kmh = active_edge_speed_limit_kmh if active_edge_speed_limit_kmh > 0.0 else get_limit_kmh_for_zone(active_zone_id)

	var safe_dt: float = maxf(dt, 0.0)
	var spd_abs: float = absf(speed_kmh)
	is_overspeed = (spd_abs > speed_limit_kmh + GameConstants.OVERSPEED_GRACE_KMH)
	if _overspeed_cooldown_sec > 0.0:
		_overspeed_cooldown_sec = maxf(0.0, _overspeed_cooldown_sec - safe_dt)
	if is_overspeed:
		_overspeed_hold_sec += safe_dt
		if _overspeed_hold_sec >= GameConstants.OVERSPEED_INFRACTION_HOLD_SEC and _overspeed_cooldown_sec <= 0.0:
			_overspeed_cooldown_sec = GameConstants.OVERSPEED_INFRACTION_COOLDOWN_SEC
			_overspeed_hold_sec = 0.0
			_emit_overspeed_alert(spd_abs, hud)
	else:
		_overspeed_hold_sec = 0.0

	var f_r: float = clampf(fuel_ratio, 0.0, 1.0)
	low_fuel_active = (f_r < GameConstants.LOW_FUEL_WARN_RATIO and f_r > 0.005)
	if low_fuel_active:
		if not _low_fuel_warned:
			_low_fuel_warned = true
			_show_toast(hud, _t("hud_low_fuel_warn", "SẮP HẾT DẦU (<15%)! Hãy ghé trạm xăng hoặc đổ dầu trong Gara"), 2.6)
	elif f_r >= GameConstants.LOW_FUEL_WARN_RATIO + LOW_FUEL_HYSTERESIS:
		_low_fuel_warned = false

	var d_r: float = clampf(integrity_ratio, 0.0, 1.0)
	heavy_damage_active = (d_r < GameConstants.HEAVY_DAMAGE_WARN_RATIO and d_r > 0.01)
	if heavy_damage_active:
		if not _heavy_damage_warned:
			_heavy_damage_warned = true
			_show_toast(hud, _t("hud_heavy_damage_warn", "XE HƯ HỎNG NẶNG (<40%)! Công suất động cơ bị giảm"), 2.6)
	elif d_r >= GameConstants.HEAVY_DAMAGE_WARN_RATIO + HEAVY_DAMAGE_HYSTERESIS:
		_heavy_damage_warned = false


func _emit_overspeed_alert(spd_abs: float, hud: Control) -> void:
	if EventBus != null and EventBus.has_signal("overspeed_warning_triggered"):
		EventBus.overspeed_warning_triggered.emit(spd_abs, speed_limit_kmh, active_zone_id)
	var disp_limit: int = get_display_limit()
	var unit_lbl: String = "mph" if _is_mph() else "km/h"
	var msg: String = Localization.tf("hud_overspeed_warn_fmt", [disp_limit, unit_lbl]) if Localization != null else ("QUÁ TỐC ĐỘ! Giới hạn %d %s — Hãy giảm ga!" % [disp_limit, unit_lbl])
	_show_toast(hud, msg, 2.4)
	if ProfileState == null or ProfileState.realism_traffic_fines:
		if EventBus != null and EventBus.has_signal("traffic_violation"):
			EventBus.traffic_violation.emit("overspeed", 0, msg)


func set_trip_distance_m(dist_m: float) -> void:
	trip_distance_m = maxf(dist_m, 0.0)


func get_trip_distance_m() -> float:
	return trip_distance_m


func reset_trip_alerts() -> void:
	is_overspeed = false
	low_fuel_active = false
	heavy_damage_active = false
	_overspeed_hold_sec = 0.0
	_overspeed_cooldown_sec = 0.0
	_low_fuel_warned = false
	_heavy_damage_warned = false


func format_trip_text() -> String:
	var km: float = maxf(trip_distance_m, 0.0) / 1000.0
	if _is_mph():
		var mi: float = km * GameConstants.KM_TO_MILES
		return Localization.tf("hud_trip_mi_fmt", [mi]) if Localization != null else ("%.1f mi" % mi)
	return Localization.tf("hud_trip_km_fmt", [km]) if Localization != null else ("%.1f km" % km)


func get_display_limit() -> int:
	if _is_mph():
		return int(round(speed_limit_kmh * GameConstants.KMH_TO_MPH))
	return int(round(speed_limit_kmh))


func queue_static_skins(b: _BatcherScript, lay: _LayoutScript, ga: float) -> void:
	if b == null or lay == null:
		return
	if lay.rect_odometer.size.x > 1.0 and lay.rect_odometer.size.y > 1.0:
		b.queue_glass_card(lay.rect_odometer, Color(1.0, 1.0, 1.0, ga))


func push_dynamic_vectors(b: _BatcherScript, lay: _LayoutScript, ga: float, blink_fast: bool) -> void:
	if b == null or lay == null:
		return
	var r_sign: Rect2 = lay.rect_speed_sign
	if r_sign.size.x <= 2.0 or r_sign.size.y <= 2.0:
		return
	var c: Vector2 = r_sign.position + r_sign.size * 0.5
	var rad: float = minf(r_sign.size.x, r_sign.size.y) * 0.5
	b.push_disc(c + Vector2(0.0, 1.2), rad + 0.8, 24, b.mod_a(COL_QCVN_SHADOW, ga))
	if is_overspeed and blink_fast:
		b.push_disc(c, rad + 2.8, 24, b.mod_a(COL_QCVN_HALO, ga))
	var ring_col: Color = COL_QCVN_RED_PULSE if (is_overspeed and blink_fast) else COL_QCVN_RED
	b.push_disc(c, rad, 24, b.mod_a(ring_col, ga))
	b.push_disc(c, rad * 0.78, 24, b.mod_a(COL_QCVN_WHITE, ga))


func draw_dynamic_text_disp(dyn_canvas: CanvasItem, f_disp: Font, b: _BatcherScript, lay: _LayoutScript, ga: float) -> void:
	if dyn_canvas == null or f_disp == null or b == null or lay == null:
		return
	var r_sign: Rect2 = lay.rect_speed_sign
	if r_sign.size.x > 2.0 and r_sign.size.y > 2.0:
		var lim_txt: String = "%d" % get_display_limit()
		var sign_fs: int = clampi(int(round(r_sign.size.y * 0.44)), 16, 24)
		if lim_txt.length() >= 3:
			sign_fs = maxi(13, sign_fs - 3)
		var sign_y: float = r_sign.position.y + r_sign.size.y * 0.5 + float(sign_fs) * 0.36
		dyn_canvas.draw_string(f_disp, Vector2(r_sign.position.x, sign_y), lim_txt, HORIZONTAL_ALIGNMENT_CENTER, r_sign.size.x, sign_fs, b.mod_a(COL_QCVN_TEXT, ga))
	var r_odo: Rect2 = lay.rect_odometer
	if r_odo.size.x > 2.0 and r_odo.size.y > 2.0:
		var odo_txt: String = format_trip_text()
		var odo_fs: int = 10 if lay.is_compact_aspect else 11
		var avail_w: float = maxf(24.0, r_odo.size.x - 6.0)
		while odo_fs > 8 and f_disp.get_string_size(odo_txt, HORIZONTAL_ALIGNMENT_LEFT, -1.0, odo_fs).x > avail_w:
			odo_fs -= 1
		var odo_y: float = r_odo.position.y + r_odo.size.y * 0.5 + float(odo_fs) * 0.36
		dyn_canvas.draw_string(f_disp, Vector2(r_odo.position.x + 3.0, odo_y), odo_txt, HORIZONTAL_ALIGNMENT_CENTER, avail_w, odo_fs, b.mod_a(_BatcherScript.COL_WHITE, ga))


func cleanup() -> void:
	zone_limits_kmh.clear()
	loaded_route_id = ""
	active_zone_id = "yard"
	active_edge_speed_limit_kmh = 0.0
	speed_limit_kmh = 30.0
	trip_distance_m = 0.0
	reset_trip_alerts()


func _is_mph() -> bool:
	return ProfileState != null and ProfileState.speed_unit == "mph"


func _t(key: String, fallback: String) -> String:
	if Localization != null:
		var out: String = Localization.t(key)
		if out != key:
			return out
	return fallback


func _show_toast(hud: Control, msg: String, duration: float) -> void:
	if hud != null and is_instance_valid(hud) and hud.has_method("show_toast"):
		hud.call("show_toast", msg, duration)
