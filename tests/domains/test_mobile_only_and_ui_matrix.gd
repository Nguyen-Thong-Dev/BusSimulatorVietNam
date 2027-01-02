extends SceneTree

# Domain Suite [44/44]: 100% Mobile-Only Runtime Unification, MobileSafeArea & 4-Aspect UI Matrix
# Locks:
#   Check 1: 100% Mobile-Only defaults & scale unification (project.godot, ProfileState, ProfileSerializer,
#            EnvQualityAA, CameraMirrorRig, Garage3DTurntable).
#   Check 2: MobileSafeArea presets, custom clamping, non-finite sanitization & clear lifecycle.
#   Check 3: AUDIT-V0125-P2-02 clearance/symmetry lock + 4-aspect Mobile HUD Matrix (16 states, 0 overlaps, 0 OOB).
#   Check 4: SCEN-v0.1.25-P2-01 brake pedal top/hit-slop vs 3D Btn_Retarder (1246, 543) & hs=1.00 brake_h==148.
#   Check 5: UI-FULLMAP-LABELS-P2 HudFullRouteMap on rt00 + dense 20-POI cluster at 0.6x & 1.8x across 4 aspects.
#   Check 6: Clean teardown & 0 leaked orphan nodes.

const _GC := preload("res://core/GameConstants.gd")
const _GT := preload("res://ui/GameTheme.gd")
const _MSA := preload("res://core/MobileSafeArea.gd")

const PATH_ENV_AA: String = "res://world/env/EnvQualityAA.gd"
const PATH_MIRROR_RIG: String = "res://gameplay/camera/CameraMirrorRig.gd"
const PATH_GARAGE_TT: String = "res://ui/menu/Garage3DTurntable.gd"
const PATH_HUD_LAYOUT: String = "res://ui/hud/HudLayout.gd"
const PATH_HUD_PEDALS: String = "res://ui/hud/HudPedalsGearbox.gd"
const PATH_HUD_TOP: String = "res://ui/hud/HudTopCluster.gd"
const PATH_FULL_MAP: String = "res://ui/hud/HudFullRouteMap.gd"

const ASPECT_PRESETS: Array[Dictionary] = [
	{"name": "iphone_195_9", "vp": Vector2i(1560, 720), "preset": "iphone_195_9"},
	{"name": "android_20_9", "vp": Vector2i(1600, 720), "preset": "android_20_9"},
	{"name": "flat_16_9", "vp": Vector2i(1280, 720), "preset": "flat_16_9"},
	{"name": "ipad_4_3", "vp": Vector2i(1024, 768), "preset": "ipad_4_3"},
]

const PRIMARY_HUD_KEYS: PackedStringArray = [
	"pause", "eye_clean", "clock", "speed_sign", "odometer", "cluster_pill", "minimap",
	"lights", "flash_beam", "hazard", "horn_1", "horn_toggle",
	"camera", "parking", "wiper", "cruise_btn", "door_front", "more_drawer",
	"steer_box", "turn_l", "turn_r", "gas", "brake", "am_toggle", "auto_D", "auto_R",
]

var _passed: int = 0
var _failed: int = 0


func _check(label: String, ok: bool, detail: String = "") -> void:
	if ok:
		_passed += 1
		print("  [PASS] %s%s" % [label, (" | " + detail) if not detail.is_empty() else ""])
	else:
		_failed += 1
		print("  [FAIL] %s%s" % [label, (" | " + detail) if not detail.is_empty() else ""])


