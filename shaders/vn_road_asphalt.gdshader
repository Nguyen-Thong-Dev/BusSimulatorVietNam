shader_type spatial;
render_mode diffuse_burley, specular_schlick_ggx;

// Vietnamese Highway Asphalt & Terminal Concrete Apron Shader (v0.2.23 Rev 6.6 Forward Mobile Tiered)
// Forward Mobile Vulkan/Metal safe (+0 Draw Calls, +0 extra VRAM):
// - 8x anisotropic filtering across asphalt, concrete, normal & rough/puddle maps
// - Physical low grazing specular (dry_spec 0.26/0.24) eliminating silvery washout
// - Procedural lane wheel-track rutting, asphalt repair patches, tar-sealed crack ribbons (<45 m) & curb-gutter dust
// - Dual-mode vertex COLOR.a road-edge weathering (inverted: 1.0=clean, 0.55=curb gutter, 0.05=open shoulder)
// - Weathered concrete yards (Med & High, 0 extra taps): 4.5 m irregular expansion-joint slabs,
//   domain-warped oil/tire grime patches, hairline cracks (<35 m) & COLOR.a perimeter moss/dust
// - quality_tier >= 2 (High): multi-scale rotated macro anti-tiling & near-camera (<28m) micro-aggregate normal
// - quality_tier == 1 (Medium): 3-tap fast path (albedo + rough_puddle + normal) + procedural hash macro variation
// - High-contrast dark wet bitumen & razor-sharp mirror puddles channeled into lane wheel tracks
// - Analytical Forward Mobile Bi-LED night cutoff reception (floating-origin rebase immune)

global uniform vec3 bsvn_hl_pos;
global uniform vec3 bsvn_hl_fwd;
global uniform vec3 bsvn_hl_right;
global uniform vec4 bsvn_hl_params;

uniform sampler2D albedo_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D normal_tex : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D rough_puddle_tex : filter_linear_mipmap_anisotropic, repeat_enable;
uniform float is_concrete_yard = 0.0;
uniform float wetness = 0.0;
uniform int quality_tier = 2;
uniform float normal_strength = 0.55;
uniform float macro_scale = 0.17;

varying vec3 v_scene_pos;

vec3 eval_biled_cutoff(vec3 scene_pos, vec3 surf_alb, float surf_gain) {
	if (bsvn_hl_params.w < 0.5) {
		return vec3(0.0);
	}
	vec3 to_p = scene_pos - bsvn_hl_pos;
	float fwd_d = dot(to_p, bsvn_hl_fwd);
	if (fwd_d < 1.2 || fwd_d > bsvn_hl_params.z) {
		return vec3(0.0);
	}
	float lat_d = dot(to_p, bsvn_hl_right);
	float up_d = to_p.y;
	float hi = clamp(bsvn_hl_params.y, 0.0, 1.0);
	float half_w = mix(0.42, 0.52, hi) * fwd_d + 1.65;
	float lat_mask = 1.0 - smoothstep(half_w * 0.72, half_w, abs(lat_d));
	float step_up = smoothstep(0.0, 2.2, lat_d) * min(lat_d * 0.16, fwd_d * 0.042);
	float cut_low = -0.022 * fwd_d - 0.08 + step_up;
	float cut_high = 0.075 * fwd_d + 1.2;
	float cut_y = mix(cut_low, cut_high, hi);
	float cut_err = up_d - cut_y;
	float below_cut = 1.0 - smoothstep(-0.18, 0.16, cut_err);
	float right_reach = smoothstep(0.0, 3.0, lat_d) * 14.0;
	float dist_cut_low = 1.0 - smoothstep(38.0, 52.0 + right_reach, fwd_d);
	float dist_cut_high = 1.0 - smoothstep(82.0, 122.0, fwd_d);
	float dist_mask = mix(dist_cut_low, dist_cut_high, hi);
	float near_fade = smoothstep(1.2, 4.5, fwd_d);
	float atten = mix(1.0 / (1.0 + 0.00045 * fwd_d * fwd_d), 1.0 / (1.0 + 0.00018 * fwd_d * fwd_d), hi);
	float fringe_band = (1.0 - smoothstep(0.0, 0.24, abs(cut_err))) * (1.0 - hi) * smoothstep(18.0, 48.0, fwd_d) * (1.0 - smoothstep(46.0, 58.0, fwd_d));
	float boost = mix(1.65, 2.20, hi);
	vec3 beam_col = vec3(1.0, 0.985, 0.94) * boost + vec3(0.55, 0.72, 1.0) * (fringe_band * 0.24);
	return surf_alb * beam_col * (bsvn_hl_params.x * lat_mask * below_cut * dist_mask * near_fade * atten * surf_gain);
}

