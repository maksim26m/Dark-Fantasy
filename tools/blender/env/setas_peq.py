"""Setas pequeñas de dispersión (<300 tris, sin colisión). Se instancian miles de veces.
  seta_peq_a: racimo de setitas redondas glow_pink.
  seta_peq_b: setitas finas de sombrero cónico glow_green.
  seta_peq_c: setitas de sombrero plano glow_cyan.
  seta_peq_d: amanitas pequeñas (rojas con motas blancas).
  seta_peq_e: 'campanillas': sombreritos acampanados que cuelgan, glow_cyan.
  seta_peq_f: racimo mixto (rosa, verde y cian).
blender -b --python tools/blender/env/setas_peq.py [-- seta_peq_a ...]
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib_env import *

SHAPES = {
    #           cara inferior (r,z)            borde / parte superior
    'dome': [(0.22, 0.32), (1.0, -0.02), (0.78, 0.62), (0.0, 0.95)],
    'cone': [(0.20, 0.30), (1.0, -0.05), (0.62, 0.72), (0.0, 1.45)],
    'flat': [(0.20, 0.22), (1.0, 0.00), (0.66, 0.30), (0.0, 0.44)],
    'bell': [(0.30, 0.65), (1.0, -0.10), (0.84, 0.72), (0.42, 1.30), (0.0, 1.45)],
}


def tiny(mb, pos, h, rc, shape, m_cap, m_stem, m_under, seed, lean=(0.0, 0.0), seg=7,
         stem_r=None, droop=0.0, spots=None):
    """Una setita: pie (tubo de 5 lados) + sombrero. droop>0 inclina el sombrero hacia abajo
    (campanillas). spots=(material, fracción) pinta motas en caras del sombrero."""
    rng = random.Random(seed)
    x, y = pos[0], pos[1]
    lx, ly = lean
    sr = stem_r or rc * 0.22
    path = [Vector((x, y, -0.03)), Vector((x + lx * 0.25, y + ly * 0.25, h * 0.5)),
            Vector((x + lx, y + ly, h))]
    mb.add(tube(path, [sr * 1.3, sr * 1.0, sr * 0.9], 5), m_stem)
    T = ((path[-1] - path[-2]).normalized() * 0.55 + UP * 0.45).normalized()
    if droop:
        side = Vector((lx, ly, 0)).normalized() if (lx or ly) else Vector((1, 0, 0))
        T = (T + side * droop - Vector((0, 0, droop * 0.6))).normalized()
    prof = [(r * rc, z * rc) for r, z in SHAPES[shape]]
    wob = [rng.uniform(0.9, 1.1) for _ in range(seg)]

    def fn(th, i, j, r, z):
        k = wob[j]
        return Vector((r * k * math.cos(th), r * k * math.sin(th), z + (0.06 * rc * math.sin(3 * th + seed) if i == 1 else 0)))
    g = lathe(prof, seg, fn, phase=rng.uniform(0, 1))
    nu = seg  # primera banda = cara inferior
    fm = []
    for k in range(len(g.f)):
        if k < nu:
            fm.append(m_under)
        else:
            fm.append(m_cap)
    g.fm = fm
    top = path[-1] - T * rc * 0.18
    cf = frame_at(top, T, rng.uniform(0, TAU))
    mb.add(g, None, cf)
    if spots:  # motas: piramidillas achatadas sobre el sombrero
        capw = g.copy().xf(cf)
        for c, n in scatter(capw, spots[1], rng, lambda c, n: n.dot(T) > 0.35, rc * 0.35):
            s = rc * rng.uniform(0.16, 0.24)
            pyr = Geo([(s, 0, 0), (-s * 0.5, s * 0.87, 0), (-s * 0.5, -s * 0.87, 0), (0, 0, s * 0.45)],
                      [(0, 1, 3), (1, 2, 3), (2, 0, 3)])
            mb.add(pyr, spots[0], frame_at(c - n * s * 0.1, n, rng.uniform(0, TAU)))


def build_cluster(name, specs, m_cap, m_stem, m_under, shape, seed, seg=7, droop=0.0, spots=None):
    mb = MB()
    for k, sp in enumerate(specs):
        x, y, h, rc = sp[:4]
        lean = sp[4] if len(sp) > 4 else (x * 0.35, y * 0.35)
        mc = m_cap[k % len(m_cap)] if isinstance(m_cap, list) else m_cap
        sh = shape[k % len(shape)] if isinstance(shape, list) else shape
        tiny(mb, (x, y), h, rc, sh, mc, m_stem, m_under, seed + k * 7, lean, seg, droop=droop, spots=spots)
    mb.build(name)
    return mb


def build_a():
    build_cluster('seta_peq_a', [(0.0, 0.0, 0.30, 0.10), (0.11, 0.05, 0.20, 0.075), (-0.08, 0.09, 0.16, 0.06),
                                 (0.05, -0.10, 0.12, 0.05), (-0.12, -0.05, 0.22, 0.07)],
                  mat('glow_pink', strength=3.5), mat('mushroom_stem', '#B9A8C8'),
                  mat('mushroom_stem.laminas', '#D98BC4'), 'dome', 1)


def build_b():
    build_cluster('seta_peq_b', [(0.0, 0.0, 0.46, 0.05), (0.06, 0.04, 0.36, 0.045), (-0.05, 0.05, 0.30, 0.04),
                                 (0.03, -0.07, 0.24, 0.035), (-0.07, -0.04, 0.40, 0.045)],
                  mat('glow_green', strength=3.0), mat('mushroom_stem', '#A9B89A'),
                  mat('mushroom_stem.laminas', '#C8E39A'), 'cone', 2, seg=6)


def build_c():
    build_cluster('seta_peq_c', [(0.0, 0.0, 0.26, 0.12, (0.02, 0.0)), (0.14, 0.06, 0.18, 0.09, (0.04, 0.02)),
                                 (-0.10, 0.10, 0.14, 0.07, (-0.03, 0.03)), (0.02, -0.13, 0.10, 0.06, (0.0, -0.03))],
                  mat('mushroom_cap', '#2D4FC2', rough=0.4), mat('mushroom_stem', '#98AECB'),
                  mat('glow_cyan', strength=3.5), 'flat', 3, seg=8)


def build_d():
    build_cluster('seta_peq_d', [(0.0, 0.0, 0.34, 0.14), (0.16, -0.06, 0.20, 0.10), (-0.12, 0.08, 0.13, 0.08)],
                  mat('mushroom_cap', '#B3192B', rough=0.38), mat('mushroom_stem', '#C2B59E'),
                  mat('mushroom_stem.laminas', '#C4B092'), 'dome', 4, seg=8,
                  spots=(mat('mushroom_cap.motas', '#E8E0D2'), 5))


def build_e():
    build_cluster('seta_peq_e', [(0.0, 0.0, 0.40, 0.07, (0.05, 0.02)), (0.09, 0.05, 0.30, 0.06, (0.08, 0.05)),
                                 (-0.08, 0.04, 0.24, 0.055, (-0.07, 0.03)), (0.02, -0.09, 0.18, 0.05, (0.02, -0.07))],
                  mat('glow_cyan', strength=3.0), mat('mushroom_stem', '#93A6C4'),
                  mat('mushroom_stem.laminas', '#5C7FB8'), 'bell', 5, seg=7, droop=0.35)


def build_f():
    build_cluster('seta_peq_f', [(0.0, 0.0, 0.28, 0.09), (0.12, 0.04, 0.38, 0.05), (-0.10, 0.06, 0.18, 0.09),
                                 (0.04, -0.10, 0.14, 0.06)],
                  [mat('glow_pink', strength=3.5), mat('glow_green', strength=3.0), mat('glow_cyan', strength=3.5)],
                  mat('mushroom_stem', '#B0A6C0'), mat('mushroom_stem.laminas', '#C9B6D6'),
                  ['dome', 'cone', 'flat'], 6, seg=7)


run({'seta_peq_a': build_a, 'seta_peq_b': build_b, 'seta_peq_c': build_c,
     'seta_peq_d': build_d, 'seta_peq_e': build_e, 'seta_peq_f': build_f}, NATURE)
