extends RefCounted

# SettingsModal Sculpted Sub-Modals & Inline Toast Submodule (v0.1.22)
# Implements ControlsGuideDialog, AboutPrivacyDialog, ResetSettingsDialog,
# 2-Step ResetSaveDialog (Amber -> Crimson danger confirm), and inline ToastPanel.
# Zero orphan/resource leaks: all tracked buttons, icons & StyleBoxes cleaned in cleanup().

var _host: Control = null
var _modal: Node = null
var _shared_styles: Dictionary = {}
var _owned_styles: Dictionary = {}
var _panels: Array[PanelContainer] = []
var _buttons: Array[Button] = []

var _guide: Dictionary = {}
var _about: Dictionary = {}
var _rst_set: Dictionary = {}
var _rst_save: Dictionary = {}
var _reset_step: int = 1

var _toast_panel: PanelContainer = null
var _lbl_toast: Label = null
var _toast_timer: float = 0.0

func build(host: Control, modal: Node, styles: Dictionary) -> void:
	_host = host
	_modal = modal
	_shared_styles = styles
	_owned_styles = {
		"btn_danger": GameTheme.make_skin_button("crimson", 18.0, 8.0),
		"btn_danger_hover": GameTheme.make_skin_button("crimson_hover", 18.0, 8.0),
		"toast": GameTheme.make_skin_panel("glass_card", 18.0, 10.0),
	}
	if not _shared_styles.has("card"):
		_owned_styles["card"] = GameTheme.make_skin_panel("matte", 24.0, 16.0)
	if not _shared_styles.has("spec_box"):
		_owned_styles["spec_box"] = GameTheme.make_skin_panel("inset", 14.0, 6.0)

	_guide = _build_doc_dialog(host, "ControlsGuideDialog", _on_close_dialog.bind("guide"))
	_about = _build_doc_dialog(host, "AboutPrivacyDialog", _on_close_dialog.bind("about"))
	_build_reset_settings(host)
	_build_reset_save(host)
	_build_toast(host)

	var vp_sz: Vector2 = host.get_viewport_rect().size if host != null else Vector2(1280.0, 720.0)
	apply_layout(vp_sz)
	apply_translations()

func open_controls_guide() -> void:
	_open_doc(_guide)

func open_about_privacy() -> void:
	_open_doc(_about)

func open_reset_settings_confirm() -> void:
	_open_dialog(_rst_set)

func open_reset_save_confirm() -> void:
	_reset_step = 1
	_open_dialog(_rst_save)

func show_toast(msg: String, duration_sec: float = 2.0) -> void:
	if _lbl_toast != null:
		_lbl_toast.text = msg
	if _toast_panel != null:
		_toast_panel.visible = true
	_toast_timer = maxf(duration_sec, 0.5)

func tick(dt: float) -> void:
	if _toast_timer > 0.0:
		_toast_timer -= dt
		if _toast_timer <= 0.0:
			_toast_timer = 0.0
			if _toast_panel != null and is_instance_valid(_toast_panel):
				_toast_panel.visible = false

func is_any_open() -> bool:
	for d: Dictionary in [_guide, _about, _rst_set, _rst_save]:
		var dlg: Control = d.get("dlg") as Control
		if dlg != null and is_instance_valid(dlg) and dlg.visible:
			return true
	return false

func close_top_submodal() -> bool:
	for d: Dictionary in [_rst_save, _rst_set, _about, _guide]:
		var dlg: Control = d.get("dlg") as Control
		if dlg != null and is_instance_valid(dlg) and dlg.visible:
			dlg.visible = false
			if d == _rst_save:
				_reset_step = 1
			_sync_parent_card_visibility()
			GameTheme.emit_ui_sfx("ui_back")
			return true
	return false

