#!/usr/bin/env python3
"""Master Coordinate & Dimensional Blueprint for Bluesky 45-Seat Coach (bluesky_45).

Inspired by 12m Vietnamese high-deck 45-seat touring coach proportions (Thaco Bluesky TB120S class),
with 100% original commercial-IP-safe design for Bus Simulator Viet Nam (Godot 4.7.2).

Coordinate System (Blender -> Godot glTF 2.0 with export_yup=True):
  - Units: Meters (1.0 = 1.0m)
  - +X : Right side of coach (passenger boarding door side)
  - -X : Left side of coach (driver side)
  - +Y : Forward / Nose (maps to -Z in Godot)
  - -Y : Rear / Tail (maps to +Z in Godot)
  - +Z : Up (maps to +Y in Godot); ground plane is Z = 0.000m

Shared across Modules 1..5 so every body panel, wheel arch cutout, 6 opening luggage
doors, pass-through luggage bay, cockpit, and passenger deck align 1:1 with zero clipping.
"""

import os

# ---------------------------------------------------------------------------
# Repository & Staging Paths
# ---------------------------------------------------------------------------
REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
STAGING_DIR = os.path.join(
    REPO_ROOT, "assets", "models", "buses", "staging", "bluesky_45"
)
QA_RENDERS_DIR = os.path.join(STAGING_DIR, "qa_renders")
M01_BLEND_PATH = os.path.join(STAGING_DIR, "bluesky_45_m01.blend")
M01_COLLECTION_NAME = "M01_Chassis_Wheels"
M02_BLEND_PATH = os.path.join(STAGING_DIR, "bluesky_45_m02.blend")
M02_COLLECTION_NAME = "M02_Exterior_Shell"

# ---------------------------------------------------------------------------
# Overall Coach Envelope (Locked Reference for Modules 1..5)
# ---------------------------------------------------------------------------
BUS_LENGTH = 12.18
Y_FRONT = 6.04
Y_REAR = -6.14
BUS_WIDTH = 2.50
X_HALF = 1.25

BODY_ROOF_Z = 3.26
AC_TOP_Z = 3.56
SKIRT_BOTTOM_Z = 0.30

# Derived longitudinal reference stations
FRONT_AXLE_Y = 3.35
REAR_AXLE_Y = -2.85
WHEELBASE = FRONT_AXLE_Y - REAR_AXLE_Y  # 6.20m
FRONT_OVERHANG = Y_FRONT - FRONT_AXLE_Y  # 2.69m
REAR_OVERHANG = REAR_AXLE_Y - Y_REAR     # 3.29m

# ---------------------------------------------------------------------------
# Wheel Pivots & Commercial 295/80R22.5 Tire Geometry (Locked)
# ---------------------------------------------------------------------------
TIRE_RADIUS = 0.510          # Ground flush at Z = 0.000m; crown at Z = 1.020m
RIM_BEAD_RADIUS = 0.285      # 22.5-inch commercial alloy rim (0.570m diameter)

FRONT_TIRE_WIDTH = 0.300     # Local X [-0.150, +0.150] -> World outer |X| = 1.210m
REAR_TIRE_WIDTH = 0.290      # Dual tire width each
REAR_DUAL_GAP = 0.030        # Clear gap between outer & inner rear tires
REAR_DUAL_OUTER_OFFSET_X = 0.070  # Outer tire center offset from rear pivot
REAR_DUAL_INNER_OFFSET_X = 0.250  # Inner tire center offset from rear pivot

WHEEL_FL = (-1.060, 3.350, 0.510)
WHEEL_FR = (1.060, 3.350, 0.510)
WHEEL_RL = (-1.000, -2.850, 0.510)
WHEEL_RR = (1.000, -2.850, 0.510)

WHEEL_PIVOTS = {
    "Wheel_FL": WHEEL_FL,
    "Wheel_FR": WHEEL_FR,
    "Wheel_RL": WHEEL_RL,
    "Wheel_RR": WHEEL_RR,
}

# ---------------------------------------------------------------------------
# Wheel Arch & Wheel Well Liner Reference (1:1 Match with Module 2 Body Cutout)
# ---------------------------------------------------------------------------
WHEEL_ARCH_RADIUS_F = 0.585
WHEEL_ARCH_RADIUS_R = 0.585
WHEEL_ARCH_CENTER_F = (FRONT_AXLE_Y, TIRE_RADIUS)  # (Y=+3.35, Z=0.51)
WHEEL_ARCH_CENTER_R = (REAR_AXLE_Y, TIRE_RADIUS)   # (Y=-2.85, Z=0.51)

