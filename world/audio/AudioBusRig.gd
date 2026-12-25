extends RefCounted

# Real-Time 1P Cockpit Cabin vs 3P Exterior Audio Bus DSP Rig (v0.1.24)
# Creates two dedicated buses under Master on setup() and tears them down cleanly on cleanup():
#   - Bus_Exterior -> Master: carries engine, retarder, horns, exterior pneumatics & impacts.
#       * 3P Exterior: transparent full spectrum (LPF 19.5 kHz, flat EQ6, dry reverb, 0.0 dB)
#       * 1P Cockpit:  laminated windshield LPF 1580 Hz + warm seat/floor EQ6 (+3.0 dB @ 100 Hz,
#                      -2.6 dB @ 320 Hz, -4.2 dB @ 3.2 kHz, -6.0 dB @ 10 kHz) + tight cabin
#                      early-reflection reverb (wet 0.11, room 0.14) + -2.0 dB cabin comfort trim.
#   - Bus_Cockpit -> Master: carries interior tactile SFX (wipers, blinker relay, low-air chime,
#     suspension cabin thump & 1P windshield rain). Attenuates naturally to -14 dB when outside (3P).

const BUS_EXTERIOR: String = "BSVN_Exterior"
const BUS_COCKPIT: String = "BSVN_Cockpit"

const LPF_HZ_3P: float = 19500.0
const LPF_HZ_1P: float = 1580.0
const EXT_VOL_DB_3P: float = 0.0
const EXT_VOL_DB_1P: float = -2.0
const COCKPIT_VOL_DB_1P: float = 0.0
const COCKPIT_VOL_DB_3P: float = -14.0
const CAM_BLEND_SPEED: float = 6.2  # ~165ms smooth camera acoustic transition

const EQ6_GAINS_1P: Array[float] = [1.5, 3.0, -2.6, -0.5, -4.2, -6.0]

var _is_ready: bool = false
var _is_cockpit_1p: bool = true
var _cam_1p_blend: float = 1.0
var _applied_blend: float = -1.0

var _lpf: AudioEffectLowPassFilter = null
var _eq6: AudioEffectEQ6 = null
var _reverb: AudioEffectReverb = null


func setup(initial_is_1p: bool = true) -> void:
	cleanup()
	_is_cockpit_1p = initial_is_1p
	_cam_1p_blend = 1.0 if initial_is_1p else 0.0
	_applied_blend = -1.0

	var ext_idx: int = _ensure_bus(BUS_EXTERIOR)
	_ensure_bus(BUS_COCKPIT)

	if ext_idx >= 0:
		_lpf = AudioEffectLowPassFilter.new()
		_lpf.cutoff_hz = LPF_HZ_1P if initial_is_1p else LPF_HZ_3P
		_lpf.resonance = 0.52
		AudioServer.add_bus_effect(ext_idx, _lpf)

		_eq6 = AudioEffectEQ6.new()
		AudioServer.add_bus_effect(ext_idx, _eq6)

		_reverb = AudioEffectReverb.new()
		_reverb.room_size = 0.14
		_reverb.damping = 0.78
		_reverb.spread = 0.45
		_reverb.hipass = 0.15
		_reverb.dry = 1.0
		_reverb.wet = 0.11 if initial_is_1p else 0.0
		AudioServer.add_bus_effect(ext_idx, _reverb)

	_is_ready = true
	_apply_dsp_for_blend(_cam_1p_blend)


func get_exterior_bus_name() -> String:
	if _is_ready and AudioServer.get_bus_index(BUS_EXTERIOR) >= 0:
		return BUS_EXTERIOR
	return "Master"


func get_cockpit_bus_name() -> String:
	if _is_ready and AudioServer.get_bus_index(BUS_COCKPIT) >= 0:
		return BUS_COCKPIT
	return "Master"


func is_cockpit_1p() -> bool:
	return _is_cockpit_1p


func get_cam_1p_blend() -> float:
	return _cam_1p_blend


func get_current_lpf_hz() -> float:
	return _lpf.cutoff_hz if _lpf != null else LPF_HZ_3P


