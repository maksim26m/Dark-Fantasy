"""
fxlib.py — Primitivas de efectos y voz para DUERMEVELA (se apoya en synth.py).

Contiene sonidos de base reutilizables por gen_sfx.py, gen_amb.py y gen_voice.py:
papel, golpes, madera, piedra, metal, cristal, burbujas, salpicaduras, crujidos,
viento, fuego, agua, animales (grillo, búho, cuervo, rana) y un sintetizador de habla
"gibberish" por formantes con tono y timbre configurables por personaje.
Todas las funciones devuelven señales mono (n,) salvo que se diga lo contrario.
"""
from __future__ import annotations

import numpy as np

from synth import (SR, TAU, VOWELS, adsr, bp, cents, dbamp, env_exp, env_points, fade, fit,
                   formant_filter, hp, inst_celesta, inst_choir, inst_glock, inst_harp,
                   inst_musicbox, lp, make_ir, modal, mono, noise_burst, ns, onepole, peak,
                   phase, risset_bell, saw, sine, smooth_random, square, sweep, tvec, mtof,
                   note, notes, convolve, colored_noise, band_noise, bubble, add_at, inst_bell_fm,
                   inst_marimba, inst_xylo, inst_pizz, inst_woodblock)

# Escala común de la interfaz y los destellos: re mayor pentatónico (+ sol# lidio)
SCALE = [62, 64, 66, 69, 71]  # D E F# A B


def scale_note(i: int, base_oct: int = 5) -> int:
    """i-ésimo grado de la escala pentatónica de re a partir de la octava base_oct."""
    o, k = divmod(i, len(SCALE))
    return SCALE[k] + 12 * (base_oct - 4 + o)


def mix(*parts, n=None):
    """Suma señales mono de distinta longitud; acepta (señal, offset_s, gain)."""
    items = []
    for p in parts:
        if isinstance(p, tuple):
            sig, off, g = (p + (1.0,))[:3] if len(p) == 2 else p
        else:
            sig, off, g = p, 0.0, 1.0
        items.append((mono(sig), ns(off), g))
    total = n or max(o + len(s) for s, o, g in items)
    out = np.zeros(total)
    for s, o, g in items:
        e = min(o + len(s), total)
        if e > o:
            out[o:e] += s[:e - o] * g
    return out


_IR_CACHE = {}


def room(x: np.ndarray, rt: float = 0.6, wet: float = 0.2, predelay: float = 0.01, damp: float = 0.45,
         seed: int = 5, tail: float | None = None) -> np.ndarray:
    """Reverb mono para efectos (sala pequeña o grande según rt)."""
    key = (round(rt, 2), round(predelay, 3), round(damp, 2), seed)
    if key not in _IR_CACHE:
        _IR_CACHE[key] = make_ir(rt, predelay, damp, seed=seed, early=0.5)[0]
    ir = _IR_CACHE[key]
    from scipy.signal import oaconvolve
    w = oaconvolve(x, ir)
    y = np.zeros(len(w))
    y[:len(x)] += x * (1 - wet * 0.5)
    y += w * wet
    if tail is not None:
        y = y[:len(x) + ns(tail)]
    return y


def reverse_reverb(x: np.ndarray, rt: float = 1.5, pre: float = 1.2) -> np.ndarray:
    """Cola de reverb invertida que crece hasta el sonido (efecto 'succión')."""
    wet = room(np.concatenate([x[::-1], np.zeros(ns(rt))]), rt, 1.0)
    rev = wet[::-1]
    rev = rev[-(len(x) + ns(pre)):]
    return rev


# ----------------------------------------------------------------------------
# Texturas básicas
# ----------------------------------------------------------------------------

def whoosh(dur: float, f0: float, f1: float, rng, q: float = 1.2, peak_pos: float = 0.5,
           f_mid: float | None = None, color: float = -3.0) -> np.ndarray:
    """Barrido de aire: ruido con paso banda que se desplaza y envolvente en campana."""
    n = ns(dur)
    nz = colored_noise(n, color, rng)
    t = np.linspace(0, 1, n)
    if f_mid:
        f = np.where(t < peak_pos, f0 * (f_mid / f0) ** (t / peak_pos),
                     f_mid * (f1 / f_mid) ** ((t - peak_pos) / (1 - peak_pos)))
    else:
        f = f0 * (f1 / f0) ** t
    y = sweep(nz, "bp", f, q)
    a = np.where(t < peak_pos, (t / peak_pos) ** 1.8, ((1 - t) / (1 - peak_pos)) ** 1.4)
    return y * a


