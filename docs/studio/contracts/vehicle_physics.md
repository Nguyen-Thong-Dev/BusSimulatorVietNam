# Contract 2 — Official Coach Asset (`vn_bluesky_45`), PBR Materials & Heavy-Coach Physics

> **Active Version:** `0.1.27` | **Owners:** `eng-vehicle-physics`, `art-blender-lead`

---

## 1. Official Primary Coach Asset (`vn_bluesky_45` — BlueSky 45 Touring)
- **Production Paths (Staging Excluded From Mobile Exports):**
  - GLB: `res://assets/models/buses/vn_bluesky_45.glb` (`<= 62,000` tris (`60,848` scene / `53,000` unique with `v0.1.27` Crossed-X full-reach wipers & `v0.1.20` Cockpit Realism), `19` materials `CULL_BACK`, `17` embedded square PoT images / `18` textures VRAM-compressed `compress/mode=2`, `100%` TANGENT, `0` COLOR_*, Godot Y-up, forward `-Z`, tires flush `Y = 0.0`, verified `27/27` by `tools/pipeline/verify_bus_asset.py`).
  - 2K BUSSID Livery: `res://assets/textures/liveries/vn_bluesky_45_default.png` & `vn_bluesky_45_template.png` (`2048x2048` square).
  - Contact Shadow AO: `res://assets/textures/vehicles/bus_contact_ao.png` (`512x512` square RGBA8).
- **Locked Envelope & Pivots (Godot local space):**
  - Dimensions: `12.18m` L (`Z: -6.04..+6.14`), `2.50m` W (`X: -1.25..+1.25`), `3.56m` H (`Y: 0.0..3.56`), wheelbase `6.20m`.
  - Wheels (`R = 0.51m`): `Wheel_FL (-1.06, 0.51, -3.35)`, `Wheel_FR (1.06, 0.51, -3.35)`, `Wheel_RL (-1.00, 0.51, 2.85)` (dual), `Wheel_RR (1.00, 0.51, 2.85)` (dual).
  - 1P Eye Anchor: `Anchor_CockpitEye (-0.64, 2.14, -4.18)` with GLB meta `fov_deg=52.0`, `pitch_deg=-14.0`, `yaw_deg=-2.0`.
  - Front Pantograph Door: `Door_Front (1.21, 1.50, -4.64)` + `Door_Front_Arm (1.06, 0.72, -4.74)` (`open_angle_deg = -118.0`).
  - 6 Upward-Lift Luggage Doors: `LuggageDoor_L1..L3` (`-62 deg` around `+Z`) & `LuggageDoor_R1..R3` (`+62 deg` around `+Z`, `0.08s` bay stagger).
  - Animated Cockpit/Exterior Nodes: `SteeringWheel` (`47 deg` tilt, `+-540 deg`), `Needle_Speed` / `Needle_RPM` (`43 deg` tilt, `0..140 km/h`, `0..3000 RPM`, `270 deg` arc), `Dash_LCD_Surface` (`224x240` `DashLCDViewport`, `PER_PIXEL` `emission 1.32`), `GearLever`, `ParkingBrakeLever`, `Pedal_Gas`, `Pedal_Brake`, `Stalk_Left`, `Stalk_Right`, `8` `Btn_*` switches (zero-node 3D Ray-OBB click), `Wiper_L/R`, `11` `Light_*` (emissive lens surface scanning), `MirrorSurface_L/R`.
  - 10 Standardized Sockets: `Socket_Emblem_Front/Rear`, `Socket_CabinInterior`, `Socket_Grille`, `Socket_SunVisor`, `Socket_LedBoard`, `Socket_PlateFront/Rear`, `Socket_Mirrors`, `Socket_RoofAC`.
- **Mandatory Cabin `MultiMeshInstance3D` Batching:** At boot, `BusController` caches all `45` passenger seat anchors (`get_passenger_seat_anchors()`) and converts `40` seats + `14` curtains under `Socket_CabinInterior` into `3` `MultiMeshInstance3D` nodes (`134 -> 5` DC, `cast_shadow = OFF`, `layers = VISUAL_LAYER_WORLD`).

---

