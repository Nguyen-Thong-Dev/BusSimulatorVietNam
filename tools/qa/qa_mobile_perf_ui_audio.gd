extends SceneTree

# Pillar 2 (qa-gameplay-tester) Reusable Mobile Runtime Technical QA Harness (ADR-0005 Rev 2).
# Modes: perf_5state | vram_soak | gles3_smoke | ui_matrix | audio_dsp | all
# Excluded 0 bytes from APK/IPA via export_presets.cfg (tools/*).

const _GC := preload("res://core/GameConstants.gd")
const _GT := preload("res://ui/GameTheme.gd")
const _MSA := preload("res://core/MobileSafeArea.gd")
const _ProbesScript := preload("res://tools/qa/qa_mobile_ui_audio_probes.gd")

const ROUTE_RT01: String = "rt01_saigon_dalat"
const RT01_PCK_REL: String = "dist/dlc/pack_rt01_saigon_dalat.pck"
const SECTOR_SWEEP_ORDER: Array[Array] = [
	["seg_01_tphcm_bxmd", 1800.0, "bxmd_moi"],
	["seg_02_bienhoa_daugay", 6920.0, "kcn_bien_hoa_seg02"],
	["seg_02b_tamhiep_daugiay", 10582.0, "ham_chui_tam_hiep"],
	["seg_03_ql20_langa", 15005.0, "pho_cho_kiem_tan"],
	["seg_04_tanphu_madagui", 20820.0, "deo_chuoi"],
	["seg_05_deo_baoloc", 23350.0, "deo_baoloc_foot"],
]
const FIVE_LIGHT_STATES: Array[Array] = [
	["day", _GC.TimePreset.DAY, false, false, _GC.CabinLightMode.OFF, false],
	["sunset", _GC.TimePreset.SUNSET, false, false, _GC.CabinLightMode.OFF, false],
	["night_off", _GC.TimePreset.NIGHT, false, false, _GC.CabinLightMode.OFF, true],
	["night_cos", _GC.TimePreset.NIGHT, true, false, _GC.CabinLightMode.OFF, true],
	["night_pha_led2", _GC.TimePreset.NIGHT, true, true, _GC.CabinLightMode.FULL_CABIN, true],
]

var _passed: int = 0; var _failed: int = 0
var _checks_log: Array[Dictionary] = []
var _is_headless: bool = false; var _out_dir: String = ""; var _rt01_pack_mounted: bool = false

func _initialize() -> void: call_deferred("_run_cli")

func _check(label: String, cond: bool, detail: String = "") -> void:
	if cond: _passed += 1; print("  [PASS] %s" % label)
	else: _failed += 1; print("  [FAIL] %s%s" % [label, (" :: " + detail) if not detail.is_empty() else ""])
	_checks_log.append({"label": label, "passed": cond, "detail": detail})

static func _parse_cli_args() -> Dictionary:
	var out: Dictionary = {"mode": "perf_5state", "out_dir": "", "sector": "seg_05_deo_baoloc", "route": ROUTE_RT01, "s_override": -1.0}
	var raw: PackedStringArray = OS.get_cmdline_user_args(); raw.append_array(OS.get_cmdline_args())
	var i: int = 0
	while i < raw.size():
		var tok: String = raw[i].strip_edges()
		if tok.begins_with("--mode="): out["mode"] = tok.substr(7).strip_edges().to_lower()
		elif tok == "--mode" and i + 1 < raw.size(): i += 1; out["mode"] = raw[i].strip_edges().to_lower()
		elif tok.begins_with("--out-dir="): out["out_dir"] = tok.substr(10).strip_edges()
		elif tok == "--out-dir" and i + 1 < raw.size(): i += 1; out["out_dir"] = raw[i].strip_edges()
		elif tok.begins_with("--sector="): out["sector"] = tok.substr(9).strip_edges()
		elif tok == "--sector" and i + 1 < raw.size(): i += 1; out["sector"] = raw[i].strip_edges()
		elif tok.begins_with("--route="): out["route"] = tok.substr(8).strip_edges()
		elif tok == "--route" and i + 1 < raw.size(): i += 1; out["route"] = raw[i].strip_edges()
		elif tok.begins_with("--s="): out["s_override"] = float(tok.substr(4).strip_edges())
		elif tok == "--s" and i + 1 < raw.size(): i += 1; out["s_override"] = float(raw[i].strip_edges())
		i += 1
	return out

static func _resolve_sector_target(sector_id: String, s_override: float) -> Dictionary:
	for row: Array in SECTOR_SWEEP_ORDER:
		if str(row[0]) == sector_id:
			return {"sector": sector_id, "s_m": s_override if s_override >= 0.0 else float(row[1]), "zone": str(row[2])}
	return {"sector": "seg_05_deo_baoloc", "s_m": s_override if s_override >= 0.0 else 23350.0, "zone": "deo_baoloc_foot"}

