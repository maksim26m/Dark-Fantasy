"""
lib_creature.py - Libreria comun para modelar criaturas y NPCs de DUERMEVELA por script (Blender 5.3, modo fondo).

Flujo (todo reproducible, sin intervencion manual):
  1. Modelado "esculpido" con campos de distancia (SDF) en numpy: primitivas organicas (esferas, elipsoides,
     conos redondeados, tubos por spline, cajas, toros...) que se UNEN con mezcla suave (smooth-min), se restan
     (bocas, cuencas) o se intersecan. Cada primitiva lleva el material de su rol y los huesos a los que pesa.
  2. Voxelizado + "surface nets" (equivale a un voxel remesh) -> malla organica cerrada y sin agujeros.
  3. Suavizado de Taubin + proyeccion sobre la superficie exacta del SDF (conserva el volumen y el detalle).
  4. Decimado (Decimate collapse de Blender, simetrico en X) hasta el presupuesto de triangulos de TECH.md.
  5. Materiales Principled por rol (Base Color en el nodo), asignados por region del SDF.
  6. Esqueleto humanoide de TECH.md (o uno a medida), pesos por primitiva (o automaticos de Blender),
     ojos como mallas aparte (eye.L / eye.R) y props con parent de hueso (weapon -> hand.R).
  7. Exportacion GLB (Y-up, export_apply) y exportacion opcional de una pose de prueba para validar el skinning.

Tambien incluye utilidades nativas de Blender (metaballs, join + voxel remesh, suavizado, decimado, pesos
automaticos) para piezas que convenga hacer asi.

Convenciones (TECH.md): metros, origen en el suelo entre los pies, frente hacia -Y, izquierda del personaje = +X.
"""
import bpy, bmesh, math, os, sys, time
import numpy as np
from mathutils import Vector, Matrix, Euler

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
SCRATCH = os.environ.get('CREATURE_SCRATCH', '/tmp')
BIG = 1e3


def log(*a):
    print('[creature]', *a, flush=True)

# ----------------------------------------------------------------------------------------------------------
# Utilidades basicas
# ----------------------------------------------------------------------------------------------------------

def A(v):
    return np.asarray(v, dtype=np.float64)


def srgb_to_lin(c):
    c = np.asarray(c, float)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def hexcol(h, alpha=1.0):
    """'#RRGGBB' (sRGB) -> RGBA lineal para los nodos de Blender."""
    h = h.lstrip('#')
    rgb = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    lin = srgb_to_lin(rgb)
    return (float(lin[0]), float(lin[1]), float(lin[2]), alpha)


def rotm(rot):
    """Rotacion: None, matriz 3x3 o Euler XYZ en grados -> matriz 3x3 (mundo <- local)."""
    if rot is None:
        return None
    r = np.asarray(rot, float)
    if r.shape == (3, 3):
        return r
    return np.array(Euler([math.radians(a) for a in r], 'XYZ').to_matrix())


def align_z(d, up=(0, 0, 1)):
    """Matriz cuyo eje local Z apunta en la direccion d."""
    z = A(d) / np.linalg.norm(d)
    u = A(up)
    if abs(np.dot(u, z)) > 0.95:
        u = A((0, -1, 0)) if abs(z[1]) < 0.95 else A((1, 0, 0))
    x = np.cross(u, z); x /= np.linalg.norm(x)
    y = np.cross(z, x)
    return np.stack([x, y, z], axis=1)


def LR(s):
    """+1 -> 'L' (izquierda del personaje, +X), -1 -> 'R'."""
    return 'L' if s > 0 else 'R'


def mirror(p, s):
    p = A(p).copy(); p[..., 0] *= s; return p


def lerp(a, b, t):
    return A(a) + (A(b) - A(a)) * t


def spline(pts, n=8, radii=None):
    """Catmull-Rom por los puntos de control; devuelve puntos densos (y radios interpolados)."""
    P = A(pts)
    ext = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    out, rad = [], []
    R = None
    if radii is not None:
        R = A(radii); R = np.concatenate([[2 * R[0] - R[1]], R, [2 * R[-1] - R[-2]]])
    for i in range(1, len(ext) - 2):
        p0, p1, p2, p3 = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
        for j in range(n):
            t = j / n
            t2, t3 = t * t, t * t * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
            if R is not None:
                r0, r1, r2, r3 = R[i - 1], R[i], R[i + 1], R[i + 2]
                rad.append(max(1e-4, 0.5 * ((2 * r1) + (-r0 + r2) * t + (2 * r0 - 5 * r1 + 4 * r2 - r3) * t2 + (-r0 + 3 * r1 - 3 * r2 + r3) * t3)))
    out.append(P[-1])
    if R is not None:
        rad.append(R[-2])
        return np.array(out), np.array(rad)
    return np.array(out)

# ----------------------------------------------------------------------------------------------------------
# Ruido (value noise vectorizado)
# ----------------------------------------------------------------------------------------------------------

def _hash3(ix, iy, iz, seed):
    h = (ix * 73856093) ^ (iy * 19349663) ^ (iz * 83492791) ^ (seed * 2654435761 + 1013904223)
    h = h & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    h = h ^ (h >> 16)
    return (h & 0xFFFFFF).astype(np.float64) / float(0xFFFFFF)


def vnoise(P, freq=1.0, seed=0):
    Q = np.asarray(P, np.float64) * freq
    i0 = np.floor(Q).astype(np.int64)
    f = Q - i0
    u = f * f * (3 - 2 * f)
    acc = 0.0
    for dx in (0, 1):
        wx = u[:, 0] if dx else 1 - u[:, 0]
        for dy in (0, 1):
            wy = u[:, 1] if dy else 1 - u[:, 1]
            for dz in (0, 1):
                wz = u[:, 2] if dz else 1 - u[:, 2]
                acc = acc + wx * wy * wz * _hash3(i0[:, 0] + dx, i0[:, 1] + dy, i0[:, 2] + dz, seed)
    return acc * 2.0 - 1.0


def fbm(P, freq=1.0, octaves=3, seed=0):
    s, a, tot = 0.0, 1.0, 0.0
    for o in range(octaves):
        s = s + a * vnoise(P, freq * (2 ** o), seed + o * 17)
        tot += a; a *= 0.5
    return s / tot

# ----------------------------------------------------------------------------------------------------------
# Primitivas SDF. Cada una es un Prim(fn, lo, hi): fn(P (N,3)) -> distancia (N,), y su caja envolvente.
# ----------------------------------------------------------------------------------------------------------

def _norm(q):
    return np.sqrt((q * q).sum(1))


class Prim:
    def __init__(self, fn, lo, hi):
        self.fn = fn
        self.lo = A(lo)
        self.hi = A(hi)

    def __call__(self, P):
        return self.fn(P)

    # --- modificadores ---
    def shell(self, t):
        """Cascara de grosor 2t (para capas, ropa hueca, alas de sombrero...)."""
        f = self.fn
        return Prim(lambda P: np.abs(f(P)) - t, self.lo - t, self.hi + t)

    def inflate(self, r):
        f = self.fn
        return Prim(lambda P: f(P) - r, self.lo - r, self.hi + r)

    def noise(self, amp, freq, seed=0, octaves=2):
        """Desplazamiento organico (bultos, ondulaciones)."""
        f = self.fn
        return Prim(lambda P: f(P) - amp * fbm(P, freq, octaves, seed), self.lo - amp, self.hi + amp)

    def displace(self, g, amp):
        """d - g(P); |g| <= amp."""
        f = self.fn
        return Prim(lambda P: f(P) - g(P), self.lo - amp, self.hi + amp)

    def squash(self, center, scale, rot=None):
        """Escalado no uniforme alrededor de center (en los ejes de rot)."""
        c = A(center); s = A(scale); R = rotm(rot)
        if R is None:
            R = np.eye(3)
        f = self.fn
        smin_ = float(s.min())

        def fn(P):
            q = (P - c) @ R          # a ejes locales
            q = q / s
            return f(q @ R.T + c) * smin_
        # caja: transforma las esquinas de la caja original
        corners = np.array([[x, y, z] for x in (self.lo[0], self.hi[0]) for y in (self.lo[1], self.hi[1]) for z in (self.lo[2], self.hi[2])])
        q = ((corners - c) @ R) * s
        w = q @ R.T + c
        return Prim(fn, w.min(0), w.max(0))

    def move(self, t):
        t = A(t); f = self.fn
        return Prim(lambda P: f(P - t), self.lo + t, self.hi + t)


def sphere(c, r):
    c = A(c)
    return Prim(lambda P: _norm(P - c) - r, c - r, c + r)