def thud(f: float = 80.0, dur: float = 0.25, rng=None, drop: float = 0.6, click: float = 0.3) -> np.ndarray:
    rng = rng or np.random.default_rng(0)
    n = ns(dur)
    t = tvec(n)
    fv = f * (1 + drop * np.exp(-t / 0.02))
    y = np.sin(TAU * phase(fv, n)) * env_exp(n, dur * 0.7, 0.002)
    y += lp(rng.standard_normal(n), 400) * env_exp(n, 0.05, 0.001) * 0.6
    if click:
        y += noise_burst(n, 1500, 0.8, 0.006, rng) * click
    return lp(y, 2500)


def grains(dur: float, count: int, rng, fc: float = 4000, q: float = 0.8, glen=(0.001, 0.005),
           shape: float = 1.0, amp_var: float = 0.7) -> np.ndarray:
    """Nube de micro-impulsos de ruido (crujidos, gravilla, papel, hojas)."""
    n = ns(dur)
    y = np.zeros(n)
    for _ in range(count):
        pos = rng.uniform(0, 1) ** shape
        s = int(pos * (n - 1))
        gl = ns(rng.uniform(*glen)) + 2
        g = rng.standard_normal(gl) * np.exp(-np.arange(gl) / (gl / 3))
        g *= 1 - amp_var + amp_var * rng.uniform()
        e = min(s + gl, n)
        y[s:e] += g[:e - s]
    return bp(y, fc, q)


def paper(dur: float, rng, bright: float = 0.5, density: float = 1.0) -> np.ndarray:
    """Roce de papel / pergamino."""
    n = ns(dur)
    sw = whoosh(dur, 1500 + 1500 * bright, 3500 + 2500 * bright, rng, q=0.7, peak_pos=0.35)
    gr = grains(dur, int(40 * dur * 10 * density) + 3, rng, 3000 + 2000 * bright, 0.6, (0.0008, 0.004),
                shape=1.3)
    y = sw * 0.7 + gr * 0.6
    return lp(y, 9000)


def wood_knock(f: float, rng, dur: float = 0.25, bright: float = 0.5) -> np.ndarray:
    n = ns(dur)
    y = modal(f, [(1.0, 1.0, dur * 0.4), (2.42, 0.5, dur * 0.25), (3.93, 0.25 * bright, dur * 0.12),
                  (5.6, 0.12 * bright, dur * 0.06)], n, rng, attack=0.0005)
    y += noise_burst(n, f * 4, 1.5, 0.004, rng) * 0.4
    return lp(y, 7000)


def metal(f: float, rng, dur: float = 1.0, bright: float = 0.5, damp: float = 1.0) -> np.ndarray:
    """Golpe metálico inarmónico (armaduras, espadas, escudos), sin estridencia."""
    n = ns(dur)
    parts = [(1.0, 1.0, dur * 0.8 * damp), (2.32, 0.7, dur * 0.6 * damp), (3.11, 0.5, dur * 0.45 * damp),
             (4.73, 0.35 * bright + 0.1, dur * 0.3 * damp), (5.92, 0.25 * bright, dur * 0.22 * damp),
             (7.4, 0.15 * bright, dur * 0.15 * damp), (9.8, 0.08 * bright, dur * 0.1 * damp)]
    y = modal(f, parts, n, rng, attack=0.0006, detune_c=8)
    y += noise_burst(n, 3000, 0.7, 0.01, rng) * 0.5
    return lp(y, 6500)


def chain_jingle(dur: float, rng, count: int = 25, fc=(3000, 6000)) -> np.ndarray:
    n = ns(dur)
    y = np.zeros(n)
    m = ns(0.06)
    for _ in range(count):
        s = int(rng.uniform(0, 1) ** 1.5 * (n - m))
        f = rng.uniform(*fc)
        y[s:s + m] += modal(f, [(1, 1, 0.03), (1.6, 0.5, 0.02)], m, rng) * rng.uniform(0.2, 1)
    return lp(y, 8000)


