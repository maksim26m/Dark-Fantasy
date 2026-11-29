"""Coloca los lugares del catálogo (poi_catalog.py) sobre el terreno generado por world8k.py.

Salida: data/pois.json  {id: {nombre, tipo, subtipo, region, x, z, y, aplanar, extra}}
        assets/world8k/mapa_pois.png (revisión visual)
Las posiciones ya existentes en data/pois.json se conservan (ids estables) salvo con --reset.
Uso: python3 tools/terrain/place_pois.py [--reset]
"""
import json, math, os, sys, random
import numpy as np
from scipy.spatial import cKDTree
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(__file__))
from poi_catalog import CATALOG, RAREZAS_SUELTAS, GENERIC

OUT = "assets/world8k"
meta = json.load(open(f"{OUT}/meta.json"))
EXTENT = meta["extension_m"]
HALF = EXTENT / 2
W = 4097 if os.path.exists(f"{OUT}/height_4097.r32") else 2049
H = np.fromfile(f"{OUT}/height_{W}.r32", dtype=np.float32).reshape(W, W)
STEP = EXTENT / (W - 1)
BIO = np.asarray(Image.open(f"{OUT}/biomas.png"))
BS = BIO.shape[0]
REG = json.load(open("data/regions.json"))
ID2REG = {v["id"]: k for k, v in REG.items()}
lakes = json.load(open(f"{OUT}/lagos.json"))
rivers = json.load(open(f"{OUT}/rios.json"))
roads = json.load(open(f"{OUT}/caminos.json"))

road_pts = np.array([[p[0], p[2]] for pts in roads.values() for p in pts], np.float32)
road_tree = cKDTree(road_pts)
riv_pts = np.array([[p[0], p[2]] for r in rivers.values() for p in r["puntos"]], np.float32)
riv_w = np.array([r["ancho"] for r in rivers.values() for p in r["puntos"]], np.float32)
riv_tree = cKDTree(riv_pts)
WATER = {"cienaga": lakes["cienaga"]["nivel"], "marisma": lakes["marisma"]["nivel"], "lago": lakes["lago_estrellas"]["nivel"]}

gy, gx = np.gradient(H, STEP)
SLOPE = np.sqrt(gx ** 2 + gy ** 2)


def h_at(x, z):
    j = (x + HALF) / STEP; i = (z + HALF) / STEP
    j0 = int(np.clip(j, 0, W - 2)); i0 = int(np.clip(i, 0, W - 2))
    fj = j - j0; fi = i - i0
    a, b, c, d = H[i0, j0], H[i0, j0 + 1], H[i0 + 1, j0], H[i0 + 1, j0 + 1]
    return float((a * (1 - fj) + b * fj) * (1 - fi) + (c * (1 - fj) + d * fj) * fi)


def slope_at(x, z):
    i = int(np.clip((z + HALF) / STEP, 0, W - 1)); j = int(np.clip((x + HALF) / STEP, 0, W - 1))
    return float(SLOPE[i, j])


def region_at(x, z):
    i = int(np.clip((z + HALF) / EXTENT * BS, 0, BS - 1)); j = int(np.clip((x + HALF) / EXTENT * BS, 0, BS - 1))
    return ID2REG.get(int(BIO[i, j]), "")


def is_water(x, z):
    r = region_at(x, z)
    h = h_at(x, z)
    if r in WATER and h < WATER[r]:
        return True
    d, k = riv_tree.query([x, z])
    return d < riv_w[k] * 0.6


def near_water(x, z, rad=35):
    for a in range(0, 360, 45):
        if is_water(x + math.cos(math.radians(a)) * rad, z + math.sin(math.radians(a)) * rad):
            return True
    return False


def road_dist(x, z):
    return float(road_tree.query([x, z])[0])


# candidatos por región (rejilla de 24 m)
rng = random.Random(1234)
cand = {k: [] for k in REG}
for i in range(0, BS, 6):
    for j in range(0, BS, 6):
        rid = int(BIO[i, j])
        if rid == 0:
            continue
        x = (j + 0.5) / BS * EXTENT - HALF + rng.uniform(-9, 9)
        z = (i + 0.5) / BS * EXTENT - HALF + rng.uniform(-9, 9)
        cand[ID2REG[rid]].append((x, z))

prev = {}
if os.path.exists("data/pois.json") and "--reset" not in sys.argv:
    try:
        prev = json.load(open("data/pois.json"))
    except Exception:
        prev = {}
placed = {}


def too_close(x, z, minimum):
    for p in placed.values():
        if (p["x"] - x) ** 2 + (p["z"] - z) ** 2 < minimum ** 2:
            return True
    return False


