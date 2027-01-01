extends RefCounted

# Modular Asset-Only .pck DLC / Map Pack Manager Modal (v0.1.22 — ADR-0002 / ADR-0007)
# Submodule of scenes/MainMenu.gd: lists manifest packs, live status & SHA-256/download
# progress, triggers fetch/download/cancel/mount/delete via DLCManager, and renders an
# offline-ready empty state card when no expansion packs are published yet.

const _MenuTopBarScript := preload("res://ui/menu/MenuTopBar.gd")
const _MenuSoonDialogsScript := preload("res://ui/menu/MenuSoonDialogs.gd")

const KIND_META: Dictionary = {
	"route": {"key": "dlc_kind_route", "style": "pill_route", "col": Color(0.76, 1.0, 0.82, 1.0)},
	"fleet": {"key": "dlc_kind_fleet", "style": "pill_fleet", "col": Color(1.0, 0.88, 0.62, 1.0)},
	"media": {"key": "dlc_kind_media", "style": "pill_media", "col": Color(0.80, 0.90, 1.0, 1.0)},
}

var _host: Control = null
var _styles: Dictionary = {}
var _local_styles: Dictionary = {}
var _callbacks: Dictionary = {}
var _modal: Control = null
var _card: PanelContainer = null
var _lbl_title: Label = null
var _btn_refresh: Button = null
var _btn_close: Button = null
var _lbl_summary: Label = null
var _scroll: ScrollContainer = null
var _pack_list: VBoxContainer = null

var _buttons: Array[Button] = []
var _panels: Array[PanelContainer] = []
var _atlas_textures: Array[AtlasTexture] = []
var _row_buttons: Array[Button] = []
var _row_panels: Array[PanelContainer] = []
var _row_atlases: Array[AtlasTexture] = []
var _row_progress_bars: Dictionary = {}
var _row_status_labels: Dictionary = {}
var _pack_progress: Dictionary = {}
var _signals_connected: bool = false
var _refresh_seq: int = 0

func build(host: Control, styles: Dictionary, callbacks: Dictionary) -> void:
	_host = host; _styles = styles; _callbacks = callbacks
	_init_local_styles()

	_modal = _MenuSoonDialogsScript.create_modal_backdrop(host, "DlcManagerDialog")
	var center: CenterContainer = _modal.get_node("Center") as CenterContainer
	_card = _add_panel(center, "DlcCard", _get_panel_style("panel_matte", "matte", 22.0, 18.0), _panels)
	_card.custom_minimum_size = Vector2(860.0, 590.0)

	var root_v: VBoxContainer = _add_box(_card, VBoxContainer.new(), 12) as VBoxContainer

	# --- Header Row: Title + Refresh + 50x50 Crimson Close X ---
	var hdr: HBoxContainer = _add_box(root_v, HBoxContainer.new(), 10, true) as HBoxContainer
	_lbl_title = _add_label(hdr, "", 20, GameTheme.COL_TEXT_AMBER, true, true, true)
	_lbl_title.name = "DlcTitleLabel"
	_lbl_title.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS

	_btn_refresh = _make_styled_btn("", "steel", Vector2(174.0, 46.0), 15, false, _buttons)
	_btn_refresh.name = "DlcRefreshButton"
	_btn_refresh.pressed.connect(_on_refresh_pressed)
	hdr.add_child(_btn_refresh)

	_btn_close = _MenuTopBarScript.make_icon_btn("exit_x", "crimson", Vector2(50.0, 50.0), 11.0, _buttons, _atlas_textures)
	_btn_close.name = "CloseDlcButton"
	_btn_close.pressed.connect(close)
	hdr.add_child(_btn_close)

	var hdr_sep: ColorRect = ColorRect.new()
	hdr_sep.custom_minimum_size = Vector2(0.0, 2.0)
	hdr_sep.color = Color(0.95, 0.56, 0.08, 0.72)
	hdr_sep.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root_v.add_child(hdr_sep)

	# --- Sculpted Inset Summary Bar + Stage Badge ---
	var summary_bar: PanelContainer = _add_panel(root_v, "DlcSummaryBar", _get_panel_style("panel_inset_tight", "inset", 14.0, 8.0), _panels)
	var sum_row: HBoxContainer = _add_box(summary_bar, HBoxContainer.new(), 10, true) as HBoxContainer
	_lbl_summary = _add_label(sum_row, "", 14, GameTheme.COL_TEXT_PRIMARY, false, true, true)
	_lbl_summary.name = "DlcSummaryLabel"
	_lbl_summary.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	var stage_pill: PanelContainer = _add_panel(sum_row, "DlcStageBadge", _local_styles["pill_stage"] as StyleBox, _panels)
	_add_label(stage_pill, "Asset-Only .pck", 12, GameTheme.COL_AMBER_BRIGHT, true, true)

	# --- Smooth Vertical ScrollContainer Body ---
	_scroll = ScrollContainer.new()
	_scroll.name = "DlcPackScroll"
	_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	_scroll.vertical_scroll_mode = ScrollContainer.SCROLL_MODE_AUTO
	_scroll.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_scroll.follow_focus = false
	root_v.add_child(_scroll)

	_pack_list = _add_box(_scroll, VBoxContainer.new(), 10, false, true) as VBoxContainer
	_pack_list.name = "DlcPackList"
	_pack_list.size_flags_vertical = Control.SIZE_EXPAND_FILL

	_set_eventbus_connected(true)
	apply_localized_texts()

