extends SceneTree

# Wave 0 Studio Bootstrap Smoke Test — Bus Simulator Viet Nam (World-Only Clean Baseline)
# Verifies core autoloads, route/economy catalogs, BootSplash.tscn, Main.tscn (WorldStreamer +
# EnvironmentLighting + WorldCamera + SettingsModal), and 0 orphan leaks.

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


func _run_all() -> void:
	print("=== BSVN WAVE 0 STUDIO BOOT VERIFICATION (WORLD-ONLY CLEAN BASELINE) ===")
	await process_frame
	var orphans_before: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))

	var eb: Node = root.get_node_or_null("EventBus")
	var gc: Node = root.get_node_or_null("GameConstants")
	var dc: Node = root.get_node_or_null("DataCatalog")
	var ps: Node = root.get_node_or_null("ProfileState")
	var dlc: Node = root.get_node_or_null("DLCManager")

	_check("EventBus autoload active", eb != null)
	_check("GameConstants autoload active", gc != null and gc.get("MAX_DRAW_CALLS_MOBILE") == 350)
	_check("DataCatalog loaded routes.json (>=2 VN routes)", dc != null and (dc.get("routes") as Dictionary).get("routes", []).size() >= 2)
	_check("DataCatalog loaded economy.json (currency VND)", dc != null and str((dc.get("economy") as Dictionary).get("currency", "")) == "VND")
	_check("ProfileState autoload active (starting VND > 0)", ps != null and int(ps.get("balance_vnd")) > 0)
	_check("DLCManager autoload active", dlc != null and dlc.has_method("is_pack_mounted"))

	var splash_ps: PackedScene = load("res://scenes/BootSplash.tscn") as PackedScene
	_check("res://scenes/BootSplash.tscn loads cleanly", splash_ps != null)
	splash_ps = null

	var main_ps: PackedScene = load("res://scenes/Main.tscn") as PackedScene
	_check("res://scenes/Main.tscn loads cleanly", main_ps != null)
	if main_ps != null:
		var inst: Node = main_ps.instantiate()
		root.add_child(inst)
		await process_frame
		await process_frame
		var env_l: Node = inst.get_node_or_null("WorldContainer/EnvironmentLighting")
		var ws: Node = inst.get_node_or_null("WorldContainer/WorldStreamer")
		var wcam: Node = inst.get_node_or_null("WorldContainer/WorldCamera")
		var smodal: Node = inst.get_node_or_null("UILayer/SettingsModal")
		var vis_chunks: int = int(ws.call("get_visible_subchunk_count")) if (ws != null and ws.has_method("get_visible_subchunk_count")) else -1
		_check(
			"Main.tscn world baseline nodes active (EnvironmentLighting, WorldStreamer 16-subchunk, WorldCamera, SettingsModal)",
			env_l != null and ws != null and wcam != null and smodal != null and vis_chunks >= 3 and vis_chunks <= 16,
			"env=%s ws=%s cam=%s modal=%s vis_chunks=%d" % [str(env_l != null), str(ws != null), str(wcam != null), str(smodal != null), vis_chunks]
		)
		env_l = null
		ws = null
		wcam = null
		smodal = null
		root.remove_child(inst)
		inst.queue_free()
		inst = null
		await process_frame
		await process_frame
		await create_timer(0.08).timeout
	main_ps = null

	var orphans_after: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	_check("Zero leaked orphan nodes", orphans_after - orphans_before == 0, "before=%d after=%d" % [orphans_before, orphans_after])

	print("=== BSVN WAVE 0 SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
	quit(0 if _failed == 0 else 1)
