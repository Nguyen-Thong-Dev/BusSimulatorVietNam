extends RefCounted

# Zero-Node Analytical 3D Ray-OBB & Sphere Interaction (v0.1.27)
# Handles the 8 Btn_* cockpit dashboard switches (1P), 3D SteeringWheel center-hub horn
# hit testing (1P), and 7 exterior door/luggage click targets (CHASE_3P).

const STEERING_HORN_HUB_RADIUS_M: float = 0.088
const STEERING_HORN_MAX_DIST_M: float = 2.0

const COCKPIT_BTN_NAMES: Array[String] = [
	"Btn_Headlights",
	"Btn_HighBeam",
	"Btn_Hazard",
	"Btn_Wiper",
	"Btn_DoorFront",
	"Btn_DoorMid",
	"Btn_ParkingBrake",
	"Btn_Retarder",
]

const COCKPIT_BTN_ACTIONS: Array[String] = [
	"headlights",
	"high_beam",
	"hazard",
	"wiper",
	"door_front",
	"luggage_all",
	"parking_brake",
	"retarder",
]

const LUGGAGE_DOOR_NAMES: Array[String] = [
	"LuggageDoor_L1",
	"LuggageDoor_L2",
	"LuggageDoor_L3",
	"LuggageDoor_R1",
	"LuggageDoor_R2",
	"LuggageDoor_R3",
]

var _cockpit_btn_nodes: Array[Node3D] = []
var _cockpit_btn_aabbs: Array[AABB] = []
var _exterior_door_nodes: Array[Node3D] = []
var _exterior_door_aabbs: Array[AABB] = []
var _exterior_door_ids: PackedStringArray = PackedStringArray()
var _steering_wheel_node: Node3D = null


func cleanup() -> void:
	_cockpit_btn_nodes.clear()
	_cockpit_btn_aabbs.clear()
	_exterior_door_nodes.clear()
	_exterior_door_aabbs.clear()
	_exterior_door_ids.clear()
	_steering_wheel_node = null


func cache_targets(bus_visual: Node3D) -> void:
	cleanup()
	if bus_visual == null:
		return

	_steering_wheel_node = bus_visual.find_child("SteeringWheel", true, false) as Node3D

	for b_name: String in COCKPIT_BTN_NAMES:
		var bn: Node3D = bus_visual.find_child(b_name, true, false) as Node3D
		_cockpit_btn_nodes.append(bn)
		if bn is MeshInstance3D and (bn as MeshInstance3D).mesh != null:
			_cockpit_btn_aabbs.append((bn as MeshInstance3D).mesh.get_aabb().grow(0.014))
		else:
			_cockpit_btn_aabbs.append(AABB(Vector3(-0.025, -0.025, -0.025), Vector3(0.05, 0.05, 0.05)))

	var df: Node3D = bus_visual.find_child("Door_Front", true, false) as Node3D
	if df != null:
		_exterior_door_nodes.append(df)
		_exterior_door_ids.append("Door_Front")
		if df is MeshInstance3D and (df as MeshInstance3D).mesh != null:
			_exterior_door_aabbs.append((df as MeshInstance3D).mesh.get_aabb().grow(0.03))
		else:
			_exterior_door_aabbs.append(AABB(Vector3(-0.2, -1.2, -0.9), Vector3(0.4, 2.4, 1.8)))

	for l_name: String in LUGGAGE_DOOR_NAMES:
		var ln: Node3D = bus_visual.find_child(l_name, true, false) as Node3D
		if ln != null:
			_exterior_door_nodes.append(ln)
			_exterior_door_ids.append(l_name)
			if ln is MeshInstance3D and (ln as MeshInstance3D).mesh != null:
				_exterior_door_aabbs.append((ln as MeshInstance3D).mesh.get_aabb().grow(0.03))
			else:
				_exterior_door_aabbs.append(AABB(Vector3(-0.15, -1.05, -0.76), Vector3(0.30, 1.08, 1.52)))


func get_steering_wheel_node() -> Node3D:
	return _steering_wheel_node if (_steering_wheel_node != null and is_instance_valid(_steering_wheel_node)) else null


func try_hit_cockpit_horn(screen_pos: Vector2, cam: Camera3D) -> bool:
	if cam == null or _steering_wheel_node == null or not is_instance_valid(_steering_wheel_node):
		return false
	if not _steering_wheel_node.is_visible_in_tree():
		return false
	var ray_orig: Vector3 = cam.project_ray_origin(screen_pos)
	var ray_dir: Vector3 = cam.project_ray_normal(screen_pos)
	var inv_xf: Transform3D = _steering_wheel_node.global_transform.affine_inverse()
	var loc_orig: Vector3 = inv_xf * ray_orig
	var loc_dir: Vector3 = inv_xf.basis * ray_dir
	var t_hit: float = _intersect_ray_sphere(loc_orig, loc_dir, Vector3.ZERO, STEERING_HORN_HUB_RADIUS_M, STEERING_HORN_MAX_DIST_M)
	return t_hit >= 0.0 and t_hit <= STEERING_HORN_MAX_DIST_M


