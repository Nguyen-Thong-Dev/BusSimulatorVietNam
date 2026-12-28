shader_type spatial;
render_mode diffuse_burley, specular_schlick_ggx;

// Vietnamese 3-Layer World-Space Terrain & Highland Cut-Bank Splat Shader (v0.1.28 TOE3 Overhaul)
// Forward Mobile Vulkan/Metal safe (+0 Draw Calls, +0 extra VRAM):
//   COLOR.r = red laterite dirt & crushed gravel verge
//   COLOR.g = lush sunlit Vietnamese grass
//   COLOR.b = Central Highlands granite/laterite rock cliff
//   COLOR.a = subtle macro shade [0.75..1.10]
// Multi-scale rotated macro detail anti-tiling active on medium (tier 1) & high (tier 2)
// across grass, dirt, and highland rock with matte grazing-free specular (0.18 dry),
// dry roughness [0.82..0.92], wet darkening & crisp micro-relief.

uniform sampler2D dirt_albedo : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D grass_albedo : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D rock_albedo : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D detail_normal : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D rock_normal : hint_normal, filter_linear_mipmap, repeat_enable;
uniform float wetness = 0.0;
uniform int quality_tier = 2;
uniform float rock_uv_scale = 0.14;
uniform float ground_uv_scale = 0.09;
uniform vec3 world_origin_offset = vec3(0.0);

varying vec3 v_world_pos;

void vertex() {
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz + world_origin_offset;
}

