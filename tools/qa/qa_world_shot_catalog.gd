extends RefCounted

# Pillar 4 Visual Shot Matrix & Objective Luminance Analyzer (ADR-0008 Rev 6.6).
# Captures Dual-Scale (medium 0.70 + high 0.80) sunlit oblique close-ups, 360-degree
# blind-spot angles, Street View 1:1 waypoints, and 2 cross-sector regression shots.

const _GC := preload("res://core/GameConstants.gd")


static func compute_image_luminance(img: Image) -> Dictionary:
	if img == null or img.is_empty():
		return {"mean_luma": 0.0, "p10": 0.0, "crushed_pct": 0.0, "clipped_pct": 0.0, "samples": 0}
	var w: int = img.get_width()
	var h: int = img.get_height()
	var step: int = maxi(2, int(round(float(mini(w, h)) / 180.0)))
	var hist: PackedInt32Array = PackedInt32Array()
	hist.resize(256)
	var sum_l: float = 0.0
	var crushed: int = 0
	var clipped: int = 0
	var n: int = 0
	var y: int = 0
	while y < h:
		var x: int = 0
		while x < w:
			var c: Color = img.get_pixel(x, y)
			var luma: float = clampf(0.2126 * c.r + 0.7152 * c.g + 0.0722 * c.b, 0.0, 1.0)
			sum_l += luma
			if luma < 0.06:
				crushed += 1
			if luma > 0.98:
				clipped += 1
			var bi: int = clampi(int(floor(luma * 255.0)), 0, 255)
			hist[bi] = hist[bi] + 1
			n += 1
			x += step
		y += step
	if n <= 0:
		return {"mean_luma": 0.0, "p10": 0.0, "crushed_pct": 0.0, "clipped_pct": 0.0, "samples": 0}
	var p10_target: int = maxi(1, int(floor(float(n) * 0.10)))
	var acc: int = 0
	var p10_luma: float = 0.0
	for bi: int in range(256):
		acc += hist[bi]
		if acc >= p10_target:
			p10_luma = float(bi) / 255.0
			break
	return {
		"mean_luma": snappedf(sum_l / float(n), 0.001),
		"p10": snappedf(p10_luma, 0.001),
		"crushed_pct": snappedf(float(crushed) * 100.0 / float(n), 0.01),
		"clipped_pct": snappedf(float(clipped) * 100.0 / float(n), 0.01),
		"samples": n,
	}


