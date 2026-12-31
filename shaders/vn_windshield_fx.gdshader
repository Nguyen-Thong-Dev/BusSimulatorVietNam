shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_disabled;

// 1P Curved Laminated Windshield Sheen, Dash Reflection & Crossed-X Wiper Raindrop FX (v0.1.28)
// Forward Mobile Metal/Vulkan safe: 0 extra textures, NO hint_screen_texture, strictly ascending smoothstep edges.
// Rendered exclusively on VISUAL_LAYER_COCKPIT (1P only; 0 DC in 3P & Mirrors).

uniform float wetness = 0.0;
uniform float wiper_angle_deg = 0.0;
uniform float wiper_level = 0.0;
uniform float wiper_clear_mask = 0.0;
uniform float night_factor = 0.0;

float hash21(vec2 p) {
	vec2 q = fract(p * vec2(123.34, 456.21));
	q += dot(q, q + 45.32);
	return fract(q.x * q.y);
}

vec2 hash22(vec2 p) {
	float n = hash21(p);
	return vec2(n, hash21(p + vec2(17.13, 31.71) + n));
}

// Layer 1: Fine static & slowly coalescing rain droplets with optical meniscus highlight
vec2 eval_fine_droplets(vec2 uv, float t, float wet) {
	vec2 grid = vec2(46.0, 29.0);
	vec2 st = uv * grid;
	vec2 id = floor(st);
	vec2 f = fract(st) - 0.5;

	vec2 rnd = hash22(id);
	float rnd3 = hash21(id + vec2(9.2, 23.7));
	float spawn_prob = mix(0.28, 0.82, wet);
	float active = step(1.0 - spawn_prob, rnd3);

	// Subtle slow coalescing pulse & micro-sag
	float pulse = 0.72 + 0.28 * sin(t * (0.45 + rnd.x * 0.55) + rnd.y * 6.28318);
	vec2 center = (rnd - 0.5) * 0.56;
	vec2 d = f - center;
	// Slightly elongated vertically by gravity
	vec2 d_shaped = vec2(d.x, d.y * 0.86);
	float dist = length(d_shaped);
	float radius = mix(0.11, 0.22, rnd.x) * pulse;

	float body = (1.0 - smoothstep(radius * 0.55, radius, dist)) * active;
	// Top-left sky reflection + bottom-right caustic meniscus rim
	float top_glint = (1.0 - smoothstep(radius * 0.14, radius * 0.52, length(d_shaped - vec2(-radius * 0.26, radius * 0.24)))) * active;
	float bot_rim = smoothstep(radius * 0.42, radius * 0.78, dist) * (1.0 - smoothstep(radius * 0.78, radius * 1.04, dist)) * smoothstep(-0.08, 0.14, d.x - d.y) * active;
	return vec2(body, clamp(top_glint * 0.95 + bot_rim * 0.75, 0.0, 1.0));
}

// Layer 2: Larger gravity-sliding rain streaks running downward (-UV.y) leaving damp trails
vec2 eval_sliding_streaks(vec2 uv, float t, float wet) {
	vec2 grid = vec2(19.0, 8.5);
	float col_id = floor(uv.x * grid.x);
	float col_rnd = hash21(vec2(col_id, 13.7));
	float col_rnd2 = hash21(vec2(col_id, 71.3));

	float speed = (0.18 + 0.22 * col_rnd) * mix(0.65, 1.20, wet);
	// Adding +t moves constant fract() downward along -UV.y (top -> bottom)
	float y_scroll = uv.y * grid.y + t * speed + col_rnd2 * 7.0;
	float row_id = floor(y_scroll);
	float cell_y = fract(y_scroll);

	vec2 cid = vec2(col_id, row_id);
	vec2 rnd = hash22(cid + vec2(3.1, 5.7));
	float active = step(mix(0.66, 0.26, wet), rnd.x);

	// Gentle organic wobble as droplet runs down curved glass
	float wobble = sin(uv.y * 26.0 + col_id * 3.7 + rnd.y * 6.28318) * 0.11;
	float cell_x = fract(uv.x * grid.x) - 0.5;
	float drop_x = (rnd.y - 0.5) * 0.46 + wobble;

	// Head droplet sits near lower-mid cell_y; damp trail extends upward (+cell_y) behind it
	float head_y = 0.24 + 0.14 * sin(t * 0.8 + rnd.y * 6.28318);
	vec2 dh = vec2((cell_x - drop_x) * 1.35, (cell_y - head_y) * 1.15);
	float head_r = mix(0.14, 0.22, rnd.y);
	float head_mask = (1.0 - smoothstep(head_r * 0.45, head_r, length(dh))) * active;
	float head_glint = (1.0 - smoothstep(head_r * 0.12, head_r * 0.48, length(dh - vec2(-head_r * 0.22, head_r * 0.22)))) * active;

	// Narrow wet trail directly above the sliding head (cell_y > head_y)
	float above_head = smoothstep(head_y - 0.02, head_y + 0.05, cell_y) * (1.0 - smoothstep(0.62, 0.96, cell_y));
	float trail_w = mix(0.068, 0.028, smoothstep(head_y, 0.92, cell_y));
	float trail_core = (1.0 - smoothstep(trail_w * 0.35, trail_w, abs(cell_x - drop_x))) * above_head * active;

	// Tiny beaded droplets clinging along the trail
	float bead_y = fract(cell_y * 6.0) - 0.5;
	float bead_d = length(vec2((cell_x - drop_x) * 1.8, bead_y * 0.65));
	float trail_beads = (1.0 - smoothstep(0.05, 0.11, bead_d)) * above_head * active * 0.65;

	float combined_mask = clamp(head_mask + trail_core * 0.38 + trail_beads * 0.45, 0.0, 1.0);
	float combined_spec = clamp(head_glint + trail_beads * 0.55 + trail_core * 0.22, 0.0, 1.0);
	return vec2(combined_mask, combined_spec);
}