func apply_layout(vp_sz: Vector2) -> void:
	var vp: Vector2 = vp_sz if (vp_sz.x > 1.0 and vp_sz.y > 1.0) else Vector2(1280.0, 720.0)
	var doc_sz: Vector2 = Vector2(clampf(minf(780.0, vp.x - 48.0), 540.0, 780.0), clampf(minf(564.0, vp.y - 44.0), 440.0, 564.0))
	var cf_w: float = clampf(minf(580.0, vp.x - 64.0), 420.0, 580.0)
	var cf_inner_w: float = maxf(260.0, cf_w - 56.0)
	_set_card_size(_guide, doc_sz, vp)
	_set_card_size(_about, doc_sz, vp)
	_set_confirm_label_widths(_rst_set, cf_inner_w)
	_set_confirm_label_widths(_rst_save, cf_inner_w)
	_set_card_size(_rst_set, Vector2(cf_w, 268.0), vp)
	_set_card_size(_rst_save, Vector2(cf_w, 276.0), vp)
	if _toast_panel != null and is_instance_valid(_toast_panel):
		var tw: float = clampf(minf(520.0, vp.x - 64.0), 320.0, 520.0)
		_toast_panel.position = Vector2((vp.x - tw) * 0.5, clampf(vp.y - 68.0, 16.0, vp.y - 60.0))
		_toast_panel.size = Vector2(tw, 48.0)

func apply_translations() -> void:
	for p: Array in [
		[_guide, "title", _loc("guide_title")], [_guide, "sec1", _loc("guide_sec_core")],
		[_guide, "body1", _loc("guide_body_core")], [_guide, "sec2", _loc("guide_sec_cockpit")],
		[_guide, "body2", _loc("guide_body_cockpit")], [_guide, "btn_close", _loc("menu_close")],
		[_rst_set, "title", _loc("reset_set_title")], [_rst_set, "body", _loc("reset_set_body")],
		[_rst_set, "btn_cancel", _loc("menu_cancel")], [_rst_set, "btn_confirm", _loc("set_reset_settings_btn")],
	]:
		_set_text(p[0], p[1], p[2])
	var app_ver: String = str(ProjectSettings.get_setting("application/config/version", "0.1.22"))
	for p2: Array in [
		[_about, "title", _loc("about_title")], [_about, "sec1", _loc("app_title")],
		[_about, "body1", _locf("about_body_credits", [app_ver])],
		[_about, "sec2", _loc("about_sec_privacy")], [_about, "body2", _loc("about_body_privacy")],
		[_about, "btn_close", _loc("menu_close")],
	]:
		_set_text(p2[0], p2[1], p2[2])
	_refresh_reset_save_ui()

func cleanup() -> void:
	for b: Button in _buttons:
		if b != null and is_instance_valid(b):
			for conn: Dictionary in b.pressed.get_connections():
				b.pressed.disconnect(conn["callable"])
			b.icon = null
			for k: String in ["normal", "hover", "pressed", "disabled"]:
				b.remove_theme_stylebox_override(k)
	for p: PanelContainer in _panels:
		if p != null and is_instance_valid(p):
			p.remove_theme_stylebox_override("panel")
	_sync_parent_card_visibility(true)
	_buttons.clear(); _panels.clear(); _owned_styles.clear(); _shared_styles = {}
	_guide.clear(); _about.clear(); _rst_set.clear(); _rst_save.clear()
	_toast_panel = null; _lbl_toast = null; _toast_timer = 0.0
	_host = null; _modal = null; _reset_step = 1

# --- Builders ---

