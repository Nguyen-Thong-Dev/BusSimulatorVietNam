extends Node

# Frozen Studio & Gameplay Constants (Autoload: GameConstants)
# Single Source of Truth: docs/studio/TECH_CONTRACTS.md

# --- 3D Physics Layers (TECH_CONTRACTS.md Section 2.1) ---
const LAYER_ROAD_TERRAIN: int = 1 << 0
const LAYER_STATIC_PROPS: int = 1 << 1
const LAYER_PLAYER_BUS: int = 1 << 2
const LAYER_TRAFFIC_VEHICLE: int = 1 << 3
const LAYER_MOTORBIKE_AI: int = 1 << 4
const LAYER_PEDESTRIAN: int = 1 << 5
const LAYER_INTERACT_TRIGGER: int = 1 << 6
const LAYER_TOLL_AND_GATE: int = 1 << 7
const LAYER_CAMERA_OCCLUDER: int = 1 << 8
const LAYER_COCKPIT_INTERACT: int = 1 << 9

const MASK_BUS_COLLISION: int = LAYER_ROAD_TERRAIN | LAYER_STATIC_PROPS | LAYER_TRAFFIC_VEHICLE | LAYER_MOTORBIKE_AI | LAYER_TOLL_AND_GATE
const MASK_WHEEL_RAY: int = LAYER_ROAD_TERRAIN | LAYER_STATIC_PROPS
const MASK_CAMERA_SPRING: int = LAYER_ROAD_TERRAIN | LAYER_STATIC_PROPS

# --- Visual Render Layers (TECH_CONTRACTS.md Section 2.2, v0.2.5 Layer Isolation) ---
const VISUAL_LAYER_WORLD: int = 1 << 0
const VISUAL_LAYER_COCKPIT: int = 1 << 1
const VISUAL_LAYER_MIRROR_SURFACE: int = 1 << 2
const VISUAL_LAYER_WORLD_DETAIL: int = 1 << 3
const VISUAL_LAYER_CABIN: int = 1 << 4
const VISUAL_MASK_MAIN_CAM: int = VISUAL_LAYER_WORLD | VISUAL_LAYER_COCKPIT | VISUAL_LAYER_MIRROR_SURFACE | VISUAL_LAYER_WORLD_DETAIL | VISUAL_LAYER_CABIN
const VISUAL_MASK_MIRROR_CAM: int = VISUAL_LAYER_WORLD