## 2. Neutral PBR Materials, Livery Safety, `BusReflectionProbe` & `ContactShadowAO`
- **Custom Livery Contract (`apply_custom_livery(path)`):** Replaces ONLY `albedo_texture` on `livery_body` while preserving `ao_texture`, `normal_texture`, `cull_mode = CULL_BACK`, `metallic = 0.18`, `roughness = 0.22`, `metallic_specular = 0.50`, `clearcoat = 1.0`, `clearcoat_roughness = 0.06`. Enforces pre-decode path traversal, `<= 16 MB`, PNG magic + IHDR `1..2048` validation for `user://liveries/`, and `.pck`-safe `ResourceLoader.load` for `res://`.
- **Neutral Glazing & Cabin Charcoal (`v0.1.14` Anti-Blue-Veil Calibration):**
  - `mat_glass_windshield`: `TRANSPARENCY_ALPHA`, `Color(0.08, 0.09, 0.10, 0.14)`, `roughness 0.04`, `clearcoat 0.80`.
  - `mat_glass_tinted`: `TRANSPARENCY_ALPHA`, `Color(0.06, 0.08, 0.09, 0.32)`, `roughness 0.04`, `clearcoat 0.80`.
  - `mat_dash_vinyl`: neutral `Color(0.25, 0.25, 0.255)` (`|B-R| <= 0.015`), `roughness 0.74`, `metallic_specular 0.26`, `normal_scale 0.42`.
  - `mat_trim_black`: neutral `Color(0.22, 0.22, 0.225)`, `roughness 0.72`, `metallic_specular 0.28`, procedural seamless `NoiseTexture2D` normal (`0.38`).
  - `mat_dash_trim`: neutral `Color(0.39, 0.39, 0.395)`, `metallic 0.12`, `roughness 0.44` (legacy fallback; replaced on `vn_bluesky_45` cockpit by `mat_cpv2_*` in `v0.1.20`).
  - **Cockpit v2 Realism Pass-Through (`v0.1.20`, `mat_cpv2_*`):** `BusMaterialCalibrator` explicitly preserves all `mat_cpv2_*` materials (`mat_cpv2_cockpit`, `mat_cpv2_pad`, `mat_cpv2_grain`, `mat_cpv2_glass`) untouched (zero override of albedo/normal/AO/ORM textures, roughness, metallic, or `uv1_scale`; only sanitizing if a vertex-attribute mismatch exists) while retaining `VISUAL_LAYER_COCKPIT` and selective `SteeringWheel` `cast_shadow = ON`.
  - `SteeringWheel` casts real shadows (`cast_shadow = ON`); all other interior meshes `cast_shadow = OFF`.
  - Vertex-format sanitizer guarantees `count_material_attribute_mismatches() == 0`.
- **Child `BusReflectionProbe` & `ContactShadowAO`:**
  - `BusReflectionProbe` child of `VehiclePhysics`: `size = (16, 9.2, 22)`, `position = (0, 1.85, 0)`, `origin_offset = (0, 4.5, 0)` (unclamped `Y=6.35m`), permanently locked to `UPDATE_ONCE` (`BUG-V017-001`), `enable_shadows = false`, `ambient_mode = AMBIENT_DISABLED`, `cull_mask = VISUAL_LAYER_WORLD`.
  - `ContactShadowAO` at `Y = +0.03m` (`3.05 x 12.75m`, `SHADING_MODE_UNSHADED`, `TRANSPARENCY_ALPHA`, `DEPTH_DRAW_DISABLED`, `cast_shadow = OFF`).

---

## 3. Heavy-Coach Sim-Realism Physics Contract (`data/buses.json`, `v0.1.15`)
- **Engine & Drivetrain (`vn_bluesky_45`):** `BS-D950 9.5L I6 Turbo` (`375 HP / 276 kW @ 1,900 RPM`, `1,800 Nm @ 1,000-1,400 RPM`, 9-point torque curve, idle `620`, redline `2,250`, turbo max `2.1 bar`, spool `1.45 bar/s`, off-boost floor `0.52`, fuel-rack slew `2.4 / 4.2 /s`), `RWD` `BS-6MT` 6-speed `[6.39, 3.97, 2.40, 1.48, 1.00, 0.73]`, final drive `3.909`, `SHIFT_DURATION_SEC = 0.55s`, `driveline_inertia_kg_m2 = 1.35`, grade-adaptive `low_gear_torque_limits = [0.60, 0.84, 0.96, 1.00, 1.00, 1.00]`, top speed `110 km/h`.
  - Launch targets: Full (`17.2t`) `0-60 km/h` in `13.0 - 16.5 s` (`1.3 - 1.9 m/s^2`); Empty (`13.1t`) `9.8 - 12.5 s`; climbs `10%` mountain pass at full load cleanly without stalling.