func _run_check_1_mobile_only_runtime(ps: Node) -> void:
	var rm: String = str(ProjectSettings.get_setting("rendering/renderer/rendering_method", ""))
	var rm_mob: String = str(ProjectSettings.get_setting("rendering/renderer/rendering_method.mobile", ""))
	var sh_sz: int = int(ProjectSettings.get_setting("rendering/lights_and_shadows/directional_shadow/size", -1))
	var sh_mob: int = int(ProjectSettings.get_setting("rendering/lights_and_shadows/directional_shadow/size.mobile", -1))
	var pos_sz: int = int(ProjectSettings.get_setting("rendering/lights_and_shadows/positional_shadow/atlas_size", -1))
	var proj_ok: bool = (rm == "mobile" and rm_mob == "mobile" and sh_sz == 1024 and sh_mob == 1024 and pos_sz == 0)

	var ps_ok: bool = false
	var ser_ok: bool = false
	if ps != null:
		ps.call("reset_to_defaults")
		var def_ok: bool = (
			str(ps.get("graphics_quality")) == "medium"
			and str(ps.get("anti_aliasing_mode")) == "msaa_2x"
			and is_equal_approx(float(ps.get("resolution_scale")), 0.70)
			and bool(ps.get("resolution_scale_custom")) == false
		)
		var rec_ok: bool = (
			is_equal_approx(float(ps.call("get_recommended_resolution_scale_for_quality", "low")), 0.60)
			and is_equal_approx(float(ps.call("get_recommended_resolution_scale_for_quality", "medium")), 0.70)
			and is_equal_approx(float(ps.call("get_recommended_resolution_scale_for_quality", "high")), 0.80)
			and is_equal_approx(float(ps.call("get_recommended_resolution_scale_for_quality", "low", false)), 0.60)
			and is_equal_approx(float(ps.call("get_recommended_resolution_scale_for_quality", "medium", false)), 0.70)
			and is_equal_approx(float(ps.call("get_recommended_resolution_scale_for_quality", "high", false)), 0.80)
		)
		ps_ok = def_ok and rec_ok

		ps.set("resolution_scale", 0.60); ps.set("resolution_scale_custom", true)
		var parsed: Variant = JSON.parse_string(JSON.stringify(ps.call("to_dictionary")))
		ps.call("reset_to_defaults")
		if parsed is Dictionary: ps.call("apply_from_dictionary", parsed as Dictionary)
		var rt_60: bool = is_equal_approx(float(ps.get("resolution_scale")), 0.60) and bool(ps.get("resolution_scale_custom"))
		ps.call("apply_from_dictionary", {"resolution_scale": 0.40, "resolution_scale_custom": true})
		var clamp_lo: bool = is_equal_approx(float(ps.get("resolution_scale")), 0.60)
		ps.call("apply_from_dictionary", {"resolution_scale": 1.25, "resolution_scale_custom": true})
		var clamp_hi: bool = is_equal_approx(float(ps.get("resolution_scale")), 1.00)
		ps.call("reset_to_defaults")
		ser_ok = rt_60 and clamp_lo and clamp_hi

	var aa_scr: Script = load(PATH_ENV_AA) as Script
	var aa: RefCounted = aa_scr.new() as RefCounted
	var aa_scales_ok: bool = (
		is_equal_approx(float(aa.call("compute_target_3d_scale", "low")), 0.60)
		and is_equal_approx(float(aa.call("compute_target_3d_scale", "medium")), 0.70)
		and is_equal_approx(float(aa.call("compute_target_3d_scale", "high")), 0.80)
	)
	var aa_custom_ok: bool = false
	if ps != null:
		ps.set("resolution_scale_custom", true)
		ps.set("resolution_scale", 0.45); var c_lo: float = float(aa.call("resolve_active_3d_scale", "medium"))
		ps.set("resolution_scale", 0.60); var c_60: float = float(aa.call("resolve_active_3d_scale", "medium"))
		ps.set("resolution_scale", 1.00); var c_100: float = float(aa.call("resolve_active_3d_scale", "medium"))
		ps.set("resolution_scale", 1.30); var c_hi: float = float(aa.call("resolve_active_3d_scale", "medium"))
		ps.set("resolution_scale_custom", false); ps.set("resolution_scale", 0.70)
		aa_custom_ok = is_equal_approx(c_lo, 0.60) and is_equal_approx(c_60, 0.60) and is_equal_approx(c_100, 1.00) and is_equal_approx(c_hi, 1.00)
	var has_mfx: bool = ClassDB.class_has_integer_constant(&"Viewport", &"SCALING_3D_MODE_METALFX_SPATIAL")
	var exp_ios: int = int(ClassDB.class_get_integer_constant(&"Viewport", &"SCALING_3D_MODE_METALFX_SPATIAL")) if has_mfx else Viewport.SCALING_3D_MODE_BILINEAR
	var aa_modes_ok: bool = (
		int(aa_scr.call("resolve_scaling_3d_mode", 0.70, "mobile", "Android")) == Viewport.SCALING_3D_MODE_BILINEAR
		and int(aa_scr.call("resolve_scaling_3d_mode", 0.70, "forward_plus", "Windows")) == Viewport.SCALING_3D_MODE_BILINEAR
		and int(aa_scr.call("resolve_scaling_3d_mode", 1.00, "mobile", "iOS")) == Viewport.SCALING_3D_MODE_BILINEAR
		and int(aa_scr.call("resolve_scaling_3d_mode", 0.70, "mobile", "iOS")) == exp_ios
	)
	aa.call("cleanup"); aa = null; aa_scr = null

	var mir_scr: Script = load(PATH_MIRROR_RIG) as Script
	var mir_holder: Node = Node.new()
	root.add_child(mir_holder)
	var mrig: RefCounted = mir_scr.new() as RefCounted
	mrig.call("ensure_viewports", mir_holder)
	mrig.call("apply_graphics_quality", "medium")
	var mir_med: bool = (mrig.call("get_mirror_viewport_size") as Vector2i) == Vector2i(160, 320) and is_equal_approx(float(mrig.call("get_mirror_far_m")), 100.0) and int(mrig.call("get_mirror_cadence_divisor")) == 3
	mrig.call("apply_graphics_quality", "low")
	var mir_low: bool = (mrig.call("get_mirror_viewport_size") as Vector2i) == Vector2i(160, 320) and int(mrig.call("get_mirror_cadence_divisor")) == 3
	mrig.call("apply_graphics_quality", "high")
	var mir_hi: bool = (mrig.call("get_mirror_viewport_size") as Vector2i) == Vector2i(256, 384) and is_equal_approx(float(mrig.call("get_mirror_far_m")), 130.0) and int(mrig.call("get_mirror_cadence_divisor")) == 2
	mrig.call("cleanup"); mrig = null; mir_scr = null
	root.remove_child(mir_holder); mir_holder.free(); mir_holder = null
	var mir_ok: bool = mir_med and mir_low and mir_hi

	var gar_ok: bool = false
	if ps != null:
		var gtt_scr: Script = load(PATH_GARAGE_TT) as Script
		var gar_vp: SubViewport = SubViewport.new()
		var gtt: RefCounted = gtt_scr.new() as RefCounted
		gtt.set("sub_viewport", gar_vp)
		ps.set("graphics_quality", "low"); gtt.call("apply_viewport_quality")
		var g_low: bool = is_equal_approx(gar_vp.scaling_3d_scale, 0.72) and gar_vp.msaa_3d == Viewport.MSAA_DISABLED
		ps.set("graphics_quality", "medium"); gtt.call("apply_viewport_quality")
		var g_med: bool = is_equal_approx(gar_vp.scaling_3d_scale, 0.85) and gar_vp.msaa_3d == Viewport.MSAA_2X
		ps.set("graphics_quality", "high"); gtt.call("apply_viewport_quality")
		var g_hi: bool = is_equal_approx(gar_vp.scaling_3d_scale, 0.85) and gar_vp.msaa_3d == Viewport.MSAA_2X
		gtt.set("sub_viewport", null); gtt = null; gtt_scr = null
		gar_vp.free(); gar_vp = null; ps.set("graphics_quality", "medium")
		gar_ok = g_low and g_med and g_hi

	_check(
		"Check 1: 100% Mobile-Only Runtime Defaults & Scale Unification (project.godot, ProfileState, Serializer 0.60, EnvQualityAA, MirrorRig, Garage3DTurntable)",
		proj_ok and ps_ok and ser_ok and aa_scales_ok and aa_custom_ok and aa_modes_ok and mir_ok and gar_ok,
		"proj=%s ps=%s ser=%s aa=%s/%s/%s mir=%s gar=%s" % [
			str(proj_ok), str(ps_ok), str(ser_ok), str(aa_scales_ok), str(aa_custom_ok), str(aa_modes_ok), str(mir_ok), str(gar_ok)
		]
	)


