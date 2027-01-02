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
	"app_subtitle_v0121": {"vi": "Xe Khách 45 Chỗ - v0.1.21", "en": "45-Seat Touring Coach - v0.1.21"},
	"app_subtitle_v0122": {"vi": "Xe Khách 45 Chỗ - v0.1.22", "en": "45-Seat Touring Coach - v0.1.22"},
	"app_subtitle_v0123": {"vi": "Xe Khách 45 Chỗ - v0.1.23", "en": "45-Seat Touring Coach - v0.1.23"},
	"app_subtitle_v0124": {"vi": "Xe Khách 45 Chỗ - v0.1.24", "en": "45-Seat Touring Coach - v0.1.24"},
	"app_subtitle_v0125": {"vi": "Xe Khách 45 Chỗ - v0.1.25", "en": "45-Seat Touring Coach - v0.1.25"},
	"app_subtitle_v0126": {"vi": "Xe Khách 45 Chỗ - v0.1.26", "en": "45-Seat Touring Coach - v0.1.26"},
	"app_subtitle_v0127": {"vi": "Xe Khách 45 Chỗ - v0.1.27", "en": "45-Seat Touring Coach - v0.1.27"},
	"app_subtitle_v0128": {"vi": "Xe Khách 45 Chỗ - v0.1.28", "en": "45-Seat Touring Coach - v0.1.28"},
	"app_subtitle_v020": {"vi": "Xe Khách 45 Chỗ - v0.2.0", "en": "45-Seat Touring Coach - v0.2.0"},
	"app_subtitle_v021": {"vi": "Xe Khách 45 Chỗ - v0.2.1", "en": "45-Seat Touring Coach - v0.2.1"},
	"app_subtitle_v023": {"vi": "Xe Khách 45 Chỗ - v0.2.3", "en": "45-Seat Touring Coach - v0.2.3"},
	"app_subtitle_v024": {"vi": "Xe Khách 45 Chỗ - v0.2.4", "en": "45-Seat Touring Coach - v0.2.4"},
	"app_subtitle_v025": {"vi": "Xe Khách 45 Chỗ - v0.2.5", "en": "45-Seat Touring Coach - v0.2.5"},
	"app_subtitle_v026": {"vi": "Xe Khách 45 Chỗ - v0.2.6", "en": "45-Seat Touring Coach - v0.2.6"},
	"app_subtitle_v027": {"vi": "Xe Khách 45 Chỗ - v0.2.7", "en": "45-Seat Touring Coach - v0.2.7"},
	"app_subtitle_v028": {"vi": "Xe Khách 45 Chỗ - v0.2.8", "en": "45-Seat Touring Coach - v0.2.8"},
	"app_subtitle_v029": {"vi": "Xe Khách 45 Chỗ - v0.2.9", "en": "45-Seat Touring Coach - v0.2.9"},
	"app_subtitle_v0210": {"vi": "Xe Khách 45 Chỗ - v0.2.10", "en": "45-Seat Touring Coach - v0.2.10"},
	"app_subtitle_v0211": {"vi": "Xe Khách 45 Chỗ - v0.2.11", "en": "45-Seat Touring Coach - v0.2.11"},
	"app_subtitle_v0212": {"vi": "Xe Khách 45 Chỗ - v0.2.12", "en": "45-Seat Touring Coach - v0.2.12"},
	"app_subtitle_v0213": {"vi": "Xe Khách 45 Chỗ - v0.2.13", "en": "45-Seat Touring Coach - v0.2.13"},
	"app_subtitle_v0214": {"vi": "Xe Khách 45 Chỗ - v0.2.14", "en": "45-Seat Touring Coach - v0.2.14"},
	"app_subtitle_v0215": {"vi": "Xe Khách 45 Chỗ - v0.2.15", "en": "45-Seat Touring Coach - v0.2.15"},
	"app_subtitle_v0216": {"vi": "Xe Khách 45 Chỗ - v0.2.16", "en": "45-Seat Touring Coach - v0.2.16"},
	"app_subtitle_v0217": {"vi": "Xe Khách 45 Chỗ - v0.2.17", "en": "45-Seat Touring Coach - v0.2.17"},
	"app_subtitle_v0218": {"vi": "Xe Khách 45 Chỗ - v0.2.18", "en": "45-Seat Touring Coach - v0.2.18"},
	"app_subtitle_v0219": {"vi": "Xe Khách 45 Chỗ - v0.2.19", "en": "45-Seat Touring Coach - v0.2.19"},
	"app_subtitle_v0220": {"vi": "Xe Khách 45 Chỗ - v0.2.20 (Đá Ba Chồng & Địa Chất Triplanar)", "en": "45-Seat Touring Coach - v0.2.20 (Da Ba Chong Triplanar Geology)"},
	"app_subtitle_v0221": {"vi": "Xe Khách 45 Chỗ - v0.2.21 (Vườn Trái Cây & TT. Tân Phú)", "en": "45-Seat Touring Coach - v0.2.21 (Tan Phu Orchards & Town)"},
	"app_subtitle_v0222": {"vi": "Xe Khách 45 Chỗ - v0.2.22 (Ranh Giới Lâm Đồng & Madagui)", "en": "45-Seat Touring Coach - v0.2.22 (Lam Dong Border & Madagui)"},
	"app_subtitle_v0223": {"vi": "Xe Khách 45 Chỗ - v0.2.23 (Đại Tu Đồ Họa Toàn Diện 6 Trụ)", "en": "45-Seat Touring Coach - v0.2.23 (6-Pillar Graphics Overhaul)"},
	"app_subtitle_v0224": {"vi": "Xe Khách 45 Chỗ - v0.2.24 (Đèo Chuối & Cửa Ngõ Cao Nguyên)", "en": "45-Seat Touring Coach - v0.2.24 (Chuoi Pass & Highland Gateway)"},
	"app_subtitle_v0225": {"vi": "Xe Khách 45 Chỗ - v0.2.25 (Đại Tu Đô Thị & KCN)", "en": "45-Seat Touring Coach - v0.2.25 (Urban & KCN Overhaul)"},
	"app_subtitle_v0226": {"vi": "Xe Khách 45 Chỗ - v0.2.26 (Sửa Tải DLC Android)", "en": "45-Seat Touring Coach - v0.2.26 (Android DLC Fix)"},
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
	"menu_bus_cond_good": {"vi": "Tốt", "en": "Good"},
	"menu_bus_cond_warn": {"vi": "Cần Bảo Dưỡng", "en": "Needs Service"},
	"menu_bus_cond_crit": {"vi": "Hư Hỏng Nặng", "en": "Critical"},
	"garage_btn_refuel": {"vi": "Đổ Đầy Dầu", "en": "Refuel Full"},
	"garage_btn_repair": {"vi": "Sửa Xe 100%", "en": "Repair 100%"},
	"garage_refuel_done": {"vi": "Đã đổ đầy bình dầu 100%", "en": "Fuel tank refilled to 100%"},
	"garage_repair_done": {"vi": "Đã bảo dưỡng độ bền xe về 100%", "en": "Coach repaired to 100%"},
	"garage_not_enough_vnd": {"vi": "Không đủ VND để thực hiện dịch vụ", "en": "Not enough VND for service"},
	"garage_free_tag": {"vi": "Miễn phí", "en": "Free"},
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
		"vi": "Chế độ Sự Nghiệp (v0.3.0): Nhận hợp đồng chở khách liên tỉnh, đi qua trạm thu phí BOT, đón trả khách đúng bến, tích lũy VND mua thêm xe khách giường nằm.",
		"en": "Career Mode (v0.3.0): Run intercity passenger routes, clear BOT toll plazas, board passengers at terminals, and earn VND to grow your coach fleet."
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
		"vi": "Hồ Sơ Tài Xế (v0.3.0+): Theo dõi quãng đường lái an toàn, bằng lái hạng E và lịch sử chuyến đi.",
		"en": "Driver Profile (v0.3.0+): Track safe kilometers driven, Class-E commercial license rank, and trip logs."
	},
	"soon_events_desc": {
		"vi": "Thử thách & Quà tặng nhà xe sẽ mở cùng hệ thống Sự Nghiệp & Kinh tế VND ở bản v0.3.0.",
		"en": "Fleet challenges and daily rewards arrive alongside the Career & VND Economy update in v0.3.0."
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
	"garage_section_load": {"vi": "Bảo Dưỡng & Thông Số Xe", "en": "Maintenance & Coach Specs"},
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
	"zone_bxmd_moi": {"vi": "BX Miền Đông Mới", "en": "Mien Dong Terminal"},
	"zone_ga_suoi_tien": {"vi": "Ga Metro Suối Tiên", "en": "Suoi Tien Metro Station"},
	"zone_xa_lo_ha_noi": {"vi": "Xa Lộ Hà Nội - Thống Nhất", "en": "Hanoi Hwy - Thong Nhat"},
	"zone_kcn_binh_an": {"vi": "KCN Bình An - Đền Hùng", "en": "Binh An IP - Den Hung"},
	"zone_gara_binh_an": {"vi": "Gara Ô Tô Bình An", "en": "Binh An Repair Garage"},
	"zone_tram_xang_hiep_phu": {"vi": "Trạm Xăng Hiệp Phú 2", "en": "Hiep Phu 2 Fuel Station"},
	"zone_binh_an_km1": {"vi": "Cửa Ngõ Bình An (Km 1)", "en": "Binh An Gateway (Km 1)"},
	"zone_binh_an_fuel": {"vi": "Cây Xăng Bình An", "en": "Binh An Fuel Stop"},
	"zone_tan_van": {"vi": "Ngã Ba Tân Vạn", "en": "Tan Van Curve"},
	"zone_nga_ba_tan_van": {"vi": "Ngã Ba Tân Vạn (ĐT.743)", "en": "Tan Van Junction (DT.743)"},
	"zone_tram_xang_nam_dong": {"vi": "Trạm Xăng Dầu Nam Đông", "en": "Nam Dong Fuel Station"},
	"zone_icd_tan_van": {"vi": "Cảng Hàng Hóa Bến Sông", "en": "Ben Song Cargo Port"},
	"zone_cau_vuot_tan_van": {"vi": "Cầu Vượt Tân Vạn", "en": "Tan Van Overpass"},
	"zone_cau_dong_nai": {"vi": "Cầu Sông Đồng Nai", "en": "Dong Nai Bridge"},
	"zone_cau_dong_nai_west": {"vi": "Đường Dẫn Cầu Đồng Nai", "en": "Dong Nai Bridge Approach"},
	"zone_cau_song_dong_nai": {"vi": "Cầu Sông Đồng Nai", "en": "Dong Nai River Bridge"},
	"zone_bien_hoa_eastbank": {"vi": "Bờ Đông TP. Biên Hòa", "en": "Bien Hoa East Bank"},
	"zone_dong_nai_east": {"vi": "Bờ Đông Đồng Nai", "en": "Dong Nai East Bank"},
	"zone_cau_vuot_vung_tau": {"vi": "Cầu Vượt Ngã Tư Vũng Tàu", "en": "Vung Tau Flyover"},
	"zone_vong_xoay_vung_tau": {"vi": "Vòng Xoay Ngã Tư Vũng Tàu", "en": "Vung Tau Roundabout"},
	"zone_tram_xang_bien_hoa": {"vi": "Trạm Xăng Dầu Đồng Nai Đông", "en": "Dong Nai East Fuel Station"},
	"zone_kcn_bien_hoa": {"vi": "QL.1A - KCN Biên Hòa", "en": "QL.1A - Bien Hoa IP"},
	"zone_tram_dung_bien_hoa": {"vi": "Trạm Dừng Nghỉ Biên Hòa", "en": "Bien Hoa Coach Rest Stop"},
	"zone_deo_chuoi": {"vi": "Đèo Chuối (QL.20)", "en": "Chuoi Mountain Pass (QL.20)"},
	"zone_deo_baoloc_foot": {"vi": "Chân Đèo Bảo Lộc (QL.20)", "en": "Bao Loc Pass Foot (QL.20)"},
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
	"set_vol_music": {"vi": "Âm lượng Nhạc nền", "en": "Music Volume"},
	"set_music_track": {"vi": "Nhạc nền Menu", "en": "Menu Music"},
	"music_mode_shuffle": {"vi": "Ngẫu nhiên", "en": "Shuffle"},
	"music_track_1": {"vi": "Bản 1", "en": "Track 1"},
	"music_track_2": {"vi": "Bản 2", "en": "Track 2"},
	"music_track_3": {"vi": "Bản 3", "en": "Track 3"},
	"set_ui_sfx": {"vi": "Âm thanh bấm nút", "en": "UI Click Sound"},
	"set_default_horn": {"vi": "Kiểu còi mặc định", "en": "Default Horn"},
	"horn_1_label": {"vi": "1 - Còi Hơi", "en": "1 - Air Horn"},
	"horn_2_label": {"vi": "2 - Còi Ngân", "en": "2 - VN Melody"},
	"horn_3_label": {"vi": "3 - Còi Phố", "en": "3 - City Horn"},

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
	"hud_engine_off_hint": {"vi": "Động cơ đang tắt! Hãy bấm nút Đề Máy để khởi động", "en": "Engine is OFF! Tap Engine Start to crank"},
	"hud_engine_cranking": {"vi": "Đang đề máy...", "en": "Cranking engine..."},
	"hud_engine_started": {"vi": "Đã khởi động động cơ", "en": "Engine started"},
	"hud_engine_stopped": {"vi": "Đã tắt động cơ", "en": "Engine stopped"},
	"hud_engine_cannot_start_fuel": {"vi": "Hết dầu diesel! Bấm Cứu Hộ Khẩn Cấp để tiếp dầu", "en": "Out of diesel fuel! Tap Emergency Tow to refuel"},
	"hud_engine_cannot_start_dmg": {"vi": "Xe hư hỏng nặng (0%)! Bấm Cứu Hộ để sửa khẩn cấp", "en": "Coach disabled (0%)! Tap Emergency Tow to repair"},
	"hud_cruise_on_fmt": {"vi": "Ga tự động: %d km/h", "en": "Cruise Control: %d km/h"},
	"hud_cruise_off": {"vi": "Đã tắt Ga tự động", "en": "Cruise Control OFF"},
	"hud_cruise_need_speed": {"vi": "Cần chạy tối thiểu 25 km/h ở số tiến để bật Ga tự động", "en": "Drive at least 25 km/h in forward gear for Cruise"},
	"hud_cabin_light_off": {"vi": "Đèn nội thất: Tắt", "en": "Cabin Lights: OFF"},
	"hud_cabin_light_driver": {"vi": "Đèn nội thất: Khoang lái", "en": "Cabin Lights: Driver Dome"},
	"hud_cabin_light_full": {"vi": "Đèn nội thất: Toàn xe", "en": "Cabin Lights: Full Cabin"},
	"hud_stuck_hint": {"vi": "Xe bị kẹt hoặc lệch đường! Bấm nút Cứu Hộ bên trái", "en": "Coach stuck or off-road! Tap Tow Rescue on left"},
	"hud_out_of_fuel": {"vi": "HẾT DẦU DIESEL! BẤM CỨU HỘ ĐỂ TIẾP DẦU KHẨN CẤP", "en": "OUT OF FUEL! TAP TOW RESCUE FOR EMERGENCY REFUEL"},
	"hud_engine_destroyed": {"vi": "XE HƯ HỎNG 0%! BẤM CỨU HỘ ĐỂ SỬA XE KHẨN CẤP", "en": "COACH DISABLED 0%! TAP TOW RESCUE TO REPAIR"},
	"hud_emergency_service_fmt": {"vi": "Cứu hộ & bảo dưỡng khẩn cấp xong (-%s)", "en": "Emergency tow & service complete (-%s)"},
	"hud_emergency_service_free": {"vi": "Cứu hộ & tiếp dầu/vá xe khẩn cấp hoàn tất", "en": "Emergency tow & service complete"},
	"hud_damage_warn_fmt": {"vi": "Độ bền xe thấp (%d%%) - Công suất động cơ suy giảm!", "en": "Low integrity (%d%%) - Engine power reduced!"},
	"hud_reverse_cam_title": {"vi": "CAMERA LÙI", "en": "REVERSE CAM"},

	# --- v0.1.22 Settings Overhaul (Tabs 0/1/2/4), Sub-Modals, Day/Night & DLC Manager ---
	"set_auto_center": {"vi": "Tốc Độ Trả Lái", "en": "Auto-Center Speed"},
	"set_pedal_sens": {"vi": "Độ Nhạy Ga / Phanh", "en": "Pedal Sensitivity"},
	"set_gyro_invert": {"vi": "Đảo Chiều Nghiêng", "en": "Invert Tilt Gyro"},
	"set_gyro_calibrate": {"vi": "Hiệu Chuẩn Góc 0 Gyro", "en": "Calibrate 0° Gyro"},
	"set_gyro_cal_btn": {"vi": "Đặt Góc 0° Ngay", "en": "Zero Gyro Now"},
	"set_gyro_cal_done": {"vi": "Đã lưu góc 0° nghiêng máy", "en": "Gyro 0° offset calibrated"},
	"set_auto_blinker": {"vi": "Tự Tắt Xi-Nhan", "en": "Auto-Cancel Blinker"},
	"set_controls_guide": {"vi": "Hướng Dẫn Điều Khiển", "en": "Controls Guide"},
	"set_controls_guide_btn": {"vi": "Xem Hướng Dẫn & Phím Tắt", "en": "Open Controls & Shortcuts"},
	"guide_title": {"vi": "HƯỚNG DẪN ĐIỀU KHIỂN & PHÍM TẮT", "en": "DRIVING CONTROLS & SHORTCUTS"},
	"guide_sec_core": {"vi": "KHỞI ĐỘNG & VẬN HÀNH XE KHÁCH", "en": "COLD START & COACH DRIVING"},
	"guide_body_core": {"vi": "• Khởi động & Lăn bánh: Chạm nút ĐỀ màu cam (phím I) để đề máy, nhả Phanh tay (P / Space) và chọn số D hoặc R (T / G).\n• Ga tự động (CC): Chạy >= 25 km/h ở số D, chạm nút CC ngay trên HUD chính bên phải; nút < / > trên cần số chỉnh +-5 km/h (phím Y, -/+).\n• Bấm còi nhanh: Nhấn giữ tâm vô lăng (HUD 2D hoặc vô lăng 3D 1P) hay nút Còi trái để bóp còi; đổi kiểu còi trong Cài Đặt -> Lái Xe.\n• Đổ đèo 10%: Mở ngăn (...) chọn Retarder R0-R3 (phím R / F / B) để hãm xe an toàn, không cháy má phanh.", "en": "• Start & Drive: Tap amber START disc (I) to crank diesel engine, release Parking Brake (P / Space), and shift D or R (T / G).\n• Cruise Control (CC): Drive >= 25 km/h in D, tap CC right on the main right HUD; < / > above gear shifter steps +-5 km/h (keys Y, -/+).\n• Quick Horn: Press & hold the steering wheel center hub (2D HUD or 3D 1P wheel) or left Horn disc; select horn style in Driving settings.\n• 10% Mountain Pass: Open More (...) -> Retarder R0-R3 (keys R / F / B) to hold speed without brake fade."},
	"guide_sec_cockpit": {"vi": "TƯƠNG TÁC 1P, ĐÈN & CAMERA", "en": "1P COCKPIT, LIGHTS & CAMERAS"},
	"guide_body_cockpit": {"vi": "• 8 công tắc 3D & Tâm vô lăng 1P: Chạm trực tiếp dãy công tắc táp-lô để bật đèn, gạt mưa, mở cửa; nhấn tâm vô lăng 3D để bấm còi.\n• Căn giữa góc nhìn: Kéo màn hình để liếc quanh buồng lái 1P / xoay 360° 3P; chạm 1 lần để về tâm.\n• Xin đường & Đèn nội thất: Giữ nút NHÁY (J) để nháy pha; mở ngăn (...) -> LED (F4) bật đèn khoang lái (L1) hoặc toàn xe (L2).\n• Camera lùi: Vào số R sẽ tự hiện Camera Lùi có vạch khoảng cách (0 tiêu hao khi chạy tiến).", "en": "• 8 3D Switches & 1P Wheel Hub: Tap 3D dash switches for lights, wipers, doors; press the 3D steering wheel center hub to honk.\n• View & Orbit: Drag viewport to look around 1P or 360° orbit 3P; tap once to recenter.\n• Passing & Interior LED: Hold PASS (J) to flash high beams; open More (...) -> LED (F4) for Cockpit (L1) or Full Cabin (L2) lights.\n• Reverse Cam: Shifting to R automatically opens Reverse Cam PiP with guidelines."},
	"set_realism_preset": {"vi": "Độ Khó Mô Phỏng", "en": "Simulation Realism"},
	"set_realism_real": {"vi": "Thực Tế", "en": "Realistic"},
	"set_realism_basic": {"vi": "Cơ Bản", "en": "Basic"},
	"set_realism_custom": {"vi": "Tùy Chỉnh", "en": "Custom"},
	"set_realism_rules": {"vi": "Tùy Chọn Mô Phỏng", "en": "Realism Rules"},
	"set_rule_fuel": {"vi": "Tiêu Hao Dầu", "en": "Fuel Burn"},
	"set_rule_air": {"vi": "Cạn Hơi / Nóng Phanh", "en": "Air & Brake Fade"},
	"set_rule_fines": {"vi": "Phạt Giao Thông", "en": "Traffic Fines"},
	"set_speed_unit": {"vi": "Đơn Vị Tốc Độ", "en": "Speed Unit"},
	"unit_kmh": {"vi": "km/h", "en": "km/h"},
	"unit_mph": {"vi": "mph", "en": "mph"},
	"set_hud_opacity": {"vi": "Độ Đậm HUD", "en": "HUD Opacity"},
	"set_traffic_density": {"vi": "Mật Độ Giao Thông", "en": "Traffic Density"},
	"set_traffic_off": {"vi": "Tắt", "en": "Off"},
	"set_traffic_low": {"vi": "Ít", "en": "Low"},
	"set_traffic_med": {"vi": "Vừa", "en": "Medium"},
	"set_traffic_high": {"vi": "Đông", "en": "High"},
	"set_shadows": {"vi": "Đổ Bóng 3D", "en": "3D Shadows"},
	"set_shadow_off": {"vi": "Tắt", "en": "Off"},
	"set_shadow_low": {"vi": "Thấp", "en": "Low"},
	"set_shadow_high": {"vi": "Cao", "en": "High"},
	"set_draw_distance": {"vi": "Tầm Nhìn Vẽ", "en": "Draw Distance"},
	"set_dist_near": {"vi": "Gần", "en": "Near"},
	"set_dist_med": {"vi": "Vừa", "en": "Medium"},
	"set_dist_far": {"vi": "Xa", "en": "Far"},
	"set_res_scale": {"vi": "Tỷ Lệ Phân Giải", "en": "Resolution Scale"},
	"set_fps_counter": {"vi": "Bộ Đếm FPS", "en": "Show FPS Counter"},
	"set_day_night_cycle": {"vi": "Chu Kỳ Ngày - Đêm", "en": "Dynamic Day/Night"},
	"set_data_mgmt": {"vi": "Dữ Liệu & Mặc Định", "en": "Data & Defaults"},
	"set_reset_settings_btn": {"vi": "Khôi Phục Cài Đặt", "en": "Reset Settings"},
	"set_reset_save_btn": {"vi": "Xóa Dữ Liệu Lưu", "en": "Reset Save Data"},
	"set_about_row": {"vi": "Thông Tin & Pháp Lý", "en": "About & Legal"},
	"set_about_btn": {"vi": "Phiên Bản, Tác Giả & Quyền Riêng Tư", "en": "Credits & Privacy Policy"},
	"reset_set_title": {"vi": "KHÔI PHỤC CÀI ĐẶT MẶC ĐỊNH?", "en": "RESET SETTINGS TO DEFAULTS?"},
	"reset_set_body": {"vi": "Toàn bộ tùy chỉnh điều khiển, đồ họa, âm thanh và mô phỏng sẽ trở về mặc định. Tiền VND, đội xe và tình trạng xe vẫn được giữ nguyên.", "en": "All control, graphics, audio and realism settings will reset to defaults. Your VND balance, fleet and bus condition are preserved."},
	"reset_set_done": {"vi": "Đã khôi phục cài đặt mặc định", "en": "Settings restored to defaults"},
	"reset_save_title_1": {"vi": "XÓA DỮ LIỆU LƯU (BƯỚC 1/2)", "en": "RESET SAVE DATA (STEP 1/2)"},
	"reset_save_body_1": {"vi": "Thao tác này sẽ xóa toàn bộ hồ sơ tài xế, số dư VND, lịch sử bảo dưỡng xe và cài đặt về trạng thái mới cài game. Bạn có chắc muốn tiếp tục?", "en": "This will erase your driver profile, VND balance, bus maintenance history and settings back to a fresh install. Continue?"},
	"reset_save_next_btn": {"vi": "Tiếp Tục Xác Nhận", "en": "Continue to Confirm"},
	"reset_save_title_2": {"vi": "XÁC NHẬN XÓA VĨNH VIỄN (BƯỚC 2/2)", "en": "FINAL CONFIRMATION (STEP 2/2)"},
	"reset_save_body_2": {"vi": "Không thể hoàn tác sau khi xóa! Nhấn nút đỏ bên dưới để xóa sạch dữ liệu lưu và bắt đầu lại từ đầu.", "en": "This action cannot be undone! Tap the red button below to wipe save data and start a fresh career."},
	"reset_save_confirm_btn": {"vi": "XÓA SẠCH & CHƠI LẠI", "en": "WIPE SAVE & RESTART"},
	"reset_save_done": {"vi": "Đã xóa dữ liệu lưu và khôi phục hồ sơ mới", "en": "Save data wiped and fresh profile created"},
	"about_title": {"vi": "THÔNG TIN & CHÍNH SÁCH QUYỀN RIÊNG TƯ", "en": "CREDITS & PRIVACY POLICY"},
	"about_body_credits": {"vi": "Bus Simulator Viet Nam (BSVN) — Phiên bản v%s\nPhát triển độc lập bởi BSVN Studio trên nền tảng Godot Engine 4.7.2 (Forward Mobile: Metal iOS / Vulkan Android).\nPhông chữ tiếng Việt bản quyền mở SIL OFL 1.1 (Chakra Petch & Be Vietnam Pro). Toàn bộ mẫu xe, tên nhà xe và tuyến đường mặc định là thiết kế nguyên bản.", "en": "Bus Simulator Viet Nam (BSVN) — Version v%s\nIndependently developed by BSVN Studio on Godot Engine 4.7.2 (Forward Mobile: Metal iOS / Vulkan Android).\nOpen-licensed SIL OFL 1.1 fonts (Chakra Petch & Be Vietnam Pro). All bundled coaches, liveries and routes are original designs."},
	"about_sec_privacy": {"vi": "CHÍNH SÁCH QUYỀN RIÊNG TƯ (OFFLINE-FIRST)", "en": "PRIVACY POLICY (OFFLINE-FIRST)"},
	"about_body_privacy": {"vi": "• Không thu thập dữ liệu cá nhân, không theo dõi định vị GPS, không gửi telemetry ngầm.\n• Hồ sơ chơi (bsvn_profile_save.json) và Skin PNG (user://liveries/) được lưu cục bộ 100% trên thiết bị của bạn.\n• Kết nối mạng chỉ được sử dụng khi bạn chủ động tải gói bản đồ/xe mở rộng Asset-Only (.pck) trong mục Quản Lý DLC.", "en": "• Zero personal data collection, zero GPS tracking, and zero background analytics.\n• Save profiles (bsvn_profile_save.json) and custom PNG liveries (user://liveries/) stay 100% local on your device.\n• Network access is used strictly when you explicitly download Asset-Only (.pck) expansion packs in the DLC Manager."},
	"menu_dlc_packs": {"vi": "Gói Mở Rộng / DLC", "en": "DLC & Map Packs"},
	"menu_dlc_short": {"vi": "DLC", "en": "DLC"},
	"launch_dlc_btn": {"vi": "Quản Lý DLC", "en": "DLC Packs"},
	"dlc_title": {"vi": "QUẢN LÝ GÓI MỞ RỘNG & BẢN ĐỒ (.PCK)", "en": "EXPANSION & MAP PACK MANAGER (.PCK)"},
	"dlc_refresh_btn": {"vi": "Kiểm Tra Cập Nhật", "en": "Check Updates"},
	"dlc_summary_fmt": {"vi": "Nền tảng Base v%s | Asset-Only .pck | Đã gắn: %d/%d gói", "en": "Base v%s | Asset-Only .pck | Mounted: %d/%d packs"},
	"dlc_empty_title": {"vi": "Toàn bộ nội dung cốt lõi đã sẵn sàng ngoại tuyến!", "en": "All core content is installed & offline-ready!"},
	"dlc_empty_body": {"vi": "Bản cài đặt gốc đã bao gồm xe BlueSky 45 Touring và khu thử nghiệm 4 vùng rt00_test_corridor chơi mượt không cần mạng.\nCác gói mở rộng tuyến đường Việt Nam (QL20 Đèo Bảo Lộc - Đà Lạt, Miền Tây, Đèo Hải Vân) và đội xe giường nằm VIP sẽ xuất hiện tại đây khi phát hành.", "en": "Your Base build already includes BlueSky 45 Touring and the 4-zone rt00_test_corridor for full offline driving.\nUpcoming Vietnam expansion route packs (QL20 Bao Loc Pass - Da Lat, Mekong Delta, Hai Van Pass) and VIP Sleeper fleets will appear here once published."},
	"dlc_status_not_installed": {"vi": "Chưa tải", "en": "Not Installed"},
	"dlc_status_installed_unmounted": {"vi": "Đã tải (Chưa gắn)", "en": "Downloaded (Unmounted)"},
	"dlc_status_downloading": {"vi": "Đang tải", "en": "Downloading"},
	"dlc_status_verifying": {"vi": "Kiểm tra SHA-256", "en": "Verifying SHA-256"},
	"dlc_status_mounted": {"vi": "Đã cài & Gắn", "en": "Installed & Mounted"},
	"dlc_status_update": {"vi": "Có bản mới", "en": "Update Available"},
	"dlc_status_error": {"vi": "Lỗi gói", "en": "Pack Error"},
	"dlc_btn_download": {"vi": "Tải Về", "en": "Download"},
	"dlc_btn_cancel": {"vi": "Hủy Tải", "en": "Cancel"},
	"dlc_btn_mount": {"vi": "Gắn Gói", "en": "Mount"},
	"dlc_btn_delete": {"vi": "Gỡ Bỏ", "en": "Remove"},
	"dlc_kind_route": {"vi": "Bản Đồ Tuyến", "en": "Route Pack"},
	"dlc_kind_fleet": {"vi": "Đội Xe Mới", "en": "Fleet Pack"},
	"dlc_kind_media": {"vi": "Gói Nội Dung", "en": "Asset Pack"},
	"dlc_toast_refreshed": {"vi": "Đã làm mới danh sách gói DLC", "en": "DLC manifest refreshed"},
	"dlc_toast_deleted": {"vi": "Đã gỡ gói DLC và giải phóng bộ nhớ", "en": "DLC pack removed cleanly"},
	"dlc_toast_mounted": {"vi": "Đã gắn gói DLC vào trò chơi", "en": "DLC pack mounted into game"},
	"dlc_toast_err": {"vi": "Không thể thực hiện thao tác gói DLC", "en": "DLC pack operation failed"},
	"dlc_err_network": {"vi": "Lỗi mạng - không thể kết nối máy chủ tải gói", "en": "Network error - unable to reach download server"},
	"dlc_err_space": {"vi": "Không đủ dung lượng bộ nhớ trống trên thiết bị", "en": "Not enough free storage space on device"},
	"dlc_err_version": {"vi": "Cần cập nhật phiên bản ứng dụng mới hơn để tải gói này", "en": "A newer app version is required for this pack"},
	"dlc_err_verify": {"vi": "Tệp tải về bị lỗi kiểm tra SHA-256 - vui lòng thử lại", "en": "Downloaded file failed SHA-256 check - please retry"},
	"dlc_err_mount": {"vi": "Không thể gắn gói .pck vào trò chơi - vui lòng thử lại", "en": "Could not mount .pck pack - please retry"},

	# --- v0.1.23 Onboarding Hints, PauseMenu Pro (Photo Mode), Full-Screen Route Map & QCVN Speed Limit ---
	"hint_badge": {"vi": "GỢI Ý", "en": "TIP"},
	"hint_dismiss": {"vi": "Đã Hiểu", "en": "Got It"},
	"hint_engine_start": {"vi": "Chạm nút ĐỀ màu cam bên phải (hoặc phím I) để khởi động động cơ diesel.", "en": "Tap the amber START button on the right (or press I) to crank the diesel engine."},
	"hint_release_park_shift_d": {"vi": "Hãy nhả Phanh tay (P) và chọn số D trên cần số để bắt đầu lăn bánh!", "en": "Release the Parking Brake (P) and shift into D to start driving!"},
	"hint_cockpit_3d_switches": {"vi": "Mẹo 1P: Chạm trực tiếp 8 công tắc 3D trên táp-lô để bật đèn, gạt mưa, mở cửa.", "en": "1P Tip: Tap any of the 8 3D rocker switches directly on the dashboard."},
	"hint_recenter_tap": {"vi": "Mẹo góc nhìn: Chạm 1 lần vào giữa màn hình để đưa camera về chính giữa.", "en": "View Tip: Tap once in the center of the screen to smoothly recenter your camera."},
	"hint_mountain_retarder": {"vi": "Đổ đèo 10%: Bật Phanh Cúp Pô (Retarder R1-R3) để hãm tốc, tránh cháy má phanh!", "en": "10% Mountain Pass: Engage Retarder R1-R3 to hold speed and prevent brake overheat!"},
	"hud_park_or_neutral_gas_toast": {"vi": "Hãy nhả Phanh tay (P) và vào số D để chạy xe!", "en": "Release Parking Brake (P) and shift to D to drive!"},

	"pause_photo_mode": {"vi": "Chụp Ảnh (Photo)", "en": "Photo Mode"},
	"pause_restart": {"vi": "Chạy Lại Từ Đầu", "en": "Restart Trip"},
	"pause_trip_dist": {"vi": "Quãng Đường", "en": "Trip Distance"},
	"pause_trip_fuel": {"vi": "Dầu Đã Hao", "en": "Fuel Used"},
	"pause_trip_cond": {"vi": "Độ Bền Xe", "en": "Coach Health"},
	"pause_trip_viol": {"vi": "Vi Phạm", "en": "Infractions"},
	"pause_confirm_garage_title": {"vi": "QUAY VỀ GARA NHÀ XE?", "en": "RETURN TO GARAGE?"},
	"pause_confirm_garage_body": {"vi": "Tiến độ chuyến đang lái (quãng đường & lịch trình hiện tại) sẽ kết thúc và bạn sẽ quay về Gara. Tình trạng dầu và độ bền xe vẫn được lưu tự động.", "en": "Your current driving trip summary will end and you will return to the Main Garage. Fuel level and coach integrity are saved automatically."},
	"pause_confirm_garage_yes": {"vi": "Xác Nhận Về Gara", "en": "Yes, Return to Garage"},
	"pause_restart_done": {"vi": "Đã đặt lại chuyến đi từ đầu", "en": "Trip restarted from spawn zone"},

	"photo_title": {"vi": "CHẾ ĐỘ CHỤP ẢNH", "en": "PHOTO MODE"},
	"photo_drag_hint": {"vi": "Vuốt để xoay 360° • Chụm 2 ngón để Zoom", "en": "Drag to orbit 360° • Pinch to Zoom"},
	"photo_tap_restore_ui": {"vi": "Chạm màn hình để hiện lại bảng điều khiển", "en": "Tap anywhere to restore Photo Mode UI"},
	"photo_zoom": {"vi": "Khoảng Cách", "en": "Distance"},
	"photo_height": {"vi": "Độ Cao", "en": "Height"},
	"photo_fov": {"vi": "Góc Rộng FOV", "en": "FOV"},
	"photo_time": {"vi": "Giờ Trong Ngày", "en": "Time of Day"},
	"photo_weather_dry": {"vi": "Khô Ráo", "en": "Dry Road"},
	"photo_weather_wet": {"vi": "Ướt Mưa", "en": "Wet Road"},
	"photo_lights_off": {"vi": "Đèn: Tắt", "en": "Lights: Off"},
	"photo_lights_low": {"vi": "Đèn: Cos", "en": "Lights: Low"},
	"photo_lights_high": {"vi": "Đèn: Pha", "en": "Lights: High"},
	"photo_cabin_off": {"vi": "Cabin: Tắt", "en": "Cabin: Off"},
	"photo_cabin_1": {"vi": "Cabin: Lái", "en": "Cabin: Driver"},
	"photo_cabin_2": {"vi": "Cabin: Toàn Xe", "en": "Cabin: Full"},
	"photo_door_open": {"vi": "Cửa: Mở", "en": "Door: Open"},
	"photo_door_closed": {"vi": "Cửa: Đóng", "en": "Door: Closed"},
	"photo_door_locked_moving": {"vi": "Xe đang chạy > 5 km/h (khóa mở cửa an toàn)", "en": "Coach moving > 5 km/h (door safety lock)"},
	"photo_hide_ui": {"vi": "Ẩn Giao Diện", "en": "Hide UI"},
	"photo_reset": {"vi": "Góc Chuẩn", "en": "Reset Cam"},
	"photo_save": {"vi": "Lưu Ảnh PNG", "en": "Save Photo"},
	"photo_exit": {"vi": "Thoát", "en": "Exit"},
	"photo_saved_fmt": {"vi": "Đã lưu ảnh: %s", "en": "Photo saved: %s"},
	"photo_save_fail": {"vi": "Không thể lưu ảnh chụp màn hình", "en": "Failed to save screenshot"},

	"map_title": {"vi": "BẢN ĐỒ TOÀN TUYẾN", "en": "FULL-SCREEN ROUTE MAP"},
	"map_hint": {"vi": "Kéo để di chuyển • Zoom +/- • Chạm tuyến đường để ghim điểm đến", "en": "Drag to pan • Zoom +/- • Tap route to pin a waypoint"},
	"map_btn_center": {"vi": "Vị Trí Xe", "en": "Center Bus"},
	"map_btn_fit": {"vi": "Toàn Tuyến", "en": "Fit Route"},
	"map_btn_clear_pin": {"vi": "Xóa Ghim", "en": "Clear Pin"},
	"map_waypoint_dist_fmt": {"vi": "Điểm ghim: %s (cách %.2f %s)", "en": "Waypoint: %s (%.2f %s away)"},
	"map_waypoint_none": {"vi": "Chưa ghim điểm đến — Chạm vào tuyến đường để đặt ghim", "en": "No waypoint pinned — Tap anywhere along the route to pin"},
	"map_waypoint_pinned": {"vi": "Điểm Ghim Tuyến", "en": "Route Waypoint"},
	"map_poi_terminal": {"vi": "Bến Xe", "en": "Terminal"},
	"map_poi_fuel": {"vi": "Trạm Xăng / Dừng Chân", "en": "Fuel & Rest"},
	"map_poi_bot": {"vi": "Trạm BOT", "en": "BOT Toll"},
	"map_poi_pass": {"vi": "Đèo 10%", "en": "10% Pass"},
	"map_poi_hazard": {"vi": "Đường Lồi Lõm", "en": "Rough Road"},
	"map_legend_limit_fmt": {"vi": "Giới hạn QCVN: %d %s", "en": "Speed Limit: %d %s"},

	"hud_overspeed_warn_fmt": {"vi": "QUÁ TỐC ĐỘ! Giới hạn %d %s — Hãy giảm ga!", "en": "OVERSPEED! Limit %d %s — Slow down!"},
	"hud_low_fuel_warn": {"vi": "SẮP HẾT DẦU (<15%)! Hãy ghé trạm xăng!", "en": "LOW FUEL (<15%)! Refuel at station!"},
	"hud_heavy_damage_warn": {"vi": "XE HƯ HỎNG NẶNG (<40%)! Công suất động cơ bị giảm", "en": "HEAVY DAMAGE (<40%)! Engine power reduced"},
	"hud_trip_km_fmt": {"vi": "%.1f km", "en": "%.1f km"},
	"hud_trip_mi_fmt": {"vi": "%.1f mi", "en": "%.1f mi"},

	# --- v0.2.0 Real-World Field POI Interactivity ---
	"field_fuel_done": {"vi": "Đã đổ đầy %.0f L dầu diesel (-%s đ)", "en": "Refueled %.0f L diesel (-%s VND)"},
	"field_fuel_done_free": {"vi": "Đã đổ đầy dầu diesel tại trạm!", "en": "Tank refueled at station!"},
	"field_repair_done_paid": {"vi": "Đã sửa xe +%d%% độ bền (-%s đ)", "en": "Coach repaired +%d%% (-%s VND)"},
	"field_repair_done_free": {"vi": "Đã sửa chữa toàn diện xe khách về 100% tại Gara!", "en": "Coach fully repaired to 100% at Garage!"},
	"field_rest_done": {"vi": "Đã nghỉ ngơi +6 giờ (%.0f:00)", "en": "Rested +6 hours (%.0f:00)"},
	"field_bot_paid": {"vi": "ETC tự động: Trạm BOT (-%s đ)", "en": "ETC Auto-Pass: BOT Toll (-%s VND)"},
	"poi_binh_an_repair_garage": {"vi": "Gara Sửa Chữa Xe Khách Bình An", "en": "Binh An Coach Repair Garage"},
	"poi_bxmd_moi": {"vi": "Bến Xe Miền Đông Mới", "en": "New Mien Dong Terminal"},
	"poi_bxmd_gate": {"vi": "Cổng Bến Xe Miền Đông Mới", "en": "New Mien Dong Terminal Gate"},
	"poi_ga_suoi_tien": {"vi": "Ga Metro Bến Xe Suối Tiên", "en": "Suoi Tien Metro Station"},
	"poi_bv_ung_buou_cs2": {"vi": "Bệnh Viện Đa Khoa Cơ Sở 2", "en": "General Hospital Campus 2"},
	"poi_den_hung": {"vi": "Cổng & Đồi Rừng Đền Hùng", "en": "Hung Kings Memorial Gate"},
	"poi_thong_nhat": {"vi": "Ngã Ba Đường Thống Nhất (KCN Bình An)", "en": "Thong Nhat Junction (Binh An IP)"},
	"poi_gara_binh_an": {"vi": "Gara Ô Tô Bình An (Sửa Xe)", "en": "Binh An Coach Repair Garage"},
	"poi_tram_xang_hiep_phu": {"vi": "Trạm Xăng Dầu Hiệp Phú 2", "en": "Hiep Phu 2 Fuel Station"},
	"poi_tan_van_km2": {"vi": "Cửa Ngõ Tân Vạn (Quay Đầu Km 2.1)", "en": "Tan Van Gateway (Km 2.1 Turnaround)"},
	"poi_nha_may_ngk_saigon": {"vi": "Nhà Máy Nước Giải Khát Sài Gòn", "en": "Saigon Beverage Plant"},
	"poi_tong_kho_dai_an": {"vi": "Tổng Kho Đại An", "en": "Dai An Logistics Depot"},
	"poi_binh_an_km1": {"vi": "Cửa Ngõ Bình An (Quay Đầu Km 1)", "en": "Binh An Gateway (Km 1 Turnaround)"},
	"poi_nga_ba_tan_van": {"vi": "Ngã Ba Tân Vạn (ĐT.743)", "en": "Tan Van Junction (DT.743)"},
	"poi_tram_xang_nam_dong": {"vi": "Trạm Xăng Dầu Nam Đông", "en": "Nam Dong Fuel Station"},
	"poi_cang_ben_song": {"vi": "Cảng Hàng Hóa Bến Sông (ICD Tân Vạn)", "en": "Ben Song Cargo Port (ICD Tan Van)"},
	"poi_cau_dong_nai_km3": {"vi": "Cầu Vượt Tân Vạn - Đường Dẫn Cầu Đồng Nai", "en": "Tan Van Overpass - Dong Nai Approach"},
	"poi_cau_song_dong_nai": {"vi": "Cầu Sông Đồng Nai (453m)", "en": "Dong Nai River Bridge (453m)"},
	"poi_bien_hoa_eastbank_km4": {"vi": "Cửa Ngõ TP. Biên Hòa (Quay Đầu Km 4.2)", "en": "Bien Hoa Gateway (Km 4.2 Turnaround)"},
	"turnaround_km04": {"vi": "Cửa Ngõ TP. Biên Hòa — Quay Đầu Km 4.2", "en": "Bien Hoa Gateway — Km 4.2 Turnaround"},
	"poi_cau_vuot_vung_tau": {"vi": "Cầu Vượt Ngã Tư Vũng Tàu", "en": "Vung Tau Junction Flyover"},
	"poi_tram_xang_bien_hoa": {"vi": "Trạm Xăng Dầu Đồng Nai Đông", "en": "Dong Nai East Fuel Station"},
	"poi_tram_dung_bien_hoa": {"vi": "Trạm Dừng Nghỉ Xe Khách Biên Hòa", "en": "Bien Hoa Coach Rest Stop"},
	"poi_kcn_bien_hoa_km5": {"vi": "QL.1A / KCN Biên Hòa (Quay Đầu Km 5.2)", "en": "QL.1A / Bien Hoa IP (Km 5.2 Turnaround)"},
	"turnaround_km05": {"vi": "QL.1A / KCN Biên Hòa — Quay Đầu Km 5.2", "en": "QL.1A / Bien Hoa IP — Km 5.2 Turnaround"},
}

