# -*- coding: utf-8 -*-
"""
Nerea la Bruja (1,7 m; unos 2,05 m con el sombrero). Bruja joven de la cienaga.
Genera:
  assets/models/characters/bruja.glb        (skinneada; varita 'weapon' en hand.R)
  assets/models/characters/fp_bruja.glb     (primera persona: arm_L, arm_R, weapon = varita)
  assets/models/weapons/varita_bruja.glb    (origen en la empunadura, punta hacia +Z)
  assets/models/weapons/escoba_bruja.glb    (origen en el asiento; punta del mango hacia +Z, cepillo hacia -Z;
                                             el farolito cuelga hacia -Y. Para volar: rotar +90 grados en X,
                                             asi el mango mira al frente (-Y) y el farol cuelga hacia abajo)
Uso: blender -b --python tools/blender/characters/bruja.py [-- review]
Huesos opcionales: hat.1-hat.3 (sombrero, desde head), hair.1-hair.3 (trenza, desde head).
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import lib_char as L
from lib_char import (U, Sub, Inter, Shell, Displace, Xform, Sphere, Ellipsoid, RoundCone, Capsule, Box,
                      Torus, CappedCone, Cylinder, Tube, Custom, Inflate, Plane, sym, rot, fbm, bezier)

ID = 'bruja'
BLUSH = [(0.05, -0.075, 1.49, 0.03), (-0.05, -0.075, 1.49, 0.03), (0.0, -0.105, 1.505, 0.02)]


def materials():
    M = {}
    M['hat'] = L.mat('cloth_main', '#1f3a4c', rough=0.8, tex='felt', bump=0.4)
    M['dress'] = L.mat('cloth_main.001', '#4c6a2b', rough=0.8, tex='patches', patch_color='#3c5a30',
                       patch_scale=4.5, patch_amount=0.7, stitch_color='#c9b98a', weave=170.0)
    M['violet'] = L.mat('cloth_alt', '#4a2a6a', rough=0.75, tex='patches', patch_color='#5a2f58',
                        patch_scale=4.0, patch_amount=0.78, stitch_color='#b8a8d8', weave=170.0)
    M['stock'] = L.mat('cloth_trim', '#7a55a0', rough=0.75, tex='stripes', stripe_color='#1d1630', stripe_scale=14.0)
    M['skin'] = L.mat('skin', '#ecc9b1', rough=0.5, tex='skin', blush=BLUSH, blush_color='#e3897a', blush_amt=0.55,
                      freckles=1, freckle_color='#9a5a3c')
    M['hair'] = L.mat('hair', '#1e4a37', rough=0.55, tex='hair', strand_scale=90.0, strand_dir='X', bump=0.7)
    M['leather'] = L.mat('leather', '#2b201b', rough=0.55, tex='leather')
    M['belt'] = L.mat('leather.001', '#5b3a26', rough=0.55, tex='leather')
    M['metal'] = L.mat('metal', '#b59a5e', rough=0.35, metal=0.85, tex='metal', edge_wear=0.4)
    M['frog'] = L.mat('crystal', '#3fbf6a', rough=0.15, spec=0.8)
    M['eye'] = L.mat('eye', '#0d1a14', rough=0.08, spec=0.9)
    M['green'] = L.glow('glow_green', '#B6FF4A', 4.0)
    M['wood'] = L.mat('wood', '#4b3322', rough=0.75, tex='wood', grain_axis='Z', bump=0.6)
    M['twig'] = L.mat('wood.001', '#8a6a3e', rough=0.85, tex='wood', grain_axis='Z', bump=0.5)
    M['warm'] = L.glow('glow_warm', '#FFC25A', 5.0)
    return M


# ---------------------------------------------------------------------------
# Esqueleto
# ---------------------------------------------------------------------------
A40 = math.radians(40)
SH = np.array([0.148, 0.012, 1.34])
ARM = np.array([math.sin(A40), 0.0, -math.cos(A40)])
ELB = SH + ARM * 0.255
WRI = ELB + ARM * 0.235
TIP = WRI + ARM * 0.15
J = dict(hips=(0, 0.0, 0.92), spine=(0, 0.0, 1.04), chest=(0, 0.0, 1.2), neck=(0, 0.01, 1.37),
         head=(0, 0.0, 1.43), head_top=(0, 0.0, 1.64),
         shoulder_L=tuple(SH), elbow_L=tuple(ELB), wrist_L=tuple(WRI), hand_tip_L=tuple(TIP),
         hip_L=(0.082, 0.0, 0.88), knee_L=(0.088, -0.012, 0.48), ankle_L=(0.09, 0.0, 0.085), toe_L=(0.092, -0.16, 0.02))
HAT_PTS = [(0, 0.015, 1.68), (0, 0.03, 1.83), (0.02, 0.07, 1.96), (0.16, 0.19, 2.01)]
HAIR_PTS = [(0, 0.09, 1.44), (0, 0.13, 1.25), (0, 0.15, 1.06), (0, 0.155, 0.86)]
CORE = ['hips', 'spine', 'chest', 'neck', 'head', 'upper_arm.L', 'lower_arm.L', 'upper_arm.R', 'lower_arm.R']
WAND_AXIS = np.array([-0.15, -0.55, 1.0]); WAND_AXIS /= np.linalg.norm(WAND_AXIS)
HEAD_C = np.array([0, 0.0, 1.525])


# ---------------------------------------------------------------------------
# Cabeza, pelo y sombrero
# ---------------------------------------------------------------------------
def head_sdf():
    skull = Ellipsoid(HEAD_C, (0.094, 0.1, 0.108))
    face = Ellipsoid((0, -0.03, 1.48), (0.072, 0.07, 0.07))
    chin = Ellipsoid((0, -0.055, 1.432), (0.03, 0.028, 0.026))
    nose = RoundCone((0, -0.092, 1.515), (0, -0.118, 1.5), 0.016, 0.007)
    cheeks = sym(Ellipsoid((0.045, -0.07, 1.485), (0.024, 0.016, 0.018)))
    ears = sym(RoundCone((0.085, 0.0, 1.5), (0.135, 0.03, 1.56), 0.022, 0.004))
    neck = RoundCone((0, 0.012, 1.33), (0, 0.005, 1.45), 0.037, 0.035)
    h = U(skull, face, k=0.04)
    h = U(h, chin, k=0.025)
    h = U(h, cheeks, k=0.02)
    h = U(h, nose, k=0.012)
    h = U(h, Xform(ears, np.diag([1, 1, 1])), k=0.012)
    h = U(h, neck, k=0.03)
    h = Sub(h, sym(Ellipsoid((0.037, -0.083, 1.525), (0.022, 0.016, 0.027))), 0.008)
    return h


def hair_sdf():
    back = Ellipsoid((0, 0.03, 1.54), (0.104, 0.1, 0.1))
    nape = Ellipsoid((0, 0.065, 1.46), (0.085, 0.06, 0.07))
    bangs = []
    for i, x in enumerate(np.linspace(-0.075, 0.075, 6)):
        bangs.append(Tube([(x * 0.8, -0.06, 1.625), (x, -0.095, 1.6), (x * 1.08, -0.098, 1.565 - 0.01 * (i % 2))],
                          [0.024, 0.016, 0.006]))
    locks = []
    for s in (1, -1):
        locks.append(Tube([(s * 0.088, -0.035, 1.6), (s * 0.1, -0.05, 1.52), (s * 0.092, -0.055, 1.44), (s * 0.075, -0.045, 1.39)],
                          [0.026, 0.024, 0.016, 0.004], k=0.01))
    h = U(back, nape, k=0.03)
    h = U(h, *bangs, k=0.012)
    h = U(h, *locks, k=0.01)
    def strands(P):
        return 0.0025 * (0.5 + 0.5 * np.sin(np.arctan2(P[:, 0], P[:, 1] - 0.02) * 40))
    h = Displace(h, strands, 0.003)
    return Sub(h, Ellipsoid((0, -0.06, 1.5), (0.08, 0.06, 0.1)), 0.01)


def braid_sdf():
    pts = bezier((0, 0.09, 1.45), (0, 0.15, 1.25), (0, 0.15, 1.05), (0, 0.16, 0.86), n=14)
    lobes = []
    for i in range(len(pts) - 1):
        p0, p1 = pts[i], pts[i + 1]
        t = i / (len(pts) - 1)
        r = 0.034 * (1 - t) + 0.02 * t
        d = p1 - p0
        side = 1 if i % 2 == 0 else -1
        c = (p0 + p1) / 2 + np.array([side * r * 0.35, 0, 0])
        lobes.append(Ellipsoid(c, (r * 0.9, r * 0.75, np.linalg.norm(d) * 0.75), rot(y=side * 28)))
    core = Tube(pts, [0.022 * (1 - i / 14) + 0.012 for i in range(15)])
    braid = U(core, *lobes, k=0.008)
    tuft = Tube([(0, 0.16, 0.86), (0.0, 0.165, 0.8), (0.01, 0.16, 0.74)], [0.02, 0.026, 0.004], k=0.01)
    return U(braid, tuft, k=0.01)


def braid_tie():
    return Torus((0, 0.16, 0.865), 0.019, 0.008, rot(x=8))


HAT_BRIM_C = np.array([0, 0.012, 1.628])


def hat_sdf():
    def brim_fn(P):
        x, y, z = P[:, 0], P[:, 1] - HAT_BRIM_C[1], P[:, 2] - HAT_BRIM_C[2]
        r = np.sqrt(x * x + y * y)
        th = np.arctan2(y, x)
        droop = -0.035 * np.clip((r - 0.14) / 0.17, 0, 1) ** 2 * (0.6 + 0.4 * np.sin(th * 3 + 0.7))
        tilt = 0.06 * (y / 0.3)
        dz = np.abs(z - droop - tilt * np.clip(r / 0.3, 0, 1) * 0.5) - 0.007
        dr = r - 0.31 - 0.012 * np.sin(th * 5)
        return np.maximum(dz, dr)
    brim = Custom(brim_fn, (-0.34, -0.34, 1.55), (0.34, 0.36, 1.68))
    crown = Tube([(0, 0.012, 1.63), (0, 0.02, 1.74), (0, 0.03, 1.85), (0.02, 0.065, 1.95), (0.075, 0.125, 2.02),
                  (0.13, 0.17, 2.035), (0.17, 0.2, 2.0)],
                 [0.118, 0.092, 0.058, 0.034, 0.018, 0.009, 0.003], k=0.0)
    def dents(P):
        return 0.004 * np.sin(P[:, 2] * 60 + np.arctan2(P[:, 1], P[:, 0]) * 2) * np.clip((P[:, 2] - 1.66) / 0.1, 0, 1)
    crown = Displace(crown, dents, 0.005)
    return U(brim, crown, k=0.02)


def hat_band_sdf():
    band = Inter(Shell(Tube([(0, 0.012, 1.63), (0, 0.02, 1.74)], [0.118, 0.092]), 0.007),
                 Inter(Plane((0, 0, 1), 1.695), Plane((0, 0, -1), -1.638)), 0.002)
    buckle = Box((0, -0.104, 1.665), (0.024, 0.006, 0.022), 0.004, rot(x=-12))
    hole = Box((0, -0.107, 1.665), (0.014, 0.01, 0.012), 0.002, rot(x=-12))
    return band, Sub(buckle, hole)


# ---------------------------------------------------------------------------
# Vestido por capas
# ---------------------------------------------------------------------------
def hem_petals(z0, amp, n, phase=0.0):
    def fn(P):
        th = np.arctan2(P[:, 1], P[:, 0])
        saw = np.abs(((th * n / (2 * math.pi) + phase) % 1.0) - 0.5) * 2.0
        return z0 + amp * saw ** 1.5 + 0.01 * fbm(P, 9.0, 2, 3) - P[:, 2]
    return fn


def skirt_folds(n=12, amp=0.016, z0=0.98, z1=0.45, seed=2):
    def fn(P):
        a = np.clip((z0 - P[:, 2]) / (z0 - z1), 0, 1) * amp
        th = np.arctan2(P[:, 1], P[:, 0])
        return a * (0.5 + 0.5 * np.sin(th * n + 1.3 * np.sin(th * 3) + P[:, 2] * 3)) + 0.003 * fbm(P, 12.0, 2, seed) * a / amp
    return fn


def bodice_sdf():
    chest = Ellipsoid((0, 0.0, 1.21), (0.122, 0.088, 0.16))
    bust = sym(Ellipsoid((0.045, -0.045, 1.22), (0.05, 0.045, 0.045)))
    waist = Ellipsoid((0, 0.0, 1.03), (0.105, 0.08, 0.1))
    shoulders = Capsule((-0.13, 0.012, 1.335), (0.13, 0.012, 1.335), 0.045)
    b = U(chest, waist, shoulders, k=0.06)
    b = U(b, bust, k=0.03)
    collar = Torus((0, 0.01, 1.355), 0.055, 0.014, rot(x=-8))
    b = U(b, collar, k=0.01)
    return Sub(b, Plane((0, 0, 1), 0.96), 0.004)


def lacing_sdf():
    out = []
    for i in range(4):
        z = 1.17 - i * 0.045
        out.append(Capsule((-0.018, -0.083 + i * 0.002, z), (0.018, -0.083 + i * 0.002, z - 0.03), 0.0035))
        out.append(Capsule((0.018, -0.083 + i * 0.002, z), (-0.018, -0.083 + i * 0.002, z - 0.03), 0.0035))
    return U(*out)


SKIRT_OVER = Displace(Xform(CappedCone((0, 0, 1.0), (0, 0, 0.45), 0.11, 0.3, 0.008), np.diag([1, 0.85, 1])),
                      skirt_folds(), 0.02)
SKIRT_UNDER = Displace(Xform(CappedCone((0, 0, 0.98), (0, 0, 0.32), 0.105, 0.33, 0.008), np.diag([1, 0.85, 1])),
                       skirt_folds(n=15, amp=0.02, seed=5), 0.025)


def overskirt_sdf():
    return Sub(SKIRT_OVER, Custom(hem_petals(0.5, 0.11, 9), (-0.5, -0.5, 0.3), (0.5, 0.5, 0.75)), 0.004)


def underskirt_sdf():
    def ragged(P):
        th = np.arctan2(P[:, 1], P[:, 0])
        return 0.39 + 0.05 * np.abs(np.sin(th * 7 + 0.4)) + 0.03 * fbm(P, 14.0, 2, 8) - P[:, 2]
    return Sub(SKIRT_UNDER, Custom(ragged, (-0.5, -0.5, 0.2), (0.5, 0.5, 0.6)), 0.004)


def sleeves_sdf():
    out = []
    for s in (1, -1):
        m = np.array([s, 1, 1])
        sh, el, wr, a = SH * m, ELB * m, WRI * m, ARM * m
        puff = Ellipsoid(sh + a * 0.03 + np.array([s * 0.01, 0, 0.01]), (0.06, 0.06, 0.055), rot(y=-s * 40))
        tube = Tube([sh, el, wr - a * 0.02], [0.045, 0.038, 0.04])
        # punno de bruja: campana con pico colgante
        bell = RoundCone(wr - a * 0.06, wr + a * 0.04 + np.array([0, 0, -0.03]), 0.045, 0.075)
        drop = RoundCone(wr - a * 0.02, wr + a * 0.02 + np.array([0, 0.0, -0.16]), 0.05, 0.004)
        drop = Xform(drop, np.diag([1, 0.5, 1]), (0, (wr[1]) * 0.5, 0))
        sl = U(tube, puff, k=0.02)
        sl = U(sl, bell, drop, k=0.02)
        cut = Plane(-a, -float(np.dot(a, wr + a * 0.04)))
        sl = Sub(sl, cut, 0.005)
        sl = Sub(sl, RoundCone(wr - a * 0.05, wr + a * 0.2, 0.033, 0.065), 0.006)
        out.append(sl)
    return U(*out)


def stockings_sdf():
    out = []
    for s in (1, -1):
        out.append(Tube([(s * 0.078, 0.0, 0.86), (s * 0.086, -0.005, 0.62), (s * 0.088, -0.012, 0.48), (s * 0.09, 0.004, 0.32),
                         (s * 0.09, 0.0, 0.1)], [0.062, 0.052, 0.042, 0.046, 0.032], k=0.02))
    return U(*out)


def boots_sdf():
    out = []
    for s in (1, -1):
        x = 0.09 * s
        shaft = CappedCone((x, 0.003, 0.08), (x, 0.004, 0.28), 0.042, 0.05, 0.008)
        foot = Tube([(x, 0.01, 0.07), (x, -0.04, 0.035), (x, -0.12, 0.03), (x * 1.04, -0.19, 0.04), (x * 1.06, -0.235, 0.075),
                     (x * 1.04, -0.245, 0.105)], [0.044, 0.042, 0.032, 0.018, 0.008, 0.003], k=0.02)
        heel = Box((x, 0.02, 0.025), (0.026, 0.024, 0.025), 0.01)
        cuff = Inter(Shell(CappedCone((x, 0.003, 0.24), (x, 0.004, 0.31), 0.05, 0.06, 0.004), 0.006),
                     Plane((0, 0, -1), -0.25))
        out.append(U(U(shaft, foot, heel, k=0.02), cuff, k=0.004))
    return Sub(U(*out), Plane((0, 0, 1), 0.0))


def belt_sdf():
    belt = Xform(Torus((0, 0, 0), 0.105, 0.012), np.diag([1, 0.82, 1.3]), (0, 0.0, 0.975))
    buckle = Box((0, -0.088, 0.975), (0.022, 0.007, 0.02), 0.005, rot(x=-6))
    hole = Box((0, -0.092, 0.975), (0.012, 0.01, 0.01), 0.002)
    return belt, Sub(buckle, hole)


VIALS = [((0.09, -0.06, 0.92), 1.0), ((0.115, -0.0, 0.915), 0.85), ((0.1, 0.055, 0.925), 0.75)]


def frog_sdf(c, s=1.0):
    c = np.array(c)
    body = Ellipsoid(c, (0.018 * s, 0.009 * s, 0.014 * s))
    eyes = sym(Sphere((0.009 * s, -0.004 * s, 0.011 * s), 0.0055 * s))
    legs = sym(Ellipsoid((0.016 * s, 0.0, -0.008 * s), (0.008 * s, 0.006 * s, 0.006 * s), rot(z=-30)))
    f = U(body, Xform(eyes, None, c), Xform(legs, None, c), k=0.004)
    return f


# ---------------------------------------------------------------------------
# Varita y escoba (locales)
# ---------------------------------------------------------------------------
def wand_sdfs():
    """Varita: empunadura en el origen, punta hacia +Z (unos 0,34 m)."""
    strands = []
    for k in range(2):
        pts = []
        for i in range(16):
            t = i / 15
            z = -0.07 + t * 0.33
            r = 0.0055 * (1 - t) + 0.0012
            a = k * math.pi + t * 7.0
            pts.append((r * math.cos(a), r * math.sin(a), z))
        strands.append(Tube(pts, [0.0068 * (1 - i / 15) + 0.0028 for i in range(16)]))
    knob = Ellipsoid((0, 0, -0.075), (0.011, 0.011, 0.014))
    grip = Tube([(0, 0, -0.065), (0, 0, 0.04)], [0.0105, 0.0095])
    wood = U(U(*strands, k=0.004), knob, grip, k=0.006)
    wraps = U(*[Torus((0, 0, z), 0.0103, 0.0016) for z in np.linspace(-0.055, 0.03, 7)])
    tip = Sphere((0, 0, 0.268), 0.0075)
    return wood, wraps, tip


def build_wand(M, name='weapon', bake_ident=None):
    if bake_ident:
        L.HI_GROUP = 'wand'
    w, wr, tip = wand_sdfs()
    o1 = L.part(name + '_wood', w, 0.0009, M['wood'], target=520)
    o2 = L.part(name + '_wrap', wr, 0.0008, M['belt'], target=300)
    o3 = L.part(name + '_tip', tip, 0.001, M['green'], target=80)
    o = L.join([o1, o2, o3], name)
    L.merge_materials(o)
    if bake_ident:
        L.HI_GROUP = None
        L.bake_group([o], bake_ident, 'wand', size=512)
    return o


def broom_sdfs():
    """Escoba de 1,6 m: asiento en el origen, punta del mango +Z, cepillo -Z, farol hacia -Y."""
    pts = []
    for i in range(13):
        t = i / 12
        z = 0.78 - t * 1.16
        pts.append((0.018 * math.sin(t * 9.0), 0.014 * math.sin(t * 6.0 + 1.0) - 0.01 * t, z))
    handle = Tube(pts, [0.016 + 0.006 * (i / 12) for i in range(13)])
    knob = U(Ellipsoid((0.0, 0.0, 0.79), (0.02, 0.02, 0.026)), Torus((0, 0, 0.765), 0.017, 0.006), k=0.006)
    curl = Tube([(0.0, 0.0, 0.8), (0.0, 0.02, 0.83), (0.0, 0.045, 0.82), (0.0, 0.05, 0.795)], [0.012, 0.01, 0.008, 0.005])
    wood = U(handle, knob, curl, k=0.01)
    wood = Displace(wood, lambda P: 0.0015 * fbm(P * np.array([1, 1, 0.2]), 90.0, 2, 4), 0.002)
    rng = np.random.default_rng(7)
    twigs = []
    base_z = -0.36
    for i in range(34):
        a = rng.uniform(0, 2 * math.pi); r0 = rng.uniform(0.004, 0.03)
        spread = rng.uniform(0.07, 0.15)
        L_ = rng.uniform(0.42, 0.52)
        p0 = (r0 * math.cos(a), r0 * math.sin(a), base_z + 0.02)
        p1 = (spread * 0.55 * math.cos(a), spread * 0.55 * math.sin(a), base_z - L_ * 0.45)
        p2 = (spread * math.cos(a + 0.2), spread * math.sin(a + 0.2), base_z - L_)
        twigs.append(Tube([p0, p1, p2], [0.0065, 0.0055, 0.0018]))
    bundle = Xform(CappedCone((0, 0, base_z + 0.03), (0, 0, base_z - 0.2), 0.03, 0.07, 0.01), None)
    brush = U(bundle, *twigs, k=0.006)
    bands = U(Torus((0, 0, base_z + 0.01), 0.033, 0.0065), Torus((0, 0, base_z - 0.05), 0.043, 0.0065))
    # farolito colgante (hacia -Y)
    hook = np.array([0.0, -0.0, 0.52])
    lc = hook + np.array([0, -0.15, 0.0])
    chain = U(*[Torus(hook + np.array([0, -0.018 - i * 0.022, 0.0]), 0.008, 0.0022, rot(x=90 * (i % 2), y=90)) for i in range(5)])
    cage = U(Cylinder(lc + np.array([0, 0.035, 0]), lc + np.array([0, 0.045, 0]), 0.03, 0.004),
             Cylinder(lc + np.array([0, -0.045, 0]), lc + np.array([0, -0.035, 0]), 0.03, 0.004),
             *[Capsule(lc + np.array([0.026 * math.cos(a), 0.037, 0.026 * math.sin(a)]),
                       lc + np.array([0.026 * math.cos(a), -0.037, 0.026 * math.sin(a)]), 0.0035)
               for a in np.linspace(0, 2 * math.pi, 5)[:-1]],
             Sphere(lc + np.array([0, 0.052, 0]), 0.009))
    glass = Ellipsoid(lc, (0.022, 0.032, 0.022))
    ring = Torus(hook, 0.022, 0.004, rot(y=90))
    return wood, brush, U(bands, ring, chain, cage), glass


def build_broom(M, name='broom', bake_ident=None):
    if bake_ident:
        L.HI_GROUP = 'broom'
    w, br, met, gl = broom_sdfs()
    o1 = L.part(name + '_wood', w, 0.0028, M['wood'], target=700)
    o2 = L.part(name + '_brush', br, 0.0022, M['twig'], target=1800)
    o3 = L.part(name + '_metal', met, 0.0015, M['metal'], target=700)
    o4 = L.part(name + '_glass', gl, 0.002, M['warm'], target=100)
    o = L.join([o1, o2, o3, o4], name)
    L.merge_materials(o)
    if bake_ident:
        L.HI_GROUP = None
        L.bake_group([o], bake_ident, 'broom', size=1024)
    return o


# ---------------------------------------------------------------------------
# Personaje
# ---------------------------------------------------------------------------
def build_character(M):
    L.HI_GROUP = 'body'
    head = L.part('head', head_sdf(), 0.0028, M['skin'], target=1700)
    hair = L.part('hair', hair_sdf(), 0.003, M['hair'], target=1300)
    braid = L.part('braid', braid_sdf(), 0.003, M['hair'], target=900)
    tie = L.part('tie', braid_tie(), 0.002, M['violet'], target=120)
    hat = L.part('hat', hat_sdf(), 0.0035, M['hat'], target=1500)
    hb, hk = hat_band_sdf()
    band = L.part('hat_band', hb, 0.0025, M['violet'], target=300)
    hbk = L.part('hat_buckle', hk, 0.0015, M['metal'], target=100)
    bod = L.part('bodice', bodice_sdf(), 0.004, M['dress'], target=1200)
    lace = L.part('lacing', lacing_sdf(), 0.0015, M['belt'], target=250)
    over = L.part('overskirt', overskirt_sdf(), 0.0045, M['dress'], target=1300)
    under = L.part('underskirt', underskirt_sdf(), 0.0045, M['violet'], target=1100)
    slv = L.part('sleeves', sleeves_sdf(), 0.0035, M['violet'], target=1200)
    stock = L.part('stockings', stockings_sdf(), 0.004, M['stock'], target=600)
    boots = L.part('boots', boots_sdf(), 0.003, M['leather'], target=900)
    bs, bk = belt_sdf()
    belt = L.part('belt', bs, 0.0025, M['belt'], target=350)
    buckle = L.part('buckle', bk, 0.0015, M['metal'], target=100)
    vials = []
    for i, (c, sc) in enumerate(VIALS):
        c = np.array(c)
        g = U(Ellipsoid(c, (0.018 * sc, 0.018 * sc, 0.026 * sc)), RoundCone(c, c + np.array([0, 0, 0.04 * sc]), 0.008 * sc, 0.007 * sc), k=0.006)
        vials.append(L.part('vial%d' % i, g, 0.0015, M['green'], target=100))
        vials.append(L.prim_cyl('cork%d' % i, c + np.array([0, 0, 0.034 * sc]), c + np.array([0, 0, 0.05 * sc]),
                                0.008 * sc, 0.0095 * sc, M['twig'], seg=8))
    frog = L.part('frog', frog_sdf((0, -0.082, 1.305), 1.0), 0.0012, M['frog'], target=250)
    lh, _, _ = L.hand_sdf(WRI, ARM, (-0.766, 0, -0.643), (0, -1, 0), 0.155, curl=0.4, thumb_curl=0.2, spread=1.3)
    wr = WRI * np.array([-1, 1, 1]); a = ARM * np.array([-1, 1, 1])
    rh, grip, _ = L.grip_hand(wr, a, WAND_AXIS, 0.155, bend=0.55)
    hl = L.part('hand_L', lh, 0.0025, M['skin'], target=550)
    hr = L.part('hand_R', rh, 0.0025, M['skin'], target=550)
    L.HI_GROUP = None

    extra = L.chain('hat', HAT_PTS, 'head') + L.chain('hair', HAIR_PTS, 'head')
    arm = L.build_armature(L.humanoid(dict(J), extra))

    L.weight_auto(head, arm, ['neck', 'head', 'chest'])
    for o in (hair, hbk):
        L.weight_rigid(o, arm, 'head')
    L.weight_chain(hat, arm, 'head', ['hat.1', 'hat.2', 'hat.3'], root_pad=0.05)
    L.weight_transfer(hat, band, arm)
    L.weight_chain(braid, arm, 'head', ['hair.1', 'hair.2', 'hair.3'], root_pad=0.03)
    L.weight_transfer(braid, tie, arm)
    L.weight_auto(bod, arm, CORE)
    L.smooth_weights(bod, 2, 0.5)
    L.weight_auto(slv, arm, CORE + ['hand.L', 'hand.R'])
    L.smooth_weights(slv, 2, 0.5)
    sfn, sb = L.skirt_fn(0.95, 0.35, x_blend=0.05)
    for o in (over, under):
        L.weight_fn(o, arm, sfn, sb)
    for o in (lace, frog):
        L.weight_transfer(bod, o, arm)
    for o in (belt, buckle, *vials):
        L.weight_transfer(over, o, arm)
    L.weight_auto(stock, arm, ['hips', 'upper_leg.L', 'lower_leg.L', 'upper_leg.R', 'lower_leg.R'])
    L.smooth_weights(stock, 2, 0.5)
    L.weight_auto(boots, arm, ['lower_leg.L', 'foot.L', 'lower_leg.R', 'foot.R'])
    L.weight_auto(hl, arm, ['lower_arm.L', 'hand.L'])
    L.weight_auto(hr, arm, ['lower_arm.R', 'hand.R'])

    body = L.join([head, hair, braid, tie, hat, band, hbk, bod, lace, over, under, slv, stock, boots, belt, buckle,
                   *vials, frog, hl, hr], ID)
    L.merge_materials(body)
    L.normalize_weights(body)
    L.validate(body)
    L.bake_group([body], ID, 'body', size=1024)

    eyes = []
    for s, nm in ((1, 'eye.L'), (-1, 'eye.R')):
        e = L.prim_sphere(nm, (s * 0.037, -0.083, 1.525), 0.017, M['eye'], seg=14, rings=10, scale=(1.0, 0.55, 1.3))
        L.parent_bone(e, arm, 'head')
        eyes.append(e)
    wand = build_wand(M, bake_ident='varita')
    L.place(wand, grip, WAND_AXIS, up_hint=(0, -1, 0))
    L.parent_bone(wand, arm, 'hand.R')
    return arm, body, eyes + [wand]


def build_fp(M):
    objs = []
    L.HI_GROUP = 'fp'
    for sd in ('L', 'R'):
        if sd == 'R':
            wrist = np.array([0.19, 0.4, -0.22]); elbow = wrist + np.array([0.07, -0.33, -0.14])
        else:
            wrist = np.array([-0.22, 0.37, -0.26]); elbow = wrist + np.array([-0.08, -0.32, -0.14])
        a = (wrist - elbow) / np.linalg.norm(wrist - elbow)
        tube = Tube([elbow - a * 0.15, elbow, wrist - a * 0.02], [0.045, 0.042, 0.04])
        bell = RoundCone(wrist - a * 0.06, wrist + a * 0.04 + np.array([0, 0, -0.02]), 0.045, 0.072)
        sl = U(tube, bell, k=0.02)
        sl = Sub(sl, Plane(-a, -float(np.dot(a, wrist + a * 0.04))), 0.005)
        sl = Sub(sl, RoundCone(wrist - a * 0.05, wrist + a * 0.2, 0.033, 0.065), 0.006)
        if sd == 'R':
            axis = np.array([0.05, 0.85, 0.5]); axis /= np.linalg.norm(axis)
            hs, grip, _ = L.grip_hand(wrist, a, axis, 0.155, bend=0.6)
            w_grip, w_axis = grip, axis
        else:
            hs, _, _ = L.hand_sdf(wrist, a + np.array([0.2, 0, 0.12]), (0.75, 0.0, 0.6), (0, 0.25, 1.0), 0.155,
                                  curl=0.3, thumb_curl=0.1, spread=1.6)
        o1 = L.part('sleeve_' + sd, sl, 0.0035, M['violet'], target=800)
        o2 = L.part('hand_' + sd, hs, 0.0025, M['skin'], target=900)
        ao = L.join([o1, o2], 'arm_' + sd)
        L.merge_materials(ao)
        L.set_origin(ao, elbow)
        objs.append(ao)
    L.HI_GROUP = None
    L.bake_group(objs, 'fp_' + ID, 'fp', size=1024)
    w = build_wand(M, bake_ident='fp_varita')
    L.place(w, w_grip, w_axis, up_hint=(0, -1, 0))
    objs.append(w)
    return objs


def pose_test(arm):
    L.rotate_bone_world(arm, 'upper_arm.R', (1, 0, 0), -70)
    L.rotate_bone_world(arm, 'lower_arm.R', (1, 0, 0), -35)
    L.rotate_bone_world(arm, 'upper_arm.L', (1, 0, 0), -45)
    L.rotate_bone_world(arm, 'upper_arm.L', (0, 1, 0), -20)
    L.rotate_bone_world(arm, 'upper_leg.L', (1, 0, 0), -40)
    L.rotate_bone_world(arm, 'lower_leg.L', (1, 0, 0), 35)
    L.rotate_bone_world(arm, 'upper_leg.R', (1, 0, 0), 15)
    L.rotate_bone_world(arm, 'chest', (0, 0, 1), 15)
    L.rotate_bone_world(arm, 'head', (0, 1, 0), 10)
    for i in range(1, 4):
        L.rotate_bone_world(arm, 'hat.%d' % i, (0, 1, 0), -12)
        L.rotate_bone_world(arm, 'hair.%d' % i, (1, 0, 0), 12)


if __name__ == '__main__':
    L.run(ID, materials, build_character,
          [('varita_bruja.glb', lambda M: build_wand(M, bake_ident='varita')),
           ('escoba_bruja.glb', lambda M: build_broom(M, bake_ident='escoba'))],
          build_fp, pose_test, crops=[(1.25, 2.2), (0.0, 0.6)])
