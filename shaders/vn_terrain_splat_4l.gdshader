shader_type spatial;
render_mode diffuse_burley, specular_schlick_ggx;

// Vietnamese 4-Layer DEM Terrain Splat Shader (v0.2.24 Forward Mobile Tiered Overhaul)
// Forward Mobile Vulkan/Metal safe (+0 Draw Calls, +0 extra VRAM; reuses res://assets/textures/world/*):
//   COLOR.r = red laterite dirt (dat do bazan)
//   COLOR.g = natural tropical Vietnamese grass (calibrated for Poly Haven photo grass under AgX)
//   COLOR.b = highland granite rock cliff
//   COLOR.a = clean urban concrete/asphalt lots & road shoulders (12 m slab lot grid)
// Upgrades: 8x anisotropic filtering, non-periodic 2D value-noise fBm breakup (+0 taps),
// 1-step rotated macro anti-tiling on Medium (quality_tier == 1, +2 taps only),
// slope-adaptive diagonal UV projection on 30-50 deg mountain walls (0 taps on flat plains),
// ALU highland forest-floor canopy dapple & humus darkening (0 lowland regression),
// pure-ALU Height-Based Splat Blending (depth = 0.14), and Bi-LED night cutoff reception.

global uniform vec3 bsvn_hl_pos;
global uniform vec3 bsvn_hl_fwd;
global uniform vec3 bsvn_hl_right;
global uniform vec4 bsvn_hl_params;

uniform sampler2D dirt_albedo : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D grass_albedo : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D rock_albedo : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D shoulder_albedo : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D detail_normal : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D rock_normal : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;

uniform float wetness = 0.0;
uniform int quality_tier = 2;
uniform float ground_uv_scale = 0.085;
uniform float rock_uv_scale = 0.14;
uniform float shoulder_uv_scale = 0.17;
uniform vec3 world_origin_offset = vec3(0.0);

varying vec3 v_world_pos;
varying vec3 v_scene_pos;
varying vec3 v_world_normal;

float hash21(vec2 p) {
	vec2 q = fract(mod(p, 2048.0) * vec2(0.1031, 0.1030));
	q += dot(q, q.yx + vec2(33.33));
	return fract((q.x + q.y) * q.x);
}

float vnoise2(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	vec2 u = f * f * (3.0 - 2.0 * f);
	float a = hash21(i);
	float b = hash21(i + vec2(1.0, 0.0));
	float c = hash21(i + vec2(0.0, 1.0));
	float d = hash21(i + vec2(1.0, 1.0));
	return mix(mix(a, b, u.x), mix(c, d, u.x), u.y);
}

float fbm2(vec2 p) {
	float v = 0.56 * vnoise2(p);
	v += 0.30 * vnoise2(p * 2.07 + vec2(13.7, 29.3));
	v += 0.14 * vnoise2(p * 4.19 + vec2(41.1, 7.9));
	return v;
}

vec3 eval_biled_cutoff(vec3 scene_pos, vec3 surf_alb, float surf_gain) {
	if (bsvn_hl_params.w < 0.5) {
		return vec3(0.0);
	}
	vec3 to_p = scene_pos - bsvn_hl_pos;
	float fwd_d = dot(to_p, bsvn_hl_fwd);
	if (fwd_d < 1.2 || fwd_d > bsvn_hl_params.z) {
		return vec3(0.0);
	}
	float lat_d = dot(to_p, bsvn_hl_right);
	float up_d = to_p.y;
	float hi = clamp(bsvn_hl_params.y, 0.0, 1.0);
	float half_w = mix(0.42, 0.52, hi) * fwd_d + 1.65;
	float lat_mask = 1.0 - smoothstep(half_w * 0.72, half_w, abs(lat_d));
	float step_up = smoothstep(0.0, 2.2, lat_d) * min(lat_d * 0.16, fwd_d * 0.042);
	float cut_low = -0.022 * fwd_d - 0.08 + step_up;
	float cut_high = 0.075 * fwd_d + 1.2;
	float cut_y = mix(cut_low, cut_high, hi);
	float cut_err = up_d - cut_y;
	float below_cut = 1.0 - smoothstep(-0.18, 0.16, cut_err);
	float right_reach = smoothstep(0.0, 3.0, lat_d) * 14.0;
	float dist_cut_low = 1.0 - smoothstep(38.0, 52.0 + right_reach, fwd_d);
	float dist_cut_high = 1.0 - smoothstep(82.0, 122.0, fwd_d);
	float dist_mask = mix(dist_cut_low, dist_cut_high, hi);
	float near_fade = smoothstep(1.2, 4.5, fwd_d);
	float atten = mix(1.0 / (1.0 + 0.00045 * fwd_d * fwd_d), 1.0 / (1.0 + 0.00018 * fwd_d * fwd_d), hi);
	float fringe_band = (1.0 - smoothstep(0.0, 0.24, abs(cut_err))) * (1.0 - hi) * smoothstep(18.0, 48.0, fwd_d) * (1.0 - smoothstep(46.0, 58.0, fwd_d));
	float boost = mix(1.65, 2.20, hi);
	vec3 beam_col = vec3(1.0, 0.985, 0.94) * boost + vec3(0.55, 0.72, 1.0) * (fringe_band * 0.24);
	return surf_alb * beam_col * (bsvn_hl_params.x * lat_mask * below_cut * dist_mask * near_fade * atten * surf_gain);
}