const LOADING_TIPS_VI: Array[String] = [
	"Khi đổ dốc đèo 10%, hãy bật Phanh Cúp Pô (Retarder R1-R3) để hãm tốc mà không làm cháy má phanh.",
	"Bấm biểu tượng Con Mắt góc trái trên để chuyển nhanh sang chế độ HUD trong suốt rộng tầm nhìn.",
	"Chú ý đồng hồ áp suất hơi (10 bar): rà phanh liên tục dưới 3.5 bar sẽ tự động khóa phanh lò xo an toàn.",
	"Ở góc nhìn buồng lái 1P, bạn có thể chạm trực tiếp vào 8 công tắc 3D trên táp-lô để bật đèn, gạt mưa, mở cửa.",
	"Bạn có thể tự thiết kế Skin nhà xe PNG 2048x2048 rồi chép vào thư mục user://liveries/ để dán ngay trong Gara.",
	"Hệ thống bầu hơi ECAS 6 bóng sẽ tự động hạ gầm 6 cm khi mở cửa trước giúp hành khách lên xuống dễ dàng.",
	"Khi mặt đường ướt sau mưa, quãng đường phanh tăng hơn 45% - hãy giữ khoảng cách và vào cua sớm hơn.",
	"Dùng cụm 3 nút Còi (1-2-3) bên trái để chuyển đổi giữa còi hơi, còi ngân và còi phố đặc trưng."
]

