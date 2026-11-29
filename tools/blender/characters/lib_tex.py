# -*- coding: utf-8 -*-
"""
lib_tex.py - Texturas horneadas para los personajes de DUERMEVELA.

  * UVs con smart_project (varios objetos comparten un atlas si se hornean juntos).
  * Cada material (por rol) recibe una receta procedural de nodos (tela con tramado, purpurina
    estrellada, bordado dorado, fieltro, mechones, piel, madera con veta, cuero con poros,
    metal gastado con oxido violaceo, parches y remiendos...).
  * Cycles (CPU, pocas muestras) hornea: color base (DIFFUSE/COLOR) x oclusion ambiental suave,
    y mapa normal tangente desde la malla de alta resolucion (pliegues, mechones) + relieve procedural.
  * Los materiales se reconstruyen como Principled con imagen en Base Color y Normal Map,
    conservando el nombre del rol. Los glow_*, eye y crystal se quedan con color plano.
"""
import bpy, math
import numpy as np


def _lin(h):
    h = h.lstrip('#')
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255.0
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return out


def _scale_col(c, f):
    return [min(1.0, x * f) for x in c]


class NB:
    """Ayudante para construir arboles de nodos de forma compacta."""

    def __init__(self, mat):
        self.nt = mat.node_tree
        self.N = self.nt.nodes
        self.Lk = self.nt.links
        self.x = -1400

    def n(self, typ, inputs=None, **props):
        nd = self.N.new(typ)
        nd.location = (self.x, len(self.N) * -40 % 800)
        self.x += 40
        for k, v in props.items():
            setattr(nd, k, v)
        for k, v in (inputs or {}).items():
            sock = nd.inputs[k]
            if hasattr(v, 'is_output') or (hasattr(v, 'node') and hasattr(v, 'links')):
                self.Lk.new(v, sock)
            else:
                sock.default_value = v
        return nd

    def link(self, a, b):
        self.Lk.new(a, b)

    def coord(self, scale=(1, 1, 1)):
        tc = self.n('ShaderNodeTexCoord')
        if scale == (1, 1, 1):
            return tc.outputs['Object']
        mp = self.n('ShaderNodeMapping', {'Vector': tc.outputs['Object'], 'Scale': scale})
        return mp.outputs['Vector']

    def noise(self, vec, scale, detail=3.0, rough=0.5, distort=0.0):
        return self.n('ShaderNodeTexNoise', {'Vector': vec, 'Scale': scale, 'Detail': detail,
                                             'Roughness': rough, 'Distortion': distort})

    def voronoi(self, vec, scale, feature='F1', metric='EUCLIDEAN', exponent=0.5, rnd=1.0):
        nd = self.n('ShaderNodeTexVoronoi', {'Vector': vec, 'Scale': scale}, feature=feature, distance=metric)
        if metric == 'MINKOWSKI':
            nd.inputs['Exponent'].default_value = exponent
        nd.inputs['Randomness'].default_value = rnd
        return nd

    def wave(self, vec, scale, kind='BANDS', direction='X', distort=0.0, detail=2.0, profile='SIN'):
        nd = self.n('ShaderNodeTexWave', {'Vector': vec, 'Scale': scale, 'Distortion': distort,
                                          'Detail': detail}, wave_type=kind, wave_profile=profile)
        if kind == 'BANDS':
            nd.bands_direction = direction
        else:
            nd.rings_direction = direction
        return nd

    def math(self, op, a, b=None, clamp=False):
        nd = self.n('ShaderNodeMath', operation=op, use_clamp=clamp)
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                nd.inputs[i].default_value = v
            else:
                self.Lk.new(v, nd.inputs[i])
        return nd.outputs[0]

    def ramp(self, fac, stops):
        """stops: lista de (pos, (r,g,b)) en lineal."""
        nd = self.n('ShaderNodeValToRGB')
        self.Lk.new(fac, nd.inputs['Fac'])
        el = nd.color_ramp.elements
        while len(el) > 2:
            el.remove(el[-1])
        for i, (p, c) in enumerate(stops):
            e = el[i] if i < 2 else el.new(p)
            e.position = p
            e.color = (*c, 1.0)
        return nd.outputs['Color']

    def mix(self, fac, a, b, blend='MIX'):
        nd = self.n('ShaderNodeMix', data_type='RGBA', blend_type=blend)
        for sock, v in ((nd.inputs[0], fac), (nd.inputs[6], a), (nd.inputs[7], b)):
            if isinstance(v, (int, float)):
                sock.default_value = v
            elif isinstance(v, (list, tuple)):
                sock.default_value = (*v[:3], 1.0)
            else:
                self.Lk.new(v, sock)
        return nd.outputs[2]

    def step(self, x, edge0, edge1):
        nd = self.n('ShaderNodeMapRange', interpolation_type='SMOOTHSTEP')
        self.Lk.new(x, nd.inputs['Value'])
        nd.inputs['From Min'].default_value = edge0
        nd.inputs['From Max'].default_value = edge1
        return nd.outputs['Result']


