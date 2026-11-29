"""
duende_verde.glb - Duende verde (goblin) de 0,9 m. Enemigo de las pandillas de duendes.
Uso: blender -b --python tools/blender/creatures/duende_verde.py   (POSE=1 exporta tambien una pose de prueba)

Huesos: humanoide TECH.md (root, hips, spine, chest, neck, head, brazos, piernas) + jaw + ear.L/ear.R + hat.1..hat.3
Materiales: skin (#5f8f2f), skin.001 (boca), skin.002 (interior de oreja), bone (dientes, unas), eye/eye.001/eye.002,
            cloth_main (chaleco), cloth_trim (calzones), cloth_alt (gorro), leather (cinturon y bolsa).
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import importlib, lib_creature as L
importlib.reload(L)
import numpy as np

VARIANT = globals().get('VARIANT', 'verde')   # el tamborilero reutiliza este script


def build_duende(id='duende_verde', drum=False):
    M = L.Model(id, 'enemy', 7600, height=0.9)
    M.mat('skin', '#5f8f2f', rough=0.62, spec=0.45, tex=dict(kind='skin', warts=0.8, spots=0.6, blotch='#8a8a2a', wart_col='#9aa84a'))
    M.mat('skin.001', '#3a0e1c', rough=0.5, tex=dict(kind='plain'))
    M.mat('skin.002', '#9a6b3e', rough=0.6, tex=dict(kind='skin', warts=0.0, spots=0.3))
    M.mat('bone', '#e3d39a', rough=0.45)
    M.mat('eye', '#f2dc6a', rough=0.25, spec=0.7)
    M.mat('eye.001', '#e0880f', rough=0.25, spec=0.7)
    M.mat('eye.002', '#120806', rough=0.2, spec=0.8)
    M.mat('cloth_main', '#57386e' if not drum else '#7a2f3a', rough=0.85, tex=dict(kind='cloth', dirt=0.55, patches='#6a5034'))
    M.mat('cloth_trim', '#6a5034', rough=0.9, tex=dict(kind='cloth', dirt=0.5, stripes='#5a4228', stripe_scale=14, stripe_dir='X'))
    M.mat('cloth_alt', '#8e3a28' if not drum else '#3f5a6e', rough=0.85, tex=dict(kind='cloth', dirt=0.5))
    M.mat('leather', '#3a2618', rough=0.7)

    b = M.part('body', voxel=0.0028, detail=1.0, symmetric=True)
    S, K = 'skin', 'bone'

    # ---------------- puntos clave ----------------
    J = dict(pelvis=(0, 0.0, 0.355), spine=(0, 0.0, 0.42), chest=(0, 0.008, 0.49), neck=(0, 0.005, 0.56),
             head=(0, -0.02, 0.635), head_top=(0, -0.01, 0.845),
             hip=(0.058, 0.0, 0.33), knee=(0.07, -0.008, 0.19), ankle=(0.066, 0.008, 0.058), toe=(0.075, -0.13, 0.015))
    sh, el, wr, he = L.arm_pose((0.092, 0.008, 0.518), 0.145, 0.135, 0.075, angle=40, bend=14)
    J.update(shoulder=sh, elbow=el, wrist=wr, hand_end=he)
    jaw = ((0, -0.03, 0.672), (0, -0.118, 0.622))
    Sk = L.humanoid(J, jaw=jaw)
    for s in (1, -1):
        Sk.add(f'ear.{L.LR(s)}', L.mirror((0.092, -0.004, 0.738), s), L.mirror((0.315, 0.036, 0.805), s), 'head')

    # ---------------- torso ----------------
    b.add(L.ellipsoid((0, 0.0, 0.358), (0.078, 0.068, 0.062)), S, bones='hips')
    b.add(L.ellipsoid((0, -0.03, 0.425), (0.098, 0.094, 0.094)), S, k=0.03, bones=['hips', 'spine', 'chest'])   # barriga
    b.add(L.ellipsoid((0, 0.004, 0.497), (0.083, 0.066, 0.066)), S, k=0.03, bones=['spine', 'chest'])
    b.add(L.ellipsoid((0, 0.035, 0.52), (0.066, 0.048, 0.058)), S, k=0.03, bones='chest')                     # joroba
    b.add(L.capsule((0, 0.004, 0.53), (0, -0.026, 0.655), 0.038), S, k=0.025, bones=['neck', 'head'])

    # ---------------- cabeza ----------------
    HC = np.array((0, -0.03, 0.737))
    b.add(L.ellipsoid(HC + (0, 0.018, 0.022), (0.097, 0.1, 0.104)), S, k=0.03, bones='head')        # craneo de huevo
    b.add(L.ellipsoid((0, -0.07, 0.69), (0.08, 0.06, 0.058)), S, k=0.03, bones='head')             # morro
    b.add(L.ellipsoid((0, -0.062, 0.655), (0.074, 0.055, 0.04)), S, k=0.025, bones='head')         # mandibula
    b.add(L.rcone((0, -0.09, 0.64), (0, -0.128, 0.607), 0.034, 0.012), S, k=0.028, bones='head')    # barbilla puntiaguda
    for s in (1, -1):
        b.add(L.sphere((s * 0.058, -0.097, 0.69), 0.031), S, k=0.024, bones='head')                 # mofletes
        # ceja pesada, mas baja por dentro (mirada picara)
        b.add(L.rcone((s * 0.016, -0.124, 0.758), (s * 0.082, -0.094, 0.786), 0.016, 0.02), S, k=0.018, bones='head')
        b.add(L.sphere((s * 0.068, -0.06, 0.745), 0.035), S, k=0.03, bones='head')                  # sienes
    # nariz ganchuda
    b.add(L.tube([(0, -0.116, 0.748), (0, -0.158, 0.733), (0, -0.195, 0.708), (0, -0.207, 0.676), (0, -0.193, 0.652), (0, -0.181, 0.648)],
                 [0.0145, 0.02, 0.021, 0.016, 0.0095, 0.005], n=4), S, k=0.012, bones='head')
    for s in (1, -1):
        b.add(L.sphere((s * 0.017, -0.132, 0.693), 0.013), S, k=0.008, bones='head')                # aletas
        b.sub(L.sphere((s * 0.012, -0.143, 0.684), 0.005), k=0.004, mat='skin.001')                # fosas
    # boca: sonrisa ancha (comisuras arriba) + cavidad
    smile = [(-0.074, -0.093, 0.676), (-0.045, -0.118, 0.656), (0, -0.13, 0.648), (0.045, -0.118, 0.656), (0.074, -0.093, 0.676)]
    b.add(L.tube([np.add(p, (0, -0.004, 0.009)) for p in smile], [0.004, 0.007, 0.0075, 0.007, 0.004], n=4), S, k=0.008, bones='head')   # labio sup.
    b.add(L.tube([np.add(p, (0, -0.002, -0.011)) for p in smile[1:-1]], [0.006, 0.0075, 0.006], n=4), S, k=0.008, bones='jaw')         # labio inf.
    b.sub(L.tube(smile, [0.002, 0.0075, 0.0085, 0.0075, 0.002], n=4), k=0.004, mat='skin.001')
    b.sub(L.ellipsoid((0, -0.1, 0.656), (0.058, 0.03, 0.0095)), k=0.003, mat='skin.001')
    # ojos: cuencas + parpados caidos
    for s in (1, -1):
        ec = np.array((s * 0.047, -0.103, 0.724))
        er = 0.0255
        b.sub(L.sphere(ec, er + 0.002), k=0.003)
        lid = L.intersect(L.ellipsoid(ec, (er + 0.0048,) * 3), L.halfspace(ec + (0, 0, 0.0115), L.unit((s * -0.38, 0.1, -1))))
        b.add(lid, S, k=0.004, bones='head')
        low = L.intersect(L.ellipsoid(ec + (0, 0.002, 0), (er + 0.0035,) * 3), L.halfspace(ec + (0, 0, -0.0165), (0, 0.15, 1)))
        b.add(low, S, k=0.004, bones='head')
        M.eye(f'eye.{L.LR(s)}', ec, er, gaze=(s * 0.14, -1, 0.04), iris_deg=50, pupil_deg=17)
    # orejas enormes en hoja
    for s in (1, -1):
        sd = L.LR(s)
        pts = [L.mirror(p, s) for p in [(0.088, -0.004, 0.735), (0.155, 0.004, 0.756), (0.228, 0.018, 0.782), (0.285, 0.03, 0.8), (0.335, 0.042, 0.81)]]
        rad = [0.03, 0.05, 0.044, 0.028, 0.004]
        R = np.stack([L.unit(L.mirror((1, 0.12, 0.25), s)), (0, 0, 1), (0, -1, 0)], 1)
        R[:, 1] = L.unit(np.cross(R[:, 2], R[:, 0]))
        ctr = pts[1]
        ear = L.tube(pts, rad, n=4).squash(ctr, (1, 1, 0.27), R)
        b.add(ear, S, k=0.012, bones=f'ear.{sd}')
        inner = L.tube([np.add(p, (0, -0.0095, 0.002)) for p in pts[1:]], [0.03, 0.028, 0.017, 0.002], n=4).squash(np.add(ctr, (0, -0.0095, 0.002)), (1, 1, 0.2), R)
        b.sub(inner, k=0.004, mat='skin.002')
    # verrugas
    for p, r in [((0.024, -0.163, 0.708), 0.0045), ((-0.05, -0.105, 0.668), 0.004), ((0.035, -0.111, 0.628), 0.004),
                 ((-0.045, -0.06, 0.82), 0.006), ((0.06, -0.04, 0.8), 0.005), ((-0.07, -0.088, 0.705), 0.0045),
                 ((0.075, -0.02, 0.665), 0.004), ((-0.02, -0.19, 0.69), 0.004)]:
        b.add(L.sphere(p, r), S, k=0.004, bones='head' if p[2] > 0.6 else 'chest')

    # ---------------- brazos y manos ----------------
    for s in (1, -1):
        sd = L.LR(s)
        chain = [f'upper_arm.{sd}', f'lower_arm.{sd}', f'hand.{sd}']
        shs, els, wrs, hes = [L.mirror(p, s) for p in (sh, el, wr, he)]
        b.add(L.sphere(L.lerp(shs, (0, 0.008, 0.52), 0.15), 0.03), S, k=0.025, bones={f'upper_arm.{sd}': 0.6, 'chest': 0.4})
        b.add(L.tube([shs, L.lerp(shs, els, 0.5), els], [0.024, 0.021, 0.02]), S, k=0.02, bones=chain[:2])
        b.add(L.sphere(els + (0, 0.006, 0), 0.021), S, k=0.012, bones=chain[:2])                # codo huesudo
        b.add(L.tube([els, L.lerp(els, wrs, 0.4), wrs], [0.02, 0.022, 0.015]), S, k=0.015, bones=chain)
        d = L.unit(wrs - els)
        L.hand(b, wrs - d * 0.008, d, (0, -1, 0), S, f'hand.{sd}', palm=(0.048, 0.046, 0.022), fingers=3,
               flen=0.06, fr=0.0072, curl=18, spread=9, knob=1.2, claw=0.011, claw_mat=K)

    # ---------------- piernas y pies ----------------
    for s in (1, -1):
        sd = L.LR(s)
        hp, kn, an = [L.mirror(J[k], s) for k in ('hip', 'knee', 'ankle')]
        b.add(L.tube([hp, L.lerp(hp, kn, 0.5) + (s * 0.004, 0, 0), kn], [0.032, 0.027, 0.023]), S, k=0.025, bones=[f'upper_leg.{sd}', f'lower_leg.{sd}'])
        b.add(L.sphere(kn + (0, -0.006, 0), 0.025), S, k=0.012, bones=[f'upper_leg.{sd}', f'lower_leg.{sd}'])
        b.add(L.tube([kn, L.lerp(kn, an, 0.45) + (0, 0.006, 0), an], [0.023, 0.022, 0.017]), S, k=0.015, bones=[f'upper_leg.{sd}', f'lower_leg.{sd}'])
        L.foot(b, an, S, f'foot.{sd}', length=0.15, width=0.058, height=0.05, toes=3, toe_len=0.05, toe_r=0.0115,
               claw=0.012, claw_mat=K, splay=11, k=0.016, side=s)

    # ---------------- ropa ----------------
    # chaleco harapiento (une torso inflado y lo corta con un borde de picos)
    vest = L.union([L.ellipsoid((0, -0.03, 0.425), (0.108, 0.105, 0.104)), L.ellipsoid((0, 0.004, 0.497), (0.094, 0.077, 0.075)),
                    L.ellipsoid((0, 0.035, 0.52), (0.077, 0.058, 0.066))] +
                   [L.capsule(L.mirror((0.07, 0.006, 0.515), s), L.lerp(L.mirror(sh, s), L.mirror(el, s), 0.36), 0.037) for s in (1, -1)] +
                   [L.sphere(L.lerp(L.mirror(sh, s), (0, 0.008, 0.52), 0.15), 0.041) for s in (1, -1)], k=0.03)
    vest = L.intersect(vest, L.ragged((0, -0.01, 0.0), (0, 0, 1), 0.372, 0.03, 11, keep='above', seed=3, wob=0.004))
    vest = L.intersect(vest, L.halfspace((0, 0, 0.565), (0, 0, 1)))
    for s in (1, -1):   # mangas cortas harapientas
        vest = L.intersect(vest, L.ragged(L.mirror(sh, s), L.mirror(sh, s) - L.mirror(el, s), -0.045, 0.018, 7, keep='above', seed=5 + s, up_hint=(0, 0, 1)))
    vest = L.subtract(vest, L.ellipsoid((0, -0.11, 0.53), (0.03, 0.04, 0.05)), 0.006)   # escote en pico
    b.add(vest, 'cloth_main', k=0.002, bones=['hips', 'spine', 'chest'])
    # calzones harapientos
    for s in (1, -1):
        sd = L.LR(s)
        hp, kn = L.mirror(J['hip'], s), L.mirror(J['knee'], s)
        leg = L.union([L.tube([hp + (0, 0, 0.03), L.lerp(hp, kn, 0.5), L.lerp(hp, kn, 0.78)], [0.046, 0.041, 0.037]),
                       L.ellipsoid((0, 0.0, 0.358), (0.088, 0.078, 0.07))], k=0.02)
        leg = L.intersect(leg, L.ragged(kn, (0, 0, 1), 0.05, 0.022, 6, keep='above', seed=11 + s))
        leg = L.intersect(leg, L.halfspace((0, 0, 0.4), (0, 0, 1)))
        b.add(leg, 'cloth_trim', k=0.002, bones=['hips', f'upper_leg.{sd}', f'lower_leg.{sd}'])
    # cinturon de cuerda y bolsita
    b.add(L.torus((0, -0.028, 0.383), 0.104, 0.0085).squash((0, -0.028, 0.383), (1, 0.97, 1)), 'leather', k=0.003, bones=['hips', 'spine'])
    b.add(L.box((0.075, -0.088, 0.352), (0.022, 0.012, 0.026), rot=(0, 0, 35), r=0.009), 'leather', k=0.004, bones='hips')

    # ---------------- gorro raido (cae hacia atras) ----------------
    hat_pts = [(0, 0.0, 0.79), (0, 0.012, 0.86), (0.004, 0.06, 0.915), (0.02, 0.13, 0.915), (0.035, 0.18, 0.875), (0.042, 0.2, 0.832)]
    hat_r = [0.104, 0.083, 0.058, 0.038, 0.022, 0.01]
    hat = L.intersect(L.tube(hat_pts, hat_r, n=4), L.halfspace((0, 0.0, 0.785), L.unit((0, -0.18, -1))))
    hat_ch = Sk.chain('hat', [(0, 0.005, 0.81), (0, 0.03, 0.9), (0.012, 0.12, 0.92), (0.04, 0.2, 0.835)], 'head')
    b.add(hat, 'cloth_alt', k=0.004, bones=['head'] + hat_ch)
    b.add(L.torus((0, 0.0, 0.797), 0.1, 0.0115, rot=(-10, 0, 0)), 'cloth_alt', k=0.004, bones='head')   # ala enrollada
    for i, (p, r) in enumerate([((0.07, -0.07, 0.79), 0.012), ((-0.09, 0.04, 0.785), 0.011), ((0.03, 0.1, 0.78), 0.012)]):
        b.sub(L.sphere(p, r), k=0.003)   # mordiscos en el ala
    b.paint(L.box((-0.04, 0.06, 0.885), (0.03, 0.04, 0.025), rot=(30, 0, 10), r=0.004), 'cloth_trim')   # remiendo

    b.focus(L.ellipsoid((0, -0.09, 0.71), (0.1, 0.1, 0.09)), 0.65, 0.03)
    for sd in (1, -1):
        b.focus(L.sphere(L.mirror(wr, sd) + L.unit(L.mirror(wr, sd) - L.mirror(el, sd)) * 0.04, 0.05), 0.5, 0.02)

    # suelo: plantas planas
    b.inter(L.halfspace((0, 0, 0.0), (0, 0, -1)))

    # mandibula: pesos a jaw por debajo de la boca
    jawreg = L.intersect(L.ellipsoid((0, -0.085, 0.632), (0.085, 0.07, 0.05)),
                         L.custom(lambda P: (P[:, 2] - (0.653 + 0.25 * np.abs(P[:, 0]) ** 1.0 * 1.0)), (-1, -1, -1), (1, 1, 2)))
    b.wpaint(jawreg, 'jaw', falloff=0.012)

    # dientes torcidos (pieza fina aparte)
    t = M.part('teeth', voxel=0.0012, detail=0.3, symmetric=False, tris=420)
    rng = np.random.default_rng(7)
    sx = [p[0] for p in smile]; sy = [p[1] for p in smile]; sz = [p[2] for p in smile]
    for i, x in enumerate([-0.05, -0.034, -0.017, 0.0, 0.016, 0.033, 0.05]):
        if i == 4:
            continue   # le falta uno
        y = np.interp(x, sx, sy) + 0.005; zt = np.interp(x, sx, sz) + 0.007
        hgt = 0.009 + rng.random() * 0.005
        t.add(L.box((x, y, zt - hgt * 0.5), (0.0052, 0.003, hgt * 0.5), rot=(6, rng.normal(0, 10), rng.normal(0, 12)), r=0.0021), K, bones='head')
    for x in (-0.03, 0.026):
        y = np.interp(x, sx, sy) + 0.004; z = np.interp(x, sx, sz)
        t.add(L.rcone((x, y, z - 0.01), (x * 1.08, y - 0.002, z + 0.003), 0.0042, 0.0011), K, bones='jaw')

    M.skel = Sk
    return M


if __name__ == '__main__' or True:
    if VARIANT == 'verde':
        M = build_duende()
        pose = {'upper_arm.L': (0, 0, 35), 'lower_arm.L': (70, 0, 0), 'upper_arm.R': (-50, 0, 0), 'upper_leg.L': (-45, 0, 0),
                'lower_leg.L': (60, 0, 0), 'head': (0, 0, 25), 'jaw': (25, 0, 0), 'ear.L': (0, 0, 30), 'hat.2': (30, 0, 0)} if os.environ.get('POSE') else None
        M.build(pose_test=pose)
