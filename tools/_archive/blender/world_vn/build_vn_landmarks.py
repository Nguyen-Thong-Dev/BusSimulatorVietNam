#!/usr/bin/env python3
"""Blender 5.3 Builder for 4 Hero Vietnamese POIs (`seg_01_tphcm_bxmd`, v0.2.0).

Exports 4 Hero Landmark GLBs into assets/world_vn/landmarks/ (all external Square PoT textures):
  1. hero_bxmd_moi_terminal.glb      (~52m W x 17.5m H x 22m D, front +Z, canopy >= 5.95m clear, <= 14k tris)
  2. hero_vn_gas_station.glb         (24m W x 6.4m H x 16m D, canopy >= 5.35m clear, 2 islands 8.2m c-c, <= 4.5k tris)
  3. hero_bridge_dong_nai_module.glb (75.5m L along Z x 20.4m W along X, deck Y=0.0, girder Y=-2.6m, piers Y=-16m, <= 5k tris)
  4. hero_gantry_qcvn.glb            (24.0m W X:-12..+12, bottom sign/beam >= 6.30m clear, dual-faced QCVN, <= 1.8k tris)

NEVER calls bpy.ops.wm.read_factory_settings().
"""

import math
import os
import sys
import bmesh

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import glb_common as gc

# UV Rects for 1024x1024 vn_concrete_arch_*
UV_CONC_FORM   = gc.uv_rect(  0,   0, 512, 512, 1024, 4)
UV_GLASS_CW    = gc.uv_rect(512,   0,1024, 512, 1024, 4)
UV_ASPH_DECK   = gc.uv_rect(  0, 512, 384,1024, 1024, 4)
UV_ALUC_SILVER = gc.uv_rect(384, 512, 512,1024, 1024, 4)
UV_STEEL_GALV  = gc.uv_rect(512, 512,1024, 768, 1024, 4)
UV_POLE_CONC   = gc.uv_rect(512, 768, 768, 920, 1024, 4)
UV_LED_WARM    = gc.uv_rect(768, 768,1024, 896, 1024, 4)
UV_LED_AMBER   = gc.uv_rect(768, 896,1024,1024, 1024, 4)

# UV Rects for 1024x1024 vn_landmarks_signs_*
UV_SIGN_BXMD     = gc.uv_rect(  0,   0,1024, 180, 1024, 3)
UV_SIGN_GATES    = gc.uv_rect(  0, 184,1024, 310, 1024, 3)
UV_SIGN_VNOIL    = gc.uv_rect(  0, 314,1024, 492, 1024, 3)
UV_SIGN_TOTEM    = gc.uv_rect(  0, 500, 340,1024, 1024, 3)
UV_SIGN_PUMP     = gc.uv_rect(348, 500, 668,1024, 1024, 3)
UV_VNOIL_RED     = gc.uv_rect(  8, 320,  28, 444, 1024, 1)
UV_VNOIL_AMBER   = gc.uv_rect(  8, 460, 180, 488, 1024, 1)
UV_NAVY_TRIM     = gc.uv_rect(  8,   8,  64,  64, 1024, 1)

# UV Rects for 1024x1024 vn_qcvn_gantry_*
UV_QCVN_XALOHANOI = gc.uv_rect(  4,   4, 508, 508, 1024, 3)
UV_QCVN_CAUDONGNAI = gc.uv_rect(516,  4,1020, 508, 1024, 3)
UV_QCVN_WELCOME   = gc.uv_rect(  4, 516,1020,1020, 1024, 3)


def make_arch_mat(emission_strength: float = 0.95):
    return gc.make_pbr_mat(
        name="mat_vn_concrete_arch",
        albedo_file="vn_concrete_arch_albedo.jpg",
        normal_file="vn_concrete_arch_normal.png",
        orm_file="vn_concrete_arch_orm.png",
        emissive_file="vn_concrete_arch_emissive.png",
        emission_strength=emission_strength,
        normal_strength=0.85,
    )


def make_signs_mat(emission_strength: float = 1.65):
    return gc.make_pbr_mat(
        name="mat_vn_landmarks_signs",
        albedo_file="vn_landmarks_signs_albedo.jpg",
        emissive_file="vn_landmarks_signs_emissive.png",
        metallic=0.12,
        roughness=0.34,
        emission_strength=emission_strength,
    )


def make_qcvn_mat():
    return gc.make_pbr_mat(
        name="mat_vn_qcvn_gantry",
        albedo_file="vn_qcvn_gantry_albedo.jpg",
        emissive_file="vn_qcvn_gantry_emissive.png",
        metallic=0.10,
        roughness=0.32,
        emission_strength=0.58,
    )


