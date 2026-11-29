"""Generador del mundo GIGANTE de Duermevela (8 x 8 km). Independiente del motor.

Salidas en assets/world8k/:
  height_8129.png / .r16   alturas 16 bits (Unreal Landscape: 8129x8129, 100 cm/quad)
  height_4097.r32           alturas float32 a ~2 m (herramientas, Godot)
  meta.json                 rango de alturas, escala Z para Unreal, origen
  capas/<capa>.png          pesos 8 bits por capa de material (8129x8129)
  biomas.png                id de región 2048x2048 (ver data/regions.json)
  rios.json, caminos.json, lagos.json, islotes.json
  relieve.png, mapa_base.png  vistas para revisar y para el mapa del juego

Convención: X este, Z sur (como Godot; en Unreal Y = Z). Origen (0,0) en el centro.
Uso: python3 tools/terrain/world8k.py [--fast]
"""
import json, math, os, sys, time, zlib
import numpy as np
from scipy import ndimage
from PIL import Image, ImageDraw, ImageFilter
from numba import njit

FAST = "--fast" in sys.argv
W = 2049 if FAST else 4097          # rejilla de trabajo
EXTENT = 8128.0                      # metros cubiertos (8129 muestras a 1 m)
HALF = EXTENT / 2
STEP = EXTENT / (W - 1)
OUT = "assets/world8k"
os.makedirs(OUT + "/capas", exist_ok=True)
T0 = time.time()


def log(*a):
    print("[%5.1fs]" % (time.time() - T0), *a, flush=True)


coords = (np.arange(W, dtype=np.float32) * STEP - HALF)
X, Z = np.meshgrid(coords, coords)   # X[i,j] = x ; Z[i,j] = z


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def noise(scale, seed):
    r = np.random.default_rng(seed)
    n = int(math.ceil(EXTENT / scale)) + 4
    g = r.random((n, n)).astype(np.float32)
    return ndimage.map_coordinates(g, [(Z + HALF) / scale + 1, (X + HALF) / scale + 1], order=3, mode="wrap").astype(np.float32)


def fbm(scale, octaves, seed, pers=0.5):
    tot = np.zeros((W, W), np.float32); amp = 1.0; norm = 0.0
    for o in range(octaves):
        tot += (noise(scale / 2 ** o, seed + 101 * o) * 2 - 1) * amp
        norm += amp; amp *= pers
    return tot / norm


def ridged(scale, octaves, seed):
    tot = np.zeros((W, W), np.float32); amp = 1.0; norm = 0.0
    for o in range(octaves):
        n = noise(scale / 2 ** o, seed + 57 * o)
        tot += (1 - np.abs(n * 2 - 1)) ** 2 * amp
        norm += amp; amp *= 0.5
    return tot / norm


def dist(cx, cz):
    return np.sqrt((X - cx) ** 2 + (Z - cz) ** 2)


