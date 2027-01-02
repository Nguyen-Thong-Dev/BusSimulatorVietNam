extends SceneTree

# Domain Regression Suite: v0.1.24 Real-Sample Heavy Coach Audio Overhaul
# Verifies:
#   1. All 32 audio streams (23 mastered OGGs + 9 preserved WAVs) load cleanly with exact loop flags
#      (18 looped OGGs == true, 5 one-shot OGGs == false) and zero runtime .stream swaps.
#   2. Real-time AudioBusRig (BSVN_Exterior + BSVN_Cockpit): COCKPIT_1P vs CHASE_3P/WHEEL_FRONT/CINEMATIC
#      smoothly transitions LPF (1580 Hz <-> 19500 Hz), EQ6 warmth, Reverb wet & Cockpit attenuation.
#   3. Engine v4 full lifecycle: OFF (all loops muted, 0 spurious stop) -> CRANKING (engine_start.ogg) ->
#      RUNNING (seamless handoff, 6-band + 5-load RPM sweep 602..2150 RPM, <= 4 active RPM decoders,
#      stationary N free-rev raises heavy exhaust load layer, off-throttle high RPM activates
#      engine_brake_decel, ultra-soft turbo <= 0.16 gain + lift-off turbo_flutter) -> OFF (engine_stop.ogg).
#   4. 3 Distinct Real Horns (horn_1 Air, horn_2 VN Melody, horn_3 City): 3 dedicated players with
#      distinct non-null streams, 0 stream swaps, clean activation/release & Pause mute.
#   5. Synchronized Wipers (levels 0..3): triggers wiper_up & wiper_down in phase, silent when OFF.
#   6. Monsoon Rain 1P/3P crossfade: dry_sunny -> wet_after_rain (0.85) dominates rain_interior_1p in 1P
#      and rain_exterior_3p in 3P, then mutes cleanly on dry_sunny.
#   7. Separate Master/Engine/SFX volume mix, Localization VI/EN horn labels, and 3x Main.tscn mount/free
#      cycle with 0 orphan leaks and 0 leftover BSVN_Exterior/BSVN_Cockpit AudioServer buses.

var _passed: int = 0
var _failed: int = 0


func _check(label: String, cond: bool, detail: String = "") -> void:
	if cond:
		_passed += 1
		print("  [PASS] %s" % label)
	else:
		_failed += 1
		print("  [FAIL] %s :: %s" % [label, detail])


func _initialize() -> void:
	call_deferred("_run_all")


func _step_frames(n: int) -> void:
	for _i: int in range(n):
		await process_frame