func open() -> void:
	GameTheme.emit_ui_sfx("ui_click")
	_invoke_cb("cancel_drag")
	apply_localized_texts()
	if _host != null:
		apply_layout(_host.get_viewport_rect().size)
	if _modal != null:
		_modal.visible = true

func close() -> void:
	GameTheme.emit_ui_sfx("ui_back")
	if _modal != null:
		_modal.visible = false

func is_open() -> bool:
	return _modal != null and _modal.visible

func apply_layout(vp_sz: Vector2) -> void:
	if _card == null:
		return
	var sz: Vector2 = vp_sz if (vp_sz.x > 1.0 and vp_sz.y > 1.0) else Vector2(1280.0, 720.0)
	_card.custom_minimum_size = Vector2(clampf(minf(860.0, sz.x - 48.0), 540.0, 860.0), clampf(minf(590.0, sz.y - 44.0), 440.0, 590.0))

func apply_localized_texts() -> void:
	if _lbl_title != null:
		_lbl_title.text = _loc("dlc_title")
	if _btn_refresh != null:
		_btn_refresh.text = _loc("dlc_refresh_btn")
	refresh_packs()

func refresh_packs() -> void:
	_refresh_seq += 1
	if _pack_list == null or not is_instance_valid(_pack_list):
		return
	_clear_pack_rows()

	var packs: Array[Dictionary] = DLCManager.list_packs() if DLCManager != null else [] as Array[Dictionary]
	var info: Dictionary = DLCManager.get_manifest_info() if DLCManager != null else {}
	var base_ver: String = str(info.get("base_version", "")).strip_edges()
	if base_ver.is_empty():
		base_ver = str(ProjectSettings.get_setting("application/config/version", "0.1.22")).strip_edges()
	var mounted_cnt: int = 0
	for p: Dictionary in packs:
		if bool(p.get("mounted", false)):
			mounted_cnt += 1
	if _lbl_summary != null:
		_lbl_summary.text = Localization.tf("dlc_summary_fmt", [base_ver, mounted_cnt, packs.size()]) if Localization != null else ("Base v%s | %d/%d" % [base_ver, mounted_cnt, packs.size()])

	if packs.is_empty():
		_build_empty_state_card()
		return
	for pack: Dictionary in packs:
		_build_pack_card(pack)

func cleanup() -> void:
	_set_eventbus_connected(false)
	_clear_pack_rows()
	for b: Button in _buttons:
		if b != null and is_instance_valid(b):
			_disconnect_all(b.pressed)
	_MenuTopBarScript.clear_tracked_buttons(_buttons)
	_MenuTopBarScript.clear_tracked_panels(_panels)
	_MenuTopBarScript.clear_tracked_atlases(_atlas_textures)
	_pack_progress.clear(); _local_styles.clear(); _styles = {}; _callbacks.clear()
	_host = null; _modal = null; _card = null; _lbl_title = null
	_btn_refresh = null; _btn_close = null; _lbl_summary = null; _scroll = null; _pack_list = null

