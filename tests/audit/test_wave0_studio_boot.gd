extends SceneTree

# Wave 0 Studio Bootstrap Smoke Test - Bus Simulator Viet Nam (v0.1.12)
# Verifies core autoloads, buses/routes/economy catalogs, ProfileState primary bus,
# pure-2D BootSplash.tscn (0 Node3D / 0 SubViewport), full Main.tscn stack, and 0 orphan leaks.

var _passed: int = 0
var _failed: int = 0


func _check(label: String, cond: bool, detail: String = "") -> void:
	if cond:
		_passed += 1
		print("  [PASS] %s" % label)
	else:
		_failed += 1
		print("  [FAIL] %s :: %s" % [label, detail])


func _count_3d_and_subviewport(node: Node, counts: Array[int]) -> void:
	if node is Node3D:
		counts[0] += 1
	if node is SubViewport:
		counts[1] += 1
	for child: Node in node.get_children():
		_count_3d_and_subviewport(child, counts)


func _initialize() -> void:
	call_deferred("_run_all")


func _run_all() -> void:
	print("=== BSVN WAVE 0 STUDIO BOOT VERIFICATION (v0.1.12) ===")
	await process_frame
	var orphans_before: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))

	var eb: Node = root.get_node_or_null("EventBus")
	var gc: Node = root.get_node_or_null("GameConstants")
	var dc: Node = root.get_node_or_null("DataCatalog")
	var ps: Node = root.get_node_or_null("ProfileState")
	var dlc: Node = root.get_node_or_null("DLCManager")

	_check("EventBus autoload active", eb != null)
	_check("GameConstants autoload active", gc != null and gc.get("MAX_DRAW_CALLS_MOBILE") == 350)

	# DataCatalog buses.json + default bus vn_bluesky_45 (375 HP, 12800 kg curb)
	var default_bus: Dictionary = dc.call("get_default_bus") as Dictionary if (dc != null and dc.has_method("get_default_bus")) else {}
	var bus_id: String = str(default_bus.get("id", ""))
	var eng_dict: Dictionary = default_bus.get("engine", {}) as Dictionary if default_bus.get("engine") is Dictionary else {}
	var mass_dict: Dictionary = default_bus.get("mass_and_load", {}) as Dictionary if default_bus.get("mass_and_load") is Dictionary else {}
	var max_hp: float = float(eng_dict.get("max_power_hp", 0.0))
	var curb_kg: float = float(mass_dict.get("curb_mass_kg", 0.0))
	_check(
		"DataCatalog loaded buses.json & get_default_bus() == vn_bluesky_45 (375 HP, 12800 kg curb)",
		bus_id == "vn_bluesky_45" and is_equal_approx(max_hp, 375.0) and is_equal_approx(curb_kg, 12800.0),
		"id=%s hp=%.1f curb=%.1f" % [bus_id, max_hp, curb_kg]
	)

	_check("DataCatalog loaded routes.json (>=2 VN routes)", dc != null and (dc.get("routes") as Dictionary).get("routes", []).size() >= 2)
	_check("DataCatalog loaded economy.json (currency VND)", dc != null and str((dc.get("economy") as Dictionary).get("currency", "")) == "VND")
	_check("ProfileState autoload active (starting VND > 0)", ps != null and int(ps.get("balance_vnd")) > 0)

	var active_bus_id: String = str(ps.get("active_bus_id")) if ps != null else ""
	_check(
		"ProfileState.active_bus_id == vn_bluesky_45 (fresh defaults or legacy migration)",
		active_bus_id == "vn_bluesky_45",
		"active_bus_id=%s" % active_bus_id
	)
	_check("DLCManager autoload active", dlc != null and dlc.has_method("is_pack_mounted"))

	# BootSplash.tscn pure-2D verification (0 Node3D / 0 SubViewport)
	var splash_ps: PackedScene = load("res://scenes/BootSplash.tscn") as PackedScene
	_check("res://scenes/BootSplash.tscn loads cleanly", splash_ps != null)
	if splash_ps != null:
		var splash_inst: Node = splash_ps.instantiate()
		var counts: Array[int] = [0, 0]
		if splash_inst != null:
			_count_3d_and_subviewport(splash_inst, counts)
			splash_inst.free()
			splash_inst = null
		_check(
			"BootSplash.tscn strictly pure-2D (0 Node3D, 0 SubViewport)",
			counts[0] == 0 and counts[1] == 0,
			"node3d=%d subviewport=%d" % [counts[0], counts[1]]
		)
	splash_ps = null

	# Main.tscn full v0.1.12 node tree verification
	var main_ps: PackedScene = load("res://scenes/Main.tscn") as PackedScene
	_check("res://scenes/Main.tscn loads cleanly", main_ps != null)
	if main_ps != null:
		var inst: Node = main_ps.instantiate()
		root.add_child(inst)
		await process_frame
		await process_frame
		var env_l: Node = inst.get_node_or_null("WorldContainer/EnvironmentLighting")
		var ws: Node = inst.get_node_or_null("WorldContainer/WorldStreamer")
		var bus_ctrl: Node = inst.get_node_or_null("WorldContainer/BusController")
		var audio_mgr: Node = inst.get_node_or_null("WorldContainer/AudioManager")
		var hud: Node = inst.get_node_or_null("UILayer/DrivingHUD")
		var telemetry: Node = inst.get_node_or_null("UILayer/TelemetryOverlay")
		var smodal: Node = inst.get_node_or_null("UILayer/SettingsModal")

		var subchunk_aabbs: Array = ws.call("get_subchunk_aabbs") as Array if (ws != null and ws.has_method("get_subchunk_aabbs")) else []
		var total_chunks: int = subchunk_aabbs.size()
		var vis_chunks: int = int(ws.call("get_visible_subchunk_count")) if (ws != null and ws.has_method("get_visible_subchunk_count")) else -1

		_check(
			"Main.tscn WorldContainer nodes active (EnvironmentLighting, WorldStreamer 16-subchunk, BusController, AudioManager)",
			env_l != null and ws != null and bus_ctrl != null and audio_mgr != null and total_chunks == 16 and vis_chunks >= 3 and vis_chunks <= 16,
			"env=%s ws=%s bus=%s audio=%s total_chunks=%d vis_chunks=%d" % [
				str(env_l != null), str(ws != null), str(bus_ctrl != null), str(audio_mgr != null), total_chunks, vis_chunks
			]
		)
		_check(
			"Main.tscn UILayer nodes active (DrivingHUD, TelemetryOverlay, SettingsModal)",
			hud != null and telemetry != null and smodal != null,
			"hud=%s telemetry=%s modal=%s" % [str(hud != null), str(telemetry != null), str(smodal != null)]
		)

		env_l = null
		ws = null
		bus_ctrl = null
		audio_mgr = null
		hud = null
		telemetry = null
		smodal = null
		root.remove_child(inst)
		inst.queue_free()
		inst = null
		await process_frame
		await process_frame
		await process_frame
		await create_timer(0.10).timeout
	main_ps = null

	var orphans_after: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	_check("Zero leaked orphan nodes", orphans_after - orphans_before == 0, "before=%d after=%d" % [orphans_before, orphans_after])

	print("=== BSVN WAVE 0 SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
	quit(0 if _failed == 0 else 1)