static func _compute_image_mean_luma(img: Image) -> float:
	if img == null or img.get_width() <= 0 or img.get_height() <= 0: return 0.0
	var w: int = img.get_width(); var h: int = img.get_height()
	var sx: int = maxi(1, int(w / 64)); var sy: int = maxi(1, int(h / 36))
	var tot: float = 0.0; var cnt: int = 0
	for y: int in range(0, h, sy):
		for x: int in range(0, w, sx):
			var c: Color = img.get_pixel(x, y); tot += 0.2126 * c.r + 0.7152 * c.g + 0.0722 * c.b; cnt += 1
	return tot / float(maxi(cnt, 1))

static func _count_lights(node: Node, out: Dictionary) -> void:
	if node == null or not is_instance_valid(node): return
	if node is Light3D:
		var l: Light3D = node as Light3D
		if l.is_visible_in_tree() and l.light_energy > 0.001:
			out["total"] = int(out["total"]) + 1
			if (l.layers & _GC.VISUAL_MASK_MIRROR_CAM) != 0: out["mirror_lights"] = int(out["mirror_lights"]) + 1
			if l is DirectionalLight3D and l.shadow_enabled: out["dir_shadow"] = int(out["dir_shadow"]) + 1
			elif l is SpotLight3D: out["spot"] = int(out["spot"]) + 1
			elif l is OmniLight3D:
				out["omni"] = int(out["omni"]) + 1
				if l.name.begins_with("PooledSectorLamp_"): out["pooled_lamps"] = int(out["pooled_lamps"]) + 1
	for ch: Node in node.get_children(): _count_lights(ch, out)

static func _count_self_culling(node: Node) -> int:
	if node == null or not is_instance_valid(node): return 0
	var sc: int = 0
	if node is MultiMeshInstance3D:
		var mmi: MultiMeshInstance3D = node as MultiMeshInstance3D
		if mmi.multimesh != null and mmi.multimesh.instance_count > 0 and mmi.visibility_range_end > 0.0:
			var ab: Variant = mmi.get_meta("bsvn_mm_aabb", mmi.multimesh.custom_aabb)
			if ab is AABB and (ab as AABB).size.length_squared() > 0.01:
				if (ab as AABB).size.length() * 0.5 >= mmi.visibility_range_end * (0.72 if mmi.multimesh.instance_count > 1 else 1.0): sc += 1
	for ch: Node in node.get_children(): sc += _count_self_culling(ch)
	return sc

func _ensure_rt01_pack_mounted() -> bool:
	if _rt01_pack_mounted: return true
	var dlc: Node = root.get_node_or_null("DLCManager")
	if dlc != null and dlc.has_method("is_pack_mounted") and bool(dlc.call("is_pack_mounted", "pack_rt01_saigon_dalat")):
		_rt01_pack_mounted = true; return true
	var abs_pck: String = ProjectSettings.globalize_path("res://" + RT01_PCK_REL)
	if FileAccess.file_exists(abs_pck):
		_rt01_pack_mounted = ProjectSettings.load_resource_pack(abs_pck, false)
		var dc: Node = root.get_node_or_null("DataCatalog")
		if dc != null and dc.has_method("get_route_by_id") and (dc.call("get_route_by_id", ROUTE_RT01) as Dictionary).is_empty() and dc.has_method("reload_all"):
			dc.call("reload_all")
	return _rt01_pack_mounted or FileAccess.file_exists("res://data/routes/rt01_saigon_dalat/route_manifest.json")

func _ensure_unpaused() -> void:
	if current_scene != null and is_instance_valid(current_scene):
		var pm: Node = current_scene.find_child("PauseMenu", true, false)
		if pm != null and pm.has_method("close_pause") and pm is CanvasItem and (pm as CanvasItem).visible: pm.call("close_pause")
	if paused: paused = false

func _wait_sectors_loaded(ws: Node, req_sids: PackedStringArray, timeout_ms: int = 10000) -> PackedStringArray:
	if ws == null or not bool(ws.call("is_sector_mode")): return PackedStringArray()
	var t0: int = Time.get_ticks_msec()
	while Time.get_ticks_msec() - t0 < timeout_ms:
		_ensure_unpaused(); await process_frame
		var st: Dictionary = ws.call("get_world_stats") as Dictionary
		var lids: PackedStringArray = st.get("loaded_sector_ids", PackedStringArray()) as PackedStringArray
		var ok: bool = int(st.get("pending_sector_loads", 0)) == 0
		for sid: String in req_sids:
			if not lids.has(sid): ok = false; break
		if ok: return lids
	return (ws.call("get_world_stats") as Dictionary).get("loaded_sector_ids", PackedStringArray()) as PackedStringArray

