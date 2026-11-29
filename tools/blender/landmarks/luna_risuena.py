"""luna_risuena.py - La Luna Risuena: creciente con cara de calavera risuena DE PERFIL.

Genera assets/models/landmarks/luna_risuena.glb
Ejecutar: blender -b --python tools/blender/landmarks/luna_risuena.py
          (LM_NOBAKE=1 salta el horneado de texturas para iterar la forma)

Diseno ("hombre en la luna" clasico): creciente derecho, con el lomo convexo a la
izquierda (-X) y los cuernos hacia la derecha. La cara ocupa el borde interior
concavo, de perfil y algo girada hacia el espectador (-Y): frente abultada, nariz
ganchuda, pomulos, barbilla puntiaguda que se curva hacia la nariz y una sonrisa de
oreja a oreja con dientes que brillan tenue. Cuencas hundidas y oscuras con iris
ambar. ~10 m de alto, centrada en X; el juego la escala. Mira hacia -Y.

Textura horneada (Cycles): piedra lavanda con crateres, polvo, purpurina fina y
cuencas/boca oscurecidas (mascara por vertice + oclusion).

Objetos:
  luna          cuerpo (stone, textura horneada)
  teeth         dientes (glow_blue suave)
  eye_R         ojo cercano (lado -Y); eye_L ojo lejano (junto al perfil)
  lid_R, lid_L  parpados superiores. Pivote = centro del ojo. Ojos y parpados llevan
                un giro en Z (yaw) para encarar su cuenca; parpadear = rotar en el eje
                X LOCAL (+85 grados cierra). Los ojos miran por su -Y local.
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib_lm import *  # noqa

reset(7)

# ------------------------------------------------------------------ materiales
proc_rock('stone', '#cbc5ee', dark='#a49dd4', light='#ebe7fc', scale=1.3, cracks=0.15,
          dirt='#3d3378', dirt_amt=0.85, specks=0.06, speck_col='#ffffff', craters=1.0,
          bump=0.45, mask=('lm_mask', '#251c4d', 1.0), grain=0.22, blotch='#b3abe0', ao_dist=0.9)
defmat('stone.002', '#aaa3d8', rough=0.85)      # parpados (lisos, sin hornear)
defmat('eye', '#f7efe2', rough=0.2)             # esclerotica crema
defmat('eye.001', '#120a24', rough=0.1)         # pupila
defmat('glow_warm', '#ffb43a', emit='#ffaa30', strength=4.5)   # iris ambar
defmat('glow_blue', '#e2e8ff', emit='#a5bdff', strength=1.0)   # dientes tenues

# ------------------------------------------------------------------ creciente
R, RI, D = 5.0, 3.9, 3.1           # circulo exterior, interior y desplazamiento del interior (+X)
xt = (R * R - RI * RI + D * D) / (2 * D)
zt = math.sqrt(R * R - xt * xt)
XOFF = -(xt - R) / 2               # centra la silueta en X (de -R a xt)
CO = V((XOFF, 0, R))
tip = math.atan2(zt, xt)


def s_exit(beta):
    return D * math.cos(beta) + math.sqrt(max(0.0, RI * RI - (D * math.sin(beta)) ** 2))


mb = MB()
rings = []
NS, NR = 120, 28
b0, b1 = tip, TAU - tip
for i in range(NS + 1):
    beta = b0 + (b1 - b0) * i / NS
    u = V((math.cos(beta), 0, math.sin(beta)))
    se = min(s_exit(beta), R)
    w = max(R - se, 0.0)
    if i in (0, NS):
        rings.append([CO + u * R])
        continue
    mid = CO + u * ((R + se) / 2)
    rx, ry = w / 2, max(w / 2 * 0.95, 0.02)
    rings.append([mid + u * (math.cos(TAU * j / NR) * rx) + V((0, math.sin(TAU * j / NR) * ry, 0))
                  for j in range(NR)])
mb.loft(list(reversed(rings)), 'stone')

# ------------------------------------------------------------------ cabeza (marco de la cara)
# Perfil puro: la cara mira a +X (hacia el hueco del creciente); su lado derecho (RR)
# da al espectador (-Y). Rasgos en coordenadas (f adelante, r derecha, u arriba).
HC = V((XOFF - 1.5, 0.0, 5.0))
F = V((1, 0, 0))
RR = F.cross(V((0, 0, 1)))                   # = -Y


def hpt(f, r, u):
    return HC + F * f + RR * r + V((0, 0, u))


HM = frame(HC, F, (0, 0, 1))
mb.push(HM)
mb.sphere((1.0, 0, 2.2), (1.2, 1.6, 1.4), 'stone', n=18, rings=10)      # frente abombada
mb.sphere((1.55, 0, -0.95), (0.6, 1.15, 0.38), 'stone', n=14, rings=8)   # labio superior
mb.sphere((1.1, 0, -1.75), (0.95, 1.4, 0.65), 'stone', n=14, rings=8)    # mandibula
mb.pop()
# arco de las cejas
mb.tube([hpt(1.35 - 0.5 * t * t, 1.35 * t, 1.38 - 0.12 * t * t) for t in [k / 6 - 1 for k in range(13)]],
        0.5, 10, 'stone')
# nariz ganchuda
nose_fu = [(0.9, 0.95), (1.7, 0.5), (2.5, 0.0), (3.15, -0.45), (3.42, -0.85), (3.32, -1.17), (2.92, -1.3)]
mb.tube([hpt(f, 0, u) for f, u in nose_fu], [(0.78, 0.6), (0.74, 0.58), (0.66, 0.54), (0.55, 0.48),
                                             (0.43, 0.38), (0.28, 0.26), (0.14, 0.13)], 14, 'stone', up=(0, 1, 0))
mb.push(frame(hpt(1.95, 0, -0.4), V((0.8, 0, -0.6)).normalized(), (0, 1, 0)))
mb.sphere((0, 0, 0), (1.15, 0.65, 0.5), 'stone', n=14, rings=8)          # cuerpo carnoso de la nariz
mb.pop()
for sr in (-1, 1):
    mb.sphere(hpt(2.35, sr * 0.38, -0.8), 0.42, 'stone', n=10, rings=6)             # aletas
    mb.sphere(hpt(0.3, sr * 1.45, 0.3), 0.85, 'stone', n=12, rings=8)               # pomulos
    mb.sphere(hpt(0.0, sr * 1.55, -0.65), 0.9, 'stone', n=12, rings=8)              # carrillos risuenos
# barbilla puntiaguda que se curva hacia arriba
mb.tube([hpt(1.5, 0, -2.0), hpt(2.3, 0, -2.25), hpt(2.9, 0, -2.15), hpt(3.25, 0, -1.75)],
        [0.85, 0.68, 0.48, 0.25], 12, 'stone')

body = mb.build('luna')
remesh(body, 0.05)
smooth(body, 0.6, 8)

# ------------------------------------------------------------------ rasgos tallados
EYE_RAD = 0.76
eyes = []
for side, sr in (('R', 1), ('L', -1)):
    O = (F * 0.3 + RR * sr).normalized()
    base = hpt(-0.25, 0.0, 0.75)
    hit, nr = raycast(body, base + O * 8, -O)
    eyes.append((side, sr, O, hit))
NOSTRILS = [hpt(2.6, s * 0.28, -1.12) for s in (-1, 1)]
A_MAX = math.radians(138)


def mouth_u(a):
    return -1.3 + 1.55 * (a / A_MAX) ** 2


def mouth_h(a):
    return 0.44 * (1.0 - smoothstep(0.72, 1.0, abs(a) / A_MAX)) + 0.08


def head_polar(p):
    q = p - HC
    return math.atan2(q.dot(RR), q.dot(F)), q.z


def mouth_f(p):
    a, dz = head_polar(p)
    if abs(a) > A_MAX:
        return 0.0
    v = (dz - mouth_u(a)) / mouth_h(a)
    return (1.0 - smoothstep(0.5, 1.0, abs(v))) * (1.0 - smoothstep(0.9, 1.0, abs(a) / A_MAX)) * \
        smoothstep(0.12, 0.3, abs(a) / A_MAX)


def socket_f(p):
    out = 0.0
    for side, sr, O, S in eyes:
        d = (p - S).length / 1.35
        out = max(out, 1.0 - smoothstep(0.5, 1.0, d))
    return out


def nostril_f(p):
    return max(1.0 - smoothstep(0.35, 1.0, (p - n).length / 0.3) for n in NOSTRILS)


# crateres en el lomo y los cuernos (lejos de la cara)
craters = []
rnd = random.Random(3)
cands = [(body.matrix_world @ v.co, v.normal.copy()) for v in body.data.vertices]
rnd.shuffle(cands)
for co, nr in cands:
    if len(craters) >= 30:
        break
    if (co - HC).length < 3.6 and co.x > HC.x - 2.0:
        continue
    rc = 0.22 + rnd.random() ** 2 * 0.95
    if any((co - c).length < (rc + r2) * 0.9 for c, r2, _ in craters):
        continue
    craters.append((co, rc, 0.07 + 0.11 * rc))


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
    d = -1.15 * socket_f(co)
    d -= 0.5 * mouth_f(co)
    d -= 0.3 * nostril_f(co)
    d += crater_f(co)
    d += 0.03 * fbm(co, 1.2, 4) + 0.01 * fbm(co, 6.0, 2)
    return d


displace(body, features)
smooth(body, 0.25, 1)
decimate(body, 26000)
set_smooth(body)
vmask(body, lambda c, n: max(1.0 * smoothstep(0.15, 0.75, socket_f(c)),
                             smoothstep(0.2, 0.7, mouth_f(c)), 0.9 * smoothstep(0.1, 0.6, nostril_f(c))))

# ------------------------------------------------------------------ ojos y parpados
info = []
for side, sr, O, S in eyes:
    c = S - O * (0.36 + EYE_RAD)           # el frente del ojo queda 0.36 m hundido
    yaw = math.atan2(O.x, -O.y)
    emb = MB()
    emb.push(emb.at((0, 0, 0), (-90, 0, 0)))
    prof = [(math.sin(PI * i / 16) * EYE_RAD, -math.cos(PI * i / 16) * EYE_RAD) for i in range(17)]
    prof[0], prof[-1] = (0.0, -EYE_RAD), (0.0, EYE_RAD)
    emb.lathe(prof, 24, 'eye', mfunc=lambda i, j: 'eye.001' if i < 2 else ('glow_warm' if i < 4 else 'eye'))
    emb.pop()
    eo = emb.build('eye_' + side)
    eo.location = c
    eo.rotation_euler = (0, 0, yaw)
    set_parent(eo, body)
    lmb = MB()
    shell_patch(lmb, (0, 0, 0), EYE_RAD + 0.04, lambda ph, ps: EYE_RAD + 0.07 + 0.08 * math.sin(ph) ** 0.6,
                math.radians(6), math.radians(174), math.radians(36), math.radians(185), 16, 10, 'stone.002')
    lo = lmb.build('lid_' + side)
    lo.location = c
    lo.rotation_euler = (0, 0, yaw)
    set_parent(lo, body)
    info.append('%s: centro=(%.2f, %.2f, %.2f) yaw=%.1f grados' % (side, c.x, c.y, c.z, math.degrees(yaw)))

# ------------------------------------------------------------------ dientes
tmb = MB()
NT = 34
for row, (z0, z1) in enumerate(((0.04, 0.46), (-0.40, -0.04))):
    hits = []
    for k in range(NT + 1):
        a = -A_MAX * 0.86 + 2 * A_MAX * 0.86 * k / NT
        sc = 1.0 - 0.45 * smoothstep(0.5, 0.86, abs(a) / A_MAX)
        dirh = F * math.cos(a) + RR * math.sin(a)
        zc = HC.z + mouth_u(a) + (z0 + z1) / 2 * sc
        hit, nr = raycast(body, HC + dirh * 8 + V((0, 0, zc - HC.z)), -dirh)
        hits.append((a, sc, dirh, hit))
    for k in range(NT):
        a, sc, dirh, h0 = hits[k]
        a1, _, dirh1, h1 = hits[k + 1]
        am = (a + a1) / 2
        if abs(am) < math.radians(36) or h0 is None or h1 is None:
            continue
        c = (h0 + h1) / 2
        tang = (h1 - h0)
        w = tang.length * 0.82
        outn = (dirh + dirh1).normalized()
        M = frame(c, tang, outn)
        hgt = (z1 - z0) * sc
        tmb.push(M)
        tmb.bevel_box((0, 0, 0.08), (w, hgt, 0.3), 'glow_blue', bev=0.07)
        tmb.pop()
teeth = tmb.build('teeth', sharp=50)
set_parent(teeth, body)

bake_object(body, 2048, samples=6)

export('luna_risuena', test_pose={'lid_L': {'rot': (85, 0, 0)}, 'lid_R': {'rot': (85, 0, 0)}}, notes=[
    'Origen en la base (punto mas bajo), silueta centrada en X. Centro del disco ~ (0, 0, 5).',
    'eye_L/eye_R: pivote en el centro del ojo; miran por su -Y local; girar para seguir al jugador.',
    'lid_L/lid_R: pivote = centro del ojo, con el mismo yaw que el ojo; ABIERTO en reposo.',
    'Cerrar parpado = rotar +85 grados en el eje X local (entornado: +60).',
] + info)