func _run_check_2_mobile_safe_area() -> void:
	_MSA.clear_qa_override()
	var clear0: bool = (not _MSA.has_qa_override()) and _MSA.get_margins(Vector2(1560.0, 720.0)).is_equal_approx(Vector4.ZERO)
	_MSA.set_qa_override_preset("iphone_195_9")
	var iph_ok: bool = _MSA.has_qa_override() and _MSA.get_margins(Vector2(1560.0, 720.0)).is_equal_approx(Vector4(59.0, 0.0, 59.0, 21.0))
	_MSA.set_qa_override_preset("android_20_9")
	var and_ok: bool = _MSA.get_margins(Vector2(1600.0, 720.0)).is_equal_approx(Vector4(36.0, 0.0, 0.0, 16.0))
	_MSA.set_qa_override_preset("ipad_4_3")
	var ipd_ok: bool = _MSA.get_margins(Vector2(1024.0, 768.0)).is_equal_approx(Vector4(0.0, 0.0, 0.0, 20.0))
	_MSA.set_qa_override_preset("flat_16_9")
	var flt_ok: bool = _MSA.get_margins(Vector2(1280.0, 720.0)).is_equal_approx(Vector4.ZERO)

	_MSA.set_qa_override_margins(Vector4(500.0, 200.0, 500.0, 200.0))
	var m_cap_ratio: Vector4 = _MSA.get_margins(Vector2(1000.0, 500.0))
	var m_cap_px: Vector4 = _MSA.get_margins(Vector2(1000.0, 500.0), 0.12, 0.10, 40.0, 25.0)
	var clamp_ok: bool = m_cap_ratio.is_equal_approx(Vector4(120.0, 50.0, 120.0, 50.0)) and m_cap_px.is_equal_approx(Vector4(40.0, 25.0, 40.0, 25.0))

	_MSA.set_qa_override_margins(Vector4(-12.0, NAN, INF, 15.0))
	var san_ok: bool = _MSA.get_margins(Vector2(1280.0, 720.0)).is_equal_approx(Vector4(0.0, 0.0, 0.0, 15.0)) and _MSA.get_margins(Vector2.ZERO).is_equal_approx(Vector4.ZERO)
	_MSA.clear_qa_override()
	var clear1: bool = (not _MSA.has_qa_override()) and _MSA.get_margins(Vector2(1560.0, 720.0)).is_equal_approx(Vector4.ZERO)

	_check(
		"Check 2: MobileSafeArea Presets (iPhone/Android/iPad/16:9), Custom Clamping, Sanitization & Clear",
		clear0 and iph_ok and and_ok and ipd_ok and flt_ok and clamp_ok and san_ok and clear1,
		"clr=%s/%s iph=%s and=%s ipd=%s flt=%s clamp=%s san=%s" % [
			str(clear0), str(clear1), str(iph_ok), str(and_ok), str(ipd_ok), str(flt_ok), str(clamp_ok), str(san_ok)
		]
	)


