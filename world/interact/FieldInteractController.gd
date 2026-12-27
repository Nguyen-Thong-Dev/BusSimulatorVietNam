class_name FieldInteractController
extends Node3D

# Modular Real-World Field POI Interactivity Coordinator (v0.2.0 Rev 3 — ADR-0008, contracts/world_routes.md Sec 5).
# Manages per-sector FuelPadTrigger, RepairBayTrigger, RestBayTrigger, BotLaneTrigger, and TurnaroundZone instances,
# evaluates bus containment/readiness with transition-only EventBus emissions (zero signal spam),
# executes refuel/repair/rest/BOT interactions cleanly, and releases all nodes/resources with 0 orphan leaks.

const _FuelPadScript := preload("res://world/interact/FuelPadTrigger.gd")
const _RepairBayScript := preload("res://world/interact/RepairBayTrigger.gd")
const _RestBayScript := preload("res://world/interact/RestBayTrigger.gd")
const _BotLaneScript := preload("res://world/interact/BotLaneTrigger.gd")
const _TurnaroundScript := preload("res://world/interact/TurnaroundZone.gd")

const KIND_FUEL: String = "fuel"
const KIND_REPAIR: String = "repair"
const KIND_REST: String = "rest"
const KIND_BOT: String = "bot"
const KIND_TURNAROUND: String = "turnaround"
const INFO_COMPARE_KEYS: PackedStringArray = [
	"trigger_id", "kind", "label_vi", "label_en", "action_vi", "action_en", "can_trigger", "hint_vi", "hint_en",
]

var _bus_ctrl: Node = null
var _env_lighting: Node = null
var _signals_connected: bool = false
var _sector_containers: Dictionary = {}  # sector_id -> Node3D
var _sector_entries: Dictionary = {}     # sector_id -> Array[Dictionary]

var _active_present: bool = false
var _active_info: Dictionary = {}
var _active_kind: String = ""
var _active_trigger: RefCounted = null
var _world_origin_offset: Vector3 = Vector3.ZERO


func _init() -> void:
	process_mode = Node.PROCESS_MODE_PAUSABLE


func _ready() -> void:
	_set_signals_connected(true)


func _exit_tree() -> void:
	_set_signals_connected(false)
	_clear_internal(false)
	_world_origin_offset = Vector3.ZERO
	_bus_ctrl = null
	_env_lighting = null


func _physics_process(delta: float) -> void:
	if is_inside_tree() and get_tree() != null and get_tree().paused:
		return
	step_interaction(delta)


# --- Frozen Public API (docs/studio/contracts/world_routes.md Section 5) ---
func bind_context(bus_ctrl: Node, env_lighting: Node) -> void:
	_bus_ctrl = bus_ctrl
	_env_lighting = env_lighting
	_set_signals_connected(true)


func set_world_origin_offset(offset: Vector3) -> void:
	var clean: Vector3 = offset if offset.is_finite() else Vector3.ZERO
	if _world_origin_offset.is_equal_approx(clean) and position.is_equal_approx(-clean):
		return
	_world_origin_offset = clean
	position = -_world_origin_offset


func get_world_origin_offset() -> Vector3:
	return _world_origin_offset


func load_sector_triggers(sector_id: String, interact_zones: Array) -> void:
	var clean_sid: String = sector_id.strip_edges()
	if clean_sid.is_empty():
		clean_sid = "default_sector"
	if _sector_entries.has(clean_sid) or _sector_containers.has(clean_sid):
		unload_sector_triggers(clean_sid)

	var container := Node3D.new()
	container.name = "InteractSector_%s" % clean_sid
	container.process_mode = Node.PROCESS_MODE_PAUSABLE
	add_child(container)
	_sector_containers[clean_sid] = container

	var entries: Array = []
	for raw_item: Variant in interact_zones:
		if not (raw_item is Dictionary):
			continue
		var cfg: Dictionary = raw_item as Dictionary
		var kind: String = _normalize_kind(str(cfg.get("kind", cfg.get("type", ""))))
		if kind.is_empty():
			continue
		var trig: RefCounted = _create_trigger(kind, cfg, clean_sid, container)
		if trig != null:
			entries.append({"kind": kind, "trigger": trig, "id": str(trig.get("trigger_id"))})
	_sector_entries[clean_sid] = entries


