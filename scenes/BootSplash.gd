class_name BootSplash
extends Control

# Fast-Presenting 2D iOS/Mobile Boot Loader (v0.1.9)
# - Pure 2D Control (0 3D nodes, 0 GLBs, 0 SubViewports, 0 emojis)
# - Presents Frame 1 immediately (< 30 ms) to dismiss the native Godot splash screen and
#   yield to the iOS CADisplayLink / UIKit run loop (preventing launch watchdog timeouts
#   and Godot #105921 splash-touch deadlocks).
# - Runs ProfileState.ensure_shader_cache_version_currency() before 3D shaders load, then
#   streams res://scenes/Main.tscn via ResourceLoader.load_threaded_request across yielded
#   frames with deterministic synchronous fallback and zero leaked orphan nodes.

const MAIN_SCENE_PATH: String = "res://scenes/Main.tscn"
const MAX_THREAD_WAIT_MSEC: int = 15000

var _stage: int = 0
var _progress: float = 0.0
var _threaded_active: bool = false
var _poll_frames: int = 0
var _thread_start_msec: int = 0
var _loaded_scene: PackedScene = null

var _card_style: StyleBoxFlat = null
var _boot_card: PanelContainer = null
var _status_label: Label = null
var _pct_label: Label = null
var _progress_track: ColorRect = null
var _progress_fill: ColorRect = null


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_ensure_ui()
	_stage = 0
	_threaded_active = false
	_poll_frames = 0
	_thread_start_msec = 0
	_loaded_scene = null
	_set_boot_status("Dang khoi tao he thong...", 0.0)
	set_process(true)


func _exit_tree() -> void:
	set_process(false)
	if _threaded_active:
		var st: ResourceLoader.ThreadLoadStatus = ResourceLoader.load_threaded_get_status(MAIN_SCENE_PATH)
		if st == ResourceLoader.THREAD_LOAD_IN_PROGRESS or st == ResourceLoader.THREAD_LOAD_LOADED:
			var _discard: Resource = ResourceLoader.load_threaded_get(MAIN_SCENE_PATH)
			_discard = null
		_threaded_active = false
	_loaded_scene = null
	if _boot_card != null and is_instance_valid(_boot_card):
		_boot_card.remove_theme_stylebox_override("panel")
	_card_style = null
	_boot_card = null
	_status_label = null
	_pct_label = null
	_progress_track = null
	_progress_fill = null


func get_boot_stage() -> int:
	return _stage


func get_load_progress() -> float:
	return _progress


func _process(_delta: float) -> void:
	match _stage:
		0:
			# Frame 1 has entered the tree and queued its lightweight 2D draw pass;
			# yield this frame to CADisplayLink/UIKit before requesting 3D scene load.
			_stage = 1
			return
		1:
			if ProfileState != null and ProfileState.has_method("ensure_shader_cache_version_currency"):
				ProfileState.call("ensure_shader_cache_version_currency")
			_set_boot_status("Dang tai tuyen duong & xe khach 3D...", 0.10)
			var err: Error = ResourceLoader.load_threaded_request(MAIN_SCENE_PATH)
			if err == OK:
				_threaded_active = true
				_poll_frames = 0
				_thread_start_msec = Time.get_ticks_msec()
				_stage = 2
			else:
				_threaded_active = false
				_stage = 3
			return
		2:
			_poll_frames += 1
			var elapsed_msec: int = Time.get_ticks_msec() - _thread_start_msec
			var prog: Array = []
			var st: ResourceLoader.ThreadLoadStatus = ResourceLoader.load_threaded_get_status(MAIN_SCENE_PATH, prog)
			if st == ResourceLoader.THREAD_LOAD_IN_PROGRESS:
				var raw_ratio: float = clampf(float(prog[0]), 0.0, 1.0) if prog.size() > 0 else 0.0
				var time_floor: float = minf(0.45, float(maxi(elapsed_msec, 0)) / 1200.0)
				var mapped: float = clampf(0.12 + maxf(raw_ratio, time_floor) * 0.80, 0.12, 0.92)
				_set_progress(maxf(_progress, mapped))
				if elapsed_msec > MAX_THREAD_WAIT_MSEC:
					_loaded_scene = ResourceLoader.load_threaded_get(MAIN_SCENE_PATH) as PackedScene
					_threaded_active = false
					_stage = 3
			elif st == ResourceLoader.THREAD_LOAD_LOADED:
				var res: Resource = ResourceLoader.load_threaded_get(MAIN_SCENE_PATH)
				_loaded_scene = res as PackedScene
				_threaded_active = false
				_set_progress(maxf(_progress, 0.92))
				_stage = 3
			else:
				# THREAD_LOAD_FAILED or THREAD_LOAD_INVALID_RESOURCE -> deterministic sync fallback
				_threaded_active = false
				_stage = 3
			return
		3:
			if _loaded_scene == null:
				_loaded_scene = ResourceLoader.load(MAIN_SCENE_PATH, "PackedScene") as PackedScene
			_set_boot_status("Dang vao buong lai...", 1.0)
			_stage = 4
			return
		4:
			_stage = 5
			set_process(false)
			_transition_to_main_scene()
			return
		_:
			set_process(false)