func _build_doc_dialog(host: Control, dlg_name: String, close_cb: Callable) -> Dictionary:
	var sh: Dictionary = _create_dialog_shell(host, dlg_name, Vector2(760.0, 550.0))
	var root_v: VBoxContainer = sh["vbox"] as VBoxContainer
	var hdr: HBoxContainer = HBoxContainer.new()
	hdr.add_theme_constant_override("separation", 10); root_v.add_child(hdr)
	var pad_l: Control = Control.new()
	pad_l.custom_minimum_size = Vector2(48.0, 48.0); hdr.add_child(pad_l)
	var title: Label = _make_label(hdr, 20, GameTheme.COL_TEXT_AMBER, true, true, HORIZONTAL_ALIGNMENT_CENTER)
	title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	var btn_x: Button = _make_btn("", "btn_close", "btn_close_hover", 48.0, 48.0, 18, true, close_cb)
	btn_x.icon_alignment = HORIZONTAL_ALIGNMENT_CENTER
	var at: AtlasTexture = GameTheme.make_icon_atlas_texture("exit_x")
	if at != null:
		btn_x.icon = at; btn_x.expand_icon = true; btn_x.add_theme_constant_override("icon_max_width", 22)
	else:
		btn_x.text = "X"
	hdr.add_child(btn_x)
	_add_divider(root_v, GameTheme.COL_AMBER)

	var sc: ScrollContainer = ScrollContainer.new()
	sc.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	sc.vertical_scroll_mode = ScrollContainer.SCROLL_MODE_AUTO
	sc.follow_focus = true
	sc.size_flags_horizontal = Control.SIZE_EXPAND_FILL; sc.size_flags_vertical = Control.SIZE_EXPAND_FILL
	root_v.add_child(sc)
	var m: MarginContainer = MarginContainer.new()
	m.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	for ov: Array in [["margin_right", 10], ["margin_top", 4], ["margin_bottom", 4]]:
		m.add_theme_constant_override(ov[0], ov[1])
	sc.add_child(m)
	var body_v: VBoxContainer = VBoxContainer.new()
	body_v.size_flags_horizontal = Control.SIZE_EXPAND_FILL; body_v.add_theme_constant_override("separation", 12)
	m.add_child(body_v)
	var s1: Dictionary = _add_inset_section(body_v)
	var s2: Dictionary = _add_inset_section(body_v)

	var ftr: HBoxContainer = HBoxContainer.new()
	root_v.add_child(ftr)
	var sp: Control = Control.new()
	sp.size_flags_horizontal = Control.SIZE_EXPAND_FILL; ftr.add_child(sp)
	var btn_close: Button = _make_btn("", "btn_apply", "btn_apply_hover", 200.0, 50.0, 16, true, close_cb)
	ftr.add_child(btn_close)
	return {
		"dlg": sh["dlg"], "card": sh["card"], "scroll": sc, "title": title,
		"sec1": s1["title"], "body1": s1["body"], "sec2": s2["title"], "body2": s2["body"],
		"btn_close": btn_close,
	}

func _build_reset_settings(host: Control) -> void:
	_rst_set = _build_confirm_base(host, "ResetSettingsDialog", Vector2(560.0, 268.0), _on_close_dialog.bind("rst_set"))
	var btn_ok: Button = _make_btn("", "btn_active", "btn_active_hover", 190.0, 52.0, 16, true, _on_reset_set_confirm_pressed)
	btn_ok.name = "ResetSettingsConfirmButton"; btn_ok.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	(_rst_set["ftr"] as HBoxContainer).add_child(btn_ok)
	_rst_set["btn_confirm"] = btn_ok

func _build_reset_save(host: Control) -> void:
	_rst_save = _build_confirm_base(host, "ResetSaveDialog", Vector2(570.0, 276.0), _on_close_dialog.bind("rst_save"))
	var ftr: HBoxContainer = _rst_save["ftr"] as HBoxContainer
	var btn_next: Button = _make_btn("", "btn_active", "btn_active_hover", 200.0, 52.0, 16, true, _on_reset_save_next_pressed)
	btn_next.name = "ResetSaveNextButton"; btn_next.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	ftr.add_child(btn_next)
	var btn_final: Button = _make_btn("", "btn_danger", "btn_danger_hover", 200.0, 52.0, 16, true, _on_reset_save_final_pressed)
	btn_final.name = "ResetSaveFinalConfirmButton"; btn_final.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	btn_final.visible = false
	ftr.add_child(btn_final)
	_rst_save["btn_next"] = btn_next; _rst_save["btn_final"] = btn_final

