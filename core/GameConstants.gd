extends Node

# Frozen Studio & Gameplay Constants (Autoload: GameConstants)
# Single Source of Truth: docs/studio/TECH_CONTRACTS.md

const LAYER_ROAD_TERRAIN: int = 1 << 0
const LAYER_STATIC_PROPS: int = 1 << 1
const LAYER_PLAYER_BUS: int = 1 << 2
const LAYER_TRAFFIC_VEHICLE: int = 1 << 3
const LAYER_MOTORBIKE_AI: int = 1 << 4
const LAYER_PEDESTRIAN: int = 1 << 5
const LAYER_INTERACT_TRIGGER: int = 1 << 6
const LAYER_TOLL_AND_GATE: int = 1 << 7
const LAYER_CAMERA_OCCLUDER: int = 1 << 8

const MASK_BUS_COLLISION: int = LAYER_ROAD_TERRAIN | LAYER_STATIC_PROPS | LAYER_TRAFFIC_VEHICLE | LAYER_MOTORBIKE_AI | LAYER_TOLL_AND_GATE
const MASK_CAMERA_SPRING: int = LAYER_ROAD_TERRAIN | LAYER_STATIC_PROPS

# Budgets & Target Engine
const TARGET_ENGINE_VERSION: String = "4.7.2"
const MAX_DRAW_CALLS_MOBILE: int = 350
const BASE_PACKAGE_TARGET_MB: int = 150
const DLC_MAX_PACK_BYTES: int = 1932735283
const DLC_STREAM_CHUNK_BYTES: int = 65536
const DLC_HASH_CHUNK_BYTES: int = 1048576

# Steering & Camera Modes
enum SteeringMode {
	WHEEL = 0,
	BUTTONS = 1,
	TILT_GYRO = 2,
}

enum CameraMode {
	COCKPIT_1P = 0,
	CHASE_3P = 1,
	CHASE_FAR = 2,
	ORBIT_CINEMATIC = 3,
	REVERSE_CAM = 4,
}

enum WeatherType {
	DRY_SUNNY = 0,
	OVERCAST_HUMID = 1,
	MONSOON_RAIN = 2,
	HIGHLAND_FOG = 3,
}

const SAVE_FILE_PATH: String = "user://bsvn_profile_save.json"
const LIVERY_USER_DIR: String = "user://liveries"
const DLC_USER_DIR: String = "user://dlc"