# --------------------------------------------------------------------------- regiones
# estilo = tipo de relieve; base = altura media; musica/ambiente para el juego
REGIONS = [
    # key, nombre, subtitulo, centro, radio, estilo, base
    ("musgovilla", "Musgovilla", "aldea de los gnomos", (0, 0), 380, "aldea", 46),
    ("claro", "El Claro del Despertar", "donde caen los Caídos", (350, 800), 170, "claro", 52),
    ("bosque", "Bosque Añil", "las setas recuerdan", (-200, 1700), 900, "colinas", 58),
    ("cienaga", "La Ciénaga Esmeralda", "donde el agua brilla y algo croa", (-2300, 100), 900, "cienaga", 8),
    ("marisma", "La Marisma de los Faroles", "los faroles bajan solos", (-3000, 1300), 700, "marisma", 5),
    ("juguetes", "El Bosque de los Juguetes Olvidados", "aquí acaban los juguetes que nadie recuerda", (-1900, 2300), 800, "colinas", 62),
    ("gigantes", "El Valle de los Gigantes Dormidos", "no hagas ruido", (-1100, 800), 650, "gigantes", 50),
    ("arboleda", "La Arboleda de los Susurros", "los árboles te miran", (-1500, -1100), 650, "colinas", 82),
    ("terrazas", "Las Terrazas de Té del Ermitaño", "el vapor sube despacio", (-3000, -1300), 600, "terrazas", 90),
    ("castillo", "El Castillo de la Mano", "el rey no duerme", (-2400, -2700), 900, "castillo", 130),
    ("monte", "El Monte del Ojo", "no le sostengas la mirada", (0, -2600), 1200, "monte", 150),
    ("riscos", "Los Riscos de los Nidos", "allá arriba se roba con educación", (-500, -1100), 450, "riscos", 110),
    ("praderas", "Las Praderas del Reloj Parado", "son las tres y diecisiete, siempre", (1200, -700), 900, "praderas", 66),
    ("feria", "La Feria de Medianoche", "la música suena sola", (700, -1700), 350, "llano", 92),
    ("jardines", "Jardines del Caballero Dormido", "las rosas también sueñan", (2200, -2100), 700, "mesa", 150),
    ("observatorio", "El Observatorio del Astrólogo", "las estrellas se mueven si no miras", (3100, -3100), 400, "cabo", 160),
    ("dunas", "Las Dunas de Azúcar Lunar", "el azúcar canta con el viento", (3000, -700), 800, "dunas", 34),
    ("espantapajaros", "El Pueblo de los Espantapájaros", "siempre es fiesta de la cosecha", (1200, 800), 550, "campos", 52),
    ("cementerio", "El Cementerio Risueño", "aquí nadie descansa del todo", (2300, 700), 600, "colinas", 64),
    ("arrecife", "El Arrecife Seco", "los peces nadan en el aire", (2900, 1500), 500, "arrecife", 30),
    ("lago", "El Lago de las Estrellas", "el cielo se mira en él", (1700, 2100), 650, "lago", 44),
    ("biblioteca", "La Biblioteca Ahogada", "silencio, los libros nadan", (1000, 2900), 420, "canon", 40),
    ("muelle", "El Muelle de Nubes", "la barca espera", (3200, 2700), 320, "costa", 26),
    ("orilla", "La Orilla del Fin", "el mundo acaba aquí, y sigue", (200, 3300), 600, "costa", 36),
    ("grutas", "Las Grutas de Cristal", "un mundo bajo el mundo", (-300, -1700), 380, "colinas", 120),
]
GAME_DATA = {  # música, ambiente, color de niebla, encuentros, probabilidad
    "musgovilla": ("musgovilla", "amb_aldea", "#7a6bc4", [], 0.0),
    "claro": ("bosque_anil", "amb_bosque", "#6E5BB5", [], 0.0),
    "bosque": ("bosque_anil", "amb_bosque", "#5f58b8", ["hongos", "fatuos", "duendes", "polilla"], 0.22),
    "cienaga": ("cienaga", "amb_cienaga", "#2f8f8a", ["duendes", "duendes", "fatuos", "hongos"], 0.3),
    "marisma": ("cienaga", "amb_lago", "#8a7f9e", ["procesion_amiga", "sombras"], 0.18),
    "juguetes": ("jardines", "amb_bosque", "#7a5a8a", ["soldaditos", "duendes"], 0.25),
    "gigantes": ("monte_ojo", "amb_monte", "#6f86a8", ["sombras"], 0.1),
    "arboleda": ("bosque_anil", "amb_bosque", "#9a8fc0", ["sombras", "cuervos"], 0.25),
    "terrazas": ("musgovilla", "amb_lago", "#6f9f9a", ["monos", "polilla"], 0.2),
    "castillo": ("castillo_mano", "amb_castillo", "#4a2f78", ["sombras", "esqueletos"], 0.22),
    "monte": ("monte_ojo", "amb_monte", "#6f7fc9", ["cuervos", "esqueletos", "sombras"], 0.22),
    "riscos": ("monte_ojo", "amb_monte", "#5a5f8a", ["cuervos", "polilla"], 0.22),
    "praderas": ("mar_nubes", "amb_monte", "#8f9fd8", ["soldaditos", "polilla"], 0.18),
    "feria": ("cementerio", "amb_aldea", "#8a3f6a", ["duendes", "duendes"], 0.3),
    "jardines": ("jardines", "amb_jardines", "#8a5fb0", ["sombras", "cuervos", "procesion"], 0.25),
    "observatorio": ("mar_nubes", "amb_nubes", "#3f4f9f", [], 0.05),
    "dunas": ("mar_nubes", "amb_nubes", "#b8a8d8", ["gusanos", "esqueletos"], 0.2),
    "espantapajaros": ("musgovilla", "amb_aldea", "#9a6f5a", ["cuervos"], 0.15),
    "cementerio": ("cementerio", "amb_cementerio", "#5a6aa8", ["esqueletos", "esqueletos", "procesion", "cuervos"], 0.35),
    "arrecife": ("mar_nubes", "amb_lago", "#d88fb8", ["medusas"], 0.2),
    "lago": ("mar_nubes", "amb_lago", "#4f6fd0", ["fatuos", "polilla", "buhonero"], 0.18),
    "biblioteca": ("castillo_mano", "amb_cueva", "#3f5f9f", ["sombras"], 0.15),
    "muelle": ("mar_nubes", "amb_nubes", "#9b8fe0", [], 0.0),
    "orilla": ("mar_nubes", "amb_nubes", "#a8a8e0", ["cuervos"], 0.1),
    "grutas": ("castillo_mano", "amb_cueva", "#6a3fa8", ["sombras"], 0.2),
}

# --------------------------------------------------------------------------- forma de la isla
log("forma de la isla")
wx = fbm(900, 3, 11) * 280
wz = fbm(900, 3, 12) * 280
p_exp = 3.0
r_se = (np.abs(X + wx) ** p_exp + np.abs(Z + wz) ** p_exp) ** (1 / p_exp)
edge_R = 3720 + fbm(500, 4, 21) * 230
# cabo del observatorio (NE) y lengua de la marisma (SO)
edge_R += 320 * np.exp(-((X - 3200) ** 2 + (Z + 3200) ** 2) / (2 * 380 ** 2))
edge_R += 200 * np.exp(-((X + 3300) ** 2 + (Z - 1600) ** 2) / (2 * 500 ** 2))
inside = smoothstep(edge_R + 10, edge_R - 70, r_se)
coast_d = edge_R - r_se                      # distancia aproximada a la costa (+ dentro)

# --------------------------------------------------------------------------- relieve por estilo
log("relieves por región")
base_low = fbm(1400, 4, 1) * 14 + fbm(300, 3, 2) * 6
warp_mx = fbm(520, 4, 13)        # deformación de dominio de las regiones (~[-1,1])
warp_mz = fbm(520, 4, 14)
weights = []
heights = []