# Wheel well outer face inset strictly within |X| <= 1.220m (clears 1.215m rear tire
# outer wall by 5mm and mates with Module 2 wheel-arch return lip from X = +-1.250m)
WHEEL_WELL_OUTER_X = 1.220
WHEEL_WELL_INNER_X_F = 0.720  # 0.50m depth for steering lock clearance
WHEEL_WELL_INNER_X_R = 0.540  # 0.68m depth enclosing dual rear tires (inner wall 0.605m)
WHEEL_WELL_THICKNESS = 0.022  # Structural liner thickness

# ---------------------------------------------------------------------------
# Drop-Frame Chassis, Suspension, Mudflaps, Tanks & Exhaust (Module 1 Envelope)
# ---------------------------------------------------------------------------
CHASSIS_Y_FRONT = 5.60
CHASSIS_Y_REAR = -5.80
CHASSIS_MAX_Z = 0.90          # Strictly below 0.92m clearance cap over axles
CHASSIS_RAIL_X = 0.435        # Twin longitudinal drop-frame rail centerlines
CHASSIS_RAIL_WIDTH = 0.095
CHASSIS_RAIL_HEIGHT_AXLE = 0.190
CHASSIS_RAIL_HEIGHT_DROP = 0.080   # Low-profile drop-frame rail in luggage section
CHASSIS_RAIL_DROP_Z = 0.335        # Z in [0.295..0.375m] inside luggage bay

MUDFLAP_BOTTOM_Z = 0.160      # 16cm ground clearance behind each wheel
EXHAUST_TIP_POS = (-0.820, -6.000, 0.290)
EXHAUST_PIPE_RADIUS = 0.054

# ---------------------------------------------------------------------------
# Pass-Through 6-Door Luggage Bay & Upper Coach Reference (Locked for Modules 2..5)
# ---------------------------------------------------------------------------
LUGGAGE_BAY_Y_RANGE = (-2.02, 2.50)
LUGGAGE_BAY_SECTIONS_Y = (
    (1.01, 2.50),    # Bay 1 (front)
    (-0.50, 0.99),   # Bay 2 (mid)
    (-2.02, -0.52),  # Bay 3 (rear)
)
LUGGAGE_FLOOR_Z = 0.380            # Top surface of flat pass-through luggage floor
LUGGAGE_CEILING_Z = 1.350          # Underside of passenger cabin deck
LUGGAGE_DOOR_Z_RANGE = (0.310, 1.340)
LUGGAGE_CLEARANCE_CHECK_Y = (-1.98, 2.46)
LUGGAGE_CLEARANCE_MAX_Z = 0.385    # Hard QA assertion ceiling inside luggage bay

DRIVER_FLOOR_Z = 0.960
PASSENGER_FLOOR_Z = 1.380
BELTLINE_Z = 1.860
WINDOW_TOP_Z = 2.740
FRONT_DOOR_Y_RANGE = (4.62, 5.54)

# Commercial-safe original emblem mounting sockets (used in Module 3)
SOCKET_EMBLEM_FRONT_Y = 6.02
SOCKET_EMBLEM_REAR_Y = -6.12

# ---------------------------------------------------------------------------
# Module 1 Hard Quality & Budget Gates
# ---------------------------------------------------------------------------
M01_TARGET_TRIS_MIN = 7000
M01_TARGET_TRIS_MAX = 7900
M01_HARD_TRIS_CAP = 8000
M01_MAX_MATERIALS = 5
M01_MAX_ABS_X = 1.220
M01_REQUIRED_Z_MIN = 0.000
M01_SHARP_ANGLE_DEG = 40.0    # Sharp edge marking threshold (38-42 deg spec)

M01_MATERIALS = (
    "mat_tire_rubber",
    "mat_rim_alloy",
    "mat_chassis_steel",
    "mat_wheelwell_dark",
    "mat_exhaust_chrome",
)

# ---------------------------------------------------------------------------
# Module 2 Exterior Unibody, Doors, Glass & Roof AC Constants (Locked for M2..M5)
# ---------------------------------------------------------------------------
M02_TARGET_TRIS_MIN = 13500
M02_TARGET_TRIS_MAX = 16150
M02_HARD_TRIS_CAP = 16200
M01_M02_HARD_TRIS_CAP = 24200
M01_M02_MAX_MATERIALS = 9