func _transition_to_main_scene() -> void:
	var next_scene: PackedScene = _loaded_scene
	_loaded_scene = null
	if next_scene == null:
		_set_boot_status("Khong the tai Main.tscn", 1.0)
		return

	var tree: SceneTree = get_tree()
	if tree != null and tree.current_scene == self:
		tree.change_scene_to_packed(next_scene)
		return

	var parent_node: Node = get_parent()
	if parent_node != null:
		var main_node: Node = next_scene.instantiate()
		parent_node.add_child(main_node)
		if tree != null:
			tree.current_scene = main_node
		parent_node.remove_child(self)
		queue_free()


func _set_boot_status(status_text: String, progress_value: float) -> void:
	if _status_label != null:
		_status_label.text = status_text
	_set_progress(progress_value)


func _set_progress(progress_value: float) -> void:
	_progress = clampf(progress_value, 0.0, 1.0)
	if _progress_fill != null:
		_progress_fill.anchor_left = 0.0
		_progress_fill.anchor_top = 0.0
		_progress_fill.anchor_right = _progress
		_progress_fill.anchor_bottom = 1.0
		_progress_fill.offset_left = 0.0
		_progress_fill.offset_top = 0.0
		_progress_fill.offset_right = 0.0
		_progress_fill.offset_bottom = 0.0
	if _pct_label != null:
		_pct_label.text = "%d%%" % int(round(_progress * 100.0))