static func build_shot_specs(
	sector_id: String, prev_sector_id: String, mode: String,
	s_bounds: Vector2, prev_bounds: Vector2, veh_world_pos: Vector3, has_veh: bool
) -> Array[Dictionary]:
	var is_quick: bool = (mode == "quick")
	var s0: float = s_bounds.x
	var s1: float = s_bounds.y
	var smid: float = 0.5 * (s0 + s1)
	var shots: Array[Dictionary] = []

	if sector_id == "seg_05_deo_baoloc":
		shots.append({
			"fn": "vis_med_1p_cockpit.png", "kind": "bus", "quality": "medium",
			"sector": sector_id, "s_m": 24198.0, "lat": 2.8, "cam_mode": _GC.CameraMode.COCKPIT_1P,
			"alt_m": 231.0, "sv_ref": "_staging/geo/streetview_seg_05_km01/s08_fwd.png",
		})
		shots.append({
			"fn": "vis_med_3p_chase.png", "kind": "bus", "quality": "medium",
			"sector": sector_id, "s_m": 23245.0, "lat": 3.0, "cam_mode": _GC.CameraMode.CHASE_3P,
			"alt_m": 228.8, "sv_ref": "_staging/geo/streetview_seg_05_km01/s03_fwd.png",
		})
		if not is_quick:
			shots.append({
				"fn": "vis_sv_gateway_22960.png", "kind": "eye_spline", "quality": "medium",
				"sector": sector_id, "s_m": 22960.0, "eye_off": Vector3(2.8, 2.3, 0.0),
				"tgt_s": 23020.0, "tgt_off": Vector3(2.5, 2.0, 0.0), "alt_m": 234.5,
				"sv_ref": "_staging/geo/streetview_seg_05_km01/s01_fwd.png",
			})
			shots.append({
				"fn": "vis_sv_bridge_23895.png", "kind": "eye_spline", "quality": "medium",
				"sector": sector_id, "s_m": 23895.0, "eye_off": Vector3(2.8, 2.3, 0.0),
				"tgt_s": 23965.0, "tgt_off": Vector3(1.5, 2.0, 0.0), "alt_m": 228.5,
				"sv_ref": "_staging/geo/streetview_seg_05_km01/s06_fwd.png",
			})
			shots.append({
				"fn": "vis_sv_climb_24380.png", "kind": "eye_spline", "quality": "medium",
				"sector": sector_id, "s_m": 24380.0, "eye_off": Vector3(2.6, 2.3, 0.0),
				"tgt_s": 24445.0, "tgt_off": Vector3(2.2, 3.2, 0.0), "alt_m": 242.0,
				"sv_ref": "_staging/geo/streetview_seg_05_km01/s09_fwd.png",
			})
			shots.append({
				"fn": "vis_360_aerial_behind_wall.png", "kind": "eye_spline", "quality": "medium",
				"sector": sector_id, "s_m": 24280.0, "eye_off": Vector3(-18.0, 20.0, 0.0),
				"tgt_s": 24290.0, "tgt_off": Vector3(-6.0, 2.5, 0.0), "alt_m": 236.0, "sv_ref": "",
			})
			shots.append({
				"fn": "vis_360_reverse_from_lot.png", "kind": "eye_spline", "quality": "medium",
				"sector": sector_id, "s_m": 24115.0, "eye_off": Vector3(14.0, 3.2, 0.0),
				"tgt_s": 24055.0, "tgt_off": Vector3(-2.0, 2.8, 0.0), "alt_m": 229.8, "sv_ref": "",
			})
			shots.append({
				"fn": "vis_360_valley_vista.png", "kind": "eye_spline", "quality": "medium",
				"sector": sector_id, "s_m": 24485.0, "eye_off": Vector3(-1.5, 4.5, 0.0),
				"tgt_s": 24485.0, "tgt_off": Vector3(115.0, -14.0, 0.0), "alt_m": 250.0, "sv_ref": "",
			})
		# Dual-Scale Sunlit Oblique Wall Close-Ups (Rev 6.6)
		shots.append({
			"fn": "vis_closeup_wall_med070.png", "kind": "eye_spline", "quality": "medium",
			"sector": sector_id, "s_m": 24242.0, "eye_off": Vector3(5.0, 2.8, 0.0),
			"tgt_s": 24262.0, "tgt_off": Vector3(-8.0, 3.8, 0.0), "alt_m": 233.0, "sv_ref": "",
		})
		if not is_quick:
			shots.append({
				"fn": "vis_closeup_wall_hi080.png", "kind": "eye_spline", "quality": "high",
				"sector": sector_id, "s_m": 24242.0, "eye_off": Vector3(5.0, 2.8, 0.0),
				"tgt_s": 24262.0, "tgt_off": Vector3(-8.0, 3.8, 0.0), "alt_m": 233.0, "sv_ref": "",
			})
			# Dual-Scale Sunlit Oblique LOD0 Vehicle Close-Ups (Rev 6.6)
			if has_veh:
				shots.append({
					"fn": "vis_closeup_vehicle_med070.png", "kind": "eye_world", "quality": "medium",
					"sector": sector_id, "s_m": 23373.0,
					"eye_w": veh_world_pos + Vector3(6.8, 2.4, 5.2),
					"tgt_w": veh_world_pos + Vector3(0.0, 1.35, 0.0), "alt_m": 226.5, "sv_ref": "",
				})
				shots.append({
					"fn": "vis_closeup_vehicle_hi080.png", "kind": "eye_world", "quality": "high",
					"sector": sector_id, "s_m": 23373.0,
					"eye_w": veh_world_pos + Vector3(6.8, 2.4, 5.2),
					"tgt_w": veh_world_pos + Vector3(0.0, 1.35, 0.0), "alt_m": 226.5, "sv_ref": "",
				})
			else:
				shots.append({
					"fn": "vis_closeup_vehicle_med070.png", "kind": "eye_spline", "quality": "medium",
					"sector": sector_id, "s_m": 23373.0, "eye_off": Vector3(1.5, 2.4, 0.0),
					"tgt_s": 23386.0, "tgt_off": Vector3(6.5, 1.4, 0.0), "alt_m": 226.5, "sv_ref": "",
				})
				shots.append({
					"fn": "vis_closeup_vehicle_hi080.png", "kind": "eye_spline", "quality": "high",
					"sector": sector_id, "s_m": 23373.0, "eye_off": Vector3(1.5, 2.4, 0.0),
					"tgt_s": 23386.0, "tgt_off": Vector3(6.5, 1.4, 0.0), "alt_m": 226.5, "sv_ref": "",
				})
	else:
		# Generic fallback catalog for any sector seg_01..seg_09
		var span: float = maxf(200.0, s1 - s0)
		shots.append({
			"fn": "vis_med_1p_cockpit.png", "kind": "bus", "quality": "medium",
			"sector": sector_id, "s_m": s0 + span * 0.45, "lat": 3.0, "cam_mode": _GC.CameraMode.COCKPIT_1P,
			"alt_m": 30.0, "sv_ref": "",
		})
		shots.append({
			"fn": "vis_med_3p_chase.png", "kind": "bus", "quality": "medium",
			"sector": sector_id, "s_m": s0 + span * 0.60, "lat": 3.0, "cam_mode": _GC.CameraMode.CHASE_3P,
			"alt_m": 30.0, "sv_ref": "",
		})
		if not is_quick:
			shots.append({
				"fn": "vis_sv_gateway_22960.png", "kind": "eye_spline", "quality": "medium",
				"sector": sector_id, "s_m": s0 + span * 0.12, "eye_off": Vector3(2.8, 2.3, 0.0),
				"tgt_s": s0 + span * 0.12 + 55.0, "tgt_off": Vector3(2.5, 2.0, 0.0), "alt_m": 30.0, "sv_ref": "",
			})
			shots.append({
				"fn": "vis_sv_bridge_23450.png", "kind": "eye_spline", "quality": "medium",
				"sector": sector_id, "s_m": smid, "eye_off": Vector3(2.8, 2.3, 0.0),
				"tgt_s": smid + 55.0, "tgt_off": Vector3(2.5, 2.0, 0.0), "alt_m": 30.0, "sv_ref": "",
			})
			shots.append({
				"fn": "vis_sv_climb_24380.png", "kind": "eye_spline", "quality": "medium",
				"sector": sector_id, "s_m": s0 + span * 0.85, "eye_off": Vector3(2.8, 2.3, 0.0),
				"tgt_s": minf(s1 - 15.0, s0 + span * 0.85 + 55.0), "tgt_off": Vector3(2.5, 2.0, 0.0), "alt_m": 30.0, "sv_ref": "",
			})
			shots.append({
				"fn": "vis_360_aerial_behind_wall.png", "kind": "eye_spline", "quality": "medium",
				"sector": sector_id, "s_m": smid, "eye_off": Vector3(-20.0, 22.0, 0.0),
				"tgt_s": smid + 20.0, "tgt_off": Vector3(0.0, 2.0, 0.0), "alt_m": 30.0, "sv_ref": "",
			})
			shots.append({
				"fn": "vis_360_reverse_from_lot.png", "kind": "eye_spline", "quality": "medium",
				"sector": sector_id, "s_m": s0 + span * 0.65, "eye_off": Vector3(14.0, 3.2, 0.0),
				"tgt_s": s0 + span * 0.65 - 50.0, "tgt_off": Vector3(0.0, 2.5, 0.0), "alt_m": 30.0, "sv_ref": "",
			})
			shots.append({
				"fn": "vis_360_valley_vista.png", "kind": "eye_spline", "quality": "medium",
				"sector": sector_id, "s_m": s0 + span * 0.78, "eye_off": Vector3(-2.0, 5.0, 0.0),
				"tgt_s": s0 + span * 0.78, "tgt_off": Vector3(90.0, -4.0, 0.0), "alt_m": 30.0, "sv_ref": "",
			})
		shots.append({
			"fn": "vis_closeup_wall_med070.png", "kind": "eye_spline", "quality": "medium",
			"sector": sector_id, "s_m": smid, "eye_off": Vector3(5.0, 2.8, 0.0),
			"tgt_s": smid + 20.0, "tgt_off": Vector3(-9.0, 3.5, 0.0), "alt_m": 30.0, "sv_ref": "",
		})
		if not is_quick:
			shots.append({
				"fn": "vis_closeup_wall_hi080.png", "kind": "eye_spline", "quality": "high",
				"sector": sector_id, "s_m": smid, "eye_off": Vector3(5.0, 2.8, 0.0),
				"tgt_s": smid + 20.0, "tgt_off": Vector3(-9.0, 3.5, 0.0), "alt_m": 30.0, "sv_ref": "",
			})
			if has_veh:
				shots.append({
					"fn": "vis_closeup_vehicle_med070.png", "kind": "eye_world", "quality": "medium",
					"sector": sector_id, "s_m": smid, "eye_w": veh_world_pos + Vector3(6.8, 2.4, 5.2),
					"tgt_w": veh_world_pos + Vector3(0.0, 1.35, 0.0), "alt_m": 30.0, "sv_ref": "",
				})
				shots.append({
					"fn": "vis_closeup_vehicle_hi080.png", "kind": "eye_world", "quality": "high",
					"sector": sector_id, "s_m": smid, "eye_w": veh_world_pos + Vector3(6.8, 2.4, 5.2),
					"tgt_w": veh_world_pos + Vector3(0.0, 1.35, 0.0), "alt_m": 30.0, "sv_ref": "",
				})

	# Mandatory Cross-Sector Regression Shots on --prev-sector (reset to medium 0.70)
	if not prev_sector_id.is_empty():
		var p_s1: float = 21010.0 if prev_sector_id == "seg_04_tanphu_madagui" else lerpf(prev_bounds.x, prev_bounds.y, 0.72)
		var p_s2: float = 19500.0 if prev_sector_id == "seg_04_tanphu_madagui" else lerpf(prev_bounds.x, prev_bounds.y, 0.35)
		shots.append({
			"fn": "vis_reg_prev_1.png", "kind": "bus", "quality": "medium",
			"sector": prev_sector_id, "s_m": p_s1, "lat": 2.6, "cam_mode": _GC.CameraMode.COCKPIT_1P,
			"alt_m": 150.0 if prev_sector_id == "seg_04_tanphu_madagui" else 30.0, "sv_ref": "",
		})
		if not is_quick:
			shots.append({
				"fn": "vis_reg_prev_2.png", "kind": "bus", "quality": "medium",
				"sector": prev_sector_id, "s_m": p_s2, "lat": 3.0, "cam_mode": _GC.CameraMode.CHASE_3P,
				"alt_m": 75.0 if prev_sector_id == "seg_04_tanphu_madagui" else 30.0, "sv_ref": "",
			})
	return shots