# ---------------------------------------------------------------------------
# 1. hero_bxmd_moi_terminal.glb — Modern 4-Story Ben Xe Mien Dong Moi Terminal
#    Footprint: 52.0m W (X: -26..+26) x 17.5m H (Y: 0..17.5) x 22.0m D (Z: -11..+11)
#    Front Departure Facade: +Z | Cantilevered Canopy Clearance: >= 5.95m!
# ---------------------------------------------------------------------------
def build_bxmd_moi_terminal():
    gc.clear_scene_safely()
    m_arch = make_arch_mat()     # mat_idx = 0
    m_sign = make_signs_mat(1.7) # mat_idx = 1
    bm = bmesh.new()

    # Raised granite/concrete terminal concourse podium (Y = 0.0 .. 0.35m, under building & inner curb only)
    gc.bm_add_box_uv_g(bm, (0.0, 0.175, -3.60), (50.4, 0.35, 14.8), 0, UV_CONC_FORM, skip_bottom=True)

    # Main 4-story glass-and-steel terminal core (X: -24.0..+24.0, Z: -11.0..+2.2, Y: 0.35..14.6m)
    # Center glazed concourse block (X: -16..+16, stepped slightly forward to Z=+2.4)
    gc.bm_add_box_uv_g(bm, (0.0, 7.475, -4.30), (32.0, 14.25, 13.4), 0,
                       uv_front=UV_GLASS_CW, uv_back=UV_GLASS_CW,
                       uv_left=UV_ALUC_SILVER, uv_right=UV_ALUC_SILVER,
                       uv_top=UV_CONC_FORM, skip_bottom=True)
    # Left & Right architectural wing blocks (X: -24.4..-16.0 and +16.0..+24.4, Z: -10.8..+1.6)
    for sx in (-20.2, 20.2):
        gc.bm_add_box_uv_g(bm, (sx, 7.15, -4.60), (8.4, 13.60, 12.4), 0,
                           uv_front=UV_GLASS_CW, uv_back=UV_CONC_FORM,
                           uv_left=UV_ALUC_SILVER, uv_right=UV_ALUC_SILVER,
                           uv_top=UV_CONC_FORM, skip_bottom=True)
        # Sculpted diagonal silver aluminum wing fins along outer edges
        edge_x = sx + (-4.35 if sx < 0 else 4.35)
        gc.bm_add_box_uv_g(bm, (edge_x, 7.20, -4.40), (0.65, 14.20, 12.8), 0, UV_ALUC_SILVER, skip_bottom=True)

    # Horizontal silver aluminum floor-slab spandrels & brise-soleil sun-louvers on +Z front (Y = 4.2, 7.6, 11.0, 14.3)
    for fy in (4.20, 7.60, 11.00, 14.30):
        gc.bm_add_box_uv_g(bm, (0.0, fy, 2.58), (33.0, 0.36, 0.72), 0, UV_ALUC_SILVER)
        for sx in (-20.2, 20.2):
            gc.bm_add_box_uv_g(bm, (sx, fy, 1.78), (8.6, 0.34, 0.56), 0, UV_ALUC_SILVER)
    # Vertical architectural curtain-wall mullions across +Z front
    for mx in (-16.0, -10.6, -5.3, 0.0, 5.3, 10.6, 16.0):
        gc.bm_add_box_uv_g(bm, (mx, 7.50, 2.48), (0.34, 14.30, 0.42), 0, UV_STEEL_GALV, skip_bottom=True)

    # Recessed glass entrance vestibule bays + glowing interior doors (Y=0.35..3.8, Z=+2.4..+3.2)
    for gx in (-9.0, 0.0, 9.0):
        gc.bm_add_box_uv_g(bm, (gx, 2.05, 2.55), (5.2, 3.40, 0.35), 0, UV_GLASS_CW, skip_bottom=True)
        gc.bm_add_box_uv_g(bm, (gx, 3.85, 2.75), (5.6, 0.22, 0.70), 0, UV_ALUC_SILVER)
        # Warm glowing entrance transom bar
        gc.bm_add_box_uv_g(bm, (gx, 3.66, 2.76), (5.0, 0.14, 0.20), 0, UV_LED_WARM)

    # Departure Gate Signage Strip along mezzanine beam (CONG 1..CONG 4, Y=4.35..5.45, Z=+2.96)
    gc.bm_add_box_uv_g(bm, (0.0, 4.92, 2.86), (26.0, 1.12, 0.24), 1,
                       uv_front=UV_SIGN_GATES, uv_back=UV_NAVY_TRIM,
                       uv_left=UV_NAVY_TRIM, uv_right=UV_NAVY_TRIM,
                       uv_top=UV_NAVY_TRIM, uv_bottom=UV_NAVY_TRIM)

    # Sweeping Cantilevered Steel-and-Aluminum Departure Bay Canopy (52.0m W x Z: +2.0..+11.0)!
    # Outer edge soffit strictly at Y = 5.98m (>= 5.80m clearance!), sweeping upward to Y = 7.25m at building!
    # Built as a graceful 5-segment arched aero-wing across X: -26..+26!
    n_wing = 10
    z_in, z_out = 2.10, 11.00
    y_in_bot, y_in_top = 6.95, 7.65
    y_out_bot, y_out_top = 5.98, 6.45
    for i in range(n_wing):
        x0 = -26.0 + 52.0 * (i / n_wing)
        x1 = -26.0 + 52.0 * ((i + 1) / n_wing)
        # Gentle iconic upward crown toward the center of the terminal (+0.75m wave crest at X=0!)
        c0 = 0.75 * math.cos(math.pi * (x0 / 52.0))
        c1 = 0.75 * math.cos(math.pi * (x1 / 52.0))
        # Underside soffit (facing -Y) — strictly >= 5.98m everywhere!
        gc.bm_add_quad_g(bm, (x0, y_in_bot + c0, z_in), (x1, y_in_bot + c1, z_in),
                         (x1, y_out_bot + c1, z_out), (x0, y_out_bot + c0, z_out), UV_ALUC_SILVER, 0)
        # Upper canopy roof deck (facing +Y)
        gc.bm_add_quad_g(bm, (x0, y_out_top + c0, z_out), (x1, y_out_top + c1, z_out),
                         (x1, y_in_top + c1, z_in), (x0, y_in_top + c0, z_in), UV_ALUC_SILVER, 0)
        # Front bullnose fascia (+Z)
        gc.bm_add_quad_g(bm, (x0, y_out_bot + c0, z_out), (x1, y_out_bot + c1, z_out),
                         (x1, y_out_top + c1, z_out), (x0, y_out_top + c0, z_out), UV_ALUC_SILVER, 0)
        # Navy accent stripe along outer fascia lip
        gc.bm_add_quad_g(bm, (x0, y_out_bot + c0 + 0.08, z_out + 0.03), (x1, y_out_bot + c1 + 0.08, z_out + 0.03),
                         (x1, y_out_bot + c1 + 0.26, z_out + 0.03), (x0, y_out_bot + c0 + 0.26, z_out + 0.03), UV_NAVY_TRIM, 1)
    # Close left & right canopy wing end-caps
    for sx, flip in ((-26.0, True), (26.0, False)):
        pts = [(sx, y_in_bot, z_in), (sx, y_out_bot, z_out), (sx, y_out_top, z_out), (sx, y_in_top, z_in)]
        if flip:
            pts = [pts[1], pts[0], pts[3], pts[2]]
        gc.bm_add_quad_g(bm, pts[0], pts[1], pts[2], pts[3], UV_ALUC_SILVER, 0)

    # 6 Dramatic Angled V-Strut Steel Columns supporting canopy along curb line (Z = +3.35m, clear of drive apron!)
    for vx in (-21.0, -12.6, -4.2, 4.2, 12.6, 21.0):
        crest = 0.75 * math.cos(math.pi * (vx / 52.0))
        # Protective concrete curb base flush at Y = 0.0 .. 0.65m
        gc.bm_add_cyl_uv_g(bm, (vx, 0.325, 3.40), 0.34, 0.28, 0.65, axis_g="Y", segs=10, mat_idx=0, uv_box=UV_CONC_FORM)
        # Twin splayed V-arms rising from base to inner & outer canopy steel purlins
        gc.bm_add_beam_g(bm, (vx, 0.60, 3.40), (vx - 0.85, 6.42 + crest, 7.60), 0.24, 0, UV_STEEL_GALV)
        gc.bm_add_beam_g(bm, (vx, 0.60, 3.40), (vx + 0.85, 6.42 + crest, 7.60), 0.24, 0, UV_STEEL_GALV)
        gc.bm_add_beam_g(bm, (vx, 0.60, 3.40), (vx, 6.85 + crest, 3.00), 0.22, 0, UV_STEEL_GALV)

    # Longitudinal glowing LED canopy downlight strips under departure overhang (Y >= 6.08m!)
    for lx in (-19.5, -13.0, -6.5, 0.0, 6.5, 13.0, 19.5):
        crest = 0.75 * math.cos(math.pi * (lx / 52.0))
        gc.bm_add_box_uv_g(bm, (lx, 6.26 + crest, 8.20), (4.20, 0.08, 0.36), 0, UV_LED_WARM)

    # Iconic Sweeping Arched Civic Main Roof (Y = 14.5 .. 16.2m, crowning smoothly over center hall!)
    for i in range(n_wing):
        x0 = -25.8 + 51.6 * (i / n_wing)
        x1 = -25.8 + 51.6 * ((i + 1) / n_wing)
        r0 = 14.55 + 1.45 * math.cos(math.pi * (x0 / 51.6))
        r1 = 14.55 + 1.45 * math.cos(math.pi * (x1 / 51.6))
        # Roof top & curved front/rear eave
        gc.bm_add_quad_g(bm, (x0, r0, 3.80), (x1, r1, 3.80), (x1, r1, -11.0), (x0, r0, -11.0), UV_ALUC_SILVER, 0)
        gc.bm_add_quad_g(bm, (x0, r0 - 0.55, 3.80), (x1, r1 - 0.55, 3.80), (x1, r1, 3.80), (x0, r0, 3.80), UV_ALUC_SILVER, 0)
        gc.bm_add_quad_g(bm, (x1, r1 - 0.55, -11.0), (x0, r0 - 0.55, -11.0), (x0, r0, -11.0), (x1, r1, -11.0), UV_ALUC_SILVER, 0)
        gc.bm_add_quad_g(bm, (x0, r0 - 0.55, -11.0), (x1, r1 - 0.55, -11.0), (x1, r1 - 0.55, 3.80), (x0, r0 - 0.55, 3.80), UV_CONC_FORM, 0)
    # Sculpted exterior arched steel roof spine ribs & skylight louvers along roof deck
    for rx in (-20.0, -12.0, -4.0, 4.0, 12.0, 20.0):
        ry = 14.65 + 1.45 * math.cos(math.pi * (rx / 51.6))
        gc.bm_add_box_uv_g(bm, (rx, ry + 0.14, -3.60), (0.36, 0.28, 14.60), 0, UV_STEEL_GALV)
    # Architectural side-wing vertical sunshade fins (+X and -X)
    for sx in (-24.85, 24.85):
        for fz in (-8.4, -5.2, -2.0, 1.0):
            gc.bm_add_box_uv_g(bm, (sx, 7.20, fz), (0.42, 13.40, 0.22), 0, UV_ALUC_SILVER)

    # Illuminated Rooftop Landmark Signboard: BEN XE MIEN DONG MOI (X: -13.5..+13.5, Y = 14.85..17.50m, Z = +3.95m!)
    gc.bm_add_box_uv_g(bm, (0.0, 16.18, 3.82), (27.0, 2.64, 0.42), 1,
                       uv_front=UV_SIGN_BXMD, uv_back=UV_NAVY_TRIM,
                       uv_left=UV_NAVY_TRIM, uv_right=UV_NAVY_TRIM,
                       uv_top=UV_NAVY_TRIM, uv_bottom=UV_NAVY_TRIM)
    # Rear steel bracing struts anchoring roof sign to roof slab
    for sx in (-11.0, -5.5, 0.0, 5.5, 11.0):
        gc.bm_add_beam_g(bm, (sx, 17.20, 3.60), (sx, 15.20, 1.40), 0.16, 0, UV_STEEL_GALV)

    out_path = os.path.join(gc.LANDMARKS_DIR, "hero_bxmd_moi_terminal.glb")
    return gc.export_world_glb(
        "Hero_BXMD_Moi_Terminal", bm, [m_arch, m_sign], out_path,
        smooth=False, recalc_normals=False,
        orm_mat_map={"mat_vn_concrete_arch": "vn_concrete_arch_orm.png"},
    )