# ---------------------------------------------------------------------------
# Recetas: devuelven (color, altura) como sockets
# ---------------------------------------------------------------------------
def r_fabric(b, c, p):
    co = b.coord()
    big = b.noise(co, p.get('var_scale', 5.0), 4, 0.55)
    tone = b.ramp(big.outputs['Fac'], [(0.25, _scale_col(c, 0.78)), (0.75, _scale_col(c, 1.22))])
    ws = p.get('weave', 160.0)
    w1 = b.wave(co, ws, 'BANDS', 'X', 1.2, 1.0)
    w2 = b.wave(co, ws, 'BANDS', 'Z', 1.2, 1.0)
    weave = b.math('MULTIPLY', w1.outputs['Fac'], w2.outputs['Fac'])
    fine = b.noise(co, 160.0, 2, 0.6)
    h = b.math('ADD', b.math('MULTIPLY', weave, 0.35), b.math('MULTIPLY', fine.outputs['Fac'], 0.65))
    col = b.mix(b.math('MULTIPLY', weave, p.get('weave_amt', 0.1)), tone, _scale_col(c, 0.6))
    return col, h


def r_glitter(b, c, p):
    col, h = r_fabric(b, c, dict(p, weave=140.0))
    co = b.coord()
    s1 = b.voronoi(co, 9.0, 'F1', 'MINKOWSKI', 0.5)
    star1 = b.math('LESS_THAN', s1.outputs['Distance'], 0.11)
    s2 = b.voronoi(co, 34.0, 'F1', 'MINKOWSKI', 0.55)
    star2 = b.math('LESS_THAN', s2.outputs['Distance'], 0.13)
    gold = _lin('#ffe7a3'); lil = _lin('#c9bcff')
    col = b.mix(star2, col, lil)
    col = b.mix(star1, col, gold)
    h = b.math('ADD', h, b.math('MULTIPLY', b.math('ADD', star1, star2), 0.5))
    return col, h


def r_embroidery(b, c, p):
    co = b.coord()
    rings = b.wave(co, p.get('emb_scale', 28.0), 'RINGS', 'SPHERICAL', 7.0, 3.0)
    lines = b.step(rings.outputs['Fac'], 0.55, 0.75)
    big = b.noise(co, 8.0, 3, 0.5)
    tone = b.ramp(big.outputs['Fac'], [(0.3, _scale_col(c, 0.85)), (0.7, _scale_col(c, 1.15))])
    dark = _scale_col(c, p.get('emb_dark', 0.45))
    col = b.mix(lines, dark, tone)
    fine = b.noise(co, 220.0, 2)
    h = b.math('ADD', lines, b.math('MULTIPLY', fine.outputs['Fac'], 0.3))
    return col, h


def r_felt(b, c, p):
    co = b.coord()
    n1 = b.noise(co, 6.0, 4, 0.6)
    n2 = b.noise(co, 260.0, 8, 0.75)
    tone = b.ramp(n1.outputs['Fac'], [(0.3, _scale_col(c, 0.8)), (0.7, _scale_col(c, 1.15))])
    col = b.mix(b.math('MULTIPLY', n2.outputs['Fac'], 0.5), tone, _scale_col(c, 0.6))
    return col, n2.outputs['Fac']


