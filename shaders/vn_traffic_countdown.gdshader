shader_type spatial;
render_mode unshaded, cull_disabled;

// Zero-SubViewport Live Vietnamese Traffic Light & 2-Digit 7-Segment LED Countdown Shader (ADR-0008 Rev 3).
// Forward Mobile GLSL (0 SubViewports, 0 textures, 0 leaks):
//   - Left region  (UV.x <= 0.43): Dark housing bezel + 3 circular LED lenses (Red / Yellow / Green).
//   - Right region (UV.x >= 0.45): Framed black LED panel + crisp 2-digit 7-segment countdown (25..01 / 03..01 / 22..01).
//   - Per-instance phase offset via MultiMesh INSTANCE_CUSTOM.r * 50.0 (gracefully falls back to 0.0).
//   - Controlled HDR luminance (0.02..2.60) for daylight sharpness & clean night AgX bloom.

uniform float cycle_green_s = 25.0;
uniform float cycle_yellow_s = 3.0;
uniform float cycle_red_s = 22.0;
uniform float night_factor = 0.0;
uniform float global_phase_offset = 0.0;

varying float v_phase;

// 7-segment bitmasks: bit0=a(top), bit1=b(tr), bit2=c(br), bit3=d(bot), bit4=e(bl), bit5=f(tl), bit6=g(mid)
int get_digit_mask(int d) {
	if (d == 0) return 63;
	if (d == 1) return 6;
	if (d == 2) return 91;
	if (d == 3) return 79;
	if (d == 4) return 102;
	if (d == 5) return 109;
	if (d == 6) return 125;
	if (d == 7) return 7;
	if (d == 8) return 127;
	return 111;
}

void vertex() {
	v_phase = INSTANCE_CUSTOM.r * 50.0;
}

float seg_h_sd(vec2 p, float cy) {
	float dx_uv = abs(p.x - 0.5) * 0.21;
	float dy_uv = abs(p.y - cy) * 0.68;
	float edge_x = dx_uv - 0.072 + dy_uv * 0.72;
	float edge_y = dy_uv - 0.034;
	return max(edge_x, edge_y);
}

float seg_v_sd(vec2 p, float cx, float cy) {
	float dx_uv = abs(p.x - cx) * 0.21;
	float dy_uv = abs(p.y - cy) * 0.68;
	float edge_x = dx_uv - 0.025;
	float edge_y = dy_uv - 0.130 + dx_uv * 0.72;
	return max(edge_x, edge_y);
}

// Returns vec2(lit_mask, ghost_mask) inside digit box [bmin..bmax] (UV.y = 0 top, 1 bottom)
vec2 eval_7seg_digit(vec2 uv, vec2 bmin, vec2 bmax, int digit) {
	if (uv.x < bmin.x || uv.x > bmax.x || uv.y < bmin.y || uv.y > bmax.y) {
		return vec2(0.0);
	}
	vec2 p = (uv - bmin) / (bmax - bmin);
	int mask = get_digit_mask(clamp(digit, 0, 9));

	float s_a = 1.0 - smoothstep(-0.003, 0.003, seg_h_sd(p, 0.075));
	float s_b = 1.0 - smoothstep(-0.003, 0.003, seg_v_sd(p, 0.86, 0.285));
	float s_c = 1.0 - smoothstep(-0.003, 0.003, seg_v_sd(p, 0.86, 0.715));
	float s_d = 1.0 - smoothstep(-0.003, 0.003, seg_h_sd(p, 0.925));
	float s_e = 1.0 - smoothstep(-0.003, 0.003, seg_v_sd(p, 0.14, 0.715));
	float s_f = 1.0 - smoothstep(-0.003, 0.003, seg_v_sd(p, 0.14, 0.285));
	float s_g = 1.0 - smoothstep(-0.003, 0.003, seg_h_sd(p, 0.500));

	float ghost = max(max(max(s_a, s_b), max(s_c, s_d)), max(max(s_e, s_f), s_g));
	float lit = 0.0;
	if ((mask & 1) != 0) lit = max(lit, s_a);
	if ((mask & 2) != 0) lit = max(lit, s_b);
	if ((mask & 4) != 0) lit = max(lit, s_c);
	if ((mask & 8) != 0) lit = max(lit, s_d);
	if ((mask & 16) != 0) lit = max(lit, s_e);
	if ((mask & 32) != 0) lit = max(lit, s_f);
	if ((mask & 64) != 0) lit = max(lit, s_g);
	return vec2(lit, ghost);
}

