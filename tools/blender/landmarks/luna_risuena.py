"""luna_risuena.py - La Luna Risuena: luna creciente con cara de calavera sonriente.

Genera assets/models/landmarks/luna_risuena.glb
Ejecutar: blender -b --python tools/blender/landmarks/luna_risuena.py

Diseno: creciente con los cuernos hacia arriba (la propia forma ya es una
sonrisa). La cara ocupa la parte gruesa central: frente en el borde interior,
barbilla en el borde exterior, y la sonrisa sigue la curva exterior.
Mira hacia -Y. ~10 m de ancho; el juego la escala.

Objetos:
  luna   cuerpo (stone lavanda + stone.001 oscuro en cuencas + stone.002 craters)
  teeth  dientes (glow_blue suave)
  eye_L / eye_R   globos oculares (pivote = centro del ojo; mirar = rotar)
  lid_L / lid_R   parpados superiores (pivote = centro del ojo; cerrar = +X)
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib_lm import *  # noqa

reset(7)

# ------------------------------------------------------------------ materiales
defmat('stone', '#c9c3ec', rough=0.9)          # superficie lunar lavanda palida
defmat('stone.001', '#3e3470', rough=0.95)     # interior de cuencas/nariz/boca
defmat('eye', '#f4ecf2', rough=0.2)            # esclerotica
defmat('eye.001', '#170f2e', rough=0.15)       # pupila
defmat('glow_warm', '#ffb43a', emit='#ffae33', strength=4.0)   # iris ambar
defmat('glow_blue', '#d6dcff', emit='#8fb0ff', strength=0.9)   # dientes tenues

# ------------------------------------------------------------------ silueta
R = 5.0          # circulo exterior (centro en z=R => base en z=0)
RI = 3.9         # circulo interior
D = 3.6          # desplazamiento vertical del circulo interior
CO = V((0, 0, R))


def s_exit(beta):
    return D * math.sin(beta) + math.sqrt(max(0.0, RI * RI - D * D * math.cos(beta) ** 2))


# tip: angulo del cuerno derecho medido en XZ desde el centro exterior
zt = ((R * R - RI * RI) / D + D) / 2      # altura del cuerno sobre CO
xt = math.sqrt(R * R - zt * zt)
tip = math.atan2(zt, xt)
b0, b1 = PI - tip, 2 * PI + tip
mb = MB()
rings = []
NS, NR = 110, 28
for i in range(NS + 1):
    t = i / NS
    beta = b0 + (b1 - b0) * t
    u = V((math.cos(beta), 0, math.sin(beta)))
    se = min(s_exit(beta), R)
    w = max(R - se, 0.0)
    mid = CO + u * ((R + se) / 2)
    if i in (0, NS):
        rings.append([CO + u * R])
        continue
    rx = w / 2
    ry = max(rx * 0.8, 0.02)
    ring = []
    for j in range(NR):
        th = TAU * j / NR
        ring.append(mid + u * (math.cos(th) * rx) + V((0, 1, 0)) * (math.sin(th) * ry))
    rings.append(ring)
mb.loft(rings, 'stone')
body = mb.build('luna')
remesh(body, 0.055)
smooth(body, 0.6, 6)

# ------------------------------------------------------------------ rasgos
EYE_X, EYE_Z = 1.72, 3.05


def bump(x, z, cx, cz, rx, rz):
    d2 = ((x - cx) / rx) ** 2 + ((z - cz) / rz) ** 2
    return max(0.0, 1.0 - d2) ** 2


def mouth_z(x):
    return 1.05 + 0.10 * x * x


def socket(x, z):
    out = 0.0
    for sx in (-1, 1):
        dx, dz = x - sx * EYE_X, z - EYE_Z
        # cuenca algo almendrada, inclinada hacia fuera
        rr = math.sqrt((dx / 1.08) ** 2 + (dz / 0.98) ** 2)
        out = max(out, 1.0 - smoothstep(0.55, 1.0, rr))
    return out


def nose(x, z):
    out = 0.0
    for sx in (-1, 1):
        # dos lagrimas que forman un corazon invertido
        dx, dz = x - sx * 0.19, z - 2.05
        dxx = dx + sx * dz * 0.35
        rr = math.sqrt((dxx / 0.21) ** 2 + (dz / 0.40) ** 2)
        out = max(out, 1.0 - smoothstep(0.5, 1.0, rr))
    return out


def mouth(x, z):
    ax = abs(x)
    if ax > 3.25:
        return 0.0
    h = 0.42 * (1.0 - smoothstep(1.8, 3.25, ax)) + 0.07
    v = (z - mouth_z(x)) / h
    return (1.0 - smoothstep(0.55, 1.0, abs(v))) * (1.0 - smoothstep(2.9, 3.25, ax))


def face_w(n):
    return smoothstep(0.15, 0.6, -n.y)


# craters: centros sobre la superficie, evitando el centro de la cara
craters = []
rnd = random.Random(3)
cands = [(body.matrix_world @ v.co, v.normal.copy()) for v in body.data.vertices]
rnd.shuffle(cands)
for co, nr in cands:
    if len(craters) >= 34:
        break
    in_face = abs(co.x) < 3.3 and co.z < 4.3 and nr.y < -0.2
    big = rnd.random()
    rc = 0.25 + big ** 2 * 1.1
    if in_face:
        if rc > 0.45 or rnd.random() < 0.6:
            continue
        # nada de crateres en ojos/nariz/boca
        if socket(co.x, co.z) > 0 or nose(co.x, co.z) > 0 or mouth(co.x, co.z) > 0 or \
                bump(co.x, co.z, 0, 2.3, 3.6, 2.6) > 0.4:
            continue
    if any((co - c).length < (rc + r2) * 0.9 for c, r2, _ in craters):
        continue
    craters.append((co, rc, 0.08 + 0.12 * rc))


def crater_f(p):
    d = 0.0
    for c, rc, dc in craters:
        dist = (p - c).length / rc
        if dist < 1.6:
            if dist < 1.0:
                d -= dc * (1 - dist * dist)
            d += 0.35 * dc * math.exp(-((dist - 1.0) / 0.22) ** 2)
    return d


def features(co, n):
    fw = face_w(n)
    x, z = co.x, co.z
    d = 0.0
    if fw > 0:
        d -= 0.85 * socket(x, z) * fw
        for sx in (-1, 1):
            d += 0.24 * bump(x, z, sx * 1.65, 4.10, 1.35, 0.40) * fw      # arco de la ceja
            d += 0.30 * bump(x, z, sx * 2.75, 2.35, 0.95, 0.85) * fw      # pomulos (sonrisa)
            d -= 0.12 * bump(x, z, sx * 3.28, mouth_z(3.28) + 0.05, 0.38, 0.5) * fw  # hoyuelos
            d += 0.10 * bump(x, z, sx * 1.6, 0.55, 1.2, 0.45) * fw        # barbilla ancha
        d -= 0.45 * nose(x, z) * fw
        d -= 0.45 * mouth(x, z) * fw
        d += 0.08 * bump(x, z, 0, 2.6, 0.3, 0.5) * fw                    # puente nasal
    d += crater_f(co)
    d += 0.035 * fbm(co, 1.3, 4) + 0.012 * fbm(co, 6.0, 2)
    return d


displace(body, features)
smooth(body, 0.3, 1)
decimate(body, 17000)


def zone(c, n, cur):
    fw = face_w(n)
    return 'stone'


assign(body, zone)
set_smooth(body)

# forros oscuros dentro de nariz y boca (siluetas limpias, sin depender de la malla diezmada)
lmb = MB()
for sx in (-1, 1):
    cx, cz = sx * 0.19, 2.05
    hit, nr = raycast(body, (cx, -20, cz), (0, 1, 0))
    lmb.sphere((cx, hit.y - 0.02, cz), (0.16, 0.05, 0.31), 'stone.001', n=12, rings=8,
               rot=(0, sx * 19, 0))
pts, rad = [], []
for k in range(41):
    x = -3.05 + 6.1 * k / 40
    zc = mouth_z(x)
    hit, nr = raycast(body, (x, -20, zc), (0, 1, 0))
    h = 0.42 * (1.0 - smoothstep(1.8, 3.25, abs(x))) + 0.07
    pts.append(V((x, hit.y + 0.06, zc)))
    rad.append((max(h * 0.95, 0.04), 0.07))
lmb.tube(pts, rad, 10, 'stone.001', up=(0, 0, 1))
liner = lmb.build('liner')
body = join([body, liner], 'luna')

# ------------------------------------------------------------------ ojos
EYE_R = 0.74
eyes, lids = {}, {}
for side, sx in (('L', 1), ('R', -1)):
    hit, nr = raycast(body, (sx * EYE_X, -20, EYE_Z), (0, 1, 0))
    # superficie original aprox: frente de la cuenca + profundidad
    surf_y = hit.y - 0.85
    front_y = surf_y + 0.22
    c = V((sx * EYE_X, front_y + EYE_R, EYE_Z))

    def eye_m(i, j, rings=12):
        # anillo i desde el polo (-Z local tras rotar) -> usamos angulo al frente
        return 'eye'

    emb = MB()
    # esfera con el polo apuntando a -Y para que las zonas sean anillos
    emb.push(emb.at(c, (-90, 0, 0)))
    prof = [(math.sin(PI * i / 16), -math.cos(PI * i / 16)) for i in range(17)]
    prof[0], prof[-1] = (0.0, -1.0), (0.0, 1.0)
    prof = [(r * EYE_R, z * EYE_R) for r, z in prof]

    def mf(i, j):
        # i=0 es el polo en -Z local -> tras rotar 90 en X apunta a -Y (frente)
        if i < 2:
            return 'eye.001'
        if i < 6:
            return 'glow_warm'
        return 'eye'
    emb.lathe(prof, 24, 'eye', mfunc=mf)
    emb.pop()
    eo = emb.build('eye_' + side)
    set_origin(eo, c)
    set_parent(eo, body)
    eyes[side] = eo

    lmb = MB()
    shell_patch(lmb, c, EYE_R + 0.04, lambda ph, ps: EYE_R + 0.06 + 0.07 * math.sin(ph) ** 0.6,
                math.radians(6), math.radians(174), math.radians(38), math.radians(185), 16, 10, 'stone')
    lo = lmb.build('lid_' + side)
    set_origin(lo, c)
    set_parent(lo, body)
    lids[side] = lo

# ------------------------------------------------------------------ dientes
tmb = MB()
NT = 13
for row, (z0, z1, h) in enumerate(((0.03, 0.50, 1.0), (-0.42, -0.03, 0.9))):
    for k in range(NT):
        x = -2.85 + 5.7 * (k + 0.5) / NT
        if abs(x) > 2.9 - 0.2 * row:
            continue
        sc = 1.0 - 0.45 * smoothstep(1.4, 2.9, abs(x))
        zc = mouth_z(x) + (z0 + z1) / 2 * sc
        hit, nr = raycast(body, (x, -20, zc), (0, 1, 0))
        if hit is None:
            continue
        # tangente de la curva de la boca
        tx = V((1, 0, 0.20 * x)).normalized()
        nrm = V((-0.25 * x * 0.15, -1, 0.0)).normalized()
        base = V((x, 0, zc))
        # la cara frontal del diente queda ~0.12 por detras de la superficie original
        base.y = hit.y
        hgt = (z1 - z0) * sc * h * (0.9 + 0.2 * rnd.random())
        w = 5.7 / NT * 0.80 * sc
        M = frame(base, tx, nrm)
        tmb.push(M)
        tmb.bevel_box((0, 0, 0.12), (w, hgt, 0.34), 'glow_blue', bev=0.07)
        tmb.pop()
teeth = tmb.build('teeth', sharp=50)
set_parent(teeth, body)

export('luna_risuena', test_pose={'lid_L': {'rot': (85, 0, 0)}, 'lid_R': {'rot': (85, 0, 0)},
                                  'eye_L': {'rot': (0, 0, 25)}, 'eye_R': {'rot': (0, 0, 25)}}, notes=[
    'Origen en la base (punto mas bajo). Centro del disco ~ (0, 0, 5) en Blender.',
    'eye_L/eye_R: pivote en el centro del ojo; girar para mirar (frente -Y Blender = +Z Godot).',
    'lid_L/lid_R: pivote en el centro del ojo; ABIERTO en reposo. Cerrar = rotar +85 grados en X (entornado: +70).',
])
