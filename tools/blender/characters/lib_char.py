# -*- coding: utf-8 -*-
"""
lib_char.py - Libreria comun para modelar los personajes de DUERMEVELA por script.

Flujo de trabajo:
  1. Las formas se describen como campos de distancia con signo (SDF) en numpy:
     primitivas (esferas, elipsoides, conos redondeados, cajas, toros...) que se
     funden con uniones suaves (smooth-min), restas y desplazamientos (pliegues, ruido).
     Es el equivalente "limpio" de modelar con metaballs: las piezas se funden y no
     quedan agujeros porque el resultado es siempre un volumen cerrado.
  2. Cada pieza (un material o un grupo de materiales) se malla con OpenVDB
     (volume -> mesh, el mismo motor que usa el voxel remesh de Blender), se suaviza,
     se le asignan materiales por regiones y se decima al presupuesto.
  3. Esqueleto humanoide con los nombres exactos de docs/TECH.md, pesos automaticos
     (parent_set ARMATURE_AUTO) restringidos por pieza a un conjunto de huesos,
     transferencia de pesos entre capas de ropa y parent de hueso de los props.
  4. Exportacion a .glb (Y-up, export_apply) y variante de prueba en pose.

Convenciones: metros, origen en los pies, frente hacia -Y, izquierda del personaje = +X.
"""
import bpy, bmesh, math, os, sys
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
from mathutils.interpolate import poly_3d_calc
import openvdb

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..'))
OUT_CHARS = os.path.join(ROOT, 'assets', 'models', 'characters')
OUT_WEAPONS = os.path.join(ROOT, 'assets', 'models', 'weapons')
PREVIEWS = os.path.join(ROOT, 'tools', 'blender', 'previews')
BIG = 1.0e3
BIGB = 50.0
HI_GROUP = None   # si no es None, part() guarda una copia de alta resolucion en HIGH[HI_GROUP]
HIGH = {}


def script_args():
    """Argumentos despues de '--' en la linea de blender."""
    return sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []


# ---------------------------------------------------------------------------
# Escena
# ---------------------------------------------------------------------------
def reset():
    global HI_GROUP
    HI_GROUP = None
    HIGH.clear()
    _MATS.clear()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.armatures, bpy.data.objects):
        for d in list(coll):
            try:
                coll.remove(d)
            except Exception:
                pass


def link(obj):
    if obj.name not in bpy.context.scene.collection.objects:
        bpy.context.scene.collection.objects.link(obj)
    return obj


def select_only(objs, active=None):
    bpy.context.view_layer.update()
    for o in list(bpy.context.view_layer.objects):
        if o is not None:
            o.select_set(False)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = active or (objs[0] if objs else None)


def tri_count(obj):
    me = obj.data
    me.calc_loop_triangles()
    return len(me.loop_triangles)


# ---------------------------------------------------------------------------
# Materiales por rol
# ---------------------------------------------------------------------------
def srgb_to_lin(c):
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hexc(h):
    h = h.lstrip('#')
    return tuple(srgb_to_lin(int(h[i:i + 2], 16)) for i in (0, 2, 4))


_MATS = {}


def mat(name, color='#808080', rough=0.6, metal=0.0, emit=None, strength=0.0, alpha=1.0,
        spec=0.5, coat=0.0, tex=None, **texargs):
    """Material Principled con Base Color en el nodo. name = rol (+ sufijo de variante)."""
    if name in _MATS:
        return _MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    col = hexc(color) if isinstance(color, str) else color
    bsdf.inputs['Base Color'].default_value = (*col, 1.0)
    bsdf.inputs['Roughness'].default_value = rough
    bsdf.inputs['Metallic'].default_value = metal
    try:
        bsdf.inputs['Specular IOR Level'].default_value = spec
    except Exception:
        pass
    if coat > 0:
        try:
            bsdf.inputs['Coat Weight'].default_value = coat
        except Exception:
            pass
    if emit is not None:
        ec = hexc(emit) if isinstance(emit, str) else emit
        bsdf.inputs['Emission Color'].default_value = (*ec, 1.0)
        bsdf.inputs['Emission Strength'].default_value = strength
    if alpha < 1.0:
        bsdf.inputs['Alpha'].default_value = alpha
        try:
            m.surface_render_method = 'BLENDED'
        except Exception:
            pass
    m.diffuse_color = (*col, 1.0)
    m['dv_color'] = color if isinstance(color, str) else '#808080'
    m['dv_rough'] = rough; m['dv_metal'] = metal; m['dv_spec'] = spec
    m['dv_emit'] = (emit if isinstance(emit, str) else '') if emit is not None else ''
    m['dv_strength'] = strength
    if tex is not None:
        m['dv_tex'] = tex
    for k, v in texargs.items():
        if isinstance(v, (list, tuple)) and v and isinstance(v[0], (list, tuple)):
            v = [float(x) for t in v for x in t]
        m['dv_' + k] = v
    _MATS[name] = m
    return m


def glow(name, color, strength=4.0, base=None):
    return mat(name, base or color, rough=0.4, emit=color, strength=strength)


# ---------------------------------------------------------------------------
# SDF (numpy)
# ---------------------------------------------------------------------------
def _v(a):
    return np.asarray(a, dtype=np.float32)


def rot(x=0.0, y=0.0, z=0.0):
    """Matriz 3x3 local->mundo a partir de Euler XYZ en grados (R = Rz*Ry*Rx)."""
    return np.array(Matrix.Rotation(math.radians(z), 3, 'Z') @ Matrix.Rotation(math.radians(y), 3, 'Y')
                    @ Matrix.Rotation(math.radians(x), 3, 'X'), dtype=np.float32)


def rot_axis(axis, deg):
    return np.array(Matrix.Rotation(math.radians(deg), 3, Vector(axis)), dtype=np.float32)


def rot_to(direction, up=(0, 0, 1)):
    """Rotacion cuyo eje local Z apunta a 'direction'."""
    d = Vector(direction).normalized()
    q = Vector((0, 0, 1)).rotation_difference(d)
    return np.array(q.to_matrix(), dtype=np.float32)


def _smin(a, b, k):
    if k <= 0:
        return np.minimum(a, b)
    h = np.maximum(k - np.abs(a - b), 0.0) / k
    return np.minimum(a, b) - h * h * k * 0.25


def _smax(a, b, k):
    return -_smin(-a, -b, k)


def _len(v):
    return np.sqrt(np.sum(v * v, axis=-1))


class N:
    """Nodo SDF: eval(P) -> distancia (negativa dentro). bmin/bmax = caja envolvente."""
    bmin = None
    bmax = None

    def __or__(self, o):
        return U(self, o)

    def __sub__(self, o):
        return Sub(self, o)

    def __and__(self, o):
        return Inter(self, o)

    def inbox(self, P, pad=0.0):
        return np.all((P >= self.bmin - pad) & (P <= self.bmax + pad), axis=1)


class Sphere(N):
    def __init__(self, c, r):
        self.c = _v(c); self.r = float(r)
        self.bmin = self.c - r; self.bmax = self.c + r

    def eval(self, P):
        return _len(P - self.c) - self.r