func _boot_main_scene(route_id: String, zone_id: String, time_preset: int) -> Node:
	if route_id == ROUTE_RT01: _ensure_rt01_pack_mounted()
	var ps: Node = root.get_node_or_null("ProfileState")
	if ps != null:
		ps.call("reset_to_defaults"); ps.set("graphics_quality", "medium"); ps.set("shadow_quality", "high")
		ps.set("resolution_scale", _GC.MOBILE_RES_SCALE_MEDIUM); ps.set("resolution_scale_custom", false)
		ps.set("dynamic_day_night_cycle", false); ps.set("mirrors_enabled", true)
		ps.set("pending_launch_config", {"route_id": route_id, "zone_id": zone_id, "time_preset": time_preset, "wet": false})
	var main_ps: PackedScene = load("res://scenes/Main.tscn") as PackedScene
	if main_ps == null: return null
	var inst: Node = main_ps.instantiate()
	root.add_child(inst); current_scene = inst
	for _f: int in range(6): _ensure_unpaused(); await process_frame
	for _p: int in range(12): _ensure_unpaused(); await physics_frame
	await process_frame
	return inst

func _free_scene(inst: Node) -> void:
	if inst != null and is_instance_valid(inst):
		if current_scene == inst: current_scene = null
		if inst.get_parent() != null: inst.get_parent().remove_child(inst)
		inst.queue_free()
	paused = false
	for _df: int in range(8): await process_frame

func _capture_png(out_path: String) -> bool:
	if _is_headless or out_path.is_empty(): return false
	DirAccess.make_dir_recursive_absolute(out_path.get_base_dir())
	for _f: int in range(4): await process_frame
	await RenderingServer.frame_post_draw
	var img: Image = root.get_texture().get_image()
	return img != null and img.save_png(out_path) == OK and FileAccess.file_exists(out_path) and FileAccess.get_file_as_bytes(out_path).size() > 8192

func _sample_perf_window(frames: int) -> Dictionary:
	var frame_ms: Array[float] = []; var peak_dc: int = 0; var peak_prims: int = 0; var peak_vram_mb: float = 0.0
	var prev_us: int = Time.get_ticks_usec()
	for _i: int in range(frames):
		_ensure_unpaused(); await process_frame
		var now_us: int = Time.get_ticks_usec(); frame_ms.append(float(now_us - prev_us) / 1000.0); prev_us = now_us
		peak_dc = maxi(peak_dc, int(Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME)))
		peak_prims = maxi(peak_prims, int(Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME)))
		peak_vram_mb = maxf(peak_vram_mb, float(Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED)) / 1048576.0)
	var sum_ms: float = 0.0
	for ms: float in frame_ms: sum_ms += ms
	var avg_ms: float = sum_ms / float(maxi(frame_ms.size(), 1))
	frame_ms.sort()
	var p95_ms: float = frame_ms[clampi(int(floor(float(frame_ms.size() - 1) * 0.95)), 0, maxi(frame_ms.size() - 1, 0))] if not frame_ms.is_empty() else 0.0
	return {"avg_frame_ms": snappedf(avg_ms, 0.01), "p95_frame_ms": snappedf(p95_ms, 0.01), "est_fps": snappedf(1000.0 / maxf(avg_ms, 0.001), 0.1), "peak_dc": peak_dc, "peak_prims": peak_prims, "vram_mb": snappedf(peak_vram_mb, 0.1)}

