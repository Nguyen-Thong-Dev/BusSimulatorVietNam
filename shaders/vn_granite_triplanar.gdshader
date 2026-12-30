shader_type spatial;
render_mode cull_back, depth_draw_opaque;

// Monumental Vietnamese Granite Triplanar Shader (v0.2.21 - Forward Mobile Metal/Vulkan/GLES3)
// Metric local-space triplanar (origin-rebase safe, rotates cleanly with Hero & MultiMesh boulders, zero UV seams),
// dual-scale macro anti-tiling (7.4 m + 23.8 m), downward rain streaks (-Y), shelf olive-moss patina,
// Godot 4 native COLOR.rgb = mesh_vcol (BVH crevice AO / foot grime) * MultiMesh instance_color (subtle 0.85..1.10 rock hue tint),
// clamped <= 1.12 to prevent AgX highlight blowout, & seamless local-to-view UDN normals.

uniform sampler2D albedo_tex : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D normal_tex : hint_normal, filter_linear_mipmap, repeat_enable;
uniform vec4 albedo_tint : source_color = vec4(0.84, 0.82, 0.78, 1.0);
uniform float triplanar_scale : hint_range(0.02, 1.0) = 0.135;
uniform float macro_scale : hint_range(0.01, 0.5) = 0.042;
uniform float macro_contrast : hint_range(0.0, 0.65) = 0.34;
uniform float triplanar_sharpness : hint_range(1.0, 12.0) = 5.5;
uniform float normal_scale : hint_range(0.0, 0.70) = 0.54;
uniform float roughness_val : hint_range(0.55, 0.98) = 0.89;
uniform float moss_strength : hint_range(0.0, 0.65) = 0.24;
uniform vec3 moss_tint : source_color = vec3(0.42, 0.48, 0.34);

varying vec3 v_local_pos;
varying vec3 v_local_nrm;
varying vec3 v_world_nrm;
varying vec3 v_scale_vec;
varying flat vec3 v_vx;
varying flat vec3 v_vy;
varying flat vec3 v_vz;

void vertex() {
	vec3 sx = max(vec3(
		length(MODEL_MATRIX[0].xyz),
		length(MODEL_MATRIX[1].xyz),
		length(MODEL_MATRIX[2].xyz)
	), vec3(0.01));
	v_scale_vec = sx;
	v_local_pos = VERTEX * sx;

	vec3 n_met = NORMAL / sx;
	float nl_sq = dot(n_met, n_met);
	v_local_nrm = (nl_sq > 1e-8) ? (n_met * inversesqrt(nl_sq)) : vec3(0.0, 1.0, 0.0);

	vec3 wn = (MODEL_MATRIX * vec4(v_local_nrm / sx, 0.0)).xyz;
	float wn_sq = dot(wn, wn);
	v_world_nrm = (wn_sq > 1e-8) ? (wn * inversesqrt(wn_sq)) : vec3(0.0, 1.0, 0.0);

	// Capture per-instance view-space local axes in vertex() so MultiMesh rotations stay exact
	v_vx = (VIEW_MATRIX * vec4(MODEL_MATRIX[0].xyz, 0.0)).xyz;
	v_vy = (VIEW_MATRIX * vec4(MODEL_MATRIX[1].xyz, 0.0)).xyz;
	v_vz = (VIEW_MATRIX * vec4(MODEL_MATRIX[2].xyz, 0.0)).xyz;
}

