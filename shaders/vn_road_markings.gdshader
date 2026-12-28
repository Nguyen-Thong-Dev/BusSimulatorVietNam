shader_type spatial;
render_mode diffuse_burley, specular_schlick_ggx;

// Weathered QCVN Thermoplastic Road Paint Shader (v0.2.10 — Forward Mobile Metal/Vulkan safe)
// Zero extra textures (+0 VRAM), zero UV/tangent dependency (road marking meshes pass UV=0
// and with_tangents=false): computes world-space XZ sampling to blend dusty ivory paint tone,
// organic multi-scale tire-wear chipping, asphalt aggregate grit bleed-through, rain-gloss
// transition, and crisp retro-reflective night glow.

uniform sampler2D asphalt_normal_tex : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D rough_puddle_tex : filter_linear_mipmap, repeat_enable;
uniform float wetness = 0.0;
uniform float night_factor = 0.0;
uniform int quality_tier = 2;
uniform vec3 world_origin_offset = vec3(0.0);

varying vec3 v_world_pos;

void vertex() {
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz + world_origin_offset;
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

	// Broad organic tire-wear chipping & asphalt grit bleed-through [0.72..0.94]
	float paint_coverage = clamp(mix(0.76, 0.95, wear_blend) * patch_mod - grit_bleed, 0.72, 0.94);
	vec3 bitumen_under = vec3(0.20, 0.21, 0.22);
	vec3 alb = mix(bitumen_under, base_paint, paint_coverage) * micro_grain;

	// Wet darkening when road paint is rain-soaked
	alb *= mix(1.0, 0.80, w_clamped);

	// Physical matte dry thermoplastic [0.64..0.76] -> glossy wet [0.14..0.24]
	float r_var = clamp((rp.r - 0.75) / 0.18, 0.0, 1.0);
	float dry_rough = mix(0.64, 0.76, r_var);
	float wet_rough = mix(0.14, 0.24, r_var);
	float final_rough = mix(dry_rough, wet_rough, w_clamped);

	ALBEDO = alb;
	METALLIC = 0.0;
	ROUGHNESS = final_rough;
	SPECULAR = mix(0.30, 0.68, w_clamped);

	// Crisp retro-reflective glass-bead night glow under bus Bi-LED headlights
	EMISSION = alb * 0.19 * n_clamped;
}
