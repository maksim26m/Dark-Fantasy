shader_type spatial;
render_mode cull_back, diffuse_burley, specular_schlick_ggx;
// Terreno de Duermevela: clipmap con geomorfismo + mezcla de capas por splat y pendiente.
// Capas del array: 0 hierba, 1 bosque, 2 roca, 3 acantilado, 4 adoquín, 5 barro, 6 grava.

uniform sampler2D heightmap : filter_nearest, repeat_disable;
uniform sampler2D splatmap : filter_linear_mipmap, repeat_disable;
uniform sampler2DArray albedo_arr : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2DArray normal_arr : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D macro_noise : filter_linear_mipmap, repeat_enable;

uniform float hm_size = 2049.0;
uniform float hm_half = 1024.0;
uniform float hm_step = 1.0;
uniform vec3 path_glow_color : source_color = vec3(0.5, 0.89, 1.0);
uniform float path_glow = 1.6;
uniform float sparkle_amount = 1.0;
uniform vec3 moss_tint : source_color = vec3(0.55, 0.62, 0.85);
uniform vec3 rock_tint : source_color = vec3(0.62, 0.62, 0.85);
uniform float saturation = 0.62;
uniform float brightness = 0.78;

instance uniform float lod_spacing = 1.0;
instance uniform float lod_extent = 64.0;
instance uniform float lod_last = 0.0;

varying vec3 w_pos;
varying vec3 w_nrm;

float hfetch(ivec2 p) {
	p = clamp(p, ivec2(0), ivec2(int(hm_size) - 1));
	return texelFetch(heightmap, p, 0).r;
}

// Muestreo bilineal manual (sirve aunque la GPU no filtre floats de 32 bits).
float height_at(vec2 xz) {
	vec2 g = (xz + hm_half) / hm_step;
	vec2 f = fract(g);
	ivec2 i = ivec2(floor(g));
	float a = hfetch(i);
	float b = hfetch(i + ivec2(1, 0));
	float c = hfetch(i + ivec2(0, 1));
	float d = hfetch(i + ivec2(1, 1));
	return mix(mix(a, b, f.x), mix(c, d, f.x), f.y);
}

void vertex() {
	vec3 wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	vec2 center = MODEL_MATRIX[3].xz;
	vec2 rel = wp.xz - center;
	float dmax = max(abs(rel.x), abs(rel.y));
	float morph = (lod_last > 0.5) ? 0.0 : smoothstep(lod_extent * 0.62, lod_extent * 0.94, dmax);
	vec2 grid = VERTEX.xz / lod_spacing;
	vec2 fr = fract(grid * 0.5) * 2.0;
	wp.xz -= fr * lod_spacing * morph;
	float h = height_at(wp.xz);
	// los niveles gruesos van un pelín por debajo para que el fino gane en el solape
	h -= lod_spacing * 0.004;
	float e = max(lod_spacing, hm_step);
	float hl = height_at(wp.xz - vec2(e, 0.0));
	float hr = height_at(wp.xz + vec2(e, 0.0));
	float hd = height_at(wp.xz - vec2(0.0, e));
	float hu = height_at(wp.xz + vec2(0.0, e));
	vec3 n = normalize(vec3(hl - hr, 2.0 * e, hd - hu));
	w_nrm = n;
	w_pos = vec3(wp.x, h, wp.z);
	VERTEX = (inverse(MODEL_MATRIX) * vec4(w_pos, 1.0)).xyz;
	NORMAL = (inverse(MODEL_MATRIX) * vec4(n, 0.0)).xyz;
}

vec4 tex_a(vec2 uv, float layer) { return texture(albedo_arr, vec3(uv, layer)); }
vec4 tex_n(vec2 uv, float layer) { return texture(normal_arr, vec3(uv, layer)); }

vec3 unpack_n(vec4 t) {
	vec2 xy = t.rg * 2.0 - 1.0;
	return vec3(xy, sqrt(max(0.0, 1.0 - dot(xy, xy))));
}

