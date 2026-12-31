shader_type spatial;
render_mode diffuse_burley, specular_schlick_ggx;

// Shared Vietnamese Architectural Weathering & Roughness Contrast Shader (v0.2.23 Rev 6.6)
// Forward Mobile Vulkan/Metal safe (+0 Draw Calls, +0 extra VRAM):
// - Preserves GLB albedo, ORM (R=AO, G=Roughness, B=Metallic), clamped normal_tex (<= 0.45),
//   emissive_tex (warm night windows), baked Vertex AO & MultiMesh tint_rgb (use_vcol).
// - Sharp PBR Roughness Contrast by surface_class (0=wall/plaster, 1=roof/tin, 2=metal, 3=glass).
// - On Medium & High (bsvn_graphics_tier >= 1): local-height ground damp & splash grime
//   (VERTEX.y < 0.85 m, 100% elevation & floating-origin rebase invariant) + subtle tropical
//   rain-runoff drip streaks under eaves/sills.
// - Analytical Forward Mobile Bi-LED night cutoff reception on roadside ground-level walls.

global uniform vec3 bsvn_hl_pos;
global uniform vec3 bsvn_hl_fwd;
global uniform vec3 bsvn_hl_right;
global uniform vec4 bsvn_hl_params;
global uniform float bsvn_night_factor;
global uniform int bsvn_graphics_tier;
global uniform vec3 bsvn_world_origin_offset;

uniform sampler2D albedo_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec4 albedo_color : source_color = vec4(1.0);
uniform float use_albedo_tex = 1.0;
uniform sampler2D normal_tex : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform float use_normal_tex = 0.0;
uniform float normal_scale = 0.35;
uniform sampler2D orm_tex : filter_linear_mipmap_anisotropic, repeat_enable;
uniform float use_orm_tex = 0.0;
uniform sampler2D emissive_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform float use_emissive_tex = 0.0;
uniform vec3 emissive_color : source_color = vec3(1.0);
uniform float emissive_energy = 1.0;
uniform float roughness_val = 0.86;
uniform float metallic_val = 0.0;
uniform float use_vcol = 1.0;
uniform int surface_class = 0; // 0=wall/plaster, 1=roof/corrugated_tin, 2=metal_frame/trim, 3=glass

varying vec3 v_local_pos;
varying vec3 v_local_normal;
varying vec3 v_scene_pos;
varying flat vec2 v_inst_seed;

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
	vec3 sc = max(vec3(
		length(MODEL_MATRIX[0].xyz),
		length(MODEL_MATRIX[1].xyz),
		length(MODEL_MATRIX[2].xyz)
	), vec3(0.01));
	v_local_pos = VERTEX * sc;
	float nl_sq = dot(NORMAL, NORMAL);
	v_local_normal = (nl_sq > 1e-8) ? (NORMAL * inversesqrt(nl_sq)) : vec3(0.0, 1.0, 0.0);
	v_scene_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_inst_seed = (MODEL_MATRIX[3].xz + bsvn_world_origin_offset.xz) * 0.137;
}