def giant_bodies(cx, cz):
    """Cuerpos de gigantes tumbados bajo el césped: suma de elipsoides (solo superficie)."""
    h = np.zeros((W, W), np.float32)
    giants = [((cx - 330, cz - 150), 0.4, 3.6), ((cx + 340, cz + 120), 2.3, 3.1), ((cx - 60, cz + 420), 3.9, 2.6)]
    for (gx, gz), ang, sc in giants:
        ca, sa = math.cos(ang), math.sin(ang)
        # coordenadas locales del gigante (u a lo largo del cuerpo)
        u = ((X - gx) * ca + (Z - gz) * sa) / sc
        v = (-(X - gx) * sa + (Z - gz) * ca) / sc
        parts = [  # (u, v, ru, rv, altura)
            (-150, 0, 42, 40, 46),     # cabeza
            (-150, -30, 14, 10, 54),   # nariz
            (-60, 0, 90, 70, 58),      # pecho
            (40, 0, 70, 80, 64),       # barriga
            (150, -40, 110, 26, 32),   # pierna izq
            (150, 40, 110, 26, 32),    # pierna der
            (120, -40, 28, 28, 56),    # rodilla levantada
            (-40, -110, 120, 22, 22),  # brazo
            (-40, 110, 120, 22, 22),   # brazo
        ]
        for pu, pv, ru, rv, ph in parts:
            e = 1 - ((u - pu) / ru) ** 2 - ((v - pv) / rv) ** 2
            h = np.maximum(h, np.sqrt(np.clip(e, 0, 1)) * ph * sc * 0.55)
    return h


for key, name, sub, (cx, cz), R, style, base in REGIONS:
    d = np.sqrt((X - cx + wx * 0.35 + warp_mx * R * 0.55) ** 2 + (Z - cz + wz * 0.35 + warp_mz * R * 0.55) ** 2)
    w = smoothstep(R * 1.45, R * 0.3, d)
    if style == "aldea":
        h = base + fbm(300, 2, 30) * 2.5
    elif style == "claro":
        h = base + fbm(200, 2, 31) * 3
    elif style == "colinas":
        h = base + fbm(380, 4, zlib.crc32(key.encode()) % 1000) * 26 + fbm(90, 3, zlib.crc32(key.encode()) % 997 + 5) * 5
    elif style == "cienaga":
        h = base + fbm(120, 4, 33) * 3.5 + ridged(300, 2, 34) * 3.0
    elif style == "marisma":
        h = base + fbm(200, 3, 35) * 1.6 - ridged(140, 2, 36) * 2.2
    elif style == "gigantes":
        h = base + fbm(260, 3, 37) * 6 + giant_bodies(cx, cz)
    elif style == "terrazas":
        cone = np.clip(1 - d / (R * 0.95), 0, 1) ** 1.2 * 170 + fbm(200, 3, 38) * 30
        step = 7.0
        q = np.floor(cone / step) * step
        frac = (cone - q) / step
        h = base + q + smoothstep(0.82, 1.0, frac) * step
    elif style == "castillo":
        h = base + fbm(240, 3, 39) * 10
    elif style == "monte":
        dd = np.sqrt((X - cx) ** 2 + ((Z - cz) * 1.25) ** 2)
        mount = 470 * np.clip(1 - dd / 1350, 0, 1) ** 1.7
        rid = ridged(420, 6, 40)
        h = base + mount + rid * 190 * smoothstep(1350, 300, dd) + fbm(140, 4, 41) * 18
        # cordillera hacia el este y oeste
        h += 220 * smoothstep(-1800, -3300, Z) * smoothstep(2600, 600, np.abs(X - cx)) * (0.45 + 0.55 * rid)
    elif style == "riscos":
        sp = ridged(70, 3, 42)
        h = base + fbm(200, 3, 43) * 25 + np.clip(sp - 0.55, 0, 1) ** 1.5 * 260 * smoothstep(R, R * 0.3, d)
    elif style == "praderas":
        h = base + fbm(900, 3, 44) * 22 + fbm(240, 3, 45) * 7
    elif style == "llano":
        h = base + fbm(260, 2, 46) * 4
    elif style == "mesa":
        tv = (fbm(900, 2, 47) * 0.5 + 0.5) * 4
        terr = base + (np.floor(tv) + smoothstep(0.65, 1.0, tv - np.floor(tv))) * 10
        h = terr + fbm(120, 3, 48) * 3
    elif style == "cabo":
        h = base * np.clip(1 - d / (R * 1.3), 0, 1) ** 0.7 + 40 + fbm(150, 3, 49) * 8
    elif style == "dunas":
        ang = 0.6
        u = (X * math.cos(ang) + Z * math.sin(ang)) / 95.0 + fbm(400, 2, 50) * 2.2
        ph = u - np.floor(u)
        dune = np.where(ph < 0.72, ph / 0.72, (1 - ph) / 0.28)       # cresta asimétrica
        dune = dune ** 1.6
        amp = 10 + (fbm(700, 2, 51) * 0.5 + 0.5) * 16
        h = base + dune * amp + fbm(600, 3, 52) * 12
    elif style == "campos":
        h = base + fbm(700, 3, 53) * 6
    elif style == "arrecife":
        h = base + fbm(60, 3, 54) * 4 + np.clip(ridged(110, 3, 55) - 0.5, 0, 1) * 30
    elif style == "lago":
        h = base + fbm(300, 3, 56) * 6
    elif style == "canon":
        h = base + fbm(300, 3, 57) * 8
    elif style == "costa":
        h = base + fbm(250, 3, 58) * 9
    else:
        h = base + fbm(300, 3, 59) * 10
    weights.append(w.astype(np.float32))
    heights.append(h.astype(np.float32))
    del d

