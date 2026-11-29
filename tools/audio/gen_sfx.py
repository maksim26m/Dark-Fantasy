"""
gen_sfx.py — Efectos de sonido de DUERMEVELA (mono, 44.1 kHz, Vorbis).

Uso:
  python3 tools/audio/gen_sfx.py            # todos
  python3 tools/audio/gen_sfx.py ui_ paso_  # solo los que empiezan por esos prefijos

Cada efecto es una receta registrada con @sfx(nombre, variantes, bucle). Las variantes
se exportan como nombre_1.ogg, nombre_2.ogg…; los bucles (_bucle) se construyen de
forma circular para que enlacen sin costura. La interfaz y los destellos están
afinados en la escala del juego (re mayor pentatónico, con el sol# lidio de adorno).
"""
from __future__ import annotations

import os
import sys
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import numpy as np  # noqa: E402

from synth import *  # noqa: E402,F403
from fxlib import *  # noqa: E402,F403
from motifs import NANA, MOTIVO  # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
OUT = os.path.join(ROOT, "assets", "audio", "sfx")

SFX = {}


def sfx(name, variants=1, loop=False):
    def deco(fn):
        SFX[name] = (fn, variants, loop)
        return fn
    return deco


def m2f(m):
    return float(mtof(note(m) if isinstance(m, str) else m))


def circ_room(x, rt=0.8, wet=0.25, seed=5):
    ir = make_ir(rt, 0.01, 0.45, seed=seed)
    return x * (1 - wet * 0.5) + mono(convolve(x, ir, circular=True)) * wet


def circ_phase(n, rate, var, rng):
    """Fase (ciclos) de un LFO de frecuencia variable con nº entero de ciclos en n."""
    r = rate * (1 + var * smooth_random(n, 1.5, rng, circular_len=n))
    total = r.sum() / SR
    r *= round(total) / total
    return np.cumsum(r) / SR


def loop_tone(f, n, ph=0.0):
    """Seno con nº entero de ciclos en n muestras (para bucles)."""
    L = n / SR
    fa = max(1, round(f * L)) / L
    return np.sin(TAU * fa * tvec(n) + ph)


# ============================================================================
# INTERFAZ (afinada: re mayor pentatónico)
# ============================================================================

@sfx("ui_mover", 3)
def ui_mover(rng, v):
    p = paper(0.075, rng, bright=0.25, density=0.4)
    tick = inst_marimba(m2f([81, 83, 86][v]), 0.08, 0.35, rng)
    y = mix((p, 0, 0.9), (tick, 0.004, 0.25))
    return room(lp(y, 6500), 0.35, 0.12)


@sfx("ui_pestana", 2)
def ui_pestana(rng, v):
    p = paper(0.12, rng, bright=0.35, density=0.6)
    pl = inst_harp(m2f(["F#5", "A5"][v]), 0.3, 0.45, rng, bright=0.4)
    y = mix((p, 0, 0.9), (pl, 0.01, 0.35))
    return room(lp(y, 7000), 0.4, 0.15)


@sfx("ui_confirmar")
def ui_confirmar(rng, v):
    seal = thud(115, 0.14, rng, drop=0.4, click=0.15) + lp(rng.standard_normal(ns(0.14)), 900) * env_exp(ns(0.14), 0.04) * 0.3
    b1 = inst_celesta(m2f("D6"), 0.4, 0.8, rng, bright=0.5)
    b2 = inst_bell_fm(m2f("A6"), 0.3, 0.5, rng, ratio=3.5, index=1.5, length=1.4)
    y = mix((seal, 0, 0.8), (b1, 0.025, 0.9), (b2, 0.03, 0.35))
    return room(y, 0.9, 0.25)


@sfx("ui_volver")
def ui_volver(rng, v):
    pg = paper(0.3, rng, bright=0.45, density=0.8)
    flap = thud(140, 0.08, rng, drop=0.2, click=0.0) * 0.3
    c = chime([("A5", 0.0, 0.6), ("F#5", 0.09, 0.5)], rng, inst_celesta, 0.6)
    y = mix((pg, 0, 0.8), (flap, 0.22), (c, 0.06, 0.6))
    return room(y, 0.7, 0.2)


@sfx("ui_abrir_grimorio")
def ui_abrir_grimorio(rng, v):
    cr = creak(0.28, rng, 38, 58, (300, 720, 1400), 0.4) * 0.25
    flap = whoosh(0.32, 600, 1800, rng, q=0.8, peak_pos=0.4) * 0.7
    pg = paper(0.35, rng, 0.4, 0.8) * 0.5
    c = chime([("D5", 0.0), ("F#5", 0.07), ("A5", 0.14), ("D6", 0.21), ("E6", 0.28, 0.8)], rng, inst_celesta, 0.65)
    gl = sparkle(0.3, rng, 4, 7, 0.3, vel=(0.2, 0.4), up=True)
    y = mix((cr, 0), (flap, 0.12), (pg, 0.15), (c, 0.22), (gl, 0.55, 0.4))
    return room(y, 1.3, 0.3)


@sfx("ui_cerrar")
def ui_cerrar(rng, v):
    th = thud(95, 0.2, rng, drop=0.4, click=0.25)
    puff = whoosh(0.15, 900, 400, rng, q=0.7, peak_pos=0.2) * 0.5
    c = chime([("D6", 0.0, 0.7), ("A5", 0.07, 0.6), ("F#5", 0.14, 0.5)], rng, inst_celesta, 0.5)
    y = mix((puff, 0), (th, 0.04), (c, 0.07, 0.6))
    return room(y, 0.8, 0.22)


@sfx("ui_error")
def ui_error(rng, v):
    def tok(m, vel):
        n = ns(0.3)
        y = modal(m2f(m), [(1.0, 1.0, 0.16), (3.93, 0.12, 0.04), (9.2, 0.03, 0.015)], n, rng, attack=0.002)
        y += noise_burst(n, 900, 1.2, 0.01, rng) * 0.15  # mazo de fieltro
        return lp(y, 1800) * vel
    p = paper(0.06, rng, 0.2, 0.3) * 0.2
    y = mix((tok("B3", 1.0), 0), (tok("A3", 0.85), 0.12), (p, 0))
    return room(y, 0.5, 0.12)