class Ellipsoid(N):
    def __init__(self, c, r, R=None):
        self.c = _v(c); self.r = _v(r)
        self.R = np.eye(3, dtype=np.float32) if R is None else _v(R)
        half = np.sqrt(((self.R * self.r[None, :]) ** 2).sum(axis=1))
        self.bmin = self.c - half; self.bmax = self.c + half

    def eval(self, P):
        p = (P - self.c) @ self.R
        k0 = _len(p / self.r)
        k1 = _len(p / (self.r * self.r))
        return k0 * (k0 - 1.0) / np.maximum(k1, 1e-9)


class RoundCone(N):
    """Cono redondeado (capsula con radios distintos en cada extremo)."""

    def __init__(self, a, b, ra, rb):
        self.a = _v(a); self.b = _v(b); self.ra = float(ra); self.rb = float(rb)
        r = max(ra, rb)
        self.bmin = np.minimum(self.a - ra, self.b - rb)
        self.bmax = np.maximum(self.a + ra, self.b + rb)

    def eval(self, P):
        a, b, r1, r2 = self.a, self.b, self.ra, self.rb
        ba = b - a
        l2 = float(np.dot(ba, ba))
        if l2 < 1e-12:
            return _len(P - a) - max(r1, r2)
        rr = r1 - r2
        a2 = l2 - rr * rr
        il2 = 1.0 / l2
        pa = P - a
        y = pa @ ba
        z = y - l2
        q = pa * l2 - ba[None, :] * y[:, None]
        x2 = np.sum(q * q, axis=1)
        y2 = y * y * l2
        z2 = z * z * l2
        k = np.sign(rr) * rr * rr * x2
        d = (np.sqrt(np.maximum(x2 * a2 * il2, 0)) + y * rr) * il2 - r1
        m1 = np.sign(z) * a2 * z2 > k
        m2 = (np.sign(y) * a2 * y2 < k) & ~m1
        d = np.where(m1, np.sqrt(x2 + z2) * il2 - r2, d)
        d = np.where(m2, np.sqrt(x2 + y2) * il2 - r1, d)
        return d


def Capsule(a, b, r):
    return RoundCone(a, b, r, r)


class Box(N):
    """Caja redondeada: half = semiejes, r = radio de redondeo (dentro de half)."""

    def __init__(self, c, half, r=0.0, R=None):
        self.c = _v(c); self.h = _v(half); self.r = float(r)
        self.R = np.eye(3, dtype=np.float32) if R is None else _v(R)
        ext = np.abs(self.R) @ self.h
        self.bmin = self.c - ext; self.bmax = self.c + ext

    def eval(self, P):
        p = (P - self.c) @ self.R
        q = np.abs(p) - self.h + self.r
        return _len(np.maximum(q, 0.0)) + np.minimum(np.max(q, axis=1), 0.0) - self.r


class Torus(N):
    """Toro con eje local Z."""

    def __init__(self, c, R0, r, R=None):
        self.c = _v(c); self.R0 = float(R0); self.r = float(r)
        self.R = np.eye(3, dtype=np.float32) if R is None else _v(R)
        ext = np.abs(self.R) @ _v([R0 + r, R0 + r, r])
        self.bmin = self.c - ext; self.bmax = self.c + ext

    def eval(self, P):
        p = (P - self.c) @ self.R
        qx = np.sqrt(p[:, 0] ** 2 + p[:, 1] ** 2) - self.R0
        return np.sqrt(qx * qx + p[:, 2] ** 2) - self.r


class Cylinder(N):
    """Cilindro con tapas entre a y b, radio r, redondeo de borde rr."""

    def __init__(self, a, b, r, rr=0.0):
        self.a0 = _v(a); self.b0 = _v(b); self.r = float(r); self.rr = float(rr)
        d = self.b0 - self.a0; L = np.linalg.norm(d); u = d / L
        self.a = self.a0 + u * rr; self.b = self.b0 - u * rr
        self.bmin = np.minimum(self.a0, self.b0) - r; self.bmax = np.maximum(self.a0, self.b0) + r

    def eval(self, P):
        r = self.r - self.rr
        ba = self.b - self.a; pa = P - self.a
        baba = float(np.dot(ba, ba)); paba = pa @ ba
        x = _len(pa * baba - ba[None, :] * paba[:, None]) - r * baba
        y = np.abs(paba - baba * 0.5) - baba * 0.5
        x2 = x * x; y2 = y * y * baba
        inside = np.maximum(x, y) < 0
        d = np.where(inside, -np.minimum(x2, y2), np.where(x > 0, x2, 0) + np.where(y > 0, y2, 0))
        return np.sign(d) * np.sqrt(np.abs(d)) / baba - self.rr


class CappedCone(N):
    """Cono truncado entre a (radio ra) y b (radio rb), con redondeo de borde rr."""

    def __init__(self, a, b, ra, rb, rr=0.0):
        a = _v(a); b = _v(b)
        u = (b - a) / np.linalg.norm(b - a)
        self.a = a + u * rr; self.b = b - u * rr
        self.ra = float(ra) - rr; self.rb = float(rb) - rr; self.rr = float(rr)
        r = max(ra, rb)
        self.bmin = np.minimum(a, b) - r; self.bmax = np.maximum(a, b) + r

    def eval(self, P):
        a, b, ra, rb = self.a, self.b, self.ra, self.rb
        rba = rb - ra
        ba = b - a
        baba = float(np.dot(ba, ba))
        pa = P - a
        papa = np.sum(pa * pa, axis=1)
        paba = (pa @ ba) / baba
        x = np.sqrt(np.maximum(papa - paba * paba * baba, 0))
        cax = np.maximum(0.0, x - np.where(paba < 0.5, ra, rb))
        cay = np.abs(paba - 0.5) - 0.5
        k = rba * rba + baba
        f = np.clip((rba * (x - ra) + paba * baba) / k, 0.0, 1.0)
        cbx = x - ra - f * rba
        cby = paba - f
        s = np.where((cbx < 0) & (cay < 0), -1.0, 1.0)
        return s * np.sqrt(np.minimum(cax * cax + cay * cay * baba, cbx * cbx + cby * cby * baba)) - self.rr


class Octa(N):
    """Octaedro (para cristales); usar Xform para alargarlo."""

    def __init__(self, c, s, R=None):
        self.c = _v(c); self.s = float(s)
        self.R = np.eye(3, dtype=np.float32) if R is None else _v(R)
        self.bmin = self.c - s; self.bmax = self.c + s

    def eval(self, P):
        p = np.abs((P - self.c) @ self.R)
        return (p.sum(axis=1) - self.s) * 0.57735027


class Plane(N):
    """Semiespacio: dentro donde dot(n,p) < h."""

    def __init__(self, n, h):
        self.n = _v(n) / np.linalg.norm(n); self.h = float(h)
        self.bmin = _v([-BIGB] * 3); self.bmax = _v([BIGB] * 3)

    def eval(self, P):
        return P @ self.n - self.h


class Custom(N):
    def __init__(self, fn, bmin, bmax):
        self.fn = fn; self.bmin = _v(bmin); self.bmax = _v(bmax)

    def eval(self, P):
        return self.fn(P).astype(np.float32)