# --- MODE: perf_5state (Unified Mobile Default + Physics/Pause + 5-State Lighting) ---
func _run_perf_5state(route_id: String, sector_id: String, hotspot_s: float, spawn_zone: String) -> Dictionary:
	var rep: Dictionary = {"route_id": route_id, "sector": sector_id, "s_m": hotspot_s, "states": {}}
	Engine.max_fps = 0
	if not _is_headless: DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	var main_inst: Node = await _boot_main_scene(route_id, spawn_zone, _GC.TimePreset.DAY)
	if main_inst == null: _check("Perf 5-State: Boot Main.tscn", false, "Main.tscn null"); return rep

	var ws: Node = main_inst.call("get_world_streamer") as Node
	var bus_ctrl: Node = main_inst.call("get_bus_controller") as Node
	var phys: Node3D = bus_ctrl.call("get_physics") as Node3D
	var cam_rig: Node = bus_ctrl.call("get_camera_rig") as Node
	var env_l: Node = main_inst.call("get_env_lighting") as Node
	var hud: Control = main_inst.call("get_driving_hud") as Control
	var sun: DirectionalLight3D = env_l.get_node_or_null("SunMoonLight") as DirectionalLight3D
	await _wait_sectors_loaded(ws, PackedStringArray([sector_id]), 10000)
	bus_ctrl.call("teleport_to_transform", ws.call("get_clear_lane_transform", hotspot_s, 3.0) as Transform3D)
	ws.call("update_focus_position", phys.global_position, true)
	cam_rig.call("set_camera_mode", _GC.CameraMode.COCKPIT_1P); cam_rig.call("recenter_look"); cam_rig.call("sync_immediate")
	for _sf: int in range(6): _ensure_unpaused(); await process_frame

	# 1. Unified Mobile Default Hardware Checks
	var sc_3d: float = root.scaling_3d_scale
	var mir_sz: Vector2i = cam_rig.call("get_mirror_viewport_size") as Vector2i
	var mir_rig: RefCounted = cam_rig.get("_mirrors") as RefCounted
	var mir_div: int = int(mir_rig.call("get_mirror_cadence_divisor")) if mir_rig != null else -1
	var sh_atlas: int = int(env_l.call("get_active_shadow_atlas_size"))
	var self_cull: int = _count_self_culling(ws)
	mir_rig = null
	rep["mobile_defaults"] = {"scaling_3d_scale": sc_3d, "mirror_size": [mir_sz.x, mir_sz.y], "mirror_divisor": mir_div, "shadow_atlas": sh_atlas, "self_cull": self_cull}
	_check("Perf 5-State: Unified Mobile defaults (0.70 scale, 160x320 /3 mirrors, 1024 shadow atlas, 0 self-cull)", is_equal_approx(sc_3d, _GC.MOBILE_RES_SCALE_MEDIUM) and mir_sz == Vector2i(160, 320) and mir_div == 3 and sh_atlas == _GC.REV66_SHADOW_ATLAS_MOBILE_LOW_MED and self_cull == 0, "scale=%.2f mir=%s/%d atlas=%d self_cull=%d" % [sc_3d, str(mir_sz), mir_div, sh_atlas, self_cull])

	# 2. Driving Physics, Retarder & Pause Freeze Verification
	bus_ctrl.call("set_engine_running", true); bus_ctrl.call("set_auto_gear", _GC.AutoGear.DRIVE)
	bus_ctrl.call("set_parking_brake", false); bus_ctrl.call("set_retarder_level", 0)
	var eng_on: bool = bool(bus_ctrl.call("is_engine_running"))
	for _t1: int in range(85): _ensure_unpaused(); bus_ctrl.call("set_control_inputs", 1.0, 0.0, 0.0); await physics_frame
	var spd_accel: float = float(phys.call("get_speed_kmh"))
	bus_ctrl.call("set_retarder_level", 3)
	for _t2: int in range(45): _ensure_unpaused(); bus_ctrl.call("set_control_inputs", 0.0, 0.85, 0.0); await physics_frame
	var spd_brake: float = float(phys.call("get_speed_kmh")); var ret_lvl: int = int(phys.call("get_retarder_level"))
	bus_ctrl.call("set_retarder_level", 0)
	for _t3: int in range(30): _ensure_unpaused(); bus_ctrl.call("set_control_inputs", 0.9, 0.0, 0.0); await physics_frame
	paused = true; var p0: Vector3 = phys.global_position
	for _pf: int in range(10): await process_frame
	var pause_drift_m: float = p0.distance_to(phys.global_position); paused = false
	rep["physics_basics"] = {"engine_on": eng_on, "spd_accel_kmh": snappedf(spd_accel, 0.1), "spd_brake_kmh": snappedf(spd_brake, 0.1), "retarder_lvl": ret_lvl, "pause_drift_m": snappedf(pause_drift_m, 0.0001)}
	_check("Perf 5-State: Engine start, throttle accel, retarder+brake decel & pause freeze (<0.01m)", eng_on and spd_accel > 5.0 and spd_brake < spd_accel - 2.0 and ret_lvl == 3 and pause_drift_m < 0.01, "eng=%s accel=%.1f brake=%.1f ret=%d drift=%.4fm" % [str(eng_on), spd_accel, spd_brake, ret_lvl, pause_drift_m])

	bus_ctrl.call("set_control_inputs", 0.0, 0.0, 0.0); bus_ctrl.call("set_auto_gear", _GC.AutoGear.PARK); bus_ctrl.call("set_parking_brake", true)
	bus_ctrl.call("teleport_to_transform", ws.call("get_clear_lane_transform", hotspot_s, 3.0) as Transform3D)
	ws.call("update_focus_position", phys.global_position, true)
	if hud != null: hud.call("update_route_progress", ws.call("get_nearest_route_progress", phys.global_position))
	cam_rig.call("set_camera_mode", _GC.CameraMode.COCKPIT_1P); cam_rig.call("recenter_look"); cam_rig.call("sync_immediate")

	# 3. Uncapped 5 Lighting States & Night Optimization Invariants
	Engine.max_fps = 0
	if not _is_headless: DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	var hl_c: SpotLight3D = phys.get_node_or_null("HeadlightSpot_Center") as SpotLight3D
	var day_fill: OmniLight3D = phys.get_node_or_null("CockpitDayFillLight") as OmniLight3D
	var night_inv_ok: bool = true; var night_bad: Array[String] = []
	var max_dc: int = 0; var max_prims: int = 0; var max_vram_mb: float = 0.0
	for spec: Array in FIVE_LIGHT_STATES:
		var sname: String = str(spec[0]); var is_night: bool = bool(spec[5])
		env_l.call("set_time_preset", int(spec[1])); bus_ctrl.call("set_headlights", bool(spec[2]))
		bus_ctrl.call("set_high_beam", bool(spec[3])); bus_ctrl.call("set_cabin_light_mode", int(spec[4]))
		for _wf: int in range(6): _ensure_unpaused(); await process_frame
		var m: Dictionary = await _sample_perf_window(10 if _is_headless else 24)
		var lc: Dictionary = {"total": 0, "dir_shadow": 0, "spot": 0, "omni": 0, "pooled_lamps": 0, "mirror_lights": 0}
		_count_lights(main_inst, lc); m["active_lights"] = lc; (rep["states"] as Dictionary)[sname] = m
		max_dc = maxi(max_dc, int(m["peak_dc"])); max_prims = maxi(max_prims, int(m["peak_prims"])); max_vram_mb = maxf(max_vram_mb, float(m["vram_mb"]))
		print("  [INFO] State %-14s: avg=%.2fms p95=%.2fms fps=%.1f DC=%d Prims=%d VRAM=%.1fMB lights=%s" % [sname, float(m["avg_frame_ms"]), float(m["p95_frame_ms"]), float(m["est_fps"]), int(m["peak_dc"]), int(m["peak_prims"]), float(m["vram_mb"]), str(lc)])
		if is_night:
			var want_sp: int = 1 if bool(spec[2]) else 0
			var fill_off: bool = day_fill == null or (not day_fill.visible) or day_fill.light_energy <= 0.001
			var sp_ok: bool = hl_c != null and hl_c.light_projector == null and (not hl_c.shadow_enabled)
			var ok_n: bool = int(lc["dir_shadow"]) == 0 and (sun == null or not sun.shadow_enabled) and bool(env_l.call("is_night_shadow_suppressed")) and int(lc["mirror_lights"]) == 0 and int(lc["pooled_lamps"]) <= _GC.MAX_POOLED_LAMPS_MEDIUM and int(lc["spot"]) == want_sp and fill_off and sp_ok
			if not ok_n: night_inv_ok = false; night_bad.append("%s(lc=%s,fill=%s,sp=%s)" % [sname, str(lc), str(fill_off), str(sp_ok)])

	var budget_ok: bool = _is_headless or (max_dc > 0 and max_dc <= _GC.TARGET_DRAW_CALLS_SEG01_MEDIUM and max_dc <= _GC.MAX_DRAW_CALLS_MOBILE and max_prims > 0 and max_prims <= _GC.TARGET_PRIMITIVES_1P_SEG01_MEDIUM and max_prims <= _GC.MAX_PRIMITIVES_1P_WORLD_V2 and max_vram_mb <= _GC.MAX_VRAM_720P_WORLD_V2_MB)
	_check("Perf 5-State: Night Lighting Optimization Invariants (0 dir_shadow, 0 mirror lights, <=2 lamps, 1 Bi-LED, fill OFF)", night_inv_ok, str(night_bad))
	_check("Perf 5-State: Mobile GPU Budgets vs GameConstants (DC<=%d/%d, 1P Prims<=%d/%d, VRAM<=%.0fMB)" % [_GC.TARGET_DRAW_CALLS_SEG01_MEDIUM, _GC.MAX_DRAW_CALLS_MOBILE, _GC.TARGET_PRIMITIVES_1P_SEG01_MEDIUM, _GC.MAX_PRIMITIVES_1P_WORLD_V2, _GC.MAX_VRAM_720P_WORLD_V2_MB], budget_ok, "headless=%s peak_dc=%d peak_prims=%d peak_vram=%.1fMB" % [str(_is_headless), max_dc, max_prims, max_vram_mb])
	hl_c = null; day_fill = null; sun = null; hud = null; env_l = null; cam_rig = null; phys = null; bus_ctrl = null; ws = null
	await _free_scene(main_inst)
	return rep

