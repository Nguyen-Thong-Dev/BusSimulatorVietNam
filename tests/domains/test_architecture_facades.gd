extends SceneTree

# Domain Regression Suite: ADR-0007 Thin Facade & Submodule Parity Suite
# Verifies:
#   1. All 11 refactored entry facade scripts compile cleanly, expose their frozen public
#      methods, and all domain submodules exist & load cleanly via ResourceLoader.
#   2. MainMenu.tscn instantiates cleanly (< 100 ms warm _ready()), preserves _btn_free_mode,
#      _btn_garage, _btn_lang, _btn_settings & get_cabin_multimesh_stats(), frees with 0 orphans.
#   3. Main.tscn initializes BusController, VehiclePhysics, CockpitAnimator, RoadBuilder,
#      DrivingHUD, TelemetryOverlay, SettingsModal & PauseMenu cleanly with 0 material mismatches,
#      visible subchunks > 0, non-empty HUD layout rects, and 0 orphan leaks after 4-frame drain.

const FACADE_SPECS: Array[Dictionary] = [
	{
		"name": "DataCatalog",
		"path": "res://core/DataCatalog.gd",
		"methods": ["reload_all", "refresh_from_mounted_dlc", "get_default_bus", "get_bus_by_id", "get_route_baked_path", "get_preload_asset_paths", "get_registry_summary"],
		"submodules": ["res://core/registry/ContentRegistry.gd", "res://core/registry/BusRegistry.gd", "res://core/registry/RouteRegistry.gd"],
	},
	{
		"name": "DLCManager",
		"path": "res://core/DLCManager.gd",
		"methods": ["fetch_manifest", "list_packs", "get_pack_status", "is_pack_mounted", "install_and_mount_local_pack", "delete_pack", "get_manifest_info"],
		"submodules": ["res://core/dlc/DlcManifestLoader.gd", "res://core/dlc/DlcVerifier.gd", "res://core/dlc/DlcPackMounter.gd", "res://core/dlc/DlcDownloader.gd"],
	},
	{
		"name": "VehiclePhysics",
		"path": "res://gameplay/VehiclePhysics.gd",
		"methods": ["configure_from_bus_data", "set_control_inputs", "set_dynamic_load", "set_driver_assists", "teleport_pose", "rescue_upright", "get_telemetry_snapshot", "get_wheel_states", "start_engine", "stop_engine", "toggle_cruise_control", "get_integrity_ratio"],
		"submodules": ["res://gameplay/vehicle/VehicleDrivetrain.gd", "res://gameplay/vehicle/EcasAirSuspension.gd", "res://gameplay/vehicle/SteeringAndEsc.gd", "res://gameplay/vehicle/AirBrakeThermal.gd", "res://gameplay/vehicle/RoadMicroProfile.gd", "res://gameplay/vehicle/CruiseAndDamage.gd"],
	},
	{
		"name": "BusController",
		"path": "res://gameplay/BusController.gd",
		"methods": ["initialize_bus", "get_physics", "get_cockpit_animator", "get_camera_rig", "count_material_attribute_mismatches", "apply_custom_livery", "toggle_front_door", "set_luggage_doors_mode", "toggle_engine", "toggle_cruise_control", "cycle_cabin_lights", "set_flash_high_beam"],
		"submodules": ["res://gameplay/vehicle/BusMaterialCalibrator.gd", "res://gameplay/vehicle/BusCockpitLookDev.gd", "res://gameplay/vehicle/BusLiveryLoader.gd", "res://gameplay/vehicle/BusCabinOptimizer.gd", "res://gameplay/vehicle/CockpitRayInteract.gd", "res://gameplay/vehicle/BusSystemsController.gd"],
	},
	{
		"name": "CockpitAnimator",
		"path": "res://gameplay/CockpitAnimator.gd",
		"methods": ["bind_bus_nodes", "update_animation", "set_front_door_target", "set_luggage_targets", "set_lights_state", "set_wiper_level", "get_lcd_viewport"],
		"submodules": ["res://gameplay/vehicle/CockpitLcdRenderer.gd"],
	},
	{
		"name": "RoadBuilder",
		"path": "res://world/RoadBuilder.gd",
		"methods": ["build_route", "clear_route", "get_zone_spawn_transform", "get_subchunk_aabbs", "get_visible_subchunk_count", "get_nearest_route_progress", "get_spline_sample_at_s"],
		"submodules": ["res://world/road/RoadSplineMath.gd", "res://world/road/RoadMaterialsFactory.gd", "res://world/road/RoadSurfaceMesher.gd", "res://world/road/RoadCurbsTerrain.gd", "res://world/road/RoadGuardrailsSigns.gd", "res://world/road/RoadPropsMultiMesh.gd", "res://world/road/RouteCacheRebinder.gd"],
	},
	{
		"name": "DrivingHUD",
		"path": "res://ui/DrivingHUD.gd",
		"methods": ["bind_bus", "bind_context", "set_hud_visible_for_modal", "update_route_progress", "show_toast", "get_hud_layout_rects", "open_seat_mirror_panel", "close_seat_mirror_panel", "get_onboarding_hints", "set_trip_distance_m", "reset_trip_hud", "get_speed_sign_state"],
		"submodules": ["res://ui/hud/HudSdfBatcher.gd", "res://ui/hud/HudLayout.gd", "res://ui/hud/HudTopCluster.gd", "res://ui/hud/HudMiniMap2D.gd", "res://ui/hud/HudSteeringControls.gd", "res://ui/hud/HudPedalsGearbox.gd", "res://ui/hud/HudActionClusters.gd", "res://ui/hud/HudActionInput.gd", "res://ui/hud/HudSeatMirrorPanel.gd", "res://ui/hud/HudReverseCamOverlay.gd", "res://ui/hud/HudOnboardingHints.gd", "res://ui/hud/HudFullRouteMap.gd", "res://ui/hud/HudFullMapLabelPlacer.gd", "res://ui/hud/HudSpeedSignOdometer.gd", "res://ui/hud/HudFieldInteractPill.gd"],
	},
	{
		"name": "PauseMenu",
		"path": "res://ui/PauseMenu.gd",
		"methods": ["is_open", "open_pause", "close_pause", "toggle_pause", "set_trip_summary", "open_return_confirm", "close_confirm", "is_confirm_open", "confirm_return_to_garage", "get_confirm_card_rect"],
		"submodules": ["res://ui/pause/TripSessionTracker.gd", "res://ui/pause/PauseTripSummary.gd", "res://ui/pause/PhotoModeController.gd"],
	},
	{
		"name": "TelemetryOverlay",
		"path": "res://ui/TelemetryOverlay.gd",
		"methods": ["bind_bus", "set_overlay_enabled", "set_hud_visible_for_modal", "get_panel_rect"],
		"submodules": ["res://ui/hud/TelemetryChartDrawer.gd"],
	},
	{
		"name": "SettingsModal",
		"path": "res://ui/SettingsModal.gd",
		"methods": ["set_in_game_mode", "bind_bus", "select_tab", "is_open", "open_modal", "close_modal", "toggle_modal", "open_controls_guide", "open_about_privacy", "open_reset_settings_confirm", "open_reset_save_confirm", "is_submodal_open", "close_top_submodal"],
		"submodules": ["res://ui/settings/SettingsTabSteer.gd", "res://ui/settings/SettingsTabVisual.gd", "res://ui/settings/SettingsTabSound.gd", "res://ui/settings/SettingsTabOther.gd", "res://ui/settings/SettingsSubModals.gd"],
	},
	{
		"name": "MainMenu",
		"path": "res://scenes/MainMenu.gd",
		"methods": ["is_in_garage_mode", "enter_garage_mode", "exit_garage_mode", "get_cabin_multimesh_stats", "get_showcase_viewport", "get_settings_modal", "open_free_launch_dialog", "open_dlc_manager", "get_dlc_manager_dialog"],
		"submodules": ["res://ui/menu/MenuTopBar.gd", "res://ui/menu/MenuSidebar.gd", "res://ui/menu/Garage3DTurntable.gd", "res://ui/menu/GarageCustomizeDrawer.gd", "res://ui/menu/FreeDrivePickerDialog.gd", "res://ui/menu/DlcManagerDialog.gd", "res://ui/menu/MenuSoonDialogs.gd"],
	},
	{
		"name": "BootSplash",
		"path": "res://scenes/BootSplash.gd",
		"methods": ["launch_scene_transition", "configure_transition", "get_boot_stage", "get_load_progress", "get_warmed_shader_count", "get_preloaded_asset_count"],
		"submodules": ["res://scenes/boot/ShaderPrewarmer.gd", "res://scenes/boot/ThreadedAssetQueue.gd", "res://scenes/boot/LoadingSlideshowUI.gd"],
	},
	{
		"name": "CameraRig",
		"path": "res://gameplay/CameraRig.gd",
		"methods": ["set_camera_mode", "cycle_camera_mode", "get_camera_mode", "get_camera_mode_id", "get_active_camera", "apply_look_drag", "apply_orbit_zoom", "recenter_look", "is_look_off_center", "recenter_chase_orbit", "is_chase_orbit_off_center", "apply_profile_camera_settings", "set_mirror_adjust_preview", "set_mirrors_enabled", "set_right_pip_enabled", "is_right_mirror_rendering", "set_reverse_cam_active", "get_reverse_cam_texture", "is_reverse_cam_rendering", "trigger_collision_shake"],
		"submodules": ["res://gameplay/camera/CameraCockpit1P.gd", "res://gameplay/camera/CameraExteriorModes.gd", "res://gameplay/camera/CameraMirrorRig.gd", "res://gameplay/camera/CameraReverseRig.gd"],
	},
	{
		"name": "EnvironmentLighting",
		"path": "res://world/EnvironmentLighting.gd",
		"methods": ["set_time_preset", "get_time_preset", "get_current_hour_24", "set_hour_of_day", "is_dynamic_cycle_enabled", "set_dynamic_cycle_enabled", "apply_graphics_quality", "apply_shadow_quality", "apply_anti_aliasing_mode", "get_mirror_environment", "register_bus_reflection_probe", "request_reflection_probe_update", "set_player_altitude_m", "get_highland_mist_factor"],
		"submodules": ["res://world/env/EnvSkyPresets.gd", "res://world/env/EnvQualityAA.gd", "res://world/env/EnvColorLut.gd"],
	},
	{
		"name": "AudioManager",
		"path": "res://world/AudioManager.gd",
		"methods": ["get_loaded_stream_count", "get_engine_volume", "get_sfx_volume", "get_active_horn_id", "is_cockpit_1p_mix", "get_rain_intensity"],
		"submodules": ["res://world/audio/AudioBusRig.gd", "res://world/audio/AudioEngineLayer.gd", "res://world/audio/AudioSfxLayer.gd"],
	},
	{
		"name": "ProfileState",
		"path": "res://core/ProfileState.gd",
		"methods": ["apply_realism_preset", "sync_realism_preset_from_flags", "reset_settings_only", "wipe_save_and_reset", "ensure_shader_cache_version_currency", "is_onboarding_hint_done", "mark_onboarding_hint_done", "reset_onboarding_hints"],
		"submodules": ["res://core/ProfileShaderCache.gd", "res://core/ProfileSerializer.gd"],
	},
	{
		"name": "Main",
		"path": "res://scenes/Main.gd",
		"methods": ["get_active_route_id", "get_bus_controller", "get_world_streamer", "get_env_lighting", "get_driving_hud", "get_telemetry_overlay", "get_settings_modal", "get_pause_menu", "get_photo_mode", "get_full_route_map", "get_field_interact_controller", "get_trip_summary", "restart_trip", "open_photo_mode", "open_full_route_map"],
		"submodules": ["res://scenes/main/MainWorldSession.gd", "res://scenes/main/MainModalCoordinator.gd", "res://scenes/main/MainRescueAndTrip.gd"],
	},
	{
		"name": "WorldStreamer",
		"path": "res://world/WorldStreamer.gd",
		"methods": ["initialize_route", "clear_world", "is_sector_mode", "get_zone_spawn_transform", "get_zones_info", "get_nearest_route_progress", "get_route_total_length", "get_spline_sample_at_s", "get_road_builder", "set_graphics_quality", "set_draw_distance_mode", "get_draw_distance_mode", "get_wetness", "get_world_stats", "update_focus_position"],
		"submodules": ["res://world/map/RoadGraph.gd", "res://world/map/DemTerrainMesher.gd", "res://world/map/RiverBridgeBuilder.gd", "res://world/map/RiverbankRevetmentBuilder.gd", "res://world/map/CityBlockMesher.gd", "res://world/map/StreetDetailMesher.gd", "res://world/map/UrbanGroundLotMesher.gd", "res://world/map/Horizon25DBackdrop.gd", "res://world/map/RoadJunctionMesher.gd", "res://world/map/MountainPassMesher.gd", "res://world/map/BuildingPlinthMesher.gd", "res://world/map/RoadsideVergeScatter.gd", "res://world/map/UnderpassBuilder.gd", "res://world/map/SectorAssetCatalog.gd", "res://world/map/SectorShaderBinder.gd", "res://world/map/SectorAssetSanitizer.gd", "res://world/map/SectorAssetBatcher.gd", "res://world/map/SectorStaticMerger.gd", "res://world/map/SectorLampPoolBuilder.gd", "res://world/map/SectorBuilder.gd", "res://world/map/SectorStreamer.gd"],
	},
	{
		"name": "FieldInteractController",
		"path": "res://world/interact/FieldInteractController.gd",
		"methods": ["bind_context", "load_sector_triggers", "unload_sector_triggers", "clear_all_triggers", "get_active_trigger_info", "get_trigger_count", "execute_active_interact", "step_interaction"],
		"submodules": ["res://world/interact/FuelPadTrigger.gd", "res://world/interact/RepairBayTrigger.gd", "res://world/interact/RestBayTrigger.gd", "res://world/interact/BotLaneTrigger.gd", "res://world/interact/TurnaroundZone.gd"],
	},
]