void vertex() {
	v_scene_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_world_pos = v_scene_pos + world_origin_offset;
	vec3 wn = (MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz;
	v_world_normal = (dot(wn, wn) > 1e-6) ? normalize(wn) : vec3(0.0, 1.0, 0.0);
}

void fragment() {
	// Normalize 4-layer vertex splat weights safely
	vec4 w_raw = max(COLOR, vec4(0.0));
	float w_sum = max(w_raw.r + w_raw.g + w_raw.b + w_raw.a, 0.001);
	vec4 w = w_raw / w_sum;

	// World-space planar XZ UVs for ground/shoulder and slope-aligned UVs for rock cliffs
	vec2 uv_ground = v_world_pos.xz * ground_uv_scale;
	vec2 uv_rock = vec2((v_world_pos.x + v_world_pos.z) * 0.70710678 * rock_uv_scale, v_world_pos.y * rock_uv_scale);
	vec2 uv_shoulder = v_world_pos.xz * shoulder_uv_scale;

	vec3 dirt_col = texture(dirt_albedo, uv_ground * 1.15).rgb;
	vec3 grass_col = texture(grass_albedo, uv_ground).rgb;
	vec3 rock_col = texture(rock_albedo, uv_rock).rgb;
	vec3 shoulder_col = texture(shoulder_albedo, uv_shoulder).rgb * vec3(0.86, 0.87, 0.88);

	float view_dist = length(VERTEX);
	mat2 rot_a = mat2(vec2(0.866025, -0.5), vec2(0.5, 0.866025));
	mat2 rot_b = mat2(vec2(0.544639, 0.838671), vec2(-0.838671, 0.544639));

	// Full 4-layer dual-scale rotated anti-tiling on High (tier >= 2);
	// 1-step rotated macro anti-tiling on grass & dirt (+2 taps) + non-periodic fBm on Medium (tier == 1)
	if (quality_tier >= 2) {
		float far_blend = smoothstep(26.0, 155.0, view_dist);

		vec2 grass_uv1 = rot_a * uv_ground * 0.27 + vec2(0.29, 0.61);
		vec2 grass_uv2 = rot_b * uv_ground * 0.092 + vec2(0.73, 0.17);
		vec3 grass_m1 = texture(grass_albedo, grass_uv1).rgb;
		vec3 grass_m2 = texture(grass_albedo, grass_uv2, 1.5).rgb;
		vec3 grass_macro = mix(grass_m1, grass_m2, mix(0.44, 0.60, far_blend));
		grass_col = mix(grass_col, grass_macro, mix(0.36, 0.78, far_blend));

		vec2 dirt_uv_m = rot_b * uv_ground * 0.31 + vec2(0.41, 0.23);
		vec3 dirt_macro = texture(dirt_albedo, dirt_uv_m, 1.0).rgb;
		dirt_col = mix(dirt_col, dirt_macro, mix(0.32, 0.58, far_blend));

		vec2 rock_uv_m = rot_a * uv_rock * 0.34 + vec2(0.17, 0.53);
		vec3 rock_macro = texture(rock_albedo, rock_uv_m, 1.0).rgb;
		rock_col = mix(rock_col, rock_macro, mix(0.30, 0.56, far_blend));

		vec2 sh_uv_m = rot_b * uv_shoulder * 0.29 + vec2(0.53, 0.37);
		vec3 sh_macro = texture(shoulder_albedo, sh_uv_m, 2.0).rgb * vec3(0.86, 0.87, 0.88);
		shoulder_col = mix(shoulder_col, sh_macro, mix(0.28, 0.55, far_blend));
	} else if (quality_tier == 1) {
		float far_blend = smoothstep(28.0, 155.0, view_dist);
		vec2 grass_uv_m = rot_a * uv_ground * 0.29 + vec2(0.29, 0.61);
		vec3 grass_macro = texture(grass_albedo, grass_uv_m, 0.8).rgb;
		grass_col = mix(grass_col, grass_macro, mix(0.34, 0.74, far_blend));

		vec2 dirt_uv_m = rot_a * uv_ground * 0.29 + vec2(0.41, 0.23);
		vec3 dirt_macro = texture(dirt_albedo, dirt_uv_m, 0.8).rgb;
		dirt_col = mix(dirt_col, dirt_macro, mix(0.30, 0.58, far_blend));

		float brk = fbm2(v_world_pos.xz * 0.032 + vec2(7.3, 19.1));
		rock_col *= mix(1.0, mix(0.92, 1.08, brk), mix(0.28, 0.58, far_blend));
		shoulder_col *= mix(1.0, mix(0.96, 1.04, brk), mix(0.25, 0.50, far_blend));
	}

	// Slope-Adaptive UV Projection: eliminates texel stretching on 30-50 deg mountain cliffs/ravines
	// (strictly 0 extra texture taps on flat plains where slope_t <= 0.01)
	float slope_f = clamp(1.0 - abs(v_world_normal.y), 0.0, 1.0);
	float slope_t = smoothstep(0.20, 0.52, slope_f);
	if (slope_t > 0.01) {
		vec2 uv_slope = vec2((v_world_pos.x + v_world_pos.z) * 0.70710678, v_world_pos.y) * ground_uv_scale * 1.15;
		dirt_col = mix(dirt_col, texture(dirt_albedo, uv_slope).rgb, slope_t);
		grass_col = mix(grass_col, texture(grass_albedo, uv_slope).rgb, slope_t);
	}

	// Non-periodic multi-scale world-space tonal & roughness swells (30m..400m, pure ALU +0 taps)
	float macro_lo = vnoise2(v_world_pos.xz * 0.0085 + vec2(3.1, 7.4));
	float macro_mid = fbm2(v_world_pos.xz * 0.028 + vec2(19.2, 5.7));
	float m_elev = vnoise2(vec2(v_world_pos.y * 0.14, (v_world_pos.x - v_world_pos.z) * 0.015)) * 2.0 - 1.0;
	float macro_field = clamp(0.42 * macro_lo + 0.58 * macro_mid, 0.0, 1.0);
	float macro_mod = mix(0.88, 1.11, macro_field);

	// Natural tropical olive-moss calibration compatible with Poly Haven photo grass under AgX
	grass_col *= vec3(0.85, 0.89, 0.75);
	grass_col *= vec3(1.0 + 0.048 * (macro_lo - 0.5), 1.0 + 0.030 * (macro_mid - 0.5), 1.0 - 0.034 * (macro_lo - 0.5));

	// Pure-ALU non-periodic domain-warped 6..20 m organic grass patches (+0 taps)
	vec2 wp_xz = v_world_pos.xz;
	vec2 warp = vec2(
		vnoise2(wp_xz * 0.065 + vec2(11.3, 4.7)) - 0.5,
		vnoise2(wp_xz * 0.065 + vec2(27.9, 18.1)) - 0.5
	) * 5.2;
	vec2 p_warp = wp_xz + warp;
	float highland_f = smoothstep(42.0, 95.0, v_world_pos.y);
	float steep_f = smoothstep(0.14, 0.44, slope_f);

	float dry_n = fbm2(p_warp * 0.115 + vec2(5.4, 21.8));
	float dry_patch = smoothstep(0.48, 0.78, dry_n) * mix(0.36, 0.16, highland_f);
	float bare_n = fbm2(p_warp * 0.145 + vec2(37.2, 13.6));
	float bare_earth_patch = smoothstep(0.56, 0.84, bare_n) * 0.26;

	// Sun-parched golden-straw patches preserving blade micro-contrast + worn laterite earth bleed
	float grass_luma = dot(grass_col, vec3(0.299, 0.587, 0.114));
	float blade_detail = mix(0.68, 1.32, clamp(grass_luma * 8.5, 0.0, 1.0));
	vec3 straw_col = vec3(0.145, 0.118, 0.048) * blade_detail;
	grass_col = mix(grass_col, straw_col, dry_patch);
	vec3 worn_earth = mix(dirt_col * 0.72, vec3(0.125, 0.102, 0.060), 0.45);
	grass_col = mix(grass_col, worn_earth, bare_earth_patch);

	dirt_col *= vec3(1.0 + 0.045 * (macro_mid - 0.5), 1.0 + 0.022 * (macro_lo - 0.5), 1.0 - 0.032 * (macro_mid - 0.5));
	rock_col *= vec3(1.0 + 0.052 * m_elev, 1.0 + 0.026 * m_elev - 0.018 * (macro_lo - 0.5), 1.0 - 0.032 * m_elev);

	// Subtle 12 m Vietnamese urban concrete lot slab & expansion-joint grid modulation (faded far to prevent moire)
	vec2 lot_coord = v_world_pos.xz / 12.0;
	vec2 lot_f = abs(fract(lot_coord + 0.5) - 0.5);
	float lot_near_w = 1.0 - smoothstep(45.0, 185.0, view_dist);
	float lot_seam = 1.0 - (smoothstep(0.465, 0.50, lot_f.x) + smoothstep(0.465, 0.50, lot_f.y)) * 0.060 * lot_near_w;
	float lot_hash = hash21(floor(lot_coord));
	float lot_mod = mix(0.96, 1.04, lot_hash) * lot_seam;
	shoulder_col *= vec3(1.0 + 0.018 * (macro_mid - 0.5), 1.0 + 0.014 * (macro_lo - 0.5), 1.0 - 0.012 * (macro_lo - 0.5)) * lot_mod;

	// Height-Based Splat Blending (depth = 0.14, pure-ALU non-periodic micro-height, +0 taps)
	float micro_n = vnoise2(v_world_pos.xz * 0.72 + vec2(3.7, 9.1));
	float blade_n = vnoise2(v_world_pos.xz * 1.45 + vec2(17.3, 5.2));
	float rock_n = vnoise2(vec2((v_world_pos.x - v_world_pos.z) * 0.42, v_world_pos.y * 0.85));
	float h_dirt = clamp(dot(dirt_col, vec3(0.55, 0.30, 0.15)) * 1.45 + 0.12 * micro_n, 0.0, 0.55);
	float h_grass = clamp((grass_col.g * 1.65 - grass_col.r * 0.45) + 0.15 * blade_n, 0.0, 0.55);
	float h_rock = clamp(dot(rock_col, vec3(0.35, 0.35, 0.30)) * 1.55 + 0.18 * rock_n, 0.0, 0.55);
	float h_shoulder = clamp(dot(shoulder_col, vec3(0.33)) * 1.25 + 0.08 * micro_n, 0.0, 0.55);
	vec4 h_gate = smoothstep(vec4(0.0), vec4(0.06), w);
	vec4 wh = w + vec4(h_dirt, h_grass, h_rock, h_shoulder) * h_gate;
	float ma = max(max(wh.r, wh.g), max(wh.b, wh.a)) - 0.14;
	vec4 hw = max(wh - vec4(ma), vec4(0.0));
	w = hw / max(hw.r + hw.g + hw.b + hw.a, 0.001);

	vec3 alb = (dirt_col * w.r + grass_col * w.g + rock_col * w.b + shoulder_col * w.a) * macro_mod;

	// ALU Highland Forest-Floor Darkening & Canopy Sun-Dapple (12..34 m, +0 taps, 0 lowland regression)
	float canopy_dapple = fbm2(v_world_pos.xz * 0.048 + vec2(61.3, 19.7));
	float forest_floor_mask = w.g * clamp(highland_f + steep_f * 0.65, 0.0, 1.0);
	float forest_floor_shade = mix(1.0, mix(0.62, 0.86, canopy_dapple), forest_floor_mask);
	vec3 humus_tint = mix(vec3(1.0), vec3(0.92, 0.96, 0.84), forest_floor_mask * 0.65);
	alb *= forest_floor_shade * humus_tint;

	// Pure-ALU Distant Highland Forest Canopy Macro Relief (16..42 m crown billows vs shadow troughs, +0 taps)
	float dist_canopy_w = smoothstep(55.0, 115.0, v_world_pos.y) * smoothstep(90.0, 320.0, view_dist) * w.g;
	float dist_ridge_rough = 0.0;
	if (dist_canopy_w > 0.005 && w.g > 0.30) {
		vec2 c_p = v_world_pos.xz * 0.036 + vec2(v_world_pos.y * 0.014, -v_world_pos.y * 0.011);
		float c_n0 = 0.65 * fbm2(c_p + vec2(17.4, 31.2)) + 0.35 * vnoise2(c_p * 0.58 + vec2(3.9, 11.7));
		float c_n1 = 0.65 * fbm2(c_p + vec2(17.62, 31.02)) + 0.35 * vnoise2((c_p + vec2(0.22, -0.18)) * 0.58 + vec2(3.9, 11.7));
		float c_relief = clamp((c_n0 - c_n1) * 2.4 + 0.5, 0.0, 1.0);
		float crown_lit = smoothstep(0.28, 0.76, mix(c_n0, c_relief, 0.45));
		vec3 canopy_mod = mix(vec3(0.64, 0.70, 0.62), vec3(1.10, 1.08, 0.96), crown_lit);
		alb *= mix(vec3(1.0), canopy_mod, dist_canopy_w);
		dist_ridge_rough = dist_canopy_w;
	}

	// Dynamic rain darkening without black crush under AgX
	float w_clamped = clamp(wetness, 0.0, 1.0);
	float wet_absorb = clamp(0.62 + 0.34 * w.r + 0.28 * w.b + 0.32 * w.a, 0.0, 1.0);
	alb *= mix(1.0, 0.72, w_clamped * wet_absorb);

	// Matte dry roughness in [0.82..0.93] (+ gentle lift up to 0.95 on distant forested ridges), dampened under rain
	float base_dry_rough = w.r * 0.89 + w.g * 0.91 + w.b * 0.84 + w.a * 0.85;
	float rough_breakup = (macro_field - 0.5) * 0.056 + (dry_patch * 0.03 + bare_earth_patch * 0.02) * w.g + m_elev * 0.014 * w.b;
	float dry_rough = mix(clamp(base_dry_rough + rough_breakup, 0.82, 0.93), 0.95, dist_ridge_rough * 0.65);
	float wet_rough_factor = clamp(0.45 + 0.40 * w.b + 0.32 * w.a + 0.24 * w.r, 0.0, 1.0);
	float final_rough = mix(dry_rough, 0.38, w_clamped * wet_rough_factor);

	ALBEDO = alb;
	METALLIC = 0.0;
	ROUGHNESS = final_rough;
	// Matte dry specular (0.16) prevents silvery grazing washout on grass and earth
	SPECULAR = mix(0.16, 0.48, w_clamped * (0.65 + 0.35 * w.a));
	EMISSION = eval_biled_cutoff(v_scene_pos, alb, 0.72);

	// Micro-relief normals (High: detail + rock; Medium: single crisp detail tap, saves 1 tap)
	if (quality_tier >= 2) {
		vec3 n_detail = texture(detail_normal, uv_ground * 1.45).rgb;
		float detail_far_fade = smoothstep(45.0, 165.0, view_dist);
		n_detail = mix(n_detail, vec3(0.5, 0.5, 1.0), detail_far_fade * 0.74);
		vec3 n_rock = texture(rock_normal, uv_rock).rgb;
		NORMAL_MAP = mix(n_detail, n_rock, w.b);
		NORMAL_MAP_DEPTH = clamp(mix(0.50, 0.85, w.b), 0.50, 0.85);
	} else if (quality_tier == 1) {
		vec3 n_detail = texture(detail_normal, uv_ground * 1.45).rgb;
		float detail_far_fade = smoothstep(38.0, 135.0, view_dist);
		NORMAL_MAP = mix(n_detail, vec3(0.5, 0.5, 1.0), detail_far_fade * 0.82);
		NORMAL_MAP_DEPTH = clamp(mix(0.48, 0.72, w.b), 0.48, 0.72);
	} else {
		NORMAL_MAP = vec3(0.5, 0.5, 1.0);
		NORMAL_MAP_DEPTH = 0.0;
	}
}