func unload_sector_triggers(sector_id: String) -> void:
	var clean_sid: String = sector_id.strip_edges()
	if clean_sid.is_empty():
		return
	var active_removed: bool = false
	if _sector_entries.has(clean_sid):
		for entry_var: Variant in (_sector_entries[clean_sid] as Array):
			if entry_var is Dictionary:
				var trig: RefCounted = (entry_var as Dictionary).get("trigger", null) as RefCounted
				if trig != null:
					if trig == _active_trigger:
						active_removed = true
					trig.call("cleanup", true)
		_sector_entries.erase(clean_sid)
	if _sector_containers.has(clean_sid):
		var cont: Node3D = _sector_containers[clean_sid] as Node3D
		if cont != null and is_instance_valid(cont):
			if cont.get_parent() != null:
				cont.get_parent().remove_child(cont)
			cont.free()
		_sector_containers.erase(clean_sid)
	if active_removed:
		_commit_active_state(false, {}, "", null)


func clear_all_triggers() -> void:
	_clear_internal(true)


func get_active_trigger_info() -> Dictionary:
	return _active_info.duplicate(true) if _active_present else {}


func get_trigger_count() -> int:
	var total: int = 0
	for sid: Variant in _sector_entries.keys():
		var arr: Variant = _sector_entries[sid]
		if arr is Array:
			total += (arr as Array).size()
	return total


func execute_active_interact() -> bool:
	if not _active_present or _active_trigger == null or not bool(_active_info.get("can_trigger", false)):
		return false
	var trig_id: String = str(_active_info.get("trigger_id", ""))
	var kind: String = _active_kind
	var summary: Dictionary = {}
	if kind == KIND_FUEL:
		summary = (_active_trigger as _FuelPadScript).execute(_bus_ctrl)
	elif kind == KIND_REPAIR:
		summary = (_active_trigger as _RepairBayScript).execute(_bus_ctrl)
	elif kind == KIND_REST:
		summary = (_active_trigger as _RestBayScript).execute(_bus_ctrl, _env_lighting)
	else:
		return false
	if EventBus != null:
		EventBus.field_interact_completed.emit(trig_id, kind, summary)
	step_interaction(0.0)
	return true


func step_interaction(delta: float) -> void:
	var dt: float = maxf(delta, 0.0)
	var bs: Dictionary = _read_bus_state()
	var has_bus: bool = bool(bs.get("valid", false))
	var bus_pos: Vector3 = bs.get("pos", Vector3.ZERO) as Vector3
	var route_bus_pos: Vector3 = bus_pos + _world_origin_offset
	var speed_kmh: float = float(bs.get("speed_kmh", 0.0))
	var parking_brake: bool = bool(bs.get("parking_brake", false))
	var fuel_ratio: float = float(bs.get("fuel_ratio", 0.5))
	var integrity_ratio: float = float(bs.get("integrity_ratio", 1.0))

	var best_prio: int = 999
	var best_info: Dictionary = {}
	var best_kind: String = ""
	var best_trig: RefCounted = null

	for sid: Variant in _sector_entries.keys():
		for entry_var: Variant in (_sector_entries[sid] as Array):
			if not (entry_var is Dictionary):
				continue
			var entry: Dictionary = entry_var as Dictionary
			var kind: String = str(entry.get("kind", ""))
			var trig: RefCounted = entry.get("trigger", null) as RefCounted
			if trig == null:
				continue
			var info: Dictionary = {}
			var prio: int = 999
			if kind == KIND_FUEL:
				var ft: _FuelPadScript = trig as _FuelPadScript
				if has_bus:
					info = ft.evaluate(route_bus_pos, speed_kmh, parking_brake, fuel_ratio)
				ft.step_visual(dt, not info.is_empty(), bool(info.get("can_trigger", false)))
				prio = 1
			elif kind == KIND_REPAIR:
				var rpt: _RepairBayScript = trig as _RepairBayScript
				if has_bus:
					info = rpt.evaluate(route_bus_pos, speed_kmh, parking_brake, integrity_ratio)
				rpt.step_visual(dt, not info.is_empty(), bool(info.get("can_trigger", false)))
				prio = 1
			elif kind == KIND_REST:
				var rt: _RestBayScript = trig as _RestBayScript
				if has_bus:
					info = rt.evaluate(route_bus_pos, speed_kmh, parking_brake)
				rt.step_visual(dt, not info.is_empty(), bool(info.get("can_trigger", false)))
				prio = 2
			elif kind == KIND_BOT:
				var bt: _BotLaneScript = trig as _BotLaneScript
				var res: Dictionary = bt.step(dt, route_bus_pos, speed_kmh, has_bus)
				if bool(res.get("auto_triggered", false)) and EventBus != null:
					EventBus.field_interact_completed.emit(bt.trigger_id, KIND_BOT, res.get("summary", {}) as Dictionary)
				info = res.get("info", {}) as Dictionary
				prio = 3
			elif kind == KIND_TURNAROUND:
				var tt: _TurnaroundScript = trig as _TurnaroundScript
				if has_bus:
					info = tt.evaluate(route_bus_pos)
				tt.step_visual(dt, not info.is_empty())
				prio = 4
			if not info.is_empty() and prio < best_prio:
				best_prio = prio; best_info = info; best_kind = kind; best_trig = trig

	_commit_active_state(best_trig != null and not best_info.is_empty(), best_info, best_kind, best_trig)