# --- Budgets, Target Engine & Drivetrain Constants (TECH_CONTRACTS.md Section 3) ---
const TARGET_ENGINE_VERSION: String = "4.7.2"
const MAP_STANDARD_REV: String = "6.6"
const MAX_DRAW_CALLS_MOBILE: int = 350
const MAX_DRAW_CALLS_HIGH_MOBILE: int = 400
const TARGET_DRAW_CALLS_SEG01_MEDIUM: int = 305
const MAX_PRIMITIVES_1P_MOBILE: int = 280000
const MAX_VRAM_720P_MB: float = 210.0
const MAX_PRIMITIVES_1P_WORLD_V2: int = 360000
const TARGET_PRIMITIVES_1P_SEG01_MEDIUM: int = 335000
const TARGET_PRIMITIVES_1P_SEG01_REV62_MAX: int = 335000
const MAX_VRAM_720P_WORLD_V2_MB: float = 300.0
const TARGET_VRAM_720P_MEDIUM_MB: float = 260.0
# --- v0.2.14-v0.2.15 Global Look-Dev, Color Grading & ADR-0008 Rev 6.3 / Rev 6.4 Invariants ---
const LOOKDEV_DAY_CONTRAST_MIN: float = 1.02
const LOOKDEV_DAY_CONTRAST_MAX: float = 1.08
const LOOKDEV_DAY_SATURATION_MIN: float = 0.94
const LOOKDEV_DAY_SATURATION_MAX: float = 1.03
const LOOKDEV_SHADOW_BLUR_MIN: float = 0.85
const REV63_SHADOW_BLUR_DEFAULT: float = 0.95
const REV63_PSSM_MEDIUM_MAX_DIST_M: float = 100.0
const REV62_HORIZON_MID_HAZE_MIN: float = 0.65
const REV62_HORIZON_MID_DIST_MIN_M: float = 600.0
const REV64_WALL_NORMAL_SCALE_MAX: float = 0.45
const REV64_WALL_NORMAL_MEAN_SLOPE_MAX: float = 0.08
const REV64_DETAIL_MICRO_SLOPE_MAX: float = 0.05
const REV64_VEHICLE_MIN_TRIS: int = 1200
const REV64_VEHICLE_MAX_TRIS: int = 7200
const REV66_TRAFFIC_LOD0_MIN_TRIS: int = 2800
const REV66_TRAFFIC_LOD0_MAX_TRIS: int = 7200
const REV66_SHADOW_ATLAS_MOBILE_LOW_MED: int = 1024
const REV66_SHADOW_ATLAS_MOBILE_HIGH: int = 2048
const REV66_ANISO_FILTER_LEVEL: int = 3
# --- Mobile-Only Resolution Scale & QA SSOT Thresholds ---
const MOBILE_RES_SCALE_LOW: float = 0.60
const MOBILE_RES_SCALE_MEDIUM: float = 0.70
const MOBILE_RES_SCALE_HIGH: float = 0.80
const MOBILE_RES_SCALE_MIN: float = 0.60
const MOBILE_RES_SCALE_MAX: float = 1.00
const QA_WORLD_RAYCAST_FLOAT_P1_M: float = 0.25
const QA_WORLD_RAYCAST_SLOPE_GAP_P1_M: float = 0.40
const QA_WORLD_RAYCAST_TOE_WALL_P1_M: float = 0.75
const QA_AUDIO_PEAK_MAX_DB: float = -0.3
const REV64_VEHICLE_PAINT_ROUGH_MIN: float = 0.20
const REV64_VEHICLE_PAINT_ROUGH_MAX: float = 0.38
const REV64_VEHICLE_PAINT_NORMAL_SCALE_MAX: float = 0.15
const MAIN_FACADE_MAX_LINES: int = 400
const SHADOW_CASTER_NEAR_RANGE_M: float = 106.0
const NIGHT_SHADOW_FADE_START: float = 0.55
const NIGHT_SHADOW_OFF_THRESHOLD: float = 0.85
const MAX_POOLED_LAMPS_LOW: int = 1
const MAX_POOLED_LAMPS_MEDIUM: int = 2
const MAX_POOLED_LAMPS_HIGH: int = 3
const BASE_PACKAGE_TARGET_MB: int = 150
const SIZE_GREEN_MAX_MB: int = 100
const SIZE_AMBER_MAX_MB: int = 125
const SIZE_HARD_FAIL_MB: int = 150
const ROUTE_SUBCHUNKS_PER_ZONE: int = 4
const ROUTE_TOTAL_SUBCHUNKS: int = 16
const BAKED_ROUTE_CACHE_DIR: String = "res://assets/routes_baked"
const MAP_FORMAT_LEGACY_LOOP: int = 1
const MAP_FORMAT_SECTOR_GRAPH: int = 2
const SECTOR_MAX_LOADED_WINDOW: int = 3
const ORIGIN_REBASE_THRESHOLD_M: float = 8000.0
const FIELD_INTERACT_MAX_SPEED_KMH: float = 2.5
const FIELD_BOT_TRIGGER_SPEED_KMH: float = 35.0
# --- v0.3.0+ Dynamic Traffic AI & Economy Pooling / Spatial Streaming Budgets (v0.2.9 Lock) ---
const TRAFFIC_MAX_POOLED_VEHICLES: int = 18
const TRAFFIC_MAX_POOLED_MOTORBIKES: int = 28
const TRAFFIC_SPAWN_RADIUS_M: float = 240.0
const TRAFFIC_DESPAWN_RADIUS_M: float = 300.0
const TRAFFIC_MAX_DRAW_CALLS: int = 24
const TRAFFIC_AI_TICK_HZ: float = 20.0
const PASSENGER_MAX_POOLED_ACTORS: int = 24
const DLC_MAX_PACK_BYTES: int = 1932735283
const DLC_STREAM_CHUNK_BYTES: int = 65536
const DLC_HASH_CHUNK_BYTES: int = 1048576
const DLC_FREE_SPACE_MULT: float = 1.25
const RETARDER_MAX_LEVEL: int = 3
const AIR_PRESSURE_MAX_BAR: float = 10.0
const AIR_PRESSURE_LOW_BAR: float = 4.5
const AIR_PRESSURE_SPRING_LOCK_BAR: float = 3.5
const BRAKE_TEMP_AMBIENT_C: float = 45.0
const BRAKE_TEMP_FADE_START_C: float = 320.0
const BRAKE_TEMP_MAX_C: float = 650.0
const KNEEL_OFFSET_M: float = 0.06
const PASSENGER_AVG_MASS_KG: float = 65.0
const DIESEL_DENSITY_KG_PER_L: float = 0.84

