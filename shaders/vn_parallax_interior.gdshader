shader_type spatial;
render_mode diffuse_burley, specular_schlick_ggx;

// Forward Mobile Single-Pass Parallax Interior Mapping Shader (v0.2.23 Rev 6.6)
// Projects 3D depth-mapped Vietnamese shop & building interiors (2x2 atlas:
//   0 = Quan Pho, 1 = Tiem Tap Hoa, 2 = Quan Ca Phe, 3 = Van Phong / Phong Khach)
// into unit tangent-space rooms (+0 extra polygons, +0 Draw Calls) with crisp day
// Fresnel HDRI glass reflections and warm 3D-lit night interiors synced to bsvn_night_factor.

global uniform float bsvn_night_factor;
global uniform int bsvn_graphics_tier;
global uniform vec3 bsvn_world_origin_offset;

uniform sampler2D interior_albedo_tex : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D interior_emissive_tex : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform float room_depth = 0.54;
uniform float glass_reflectivity = 0.42; // ~0.42 glazed windows, ~0.14 open VN ground-floor shopfronts
uniform vec3 glass_tint : source_color = vec3(0.08, 0.13, 0.17);
uniform float forced_room_idx = -1.0; // -1 = deterministic hash (0=Pho, 1=TapHoa, 2=Cafe, 3=Office)
uniform float uv_tile_x = 1.0;
uniform float uv_tile_y = 1.0;

varying vec3 v_local_pos;
varying flat vec2 v_inst_cell;
varying vec3 v_t_vs;
varying vec3 v_b_vs;

float hash_cell(vec2 p) {
	vec3 p3 = fract(vec3(p.xyx) * 0.1031);
	p3 += dot(p3, p3.yzx + 33.33);
	return fract((p3.x + p3.y) * p3.z);
}