static func format_pack_size(byte_count: int) -> String:
	if byte_count <= 0:
		return "0 KB"
	if byte_count >= 1048576:
		return "%.1f MB" % (float(byte_count) / 1048576.0)
	return "%.0f KB" % maxf(float(byte_count) / 1024.0, 1.0)

func _build_empty_state_card() -> void:
	var card: PanelContainer = _add_panel(_pack_list, "DlcEmptyStateCard", _get_panel_style("panel_inset", "inset", 24.0, 22.0), _row_panels)
	card.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	card.size_flags_vertical = Control.SIZE_EXPAND_FILL

	var wrap: VBoxContainer = _add_box(card, VBoxContainer.new(), 12, true, true) as VBoxContainer
	wrap.size_flags_vertical = Control.SIZE_EXPAND_FILL

	var icon_at: AtlasTexture = GameTheme.make_icon_atlas_texture("tour_route")
	if icon_at != null:
		_row_atlases.append(icon_at)
		var icon_rect: TextureRect = TextureRect.new()
		icon_rect.texture = icon_at
		icon_rect.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		icon_rect.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		icon_rect.custom_minimum_size = Vector2(46.0, 46.0)
		icon_rect.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
		icon_rect.modulate = GameTheme.COL_AMBER_BRIGHT
		icon_rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
		wrap.add_child(icon_rect)

	var lbl_t: Label = _add_label(wrap, _loc("dlc_empty_title"), 18, GameTheme.COL_TEXT_GOOD, true, true)
	lbl_t.name = "DlcEmptyTitle"
	lbl_t.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	lbl_t.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART

	var lbl_b: Label = _add_label(wrap, _loc("dlc_empty_body"), 15, GameTheme.COL_TEXT_PRIMARY, false, false)
	lbl_b.name = "DlcEmptyBody"
	lbl_b.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	lbl_b.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	lbl_b.custom_minimum_size = Vector2(520.0, 0.0)