func _build_confirm_base(host: Control, dlg_name: String, min_sz: Vector2, on_cancel: Callable) -> Dictionary:
	var sh: Dictionary = _create_dialog_shell(host, dlg_name, min_sz)
	var root_v: VBoxContainer = sh["vbox"] as VBoxContainer
	var inner_w: float = maxf(260.0, min_sz.x - 56.0)
	var title: Label = _make_label(root_v, 19, GameTheme.COL_TEXT_AMBER, true, true)
	title.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	title.custom_minimum_size = Vector2(inner_w, 0.0)
	var sep: ColorRect = _add_divider(root_v, GameTheme.COL_AMBER)
	var body: Label = _make_label(root_v, 15, GameTheme.COL_TEXT_PRIMARY, false, false)
	body.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	body.custom_minimum_size = Vector2(inner_w, 0.0)
	body.size_flags_vertical = Control.SIZE_EXPAND_FILL
	var ftr: HBoxContainer = HBoxContainer.new()
	ftr.add_theme_constant_override("separation", 12); root_v.add_child(ftr)
	var btn_cancel: Button = _make_btn("", "btn_normal", "btn_hover", 140.0, 52.0, 16, false, on_cancel)
	btn_cancel.size_flags_horizontal = Control.SIZE_EXPAND_FILL; ftr.add_child(btn_cancel)
	return {"dlg": sh["dlg"], "card": sh["card"], "title": title, "sep": sep, "body": body, "ftr": ftr, "btn_cancel": btn_cancel}

func _build_toast(host: Control) -> void:
	_toast_panel = PanelContainer.new()
	_toast_panel.name = "ToastPanel"; _toast_panel.visible = false
	_toast_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_toast_panel.add_theme_stylebox_override("panel", _get_sb("toast"))
	_panels.append(_toast_panel); host.add_child(_toast_panel)
	_lbl_toast = _make_label(_toast_panel, 16, GameTheme.COL_TEXT_PRIMARY, false, true, HORIZONTAL_ALIGNMENT_CENTER)
	_lbl_toast.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	_lbl_toast.mouse_filter = Control.MOUSE_FILTER_IGNORE

# --- Helpers ---

func _create_dialog_shell(host: Control, dlg_name: String, min_sz: Vector2) -> Dictionary:
	var wrap: Control = Control.new()
	wrap.name = dlg_name; wrap.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	wrap.mouse_filter = Control.MOUSE_FILTER_STOP; wrap.visible = false; host.add_child(wrap)
	var dim: ColorRect = ColorRect.new()
	dim.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	dim.color = Color(0.02, 0.03, 0.045, 0.74); dim.mouse_filter = Control.MOUSE_FILTER_STOP; wrap.add_child(dim)
	var card: PanelContainer = PanelContainer.new()
	card.name = "Card"; card.custom_minimum_size = min_sz; card.size = min_sz
	card.add_theme_stylebox_override("panel", _get_sb("card"))
	_panels.append(card); wrap.add_child(card)
	var root_v: VBoxContainer = VBoxContainer.new()
	root_v.add_theme_constant_override("separation", 10); card.add_child(root_v)
	return {"dlg": wrap, "card": card, "vbox": root_v}

func _add_inset_section(parent: VBoxContainer) -> Dictionary:
	var pnl: PanelContainer = PanelContainer.new()
	pnl.size_flags_horizontal = Control.SIZE_EXPAND_FILL; pnl.add_theme_stylebox_override("panel", _get_sb("spec_box"))
	_panels.append(pnl); parent.add_child(pnl)
	var m: MarginContainer = MarginContainer.new()
	m.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	for side: Array in [["margin_left", 4], ["margin_right", 4], ["margin_top", 6], ["margin_bottom", 6]]:
		m.add_theme_constant_override(side[0], side[1])
	pnl.add_child(m)
	var v: VBoxContainer = VBoxContainer.new()
	v.size_flags_horizontal = Control.SIZE_EXPAND_FILL; v.add_theme_constant_override("separation", 6); m.add_child(v)
	var title: Label = _make_label(v, 16, GameTheme.COL_TEXT_AMBER, true, true)
	title.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	var body: Label = _make_label(v, 15, GameTheme.COL_TEXT_PRIMARY, false, false)
	body.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART; body.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	return {"title": title, "body": body}

func _add_divider(parent: VBoxContainer, col: Color) -> ColorRect:
	var sep: ColorRect = ColorRect.new()
	sep.custom_minimum_size = Vector2(0.0, 2.0); sep.color = col
	sep.mouse_filter = Control.MOUSE_FILTER_IGNORE; parent.add_child(sep)
	return sep