func _ensure_ui() -> void:
	var backdrop: ColorRect = get_node_or_null("Backdrop") as ColorRect
	if backdrop == null:
		backdrop = ColorRect.new()
		backdrop.name = "Backdrop"
		backdrop.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		backdrop.color = Color(0.05, 0.07, 0.11, 1.0)
		add_child(backdrop)

	var center_wrap: CenterContainer = get_node_or_null("CenterWrap") as CenterContainer
	if center_wrap == null:
		center_wrap = CenterContainer.new()
		center_wrap.name = "CenterWrap"
		center_wrap.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		add_child(center_wrap)

	_boot_card = center_wrap.get_node_or_null("BootCard") as PanelContainer
	if _boot_card == null:
		_boot_card = PanelContainer.new()
		_boot_card.name = "BootCard"
		_boot_card.custom_minimum_size = Vector2(520.0, 210.0)
		center_wrap.add_child(_boot_card)

	_card_style = StyleBoxFlat.new()
	_card_style.bg_color = Color(0.08, 0.11, 0.17, 0.98)
	_card_style.border_color = Color(0.28, 0.48, 0.68, 0.88)
	_card_style.set_border_width_all(2)
	_card_style.set_corner_radius_all(12)
	_card_style.content_margin_left = 28.0
	_card_style.content_margin_right = 28.0
	_card_style.content_margin_top = 22.0
	_card_style.content_margin_bottom = 22.0
	_boot_card.add_theme_stylebox_override("panel", _card_style)

	var vbox: VBoxContainer = _boot_card.get_node_or_null("CardVBox") as VBoxContainer
	if vbox == null:
		vbox = VBoxContainer.new()
		vbox.name = "CardVBox"
		vbox.alignment = BoxContainer.ALIGNMENT_CENTER
		vbox.add_theme_constant_override("separation", 12)
		_boot_card.add_child(vbox)

	var title_lbl: Label = vbox.get_node_or_null("TitleLabel") as Label
	if title_lbl == null:
		title_lbl = Label.new()
		title_lbl.name = "TitleLabel"
		title_lbl.text = "BUS SIMULATOR VIET NAM"
		title_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		title_lbl.add_theme_font_size_override("font_size", 24)
		title_lbl.add_theme_color_override("font_color", Color(0.95, 0.98, 1.0, 1.0))
		vbox.add_child(title_lbl)

	var sub_lbl: Label = vbox.get_node_or_null("SubtitleLabel") as Label
	if sub_lbl == null:
		sub_lbl = Label.new()
		sub_lbl.name = "SubtitleLabel"
		sub_lbl.text = "Xe Khach Giuong Nam - v0.1.9"
		sub_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		sub_lbl.add_theme_font_size_override("font_size", 14)
		sub_lbl.add_theme_color_override("font_color", Color(0.56, 0.80, 0.98, 0.95))
		vbox.add_child(sub_lbl)

	var divider: ColorRect = vbox.get_node_or_null("Divider") as ColorRect
	if divider == null:
		divider = ColorRect.new()
		divider.name = "Divider"
		divider.custom_minimum_size = Vector2(0.0, 1.0)
		divider.color = Color(0.24, 0.38, 0.54, 0.55)
		vbox.add_child(divider)

	var status_row: HBoxContainer = vbox.get_node_or_null("StatusRow") as HBoxContainer
	if status_row == null:
		status_row = HBoxContainer.new()
		status_row.name = "StatusRow"
		status_row.add_theme_constant_override("separation", 8)
		vbox.add_child(status_row)

	_status_label = status_row.get_node_or_null("StatusLabel") as Label
	if _status_label == null:
		_status_label = Label.new()
		_status_label.name = "StatusLabel"
		_status_label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		_status_label.text = "Dang khoi tao he thong..."
		_status_label.add_theme_font_size_override("font_size", 13)
		_status_label.add_theme_color_override("font_color", Color(0.82, 0.88, 0.95, 1.0))
		status_row.add_child(_status_label)

	_pct_label = status_row.get_node_or_null("PctLabel") as Label
	if _pct_label == null:
		_pct_label = Label.new()
		_pct_label.name = "PctLabel"
		_pct_label.custom_minimum_size = Vector2(48.0, 0.0)
		_pct_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		_pct_label.text = "0%"
		_pct_label.add_theme_font_size_override("font_size", 13)
		_pct_label.add_theme_color_override("font_color", Color(0.46, 0.88, 1.0, 1.0))
		status_row.add_child(_pct_label)

	_progress_track = vbox.get_node_or_null("ProgressTrack") as ColorRect
	if _progress_track == null:
		_progress_track = ColorRect.new()
		_progress_track.name = "ProgressTrack"
		_progress_track.custom_minimum_size = Vector2(464.0, 12.0)
		_progress_track.color = Color(0.11, 0.16, 0.23, 1.0)
		vbox.add_child(_progress_track)

	_progress_fill = _progress_track.get_node_or_null("ProgressFill") as ColorRect
	if _progress_fill == null:
		_progress_fill = ColorRect.new()
		_progress_fill.name = "ProgressFill"
		_progress_fill.color = Color(0.20, 0.74, 0.96, 1.0)
		_progress_track.add_child(_progress_fill)
