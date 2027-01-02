extends Node

# Bilingual Vietnamese (Full Diacritics, Default) & English Localization (Autoload: Localization)
# Thin JSON Loader over data/locales/{vi,en}.json (ADR-0007 Data-Driven Content Registry).
# Zero emoji glyphs anywhere (static_audit.py 0-Emoji Gate compliant).

const LANG_VI: String = "vi"
const LANG_EN: String = "en"
const LOCALE_PATHS: Dictionary = {
	LANG_VI: "res://data/locales/vi.json",
	LANG_EN: "res://data/locales/en.json",
}

var STRINGS: Dictionary = {}
var LOADING_TIPS_VI: Array[String] = []
var LOADING_TIPS_EN: Array[String] = []

var _loaded: bool = false
var _fallback_lang: String = LANG_VI


func _init() -> void:
	_ensure_loaded()


func _ready() -> void:
	_ensure_loaded()


func reload_locales() -> void:
	STRINGS.clear()
	LOADING_TIPS_VI.clear()
	LOADING_TIPS_EN.clear()
	_load_locale_file(LANG_VI, str(LOCALE_PATHS[LANG_VI]))
	_load_locale_file(LANG_EN, str(LOCALE_PATHS[LANG_EN]))
	_loaded = true


func has_key(key: String) -> bool:
	_ensure_loaded()
	return STRINGS.has(key)


func get_language() -> String:
	if ProfileState != null:
		var lang: String = str(ProfileState.language).strip_edges().to_lower()
		if lang == LANG_EN:
			return LANG_EN
		return LANG_VI
	return _fallback_lang


func set_language(lang: String, persist: bool = true) -> void:
	var clean: String = LANG_EN if lang.strip_edges().to_lower() == LANG_EN else LANG_VI
	_fallback_lang = clean
	if ProfileState != null:
		var changed: bool = (ProfileState.language != clean)
		ProfileState.language = clean
		if persist:
			ProfileState.save_profile()
		if changed and EventBus != null:
			EventBus.language_changed.emit(clean)
			EventBus.settings_changed.emit()


func t(key: String, fallback: String = "") -> String:
	_ensure_loaded()
	var lang: String = get_language()
	var entry: Variant = STRINGS.get(key, null)
	if entry is Dictionary:
		var d: Dictionary = entry as Dictionary
		if d.has(lang):
			return str(d[lang])
		if d.has(LANG_VI):
			return str(d[LANG_VI])
	return fallback if not fallback.is_empty() else key


func tf(key: String, args: Array) -> String:
	var fmt: String = t(key)
	if args.is_empty():
		return fmt
	return fmt % args


func get_zone_label(zone_id: String) -> String:
	_ensure_loaded()
	var clean: String = zone_id.strip_edges().to_lower()
	if not clean.is_empty():
		var dyn_key: String = "zone_" + clean
		if has_key(dyn_key):
			return t(dyn_key)
	return t("zone_yard")


func get_loading_tips() -> Array[String]:
	_ensure_loaded()
	return LOADING_TIPS_EN if get_language() == LANG_EN else LOADING_TIPS_VI


static func format_vnd(amount: int, include_symbol: bool = true) -> String:
	var neg: bool = amount < 0
	var digits: String = str(absi(amount))
	var out: String = ""
	var n: int = digits.length()
	for i: int in range(n):
		out += digits[i]
		var rem: int = n - 1 - i
		if rem > 0 and rem % 3 == 0:
			out += "."
	if neg:
		out = "-" + out
	if include_symbol:
		return out + " đ"
	return out


func _ensure_loaded() -> void:
	if not _loaded:
		reload_locales()


func _load_locale_file(lang_code: String, res_path: String) -> void:
	if res_path.is_empty() or not FileAccess.file_exists(res_path):
		push_warning("Localization: missing locale file '%s'" % res_path)
		return
	var f: FileAccess = FileAccess.open(res_path, FileAccess.READ)
	if f == null:
		push_warning("Localization: failed opening locale file '%s'" % res_path)
		return
	var raw_text: String = f.get_as_text()
	f.close()
	var parser := JSON.new()
	if parser.parse(raw_text) != OK or not (parser.data is Dictionary):
		push_warning("Localization: invalid JSON in '%s'" % res_path)
		return
	var root_dict: Dictionary = parser.data as Dictionary
	var raw_strings: Variant = root_dict.get("strings", null)
	if raw_strings is Dictionary:
		var src_strings: Dictionary = raw_strings as Dictionary
		for raw_key: Variant in src_strings.keys():
			var key: String = str(raw_key)
			var val: String = str(src_strings[raw_key])
			var entry: Dictionary
			if STRINGS.has(key) and STRINGS[key] is Dictionary:
				entry = STRINGS[key] as Dictionary
			else:
				entry = {}
				STRINGS[key] = entry
			entry[lang_code] = val
	var raw_tips: Variant = root_dict.get("loading_tips", null)
	if raw_tips is Array:
		var target: Array[String] = LOADING_TIPS_EN if lang_code == LANG_EN else LOADING_TIPS_VI
		for item: Variant in (raw_tips as Array):
			target.append(str(item))
