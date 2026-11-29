"""
lib_texture.py - Texturas horneadas para las criaturas de DUERMEVELA.

Desenvuelve UVs (smart_project), monta en cada material (rol) un arbol de nodos procedural (piel verrugosa,
telas, cuero, hueso con grietas, metal gastado, madera, musgo, setas con motas, tunica estrellada...) y lo hornea
con Cycles (CPU) en un atlas de color base de 1024 px (con oclusion ambiental horneada) y un mapa normal en
espacio tangente. Despues deja cada material como Principled con Image Texture -> Base Color y Normal Map, de modo
que el exportador glTF incrusta las texturas en el .glb sin cambiar los nombres de material por rol.

Parametros de textura por material: M.mat('skin', '#5f8f2f', tex=dict(kind='skin', warts=0.7, ...))
Si no se indica 'kind', se deduce del prefijo del nombre del rol.
"""
import bpy, math, os
import numpy as np


def _hexcol(h, alpha=1.0):
    h = h.lstrip('#')
    rgb = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return (lin[0], lin[1], lin[2], alpha)


def shade(h, f, hue_to=None, t=0.0):
    """Aclara/oscurece un color hex (f>1 aclara) y opcionalmente lo mezcla con otro."""
    h = h.lstrip('#')
    rgb = np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], float)
    if hue_to:
        o = hue_to.lstrip('#'); o = np.array([int(o[i:i + 2], 16) for i in (0, 2, 4)], float)
        rgb = rgb * (1 - t) + o * t
    rgb = np.clip(rgb * f, 0, 255).astype(int)
    return '#%02x%02x%02x' % tuple(rgb)


