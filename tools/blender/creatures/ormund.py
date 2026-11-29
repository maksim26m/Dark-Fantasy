"""
ormund.glb - Ormund, el viejo mago de Musgovilla (1,75 m sin sombrero; ~2,4 m con el sombrero).
Amable pero raro: ojos saltones de distinto tamano, nariz de patata, cejas como cuernos, barba blanca hasta el
cinturon, sombrero puntiagudo enorme y estrellado, tunica azul profundo con purpurina y un cucharon de madera
gigante como baston (weapon).
Uso: blender -b --python tools/blender/creatures/ormund.py   (POSE=1 exporta una pose de prueba)

Huesos: humanoide TECH.md + jaw + beard.1..3 (desde jaw) + hat.1..3 (desde head).
Materiales: skin, hair (barba y cejas), glitter (tunica y sombrero), cloth_main (forro y bajotunica),
            cloth_trim (ribetes dorados y faja), leather (zapatos), metal (luna del sombrero), wood (cucharon),
            eye / eye.001 / eye.002.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import importlib, lib_creature as L
importlib.reload(L)
import numpy as np


def build():
    M = L.Model('ormund', 'npc', 9900, height=1.75)
    M.mat('skin', '#e3b39b', rough=0.6, tex=dict(kind='skin', warts=0.25, spots=0.7, spot_col='#a8704e', wart_col='#d89c84', blotch='#e08a80', blotch_amt=0.35, wrinkles=0.35, ao=0.75))
    M.mat('hair', '#eeeadf', rough=0.7, tex=dict(kind='hair', dir='Z', strand=110.0, ao=0.6))
    M.mat('glitter', '#17226e', rough=0.45, spec=0.6, tex=dict(kind='glitter', star='#ffe6a0', star_scale=7.0, moons=True, ao=0.7))
    M.mat('cloth_main', '#33479e', rough=0.8, tex=dict(kind='cloth', weave=300, dirt=0.3))
    M.mat('cloth_trim', '#c99a3a', rough=0.5, metal=0.2, tex=dict(kind='cloth', weave=400, dirt=0.25, stripes='#e8c060', stripe_scale=40, stripe_dir='Z'))
    M.mat('leather', '#5b3824', rough=0.7, tex=dict(kind='leather'))
    M.mat('metal', '#d8b45a', rough=0.3, metal=1.0, tex=dict(kind='metal'))
    M.mat('wood', '#8a5a34', rough=0.65, tex=dict(kind='wood'))
    M.mat('eye', '#f4efe2', rough=0.2, spec=0.8)
    M.mat('eye.001', '#7fb4e6', rough=0.2, spec=0.8)
    M.mat('eye.002', '#0e0e18', rough=0.15, spec=0.9)
    S, G = 'skin', 'glitter'

    # ---------------- puntos clave ----------------
    HC = np.array((0, -0.02, 1.47)); HS = 1.2          # la cabeza se escala 1.2 (proporcion de cuento)

    def hp(p):
        return HC + (np.array(p, float) - HC) * HS

    def H(pr):
        return pr.squash(HC, (HS, HS, HS))
    J = dict(pelvis=(0, 0.0, 0.95), spine=(0, 0.0, 1.05), chest=(0, 0.012, 1.2), neck=(0, 0.0, 1.42),
             head=(0, -0.02, 1.5), head_top=hp((0, -0.01, 1.76)),
             hip=(0.1, 0.0, 0.9), knee=(0.1, -0.012, 0.5), ankle=(0.1, 0.012, 0.09), toe=(0.1, -0.2, 0.03))
    sh, el, wr, he = L.arm_pose((0.185, 0.012, 1.37), 0.3, 0.27, 0.16, angle=40, bend=16)
    J.update(shoulder=sh, elbow=el, wrist=wr, hand_end=he)
    Sk = L.humanoid(J, jaw=(hp((0, -0.03, 1.535)), hp((0, -0.12, 1.485))))
    Sk.chain('beard', [hp((0, -0.135, 1.475)), (0, -0.205, 1.32), (0, -0.215, 1.15), (0.01, -0.185, 0.97)], 'jaw')
    DZ = 0.075
    hat_pts = [(0, 0.0, 1.735 + DZ), (0, 0.015, 1.97 + DZ), (0.025, 0.075, 2.17 + DZ), (0.07, 0.155, 2.3 + DZ), (0.13, 0.225, 2.35 + DZ), (0.175, 0.26, 2.32 + DZ)]
    hat_r = [0.15, 0.11, 0.072, 0.045, 0.026, 0.009]
    Sk.chain('hat', [(0, 0.005, 1.78 + DZ), (0.005, 0.03, 2.03 + DZ), (0.045, 0.12, 2.25 + DZ), (0.175, 0.26, 2.32 + DZ)], 'head')

    b = M.part('body', voxel=0.0048, symmetric=True, tris=5450)
    # ---------------- cabeza ----------------
    b.add(H(L.ellipsoid((0, 0.0, 1.635), (0.104, 0.115, 0.125))), S, bones='head')
    b.add(H(L.ellipsoid((0, -0.055, 1.585), (0.09, 0.072, 0.082))), S, k=0.03, bones='head')
    b.add(H(L.ellipsoid((0, -0.06, 1.52), (0.074, 0.06, 0.045))), S, k=0.03, bones='jaw')
    b.add(L.capsule((0, 0.0, 1.36), (0, -0.02, 1.52), 0.062), S, k=0.03, bones=['neck', 'head'])
    for s in (1, -1):
        b.add(H(L.sphere((s * 0.056, -0.098, 1.578), 0.034)), S, k=0.025, bones='head')                 # mofletes
        b.add(H(L.rcone((s * 0.012, -0.118, 1.685), (s * 0.078, -0.1, 1.692), 0.016, 0.018)), S, k=0.02, bones='head')   # arco ciliar
    # nariz de patata
    b.add(H(L.tube([(0, -0.106, 1.66), (0, -0.14, 1.63), (0, -0.165, 1.595), (0, -0.175, 1.568)], [0.016, 0.02, 0.025, 0.022], n=3)), S, k=0.014, bones='head')
    b.add(H(L.sphere((0, -0.172, 1.566), 0.032)), S, k=0.012, bones='head')
    for s in (1, -1):
        b.add(H(L.sphere((s * 0.024, -0.148, 1.562), 0.018)), S, k=0.01, bones='head')
        b.sub(H(L.sphere((s * 0.016, -0.162, 1.548), 0.007)), k=0.004)
    b.add(H(L.sphere((0.03, -0.19, 1.585), 0.007)), S, k=0.004, bones='head')    # verruga en la nariz
    # ojos saltones y desparejos
    eyes = [((0.05, -0.104, 1.649), 0.031, (0.08, -1, 0.06)), ((-0.047, -0.106, 1.642), 0.0245, (-0.22, -1, -0.03))]
    for (ec, er, gz), s in zip(eyes, (1, -1)):
        ec = hp(ec); er = er * HS
        b.sub(L.sphere(ec, er + 0.002), k=0.003)
        b.add(L.intersect(L.ellipsoid(ec, (er + 0.0055,) * 3), L.halfspace(ec + (0, 0, er * 0.5), L.unit((s * 0.15, 0.3, -1)))), S, k=0.004, bones='head')
        b.add(L.ellipsoid(ec + (0, 0.004, -er * 0.95), (er * 0.95, er * 0.55, er * 0.38)), S, k=0.008, bones='head')   # bolsas
        M.eye(f'eye.{L.LR(s)}', ec, er, gaze=gz, iris_deg=42, pupil_deg=11)
    # orejas grandes y caidas
    for s in (1, -1):
        b.add(H(L.ellipsoid((s * 0.11, 0.004, 1.6), (0.024, 0.05, 0.078), rot=(8, s * 14, 0))), S, k=0.02, bones='head')
        b.add(H(L.sphere((s * 0.112, -0.006, 1.535), 0.022)), S, k=0.025, bones='head')
    # cejas como cuernos y bigote
    for s in (1, -1):
        b.add(H(L.tube([(s * 0.016, -0.13, 1.692), (s * 0.068, -0.121, 1.708), (s * 0.118, -0.092, 1.712), (s * 0.158, -0.055, 1.7), (s * 0.18, -0.035, 1.684)],
                     [0.012, 0.017, 0.014, 0.008, 0.003], n=3)), 'hair', k=0.006, bones='head')
        b.add(H(L.tube([(s * 0.004, -0.165, 1.532), (s * 0.048, -0.16, 1.522), (s * 0.088, -0.134, 1.498), (s * 0.108, -0.112, 1.455), (s * 0.106, -0.104, 1.41)],
                     [0.015, 0.021, 0.019, 0.013, 0.005], n=3)), 'hair', k=0.008, bones='head')
    # cuello alto de la tunica (por detras)
    b.add(L.intersect(L.rcone((0, 0.01, 1.35), (0, 0.035, 1.53), 0.1, 0.135).shell(0.008), L.halfspace((0, -0.03, 0), (0, -1, 0))), 'cloth_main', k=0.01, bones={'chest': 0.6, 'neck': 0.4})

    # ---------------- tunica ----------------
    robe = 'glitter'
    b.add(L.ellipsoid((0, 0.012, 1.25), (0.19, 0.14, 0.17)), robe, k=0.04, bones=['spine', 'chest'])
    b.add(L.ellipsoid((0, -0.02, 1.07), (0.19, 0.16, 0.15)), robe, k=0.06, bones=['hips', 'spine'])
    for s in (1, -1):
        b.add(L.sphere((s * 0.165, 0.012, 1.345), 0.075), robe, k=0.05, bones={'chest': 0.5, f'upper_arm.{L.LR(s)}': 0.5})
    skirt = L.rcone((0, 0.0, 1.02), (0, 0.02, 0.05), 0.2, 0.34)
    hem = L.custom(lambda P: (0.012 + 0.012 * (1 + np.sin(6 * np.arctan2(P[:, 1], P[:, 0])))) - P[:, 2], (-2, -2, -1), (2, 2, 3))
    b.add(L.intersect(skirt, hem), robe, k=0.08, bones=L.skirt_weights(0.95, 0.5, 0.14))
    # abertura delantera en V invertida que deja ver la bajotunica
    for s in (1, -1):
        b.sub(L.box((s * 0.04, -0.33, 0.25), (0.06, 0.1, 0.3), rot=(0, s * 9, 0), r=0.01), k=0.01)
    b.add(L.rcone((0, -0.01, 0.75), (0, 0.01, 0.04), 0.2, 0.3), 'cloth_main', k=0.0, bones=L.skirt_weights(0.95, 0.5, 0.14))
    b.paint(L.custom(lambda P: P[:, 2] - (0.075 + 0.012 * (1 + np.sin(6 * np.arctan2(P[:, 1], P[:, 0])))), (-2, -2, -1), (2, 2, 0.2)), 'cloth_trim')
    # faja dorada con cabos
    b.add(L.torus((0, -0.02, 1.0), 0.168, 0.022).squash((0, -0.02, 1.0), (1, 0.86, 1)), 'cloth_trim', k=0.006, bones=['hips', 'spine'])
    b.add(L.tube([(0.13, -0.105, 0.99), (0.15, -0.125, 0.9), (0.155, -0.13, 0.8)], [0.024, 0.02, 0.016]).squash((0.15, -0.12, 0.9), (1, 0.55, 1)), 'cloth_trim', k=0.008, bones={'hips': 0.5, 'upper_leg.L': 0.5})
    # zapatos de punta enroscada
    for s in (1, -1):
        sd = L.LR(s)
        b.add(L.tube([L.mirror((0.1, -0.06, 0.045), s), L.mirror((0.105, -0.2, 0.04), s), L.mirror((0.108, -0.285, 0.055), s),
                      L.mirror((0.11, -0.31, 0.095), s), L.mirror((0.108, -0.285, 0.12), s)], [0.055, 0.046, 0.026, 0.014, 0.008], n=4).squash(L.mirror((0.1, -0.15, 0.04), s), (0.85, 1, 0.75)),
              'leather', k=0.02, bones=f'foot.{sd}')
    # ---------------- brazos: mangas de campana huecas ----------------
    for s in (1, -1):
        sd = L.LR(s)
        ch = [f'upper_arm.{sd}', f'lower_arm.{sd}', f'hand.{sd}']
        S_, E_, W_, H_ = [L.mirror(p, s) for p in (sh, el, wr, he)]
        d = L.unit(W_ - E_)
        end = W_ + d * 0.015
        b.add(L.tube([S_, L.lerp(S_, E_, 0.6), E_, L.lerp(E_, end, 0.6), end], [0.075, 0.07, 0.08, 0.11, 0.135], n=2), robe, k=0.04, bones=ch[:2])
        b.sub(L.capcone(W_ - d * 0.1, W_ + d * 0.2, 0.06, 0.13), k=0.008, mat='cloth_main')
        b.paint(L.cyl(end - d * 0.05, end + d * 0.05, 0.18), 'cloth_trim')
        b.add(L.tube([L.lerp(E_, W_, 0.3), W_], [0.04, 0.033]), S, k=0.01, bones=ch[1:])
        grip = s < 0
        L.hand(b, W_ - d * 0.005, d, (0, -1, 0), S, f'hand.{sd}', palm=(0.075, 0.072, 0.03), fingers=4, flen=0.085,
               fr=0.0105, curl=48 if grip else 20, spread=6 if grip else 10, knob=1.25, k=0.008, fingertip=0.8)
    b.inter(L.halfspace((0, 0, 0.0), (0, 0, -1)))
    b.focus(L.ellipsoid((0, -0.09, 1.62), (0.2, 0.17, 0.18)), 0.65, 0.03)
    for s in (1, -1):
        b.focus(L.sphere(L.mirror(wr, s) + L.unit(L.mirror(wr, s) - L.mirror(el, s)) * 0.06, 0.08), 0.5, 0.02)

    # ---------------- barba (pieza aparte, se mueve sola) ----------------
    bd = M.part('beard', voxel=0.0045, symmetric=True, tris=1500)
    bchain = ['jaw', 'beard.1', 'beard.2', 'beard.3']
    spine = [(tuple(hp((0, -0.105, 1.52))), (0.12, 0.07, 0.07)), ((0, -0.17, 1.44), (0.13, 0.075, 0.085)), ((0, -0.195, 1.33), (0.12, 0.068, 0.08)),
             ((0, -0.208, 1.21), (0.095, 0.06, 0.08)), ((0.004, -0.2, 1.09), (0.065, 0.05, 0.07)), ((0.01, -0.185, 0.99), (0.03, 0.03, 0.05))]
    for c, r in spine:
        bd.add(L.ellipsoid(c, r), 'hair', k=0.06, bones=bchain)
    bd.add(L.tube([(0.01, -0.185, 1.0), (0.016, -0.18, 0.95), (0.012, -0.17, 0.925)], [0.022, 0.012, 0.003]), 'hair', k=0.02, bones=bchain)
    rng = np.random.default_rng(4)
    for x in (-0.07, -0.035, 0.0, 0.035, 0.07):
        pts = []
        for z in np.linspace(1.52, 1.08 + abs(x) * 1.6, 6):
            yb = np.interp(z, [c[2] for c, r in spine][::-1], [c[1] - r[1] for c, r in spine][::-1])
            wx = x * np.interp(z, [c[2] for c, r in spine][::-1], [r[0] / 0.11 for c, r in spine][::-1])
            pts.append((wx + rng.normal(0, 0.006), yb + 0.012, z))
        bd.add(L.tube(pts, np.linspace(0.026, 0.008, len(pts)), n=3), 'hair', k=0.02, bones=bchain)

    # ---------------- sombrero enorme ----------------
    h = M.part('hat', voxel=0.0055, symmetric=False, tris=1500)
    h.add(L.intersect(L.tube(hat_pts, hat_r, n=4), L.halfspace((0, 0, 1.73 + DZ), (0, 0, -1))), G, bones=['hat.1', 'hat.2', 'hat.3'])

    def brim(P):
        q = P - np.array((0, -0.005, 1.722 + DZ))
        r = np.sqrt(q[:, 0] ** 2 + q[:, 1] ** 2)
        th = np.arctan2(q[:, 1], q[:, 0])
        u = np.clip((r - 0.12) / 0.15, 0, None)
        zb = -0.03 * u ** 1.6 + 0.012 * np.sin(3 * th + 0.6) * u ** 2
        return np.maximum(np.abs(q[:, 2] - zb) - 0.011, r - 0.27)
    h.add(L.custom(brim, (-0.28, -0.29, 1.66 + DZ), (0.28, 0.28, 1.78 + DZ)), G, k=0.02, bones='head')
    h.add(L.torus((0, 0.0, 1.75 + DZ), 0.145, 0.017).squash((0, 0, 1.75 + DZ), (1, 1, 1.4)), 'cloth_trim', k=0.004, bones='head')
    moon = L.subtract(L.cyl((0.0, -0.15, 1.76 + DZ), (0.0, -0.17, 1.76 + DZ), 0.035, 0.006), L.cyl((0.014, -0.14, 1.772 + DZ), (0.014, -0.18, 1.772 + DZ), 0.03))
    h.add(moon, 'metal', k=0.003, bones='head')

    # ---------------- cucharon gigante (weapon) ----------------
    w = M.part('weapon', voxel=0.004, symmetric=False, tris=900)
    Wr, Er = L.mirror(wr, -1), L.mirror(el, -1)
    dR = L.unit(Wr - Er)
    grip = Wr + dR * 0.045 + np.array((0.0, -0.005, 0.0))
    top = np.array((grip[0], grip[1] - 0.01, 1.36)); bot = np.array((grip[0], grip[1] + 0.01, 0.06))
    w.add(L.tube([bot, L.lerp(bot, top, 0.5) + (0.006, 0, 0), top], [0.016, 0.019, 0.017], n=3), 'wood')
    cup_c = top + np.array((0.0, -0.06, 0.085))
    bowl = L.intersect(L.ellipsoid(cup_c, (0.095, 0.095, 0.075)).shell(0.007), L.halfspace(cup_c + (0, 0, 0.012), (0, 0, 1)))
    w.add(bowl, 'wood', k=0.0)
    w.add(L.tube([top - (0, 0, 0.02), top + (0, -0.012, 0.03), cup_c + (0, 0.088, 0.0)], [0.017, 0.016, 0.012], n=3), 'wood', k=0.012)
    w.add(L.sphere(bot, 0.02), 'wood', k=0.01)
    M.prop(w, 'weapon', 'hand.R', grip)

    M.skel = Sk
    return M


M = build()
pose = {'upper_arm.L': (0, 0, 45), 'lower_arm.L': (70, 0, 0), 'upper_leg.R': (-35, 0, 0), 'lower_leg.R': (40, 0, 0),
        'head': (10, 0, 20), 'jaw': (18, 0, 0), 'beard.1': (25, 0, 0), 'beard.2': (20, 0, 0), 'hat.1': (20, 0, 0), 'hat.2': (25, 0, 10)} if os.environ.get('POSE') else None
M.build(pose_test=pose)