class U(N):
    """Union (suave si k>0)."""

    def __init__(self, *children, k=0.0):
        ch = []
        for c in children:
            if isinstance(c, (list, tuple)):
                ch.extend(c)
            elif c is not None:
                ch.append(c)
        self.ch = ch; self.k = float(k)
        self.bmin = np.min([c.bmin for c in ch], axis=0)
        self.bmax = np.max([c.bmax for c in ch], axis=0)

    def eval(self, P):
        d = np.full(len(P), BIG, np.float32)
        for c in self.ch:
            idx = np.nonzero(c.inbox(P, self.k + 1e-4))[0]
            if len(idx) == 0:
                continue
            d[idx] = _smin(d[idx], c.eval(P[idx]), self.k)
        return d


class Sub(N):
    """a - b (resta suave si k>0)."""

    def __init__(self, a, b, k=0.0):
        self.a = a; self.b = b; self.k = float(k)
        self.bmin = a.bmin; self.bmax = a.bmax

    def eval(self, P):
        d = self.a.eval(P)
        idx = np.nonzero(self.b.inbox(P, self.k + 1e-4))[0]
        if len(idx):
            d[idx] = _smax(d[idx], -self.b.eval(P[idx]), self.k)
        return d


class Inter(N):
    def __init__(self, a, b, k=0.0):
        self.a = a; self.b = b; self.k = float(k)
        self.bmin = np.maximum(a.bmin, b.bmin); self.bmax = np.minimum(a.bmax, b.bmax)

    def eval(self, P):
        return _smax(self.a.eval(P), self.b.eval(P), self.k)


class Shell(N):
    """Cascara de grosor 2*t alrededor de la superficie de a."""

    def __init__(self, a, t):
        self.a = a; self.t = float(t)
        self.bmin = a.bmin - t; self.bmax = a.bmax + t

    def eval(self, P):
        return np.abs(self.a.eval(P)) - self.t


class Inflate(N):
    def __init__(self, a, r):
        self.a = a; self.r = float(r)
        self.bmin = a.bmin - max(r, 0); self.bmax = a.bmax + max(r, 0)

    def eval(self, P):
        return self.a.eval(P) - self.r


class Displace(N):
    """d + fn(P); amp = cota del desplazamiento (para la caja)."""

    def __init__(self, a, fn, amp):
        self.a = a; self.fn = fn; self.amp = float(amp)
        self.bmin = a.bmin - amp; self.bmax = a.bmax + amp

    def eval(self, P):
        return self.a.eval(P) + self.fn(P).astype(np.float32)


class Xform(N):
    """Transforma un nodo: p_mundo = A @ p_local + t (A puede escalar)."""

    def __init__(self, a, A=None, t=(0, 0, 0)):
        self.a = a
        self.A = np.eye(3, dtype=np.float32) if A is None else _v(A)
        self.t = _v(t)
        self.Ainv_T = np.linalg.inv(self.A).T.astype(np.float32)
        self.s = float(np.linalg.svd(self.A, compute_uv=False).min())
        cs = np.array([[x, y, z] for x in (a.bmin[0], a.bmax[0]) for y in (a.bmin[1], a.bmax[1])
                       for z in (a.bmin[2], a.bmax[2])], dtype=np.float32)
        w = cs @ self.A.T + self.t
        self.bmin = w.min(axis=0); self.bmax = w.max(axis=0)

    def eval(self, P):
        return self.a.eval((P - self.t) @ self.Ainv_T) * self.s


def MirrorX(a):
    return Xform(a, np.diag([-1.0, 1.0, 1.0]))


def sym(a, k=0.0):
    """Union de a y su espejo en X."""
    return U(a, MirrorX(a), k=k)


def Scale(a, s, about=(0, 0, 0)):
    s = np.array(s if hasattr(s, '__len__') else [s, s, s], dtype=np.float32)
    about = _v(about)
    return Xform(a, np.diag(s), about - s * about)


def Tube(points, radii, k=0.0):
    """Tubo por una polilinea con radio variable (cadena de conos redondeados)."""
    pts = [_v(p) for p in points]
    if not hasattr(radii, '__len__'):
        radii = [radii] * len(pts)
    segs = [RoundCone(pts[i], pts[i + 1], radii[i], radii[i + 1]) for i in range(len(pts) - 1)]
    return U(*segs, k=k)