func _build_pack_card(pack: Dictionary) -> void:
	var pid: String = str(pack.get("id", "")).strip_edges()
	var kind: String = str(pack.get("kind", "media")).strip_edges().to_lower()
	var ver: String = str(pack.get("version", "0.1.0")).strip_edges()
	var status_code: int = int(pack.get("status_code", GameConstants.DlcPackStatus.NOT_INSTALLED))
	var is_mounted: bool = bool(pack.get("mounted", false))
	var is_installed: bool = bool(pack.get("installed", false))

	var card: PanelContainer = _add_panel(_pack_list, "DlcPackCard_" + pid, _get_panel_style("panel_inset", "inset", 14.0, 10.0), _row_panels)
	card.size_flags_horizontal = Control.SIZE_EXPAND_FILL

	var card_v: VBoxContainer = _add_box(card, VBoxContainer.new(), 8) as VBoxContainer
	var top_row: HBoxContainer = _add_box(card_v, HBoxContainer.new(), 10, true) as HBoxContainer
	var info_v: VBoxContainer = _add_box(top_row, VBoxContainer.new(), 4, false, true) as VBoxContainer

	var title_row: HBoxContainer = _add_box(info_v, HBoxContainer.new(), 8, true) as HBoxContainer
	var lbl_name: Label = _add_label(title_row, _resolve_pack_title(pack, pid), 16, GameTheme.COL_TEXT_PRIMARY, true, true, true)
	lbl_name.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS

	var k_meta: Dictionary = KIND_META.get(kind, KIND_META["media"]) as Dictionary
	var kind_pill: PanelContainer = _add_panel(title_row, "", _local_styles[str(k_meta["style"])] as StyleBox, _row_panels)
	_add_label(kind_pill, _loc(str(k_meta["key"])), 11, k_meta["col"] as Color, true, true)

	var meta_row: HBoxContainer = _add_box(info_v, HBoxContainer.new(), 12, false) as HBoxContainer
	_add_label(meta_row, "v%s  |  %s" % [ver, format_pack_size(int(pack.get("bytes", 0)))], 13, GameTheme.COL_TEXT_MUTED, false, false)

	var st_vis: Dictionary = _get_status_visual(status_code)
	if is_installed and (not is_mounted) and status_code == GameConstants.DlcPackStatus.NOT_INSTALLED:
		st_vis = {"key": "dlc_status_installed_unmounted", "col": GameTheme.COL_TEXT_AMBER}
	var st_text: String = _loc(str(st_vis["key"]))
	if status_code == GameConstants.DlcPackStatus.ERROR:
		var err_hint: String = _format_error_hint(_get_pack_error_code(pid, pack))
		if not err_hint.is_empty():
			st_text = "%s: %s" % [st_text, err_hint]
	var lbl_status: Label = _add_label(meta_row, st_text, 13, st_vis["col"] as Color, false, true, true)
	lbl_status.name = "StatusLabel_" + pid
	lbl_status.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	_row_status_labels[pid] = lbl_status

	# --- Context Action Buttons (46px thumb-sized) ---
	var act_row: HBoxContainer = _add_box(top_row, HBoxContainer.new(), 8, true) as HBoxContainer
	if status_code == GameConstants.DlcPackStatus.DOWNLOADING:
		_add_pack_btn(act_row, "CancelBtn_" + pid, "dlc_btn_cancel", "steel", 114.0, pid, "cancel")
	elif status_code != GameConstants.DlcPackStatus.VERIFYING:
		var needs_dl: bool = (
			status_code == GameConstants.DlcPackStatus.UPDATE_AVAILABLE
			or status_code == GameConstants.DlcPackStatus.ERROR
			or (status_code == GameConstants.DlcPackStatus.NOT_INSTALLED and not is_installed)
		)
		if needs_dl:
			_add_pack_btn(act_row, "DownloadBtn_" + pid, "dlc_btn_download", "emerald", 118.0, pid, "download")
		if is_installed and not is_mounted:
			_add_pack_btn(act_row, "MountBtn_" + pid, "dlc_btn_mount", "amber", 108.0, pid, "mount")
		if is_mounted or is_installed:
			_add_pack_btn(act_row, "DeleteBtn_" + pid, "dlc_btn_delete", "crimson", 104.0, pid, "delete")

	# --- Live Progress Bar (visible during DOWNLOADING or VERIFYING) ---
	var pb: ProgressBar = ProgressBar.new()
	pb.name = "ProgressBar_" + pid
	pb.min_value = 0.0; pb.max_value = 100.0; pb.step = 0.1; pb.show_percentage = true
	pb.custom_minimum_size = Vector2(0.0, 20.0)
	pb.add_theme_stylebox_override("background", _local_styles["pb_bg"] as StyleBox)
	pb.add_theme_stylebox_override("fill", _local_styles["pb_fill"] as StyleBox)
	pb.add_theme_font_override("font", GameTheme.get_font_body_bold())
	pb.add_theme_font_size_override("font_size", 11)
	pb.add_theme_color_override("font_color", GameTheme.COL_TEXT_PRIMARY)
	pb.visible = (status_code == GameConstants.DlcPackStatus.DOWNLOADING or status_code == GameConstants.DlcPackStatus.VERIFYING)
	if status_code == GameConstants.DlcPackStatus.VERIFYING:
		pb.value = 100.0
	elif _pack_progress.has(pid):
		var pr: Dictionary = _pack_progress[pid] as Dictionary
		pb.value = clampf((float(pr.get("dl", 0)) / float(maxi(int(pr.get("tot", 1)), 1))) * 100.0, 0.0, 100.0)
	card_v.add_child(pb)
	_row_progress_bars[pid] = pb

func _add_pack_btn(parent: HBoxContainer, btn_name: String, loc_key: String, variant: String, min_w: float, pid: String, action: String) -> void:
	var btn: Button = _make_styled_btn(_loc(loc_key), variant, Vector2(min_w, 46.0), 14, true, _row_buttons)
	btn.name = btn_name
	btn.pressed.connect(_on_pack_action.bind(pid, action))
	parent.add_child(btn)

