"""mano_castillo.py - El Castillo de la Mano (imagen final del juego).

Genera assets/models/landmarks/mano_castillo.glb
Ejecutar: blender -b --python tools/blender/landmarks/mano_castillo.py

Una mano de piedra (~115 m) sale del suelo con la palma hacia arriba y los dedos
algo curvados, como sosteniendo algo. Sobre la palma, un castillo gotico de cuento
con muchas agujas y ventanas rojas (glow_red). El castillo mira a -Y (la puerta
da hacia la muneca); los dedos se alzan detras como una corona.

Objetos:
  mano       roca oscura con grietas, nudillos marcados y musgo (stone + plant)
  castillo   castillo (stone.001 muros, stone.002 tejados, stone.003 cornisas, glow_red)
  *-colonly  colisiones: brazo, palma (plataforma), dedos/pulgar, castillo
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib_lm import *  # noqa

reset(11)

# materiales procedurales (se hornean a textura al final)
proc_rock('stone', '#4b4c70', dark='#2e2e4c', light='#6f7198', scale=7.0, cracks=1.0, strata=0.45,
          moss='#2F6B5A', moss_amt=0.45, dirt='#17142a', dirt_amt=0.8, blotch='#5a5470')   # roca de la mano
proc_rock('plant', '#2F6B5A', dark='#1e4a40', light='#4f8c6a', scale=4.0, cracks=0.3,
          moss='#3c7d5e', moss_amt=0.9, dirt='#132a26')                                     # musgo
proc_rock('stone.001', '#3d3f66', dark='#2a2b4a', light='#555983', scale=2.5, cracks=0.35,
          tiles=1.0, tile_size=(1.8, 0.9), moss='#2F6B5A', moss_amt=0.25, dirt='#141228')  # muros
proc_rock('stone.002', '#2a2448', dark='#1c1834', light='#3d3466', scale=1.2, cracks=0.0,
          tiles=0.8, tile_size=(0.7, 0.45), dirt='#110e22', dirt_amt=0.4, rough=0.5)       # pizarra
proc_rock('stone.004', '#6a6990', dark='#4a4a6c', light='#8a88ac', scale=2.0, cracks=0.9, strata=0.6,
          dirt='#1a1630', dirt_amt=0.6)                                                     # unas de piedra
proc_rock('stone.003', '#5c5f8c', dark='#44476e', light='#7376a2', scale=1.5, cracks=0.3,
          moss='#2F6B5A', moss_amt=0.3)                                                     # cornisas
defmat('glow_red', '#ff3422', emit='#ff2a18', strength=5.0)
proc_simple('wood', '#3a2418', wood=0.8, scale=0.8)

R3 = lambda deg, axis: Matrix.Rotation(math.radians(deg), 3, V(axis))

# ------------------------------------------------------------------ marco de la mano
W = V((0, -14, 62))                     # centro de la muneca (mundo)
TILT = 10.0                             # la palma se inclina: dedos hacia +Y y algo arriba
H = Matrix.Translation(W) @ Matrix.Rotation(math.radians(TILT), 4, 'X')
H3 = H.to_3x3()


def hp(x, y, z):
    return H @ V((x, y, z))


def hd(x, y, z):
    return (H3 @ V((x, y, z))).normalized()


hm = MB()
joints = []      # (pos, eje, dorsal, radio) para arrugas de nudillos
phal = []        # (p0, p1, radio, up) para colisiones
nails = []       # ((p0, d, up, L), radio) de la falange distal

# antebrazo (algo inclinado) que entra bajo el suelo
fa_pts = [V((0, 2, -14)), V((0, 1, 8)), V((0, -3, 28)), V((0, -8, 45)), V((0, -12, 56)), W]
fa_rad = [(21, 15.5), (19.5, 14.5), (17, 12.5), (14.8, 10.8), (13.8, 10.0), (13.4, 9.8)]
hm.tube(fa_pts, fa_rad, 20, 'stone', up=(1, 0, 0))
hm.sphere(W + V((0, 2.0, 0.5)), (14.6, 11.5, 11), 'stone', n=18, rings=10)
# huesos de la muneca (bultos laterales)
for sx in (-1, 1):
    hm.sphere(W + V((sx * 12.5, 0, -2)), (4.5, 6, 6), 'stone', n=12, rings=8)
# musculos del antebrazo
for sx in (1, -1):
    pts = [V((sx * 10, 2, -6)), V((sx * 10.5, -1, 16)), V((sx * 9, -6, 36)), V((sx * 7.5, -12, 52))]
    hm.tube(pts, [8.5, 8.0, 6.0, 4.0], 12, 'stone', up=(1, 0, 0))


def supere(i, th, p=3.0):
    c, s = abs(math.cos(th)), abs(math.sin(th))
    return (c ** p + s ** p) ** (-1.0 / p)


# palma: losa redondeada desde la muneca a la linea de nudillos
palm_pts, palm_rad = [], []
for k in range(9):
    y = -3 + 53 * k / 8
    t = k / 8
    rx = lerp(15.0, 23.5, smoothstep(0, 0.7, t)) - 1.2 * smoothstep(0.85, 1, t)
    ry = lerp(9.0, 7.2, t)
    palm_pts.append(hp(0, y, 0))
    palm_rad.append((rx, ry))
hm.tube(palm_pts, palm_rad, 22, 'stone', up=hd(1, 0, 0), rfunc=lambda i, th: supere(i, th, 3.2))
# eminencias tenar e hipotenar (almohadillas de la palma)
hm.push(H)
hm.sphere((11.5, 12, 3.4), (11, 16, 7.5), 'stone', n=16, rings=10, rot=(0, 0, -18))
hm.sphere((-14, 19, 2.6), (8.5, 17, 6.5), 'stone', n=14, rings=9, rot=(0, 0, 6))
hm.pop()


def finger(K, f, up, lens, angles, r0, r1, splay, n=16, nail=True):
    """Dedo de 3 falanges que se curva hacia 'up'. Devuelve la punta."""
    f = (R3(splay, up) @ f).normalized()
    d, u = f.copy(), up.copy()
    p = K.copy()
    pts, rads = [p.copy()], []
    total = sum(lens)
    acc = 0.0
    seg_frames = []
    for si, (L, a) in enumerate(zip(lens, angles)):
        ax = d.cross(u)
        R = R3(a, ax)
        d_new, u_new = (R @ d).normalized(), (R @ u).normalized()
        r_here = lerp(r0, r1, acc / total)
        # nudillo dorsal en la articulacion
        kn = 1.18 if si == 0 else 1.16
        dors = (u + u_new).normalized()
        hm.sphere(p - dors * (r_here * 0.30), r_here * kn, 'stone', n=14, rings=9)
        joints.append((p.copy(), (d + d_new).normalized(), -dors, r_here))
        d, u = d_new, u_new
        p0 = p.copy()
        for k in range(1, 4):
            pts.append(p + d * (L * k / 3))
        p = p + d * L
        phal.append((p0, p.copy(), r_here, u.copy()))
        seg_frames.append((p0, d.copy(), u.copy(), L))
        acc += L
    for i, q in enumerate(pts):
        t = min(1.0, (q - K).length / total)
        # falanges algo mas finas en el centro que en las articulaciones
        j = (i % 3) / 3.0
        rads.append(lerp(r0, r1, t) * (1.0 - 0.07 * math.sin(PI * j)))
    side = d.cross(u)
    hm.tube(pts, [(r, r * 0.9) for r in rads], n, 'stone', up=side)
    # punta redondeada y yema
    hm.sphere(p - d * (r1 * 0.2), r1 * 1.02, 'stone', n=12, rings=8)
    hm.sphere(p - d * (r1 * 1.2) + u * (r1 * 0.25), r1 * 1.06, 'stone', n=12, rings=8)
    if nail:
        nails.append((seg_frames[-1], r1))
    return p


F0 = hd(0, 1, 0)
U0 = hd(0, 0, 1)
fingers = [
    # (x, y) nudillo en coords de mano, largos, angulos de flexion, r0, r1, abertura
    ((15.0, 47.0), (24, 15, 11.5), (14, 28, 22), 5.7, 4.6, -10),    # indice
    ((5.0, 49.5), (26.5, 16.5, 12), (17, 30, 24), 6.0, 4.8, -2),    # corazon
    ((-5.8, 48.5), (25, 15.5, 11.5), (20, 32, 26), 5.6, 4.5, 6),    # anular
    ((-16.0, 44.0), (20, 12, 10), (25, 36, 28), 4.8, 3.9, 15),      # menique
]
tips = []
for (kx, ky), lens, angs, r0, r1, spl in fingers:
    K = hp(kx, ky, 0.5)
    hm.sphere(hp(kx, ky - 1.5, -3.5), r0 * 1.28, 'stone', n=12, rings=8)  # nudillo MCP (dorso)
    tips.append(finger(K, F0, U0, lens, angs, r0, r1, spl))

# pulgar: sale del lado +X, se abre y se alza abrazando el castillo
T0 = hp(14.5, 7, -1.0)
td = hd(0.78, 0.5, 0.38)
tu = (hd(-0.45, 0.15, 1.0) - td * hd(-0.45, 0.15, 1.0).dot(td)).normalized()
hm.tube([T0, T0 + td * 10, T0 + td * 20], [8.2, 7.6, 6.8], 16, 'stone', up=td.cross(tu))
tips.append(finger(T0 + td * 19, td, tu, (16, 12.5), (26, 30), 6.6, 5.2, -14))

# zocalo rocoso del castillo (forma parte de la roca de la mano)
PC = hp(0, 22, 30)
pre = hm.build('tmp_hand')
hits = []
for dx in (-15, -8, 0, 8, 15):
    for dy in (-15, -8, 0, 8, 15):
        h_, _ = raycast(pre, (PC.x + dx, PC.y + dy, 300), (0, 0, -1))
        if h_ is not None:
            hits.append(h_.z)
bpy.data.objects.remove(pre)
z_top = sorted(hits)[int(len(hits) * 0.75)] + 1.0
z_bot = min(hits) - 3.0
C = V((PC.x, PC.y, z_top))
rnd = random.Random(21)
plinth = []
for i in range(13):
    a = TAU * i / 13
    rr = 19.0 + rnd.uniform(-1.2, 1.6)
    plinth.append((C.x + math.cos(a) * rr, C.y + math.sin(a) * rr * 0.96))
hm.prism([(x, y) for x, y in plinth], z_bot, z_top + 0.5, 'stone', scale1=1.0)
hm.prism([(C.x + (x - C.x) * 1.12, C.y + (y - C.y) * 1.12) for x, y in plinth], z_bot - 4, z_bot + 2, 'stone')

mano = hm.build('mano')
remesh(mano, 0.6)
smooth(mano, 0.6, 4)


# ------------------------------------------------------------------ escultura de roca
def rock(co, n):
    d = 1.3 * fbm(co, 1 / 18.0, 4) + 0.3 * fbm(co, 1 / 4.0, 2, offset=(5, 1, 2))
    d -= 1.0 * crack(co, 1 / 21.0, 0.045)
    d -= 1.7 * crack(co, 1 / 47.0, 0.022, offset=(3.3, 7.1, 1.7))
    # arrugas de nudillos (dorso) y pliegues de flexion (palma)
    for J, a, dor, r in joints:
        q = co - J
        dist = q.length
        if dist > r * 1.9:
            continue
        t = q.dot(a)
        rad = q - a * t
        if rad.length < 1e-6:
            continue
        cosd = rad.normalized().dot(dor)
        wd = clamp(cosd) ** 1.5
        wp = clamp(-cosd) ** 2.0
        d -= 1.0 * wd * (0.5 + 0.5 * math.cos(TAU * t / (r * 0.42))) * math.exp(-(t / (r * 0.85)) ** 2)
        d -= 1.3 * wp * math.exp(-(t / (r * 0.14)) ** 2)
    return d


displace(mano, rock)
decimate(mano, 21000)


def moss(c, n, cur):
    m = fbm(c, 1 / 22.0, 3, offset=(9, 2, 4))
    if n.z > 0.55 and m > -0.05:
        return 'plant'
    if c.z < 14 and m + (14 - c.z) * 0.045 > 0.2:
        return 'plant'
    return 'stone'


assign(mano, moss)
set_smooth(mano)

# rocas angulosas sueltas en la base (facetadas)
rk = MB()
for i in range(16):
    a = TAU * i / 16 + rnd.uniform(-0.15, 0.15)
    rr = rnd.uniform(22, 34)
    c = V((math.cos(a) * rr, 1 + math.sin(a) * rr * 0.85, rnd.uniform(-1.5, 1.0)))
    s = rnd.uniform(3.0, 7.5)
    rk.push(rk.at(c, (rnd.uniform(-25, 25), rnd.uniform(-25, 25), rnd.uniform(0, 360)),
                  (s * rnd.uniform(1.0, 1.7), s * rnd.uniform(0.8, 1.2), s * rnd.uniform(0.5, 0.9))))
    base = len(rk.verts)
    rk.sphere((0, 0, 0), 1.0, 'stone', n=7, rings=4, smooth=False)
    for vi in range(base, len(rk.verts)):
        rk.verts[vi] = rk.verts[vi] + V((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-0.6, 0.6))) * s * 0.18
    rk.pop()
rocks = rk.build('rocks')
assign(rocks, lambda c, n, cur: 'plant' if n.z > 0.6 else 'stone')

# unas de piedra, gruesas y con la punta rota (melladas)
nm = MB()
for (p0, dd, uu, L), r1 in nails:
    side = dd.cross(uu)
    dors = -uu
    NA, NT_ = 9, 8
    ends = [L * (1.02 + rnd.uniform(-0.22, 0.12)) for _ in range(NA + 1)]
    rings_ = []
    for it in range(NT_ + 1):
        ring_o, ring_i = [], []
        for ja in range(NA + 1):
            th = math.radians(-58 + 116 * ja / NA)
            t = lerp(L * 0.3, ends[ja], it / NT_)
            rr = r1 * (1.0 - 0.15 * (t / L) ** 2)
            dirv = dors * math.cos(th) + side * math.sin(th)
            bulge = 0.55 * math.cos(th) * math.sin(PI * min(1.0, it / NT_ * 1.15))
            ring_o.append(p0 + dd * t + dirv * (rr + 0.25 + bulge))
            ring_i.append(p0 + dd * t + dirv * (rr * 0.72))
        rings_.append(ring_o + list(reversed(ring_i)))
    nm.loft(rings_, 'stone.004', smooth=False, cap0=True, cap1=True)
unas = nm.build('unas', sharp=35)
mano = join([mano, rocks, unas], 'mano')

# ------------------------------------------------------------------ castillo
print('castillo: base z=%.2f (palma %.2f..%.2f)' % (z_top, min(hits), max(hits)))

cm = MB()
W_, R_, T_, G_ = 'stone.001', 'stone.002', 'stone.003', 'glow_red'
cm.push(Matrix.Translation(C))
# segundo escalon (cimiento del castillo)
wallpoly = [(-12.5, -12.5), (-4.5, -15.0), (4.5, -15.0), (12.5, -12.5), (15.0, -2), (13.0, 10.5),
            (5, 15.0), (-6, 15.5), (-14.0, 9), (-15.5, -2)]
cm.prism([(x * 1.06, y * 1.06) for x, y in wallpoly], -3.0, 1.2, T_)
# muralla con almenas
WH = 9.0
for i in range(len(wallpoly)):
    a, b = V(wallpoly[i] + (0,)), V(wallpoly[(i + 1) % len(wallpoly)] + (0,))
    if i == 1:   # tramo de la puerta: muralla mas baja con arco (puerta)
        pass
    mid = (a + b) / 2
    L = (b - a).length
    ang = math.degrees(math.atan2(b.y - a.y, b.x - a.x))
    cm.box((mid.x, mid.y, 1.2 + WH / 2), (L, 2.2, WH), W_, rot=(0, 0, ang))
    cm.box((mid.x, mid.y, 1.2 + WH + 0.3), (L, 2.8, 0.6), T_, rot=(0, 0, ang))
    merlons_line(cm, a, b, 1.2 + WH + 0.6, 1.0, 1.3, 0.7, W_, gap=0.9)
# torres de esquina de la muralla
corner_specs = [
    # (indice esquina, radio, altura, tejado?)
    (0, 2.9, 17, True), (3, 2.9, 15, True), (4, 2.4, 13, False), (5, 3.1, 21, True),
    (6, 2.5, 16, False), (7, 2.7, 19, True), (8, 2.6, 14, True), (9, 2.8, 16, False),
]
for ci, r, h, sp in corner_specs:
    x, y = wallpoly[ci]
    round_tower(cm, (x, y, 1.2), r, h, W_, roof=R_ if sp else None, roof_h=r * 4.6 if sp else None,
                n=14, band=(T_, 1.4), win=G_, win_size=(1.0, 2.0), win_rows=(h * 0.45, h * 0.75),
                win_per_row=3, crenel=None if sp else (W_, 1.2), phase=ci * 0.7)
# torres de la puerta (frente -Y) y puerta
for sx in (-1, 1):
    round_tower(cm, (sx * 5.2, -15.6, 1.2), 2.6, 18, W_, roof=R_, roof_h=13, n=14, band=(T_, 1.4),
                win=G_, win_size=(1.0, 2.2), win_rows=(9, 13.5), win_per_row=3)
cm.box((0, -15.4, 1.2 + 7.5), (8.0, 3.2, 15), W_)
merlons_line(cm, (-4, -16.8, 0), (4, -16.8, 0), 16.2, 0.9, 1.2, 0.6, W_)
cm.slab(arch_poly(4.2, 3.6, True, 4), -17.15, -16.9, 'wood')
cm.slab([(px, pz + 1.2) for px, pz in arch_poly(4.2, 3.6, True, 4)], -17.2, -17.0, 'wood')
window(cm, V((0, -17.05, 10.5)), V((0, -1, 0)), 2.2, 3.2, G_)

# torreon central (keep)
KX, KY, KW, KH = 0.5, 0.5, 12.5, 33.0
cm.box((KX, KY, 1.2 + KH / 2), (KW, KW, KH), W_)
cm.box((KX, KY, 1.2 + KH + 0.8), (KW + 2.0, KW + 2.0, 1.6), T_)
# aguja octogonal del torreon
cm.lathe(spire_prof(KW * 0.62, 40, 1.12, 1.2 + KH + 1.6), 8, R_, smooth=False,
         center=(KX, KY, 0), phase=PI / 8)
# torrecillas en las esquinas del torreon
for sx in (-1, 1):
    for sy in (-1, 1):
        round_tower(cm, (KX + sx * (KW / 2 + 0.6), KY + sy * (KW / 2 + 0.6), 1.2 + KH - 8), 1.6, 12, W_,
                    roof=R_, roof_h=9.5, n=10, band=(T_, 0.8), win=G_, win_size=(0.7, 1.4),
                    win_rows=(5.5,), win_per_row=2, base_z=1.2 + KH - 12)
# ventanas del torreon
for face, (ox, oy) in enumerate(((0, -1), (1, 0), (0, 1), (-1, 0))):
    o = V((ox, oy, 0))
    side = V((-oy, ox, 0))
    for row, zz in enumerate((8, 15, 22, 28.5)):
        nwin = 3 if row < 3 else 2
        for k in range(nwin):
            off = (k - (nwin - 1) / 2) * 3.4
            p = V((KX, KY, 1.2 + zz)) + o * (KW / 2 + 0.02) + side * off
            window(cm, p, o, 1.3, 2.9 if row < 3 else 3.6, G_)

# gran salon con tejado a dos aguas (eje Y), detras del torreon
HX, HY, HWd, HL, HH = -8.0, 7.5, 8.5, 15.0, 15.0
cm.box((HX, HY, 1.2 + HH / 2), (HWd, HL, HH), W_)
roof_tri = [(-HWd / 2 - 0.6, 0), (HWd / 2 + 0.6, 0), (0, 11.0)]
cm.push(cm.at((HX, HY - HL / 2 - 0.4, 1.2 + HH), (90, 0, 0)))
cm.prism(roof_tri, -(HL + 0.8), 0, R_)   # extruido a lo largo de +Y
cm.pop()
for sx in (-1, 1):
    for k in range(4):
        p = V((HX + sx * (HWd / 2 + 0.02), HY - HL / 2 + 2.4 + k * 3.4, 1.2 + 4.5))
        window(cm, p, V((sx, 0, 0)), 1.6, 7.0, G_)
window(cm, V((HX, HY - HL / 2 - 0.02, 1.2 + 15.5)), V((0, -1, 0)), 2.6, 5.0, G_)

# torres finas de distintas alturas (las agujas de la silueta)
spires = [
    # x, y, radio, altura del fuste, altura de la aguja
    (8.5, 8.5, 2.3, 43, 21),     # aguja de la capilla, la mas fina
    (-11.0, -4.5, 2.9, 30, 15),
    (10.5, -5.0, 2.4, 25, 13),
    (-2.5, 12.0, 3.1, 37, 17),
    (3.0, -8.5, 1.9, 22, 12),
    (-13.0, 4.0, 2.2, 27, 14),
    (12.0, 2.5, 1.8, 33, 15),
]
for i, (x, y, r, h, sh) in enumerate(spires):
    rows = [h * f for f in (0.35, 0.55, 0.75, 0.9) if h * f > 10]
    rows = [h * f for f in (0.25, 0.4, 0.55, 0.7, 0.85, 0.95) if h * f > 7]
    round_tower(cm, (x, y, 1.2), r, h, W_, roof=R_, roof_h=sh, n=14, band=(T_, 1.2), win=G_,
                win_size=(0.95, 2.1), win_rows=rows, win_per_row=4, taper=0.9, phase=i * 1.3)
    # remate: aguja fina con bola
    top = V((x, y, 1.2 + h + 1.2 + sh))
    cm.frustum(top - V((0, 0, 0.5)), top + V((0, 0, 3.2)), 0.18, 0.05, 6, T_)
    cm.sphere(top + V((0, 0, 1.4)), 0.35, T_, n=8, rings=5)
    # pequenas torrecillas voladas (bartizanas) en las dos mas altas
    if h >= 35:
        for a in (0.6, 3.6):
            o = V((math.cos(a + i), math.sin(a + i), 0))
            bc = V((x, y, 1.2 + h * 0.72)) + o * (r + 0.9)
            cm.lathe([(0.0, -2.0), (0.9, -0.2), (0.9, 2.4), (0.0, 2.45)], 8, W_, smooth=False, center=bc)
            cm.lathe(spire_prof(0.9, 5.5, 1.2, 2.4), 8, R_, center=bc)

# --- detalle gotico ---------------------------------------------------------
def pinnacle(mb, base, r, h, body=W_, roof=R_, rot=0.0):
    mb.box(base + V((0, 0, h * 0.22)), (r * 2, r * 2, h * 0.44), body, rot=(0, 0, rot))
    mb.lathe([(0.0, h * 0.44 - 0.01), (r * 1.25, h * 0.44), (r * 0.55, h * 0.62), (0.0, h)], 4, roof,
             smooth=False, center=base, phase=PI / 4 + math.radians(rot))


# contrafuertes con pinaculos a lo largo del gran salon
for sx in (-1, 1):
    for k in range(5):
        y = HY - HL / 2 + 0.7 + k * 3.4
        bx = HX + sx * (HWd / 2 + 0.6)
        cm.box((bx, y, 1.2 + 6.5), (1.2, 1.0, 13.0), W_, taper=0.9)
        pinnacle(cm, V((bx, y, 1.2 + 13.0)), 0.45, 5.5)
# arbotantes del salon (arcos volantes simplificados)
for sx in (-1, 1):
    for k in range(1, 4):
        y = HY - HL / 2 + 0.7 + k * 3.4
        a0 = V((HX + sx * (HWd / 2 + 0.6), y, 1.2 + 11.5))
        a1 = V((HX + sx * (HWd / 2 - 0.2), y, 1.2 + HH + 0.5))
        cm.tube([a0, (a0 + a1) / 2 + V((sx * 0.6, 0, 0.6)), a1], [0.35, 0.3, 0.3], 6, W_)
# rosetón en el hastial del salon
rc = V((HX, HY - HL / 2 - 0.45, 1.2 + HH + 3.2))
cm.push(frame(rc, (1, 0, 0), (0, -1, 0)))
cm.lathe([(0.0, -0.3), (2.3, -0.3), (2.3, 0.3), (0.0, 0.3)], 16, T_, smooth=False)
cm.lathe([(0.0, 0.25), (1.85, 0.25), (1.85, 0.45), (0.0, 0.45)], 16, G_, smooth=False)
for k in range(8):
    a = TAU * k / 8
    cm.box((math.cos(a) * 0.95, math.sin(a) * 0.95, 0.5), (1.8, 0.16, 0.2), T_, rot=(0, 0, math.degrees(a)))
cm.pop()
# buhardillas con ventana en la aguja del torreon
for face, (ox, oy) in enumerate(((0, -1), (1, 0), (0, 1), (-1, 0))):
    o = V((ox, oy, 0))
    bz = 1.2 + KH + 1.6 + 7.0
    bc = V((KX, KY, bz)) + o * (KW * 0.62 * 0.78 - 0.2)
    rot = math.degrees(math.atan2(oy, ox)) - 90
    cm.box(bc + V((0, 0, 1.6)), (2.6, 2.6, 3.2), W_, rot=(0, 0, rot))
    cm.push(cm.at(bc + V((0, 0, 3.2)), (0, 0, rot)))
    cm.push(cm.at((0, 1.3, 0), (90, 0, 0)))
    cm.prism([(-1.7, 0), (1.7, 0), (0, 2.6)], 0, 2.8, R_)
    cm.pop()
    cm.pop()
    window(cm, bc + o * 1.32 + V((0, 0, 0.4)), o, 1.1, 2.3, G_)
# pinaculos en las esquinas de la muralla sin torre y saeteras iluminadas
for i in range(len(wallpoly)):
    a, b = V(wallpoly[i] + (0,)), V(wallpoly[(i + 1) % len(wallpoly)] + (0,))
    L = (b - a).length
    out = V((b.y - a.y, -(b.x - a.x), 0)).normalized()
    nwin = int(L / 3.2)
    for k in range(nwin):
        p = a.lerp(b, (k + 0.5) / nwin) + out * 1.12 + V((0, 0, 1.2 + 3.8))
        if i == 1 and abs(p.x) < 4.5:
            continue
        window(cm, p, out, 0.55, 1.9, G_)
# ventanas extra del torreon (fila alta y rasgadas)
for face, (ox, oy) in enumerate(((0, -1), (1, 0), (0, 1), (-1, 0))):
    o = V((ox, oy, 0))
    side = V((-oy, ox, 0))
    for k in (-1, 1):
        p = V((KX, KY, 1.2 + 3.5)) + o * (KW / 2 + 0.02) + side * (k * 4.4)
        window(cm, p, o, 0.8, 3.0, G_)

# puente cubierto entre el torreon y la torre de la capilla
cm.box((4.5, 5.0, 1.2 + 26), (7.5, 2.0, 2.6), W_, rot=(0, 0, 45))
cm.pop()
castillo = cm.build('castillo', sharp=40)

# ------------------------------------------------------------------ colisiones
col = MB()
# brazo: prisma de 8 lados por tramos
for i in range(len(fa_pts) - 1):
    r = fa_rad[i]
    col.tube([fa_pts[i], fa_pts[i + 1]], [(r[0] * 0.92, r[1] * 0.92), (fa_rad[i + 1][0] * 0.92, fa_rad[i + 1][1] * 0.92)],
             8, 'stone', up=(1, 0, 0))
collider('mano_brazo', col)

col = MB()
# plataforma de la palma: zocalo del castillo (techo plano a la cota de la base) + losa de la palma
col.prism(plinth, z_bot, z_top + 1.2, 'stone')
col.push(H)
col.box((0, 22, 2.0), (38, 50, 12), 'stone')
col.pop()
collider('mano_palma', col)

col = MB()
for p0, p1, r, u in phal:
    d = (p1 - p0)
    M = frame((p0 + p1) / 2, d.cross(u), d)
    col.push(M)
    col.box((0, 0, 0), (r * 1.7, r * 1.6, d.length + r * 0.6), 'stone')
    col.pop()
collider('mano_dedos', col)

col = MB()
col.push(Matrix.Translation(C))
col.prism([(x * 1.0, y * 1.0) for x, y in wallpoly], 0.0, 1.2 + WH, 'stone')   # muralla como bloque
col.box((KX, KY, 1.2 + KH / 2), (KW, KW, KH), 'stone')
col.box((HX, HY, 1.2 + HH / 2), (HWd, HL, HH), 'stone')
for x, y, r, h, sh in spires:
    col.frustum((x, y, 0), (x, y, 1.2 + h), r, r * 0.9, 8, 'stone')
col.pop()
collider('castillo', col)

bake_object(mano, 2048)
bake_object(castillo, 2048, angle=50)

export('mano_castillo', notes=[
    'Base del castillo (suelo del patio) a z=%.1f m (Blender) = y %.1f en Godot.' % (z_top + 1.2, z_top + 1.2),
    'Colision: mano_brazo, mano_palma (plataforma plana a la cota del castillo), mano_dedos, castillo.',
])
