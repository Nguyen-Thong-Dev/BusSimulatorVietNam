extends RefCounted

# Pillar 2 (qa-gameplay-tester) Helper Probes: 4-Aspect Mobile Safe-Area UX Matrix & 2-Layer Audio/DSP.
# Owned by tools/qa/qa_mobile_perf_ui_audio.gd (excluded 0 bytes from APK/IPA via tools/*).

const _GC := preload("res://core/GameConstants.gd")
const _MSA := preload("res://core/MobileSafeArea.gd")

const UI_PROFILES: Array[Dictionary] = [
	{"id": "iphone_195_9", "w": 1560, "h": 720},
	{"id": "android_20_9", "w": 1600, "h": 720},
	{"id": "flat_16_9", "w": 1280, "h": 720},
	{"id": "ipad_4_3", "w": 1024, "h": 768},
]
const UI_CRITICAL_KEYS: PackedStringArray = [
	"pause", "eye_clean", "clock", "speed_sign", "odometer", "cluster_pill", "minimap", "banner",
	"lights", "flash_beam", "hazard", "horn", "horn_toggle",
	"camera", "parking", "wiper", "cruise_btn", "door_front", "more_drawer",
	"steer_box", "turn_l", "turn_r", "gas", "brake", "am_toggle", "auto_D", "auto_R",
]
const UI_CAPTURE_MAP: Dictionary = {
	"iphone_195_9|vi|1.30|left": "ui_195_9_vi_s130.png",
	"android_20_9|en|1.00|left": "ui_20_9_en_s100.png",
	"flat_16_9|vi|1.00|left": "ui_16_9_vi_s100.png",
	"ipad_4_3|vi|1.30|left": "ui_4_3_ipad_vi_s130.png",
}

static func _lin_to_dbfs(lin: float) -> float:
	return (20.0 * log(lin) / log(10.0)) if lin > 1e-6 else -120.0

static func _project_mesh_center(mi: MeshInstance3D, cam: Camera3D) -> Vector2:
	if mi == null or mi.mesh == null or cam == null:
		return Vector2(-9999.0, -9999.0)
	var wp: Vector3 = mi.global_transform * mi.mesh.get_aabb().get_center()
	return cam.unproject_position(wp) if not cam.is_position_behind(wp) else Vector2(-9999.0, -9999.0)

static func _count_rect_overlaps(rects: Array[Rect2], shrink_px: float) -> int:
	var ov: int = 0
	for i: int in range(rects.size()):
		var a: Rect2 = rects[i].grow(-shrink_px)
		if a.size.x <= 0.0 or a.size.y <= 0.0: continue
		for j: int in range(i + 1, rects.size()):
			var b: Rect2 = rects[j].grow(-shrink_px)
			if b.size.x > 0.0 and b.size.y > 0.0 and a.intersects(b): ov += 1
	return ov

static func _apply_viewport_profile(tree: SceneTree, is_headless: bool, sz: Vector2i) -> void:
	if not is_headless:
		DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_WINDOWED)
		DisplayServer.window_set_size(sz)
	tree.root.content_scale_size = sz
	tree.root.size = sz

static func _wait_wall_sec(tree: SceneTree, sec: float, host: Object = null, keep_unpaused: bool = false) -> void:
	var t0: int = Time.get_ticks_msec()
	var target_ms: int = int(round(maxf(sec, 0.0) * 1000.0))
	while Time.get_ticks_msec() - t0 < target_ms:
		if keep_unpaused and host != null: host.call("_ensure_unpaused")
		await tree.process_frame

