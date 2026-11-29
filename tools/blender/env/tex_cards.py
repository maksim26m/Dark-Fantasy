"""
tex_cards.py — Texturas RGBA (con alfa recortado) para TARJETAS de vegetación, generadas con numpy:
ramilletes de hojas, musgo colgante, frondas de helecho, briznas de hierba, pétalos...

Se escriben como PNG (codificador propio, sin ICC) en tools/blender/env/tex/ y se cargan en
Blender empaquetadas: el glb las lleva incrustadas. Material de tarjeta: `card_material()`
(Principled + Image Texture, alfa -> Math ROUND -> Alpha  => alphaMode MASK en glTF, 2 caras).
"""
import os
import math
import zlib
import struct
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
TEXDIR = os.path.join(HERE, 'tex')


# ---------------------------------------------------------------------------
# PNG mínimo
# ---------------------------------------------------------------------------

def write_png(path, rgba):
    h, w, _ = rgba.shape
    raw = b''.join(b'\x00' + rgba[y].tobytes() for y in range(h))

    def chunk(t, d):
        c = struct.pack('>I', len(d)) + t + d
        return c + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    png = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0))
    png += chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b'')
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb') as f:
        f.write(png)


def hexf(h):
    h = h.lstrip('#')
    return np.array([int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)], np.float32)


def _grid(n):
    y, x = np.mgrid[0:n, 0:n].astype(np.float32)
    # coordenadas en [0,1], v=0 abajo (como la UV de Blender)
    return (x + 0.5) / n, 1.0 - (y + 0.5) / n


def _vnoise(n, cells, rng):
    """Ruido de valor suave (para variaciones de color)."""
    g = rng.random((cells + 1, cells + 1)).astype(np.float32)
    u, v = _grid(n)
    gx, gy = u * cells, v * cells
    x0 = np.clip(gx.astype(int), 0, cells - 1); y0 = np.clip(gy.astype(int), 0, cells - 1)
    fx = gx - x0; fy = gy - y0
    fx = fx * fx * (3 - 2 * fx); fy = fy * fy * (3 - 2 * fy)
    a = g[y0, x0]; b = g[y0, x0 + 1]; c = g[y0 + 1, x0]; d = g[y0 + 1, x0 + 1]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def _fbm(n, rng, base=4, oct=4):
    s = np.zeros((n, n), np.float32); a = 1.0; tot = 0
    for o in range(oct):
        s += a * _vnoise(n, base * 2 ** o, rng); tot += a; a *= 0.5
    return s / tot