def ellipsoid(c, r, rot=None):
    c = A(c); r = A(r); R = rotm(rot)
    r2 = r * r

    def fn(P):
        q = P - c
        if R is not None:
            q = q @ R
        k0 = _norm(q / r); k1 = _norm(q / r2)
        return k0 * (k0 - 1.0) / np.maximum(k1, 1e-9)
    if R is None:
        ext = r
    else:
        ext = np.sqrt(((R * r[None, :]) ** 2).sum(1))
    return Prim(fn, c - ext, c + ext)


def rcone(a, b, ra, rb):
    """Cono redondeado (capsula conica) exacto entre a y b con radios ra y rb."""
    a = A(a); b = A(b)
    ba = b - a
    l2 = float(np.dot(ba, ba))
    rr = ra - rb
    if l2 < 1e-12 or rr * rr >= l2 * 0.999:
        return sphere(a if ra >= rb else b, max(ra, rb))
    a2 = l2 - rr * rr
    il2 = 1.0 / l2

    def fn(P):
        pa = P - a
        y = pa @ ba
        z = y - l2
        xv = pa * l2 - np.outer(y, ba)
        x2 = (xv * xv).sum(1)
        y2 = y * y * l2
        z2 = z * z * l2
        k = np.sign(rr) * rr * rr * x2
        d3 = (np.sqrt(np.maximum(x2 * a2 * il2, 0)) + y * rr) * il2 - ra
        d1 = np.sqrt(x2 + z2) * il2 - rb
        d2 = np.sqrt(x2 + y2) * il2 - ra
        return np.where(np.sign(z) * a2 * z2 > k, d1, np.where(np.sign(y) * a2 * y2 < k, d2, d3))
    lo = np.minimum(a - ra, b - rb); hi = np.maximum(a + ra, b + rb)
    return Prim(fn, lo, hi)


def capsule(a, b, r):
    return rcone(a, b, r, r)


def tube(pts, radii, n=None):
    """Tubo organico por una polilinea (o spline si n) con radio variable: union de conos redondeados."""
    P = A(pts); R = np.broadcast_to(A(radii), (len(P),)).astype(float)
    if n:
        P, R = spline(P, n, R)
    segs = [rcone(P[i], P[i + 1], R[i], R[i + 1]) for i in range(len(P) - 1)]
    lo = np.min([s.lo for s in segs], 0); hi = np.max([s.hi for s in segs], 0)

    def fn(Q):
        d = np.full(len(Q), BIG)
        for s in segs:
            m = np.all((Q >= s.lo) & (Q <= s.hi), axis=1)
            if m.any():
                idx = np.nonzero(m)[0]
                d[idx] = np.minimum(d[idx], s.fn(Q[idx]))
        # fuera de todas las cajas: distancia aproximada (para el signo basta)
        return d
    pr = Prim(fn, lo, hi)
    pr.segs = segs
    return pr


def capcone(a, b, ra, rb):
    """Cono truncado exacto (bordes vivos) entre a y b."""
    a = A(a); b = A(b)
    ba = b - a
    baba = float(np.dot(ba, ba))
    rba = rb - ra

    def fn(P):
        pa = P - a
        papa = (pa * pa).sum(1)
        paba = (pa @ ba) / baba
        x = np.sqrt(np.maximum(papa - paba * paba * baba, 0))
        cax = np.maximum(0.0, x - np.where(paba < 0.5, ra, rb))
        cay = np.abs(paba - 0.5) - 0.5
        k = rba * rba + baba
        f = np.clip((rba * (x - ra) + paba * baba) / k, 0.0, 1.0)
        cbx = x - ra - f * rba
        cby = paba - f
        s = np.where((cbx < 0.0) & (cay < 0.0), -1.0, 1.0)
        return s * np.sqrt(np.minimum(cax * cax + cay * cay * baba, cbx * cbx + cby * cby * baba))
    m = max(ra, rb)
    return Prim(fn, np.minimum(a, b) - m, np.maximum(a, b) + m)


def cyl(a, b, r, rr=0.0):
    """Cilindro entre a y b, con canto redondeado rr."""
    if rr <= 0:
        return capcone(a, b, r, r)
    a = A(a); b = A(b); d = (b - a) / np.linalg.norm(b - a)
    return capcone(a + d * rr, b - d * rr, r - rr, r - rr).inflate(rr)


def roundcone_cap(a, b, ra, rb, rr=0.0):
    if rr <= 0:
        return capcone(a, b, ra, rb)
    a = A(a); b = A(b); d = (b - a) / np.linalg.norm(b - a)
    return capcone(a + d * rr, b - d * rr, max(ra - rr, 1e-4), max(rb - rr, 1e-4)).inflate(rr)


def box(c, half, rot=None, r=0.0):
    c = A(c); h = A(half); R = rotm(rot)

    def fn(P):
        q = P - c
        if R is not None:
            q = q @ R
        q = np.abs(q) - (h - r)
        out = _norm(np.maximum(q, 0))
        inn = np.minimum(q.max(1), 0)
        return out + inn - r
    ext = h if R is None else np.abs(R) @ h
    return Prim(fn, c - ext, c + ext)


def torus(c, Rmaj, r, rot=None):
    """Toro con el anillo en el plano XY local."""
    c = A(c); M = rotm(rot)

    def fn(P):
        q = P - c
        if M is not None:
            q = q @ M
        qx = np.sqrt(q[:, 0] ** 2 + q[:, 1] ** 2) - Rmaj
        return np.sqrt(qx * qx + q[:, 2] ** 2) - r
    e = Rmaj + r
    return Prim(fn, c - e, c + e)


def halfspace(p0, n):
    """Semiespacio: negativo en el lado contrario a la normal n."""
    p0 = A(p0); n = A(n) / np.linalg.norm(n)
    return Prim(lambda P: (P - p0) @ n, (-BIG, -BIG, -BIG), (BIG, BIG, BIG))


def custom(fn, lo, hi):
    return Prim(fn, lo, hi)


def smin(a, b, k):
    if k <= 0:
        return np.minimum(a, b)
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0.0, 1.0)
    return b + (a - b) * h - k * h * (1.0 - h)


def smax(a, b, k):
    return -smin(-a, -b, k)


def union(prims, k=0.0):
    """Union (suave) de varias primitivas como una sola (util para regiones de pintura o pesos)."""
    lo = np.min([p.lo for p in prims], 0) - k; hi = np.max([p.hi for p in prims], 0) + k

    def fn(P):
        d = np.full(len(P), BIG)
        for p in prims:
            m = np.all((P >= p.lo - 1.5 * k) & (P <= p.hi + 1.5 * k), axis=1)
            if m.any():
                i = np.nonzero(m)[0]
                d[i] = smin(d[i], p.fn(P[i]), k)
        return d
    return Prim(fn, lo, hi)


def intersect(p1, p2, k=0.0):
    lo = np.maximum(p1.lo, p2.lo); hi = np.minimum(p1.hi, p2.hi)
    return Prim(lambda P: smax(p1.fn(P), p2.fn(P), k), lo, hi)


def subtract(p1, p2, k=0.0):
    return Prim(lambda P: smax(p1.fn(P), -p2.fn(P), k), p1.lo, p1.hi)


def scatter_on(prim, n, seed=0, region=None, lo=None, hi=None):
    """Puntos aleatorios sobre la superficie de una primitiva (p.ej. para verrugas).
    region(P)->bool filtra donde se aceptan."""
    rng = np.random.default_rng(seed)
    lo = prim.lo if lo is None else A(lo); hi = prim.hi if hi is None else A(hi)
    P = lo + rng.random((n * 40, 3)) * (hi - lo)
    for _ in range(12):
        d = prim(P)
        e = 1e-4
        g = np.stack([(prim(P + A([e, 0, 0])) - d) / e, (prim(P + A([0, e, 0])) - d) / e, (prim(P + A([0, 0, e])) - d) / e], 1)
        gn = np.maximum((g * g).sum(1), 1e-12)
        P = P - (d / gn)[:, None] * g
    d = np.abs(prim(P))
    ok = d < 1e-3
    if region is not None:
        ok &= region(P)
    P = P[ok]
    # separa puntos (poisson aproximado)
    keep = []
    if len(P) == 0:
        return np.zeros((0, 3))
    minsep = (np.prod(hi - lo) ** (1 / 3)) / (n ** 0.5) * 0.6
    for p in P:
        if all(np.linalg.norm(p - q) > minsep for q in keep):
            keep.append(p)
        if len(keep) >= n:
            break
    return np.array(keep)


# ----------------------------------------------------------------------------------------------------------
# Anatomia y ropa (ayudantes de alto nivel)
# ----------------------------------------------------------------------------------------------------------

def unit(v):
    v = A(v); return v / (np.linalg.norm(v) + 1e-12)


def frame(f, side_hint):
    """Base ortonormal (t, n, f): f principal, t lo mas parecido a side_hint, n = f x t."""
    f = unit(f); t = A(side_hint) - f * np.dot(side_hint, f); t = unit(t)
    n = np.cross(f, t)
    return t, n, f


