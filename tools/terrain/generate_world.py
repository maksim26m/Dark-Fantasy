"""Generador del mundo de Duermevela.

Produce (en assets/world/):
  height.r32     alturas float32 little-endian, 2049x2049, 1 m por muestra.
                 Fila i -> z = i - 1024 ; columna j -> x = j - 1024 (coordenadas Godot).
  splat.png      2048x2048 RGBA: R=adoquín (caminos), G=hojarasca de bosque,
                 B=barro de ciénaga, A=tierra/grava.
  regions.png    512x512 L: id de región (ver data/regions.json) por píxel.
  map_base.png   1024x1024 mapa de pergamino estilizado para la interfaz.
  relief.png     vista de relieve para depuración.
  paths.json     polilíneas de caminos (para colocar farolas, carteles…).

Uso (desde la raíz del proyecto):  python3 tools/terrain/generate_world.py
"""
import json, math, os, sys
import numpy as np
from scipy import ndimage
from PIL import Image, ImageDraw, ImageFilter

N = 2049
HALF = 1024
OUT = "assets/world"
os.makedirs(OUT, exist_ok=True)

REG = json.load(open("data/regions.json"))
POIS = json.load(open("data/pois.json"))

xs = np.arange(N, dtype=np.float32) - HALF
X, Z = np.meshgrid(xs, xs)          # X[i,j] = x mundo ; Z[i,j] = z mundo


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def noise(scale, seed):
    """Ruido de valor suave (cúbico) con tamaño de rasgo `scale` metros, en [0,1]."""
    r = np.random.default_rng(seed)
    n = int(math.ceil(N / scale)) + 4
    g = r.random((n, n)).astype(np.float32)
    ci = (Z + HALF) / scale + 1.0
    cj = (X + HALF) / scale + 1.0
    return ndimage.map_coordinates(g, [ci, cj], order=3, mode="wrap").astype(np.float32)


def fbm(scale, octaves, seed, pers=0.5):
    tot = np.zeros((N, N), np.float32)
    amp, norm = 1.0, 0.0
    for o in range(octaves):
        tot += (noise(scale / (2 ** o), seed + o * 101) * 2 - 1) * amp
        norm += amp
        amp *= pers
    return tot / norm      # ~[-1,1]


def ridged(scale, octaves, seed):
    tot = np.zeros((N, N), np.float32)
    amp, norm = 1.0, 0.0
    for o in range(octaves):
        n = noise(scale / (2 ** o), seed + o * 57)
        tot += (1.0 - np.abs(n * 2 - 1)) ** 2 * amp
        norm += amp
        amp *= 0.5
    return tot / norm      # [0,1]


def dist(cx, cz):
    return np.sqrt((X - cx) ** 2 + (Z - cz) ** 2)


def c(name):
    return REG[name]["centro"]


print("· ruido base")
warp_x = fbm(300, 3, 11) * 60
warp_z = fbm(300, 3, 12) * 60
base_n = fbm(420, 5, 1)
hills = fbm(160, 4, 2)

# ------------------------------------------------------------------ alturas base
h = 26 + base_n * 12 + hills * 7

# Bosque Añil: colinas suaves
d = dist(*c("bosque"))
w = smoothstep(460, 200, d)
h += w * (fbm(110, 4, 3) * 16 + 6)

# Monte del Ojo
cx, cz = c("monte")
d = np.sqrt((X - cx) ** 2 + ((Z - cz) * 1.15) ** 2)
mount = 236 * np.clip(1 - d / 560, 0, 1) ** 1.9
rid = ridged(140, 5, 4)
h += mount + rid * 46 * smoothstep(520, 120, d) + fbm(60, 3, 5) * 6 * smoothstep(500, 200, d)
# cresta norte que cae al vacío
h += 80 * smoothstep(-520, -900, Z) * smoothstep(700, 150, np.abs(X)) * (0.6 + 0.4 * rid)
# hornacina del ojo (cara sur): rebaja suave delante para que el ojo asome
eye_x, eye_z = POIS["ojo_monte"]["x"], POIS["ojo_monte"]["z"]
de = np.sqrt((X - eye_x) ** 2 + ((Z - eye_z) * 1.4) ** 2)
h -= 26 * smoothstep(60, 0, de)