void fragment() {
	float nl_sq = dot(v_local_nrm, v_local_nrm);
	vec3 n_loc = (nl_sq > 1e-8) ? (v_local_nrm * inversesqrt(nl_sq)) : vec3(0.0, 1.0, 0.0);
	float nw_sq = dot(v_world_nrm, v_world_nrm);
	vec3 n_wld = (nw_sq > 1e-8) ? (v_world_nrm * inversesqrt(nw_sq)) : vec3(0.0, 1.0, 0.0);

	vec3 w = pow(max(abs(n_loc), vec3(0.0001)), vec3(triplanar_sharpness));
	w /= (w.x + w.y + w.z);

	// Downward-aligned vertical rain-streak UVs (Godot UV.y=0 top -> -v_local_pos.y flows down)
	vec2 uv_x = vec2(v_local_pos.z, -v_local_pos.y) * triplanar_scale;
	vec2 uv_y = vec2(v_local_pos.x, v_local_pos.z) * triplanar_scale;
	vec2 uv_z = vec2(v_local_pos.x, -v_local_pos.y) * triplanar_scale;

	vec3 alb_pri = texture(albedo_tex, uv_x).rgb * w.x
		+ texture(albedo_tex, uv_y).rgb * w.y
		+ texture(albedo_tex, uv_z).rgb * w.z;

	// Rotated low-frequency macro variation breaks repetition across 30 m monoliths
	vec2 m_uv_x = vec2(v_local_pos.z * 0.87 + v_local_pos.y * 0.49, -v_local_pos.y * 0.87 + v_local_pos.z * 0.49) * macro_scale;
	vec2 m_uv_y = vec2(v_local_pos.x * 0.87 - v_local_pos.z * 0.49, v_local_pos.z * 0.87 + v_local_pos.x * 0.49) * macro_scale;
	vec2 m_uv_z = vec2(v_local_pos.x * 0.87 + v_local_pos.y * 0.49, -v_local_pos.y * 0.87 + v_local_pos.x * 0.49) * macro_scale;

	vec3 alb_mac = texture(albedo_tex, m_uv_x).rgb * w.x
		+ texture(albedo_tex, m_uv_y).rgb * w.y
		+ texture(albedo_tex, m_uv_z).rgb * w.z;

	// Perceptual luminance (sqrt of linear) keeps macro modulation centered around ~1.0 under AgX
	float mac_luma = sqrt(max(dot(alb_mac, vec3(0.299, 0.587, 0.114)), 0.0));
	float mac_mod = mix(1.0, clamp(mac_luma * 1.45 + 0.30, 0.62, 1.24), macro_contrast);

	float steep_rain = (1.0 - smoothstep(0.35, 0.78, abs(n_wld.y))) * smoothstep(0.50, 0.78, 1.0 - mac_luma);
	float up_moss = smoothstep(0.46, 0.84, n_wld.y) * smoothstep(0.28, 0.72, 1.0 - mac_luma) * moss_strength;

	vec3 col = alb_pri * mac_mod * albedo_tint.rgb;
	col *= mix(1.0, 0.88, steep_rain * macro_contrast);
	col = mix(col, col * moss_tint * 1.35, up_moss);
	col *= clamp(COLOR.rgb, vec3(0.0), vec3(1.12));

	// Seamless local-to-view-space UDN triplanar normal perturbation (zero UV tangent seams)
	float ns = clamp(normal_scale, 0.0, 0.65);
	if (ns > 0.001) {
		vec2 tn_x = (texture(normal_tex, uv_x).xy * 2.0 - 1.0) * ns;
		vec2 tn_y = (texture(normal_tex, uv_y).xy * 2.0 - 1.0) * ns;
		vec2 tn_z = (texture(normal_tex, uv_z).xy * 2.0 - 1.0) * ns;
		vec3 d_loc = vec3(0.0, tn_x.y, tn_x.x) * w.x
			+ vec3(tn_y.x, 0.0, -tn_y.y) * w.y
			+ vec3(tn_z.x, tn_z.y, 0.0) * w.z;

		vec3 n_pert_raw = n_loc + d_loc;
		float np_sq = dot(n_pert_raw, n_pert_raw);
		vec3 n_pert_loc = (np_sq > 1e-8) ? (n_pert_raw * inversesqrt(np_sq)) : n_loc;

		vec3 inv_s = 1.0 / max(v_scale_vec, vec3(0.01));
		vec3 n_view = v_vx * (n_pert_loc.x * inv_s.x)
			+ v_vy * (n_pert_loc.y * inv_s.y)
			+ v_vz * (n_pert_loc.z * inv_s.z);
		float nv_sq = dot(n_view, n_view);
		NORMAL = (nv_sq > 1e-4) ? (n_view * inversesqrt(nv_sq)) : NORMAL;
	}

	ALBEDO = col;
	METALLIC = 0.0;
	ROUGHNESS = clamp(roughness_val + up_moss * 0.06, 0.72, 0.96);
	SPECULAR = 0.28;
}