def bezier(p0, p1, p2, p3=None, n=12):
    """Puntos de una curva de Bezier cuadratica o cubica."""
    p0, p1, p2 = _v(p0), _v(p1), _v(p2)
    out = []
    for i in range(n + 1):
        t = i / n
        if p3 is None:
            out.append((1 - t) ** 2 * p0 + 2 * (1 - t) * t * p1 + t * t * p2)
        else:
            q3 = _v(p3)
            out.append((1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * p1 + 3 * (1 - t) * t * t * p2 + t ** 3 * q3)
    return out


def lerp(a, b, t):
    return a + (b - a) * t


# Ruido de valor 3D (vectorizado) para irregularidades organicas
def _hash3(ix, iy, iz, seed):
    h = (ix * 73856093) ^ (iy * 19349663) ^ (iz * 83492791) ^ (seed * 2654435761)
    h = (h ^ (h >> 13)) * 1274126177
    h = h ^ (h >> 16)
    return (h & 0xFFFF).astype(np.float32) / 65535.0


def vnoise(P, freq=1.0, seed=0):
    p = P.astype(np.float64) * freq
    i = np.floor(p).astype(np.int64)
    f = (p - i).astype(np.float32)
    f = f * f * (3 - 2 * f)
    out = np.zeros(len(P), np.float32)
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = (f[:, 0] if dx else 1 - f[:, 0]) * (f[:, 1] if dy else 1 - f[:, 1]) * (f[:, 2] if dz else 1 - f[:, 2])
                out += w * _hash3(i[:, 0] + dx, i[:, 1] + dy, i[:, 2] + dz, seed)
    return out * 2.0 - 1.0


def fbm(P, freq=1.0, octaves=3, seed=0):
    out = np.zeros(len(P), np.float32); a = 1.0; tot = 0.0
    for o in range(octaves):
        out += a * vnoise(P, freq * (2 ** o), seed + o * 17)
        tot += a; a *= 0.5
    return out / tot


# ---------------------------------------------------------------------------
# Mallado de SDF -> malla de Blender
# ---------------------------------------------------------------------------
def eval_grid(shape, voxel, pad=3, chunk=600000):
    bmin = shape.bmin - pad * voxel
    bmax = shape.bmax + pad * voxel
    n = (np.ceil((bmax - bmin) / voxel).astype(int) + 1)
    xs = bmin[0] + np.arange(n[0], dtype=np.float32) * voxel
    ys = bmin[1] + np.arange(n[1], dtype=np.float32) * voxel
    zs = bmin[2] + np.arange(n[2], dtype=np.float32) * voxel
    d = np.empty((n[0], n[1], n[2]), np.float32)
    slab = max(1, chunk // (n[1] * n[2]))
    Y, Z = np.meshgrid(ys, zs, indexing='ij')
    for i0 in range(0, n[0], slab):
        i1 = min(n[0], i0 + slab)
        X = np.repeat(xs[i0:i1], n[1] * n[2])
        P = np.stack([X, np.tile(Y.ravel(), i1 - i0), np.tile(Z.ravel(), i1 - i0)], axis=1)
        d[i0:i1] = shape.eval(P).reshape(i1 - i0, n[1], n[2])
    # borde positivo -> superficie cerrada
    b = voxel * 3
    d[0] = d[-1] = b; d[:, 0] = d[:, -1] = b; d[:, :, 0] = d[:, :, -1] = b
    return d, bmin


def sdf_to_mesh(name, shape, voxel, adapt=0.0):
    d, bmin = eval_grid(shape, voxel)
    band = voxel * 3.0
    d = np.clip(d, -band, band)
    g = openvdb.FloatGrid(band)
    g.copyFromArray(np.ascontiguousarray(d))
    pts, tris, quads = g.convertToPolygons(0.0, adapt)
    pts = np.asarray(pts, np.float64) * voxel + bmin
    faces = [tuple(int(i) for i in t) for t in np.asarray(tris)] + [tuple(int(i) for i in q) for q in np.asarray(quads)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(pts.tolist(), [], faces)
    me.validate()
    obj = bpy.data.objects.new(name, me)
    link(obj)
    # normales hacia fuera
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=voxel * 0.01)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free()
    if _signed_volume(me) < 0:
        bm = bmesh.new(); bm.from_mesh(me)
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
        bm.to_mesh(me); bm.free()
    return obj


def _signed_volume(me):
    me.calc_loop_triangles()
    v = 0.0
    co = [x.co for x in me.vertices]
    for t in me.loop_triangles:
        a, b, c = (co[i] for i in t.vertices)
        v += a.dot(b.cross(c))
    return v / 6.0


def apply_mods(obj):
    dg = bpy.context.evaluated_depsgraph_get()
    eo = obj.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(eo, preserve_all_data_layers=True, depsgraph=dg)
    old = obj.data
    obj.modifiers.clear()
    obj.data = me
    me.name = old.name
    bpy.data.meshes.remove(old)


def smooth(obj, factor=0.5, iters=2):
    if iters <= 0:
        return
    m = obj.modifiers.new('smooth', 'SMOOTH')
    m.factor = factor; m.iterations = iters
    apply_mods(obj)


def _material_boundary_group(obj):
    """Grupo 'keep' con peso 0 en los vertices de borde entre materiales (se protegen al decimar)."""
    me = obj.data
    if len(me.materials) < 2:
        return None
    n = len(me.vertices)
    np_ = len(me.polygons)
    mi = np.zeros(np_, np.int32); me.polygons.foreach_get('material_index', mi)
    lt = np.zeros(np_, np.int32); me.polygons.foreach_get('loop_total', lt)
    nl = len(me.loops)
    lv = np.zeros(nl, np.int32); me.loops.foreach_get('vertex_index', lv)
    fm = np.repeat(mi, lt)
    vmin = np.full(n, 999, np.int32); vmax = np.full(n, -1, np.int32)
    np.minimum.at(vmin, lv, fm); np.maximum.at(vmax, lv, fm)
    border = vmin != vmax
    if not border.any():
        return None
    vg = obj.vertex_groups.new(name='_keep')
    vg.add([int(i) for i in np.nonzero(~border)[0]], 1.0, 'REPLACE')
    vg.add([int(i) for i in np.nonzero(border)[0]], 0.0, 'REPLACE')
    return vg


def decimate(obj, target_tris, keep_borders=True):
    n = tri_count(obj)
    if target_tris and n > target_tris:
        vg = _material_boundary_group(obj) if keep_borders else None
        m = obj.modifiers.new('dec', 'DECIMATE')
        m.decimate_type = 'COLLAPSE'
        m.ratio = target_tris / n
        m.use_collapse_triangulate = True
        if vg is not None:
            m.vertex_group = vg.name
            m.vertex_group_factor = 20.0
        apply_mods(obj)
        if vg is not None:
            obj.vertex_groups.remove(obj.vertex_groups['_keep'])


def set_materials(obj, mats):
    obj.data.materials.clear()
    for m in mats:
        obj.data.materials.append(m)


def assign_regions(obj, base_mat, regions):
    """regions: lista de (material, fn(P)->mascara bool) evaluadas sobre centros de cara (mundo)."""
    mats = [base_mat] + [r[0] for r in regions if r[0] not in (base_mat,)]
    uniq = []
    for m in mats:
        if m not in uniq:
            uniq.append(m)
    set_materials(obj, uniq)
    me = obj.data
    n = len(me.polygons)
    if not regions or n == 0:
        return
    C = np.empty(n * 3, np.float32)
    me.polygons.foreach_get('center', C)
    C = C.reshape(n, 3)
    mw = np.array(obj.matrix_world, np.float32)
    C = C @ mw[:3, :3].T + mw[:3, 3]
    idx = np.zeros(n, np.int32)
    for m, fn in regions:
        mask = fn(C)
        idx[mask] = uniq.index(m)
    me.polygons.foreach_set('material_index', idx)
    me.update()


def shade(obj, smooth_=True, sharp_angle=None):
    me = obj.data
    if smooth_:
        me.shade_smooth()
        if sharp_angle is not None:
            try:
                me.set_sharp_from_angle(angle=math.radians(sharp_angle))
            except Exception:
                pass
    else:
        me.shade_flat()


def part(name, shape, voxel, mat_, target=None, regions=None, smooth_iter=2, smooth_fac=0.5,
         adapt=0.0, flat=False, sharp=None):
    """Malla una pieza SDF completa: mallado, suavizado, materiales, decimado y sombreado."""
    obj = sdf_to_mesh(name, shape, voxel, adapt)
    smooth(obj, smooth_fac, smooth_iter)
    assign_regions(obj, mat_, regions or [])
    if HI_GROUP is not None:
        hi = obj.copy(); hi.data = obj.data.copy(); hi.name = name + '_hi'
        link(hi)
        HIGH.setdefault(HI_GROUP, []).append(hi)
    decimate(obj, target)
    _cleanup(obj)
    shade(obj, not flat, sharp)
    return obj


def _cleanup(obj):
    me = obj.data
    me.validate(verbose=False)
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.dissolve_degenerate(bm, dist=1e-6, edges=bm.edges)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.calc_area() < 1e-12], context='FACES')
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context='VERTS')
    bm.to_mesh(me); bm.free()
    me.validate(verbose=False)


# ---------------------------------------------------------------------------
# Primitivas de malla directas (props duros, pocos poligonos)
# ---------------------------------------------------------------------------
def mesh_from_bm(name, bm, mat_=None):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    obj = bpy.data.objects.new(name, me)
    link(obj)
    if mat_ is not None:
        set_materials(obj, [mat_])
    return obj


def prim_sphere(name, c, r, mat_, seg=12, rings=8, scale=(1, 1, 1)):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=r)
    for v in bm.verts:
        v.co = Vector((v.co.x * scale[0], v.co.y * scale[1], v.co.z * scale[2])) + Vector(c)
    o = mesh_from_bm(name, bm, mat_)
    shade(o)
    return o


def prim_cyl(name, a, b, r1, r2, mat_, seg=10, cap=True):
    a, b = Vector(a), Vector(b)
    L = (b - a).length
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=cap, cap_tris=False, segments=seg, radius1=r1, radius2=r2, depth=L)
    q = Vector((0, 0, 1)).rotation_difference((b - a).normalized())
    M = Matrix.Translation((a + b) / 2) @ q.to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=M, verts=bm.verts)
    o = mesh_from_bm(name, bm, mat_)
    shade(o)
    return o