def rot_toward(d, n, ang):
    """Gira el vector d hacia n un angulo (grados)."""
    a = math.radians(ang); return unit(A(d) * math.cos(a) + A(n) * math.sin(a))


def hand(part, wrist, d, thumb_dir, mat, bones, palm=(0.05, 0.05, 0.022), fingers=3, flen=0.055, fr=0.008,
         curl=22, spread=10, knob=1.15, k=None, claw=0.0, claw_mat=None, thumb=True, fingertip=0.6, flens=None,
         thumb_len=None):
    """Mano: palma + dedos (tubos con nudillos) + pulgar + garras opcionales. d = direccion antebrazo->dedos,
    thumb_dir = hacia donde queda el pulgar. Los dedos se curvan hacia la palma (lado -n)."""
    t, n, f = frame(d, thumb_dir)
    n = -n   # n: normal de la palma (hacia donde se cierran los dedos)
    pl, pw, pt = palm
    w = A(wrist)
    k = fr * 1.2 if k is None else k
    R = np.stack([t, n, f], 1)
    part.add(ellipsoid(w + f * pl * 0.5, (pw * 0.5, pt * 0.5, pl * 0.55), R), mat, k=k * 1.5, bones=bones)
    tips = []
    for i in range(fingers):
        u = (i - (fingers - 1) / 2) / max(fingers - 1, 1)     # -0.5 .. 0.5
        o = u * pw * 0.78 - pw * 0.06
        b = w + f * pl * 0.92 + t * o
        a = math.radians(u * spread * 2)
        dr = unit(f * math.cos(a) + t * math.sin(a))
        L = (flens[i] if flens else flen) * (1 - 0.18 * abs(u) * 2)
        segs = [0.42, 0.33, 0.25]
        pts = [b]; p = b; dd = dr
        for j, sl in enumerate(segs):
            dd = rot_toward(dd, n, curl)
            p = p + dd * L * sl; pts.append(p)
        rads = [fr, fr * knob, fr * 0.92 * knob, fr * fingertip]
        part.add(tube(pts, rads), mat, k=k, bones=bones)
        if claw > 0:
            part.add(rcone(pts[-1] - dd * fr * 0.3, pts[-1] + rot_toward(dd, n, 25) * claw, fr * 0.6, fr * 0.08), claw_mat or mat, k=fr * 0.25, bones=bones)
        tips.append(pts[-1])
    if thumb:
        tl = thumb_len or flen * 0.75
        b = w + f * pl * 0.28 + t * pw * 0.42
        dr = unit(f * 0.55 + t * 0.75 + n * 0.25)
        p1 = b + dr * tl * 0.5
        d2 = rot_toward(dr, n, curl * 1.2)
        p2 = p1 + d2 * tl * 0.5
        part.add(tube([b, p1, p2], [fr * 1.25, fr * knob * 1.1, fr * fingertip * 1.1]), mat, k=k, bones=bones)
        if claw > 0:
            part.add(rcone(p2 - d2 * fr * 0.3, p2 + rot_toward(d2, n, 25) * claw * 0.8, fr * 0.65, fr * 0.08), claw_mat or mat, k=fr * 0.25, bones=bones)
    return tips


def foot(part, ankle, mat, bones, length=0.15, width=0.055, height=0.05, toes=3, toe_len=0.045, toe_r=0.011,
         claw=0.0, claw_mat=None, splay=12, k=0.015, side=1, toe_up=10, heel=1.0):
    """Pie grande de cuento (frente -Y): talon, empeine, bola y dedos con garras opcionales."""
    a = A(ankle)
    x = a[0]; y = a[1]
    part.add(ellipsoid((x, y + length * 0.08, height * 0.5), (width * 0.42, width * 0.5 * heel, height * 0.55)), mat, k=k, bones=bones)
    part.add(ellipsoid((x + side * width * 0.05, y - length * 0.3, height * 0.42), (width * 0.48, length * 0.38, height * 0.45)), mat, k=k, bones=bones)
    ball = A((x + side * width * 0.08, y - length * 0.62, height * 0.3))
    part.add(ellipsoid(ball, (width * 0.55, length * 0.2, height * 0.32)), mat, k=k, bones=bones)
    for i in range(toes):
        u = (i - (toes - 1) / 2) / max(toes - 1, 1)
        b = ball + A((u * width * 0.75, -length * 0.1, -height * 0.02))
        ang = math.radians(u * splay * 2 + side * 4)
        dr = A((math.sin(ang), -math.cos(ang), 0))
        L = toe_len * (1 - 0.25 * abs(u))
        p1 = b + dr * L * 0.55 + A((0, 0, 0.004))
        p2 = p1 + rot_toward(dr, (0, 0, 1), -toe_up) * L * 0.45
        p2[2] = max(p2[2], toe_r * 0.6)
        r = toe_r * (1 - 0.2 * abs(u))
        part.add(tube([b, p1, p2], [r * 1.1, r * 1.05, r * 0.75]), mat, k=k * 0.6, bones=bones)
        if claw > 0:
            part.add(rcone(p2, p2 + rot_toward(dr, (0, 0, -1), 25) * claw, r * 0.6, r * 0.08), claw_mat or mat, k=r * 0.2, bones=bones)


def tri_wave(x):
    return 2 * np.abs(x - np.floor(x + 0.5))


def ragged(origin, axis, h0, amp, n, keep='above', seed=0, sharp=1.4, jitter=0.5, wob=0.0, wobf=20.0, up_hint=(0, -1, 0)):
    """Region con borde harapiento (picos). keep='above': conserva lo que esta por encima del borde segun axis.
    Para usar con intersect(forma, ragged(...))."""
    o = A(origin); ax = unit(axis)
    t, n_, f = frame(ax, up_hint)
    rng = np.random.default_rng(seed)
    ph = rng.random()
    lens = 0.35 + rng.random(max(n, 1) + 2) * jitter * 2

    def fn(P):
        q = P - o
        h = q @ ax
        th = np.arctan2(q @ n_, q @ t)
        x = th / (2 * np.pi) * n + ph
        tooth = np.floor(x).astype(np.int64) % n
        hem = h0 - amp * lens[tooth] * tri_wave(x) ** sharp
        if wob > 0:
            hem = hem + wob * vnoise(P, wobf, seed)
        return (hem - h) if keep == 'above' else (h - hem)
    return Prim(fn, (-BIG, -BIG, -BIG), (BIG, BIG, BIG))


def clean_islands(T, M, iters=2):
    """Caras sueltas de otro material (rodeadas por otro) -> material de sus vecinas."""
    nT = len(T)
    E = np.vstack([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]); Fi = np.tile(np.arange(nT), 3)
    Es = np.sort(E, 1); key = Es[:, 0] * (T.max() + 2) + Es[:, 1]
    o = np.argsort(key, kind='stable'); ks = key[o]
    same = np.nonzero(ks[1:] == ks[:-1])[0]
    a = Fi[o[same]]; b = Fi[o[same + 1]]
    nb = np.full((nT, 3), -1)
    cnt = np.zeros(nT, int)
    for x, y in ((a, b), (b, a)):
        for i in range(len(x)):
            if cnt[x[i]] < 3:
                nb[x[i], cnt[x[i]]] = y[i]; cnt[x[i]] += 1
    M = M.copy()
    for _ in range(iters):
        nm = np.where(nb >= 0, M[np.maximum(nb, 0)], -1)
        same_as_me = (nm == M[:, None]).sum(1)
        # mayoria de vecinos con otro material
        alt = np.where(nm[:, 0] >= 0, nm[:, 0], nm[:, 1])
        maj = np.where((nm[:, 0] == nm[:, 1]) | (nm[:, 0] == nm[:, 2]), nm[:, 0], np.where(nm[:, 1] == nm[:, 2], nm[:, 1], -1))
        flip = (same_as_me == 0) & (maj >= 0)
        M = np.where(flip, maj, M)
    return M

# ----------------------------------------------------------------------------------------------------------
# Surface nets (voxel remesh de un campo SDF)
# ----------------------------------------------------------------------------------------------------------