# ============================================================================
# PASOS
# ============================================================================

@sfx("paso_hierba", 4)
def paso_hierba(rng, v):
    heel = thud(rng.uniform(70, 95), 0.1, rng, drop=0.3, click=0) * 0.35
    cr = grains(0.15, int(rng.integers(40, 70)), rng, rng.uniform(2500, 4000), 0.6, (0.0005, 0.003), 1.6)
    sw = whoosh(0.12, 2500, 5000, rng, q=0.6, peak_pos=0.2) * 0.25
    return room(lp(mix(heel, cr, sw), 8000), 0.3, 0.07)


@sfx("paso_piedra", 4)
def paso_piedra(rng, v):
    n = ns(0.15)
    cl = noise_burst(n, rng.uniform(1800, 2600), 1.2, 0.006, rng) * 0.8
    th = thud(rng.uniform(100, 130), 0.12, rng, drop=0.4, click=0.2) * 0.5
    gr = grains(0.07, 10, rng, 3500, 0.8, (0.0005, 0.002)) * 0.3
    return room(lp(mix(cl, th, gr), 7500), 0.35, 0.1)


@sfx("paso_madera", 4)
def paso_madera(rng, v):
    k = wood_knock(rng.uniform(160, 240), rng, 0.22, bright=0.4)
    th = thud(90, 0.12, rng, drop=0.3, click=0) * 0.4
    y = mix((k, 0, 0.8), (th, 0))
    if v % 2:
        y = mix(y, (creak(0.12, rng, 60, 80, (500, 1100, 2000), 0.3) * 0.12, 0.03))
    return room(y, 0.4, 0.12)


@sfx("paso_agua", 4)
def paso_agua(rng, v):
    s = splash(0.35, rng, rng.uniform(0.4, 0.6))
    th = thud(70, 0.12, rng, drop=0.2, click=0) * 0.3
    return room(mix(s, th), 0.4, 0.1)


@sfx("paso_metal", 4)
def paso_metal(rng, v):
    th = thud(rng.uniform(58, 70), 0.32, rng, drop=0.5, click=0.2) * 0.9
    mt = metal(rng.uniform(380, 520), rng, 0.6, bright=0.3, damp=0.5) * 0.35
    ch = chain_jingle(0.25, rng, 18) * 0.25
    return room(mix((th, 0), (mt, 0.005), (ch, 0.01)), 0.5, 0.12)


@sfx("paso_gnomo", 4)
def paso_gnomo(rng, v):
    th = thud(rng.uniform(170, 210), 0.06, rng, drop=0.3, click=0.15) * 0.5
    gr = grains(0.05, 12, rng, 4000, 0.8, (0.0005, 0.002)) * 0.35
    return room(mix(th, gr), 0.3, 0.08)


# ============================================================================
# MOVIMIENTO
# ============================================================================

@sfx("salto", 2)
def salto(rng, v):
    w = whoosh(0.28, 500, 1800, rng, q=1.0, peak_pos=0.4)
    cl = grains(0.2, 25, rng, 1200, 0.7, (0.002, 0.008)) * 0.3
    return room(mix(w, cl), 0.3, 0.08)


@sfx("aterrizaje", 3)
def aterrizaje(rng, v):
    th = thud(rng.uniform(65, 85), 0.3, rng, drop=0.5, click=0.25)
    n = ns(0.3)
    dust = lp(rng.standard_normal(n), 1500) * env_exp(n, 0.14, 0.004) * 0.5
    cr = grains(0.12, 25, rng, 3000, 0.6) * 0.3
    return room(mix(th, dust, cr), 0.35, 0.1)


@sfx("planeo_bucle", loop=True)
def planeo_bucle(rng, v):
    n = ns(4.0)
    w = wind(n, rng, base=900, spread=0.6, gust_rate=0.5, whistle=0.03)
    ph = circ_phase(n, 11.0, 0.25, rng)
    am = (0.5 + 0.5 * np.sin(TAU * ph)) ** 3
    am *= 0.6 + 0.4 * smooth_random(n, 2.0, rng, circular_len=n)
    cloth = band_noise(n, 1100, 1.2, rng) * am
    return w * 0.7 + cloth * 0.5


@sfx("escoba_bucle", loop=True)
def escoba_bucle(rng, v):
    n = ns(3.0)
    t = tvec(n)
    hum = (loop_tone(146.8, n) + 0.6 * loop_tone(220.7, n, 1.0) + 0.4 * loop_tone(293.0, n, 2.0)
           + 0.35 * loop_tone(147.8, n, 0.5))
    hum *= 0.8 + 0.2 * np.sin(TAU * round(0.7 * 3) / 3 * t)
    sh = sum(loop_tone(f, n, rng.uniform(0, TAU)) for f in (2349, 2960, 3520)) / 3
    sh *= (0.5 + 0.5 * np.sin(TAU * circ_phase(n, 7.0, 0.3, rng))) ** 2
    air = band_noise(n, 1800, 2.0, rng) * (0.7 + 0.3 * np.sin(TAU * 1 / 3 * t))
    y = hum * 0.5 + sh * 0.12 + air * 0.25
    return circ_room(circ_lp(y, 6000), 0.9, 0.3)


@sfx("esquiva", 3)
def esquiva(rng, v):
    w = whoosh(0.22, rng.uniform(1900, 2500), 500, rng, q=1.3, peak_pos=0.35)
    lo = whoosh(0.2, 300, 200, rng, q=0.8, peak_pos=0.4) * 0.4
    return room(mix(w, lo), 0.3, 0.08)


@sfx("doble_salto", 2)
def doble_salto(rng, v):
    pop = bubble(rng.uniform(600, 750), 0.07, rng, rise=2.5) + noise_burst(ns(0.07), 2500, 1, 0.003, rng) * 0.3
    sp = chime([("D6", 0), ("F#6", 0.045), ("A6", 0.09)] if v == 0 else [("E6", 0), ("A6", 0.045), ("B6", 0.09)],
               rng, inst_glock, 0.45)
    w = whoosh(0.2, 800, 2500, rng, q=1.0, peak_pos=0.3) * 0.4
    return room(mix((pop, 0), (sp, 0.02, 0.6), (w, 0)), 0.8, 0.25)


