"""Rocas con musgo (materiales `stone` + `plant`, colisión -colonly convexa).
  roca_a..e        : <500 tris (canto, losa, piedra de pie, pareja, montoncito).
  roca_grande_a/b  : peñascos de 4-7 m.
blender -b --python tools/blender/env/rocas.py [-- roca_a ...]
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib_env import *


# Misma receta en 'stone' y 'plant': el borde del musgo lo dibuja la textura (ruidoso), no las caras.
ROCK_TEX = {'moss': 0.7, 'moss_hex': '#28473F'}


def M_stone():
    return mat('stone', '#4A4E72', rough=0.88, tex=ROCK_TEX)


def M_moss():
    return mat('plant', '#2A4A40', rough=0.9, recipe='stone', tex=dict(ROCK_TEX, color='#4A4E72'))


def rock(size, seed, subdiv=3, cuts=8, amp=0.2, freq=1.1, sink=0.12, moss=0.36, moss_noise=0.22,
         terrace=0.0, depth=(0.08, 0.28), zbias=0.0):
    """Roca: bola deformada + planos tallados, base hundida y musgo en lo que mira arriba."""
    rng = random.Random(seed)
    g = blob(1.0, subdiv, amp, freq, seed, octaves=3)
    g.scale(*size)
    # tallado en espacio real: planos anchos, más en los lados que arriba
    for _ in range(int(cuts * 1.4)):
        d = rvec(rng).normalized()
        d.z = d.z * 0.6 + zbias
        d.normalize()
        ext = [p.dot(d) for p in g.v]
        mx, mn = max(ext), min(ext)
        off = mx - (mx - mn) * rng.uniform(*depth)
        g.v = [p - d * (p.dot(d) - off) * 0.92 if p.dot(d) > off else p for p in g.v]
    if terrace:
        g.v = [Vector((p.x, p.y, p.z + terrace * size[2] * math.sin(p.z / size[2] * 9.0 + seed))) for p in g.v]
    zmin = min(p.z for p in g.v)
    g.move(0, 0, -zmin - size[2] * 2 * sink)
    g.v = [Vector((p.x, p.y, max(p.z, -0.12 * size[2]))) for p in g.v]
    ms, mm = M_stone(), M_moss()
    if moss is not None:
        paint(g, ms, mm, lambda c, n: n.z + moss_noise * n3(c, seed, 1.0 / max(size)) > moss and c.z > size[2] * 0.25)
        bulge(g, mm, 0.008 * max(size))
    else:
        g.fm = [ms] * len(g.f)
    return g


def finish(name, parts, sharp=34, res=512):
    """parts: [(geo, matriz)] -> objeto visible + un casco convexo -colonly por pieza grande."""
    CFG['res'] = res
    mb = MB()
    for k, (g, xf) in enumerate(parts):
        mb.add(g, None, xf)
    mb.build(name, sharp=sharp)
    for k, (g, xf) in enumerate(parts):
        gw = g.copy().xf(xf)
        lo, hi = gw.bounds()
        if max(hi - lo) < 0.35:
            continue
        col_hull('%s_%d' % (name, k + 1), [p for p in gw.v if p.z > -0.05], max_points=32, seed=k)


def build_a():   # canto redondeado
    finish('roca_a', [(rock((0.62, 0.5, 0.42), 1, cuts=6, amp=0.16), Mx(rot=(0, 0, 20)))])


def build_b():   # losa inclinada
    finish('roca_b', [(rock((0.95, 0.65, 0.26), 2, cuts=9, amp=0.14, moss=0.36, depth=(0.04, 0.15)),
                       Mx(rot=(6, -8, -15)))])


def build_c():   # piedra de pie, alargada
    finish('roca_c', [(rock((0.42, 0.36, 0.85), 3, cuts=10, amp=0.15, moss=0.4, zbias=0.2), Mx(rot=(4, 7, 0)))])


def build_d():   # pareja de rocas
    finish('roca_d', [(rock((0.55, 0.45, 0.42), 4, subdiv=3, cuts=7), Mx((0.1, 0.05, 0), (0, 0, 10))),
                      (rock((0.26, 0.22, 0.2), 5, subdiv=2, cuts=4, amp=0.12), Mx((-0.62, -0.28, 0), (0, 10, 40)))])


def build_e():   # montoncito de piedras pequeñas
    finish('roca_e', [(rock((0.3, 0.26, 0.22), 6, subdiv=2, cuts=4, amp=0.12), Mx((0, 0, 0))),
                      (rock((0.22, 0.18, 0.16), 7, subdiv=2, cuts=4, amp=0.12), Mx((0.38, 0.12, 0), (0, 0, 50))),
                      (rock((0.18, 0.16, 0.13), 8, subdiv=2, cuts=4, amp=0.12), Mx((-0.2, 0.36, 0), (0, 0, 80))),
                      (rock((0.14, 0.12, 0.1), 9, subdiv=2, cuts=3, amp=0.12, moss=None), Mx((0.12, -0.34, 0)))],
           sharp=40)


def build_grande_a():   # peñasco ancho con repisas
    finish('roca_grande_a', [
        (rock((3.4, 2.6, 2.4), 21, subdiv=4, cuts=16, amp=0.16, moss=0.32, terrace=0.025), Mx(rot=(0, 0, 15))),
        (rock((1.3, 1.1, 1.0), 22, subdiv=3, cuts=8), Mx((2.9, -1.6, 0), (0, 0, 35))),
        (rock((0.7, 0.6, 0.5), 23, subdiv=3, cuts=6), Mx((-2.6, -1.9, 0), (0, 0, 70))),
    ], res=1024)


def build_grande_b():   # peñasco alto, aguja estratificada
    finish('roca_grande_b', [
        (rock((1.9, 1.7, 3.6), 31, subdiv=4, cuts=16, amp=0.14, moss=0.36, terrace=0.035, zbias=0.3,
              depth=(0.04, 0.18)), Mx(rot=(5, -6, 0))),
        (rock((1.4, 1.2, 1.5), 32, subdiv=3, cuts=9), Mx((1.8, 1.0, 0), (0, 0, 20))),
        (rock((0.8, 0.7, 0.6), 33, subdiv=3, cuts=7), Mx((-1.6, -1.2, 0), (0, 0, 60))),
    ], res=1024)


run({'roca_a': build_a, 'roca_b': build_b, 'roca_c': build_c, 'roca_d': build_d, 'roca_e': build_e,
     'roca_grande_a': build_grande_a, 'roca_grande_b': build_grande_b}, NATURE)