func _on_refresh_pressed() -> void:
	GameTheme.emit_ui_sfx("ui_click")
	if DLCManager != null:
		DLCManager.fetch_manifest(GameConstants.DLC_REMOTE_MANIFEST_URL)
	refresh_packs()
	_show_toast(_loc("dlc_toast_refreshed"), 2.0)

func _on_pack_action(pid: String, action: String) -> void:
	if DLCManager == null:
		GameTheme.emit_ui_sfx("ui_back")
		_show_toast(_loc("dlc_toast_err"), 2.2)
		return
	var seq_before: int = _refresh_seq
	match action:
		"download":
			var err: Error = DLCManager.download_pack(pid)
			GameTheme.emit_ui_sfx("ui_confirm" if err == OK else "ui_back")
			if err != OK:
				_show_toast(_error_toast_text(pid), 3.2)
		"cancel":
			GameTheme.emit_ui_sfx("ui_back")
			_pack_progress.erase(pid)
			DLCManager.cancel_download(pid)
		"mount":
			var ok_m: bool = DLCManager.mount_pack(pid)
			GameTheme.emit_ui_sfx("ui_confirm" if ok_m else "ui_back")
			_show_toast(_loc("dlc_toast_mounted") if ok_m else _error_toast_text(pid), 2.2 if ok_m else 3.2)
		"delete":
			_pack_progress.erase(pid)
			var ok_d: bool = DLCManager.delete_pack(pid)
			GameTheme.emit_ui_sfx("ui_confirm" if ok_d else "ui_back")
			_show_toast(_loc("dlc_toast_deleted" if ok_d else "dlc_toast_err"), 2.2)
	if _refresh_seq == seq_before:
		refresh_packs()

func _on_pack_status_changed(pack_id: String, status_code: int) -> void:
	var was_active_dl: bool = _pack_progress.has(pack_id)
	if status_code != GameConstants.DlcPackStatus.DOWNLOADING and status_code != GameConstants.DlcPackStatus.VERIFYING:
		_pack_progress.erase(pack_id)
	if is_open():
		if status_code == GameConstants.DlcPackStatus.ERROR:
			_show_toast(_error_toast_text(pack_id), 3.2)
		elif status_code == GameConstants.DlcPackStatus.MOUNTED and was_active_dl:
			_show_toast(_loc("dlc_toast_mounted"), 2.4)
	refresh_packs()

func _on_pack_progress(pack_id: String, downloaded_bytes: int, total_bytes: int) -> void:
	_pack_progress[pack_id] = {"dl": downloaded_bytes, "tot": total_bytes}
	var pct: float = clampf((float(downloaded_bytes) / float(maxi(total_bytes, 1))) * 100.0, 0.0, 100.0)
	if _row_progress_bars.has(pack_id):
		var pb: ProgressBar = _row_progress_bars[pack_id] as ProgressBar
		if pb != null and is_instance_valid(pb):
			pb.visible = true; pb.value = pct
	if _row_status_labels.has(pack_id):
		var lbl: Label = _row_status_labels[pack_id] as Label
		if lbl != null and is_instance_valid(lbl):
			lbl.text = "%s (%s / %s)" % [_loc("dlc_status_downloading"), format_pack_size(downloaded_bytes), format_pack_size(total_bytes)]

func _clear_pack_rows() -> void:
	for b: Button in _row_buttons:
		if b != null and is_instance_valid(b):
			_disconnect_all(b.pressed)
	_MenuTopBarScript.clear_tracked_buttons(_row_buttons)
	_MenuTopBarScript.clear_tracked_panels(_row_panels)
	_MenuTopBarScript.clear_tracked_atlases(_row_atlases)
	for pb_v: Variant in _row_progress_bars.values():
		var pb: ProgressBar = pb_v as ProgressBar
		if pb != null and is_instance_valid(pb):
			pb.remove_theme_stylebox_override("background")
			pb.remove_theme_stylebox_override("fill")
	_row_progress_bars.clear(); _row_status_labels.clear()
	if _pack_list != null and is_instance_valid(_pack_list):
		for c: Node in _pack_list.get_children():
			_pack_list.remove_child(c); c.queue_free()

