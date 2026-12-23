shader_type spatial;
render_mode diffuse_burley, specular_schlick_ggx;

// Vietnamese Highway Asphalt & Terminal Concrete Apron Shader (v0.1.13)
// Forward Mobile Vulkan/Metal safe (+0 Draw Calls, +0 extra VRAM):
// Multi-scale rotated macro anti-tiling active on medium (tier 1) & high (tier 2),
// crisp concrete slab expansion joint preservation, AgX-calibrated roughness & micro-relief,
// and dynamic rain wetness with reflective mirror puddles.

uniform sampler2D albedo_tex : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D normal_tex : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D rough_puddle_tex : filter_linear_mipmap, repeat_enable;
uniform float is_concrete_yard = 0.0;
uniform float wetness = 0.0;
uniform int quality_tier = 2;
uniform float normal_strength = 0.55;
uniform float macro_scale = 0.17;

float hash_slab(vec2 p) {
	vec3 p3 = fract(vec3(p.xyx) * 0.1031);
	p3 += dot(p3, p3.yzx + 33.33);
	return fract((p3.x + p3.y) * p3.z);
}

void fragment() {
	vec3 alb_primary = texture(albedo_tex, UV).rgb;
	vec3 rp = texture(rough_puddle_tex, UV).rgb;
	vec3 alb = alb_primary;
	float macro_rough_delta = 0.0;
	float is_yard = step(0.5, is_concrete_yard);
	float view_dist = length(VERTEX);

	// Incommensurate rotation matrices prevent harmonic grid beating against orthogonal UVs
	mat2 rot_a = mat2(vec2(0.866025, -0.5), vec2(0.5, 0.866025));
	mat2 rot_b = mat2(vec2(0.544639, 0.838671), vec2(-0.838671, 0.544639));

	if (is_concrete_yard < 0.5) {
		// Highway & mountain-pass asphalt: dual-scale rotated macro anti-tiling + broad wear
		if (quality_tier >= 1) {
			float far_blend = smoothstep(25.0, 110.0, view_dist);
			vec2 macro_uv_a = rot_a * UV * macro_scale + vec2(0.37, 0.71);
			vec2 macro_uv_b = rot_b * UV * (macro_scale * 0.37) + vec2(0.19, 0.83);
			vec3 alb_macro_a = texture(albedo_tex, macro_uv_a, 1.5).rgb;
			vec3 alb_macro_b = texture(albedo_tex, macro_uv_b, 2.5).rgb;
			vec3 rp_macro_a = texture(rough_puddle_tex, macro_uv_a * 0.73 + vec2(0.11, 0.29)).rgb;
			vec3 rp_macro_b = texture(rough_puddle_tex, macro_uv_b * 1.15 + vec2(0.53, 0.17)).rgb;

			float wear_a = clamp((rp_macro_a.b - 0.76) * 4.16, 0.0, 1.0);
			float wear_b = clamp((rp_macro_b.b - 0.76) * 4.16, 0.0, 1.0);
			float wear_blend = mix(wear_a, wear_b, 0.42);
			float wear_mod = mix(0.89, 1.09, wear_blend);

			vec3 alb_macro = mix(alb_macro_a, alb_macro_b, 0.42);
			alb = mix(alb_primary, alb_macro, mix(0.30, 0.48, far_blend)) * wear_mod;
			// Subtle warm/cool mineral weather variation across broad highway stretches
			alb *= vec3(1.0 + 0.018 * (wear_b - 0.5), 1.0, 1.0 - 0.018 * (wear_b - 0.5));
			macro_rough_delta = (wear_a - 0.5) * 0.075 + (wear_b - 0.5) * 0.050 + (rp_macro_a.g - 0.5) * 0.025;
		}
	} else {
		// Terminal concrete apron: multi-scale rotated macro anti-tiling + per-slab concrete variation
		// while preserving crisp orthogonal 2x2 slab expansion joints
		if (quality_tier >= 1) {
			float far_blend = smoothstep(22.0, 95.0, view_dist);
			vec2 slab_uv = UV * 2.0;
			vec2 slab_f = fract(slab_uv);
			float seam_d = min(min(slab_f.x, 1.0 - slab_f.x), min(slab_f.y, 1.0 - slab_f.y));
			// Keep orthogonal expansion joints crisp while blending macro mottling across slab faces
			float slab_interior = smoothstep(0.014, 0.055, seam_d);
			vec2 slab_fw = fwidth(slab_uv);
			float slab_lod_fade = 1.0 - smoothstep(0.15, 0.55, max(slab_fw.x, slab_fw.y));
			float slab_h = mix(0.5, hash_slab(floor(slab_uv)), slab_lod_fade);

			vec2 yard_uv_a = rot_a * UV * 0.13 + vec2(0.23, 0.61);
			vec2 yard_uv_b = rot_b * UV * 0.053 + vec2(0.67, 0.19);
			// Positive mip bias averages thin rotated seams in macro taps into smooth concrete mottling
			vec3 alb_macro_a = texture(albedo_tex, yard_uv_a, 3.5).rgb;
			vec3 alb_macro_b = texture(albedo_tex, yard_uv_b, 4.0).rgb;
			vec3 rp_macro_a = texture(rough_puddle_tex, yard_uv_a * 1.15 + vec2(0.11, 0.37)).rgb;
			vec3 rp_macro_b = texture(rough_puddle_tex, yard_uv_b * 1.35 + vec2(0.43, 0.17)).rgb;

			float wear_a = clamp((rp_macro_a.b - 0.76) * 4.16, 0.0, 1.0);
			float wear_b = clamp((rp_macro_b.b - 0.76) * 4.16, 0.0, 1.0);
			float patina = mix(wear_a, wear_b, 0.45);
			float rain_wash = mix(rp_macro_a.g, rp_macro_b.g, 0.50);

			vec3 alb_macro = mix(alb_macro_a, alb_macro_b, 0.44);
			alb = mix(alb_primary, alb_macro, mix(0.24, 0.36, far_blend) * slab_interior);

			float tone_mod = mix(0.88, 1.10, patina) * mix(0.945, 1.05, rain_wash) * mix(0.955, 1.045, slab_h);
			alb *= tone_mod;
			// Subtle warm/cool cement batch shift per slab + broad depot sun-bleach
			float warm_shift = (slab_h - 0.5) * 0.028 + (wear_b - 0.5) * 0.020;
			alb *= vec3(1.0 + warm_shift, 1.0 + warm_shift * 0.35, 1.0 - warm_shift * 0.85);
			macro_rough_delta = (wear_a - 0.5) * 0.070 + (wear_b - 0.5) * 0.050 + (slab_h - 0.5) * 0.035;
		}
	}

	// Preserve vertex tint (wheel-track wear & pothole darkening from RoadBuilder)
	alb *= COLOR.rgb;

	// Dynamic wetness & organic multi-meter puddle pools (rotated macro breaks puddle repetition)
	float w_clamped = clamp(wetness, 0.0, 1.0);
	float puddle_w = 0.0;
	if (w_clamped > 0.001) {
		if (quality_tier >= 1) {
			vec2 puddle_uv = rot_a * UV * 0.27 + vec2(0.19, 0.41);
			float puddle_raw = texture(rough_puddle_tex, puddle_uv).g;
			puddle_w = smoothstep(0.42, 0.72, mix(rp.g, puddle_raw, 0.58)) * w_clamped;
		} else {
			puddle_w = smoothstep(0.44, 0.74, rp.g) * w_clamped;
		}
	}

	// Darken wet porous tarmac/concrete realistically without crushing blacks under AgX
	alb *= mix(1.0, mix(0.76, 0.64, puddle_w), w_clamped * 0.85);

	// Calibrated dry [0.75..0.88] -> damp [0.30..0.42] -> reflective puddle [0.06..0.11] roughness
	float rp_norm = clamp((rp.r - 0.75) / 0.175, 0.0, 1.0);
	float base_dry = mix(mix(0.76, 0.87, rp_norm), mix(0.78, 0.87, rp_norm), is_yard);
	float dry_rough = clamp(base_dry + macro_rough_delta, 0.75, 0.88);
	float rough_norm = clamp((dry_rough - 0.75) / 0.13, 0.0, 1.0);
	float wet_damp_rough = mix(0.30, 0.42, rough_norm);
	float puddle_rough = mix(0.06, 0.11, rough_norm);
	float damp_rough = mix(dry_rough, wet_damp_rough, w_clamped);
	float final_rough = mix(damp_rough, puddle_rough, puddle_w);

	ALBEDO = alb;
	METALLIC = 0.0;
	ROUGHNESS = final_rough;
	float dry_spec = mix(0.45, 0.42, is_yard);
	float damp_spec = mix(dry_spec, 0.56, w_clamped * 0.50);
	SPECULAR = mix(damp_spec, 0.78, puddle_w);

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