def glass_pings(dur: float, rng, count: int = 18, fr=(2200, 6500), t60=(0.08, 0.5)) -> np.ndarray:
    n = ns(dur)
    y = np.zeros(n)
    for _ in range(count):
        s = int(rng.uniform(0, 1) ** 2.2 * n * 0.7)
        f = rng.uniform(*fr)
        T = rng.uniform(*t60)
        m = min(ns(T * 1.2), n - s)
        if m <= 0:
            continue
        y[s:s + m] += modal(f, [(1, 1, T), (2.71, 0.4, T * 0.5), (4.3, 0.15, T * 0.3)], m, rng,
                            maxf=12000) * rng.uniform(0.2, 1)
    return lp(y, 9000)


def bubbles(dur: float, rng, count: int = 8, fr=(300, 1200), size=(0.05, 0.15), shape=1.0) -> np.ndarray:
    n = ns(dur)
    y = np.zeros(n)
    for _ in range(count):
        f = rng.uniform(*fr)
        b = bubble(f, rng.uniform(*size), rng, rise=rng.uniform(1.0, 3.0))
        s = int(rng.uniform(0, 1) ** shape * max(n - len(b), 1))
        e = min(s + len(b), n)
        y[s:e] += b[:e - s] * rng.uniform(0.3, 1.0)
    return lp(y, 4000)


def splash(dur: float, rng, size: float = 1.0) -> np.ndarray:
    n = ns(dur)
    t = tvec(n)
    nz = rng.standard_normal(n)
    body = bp(nz, 1200 / size ** 0.3, 0.6) * env_points(n, [(0, 0), (0.008, 1), (0.08 * size, 0.5),
                                                            (dur, 0)]) ** 1.5
    spray = hp(nz, 3000) * env_exp(n, 0.12 * size, 0.001) * 0.4
    low = lp(nz, 300) * env_exp(n, 0.15 * size, 0.003) * 0.8 * size
    b = bubbles(dur, rng, int(6 * size) + 2, (400, 1600), (0.04, 0.1), shape=0.7)
    return lp(body + spray + low + b * 0.6, 8000)


def creak(dur: float, rng, f0: float = 45.0, f1: float = 70.0, res=(350, 900, 1700), rough: float = 0.5) -> np.ndarray:
    """Crujido de madera por fricción (stick-slip): tren de impulsos irregular + resonancias."""
    n = ns(dur)
    t = np.linspace(0, 1, n)
    rate = f0 + (f1 - f0) * (0.5 - 0.5 * np.cos(np.pi * t)) + 12 * smooth_random(n, 6, rng) * rough
    ph = phase(np.maximum(rate, 5), n, 0)
    imp = np.diff(np.floor(ph), prepend=0) > 0
    x = imp * rng.uniform(0.5, 1.0, n)
    x = x * (1 + rough * smooth_random(n, 20, rng))
    y = sum(bp(x, r, 6.0) * (1.0 / (k + 1)) for k, r in enumerate(res))
    y += bp(x, 2600, 3) * 0.2
    env = env_points(n, [(0, 0), (0.05, 1), (dur * 0.7, 0.8), (dur, 0)])
    return y * env


def crackle(dur: float, rng, density: float = 20.0, fc: float = 2500, pops: float = 0.15,
            circular: bool = False) -> np.ndarray:
    """Chisporroteo (fuego, chispas, hielo). Con circular=True sirve para bucles."""
    n = ns(dur)
    y = np.zeros(n)
    count = int(density * dur)
    for _ in range(count):
        s = int(rng.integers(0, n))
        L = ns(rng.uniform(0.001, 0.006)) + 2
        g = rng.standard_normal(L) * np.exp(-np.arange(L) / (L / 4)) * rng.uniform(0.1, 1) ** 2
        add_at(y, g, s, circular)
    if circular:
        from synth import circ_apply
        y = circ_apply(lambda v: hp(v, fc * 0.4), y, 0.05)
    else:
        y = hp(y, fc * 0.4)
    if pops:
        for _ in range(int(count * pops)):
            s = int(rng.integers(0, n))
            L = ns(0.02)
            g = lp(rng.standard_normal(L), 1200) * np.exp(-np.arange(L) / (L / 5)) * rng.uniform(0.5, 1.5)
            add_at(y, g, s, circular)
    return y


