"""
lib_env.py — Librería común de modelado procedural para el ENTORNO de DUERMEVELA
(naturaleza y props). Blender 5.3, modo fondo.

Convenciones (docs/TECH.md):
  * metros, origen en el suelo en el centro de la base, frente hacia -Y (Blender).
  * materiales Principled BSDF por ROL (`bark`, `plant`, `stone`, `glow_pink`...),
    con sufijo de variante opcional (`plant.flor`), el juego compara por prefijo.
  * colisión: objetos proxy `<nombre>-colonly` (Godot crea solo la colisión).

Uso típico en un script de familia:

    import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from lib_env import *

    def build_cosa():
        mb = MB()
        mb.add(lathe([(0.3, 0), (0.25, 1.0), (0, 1.1)], seg=10), M_('stone'))
        mb.build('cosa')
        col_cylinder('cosa', 0.3, 1.1)

    run({'cosa': build_cosa}, PROPS)

Ejecutar:  blender -b --python tools/blender/env/<familia>.py [-- id1 id2 ...]
"""
import bpy
import bmesh
import math
import random
import os
import sys
import json
from mathutils import Vector, Matrix, Euler, Quaternion, noise

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
NATURE = os.path.join(ROOT, 'assets', 'models', 'nature')
PROPS = os.path.join(ROOT, 'assets', 'models', 'props')
STATS = os.path.join(HERE, 'stats.json')

TAU = 2.0 * math.pi
UP = Vector((0, 0, 1))

# ---------------------------------------------------------------------------
# Utilidades numéricas
# ---------------------------------------------------------------------------

def lerp(a, b, t):
    return a + (b - a) * t


def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def smooth(t):
    t = clamp(t)
    return t * t * (3 - 2 * t)


def V(*a):
    if len(a) == 1:
        return Vector(a[0])
    return Vector(a)


def n3(p, seed=0, freq=1.0):
    """Ruido Perlin en [-1, 1] aprox."""
    q = Vector(p) * freq + Vector((seed * 17.31, seed * 7.77, seed * 3.13))
    return noise.noise(q)


def fbm(p, seed=0, freq=1.0, octaves=3):
    s, a, f, tot = 0.0, 1.0, freq, 0.0
    for o in range(octaves):
        s += a * n3(p, seed + o * 11, f)
        tot += a
        a *= 0.5
        f *= 2.03
    return s / tot


def rvec(rng, s=1.0):
    return Vector((rng.uniform(-s, s), rng.uniform(-s, s), rng.uniform(-s, s)))


def Mx(loc=(0, 0, 0), rot=(0, 0, 0), scale=1.0):
    """Matriz desde posición, rotación euler en GRADOS y escala (float o tupla)."""
    if isinstance(scale, (int, float)):
        scale = (scale, scale, scale)
    e = Euler([math.radians(r) for r in rot], 'XYZ')
    return Matrix.LocRotScale(Vector(loc), e, Vector(scale))


def align_z(nrm, spin=0.0):
    """Matriz de rotación 4x4 que lleva +Z a `nrm` (con giro `spin` rad alrededor)."""
    q = UP.rotation_difference(Vector(nrm).normalized())
    m = q.to_matrix().to_4x4()
    if spin:
        m = m @ Matrix.Rotation(spin, 4, 'Z')
    return m


def frame_at(pos, nrm, spin=0.0, scale=1.0):
    if isinstance(scale, (int, float)):
        scale = (scale, scale, scale)
    return Matrix.Translation(Vector(pos)) @ align_z(nrm, spin) @ Matrix.Diagonal((*scale, 1.0))


# ---------------------------------------------------------------------------
# Escena y materiales
# ---------------------------------------------------------------------------

_MATS = {}


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _MATS.clear()