M02_NEW_MATERIALS = (
    "livery_body",
    "mat_glass_tinted",
    "mat_trim_black",
    "mat_ac_white",
)

# Flank cross-section reference widths & integrated high-brow roof heights
FLANK_SKIRT_X = 1.225          # Bottom skirt tuck-in at Z = 0.300m
FLANK_FULL_X = 1.250           # Peak gentle barrel swell around Z = 1.15m
FLANK_BELT_X = 1.242           # Beltline width at Z = 1.860m
FLANK_WINDOW_TOP_X = 1.202     # Tumblehome width at Z = 2.740m
ROOF_HIGH_Z = 3.550            # Integrated front high-brow roof height (Y in [-0.35..+4.75])
ROOF_LOW_Z = 3.260             # Lower rear roof height (Y in [-5.65..-1.15])
ROOF_STEP_Y_FRONT = -0.350     # Start of aerodynamic S-curve roof step-down
ROOF_STEP_Y_REAR = -1.150      # End of aerodynamic S-curve roof step-down
ROOF_CROWN_Z = 3.260           # Rear roof crown reference

# Signature Bluesky slanted painted B-pillar & slim rear D-pillar
BPILLAR_Y_BOT_FRONT = 4.640    # Slanted B-pillar front root at Z = 1.050m
BPILLAR_Y_TOP_REAR = 4.320     # Slanted B-pillar top trailing edge at Z = 2.760m
SCURVE_Y_BACK = 4.150          # Start of smooth S-curve fillet into Z = 1.860m
SCURVE_Y_FRONT = 4.640         # Base of slanted B-pillar at Z = 1.050m
SCURVE_LOW_Z = 1.050           # Lower driver glazing sill height
DPILLAR_Y_BOTTOM = -5.780      # Slim rear D-pillar window corner at Z = 1.860m
DPILLAR_Y_TOP = -5.680         # Slim rear D-pillar window corner at Z = 2.740m

# Front passenger door (deep panoramic glass flush to Z=1.175m A-pillar) & rearward swing-plug arm pivots
FRONT_DOOR_Z_RANGE = (0.304, 2.740)
DOOR_FRONT_GLASS_BOTTOM_Z = 0.860
DOOR_FRONT_PIVOT = (1.210, 4.640, 1.500)
DOOR_FRONT_ARM_PIVOT = (1.060, 4.740, 0.720)
DOOR_FRONT_ARM_ATTACH = (1.185, 5.190, 0.900)
DOOR_FRONT_OPEN_ANGLE_DEG = -118.0

# 6 Luggage door pivots at upper hinge edge (X = +-1.215, Y_center, Z = 1.340)
LUGGAGE_DOOR_PIVOTS = {
    "LuggageDoor_L1": (-1.215, 1.755, 1.340),
    "LuggageDoor_L2": (-1.215, 0.245, 1.340),
    "LuggageDoor_L3": (-1.215, -1.270, 1.340),
    "LuggageDoor_R1": (1.215, 1.755, 1.340),
    "LuggageDoor_R2": (1.215, 0.245, 1.340),
    "LuggageDoor_R3": (1.215, -1.270, 1.340),
}
LUGGAGE_HANDLE_Z_RANGE = (0.660, 0.740)

# OEM 3D Aerodynamic Roof AC Pod (3 recessed condenser fans, side/end louvers + rear hatch)
AC_Y_FRONT = 3.250
AC_Y_REAR = -0.450
AC_HATCH_TOP_Z = 3.625
AC_TOP_WIDTH = 1.560
AC_FAN_CENTERS_Y = (2.020, 1.320, 0.620)
AC_FAN_RADIUS = 0.285
ROOF_HATCH_REAR_EXT_Y = -2.700

M02_REQUIRED_OBJECTS = (
    "Body_Chassis",
    "Roof_AC_Pod",
    "Glass_Exterior",
    "LuggageBay_Interior",
    "Door_Front",
    "Door_Front_Arm",
    "LuggageDoor_L1",
    "LuggageDoor_L2",
    "LuggageDoor_L3",
    "LuggageDoor_R1",
    "LuggageDoor_R2",
    "LuggageDoor_R3",
)