def gliss(f0: float, f1: float, dur: float, rng, shape: str = "exp", wobble: float = 0.0,
          harm: float = 0.2, breath: float = 0.05) -> np.ndarray:
    """Glissando de silbato de émbolo (slide whistle)."""
    n = ns(dur)
    t = np.linspace(0, 1, n)
    f = f0 * (f1 / f0) ** t if shape == "exp" else f0 + (f1 - f0) * t
    if wobble:
        f = f * cents(wobble * np.sin(TAU * 6 * tvec(n)))
    ph = phase(f, n)
    y = np.sin(TAU * ph) + harm * np.sin(2 * TAU * ph) + 0.3 * harm * np.sin(3 * TAU * ph)
    y += bp(rng.standard_normal(n), 2000, 1) * breath
    return y * env_points(n, [(0, 0), (0.02, 1), (dur * 0.85, 0.9), (dur, 0)])


def sparkle(dur: float, rng, count: int = 6, octave: int = 6, spread: float = 0.5, inst=inst_glock,
            vel=(0.3, 0.8), up: bool | None = None) -> np.ndarray:
    """Destellos afinados en la escala del juego."""
    n = ns(dur + 2.5)
    y = np.zeros(n)
    idxs = rng.integers(0, 8, count)
    if up is True:
        idxs = np.sort(idxs)
    elif up is False:
        idxs = np.sort(idxs)[::-1]
    for k, i in enumerate(idxs):
        s = ns(spread * (k / max(count - 1, 1) if up is not None else rng.uniform()))
        m = scale_note(int(i), octave - 1)
        sig = inst(float(mtof(m)), 0.3, float(rng.uniform(*vel)), rng)
        add_at(y, mono(sig), s)
    return y


def chime(seq, rng, inst=inst_celesta, vel: float = 0.7, extra=None) -> np.ndarray:
    """Secuencia afinada: [(nota MIDI o nombre, tiempo_s, vel_rel), ...]."""
    total = max(t for _, t, *_ in seq) + 3.0
    y = np.zeros(ns(total))
    for item in seq:
        m, t = item[0], item[1]
        v = item[2] if len(item) > 2 else 1.0
        m = note(m) if isinstance(m, str) else m
        sig = mono(inst(float(mtof(m)), 0.4, vel * v, rng, **(extra or {})))
        add_at(y, sig, ns(t))
    return y


def shimmer(dur: float, rng, f: float = 3000, rate: float = 18.0) -> np.ndarray:
    """Brillo con trémolo rápido (destellos de 4 puntas)."""
    n = ns(dur)
    t = tvec(n)
    y = sum(np.sin(TAU * f * r * t + rng.uniform(0, TAU)) * a for r, a in ((1, 1), (1.5, 0.5), (2.01, 0.3)))
    am = 0.5 + 0.5 * np.sin(TAU * rate * t)
    return y * am * env_points(n, [(0, 0), (dur * 0.15, 1), (dur, 0)]) ** 1.5


# ----------------------------------------------------------------------------
# Naturaleza
# ----------------------------------------------------------------------------

def cricket_chirp(rng, f: float = 4600, pulses: int = 3, pdur: float = 0.014, gap: float = 0.01) -> np.ndarray:
    n = ns(pulses * (pdur + gap) + 0.02)
    y = np.zeros(n)
    m = ns(pdur)
    tt = tvec(m)
    w = np.sin(np.pi * np.arange(m) / m) ** 2
    for k in range(pulses):
        fk = f * (1 + 0.01 * k)
        p = (np.sin(TAU * fk * tt) + 0.15 * np.sin(TAU * 2 * fk * tt)) * w
        s = ns(k * (pdur + gap))
        y[s:s + m] += p * (0.8 + 0.2 * rng.uniform())
    return y


