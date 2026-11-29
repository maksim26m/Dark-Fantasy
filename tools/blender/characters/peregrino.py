# -*- coding: utf-8 -*-
"""
El Peregrino (1,8 m): mago errante con capucha. Genera:
  assets/models/characters/peregrino.glb      (personaje skinneado + baston en hand.R)
  assets/models/characters/fp_peregrino.glb   (primera persona: arm_L, arm_R, weapon)
  assets/models/weapons/baston_peregrino.glb  (baston suelto, origen en la empunadura, apunta a +Z)
Uso: blender -b --python tools/blender/characters/peregrino.py [-- review]
  'review' exporta ademas variantes de revision (frente girado y pose de prueba) en /tmp.
Huesos opcionales: cape.1-cape.4 (desde chest), beard.1-beard.2 (desde head).
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import lib_char as L
from lib_char import (U, Sub, Inter, Shell, Displace, Xform, Sphere, Ellipsoid, RoundCone, Capsule, Box,
                      Torus, CappedCone, Octa, Tube, Custom, Inflate, sym, rot, bezier, fbm)

ID = 'peregrino'


def materials():
    M = {}
    M['robe'] = L.mat('cloth_main', '#24245e', rough=0.75, tex='fabric', weave=150.0)
    M['void'] = L.mat('cloth_main.001', '#07061a', rough=1.0, spec=0.1, tex='plain')
    M['glitter'] = L.mat('glitter', '#2b2f8f', rough=0.45, tex='glitter')
    M['cape'] = L.mat('cloth_alt', '#3a2160', rough=0.75, tex='fabric', weave=140.0)
    M['trim'] = L.mat('cloth_trim', '#b8924c', rough=0.45, metal=0.3, tex='embroidery', emb_scale=30.0)
    M['hair'] = L.mat('hair', '#dfe3f5', rough=0.6, tex='hair', strand_scale=60.0, bump=0.6)
    M['skin'] = L.mat('skin', '#c99a86', rough=0.55, tex='skin')
    M['leather'] = L.mat('leather', '#4a2f22', rough=0.6, tex='leather')
    M['leather2'] = L.mat('leather.001', '#6e4a30', rough=0.6, tex='leather')
    M['metal'] = L.mat('metal', '#c8ad6e', rough=0.35, metal=0.8, tex='metal', edge_wear=0.5)
    M['wood'] = L.mat('wood', '#5a3d27', rough=0.8, tex='wood', grain_axis='Z', bump=0.6)
    M['cyan'] = L.glow('glow_cyan', '#4FD8FF', 4.0)
    M['pink'] = L.glow('glow_pink', '#FF4FC8', 3.5)
    M['blue'] = L.glow('glow_blue', '#5fa8ff', 4.5)
    return M


# ---------------------------------------------------------------------------
# Puntos clave del esqueleto (pose A, frente -Y, izquierda +X)
# ---------------------------------------------------------------------------
A40 = math.radians(40)
SH = np.array([0.165, 0.01, 1.375])
ARM_DIR = np.array([math.sin(A40), 0.0, -math.cos(A40)])
ELB = SH + ARM_DIR * 0.27
WRI = ELB + ARM_DIR * 0.255
TIP = WRI + ARM_DIR * 0.17
J = dict(hips=(0, 0.0, 0.93), spine=(0, 0.0, 1.06), chest=(0, 0.005, 1.22), neck=(0, 0.01, 1.42),
         head=(0, 0.0, 1.49), head_top=(0, 0.0, 1.70),
         shoulder_L=tuple(SH), elbow_L=tuple(ELB), wrist_L=tuple(WRI), hand_tip_L=tuple(TIP),
         hip_L=(0.09, 0.0, 0.89), knee_L=(0.1, -0.01, 0.48), ankle_L=(0.1, 0.0, 0.085), toe_L=(0.1, -0.15, 0.03))
CAPE_PTS = [(0, 0.2, 1.38), (0, 0.255, 1.06), (0, 0.305, 0.76), (0, 0.355, 0.45), (0, 0.41, 0.15)]
BEARD_PTS = [(0, -0.10, 1.47), (0, -0.15, 1.29), (0, -0.145, 1.06)]
CORE = ['hips', 'spine', 'chest', 'neck', 'head', 'upper_arm.L', 'lower_arm.L', 'upper_arm.R', 'lower_arm.R',
        'upper_leg.L', 'lower_leg.L', 'upper_leg.R', 'lower_leg.R']

# Baston: eje ligeramente inclinado (punta hacia fuera y adelante), agarre en la mano derecha
STAFF_AXIS = np.array([-0.10, -0.04, 1.0]); STAFF_AXIS /= np.linalg.norm(STAFF_AXIS)
WRI_R = WRI * np.array([-1, 1, 1])
ARM_DIR_R = ARM_DIR * np.array([-1, 1, 1])


def r_hand_frame():
    f = ARM_DIR_R - STAFF_AXIS * np.dot(ARM_DIR_R, STAFF_AXIS)
    f = f / np.linalg.norm(f)
    f = f * 0.75 + ARM_DIR_R * 0.25
    return f / np.linalg.norm(f)


# ---------------------------------------------------------------------------
# Piezas
# ---------------------------------------------------------------------------
def folds_fn(n=11, amp=0.022, z0=0.95, z1=0.1, seed=1, cx=0.0, cy=0.0):
    def fn(P):
        th = np.arctan2(P[:, 1] - cy, P[:, 0] - cx)
        z = P[:, 2]
        a = np.clip((z0 - z) / (z0 - z1), 0, 1) ** 1.3 * amp
        w = 0.5 + 0.5 * np.sin(n * th + 1.7 * np.sin(th * 3 + 1.0) + z * 2.0)
        return a * w + 0.004 * fbm(P, 9.0, 2, seed) * (a / amp)
    return fn


def hem_cut(P):
    # bajo de la tunica algo mas corto por delante (asoman las botas)
    y = P[:, 1]
    zc = 0.012 + 0.07 * np.clip(-y / 0.26, 0, 1) ** 1.5
    return zc - P[:, 2]


def sleeve(side):
    s = 1 if side == 'L' else -1
    m = np.array([s, 1, 1])
    sh, el, wr = SH * m, ELB * m, WRI * m
    f = ARM_DIR * m
    end = wr + f * 0.03
    body = Tube([sh + np.array([-s * 0.03, 0, 0.0]), sh, el, end + np.array([0, 0, -0.02])], [0.07, 0.072, 0.08, 0.14])
    cut = L.Plane(-f, -float(np.dot(f, end)))
    hollow = RoundCone(wr - f * 0.08, wr + f * 0.25, 0.065, 0.135)
    return Sub(Sub(body, cut, 0.008), hollow, 0.01)


HOOD_OUT = U(Ellipsoid((0, 0.02, 1.565), (0.15, 0.165, 0.165)),
             Tube([(0, 0.06, 1.64), (0, 0.14, 1.715), (0, 0.235, 1.765), (0, 0.33, 1.77), (0, 0.39, 1.735)],
                  [0.1, 0.066, 0.032, 0.013, 0.004]),
             k=0.06)
HOOD_CUT = Ellipsoid((0, -0.15, 1.535), (0.09, 0.10, 0.118))


def wedge_d(P):
    """Cuna de la abertura delantera de la tunica (negativo dentro)."""
    w = 0.012 + 0.15 * np.clip((0.95 - P[:, 2]) / 0.95, 0, 1)
    return np.maximum(np.maximum(np.abs(P[:, 0]) - w, P[:, 2] - 0.95), P[:, 1] + 0.07)


SKIRT = Displace(Xform(CappedCone((0, 0, 1.03), (0, 0, -0.02), 0.145, 0.345, 0.01), np.diag([1, 0.8, 1])),
                 folds_fn(), 0.03)


def robe_sdf():
    chest = Ellipsoid((0, 0.012, 1.235), (0.16, 0.115, 0.2))
    shoulders = Capsule((-0.15, 0.012, 1.36), (0.15, 0.012, 1.36), 0.066)
    waist = Ellipsoid((0, 0.0, 1.03), (0.148, 0.112, 0.15))
    # abertura delantera (cuna) que deja ver la tunica interior estrellada
    skirt = Sub(SKIRT, Custom(wedge_d, (-0.2, -0.4, -0.1), (0.2, 0.0, 0.97)), 0.006)
    cowl = Ellipsoid((0, 0.03, 1.43), (0.19, 0.16, 0.085))
    hood = Sub(U(HOOD_OUT, cowl, k=0.05), HOOD_CUT, 0.012)
    body = U(chest, shoulders, waist, skirt, cowl, k=0.05)
    body = U(body, sleeve('L'), sleeve('R'), k=0.035)
    body = U(body, hood, k=0.03)
    # corte del bajo (mas corto por delante)
    return Sub(body, Custom(hem_cut, (-1, -1, -0.2), (1, 1, 0.12)), 0.004)


def robe_trim_sdf():
    """Ribete dorado: banda del bajo y filos de la abertura delantera."""
    band = Shell(SKIRT, 0.0055)
    hem_zone = Custom(lambda P: np.maximum(-hem_cut(P) - 0.045, hem_cut(P) + 0.001), (-1, -1, -0.1), (1, 1, 0.16))
    edge_zone = Custom(lambda P: np.maximum(np.abs(wedge_d(P) + 0.004) - 0.014, hem_cut(P) + 0.001),
                       (-0.25, -0.45, -0.1), (0.25, 0.05, 0.96))
    return Inter(band, U(hem_zone, edge_zone), 0.002)


def inner_tunic_sdf():
    skirt = Xform(CappedCone((0, 0, 1.0), (0, 0, 0.0), 0.13, 0.325, 0.01), np.diag([1, 0.8, 1]))
    skirt = Displace(skirt, folds_fn(amp=0.012, seed=3), 0.02)
    def wedge(P):
        w = 0.03 + 0.17 * np.clip((0.95 - P[:, 2]) / 0.95, 0, 1)
        return np.maximum(np.maximum(np.abs(P[:, 0]) - w, P[:, 2] - 0.97), P[:, 1] + 0.03)
    t = Inter(skirt, Custom(wedge, (-0.25, -0.4, -0.1), (0.25, 0.0, 0.99)))
    return Sub(t, Custom(lambda P: hem_cut(P) + 0.004, (-1, -1, -0.2), (1, 1, 0.12)))


def hood_rim_sdf():
    return Inter(Shell(HOOD_CUT, 0.011), Shell(Inflate(HOOD_OUT, -0.004), 0.016), 0.004)


def beard_sdf():
    pts = [(0, -0.095, 1.49), (0, -0.14, 1.42), (0, -0.152, 1.32), (0, -0.148, 1.21), (0, -0.142, 1.12), (0, -0.135, 1.05)]
    rad = [0.045, 0.06, 0.052, 0.036, 0.018, 0.003]
    b = Tube(pts, rad, k=0.02)
    b = Xform(b, np.diag([1, 0.62, 1]), (0, -0.145 * (1 - 0.62), 0))
    def grooves(P):
        g = 0.5 + 0.5 * np.sin(P[:, 0] * 110 + np.sin(P[:, 2] * 14) * 1.5)
        a = np.clip((1.43 - P[:, 2]) / 0.1, 0, 1)
        return g * 0.006 * a
    return Displace(b, grooves, 0.007)


def boots_sdf():
    out = []
    for s in (1, -1):
        x = 0.1 * s
        out.append(Tube([(x, 0.0, 0.16), (x, -0.02, 0.06), (x, -0.13, 0.045), (x * 1.05, -0.2, 0.05), (x * 1.08, -0.235, 0.085)],
                        [0.05, 0.052, 0.045, 0.026, 0.008], k=0.02))
    return Sub(U(*out), L.Plane((0, 0, 1), 0.0))


def belt_sdf():
    belt = Xform(Torus((0, 0, 0.0), 0.148, 0.02), np.diag([1, 0.79, 1.15]), (0, 0.0, 0.975))
    buckle = Box((0, -0.128, 0.975), (0.032, 0.012, 0.028), 0.008, rot(x=-8))
    tail = Tube([(0.02, -0.125, 0.96), (0.03, -0.135, 0.86), (0.024, -0.13, 0.80)], [0.012, 0.011, 0.01])
    return U(belt, tail, k=0.01), buckle


def pouches_sdf():
    p1 = Box((0.135, -0.04, 0.925), (0.035, 0.03, 0.045), 0.022, rot(z=-25))
    f1 = Box((0.14, -0.05, 0.955), (0.04, 0.034, 0.016), 0.012, rot(z=-25))
    p2 = Box((-0.06, 0.12, 0.93), (0.045, 0.03, 0.05), 0.024, rot(z=15))
    f2 = Box((-0.06, 0.13, 0.96), (0.05, 0.034, 0.018), 0.012, rot(z=15))
    return U(p1, f1, p2, f2, k=0.008)


def hands():
    # izquierda relajada
    lh, _, _ = L.hand_sdf(WRI, ARM_DIR, (-0.766, 0, -0.643), (0, -1, 0), 0.19, curl=0.45, thumb_curl=0.3)
    # derecha: punno cerrado alrededor del baston
    f = r_hand_frame()
    n = np.cross(STAFF_AXIS, f)  # palma hacia delante/atras
    rh, grip, gax = L.hand_sdf(WRI_R, f, -n if n[1] > 0 else n, STAFF_AXIS, 0.19, curl=1.0, thumb_curl=0.9)
    return lh, rh, grip


CAPE_CONE = Displace(Xform(CappedCone((0, 0.04, 1.43), (0, 0.12, 0.1), 0.19, 0.48, 0.0), np.diag([1, 0.86, 1]),
                            (0, 0.04 * 0.14, 0)),
                      folds_fn(n=11, amp=0.036, z0=1.35, z1=0.15, seed=7, cy=0.05), 0.04)


def cape_cut_d(P):
    return np.maximum(np.maximum(0.025 - P[:, 1], P[:, 2] - 1.445), 0.14 - P[:, 2])


def cape_sdf():
    cut = Custom(cape_cut_d, (-0.6, 0.0, 0.1), (0.6, 0.6, 1.47))
    return Inter(Shell(CAPE_CONE, 0.008), cut, 0.004)


def cape_trim_sdf():
    zone = Custom(lambda P: np.maximum(np.abs(np.maximum(0.025 - P[:, 1], 0.14 - P[:, 2]) + 0.016) - 0.019,
                                       P[:, 2] - 1.40), (-0.6, 0.0, 0.1), (0.6, 0.6, 1.42))
    return Inter(Shell(CAPE_CONE, 0.0115), zone, 0.003)


def staff_sdf():
    """Baston en coordenadas locales: agarre en el origen, apunta a +Z. Base en z=-0.88."""
    z0, z1 = -0.88, 1.0
    shaft_pts = [(0.0 + 0.008 * math.sin(i * 1.3), 0.008 * math.cos(i * 0.9), z0 + (z1 - z0) * i / 10) for i in range(11)]
    rads = [0.017 + 0.007 * (i / 10) for i in range(11)]
    shaft = Tube(shaft_pts, rads)
    knots = [Ellipsoid((0.016 * math.cos(a), 0.016 * math.sin(a), z), (0.016, 0.016, 0.03)) for a, z in
             [(0.3, -0.5), (2.5, -0.1), (4.4, 0.35), (1.2, 0.7)]]
    top = 1.0
    roots = []
    for i in range(5):
        a = i * 2 * math.pi / 5
        pts = []
        for j in range(9):
            t = j / 8
            ang = a + t * 2.2
            r = 0.012 + 0.05 * math.sin(math.pi * min(1, t * 1.05)) + 0.006 * (1 - t)
            pts.append((r * math.cos(ang), r * math.sin(ang), top - 0.06 + t * 0.24))
        roots.append(Tube(pts, [0.016 - 0.009 * j / 8 for j in range(9)]))
    crown = Sphere((0, 0, top + 0.19), 0.012)
    wood = U(shaft, *knots, k=0.02)
    wood = U(wood, *roots, crown, k=0.012)
    wood = Displace(wood, lambda P: 0.0025 * fbm(P * np.array([1, 1, 0.3]), 60.0, 2, 5), 0.003)
    crystal = Xform(Octa((0, 0, 0), 1.0, rot(z=22)), np.diag([0.045, 0.045, 0.1]), (0, 0, top + 0.09))
    return wood, crystal


# ---------------------------------------------------------------------------
# Construccion
# ---------------------------------------------------------------------------
def build_staff(M, name='weapon', bake_ident=None):
    if bake_ident:
        L.HI_GROUP = 'staff'
    wood_s, crys_s = staff_sdf()
    w = L.part(name, wood_s, 0.004, M['wood'], target=1100)
    c = L.part(name + '_crystal', crys_s, 0.003, M['cyan'], target=120, smooth_iter=0, flat=True)
    o = L.join([w, c], name)
    if bake_ident:
        L.HI_GROUP = None
        L.bake_group([o], bake_ident, 'staff', size=512)
    return o


def place(obj, origin, axis_z, up_hint=(0, -1, 0)):
    from mathutils import Matrix, Vector
    z = Vector(axis_z).normalized()
    x = Vector(up_hint).cross(z).normalized()
    y = z.cross(x)
    Mx = Matrix((x, y, z)).transposed().to_4x4()
    Mx.translation = Vector(origin)
    obj.matrix_world = Mx


def build_character(M):
    L.HI_GROUP = 'body'
    robe = L.part('robe', robe_sdf(), 0.0065, M['robe'], target=4300, regions=[
        (M['void'], lambda P: HOOD_CUT.eval(P) < 0.006),
    ])
    rtrim = L.part('robe_trim', robe_trim_sdf(), 0.004, M['trim'], target=700)
    tunic = L.part('tunic', inner_tunic_sdf(), 0.006, M['glitter'], target=700)
    rim = L.part('rim', hood_rim_sdf(), 0.004, M['trim'], target=500)
    beard = L.part('beard', beard_sdf(), 0.004, M['hair'], target=900)
    lh, rh, grip = hands()
    hl = L.part('hand_L', lh, 0.0035, M['skin'], target=650)
    hr = L.part('hand_R', rh, 0.0035, M['skin'], target=650)
    boots = L.part('boots', boots_sdf(), 0.005, M['leather'], target=500)
    belt_s, buckle_s = belt_sdf()
    belt = L.part('belt', belt_s, 0.004, M['leather'], target=600)
    buckle = L.part('buckle', buckle_s, 0.003, M['metal'], target=120)
    pouch = L.part('pouches', pouches_sdf(), 0.004, M['leather2'], target=400)
    flasks = []
    for i, (c, col, sc) in enumerate([((-0.13, -0.075, 0.9), 'cyan', 1.0), ((-0.155, -0.0, 0.895), 'pink', 0.85),
                                      ((0.105, 0.085, 0.905), 'cyan', 0.8)]):
        c = np.array(c)
        g = Sphere(c, 0.03 * sc) | RoundCone(c, c + np.array([0, 0, 0.05 * sc]), 0.012 * sc, 0.011 * sc)
        fo = L.part('flask%d' % i, g, 0.003, M[col], target=120)
        cork = L.prim_cyl('cork%d' % i, c + np.array([0, 0, 0.045 * sc]), c + np.array([0, 0, 0.07 * sc]),
                          0.012 * sc, 0.014 * sc, M['wood'], seg=8)
        flasks += [fo, cork]
    cape = L.part('cape', cape_sdf(), 0.005, M['cape'], target=1900)
    ctrim = L.part('cape_trim', cape_trim_sdf(), 0.004, M['trim'], target=600)
    clasps = [L.part('clasp%d' % i, Sphere((s * 0.17, 0.015, 1.415), 0.022) | Torus((s * 0.17, 0.015, 1.415), 0.024, 0.006, rot(y=90 * s)),
                     0.003, M['metal'], target=150) for i, s in enumerate((1, -1))]

    # Esqueleto
    extra = L.chain('cape', CAPE_PTS, 'chest') + L.chain('beard', BEARD_PTS, 'head')
    arm = L.build_armature(L.humanoid(dict(J), extra))

    # Pesos
    L.weight_auto(robe, arm, CORE)
    L.smooth_weights(robe, iters=2, factor=0.5)
    sfn, sbones = L.skirt_fn(0.92, 0.1)
    L.blend_weights(robe, sfn, sbones, lambda P: np.clip((0.98 - P[:, 2]) / 0.12, 0, 1) * (np.abs(P[:, 0]) < 0.33))
    for o in (tunic, rim, rtrim, belt, buckle, pouch, *flasks):
        L.weight_transfer(robe, o, arm)
    L.weight_auto(hl, arm, ['lower_arm.L', 'hand.L'])
    L.weight_auto(hr, arm, ['lower_arm.R', 'hand.R'])
    L.weight_chain(beard, arm, 'head', ['beard.1', 'beard.2'], root_pad=0.04)
    for o in (cape, ctrim):
        L.weight_chain(o, arm, 'chest', ['cape.1', 'cape.2', 'cape.3', 'cape.4'], root_pad=0.03)
    for c in clasps:
        L.weight_rigid(c, arm, 'chest')
    bl = boots
    L.weight_fn(bl, arm, lambda P: np.stack([(P[:, 0] > 0) * 1.0, (P[:, 0] <= 0) * 1.0], 1), ['foot.L', 'foot.R'])

    body = L.join([robe, rtrim, tunic, rim, beard, hl, hr, boots, belt, buckle, pouch, *flasks, cape, ctrim, *clasps], ID)
    L.merge_materials(body)
    L.normalize_weights(body)
    L.validate(body)

    # Ojitos brillantes
    eyes = []
    for s, nm in ((1, 'eye.L'), (-1, 'eye.R')):
        e = L.prim_sphere(nm, (s * 0.036, -0.112, 1.548), 0.0125, M['blue'], seg=10, rings=6, scale=(0.85, 0.6, 1.25))
        L.parent_bone(e, arm, 'head')
        eyes.append(e)

    L.HI_GROUP = None
    L.bake_group([body], ID, 'body', size=1024)
    # Baston
    staff = build_staff(M, bake_ident='baston')
    grip = np.array(grip) - STAFF_AXIS * 0.0
    place(staff, grip, STAFF_AXIS)
    L.parent_bone(staff, arm, 'hand.R')
    return arm, body, eyes, staff


# ---------------------------------------------------------------------------
# Primera persona: camara en el origen mirando +Y
# ---------------------------------------------------------------------------
def build_fp(M):
    """En primera persona la derecha del jugador es +X (mira hacia +Y)."""
    objs = []
    L.HI_GROUP = 'fp'
    for side in ('L', 'R'):
        if side == 'R':
            wrist = np.array([0.2, 0.42, -0.24]); elbow = wrist + np.array([0.07, -0.34, -0.15])
        else:
            wrist = np.array([-0.25, 0.38, -0.30]); elbow = wrist + np.array([-0.08, -0.32, -0.16])
        fdir = (wrist - elbow) / np.linalg.norm(wrist - elbow)
        sl = Tube([elbow - fdir * 0.15, elbow, wrist + fdir * 0.02], [0.088, 0.09, 0.12])
        sl = Sub(sl, L.Plane(-fdir, -float(np.dot(fdir, wrist + fdir * 0.02))), 0.006)
        sl = Sub(sl, RoundCone(wrist - fdir * 0.08, wrist + fdir * 0.2, 0.06, 0.115), 0.01)
        cuff = Inter(Shell(Tube([elbow, wrist + fdir * 0.02], [0.08, 0.12]), 0.007),
                     L.Plane(-fdir, float(-np.dot(fdir, wrist - fdir * 0.035))))
        if side == 'R':
            axis = np.array([0.12, 0.75, 0.65]); axis /= np.linalg.norm(axis)
            f = fdir - axis * np.dot(fdir, axis); f /= np.linalg.norm(f)
            n = np.cross(axis, f)
            hs, grip, gax = L.hand_sdf(wrist, f, n, axis, 0.17, curl=1.0, thumb_curl=0.9)
        else:
            # mano izquierda abierta, palma hacia dentro/arriba (gesto de conjurar)
            hs, grip, gax = L.hand_sdf(wrist, fdir + np.array([0.15, 0, 0.1]), (0.75, 0.0, 0.6), (0, 0.2, 1.0), 0.17,
                                       curl=0.35, thumb_curl=0.1, spread=1.6)
        o1 = L.part('sleeve_' + side, sl, 0.004, M['robe'], target=700, regions=[
            (M['trim'], lambda P, c=cuff: c.eval(P) < 0.004)])
        o2 = L.part('hand_' + side, hs, 0.003, M['skin'], target=900)
        arm_o = L.join([o1, o2], 'arm_' + side)
        L.merge_materials(arm_o)
        L.set_origin(arm_o, elbow)
        objs.append(arm_o)
        if side == 'R':
            staff_grip, staff_axis = grip, axis
    L.HI_GROUP = None
    L.bake_group(objs, 'fp_' + ID, 'fp', size=1024)
    staff = build_staff(M, bake_ident='fp_baston')
    place(staff, staff_grip, staff_axis, up_hint=(0, -1, 0))
    objs.append(staff)
    return objs


def main():
    args = L.script_args()
    L.reset()
    M = materials()
    arm, body, eyes, staff = build_character(M)
    objs = [arm, body, *eyes, staff]
    L.report([body, *eyes, staff], ID)
    L.export_glb(os.path.join(L.OUT_CHARS, ID + '.glb'), objs)
    if 'review' in args:
        review(arm, [body, *eyes, staff])
    # arma suelta
    L.reset(); M = materials()
    st = build_staff(M, bake_ident='baston')
    L.report([st], 'baston')
    L.export_glb(os.path.join(L.OUT_WEAPONS, 'baston_peregrino.glb'), [st])
    # primera persona
    L.reset(); M = materials()
    fp = build_fp(M)
    L.report(fp, 'fp')
    if 'review' in args:
        L.review_fp(fp, ID)
    L.export_glb(os.path.join(L.OUT_CHARS, 'fp_' + ID + '.glb'), fp)


def pose_test(arm):
    """Pose de prueba: brazos adelante, pierna adelantada, torso girado, capa y barba movidas."""
    L.rotate_bone_world(arm, 'upper_arm.R', (1, 0, 0), -65)
    L.rotate_bone_world(arm, 'lower_arm.R', (1, 0, 0), -30)
    L.rotate_bone_world(arm, 'upper_arm.L', (1, 0, 0), -50)
    L.rotate_bone_world(arm, 'upper_arm.L', (0, 1, 0), -25)
    L.rotate_bone_world(arm, 'upper_leg.L', (1, 0, 0), -35)
    L.rotate_bone_world(arm, 'lower_leg.L', (1, 0, 0), 30)
    L.rotate_bone_world(arm, 'upper_leg.R', (1, 0, 0), 15)
    L.rotate_bone_world(arm, 'chest', (0, 0, 1), 15)
    L.rotate_bone_world(arm, 'head', (1, 0, 0), 12)
    for i in range(1, 5):
        L.rotate_bone_world(arm, 'cape.%d' % i, (1, 0, 0), 12)
    L.rotate_bone_world(arm, 'beard.1', (0, 1, 0), 15)


def review(arm, objs):
    L.review_exports(arm, objs, ID, pose_test, crops=[(1.15, 2.1), (0.0, 0.5)])


if __name__ == '__main__':
    main()
