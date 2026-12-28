extends Node

# Global Decoupled Event Bus (Autoload: EventBus)
# Frozen contract registry lives in docs/studio/TECH_CONTRACTS.md (Section 6).

# --- Bus & Driving Telemetry ---
signal bus_speed_changed(speed_kmh: float, rpm: float, gear_label: String)
signal bus_drivetrain_changed(gearbox_mode: int, auto_gear: int, current_gear: int, retarder_level: int, parking_brake: bool, air_pressure_bar: float)
signal bus_fuel_changed(fuel_liters: float, max_fuel_liters: float)
signal bus_damage_changed(integrity_ratio: float, impact_pos: Vector3)
signal bus_collision_impact(intensity: float, integrity_ratio: float, impact_pos: Vector3)
signal bus_engine_state_changed(engine_state: int, is_running: bool)
signal bus_cruise_control_changed(enabled: bool, target_kmh: float)
signal bus_cabin_lights_changed(mode: int)
signal bus_flash_high_beam_changed(active: bool)
signal bus_stuck_state_changed(is_stuck: bool, reason_id: String)
signal bus_emergency_service_requested(service_kind: String)
signal bus_lights_changed(headlights_on: bool, high_beam_on: bool, turn_dir: int, hazard_on: bool)
signal bus_wipers_changed(wiper_level: int)
signal bus_doors_changed(is_open: bool)
signal bus_doors_state_changed(front_open: bool, mid_open: bool)
signal bus_luggage_doors_changed(mode_id: String, door_states: Array)
signal bus_kneeling_changed(is_kneeling: bool, kneel_offset_m: float)
signal bus_load_changed(passengers: int, luggage_kg: float, fuel_liters: float, total_mass_kg: float)
signal bus_livery_changed(livery_path: String)
signal bus_specs_updated(specs: Dictionary)
signal bus_horn_triggered(horn_id: String, active: bool)
signal bus_camera_mode_changed(mode_id: String)
signal bus_telemetry_updated(telemetry: Dictionary)
signal bus_suspension_bump(wheel_index: int, impact_intensity: float)
signal bus_air_brake_release(is_parking: bool, intensity: float)

# --- Sandbox & Cockpit Controls ---
signal cockpit_button_pressed(action_id: String)
signal bus_customization_changed(config: Dictionary)
signal sandbox_teleport_requested(zone_id: String)
signal sandbox_rescue_requested()
signal sandbox_time_preset_requested(preset: int)
signal settings_changed()

# --- Route, Terminal, Toll & Passenger Economy ---
signal route_started(route_id: String, bus_id: String)
signal terminal_arrived(terminal_id: String, terminal_name: String)
signal passengers_boarded(count: int, total_onboard: int, fare_vnd: int)
signal toll_paid(station_id: String, fee_vnd: int)
signal traffic_violation(code: String, fine_vnd: int, label_vi: String)
signal route_completed(route_id: String, summary: Dictionary)

# --- Real-World Map Streaming & Field POI Interactivity (v0.2.0 — ADR-0008) ---
signal world_sector_changed(route_id: String, sector_id: String, loaded_sectors: PackedStringArray)
signal world_origin_rebased(delta: Vector3, total_offset: Vector3)
signal field_interact_available(active: bool, info: Dictionary)
signal field_interact_requested(trigger_id: String, kind: String)
signal field_interact_completed(trigger_id: String, kind: String, summary: Dictionary)

# --- World, Weather & UI Flow ---
signal weather_changed(weather_id: String, rain_intensity: float)
signal time_of_day_changed(hour_24: float)
signal request_pause_toggle()
signal request_seat_mirror_adjuster()
signal request_return_to_garage()
signal request_restart_trip()
signal request_start_driving(launch_config: Dictionary)
signal photo_mode_changed(active: bool)
signal full_route_map_toggled(is_open: bool)
signal route_waypoint_changed(active: bool, world_xz: Vector2, distance_m: float, label: String)
signal onboarding_hint_completed(hint_id: String)
signal overspeed_warning_triggered(speed_kmh: float, limit_kmh: float, zone_id: String)
signal ui_sfx_requested(sfx_id: String)
signal language_changed(lang_code: String)
signal player_profile_updated()

# --- Modular DLC, Content Registry & Store ---
signal dlc_pack_status_changed(pack_id: String, status: int)
signal dlc_pack_progress(pack_id: String, downloaded_bytes: int, total_bytes: int)
signal content_registry_reloaded()
signal store_entitlement_updated(product_id: String, owned: bool)