# --- Inspection & Diagnostic Helpers ---
func get_sector_trigger_count(sector_id: String) -> int:
	var arr: Variant = _sector_entries.get(sector_id.strip_edges(), null)
	return (arr as Array).size() if arr is Array else 0


func get_loaded_sector_ids() -> PackedStringArray:
	var out := PackedStringArray()
	for sid: Variant in _sector_entries.keys():
		out.append(str(sid))
	return out


func get_trigger_by_id(trigger_id: String) -> RefCounted:
	var clean_id: String = trigger_id.strip_edges()
	if clean_id.is_empty():
		return null
	for sid: Variant in _sector_entries.keys():
		for entry_var: Variant in (_sector_entries[sid] as Array):
			if entry_var is Dictionary and str((entry_var as Dictionary).get("id", "")) == clean_id:
				return (entry_var as Dictionary).get("trigger", null) as RefCounted
	return null


func get_estimated_draw_calls() -> int:
	var total: int = 0
	for sid: Variant in _sector_entries.keys():
		for entry_var: Variant in (_sector_entries[sid] as Array):
			if entry_var is Dictionary:
				var trig: RefCounted = (entry_var as Dictionary).get("trigger", null) as RefCounted
				if trig != null and trig.has_method("get_draw_call_count"):
					total += int(trig.call("get_draw_call_count"))
	return total


# --- Internal Helpers & Signal Discipline ---
func _set_signals_connected(enable: bool) -> void:
	if _signals_connected == enable or EventBus == null or not EventBus.has_signal("field_interact_requested"):
		return
	if enable and not EventBus.field_interact_requested.is_connected(_on_field_interact_requested):
		EventBus.field_interact_requested.connect(_on_field_interact_requested)
	elif not enable and EventBus.field_interact_requested.is_connected(_on_field_interact_requested):
		EventBus.field_interact_requested.disconnect(_on_field_interact_requested)
	_signals_connected = enable


func _on_field_interact_requested(trigger_id: String, kind: String) -> void:
	if not _active_present or _active_trigger == null:
		return
	var req_id: String = trigger_id.strip_edges()
	var req_kind: String = _normalize_kind(kind)
	if not req_id.is_empty() and req_id != str(_active_info.get("trigger_id", "")):
		return
	if not req_kind.is_empty() and req_kind != _active_kind:
		return
	execute_active_interact()


func _commit_active_state(next_active: bool, next_info: Dictionary, next_kind: String, next_trig: RefCounted) -> void:
	var changed: bool = (next_active != _active_present)
	if not changed and next_active:
		changed = not _infos_equal(_active_info, next_info)
	if not changed:
		_active_trigger = next_trig
		_active_kind = next_kind
		return
	_active_present = next_active
	_active_info = next_info.duplicate(true) if next_active else {}
	_active_kind = next_kind if next_active else ""
	_active_trigger = next_trig if next_active else null
	if EventBus != null and EventBus.has_signal("field_interact_available"):
		EventBus.field_interact_available.emit(_active_present, _active_info.duplicate(true))


func _clear_internal(free_nodes: bool) -> void:
	var was_active: bool = _active_present
	for sid: Variant in _sector_entries.keys():
		for entry_var: Variant in (_sector_entries[sid] as Array):
			if entry_var is Dictionary:
				var trig: RefCounted = (entry_var as Dictionary).get("trigger", null) as RefCounted
				if trig != null:
					trig.call("cleanup", free_nodes)
	_sector_entries.clear()
	if free_nodes:
		for sid: Variant in _sector_containers.keys():
			var cont: Node3D = _sector_containers[sid] as Node3D
			if cont != null and is_instance_valid(cont):
				if cont.get_parent() != null:
					cont.get_parent().remove_child(cont)
				cont.free()
	_sector_containers.clear()
	_active_present = false
	_active_info.clear()
	_active_kind = ""
	_active_trigger = null
	if free_nodes and was_active and EventBus != null and EventBus.has_signal("field_interact_available"):
		EventBus.field_interact_available.emit(false, {})