func _set_eventbus_connected(do_connect: bool) -> void:
	if EventBus == null or _signals_connected == do_connect:
		return
	for pair: Array in [
		[EventBus.dlc_pack_status_changed, _on_pack_status_changed],
		[EventBus.dlc_pack_progress, _on_pack_progress],
	]:
		var sig: Signal = pair[0] as Signal; var cb: Callable = pair[1] as Callable
		if do_connect and not sig.is_connected(cb): sig.connect(cb)
		elif not do_connect and sig.is_connected(cb): sig.disconnect(cb)
	_signals_connected = do_connect

func _init_local_styles() -> void:
	_local_styles = {
		"pill_stage": GameTheme.make_panel_box(Color(0.24, 0.16, 0.05, 0.90), Color(0.95, 0.58, 0.10, 0.72), 6, 1, 10.0, 3.0, 0),
		"pill_route": GameTheme.make_panel_box(Color(0.10, 0.34, 0.20, 0.92), Color(0.28, 0.78, 0.44, 0.72), 6, 1, 8.0, 2.0, 0),
		"pill_fleet": GameTheme.make_panel_box(Color(0.36, 0.22, 0.06, 0.92), Color(0.95, 0.62, 0.14, 0.75), 6, 1, 8.0, 2.0, 0),
		"pill_media": GameTheme.make_panel_box(Color(0.12, 0.24, 0.40, 0.92), Color(0.38, 0.64, 0.94, 0.72), 6, 1, 8.0, 2.0, 0),
		"pb_bg": GameTheme.make_panel_box(Color(0.08, 0.09, 0.12, 0.96), Color(0.32, 0.36, 0.44, 0.60), 6, 1, 0.0, 0.0, 0),
		"pb_fill": GameTheme.make_panel_box(GameTheme.COL_AMBER, GameTheme.COL_AMBER_BRIGHT, 6, 1, 0.0, 0.0, 0),
	}

func _get_panel_style(style_key: String, fallback_kind: String, pad_x: float, pad_y: float) -> StyleBox:
	var sb: StyleBox = _styles.get(style_key, null) as StyleBox
	if sb != null:
		return sb
	var cache_key: String = "fb_" + style_key
	if not _local_styles.has(cache_key):
		_local_styles[cache_key] = GameTheme.make_skin_panel(fallback_kind, pad_x, pad_y)
	return _local_styles[cache_key] as StyleBox

func _make_styled_btn(text: String, variant: String, min_sz: Vector2, font_sz: int, use_display: bool, track_list: Array[Button]) -> Button:
	var sb_n: StyleBox = _styles.get("btn_" + variant, null) as StyleBox
	if sb_n == null:
		return _MenuTopBarScript.make_skin_btn(text, variant, min_sz, font_sz, use_display, track_list, 12.0, 6.0)
	var btn: Button = Button.new()
	btn.text = text; btn.custom_minimum_size = min_sz
	var sb_h: StyleBox = _styles.get("btn_" + variant + "_hover", sb_n) as StyleBox
	var sb_p: StyleBox = _styles.get("btn_steel_pressed", sb_n) as StyleBox if variant == "steel" else sb_n
	for kv: Array in [["normal", sb_n], ["hover", sb_h], ["pressed", sb_p], ["disabled", sb_n]]:
		btn.add_theme_stylebox_override(kv[0], kv[1])
	GameTheme.style_button_fonts(btn, font_sz, use_display, true, GameTheme.COL_TEXT_PRIMARY)
	track_list.append(btn)
	return btn

func _add_panel(parent: Control, panel_name: String, sb: StyleBox, track: Array[PanelContainer]) -> PanelContainer:
	var p: PanelContainer = PanelContainer.new()
	if not panel_name.is_empty(): p.name = panel_name
	if sb != null: p.add_theme_stylebox_override("panel", sb)
	track.append(p); parent.add_child(p)
	return p