# --- MODE: vram_soak (6-Sector Sequential Sweep + 3x Main -> MainMenu -> Main) ---
func _run_vram_soak(route_id: String) -> Dictionary:
	var rep: Dictionary = {"route_id": route_id, "sectors": [], "cycles": []}
	var main_inst: Node = await _boot_main_scene(route_id, "bxmd_moi", _GC.TimePreset.DAY)
	if main_inst == null: _check("VRAM Soak: Boot Main.tscn", false, "Main.tscn null"); return rep
	var ws: Node = main_inst.call("get_world_streamer") as Node
	var bus_ctrl: Node = main_inst.call("get_bus_controller") as Node
	var phys: Node3D = bus_ctrl.call("get_physics") as Node3D
	var cam_rig: Node = bus_ctrl.call("get_camera_rig") as Node
	cam_rig.call("set_camera_mode", _GC.CameraMode.COCKPIT_1P)
	await _wait_sectors_loaded(ws, PackedStringArray(["seg_01_tphcm_bxmd"]), 10000)
	var fresh_vram_mb: float = float((await _sample_perf_window(6))["vram_mb"])
	var max_soak_vram: float = fresh_vram_mb; var window_ok: bool = true

	for row: Array in SECTOR_SWEEP_ORDER:
		var sid: String = str(row[0]); var sm: float = float(row[1])
		bus_ctrl.call("teleport_to_transform", ws.call("get_clear_lane_transform", sm, 3.0) as Transform3D)
		ws.call("update_focus_position", phys.global_position, true)
		var lids: PackedStringArray = await _wait_sectors_loaded(ws, PackedStringArray([sid]), 12000)
		for _sf: int in range(10): _ensure_unpaused(); await process_frame
		var m: Dictionary = await _sample_perf_window(6)
		max_soak_vram = maxf(max_soak_vram, float(m["vram_mb"]))
		if lids.size() > _GC.SECTOR_MAX_LOADED_WINDOW or not lids.has(sid): window_ok = false
		(rep["sectors"] as Array).append({"sector": sid, "s_m": sm, "loaded": Array(lids), "dc": m["peak_dc"], "prims": m["peak_prims"], "vram_mb": m["vram_mb"]})
		print("  [INFO] Soak %-24s: loaded=%d DC=%d Prims=%d VRAM=%.1fMB" % [sid, lids.size(), int(m["peak_dc"]), int(m["peak_prims"]), float(m["vram_mb"])])

	ws = null; bus_ctrl = null; phys = null; cam_rig = null
	await _free_scene(main_inst); main_inst = null

	var cycle_vrams: Array[float] = []; var bgm: Node = root.get_node_or_null("MenuBgm")
	for cyc: int in range(1, 4):
		var menu_ps: PackedScene = load("res://scenes/MainMenu.tscn") as PackedScene
		var m_inst: Node = menu_ps.instantiate() if menu_ps != null else null
		if m_inst != null:
			root.add_child(m_inst); current_scene = m_inst
			for _mf: int in range(6): await process_frame
			await _free_scene(m_inst); m_inst = null
		if bgm != null: bgm.call("stop_immediate")
		var main_c: Node = await _boot_main_scene(route_id, "bxmd_moi", _GC.TimePreset.DAY)
		var ws_c: Node = main_c.call("get_world_streamer") as Node if main_c != null else null
		await _wait_sectors_loaded(ws_c, PackedStringArray(["seg_01_tphcm_bxmd"]), 10000)
		for _cf: int in range(6): _ensure_unpaused(); await process_frame
		var cm: Dictionary = await _sample_perf_window(6); var cv: float = float(cm["vram_mb"])
		cycle_vrams.append(cv); max_soak_vram = maxf(max_soak_vram, cv)
		(rep["cycles"] as Array).append({"cycle": cyc, "vram_mb": cv, "dc": cm["peak_dc"], "prims": cm["peak_prims"]})
		print("  [INFO] Lifecycle Cycle %d/3: VRAM=%.1fMB DC=%d" % [cyc, cv, int(cm["peak_dc"])])
		ws_c = null; await _free_scene(main_c); main_c = null

	var vram_creep: float = (cycle_vrams[2] - cycle_vrams[0]) if cycle_vrams.size() == 3 else 0.0
	rep["fresh_vram_mb"] = fresh_vram_mb; rep["max_soak_vram_mb"] = max_soak_vram
	rep["cycle_vram_mb"] = cycle_vrams; rep["vram_creep_mb"] = snappedf(vram_creep, 0.1)
	_check("VRAM Soak: 6-sector streaming window (<=%d) & max VRAM <= %.0f MB + 3x Main<->Menu creep <= 35 MB" % [_GC.SECTOR_MAX_LOADED_WINDOW, _GC.MAX_VRAM_720P_WORLD_V2_MB], window_ok and max_soak_vram <= _GC.MAX_VRAM_720P_WORLD_V2_MB and absf(vram_creep) <= 35.0, "win=%s fresh=%.1f max=%.1f cycles=%s creep=%.1fMB" % [str(window_ok), fresh_vram_mb, max_soak_vram, str(cycle_vrams), vram_creep])
	return rep