- **Dynamic Mass & CoG:** Curb `12,800 kg` (38% F / 62% R) to GVW `17,200 kg` (`passengers * 65 kg` + `luggage_kg` + `fuel_L * 0.84`), updating mass/CoG/inertia live.
- **Polytropic ECAS 6-Bellows Air Suspension & Ground Clearance (`v0.1.19`, `1.00 - 1.25 Hz`):** `ride_height_lift_m = 0.06m` (`+6cm` static lift with flush tire contact via visual wheel drop), `ChassisCollider` bottom clearance `Y = 0.44m`, `max_travel_m = 0.32m`, `front_air_height_m = 0.32m`, `rear_air_height_m = 0.30m`, `polytropic_gamma = 1.48`, `air_atm_ratio = 0.16`, expressive speed-bump damping (`bump 0.44`, `rebound 0.30`, blow-off knee `0.62 m/s @ 0.62x` for buoyant 1.5-2 cycle coach float over bumps), `front_arb = 108k > rear_arb = 88k`, auto-leveling + Kneeling `-0.06m`.
- **Speed-Sensitive Ackermann Steering, Tires & `ESC` (`v0.1.19`):** Inner lock `45.0 deg` (`<= 15 km/h`) -> `~29 deg` @ `40 km/h` -> `~20 deg` @ `60 km/h` -> `~14 deg` @ `80 km/h` -> `~10.2 deg` @ `100 km/h` (`speed_assist_min_scale = 0.225`), responsive rack `1.50 -> 1.15 /s`, crisp center shaping `0.72*|s| + 0.28*s^2`, `cornering_stiffness` `132k F / 235k R`, wet/dry Pacejka friction (`dry_peak_mu = 0.85`, `wet_peak_mu = 0.42`), `ABS` + `TCS` + `Hill-Assist` + Ackermann bicycle-model `ESC` (`> 18 km/h`).
- **Bi-LED Night Headlights (`v0.1.19`, `0` Shadow / `0` Extra DC):** Low beam (Cos): `energy = 10.0`, `range = 85.0m`, `angle = 42.0 deg`, `pitch = -4.5 deg`, `attenuation = 0.85`, warm-white `Color(1.0, 0.97, 0.91)`; High beam (Pha): `energy = 22.0`, `range = 185.0m`, `angle = 50.0 deg`, `pitch = -1.6 deg`, `attenuation = 0.68`, bright warm-white `Color(1.0, 0.985, 0.95)`, `Light_Head_L/R` lens emission `7.5`.
- **Pneumatic Air Brakes & Retarder:** `10.0 bar` reservoir, `~0.15s` valve slew (`6.5 / 7.5 /s`), progressive `pow(eff_brake, 1.35)` pedal curve, thermal fade `> 320 C`, `< 3.5 bar` spring-brake emergency lock, 3-level zero-heat rear Retarder (`0..2,800 Nm`).
- **Multi-Zone Road Micro-Profile (`0` Extra DC):** Deterministic world-space micro-waves & `38m` expansion joints (`6.20m` wheelbase delay, `0.000m` at rest) synced via `set_road_zone_id(zone_id)`.

---

