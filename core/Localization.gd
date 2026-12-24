extends Node

# Bilingual Vietnamese (Full Diacritics, Default) & English Localization (Autoload: Localization)
# Zero emoji glyphs anywhere (static_audit.py 0-Emoji Gate compliant).

const LANG_VI: String = "vi"
const LANG_EN: String = "en"

const STRINGS: Dictionary = {
	# --- Brand & Boot / Loading ---
	"app_title": {"vi": "BUS SIMULATOR VIET NAM", "en": "BUS SIMULATOR VIET NAM"},
	"app_subtitle_v0116": {"vi": "Xe Khách 45 Chỗ - v0.1.16", "en": "45-Seat Touring Coach - v0.1.16"},
	"app_subtitle_v0118": {"vi": "Xe Khách 45 Chỗ - v0.1.18", "en": "45-Seat Touring Coach - v0.1.18"},
	"app_subtitle_v0119": {"vi": "Xe Khách 45 Chỗ - v0.1.19", "en": "45-Seat Touring Coach - v0.1.19"},
	"app_subtitle_v0120": {"vi": "Xe Khách 45 Chỗ - v0.1.20", "en": "45-Seat Touring Coach - v0.1.20"},
	"app_subtitle_fmt": {"vi": "Xe Khách 45 Chỗ - v%s", "en": "45-Seat Touring Coach - v%s"},
	"boot_init": {"vi": "Đang khởi tạo hệ thống...", "en": "Initializing systems..."},
	"boot_shader_check": {"vi": "Đang kiểm tra bộ nhớ đệm đồ họa...", "en": "Checking shader cache..."},
	"boot_shader_warm": {"vi": "Đang làm ấm shader (%d/%d)...", "en": "Warming shaders (%d/%d)..."},
	"boot_assets": {"vi": "Đang tải tài nguyên xe & bản đồ (%d/%d)...", "en": "Loading coach & route assets (%d/%d)..."},
	"boot_open_menu": {"vi": "Đang vào Gara chính...", "en": "Entering Main Garage..."},
	"boot_open_map": {"vi": "Đang mở tuyến đường lái xe...", "en": "Opening driving route..."},
	"boot_return_garage": {"vi": "Đang quay về Gara nhà xe...", "en": "Returning to Garage..."},
	"loading_tip_prefix": {"vi": "MẸO LÁI XE:", "en": "DRIVER TIP:"},
	"loading_scene_1": {"vi": "Đèo Bảo Lộc - Lâm Đồng (Bình Minh)", "en": "Bao Loc Pass - Da Lat (Sunrise)"},
	"loading_scene_2": {"vi": "Cầu Dây Văng Miền Tây (Hoàng Hôn)", "en": "Mekong Cable-Stayed Bridge (Sunset)"},
	"loading_scene_3": {"vi": "Cao Tốc Đêm & Trạm Thu Phí BOT", "en": "Night Expressway & BOT Toll Plaza"},

	# --- Main Menu / 2.5D Garage Hub ---
	"menu_play": {"vi": "CHƠI GAME", "en": "Play"},
	"menu_free_mode": {"vi": "Lái Tự Do", "en": "Free Mode"},
	"menu_career_mode": {"vi": "Sự Nghiệp", "en": "Career Mode"},
	"menu_tour_mode": {"vi": "Tuyến Du Lịch", "en": "Tour Mode"},
	"menu_multiplayer_mode": {"vi": "Đa Người Chơi", "en": "Multiplayer"},
	"menu_management": {"vi": "QUẢN LÝ", "en": "Management"},
	"menu_garage": {"vi": "Gara Xe", "en": "Garage"},
	"menu_shop": {"vi": "Cửa Hàng", "en": "Shop"},
	"menu_driver": {"vi": "Tài Xế", "en": "Driver"},
	"menu_info_section": {"vi": "THÔNG TIN", "en": "Community"},
	"menu_coming_soon": {"vi": "SẮP RA MẮT", "en": "SOON"},
	"menu_coming_soon_title": {"vi": "TÍNH NĂNG ĐANG PHÁT TRIỂN", "en": "UPCOMING FEATURE"},
	"menu_bus_health": {"vi": "Tình trạng xe:", "en": "Bus Condition:"},
	"menu_bus_good": {"vi": "100% (Rất Tốt)", "en": "100% (Excellent)"},
	"menu_bus_load_fmt": {"vi": "%d/45 khách | %.1f tấn | %.0f L dầu", "en": "%d/45 pax | %.1f t | %.0f L fuel"},
	"menu_edit_name_title": {"vi": "ĐỔI TÊN TÀI XẾ", "en": "EDIT DRIVER NAME"},
	"menu_edit_name_hint": {"vi": "Nhập tên tài xế hoặc nhà xe (tối đa 24 ký tự):", "en": "Enter driver or fleet name (max 24 chars):"},
	"menu_save": {"vi": "Lưu Lại", "en": "Save"},
	"menu_cancel": {"vi": "Hủy", "en": "Cancel"},
	"menu_close": {"vi": "Đóng", "en": "Close"},
	"menu_back": {"vi": "Quay Lại", "en": "Back"},
	"menu_drag_rotate_hint": {"vi": "Vuốt ngang trên xe để xoay 360 độ", "en": "Drag across coach to rotate 360 deg"},

	# --- Coming Soon Roadmap Descriptions ---
	"soon_career_desc": {
		"vi": "Chế độ Sự Nghiệp (v0.2.0): Nhận hợp đồng chở khách liên tỉnh, đi qua trạm thu phí BOT, đón trả khách đúng bến, tích lũy VND mua thêm xe khách giường nằm.",
		"en": "Career Mode (v0.2.0): Run intercity passenger routes, clear BOT toll plazas, board passengers at terminals, and earn VND to grow your coach fleet."
	},
	"soon_tour_desc": {
		"vi": "Tuyến Du Lịch (v0.4.0): Chinh phục cung đường TP.HCM - Đèo Bảo Lộc - Đà Lạt và các tuyến Bắc - Nam qua gói mở rộng bản đồ.",
		"en": "Tour Mode (v0.4.0): Conquer Ho Chi Minh City - Bao Loc Pass - Da Lat and scenic North-South highway tours via route expansion packs."
	},
	"soon_multi_desc": {
		"vi": "Đa Người Chơi (Giai đoạn B): Chạy đoàn xe nhà xe Việt Nam cùng bạn bè qua phòng trực tuyến.",
		"en": "Multiplayer (Stage B): Convoy across Vietnamese highways together with friends in online rooms."
	},
	"soon_shop_desc": {
		"vi": "Cửa Hàng Xe (v0.3.0+): Mua sắm xe giường nằm Limousine 24 phòng VIP, phụ kiện đèn LED & mâm đúc.",
		"en": "Vehicle Shop (v0.3.0+): Purchase 24-room VIP Limousine sleeper coaches, custom LED accessories, and alloy wheels."
	},
	"soon_driver_desc": {
		"vi": "Hồ Sơ Tài Xế (v0.2.0+): Theo dõi quãng đường lái an toàn, bằng lái hạng E và lịch sử chuyến đi.",
		"en": "Driver Profile (v0.2.0+): Track safe kilometers driven, Class-E commercial license rank, and trip logs."
	},
	"soon_events_desc": {
		"vi": "Thử thách & Quà tặng nhà xe sẽ mở cùng hệ thống Sự Nghiệp & Kinh tế VND ở bản v0.2.0.",
		"en": "Fleet challenges and daily rewards arrive alongside the Career & VND Economy update in v0.2.0."
	},

	# --- Free Mode Launch Picker ---
	"launch_title": {"vi": "CHUẨN BỊ XUẤT BẾN - LÁI TỰ DO", "en": "FREE MODE DEPARTURE"},
	"launch_route_label": {"vi": "Tuyến đường hiện tại:", "en": "Active Route:"},
	"launch_route_val": {"vi": "Sân Thử Nghiệm 4 Khu (4,54 km - Bến Xe / Lồi Lõm / Đèo 10% / Quốc Lộ)", "en": "4-Zone Proving Corridor (4.54 km - Yard / Bumps / 10% Pass / Highway)"},
	"launch_zone_label": {"vi": "Điểm xuất phát:", "en": "Spawn Zone:"},
	"launch_time_label": {"vi": "Thời điểm:", "en": "Time of Day:"},
	"launch_weather_label": {"vi": "Mặt đường:", "en": "Road Surface:"},
	"launch_go_btn": {"vi": "XUẤT BẾN NGAY", "en": "START DRIVING"},

	# --- Garage 2.5D Customization Panel ---
	"garage_title": {"vi": "GARA BẢO DƯỠNG & TÙY BIẾN", "en": "GARAGE & CUSTOMIZATION"},
	"garage_section_livery": {"vi": "Sơn & Skin Nhà Xe (PNG)", "en": "Paint & Custom PNG Livery"},
	"garage_section_inspect": {"vi": "Kiểm Tra Xe 3D Trực Tiếp", "en": "Live 3D Coach Inspection"},
	"garage_section_load": {"vi": "Tải Trọng & Thông Số Xe", "en": "Payload & Coach Specs"},
	"garage_btn_door": {"vi": "Cửa Trước", "en": "Front Door"},
	"garage_btn_luggage": {"vi": "6 Cốp Hông", "en": "6 Luggage Bays"},
	"garage_btn_lights": {"vi": "Đèn Chiếu Sáng", "en": "Headlights"},
	"garage_btn_hazard": {"vi": "Đèn Khẩn Cấp", "en": "Hazard Lights"},
	"garage_btn_reset_angle": {"vi": "Góc Chuẩn", "en": "Reset View"},
	"garage_livery_default": {"vi": "Mặc Định", "en": "Default"},
	"garage_livery_template": {"vi": "Khung UV", "en": "UV Template"},
	"garage_livery_user": {"vi": "Skin user://", "en": "Custom PNG"},
	"garage_drive_now": {"vi": "Lái Thử Ngay", "en": "Drive Now"},

	# --- Zones, Time & Weather ---
	"zone_yard": {"vi": "Sân Bến Xe", "en": "Bus Terminal"},
	"zone_bumps": {"vi": "Đường Lồi Lõm", "en": "Rough Road"},
	"zone_mountain": {"vi": "Dốc Đèo 10%", "en": "10% Mountain Pass"},
	"zone_highway": {"vi": "Quốc Lộ 4 Làn", "en": "4-Lane Highway"},
	"time_day": {"vi": "Ban Ngày", "en": "Day"},
	"time_sunset": {"vi": "Hoàng Hôn", "en": "Sunset"},
	"time_night": {"vi": "Ban Đêm", "en": "Night"},
	"weather_dry": {"vi": "Khô Ráo", "en": "Dry"},
	"weather_wet": {"vi": "Ướt Sau Mưa", "en": "Wet Rain"},

	# --- Settings Modal (5 BUSSID Tabs) ---
	"settings_title": {"vi": "CÀI ĐẶT", "en": "Settings"},
	"tab_steer": {"vi": "Lái Xe", "en": "Steer"},
	"tab_vehicle": {"vi": "Xe & Tải", "en": "Vehicle"},
	"tab_visual": {"vi": "Đồ Họa", "en": "Visual"},
	"tab_sound": {"vi": "Âm Thanh", "en": "Sound"},
	"tab_other": {"vi": "Khác & Bản Đồ", "en": "Other"},

	"set_steer_mode": {"vi": "Kiểu lái", "en": "Steering Mode"},
	"set_steer_wheel": {"vi": "Vô Lăng", "en": "Wheel"},
	"set_steer_gyro": {"vi": "Nghiêng Máy", "en": "Tilt"},
	"set_steer_arrows": {"vi": "Nút Mũi Tên", "en": "Arrows"},
	"set_steer_pos": {"vi": "Vị trí vô lăng", "en": "Steer Position"},
	"set_left": {"vi": "Trái", "en": "Left"},
	"set_right": {"vi": "Phải", "en": "Right"},
	"set_steer_sens": {"vi": "Độ nhạy lái", "en": "Steer Sensitivity"},
	"set_gearbox": {"vi": "Hộp số", "en": "Transmission"},
	"set_gear_auto": {"vi": "Tự Động (D/N/R)", "en": "Auto (D/N/R)"},
	"set_gear_manual": {"vi": "Số Sàn (M1-M6)", "en": "Manual +-"},
	"set_cockpit_seat": {"vi": "Ghế hơi 1P", "en": "1P Air Seat"},
	"set_on": {"vi": "Bật", "en": "On"},
	"set_off": {"vi": "Tắt", "en": "Off"},

	"set_passengers": {"vi": "Hành khách", "en": "Passengers"},
	"set_luggage": {"vi": "Hành lý cốp", "en": "Luggage"},
	"set_fuel": {"vi": "Nhiên liệu", "en": "Fuel Level"},
	"set_assists": {"vi": "Hỗ trợ lái", "en": "Driver Assists"},
	"set_livery": {"vi": "Skin nhà xe", "en": "Coach Livery"},
	"set_assist_hill": {"vi": "Ngang Dốc", "en": "Hill-Assist"},
	"set_assist_kneel": {"vi": "Tự Hạ Gầm", "en": "Auto-Kneel"},

	"set_fps": {"vi": "Giới hạn FPS", "en": "FPS Limit"},
	"set_quality": {"vi": "Chất lượng đồ họa", "en": "Graphic Quality"},
	"set_qual_low": {"vi": "Thấp", "en": "Low"},
	"set_qual_med": {"vi": "Vừa", "en": "Mid"},
	"set_qual_high": {"vi": "Cao", "en": "High"},
	"set_aa": {"vi": "Khử răng cưa", "en": "Anti-Aliasing"},
	"set_aa_off": {"vi": "Tắt", "en": "Off"},
	"set_mirrors": {"vi": "Gương chiếu hậu", "en": "Side Mirrors"},
	"set_mirror_3d": {"vi": "Gương 3D", "en": "3D Mirrors"},
	"set_mirror_pip": {"vi": "Gương Phụ PiP", "en": "Right PiP"},
	"set_hud_opts": {"vi": "Hiển thị HUD", "en": "HUD Display"},
	"set_hud_scale": {"vi": "Kích cỡ HUD", "en": "HUD Scale"},
	"set_hide_aux": {"vi": "Gọn HUD 1P", "en": "Compact 1P"},
	"set_telemetry": {"vi": "Thông Số Vật Lý", "en": "Physics HUD"},

	"set_vol_master": {"vi": "Âm lượng tổng", "en": "Master Volume"},
	"set_vol_engine": {"vi": "Động cơ & Phanh hơi", "en": "Engine & Brakes"},
	"set_vol_sfx": {"vi": "Hiệu ứng & Còi", "en": "Effects & Horn"},
	"set_ui_sfx": {"vi": "Âm thanh bấm nút", "en": "UI Click Sound"},
	"set_default_horn": {"vi": "Kiểu còi mặc định", "en": "Default Horn"},
	"horn_1_label": {"vi": "1 - Còi Hơi Chuẩn", "en": "1 - Standard Air"},
	"horn_2_label": {"vi": "2 - Còi Ngân Cao", "en": "2 - High Melody"},
	"horn_3_label": {"vi": "3 - Còi Đôi Trầm", "en": "3 - Deep Dual"},

	"set_language": {"vi": "Ngôn ngữ", "en": "Language"},
	"set_departure_time": {"vi": "Thời điểm", "en": "Time of Day"},
	"set_road_weather": {"vi": "Mặt đường", "en": "Road Weather"},
	"set_teleport_zone": {"vi": "Dịch chuyển nhanh", "en": "Quick Teleport"},
	"set_rescue_btn": {"vi": "Cứu Hộ Xe", "en": "Tow / Rescue"},
	"set_continue_btn": {"vi": "Áp Dụng & Đóng", "en": "Apply & Close"},

	# --- In-Game Pause Menu ---
	"pause_title": {"vi": "TẠM DỪNG", "en": "PAUSED"},
	"pause_resume": {"vi": "Tiếp Tục Lái", "en": "Resume Driving"},
	"pause_seat_mirror": {"vi": "Chỉnh Ghế & Gương 1P", "en": "1P Seat & Mirrors"},
	"pause_settings": {"vi": "Cài Đặt Game", "en": "Settings"},
	"pause_rescue": {"vi": "Cứu Hộ Dựng Xe", "en": "Tow & Upright Coach"},
	"pause_teleport_lbl": {"vi": "Chuyển Nhanh Khu Vực:", "en": "Quick Zone Teleport:"},
	"pause_garage": {"vi": "Về Gara (Main Menu)", "en": "Return to Garage"},

	# --- Driving HUD Labels & Warnings ---
	"hud_clean_on": {"vi": "Chế độ HUD trong suốt gọn gàng", "en": "Minimal Ghost HUD enabled"},
	"hud_clean_off": {"vi": "Đã hiện đầy đủ nút điều khiển", "en": "Full Driving HUD enabled"},
	"hud_more_drawer": {"vi": "Tiện ích mở rộng", "en": "More Controls"},
	"hud_drawer_opened": {"vi": "Đã mở ngăn tiện ích", "en": "Utility drawer opened"},
	"hud_drawer_closed": {"vi": "Đã đóng ngăn tiện ích", "en": "Utility drawer closed"},
	"hud_low_air_lock": {"vi": "KHÓA PHANH HƠI! (<3.5 BAR) ĐẠP GA NẠP HƠI", "en": "SPRING BRAKE LOCKED (<3.5 BAR) REV ENGINE"},
	"hud_low_air_warn": {"vi": "ÁP SUẤT HƠI THẤP (<4.5 BAR) - HẠN CHẾ RÀ PHANH", "en": "LOW AIR PRESSURE (<4.5 BAR) - CONSERVE BRAKES"},
	"hud_brake_hot": {"vi": "PHANH QUÁ NHIỆT (%d C) - BẬT PHANH CÚP PÔ (R1-R3)!", "en": "BRAKES OVERHEATING (%d C) - USE RETARDER (R1-R3)!"},
	"hud_tipped": {"vi": "XE BỊ NGHIÊNG LẬT! BẤM NÚT CỨU HỘ BÊN TRÁI", "en": "COACH TIPPED! TAP TOW RESCUE BUTTON ON LEFT"},
	"hud_rescue_done": {"vi": "Đã cứu hộ xe về làn an toàn", "en": "Coach towed to safe lane"},
	"hud_cam_1p": {"vi": "Buồng Lái 1P", "en": "Cockpit 1P"},
	"hud_cam_3p": {"vi": "Góc Nhìn 3P (360°)", "en": "Chase 3P (360°)"},
	"hud_cam_wheel": {"vi": "Góc Bánh Trước", "en": "Front Wheel"},
	"hud_cam_cinematic": {"vi": "Góc Điện Ảnh", "en": "Cinematic"},
	"hud_cam_far": {"vi": "Góc Xa", "en": "Far Chase"},
	"hud_cam_orbit": {"vi": "Xoay 360", "en": "Orbit 360"},
	"hud_cam_rev": {"vi": "Cam Lùi", "en": "Reverse Cam"},
	"seat_adj_title": {"vi": "CHỈNH GÓC NHÌN & GƯƠNG 1P", "en": "1P SEAT & MIRROR ADJUST"},
	"seat_tab_seat": {"vi": "Ghế 1P", "en": "1P Seat"},
	"seat_tab_mirror_l": {"vi": "Gương Trái", "en": "Left Mirror"},
	"seat_tab_mirror_r": {"vi": "Gương Phải", "en": "Right Mirror"},
	"seat_pos_fb": {"vi": "Tiến / Lùi", "en": "Fwd / Back"},
	"seat_pos_ud": {"vi": "Cao / Thấp", "en": "Up / Down"},
	"seat_pos_lr": {"vi": "Trái / Phải", "en": "Left / Right"},
	"seat_pitch": {"vi": "Ngước / Cúi", "en": "Look Pitch"},
	"seat_fov": {"vi": "Góc Rộng FOV", "en": "View FOV"},
	"mirror_yaw": {"vi": "Xoay Trái / Phải", "en": "Pan Left / Right"},
	"mirror_pitch": {"vi": "Nâng / Hạ Gương", "en": "Tilt Up / Down"},
	"seat_reset_tab": {"vi": "Mặc Định", "en": "Reset"},
	"seat_done": {"vi": "Xong", "en": "Done"},
	"hud_seat_recenter": {"vi": "Đã căn giữa góc nhìn", "en": "View centered"},
	"hud_seat_reset_done": {"vi": "Đã đặt lại góc nhìn 1P mặc định", "en": "1P seat view reset"},
	"hud_mirror_reset_done": {"vi": "Đã đặt lại góc gương mặc định", "en": "Mirror angle reset"},
	"hud_livery_none": {"vi": "Chưa có ảnh PNG trong user://liveries/", "en": "No PNG found in user://liveries/"},
	"hud_livery_default_lbl": {"vi": "Skin: BlueSky 45 Mặc Định", "en": "Livery: BlueSky 45 Default"},
	"hud_livery_tpl_lbl": {"vi": "Skin: Khung UV Livery 2K", "en": "Livery: 2K UV Template"},
	"hud_livery_custom_fmt": {"vi": "Skin tùy chỉnh: %s", "en": "Custom livery: %s"},
}