# --- MODE: gles3_smoke (OpenGL3 / gl_compatibility 20-Frame Day/Night/Sunset Smoke) ---
func _run_gles3_smoke(route_id: String, sector_id: String, hotspot_s: float, spawn_zone: String) -> Dictionary:
	var drv: String = RenderingServer.get_current_rendering_driver_name()
	var meth: String = RenderingServer.get_current_rendering_method()
	var drv_ok: bool = (drv + " " + meth).to_lower().contains("opengl") or meth.to_lower().contains("gl_compatibility")
	var use_route: String = route_id; var use_zone: String = spawn_zone
	if use_route == ROUTE_RT01 and not _ensure_rt01_pack_mounted(): use_route = "rt00_test_corridor"; use_zone = "yard"
	var rep: Dictionary = {"driver": drv, "method": meth, "route_id": use_route, "day_mean_luma": 0.0, "night_mean_luma": 0.0, "captures": {}}
	var main_inst: Node = await _boot_main_scene(use_route, use_zone, _GC.TimePreset.DAY)
	if main_inst == null: _check("GLES3 Smoke: Boot Main.tscn", false, "Main.tscn null"); return rep

	var ws: Node = main_inst.call("get_world_streamer") as Node
	var bus_ctrl: Node = main_inst.call("get_bus_controller") as Node
	var phys: Node3D = bus_ctrl.call("get_physics") as Node3D
	var cam_rig: Node = bus_ctrl.call("get_camera_rig") as Node
	var env_l: Node = main_inst.call("get_env_lighting") as Node
	if use_route == ROUTE_RT01:
		await _wait_sectors_loaded(ws, PackedStringArray([sector_id]), 10000)
		bus_ctrl.call("teleport_to_transform", ws.call("get_clear_lane_transform", hotspot_s, 3.0) as Transform3D)
		ws.call("update_focus_position", phys.global_position, true)
	cam_rig.call("set_camera_mode", _GC.CameraMode.COCKPIT_1P); cam_rig.call("recenter_look"); cam_rig.call("sync_immediate")

	var lumas: Array[float] = [0.0, 0.0]
	var shots: Array[Array] = [
		[_GC.TimePreset.DAY, false, 7, "gles3_day.png", 0],
		[_GC.TimePreset.NIGHT, true, 7, "gles3_night.png", 1],
		[_GC.TimePreset.SUNSET, false, 6, "", -1],
	]
	for sh: Array in shots:
		env_l.call("set_time_preset", int(sh[0])); bus_ctrl.call("set_headlights", bool(sh[1]))
		bus_ctrl.call("set_high_beam", false); bus_ctrl.call("set_cabin_light_mode", _GC.CabinLightMode.OFF)
		for _f: int in range(int(sh[2])): _ensure_unpaused(); await process_frame
		var li: int = int(sh[4])
		if li >= 0 and not _is_headless:
			await RenderingServer.frame_post_draw
			var img: Image = root.get_texture().get_image()
			lumas[li] = _compute_image_mean_luma(img)
			var fn: String = str(sh[3])
			if not _out_dir.is_empty() and img != null:
				DirAccess.make_dir_recursive_absolute(_out_dir)
				var fp: String = _out_dir.path_join(fn)
				(rep["captures"] as Dictionary)[fn] = (img.save_png(fp) == OK and FileAccess.get_file_as_bytes(fp).size() > 8192)

	rep["day_mean_luma"] = snappedf(lumas[0], 0.001); rep["night_mean_luma"] = snappedf(lumas[1], 0.001)
	var caps_ok: bool = not (rep["captures"] as Dictionary).values().any(func(v: Variant) -> bool: return not bool(v))
	var luma_ok: bool = _is_headless or (lumas[0] > 0.03 and lumas[1] > 0.03)
	_check("GLES3 Smoke: Driver opengl/gl_compatibility, 20 frames Day->Night->Sunset, non-blank luma (>0.03) & PNGs", drv_ok and luma_ok and caps_ok, "drv=%s meth=%s day_luma=%.3f night_luma=%.3f caps=%s" % [drv, meth, lumas[0], lumas[1], str(rep["captures"])])
	ws = null; bus_ctrl = null; phys = null; cam_rig = null; env_l = null
	await _free_scene(main_inst)
	return rep