def owl_hoot(rng, f: float = 380, dur: float = 0.45, bend: float = 1.08) -> np.ndarray:
    n = ns(dur)
    t = np.linspace(0, 1, n)
    fv = f * (1 + (bend - 1) * np.sin(np.pi * t)) * (1 - 0.06 * t)
    ph = phase(fv, n)
    y = np.sin(TAU * ph) + 0.08 * np.sin(2 * TAU * ph)
    y += bp(rng.standard_normal(n), f * 1.1, 3) * 0.25
    env = np.sin(np.pi * np.clip(t * 1.05, 0, 1)) ** 1.2
    return lp(y * env, 1500)


def owl_call(rng, f: float = 380) -> np.ndarray:
    """Hu… hu-hu-huuu."""
    return mix((owl_hoot(rng, f, 0.5), 0.0), (owl_hoot(rng, f * 0.97, 0.22, 1.04), 0.9, 0.8),
               (owl_hoot(rng, f * 0.97, 0.22, 1.04), 1.2, 0.8), (owl_hoot(rng, f * 0.95, 0.7, 1.06), 1.5))


def formant_src(f0, n, rng, breath=0.05, tilt=1500.0):
    src = saw(f0, n, rng.uniform())
    src = onepole(src, tilt)
    return src + rng.standard_normal(n) * breath


def crow_caw(rng, f0: float = 620, dur: float = 0.38, distant: bool = False) -> np.ndarray:
    n = ns(dur)
    t = np.linspace(0, 1, n)
    fv = f0 * (1 + 0.12 * np.sin(np.pi * t * 0.8)) * (1 - 0.1 * t)
    fv *= cents(40 * smooth_random(n, 60, rng))  # aspereza
    src = saw(fv, n, rng.uniform()) * (1 + 0.6 * np.sin(TAU * 72 * tvec(n)))
    src += rng.standard_normal(n) * 0.3
    y = bp(src, 1150, 3) * 1.0 + bp(src, 1750, 4) * 0.7 + bp(src, 2900, 5) * 0.3 + bp(src, 650, 3) * 0.4
    env = env_points(n, [(0, 0), (0.03, 1), (dur * 0.6, 0.8), (dur, 0)])
    y = hp(y * env, 350)
    if distant:
        y = lp(y, 2200)
    return y


def frog_croak(rng, fc: float = 700, rate: float = 38, dur: float = 0.3, f0: float = 130) -> np.ndarray:
    """Croar: tren de pulsos resonantes (rana pequeña) con un fondo vocal grave."""
    n = ns(dur)
    y = np.zeros(n)
    m = ns(0.022)
    tt = tvec(m)
    period = 1.0 / rate
    k = 0
    while k * period < dur - 0.02:
        s = ns(k * period * (1 + 0.05 * rng.standard_normal()))
        if s + m >= n:
            break
        f = fc * (1 + 0.04 * np.sin(k))
        p = np.sin(TAU * f * tt) * np.exp(-tt / 0.006) + 0.5 * np.sin(TAU * f * 1.9 * tt) * np.exp(-tt / 0.003)
        y[s:s + m] += p * (0.7 + 0.3 * np.sin(np.pi * k * period / dur))
        k += 1
    v = saw(f0 * (1 - 0.1 * np.linspace(0, 1, n)), n, rng.uniform())
    v = bp(v, fc * 0.8, 2) * 0.25 * np.sin(np.pi * np.linspace(0, 1, n))
    return lp(y + v, 4000)


def wind(n: int, rng, base: float = 500, spread: float = 1.2, gust_rate: float = 0.08,
         whistle: float = 0.15, circular: bool = True, q: float = 0.8) -> np.ndarray:
    """Viento: ruido rosa con un paso banda que vaga y ráfagas (periódico si circular)."""
    nz = colored_noise(n, -3.0, rng)
    cl = n if circular else None
    m = smooth_random(n, gust_rate, rng, circular_len=cl)
    f = base * 2 ** (spread * m)
    if circular:
        y = np.concatenate([nz[-ns(1.0):], nz])
        ff = np.concatenate([f[-ns(1.0):], f])
        y = sweep(y, "bp", ff, q)[ns(1.0):]
    else:
        y = sweep(nz, "bp", f, q)
    amp = 0.55 + 0.45 * smooth_random(n, gust_rate * 1.3, rng, circular_len=cl)
    y = y * amp
    if whistle:
        wf = base * 2.2 * 2 ** (0.5 * smooth_random(n, gust_rate * 0.7, rng, circular_len=cl))
        wn = colored_noise(n, 0.0, rng)
        if circular:
            w2 = np.concatenate([wn[-ns(1.0):], wn])
            wf2 = np.concatenate([wf[-ns(1.0):], wf])
            wh = sweep(w2, "bp", wf2, 25.0)[ns(1.0):]
        else:
            wh = sweep(wn, "bp", wf, 25.0)
        y += wh * whistle * 3 * np.clip(amp - 0.4, 0, 1)
    return y