def r_hair(b, c, p):
    co = b.coord()
    d = p.get('strand_dir', 'X')
    st = b.wave(co, p.get('strand_scale', 70.0), 'BANDS', d, 9.0, 2.0)
    n1 = b.noise(co, 9.0, 3)
    tone = b.ramp(n1.outputs['Fac'], [(0.3, _scale_col(c, 0.82)), (0.7, _scale_col(c, 1.08))])
    col = b.mix(b.math('MULTIPLY', st.outputs['Fac'], 0.45), tone, _scale_col(c, 0.55))
    return col, st.outputs['Fac']


def r_skin(b, c, p):
    co = b.coord()
    n1 = b.noise(co, 18.0, 4, 0.6)
    red = [min(1, c[0] * 1.12), c[1] * 0.85, c[2] * 0.85]
    col = b.ramp(n1.outputs['Fac'], [(0.35, _scale_col(c, 0.95)), (0.65, red)])
    n2 = b.noise(co, 300.0, 2)
    bl = list(p.get('blush', []))
    if bl:
        mask = None
        for i in range(0, len(bl), 4):
            x, y, z, r = bl[i:i + 4]
            vm = b.n('ShaderNodeVectorMath', operation='DISTANCE')
            b.link(co, vm.inputs[0]); vm.inputs[1].default_value = (x, y, z)
            m = b.math('SUBTRACT', 1.0, b.step(vm.outputs['Value'], r * 0.2, r * 1.25))
            mask = m if mask is None else b.math('MAXIMUM', mask, m)
        col = b.mix(b.math('MULTIPLY', mask, p.get('blush_amt', 0.75)), col, _lin(p.get('blush_color', '#e07a6a')))
        if p.get('freckles', 0):
            dots = b.voronoi(co, p.get('freckle_scale', 420.0), 'F1')
            dm = b.math('LESS_THAN', dots.outputs['Distance'], 0.22)
            col = b.mix(b.math('MULTIPLY', b.math('MULTIPLY', dm, mask), 0.55), col, _lin(p.get('freckle_color', '#8a4a32')))
    return col, b.math('MULTIPLY', n2.outputs['Fac'], 0.3)


def r_wood(b, c, p):
    st = p.get('grain_axis', 'Z')
    sc = {'Z': (35.0, 35.0, 2.0), 'X': (2.0, 35.0, 35.0), 'Y': (35.0, 2.0, 35.0)}[st]
    co = b.coord(sc)
    n1 = b.noise(co, 1.0, 6, 0.65, 0.6)
    col = b.ramp(n1.outputs['Fac'], [(0.3, _scale_col(c, 0.55)), (0.5, c), (0.72, _scale_col(c, 1.45))])
    co2 = b.coord()
    knots = b.noise(co2, 4.0, 2)
    col = b.mix(b.math('MULTIPLY', b.step(knots.outputs['Fac'], 0.62, 0.72), 0.5), col, _scale_col(c, 0.4))
    return col, n1.outputs['Fac']


def r_leather(b, c, p):
    co = b.coord()
    big = b.noise(co, 14.0, 4, 0.6)
    tone = b.ramp(big.outputs['Fac'], [(0.3, _scale_col(c, 0.75)), (0.7, _scale_col(c, 1.25))])
    pores = b.voronoi(co, 260.0, 'F1')
    pm = b.math('LESS_THAN', pores.outputs['Distance'], 0.22)
    col = b.mix(b.math('MULTIPLY', pm, 0.35), tone, _scale_col(c, 0.4))
    cr = b.noise(co, 60.0, 6, 0.7, 1.5)
    crease = b.step(cr.outputs['Fac'], 0.6, 0.68)
    col = b.mix(b.math('MULTIPLY', crease, 0.3), col, _scale_col(c, 1.5))
    h = b.math('SUBTRACT', b.math('MULTIPLY', big.outputs['Fac'], 0.4), b.math('MULTIPLY', pm, 0.5))
    return col, h