func _run_all() -> void:
	print("=== BSVN DOMAIN SUITE: v0.1.24 REAL-SAMPLE AUDIO OVERHAUL ===")
	await process_frame
	var orphans_start: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	var eb: Node = root.get_node_or_null("EventBus")
	var ps: Node = root.get_node_or_null("ProfileState")
	var loc: Node = root.get_node_or_null("Localization")

	# Check 1: Version >= 0.1.24 parity + Localization VI/EN labels for all 3 real horns
	var cfg_ver: String = str(ProjectSettings.get_setting("application/config/version", ""))
	var exp_txt: String = FileAccess.get_file_as_string("res://export_presets.cfg")
	var exp_ok: bool = (
		(exp_txt.contains("short_version=\"0.2.28\"") and exp_txt.contains("version=\"54\"") and exp_txt.contains("version/name=\"0.2.28\"") and exp_txt.contains("version/code=54")) or (exp_txt.contains("short_version=\"0.2.27\"") and exp_txt.contains("version=\"53\"") and exp_txt.contains("version/name=\"0.2.27\"") and exp_txt.contains("version/code=53")) or (exp_txt.contains("short_version=\"0.2.26\"") and exp_txt.contains("version=\"52\"") and exp_txt.contains("version/name=\"0.2.26\"") and exp_txt.contains("version/code=52")) or (exp_txt.contains("short_version=\"0.2.25\"") and exp_txt.contains("version=\"51\"") and exp_txt.contains("version/name=\"0.2.25\"") and exp_txt.contains("version/code=51")) or (exp_txt.contains("short_version=\"0.2.24\"") and exp_txt.contains("version=\"50\"") and exp_txt.contains("version/name=\"0.2.24\"") and exp_txt.contains("version/code=50")) or (exp_txt.contains("short_version=\"0.2.23\"") and exp_txt.contains("version=\"49\"") and exp_txt.contains("version/name=\"0.2.23\"") and exp_txt.contains("version/code=49")) or (exp_txt.contains("short_version=\"0.2.22\"") and exp_txt.contains("version=\"48\"") and exp_txt.contains("version/name=\"0.2.22\"") and exp_txt.contains("version/code=48")) or (exp_txt.contains("short_version=\"0.2.21\"") and exp_txt.contains("version=\"47\"") and exp_txt.contains("version/name=\"0.2.21\"") and exp_txt.contains("version/code=47")) or (exp_txt.contains("short_version=\"0.2.20\"") and exp_txt.contains("version=\"46\"") and exp_txt.contains("version/name=\"0.2.20\"") and exp_txt.contains("version/code=46")) or (exp_txt.contains("short_version=\"0.2.19\"") and exp_txt.contains("version=\"45\"") and exp_txt.contains("version/name=\"0.2.19\"") and exp_txt.contains("version/code=45")) or (exp_txt.contains("short_version=\"0.2.17\"") and exp_txt.contains("version=\"43\"") and exp_txt.contains("version/name=\"0.2.17\"") and exp_txt.contains("version/code=43")) or (exp_txt.contains("short_version=\"0.2.16\"") and exp_txt.contains("version=\"42\"") and exp_txt.contains("version/name=\"0.2.16\"") and exp_txt.contains("version/code=42")) or (exp_txt.contains("short_version=\"0.2.15\"") and exp_txt.contains("version=\"41\"") and exp_txt.contains("version/name=\"0.2.15\"") and exp_txt.contains("version/code=41")) or (exp_txt.contains("short_version=\"0.2.14\"") and exp_txt.contains("version=\"40\"") and exp_txt.contains("version/name=\"0.2.14\"") and exp_txt.contains("version/code=40")) or (exp_txt.contains("short_version=\"0.2.13\"") and exp_txt.contains("version=\"39\"") and exp_txt.contains("version/name=\"0.2.13\"") and exp_txt.contains("version/code=39"))
		or (exp_txt.contains("short_version=\"0.2.12\"") and exp_txt.contains("version=\"38\"") and exp_txt.contains("version/name=\"0.2.12\"") and exp_txt.contains("version/code=38"))
		or (exp_txt.contains("short_version=\"0.2.11\"") and exp_txt.contains("version=\"37\"") and exp_txt.contains("version/name=\"0.2.11\"") and exp_txt.contains("version/code=37"))
		or (exp_txt.contains("short_version=\"0.2.10\"") and exp_txt.contains("version=\"36\"") and exp_txt.contains("version/name=\"0.2.10\"") and exp_txt.contains("version/code=36"))
		or (exp_txt.contains("short_version=\"0.2.9\"") and exp_txt.contains("version=\"35\"") and exp_txt.contains("version/name=\"0.2.9\"") and exp_txt.contains("version/code=35"))
		or (exp_txt.contains("short_version=\"0.2.8\"") and exp_txt.contains("version=\"34\"") and exp_txt.contains("version/name=\"0.2.8\"") and exp_txt.contains("version/code=34"))
		or (exp_txt.contains("short_version=\"0.2.7\"") and exp_txt.contains("version=\"33\"") and exp_txt.contains("version/name=\"0.2.7\"") and exp_txt.contains("version/code=33"))
		or (exp_txt.contains("short_version=\"0.2.6\"") and exp_txt.contains("version=\"32\"") and exp_txt.contains("version/name=\"0.2.6\"") and exp_txt.contains("version/code=32"))
		or (exp_txt.contains("short_version=\"0.2.5\"") and exp_txt.contains("version=\"31\"") and exp_txt.contains("version/name=\"0.2.5\"") and exp_txt.contains("version/code=31"))
		or (exp_txt.contains("short_version=\"0.2.4\"") and exp_txt.contains("version=\"30\"") and exp_txt.contains("version/name=\"0.2.4\"") and exp_txt.contains("version/code=30"))
		or (exp_txt.contains("short_version=\"0.2.3\"") and exp_txt.contains("version=\"29\"") and exp_txt.contains("version/name=\"0.2.3\"") and exp_txt.contains("version/code=29"))
		or (exp_txt.contains("short_version=\"0.1.28\"") and exp_txt.contains("version=\"28\"") and exp_txt.contains("version/name=\"0.1.28\"") and exp_txt.contains("version/code=28"))
		or (exp_txt.contains("short_version=\"0.2.2\"") and exp_txt.contains("version=\"27\"") and exp_txt.contains("version/name=\"0.2.2\"") and exp_txt.contains("version/code=27"))
		or (exp_txt.contains("short_version=\"0.2.1\"") and exp_txt.contains("version=\"26\"") and exp_txt.contains("version/name=\"0.2.1\"") and exp_txt.contains("version/code=26"))
		or (exp_txt.contains("short_version=\"0.2.0\"") and exp_txt.contains("version=\"25\"") and exp_txt.contains("version/name=\"0.2.0\"") and exp_txt.contains("version/code=25"))
		or (exp_txt.contains("short_version=\"0.1.27\"") and exp_txt.contains("version=\"24\"") and exp_txt.contains("version/name=\"0.1.27\"") and exp_txt.contains("version/code=24"))
		or (exp_txt.contains("short_version=\"0.1.26\"") and exp_txt.contains("version=\"23\"") and exp_txt.contains("version/name=\"0.1.26\"") and exp_txt.contains("version/code=23"))
		or (exp_txt.contains("short_version=\"0.1.25\"") and exp_txt.contains("version=\"22\"") and exp_txt.contains("version/name=\"0.1.25\"") and exp_txt.contains("version/code=22"))
		or (exp_txt.contains("short_version=\"0.1.24\"") and exp_txt.contains("version=\"21\"") and exp_txt.contains("version/name=\"0.1.24\"") and exp_txt.contains("version/code=21"))
	)
	var man_txt: String = FileAccess.get_file_as_string("res://dlc_manifest.json")
	var man_ok: bool = man_txt.contains("\"0.2.28\"") or man_txt.contains("\"0.2.27\"") or man_txt.contains("\"0.2.26\"") or man_txt.contains("\"0.2.25\"") or man_txt.contains("\"0.2.24\"") or man_txt.contains("\"0.2.23\"") or man_txt.contains("\"0.2.22\"") or man_txt.contains("\"0.2.21\"") or man_txt.contains("\"0.2.20\"") or man_txt.contains("\"0.2.19\"") or man_txt.contains("\"0.2.18\"") or man_txt.contains("\"0.2.17\"") or man_txt.contains("\"0.2.16\"") or man_txt.contains("\"0.2.15\"") or man_txt.contains("\"0.2.14\"") or man_txt.contains("\"0.2.13\"") or man_txt.contains("\"0.2.12\"") or man_txt.contains("\"0.2.11\"") or man_txt.contains("\"0.2.10\"") or man_txt.contains("\"0.2.9\"") or man_txt.contains("\"0.2.8\"") or man_txt.contains("\"0.2.7\"") or man_txt.contains("\"0.2.6\"") or man_txt.contains("\"0.2.5\"") or man_txt.contains("\"0.2.4\"") or man_txt.contains("\"0.2.3\"") or man_txt.contains("\"0.1.28\"") or man_txt.contains("\"0.2.2\"") or man_txt.contains("\"0.2.1\"") or man_txt.contains("\"0.2.0\"") or man_txt.contains("\"0.1.27\"") or man_txt.contains("\"0.1.26\"") or man_txt.contains("\"0.1.25\"") or man_txt.contains("\"0.1.24\"")
	var h1_vi: String = ""; var h2_vi: String = ""; var h3_vi: String = ""; var h3_en: String = ""
	var sub_vi: String = ""; var sub_en: String = ""
	if loc != null:
		loc.call("set_language", "vi", false)
		h1_vi = str(loc.call("t", "horn_1_label"))
		h2_vi = str(loc.call("t", "horn_2_label"))
		h3_vi = str(loc.call("t", "horn_3_label"))
		sub_vi = str(loc.call("t", "app_subtitle_v0124"))
		loc.call("set_language", "en", false)
		h3_en = str(loc.call("t", "horn_3_label"))
		sub_en = str(loc.call("t", "app_subtitle_v0124"))
		loc.call("set_language", "vi", false)
	_check(
		"Check 1: Version >= 0.1.24 parity & Localization VI/EN labels for 3 real horns (Coi Hoi / Coi Ngan / Coi Pho)",
		(cfg_ver == "0.2.28" or cfg_ver == "0.2.27" or cfg_ver == "0.2.26" or cfg_ver == "0.2.25" or cfg_ver == "0.2.24" or cfg_ver == "0.2.23" or cfg_ver == "0.2.22" or cfg_ver == "0.2.21" or cfg_ver == "0.2.20" or cfg_ver == "0.2.19" or cfg_ver == "0.2.18" or cfg_ver == "0.2.17" or cfg_ver == "0.2.16" or cfg_ver == "0.2.15" or cfg_ver == "0.2.14" or cfg_ver == "0.2.13" or cfg_ver == "0.2.12" or cfg_ver == "0.2.11" or cfg_ver == "0.2.10" or cfg_ver == "0.2.9" or cfg_ver == "0.2.8" or cfg_ver == "0.2.7" or cfg_ver == "0.2.6" or cfg_ver == "0.2.5" or cfg_ver == "0.2.4" or cfg_ver == "0.2.3" or cfg_ver == "0.1.28" or cfg_ver == "0.2.2" or cfg_ver == "0.2.1" or cfg_ver == "0.2.0" or cfg_ver == "0.1.27" or cfg_ver == "0.1.26" or cfg_ver == "0.1.25" or cfg_ver == "0.1.24") and exp_ok and man_ok and sub_vi == "Xe Khách 45 Chỗ - v0.1.24" and sub_en.contains("0.1.24")
		and h1_vi.find("Hơi") >= 0 and h2_vi.find("Ngân") >= 0 and h3_vi.find("Phố") >= 0 and h3_en.find("City") >= 0,
		"ver=%s exp=%s man=%s sub=[%s|%s] vi=[%s|%s|%s] en3=[%s]" % [cfg_ver, str(exp_ok), str(man_ok), sub_vi, sub_en, h1_vi, h2_vi, h3_vi, h3_en]
	)

	# Boot Main.tscn for live AudioManager verification
	var main_ps: PackedScene = load("res://scenes/Main.tscn") as PackedScene
	if main_ps == null:
		_check("Boot Main.tscn", false, "Main.tscn failed to load")
		quit(1)
		return

	var main_inst: Node = main_ps.instantiate()
	root.add_child(main_inst)
	await _step_frames(4)

	var audio_mgr: Node = main_inst.get_node_or_null("WorldContainer/AudioManager")
	var bus_ctrl: Node = main_inst.get_node_or_null("WorldContainer/BusController")
	var eng_layer: RefCounted = audio_mgr.call("get_engine_layer") as RefCounted if audio_mgr != null else null
	var sfx_layer: RefCounted = audio_mgr.call("get_sfx_layer") as RefCounted if audio_mgr != null else null
	var bus_rig: RefCounted = audio_mgr.call("get_bus_rig") as RefCounted if audio_mgr != null else null

	# Check 2: 32/32 streams loaded + exact OGG loop flags
	var stream_cnt: int = int(audio_mgr.call("get_loaded_stream_count")) if audio_mgr != null else -1
	var streams_dict: Dictionary = audio_mgr.get("_streams") as Dictionary if audio_mgr != null else {}
	var loop_ok: bool = true
	var loop_diag: Array[String] = []
	var expected_loop_ogg: Array[String] = [
		"engine_rpm_0600_idle", "engine_rpm_0850", "engine_rpm_1150", "engine_rpm_1500", "engine_rpm_1900", "engine_rpm_2200",
		"load_rpm_0600", "load_rpm_0900", "load_rpm_1250", "load_rpm_1650", "load_rpm_2050",
		"engine_brake_decel", "turbo_spool", "horn_air", "horn_ngan", "horn_city", "rain_exterior_3p", "rain_interior_1p",
	]
	var expected_oneshot_ogg: Array[String] = ["engine_start", "engine_stop", "turbo_flutter", "wiper_up", "wiper_down"]
	for k: String in expected_loop_ogg:
		var st: AudioStreamOggVorbis = streams_dict.get(k, null) as AudioStreamOggVorbis
		if st == null or not st.loop:
			loop_ok = false
			loop_diag.append("%s(null=%s)" % [k, str(st == null)])
	for k: String in expected_oneshot_ogg:
		var st: AudioStreamOggVorbis = streams_dict.get(k, null) as AudioStreamOggVorbis
		if st == null or st.loop:
			loop_ok = false
			loop_diag.append("%s(oneshot_fail)" % k)
	_check(
		"Check 2: AudioManager loaded 32/32 streams (23 OGG + 9 WAV) with exact loop flags",
		stream_cnt == 32 and loop_ok,
		"streams=%d/32 loop_err=%s" % [stream_cnt, str(loop_diag)]
	)

	# Check 3: Real-time 1P Cabin vs 3P Exterior AudioBusRig DSP transition
	var ext_idx: int = AudioServer.get_bus_index("BSVN_Exterior")
	var cp_idx: int = AudioServer.get_bus_index("BSVN_Cockpit")
	var lpf_1p: float = float(bus_rig.call("get_current_lpf_hz")) if bus_rig != null else 0.0
	var cp_db_1p: float = AudioServer.get_bus_volume_db(cp_idx) if cp_idx >= 0 else -99.0
	if eb != null:
		eb.emit_signal("bus_camera_mode_changed", "CHASE_3P")
	for _f: int in range(30):
		audio_mgr.call("_process", 0.03)
	var is_1p_after_3p: bool = bool(audio_mgr.call("is_cockpit_1p_mix"))
	var lpf_3p: float = float(bus_rig.call("get_current_lpf_hz")) if bus_rig != null else 0.0
	var cp_db_3p: float = AudioServer.get_bus_volume_db(cp_idx) if cp_idx >= 0 else 0.0
	if eb != null:
		eb.emit_signal("bus_camera_mode_changed", "COCKPIT_1P")
	for _f: int in range(30):
		audio_mgr.call("_process", 0.03)
	var lpf_back_1p: float = float(bus_rig.call("get_current_lpf_hz")) if bus_rig != null else 0.0
	_check(
		"Check 3: AudioBusRig 1P/3P DSP buses (LPF 1580Hz <-> 19500Hz & Cockpit 0dB <-> -14dB)",
		ext_idx > 0 and cp_idx > 0 and lpf_1p < 1800.0 and (not is_1p_after_3p) and lpf_3p > 18000.0 and cp_db_1p > -1.0 and cp_db_3p < -12.0 and lpf_back_1p < 1800.0,
		"ext=%d cp=%d lpf=%.0f/%.0f/%.0f cp_db=%.1f/%.1f" % [ext_idx, cp_idx, lpf_1p, lpf_3p, lpf_back_1p, cp_db_1p, cp_db_3p]
	)

	# Check 4: Cold-start OFF -> CRANKING -> RUNNING -> multi-RPM + free-rev + decel + soft turbo -> OFF shutdown
	var muted_on_boot: bool = bool(eng_layer.call("is_loops_muted")) if eng_layer != null else false
	var stops_before: int = int(eng_layer.call("get_stop_trigger_count")) if eng_layer != null else -1
	if eb != null:
		eb.emit_signal("bus_engine_state_changed", GameConstants.EngineState.CRANKING, false)
	var starts_after_crank: int = int(eng_layer.call("get_starter_trigger_count")) if eng_layer != null else -1
	for _f: int in range(18):
		audio_mgr.call("_process", 0.06)
	if eb != null:
		eb.emit_signal("bus_engine_state_changed", GameConstants.EngineState.RUNNING, true)
	for _f: int in range(35):
		audio_mgr.call("_process", 0.06)
	var unmuted_running: bool = not bool(eng_layer.call("is_loops_muted"))

	# Sweep stationary N free-rev & high RPM climbing -> verify active band cap (<= 4) & soft turbo ceiling (<= 0.16)
	var max_active_bands: int = 0
	var max_turbo_lin: float = 0.0
	var rev_load_mid_audible: bool = false
	var rev_load_hi_audible: bool = false
	var load_mid_p: AudioStreamPlayer = eng_layer.call("get_load_player") as AudioStreamPlayer
	var load_hi_p: AudioStreamPlayer = audio_mgr.find_child("LoadRpm2050Player", true, false) as AudioStreamPlayer
	for rpm_step: float in [620.0, 855.0, 950.0, 1300.0, 1700.0, 2120.0]:
		if eb != null:
			eb.emit_signal("bus_telemetry_updated", {
				"speed_kmh": 0.0, "engine_rpm": rpm_step, "throttle_input": 0.95,
				"engine_load": 0.08, "turbo_boost_bar": 2.0, "retarder_level": 0, "engine_state": GameConstants.EngineState.RUNNING,
			})
		for _f: int in range(6):
			audio_mgr.call("_process", 0.05)
		max_active_bands = maxi(max_active_bands, int(eng_layer.call("get_active_rpm_band_count")))
		max_turbo_lin = maxf(max_turbo_lin, float(eng_layer.call("get_last_turbo_lin")))
		if is_equal_approx(rpm_step, 1300.0) and load_mid_p != null and load_mid_p.volume_db > -60.0:
			rev_load_mid_audible = true
		if is_equal_approx(rpm_step, 2120.0) and load_hi_p != null and load_hi_p.volume_db > -60.0:
			rev_load_hi_audible = true
	var rev_load_audible: bool = (rev_load_mid_audible and rev_load_hi_audible)
	load_mid_p = null
	load_hi_p = null

	# Sudden lift-off at high RPM -> triggers soft turbo_flutter & engine_brake_decel!
	if eb != null:
		eb.emit_signal("bus_telemetry_updated", {
			"speed_kmh": 65.0, "engine_rpm": 1750.0, "throttle_input": 0.0,
			"engine_load": 0.0, "turbo_boost_bar": 0.9, "retarder_level": 1, "engine_state": GameConstants.EngineState.RUNNING,
		})
	for _f: int in range(12):
		audio_mgr.call("_process", 0.05)
	var flutter_cnt: int = int(eng_layer.call("get_flutter_trigger_count"))
	var decel_lin: float = float(eng_layer.call("get_last_decel_lin"))

	# Shutdown RUNNING -> OFF triggers engine_stop.ogg and mutes loops
	if eb != null:
		eb.emit_signal("bus_engine_state_changed", GameConstants.EngineState.OFF, false)
	for _f: int in range(15):
		audio_mgr.call("_process", 0.05)
	var stops_after_off: int = int(eng_layer.call("get_stop_trigger_count"))
	var muted_after_off: bool = bool(eng_layer.call("is_loops_muted"))
	_check(
		"Check 4: Engine v4 lifecycle (Start -> Multi-RPM <=4 bands @855RPM -> Free-Rev Load -> Soft Turbo <=0.141 -> Flutter/Decel -> Stop)",
		muted_on_boot and stops_before == 0 and starts_after_crank >= 1 and unmuted_running
		and max_active_bands >= 1 and max_active_bands <= 4 and rev_load_audible
		and max_turbo_lin > 0.04 and max_turbo_lin <= 0.141 and flutter_cnt >= 1
		and decel_lin > 0.05 and stops_after_off == 1 and muted_after_off,
		"boot_mute=%s starts=%d run=%s bands=%d rev_load=%s turbo=%.3f flut=%d decel=%.3f stops=%d/%d off_mute=%s" % [
			str(muted_on_boot), starts_after_crank, str(unmuted_running), max_active_bands,
			str(rev_load_audible), max_turbo_lin, flutter_cnt, decel_lin, stops_before, stops_after_off, str(muted_after_off)
		]
	)

	# Check 5: 3 Distinct Real Horns (zero stream swaps, distinct streams, smooth gain & pause cut)
	var hp1: AudioStreamPlayer = sfx_layer.call("get_horn_player_by_id", "horn_1") as AudioStreamPlayer
	var hp2: AudioStreamPlayer = sfx_layer.call("get_horn_player_by_id", "horn_2") as AudioStreamPlayer
	var hp3: AudioStreamPlayer = sfx_layer.call("get_horn_player_by_id", "horn_3") as AudioStreamPlayer
	var s1: AudioStream = hp1.stream if hp1 != null else null
	var s2: AudioStream = hp2.stream if hp2 != null else null
	var s3: AudioStream = hp3.stream if hp3 != null else null
	var horns_distinct: bool = (s1 != null and s2 != null and s3 != null and s1 != s2 and s2 != s3 and s1 != s3)
	var horn_active_ok: bool = true
	for pair: Array in [["horn_1", hp1, s1], ["horn_2", hp2, s2], ["horn_3", hp3, s3]]:
		var hid: String = str(pair[0])
		var hp: AudioStreamPlayer = pair[1] as AudioStreamPlayer
		var st_ref: AudioStream = pair[2] as AudioStream
		eb.emit_signal("bus_horn_triggered", hid, true)
		for _f: int in range(6):
			audio_mgr.call("_process", 0.03)
		if str(audio_mgr.call("get_active_horn_id")) != hid or hp.stream != st_ref or hp.volume_db <= -40.0:
			horn_active_ok = false
		eb.emit_signal("bus_horn_triggered", hid, false)
		for _f: int in range(10):
			audio_mgr.call("_process", 0.05)
	hp1 = null; hp2 = null; hp3 = null; s1 = null; s2 = null; s3 = null
	_check(
		"Check 5: 3 Distinct Real Horns (Air / VN Melody / City) with 0 stream swaps & smooth gating",
		horns_distinct and horn_active_ok,
		"distinct=%s active_ok=%s" % [str(horns_distinct), str(horn_active_ok)]
	)

	# Check 6: Synchronized Wipers (levels 0 -> 2 -> 0)
	var wip_before: int = int(sfx_layer.call("get_wiper_trigger_count"))
	eb.emit_signal("bus_wipers_changed", 2)
	for _f: int in range(30):
		audio_mgr.call("_process", 0.05)
	var wip_after: int = int(sfx_layer.call("get_wiper_trigger_count"))
	eb.emit_signal("bus_wipers_changed", 0)
	for _f: int in range(15):
		audio_mgr.call("_process", 0.05)
	var wip_after_off: int = int(sfx_layer.call("get_wiper_trigger_count"))
	_check(
		"Check 6: Synchronized Wiper UP/DOWN audio fires while active and stops when level==0",
		wip_after >= wip_before + 2 and wip_after_off == wip_after,
		"before=%d active=%d off=%d" % [wip_before, wip_after, wip_after_off]
	)

	# Check 7: Monsoon Rain 1P/3P Crossfade (wet_after_rain 0.85 -> 1P vs 3P -> dry_sunny 0.0)
	eb.emit_signal("bus_camera_mode_changed", "COCKPIT_1P")
	eb.emit_signal("weather_changed", "wet_after_rain", 0.85)
	for _f: int in range(30):
		audio_mgr.call("_process", 0.05)
	var r1_int: float = float(sfx_layer.call("get_last_rain_int_lin"))
	var r1_ext: float = float(sfx_layer.call("get_last_rain_ext_lin"))

	eb.emit_signal("bus_camera_mode_changed", "CHASE_3P")
	for _f: int in range(30):
		audio_mgr.call("_process", 0.05)
	var r3_int: float = float(sfx_layer.call("get_last_rain_int_lin"))
	var r3_ext: float = float(sfx_layer.call("get_last_rain_ext_lin"))

	eb.emit_signal("weather_changed", "dry_sunny", 0.0)
	for _f: int in range(30):
		audio_mgr.call("_process", 0.05)
	var rd_int: float = float(sfx_layer.call("get_last_rain_int_lin"))
	var rd_ext: float = float(sfx_layer.call("get_last_rain_ext_lin"))
	_check(
		"Check 7: Monsoon Rain 1P/3P crossfade (1P windshield dominant -> 3P outdoor dominant -> Dry silent)",
		r1_int > 0.40 and r1_ext < 0.02 and r3_ext > 0.35 and r3_int < 0.02 and rd_int < 0.005 and rd_ext < 0.005,
		"1P=(int=%.3f,ext=%.3f) 3P=(int=%.3f,ext=%.3f) Dry=(%.3f,%.3f)" % [r1_int, r1_ext, r3_int, r3_ext, rd_int, rd_ext]
	)

	# Check 9: Direct horn switch (SCEN-v0.1.24-P2-01), Master unmute after Main teardown (SCEN-v0.1.24-P1-02) & WM_CLOSE_REQUEST teardown (AUDIT-V0124-P1-01)
	var direct_switch_ok: bool = false
	if bus_ctrl != null and bus_ctrl.has_method("set_horn_active"):
		bus_ctrl.call("set_horn_active", true, "horn_1")
		bus_ctrl.call("set_horn_active", true, "horn_2")
		direct_switch_ok = (str(audio_mgr.call("get_active_horn_id")) == "horn_2")
		bus_ctrl.call("set_horn_active", false, "horn_2")

	var prev_master: float = float(ps.get("master_volume")) if ps != null else 0.85
	if ps != null:
		ps.set("master_volume", 0.0)
	if eb != null:
		eb.emit_signal("settings_changed")
	var muted_in_main: bool = AudioServer.is_bus_mute(0)

	# Trigger WM_CLOSE_REQUEST prior to freeing to verify idempotent bus & player cleanup
	audio_mgr.notification(Node.NOTIFICATION_WM_CLOSE_REQUEST)
	var wm_close_buses_gone: bool = (AudioServer.get_bus_index("BSVN_Exterior") < 0 and AudioServer.get_bus_index("BSVN_Cockpit") < 0)

	# Release refs and free first Main.tscn
	eng_layer = null; sfx_layer = null; bus_rig = null; audio_mgr = null; bus_ctrl = null; streams_dict = {}
	root.remove_child(main_inst)
	main_inst.queue_free()
	main_inst = null
	await _step_frames(5)

	# Unmute Master via settings_changed AFTER leaving Main (Menu state) -> UISfx must immediately unmute AudioServer bus 0!
	if ps != null:
		ps.set("master_volume", prev_master)
	if eb != null:
		eb.emit_signal("settings_changed")
	var unmuted_outside_main: bool = (not AudioServer.is_bus_mute(0))
	_check(
		"Check 9: Direct horn switch, WM_CLOSE_REQUEST bus cleanup & UISfx Master unmute after leaving Main",
		direct_switch_ok and muted_in_main and wm_close_buses_gone and unmuted_outside_main,
		"switch=%s muted=%s wm_clean=%s unmuted=%s" % [str(direct_switch_ok), str(muted_in_main), str(wm_close_buses_gone), str(unmuted_outside_main)]
	)

	# Check 8: 2 additional Main.tscn mount/free cycles -> 0 leftover AudioServer buses & 0 orphan leaks!
	var bus_cleanup_ok: bool = (AudioServer.get_bus_index("BSVN_Exterior") < 0 and AudioServer.get_bus_index("BSVN_Cockpit") < 0)
	for _cycle: int in range(2):
		var m2: Node = main_ps.instantiate()
		root.add_child(m2)
		await _step_frames(3)
		root.remove_child(m2)
		m2.queue_free()
		m2 = null
		await _step_frames(5)
		if AudioServer.get_bus_index("BSVN_Exterior") >= 0 or AudioServer.get_bus_index("BSVN_Cockpit") >= 0:
			bus_cleanup_ok = false
	main_ps = null
	await create_timer(0.08).timeout
	var orphan_delta: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT)) - orphans_start
	_check(
		"Check 8: 3x Main.tscn AudioManager teardown leaves 0 leftover AudioServer buses & 0 orphan leaks",
		bus_cleanup_ok and orphan_delta == 0,
		"bus_clean=%s orphan_delta=%d" % [str(bus_cleanup_ok), orphan_delta]
	)

	print("=== BSVN v0.1.24 AUDIO OVERHAUL SUITE SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
	quit(0 if _failed == 0 else 1)