func _run_check_3_audit_p2_02_and_hud_matrix(ps: Node) -> void:
	var lay_scr: Script = load(PATH_HUD_LAYOUT) as Script
	var lay: RefCounted = lay_scr.new() as RefCounted
	if ps != null:
		ps.call("reset_to_defaults"); ps.set("hide_aux_hud_in_cockpit", false); ps.set("show_fps_counter", false)

	# Direct AUDIT-V0125-P2-02 regression lock
	_MSA.set_qa_override_preset("iphone_195_9")
	if ps != null: ps.set("steer_position", "right"); ps.set("hud_scale", 1.30)
	lay.call("update_layout", Vector2(1560.0, 720.0), true, false, false, false, false, 0, false, false, false, false, false)
	var r_cruise: Rect2 = lay.get("rect_cruise_btn") as Rect2
	var r_door: Rect2 = lay.get("rect_door_front") as Rect2
	var r_more: Rect2 = lay.get("rect_more_drawer") as Rect2
	var r_turn_l: Rect2 = lay.get("rect_turn_l") as Rect2
	var r_lights: Rect2 = lay.get("rect_lights") as Rect2
	var r_cam: Rect2 = lay.get("rect_camera") as Rect2
	var clearance_px: float = r_turn_l.position.y - maxf(r_cruise.end.y, maxf(r_door.end.y, r_more.end.y))
	var sym_ok: bool = is_equal_approx(r_lights.size.x, r_cam.size.x) and is_equal_approx(r_lights.size.y, r_cruise.size.y)
	var p2_02_ok: bool = clearance_px >= 8.0 - 0.01 and sym_ok

	# 4-aspect Mobile HUD Matrix (4 aspects x 2 sides x 2 scales = 16 states)
	var overlap_errs: Array[String] = []
	var oob_errs: Array[String] = []
	var sym_errs: Array[String] = []
	var matrix_cases: int = 0

	for spec: Dictionary in ASPECT_PRESETS:
		var aname: String = str(spec["name"])
		var vp: Vector2 = Vector2(spec["vp"] as Vector2i)
		_MSA.set_qa_override_preset(str(spec["preset"]))
		var sm: Vector4 = _MSA.get_margins(vp, 0.12, 0.10)
		var safe_rect: Rect2 = Rect2(sm.x - 0.5, sm.y - 0.5, vp.x - sm.x - sm.z + 1.0, vp.y - sm.y - sm.w + 1.0)
		for side: String in ["left", "right"]:
			for hs: float in [1.00, 1.30]:
				matrix_cases += 1
				if ps != null: ps.set("steer_position", side); ps.set("hud_scale", hs)
				lay.call("update_layout", vp, true, false, false, false, false, 0, false, false, false, false, false)
				var l_r: Rect2 = lay.get("rect_lights") as Rect2
				var c_r: Rect2 = lay.get("rect_camera") as Rect2
				if not is_equal_approx(l_r.size.x, c_r.size.x):
					sym_errs.append("%s_%s_%.2f(%.1f!=%.1f)" % [aname, side, hs, l_r.size.x, c_r.size.x])
				var rdict: Dictionary = lay.call("get_layout_rects_dict") as Dictionary
				var active_names: Array[String] = []
				var active_rects: Array[Rect2] = []
				for key: String in PRIMARY_HUD_KEYS:
					var r: Rect2 = rdict.get(key, Rect2()) as Rect2
					if r.size.x <= 1.0 or r.size.y <= 1.0: continue
					if not safe_rect.encloses(r):
						oob_errs.append("%s_%s_%.2f:%s(%s vs safe=%s)" % [aname, side, hs, key, str(r), str(safe_rect)])
					active_names.append(key); active_rects.append(r)
				for i: int in range(active_rects.size()):
					for j: int in range(i + 1, active_rects.size()):
						if active_rects[i].intersects(active_rects[j]):
							overlap_errs.append("%s_%s_%.2f:%s<>%s" % [aname, side, hs, active_names[i], active_names[j]])

	lay.call("cleanup"); lay = null; lay_scr = null
	_MSA.clear_qa_override()
	if ps != null: ps.call("reset_to_defaults")

	_check(
		"Check 3: AUDIT-V0125-P2-02 (1560x720 iphone_195_9 right hs=1.30 clearance>=8px & left_circ==r_circ) + 4-Aspect x 16-State HUD Matrix (0 overlaps, 0 safe-area OOB)",
		p2_02_ok and matrix_cases == 16 and overlap_errs.is_empty() and oob_errs.is_empty() and sym_errs.is_empty(),
		"clr=%.1fpx sym=%s cases=%d overlaps=%s oob=%s sym_errs=%s" % [
			clearance_px, str(sym_ok), matrix_cases,
			str(overlap_errs.slice(0, 4)), str(oob_errs.slice(0, 4)), str(sym_errs.slice(0, 4))
		]
	)