class NB:
    """Constructor compacto de nodos de shader."""

    def __init__(self, mat):
        self.nt = mat.node_tree
        self.N = self.nt.nodes
        self.L = self.nt.links
        self.tmp = []
        self.tc = self.new('ShaderNodeTexCoord')
        self.obj = self.tc.outputs['Object']

    def new(self, t, **kw):
        n = self.N.new(t)
        for k, v in kw.items():
            setattr(n, k, v)
        self.tmp.append(n)
        return n

    def set(self, inp, x):
        if isinstance(x, bpy.types.NodeSocket):
            self.L.new(x, inp)
        elif isinstance(x, str):
            inp.default_value = _hexcol(x)
        elif isinstance(x, (tuple, list)) and inp.type in ('RGBA',) and len(x) == 3:
            inp.default_value = (*x, 1.0)
        else:
            inp.default_value = x

    def inp(self, node, ident):
        for i in node.inputs:
            if i.identifier == ident or (i.name == ident and i.enabled):
                return i
        raise KeyError(ident)

    def out(self, node, ident):
        for o in node.outputs:
            if o.identifier == ident or (o.name == ident and o.enabled):
                return o
        raise KeyError(ident)

    # --- coordenadas ---
    def vec(self, scale, stretch=None, offset=None):
        v = self.obj
        if stretch is not None or offset is not None:
            mp = self.new('ShaderNodeMapping')
            self.L.new(v, mp.inputs['Vector'])
            if stretch is not None:
                mp.inputs['Scale'].default_value = stretch
            if offset is not None:
                mp.inputs['Location'].default_value = offset
            v = mp.outputs['Vector']
        n = self.new('ShaderNodeVectorMath', operation='SCALE')
        self.L.new(v, n.inputs[0])
        self.inp(n, 'Scale').default_value = scale
        return n.outputs[0]

    # --- texturas ---
    def noise(self, v, scale, detail=3.0, rough=0.55, dist=0.0):
        n = self.new('ShaderNodeTexNoise')
        self.set(n.inputs['Vector'], v); n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = detail; n.inputs['Roughness'].default_value = rough
        n.inputs['Distortion'].default_value = dist
        return n.outputs['Fac']

    def voronoi(self, v, scale, feature='F1', metric='EUCLIDEAN', rand=1.0, exponent=None, out='Distance'):
        n = self.new('ShaderNodeTexVoronoi')
        n.feature = feature; n.distance = metric
        self.set(n.inputs['Vector'], v); n.inputs['Scale'].default_value = scale
        n.inputs['Randomness'].default_value = rand
        if exponent is not None:
            self.inp(n, 'Exponent').default_value = exponent
        return n.outputs[out]

    def wave(self, v, scale, wtype='BANDS', direction='Z', profile='SIN', dist=0.0, detail=2.0):
        n = self.new('ShaderNodeTexWave')
        n.wave_type = wtype
        if wtype == 'BANDS':
            n.bands_direction = direction
        else:
            n.rings_direction = direction if direction != 'DIAGONAL' else 'SPHERICAL'
        n.wave_profile = profile
        self.set(n.inputs['Vector'], v); n.inputs['Scale'].default_value = scale
        n.inputs['Distortion'].default_value = dist; n.inputs['Detail'].default_value = detail
        return n.outputs['Fac']

    def ramp(self, fac, stops, interp='LINEAR'):
        n = self.new('ShaderNodeValToRGB')
        self.set(n.inputs[0], fac)
        cr = n.color_ramp; cr.interpolation = interp
        els = cr.elements
        while len(els) > 1:
            els.remove(els[-1])
        for i, (p, c) in enumerate(stops):
            e = els[0] if i == 0 else els.new(p)
            e.position = p
            e.color = _hexcol(c) if isinstance(c, str) else ((c, c, c, 1.0) if isinstance(c, (int, float)) else c)
        return n.outputs['Color']

    def mix(self, a, b, fac, blend='MIX', clamp=True):
        n = self.new('ShaderNodeMix', data_type='RGBA', blend_type=blend, clamp_result=clamp)
        self.set(self.inp(n, 'Factor_Float'), fac)
        self.set(self.inp(n, 'A_Color'), a); self.set(self.inp(n, 'B_Color'), b)
        return self.out(n, 'Result_Color')

    def math(self, op, a, b=0.0, clamp=False):
        n = self.new('ShaderNodeMath', operation=op, use_clamp=clamp)
        self.set(n.inputs[0], a); self.set(n.inputs[1], b)
        return n.outputs[0]

    def mrange(self, x, a, b, c=0.0, d=1.0, smooth=True):
        n = self.new('ShaderNodeMapRange', interpolation_type='SMOOTHSTEP' if smooth else 'LINEAR', clamp=True)
        self.set(n.inputs['Value'], x)
        n.inputs['From Min'].default_value = a; n.inputs['From Max'].default_value = b
        n.inputs['To Min'].default_value = c; n.inputs['To Max'].default_value = d
        return n.outputs['Result']

    def ao(self, dist, samples=8):
        n = self.new('ShaderNodeAmbientOcclusion', samples=samples, only_local=False)
        n.inputs['Distance'].default_value = dist
        return n.outputs['AO']

    def zgrad(self, z0, z1):
        sep = self.new('ShaderNodeSeparateXYZ'); self.L.new(self.obj, sep.inputs[0])
        return self.mrange(sep.outputs['Z'], z0, z1, 0, 1, smooth=True)

# ----------------------------------------------------------------------------------------------------------
# Recetas por rol: devuelven (color, altura|None, fuerza_bump)
# ----------------------------------------------------------------------------------------------------------

def r_plain(nb, c, t, s):
    v = nb.vec(1.0 / s)
    n = nb.noise(v, t.get('nscale', 5.0), 4, 0.6)
    col = nb.ramp(n, [(0.25, shade(c, 0.86)), (0.75, shade(c, 1.1))])
    return col, nb.math('MULTIPLY', nb.noise(v, 60.0, 2), 0.3), 0.25