def _lin(c):
    c = c / 255.0 if c > 1.0 else c
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def col(h):
    """'#RRGGBB' (sRGB) -> RGBA lineal."""
    if isinstance(h, str):
        h = h.lstrip('#')
        r, g, b = (int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
        return (_lin(r), _lin(g), _lin(b), 1.0)
    return tuple(h) + ((1.0,) if len(h) == 3 else ())


def mix_hex(a, b, t):
    a = a.lstrip('#'); b = b.lstrip('#')
    ca = [int(a[i:i + 2], 16) for i in (0, 2, 4)]
    cb = [int(b[i:i + 2], 16) for i in (0, 2, 4)]
    return '#' + ''.join('%02X' % int(round(lerp(x, y, t))) for x, y in zip(ca, cb))


# Paleta base por rol (sRGB). Ajustada a la biblia visual: noche índigo, acentos que brillan.
PAL = {
    'bark':          ('#4B4159', 0.92),   # gris-violeta oscuro
    'plant':         ('#1E4A4D', 0.85),   # azul-verdoso oscuro
    'stone':         ('#5A5F8A', 0.88),   # piedra lunar
    'wood':          ('#6E4C3B', 0.80),
    'metal':         ('#8A8FA6', 0.40),
    'metal_dark':    ('#2C2A36', 0.50),
    'leather':       ('#5A3A2E', 0.70),
    'mushroom_cap':  ('#B81E2C', 0.45),
    'mushroom_stem': ('#E6DDCB', 0.70),
    'bone':          ('#D9D2BC', 0.60),
    'cloth_main':    ('#7A2E3A', 0.85),
    'cloth_alt':     ('#2E3C6E', 0.85),
    'cloth_trim':    ('#C9A54A', 0.60),
    'crystal':       ('#BFD3FF', 0.05),
}

GLOW = {
    'glow_pink':  '#FF4FC8',
    'glow_cyan':  '#4FD8FF',
    'glow_green': '#B6FF4A',
    'glow_warm':  '#FFC25A',
    'glow_blue':  '#7FA8FF',
    'glow_red':   '#FF5A4A',
    'glow_ember': '#FF7A3D',
    'glow_moon':  '#BFD3FF',
}


def mat(name, color=None, rough=None, metal=0.0, emit=None, strength=3.0,
        alpha=None, double=False, recipe=None, tex=None):
    """Crea (o devuelve de caché) un material Principled con Base Color en el nodo.
    `name` es el nombre de ROL (con sufijo opcional .variante).
    `emit`: color de emisión (hex) para los glow_*; `double`: sin backface culling."""
    if name in _MATS:
        return _MATS[name]
    role = name.split('.')[0]
    if color is None:
        if role in PAL:
            color = PAL[role][0]
        elif role in GLOW:
            color = GLOW[role]
        else:
            color = '#808080'
    if rough is None:
        rough = PAL[role][1] if role in PAL else 0.6
    if emit is None and role.startswith('glow_'):
        emit = GLOW.get(role, color)
    m = bpy.data.materials.new(name)
    if m.node_tree is None:
        m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value = col(color)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    if emit:
        b.inputs['Emission Color'].default_value = col(emit)
        b.inputs['Emission Strength'].default_value = strength
    if alpha is not None:
        b.inputs['Alpha'].default_value = alpha
        for attr, val in (('surface_render_method', 'BLENDED'), ('blend_method', 'BLEND')):
            try:
                setattr(m, attr, val)
            except Exception:
                pass
    m.use_backface_culling = not double
    m.diffuse_color = col(color)
    m['base_hex'] = color if isinstance(color, str) else '#808080'
    if recipe:
        m['recipe'] = recipe
    if tex:
        m['tex'] = json.dumps(tex)
    _MATS[name] = m
    return m


# ---------------------------------------------------------------------------
# Geometría
# ---------------------------------------------------------------------------

class Geo:
    """Malla ligera en Python: vértices (Vector), caras (tuplas) y material por cara opcional."""

    def __init__(self, v=None, f=None, fm=None, a=None, uv=None):
        self.v = [Vector(p) for p in (v or [])]
        self.f = [tuple(x) for x in (f or [])]
        self.fm = list(fm) if fm is not None else None
        # a: coordenada de 'flujo' por vértice (para texturas: vetas a lo largo de ramas, etc.)
        self.a = [Vector(p) for p in a] if a is not None else None
        # uv: lista por cara de [(u, v), ...] (solo para tarjetas con textura propia)
        self.uv = list(uv) if uv is not None else None

    def copy(self):
        return Geo([p.copy() for p in self.v], list(self.f), self.fm, self.a, self.uv)

    def local_flow(self):
        """Fija la coordenada de flujo a la posición actual (antes de transformar)."""
        self.a = [p.copy() for p in self.v]
        return self

    def xf(self, m):
        m = m if isinstance(m, Matrix) else Matrix(m)
        self.v = [m @ p for p in self.v]
        if m.determinant() < 0:
            self.f = [tuple(reversed(f)) for f in self.f]
            if self.uv is not None:
                self.uv = [list(reversed(u)) if u else u for u in self.uv]
        return self

    def move(self, x=0.0, y=0.0, z=0.0):
        d = Vector((x, y, z))
        self.v = [p + d for p in self.v]
        return self

    def scale(self, sx, sy=None, sz=None):
        sy = sx if sy is None else sy
        sz = sx if sz is None else sz
        return self.xf(Matrix.Diagonal((sx, sy, sz, 1.0)))

    def rot(self, rx=0.0, ry=0.0, rz=0.0):
        return self.xf(Mx(rot=(rx, ry, rz)))

    def map(self, fn):
        self.v = [fn(p) for p in self.v]
        return self

    def join(self, other, mat_self=None, mat_other=None):
        off = len(self.v)
        if self.fm is not None or other.fm is not None or mat_self or mat_other:
            a = self.fm if self.fm is not None else [mat_self] * len(self.f)
            b = other.fm if other.fm is not None else [mat_other] * len(other.f)
            self.fm = a + b
        if self.a is not None or other.a is not None:
            self.a = (self.a if self.a is not None else [p.copy() for p in self.v]) + \
                     (other.a if other.a is not None else [p.copy() for p in other.v])
        if self.uv is not None or other.uv is not None:
            self.uv = (self.uv if self.uv is not None else [None] * len(self.f)) + \
                      (other.uv if other.uv is not None else [None] * len(other.f))
        self.v += [p.copy() for p in other.v]
        self.f += [tuple(i + off for i in f) for f in other.f]
        return self

    def tris(self):
        return sum(len(f) - 2 for f in self.f)

    def bounds(self):
        xs = [p.x for p in self.v]; ys = [p.y for p in self.v]; zs = [p.z for p in self.v]
        return Vector((min(xs), min(ys), min(zs))), Vector((max(xs), max(ys), max(zs)))

    def face_info(self):
        """[(centro, normal, área)] por cara."""
        out = []
        for f in self.f:
            pts = [self.v[i] for i in f]
            c = sum(pts, Vector()) / len(pts)
            n = Vector()
            for a, b in zip(pts, pts[1:] + pts[:1]):
                n.x += (a.y - b.y) * (a.z + b.z)
                n.y += (a.z - b.z) * (a.x + b.x)
                n.z += (a.x - b.x) * (a.y + b.y)
            area = n.length * 0.5
            out.append((c, n.normalized() if n.length > 1e-12 else Vector((0, 0, 1)), area))
        return out

    def vert_normals(self):
        acc = [Vector() for _ in self.v]
        for f, (c, n, a) in zip(self.f, self.face_info()):
            for i in f:
                acc[i] += n * a
        return [n.normalized() if n.length > 1e-12 else Vector((0, 0, 1)) for n in acc]


def merge(*geos):
    g = Geo()
    for x in geos:
        g.join(x)
    return g


def rings(rs, cap0=False, cap1=False, flow=None):
    """Une una lista de anillos (listas de puntos del mismo tamaño) con quads.
    Un anillo de 1 punto actúa de polo (abanico de triángulos).
    Orden de anillos: de 'abajo' hacia 'arriba'; puntos en sentido antihorario visto desde arriba."""
    v, f, idx = [], [], []
    for r in rs:
        idx.append(list(range(len(v), len(v) + len(r))))
        v.extend(r)
    for a, b in zip(idx, idx[1:]):
        if len(a) == 1 and len(b) == 1:
            continue
        if len(a) == 1:
            n = len(b)
            f += [(a[0], b[(j + 1) % n], b[j]) for j in range(n)]
        elif len(b) == 1:
            n = len(a)
            f += [(a[j], a[(j + 1) % n], b[0]) for j in range(n)]
        else:
            n = len(a)
            f += [(a[j], a[(j + 1) % n], b[(j + 1) % n], b[j]) for j in range(n)]
    if cap0 and len(idx[0]) > 2:
        f.append(tuple(reversed(idx[0])))
    if cap1 and len(idx[-1]) > 2:
        f.append(tuple(idx[-1]))
    a = None
    if flow is not None:
        a = [p for r in flow for p in r]
    return Geo(v, f, a=a)


def lathe(profile, seg=16, fn=None, cap0=False, cap1=False, phase=0.0):
    """Superficie de revolución alrededor de Z. profile = [(r, z), ...] ordenado para que la
    normal salga hacia fuera: un pie de abajo a arriba; un sombrero desde el interior de su
    cara inferior, hacia el borde y por encima hasta el polo.
    fn(th, i, j, r, z) -> Vector permite deformar libremente cada punto."""
    rs, fl = [], []
    for i, (r, z) in enumerate(profile):
        if r <= 1e-7:
            p = fn(0.0, i, 0, 0.0, z) if fn else Vector((0, 0, z))
            rs.append([Vector(p)])
            fl.append([Vector((0, 0, z))])
            continue
        ring, fr = [], []
        for j in range(seg):
            th = phase + TAU * j / seg
            if fn:
                ring.append(Vector(fn(th, i, j, r, z)))
            else:
                ring.append(Vector((r * math.cos(th), r * math.sin(th), z)))
            fr.append(Vector((r * math.cos(th), r * math.sin(th), z)))
        rs.append(ring)
        fl.append(fr)
    return rings(rs, cap0, cap1, fl)


def catmull(ctrl, n):
    """Muestrea `n` puntos en una Catmull-Rom uniforme que pasa por los puntos de control."""
    P = [Vector(c) for c in ctrl]
    if len(P) < 2:
        return P
    P = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]
    segs = len(P) - 3
    out = []
    for k in range(n):
        u = k / (n - 1) * segs
        i = min(int(u), segs - 1)
        t = u - i
        p0, p1, p2, p3 = P[i], P[i + 1], P[i + 2], P[i + 3]
        t2, t3 = t * t, t * t * t
        out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2
                          + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    return out


