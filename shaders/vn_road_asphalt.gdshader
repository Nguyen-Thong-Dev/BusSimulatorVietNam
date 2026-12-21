shader_type spatial;
render_mode diffuse_burley, specular_schlick_ggx;

// Vietnamese Highway Asphalt & Terminal Concrete Apron Shader (v0.1.7)
// Forward Mobile Vulkan/Metal safe: dual-scale anti-tiling, crisp concrete bay preservation,
// aggregate Normal Map, and dynamic rain wetness with reflective mirror puddles.

uniform sampler2D albedo_tex : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D normal_tex : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D rough_puddle_tex : filter_linear_mipmap, repeat_enable;
uniform float is_concrete_yard = 0.0;
uniform float wetness = 0.0;
uniform int quality_tier = 2;
uniform float normal_strength = 0.85;
uniform float macro_scale = 0.17;

void fragment() {
	vec3 alb_primary = texture(albedo_tex, UV).rgb;
	vec3 rp = texture(rough_puddle_tex, UV).rgb;
	vec3 alb = alb_primary;

	if (is_concrete_yard < 0.5) {
		// Highway & mountain-pass asphalt: dual-scale rotated macro anti-tiling + broad wear
		if (quality_tier >= 1) {
			vec2 macro_uv = mat2(vec2(0.866, -0.5), vec2(0.5, 0.866)) * UV * macro_scale + vec2(0.37, 0.71);
			vec3 alb_macro = texture(albedo_tex, macro_uv).rgb;
			float macro_wear = texture(rough_puddle_tex, macro_uv * 0.73 + vec2(0.11, 0.29)).b;
			float wear_mod = mix(0.90, 1.07, clamp((macro_wear - 0.76) * 4.16, 0.0, 1.0));
			alb = mix(alb_primary, alb_macro, 0.26) * wear_mod;
		}
	} else {
		// Terminal concrete apron: preserve crisp orthogonal slab expansion joints; smooth patina only
		if (quality_tier >= 1) {
			float yard_patina = texture(rough_puddle_tex, UV * 0.23 + vec2(0.13, 0.47)).b;
			float patina_mod = mix(0.91, 1.06, clamp((yard_patina - 0.76) * 4.16, 0.0, 1.0));
			alb = alb_primary * patina_mod;
		}
	}

	// Preserve vertex tint (wheel-track wear & pothole darkening from RoadBuilder)
	alb *= COLOR.rgb;

	// Dynamic wetness & organic multi-meter puddle pools
	float w_clamped = clamp(wetness, 0.0, 1.0);
	float puddle_w = 0.0;
	if (w_clamped > 0.001) {
		if (quality_tier >= 1) {
			float puddle_raw = texture(rough_puddle_tex, UV * 0.28 + vec2(0.19, 0.41)).g;
			puddle_w = smoothstep(0.42, 0.72, mix(rp.g, puddle_raw, 0.55)) * w_clamped;
		} else {
			puddle_w = smoothstep(0.44, 0.74, rp.g) * w_clamped;
		}
	}

	// Darken wet porous tarmac/concrete realistically without crushing blacks
	alb *= mix(1.0, mix(0.76, 0.64, puddle_w), w_clamped * 0.85);

	// Calibrated dry -> damp -> reflective puddle roughness
	float dry_rough = clamp(rp.r, 0.76, 0.92);
	float rough_norm = clamp((dry_rough - 0.76) / 0.16, 0.0, 1.0);
	float wet_damp_rough = mix(0.34, 0.44, rough_norm);
	float puddle_rough = mix(0.06, 0.11, rough_norm);
	float damp_rough = mix(dry_rough, wet_damp_rough, w_clamped);
	float final_rough = mix(damp_rough, puddle_rough, puddle_w);

	ALBEDO = alb;
	METALLIC = 0.0;
	ROUGHNESS = final_rough;
	SPECULAR = mix(0.45, 0.78, puddle_w);

	// Aggregate/slab normal map (flattened on calm water puddles to mirror sky & night lamps)
	if (quality_tier >= 1) {
		vec3 n_map = texture(normal_tex, UV).rgb;
		n_map = mix(n_map, vec3(0.5, 0.5, 1.0), puddle_w * 0.88);
		NORMAL_MAP = n_map;
		NORMAL_MAP_DEPTH = normal_strength;
	} else {
		NORMAL_MAP = vec3(0.5, 0.5, 1.0);
		NORMAL_MAP_DEPTH = 0.0;
	}
}
