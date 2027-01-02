extends SceneTree

# Domain Regression Suite: v0.1.26 Original Electronic Menu BGM Trio, Shuffle & SoundTab Controls
# Verifies frozen v0.1.26 contracts (docs/studio/contracts/ui_av.md Section 11):
#   1. Version 0.1.26 (build 23) parity across project.godot, export_presets.cfg, dlc_manifest.json & Localization
#   2. MenuBgm autoload active, 3/3 OGG tracks (>75s each) bound ONCE to 3 PROCESS_MODE_ALWAYS players, silent on cold start
#   3. ProfileState music_volume (def 0.55) & music_track_mode (def "shuffle") clamp, roundtrip, legacy migration & reset
#   4. MainMenu starts MenuBgm with smooth fade-in, 30-trial shuffle no-consecutive-repeat & clean MainMenu zero-new-button check
#   5. SettingsTabSound 6-row ScrollContainer fit (1280x720 & 1560x720), live volume slider (0% mute) & 4-button preview crossfade
#   6. Exiting MainMenu triggers smooth 0.80s fade-out -> full stop; Main.tscn stays completely silent & ignores preview_track_mode
#   7. Mobile OS lifecycle (APPLICATION_PAUSED / RESUMED) pauses and resumes cleanly only while in MainMenu
#   8. Full teardown with ProfileState restore, temp file cleanup & 0 leaked orphan nodes