const LOADING_TIPS_VI: Array[String] = [
	"Khi đổ dốc đèo 10%, hãy bật Phanh Cúp Pô (Retarder R1-R3) để hãm tốc mà không làm cháy má phanh.",
	"Bấm biểu tượng Con Mắt góc trái trên để chuyển nhanh sang chế độ HUD trong suốt rộng tầm nhìn.",
	"Chú ý đồng hồ áp suất hơi (10 bar): rà phanh liên tục dưới 3.5 bar sẽ tự động khóa phanh lò xo an toàn.",
	"Ở góc nhìn buồng lái 1P, bạn có thể chạm trực tiếp vào 8 công tắc 3D trên táp-lô để bật đèn, gạt mưa, mở cửa.",
	"Bạn có thể tự thiết kế Skin nhà xe PNG 2048x2048 rồi chép vào thư mục user://liveries/ để dán ngay trong Gara.",
	"Hệ thống bầu hơi ECAS 6 bóng sẽ tự động hạ gầm 6 cm khi mở cửa trước giúp hành khách lên xuống dễ dàng.",
	"Khi mặt đường ướt sau mưa, quãng đường phanh tăng hơn 45% - hãy giữ khoảng cách và vào cua sớm hơn.",
	"Dùng cụm 3 nút Còi (1-2-3) bên trái để chuyển đổi giữa còi hơi chuẩn, còi ngân cao và còi đôi trầm đặc trưng."
]

