"""torre_seta_ormund.py - La torre-seta del mago Ormund (hub de Musgovilla).

Genera assets/models/landmarks/torre_seta_ormund.glb
Ejecutar: blender -b --python tools/blender/landmarks/torre_seta_ormund.py
          (LM_NOBAKE=1 salta el horneado de texturas)

Una seta gigante (~25 m) cuyo pie es una torre de piedra redondeada, algo panzuda y
torcida, con ventanitas calidas, escalera de caracol exterior con barandilla de
madera, balcon bajo el sombrero, puerta en arco (frente -Y) y un sombrero
rojo-violeta con motas que brillan (glow_pink), laminas debajo, buhardillas y una
chimenea torcida. Delante (-Y), una plataforma circular de piedra con menhires, el
circulo ritual de runas (objeto aparte `runes`, glow_blue) y un caldero central
(punto del fuego azul: ver informe).

Objetos:
  torre       todo lo estatico (textura horneada)
  runes       circulo ritual plano (glow_blue)
  *-colonly   pie de la torre, escalera (rampa helicoidal), balcon, sombrero, plataforma, caldero
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib_lm import *  # noqa

reset(23)

# ------------------------------------------------------------------ materiales
proc_rock('stone', '#7d7899', dark='#5a5678', light='#a29dbd', scale=1.6, cracks=0.4, strata=0.0,
          tiles=1.0, tile_size=(1.1, 0.55), moss='#2F6B5A', moss_amt=0.45, dirt='#1d1830', dirt_amt=0.7)
proc_rock('stone.001', '#625f86', dark='#4a4769', light='#837fa6', scale=1.2, cracks=0.8,
          moss='#2F6B5A', moss_amt=0.25, dirt='#171329', dirt_amt=0.7)                # plataforma
proc_simple('mushroom_cap', '#a3205e', var='#c93a7e', scale=2.5, rough=0.45, grain=0.25, dirt_amt=0.3,
            stripes=0.25)
proc_simple('mushroom_stem', '#e6d2c2', var='#f2e4d6', scale=0.6, rough=0.8, stripes=0.5, dirt_amt=0.6)
proc_simple('wood', '#5a3a28', var='#7a5236', scale=0.5, wood=0.9, rough=0.8)
proc_simple('metal_dark', '#2c2a3e', var='#45405e', scale=0.4, rough=0.45, metal=0.8, dirt_amt=0.6)
defmat('glow_warm', '#FFC25A', emit='#FFC25A', strength=4.0)
defmat('glow_pink', '#FF4FC8', emit='#FF4FC8', strength=4.0)
defmat('glow_blue', '#7fb4ff', emit='#5f9cff', strength=4.0)
defmat('glow_cyan', '#4FD8FF', emit='#4FD8FF', strength=3.5)

mb = MB()

# ------------------------------------------------------------------ pie: torre panzuda y torcida
H_STEM = 17.5


def stem_r(z):
    t = z / H_STEM
    return (4.3 + 1.2 * math.exp(-z * 1.2)) - 0.9 * math.sin(PI * min(t, 1) * 0.9) + 1.3 * smoothstep(0.78, 1.0, t)


def stem_c(z):
    t = z / H_STEM
    return V((0.55 * math.sin(t * PI * 0.9), 0.35 * math.sin(t * PI * 1.3), z))


zs = [-0.5] + [H_STEM * k / 16 for k in range(17)]
mb.tube([stem_c(z) for z in zs], [stem_r(max(z, 0)) for z in zs], 24, 'stone', up=(1, 0, 0), cap0=True, cap1=True)

# ------------------------------------------------------------------ sombrero
CAP_Z = H_STEM - 0.4
cc = stem_c(H_STEM)
cc.z = CAP_Z
cap_prof = [(0.0, 0.25), (4.6, 0.0), (8.0, -0.25), (10.4, 0.1), (10.9, 0.75), (10.7, 1.6),
            (9.8, 3.2), (8.2, 4.8), (6.0, 6.3), (3.4, 7.3), (1.2, 7.75), (0.0, 7.85)]


def cap_wave(th, z, i):
    return 1.0 + (0.035 * math.sin(5 * th + 0.4) + 0.02 * math.sin(9 * th)) * (1 if i > 1 else 0)


mb.lathe(cap_prof, 40, 'mushroom_cap', center=cc, rfunc=cap_wave,
         mfunc=lambda i, j: 'mushroom_stem' if i < 2 else 'mushroom_cap')


def cap_point(th, t):
    """Punto sobre la superficie superior del sombrero; t en 0..1 desde el borde a la cima."""
    seg = cap_prof[4:]
    f = t * (len(seg) - 1)
    k = min(int(f), len(seg) - 2)
    a = f - k
    r = lerp(seg[k][0], seg[k + 1][0], a) * cap_wave(th, 0, 5)
    z = lerp(seg[k][1], seg[k + 1][1], a)
    return cc + V((math.cos(th) * r, math.sin(th) * r, z))


# laminas bajo el sombrero
for k in range(56):
    th = TAU * k / 56
    d = V((math.cos(th), math.sin(th), 0))
    p0 = cc + d * 4.7 + V((0, 0, -0.05))
    p1 = cc + d * 10.0 + V((0, 0, 0.0))
    mid = (p0 + p1) / 2
    mb.box(mid + V((0, 0, -0.18)), ((p1 - p0).length, 0.12, 0.5), 'mushroom_stem', rot=(0, 0, math.degrees(th)), taper=0.4)
# motas que brillan
rnd = random.Random(4)
spots = []
for k in range(34):
    for _ in range(30):
        th = rnd.uniform(0, TAU)
        t = rnd.uniform(0.08, 0.92)
        p = cap_point(th, t)
        rs = rnd.uniform(0.45, 1.15) * (1.0 - 0.4 * t)
        if all((p - q).length > rs + r2 + 0.3 for q, r2 in spots):
            spots.append((p, rs))
            break
for p, rs in spots:
    nrm = (p - (cc + V((0, 0, -3.0)))).normalized()
    M = frame(p, nrm.cross(V((0, 0, 1))) if abs(nrm.z) < 0.99 else V((1, 0, 0)), nrm)
    mb.push(M)
    mb.sphere((0, 0, 0.02), (rs, rs * 0.9, 0.16), 'glow_pink', n=12, rings=4)
    mb.pop()
# buhardillas redondas en el sombrero (dos ventanas calidas)
for th in (math.radians(-60), math.radians(-125)):
    p = cap_point(th, 0.38)
    o = V((math.cos(th), math.sin(th), 0))
    mb.push(frame(p, V((-o.y, o.x, 0)), o))
    mb.lathe([(0.0, -0.9), (1.25, -0.9), (1.25, 0.25), (1.0, 0.45), (0.0, 0.45)], 14, 'wood', smooth=False)
    mb.lathe([(0.0, 0.3), (0.85, 0.3), (0.85, 0.55), (0.0, 0.55)], 14, 'glow_warm', smooth=False)
    mb.pop()
# chimenea torcida
ch0 = cap_point(math.radians(70), 0.55)
chp = [ch0 + V((0, 0, -0.8)), ch0 + V((0.2, 0.1, 1.2)), ch0 + V((0.9, 0.5, 2.6)), ch0 + V((1.2, 0.6, 3.6))]
mb.tube(chp, [0.55, 0.5, 0.48, 0.5], 10, 'metal_dark')
mb.lathe([(0.0, 0.0), (0.75, 0.0), (0.8, 0.35), (0.6, 0.45), (0.0, 0.5)], 10, 'metal_dark', center=chp[-1])
CHIMNEY_TOP = chp[-1] + V((0, 0, 0.5))

# ------------------------------------------------------------------ escalera de caracol
TH0 = math.radians(-35)          # arranca junto a la puerta, a la derecha
TURNS = 1.35
NSTEP = 56
Z_TOP = 14.6
STEP_W = 1.7
steps = []
for k in range(NSTEP):
    t = (k + 0.5) / NSTEP
    th = TH0 + TAU * TURNS * t
    z = Z_TOP * (k + 1) / NSTEP
    c = stem_c(z)
    r = stem_r(z)
    d = V((math.cos(th), math.sin(th), 0))
    p = c + d * (r + STEP_W / 2 - 0.25)
    steps.append((p, th, z, r))
    ang = TAU * TURNS / NSTEP
    mb.box(p + V((0, 0, -0.14)), (STEP_W + 0.5, (r + STEP_W) * ang * 1.05, 0.28), 'stone.001',
           rot=(0, 0, math.degrees(th)))
    if k % 3 == 0:   # mensula bajo el peldano
        mb.box(c + d * (r + 0.35) + V((0, 0, -0.75)), (1.1, 0.4, 0.9), 'stone.001', rot=(0, 0, math.degrees(th)),
               taper=0.6)
# barandilla de madera (postes + pasamanos helicoidal)
rail = []
for k in range(0, NSTEP + 1):
    t = k / NSTEP
    th = TH0 + TAU * TURNS * t
    z = Z_TOP * t
    c = stem_c(z)
    d = V((math.cos(th), math.sin(th), 0))
    rail.append(c + d * (stem_r(z) + STEP_W + 0.05) + V((0, 0, 1.05)))
    if k % 4 == 0:
        mb.frustum(rail[-1] - V((0, 0, 1.1)), rail[-1], 0.08, 0.07, 6, 'wood', smooth=False)
mb.tube(rail, 0.07, 6, 'wood')
# balcon bajo el sombrero con puerta
BZ = Z_TOP
bc = stem_c(BZ)
th_end = TH0 + TAU * TURNS
mb.push(Matrix.Translation(V((bc.x, bc.y, BZ))))
br = stem_r(BZ) + STEP_W + 0.2
arc0, arc1 = th_end - 0.25, th_end + 1.6
ring_o = [V((math.cos(arc0 + (arc1 - arc0) * i / 14) * br, math.sin(arc0 + (arc1 - arc0) * i / 14) * br, 0))
          for i in range(15)]
ring_i = [V((math.cos(arc0 + (arc1 - arc0) * i / 14) * (br - STEP_W - 0.6), math.sin(arc0 + (arc1 - arc0) * i / 14) *
             (br - STEP_W - 0.6), 0)) for i in range(15)]
for i in range(14):
    q = [ring_i[i], ring_o[i], ring_o[i + 1], ring_i[i + 1]]
    mb.quad(*q, 'stone.001')
    mb.quad(*[x - V((0, 0, 0.3)) for x in reversed(q)], 'stone.001')
    mb.quad(ring_o[i], ring_o[i] - V((0, 0, 0.3)), ring_o[i + 1] - V((0, 0, 0.3)), ring_o[i + 1], 'stone.001')
    if i % 2 == 0:
        mb.frustum(ring_o[i] * 0.97, ring_o[i] * 0.97 + V((0, 0, 1.05)), 0.08, 0.07, 6, 'wood', smooth=False)
mb.tube([x * 0.97 + V((0, 0, 1.05)) for x in ring_o], 0.07, 6, 'wood')
mb.pop()
# puerta del balcon
thd = th_end + 0.7
od = V((math.cos(thd), math.sin(thd), 0))
pd = bc + od * (stem_r(BZ) - 0.15)
pd.z = BZ
mb.push(frame(pd, V((-od.y, od.x, 0)), od))
mb.push(mb.at((0, 0, 0), (90, 0, 0)))
mb.slab(arch_poly(1.5, 1.6, False, 5), -0.3, 0.35, 'wood')
mb.slab([(x * 1.4, z * 1.12) for x, z in arch_poly(1.5, 1.6, False, 5)], 0.0, 0.2, 'stone.001')
mb.pop()
mb.pop()

# ------------------------------------------------------------------ puerta principal (frente -Y)
dz = 0.0
pdoor = stem_c(0.0) + V((0, -stem_r(0.6) + 0.35, 0))
mb.push(Matrix.Translation(pdoor))
mb.slab([(x * 1.35, z * 1.12) for x, z in arch_poly(2.2, 2.2, True, 6)], -0.45, 0.5, 'stone.001')   # arco
mb.slab(arch_poly(2.2, 2.2, True, 6), -0.62, 0.3, 'wood')                                          # hoja
for k in range(3):   # herrajes
    mb.box((0, -0.66, 0.6 + k * 0.9), (1.9, 0.05, 0.12), 'metal_dark')
mb.sphere((0.65, -0.72, 1.35), 0.1, 'metal_dark', n=8, rings=4)
mb.box((0, -1.25, 0.12), (3.0, 1.2, 0.24), 'stone.001')   # escalon
mb.pop()

# ------------------------------------------------------------------ ventanas (espiral) y musgo-setas
for k in range(13):
    t = (k + 0.5) / 13
    th = TH0 + TAU * TURNS * t + 1.25 + (0.5 if k % 2 else 0.0)
    z = 2.6 + 12.0 * t
    c = stem_c(z)
    o = V((math.cos(th), math.sin(th), 0))
    r = stem_r(z)
    p = c + o * (r - 0.05)
    p.z = z
    window(mb, p, o, 1.15, 1.75, 'glow_warm', depth=0.4)
    # marco y alfeizar
    mb.push(frame(p, V((-o.y, o.x, 0)), o))
    mb.box((0, -0.12, 0.1), (1.8, 0.3, 0.35), 'stone.001')
    mb.box((0, 1.0, 0.15), (1.6, 0.25, 0.3), 'stone.001')
    for sx in (-1, 1):   # contraventanas de madera entreabiertas
        mb.box((sx * 0.95, 0.88, 0.3), (0.62, 1.75, 0.1), 'wood', rot=(0, sx * 55, 0))
    mb.pop()
# setitas brillantes al pie
for k in range(9):
    th = rnd.uniform(0, TAU)
    if abs(math.atan2(math.sin(th + PI / 2), math.cos(th + PI / 2))) < 0.6:
        continue   # no delante de la puerta
    c = stem_c(0) + V((math.cos(th), math.sin(th), 0)) * (stem_r(0) + rnd.uniform(0.3, 1.2))
    h = rnd.uniform(0.4, 1.1)
    mb.frustum(c, c + V((0, 0, h)), 0.09 * h * 2, 0.07 * h * 2, 6, 'mushroom_stem')
    mb.lathe([(0.0, h - 0.05), (0.32 * h, h), (0.3 * h, h + 0.12 * h), (0.0, h + 0.28 * h)], 8,
             'glow_cyan' if k % 2 else 'glow_pink', center=c)

# ------------------------------------------------------------------ plataforma ritual (frente -Y)
PC = V((0, -13.2, 0))
PR = 6.4
mb.lathe([(0.0, -0.4), (PR + 0.25, -0.4), (PR + 0.25, 0.15), (PR, 0.45), (0.0, 0.45)], 40, 'stone.001',
         smooth=False, center=PC)
# baldosas en anillo (relieve) y menhires
for k in range(10):
    th = TAU * k / 10 + 0.31
    p = PC + V((math.cos(th), math.sin(th), 0)) * (PR - 0.55)
    if abs(math.atan2(math.sin(th - PI / 2), math.cos(th - PI / 2))) < 0.4:
        continue  # hueco hacia la torre (camino)
    hgt = rnd.uniform(1.4, 2.2)
    mb.push(mb.at(p + V((0, 0, 0.45)), (rnd.uniform(-6, 6), rnd.uniform(-6, 6), math.degrees(th))))
    mb.bevel_box((0, 0, hgt / 2), (0.6, 0.9, hgt), 'stone', bev=0.12)
    mb.pop()
# camino de losas hacia la puerta
for k in range(4):
    p = PC.lerp(pdoor, (k + 1) / 5.2)
    mb.lathe([(0.0, -0.1), (0.75, -0.1), (0.7, 0.12), (0.0, 0.14)], 8, 'stone.001', smooth=False,
             center=p + V((rnd.uniform(-0.2, 0.2), 0, 0)), phase=rnd.uniform(0, 1))
# caldero sobre tres patas
CZ = 0.45
cal = PC + V((0, 0, CZ))
mb.lathe([(0.0, 0.35), (0.7, 0.4), (1.05, 0.75), (1.15, 1.15), (1.0, 1.55), (0.92, 1.62), (1.1, 1.7),
          (1.12, 1.82), (0.95, 1.82), (0.86, 1.62), (0.0, 1.45)], 20, 'metal_dark', center=cal)
mb.disc(cal + V((0, 0, 1.55)), 0.88, 20, 'glow_cyan')
for k in range(3):
    th = TAU * k / 3 + 0.5
    d = V((math.cos(th), math.sin(th), 0))
    mb.tube([cal + d * 0.75 + V((0, 0, 0.6)), cal + d * 1.05 + V((0, 0, 0.25)), cal + d * 1.15], [0.12, 0.11, 0.1], 6,
            'metal_dark')
    mb.sphere(cal + d * 1.15 + V((0, 0, 0.02)), 0.15, 'metal_dark', n=6, rings=4)
for k in range(2):   # asas
    th = PI * k
    d = V((math.cos(th), math.sin(th), 0))
    mb.torus(cal + d * 1.15 + V((0, 0, 1.35)), 0.25, 0.05, 'metal_dark', n=10, nr=5, rot=(90, 0, math.degrees(th) + 90))
# lenos bajo el caldero
for k in range(5):
    th = TAU * k / 5
    d = V((math.cos(th), math.sin(th), 0))
    mb.frustum(cal + d * 0.15 + V((0, 0, 0.12)), cal + d * 1.0 + V((0, 0, 0.05)), 0.12, 0.13, 6, 'wood')
FIRE = cal + V((0, 0, 1.6))

torre = mb.build('torre', sharp=40)

# ------------------------------------------------------------------ runas (glow_blue, plano)
rmb = MB()
RZ = 0.45 + 0.025


def ring(r0, r1, n=64, a0=0.0, a1=TAU):
    for i in range(n):
        t0, t1 = a0 + (a1 - a0) * i / n, a0 + (a1 - a0) * (i + 1) / n
        rmb.quad(PC + V((math.cos(t0) * r0, math.sin(t0) * r0, RZ)), PC + V((math.cos(t0) * r1, math.sin(t0) * r1, RZ)),
                 PC + V((math.cos(t1) * r1, math.sin(t1) * r1, RZ)), PC + V((math.cos(t1) * r0, math.sin(t1) * r0, RZ)),
                 'glow_blue')


def stroke(p0, p1, w=0.07):
    p0, p1 = V(p0), V(p1)
    d = (p1 - p0)
    n = V((-d.y, d.x, 0)).normalized() * (w / 2)
    rmb.quad(p0 - n, p0 + n, p1 + n, p1 - n, 'glow_blue')


ring(5.35, 5.55)
ring(4.55, 4.65)
ring(2.25, 2.4)
ring(1.55, 1.62, 40)
# glifos entre los anillos 4.65 y 5.35
GLY = [
    [((0, 0), (0, 1)), ((0, 1), (0.5, 0.6)), ((0, 0.5), (0.5, 0.2))],
    [((0, 0), (0.5, 1)), ((0.5, 1), (1, 0)), ((0.25, 0.5), (0.75, 0.5))],
    [((0.5, 0), (0.5, 1)), ((0, 0.7), (1, 0.7)), ((0, 0.3), (0.5, 0))],
    [((0, 1), (1, 0)), ((0, 0), (1, 1)), ((0.5, 0), (0.5, 0.35))],
    [((0, 0), (0, 1)), ((1, 0), (1, 1)), ((0, 1), (1, 0))],
    [((0.5, 0), (0.5, 1)), ((0.5, 1), (0, 0.6)), ((0.5, 1), (1, 0.6))],
    [((0, 0.5), (0.5, 1)), ((0.5, 1), (1, 0.5)), ((1, 0.5), (0.5, 0)), ((0.5, 0), (0, 0.5))],
    [((0, 0), (1, 0)), ((0.5, 0), (0.5, 1)), ((0.2, 1), (0.8, 1))],
]
NG = 24
for k in range(NG):
    th = TAU * k / NG
    gl = GLY[(k * 5) % len(GLY)]
    rad = V((math.cos(th), math.sin(th), 0))
    tan = V((-math.sin(th), math.cos(th), 0))
    base = PC + rad * 4.78 + V((0, 0, RZ))
    for (a, b) in gl:
        pa = base + tan * ((a[0] - 0.5) * 0.42) + rad * (a[1] * 0.44)
        pb = base + tan * ((b[0] - 0.5) * 0.42) + rad * (b[1] * 0.44)
        stroke(pa, pb)
# estrella de 7 puntas entre 2.4 y 4.55
pts7 = [PC + V((math.cos(TAU * k / 7 + PI / 2) * 4.5, math.sin(TAU * k / 7 + PI / 2) * 4.5, RZ)) for k in range(7)]
for k in range(7):
    stroke(pts7[k], pts7[(k + 3) % 7], 0.09)
# rayos cortos alrededor del caldero
for k in range(16):
    th = TAU * k / 16
    d = V((math.cos(th), math.sin(th), 0))
    stroke(PC + d * 1.7 + V((0, 0, RZ)), PC + d * (2.15 if k % 2 else 1.95) + V((0, 0, RZ)), 0.06)
runes = rmb.build('runes')

# ------------------------------------------------------------------ colisiones
col = MB()
col.tube([stem_c(z) for z in zs], [stem_r(max(z, 0)) * 0.98 for z in zs], 12, 'stone', up=(1, 0, 0))
collider('torre_pie', col)
col = MB()   # rampa helicoidal de la escalera
ri, ro = [], []
for k in range(NSTEP + 1):
    t = k / NSTEP
    th = TH0 + TAU * TURNS * t
    z = Z_TOP * t
    c = stem_c(z)
    d = V((math.cos(th), math.sin(th), 0))
    ri.append(c + d * (stem_r(z) - 0.3) + V((0, 0, z * 0 + 0.0)))
    ro.append(c + d * (stem_r(z) + STEP_W) + V((0, 0, 0.0)))
    ri[-1].z = z
    ro[-1].z = z
for k in range(NSTEP):
    col.quad(ri[k], ro[k], ro[k + 1], ri[k + 1], 'stone')
    col.quad(*[x - V((0, 0, 0.4)) for x in (ri[k + 1], ro[k + 1], ro[k], ri[k])], 'stone')
    col.quad(ro[k], ro[k] - V((0, 0, 0.4)), ro[k + 1] - V((0, 0, 0.4)), ro[k + 1], 'stone')
collider('torre_escalera', col)
col = MB()
col.push(Matrix.Translation(V((bc.x, bc.y, BZ))))
for i in range(14):
    q = [ring_i[i], ring_o[i], ring_o[i + 1], ring_i[i + 1]]
    col.quad(*q, 'stone')
col.pop()
col.lathe([(0.0, 0.0), (10.6, 0.0), (10.6, 1.5), (8.0, 4.8), (3.5, 7.3), (0.0, 7.85)], 12, 'stone', center=cc)
collider('torre_balcon_sombrero', col)
col = MB()
col.lathe([(0.0, -0.4), (PR + 0.25, -0.4), (PR + 0.25, 0.45), (0.0, 0.45)], 16, 'stone', center=PC)
col.lathe([(0.0, 0.0), (1.15, 0.0), (1.15, 1.8), (0.0, 1.8)], 8, 'stone', center=cal)
collider('plataforma', col)

bake_object(torre, 2048)

export('torre_seta_ormund', notes=[
    'Fuego azul del caldero: (%.2f, %.2f, %.2f) Blender = Godot %s.' % (FIRE.x, FIRE.y, FIRE.z, gd(FIRE)),
    'Humo de la chimenea: (%.2f, %.2f, %.2f) Blender = Godot %s.' % (CHIMNEY_TOP.x, CHIMNEY_TOP.y, CHIMNEY_TOP.z,
                                                                   gd(CHIMNEY_TOP)),
    'Centro del circulo ritual: (%.2f, %.2f, %.2f); radio exterior de runas 5.55 m.' % (PC.x, PC.y, RZ),
])
