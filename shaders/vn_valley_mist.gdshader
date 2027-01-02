shader_type spatial;
render_mode unshaded, blend_mix, depth_draw_never, cull_disabled;

// Lightweight Forward Mobile Highland Chasm Valley-Mist Sheet (v0.2.28 — ADR-0008 Rev 6.6)
// Pure-ALU drifting wispy cloud/mist layer (+1 DC when present, 0 textures, +0 MB VRAM,
// 0 Volumetric Fog, floating-origin rebase-safe via global bsvn_world_origin_offset).
// Vertex COLOR encoding:
//   COLOR.r = polygon interior edge fade (0.0 perimeter .. 1.0 interior)
//   COLOR.g = per-sheet noise phase seed
//   COLOR.a = sheet base opacity

global uniform float bsvn_night_factor;
global uniform vec3 bsvn_world_origin_offset;

uniform float night_factor = -1.0;
uniform float sunset_factor = -1.0;
uniform float wetness = 0.0;
uniform float drift_speed = 0.018;
uniform float cloud_scale = 0.0095;

varying vec3 v_world_pos;
varying float v_view_dist;

float hash21(vec2 p) {
	vec3 p3 = fract(vec3(mod(p, 2048.0).xyx) * vec3(0.1031, 0.1030, 0.0973));
	p3 += dot(p3, p3.yzx + 33.33);
	return fract((p3.x + p3.y) * p3.z);
}

float vnoise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	vec2 u = f * f * (3.0 - 2.0 * f);
	float a = hash21(i);
	float b = hash21(i + vec2(1.0, 0.0));
	float c = hash21(i + vec2(0.0, 1.0));
	float d = hash21(i + vec2(1.0, 1.0));
	return mix(mix(a, b, u.x), mix(c, d, u.x), u.y);
}

void vertex() {
	vec3 scene_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_world_pos = scene_pos + bsvn_world_origin_offset;
	v_view_dist = length(CAMERA_POSITION_WORLD - scene_pos);
}

void fragment() {
	float nf = (night_factor >= 0.0) ? clamp(night_factor, 0.0, 1.0) : clamp(bsvn_night_factor, 0.0, 1.0);
	float auto_sf = smoothstep(0.02, 0.14, nf) * (1.0 - smoothstep(0.55, 0.85, nf));
	float sf = (sunset_factor >= 0.0) ? clamp(sunset_factor, 0.0, 1.0) : auto_sf;
	float w = clamp(wetness, 0.0, 1.0);

	vec2 seed_off = vec2(COLOR.g * 37.1, COLOR.g * 23.7);
	vec2 p = v_world_pos.xz * cloud_scale + seed_off;
	vec2 drift1 = vec2(TIME * drift_speed, TIME * drift_speed * 0.42);
	vec2 drift2 = vec2(-TIME * drift_speed * 0.65, TIME * drift_speed * 0.78);
	float n1 = vnoise(p + drift1);
	float n2 = vnoise(p * 2.15 + drift2 + vec2(n1 * 0.85, -n1 * 0.55));
	float n3 = vnoise(p * 4.30 - drift1 * 1.3 + vec2(n2 * 0.45));
	float wisp = clamp(n1 * 0.48 + n2 * 0.36 + n3 * 0.16, 0.0, 1.0);
	float cloud_mask = smoothstep(0.32, 0.84, wisp);

	float er = clamp(COLOR.r, 0.0, 1.0);
	float edge_pow = er * er;
	float edge = smoothstep(0.10, 0.88, edge_pow * (0.58 + 0.65 * wisp));
	float near_fade = smoothstep(22.0, 75.0, v_view_dist);
	float far_fade = 1.0 - smoothstep(1050.0, 1480.0, v_view_dist);

	vec3 col_day = mix(vec3(0.90, 0.94, 0.98), vec3(0.72, 0.77, 0.82), w * 0.45);
	vec3 col_sunset = mix(vec3(0.98, 0.78, 0.62), vec3(0.72, 0.58, 0.56), w * 0.40);
	vec3 col_night = vec3(0.060, 0.085, 0.150);
	vec3 mist_col = mix(col_day, col_night, nf);
	mist_col = mix(mist_col, col_sunset, sf * (1.0 - nf * 0.45));
	mist_col *= mix(0.92, 1.08, smoothstep(0.30, 0.82, n2));

	float opacity = clamp(COLOR.a, 0.0, 0.85) * mix(1.0, 0.55, nf);
	ALBEDO = mist_col;
	ALPHA = clamp(opacity * edge * cloud_mask * near_fade * far_fade, 0.0, 0.70);
}