# --- MODE: ui_matrix (4 Mobile Profiles x VI/EN x hud_scale 1.00/1.30 x L/R + FullMap) ---
func run_ui_matrix(tree: SceneTree, host: Object, cfg: Dictionary) -> Dictionary:
	var is_headless: bool = bool(cfg.get("is_headless", true))
	var out_dir: String = str(cfg.get("out_dir", ""))
	var ps: Node = tree.root.get_node_or_null("ProfileState")
	var eb: Node = tree.root.get_node_or_null("EventBus")
	var loc: Node = tree.root.get_node_or_null("Localization")
	var orig_scale_sz: Vector2i = tree.root.content_scale_size
	var rep: Dictionary = {
		"cells_tested": 0, "hud_overlaps": [], "safe_area_violations": [],
		"audit_p2_02_failures": [], "scen_brake_retarder_failures": [],
		"fullmap_06x_overlaps": -1, "fullmap_18x_overlaps": -1, "captures": {},
	}
	var main_inst: Node = await host.call("_boot_main_scene", str(cfg.get("route_id", "rt01_saigon_dalat")), str(cfg.get("spawn_zone", "deo_baoloc_foot")), _GC.TimePreset.DAY)
	if main_inst == null:
		host.call("_check", "UI Matrix: Boot Main.tscn", false, "Main.tscn failed to instantiate")
		return rep

	var hud: Control = main_inst.call("get_driving_hud") as Control
	var bus_ctrl: Node = main_inst.call("get_bus_controller") as Node
	var cam_rig: Node = bus_ctrl.call("get_camera_rig") as Node if bus_ctrl != null else null
	var full_map: Control = main_inst.call("get_full_route_map") as Control
	var bus_vis: Node3D = bus_ctrl.call("get_bus_visual") as Node3D if bus_ctrl != null else null
	var btn_retarder: MeshInstance3D = bus_vis.find_child("Btn_Retarder", true, false) as MeshInstance3D if bus_vis != null else null
	if ps != null:
		for hid: String in _GC.ONBOARDING_HINT_IDS: ps.call("mark_onboarding_hint_done", hid, false)
		ps.set("hud_clean_mode", false); ps.set("hide_aux_hud_in_cockpit", false)
		ps.set("right_pip_mirror_enabled", false); ps.set("mirrors_enabled", true); ps.set("steering_mode", _GC.SteeringMode.WHEEL)
	if hud != null:
		var ob: Control = hud.call("get_onboarding_hints") as Control
		if ob != null and bool(ob.call("is_hint_visible")): ob.call("dismiss_active_hint")
		ob = null
	if cam_rig != null:
		cam_rig.call("set_camera_mode", _GC.CameraMode.COCKPIT_1P); cam_rig.call("recenter_look"); cam_rig.call("sync_immediate")

	for prof: Dictionary in UI_PROFILES:
		var pid: String = str(prof["id"])
		var target_sz: Vector2i = Vector2i(int(prof["w"]), int(prof["h"]))
		_MSA.set_qa_override_preset(pid)
		_apply_viewport_profile(tree, is_headless, target_sz)
		for _rf: int in range(3):
			host.call("_ensure_unpaused"); await tree.process_frame
		if cam_rig != null: cam_rig.call("recenter_look"); cam_rig.call("sync_immediate")
		var cam: Camera3D = cam_rig.call("get_active_camera") as Camera3D if cam_rig != null else null
		var vp: Vector2 = hud.get_viewport_rect().size if hud != null else Vector2(target_sz)
		var sm: Vector4 = _MSA.get_margins(vp, 0.12, 0.10)
		var ret_pt: Vector2 = _project_mesh_center(btn_retarder, cam)
		for lang: String in ["vi", "en"]:
			if loc != null: loc.call("set_language", lang, false)
			if ps != null: ps.set("language", lang)
			for hs: float in [1.00, 1.30]:
				for side: String in ["left", "right"]:
					if ps != null: ps.set("hud_scale", hs); ps.set("steer_position", side)
					if eb != null: eb.emit_signal("settings_changed")
					host.call("_ensure_unpaused"); await tree.process_frame; await tree.process_frame
					var cell_id: String = "%s|%s|%.2f|%s" % [pid, lang, hs, side]
					rep["cells_tested"] = int(rep["cells_tested"]) + 1
					var rects: Dictionary = hud.call("get_hud_layout_rects") as Dictionary if hud != null else {}
					_audit_hud_cell(cell_id, side, vp, sm, rects, ret_pt, rep)
					if (not is_headless) and (not out_dir.is_empty()) and UI_CAPTURE_MAP.has(cell_id):
						var fn: String = str(UI_CAPTURE_MAP[cell_id])
						(rep["captures"] as Dictionary)[fn] = await host.call("_capture_png", out_dir.path_join(fn))

	# Full-Screen Route Map (UI-FULLMAP-LABELS-P2) at zoom 0.6x & 1.8x
	_MSA.set_qa_override_preset("flat_16_9"); _apply_viewport_profile(tree, is_headless, Vector2i(1280, 720))
	if loc != null: loc.call("set_language", "vi", false)
	if ps != null: ps.set("hud_scale", 1.00); ps.set("steer_position", "left")
	if eb != null: eb.emit_signal("settings_changed")
	await tree.process_frame; await tree.process_frame

	var fm_poi_cnt: int = 0
	if full_map != null:
		main_inst.call("open_full_route_map", false)
		for _mf: int in range(4): await tree.process_frame
		fm_poi_cnt = int(full_map.call("get_poi_count"))
		for zspec: Array in [[0.6, "fullmap_06x_overlaps", "ui_fullmap_06x.png"], [1.8, "fullmap_18x_overlaps", "ui_fullmap_18x.png"]]:
			full_map.call("set_zoom", float(zspec[0]))
			for _zf: int in range(4): await tree.process_frame
			var lrects: Array[Rect2] = full_map.call("get_last_drawn_poi_label_rects") as Array[Rect2]
			rep[str(zspec[1])] = _count_rect_overlaps(lrects, 0.5)
			if (not is_headless) and (not out_dir.is_empty()):
				var fn_m: String = str(zspec[2])
				(rep["captures"] as Dictionary)[fn_m] = await host.call("_capture_png", out_dir.path_join(fn_m))
		full_map.call("close_map", false)
		await tree.process_frame; await tree.process_frame

	_MSA.clear_qa_override()
	_apply_viewport_profile(tree, is_headless, orig_scale_sz if orig_scale_sz.x > 0 else Vector2i(1280, 720))
	hud = null; bus_ctrl = null; cam_rig = null; full_map = null; bus_vis = null; btn_retarder = null
	await host.call("_free_scene", main_inst); main_inst = null

	var ov_cnt: int = (rep["hud_overlaps"] as Array).size()
	var sa_cnt: int = (rep["safe_area_violations"] as Array).size()
	var p202_cnt: int = (rep["audit_p2_02_failures"] as Array).size()
	var ret_cnt: int = (rep["scen_brake_retarder_failures"] as Array).size()
	var fm06: int = int(rep["fullmap_06x_overlaps"]); var fm18: int = int(rep["fullmap_18x_overlaps"])
	var cap_ok: bool = not (rep["captures"] as Dictionary).values().any(func(v: Variant) -> bool: return not bool(v))
	host.call("_check", "UI Matrix: 4-Aspect x VI/EN x hud_scale 1.00/1.30 x L/R (32 cells) 0 HUD critical overlaps", int(rep["cells_tested"]) == 32 and ov_cnt == 0, "cells=%d ov=%s" % [int(rep["cells_tested"]), str((rep["hud_overlaps"] as Array).slice(0, 6))])
	host.call("_check", "UI Matrix: 0 MobileSafeArea notch/home-bar violations across 4 profiles", sa_cnt == 0, "viol=%s" % str((rep["safe_area_violations"] as Array).slice(0, 6)))
	host.call("_check", "UI Matrix: AUDIT-V0125-P2-02 (>=8px action stack clearance) & SCEN-v0.1.25-P2-01 (rect_brake clear of Btn_Retarder)", p202_cnt == 0 and ret_cnt == 0, "p202=%s ret=%s" % [str((rep["audit_p2_02_failures"] as Array).slice(0, 4)), str((rep["scen_brake_retarder_failures"] as Array).slice(0, 4))])
	host.call("_check", "UI Matrix: UI-FULLMAP-LABELS-P2 (0 POI label overlaps at zoom 0.6x & 1.8x) & PNG captures", fm_poi_cnt >= 5 and fm06 == 0 and fm18 == 0 and cap_ok, "pois=%d ov06=%d ov18=%d caps=%s" % [fm_poi_cnt, fm06, fm18, str(rep["captures"])])
	return rep