def path_frames(path, up_hint=None):
    """Marcos de transporte paralelo (T, N, B) para una polilínea."""
    n = len(path)
    T = []
    for i in range(n):
        a = path[max(i - 1, 0)]
        b = path[min(i + 1, n - 1)]
        t = (b - a)
        T.append(t.normalized() if t.length > 1e-9 else Vector((0, 0, 1)))
    hint = up_hint or (Vector((1, 0, 0)) if abs(T[0].x) < 0.9 else Vector((0, 1, 0)))
    N0 = (hint - T[0] * hint.dot(T[0])).normalized()
    Ns = [N0]
    for i in range(1, n):
        q = T[i - 1].rotation_difference(T[i])
        Nn = q @ Ns[-1]
        Nn = (Nn - T[i] * Nn.dot(T[i])).normalized()
        Ns.append(Nn)
    Bs = [T[i].cross(Ns[i]) for i in range(n)]
    return T, Ns, Bs


def tube(path, radii, seg=8, cap0=False, cap1=False, rfn=None, twist=0.0, up_hint=None, flow_offset=None):
    """Tubo a lo largo de `path` (lista de Vector). radii: float, lista o fn(t).
    rfn(i, t, th) -> factor de radio (nudos, costillas). Radio 0 en un extremo = punta."""
    path = [Vector(p) for p in path]
    n = len(path)
    T, N, B = path_frames(path, up_hint)
    rad = []
    for i in range(n):
        t = i / (n - 1) if n > 1 else 0.0
        rad.append(radii(t) if callable(radii) else (radii[i] if isinstance(radii, (list, tuple)) else radii))
    rm = max(0.01, sum(rad) / len(rad))
    arc = [0.0]
    for i in range(1, n):
        arc.append(arc[-1] + (path[i] - path[i - 1]).length)
    o = flow_offset[0] if flow_offset else Vector((0, 0, 0))
    rs, fl = [], []
    for i, p in enumerate(path):
        t = i / (n - 1) if n > 1 else 0.0
        r = rad[i]
        if r <= 1e-7:
            rs.append([p.copy()])
            fl.append([o + Vector((0, 0, arc[i]))])
            continue
        ring, fr = [], []
        for j in range(seg):
            th = TAU * j / seg + twist * t
            s = rfn(i, t, th) if rfn else 1.0
            ring.append(p + (N[i] * math.cos(th) + B[i] * math.sin(th)) * r * s)
            fr.append(o + Vector((rm * math.cos(th), rm * math.sin(th), arc[i])))
        rs.append(ring)
        fl.append(fr)
    return rings(rs, cap0, cap1, fl)