func _run_check_4_scen_p2_01_brake_retarder(ps: Node) -> void:
	_MSA.clear_qa_override()
	var lay_scr: Script = load(PATH_HUD_LAYOUT) as Script
	var ped_scr: Script = load(PATH_HUD_PEDALS) as Script
	var top_scr: Script = load(PATH_HUD_TOP) as Script
	var lay: RefCounted = lay_scr.new() as RefCounted
	var pedals: RefCounted = ped_scr.new() as RefCounted
	var top: RefCounted = top_scr.new() as RefCounted
	if ps != null: ps.call("reset_to_defaults"); ps.set("steer_position", "left"); ps.set("hud_scale", 1.30)

	lay.call("update_layout", Vector2(1560.0, 720.0), true, false, false, false, false, 0, false, false, false, false, false)
	var r_brk_130: Rect2 = lay.get("rect_brake") as Rect2
	var brk_y_130: float = r_brk_130.position.y
	var fingers_btn: Dictionary = {}
	var hit_retarder_btn: bool = bool(pedals.call("try_pointer_down", 0, Vector2(1246.0, 543.0), lay, fingers_btn, null, null, null, top, false))
	var fingers_brk: Dictionary = {}
	var hit_brake_center: bool = bool(pedals.call("try_pointer_down", 1, r_brk_130.get_center(), lay, fingers_brk, null, null, null, top, false))
	var brk_role_ok: bool = hit_brake_center and fingers_brk.has(1) and str((fingers_brk[1] as Dictionary).get("role", "")) == "brake"

	if ps != null: ps.set("hud_scale", 1.00)
	lay.call("update_layout", Vector2(1560.0, 720.0), true, false, false, false, false, 0, false, false, false, false, false)
	var brk_h_100: float = (lay.get("rect_brake") as Rect2).size.y

	pedals.call("cleanup"); lay.call("cleanup")
	pedals = null; top = null; lay = null; ped_scr = null; top_scr = null; lay_scr = null
	if ps != null: ps.call("reset_to_defaults")

	var ok: bool = (brk_y_130 >= 554.0 - 0.01) and (not hit_retarder_btn) and fingers_btn.is_empty() and brk_role_ok and is_equal_approx(brk_h_100, 148.0)
	_check(
		"Check 4: SCEN-v0.1.25-P2-01 (1560x720 left hs=1.30 rect_brake.y>=554, clears 3D Btn_Retarder (1246,543), hs=1.00 brake_h==148)",
		ok,
		"brk_y_130=%.1f hit_retarder=%s brk_center=%s brk_h_100=%.1f" % [brk_y_130, str(hit_retarder_btn), str(brk_role_ok), brk_h_100]
	)


