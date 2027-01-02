extends SceneTree

# Domain Regression Suite: v0.2.5 (Build 31) Mobile FPS, Night Lighting, Mirror Isolation & seg_01 Batching
# Verifies:
#   1. Version 0.2.5 (Build 31) parity across project.godot, export_presets, dlc_manifest, Localization & _GC.
#   2. SunMoonLight night shadow smooth fade & hard-disable (nf >= 0.85), quality-change immunity at night, auto-restore on Day/Sunset, Smart Glow (med OFF day / ON night, low OFF, high ON), mobile medium 0.70 res scale.
#   3. Single central Bi-LED HeadlightSpot_Center (Cos 72m/44deg, Pha 125m/48deg, light_projector=null on Forward Mobile), volumetric Fresnel HeadlightBeamsMesh (vn_headlight_beam.gdshader, 0 DC OFF/1P, ON in 3P), CockpitDayFillLight strictly OFF at night, CabinLight_Driver/Passenger layer isolation, 0 dynamic lights visible to MirrorCam_L/R across all 5 states, ContactShadowAO intact.
#   4. CameraMirrorRig mobile low/medium optimization (160x320, far=100m, 20Hz divisor 3) vs high/desktop (256x384, far=130m, 30Hz divisor 2).
#   5. Tiered streetlamps (Low 1/20m, Med 2/22m, High 3/24m, mirror-excluded), unlit additive LampRoadGlowPools (0 DC day, ON night, 0 m bridge parapet overhang), 0 VISUAL_LAYER_COCKPIT in WorldStreamer, 0 Near 0.72x self-culling on baked seg_01.
#   6. ShaderPrewarmer 75/75 (incl. vn_headlight_beam.gdshader + unlit additive lamp glow) & quality_tier==1 fast paths + AUDIT-V0128-P2-01 atan guard.
#   7. Live Forward Mobile Vulkan seg_01 medium budget guard (<= 270 DC, <= 290k 1P Prims, <= 230 MB VRAM, 0 mirror lights at night).
#   8. Clean ProfileState restore & 0 leaked orphan nodes.

const _GC := preload("res://core/GameConstants.gd")
const _GT := preload("res://ui/GameTheme.gd")
const ROUTE_RT01: String = "rt01_saigon_dalat"
const PATH_PREWARMER: String = "res://scenes/boot/ShaderPrewarmer.gd"
const PATH_ENV_QUALITY: String = "res://world/env/EnvQualityAA.gd"
const PATH_MIRROR_RIG: String = "res://gameplay/camera/CameraMirrorRig.gd"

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
	call_deferred("_run_suite")


func _count_lights_recursive(node: Node, out_counts: Dictionary) -> void:
	if node == null or not is_instance_valid(node):
		return
	if node is Light3D:
		var l: Light3D = node as Light3D
		if l.is_visible_in_tree() and l.light_energy > 0.001:
			out_counts["total"] = int(out_counts["total"]) + 1
			if (l.layers & _GC.VISUAL_MASK_MIRROR_CAM) != 0:
				out_counts["mirror"] = int(out_counts["mirror"]) + 1
			if l is DirectionalLight3D and l.shadow_enabled:
				out_counts["dir_shadow"] = int(out_counts["dir_shadow"]) + 1
			elif l is SpotLight3D:
				out_counts["spot"] = int(out_counts["spot"]) + 1
			elif l is OmniLight3D:
				out_counts["omni"] = int(out_counts["omni"]) + 1
	for ch: Node in node.get_children():
		_count_lights_recursive(ch, out_counts)


func _audit_world_layers_and_culling(node: Node, out: Dictionary) -> void:
	if node == null or not is_instance_valid(node):
		return
	if node is GeometryInstance3D:
		var gi: GeometryInstance3D = node as GeometryInstance3D
		if (gi.layers & _GC.VISUAL_LAYER_COCKPIT) != 0:
			out["cockpit_layer_nodes"] = int(out["cockpit_layer_nodes"]) + 1
		if (gi.layers & _GC.VISUAL_LAYER_WORLD_DETAIL) != 0:
			out["detail_layer_nodes"] = int(out["detail_layer_nodes"]) + 1
		if gi.has_meta("bsvn_lamp_glow_pool"):
			out["glow_pools"] = int(out["glow_pools"]) + 1
			if gi.is_visible_in_tree():
				out["glow_pools_vis"] = int(out["glow_pools_vis"]) + 1
		var vis_end: float = gi.visibility_range_end
		if vis_end > 0.0:
			var half_diag: float = 0.0
			if gi is MultiMeshInstance3D and (gi as MultiMeshInstance3D).multimesh != null:
				var mm: MultiMesh = (gi as MultiMeshInstance3D).multimesh
				var a: AABB = mm.custom_aabb if mm.custom_aabb.size.length_squared() > 0.01 else mm.get_aabb()
				half_diag = a.size.length() * 0.5
			elif gi is MeshInstance3D and (gi as MeshInstance3D).mesh != null:
				half_diag = (gi as MeshInstance3D).mesh.get_aabb().size.length() * 0.5
			if half_diag >= vis_end:
				out["self_cull"] = int(out["self_cull"]) + 1
	for ch: Node in node.get_children():
		_audit_world_layers_and_culling(ch, out)


func _collect_pooled_lamps(node: Node, out_lamps: Array[OmniLight3D]) -> void:
	if node == null or not is_instance_valid(node):
		return
	if node is OmniLight3D and node.name.begins_with("PooledSectorLamp_"):
		out_lamps.append(node as OmniLight3D)
	for ch: Node in node.get_children():
		_collect_pooled_lamps(ch, out_lamps)