# ---------------------------------------------------------------------------
# 2. hero_vn_gas_station.glb — VN-OIL / XANG DAU VIET NAM Roadside Station
#    Canopy: 22.4m W (X: -11.2..+11.2) x 6.4m H (Y: 5.35..6.40) x 10.8m D (Z: -3.0..+7.8)
#    Canopy clearance: 5.32m LED soffit (>= 5.2m) | 2 pump islands at Z=-1.95 & Z=+6.25 (8.20m c-c, 7.10m clear lane!)
#    Freestanding Price Totem at tx=+13.20, tz=+8.60, Y=0.0..5.20m (>= 0.95m X / 1.05m XZ air gap outside canopy!)
#    Drive-through lane runs cleanly along X (parallel to highway); front faces +Z!
# ---------------------------------------------------------------------------
def build_vn_gas_station():
    gc.clear_scene_safely()
    m_arch = make_arch_mat(emission_strength=1.55) # mat_idx = 0 (warm lit kiosk & architectural concrete)
    m_sign = make_signs_mat(emission_strength=1.85) # mat_idx = 1 (rich red-gold backlit VN-OIL fascia, pumps & price totem)
    # Dedicated warm-white glowing LED ceiling strip material (+0 B VRAM, emissiveStrength=2.8)
    m_led_soffit = gc.make_pbr_mat(
        name="mat_vnoil_led_soffit",
        base_color=(1.0, 0.97, 0.90, 1.0),
        metallic=0.0,
        roughness=0.25,
        emission_color=(1.0, 0.96, 0.88, 1.0),
        emission_strength=2.8,
    )  # mat_idx = 2
    bm = bmesh.new()

    # Subtle concrete forecourt apron slab edge flush at Y=0.0..0.02m (optional subtle pad - keep strictly Y=0.0!)
    # Two Raised Double-Sided Diesel Pump Islands:
    # Island 1 at Z = -1.95m (Z: -2.50..-1.40), Island 2 at Z = +6.25m (Z: +5.70..+6.80)
    # Center-to-center = 8.20m (>= 8.0m) | Clear center drive-through lane = 7.10m (Z: -1.40..+5.70)!
    island_zs = (-1.95, 6.25)
    for iz in island_zs:
        # Raised concrete island base (10.4m L x 0.18m H x 1.10m W) flush at Y = 0.0
        gc.bm_add_box_uv_g(bm, (0.0, 0.09, iz), (10.40, 0.18, 1.10), 0, UV_CONC_FORM, skip_bottom=True)
        # Yellow-amber safety curb stripe ends
        for ex in (-5.10, 5.10):
            gc.bm_add_box_uv_g(bm, (ex, 0.095, iz), (0.36, 0.19, 1.12), 1, UV_VNOIL_AMBER, skip_bottom=True)
            # Protective yellow U-bollards at both ends of island (Y=0.18..1.02)
            for bz in (-0.30, 0.30):
                gc.bm_add_cyl_uv_g(bm, (ex, 0.56, iz + bz), 0.055, 0.055, 0.78, axis_g="Y", segs=8, mat_idx=1, uv_box=UV_VNOIL_AMBER)
            gc.bm_add_beam_g(bm, (ex, 0.94, iz - 0.30), (ex, 0.94, iz + 0.30), 0.10, 1, UV_VNOIL_AMBER)

        # Twin structural red-clad steel canopy support columns seated strictly INSIDE the island (X = +-4.15m)
        for cx in (-4.15, 4.15):
            # Lower concrete protective boot (Y=0.18..1.15)
            gc.bm_add_box_uv_g(bm, (cx, 0.66, iz), (0.64, 0.98, 0.64), 0, UV_CONC_FORM)
            # Red-clad rectangular steel column rising cleanly up to canopy soffit (Y=1.15..5.38)
            gc.bm_add_box_uv_g(bm, (cx, 3.265, iz), (0.48, 4.23, 0.48), 1, UV_VNOIL_RED)
            # Amber collar accent band
            gc.bm_add_box_uv_g(bm, (cx, 1.25, iz), (0.54, 0.18, 0.54), 1, UV_VNOIL_AMBER)

        # Two Double-Sided Diesel Pump Dispensers per island (X = -1.95m and X = +1.95m)
        for px in (-1.95, 1.95):
            # Pump cabinet body (1.05m W x 2.02m H x 0.68m D) showing lit VN-OIL pump UI on BOTH +Z and -Z!
            gc.bm_add_box_uv_g(bm, (px, 1.19, iz), (1.04, 2.02, 0.68), 1,
                               uv_front=UV_SIGN_PUMP, uv_back=UV_SIGN_PUMP,
                               uv_left=UV_VNOIL_RED, uv_right=UV_VNOIL_RED,
                               uv_top=UV_VNOIL_RED, skip_bottom=True)
            # Side fuel hose loops (black-grey curved nozzles on left/right sides)
            for sx in (-0.56, 0.56):
                gc.bm_add_beam_g(bm, (px + sx, 1.85, iz), (px + sx * 1.18, 1.18, iz), 0.055, 0, UV_STEEL_GALV)
                gc.bm_add_beam_g(bm, (px + sx * 1.18, 1.18, iz), (px + sx, 0.72, iz), 0.055, 0, UV_STEEL_GALV)

    # Grand Red-Amber VN-OIL Canopy Roof (22.4m W X:-11.2..+11.2, Z:-3.0..+7.8, Y=5.35..6.40m!)
    # Strictly >= 5.35m clear headroom beneath soffit (>= 5.20m spec!)
    gc.bm_add_box_uv_g(bm, (0.0, 5.875, 2.40), (22.40, 1.05, 10.80), 1,
                       uv_front=UV_SIGN_VNOIL, uv_back=UV_SIGN_VNOIL,
                       uv_left=UV_VNOIL_RED, uv_right=UV_VNOIL_RED,
                       uv_top=UV_VNOIL_RED, uv_bottom=UV_VNOIL_RED, skip_top=True, skip_bottom=True)
    # Clean silver aluminum composite roof deck top (Y=6.40) and crisp white-silver underside soffit (Y=5.35)
    gc.bm_add_quad_g(bm, (-11.2, 6.40, 7.80), (11.2, 6.40, 7.80), (11.2, 6.40, -3.00), (-11.2, 6.40, -3.00), UV_ALUC_SILVER, 0)
    gc.bm_add_quad_g(bm, (-11.2, 5.35, -3.00), (11.2, 5.35, -3.00), (11.2, 5.35, 7.80), (-11.2, 5.35, 7.80), UV_ALUC_SILVER, 0)
    # Amber lower valance highlight along left & right sides (X = +-11.22)
    for sx in (-11.22, 11.22):
        gc.bm_add_box_uv_g(bm, (sx, 5.47, 2.40), (0.06, 0.22, 10.84), 1, UV_VNOIL_AMBER)

    # Crisp Warm-White Glowing LED Ceiling Strip Panels across canopy underside soffit (Y = 5.32m, emissiveStrength=2.8!)
    # Strictly >= 5.295m clear headroom beneath LED diffusers (>= 5.20m spec!)
    # 3 full-span longitudinal LED ceiling light strips over Island 1, Center Drive Lane & Island 2
    for sz_strip, strip_d in ((-1.65, 0.42), (2.40, 0.48), (6.05, 0.42)):
        gc.bm_add_box_uv_g(bm, (0.0, 5.32, sz_strip), (19.60, 0.05, strip_d), 2, (0.0, 0.0, 1.0, 1.0))
    # 8 recessed wide warm-white LED panel bays illuminating both pump lanes & forecourt evenly at night
    for lx in (-7.2, -2.4, 2.4, 7.2):
        for lz in (0.38, 4.22):
            gc.bm_add_box_uv_g(bm, (lx, 5.32, lz), (1.90, 0.05, 1.05), 2, (0.0, 0.0, 1.0, 1.0))

    # Set-Back Station Office & Mini-Mart Kiosk (Z = -8.0 .. -4.85m, X = -7.5 .. +7.5m, Y = 0.0 .. 4.10m)
    # Leaves 2.35m unobstructed walkway behind Island 1!
    gc.bm_add_box_uv_g(bm, (0.0, 2.05, -6.425), (15.0, 4.10, 3.15), 0,
                       uv_front=UV_GLASS_CW, uv_back=UV_CONC_FORM,
                       uv_left=UV_CONC_FORM, uv_right=UV_CONC_FORM,
                       uv_top=UV_CONC_FORM, skip_bottom=True)
    # Kiosk red-amber VN-OIL fascia band & warm porch LED soffit strip
    gc.bm_add_box_uv_g(bm, (0.0, 3.68, -4.76), (15.2, 0.86, 0.22), 1,
                       uv_front=UV_SIGN_VNOIL, uv_left=UV_VNOIL_RED, uv_right=UV_VNOIL_RED,
                       uv_top=UV_VNOIL_RED, uv_bottom=UV_VNOIL_AMBER)
    for kx in (-3.6, 3.6):
        gc.bm_add_box_uv_g(bm, (kx, 3.22, -4.76), (5.40, 0.05, 0.18), 2, (0.0, 0.0, 1.0, 1.0))
    # Kiosk entrance concrete step (Z = -4.85..-4.25, Y = 0.0..0.15)
    gc.bm_add_box_uv_g(bm, (0.0, 0.075, -4.55), (15.2, 0.15, 0.60), 0, UV_CONC_FORM, skip_bottom=True)

    # Freestanding Illuminated Roadside VN-OIL Price Totem cleanly OUTSIDE Canopy Roof Footprint (X:-11.2..+11.2, Z:-3.0..+7.8)!
    # Placed at tx = +13.20, tz = +8.60, ground flush Y = 0.00..5.20m -> >= 0.95m X / 1.05m XZ corner air gap, ZERO canopy clipping!
    tx, tz = 13.20, 8.60
    gc.bm_add_box_uv_g(bm, (tx, 0.20, tz), (2.00, 0.40, 0.68), 0, UV_CONC_FORM, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (tx, 2.80, tz), (1.88, 4.80, 0.44), 1,
                       uv_front=UV_SIGN_TOTEM, uv_back=UV_SIGN_TOTEM,
                       uv_left=UV_VNOIL_RED, uv_right=UV_VNOIL_RED,
                       uv_top=UV_VNOIL_AMBER, skip_bottom=True)

    out_path = os.path.join(gc.LANDMARKS_DIR, "hero_vn_gas_station.glb")
    return gc.export_world_glb(
        "Hero_VN_GasStation", bm, [m_arch, m_sign, m_led_soffit], out_path,
        smooth=False, recalc_normals=False,
        orm_mat_map={"mat_vn_concrete_arch": "vn_concrete_arch_orm.png"},
    )


