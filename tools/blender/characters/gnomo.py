# -*- coding: utf-8 -*-
"""
Pimpollo el Gnomo (0,7 m, con un gorro del 40 % de su altura). Al estilo de los gnomos de
Rien Poortvliet: tierno, panzudo y con un punto raro (ojillos negros, nariz enorme).
Genera:
  assets/models/characters/gnomo.glb           (skinneado; tirachinas 'weapon' en hand.R)
  assets/models/characters/fp_gnomo.glb        (primera persona: manitas cerca de la camara)
  assets/models/weapons/tirachinas_gnomo.glb   (origen en la empunadura, horquilla hacia +Z)
Uso: blender -b --python tools/blender/characters/gnomo.py [-- review]
Huesos opcionales: hat.1-hat.4 (gorro, desde head), beard.1-beard.2 (barba, desde head).
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import lib_char as L
from lib_char import (U, Sub, Inter, Shell, Displace, Xform, Sphere, Ellipsoid, RoundCone, Capsule, Box,
                      Torus, CappedCone, Cylinder, Tube, Custom, Inflate, Plane, sym, rot, fbm)

ID = 'gnomo'
CHEEKS = [(0.05, -0.075, 0.372, 0.034), (-0.05, -0.075, 0.372, 0.034), (0.0, -0.11, 0.385, 0.036)]


def materials():
    M = {}
    M['hat'] = L.mat('cloth_alt', '#D7263D', rough=0.85, tex='felt', bump=0.5)
    M['tunic'] = L.mat('cloth_main', '#2a48c4', rough=0.75, tex='fabric', weave=260.0, var_scale=12.0)
    M['pants'] = L.mat('cloth_main.001', '#5b4632', rough=0.8, tex='fabric', weave=260.0, var_scale=12.0)
    M['skin'] = L.mat('skin', '#e9b497', rough=0.5, tex='skin', blush=CHEEKS, blush_color='#e0705f')
    M['hair'] = L.mat('hair', '#f1eee6', rough=0.65, tex='hair', strand_scale=160.0, bump=0.8)
    M['leather'] = L.mat('leather', '#3d2a1f', rough=0.55, tex='leather')
    M['belt'] = L.mat('leather.001', '#6b4528', rough=0.55, tex='leather')
    M['metal'] = L.mat('metal', '#c8a860', rough=0.35, metal=0.85, tex='metal', edge_wear=0.4)
    M['eye'] = L.mat('eye', '#120d18', rough=0.12, spec=0.8)
    M['wood'] = L.mat('wood', '#7a5232', rough=0.7, tex='wood', grain_axis='Z', bump=0.5)
    return M


# ---------------------------------------------------------------------------
# Esqueleto
# ---------------------------------------------------------------------------
A40 = math.radians(40)
SH = np.array([0.07, 0.0, 0.29])
ARM = np.array([math.sin(A40), 0.0, -math.cos(A40)])
ELB = SH + ARM * 0.085
WRI = ELB + ARM * 0.075
TIP = WRI + ARM * 0.05
J = dict(hips=(0, 0.0, 0.165), spine=(0, 0.0, 0.205), chest=(0, 0.0, 0.25), neck=(0, -0.005, 0.31),
         head=(0, -0.006, 0.33), head_top=(0, -0.006, 0.45),
         shoulder_L=tuple(SH), elbow_L=tuple(ELB), wrist_L=tuple(WRI), hand_tip_L=tuple(TIP),
         hip_L=(0.04, 0.0, 0.155), knee_L=(0.043, -0.006, 0.09), ankle_L=(0.045, 0.0, 0.035), toe_L=(0.046, -0.07, 0.01))
HAT_PTS = [(0, 0.012, 0.45), (0, 0.019, 0.512), (0, 0.029, 0.575), (0, 0.042, 0.638), (0, 0.062, 0.698)]
BEARD_PTS = [(0, -0.078, 0.355), (0, -0.096, 0.27), (0, -0.08, 0.17)]
CORE = ['hips', 'spine', 'chest', 'neck', 'upper_arm.L', 'lower_arm.L', 'upper_arm.R', 'lower_arm.R',
        'upper_leg.L', 'upper_leg.R']
SLING_AXIS = np.array([0.1, -0.25, 1.0]); SLING_AXIS /= np.linalg.norm(SLING_AXIS)


# ---------------------------------------------------------------------------
# Piezas
# ---------------------------------------------------------------------------
HEAD_C = np.array([0, -0.008, 0.392])
HAT_CUT_N = np.array([0, 0.2, 1.0]) / np.linalg.norm([0, 0.2, 1.0])
HAT_CUT_H = float(np.dot(HAT_CUT_N, [0, -0.09, 0.437]))
EYE_P = np.array([0.032, -0.0815, 0.405])


def head_sdf():
    skull = Ellipsoid(HEAD_C, (0.082, 0.079, 0.084))
    jowls = Ellipsoid(HEAD_C + np.array([0, -0.022, -0.035]), (0.074, 0.062, 0.05))
    nose = U(Sphere((0, -0.106, 0.384), 0.034), Ellipsoid((0, -0.086, 0.401), (0.018, 0.022, 0.022)), k=0.014)
    cheeks = sym(Ellipsoid((0.05, -0.066, 0.373), (0.031, 0.024, 0.026)))
    ears = sym(U(Ellipsoid((0.083, 0.0, 0.395), (0.013, 0.025, 0.031), rot(y=20, z=-15)),
                 Sphere((0.09, 0.008, 0.417), 0.007), k=0.014))
    h = U(skull, jowls, k=0.03)
    h = U(h, cheeks, k=0.016)
    h = U(h, nose, k=0.009)
    h = U(h, ears, k=0.012)
    h = Sub(h, sym(Sphere(EYE_P + np.array([0, 0.002, 0]), 0.012)), 0.006)
    return h


def brows_sdf():
    return sym(Tube([(0.013, -0.086, 0.42), (0.032, -0.086, 0.4245), (0.053, -0.076, 0.423), (0.068, -0.058, 0.416)],
                    [0.006, 0.0095, 0.008, 0.003], k=0.004))


def beard_sdf():
    main = Tube([(0, -0.074, 0.36), (0, -0.093, 0.315), (0, -0.098, 0.265), (0, -0.092, 0.222), (0, -0.083, 0.19),
                 (0, -0.076, 0.168)], [0.05, 0.063, 0.06, 0.046, 0.024, 0.004], k=0.02)
    main = Xform(main, np.diag([1.25, 0.7, 1]), (0, -0.088 * 0.3, 0))
    sides = sym(Tube([(0.073, -0.022, 0.385), (0.075, -0.05, 0.34), (0.055, -0.08, 0.29)], [0.02, 0.028, 0.022], k=0.01))
    stache = sym(Tube([(0.004, -0.11, 0.36), (0.03, -0.108, 0.353), (0.055, -0.094, 0.343), (0.07, -0.076, 0.33)],
                      [0.013, 0.017, 0.013, 0.004], k=0.006))
    back = Inter(Xform(Torus((0, 0, 0), 0.074, 0.024), np.diag([1, 1, 1.25]), (0, 0.006, 0.41)), Plane((0, -1, 0), 0.02))
    b = U(main, sides, k=0.022)
    b = U(b, stache, back, k=0.01)
    def fluff(P):
        locks = 0.5 + 0.5 * np.sin(P[:, 0] * 130 + np.sin(P[:, 2] * 45 + P[:, 0] * 30) * 2.2)
        return 0.0035 * locks - 0.006 * (0.5 + 0.5 * fbm(P, 55.0, 3, 11))
    return Displace(b, fluff, 0.01)


def hat_sdf():
    cone = Tube([(0, 0.012, 0.425), (0, 0.016, 0.48), (0, 0.024, 0.545), (0, 0.034, 0.61), (0, 0.048, 0.66), (0, 0.062, 0.70)],
                [0.094, 0.08, 0.058, 0.036, 0.017, 0.003], k=0.0)
    cone = Xform(cone, np.diag([1.0, 1.05, 1.0]))
    def wrinkle(P):
        a = np.clip((P[:, 2] - 0.45) / 0.2, 0, 1) * np.clip((0.67 - P[:, 2]) / 0.1, 0, 1)
        return 0.0035 * a * np.sin(P[:, 2] * 90 + np.sin(np.arctan2(P[:, 1], P[:, 0]) * 2) * 2)
    cone = Displace(cone, wrinkle, 0.004)
    return Sub(cone, Plane(HAT_CUT_N, HAT_CUT_H), 0.004)


def hat_rim_sdf():
    return Inter(Shell(hat_sdf(), 0.006), Inter(Plane(HAT_CUT_N, HAT_CUT_H + 0.016), Plane(-HAT_CUT_N, -HAT_CUT_H + 0.002)), 0.002)


def tunic_sdf():
    belly = Ellipsoid((0, 0.0, 0.25), (0.083, 0.074, 0.09))
    chest = Ellipsoid((0, 0.004, 0.29), (0.075, 0.06, 0.045))
    shoulders = Capsule((-0.06, 0.0, 0.29), (0.06, 0.0, 0.29), 0.032)
    skirt = Xform(CappedCone((0, 0, 0.22), (0, 0, 0.1), 0.083, 0.102, 0.008), np.diag([1, 0.88, 1]))
    def folds(P):
        a = np.clip((0.2 - P[:, 2]) / 0.1, 0, 1) * 0.006
        return a * (0.5 + 0.5 * np.sin(np.arctan2(P[:, 1], P[:, 0]) * 9))
    skirt = Displace(skirt, folds, 0.007)
    body = U(belly, chest, shoulders, skirt, k=0.025)
    sl = []
    for s in (1, -1):
        m = np.array([s, 1, 1])
        sl.append(Tube([SH * m + np.array([-s * 0.012, 0, 0]), ELB * m, WRI * m - ARM * m * 0.005], [0.03, 0.026, 0.03]))
    body = U(body, *sl, k=0.02)
    collar = Torus((0, -0.005, 0.318), 0.04, 0.012)
    body = U(body, collar, k=0.01)
    return Sub(body, Plane((0, 0, 1), 0.1), 0.003)


def cuffs_sdf():
    out = []
    for s in (1, -1):
        m = np.array([s, 1, 1])
        out.append(Inter(Shell(RoundCone(ELB * m, WRI * m, 0.026, 0.031), 0.005),
                         Plane(-ARM * m, -float(np.dot(ARM * m, WRI * m - ARM * m * 0.02)))))
    hem = Inter(Shell(Xform(CappedCone((0, 0, 0.22), (0, 0, 0.1), 0.083, 0.102, 0.008), np.diag([1, 0.88, 1])), 0.004),
                Plane((0, 0, 1), 0.114))
    return U(*out, hem)


def pants_sdf():
    legs = [RoundCone((s * 0.038, 0.0, 0.16), (s * 0.045, -0.002, 0.05), 0.036, 0.027) for s in (1, -1)]
    seat = Ellipsoid((0, 0.005, 0.15), (0.07, 0.06, 0.04))
    return U(*legs, seat, k=0.02)


def boots_sdf():
    out = []
    for s in (1, -1):
        x = 0.046 * s
        b = Tube([(x, 0.004, 0.07), (x, 0.0, 0.03), (x, -0.04, 0.018), (x * 1.04, -0.075, 0.02), (x * 1.06, -0.09, 0.036)],
                 [0.031, 0.031, 0.025, 0.016, 0.005], k=0.01)
        cuff = Torus((x, 0.004, 0.068), 0.03, 0.009)
        out.append(U(b, cuff, k=0.006))
    return Sub(U(*out), Plane((0, 0, 1), 0.0))


def belt_sdf():
    belt = Xform(Torus((0, 0, 0), 0.084, 0.011), np.diag([1, 0.9, 1.1]), (0, 0.0, 0.19))
    buckle = Box((0, -0.078, 0.19), (0.02, 0.006, 0.016), 0.004, rot(x=-10))
    hole = Box((0, -0.08, 0.19), (0.011, 0.01, 0.008), 0.002)
    pouch = Box((0.06, -0.045, 0.172), (0.018, 0.012, 0.022), 0.01, rot(z=-35))
    return belt, Sub(buckle, hole), pouch


def hands_sdf():
    lh, _, _ = L.hand_sdf(WRI, ARM, (-0.766, 0, -0.643), (0, -1, 0), 0.05, curl=0.5, thumb_curl=0.3, fat=1.25)
    wr = WRI * np.array([-1, 1, 1]); a = ARM * np.array([-1, 1, 1])
    rh, grip, _ = L.grip_hand(wr, a, SLING_AXIS, 0.05, fat=1.25, bend=0.6)
    return lh, rh, grip


# ---------------------------------------------------------------------------
# Tirachinas (local: empunadura en el origen, horquilla hacia +Z)
# ---------------------------------------------------------------------------
def sling_sdfs():
    handle = Tube([(0, 0, -0.045), (0.002, 0, 0.0), (0, 0, 0.03)], [0.0085, 0.009, 0.0095])
    arms = []
    tips = []
    for s in (1, -1):
        pts = [(0, 0, 0.028), (s * 0.016, 0, 0.05), (s * 0.03, 0, 0.075), (s * 0.034, -0.002, 0.094)]
        arms.append(Tube(pts, [0.009, 0.0075, 0.0068, 0.0062]))
        tips.append(np.array(pts[-1]))
    knot = Ellipsoid((0.003, -0.004, -0.015), (0.0065, 0.004, 0.006))
    wood = U(handle, *arms, knot, k=0.006)
    wood = Displace(wood, lambda P: 0.0008 * fbm(P, 300.0, 2, 3), 0.001)
    # goma de cuero: dos tiras desde las puntas hasta la badana (algo hacia atras)
    pouch_c = np.array([0.0, 0.035, 0.075])
    straps = U(*[Tube([t + np.array([0, 0.0, -0.004]), (t + pouch_c) / 2 + np.array([0, 0, -0.004]), pouch_c + np.array([np.sign(t[0]) * 0.008, 0, 0])],
                      [0.0028, 0.0026, 0.0028]) for t in tips])
    wraps = U(*[Torus(t + np.array([0, 0, -0.004]), 0.0068, 0.0022, rot(x=0)) for t in tips])
    pouch = Ellipsoid(pouch_c, (0.012, 0.004, 0.009))
    grip_wrap = U(*[Torus((0, 0, z), 0.0093, 0.0018) for z in np.linspace(-0.035, 0.015, 6)])
    return wood, U(straps, pouch, k=0.002), U(wraps, grip_wrap)


def build_sling(M, name='weapon', bake_ident=None):
    if bake_ident:
        L.HI_GROUP = 'sling'
    w, s, wr = sling_sdfs()
    o1 = L.part(name + '_wood', w, 0.0012, M['wood'], target=500)
    o2 = L.part(name + '_strap', s, 0.0008, M['belt'], target=280)
    o3 = L.part(name + '_wrap', wr, 0.0008, M['leather'], target=300)
    o = L.join([o1, o2, o3], name)
    L.merge_materials(o)
    if bake_ident:
        L.HI_GROUP = None
        L.bake_group([o], bake_ident, 'sling', size=512)
    return o


# ---------------------------------------------------------------------------
# Personaje
# ---------------------------------------------------------------------------
def build_character(M):
    L.HI_GROUP = 'body'
    head = L.part('head', head_sdf(), 0.0018, M['skin'], target=1700)
    brows = L.part('brows', brows_sdf(), 0.0012, M['hair'], target=200)
    beard = L.part('beard', beard_sdf(), 0.0018, M['hair'], target=1700)
    hat = L.part('hat', hat_sdf(), 0.0022, M['hat'], target=1100)
    hat_rim = L.part('hat_rim', hat_rim_sdf(), 0.0016, M['hat'], target=350)
    tunic = L.part('tunic', tunic_sdf(), 0.0022, M['tunic'], target=1900)
    cuffs = L.part('cuffs', cuffs_sdf(), 0.0015, M['tunic'], target=500)
    pants = L.part('pants', pants_sdf(), 0.002, M['pants'], target=500)
    boots = L.part('boots', boots_sdf(), 0.0016, M['leather'], target=700)
    bs, bk, pc = belt_sdf()
    belt = L.part('belt', bs, 0.0015, M['belt'], target=450)
    buckle = L.part('buckle', bk, 0.001, M['metal'], target=150)
    pouch = L.part('pouch', pc, 0.0015, M['belt'], target=200)
    lh, rh, grip = hands_sdf()
    hl = L.part('hand_L', lh, 0.0012, M['skin'], target=500)
    hr = L.part('hand_R', rh, 0.0012, M['skin'], target=500)
    L.HI_GROUP = None

    extra = L.chain('hat', HAT_PTS, 'head') + L.chain('beard', BEARD_PTS, 'head')
    arm = L.build_armature(L.humanoid(dict(J), extra))

    L.weight_auto(tunic, arm, CORE)
    L.smooth_weights(tunic, 2, 0.5)
    sfn, sb = L.skirt_fn(0.17, 0.1, x_blend=0.02, low_from=0.0)
    L.blend_weights(tunic, sfn, sb, lambda P: np.clip((0.18 - P[:, 2]) / 0.03, 0, 1) * (np.abs(P[:, 0]) < 0.11))
    for o in (cuffs, belt, buckle, pouch):
        L.weight_transfer(tunic, o, arm)
    L.weight_auto(pants, arm, ['hips', 'upper_leg.L', 'lower_leg.L', 'upper_leg.R', 'lower_leg.R'])
    L.smooth_weights(pants, 2, 0.5)
    L.weight_fn(boots, arm, lambda P: np.stack([(P[:, 0] > 0) * 1.0, (P[:, 0] <= 0) * 1.0], 1), ['foot.L', 'foot.R'])
    for o in (head, brows, hat_rim):
        L.weight_rigid(o, arm, 'head')
    L.weight_chain(hat, arm, 'head', ['hat.1', 'hat.2', 'hat.3', 'hat.4'], root_pad=0.02)
    L.weight_transfer(hat, hat_rim, arm)
    L.weight_chain(beard, arm, 'head', ['beard.1', 'beard.2'], root_pad=0.02)
    L.weight_auto(hl, arm, ['lower_arm.L', 'hand.L'])
    L.weight_auto(hr, arm, ['lower_arm.R', 'hand.R'])

    body = L.join([head, brows, beard, hat, hat_rim, tunic, cuffs, pants, boots, belt, buckle, pouch, hl, hr], ID)
    L.merge_materials(body)
    L.normalize_weights(body)
    L.validate(body)
    L.bake_group([body], ID, 'body', size=1024)

    eyes = []
    for s, nm in ((1, 'eye.L'), (-1, 'eye.R')):
        e = L.prim_sphere(nm, (s * EYE_P[0], EYE_P[1], EYE_P[2]), 0.0098, M['eye'], seg=12, rings=8, scale=(1, 0.8, 1.1))
        L.parent_bone(e, arm, 'head')
        eyes.append(e)

    sl = build_sling(M, bake_ident='tirachinas')
    L.place(sl, grip, SLING_AXIS, up_hint=(0, -1, 0))
    L.parent_bone(sl, arm, 'hand.R')
    return arm, body, eyes + [sl]


# ---------------------------------------------------------------------------
# Primera persona: ojos del gnomo en el origen; manitas pequenas y cercanas
# ---------------------------------------------------------------------------
def build_fp(M):
    objs = []
    L.HI_GROUP = 'fp'
    for sd in ('L', 'R'):
        if sd == 'R':
            wrist = np.array([0.085, 0.22, -0.11]); elbow = wrist + np.array([0.035, -0.09, -0.05])
        else:
            wrist = np.array([-0.095, 0.2, -0.13]); elbow = wrist + np.array([-0.03, -0.09, -0.05])
        a = (wrist - elbow) / np.linalg.norm(wrist - elbow)
        sleeve = Tube([elbow - a * 0.06, elbow, wrist - a * 0.004], [0.03, 0.028, 0.032])
        cuff = Inter(Shell(RoundCone(elbow, wrist - a * 0.004, 0.028, 0.032), 0.005),
                     Plane(-a, -float(np.dot(a, wrist - a * 0.022))))
        if sd == 'R':
            axis = np.array([-0.05, 0.25, 1.0]); axis /= np.linalg.norm(axis)
            hs, grip, _ = L.grip_hand(wrist, a, axis, 0.055, fat=1.25, bend=0.65)
            s_grip, s_axis = grip, axis
        else:
            hs, _, _ = L.hand_sdf(wrist, a + np.array([0.2, 0, 0.15]), (0.7, 0.1, 0.6), (0, 0.3, 1), 0.055,
                                  curl=0.45, thumb_curl=0.2, fat=1.25)
        o1 = L.part('sleeve_' + sd, U(sleeve, cuff), 0.0015, M['tunic'], target=600)
        o2 = L.part('hand_' + sd, hs, 0.0011, M['skin'], target=900)
        ao = L.join([o1, o2], 'arm_' + sd)
        L.merge_materials(ao)
        L.set_origin(ao, elbow)
        objs.append(ao)
    L.HI_GROUP = None
    L.bake_group(objs, 'fp_' + ID, 'fp', size=1024)
    sl = build_sling(M, bake_ident='fp_tirachinas')
    L.place(sl, s_grip, s_axis, up_hint=(0, 1, 0))
    objs.append(sl)
    return objs


def pose_test(arm):
    L.rotate_bone_world(arm, 'upper_arm.R', (1, 0, 0), -70)
    L.rotate_bone_world(arm, 'lower_arm.R', (1, 0, 0), -40)
    L.rotate_bone_world(arm, 'upper_arm.L', (1, 0, 0), -45)
    L.rotate_bone_world(arm, 'upper_leg.L', (1, 0, 0), -40)
    L.rotate_bone_world(arm, 'lower_leg.L', (1, 0, 0), 35)
    L.rotate_bone_world(arm, 'upper_leg.R', (1, 0, 0), 20)
    L.rotate_bone_world(arm, 'chest', (0, 0, 1), 15)
    L.rotate_bone_world(arm, 'head', (0, 1, 0), 12)
    for i in range(1, 5):
        L.rotate_bone_world(arm, 'hat.%d' % i, (1, 0, 0), 12)
    L.rotate_bone_world(arm, 'beard.1', (0, 1, 0), 15)


if __name__ == '__main__':
    L.run(ID, materials, build_character,
          [('tirachinas_gnomo.glb', lambda M: build_sling(M, bake_ident='tirachinas'))],
          build_fp, pose_test, crops=[(0.28, 0.8)])