@sfx("hundirse")
def hundirse(rng, v):
    b = bubbles(1.4, rng, 28, (150, 700), (0.06, 0.2), 0.6)
    n = ns(1.0)
    glug = np.sin(TAU * phase(200 * np.exp(-tvec(n) / 0.5) + 60, n)) * env_exp(n, 0.8, 0.02) * 0.5
    sw = splash(0.4, rng, 0.8) * 0.6
    return room(lp(mix((sw, 0), (b, 0.05), (glug, 0.05)), 3500), 0.8, 0.2)


@sfx("bajo_agua_bucle", loop=True)
def bajo_agua_bucle(rng, v):
    n = ns(5.0)
    bed = band_noise(n, 180, 2.0, rng) * (0.8 + 0.2 * smooth_random(n, 0.6, rng, circular_len=n))
    y = bed * 0.6
    for _ in range(14):
        b = lp(bubble(rng.uniform(200, 700), rng.uniform(0.06, 0.15), rng), 1200)
        add_at(y, b * rng.uniform(0.1, 0.35), int(rng.integers(0, n)), circular=True)
    y += loop_tone(55, n) * 0.08
    return circ_room(circ_lp(y, 1500), 1.2, 0.35)


# ============================================================================
# DAÑO Y MUERTE
# ============================================================================

@sfx("golpe_recibido", 3)
def golpe_recibido(rng, v):
    th = thud(rng.uniform(95, 120), 0.25, rng, drop=0.7, click=0.3)
    n = ns(0.1)
    pu = lp(rng.standard_normal(n), 2000) * env_exp(n, 0.04) * 0.6
    bl = gliss(rng.uniform(650, 750), 330, 0.13, rng, harm=0.1, breath=0.0) * 0.25
    return room(mix((th, 0), (pu, 0), (bl, 0.02)), 0.4, 0.12)


@sfx("muerte")
def muerte(rng, v):
    snuff = whoosh(0.38, 2600, 700, rng, q=0.6, peak_pos=0.25)
    fl = crackle(0.35, rng, 50, 2500, 0.1) * np.linspace(1, 0, ns(0.35)) * 0.5
    sigh = babble(1.3, rng, 170, "tenor", rate=0.9, prange=0.6, contour="statement", breath=0.3,
                  whisper=0.65, vowels="a", cons="h", cons_p=1.0, vib_c=6)
    sigh *= env_points(len(sigh), [(0, 0), (0.25, 1), (1.3, 0)])
    return room(mix((fl, 0), (snuff, 0.02), (sigh, 0.35, 0.8)), 1.4, 0.35)


# ============================================================================
# ATAQUES
# ============================================================================

@sfx("baston_golpe", 3)
def baston_golpe(rng, v):
    return room(whoosh(0.26, 600, 320, rng, q=1.5, peak_pos=0.45, f_mid=rng.uniform(1000, 1400)), 0.3, 0.08)


@sfx("baston_impacto", 3)
def baston_impacto(rng, v):
    k = wood_knock(rng.uniform(140, 200), rng, 0.3, 0.6)
    th = thud(90, 0.15, rng, 0.4, 0.2) * 0.6
    sp = sparkle(0.12, rng, 2, 7, 0.1, vel=(0.2, 0.35)) * 0.4
    return room(mix((k, 0), (th, 0), (sp, 0.01)), 0.5, 0.15)


@sfx("espada_golpe", 3)
def espada_golpe(rng, v):
    w = whoosh(0.36, 400, 300, rng, q=2.0, peak_pos=0.5, f_mid=rng.uniform(850, 1100))
    ring = metal(1800, rng, 0.3, 0.2) * 0.03
    return room(mix(w, (ring, 0.1)), 0.35, 0.08)


@sfx("espada_impacto", 3)
def espada_impacto(rng, v):
    mt = metal(rng.uniform(280, 420), rng, 0.8, bright=0.4) * 0.6
    th = thud(80, 0.2, rng, 0.5, 0.2) * 0.8
    n = ns(0.06)
    cr = hp(rng.standard_normal(n), 1500) * env_exp(n, 0.02) * 0.25
    return room(lp(mix(mt, th, cr), 6000), 0.6, 0.15)


@sfx("escudo_bloqueo", 2)
def escudo_bloqueo(rng, v):
    mt = metal(rng.uniform(170, 210), rng, 1.0, bright=0.25, damp=0.8) * 0.7
    th = thud(70, 0.3, rng, 0.5, 0.3) * 0.9
    sc = grains(0.18, 50, rng, 3000, 1.0, (0.001, 0.004), 0.7) * 0.25
    return room(lp(mix(mt, th, sc), 5500), 0.6, 0.15)


@sfx("embestida")
def embestida(rng, v):
    w = whoosh(0.65, 300, 1200, rng, q=0.9, peak_pos=0.8)
    ch = chain_jingle(0.6, rng, 40) * 0.35
    th = thud(60, 0.45, rng, 0.6, 0.4)
    mt = metal(220, rng, 0.8, 0.3) * 0.5
    return room(lp(mix((w, 0), (ch, 0.02), (th, 0.6), (mt, 0.6)), 6000), 0.7, 0.15)


@sfx("tirachinas_disparo", 2)
def tirachinas_disparo(rng, v):
    n = ns(0.22)
    t = tvec(n)
    f = (140 + 200 * np.exp(-t / 0.03)) * cents(40 * np.sin(TAU * 18 * t) * np.exp(-t / 0.08))
    tw = np.sin(TAU * phase(f, n)) * env_exp(n, 0.15, 0.001)
    tw += 0.3 * np.sin(2 * TAU * phase(f, n)) * env_exp(n, 0.06)
    snap = noise_burst(n, 2500, 1.0, 0.004, rng) * 0.4
    w = whoosh(0.16, 1500, 3200, rng, q=1.2, peak_pos=0.3) * 0.5
    return room(mix((lp(tw, 2500), 0), (snap, 0), (w, 0.04)), 0.3, 0.08)


@sfx("tirachinas_impacto", 3)
def tirachinas_impacto(rng, v):
    n = ns(0.12)
    cl = noise_burst(n, 3000, 1.0, 0.004, rng) * 0.6
    md = modal(rng.uniform(1500, 2200), [(1, 1, 0.04), (2.3, 0.4, 0.02)], n, rng) * 0.5
    th = thud(200, 0.06, rng, 0.3, 0) * 0.4
    return room(mix(cl, md, th), 0.35, 0.1)


