shader_type spatial;
render_mode diffuse_burley, specular_schlick_ggx;

// Vietnamese Forward Mobile Reflective River & Highland Lake Water Shader (v0.1.28 TOE3 Overhaul)
// Strictly 0 reflection SubViewports; reuses shared normal_tex (+0 extra VRAM):
//   - Deep Song Dong Nai alluvial-teal body blended with vertex tint & downstream currents
//   - Glossy water roughness [0.06..0.14] (foam raises to 0.55) & crisp Fresnel sky reflection
//   - Dual scrolling TIME-animated wave ripples (NORMAL_MAP_DEPTH up to 0.85) + sunlit wave glints
//   - COLOR.a = shoreline foam & shallow edge blend [0.0 = open channel .. 1.0 = bank edge]

uniform sampler2D normal_tex : hint_normal, filter_linear_mipmap, repeat_enable;
uniform float wetness = 0.0;
uniform float night_factor = 0.0;
uniform int quality_tier = 2;
uniform float flow_speed = 0.038;
uniform vec2 flow_dir = vec2(0.82, -0.57);
uniform float ripple_scale = 0.082;
uniform float normal_strength = 0.82;
uniform float foam_intensity = 0.76;
uniform vec3 world_origin_offset = vec3(0.0);

varying vec3 v_world_pos;

void vertex() {
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz + world_origin_offset;
}