vec4 eval_signal_lens(vec2 uv, vec2 center, float radius, bool is_on, vec3 on_col, vec3 off_col, float nf) {
	vec2 rel = uv - center;
	float d = length(rel);
	float ring_mask = 1.0 - smoothstep(radius + 0.008, radius + 0.016, d);
	float lens_mask = 1.0 - smoothstep(radius - 0.011, radius + 0.002, d);
	if (ring_mask <= 0.001) {
		return vec4(0.0);
	}
	float radial = 1.0 - smoothstep(0.0, radius, d);
	vec2 led_cell = fract(uv * 76.0) - 0.5;
	float dot_m = 1.0 - smoothstep(0.24, 0.44, length(led_cell));
	float hood = mix(0.84, 1.0, smoothstep(-radius, -radius * 0.15, rel.y));

	vec3 inner_col;
	if (is_on) {
		float hdr_boost = mix(1.90, 2.38, nf);
		vec3 lin_on = pow(on_col, vec3(1.85));
		inner_col = lin_on * hdr_boost * mix(0.70, 1.04, radial) * mix(0.80, 1.06, dot_m) * hood;
	} else {
		vec3 lin_off = pow(off_col, vec3(1.45));
		inner_col = lin_off * mix(0.75, 1.05, radial) * mix(0.88, 1.02, dot_m) * hood;
	}
	vec3 ring_col = vec3(0.06, 0.065, 0.075);
	vec3 out_col = mix(ring_col, inner_col, lens_mask);
	return vec4(out_col, ring_mask);
}

void fragment() {
	vec2 uv = clamp(UV, vec2(0.0), vec2(1.0));
	float nf = clamp(night_factor, 0.0, 1.0);

	float g_s = max(1.0, cycle_green_s);
	float y_s = max(1.0, cycle_yellow_s);
	float r_s = max(1.0, cycle_red_s);
	float total_s = g_s + y_s + r_s;
	float t = mod(TIME + global_phase_offset + v_phase, total_s);

	int phase = 0;
	float rem = 1.0;
	vec3 active_col = vec3(1.0, 0.12, 0.06);
	if (t < g_s) {
		phase = 2;
		rem = ceil(g_s - t);
		active_col = vec3(0.08, 1.0, 0.34);
	} else if (t < g_s + y_s) {
		phase = 1;
		rem = ceil(g_s + y_s - t);
		active_col = vec3(1.0, 0.72, 0.05);
	} else {
		phase = 0;
		rem = ceil(total_s - t);
		active_col = vec3(1.0, 0.12, 0.06);
	}

	// Base dark housing bezel across panel
	vec3 col = vec3(0.03, 0.035, 0.04);

	if (uv.x <= 0.43) {
		// Subtle metallic housing border around signal column
		float border_l = step(0.018, uv.x) * step(uv.x, 0.415) * step(0.020, uv.y) * step(uv.y, 0.980);
		col = mix(vec3(0.075, 0.080, 0.090), col, border_l);

		vec4 l_red = eval_signal_lens(uv, vec2(0.21, 0.18), 0.135, phase == 0, vec3(1.0, 0.12, 0.06), vec3(0.10, 0.02, 0.02), nf);
		vec4 l_yel = eval_signal_lens(uv, vec2(0.21, 0.50), 0.135, phase == 1, vec3(1.0, 0.72, 0.05), vec3(0.09, 0.07, 0.01), nf);
		vec4 l_grn = eval_signal_lens(uv, vec2(0.21, 0.82), 0.135, phase == 2, vec3(0.08, 1.0, 0.34), vec3(0.015, 0.08, 0.03), nf);

		col = mix(col, l_red.rgb, l_red.a);
		col = mix(col, l_yel.rgb, l_yel.a);
		col = mix(col, l_grn.rgb, l_grn.a);
	} else if (uv.x >= 0.45) {
		// Right region: framed black LED countdown screen with 2-digit 7-segment display (09..01 leading zero)
		bool in_frame = (uv.x >= 0.455 && uv.x <= 0.990 && uv.y >= 0.040 && uv.y <= 0.960);
		bool in_screen = (uv.x >= 0.470 && uv.x <= 0.975 && uv.y >= 0.056 && uv.y <= 0.944);
		if (in_screen) {
			vec3 scr = vec3(0.02, 0.022, 0.028);
			int sec = clamp(int(rem + 0.001), 0, 99);
			int tens = sec / 10;
			int ones = sec % 10;

			vec2 d_tens = eval_7seg_digit(uv, vec2(0.50, 0.16), vec2(0.71, 0.84), tens);
			vec2 d_ones = eval_7seg_digit(uv, vec2(0.74, 0.16), vec2(0.95, 0.84), ones);
			float ghost = max(d_tens.y, d_ones.y);
			float lit = max(d_tens.x, d_ones.x);

			vec2 seg_cell = fract(uv * 96.0) - 0.5;
			float seg_led = mix(0.88, 1.05, 1.0 - smoothstep(0.24, 0.45, length(seg_cell)));
			vec3 lin_active = pow(active_col, vec3(1.85));
			vec3 ghost_col = vec3(0.036) + lin_active * 0.008;
			vec3 lit_col = lin_active * mix(2.2, 2.6, nf) * seg_led;

			scr = mix(scr, ghost_col, ghost);
			scr = mix(scr, lit_col, lit);
			col = scr;
		} else if (in_frame) {
			col = vec3(0.14, 0.15, 0.17);
		}
	}

	ALBEDO = clamp(col, vec3(0.02), vec3(2.60));
}