def join(objs, name=None):
    objs = [o for o in objs if o is not None]
    if len(objs) == 1:
        if name:
            objs[0].name = name
        return objs[0]
    select_only(objs, objs[0])
    bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    if name:
        o.name = name
        o.data.name = name
    return o


def merge_materials(obj):
    """Une slots con el mismo material (tras join)."""
    me = obj.data
    mats = list(me.materials)
    uniq = []
    for m in mats:
        if m not in uniq:
            uniq.append(m)
    remap = [uniq.index(m) for m in mats]
    n = len(me.polygons)
    idx = np.zeros(n, np.int32)
    me.polygons.foreach_get('material_index', idx)
    idx = np.array(remap, np.int32)[idx]
    me.materials.clear()
    for m in uniq:
        me.materials.append(m)
    me.polygons.foreach_set('material_index', idx)
    me.update()


# ---------------------------------------------------------------------------
# Esqueleto humanoide
# ---------------------------------------------------------------------------
HUMANOID = ['root', 'hips', 'spine', 'chest', 'neck', 'head',
            'upper_arm.L', 'lower_arm.L', 'hand.L', 'upper_arm.R', 'lower_arm.R', 'hand.R',
            'upper_leg.L', 'lower_leg.L', 'foot.L', 'upper_leg.R', 'lower_leg.R', 'foot.R']


def build_armature(bones, name='Armature'):
    """bones: lista de (nombre, head, tail, padre, conectado, eje_roll_Z)."""
    ad = bpy.data.armatures.new(name)
    arm = bpy.data.objects.new(name, ad)
    link(arm)
    ad.display_type = 'STICK'
    select_only([arm], arm)
    bpy.ops.object.mode_set(mode='EDIT')
    eb = ad.edit_bones
    for (bn, h, t, par, con, rollz) in bones:
        b = eb.new(bn)
        b.head = Vector(h); b.tail = Vector(t)
        if par:
            b.parent = eb[par]
            b.use_connect = bool(con)
        d = (b.tail - b.head).normalized()
        ax = Vector(rollz if rollz is not None else (0, -1, 0))
        if abs(d.dot(ax.normalized())) > 0.95:
            ax = Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((0, -1, 0))
        b.align_roll(ax)
    bpy.ops.object.mode_set(mode='OBJECT')
    return arm


def humanoid(j, extra=()):
    """Construye la lista de huesos a partir de puntos clave (diccionario j).
    Claves: hips, spine, chest, neck, head, head_top, shoulder_L, elbow_L, wrist_L, hand_tip_L,
            hip_L, knee_L, ankle_L, toe_L (los .R se obtienen por simetria si faltan)."""
    def m(p):
        return (-p[0], p[1], p[2])
    for k in list(j.keys()):
        if k.endswith('_L') and k[:-2] + '_R' not in j:
            j[k[:-2] + '_R'] = m(j[k])
    B = [('root', (0, 0, 0), (0, 0, j['hips'][2] * 0.25), None, False, None),
         ('hips', j['hips'], j['spine'], 'root', False, None),
         ('spine', j['spine'], j['chest'], 'hips', True, None),
         ('chest', j['chest'], j['neck'], 'spine', True, None),
         ('neck', j['neck'], j['head'], 'chest', True, None),
         ('head', j['head'], j['head_top'], 'neck', True, None)]
    for s in ('L', 'R'):
        B += [('upper_arm.' + s, j['shoulder_' + s], j['elbow_' + s], 'chest', False, None),
              ('lower_arm.' + s, j['elbow_' + s], j['wrist_' + s], 'upper_arm.' + s, True, None),
              ('hand.' + s, j['wrist_' + s], j['hand_tip_' + s], 'lower_arm.' + s, True, None),
              ('upper_leg.' + s, j['hip_' + s], j['knee_' + s], 'hips', False, None),
              ('lower_leg.' + s, j['knee_' + s], j['ankle_' + s], 'upper_leg.' + s, True, None),
              ('foot.' + s, j['ankle_' + s], j['toe_' + s], 'lower_leg.' + s, True, (0, 0, 1))]
    B += list(extra)
    return B


def chain(prefix, points, parent, rollz=None):
    """Cadena de huesos prefix.1..n a partir de n+1 puntos."""
    out = []
    for i in range(len(points) - 1):
        out.append(('%s.%d' % (prefix, i + 1), tuple(points[i]), tuple(points[i + 1]),
                    parent if i == 0 else '%s.%d' % (prefix, i), i > 0, rollz))
    return out


# ---------------------------------------------------------------------------
# Pesos
# ---------------------------------------------------------------------------
def _add_arm_mod(obj, arm):
    if not any(m.type == 'ARMATURE' for m in obj.modifiers):
        mo = obj.modifiers.new('Armature', 'ARMATURE')
        mo.object = arm
    obj.parent = arm
    obj.parent_type = 'OBJECT'
    obj.matrix_parent_inverse = arm.matrix_world.inverted()


def weight_auto(obj, arm, bones):
    """Pesos automaticos (heat) usando solo 'bones' como huesos deformadores."""
    saved = {b.name: b.use_deform for b in arm.data.bones}
    for b in arm.data.bones:
        b.use_deform = b.name in bones
    select_only([obj, arm], arm)
    bpy.ops.object.parent_set(type='ARMATURE_AUTO')
    for b in arm.data.bones:
        b.use_deform = saved[b.name]
    # vertices sin peso -> hueso mas cercano
    fill_unweighted(obj, arm, bones)
    normalize_weights(obj)


def weight_rigid(obj, arm, bone):
    obj.vertex_groups.clear()
    vg = obj.vertex_groups.new(name=bone)
    vg.add(list(range(len(obj.data.vertices))), 1.0, 'REPLACE')
    _add_arm_mod(obj, arm)


def _bone_segments(arm, bones):
    out = []
    for bn in bones:
        b = arm.data.bones[bn]
        out.append((bn, np.array(arm.matrix_world @ b.head_local), np.array(arm.matrix_world @ b.tail_local)))
    return out


def _seg_dist(P, a, b):
    ab = b - a
    t = np.clip(((P - a) @ ab) / max(np.dot(ab, ab), 1e-9), 0, 1)
    return np.linalg.norm(P - (a + t[:, None] * ab), axis=1)


def _verts_world(obj):
    n = len(obj.data.vertices)
    co = np.empty(n * 3, np.float32)
    obj.data.vertices.foreach_get('co', co)
    co = co.reshape(n, 3)
    mw = np.array(obj.matrix_world, np.float32)
    return co @ mw[:3, :3].T + mw[:3, 3]


def _weights_matrix(obj, names):
    n = len(obj.data.vertices)
    W = np.zeros((n, len(names)), np.float32)
    gi = {vg.index: names.index(vg.name) for vg in obj.vertex_groups if vg.name in names}
    for v in obj.data.vertices:
        for g in v.groups:
            if g.group in gi:
                W[v.index, gi[g.group]] = g.weight
    return W