// Muestra de capa con antirrepetición (dos escalas mezcladas por ruido macro).
void layer_sample(vec2 p, float layer, float tile, float macro, out vec4 a, out vec4 n) {
	vec2 uv1 = p / tile;
	vec2 uv2 = mat2(vec2(0.8, 0.6), vec2(-0.6, 0.8)) * p / (tile * 3.7);
	vec4 a1 = tex_a(uv1, layer), a2 = tex_a(uv2, layer);
	vec4 n1 = tex_n(uv1, layer), n2 = tex_n(uv2, layer);
	float k = smoothstep(0.35, 0.65, macro) * 0.55;
	a = mix(a1, a2, k);
	n = mix(n1, n2, k);
}

// Triplanar para rocas y acantilados.
void triplanar(vec3 p, vec3 nw, float layer, float tile, out vec4 a, out vec3 nn, out float rough) {
	vec3 bw = pow(abs(nw), vec3(4.0));
	bw /= (bw.x + bw.y + bw.z);
	vec4 ax = tex_a(p.zy / tile, layer), ay = tex_a(p.xz / tile, layer), az = tex_a(p.xy / tile, layer);
	vec4 tx = tex_n(p.zy / tile, layer), ty = tex_n(p.xz / tile, layer), tz = tex_n(p.xy / tile, layer);
	a = ax * bw.x + ay * bw.y + az * bw.z;
	vec3 nx = unpack_n(tx), ny = unpack_n(ty), nz = unpack_n(tz);
	// whiteout blend
	nx = vec3(nx.xy + nw.zy, abs(nx.z) * nw.x);
	ny = vec3(ny.xy + nw.xz, abs(ny.z) * nw.y);
	nz = vec3(nz.xy + nw.xy, abs(nz.z) * nw.z);
	nn = normalize(nx.zyx * bw.x + ny.xzy * bw.y + nz.xyz * bw.z);
	rough = tx.b * bw.x + ty.b * bw.y + tz.b * bw.z;
}

float hash12(vec2 p) {
	vec3 p3 = fract(vec3(p.xyx) * 0.1031);
	p3 += dot(p3, p3.yzx + 33.33);
	return fract((p3.x + p3.y) * p3.z);
}

