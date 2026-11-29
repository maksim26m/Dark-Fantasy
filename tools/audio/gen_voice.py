"""
gen_voice.py — Voces "gibberish" de DUERMEVELA (murmullos de 0,3–0,8 s).

Uso:  python3 tools/audio/gen_voice.py [personaje ...]
Salida: assets/audio/voice/<personaje>_<1..6>.ogg (mono)

Cada personaje tiene un tono, un ritmo silábico, un tracto vocal (tabla de formantes y
desplazamiento) y un tratamiento propio: el caballero suena dentro de un yelmo, la
Madre Ciénaga borbotea, el peregrino susurra, el Rey habla grave y lento…
"""
from __future__ import annotations

import os
import sys
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import numpy as np  # noqa: E402
from scipy import signal  # noqa: E402

from synth import (SR, TAU, export_ogg, rng_for, trim, lp, hp, peak, tvec, ns, dbamp,  # noqa: E402
                   add_at, smooth_random)
from fxlib import babble, giggle, room, bubbles, mix  # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
OUT = os.path.join(ROOT, "assets", "audio", "voice")

TAIL = 0.09  # cola de reverb (s): los murmullos se encadenan en los diálogos
CONTOURS = ["statement", "question", "excited", "statement", "flat", "question"]

CHARS = {
    # tono (Hz), duración (s), tracto, sílabas/s, desplazamiento de formantes, rango de entonación…
    "gnomo": dict(f0=(320, 400), dur=(0.3, 0.55), vt="soprano", rate=12.0, shift=1.25, prange=0.55,
                  breath=0.05, vib_c=8, jitter_c=15, tilt=2200),
    "ormund": dict(f0=(95, 112), dur=(0.5, 0.7), vt="bass", rate=6.0, shift=0.95, prange=0.35,
                   breath=0.15, vib_rate=6.3, vib_c=55, jitter_c=30, tilt=1200),
    "duende": dict(f0=(240, 290), dur=(0.35, 0.6), vt="alto", rate=9.5, shift=1.15, prange=0.6,
                   breath=0.1, rough=0.55, tilt=2000),
    "bruja": dict(f0=(210, 245), dur=(0.25, 0.35), vt="alto", rate=8.0, shift=1.05, prange=0.45,
                  breath=0.08, tilt=1800),
    "caballero": dict(f0=(105, 122), dur=(0.4, 0.6), vt="tenor", rate=6.5, shift=0.95, prange=0.3,
                      breath=0.04, tilt=1400),
    "peregrino": dict(f0=(130, 148), dur=(0.4, 0.7), vt="tenor", rate=7.0, shift=1.0, prange=0.3,
                      breath=0.3, whisper=0.75, tilt=1500),
    "madre_cienaga": dict(f0=(160, 185), dur=(0.45, 0.7), vt="alto", rate=7.0, shift=0.9, prange=0.4,
                          breath=0.12, vib_rate=14.0, vib_c=70, tilt=1300),
    "rey": dict(f0=(72, 84), dur=(0.55, 0.68), vt="bass", rate=4.5, shift=0.85, prange=0.25, breath=0.06,
                tilt=900, vib_c=6),
    "cartografo": dict(f0=(190, 215), dur=(0.35, 0.65), vt="tenor", rate=10.0, shift=1.1, prange=0.5,
                       breath=0.05, tilt=1700),
}


def comb(x, delay_s, fb):
    D = max(1, ns(delay_s))
    a = np.zeros(D + 1)
    a[0] = 1.0
    a[D] = -fb
    return signal.lfilter([1.0], a, x)


def voice(name, k):
    c = dict(CHARS[name])
    rng = rng_for("voice", name, k)
    f0 = rng.uniform(*c.pop("f0"))
    dur = rng.uniform(*c.pop("dur"))
    contour = CONTOURS[k % len(CONTOURS)]
    y = babble(dur, rng, f0, contour=contour, **c)
    if name == "gnomo":
        y = room(lp(y, 7000), 0.4, 0.12, tail=TAIL)
    elif name == "ormund":
        y *= 1 + 0.25 * np.sin(TAU * 6.3 * tvec(len(y)) + 0.5)  # temblor de anciano
        y = room(lp(y, 4200), 0.7, 0.18, tail=TAIL)
    elif name == "duende":
        y = room(lp(y, 5500), 0.4, 0.12, tail=TAIL)
    elif name == "bruja":
        g = giggle(rng, rng.uniform(400, 450), 2 + k % 2, "alto", 1.1, gap=0.07, syl=0.05, fall=0.25,
                   breath=0.2, vowel="e")
        g = trim(g, -45, -45, 0.01)
        y = mix((y, 0), (g * 0.8, dur - 0.03))
        y = room(lp(y, 6500), 0.5, 0.15, tail=TAIL)
    elif name == "caballero":
        y = comb(y, 0.0027, 0.55) * 0.5  # resonancia de yelmo
        y = y * (1 + 0.2 * np.sin(TAU * 87 * tvec(len(y))))
        y = peak(y, 1800, 5.0, 3.0)
        dl = np.concatenate([np.zeros(ns(0.07)), y]) * 0.3
        y = mix(y, dl)
        y = room(lp(y, 5500), 0.9, 0.25, tail=TAIL)
    elif name == "peregrino":
        y = room(lp(y, 5000), 0.6, 0.18, tail=TAIL)
    elif name == "madre_cienaga":
        b = bubbles(dur, rng, 5, (180, 480), (0.05, 0.12)) * 0.35
        y = mix(y, b)
        y = room(lp(y, 3500), 0.6, 0.2, tail=TAIL)
    elif name == "rey":
        y = room(lp(y, 3000), 2.0, 0.35, tail=0.12)
    elif name == "cartografo":
        y = peak(y, 260, 6.0, 2.0)  # nasal
        y = peak(y, 1100, -5.0, 1.5)
        y = room(lp(y, 6500), 0.4, 0.12, tail=TAIL)
    return trim(y, -50, -60, 0.06)


def render(name):
    out = []
    for k in range(6):
        y = voice(name, k)
        fn = f"{name}_{k + 1}.ogg"
        d = export_ogg(os.path.join(OUT, fn), y, channels=1)
        out.append((fn, d))
    return out


if __name__ == "__main__":
    names = sys.argv[1:] or list(CHARS)
    os.makedirs(OUT, exist_ok=True)
    with Pool(4) as pool:
        for res in pool.imap(render, names):
            for f, d in res:
                print(f"{f:26s} {d:5.2f}s")