func _add_box(parent: Control, box: BoxContainer, sep: int, align_center: bool = false, exp_h: bool = false) -> BoxContainer:
	box.add_theme_constant_override("separation", sep)
	if align_center: box.alignment = BoxContainer.ALIGNMENT_CENTER
	if exp_h: box.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	parent.add_child(box)
	return box

func _add_label(parent: Control, text: String, sz: int, col: Color, use_disp: bool, bold: bool, exp_h: bool = false) -> Label:
	var lbl: Label = Label.new()
	lbl.text = text
	if exp_h: lbl.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	GameTheme.style_label(lbl, sz, col, use_disp, bold)
	parent.add_child(lbl)
	return lbl

func _resolve_pack_title(pack: Dictionary, fallback_id: String) -> String:
	var is_en: bool = Localization != null and Localization.get_language() == Localization.LANG_EN
	var primary: String = str(pack.get("title_en" if is_en else "title_vi", "")).strip_edges()
	if not primary.is_empty(): return primary
	var secondary: String = str(pack.get("title_vi" if is_en else "title_en", "")).strip_edges()
	return secondary if not secondary.is_empty() else fallback_id

func _get_status_visual(status_code: int) -> Dictionary:
	match status_code:
		GameConstants.DlcPackStatus.DOWNLOADING: return {"key": "dlc_status_downloading", "col": GameTheme.COL_TEXT_AMBER}
		GameConstants.DlcPackStatus.VERIFYING: return {"key": "dlc_status_verifying", "col": GameTheme.COL_TEXT_WARN}
		GameConstants.DlcPackStatus.MOUNTED: return {"key": "dlc_status_mounted", "col": GameTheme.COL_TEXT_GOOD}
		GameConstants.DlcPackStatus.UPDATE_AVAILABLE: return {"key": "dlc_status_update", "col": GameTheme.COL_AMBER_BRIGHT}
		GameConstants.DlcPackStatus.ERROR: return {"key": "dlc_status_error", "col": GameTheme.COL_TEXT_DANGER}
		_: return {"key": "dlc_status_not_installed", "col": GameTheme.COL_TEXT_MUTED}

func _disconnect_all(sig: Signal) -> void:
	for conn: Dictionary in sig.get_connections():
		sig.disconnect(conn["callable"])

func _invoke_cb(key: String) -> void:
	var cb: Variant = _callbacks.get(key, null)
	if cb is Callable and (cb as Callable).is_valid(): (cb as Callable).call()

func _show_toast(msg: String, duration_sec: float = 2.0) -> void:
	var cb: Variant = _callbacks.get("toast", null)
	if cb is Callable and (cb as Callable).is_valid(): (cb as Callable).call(msg, duration_sec)

func _get_pack_error_code(pid: String, pack: Dictionary = {}) -> String:
	var code: String = str(pack.get("last_error", "")).strip_edges()
	if code.is_empty() and DLCManager != null and DLCManager.has_method("get_last_error"):
		code = str(DLCManager.call("get_last_error", pid)).strip_edges()
	return code

func _format_error_hint(err_code: String) -> String:
	var c: String = err_code.strip_edges().to_lower()
	if c.is_empty():
		return ""
	if c.begins_with("http_result_") or c.begins_with("start_download_err_") or c == "download_failed":
		return _loc("dlc_err_network")
	match c:
		"insufficient_space", "dir_unreadable", "invalid_dir":
			return _loc("dlc_err_space")
		"base_version_too_old":
			return _loc("dlc_err_version")
		"sha256_mismatch", "size_mismatch", "invalid_pck_magic", "empty_file", "invalid_expected_sha256", "invalid_expected_bytes", "file_missing", "file_unreadable", "sha256_compute_failed", "verify_failed":
			return _loc("dlc_err_verify")
		"load_resource_pack_failed", "atomic_install_failed", "mount_failed", "install_failed":
			return _loc("dlc_err_mount")
		_:
			return ""

func _error_toast_text(pid: String) -> String:
	var hint: String = _format_error_hint(_get_pack_error_code(pid))
	return hint if not hint.is_empty() else _loc("dlc_toast_err")

func _loc(key: String) -> String:
	return Localization.t(key) if Localization != null else key