# ---------------------------------------------------------------------------
# Module 3 Exterior Details, Mirrors, Wipers, Lamps & Godot Sockets Constants
# ---------------------------------------------------------------------------
M03_BLEND_PATH = os.path.join(STAGING_DIR, "bluesky_45_m03.blend")
M03_COLLECTION_NAME = "M03_Exterior_Details"

M03_TARGET_TRIS_MIN = 5500
M03_TARGET_TRIS_MAX = 6650
M03_HARD_TRIS_CAP = 6800
M01_M02_M03_HARD_TRIS_CAP = 30800
M01_M02_M03_MAX_MATERIALS = 15

M03_NEW_MATERIALS = (
    "mat_lens_clear",
    "mat_led_white",
    "mat_lens_red",
    "mat_lens_amber",
    "mat_mirror_glass",
    "mat_plate_yellow",
)

# Asymmetric Bunny-Ear Swan-Neck Mirrors & Wiper Pivots (TECH_CONTRACTS aligned)
MIRROR_MOUNT_L = (-1.182, 5.436, 2.739)
MIRROR_MOUNT_R = (1.184, 5.422, 2.820)
MIRROR_HEAD_CENTER_L = (-1.420, 5.540, 2.320)
MIRROR_HEAD_CENTER_R = (1.385, 6.000, 2.340)

WIPER_PIVOT_L = (-0.920, 5.798, 1.360)
WIPER_PIVOT_R = (0.920, 5.798, 1.360)
WIPER_ROT_AXIS_BLENDER = (0.0, -0.98, -0.20)  # Exact match to Godot CockpitAnimator _wiper_axis=(0, -0.20, 0.98)

# VN Commercial Yellow License Plates (Front 1-row 470x110mm, Rear 2-row 330x165mm)
PLATE_FRONT_SIZE = (0.470, 0.110)
PLATE_REAR_SIZE = (0.330, 0.165)

# Luggage Door Horizontal Amber Reflector (below recessed handle Z=[0.66..0.74])
LUGGAGE_REFLECTOR_Z = 0.520
LUGGAGE_REFLECTOR_SIZE = (0.180, 0.026)

# 10 Standardized Godot Modular Attachment Empty Sockets
M03_REQUIRED_SOCKETS = (
    "Socket_Grille",
    "Socket_SunVisor",
    "Socket_LedBoard",
    "Socket_PlateFront",
    "Socket_PlateRear",
    "Socket_Emblem_Front",
    "Socket_Emblem_Rear",
    "Socket_Mirrors",
    "Socket_RoofAC",
    "Socket_CabinInterior",
)

M03_REQUIRED_OBJECTS = (
    "Mirror_L",
    "Mirror_R",
    "MirrorSurface_L",
    "MirrorSurface_R",
    "Wiper_L",
    "Wiper_R",
    "Light_Head_L",
    "Light_Head_R",
    "Light_Turn_FL",
    "Light_Turn_FR",
    "Light_Brake_L",
    "Light_Brake_R",
    "Light_Turn_RL",
    "Light_Turn_RR",
    "Light_Reverse_L",
    "Light_Reverse_R",
)

M03_LUGGAGE_TRIM_MAP = {
    "LuggageTrim_L1": "LuggageDoor_L1",
    "LuggageTrim_L2": "LuggageDoor_L2",
    "LuggageTrim_L3": "LuggageDoor_L3",
    "LuggageTrim_R1": "LuggageDoor_R1",
    "LuggageTrim_R2": "LuggageDoor_R2",
    "LuggageTrim_R3": "LuggageDoor_R3",
}

# ---------------------------------------------------------------------------
# Module 4 1P Cockpit, Wrap-Around Dash, Steering, Gauges & Driver Seat
# ---------------------------------------------------------------------------
M04_BLEND_PATH = os.path.join(STAGING_DIR, "bluesky_45_m04.blend")
M04_COLLECTION_NAME = "M04_Cockpit_Dash"
TEXTURES_DIR = os.path.join(STAGING_DIR, "textures")

M04_TARGET_TRIS_MIN = 6800
M04_TARGET_TRIS_MAX = 8050
M04_HARD_TRIS_CAP = 8150
M01_TO_M04_HARD_TRIS_CAP = 38900
M04_MAX_NEW_MATERIALS = 5
M01_TO_M04_MAX_MATERIALS = 20

M04_NEW_MATERIALS = (
    "mat_glass_windshield",
    "mat_dash_vinyl",
    "mat_dash_trim",
    "mat_dash_gauges",
    "mat_seat_red",
)

