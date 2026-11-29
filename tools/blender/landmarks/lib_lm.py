"""lib_lm.py - Libreria comun para los hitos del paisaje de DUERMEVELA.

Uso desde un script de hito (blender -b --python tools/blender/landmarks/<id>.py):

    import os, sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from lib_lm import *

Convenciones (docs/TECH.md): metros, origen en el suelo (centro de la base),
frente del modelo hacia -Y en Blender, materiales Principled con nombres de rol,
colisiones como objetos proxy con sufijo -colonly.

Piezas principales:
  - col()/mat()/defmat(): colores sRGB -> lineal y materiales por rol.
  - MB: "mesh builder" que acumula vertices/caras con material y suavizado por
    cara y una pila de transformaciones. Primitivas: loft, lathe, tube, frustum,
    box, sphere, prism, disc, torus...
  - Post-proceso de objetos: remesh (voxel), smooth, decimate, displace,
    assign (materiales por zonas), set_origin, collider, parent.
  - export(): exporta el .glb e imprime un informe (triangulos, pivotes, medidas).
"""
import bpy
import bmesh
import math
import os
import random
from mathutils import Vector, Matrix, Euler, Quaternion, noise

V = Vector
TAU = math.tau
PI = math.pi

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
OUT_DIR = os.path.join(ROOT, 'assets', 'models', 'landmarks')
PREV_DIR = os.path.join(ROOT, 'tools', 'blender', 'previews')


# ---------------------------------------------------------------- utilidades
def clamp(x, a=0.0, b=1.0):
    return a if x < a else (b if x > b else x)


def lerp(a, b, t):
    return a + (b - a) * t


def smoothstep(a, b, x):
    t = clamp((x - a) / (b - a)) if b != a else (1.0 if x >= b else 0.0)
    return t * t * (3 - 2 * t)