@sfx("varita_chispa", 3)
def varita_chispa(rng, v):
    n = ns(0.32)
    t = np.linspace(0, 1, n)
    f = 1200 * (1 + 0.9 * np.sin(np.pi * t * rng.uniform(0.8, 1.1))) * (1 + 0.1 * v)
    idx = 2.0 * np.exp(-t * 4) + 0.3
    z = fm(f, 2.0, idx, n) * env_points(n, [(0, 0), (0.01, 1), (0.32, 0)]) * 0.5
    cr = crackle(0.3, rng, 60, 3000, 0) * 0.4
    pg = inst_glock(m2f(scale_note(int(rng.integers(3, 8)), 5)), 0.2, 0.5, rng)
    return room(lp(mix((z, 0), (cr, 0), (pg, 0.05, 0.5)), 8000), 0.7, 0.25)


# ============================================================================
# HECHIZOS
# ============================================================================

@sfx("hechizo_chispa", 2)
def hechizo_chispa(rng, v):
    cr = crackle(0.5, rng, 140, 3000, 0.05) * np.linspace(1, 0.1, ns(0.5))
    sp = sparkle(0.3, rng, 6, 6, 0.3, vel=(0.3, 0.6))
    n = ns(0.45)
    fz = hp(rng.standard_normal(n), 4000) * env_exp(n, 0.2, 0.002) * 0.2
    return room(lp(mix(cr, sp, fz), 8500), 0.8, 0.25)


@sfx("hechizo_luz")
def hechizo_luz(rng, v):
    ch = np.zeros(ns(4.0))
    for m in ("D4", "A4", "E5", "F#5"):
        add_at(ch, mono(inst_choir(m2f(m), 1.2, 0.6, rng, vowel="a", attack=0.25, release=1.2)), 0)
    gl = chime([(m, 0.1 + 0.06 * i, 0.8) for i, m in enumerate(["A5", "B5", "D6", "E6", "F#6", "A6"])],
               rng, inst_glock, 0.4)
    sh = shimmer(1.2, rng, 3000, 16) * 0.08
    return room(mix((ch, 0), (gl, 0.05), (sh, 0.2)), 1.8, 0.35)


@sfx("hechizo_rafaga")
def hechizo_rafaga(rng, v):
    w = whoosh(0.9, 300, 600, rng, q=0.8, peak_pos=0.3, f_mid=2000)
    n = ns(0.9)
    t = np.linspace(0, 1, n)
    sw = sweep(colored_noise(n, 0, rng), "bp", 400 * 2 ** (2 * np.sin(np.pi * t)), 9.0) * np.sin(np.pi * t) * 0.6
    th = thud(70, 0.3, rng, 0.4, 0) * 0.4
    return room(mix(w, sw, th), 0.8, 0.2)


@sfx("maleficio_rana")
def maleficio_rana(rng, v):
    n = ns(0.35)
    t = np.linspace(0, 1, n)
    cloud = sweep(rng.standard_normal(n), "lp", 3000 * (1 - t) + 400, 0.7) * env_points(n, [(0, 0), (0.01, 1), (0.35, 0)])
    dn = gliss(520, 150, 0.25, rng, harm=0.3, breath=0) * 0.35
    c1 = frog_croak(rng, 520, 30, 0.3, 105)
    c2 = frog_croak(rng, 560, 34, 0.18, 110)
    return room(mix((cloud, 0), (dn, 0), (c1, 0.32, 1.1), (c2, 0.72, 0.9)), 0.6, 0.18)


# ============================================================================
# POCIONES
# ============================================================================

def slosh(dur, rng, fc=600):
    n = ns(dur)
    return band_noise(n, fc, 1.5, rng) * (0.5 + 0.5 * np.sin(TAU * 8.5 * tvec(n))) ** 2 * env_exp(n, dur * 0.6)


@sfx("pocion_lanzar", 2)
def pocion_lanzar(rng, v):
    w = whoosh(0.35, 800, 2500, rng, q=1.2, peak_pos=0.45)
    sl = slosh(0.35, rng) * 0.35
    tk = modal(3500 + 300 * v, [(1, 1, 0.08), (2.7, 0.3, 0.04)], ns(0.1), rng) * 0.15
    return room(mix(tk, w, sl), 0.4, 0.1)


@sfx("pocion_romper", 3)
def pocion_romper(rng, v):
    gp = glass_pings(0.7, rng, 22) * 0.7
    n = ns(0.2)
    crash = hp(rng.standard_normal(n), 2000) * env_exp(n, 0.07, 0.0005) * 0.5
    sp = splash(0.5, rng, 0.6) * 0.6
    return room(lp(mix((crash, 0), (gp, 0), (sp, 0.01)), 8000), 0.6, 0.18)


@sfx("fx_fuego")
def fx_fuego(rng, v):
    n = ns(0.7)
    t = np.linspace(0, 1, n)
    fw = sweep(colored_noise(n, -4, rng), "lp", 200 + 3000 * np.sin(np.pi * t * 0.8) ** 2, 0.9)
    fw *= env_points(n, [(0, 0), (0.12, 1), (0.7, 0)])
    cr = crackle(1.5, rng, 40, 2500, 0.15) * np.linspace(1, 0, ns(1.5)) ** 1.5
    rum = lp(rng.standard_normal(ns(1.2)), 200) * env_points(ns(1.2), [(0, 0), (0.1, 1), (1.2, 0)]) * 0.6
    return room(mix(fw, (cr, 0.1, 0.8), rum), 0.7, 0.2)


@sfx("fx_escarcha")
def fx_escarcha(rng, v):
    gp = glass_pings(1.3, rng, 38, (3000, 8000), (0.1, 0.6)) * 0.6
    cr = crackle(1.0, rng, 70, 4000, 0) * np.linspace(1, 0.1, ns(1.0)) * 0.6
    n = ns(1.2)
    hiss = lp(band_noise(n, 6000, 1.5, rng), 9000) * env_points(n, [(0, 0), (0.1, 1), (1.2, 0)]) * 0.12
    th = thud(150, 0.12, rng, 0.3, 0.2) * 0.4
    return room(lp(mix(th, gp, cr, hiss), 9000), 1.2, 0.3)


