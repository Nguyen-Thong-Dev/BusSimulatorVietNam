extends RefCounted

# Live Session Trip Metrics Tracker (v0.1.23 — BSVN-0123)
# Tracks horizontal driven distance (ignoring >25m teleport spikes), diesel fuel consumed
# (ignoring refuel / preset jumps), coach integrity, infractions & elapsed drive time.

const MIN_STEP_DIST_M: float = 0.005
const MAX_STEP_DIST_M: float = 25.0
const MAX_FUEL_STEP_L: float = 5.0

var trip_distance_m: float = 0.0
var fuel_consumed_l: float = 0.0
var integrity_ratio: float = 1.0
var violation_count: int = 0
var overspeed_count: int = 0
var elapsed_drive_sec: float = 0.0
var start_zone_id: String = "yard"

var _last_pos: Vector3 = Vector3.ZERO
var _has_last_pos: bool = false
var _last_fuel_l: float = -1.0
var _has_last_fuel: bool = false
var _engine_running_sec: float = 0.0


func reset_trip(
	start_zone: String = "yard",
	start_pos: Vector3 = Vector3.ZERO,
	cur_fuel_l: float = -1.0,
	cur_integrity: float = 1.0
) -> void:
	trip_distance_m = 0.0
	fuel_consumed_l = 0.0
	integrity_ratio = clampf(cur_integrity, 0.0, 1.0)
	violation_count = 0
	overspeed_count = 0
	elapsed_drive_sec = 0.0
	_engine_running_sec = 0.0
	var clean_zone: String = start_zone.strip_edges().to_lower()
	start_zone_id = clean_zone if not clean_zone.is_empty() else "yard"
	_last_pos = start_pos
	_has_last_pos = true
	if cur_fuel_l >= 0.0:
		_last_fuel_l = cur_fuel_l
		_has_last_fuel = true
	else:
		_last_fuel_l = -1.0
		_has_last_fuel = false


func notify_teleport(new_pos: Vector3) -> void:
	_last_pos = new_pos
	_has_last_pos = true


func shift_origin(delta: Vector3) -> void:
	if _has_last_pos and delta.is_finite():
		_last_pos += delta


func step(
	dt: float,
	bus_pos: Vector3,
	fuel_l: float,
	integrity: float,
	is_engine_running: bool
) -> void:
	var safe_dt: float = maxf(dt, 0.0)
	elapsed_drive_sec += safe_dt
	if is_engine_running:
		_engine_running_sec += safe_dt
	integrity_ratio = clampf(integrity, 0.0, 1.0)

	if not _has_last_pos:
		_last_pos = bus_pos
		_has_last_pos = true
	else:
		var dx: float = bus_pos.x - _last_pos.x
		var dz: float = bus_pos.z - _last_pos.z
		var step_d: float = Vector2(dx, dz).length()
		if step_d > MIN_STEP_DIST_M and step_d <= MAX_STEP_DIST_M:
			trip_distance_m += step_d
			_last_pos = bus_pos
		elif step_d > MAX_STEP_DIST_M:
			# Ignore teleport / rescue spike while re-anchoring tracker position
			_last_pos = bus_pos

	if fuel_l >= 0.0:
		if not _has_last_fuel:
			_last_fuel_l = fuel_l
			_has_last_fuel = true
		else:
			var delta_fuel: float = _last_fuel_l - fuel_l
			if delta_fuel > 0.0 and delta_fuel < MAX_FUEL_STEP_L:
				fuel_consumed_l += delta_fuel
			_last_fuel_l = fuel_l


func record_violation(code: String = "overspeed") -> void:
	violation_count += 1
	if code.strip_edges().to_lower() == "overspeed":
		overspeed_count += 1


func get_summary() -> Dictionary:
	return {
		"trip_distance_m": trip_distance_m,
		"fuel_consumed_l": fuel_consumed_l,
		"integrity_ratio": integrity_ratio,
		"violation_count": violation_count,
		"overspeed_count": overspeed_count,
		"elapsed_drive_sec": elapsed_drive_sec,
		"start_zone_id": start_zone_id,
	}


func cleanup() -> void:
	trip_distance_m = 0.0
	fuel_consumed_l = 0.0
	integrity_ratio = 1.0
	violation_count = 0
	overspeed_count = 0
	elapsed_drive_sec = 0.0
	start_zone_id = "yard"
	_last_pos = Vector3.ZERO
	_has_last_pos = false
	_last_fuel_l = -1.0
	_has_last_fuel = false
	_engine_running_sec = 0.0