log("mezcla de regiones")
wsum = np.zeros((W, W), np.float32)
hsum = np.zeros((W, W), np.float32)
for w, h in zip(weights, heights):
    w2 = w ** 1.7
    wsum += w2
    hsum += w2 * h
base_h = 48 + base_low
hmix = (hsum + base_h * 0.02) / (wsum + 0.02)
h = hmix
flat = np.zeros((W, W), np.float32)
for (key, name, sub, cen, R, style, base), w in zip(REGIONS, weights):
    if style in ("aldea", "claro", "llano", "campos", "lago", "cienaga", "marisma", "canon"):
        flat = np.maximum(flat, w)
h += fbm(650, 5, 15) * 16 * (1 - flat) + fbm(160, 3, 16) * 3.5 * (1 - flat)
del heights, hsum

REG = {r[0]: r for r in REGIONS}


def C(key):
    return REG[key][3]


# --------------------------------------------------------------------------- abismo de la Mano
log("abismo de la Mano")
hx, hz = C("castillo")
ach = np.arctan2(Z - hz, X - hx)
dch = np.sqrt((X - hx + wx * 0.25) ** 2 + (Z - hz + wz * 0.25) ** 2)
chasm_r = 250 + 70 * np.sin(ach * 3 + 0.7) + 45 * np.sin(ach * 5 + 2.1) + fbm(90, 3, 60) * 55
h -= 420 * smoothstep(chasm_r + 40, chasm_r - 30, dch)

# --------------------------------------------------------------------------- lagos
log("lago de las estrellas")
lx, lz = C("lago")
dl = np.sqrt((X - lx + wx * 0.5) ** 2 + (Z - lz + wz * 0.5) ** 2)
ang = np.arctan2(Z - lz, X - lx)
lake_R = 470 + 90 * np.sin(ang * 3 + 1.0) + 60 * np.sin(ang * 5 + 2.0) + fbm(150, 2, 61) * 40
LAKE_LEVEL = 38.0
bowl = LAKE_LEVEL - 2 - 22 * np.clip(1 - (dl / lake_R) ** 2, 0, 1)
wl = smoothstep(lake_R + 160, lake_R - 10, dl)
h = np.where(dl < lake_R + 160, h * (1 - wl) + np.minimum(h, bowl + smoothstep(lake_R - 10, lake_R + 160, dl) * 14) * wl, h)
# islas del lago
for (ix, iz, ir, ih) in [(1720, 2080, 90, 48), (1450, 2300, 40, 43), (1990, 1900, 55, 44)]:
    h = np.maximum(h, ih - (dist(ix, iz) / ir) ** 2 * 10)

# --------------------------------------------------------------------------- ríos (cuesta abajo siempre)
log("ríos")
RIVERS = {
    "rio_lento": {"pts": [(300, -1850), (520, -1500), (800, -1200), (1150, -760), (1320, -200), (1420, 400), (1560, 1050), (1640, 1650)], "ancho": 22, "prof": 3.5},
    "rio_lento_salida": {"pts": [(1420, 2480), (1250, 2700), (1050, 2900), (850, 3150), (650, 3500), (560, 3900)], "ancho": 70, "prof": 55, "canon": True},
    "arroyo_tinta": {"pts": [(-650, -1950), (-900, -1700), (-1150, -1450), (-1500, -1150), (-1750, -800), (-2000, -450), (-2200, -150)], "ancho": 12, "prof": 2.5},
    "rio_terrazas": {"pts": [(-2950, -950), (-3150, -400), (-3150, 200), (-3050, 800), (-3000, 1150)], "ancho": 14, "prof": 2.8},
}


def catmull(pts, sub=12):
    pts = [pts[0]] + list(pts) + [pts[-1]]
    out = []
    for i in range(1, len(pts) - 2):
        p0, p1, p2, p3 = map(np.array, (pts[i - 1], pts[i], pts[i + 1], pts[i + 2]))
        for k in range(sub):
            t = k / sub
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    out.append(np.array(pts[-2]))
    return np.array(out, np.float32)


def resample(pts, step):
    out = [pts[0]]
    acc = 0.0
    for a, b in zip(pts[:-1], pts[1:]):
        L = float(np.linalg.norm(b - a))
        n = max(1, int(L / step))
        for k in range(1, n + 1):
            out.append(a + (b - a) * k / n)
    return np.array(out, np.float32)


def sample_h(hm, x, z):
    return ndimage.map_coordinates(hm, [(np.asarray(z) + HALF) / STEP, (np.asarray(x) + HALF) / STEP], order=1, mode="nearest")


def raster_line(points, values):
    """Marca puntos en la rejilla y devuelve máscara + imagen de valores."""
    m = np.zeros((W, W), bool)
    v = np.zeros((W, W), np.float32)
    ii = np.clip(np.round((points[:, 1] + HALF) / STEP).astype(int), 0, W - 1)
    jj = np.clip(np.round((points[:, 0] + HALF) / STEP).astype(int), 0, W - 1)
    m[ii, jj] = True
    v[ii, jj] = values
    return m, v


