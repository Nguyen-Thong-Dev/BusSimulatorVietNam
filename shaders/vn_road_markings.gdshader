shader_type spatial;
render_mode diffuse_burley, specular_schlick_ggx;

// Weathered QCVN Thermoplastic Road Paint Shader (v0.2.23 Rev 6.6 — Forward Mobile Metal/Vulkan safe)
// Zero extra textures (+0 VRAM), zero UV/tangent dependency (road marking meshes pass UV=0
// and with_tangents=false): computes world-space XZ sampling to blend dusty ivory paint tone,
// organic multi-scale tire-crossing wear & peeling [0.64..0.94], asphalt aggregate grit bleed-through,
// 8x anisotropic filtering, rain-gloss transition, retro-reflective glass-bead night glow,
// and analytical Forward Mobile Bi-LED cutoff reception (floating-origin rebase immune).

global uniform vec3 bsvn_hl_pos;
global uniform vec3 bsvn_hl_fwd;
global uniform vec3 bsvn_hl_right;
global uniform vec4 bsvn_hl_params;

uniform sampler2D asphalt_normal_tex : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D rough_puddle_tex : filter_linear_mipmap_anisotropic, repeat_enable;
uniform float wetness = 0.0;
uniform float night_factor = 0.0;
uniform int quality_tier = 2;
uniform vec3 world_origin_offset = vec3(0.0);

varying vec3 v_world_pos;
varying vec3 v_scene_pos;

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
}

void fragment() {
	float w_clamped = clamp(wetness, 0.0, 1.0);
	float n_clamped = clamp(night_factor, 0.0, 1.0);
	float view_dist = length(VERTEX);

	vec2 uv_macro = v_world_pos.xz * 0.28;
	vec2 uv_grit = v_world_pos.xz * 1.45;
	vec3 rp = texture(rough_puddle_tex, uv_macro).rgb;

	// Multi-scale world-space ALU wear modulation combined with texture wear (0 extra taps)
	float w_n1 = sin(v_world_pos.x * 0.37 + v_world_pos.z * 0.29);
	float w_n2 = cos(v_world_pos.x * 0.19 - v_world_pos.z * 0.43 + w_n1 * 1.15);
	float w_n3 = sin(v_world_pos.x * 1.13 - v_world_pos.z * 0.89 + w_n2 * 0.95);
	float macro_wear = clamp(0.5 + 0.24 * (w_n1 * w_n2) + 0.16 * w_n2 + 0.12 * w_n3, 0.0, 1.0);

	float wear_raw = clamp((rp.b - 0.72) * 3.4, 0.0, 1.0);
	float wear_blend = mix(wear_raw, macro_wear, 0.48);
	float patch_mod = mix(0.86, 1.00, mix(rp.g, macro_wear, 0.35));
	float near_grit = 1.0 - smoothstep(18.0, 65.0, view_dist);

	float grit_bleed = 0.04;
	float micro_grain = 1.0;
	if (quality_tier >= 1) {
		vec3 grit_n = texture(asphalt_normal_tex, uv_grit).rgb;
		float grit_tooth = clamp(length(grit_n.xy - 0.5) * 2.2, 0.0, 1.0);
		grit_bleed = grit_tooth * 0.15 * (0.40 + 0.60 * (1.0 - wear_blend)) * (0.40 + 0.60 * near_grit);
		float grain_sig = clamp(0.5 + (grit_n.r - 0.5) * 0.85 + (grit_n.g - 0.5) * 0.60, 0.0, 1.0);
		micro_grain = mix(1.0, mix(0.93, 1.03, grain_sig), near_grit);
	}

	// Dusty weathered ivory on white markings (~0.82-0.87) while preserving QCVN yellow lines cleanly
	float c_max = max(COLOR.r, max(COLOR.g, COLOR.b));
	float c_min = min(COLOR.r, min(COLOR.g, COLOR.b));
	float c_sat = (c_max - c_min) / max(c_max, 0.001);
	float is_white_paint = 1.0 - smoothstep(0.14, 0.36, c_sat);
	vec3 paint_tint = mix(vec3(0.86, 0.85, 0.83), vec3(0.84, 0.83, 0.80), is_white_paint);
	vec3 base_paint = COLOR.rgb * paint_tint;

	// Broad organic tire-crossing paint wear, peeling & asphalt grit bleed-through [0.64..0.94]
	float scuff_a = sin(v_world_pos.x * 2.15 + v_world_pos.z * 1.73 + w_n2 * 1.4);
	float scuff_b = cos(v_world_pos.x * 3.85 - v_world_pos.z * 3.21 + scuff_a * 0.85);
	float peel_field = clamp(0.5 + 0.30 * scuff_a + 0.20 * scuff_b, 0.0, 1.0);
	float tire_peel = smoothstep(0.56, 0.88, peel_field) * (0.35 + 0.65 * (1.0 - wear_blend)) * 0.14 * (0.45 + 0.55 * near_grit);
	float paint_coverage = clamp(mix(0.74, 0.95, wear_blend) * patch_mod - grit_bleed - tire_peel, 0.64, 0.94);
	vec3 bitumen_under = vec3(0.18, 0.19, 0.20);
	vec3 alb = mix(bitumen_under, base_paint, paint_coverage) * micro_grain;

	// Wet darkening when road paint is rain-soaked
	alb *= mix(1.0, 0.78, w_clamped);

	// Physical matte dry thermoplastic [0.64..0.76] -> glossy wet [0.14..0.24]
	float r_var = clamp((rp.r - 0.75) / 0.18, 0.0, 1.0);
	float dry_rough = mix(0.64, 0.76, r_var);
	float wet_rough = mix(0.14, 0.24, r_var);
	float final_rough = mix(dry_rough, wet_rough, w_clamped);

	ALBEDO = alb;
	METALLIC = 0.0;
	ROUGHNESS = final_rough;
	SPECULAR = mix(0.30, 0.68, w_clamped);

	// Crisp retro-reflective glass-bead night glow + boosted sparkle inside Bi-LED headlight cutoff
	vec3 biled_e = eval_biled_cutoff(v_scene_pos, min(alb, vec3(0.58)), 0.62);
	float biled_lum = dot(biled_e, vec3(0.333));
	float bead_sparkle = 0.82 + 0.18 * sin(v_world_pos.x * 19.3 + v_world_pos.z * 23.7);
	vec3 retro_boost = alb * (0.28 * bead_sparkle * paint_coverage) * clamp(biled_lum * 3.5, 0.0, 1.0);
	EMISSION = alb * 0.19 * n_clamped + biled_e + retro_boost;
}
