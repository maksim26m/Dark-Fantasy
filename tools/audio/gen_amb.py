"""
gen_amb.py — Ambientes de DUERMEVELA (estéreo, bucles de 60–90 s sin costura).

Uso:  python3 tools/audio/gen_amb.py [amb_bosque ...]
Salida: assets/audio/amb/<id>.ogg

Todo se construye en un búfer circular: los eventos que cruzan el final entran por
el principio, los lechos de ruido se generan en frecuencia (periódicos) y la reverb es
una convolución circular. Así el bucle no tiene costura.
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
from motifs import NANA, NANA_DUR, NANA_BPM  # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
OUT = os.path.join(ROOT, "assets", "audio", "amb")


class Amb:
    def __init__(self, name, length):
        self.name = name
        self.n = ns(length)
        self.L = length
        self.dry = np.zeros((2, self.n))
        self.send = np.zeros((2, self.n))
        self.rng = rng_for("amb", name)

    def bed(self, sig, gain=1.0, rev=0.0):
        s = stereo(sig) if sig.ndim == 2 else np.stack([sig, sig])
        self.dry += s * gain
        self.send += s * gain * rev

    def bed2(self, make, gain=1.0, rev=0.0):
        """Lecho estéreo con dos realizaciones independientes (más ancho)."""
        s = np.stack([make(self.rng), make(self.rng)])
        self.bed(s, gain, rev)

    def ev(self, sig, t, pan=0.0, gain=1.0, rev=0.3):
        s = pan_stereo(mono(sig), pan) * gain
        add_at(self.dry, s, ns(t) % self.n, circular=True)
        add_at(self.send, s * rev, ns(t) % self.n, circular=True)

    def times(self, mean_gap, jitter=0.5, start=None):
        """Instantes repartidos por todo el bucle con separación media mean_gap."""
        out = []
        t = self.rng.uniform(0, mean_gap) if start is None else start
        while t < self.L:
            out.append(t)
            t += mean_gap * (1 + jitter * self.rng.uniform(-1, 1))
        return out

    def render(self, rt=2.5, damp=0.45, target_rms=-24.0, lpf=12000.0, predelay=0.03):
        ir = make_ir(rt, predelay, damp, seed=zlib_seed(self.name))
        wet = convolve(self.send, ir, circular=True)
        y = self.dry + wet
        return master(y, circular=True, wow=0, lpf=lpf, warmth=0.6, target_rms=target_rms, max_gr=6.0)


def zlib_seed(s):
    import zlib
    return zlib.crc32(s.encode()) % 10000


# ----------------------------------------------------------------------------

def amb_bosque():
    a = Amb("amb_bosque", 80.0)
    r = a.rng
    a.bed2(lambda g: lp(wind(a.n, g, base=600, spread=0.8, gust_rate=0.06, whistle=0.02), 2500), 0.11, 0.2)
    # coro de grillos: cada grillo con su tono, ritmo y lugar
    for c in range(7):
        f = r.uniform(4200, 5200)
        pan = r.uniform(-0.9, 0.9)
        far = r.uniform(0, 1)
        gap = r.uniform(0.35, 0.8)
        pulses = int(r.integers(2, 5))
        g = (0.16 if far < 0.5 else 0.08)
        t = r.uniform(0, 1)
        while t < a.L:
            if r.uniform() < 0.85:  # a veces callan un momento
                ch = cricket_chirp(r, f * cents(r.uniform(-10, 10)), pulses)
                if far > 0.5:
                    ch = lp(ch, 3500)
                a.ev(ch, t, pan, g * r.uniform(0.7, 1.0), 0.25 + 0.3 * far)
                t += gap * r.uniform(0.9, 1.1)
            else:
                t += r.uniform(2, 5)
    # búho lejano
    for t in a.times(20, 0.3):
        a.ev(lp(owl_call(r, r.uniform(340, 400)), 1400), t, r.uniform(-0.8, 0.8), 0.1, 0.9)
    # hojas
    for t in a.times(9, 0.6):
        a.ev(lp(grains(r.uniform(0.5, 1.2), 60, r, 3000, 0.5, (0.001, 0.004)), 5500), t, r.uniform(-1, 1), 0.04, 0.3)
    return a.render(2.8, target_rms=-25)


def amb_cienaga():
    a = Amb("amb_cienaga", 80.0)
    r = a.rng
    a.bed2(lambda g: band_noise(a.n, 260, 2.0, g) * (0.8 + 0.2 * smooth_random(a.n, 0.1, g, circular_len=a.n)),
           0.06, 0.2)
    a.bed2(lambda g: lp(wind(a.n, g, base=400, spread=0.6, gust_rate=0.05, whistle=0.0), 1500), 0.1, 0.2)
    # zumbido de insectos (lecho que respira)
    n = a.n
    ins = band_noise(n, 3800, 0.6, r) * (0.5 + 0.5 * np.sin(TAU * 41.0 * tvec(n))) ** 2
    ins *= 0.6 + 0.4 * smooth_random(n, 0.08, r, circular_len=n)
    a.bed(np.stack([ins, np.roll(ins, ns(0.37))]), 0.018, 0.3)
    # ranas: individuos que croan en rachas
    for k in range(6):
        fc = r.uniform(380, 950)
        rate = r.uniform(28, 48)
        f0 = r.uniform(80, 150)
        pan = r.uniform(-0.9, 0.9)
        far = r.uniform()
        for t in a.times(r.uniform(5, 10), 0.6):
            for j in range(int(r.integers(2, 6))):
                c = frog_croak(r, fc * cents(r.uniform(-20, 20)), rate, r.uniform(0.18, 0.35), f0)
                if far > 0.6:
                    c = lp(c, 2000)
                a.ev(c, t + j * r.uniform(0.4, 0.75), pan, (0.25 if far < 0.6 else 0.12), 0.3 + 0.3 * far)
    # burbujas
    for t in a.times(1.6, 0.8):
        b = lp(bubble(r.uniform(140, 450), r.uniform(0.07, 0.18), r, r.uniform(1.5, 3)), 2500)
        a.ev(b, t, r.uniform(-0.8, 0.8), r.uniform(0.08, 0.2), 0.3)
    # mosquito que pasa
    for t in a.times(17, 0.4):
        d = 2.5
        m = ns(d)
        tt = np.linspace(0, 1, m)
        f = 560 * cents(30 * np.sin(TAU * 3 * tt))
        bz = (saw(f, m) * 0.3 + sine(f, m)) * np.sin(np.pi * tt) ** 2
        bz = lp(bz, 2500)
        p0 = r.uniform(-1, 1)
        s = np.stack([bz * np.sqrt(np.clip(0.5 - 0.5 * (p0 + (1 - 2 * tt) * 0.8), 0, 1)),
                      bz * np.sqrt(np.clip(0.5 + 0.5 * (p0 + (1 - 2 * tt) * 0.8), 0, 1))])
        add_at(a.dry, s * 0.04, ns(t), True)
    return a.render(2.4, target_rms=-25)


def amb_monte():
    a = Amb("amb_monte", 75.0)
    r = a.rng
    a.bed2(lambda g: wind(a.n, g, base=700, spread=1.4, gust_rate=0.1, whistle=0.25, q=0.7), 0.5, 0.25)
    a.bed2(lambda g: wind(a.n, g, base=1800, spread=0.8, gust_rate=0.07, whistle=0.15, q=1.5), 0.15, 0.3)
    a.bed2(lambda g: band_noise(a.n, 90, 1.5, g) * (0.6 + 0.4 * smooth_random(a.n, 0.08, g, circular_len=a.n)),
           0.12, 0.0)
    for t in a.times(11, 0.5):
        a.ev(whoosh(r.uniform(2.5, 4.0), 400, 900, r, q=0.6, peak_pos=0.4, f_mid=1600), t, r.uniform(-1, 1),
             0.18, 0.4)
    return a.render(3.5, target_rms=-22)


def amb_jardines():
    a = Amb("amb_jardines", 80.0)
    r = a.rng
    a.bed2(lambda g: wind(a.n, g, base=800, spread=0.9, gust_rate=0.07, whistle=0.3, q=1.0), 0.1, 0.3)
    a.bed2(lambda g: lp(wind(a.n, g, base=450, spread=0.6, gust_rate=0.05, whistle=0.0), 2000), 0.12, 0.2)
    for t in a.times(6, 0.6):
        a.ev(lp(grains(r.uniform(0.6, 1.4), 90, r, 3500, 0.5, (0.001, 0.004)), 5500), t, r.uniform(-1, 1), 0.035, 0.3)
    # silbidos finos entre las espinas
    for t in a.times(13, 0.5):
        n = ns(r.uniform(1.5, 3.0))
        tt = np.linspace(0, 1, n)
        f = r.uniform(1800, 2800) * cents(60 * np.sin(np.pi * tt))
        wh = sweep(colored_noise(n, 0, r), "bp", f, 40) * np.sin(np.pi * tt) ** 2
        a.ev(wh, t, r.uniform(-1, 1), 0.2, 0.5)
    # una caja de música lejanísima toca la Nana Perdida
    beat = 60 / NANA_BPM
    for t0 in (12.0, 52.0):
        tt = t0
        for m, d in zip(NANA, NANA_DUR):
            s = lp(inst_musicbox(float(mtof(m)) * cents(r.uniform(-12, 12)), 0.5, 0.6, r), 2500)
            a.ev(s, tt, -0.55, 0.05, 1.0)
            tt += d * beat * 1.08
    return a.render(3.2, target_rms=-25, lpf=8000)


def amb_cementerio():
    a = Amb("amb_cementerio", 80.0)
    r = a.rng
    a.bed2(lambda g: wind(a.n, g, base=350, spread=0.9, gust_rate=0.06, whistle=0.2, q=0.9), 0.4, 0.3)
    for t in a.times(12, 0.5):
        c = crow_caw(r, r.uniform(520, 650), r.uniform(0.3, 0.4), distant=True)
        if r.uniform() < 0.5:
            c = mix((c, 0), (crow_caw(r, r.uniform(520, 650), 0.3, True), r.uniform(0.4, 0.6), 0.8))
        a.ev(c, t, r.uniform(-1, 1), 0.12, 0.7)
    for t in (27.0, 66.0):
        n = ns(9.0)
        b = lp(risset_bell(110.0, n, r) * 2.0 + modal(110.0, [(1, 0.4, 6.0)], n, r), 1800)
        a.ev(b, t, r.uniform(-0.6, 0.6), 0.22, 1.0)
    for t in a.times(7, 0.6):
        a.ev(grains(r.uniform(0.4, 1.0), 40, r, 2500, 0.5, (0.001, 0.005)), t, r.uniform(-1, 1), 0.05, 0.3)
    return a.render(3.5, target_rms=-24)


def amb_aldea():
    a = Amb("amb_aldea", 80.0)
    r = a.rng
    fi = fire(a.n, r)
    a.bed(pan_stereo(fi, -0.35), 0.3, 0.15)
    a.bed2(lambda g: lp(wind(a.n, g, base=500, spread=0.6, gust_rate=0.05, whistle=0.0), 2500), 0.07, 0.2)
    # campanillas de viento (pentatónica de re)
    for t in a.times(5, 0.7):
        k = int(r.integers(2, 6))
        for j in range(k):
            m = scale_note(int(r.integers(0, 10)), 5)
            T = r.uniform(1.5, 3.0)
            s = modal(float(mtof(m)), [(1, 1, T), (2.76, 0.25, T * 0.4), (5.4, 0.08, T * 0.15)], ns(T * 1.2), r)
            a.ev(lp(s, 7000), t + j * r.uniform(0.08, 0.3), r.uniform(0.3, 0.8), 0.1, 0.4)
    # murmullo lejano de la taberna
    names = [("gnomo", 360, "soprano", 1.25, 11), ("gnomo", 330, "soprano", 1.2, 10),
             ("gnomo", 300, "alto", 1.15, 9), ("viejo", 150, "tenor", 1.0, 7), ("vieja", 230, "alto", 1.05, 8)]
    for t in a.times(1.3, 0.6):
        _, f0, vt, sh, rate = names[int(r.integers(len(names)))]
        b = babble(r.uniform(0.8, 2.2), r, f0 * r.uniform(0.9, 1.1), vt, rate=rate, shift=sh,
                   prange=0.4, contour=["statement", "question", "excited"][int(r.integers(3))])
        a.ev(lp(b, 1300), t, r.uniform(-0.9, 0.1), 0.06, 0.6)
    for t in a.times(25, 0.4):
        g = giggle(r, r.uniform(400, 520), 4, "alto", 1.15, 0.12, 0.07)
        a.ev(lp(g, 1400), t, r.uniform(-0.9, -0.2), 0.06, 0.7)
    return a.render(1.8, target_rms=-23)


def amb_lago():
    a = Amb("amb_lago", 72.0)
    r = a.rng
    n = a.n

    def lap(g):
        x = band_noise(n, 500, 2.5, g)
        ph = np.cumsum(np.full(n, 1.0)) / SR
        waves = np.zeros(n)
        for per in (3.0, 4.0, 4.8):
            fr = round(a.L / per) / a.L
            waves += (0.5 + 0.5 * np.sin(TAU * fr * ph + g.uniform(0, TAU))) ** 3
        return lp(x, 1400) * (0.3 + waves / 3)
    a.bed2(lap, 0.3, 0.25)
    for t in a.times(2.2, 0.8):
        a.ev(drip(r, r.uniform(900, 1800)) * 0.4, t, r.uniform(-0.9, 0.9), 0.07, 0.4)
    for c in range(4):
        f = r.uniform(4300, 5000)
        pan = r.uniform(-0.9, 0.9)
        gap = r.uniform(0.5, 0.9)
        t = r.uniform(0, 1)
        while t < a.L:
            a.ev(lp(cricket_chirp(r, f, int(r.integers(2, 4))), 4200), t, pan, 0.05, 0.5)
            t += gap * r.uniform(0.9, 1.15) + (r.uniform(2, 4) if r.uniform() < 0.1 else 0)
    for t in a.times(23, 0.4):
        a.ev(lp(frog_croak(r, r.uniform(450, 650), 34, 0.3, 100), 1800), t, r.uniform(-1, 1), 0.08, 0.7)
    return a.render(2.6, target_rms=-25)


def amb_nubes():
    a = Amb("amb_nubes", 80.0)
    r = a.rng
    a.bed2(lambda g: lp(wind(a.n, g, base=1100, spread=1.0, gust_rate=0.06, whistle=0.1, q=0.7), 6000), 0.16, 0.35)
    a.bed2(lambda g: lp(wind(a.n, g, base=300, spread=0.7, gust_rate=0.05, whistle=0.0), 1200), 0.18, 0.2)
    chords = [("F3", "A3", "C4", "E4"), ("G3", "B3", "D4", "E4"), ("D3", "A3", "C4", "F4"), ("C3", "G3", "C4", "E4")]
    t = 0.0
    k = 0
    while t < a.L:
        d = r.uniform(9, 12)
        for m in chords[k % len(chords)]:
            s = mono(inst_choir(float(mtof(note(m) + 12)), d, 0.5, r, vowel="u", attack=3.0, release=4.0,
                                voices=3))
            a.ev(lp(s, 2500), t, r.uniform(-0.6, 0.6), 0.045, 1.0)
        t += d
        k += 1
    return a.render(6.0, target_rms=-25)


def amb_castillo():
    a = Amb("amb_castillo", 80.0)
    r = a.rng
    n = a.n
    L = a.L

    def tone(f, ph=0.0):
        fa = round(f * L) / L
        return np.sin(TAU * fa * tvec(n) + ph)
    dr = (tone(41.2) + 0.7 * tone(41.45, 1) + 0.5 * tone(61.7, 2) + 0.35 * tone(82.4, 0.5) + 0.2 * tone(82.9))
    dr *= 0.7 + 0.3 * smooth_random(n, 0.05, r, circular_len=n)
    a.bed(np.stack([dr, np.roll(dr, ns(0.8))]), 0.18, 0.2)
    a.bed2(lambda g: band_noise(n, 110, 1.2, g) * (0.6 + 0.4 * smooth_random(n, 0.07, g, circular_len=n)), 0.1, 0.3)
    a.bed2(lambda g: lp(wind(n, g, base=280, spread=0.7, gust_rate=0.04, whistle=0.12), 1500), 0.12, 0.4)
    for t in a.times(3.0, 0.7):
        d = drip(r, r.uniform(800, 1700))
        a.ev(d, t, r.uniform(-0.9, 0.9), 0.12, 1.2)
        a.ev(lp(d, 2500), t + 0.31, r.uniform(-0.9, 0.9), 0.05, 1.0)  # eco
    for t in a.times(26, 0.4):
        a.ev(chain_jingle(1.2, r, 30, (1500, 3500)), t, r.uniform(-1, 1), 0.04, 1.0)
    return a.render(4.5, damp=0.4, target_rms=-24)


def amb_cueva():
    a = Amb("amb_cueva", 75.0)
    r = a.rng
    n = a.n
    a.bed2(lambda g: band_noise(n, 220, 1.0, g) * (0.7 + 0.3 * smooth_random(n, 0.08, g, circular_len=n)), 0.12, 0.2)
    a.bed2(lambda g: band_noise(n, 70, 1.2, g), 0.12, 0.0)

    def trickle(g):
        x = band_noise(n, 2200, 1.2, g)
        return x * np.abs(smooth_random(n, 25, g, circular_len=n)) ** 2
    a.bed2(trickle, 0.03, 0.5)
    for t in a.times(1.8, 0.8):
        a.ev(drip(r, r.uniform(700, 2000)), t, r.uniform(-1, 1), r.uniform(0.06, 0.15), 1.0)
    for t in a.times(30, 0.3):
        a.ev(lp(rng_rumble(r), 200), t, r.uniform(-0.5, 0.5), 0.2, 0.6)
    return a.render(3.2, damp=0.6, target_rms=-25)


def rng_rumble(r):
    n = ns(3.0)
    return lp(r.standard_normal(n), 120) * env_points(n, [(0, 0), (0.8, 1), (3.0, 0)])


AMBS = {f.__name__: f for f in (amb_bosque, amb_cienaga, amb_monte, amb_jardines, amb_cementerio, amb_aldea,
                                 amb_lago, amb_nubes, amb_castillo, amb_cueva)}


def render(name):
    y = AMBS[name]()
    d = export_ogg(os.path.join(OUT, name + ".ogg"), y, channels=2)
    return name, d


if __name__ == "__main__":
    names = sys.argv[1:] or list(AMBS)
    os.makedirs(OUT, exist_ok=True)
    with Pool(4) as pool:
        for nm, d in pool.imap_unordered(render, names):
            print(f"{nm:18s} {d:6.2f}s", flush=True)