def surface_nets(F, origin, h):
    S = F < 0
    nx, ny, nz = F.shape
    c = [S[dx:nx - 1 + dx, dy:ny - 1 + dy, dz:nz - 1 + dz] for dx in (0, 1) for dy in (0, 1) for dz in (0, 1)]
    anyin = c[0].copy(); allin = c[0].copy()
    for a in c[1:]:
        anyin |= a; allin &= a
    active = anyin & ~allin
    del c, anyin, allin
    cells = np.argwhere(active).astype(np.int64)
    K = len(cells)
    if K == 0:
        return np.zeros((0, 3)), np.zeros((0, 4), np.int64)
    idx = np.full(active.shape, -1, np.int64)
    idx[active] = np.arange(K)
    acc = np.zeros((K, 3)); cnt = np.zeros(K)
    ci, cj, ck = cells[:, 0], cells[:, 1], cells[:, 2]
    # 12 aristas de cada celda
    for axis in range(3):
        for u in (0, 1):
            for v in (0, 1):
                o0 = [0, 0, 0]
                others = [ax for ax in range(3) if ax != axis]
                o0[others[0]] = u; o0[others[1]] = v
                o1 = list(o0); o1[axis] = 1
                f0 = F[ci + o0[0], cj + o0[1], ck + o0[2]].astype(np.float64)
                f1 = F[ci + o1[0], cj + o1[1], ck + o1[2]].astype(np.float64)
                cr = (f0 < 0) != (f1 < 0)
                t = np.where(cr, f0 / np.where(cr, f0 - f1, 1.0), 0.0)
                pos = np.zeros((K, 3)); pos[:, :] = o0
                pos[:, axis] = t
                acc += np.where(cr[:, None], pos, 0.0)
                cnt += cr
    verts = origin + (cells + acc / np.maximum(cnt, 1)[:, None]) * h
    quads = []
    # aristas del grid con cambio de signo -> quad entre las 4 celdas que la rodean
    for axis in range(3):
        sl0 = [slice(None)] * 3; sl1 = [slice(None)] * 3
        sl0[axis] = slice(0, -1); sl1[axis] = slice(1, None)
        s0 = S[tuple(sl0)]; s1 = S[tuple(sl1)]
        E = s0 != s1
        others = [ax for ax in range(3) if ax != axis]
        # las aristas en el borde no tienen 4 celdas
        for ax in others:
            sl = [slice(None)] * 3; sl[ax] = 0; E[tuple(sl)] = False
            sl[ax] = -1; E[tuple(sl)] = False
        e = np.argwhere(E)
        inside_low = s0[e[:, 0], e[:, 1], e[:, 2]]
        a_, b_ = (axis + 1) % 3, (axis + 2) % 3   # orden ciclico -> normal hacia +axis
        def cell(da, db):
            q = e.copy(); q[:, a_] -= da; q[:, b_] -= db
            return idx[q[:, 0], q[:, 1], q[:, 2]]
        v0 = cell(1, 1); v1 = cell(0, 1); v2 = cell(0, 0); v3 = cell(1, 0)
        Q = np.stack([v0, v1, v2, v3], 1)
        Q[~inside_low] = Q[~inside_low][:, ::-1]
        quads.append(Q)
    Q = np.vstack(quads)
    Q = Q[(Q >= 0).all(1)]
    return verts, Q


def mesh_edges(F):
    n = F.shape[1]
    E = np.vstack([F[:, [i, (i + 1) % n]] for i in range(n)])
    E.sort(1)
    key = E[:, 0] * (E.max() + 1) + E[:, 1]
    _, u = np.unique(key, return_index=True)
    return E[u]


def taubin(V, E, iters=4, lam=0.5, mu=-0.53, fixed=None):
    n = len(V)
    deg = np.bincount(E[:, 0], minlength=n) + np.bincount(E[:, 1], minlength=n)
    deg = np.maximum(deg, 1)[:, None]
    for _ in range(iters):
        for f in (lam, mu):
            S = np.zeros_like(V)
            for c in range(3):
                S[:, c] = np.bincount(E[:, 0], weights=V[E[:, 1], c], minlength=n) + np.bincount(E[:, 1], weights=V[E[:, 0], c], minlength=n)
            L = S / deg - V
            if fixed is not None:
                L[fixed] = 0
            V = V + f * L
    return V

# ----------------------------------------------------------------------------------------------------------
# Part: un grupo SDF que se convierte en una malla (cuerpo, ropa, sombrero, prop...)
# ----------------------------------------------------------------------------------------------------------

class Op:
    __slots__ = ('mode', 'prim', 'k', 'mat', 'bones', 'wblend')

    def __init__(self, mode, prim, k, mat, bones, wblend):
        self.mode, self.prim, self.k, self.mat, self.bones, self.wblend = mode, prim, k, mat, bones, wblend


class Part:
    def __init__(self, model, name, voxel, mat=None, detail=1.0, skinned=True, symmetric=True, normals='sdf',
                 smooth_iters=3, bone=None, tris=None, sharp_angle=None, snap=True):
        self.model = model; self.name = name; self.h = voxel
        self.defmat = mat; self.detail = detail; self.skinned = skinned; self.symmetric = symmetric
        self.normals = normals; self.smooth_iters = smooth_iters; self.bone = bone; self.tris = tris
        self.sharp_angle = sharp_angle; self.snap = snap
        self.ops = []; self.wpaints = []; self.focuses = []
        self.focus_factor = 0.03
        self.origin = None   # para props: origen del objeto (empunadura)

    # --- construccion ---
    def _m(self, mat):
        mat = mat or self.defmat
        if mat is None:
            raise ValueError('material requerido en ' + self.name)
        return self.model.mi(mat)

    def add(self, prim, mat=None, k=0.0, bones=None, wblend=None):
        self.ops.append(Op('add', prim, k, self._m(mat), bones, wblend)); return prim

    def sub(self, prim, k=0.0, mat=None):
        self.ops.append(Op('sub', prim, k, self.model.mi(mat) if mat else None, None, None)); return prim

    def inter(self, prim, k=0.0):
        self.ops.append(Op('int', prim, k, None, None, None)); return prim

    def paint(self, prim, mat):
        self.ops.append(Op('paint', prim, 0.0, self.model.mi(mat), None, None)); return prim

    def focus(self, prim, strength=0.65, falloff=0.02):
        """Zona que el decimado debe respetar mas (cara, manos...)."""
        self.focuses.append((prim, strength, falloff)); return prim

    def wpaint(self, prim, bone, falloff=0.02, amount=1.0):
        """Fuerza pesos hacia 'bone' dentro de la region (borde suave de ancho falloff)."""
        self.wpaints.append((prim, bone, falloff, amount)); return prim

    # --- evaluacion ---
    def eval_points(self, P):
        P = np.asarray(P, np.float64)
        N = len(P)
        d = np.full(N, BIG); m = np.full(N, self._first_mat(), np.int32)
        for op in self.ops:
            pr = op.prim; k = op.k
            marg = 1.5 * k + 1e-4
            sel = np.all((P >= pr.lo - marg) & (P <= pr.hi + marg), axis=1)
            if op.mode == 'int':
                dp = np.full(N, BIG)
                if sel.any():
                    i = np.nonzero(sel)[0]; dp[i] = pr.fn(P[i])
                d = smax(d, dp, k)
                continue
            if not sel.any():
                continue
            i = np.nonzero(sel)[0]
            dp = pr.fn(P[i]); do = d[i]
            if op.mode == 'add':
                m[i] = np.where(dp < do, op.mat, m[i]); d[i] = smin(do, dp, k)
            elif op.mode == 'sub':
                if op.mat is not None:
                    m[i] = np.where(-dp > do, op.mat, m[i])
                d[i] = smax(do, -dp, k)
            elif op.mode == 'paint':
                m[i] = np.where(dp < 0, op.mat, m[i])
        return d, m

    def _first_mat(self):
        for op in self.ops:
            if op.mode == 'add':
                return op.mat
        return 0

    def dist_grad(self, P, eps):
        d, _ = self.eval_points(P)
        K = np.array([[1, -1, -1], [-1, -1, 1], [-1, 1, -1], [1, 1, 1]], float)
        g = np.zeros_like(P)
        for kv in K:
            dk, _ = self.eval_points(P + kv * eps)
            g += kv[None, :] * dk[:, None]
        g /= (4 * eps)
        return d, g

    def bbox(self):
        lo = np.array([BIG] * 3); hi = -lo
        for op in self.ops:
            if op.mode == 'add':
                lo = np.minimum(lo, op.prim.lo - op.k); hi = np.maximum(hi, op.prim.hi + op.k)
        return lo, hi

    def eval_grid(self):
        h = self.h
        lo, hi = self.bbox()
        lo = lo - 3 * h; hi = hi + 3 * h
        n = np.ceil((hi - lo) / h).astype(int) + 1
        log(f'  {self.name}: grid {n.tolist()} ({np.prod(n)/1e6:.1f} M) voxel {h*1000:.1f} mm, {len(self.ops)} ops')
        F = np.full(tuple(n), BIG, np.float32)
        M = np.full(tuple(n), self._first_mat(), np.int16)
        axes = [lo[a] + np.arange(n[a]) * h for a in range(3)]
        for op in self.ops:
            pr = op.prim; k = op.k
            marg = 1.5 * k + h
            plo = pr.lo - marg; phi = pr.hi + marg
            i0 = np.clip(np.floor((plo - lo) / h).astype(int), 0, n); i1 = np.clip(np.ceil((phi - lo) / h).astype(int) + 1, 0, n)
            if op.mode == 'int':
                Fn = np.full(tuple(n), BIG, np.float32)
            if np.any(i1 <= i0):
                if op.mode == 'int':
                    F = Fn
                continue
            sl = tuple(slice(i0[a], i1[a]) for a in range(3))
            X, Y, Z = np.meshgrid(axes[0][sl[0]], axes[1][sl[1]], axes[2][sl[2]], indexing='ij')
            P = np.stack([X.ravel(), Y.ravel(), Z.ravel()], 1)
            del X, Y, Z
            dp = pr.fn(P).reshape(tuple(i1 - i0)).astype(np.float32)
            del P
            do = F[sl]
            if op.mode == 'add':
                M[sl] = np.where(dp < do, op.mat, M[sl]); F[sl] = smin(do, dp, k)
            elif op.mode == 'sub':
                if op.mat is not None:
                    M[sl] = np.where(-dp > do, op.mat, M[sl])
                F[sl] = smax(do, -dp, k)
            elif op.mode == 'int':
                Fn[sl] = smax(do, dp, k); F = Fn
            elif op.mode == 'paint':
                M[sl] = np.where(dp < 0, op.mat, M[sl])
        return F, M, lo

    def mesh_hi(self):
        """Malla de alta resolucion (verts, quads) suavizada y proyectada sobre el SDF."""
        t0 = time.time()
        F, M, lo = self.eval_grid()
        V, Q = surface_nets(F, lo, self.h)
        del F, M
        E = mesh_edges(Q)
        for it in range(self.smooth_iters):
            V = taubin(V, E, 2)
            V = self.project(V, 1)
        log(f'  {self.name}: {len(V)} verts, {len(Q)} quads ({time.time()-t0:.1f}s)')
        return V, Q

    def project(self, V, iters=1):
        h = self.h
        for _ in range(iters):
            d, g = self.dist_grad(V, h * 0.5)
            gn2 = (g * g).sum(1) + 1e-12
            step = (d / gn2)[:, None] * g
            sl = np.sqrt((step * step).sum(1))
            s = np.minimum(1.0, h / (sl + 1e-12))
            V = V - step * s[:, None]
        return V