void vertex() {
	v_local_pos = VERTEX;
	v_inst_cell = floor((MODEL_MATRIX[3].xz + bsvn_world_origin_offset.xz) * 0.20);

	// Build guaranteed world-upright orthonormal fallback basis in view space for GLBs lacking TANGENT
	vec3 nw_raw = (MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz;
	float nw_sq = dot(nw_raw, nw_raw);
	vec3 nw = (nw_sq > 1e-8) ? (nw_raw * inversesqrt(nw_sq)) : vec3(0.0, 0.0, 1.0);
	vec3 up_ref = (abs(nw.y) < 0.92) ? vec3(0.0, 1.0, 0.0) : vec3(0.0, 0.0, -1.0);
	vec3 rw_raw = cross(up_ref, nw);
	float rw_sq = dot(rw_raw, rw_raw);
	vec3 rw = (rw_sq > 1e-8) ? (rw_raw * inversesqrt(rw_sq)) : vec3(1.0, 0.0, 0.0);
	vec3 uw = normalize(cross(nw, rw));

	v_t_vs = (VIEW_MATRIX * vec4(rw, 0.0)).xyz;
	v_b_vs = (VIEW_MATRIX * vec4(uw, 0.0)).xyz;
}

void fragment() {
	float gl_refl = clamp(glass_reflectivity, 0.0, 1.0);
	float gl_smooth = smoothstep(0.08, 0.48, gl_refl);
	float nf_raw = clamp(bsvn_night_factor, 0.0, 1.0);
	float nf = smoothstep(0.15, 0.75, nf_raw);
	vec3 n_vs = normalize(NORMAL);
	vec3 v_vs = normalize(VIEW);
	float ndotv = clamp(dot(n_vs, v_vs), 0.0, 1.0);
	float fresnel = clamp(gl_refl + pow(1.0 - ndotv, 4.0) * 0.55, 0.0, 0.95);

	if (bsvn_graphics_tier == 0) {
		// Fast Low-tier bypass: crisp reflective tinted glass + soft night glow (0 raycast)
		ALBEDO = glass_tint * mix(0.85, 1.18, fresnel);
		ROUGHNESS = mix(0.28, 0.06, gl_smooth);
		METALLIC = mix(0.04, 0.14, gl_refl);
		SPECULAR = 0.86;
		EMISSION = vec3(0.95, 0.74, 0.42) * (0.26 * nf);
	} else {
		// Safe tangent-space basis (uses mesh TANGENT/BINORMAL when valid & upright, else orthonormal fallback)
		float tl_sq = dot(v_t_vs, v_t_vs);
		float bl_sq = dot(v_b_vs, v_b_vs);
		vec3 t_fb = (tl_sq > 1e-6) ? (v_t_vs * inversesqrt(tl_sq)) : vec3(1.0, 0.0, 0.0);
		vec3 d_fb = (bl_sq > 1e-6) ? (-v_b_vs * inversesqrt(bl_sq)) : vec3(0.0, -1.0, 0.0);

		vec3 t_vs = t_fb;
		vec3 d_vs = d_fb;
		if (length(TANGENT) > 0.1 && length(BINORMAL) > 0.1) {
			vec3 t_m = normalize(TANGENT);
			vec3 b_m = normalize(BINORMAL);
			if (dot(b_m, d_fb) > 0.25) {
				t_vs = t_m;
				d_vs = b_m;
			}
		}

		vec2 tile_sz = max(vec2(uv_tile_x, uv_tile_y), vec2(0.01));
		vec2 tiled_uv = UV * tile_sz;
		vec2 uv_cell = floor(tiled_uv);
		vec2 cell_uv = fract(tiled_uv);

		// Deterministic per-storefront-bay room index (varies across instances, UV tiles & multi-bay row quads)
		vec2 bay_cell = vec2(0.0);
		vec3 dpdx = dFdx(v_local_pos);
		vec3 dpdy = dFdy(v_local_pos);
		vec2 dux = dFdx(UV);
		vec2 duy = dFdy(UV);
		float det = dux.x * duy.y - dux.y * duy.x;
		if (abs(det) > 1e-6) {
			vec3 dpdu = (dpdx * duy.y - dpdy * dux.y) / det;
			vec3 dpdv = (dpdy * dux.x - dpdx * duy.x) / det;
			vec3 q_ctr = v_local_pos + dpdu * ((0.5 - cell_uv.x) / tile_sz.x) + dpdv * ((0.5 - cell_uv.y) / tile_sz.y);
			bay_cell = floor((vec2(q_ctr.x + q_ctr.z, q_ctr.y) + vec2(0.37, 0.29)) * 0.3333);
		}
		float cell_h = hash_cell(v_inst_cell + uv_cell * 3.17 + bay_cell * 5.73);
		float q_idx = (forced_room_idx >= 0.0)
			? clamp(floor(forced_room_idx), 0.0, 3.0)
			: min(floor(cell_h * 4.0), 3.0);

		// Tangent-space raycast inside unit room cube [0,1]x[0,1]x[-d, 0]
		float d_room = clamp(room_depth, 0.15, 2.0);
		vec3 ray_vs = -v_vs;
		vec3 r_dir = vec3(dot(ray_vs, t_vs), dot(ray_vs, d_vs), min(dot(ray_vs, n_vs), -0.05));
		vec3 p0 = vec3(cell_uv.x, cell_uv.y, 0.0);

		float t_back = -d_room / r_dir.z;
		float t_x = (abs(r_dir.x) > 1e-4) ? (((r_dir.x > 0.0) ? (1.0 - p0.x) : -p0.x) / r_dir.x) : 1e5;
		float t_y = (abs(r_dir.y) > 1e-4) ? (((r_dir.y > 0.0) ? (1.0 - p0.y) : -p0.y) / r_dir.y) : 1e5;
		float t_hit = min(t_back, min(max(t_x, 0.0), max(t_y, 0.0)));
		vec3 hit = p0 + r_dir * t_hit;

		// Seamless perspective box projection onto 2D interior card (center 55% = back wall, borders = side/floor/ceiling)
		float depth_01 = clamp(-hit.z / d_room, 0.0, 1.0);
		float margin = 0.225 * depth_01;
		vec2 room_uv = vec2(margin) + clamp(hit.xy, vec2(0.0), vec2(1.0)) * (1.0 - 2.0 * margin);

		// Quadrant 0..3 inside 2x2 atlas with tiny 0.4% inset to eliminate mip bleed across seams
		vec2 q_off = vec2(mod(q_idx, 2.0) * 0.5, floor(q_idx * 0.5) * 0.5);
		vec2 atlas_uv = q_off + (vec2(0.004) + clamp(room_uv, vec2(0.0), vec2(1.0)) * 0.992) * 0.5;

		// Room interior depth AO + soft wall-corner darkening
		vec2 edge_d = min(cell_uv, vec2(1.0) - cell_uv);
		float frame_ao = smoothstep(0.0, 0.08, min(edge_d.x, edge_d.y));
		float depth_ao = mix(0.95, 0.54, depth_01) * mix(0.76, 1.0, frame_ao);

		vec3 int_alb = texture(interior_albedo_tex, atlas_uv).rgb * depth_ao;
		vec3 int_emi = texture(interior_emissive_tex, atlas_uv).rgb * mix(0.78, 1.0, frame_ao);

		// Blend 3D interior depth under crisp glossy Fresnel exterior glass reflection
		float int_vis = mix(1.06, 0.50, gl_smooth);
		ALBEDO = mix(int_alb * int_vis, glass_tint, fresnel * mix(0.24, 0.66, gl_smooth));
		ROUGHNESS = mix(0.28, 0.05, gl_smooth);
		METALLIC = mix(0.04, 0.14, gl_refl);
		SPECULAR = 0.90;

		// Daytime subtle interior tungsten fill on open ground-floor shopfronts + rich 3D warm night glow
		float open_shop = 1.0 - smoothstep(0.12, 0.32, gl_refl);
		float day_fill = open_shop * 0.24 * (1.0 - nf);
		float occ_seed = fract(cell_h * 7.31 + 0.19);
		float night_occ = mix(mix(0.20, 1.0, step(0.22, occ_seed)), 1.0, open_shop);
		vec3 warm_room = int_emi * 1.40 + int_alb * vec3(1.12, 0.92, 0.66) * 0.42;
		EMISSION = int_alb * day_fill + warm_room * (nf * night_occ * mix(1.0, 0.68, fresnel * 0.50));
	}
}