# --- v0.1.21 Engine Cold-Start, Cruise Control, Damage, Smart Rescue & Service Constants ---
const ENGINE_CRANK_DURATION_SEC: float = 1.0
const CRUISE_MIN_SPEED_KMH: float = 25.0
const CRUISE_MAX_SPEED_KMH: float = 100.0
const CRUISE_DISENGAGE_SPEED_KMH: float = 20.0
const CRUISE_STEP_KMH: float = 5.0
const DAMAGE_POWER_LOSS_THRESHOLD: float = 0.40
const DAMAGE_MAX_POWER_PENALTY: float = 0.30
const STUCK_OFFROAD_DIST_M: float = 16.0
const STUCK_THROTTLE_HOLD_SEC: float = 4.0
const STUCK_MAX_SPEED_KMH: float = 1.5
const EMERGENCY_REFUEL_FEE_VND: int = 180000
const EMERGENCY_REPAIR_FEE_VND: int = 350000
const GARAGE_FUEL_PRICE_PER_L_VND: int = 21000
const GARAGE_REPAIR_MAX_VND: int = 1200000

# --- v0.1.22 Dynamic Day/Night Cycle, Units & Granular Graphics Constants ---
const DYNAMIC_CYCLE_GAME_HOURS_PER_REAL_SEC: float = 1.0 / 60.0
const KMH_TO_MPH: float = 0.621371
const KM_TO_MILES: float = 0.621371
const DRAW_DIST_NEAR_M: float = 260.0
const DRAW_DIST_MEDIUM_M: float = 420.0
const DRAW_DIST_FAR_M: float = 620.0

# --- v0.1.23 Onboarding, QCVN Speed Limits, Overspeed, Warnings & Photo Mode Constants ---
const ZONE_SPEED_LIMITS_KMH: Dictionary = {
	"yard": 30.0,
	"bumps": 50.0,
	"mountain": 50.0,
	"highway": 80.0,
	"bxmd_moi": 30.0,
	"xa_lo_ha_noi": 60.0,
	"ga_suoi_tien": 60.0,
	"binh_an_km1": 80.0,
	"kcn_binh_an": 80.0,
	"gara_binh_an": 30.0,
	"binh_an_fuel": 30.0,
	"tram_xang_hiep_phu": 60.0,
	"tan_van": 60.0,
	"nga_ba_tan_van": 60.0,
	"tram_xang_nam_dong": 60.0,
	"icd_tan_van": 60.0,
	"cau_vuot_tan_van": 60.0,
	"cau_dong_nai": 60.0,
	"cau_dong_nai_west": 60.0,
	"cau_song_dong_nai": 60.0,
	"cau_dong_nai_uturn_w": 30.0,
	"cau_dong_nai_uturn_e": 30.0,
	"bien_hoa_eastbank": 60.0,
	"dong_nai_east": 50.0,
	"cau_vuot_vung_tau": 60.0,
	"vong_xoay_vung_tau": 40.0,
	"tram_xang_bien_hoa": 30.0,
	"kcn_bien_hoa": 60.0,
	"tram_dung_bien_hoa": 20.0,
}
const OVERSPEED_GRACE_KMH: float = 5.0
const OVERSPEED_INFRACTION_HOLD_SEC: float = 3.0
const OVERSPEED_INFRACTION_COOLDOWN_SEC: float = 12.0
const LOW_FUEL_WARN_RATIO: float = 0.15
const HEAVY_DAMAGE_WARN_RATIO: float = 0.40
const ONBOARDING_HINT_IDS: PackedStringArray = [
	"engine_start",
	"release_park_shift_d",
	"cockpit_3d_switches",
	"recenter_tap",
	"mountain_retarder",
]