def r_metal(b, c, p):
    co = b.coord()
    big = b.noise(co, 7.0, 4, 0.6)
    tone = b.ramp(big.outputs['Fac'], [(0.3, _scale_col(c, 0.8)), (0.7, _scale_col(c, 1.15))])
    # aranazos: ruido muy estirado
    sc = b.coord((140.0, 140.0, 6.0))
    scr = b.noise(sc, 1.0, 2, 0.5)
    scratch = b.step(scr.outputs['Fac'], 0.66, 0.70)
    sc2 = b.coord((5.0, 150.0, 150.0))
    scr2 = b.noise(sc2, 1.0, 2, 0.5)
    scratch = b.math('MAXIMUM', scratch, b.step(scr2.outputs['Fac'], 0.68, 0.72))
    col = b.mix(b.math('MULTIPLY', scratch, 0.6), tone, _scale_col(c, 1.9))
    # filos gastados (convexidad)
    geo = b.n('ShaderNodeNewGeometry')
    edge = b.step(geo.outputs['Pointiness'], 0.52, 0.6)
    col = b.mix(b.math('MULTIPLY', edge, p.get('edge_wear', 0.7)), col, _scale_col(c, 2.2))
    if p.get('rust', 0.0) > 0:
        rn = b.noise(co, 5.0, 5, 0.7, 1.0)
        rm = b.step(rn.outputs['Fac'], 0.6, 0.72)
        rs = b.voronoi(co, 90.0, 'F1')
        speck = b.math('LESS_THAN', rs.outputs['Distance'], 0.25)
        rust = _lin(p.get('rust_color', '#5a3a72'))
        col = b.mix(b.math('MULTIPLY', rm, p['rust']), col, rust)
        col = b.mix(b.math('MULTIPLY', b.math('MULTIPLY', rm, speck), 0.6), col, _scale_col(rust, 0.5))
    h = b.math('SUBTRACT', b.math('MULTIPLY', big.outputs['Fac'], 0.2), scratch)
    return col, h


def r_patches(b, c, p):
    col, h = r_fabric(b, c, p)
    co = b.coord()
    vor = b.voronoi(co, p.get('patch_scale', 5.0), 'F1', 'CHEBYCHEV', rnd=0.8)
    pick = b.step(vor.outputs['Color'], 0.0, 1.0)  # color->valor
    sel = b.math('GREATER_THAN', b.n('ShaderNodeRGBToBW', {'Color': vor.outputs['Color']}).outputs[0],
                 p.get('patch_amount', 0.72))
    pc = _lin(p.get('patch_color', '#556b2f'))
    col = b.mix(sel, col, pc)
    edge = b.voronoi(co, p.get('patch_scale', 5.0), 'DISTANCE_TO_EDGE', 'CHEBYCHEV', rnd=0.8)
    near = b.math('LESS_THAN', edge.outputs['Distance'], 0.05)
    dash = b.wave(co, 160.0, 'BANDS', 'DIAGONAL', 0.0, 0.0)
    stitch = b.math('MULTIPLY', b.math('MULTIPLY', near, sel), b.math('GREATER_THAN', dash.outputs['Fac'], 0.5))
    col = b.mix(stitch, col, _lin(p.get('stitch_color', '#d8c890')))
    h = b.math('ADD', h, b.math('ADD', b.math('MULTIPLY', sel, 0.5), stitch))
    return col, h


def r_stripes(b, c, p):
    """Medias a rayas (bandas horizontales) con tejido de punto."""
    co = b.coord()
    w = b.wave(co, p.get('stripe_scale', 9.0), 'BANDS', 'Z', 0.0, 0.0, 'SAW')
    s = b.math('GREATER_THAN', w.outputs['Fac'], 0.5)
    c2 = _lin(p.get('stripe_color', '#1b1530'))
    col = b.mix(s, c, c2)
    knit = b.wave(co, 260.0, 'BANDS', 'Z', 2.0, 1.0)
    col = b.mix(b.math('MULTIPLY', knit.outputs['Fac'], 0.2), col, _scale_col(c, 0.5))
    return col, knit.outputs['Fac']


def r_plain(b, c, p):
    co = b.coord()
    n1 = b.noise(co, 10.0, 3)
    col = b.ramp(n1.outputs['Fac'], [(0.3, _scale_col(c, 0.88)), (0.7, _scale_col(c, 1.1))])
    return col, b.math('MULTIPLY', n1.outputs['Fac'], 0.2)


RECIPES = {'fabric': r_fabric, 'glitter': r_glitter, 'embroidery': r_embroidery, 'felt': r_felt, 'hair': r_hair,
           'skin': r_skin, 'wood': r_wood, 'leather': r_leather, 'metal': r_metal, 'patches': r_patches,
           'stripes': r_stripes, 'plain': r_plain}