def _write_weights(obj, names, W, thresh=0.002):
    obj.vertex_groups.clear()
    vgs = [obj.vertex_groups.new(name=nm) for nm in names]
    for j, vg in enumerate(vgs):
        col = W[:, j]
        nz = np.nonzero(col > thresh)[0]
        for i in nz:
            vg.add([int(i)], float(col[i]), 'REPLACE')


def weight_distance(obj, arm, bones, power=4.0, falloff=None):
    """Pesos por distancia a los segmentos de hueso (suaves, para piezas sueltas)."""
    P = _verts_world(obj)
    segs = _bone_segments(arm, bones)
    D = np.stack([_seg_dist(P, a, b) for (_, a, b) in segs], axis=1) + 1e-4
    W = 1.0 / D ** power
    W /= W.sum(axis=1, keepdims=True)
    _write_weights(obj, bones, W)
    _add_arm_mod(obj, arm)
    normalize_weights(obj)


def weight_fn(obj, arm, fn, bones):
    """Pesos dados por una funcion fn(P)->matriz (n, len(bones))."""
    P = _verts_world(obj)
    W = np.maximum(fn(P), 0).astype(np.float32)
    s = W.sum(axis=1, keepdims=True); s[s == 0] = 1
    _write_weights(obj, bones, W / s)
    _add_arm_mod(obj, arm)
    normalize_weights(obj)


def fill_unweighted(obj, arm, bones):
    names = [vg.name for vg in obj.vertex_groups]
    if not names:
        for bn in bones:
            obj.vertex_groups.new(name=bn)
        names = list(bones)
    W = _weights_matrix(obj, names)
    empty = np.nonzero(W.sum(axis=1) < 1e-4)[0]
    if len(empty) == 0:
        return
    P = _verts_world(obj)[empty]
    segs = _bone_segments(arm, [b for b in bones if b in names] or bones)
    D = np.stack([_seg_dist(P, a, b) for (_, a, b) in segs], axis=1)
    nearest = np.argmin(D, axis=1)
    for i, vi in enumerate(empty):
        bn = segs[nearest[i]][0]
        vg = obj.vertex_groups.get(bn) or obj.vertex_groups.new(name=bn)
        vg.add([int(vi)], 1.0, 'REPLACE')
    print('  [pesos] %s: %d vertices sin peso rellenados' % (obj.name, len(empty)))


def normalize_weights(obj, limit=4):
    names = [vg.name for vg in obj.vertex_groups]
    if not names:
        return
    W = _weights_matrix(obj, names)
    if W.shape[1] > limit:
        order = np.argsort(-W, axis=1)
        keep = np.zeros_like(W, bool)
        np.put_along_axis(keep, order[:, :limit], True, axis=1)
        W = np.where(keep, W, 0)
    s = W.sum(axis=1, keepdims=True); s[s == 0] = 1
    _write_weights(obj, names, W / s)


def smooth_weights(obj, iters=3, factor=0.5):
    """Suaviza los pesos sobre la topologia (Laplaciano)."""
    names = [vg.name for vg in obj.vertex_groups]
    W = _weights_matrix(obj, names)
    me = obj.data
    ne = len(me.edges)
    E = np.empty(ne * 2, np.int32); me.edges.foreach_get('vertices', E); E = E.reshape(ne, 2)
    n = len(me.vertices)
    for _ in range(iters):
        acc = np.zeros_like(W); cnt = np.zeros((n, 1), np.float32)
        np.add.at(acc, E[:, 0], W[E[:, 1]]); np.add.at(acc, E[:, 1], W[E[:, 0]])
        np.add.at(cnt, E[:, 0], 1); np.add.at(cnt, E[:, 1], 1)
        cnt[cnt == 0] = 1
        W = W * (1 - factor) + (acc / cnt) * factor
    _write_weights(obj, names, W)
    normalize_weights(obj)


def weight_transfer(src, dst, arm, bones=None):
    """Copia pesos de src (superficie mas cercana, interpolado) a dst."""
    sm = src.data
    sm.calc_loop_triangles()
    sv = [src.matrix_world @ v.co for v in sm.vertices]
    tris = [tuple(t.vertices) for t in sm.loop_triangles]
    bvh = BVHTree.FromPolygons(sv, tris)
    names = [vg.name for vg in src.vertex_groups if (bones is None or vg.name in bones)]
    Ws = _weights_matrix(src, names)
    P = _verts_world(dst)
    Wd = np.zeros((len(P), len(names)), np.float32)
    for i, p in enumerate(P):
        loc, nor, ti, dist = bvh.find_nearest(Vector(p))
        if ti is None:
            continue
        t = tris[ti]
        bc = poly_3d_calc([sv[t[0]], sv[t[1]], sv[t[2]]], loc)
        Wd[i] = bc[0] * Ws[t[0]] + bc[1] * Ws[t[1]] + bc[2] * Ws[t[2]]
    _write_weights(dst, names, Wd)
    _add_arm_mod(dst, arm)
    normalize_weights(dst)


def parent_bone(obj, arm, bone):
    """Parent de hueso conservando la transformacion de mundo."""
    bpy.context.view_layer.update()
    mw = obj.matrix_world.copy()
    obj.parent = arm
    obj.parent_type = 'BONE'
    obj.parent_bone = bone
    obj.matrix_parent_inverse = Matrix.Identity(4)
    bpy.context.view_layer.update()
    obj.matrix_world = mw
    bpy.context.view_layer.update()


def set_origin(obj, point):
    """Mueve el origen del objeto a 'point' (mundo) sin mover la geometria."""
    p = Vector(point)
    mw = obj.matrix_world
    local = mw.inverted() @ p
    obj.data.transform(Matrix.Translation(-local))
    obj.matrix_world = mw @ Matrix.Translation(local)


# ---------------------------------------------------------------------------
# Pose de prueba y exportacion
# ---------------------------------------------------------------------------
def rotate_bone_world(arm, bone, axis, deg):
    """Rota un pose bone alrededor de un eje en espacio de armature, por su cabeza."""
    bpy.context.view_layer.update()
    pb = arm.pose.bones[bone]
    M = pb.matrix.copy()
    h = M.translation.copy()
    R = Matrix.Rotation(math.radians(deg), 4, Vector(axis))
    pb.matrix = Matrix.Translation(h) @ R @ Matrix.Translation(-h) @ M
    bpy.context.view_layer.update()


def reset_pose(arm):
    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()


def bake_static_copies(objs):
    """Copias estaticas (con la pose aplicada) de los objetos visibles."""
    dg = bpy.context.evaluated_depsgraph_get()
    out = []
    for o in objs:
        if o.type != 'MESH':
            continue
        eo = o.evaluated_get(dg)
        me = bpy.data.meshes.new_from_object(eo, depsgraph=dg)
        c = bpy.data.objects.new(o.name + '_posed', me)
        link(c)
        c.matrix_world = eo.matrix_world.copy()
        out.append(c)
    return out


def export_glb(path, objs):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    select_only(objs, objs[0])
    bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', export_apply=True, use_selection=True,
                              export_animations=False, export_yup=True)
    print('EXPORTADO', path)


