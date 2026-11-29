"""
esqueleto.glb - Esqueleto bailarin de cuento (1,7 m con la chistera). Huesos redondeados "de dibujo",
calavera grande y simpatica, gorguera plisada y chistera torcida.
Uso: blender -b --python tools/blender/creatures/esqueleto.py   (POSE=1 exporta una pose de prueba)

Huesos: humanoide TECH.md + jaw.
Materiales: bone (#e6dcc0), bone.001 (cuencas), cloth_main (gorguera), cloth_alt (chistera), cloth_trim (cinta),
            glow_blue (lucecitas de los ojos, mallas eye.L / eye.R).
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import importlib, lib_creature as L
importlib.reload(L)
import numpy as np


def build():
    M = L.Model('esqueleto', 'enemy', 7900, height=1.72)
    M.mat('bone', '#dccfa8', rough=0.5, spec=0.5, tex=dict(kind='bone', crack_scale=7.0, ao=0.9, patina='#8a7040'))
    M.mat('bone.001', '#231a2e', rough=0.8, tex=dict(kind='plain', ao=0.9))
    M.mat('cloth_main', '#efe8d6', rough=0.8, tex=dict(kind='cloth', weave=380, dirt=0.35, ao=0.8))
    M.mat('cloth_alt', '#221b38', rough=0.75, tex=dict(kind='cloth', weave=420, dirt=0.25))
    M.mat('cloth_trim', '#6c2c7c', rough=0.6, tex=dict(kind='cloth', weave=500, dirt=0.1))
    M.mat('glow_blue', '#a8e4ff', emit='#9fdcff', strength=4.0, rough=0.3)
    B = 'bone'
    b = M.part('body', voxel=0.0042, symmetric=True)

    # ---------------- puntos clave ----------------
    J = dict(pelvis=(0, 0.02, 0.86), spine=(0, 0.035, 0.93), chest=(0, 0.04, 1.05), neck=(0, 0.015, 1.21),
             head=(0, 0.0, 1.33), head_top=(0, 0.0, 1.58),
             hip=(0.092, 0.0, 0.8), knee=(0.1, -0.012, 0.44), ankle=(0.1, 0.012, 0.082), toe=(0.11, -0.17, 0.02))
    sh, el, wr, he = L.arm_pose((0.158, 0.005, 1.17), 0.285, 0.255, 0.15, angle=40, bend=12)
    J.update(shoulder=sh, elbow=el, wrist=wr, hand_end=he)
    Sk = L.humanoid(J, jaw=((0, -0.005, 1.345), (0, -0.105, 1.255)))

    # ---------------- calavera ----------------
    b.add(L.ellipsoid((0, 0.005, 1.465), (0.12, 0.128, 0.122)), B, bones='head')
    b.add(L.ellipsoid((0, -0.055, 1.385), (0.106, 0.086, 0.078)), B, k=0.03, bones='head')
    for s in (1, -1):
        b.add(L.sphere((s * 0.072, -0.085, 1.372), 0.032), B, k=0.02, bones='head')       # pomulos
        b.add(L.sphere((s * 0.086, -0.008, 1.35), 0.024), B, k=0.02, bones='head')        # bisagra
        b.add(L.rcone((s * 0.014, -0.122, 1.452), (s * 0.085, -0.098, 1.462), 0.016, 0.019), B, k=0.016, bones='head')   # arco de la ceja
    b.add(L.ellipsoid((0, -0.072, 1.318), (0.074, 0.058, 0.028)), B, k=0.02, bones='head')   # maxilar
    for s in (1, -1):
        b.sub(L.sphere((s * 0.05, -0.122, 1.415), 0.043), k=0.012, mat='bone.001')            # cuencas grandes
    b.sub(L.union([L.sphere((0.0105, -0.137, 1.364), 0.0125), L.sphere((-0.0105, -0.137, 1.364), 0.0125),
                   L.rcone((0, -0.136, 1.36), (0, -0.142, 1.334), 0.014, 0.003)]), k=0.004, mat='bone.001')   # nariz de corazon
    # mandibula (jaw) en U, un pelin abierta: sonrisa
    jaw_pts = [(-0.088, -0.006, 1.342), (-0.078, -0.062, 1.282), (-0.04, -0.098, 1.258), (0, -0.108, 1.252),
               (0.04, -0.098, 1.258), (0.078, -0.062, 1.282), (0.088, -0.006, 1.342)]
    b.add(L.tube(jaw_pts, [0.019, 0.021, 0.02, 0.021, 0.02, 0.021, 0.019], n=4), B, k=0.006, bones='jaw')
    b.add(L.ellipsoid((0, -0.098, 1.262), (0.042, 0.026, 0.024)), B, k=0.012, bones='jaw')
    # vertebras del cuello
    b.add(L.capsule((0, 0.012, 1.35), (0, 0.012, 1.19), 0.014), B, k=0.006, bones=['neck', 'head'])
    for z in (1.31, 1.276, 1.242, 1.208):
        b.add(L.ellipsoid((0, 0.012, z), (0.03, 0.028, 0.011)), B, k=0.006, bones=['neck', 'head'])

    # ---------------- columna, costillas y pelvis ----------------
    spine_pts = [(0, 0.03, 0.86), (0, 0.045, 0.96), (0, 0.05, 1.06), (0, 0.035, 1.17), (0, 0.015, 1.21)]
    b.add(L.tube(spine_pts, 0.015, n=4), B, k=0.004, bones=['hips', 'spine', 'chest', 'neck'])
    for z in np.arange(0.9, 1.19, 0.034):
        y = np.interp(z, [p[2] for p in spine_pts], [p[1] for p in spine_pts])
        b.add(L.ellipsoid((0, y + 0.004, z), (0.027, 0.026, 0.011)), B, k=0.005, bones=['hips', 'spine', 'chest'])
    b.add(L.box((0, -0.098, 1.075), (0.021, 0.011, 0.075), rot=(-8, 0, 0), r=0.01), B, k=0.006, bones='chest')   # esternon
    for i, (z, w) in enumerate([(1.155, 0.112), (1.105, 0.135), (1.055, 0.142), (1.005, 0.135)]):
        for s in (1, -1):
            end_y = -0.098 if i < 3 else -0.07
            pts = [(s * 0.015, 0.05, z), (s * w * 0.72, 0.045, z - 0.006), (s * w, -0.012, z - 0.025),
                   (s * w * 0.75, -0.075, z - 0.05), (s * (0.022 if i < 3 else 0.06), end_y, z - 0.062)]
            b.add(L.tube(pts, [0.009, 0.011, 0.012, 0.011, 0.009], n=4), B, k=0.006, bones=['spine', 'chest'])
    for s in (1, -1):
        sd = L.LR(s)
        b.add(L.tube([(s * 0.018, -0.096, 1.148), (s * 0.08, -0.07, 1.165), L.mirror(sh, s) + (-s * 0.01, 0, 0)], [0.01, 0.011, 0.014], n=3), B, k=0.006, bones='chest')   # claviculas
        b.add(L.ellipsoid((s * 0.074, 0.025, 0.878), (0.064, 0.026, 0.058), rot=(10, s * 25, 0)), B, k=0.012, bones='hips')   # alas de la pelvis
    b.add(L.ellipsoid((0, 0.04, 0.85), (0.038, 0.026, 0.052)), B, k=0.012, bones='hips')    # sacro
    b.add(L.tube([(-0.085, -0.005, 0.82), (-0.05, -0.045, 0.79), (0, -0.055, 0.782), (0.05, -0.045, 0.79), (0.085, -0.005, 0.82)], 0.013, n=3), B, k=0.01, bones='hips')

    # ---------------- brazos ----------------
    for s in (1, -1):
        sd = L.LR(s)
        chain = [f'upper_arm.{sd}', f'lower_arm.{sd}', f'hand.{sd}']
        S_, E_, W_, H_ = [L.mirror(p, s) for p in (sh, el, wr, he)]
        b.add(L.sphere(S_, 0.03), B, k=0.006, bones={f'upper_arm.{sd}': 0.75, 'chest': 0.25})
        b.add(L.tube([S_, L.lerp(S_, E_, 0.5), E_], [0.02, 0.0145, 0.018]), B, k=0.01, bones=chain[:2])
        d = L.unit(E_ - S_)
        side = L.unit(np.cross(d, (0, 1, 0)))
        for o in (1, -1):
            b.add(L.sphere(E_ + side * o * 0.012 - d * 0.004, 0.019), B, k=0.006, bones=chain[:2])   # codo de doble bola
        d2 = L.unit(W_ - E_)
        for o, r in ((1, 0.0105), (-1, 0.0085)):
            off = np.array((0, o * 0.011, 0))
            b.add(L.tube([E_ + off * 0.6, L.lerp(E_, W_, 0.5) + off, W_ + off * 0.5], [r, r * 0.85, r]), B, k=0.006, bones=chain)
        b.add(L.sphere(W_, 0.017), B, k=0.006, bones=chain[1:])
        L.hand(b, W_ + d2 * 0.006, d2, (0, -1, 0), B, f'hand.{sd}', palm=(0.055, 0.052, 0.016), fingers=4,
               flen=0.085, fr=0.0068, curl=14, spread=8, knob=1.5, k=0.004, fingertip=0.75)

    # ---------------- piernas ----------------
    for s in (1, -1):
        sd = L.LR(s)
        ch = [f'upper_leg.{sd}', f'lower_leg.{sd}']
        H_, K_, A_ = [L.mirror(J[k], s) for k in ('hip', 'knee', 'ankle')]
        b.add(L.sphere(H_ + (0, 0, 0.012), 0.032), B, k=0.008, bones={'hips': 0.3, ch[0]: 0.7})
        b.add(L.tube([H_, L.lerp(H_, K_, 0.5), K_], [0.022, 0.016, 0.02]), B, k=0.01, bones=ch)
        for o in (1, -1):
            b.add(L.sphere(K_ + (o * 0.014, 0.0, 0.006), 0.022), B, k=0.006, bones=ch)
        b.add(L.sphere(K_ + (0, -0.03, 0.0), 0.019), B, k=0.008, bones=ch)   # rotula
        b.add(L.tube([K_, L.lerp(K_, A_, 0.5), A_], [0.02, 0.0145, 0.017]), B, k=0.008, bones=ch)
        b.add(L.tube([K_ + (s * 0.024, 0.012, -0.02), L.lerp(K_, A_, 0.5) + (s * 0.026, 0.014, 0), A_ + (s * 0.02, 0.008, 0.02)], 0.0075), B, k=0.006, bones=ch)
        b.add(L.sphere(A_ + (0, 0, 0.004), 0.023), B, k=0.006, bones={ch[1]: 0.5, f'foot.{sd}': 0.5})
        L.foot(b, A_, B, f'foot.{sd}', length=0.2, width=0.062, height=0.045, toes=4, toe_len=0.07, toe_r=0.0095,
               splay=7, k=0.008, side=s, heel=0.85)
    b.inter(L.halfspace((0, 0, 0.0), (0, 0, -1)))

    # ---------------- gorguera plisada ----------------
    c = np.array((0, 0.0, 1.19)); Rr, rr, amp, npl = 0.098, 0.03, 0.011, 24

    def ruff(P):
        q = P - c
        rad = np.sqrt(q[:, 0] ** 2 + (q[:, 1] * 1.05) ** 2)
        th = np.arctan2(q[:, 1], q[:, 0])
        qx = rad - Rr
        qz = q[:, 2] / 0.62
        return np.sqrt(qx * qx + qz * qz) * 0.62 - rr - amp * np.cos(npl * th) * np.clip(qx / rr + 0.6, 0, 1.2)
    e = Rr + rr + amp
    b.add(L.custom(ruff, c - (e, e, 0.04), c + (e, e, 0.04)), 'cloth_main', k=0.004, bones={'chest': 0.55, 'neck': 0.45})

    # ---------------- chistera torcida ----------------
    hb = np.array((0.0, 0.006, 1.56))
    ax = L.unit((-0.17, 0.05, 1.0))
    ax2 = L.unit((-0.32, 0.08, 1.0))
    h = M.part('hat', voxel=0.0035, symmetric=False, tris=750)
    h.add(L.cyl(hb - ax * 0.004, hb + ax * 0.008, 0.132, 0.005), 'cloth_alt', bones='head')
    h.add(L.torus(hb + ax * 0.008, 0.126, 0.008, rot=L.align_z(ax)), 'cloth_alt', k=0.006, bones='head')
    top1 = hb + ax * 0.11
    h.add(L.roundcone_cap(hb, top1, 0.08, 0.084, 0.004), 'cloth_alt', k=0.004, bones='head')
    top2 = top1 + ax2 * 0.07
    h.add(L.roundcone_cap(top1 - ax2 * 0.01, top2, 0.084, 0.093, 0.007), 'cloth_alt', k=0.012, bones='head')
    h.add(L.cyl(hb + ax * 0.008, hb + ax * 0.04, 0.0845, 0.002), 'cloth_trim', k=0.002, bones='head')
    h.add(L.ellipsoid(hb + ax * 0.024 + (0.06, -0.058, 0), (0.016, 0.01, 0.02), rot=(0, 0, 40)), 'cloth_trim', k=0.004, bones='head')   # lacito

    # dientes
    t = M.part('teeth', voxel=0.002, symmetric=True, tris=700)
    for i, x in enumerate(np.linspace(-0.048, 0.048, 7)):
        y = -0.118 + 3.2 * x * x
        t.add(L.box((x, y, 1.298), (0.0068, 0.006, 0.0125), r=0.0045), B, bones='head')
    for x in np.linspace(-0.04, 0.04, 6):
        y = -0.108 + 3.5 * x * x
        t.add(L.box((x, y, 1.279), (0.0066, 0.0055, 0.011), r=0.0045), B, bones='jaw')

    for s in (1, -1):
        M.eye(f'eye.{L.LR(s)}', (s * 0.05, -0.1, 1.412), 0.0115, gaze=(0, -1, 0), sclera='glow_blue', iris='glow_blue', pupil='glow_blue', segs=10)
    b.focus(L.ellipsoid((0, -0.04, 1.42), (0.14, 0.13, 0.16)), 0.6, 0.03)
    M.skel = Sk
    return M


M = build()
pose = {'upper_arm.L': (0, 0, 40), 'lower_arm.L': (80, 0, 0), 'upper_arm.R': (-60, 0, 0), 'lower_arm.R': (50, 0, 0),
        'upper_leg.L': (-50, 0, 0), 'lower_leg.L': (70, 0, 0), 'head': (0, 0, 25), 'jaw': (25, 0, 0), 'spine': (0, 0, 15)} if os.environ.get('POSE') else None
M.build(pose_test=pose)