def srgb_to_lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def col(h, a=1.0):
    """'#rrggbb' (sRGB) -> RGBA lineal para los nodos de Blender."""
    h = h.lstrip('#')
    r, g, b = (int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    return (srgb_to_lin(r), srgb_to_lin(g), srgb_to_lin(b), a)


def fbm(p, scale=1.0, octaves=4, offset=(0.0, 0.0, 0.0)):
    """Ruido fractal ~[-1, 1]."""
    q = V(p) * scale + V(offset)
    return noise.fractal(q, 0.8, 2.0, octaves, noise_basis='PERLIN_ORIGINAL') * 0.7


def vnoise(p, scale=1.0, offset=(0.0, 0.0, 0.0)):
    q = V(p) * scale + V(offset)
    return noise.noise(q, noise_basis='PERLIN_ORIGINAL')


def crack(p, scale=1.0, width=0.08, offset=(0.0, 0.0, 0.0)):
    """1 en las grietas (bordes de celdas de Voronoi), 0 lejos de ellas."""
    q = V(p) * scale + V(offset)
    d = noise.voronoi(q, distance_metric='DISTANCE')[0]
    return clamp(1.0 - (d[1] - d[0]) / width)


def reset(seed=1):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    random.seed(seed)


# ---------------------------------------------------------------- materiales
# Colores por defecto por rol (se pueden redefinir con defmat antes de usarlos)
PAL = {
    'stone': dict(color='#5A5F8A', rough=0.88),
    'plant': dict(color='#2F6B5A', rough=0.95),
    'bark': dict(color='#3b2c2a', rough=0.95),
    'wood': dict(color='#5b3e2c', rough=0.85),
    'metal': dict(color='#b08d57', rough=0.35, metal=0.9),
    'metal_dark': dict(color='#2e2c40', rough=0.45, metal=0.8),
    'leather': dict(color='#5a3a2a', rough=0.7),
    'cloth_main': dict(color='#4a3b78', rough=0.9),
    'cloth_alt': dict(color='#7a2e4a', rough=0.9),
    'cloth_trim': dict(color='#c9a24a', rough=0.6),
    'bone': dict(color='#e6dcc2', rough=0.6),
    'skin': dict(color='#e8b08a', rough=0.6),
    'hair': dict(color='#2a2030', rough=0.8),
    'eye': dict(color='#f2eef0', rough=0.25),
    'mushroom_cap': dict(color='#c2188f', rough=0.55),
    'mushroom_stem': dict(color='#e9dcc4', rough=0.8),
    'crystal': dict(color='#9fc4ff', rough=0.1, alpha=0.55),
    'glitter': dict(color='#3b2a78', rough=0.4),
    'glow_red': dict(color='#ff3a24', emit='#ff3a24', strength=4.5),
    'glow_warm': dict(color='#FFC25A', emit='#FFC25A', strength=3.5),
    'glow_blue': dict(color='#8fb8ff', emit='#6fa0ff', strength=3.5),
    'glow_green': dict(color='#7CFF3F', emit='#7CFF3F', strength=3.5),
    'glow_pink': dict(color='#FF4FC8', emit='#FF4FC8', strength=3.5),
    'glow_cyan': dict(color='#4FD8FF', emit='#4FD8FF', strength=3.5),
    'glow_orange': dict(color='#FF7A3D', emit='#FF7A3D', strength=3.5),
    'glow_violet': dict(color='#9B6BFF', emit='#9B6BFF', strength=3.5),
}


def defmat(name, color='#808080', rough=0.8, metal=0.0, emit=None, strength=3.0, alpha=1.0):
    """Crea (o redefine) un material Principled con Base Color en el nodo."""
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    nt = m.node_tree
    p = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if p is None:
        p = nt.nodes.new('ShaderNodeBsdfPrincipled')
        out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
        nt.links.new(p.outputs[0], out.inputs[0])
    p.inputs['Base Color'].default_value = col(color)
    p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = metal
    if emit:
        p.inputs['Emission Color'].default_value = col(emit)
        p.inputs['Emission Strength'].default_value = strength
    else:
        p.inputs['Emission Strength'].default_value = 0.0
    if alpha < 1.0:
        p.inputs['Alpha'].default_value = alpha
        for attr, val in (('surface_render_method', 'BLENDED'), ('blend_method', 'BLEND')):
            try:
                setattr(m, attr, val)
            except Exception:
                pass
    m.diffuse_color = col(color)
    return m


def mat(name):
    """Devuelve el material; si no existe lo crea con el color por defecto del rol."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    base = name.split('.')[0]
    kw = PAL.get(base)
    if kw is None:
        # glow_xxx desconocido -> emisivo blanco; resto gris
        kw = dict(color='#ffffff', emit='#ffffff', strength=3) if base.startswith('glow_') else {}
    return defmat(name, **kw)


# ---------------------------------------------------------------- mesh builder
def _frame_from_axis(axis, up_hint=None):
    """Devuelve (N, B) perpendiculares a axis con N x B = axis."""
    t = V(axis).normalized()
    up = V(up_hint) if up_hint is not None else V((0, 0, 1))
    if abs(t.dot(up.normalized())) > 0.97:
        up = V((1, 0, 0)) if abs(t.x) < 0.9 else V((0, 1, 0))
    n = (up - t * up.dot(t)).normalized()
    b = t.cross(n)
    return n, b


class MB:
    """Acumula geometria (verts, caras, material y suavizado por cara)."""

    def __init__(self):
        self.verts = []
        self.faces = []
        self.fmat = []
        self.fsmooth = []
        self.mats = []
        self.stack = [Matrix.Identity(4)]

    # transformaciones
    @property
    def M(self):
        return self.stack[-1]

    def push(self, M):
        self.stack.append(self.stack[-1] @ M)
        return self

    def pop(self):
        self.stack.pop()

    def at(self, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1)):
        """Matriz local (rot en grados XYZ)."""
        R = Euler([math.radians(a) for a in rot], 'XYZ').to_matrix().to_4x4()
        S = Matrix.Diagonal(V(scale if hasattr(scale, '__len__') else (scale,) * 3).to_4d())
        return Matrix.Translation(V(loc)) @ R @ S

    # elementos
    def v(self, co):
        self.verts.append(self.M @ V(co))
        return len(self.verts) - 1

    def mi(self, m):
        if m not in self.mats:
            self.mats.append(m)
        return self.mats.index(m)

    def f(self, idx, m, smooth=True):
        self.faces.append(tuple(idx))
        self.fmat.append(self.mi(m))
        self.fsmooth.append(bool(smooth))

    def tris(self):
        return sum(len(f) - 2 for f in self.faces)

    def extend(self, other):
        off = len(self.verts)
        self.verts.extend(other.verts)
        for f, mi_, s in zip(other.faces, other.fmat, other.fsmooth):
            self.f([i + off for i in f], other.mats[mi_], s)
        return self

    # ---------------------------------------------------------- primitivas
    def loft(self, rings, m, smooth=True, closed=True, cap0=False, cap1=False, mfunc=None):
        """rings: lista de anillos (listas de puntos; 1 punto = polo).
        Los anillos deben ir en sentido antihorario mirando desde la direccion de
        avance para que las normales salgan hacia fuera.
        mfunc(i_ring, j_seg) -> nombre de material (opcional)."""
        idx = [[self.v(p) for p in r] for r in rings]
        n = max(len(r) for r in rings)
        for i in range(len(idx) - 1):
            a, b = idx[i], idx[i + 1]
            segs = n if closed else n - 1
            for j in range(segs):
                j1 = (j + 1) % n
                mm = mfunc(i, j) if mfunc else m
                if len(a) == 1:
                    self.f((a[0], b[j1], b[j]), mm, smooth)
                elif len(b) == 1:
                    self.f((a[j], a[j1], b[0]), mm, smooth)
                else:
                    self.f((a[j], a[j1], b[j1], b[j]), mm, smooth)
        if cap0 and len(idx[0]) > 2:
            self.f(list(reversed(idx[0])), m, False)
        if cap1 and len(idx[-1]) > 2:
            self.f(idx[-1], m, False)
        return idx

    def lathe(self, prof, n, m, smooth=True, cap0=False, cap1=False, center=(0, 0, 0),
              rfunc=None, phase=0.0, sx=1.0, sy=1.0, mfunc=None):
        """Revoluciona un perfil [(r, z), ...] (de abajo arriba) alrededor de Z.
        rfunc(theta, z, i) -> multiplicador del radio (bordes ondulados...)."""
        c = V(center)
        rings = []
        for i, (r, z) in enumerate(prof):
            if r <= 1e-6:
                rings.append([c + V((0, 0, z))])
                continue
            ring = []
            for j in range(n):
                th = phase + TAU * j / n
                rr = r * (rfunc(th, z, i) if rfunc else 1.0)
                ring.append(c + V((math.cos(th) * rr * sx, math.sin(th) * rr * sy, z)))
            rings.append(ring)
        return self.loft(rings, m, smooth, True, cap0, cap1, mfunc)

    def tube(self, pts, radii, n, m, smooth=True, cap0=True, cap1=True, up=None,
             mfunc=None, twist=0.0, rfunc=None):
        """Barrido de una seccion circular/eliptica por una polilinea.
        radii: escalar, lista de escalares o lista de (rx, ry).
        rfunc(i, theta) -> multiplicador de radio opcional."""
        pts = [V(p) for p in pts]
        k = len(pts)
        if not hasattr(radii, '__len__'):
            radii = [radii] * k
        tans = []
        for i in range(k):
            if i == 0:
                t = pts[1] - pts[0]
            elif i == k - 1:
                t = pts[-1] - pts[-2]
            else:
                t = (pts[i + 1] - pts[i]).normalized() + (pts[i] - pts[i - 1]).normalized()
            tans.append(t.normalized())
        N, B = _frame_from_axis(tans[0], up)
        rings = []
        for i in range(k):
            if i > 0:
                # transporte paralelo
                q = tans[i - 1].rotation_difference(tans[i])
                N = (q @ N)
                N = (N - tans[i] * N.dot(tans[i])).normalized()
                B = tans[i].cross(N)
            r = radii[i]
            rx, ry = (r, r) if not hasattr(r, '__len__') else r
            if rx <= 1e-6 and ry <= 1e-6:
                rings.append([pts[i]])
                continue
            ring = []
            for j in range(n):
                th = TAU * j / n + twist * i
                mul = rfunc(i, th) if rfunc else 1.0
                ring.append(pts[i] + N * (math.cos(th) * rx * mul) + B * (math.sin(th) * ry * mul))
            rings.append(ring)
        return self.loft(rings, m, smooth, True, cap0, cap1, mfunc)

    def frustum(self, p0, p1, r0, r1, n, m, smooth=True, cap0=True, cap1=True, up=None, phase=0.0):
        p0, p1 = V(p0), V(p1)
        N, B = _frame_from_axis(p1 - p0, up)
        rings = []
        for p, r in ((p0, r0), (p1, r1)):
            if r <= 1e-6:
                rings.append([p])
            else:
                rings.append([p + N * (math.cos(phase + TAU * j / n) * r) + B * (math.sin(phase + TAU * j / n) * r)
                              for j in range(n)])
        return self.loft(rings, m, smooth, True, cap0, cap1)

    def box(self, c, s, m, rot=(0, 0, 0), smooth=False, taper=1.0):
        """Caja centrada en c con tamano s; taper escala la cara superior."""
        self.push(self.at(c, rot))
        hx, hy, hz = s[0] / 2, s[1] / 2, s[2] / 2
        tx, ty = hx * taper, hy * taper
        vs = [self.v(p) for p in ((-hx, -hy, -hz), (hx, -hy, -hz), (hx, hy, -hz), (-hx, hy, -hz),
                                  (-tx, -ty, hz), (tx, -ty, hz), (tx, ty, hz), (-tx, ty, hz))]
        self.pop()
        for fc in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
            self.f([vs[i] for i in fc], m, smooth)

    def bevel_box(self, c, s, m, bev=0.1, rot=(0, 0, 0), smooth=False):
        """Caja con chaflan (perfil de 'bloque tallado')."""
        hx, hy, hz = s[0] / 2, s[1] / 2, s[2] / 2
        b = min(bev, hx * 0.45, hy * 0.45, hz * 0.45)
        self.push(self.at(c, rot))
        prof = [(-hz, b), (-hz + b, 0), (hz - b, 0), (hz, b)]  # (z, inset)
        rings = []
        for z, ins in prof:
            ax, ay = hx - ins, hy - ins
            rings.append([V((-ax, -ay, z)), V((ax, -ay, z)), V((ax, ay, z)), V((-ax, ay, z))])
        # anillos de 8 puntos para chaflanes verticales
        rings8 = []
        for z, ins in prof:
            ax, ay = hx - ins, hy - ins
            bx, by = ax - b, ay - b
            rings8.append([V((-bx, -ay, z)), V((bx, -ay, z)), V((ax, -by, z)), V((ax, by, z)),
                           V((bx, ay, z)), V((-bx, ay, z)), V((-ax, by, z)), V((-ax, -by, z))])
        self.loft(rings8, m, smooth, True, True, True)
        self.pop()

    def sphere(self, c, r, m, n=16, rings=8, smooth=True, rot=(0, 0, 0), mfunc=None):
        r3 = (r, r, r) if not hasattr(r, '__len__') else r
        self.push(self.at(c, rot, r3))
        prof = [(math.sin(PI * i / rings), -math.cos(PI * i / rings)) for i in range(rings + 1)]
        prof[0] = (0.0, -1.0)
        prof[-1] = (0.0, 1.0)
        out = self.lathe(prof, n, m, smooth, mfunc=mfunc)
        self.pop()
        return out

    def prism(self, poly, z0, z1, m, smooth=False, cap0=True, cap1=True, scale1=1.0):
        """Extruye un poligono 2D (x, y) antihorario entre z0 y z1."""
        r0 = [V((x, y, z0)) for x, y in poly]
        r1 = [V((x * scale1, y * scale1, z1)) for x, y in poly]
        return self.loft([r0, r1], m, smooth, True, cap0, cap1)

    def slab(self, poly_xz, y0, y1, m, smooth=False):
        """Extruye un poligono 2D en el plano XZ (alzado) entre y0 e y1 (grosor en Y).
        El poligono (x, z) debe ir en sentido antihorario visto desde -Y."""
        r0 = [V((x, y0, z)) for x, z in poly_xz]
        r1 = [V((x, y1, z)) for x, z in poly_xz]
        # antihorario visto desde -Y => el avance del loft debe ser hacia -Y
        return self.loft([r1, r0], m, smooth, True, True, True)

    def disc(self, c, r, n, m, z_up=True):
        cc = V(c)
        ring = [self.v(cc + V((math.cos(TAU * j / n) * r, math.sin(TAU * j / n) * r, 0))) for j in range(n)]
        self.f(ring if z_up else list(reversed(ring)), m, False)

    def torus(self, c, R, r, m, n=24, nr=8, smooth=True, rot=(0, 0, 0), arc=TAU, sy=1.0):
        self.push(self.at(c, rot))
        closed = arc >= TAU - 1e-6
        steps = n if closed else n + 1
        pts = [V((math.cos(arc * i / n) * R, math.sin(arc * i / n) * R * sy, 0)) for i in range(steps)]
        if closed:
            # tubo cerrado: duplicamos el primer anillo y soldamos al construir
            pts.append(pts[0])
        self.tube(pts, r, nr, m, smooth, cap0=not closed, cap1=not closed, up=(0, 0, 1))
        self.pop()

    def quad(self, p0, p1, p2, p3, m, smooth=False):
        self.f([self.v(p0), self.v(p1), self.v(p2), self.v(p3)], m, smooth)

    # ---------------------------------------------------------- salida
    def build(self, name, sharp=None, weld=None, parent=None):
        me = bpy.data.meshes.new(name)
        me.from_pydata([tuple(v) for v in self.verts], [], self.faces)
        for mn in self.mats:
            me.materials.append(mat(mn))
        if self.faces:
            me.polygons.foreach_set('material_index', self.fmat)
            me.polygons.foreach_set('use_smooth', self.fsmooth)
        me.validate(clean_customdata=False)
        me.update()
        obj = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(obj)
        if weld:
            bm = bmesh.new()
            bm.from_mesh(me)
            bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=weld)
            bm.to_mesh(me)
            bm.free()
        if sharp is not None:
            me.set_sharp_from_angle(angle=math.radians(sharp))
        if parent is not None:
            set_parent(obj, parent)
        return obj


# ---------------------------------------------------------------- formas 2D
def arch_poly(w, h_spring, pointed=True, n=8, base=0.0):
    """Contorno de un arco (x, z) antihorario visto desde -Y: base -> lado derecho
    -> clave -> lado izquierdo. pointed=True: arco gotico (apuntado)."""
    hw = w / 2
    pts = [(-hw, base), (hw, base), (hw, h_spring)]
    if pointed:
        # dos arcos de radio w centrados en los arranques opuestos
        ang_top = math.acos(0.5)  # 60 grados
        for i in range(1, n + 1):
            a = ang_top * i / n
            pts.append((-hw + w * math.cos(a), h_spring + w * math.sin(a)))
        for i in range(n - 1, 0, -1):
            a = ang_top * i / n
            pts.append((hw - w * math.cos(a), h_spring + w * math.sin(a)))
    else:
        for i in range(1, 2 * n):
            a = PI * i / (2 * n)
            pts.append((hw * math.cos(a), h_spring + hw * math.sin(a)))
    pts.append((-hw, h_spring))
    return pts


def arch_height(w, h_spring, pointed=True):
    return h_spring + (w * math.sin(math.acos(0.5)) if pointed else w / 2)


def wall_with_arch(W, H, w, h_spring, pointed=True, n=8):
    """Contorno concavo (x, z) de un muro W x H con un vano en arco que llega al suelo."""
    hw, aw = W / 2, w / 2
    arch = arch_poly(w, h_spring, pointed, n)[2:]  # desde arranque derecho por arriba
    # recorrido antihorario (visto desde -Y): abajo-izq -> abajo arco izq ... no:
    # outer: (-hw,0) -> (-aw,0) -> arco (izq->der por arriba) -> (aw,0) -> (hw,0) -> (hw,H) -> (-hw,H)
    inner = [(-aw, 0.0)] + list(reversed(arch)) + [(aw, 0.0)]
    # reversed(arch) va de arranque izq a arranque der por arriba -> sentido horario del
    # vano, correcto para el contorno exterior antihorario
    return [(-hw, 0.0)] + inner + [(hw, 0.0), (hw, H), (-hw, H)]


# ---------------------------------------------------------------- objetos
def apply_modifiers(obj):
    dg = bpy.context.evaluated_depsgraph_get()
    oe = obj.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(oe, preserve_all_data_layers=True, depsgraph=dg)
    old = obj.data
    obj.modifiers.clear()
    obj.data = me
    if old.users == 0:
        bpy.data.meshes.remove(old)
    return obj


def remesh(obj, voxel, adaptivity=0.0):
    md = obj.modifiers.new('remesh', 'REMESH')
    md.mode = 'VOXEL'
    md.voxel_size = voxel
    md.adaptivity = adaptivity
    md.use_smooth_shade = True
    return apply_modifiers(obj)


def smooth(obj, factor=0.5, iterations=5):
    md = obj.modifiers.new('smooth', 'SMOOTH')
    md.factor = factor
    md.iterations = iterations
    return apply_modifiers(obj)


def decimate(obj, target_tris, keep=None, factor=4.0):
    """Reduce a ~target_tris. keep(co, normal) -> peso 0..1 de zonas a preservar."""
    t = tri_count(obj)
    if t <= target_tris:
        return obj
    md = obj.modifiers.new('dec', 'DECIMATE')
    md.decimate_type = 'COLLAPSE'
    md.ratio = target_tris / t
    if keep is not None:
        vg = obj.vertex_groups.new(name='keep')
        for v in obj.data.vertices:
            vg.add([v.index], clamp(keep(v.co, v.normal)), 'REPLACE')
        md.vertex_group = 'keep'
        md.invert_vertex_group = True
        md.vertex_group_factor = factor
    apply_modifiers(obj)
    for vg in list(obj.vertex_groups):
        obj.vertex_groups.remove(vg)
    return obj


def triangulate(obj):
    md = obj.modifiers.new('tri', 'TRIANGULATE')
    return apply_modifiers(obj)


def displace(obj, fn):
    """fn(co, normal) -> desplazamiento a lo largo de la normal (en coords locales)."""
    me = obj.data
    me.update()
    news = []
    for v in me.vertices:
        d = fn(v.co.copy(), v.normal.copy())
        news.append(v.co + v.normal * d)
    for v, c in zip(me.vertices, news):
        v.co = c
    me.update()
    return obj


def deform(obj, fn):
    """fn(co) -> nueva posicion (coords locales)."""
    me = obj.data
    for v in me.vertices:
        v.co = V(fn(v.co.copy()))
    me.update()
    return obj


def assign(obj, fn):
    """fn(centro, normal, indice_material_actual) -> nombre de material."""
    me = obj.data
    names = [m.name for m in me.materials]
    idx = []
    for p in me.polygons:
        cur = names[p.material_index] if names else None
        mn = fn(p.center.copy(), p.normal.copy(), cur)
        if mn not in names:
            me.materials.append(mat(mn))
            names.append(mn)
        idx.append(names.index(mn))
    me.polygons.foreach_set('material_index', idx)
    me.update()
    return obj


def set_smooth(obj, sharp=None):
    me = obj.data
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    if sharp is not None:
        me.set_sharp_from_angle(angle=math.radians(sharp))
    me.update()
    return obj


def set_flat(obj):
    me = obj.data
    me.polygons.foreach_set('use_smooth', [False] * len(me.polygons))
    me.update()


def set_origin(obj, p):
    """Mueve el origen (pivote) del objeto al punto p (coords de mundo) sin mover la malla."""
    bpy.context.view_layer.update()
    p = V(p)
    mw = obj.matrix_world.copy()
    local = mw.inverted() @ p
    obj.data.transform(Matrix.Translation(-local))
    obj.matrix_world = mw @ Matrix.Translation(local)
    return obj


def set_parent(child, parent):
    bpy.context.view_layer.update()
    mw = child.matrix_world.copy()
    child.parent = parent
    child.matrix_world = mw
    return child


def join(objs, name=None):
    objs = [o for o in objs if o is not None]
    if len(objs) == 1:
        if name:
            objs[0].name = name
        return objs[0]
    ctx = dict(active_object=objs[0], selected_objects=objs, selected_editable_objects=objs,
               object=objs[0])
    with bpy.context.temp_override(**ctx):
        bpy.ops.object.join()
    if name:
        objs[0].name = name
        objs[0].data.name = name
    return objs[0]


def collider(name, src, parent=None):
    """Crea un proxy de colision '<name>-colonly' a partir de un MB o de un objeto."""
    nm = name if name.endswith('-colonly') else name + '-colonly'
    if isinstance(src, MB):
        obj = src.build(nm)
    else:
        obj = src
        obj.name = nm
    obj.data.materials.clear()
    obj.data.name = nm
    if parent is not None:
        set_parent(obj, parent)
    return obj


def tri_count(obj):
    return sum(len(p.vertices) - 2 for p in obj.data.polygons)


def mesh_objects(include_col=False):
    return [o for o in bpy.context.scene.objects
            if o.type == 'MESH' and (include_col or not o.name.endswith('colonly'))]


def world_bbox(obj):
    pts = [obj.matrix_world @ v.co for v in obj.data.vertices]
    if not pts:
        return V((0, 0, 0)), V((0, 0, 0))
    mn = V((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = V((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return mn, mx


def gd(v):
    """Blender (Z arriba, frente -Y) -> Godot (Y arriba, frente +Z)."""
    return (round(v[0], 3), round(v[2], 3), round(-v[1], 3))


def export(name, notes=None, budget=40000, test_pose=None):
    """Exporta assets/models/landmarks/<name>.glb e imprime un informe.
    test_pose: {objeto: {'rot': (x, y, z) grados, 'loc': (dx, dy, dz)}}; si la variable de
    entorno LM_TEST tiene una ruta, ademas exporta ahi una copia con esa pose (para revisar
    parpadeos, rastrillos, etc.)."""
    os.makedirs(OUT_DIR, exist_ok=True)
    path = os.path.join(OUT_DIR, name + '.glb')
    for o in bpy.context.scene.objects:
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', export_apply=True,
                              export_yup=True, use_selection=False)
    total = 0
    lines = ['=== %s.glb ===' % name]
    allmn, allmx = None, None
    for o in sorted(bpy.context.scene.objects, key=lambda o: o.name):
        if o.type != 'MESH':
            continue
        t = tri_count(o)
        mn, mx = world_bbox(o)
        if not o.name.endswith('colonly'):
            total += t
            allmn = mn if allmn is None else V((min(allmn.x, mn.x), min(allmn.y, mn.y), min(allmn.z, mn.z)))
            allmx = mx if allmx is None else V((max(allmx.x, mx.x), max(allmx.y, mx.y), max(allmx.z, mx.z)))
        loc = o.matrix_world.translation
        lines.append('  %-28s tris=%6d  pivote(blender)=(%.2f, %.2f, %.2f) godot=%s  dims=(%.2f x %.2f x %.2f)%s' % (
            o.name, t, loc.x, loc.y, loc.z, gd(loc), mx.x - mn.x, mx.y - mn.y, mx.z - mn.z,
            ('  parent=' + o.parent.name) if o.parent else ''))
    if allmn is not None:
        lines.append('  TOTAL visibles: %d tris (presupuesto %d)  bbox min=(%.1f, %.1f, %.1f) max=(%.1f, %.1f, %.1f)' % (
            total, budget, allmn.x, allmn.y, allmn.z, allmx.x, allmx.y, allmx.z))
    if notes:
        lines += ['  ' + s for s in notes]
    txt = '\n'.join(lines)
    print(txt)
    with open(os.path.join(HERE, 'report_%s.txt' % name), 'w') as fh:
        fh.write(txt + '\n')
    tp = os.environ.get('LM_TEST')
    if tp and test_pose:
        for on, tr in test_pose.items():
            o = bpy.data.objects[on]
            if 'rot' in tr:
                o.rotation_euler = Euler([o.rotation_euler[i] + math.radians(tr['rot'][i]) for i in range(3)], 'XYZ')
            if 'loc' in tr:
                o.location = o.location + V(tr['loc'])
        bpy.ops.export_scene.gltf(filepath=tp, export_format='GLB', export_apply=True, export_yup=True)
        print('pose de prueba ->', tp)
    return path


# ---------------------------------------------------------------- extras
def raycast(obj, origin, direction, dist=1e4):
    """Rayo contra un objeto (coords de mundo). Devuelve (punto, normal) o (None, None)."""
    mi = obj.matrix_world.inverted()
    o = mi @ V(origin)
    d = (mi.to_3x3() @ V(direction)).normalized()
    ok, loc, nor, _ = obj.ray_cast(o, d, distance=dist)
    if not ok:
        return None, None
    mw = obj.matrix_world
    return mw @ loc, (mw.to_3x3() @ nor).normalized()


def frame(origin, x_axis, z_axis):
    """Matriz con origen y ejes X/Z dados (Y = Z x X); Z manda."""
    z = V(z_axis).normalized()
    x = V(x_axis)
    x = (x - z * x.dot(z)).normalized()
    y = z.cross(x)
    M = Matrix((x, y, z)).transposed().to_4x4()
    M.translation = V(origin)
    return M


def shell_patch(mb, c, r_in, r_out, phi0, phi1, psi0, psi1, nphi, npsi, m, smooth=True):
    """Casquete esferico grueso con bisagra en el eje X que pasa por c.
    Coordenadas: phi = angulo desde +X (0..pi, de comisura a comisura);
    psi = giro alrededor de X medido desde -Y (frente) hacia +Z (arriba).
    r_out puede ser funcion r_out(phi, psi). Ideal para parpados: girar el objeto
    +theta en X desplaza el casquete de psi a psi - theta (hacia abajo/delante)."""
    c = V(c)

    def pt(r, phi, psi):
        return c + V((r * math.cos(phi), -r * math.sin(phi) * math.cos(psi), r * math.sin(phi) * math.sin(psi)))

    rings = []
    for i in range(npsi + 1):
        psi = psi0 + (psi1 - psi0) * i / npsi
        ring = []
        for j in range(nphi + 1):
            phi = phi0 + (phi1 - phi0) * j / nphi
            ro = r_out(phi, psi) if callable(r_out) else r_out
            ring.append(pt(ro, phi, psi))
        for j in range(nphi, -1, -1):
            phi = phi0 + (phi1 - phi0) * j / nphi
            ring.append(pt(r_in, phi, psi))
        rings.append(ring)
    # orientacion: si psi crece, invertimos anillos para normales hacia fuera
    if psi1 > psi0:
        rings = [list(reversed(r)) for r in rings]
    return mb.loft(rings, m, smooth, True, True, True)


def scatter_on(obj, n, filt, seed=0):
    """Puntos (co, normal) al azar sobre los vertices de obj que cumplan filt(co, nor)."""
    rnd = random.Random(seed)
    cand = [(obj.matrix_world @ v.co, v.normal.copy()) for v in obj.data.vertices if filt(v.co, v.normal)]
    rnd.shuffle(cand)
    return cand[:n]


# ---------------------------------------------------------------- arquitectura
def spire_prof(r, h, flare=1.25, z0=0.0, concave=0.55):
    """Perfil de aguja/cono de bruja (r, z) con alero acampanado y lados concavos."""
    return [(0.0, z0 - 0.01), (r * flare, z0), (r * flare * 0.98, z0 + h * 0.04),
            (r * 0.78, z0 + h * 0.16), (r * concave * 0.75, z0 + h * 0.42),
            (r * 0.18, z0 + h * 0.78), (0.0, z0 + h)]


def window(mb, pos, outward, w, h, m, depth=0.45, pointed=True, up=(0, 0, 1)):
    """Ventana (placa con remate apuntado) centrada en pos (base), mirando a 'outward'."""
    o = V(outward)
    o.z = 0.0 if abs(V(up).z) > 0.5 else o.z
    o.normalize()
    x = V(up).cross(o)
    M = frame(pos, x, o)
    hw = w / 2
    if pointed:
        poly = [(-hw, 0), (hw, 0), (hw, h * 0.72), (0, h), (-hw, h * 0.72)]
    else:
        poly = [(-hw, 0), (hw, 0), (hw, h), (-hw, h)]
    mb.push(M)
    # poligono en el plano local XY (Y = arriba) extruido en Z local (hacia fuera)
    r0 = [V((px, py, -depth * 0.5)) for px, py in poly]
    r1 = [V((px, py, depth * 0.5)) for px, py in poly]
    mb.loft([r0, r1], m, False, True, False, True)
    mb.pop()


def merlons_ring(mb, c, r, z, n, w, h, d, m, phase=0.0):
    c = V(c)
    for i in range(n):
        a = phase + TAU * i / n
        p = c + V((math.cos(a) * r, math.sin(a) * r, z + h / 2))
        mb.box(p, (d, w, h), m, rot=(0, 0, math.degrees(a)))


def merlons_line(mb, p0, p1, z, w, h, d, m, gap=None):
    p0, p1 = V(p0), V(p1)
    L = (p1 - p0).length
    gap = gap if gap is not None else w
    n = max(1, int((L + gap) / (w + gap)))
    ang = math.degrees(math.atan2(p1.y - p0.y, p1.x - p0.x))
    for i in range(n):
        t = (i + 0.5) / n
        p = p0.lerp(p1, t)
        mb.box((p.x, p.y, z + h / 2), (w, d, h), m, rot=(0, 0, ang))


def round_tower(mb, c, r, h, wall, roof=None, roof_h=None, n=12, band=None, win=None,
                win_size=(1.2, 2.6), win_rows=(), win_per_row=4, crenel=None, taper=0.93,
                flare=1.3, phase=0.0, base_z=None):
    """Torre redonda: fuste (wall), banda/matacan opcional, tejado de aguja (roof) o almenas.
    c = centro en la base (z de c es la base). win_rows = alturas relativas de filas de ventanas."""
    c = V(c)
    z0 = c.z if base_z is None else base_z
    prof = [(0.0, z0 - c.z), (r * 1.06, z0 - c.z), (r, z0 - c.z + 1.0), (r * taper, h)]
    if not roof and not band:
        prof.append((0.0, h))
    mb.lathe([(pr, pz) for pr, pz in prof], n, wall, smooth=False, center=c, phase=phase)
    top = h
    if band:
        bm, bh = band
        mb.lathe([(0.0, top - 0.01), (r * taper, top), (r * taper * 1.22, top + bh * 0.4),
                  (r * taper * 1.22, top + bh), (0.0, top + bh + 0.01)], n, bm, smooth=False, center=c, phase=phase)
        top += bh
    rr = r * taper * (1.22 if band else 1.0)
    if crenel:
        cm, ch = crenel
        k = max(6, int(TAU * rr / 1.6))
        merlons_ring(mb, c, rr * 0.93, top, k, min(0.9, TAU * rr / k * 0.55), ch, 0.5, cm)
    if roof:
        rh = roof_h if roof_h else r * 5
        mb.lathe(spire_prof(rr * 0.95, rh, flare / 1.25, top), n, roof, smooth=True, center=c, phase=phase)
        top += rh
    if win:
        ww, wh = win_size
        for k, fz in enumerate(win_rows):
            zz = c.z + fz
            rw = r - (r - r * taper) * (fz / h)
            for j in range(win_per_row):
                a = phase + TAU * (j + 0.5 * (k % 2)) / win_per_row + 0.3
                o = V((math.cos(a), math.sin(a), 0))
                window(mb, c + o * (rw + 0.02) + V((0, 0, fz)), o, ww, wh, win)
    return top


# ================================================================ texturas horneadas
# Cada material "procedural" lleva una red de nodos (ruido, grietas, estratos, musgo
# segun la normal Z, suciedad en cavidades por AO, motas de purpurina) que se hornea
# en Cycles a un color base (y un mapa normal) por objeto. Despues la red se sustituye
# por las imagenes horneadas, que el exportador glTF incrusta en el .glb.
# LM_NOBAKE=1 en el entorno salta el horneado (iteracion rapida de la forma).

def _sock(coll, key):
    for s in coll:
        if (s.identifier == key or s.name == key) and s.enabled:
            return s
    for s in coll:
        if s.identifier == key or s.name == key:
            return s
    raise KeyError(key)


class NodeKit:
    """Atajos para construir redes de nodos de sombreado."""

    def __init__(self, m):
        self.nt = m.node_tree
        self.bsdf = next(n for n in self.nt.nodes if n.type == 'BSDF_PRINCIPLED')
        self._x = -300

    def n(self, t, inputs=None, **props):
        node = self.nt.nodes.new(t)
        node.location = (self._x, 0)
        self._x -= 40
        for k, v in props.items():
            setattr(node, k, v)
        for k, v in (inputs or {}).items():
            self.set(node, k, v)
        return node

    def set(self, node, key, v):
        s = _sock(node.inputs, key)
        if hasattr(v, 'is_output') or isinstance(v, bpy.types.NodeSocket):
            self.nt.links.new(v, s)
        else:
            s.default_value = v

    def out(self, node, key=None):
        if key is None:
            return next(o for o in node.outputs if o.enabled)
        return _sock(node.outputs, key)

    # utilidades de alto nivel ------------------------------------------------
    def coord(self, scale):
        tc = self.n('ShaderNodeTexCoord')
        mp = self.n('ShaderNodeMapping', {'Vector': self.out(tc, 'Object'), 'Scale': (1 / scale,) * 3})
        return self.out(mp)

    def noise(self, vec, scale, detail=4.0, rough=0.55, dist=0.0, ntype='FBM'):
        nn = self.n('ShaderNodeTexNoise', {'Vector': vec, 'Scale': scale, 'Detail': detail,
                                           'Roughness': rough, 'Distortion': dist}, noise_type=ntype)
        return self.out(nn, 'Factor')

    def voronoi(self, vec, scale, feature='DISTANCE_TO_EDGE', rnd=1.0, out='Distance'):
        vn = self.n('ShaderNodeTexVoronoi', {'Vector': vec, 'Scale': scale, 'Randomness': rnd}, feature=feature)
        return self.out(vn, out)

    def maprange(self, v, a, b, c=0.0, d=1.0, interp='SMOOTHSTEP'):
        mr = self.n('ShaderNodeMapRange', {'Value': v, 'From Min': a, 'From Max': b, 'To Min': c, 'To Max': d},
                    interpolation_type=interp, clamp=True)
        return self.out(mr, 'Result')

    def math(self, op, a, b=0.0, clamp_=False):
        mn = self.n('ShaderNodeMath', operation=op, use_clamp=clamp_)
        self.set(mn, 'Value', a)
        self.nt.links.new(b, mn.inputs[1]) if hasattr(b, 'is_output') else setattr(mn.inputs[1], 'default_value', b)
        return self.out(mn)

    def mix(self, fac, a, b, blend='MIX'):
        mx = self.n('ShaderNodeMix', data_type='RGBA', blend_type=blend, clamp_result=True)
        self.set(mx, 'Factor_Float', fac)
        self.set(mx, 'A_Color', a if hasattr(a, 'is_output') else col(a) if isinstance(a, str) else a)
        self.set(mx, 'B_Color', b if hasattr(b, 'is_output') else col(b) if isinstance(b, str) else b)
        return mx.outputs[2]

    def ramp(self, fac, stops):
        cr = self.n('ShaderNodeValToRGB')
        self.set(cr, 'Fac', fac)
        els = cr.color_ramp.elements
        while len(els) > len(stops):
            els.remove(els[-1])
        while len(els) < len(stops):
            els.new(0.5)
        for e, (pos, h) in zip(els, stops):
            e.position = pos
            e.color = col(h)
        return self.out(cr, 'Color')

    def brick_tri(self, size, scale):
        """Mortero de sillares proyectado en los muros (x,z)/(y,z) segun |normal.x|."""
        tc = self.n('ShaderNodeTexCoord')
        sp = self.n('ShaderNodeSeparateXYZ', {'Vector': self.out(tc, 'Object')})
        outs = []
        for a in ('X', 'Y'):
            cb = self.n('ShaderNodeCombineXYZ', {'X': self.out(sp, a), 'Y': self.out(sp, 'Z'), 'Z': 0.0})
            br = self.n('ShaderNodeTexBrick', {'Vector': self.out(cb), 'Scale': 1.0, 'Mortar Size': 0.018 * size[0],
                                               'Mortar Smooth': 0.2, 'Brick Width': size[0],
                                               'Row Height': size[1]}, offset=0.5)
            outs.append(_sock(br.outputs, 'Fac'))
        g = self.n('ShaderNodeNewGeometry')
        sn = self.n('ShaderNodeSeparateXYZ', {'Vector': self.out(g, 'Normal')})
        ax = self.math('ABSOLUTE', self.out(sn, 'X'))
        ay = self.math('ABSOLUTE', self.out(sn, 'Y'))
        f = self.maprange(self.math('SUBTRACT', ax, ay), -0.15, 0.15)
        mx = self.n('ShaderNodeMix', data_type='FLOAT', clamp_factor=True)
        self.set(mx, 'Factor_Float', f)
        self.set(mx, 'A_Float', outs[1])
        self.set(mx, 'B_Float', outs[0])
        nz = self.math('ABSOLUTE', self.normal_z())
        flat = self.maprange(nz, 0.6, 0.8, 1.0, 0.0)
        return self.math('MULTIPLY', mx.outputs[0], flat)

    def normal_z(self):
        g = self.n('ShaderNodeNewGeometry')
        sp = self.n('ShaderNodeSeparateXYZ', {'Vector': self.out(g, 'Normal')})
        return self.out(sp, 'Z')

    def ao(self, dist):
        a = self.n('ShaderNodeAmbientOcclusion', {'Distance': dist}, samples=4)
        return self.out(a, 'AO')

    def finish(self, color, height=None, bump=0.5, bump_dist=0.05):
        self.nt.links.new(color, _sock(self.bsdf.inputs, 'Base Color'))
        if height is not None:
            b = self.n('ShaderNodeBump', {'Strength': bump, 'Distance': bump_dist, 'Height': height})
            self.nt.links.new(self.out(b, 'Normal'), _sock(self.bsdf.inputs, 'Normal'))


def proc_rock(name, base, dark=None, light=None, scale=1.0, cracks=1.0, strata=0.0,
              moss=None, moss_amt=0.5, dirt='#16132a', dirt_amt=0.7, specks=0.0,
              speck_col='#ffffff', bump=0.6, rough=0.85, ao_dist=None, blotch=None,
              tiles=0.0, tile_size=(1.0, 0.5), grain=0.35, emit=None, strength=0.0,
              mask=None, craters=0.0):
    """Material de roca/piedra/madera procedural para hornear.
    scale = tamano caracteristico (m) de las manchas; cracks/strata/specks 0..1;
    moss = color del musgo (sobre caras con normal Z alta); tiles = juntas de sillares."""
    m = defmat(name, base, rough=rough, emit=emit, strength=strength or 3.0)
    m['proc'] = True
    k = NodeKit(m)
    dark = dark or base
    light = light or base
    v = k.coord(scale)
    n1 = k.noise(v, 0.6, 6, 0.6, 0.4)
    c = k.ramp(n1, [(0.3, dark), (0.5, base), (0.72, light)])
    n2 = k.noise(v, 6.0, 8, 0.7)
    c = k.mix(grain, c, k.ramp(n2, [(0.25, '#5a5a5a'), (0.75, '#ffffff')]), 'MULTIPLY')
    height = k.math('MULTIPLY', n2, 0.35)
    height = k.math('ADD', height, k.math('MULTIPLY', n1, 0.6))
    if blotch:
        bl = k.maprange(k.noise(v, 0.25, 3, 0.5), 0.5, 0.62)
        c = k.mix(k.math('MULTIPLY', bl, 0.55), c, blotch)
    if strata > 0:
        w = k.n('ShaderNodeTexWave', {'Vector': v, 'Scale': 0.9, 'Distortion': 5.0, 'Detail': 3.0,
                                      'Detail Scale': 1.5}, wave_type='BANDS', bands_direction='Z')
        sb = k.ramp(k.out(w, 'Factor'), [(0.0, '#7a7a7a'), (0.5, '#ffffff'), (0.85, '#9a9a9a')])
        c = k.mix(strata, c, k.mix(0.6, c, sb, 'MULTIPLY'))
    if tiles > 0:
        # juntas de sillares en muros verticales: ladrillo en (x,z) y (y,z) mezclado por la normal
        mortar = k.brick_tri(tile_size, scale)
        c = k.mix(k.math('MULTIPLY', mortar, tiles), c, dirt)
        height = k.math('SUBTRACT', height, k.math('MULTIPLY', mortar, 0.8 * tiles))
    if cracks > 0:
        e1 = k.voronoi(v, 0.45)
        cr1 = k.maprange(e1, 0.0, 0.035, 1.0, 0.0)
        e2 = k.voronoi(v, 1.7, rnd=0.9)
        cr2 = k.maprange(e2, 0.0, 0.03, 0.55, 0.0)
        crm = k.math('MAXIMUM', cr1, cr2)
        crm = k.math('MULTIPLY', crm, k.maprange(k.noise(v, 0.9, 2), 0.35, 0.55))
        c = k.mix(k.math('MULTIPLY', crm, 0.85 * cracks), c, dirt)
        height = k.math('SUBTRACT', height, k.math('MULTIPLY', crm, 1.2 * cracks))
    # suciedad en cavidades
    if dirt_amt > 0:
        a = k.ao(ao_dist if ao_dist else scale * 1.5)
        cav = k.maprange(a, 0.95, 0.35)
        c = k.mix(k.math('MULTIPLY', cav, dirt_amt), c, dirt)
    if moss:
        nz = k.normal_z()
        mm = k.maprange(nz, 0.85 - moss_amt * 0.6, 1.0 - moss_amt * 0.45)
        mn = k.maprange(k.noise(v, 0.7, 5, 0.6), 0.62 - moss_amt * 0.3, 0.7 - moss_amt * 0.3)
        mmask = k.math('MULTIPLY', mm, mn)
        mcol = k.ramp(k.noise(v, 3.0, 4), [(0.3, moss), (0.75, _shade(moss, 1.45))])
        c = k.mix(mmask, c, mcol)
        height = k.math('ADD', height, k.math('MULTIPLY', mmask, 0.4))
    if craters > 0:
        # crateres pintados: discos algo mas oscuros con borde claro
        cd = k.voronoi(v, 1.3, feature='F1', rnd=1.0)
        cc = k.voronoi(v, 1.3, feature='F1', out='Color')
        csel = k.maprange(k.n('ShaderNodeSeparateColor', {'Color': cc}).outputs[0], 0.55, 0.6)
        rim = k.math('MULTIPLY', k.maprange(cd, 0.22, 0.3, 0.0, 1.0), k.maprange(cd, 0.3, 0.4, 1.0, 0.0))
        bowl = k.maprange(cd, 0.3, 0.2)
        c = k.mix(k.math('MULTIPLY', k.math('MULTIPLY', bowl, csel), 0.35 * craters), c, dark)
        c = k.mix(k.math('MULTIPLY', k.math('MULTIPLY', rim, csel), 0.5 * craters), c, light)
        height = k.math('SUBTRACT', height, k.math('MULTIPLY', k.math('MULTIPLY', bowl, csel), 0.8 * craters))
        height = k.math('ADD', height, k.math('MULTIPLY', k.math('MULTIPLY', rim, csel), 0.5 * craters))
    if mask:
        an = k.n('ShaderNodeAttribute', attribute_name=mask[0], attribute_type='GEOMETRY')
        mf = k.n('ShaderNodeSeparateColor', {'Color': k.out(an, 'Color')}).outputs[0]
        c = k.mix(k.math('MULTIPLY', mf, mask[2] if len(mask) > 2 else 1.0), c, mask[1])
    if specks > 0:
        sp = k.voronoi(v, 25.0, feature='F1')
        spm = k.maprange(sp, 0.0, 0.08, 1.0, 0.0, 'LINEAR')
        rr = k.voronoi(v, 25.0, feature='F1', out='Color')
        sel = k.maprange(k.n('ShaderNodeSeparateColor', {'Color': rr}).outputs[0], 1.0 - specks, 1.0 - specks + 0.02)
        c = k.mix(k.math('MULTIPLY', spm, sel), c, speck_col)
    k.finish(c, height, bump, scale * 0.04)
    return m


def proc_simple(name, base, var=None, scale=1.0, grain=0.3, rough=0.6, metal=0.0, dirt='#1a1626',
                dirt_amt=0.5, bump=0.25, wood=0.0, stripes=0.0, emit=None, strength=0.0):
    """Material sencillo (madera, metal, setas, tela) con variacion, veta y suciedad."""
    m = defmat(name, base, rough=rough, metal=metal, emit=emit, strength=strength or 3.0)
    m['proc'] = True
    k = NodeKit(m)
    v = k.coord(scale)
    n1 = k.noise(v, 0.8, 5, 0.6, 0.3)
    c = k.ramp(n1, [(0.3, _shade(base, 0.8)), (0.55, base), (0.8, var or _shade(base, 1.2))])
    height = k.math('MULTIPLY', n1, 0.4)
    if wood > 0:
        w = k.n('ShaderNodeTexWave', {'Vector': v, 'Scale': 2.5, 'Distortion': 8.0, 'Detail': 4.0},
                wave_type='RINGS')
        wr = k.ramp(k.out(w, 'Factor'), [(0.2, '#6a6a6a'), (0.6, '#ffffff')])
        c = k.mix(wood, c, k.mix(0.7, c, wr, 'MULTIPLY'))
        height = k.math('ADD', height, k.math('MULTIPLY', k.out(w, 'Factor'), 0.3 * wood))
    if stripes > 0:
        w = k.n('ShaderNodeTexWave', {'Vector': v, 'Scale': 1.2, 'Distortion': 2.0, 'Detail': 2.0},
                wave_type='BANDS', bands_direction='Z')
        c = k.mix(k.math('MULTIPLY', k.out(w, 'Factor'), stripes), c, var or _shade(base, 1.3))
    n2 = k.noise(v, 8.0, 6, 0.7)
    c = k.mix(grain, c, k.ramp(n2, [(0.25, '#707070'), (0.75, '#ffffff')]), 'MULTIPLY')
    if dirt_amt > 0:
        cav = k.maprange(k.ao(scale), 0.95, 0.35)
        c = k.mix(k.math('MULTIPLY', cav, dirt_amt), c, dirt)
    k.finish(c, k.math('ADD', height, k.math('MULTIPLY', n2, 0.25)), bump, scale * 0.03)
    return m


def _shade(h, f):
    h = h.lstrip('#')
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return '#%02x%02x%02x' % tuple(int(clamp(x * f, 0, 255)) for x in (r, g, b))


def vmask(obj, fn, name='lm_mask'):
    """Atributo de color por vertice (R = fn(co, normal) en 0..1) para usar como mascara
    en el horneado (transiciones suaves, sin depender de los bordes de material)."""
    me = obj.data
    if name in me.color_attributes:
        me.color_attributes.remove(me.color_attributes[name])
    ca = me.color_attributes.new(name, 'FLOAT_COLOR', 'POINT')
    for v, d in zip(me.vertices, ca.data):
        x = clamp(fn(v.co, v.normal))
        d.color = (x, x, x, 1.0)
    return ca


def uv_unwrap(obj, angle=60.0, margin=0.004):
    for o in bpy.context.scene.objects:
        o.select_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(angle), island_margin=margin, area_weight=0.0,
                             correct_aspect=True, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode='OBJECT')


def bake_object(obj, size=1024, normal=True, samples=4, margin=8, angle=60.0):
    """Desenvuelve UVs (smart project) y hornea color base (+normal) de los materiales
    procedurales del objeto en un atlas propio, incrustado despues en el glb."""
    if os.environ.get('LM_NOBAKE'):
        return
    import time
    t0 = time.time()
    scn = bpy.context.scene
    scn.render.engine = 'CYCLES'
    scn.cycles.device = 'CPU'
    scn.cycles.samples = samples
    try:
        scn.cycles.use_denoising = False
    except Exception:
        pass
    me = obj.data
    procs = []
    for i, m in enumerate(me.materials):
        if m is None or not m.get('proc'):
            continue
        shared = any(o is not obj and o.type == 'MESH' and m.name in [mm.name for mm in o.data.materials if mm]
                     for o in bpy.context.scene.objects)
        if shared:
            m2 = m.copy()
            m2.name = m.name + '.' + obj.name
            me.materials[i] = m2
            m = m2
        procs.append(m)
    if not procs:
        return
    uv_unwrap(obj, angle)
    img = bpy.data.images.new(obj.name + '_basecolor', size, size, alpha=False)
    img.file_format = 'JPEG'
    imgn = bpy.data.images.new(obj.name + '_normal', size, size, alpha=False)
    imgn.colorspace_settings.name = 'Non-Color'
    imgn.file_format = 'PNG'
    temp = []
    for m in me.materials:
        nt = m.node_tree
        tn = nt.nodes.new('ShaderNodeTexImage')
        tn.image = img
        nt.nodes.active = tn
        temp.append((m, tn))
    for o in bpy.context.scene.objects:
        o.select_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.bake(type='DIFFUSE', pass_filter={'COLOR'}, margin=margin, use_clear=True)
    if normal:
        for m, tn in temp:
            tn.image = imgn
        scn.cycles.samples = 2
        bpy.ops.object.bake(type='NORMAL', normal_space='TANGENT', margin=margin, use_clear=True)
        scn.cycles.samples = samples
    # recablear: imagenes horneadas en vez de la red procedural
    for m, tn in temp:
        nt = m.node_tree
        if m not in procs:
            nt.nodes.remove(tn)
            continue
        bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
        outn = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
        for n in list(nt.nodes):
            if n not in (bsdf, outn, tn):
                nt.nodes.remove(n)
        tn.image = img
        nt.links.new(tn.outputs['Color'], _sock(bsdf.inputs, 'Base Color'))
        if normal:
            tn2 = nt.nodes.new('ShaderNodeTexImage')
            tn2.image = imgn
            nm = nt.nodes.new('ShaderNodeNormalMap')
            nt.links.new(tn2.outputs['Color'], nm.inputs['Color'])
            nt.links.new(nm.outputs['Normal'], _sock(bsdf.inputs, 'Normal'))
        del m['proc']
    img.pack()
    imgn.pack()
    for ca in list(me.color_attributes):
        if ca.name.startswith('lm_'):
            me.color_attributes.remove(ca)
    print('horneado %s: %dpx, %d materiales, %.1fs' % (obj.name, size, len(procs), time.time() - t0))