def choose(region, opts, minimum=110.0, tipo=""):
    pool = cand.get(region, [])
    if not pool:
        return None
    best, best_s = None, -1e9
    for _ in range(500):
        x, z = rng.choice(pool)
        if "cerca" in opts and opts["cerca"] in placed:
            c = placed[opts["cerca"]]
            ang = rng.uniform(0, math.tau); r = rng.uniform(35, 130)
            x, z = c["x"] + math.cos(ang) * r, c["z"] + math.sin(ang) * r
        h = h_at(x, z)
        if h < -20:
            continue
        s = rng.random() * 0.4
        sl = slope_at(x, z)
        water = is_water(x, z)
        if opts.get("agua"):
            s += 1.0 if (water or near_water(x, z)) else -2.0
        elif water:
            continue
        if not opts.get("alto"):
            s -= max(0.0, sl - 0.3) * 4.0
        else:
            s += h / 200.0
        rd = road_dist(x, z)
        if opts.get("camino"):
            s += 1.5 if 8 < rd < 30 else -min(3.0, rd / 60.0)
        elif rd < 10:
            s -= 1.0
        if opts.get("lejos_camino"):
            s += min(1.5, rd / 150.0) - 0.6
        if too_close(x, z, minimum):
            s -= 3.0
        if s > best_s:
            best_s, best = s, (x, z)
    return best


def add(pid, nombre, tipo, region, opts, subtipo=""):
    if pid in prev and "--reset" not in sys.argv:
        p = prev[pid]
        x, z = p["x"], p["z"]
    elif "pos" in opts:
        x, z = opts["pos"]
    else:
        minimum = 60.0 if tipo in ("npc",) else (45.0 if "cerca" in opts else 120.0)
        c = choose(region, opts, minimum, tipo)
        if c is None:
            print("  ! sin sitio para", pid)
            return
        x, z = c
    placed[pid] = {"nombre": nombre, "tipo": tipo, "subtipo": subtipo, "region": region,
                   "x": round(x, 1), "z": round(z, 1), "y": round(h_at(x, z), 2),
                   "aplanar": opts.get("aplanar", 0), "extra": opts.get("extra", "")}


# 1) lugares con nombre: primero los de posición fija y los que sirven de ancla
for region, items in CATALOG.items():
    for e in items:
        if "pos" in e[3]:
            add(e[0], e[1], e[2], region, e[3])
for region, items in CATALOG.items():
    for e in items:
        if "pos" not in e[3] and "cerca" not in e[3]:
            add(e[0], e[1], e[2], region, e[3])
for region, items in CATALOG.items():
    for e in items:
        if "cerca" in e[3]:
            add(e[0], e[1], e[2], region, e[3])

# 2) rarezas sueltas por todo el mundo
regions_list = [k for k in REG if k not in ("musgovilla",)]
for rid, nombre in RAREZAS_SUELTAS:
    add(rid, nombre, "rareza", rng.choice(regions_list), {"lejos_camino": True})

# 3) piezas genéricas repartidas según área
area = {k: len(v) for k, v in cand.items()}
tot = sum(area.values())
TESOROS = ["cofre_musgo", "tocon_hueco", "tumba_olvidada", "nido_cuervo", "botella_agua", "raiz_hueca"]
GUARIDAS = {
    "duendes": "campamento_duendes", "esqueletos": "baile_esqueletos", "polilla": "nido_polilla", "sombras": "madriguera_sombras",
    "hongos": "corro_hongos", "fatuos": "charca_fatuos", "cuervos": "nido_cuervos", "soldaditos": "fortin_soldaditos",
    "monos": "templo_monos", "gusanos": "nido_gusanos", "medusas": "banco_medusas", "procesion": "sendero_procesion",
    "procesion_amiga": "sendero_procesion", "buhonero": "parada_buhonero",
}
NOMBRES_GEN = {
    "cofre_musgo": "Cofre de Musgo", "tocon_hueco": "Tocón Hueco", "tumba_olvidada": "Tumba Olvidada", "nido_cuervo": "Nido de Cuervo",
    "botella_agua": "Botella con Mensaje", "raiz_hueca": "Raíz Hueca", "campamento_duendes": "Campamento de Duendes",
    "baile_esqueletos": "Baile de Esqueletos", "nido_polilla": "Nido de Polillas", "madriguera_sombras": "Madriguera de Sombras",
    "corro_hongos": "Corro de Hongos Errantes", "charca_fatuos": "Charca de los Fatuos", "nido_cuervos": "Nido de Cuervos Ladrones",
    "fortin_soldaditos": "Fortín de Soldaditos", "templo_monos": "Templo de los Monos de Ceniza", "nido_gusanos": "Nido de Gusanos de Azúcar",
    "banco_medusas": "Banco de Medusas del Aire", "sendero_procesion": "Sendero de la Procesión", "parada_buhonero": "Parada del Buhonero",
    "lagrima_luna": "Lágrima de Luna", "pluma_buho": "Pluma de Búho", "nota_nana": "Nota de la Nana Perdida", "pagina": "Página del Libro",
    "mirador": "Mirador", "vela_extra": "Vela del Camino",
}