# Jardines: meseta con terrazas
d = dist(*c("jardines"))
wj = smoothstep(300, 180, d)
terr = 82 + np.floor((fbm(200, 2, 6) * 0.5 + 0.5) * 3) * 4
h = h * (1 - wj) + terr * wj + fbm(80, 3, 7) * 2 * wj

# Cementerio: lomas
d = dist(*c("cementerio"))
w = smoothstep(320, 120, d)
h += w * (fbm(90, 4, 8) * 18 + 14)

# Castillo de la Mano: meseta y abismo central
cx, cz = c("castillo")
d = dist(cx, cz)
wr = smoothstep(380, 240, d)
h = h * (1 - wr) + (64 + fbm(70, 3, 9) * 5) * wr
chasm_r = 128 + fbm(40, 2, 10) * 14
h -= 300 * smoothstep(chasm_r + 26, chasm_r - 18, d)

# Ciénaga: tierras bajas, montículos y canales
d = np.sqrt((X - c("cienaga")[0] + warp_x * 0.5) ** 2 + (Z - c("cienaga")[1] + warp_z * 0.5) ** 2)
wc = smoothstep(430, 230, d)
swamp = 4.6 + fbm(55, 4, 13) * 3.2 + ridged(140, 2, 14) * 2.2
h = h * (1 - wc) + swamp * wc

# Lago de las Estrellas
cx, cz = c("lago")
d = np.sqrt((X - cx + warp_x * 0.3) ** 2 + (Z - cz + warp_z * 0.3) ** 2)
R = 175
lake = 12.0 - 13.0 * np.clip(1 - (d / R) ** 2, 0, 1)
wl = smoothstep(R + 70, R - 10, d)
h = h * (1 - wl) + np.minimum(h, lake + smoothstep(R - 10, R + 70, d) * 10) * wl
# isla de la pirámide
pi = POIS["isla_piramide"]
h = np.maximum(h, 17 - (dist(pi["x"], pi["z"]) / 34) ** 2 * 6)

# Musgovilla: valle llano
d = dist(*c("musgovilla"))
wm = smoothstep(190, 90, d)
h = h * (1 - wm) + (32 + fbm(80, 2, 15) * 1.5) * wm

print("· caminos")
PATHS = {
    "claro_aldea": [(86, 392), (70, 300), (40, 200), (14, 110), (0, 40)],
    "claro_bosque": [(86, 392), (40, 470), (-30, 560), (-100, 650), (-140, 700), (-190, 800)],
    "aldea_cienaga": [(-40, 6), (-160, 18), (-300, 50), (-400, 70), (-520, 100), (-610, 150), (-690, 230)],
    "cienaga_cabana": [(-610, 150), (-680, 110), (-740, 70)],
    "aldea_monte": [(0, -40), (14, -160), (10, -280), (10, -360), (-30, -420), (-90, -470)],
    "aldea_jardines": [(44, -30), (160, -120), (290, -230), (400, -330), (470, -410), (560, -500)],
    "aldea_cementerio": [(50, 10), (200, 50), (380, 90), (520, 130), (620, 150), (740, 140)],
    "cementerio_lago": [(640, 190), (620, 300), (560, 380), (420, 440), (360, 430)],
    "lago_muelle": [(420, 470), (560, 600), (650, 660), (700, 700)],
    "bosque_lago": [(40, 470), (160, 470), (270, 455), (360, 430)],
    "cienaga_bosque": [(-560, 200), (-470, 360), (-330, 520), (-180, 640), (-140, 700)],
    "monte_castillo": [(-30, -420), (-160, -420), (-300, -440), (-420, -430), (-470, -462)],
}


def resample(pts, step=1.0):
    out = []
    for a, b in zip(pts[:-1], pts[1:]):
        L = math.dist(a, b)
        n = max(1, int(L / step))
        for k in range(n):
            t = k / n
            out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    out.append(pts[-1])
    return np.array(out, np.float32)


def catmull(pts, sub=8):
    pts = [pts[0]] + list(pts) + [pts[-1]]
    out = []
    for i in range(1, len(pts) - 2):
        p0, p1, p2, p3 = map(np.array, (pts[i - 1], pts[i], pts[i + 1], pts[i + 2]))
        for k in range(sub):
            t = k / sub
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    out.append(np.array(pts[-2]))
    return [tuple(p) for p in out]