def _seg_dist(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    t = np.clip(((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy + 1e-9), 0, 1)
    return np.hypot(px - (ax + t * dx), py - (ay + t * dy)), t


class Canvas:
    def __init__(self, n):
        self.n = n
        self.rgb = np.zeros((n, n, 3), np.float32)
        self.a = np.zeros((n, n), np.float32)
        self.u, self.v = _grid(n)
        self.px = 1.0 / n

    def over(self, cov, col):
        """Pinta encima con cobertura cov (0..1) y color col (n,n,3) o (3,)."""
        cov = np.clip(cov, 0, 1)[..., None]
        self.rgb = self.rgb * (1 - cov) + col * cov
        self.a = np.maximum(self.a, cov[..., 0])

    def stroke(self, pts, w0, w1, col):
        """Trazo grueso (tallo/ramita) por una polilínea, de ancho w0 a w1 (en unidades UV)."""
        best = np.full((self.n, self.n), 9.0, np.float32)
        wid = np.zeros((self.n, self.n), np.float32)
        L = len(pts) - 1
        for i in range(L):
            d, t = _seg_dist(self.u, self.v, *pts[i], *pts[i + 1])
            w = w0 + (w1 - w0) * (i + t) / L
            m = d - w < best - wid
            best = np.where(m, d, best); wid = np.where(m, w, wid)
        cov = np.clip((wid - best) / self.px + 0.5, 0, 1)
        self.over(cov, col)

    def save(self, name):
        img = np.concatenate([np.clip(self.rgb, 0, 1), self.a[..., None]], axis=2)
        # sangrado de color en zonas transparentes (evita halos oscuros al filtrar)
        rgb = img[..., :3]
        mask = img[..., 3] > 0.02
        if mask.any():
            mean = rgb[mask].mean(axis=0)
            rgb[~mask] = mean
        out = (img * 255 + 0.5).astype(np.uint8)
        path = os.path.join(TEXDIR, name + '.png')
        write_png(path, out)
        return path


def leaf(cv, ox, oy, ang, length, width, col, rng, serr=0.0, vein=True, tip=0.8, droop=0.0):
    """Hoja lanceolada en (ox,oy) con ángulo ang; col = color base (3,)."""
    ca, sa = math.cos(ang), math.sin(ang)
    dx, dy = cv.u - ox, cv.v - oy
    lu = (dx * ca + dy * sa) / length                     # a lo largo 0..1
    lv = (-dx * sa + dy * ca)                             # de través
    lv = lv - droop * length * lu * lu                    # curvatura
    prof = np.clip(np.sin(np.clip(lu, 0, 1) * math.pi), 0, 1) ** tip * (lu > 0) * (lu < 1)
    prof = prof * (0.75 + 0.25 * np.clip(1.4 - lu, 0, 1))  # más ancha hacia la base
    if serr:
        prof *= 1.0 + serr * np.sin(lu * 46.0)
    half = width * 0.5 * prof
    cov = np.clip((half - np.abs(lv)) / cv.px + 0.5, 0, 1) * (half > 0)
    k = np.clip(lu, 0, 1)[..., None]
    c = col[None, None, :] * (0.55 + 0.6 * k)            # base oscura, punta clara
    edge = np.clip(np.abs(lv) / np.maximum(half, 1e-6), 0, 1)[..., None]
    c = c * (1.0 - 0.35 * edge ** 3)
    if vein:
        mid = np.clip(1.0 - np.abs(lv) / (cv.px * 1.6), 0, 1)[..., None] * (lu[..., None] < 0.92)
        c = c * (1 - mid) + (col * 1.6 + 0.05) * mid
        side = np.abs(np.sin((lu * 9.0 - np.abs(lv) / max(width, 1e-6) * 5.0) * math.pi))
        sv = (np.clip(1.0 - side / 0.12, 0, 1) * (edge[..., 0] < 0.8))[..., None] * 0.35
        c = c * (1 - sv) + (col * 1.4) * sv
    cv.over(cov, c)


def _twig_leaves(cv, rng, pal, base, ang0, L, leaves, length, width, serr, spread, droop, twig_col, w0):
    """Una ramita desde 'base' en dirección ang0 con hojas alternas."""
    pts = []
    bend = rng.uniform(-0.25, 0.25)
    for i in range(7):
        t = i / 6
        a = ang0 + bend * t
        if not pts:
            pts.append(base)
        else:
            px, py = pts[-1]
            pts.append((px + math.cos(a) * L / 6, py + math.sin(a) * L / 6))
    cv.stroke(pts, w0, w0 * 0.3, twig_col)
    for k in range(leaves):
        t = 0.15 + 0.85 * (k / max(1, leaves - 1))
        i = min(int(t * 6), 5); f = t * 6 - i
        ox = pts[i][0] * (1 - f) + pts[i + 1][0] * f
        oy = pts[i][1] * (1 - f) + pts[i + 1][1] * f
        dirx, diry = pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]
        a0 = math.atan2(diry, dirx)
        side = -1 if k % 2 else 1
        if k == leaves - 1:
            side = 0
        ang = a0 + side * spread * rng.uniform(0.6, 1.1)
        Ll = rng.uniform(*length) * (1.0 - 0.3 * t)
        W = rng.uniform(*width) * (1.0 - 0.2 * t)
        col = pal[rng.integers(len(pal))] * rng.uniform(0.8, 1.2)
        leaf(cv, ox, oy, ang, Ll, W, col, rng, serr=serr, droop=droop * side)


def leaf_spray(name, seed, palette, n=512, leaves=9, length=(0.2, 0.27), width=(0.075, 0.1),
               twig='#2A2233', serr=0.0, spread=1.0, droop=0.06, twigs=3):
    """Ramillete: ramita central y ramitas laterales en abanico, con hojas alternas.
    La base está abajo en el centro (v=0), las puntas arriba: así se orienta en la tarjeta."""
    rng = np.random.default_rng(seed)
    cv = Canvas(n)
    pal = [hexf(p) for p in palette]
    tc = hexf(twig)
    angs = [math.pi / 2] + [math.pi / 2 + s * rng.uniform(0.45, 0.75) for s in (-1, 1)][:twigs - 1]
    for k, a in enumerate(angs):
        base = (0.5, 0.03) if k == 0 else (0.5 + 0.02 * math.cos(a), 0.18 + rng.uniform(0, 0.1))
        L = 0.9 if k == 0 else rng.uniform(0.55, 0.7)
        _twig_leaves(cv, rng, pal, base, a, L, leaves if k == 0 else leaves - 2, length, width, serr,
                     spread, droop, tc, 0.011 if k == 0 else 0.007)
    nz = _fbm(n, rng, 3, 3)[..., None]
    cv.rgb *= 0.85 + 0.3 * nz
    return cv.save(name)


def hanging_moss(name, seed, col='#4A5E52', n=512, strands=46):
    """Musgo colgante (barba de viejo): hebras que caen desde arriba, finas y ramificadas."""
    rng = np.random.default_rng(seed)
    cv = Canvas(n)
    c0 = hexf(col)
    for s in range(strands):
        x = rng.uniform(0.08, 0.92)
        L = rng.uniform(0.35, 0.98)
        pts = []
        sw = rng.uniform(-0.05, 0.05)
        for i in range(10):
            t = i / 9
            pts.append((x + sw * t * t + 0.012 * math.sin(t * 13 + s), 0.99 - L * t))
        w = rng.uniform(0.004, 0.011)
        cc = c0 * rng.uniform(0.6, 1.35)
        cv.stroke(pts, w, w * 0.25, cc)
        # hebrillas laterales
        for b in range(rng.integers(2, 5)):
            t = rng.uniform(0.2, 0.8)
            i = int(t * 9)
            ox, oy = pts[i]
            dx = rng.choice([-1, 1]) * rng.uniform(0.02, 0.06)
            cv.stroke([(ox, oy), (ox + dx * 0.5, oy - 0.05), (ox + dx, oy - rng.uniform(0.08, 0.2))],
                      w * 0.6, w * 0.15, cc * 0.9)
    return cv.save(name)


def fern_frond(name, seed, col='#2C5A50', n=512, pinnae=16):
    """Fronda de helecho: raquis curvo con pinnas dentadas a ambos lados."""
    rng = np.random.default_rng(seed)
    cv = Canvas(n)
    c0 = hexf(col)
    pts = [(0.5 + 0.04 * math.sin(t / 8 * math.pi), 0.02 + 0.95 * t / 8) for t in range(9)]
    cv.stroke(pts, 0.008, 0.003, c0 * 0.6)
    for k in range(pinnae):
        t = 0.08 + 0.88 * k / (pinnae - 1)
        i = min(int(t * 8), 7); f = t * 8 - i
        ox = pts[i][0] * (1 - f) + pts[i + 1][0] * f
        oy = pts[i][1] * (1 - f) + pts[i + 1][1] * f
        L = 0.36 * math.sin(math.pi * (0.15 + 0.85 * (1 - t))) * (1 - 0.6 * t) + 0.03
        for side in (-1, 1):
            ang = math.pi / 2 + side * (1.25 - 0.3 * t)
            cc = c0 * rng.uniform(0.85, 1.15)
            leaf(cv, ox, oy, ang, L, L * 0.28, cc, rng, serr=0.22, vein=True, tip=0.6, droop=0.15 * side)
    return cv.save(name)


def needle_spray(name, seed, palette, n=512, density=70, twig='#2A2030'):
    """Rama de pino: ramita con ramitas laterales cubiertas de agujas finas."""
    rng = np.random.default_rng(seed)
    cv = Canvas(n)
    pal = [hexf(p) for p in palette]
    tc = hexf(twig)
    branches = [((0.5, 0.02), math.pi / 2, 0.95, 0.010)]
    for s_ in range(6):
        t = 0.2 + 0.12 * s_
        side = -1 if s_ % 2 else 1
        branches.append(((0.5 + 0.01 * side, 0.02 + 0.93 * t), math.pi / 2 + side * rng.uniform(0.6, 0.9),
                         0.42 * (1 - 0.5 * t), 0.005))
    for (bx, by), ang, L, w in branches:
        pts = [(bx, by)]
        for i in range(1, 6):
            a = ang + 0.08 * i * rng.uniform(-1, 1)
            px, py = pts[-1]
            pts.append((px + math.cos(a) * L / 5, py + math.sin(a) * L / 5))
        cv.stroke(pts, w, w * 0.4, tc)
        for k in range(int(density * L)):
            t = rng.uniform(0.05, 1.0)
            i = min(int(t * 5), 4); f = t * 5 - i
            ox = pts[i][0] * (1 - f) + pts[i + 1][0] * f
            oy = pts[i][1] * (1 - f) + pts[i + 1][1] * f
            a0 = math.atan2(pts[i + 1][1] - pts[i][1], pts[i + 1][0] - pts[i][0])
            side = rng.choice([-1, 1])
            na = a0 + side * rng.uniform(0.35, 0.8)
            nl = rng.uniform(0.05, 0.09) * (1.0 - 0.3 * t)
            c = pal[rng.integers(len(pal))] * rng.uniform(0.75, 1.25)
            cv.stroke([(ox, oy), (ox + math.cos(na) * nl, oy + math.sin(na) * nl)], 0.0035, 0.0012, c)
    nz = _fbm(n, rng, 3, 3)[..., None]
    cv.rgb *= 0.85 + 0.3 * nz
    return cv.save(name)


def grass_tuft(name, seed, palette, n=512, blades=26, tip_hex=None):
    """Mechón de briznas finas y curvas (para tarjetas de hierba/juncos)."""
    rng = np.random.default_rng(seed)
    cv = Canvas(n)
    pal = [hexf(p) for p in palette]
    for b in range(blades):
        x0 = rng.uniform(0.25, 0.75)
        L = rng.uniform(0.45, 0.97)
        lean = rng.uniform(-0.35, 0.35)
        pts = []
        for i in range(8):
            t = i / 7
            pts.append((x0 + lean * L * t * t, 0.0 + L * (t - 0.12 * abs(lean) * t * t)))
        w = rng.uniform(0.012, 0.024)
        c = pal[rng.integers(len(pal))] * rng.uniform(0.8, 1.2)
        # degradado base oscura -> punta clara: dos trazos
        cv.stroke(pts[:5], w, w * 0.6, c * 0.6)
        cv.stroke(pts[4:], w * 0.6, 0.001, c * 1.15)
    return cv.save(name)


# ---------------------------------------------------------------------------
# material de tarjeta (Blender)
# ---------------------------------------------------------------------------

def card_material(name, png_path, rough=0.6, emit=None, strength=1.0):
    import bpy
    m = bpy.data.materials.new(name)
    if m.node_tree is None:
        m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.bl_idname == 'ShaderNodeBsdfPrincipled')
    key = os.path.basename(png_path)
    im = bpy.data.images.get(key)
    if im is None:
        im = bpy.data.images.load(png_path, check_existing=False)
        im.name = key
        im.pack()
    tx = nt.nodes.new('ShaderNodeTexImage'); tx.image = im
    tx.location = (-500, 0)
    nt.links.new(tx.outputs['Color'], b.inputs['Base Color'])
    rnd = nt.nodes.new('ShaderNodeMath'); rnd.operation = 'ROUND'; rnd.location = (-250, -200)
    nt.links.new(tx.outputs['Alpha'], rnd.inputs[0])
    nt.links.new(rnd.outputs[0], b.inputs['Alpha'])
    b.inputs['Roughness'].default_value = rough
    if emit:
        h = emit.lstrip('#')
        c = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
        b.inputs['Emission Color'].default_value = (*[x ** 2.2 for x in c], 1.0)
        b.inputs['Emission Strength'].default_value = strength
    m.use_backface_culling = False
    for attr, val in (('surface_render_method', 'DITHERED'), ('blend_method', 'CLIP')):
        try:
            setattr(m, attr, val)
        except Exception:
            pass
    m['recipe'] = 'keep'
    m['base_hex'] = '#808080'
    return m
