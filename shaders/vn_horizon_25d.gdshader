shader_type spatial;
render_mode unshaded, cull_disabled;

// 2.5D Layered Horizon & Panoramic Skyline Shader (v0.2.14 ADR-0008 Rev 6.3 — Forward Mobile safe).
// Dual-band alpha-scissor backdrop (0 transparent overdraw, 0 extra textures for night glow):
//   COLOR.r = band selector (0.0 = top urban/KCN skyline v[0.02..0.48], 1.0 = bottom riverbank/forest v[0.52..0.98])
//   COLOR.g = atmospheric haze depth factor (>=0.65..0.95 Mid-Far Ribbon >=600m, 0.82 Far 360 Ring ~1350m+)
//   COLOR.b = night window glow strength (1.0 urban skyline, 0.15 riverbank/forest)

uniform sampler2D horizon_albedo : source_color, filter_linear_mipmap, repeat_enable;
uniform float has_texture = 0.0;
uniform float night_factor = 0.0;
uniform float sunset_factor = 0.0;
uniform float wetness = 0.0;
uniform vec3 world_origin_offset = vec3(0.0);
uniform vec3 sky_fog_color = vec3(0.54, 0.70, 0.88);
uniform float use_sky_fog_color = 0.0;

varying vec3 v_scene_pos;
varying vec3 v_world_pos;

float hash11(float p) {
	float x = fract(mod(p, 2048.0) * 0.1031);
	x *= x + 33.33;
	x *= x + x;
	return fract(x);
}

float hash21(vec2 p) {
	vec3 p3 = fract(vec3(mod(p, 2048.0).xyx) * 0.1031);
	p3 += dot(p3, p3.yzx + 33.33);
	return fract((p3.x + p3.y) * p3.z);
}

// Seamless periodic Saigon/Bien Hoa skyline + tropical treeline fallback when texture is absent
vec4 eval_procedural_horizon(float u_in, float h_up, float is_forest) {
	float uw = fract(u_in);
	float tau = 6.2831853;
	if (is_forest < 0.5) {
		float c_tall = floor(uw * 24.0);
		float f_tall = fract(uw * 24.0);
		float r_tall = hash11(c_tall + 11.0);
		float in_tall = step(0.60, r_tall) * step(0.10, f_tall) * step(f_tall, 0.90);
		float h_tall = in_tall * (0.44 + 0.40 * hash11(c_tall + 37.0));

		float c_mid = floor(uw * 44.0);
		float f_mid = fract(uw * 44.0);
		float in_mid = step(0.06, f_mid) * step(f_mid, 0.94);
		float h_mid = in_mid * (0.24 + 0.28 * hash11(c_mid + 73.0));

		float h_base = 0.18 + 0.05 * sin(uw * tau * 5.0) + 0.035 * cos(uw * tau * 13.0);
		float sil_h = max(h_base, max(h_mid, h_tall));

		vec3 tower_col = mix(vec3(0.36, 0.41, 0.48), vec3(0.54, 0.51, 0.46), hash11(c_mid + 5.0));
		vec3 tree_col = vec3(0.15, 0.26, 0.14);
		float tree_mix = 1.0 - smoothstep(0.14, 0.28, h_up);
		vec3 rgb = mix(tower_col * mix(0.76, 1.08, smoothstep(0.0, 0.72, h_up)), tree_col, tree_mix);
		float alpha = 1.0 - smoothstep(sil_h - 0.014, sil_h + 0.014, h_up);
		return vec4(rgb, alpha);
	}

	float hill_h = 0.27 + 0.14 * sin(uw * tau * 2.0 + 0.7) + 0.08 * sin(uw * tau * 5.0 + 2.1);
	float canopy_h = 0.19 + 0.12 * abs(sin(uw * tau * 19.0 + 0.4)) + 0.05 * sin(uw * tau * 41.0);
	float sil_f = max(hill_h, canopy_h);
	float is_canopy = step(h_up, canopy_h);
	vec3 ridge_col = mix(vec3(0.18, 0.29, 0.22), vec3(0.24, 0.35, 0.28), smoothstep(0.10, 0.55, h_up));
	vec3 foliage_col = mix(vec3(0.11, 0.22, 0.10), vec3(0.18, 0.31, 0.15), smoothstep(0.0, 0.34, h_up));
	vec3 rgb_f = mix(ridge_col, foliage_col, is_canopy);
	float alpha_f = 1.0 - smoothstep(sil_f - 0.014, sil_f + 0.014, h_up);
	return vec4(rgb_f, alpha_f);
}