rivers_out = {}
river_mask_total = np.zeros((W, W), np.float32)
for rk, rv in RIVERS.items():
    sm = catmull(rv["pts"], 14)
    sm = resample(sm, 4.0)
    # meandros: desplazamiento perpendicular sinuoso (no en el cañón)
    if not rv.get("canon"):
        tang = np.gradient(sm, axis=0)
        tang /= np.maximum(np.linalg.norm(tang, axis=1, keepdims=True), 1e-6)
        nrm = np.stack([-tang[:, 1], tang[:, 0]], axis=1)
        sacc = np.arange(len(sm)) * 4.0
        amp = max(rv["ancho"] * 6.5, 95.0)
        off = amp * (np.sin(sacc / 420.0 + 1.3) * 0.65 + np.sin(sacc / 160.0 + 0.4) * 0.35)
        off *= np.clip(sacc / 300.0, 0, 1) * np.clip((sacc[-1] - sacc) / 300.0, 0, 1)
        sm = sm + nrm * off[:, None]
    sm = resample(sm, STEP * 0.5)
    ground = sample_h(h, sm[:, 0], sm[:, 1])
    ground = ndimage.gaussian_filter1d(ground, 20, mode="nearest")
    bed = np.empty_like(ground)
    bed[0] = ground[0] - rv["prof"]
    for k in range(1, len(bed)):
        bed[k] = min(bed[k - 1] - 0.002, ground[k] - rv["prof"])   # siempre baja
    m, vals = raster_line(sm, bed)
    dd, (ni, nj) = ndimage.distance_transform_edt(~m, return_indices=True)
    dd = dd * STEP
    bedimg = vals[ni, nj]
    half_w = rv["ancho"] * 0.5
    if rv.get("canon"):
        wcar = smoothstep(half_w + 25, half_w - 5, dd)        # paredes casi verticales
    else:
        wcar = smoothstep(half_w * 2.4, half_w * 0.6, dd)
    h = h * (1 - wcar) + np.minimum(h, bedimg + (dd / max(half_w, 1)) ** 2 * rv["prof"] * 0.8) * wcar
    river_mask_total = np.maximum(river_mask_total, smoothstep(half_w * 1.1, half_w * 0.5, dd))
    water = bed + rv["prof"] * (0.75 if not rv.get("canon") else 0.15)
    rivers_out[rk] = {"puntos": [[float(p[0]), float(water[i]), float(p[1])] for i, p in enumerate(sm[::max(1, int(12 / STEP))])],
                      "ancho": rv["ancho"], "canon": bool(rv.get("canon", False))}
    del dd, ni, nj, bedimg, wcar

# --------------------------------------------------------------------------- erosión hidráulica
log("erosión hidráulica (numba)")


@njit(cache=True)
def erode(hm, n_drops, seed, max_steps, inertia, cap_k, min_slope, erode_k, depo_k, evap, grav, radius, mask):
    np.random.seed(seed)
    n = hm.shape[0]
    for d in range(n_drops):
        x = np.random.random() * (n - 3) + 1
        y = np.random.random() * (n - 3) + 1
        dx = 0.0; dy = 0.0; vel = 1.0; water = 1.0; sed = 0.0
        for s in range(max_steps):
            ix = int(x); iy = int(y)
            if ix < 1 or iy < 1 or ix >= n - 2 or iy >= n - 2:
                break
            fx = x - ix; fy = y - iy
            h00 = hm[iy, ix]; h10 = hm[iy, ix + 1]; h01 = hm[iy + 1, ix]; h11 = hm[iy + 1, ix + 1]
            gx = (h10 - h00) * (1 - fy) + (h11 - h01) * fy
            gy = (h01 - h00) * (1 - fx) + (h11 - h10) * fx
            hcur = h00 * (1 - fx) * (1 - fy) + h10 * fx * (1 - fy) + h01 * (1 - fx) * fy + h11 * fx * fy
            dx = dx * inertia - gx * (1 - inertia)
            dy = dy * inertia - gy * (1 - inertia)
            l = math.sqrt(dx * dx + dy * dy)
            if l < 1e-9:
                break
            dx /= l; dy /= l
            nx = x + dx; ny = y + dy
            jx = int(nx); jy = int(ny)
            if jx < 1 or jy < 1 or jx >= n - 2 or jy >= n - 2:
                break
            gfx = nx - jx; gfy = ny - jy
            hnew = (hm[jy, jx] * (1 - gfx) * (1 - gfy) + hm[jy, jx + 1] * gfx * (1 - gfy) +
                    hm[jy + 1, jx] * (1 - gfx) * gfy + hm[jy + 1, jx + 1] * gfx * gfy)
            dh = hnew - hcur
            cap = max(-dh, min_slope) * vel * water * cap_k
            k = mask[iy, ix]
            if sed > cap or dh > 0:
                amt = min(dh, sed) if dh > 0 else (sed - cap) * depo_k
                sed -= amt
                hm[iy, ix] += amt * (1 - fx) * (1 - fy)
                hm[iy, ix + 1] += amt * fx * (1 - fy)
                hm[iy + 1, ix] += amt * (1 - fx) * fy
                hm[iy + 1, ix + 1] += amt * fx * fy
            else:
                amt = min((cap - sed) * erode_k * k, -dh)
                for oy in range(-radius, radius + 1):
                    for ox in range(-radius, radius + 1):
                        wgt = max(0.0, radius + 1 - math.sqrt(ox * ox + oy * oy))
                        if wgt <= 0:
                            continue
                        py = iy + oy; px = ix + ox
                        if px < 0 or py < 0 or px >= n or py >= n:
                            continue
                        hm[py, px] -= amt * wgt / (radius * radius * 3.2 + 1)
                sed += amt
            vel = math.sqrt(max(0.0, vel * vel + dh * -grav))
            water *= (1 - evap)
            x = nx; y = ny
    return hm


