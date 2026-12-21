shader_type sky;

// Vietnamese Tropical Photographic Sky Shader (v0.1.7, Forward Mobile Vulkan/Metal Safe)
// - 2K equirectangular cloud panorama with gentle yaw drift (disabled during cubemap pass)
// - Subtle physical sun/moon disc & Mie scattering aligned with LIGHT0_DIRECTION
// - Smooth atmospheric horizon haze blend matching Environment.fog_light_color
// - Dynamic wet-weather overcast desaturation & ADR-0004 highlight ceiling guard

uniform sampler2D sky_panorama : source_color, filter_linear, repeat_enable;
uniform float cloud_drift_speed = 0.0022;
uniform float sky_energy = 1.0;
uniform vec3 sky_tint : source_color = vec3(1.0, 1.0, 1.0);
uniform vec3 horizon_haze_color : source_color = vec3(0.62, 0.74, 0.84);
uniform float horizon_haze_strength = 0.35;
uniform vec3 sun_disc_color : source_color = vec3(1.0, 0.95, 0.84);
uniform float sun_disc_size = 0.022;
uniform float sun_halo_strength = 0.30;
uniform float wetness_overcast = 0.0;

const float INV_TAU = 0.15915494309;
const float INV_PI = 0.31830988618;

void sky() {
	vec3 dir = normalize(EYEDIR);

	// Guard atan(0.0, 0.0) at exact zenith/nadir to avoid NaN on mobile Metal/Vulkan GPUs.
	float horiz_len_sq = dir.x * dir.x + dir.z * dir.z;
	float phi = (horiz_len_sq > 1e-8) ? atan(dir.x, -dir.z) : 0.0;
	float theta = acos(clamp(dir.y, -1.0, 1.0));

	// Keep sky radiance cubemap rock-solid without shimmer by drifting clouds only on view pass.
	float drift = AT_CUBEMAP_PASS ? 0.0 : (cloud_drift_speed * TIME);
	float u = fract(phi * INV_TAU + 0.5 + drift);
	float v = clamp(theta * INV_PI, 0.002, 0.998);

	// Use LOD 0 explicitly to avoid derivative seam line across the atan wrap boundary.
	vec3 col = textureLod(sky_panorama, vec2(u, v), 0.0).rgb * sky_tint * sky_energy;

	float wet = clamp(wetness_overcast, 0.0, 1.0);
	float overcast_sun_atten = 1.0 - wet * 0.72;

	// Subtle physical sun/moon disc & Mie glow aligned with primary DirectionalLight3D.
	if (LIGHT0_ENABLED) {
		vec3 sun_dir = normalize(LIGHT0_DIRECTION);
		float above_horizon = smoothstep(-0.04, 0.08, dir.y) * smoothstep(-0.04, 0.08, sun_dir.y);
		if (above_horizon > 0.001) {
			float sun_cos = clamp(dot(dir, sun_dir), -1.0, 1.0);
			float sun_angle = acos(sun_cos);
			float disc_r = max(sun_disc_size, 0.004);
			float disc_mask = 1.0 - smoothstep(disc_r * 0.50, disc_r * 1.18, sun_angle);
			float inner_halo = pow(max(sun_cos, 0.0), 72.0);
			float outer_halo = pow(max(sun_cos, 0.0), 9.0);

			float disc_gain = AT_CUBEMAP_PASS ? 0.38 : 1.40;
			vec3 sun_contrib = sun_disc_color * (
				disc_mask * disc_gain
				+ inner_halo * (0.40 * sun_halo_strength)
				+ outer_halo * (0.18 * sun_halo_strength)
			);
			col += sun_contrib * above_horizon * overcast_sun_atten;
		}
	}

	// Apply subtle cool humid overcast desaturation when wet after rain.
	if (wet > 0.001) {
		float luma = dot(col, vec3(0.2126, 0.7152, 0.0722));
		vec3 cool_overcast = vec3(luma) * vec3(0.88, 0.93, 1.00);
		col = mix(col, cool_overcast, wet * 0.34);
		col *= mix(1.0, 0.91, wet);
	}

	// Smooth atmospheric horizon haze band so distant terrain & exponential fog merge cleanly.
	float haze_band = 1.0 - smoothstep(0.0, 0.14, abs(dir.y));
	float lower_haze = smoothstep(0.02, -0.18, dir.y) * 0.32;
	float eff_haze_strength = clamp(horizon_haze_strength + wet * 0.14, 0.0, 0.85);
	float haze_mix = clamp((haze_band + lower_haze) * eff_haze_strength, 0.0, 0.88);
	col = mix(col, horizon_haze_color, haze_mix);

	// Soft highlight ceiling guard (ADR-0004: keep broad sky well below clipped > 0.98).
	vec3 capped = col / (vec3(1.0) + max(col - vec3(1.65), vec3(0.0)) * 0.45);
	COLOR = min(capped, vec3(2.65));
}