ROLE_DEFAULT = {'cloth_main': 'fabric', 'cloth_alt': 'fabric', 'cloth_trim': 'embroidery', 'glitter': 'glitter',
                'hair': 'hair', 'skin': 'skin', 'wood': 'wood', 'bark': 'wood', 'leather': 'leather',
                'metal': 'metal', 'metal_dark': 'metal', 'bone': 'plain', 'stone': 'plain'}
FLAT_ROLES = ('glow', 'eye', 'crystal')


def role_of(m):
    return m.name.split('.')[0]


def is_flat(m):
    r = role_of(m)
    return any(r.startswith(f) for f in FLAT_ROLES)


def _params(m):
    return {k[3:]: m[k] for k in m.keys() if k.startswith('dv_')}


# ---------------------------------------------------------------------------
# UVs y horneado
# ---------------------------------------------------------------------------
def unwrap(objs, margin=0.004, angle=66.0):
    from lib_char import select_only
    select_only(objs, objs[0])
    for o in objs:
        if not o.data.uv_layers:
            o.data.uv_layers.new(name='UVMap')
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(angle), island_margin=margin, area_weight=0.0,
                             scale_to_bounds=False)
    try:
        bpy.ops.uv.pack_islands(margin=margin, rotate=True)
    except Exception as e:
        print('pack_islands:', e)
    bpy.ops.object.mode_set(mode='OBJECT')


def _setup_cycles(samples):
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = samples
    try:
        sc.cycles.use_denoising = False
    except Exception:
        pass
    sc.render.bake.margin = 6
    if sc.world is None:
        sc.world = bpy.data.worlds.new('World')
    sc.world.light_settings.distance = 0.1


def _build_proc(m, img):
    """Material procedural para hornear (color en Base Color, relieve en Normal) + nodo imagen activo."""
    m.use_nodes = True
    nt = m.node_tree
    for nd in list(nt.nodes):
        nt.nodes.remove(nd)
    b = NB(m)
    out = b.n('ShaderNodeOutputMaterial')
    bsdf = b.n('ShaderNodeBsdfPrincipled')
    b.link(bsdf.outputs[0], out.inputs['Surface'])
    p = _params(m)
    c = _lin(p.get('color', '#808080'))
    bsdf.inputs['Roughness'].default_value = p.get('rough', 0.6)
    if is_flat(m):
        bsdf.inputs['Base Color'].default_value = (*c, 1)
    else:
        rec = RECIPES[p.get('tex', ROLE_DEFAULT.get(role_of(m), 'plain'))]
        col, h = rec(b, c, p)
        b.link(col, bsdf.inputs['Base Color'])
        bump = b.n('ShaderNodeBump', {'Height': h, 'Strength': p.get('bump', 0.35), 'Distance': 0.002})
        b.link(bump.outputs['Normal'], bsdf.inputs['Normal'])
    im = b.n('ShaderNodeTexImage')
    im.image = img
    nt.nodes.active = im


def _final_mat(m, img_col, img_nor):
    nt = m.node_tree
    for nd in list(nt.nodes):
        nt.nodes.remove(nd)
    p = _params(m)
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
    nt.links.new(bsdf.outputs[0], out.inputs['Surface'])
    bsdf.inputs['Roughness'].default_value = p.get('rough', 0.6)
    bsdf.inputs['Metallic'].default_value = p.get('metal', 0.0)
    try:
        bsdf.inputs['Specular IOR Level'].default_value = p.get('spec', 0.5)
    except Exception:
        pass
    c = _lin(p.get('color', '#808080'))
    if p.get('emit'):
        bsdf.inputs['Emission Color'].default_value = (*_lin(p['emit']), 1)
        bsdf.inputs['Emission Strength'].default_value = p.get('strength', 0.0)
    if is_flat(m) or img_col is None:
        bsdf.inputs['Base Color'].default_value = (*c, 1)
        return
    it = nt.nodes.new('ShaderNodeTexImage'); it.image = img_col
    nt.links.new(it.outputs['Color'], bsdf.inputs['Base Color'])
    if img_nor is not None:
        itn = nt.nodes.new('ShaderNodeTexImage'); itn.image = img_nor
        itn.image.colorspace_settings.name = 'Non-Color'
        nm = nt.nodes.new('ShaderNodeNormalMap')
        nt.links.new(itn.outputs['Color'], nm.inputs['Color'])
        nt.links.new(nm.outputs['Normal'], bsdf.inputs['Normal'])