func _audit_hud_cell(cell_id: String, side: String, vp: Vector2, sm: Vector4, rects: Dictionary, ret_pt: Vector2, rep: Dictionary) -> void:
	var a_keys: Array[String] = []; var a_rects: Array[Rect2] = []
	for k: String in UI_CRITICAL_KEYS:
		var rv: Variant = rects.get(k, Rect2())
		if rv is Rect2 and (rv as Rect2).size.x > 1.0 and (rv as Rect2).size.y > 1.0:
			var r: Rect2 = rv as Rect2
			a_keys.append(k); a_rects.append(r)
			if r.position.x < sm.x - 0.5 or r.position.y < sm.y - 0.5 or r.end.x > vp.x - sm.z + 0.5 or r.end.y > vp.y - sm.w + 0.5:
				(rep["safe_area_violations"] as Array).append("%s:%s(%s)" % [cell_id, k, str(r)])
	for i: int in range(a_rects.size()):
		var a: Rect2 = a_rects[i].grow(-1.0)
		for j: int in range(i + 1, a_rects.size()):
			var b: Rect2 = a_rects[j].grow(-1.0)
			if a.size.x > 0.0 and a.size.y > 0.0 and b.size.x > 0.0 and b.size.y > 0.0 and a.intersects(b):
				(rep["hud_overlaps"] as Array).append("%s:%s<>%s" % [cell_id, a_keys[i], a_keys[j]])
	var r_horn: Rect2 = rects.get("horn", Rect2()) as Rect2; var r_more: Rect2 = rects.get("more_drawer", Rect2()) as Rect2
	var r_tl: Rect2 = rects.get("turn_l", Rect2()) as Rect2; var r_ad: Rect2 = rects.get("auto_D", Rect2()) as Rect2
	var lc: float = (r_tl.position.y if side == "left" else r_ad.position.y) - r_horn.end.y
	var rc: float = (r_ad.position.y if side == "left" else r_tl.position.y) - r_more.end.y
	if lc < 7.9 or rc < 7.9:
		(rep["audit_p2_02_failures"] as Array).append("%s(L=%.1f,R=%.1f)" % [cell_id, lc, rc])
	var r_brake: Rect2 = rects.get("brake", Rect2()) as Rect2
	if ret_pt.x > 0.0 and ret_pt.y > 0.0 and r_brake.size.x > 1.0:
		var brk_hit: Rect2 = r_brake.grow_individual(3.0 if side == "left" else 8.0, 2.0, 8.0 if side == "left" else 3.0, 8.0)
		if r_brake.has_point(ret_pt) or brk_hit.has_point(ret_pt):
			(rep["scen_brake_retarder_failures"] as Array).append("%s(brake=%s ret_pt=(%.1f,%.1f))" % [cell_id, str(r_brake), ret_pt.x, ret_pt.y])