func try_interact_cockpit(screen_pos: Vector2, cam: Camera3D, bus: Node, animator: Node) -> bool:
	if cam == null or _cockpit_btn_nodes.is_empty():
		return false
	var ray_orig: Vector3 = cam.project_ray_origin(screen_pos)
	var ray_dir: Vector3 = cam.project_ray_normal(screen_pos)

	var best_idx: int = -1
	var best_t: float = 2.4
	for i: int in range(_cockpit_btn_nodes.size()):
		var bn: Node3D = _cockpit_btn_nodes[i]
		if bn == null or not is_instance_valid(bn) or not bn.is_visible_in_tree():
			continue
		var inv_xf: Transform3D = bn.global_transform.affine_inverse()
		var loc_orig: Vector3 = inv_xf * ray_orig
		var loc_dir: Vector3 = inv_xf.basis * ray_dir
		var t_hit: float = _intersect_ray_aabb(loc_orig, loc_dir, _cockpit_btn_aabbs[i], best_t)
		if t_hit >= 0.0 and t_hit < best_t:
			best_t = t_hit
			best_idx = i

	if best_idx < 0:
		return false

	var btn_name: String = COCKPIT_BTN_NAMES[best_idx]
	var action_id: String = COCKPIT_BTN_ACTIONS[best_idx]
	if bus != null:
		match best_idx:
			0:
				bus.call("toggle_headlights")
			1:
				bus.call("toggle_high_beam")
			2:
				bus.call("toggle_hazard")
			3:
				bus.call("cycle_wipers")
			4:
				bus.call("toggle_front_door")
			5:
				bus.call("toggle_all_luggage_doors")
			6:
				bus.call("toggle_parking_brake")
			7:
				bus.call("cycle_retarder")

	if animator != null:
		animator.call("pulse_button", btn_name)
	if EventBus != null:
		EventBus.cockpit_button_pressed.emit(action_id)
	return true


func try_interact_exterior(screen_pos: Vector2, cam: Camera3D, camera_rig: Node, bus: Node) -> bool:
	if cam == null or _exterior_door_nodes.is_empty():
		return false
	if camera_rig != null and int(camera_rig.call("get_camera_mode")) != GameConstants.CameraMode.CHASE_3P:
		return false

	var ray_orig: Vector3 = cam.project_ray_origin(screen_pos)
	var ray_dir: Vector3 = cam.project_ray_normal(screen_pos)

	var best_idx: int = -1
	var best_t: float = 26.0
	for i: int in range(_exterior_door_nodes.size()):
		var dn: Node3D = _exterior_door_nodes[i]
		if dn == null or not is_instance_valid(dn) or not dn.is_visible_in_tree():
			continue
		var inv_xf: Transform3D = dn.global_transform.affine_inverse()
		var loc_orig: Vector3 = inv_xf * ray_orig
		var loc_dir: Vector3 = inv_xf.basis * ray_dir
		var t_hit: float = _intersect_ray_aabb(loc_orig, loc_dir, _exterior_door_aabbs[i], best_t)
		if t_hit >= 0.0 and t_hit < best_t:
			best_t = t_hit
			best_idx = i

	if best_idx < 0 or bus == null:
		return false

	var hit_id: String = _exterior_door_ids[best_idx]
	if hit_id == "Door_Front":
		return bool(bus.call("toggle_front_door"))
	for l_idx: int in range(LUGGAGE_DOOR_NAMES.size()):
		if LUGGAGE_DOOR_NAMES[l_idx] == hit_id:
			return bool(bus.call("toggle_single_luggage_door", l_idx))
	return false


func _intersect_ray_aabb(orig: Vector3, dir: Vector3, box: AABB, max_t: float) -> float:
	var t_min: float = 0.0
	var t_max: float = max_t
	var b_min: Vector3 = box.position
	var b_max: Vector3 = box.position + box.size

	for axis: int in range(3):
		var d: float = dir[axis]
		var o: float = orig[axis]
		if absf(d) < 0.00001:
			if o < b_min[axis] or o > b_max[axis]:
				return -1.0
		else:
			var inv_d: float = 1.0 / d
			var t1: float = (b_min[axis] - o) * inv_d
			var t2: float = (b_max[axis] - o) * inv_d
			if t1 > t2:
				var tmp: float = t1
				t1 = t2
				t2 = tmp
			if t1 > t_min:
				t_min = t1
			if t2 < t_max:
				t_max = t2
			if t_min > t_max:
				return -1.0
	return t_min


func _intersect_ray_sphere(orig: Vector3, dir: Vector3, center: Vector3, radius: float, max_t: float) -> float:
	var oc: Vector3 = orig - center
	var a: float = dir.dot(dir)
	if a < 0.000001:
		return -1.0
	var half_b: float = oc.dot(dir)
	var c: float = oc.dot(oc) - radius * radius
	var disc: float = half_b * half_b - a * c
	if disc < 0.0:
		return -1.0
	var sqrt_d: float = sqrt(disc)
	var t0: float = (-half_b - sqrt_d) / a
	var t1: float = (-half_b + sqrt_d) / a
	if t1 < 0.0 or t0 > max_t:
		return -1.0
	return maxf(t0, 0.0)