def fire(n: int, rng, circular: bool = True) -> np.ndarray:
    """Fuego: rumor grave con parpadeo + chasquidos y pequeños estallidos."""
    cl = n if circular else None
    rum = colored_noise(n, -6.0, rng, lo=40, hi=500)
    rum *= 0.7 + 0.3 * smooth_random(n, 3.0, rng, circular_len=cl)
    hiss = colored_noise(n, -2.0, rng, lo=1500, hi=7000) * 0.06 * (0.6 + 0.4 * smooth_random(n, 5, rng, circular_len=cl))
    cr = crackle(n / SR, rng, density=14, fc=2600, pops=0.18, circular=circular)
    cr = circ_lp(cr, 6500) if circular else lp(cr, 6500)
    return rum * 0.12 + hiss * 0.6 + cr * 1.8


def circ_lp(x, fc):
    from synth import circ_apply
    return circ_apply(lambda v: lp(v, fc), x, 0.05)


def drip(rng, f: float = 1400, wet: bool = True) -> np.ndarray:
    """Gota: 'plink' con barrido ascendente rápido."""
    n = ns(0.12)
    t = tvec(n)
    fv = f * (1 + 1.4 * (1 - np.exp(-t / 0.012)))
    y = np.sin(TAU * phase(fv, n, rng.uniform())) * env_exp(n, 0.07, 0.0008)
    return y


# ----------------------------------------------------------------------------
# Voz "gibberish" por formantes
# ----------------------------------------------------------------------------

VOICE_F_GAIN = [1.0, 0.55, 0.25, 0.12, 0.05]