def _claim_materials(objs, suffix):
    """Duplica materiales ya horneados por otro objeto (cada atlas necesita su copia)."""
    for o in objs:
        for i, m in enumerate(o.data.materials):
            if m is None or is_flat(m):
                continue
            owner = m.get('dv_baked_by')
            if owner and owner != suffix:
                base = m.name.split('.')[0] if m.name.count('.') == 0 else m.name
                nm = '%s.%s' % (base, suffix)
                m2 = bpy.data.materials.get(nm) or m.copy()
                m2.name = nm
                m2['dv_baked_by'] = suffix
                o.data.materials[i] = m2
            else:
                m['dv_baked_by'] = suffix


def bake(objs, ident, size=1024, high=None, ao=0.45, normal=True, samples=6, extrusion=0.012,
         max_ray=0.03, bump=None):
    """Hornea color base (x AO) y normales para 'objs' en un atlas comun de size px."""
    from lib_char import select_only
    objs = [o for o in objs if o.type == 'MESH']
    _claim_materials(objs, ident)
    unwrap(objs)
    _setup_cycles(samples)
    img_c = bpy.data.images.new(ident + '_albedo', size, size, alpha=False)
    img_a = bpy.data.images.new(ident + '_ao', size, size, alpha=False, float_buffer=False)
    img_n = bpy.data.images.new(ident + '_normal', size, size, alpha=False)
    img_n.colorspace_settings.name = 'Non-Color'
    img_a.colorspace_settings.name = 'Non-Color'
    mats = []
    for o in objs:
        for m in o.data.materials:
            if m is not None and m not in mats:
                mats.append(m)
    hidden = []
    if high is not None:
        high.hide_render = True
    sc = bpy.context.scene
    # --- color base
    for m in mats:
        _build_proc(m, img_c)
    for i, o in enumerate(objs):
        select_only([o], o)
        bpy.ops.object.bake(type='DIFFUSE', pass_filter={'COLOR'}, use_clear=(i == 0), margin=6,
                            use_selected_to_active=False)
    # --- oclusion ambiental
    if ao > 0:
        for m in mats:
            m.node_tree.nodes.active.image = img_a
        sc.cycles.samples = max(samples, 16)
        for i, o in enumerate(objs):
            select_only([o], o)
            bpy.ops.object.bake(type='AO', use_clear=(i == 0), margin=6, use_selected_to_active=False)
        sc.cycles.samples = samples
        C = np.array(img_c.pixels[:], np.float32).reshape(-1, 4)
        A = np.array(img_a.pixels[:], np.float32).reshape(-1, 4)
        C[:, :3] *= (1.0 - ao) + ao * A[:, :1]
        img_c.pixels.foreach_set(C.ravel())
    # --- normales (desde la malla alta si existe)
    if normal:
        for m in mats:
            m.node_tree.nodes.active.image = img_n
        if high is not None:
            high.hide_render = False
            sc.render.bake.cage_extrusion = extrusion
            sc.render.bake.max_ray_distance = max_ray
        for i, o in enumerate(objs):
            if high is not None:
                select_only([high, o], o)
                bpy.ops.object.bake(type='NORMAL', normal_space='TANGENT', use_clear=(i == 0), margin=6,
                                    use_selected_to_active=True, cage_extrusion=extrusion,
                                    max_ray_distance=max_ray)
            else:
                select_only([o], o)
                bpy.ops.object.bake(type='NORMAL', normal_space='TANGENT', use_clear=(i == 0), margin=6,
                                    use_selected_to_active=False)
    for img in (img_c, img_n):
        img.pack()
    for m in mats:
        _final_mat(m, img_c, img_n if normal else None)
    bpy.data.images.remove(img_a)
    print('  [bake] %s: %d materiales, atlas %dpx' % (ident, len(mats), size))
    return img_c, img_n