void vertex() {
	v_scene_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_world_pos = v_scene_pos + world_origin_offset;
}

void fragment() {
	float nf = clamp(night_factor, 0.0, 1.0);
	float sf = clamp(sunset_factor, 0.0, 1.0);
	float w = clamp(wetness, 0.0, 1.0);

	float is_forest = step(0.5, COLOR.r);
	float haze_depth = clamp(max(COLOR.g, 0.65), 0.65, 0.95);
	float win_strength = clamp(COLOR.b, 0.0, 1.0);
	float v_local = clamp(UV.y, 0.0, 1.0);
	float h_up = 1.0 - v_local;
	float skirt_t = smoothstep(1.0, 2.2, UV.y);

	vec4 base_s;
	if (has_texture > 0.5) {
		float v_min = mix(0.02, 0.52, is_forest);
		float v_max = mix(0.48, 0.98, is_forest);
		base_s = texture(horizon_albedo, vec2(UV.x, mix(v_min, v_max, v_local)));
	} else {
		base_s = eval_procedural_horizon(UV.x, h_up, is_forest);
	}
	if (UV.y > 0.995) {
		base_s.a = max(base_s.a, smoothstep(0.995, 1.04, UV.y));
	}

	// Floating-origin-safe world-space tonal modulation
	float w_mod = 0.96 + 0.04 * sin(v_world_pos.x * 0.0017 + v_world_pos.z * 0.0013);

	// Time-of-day surface lighting (crisp sunlit contrast, zero crushed blacks under AgX)
	vec3 day_lit = base_s.rgb * vec3(0.95, 0.96, 0.98) * w_mod;
	vec3 sunset_lit = base_s.rgb * vec3(0.96, 0.62, 0.40) * w_mod;
	vec3 night_lit = base_s.rgb * vec3(0.055, 0.080, 0.135) + vec3(0.012, 0.018, 0.030);
	vec3 lit_col = mix(day_lit, night_lit, nf);
	lit_col = mix(lit_col, sunset_lit, sf * (1.0 - nf * 0.45));
	lit_col *= mix(1.0, 0.76, w);

	// Distance-calibrated Day / Sunset / Night atmospheric perspective haze (v0.2.10 matched to EnvSkyPresets)
	vec3 haze_day = mix(vec3(0.52, 0.69, 0.88), vec3(0.44, 0.50, 0.57), w * 0.58);
	vec3 haze_sunset = mix(vec3(0.86, 0.54, 0.34), vec3(0.54, 0.42, 0.34), w * 0.48);
	vec3 haze_night = vec3(0.035, 0.055, 0.105) * mix(1.0, 0.82, w);
	vec3 haze_col = mix(haze_day, haze_night, nf);
	haze_col = mix(haze_col, haze_sunset, sf * (1.0 - nf * 0.35));
	haze_col = mix(haze_col, sky_fog_color, clamp(use_sky_fog_color, 0.0, 1.0));

	// Soften bottom foot (DEM lowland earth-haze harmonization across h_up 0.0..0.28) and upper silhouette dissolve (v0.2.27)
	float low_mist = 1.0 - smoothstep(0.0, 0.54, h_up);
	float night_damp = 1.0 - smoothstep(0.35, 0.80, nf) * 0.55;
	float day_w = 1.0 - smoothstep(0.20, 0.80, nf);
	float foot_melt = (1.0 - smoothstep(0.0, 0.44, h_up)) * night_damp;
	float foot_earth_grad = (1.0 - smoothstep(0.0, 0.28, h_up)) * day_w;
	float sil_edge_fade = 1.0 - smoothstep(0.45, 0.96, base_s.a);
	float upper_grad = smoothstep(0.26, 0.90, h_up);
	float ridge_dissolve = smoothstep(0.50, 0.96, h_up);
	float top_feather = clamp(sil_edge_fade * 0.96 + upper_grad * 0.46 + ridge_dissolve * 0.22, 0.0, 0.98) * night_damp;
	float haze_amt = clamp(mix(haze_depth * 0.88, 0.95, low_mist * 0.55) + w * 0.14, 0.0, 0.95);

	// Lowland DEM earth-haze harmonization + high-elevation aerial grounding (BUG-V022-P2-02 & v0.2.27)
	// Blends bottom base gently into warm-olive/blue-grey plain mist during Day/Sunset (0% at night)
	float aerial_elev = smoothstep(24.0, 48.0, CAMERA_POSITION_WORLD.y - v_scene_pos.y) * (1.0 - step(0.80, haze_depth));
	float aerial_foot_band = max(1.0 - smoothstep(0.0, 0.34, h_up), foot_melt * 0.85);
	vec3 earth_day = haze_col * vec3(0.75, 0.81, 0.70) + vec3(0.020, 0.026, 0.012) * (1.0 - w * 0.55);
	vec3 earth_sunset = haze_col * vec3(0.78, 0.75, 0.72);
	vec3 earth_haze = mix(earth_day, earth_sunset, sf * (1.0 - nf * 0.45));
	float ground_blend = clamp(foot_earth_grad * mix(0.46, 0.56, is_forest) + aerial_elev * aerial_foot_band * 0.55 * day_w, 0.0, 0.82);
	vec3 foot_haze_col = mix(haze_col, earth_haze, ground_blend);

	vec3 col = mix(lit_col, foot_haze_col, haze_amt);
	col = mix(col, foot_haze_col, clamp(foot_melt * 0.58 + foot_earth_grad * 0.22, 0.0, 0.82));
	col = mix(col, haze_col, clamp(top_feather * 0.88, 0.0, 0.94));
	if (skirt_t > 0.001) {
		vec3 abyss_day = mix(foot_haze_col, haze_col * vec3(0.84, 0.90, 0.97), 0.72);
		vec3 abyss_sun = mix(foot_haze_col, haze_col * vec3(0.86, 0.82, 0.86), 0.68);
		vec3 abyss_night = haze_col * vec3(0.72, 0.78, 0.90);
		vec3 abyss_col = mix(abyss_day, abyss_night, nf);
		abyss_col = mix(abyss_col, abyss_sun, sf * (1.0 - nf * 0.45));
		col = mix(col, abyss_col, skirt_t * 0.85);
	}

	// Crisp procedural distant Saigon/Bien Hoa city window micro-lights at night
	if (nf > 0.15 && win_strength > 0.01) {
		float win_night = smoothstep(0.15, 0.65, nf) * win_strength;
		float h_band = smoothstep(0.06, 0.18, h_up) * (1.0 - smoothstep(0.52, 0.80, h_up));
		float edge_guard = smoothstep(0.45, 0.85, base_s.a);

		vec2 win_uv = vec2(UV.x * 180.0, v_local * 64.0);
		vec2 cid = floor(win_uv);
		vec2 f = fract(win_uv);
		float pane = step(0.24, f.x) * step(f.x, 0.76) * step(0.28, f.y) * step(f.y, 0.72);
		float bldg_lit = step(0.32, hash11(floor(UV.x * 30.0) + 19.0));
		float thresh = mix(0.93, 0.75, win_strength);
		float is_lit = step(thresh, hash21(cid)) * bldg_lit * pane;

		float tint_rnd = hash21(cid + vec2(17.3, 41.9));
		vec3 win_col = mix(vec3(1.32, 0.86, 0.36), vec3(0.92, 1.00, 1.26), step(0.62, tint_rnd));
		float dist_glow = mix(1.08, 0.66, haze_depth) * mix(1.0, 0.80, w);
		col += win_col * is_lit * win_night * h_band * edge_guard * dist_glow;
	}

	float end_fade = clamp(COLOR.a, 0.0, 1.0);
	col = mix(haze_col, col, smoothstep(0.0, 0.65, end_fade));

	ALBEDO = clamp(col, vec3(0.012), vec3(2.4));
	ALPHA = base_s.a * smoothstep(0.0, 0.35, end_fade);
	ALPHA_SCISSOR_THRESHOLD = 0.45;
}