const LOADING_TIPS_EN: Array[String] = [
	"On 10% mountain descents, engage the 3-stage Retarder (R1-R3) to hold speed without overheating service brakes.",
	"Tap the Eye button in the top-left corner to toggle Minimal Ghost HUD for a clean, unobstructed highway view.",
	"Watch your 10-bar air gauge: heavy repeated braking below 3.5 bar engages the emergency spring brake lock.",
	"In 1P Cockpit view, tap any of the 8 illuminated 3D dashboard rocker switches directly on the dash.",
	"Drop custom 2048x2048 PNG coach liveries into user://liveries/ and preview them live on the 3D Garage turntable.",
	"ECAS 6-bellows air suspension automatically kneels 6 cm when opening the front door for easier boarding.",
	"Wet post-rain asphalt increases braking distance by over 45% - brake earlier and steer smoothly through corners.",
	"Expand the left Horn buttons (1-2-3) to switch between Air Horn, VN Melody, and City Horn."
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
	var clean: String = zone_id.strip_edges().to_lower()
	match clean:
		"bumps":
			return t("zone_bumps")
		"mountain":
			return t("zone_mountain")
		"highway":
			return t("zone_highway")
		"bxmd_moi":
			return t("zone_bxmd_moi")
		"ga_suoi_tien":
			return t("zone_ga_suoi_tien")
		"xa_lo_ha_noi":
			return t("zone_xa_lo_ha_noi")
		"kcn_binh_an":
			return t("zone_kcn_binh_an")
		"gara_binh_an":
			return t("zone_gara_binh_an")
		"tram_xang_hiep_phu":
			return t("zone_tram_xang_hiep_phu")
		"binh_an_km1":
			return t("zone_binh_an_km1")
		"binh_an_fuel":
			return t("zone_binh_an_fuel")
		"tan_van":
			return t("zone_tan_van")
		"nga_ba_tan_van":
			return t("zone_nga_ba_tan_van")
		"tram_xang_nam_dong":
			return t("zone_tram_xang_nam_dong")
		"icd_tan_van":
			return t("zone_icd_tan_van")
		"cau_vuot_tan_van":
			return t("zone_cau_vuot_tan_van")
		"cau_dong_nai":
			return t("zone_cau_dong_nai")
		"cau_dong_nai_west":
			return t("zone_cau_dong_nai_west")
		"cau_song_dong_nai":
			return t("zone_cau_song_dong_nai")
		"bien_hoa_eastbank":
			return t("zone_bien_hoa_eastbank")
		"dong_nai_east":
			return t("zone_dong_nai_east")
		"cau_vuot_vung_tau":
			return t("zone_cau_vuot_vung_tau")
		"vong_xoay_vung_tau":
			return t("zone_vong_xoay_vung_tau")
		"tram_xang_bien_hoa":
			return t("zone_tram_xang_bien_hoa")
		"kcn_bien_hoa":
			return t("zone_kcn_bien_hoa")
		"tram_dung_bien_hoa":
			return t("zone_tram_dung_bien_hoa")
		_:
			var dyn_key: String = "zone_" + clean
			if not clean.is_empty() and STRINGS.has(dyn_key):
				return t(dyn_key)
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