void fragment() {
	float w_clamped = clamp(wetness, 0.0, 1.0);
	float n_clamped = clamp(night_factor, 0.0, 1.0);
	float view_dist = length(VERTEX);
	float dist_atten = 1.0 - smoothstep(180.0, 960.0, view_dist);

	vec2 dir_a = normalize(flow_dir + vec2(0.0001, 0.0));
	vec2 dir_b = vec2(-dir_a.y, dir_a.x) * 0.62 - dir_a * 0.48;
	vec2 base_uv = v_world_pos.xz * ripple_scale;

	vec2 uv_a = base_uv + dir_a * (TIME * flow_speed);
	vec2 uv_b = base_uv * 1.62 + dir_b * (TIME * flow_speed * 0.84) + vec2(0.37, 0.61);

	vec3 n_combined = vec3(0.5, 0.5, 1.0);
	float wave_crest = 0.5;
	if (quality_tier >= 1) {
		vec3 n_a = texture(normal_tex, uv_a).rgb;
		vec3 n_b = texture(normal_tex, uv_b).rgb;
		vec2 slope_xy = (n_a.xy - 0.5) * 1.25 + (n_b.xy - 0.5) * 1.05;
		n_combined = normalize(vec3(slope_xy, 0.82)) * 0.5 + 0.5;
		wave_crest = clamp(0.5 + ((n_a.r - 0.5) * 1.30 + (n_b.g - 0.5) * 1.20), 0.0, 1.0);
	} else {
		vec3 n_a = texture(normal_tex, uv_a).rgb;
		n_combined = mix(vec3(0.5, 0.5, 1.0), n_a, 0.80);
		wave_crest = n_a.r;
	}

	// Elongated downstream current bands & subtle alluvial silt-stream variation
	float along = dot(v_world_pos.xz, dir_a);
	float across = dot(v_world_pos.xz, vec2(-dir_a.y, dir_a.x));
	float band_a = sin(across * 0.048 + sin(along * 0.011 - TIME * 0.35) * 1.8);
	float band_b = cos(across * 0.023 - along * 0.008 + TIME * 0.24);
	float current_band = clamp(0.5 + 0.32 * band_a + 0.18 * band_b, 0.0, 1.0);
	float current_mod = mix(0.86, 1.15, current_band);

	// Deep Song Dong Nai alluvial-teal body water
	float bank_raw = clamp(COLOR.a, 0.0, 1.0);
	vec3 col_in = clamp(COLOR.rgb, vec3(0.02), vec3(0.75));
	vec3 deep_col = mix(vec3(0.024, 0.068, 0.058), col_in * vec3(0.28, 0.44, 0.36), 0.24);
	vec3 shallow_col = mix(vec3(0.062, 0.115, 0.075), col_in * vec3(0.46, 0.58, 0.44), 0.26);
	float shallow_t = clamp(bank_raw * 0.78 + current_band * 0.22, 0.0, 1.0);
	vec3 body_water = mix(deep_col, shallow_col, shallow_t) * current_mod;

	// Shoreline animated frothy bank foam driven by COLOR.a
	float bank_ripple = sin((v_world_pos.x + v_world_pos.z) * 0.36 - TIME * 1.45 + wave_crest * 3.4);
	float foam_mask = smoothstep(0.42, 0.94, bank_raw + bank_ripple * 0.14 * bank_raw) * foam_intensity * 0.72;
	foam_mask = clamp(foam_mask, 0.0, 0.78);

	// Physical Fresnel sky reflection matching crisp azure day / golden sunset / deep night sky
	float ndotv = clamp(dot(normalize(NORMAL), normalize(VIEW)), 0.0, 1.0);
	float fresnel = clamp(0.04 + 0.96 * pow(1.0 - ndotv, 4.0), 0.0, 1.0);

	vec3 sky_day_dry = vec3(0.24, 0.48, 0.74);
	vec3 sky_day_wet = vec3(0.28, 0.36, 0.44);
	vec3 sky_day = mix(sky_day_dry, sky_day_wet, w_clamped);
	vec3 sky_sunset = vec3(0.95, 0.54, 0.26);
	vec3 sky_night = vec3(0.04, 0.07, 0.14);
	float sunset_w = clamp(4.0 * n_clamped * (1.0 - n_clamped), 0.0, 1.0);
	vec3 sky_tint = mix(mix(sky_day, sky_night, n_clamped), sky_sunset, sunset_w * 0.72);

	float fresnel_cap_day_sun = mix(0.58, 0.72, sunset_w);
	float fresnel_cap = mix(fresnel_cap_day_sun, 0.48, smoothstep(0.55, 0.92, n_clamped));
	float refl_mix = min(fresnel * fresnel_cap * 1.15, fresnel_cap) * (1.0 - foam_mask * 0.80);

	vec3 water_reflected = mix(body_water, sky_tint, refl_mix);
	vec3 foam_color = mix(vec3(0.72, 0.75, 0.70), vec3(0.14, 0.18, 0.22), n_clamped);
	vec3 final_albedo = mix(water_reflected, foam_color, foam_mask);

	// Shimmering sunlit wave highlights across crests (0 reflection SubViewports)
	float glint = pow(wave_crest, 6.2) * (0.30 + 0.70 * fresnel) * (1.0 - w_clamped * 0.50) * (1.0 - foam_mask);
	vec3 day_glint_col = mix(vec3(0.96, 0.97, 0.92), vec3(1.0, 0.74, 0.42), sunset_w) * (1.0 - n_clamped * 0.84);
	final_albedo = clamp(final_albedo + day_glint_col * glint * 0.18, vec3(0.0), vec3(1.0));

	// Glossy reflective water roughness strictly in [0.06..0.14]; foam raises roughness to 0.55
	float water_rough = clamp(mix(0.06, 0.12, 1.0 - wave_crest) + w_clamped * 0.025, 0.06, 0.14);
	float final_rough = mix(water_rough, 0.55, foam_mask);

	ALBEDO = final_albedo;
	METALLIC = 0.0;
	ROUGHNESS = final_rough;
	SPECULAR = mix(0.72, 0.18, foam_mask);

	// Crisp sun sparkle by day/sunset & subtle moonlight shimmer at night
	vec3 night_shimmer = vec3(0.05, 0.09, 0.15) * (0.28 + 0.72 * fresnel) * n_clamped;
	vec3 sun_sparkle = day_glint_col * glint * 0.12;
	EMISSION = (night_shimmer + sun_sparkle) * (1.0 - foam_mask * 0.65);

	float ripple_depth = normal_strength * (1.0 + 0.16 * w_clamped) * (0.58 + 0.42 * dist_atten);
	NORMAL_MAP = n_combined;
	NORMAL_MAP_DEPTH = clamp(ripple_depth * (1.0 - foam_mask * 0.45), 0.38, 0.85);
}