func _create_trigger(kind: String, cfg: Dictionary, sector_id: String, container: Node3D) -> RefCounted:
	var trig: RefCounted = null
	match kind:
		KIND_FUEL: trig = _FuelPadScript.new()
		KIND_REPAIR: trig = _RepairBayScript.new()
		KIND_REST: trig = _RestBayScript.new()
		KIND_BOT: trig = _BotLaneScript.new()
		KIND_TURNAROUND: trig = _TurnaroundScript.new()
	if trig != null:
		trig.call("configure", cfg, sector_id)
		trig.call("build_visual", container)
	return trig


func _read_bus_state() -> Dictionary:
	if _bus_ctrl == null or not is_instance_valid(_bus_ctrl):
		return {"valid": false}
	var phys: Node = _bus_ctrl.call("get_physics") as Node if _bus_ctrl.has_method("get_physics") else null
	var pos_node: Node3D = (phys as Node3D) if (phys != null and is_instance_valid(phys) and phys is Node3D) else (_bus_ctrl as Node3D if _bus_ctrl is Node3D else null)
	if pos_node == null:
		return {"valid": false}
	var bus_pos: Vector3 = pos_node.global_position if pos_node.is_inside_tree() else pos_node.position
	var speed_kmh: float = 0.0
	if phys != null and is_instance_valid(phys) and phys.has_method("get_speed_kmh"):
		speed_kmh = float(phys.call("get_speed_kmh"))
	elif _bus_ctrl.has_method("get_speed_kmh"):
		speed_kmh = float(_bus_ctrl.call("get_speed_kmh"))
	var parking_brake: bool = false
	if phys != null and is_instance_valid(phys) and phys.has_method("get_parking_brake"):
		parking_brake = bool(phys.call("get_parking_brake"))
	elif _bus_ctrl.has_method("get_parking_brake"):
		parking_brake = bool(_bus_ctrl.call("get_parking_brake"))
	var fuel_ratio: float = 0.5
	if phys != null and is_instance_valid(phys) and phys.has_method("get_fuel_ratio"):
		fuel_ratio = float(phys.call("get_fuel_ratio"))
	elif _bus_ctrl.has_method("get_fuel_ratio"):
		fuel_ratio = float(_bus_ctrl.call("get_fuel_ratio"))
	elif ProfileState != null:
		var bid: String = str(_bus_ctrl.call("get_bus_id")) if _bus_ctrl.has_method("get_bus_id") else ProfileState.active_bus_id
		fuel_ratio = ProfileState.get_bus_fuel_ratio(bid)
	var integrity_ratio: float = 1.0
	if phys != null and is_instance_valid(phys) and phys.has_method("get_integrity_ratio"):
		integrity_ratio = float(phys.call("get_integrity_ratio"))
	elif _bus_ctrl.has_method("get_integrity_ratio"):
		integrity_ratio = float(_bus_ctrl.call("get_integrity_ratio"))
	elif ProfileState != null:
		var bid_hp: String = str(_bus_ctrl.call("get_bus_id")) if _bus_ctrl.has_method("get_bus_id") else ProfileState.active_bus_id
		integrity_ratio = ProfileState.get_bus_integrity_ratio(bid_hp)
	return {"valid": true, "pos": bus_pos, "speed_kmh": speed_kmh, "parking_brake": parking_brake, "fuel_ratio": clampf(fuel_ratio, 0.0, 1.0), "integrity_ratio": clampf(integrity_ratio, 0.0, 1.0)}


static func _normalize_kind(raw_kind: String) -> String:
	match raw_kind.strip_edges().to_lower():
		"fuel", "fuel_pad", "gas", "gas_station": return KIND_FUEL
		"repair", "repair_bay", "garage", "repair_garage": return KIND_REPAIR
		"rest", "rest_bay", "rest_stop", "terminal", "terminal_bay": return KIND_REST
		"bot", "bot_lane", "toll", "toll_gate", "etc": return KIND_BOT
		"turnaround", "turnaround_zone", "frontier": return KIND_TURNAROUND
		_: return ""


static func _infos_equal(a: Dictionary, b: Dictionary) -> bool:
	if a.size() != b.size():
		return false
	for key: String in INFO_COMPARE_KEYS:
		if a.get(key) != b.get(key):
			return false
	return true
