shader_type sky;

// Vietnamese Tropical Photographic Sky Shader (v0.1.14, Forward Mobile Metal/Vulkan Safe)
// - 2K equirectangular cloud panorama (or drop-in 2K HDRI) with gentle yaw drift
// - AgX-calibrated sky vibrancy & crisp sunlit tropical blue sky on camera view pass
// - Physical ground-bounce radiance separation inside AT_CUBEMAP_PASS (replaces steel-blue
//   lower hemisphere with warm-neutral earth/asphalt bounce & moderates sky IBL blue cast)
// - Crisp physical sun/moon disc & Mie scattering aligned with LIGHT0_DIRECTION
// - Smooth atmospheric horizon haze blend matching Environment.fog_light_color
// - Dynamic wet-weather overcast desaturation & ADR-0004 AgX highlight ceiling guard

uniform sampler2D sky_panorama : source_color, filter_linear, repeat_enable;
uniform float cloud_drift_speed = 0.0022;
uniform float sky_yaw_offset = 0.0;
uniform float sky_energy = 1.08;
uniform vec3 sky_tint : source_color = vec3(1.0, 1.0, 1.0);
uniform vec3 zenith_tint : source_color = vec3(1.0, 1.0, 1.0);
uniform float zenith_tint_strength = 0.0;
uniform float sky_vibrancy = 1.14;
uniform vec3 horizon_haze_color : source_color = vec3(0.62, 0.75, 0.88);
uniform float horizon_haze_strength = 0.24;
uniform vec3 sun_disc_color : source_color = vec3(1.0, 0.95, 0.85);
uniform float sun_disc_size = 0.017;
uniform float sun_halo_strength = 0.30;
uniform float wetness_overcast = 0.0;
uniform float highlight_ceiling = 2.45;
uniform vec3 cubemap_ground_color : source_color = vec3(0.40, 0.39, 0.36);
uniform float cubemap_blue_balance = 0.42;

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
	float u = fract(phi * INV_TAU + 0.5 + sky_yaw_offset + drift);
	float v = clamp(theta * INV_PI, 0.002, 0.998);

	// Use LOD 0 explicitly to avoid derivative seam line across the atan wrap boundary.
	vec3 col = textureLod(sky_panorama, vec2(u, v), 0.0).rgb * sky_tint * sky_energy;

	float wet = clamp(wetness_overcast, 0.0, 1.0);

	// Gentle soft-knee on broad panorama highlights so SDR clouds stay sculpted and drop-in
	// HDRI panoramas never blow out the sky under AgX tonemapping.
	col = col / (vec3(1.0) + max(col - vec3(1.35), vec3(0.0)) * 0.42);

	// Physical Rayleigh upper-sky clarity tint on dry camera view pass only (skipped in
	// AT_CUBEMAP_PASS so Sky Ambient IBL and ReflectionProbe stay balanced and neutral).
	if (zenith_tint_strength > 0.001 && !AT_CUBEMAP_PASS) {
		float elev_mask = smoothstep(0.03, 0.38, dir.y) * (1.0 - wet * 0.80);
		float max_c = max(col.r, max(col.g, col.b));
		float min_c = min(col.r, min(col.g, col.b));
		float chroma = max_c - min_c;
		// Stronger on open sky & mid-tones, gentler on the brightest pure white cloud peaks
		float cloud_protect = 1.0 - smoothstep(0.72, 1.05, min_c) * (1.0 - clamp(chroma * 2.5, 0.0, 1.0));
		float z_mix = clamp(elev_mask * zenith_tint_strength * (0.45 + 0.55 * cloud_protect), 0.0, 0.75);
		col = mix(col, col * zenith_tint, z_mix);
	}

	// AgX sky vibrancy on camera view pass; keep cubemap irradiance neutral (vibrancy = 1.0).
	float base_luma = dot(col, vec3(0.2126, 0.7152, 0.0722));
	float eff_vibrancy = AT_CUBEMAP_PASS ? 1.0 : mix(sky_vibrancy, 1.0, wet * 0.75);
	col = max(mix(vec3(base_luma), col, eff_vibrancy), vec3(0.0));

	float overcast_sun_atten = 1.0 - wet * 0.74;

	// Crisp physical sun/moon disc & Mie scattering aligned with primary DirectionalLight3D.
	if (LIGHT0_ENABLED) {
		vec3 sun_dir = normalize(LIGHT0_DIRECTION);
		float above_horizon = smoothstep(-0.04, 0.08, dir.y) * smoothstep(-0.04, 0.08, sun_dir.y);
		if (above_horizon > 0.001) {
			float sun_cos = clamp(dot(dir, sun_dir), -1.0, 1.0);
			float sun_angle = acos(sun_cos);
			float disc_r = max(sun_disc_size, 0.004);
			float disc_mask = 1.0 - smoothstep(disc_r * 0.45, disc_r * 1.12, sun_angle);
			float inner_halo = pow(max(sun_cos, 0.0), 96.0);
			float outer_halo = pow(max(sun_cos, 0.0), 10.0);

			float disc_gain = AT_CUBEMAP_PASS ? 0.42 : 1.55;
			vec3 sun_contrib = sun_disc_color * (
				disc_mask * disc_gain
				+ inner_halo * (0.44 * sun_halo_strength)
				+ outer_halo * (0.16 * sun_halo_strength)
			);
			col += sun_contrib * above_horizon * overcast_sun_atten;
		}
	}

	// Apply cool humid overcast desaturation when wet after rain.
	if (wet > 0.001) {
		float luma = dot(col, vec3(0.2126, 0.7152, 0.0722));
		vec3 cool_overcast = vec3(luma) * vec3(0.88, 0.93, 1.00);
		col = mix(col, cool_overcast, wet * 0.34);
		col *= mix(1.0, 0.90, wet);
	}

	// Smooth atmospheric horizon haze band so distant terrain & exponential fog merge cleanly.
	// Suppress blue lower_haze in AT_CUBEMAP_PASS so lower hemisphere carries ground bounce.
	float haze_band = 1.0 - smoothstep(0.0, 0.13, abs(dir.y));
	float lower_haze = AT_CUBEMAP_PASS ? 0.0 : ((1.0 - smoothstep(-0.18, 0.02, dir.y)) * 0.30);
	float eff_haze_strength = clamp(horizon_haze_strength + wet * 0.15, 0.0, 0.85);
	float haze_mix = clamp((haze_band + lower_haze) * eff_haze_strength, 0.0, 0.86);
	col = mix(col, horizon_haze_color, haze_mix);

	// Neutralize excess blue sky irradiance and replace steel-blue lower panorama hemisphere
	// with realistic neutral asphalt/earth ground bounce for Sky Ambient IBL & ReflectionProbe.
	if (AT_CUBEMAP_PASS) {
		float cm_luma = dot(col, vec3(0.2126, 0.7152, 0.0722));
		col = mix(col, vec3(cm_luma) * vec3(1.01, 1.00, 0.97), clamp(cubemap_blue_balance, 0.0, 0.85));
		float ground_mask = 1.0 - smoothstep(-0.14, 0.02, dir.y);
		vec3 ground_bounce = cubemap_ground_color * mix(1.0, 0.84, wet);
		col = mix(col, ground_bounce, ground_mask);
	}

	// AgX highlight ceiling guard (ADR-0004: broad sky stays crisp & well below clipped > 0.98
	// while sun disc triggers subtle Glow above HDR threshold 1.0 without flat blowouts).
	float ceil_limit = AT_CUBEMAP_PASS ? 1.85 : max(highlight_ceiling, 1.2);
	vec3 capped = col / (vec3(1.0) + max(col - vec3(1.55), vec3(0.0)) * 0.48);
	COLOR = min(capped, vec3(ceil_limit));
}