void fragment() {
	vec3 alb = albedo_color.rgb;
	if (use_albedo_tex > 0.5) {
		alb *= texture(albedo_tex, UV).rgb;
	}
	if (use_vcol > 0.5) {
		alb *= clamp(COLOR.rgb, vec3(0.0), vec3(1.15));
	}

	float ao_v = 1.0;
	float raw_r = clamp(roughness_val, 0.04, 1.0);
	float raw_m = clamp(metallic_val, 0.0, 1.0);
	if (use_orm_tex > 0.5) {
		vec3 orm = texture(orm_tex, UV).rgb;
		ao_v = clamp(orm.r, 0.05, 1.0);
		raw_r = clamp(orm.g, 0.04, 1.0);
		raw_m = clamp(orm.b, 0.0, 1.0);
	}

	// Sharp PBR Roughness Contrast shaping by architectural surface_class
	float r_val = raw_r;
	float m_val = raw_m;
	float spec_val = 0.24;
	if (surface_class == 0) {
		if (use_orm_tex > 0.5 && raw_r < 0.25) {
			// Glossy window pane baked into facade atlas reflects HDRI sky cleanly
			r_val = mix(0.06, 0.10, clamp(raw_r * 4.0, 0.0, 1.0));
			m_val = clamp(raw_m, 0.04, 0.16);
			spec_val = 0.88;
		} else if (use_orm_tex > 0.5 && raw_m > 0.35) {
			// Satin rolling shutter / metal facade trim inside atlas
			r_val = clamp(raw_r, 0.26, 0.44);
			m_val = clamp(raw_m, 0.35, 0.72);
			spec_val = 0.56;
		} else {
			// Crisp matte Vietnamese lime plaster / masonry / concrete wall [0.84..0.92]
			r_val = clamp(mix(0.84, 0.92, raw_r), 0.84, 0.92);
			m_val = 0.0;
			spec_val = 0.22;
		}
	} else if (surface_class == 1) {
		if (use_orm_tex > 0.5 && raw_r > 0.82 && raw_m < 0.06) {
			// Matte concrete roof slab / parapet portion of shared roof atlas
			r_val = clamp(mix(0.76, 0.86, raw_r), 0.76, 0.86);
			m_val = 0.0;
			spec_val = 0.24;
		} else {
			// Satin corrugated tin roof sheen [0.38..0.46], metallic floor [0.25..0.38]
			r_val = clamp(mix(0.38, 0.46, raw_r), 0.38, 0.46);
			m_val = clamp(mix(0.25, 0.38, clamp(raw_m + 0.35, 0.0, 1.0)), 0.25, 0.38);
			spec_val = 0.55;
		}
	} else if (surface_class == 2) {
		// Aluminum / steel architectural frames & awnings [0.26..0.34]
		r_val = clamp(mix(0.26, 0.34, raw_r), 0.26, 0.34);
		m_val = clamp(max(raw_m, 0.45), 0.45, 0.88);
		spec_val = 0.65;
	} else {
		// Fallback glossy glass [0.05..0.09]
		r_val = clamp(mix(0.05, 0.09, raw_r), 0.05, 0.09);
		m_val = clamp(max(raw_m, 0.08), 0.08, 0.20);
		spec_val = 0.90;
	}

	// Medium & High procedural tropical weathering (fast bypass on Low tier == 0)
	if (bsvn_graphics_tier >= 1) {
		float nl_sq = dot(v_local_normal, v_local_normal);
		vec3 n_loc = (nl_sq > 1e-8) ? (v_local_normal * inversesqrt(nl_sq)) : vec3(0.0, 1.0, 0.0);
		float is_vert = 1.0 - smoothstep(0.32, 0.52, abs(n_loc.y));
		float non_glass = step(0.18, r_val);
		if (is_vert > 0.01 && non_glass > 0.5) {
			float h_coord = v_local_pos.x + v_local_pos.z + v_inst_seed.x * 7.3 + v_inst_seed.y * 5.1;
			// Ground-damp & sidewalk splash grime on lower vertical walls (local y < 0.85 m)
			float damp_n = clamp(0.5 + 0.32 * sin(h_coord * 1.45) + 0.18 * cos(h_coord * 3.85 + v_local_pos.y * 4.2), 0.0, 1.0);
			float damp_top = mix(0.42, 0.85, damp_n);
			float foot_gate = step(-0.25, v_local_pos.y);
			float damp_mask = (1.0 - smoothstep(0.04, damp_top, max(v_local_pos.y, 0.0))) * foot_gate * is_vert;
			alb *= mix(vec3(1.0), vec3(0.70, 0.69, 0.62), damp_mask * 0.78);
			r_val = mix(r_val, 0.92, damp_mask * 0.78);

			// Subtle vertical rain-runoff drip streaks under eaves & floor sills (plaster/masonry walls)
			if (surface_class == 0) {
				float st_a = sin(h_coord * 2.65 + v_inst_seed.x * 11.3);
				float st_b = cos(h_coord * 6.15 - v_inst_seed.y * 9.7 + st_a * 0.90);
				float st_col = smoothstep(0.54, 0.92, clamp(0.5 + 0.30 * st_a + 0.20 * st_b, 0.0, 1.0));
				float sill_phase = fract((max(v_local_pos.y, 0.0) + 0.35) / 3.4);
				float under_sill = smoothstep(0.50, 0.96, sill_phase) * smoothstep(1.10, 2.30, v_local_pos.y);
				float drip_m = st_col * under_sill * is_vert * 0.16;
				alb *= mix(vec3(1.0), vec3(0.76, 0.74, 0.68), drip_m);
				r_val = mix(r_val, 0.91, drip_m * 0.65);
			}
		}
	}

	if (use_normal_tex > 0.5 && bsvn_graphics_tier >= 1) {
		NORMAL_MAP = texture(normal_tex, UV).rgb;
		NORMAL_MAP_DEPTH = clamp(normal_scale, 0.0, 0.45);
	}

	vec3 em = vec3(0.0);
	if (use_emissive_tex > 0.5) {
		float nf = clamp(bsvn_night_factor, 0.0, 1.0);
		float em_scale = mix(0.45, 1.75, nf);
		em += texture(emissive_tex, UV).rgb * emissive_color * emissive_energy * em_scale;
	}
	em += eval_biled_cutoff(v_scene_pos, alb, 0.52);

	ALBEDO = alb;
	AO = ao_v;
	ROUGHNESS = r_val;
	METALLIC = m_val;
	SPECULAR = spec_val;
	EMISSION = em;
}
