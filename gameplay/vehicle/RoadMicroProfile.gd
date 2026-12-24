extends RefCounted

# Deterministic 0-DC multi-zone road micro-profile for ECAS wheel breathing.
# Strictly 0.000m at rest (fades smoothly in from 1.5..6.0 m/s) with 6.20m wheelbase phase lag.

var zone_id: String = "yard"
var odometer_m: float = 0.0


func set_zone_id(new_zone_id: String) -> void:
	var clean: String = new_zone_id.strip_edges().to_lower()
	zone_id = clean if not clean.is_empty() else "yard"


func get_zone_id() -> String:
	return zone_id


func reset_odometer() -> void:
	odometer_m = 0.0


func advance(forward_mps: float, dt: float) -> void:
	odometer_m += forward_mps * dt


func compute_micro_fade(speed_mps: float) -> float:
	return clampf((speed_mps - 1.5) / 4.5, 0.0, 1.0)


func sample_wheel_offset(pivot_z: float, is_right: bool, micro_fade: float) -> float:
	if micro_fade <= 0.001:
		return 0.0
	return sample(odometer_m - pivot_z, is_right) * micro_fade


func sample(s_m: float, is_right: bool) -> float:
	var dh: float = 0.0
	match zone_id:
		"highway":
			var ph: float = 0.55 if is_right else 0.0
			dh += 0.009 * sin(TAU * s_m / 22.0 + ph)
			dh += 0.0045 * sin(TAU * s_m / 11.5 + ph + 1.1)
			var joint_dist: float = absf(fposmod(s_m + 19.0, 38.0) - 19.0)
			if joint_dist < 0.32:
				var u: float = joint_dist / 0.32
				dh -= 0.008 * 0.5 * (1.0 + cos(PI * u))
		"mountain":
			var ph_m: float = 0.45 if is_right else 0.0
			dh += 0.007 * sin(TAU * s_m / 14.0 + ph_m)
			dh += 0.003 * sin(TAU * s_m / 4.5 + ph_m * 2.0)
		"yard":
			var slab_dist: float = absf(fposmod(s_m + 4.25, 8.5) - 4.25)
			if slab_dist < 0.28:
				var u_y: float = slab_dist / 0.28
				dh -= 0.005 * 0.5 * (1.0 + cos(PI * u_y))
		"bumps":
			var ph_b: float = 0.55 if is_right else 0.0
			dh += 0.35 * (0.009 * sin(TAU * s_m / 22.0 + ph_b) + 0.0045 * sin(TAU * s_m / 11.5 + ph_b + 1.1))
		_:
			var ph_d: float = 0.55 if is_right else 0.0
			dh += 0.005 * sin(TAU * s_m / 20.0 + ph_d)
	return dh