def babble(dur: float, rng, f0: float = 200, vt: str = "alto", rate: float = 8.0, shift: float = 1.0,
           prange: float = 0.3, contour: str = "statement", breath: float = 0.04, whisper: float = 0.0,
           vib_rate: float = 5.5, vib_c: float = 10.0, jitter_c: float = 15.0, rough: float = 0.0,
           vowels: str = "aeiou", cons: str = "ktpsmnlbdgrfsh", cons_p: float = 0.75,
           tilt: float = 1500.0, bw_mul: float = 1.0, syl_shape: float = 0.6) -> np.ndarray:
    """Habla inventada: sílabas con transiciones de formantes, entonación y consonantes."""
    n = ns(dur)
    k = max(1, int(round(dur * rate * rng.uniform(0.85, 1.15))))
    edges = np.linspace(0, n, k + 1)
    edges[1:-1] += rng.uniform(-0.25, 0.25, k - 1) * (n / k)
    edges = np.sort(edges).astype(int)
    centers = (edges[:-1] + edges[1:]) / 2
    vl = [vowels[rng.integers(len(vowels))] for _ in range(k)]
    # formantes
    F = np.zeros((4, n))
    B = np.zeros((4, n))
    for j in range(4):
        fv = [VOWELS[vt][v][0][j] * shift for v in vl]
        bv = [VOWELS[vt][v][2][j] * bw_mul for v in vl]
        F[j] = np.interp(np.arange(n), centers, fv)
        B[j] = np.interp(np.arange(n), centers, bv)
    from scipy.ndimage import uniform_filter1d
    F = uniform_filter1d(F, ns(0.03), axis=1, mode="nearest")
    # entonación
    acc = rng.uniform(-1, 1, k) * prange * 0.5
    x = np.linspace(0, 1, n)
    if contour == "statement":
        decl = -prange * 0.6 * x
    elif contour == "question":
        decl = prange * 0.9 * np.clip((x - 0.6) / 0.4, 0, 1) ** 2 - 0.1 * prange * x
    elif contour == "excited":
        decl = prange * 0.4 * np.sin(np.pi * x)
    else:
        decl = 0 * x
    pc = np.interp(np.arange(n), centers, acc) + decl
    pc = uniform_filter1d(pc, ns(0.04), mode="nearest")
    f0c = f0 * 2 ** pc
    f0c *= cents(vib_c * np.sin(TAU * vib_rate * tvec(n) + rng.uniform(0, TAU)))
    f0c *= cents(jitter_c * smooth_random(n, 25, rng))
    # fuente
    voiced = formant_src(f0c, n, rng, breath, tilt)
    if rough:
        voiced *= 1 + rough * smooth_random(n, 60, rng)
        voiced += rough * 0.4 * rng.standard_normal(n) * np.abs(smooth_random(n, 30, rng))
    nz = rng.standard_normal(n)
    src = voiced * (1 - whisper) + nz * whisper * 0.9
    # envolvente silábica
    env = np.zeros(n)
    for i in range(k):
        a, b = edges[i], edges[i + 1]
        L = b - a
        if L < 4:
            continue
        u = np.linspace(0, 1, L)
        env[a:b] = np.sin(np.pi * u) ** syl_shape * rng.uniform(0.7, 1.0)
    env = uniform_filter1d(env, ns(0.012), mode="nearest")
    # filtrado de formantes variable
    y = np.zeros(n)
    for j in range(4):
        y += sweep(src, "bp", F[j], F[j] / B[j]) * VOICE_F_GAIN[j]
    y *= env
    # consonantes
    for i in range(k):
        if rng.uniform() > cons_p:
            continue
        c = cons[rng.integers(len(cons))]
        a = edges[i]
        if c in "sf" or c == "h":
            L = ns(rng.uniform(0.03, 0.06))
            fc = {"s": 5500, "f": 2500, "h": 1500}[c] * shift ** 0.5
            seg = bp(rng.standard_normal(L), fc, 1.2 if c != "h" else 0.6)
            seg *= np.sin(np.pi * np.linspace(0, 1, L)) * (0.12 if c == "s" else 0.08)
        elif c in "ktpdbg":
            L = ns(0.012)
            fc = {"k": 2500, "t": 4000, "p": 900, "d": 3000, "b": 700, "g": 1800}[c]
            seg = bp(rng.standard_normal(L), fc, 1.0) * np.exp(-np.arange(L) / (L / 4)) * 0.35
            g0 = max(a - ns(0.02), 0)
            env_gap = np.linspace(1, 0.15, a - g0) if a > g0 else None
            if env_gap is not None:
                y[g0:a] *= env_gap
        else:  # nasales y líquidas: pequeño murmullo grave
            L = ns(0.04)
            seg = lp(voiced[a:a + L] if a + L <= n else np.zeros(L), 350) * 0.06 * (1 - whisper)
            seg *= np.sin(np.pi * np.linspace(0, 1, len(seg)))
            L = len(seg)
        e = min(a + L, n)
        y[a:e] += seg[:e - a]
    return hp(y, 70)


def giggle(rng, f0: float = 520, count: int = 5, vt: str = "soprano", shift: float = 1.2,
           gap: float = 0.11, syl: float = 0.07, fall: float = 0.25, breath: float = 0.12,
           vowel: str = "i") -> np.ndarray:
    """Risita: sílabas 'ji-ji-ji' cortas, con aspiración y tono que va bajando."""
    out = []
    total = count * gap + 0.3
    y = np.zeros(ns(total))
    for i in range(count):
        f = f0 * (1 - fall * i / max(count - 1, 1)) * cents(rng.uniform(-30, 30))
        L = syl * rng.uniform(0.8, 1.2)
        s = babble(L, rng, f, vt, rate=1 / L, shift=shift, prange=0.15, contour="statement",
                   breath=breath, vowels=vowel, cons="h", cons_p=1.0, vib_c=0, jitter_c=20,
                   syl_shape=0.8)
        add_at(y, s, ns(i * gap * rng.uniform(0.9, 1.1)))
        out.append(s)
    return y