func set_camera_mode(mode_id: String, immediate: bool = false) -> void:
	var clean: String = mode_id.strip_edges().to_upper()
	var next_1p: bool = (clean == "COCKPIT_1P" or clean == "1P" or clean == "INTERIOR")
	_is_cockpit_1p = next_1p
	if immediate:
		_cam_1p_blend = 1.0 if next_1p else 0.0
		_apply_dsp_for_blend(_cam_1p_blend)


func update(dt: float) -> void:
	if not _is_ready:
		return
	var target: float = 1.0 if _is_cockpit_1p else 0.0
	if not is_equal_approx(_cam_1p_blend, target):
		_cam_1p_blend = move_toward(_cam_1p_blend, target, clampf(dt, 0.0, 0.1) * CAM_BLEND_SPEED)
	if absf(_cam_1p_blend - _applied_blend) > 0.002:
		_apply_dsp_for_blend(_cam_1p_blend)


func cleanup() -> void:
	_is_ready = false
	_remove_bus_clean(BUS_COCKPIT)
	_remove_bus_clean(BUS_EXTERIOR)
	_lpf = null
	_eq6 = null
	_reverb = null
	_applied_blend = -1.0


func _ensure_bus(bus_name: String) -> int:
	var idx: int = AudioServer.get_bus_index(bus_name)
	if idx < 0:
		idx = AudioServer.bus_count
		AudioServer.add_bus(idx)
		AudioServer.set_bus_name(idx, bus_name)
	AudioServer.set_bus_send(idx, "Master")
	AudioServer.set_bus_mute(idx, false)
	AudioServer.set_bus_volume_db(idx, 0.0)
	for ei: int in range(AudioServer.get_bus_effect_count(idx) - 1, -1, -1):
		AudioServer.remove_bus_effect(idx, ei)
	return idx


func _remove_bus_clean(bus_name: String) -> void:
	var idx: int = AudioServer.get_bus_index(bus_name)
	if idx <= 0:
		return
	for ei: int in range(AudioServer.get_bus_effect_count(idx) - 1, -1, -1):
		AudioServer.remove_bus_effect(idx, ei)
	AudioServer.remove_bus(idx)


func _apply_dsp_for_blend(b: float) -> void:
	_applied_blend = clampf(b, 0.0, 1.0)
	var ext_idx: int = AudioServer.get_bus_index(BUS_EXTERIOR)
	var cp_idx: int = AudioServer.get_bus_index(BUS_COCKPIT)

	if _lpf != null:
		# Perceptually smooth logarithmic frequency interpolation between 19.5 kHz (3P) and 1580 Hz (1P)
		var log_hz: float = lerpf(log(LPF_HZ_3P), log(LPF_HZ_1P), _applied_blend)
		_lpf.cutoff_hz = clampf(exp(log_hz), LPF_HZ_1P, LPF_HZ_3P)
		_lpf.resonance = lerpf(0.50, 0.54, _applied_blend)

	if _eq6 != null:
		for band_i: int in range(6):
			_eq6.set_band_gain_db(band_i, EQ6_GAINS_1P[band_i] * _applied_blend)

	if _reverb != null:
		_reverb.wet = 0.11 * _applied_blend

	if ext_idx >= 0:
		AudioServer.set_bus_volume_db(ext_idx, lerpf(EXT_VOL_DB_3P, EXT_VOL_DB_1P, _applied_blend))
		# Bypass EQ6 and Reverb when fully 3P for zero wasted mobile DSP cycles
		var in_1p_dsp: bool = _applied_blend > 0.01
		if AudioServer.get_bus_effect_count(ext_idx) >= 3:
			AudioServer.set_bus_effect_enabled(ext_idx, 0, in_1p_dsp)
			AudioServer.set_bus_effect_enabled(ext_idx, 1, in_1p_dsp)
			AudioServer.set_bus_effect_enabled(ext_idx, 2, in_1p_dsp)

	if cp_idx >= 0:
		AudioServer.set_bus_volume_db(cp_idx, lerpf(COCKPIT_VOL_DB_3P, COCKPIT_VOL_DB_1P, _applied_blend))
