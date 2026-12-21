shader_type spatial;
render_mode diffuse_burley, specular_schlick_ggx;

// Vietnamese 3-Layer World-Space Terrain & Highland Cut-Bank Splat Shader (v0.1.7)
// Forward Mobile Vulkan/Metal safe:
//   COLOR.r = red laterite dirt & crushed gravel verge
//   COLOR.g = desaturated tropical olive grass
//   COLOR.b = Central Highlands granite/laterite rock cliff
//   COLOR.a = subtle macro shade [0.75..1.10]

uniform sampler2D dirt_albedo : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D grass_albedo : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D rock_albedo : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D detail_normal : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D rock_normal : hint_normal, filter_linear_mipmap, repeat_enable;
uniform float wetness = 0.0;
uniform int quality_tier = 2;
uniform float rock_uv_scale = 0.14;
uniform float ground_uv_scale = 0.09;

varying vec3 v_world_pos;

void vertex() {
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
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

	// High-tier rotated secondary grass tap breaks distant valley repetition completely
	if (quality_tier >= 2) {
		vec2 grass_macro_uv = mat2(vec2(0.866, -0.5), vec2(0.5, 0.866)) * uv_ground * 0.27 + vec2(0.29, 0.61);
		vec3 grass_macro = texture(grass_albedo, grass_macro_uv).rgb;
		grass_col = mix(grass_col, grass_macro, 0.25);
	}

	// Smooth low-frequency world-space anti-tiling macro modulation across wide hills & valley
	float m1 = sin(v_world_pos.x * 0.021 + v_world_pos.z * 0.017);
	float m2 = cos(v_world_pos.x * 0.011 - v_world_pos.z * 0.027);
	float m3 = sin((v_world_pos.x - v_world_pos.z) * 0.0063);
	float macro_mod = 1.0 + 0.08 * m1 * m2 + 0.05 * m3;

	// Subtle organic warm/cool grass tint shift over distant landscape
	grass_col *= vec3(1.0 + 0.035 * m3, 1.0 + 0.02 * m1, 1.0 - 0.025 * m3);

	vec3 alb = (dirt_col * w.r + grass_col * w.g + rock_col * w.b) * macro_shade * macro_mod;

	// Subtle wet soil/rock darkening & damp sheen
	float w_clamped = clamp(wetness, 0.0, 1.0);
	float wet_absorb = 0.65 + 0.35 * w.r + 0.25 * w.b;
	alb *= mix(1.0, 0.78, w_clamped * clamp(wet_absorb, 0.0, 1.0));

	float dry_rough = w.r * 0.90 + w.g * 0.93 + w.b * 0.88;
	float wet_rough = mix(dry_rough, 0.48, w_clamped * clamp(0.45 + 0.45 * w.b + 0.25 * w.r, 0.0, 1.0));

	ALBEDO = alb;
	METALLIC = 0.0;
	ROUGHNESS = wet_rough;
	SPECULAR = mix(0.32, 0.52, w_clamped);

	// Blend ground detail normal (dirt + grass) with fractured rock cliff normal
	if (quality_tier >= 1) {
		vec3 n_detail = texture(detail_normal, uv_ground * 1.45).rgb;
		vec3 n_rock = texture(rock_normal, uv_rock).rgb;
		NORMAL_MAP = mix(n_detail, n_rock, w.b);
		NORMAL_MAP_DEPTH = mix(0.65, 1.15, w.b);
	} else {
		NORMAL_MAP = vec3(0.5, 0.5, 1.0);
		NORMAL_MAP_DEPTH = 0.0;
	}
}
