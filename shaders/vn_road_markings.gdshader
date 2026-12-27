shader_type spatial;
render_mode diffuse_burley, specular_schlick_ggx;

// Weathered QCVN Thermoplastic Road Paint Shader (v0.1.28 — Forward Mobile Metal/Vulkan safe)
// Zero extra textures (+0 VRAM), zero UV/tangent dependency (road marking meshes pass UV=0
// and with_tangents=false): computes world-space XZ sampling to blend tire-wear chipping,
// asphalt aggregate grit bleed-through, rain-gloss transition, and retro-reflective night glow.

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

	float wear_raw = clamp((rp.b - 0.72) * 3.4, 0.0, 1.0);
	float patch_mod = mix(0.93, 1.00, rp.g);
	float near_grit = 1.0 - smoothstep(18.0, 65.0, view_dist);

	float grit_bleed = 0.03;
	float micro_grain = 1.0;
	if (quality_tier >= 1) {
		vec3 grit_n = texture(asphalt_normal_tex, uv_grit).rgb;
		float grit_tooth = clamp(length(grit_n.xy - 0.5) * 2.2, 0.0, 1.0);
		grit_bleed = grit_tooth * 0.11 * (0.42 + 0.58 * (1.0 - wear_raw)) * (0.35 + 0.65 * near_grit);
		float grain_sig = clamp(0.5 + (grit_n.r - 0.5) * 0.85 + (grit_n.g - 0.5) * 0.60, 0.0, 1.0);
		micro_grain = mix(1.0, mix(0.94, 1.03, grain_sig), near_grit);
	}

	// Subtle tire-wear chipping & asphalt grit bleed-through [0.84..1.00]
	float paint_coverage = clamp(mix(0.87, 1.00, wear_raw) * patch_mod - grit_bleed, 0.84, 1.00);
	vec3 bitumen_under = vec3(0.20, 0.21, 0.22);
	vec3 alb = mix(bitumen_under, COLOR.rgb, paint_coverage) * micro_grain;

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
	EMISSION = alb * 0.16 * n_clamped;
}