static func capture_shot_matrix(
	tree: SceneTree, out_dir: String, is_headless: bool,
	ws: Node, bus_ctrl: Node, phys: Node3D, hud: Control,
	cam_rig: Node, env_l: Node, specs: Array[Dictionary],
	unpause_fn: Callable, wait_sec_fn: Callable
) -> Dictionary:
	var results: Array[Dictionary] = []
	var peak_dc: int = 0
	var peak_prims: int = 0
	var peak_vram_mb: float = 0.0
	if is_headless:
		return {
			"skipped_headless": true, "captured_count": 0, "failed_count": 0,
			"peak_dc": 0, "peak_prims": 0, "peak_vram_mb": 0.0, "shots": results,
		}

	DirAccess.make_dir_recursive_absolute(out_dir)
	var ps: Node = tree.root.get_node_or_null("ProfileState")
	var prev_cam: Camera3D = cam_rig.call("get_active_camera") as Camera3D if cam_rig.has_method("get_active_camera") else null
	var insp := Camera3D.new()
	insp.name = "QaWorldInspCam"
	insp.fov = 48.0
	insp.near = 0.2
	insp.far = 2200.0
	insp.cull_mask = _GC.VISUAL_MASK_MAIN_CAM
	ws.get_parent().add_child(insp)

	env_l.call("set_time_preset", _GC.TimePreset.DAY)
	bus_ctrl.call("set_headlights", false)
	bus_ctrl.call("set_high_beam", false)
	bus_ctrl.call("set_cabin_light_mode", _GC.CabinLightMode.OFF)

	var active_q: String = ""
	var ok_cnt: int = 0
	var fail_cnt: int = 0

	for spec: Dictionary in specs:
		if unpause_fn.is_valid():
			unpause_fn.call()
		var req_q: String = str(spec.get("quality", "medium"))
		if req_q != active_q:
			active_q = req_q
			if ps != null:
				ps.set("graphics_quality", req_q)
				ps.set("resolution_scale_custom", false)
			ws.call("set_graphics_quality", req_q)
			ws.call("set_shadow_quality", "high")
			env_l.call("apply_graphics_quality", req_q)
			env_l.call("apply_shadow_quality", "high")
			for _qf: int in range(4):
				await tree.process_frame

		var s_m: float = float(spec.get("s_m", 0.0))
		var target_sec: String = str(spec.get("sector", ""))
		var kind: String = str(spec.get("kind", "bus"))
		var alt_m: float = float(spec.get("alt_m", 30.0))
		var fn: String = str(spec.get("fn", "shot.png"))

		# Move bus & stream target sector before framing camera
		var bus_s: float = s_m if kind == "bus" else maxf(20.0, s_m - 48.0)
		var bus_lat: float = float(spec.get("lat", 2.8))
		var bus_xf: Transform3D = ws.call("get_clear_lane_transform", bus_s, bus_lat) as Transform3D
		bus_ctrl.call("teleport_to_transform", bus_xf)
		ws.call("update_focus_position", phys.global_position, true)
		if wait_sec_fn.is_valid() and not target_sec.is_empty():
			await wait_sec_fn.call(target_sec)
		# Refresh focus after potential sector mount / rebase
		var sp_now: Dictionary = ws.call("get_spline_sample_at_s", s_m) as Dictionary
		var roff_now: Vector3 = ws.call("get_route_world_offset") as Vector3
		var alt_eff: float = maxf(alt_m, (sp_now.get("pos", Vector3.ZERO) as Vector3).y)
		env_l.call("set_player_altitude_m", alt_eff, true)

		if kind == "bus":
			insp.current = false
			if prev_cam != null and is_instance_valid(prev_cam):
				prev_cam.current = true
			if hud != null:
				hud.visible = true
				hud.call("update_route_progress", ws.call("get_nearest_route_progress", phys.global_position))
			cam_rig.call("set_camera_mode", int(spec.get("cam_mode", _GC.CameraMode.COCKPIT_1P)))
			cam_rig.call("recenter_look")
			cam_rig.call("sync_immediate")
		elif kind == "eye_spline":
			if hud != null:
				hud.visible = false
			var eo: Vector3 = spec.get("eye_off", Vector3(2.8, 2.3, 0.0)) as Vector3
			var to: Vector3 = spec.get("tgt_off", Vector3(2.5, 2.0, 0.0)) as Vector3
			var tgt_s: float = float(spec.get("tgt_s", s_m + 45.0))
			var sp_t: Dictionary = ws.call("get_spline_sample_at_s", tgt_s) as Dictionary
			var p0: Vector3 = sp_now.get("pos", Vector3.ZERO) as Vector3
			var r0: Vector3 = (sp_now.get("right", Vector3.RIGHT) as Vector3).normalized()
			var f0: Vector3 = (sp_now.get("forward", Vector3.FORWARD) as Vector3).normalized()
			var pt: Vector3 = sp_t.get("pos", p0) as Vector3
			var rt: Vector3 = (sp_t.get("right", Vector3.RIGHT) as Vector3).normalized()
			var ft: Vector3 = (sp_t.get("forward", Vector3.FORWARD) as Vector3).normalized()
			var eye_w: Vector3 = p0 + r0 * eo.x + Vector3(0.0, eo.y, 0.0) + f0 * eo.z
			var tgt_w: Vector3 = pt + rt * to.x + Vector3(0.0, to.y, 0.0) + ft * to.z
			ws.call("update_focus_position", eye_w, true)
			insp.current = true
			insp.look_at_from_position(eye_w, tgt_w, Vector3.UP)
		else:
			if hud != null:
				hud.visible = false
			var eye_r: Vector3 = (spec.get("eye_w", Vector3.ZERO) as Vector3) - roff_now
			var tgt_r: Vector3 = (spec.get("tgt_w", Vector3.ZERO) as Vector3) - roff_now
			ws.call("update_focus_position", eye_r, true)
			insp.current = true
			insp.look_at_from_position(eye_r, tgt_r, Vector3.UP)

		for _f: int in range(5):
			if unpause_fn.is_valid():
				unpause_fn.call()
			await tree.process_frame
		var dc: int = int(Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME))
		var prims: int = int(Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME))
		var vram_mb: float = float(Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED)) / 1048576.0
		if req_q == "medium":
			peak_dc = maxi(peak_dc, dc)
			peak_prims = maxi(peak_prims, prims)
			peak_vram_mb = maxf(peak_vram_mb, vram_mb)

		await RenderingServer.frame_post_draw
		var img: Image = tree.root.get_texture().get_image()
		var out_p: String = out_dir.path_join(fn)
		var saved: bool = img != null and img.save_png(out_p) == OK
		var fbytes: int = FileAccess.get_file_as_bytes(out_p).size() if (saved and FileAccess.file_exists(out_p)) else 0
		var luma: Dictionary = compute_image_luminance(img) if saved else {}
		if saved and fbytes > 8192:
			ok_cnt += 1
		else:
			fail_cnt += 1
		results.append({
			"file": fn, "path": out_p, "ok": saved and fbytes > 8192, "bytes": fbytes,
			"sector": target_sec, "quality": req_q,
			"scale_3d": snappedf(tree.root.scaling_3d_scale, 0.01),
			"dc": dc, "prims": prims, "vram_mb": snappedf(vram_mb, 0.1),
			"mean_luma": float(luma.get("mean_luma", 0.0)), "p10": float(luma.get("p10", 0.0)),
			"crushed_pct": float(luma.get("crushed_pct", 0.0)),
			"clipped_pct": float(luma.get("clipped_pct", 0.0)),
			"sv_ref": str(spec.get("sv_ref", "")),
		})
		print("  [SHOT] %s (%s scale=%.2f) DC=%d Prims=%d luma=%.3f p10=%.3f crush=%.1f%% clip=%.1f%%" % [
			fn, req_q, tree.root.scaling_3d_scale, dc, prims,
			float(luma.get("mean_luma", 0.0)), float(luma.get("p10", 0.0)),
			float(luma.get("crushed_pct", 0.0)), float(luma.get("clipped_pct", 0.0))
		])

	# Restore camera & free temporary Camera3D cleanly (0 orphans!)
	insp.current = false
	if prev_cam != null and is_instance_valid(prev_cam):
		prev_cam.current = true
	if hud != null:
		hud.visible = true
	insp.get_parent().remove_child(insp)
	insp.free()

	return {
		"skipped_headless": false, "captured_count": ok_cnt, "failed_count": fail_cnt,
		"peak_dc": peak_dc, "peak_prims": peak_prims, "peak_vram_mb": snappedf(peak_vram_mb, 0.1),
		"shots": results,
	}