def report(objs, label=''):
    tot = 0
    for o in objs:
        if o.type == 'MESH':
            n = tri_count(o)
            tot += n
            print('   %-22s %6d tris  mats=%s' % (o.name, n, [m.name for m in o.data.materials]))
    print('TOTAL %s: %d triangulos' % (label, tot))
    return tot


def save_blend(path):
    bpy.ops.wm.save_as_mainfile(filepath=path)


# ---------------------------------------------------------------------------
# Manos estilizadas (SDF)
# ---------------------------------------------------------------------------
def _nrm(v):
    v = np.asarray(v, np.float64)
    return v / np.linalg.norm(v)


def hand_frame(fwd, palm_n, thumb_side):
    f = _nrm(fwd)
    n = np.asarray(palm_n, np.float64); n = _nrm(n - f * np.dot(n, f))
    t = np.cross(n, f)
    if np.dot(t, thumb_side) < 0:
        t = -t
    return f, n, t


def hand_sdf(wrist, fwd, palm_n, thumb_side, L, curl=0.3, thumb_curl=0.2, spread=1.0, fat=1.0,
             wrist_back=0.12, wrist_r=0.15, k=None, fingers=4, finger_len=1.0):
    """Mano de cuento: palma, dedos con 3 falanges que se curvan hacia la palma, y pulgar.
    wrist: punto de la muneca; fwd: hacia los dedos; palm_n: hacia donde mira la palma;
    thumb_side: lado del pulgar; L: largo de la mano (muneca->punta del dedo medio).
    Devuelve (sdf, punto_de_agarre, eje_de_agarre)."""
    W = np.asarray(wrist, np.float64)
    f, n, t = hand_frame(fwd, palm_n, thumb_side)
    R = np.column_stack([t, n, f]).astype(np.float32)
    parts = [Box(W + f * 0.25 * L + n * 0.005 * L, (0.2 * L * fat, 0.085 * L * fat, 0.2 * L), 0.075 * L * fat, R),
             RoundCone(W - f * wrist_back * L, W + f * 0.12 * L, wrist_r * L * fat, 0.15 * L * fat)]
    offs = [0.135, 0.045, -0.045, -0.13][:fingers] if fingers == 4 else list(np.linspace(0.12, -0.12, fingers))
    lens = [0.40, 0.45, 0.42, 0.33][:fingers] if fingers == 4 else [0.4] * fingers
    rads = [0.052, 0.054, 0.051, 0.045][:fingers] if fingers == 4 else [0.05] * fingers
    angs = np.radians([75.0, 95.0, 70.0]) * curl
    fr = [0.45, 0.30, 0.25]
    for i in range(fingers):
        base = W + f * 0.42 * L + t * offs[i] * L * fat
        d = _nrm(f + t * offs[i] * 0.6 * spread)
        pts = [base - d * 0.03 * L]
        p = base.copy(); ang = 0.0
        for j in range(3):
            ang += angs[j]
            dj = d * math.cos(ang) + n * math.sin(ang)
            p = p + dj * lens[i] * finger_len * fr[j] * L * 1.05
            pts.append(p.copy())
        r = rads[i] * L * fat
        parts.append(Tube(pts, [r * 1.05, r, r * 0.92, r * 0.8]))
    # pulgar
    tb = W + f * 0.1 * L + t * 0.15 * L * fat + n * 0.05 * L
    d0 = _nrm(f * 0.55 + t * 0.55 + n * 0.35)
    tc = math.radians(55) * thumb_curl
    d1 = _nrm(d0 * math.cos(tc) + (n * 0.7 - t * 0.5) * math.sin(tc))
    d2 = _nrm(d1 * math.cos(tc) + (n * 0.7 - t * 0.5) * math.sin(tc))
    p1 = tb + d0 * 0.2 * L; p2 = p1 + d1 * 0.15 * L; p3 = p2 + d2 * 0.12 * L
    parts.append(Tube([tb, p1, p2, p3], [0.07 * L * fat, 0.062 * L * fat, 0.055 * L * fat, 0.045 * L * fat]))
    sdf = U(*parts, k=(k if k is not None else 0.035 * L))
    grip = W + f * 0.5 * L + n * 0.12 * L
    return sdf, grip, t


# ---------------------------------------------------------------------------
# Pesos por cadena (capas, barbas, gorros, trenzas)
# ---------------------------------------------------------------------------
def weight_chain(obj, arm, root_bone, chain_bones, root_pad=0.0, mode='project', axis=None):
    """Pesos a lo largo de una cadena de huesos. Cada vertice se proyecta en la polilinea de
    la cadena (o en un eje) y se reparte entre huesos vecinos con funciones 'tienda'.
    root_pad: longitud al principio de la cadena que queda 100% en el hueso raiz."""
    bones = arm.data.bones
    mw = arm.matrix_world
    pts = [np.array(mw @ bones[chain_bones[0]].head_local)] + [np.array(mw @ bones[b].tail_local) for b in chain_bones]
    pts = np.array(pts)
    seg_len = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    cum = np.concatenate([[0], np.cumsum(seg_len)])
    P = _verts_world(obj)
    best = np.full(len(P), 1e9); s = np.zeros(len(P))
    for i in range(len(pts) - 1):
        a, b = pts[i], pts[i + 1]
        ab = b - a
        tt = ((P - a) @ ab) / max(np.dot(ab, ab), 1e-9)
        tc = np.clip(tt, 0, 1)
        if i == 0:
            tc = np.minimum(tt, 1)  # antes de la cadena: s negativo
        dist = np.linalg.norm(P - (a + tc[:, None] * ab), axis=1)
        m = dist < best
        best[m] = dist[m]; s[m] = cum[i] + tc[m] * seg_len[i]
    centers = [-(root_pad + seg_len[0] * 0.5)] + [cum[i] + seg_len[i] * 0.5 for i in range(len(chain_bones))]
    centers[1] = max(centers[1], root_pad * 0.5 + seg_len[0] * 0.5)
    names = [root_bone] + list(chain_bones)
    W = np.zeros((len(P), len(names)), np.float32)
    s = np.clip(s, centers[0], centers[-1])
    for i in range(len(names) - 1):
        c0, c1 = centers[i], centers[i + 1]
        m = (s >= c0) & (s <= c1)
        u = (s[m] - c0) / max(c1 - c0, 1e-9)
        u = u * u * (3 - 2 * u)
        W[m, i] = np.maximum(W[m, i], 1 - u)
        W[m, i + 1] = np.maximum(W[m, i + 1], u)
    _write_weights(obj, names, W)
    _add_arm_mod(obj, arm)
    normalize_weights(obj)


def validate(obj):
    """Valida la malla (corrige datos invalidos) e informa."""
    bad = obj.data.validate(verbose=True, clean_customdata=False)
    if bad:
        print('  [validate] %s tenia datos invalidos (corregidos)' % obj.name)
    return bad


def crop_copies(objs, zmin=-1e9, zmax=1e9, rot180=False):
    """Copias estaticas recortadas por altura (para vistas de detalle en el visor)."""
    import bmesh as _bm
    out = bake_static_copies(objs)
    for o in out:
        bm = _bm.new(); bm.from_mesh(o.data)
        mw = o.matrix_world
        dead = [v for v in bm.verts if not (zmin <= (mw @ v.co).z <= zmax)]
        _bm.ops.delete(bm, geom=dead, context='VERTS')
        bm.to_mesh(o.data); bm.free()
        if rot180:
            o.matrix_world = Matrix.Rotation(math.pi, 4, 'Z') @ o.matrix_world
    return [o for o in out if len(o.data.vertices) > 0]


