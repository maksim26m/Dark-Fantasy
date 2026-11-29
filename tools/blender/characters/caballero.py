# -*- coding: utf-8 -*-
"""
El Caballero Hueco (2,2 m con el penacho): armadura gotica de cuento, vacia, habitada por una llama.
Genera:
  assets/models/characters/caballero.glb        (skinneado; espada 'weapon' en hand.R, escudo 'shield' en hand.L)
  assets/models/characters/fp_caballero.glb     (primera persona: arm_L con escudo, arm_R, weapon)
  assets/models/weapons/espada_caballero.glb    (origen en la empunadura, hoja hacia +Z)
  assets/models/weapons/escudo_caballero.glb    (origen en el asa, cara hacia -Y, punta superior hacia +Z)
Uso: blender -b --python tools/blender/characters/caballero.py [-- review]
Huesos opcionales: hat.1-hat.2 (penacho, desde head), cape.1-cape.4 (capa, desde chest).
Las placas van casi todas con peso rigido a su hueso (no se estiran); en las juntas hay un relleno
oscuro (metal_dark.001) que se lee como el hueco vacio de la armadura.
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import lib_char as L
from lib_char import (U, Sub, Inter, Shell, Displace, Xform, Sphere, Ellipsoid, RoundCone, Capsule, Box,
                      Torus, CappedCone, Cylinder, Tube, Custom, Inflate, Plane, sym, rot, fbm)

ID = 'caballero'


def materials():
    M = {}
    M['armor'] = L.mat('metal_dark', '#3a3f63', rough=0.38, metal=0.75, tex='metal', rust=0.55,
                       rust_color='#5b3b78', edge_wear=0.8, bump=0.25)
    M['edge'] = L.mat('metal', '#8f97bd', rough=0.3, metal=0.85, tex='metal', edge_wear=0.5, bump=0.2)
    M['moon'] = L.mat('metal.001', '#d8cfa6', rough=0.28, metal=0.9, tex='metal', edge_wear=0.3, bump=0.2)
    M['void'] = L.mat('metal_dark.001', '#121326', rough=0.9, metal=0.0, tex='plain')
    M['cape'] = L.mat('cloth_alt', '#6b1f2e', rough=0.8, tex='fabric', weave=70.0)
    M['plume'] = L.mat('cloth_alt.001', '#8c2638', rough=0.7, tex='hair', strand_dir='Y', strand_scale=45.0, bump=0.7)
    M['leather'] = L.mat('leather', '#3b2a24', rough=0.6, tex='leather')
    M['blade'] = L.mat('metal.002', '#b9c1d9', rough=0.22, metal=0.95, tex='metal', edge_wear=0.3, bump=0.15)
    M['warm'] = L.glow('glow_warm', '#FFC25A', 5.0)
    return M


# ---------------------------------------------------------------------------
# Esqueleto (pose A, frente -Y)
# ---------------------------------------------------------------------------
A40 = math.radians(40)
SH = np.array([0.27, 0.02, 1.62])
ARM = np.array([math.sin(A40), 0.0, -math.cos(A40)])
ELB = SH + ARM * 0.36
WRI = ELB + ARM * 0.32
TIP = WRI + ARM * 0.2
MX = np.array([-1, 1, 1])
HIP = np.array([0.13, 0.0, 1.03]); KNEE = np.array([0.15, -0.02, 0.57]); ANK = np.array([0.16, 0.0, 0.13])
TOE = np.array([0.16, -0.24, 0.035])
J = dict(hips=(0, 0.0, 1.1), spine=(0, 0.0, 1.24), chest=(0, 0.0, 1.42), neck=(0, 0.01, 1.68),
         head=(0, 0.0, 1.75), head_top=(0, 0.0, 2.0),
         shoulder_L=tuple(SH), elbow_L=tuple(ELB), wrist_L=tuple(WRI), hand_tip_L=tuple(TIP),
         hip_L=tuple(HIP), knee_L=tuple(KNEE), ankle_L=tuple(ANK), toe_L=tuple(TOE))
PLUME_PTS = [(0, 0.03, 2.07), (0, 0.1, 2.23), (0, 0.39, 2.0)]
CAPE_PTS = [(0, 0.24, 1.6), (0, 0.29, 1.38), (0, 0.33, 1.16), (0, 0.37, 0.95), (0, 0.41, 0.74)]

SWORD_AXIS = np.array([-0.18, -0.32, -1.0]); SWORD_AXIS /= np.linalg.norm(SWORD_AXIS)


# ---------------------------------------------------------------------------
# Piezas de armadura (SDF)
# ---------------------------------------------------------------------------
def edge_band(base, zone, t=0.012):
    """Filo claro: banda que envuelve el borde de una placa (zona = region cerca del corte)."""
    return Inter(Shell(base, t), zone, 0.003)


def cuirass():
    chest = Ellipsoid((0, 0.0, 1.45), (0.3, 0.235, 0.31))
    belly = Xform(RoundCone((0, 0, 1.42), (0, 0, 1.16), 0.26, 0.2), np.diag([1, 0.82, 1]))
    keel = Capsule((0, -0.228, 1.62), (0, -0.2, 1.2), 0.018)
    body = U(chest, belly, k=0.09)
    body = U(body, keel, k=0.05)
    # escote y sisas
    body = Sub(body, Ellipsoid((0, 0.0, 1.78), (0.17, 0.15, 0.12)), 0.03)
    body = Sub(body, sym(Ellipsoid((0.33, 0.02, 1.6), (0.1, 0.14, 0.14))), 0.03)
    return Sub(body, Plane((0, 0, 1), 1.12), 0.01)


def cuirass_edges():
    base = cuirass()
    zone = Custom(lambda P: np.minimum(np.abs(P[:, 2] - 1.135) - 0.022,
                                       np.abs(np.sqrt((P[:, 0] / 0.17) ** 2 + (P[:, 1] / 0.15) ** 2 + ((P[:, 2] - 1.78) / 0.12) ** 2) - 1.18) * 0.12 - 0.012),
                  (-0.4, -0.35, 1.05), (0.4, 0.35, 1.8))
    return Inter(Shell(base, 0.011), zone, 0.003)


def gorget():
    g1 = Xform(CappedCone((0, 0.01, 1.62), (0, 0.01, 1.71), 0.2, 0.135, 0.02), np.diag([1, 0.92, 1]))
    g2 = Xform(CappedCone((0, 0.01, 1.69), (0, 0.01, 1.77), 0.15, 0.115, 0.02), np.diag([1, 0.92, 1]))
    return U(g1, g2)


def fauld():
    f1 = Xform(CappedCone((0, 0, 1.17), (0, 0, 1.07), 0.215, 0.25, 0.015), np.diag([1, 0.82, 1]))
    f2 = Xform(CappedCone((0, 0, 1.09), (0, 0, 0.99), 0.24, 0.275, 0.015), np.diag([1, 0.82, 1]))
    return U(f1, f2)


def tassets(side):
    s = 1 if side == 'L' else -1
    out = []
    for i, (z, w) in enumerate([(0.95, 0.105), (0.865, 0.1)]):
        c = np.array([s * 0.14, -0.15 + i * 0.005, z])
        out.append(Box(c, (w, 0.022, 0.06), 0.018, rot(x=-12, y=s * 8, z=s * -14)))
    return U(*out)


def pauldron(side):
    s = 1 if side == 'L' else -1
    c = np.array([s * 0.31, 0.02, 1.65])
    caps = []
    for i, (dz, r, cut) in enumerate([(0.0, (0.2, 0.21, 0.17), 1.585), (-0.065, (0.215, 0.22, 0.15), 1.52),
                                       (-0.125, (0.215, 0.215, 0.13), 1.46)]):
        e = Ellipsoid(c + np.array([s * 0.02 * i, 0, dz]), r, rot(y=-s * 18))
        n = np.array([-s * 0.32, 0, 1.0]); n /= np.linalg.norm(n)
        h = float(np.dot(n, np.array([s * 0.31, 0, cut])))
        caps.append(Sub(e, Plane(n, h), 0.006))
    flange = Torus(c + np.array([-s * 0.035, 0, 0.13]), 0.1, 0.014, rot(y=-s * 70))
    flange = Inter(flange, Plane((0, 0, -1), -1.74))
    return U(*caps, k=0.0), flange, caps


def pauldron_edges(side):
    s = 1 if side == 'L' else -1
    _, _, caps = pauldron(side)
    bands = []
    for i, cut in enumerate([1.585, 1.52, 1.46]):
        n = np.array([-s * 0.32, 0, 1.0]); n /= np.linalg.norm(n)
        h = float(np.dot(n, np.array([s * 0.31, 0, cut])))
        zone = Inter(Plane(-n, -(h - 0.0)), Plane(n, h + 0.03))
        bands.append(Inter(Shell(Inflate(caps[i], 0.0), 0.012), zone, 0.003))
    return U(*bands)


def arm_plates(side):
    s = 1 if side == 'L' else -1
    m = np.array([s, 1, 1])
    sh, el, wr, a = SH * m, ELB * m, WRI * m, ARM * m
    rere = RoundCone(sh + a * 0.1, el - a * 0.05, 0.098, 0.088)
    cop = U(Sphere(el, 0.095), Ellipsoid(el + np.array([s * 0.055, 0.03, 0.0]), (0.032, 0.11, 0.095), rot(y=-s * 40)), k=0.02)
    vamb = RoundCone(el + a * 0.06, wr - a * 0.02, 0.085, 0.095)
    cuff = Sub(CappedCone(wr - a * 0.07, wr + a * 0.05, 0.092, 0.125, 0.01), CappedCone(wr - a * 0.02, wr + a * 0.08, 0.07, 0.11), 0.005)
    return rere, cop, vamb, cuff


def leg_plates(side):
    s = 1 if side == 'L' else -1
    m = np.array([s, 1, 1])
    hp, kn, an, toe = HIP * m, KNEE * m, ANK * m, TOE * m
    cuisse = RoundCone(hp + np.array([0, 0, -0.04]), kn + np.array([0, 0, 0.06]), 0.14, 0.105)
    poleyn = U(Sphere(kn + np.array([0, -0.04, 0]), 0.095),
               Ellipsoid(kn + np.array([s * 0.07, -0.01, 0.0]), (0.028, 0.09, 0.1), rot(z=s * 20)), k=0.02)
    greave = Tube([kn + np.array([0, 0, -0.06]), kn + np.array([0, 0.012, -0.2]), an + np.array([0, 0, 0.06])],
                  [0.104, 0.115, 0.088], k=0.02)
    sab = Tube([an + np.array([0, 0.01, 0.0]), an + np.array([0, -0.08, -0.05]), toe + np.array([0, 0.04, 0.01]),
                toe + np.array([0, -0.02, 0.018])], [0.098, 0.085, 0.058, 0.026], k=0.02)
    sab = U(sab, *[Torus(an + np.array([0, -0.06 - 0.055 * i, -0.04 - 0.012 * i]), 0.06 - 0.008 * i, 0.012,
                         rot(x=60 + 8 * i)) for i in range(3)], k=0.008)
    sab = Sub(sab, Plane((0, 0, 1), 0.0))
    return cuisse, poleyn, greave, sab


HS = 1.16  # escala del yelmo (gran yelmo de cuento)


def _hx(n):
    return Xform(n, np.diag([HS, HS, HS]), (0, 0, 1.72 * (1 - HS)))


def helm_shell():
    outer = U(Xform(CappedCone((0, 0, 1.72), (0, 0, 1.96), 0.155, 0.145, 0.05), np.diag([1, 1.06, 1])),
              Ellipsoid((0, 0.0, 1.955), (0.145, 0.153, 0.075)), k=0.04)
    keel = Capsule((0, -0.165, 1.99), (0, -0.167, 1.74), 0.013)
    crest_ridge = Capsule((0, -0.12, 2.02), (0, 0.12, 2.02), 0.012)
    outer = U(outer, keel, crest_ridge, k=0.02)
    hollow = Sub(outer, Xform(CappedCone((0, 0, 1.7), (0, 0, 1.95), 0.138, 0.128, 0.04), np.diag([1, 1.06, 1])))
    return _hx(outer), _hx(hollow)


def helm():
    outer, hollow = helm_shell()
    h = Sub(hollow, U(SLIT_V, SLIT_H), 0.004)
    # respiraderos
    holes = U(*[Cylinder((x, -0.23, z), (x, -0.1, z), 0.0095) for x, z in
                [(0.075, 1.81), (0.104, 1.81), (0.075, 1.782), (0.104, 1.782), (0.089, 1.754)]])
    h = Sub(h, holes, 0.002)
    return Sub(h, Plane((0, 0, 1), 1.715))


def helm_band():
    outer, _ = helm_shell()
    zone = Inter(Plane((0, 0, 1), 1.77), Plane((0, 0, -1), -1.718))
    return Inter(Shell(outer, 0.012), zone, 0.003)


def plume():
    pts = [(0, 0.03, 2.07), (0, 0.04, 2.17), (0, 0.1, 2.235), (0, 0.19, 2.245), (0, 0.28, 2.2), (0, 0.35, 2.11), (0, 0.39, 2.0),
           (0, 0.4, 1.9)]
    rad = [0.03, 0.068, 0.08, 0.075, 0.062, 0.045, 0.026, 0.006]
    p = Tube(pts, rad, k=0.04)
    p = Xform(p, np.diag([0.62, 1, 1]))
    def tufts(P):
        th = np.arctan2(P[:, 2] - 2.08, P[:, 1] - 0.17)
        return 0.006 * (0.5 + 0.5 * np.sin(th * 9 + 2.0 * fbm(P, 12.0, 2, 3))) + 0.006 * fbm(P, 40.0, 2, 5) \
            + 0.004 * (0.5 + 0.5 * np.sin(P[:, 0] * 260))
    p = Displace(p, tufts, 0.014)
    mount = U(Cylinder((0, 0.03, 2.02), (0, 0.03, 2.08), 0.024, 0.005), Sphere((0, 0.03, 2.085), 0.02), k=0.006)
    return p, mount


def flame():
    return Tube([(0, 0.0, 1.79), (0, -0.01, 1.86), (0, -0.0, 1.94), (0, 0.01, 2.01)], [0.065, 0.08, 0.045, 0.004], k=0.03)


def cape_d(P):
    x, z = P[:, 0], P[:, 2]
    saw = np.abs(((x * 7.5 + 0.3) % 1.0) - 0.5) * 2.0
    jag = 0.74 + 0.11 * saw + 0.04 * np.sin(x * 23.0) + 0.03 * fbm(P, 6.0, 2, 4)
    return np.maximum(np.maximum(0.06 - P[:, 1], z - 1.635), jag - z)


CAPE_CONE = Displace(Xform(CappedCone((0, 0.02, 1.66), (0, 0.1, 0.65), 0.255, 0.44), np.diag([1, 0.88, 1])),
                     lambda P: 0.02 * np.clip((1.45 - P[:, 2]) / 0.7, 0, 1) * (0.5 + 0.5 * np.sin(np.arctan2(P[:, 1], P[:, 0]) * 9)),
                     0.025)


def cape():
    sh = Shell(CAPE_CONE, 0.0085)
    c = Inter(sh, Custom(cape_d, (-0.6, 0.0, 0.5), (0.6, 0.7, 1.7)), 0.003)
    holes = U(Ellipsoid((0.12, 0.4, 1.0), (0.035, 0.1, 0.05)), Ellipsoid((-0.16, 0.4, 0.86), (0.025, 0.1, 0.03)))
    return Sub(c, holes, 0.006)


# ---------------------------------------------------------------------------
# Armas
# ---------------------------------------------------------------------------
def sword_sdfs():
    """Local: empunadura en el origen, hoja hacia +Z."""
    def blade_fn(P):
        z = P[:, 2]
        t = np.clip((z - 0.12) / 0.95, 0, 1)
        w = 0.042 * (1 - t * 0.55)
        w = np.where(t > 0.82, w * (1 - (t - 0.82) / 0.18) + 0.0005, w)
        th = 0.0065 * (1 - 0.6 * t)
        dx = np.abs(P[:, 0]) - w
        dy = np.abs(P[:, 1]) - th * np.clip(1 - (np.abs(P[:, 0]) / np.maximum(w, 1e-4)) ** 2 * 0.6, 0.3, 1)
        dz = np.maximum(0.12 - z, z - 1.07)
        return np.maximum(np.maximum(dx * 0.9, dy), dz)
    blade = Custom(blade_fn, (-0.05, -0.012, 0.1), (0.05, 0.012, 1.08))
    fuller = Box((0, 0, 0.48), (0.008, 0.02, 0.34), 0.005)
    blade = Sub(blade, Xform(fuller, np.diag([1, 1, 1]), (0, 0.0, 0.0)), 0.002)
    guard = U(Tube([(-0.17, 0, 0.06), (-0.09, 0, 0.095), (0, 0, 0.105), (0.09, 0, 0.095), (0.17, 0, 0.06)],
                   [0.013, 0.017, 0.022, 0.017, 0.013]),
              Sphere((-0.175, 0, 0.056), 0.021), Sphere((0.175, 0, 0.056), 0.021),
              Ellipsoid((0, 0, 0.11), (0.03, 0.02, 0.035)), k=0.01)
    grip = Tube([(0, 0, -0.12), (0, 0, 0.0), (0, 0, 0.09)], [0.018, 0.021, 0.018])
    pommel = U(Ellipsoid((0, 0, -0.15), (0.034, 0.024, 0.038)), Capsule((0, 0, -0.13), (0, 0, -0.115), 0.016), k=0.008)
    gem = Ellipsoid((0, -0.02, -0.15), (0.013, 0.008, 0.016))
    return blade, guard, grip, pommel, gem


def build_sword(M, name='weapon', bake_ident=None):
    if bake_ident:
        L.HI_GROUP = 'sword'
    blade, guard, grip, pommel, gem = sword_sdfs()
    o1 = L.part(name + '_blade', blade, 0.0025, M['blade'], target=260, sharp=40)
    o2 = L.part(name + '_guard', U(guard, pommel), 0.003, M['armor'], target=420)
    o3 = L.part(name + '_grip', grip, 0.003, M['leather'], target=160)
    o4 = L.part(name + '_gem', gem, 0.002, M['warm'], target=60)
    o = L.join([o1, o2, o3, o4], name)
    L.merge_materials(o)
    if bake_ident:
        L.HI_GROUP = None
        L.bake_group([o], bake_ident, 'sword', size=512)
    return o


SH_R = 0.75; SH_C = 0.44; SH_TOP = 0.36


def shield_outline(P, grow=0.0):
    x, z = P[:, 0], P[:, 2]
    d1 = np.sqrt((x + SH_C) ** 2 + (z - 0.25) ** 2) - SH_R
    d2 = np.sqrt((x - SH_C) ** 2 + (z - 0.25) ** 2) - SH_R
    return np.maximum(np.maximum(d1, d2), z - SH_TOP) - grow


def shield_face_y(x):
    return -0.09 + x * x / (2 * 0.7)   # cara convexa hacia -Y, el asa en y=0


def shield_sdfs():
    """Local: asa en el origen, cara hacia -Y, punta superior hacia +Z."""
    def body_fn(P):
        dy = np.abs(P[:, 1] - shield_face_y(P[:, 0]) - 0.012) - 0.016
        return np.maximum(shield_outline(P), dy)
    body = Custom(body_fn, (-0.33, -0.15, -0.38), (0.33, 0.1, 0.38))
    def rim_fn(P):
        o = shield_outline(P)
        ring = np.abs(o + 0.016) - 0.018
        dy = np.abs(P[:, 1] - shield_face_y(P[:, 0]) - 0.008) - 0.024
        return np.maximum(ring, dy)
    rim = Custom(rim_fn, (-0.35, -0.16, -0.4), (0.35, 0.1, 0.4))
    def moon_fn(P):
        x, z = P[:, 0], P[:, 2] - 0.03
        c1 = np.sqrt(x * x + z * z) - 0.17
        c2 = np.sqrt((x - 0.075) ** 2 + (z - 0.05) ** 2) - 0.14
        d2 = np.maximum(c1, -c2)
        dy = np.abs(P[:, 1] - shield_face_y(P[:, 0]) + 0.008) - 0.012
        return np.maximum(d2, dy)
    moon = Custom(moon_fn, (-0.2, -0.15, -0.17), (0.2, 0.0, 0.23))
    handle = U(Tube([(-0.07, 0.0, 0.0), (-0.07, 0.035, 0.0), (0.07, 0.035, 0.0), (0.07, 0.0, 0.0)], 0.013),
               Box((0, -0.035, 0.0), (0.1, 0.03, 0.025), 0.01))
    strap = Box((0, -0.025, 0.2), (0.11, 0.025, 0.02), 0.008)
    return body, rim, moon, U(handle, strap)


def build_shield(M, name='shield', bake_ident=None):
    if bake_ident:
        L.HI_GROUP = 'shield'
    body, rim, moon, handle = shield_sdfs()
    o1 = L.part(name + '_body', body, 0.004, M['armor'], target=300)
    o2 = L.part(name + '_rim', rim, 0.004, M['edge'], target=300)
    o3 = L.part(name + '_moon', moon, 0.003, M['moon'], target=260)
    o4 = L.part(name + '_handle', handle, 0.004, M['leather'], target=160)
    o = L.join([o1, o2, o3, o4], name)
    L.merge_materials(o)
    if bake_ident:
        L.HI_GROUP = None
        L.bake_group([o], bake_ident, 'shield', size=512)
    return o


# ---------------------------------------------------------------------------
# Personaje
# ---------------------------------------------------------------------------
def build_character(M):
    L.HI_GROUP = 'body'
    P = {}
    P['cuirass'] = L.part('cuirass', cuirass(), 0.006, M['armor'], target=1200)
    P['cuirass_e'] = L.part('cuirass_e', cuirass_edges(), 0.004, M['edge'], target=500)
    P['gorget'] = L.part('gorget', gorget(), 0.005, M['armor'], target=380)
    P['fauld'] = L.part('fauld', fauld(), 0.005, M['armor'], target=550)
    P['helm'] = L.part('helm', helm(), 0.0035, M['armor'], target=1250, regions=[
        (M['warm'], lambda X: U(SLIT_V, SLIT_H).eval(X) < 0.004)])
    P['helm_band'] = L.part('helm_band', helm_band(), 0.004, M['edge'], target=260)
    pl, mount = plume()
    P['plume'] = L.part('plume', pl, 0.005, M['plume'], target=650)
    P['mount'] = L.part('mount', mount, 0.003, M['edge'], target=80)
    P['flame'] = L.part('flame', flame(), 0.005, M['warm'], target=120)
    P['cape'] = L.part('cape', cape(), 0.005, M['cape'], target=1100)
    filler = U(Ellipsoid((0, 0.0, 1.13), (0.2, 0.16, 0.12)), Capsule((0, 0.01, 1.6), (0, 0.01, 1.76), 0.1), k=0.03)
    P['void'] = L.part('void', filler, 0.008, M['void'], target=200)
    for sd in ('L', 'R'):
        s = 1 if sd == 'L' else -1
        pd, fl, _ = pauldron(sd)
        P['paul_' + sd] = L.part('paul_' + sd, U(pd, fl, k=0.012), 0.005, M['armor'], target=520)
        P['paul_e_' + sd] = L.part('paul_e_' + sd, pauldron_edges(sd), 0.004, M['edge'], target=300)
        rere, cop, vamb, cuff = arm_plates(sd)
        P['rere_' + sd] = L.part('rere_' + sd, rere, 0.005, M['armor'], target=150)
        P['cop_' + sd] = L.part('cop_' + sd, cop, 0.004, M['edge'], target=200)
        P['vamb_' + sd] = L.part('vamb_' + sd, vamb, 0.005, M['armor'], target=150)
        P['cuff_' + sd] = L.part('cuff_' + sd, cuff, 0.004, M['edge'], target=220)
        wr = WRI * np.array([s, 1, 1]); a = ARM * np.array([s, 1, 1])
        if sd == 'R':
            hs, grip, _ = L.grip_hand(wr, a, SWORD_AXIS, 0.23, fat=1.25, bend=0.6, k=0.007)
            P['grip_R'] = grip
        else:
            hs, grip, _ = L.grip_hand(wr, a, (0, -1, 0.15), 0.23, fat=1.25, bend=0.4, k=0.007)
            P['grip_L'] = grip
        P['gaunt_' + sd] = L.part('gaunt_' + sd, hs, 0.0045, M['armor'], target=600)
        cu, po, gr, sb = leg_plates(sd)
        P['cuisse_' + sd] = L.part('cuisse_' + sd, cu, 0.005, M['armor'], target=200)
        P['poleyn_' + sd] = L.part('poleyn_' + sd, po, 0.004, M['edge'], target=240)
        P['greave_' + sd] = L.part('greave_' + sd, gr, 0.005, M['armor'], target=260)
        P['sab_' + sd] = L.part('sab_' + sd, sb, 0.004, M['armor'], target=380)
        P['tasset_' + sd] = L.part('tasset_' + sd, tassets(sd), 0.004, M['armor'], target=200)
        knee_fill = Sphere(KNEE * np.array([s, 1, 1]) + np.array([0, 0.02, 0]), 0.07)
        elb_fill = Sphere(ELB * np.array([s, 1, 1]), 0.065)
        P['kfill_' + sd] = L.part('kfill_' + sd, knee_fill, 0.008, M['void'], target=60)
        P['efill_' + sd] = L.part('efill_' + sd, elb_fill, 0.008, M['void'], target=60)
    L.HI_GROUP = None

    extra = L.chain('hat', PLUME_PTS, 'head') + L.chain('cape', CAPE_PTS, 'chest')
    arm = L.build_armature(L.humanoid(dict(J), extra))

    rig = L.weight_rigid
    for k, b in [('cuirass', 'chest'), ('cuirass_e', 'chest'), ('gorget', 'neck'), ('helm', 'head'),
                 ('helm_band', 'head'), ('mount', 'head'), ('flame', 'head')]:
        rig(P[k], arm, b)
    L.weight_fn(P['fauld'], arm, lambda X: np.stack([np.ones(len(X)), np.clip((1.1 - X[:, 2]) / 0.12, 0, 1) * 0.5 * (X[:, 0] > 0),
                                                     np.clip((1.1 - X[:, 2]) / 0.12, 0, 1) * 0.5 * (X[:, 0] <= 0)], 1),
                ['hips', 'upper_leg.L', 'upper_leg.R'])
    L.weight_fn(P['void'], arm, lambda X: np.stack([(X[:, 2] < 1.3) * 1.0, ((X[:, 2] >= 1.3) & (X[:, 2] < 1.66)) * 1.0,
                                                    (X[:, 2] >= 1.66) * 1.0], 1), ['hips', 'chest', 'neck'])
    L.weight_chain(P['plume'], arm, 'head', ['hat.1', 'hat.2'], root_pad=0.02)
    L.weight_chain(P['cape'], arm, 'chest', ['cape.1', 'cape.2', 'cape.3', 'cape.4'], root_pad=0.04)
    for sd in ('L', 'R'):
        rig(P['paul_' + sd], arm, 'upper_arm.' + sd)
        rig(P['paul_e_' + sd], arm, 'upper_arm.' + sd)
        rig(P['rere_' + sd], arm, 'upper_arm.' + sd)
        L.weight_distance(P['cop_' + sd], arm, ['upper_arm.' + sd, 'lower_arm.' + sd], power=2)
        L.weight_distance(P['efill_' + sd], arm, ['upper_arm.' + sd, 'lower_arm.' + sd], power=2)
        rig(P['vamb_' + sd], arm, 'lower_arm.' + sd)
        rig(P['cuff_' + sd], arm, 'lower_arm.' + sd)
        rig(P['gaunt_' + sd], arm, 'hand.' + sd)
        rig(P['cuisse_' + sd], arm, 'upper_leg.' + sd)
        rig(P['tasset_' + sd], arm, 'upper_leg.' + sd)
        L.weight_distance(P['poleyn_' + sd], arm, ['upper_leg.' + sd, 'lower_leg.' + sd], power=2)
        L.weight_distance(P['kfill_' + sd], arm, ['upper_leg.' + sd, 'lower_leg.' + sd], power=2)
        rig(P['greave_' + sd], arm, 'lower_leg.' + sd)
        rig(P['sab_' + sd], arm, 'foot.' + sd)

    meshes = [o for k, o in P.items() if not k.startswith('grip')]
    body = L.join(meshes, ID)
    L.merge_materials(body)
    L.normalize_weights(body)
    L.validate(body)
    L.bake_group([body], ID, 'body', size=1024)

    sword = build_sword(M, bake_ident='espada')
    # la hoja apunta hacia abajo y adelante: +Z local = SWORD_AXIS
    L.place(sword, P['grip_R'], SWORD_AXIS, up_hint=(-1, 0, 0))
    L.parent_bone(sword, arm, 'hand.R')

    shield = build_shield(M, bake_ident='escudo')
    a = ARM.copy()
    up = -a  # la punta de arriba hacia el codo
    face = np.array([0.766, -0.35, 0.643]); face -= up * np.dot(face, up); face /= np.linalg.norm(face)
    L.place(shield, P['grip_L'] + face * 0.0, up, up_hint=face)
    L.parent_bone(shield, arm, 'hand.L')
    return arm, body, [sword, shield]


# ---------------------------------------------------------------------------
# Primera persona (derecha del jugador = +X, mira a +Y)
# ---------------------------------------------------------------------------
def build_fp(M):
    objs = []
    L.HI_GROUP = 'fp'
    for sd in ('L', 'R'):
        if sd == 'R':
            wrist = np.array([0.24, 0.45, -0.3]); elbow = wrist + np.array([0.08, -0.36, -0.16])
        else:
            wrist = np.array([-0.27, 0.42, -0.34]); elbow = wrist + np.array([-0.06, -0.36, -0.12])
        a = (wrist - elbow) / np.linalg.norm(wrist - elbow)
        vamb = RoundCone(elbow - a * 0.12, wrist - a * 0.02, 0.085, 0.095)
        cop = Sphere(elbow, 0.095)
        cuff = Sub(CappedCone(wrist - a * 0.07, wrist + a * 0.05, 0.1, 0.135, 0.01),
                   CappedCone(wrist - a * 0.02, wrist + a * 0.08, 0.08, 0.12), 0.005)
        if sd == 'R':
            axis = np.array([0.05, 0.75, 0.66]); axis /= np.linalg.norm(axis)
            hs, grip, _ = L.grip_hand(wrist, a, axis, 0.24, fat=1.22, bend=0.7, k=0.006)
            sw_grip, sw_axis = grip, axis
        else:
            hs, grip, _ = L.grip_hand(wrist, a, (0.2, 0.1, 1.0), 0.24, fat=1.22, bend=0.5, k=0.006)
            sh_grip = grip
        o1 = L.part('vamb_' + sd, vamb, 0.005, M['armor'], target=300)
        o2 = L.part('cuff_' + sd, U(cuff, cop), 0.004, M['edge'], target=500)
        o3 = L.part('gaunt_' + sd, hs, 0.004, M['armor'], target=1000)
        ao = L.join([o1, o2, o3], 'arm_' + sd)
        L.merge_materials(ao)
        L.set_origin(ao, elbow)
        objs.append(ao)
    L.HI_GROUP = None
    L.bake_group(objs, 'fp_' + ID, 'fp', size=1024)
    # escudo unido al brazo izquierdo (abajo a la izquierda, cara hacia delante)
    sh = build_shield(M, name='fp_shield', bake_ident='fp_escudo')
    L.place(sh, sh_grip, (0.25, 0.25, 1.0), up_hint=(0.35, 1.0, 0.0))
    arm_l = objs[0]
    from mathutils import Matrix
    sh_mw = sh.matrix_world.copy()
    L.bpy.context.view_layer.update()
    sh.data.transform(arm_l.matrix_world.inverted() @ sh_mw)
    sh.matrix_world = arm_l.matrix_world.copy()
    objs[0] = L.join([arm_l, sh], 'arm_L')
    sw = build_sword(M, bake_ident='fp_espada')
    L.place(sw, sw_grip, sw_axis, up_hint=(-1, 0, 0))
    objs.append(sw)
    return objs


def pose_test(arm):
    L.rotate_bone_world(arm, 'upper_arm.R', (1, 0, 0), -70)
    L.rotate_bone_world(arm, 'lower_arm.R', (1, 0, 0), -35)
    L.rotate_bone_world(arm, 'upper_arm.L', (1, 0, 0), -45)
    L.rotate_bone_world(arm, 'upper_arm.L', (0, 1, 0), -20)
    L.rotate_bone_world(arm, 'upper_leg.L', (1, 0, 0), -35)
    L.rotate_bone_world(arm, 'lower_leg.L', (1, 0, 0), 35)
    L.rotate_bone_world(arm, 'upper_leg.R', (1, 0, 0), 15)
    L.rotate_bone_world(arm, 'chest', (0, 0, 1), 15)
    L.rotate_bone_world(arm, 'head', (0, 0, 1), -15)
    for i in range(1, 5):
        L.rotate_bone_world(arm, 'cape.%d' % i, (1, 0, 0), 10)
    L.rotate_bone_world(arm, 'hat.1', (1, 0, 0), 15)


if __name__ == '__main__':
    L.run(ID, materials, build_character,
          [('espada_caballero.glb', lambda M: build_sword(M, bake_ident='espada')),
           ('escudo_caballero.glb', lambda M: build_shield(M, bake_ident='escudo'))],
          build_fp, pose_test, crops=[(1.55, 2.4), (0.0, 0.7)])