void fragment() {
	float w = clamp(wetness, 0.0, 1.0);
	float nf = clamp(night_factor, 0.0, 1.0);
	float rain_amt = smoothstep(0.03, 0.12, w);

	// Curved laminated automotive glass grazing Fresnel + arched lower dashboard & binnacle hump
	// + subtle A-pillar side-edge reflection (fades cleanly above UV.y > 0.30; center sightline crystal clear)
	float ndotv = clamp(abs(dot(normalize(NORMAL), normalize(VIEW))), 0.0, 1.0);
	float fresnel = pow(1.0 - ndotv, 3.0);
	float horiz_curve = smoothstep(0.32, 0.50, abs(UV.x - 0.5));
	float center_sight = smoothstep(0.26, 0.36, UV.y)
		* (1.0 - smoothstep(0.82, 0.94, UV.y))
		* smoothstep(0.08, 0.18, UV.x)
		* (1.0 - smoothstep(0.82, 0.92, UV.x));

	// Arched wrap-around dashboard silhouette + driver-side (left, u ~ 0.27) instrument binnacle hump
	float u_clamped = clamp(UV.x, 0.0, 1.0);
	float binnacle_dx = (u_clamped - 0.27) / 0.135;
	float binnacle_hump = exp(-binnacle_dx * binnacle_dx) * 0.072;
	float dash_arch = 0.165 + 0.030 * sin(u_clamped * 3.14159) + binnacle_hump;
	float dash_edge_hi = clamp(dash_arch + 0.03, 0.16, 0.30);
	float dash_band = (1.0 - smoothstep(0.02, dash_edge_hi, UV.y)) * (1.0 - smoothstep(0.24, 0.30, UV.y));
	float dash_vent_rib = 0.90 + 0.10 * cos((u_clamped - 0.5) * 20.0) * (1.0 - smoothstep(0.02, 0.14, UV.y));
	float dash_base_rim = (1.0 - smoothstep(0.0, 0.07, UV.y)) * 0.22;
	float dash_refl = clamp(dash_band * dash_vent_rib + dash_base_rim, 0.0, 1.0) * mix(1.0, 0.24, nf);

	// Subtle A-pillar inner trim reflection along left/right curved windshield edges
	float pillar_l = 1.0 - smoothstep(0.015, 0.105, UV.x);
	float pillar_r = smoothstep(0.895, 0.985, UV.x);
	float pillar_refl = max(pillar_l, pillar_r) * (0.45 + 0.55 * (1.0 - smoothstep(0.22, 0.85, UV.y))) * mix(0.68, 0.22, nf);

	// Subtle upper header grazing sheen near roof sun-visor edge
	float top_band = smoothstep(0.86, 0.99, UV.y) * mix(0.50, 0.16, nf);

	vec3 sky_sheen_col = mix(vec3(0.78, 0.87, 0.96), vec3(0.18, 0.26, 0.42), nf);
	vec3 dash_refl_col = mix(vec3(0.40, 0.38, 0.35), vec3(0.13, 0.15, 0.19), nf);
	// Soft night instrument binnacle backlight bounce along lowest driver-side glass margin
	float binnacle_night_glow = clamp(binnacle_hump * 12.0, 0.0, 1.0) * (1.0 - smoothstep(0.01, 0.19, UV.y)) * nf;
	dash_refl_col += vec3(0.10, 0.20, 0.34) * binnacle_night_glow * 0.35;
	vec3 pillar_refl_col = mix(vec3(0.28, 0.29, 0.31), vec3(0.09, 0.11, 0.15), nf);

	float grazing_fresnel = fresnel * mix(0.054, 0.028, center_sight) * (1.0 + horiz_curve * 0.35);
	float dry_alpha = clamp(0.015 + grazing_fresnel + dash_refl * 0.036 + pillar_refl * 0.024 + top_band * 0.016, 0.015, 0.095);
	vec3 dry_col = mix(sky_sheen_col, dash_refl_col, clamp(dash_refl * 0.72, 0.0, 0.78));
	dry_col = mix(dry_col, pillar_refl_col, clamp(pillar_refl * 0.58, 0.0, 0.60));

	vec3 final_col = dry_col;
	float final_alpha = dry_alpha;
	vec3 final_emis = vec3(0.0);
	float final_rough = 0.04;

	if (rain_amt > 0.001) {
		// Crossed-X Dual Wiper Sweep Arcs matching Wiper_L (0.11, 0.04) & Wiper_R (0.89, 0.04)
		vec2 piv_l = vec2(0.11, 0.04);
		vec2 piv_r = vec2(0.89, 0.04);
		vec2 aspect_scale = vec2(1.24, 0.80);

		vec2 dl = (UV - piv_l) * aspect_scale;
		vec2 dr = vec2(piv_r.x - UV.x, UV.y - piv_r.y) * aspect_scale;
		float rl = length(dl);
		float rr = length(dr);
		float angl = (rl > 1e-4) ? atan(dl.y, dl.x) : 0.0;
		float angr = (rr > 1e-4) ? atan(dr.y, dr.x) : 0.0;

		float rad_l = smoothstep(0.09, 0.13, rl) * (1.0 - smoothstep(0.66, 0.70, rl));
		float rad_r = smoothstep(0.09, 0.13, rr) * (1.0 - smoothstep(0.66, 0.70, rr));
		float arc_l = rad_l * smoothstep(0.16, 0.22, angl) * (1.0 - smoothstep(1.46, 1.54, angl));
		float arc_r = rad_r * smoothstep(0.16, 0.22, angr) * (1.0 - smoothstep(1.46, 1.54, angr));
		float in_wiper_zone = clamp(max(arc_l, arc_r), 0.0, 1.0);

		float blade_rad = radians(11.8 + clamp(wiper_angle_deg, 0.0, 73.0));
		float d_blade_l = abs(angl - blade_rad);
		float d_blade_r = abs(angr - blade_rad);
		float wiper_active = smoothstep(0.25, 0.75, wiper_level);

		// Crisp thin wet-film edge pushed along the sweeping wiper blade
		float edge_l = (1.0 - smoothstep(0.006, 0.036, d_blade_l)) * rad_l;
		float edge_r = (1.0 - smoothstep(0.006, 0.036, d_blade_r)) * rad_r;
		float blade_edge = clamp(max(edge_l, edge_r), 0.0, 1.0) * wiper_active;

		// Clear raindrops inside dual wiper sweep arcs (heavier outside top corners/edges)
		float clear_eff = clamp(wiper_clear_mask, 0.0, 1.0);
		float near_blade_boost = clamp(max(
			(1.0 - smoothstep(0.015, 0.14, d_blade_l)) * rad_l,
			(1.0 - smoothstep(0.015, 0.14, d_blade_r)) * rad_r
		), 0.0, 1.0) * wiper_active * 0.22;
		float drop_keep = clamp(1.0 - in_wiper_zone * clamp(clear_eff + near_blade_boost, 0.0, 1.0) * 0.88, 0.10, 1.0);
		float corner_boost = mix(1.22, 1.0, in_wiper_zone);

		// Evaluate procedural fine droplets + downward gravity streaks
		vec2 fine = eval_fine_droplets(UV, TIME, w);
		vec2 streak = eval_sliding_streaks(UV, TIME, w);

		float drop_body = clamp((fine.x * 0.65 + streak.x * 0.90) * corner_boost, 0.0, 1.0) * drop_keep * rain_amt;
		float drop_spec = clamp((fine.y * 0.78 + streak.y * 1.00) * corner_boost, 0.0, 1.0) * drop_keep * rain_amt;

		// Subtle damp glass film (<= 0.06 inside wiped zone so forward driving stays crystal clear)
		float wiped_film = mix(0.048, 0.018, clear_eff) * rain_amt * in_wiper_zone;
		float unwiped_film = 0.072 * rain_amt * (1.0 - in_wiper_zone);
		float blade_film = blade_edge * 0.11 * rain_amt;

		vec3 drop_tint = mix(vec3(0.46, 0.54, 0.62), vec3(0.16, 0.22, 0.34), nf);
		vec3 spec_tint = mix(vec3(0.95, 0.98, 1.0), vec3(0.70, 0.80, 0.96), nf);
		vec3 rain_col = mix(drop_tint, spec_tint, clamp(drop_spec * 1.15 + blade_edge * 0.65, 0.0, 1.0));

		float rain_alpha = clamp(wiped_film + unwiped_film + blade_film + drop_body * 0.19 + drop_spec * 0.24, 0.0, 0.42);
		float total_alpha = clamp(max(dry_alpha, rain_alpha), 0.015, 0.42);

		float rain_mix = clamp(rain_alpha / max(total_alpha, 0.001), 0.0, 1.0);
		final_col = mix(dry_col, rain_col, rain_mix);
		final_alpha = total_alpha;

		// Crisp optical droplet glints visible against dark road at Sunset/Night without washing out vision
		float glint_energy = mix(0.18, 0.32, nf);
		final_emis = spec_tint * (drop_spec * glint_energy + blade_edge * 0.10 * rain_amt);
		final_rough = mix(0.04, 0.018, clamp(drop_spec + blade_edge, 0.0, 1.0));
	}

	ALBEDO = final_col;
	METALLIC = 0.02;
	ROUGHNESS = final_rough;
	SPECULAR = 0.88;
	EMISSION = final_emis;
	ALPHA = final_alpha;
}