func _make_label(parent: Control, font_sz: int, col: Color, use_disp: bool, bold: bool, align: HorizontalAlignment = HORIZONTAL_ALIGNMENT_LEFT) -> Label:
	var lbl: Label = Label.new()
	lbl.horizontal_alignment = align; lbl.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	GameTheme.style_label(lbl, font_sz, col, use_disp, bold); parent.add_child(lbl)
	return lbl

func _make_btn(text: String, n_key: String, h_key: String, min_w: float, min_h: float, font_sz: int, use_disp: bool, cb: Callable) -> Button:
	var btn: Button = Button.new()
	btn.text = text; btn.custom_minimum_size = Vector2(min_w, min_h)
	GameTheme.style_button_fonts(btn, font_sz, use_disp, true, Color.WHITE)
	var sb_n: StyleBox = _get_sb(n_key); var sb_h: StyleBox = _get_sb(h_key)
	for kv: Array in [["normal", sb_n], ["hover", sb_h], ["pressed", sb_h], ["disabled", sb_n]]:
		btn.add_theme_stylebox_override(kv[0], kv[1])
	if cb.is_valid():
		btn.pressed.connect(cb)
	_buttons.append(btn)
	return btn

func _get_sb(key: String) -> StyleBox:
	if _owned_styles.has(key): return _owned_styles[key] as StyleBox
	if _shared_styles.has(key): return _shared_styles[key] as StyleBox
	var variant: String = "steel"
	if key.begins_with("btn_active"): variant = "amber_hover" if key.ends_with("_hover") else "amber"
	elif key.begins_with("btn_apply"): variant = "emerald_hover" if key.ends_with("_hover") else "emerald"
	elif key.begins_with("btn_close"): variant = "crimson_hover" if key.ends_with("_hover") else "crimson"
	elif key.ends_with("_hover"): variant = "steel_hover"
	var sb: StyleBox = GameTheme.make_skin_button(variant, 14.0, 6.0)
	_owned_styles[key] = sb
	return sb

func _open_doc(d: Dictionary) -> void:
	var sc: ScrollContainer = d.get("scroll") as ScrollContainer
	if sc != null: sc.scroll_vertical = 0
	_open_dialog(d)

func _open_dialog(d: Dictionary) -> void:
	_hide_all_dialogs()
	apply_translations()
	var dlg: Control = d.get("dlg") as Control
	if dlg != null:
		dlg.visible = true
		var vp: Vector2 = _host.get_viewport_rect().size if (_host != null and is_instance_valid(_host)) else Vector2(1280.0, 720.0)
		apply_layout(vp)
	_sync_parent_card_visibility()
	GameTheme.emit_ui_sfx("ui_click")

func _set_confirm_label_widths(d: Dictionary, inner_w: float) -> void:
	for k: String in ["title", "body"]:
		var lbl: Label = d.get(k) as Label
		if lbl != null and is_instance_valid(lbl):
			lbl.custom_minimum_size = Vector2(inner_w, 0.0)

func _set_card_size(d: Dictionary, sz: Vector2, vp_override: Vector2 = Vector2.ZERO) -> void:
	var card: PanelContainer = d.get("card") as PanelContainer
	if card == null or not is_instance_valid(card): return
	var vp: Vector2 = vp_override
	if (vp.x <= 1.0 or vp.y <= 1.0) and _host != null and is_instance_valid(_host):
		vp = _host.get_viewport_rect().size
	if vp.x <= 1.0 or vp.y <= 1.0: vp = Vector2(1280.0, 720.0)
	var clamped: Vector2 = Vector2(minf(sz.x, vp.x - 24.0), minf(sz.y, vp.y - 24.0))
	card.custom_minimum_size = clamped
	card.size = clamped
	card.position = Vector2(floor((vp.x - clamped.x) * 0.5), floor((vp.y - clamped.y) * 0.5))

func _set_text(d: Dictionary, key: String, txt: String) -> void:
	var n: Variant = d.get(key)
	if n is Label: (n as Label).text = txt
	elif n is Button: (n as Button).text = txt