void vertex() {
	v_scene_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

float hash_slab(vec2 p) {
	vec3 p3 = fract(vec3(p.xyx) * 0.1031);
	p3 += dot(p3, p3.yzx + 33.33);
	return fract((p3.x + p3.y) * p3.z);
}

float value_noise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	vec2 u = f * f * (3.0 - 2.0 * f);
	float a = hash_slab(i);
	float b = hash_slab(i + vec2(1.0, 0.0));
	float c = hash_slab(i + vec2(0.0, 1.0));
	float d = hash_slab(i + vec2(1.0, 1.0));
	return mix(mix(a, b, u.x), mix(c, d, u.x), u.y);
}

void fragment() {
	vec3 alb_primary = texture(albedo_tex, UV).rgb;
	vec3 rp = texture(rough_puddle_tex, UV).rgb;
	vec3 alb = alb_primary;
	float macro_rough_delta = 0.0;
	float is_yard = step(0.5, is_concrete_yard);
	float view_dist = length(VERTEX);
	float track_mask = 0.0;
	float edge_dust = 0.0;
	float gutter_m = 0.0;
	float open_m = 0.0;
	float lot_edge_m = 0.0;
	float patch_mask = 0.0;
	float patch_rim = 0.0;
	float tar_crack = 0.0;

	// Incommensurate rotation matrices prevent harmonic grid beating against orthogonal UVs
	mat2 rot_a = mat2(vec2(0.866025, -0.5), vec2(0.5, 0.866025));
	mat2 rot_b = mat2(vec2(0.544639, 0.838671), vec2(-0.838671, 0.544639));

	if (is_concrete_yard < 0.5) {
		float track_wear_src = clamp((rp.b - 0.76) * 4.16, 0.0, 1.0);
		// Highway & mountain-pass asphalt: dual-scale rotated macro anti-tiling on High (tier >= 2),
		// lightweight procedural hash macro break-up on Medium (tier == 1, saves 4 texture taps)
		if (quality_tier >= 2) {
			float far_blend = smoothstep(25.0, 110.0, view_dist);
			vec2 macro_uv_a = rot_a * UV * macro_scale + vec2(0.37, 0.71);
			vec2 macro_uv_b = rot_b * UV * (macro_scale * 0.37) + vec2(0.19, 0.83);
			vec3 alb_macro_a = texture(albedo_tex, macro_uv_a, 1.5).rgb;
			vec3 alb_macro_b = texture(albedo_tex, macro_uv_b, 2.5).rgb;
			vec3 rp_macro_a = texture(rough_puddle_tex, macro_uv_a * 0.73 + vec2(0.11, 0.29)).rgb;
			vec3 rp_macro_b = texture(rough_puddle_tex, macro_uv_b * 1.15 + vec2(0.53, 0.17)).rgb;

			float wear_a = clamp((rp_macro_a.b - 0.76) * 4.16, 0.0, 1.0);
			float wear_b = clamp((rp_macro_b.b - 0.76) * 4.16, 0.0, 1.0);
			float wear_blend = mix(wear_a, wear_b, 0.42);
			track_wear_src = wear_blend;
			float wear_mod = mix(0.89, 1.09, wear_blend);

			vec3 alb_macro = mix(alb_macro_a, alb_macro_b, 0.42);
			alb = mix(alb_primary, alb_macro, mix(0.30, 0.48, far_blend)) * wear_mod;
			// Subtle warm/cool mineral weather variation across broad highway stretches
			alb *= vec3(1.0 + 0.018 * (wear_b - 0.5), 1.0, 1.0 - 0.018 * (wear_b - 0.5));
			macro_rough_delta = (wear_a - 0.5) * 0.070 + (wear_b - 0.5) * 0.048 + (rp_macro_a.g - 0.5) * 0.024;
		} else if (quality_tier == 1) {
			vec2 macro_uv_a = rot_a * UV * (macro_scale * 2.4) + vec2(0.37, 0.71);
			vec2 macro_uv_b = rot_b * UV * (macro_scale * 0.9) + vec2(0.19, 0.83);
			float wear_a = value_noise(macro_uv_a);
			float wear_b = value_noise(macro_uv_b);
			float wear_blend = mix(wear_a, wear_b, 0.42);
			track_wear_src = mix(track_wear_src, wear_blend, 0.65);
			float wear_mod = mix(0.91, 1.08, wear_blend);

			alb = alb_primary * wear_mod;
			alb *= vec3(1.0 + 0.018 * (wear_b - 0.5), 1.0, 1.0 - 0.018 * (wear_b - 0.5));
			macro_rough_delta = (wear_a - 0.5) * 0.065 + (wear_b - 0.5) * 0.045 + (rp.g - 0.5) * 0.020;
		}

		// Procedural lane-periodic wheel-track rutting & warm curb-gutter dust (UV.x = lat_m * 0.25)
		float lat_m = UV.x * 4.0;
		float abs_lat = abs(lat_m);
		float lane_u = fract(abs_lat / 3.55);
		float trk_a = 1.0 - smoothstep(0.03, 0.15, abs(lane_u - 0.26));
		float trk_b = 1.0 - smoothstep(0.03, 0.15, abs(lane_u - 0.74));
		float raw_track = clamp(trk_a + trk_b, 0.0, 1.0);
		float track_lod = 1.0 - smoothstep(32.0, 125.0, view_dist);
		float center_guard = smoothstep(0.35, 0.95, abs_lat);
		float long_var = 0.74 + 0.26 * sin(UV.y * 0.19 + sin(UV.x * 1.35) * 1.4);
		float wear_organic = mix(0.78, 1.14, track_wear_src);
		track_mask = clamp(raw_track * center_guard * long_var * wear_organic, 0.0, 1.0) * track_lod;

		// Wheel tracks slightly darken compacted bitumen
		alb *= mix(1.0, 0.88, track_mask);

		// Outer road shoulders & lane gutters accumulate subtle warm tropical dust
		float outer_edge = smoothstep(4.8, 7.4, abs_lat) * (1.0 - track_mask * 0.85);
		float lane_seam = (1.0 - smoothstep(0.0, 0.12, min(lane_u, 1.0 - lane_u))) * smoothstep(2.6, 3.8, abs_lat) * 0.55;
		edge_dust = clamp((outer_edge + lane_seam) * (0.75 + 0.25 * (1.0 - track_wear_src)), 0.0, 1.0) * track_lod;
		alb *= mix(vec3(1.0), vec3(1.04, 1.02, 0.97), edge_dust);

		// Dual-mode road-edge weathering via inverted COLOR.a (1.0 = legacy/interior clean,
		// 0.55 = urban curbed gutter grime, 0.05 = open grass/gravel laterite shoulder feather)
		float raw_edge = clamp(1.0 - COLOR.a, 0.0, 1.0);
		if (quality_tier >= 1 && raw_edge > 0.01) {
			float edge_n1 = value_noise(vec2(UV.y * 0.36, UV.x * 1.05));
			float edge_n2 = value_noise(vec2(UV.y * 1.15 + 3.7, UV.x * 2.40 - 1.9));
			float edge_noise = mix(edge_n1, edge_n2, 0.38);
			float curb_band = 1.0 - smoothstep(0.48, 0.58, raw_edge);
			gutter_m = smoothstep(0.16, 0.45, raw_edge + (edge_noise - 0.5) * 0.16) * curb_band;
			alb *= mix(vec3(1.0), vec3(0.80, 0.77, 0.70), gutter_m * 0.72);
			float open_gate = smoothstep(0.47, 0.56, raw_edge);
			open_m = smoothstep(0.46, 0.88, raw_edge + (edge_noise - 0.5) * 0.28) * open_gate;
			// Linear-calibrated sandy-laterite dust (sRGB ~0.39, 0.35, 0.27) + dry olive-verge grass lip
			vec3 sandy_soil = vec3(0.126, 0.099, 0.056);
			vec3 olive_verge = vec3(0.068, 0.076, 0.034);
			float outer_verge_w = smoothstep(0.68, 0.95, raw_edge) * mix(0.25, 0.72, edge_n1);
			vec3 edge_blend_col = mix(sandy_soil, olive_verge, outer_verge_w);
			alb = mix(alb, edge_blend_col, open_m * 0.68);
		}

		// Rev 6.6 Irregular dark asphalt repair patches (~13-17% coverage) + tar-sealed crack ribbons (<45 m, +0 taps)
		if (quality_tier >= 1) {
			float clean_lane = 1.0 - open_m * 0.90;
			float patch_lod = 1.0 - smoothstep(45.0, 145.0, view_dist);
			if (patch_lod > 0.01 && clean_lane > 0.05) {
				vec2 p_grid = vec2(UV.x * 1.15, UV.y * 0.24);
				p_grid.y += hash_slab(vec2(floor(p_grid.x), 7.13)) * 0.65;
				vec2 pid = floor(p_grid);
				vec2 pf = fract(p_grid);
				float ph = hash_slab(pid + vec2(3.1, 11.7));
				float has_patch = step(0.83, ph);
				if (has_patch > 0.5) {
					vec2 pad = vec2(
						0.09 + hash_slab(pid + vec2(1.9, 4.3)) * 0.13,
						0.11 + hash_slab(pid + vec2(5.3, 8.7)) * 0.20
					);
					float jit = (value_noise(UV * 1.65 + pid * 0.37) - 0.5) * 0.055;
					vec2 d_edge = min(pf - pad, (1.0 - pad) - pf) + vec2(jit);
					float box_d = min(d_edge.x, d_edge.y);
					patch_mask = smoothstep(0.0, 0.032, box_d) * clean_lane * patch_lod;
					float rim_lod = 1.0 - smoothstep(24.0, 82.0, view_dist);
					patch_rim = (1.0 - smoothstep(0.0, 0.025, abs(box_d))) * clean_lane * rim_lod;
					float patch_dark = mix(0.78, 0.86, hash_slab(pid + vec2(9.2, 2.4)));
					alb *= mix(1.0, patch_dark, patch_mask);
					alb *= mix(1.0, 0.62, patch_rim * 0.78);
				}
			}
			float crack_lod_a = 1.0 - smoothstep(18.0, 45.0, view_dist);
			if (crack_lod_a > 0.01 && clean_lane > 0.05) {
				vec2 cw = vec2(
					value_noise(UV * 0.62 + vec2(2.3, 8.1)),
					value_noise(UV * 0.62 + vec2(6.7, 1.4))
				) - 0.5;
				float cr_v = value_noise(rot_b * UV * 0.95 + cw * 0.90 + vec2(4.2, 9.1));
				float cr_line = 1.0 - smoothstep(0.006, 0.024, abs(cr_v - 0.5));
				float cr_zone = smoothstep(0.55, 0.76, value_noise(rot_a * UV * 0.28 + vec2(1.7, 5.9)));
				tar_crack = cr_line * cr_zone * crack_lod_a * clean_lane;
				alb *= mix(1.0, 0.58, tar_crack * 0.82);
			}
		}
	} else {
		// Terminal & forecourt concrete apron (v0.2.14 Rev 6.3, +0 DC, +0 extra texture taps):
		// Upgraded on BOTH High (tier >= 2) and Medium (tier == 1) with irregular 4.5 m expansion-joint
		// slabs (slab_uv = UV * 1.22 matching 1/5.5 UV scale), domain-warped oil/tire grime patches,
		// fine hairline concrete cracks (<35 m), and COLOR.a perimeter moss/dust weathering.
		if (quality_tier >= 1) {
			vec2 slab_uv = UV * 1.22;
			vec2 slab_fw = fwidth(slab_uv);
			float slab_fw_max = max(slab_fw.x, slab_fw.y);
			float slab_lod_seam = 1.0 - smoothstep(0.06, 0.30, slab_fw_max);
			float slab_lod_tone = 1.0 - smoothstep(0.18, 0.65, slab_fw_max);

			// Staggered pour-lane transverse seams create irregular realistic 4.5 m slab layout
			float row_shift = hash_slab(vec2(floor(slab_uv.y), 13.7)) * 0.48;
			vec2 j_uv = vec2(slab_uv.x + row_shift, slab_uv.y);
			vec2 slab_id = floor(j_uv);
			vec2 slab_f = fract(j_uv);
			float seam_d = min(min(slab_f.x, 1.0 - slab_f.x), min(slab_f.y, 1.0 - slab_f.y));
			float joint_jit = value_noise(slab_uv * 4.7 + vec2(2.1, 5.3));
			float joint_line = (1.0 - smoothstep(0.004, 0.017, seam_d - joint_jit * 0.003)) * slab_lod_seam;
			float slab_interior = smoothstep(0.014, 0.055, seam_d);
			float slab_h = hash_slab(slab_id);
			float slab_tone = mix(1.0, mix(0.92, 1.06, slab_h), slab_lod_tone);

			float wear_a = 0.5;
			float wear_b = 0.5;
			if (quality_tier >= 2) {
				float far_blend = smoothstep(22.0, 95.0, view_dist);
				vec2 yard_uv_a = rot_a * UV * 0.13 + vec2(0.23, 0.61);
				vec2 yard_uv_b = rot_b * UV * 0.053 + vec2(0.67, 0.19);
				// Positive mip bias averages thin rotated seams in macro taps into smooth concrete mottling
				vec3 alb_macro_a = texture(albedo_tex, yard_uv_a, 3.5).rgb;
				vec3 alb_macro_b = texture(albedo_tex, yard_uv_b, 4.0).rgb;
				vec3 rp_macro_a = texture(rough_puddle_tex, yard_uv_a * 1.15 + vec2(0.11, 0.37)).rgb;
				vec3 rp_macro_b = texture(rough_puddle_tex, yard_uv_b * 1.35 + vec2(0.43, 0.17)).rgb;

				wear_a = clamp((rp_macro_a.b - 0.76) * 4.16, 0.0, 1.0);
				wear_b = clamp((rp_macro_b.b - 0.76) * 4.16, 0.0, 1.0);
				float patina = mix(wear_a, wear_b, 0.45);
				float rain_wash = mix(rp_macro_a.g, rp_macro_b.g, 0.50);

				vec3 alb_macro = mix(alb_macro_a, alb_macro_b, 0.44);
				alb = mix(alb_primary, alb_macro, mix(0.22, 0.34, far_blend) * slab_interior);
				alb *= mix(0.92, 1.06, patina) * mix(0.96, 1.04, rain_wash) * slab_tone;
			} else {
				vec2 yard_uv_a = rot_a * UV * 0.32 + vec2(0.23, 0.61);
				vec2 yard_uv_b = rot_b * UV * 0.14 + vec2(0.67, 0.19);
				wear_a = value_noise(yard_uv_a);
				wear_b = value_noise(yard_uv_b);
				float patina = mix(wear_a, wear_b, 0.45);
				alb = alb_primary * mix(0.93, 1.05, patina) * slab_tone;
			}

			// Crisp saw-cut concrete expansion joints
			alb *= mix(1.0, 0.66, joint_line * mix(0.75, 1.0, joint_jit));

			// Domain-warped oil & tire-scuff grime patches (0..22% darkening + warm/cool weathering)
			vec2 grime_p = rot_a * UV * 0.42 + vec2(0.73, 0.19);
			vec2 grime_warp = vec2(
				value_noise(grime_p * 1.35 + vec2(4.1, 1.7)),
				value_noise(grime_p * 1.35 + vec2(9.3, 6.2))
			) - 0.5;
			float grime_n1 = value_noise(grime_p + grime_warp * 1.15);
			float grime_n2 = value_noise(rot_b * UV * 1.05 + grime_warp * 0.85 + vec2(2.7, 5.4));
			float grime_mask = smoothstep(0.48, 0.82, grime_n1 * 0.62 + grime_n2 * 0.38);
			alb *= mix(vec3(1.0), vec3(0.78, 0.77, 0.75), grime_mask);

			// Subtle warm/cool cement batch shift per slab + broad depot weathering
			float warm_shift = (slab_h - 0.5) * 0.024 * slab_lod_tone + (wear_b - 0.5) * 0.018 + (grime_n2 - 0.5) * 0.022;
			alb *= vec3(1.0 + warm_shift, 1.0 + warm_shift * 0.35, 1.0 - warm_shift * 0.85);
			macro_rough_delta = (wear_a - 0.5) * 0.062 + (wear_b - 0.5) * 0.044 + (slab_h - 0.5) * 0.032 * slab_lod_tone + joint_line * 0.08 + grime_mask * 0.035;

			// Fine hairline concrete cracks (value_noise ridge near 0.5, smoothly faded beyond 35 m)
			float crack_lod = 1.0 - smoothstep(14.0, 35.0, view_dist);
			if (crack_lod > 0.01) {
				vec2 cr_uv = rot_b * UV * 1.85 + grime_warp * 0.48 + vec2(3.1, 7.9);
				float cr_n = value_noise(cr_uv);
				float cr_ridge = 1.0 - smoothstep(0.008, 0.036, abs(cr_n - 0.5));
				float cr_gate = smoothstep(0.54, 0.76, value_noise(rot_a * UV * 0.55 + vec2(6.4, 2.3)));
				float crack_mask = cr_ridge * cr_gate * crack_lod;
				alb *= mix(1.0, 0.68, crack_mask);
				macro_rough_delta += crack_mask * 0.08;
			}

			// Perimeter edge moss & dust weathering driven by inverted COLOR.a
			// (1.0 = clean interior, 0.15 = outer paved_lot perimeter from UrbanGroundLotMesher)
			float raw_lot_edge = clamp(1.0 - COLOR.a, 0.0, 1.0);
			if (raw_lot_edge > 0.01) {
				float le_n1 = value_noise(rot_a * UV * 1.15 + vec2(1.9, 4.3));
				float le_n2 = value_noise(rot_b * UV * 2.80 + vec2(7.1, 2.6));
				float le_noise = mix(le_n1, le_n2, 0.40);
				lot_edge_m = smoothstep(0.18, 0.82, raw_lot_edge + (le_noise - 0.5) * 0.28);
				vec3 edge_moss_dust = vec3(0.11, 0.11, 0.08) * mix(0.86, 1.14, le_n2);
				alb = mix(alb, edge_moss_dust, lot_edge_m * 0.78);
			}
		}
	}

	// Preserve vertex tint (wheel-track wear & pothole darkening from RoadBuilder)
	alb *= COLOR.rgb;

	// Dynamic wetness & razor-sharp mirror puddles channeled strongly into lane wheel tracks
	float w_clamped = clamp(wetness, 0.0, 1.0);
	float puddle_w = 0.0;
	if (w_clamped > 0.001) {
		if (quality_tier >= 2) {
			vec2 puddle_uv = rot_a * UV * 0.27 + vec2(0.19, 0.41);
			float puddle_raw = texture(rough_puddle_tex, puddle_uv).g;
			float rut_basin = (is_concrete_yard < 0.5) ? (track_mask * 0.24) : 0.0;
			puddle_w = smoothstep(0.50, 0.66, mix(rp.g, puddle_raw, 0.55) + rut_basin) * w_clamped;
		} else if (quality_tier == 1) {
			float puddle_n = value_noise(rot_a * UV * 0.65 + vec2(0.19, 0.41));
			float rut_basin = (is_concrete_yard < 0.5) ? (track_mask * 0.24) : 0.0;
			puddle_w = smoothstep(0.50, 0.66, mix(rp.g, puddle_n, 0.50) + rut_basin) * w_clamped;
		} else {
			puddle_w = smoothstep(0.50, 0.66, rp.g) * w_clamped;
		}
		if (is_concrete_yard >= 0.5 && lot_edge_m > 0.001) {
			puddle_w *= (1.0 - lot_edge_m * 0.65);
		}
	}

	// Deep high-contrast porous wet bitumen/concrete darkening (eliminates milky washed-out wet road)
	alb *= mix(1.0, mix(0.46, 0.34, puddle_w), w_clamped * 0.94);

	// Calibrated dry roughness: dusty shoulders/centers ~0.86..0.90, asphalt patches ~0.65..0.72,
	// polished tire tracks ~0.58..0.66 -> crisp damp [0.18..0.30] -> mirror puddle [0.02..0.05]
	float rp_norm = clamp((rp.r - 0.75) / 0.175, 0.0, 1.0);
	float base_dry = mix(mix(0.80, 0.88, rp_norm), mix(0.78, 0.87, rp_norm), is_yard);
	float dry_rough = clamp(base_dry + macro_rough_delta, 0.78, 0.88);
	if (is_concrete_yard < 0.5) {
		float track_rough = mix(0.58, 0.66, rp_norm);
		dry_rough = mix(dry_rough, track_rough, track_mask);
		dry_rough = mix(dry_rough, mix(0.65, 0.72, rp_norm), patch_mask * 0.85);
		dry_rough = mix(dry_rough, 0.42, clamp(patch_rim * 0.65 + tar_crack * 0.65, 0.0, 1.0));
		dry_rough = mix(dry_rough, 0.90, clamp(edge_dust * 0.75 + gutter_m * 0.65, 0.0, 1.0));
		dry_rough = mix(dry_rough, 0.92, open_m * 0.85);
	} else {
		dry_rough = mix(dry_rough, 0.92, lot_edge_m * 0.88);
	}
	float rough_norm = clamp((dry_rough - 0.58) / 0.32, 0.0, 1.0);
	float wet_damp_rough = mix(0.18, 0.30, rough_norm);
	float puddle_rough = mix(0.02, 0.05, rough_norm);
	float damp_rough = mix(dry_rough, wet_damp_rough, w_clamped);
	float final_rough = mix(damp_rough, puddle_rough, puddle_w);

	ALBEDO = alb;
	METALLIC = 0.0;
	ROUGHNESS = final_rough;
	float dry_spec = mix(0.26, 0.24, is_yard);
	dry_spec = mix(dry_spec, 0.12, max(open_m * 0.65, lot_edge_m * 0.60));
	float damp_spec = mix(dry_spec, 0.58, w_clamped);
	SPECULAR = mix(damp_spec, 0.94, puddle_w);
	EMISSION = eval_biled_cutoff(v_scene_pos, alb, 1.15);

	// Multi-scale aggregate normal map (High: dual-tap micro-stone tooth <28m; Medium: single crisp tap; flat mirror on puddles)
	if (quality_tier >= 2) {
		vec3 n_primary = texture(normal_tex, UV).rgb;
		float near_micro = 1.0 - smoothstep(10.0, 28.0, view_dist);
		float far_nrm = smoothstep(28.0, 110.0, view_dist);
		vec3 n_micro = texture(normal_tex, rot_a * UV * 2.85 + vec2(0.17, 0.43)).rgb;
		vec3 p_n = n_primary * 2.0 - 1.0;
		vec3 m_n = n_micro * 2.0 - 1.0;
		vec3 blended_n = normalize(vec3(
			p_n.xy + m_n.xy * (0.48 * near_micro * mix(1.0, 0.55, is_yard)),
			max(p_n.z, 0.35)
		));
		vec3 n_map = mix(blended_n * 0.5 + 0.5, vec3(0.5, 0.5, 1.0), puddle_w * 0.97);
		NORMAL_MAP = n_map;
		NORMAL_MAP_DEPTH = normal_strength * mix(1.28, 0.95, far_nrm);
	} else if (quality_tier == 1) {
		vec3 n_primary = texture(normal_tex, UV).rgb;
		float far_nrm = smoothstep(28.0, 110.0, view_dist);
		NORMAL_MAP = mix(n_primary, vec3(0.5, 0.5, 1.0), puddle_w * 0.97);
		NORMAL_MAP_DEPTH = normal_strength * mix(1.18, 0.95, far_nrm);
	} else {
		NORMAL_MAP = vec3(0.5, 0.5, 1.0);
		NORMAL_MAP_DEPTH = 0.0;
	}
}
