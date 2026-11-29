shader_type sky;
render_mode use_quarter_res_pass;
// Cielo nocturno de Duermevela: degradado índigo-cobalto-lavanda, estrellas que titilan
// (las brillantes con destello de 4 puntas), nubes lentas iluminadas por la luna y halo lunar.

uniform vec3 zenith : source_color = vec3(0.045, 0.05, 0.19);
uniform vec3 mid : source_color = vec3(0.10, 0.13, 0.42);
uniform vec3 horizon : source_color = vec3(0.42, 0.36, 0.72);
uniform vec3 below : source_color = vec3(0.16, 0.13, 0.32);
uniform vec3 cloud_col : source_color = vec3(0.55, 0.52, 0.85);
uniform vec3 cloud_dark : source_color = vec3(0.12, 0.11, 0.30);
uniform vec3 halo_col : source_color = vec3(0.75, 0.82, 1.0);
uniform float star_amount = 1.0;
uniform float cloud_cover = 0.5;
uniform float cloud_speed = 0.004;
uniform float time_offset = 0.0;
uniform float eyes_open = 0.0;       // 0..1: cuánto se abren los ojos del cielo (progreso)

float hash13(vec3 p3) {
	p3 = fract(p3 * 0.1031);
	p3 += dot(p3, p3.zyx + 31.32);
	return fract((p3.x + p3.y) * p3.z);
}

float hash12(vec2 p) {
	vec3 p3 = fract(vec3(p.xyx) * 0.1031);
	p3 += dot(p3, p3.yzx + 33.33);
	return fract((p3.x + p3.y) * p3.z);
}

float vnoise(vec2 p) {
	vec2 i = floor(p), f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	float a = hash12(i), b = hash12(i + vec2(1, 0)), c = hash12(i + vec2(0, 1)), d = hash12(i + vec2(1, 1));
	return mix(mix(a, b, f.x), mix(c, d, f.x), f.y);
}

float fbm(vec2 p) {
	float s = 0.0, a = 0.5;
	for (int i = 0; i < 5; i++) {
		s += vnoise(p) * a;
		p = p * 2.03 + vec2(1.7, 9.2);
		a *= 0.5;
	}
	return s;
}

// Estrellas en celdas de una rejilla sobre la esfera.
vec3 stars(vec3 dir, float t) {
	vec3 col = vec3(0.0);
	for (int layer = 0; layer < 2; layer++) {
		float scale = layer == 0 ? 180.0 : 70.0;
		vec3 p = dir * scale;
		vec3 cell = floor(p);
		vec3 f = fract(p) - 0.5;
		float h = hash13(cell + float(layer) * 17.0);
		float thresh = layer == 0 ? 0.86 : 0.965;
		if (h > thresh) {
			vec3 off = vec3(hash13(cell + 1.3), hash13(cell + 2.7), hash13(cell + 5.1)) - 0.5;
			vec3 d = f - off * 0.6;
			float r = length(d);
			float tw = 0.55 + 0.45 * sin(t * (0.8 + h * 3.0) + h * 60.0);
			float core = smoothstep(layer == 0 ? 0.11 : 0.09, 0.0, r);
			vec3 tint = mix(vec3(0.75, 0.82, 1.0), vec3(1.0, 0.93, 0.8), hash13(cell + 9.9));
			col += tint * core * tw * (layer == 0 ? 1.2 : 3.5);
			if (layer == 1) {
				// destello de 4 puntas
				vec2 q = vec2(length(d.xz), d.y);
				float cross_h = smoothstep(0.012, 0.0, abs(d.y)) * smoothstep(0.45, 0.0, length(d.xz));
				float cross_v = smoothstep(0.012, 0.0, length(d.xz) * 0.5) * smoothstep(0.45, 0.0, abs(d.y));
				col += vec3(0.62, 0.77, 1.0) * (cross_h + cross_v) * tw * 1.6;
			}
		}
	}
	return col;
}

void sky() {
	vec3 dir = EYEDIR;
	float t = TIME + time_offset;
	float y = dir.y;
	vec3 col;
	if (y > 0.0) {
		col = mix(horizon, mid, smoothstep(0.0, 0.28, y));
		col = mix(col, zenith, smoothstep(0.25, 0.85, y));
	} else {
		col = mix(horizon, below, smoothstep(0.0, -0.25, y));
	}

	// Halo de la luna
	vec3 ld = normalize(LIGHT0_DIRECTION);
	float md = max(dot(dir, ld), 0.0);
	col += halo_col * (pow(md, 12.0) * 0.35 + pow(md, 90.0) * 0.6 + pow(md, 3.0) * 0.06);

	if (!AT_QUARTER_RES_PASS) {
		// estrellas sólo por encima del horizonte, atenuadas cerca de la luna y de las nubes
		if (y > -0.02) {
			col += stars(dir, t) * star_amount * smoothstep(-0.02, 0.2, y) * (1.0 - pow(md, 20.0));
		}
	}

	// Nubes: capa plana proyectada
	if (y > 0.0) {
		vec2 uv = dir.xz / (y + 0.12) * 0.9;
		uv += vec2(t * cloud_speed, t * cloud_speed * 0.4);
		float n = fbm(uv * 1.3);
		float n2 = fbm(uv * 3.1 + 4.0);
		float cov = smoothstep(1.0 - cloud_cover, 1.0 - cloud_cover + 0.35, n * 0.75 + n2 * 0.35);
		float lit = pow(md, 4.0) * 0.8 + 0.25 + (n2 - 0.5) * 0.4;
		vec3 cc = mix(cloud_dark, cloud_col, clamp(lit, 0.0, 1.0));
		// borde plateado cerca de la luna
		cc += halo_col * pow(md, 24.0) * (1.0 - n2) * 1.4;
		float fade = smoothstep(0.0, 0.18, y);
		col = mix(col, cc, cov * fade * 0.92);
	}
	COLOR = col;
}