# 1P Driver Camera Anchor (Rev 8 Tight Real-World 2/4-2.5/4 Steering Wheel Framing:
# Closer +14cm to (-0.640, 4.180, 2.140), VFOV=52.0 deg (alt 50.0 deg), Pitch=-14.0 deg (alt -14.5 deg),
# Yaw=-2.0 deg -> ZERO right A-pillar, ZERO right mirror, ZERO ceiling header; bold close left mirror,
# 2/4-2.5/4 steering wheel w/ hub+emblem+pods, 100% gauges, 8 Btn_*, 7" screen & 2 wipers!)
ANCHOR_COCKPIT_EYE = (-0.640, 4.180, 2.140)
COCKPIT_EYE_FOV_DEG = 52.0
COCKPIT_EYE_FOV_ALT_DEG = 50.0
COCKPIT_EYE_PITCH_DEG = -14.0
COCKPIT_EYE_PITCH_ALT_DEG = -14.5
COCKPIT_EYE_YAW_DEG = -2.0

# Authentic 12m Coach Driver Controls Pivots (Blender meters, +Y forward, +Z up)
# Strictly matched to gameplay/CockpitAnimator.gd (STEER_COLUMN_TILT_DEG=47.0, GAUGE_CLUSTER_TILT_DEG=43.0)
STEERING_WHEEL_PIVOT = (-0.640, 4.840, 1.640)
STEERING_WHEEL_RADIUS = 0.240      # Large 48cm commercial coach wheel diameter (0% gauge occlusion!)
STEERING_COLUMN_TILT_DEG = 47.0    # Exact match to CockpitAnimator.gd STEER_COLUMN_TILT_DEG!

STALK_LEFT_PIVOT = (-0.710, 4.918, 1.556)
STALK_RIGHT_PIVOT = (-0.570, 4.918, 1.556)

GAUGE_CLUSTER_CENTER = (-0.640, 5.420, 1.482)   # Seated inside 360-deg rounded arch binnacle tunnel!
GAUGE_CLUSTER_TILT_DEG = 43.0      # Exact match to CockpitAnimator.gd GAUGE_CLUSTER_TILT_DEG!
NEEDLE_SPEED_PIVOT = (-0.752, 5.414, 1.483)
NEEDLE_RPM_PIVOT = (-0.528, 5.414, 1.483)
DASH_LCD_CENTER = (-0.640, 5.417, 1.484)
DASH_LCD_SIZE = (0.106, 0.112)

PEDAL_GAS_PIVOT = (-0.515, 5.440, 1.040)
PEDAL_BRAKE_PIVOT = (-0.690, 5.440, 1.070)
GEAR_LEVER_PIVOT = (-0.185, 4.860, 0.962)       # Natural right-hand reach & visible in wide/OEM shots!
PARKING_BRAKE_PIVOT = (-0.992, 4.760, 1.298)    # Seated cleanly inside beveled left console trough!

SEAT_DRIVER_POS = (-0.640, 4.220, 0.960)        # Ergonomic 12-deg backward recline -> ALL Z>=1.95 seat verts >=4.5cm behind eye Y=4.040!
COCKPIT_PARTITION_Y = 3.790

M04_REQUIRED_OBJECTS = (
    "Cockpit_Interior",
    "Dash_Trim_Inlay",
    "SteeringWheel",
    "Stalk_Left",
    "Stalk_Right",
    "Pedal_Gas",
    "Pedal_Brake",
    "GearLever",
    "ParkingBrakeLever",
    "Needle_Speed",
    "Needle_RPM",
    "Dash_LCD_Surface",
    "Dash_Backlight",
    "Btn_Headlights",
    "Btn_HighBeam",
    "Btn_Hazard",
    "Btn_Wiper",
    "Btn_DoorFront",
    "Btn_DoorMid",
    "Btn_ParkingBrake",
    "Btn_Retarder",
    "Seat_Driver",
)

M04_REQUIRED_EMPTIES = (
    "Anchor_CockpitEye",
)


def srgb_to_linear(c: float) -> float:
    """Convert a single sRGB channel [0..1] to Blender linear RGB."""
    if c <= 0.04045:
        return c / 12.92
    return ((c + 0.055) / 1.055) ** 2.4