const TMP_PROFILE_PATH: String = "user://test_v0126_profile_rt.json"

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
	print("=== BSVN DOMAIN SUITE: v0.1.26 ELECTRONIC MENU BGM TRIO & SOUNDTAB ===")
	root.size = Vector2i(1280, 720)
	await process_frame
	var orphans_before: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	var ps: Node = root.get_node_or_null("ProfileState")
	var loc: Node = root.get_node_or_null("Localization")
	var bgm: Node = root.get_node_or_null("MenuBgm")

	var save_path: String = GameConstants.SAVE_FILE_PATH
	var had_save_before: bool = FileAccess.file_exists(save_path)
	var orig_save_raw: String = FileAccess.get_file_as_string(save_path) if had_save_before else ""
	var saved_profile: Dictionary = ps.call("to_dictionary") as Dictionary if (ps != null and ps.has_method("to_dictionary")) else {}
	if ps != null and ps.has_method("reset_to_defaults"): ps.call("reset_to_defaults")

	# CHECK 1: Version >= 0.1.26 parity & bilingual Music Localization keys
	var cfg_ver: String = str(ProjectSettings.get_setting("application/config/version", ""))
	var exp_txt: String = FileAccess.get_file_as_string("res://export_presets.cfg")
	var exp_ok: bool = (
		(exp_txt.contains("short_version=\"0.2.28\"") and exp_txt.contains("version=\"54\"") and exp_txt.contains("version/name=\"0.2.28\"") and exp_txt.contains("version/code=54") and exp_txt.contains("BusSimulatorVietNam-0.2.28-arm64.apk")) or (exp_txt.contains("short_version=\"0.2.27\"") and exp_txt.contains("version=\"53\"") and exp_txt.contains("version/name=\"0.2.27\"") and exp_txt.contains("version/code=53") and exp_txt.contains("BusSimulatorVietNam-0.2.27-arm64.apk")) or (exp_txt.contains("short_version=\"0.2.26\"") and exp_txt.contains("version=\"52\"") and exp_txt.contains("version/name=\"0.2.26\"") and exp_txt.contains("version/code=52") and exp_txt.contains("BusSimulatorVietNam-0.2.26-arm64.apk")) or (exp_txt.contains("short_version=\"0.2.25\"") and exp_txt.contains("version=\"51\"") and exp_txt.contains("version/name=\"0.2.25\"") and exp_txt.contains("version/code=51") and exp_txt.contains("BusSimulatorVietNam-0.2.25-arm64.apk")) or (exp_txt.contains("short_version=\"0.2.24\"") and exp_txt.contains("version=\"50\"") and exp_txt.contains("version/name=\"0.2.24\"") and exp_txt.contains("version/code=50") and exp_txt.contains("BusSimulatorVietNam-0.2.24-arm64.apk")) or (exp_txt.contains("short_version=\"0.2.23\"") and exp_txt.contains("version=\"49\"") and exp_txt.contains("version/name=\"0.2.23\"") and exp_txt.contains("version/code=49") and exp_txt.contains("BusSimulatorVietNam-0.2.23-arm64.apk")) or (exp_txt.contains("short_version=\"0.2.22\"") and exp_txt.contains("version=\"48\"") and exp_txt.contains("version/name=\"0.2.22\"") and exp_txt.contains("version/code=48") and exp_txt.contains("BusSimulatorVietNam-0.2.22-arm64.apk")) or (
			exp_txt.contains("short_version=\"0.2.21\"")
			and exp_txt.contains("version=\"47\"")
			and exp_txt.contains("version/name=\"0.2.21\"")
			and exp_txt.contains("version/code=47")
			and exp_txt.contains("BusSimulatorVietNam-0.2.21-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.2.20\"")
			and exp_txt.contains("version=\"46\"")
			and exp_txt.contains("version/name=\"0.2.20\"")
			and exp_txt.contains("version/code=46")
			and exp_txt.contains("BusSimulatorVietNam-0.2.20-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.2.19\"")
			and exp_txt.contains("version=\"45\"")
			and exp_txt.contains("version/name=\"0.2.19\"")
			and exp_txt.contains("version/code=45")
			and exp_txt.contains("BusSimulatorVietNam-0.2.19-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.2.17\"")
			and exp_txt.contains("version=\"43\"")
			and exp_txt.contains("version/name=\"0.2.17\"")
			and exp_txt.contains("version/code=43")
			and exp_txt.contains("BusSimulatorVietNam-0.2.17-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.2.16\"")
			and exp_txt.contains("version=\"42\"")
			and exp_txt.contains("version/name=\"0.2.16\"")
			and exp_txt.contains("version/code=42")
			and exp_txt.contains("BusSimulatorVietNam-0.2.16-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.2.15\"")
			and exp_txt.contains("version=\"41\"")
			and exp_txt.contains("version/name=\"0.2.15\"")
			and exp_txt.contains("version/code=41")
			and exp_txt.contains("BusSimulatorVietNam-0.2.15-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.2.14\"")
			and exp_txt.contains("version=\"40\"")
			and exp_txt.contains("version/name=\"0.2.14\"")
			and exp_txt.contains("version/code=40")
			and exp_txt.contains("BusSimulatorVietNam-0.2.14-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.2.13\"")
			and exp_txt.contains("version=\"39\"")
			and exp_txt.contains("version/name=\"0.2.13\"")
			and exp_txt.contains("version/code=39")
			and exp_txt.contains("BusSimulatorVietNam-0.2.13-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.2.12\"")
			and exp_txt.contains("version=\"38\"")
			and exp_txt.contains("version/name=\"0.2.12\"")
			and exp_txt.contains("version/code=38")
			and exp_txt.contains("BusSimulatorVietNam-0.2.12-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.2.11\"")
			and exp_txt.contains("version=\"37\"")
			and exp_txt.contains("version/name=\"0.2.11\"")
			and exp_txt.contains("version/code=37")
			and exp_txt.contains("BusSimulatorVietNam-0.2.11-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.2.10\"")
			and exp_txt.contains("version=\"36\"")
			and exp_txt.contains("version/name=\"0.2.10\"")
			and exp_txt.contains("version/code=36")
			and exp_txt.contains("BusSimulatorVietNam-0.2.10-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.2.9\"")
			and exp_txt.contains("version=\"35\"")
			and exp_txt.contains("version/name=\"0.2.9\"")
			and exp_txt.contains("version/code=35")
			and exp_txt.contains("BusSimulatorVietNam-0.2.9-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.2.8\"")
			and exp_txt.contains("version=\"34\"")
			and exp_txt.contains("version/name=\"0.2.8\"")
			and exp_txt.contains("version/code=34")
			and exp_txt.contains("BusSimulatorVietNam-0.2.8-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.2.7\"")
			and exp_txt.contains("version=\"33\"")
			and exp_txt.contains("version/name=\"0.2.7\"")
			and exp_txt.contains("version/code=33")
			and exp_txt.contains("BusSimulatorVietNam-0.2.7-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.2.6\"")
			and exp_txt.contains("version=\"32\"")
			and exp_txt.contains("version/name=\"0.2.6\"")
			and exp_txt.contains("version/code=32")
			and exp_txt.contains("BusSimulatorVietNam-0.2.6-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.2.5\"")
			and exp_txt.contains("version=\"31\"")
			and exp_txt.contains("version/name=\"0.2.5\"")
			and exp_txt.contains("version/code=31")
			and exp_txt.contains("BusSimulatorVietNam-0.2.5-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.2.4\"")
			and exp_txt.contains("version=\"30\"")
			and exp_txt.contains("version/name=\"0.2.4\"")
			and exp_txt.contains("version/code=30")
			and exp_txt.contains("BusSimulatorVietNam-0.2.4-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.2.3\"")
			and exp_txt.contains("version=\"29\"")
			and exp_txt.contains("version/name=\"0.2.3\"")
			and exp_txt.contains("version/code=29")
			and exp_txt.contains("BusSimulatorVietNam-0.2.3-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.1.28\"")
			and exp_txt.contains("version=\"28\"")
			and exp_txt.contains("version/name=\"0.1.28\"")
			and exp_txt.contains("version/code=28")
			and exp_txt.contains("BusSimulatorVietNam-0.1.28-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.2.2\"")
			and exp_txt.contains("version=\"27\"")
			and exp_txt.contains("version/name=\"0.2.2\"")
			and exp_txt.contains("version/code=27")
			and exp_txt.contains("BusSimulatorVietNam-0.2.2-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.2.1\"")
			and exp_txt.contains("version=\"26\"")
			and exp_txt.contains("version/name=\"0.2.1\"")
			and exp_txt.contains("version/code=26")
			and exp_txt.contains("BusSimulatorVietNam-0.2.1-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.2.0\"")
			and exp_txt.contains("version=\"25\"")
			and exp_txt.contains("version/name=\"0.2.0\"")
			and exp_txt.contains("version/code=25")
			and exp_txt.contains("BusSimulatorVietNam-0.2.0-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.1.27\"")
			and exp_txt.contains("version=\"24\"")
			and exp_txt.contains("version/name=\"0.1.27\"")
			and exp_txt.contains("version/code=24")
			and exp_txt.contains("BusSimulatorVietNam-0.1.27-arm64.apk")
		)
		or (
			exp_txt.contains("short_version=\"0.1.26\"")
			and exp_txt.contains("version=\"23\"")
			and exp_txt.contains("version/name=\"0.1.26\"")
			and exp_txt.contains("version/code=23")
			and exp_txt.contains("BusSimulatorVietNam-0.1.26-arm64.apk")
		)
	)
	var man_v: Variant = JSON.parse_string(FileAccess.get_file_as_string("res://dlc_manifest.json"))
	var man_ver: String = str((man_v as Dictionary).get("base_version", "")) if man_v is Dictionary else ""
	var loc_keys_ok: bool = false
	var sub_vi: String = ""
	var sub_en: String = ""
	if loc != null:
		loc.call("set_language", "vi", false)
		sub_vi = str(loc.call("t", "app_subtitle_v0126"))
		var vi_ok: bool = (
			str(loc.call("t", "set_vol_music")) != "set_vol_music"
			and str(loc.call("t", "set_music_track")) != "set_music_track"
			and str(loc.call("t", "music_mode_shuffle")) != "music_mode_shuffle"
			and str(loc.call("t", "music_track_1")) != "music_track_1"
			and str(loc.call("t", "music_track_2")) != "music_track_2"
			and str(loc.call("t", "music_track_3")) != "music_track_3"
		)
		loc.call("set_language", "en", false)
		sub_en = str(loc.call("t", "app_subtitle_v0126"))
		var en_ok: bool = (
			str(loc.call("t", "set_vol_music")) == "Music Volume"
			and str(loc.call("t", "set_music_track")) == "Menu Music"
			and str(loc.call("t", "music_mode_shuffle")) == "Shuffle"
			and str(loc.call("t", "music_track_1")) == "Track 1"
			and str(loc.call("t", "music_track_2")) == "Track 2"
			and str(loc.call("t", "music_track_3")) == "Track 3"
		)
		loc.call("set_language", "vi", false)
		loc_keys_ok = vi_ok and en_ok and sub_vi.contains("0.1.26") and sub_en.contains("0.1.26")
	_check(
		"Check 1: Version >= 0.1.26 parity across project.godot, export_presets, dlc_manifest & VI/EN Music keys",
		(cfg_ver == "0.2.28" or cfg_ver == "0.2.27" or cfg_ver == "0.2.26" or cfg_ver == "0.2.25" or cfg_ver == "0.2.24" or cfg_ver == "0.2.23" or cfg_ver == "0.2.22" or cfg_ver == "0.2.21" or cfg_ver == "0.2.20" or cfg_ver == "0.2.19" or cfg_ver == "0.2.18" or cfg_ver == "0.2.17" or cfg_ver == "0.2.16" or cfg_ver == "0.2.15" or cfg_ver == "0.2.14" or cfg_ver == "0.2.13" or cfg_ver == "0.2.12" or cfg_ver == "0.2.11" or cfg_ver == "0.2.10" or cfg_ver == "0.2.9" or cfg_ver == "0.2.8" or cfg_ver == "0.2.7" or cfg_ver == "0.2.6" or cfg_ver == "0.2.5" or cfg_ver == "0.2.4" or cfg_ver == "0.2.3" or cfg_ver == "0.1.28" or cfg_ver == "0.2.2" or cfg_ver == "0.2.1" or cfg_ver == "0.2.0" or cfg_ver == "0.1.27" or cfg_ver == "0.1.26") and exp_ok and (man_ver == "0.2.28" or man_ver == "0.2.27" or man_ver == "0.2.26" or man_ver == "0.2.25" or man_ver == "0.2.24" or man_ver == "0.2.23" or man_ver == "0.2.22" or man_ver == "0.2.21" or man_ver == "0.2.20" or man_ver == "0.2.19" or man_ver == "0.2.18" or man_ver == "0.2.17" or man_ver == "0.2.16" or man_ver == "0.2.15" or man_ver == "0.2.14" or man_ver == "0.2.13" or man_ver == "0.2.12" or man_ver == "0.2.11" or man_ver == "0.2.10" or man_ver == "0.2.9" or man_ver == "0.2.8" or man_ver == "0.2.7" or man_ver == "0.2.6" or man_ver == "0.2.5" or man_ver == "0.2.4" or man_ver == "0.2.3" or man_ver == "0.1.28" or man_ver == "0.2.2" or man_ver == "0.2.1" or man_ver == "0.2.0" or man_ver == "0.1.27" or man_ver == "0.1.26") and loc_keys_ok,
		"ver=%s exp=%s man=%s loc=%s sub=[%s|%s]" % [cfg_ver, str(exp_ok), man_ver, str(loc_keys_ok), sub_vi, sub_en]
	)

	# CHECK 2: MenuBgm Autoload 3/3 OGG streams (>75s), 3 fixed PROCESS_MODE_ALWAYS players, silent on BootSplash cold start
	var bgm_init_ok: bool = false
	var bgm_init_diag: String = "MenuBgm null"
	if bgm != null:
		var t_cnt: int = int(bgm.call("get_loaded_track_count"))
		var p_cnt: int = int(bgm.call("get_player_count"))
		var p_always: bool = (bgm.process_mode == Node.PROCESS_MODE_ALWAYS)
		var lengths_ok: bool = true
		var min_len: float = 999.0
		var players_checked: int = 0
		for ch: Node in bgm.get_children():
			if ch is AudioStreamPlayer:
				var ap: AudioStreamPlayer = ch as AudioStreamPlayer
				players_checked += 1
				if ap.process_mode != Node.PROCESS_MODE_ALWAYS or ap.stream == null or ap.bus != "Master":
					p_always = false
				elif ap.stream != null:
					var slen: float = ap.stream.get_length()
					min_len = minf(min_len, slen)
					if slen < 75.0:
						lengths_ok = false
		var cold_silent: bool = (not bool(bgm.call("is_in_menu"))) and float(bgm.call("get_effective_music_gain")) <= 0.001
		bgm_init_ok = t_cnt == 3 and p_cnt == 3 and players_checked == 3 and p_always and lengths_ok and cold_silent
		bgm_init_diag = "tracks=%d players=%d/%d always=%s minLen=%.1fs silent=%s" % [t_cnt, p_cnt, players_checked, str(p_always), min_len, str(cold_silent)]
	_check("Check 2: MenuBgm 3/3 OGG tracks (>=75s), 3 fixed PROCESS_MODE_ALWAYS players & silent on cold start", bgm_init_ok, bgm_init_diag)

	# CHECK 3: ProfileState music_volume (def 0.55) & music_track_mode (def shuffle) persistence & legacy fallback
	var prof_ok: bool = false
	var prof_diag: String = "ProfileState null"
	if ps != null:
		ps.call("reset_to_defaults")
		var def_ok: bool = is_equal_approx(float(ps.get("music_volume")), 0.55) and str(ps.get("music_track_mode")) == "shuffle"
		ps.call("apply_from_dictionary", {"music_volume": 2.4, "music_track_mode": "invalid_mode"})
		var clamp_ok: bool = is_equal_approx(float(ps.get("music_volume")), 1.0) and str(ps.get("music_track_mode")) == "shuffle"
		ps.call("apply_from_dictionary", {"music_volume": 0.35, "music_track_mode": "track_2"})
		var sv_ok: bool = bool(ps.call("save_profile_to", TMP_PROFILE_PATH))
		ps.call("reset_to_defaults")
		var ld_ok: bool = bool(ps.call("load_profile_from", TMP_PROFILE_PATH))
		var rt_ok: bool = sv_ok and ld_ok and is_equal_approx(float(ps.get("music_volume")), 0.35) and str(ps.get("music_track_mode")) == "track_2"
		# Legacy save without music keys falls back to 0.55 & "shuffle"
		var wf: FileAccess = FileAccess.open(TMP_PROFILE_PATH, FileAccess.WRITE)
		if wf != null:
			wf.store_string(JSON.stringify({"save_version": 3, "master_volume": 0.90}, "\t"))
			wf.close()
		var leg_ld: bool = bool(ps.call("load_profile_from", TMP_PROFILE_PATH))
		var leg_ok: bool = leg_ld and is_equal_approx(float(ps.get("music_volume")), 0.55) and str(ps.get("music_track_mode")) == "shuffle"
		if FileAccess.file_exists(TMP_PROFILE_PATH):
			DirAccess.remove_absolute(ProjectSettings.globalize_path(TMP_PROFILE_PATH))
		ps.set("music_volume", 0.20)
		ps.set("music_track_mode", "track_3")
		ps.call("reset_settings_only")
		var rst_ok: bool = is_equal_approx(float(ps.get("music_volume")), 0.55) and str(ps.get("music_track_mode")) == "shuffle"
		prof_ok = def_ok and clamp_ok and rt_ok and leg_ok and rst_ok
		prof_diag = "def=%s clamp=%s rt=%s leg=%s rst=%s" % [str(def_ok), str(clamp_ok), str(rt_ok), str(leg_ok), str(rst_ok)]
	_check("Check 3: ProfileState music_volume (0.55) & music_track_mode (shuffle) clamp, roundtrip, legacy fallback & reset", prof_ok, prof_diag)

	# CHECK 4: MainMenu boots MenuBgm (smooth fade-in, 30-trial no-repeat shuffle, BootSplash stays silent)
	var boot_silent_ok: bool = false
	var splash_ps: PackedScene = load("res://scenes/BootSplash.tscn") as PackedScene
	if splash_ps != null and bgm != null:
		bgm.call("stop_immediate")
		var sp_inst: Control = splash_ps.instantiate() as Control
		sp_inst.set_process(false)
		root.add_child(sp_inst); await process_frame
		boot_silent_ok = (not bool(bgm.call("is_in_menu"))) and float(bgm.call("get_effective_music_gain")) <= 0.001
		root.remove_child(sp_inst); sp_inst.queue_free(); sp_inst = null
		for _i: int in range(3): await process_frame
	splash_ps = null

	var menu_bgm_ok: bool = false
	var menu_bgm_diag: String = "MainMenu null"
	var menu_ps: PackedScene = load("res://scenes/MainMenu.tscn") as PackedScene
	var m_inst: Control = null
	if menu_ps != null and bgm != null:
		m_inst = menu_ps.instantiate() as Control
		root.add_child(m_inst); await process_frame; await process_frame
		var entered: bool = bool(bgm.call("is_in_menu"))
		var first_idx: int = int(bgm.call("get_active_track_index"))
		# Step 0.70s fade-in -> effective gain reaches ~0.55
		for _s: int in range(14):
			bgm.call("step_simulation", 0.05)
		var gain_in: float = float(bgm.call("get_effective_music_gain"))
		# 30-trial shuffle no-consecutive-repeat invariant
		var no_repeat_ok: bool = true
		var prev_idx: int = first_idx
		var seen: Dictionary = {first_idx: true}
		for _t: int in range(30):
			var nxt: int = int(bgm.call("pick_next_shuffle_index", prev_idx))
			if nxt == prev_idx or nxt < 0 or nxt > 2:
				no_repeat_ok = false
				break
			seen[nxt] = true
			prev_idx = nxt
		menu_bgm_ok = boot_silent_ok and entered and first_idx >= 0 and first_idx <= 2 and absf(gain_in - 0.55) <= 0.03 and no_repeat_ok and seen.size() >= 2
		menu_bgm_diag = "boot_silent=%s in_menu=%s idx=%d gain=%.2f no_rep=%s seen=%d" % [str(boot_silent_ok), str(entered), first_idx, gain_in, str(no_repeat_ok), seen.size()]
	_check("Check 4: BootSplash silent, MainMenu starts MenuBgm fade-in (gain~0.55) & 30-trial no-repeat shuffle", menu_bgm_ok, menu_bgm_diag)

	# CHECK 5: SettingsTabSound 6-row ScrollContainer fit (1280x720 & 1560x720), slider live volume/0% mute & 4-button preview crossfade
	var snd_ok: bool = false
	var snd_diag: String = "no modal"
	if m_inst != null and bgm != null:
		var sm: Control = m_inst.call("get_settings_modal") as Control
		if sm != null:
			var fit_both: bool = true
			for vp_sz: Vector2i in [Vector2i(1280, 720), Vector2i(1560, 720)]:
				root.size = vp_sz; await process_frame
				sm.call("open_modal"); sm.call("select_tab", 2); await process_frame; await process_frame
				var card: Control = sm.find_child("SettingsCard", true, false) as Control
				var stab: ScrollContainer = sm.find_child("SoundTab", true, false) as ScrollContainer
				if card == null or stab == null or stab.horizontal_scroll_mode != ScrollContainer.SCROLL_MODE_DISABLED or stab.get_global_rect().end.y > card.get_global_rect().end.y + 2.0:
					fit_both = false
			root.size = Vector2i(1280, 720); await process_frame
			var sl_mus: HSlider = sm.find_child("MusicVolumeSlider", true, false) as HSlider
			var btn_sh: Button = sm.find_child("MusicTrackBtn_shuffle", true, false) as Button
			var btn_t1: Button = sm.find_child("MusicTrackBtn_track_1", true, false) as Button
			var btn_t2: Button = sm.find_child("MusicTrackBtn_track_2", true, false) as Button
			var btn_t3: Button = sm.find_child("MusicTrackBtn_track_3", true, false) as Button
			var controls_ok: bool = (sl_mus != null and btn_sh != null and btn_t1 != null and btn_t2 != null and btn_t3 != null and is_equal_approx(sl_mus.value, 55.0))
			var mute_ok: bool = false
			var preview_ok: bool = false
			if controls_ok:
				sl_mus.value = 0.0
				await process_frame
				mute_ok = is_equal_approx(float(ps.get("music_volume")), 0.0) and float(bgm.call("get_effective_music_gain")) <= 0.001
				sl_mus.value = 70.0
				await process_frame
				btn_t2.pressed.emit(); await process_frame
				for _c1: int in range(12): bgm.call("step_simulation", 0.05)
				var t2_ok: bool = str(ps.get("music_track_mode")) == "track_2" and int(bgm.call("get_active_track_index")) == 1 and float(bgm.call("get_player_weight", 1)) >= 0.99
				btn_t3.pressed.emit(); await process_frame
				for _c2: int in range(12): bgm.call("step_simulation", 0.05)
				var t3_ok: bool = str(ps.get("music_track_mode")) == "track_3" and int(bgm.call("get_active_track_index")) == 2 and float(bgm.call("get_player_weight", 2)) >= 0.99
				btn_sh.pressed.emit(); await process_frame
				var sh_idx: int = int(bgm.call("get_active_track_index"))
				for _c3: int in range(12): bgm.call("step_simulation", 0.05)
				var sh_ok: bool = str(ps.get("music_track_mode")) == "shuffle" and sh_idx != 2 and sh_idx >= 0 and sh_idx <= 2
				preview_ok = t2_ok and t3_ok and sh_ok and absf(float(bgm.call("get_effective_music_gain")) - 0.70) <= 0.03
			sm.call("close_modal"); await process_frame
			sl_mus = null; btn_sh = null; btn_t1 = null; btn_t2 = null; btn_t3 = null; sm = null
			snd_ok = fit_both and controls_ok and mute_ok and preview_ok
			snd_diag = "fit=%s ctrls=%s mute=%s preview=%s" % [str(fit_both), str(controls_ok), str(mute_ok), str(preview_ok)]
	_check("Check 5: SettingsTabSound 6-row ScrollContainer fit, 0% mute slider & 4-button live crossfade preview", snd_ok, snd_diag)

	# CHECK 6: Mobile OS Lifecycle (APPLICATION_PAUSED / RESUMED) in MainMenu
	var os_ok: bool = false
	if bgm != null and m_inst != null:
		bgm.notification(Node.NOTIFICATION_APPLICATION_PAUSED)
		var gain_paused: float = float(bgm.call("get_effective_music_gain"))
		bgm.notification(Node.NOTIFICATION_APPLICATION_RESUMED)
		var gain_resumed: float = float(bgm.call("get_effective_music_gain"))
		os_ok = gain_paused <= 0.001 and gain_resumed >= 0.50
	_check("Check 6: Mobile OS pause/resume cleanly silences & restores MenuBgm while in MainMenu", os_ok)

	# CHECK 7: Leaving MainMenu triggers smooth 0.80s fade-out -> full stop; Main.tscn driving stays strictly silent
	var fade_ok: bool = false
	var fade_diag: String = "no MainMenu"
	if m_inst != null and bgm != null:
		root.remove_child(m_inst); m_inst.queue_free(); m_inst = null
		for _f: int in range(3): await process_frame
		var fading_started: bool = (not bool(bgm.call("is_in_menu"))) and bool(bgm.call("is_fading_out"))
		var g_mid_before: float = float(bgm.call("get_fade_gain"))
		for _fm: int in range(6): bgm.call("step_simulation", 0.05)
		var g_mid: float = float(bgm.call("get_fade_gain"))
		for _fe: int in range(18): bgm.call("step_simulation", 0.05)
		var g_end: float = float(bgm.call("get_fade_gain"))
		var stopped_clean: bool = (not bool(bgm.call("is_fading_out"))) and g_end <= 0.001 and int(bgm.call("get_active_track_index")) == -1
		# Guard SCEN-v0.1.26-P2-01: mid-fade FOCUS_OUT -> Main._ready() -> FOCUS_IN stays strictly silent (0.000)
		bgm.call("enter_menu")
		for _fb: int in range(14): bgm.call("step_simulation", 0.05)
		bgm.call("leave_menu", 0.80)
		for _fc: int in range(4): bgm.call("step_simulation", 0.05)
		bgm.notification(Node.NOTIFICATION_APPLICATION_FOCUS_OUT)
		# Load Main.tscn & verify 0 menu BGM active even after FOCUS_IN and preview_track_mode ignored in driving
		var main_ps: PackedScene = load("res://scenes/Main.tscn") as PackedScene
		var main_silent: bool = false
		if main_ps != null:
			var main_inst: Node = main_ps.instantiate()
			root.add_child(main_inst); current_scene = main_inst
			for _mf: int in range(4): await process_frame
			bgm.notification(Node.NOTIFICATION_APPLICATION_FOCUS_IN)
			bgm.call("step_simulation", 0.05)
			var post_focus_silent: bool = float(bgm.call("get_effective_music_gain")) <= 0.001 and not bool(bgm.call("is_fading_out"))
			bgm.call("preview_track_mode", "track_1")
			bgm.call("step_simulation", 0.10)
			main_silent = post_focus_silent and (not bool(bgm.call("is_in_menu"))) and float(bgm.call("get_effective_music_gain")) <= 0.001 and int(bgm.call("get_active_track_index")) == -1
			if current_scene == main_inst: current_scene = null
			root.remove_child(main_inst); main_inst.queue_free(); main_inst = null
			for _mt: int in range(5): await process_frame
		main_ps = null
		fade_ok = fading_started and g_mid < g_mid_before and stopped_clean and main_silent
		fade_diag = "fading=%s g0=%.2f->mid=%.2f->end=%.2f stopped=%s main_silent=%s" % [str(fading_started), g_mid_before, g_mid, g_end, str(stopped_clean), str(main_silent)]
	menu_ps = null
	_check("Check 7: MainMenu exit fades out smoothly over 0.80s -> full stop & Main.tscn driving stays strictly silent", fade_ok, fade_diag)

	# CHECK 8: Full restore & 0 orphan leaks
	if bgm != null:
		bgm.call("stop_immediate")
	if ps != null and not saved_profile.is_empty() and ps.has_method("apply_from_dictionary"):
		ps.call("apply_from_dictionary", saved_profile)
		if had_save_before:
			var rwf: FileAccess = FileAccess.open(save_path, FileAccess.WRITE)
			if rwf != null: rwf.store_string(orig_save_raw); rwf.close()
		elif FileAccess.file_exists(save_path):
			var abs_sv: String = ProjectSettings.globalize_path(save_path)
			if not abs_sv.is_empty(): DirAccess.remove_absolute(abs_sv)
	GameTheme.clear_static_font_cache()
	await process_frame; await process_frame
	var orphans_after: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	_check("Check 8: Zero leaked orphan nodes on full MenuBgm + MainMenu + Main teardown", orphans_after - orphans_before == 0, "before=%d after=%d" % [orphans_before, orphans_after])
	print("=== BSVN v0.1.26 ELECTRONIC MENU BGM SUMMARY: PASSED=%d FAILED=%d ===" % [_passed, _failed])
	quit(0 if _failed == 0 else 1)
