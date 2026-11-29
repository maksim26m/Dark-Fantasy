"""
tex_env.py — Texturas horneadas para los modelos de entorno de DUERMEVELA.

Para cada modelo: UV (smart_project, un atlas compartido por todos sus objetos) y horneado
en Cycles (CPU, pocas muestras) de
  * color base (procedural por ROL: corteza, piedra, follaje, sombrero, pie fibroso, láminas,
    madera, metal, cera...), con musgo en las caras que miran arriba y suciedad en cavidades (AO);
  * mapa normal (tangente) desde un relieve procedural (nodo Bump).
Después el material se reconstruye como Principled + Image Texture (+ Normal Map) y las
imágenes se empaquetan para que el glb las lleve incrustadas (JPEG).

Cada material guarda en propiedades personalizadas su receta (`recipe`), su color base y
parámetros (`tex`). Recetas = funciones `r_<nombre>(nb, P)` -> (socket color, socket altura).
Materiales `glow_*`, `crystal` o con receta 'keep' no se hornean.
"""
import bpy
import os
import math
import json
import tempfile

# ---------------------------------------------------------------------------
# utilidades de color (sRGB hex -> lineal)
# ---------------------------------------------------------------------------

def _lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def C(h, mul=1.0):
    h = h.lstrip('#')
    r, g, b = (int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    return (_lin(r) * mul, _lin(g) * mul, _lin(b) * mul, 1.0)


def mixh(a, b, t):
    a = a.lstrip('#'); b = b.lstrip('#')
    ca = [int(a[i:i + 2], 16) for i in (0, 2, 4)]
    cb = [int(b[i:i + 2], 16) for i in (0, 2, 4)]
    return '#' + ''.join('%02X' % max(0, min(255, int(round(x + (y - x) * t)))) for x, y in zip(ca, cb))


def shade(h, k):
    """k<1 oscurece, k>1 aclara (hacia blanco)."""
    return mixh(h, '#000000', 1 - k) if k <= 1 else mixh(h, '#FFFFFF', k - 1)


# ---------------------------------------------------------------------------
# constructor de nodos
# ---------------------------------------------------------------------------

class NB:
    def __init__(self, nt):
        self.nt = nt
        self.n = 0

    def _set(self, node, key, val):
        if isinstance(key, int):
            sock = node.inputs[key]
        else:
            sock = node.inputs.get(key)
            if sock is None:
                sock = next((x for x in node.inputs if x.identifier == key), None)
            if sock is None:
                if isinstance(val, (int, float)) and val == 0.0:
                    return
                raise KeyError(key)
        if isinstance(val, bpy.types.NodeSocket):
            self.nt.links.new(val, sock)
        elif isinstance(val, str) and val.startswith('#'):
            sock.default_value = C(val)
        else:
            sock.default_value = val

    def node(self, kind, inputs=None, **props):
        nd = self.nt.nodes.new(kind)
        self.n += 1
        nd.location = (-300 * (self.n % 8) - 400, -220 * (self.n // 8))
        for k, v in props.items():
            setattr(nd, k, v)
        for k, v in (inputs or {}).items():
            self._set(nd, k, v)
        return nd

    # --- atajos -----------------------------------------------------------
    def flow(self):
        a = self.node('ShaderNodeAttribute', attribute_name='flow', attribute_type='GEOMETRY')
        return a.outputs['Vector']

    def geo(self, out):
        if not hasattr(self, '_geo'):
            self._geo = self.node('ShaderNodeNewGeometry')
        return self._geo.outputs[out]

    def sep(self, v):
        s = self.node('ShaderNodeSeparateXYZ', {'Vector': v})
        return s.outputs['X'], s.outputs['Y'], s.outputs['Z']

    def vmul(self, v, s):
        if isinstance(s, (int, float)):
            s = (s, s, s)
        return self.node('ShaderNodeVectorMath', {0: v, 1: s}, operation='MULTIPLY').outputs[0]

    def vadd(self, v, s):
        if isinstance(s, (int, float)):
            s = (s, s, s)
        return self.node('ShaderNodeVectorMath', {0: v, 1: s}, operation='ADD').outputs[0]

    def m(self, op, a, b=0.0, clamp=False):
        return self.node('ShaderNodeMath', {0: a, 1: b}, operation=op, use_clamp=clamp).outputs[0]

    def noise(self, v, scale=5.0, detail=4.0, rough=0.55, dist=0.0, out='Fac', dims='3D', w=0.0):
        ins = {'Vector': v, 'Scale': scale, 'Detail': detail, 'Roughness': rough, 'Distortion': dist}
        if dims == '4D':
            ins['W'] = w
        return self.node('ShaderNodeTexNoise', ins,
                         noise_dimensions=dims).outputs[out]

    def vor(self, v, scale=5.0, feature='F1', rand=1.0, out='Distance', metric='EUCLIDEAN'):
        nd = self.node('ShaderNodeTexVoronoi', {'Vector': v, 'Scale': scale, 'Randomness': rand},
                       feature=feature, distance=metric)
        return nd.outputs[out]

    def wave(self, v, scale=1.0, dist=4.0, detail=3.0, axis='Z', kind='BANDS', prof='SIN', out='Fac'):
        nd = self.node('ShaderNodeTexWave', {'Vector': v, 'Scale': scale, 'Distortion': dist, 'Detail': detail},
                       wave_type=kind, bands_direction=axis, wave_profile=prof)
        return nd.outputs[out]

    def rng(self, x, a, b, c=0.0, d=1.0, interp='SMOOTHSTEP'):
        return self.node('ShaderNodeMapRange', {'Value': x, 'From Min': a, 'From Max': b, 'To Min': c, 'To Max': d},
                         interpolation_type=interp, clamp=True).outputs['Result']

    def mix(self, fac, a, b, blend='MIX'):
        nd = self.node('ShaderNodeMix', {'Factor_Float': fac, 'A_Color': a, 'B_Color': b},
                       data_type='RGBA', blend_type=blend, clamp_result=True)
        return next(o for o in nd.outputs if o.identifier == 'Result_Color')

    def ramp(self, fac, stops):
        nd = self.node('ShaderNodeValToRGB', {'Fac': fac})
        els = nd.color_ramp.elements
        while len(els) < len(stops):
            els.new(0.5)
        for e, (pos, col) in zip(els, stops):
            e.position = pos
            e.color = C(col)
        return nd.outputs['Color']

    def ao(self, dist=0.5):
        nd = self.node('ShaderNodeAmbientOcclusion', {'Distance': dist}, samples=8, only_local=True)
        return nd.outputs['AO']

    def nz(self):
        return self.sep(self.geo('Normal'))[2]


# ---------------------------------------------------------------------------
# texturas fotográficas CC0 (Poly Haven, assets/textures/ph) como fuente de detalle
# ---------------------------------------------------------------------------

PH = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..',
                                  'assets', 'textures', 'ph'))


def ph_img(nb, fname, vec, non_color=False, proj='FLAT', blend=0.3):
    path = os.path.join(PH, fname)
    key = 'src_' + fname
    im = bpy.data.images.get(key)
    if im is None:
        im = bpy.data.images.load(path, check_existing=False)
        im.name = key
        if non_color:
            im.colorspace_settings.name = 'Non-Color'
    nd = nb.node('ShaderNodeTexImage', {'Vector': vec}, image=im, projection=proj, projection_blend=blend,
                 extension='REPEAT', interpolation='Linear')
    return nd


def lum(nb, col):
    return nb.node('ShaderNodeRGBToBW', {'Color': col}).outputs['Val']


def cyl_uv(nb, F, tile=1.0):
    """UV cilíndrica sin costura a partir de la coordenada de flujo de un tubo/torno."""
    x, y, z = nb.sep(F)
    rm = nb.node('ShaderNodeVectorMath', {0: nb.node('ShaderNodeCombineXYZ', {'X': x, 'Y': y}).outputs[0]},
                 operation='LENGTH').outputs['Value']
    n = nb.m('MAXIMUM', nb.m('ROUND', nb.m('MULTIPLY', rm, TAU_ / tile)), 1.0)
    u = nb.m('MULTIPLY', nb.m('ADD', nb.m('DIVIDE', nb.m('ARCTAN2', y, x), TAU_), 0.5), n)
    v = nb.m('DIVIDE', z, tile)
    return nb.node('ShaderNodeCombineXYZ', {'X': u, 'Y': v}).outputs[0]


TAU_ = 2 * math.pi


# ---------------------------------------------------------------------------
# piezas comunes de receta
# ---------------------------------------------------------------------------

def moss_color(nb, P, moss_hex):
    """Color de musgo afelpado: grumos, puntas claras y huecos oscuros (igual en piedra y musgo)."""
    fuzz = nb.noise(P, 26.0, 10.0, 0.72)
    clump = nb.noise(P, 3.5, 6.0, 0.6, 0.3)
    c = nb.ramp(clump, [(0.3, shade(moss_hex, 0.55)), (0.55, moss_hex), (0.75, mixh(moss_hex, '#6E8F5A', 0.35))])
    c = nb.mix(nb.rng(fuzz, 0.45, 0.75, 0.0, 0.55), c, shade(mixh(moss_hex, '#7FA070', 0.3), 1.15))
    c = nb.mix(nb.rng(fuzz, 0.35, 0.2, 0.0, 0.6), c, shade(moss_hex, 0.4))
    return c, fuzz


def moss_layer(nb, col, P, amount, moss_hex, k_noise=0.35, scale=1.6):
    """Musgo donde la normal mira arriba (con borde ruidoso)."""
    if amount <= 0:
        return col, None
    n = nb.noise(P, scale, 5.0, 0.6)
    t = nb.m('ADD', nb.nz(), nb.m('MULTIPLY', nb.m('SUBTRACT', n, 0.5), k_noise * 2))
    f = nb.rng(t, 1.0 - amount, 1.0 - amount + 0.14)
    mc, _ = moss_color(nb, P, moss_hex)
    return nb.mix(f, col, mc), f


def ao_dirt(nb, col, dist=0.6, strength=0.55, dirt_hex='#14101E'):
    a = nb.ao(dist)
    f = nb.rng(a, 0.15, 1.0, strength, 0.0)
    return nb.mix(f, col, dirt_hex, 'MULTIPLY' if False else 'MIX')


def grime_bottom(nb, col, z0=0.0, z1=0.8, hexc='#1E1828', k=0.6):
    z = nb.sep(nb.geo('Position'))[2]
    f = nb.rng(z, z1, z0, 0.0, k)
    return nb.mix(f, col, hexc)


# ---------------------------------------------------------------------------
# recetas por rol
# ---------------------------------------------------------------------------

def r_bark(nb, p):
    """Corteza: foto de corteza en UV cilíndrica a lo largo de cada rama, regradada a la paleta,
    con placas y grietas procedurales, líquenes, musgo arriba y suciedad en cavidades."""
    base = p['color']
    F = nb.flow()
    uv = cyl_uv(nb, F, p.get('tile', 0.9))
    ph = ph_img(nb, 'corteza_albedo.jpg', uv)
    phh = ph_img(nb, 'corteza_height.jpg', uv, non_color=True)
    detail = lum(nb, ph.outputs['Color'])
    hgt = phh.outputs['Color']
    P = nb.vmul(F, (1.0, 1.0, 0.3))                  # placas alargadas a lo largo de la rama
    edge = nb.vor(P, 4.0, 'DISTANCE_TO_EDGE')
    crack = nb.rng(edge, 0.0, 0.06)                   # 0 en la grieta
    big = nb.noise(F, 0.6, 3.0, 0.5)
    c = nb.ramp(nb.rng(detail, 0.05, 0.4), [(0.0, shade(base, 0.35)), (0.45, shade(base, 0.85)),
                                           (0.8, base), (1.0, shade(base, 1.3))])
    c = nb.mix(nb.rng(big, 0.3, 0.7, 0.0, 0.5), c, mixh(base, '#2E2A48', 0.5))
    c = nb.mix(nb.m('SUBTRACT', 1.0, crack), c, shade(base, 0.2))
    # líquenes pálidos dispersos
    lich = nb.rng(nb.vor(F, 7.0, 'F1'), 0.14, 0.05)
    lich = nb.m('MULTIPLY', lich, nb.rng(nb.noise(F, 1.1, 2.0), 0.55, 0.68))
    c = nb.mix(lich, c, p.get('lichen', '#7C8C88'))
    c, mf = moss_layer(nb, c, nb.geo('Position'), p.get('moss', 0.3), p.get('moss_hex', '#2E5A4A'))
    c = ao_dirt(nb, c, 0.8, 0.6)
    c = grime_bottom(nb, c, 0.0, 0.6, '#1A1424', 0.5)
    h = nb.m('ADD', nb.m('MULTIPLY', crack, 0.45), nb.m('MULTIPLY', lum(nb, hgt), 0.55))
    return c, h


def r_stone(nb, p):
    """Piedra: foto de acantilado (estratos) + roca con líquenes en proyección triplanar,
    regradadas a piedra lunar; grietas, motas, musgo arriba y AO."""
    base = p['color']
    P = nb.geo('Position')
    sc = p.get('scale', 0.8)                           # repeticiones por metro
    Pm = nb.vmul(P, (sc, sc, sc))
    cliff = ph_img(nb, 'acantilado_albedo.jpg', Pm, proj='BOX', blend=0.35)
    lrock = ph_img(nb, 'roca_albedo.jpg', nb.vmul(P, (sc * 1.7, sc * 1.7, sc * 1.7)), proj='BOX', blend=0.35)
    cliffh = ph_img(nb, 'acantilado_height.jpg', Pm, non_color=True, proj='BOX', blend=0.35)
    d1 = lum(nb, cliff.outputs['Color'])
    d2 = lum(nb, lrock.outputs['Color'])
    fine = nb.noise(P, 30.0, 6.0, 0.7)
    detail = nb.m('ADD', nb.m('ADD', nb.m('MULTIPLY', d1, 0.55), nb.m('MULTIPLY', d2, 0.3)), nb.m('MULTIPLY', fine, 0.15))
    edge = nb.vor(nb.vadd(P, nb.vmul(nb.node('ShaderNodeTexNoise', {'Vector': P, 'Scale': 1.5}).outputs['Color'], 0.25)),
                  p.get('cracks', 0.9), 'DISTANCE_TO_EDGE')
    crack = nb.rng(edge, 0.0, 0.03)
    blot = nb.noise(P, 1.2, 4.0, 0.55)
    c = nb.ramp(nb.rng(detail, 0.12, 0.36, interp='LINEAR'), [(0.0, shade(base, 0.45)), (0.35, shade(base, 0.85)),
                                                            (0.7, shade(base, 1.1)), (1.0, shade(base, 1.45))])
    c = nb.mix(nb.rng(blot, 0.35, 0.75, 0.0, 0.5), c, mixh(base, '#2C2A46', 0.55))
    # líquenes claros de la foto
    lichen = nb.rng(d2, 0.35, 0.55, 0.0, 0.5)
    c = nb.mix(lichen, c, p.get('lichen', '#8C99A8'))
    c = nb.mix(nb.m('SUBTRACT', 1.0, crack), c, '#100C1C')
    c, mf = moss_layer(nb, c, P, p.get('moss', 0.35), p.get('moss_hex', '#2B5E4E'), 0.4, 1.2)
    c = ao_dirt(nb, c, 0.7, 0.55)
    h = nb.m('ADD', nb.m('MULTIPLY', crack, 0.4), nb.m('MULTIPLY', lum(nb, cliffh.outputs['Color']), 0.6))
    return c, h


def r_moss(nb, p):
    P = nb.geo('Position')
    c, fuzz = moss_color(nb, P, p.get('moss_hex', p['color']))
    c = ao_dirt(nb, c, 0.4, 0.5)
    return c, fuzz


def r_foliage(nb, p):
    """Masa de hojas: cada celda de Voronoi es una hoja con su tono (petróleo, verde azulado, violeta)."""
    base = p['color']
    P = nb.geo('Position')
    Pd = nb.vadd(P, nb.vmul(nb.node('ShaderNodeTexNoise', {'Vector': P, 'Scale': 2.0}).outputs['Color'], 0.3))
    cell_c = nb.vor(Pd, p.get('leaf', 7.0), 'F1', out='Color')
    cell_d = nb.vor(Pd, p.get('leaf', 7.0), 'F1')
    hue = nb.sep(cell_c)[0]
    c = nb.ramp(hue, [(0.0, shade(base, 0.7)), (0.35, base), (0.6, mixh(base, '#3B2F66', 0.55)),
                      (0.8, mixh(base, '#2F7A78', 0.35)), (1.0, shade(base, 1.25))])
    c = nb.mix(nb.rng(cell_d, 0.15, 0.55, 0.0, 0.55), c, shade(base, 0.45))
    top = nb.rng(nb.nz(), 0.2, 1.0, 0.0, 0.35)
    c = nb.mix(top, c, mixh(base, '#9FC4FF', 0.25))
    c = ao_dirt(nb, c, 1.2, 0.75, '#08061A')
    h = nb.m('SUBTRACT', 1.0, cell_d)
    return c, h


def r_grass(nb, p):
    """Hierba/hojas pequeñas: degradado de base oscura a punta clara + vetas."""
    base = p['color']
    z = nb.sep(nb.geo('Position'))[2]
    g = nb.rng(z, 0.0, p.get('h', 0.6))
    F = nb.flow()
    streak = nb.noise(nb.vmul(F, (30.0, 30.0, 2.0)), 3.0, 4.0, 0.5)
    c = nb.ramp(g, [(0.0, shade(base, 0.45)), (0.6, base), (1.0, shade(base, 1.35))])
    c = nb.mix(nb.rng(streak, 0.3, 0.8, 0.0, 0.3), c, shade(base, 0.7))
    return c, streak


def r_petal(nb, p):
    base = p['color']
    P = nb.geo('Position')
    n = nb.noise(P, 40.0, 3.0, 0.5)
    c = nb.mix(nb.rng(n, 0.3, 0.8, 0.0, 0.4), base, shade(base, 1.35))
    return c, n


def r_cap(nb, p):
    """Sombrero: moteado suave, estrías radiales finas, centro más oscuro, borde más claro."""
    base = p['color']
    F = nb.flow()
    x, y, z = nb.sep(F)
    H = p.get('H', 2.0)
    zg = nb.rng(z, 0.0, H)
    ang = nb.m('ARCTAN2', y, x)
    rad = nb.m('SINE', nb.m('MULTIPLY', ang, p.get('streaks', 90.0)))
    mott = nb.noise(F, p.get('mott', 0.9), 6.0, 0.6)
    fine = nb.noise(F, 9.0, 5.0, 0.6)
    c = nb.ramp(zg, [(0.0, shade(base, 1.12)), (0.55, base), (1.0, shade(base, 0.62))])
    c = nb.mix(nb.rng(mott, 0.35, 0.75, 0.0, 0.45), c, shade(base, 0.7))
    c = nb.mix(nb.rng(fine, 0.45, 0.8, 0.0, 0.25), c, shade(base, 1.25))
    c = nb.mix(nb.m('MULTIPLY', nb.rng(rad, 0.6, 1.0), 0.18), c, shade(base, 0.75))
    c = ao_dirt(nb, c, 0.4, 0.4)
    h = nb.m('ADD', nb.m('MULTIPLY', fine, 0.6), nb.m('MULTIPLY', rad, 0.08))
    return c, h


def r_stem(nb, p):
    """Pie fibroso: estrías a lo largo, escamas finas y base sucia."""
    base = p['color']
    F = nb.flow()
    fib = nb.noise(nb.vmul(F, (11.0, 11.0, 0.55)), 3.0, 8.0, 0.65, 0.3)
    sc = nb.vor(nb.vmul(F, (3.0, 3.0, 1.2)), 4.0, 'F1')
    c = nb.ramp(fib, [(0.25, shade(base, 0.72)), (0.55, base), (0.85, shade(base, 1.15))])
    c = nb.mix(nb.rng(sc, 0.0, 0.25, 0.3, 0.0), c, shade(base, 0.8))
    c = grime_bottom(nb, c, 0.0, p.get('dirt_h', 1.2), mixh(base, '#2A2030', 0.75), 0.75)
    c = ao_dirt(nb, c, 0.5, 0.5)
    h = nb.m('ADD', nb.m('MULTIPLY', fib, 0.8), nb.m('MULTIPLY', sc, 0.2))
    return c, h


def r_gills(nb, p):
    """Láminas: líneas radiales finas, más oscuras junto al pie."""
    base = p['color']
    F = nb.flow()
    x, y, z = nb.sep(F)
    ang = nb.m('ARCTAN2', y, x)
    lines = nb.m('SINE', nb.m('MULTIPLY', ang, p.get('lines', 120.0)))
    lines = nb.rng(lines, -0.2, 1.0)
    r = nb.node('ShaderNodeVectorMath', {0: nb.node('ShaderNodeCombineXYZ', {'X': x, 'Y': y}).outputs[0]},
                operation='LENGTH').outputs['Value']
    c = nb.mix(nb.m('MULTIPLY', lines, 0.65), base, shade(base, 0.45))
    c = nb.mix(nb.rng(r, p.get('R', 3.0) * 0.6, p.get('R', 3.0) * 0.15, 0.0, 0.5), c, shade(base, 0.5))
    c = ao_dirt(nb, c, 0.6, 0.55)
    return c, lines


def r_glowgills(nb, p):
    """Láminas brillantes: color de emisión con líneas (se usa para el color base del glow)."""
    return r_gills(nb, p)


def r_wood(nb, p):
    """Madera: veta a lo largo del eje X local, nudos, bordes gastados, algo de musgo."""
    base = p['color']
    F = nb.flow()
    Fw = nb.vadd(F, nb.vmul(nb.node('ShaderNodeTexNoise', {'Vector': F, 'Scale': 1.2}).outputs['Color'], 0.15))
    ax = p.get('axis', 'X')
    sc = {'X': (0.35, 9.0, 9.0), 'Y': (9.0, 0.35, 9.0), 'Z': (9.0, 9.0, 0.35)}[ax]
    grain = nb.noise(nb.vmul(Fw, sc), 3.0, 6.0, 0.6, 0.2)
    rings = nb.wave(nb.vmul(Fw, (sc[0] * 0.25, sc[1] * 0.25, sc[2] * 0.25)), 1.5, 6.0, 2.0,
                    {'X': 'Y', 'Y': 'X', 'Z': 'X'}[ax])
    knots = nb.rng(nb.vor(nb.vmul(F, (sc[0] * 0.3 + 0.3, sc[1] * 0.3 + 0.3, sc[2] * 0.3 + 0.3)), 2.0, 'F1'), 0.08, 0.0)
    c = nb.ramp(grain, [(0.2, shade(base, 0.6)), (0.55, base), (0.85, shade(base, 1.2))])
    c = nb.mix(nb.m('MULTIPLY', rings, 0.35), c, shade(base, 0.7))
    c = nb.mix(knots, c, shade(base, 0.35))
    c, mf = moss_layer(nb, c, nb.geo('Position'), p.get('moss', 0.0), p.get('moss_hex', '#2E5A4A'), 0.4, 2.0)
    c = ao_dirt(nb, c, 0.25, 0.6)
    h = nb.m('ADD', nb.m('MULTIPLY', grain, 0.7), nb.m('MULTIPLY', rings, 0.3))
    return c, h


def r_metal(nb, p):
    base = p['color']
    P = nb.geo('Position')
    n = nb.noise(P, 6.0, 6.0, 0.6)
    rust = nb.noise(P, 3.0, 8.0, 0.7)
    c = nb.mix(nb.rng(n, 0.3, 0.8, 0.0, 0.4), base, shade(base, 1.35))
    c = nb.mix(nb.rng(rust, 0.55, 0.7, 0.0, p.get('rust', 0.6)), c, '#5A3328')
    c = ao_dirt(nb, c, 0.3, 0.6)
    return c, nb.m('MULTIPLY', rust, 0.5)


def r_cloth(nb, p):
    base = p['color']
    P = nb.geo('Position')
    w1 = nb.wave(P, 60.0, 0.5, 0.0, 'X')
    w2 = nb.wave(P, 60.0, 0.5, 0.0, 'Y')
    n = nb.noise(P, 4.0, 4.0, 0.5)
    c = nb.mix(nb.rng(n, 0.3, 0.7, 0.0, 0.4), base, shade(base, 0.7))
    c = nb.mix(nb.m('MULTIPLY', nb.m('MULTIPLY', w1, w2), 0.3), c, shade(base, 1.2))
    c = ao_dirt(nb, c, 0.3, 0.5)
    return c, nb.m('ADD', w1, w2)


def r_wax(nb, p):
    """Cera / hueso: liso, translúcido de aspecto, con regueros verticales."""
    base = p['color']
    F = nb.flow()
    drip = nb.noise(nb.vmul(F, (14.0, 14.0, 0.8)), 2.0, 3.0, 0.5)
    n = nb.noise(F, 8.0, 4.0, 0.5)
    c = nb.ramp(drip, [(0.3, shade(base, 0.85)), (0.6, base), (0.9, shade(base, 1.12))])
    c = nb.mix(nb.rng(n, 0.4, 0.8, 0.0, 0.2), c, shade(base, 0.8))
    c = ao_dirt(nb, c, 0.2, 0.45)
    return c, nb.m('MULTIPLY', drip, 0.5)


def r_plain(nb, p):
    base = p['color']
    P = nb.geo('Position')
    n = nb.noise(P, 5.0, 5.0, 0.6)
    c = nb.mix(nb.rng(n, 0.3, 0.8, 0.0, 0.35), base, shade(base, 0.75))
    c = ao_dirt(nb, c, 0.4, 0.5)
    return c, n


RECIPES = {
    'bark': r_bark, 'stone': r_stone, 'moss': r_moss, 'foliage': r_foliage, 'grass': r_grass,
    'petal': r_petal, 'cap': r_cap, 'stem': r_stem, 'gills': r_gills, 'wood': r_wood,
    'metal': r_metal, 'cloth': r_cloth, 'wax': r_wax, 'plain': r_plain,
}

DEFAULT_RECIPE = {
    'bark': 'bark', 'stone': 'stone', 'plant': 'foliage', 'wood': 'wood', 'metal': 'metal',
    'metal_dark': 'metal', 'leather': 'cloth', 'cloth_main': 'cloth', 'cloth_alt': 'cloth',
    'cloth_trim': 'cloth', 'mushroom_cap': 'cap', 'mushroom_stem': 'stem', 'bone': 'wax',
    'hair': 'plain', 'skin': 'plain', 'eye': 'plain',
}


def recipe_of(m):
    if m is None:
        return None
    r = m.get('recipe')
    if r:
        return None if r == 'keep' else r
    role = m.name.split('.')[0]
    if role.startswith('glow_') or role in ('crystal', 'glitter'):
        return None
    return DEFAULT_RECIPE.get(role, 'plain')


# ---------------------------------------------------------------------------
# horneado
# ---------------------------------------------------------------------------

def _principled(nt):
    for n in nt.nodes:
        if n.bl_idname == 'ShaderNodeBsdfPrincipled':
            return n
    return None


def _setup_proc(m, img_c, img_n):
    nt = m.node_tree
    nb = NB(nt)
    p = {'color': m.get('base_hex', '#808080')}
    p.update(json.loads(m.get('tex', '{}')))
    c, h = RECIPES[recipe_of(m)](nb, p)
    b = _principled(nt)
    bump = nb.node('ShaderNodeBump', {'Strength': p.get('bump', 0.6), 'Distance': p.get('bump_d', 0.03), 'Height': h})
    nc = nt.nodes.new('ShaderNodeTexImage'); nc.image = img_c
    nn = nt.nodes.new('ShaderNodeTexImage'); nn.image = img_n
    nc['sock'] = 0
    m['_c'] = c.node.name + '|' + c.identifier
    m['_n'] = bump.name
    return nc, nn


def _connect(m, which):
    """which='color' conecta solo el color; 'normal' solo el relieve (hornea más rápido)."""
    nt = m.node_tree
    b = _principled(nt)
    for l in list(b.inputs['Base Color'].links) + list(b.inputs['Normal'].links):
        nt.links.remove(l)
    if which == 'color':
        nn, ident = m['_c'].split('|')
        sock = next(o for o in nt.nodes[nn].outputs if o.identifier == ident)
        nt.links.new(sock, b.inputs['Base Color'])
    else:
        nt.links.new(nt.nodes[m['_n']].outputs['Normal'], b.inputs['Normal'])


def _finalize(m, img_c, img_n, use_normal=True):
    nt = m.node_tree
    b = _principled(nt)
    rough = b.inputs['Roughness'].default_value
    metal = b.inputs['Metallic'].default_value
    alpha = b.inputs['Alpha'].default_value
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new('ShaderNodeOutputMaterial'); out.location = (400, 0)
    b = nt.nodes.new('ShaderNodeBsdfPrincipled'); b.location = (100, 0)
    nt.links.new(b.outputs['BSDF'], out.inputs['Surface'])
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    b.inputs['Alpha'].default_value = alpha
    tc = nt.nodes.new('ShaderNodeTexImage'); tc.image = img_c; tc.location = (-400, 100)
    nt.links.new(tc.outputs['Color'], b.inputs['Base Color'])
    if use_normal:
        tn = nt.nodes.new('ShaderNodeTexImage'); tn.image = img_n; tn.location = (-400, -200)
        nm = nt.nodes.new('ShaderNodeNormalMap'); nm.location = (-150, -200)
        nm.inputs['Strength'].default_value = 1.0
        nt.links.new(tn.outputs['Color'], nm.inputs['Color'])
        nt.links.new(nm.outputs['Normal'], b.inputs['Normal'])


def _save_reload(img, path, non_color=False, quality=88):
    """Guarda la imagen horneada como JPEG SIN perfil ICC (el cargador libjpeg-turbo de Godot
    rechaza el que incrusta Blender) copiando los bytes a una imagen 'Non-Color', y la recarga
    empaquetada (el exportador glTF usa entonces los bytes tal cual)."""
    import numpy as np
    w, h = img.size
    px = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(px)
    tmp = bpy.data.images.new(img.name + '_tmp', w, h, alpha=False, is_data=True)
    tmp.colorspace_settings.name = 'Non-Color'
    tmp.pixels.foreach_set(px)
    tmp.file_format = 'JPEG'
    tmp.filepath_raw = path
    tmp.save(filepath=path, quality=quality)
    name = img.name
    bpy.data.images.remove(tmp)
    bpy.data.images.remove(img)
    im2 = bpy.data.images.load(path, check_existing=False)
    im2.name = name
    im2.colorspace_settings.name = 'Non-Color' if non_color else 'sRGB'
    im2.pack()
    return im2


def bake_scene(name, res=1024, samples=6, margin=None, normal=True):
    scene = bpy.context.scene
    objs = [o for o in scene.objects if o.type == 'MESH' and not o.name.endswith('colonly')
            and any(recipe_of(m) for m in o.data.materials)]
    if not objs:
        return 0.0
    import time
    t0 = time.time()
    mats = []
    for o in objs:
        for m in o.data.materials:
            if recipe_of(m) and m not in mats:
                mats.append(m)
    img_c = bpy.data.images.new(name + '_col', res, res, alpha=False)
    img_n = bpy.data.images.new(name + '_nrm', res, res, alpha=False, is_data=True)
    img_n.colorspace_settings.name = 'Non-Color'
    dummy = bpy.data.images.new('_dummy', 8, 8)
    nodes = {}
    for m in mats:
        nodes[m.name] = _setup_proc(m, img_c, img_n)
    extra = []
    for o in objs:
        for m in o.data.materials:
            if m is not None and not recipe_of(m) and m.name not in nodes:
                nd = m.node_tree.nodes.new('ShaderNodeTexImage'); nd.image = dummy
                m.node_tree.nodes.active = nd
                nodes[m.name] = (nd, nd)
                extra.append((m, nd))
    # UV: atlas compartido, solo caras horneables
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        me = o.data
        if not me.uv_layers:
            me.uv_layers.new(name='UVMap')
        bake_mask = [bool(recipe_of(me.materials[p.material_index])) for p in me.polygons]
        me.polygons.foreach_set('select', bake_mask)
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(58), island_margin=0.004, area_weight=0.0,
                             correct_aspect=True, scale_to_bounds=False)
    try:
        bpy.ops.uv.pack_islands(margin=0.004, rotate=True)
    except Exception:
        pass
    bpy.ops.object.mode_set(mode='OBJECT')
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = samples
    scene.render.threads_mode = 'FIXED'
    scene.render.threads = os.cpu_count() or 4
    try:
        scene.cycles.use_adaptive_sampling = False
        scene.render.use_persistent_data = True
    except Exception:
        pass
    try:
        scene.cycles.use_denoising = False
    except Exception:
        pass
    mg = margin if margin is not None else max(2, res // 128)
    for m in mats:
        _connect(m, 'color')
        m.node_tree.nodes.active = nodes[m.name][0]
    t1 = time.time()
    bpy.ops.object.bake(type='DIFFUSE', pass_filter={'COLOR'}, margin=mg, use_clear=True)
    t2 = time.time()
    if normal:
        for m in mats:
            _connect(m, 'normal')
            m.node_tree.nodes.active = nodes[m.name][1]
        bpy.ops.object.bake(type='NORMAL', normal_space='TANGENT', margin=mg, use_clear=True)
    t3 = time.time()
    print('[bake] uv+setup %.1fs color %.1fs normal %.1fs' % (t1 - t0, t2 - t1, t3 - t2), flush=True)
    tmp = tempfile.mkdtemp(prefix='envbake_')
    img_c = _save_reload(img_c, os.path.join(tmp, name + '_col.jpg'))
    img_n = _save_reload(img_n, os.path.join(tmp, name + '_nrm.jpg'), non_color=True, quality=92) if normal else None
    for m in mats:
        _finalize(m, img_c, img_n, normal)
    for m, nd in extra:
        m.node_tree.nodes.remove(nd)
    bpy.data.images.remove(dummy)
    scene.render.engine = 'BLENDER_EEVEE' if 'BLENDER_EEVEE' in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items] else scene.render.engine
    return time.time() - t0