@sfx("fx_nana")
def fx_nana(rng, v):
    mb = chime([(NANA[i], 0.2 * i, 0.9 - 0.1 * i) for i in range(4)], rng, inst_musicbox, 0.55)
    n = ns(1.2)
    shh = bp(rng.standard_normal(n), 2600, 1.2) * env_points(n, [(0, 0), (0.4, 1), (1.2, 0)]) * 0.12
    sb = inst_bells_sleigh(0, 0.3, 0.4, rng, count=5, spread=0.05) * 0.4
    return room(mix((sb, 0), (mb, 0.02), (shh, 0.3)), 1.4, 0.35)


@sfx("fx_menguar")
def fx_menguar(rng, v):
    g = gliss(900, 160, 0.6, rng, wobble=30, harm=0.25)
    sq1 = gliss(1900, 2700, 0.1, rng, harm=0.1, breath=0.02) * 0.45
    sq2 = gliss(2100, 2900, 0.13, rng, harm=0.1, breath=0.02) * 0.4
    return room(mix((g, 0), (sq1, 0.62), (sq2, 0.76)), 0.5, 0.15)


@sfx("fx_crecer")
def fx_crecer(rng, v):
    g = gliss(180, 900, 0.7, rng, wobble=20, harm=0.3)
    cr = creak(0.6, rng, 30, 60, (250, 600, 1300), 0.5) * 0.25
    n = ns(0.55)
    t = tvec(n)
    boing = np.sin(TAU * phase(260 * (1 + 0.35 * np.exp(-t / 0.12) * np.sin(TAU * 13 * t)), n)) * env_exp(n, 0.5, 0.002)
    return room(mix((g, 0), (cr, 0.05), (boing * 0.6, 0.7)), 0.5, 0.15)


@sfx("fx_luz")
def fx_luz(rng, v):
    c = chime([("D6", 0), ("F#6", 0.03), ("A6", 0.06), ("D7", 0.09, 0.6)], rng, inst_celesta, 0.7)
    cr = inst_crystal(m2f("A5"), 0.5, 0.6, rng)
    ch = inst_choir(m2f("D5"), 0.6, 0.5, rng, vowel="a", attack=0.08, release=0.8)
    ch2 = inst_choir(m2f("A5"), 0.6, 0.4, rng, vowel="a", attack=0.08, release=0.8)
    sh = shimmer(1.0, rng, 3500, 18) * 0.06
    return room(mix((c, 0), (cr, 0, 0.5), (ch, 0.02, 0.7), (ch2, 0.02, 0.6), (sh, 0.1)), 1.5, 0.35)


@sfx("fx_hedor")
def fx_hedor(rng, v):
    b = bubbles(1.3, rng, 20, (110, 380), (0.08, 0.2), 0.9)
    gur = frog_croak(rng, 220, 22, 0.5, 70) * 0.5
    dn = gliss(380, 110, 0.35, rng, harm=0.4, breath=0) * 0.25
    return room(lp(mix((b, 0), (gur, 0.3), (dn, 0.9)), 2500), 0.6, 0.18)


# ============================================================================
# ESTADOS
# ============================================================================

@sfx("ronquido", 2)
def ronquido(rng, v):
    n = ns(0.9)
    t = tvec(n)
    src = rng.standard_normal(n) * (0.5 + 0.5 * np.sin(TAU * (26 + 4 * v) * t)) ** 2
    src += saw(52 + 6 * v, n) * 0.4
    sn = formant_filter(src, "a", "bass", 0.9) * env_points(n, [(0, 0), (0.6, 1), (0.9, 0)])
    wh = gliss(1300 - 150 * v, 880, 0.75, rng, harm=0.05, breath=0.6) * 0.25
    n2 = ns(0.8)
    ex = bp(rng.standard_normal(n2), 900, 0.8) * env_points(n2, [(0, 0), (0.1, 1), (0.8, 0)]) * 0.2
    nrm = lambda z: z / (np.max(np.abs(z)) + 1e-9)  # noqa: E731
    sn, ex, wh = nrm(lp(sn, 2500)), nrm(ex) * 0.35, nrm(wh) * 0.22
    return room(lp(mix((sn, 0), (ex, 1.05), (wh, 1.05)), 4000), 0.5, 0.15)


# ============================================================================
# ENEMIGOS
# ============================================================================

@sfx("enemigo_impacto", 3)
def enemigo_impacto(rng, v):
    th = thud(rng.uniform(110, 140), 0.2, rng, 0.5, 0.35)
    cr = grains(0.08, 20, rng, 2500, 0.7) * 0.4
    n = ns(0.15)
    pf = lp(rng.standard_normal(n), 1800) * env_exp(n, 0.05) * 0.4
    return room(mix(th, cr, pf), 0.4, 0.12)


@sfx("enemigo_desvanecer", 2)
def enemigo_desvanecer(rng, v):
    n = ns(0.55)
    t = np.linspace(0, 1, n)
    pf = sweep(rng.standard_normal(n), "lp", 2500 * (1 - t) + 400, 0.7) * env_points(n, [(0, 0), (0.01, 1), (0.55, 0)])
    sp = sparkle(0.5, rng, 7, 6, 0.5, vel=(0.25, 0.5), up=True)
    return room(mix((pf, 0), (sp, 0.08, 0.7)), 1.2, 0.3)


def bone_clacks(dur, rng, count, fr=(700, 1500), shape=1.0):
    y = np.zeros(ns(dur + 0.1))
    for _ in range(count):
        k = wood_knock(rng.uniform(*fr), rng, 0.08, 0.7) * rng.uniform(0.4, 1.0)
        add_at(y, k, ns(rng.uniform(0, 1) ** shape * dur))
    return y


@sfx("huesos_traqueteo", 3)
def huesos_traqueteo(rng, v):
    return room(bone_clacks(0.35, rng, int(rng.integers(8, 16))), 0.5, 0.15)