# ---------------------------------------------------------------------------
# 3. hero_bridge_dong_nai_module.glb — Modular Prestressed Concrete Span
#    Exact Span: 75.50m along Z (Z: -37.75..+37.75) x 20.40m along X (X: -10.2..+10.2)
#    Road Deck Top: flush at Y = 0.0 | Box-Girder Underside: Y = -2.60m
#    Twin Flared Concrete River Half-Piers at Z = +-37.75m extending down to Y = -16.0m
#    Sidewalks + Galvanized VN Steel Railings at |X| = 9.4..10.2m + 4 Bridge Lamp Posts
# ---------------------------------------------------------------------------
def build_bridge_dong_nai_module():
    gc.clear_scene_safely()
    m_arch = make_arch_mat() # mat_idx = 0 (single batched PBR material!)
    bm = bmesh.new()

    HALF_L = 37.75  # 75.50m total span along Z
    HALF_W = 10.20  # 20.40m total width along X
    ROAD_HW = 9.40  # Clear road deck carriageway X: -9.4..+9.4 flush at Y=0.0!

    # 1. Flush Road Deck Surface (Y = 0.000, X: -9.4..+9.4, Z: -37.75..+37.75) tiled cleanly in 5 longitudinal panels
    n_deck = 5
    for i in range(n_deck):
        z0 = -HALF_L + (2.0 * HALF_L) * (i / n_deck)
        z1 = -HALF_L + (2.0 * HALF_L) * ((i + 1) / n_deck)
        gc.bm_add_quad_g(bm, (-ROAD_HW, 0.0, z1), (ROAD_HW, 0.0, z1),
                         (ROAD_HW, 0.0, z0), (-ROAD_HW, 0.0, z0), UV_ASPH_DECK, 0)

    # Flush galvanized steel expansion joint plates at Z = -37.75 and Z = +37.75 (Y = +0.002m)
    for ez in (-HALF_L + 0.14, HALF_L - 0.14):
        gc.bm_add_quad_g(bm, (-ROAD_HW, 0.002, ez + 0.14), (ROAD_HW, 0.002, ez + 0.14),
                         (ROAD_HW, 0.002, ez - 0.14), (-ROAD_HW, 0.002, ez - 0.14), UV_STEEL_GALV, 0)

    # 2. Prestressed Concrete Box-Girder Cross-Section Extruded along Z: -37.75 .. +37.75
    # Authentic Vietnamese cantilevered trapezoidal box girder down to Y = -2.60m!
    # Profile vertices ordered CCW looking from +Z toward -Z (outer perimeter beneath deck):
    # Right outer wing edge (10.2, 0.0) -> (10.2, -0.35) -> cantilever soffit (7.2, -0.68) ->
    # sloped box web (6.1, -2.60) -> flat box soffit (-6.1, -2.60) -> left sloped web (-7.2, -0.68) ->
    # left wing soffit (-10.2, -0.35) -> (-10.2, 0.0)
    girder_pts = [
        ( 10.20,  0.00),
        ( 10.20, -0.36),
        (  7.30, -0.68),
        (  6.15, -2.60),
        ( -6.15, -2.60),
        ( -7.30, -0.68),
        (-10.20, -0.36),
        (-10.20,  0.00),
    ]
    n_gseg = 4
    for gi in range(n_gseg):
        z0 = -HALF_L + (2.0 * HALF_L) * (gi / n_gseg)
        z1 = -HALF_L + (2.0 * HALF_L) * ((gi + 1) / n_gseg)
        for k in range(len(girder_pts) - 1):
            x0, y0 = girder_pts[k]
            x1, y1 = girder_pts[k + 1]
            # Outward normal faces downward/outward around underside perimeter
            gc.bm_add_quad_g(bm, (x0, y0, z1), (x1, y1, z1), (x1, y1, z0), (x0, y0, z0), UV_CONC_FORM, 0)
    # Recessed concrete transverse diaphragms/ribs under outer wings every 15.1m for crisp architectural shadows!
    for rz in (-22.65, -7.55, 7.55, 22.65):
        for sx in (-8.65, 8.65):
            gc.bm_add_box_uv_g(bm, (sx, -0.52, rz), (2.70, 0.42, 0.36), 0, UV_CONC_FORM)

    # 3. Concrete Sidewalks, Beveled Curbs & Galvanized VN Steel Railings at |X| = 9.4 .. 10.2m
    for side in (-1.0, 1.0):
        # Concrete curb & raised pedestrian sidewalk (|X| = 9.40 .. 10.20m, Y = 0.0 .. 0.22m)
        cx_sw = side * 9.80
        gc.bm_add_box_uv_g(bm, (cx_sw, 0.11, 0.0), (0.80, 0.22, 2.0 * HALF_L), 0, UV_CONC_FORM, skip_bottom=True)
        # Concrete outer crash parapet base (|X| = 9.96 .. 10.20m, Y = 0.22 .. 0.56m)
        cx_par = side * 10.08
        gc.bm_add_box_uv_g(bm, (cx_par, 0.39, 0.0), (0.24, 0.34, 2.0 * HALF_L), 0, UV_CONC_FORM, skip_bottom=True)
        # Galvanized steel VN bridge tubular railings (top rail Y=1.20, mid rail Y=0.88)
        rx = side * 10.08
        gc.bm_add_box_uv_g(bm, (rx, 1.20, 0.0), (0.09, 0.08, 2.0 * HALF_L), 0, UV_STEEL_GALV)
        gc.bm_add_box_uv_g(bm, (rx, 0.88, 0.0), (0.07, 0.06, 2.0 * HALF_L), 0, UV_STEEL_GALV)
        # Vertical galvanized steel railing stanchions every 3.775m (20 posts per side, offset from seams!)
        n_posts = 20
        for pi in range(n_posts):
            pz = -HALF_L + (pi + 0.5) * (2.0 * HALF_L / n_posts)
            gc.bm_add_box_uv_g(bm, (rx, 0.88, pz), (0.09, 0.68, 0.09), 0, UV_STEEL_GALV, skip_bottom=True)

    # 4. Four Galvanized Bridge Lamp Posts mounted on outer parapet (|X| = 10.05m, Z = +-18.875m)
    for side in (-1.0, 1.0):
        for lz in (-18.875, 18.875):
            bx = side * 10.05
            # Curved galvanized tubular pole rising from Y=0.56 to Y=8.10, arching 1.35m inward over outer lane
            pts = [
                (bx, 0.54, lz),
                (bx, 4.40, lz),
                (bx, 6.80, lz),
                (bx - side * 0.32, 7.65, lz),
                (bx - side * 0.95, 8.05, lz),
                (bx - side * 1.48, 8.12, lz),
            ]
            rads = [0.10, 0.085, 0.070, 0.058, 0.048, 0.040]
            gc.bm_add_tube_uv_g(bm, pts, rads, segs=8, mat_idx=0, uv_box=UV_STEEL_GALV, cap=True)
            # Cobra-head luminaire + warm glowing LED lens facing downward
            lx_head = bx - side * 1.62
            gc.bm_add_box_uv_g(bm, (lx_head, 8.14, lz), (0.58, 0.11, 0.30), 0, UV_STEEL_GALV)
            gc.bm_add_box_uv_g(bm, (lx_head, 8.075, lz), (0.44, 0.03, 0.22), 0, UV_LED_WARM)

    # 5. Twin Flared Concrete River Half-Piers at Z = -37.75m and Z = +37.75m down to Y = -16.0m!
    # Each half-pier spans 1.25m inward from the span seam so adjacent 75.5m modules mate seamlessly
    # into a 2.50m-thick monolithic double-column Vietnamese river pier with zero overlap!
    for end_sign in (-1.0, 1.0):
        z_seam = end_sign * HALF_L
        z_in = z_seam - end_sign * 1.25
        zc = 0.5 * (z_seam + z_in)
        dz = 1.25

        # Flared Hammerhead Pier Cap (Y = -4.25 .. -2.60m, X: -7.4 .. +7.4m)
        # Upper rectangular bearing shelf (Y = -3.35 .. -2.60)
        gc.bm_add_box_uv_g(bm, (0.0, -2.975, zc), (14.80, 0.75, dz), 0, UV_CONC_FORM)
        # Lower tapered flared haunch of pier cap (Y = -4.25 .. -3.35)
        gc.bm_add_box_uv_g(bm, (0.0, -3.80, zc), (12.60, 0.90, dz * 0.96), 0, UV_CONC_FORM)

        # Twin Flared River Columns at X = -4.5m and X = +4.5m extending smoothly down to Y = -16.0m
        for px in (-4.50, 4.50):
            # Elastomeric bridge bearing plinths under box girder
            gc.bm_add_box_uv_g(bm, (px, -2.56, zc), (1.40, 0.14, dz * 0.72), 0, UV_STEEL_GALV)
            # Upper flared shaft (Y = -8.5 .. -4.25)
            gc.bm_add_box_uv_g(bm, (px, -6.375, zc), (2.45, 4.25, dz * 0.94), 0, UV_CONC_FORM)
            # Mid submerged-zone widened shaft with angled cutwater shoulders (Y = -13.0 .. -8.5)
            gc.bm_add_box_uv_g(bm, (px, -10.75, zc), (2.95, 4.50, dz * 0.98), 0, UV_CONC_FORM)
            # Cutwater river-current nose cones on outer/inner flanks along X (Dong Nai river flows across bridge!)
            for c_dir in (-1.0, 1.0):
                gc.bm_add_box_uv_g(bm, (px + c_dir * 1.62, -11.40, zc), (0.44, 3.20, dz * 0.76), 0, UV_CONC_FORM)
            # Heavy river-bed pile cap footing (Y = -16.0 .. -13.0)
            gc.bm_add_box_uv_g(bm, (px, -14.50, zc), (3.85, 3.00, dz), 0, UV_CONC_FORM)

        # Concrete cross-tie strut uniting the twin columns above waterline (Y = -10.8 .. -9.4)
        gc.bm_add_box_uv_g(bm, (0.0, -10.10, zc), (6.40, 1.30, dz * 0.82), 0, UV_CONC_FORM)

    out_path = os.path.join(gc.LANDMARKS_DIR, "hero_bridge_dong_nai_module.glb")
    return gc.export_world_glb(
        "Hero_Bridge_DongNai_Module", bm, [m_arch], out_path,
        smooth=False, recalc_normals=False,
        orm_mat_map={"mat_vn_concrete_arch": "vn_concrete_arch_orm.png"},
    )


