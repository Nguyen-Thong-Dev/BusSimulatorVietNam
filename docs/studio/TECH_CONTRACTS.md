# Technical Contracts — Bus Simulator Viet Nam

> **Version:** `v0.0.0` (Pre-Kickoff Studio Bootstrap)
> **Rule:** Freeze and update this file BEFORE dispatching any parallel engineering Wave that touches signals, physics layers, bus/livery/route schemas, DLC, or Store services.

---

## 1. Frozen Autoloads (`project.godot`)
1. `EventBus` -> `res://core/EventBus.gd`
2. `GameConstants` -> `res://core/GameConstants.gd`
3. `DataCatalog` -> `res://core/DataCatalog.gd`
4. `ProfileState` -> `res://core/ProfileState.gd`
5. `DLCManager` -> `res://core/DLCManager.gd`

*(Future Stage A/B autoloads such as `AudioManager` and `StoreService` must be frozen here before registering in `project.godot`.)*

---

## 2. Frozen 3D Physics Layers & Masks (`core/GameConstants.gd`)
| Bit | Constant | Name | Purpose |
| :---: | :--- | :--- | :--- |
| `1 << 0` | `LAYER_ROAD_TERRAIN` | `ROAD_TERRAIN` | Highway mesh, bridges, terminal tarmac, terrain |
| `1 << 1` | `LAYER_STATIC_PROPS` | `STATIC_PROPS` | Buildings, guardrails, signs, trees, toll booths |
| `1 << 2` | `LAYER_PLAYER_BUS` | `PLAYER_BUS` | Player sleeper bus chassis & wheels |
| `1 << 3` | `LAYER_TRAFFIC_VEHICLE` | `TRAFFIC_VEHICLE` | AI cars, trucks, rival buses |
| `1 << 4` | `LAYER_MOTORBIKE_AI` | `MOTORBIKE_AI` | AI Vietnamese motorbikes (`xe may`) |
| `1 << 5` | `LAYER_PEDESTRIAN` | `PEDESTRIAN` | Terminal passengers & sidewalk pedestrians |
| `1 << 6` | `LAYER_INTERACT_TRIGGER` | `INTERACT_TRIGGER` | Terminal bay, fuel pump, rest-stop trigger zones |
| `1 << 7` | `LAYER_TOLL_AND_GATE` | `TOLL_AND_GATE` | BOT toll barrier gates & detection zones |
| `1 << 8` | `LAYER_CAMERA_OCCLUDER` | `CAMERA_OCCLUDER` | Overpasses/tunnels blocking chase camera |

---

## 3. Frozen Enums & Budgets (`core/GameConstants.gd`)
- `TARGET_ENGINE_VERSION = "4.7.2"`
- `MAX_DRAW_CALLS_MOBILE = 350` (target `160-280`)
- `BASE_PACKAGE_TARGET_MB = 150` (both iOS `.ipa` and Android `.apk` / `.aab`)
- `DLC_MAX_PACK_BYTES = 1932735283` (`1.8 GiB`, Asset-Only `.pck`)
- `SteeringMode`: `WHEEL = 0`, `BUTTONS = 1`, `TILT_GYRO = 2`
- `CameraMode`: `COCKPIT_1P = 0`, `CHASE_3P = 1`, `CHASE_FAR = 2`, `ORBIT_CINEMATIC = 3`, `REVERSE_CAM = 4`
- `WeatherType`: `DRY_SUNNY = 0`, `OVERCAST_HUMID = 1`, `MONSOON_RAIN = 2`, `HIGHLAND_FOG = 3`

---

## 4. Frozen Bus GLB Node & Custom Livery Contract
Every playable sleeper bus GLB (`assets/models/buses/<bus_id>.glb`) MUST expose:
- **Animated sub-nodes:** `Wheel_FL`, `Wheel_FR`, `Wheel_RL`, `Wheel_RR`, `SteeringWheel`, `Wiper_L`, `Wiper_R`, `Door_Front`, `Door_Mid`, `Mirror_L`, `Mirror_R`, `Needle_Speed`, `Needle_RPM`, `GearLever`.
- **Custom Livery Material Slot:** Outer painted body panels bound to material named `livery_body` mapped cleanly to a `2048x2048` template PNG (`assets/textures/liveries/<bus_id>_template.png`).
- **Safe User Livery Import (`user://liveries/*.png`):** Runtime loader validates PNG magic header, enforces max resolution `2048x2048` (downscales larger images safely before GPU upload to prevent iOS JetSam OOM), and frees previous `ImageTexture` cleanly.

---

## 5. Frozen `EventBus` Signals (`core/EventBus.gd`)
- Driving: `bus_speed_changed`, `bus_fuel_changed`, `bus_damage_changed`, `bus_lights_changed`, `bus_doors_changed`, `bus_horn_triggered`, `bus_camera_mode_changed`
- Route/Economy: `route_started`, `terminal_arrived`, `passengers_boarded`, `toll_paid`, `traffic_violation`, `route_completed`
- World/UI/DLC/Store: `weather_changed`, `time_of_day_changed`, `request_pause_toggle`, `request_return_to_garage`, `dlc_pack_status_changed`, `store_entitlement_updated`

---

## 6. Pause, Input & Store Safety Invariants
- Driving world container uses `PROCESS_MODE_PAUSABLE`; pause/settings/garage modals use `PROCESS_MODE_ALWAYS`.
- Suppress `InputEvent.DEVICE_ID_EMULATION` in mouse button handlers (prevents iOS double-taps) while preserving multi-touch simultaneous steering + pedal inputs on iOS & Android.
- `StoreService` (Stage B) isolates StoreKit 2 (iOS) & Google Play Billing (Android) behind a clean offline-safe mock interface during Stage A SideStore/APK testing.