func _sync_parent_card_visibility(force_show: bool = false) -> void:
	if _modal == null or not is_instance_valid(_modal): return
	var p_card: Control = _modal.get("_card") as Control
	if p_card != null and is_instance_valid(p_card):
		p_card.visible = true if force_show else (not is_any_open())

func _hide_all_dialogs() -> void:
	for d: Dictionary in [_guide, _about, _rst_set, _rst_save]:
		var dlg: Control = d.get("dlg") as Control
		if dlg != null and is_instance_valid(dlg): dlg.visible = false
	_sync_parent_card_visibility(true)

func _refresh_reset_save_ui() -> void:
	var step2: bool = (_reset_step == 2)
	var title: Label = _rst_save.get("title") as Label
	if title != null:
		title.text = _loc("reset_save_title_2" if step2 else "reset_save_title_1")
		title.add_theme_color_override("font_color", GameTheme.COL_TEXT_DANGER if step2 else GameTheme.COL_TEXT_AMBER)
	var sep: ColorRect = _rst_save.get("sep") as ColorRect
	if sep != null: sep.color = GameTheme.COL_RED_CLOSE_HL if step2 else GameTheme.COL_AMBER
	_set_text(_rst_save, "body", _loc("reset_save_body_2" if step2 else "reset_save_body_1"))
	_set_text(_rst_save, "btn_cancel", _loc("menu_cancel"))
	var b_next: Button = _rst_save.get("btn_next") as Button
	if b_next != null: b_next.text = _loc("reset_save_next_btn"); b_next.visible = not step2
	var b_fin: Button = _rst_save.get("btn_final") as Button
	if b_fin != null: b_fin.text = _loc("reset_save_confirm_btn"); b_fin.visible = step2

# --- Callbacks ---

func _on_close_dialog(which: String) -> void:
	GameTheme.emit_ui_sfx("ui_back")
	if which == "rst_save": _reset_step = 1
	var target: Dictionary = _guide if which == "guide" else (_about if which == "about" else (_rst_set if which == "rst_set" else _rst_save))
	var dlg: Control = target.get("dlg") as Control
	if dlg != null: dlg.visible = false
	_sync_parent_card_visibility()

func _on_reset_set_confirm_pressed() -> void:
	if ProfileState != null:
		ProfileState.reset_settings_only(); ProfileState.save_profile()
	if EventBus != null: EventBus.settings_changed.emit()
	if _modal != null and is_instance_valid(_modal) and _modal.has_method("on_language_changed"):
		_modal.call("on_language_changed")
	var dlg: Control = _rst_set.get("dlg") as Control
	if dlg != null: dlg.visible = false
	_sync_parent_card_visibility()
	GameTheme.emit_ui_sfx("ui_confirm")
	show_toast(_loc("reset_set_done"), 2.4)

func _on_reset_save_next_pressed() -> void:
	_reset_step = 2; _refresh_reset_save_ui()
	if _host != null and is_instance_valid(_host): apply_layout(_host.get_viewport_rect().size)
	GameTheme.emit_ui_sfx("ui_click")

func _on_reset_save_final_pressed() -> void:
	if _reset_step != 2: return
	var prev_lang: String = ProfileState.language if ProfileState != null else "vi"
	if ProfileState != null:
		ProfileState.wipe_save_and_reset()
		if ProfileState.language != prev_lang and EventBus != null:
			EventBus.language_changed.emit(ProfileState.language)
	if _modal != null and is_instance_valid(_modal) and _modal.has_method("on_language_changed"):
		_modal.call("on_language_changed")
	_reset_step = 1; apply_translations()
	var dlg: Control = _rst_save.get("dlg") as Control
	if dlg != null: dlg.visible = false
	_sync_parent_card_visibility()
	GameTheme.emit_ui_sfx("ui_confirm")
	show_toast(_loc("reset_save_done"), 2.6)

func _loc(key: String) -> String: return Localization.t(key) if Localization != null else key
func _locf(key: String, args: Array) -> String:
	return Localization.tf(key, args) if Localization != null else (key % args if not args.is_empty() else key)