# ---------------------------------------------------------------------------
# 4. hero_gantry_qcvn.glb — 24.0m Wide Overhead Steel Truss QCVN Portal Gantry
#    Exact Span: X = -12.0 .. +12.0 | Bottom of Sign Boards & Beam strictly >= 6.30m!
#    Dual-Faced QCVN Boards:
#      -Z face: XA LO HA NOI - QL1A (Blue) + CAU DONG NAI / BIEN HOA - DA LAT (Green)
#      +Z face: CHAO MUNG DEN TINH DONG NAI (Blue/Gold Welcome Banner)
# ---------------------------------------------------------------------------
def build_gantry_qcvn():
    gc.clear_scene_safely()
    m_arch = make_arch_mat() # mat_idx = 0
    m_qcvn = make_qcvn_mat() # mat_idx = 1
    bm = bmesh.new()

    # Twin concrete roadside foundation plinths flush at Y = 0.0 .. 0.50m (|X| = 10.95 .. 12.00m)
    # Clear drivable width between plinths = 21.90m (X: -10.95 .. +10.95)!
    for side in (-1.0, 1.0):
        lx_in = side * 11.15
        lx_out = side * 11.88
        xc = side * 11.48
        gc.bm_add_box_uv_g(bm, (xc, 0.25, 0.0), (1.04, 0.50, 1.30), 0, UV_CONC_FORM, skip_bottom=True)

        # 4 vertical steel corner chord tubes per lattice leg (Y = 0.48 .. 8.15m)
        for x_col in (lx_in, lx_out):
            for z_col in (-0.36, 0.36):
                gc.bm_add_cyl_uv_g(bm, (x_col, 4.315, z_col), 0.085, 0.085, 7.67, axis_g="Y",
                                   segs=6, mat_idx=0, uv_box=UV_STEEL_GALV, cap_ends=False)

        # Horizontal tie rungs & zig-zag diagonal bracing up each leg
        leg_ys = (0.75, 2.50, 4.45, 6.45, 7.85)
        for i in range(len(leg_ys)):
            y = leg_ys[i]
            gc.bm_add_beam_g(bm, (lx_in, y, -0.36), (lx_out, y, -0.36), 0.07, 0, UV_STEEL_GALV)
            gc.bm_add_beam_g(bm, (lx_in, y,  0.36), (lx_out, y,  0.36), 0.07, 0, UV_STEEL_GALV)
            if i % 2 == 0 or i >= 3:
                gc.bm_add_beam_g(bm, (lx_in, y, -0.36), (lx_in,  y,  0.36), 0.065, 0, UV_STEEL_GALV)
                gc.bm_add_beam_g(bm, (lx_out, y, -0.36), (lx_out, y, 0.36), 0.065, 0, UV_STEEL_GALV)
            if i < len(leg_ys) - 1:
                y_next = leg_ys[i + 1]
                a, b = (lx_in, lx_out) if (i % 2 == 0) else (lx_out, lx_in)
                gc.bm_add_beam_g(bm, (a, y, -0.36), (b, y_next, -0.36), 0.06, 0, UV_STEEL_GALV)
                gc.bm_add_beam_g(bm, (b, y,  0.36), (a, y_next,  0.36), 0.06, 0, UV_STEEL_GALV)

    # Overhead Horizontal Steel Space-Truss Portal Beam (X: -11.88 .. +11.88, Y = 6.45 .. 7.85m!)
    # Bottom chord center at Y = 6.45m (lowest steel edge at Y = 6.37m -> strictly >= 6.20m!)
    for ty in (6.45, 7.85):
        for tz in (-0.36, 0.36):
            gc.bm_add_cyl_uv_g(bm, (0.0, ty, tz), 0.08, 0.08, 23.76, axis_g="X",
                               segs=6, mat_idx=0, uv_box=UV_STEEL_GALV, cap_ends=False)

    # Warren Truss Web Diagonals & Vertical Frames across the 22.3m clear span (8 authentic bays -> ~1,450 tris!)
    n_bays = 8
    x_start, x_end = -11.15, 11.15
    for bi in range(n_bays + 1):
        bx = x_start + (x_end - x_start) * (bi / n_bays)
        gc.bm_add_beam_g(bm, (bx, 6.45, -0.36), (bx, 7.85, -0.36), 0.065, 0, UV_STEEL_GALV)
        gc.bm_add_beam_g(bm, (bx, 6.45,  0.36), (bx, 7.85,  0.36), 0.065, 0, UV_STEEL_GALV)
        if bi % 2 == 0:
            gc.bm_add_beam_g(bm, (bx, 6.45, -0.36), (bx, 6.45, 0.36), 0.06, 0, UV_STEEL_GALV)
            gc.bm_add_beam_g(bm, (bx, 7.85, -0.36), (bx, 7.85, 0.36), 0.06, 0, UV_STEEL_GALV)
        if bi < n_bays:
            bx_n = x_start + (x_end - x_start) * ((bi + 1) / n_bays)
            y_a, y_b = (6.45, 7.85) if (bi % 2 == 0) else (7.85, 6.45)
            gc.bm_add_beam_g(bm, (bx, y_a, -0.36), (bx_n, y_b, -0.36), 0.055, 0, UV_STEEL_GALV)
            gc.bm_add_beam_g(bm, (bx, y_b,  0.36), (bx_n, y_a,  0.36), 0.055, 0, UV_STEEL_GALV)

    # Crisp QCVN 41:2019 Sign Boards (Bottom strictly at Y = 6.32m -> >= 6.20m clear!)
    # -Z Face: Left-of-driver (+X) Blue QL1A board + Right-of-driver (-X) Green Cau Dong Nai/Da Lat board
    # Galvanized steel backing & edges (mat_idx=0) + crisp outward QCVN face quad (mat_idx=1)!
    z_sign_neg = -0.48
    for cx, bw, uv_panel in ((4.30, 7.60, UV_QCVN_XALOHANOI), (-4.30, 7.60, UV_QCVN_CAUDONGNAI)):
        gc.bm_add_box_uv_g(bm, (cx, 7.42, z_sign_neg), (bw, 2.20, 0.08), 0, UV_STEEL_GALV)
        hw = bw * 0.5
        # Outward -Z face (viewer at -Z sees left=+X, right=-X)
        gc.bm_add_quad_g(
            bm,
            (cx + hw, 6.32, z_sign_neg - 0.045),
            (cx - hw, 6.32, z_sign_neg - 0.045),
            (cx - hw, 8.52, z_sign_neg - 0.045),
            (cx + hw, 8.52, z_sign_neg - 0.045),
            uv_panel, 1,
        )
    # +Z Face: Single grand wide Dong Nai Welcome Banner (17.2m W x 2.2m H, bottom Y = 6.32m!)
    z_sign_pos = +0.48
    gc.bm_add_box_uv_g(bm, (0.0, 7.42, z_sign_pos), (17.20, 2.20, 0.08), 0, UV_STEEL_GALV)
    gc.bm_add_quad_g(
        bm,
        (-8.60, 6.32, z_sign_pos + 0.045),
        ( 8.60, 6.32, z_sign_pos + 0.045),
        ( 8.60, 8.52, z_sign_pos + 0.045),
        (-8.60, 8.52, z_sign_pos + 0.045),
        UV_QCVN_WELCOME, 1,
    )

    # Overhead floodlight brackets mounted cleanly ABOVE the Y=8.52m sign top (zero text occlusion!)
    for sx in (-6.0, 0.0, 6.0):
        for sz_dir in (-1.0, 1.0):
            gc.bm_add_beam_g(bm, (sx, 8.68, sz_dir * 0.42), (sx, 8.78, sz_dir * 1.18), 0.05, 0, UV_STEEL_GALV)
            gc.bm_add_box_uv_g(bm, (sx, 8.72, sz_dir * 1.22), (0.42, 0.10, 0.22), 0, UV_LED_WARM)

    out_path = os.path.join(gc.LANDMARKS_DIR, "hero_gantry_qcvn.glb")
    return gc.export_world_glb(
        "Hero_Gantry_QCVN", bm, [m_arch, m_qcvn], out_path,
        smooth=False, recalc_normals=False,
        orm_mat_map={"mat_vn_concrete_arch": "vn_concrete_arch_orm.png"},
    )


def build_all_landmarks():
    results = [
        build_bxmd_moi_terminal(),
        build_vn_gas_station(),
        build_bridge_dong_nai_module(),
        build_gantry_qcvn(),
    ]
    print("[LANDMARKS] All 4 Hero Vietnamese POI GLBs exported cleanly.")
    return results


if __name__ == "__main__":
    build_all_landmarks()