# ----------------------------------------------------------------------------------------------------------
# Esqueleto
# ----------------------------------------------------------------------------------------------------------

class Skel:
    def __init__(self):
        self.bones = {}   # nombre -> dict(head, tail, parent, deform, zdir)
        self.order = []

    def add(self, name, head, tail, parent=None, deform=True, zdir=None):
        self.bones[name] = dict(head=A(head), tail=A(tail), parent=parent, deform=deform, zdir=zdir)
        if name not in self.order:
            self.order.append(name)
        return name

    def chain(self, prefix, pts, parent, deform=True, zdir=None):
        names = []
        for i in range(len(pts) - 1):
            nm = f'{prefix}.{i + 1}'
            self.add(nm, pts[i], pts[i + 1], parent if i == 0 else names[-1], deform, zdir)
            names.append(nm)
        return names

    def seg(self, name):
        b = self.bones[name]; return b['head'], b['tail']

    def deform_names(self):
        return [n for n in self.order if self.bones[n]['deform']]

    def build(self, name='Armature'):
        ad = bpy.data.armatures.new(name)
        ob = bpy.data.objects.new(name, ad)
        bpy.context.scene.collection.objects.link(ob)
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
        bpy.ops.object.mode_set(mode='EDIT')
        ebs = {}
        for n in self.order:
            b = self.bones[n]
            eb = ad.edit_bones.new(n)
            eb.head = Vector(b['head']); eb.tail = Vector(b['tail'])
            eb.use_deform = b['deform']
            d = b['tail'] - b['head']; d = d / (np.linalg.norm(d) + 1e-12)
            z = b['zdir']
            if z is None:
                z = (0, 0, 1) if abs(d[1]) > 0.7 else (0, -1, 0)   # eje Z del hueso: hacia delante (o arriba en huesos que apuntan en Y)
            eb.align_roll(Vector(z))
            ebs[n] = eb
        for n in self.order:
            p = self.bones[n]['parent']
            if p:
                ebs[n].parent = ebs[p]
                ebs[n].use_connect = False
        bpy.ops.object.mode_set(mode='OBJECT')
        return ob


def humanoid(L, jaw=None, extra=None):
    """Esqueleto humanoide de TECH.md a partir de puntos clave del lado izquierdo (+X).
    L: dict con 'pelvis','spine','chest','neck','head','head_top','shoulder','elbow','wrist','hand_end',
       'hip','knee','ankle','toe' (y opcional 'clavicle' = inicio del brazo).
    jaw: (head, tail) del hueso jaw o None.  Devuelve Skel."""
    S = Skel()
    S.add('root', (0, 0, 0), (0, 0, max(0.05, L['pelvis'][2] * 0.25)), None, deform=False)
    S.add('hips', L['pelvis'], L['spine'], 'root')
    S.add('spine', L['spine'], L['chest'], 'hips')
    S.add('chest', L['chest'], L['neck'], 'spine')
    S.add('neck', L['neck'], L['head'], 'chest')
    S.add('head', L['head'], L['head_top'], 'neck')
    if jaw is not None:
        S.add('jaw', jaw[0], jaw[1], 'head', zdir=(0, 0, 1))
    for s in (1, -1):
        sd = LR(s)
        if 'shoulder' in L:
            S.add(f'upper_arm.{sd}', mirror(L['shoulder'], s), mirror(L['elbow'], s), 'chest')
            S.add(f'lower_arm.{sd}', mirror(L['elbow'], s), mirror(L['wrist'], s), f'upper_arm.{sd}')
            S.add(f'hand.{sd}', mirror(L['wrist'], s), mirror(L['hand_end'], s), f'lower_arm.{sd}')
        if 'hip' in L:
            S.add(f'upper_leg.{sd}', mirror(L['hip'], s), mirror(L['knee'], s), 'hips')
            S.add(f'lower_leg.{sd}', mirror(L['knee'], s), mirror(L['ankle'], s), f'upper_leg.{sd}')
            S.add(f'foot.{sd}', mirror(L['ankle'], s), mirror(L['toe'], s), f'lower_leg.{sd}', zdir=(0, 0, 1))
    return S


def arm_pose(shoulder, l_up, l_low, l_hand, angle=40.0, bend=12.0, fwd=0.0):
    """Puntos del brazo izquierdo en pose A: angulo desde la vertical, flexion de codo (grados, hacia delante)."""
    sh = A(shoulder)
    a = math.radians(angle)
    d1 = A((math.sin(a), 0, -math.cos(a)))
    d1 = d1 + A((0, -fwd, 0)); d1 /= np.linalg.norm(d1)
    el = sh + d1 * l_up
    b = math.radians(bend)
    d2 = d1 * math.cos(b) + A((0, -1, 0)) * math.sin(b); d2 /= np.linalg.norm(d2)
    wr = el + d2 * l_low
    he = wr + d2 * l_hand
    return sh, el, wr, he

# ----------------------------------------------------------------------------------------------------------
# Pesos
# ----------------------------------------------------------------------------------------------------------

def seg_param(V, a, b):
    ab = b - a; l2 = float(np.dot(ab, ab)) + 1e-12
    t = np.clip(((V - a) @ ab) / l2, 0, 1)
    proj = a + np.outer(t, ab)
    return t, _norm(V - proj)


def chain_weights(V, skel, chain, jblend=None):
    """Pesos a lo largo de una cadena de huesos segun la posicion longitudinal (como un tubo)."""
    nb = len(chain)
    W = np.zeros((len(V), nb))
    if nb == 1:
        W[:, 0] = 1; return W
    lens = []; ts = []; ds = []
    for b in chain:
        a, t = skel.seg(b)
        tt, dd = seg_param(V, a, t)
        ts.append(tt); ds.append(dd); lens.append(np.linalg.norm(t - a))
    ts = np.array(ts); ds = np.array(ds); lens = np.array(lens)
    near = ds.argmin(0)
    cum = np.concatenate([[0], np.cumsum(lens)])
    s = cum[near] + ts[near, np.arange(len(V))] * lens[near]
    # funcion por tramos con mezcla en cada articulacion
    for j in range(nb):
        lo_j, hi_j = cum[j], cum[j + 1]
        w_lo = (jblend if jblend else 0.6 * min(lens[j], lens[j - 1])) if j > 0 else 0
        w_hi = (jblend if jblend else 0.6 * min(lens[j], lens[j + 1])) if j < nb - 1 else 0
        f = np.ones(len(V))
        if j > 0:
            f *= _sstep((s - (lo_j - w_lo / 2)) / max(w_lo, 1e-6))
        if j < nb - 1:
            f *= 1 - _sstep((s - (hi_j - w_hi / 2)) / max(w_hi, 1e-6))
        W[:, j] = f
    W /= np.maximum(W.sum(1, keepdims=True), 1e-9)
    return W


