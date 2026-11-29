"""Setas gigantes (hitos de 6-15 m, <8k tris, colisión -colonly en el pie).
  seta_gigante_a: amanita roja con motas blancas.
  seta_gigante_b: cónica violeta con puntos glow_pink.
  seta_gigante_c: paraguas azul con láminas inferiores glow_cyan.
  seta_gigante_d: racimo de tres con anillo en el pie.
blender -b --python tools/blender/env/setas_gigantes.py [-- seta_gigante_a ...]
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib_env import *


# ---------------------------------------------------------------------------
# piezas
# ---------------------------------------------------------------------------

def stem_center(h, bend, t):
    """Centro del pie a la altura relativa t (curva suave en S)."""
    if callable(bend):
        x, y = bend(t)
        return Vector((x, y, 0.0))
    bx, by, s = bend
    return Vector((bx * math.sin(t * math.pi * 0.9) + s * bx * t * t,
                   by * math.sin(t * math.pi * 0.7) - s * by * 0.3 * t, 0.0))


def fan(dx, dy, wob=0.15):
    """Curva para racimos: se abre pronto hacia fuera y luego sube."""
    def f(t):
        e = 1.0 - (1.0 - t) ** 2.2
        return dx * e + wob * dy * math.sin(t * math.pi), dy * e - wob * dx * math.sin(t * math.pi)
    return f


def stem(h, r_mid, seed, bend=(0.4, 0.2, 0.3), seg=20, nz=18, flare=1.0, bulb=0.0,
         lobes=5, top_r=None, amp=0.10, twist_amp=0.035):
    """Pie orgánico: base ensanchada con lóbulos (raíces), cintura irregular, ligera curva."""
    top_r = top_r or r_mid * 0.85
    prof = []
    for i in range(nz + 1):
        t = i / nz
        t = t * t * 0.35 + t * 0.65            # más anillos abajo, donde está la forma
        z = -0.25 + (h + 0.25) * t
        r = lerp(r_mid, top_r, t)
        r *= 1.0 + flare * (1.0 - smooth(t / 0.16)) ** 2.5     # pie ensanchado
        r *= 1.0 + bulb * math.exp(-((t - 0.06) / 0.07) ** 2)   # bulbo (volva)
        prof.append((r, z))

    def fn(th, i, j, r, z):
        t = clamp((z + 0.25) / (h + 0.25))
        c = stem_center(h, bend, t)
        k = 1.0 + amp * fbm((math.cos(th), math.sin(th), t * 4.0), seed, 1.0, 3)
        k += 0.13 * (1.0 - smooth(t / 0.12)) * math.sin(lobes * th + seed)
        k += 0.03 * math.sin(3 * th + t * 9.0 + seed)
        k += twist_amp * math.sin(7 * th + t * 6.0 + seed)          # fibras retorcidas
        return Vector((c.x + r * k * math.cos(th), c.y + r * k * math.sin(th), z))
    return lathe(prof, seg, fn)


def cap(R, H, r_in, seed, seg=48, wave=(7, 0.10), wave_r=0.03, under_rise=0.30,
        curl=0.10, shape='dome', gills=0.0, top_bump=0.0):
    """Sombrero: perfil desde el interior de la cara inferior -> borde -> polo superior.
    Devuelve (geo, índice del último anillo de la cara inferior)."""
    if shape == 'dome':
        top = [(0.99, 0.10), (0.93, 0.32), (0.80, 0.58), (0.62, 0.80), (0.42, 0.93), (0.21, 0.99), (0.0, 1.0)]
    elif shape == 'cone':
        top = [(0.99, 0.10), (0.90, 0.22), (0.74, 0.40), (0.56, 0.60), (0.38, 0.78), (0.20, 0.92), (0.07, 0.99), (0.0, 1.0)]
    else:  # 'flat' paraguas
        top = [(0.99, 0.08), (0.92, 0.25), (0.78, 0.47), (0.58, 0.68), (0.37, 0.85), (0.17, 0.96), (0.0, 1.0)]
    under = []
    nu = 6
    for k in range(nu + 1):
        u = k / nu
        r = lerp(r_in / R, 0.96, u)
        z = lerp(under_rise, -curl, u ** 0.8)
        under.append((r, z))
    prof = under + [(1.0, -curl * 0.4)] + top
    prof = [(r * R, z * H) for r, z in prof]
    n_under = len(under)
    k_w, a_w = wave
    ph = seed * 1.7

    def fn(th, i, j, r, z):
        rr = r / R
        w = smooth((rr - 0.55) / 0.45)              # la onda vive en el borde
        dz = a_w * H * w * (math.sin(k_w * th + ph) + 0.35 * math.sin(2 * k_w * th + 2.1 * ph))
        dr = wave_r * R * w * math.sin(k_w * th * 1.5 + ph * 0.5)
        nz_ = 0.05 * H * fbm((math.cos(th) * 2, math.sin(th) * 2, rr * 2), seed + 3, 1.0, 2)
        if top_bump and i >= n_under:
            dz += top_bump * H * math.exp(-(rr / 0.35) ** 2)
        if gills and 0 < i < n_under - 1:
            dz -= gills * (j % 2) * (1.0 - abs(2 * (i / (n_under - 1)) - 1.0) ** 2)
        rr2 = r + dr
        return Vector((rr2 * math.cos(th), rr2 * math.sin(th), z + dz + nz_))
    g = lathe(prof, seg, fn)
    return g, n_under, seg


def split_under(g, n_under, seg, m_top, m_under):
    """Asigna material: las primeras (n_under) bandas son la cara inferior."""
    nf_under = (n_under) * seg
    g.fm = [m_under if k < nf_under else m_top for k in range(len(g.f))]
    return g


def spot_geo(rng, r=1.0, h=0.25, seg=7, irregular=0.25):
    rs = [rng.uniform(1 - irregular, 1 + irregular) for _ in range(seg)]

    def fn(th, i, j, rad, z):
        k = rs[j]
        return Vector((rad * k * math.cos(th), rad * k * math.sin(th), z))
    return lathe([(r, -0.2 * h), (r * 0.93, 0.35 * h), (r * 0.72, 0.75 * h), (r * 0.38, 0.96 * h), (0, h)], seg, fn)


def place_spots(mb, capg, m, rng, n, size, h, filt, min_dist, irregular=0.25, seg=7):
    pts = scatter(capg, n, rng, filt, min_dist)
    for c, nr in pts:
        s = size * rng.uniform(0.55, 1.15)
        g = spot_geo(rng, 1.0, h / size, seg, irregular)
        mb.add(g, m, frame_at(c - nr * 0.02 * size, nr, rng.uniform(0, TAU), (s, s * rng.uniform(0.7, 1.0), s)))
    return len(pts)


def skirt(r_stem, z0, seed, seg=24, drop=0.55, width=0.9, wave=(9, 0.12), centre=(0, 0)):
    """Anillo/faldilla colgante del pie (anulus)."""
    prof = [(r_stem * 0.98, z0 - 0.30 * drop), (r_stem + width * 0.55, z0 - 0.75 * drop),
            (r_stem + width, z0 - drop), (r_stem + width * 0.97, z0 - drop * 0.86),
            (r_stem + width * 0.5, z0 - 0.45 * drop), (r_stem * 1.02, z0 + 0.05)]
    cx, cy = centre
    k, a = wave

    def fn(th, i, j, r, z):
        w = clamp((r - r_stem) / width)
        dz = a * w * math.sin(k * th + seed) * drop * 1.6
        rr = r * (1 + 0.04 * w * math.sin(k * 0.5 * th + seed))
        return Vector((cx + rr * math.cos(th), cy + rr * math.sin(th), z + dz))
    return lathe(prof, seg, fn)


def baby(mb, pos, h, rc, m_cap, m_stem, seed, tilt=(0, 0), seg=10, m_under=None):
    """Setita acompañante en la base."""
    rng = random.Random(seed)
    st = stem(h, rc * 0.36, seed, bend=(rng.uniform(-.1, .1) * h, rng.uniform(-.1, .1) * h, 0.2),
              seg=seg, nz=5, flare=0.4, lobes=3, amp=0.08)
    c_top = stem_center(h, (0, 0, 0), 1.0)
    cg, nu, sg = cap(rc, rc * 0.7, rc * 0.25, seed, seg=seg + 2, wave=(5, 0.06), shape='dome', under_rise=0.25)
    split_under(cg, nu, sg, m_cap, m_under or m_stem)
    xf = Mx(pos, (tilt[0], tilt[1], rng.uniform(0, 360)))
    mb.add(st, m_stem, xf)
    # el sombrero se apoya en la punta real del pie
    top = max(st.v, key=lambda p: p.z)
    ctr = sum((p for p in st.v if p.z > h - 0.02), Vector()) / max(1, len([p for p in st.v if p.z > h - 0.02]))
    mb.add(cg, None, xf @ Mx((ctr.x, ctr.y, h - rc * 0.12)))


def mushroom(mb, h, R, H, r_stem, seed, m_cap, m_under, m_stem, bend, cap_shape='dome',
             cap_tilt=(0, 0), seg_cap=48, seg_stem=20, wave=(7, 0.1), gills=0.0, flare=1.0,
             bulb=0.0, under_rise=0.32, curl=0.10, top_bump=0.0, base=(0, 0, 0), rot_z=0.0):
    """Una seta completa. Devuelve (geo del sombrero en mundo, camino del pie para colisión)."""
    st = stem(h, r_stem, seed, bend, seg_stem, flare=flare, bulb=bulb)
    tip = stem_center(h, bend, 1.0)
    cg, nu, sg = cap(R, H, r_stem * 0.62, seed, seg_cap, wave, under_rise=under_rise,
                     curl=curl, shape=cap_shape, gills=gills, top_bump=top_bump)
    split_under(cg, nu, sg, m_cap, m_under)
    root = Mx(base, (0, 0, rot_z))
    # inclinación del sombrero siguiendo la curva del pie
    capxf = root @ Mx((tip.x, tip.y, h - H * (under_rise + 0.1)), (cap_tilt[0], cap_tilt[1], seed * 13 % 360))
    mb.add(st, m_stem, root)
    mb.add(cg, None, capxf)
    capw = cg.copy().xf(capxf)
    path = [root @ Vector((stem_center(h, bend, t).x, stem_center(h, bend, t).y, -0.3 + (h + 0.1) * t))
            for t in (0.0, 0.25, 0.5, 0.75, 1.0)]
    return capw, path, root


# ---------------------------------------------------------------------------
# modelos
# ---------------------------------------------------------------------------

def ring_on_stem(mb, h, bend, t, r_stem, m, seed, root=None, drop=0.6, width=0.5, wave=(7, 0.07), seg=22):
    """Anillo/volante colgando del pie a la altura relativa t."""
    c = stem_center(h, bend, t)
    g = skirt(r_stem, 0.0, seed, seg=seg, drop=drop, width=width, wave=wave)
    g.move(c.x, c.y, h * t)
    mb.add(g, m, root)


def mats_for(cap_hex, gill_hex, stem_hex, H, R, glow_gills=None, cap_rough=0.4):
    m_cap = mat('mushroom_cap', cap_hex, rough=cap_rough, tex={'H': H, 'mott': 0.8})
    if glow_gills:
        m_under = mat(glow_gills, strength=3.0)
    else:
        m_under = mat('mushroom_stem.laminas', gill_hex, rough=0.75, recipe='gills', tex={'R': R, 'lines': 150})
    m_stem = mat('mushroom_stem', stem_hex, rough=0.7, tex={'dirt_h': 1.6})
    return m_cap, m_under, m_stem


def build_a():
    rng = random.Random(11)
    h, R, H, rs = 10.0, 4.4, 2.6, 0.75
    bend = (1.3, -0.7, 0.5)
    m_cap, m_under, m_stem = mats_for('#B3192B', '#C4B092', '#C2B59E', H, R)
    m_spot = mat('mushroom_cap.motas', '#E8E0D2', rough=0.6, recipe='wax')
    mb = MB()
    capw, path, root = mushroom(mb, h, R=R, H=H, r_stem=rs, seed=3, m_cap=m_cap, m_under=m_under,
                                m_stem=m_stem, bend=bend, cap_shape='dome', cap_tilt=(9, -7),
                                seg_cap=56, seg_stem=24, wave=(6, 0.07), flare=1.0, bulb=0.6,
                                under_rise=0.30, curl=0.14, gills=0.16)
    # motas blancas en relieve (verrugas de amanita)
    place_spots(mb, capw, m_spot, rng, 36, 0.44, 0.22, lambda c, n: n.z > 0.2, 0.8, irregular=0.28, seg=8)
    # faldilla clásica de amanita
    ring_on_stem(mb, h, bend, 0.8, rs * 0.86, m_stem, 2, drop=0.85, width=0.62, wave=(8, 0.08))
    # setitas en la base
    baby(mb, (1.9, -1.2, 0), 1.0, 0.48, m_cap, m_stem, 5, tilt=(8, -12), m_under=m_under)
    baby(mb, (-1.7, -1.4, 0), 0.6, 0.3, m_cap, m_stem, 6, tilt=(-10, 6), m_under=m_under)
    baby(mb, (1.3, 1.7, 0), 0.75, 0.36, m_cap, m_stem, 7, tilt=(-6, 10), m_under=m_under)
    mb.build('seta_gigante_a')
    col_tube('seta_gigante_a_pie', path, [1.2, 0.75, 0.7, 0.66, 0.62], seg=10)


def build_b():
    rng = random.Random(21)
    h, R, H, rs = 13.5, 3.5, 4.2, 0.55
    bend = (2.4, 1.0, 0.6)
    m_cap, m_under, m_stem = mats_for('#5B3394', '#9C84C0', '#AE9EC6', H, R)
    m_dot = mat('glow_pink', strength=4.5)
    mb = MB()
    capw, path, root = mushroom(mb, h, R=R, H=H, r_stem=rs, seed=8, m_cap=m_cap, m_under=m_under,
                                m_stem=m_stem, bend=bend, cap_shape='cone', cap_tilt=(-10, 14),
                                seg_cap=52, seg_stem=22, wave=(8, 0.05), flare=1.3, under_rise=0.22,
                                curl=0.06, gills=0.12)
    place_spots(mb, capw, m_dot, rng, 46, 0.27, 0.11, lambda c, n: n.z > -0.1, 0.5, irregular=0.12, seg=6)
    place_spots(mb, capw, m_dot, rng, 20, 0.14, 0.06,
                lambda c, n: n.z > -0.2 and (Vector((c.x, c.y, 0)) - Vector((path[-1].x, path[-1].y, 0))).length > 2.5,
                0.3, irregular=0.1, seg=5)
    # volante a media altura
    ring_on_stem(mb, h, bend, 0.62, rs * 0.9, m_stem, 4, drop=0.7, width=0.55, wave=(9, 0.1))
    baby(mb, (1.4, -1.1, 0), 1.4, 0.42, m_cap, m_stem, 9, tilt=(10, -8), m_under=m_under)
    baby(mb, (-1.3, 1.0, 0), 0.9, 0.3, m_cap, m_stem, 10, tilt=(-12, 4), m_under=m_under)
    mb.build('seta_gigante_b')
    col_tube('seta_gigante_b_pie', path, [1.05, 0.56, 0.52, 0.48, 0.45], seg=10)


def build_c():
    rng = random.Random(31)
    h, R, H, rs = 10.5, 5.0, 2.6, 0.7
    bend = (-1.8, 1.0, 0.6)
    m_cap, m_gill, m_stem = mats_for('#2A4CC0', None, '#9DB1CC', H, R, glow_gills='glow_cyan')
    m_spot = mat('mushroom_cap.motas', '#8FA8E6', rough=0.5, recipe='wax')
    mb = MB()
    capw, path, root = mushroom(mb, h, R=R, H=H, r_stem=rs, seed=14, m_cap=m_cap, m_under=m_gill,
                                m_stem=m_stem, bend=bend, cap_shape='flat', cap_tilt=(12, 9),
                                seg_cap=64, seg_stem=24, wave=(9, 0.12), gills=0.24, flare=1.1,
                                under_rise=0.45, curl=0.05, top_bump=0.12)
    place_spots(mb, capw, m_spot, rng, 18, 0.24, 0.07, lambda c, n: n.z > 0.75, 0.6, irregular=0.35, seg=6)
    ring_on_stem(mb, h, bend, 0.72, rs * 0.86, m_stem, 6, drop=0.6, width=0.5, wave=(7, 0.08))
    baby(mb, (-1.8, -1.1, 0), 1.1, 0.5, m_cap, m_stem, 12, tilt=(-8, -10), m_under=m_gill)
    baby(mb, (1.6, 0.7, 0), 0.65, 0.33, m_cap, m_stem, 13, tilt=(12, 6), m_under=m_gill)
    mb.build('seta_gigante_c')
    col_tube('seta_gigante_c_pie', path, [1.25, 0.72, 0.66, 0.62, 0.6], seg=10)


def build_d():
    rng = random.Random(41)
    m_cap, m_under, m_stem = mats_for('#A82F7C', '#D7B2C6', '#C1AFA4', 2.0, 3.0)
    m_spot = mat('glow_green', strength=3.0)
    mb = MB()
    specs = [  # base, h, R, H, r_stem, seed, bend, tilt, shape
        ((0.0, 0.5, 0), 14.0, 3.4, 2.2, 0.56, 21, fan(0.6, 0.9), (4, 6), 'dome'),
        ((1.2, -0.5, 0), 10.0, 2.7, 1.7, 0.45, 22, fan(3.0, -1.7), (-12, 16), 'dome'),
        ((-1.1, -0.4, 0), 7.5, 2.1, 1.5, 0.38, 23, fan(-2.6, -1.3), (14, -14), 'cone'),
    ]
    for k, (b, h, R, H, rs, sd, bend, tilt, shp) in enumerate(specs):
        capw, path, root = mushroom(mb, h, R, H, rs, sd, m_cap, m_under, m_stem, bend, shp, tilt,
                                    seg_cap=40, seg_stem=16, wave=(6 + k, 0.08), flare=0.8,
                                    under_rise=0.3, curl=0.1, base=b, rot_z=0, gills=0.1)
        ring_on_stem(mb, h, bend, 0.72, rs * 0.9, m_stem, sd, root=Mx(b), drop=0.5 + 0.1 * k,
                     width=0.45 + 0.1 * k, wave=(7, 0.06), seg=20)
        ctr = path[-1]
        place_spots(mb, capw, m_spot, rng, 9 + 3 * k, 0.13, 0.05,
                    lambda c_, n_, ctr=ctr, R=R: n_.z > -0.2 and (Vector((c_.x - ctr.x, c_.y - ctr.y, 0))).length > R * 0.62,
                    0.4, irregular=0.1, seg=5)
        col_tube('seta_gigante_d_pie%d' % (k + 1), path, [r * rs / 0.5 for r in (0.85, 0.5, 0.46, 0.43, 0.4)], seg=10)
    baby(mb, (0.3, -1.9, 0), 0.8, 0.36, m_cap, m_stem, 24, tilt=(10, 0), m_under=m_under)
    mb.build('seta_gigante_d')


run({'seta_gigante_a': build_a, 'seta_gigante_b': build_b,
     'seta_gigante_c': build_c, 'seta_gigante_d': build_d}, NATURE)