# --- MODE: audio_dsp (WASAPI Live PCM Capture vs Dummy Bus-State Fallback) ---
func _attach_capture_last() -> AudioEffectCapture:
	var m_idx: int = AudioServer.get_bus_index("Master")
	if m_idx < 0: return null
	var cap := AudioEffectCapture.new()
	cap.buffer_length = 2.5
	AudioServer.add_bus_effect(m_idx, cap)
	return cap

func _detach_capture(cap: AudioEffectCapture) -> void:
	if cap == null: return
	var m_idx: int = AudioServer.get_bus_index("Master")
	if m_idx < 0: return
	for i: int in range(AudioServer.get_bus_effect_count(m_idx) - 1, -1, -1):
		if AudioServer.get_bus_effect(m_idx, i) == cap: AudioServer.remove_bus_effect(m_idx, i)

func _ensure_capture_last(cap: AudioEffectCapture) -> AudioEffectCapture:
	if cap == null: return _attach_capture_last()
	var m_idx: int = AudioServer.get_bus_index("Master")
	var cnt: int = AudioServer.get_bus_effect_count(m_idx) if m_idx >= 0 else 0
	if cnt >= 1 and AudioServer.get_bus_effect(m_idx, cnt - 1) == cap: return cap
	_detach_capture(cap)
	return _attach_capture_last()