def r_skin(nb, c, t, s):
    v = nb.vec(1.0 / s)
    dark = t.get('dark', shade(c, 0.72, '#3a2a10', 0.25))
    light = t.get('light', shade(c, 1.18, '#e8e090', 0.12))
    n = nb.noise(v, 5.0, 4, 0.6)
    col = nb.ramp(n, [(0.3, dark), (0.72, light)])
    # manchas grandes de otro tono
    if t.get('blotch'):
        bl = nb.mrange(nb.noise(v, 1.6, 2, 0.5, 0.4), 0.5, 0.68)
        col = nb.mix(col, t['blotch'], nb.math('MULTIPLY', bl, t.get('blotch_amt', 0.45)))
    # pecas
    if t.get('spots', 0.5) > 0:
        d = nb.voronoi(v, t.get('spot_scale', 26.0))
        sp = nb.mrange(d, 0.16, 0.1)
        mask = nb.mrange(nb.noise(v, 3.0, 2), 0.45, 0.6)
        col = nb.mix(col, t.get('spot_col', shade(c, 0.55, '#402010', 0.3)), nb.math('MULTIPLY', nb.math('MULTIPLY', sp, mask), t.get('spots', 0.5)))
    height = nb.math('MULTIPLY', nb.noise(v, 140.0, 2, 0.5), 0.15)   # poros
    if t.get('warts', 0.6) > 0:
        d = nb.voronoi(v, t.get('wart_scale', 11.0), rand=0.9)
        dome = nb.mrange(d, t.get('wart_size', 0.28), 0.0)                   # 1 en el centro
        mask = nb.mrange(nb.noise(v, 2.6, 2, 0.5), 0.42, 0.56)
        w = nb.math('MULTIPLY', dome, mask)
        col = nb.mix(col, t.get('wart_col', shade(c, 1.12, '#b8a050', 0.35)), nb.math('MULTIPLY', nb.math('POWER', w, 0.6), 0.75 * t.get('warts', 0.6)))
        ring = nb.math('MULTIPLY', nb.mrange(d, t.get('wart_size', 0.28) * 1.25, t.get('wart_size', 0.28) * 0.95), nb.math('SUBTRACT', 1.0, dome))
        col = nb.mix(col, dark, nb.math('MULTIPLY', nb.math('MULTIPLY', ring, mask), 0.5))
        height = nb.math('ADD', height, nb.math('MULTIPLY', nb.math('POWER', w, 0.5), 1.2 * t.get('warts', 0.6)))
        # verruguitas finas
        d2 = nb.voronoi(v, t.get('wart_scale', 11.0) * 3.2, rand=1.0)
        w2 = nb.math('MULTIPLY', nb.mrange(d2, 0.22, 0.0), nb.mrange(nb.noise(v, 6.0, 2), 0.5, 0.62))
        height = nb.math('ADD', height, nb.math('MULTIPLY', w2, 0.45 * t.get('warts', 0.6)))
        col = nb.mix(col, light, nb.math('MULTIPLY', w2, 0.35))
    if t.get('wrinkles'):
        wr = nb.wave(nb.vec(1.0 / s), t.get('wrinkle_scale', 30.0), 'BANDS', 'Z', 'SIN', dist=6.0, detail=3)
        height = nb.math('ADD', height, nb.math('MULTIPLY', wr, t['wrinkles']))
    return col, height, t.get('bump', 0.7)


def r_cloth(nb, c, t, s):
    v = nb.vec(1.0 / s)
    ws = t.get('weave', 260.0)
    w1 = nb.wave(v, ws, 'BANDS', 'X', 'SIN'); w2 = nb.wave(v, ws, 'BANDS', 'Z', 'SIN')
    weave = nb.math('MULTIPLY', nb.math('ADD', w1, w2), 0.5)
    n = nb.noise(v, 3.5, 4, 0.6)
    col = nb.ramp(n, [(0.25, shade(c, 0.8)), (0.75, shade(c, 1.12))])
    col = nb.mix(col, shade(c, 1.08), nb.math('MULTIPLY', weave, 0.35))
    dirt = nb.mrange(nb.noise(v, 2.2, 3, 0.6), 0.5, 0.75)
    col = nb.mix(col, t.get('dirt_col', shade(c, 0.55, '#3a2a1a', 0.4)), nb.math('MULTIPLY', dirt, t.get('dirt', 0.45)))
    if t.get('stripes'):
        st = nb.mrange(nb.wave(v, t.get('stripe_scale', 6.0), 'BANDS', t.get('stripe_dir', 'Z'), 'SIN'), 0.45, 0.55)
        col = nb.mix(col, t['stripes'], st)
    if t.get('patches'):
        p = nb.voronoi(v, t.get('patch_scale', 4.0), out='Color')
        sep = nb.new('ShaderNodeSeparateColor'); nb.L.new(p, sep.inputs[0])
        pm = nb.mrange(sep.outputs[0], 0.86, 0.88, smooth=False)
        col = nb.mix(col, t['patches'], pm)
    h = nb.math('ADD', nb.math('MULTIPLY', weave, 0.5), nb.math('MULTIPLY', nb.noise(v, 9.0, 3), 0.6))
    return col, h, t.get('bump', 0.45)