def hex_to_linear_rgba(hex_str: str, alpha: float = 1.0) -> tuple:
    """Convert '#RRGGBB' sRGB hex string to Blender linear (R, G, B, A)."""
    h = hex_str.lstrip("#")
    r = srgb_to_linear(int(h[0:2], 16) / 255.0)
    g = srgb_to_linear(int(h[2:4], 16) / 255.0)
    b = srgb_to_linear(int(h[4:6], 16) / 255.0)
    return (r, g, b, alpha)


# ---------------------------------------------------------------------------
# Module 5 Passenger Cabin: 45 Seats (10x 2+2 + Row 11 Bench 5), 14 Curtains,
#          Curved Overhead Racks, LED Spine Ceiling, 2 Roof Hatches & TV
# ---------------------------------------------------------------------------
M05_BLEND_PATH = os.path.join(STAGING_DIR, "bluesky_45_m05.blend")
M05_COLLECTION_NAME = "M05_Passenger_Cabin"

M05_TARGET_TRIS_MIN = 10000
M05_TARGET_TRIS_MAX = 11600
M05_HARD_TRIS_CAP = 11750
M01_TO_M05_HARD_TRIS_CAP = 49800
M05_MAX_NEW_MATERIALS = 4
M01_TO_M05_MAX_MATERIALS = 24

M05_NEW_MATERIALS = (
    "mat_curtain_blue",
    "mat_cabin_suede",
    "mat_led_cabin_blue",
    "mat_led_cabin_warm",
)

# Passenger Cabin Floor & Seating Layout (45 Seats total = 40 Instanced 2+2 + 5 Rear Bench)
CABIN_AISLE_HALF_W = 0.240          # Central walkway |X| <= 0.24m at Z = PASSENGER_FLOOR_Z (1.380m)
CABIN_SEAT_DECK_Z = 1.440           # Raised left/right seat platforms (+6cm above aisle)
CABIN_ROW1_Y = 3.040                # 0.75m generous front legroom behind COCKPIT_PARTITION_Y (3.790m)
CABIN_ROW_PITCH = 0.800             # 10 rows from Y=+3.04m back to Y=-4.16m
CABIN_ROW_COUNT_2X2 = 10
CABIN_SEAT_X_WINDOW = 0.925         # Window seats at X = +/-0.925m (clean clearance to curtains & glass)
CABIN_SEAT_X_AISLE = 0.485          # Aisle seats at X = +/-0.485m (straight 54cm walkway!)
CABIN_REAR_BENCH_Y = -5.060         # Row 11 5-seat rear bench (X = -0.92, -0.46, 0.00, +0.46, +0.92)
CABIN_REAR_BENCH_XS = (-0.920, -0.460, 0.000, 0.460, 0.920)

# 14 Royal-Blue Tied-Back Curtains (7 per side aligned to front pane & 6 window mullions)
CABIN_CURTAIN_YS = (3.660, 2.700, 1.300, -0.100, -1.500, -2.900, -4.300)
CABIN_CURTAIN_X_ABS = 1.158
CABIN_CURTAIN_Z_RANGE = (1.865, 2.725)

# Overhead Racks, Roof Emergency Hatches & Front 24" Passenger TV
CABIN_RACK_Y_RANGE = (-5.500, 3.740)
CABIN_HATCH_FRONT_Y = 1.200
CABIN_HATCH_REAR_Y = -2.700
CABIN_TV_POS = (0.000, 3.630, 2.800)  # Directly behind COCKPIT_PARTITION_Y - 0.16m, Z=2.65..2.95m
GLASS_TINTED_ALPHA_M05 = 0.46         # Emerald-tinted see-through side & rear glazing revealing 45 red seats!

# ---------------------------------------------------------------------------
# Module 6 Final BUSSID 2048x2048 Livery UV, PoT PBR Atlases, 16-Material
#          Consolidation & Godot 4.7.2 Forward Mobile GLB Export Constants
# ---------------------------------------------------------------------------
EXPORT_DIR = os.path.join(STAGING_DIR, "export")
M06_FINAL_BLEND_PATH = os.path.join(EXPORT_DIR, "bluesky_45_final.blend")
M06_GLB_PATH = os.path.join(EXPORT_DIR, "vn_bluesky_45.glb")
M06_TEMPLATE_PNG = os.path.join(EXPORT_DIR, "vn_bluesky_45_template.png")
M06_DEFAULT_SKIN_PNG = os.path.join(EXPORT_DIR, "vn_bluesky_45_default.png")
M06_BODY_AO_PNG = os.path.join(EXPORT_DIR, "vn_bluesky_45_body_ao.png")
M06_SEAMS_NORMAL_PNG = os.path.join(EXPORT_DIR, "vn_bluesky_45_seams_normal.png")