## 4. Frozen Public APIs (Preserved on Thin Facades in `v0.1.17`)
- **`VehiclePhysics` (`gameplay/VehiclePhysics.gd`):** `configure_from_bus_data(bus_data)`, `set_control_inputs(throttle, brake, steer)`, `set_dynamic_load(passengers, luggage_kg, fuel_ratio)`, `set_driver_assists(abs_on, tcs_on, hill_assist_on, esc_on = true)`, `set_kneeling(enabled)`, `set_gearbox_mode(mode)`, `set_auto_gear(gear)`, `shift_manual_gear(delta)`, `set_retarder_level(level)`, `set_parking_brake(enabled)`, `set_wetness(wetness)`, `set_road_zone_id(zone_id)`, `consume_air(bar_amount)`, `get_telemetry_snapshot()`, `get_wheel_states()`, `get_specs_summary()`, `teleport_pose(xf)`, `rescue_upright(safe_xf)`.
- **`BusController` (`gameplay/BusController.gd`):** `initialize_bus(bus_id)`, `get_physics()`, `get_camera_rig()`, `get_cockpit_animator()`, `get_reflection_probe()`, `apply_custom_livery(livery_path)`, `get_passenger_seat_anchors()`, `get_cabin_multimesh_stats()`, `get_socket_node(name)`, `get_all_socket_names()`, `toggle_front_door()`, `cycle_luggage_doors()`, `set_luggage_doors_mode(mode)`, `toggle_single_luggage_door(idx)`, `toggle_kneeling()`, `set_dynamic_load(...)`, `set_road_zone_id(zone_id)`, `try_interact_cockpit_screen_pos(pos, cam)`, `try_interact_exterior_screen_pos(pos, cam)`, `count_material_attribute_mismatches()`, `get_specs_summary()`.
- **`CameraRig` (`gameplay/CameraRig.gd` Thin Facade -> `gameplay/camera/{CameraCockpit1P,CameraExteriorModes,CameraMirrorRig,CameraReverseRig}.gd`):** `set_camera_mode(mode)`, `cycle_camera_mode()`, `get_camera_mode()`, `get_camera_mode_id()`, `get_active_camera()`, `get_cockpit_eye_local()`, `get_effective_cockpit_eye_local()`, `get_cockpit_fov()`, `set_quick_look(dir)`, `apply_look_drag(delta_px)`, `apply_orbit_zoom(delta_dist)`, `recenter_look()`, `is_look_off_center()`, `recenter_chase_orbit()`, `is_chase_orbit_off_center()`, `apply_profile_camera_settings()`, `set_mirror_adjust_preview(side_mode)`, `set_mirrors_enabled(enabled)`, `set_right_pip_enabled(enabled)`, `set_mirror_environment(env)`, `get_mirror_viewport_size()`, `get_right_mirror_texture()`, `is_right_mirror_rendering()`, `set_reverse_cam_active(enabled)`, `get_reverse_cam_texture()`, `is_reverse_cam_rendering()`, `trigger_collision_shake(intensity)`.
  - 4-mode cycle (`COCKPIT_1P`, low-center 360-deg + elliptical anti-clip zoom `CHASE_3P`, front-left `WHEEL_FRONT`, auto-cycling far-to-near multi-shot `CINEMATIC`); 1P custom seat offsets (`X/Y/Z/Pitch/FOV`) + air-seat (`~1.42 Hz`, lively speedbump pitch/heave), 1-tap recenter in 1P & 3P, dual 30Hz mirrors with custom L/R yaw/pitch offsets (`±12/±10 deg`) & calibrated seat-pitch-compensated live preview glances (`right: -46/+14 deg`, `left: +12/+15.5 deg`, `0.00%` HUD/panel overlap on `1280x720` & `1560x720`).

---

## 5. Frozen `v0.1.21` Cold-Start Engine, Cruise Control, Damage, Cabin Lights & Reverse Cam Contract
- **Cold-Start Ignition (`VehiclePhysics` + `VehicleDrivetrain` + `BusController`):**
  - Default on drive entry: `EngineState.OFF` (`engine_rpm = 0`, zero drive torque, air compressor inactive, fuel burn `0`, battery still powers lights/turn signals/horn/doors).
  - APIs: `start_engine()`, `stop_engine()`, `toggle_engine()`, `set_engine_running(running: bool)` (instant toggle for deterministic tests), `is_engine_running() -> bool`, `get_engine_state() -> int`.
  - Cranking lasts `ENGINE_CRANK_DURATION_SEC = 1.0s` (`EngineState.CRANKING`) -> transitions to `EngineState.RUNNING` (620 RPM idle). Refuses crank when `fuel_liters <= 0.05` or `integrity_ratio <= 0.01`; auto-stalls if fuel reaches `0` or integrity reaches `0`.
- **Cruise Control (`gameplay/vehicle/CruiseAndDamage.gd` -> `VehiclePhysics` / `BusController`):**
  - APIs: `toggle_cruise_control()`, `set_cruise_control(enabled: bool)`, `adjust_cruise_speed(delta_kmh: float)`, `is_cruise_active() -> bool`, `get_cruise_target_kmh() -> float`.
  - Engages at `>= 25 km/h` in forward gear (`D` / `M1..M6`) with engine running; holds target (`25..100 km/h`, `+-5 km/h` steps) smoothly; auto-disengages on service brake `> 0.05`, retarder `> 0`, parking brake, gear not forward, speed `< 20 km/h`, or engine off.
- **Collision Feedback, Power Loss & Rescue (`VehiclePhysics` + `BusController`):**
  - Emits `bus_collision_impact(intensity, integrity_ratio, pos)` on significant impacts -> triggers `AudioManager` collision SFX + `CameraRig.trigger_collision_shake(intensity)` (+ mobile handheld vibration).
  - Integrity `< 0.40` scales engine output down linearly to `0.70x` at `0.01`; `0.0` stalls engine. APIs: `get_integrity_ratio()`, `set_integrity_ratio(ratio)`, `apply_emergency_service(fuel_ratio, integrity_ratio)`.
  - `VehicleDrivetrain.reset_on_rescue()` resets `current_gear = 1` (and `manual_gear = 1` if > 1) closing `SCEN-v0.1.17-P2-01`.