def spread(kind, n, tipo, opts_fn):
    weights_r = [(k, area[k]) for k in REG if area.get(k, 0) > 0]
    for i in range(n):
        r = rng.choices([k for k, _ in weights_r], [a for _, a in weights_r])[0]
        sub, opts = opts_fn(r, i)
        pid = f"{kind}_{i + 1:02d}"
        add(pid, NOMBRES_GEN.get(sub, sub), tipo, r, opts, sub)


spread("tesoro", GENERIC["tesoro"], "tesoro", lambda r, i: (TESOROS[i % len(TESOROS)], {"agua": TESOROS[i % len(TESOROS)] == "botella_agua"} if TESOROS[i % len(TESOROS)] == "botella_agua" and r in WATER else {}))


def guarida(r, i):
    enc = REG[r].get("encuentros", [])
    kind = enc[i % len(enc)] if enc else "duendes"
    return GUARIDAS.get(kind, "campamento_duendes"), {"lejos_camino": True}


spread("guarida", GENERIC["guarida"], "guarida", guarida)
spread("mirador", GENERIC["mirador"], "mirador", lambda r, i: ("mirador", {"alto": True}))
spread("lagrima_luna", GENERIC["lagrima_luna"], "coleccionable", lambda r, i: ("lagrima_luna", {"lejos_camino": i % 2 == 0}))
spread("pluma_buho", GENERIC["pluma_buho"], "coleccionable", lambda r, i: ("pluma_buho", {"alto": i % 3 == 0}))
for i in range(GENERIC["nota_nana"]):
    r = rng.choice(["juguetes", "jardines", "dunas", "biblioteca", "grutas", "arboleda", "observatorio"])
    add(f"nota_nana_{i + 3}", "Nota de la Nana Perdida", "coleccionable", r, {"lejos_camino": True, "extra": f"nota_nana_{i + 3}"}, "nota_nana")
spread("pagina", GENERIC["pagina"], "coleccionable", lambda r, i: ("pagina", {"extra": f"pagina_{i + 1:02d}"}))

# 4) cobertura de velas: ningún punto de la isla a más de ~850 m de una vela
velas = [(p["x"], p["z"]) for p in placed.values() if p["tipo"] == "vela"]
extra = 0
for _ in range(60):
    tree = cKDTree(np.array(velas))
    worst, worst_d = None, 0
    for r, pool in cand.items():
        for (x, z) in pool[::7]:
            d = tree.query([x, z])[0]
            if d > worst_d:
                worst_d, worst = d, (x, z, r)
    if worst_d < 850:
        break
    x, z, r = worst
    extra += 1
    pid = f"vela_camino_{extra:02d}"
    if pid in prev:
        add(pid, "Vela del Camino", "vela", r, {})
    else:
        c = choose(r, {"camino": True}, 80) or (x, z)
        if math.dist(c, (x, z)) > 500:
            c = (x, z)
        placed[pid] = {"nombre": "Vela del Camino", "tipo": "vela", "subtipo": "", "region": r, "x": round(c[0], 1),
                       "z": round(c[1], 1), "y": round(h_at(*c), 2), "aplanar": 6, "extra": ""}
    velas.append((placed[pid]["x"], placed[pid]["z"]))

# velas: aplanar siempre un poco
for p in placed.values():
    if p["tipo"] == "vela" and not p["aplanar"]:
        p["aplanar"] = 6

json.dump(placed, open("data/pois.json", "w"), indent=1, ensure_ascii=False)
counts = {}
for p in placed.values():
    counts[p["tipo"]] = counts.get(p["tipo"], 0) + 1
print("Lugares:", len(placed), counts, "velas extra:", extra)

# mapa de revisión
img = Image.open(f"{OUT}/relieve.png").convert("RGB")
S = img.size[0]
dr = ImageDraw.Draw(img)
COL = {"vela": (255, 200, 80), "hito": (255, 255, 255), "asentamiento": (255, 150, 60), "npc": (120, 255, 160), "mazmorra": (200, 80, 255),
       "enigma": (80, 220, 255), "tesoro": (255, 230, 0), "coleccionable": (255, 120, 200), "mirador": (180, 180, 255),
       "guarida": (255, 60, 60), "rareza": (0, 255, 200), "brasa": (255, 90, 0)}
for p in placed.values():
    px, pz = (p["x"] + HALF) / EXTENT * S, (p["z"] + HALF) / EXTENT * S
    r = 4 if p["tipo"] in ("brasa", "hito", "asentamiento") else 2
    dr.ellipse([px - r, pz - r, px + r, pz + r], fill=COL.get(p["tipo"], (255, 255, 255)))
img.save(f"{OUT}/mapa_pois.png")