def ico(radius=1.0, subdiv=2):
    """Icoesfera (subdiv: 1=20 tris, 2=80, 3=320, 4=1280)."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=radius)
    g = Geo([v.co.copy() for v in bm.verts], [tuple(v.index for v in f.verts) for f in bm.faces])
    bm.free()
    return g


def blob(radius=1.0, subdiv=3, amp=0.25, freq=1.2, seed=0, scale=(1, 1, 1), octaves=3):
    """Bola orgánica: icoesfera desplazada por ruido fractal y escalada."""
    g = ico(1.0, subdiv)
    out = []
    for p in g.v:
        d = fbm(p, seed, freq, octaves)
        q = p * (1.0 + amp * d)
        out.append(Vector((q.x * scale[0], q.y * scale[1], q.z * scale[2])) * radius)
    g.v = out
    return g


def chisel(g, cuts, rng, depth=(0.08, 0.3), zbias=0.0):
    """Talla planos: proyecta los vértices que sobresalen de planos aleatorios (aspecto roca)."""
    for _ in range(cuts):
        d = rvec(rng).normalized()
        d.z += zbias
        d.normalize()
        mx = max(p.dot(d) for p in g.v)
        off = mx * (1.0 - rng.uniform(*depth))
        g.v = [p - d * (p.dot(d) - off) if p.dot(d) > off else p for p in g.v]
    return g


def box(sx, sy, sz, center=(0, 0, 0)):
    hx, hy, hz = sx / 2, sy / 2, sz / 2
    cx, cy, cz = center
    v = [(cx + x, cy + y, cz + z) for z in (-hz, hz) for y in (-hy, hy) for x in (-hx, hx)]
    f = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]
    return Geo(v, f).local_flow()


def rbox(sx, sy, sz, bevel=0.05, center=(0, 0, 0)):
    """Caja con chaflán (26 caras, 48 tris)."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=bm.verts)
    bev = min(bevel, sx * 0.45, sy * 0.45, sz * 0.45)
    if bev > 1e-5:
        bmesh.ops.bevel(bm, geom=list(bm.edges) + list(bm.verts), offset=bev, segments=1, affect='EDGES')
    g = Geo([v.co.copy() + Vector(center) for v in bm.verts], [tuple(v.index for v in f.verts) for f in bm.faces])
    bm.free()
    return g.local_flow()