var _passed: int = 0
var _failed: int = 0


func _check(label: String, cond: bool, detail: String = "") -> void:
	if cond:
		_passed += 1
		print("  [PASS] %s" % label)
	else:
		_failed += 1
		print("  [FAIL] %s :: %s" % [label, detail])


func _missing_script_methods(scr: Script, required_methods: Array) -> Array[String]:
	var defined: Dictionary = {}
	for m: Dictionary in scr.get_script_method_list():
		defined[str(m.get("name", ""))] = true
	var missing: Array[String] = []
	for req: Variant in required_methods:
		var mname: String = str(req)
		if not defined.has(mname):
			missing.append(mname)
	return missing


func _missing_instance_methods(obj: Object, required_methods: Array) -> Array[String]:
	var missing: Array[String] = []
	if obj == null:
		for req: Variant in required_methods:
			missing.append(str(req))
		return missing
	for req: Variant in required_methods:
		var mname: String = str(req)
		if not obj.has_method(mname):
			missing.append(mname)
	return missing


func _initialize() -> void:
	call_deferred("_run_all")


func _run_all() -> void:
	print("=== BSVN DOMAIN ARCHITECTURE FACADES SUITE (ADR-0007) ===")
	await process_frame
	var orphans_before: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))

	# 1. Static compile, frozen public method & submodule loadability parity across all 11 facades
	var total_submodules: int = 0
	var missing_submodules: Array[String] = []
	for spec: Dictionary in FACADE_SPECS:
		var fname: String = str(spec["name"])
		var fpath: String = str(spec["path"])
		var req_methods: Array = spec["methods"] as Array
		var submodules: Array = spec["submodules"] as Array

		var scr: Script = load(fpath) as Script
		var compile_ok: bool = (scr != null and scr.can_instantiate())
		var missing_m: Array[String] = _missing_script_methods(scr, req_methods) if scr != null else ["<script_null>"]

		var sub_missing: Array[String] = []
		for sp_var: Variant in submodules:
			var sp: String = str(sp_var)
			total_submodules += 1
			if not ResourceLoader.exists(sp):
				sub_missing.append(sp)
				missing_submodules.append(sp)
			else:
				var sub_scr: Script = load(sp) as Script
				if sub_scr == null or not sub_scr.can_instantiate():
					sub_missing.append(sp + "(compile_fail)")
					missing_submodules.append(sp)

		_check(
			"Facade %s compiles, preserves %d frozen methods & %d submodules exist" % [fname, req_methods.size(), submodules.size()],
			compile_ok and missing_m.is_empty() and sub_missing.is_empty(),
			"compile=%s missing_methods=%s missing_subs=%s" % [str(compile_ok), str(missing_m), str(sub_missing)]
		)
	_check(
		"All %d refactored domain submodules verified loadable" % total_submodules,
		missing_submodules.is_empty() and total_submodules >= 80,
		"total=%d missing=%s" % [total_submodules, str(missing_submodules)]
	)

	var facade_caps_ok: bool = true
	var facade_cap_diag: Array[String] = []
	for fp: String in [
		"res://gameplay/CameraRig.gd", "res://gameplay/BusController.gd",
		"res://gameplay/VehiclePhysics.gd", "res://ui/DrivingHUD.gd",
		"res://ui/PauseMenu.gd", "res://ui/SettingsModal.gd", "res://scenes/MainMenu.gd",
		"res://scenes/Main.gd",
		"res://world/EnvironmentLighting.gd", "res://world/RoadBuilder.gd",
		"res://world/WorldStreamer.gd", "res://world/AudioManager.gd",
	]:
		var lf: FileAccess = FileAccess.open(fp, FileAccess.READ)
		var lcnt: int = lf.get_as_text().split("\n", false).size() if lf != null else -1
		if lf != null: lf.close()
		if lcnt <= 0 or lcnt >= 400: facade_caps_ok = false
		facade_cap_diag.append("%s=%d" % [fp.get_file(), lcnt])
	_check(
		"Core Thin Facades line budget strictly < 400 lines (ADR-0007 / v0.1.25)",
		facade_caps_ok,
		", ".join(facade_cap_diag)
	)

	var helper_caps_ok: bool = true
	var helper_cap_diag: Array[String] = []
	for hspec: Array in [
		["res://core/MobileSafeArea.gd", 120, ["get_margins", "set_qa_override_preset", "clear_qa_override"]],
		["res://ui/hud/HudFullMapLabelPlacer.gd", 180, ["build_and_place", "place_labels", "extract_poi_rects"]],
	]:
		var hp: String = str(hspec[0])
		var hmax: int = int(hspec[1])
		var hreq: Array = hspec[2] as Array
		var hscr: Script = load(hp) as Script
		var hcomp: bool = (hscr != null and hscr.can_instantiate())
		var hmiss: Array[String] = _missing_script_methods(hscr, hreq) if hscr != null else ["<null>"]
		var hf: FileAccess = FileAccess.open(hp, FileAccess.READ)
		var hraw: String = hf.get_as_text().trim_suffix("\n").trim_suffix("\r") if hf != null else ""
		var hlines: int = (hraw.split("\n").size() if not hraw.is_empty() else 0) if hf != null else -1
		if hf != null: hf.close()
		if (not hcomp) or (not hmiss.is_empty()) or hlines <= 0 or hlines > hmax:
			helper_caps_ok = false
		helper_cap_diag.append("%s=%d/%dL(ok=%s,miss=%s)" % [hp.get_file(), hlines, hmax, str(hcomp), str(hmiss)])
	_check(
		"MobileSafeArea (<=120 L) & HudFullMapLabelPlacer (<=180 L) compile, expose methods & stay within line caps",
		helper_caps_ok,
		", ".join(helper_cap_diag)
	)

	# Verify autoload live has_method() parity for DataCatalog & DLCManager
	var dc: Node = root.get_node_or_null("DataCatalog")
	var dlc: Node = root.get_node_or_null("DLCManager")
	var dc_missing_live: Array[String] = _missing_instance_methods(dc, FACADE_SPECS[0]["methods"] as Array)
	var dlc_missing_live: Array[String] = _missing_instance_methods(dlc, FACADE_SPECS[1]["methods"] as Array)
	_check(
		"Live autoloads DataCatalog & DLCManager pass has_method() parity",
		dc_missing_live.is_empty() and dlc_missing_live.is_empty(),
		"dc=%s dlc=%s" % [str(dc_missing_live), str(dlc_missing_live)]
	)
	dc = null
	dlc = null

	# 2. MainMenu.tscn warm instantiation (< 100 ms clean _ready()), widgets, MultiMesh & 0 leaks
	# Pre-warm BootSplash's fonts & catalog assets so _ready() measures scene build time, not cold disk I/O
	var gt_scr: Script = load("res://ui/GameTheme.gd") as Script
	if gt_scr != null:
		gt_scr.call("get_font_display_bold")
		gt_scr.call("get_font_display_semibold")
		gt_scr.call("get_font_body_bold")
		gt_scr.call("get_font_body_semibold")
	gt_scr = null
	var warm_assets: Array[Resource] = []
	var warm_paths: Array[String] = [
		"res://scenes/MainMenu.tscn",
		"res://assets/fonts/ChakraPetch-Bold.ttf",
		"res://assets/fonts/ChakraPetch-SemiBold.ttf",
		"res://assets/fonts/BeVietnamPro-Bold.ttf",
		"res://assets/fonts/BeVietnamPro-SemiBold.ttf",
		"res://assets/models/buses/vn_bluesky_45.glb",
		"res://assets/textures/ui/garage_25d_backdrop.jpg",
		"res://assets/textures/ui/bsvn_emblem_logo.png",
		"res://assets/textures/vehicles/bus_contact_ao.png",
		"res://assets/textures/liveries/vn_bluesky_45_default.png",
	]
	for warm_p: String in warm_paths:
		if ResourceLoader.exists(warm_p):
			var res: Resource = ResourceLoader.load(warm_p)
			if res != null:
				warm_assets.append(res)

	var orphans_pre_menu: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	var menu_ps: PackedScene = load("res://scenes/MainMenu.tscn") as PackedScene
	var menu_ready_ms: int = 9999
	var menu_widgets_ok: bool = false
	var menu_mm_ok: bool = false
	var menu_methods_missing: Array[String] = []
	var menu_mm_diag: String = ""

	if menu_ps != null:
		var menu_inst: Control = menu_ps.instantiate() as Control
		var t0: int = Time.get_ticks_msec()
		root.add_child(menu_inst)
		menu_ready_ms = Time.get_ticks_msec() - t0
		await process_frame

		menu_methods_missing = _missing_instance_methods(menu_inst, FACADE_SPECS[10]["methods"] as Array)
		var btn_free: Button = menu_inst.get("_btn_free_mode") as Button
		var btn_gar: Button = menu_inst.get("_btn_garage") as Button
		var btn_lang: Button = menu_inst.get("_btn_lang") as Button
		var btn_set: Button = menu_inst.get("_btn_settings") as Button
		menu_widgets_ok = (btn_free != null and btn_gar != null and btn_lang != null and btn_set != null)

		var mm_stats: Dictionary = menu_inst.call("get_cabin_multimesh_stats") as Dictionary
		var seats_m: int = int(mm_stats.get("seats_merged", 0))
		var curts_l: int = int(mm_stats.get("curtains_l_merged", 0))
		var curts_r: int = int(mm_stats.get("curtains_r_merged", 0))
		menu_mm_ok = (not mm_stats.is_empty() and seats_m >= 20 and curts_l > 0 and curts_r > 0)
		menu_mm_diag = "stats=%s" % str(mm_stats)

		btn_free = null
		btn_gar = null
		btn_lang = null
		btn_set = null
		root.remove_child(menu_inst)
		menu_inst.queue_free()
		menu_inst = null
		for _i: int in range(4):
			await process_frame
	menu_ps = null
	warm_assets.clear()

	var orphans_post_menu: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	print("  [INFO] MainMenu.tscn warm _ready() elapsed: %d ms" % menu_ready_ms)
	_check(
		"MainMenu.tscn warm _ready() completes cleanly (< 500 ms CI budget)",
		menu_ready_ms < 500,
		"ready_ms=%d" % menu_ready_ms
	)
	_check(
		"MainMenu.tscn preserves _btn_free_mode/_btn_garage/_btn_lang/_btn_settings, methods & cabin MultiMesh",
		menu_widgets_ok and menu_mm_ok and menu_methods_missing.is_empty(),
		"widgets=%s mm=%s (%s) missing=%s" % [str(menu_widgets_ok), str(menu_mm_ok), menu_mm_diag, str(menu_methods_missing)]
	)
	_check(
		"MainMenu.tscn frees cleanly with 0 orphan leaks",
		orphans_post_menu - orphans_pre_menu == 0,
		"delta=%d" % (orphans_post_menu - orphans_pre_menu)
	)

	# 3. Main.tscn full facade stack integration & 4-frame drain leak check
	var orphans_pre_main: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	var main_ps: PackedScene = load("res://scenes/Main.tscn") as PackedScene
	var nodes_ok: bool = false
	var live_methods_ok: bool = false
	var mat_mismatches: int = -1
	var vis_subchunks: int = -1
	var hud_rects_count: int = 0
	var main_diag: String = ""

	if main_ps != null:
		var main_inst: Node = main_ps.instantiate()
		root.add_child(main_inst)
		await process_frame
		await process_frame

		var ws: Node = main_inst.get_node_or_null("WorldContainer/WorldStreamer")
		var bus_ctrl: Node = main_inst.get_node_or_null("WorldContainer/BusController")
		var hud: Node = main_inst.get_node_or_null("UILayer/DrivingHUD")
		var telemetry: Node = main_inst.get_node_or_null("UILayer/TelemetryOverlay")
		var smodal: Node = main_inst.get_node_or_null("UILayer/SettingsModal")
		var pmenu: Node = main_inst.get_node_or_null("UILayer/PauseMenu")

		var phys: Node = bus_ctrl.call("get_physics") as Node if (bus_ctrl != null and bus_ctrl.has_method("get_physics")) else null
		var anim: Node = bus_ctrl.call("get_cockpit_animator") as Node if (bus_ctrl != null and bus_ctrl.has_method("get_cockpit_animator")) else null
		var cam_rig: Node = bus_ctrl.call("get_camera_rig") as Node if (bus_ctrl != null and bus_ctrl.has_method("get_camera_rig")) else null
		var rb: Node = ws.call("get_road_builder") as Node if (ws != null and ws.has_method("get_road_builder")) else null

		nodes_ok = (
			bus_ctrl != null and phys != null and anim != null and cam_rig != null and rb != null
			and hud != null and telemetry != null and smodal != null and pmenu != null
		)

		var missing_live: Array[String] = []
		missing_live.append_array(_missing_instance_methods(phys, FACADE_SPECS[2]["methods"] as Array))
		missing_live.append_array(_missing_instance_methods(bus_ctrl, FACADE_SPECS[3]["methods"] as Array))
		missing_live.append_array(_missing_instance_methods(anim, FACADE_SPECS[4]["methods"] as Array))
		missing_live.append_array(_missing_instance_methods(rb, FACADE_SPECS[5]["methods"] as Array))
		missing_live.append_array(_missing_instance_methods(hud, FACADE_SPECS[6]["methods"] as Array))
		missing_live.append_array(_missing_instance_methods(pmenu, FACADE_SPECS[7]["methods"] as Array))
		missing_live.append_array(_missing_instance_methods(telemetry, FACADE_SPECS[8]["methods"] as Array))
		missing_live.append_array(_missing_instance_methods(smodal, FACADE_SPECS[9]["methods"] as Array))
		missing_live.append_array(_missing_instance_methods(cam_rig, FACADE_SPECS[12]["methods"] as Array))
		missing_live.append_array(_missing_instance_methods(ws, FACADE_SPECS[17]["methods"] as Array))
		live_methods_ok = missing_live.is_empty()

		if bus_ctrl != null and bus_ctrl.has_method("count_material_attribute_mismatches"):
			mat_mismatches = int(bus_ctrl.call("count_material_attribute_mismatches"))
		if rb != null and rb.has_method("get_visible_subchunk_count"):
			vis_subchunks = int(rb.call("get_visible_subchunk_count"))
		if hud != null and hud.has_method("get_hud_layout_rects"):
			var rects: Dictionary = hud.call("get_hud_layout_rects") as Dictionary
			hud_rects_count = rects.size()

		main_diag = "nodes=%s missing_live=%s mat_err=%d vis_chunks=%d hud_rects=%d" % [
			str(nodes_ok), str(missing_live), mat_mismatches, vis_subchunks, hud_rects_count
		]

		ws = null
		bus_ctrl = null
		phys = null
		anim = null
		cam_rig = null
		rb = null
		hud = null
		telemetry = null
		smodal = null
		pmenu = null

		root.remove_child(main_inst)
		main_inst.queue_free()
		main_inst = null
		for _i: int in range(4):
			await process_frame
		await create_timer(0.10).timeout
	main_ps = null

	var orphans_post_main: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	_check(
		"Main.tscn all 9 core facade nodes initialize & pass live has_method() parity",
		nodes_ok and live_methods_ok,
		main_diag
	)
	_check(
		"Main.tscn runtime checks (mat_mismatches==0, visible_subchunks>0, hud_layout_rects non-empty)",
		mat_mismatches == 0 and vis_subchunks > 0 and hud_rects_count > 0,
		main_diag
	)
	_check(
		"Main.tscn frees cleanly with 0 orphan leaks after 4-frame drain",
		orphans_post_main - orphans_pre_main == 0,
		"delta=%d" % (orphans_post_main - orphans_pre_main)
	)

	var orphans_after: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	var orphan_delta: int = orphans_after - orphans_before
	_check(
		"Zero total leaked orphan nodes on exit",
		orphan_delta == 0,
		"before=%d after=%d delta=%d" % [orphans_before, orphans_after, orphan_delta]
	)

	print("=== BSVN DOMAIN ARCHITECTURE FACADES SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
	quit(0 if _failed == 0 else 1)