void fragment() {
	// Normalize 3-layer vertex splat weights safely
	vec3 w_raw = max(COLOR.rgb, vec3(0.0));
	float w_sum = max(w_raw.r + w_raw.g + w_raw.b, 0.001);
	vec3 w = w_raw / w_sum;
	float macro_shade = clamp(COLOR.a, 0.72, 1.12);

	// World-space XZ UVs for ground & slope-friendly world UVs for steep rock cut-banks
	vec2 uv_ground = v_world_pos.xz * ground_uv_scale;
	vec2 uv_rock = vec2((v_world_pos.x + v_world_pos.z) * 0.70710678 * rock_uv_scale, v_world_pos.y * rock_uv_scale);

	vec3 dirt_col = texture(dirt_albedo, uv_ground * 1.18).rgb;
	vec3 grass_col = texture(grass_albedo, uv_ground).rgb;
	vec3 rock_col = texture(rock_albedo, uv_rock).rgb;
	float view_dist = length(VERTEX);

	// Multi-scale rotated macro anti-tiling active on BOTH medium (tier 1) AND high (tier 2)
	if (quality_tier >= 1) {
		float far_blend = smoothstep(28.0, 145.0, view_dist);
		mat2 rot_a = mat2(vec2(0.866025, -0.5), vec2(0.5, 0.866025));
		mat2 rot_b = mat2(vec2(0.544639, 0.838671), vec2(-0.838671, 0.544639));

		// Grass: dual-scale rotated detail breakup eliminates meadow & distant valley horizon tiling
		vec2 grass_macro_uv1 = rot_a * uv_ground * 0.27 + vec2(0.29, 0.61);
		vec2 grass_macro_uv2 = rot_b * uv_ground * 0.095 + vec2(0.73, 0.17);
		vec3 grass_macro1 = texture(grass_albedo, grass_macro_uv1).rgb;
		vec3 grass_macro2 = texture(grass_albedo, grass_macro_uv2, 1.5).rgb;
		vec3 grass_macro = mix(grass_macro1, grass_macro2, mix(0.45, 0.58, far_blend));
		grass_col = mix(grass_col, grass_macro, mix(0.36, 0.78, far_blend));

		// Red laterite dirt/gravel: rotated macro breakup eliminates shoulder pebble repetition
		vec2 dirt_macro_uv = rot_b * uv_ground * 0.31 + vec2(0.41, 0.23);
		vec3 dirt_macro = texture(dirt_albedo, dirt_macro_uv, 1.0).rgb;
		dirt_col = mix(dirt_col, dirt_macro, mix(0.32, 0.58, far_blend));

		// Highland granite/laterite rock cliff: rotated macro strata breakup eliminates block tiling
		vec2 rock_macro_uv = rot_a * uv_rock * 0.34 + vec2(0.17, 0.53);
		vec3 rock_macro = texture(rock_albedo, rock_macro_uv, 1.0).rgb;
		rock_col = mix(rock_col, rock_macro, mix(0.30, 0.55, far_blend));
	}

	// Organic multi-frequency domain-warped world-space tonal & roughness breakup
	// (covers 30m hillside patches, 120m valley swells, and 350m+ horizon ridges)
	float m1 = sin(v_world_pos.x * 0.023 + v_world_pos.z * 0.017);
	float m2 = cos(v_world_pos.x * 0.011 - v_world_pos.z * 0.029);
	float m3 = sin((v_world_pos.x * 0.82 - v_world_pos.z * 0.57) * 0.0067);
	float m4 = cos((v_world_pos.x * 0.41 + v_world_pos.z * 0.91) * 0.047 + m1 * 1.15);
	float m_elev = sin(v_world_pos.y * 0.24 + v_world_pos.x * 0.019 - v_world_pos.z * 0.015);
	float macro_field = clamp(0.5 + 0.24 * (m1 * m2) + 0.16 * m3 + 0.12 * m4, 0.0, 1.0);
	float macro_mod = mix(0.88, 1.12, macro_field);

	// Authentic muted tropical olive-sage grass (zero uniform golf-course turf), red laterite & highland rock
	grass_col *= vec3(0.86, 0.90, 0.76);
	grass_col *= vec3(1.0 + 0.044 * m3 + 0.022 * m4, 1.0 + 0.024 * m1 - 0.016 * m4, 1.0 - 0.028 * m3);

	// Multi-frequency 6..20 m domain-warped organic grass breakup (pure ALU, +0 extra texture taps)
	vec2 wp_xz = v_world_pos.xz;
	float warp_x = sin(wp_xz.x * 0.17 + wp_xz.y * 0.23) * 1.45 + cos(wp_xz.x * 0.085 - wp_xz.y * 0.13) * 1.90;
	float warp_z = cos(wp_xz.x * 0.21 - wp_xz.y * 0.16) * 1.45 + sin(wp_xz.x * 0.12 + wp_xz.y * 0.09) * 1.90;
	vec2 p_warp = wp_xz + vec2(warp_x, warp_z);

	float dry_a = sin(p_warp.x * 0.34 + p_warp.y * 0.26) * cos(p_warp.x * 0.22 - p_warp.y * 0.37);
	float dry_b = sin(p_warp.x * 0.61 - p_warp.y * 0.53 + dry_a * 1.35);
	float dry_c = cos(p_warp.x * 0.94 + p_warp.y * 0.82 - dry_b * 0.85);
	float dry_patch = smoothstep(0.46, 0.84, clamp(0.5 + 0.32 * dry_a + 0.22 * dry_b + 0.12 * dry_c, 0.0, 1.0)) * 0.38;

	float bare_a = cos(p_warp.x * 0.43 - p_warp.y * 0.39 + 1.7);
	float bare_b = sin(p_warp.x * 0.78 + p_warp.y * 0.67 + bare_a * 1.4);
	float bare_c = cos(p_warp.x * 1.05 - p_warp.y * 0.91 + 0.8);
	float bare_earth_patch = smoothstep(0.56, 0.90, clamp(0.5 + 0.30 * (bare_a * bare_b) + 0.22 * bare_b + 0.14 * bare_c, 0.0, 1.0)) * 0.28;

	// Sun-parched golden-straw grass patches (0..38%) preserving blade micro-contrast + worn laterite earth bleed (0..28%)
	float grass_luma = dot(grass_col, vec3(0.299, 0.587, 0.114));
	float blade_detail = mix(0.68, 1.32, clamp(grass_luma * 8.5, 0.0, 1.0));
	vec3 straw_col = vec3(0.145, 0.118, 0.048) * blade_detail;
	grass_col = mix(grass_col, straw_col, dry_patch);
	vec3 worn_earth = mix(dirt_col * 0.72, vec3(0.125, 0.102, 0.060), 0.45);
	grass_col = mix(grass_col, worn_earth, bare_earth_patch);

	dirt_col *= vec3(1.0 + 0.045 * m4, 1.0 + 0.020 * m1, 1.0 - 0.030 * m2);
	rock_col *= vec3(1.0 + 0.055 * m_elev, 1.0 + 0.030 * m_elev - 0.020 * m3, 1.0 - 0.035 * m_elev);

	vec3 alb = (dirt_col * w.r + grass_col * w.g + rock_col * w.b) * macro_shade * macro_mod;

	// Rich wet soil/rock darkening & damp sheen
	float w_clamped = clamp(wetness, 0.0, 1.0);
	float wet_absorb = 0.65 + 0.35 * w.r + 0.25 * w.b;
	alb *= mix(1.0, 0.72, w_clamped * clamp(wet_absorb, 0.0, 1.0));

	// Matte soil/grass dry ROUGHNESS cleanly in [0.82..0.93] with organic world-space variation
	float base_dry_rough = w.r * 0.89 + w.g * 0.91 + w.b * 0.84;
	float rough_breakup = (macro_field - 0.5) * 0.060 + (dry_patch * 0.03 + bare_earth_patch * 0.02) * w.g + m_elev * 0.015 * w.b;
	float dry_rough = clamp(base_dry_rough + rough_breakup, 0.82, 0.93);
	float wet_rough = mix(dry_rough, 0.42, w_clamped * clamp(0.48 + 0.42 * w.b + 0.25 * w.r, 0.0, 1.0));

	ALBEDO = alb;
	METALLIC = 0.0;
	ROUGHNESS = wet_rough;
	// Matte dry specular (0.16) eliminates grazing silvery washout on grass and dirt
	SPECULAR = mix(0.16, 0.44, w_clamped);

	// Blend ground detail normal (0.52 micro-relief) with highland rock cliff normal (0.85 depth);
	// gently relax sub-pixel ground micro-normal past 45m to eliminate distant valley grazing stripes
	if (quality_tier >= 1) {
		vec3 n_detail = texture(detail_normal, uv_ground * 1.45).rgb;
		float detail_far_fade = smoothstep(45.0, 160.0, view_dist);
		n_detail = mix(n_detail, vec3(0.5, 0.5, 1.0), detail_far_fade * 0.72);
		vec3 n_rock = texture(rock_normal, uv_rock).rgb;
		NORMAL_MAP = mix(n_detail, n_rock, w.b);
		NORMAL_MAP_DEPTH = clamp(mix(0.52, 0.85, w.b), 0.50, 0.85);
	} else {
		NORMAL_MAP = vec3(0.5, 0.5, 1.0);
		NORMAL_MAP_DEPTH = 0.0;
	}
}