def _sstep(x):
    x = np.clip(x, 0, 1); return x * x * (3 - 2 * x)


def bone_matrix(V, spec, skel, names):
    """Convierte una especificacion de huesos de una op en una matriz (N, B)."""
    bi = {n: i for i, n in enumerate(names)}
    W = np.zeros((len(V), len(names)))
    if callable(spec):
        sub = spec(V)   # dict nombre -> (N,)
        for n, w in sub.items():
            W[:, bi[n]] += w
        return W
    if isinstance(spec, str):
        W[:, bi[spec]] = 1; return W
    if isinstance(spec, dict):
        for n, w in spec.items():
            W[:, bi[n]] += w
        return W
    if isinstance(spec, tuple) and len(spec) == 2 and isinstance(spec[1], (int, float)):
        cw = chain_weights(V, skel, spec[0], spec[1])
        for j, n in enumerate(spec[0]):
            W[:, bi[n]] += cw[:, j]
        return W
    cw = chain_weights(V, skel, list(spec))
    for j, n in enumerate(spec):
        W[:, bi[n]] += cw[:, j]
    return W


def part_weights(part, V, skel, names, default_blend):
    ops = [op for op in part.ops if op.mode == 'add' and op.bones is not None]
    N = len(V)
    if not ops:
        b = part.bone or 'root'
        W = np.zeros((N, len(names))); W[:, names.index(b)] = 1
        return W
    D = np.stack([op.prim(V) for op in ops])
    dmin = D.min(0)
    blends = np.array([op.wblend if op.wblend else max(op.k, default_blend) for op in ops])[:, None]
    infl = np.clip(1 - (D - dmin) / blends, 0, 1) ** 2
    W = np.zeros((N, len(names)))
    for j, op in enumerate(ops):
        sel = infl[j] > 1e-4
        if not sel.any():
            continue
        i = np.nonzero(sel)[0]
        W[i] += infl[j][i, None] * bone_matrix(V[i], op.bones, skel, names)
    W /= np.maximum(W.sum(1, keepdims=True), 1e-9)
    for prim, bone, fall, amount in part.wpaints:
        d = prim(V)
        f = _sstep((fall / 2 - d) / fall) * amount
        oh = np.zeros(len(names)); oh[names.index(bone)] = 1
        W = W * (1 - f[:, None]) + f[:, None] * oh[None, :]
    return W


def skirt_weights(z_top, z_knee, side_w=0.1, low_amt=0.6, base='hips', legs=('upper_leg', 'lower_leg')):
    """Pesos para tunicas/faldones largos sobre las piernas: arriba 'hips', abajo se reparte entre las
    piernas segun el lado (X) y la altura. Devuelve una funcion para usar como bones=... en Part.add."""
    def f(V):
        z = V[:, 2]; x = V[:, 0]
        legw = _sstep((z_top - z) / max(z_top - z_knee, 1e-6))
        Lw = _sstep(x / side_w * 0.5 + 0.5)
        low = _sstep((z_knee - z) / max(z_knee * 0.8, 1e-6)) * low_amt
        out = {base: 1 - legw}
        for nm, sw in (('L', Lw), ('R', 1 - Lw)):
            out[f'{legs[0]}.{nm}'] = legw * sw * (1 - low)
            out[f'{legs[1]}.{nm}'] = legw * sw * low
        return out
    return f


def limit_weights(W, maxb=4, minw=0.01):
    idx = np.argsort(-W, 1)
    out = np.zeros_like(W)
    r = np.arange(len(W))[:, None]
    top = idx[:, :maxb]
    out[r, top] = W[r, top]
    out[out < minw] = 0
    s = out.sum(1, keepdims=True)
    out = np.where(s > 0, out / np.maximum(s, 1e-9), out)
    return out

# ----------------------------------------------------------------------------------------------------------
# Blender: escena, mallas, materiales
# ----------------------------------------------------------------------------------------------------------

def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = 'METRIC'; sc.unit_settings.scale_length = 1.0


def link(ob):
    bpy.context.scene.collection.objects.link(ob); return ob


def np_mesh(name, V, F):
    me = bpy.data.meshes.new(name)
    V = np.asarray(V, np.float64); F = np.asarray(F, np.int64)
    nl = F.shape[1]
    me.vertices.add(len(V)); me.vertices.foreach_set('co', V.astype(np.float32).ravel())
    me.loops.add(len(F) * nl); me.loops.foreach_set('vertex_index', F.astype(np.int32).ravel())
    me.polygons.add(len(F)); me.polygons.foreach_set('loop_start', (np.arange(len(F)) * nl).astype(np.int32))
    me.update(calc_edges=True)
    me.validate(clean_customdata=False)
    return me