def r_glitter(nb, c, t, s):
    v = nb.vec(1.0 / s)
    n = nb.noise(v, 3.0, 4, 0.6, 0.3)
    col = nb.ramp(n, [(0.25, shade(c, 0.7)), (0.6, c), (0.85, shade(c, 1.35, '#6a7cff', 0.2))])
    star = t.get('star', '#ffe9a8')
    # estrellas de 4 puntas (distancia de Minkowski con exponente < 1 = astroide)
    d = nb.voronoi(v, t.get('star_scale', 9.0), metric='MINKOWSKI', exponent=0.42, rand=0.85)
    big = nb.mrange(d, 0.2, 0.12)
    sz = nb.mrange(nb.noise(v, 8.0, 1), 0.35, 0.65)
    big = nb.math('MULTIPLY', big, nb.math('ADD', sz, 0.3), clamp=True)
    col = nb.mix(col, star, big)
    d2 = nb.voronoi(v, t.get('star_scale', 9.0) * 4.0, rand=1.0)
    small = nb.math('MULTIPLY', nb.mrange(d2, 0.12, 0.05), nb.mrange(nb.noise(v, 11.0, 1), 0.45, 0.6))
    col = nb.mix(col, shade(star, 1.1), small)
    if t.get('moons'):
        d3 = nb.voronoi(v, t.get('star_scale', 9.0) * 0.45, rand=0.6)
        d4 = nb.voronoi(nb.vec(1.0 / s, offset=(0.012 / s, 0.0, 0.01 / s)), t.get('star_scale', 9.0) * 0.45, rand=0.6)
        moon = nb.math('MULTIPLY', nb.mrange(d3, 0.2, 0.16), nb.mrange(d4, 0.17, 0.21))
        col = nb.mix(col, t.get('moon_col', '#d8e0ff'), moon)
        big = nb.math('ADD', big, moon)
    weave = nb.noise(v, 160.0, 2)
    h = nb.math('ADD', nb.math('MULTIPLY', big, 0.8), nb.math('MULTIPLY', weave, 0.15))
    return col, h, 0.4


def r_leather(nb, c, t, s):
    v = nb.vec(1.0 / s)
    n = nb.noise(v, 6.0, 5, 0.6)
    col = nb.ramp(n, [(0.25, shade(c, 0.75)), (0.75, shade(c, 1.2))])
    cr = nb.voronoi(v, 28.0, feature='DISTANCE_TO_EDGE')
    lines = nb.mrange(cr, 0.06, 0.0)
    col = nb.mix(col, shade(c, 0.5), nb.math('MULTIPLY', lines, 0.6))
    worn = nb.mrange(nb.noise(v, 2.5, 3), 0.55, 0.72)
    col = nb.mix(col, shade(c, 1.45, '#c09060', 0.2), nb.math('MULTIPLY', worn, 0.5))
    h = nb.math('SUBTRACT', nb.math('MULTIPLY', n, 0.4), nb.math('MULTIPLY', lines, 0.6))
    return col, h, 0.5


def r_bone(nb, c, t, s):
    v = nb.vec(1.0 / s)
    n = nb.noise(v, 4.0, 5, 0.65)
    col = nb.ramp(n, [(0.2, shade(c, 0.78, '#7a6038', 0.3)), (0.55, c), (0.85, shade(c, 1.08))])
    pat = nb.mrange(nb.noise(v, 1.8, 3, 0.6), 0.48, 0.7)
    col = nb.mix(col, t.get('patina', '#8a7448'), nb.math('MULTIPLY', pat, 0.55))
    # grietas finas, solo en algunas zonas
    cr = nb.voronoi(nb.vec(1.0 / s), t.get('crack_scale', 9.0), feature='DISTANCE_TO_EDGE')
    crack = nb.math('MULTIPLY', nb.mrange(cr, 0.025, 0.0), nb.mrange(nb.noise(v, 3.0, 2), 0.5, 0.62))
    col = nb.mix(col, '#3a2a18', nb.math('MULTIPLY', crack, 0.85))
    pits = nb.mrange(nb.voronoi(v, 70.0), 0.12, 0.0)
    col = nb.mix(col, shade(c, 0.6), nb.math('MULTIPLY', pits, 0.25))
    h = nb.math('SUBTRACT', nb.math('MULTIPLY', n, 0.3), nb.math('ADD', crack, nb.math('MULTIPLY', pits, 0.3)))
    return col, h, 0.6