func _make_dense_20_pois(center_xz: Vector2) -> Array[Dictionary]:
	var kinds: PackedStringArray = ["terminal", "fuel", "bot", "pass", "repair", "rest", "hazard", "landmark"]
	var out: Array[Dictionary] = []
	for i: int in range(20):
		var ang: float = float(i) * (TAU / 20.0)
		var rad: float = 8.0 + float(i % 4) * 14.0
		out.append({
			"id": "syn_poi_%02d" % i, "kind": kinds[i % kinds.size()],
			"label_vi": "Diem %02d QL20" % (i + 1), "label_en": "Point %02d Hwy" % (i + 1),
			"s_m": float(i) * 45.0, "x": center_xz.x + cos(ang) * rad, "z": center_xz.y + sin(ang) * rad, "zone_id": "yard",
		})
	return out


func _run_check_5_fullmap_labels() -> void:
	var fm_scr: Script = load(PATH_FULL_MAP) as Script
	var fmap: Control = fm_scr.new() as Control
	root.add_child(fmap); await process_frame
	fmap.call("load_route", "rt00_test_corridor")
	fmap.call("open_map", false); await process_frame

	var rt00_pois_backup: Array[Dictionary] = (fmap.get("_pois") as Array[Dictionary]).duplicate(true)
	var center_xz: Vector2 = (fmap.get("_st") as Dictionary).get("center", Vector2.ZERO) as Vector2
	var dense_pois: Array[Dictionary] = _make_dense_20_pois(center_xz)

	var overlap_errs: Array[String] = []
	var zoom_errs: Array[String] = []
	var empty_errs: Array[String] = []
	var checked_cases: int = 0

	for dataset: String in ["rt00", "dense20"]:
		if dataset == "rt00":
			fmap.set("_pois", rt00_pois_backup.duplicate(true)); fmap.call("clear_waypoint")
		else:
			fmap.set("_pois", dense_pois.duplicate(true)); fmap.call("pin_waypoint_at_world", center_xz)
		for spec: Dictionary in ASPECT_PRESETS:
			var aname: String = str(spec["name"])
			var sz: Vector2i = spec["vp"] as Vector2i
			_MSA.set_qa_override_preset(str(spec["preset"]))
			root.size = sz; fmap.size = Vector2(sz); fmap.call("_apply_layout", Vector2(sz))
			await process_frame
			var z_in: Button = fmap.find_child("MapZoomInButton", true, false) as Button
			var z_out: Button = fmap.find_child("MapZoomOutButton", true, false) as Button
			var z_rects: Array[Rect2] = []
			if z_in != null: z_rects.append(Rect2(z_in.position, z_in.size))
			if z_out != null: z_rects.append(Rect2(z_out.position, z_out.size))
			z_in = null; z_out = null
			for z_val: float in [0.6, 1.8]:
				checked_cases += 1
				fmap.call("set_zoom", z_val); await process_frame
				var rects: Array[Rect2] = fmap.call("get_last_drawn_poi_label_rects") as Array[Rect2]
				if rects.is_empty(): empty_errs.append("%s_%s_z%.1f" % [dataset, aname, z_val])
				for i: int in range(rects.size()):
					for j: int in range(i + 1, rects.size()):
						if rects[i].intersects(rects[j]): overlap_errs.append("%s_%s_z%.1f:%d<>%d" % [dataset, aname, z_val, i, j])
					for zr: Rect2 in z_rects:
						if rects[i].intersects(zr): zoom_errs.append("%s_%s_z%.1f:%d<>zoom" % [dataset, aname, z_val, i])

	fmap.call("close_map", false); fmap.call("cleanup")
	root.remove_child(fmap); fmap.queue_free(); fmap = null; fm_scr = null
	paused = false; root.size = Vector2i(1280, 720); _MSA.clear_qa_override()
	for _df: int in range(4): await process_frame

	_check(
		"Check 5: UI-FULLMAP-LABELS-P2 (rt00 + dense 20-POI cluster x 4 aspects x 0.6x/1.8x -> 0 POI label overlaps & 0 zoom collisions)",
		checked_cases == 16 and empty_errs.is_empty() and overlap_errs.is_empty() and zoom_errs.is_empty(),
		"cases=%d empty=%s overlaps=%s zoom=%s" % [
			checked_cases, str(empty_errs.slice(0, 4)), str(overlap_errs.slice(0, 4)), str(zoom_errs.slice(0, 4))
		]
	)


