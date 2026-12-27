shader_type spatial;
render_mode diffuse_burley, specular_schlick_ggx;

// Vietnamese 4-Layer DEM Terrain Splat Shader (v0.2.5 Forward Mobile Tiered — ADR-0008 Rev 5.2)
// Forward Mobile Vulkan/Metal safe (+0 Draw Calls, +0 extra VRAM; reuses res://assets/textures/world/*):
//   COLOR.r = red laterite dirt (dat do bazan)
//   COLOR.g = lush sunlit Vietnamese grass (calibrated to rich grass albedo, zero neon shift)
//   COLOR.b = highland granite rock cliff
//   COLOR.a = clean urban concrete/asphalt lots & road shoulders (12 m slab lot grid)
// World-space dual-scale rotated anti-tiling active on High (quality_tier >= 2);
// fast 1-tap-per-layer + procedural macro break-up + single detail normal on Medium (quality_tier == 1, saves 6 taps).

uniform sampler2D dirt_albedo : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D grass_albedo : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D rock_albedo : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D shoulder_albedo : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D detail_normal : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D rock_normal : hint_normal, filter_linear_mipmap, repeat_enable;

uniform float wetness = 0.0;
uniform int quality_tier = 2;
uniform float ground_uv_scale = 0.085;
uniform float rock_uv_scale = 0.14;
uniform float shoulder_uv_scale = 0.17;
uniform vec3 world_origin_offset = vec3(0.0);

varying vec3 v_world_pos;

void vertex() {
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz + world_origin_offset;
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

	// Dual-scale rotated anti-tiling active on High (tier >= 2);
	// Fast procedural macro break-up on Medium (tier == 1, saves 5 secondary texture taps)
	if (quality_tier >= 2) {
		float far_blend = smoothstep(26.0, 155.0, view_dist);
		mat2 rot_a = mat2(vec2(0.866025, -0.5), vec2(0.5, 0.866025));
		mat2 rot_b = mat2(vec2(0.544639, 0.838671), vec2(-0.838671, 0.544639));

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
		float far_blend = smoothstep(32.0, 165.0, view_dist);
		float p_a = sin(v_world_pos.x * 0.083 + v_world_pos.z * 0.061) * cos(v_world_pos.x * 0.041 - v_world_pos.z * 0.097);
		float p_b = sin(v_world_pos.x * 0.17 - v_world_pos.z * 0.13 + p_a * 1.6);
		float brk = clamp(0.5 + 0.30 * p_a + 0.20 * p_b, 0.0, 1.0);
		float mod_g = mix(0.93, 1.07, brk);
		float mod_d = mix(0.94, 1.06, 1.0 - brk);
		grass_col *= mix(1.0, mod_g, mix(0.35, 0.72, far_blend));
		dirt_col *= mix(1.0, mod_d, mix(0.30, 0.62, far_blend));
		rock_col *= mix(1.0, mod_g, mix(0.28, 0.58, far_blend));
		shoulder_col *= mix(1.0, mix(0.96, 1.04, brk), mix(0.25, 0.50, far_blend));
	}

	// Organic multi-frequency world-space tonal & roughness modulation (30m..400m landscape swells)
	float m1 = sin(v_world_pos.x * 0.023 + v_world_pos.z * 0.017);
	float m2 = cos(v_world_pos.x * 0.011 - v_world_pos.z * 0.029);
	float m3 = sin((v_world_pos.x * 0.82 - v_world_pos.z * 0.57) * 0.0067);
	float m4 = cos((v_world_pos.x * 0.41 + v_world_pos.z * 0.91) * 0.047 + m1 * 1.15);
	float m_elev = sin(v_world_pos.y * 0.22 + v_world_pos.x * 0.019 - v_world_pos.z * 0.015);
	float macro_field = clamp(0.5 + 0.24 * (m1 * m2) + 0.16 * m3 + 0.12 * m4, 0.0, 1.0);
	float macro_mod = mix(0.88, 1.11, macro_field);

	// Calibrated sunlit tropical Vietnam grass tint (harmonizes with darker rich grass albedo without neon shift)
	grass_col *= vec3(0.90, 1.04, 0.84);
	grass_col *= vec3(1.0 + 0.042 * m3 + 0.020 * m4, 1.0 + 0.026 * m1 - 0.016 * m4, 1.0 - 0.030 * m3);
	dirt_col *= vec3(1.0 + 0.042 * m4, 1.0 + 0.018 * m1, 1.0 - 0.028 * m2);
	rock_col *= vec3(1.0 + 0.052 * m_elev, 1.0 + 0.026 * m_elev - 0.018 * m3, 1.0 - 0.032 * m_elev);

	// Subtle 12 m Vietnamese urban concrete lot slab & expansion-joint grid modulation (faded far to prevent moire)
	vec2 lot_coord = v_world_pos.xz / 12.0;
	vec2 lot_f = abs(fract(lot_coord + 0.5) - 0.5);
	float lot_near_w = 1.0 - smoothstep(45.0, 185.0, view_dist);
	float lot_seam = 1.0 - (smoothstep(0.465, 0.50, lot_f.x) + smoothstep(0.465, 0.50, lot_f.y)) * 0.060 * lot_near_w;
	float lot_hash = fract(sin(dot(floor(lot_coord), vec2(12.9898, 78.233))) * 43758.5453);
	float lot_mod = mix(0.96, 1.04, lot_hash) * lot_seam;
	shoulder_col *= vec3(1.0 + 0.016 * m2, 1.0 + 0.012 * m1, 1.0 - 0.010 * m3) * lot_mod;

	vec3 alb = (dirt_col * w.r + grass_col * w.g + rock_col * w.b + shoulder_col * w.a) * macro_mod;

	// Dynamic rain darkening without black crush under AgX
	float w_clamped = clamp(wetness, 0.0, 1.0);
	float wet_absorb = clamp(0.62 + 0.34 * w.r + 0.28 * w.b + 0.32 * w.a, 0.0, 1.0);
	alb *= mix(1.0, 0.72, w_clamped * wet_absorb);

	// Matte dry roughness strictly in [0.82..0.92], smoothly dampened under rain
	float base_dry_rough = w.r * 0.88 + w.g * 0.90 + w.b * 0.84 + w.a * 0.85;
	float rough_breakup = (macro_field - 0.5) * 0.056 + m_elev * 0.014 * w.b;
	float dry_rough = clamp(base_dry_rough + rough_breakup, 0.82, 0.92);
	float wet_rough_factor = clamp(0.45 + 0.40 * w.b + 0.32 * w.a + 0.24 * w.r, 0.0, 1.0);
	float final_rough = mix(dry_rough, 0.38, w_clamped * wet_rough_factor);

	ALBEDO = alb;
	METALLIC = 0.0;
	ROUGHNESS = final_rough;
	// Matte dry specular (0.18) prevents silvery grazing washout on grass and earth
	SPECULAR = mix(0.18, 0.48, w_clamped * (0.65 + 0.35 * w.a));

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