def sample_h(hm, x, z):
    return ndimage.map_coordinates(hm, [np.asarray(z) + HALF, np.asarray(x) + HALF], order=1, mode="nearest")


path_mask = np.zeros((N, N), bool)
path_h_img = np.zeros((N, N), np.float32)
paths_out = {}
for name, pts in PATHS.items():
    smooth = catmull(pts, 10)
    # pequeño serpenteo natural
    p = resample(smooth, 0.5)
    hh = sample_h(h, p[:, 0], p[:, 1])
    hh = ndimage.gaussian_filter1d(hh, 30, mode="nearest")
    # limitar pendiente a ~22%
    for k in range(1, len(hh)):
        hh[k] = np.clip(hh[k], hh[k - 1] - 0.11, hh[k - 1] + 0.11)
    for k in range(len(hh) - 2, -1, -1):
        hh[k] = np.clip(hh[k], hh[k + 1] - 0.11, hh[k + 1] + 0.11)
    ii = np.clip(np.round(p[:, 1] + HALF).astype(int), 0, N - 1)
    jj = np.clip(np.round(p[:, 0] + HALF).astype(int), 0, N - 1)
    path_mask[ii, jj] = True
    path_h_img[ii, jj] = hh
    paths_out[name] = [[float(a), float(b)] for a, b in resample(smooth, 6.0)]

dpath, (ni, nj) = ndimage.distance_transform_edt(~path_mask, return_indices=True)
ph = path_h_img[ni, nj]
wp = smoothstep(10.0, 3.2, dpath)
h = h * (1 - wp) + ph * wp

print("· explanadas de lugares")
for pid, p in POIS.items():
    r = p.get("aplanar", 0)
    if r <= 0:
        continue
    d = dist(p["x"], p["z"])
    target = float(sample_h(h, [p["x"]], [p["z"]])[0])
    target = max(target, p.get("altura_min", -999))
    w = smoothstep(r * 1.9, r, d)
    h = h * (1 - w) + target * w

print("· erosión térmica")
talus = 1.15
for it in range(24):
    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        nb = np.roll(np.roll(h, dy, 0), dx, 1)
        diff = h - nb
        move = np.where(diff > talus, (diff - talus) * 0.25, 0.0)
        h -= move
        h += np.roll(np.roll(move, -dy, 0), -dx, 1)
h = ndimage.gaussian_filter(h, 0.7)

print("· borde de la isla")
p_exp = 3.2
r_se = (np.abs(X + warp_x) ** p_exp + np.abs(Z + warp_z) ** p_exp) ** (1 / p_exp)
edge_R = 930 + fbm(180, 3, 21) * 55
inside = smoothstep(edge_R + 8, edge_R - 46, r_se)
cliff_noise = fbm(40, 3, 22) * 30
h = h * inside + (-260 + cliff_noise) * (1 - inside)
# repisa rocosa bajo el borde (estratos)
h += (1 - inside) * inside * 4 * 40 * (ridged(30, 2, 23) - 0.5)

h = h.astype(np.float32)
h.tofile(f"{OUT}/height.r32")
print("  alturas: min %.1f max %.1f" % (h.min(), h.max()))

# ------------------------------------------------------------------ splat
print("· splat")
gy, gx = np.gradient(h)
slope = np.sqrt(gx ** 2 + gy ** 2)
edge_noise = fbm(6, 2, 31) * 0.8
R_path = smoothstep(3.4 + edge_noise, 2.0 + edge_noise, dpath)
d_plaza = dist(10, 10)
R_path = np.maximum(R_path, smoothstep(30 + edge_noise * 6, 22, d_plaza))
# hojarasca en bosques y jardines
G_leaf = np.zeros_like(h)
for reg in ("bosque", "claro", "jardines", "cementerio"):
    dd = dist(*c(reg))
    G_leaf = np.maximum(G_leaf, smoothstep(REG[reg]["radio"] * 1.1, REG[reg]["radio"] * 0.4, dd))
G_leaf *= np.clip(noise(40, 32) * 1.6 - 0.2, 0, 1)
# barro en ciénaga y orillas
B_mud = np.clip(wc * 1.3 - 0.2, 0, 1) * np.clip(smoothstep(9.5, 5.5, h) + 0.25, 0, 1)
B_mud = np.maximum(B_mud, smoothstep(14.5, 11.5, h) * wl)
# tierra/grava: bordes de camino, aldea, laderas medias
A_dirt = np.clip(smoothstep(6.5, 3.0, dpath) - R_path, 0, 1) * 0.9
A_dirt = np.maximum(A_dirt, wm * 0.35 * noise(25, 33))
A_dirt = np.maximum(A_dirt, smoothstep(0.55, 0.9, slope) * 0.6)