void fragment() {
	vec3 nw = normalize(w_nrm);
	vec2 p = w_pos.xz;
	vec2 suv = (p + hm_half) / (2.0 * hm_half);
	vec4 splat = texture(splatmap, suv);
	float macro = texture(macro_noise, p / 180.0).r;
	float macro2 = texture(macro_noise, p / 37.0 + 0.3).r;
	float slope = 1.0 - nw.y;

	vec4 a_g, n_g, a_l, n_l, a_p, n_p, a_m, n_m, a_d, n_d;
	layer_sample(p, 0.0, 3.2, macro, a_g, n_g);
	layer_sample(p, 1.0, 3.8, macro, a_l, n_l);
	layer_sample(p, 4.0, 2.6, macro, a_p, n_p);
	layer_sample(p, 5.0, 4.0, macro, a_m, n_m);
	layer_sample(p, 6.0, 3.0, macro, a_d, n_d);

	// Mezcla por altura de textura: transiciones orgánicas.
	float w_leaf = clamp(splat.g * 1.2 + (a_l.a - a_g.a) * 0.6 * splat.g, 0.0, 1.0);
	vec4 alb = mix(a_g, a_l, w_leaf);
	vec4 nor = mix(n_g, n_l, w_leaf);
	float w_dirt = clamp(splat.a * 1.3 + (a_d.a - 0.5) * 0.8 * splat.a, 0.0, 1.0);
	alb = mix(alb, a_d, w_dirt); nor = mix(nor, n_d, w_dirt);
	float w_mud = clamp(splat.b * 1.3 + (a_m.a - 0.5) * 0.6 * splat.b, 0.0, 1.0);
	alb = mix(alb, a_m, w_mud); nor = mix(nor, n_m, w_mud);
	float w_path = clamp(splat.r * 1.4 + (a_p.a - 0.5) * 0.9 * splat.r, 0.0, 1.0) * (1.0 - smoothstep(0.35, 0.6, slope));
	alb = mix(alb, a_p, w_path); nor = mix(nor, n_p, w_path);

	// Normal de detalle (proyección vertical) sobre la normal geométrica.
	vec3 dn = unpack_n(nor);
	vec3 n_top = normalize(vec3(nw.x + dn.x * 0.9, nw.y, nw.z - dn.y * 0.9));
	float rough = nor.b;
	float ao = nor.a;

	// Roca y acantilado por pendiente (triplanar).
	float w_rock = smoothstep(0.22 + macro2 * 0.12, 0.42 + macro2 * 0.1, slope);
	float w_cliff = smoothstep(0.5, 0.72, slope) ;
	vec3 n_final = n_top;
	if (w_rock > 0.001) {
		vec4 ar; vec3 nr; float rr;
		triplanar(w_pos, nw, 2.0, 5.0, ar, nr, rr);
		vec4 ac; vec3 nc; float rc;
		triplanar(w_pos * vec3(1.0, 1.6, 1.0), nw, 3.0, 11.0, ac, nc, rc);
		ar.rgb *= rock_tint;
		ar = mix(ar, ac, w_cliff);
		nr = normalize(mix(nr, nc, w_cliff));
		rr = mix(rr, rc, w_cliff);
		alb = mix(alb, ar, w_rock);
		n_final = normalize(mix(n_top, nr, w_rock));
		rough = mix(rough, rr, w_rock);
		ao = mix(ao, 1.0, w_rock);
	}

	// Gradación lunar: desaturar, enfriar y oscurecer suavemente.
	vec3 col = alb.rgb;
	float lum = dot(col, vec3(0.299, 0.587, 0.114));
	col = mix(vec3(lum), col, saturation);
	col *= mix(vec3(1.0), moss_tint, (1.0 - w_rock) * (1.0 - w_path) * 0.55);
	col *= brightness * (0.85 + macro * 0.3);
	ALBEDO = col;
	ROUGHNESS = clamp(rough * 0.9 + 0.08, 0.0, 1.0);
	AO = ao;
	AO_LIGHT_AFFECT = 0.4;
	NORMAL = normalize((VIEW_MATRIX * vec4(n_final, 0.0)).xyz);

	// Juntas brillantes de los adoquines (camino que guía).
	float joint = 1.0 - smoothstep(0.12, 0.34, a_p.a);
	float pulse = 0.75 + 0.25 * sin(TIME * 0.9 + p.x * 0.05 + p.y * 0.04);
	vec3 emi = path_glow_color * joint * w_path * path_glow * pulse;

	// Rocío que centellea en la hierba (destellos pequeños, sólo cerca).
	float dist_cam = length(CAMERA_POSITION_WORLD - w_pos);
	if (sparkle_amount > 0.0 && dist_cam < 28.0) {
		vec2 cell = floor(p * 3.0);
		float r = hash12(cell);
		if (r > 0.965) {
			vec2 cpos = (cell + vec2(hash12(cell + 7.1), hash12(cell + 3.7))) / 3.0;
			float dd = length(p - cpos);
			float tw = pow(max(0.0, sin(TIME * (1.0 + r * 3.0) + r * 40.0)), 8.0);
			float spark = smoothstep(0.035, 0.0, dd) * tw * (1.0 - smoothstep(14.0, 28.0, dist_cam));
			emi += vec3(0.75, 0.85, 1.0) * spark * 4.0 * sparkle_amount * (1.0 - w_rock) * (1.0 - w_path);
		}
	}
	EMISSION = emi;
}