@sfx("huesos_colapso")
def huesos_colapso(rng, v):
    c = bone_clacks(1.3, rng, 45, (500, 1600), 2.2)
    th = mix(*[(thud(rng.uniform(120, 180), 0.12, rng, 0.3, 0.2) * 0.5, rng.uniform(0, 0.8)) for _ in range(4)])
    return room(mix(c, th), 0.6, 0.15)


@sfx("duende_risa", 3)
def duende_risa(rng, v):
    g = giggle(rng, [620, 690, 560][v], [6, 5, 7][v], "soprano", 1.3, gap=[0.09, 0.1, 0.085][v], syl=0.06,
               fall=0.3, breath=0.15, vowel=["i", "e", "i"][v])
    g = g * (1 + 0.3 * smooth_random(len(g), 50, rng))  # rasposo
    return room(lp(g, 6500), 0.5, 0.15)


@sfx("duende_queja", 2)
def duende_queja(rng, v):
    y = babble(0.55, rng, 230 - 20 * v, "alto", rate=4, shift=1.2, prange=0.45, contour="statement",
               rough=0.6, vowels="ou", cons="mng", breath=0.08)
    return room(lp(y, 5000), 0.4, 0.12)


@sfx("tambor_duende_bucle", loop=True)
def tambor_duende_bucle(rng, v):
    bpm = 100
    beat = 60 / bpm
    L = 8 * beat
    n = ns(L)
    y = np.zeros(n)
    pat = [(0, "lo", 0.9), (1, "hi", 0.6), (1.5, "hi", 0.35), (2, "lo", 0.7), (2.75, "lo", 0.45),
           (3, "hi", 0.65), (4, "lo", 0.9), (5, "hi", 0.6), (5.5, "hi", 0.35), (6, "lo", 0.7),
           (7, "hi", 0.55), (7.25, "hi", 0.4), (7.5, "hi", 0.5), (7.75, "hi", 0.6)]
    for b, kind, vel in pat:
        if kind == "lo":
            s = inst_drum(105, 0.4, vel, rng, slap=0.4, t60=0.35)
        else:
            s = inst_drum(210, 0.2, vel, rng, snare=0.5, slap=0.6, t60=0.16)
        add_at(y, s, ns(b * beat + rng.normal(0, 0.004)), circular=True)
    return circ_room(y, 0.7, 0.2)


@sfx("seta_esporas", 2)
def seta_esporas(rng, v):
    n = ns(0.5)
    pf = bp(rng.standard_normal(n), 1800, 0.7) * env_points(n, [(0, 0), (0.02, 1), (0.5, 0)]) ** 1.5
    sp = sparkle(0.8, rng, 8, 7, 0.8, vel=(0.1, 0.25))
    sh = shimmer(0.9, rng, 4200, 21) * 0.05
    return room(lp(mix((pf, 0), (sp, 0.1, 0.6), (sh, 0.1)), 9000), 1.0, 0.3)


@sfx("fatuo_susurro", 2)
def fatuo_susurro(rng, v):
    w = babble(1.2, rng, 300, "soprano", rate=5, prange=0.3, whisper=0.9, breath=0.3, contour="excited")
    n = ns(1.2)
    t = np.linspace(0, 1, n)
    gl = np.sin(TAU * phase(1200 * (1 + 0.33 * t) * cents(20 * np.sin(TAU * 5 * tvec(n))), n))
    gl *= np.sin(np.pi * t) ** 2 * 0.08
    return room(mix(w, gl), 2.0, 0.45)


@sfx("cuervo_graznido", 3)
def cuervo_graznido(rng, v):
    c = crow_caw(rng, rng.uniform(560, 700), rng.uniform(0.3, 0.42))
    if v == 2:
        c = mix((c, 0), (crow_caw(rng, rng.uniform(560, 680), 0.3), 0.42, 0.9))
    return room(c, 0.6, 0.15)


@sfx("polilla_aleteo_bucle", loop=True)
def polilla_aleteo_bucle(rng, v):
    n = ns(2.0)
    ph = circ_phase(n, 21.0, 0.08, rng)
    am = np.abs(np.sin(np.pi * ph)) ** 4
    am *= 0.75 + 0.25 * smooth_random(n, 3, rng, circular_len=n)
    y = band_noise(n, 700, 1.8, rng) * am + band_noise(n, 250, 1.0, rng) * am * 0.5
    return circ_lp(y, 3000)


@sfx("fantasma_lamento", 2)
def fantasma_lamento(rng, v):
    y = babble(2.2, rng, [300, 260][v], "alto", rate=1.2, prange=0.6, contour="excited", breath=0.25,
               vib_rate=4.5, vib_c=28, vowels="uo", cons="h", cons_p=0.5, syl_shape=0.4)
    y *= env_points(len(y), [(0, 0), (0.4, 1), (1.6, 0.8), (2.2, 0)])
    return room(lp(y, 4000), 2.2, 0.45)


@sfx("rana_croar", 3)
def rana_croar(rng, v):
    c = frog_croak(rng, rng.uniform(500, 900), rng.uniform(30, 45), rng.uniform(0.25, 0.4), rng.uniform(90, 140))
    return room(c, 0.4, 0.12)


# ============================================================================
# RECOGIDAS Y DESCUBRIMIENTOS
# ============================================================================

@sfx("recoger_ingrediente", 2)
def recoger_ingrediente(rng, v):
    sp = chime([("D6", 0), ("F#6", 0.06), ("A6", 0.12)] if v == 0 else [("A5", 0), ("D6", 0.06), ("E6", 0.12)],
               rng, inst_glock, 0.5)
    sh = shimmer(0.5, rng, 3800, 18) * 0.06
    pl = inst_harp(m2f("D6"), 0.3, 0.4, rng)
    return room(mix((pl, 0, 0.6), (sp, 0.01), (sh, 0.05)), 0.9, 0.28)


@sfx("recoger_polvo_estrella", 3)
def recoger_polvo_estrella(rng, v):
    sets = [["A6", "D7"], ["B6", "F#7"], ["E6", "A6", "D7"]]
    c = chime([(m, 0.05 * i) for i, m in enumerate(sets[v])], rng, inst_musicbox, 0.5)
    gl = lp(grains(0.4, 30, rng, 7000, 1.0, (0.0005, 0.002), 1.5), 10000) * 0.15
    return room(mix(c, gl), 0.9, 0.3)