def mesh_np(me):
    V = np.zeros(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', V)
    me.calc_loop_triangles()
    T = np.zeros(len(me.loop_triangles) * 3, np.int32); me.loop_triangles.foreach_get('vertices', T)
    return V.reshape(-1, 3).astype(np.float64), T.reshape(-1, 3).astype(np.int64)


def make_material(name, color='#808080', rough=0.55, metal=0.0, emit=None, strength=3.0, alpha=1.0, spec=0.5,
                  coat=0.0, sheen=0.0, sheen_tint=None, tex=None):
    m = bpy.data.materials.new(name)
    if m.name != name:
        m.name = name
    b = m.node_tree.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value = hexcol(color)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    b.inputs['Specular IOR Level'].default_value = spec
    if coat:
        b.inputs['Coat Weight'].default_value = coat
    if sheen:
        b.inputs['Sheen Weight'].default_value = sheen
        if sheen_tint:
            b.inputs['Sheen Tint'].default_value = hexcol(sheen_tint)
    if emit:
        b.inputs['Emission Color'].default_value = hexcol(emit)
        b.inputs['Emission Strength'].default_value = strength
    if alpha < 1.0:
        b.inputs['Alpha'].default_value = alpha
        m.surface_render_method = 'BLENDED'
    m.diffuse_color = hexcol(color)
    return m


def obj_from_mesh(name, me):
    ob = bpy.data.objects.new(name, me); link(ob); return ob


def apply_modifiers(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(ev)
    old = ob.data
    ob.modifiers.clear()
    ob.data = me
    bpy.data.meshes.remove(old)
    return ob


def decimate(ob, target_tris, symmetric=True, vweights=None, vfactor=3e-5):
    """Decimado collapse hasta ~target_tris triangulos. vweights (0 = proteger) opcional."""
    me = ob.data
    me.calc_loop_triangles()
    cur = len(me.loop_triangles)
    if cur <= target_tris:
        return ob
    md = ob.modifiers.new('dec', 'DECIMATE')
    md.decimate_type = 'COLLAPSE'
    md.ratio = target_tris / cur
    md.use_collapse_triangulate = True
    if vweights is not None:
        vg = ob.vertex_groups.new(name='focus')
        for w in np.unique(np.round(vweights, 2)):
            idx = np.nonzero(np.round(vweights, 2) == w)[0].tolist()
            vg.add(idx, float(w), 'REPLACE')
        md.vertex_group = 'focus'; md.vertex_group_factor = vfactor
    if symmetric:
        md.use_symmetry = True; md.symmetry_axis = 'X'
    return apply_modifiers(ob)


def voxel_remesh(ob, voxel, adaptivity=0.0):
    md = ob.modifiers.new('rem', 'REMESH'); md.mode = 'VOXEL'; md.voxel_size = voxel; md.adaptivity = adaptivity
    return apply_modifiers(ob)


def smooth_mesh(ob, factor=0.5, iters=5, corrective=False):
    if corrective:
        md = ob.modifiers.new('sm', 'CORRECTIVE_SMOOTH'); md.factor = factor; md.iterations = iters
    else:
        md = ob.modifiers.new('sm', 'SMOOTH'); md.factor = factor; md.iterations = iters
    return apply_modifiers(ob)


def join_objects(obs, name):
    """Une objetos (para luego hacer voxel_remesh -> malla organica)."""
    bpy.ops.object.select_all(action='DESELECT')
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    with bpy.context.temp_override(active_object=obs[0], selected_editable_objects=obs, object=obs[0]):
        bpy.ops.object.join()
    obs[0].name = name
    return obs[0]


def metaball_mesh(name, elements, resolution=0.02, threshold=0.6):
    """Metaballs -> malla. elements: lista de dicts (type BALL/ELLIPSOID/CAPSULE, co, radius, size_x/y/z, rot, negative)."""
    mb = bpy.data.metaballs.new(name)
    mb.resolution = resolution; mb.render_resolution = resolution; mb.threshold = threshold
    for e in elements:
        el = mb.elements.new(type=e.get('type', 'BALL'))
        el.co = e['co']; el.radius = e.get('radius', 0.1)
        for k in ('size_x', 'size_y', 'size_z', 'stiffness'):
            if k in e:
                setattr(el, k, e[k])
        if 'rot' in e:
            el.rotation = Euler([math.radians(a) for a in e['rot']]).to_quaternion()
        el.use_negative = e.get('negative', False)
    ob = bpy.data.objects.new(name + '_mb', mb); link(ob)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    bpy.data.objects.remove(ob); bpy.data.metaballs.remove(mb)
    return obj_from_mesh(name, me)


def auto_weights(ob, arm):
    """Pesos automaticos de Blender (bone heat). Alternativa a los pesos por primitiva."""
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True); arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    with bpy.context.temp_override(active_object=arm, selected_editable_objects=[ob, arm], object=arm):
        bpy.ops.object.parent_set(type='ARMATURE_AUTO')


def bone_parent(ob, arm, bone):
    """Parent de hueso conservando la transformacion en mundo."""
    mw = ob.matrix_world.copy()
    ob.parent = arm; ob.parent_type = 'BONE'; ob.parent_bone = bone
    bpy.context.view_layer.update()
    ob.matrix_world = mw
    bpy.context.view_layer.update()


def eye_mesh(name, radius, iris_deg=40, pupil_deg=20, segs=14, mats=(0, 1, 2), rings_back=4, bulge=0.0):
    """Globo ocular con el polo hacia +Z local (gaze). Anillos exactos para iris y pupila."""
    angs = [0.0, pupil_deg * 0.55, pupil_deg, (pupil_deg + iris_deg) * 0.5, iris_deg, iris_deg + 8]
    rest = np.linspace(iris_deg + 8, 180, rings_back + 1)[1:]
    angs = angs + list(rest[:-1])
    verts = [(0, 0, radius * (1 + bulge))]
    for a in angs[1:]:
        th = math.radians(a)
        r = radius * (1 + bulge * max(0, math.cos(th)) ** 4 if a < iris_deg else 1)
        for j in range(segs):
            ph = 2 * math.pi * j / segs
            verts.append((r * math.sin(th) * math.cos(ph), r * math.sin(th) * math.sin(ph), r * math.cos(th)))
    verts.append((0, 0, -radius))
    faces, fmat = [], []
    nr = len(angs) - 1

    def ring(i, j):
        return 1 + i * segs + (j % segs)
    for j in range(segs):
        faces.append((0, ring(0, j), ring(0, j + 1))); fmat.append(mats[2])
    for i in range(nr - 1):
        a_mid = (angs[i + 1] + angs[i + 2]) * 0.5
        mt = mats[2] if a_mid < pupil_deg else (mats[1] if a_mid < iris_deg else mats[0])
        for j in range(segs):
            faces.append((ring(i, j), ring(i + 1, j), ring(i + 1, j + 1), ring(i, j + 1))); fmat.append(mt)
    last = len(verts) - 1
    for j in range(segs):
        faces.append((ring(nr - 1, j + 1), ring(nr - 1, j), last)); fmat.append(mats[0])
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    me.polygons.foreach_set('material_index', fmat)
    me.shade_smooth()
    return me


def snap_material_boundaries(part, V, T, M, maxmove=None):
    """Tras decimar, las fronteras de material (cara a cara) quedan en zigzag. Mueve los vertices de la
    frontera sobre el contorno real del material (biseccion en el campo) y los reproyecta a la superficie."""
    nT = len(T)
    E = np.vstack([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]); Fi = np.tile(np.arange(nT), 3)
    Es = np.sort(E, 1); key = Es[:, 0] * (len(V) + 1) + Es[:, 1]
    order = np.argsort(key, kind='stable'); ks = key[order]
    same = np.nonzero(ks[1:] == ks[:-1])[0]
    i1 = order[same]; i2 = order[same + 1]
    diff = M[Fi[i1]] != M[Fi[i2]]
    bv = np.unique(Es[i1[diff]].ravel())
    if len(bv) == 0:
        return V
    C = V[T].mean(1)
    # caras incidentes por vertice
    vid = T.ravel(); fid = np.repeat(np.arange(nT), 3)
    o = np.argsort(vid, kind='stable'); vid = vid[o]; fid = fid[o]
    starts = np.searchsorted(vid, bv); ends = np.searchsorted(vid, bv, side='right')
    elen = _norm(V[E[:, 0]] - V[E[:, 1]]).mean()
    mm = maxmove or elen * 0.8
    cand, cA, cB, mA, mB = [], [], [], [], []
    for v, s0, s1 in zip(bv, starts, ends):
        fs = fid[s0:s1]; ms = M[fs]
        u, cnt = np.unique(ms, return_counts=True)
        if len(u) < 2:
            continue
        top = u[np.argsort(-cnt)[:2]]
        a = C[fs[ms == top[0]]].mean(0); b = C[fs[ms == top[1]]].mean(0)
        cand.append(v); cA.append(a); cB.append(b); mA.append(top[0]); mB.append(top[1])
    if not cand:
        return V
    cand = np.array(cand); cA = np.array(cA); cB = np.array(cB); mA = np.array(mA); mB = np.array(mB)
    _, m0 = part.eval_points(cA); _, m1 = part.eval_points(cB)
    ok = (m0 == mA) & (m1 == mB)
    lo = np.zeros(len(cand)); hi = np.ones(len(cand))
    for _ in range(8):
        mid = (lo + hi) * 0.5
        _, mm_ = part.eval_points(cA + (cB - cA) * mid[:, None])
        isA = mm_ == mA
        lo = np.where(isA, mid, lo); hi = np.where(isA, hi, mid)
    X = cA + (cB - cA) * ((lo + hi) * 0.5)[:, None]
    mv = X - V[cand]
    ln = _norm(mv)
    sc = np.minimum(1.0, mm / np.maximum(ln, 1e-12))
    V = V.copy()
    V[cand[ok]] = V[cand[ok]] + (mv * sc[:, None])[ok]
    V[cand[ok]] = part.project(V[cand[ok]], 2)
    return V

# ----------------------------------------------------------------------------------------------------------
# Modelo completo
# ----------------------------------------------------------------------------------------------------------

class Model:
    def __init__(self, id, kind, budget, height=1.0):
        reset_scene()
        self.id = id; self.kind = kind; self.budget = budget; self.height = height
        self.mats = {}; self.mat_names = []
        self.parts = []; self.skel = None
        self.eyes = []; self.rigid = []
        self.objects = {}; self.arm = None; self.body = None
        self.stats = {}
        self.t0 = time.time()
        self.bake = os.environ.get('NOBAKE') is None   # texturas horneadas (NOBAKE=1 para iterar rapido)
        self.tex_size = 1024
        self.bake_samples = 6

    # materiales
    def mat(self, name, color='#808080', **kw):
        if name not in self.mats:
            self.mat_names.append(name)
        self.mats[name] = dict(color=color, **kw)
        return name

    def mi(self, name):
        if name not in self.mats:
            raise KeyError('material no definido: ' + name)
        return self.mat_names.index(name)

    def part(self, name, voxel=None, **kw):
        p = Part(self, name, voxel or self.height / 300.0, **kw)
        self.parts.append(p); return p

    def eye(self, name, center, radius, gaze=(0, -1, 0), iris='eye.001', pupil='eye.002', sclera='eye',
            iris_deg=40, pupil_deg=20, segs=14, bone='head', bulge=0.0, roll=0.0):
        self.eyes.append(dict(name=name, center=A(center), radius=radius, gaze=A(gaze), mats=(sclera, iris, pupil),
                              iris_deg=iris_deg, pupil_deg=pupil_deg, segs=segs, bone=bone, bulge=bulge))

    def prop(self, part, name, bone, origin):
        """Una Part que se exporta como objeto rigido (p.ej. 'weapon') con parent de hueso."""
        part.skinned = False; part.rigid_name = name; part.rigid_bone = bone; part.origin = A(origin)
        self.rigid.append(part)

    # construccion
    def _materials(self):
        self.bmats = [make_material(n, **self.mats[n]) for n in self.mat_names]

    def _part_mesh(self, part, target):
        V, Q = part.mesh_hi()
        me = np_mesh(part.name + '_hi', V, Q)
        ob = obj_from_mesh(part.name, me)
        if target:
            vw = None
            if part.focuses:
                vw = np.ones(len(V))
                for prim, st, fall in part.focuses:
                    d = prim(V)
                    vw = np.minimum(vw, 1 - min(st, 0.9) * _sstep((fall / 2 - d) / fall))
            decimate(ob, target, part.symmetric, vw, part.focus_factor * part.h / 0.0028)
            ob.vertex_groups.clear()
        V2, T2 = mesh_np(ob.data)
        bpy.data.objects.remove(ob)
        # material por cara (evaluado en el centroide)
        C = V2[T2].mean(1)
        _, mats = part.eval_points(C)
        if len(set(mats.tolist())) > 1:
            mats = clean_islands(T2, mats)
        if len(set(mats.tolist())) > 1 and part.snap:
            V2 = snap_material_boundaries(part, V2, T2, mats)
        # normales: gradiente del SDF (sombreado suave y fiel) salvo donde difiere mucho de la geometrica
        fn = np.cross(V2[T2[:, 1]] - V2[T2[:, 0]], V2[T2[:, 2]] - V2[T2[:, 0]])
        vn = np.zeros_like(V2)
        for c in range(3):
            vn[:, c] = np.bincount(T2.ravel(), weights=np.repeat(fn[:, c], 3), minlength=len(V2))
        vn /= np.maximum(_norm(vn), 1e-12)[:, None]
        N = vn
        if part.normals == 'sdf':
            _, g = part.dist_grad(V2, part.h * 0.5)
            g /= np.maximum(_norm(g), 1e-12)[:, None]
            ok = (g * vn).sum(1) > math.cos(math.radians(35))
            N = np.where(ok[:, None], g, vn)
        return V2, T2, mats, N

    def _area(self, V, Q):
        a = np.cross(V[Q[:, 1]] - V[Q[:, 0]], V[Q[:, 2]] - V[Q[:, 0]])
        return float(_norm(a).sum())

    def build(self, export=True, pose_test=None):
        log(f'== {self.id} ==')
        self._materials()
        eye_tris = sum(2 * e['segs'] * 9 for e in self.eyes)
        avail = self.budget - eye_tris
        # presupuesto por pieza: fijo si part.tris, si no proporcional a area*detalle (estimada por la caja)
        est = []
        for p in self.parts:
            lo, hi = p.bbox(); s = hi - lo
            est.append(2 * (s[0] * s[1] + s[1] * s[2] + s[0] * s[2]) * p.detail)
        fixed = sum(p.tris for p in self.parts if p.tris)
        free = sum(e for p, e in zip(self.parts, est) if not p.tris)
        targets = [p.tris if p.tris else int((avail - fixed) * e / max(free, 1e-9)) for p, e in zip(self.parts, est)]
        names = self.skel.deform_names() if self.skel else []
        allV, allT, allM, allN, allW = [], [], [], [], []
        off = 0
        default_blend = self.height * 0.03
        for p, tgt in zip(self.parts, targets):
            V, T, M, N = self._part_mesh(p, tgt)
            p.result = (V, T, M, N)
            if p.skinned:
                if self.skel:
                    W = part_weights(p, V, self.skel, names, default_blend)
                    allW.append(limit_weights(W))
                allV.append(V); allT.append(T + off); allM.append(M); allN.append(N); off += len(V)
            self.stats[p.name] = len(T)
            log(f'  -> {p.name}: {len(T)} tris (objetivo {tgt})')
        # armature
        if self.skel:
            self.arm = self.skel.build('Armature')
        # cuerpo skinneado (una sola malla)
        if allV:
            V = np.vstack(allV); T = np.vstack(allT); M = np.concatenate(allM); N = np.vstack(allN)
            self.body = self._make_obj(self.id, V, T, M, N)
            if self.skel:
                W = np.vstack(allW)
                for bi, bn in enumerate(names):
                    nz = np.nonzero(W[:, bi] > 0)[0]
                    if len(nz) == 0:
                        continue
                    vg = self.body.vertex_groups.new(name=bn)
                    for i in nz:
                        vg.add([int(i)], float(W[i, bi]), 'REPLACE')
                self.body.parent = self.arm
                md = self.body.modifiers.new('Armature', 'ARMATURE'); md.object = self.arm
        # props rigidos
        for p in self.rigid:
            V, T, M, N = p.result
            o = p.origin
            ob = self._make_obj(p.rigid_name, V - o, T, M, N)
            ob.location = Vector(o)
            bpy.context.view_layer.update()
            if self.arm and p.rigid_bone:
                bone_parent(ob, self.arm, p.rigid_bone)
            self.objects[p.rigid_name] = ob
        # ojos
        for e in self.eyes:
            mats = [self.mi(m) for m in e['mats']]
            me = eye_mesh(e['name'], e['radius'], e['iris_deg'], e['pupil_deg'], e['segs'], (0, 1, 2), bulge=e['bulge'])
            for m in e['mats']:
                me.materials.append(bpy.data.materials[m])
            ob = obj_from_mesh(e['name'], me)
            R = align_z(e['gaze'])
            ob.matrix_world = Matrix.Translation(Vector(e['center'])) @ Matrix([list(R[0]) + [0], list(R[1]) + [0], list(R[2]) + [0], [0, 0, 0, 1]])
            bpy.context.view_layer.update()
            if self.arm:
                bone_parent(ob, self.arm, e['bone'])
            self.objects[e['name']] = ob
            self.stats[e['name']] = len(me.polygons) * 2
        if self.bake:
            import lib_texture as LT
            baked = {}
            out_dir = os.path.join(SCRATCH, 'tex_' + self.id)
            for ob in ([self.body] if self.body else []) + [self.objects[p.rigid_name] for p in self.rigid]:
                LT.uv_unwrap(ob)
                LT.bake_object(ob, self.mats, self.height, out_dir, self.tex_size, self.bake_samples, baked=baked, log=log)
        tot = 0
        for ob in bpy.context.scene.objects:
            if ob.type == 'MESH':
                ob.data.calc_loop_triangles(); tot += len(ob.data.loop_triangles)
        self.stats['TOTAL'] = tot
        log(f'  TOTAL {tot} tris, huesos: {len(self.skel.order) if self.skel else 0} ({time.time()-self.t0:.1f}s)')
        if export:
            self.export()
        if pose_test:
            self.pose_test(pose_test)
        return self

    def _make_obj(self, name, V, T, M, N):
        T = np.asarray(T); M = np.asarray(M)
        ok = (T[:, 0] != T[:, 1]) & (T[:, 1] != T[:, 2]) & (T[:, 0] != T[:, 2])
        T = T[ok]; M = M[ok]
        me = np_mesh(name, V, T)
        used = sorted(set(M.tolist()))
        remap = {m: i for i, m in enumerate(used)}
        for m in used:
            me.materials.append(self.bmats[m])
        if len(me.polygons) == len(T):
            mi = np.array([remap[m] for m in M.tolist()], np.int32)
        else:   # validate() quito caras: reasigna por vertices
            look = {tuple(sorted(t)): remap[m] for t, m in zip(T.tolist(), M.tolist())}
            mi = np.array([look.get(tuple(sorted(p.vertices)), 0) for p in me.polygons], np.int32)
        me.polygons.foreach_set('material_index', mi)
        me.shade_smooth()
        try:
            me.normals_split_custom_set_from_vertices([tuple(n) for n in N])
        except Exception as ex:
            log('normales custom no aplicadas:', ex)
        return obj_from_mesh(name, me)

    def out_path(self):
        sub = {'npc': 'npcs', 'enemy': 'enemies'}[self.kind]
        return os.path.join(PROJECT, 'assets', 'models', sub, self.id + '.glb')

    def export(self, path=None, selection=None):
        path = path or self.out_path()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        kw = dict(filepath=path, export_format='GLB', export_apply=True, export_yup=True, export_animations=False,
                  export_skins=True, export_rest_position_armature=True, export_tangents=True)
        if selection is not None:
            bpy.ops.object.select_all(action='DESELECT')
            for o in selection:
                o.select_set(True)
            kw['use_selection'] = True
        bpy.ops.export_scene.gltf(**kw)
        log('exportado', path)

    def pose_test(self, poses, path=None):
        """Posa huesos (dict hueso -> (rx,ry,rz) grados en espacio local del hueso) y exporta una copia
        estatica deformada para revisar el skinning en el visor."""
        if not self.arm:
            return
        path = path or os.path.join(SCRATCH, self.id + '_pose.glb')
        for pb in self.arm.pose.bones:
            pb.rotation_mode = 'XYZ'
        for bn, r in poses.items():
            if bn in self.arm.pose.bones:
                self.arm.pose.bones[bn].rotation_euler = Euler([math.radians(a) for a in r], 'XYZ')
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        tmp = []
        for ob in list(bpy.context.scene.objects):
            if ob.type != 'MESH':
                continue
            me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
            o2 = bpy.data.objects.new(ob.name + '_P', me); link(o2)
            o2.matrix_world = ob.matrix_world.copy()
            tmp.append(o2)
        self.export(path, selection=tmp)
        for o in tmp:
            bpy.data.objects.remove(o)
        for pb in self.arm.pose.bones:
            pb.rotation_euler = (0, 0, 0)
        bpy.context.view_layer.update()


def report(model):
    s = model.stats
    log('RESUMEN', model.id, 'tris:', s.get('TOTAL'), 'huesos:', (model.skel.order if model.skel else []))