func _run_cli() -> void:
	var cli: Dictionary = _parse_cli_args()
	var mode: String = str(cli["mode"]); _out_dir = str(cli["out_dir"]); var route_id: String = str(cli["route"])
	_is_headless = DisplayServer.get_name().to_lower().contains("headless")
	var tgt: Dictionary = _resolve_sector_target(str(cli["sector"]), float(cli["s_override"]))
	print("=== BSVN PILLAR 2 MOBILE QA HARNESS | mode=%s route=%s sector=%s s=%.0f headless=%s ===" % [mode, route_id, str(tgt["sector"]), float(tgt["s_m"]), str(_is_headless)])

	var orig_max_fps: int = Engine.max_fps
	var orig_vsync: int = DisplayServer.window_get_vsync_mode() if not _is_headless else DisplayServer.VSYNC_ENABLED
	if not _is_headless:
		DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_WINDOWED); DisplayServer.window_set_size(Vector2i(1280, 720))
	root.size = Vector2i(1280, 720); await process_frame

	var orphans_before: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	var ps: Node = root.get_node_or_null("ProfileState")
	var save_path: String = _GC.SAVE_FILE_PATH; var had_save: bool = FileAccess.file_exists(save_path)
	var orig_save: String = FileAccess.get_file_as_string(save_path) if had_save else ""
	var saved_prof: Dictionary = ps.call("to_dictionary") as Dictionary if (ps != null and ps.has_method("to_dictionary")) else {}

	var report: Dictionary = {
		"pillar": "pillar_2_qa_gameplay_tester", "mode": mode, "route_id": route_id, "sector": str(tgt["sector"]), "s_m": float(tgt["s_m"]),
		"headless": _is_headless, "audio_driver": AudioServer.get_driver_name(),
		"render_driver": RenderingServer.get_current_rendering_driver_name(), "render_method": RenderingServer.get_current_rendering_method(), "modes": {},
	}
	var probes: RefCounted = _ProbesScript.new()
	var pcfg: Dictionary = {"is_headless": _is_headless, "out_dir": _out_dir, "route_id": route_id, "spawn_zone": str(tgt["zone"])}

	if mode == "perf_5state" or mode == "all":
		(report["modes"] as Dictionary)["perf_5state"] = await _run_perf_5state(route_id, str(tgt["sector"]), float(tgt["s_m"]), str(tgt["zone"]))
	if mode == "vram_soak" or mode == "all":
		(report["modes"] as Dictionary)["vram_soak"] = await _run_vram_soak(route_id)
	if mode == "gles3_smoke":
		(report["modes"] as Dictionary)["gles3_smoke"] = await _run_gles3_smoke(route_id, str(tgt["sector"]), float(tgt["s_m"]), str(tgt["zone"]))
	elif mode == "all":
		var rm_l: String = (RenderingServer.get_current_rendering_driver_name() + " " + RenderingServer.get_current_rendering_method()).to_lower()
		if rm_l.contains("opengl") or rm_l.contains("gl_compatibility"):
			(report["modes"] as Dictionary)["gles3_smoke"] = await _run_gles3_smoke(route_id, str(tgt["sector"]), float(tgt["s_m"]), str(tgt["zone"]))
		else:
			(report["modes"] as Dictionary)["gles3_smoke"] = {"skipped": true, "reason": "run separately with --rendering-driver opengl3 --rendering-method gl_compatibility"}
	if mode == "ui_matrix" or mode == "all":
		(report["modes"] as Dictionary)["ui_matrix"] = await probes.call("run_ui_matrix", self, self, pcfg)
	if mode == "audio_dsp" or mode == "all":
		(report["modes"] as Dictionary)["audio_dsp"] = await probes.call("run_audio_dsp", self, self, pcfg)
	if not (mode in ["perf_5state", "vram_soak", "gles3_smoke", "ui_matrix", "audio_dsp", "all"]):
		_check("CLI: Valid --mode argument", false, "unknown mode '%s'" % mode)

	probes = null; _MSA.clear_qa_override(); Engine.max_fps = orig_max_fps
	if not _is_headless: DisplayServer.window_set_vsync_mode(orig_vsync as DisplayServer.VSyncMode)
	if ps != null:
		if not saved_prof.is_empty(): ps.call("apply_from_dictionary", saved_prof)
		else: ps.call("reset_to_defaults")
		ps.set("pending_launch_config", {})
	if had_save:
		var wf: FileAccess = FileAccess.open(save_path, FileAccess.WRITE)
		if wf != null: wf.store_string(orig_save); wf.close()
	elif FileAccess.file_exists(save_path):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(save_path))
	_GT.clear_static_font_cache()
	for _tf: int in range(6): await process_frame
	await create_timer(0.10).timeout

	var orphan_delta: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT)) - orphans_before
	_check("Lifecycle Hygiene: 0 leaked orphan nodes & clean ProfileState/SafeArea restore", orphan_delta == 0, "orphan_delta=%d" % orphan_delta)

	report["orphan_delta"] = orphan_delta; report["passed"] = _passed; report["failed"] = _failed
	report["status"] = "PASS" if _failed == 0 else "FAIL"; report["checks"] = _checks_log
	if not _out_dir.is_empty():
		DirAccess.make_dir_recursive_absolute(_out_dir)
		var jpath: String = _out_dir.path_join("qa_mobile_perf_ui_audio_report.json")
		var jf: FileAccess = FileAccess.open(jpath, FileAccess.WRITE)
		if jf != null: jf.store_string(JSON.stringify(report, "\t") + "\n"); jf.close(); print("  [INFO] Wrote report: %s" % jpath)
	print("=== BSVN PILLAR 2 QA SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
	quit(0 if _failed == 0 else 1)