func _sample_pcm_window(tree: SceneTree, cap: AudioEffectCapture, dur_sec: float, acc: Dictionary, host: Object = null, keep_unpaused: bool = false) -> Dictionary:
	var out: Dictionary = {"frames": 0, "peak_lin": 0.0, "peak_db": -120.0, "rms_db": -120.0, "hf_ratio": 0.0, "clips": 0}
	if cap == null: return out
	cap.clear_buffer()
	var sum_sq: float = 0.0; var sum_diff: float = 0.0; var diff_cnt: int = 0; var peak: float = 0.0
	var clips: int = 0; var total_f: int = 0; var has_prev: bool = false; var prev_m: float = 0.0
	var t0: int = Time.get_ticks_msec(); var target_ms: int = int(round(maxf(dur_sec, 0.05) * 1000.0))
	while Time.get_ticks_msec() - t0 < target_ms:
		if keep_unpaused and host != null: host.call("_ensure_unpaused")
		await tree.process_frame
		var avail: int = cap.get_frames_available()
		if avail <= 0: continue
		for f: Vector2 in cap.get_buffer(avail):
			var al: float = absf(f.x); var ar: float = absf(f.y)
			peak = maxf(peak, maxf(al, ar))
			if al >= 0.999 or ar >= 0.999: clips += 1
			var m: float = 0.5 * (f.x + f.y)
			sum_sq += m * m
			if has_prev: sum_diff += absf(m - prev_m); diff_cnt += 1
			prev_m = m; has_prev = true; total_f += 1
	var rms: float = sqrt(sum_sq / float(maxi(total_f, 1)))
	out["frames"] = total_f; out["peak_lin"] = peak; out["peak_db"] = _lin_to_dbfs(peak); out["rms_db"] = _lin_to_dbfs(rms)
	out["hf_ratio"] = ((sum_diff / float(maxi(diff_cnt, 1))) / maxf(rms, 1e-6)) if (total_f > 16 and rms > 1e-5) else 0.0
	out["clips"] = clips
	acc["peak_lin"] = maxf(float(acc["peak_lin"]), peak)
	acc["clip_samples"] = int(acc["clip_samples"]) + clips
	acc["total_frames"] = int(acc["total_frames"]) + total_f
	return out

func _emit_rpm(eb: Node, rpm: float, thr: float, spd: float) -> void:
	if eb != null:
		eb.emit_signal("bus_telemetry_updated", {"speed_kmh": spd, "engine_rpm": rpm, "throttle_input": thr, "engine_load": thr * 0.72, "turbo_boost_bar": thr * 1.4, "retarder_level": 0, "engine_state": _GC.EngineState.RUNNING})

func _step_am(tree: SceneTree, am: Node, host: Object, live_pcm: bool, sec: float, dummy_steps: int, dummy_dt: float, keep_unpaused: bool = true) -> void:
	if live_pcm:
		await _wait_wall_sec(tree, sec, host, keep_unpaused)
	else:
		for _i: int in range(dummy_steps): am.call("_process", dummy_dt)