def r_metal(nb, c, t, s):
    v = nb.vec(1.0 / s)
    n = nb.noise(v, 5.0, 4, 0.6)
    col = nb.ramp(n, [(0.3, shade(c, 0.82)), (0.7, shade(c, 1.12))])
    scr = nb.wave(nb.vec(1.0 / s, stretch=(1.0, 1.0, 0.15)), 90.0, 'BANDS', 'X', 'SAW', dist=30.0, detail=1)
    scratches = nb.math('MULTIPLY', nb.mrange(scr, 0.96, 1.0), nb.mrange(nb.noise(v, 4.0, 2), 0.5, 0.6))
    col = nb.mix(col, shade(c, 1.35), nb.math('MULTIPLY', scratches, 0.6))
    if t.get('rust'):
        r = nb.mrange(nb.noise(v, 3.0, 5, 0.65), 0.5, 0.62)
        col = nb.mix(col, nb.ramp(nb.noise(v, 18.0, 3), [(0.3, '#5a2a12'), (0.7, '#9a5a2a')]), nb.math('MULTIPLY', r, t['rust']))
    dents = nb.noise(v, 14.0, 2, 0.5)
    h = nb.math('ADD', nb.math('MULTIPLY', dents, 0.4), nb.math('MULTIPLY', scratches, -0.3))
    return col, h, 0.35


def r_wood(nb, c, t, s):
    v = nb.vec(1.0 / s, stretch=t.get('grain', (1.0, 1.0, 0.18)))
    ring = nb.wave(v, 9.0, 'RINGS', 'Z', 'SIN', dist=6.0, detail=3)
    col = nb.ramp(ring, [(0.0, shade(c, 0.7)), (0.5, c), (1.0, shade(c, 1.2))])
    n = nb.noise(nb.vec(1.0 / s), 4.0, 4)
    col = nb.mix(col, shade(c, 0.6), nb.math('MULTIPLY', nb.mrange(n, 0.55, 0.7), 0.5))
    h = nb.math('MULTIPLY', ring, 0.5)
    return col, h, 0.4


def r_hair(nb, c, t, s):
    v = nb.vec(1.0 / s)
    if t.get('dir', 'Z') == 'Z':   # mechones verticales vistos desde cualquier lado
        st = nb.wave(v, t.get('strand', 70.0), 'RINGS', 'Z', 'SIN', dist=t.get('dist', 1.5), detail=2)
    else:
        st = nb.wave(v, t.get('strand', 70.0), 'BANDS', t.get('dir', 'X'), 'SIN', dist=t.get('dist', 1.5), detail=2)
    col = nb.ramp(st, [(0.0, shade(c, 0.82)), (0.55, c), (1.0, shade(c, 1.08))])
    n = nb.noise(v, 3.0, 3)
    col = nb.mix(col, shade(c, 0.85, '#a08060', 0.15), nb.math('MULTIPLY', nb.mrange(n, 0.5, 0.7), 0.5))
    return col, st, 0.55


def r_plant(nb, c, t, s):
    v = nb.vec(1.0 / s)
    n = nb.noise(v, 9.0, 6, 0.7)
    col = nb.ramp(n, [(0.2, shade(c, 0.6, '#10201a', 0.3)), (0.5, c), (0.8, shade(c, 1.35, '#c8ff6a', 0.2))])
    sp = nb.mrange(nb.voronoi(v, 60.0), 0.15, 0.05)
    col = nb.mix(col, shade(c, 1.6, '#e4ff7a', 0.3), nb.math('MULTIPLY', sp, 0.35))
    return col, nb.noise(v, 40.0, 4), 0.8