const LOADING_TIPS_EN: Array[String] = [
	"On 10% mountain descents, engage the 3-stage Retarder (R1-R3) to hold speed without overheating service brakes.",
	"Tap the Eye button in the top-left corner to toggle Minimal Ghost HUD for a clean, unobstructed highway view.",
	"Watch your 10-bar air gauge: heavy repeated braking below 3.5 bar engages the emergency spring brake lock.",
	"In 1P Cockpit view, tap any of the 8 illuminated 3D dashboard rocker switches directly on the dash.",
	"Drop custom 2048x2048 PNG coach liveries into user://liveries/ and preview them live on the 3D Garage turntable.",
	"ECAS 6-bellows air suspension automatically kneels 6 cm when opening the front door for easier boarding.",
	"Wet post-rain asphalt increases braking distance by over 45% - brake earlier and steer smoothly through corners.",
	"Expand the left Horn buttons (1-2-3) to switch between Standard Air Horn, High Melody Horn, and Deep Dual Horn."
]


func get_language() -> String:
	if ProfileState != null:
		var lang: String = str(ProfileState.language).strip_edges().to_lower()
		if lang == LANG_EN:
			return LANG_EN
	return LANG_VI


func set_language(lang_code: String, save_now: bool = true) -> void:
	var clean: String = LANG_EN if lang_code.strip_edges().to_lower() == LANG_EN else LANG_VI
	if ProfileState != null:
		var changed: bool = (ProfileState.language != clean)
		ProfileState.language = clean
		if save_now:
			ProfileState.save_profile()
		if changed and EventBus != null:
			EventBus.language_changed.emit(clean)
			EventBus.settings_changed.emit()


func t(key: String) -> String:
	var lang: String = get_language()
	var entry: Variant = STRINGS.get(key, null)
	if entry is Dictionary:
		var d: Dictionary = entry as Dictionary
		if d.has(lang):
			return str(d[lang])
		if d.has(LANG_VI):
			return str(d[LANG_VI])
	return key


func tf(key: String, args: Array) -> String:
	var fmt: String = t(key)
	if args.is_empty():
		return fmt
	return fmt % args


func get_zone_label(zone_id: String) -> String:
	match zone_id.strip_edges().to_lower():
		"bumps":
			return t("zone_bumps")
		"mountain":
			return t("zone_mountain")
		"highway":
			return t("zone_highway")
		_:
			return t("zone_yard")


func get_loading_tips() -> Array[String]:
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