func run_audio_dsp(tree: SceneTree, host: Object, _cfg: Dictionary) -> Dictionary:
	var audio_drv: String = AudioServer.get_driver_name(); var disp_drv: String = DisplayServer.get_name()
	var live_pcm: bool = (audio_drv.to_lower() != "dummy") and (disp_drv.to_lower() != "headless")
	print("  [INFO] Audio DSP driver='%s' display='%s' mode=%s" % [audio_drv, disp_drv, "LIVE_PCM" if live_pcm else "DUMMY_BUS_STATE"])
	var ps: Node = tree.root.get_node_or_null("ProfileState"); var eb: Node = tree.root.get_node_or_null("EventBus"); var bgm: Node = tree.root.get_node_or_null("MenuBgm")
	if ps != null: ps.set("master_volume", 0.85); ps.set("engine_volume", 0.85); ps.set("sfx_volume", 0.85); ps.set("music_volume", 0.55)
	if eb != null: eb.emit_signal("settings_changed")
	var acc: Dictionary = {"peak_lin": 0.0, "clip_samples": 0, "total_frames": 0}
	var rep: Dictionary = {"driver": audio_drv, "display": disp_drv, "live_pcm": live_pcm}
	var cap: AudioEffectCapture = _attach_capture_last() if live_pcm else null

	# 1. MenuBgm active audio + clean fade-out on leave_menu
	var menu_ps: PackedScene = load("res://scenes/MainMenu.tscn") as PackedScene
	var menu_inst: Node = menu_ps.instantiate() if menu_ps != null else null
	var bgm_tracks: int = int(bgm.call("get_loaded_track_count")) if bgm != null else 0
	var bgm_in_menu: bool = false; var bgm_rms_db: float = -120.0; var bgm_fade_peak_db: float = -120.0; var bgm_faded: bool = false
	if menu_inst != null:
		tree.root.add_child(menu_inst); tree.current_scene = menu_inst
		for _mf: int in range(4): await tree.process_frame
		bgm_in_menu = bgm != null and bool(bgm.call("is_in_menu"))
		if bgm != null and bool(bgm.get("_app_paused")): bgm.call("_set_app_paused", false)
		if live_pcm:
			await _wait_wall_sec(tree, 0.50)
			bgm_rms_db = float((await _sample_pcm_window(tree, cap, 0.40, acc))["rms_db"])
		elif bgm != null:
			bgm.call("step_simulation", 0.40); bgm.call("step_simulation", 0.40)
			bgm_rms_db = -18.0 if float(bgm.call("get_fade_gain")) >= 0.95 else -120.0
		await host.call("_free_scene", menu_inst); menu_inst = null
		if live_pcm:
			if bgm != null and bool(bgm.get("_app_paused")): bgm.call("_set_app_paused", false)
			await _wait_wall_sec(tree, 1.05)
			bgm_fade_peak_db = float((await _sample_pcm_window(tree, cap, 0.25, acc))["peak_db"])
			bgm_faded = bgm != null and (not bool(bgm.call("is_in_menu"))) and (not bool(bgm.call("is_fading_out"))) and bgm_fade_peak_db < -50.0
		elif bgm != null:
			for _si: int in range(8): bgm.call("step_simulation", 0.15)
			bgm_faded = (not bool(bgm.call("is_in_menu"))) and float(bgm.call("get_fade_gain")) <= 0.01
	menu_ps = null
	if bgm != null: bgm.call("stop_immediate")
	rep["menu_bgm"] = {"tracks": bgm_tracks, "in_menu": bgm_in_menu, "rms_db": bgm_rms_db, "fade_peak_db": bgm_fade_peak_db, "faded_clean": bgm_faded}
	host.call("_check", "Audio DSP: MenuBgm 3 tracks active in MainMenu & clean fade-out on leave_menu", bgm_tracks == 3 and bgm_in_menu and bgm_rms_db > -55.0 and bgm_faded, "tracks=%d in=%s rms=%.1fdB fade_pk=%.1fdB clean=%s" % [bgm_tracks, str(bgm_in_menu), bgm_rms_db, bgm_fade_peak_db, str(bgm_faded)])

	# 2. Main.tscn (AudioManager 32 streams, Limiter, RPM sweep, 3 horns, rain, 1P/3P DSP, Pause)
	var main_inst: Node = await host.call("_boot_main_scene", "rt00_test_corridor", "yard", _GC.TimePreset.DAY)
	if main_inst == null:
		_detach_capture(cap); cap = null
		host.call("_check", "Audio DSP: Boot Main.tscn", false, "Main.tscn failed")
		return rep
	if live_pcm: cap = _ensure_capture_last(cap)

	var am: Node = main_inst.get_node_or_null("WorldContainer/AudioManager")
	var bus_ctrl: Node = main_inst.call("get_bus_controller") as Node
	var phys: Node3D = bus_ctrl.call("get_physics") as Node3D if bus_ctrl != null else null
	var eng_l: RefCounted = am.call("get_engine_layer") as RefCounted if am != null else null
	var sfx_l: RefCounted = am.call("get_sfx_layer") as RefCounted if am != null else null
	var bus_rig: RefCounted = am.call("get_bus_rig") as RefCounted if am != null else null
	var streams_cnt: int = int(am.call("get_loaded_stream_count")) if am != null else 0
	var lim_ok: bool = false
	var m_idx: int = AudioServer.get_bus_index("Master")
	for ei: int in range(AudioServer.get_bus_effect_count(m_idx)):
		var fx: AudioEffect = AudioServer.get_bus_effect(m_idx, ei)
		if fx is AudioEffectLimiter and is_equal_approx((fx as AudioEffectLimiter).ceiling_db, -1.0): lim_ok = true
	if phys != null: phys.set_physics_process(false)
	if bus_ctrl != null: bus_ctrl.call("set_engine_running", true)
	if eb != null: eb.emit_signal("bus_engine_state_changed", _GC.EngineState.RUNNING, true)

	var rpm_rms: Dictionary = {}; var rpm_ok: bool = true
	for rspec: Array in [[600.0, 0.05], [1400.0, 0.55], [2200.0, 0.90]]:
		_emit_rpm(eb, float(rspec[0]), float(rspec[1]), 40.0)
		await _step_am(tree, am, host, live_pcm, 0.28, 10, 0.05)
		if live_pcm:
			var rdb: float = float((await _sample_pcm_window(tree, cap, 0.28, acc, host, true))["rms_db"])
			rpm_rms[str(int(rspec[0]))] = snappedf(rdb, 0.1)
			if rdb <= -55.0: rpm_ok = false
		else:
			var bands: int = int(eng_l.call("get_active_rpm_band_count"))
			rpm_rms[str(int(rspec[0]))] = bands
			if bands < 1 or bands > 4 or bool(eng_l.call("is_loops_muted")): rpm_ok = false

	var horns_ok: bool = true; var horn_rms: Dictionary = {}
	for hid: String in ["horn_1", "horn_2", "horn_3"]:
		if eb != null: eb.emit_signal("bus_horn_triggered", hid, true)
		await _step_am(tree, am, host, live_pcm, 0.12, 8, 0.04)
		if live_pcm:
			var hdb: float = float((await _sample_pcm_window(tree, cap, 0.22, acc, host, true))["rms_db"])
			horn_rms[hid] = snappedf(hdb, 0.1)
			if str(am.call("get_active_horn_id")) != hid or hdb <= -55.0: horns_ok = false
		else:
			var hp: AudioStreamPlayer = sfx_l.call("get_horn_player_by_id", hid) as AudioStreamPlayer
			horn_rms[hid] = hp.volume_db if hp != null else -80.0
			if str(am.call("get_active_horn_id")) != hid or hp == null or hp.stream == null or hp.volume_db <= -40.0: horns_ok = false
		if eb != null: eb.emit_signal("bus_horn_triggered", hid, false)
		await _step_am(tree, am, host, live_pcm, 0.12, 8, 0.05)

	if eb != null: eb.emit_signal("bus_camera_mode_changed", "COCKPIT_1P"); eb.emit_signal("weather_changed", "monsoon_rain", 0.90)
	await _step_am(tree, am, host, live_pcm, 0.50, 25, 0.05)
	rep["rain_rms_db"] = float((await _sample_pcm_window(tree, cap, 0.25, acc, host, true))["rms_db"]) if live_pcm else float(sfx_l.call("get_last_rain_int_lin"))
	var rain_ok: bool = float(am.call("get_rain_intensity")) >= 0.85 and float(sfx_l.call("get_last_rain_int_lin")) > 0.30
	if eb != null: eb.emit_signal("weather_changed", "dry_sunny", 0.0)
	await _step_am(tree, am, host, live_pcm, 0.30, 20, 0.05)

	# 1P Cockpit vs 3P Exterior DSP Bus + High-Frequency Ratio
	_emit_rpm(eb, 1800.0, 0.82, 55.0)
	var cp_idx: int = AudioServer.get_bus_index("BSVN_Cockpit")
	if eb != null: eb.emit_signal("bus_camera_mode_changed", "COCKPIT_1P")
	await _step_am(tree, am, host, live_pcm, 0.38, 30, 0.03)
	var lpf_1p: float = float(bus_rig.call("get_current_lpf_hz"))
	var cp_db_1p: float = AudioServer.get_bus_volume_db(cp_idx) if cp_idx >= 0 else -99.0
	var hf_1p: float = float((await _sample_pcm_window(tree, cap, 0.42, acc, host, true))["hf_ratio"]) if live_pcm else 0.0

	if eb != null: eb.emit_signal("bus_camera_mode_changed", "CHASE_3P")
	await _step_am(tree, am, host, live_pcm, 0.40, 30, 0.03)
	var lpf_3p: float = float(bus_rig.call("get_current_lpf_hz"))
	var cp_db_3p: float = AudioServer.get_bus_volume_db(cp_idx) if cp_idx >= 0 else 0.0
	var hf_3p: float = float((await _sample_pcm_window(tree, cap, 0.42, acc, host, true))["hf_ratio"]) if live_pcm else 0.0
	var dsp_ok: bool = lpf_1p <= 1650.0 and lpf_3p >= 19000.0 and cp_db_1p >= -0.5 and cp_db_3p <= -13.0 and ((not live_pcm) or (hf_1p > 0.0 and hf_1p < hf_3p))

	# Pause Silence & Resume
	_emit_rpm(eb, 1400.0, 0.50, 30.0)
	if not live_pcm and eb != null: eb.emit_signal("bus_horn_triggered", "horn_1", true); am.call("_process", 0.05)
	tree.paused = true
	var pause_peak_db: float = -120.0; var resume_rms_db: float = -120.0; var pause_ok: bool = false
	if live_pcm:
		await _wait_wall_sec(tree, 0.35, host, false)
		pause_peak_db = float((await _sample_pcm_window(tree, cap, 0.25, acc, host, false))["peak_db"])
		tree.paused = false
		await _wait_wall_sec(tree, 0.25, host, true)
		resume_rms_db = float((await _sample_pcm_window(tree, cap, 0.25, acc, host, true))["rms_db"])
		pause_ok = pause_peak_db < -55.0 and resume_rms_db > -55.0
	else:
		am.call("_process", 0.05)
		var p_st: bool = bool(am.get("_was_paused")) and (not bool(sfx_l.call("is_horn_active")))
		tree.paused = false; am.call("_process", 0.05)
		pause_ok = p_st and (not bool(am.get("_was_paused"))) and (not bool(eng_l.call("is_loops_muted")))

	if phys != null: phys.set_physics_process(true)
	eng_l = null; sfx_l = null; bus_rig = null; am = null; bus_ctrl = null; phys = null
	await host.call("_free_scene", main_inst); main_inst = null
	_detach_capture(cap); cap = null

	var buses_cleaned: bool = AudioServer.get_bus_index("BSVN_Exterior") < 0 and AudioServer.get_bus_index("BSVN_Cockpit") < 0
	var global_peak_db: float = _lin_to_dbfs(float(acc["peak_lin"]))
	var clips_tot: int = int(acc["clip_samples"])
	var peak_ok: bool = (not live_pcm) or (int(acc["total_frames"]) > 1000 and global_peak_db <= _GC.QA_AUDIO_PEAK_MAX_DB and clips_tot == 0)
	rep.merge({
		"streams_loaded": streams_cnt, "limiter_ok": lim_ok, "rpm_sweep": rpm_rms, "horn_rms": horn_rms,
		"lpf_1p_hz": lpf_1p, "lpf_3p_hz": lpf_3p, "cockpit_db_1p": cp_db_1p, "cockpit_db_3p": cp_db_3p,
		"hf_ratio_1p": hf_1p, "hf_ratio_3p": hf_3p, "pause_peak_db": pause_peak_db, "resume_rms_db": resume_rms_db,
		"global_peak_db": global_peak_db, "clip_samples": clips_tot, "captured_frames": int(acc["total_frames"]), "buses_cleaned": buses_cleaned,
	}, true)
	host.call("_check", "Audio DSP: 32/32 streams, Master -1.0dB Limiter, RPM 600->2200, 3 VN Horns & Monsoon Rain", streams_cnt == 32 and lim_ok and rpm_ok and horns_ok and rain_ok, "st=%d lim=%s rpm=%s(%s) horns=%s(%s) rain=%s" % [streams_cnt, str(lim_ok), str(rpm_ok), str(rpm_rms), str(horns_ok), str(horn_rms), str(rain_ok)])
	host.call("_check", "Audio DSP: 1P Cockpit vs 3P Exterior bus DSP (LPF 1580Hz/19.5kHz, Cockpit 0/-14dB, 1P HF < 3P HF)", dsp_ok, "lpf=%.0f/%.0f cp=%.1f/%.1fdB hf=%.4f/%.4f" % [lpf_1p, lpf_3p, cp_db_1p, cp_db_3p, hf_1p, hf_3p])
	host.call("_check", "Audio DSP: Pause silence (<-55dB) + clean resume, global peak <=%.1fdBFS (0 clips) & 0 leftover buses" % _GC.QA_AUDIO_PEAK_MAX_DB, pause_ok and peak_ok and buses_cleaned, "pause=%s(pk=%.1f,res=%.1f) peak=%.2fdB clips=%d frames=%d bus_clean=%s" % [str(pause_ok), pause_peak_db, resume_rms_db, global_peak_db, clips_tot, int(acc["total_frames"]), str(buses_cleaned)])
	return rep