def r_cap(nb, c, t, s):
    v = nb.vec(1.0 / s)
    n = nb.noise(v, 4.0, 4, 0.55)
    col = nb.ramp(n, [(0.3, shade(c, 0.78)), (0.7, shade(c, 1.12))])
    d = nb.voronoi(v, t.get('spot_scale', 7.0), rand=0.85)
    spot = nb.mrange(d, t.get('spot_size', 0.26), t.get('spot_size', 0.26) * 0.7)
    big = nb.mrange(nb.noise(v, 3.0, 1), 0.3, 0.45)
    spot = nb.math('MULTIPLY', spot, big)
    col = nb.mix(col, t.get('spot', '#f2e6c6'), spot)
    h = nb.math('ADD', nb.math('MULTIPLY', spot, 1.0), nb.math('MULTIPLY', nb.noise(v, 30.0, 3), 0.2))
    return col, h, 0.7


def r_stem(nb, c, t, s):
    v = nb.vec(1.0 / s, stretch=(1.0, 1.0, 0.12))
    fib = nb.noise(v, 30.0, 3, 0.5)
    col = nb.ramp(fib, [(0.3, shade(c, 0.88)), (0.7, shade(c, 1.06))])
    g = nb.zgrad(0.0, t.get('dirt_h', 0.15))
    col = nb.mix(shade(c, 0.6, '#5a4a30', 0.4), col, g)
    return col, fib, 0.4


def r_stone(nb, c, t, s):
    v = nb.vec(1.0 / s)
    n = nb.noise(v, 6.0, 6, 0.65)
    col = nb.ramp(n, [(0.25, shade(c, 0.7)), (0.75, shade(c, 1.2))])
    return col, n, 0.6


def r_glow(nb, c, t, s):
    v = nb.vec(1.0 / s)
    n = nb.noise(v, 6.0, 3)
    col = nb.ramp(n, [(0.3, shade(c, 0.9)), (0.7, shade(c, 1.1))])
    return col, None, 0.0


def r_ghost(nb, c, t, s):
    v = nb.vec(1.0 / s, stretch=(1.0, 1.0, 0.4))
    n = nb.noise(v, 3.0, 5, 0.6, 1.5)
    col = nb.ramp(n, [(0.3, shade(c, 0.82)), (0.7, shade(c, 1.12, '#ffffff', 0.2))])
    return col, None, 0.0


RECIPES = dict(skin=r_skin, cloth=r_cloth, glitter=r_glitter, leather=r_leather, bone=r_bone, metal=r_metal,
               wood=r_wood, hair=r_hair, plant=r_plant, mushroom_cap=r_cap, mushroom_stem=r_stem, stone=r_stone,
               bark=r_wood, glow=r_glow, ghost=r_ghost, plain=r_plain, crystal=r_glow)


def kind_of(name, params):
    t = params.get('tex') or {}
    if 'kind' in t:
        return t['kind']
    base = name.split('.')[0]
    if base.startswith('cloth'):
        return 'cloth'
    if base.startswith('metal'):
        return 'metal'
    if base.startswith('glow'):
        return 'glow'
    return base if base in RECIPES else 'plain'

# ----------------------------------------------------------------------------------------------------------
# UV + horneado
# ----------------------------------------------------------------------------------------------------------

def uv_unwrap(ob, angle=60.0, margin=0.004):
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True); bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(angle), island_margin=margin, area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
    try:
        bpy.ops.uv.pack_islands(rotate=True, margin=margin)
    except Exception:
        pass
    bpy.ops.object.mode_set(mode='OBJECT')


def setup_cycles(samples=6):
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = samples
    sc.cycles.use_denoising = False
    try:
        sc.cycles.use_adaptive_sampling = False
    except Exception:
        pass
    b = sc.render.bake
    b.margin = 8; b.use_clear = True; b.target = 'IMAGE_TEXTURES'
    try:
        b.margin_type = 'EXTEND'
    except Exception:
        pass


