shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_back;

// Lightweight Volumetric Fresnel-Faded Twin Bi-LED Headlight Beam Cone (v0.2.5 — BUG-V025-P1-02)
// - Pure 3P / Photo Mode cosmetic cone (+1 DC when ON in 3P, strictly 0 DC in 1P and OFF).
// - Smooth Fresnel rim fade (pow(|N.V|, fresnel_power)) eliminates hard polygonal cone edges
//   from every orbit angle; longitudinal fade softens bumper exit and far tip cleanly.

uniform vec4 beam_color : source_color = vec4(1.0, 0.97, 0.90, 0.14);
uniform float fresnel_power : hint_range(1.0, 6.0) = 2.6;
uniform float length_power : hint_range(1.0, 4.0) = 1.9;

void fragment() {
	float ndotv = clamp(abs(dot(normalize(NORMAL), normalize(VIEW))), 0.0, 1.0);
	float edge_soft = pow(ndotv, fresnel_power);
	float t = clamp(UV.y, 0.0, 1.0);
	float tip_fade = pow(1.0 - t, length_power);
	float base_fade = smoothstep(0.0, 0.10, t);
	float alpha = beam_color.a * COLOR.a * edge_soft * tip_fade * base_fade;
	ALBEDO = beam_color.rgb;
	ALPHA = alpha;
}