def grid_box(sx, sy, sz, nx=2, ny=2, nz=2, center=(0, 0, 0)):
    """Caja subdividida (para doblarla o deformarla después)."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=bm.verts)
    cuts = max(nx, ny, nz) - 1
    if cuts > 0:
        # subdivide sólo las aristas paralelas a cada eje con su número de cortes
        for axis, n in ((0, nx), (1, ny), (2, nz)):
            if n > 1:
                edges = [e for e in bm.edges
                         if abs((e.verts[0].co - e.verts[1].co)[axis]) > 1e-6]
                bmesh.ops.subdivide_edges(bm, edges=edges, cuts=n - 1, use_grid_fill=True)
    g = Geo([v.co.copy() + Vector(center) for v in bm.verts], [tuple(v.index for v in f.verts) for f in bm.faces])
    bm.free()
    return g.local_flow()


def cyl(r, h, seg=8, z0=0.0, cap0=True, cap1=True, r1=None):
    r1 = r if r1 is None else r1
    return lathe([(r, z0), (r1, z0 + h)], seg, cap0=cap0, cap1=cap1)


def torus(R, r, seg=16, segr=6):
    v, f = [], []
    for i in range(seg):
        a = TAU * i / seg
        for j in range(segr):
            b = TAU * j / segr
            v.append(((R + r * math.cos(b)) * math.cos(a), (R + r * math.cos(b)) * math.sin(a), r * math.sin(b)))
    for i in range(seg):
        for j in range(segr):
            a = i * segr + j
            b = ((i + 1) % seg) * segr + j
            c = ((i + 1) % seg) * segr + (j + 1) % segr
            d = i * segr + (j + 1) % segr
            f.append((a, b, c, d))
    return Geo(v, f)


def strip(pts, widths, side=None, normal=None):
    """Tira plana (hoja, brizna, cinta) a lo largo de pts; anchura 0 en un extremo = punta.
    `side`: vector lateral constante (por defecto X)."""
    side = Vector(side or (1, 0, 0)).normalized()
    v, f = [], []
    rows = []
    for i, p in enumerate(pts):
        w = widths[i] if isinstance(widths, (list, tuple)) else widths
        if w <= 1e-7:
            rows.append([len(v)]); v.append(Vector(p))
        else:
            rows.append([len(v), len(v) + 1])
            v.append(Vector(p) - side * w * 0.5)
            v.append(Vector(p) + side * w * 0.5)
    for a, b in zip(rows, rows[1:]):
        if len(a) == 2 and len(b) == 2:
            f.append((a[0], a[1], b[1], b[0]))
        elif len(a) == 2:
            f.append((a[0], a[1], b[0]))
        elif len(b) == 2:
            f.append((a[0], b[1], b[0]))
    return Geo(v, f)


def blade(length, width, segs=2, bend=0.3, tip=True, curl=0.0):
    """Brizna/hoja en el plano XZ que crece en +Z y se curva hacia +Y·bend (con caída)."""
    pts, ws = [], []
    for i in range(segs + 1):
        t = i / segs
        y = bend * length * t * t
        z = length * (t - 0.35 * abs(bend) * t * t)
        pts.append(Vector((curl * length * t * t, y, z)))
        w = width * (1 - t) if tip else width * (1 - 0.5 * t)
        if tip and i == segs:
            w = 0.0
        ws.append(w if i < segs or not tip else 0.0)
    ws[0] = width
    for i in range(1, segs):
        t = i / segs
        ws[i] = width * (1.0 - t * t) if tip else width
    return strip(pts, ws)


def scatter(g, n, rng, filt=None, min_dist=0.0):
    """Puntos (centro, normal) repartidos por área sobre las caras de g que cumplan filt(c, n)."""
    info = [x for x in g.face_info() if (filt is None or filt(x[0], x[1]))]
    if not info:
        return []
    tot = sum(a for _, _, a in info)
    out = []
    tries = 0
    while len(out) < n and tries < n * 50:
        tries += 1
        r = rng.uniform(0, tot)
        acc = 0.0
        for c, nr, a in info:
            acc += a
            if acc >= r:
                break
        if min_dist and any((c - o[0]).length < min_dist for o in out):
            continue
        out.append((c.copy(), nr.copy()))
    return out


def paint(g, mat_a, mat_b, pred):
    """Asigna material por cara: mat_b donde pred(centro, normal) es cierto."""
    g.fm = [mat_b if pred(c, n) else mat_a for c, n, _ in g.face_info()]
    return g


def bulge(g, which_mat, amount):
    """Empuja hacia fuera los vértices que solo pertenecen a caras de `which_mat` (almohadillas de musgo)."""
    if g.fm is None:
        return g
    own = [True] * len(g.v)
    used = [False] * len(g.v)
    for f, m in zip(g.f, g.fm):
        for i in f:
            if m is which_mat:
                used[i] = True
            else:
                own[i] = False
    vn = g.vert_normals()
    g.v = [p + vn[i] * amount if (used[i] and own[i]) else p for i, p in enumerate(g.v)]
    return g


def ground_clip(g, z=0.0, sink=0.0):
    """Aplana contra el suelo los vértices por debajo de z (bases planas que se hunden `sink`)."""
    g.v = [Vector((p.x, p.y, max(p.z, z - sink))) for p in g.v]
    return g


# ---------------------------------------------------------------------------
# Piezas orgánicas reutilizables
# ---------------------------------------------------------------------------

def wander_path(start, direction, length, nseg, rng, curl=0.35, up=0.0, gravity=0.0):
    """Camino serpenteante (ramas, raíces). Devuelve lista de Vector de nseg+1 puntos."""
    p = Vector(start)
    d = Vector(direction).normalized()
    pts = [p.copy()]
    step = length / nseg
    for i in range(nseg):
        d = (d + rvec(rng, curl) + Vector((0, 0, up - gravity))).normalized()
        p = p + d * step
        pts.append(p.copy())
    return pts


def knot_rfn(seed, amp=0.12, freq=2.5, ribs=0, rib_amp=0.0, twist=0.0):
    """Factor de radio con nudos (ruido) y costillas retorcidas para troncos."""
    def f(i, t, th):
        s = 1.0 + amp * n3((math.cos(th) * 0.6, math.sin(th) * 0.6, t * freq * 3), seed)
        if ribs:
            s += rib_amp * math.sin(ribs * th + twist * t * TAU)
        return s
    return f


def foliage_clump(center, size, seed, subdiv=3, flat=0.7, amp=0.35):
    """Racimo de follaje: bola abultada achatada (copa de cuento)."""
    g = blob(1.0, subdiv, amp=amp, freq=1.6, seed=seed, scale=(1.0, 1.0, flat), octaves=2)
    # aplana un poco la parte de abajo (masas de follaje tipo 'nube')
    g.v = [Vector((p.x, p.y, p.z if p.z > -0.25 else -0.25 + (p.z + 0.25) * 0.35)) for p in g.v]
    g.scale(size).move(*center)
    return g


# ---------------------------------------------------------------------------
# Construcción de objetos Blender
# ---------------------------------------------------------------------------

class MB:
    """Acumula Geo con materiales y crea UN objeto de malla."""

    def __init__(self):
        self.v, self.f, self.fm, self.mats = [], [], [], []
        self.a, self.uv = [], []
        self.has_uv = False

    def _mi(self, m):
        if m not in self.mats:
            self.mats.append(m)
        return self.mats.index(m)

    def add(self, g, m=None, xf=None):
        if xf is not None:
            g = g.copy().xf(xf)
        off = len(self.v)
        self.v.extend(p.copy() for p in g.v)
        self.a.extend((p.copy() for p in g.a) if g.a is not None else (p.copy() for p in g.v))
        if g.uv is not None:
            self.has_uv = True
        for k, f in enumerate(g.f):
            self.uv.append(g.uv[k] if g.uv is not None else None)
            mm = g.fm[k] if (g.fm is not None and g.fm[k] is not None) else m
            if mm is None:
                raise ValueError('cara sin material')
            self.f.append(tuple(i + off for i in f))
            self.fm.append(self._mi(mm))
        return self

    def tris(self):
        return sum(len(f) - 2 for f in self.f)

    def build(self, name, sharp=None, origin=(0, 0, 0), parent=None):
        """Crea el objeto. Los vértices están en coordenadas de mundo; `origin` fija el pivote."""
        o = Vector(origin)
        me = bpy.data.meshes.new(name)
        me.from_pydata([p - o for p in self.v], [], self.f)
        for m in self.mats:
            me.materials.append(m)
        me.polygons.foreach_set('material_index', self.fm)
        fa = me.attributes.new('flow', 'FLOAT_VECTOR', 'POINT')
        fa.data.foreach_set('vector', [c for p in self.a for c in p])
        if self.has_uv:
            uvl = me.uv_layers.new(name='UVMap')
            li = 0
            data = []
            for f, u in zip(self.f, self.uv):
                for k in range(len(f)):
                    data.extend(u[k] if u else (0.0, 0.0))
            uvl.data.foreach_set('uv', data)
        me.update()
        me.validate(clean_customdata=False)
        me.shade_smooth()
        if sharp is not None:
            me.set_sharp_from_angle(angle=math.radians(sharp))
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        ob.location = o
        if parent is not None:
            ob.parent = parent
            ob.matrix_parent_inverse = parent.matrix_world.inverted()
        return ob


def obj(name, g, m, sharp=None, origin=(0, 0, 0), parent=None):
    """Atajo: un Geo + un material -> objeto."""
    return MB().add(g, m).build(name, sharp=sharp, origin=origin, parent=parent)


# --- colisión ---------------------------------------------------------------

def _col_obj(name, g):
    nm = name if name.endswith('-colonly') else name + '-colonly'
    me = bpy.data.meshes.new(nm)
    me.from_pydata(g.v, [], g.f)
    me.update()
    ob = bpy.data.objects.new(nm, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def col_cylinder(name, r, h, seg=10, base=(0, 0, 0), r_top=None):
    g = lathe([(r, 0), (r if r_top is None else r_top, h)], seg, cap0=True, cap1=True)
    g.move(*base)
    return _col_obj(name, g)


def col_box(name, sx, sy, sz, center=(0, 0, 0), rot=(0, 0, 0)):
    g = box(sx, sy, sz)
    g.xf(Mx(center, rot))
    return _col_obj(name, g)


def col_tube(name, path, radii, seg=8):
    g = tube(path, radii, seg, cap0=True, cap1=True)
    return _col_obj(name, g)


def hull(points):
    bm = bmesh.new()
    vs = [bm.verts.new(Vector(p)) for p in points]
    bmesh.ops.convex_hull(bm, input=vs)
    bm.verts.ensure_lookup_table()
    used = set()
    for f in bm.faces:
        for v in f.verts:
            used.add(v)
    for v in list(bm.verts):
        if v not in used:
            bm.verts.remove(v)
    bm.verts.index_update()
    g = Geo([v.co.copy() for v in bm.verts], [tuple(v.index for v in f.verts) for f in bm.faces])
    bm.free()
    return g


def col_hull(name, points, max_points=40, seed=1):
    pts = list(points)
    if len(pts) > max_points:
        rng = random.Random(seed)
        # conserva extremos en cada eje y una muestra aleatoria
        keep = set()
        for ax in range(3):
            keep.add(min(range(len(pts)), key=lambda i: pts[i][ax]))
            keep.add(max(range(len(pts)), key=lambda i: pts[i][ax]))
        rest = [i for i in range(len(pts)) if i not in keep]
        rng.shuffle(rest)
        pts = [pts[i] for i in list(keep) + rest[:max_points - len(keep)]]
    return _col_obj(name, hull(pts))


# ---------------------------------------------------------------------------
# Exportación y ejecución
# ---------------------------------------------------------------------------

def scene_stats():
    vis, col_n, parts = 0, 0, {}
    for ob in bpy.context.scene.objects:
        if ob.type != 'MESH':
            continue
        t = sum(len(p.vertices) - 2 for p in ob.data.polygons)
        if ob.name.endswith('-colonly') or ob.name.endswith('-convcolonly'):
            col_n += 1
        else:
            vis += t
            parts[ob.name] = t
    return vis, col_n, parts


def export(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', export_apply=True,
                              export_yup=True, export_cameras=False, export_lights=False,
                              export_animations=False, export_extras=False)


def _save_stats(id_, vis, ncol, parts, dims):
    try:
        data = json.load(open(STATS)) if os.path.exists(STATS) else {}
    except Exception:
        data = {}
    data[id_] = {'tris': vis, 'colliders': ncol, 'objects': parts,
                 'size_m': [round(d, 2) for d in dims]}
    with open(STATS, 'w') as fh:
        json.dump(data, fh, indent=1, sort_keys=True, ensure_ascii=False)


def _dims():
    mn = Vector((1e9, 1e9, 1e9)); mx = Vector((-1e9, -1e9, -1e9))
    for ob in bpy.context.scene.objects:
        if ob.type != 'MESH' or ob.name.endswith('colonly'):
            continue
        for v in ob.data.vertices:
            w = ob.matrix_world @ v.co
            mn = Vector(map(min, mn, w)); mx = Vector(map(max, mx, w))
    return mx - mn


# Configuración por modelo (el builder puede cambiarla): resolución del atlas horneado.
CFG = {}


def run(builders, out_dir):
    """builders: {id: fn} ; cada fn construye la escena. Exporta out_dir/<id>.glb.
    Argumentos tras '--' limitan qué ids se construyen ('--nobake' salta el horneado)."""
    args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    ids = [a for a in args if a in builders] or list(builders)
    for id_ in ids:
        reset()
        CFG.clear()
        CFG.update({'res': 1024, 'bake': True, 'samples': 3, 'normal': True})
        builders[id_]()
        bpy.context.view_layer.update()
        if CFG['bake'] and '--nobake' not in args:
            import tex_env
            dt = tex_env.bake_scene(id_, CFG['res'], CFG['samples'], normal=CFG['normal'])
            print('[env] %s horneado %dpx en %.1fs' % (id_, CFG['res'], dt))
        vis, ncol, parts = scene_stats()
        dims = _dims()
        path = os.path.join(out_dir, id_ + '.glb')
        export(path)
        _save_stats(id_, vis, ncol, parts, dims)
        print('[env] %-22s tris=%6d  col=%d  size=%.2fx%.2fx%.2f  %s' %
              (id_, vis, ncol, dims.x, dims.y, dims.z, ' '.join('%s:%d' % kv for kv in parts.items())))


# ---------------------------------------------------------------------------
# Tarjetas (quads con UV propia para texturas con alfa)
# ---------------------------------------------------------------------------

def card(base, up, side, w, h, droop=0.0, segs=2, u0=0.0, u1=1.0):
    """Tarjeta rectangular que nace en `base`, crece en dirección `up` (alto h) y se extiende
    a lo ancho en `side` (ancho w). droop: cuánto cae la punta (m). UV de 0..1 (v a lo largo)."""
    up = Vector(up).normalized()
    side = Vector(side)
    side = (side - up * side.dot(up)).normalized()
    rows = []
    for i in range(segs + 1):
        t = i / segs
        p = Vector(base) + up * h * t - Vector((0, 0, droop * t * t))
        rows.append((p - side * w * 0.5, p + side * w * 0.5, t))
    v, f, uv = [], [], []
    for i, (a, b, t) in enumerate(rows):
        v += [a, b]
    for i in range(segs):
        k = i * 2
        f.append((k, k + 1, k + 3, k + 2))
        t0, t1 = rows[i][2], rows[i + 1][2]
        uv.append([(u0, t0), (u1, t0), (u1, t1), (u0, t1)])
    return Geo(v, f, uv=uv)