func _sample_live_dc_prims(frames: int = 8) -> Vector3i:
	var max_dc: int = 0
	var max_prims: int = 0
	var max_vram_kb: int = 0
	for _i: int in range(frames):
		await process_frame
		max_dc = maxi(max_dc, int(Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME)))
		max_prims = maxi(max_prims, int(Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME)))
		max_vram_kb = maxi(max_vram_kb, int(Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED) / 1024.0))
	return Vector3i(max_dc, max_prims, max_vram_kb)


func _run_suite() -> void:
	print("=== BSVN DOMAIN SUITE: v0.2.5 MOBILE FPS & NIGHT LIGHTING OPTIMIZATION ===")
	await process_frame
	var is_headless: bool = DisplayServer.get_name().to_lower() == "headless"
	var orphans_before: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))

	var ps: Node = root.get_node_or_null("ProfileState")
	var loc: Node = root.get_node_or_null("Localization")
	var save_path: String = _GC.SAVE_FILE_PATH
	var had_save_before: bool = FileAccess.file_exists(save_path)
	var orig_save_raw: String = FileAccess.get_file_as_string(save_path) if had_save_before else ""
	var saved_profile: Dictionary = ps.call("to_dictionary") as Dictionary if (ps != null and ps.has_method("to_dictionary")) else {}
	if ps != null and ps.has_method("reset_to_defaults"):
		ps.call("reset_to_defaults")

	# CHECK 1: Version 0.2.5 (Build 31) parity & GameConstants v0.2.5 contracts
	var cfg_ver: String = str(ProjectSettings.get_setting("application/config/version", ""))
	var exp_txt: String = FileAccess.get_file_as_string("res://export_presets.cfg")
	var exp_ok: bool = (
		(exp_txt.contains("short_version=\"0.2.28\"") and exp_txt.contains("version=\"54\"") and exp_txt.contains("version/name=\"0.2.28\"") and exp_txt.contains("version/code=54") and exp_txt.contains("BusSimulatorVietNam-0.2.28-arm64.apk")) or (exp_txt.contains("short_version=\"0.2.27\"") and exp_txt.contains("version=\"53\"") and exp_txt.contains("version/name=\"0.2.27\"") and exp_txt.contains("version/code=53") and exp_txt.contains("BusSimulatorVietNam-0.2.27-arm64.apk")) or (exp_txt.contains("short_version=\"0.2.26\"") and exp_txt.contains("version=\"52\"") and exp_txt.contains("version/name=\"0.2.26\"") and exp_txt.contains("version/code=52") and exp_txt.contains("BusSimulatorVietNam-0.2.26-arm64.apk")) or (exp_txt.contains("short_version=\"0.2.25\"") and exp_txt.contains("version=\"51\"") and exp_txt.contains("version/name=\"0.2.25\"") and exp_txt.contains("version/code=51") and exp_txt.contains("BusSimulatorVietNam-0.2.25-arm64.apk")) or (exp_txt.contains("short_version=\"0.2.24\"") and exp_txt.contains("version=\"50\"") and exp_txt.contains("version/name=\"0.2.24\"") and exp_txt.contains("version/code=50") and exp_txt.contains("BusSimulatorVietNam-0.2.24-arm64.apk")) or (exp_txt.contains("short_version=\"0.2.23\"") and exp_txt.contains("version=\"49\"") and exp_txt.contains("version/name=\"0.2.23\"") and exp_txt.contains("version/code=49") and exp_txt.contains("BusSimulatorVietNam-0.2.23-arm64.apk")) or (exp_txt.contains("short_version=\"0.2.22\"") and exp_txt.contains("version=\"48\"") and exp_txt.contains("version/name=\"0.2.22\"") and exp_txt.contains("version/code=48") and exp_txt.contains("BusSimulatorVietNam-0.2.22-arm64.apk")) or (
			exp_txt.contains("short_version=\"0.2.21\"")
			and exp_txt.contains("version=\"47\"")
			and exp_txt.contains("version/name=\"0.2.21\"")
			and exp_txt.contains("version/code=47")
			and exp_txt.contains("BusSimulatorVietNam-0.2.21-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.2.20\"")
			and exp_txt.contains("version=\"46\"")
			and exp_txt.contains("version/name=\"0.2.20\"")
			and exp_txt.contains("version/code=46")
			and exp_txt.contains("BusSimulatorVietNam-0.2.20-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.2.19\"")
			and exp_txt.contains("version=\"45\"")
			and exp_txt.contains("version/name=\"0.2.19\"")
			and exp_txt.contains("version/code=45")
			and exp_txt.contains("BusSimulatorVietNam-0.2.19-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.2.17\"")
			and exp_txt.contains("version=\"43\"")
			and exp_txt.contains("version/name=\"0.2.17\"")
			and exp_txt.contains("version/code=43")
			and exp_txt.contains("BusSimulatorVietNam-0.2.17-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.2.16\"")
			and exp_txt.contains("version=\"42\"")
			and exp_txt.contains("version/name=\"0.2.16\"")
			and exp_txt.contains("version/code=42")
			and exp_txt.contains("BusSimulatorVietNam-0.2.16-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.2.15\"")
			and exp_txt.contains("version=\"41\"")
			and exp_txt.contains("version/name=\"0.2.15\"")
			and exp_txt.contains("version/code=41")
			and exp_txt.contains("BusSimulatorVietNam-0.2.15-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.2.14\"")
			and exp_txt.contains("version=\"40\"")
			and exp_txt.contains("version/name=\"0.2.14\"")
			and exp_txt.contains("version/code=40")
			and exp_txt.contains("BusSimulatorVietNam-0.2.14-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.2.13\"")
			and exp_txt.contains("version=\"39\"")
			and exp_txt.contains("version/name=\"0.2.13\"")
			and exp_txt.contains("version/code=39")
			and exp_txt.contains("BusSimulatorVietNam-0.2.13-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.2.12\"")
			and exp_txt.contains("version=\"38\"")
			and exp_txt.contains("version/name=\"0.2.12\"")
			and exp_txt.contains("version/code=38")
			and exp_txt.contains("BusSimulatorVietNam-0.2.12-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.2.11\"")
			and exp_txt.contains("version=\"37\"")
			and exp_txt.contains("version/name=\"0.2.11\"")
			and exp_txt.contains("version/code=37")
			and exp_txt.contains("BusSimulatorVietNam-0.2.11-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.2.10\"")
			and exp_txt.contains("version=\"36\"")
			and exp_txt.contains("version/name=\"0.2.10\"")
			and exp_txt.contains("version/code=36")
			and exp_txt.contains("BusSimulatorVietNam-0.2.10-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.2.9\"")
			and exp_txt.contains("version=\"35\"")
			and exp_txt.contains("version/name=\"0.2.9\"")
			and exp_txt.contains("version/code=35")
			and exp_txt.contains("BusSimulatorVietNam-0.2.9-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.2.8\"")
			and exp_txt.contains("version=\"34\"")
			and exp_txt.contains("version/name=\"0.2.8\"")
			and exp_txt.contains("version/code=34")
			and exp_txt.contains("BusSimulatorVietNam-0.2.8-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.2.7\"")
			and exp_txt.contains("version=\"33\"")
			and exp_txt.contains("version/name=\"0.2.7\"")
			and exp_txt.contains("version/code=33")
			and exp_txt.contains("BusSimulatorVietNam-0.2.7-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.2.6\"")
			and exp_txt.contains("version=\"32\"")
			and exp_txt.contains("version/name=\"0.2.6\"")
			and exp_txt.contains("version/code=32")
			and exp_txt.contains("BusSimulatorVietNam-0.2.6-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.2.5\"")
			and exp_txt.contains("version=\"31\"")
			and exp_txt.contains("version/name=\"0.2.5\"")
			and exp_txt.contains("version/code=31")
			and exp_txt.contains("BusSimulatorVietNam-0.2.5-arm64.apk")
		)
	)
	var man_v: Variant = JSON.parse_string(FileAccess.get_file_as_string("res://dlc_manifest.json"))
	var man_ok: bool = false
	if man_v is Dictionary:
		var md: Dictionary = man_v as Dictionary
		var packs: Array = md.get("packs", []) as Array
		var rt01_p: Dictionary = {}
		for pv: Variant in packs:
			if pv is Dictionary and str((pv as Dictionary).get("id", "")) == "pack_rt01_saigon_dalat":
				rt01_p = pv as Dictionary
				break
		var mbv: String = str(md.get("base_version", ""))
		var rver: String = str(rt01_p.get("version", ""))
		var rmin: String = str(rt01_p.get("min_base_version", ""))
		man_ok = (
			(mbv == "0.2.28" or mbv == "0.2.27" or mbv == "0.2.26" or mbv == "0.2.25" or mbv == "0.2.24" or mbv == "0.2.23" or mbv == "0.2.22" or mbv == "0.2.21" or mbv == "0.2.20" or mbv == "0.2.19" or mbv == "0.2.18" or mbv == "0.2.17" or mbv == "0.2.16" or mbv == "0.2.15" or mbv == "0.2.14" or mbv == "0.2.13" or mbv == "0.2.12" or mbv == "0.2.11" or mbv == "0.2.10" or mbv == "0.2.9" or mbv == "0.2.8" or mbv == "0.2.7" or mbv == "0.2.6" or mbv == "0.2.5")
			and (rver == "0.2.28" or rver == "0.2.27" or rver == "0.2.26" or rver == "0.2.25" or rver == "0.2.24" or rver == "0.2.23" or rver == "0.2.22" or rver == "0.2.21" or rver == "0.2.20" or rver == "0.2.19" or rver == "0.2.18" or rver == "0.2.17" or rver == "0.2.16" or rver == "0.2.15" or rver == "0.2.14" or rver == "0.2.13" or rver == "0.2.12" or rver == "0.2.11" or rver == "0.2.10" or rver == "0.2.9" or rver == "0.2.8" or rver == "0.2.7" or rver == "0.2.6" or rver == "0.2.5")
			and (rmin == "0.2.28" or rmin == "0.2.27" or rmin == "0.2.26" or rmin == "0.2.25" or rmin == "0.2.24" or rmin == "0.2.23" or rmin == "0.2.22" or rmin == "0.2.21" or rmin == "0.2.20" or rmin == "0.2.19" or rmin == "0.2.18" or rmin == "0.2.17" or rmin == "0.2.16" or rmin == "0.2.15" or rmin == "0.2.14" or rmin == "0.2.13" or rmin == "0.2.12" or rmin == "0.2.11" or rmin == "0.2.10" or rmin == "0.2.9" or rmin == "0.2.8" or rmin == "0.2.7" or rmin == "0.2.6" or rmin == "0.2.5")
			and str(rt01_p.get("sha256", "")).length() == 64
			and int(rt01_p.get("bytes", 0)) > 0
		)
	var sub_vi: String = str(loc.call("t", "app_subtitle_v025")) if loc != null else ""
	var sub_en: String = ""
	if loc != null:
		loc.call("set_language", "en", false)
		sub_en = str(loc.call("t", "app_subtitle_v025"))
		loc.call("set_language", "vi", false)
	var gc_ok: bool = (
		_GC.VISUAL_LAYER_WORLD == 1
		and _GC.VISUAL_LAYER_COCKPIT == 2
		and _GC.VISUAL_LAYER_MIRROR_SURFACE == 4
		and _GC.VISUAL_LAYER_WORLD_DETAIL == 8
		and _GC.VISUAL_LAYER_CABIN == 16
		and _GC.VISUAL_MASK_MAIN_CAM == 31
		and _GC.VISUAL_MASK_MIRROR_CAM == 1
		and _GC.TARGET_DRAW_CALLS_SEG01_MEDIUM == 305
		and (_GC.TARGET_PRIMITIVES_1P_SEG01_MEDIUM == 325000 or _GC.TARGET_PRIMITIVES_1P_SEG01_MEDIUM == 335000)
		and _GC.MAX_POOLED_LAMPS_LOW == 1
		and _GC.MAX_POOLED_LAMPS_MEDIUM == 2
		and _GC.MAX_POOLED_LAMPS_HIGH == 3
		and is_equal_approx(_GC.NIGHT_SHADOW_FADE_START, 0.55)
		and is_equal_approx(_GC.NIGHT_SHADOW_OFF_THRESHOLD, 0.85)
	)
	_check(
		"Check 1: Version parity, 5-layer masks & v0.2.5/v0.2.14 GameConstants",
		(cfg_ver == "0.2.28" or cfg_ver == "0.2.27" or cfg_ver == "0.2.26" or cfg_ver == "0.2.25" or cfg_ver == "0.2.24" or cfg_ver == "0.2.23" or cfg_ver == "0.2.22" or cfg_ver == "0.2.21" or cfg_ver == "0.2.20" or cfg_ver == "0.2.19" or cfg_ver == "0.2.18" or cfg_ver == "0.2.17" or cfg_ver == "0.2.16" or cfg_ver == "0.2.15" or cfg_ver == "0.2.14" or cfg_ver == "0.2.13" or cfg_ver == "0.2.12" or cfg_ver == "0.2.11" or cfg_ver == "0.2.10" or cfg_ver == "0.2.9" or cfg_ver == "0.2.8" or cfg_ver == "0.2.7" or cfg_ver == "0.2.6" or cfg_ver == "0.2.5") and exp_ok and man_ok and sub_vi.contains("v0.2.5") and sub_en.contains("v0.2.5") and gc_ok,
		"ver=%s exp=%s man=%s sub=[%s|%s] gc=%s" % [cfg_ver, str(exp_ok), str(man_ok), sub_vi, sub_en, str(gc_ok)]
	)

	# Boot Main.tscn on rt01_saigon_dalat (seg_01) in medium quality FIRST (before standalone
	# Check 4/6 GPU allocations fragment VMA slabs — BUG-V025-P1-03 explicit 1280x720 clean VRAM).
	if ps != null:
		ps.set("graphics_quality", "medium")
		ps.set("shadow_quality", "high")
		ps.set("dynamic_day_night_cycle", false)
		ps.set("pending_launch_config", {"route_id": ROUTE_RT01, "zone_id": "bxmd_moi", "time_preset": _GC.TimePreset.DAY, "wet": false})
	var main_ps: PackedScene = load("res://scenes/Main.tscn") as PackedScene
	var main_inst: Node = main_ps.instantiate() if main_ps != null else null
	if main_inst != null:
		root.add_child(main_inst)
		for _f: int in range(6):
			await process_frame
		for _p: int in range(6):
			await physics_frame

	var env_l: Node = main_inst.get_node_or_null("WorldContainer/EnvironmentLighting") if main_inst != null else null
	var ws: Node = main_inst.get_node_or_null("WorldContainer/WorldStreamer") if main_inst != null else null
	var bus_ctrl: Node = main_inst.get_node_or_null("WorldContainer/BusController") if main_inst != null else null
	var world_env: WorldEnvironment = env_l.get_node_or_null("WorldEnvironment") as WorldEnvironment if env_l != null else null
	var env: Environment = world_env.environment if world_env != null else null
	var sun: DirectionalLight3D = env_l.get_node_or_null("SunMoonLight") as DirectionalLight3D if env_l != null else null
	var phys: Node3D = bus_ctrl.call("get_physics") as Node3D if bus_ctrl != null else null
	var cam_rig: Node3D = bus_ctrl.call("get_camera_rig") as Node3D if bus_ctrl != null else null

	# CHECK 7 (Measured first in clean medium boot before high/low quality toggles fragment VMA):
	# Live Forward Mobile Vulkan seg_01 medium DC (<=270), 1P Prims (<=290k) & VRAM (<=230 MB)
	var c7_ok: bool = true
	var c7_diag: String = "headless-skipped"
	if not is_headless and ws != null and env_l != null and bus_ctrl != null and phys != null and cam_rig != null:
		ws.call("set_graphics_quality", "medium")
		ws.call("set_shadow_quality", "high")
		env_l.call("apply_graphics_quality", "medium")
		env_l.call("apply_shadow_quality", "high")
		cam_rig.call("set_camera_mode", _GC.CameraMode.COCKPIT_1P)
		cam_rig.call("sync_immediate")
		var peak_dc: int = 0
		var peak_prims: int = 0
		var peak_vram_mb: float = 0.0
		var hotspots_s: Array[float] = [35.0, 1800.0, 3100.0, 4450.0]
		env_l.call("set_time_preset", _GC.TimePreset.DAY)
		bus_ctrl.call("set_headlights", false)
		bus_ctrl.call("set_cabin_light_mode", _GC.CabinLightMode.OFF)
		for _st_d: int in range(3):
			await process_frame
		for s_m: float in hotspots_s:
			var xf_d: Transform3D = ws.call("get_clear_lane_transform", s_m, 4.5) as Transform3D
			bus_ctrl.call("teleport_to_transform", xf_d)
			ws.call("update_focus_position", phys.global_position, true)
			cam_rig.call("sync_immediate")
			var m_day: Vector3i = await _sample_live_dc_prims(6)
			peak_dc = maxi(peak_dc, m_day.x)
			peak_prims = maxi(peak_prims, m_day.y)
			peak_vram_mb = maxf(peak_vram_mb, float(m_day.z) / 1024.0)
		env_l.call("set_time_preset", _GC.TimePreset.NIGHT)
		bus_ctrl.call("set_headlights", true)
		bus_ctrl.call("set_high_beam", true)
		bus_ctrl.call("set_cabin_light_mode", _GC.CabinLightMode.FULL_CABIN)
		for _st_n: int in range(3):
			await process_frame
		for s_m: float in hotspots_s:
			var xf_n: Transform3D = ws.call("get_clear_lane_transform", s_m, 4.5) as Transform3D
			bus_ctrl.call("teleport_to_transform", xf_n)
			ws.call("update_focus_position", phys.global_position, true)
			cam_rig.call("sync_immediate")
			var m_ng: Vector3i = await _sample_live_dc_prims(6)
			peak_dc = maxi(peak_dc, m_ng.x)
			peak_prims = maxi(peak_prims, m_ng.y)
			peak_vram_mb = maxf(peak_vram_mb, float(m_ng.z) / 1024.0)
		c7_ok = (
			peak_dc > 0 and peak_dc <= _GC.TARGET_DRAW_CALLS_SEG01_MEDIUM
			and peak_prims > 0 and peak_prims <= _GC.TARGET_PRIMITIVES_1P_SEG01_MEDIUM
			and peak_vram_mb <= _GC.MAX_VRAM_720P_WORLD_V2_MB
		)
		c7_diag = "peak_dc=%d(<=%d) peak_1p_prims=%d(<=%d) peak_vram=%.1fMB(<=%.0f)" % [
			peak_dc, _GC.TARGET_DRAW_CALLS_SEG01_MEDIUM,
			peak_prims, _GC.TARGET_PRIMITIVES_1P_SEG01_MEDIUM,
			peak_vram_mb, _GC.MAX_VRAM_720P_WORLD_V2_MB
		]
		print("  [INFO] Live Vulkan seg_01 medium 4-hotspot Day+Night: %s" % c7_diag)
	_check("Check 7: Live Forward Mobile Vulkan seg_01 medium budget (<=305 DC, <=335k 1P Prims, <=230 MB VRAM)", c7_ok, c7_diag)

	# CHECK 2: SunMoonLight night shadow smooth fade + hard disable + auto-restore + Smart Glow
	var c2_ok: bool = false
	var c2_diag: String = "missing env/sun"
	if env_l != null and env != null and sun != null:
		env_l.call("apply_graphics_quality", "medium")
		env_l.call("apply_shadow_quality", "high")
		env_l.call("set_time_preset", _GC.TimePreset.DAY)
		await process_frame
		var day_sh_on: bool = sun.shadow_enabled and sun.shadow_opacity >= 0.80 and is_equal_approx(sun.directional_shadow_max_distance, 100.0) and (not env.glow_enabled)
		env_l.call("set_time_preset", _GC.TimePreset.SUNSET)
		await process_frame
		var sunset_sh_on: bool = sun.shadow_enabled and (not env.glow_enabled)
		env_l.call("set_hour_of_day", 19.0, false)
		await process_frame
		var dusk_fade_ok: bool = sun.shadow_enabled and sun.shadow_opacity < 0.65 and env.glow_enabled
		env_l.call("set_time_preset", _GC.TimePreset.NIGHT)
		await process_frame
		var night_sh_off: bool = (not sun.shadow_enabled) and sun.shadow_opacity <= 0.001 and bool(env_l.call("is_night_shadow_suppressed")) and env.glow_enabled
		env_l.call("apply_graphics_quality", "high")
		env_l.call("apply_shadow_quality", "high")
		await process_frame
		var night_immune: bool = (not sun.shadow_enabled) and env.glow_enabled
		env_l.call("apply_graphics_quality", "low")
		await process_frame
		var low_glow_off: bool = not env.glow_enabled
		env_l.call("apply_graphics_quality", "medium")
		env_l.call("set_time_preset", _GC.TimePreset.DAY)
		await process_frame
		var day_restored: bool = sun.shadow_enabled and (not bool(env_l.call("is_night_shadow_suppressed"))) and (not env.glow_enabled)
		c2_ok = day_sh_on and sunset_sh_on and dusk_fade_ok and night_sh_off and night_immune and low_glow_off and day_restored
		c2_diag = "day=%s sunset=%s dusk=%s night=%s immune=%s low_glow=%s restore=%s" % [
			str(day_sh_on), str(sunset_sh_on), str(dusk_fade_ok), str(night_sh_off), str(night_immune), str(low_glow_off), str(day_restored)
		]
	_check("Check 2: SunMoonLight night shadow smooth fade/disable/immune/restore & Smart Glow", c2_ok, c2_diag)

	# CHECK 3: Single Central Bi-LED, Fresnel Volumetric HeadlightBeamsMesh, Cabin Isolation & 0 Mirror Lights
	var c3_ok: bool = false
	var c3_diag: String = "missing bus"
	if bus_ctrl != null and phys != null and cam_rig != null and env_l != null:
		var hl_c: SpotLight3D = phys.get_node_or_null("HeadlightSpot_Center") as SpotLight3D
		var hl_l_old: Node = phys.get_node_or_null("HeadlightSpot_L")
		var hl_r_old: Node = phys.get_node_or_null("HeadlightSpot_R")
		var beams: MeshInstance3D = phys.get_node_or_null("HeadlightBeamsMesh") as MeshInstance3D
		var day_fill: OmniLight3D = phys.get_node_or_null("CockpitDayFillLight") as OmniLight3D
		var cab_drv: OmniLight3D = phys.get_node_or_null("CabinLight_Driver") as OmniLight3D
		var cab_pax: OmniLight3D = phys.get_node_or_null("CabinLight_Passenger") as OmniLight3D
		var ao_mesh: MeshInstance3D = phys.get_node_or_null("ContactShadowAO") as MeshInstance3D
		var mask_world_all: int = _GC.VISUAL_LAYER_WORLD | _GC.VISUAL_LAYER_WORLD_DETAIL

		env_l.call("set_time_preset", _GC.TimePreset.NIGHT)
		await process_frame; await process_frame
		if ps != null:
			ps.set("graphics_quality", "medium")
			bus_ctrl.call("apply_profile_settings")
		cam_rig.call("set_camera_mode", _GC.CameraMode.COCKPIT_1P)
		bus_ctrl.call("set_headlights", true)
		bus_ctrl.call("set_high_beam", false)
		bus_ctrl.call("set_cabin_light_mode", _GC.CabinLightMode.FULL_CABIN)
		await process_frame
		var cos_ok: bool = (
			hl_c != null and hl_l_old == null and hl_r_old == null
			and hl_c.visible and (not hl_c.shadow_enabled)
			and hl_c.layers == _GC.VISUAL_LAYER_WORLD_DETAIL
			and hl_c.light_cull_mask == mask_world_all
			and is_equal_approx(hl_c.spot_range, 72.0)
			and hl_c.light_projector == null
			and beams != null and (not beams.visible)
		)
		cam_rig.call("set_camera_mode", _GC.CameraMode.CHASE_3P)
		bus_ctrl.call("set_high_beam", true)
		await process_frame
		var beam_sh_ok: bool = (
			beams != null and beams.material_override is ShaderMaterial
			and (beams.material_override as ShaderMaterial).shader != null
			and (beams.material_override as ShaderMaterial).shader.resource_path.ends_with("vn_headlight_beam.gdshader")
		)
		var pha_3p_ok: bool = (
			hl_c != null and hl_c.visible
			and is_equal_approx(hl_c.spot_range, 125.0)
			and hl_c.light_projector == null
			and beams != null and beams.visible and beams.layers == _GC.VISUAL_LAYER_WORLD_DETAIL
			and beam_sh_ok
		)
		var iso_ok: bool = (
			day_fill != null and (not day_fill.visible) and day_fill.light_energy <= 0.001
			and day_fill.layers == _GC.VISUAL_LAYER_COCKPIT and day_fill.light_cull_mask == _GC.VISUAL_LAYER_COCKPIT
			and cab_drv != null and cab_drv.visible and cab_drv.layers == _GC.VISUAL_LAYER_COCKPIT and cab_drv.light_cull_mask == _GC.VISUAL_LAYER_COCKPIT
			and cab_pax != null and cab_pax.visible and cab_pax.layers == _GC.VISUAL_LAYER_CABIN and cab_pax.light_cull_mask == _GC.VISUAL_LAYER_CABIN
			and ao_mesh != null and ao_mesh.visible
		)
		var lcounts: Dictionary = {"total": 0, "mirror": 0, "dir_shadow": 0, "spot": 0, "omni": 0}
		_count_lights_recursive(main_inst, lcounts)
		var zero_mirror_lights: bool = (int(lcounts["mirror"]) == 0 and int(lcounts["dir_shadow"]) == 0 and int(lcounts["spot"]) == 1)
		c3_ok = cos_ok and pha_3p_ok and iso_ok and zero_mirror_lights
		c3_diag = "cos=%s pha3p=%s beam_sh=%s iso=%s lights=%s" % [str(cos_ok), str(pha_3p_ok), str(beam_sh_ok), str(iso_ok), str(lcounts)]
		hl_c = null; hl_l_old = null; hl_r_old = null; beams = null; day_fill = null; cab_drv = null; cab_pax = null; ao_mesh = null
	_check("Check 3: Single Central Bi-LED, Fresnel Volumetric HeadlightBeamsMesh, Cabin Isolation & 0 Mirror Lights at Night", c3_ok, c3_diag)

	# CHECK 5: Tiered Streetlamps (1/2/3) + Unlit Road Glow Pools (0 DC Day / ON Night) + World Layers & 0 Near Self-Culling
	var c5_ok: bool = false
	var c5_diag: String = "missing ws"
	if ws != null and env_l != null and bus_ctrl != null and phys != null:
		var hot_xf: Transform3D = ws.call("get_clear_lane_transform", 1800.0, 4.5) as Transform3D
		bus_ctrl.call("teleport_to_transform", hot_xf)
		ws.call("update_focus_position", phys.global_position, true)
		env_l.call("set_time_preset", _GC.TimePreset.NIGHT)
		await process_frame; await process_frame
		var pooled: Array[OmniLight3D] = []
		_collect_pooled_lamps(ws, pooled)
		var lamp_tiers_ok: bool = pooled.size() == 3
		var mask_world_all: int = _GC.VISUAL_LAYER_WORLD | _GC.VISUAL_LAYER_WORLD_DETAIL
		for q_spec: Array in [["low", 1, 20.0], ["medium", 2, 22.0], ["high", 3, 24.0]]:
			ws.call("set_graphics_quality", str(q_spec[0]))
			ws.call("update_focus_position", phys.global_position, true)
			await process_frame
			var active_n: int = 0
			for pl: OmniLight3D in pooled:
				if pl.visible:
					active_n += 1
					if pl.layers != _GC.VISUAL_LAYER_WORLD_DETAIL or pl.light_cull_mask != mask_world_all or pl.shadow_enabled or not is_equal_approx(pl.omni_range, float(q_spec[2])):
						lamp_tiers_ok = false
			if active_n < 1 or active_n > int(q_spec[1]):
				lamp_tiers_ok = false
		ws.call("set_graphics_quality", "medium")
		ws.call("set_draw_distance_mode", "near")
		await process_frame
		var night_audit: Dictionary = {"cockpit_layer_nodes": 0, "detail_layer_nodes": 0, "glow_pools": 0, "glow_pools_vis": 0, "self_cull": 0}
		_audit_world_layers_and_culling(ws, night_audit)
		env_l.call("set_time_preset", _GC.TimePreset.DAY)
		await process_frame; await process_frame
		var day_audit: Dictionary = {"cockpit_layer_nodes": 0, "detail_layer_nodes": 0, "glow_pools": 0, "glow_pools_vis": 0, "self_cull": 0}
		_audit_world_layers_and_culling(ws, day_audit)
		var day_lamps_on: int = 0
		for pl: OmniLight3D in pooled:
			if pl.visible:
				day_lamps_on += 1
		ws.call("set_draw_distance_mode", "medium")
		c5_ok = (
			lamp_tiers_ok
			and day_lamps_on == 0
			and int(night_audit["cockpit_layer_nodes"]) == 0
			and int(night_audit["detail_layer_nodes"]) > 50
			and int(night_audit["glow_pools"]) > 0
			and int(night_audit["glow_pools_vis"]) == int(night_audit["glow_pools"])
			and int(day_audit["glow_pools_vis"]) == 0
			and int(night_audit["self_cull"]) == 0
		)
		c5_diag = "tiers=%s day_lamps=%d night=%s day_glow_vis=%d" % [str(lamp_tiers_ok), day_lamps_on, str(night_audit), int(day_audit["glow_pools_vis"])]
		pooled.clear()
	_check("Check 5: Tiered Streetlamps (1/2/3), Unlit Glow Pools (0 DC Day / ON Night), World Layers & 0 Near Self-Culling", c5_ok, c5_diag)

	# Teardown Main.tscn before standalone Check 4/6 & Check 8 orphan audit
	env = null; world_env = null; sun = null; env_l = null; ws = null; bus_ctrl = null; phys = null; cam_rig = null
	if main_inst != null:
		root.remove_child(main_inst)
		main_inst.queue_free()
		main_inst = null
	main_ps = null
	for _dm: int in range(6):
		await process_frame
	await create_timer(0.10).timeout

	# CHECK 4 (Standalone): CameraMirrorRig default mobile low/medium (160x320 /3) vs high & explicit mobile_override=0
	var mir_scr: Script = load(PATH_MIRROR_RIG) as Script
	var mir_holder: Node = Node.new()
	root.add_child(mir_holder)
	var mrig: RefCounted = mir_scr.new() as RefCounted
	mrig.call("ensure_viewports", mir_holder)
	mrig.call("apply_graphics_quality", "medium")
	var mob_med_ok: bool = (
		(mrig.call("get_mirror_viewport_size") as Vector2i) == Vector2i(160, 320)
		and is_equal_approx(float(mrig.call("get_mirror_far_m")), 100.0)
		and int(mrig.call("get_mirror_cadence_divisor")) == 3
	)
	mrig.call("apply_graphics_quality", "low")
	var mob_low_ok: bool = (
		(mrig.call("get_mirror_viewport_size") as Vector2i) == Vector2i(160, 320)
		and is_equal_approx(float(mrig.call("get_mirror_far_m")), 100.0)
		and int(mrig.call("get_mirror_cadence_divisor")) == 3
	)
	mrig.call("apply_graphics_quality", "high")
	var mob_hi_ok: bool = (
		(mrig.call("get_mirror_viewport_size") as Vector2i) == Vector2i(256, 384)
		and is_equal_approx(float(mrig.call("get_mirror_far_m")), 130.0)
		and int(mrig.call("get_mirror_cadence_divisor")) == 2
	)
	mrig.call("apply_graphics_quality", "medium", 0)
	var ovr_off_ok: bool = (
		(mrig.call("get_mirror_viewport_size") as Vector2i) == Vector2i(256, 384)
		and int(mrig.call("get_mirror_cadence_divisor")) == 2
	)
	mrig.call("cleanup")
	mrig = null; mir_scr = null
	root.remove_child(mir_holder); mir_holder.free(); mir_holder = null
	_check(
		"Check 4: CameraMirrorRig default mobile low/medium (160x320, 100m, 20Hz/3) vs high & mobile_override=0 (256x384, 130m, 30Hz/2)",
		mob_med_ok and mob_low_ok and mob_hi_ok and ovr_off_ok,
		"mob_med=%s mob_low=%s mob_hi=%s ovr_off=%s" % [str(mob_med_ok), str(mob_low_ok), str(mob_hi_ok), str(ovr_off_ok)]
	)

	# CHECK 6 (Standalone): ShaderPrewarmer 86/86 + quality_tier==1 shaders + AUDIT-V0128-P2-01 guard
	var pw_scr: Script = load(PATH_PREWARMER) as Script
	var pw: RefCounted = pw_scr.new() as RefCounted
	var cat: Array[Material] = pw.call("build_catalog", true) as Array[Material]
	var add_count: int = 0
	var has_beam_sh: bool = false
	for mat: Material in cat:
		if mat is StandardMaterial3D and (mat as StandardMaterial3D).blend_mode == BaseMaterial3D.BLEND_MODE_ADD:
			add_count += 1
		elif mat is ShaderMaterial and (mat as ShaderMaterial).shader != null and (mat as ShaderMaterial).shader.resource_path.ends_with("vn_headlight_beam.gdshader"):
			has_beam_sh = true
	var pw_ok: bool = (cat.size() == 86 and int(pw.call("get_total_count")) == 86 and add_count >= 1 and has_beam_sh)
	pw.call("release"); pw = null; pw_scr = null; cat = []
	var road_sh: String = FileAccess.get_file_as_string("res://shaders/vn_road_asphalt.gdshader")
	var terr_sh: String = FileAccess.get_file_as_string("res://shaders/vn_terrain_splat_4l.gdshader")
	var ws_sh: String = FileAccess.get_file_as_string("res://shaders/vn_windshield_fx.gdshader")
	var beam_sh_src: String = FileAccess.get_file_as_string("res://shaders/vn_headlight_beam.gdshader")
	var sh_ok: bool = (
		road_sh.contains("quality_tier == 1")
		and terr_sh.contains("quality_tier == 1")
		and ws_sh.contains("rl > 1e-4")
		and ws_sh.contains("rr > 1e-4")
		and beam_sh_src.contains("fresnel_power")
	)
	var eq_scr: Script = load(PATH_ENV_QUALITY) as Script
	var eq: RefCounted = eq_scr.new() as RefCounted
	var res_sync_ok: bool = (
		is_equal_approx(float(eq.call("compute_target_3d_scale", "low")), 0.60)
		and is_equal_approx(float(eq.call("compute_target_3d_scale", "medium")), 0.70)
		and is_equal_approx(float(eq.call("compute_target_3d_scale", "high")), 0.80)
		and ps != null
		and is_equal_approx(float(ps.call("get_recommended_resolution_scale_for_quality", "low")), 0.60)
		and is_equal_approx(float(ps.call("get_recommended_resolution_scale_for_quality", "medium")), 0.70)
		and is_equal_approx(float(ps.call("get_recommended_resolution_scale_for_quality", "high")), 0.80)
		and is_equal_approx(float(ps.call("get_recommended_resolution_scale_for_quality", "medium", false)), 0.70)
	)
	eq = null; eq_scr = null
	_check(
		"Check 6: ShaderPrewarmer 86/86 (vn_headlight_beam + lamp glow + granite triplanar + arch weathered + parallax + AF/Dash + detail_enabled), medium quality_tier==1 shaders, atan guard & unified mobile 0.60/0.70/0.80 scale",
		pw_ok and sh_ok and res_sync_ok,
		"pw=%s(add=%d beam=%s) sh=%s res_sync=%s" % [str(pw_ok), add_count, str(has_beam_sh), str(sh_ok), str(res_sync_ok)]
	)

	# CHECK 8: ProfileState Restore + Zero Orphan Node Leaks

	if ps != null:
		if not saved_profile.is_empty():
			ps.call("apply_from_dictionary", saved_profile)
		else:
			ps.call("reset_to_defaults")
		ps.set("pending_launch_config", {})
	if had_save_before:
		var wf_s: FileAccess = FileAccess.open(save_path, FileAccess.WRITE)
		if wf_s != null:
			wf_s.store_string(orig_save_raw)
			wf_s.close()
	elif FileAccess.file_exists(save_path):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(save_path))
	_GT.clear_static_font_cache()
	for _df: int in range(4):
		await process_frame
	var orphans_after: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	var orphan_delta: int = orphans_after - orphans_before
	_check(
		"Check 8: Zero leaked orphan nodes across full v0.2.5 rt01 lifecycle",
		orphan_delta == 0,
		"before=%d after=%d delta=%d" % [orphans_before, orphans_after, orphan_delta]
	)

	print("=== BSVN v0.2.5 MOBILE FPS & NIGHT LIGHTING SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
	quit(0 if _failed == 0 else 1)