@sfx("cofre_abrir")
def cofre_abrir(rng, v):
    cr = creak(0.7, rng, 35, 55, (250, 600, 1300), 0.5) * 0.5
    th = thud(100, 0.15, rng, 0.3, 0.2) * 0.5
    c = chime([("D5", 0), ("F#5", 0.08), ("A5", 0.16), ("D6", 0.24)], rng, inst_celesta, 0.7)
    sp = sparkle(0.4, rng, 5, 7, 0.4, vel=(0.2, 0.4), up=True)
    return room(mix((cr, 0), (th, 0.72), (c, 0.78), (sp, 1.1, 0.5)), 1.0, 0.25)


@sfx("vela_encender")
def vela_encender(rng, v):
    strike = grains(0.15, 60, rng, 3000, 0.7, (0.0005, 0.003), 0.8) * 0.6
    n = ns(0.45)
    ign = sweep(colored_noise(n, -3, rng), "lp", 600 + 2500 * np.linspace(0, 1, n) ** 0.5, 0.8)
    ign *= env_points(n, [(0, 0), (0.05, 1), (0.45, 0)]) * 0.6
    ch = np.zeros(ns(5.0))
    for m in ("D4", "A4", "E5"):
        add_at(ch, mono(inst_choir(m2f(m), 2.0, 0.6, rng, vowel="a", attack=1.3, release=1.4)), 0)
    cel = chime([("A5", 0), ("D6", 0.2), ("E6", 0.4)], rng, inst_celesta, 0.6)
    fl = crackle(2.5, rng, 8, 2200, 0.1) * 0.25
    return room(mix((strike, 0), (ign, 0.12), (fl, 0.3), (ch, 0.3, 0.9), (cel, 1.7)), 1.8, 0.35)


@sfx("descubrir_lugar")
def descubrir_lugar(rng, v):
    c = chime([(m + 12, t) for m, t in zip(MOTIVO[:4], (0, 0.12, 0.24, 0.4))], rng, inst_celesta, 0.7)
    cr = inst_crystal(m2f("E5"), 0.8, 0.5, rng)
    gl = chime([("G#6", 0.4)], rng, inst_glock, 0.3)
    return room(mix((c, 0), (cr, 0.4, 0.6), (gl, 0)), 1.6, 0.35)


# ============================================================================
# OBJETOS DEL MUNDO
# ============================================================================

@sfx("puerta_crujido", 2)
def puerta_crujido(rng, v):
    c = creak(1.2 + 0.3 * v, rng, 25 + 5 * v, 60, (220, 520, 1200), 0.6)
    c = c / (np.max(np.abs(c)) + 1e-9)
    c = np.tanh(3.0 * c) / np.tanh(3.0)  # más cuerpo: el crujido es muy impulsivo
    lt = noise_burst(ns(0.05), 2500, 1.5, 0.006, rng)
    lt = lt / (np.max(np.abs(lt)) + 1e-9) * 0.25
    y = mix((lt, 0), (c, 0.05))
    if v == 1:
        k = wood_knock(130, rng, 0.3, 0.4)
        y = mix(y, (k / (np.max(np.abs(k)) + 1e-9) * 0.5, 1.55))
    return room(y, 0.8, 0.2)


@sfx("campana_grande")
def campana_grande(rng, v):
    n = ns(8.0)
    b = risset_bell(146.8, n, rng) * 2.0
    b += modal(146.8, [(1.0, 0.4, 6.0), (2.0, 0.2, 3.0)], n, rng)
    b += noise_burst(n, 1500, 0.8, 0.02, rng) * 0.1
    return room(lp(b, 5000), 2.5, 0.35)


@sfx("campanita")
def campanita(rng, v):
    b = inst_bell_fm(m2f("A6"), 0.3, 0.7, rng, ratio=3.5, index=2.0, length=1.6)
    j = jingle(ns(0.2), rng, 5200) * 0.15
    return room(mix(b, j), 1.0, 0.25)


@sfx("caldero_burbujeo_bucle", loop=True)
def caldero_burbujeo_bucle(rng, v):
    n = ns(4.0)
    y = band_noise(n, 300, 2.0, rng) * 0.08
    for _ in range(40):
        b = bubble(rng.uniform(150, 600), rng.uniform(0.06, 0.18), rng, rise=rng.uniform(1.5, 3))
        add_at(y, lp(b, 2500) * rng.uniform(0.2, 0.7), int(rng.integers(0, n)), circular=True)
    y += loop_tone(70, n) * 0.04
    return circ_room(y, 0.6, 0.2)


@sfx("pocion_creada")
def pocion_creada(rng, v):
    b = mix(*[(bubble(300 * 1.3 ** i, 0.08, rng, 2.0), 0.07 * i, 0.6) for i in range(4)])
    c = chime([("D6", 0), ("F#6", 0.06), ("A6", 0.12), ("D7", 0.18, 0.7)], rng, inst_celesta, 0.65)
    sh = shimmer(0.8, rng, 3600, 17) * 0.06
    return room(mix((b, 0), (c, 0.28), (sh, 0.35)), 1.2, 0.3)


@sfx("pocion_fallida")
def pocion_fallida(rng, v):
    n = ns(0.9)
    t = np.linspace(0, 1, n)
    fz = sweep(rng.standard_normal(n), "bp", 3000 * (0.1 ** t), 1.5) * env_points(n, [(0, 0), (0.03, 1), (0.9, 0)]) * 0.5
    pl = bubble(150, 0.15, rng, 1.0)
    bk = wood_knock(150, rng, 0.3, 0.3) * 0.6
    dn = gliss(400, 120, 0.4, rng, harm=0.3, breath=0) * 0.3
    return room(lp(mix((fz, 0), (pl, 0.6), (bk, 0.62), (dn, 0.7)), 5000), 0.6, 0.18)


@sfx("mapa_abrir")
def mapa_abrir(rng, v):
    p = paper(0.9, rng, 0.4, 1.5)
    f1 = whoosh(0.25, 700, 1600, rng, q=0.8) * 0.4
    f2 = whoosh(0.25, 800, 1800, rng, q=0.8) * 0.4
    cr = grains(0.8, 80, rng, 3500, 0.6, (0.001, 0.004), 1.0) * 0.3
    return room(mix((p, 0), (f1, 0.1), (f2, 0.45), (cr, 0)), 0.6, 0.15)