def bake_object(ob, mats_params, height, out_dir, size=1024, samples=6, normal=True, ao=0.6, baked=None, log=print):
    """Hornea color base (+AO) y normal del objeto en un atlas. mats_params: nombre_base -> params de M.mat."""
    import time
    t0 = time.time()
    setup_cycles(samples)
    baked = baked if baked is not None else {}
    # materiales compartidos con otro objeto ya horneado -> copia con sufijo
    for slot in ob.material_slots:
        m = slot.material
        if m is None:
            continue
        if m.name in baked and baked[m.name] != ob.name:
            k = 1
            while f'{m.name.split(".")[0]}.{k:03d}' in bpy.data.materials or f'{m.name.split(".")[0]}.{k:03d}' in mats_params:
                k += 1
            m2 = m.copy(); m2.name = f'{m.name.split(".")[0]}.{k:03d}'
            mats_params[m2.name] = mats_params.get(m.name, {})
            slot.material = m2
    s = max(0.35, (height / 0.9) ** 0.6)
    img_c = bpy.data.images.new(ob.name + '_basecolor', size, size, alpha=False)
    img_n = bpy.data.images.new(ob.name + '_normal', size, size, alpha=False)
    img_n.colorspace_settings.name = 'Non-Color'
    recs = []
    for slot in ob.material_slots:
        m = slot.material
        p = mats_params.get(m.name) or mats_params.get(m.name.split('.')[0], {}) or {}
        t = dict(p.get('tex') or {})
        nb = NB(m)
        kind = kind_of(m.name, p)
        sc_ = s * t.get('scale', 1.0)
        col, h, bstr = RECIPES[kind](nb, p.get('color', '#808080'), t, sc_)
        aod = t.get('ao_dist', 0.05 * height)
        aoa = t.get('ao', ao)
        if aoa > 0:
            a = nb.ao(aod)
            a = nb.math('POWER', a, 1.3)
            col = nb.mix(col, nb.mix('#000000', col, a), aoa)
        bsdf = m.node_tree.nodes.get('Principled BSDF')
        out = m.node_tree.nodes.get('Material Output')
        em = nb.new('ShaderNodeEmission'); nb.set(em.inputs['Color'], col)
        nb.L.new(em.outputs[0], out.inputs['Surface'])
        bump = None
        if h is not None and normal:
            bump = nb.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = bstr * t.get('bump_mul', 1.0)
            bump.inputs['Distance'].default_value = 0.004 * s
            nb.set(bump.inputs['Height'], h)
            nb.L.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
        ic = m.node_tree.nodes.new('ShaderNodeTexImage'); ic.image = img_c
        inn = m.node_tree.nodes.new('ShaderNodeTexImage'); inn.image = img_n
        recs.append((m, nb, ic, inn, bsdf, out, bump))
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True); bpy.context.view_layer.objects.active = ob
    for m, nb, ic, inn, bsdf, out, bump in recs:
        m.node_tree.nodes.active = ic
    bpy.ops.object.bake(type='EMIT', margin=8)
    if normal:
        for m, nb, ic, inn, bsdf, out, bump in recs:
            m.node_tree.links.new(bsdf.outputs[0], out.inputs['Surface'])
            m.node_tree.nodes.active = inn
        bpy.ops.object.bake(type='NORMAL', normal_space='TANGENT', margin=8)
    # materiales finales
    os.makedirs(out_dir, exist_ok=True)
    for m, nb, ic, inn, bsdf, out, bump in recs:
        nt = m.node_tree
        for n in nb.tmp:
            nt.nodes.remove(n)
        nt.links.new(bsdf.outputs[0], out.inputs['Surface'])
        nt.links.new(ic.outputs['Color'], bsdf.inputs['Base Color'])
        if normal:
            nm = nt.nodes.new('ShaderNodeNormalMap')
            nt.links.new(inn.outputs['Color'], nm.inputs['Color'])
            nt.links.new(nm.outputs['Normal'], bsdf.inputs['Normal'])
        else:
            nt.nodes.remove(inn)
        baked[m.name] = ob.name
    bpy.context.scene.render.image_settings.compression = 90
    for img, fmt, ext in ((img_c, 'PNG', 'png'), (img_n, 'PNG', 'png')):
        if img is img_n and not normal:
            continue
        img.filepath_raw = os.path.join(out_dir, img.name + '.' + ext)
        img.file_format = fmt
        img.save()
        img.pack()
    log(f'  horneado {ob.name}: {len(recs)} materiales ({time.time()-t0:.1f}s)')
    return baked