# --- 1P Custom Seat View & Dual Mirror Safe Adjustment Limits (v0.1.19) ---
const SEAT_OFFSET_X_MAX_M: float = 0.10
const SEAT_OFFSET_Y_MAX_M: float = 0.12
const SEAT_OFFSET_Z_MAX_M: float = 0.18
const SEAT_PITCH_OFFSET_MAX_DEG: float = 10.0
const SEAT_FOV_MIN_DEG: float = 46.0
const SEAT_FOV_MAX_DEG: float = 66.0
const SEAT_FOV_DEFAULT_DEG: float = 52.0
const MIRROR_YAW_OFFSET_MAX_DEG: float = 12.0
const MIRROR_PITCH_OFFSET_MAX_DEG: float = 10.0

# --- Primary Flagship Bus Asset Defaults (v0.1.12) ---
const DEFAULT_PRIMARY_BUS_ID: String = "vn_bluesky_45"
const DEFAULT_PRIMARY_BUS_GLB: String = "res://assets/models/buses/vn_bluesky_45.glb"
const DEFAULT_LIVERY_PATH: String = "res://assets/textures/liveries/vn_bluesky_45_default.png"
const TEMPLATE_LIVERY_PATH: String = "res://assets/textures/liveries/vn_bluesky_45_template.png"

# --- Steering, Camera, Weather, Drivetrain, Luggage & Time Enums ---
enum LuggageDoorMode {
	CLOSED = 0,
	RIGHT_ONLY = 1,
	LEFT_ONLY = 2,
	ALL_OPEN = 3,
}
enum SteeringMode {
	WHEEL = 0,
	BUTTONS = 1,
	TILT_GYRO = 2,
}

enum CameraMode {
	COCKPIT_1P = 0,
	CHASE_3P = 1,
	WHEEL_FRONT = 2,
	CINEMATIC = 3,
}

enum WeatherType {
	DRY_SUNNY = 0,
	OVERCAST_HUMID = 1,
	MONSOON_RAIN = 2,
	HIGHLAND_FOG = 3,
}

enum GearboxMode {
	AUTO = 0,
	MANUAL = 1,
}

enum AutoGear {
	PARK = 0,
	REVERSE = 1,
	NEUTRAL = 2,
	DRIVE = 3,
}

enum TimePreset {
	DAY = 0,
	SUNSET = 1,
	NIGHT = 2,
}

enum EngineState {
	OFF = 0,
	CRANKING = 1,
	RUNNING = 2,
}

enum CabinLightMode {
	OFF = 0,
	DRIVER_DOME = 1,
	FULL_CABIN = 2,
}

enum DlcPackStatus {
	NOT_INSTALLED = 0,
	DOWNLOADING = 1,
	VERIFYING = 2,
	MOUNTED = 3,
	UPDATE_AVAILABLE = 4,
	ERROR = 5,
}

# --- User Storage Paths ---
const SAVE_FILE_PATH: String = "user://bsvn_profile_save.json"
const LIVERY_USER_DIR: String = "user://liveries"
const SCREENSHOTS_USER_DIR: String = "user://screenshots"
const DLC_USER_DIR: String = "user://dlc"
const DLC_TMP_DIR: String = "user://dlc_tmp"
const DLC_MANIFEST_RES_PATH: String = "res://dlc_manifest.json"
const DLC_MANIFEST_CACHE_PATH: String = "user://dlc/manifest_cache.json"
const DLC_REMOTE_MANIFEST_URL: String = "https://raw.githubusercontent.com/Nguyen-Thong-Dev/BusSimulatorVietNam/main/dlc_manifest.json"


static func allow_dev_desktop_input() -> bool:
	return OS.is_debug_build() and not OS.has_feature("mobile")