# máscara: erosionar sobre todo montañas y colinas, nada en aldeas, lagos y caminos
emask = np.clip(smoothstep(60, 220, h) * 0.8 + 0.2, 0, 1).astype(np.float32)
for key in ("musgovilla", "claro", "feria", "espantapajaros"):
    cx, cz = C(key)
    emask *= (1 - smoothstep(REG[key][4] * 1.1, REG[key][4] * 0.5, dist(cx, cz)) * 0.95).astype(np.float32)
emask *= (1 - wl * 0.95).astype(np.float32)
hs = (h / STEP).astype(np.float32)    # alturas en unidades de celda para la erosión
drops = int(W * W * (0.18 if not FAST else 0.1))
hs = erode(hs, drops, 7, 70, 0.08, 4.0, 0.01, 0.3, 0.3, 0.015, 4.0, 2, emask)
h = (hs * STEP).astype(np.float32)
del hs
# térmica suave para suavizar escalones
for it in range(6):
    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        nb = np.roll(np.roll(h, dy, 0), dx, 1)
        diff = h - nb
        move = np.where(diff > 2.4 * STEP, (diff - 2.4 * STEP) * 0.2, 0.0)
        h -= move
        h += np.roll(np.roll(move, -dy, 0), -dx, 1)

# --------------------------------------------------------------------------- caminos
log("caminos")
ROADS = [
    ("musgovilla", "claro"), ("claro", "bosque"), ("musgovilla", "gigantes"), ("gigantes", "cienaga"),
    ("cienaga", "marisma"), ("bosque", "juguetes"), ("juguetes", "marisma"), ("musgovilla", "riscos"),
    ("riscos", "grutas"), ("grutas", "monte"), ("riscos", "arboleda"), ("arboleda", "terrazas"),
    ("arboleda", "castillo"), ("musgovilla", "praderas"), ("praderas", "feria"), ("feria", "monte"),
    ("praderas", "jardines"), ("jardines", "observatorio"), ("praderas", "dunas"), ("musgovilla", "espantapajaros"),
    ("espantapajaros", "cementerio"), ("cementerio", "arrecife"), ("arrecife", "muelle"), ("espantapajaros", "lago"),
    ("lago", "biblioteca"), ("biblioteca", "orilla"), ("bosque", "orilla"), ("lago", "muelle"), ("cementerio", "dunas"),
    ("terrazas", "cienaga"),
]
road_mask = np.zeros((W, W), bool)
road_h = np.zeros((W, W), np.float32)
roads_out = {}
rng = np.random.default_rng(99)
for a, b in ROADS:
    pa, pb = np.array(C(a), np.float32), np.array(C(b), np.float32)
    L = float(np.linalg.norm(pb - pa))
    n = max(3, int(L / 280))
    perp = np.array([-(pb - pa)[1], (pb - pa)[0]]) / max(L, 1)
    pts = [pa]
    for k in range(1, n):
        t = k / n
        pts.append(pa + (pb - pa) * t + perp * rng.normal(0, L * 0.06))
    pts.append(pb)
    sm = resample(catmull(pts, 12), STEP * 0.5)
    ok = sample_h(inside, sm[:, 0], sm[:, 1]) > 0.5
    sm = sm[ok]
    if len(sm) < 4:
        continue
    gh = sample_h(h, sm[:, 0], sm[:, 1])
    gh = ndimage.gaussian_filter1d(gh, 40, mode="nearest")
    lim = 0.09 * STEP * 0.5
    for k in range(1, len(gh)):
        gh[k] = np.clip(gh[k], gh[k - 1] - lim, gh[k - 1] + lim)
    for k in range(len(gh) - 2, -1, -1):
        gh[k] = np.clip(gh[k], gh[k + 1] - lim, gh[k + 1] + lim)
    m, vals = raster_line(sm, gh)
    road_h = np.where(m, vals, road_h)
    road_mask |= m
    roads_out[f"{a}-{b}"] = [[float(p[0]), float(gh[i]), float(p[1])] for i, p in enumerate(sm[::max(1, int(8 / STEP))])]

dr, (ni, nj) = ndimage.distance_transform_edt(~road_mask, return_indices=True)
dr = (dr * STEP).astype(np.float32)
rh = road_h[ni, nj]
wr = smoothstep(11.0, 3.5, dr)
h = h * (1 - wr) + rh * wr
del ni, nj, rh

# --------------------------------------------------------------------------- explanadas de los centros
for key, name, sub, (cx, cz), R, style, base in REGIONS:
    if style in ("aldea", "claro", "llano", "campos"):
        d = dist(cx, cz)
        target = float(sample_h(h, [cx], [cz])[0])
        w = smoothstep(R * 0.45, R * 0.2, d)
        h = h * (1 - w) + target * w

# --------------------------------------------------------------------------- explanadas de los lugares (data/pois.json)
if os.path.exists("data/pois.json"):
    log("explanadas de lugares")
    WATER_LV = {"cienaga": 9.2, "marisma": 5.4, "lago": LAKE_LEVEL}
    for pid, p in json.load(open("data/pois.json")).items():
        r = float(p.get("aplanar", 0) or 0)
        if r <= 0:
            continue
        if p.get("region") in WATER_LV and p.get("y", 99) < WATER_LV[p["region"]] + 0.6:
            continue   # palafitos y cosas en el agua: no crear tierra
        R2 = r * 2.2
        i0 = max(0, int((p["z"] - R2 + HALF) / STEP)); i1 = min(W, int((p["z"] + R2 + HALF) / STEP) + 2)
        j0 = max(0, int((p["x"] - R2 + HALF) / STEP)); j1 = min(W, int((p["x"] + R2 + HALF) / STEP) + 2)
        if i1 <= i0 or j1 <= j0:
            continue
        sub = h[i0:i1, j0:j1]
        d = np.sqrt((X[i0:i1, j0:j1] - p["x"]) ** 2 + (Z[i0:i1, j0:j1] - p["z"]) ** 2)
        core = sub[d < r]
        target = float(np.median(core)) if core.size else float(sub.mean())
        w = smoothstep(R2, r, d)
        h[i0:i1, j0:j1] = sub * (1 - w) + target * w