M06_MAX_TOTAL_TRIS = 49800
M06_MAX_MATERIALS = 16
M06_MAX_GLB_MB = 6.5

# BUSSID 2048x2048 Isotropic 140 px/m Orthographic Livery UV Boxes (top-down pixel coords)
LIVERY_TEX_SIZE = 2048
LIVERY_PX_PER_METER = 140.0
LIVERY_BOX_LEFT = (172, 24, 1877, 525)       # HONG TRAI (Driver -X, +Y front at LEFT)
LIVERY_BOX_RIGHT = (172, 557, 1877, 1058)    # HONG PHAI (Door +X, -Y rear at LEFT, +Y front at RIGHT)
LIVERY_BOX_ROOF = (172, 1090, 1877, 1440)    # NOC XE    (Roof +Z, +Y front at LEFT)
LIVERY_BOX_FRONT = (220, 1476, 570, 1977)    # MAT TRUOC (Nose +Y, +X at LEFT, -X at RIGHT)
LIVERY_BOX_REAR = (680, 1476, 1030, 1977)    # MAT SAU   (Tail -Y, -X at LEFT, +X at RIGHT)
LIVERY_BOX_DETAIL = (1140, 1476, 1520, 1780) # CHI TIET  (Roof AC Pod & auxiliary)

# Consolidated 16 Mobile PBR Material Names (<= 16 hard cap)
M06_FINAL_MATERIALS = (
    "livery_body",
    "mat_glass_windshield",
    "mat_glass_tinted",
    "mat_lens_clear",
    "mat_trim_black",
    "mat_tire_rubber",
    "mat_rim_alloy",
    "mat_exhaust_chrome",
    "mat_led_white",
    "mat_lens_red",
    "mat_lens_amber",
    "mat_mirror_glass",
    "mat_dash_vinyl",
    "mat_dash_trim",
    "mat_cabin_fabrics",
    "mat_cockpit_ui_atlas",
)

# Strictly Preserved Animated, Interactive & Socket Godot Nodes in Final GLB
M06_REQUIRED_GODOT_NODES = (
    "Body_Chassis",
    "Glass_Exterior",
    "Cockpit_Interior",
    "Dash_Trim_Inlay",
    "Seat_Driver",
    "Wheel_FL",
    "Wheel_FR",
    "Wheel_RL",
    "Wheel_RR",
    "Door_Front",
    "Door_Front_Arm",
    "LuggageDoor_L1",
    "LuggageDoor_L2",
    "LuggageDoor_L3",
    "LuggageDoor_R1",
    "LuggageDoor_R2",
    "LuggageDoor_R3",
    "Wiper_L",
    "Wiper_R",
    "Mirror_L",
    "Mirror_R",
    "MirrorSurface_L",
    "MirrorSurface_R",
    "Emblem_Default_Front",
    "Emblem_Default_Rear",
    "Light_Head_L",
    "Light_Head_R",
    "Light_Brake_L",
    "Light_Brake_R",
    "Light_Brake_High",
    "Light_Turn_FL",
    "Light_Turn_FR",
    "Light_Turn_RL",
    "Light_Turn_RR",
    "Light_Reverse_L",
    "Light_Reverse_R",
    "SteeringWheel",
    "Stalk_Left",
    "Stalk_Right",
    "Pedal_Gas",
    "Pedal_Brake",
    "GearLever",
    "ParkingBrakeLever",
    "Needle_Speed",
    "Needle_RPM",
    "Dash_LCD_Surface",
    "Dash_Backlight",
    "Btn_Headlights",
    "Btn_HighBeam",
    "Btn_Hazard",
    "Btn_Wiper",
    "Btn_DoorFront",
    "Btn_DoorMid",
    "Btn_ParkingBrake",
    "Btn_Retarder",
    "Anchor_CockpitEye",
    "Socket_Grille",
    "Socket_SunVisor",
    "Socket_LedBoard",
    "Socket_PlateFront",
    "Socket_PlateRear",
    "Socket_Emblem_Front",
    "Socket_Emblem_Rear",
    "Socket_Mirrors",
    "Socket_RoofAC",
    "Socket_CabinInterior",
)