def to8(a):
    return (np.clip(a, 0, 1) * 255).astype(np.uint8)


splat = np.dstack([to8(R_path), to8(G_leaf), to8(B_mud), to8(A_dirt)])[:2048, :2048]
Image.fromarray(splat, "RGBA").save(f"{OUT}/splat.png", optimize=True)

# ------------------------------------------------------------------ regiones
print("· regiones")
RS = 512
sc = N / RS
ri = (np.arange(RS) + 0.5) * sc - HALF
RX, RZ = np.meshgrid(ri, ri)
wx = ndimage.zoom(warp_x, RS / N, order=1)[:RS, :RS]
wz = ndimage.zoom(warp_z, RS / N, order=1)[:RS, :RS]
best = np.full((RS, RS), 1e9, np.float32)
rid_img = np.zeros((RS, RS), np.uint8)
for name, r in REG.items():
    cx, cz = r["centro"]
    dd = np.sqrt((RX + wx * 0.6 - cx) ** 2 + (RZ + wz * 0.6 - cz) ** 2) / r["radio"]
    m = dd < best
    best[m] = dd[m]
    rid_img[m] = r["id"]
ins_small = ndimage.zoom(inside, RS / N, order=1)[:RS, :RS]
rid_img[ins_small < 0.5] = 0
Image.fromarray(rid_img, "L").save(f"{OUT}/regions.png")

# ------------------------------------------------------------------ relieve (debug)
print("· relieve y mapa")
small = ndimage.zoom(h, 1024 / N, order=1)[:1024, :1024]
sgy, sgx = np.gradient(small)
light = np.clip(0.6 - (sgx * -0.7 + sgy * -0.7) * 0.9, 0, 1)
hn = np.clip((small + 20) / 280, 0, 1)
relief = np.dstack([light * (0.3 + hn * 0.7), light * (0.3 + hn * 0.6), light * (0.5 + hn * 0.5)])
water = (small < 6.0) & (ndimage.zoom(wc, 1024 / N, order=1)[:1024, :1024] > 0.3)
water |= (small < 12.0) & (ndimage.zoom(wl, 1024 / N, order=1)[:1024, :1024] > 0.3)
relief[water] = [0.1, 0.6, 0.6]
Image.fromarray((relief * 255).astype(np.uint8)).save(f"{OUT}/relief.png")

# ------------------------------------------------------------------ mapa de pergamino
parch = np.dstack([np.full_like(small, 0.86), np.full_like(small, 0.79), np.full_like(small, 0.64)])
pn = ndimage.zoom(noise(30, 40), 1024 / N, order=1)[:1024, :1024]
parch *= (0.9 + pn[..., None] * 0.12)
ink = np.array([0.23, 0.17, 0.12])
shade = np.clip((light - 0.55) * 1.2, -0.5, 0.5)
parch += shade[..., None] * 0.35
# líneas de nivel
cont = (np.abs(((small + 1000) % 20) - 10) < 0.6) & (small > 0)
parch[cont] = parch[cont] * 0.7 + ink * 0.3
# agua
parch[water] = parch[water] * 0.5 + np.array([0.35, 0.55, 0.6]) * 0.5
# fuera de la isla: niebla de nubes
outside = ndimage.zoom(inside, 1024 / N, order=1)[:1024, :1024] < 0.5
parch[outside] = parch[outside] * 0.35 + np.array([0.75, 0.74, 0.82]) * 0.65
img = Image.fromarray((np.clip(parch, 0, 1) * 255).astype(np.uint8))
dr = ImageDraw.Draw(img)
for name, pts in paths_out.items():
    pp = [((x + HALF) / 2, (z + HALF) / 2) for x, z in pts]
    for k in range(0, len(pp) - 1, 2):
        dr.line([pp[k], pp[k + 1]], fill=(110, 60, 40), width=2)
img = img.filter(ImageFilter.SMOOTH)
img.save(f"{OUT}/map_base.png")

json.dump(paths_out, open(f"{OUT}/paths.json", "w"))
print("Hecho.")