@sfx("mision_actualizada")
def mision_actualizada(rng, v):
    y = np.zeros(ns(0.5))
    for k in range(4):
        st = grains(0.08, 30, rng, 3500, 1.0, (0.0005, 0.002), 1.0) * 0.6
        add_at(y, st, ns(0.1 * k + rng.uniform(0, 0.02)))
    c = chime([("D6", 0), ("A6", 0.1)], rng, inst_glock, 0.5)
    return room(mix((y, 0), (c, 0.45)), 0.9, 0.25)


@sfx("mejora")
def mejora(rng, v):
    an = metal(1250, rng, 0.6, bright=0.3, damp=0.7) * 0.25
    c = chime([("D5", 0), ("F#5", 0.07), ("A5", 0.14), ("D6", 0.21), ("E6", 0.28), ("A6", 0.35)], rng,
              inst_celesta, 0.65)
    sp = sparkle(0.5, rng, 6, 7, 0.5, vel=(0.2, 0.4), up=True)
    ch = inst_choir(m2f("A4"), 0.7, 0.35, rng, vowel="a", attack=0.2, release=0.8)
    return room(mix((an, 0), (c, 0.03), (sp, 0.4, 0.5), (ch, 0.3, 0.6)), 1.4, 0.3)


@sfx("ojo_parpadeo")
def ojo_parpadeo(rng, v):
    n = ns(0.8)
    t = tvec(n)
    ph = phase(48 * (1 + 0.3 * np.exp(-t / 0.08)), n)
    sub = (np.sin(TAU * ph) + 0.3 * np.sin(2 * TAU * ph) + 0.1 * np.sin(3 * TAU * ph)) * env_points(n, [(0, 0), (0.02, 1), (0.8, 0)])
    wh = lp(rng.standard_normal(n), 220) * env_exp(n, 0.2, 0.01) * 0.5
    body = sub + wh
    pre = reverse_reverb(body, 1.6, 1.1)
    y = np.concatenate([pre[:-len(body)], np.zeros(len(body))])
    y[-len(body):] += pre[-len(body):] * 0.6 + body
    return room(y, 1.5, 0.25)


@sfx("luna_risita")
def luna_risita(rng, v):
    g1 = giggle(rng, 760, 7, "soprano", 1.1, gap=0.13, syl=0.08, fall=0.35, breath=0.2, vowel="i")
    g2 = giggle(rng, 380, 7, "alto", 1.0, gap=0.13, syl=0.08, fall=0.35, breath=0.25, vowel="e")
    y = mix((g1, 0), (g2, 0.015, 0.35))
    # leve desdoblamiento (como dos lunas que ríen a la vez)
    d = 0.006 * SR * (1 + np.sin(TAU * 0.7 * tvec(len(y))))
    y = y + mod_delay(y, d + 30) * 0.6
    return room(lp(y, 7000), 2.6, 0.5)


@sfx("piedra_arrastre")
def piedra_arrastre(rng, v):
    n = ns(1.5)
    g = lp(rng.standard_normal(n), 450) * (0.6 + 0.4 * np.abs(smooth_random(n, 30, rng)))
    gr = grains(1.5, 220, rng, 1300, 0.8, (0.002, 0.008), 1.0) * 0.4
    env = env_points(n, [(0, 0), (0.08, 1), (1.3, 0.9), (1.5, 0)])
    return room(mix(g * env, gr * env), 0.6, 0.15)


@sfx("chapoteo", 3)
def chapoteo(rng, v):
    return room(splash(0.7, rng, [0.9, 1.1, 1.3][v]), 0.5, 0.15)


@sfx("destello", 4)
def destello(rng, v):
    m = ["A6", "B6", "D7", "E7"][v]
    p = inst_glock(m2f(m), 0.3, 0.35, rng, bright=0.3)
    sh = shimmer(0.7, rng, m2f(m) * 1.5, 19 + 2 * v) * 0.08
    return room(lp(mix((p, 0), (sh, 0.02)), 10000), 1.0, 0.35)


# ============================================================================
# LA NANA PERDIDA: las 7 notas sueltas (mecánica de juego)
# ============================================================================

for _i in range(7):
    def _nana_note(rng, v, i=_i):
        x = inst_musicbox(float(mtof(NANA[i])), 0.6, 0.85, rng)
        return room(x, 1.4, 0.3)
    SFX[f"nana_nota_{_i + 1}"] = (_nana_note, 1, False)


# ============================================================================

# duración máxima (s) de efectos que deben ser breves aunque su campanilla resuene
MAXDUR = {"varita_chispa": 1.1, "destello": 1.3, "recoger_ingrediente": 1.6, "recoger_polvo_estrella": 1.4,
          "doble_salto": 1.2, "baston_impacto": 0.9, "hechizo_chispa": 1.6, "enemigo_desvanecer": 2.0,
          "seta_esporas": 1.8, "ui_mover": 0.4, "ui_pestana": 0.5, "ui_error": 0.6, "ui_volver": 1.0,
          "ui_confirmar": 1.3, "ui_cerrar": 1.0}


def render(name):
    fn, variants, loop = SFX[name]
    out = []
    for v in range(variants):
        rng = rng_for("sfx", name, v)
        y = fn(rng, v)
        if not loop:
            y = trim(y, -50, -58, 0.06)
            if name in MAXDUR and len(y) > ns(MAXDUR[name]):
                y = y[:ns(MAXDUR[name])]
                y = y * np.concatenate([np.ones(len(y) - ns(0.4)), np.cos(np.linspace(0, np.pi / 2, ns(0.4))) ** 2])
        fname = f"{name}_{v + 1}.ogg" if variants > 1 else f"{name}.ogg"
        d = export_ogg(os.path.join(OUT, fname), y, channels=1)
        out.append((fname, d))
    return out


if __name__ == "__main__":
    pref = sys.argv[1:]
    names = [k for k in SFX if not pref or any(k.startswith(p) for p in pref)]
    os.makedirs(OUT, exist_ok=True)
    with Pool(4) as pool:
        for res in pool.imap(render, names):
            for f, d in res:
                print(f"{f:34s} {d:5.2f}s")