- **3-Step Interior Cabin Lights & Flash High Beam (`BusMaterialCalibrator` + `BusController`):**
  - `CabinLightMode`: `OFF (0) -> DRIVER_DOME (1) -> FULL_CABIN (2)` using shadowless `OmniLight3D` (`+0` shadow DC, warm anti-glare driver dome solving `BUG-V0113-P2-01` + passenger aisle LED). APIs: `cycle_cabin_lights()`, `set_cabin_light_mode(mode)`, `get_cabin_light_mode()`.
  - Hold-to-flash High Beam: `set_flash_high_beam(active: bool)` momentarily engages high-beam spots & lens emission without altering persistent headlight toggle.
- **Auto-Cancel Turn Signal:** Cancels active `turn_dir` (`-1` or `+1`) when `ProfileState.auto_cancel_blinker` is true after steering reaches `>= 0.35` in the turn direction and unwinds back within `< 0.10` of center.
- **Auto Reverse Camera PiP (`CameraReverseRig.gd`):** Wide-angle rear `SubViewport` (`320x180`, `MSAA_DISABLED`, `positional_shadow_atlas_size = 0`, `UPDATE_DISABLED` whenever not in gear `R`, `UPDATE_ONCE` at 20-30Hz ONLY while in gear `R` -> `0` DC cost in forward drive).

---

## 6. Frozen `v0.1.27` Crossed-X Full-Reach Windshield Wipers, 3D Steering Hub Horn, Upgraded Cabin LED Lighting & No-Haptic Collision Contract
- **Crossed-X Opposing Full-Reach Wipers (`Wiper_L` / `Wiper_R` in `vn_bluesky_45.glb`, `mod03_exterior_details.py` & `CockpitAnimator.gd`):**
  - Pivots remain solidly grounded into the lower windshield cowl at `WIPER_PIVOT_L = (-0.920, 5.798, 1.360)` and `WIPER_PIVOT_R = (+0.920, 5.798, 1.360)` (Blender; `(-/+0.920, 1.360, -5.798)` Godot).
  - Each arm + blade extends to **`~1.26 - 1.30m`** total radius from pivot (`~1.05m` curved blade, `+38%` longer than legacy `0.92m`).
  - **OFF (Crossed-X Rest Posture):** Both wipers cross diagonally past centerline `X = 0` (`Wiper_L` tip near `X ~ +0.34, Z ~ 1.62`; `Wiper_R` tip near `X ~ -0.34, Z ~ 1.62`, ~`11.5 deg` low crossed X across lower windshield) with staggered windshield-normal clearance (`Wiper_L` inner layer vs `Wiper_R` outer layer separated by `>= 15mm` along glass normal so `0` wiper-to-wiper intersection and `>= +2mm` glass clearance across the entire sweep).
  - **Active Sweep (`CockpitAnimator.gd`):** Sweeps `0 .. 73 deg` around `_wiper_axis` (`Wiper_L +rad`, `Wiper_R -rad`), reaching `Z_tip ~ 2.64m` (**~85% of the `1.53m` windshield height**, well above 1P driver sightline `Z = 2.14m`, strictly inside A-pillars & top brow with zero clipping). Preserves all `127/127` GLB nodes, `19` materials, `17` square PoT textures, `<= 62,000` tris, `100%` TANGENT, `0` COLOR_0 (`verify_bus_asset.py` `27/27 PASS`).
- **3D Cockpit `SteeringWheel` Center-Hub Horn (`CockpitRayInteract.gd` + `BusController.gd`):**
  - Exposes `try_hit_cockpit_horn(screen_pos: Vector2, cam: Camera3D) -> bool` using analytical local sphere/AABB around `SteeringWheel` pivot (`radius = 0.088m`) strictly inside the airbag/emblem center pad so 1P touches honk continuously without blocking outer dash switches or 1P look drags.
- **No-Haptic Collision Shake (`CameraRig.gd`):** `trigger_collision_shake(intensity)` triggers 1P/3P visual camera shake ONLY (`0` `Input.vibrate_handheld` calls).
- **Upgraded 3-Step Cabin & Ceiling LED Lighting (`BusMaterialCalibrator.gd`):** `CabinLight_Driver` (`energy 1.55`, `range 4.4m`), `CabinLight_Passenger` (`energy 2.20`, `range 9.5m`), and dedicated per-surface override on `Cabin_Ceiling_LED` (surf `1`) + `Cabin_Overhead_Racks` (surf `2`) toggling passenger ceiling LED emissive (`0.0` on `OFF`/`L1`, `2.6` on `L2`, `0` shadow DC, `0` leaks).