# --------------------------------------------------------------------------- costa, acantilados e islotes
log("costa e islotes")
CLOUD_FLOOR = -320.0
strata = ridged(45, 2, 70)
cliff = CLOUD_FLOOR + fbm(120, 3, 71) * 30
h = h * inside + cliff * (1 - inside)
# repisas en la caída
band = inside * (1 - inside) * 4
h += band * (strata - 0.5) * 60
islets = []
rng = np.random.default_rng(5)
tries = 0
while len(islets) < 42 and tries < 5000:
    tries += 1
    ax, az = rng.uniform(-HALF + 150, HALF - 150, 2)
    cd = float(sample_h(coast_d, [ax], [az])[0])
    if -520 < cd < -90:
        r = rng.uniform(25, 90)
        top = rng.uniform(5, 45)
        if all(math.dist((ax, az), (i[0], i[2])) > i[3] + r + 60 for i in islets):
            islets.append((float(ax), float(top), float(az), float(r)))
for ax, top, az, r in islets:
    d = dist(ax, az) / r
    shape = top - d ** 2 * 6
    h = np.where(d < 1.15, np.maximum(h, np.where(d < 1.0, shape - (d ** 8) * 260, h)), h)

h = h.astype(np.float32)
log("alturas min %.1f max %.1f" % (h.min(), h.max()))

# --------------------------------------------------------------------------- capas de material
log("capas de material")
gy, gx = np.gradient(h, STEP)
slope = np.sqrt(gx ** 2 + gy ** 2)
n1 = noise(30, 80); n2 = noise(9, 81); n3 = noise(140, 82)
reg_w = {r[0]: w for r, w in zip(REGIONS, weights)}
layers = {}
layers["adoquin"] = smoothstep(3.6 + n2 * 1.2, 2.2 + n2 * 1.0, dr) * (1 - smoothstep(0.55, 0.8, slope))
village = sum(reg_w[k] for k in ("musgovilla", "espantapajaros")) * smoothstep(120, 40, np.minimum(dist(*C("musgovilla")), dist(*C("espantapajaros"))))
layers["adoquin"] = np.maximum(layers["adoquin"], village * (n1 > 0.35))
forest = sum(reg_w[k] for k in ("bosque", "juguetes", "arboleda", "jardines", "claro", "cementerio", "gigantes"))
layers["hojarasca"] = np.clip(forest * (n1 * 1.6 - 0.25), 0, 1)
wet = reg_w["cienaga"] + reg_w["marisma"]
layers["barro"] = np.clip(wet * 1.2 - 0.15, 0, 1) * np.clip(smoothstep(14, 6, h) + 0.25, 0, 1)
layers["barro"] = np.maximum(layers["barro"], river_mask_total * 0.9)
layers["barro"] = np.maximum(layers["barro"], smoothstep(LAKE_LEVEL + 3, LAKE_LEVEL - 1, h) * wl)
layers["arena"] = np.clip(reg_w["dunas"] * 1.3, 0, 1) + np.clip(reg_w["arrecife"] * 0.8, 0, 1) * n1
layers["grava"] = np.clip(smoothstep(7.0, 3.5, dr) - layers["adoquin"], 0, 1) * 0.85
layers["grava"] = np.maximum(layers["grava"], reg_w["riscos"] * 0.5 * n3)
layers["nieve"] = smoothstep(420, 520, h + n3 * 40) * (1 - smoothstep(0.9, 1.3, slope))
layers["roca"] = smoothstep(0.38 + n3 * 0.15, 0.62 + n3 * 0.15, slope)
layers["acantilado"] = smoothstep(0.85, 1.25, slope) + (1 - inside)
layers["coral"] = np.clip(reg_w["arrecife"] * (n2 > 0.55) * 1.0, 0, 1)
# orden de prioridad: lo de arriba tapa lo de abajo; hierba = lo que sobra
order = ["hojarasca", "barro", "arena", "coral", "grava", "adoquin", "nieve", "roca", "acantilado"]
remaining = np.ones((W, W), np.float32)
final = {}
for k in reversed(order):
    v = np.clip(layers[k], 0, 1).astype(np.float32) * remaining
    final[k] = v
    remaining = remaining - v
final["hierba"] = np.clip(remaining, 0, 1)
FULL = 8129
for k, v in final.items():
    img = Image.fromarray((np.clip(v, 0, 1) * 255).astype(np.uint8), "L")
    if not FAST:
        img = img.resize((FULL, FULL), Image.BILINEAR)
    img.save(f"{OUT}/capas/{k}.png", optimize=True)
log("capas:", ", ".join(final.keys()))

