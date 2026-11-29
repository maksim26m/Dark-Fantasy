"""Árboles de cuento (colisión -colonly en el tronco).
  arbol_retorcido_a..c : 10-18 m, <6k tris. Tronco nudoso y torcido (bark gris-violeta),
                         raíces que salen del suelo y copas en racimos azul-verdosos (plant).
  arbol_seco_a/b       : desnudos y fantasmales.
  cipres_cienaga_a/b   : contrafuertes en las raíces, 'rodillas' y musgo colgante (tiras plant).
  pino_oscuro_a/b      : pisos de ramas oscuros para el monte.
blender -b --python tools/blender/env/arboles.py [-- arbol_retorcido_a ...]
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib_env import *


# ---------------------------------------------------------------------------
# utilidades de árbol
# ---------------------------------------------------------------------------

def bumps_rfn(seed, n_bumps, rib=0, rib_amp=0.0, twist=0.0, amp=0.10, base_ribs=0, base_amp=0.0,
              base_h=0.2):
    """Factor de radio: nudos gaussianos + costillas en espiral + contrafuertes en la base."""
    rng = random.Random(seed)
    B = [(rng.uniform(0.08, 0.9), rng.uniform(0, TAU), rng.uniform(0.15, 0.35), rng.uniform(0.04, 0.09))
         for _ in range(n_bumps)]

    def f(i, t, th):
        s = 1.0 + amp * n3((math.cos(th) * 0.7, math.sin(th) * 0.7, t * 6.0), seed)
        if rib:
            s += rib_amp * math.sin(rib * th + twist * t * TAU)
        for bt, bth, bs, bw in B:
            dth = math.atan2(math.sin(th - bth), math.cos(th - bth))
            s += bs * math.exp(-(dth / 0.6) ** 2 - ((t - bt) / bw) ** 2)
        if base_ribs:
            w = (1.0 - smooth(t / base_h)) ** 1.6
            s += base_amp * w * max(0.0, math.cos(base_ribs * th * 0.5 + seed)) ** 6 * 2.0
            s += base_amp * 0.25 * w
        return s
    return f


def twisted_path(height, seed, sway=1.2, n=18, lean=(0.0, 0.0)):
    rng = random.Random(seed)
    ph1, ph2 = rng.uniform(0, TAU), rng.uniform(0, TAU)
    ctrl = []
    for k in range(7):
        t = k / 6
        x = sway * math.sin(1.4 * math.pi * t + ph1) * t ** 0.9 - sway * math.sin(ph1) * (1 - t) * 0 + lean[0] * t
        y = sway * 0.7 * math.cos(1.1 * math.pi * t + ph2) * t - sway * 0.7 * math.cos(ph2) * t * 0.0 + lean[1] * t
        ctrl.append(Vector((x - sway * math.sin(ph1) * 0, y, -0.4 + (height + 0.4) * t)))
    # el pie arranca en el origen
    off = Vector((ctrl[0].x, ctrl[0].y, 0))
    ctrl = [c - off for c in ctrl]
    return catmull(ctrl, n)


def spiral_path(height, seed, sway=1.5, n=20, lean=(0.0, 0.0), turns=0.7):
    """Tronco que se retuerce en espiral y se inclina (árbol de cuento)."""
    rng = random.Random(seed)
    ph = rng.uniform(0, TAU)
    ctrl = []
    for k in range(8):
        t = k / 7
        a = ph + turns * TAU * t
        amp = sway * t ** 0.9
        ctrl.append(Vector((amp * math.cos(a) - sway * 0.0 + lean[0] * t * t,
                            amp * math.sin(a) + lean[1] * t * t, -0.4 + (height + 0.4) * t)))
    return catmull(ctrl, n)


def sample(path, t):
    """Punto e índice en la polilínea a la fracción t."""
    i = clamp(t) * (len(path) - 1)
    k = min(int(i), len(path) - 2)
    u = i - k
    return path[k].lerp(path[k + 1], u), k


def tree_branch(start, direction, length, rng, nseg=6, curl=0.28, up=0.12, gravity=0.0, n=9, floor=None):
    pts = wander_path(start, direction, length, nseg, rng, curl, up, gravity)
    fl = (start[2] - 0.6) if floor is None else floor
    pts = [Vector((p.x, p.y, max(p.z, fl))) for p in pts]
    return catmull(pts, n)


def root_paths(rb, seed, count, reach=(1.6, 3.0), arch=0.5, z0=(0.3, 0.9)):
    rng = random.Random(seed)
    out = []
    a0 = rng.uniform(0, TAU)
    for k in range(count):
        a = a0 + TAU * k / count + rng.uniform(-0.3, 0.3)
        d = Vector((math.cos(a), math.sin(a), 0))
        side = Vector((-d.y, d.x, 0))
        L = rng.uniform(*reach)
        zs = rng.uniform(*z0)
        wob = rng.uniform(-0.4, 0.4)
        ctrl = [d * rb * 0.35 + Vector((0, 0, zs + 0.3)),
                d * rb * 0.95 + Vector((0, 0, zs * 0.75)),
                d * (rb + L * 0.35) + side * wob * 0.5 + Vector((0, 0, arch * 0.5 + 0.05)),
                d * (rb + L * 0.7) + side * wob + Vector((0, 0, arch * 0.25)),
                d * (rb + L) + side * wob * 1.3 + Vector((0, 0, -0.35))]
        out.append(catmull(ctrl, 8))
    return out


# ---------------------------------------------------------------------------
# árbol retorcido de cuento
# ---------------------------------------------------------------------------

def build_twisted(name, seed, H, rb, sway, n_br, clump_size, lean=(0, 0), trunk_frac=0.55,
                  canopy_col='#183E45', bark_col='#4B4159', turns=0.7, n_sub=4):
    rng = random.Random(seed)
    m_bark = mat('bark', bark_col, rough=0.92)
    m_leaf = mat('plant', canopy_col, rough=0.85)
    mb = MB()
    Ht = H * trunk_frac
    path = spiral_path(Ht, seed, sway, 20, lean, turns)

    def r_trunk(t):
        r = rb * (1.0 - 0.5 * t)
        r *= 1.0 + 0.65 * (1.0 - smooth(t / 0.16)) ** 2
        return r
    rfn = bumps_rfn(seed, 7, rib=4, rib_amp=0.11, twist=1.6, amp=0.13)
    mb.add(tube(path, r_trunk, 12, rfn=rfn, cap1=True), m_bark)

    # raíces que salen del suelo
    for rp in root_paths(rb, seed + 1, 6, reach=(1.6, 3.2), arch=0.7, z0=(0.4, 1.0)):
        mb.add(tube(rp, lambda t: rb * 0.5 * (1.0 - 0.85 * t) + 0.04, 7,
                    rfn=bumps_rfn(rng.randint(0, 999), 2, rib=3, rib_amp=0.06, twist=0.7, amp=0.1)), m_bark)

    clumps = []   # (centro, tamaño, subdiv)
    top = path[-1]
    tdir = (path[-1] - path[-3]).normalized()
    a0 = rng.uniform(0, TAU)
    subs_left = n_sub
    for k in range(n_br):
        t = lerp(0.62, 0.96, k / max(1, n_br - 1)) + rng.uniform(-0.03, 0.03)
        a = a0 + k * TAU / n_br + rng.uniform(-0.35, 0.35)
        p, i = sample(path, t)
        rt = r_trunk(t)
        out = Vector((math.cos(a), math.sin(a), 0))
        d = (out + Vector((0, 0, rng.uniform(0.25, 0.55)))).normalized()
        L = (H - p.z) * rng.uniform(0.7, 0.9) + rng.uniform(1.0, 2.0)
        bp = tree_branch(p - out * rt * 0.25, d, L, rng, nseg=7, curl=0.38, up=0.13, gravity=0.0, n=10)
        r0 = rt * rng.uniform(0.62, 0.75)
        mb.add(tube(bp, lambda u, r0=r0: r0 * (1.0 - 0.78 * u) + 0.05, 8,
                    rfn=bumps_rfn(rng.randint(0, 999), 3, rib=3, rib_amp=0.08, twist=1.0, amp=0.12), cap1=True), m_bark)
        s0 = clump_size * rng.uniform(0.95, 1.15)
        clumps.append((bp[-1] + Vector((0, 0, s0 * 0.2)), s0, 3))
        sat = bp[-1] + (rvec(rng, 1.0) * 0.6 + out * 0.5).normalized() * s0 * 0.8
        clumps.append((sat + Vector((0, 0, -s0 * 0.1)), s0 * 0.6, 2))
        if subs_left > 0:
            subs_left -= 1
            u = rng.uniform(0.45, 0.65)
            q, j = sample(bp, u)
            bd = (bp[min(j + 1, len(bp) - 1)] - bp[j]).normalized()
            side = bd.cross(UP).normalized() * (1 if k % 2 else -1)
            sd = (bd * 0.6 + side + Vector((0, 0, 0.5))).normalized()
            Ls = L * rng.uniform(0.4, 0.55)
            sp = tree_branch(q, sd, Ls, rng, nseg=4, curl=0.35, up=0.08, n=6)
            rs = r0 * (1.0 - 0.78 * u) * 0.6 + 0.03
            mb.add(tube(sp, lambda w, rs=rs: rs * (1.0 - 0.7 * w) + 0.02, 6, cap1=True), m_bark)
            clumps.append((sp[-1] + Vector((0, 0, 0.2)), clump_size * rng.uniform(0.7, 0.85), 3))
    # guía superior
    gp = tree_branch(top - tdir * 0.3, (tdir + Vector((0, 0, 1.0))).normalized(),
                     max(1.0, H - Ht - clump_size * 0.9), rng, nseg=4, curl=0.3, up=0.1, n=6)
    mb.add(tube(gp, lambda u: r_trunk(1.0) * (1.0 - 0.7 * u) + 0.04, 8, cap1=True), m_bark)
    clumps.append((gp[-1] + Vector((0, 0, clump_size * 0.3)), clump_size * 1.2, 3))

    for c, s, sd in clumps:
        mb.add(foliage_clump(c, s, rng.randint(0, 9999), subdiv=sd, flat=0.78, amp=0.32), m_leaf)
    mb.build(name)
    # colisión: tronco hasta el arranque de las ramas
    ts = (0.0, 0.15, 0.3, 0.45, 0.6, 0.75)
    col_tube(name + '_tronco', [sample(path, t)[0] for t in ts], [r_trunk(t) * 0.92 for t in ts], seg=8)


def build_retorcido_a():
    build_twisted('arbol_retorcido_a', 101, H=13.0, rb=1.0, sway=1.6, n_br=4, clump_size=2.7, lean=(0.8, 0.0))


def build_retorcido_b():
    build_twisted('arbol_retorcido_b', 202, H=16.5, rb=1.2, sway=2.0, n_br=4, clump_size=3.1, lean=(-1.0, 0.7),
                  canopy_col='#16364A', turns=0.9, n_sub=3)


def build_retorcido_c():
    build_twisted('arbol_retorcido_c', 303, H=11.0, rb=0.9, sway=1.5, n_br=3, clump_size=2.5, lean=(0.4, -0.9),
                  trunk_frac=0.55, canopy_col='#1B4440', turns=0.55, n_sub=3)


# ---------------------------------------------------------------------------
# árbol seco fantasmal
# ---------------------------------------------------------------------------

def build_dead(name, seed, H, rb, sway, n_br, lean=(0, 0)):
    rng = random.Random(seed)
    m_bark = mat('bark', '#7E7A93', rough=0.9)
    mb = MB()
    Ht = H * 0.5
    path = twisted_path(Ht, seed, sway, 16, lean)

    def r_trunk(t):
        r = rb * (1.0 - 0.62 * t)
        r *= 1.0 + 0.6 * (1.0 - smooth(t / 0.14)) ** 2
        return r
    mb.add(tube(path, r_trunk, 10, rfn=bumps_rfn(seed, 5, rib=4, rib_amp=0.09, twist=1.6, amp=0.12), cap1=True), m_bark)
    for rp in root_paths(rb, seed + 1, 5, reach=(1.0, 2.2), arch=0.4):
        mb.add(tube(rp, lambda t: rb * 0.38 * (1.0 - 0.85 * t) + 0.02, 6), m_bark)

    def grow(start, d, L, r0, level):
        sides = (7, 5, 4)[min(level, 2)]
        bp = tree_branch(start, d, L, rng, nseg=5, curl=0.35 + 0.1 * level, up=0.04, gravity=0.02 * level,
                         n=(8, 6, 4)[min(level, 2)])
        mb.add(tube(bp, lambda u: r0 * (1.0 - u) + (0.0 if level >= 2 else 0.015), sides, cap1=level < 2), m_bark)
        if level >= 2:
            return
        nsub = 3 if level == 0 else 2
        for s in range(nsub):
            u = rng.uniform(0.3, 0.8)
            q, j = sample(bp, u)
            bd = (bp[min(j + 1, len(bp) - 1)] - bp[j]).normalized()
            sd = (bd + rvec(rng, 1.0) + Vector((0, 0, 0.3))).normalized()
            grow(q, sd, L * rng.uniform(0.35, 0.6), r0 * (1.0 - u) * 0.75, level + 1)

    a0 = rng.uniform(0, TAU)
    for k in range(n_br):
        t = lerp(0.5, 0.98, k / max(1, n_br - 1))
        p, i = sample(path, t)
        a = a0 + k * 2.3
        out = Vector((math.cos(a), math.sin(a), 0))
        d = (out + Vector((0, 0, rng.uniform(0.5, 1.2)))).normalized()
        grow(p - out * r_trunk(t) * 0.2, d, min(H * 0.55, (H - p.z) * rng.uniform(0.6, 0.85) + 1.0), r_trunk(t) * 0.55, 0)
    tdir = (path[-1] - path[-3]).normalized()
    grow(path[-1] - tdir * 0.2, (tdir + UP).normalized(), H - Ht, r_trunk(1.0) * 0.9, 1)
    mb.build(name)
    cp = [sample(path, t)[0] for t in (0.0, 0.25, 0.5, 0.75, 0.95)]
    col_tube(name + '_tronco', cp, [r_trunk(t) * 0.9 for t in (0.0, 0.25, 0.5, 0.75, 0.95)], seg=8)


def build_seco_a():
    build_dead('arbol_seco_a', 401, H=10.0, rb=0.6, sway=1.2, n_br=4, lean=(0.5, 0.3))


def build_seco_b():
    build_dead('arbol_seco_b', 502, H=13.0, rb=0.7, sway=1.8, n_br=5, lean=(-0.7, -0.2))


# ---------------------------------------------------------------------------
# ciprés de ciénaga
# ---------------------------------------------------------------------------

def build_cypress(name, seed, H, rb, lean=(0, 0)):
    rng = random.Random(seed)
    m_bark = mat('bark', '#54485A', rough=0.92)
    m_leaf = mat('plant', '#24463F', rough=0.85)
    m_moss = mat('plant.musgo', '#3E5047', rough=0.9, double=True)
    mb = MB()
    Ht = H * 0.88
    path = twisted_path(Ht, seed, 0.5, 18, lean)

    def r_trunk(t):
        r = rb * (1.0 - 0.75 * t)
        r *= 1.0 + 1.3 * (1.0 - smooth(t / 0.22)) ** 2.2
        return r
    rfn = bumps_rfn(seed, 4, rib=9, rib_amp=0.035, twist=0.25, amp=0.08, base_ribs=7, base_amp=0.95, base_h=0.2)
    mb.add(tube(path, r_trunk, 14, rfn=rfn, cap1=True), m_bark)

    # 'rodillas' del ciprés alrededor
    for k in range(7):
        a = rng.uniform(0, TAU)
        d = rng.uniform(rb * 2.2, rb * 4.2)
        h = rng.uniform(0.25, 0.7)
        g = lathe([(0.16, -0.1), (0.12, h * 0.6), (0.06, h * 0.92), (0.0, h)], 6,
                  fn=lambda th, i, j, r, z: Vector((r * math.cos(th) * (1.2 if j % 2 else 1.0), r * math.sin(th), z)))
        mb.add(g, m_bark, Mx((math.cos(a) * d, math.sin(a) * d, 0), (rng.uniform(-10, 10), rng.uniform(-10, 10), 0)))

    # ramas casi horizontales, más cortas arriba (copa cónica irregular) y almohadillas planas
    nb = 9
    a0 = rng.uniform(0, TAU)
    moss_pts = []
    for k in range(nb):
        t = lerp(0.42, 0.97, k / (nb - 1)) + rng.uniform(-0.02, 0.02)
        p, i = sample(path, t)
        a = a0 + k * 2.39996
        out = Vector((math.cos(a), math.sin(a), 0))
        L = lerp(4.4, 1.6, (t - 0.42) / 0.55) * rng.uniform(0.8, 1.2)
        d = (out + Vector((0, 0, rng.uniform(0.15, 0.45)))).normalized()
        bp = tree_branch(p - out * 0.1, d, L, rng, nseg=4, curl=0.18, up=0.0, gravity=0.05, n=6)
        r0 = r_trunk(t) * 0.45 + 0.03
        mb.add(tube(bp, lambda u, r0=r0: r0 * (1.0 - 0.8 * u) + 0.02, 5, cap1=True), m_bark)
        # almohadillas de follaje a lo largo de la rama
        for u, s in ((0.5, 0.8), (1.0, 1.0)):
            q, _ = sample(bp, u)
            sz = lerp(2.2, 1.2, (t - 0.42) / 0.55) * s * rng.uniform(0.85, 1.1)
            pad = blob(1.0, 3 if s == 1.0 else 2, amp=0.42, freq=1.7, seed=rng.randint(0, 999), scale=(1.0, 0.8, 0.42))
            pad.scale(sz).rot(0, 0, math.degrees(a)).move(q.x, q.y, q.z + sz * 0.12)
            mb.add(pad, m_leaf)
            moss_pts.append((q, sz))
        moss_pts.append((sample(bp, 0.3)[0], 0.7))
    # copa superior
    mb.add(foliage_clump(path[-1] + Vector((0, 0, 0.6)), 1.4, seed + 5, subdiv=3, flat=1.1, amp=0.3), m_leaf)

    # musgo colgante: tiras cruzadas que caen desde ramas y almohadillas
    for q, sz in moss_pts:
        for m in range(rng.randint(1, 3)):
            base = q + Vector((rng.uniform(-0.7, 0.7) * sz, rng.uniform(-0.7, 0.7) * sz, -0.1 * sz))
            L = rng.uniform(0.8, 3.4) * (0.6 + 0.4 * sz)
            sw = rvec(rng, 0.35); sw.z = 0
            pts = [base + sw * (u * u) - Vector((0, 0, L * u)) for u in (0.0, 0.33, 0.66, 1.0)]
            w = rng.uniform(0.12, 0.3)
            a = rng.uniform(0, math.pi)
            for side in (Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))):
                mb.add(strip(pts, [w, w * 0.8, w * 0.5, 0.0], side=side), m_moss)
    mb.build(name)
    cp = [sample(path, t)[0] for t in (0.0, 0.1, 0.3, 0.5, 0.7)]
    col_tube(name + '_tronco', cp, [r_trunk(t) * 0.85 for t in (0.0, 0.1, 0.3, 0.5, 0.7)], seg=10)


def build_cipres_a():
    build_cypress('cipres_cienaga_a', 601, H=14.0, rb=0.75, lean=(0.5, 0.2))


def build_cipres_b():
    build_cypress('cipres_cienaga_b', 702, H=11.5, rb=0.65, lean=(-0.6, 0.5))


# ---------------------------------------------------------------------------
# pino oscuro
# ---------------------------------------------------------------------------

def pine_tier(R, h, drop, seed, seg=16):
    rng = random.Random(seed)
    jag = [rng.uniform(0.85, 1.15) for _ in range(seg)]
    prof = [(R * 0.25, h * 0.05), (R, -drop), (R * 0.55, h * 0.35), (R * 0.22, h * 0.75), (0.0, h)]

    def fn(th, i, j, r, z):
        k = jag[j]
        dz = 0.0
        if i == 1:
            k *= 1.12 if j % 2 == 0 else 0.86
            dz = -drop * 0.6 if j % 2 == 0 else drop * 0.25
        elif i == 2:
            k *= 1.06 if j % 2 == 0 else 0.95
        return Vector((r * k * math.cos(th), r * k * math.sin(th), z + dz))
    return lathe(prof, seg, fn, phase=rng.uniform(0, 1))


def build_pine(name, seed, H, rb, tiers, lean=(0, 0)):
    rng = random.Random(seed)
    m_bark = mat('bark', '#3F3646', rough=0.92)
    m_leaf = mat('plant', '#16312F', rough=0.85)
    mb = MB()
    path = twisted_path(H * 0.92, seed, 0.35, 12, lean)

    def r_trunk(t):
        return rb * (1.0 - 0.85 * t) * (1.0 + 0.5 * (1.0 - smooth(t / 0.1)) ** 2)
    mb.add(tube(path, r_trunk, 9, rfn=bumps_rfn(seed, 3, rib=6, rib_amp=0.04, amp=0.08), cap1=True), m_bark)
    for rp in root_paths(rb, seed + 1, 5, reach=(0.6, 1.3), arch=0.2, z0=(0.1, 0.3)):
        mb.add(tube(rp, lambda t: rb * 0.4 * (1.0 - 0.85 * t) + 0.02, 5), m_bark)
    z0 = H * 0.22
    for k in range(tiers):
        u = k / (tiers - 1)
        z = lerp(z0, H * 0.86, u ** 0.92)
        p, _ = sample(path, clamp(z / (H * 0.92)))
        R = lerp(3.2, 0.9, u) * rng.uniform(0.9, 1.1) * (H / 14.0)
        th = lerp(2.6, 1.6, u) * (H / 14.0)
        g = pine_tier(R, th, R * 0.32, seed + k, seg=16 if u < 0.6 else 12)
        g.rot(rng.uniform(-6, 6), rng.uniform(-6, 6), rng.uniform(0, 360))
        g.move(p.x + rng.uniform(-0.15, 0.15), p.y + rng.uniform(-0.15, 0.15), z)
        mb.add(g, m_leaf)
    # punta
    tip = path[-1]
    g = pine_tier(0.6, 1.9, 0.2, seed + 99, seg=10)
    mb.add(g.move(tip.x, tip.y, H * 0.86 + 0.6), m_leaf)
    mb.build(name)
    cp = [sample(path, t)[0] for t in (0.0, 0.3, 0.6)]
    col_tube(name + '_tronco', cp, [r_trunk(t) * 0.9 for t in (0.0, 0.3, 0.6)], seg=8)


def build_pino_a():
    build_pine('pino_oscuro_a', 801, H=14.0, rb=0.45, tiers=7, lean=(0.3, 0.1))


def build_pino_b():
    build_pine('pino_oscuro_b', 902, H=17.0, rb=0.55, tiers=8, lean=(-0.4, 0.3))


run({'arbol_retorcido_a': build_retorcido_a, 'arbol_retorcido_b': build_retorcido_b,
     'arbol_retorcido_c': build_retorcido_c, 'arbol_seco_a': build_seco_a, 'arbol_seco_b': build_seco_b,
     'cipres_cienaga_a': build_cipres_a, 'cipres_cienaga_b': build_cipres_b,
     'pino_oscuro_a': build_pino_a, 'pino_oscuro_b': build_pino_b}, NATURE)
