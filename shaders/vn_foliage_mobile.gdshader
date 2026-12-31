shader_type spatial;
render_mode cull_disabled, depth_draw_opaque;

// Mobile Foliage Shader (v0.2.24 Pre-Release Overhaul - Forward Mobile Metal/Vulkan/GLES3 safe)
// - Alpha-scissor foliage (0 transparent overdraw, casts & receives double-sided shadows).
// - Organic per-instance wind sway anchored by MODEL_MATRIX[3].xz with firmly locked roots
//   and strictly 0.0 displacement when wind_strength <= 0.001 (Low graphics tier).
// - Local height-based self-shadowing AO grounds lower foliage cores & prevents plastic foam glow.
// - Subtle view-space upward-hemisphere normal blending smooths front/back faces cleanly.
// - Native Forward Mobile PBR BACKLIGHT modulated by h_ao highlights only sunlit outer leaves.

uniform sampler2D albedo_tex : source_color, filter_linear_mipmap, repeat_disable;
uniform vec4 albedo_tint : source_color = vec4(1.0, 1.0, 1.0, 1.0);
uniform float alpha_scissor_threshold : hint_range(0.05, 0.85) = 0.28;
uniform float roughness_val : hint_range(0.3, 1.0) = 0.84;
uniform float backlight_strength : hint_range(0.0, 1.0) = 0.16;
uniform float hemisphere_up_blend : hint_range(0.0, 0.9) = 0.28;
uniform float height_ao_strength : hint_range(0.0, 0.75) = 0.46;
uniform float height_ao_height : hint_range(0.5, 16.0) = 5.5;
uniform float wind_strength : hint_range(0.0, 1.5) = 0.65;
uniform float wind_speed : hint_range(0.1, 4.0) = 1.45;
uniform float wind_height_start : hint_range(0.0, 5.0) = 0.35;
uniform float wind_height_scale : hint_range(0.5, 16.0) = 6.0;

varying float v_local_y;

void vertex() {
	v_local_y = VERTEX.y;
	if (wind_strength > 0.001) {
		float h_mask = clamp((VERTEX.y - wind_height_start) / max(wind_height_scale, 0.25), 0.0, 1.0);
		h_mask = h_mask * h_mask;
		if (h_mask > 0.0001) {
			vec2 wp = MODEL_MATRIX[3].xz;
			float inst_phase = fract(wp.x * 0.073 + wp.y * 0.091) * 6.2831853;
			float local_phase = VERTEX.x * 0.65 + VERTEX.z * 0.52 + VERTEX.y * 0.28;
			float t = TIME * wind_speed;

			// Gentle primary breeze + secondary gust ripple along local X & Z
			float gust_env = 0.72 + 0.28 * sin(t * 0.43 + inst_phase * 0.5);
			float wave_x = sin(t + inst_phase) + 0.35 * sin(t * 2.15 + inst_phase * 1.7 + local_phase);
			float wave_z = cos(t * 0.87 + inst_phase * 1.3) + 0.30 * sin(t * 1.85 + inst_phase * 0.9 - local_phase * 0.8);

			float sway_amp = 0.055 * wind_strength * h_mask * gust_env;
			VERTEX.x += wave_x * sway_amp;
			VERTEX.z += wave_z * sway_amp * 0.82;
		}
	}
}

void fragment() {
	vec4 tex = texture(albedo_tex, UV);
	ALPHA = tex.a;
	ALPHA_SCISSOR_THRESHOLD = alpha_scissor_threshold;

	float h_ao = mix(1.0 - height_ao_strength, 1.0, smoothstep(0.15, max(height_ao_height, 0.5), v_local_y));
	vec3 ao_rgb = max(COLOR.rgb * h_ao, vec3(0.20));
	vec3 base_albedo = tex.rgb * albedo_tint.rgb * ao_rgb;
	ALBEDO = base_albedo;
	METALLIC = 0.0;
	ROUGHNESS = roughness_val;
	SPECULAR = 0.08;

	// Godot 4 flips NORMAL for backfaces under cull_disabled; subtle upward blend smooths
	// layered leaf cards cleanly while preserving 3D directional canopy shading.
	vec3 up_view = normalize((VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz);
	vec3 blended_n = mix(NORMAL, up_view, clamp(hemisphere_up_blend, 0.0, 0.9));
	float n_len_sq = dot(blended_n, blended_n);
	NORMAL = (n_len_sq > 1e-4) ? (blended_n * inversesqrt(n_len_sq)) : up_view;

	// Modulate sunlit translucency by h_ao so dark lower/inner foliage cores never glow
	BACKLIGHT = base_albedo * vec3(1.18, 1.15, 0.68) * (backlight_strength * clamp(h_ao, 0.22, 1.0));
}