# --------------------------------------------------------------------------- exportación de alturas
log("exportando alturas")
hmin, hmax = float(h.min()), float(h.max())
zr = hmax - hmin
h.astype(np.float32).tofile(f"{OUT}/height_{W}.r32")
full = h if FAST else np.asarray(Image.fromarray(h, "F").resize((FULL, FULL), Image.BICUBIC), np.float32)
u16 = np.clip((full - hmin) / zr * 65535.0, 0, 65535).astype(np.uint16)
u16.astype("<u2").tofile(f"{OUT}/height_{FULL if not FAST else W}.r16")
Image.fromarray(u16).save(f"{OUT}/height_{FULL if not FAST else W}.png")
# Unreal: Z(cm) = (v - 32768) * zscale / 128  ->  rango total = 512 * zscale cm
zscale = zr * 100.0 / 512.0
meta = {
    "muestras": FULL if not FAST else W, "metros_por_muestra": EXTENT / ((FULL if not FAST else W) - 1),
    "extension_m": EXTENT, "origen_centro": True, "altura_min_m": hmin, "altura_max_m": hmax,
    "unreal": {"escala_xy": 100.0, "escala_z": zscale, "z_location_cm": (hmin + zr / 2) * 100.0,
                "nota": "Importar height_8129.png como Landscape 8129x8129; Location Z = z_location_cm; Scale = (100,100,escala_z)"},
    "nivel_nubes_m": -180.0, "nivel_lago_m": LAKE_LEVEL, "nivel_cienaga_m": 9.2, "nivel_marisma_m": 5.4,
}
json.dump(meta, open(f"{OUT}/meta.json", "w"), indent=1, ensure_ascii=False)

# --------------------------------------------------------------------------- biomas
log("biomas")
BS = 2048
small_w = [ndimage.zoom(w, BS / W, order=1)[:BS, :BS] for w in weights]
stack = np.stack(small_w)
bid = (np.argmax(stack, axis=0) + 1).astype(np.uint8)
ins_s = ndimage.zoom(inside, BS / W, order=1)[:BS, :BS]
bid[ins_s < 0.5] = 0
Image.fromarray(bid, "L").save(f"{OUT}/biomas.png")
palette = np.array([[20, 20, 40]] + [[int(GAME_DATA[r[0]][2][i:i + 2], 16) for i in (1, 3, 5)] for r in REGIONS], np.uint8)
Image.fromarray(palette[bid]).save(f"{OUT}/biomas_color.png")

# --------------------------------------------------------------------------- datos de juego
regions_json = {}
for i, (key, name, sub, cen, R, style, base) in enumerate(REGIONS):
    mus, amb, fog, enc, prob = GAME_DATA[key]
    regions_json[key] = {"id": i + 1, "nombre": name, "sub": sub, "centro": list(cen), "radio": R, "estilo": style,
                         "musica": mus, "ambiente": amb, "niebla": fog, "encuentros": enc, "prob_encuentro": prob}
json.dump(regions_json, open("data/regions.json", "w"), indent=1, ensure_ascii=False)
json.dump(rivers_out, open(f"{OUT}/rios.json", "w"))
json.dump(roads_out, open(f"{OUT}/caminos.json", "w"))
json.dump({"lago_estrellas": {"centro": [lx, lz], "nivel": LAKE_LEVEL},
           "cienaga": {"centro": list(C("cienaga")), "nivel": 9.2, "radio": 950},
           "marisma": {"centro": list(C("marisma")), "nivel": 5.4, "radio": 760}}, open(f"{OUT}/lagos.json", "w"), indent=1)
json.dump([{"x": a, "z": c, "cima": b, "radio": r} for a, b, c, r in islets], open(f"{OUT}/islotes.json", "w"), indent=1)

# --------------------------------------------------------------------------- vistas
log("vistas")
S = 1024
sm = ndimage.zoom(h, S / W, order=1)[:S, :S]
sgy, sgx = np.gradient(sm)
light = np.clip(0.55 - (sgx * -0.6 + sgy * -0.6) / (EXTENT / S) * 1.6, 0, 1)
hn = np.clip((sm + 50) / 650, 0, 1)
rel = np.dstack([light * (0.25 + hn * 0.75), light * (0.28 + hn * 0.62), light * (0.45 + hn * 0.55)])
bc = ndimage.zoom(palette[bid].astype(np.float32) / 255, (S / BS, S / BS, 1), order=0)[:S, :S]
rel = rel * 0.75 + bc * 0.25 * light[..., None] * 1.6
lk = (sm < LAKE_LEVEL) & (ndimage.zoom(wl, S / W, order=1)[:S, :S] > 0.3)
sw = (sm < 9.2) & (ndimage.zoom(reg_w["cienaga"], S / W, order=1)[:S, :S] > 0.3)
ms = (sm < 5.4) & (ndimage.zoom(reg_w["marisma"], S / W, order=1)[:S, :S] > 0.3)
rv = ndimage.zoom(river_mask_total, S / W, order=1)[:S, :S] > 0.4
rel[lk | rv] = [0.2, 0.45, 0.85]
rel[sw] = [0.1, 0.75, 0.68]
rel[ms] = [0.55, 0.55, 0.7]
rel[sm < -100] = [0.82, 0.82, 0.92]
img = Image.fromarray((np.clip(rel, 0, 1) * 255).astype(np.uint8))
dr_ = ImageDraw.Draw(img)
for k, pts in roads_out.items():
    pp = [((p[0] + HALF) / EXTENT * S, (p[2] + HALF) / EXTENT * S) for p in pts]
    dr_.line(pp, fill=(255, 220, 150), width=1)
for key, name, sub, (cx, cz), R, style, base in REGIONS:
    px, pz = (cx + HALF) / EXTENT * S, (cz + HALF) / EXTENT * S
    dr_.text((px - 20, pz - 5), key, fill=(255, 255, 255))
img.save(f"{OUT}/relieve.png")
log("Hecho.")