func _initialize() -> void:
	call_deferred("_run_all")


func _run_all() -> void:
	print("=== BSVN DOMAIN SUITE [44/44]: 100% MOBILE-ONLY RUNTIME & 4-ASPECT UI MATRIX ===")
	root.size = Vector2i(1280, 720)
	await process_frame
	var orphans_before: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))

	var ps: Node = root.get_node_or_null("ProfileState")
	var save_path: String = _GC.SAVE_FILE_PATH
	var had_save_before: bool = FileAccess.file_exists(save_path)
	var orig_save_raw: String = FileAccess.get_file_as_string(save_path) if had_save_before else ""
	var saved_profile: Dictionary = ps.call("to_dictionary") as Dictionary if (ps != null and ps.has_method("to_dictionary")) else {}

	_run_check_1_mobile_only_runtime(ps)
	_run_check_2_mobile_safe_area()
	_run_check_3_audit_p2_02_and_hud_matrix(ps)
	_run_check_4_scen_p2_01_brake_retarder(ps)
	await _run_check_5_fullmap_labels()

	# Check 6: Restore state & verify 0 orphan leaks
	if ps != null:
		if not saved_profile.is_empty(): ps.call("apply_from_dictionary", saved_profile)
		else: ps.call("reset_to_defaults")
	if had_save_before:
		var wf: FileAccess = FileAccess.open(save_path, FileAccess.WRITE)
		if wf != null: wf.store_string(orig_save_raw); wf.close()
	elif FileAccess.file_exists(save_path):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(save_path))
	_MSA.clear_qa_override(); _GT.clear_static_font_cache(); paused = false
	for _tf: int in range(6): await process_frame
	var orphans_after: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	var orphan_delta: int = orphans_after - orphans_before
	_check(
		"Check 6: Zero-Leak Teardown (orphan_delta == 0)",
		orphan_delta == 0,
		"before=%d after=%d delta=%d" % [orphans_before, orphans_after, orphan_delta]
	)

	print("=== BSVN MOBILE-ONLY & UI MATRIX SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
	quit(0 if _failed == 0 else 1)
