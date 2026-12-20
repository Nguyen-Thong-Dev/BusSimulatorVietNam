extends Node

# Global Decoupled Event Bus (Autoload: EventBus)
# Frozen contract registry lives in docs/studio/TECH_CONTRACTS.md.

# --- Bus & Driving Telemetry ---
signal bus_speed_changed(speed_kmh: float, rpm: float, gear_label: String)
signal bus_fuel_changed(fuel_liters: float, max_fuel_liters: float)
signal bus_damage_changed(integrity_ratio: float, impact_pos: Vector3)
signal bus_lights_changed(headlights_on: bool, high_beam_on: bool, turn_dir: int, hazard_on: bool)
signal bus_doors_changed(is_open: bool)
signal bus_horn_triggered(horn_id: String, active: bool)
signal bus_camera_mode_changed(mode_id: String)

# --- Route, Terminal, Toll & Passenger Economy ---
signal route_started(route_id: String, bus_id: String)
signal terminal_arrived(terminal_id: String, terminal_name: String)
signal passengers_boarded(count: int, total_onboard: int, fare_vnd: int)
signal toll_paid(station_id: String, fee_vnd: int)
signal traffic_violation(code: String, fine_vnd: int, label_vi: String)
signal route_completed(route_id: String, summary: Dictionary)

# --- World, Weather & UI Flow ---
signal weather_changed(weather_id: String, rain_intensity: float)
signal time_of_day_changed(hour_24: float)
signal request_pause_toggle()
signal request_return_to_garage()

# --- Modular DLC & Store ---
signal dlc_pack_status_changed(pack_id: String, status: int)
signal store_entitlement_updated(product_id: String, owned: bool)