def review_exports(arm, objs, ident, pose_fn=None, crops=(), outdir='/tmp/dv_chars_review'):
    """Exporta variantes de revision: recortes de detalle y pose de prueba (el visor ya muestra el frente)."""
    os.makedirs(outdir, exist_ok=True)
    for i, (z0, z1) in enumerate(crops):
        st = crop_copies(objs, z0, z1)
        export_glb(os.path.join(outdir, '%s_crop%d.glb' % (ident, i)), st)
        for o in st:
            bpy.data.objects.remove(o)
    if pose_fn:
        pose_fn(arm)
        st = bake_static_copies(objs)
        export_glb(os.path.join(outdir, ident + '_pose.glb'), st)
        for o in st:
            bpy.data.objects.remove(o)
        reset_pose(arm)


def blend_weights(obj, fn, bones, blend):
    """Mezcla los pesos actuales con unos pesos por funcion: W = (1-b)*W + b*fn(P).
    fn(P)->(n, len(bones)); blend(P)->(n,) en [0,1]. Util para faldas y tunicas largas."""
    P = _verts_world(obj)
    names = [vg.name for vg in obj.vertex_groups]
    for b in bones:
        if b not in names:
            names.append(b)
    W = _weights_matrix(obj, names)
    F = np.zeros_like(W)
    Fb = np.maximum(fn(P), 0)
    for j, b in enumerate(bones):
        F[:, names.index(b)] = Fb[:, j]
    s = F.sum(axis=1, keepdims=True); s[s == 0] = 1
    F /= s
    b = np.clip(blend(P), 0, 1)[:, None]
    _write_weights(obj, names, W * (1 - b) + F * b)
    normalize_weights(obj)


def skirt_fn(z_top, z_bottom, x_blend=0.05, low_from=0.45, legs_max=0.9):
    """Pesos de falda: caderas arriba, piernas abajo, mezcla suave izquierda/derecha."""
    def fn(P):
        z = P[:, 2]; x = P[:, 0]
        legs = np.clip((z_top - z) / (z_top - z_bottom), 0, 1) * legs_max
        sL = 1.0 / (1.0 + np.exp(-x / x_blend))
        low = np.clip((low_from - z) / max(low_from - z_bottom, 1e-3), 0, 1) * 0.35
        return np.stack([1 - legs, legs * sL * (1 - low), legs * (1 - sL) * (1 - low), legs * sL * low,
                         legs * (1 - sL) * low], axis=1)
    return fn, ['hips', 'upper_leg.L', 'upper_leg.R', 'lower_leg.L', 'lower_leg.R']


def review_fp(objs, ident, outdir='/tmp/dv_chars_review', lift=1.6):
    """Copia de la primera persona elevada (la vista frontal del visor = lo que ve el jugador, desde atras)."""
    os.makedirs(outdir, exist_ok=True)
    st = bake_static_copies(objs)
    for o in st:
        o.matrix_world = Matrix.Translation((0, 0, lift)) @ o.matrix_world
    # marcador de la camara (pequena esfera en el origen)
    cam = prim_sphere('cam_marker', (0, 0, lift), 0.03, mat('glow_red', '#ff2020', emit='#ff2020', strength=3))
    export_glb(os.path.join(outdir, ident + '_fpview.glb'), st + [cam])
    for o in st + [cam]:
        bpy.data.objects.remove(o)


def high_object(group, name=None):
    """Une las copias de alta resolucion de un grupo en un solo objeto (para hornear normales)."""
    objs = HIGH.pop(group, [])
    if not objs:
        return None
    o = join(objs, name or ('_high_' + group))
    return o


def bake_group(objs, ident, group, size=1024, **kw):
    """Hornea texturas para objs usando las copias de alta del grupo y luego las borra."""
    import lib_tex
    hi = high_object(group)
    imgs = lib_tex.bake(objs, ident, size=size, high=hi, **kw)
    if hi is not None:
        bpy.data.objects.remove(hi)
    return imgs


def place(obj, origin, axis_z, up_hint=(0, -1, 0)):
    """Coloca un objeto (arma) con su eje local +Z en axis_z y su origen en 'origin'.
    up_hint indica hacia donde mira su -Y local (el 'frente' del arma)."""
    z = Vector(axis_z).normalized()
    f = Vector(up_hint)
    y = -(f - z * f.dot(z)).normalized()      # el -Y local (frente del arma) mira hacia up_hint
    x = y.cross(z)
    Mx = Matrix((x, y, z)).transposed().to_4x4()
    Mx.translation = Vector(origin)
    obj.matrix_world = Mx


def grip_hand(wrist, arm_dir, axis, L, bend=0.75, palm_flip=False, **kw):
    """Puno cerrado alrededor de un mango con eje 'axis' (el pulgar apunta hacia axis).
    bend: cuanto se dobla la muneca para que los dedos queden perpendiculares al mango."""
    axis = np.asarray(axis, np.float64); axis = axis / np.linalg.norm(axis)
    a = np.asarray(arm_dir, np.float64); a = a / np.linalg.norm(a)
    f = a - axis * np.dot(a, axis); f = f / np.linalg.norm(f)
    f = f * bend + a * (1 - bend); f = f / np.linalg.norm(f)
    n = np.cross(axis, f)
    if palm_flip:
        n = -n
    kw.setdefault('curl', 1.0); kw.setdefault('thumb_curl', 0.9)
    return hand_sdf(wrist, f, n, axis, L, **kw)


def run(ident, materials, build_character, weapons, build_fp, pose_fn=None, crops=()):
    """Flujo estandar de un personaje: personaje (+revision), armas sueltas y primera persona.
    build_character(M) -> (arm, body, [extras]); weapons: lista de (fichero, builder(M)->obj);
    build_fp(M) -> [arm_L, arm_R, weapon]."""
    args = script_args()
    reset(); M = materials()
    arm, body, extras = build_character(M)
    vis = [body] + list(extras)
    report(vis, ident)
    export_glb(os.path.join(OUT_CHARS, ident + '.glb'), [arm] + vis)
    if 'review' in args:
        review_exports(arm, vis, ident, pose_fn, crops)
    for fname, builder in weapons:
        reset(); M = materials()
        w = builder(M)
        ws = w if isinstance(w, (list, tuple)) else [w]
        report(ws, fname)
        export_glb(os.path.join(OUT_WEAPONS, fname), ws)
        if 'review' in args:
            st = bake_static_copies(ws)
            for o in st:
                o.matrix_world = Matrix.Translation((0, 0, 1.0)) @ o.matrix_world
            export_glb(os.path.join('/tmp/dv_chars_review', fname.replace('.glb', '_lift.glb')), st)
            for o in st:
                bpy.data.objects.remove(o)
    reset(); M = materials()
    fp = build_fp(M)
    report(fp, 'fp_' + ident)
    if 'review' in args:
        review_fp(fp, ident)
    export_glb(os.path.join(OUT_CHARS, 'fp_' + ident + '.glb'), fp)
