"""
synth.py — Motor de síntesis de DUERMEVELA.

Todo el audio del juego se genera con este módulo (numpy + scipy). Contiene:
  * osciladores con banda limitada (seno, sierra y cuadrado PolyBLEP), ruidos y FM;
  * envolventes ADSR y exponenciales, LFOs y modulación aleatoria suave;
  * filtros biquad (paso bajo / alto / banda / picos / estanterías) estáticos y con barrido;
  * chorus, unísono desafinado, wow/flutter de cinta, delay y reverb por convolución
    con una respuesta de impulso generada (cola exponencial difusa);
  * instrumentos (pad, coro con formantes, celesta, caja de música, campanas, arpa
    Karplus-Strong, flauta, fagot, pizzicato, órgano, percusión, cascabeles…);
  * un secuenciador sencillo (clase Song) y la exportación a .ogg (Vorbis -q:a 5)
    normalizada a −1 dBFS de pico.

Convenciones: SR = 44100, señales float64; mono = (n,), estéreo = (2, n).
"""
from __future__ import annotations

import os
import subprocess
import tempfile
import zlib

import numpy as np
from scipy import signal
from scipy.ndimage import maximum_filter1d, minimum_filter1d, uniform_filter1d
import soundfile as sf

SR = 44100
TAU = 2.0 * np.pi


# ----------------------------------------------------------------------------
# Utilidades básicas
# ----------------------------------------------------------------------------

def rng_for(*keys) -> np.random.Generator:
    """Generador aleatorio reproducible a partir de cualquier clave."""
    return np.random.default_rng(zlib.crc32(repr(keys).encode()))


def mtof(m):
    return 440.0 * 2.0 ** ((np.asarray(m, dtype=float) - 69.0) / 12.0)


def cents(c):
    return 2.0 ** (np.asarray(c, dtype=float) / 1200.0)


def dbamp(d):
    return 10.0 ** (np.asarray(d, dtype=float) / 20.0)


def ns(t: float) -> int:
    return max(0, int(round(t * SR)))


def tvec(n: int) -> np.ndarray:
    return np.arange(n) / SR


NOTE_NAMES = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def note(name: str) -> int:
    """'C4' -> 60, 'F#5' -> 78, 'Bb3' -> 58."""
    name = name.strip()
    pc = NOTE_NAMES[name[0].upper()]
    i = 1
    while i < len(name) and name[i] in "#b":
        pc += 1 if name[i] == "#" else -1
        i += 1
    octave = int(name[i:])
    return 12 * (octave + 1) + pc


def notes(s: str) -> list[int]:
    return [note(x) for x in s.split()]


def _farr(freq, n: int) -> np.ndarray:
    f = np.asarray(freq, dtype=float)
    if f.ndim == 0:
        return np.full(n, float(f))
    if len(f) >= n:
        return f[:n]
    return np.concatenate([f, np.full(n - len(f), f[-1])])


def phase(freq, n: int, ph0: float = 0.0) -> np.ndarray:
    """Fase acumulada (en ciclos) para una frecuencia fija o variable."""
    f = _farr(freq, n)
    ph = np.empty(n)
    ph[0] = 0.0
    np.cumsum(f[:-1] / SR, out=ph[1:])
    return ph + ph0


def fit(x: np.ndarray, n: int) -> np.ndarray:
    """Recorta o rellena con ceros hasta n muestras (último eje)."""
    m = x.shape[-1]
    if m == n:
        return x
    if m > n:
        return x[..., :n]
    pad = [(0, 0)] * (x.ndim - 1) + [(0, n - m)]
    return np.pad(x, pad)


# ----------------------------------------------------------------------------
# Osciladores
# ----------------------------------------------------------------------------

def _blep(t: np.ndarray, dt: np.ndarray) -> np.ndarray:
    y = np.zeros_like(t)
    m = t < dt
    if np.any(m):
        x = t[m] / dt[m]
        y[m] = 2 * x - x * x - 1.0
    m = t > 1.0 - dt
    if np.any(m):
        x = (t[m] - 1.0) / dt[m]
        y[m] = x * x + 2 * x + 1.0
    return y


def sine(freq, n: int, ph0: float = 0.0) -> np.ndarray:
    return np.sin(TAU * phase(freq, n, ph0))


def saw(freq, n: int, ph0: float = 0.0) -> np.ndarray:
    f = _farr(freq, n)
    ph = phase(f, n, ph0) % 1.0
    dt = np.clip(f / SR, 1e-6, 0.49)
    return 2.0 * ph - 1.0 - _blep(ph, dt)


def square(freq, n: int, duty: float = 0.5, ph0: float = 0.0) -> np.ndarray:
    f = _farr(freq, n)
    ph = phase(f, n, ph0) % 1.0
    dt = np.clip(f / SR, 1e-6, 0.49)
    y = np.where(ph < duty, 1.0, -1.0)
    y += _blep(ph, dt)
    y -= _blep((ph - duty) % 1.0, dt)
    return y - (2 * duty - 1.0)


def triangle(freq, n: int, ph0: float = 0.0) -> np.ndarray:
    # integración leaky de un cuadrado con banda limitada
    f = _farr(freq, n)
    sq = square(f, n, 0.5, ph0)
    y = np.cumsum(sq * 4.0 * f / SR)
    y = signal.lfilter([1, -1], [1, -0.9995], y)
    return y / (np.max(np.abs(y)) + 1e-9)


def fm(fc, ratio: float, index, n: int, fb: float = 0.0, ph0: float = 0.0) -> np.ndarray:
    """FM simple de dos operadores. index puede ser array (envolvente del índice)."""
    fcv = _farr(fc, n)
    mod = np.sin(TAU * phase(fcv * ratio, n, ph0))
    idx = _farr(index, n)
    return np.sin(TAU * phase(fcv, n) + idx * mod)


def white(n: int, rng=None) -> np.ndarray:
    rng = rng or np.random.default_rng(0)
    return rng.standard_normal(n)


def colored_noise(n: int, slope_db_oct: float = -3.0, rng=None,
                  lo: float = 20.0, hi: float = 20000.0) -> np.ndarray:
    """Ruido de color generado en frecuencia (periódico: sirve para bucles)."""
    rng = rng or np.random.default_rng(0)
    nf = n // 2 + 1
    f = np.fft.rfftfreq(n, 1 / SR)
    spec = rng.standard_normal(nf) + 1j * rng.standard_normal(nf)
    g = np.ones(nf)
    nz = f > 0
    g[nz] = (f[nz] / 1000.0) ** (slope_db_oct / 6.0206)
    g[~nz] = 0
    g *= 1.0 / (1 + (lo / np.maximum(f, 1e-3)) ** 4)  # paso alto suave
    g *= 1.0 / (1 + (f / hi) ** 4)
    y = np.fft.irfft(spec * g, n)
    return y / (np.std(y) + 1e-12)


def pink(n, rng=None):
    return colored_noise(n, -3.0, rng)


def brown(n, rng=None):
    return colored_noise(n, -6.0, rng)


def band_noise(n, fc, bw_oct=1.0, rng=None) -> np.ndarray:
    """Ruido de banda (periódico) centrado en fc con ancho en octavas."""
    rng = rng or np.random.default_rng(0)
    nf = n // 2 + 1
    f = np.fft.rfftfreq(n, 1 / SR)
    spec = rng.standard_normal(nf) + 1j * rng.standard_normal(nf)
    lf = np.log2(np.maximum(f, 1.0) / fc)
    g = np.exp(-0.5 * (lf / (bw_oct / 2.355)) ** 2)
    y = np.fft.irfft(spec * g, n)
    return y / (np.std(y) + 1e-12)


# ----------------------------------------------------------------------------
# Envolventes y moduladores
# ----------------------------------------------------------------------------

def adsr(gate: float, a: float = 0.01, d: float = 0.1, s: float = 0.8, r: float = 0.3,
         n: int | None = None) -> np.ndarray:
    """ADSR con curvas suaves. Longitud = gate + r (o n)."""
    ng, na, nd, nr = ns(gate), max(ns(a), 1), max(ns(d), 1), max(ns(r), 1)
    total = ng + nr if n is None else n
    env = np.zeros(total)
    i = np.arange(min(ng, total))
    x = np.clip(i / na, 0.0, 1.0)
    att = 1.0 - (1.0 - x) ** 2.2
    dec = s + (1.0 - s) * np.exp(-np.maximum(i - na, 0) / (nd / 4.6))
    sus = np.where(i < na, att, dec)
    env[: len(i)] = sus
    lvl = sus[-1] if len(sus) else 0.0
    j = np.arange(total - len(i))
    if len(j):
        rel = lvl * np.exp(-j / (nr / 5.0)) * np.clip(1.0 - j / (nr * 1.15), 0, 1)
        env[len(i):] = rel
    return env


def env_exp(n: int, t60: float, attack: float = 0.001) -> np.ndarray:
    t = tvec(n)
    e = np.exp(-6.9078 * t / max(t60, 1e-4))
    na = ns(attack)
    if na > 1:
        e[:na] *= np.linspace(0, 1, na) ** 0.7
    return e


def env_points(n: int, pts: list[tuple[float, float]]) -> np.ndarray:
    """Envolvente por puntos (tiempo en s, nivel) interpolada linealmente."""
    ts = np.array([p[0] for p in pts]) * SR
    vs = np.array([p[1] for p in pts])
    return np.interp(np.arange(n), ts, vs)


def fade(x: np.ndarray, fin: float = 0.002, fout: float = 0.01) -> np.ndarray:
    x = x.copy()
    n = x.shape[-1]
    a, b = min(ns(fin), n), min(ns(fout), n)
    if a > 1:
        x[..., :a] *= np.sin(np.linspace(0, np.pi / 2, a)) ** 2
    if b > 1:
        x[..., n - b:] *= np.cos(np.linspace(0, np.pi / 2, b)) ** 2
    return x


def smooth_random(n: int, rate: float, rng=None, circular_len: int | None = None) -> np.ndarray:
    """Modulación aleatoria suave en [-1, 1] (puntos aleatorios a 'rate' Hz interpolados)."""
    rng = rng or np.random.default_rng(0)
    k = max(int(n / SR * rate) + 4, 4)
    pts = rng.uniform(-1, 1, k)
    if circular_len:
        pts[-3:] = pts[:3]
    xs = np.linspace(0, n, k - 2)
    xp = np.concatenate([[-xs[1]], xs, [n + xs[1]]])
    y = np.interp(np.arange(n), xp, pts[: len(xp)])
    w = max(int(SR / rate / 2), 1)
    y = uniform_filter1d(y, w, mode="wrap" if circular_len else "nearest")
    return y / (np.max(np.abs(y)) + 1e-9)


def vibrato(n: int, rate: float = 5.0, depth_c: float = 10.0, delay: float = 0.3,
            rng=None, jitter_c: float = 3.0) -> np.ndarray:
    """Multiplicador de frecuencia con vibrato que entra tras 'delay' s y jitter lento."""
    rng = rng or np.random.default_rng(0)
    t = tvec(n)
    dep = np.clip((t - delay) / 0.6, 0, 1) * depth_c
    r = rate * (1 + 0.04 * smooth_random(n, 0.7, rng))
    v = dep * np.sin(TAU * np.cumsum(r) / SR + rng.uniform(0, TAU))
    v += jitter_c * smooth_random(n, 3.0, rng)
    return cents(v)


def pan_stereo(x: np.ndarray, pan: float = 0.0) -> np.ndarray:
    """Panorama de potencia constante (mono) o balance (estéreo). pan en [-1, 1]."""
    p = float(np.clip(pan, -1, 1))
    if x.ndim == 1:
        a = (p + 1) * np.pi / 4
        return np.stack([x * np.cos(a), x * np.sin(a)]) * np.sqrt(2) * 0.85
    gl = min(1.0, np.sqrt(2) * np.cos((p + 1) * np.pi / 4))
    gr = min(1.0, np.sqrt(2) * np.sin((p + 1) * np.pi / 4))
    return np.stack([x[0] * gl, x[1] * gr])


def add_at(buf: np.ndarray, sig: np.ndarray, s0: int, circular: bool = False) -> None:
    """Suma sig en buf a partir de s0. En modo circular, lo que sobra da la vuelta."""
    L = buf.shape[-1]
    m = sig.shape[-1]
    if not circular:
        if s0 >= L:
            return
        e = min(s0 + m, L)
        buf[..., s0:e] += sig[..., :e - s0]
        return
    i = 0
    while i < m:
        p = (s0 + i) % L
        k = min(L - p, m - i)
        buf[..., p:p + k] += sig[..., i:i + k]
        i += k


def stereo(x: np.ndarray) -> np.ndarray:
    return x if x.ndim == 2 else np.stack([x, x])


def mono(x: np.ndarray) -> np.ndarray:
    return x if x.ndim == 1 else x.mean(axis=0)


# ----------------------------------------------------------------------------
# Filtros
# ----------------------------------------------------------------------------

def biquad(kind: str, f: float, q: float = 0.7071, gain_db: float = 0.0):
    f = float(np.clip(f, 5.0, SR * 0.45))
    w0 = TAU * f / SR
    cw, sw = np.cos(w0), np.sin(w0)
    alpha = sw / (2 * q)
    A = 10 ** (gain_db / 40)
    if kind == "lp":
        b = [(1 - cw) / 2, 1 - cw, (1 - cw) / 2]
        a = [1 + alpha, -2 * cw, 1 - alpha]
    elif kind == "hp":
        b = [(1 + cw) / 2, -(1 + cw), (1 + cw) / 2]
        a = [1 + alpha, -2 * cw, 1 - alpha]
    elif kind == "bp":
        b = [alpha, 0.0, -alpha]
        a = [1 + alpha, -2 * cw, 1 - alpha]
    elif kind == "notch":
        b = [1, -2 * cw, 1]
        a = [1 + alpha, -2 * cw, 1 - alpha]
    elif kind == "peak":
        b = [1 + alpha * A, -2 * cw, 1 - alpha * A]
        a = [1 + alpha / A, -2 * cw, 1 - alpha / A]
    elif kind in ("ls", "hs"):
        sq = 2 * np.sqrt(A) * alpha
        if kind == "ls":
            b = [A * ((A + 1) - (A - 1) * cw + sq), 2 * A * ((A - 1) - (A + 1) * cw),
                 A * ((A + 1) - (A - 1) * cw - sq)]
            a = [(A + 1) + (A - 1) * cw + sq, -2 * ((A - 1) + (A + 1) * cw),
                 (A + 1) + (A - 1) * cw - sq]
        else:
            b = [A * ((A + 1) + (A - 1) * cw + sq), -2 * A * ((A - 1) + (A + 1) * cw),
                 A * ((A + 1) + (A - 1) * cw - sq)]
            a = [(A + 1) - (A - 1) * cw + sq, 2 * ((A - 1) - (A + 1) * cw),
                 (A + 1) - (A - 1) * cw - sq]
    else:
        raise ValueError(kind)
    b = np.array(b) / a[0]
    a = np.array(a) / a[0]
    return b, a


def filt(x: np.ndarray, kind: str, f: float, q: float = 0.7071, gain_db: float = 0.0,
         order: int = 1) -> np.ndarray:
    b, a = biquad(kind, f, q, gain_db)
    y = x
    for _ in range(order):
        y = signal.lfilter(b, a, y, axis=-1)
    return y


def lp(x, f, q=0.7071, order=1):
    return filt(x, "lp", f, q, order=order)


def hp(x, f, q=0.7071, order=1):
    return filt(x, "hp", f, q, order=order)


def bp(x, f, q=1.0, order=1):
    return filt(x, "bp", f, q, order=order)


def peak(x, f, gain_db, q=1.0):
    return filt(x, "peak", f, q, gain_db)


def shelf(x, f, gain_db, high=True):
    return filt(x, "hs" if high else "ls", f, 0.7071, gain_db)


def onepole(x, f):
    a = np.exp(-TAU * f / SR)
    return signal.lfilter([1 - a], [1, -a], x, axis=-1)


def sweep(x: np.ndarray, kind: str, f_arr, q=0.7071, block: int = 128, gain_db=0.0) -> np.ndarray:
    """Filtro biquad con frecuencia variable (por bloques, con estado continuo)."""
    if x.ndim == 2:
        return np.stack([sweep(c, kind, f_arr, q, block, gain_db) for c in x])
    n = len(x)
    f = _farr(f_arr, n)
    qv = _farr(q, n)
    y = np.empty(n)
    zi = np.zeros(2)
    for s in range(0, n, block):
        e = min(s + block, n)
        m = (s + e) // 2
        b, a = biquad(kind, f[m], qv[m], gain_db)
        y[s:e], zi = signal.lfilter(b, a, x[s:e], zi=zi)
    return y


def circ_apply(fn, x: np.ndarray, pre: float = 2.0) -> np.ndarray:
    """Aplica un proceso causal a un bucle manteniendo la continuidad circular."""
    n = x.shape[-1]
    p = min(ns(pre), n)
    ext = np.concatenate([x[..., n - p:], x], axis=-1)
    y = fn(ext)
    return y[..., p:p + n]


# ----------------------------------------------------------------------------
# Efectos
# ----------------------------------------------------------------------------

def mod_delay(x: np.ndarray, d: np.ndarray, circular: bool = False) -> np.ndarray:
    """Línea de retardo modulada con interpolación lineal (d en muestras)."""
    n = x.shape[-1]
    pos = np.arange(n) - d
    if circular:
        pos = np.mod(pos, n)
        i0 = np.floor(pos).astype(np.int64)
        fr = pos - i0
        i1 = (i0 + 1) % n
        i0 %= n
    else:
        pos = np.clip(pos, 0, n - 1.001)
        i0 = np.floor(pos).astype(np.int64)
        fr = pos - i0
        i1 = i0 + 1
    return x[..., i0] * (1 - fr) + x[..., i1] * fr


def chorus(x: np.ndarray, rate: float = 0.35, depth_ms: float = 4.0, base_ms: float = 14.0,
           mix: float = 0.45, rng=None, circular_len: bool = False) -> np.ndarray:
    """Chorus estéreo de dos voces. Devuelve estéreo."""
    rng = rng or np.random.default_rng(3)
    xs = stereo(x)
    n = xs.shape[-1]
    t = tvec(n)
    out = []
    for ch in range(2):
        ph = rng.uniform(0, TAU)
        r = rate * (1.0 + 0.17 * ch)
        if circular_len:
            r = max(1, round(r * n / SR)) * SR / n
        d = (base_ms + depth_ms * (0.5 + 0.5 * np.sin(TAU * r * t + ph))) * SR / 1000
        wet = mod_delay(xs[ch], d, circular=circular_len)
        out.append(xs[ch] * (1 - mix * 0.5) + wet * mix)
    return np.stack(out)


def wow_flutter(x: np.ndarray, wow_c: float = 4.0, wow_rate: float = 0.45,
                flutter_c: float = 0.8, flutter_rate: float = 6.5, rng=None,
                circular: bool = False) -> np.ndarray:
    """Vaivén de cinta: modulación de tono lenta (wow) y rápida (flutter), en cents."""
    rng = rng or np.random.default_rng(7)
    n = x.shape[-1]
    t = tvec(n)
    L = n / SR

    def rq(r):  # ajusta la frecuencia a un nº entero de ciclos si es bucle
        return max(1, round(r * L)) / L if circular else r

    d = np.zeros(n)
    for r, c in ((rq(wow_rate), wow_c), (rq(wow_rate * 1.618), wow_c * 0.5),
                 (rq(flutter_rate), flutter_c), (rq(flutter_rate * 1.37), flutter_c * 0.6)):
        dev = 2 ** (c / 1200) - 1  # desviación relativa de tono
        amp = dev / (TAU * r) * SR  # amplitud del retardo en muestras
        d += amp * np.sin(TAU * r * t + rng.uniform(0, TAU))
    d -= d.min()
    d += 2
    return mod_delay(x, d, circular=circular)


def saturate(x: np.ndarray, drive: float = 1.5) -> np.ndarray:
    pk = np.max(np.abs(x)) + 1e-12
    y = np.tanh(drive * x / pk) / np.tanh(drive)
    return y * pk


def make_ir(rt60: float = 3.5, predelay: float = 0.02, damp: float = 0.45,
            width: float = 1.0, early: float = 0.5, seed: int = 1,
            length: float | None = None, lowcut: float = 140.0, highcut: float = 9000.0) -> np.ndarray:
    """Respuesta de impulso estéreo: reflexiones tempranas + cola difusa exponencial
    con decaimiento dependiente de la frecuencia (los agudos mueren antes)."""
    rng = np.random.default_rng(seed)
    length = length or rt60 * 1.25 + predelay
    n = ns(length)
    t = tvec(n)
    pd = ns(predelay)
    ir = np.zeros((2, n))
    sos_lo = signal.butter(2, 600, "lp", fs=SR, output="sos")
    sos_hi = signal.butter(2, 3500, "hp", fs=SR, output="sos")
    for ch in range(2):
        nz = rng.standard_normal(n)
        low = signal.sosfilt(sos_lo, nz)
        high = signal.sosfilt(sos_hi, nz)
        mid = nz - low - high
        tail = (low * np.exp(-6.9078 * t / (rt60 * 1.15)) +
                mid * np.exp(-6.9078 * t / rt60) +
                high * np.exp(-6.9078 * t / (rt60 * damp)))
        tail *= 1 - np.exp(-t / 0.035)  # la densidad crece suavemente
        tail = np.roll(tail, pd)
        tail[:pd] = 0
        if early > 0:
            for _ in range(14):
                tt = rng.uniform(0.004, 0.09)
                k = pd // 3 + ns(tt)
                if k < n:
                    tail[k] += rng.choice([-1, 1]) * early * rng.uniform(0.4, 1.0) * np.exp(-tt / 0.05) * 3
        ir[ch] = tail
    # estrechar si width < 1
    m = ir.mean(0)
    ir = m + (ir - m) * width
    ir = hp(ir, lowcut)
    ir = lp(ir, highcut)
    ir /= np.sqrt(np.sum(ir ** 2, axis=1, keepdims=True)) + 1e-12
    return ir


def convolve(x: np.ndarray, ir: np.ndarray, circular: bool = False) -> np.ndarray:
    """Convolución estéreo (x mono o estéreo, ir estéreo). Lineal o circular."""
    xs = stereo(x)
    n = xs.shape[-1]
    if circular:
        L = n
        irf = np.fft.rfft(fit(ir, L) if ir.shape[-1] <= L else _fold(ir, L), axis=-1)
        X = np.fft.rfft(xs, axis=-1)
        y = np.fft.irfft(X * irf, L, axis=-1)
        # pequeña mezcla cruzada para un campo más envolvente
        return y
    out = np.stack([signal.oaconvolve(xs[c], ir[c]) for c in range(2)])
    return out


def _fold(x: np.ndarray, L: int) -> np.ndarray:
    out = np.zeros(x.shape[:-1] + (L,))
    for s in range(0, x.shape[-1], L):
        seg = x[..., s:s + L]
        out[..., :seg.shape[-1]] += seg
    return out


def fold_loop(x: np.ndarray, L: int) -> np.ndarray:
    """Suma la cola posterior a L sobre el principio: bucle perfectamente circular."""
    return _fold(x, L)


def delay(x: np.ndarray, time: float, feedback: float = 0.4, taps: int = 6,
          lowpass: float = 3500.0, pingpong: bool = True, circular: bool = False) -> np.ndarray:
    """Delay con repeticiones cada vez más oscuras (estéreo, ping-pong)."""
    xs = stereo(x)
    D = ns(time)
    n0 = xs.shape[-1]
    n = n0 if circular else n0 + D * taps
    out = np.zeros((2, n))
    tap = xs.copy()
    for k in range(1, taps + 1):
        tap = (circ_apply(lambda s: onepole(s, lowpass), tap, 0.05) if circular
               else onepole(tap, lowpass)) * feedback
        src = tap[::-1] if (pingpong and k % 2) else tap
        add_at(out, src, k * D, circular)
    return out


def limiter(x: np.ndarray, ceiling_db: float = -1.0, look_ms: float = 6.0,
            release_ms: float = 80.0, circular: bool = False) -> np.ndarray:
    xs = x if x.ndim == 2 else x[None]
    env = np.max(np.abs(xs), axis=0)
    c = dbamp(ceiling_db)
    g = np.minimum(1.0, c / np.maximum(env, 1e-9))
    w = ns(look_ms / 1000) * 2 + ns(release_ms / 1000)
    mode = "wrap" if circular else "nearest"
    g = minimum_filter1d(g, size=2 * w + 1, mode=mode)
    g = uniform_filter1d(g, size=max(ns(look_ms / 1000) * 2, 1), mode=mode)
    g = uniform_filter1d(g, size=max(ns(look_ms / 1000), 1), mode=mode)
    y = xs * g
    return y if x.ndim == 2 else y[0]


def normalize(x: np.ndarray, peak_db: float = -1.0) -> np.ndarray:
    p = np.max(np.abs(x))
    if p < 1e-12:
        return x
    return x * (dbamp(peak_db) / p)


def rms_db(x: np.ndarray) -> float:
    return float(20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-12))


def trim(x: np.ndarray, thresh_db: float = -55.0, tail_db: float = -70.0,
         fout: float = 0.02) -> np.ndarray:
    """Quita el silencio inicial (los SFX empiezan en seco) y el final inaudible."""
    env = np.abs(mono(x))
    pk = env.max() + 1e-12
    on = np.nonzero(env > pk * dbamp(thresh_db))[0]
    if len(on) == 0:
        return x
    s = max(on[0] - 8, 0)
    off = np.nonzero(env > pk * dbamp(tail_db))[0][-1]
    y = x[..., s:off + 1]
    return fade(y, 0.0005, min(fout, y.shape[-1] / SR / 3))


# ----------------------------------------------------------------------------
# Exportación
# ----------------------------------------------------------------------------

def export_ogg(path: str, x: np.ndarray, peak_db: float = -1.0, quality: int = 5,
               channels: int | None = None, tries: int = 6) -> float:
    """Normaliza a peak_db y codifica a Ogg Vorbis (-q:a 5) con ffmpeg.
    Vorbis desplaza los picos de forma algo errática (sobre todo en transitorios cortos),
    así que decodifica, mide y prueba varias ganancias; se queda con la que deja el pico
    decodificado más cerca de peak_db sin pasarse. Devuelve la duración en segundos."""
    import shutil
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    if channels == 1:
        x = mono(x)
    elif channels == 2:
        x = stereo(x)
    x = normalize(np.nan_to_num(x), peak_db)
    data = (x.T if x.ndim == 2 else x).astype(np.float32)
    fd, tmp = tempfile.mkstemp(suffix=".wav")
    os.close(fd)
    best_path = path + ".best.ogg"
    best = None
    g = 0.0
    try:
        for it in range(tries):
            sf.write(tmp, data * np.float32(dbamp(g)), SR, subtype="FLOAT")
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", tmp, "-c:a", "libvorbis",
                            "-q:a", str(quality), "-ar", str(SR), path], check=True)
            dec, _ = sf.read(path, always_2d=True)
            pk = 20 * np.log10(np.max(np.abs(dec)) + 1e-12)
            err = pk - peak_db
            score = abs(err) + (5.0 if err > 0.1 else 0.0)
            if best is None or score < best[0]:
                best = (score, g, pk)
                shutil.copyfile(path, best_path)
            if abs(err) <= 0.1:
                break
            g -= err * (1.0 if it < 2 else 0.5)
        shutil.move(best_path, path)
    finally:
        os.unlink(tmp)
        if os.path.exists(best_path):
            os.unlink(best_path)
    return x.shape[-1] / SR


# ----------------------------------------------------------------------------
# Síntesis modal (barras, campanas, membranas, maderas)
# ----------------------------------------------------------------------------

def modal(f0: float, partials, n: int, rng=None, attack: float = 0.0015,
          detune_c: float = 0.0, maxf: float = 15000.0) -> np.ndarray:
    """Suma de parciales sinusoidales que decaen. partials = [(ratio, amp, t60), ...]."""
    rng = rng or np.random.default_rng(0)
    t = tvec(n)
    out = np.zeros(n)
    for r, a, T in partials:
        f = f0 * r * cents(rng.uniform(-detune_c, detune_c)) if detune_c else f0 * r
        if f >= maxf or f <= 0:
            continue
        m = min(n, ns(T * 1.3) + 1)
        out[:m] += a * np.sin(TAU * f * t[:m] + rng.uniform(0, TAU)) * np.exp(-6.9078 * t[:m] / T)
    na = ns(attack)
    if na > 1:
        out[:na] *= np.linspace(0, 1, na)
    return out


def noise_burst(n: int, fc: float, q: float, t60: float, rng=None, attack=0.0005) -> np.ndarray:
    rng = rng or np.random.default_rng(0)
    x = rng.standard_normal(n) * env_exp(n, t60, attack)
    return bp(x, fc, q)


# ----------------------------------------------------------------------------
# Karplus-Strong (arpa, pizzicato, clavecín)
# ----------------------------------------------------------------------------

def karplus(f: float, n: int, t60: float, exc: np.ndarray, stretch: float = 0.5) -> np.ndarray:
    """Cuerda pulsada Karplus-Strong afinada con retardo fraccionario.
    Se calcula por bloques de un periodo (vectorizado)."""
    P = SR / f
    N = int(np.floor(P - stretch))
    fr = P - stretch - N
    if N < 3:
        N, fr = 3, 0.0
    c = np.convolve([1 - stretch, stretch], [1 - fr, fr])  # retardos N, N+1, N+2
    g = 10 ** (-3.0 / (f * t60))
    c = c * g
    off = N + 2
    y = np.zeros(n + off)
    x = np.zeros(n)
    m = min(len(exc), n)
    x[:m] = exc[:m]
    for s in range(0, n, N):
        e = min(s + N, n)
        i0, i1 = off + s, off + e
        y[i0:i1] = (x[s:e] + c[0] * y[i0 - N:i1 - N] + c[1] * y[i0 - N - 1:i1 - N - 1]
                    + c[2] * y[i0 - N - 2:i1 - N - 2])
    return y[off:]


def pluck_exc(f: float, rng, bright: float = 0.5, pos: float = 0.18) -> np.ndarray:
    P = int(SR / f) + 1
    e = rng.uniform(-1, 1, P * 2)
    e[P:] *= np.linspace(1, 0, P)
    e = lp(e, 400 + bright * 9000 + f * 2)
    d = max(1, int(P * pos))
    e[d:] -= e[:-d] * 0.9  # posición de pulsación
    return e / (np.max(np.abs(e)) + 1e-9)


# ----------------------------------------------------------------------------
# Instrumentos. Firma: inst(f, dur, vel, rng, **kw) -> mono (n,) o estéreo (2, n)
# ----------------------------------------------------------------------------

def inst_celesta(f, dur, vel=0.8, rng=None, bright=0.5):
    rng = rng or np.random.default_rng(0)
    T = float(np.clip(2.8 * (523.0 / f) ** 0.5, 0.7, 5.0))
    n = ns(min(dur + 1.2, T) + 0.4)
    parts = [(1.0, 1.0, T), (1.0011, 0.35, T * 0.9), (2.0, 0.10 + 0.15 * bright, T * 0.35),
             (3.0, 0.03 + 0.04 * bright, T * 0.18), (4.05, 0.035 * bright, T * 0.07),
             (7.2, 0.015 * bright, 0.05)]
    y = modal(f, parts, n, rng, attack=0.0018)
    y += noise_burst(n, min(f * 6, 9000), 1.5, 0.008, rng) * 0.04 * bright
    # apagador: si la nota es corta, se amortigua al soltarla
    off = ns(dur + 0.9)
    if off < n:
        y[off:] *= np.exp(-np.arange(n - off) / (0.12 * SR))
    y = lp(y, 9500)
    return y * vel ** 1.3 * 0.5


def inst_musicbox(f, dur, vel=0.8, rng=None, bright=0.6):
    rng = rng or np.random.default_rng(0)
    T = float(np.clip(3.2 * (880.0 / f) ** 0.45, 0.8, 5.0))
    n = ns(T * 1.1 + 0.1)
    parts = [(1.0, 1.0, T), (1.0023, 0.25, T * 0.8), (2.0, 0.08, T * 0.3),
             (5.93, 0.22 * bright, 0.18), (13.3, 0.06 * bright, 0.04)]
    y = modal(f, parts, n, rng, attack=0.0008)
    y += noise_burst(n, min(f * 4, 8000), 2.0, 0.006, rng) * 0.05
    y = lp(y, 10000)
    return y * vel ** 1.2 * 0.5


def inst_glock(f, dur, vel=0.8, rng=None, bright=0.5):
    rng = rng or np.random.default_rng(0)
    T = float(np.clip(3.0 * (880.0 / f) ** 0.4, 0.8, 4.0))
    n = ns(T * 1.1)
    parts = [(1.0, 1.0, T), (2.756, 0.28 * bright + 0.05, T * 0.35), (5.404, 0.08 * bright, T * 0.12),
             (8.933, 0.03 * bright, T * 0.05)]
    y = modal(f, parts, n, rng, attack=0.001)
    y += noise_burst(n, 5000, 1.2, 0.004, rng) * 0.03
    return lp(y, 10000) * vel ** 1.3 * 0.45


def inst_xylo(f, dur, vel=0.8, rng=None, bright=0.5):
    rng = rng or np.random.default_rng(0)
    T = float(np.clip(0.55 * (440.0 / f) ** 0.35, 0.15, 0.9))
    n = ns(T * 1.2 + 0.05)
    parts = [(1.0, 1.0, T), (3.0, 0.32 * bright + 0.08, T * 0.45), (6.1, 0.08 * bright, T * 0.2),
             (9.8, 0.03, T * 0.1)]
    y = modal(f, parts, n, rng, attack=0.0007)
    y += noise_burst(n, min(f * 2.5, 6000), 2.5, 0.01, rng) * 0.15  # golpe de baqueta
    y = lp(y, 7500)
    # resonador de tubo: un poco de cuerpo
    y = peak(y, f, 3.0, 4.0)
    return y * vel ** 1.2 * 0.5


def inst_marimba(f, dur, vel=0.8, rng=None, bright=0.4):
    rng = rng or np.random.default_rng(0)
    T = float(np.clip(1.2 * (330.0 / f) ** 0.5, 0.3, 2.0))
    n = ns(T * 1.2)
    parts = [(1.0, 1.0, T), (3.93, 0.25 * bright, T * 0.25), (9.2, 0.05 * bright, T * 0.08)]
    y = modal(f, parts, n, rng, attack=0.002)
    return lp(y, 6000) * vel * 0.5


def risset_bell(f, n, rng, damp=1.0):
    """Campana de Risset: parciales inarmónicos con duraciones relativas."""
    Tt = n / SR * damp
    P = [(0.56, 1.0, 1.0), (0.56, 0.67, 0.9), (0.92, 1.0, 0.65), (0.92, 1.8, 0.55),
         (1.19, 2.67, 0.325), (1.7, 1.67, 0.35), (2.0, 1.46, 0.25), (2.74, 1.33, 0.2),
         (3.0, 1.33, 0.15), (3.76, 1.0, 0.1), (4.07, 1.33, 0.075)]
    offs = [0, 1.0, 0, 1.7, 0, 0, 0, 0, 0, 0, 0]
    t = tvec(n)
    y = np.zeros(n)
    for (r, a, d), o in zip(P, offs):
        fr = f * r + o
        if fr > 14000:
            continue
        T = Tt * d
        y += a * np.sin(TAU * fr * t + rng.uniform(0, TAU)) * np.exp(-6.9078 * t / T)
    return y / 8.0


def inst_tubular(f, dur, vel=0.8, rng=None, length=7.0, bright=0.5):
    """Campana tubular: Risset centrada en la nota + golpe metálico."""
    rng = rng or np.random.default_rng(0)
    n = ns(length)
    # en la campana de Risset el tono percibido ≈ parcial 1.19-2.0; desplazamos
    y = risset_bell(f / 1.0, n, rng)
    y += modal(f, [(1.0, 0.5, length * 0.7), (2.0, 0.25, length * 0.45), (3.0, 0.12, length * 0.3),
                   (4.2, 0.08 * bright, length * 0.15)], n, rng)
    y += noise_burst(n, 3000, 1.0, 0.01, rng) * 0.05 * bright
    y = lp(y, 7000)
    return fade(y, 0.0015, 0.1) * vel * 0.5


def inst_bell_fm(f, dur, vel=0.8, rng=None, ratio=1.4, index=5.0, length=4.0, bright=0.5):
    rng = rng or np.random.default_rng(0)
    n = ns(length)
    t = tvec(n)
    idx = index * (0.15 + 0.85 * np.exp(-t / (length * 0.25))) * (0.5 + bright)
    y = fm(f, ratio, idx, n) * env_exp(n, length, 0.001)
    y = lp(y, 8000)
    return y * vel * 0.4


def inst_pad(f, dur, vel=0.7, rng=None, attack=1.2, release=2.5, voices=6, detune=14.0,
             bright=0.45, sub=0.12, vib=True):
    """Pad cálido (sierras desafinadas en unísono + filtro paso bajo con envolvente). Estéreo."""
    rng = rng or np.random.default_rng(0)
    n = ns(dur + release)
    drift = cents(4.0 * smooth_random(n, 0.25, rng)) if vib else 1.0
    out = np.zeros((2, n))
    for v in range(voices):
        dc = detune * (v / max(voices - 1, 1) * 2 - 1) + rng.uniform(-2, 2)
        w = saw(f * cents(dc) * drift, n, rng.uniform())
        out[v % 2] += w
    sb = sine(f * drift, n) * sub * voices * 0.5
    out += sb
    env = adsr(dur, attack, 1.0, 0.85, release, n)
    fc = f * (1.5 + (2.0 + 8.0 * bright) * adsr(dur, attack * 1.3, 2.0, 0.7, release, n))
    fc = np.minimum(fc, 1200 + 3800 * bright)
    out = sweep(out, "lp", fc, 0.9)
    out = lp(out, 5000)
    return out * env * (vel / voices) * 0.6


def inst_strings(f, dur, vel=0.7, rng=None, attack=0.6, release=1.4, bright=0.4):
    """Conjunto de cuerdas suave (pad con vibrato individual)."""
    rng = rng or np.random.default_rng(0)
    n = ns(dur + release)
    out = np.zeros((2, n))
    for v in range(6):
        fv = f * cents(rng.uniform(-9, 9)) * vibrato(n, 5.0 + rng.uniform(-0.6, 0.6), 9, 0.25, rng, 2)
        out[v % 2] += saw(fv, n, rng.uniform())
    env = adsr(dur, attack, 0.6, 0.9, release, n)
    out = lp(out, min(f * 6 + 800, 2500 + 3000 * bright), 0.6)
    out = hp(out, 120)
    out = peak(out, 1200, 2.0, 0.8)
    return out * env * vel * 0.12


VOWELS = {  # (F, dB, BW) para soprano / alto / tenor / bajo (tablas clásicas de formantes)
    "soprano": {
        "a": ([800, 1150, 2900, 3900, 4950], [0, -6, -32, -20, -50], [80, 90, 120, 130, 140]),
        "e": ([350, 2000, 2800, 3600, 4950], [0, -20, -15, -40, -56], [60, 100, 120, 150, 200]),
        "i": ([270, 2140, 2950, 3900, 4950], [0, -12, -26, -26, -44], [60, 90, 100, 120, 120]),
        "o": ([450, 800, 2830, 3800, 4950], [0, -11, -22, -22, -50], [70, 80, 100, 130, 135]),
        "u": ([325, 700, 2700, 3800, 4950], [0, -16, -35, -40, -60], [50, 60, 170, 180, 200]),
    },
    "alto": {
        "a": ([800, 1150, 2800, 3500, 4950], [0, -4, -20, -36, -60], [80, 90, 120, 130, 140]),
        "e": ([400, 1600, 2700, 3300, 4950], [0, -24, -30, -35, -60], [60, 80, 120, 150, 200]),
        "i": ([350, 1700, 2700, 3700, 4950], [0, -20, -30, -36, -60], [50, 100, 120, 150, 200]),
        "o": ([450, 800, 2830, 3500, 4950], [0, -9, -16, -28, -55], [70, 80, 100, 130, 135]),
        "u": ([325, 700, 2530, 3500, 4950], [0, -12, -30, -40, -64], [50, 60, 170, 180, 200]),
    },
    "tenor": {
        "a": ([650, 1080, 2650, 2900, 3250], [0, -6, -7, -8, -22], [80, 90, 120, 130, 140]),
        "e": ([400, 1700, 2600, 3200, 3580], [0, -14, -12, -14, -20], [70, 80, 100, 120, 120]),
        "i": ([290, 1870, 2800, 3250, 3540], [0, -15, -18, -20, -30], [40, 90, 100, 120, 120]),
        "o": ([400, 800, 2600, 2800, 3000], [0, -10, -12, -12, -26], [40, 80, 100, 120, 120]),
        "u": ([350, 600, 2700, 2900, 3300], [0, -20, -17, -14, -26], [40, 60, 100, 120, 120]),
    },
    "bass": {
        "a": ([600, 1040, 2250, 2450, 2750], [0, -7, -9, -9, -20], [60, 70, 110, 120, 130]),
        "e": ([400, 1620, 2400, 2800, 3100], [0, -12, -9, -12, -18], [40, 80, 100, 120, 120]),
        "i": ([250, 1750, 2600, 3050, 3340], [0, -30, -16, -22, -28], [60, 90, 100, 120, 120]),
        "o": ([400, 750, 2400, 2600, 2900], [0, -11, -21, -20, -40], [40, 80, 100, 120, 120]),
        "u": ([350, 600, 2400, 2675, 2950], [0, -20, -32, -28, -36], [40, 80, 100, 120, 120]),
    },
}


def voice_type(f):
    if f >= 380:
        return "soprano"
    if f >= 250:
        return "alto"
    if f >= 150:
        return "tenor"
    return "bass"


def formant_filter(src: np.ndarray, vowel: str, vt: str, shift: float = 1.0,
                   bw_mul: float = 1.0) -> np.ndarray:
    F, A, B = VOWELS[vt][vowel]
    y = np.zeros_like(src)
    for fq, a, bw in zip(F, A, B):
        fq = fq * shift
        if fq > SR * 0.45:
            continue
        b_, a_ = biquad("bp", fq, fq / (bw * bw_mul))
        y += signal.lfilter(b_, a_, src) * dbamp(a)
    return y


def inst_choir(f, dur, vel=0.7, rng=None, vowel="a", voices=4, attack=0.5, release=1.6,
               vtype=None, breath=0.035, vib_c=14.0, bright=0.5):
    """Coro "aah/ooh": pulsos glotales desafinados por voz + banco de formantes. Estéreo."""
    rng = rng or np.random.default_rng(0)
    n = ns(dur + release)
    vt = vtype or voice_type(f)
    out = np.zeros((2, n))
    for v in range(voices):
        fv = f * cents(rng.uniform(-9, 9)) * vibrato(n, 5.0 + rng.uniform(-0.5, 0.5), vib_c,
                                                       0.35 + rng.uniform(0, 0.3), rng, 4)
        src = saw(fv, n, rng.uniform())
        src = onepole(src, 900 + 2200 * bright)  # inclinación espectral glotal
        src += rng.standard_normal(n) * breath
        y = formant_filter(src, vowel, vt, shift=cents(rng.uniform(-40, 40)))
        av = adsr(dur, attack * rng.uniform(0.8, 1.3), 0.8, 0.9, release * rng.uniform(0.8, 1.1), n)
        out[v % 2] += y * av
    out = hp(out, 90)
    return out * vel * (1.6 / voices)


def inst_flute(f, dur, vel=0.7, rng=None, breath=0.05, vib_c=9.0, attack=0.05,
               release=0.25, harm=1.0, chiff=1.0):
    """Flauta dulce: fundamental casi pura, armónicos débiles, soplo y 'chiff' de ataque."""
    rng = rng or np.random.default_rng(0)
    n = ns(dur + release)
    fv = f * vibrato(n, 5.2, vib_c, 0.35, rng, 2.5)
    fv *= cents(-12 * np.exp(-tvec(n) / 0.03))  # pequeño ataque desde abajo
    ph = phase(fv, n, rng.uniform())
    y = (np.sin(TAU * ph) + harm * (0.16 * np.sin(2 * TAU * ph + 0.3) + 0.07 * np.sin(3 * TAU * ph + 1.1)
                                    + 0.025 * np.sin(4 * TAU * ph)))
    env = adsr(dur, attack, 0.15, 0.85, release, n)
    nz = rng.standard_normal(n)
    br = bp(nz, f * 1.0, 6.0) * 1.6 + bp(nz, min(f * 3.0, 7000), 2.0) * 0.12
    y = y * env + br * env * breath
    if chiff > 0:
        cn = min(n, ns(0.06))
        ch = bp(rng.standard_normal(cn), min(f * 2.5, 8000), 2.0) * np.exp(-np.arange(cn) / (0.012 * SR))
        y[:cn] += ch * 0.25 * chiff
    return lp(y, 7000) * vel * 0.55


def inst_ocarina(f, dur, vel=0.7, rng=None):
    return inst_flute(f, dur, vel, rng, breath=0.09, vib_c=7, attack=0.07, release=0.3, harm=0.35,
                      chiff=0.5)


def inst_bassoon(f, dur, vel=0.7, rng=None, attack=0.04, release=0.12, vib_c=6.0, reed=0.5):
    """Fagot: pulso estrecho + formantes de caña doble (~470 Hz y ~1150 Hz)."""
    rng = rng or np.random.default_rng(0)
    n = ns(dur + release)
    fv = f * vibrato(n, 5.0, vib_c, 0.4, rng, 2.0)
    fv *= cents(-25 * np.exp(-tvec(n) / 0.025))
    src = 0.6 * saw(fv, n, rng.uniform()) + 0.4 * square(fv, n, 0.32, rng.uniform())
    y = (bp(src, 480, 2.2) * 1.4 + bp(src, 1150, 3.5) * 0.7 + bp(src, 2900, 4.0) * 0.12
         + lp(src, f * 2.2) * 0.45)
    y += bp(rng.standard_normal(n), 1200, 1.5) * 0.02 * reed
    env = adsr(dur, attack, 0.12, 0.85, release, n)
    y = lp(y * env, 3800)
    return hp(y, 45) * vel * 0.7


def inst_pizz(f, dur, vel=0.8, rng=None, t60=None, voices=2, bright=0.4):
    """Pizzicato de cuerdas (Karplus-Strong corto + cuerpo de madera)."""
    rng = rng or np.random.default_rng(0)
    t60 = t60 or float(np.clip(0.9 * (196.0 / f) ** 0.5, 0.25, 1.4))
    n = ns(t60 * 1.2 + 0.05)
    y = np.zeros(n)
    for v in range(voices):
        fv = f * cents(rng.uniform(-6, 6))
        exc = pluck_exc(fv, rng, bright * 0.5, pos=0.3)
        y += karplus(fv, n, t60, exc, 0.5)
    y = peak(y, 280, 4.0, 1.2)
    y = peak(y, 520, 2.0, 1.5)
    y = lp(y, 2600 + 2500 * bright)
    y *= env_exp(n, t60 * 1.3, 0.002)
    return hp(y, 60) * vel * (1.0 / voices)


def inst_harp(f, dur, vel=0.8, rng=None, bright=0.4, t60=None):
    rng = rng or np.random.default_rng(0)
    t60 = t60 or float(np.clip(4.5 * (220.0 / f) ** 0.6, 0.8, 7.0))
    n = ns(min(t60, dur + 3.0) * 1.1 + 0.1)
    exc = pluck_exc(f, rng, bright, pos=0.12)
    y = karplus(f, n, t60, exc, 0.5)
    y = peak(y, 200, 2.0, 1.0)
    y = lp(y, 5200)
    y = fade(y, 0.0008, 0.05)
    return hp(y, 50) * vel ** 1.2 * 1.1


def inst_harpsichord(f, dur, vel=0.8, rng=None):
    rng = rng or np.random.default_rng(0)
    t60 = float(np.clip(3.0 * (220.0 / f) ** 0.5, 0.7, 5.0))
    n = ns(min(t60, dur + 0.5) + 0.2)
    exc = pluck_exc(f, rng, 0.95, pos=0.08)
    y = karplus(f, n, t60, exc, 0.35)
    exc2 = pluck_exc(f * 2.0006, rng, 0.9, pos=0.1)
    y += karplus(f * 2.0006, n, t60 * 0.7, exc2, 0.4) * 0.35  # registro de 4'
    off = ns(dur + 0.05)
    if off < n:  # el apagador corta la cuerda
        y[off:] *= np.exp(-np.arange(n - off) / (0.05 * SR))
    y = peak(y, 2500, -3.0, 0.8)
    y = lp(y, 7000)
    return hp(y, 80) * vel * 1.1


def inst_organ(f, dur, vel=0.7, rng=None, stops=None, attack=0.06, release=0.35, trem=0.0,
               bright=0.5):
    """Órgano de tubos (registros como armónicos; leve desafinación entre filas)."""
    rng = rng or np.random.default_rng(0)
    stops = stops or [(0.5, 0.5), (1, 1.0), (2, 0.55), (3, 0.18 * bright), (4, 0.25 * bright),
                      (6, 0.06 * bright), (8, 0.05 * bright)]
    n = ns(dur + release)
    y = np.zeros(n)
    drift = cents(1.5 * smooth_random(n, 0.3, rng))
    for r, a in stops:
        fr = f * r
        if fr > 9000:
            continue
        fv = fr * cents(rng.uniform(-3, 3)) * drift
        ph = phase(fv, n, rng.uniform())
        # tubo flautado: casi seno, con un poco de 2.º armónico
        y += a * (np.sin(TAU * ph) + 0.12 * np.sin(2 * TAU * ph + 0.4))
    env = adsr(dur, attack, 0.2, 0.92, release, n)
    nz = rng.standard_normal(n)
    wind = bp(nz, min(f * 3, 6000), 1.0) * 0.03 * np.exp(-tvec(n) / 0.08) + bp(nz, f * 2, 8) * 0.01
    y = y * env + wind * env
    if trem:
        y *= 1 + trem * np.sin(TAU * 5.6 * tvec(n))
    return lp(y, 6500) * vel * 0.25


def inst_bass(f, dur, vel=0.7, rng=None, attack=0.02, release=0.4):
    """Bajo suave (seno + 2.º armónico, como un contrabajo sintético redondo)."""
    rng = rng or np.random.default_rng(0)
    n = ns(dur + release)
    ph = phase(f * vibrato(n, 4.5, 3, 0.5, rng, 1.0), n, rng.uniform())
    y = np.sin(TAU * ph) + 0.3 * np.sin(2 * TAU * ph) + 0.08 * np.sin(3 * TAU * ph)
    env = adsr(dur, attack, 0.4, 0.75, release, n)
    return lp(y * env, 1200) * vel * 0.6


def inst_crystal(f, dur, vel=0.7, rng=None, release=3.0, bright=0.5):
    """'FX Crystal' estilo GM: campanilla FM brillante + cola de pad sinusoidal."""
    rng = rng or np.random.default_rng(0)
    n = ns(dur + release)
    t = tvec(n)
    idx = 2.2 * np.exp(-t / 0.35) + 0.25
    bell = fm(f, 3.0, idx, n) * env_exp(n, 2.2, 0.001)
    spark = np.sin(TAU * f * 4.0 * t) * env_exp(n, 0.25, 0.001) * 0.25 * bright
    body = (sine(f * cents(-6), n) + sine(f * cents(6), n)) * 0.25 * adsr(dur, 0.25, 0.5, 0.6, release, n)
    y = (bell * 0.6 + spark + body)
    y = lp(y, 9000)
    return y * vel * 0.45


def inst_atmosphere(f, dur, vel=0.7, rng=None):
    """'FX Atmosphere': pulsación tipo arpa + pad cálido detrás. Estéreo."""
    rng = rng or np.random.default_rng(0)
    p = inst_harp(f, dur, vel, rng, bright=0.7)
    pad = inst_pad(f, dur, vel * 0.5, rng, attack=0.4, release=1.8, voices=4, detune=10, bright=0.35,
                   sub=0.2)
    n = max(len(p), pad.shape[-1])
    return fit(stereo(p), n) * 0.9 + fit(pad, n)


def inst_goblins(f, dur, vel=0.6, rng=None, release=2.0):
    """'FX Goblins': pad que crece despacio con un formante que se tambalea. Estéreo."""
    rng = rng or np.random.default_rng(0)
    n = ns(dur + release)
    t = tvec(n)
    out = np.zeros((2, n))
    for ch in range(2):
        fv = f * cents(rng.uniform(-10, 10) + 18 * np.sin(TAU * 0.27 * t + rng.uniform(0, TAU)))
        src = 0.6 * saw(fv, n, rng.uniform()) + 0.4 * square(fv * 1.002, n, 0.4, rng.uniform())
        fc = 700 * 2 ** (0.9 * np.sin(TAU * (0.33 + 0.07 * ch) * t + rng.uniform(0, TAU)))
        y = sweep(src, "bp", fc, 3.5) * 2.0 + lp(src, f * 1.5) * 0.3
        out[ch] = y
    env = adsr(dur, min(dur * 0.6, 2.5), 1.0, 0.9, release, n)
    out = lp(out, 3500)
    return out * env * vel * 0.4


def inst_drum(f=150.0, dur=0.5, vel=0.8, rng=None, snare=0.0, slap=0.5, t60=0.35):
    """Tambor de cuento (membrana modal + parche + bordón opcional)."""
    rng = rng or np.random.default_rng(0)
    n = ns(t60 * 1.6 + 0.05)
    t = tvec(n)
    pitch = 1.0 + 0.25 * np.exp(-t / 0.02)
    y = np.zeros(n)
    for r, a, T in [(1.0, 1.0, t60), (1.59, 0.45, t60 * 0.6), (2.14, 0.3, t60 * 0.45),
                    (2.65, 0.18, t60 * 0.35), (3.16, 0.1, t60 * 0.25)]:
        y += a * np.sin(TAU * phase(f * r * pitch, n, rng.uniform())) * np.exp(-6.9 * t / T)
    y += noise_burst(n, 1800, 0.8, 0.02, rng) * slap * 0.8
    if snare:
        sn = hp(rng.standard_normal(n), 2500) * env_exp(n, 0.18, 0.002)
        y += lp(sn, 7000) * snare * 0.5
    return lp(y, 7000) * vel * 0.6


def inst_kick(f=55.0, dur=0.6, vel=0.8, rng=None, t60=0.7):
    """Bombo grave y redondo."""
    rng = rng or np.random.default_rng(0)
    n = ns(t60 * 1.3)
    t = tvec(n)
    fv = f * (1 + 0.9 * np.exp(-t / 0.035))
    y = np.sin(TAU * phase(fv, n)) * env_exp(n, t60, 0.002)
    y += lp(rng.standard_normal(n), 300) * env_exp(n, 0.06, 0.001) * 0.4
    y += noise_burst(n, 900, 1.0, 0.008, rng) * 0.08
    return lp(y, 2500) * vel


def inst_timpani(f, dur, vel=0.8, rng=None, t60=2.0):
    rng = rng or np.random.default_rng(0)
    n = ns(t60 * 1.2)
    y = modal(f, [(1.0, 1.0, t60), (1.504, 0.5, t60 * 0.7), (1.742, 0.25, t60 * 0.5),
                  (2.0, 0.25, t60 * 0.5), (2.245, 0.12, t60 * 0.3), (2.494, 0.1, t60 * 0.25)], n, rng,
              attack=0.003)
    y += lp(rng.standard_normal(n), 500) * env_exp(n, 0.08, 0.002) * 0.25
    return lp(y, 3500) * vel * 0.6


def inst_woodblock(f=900.0, dur=0.1, vel=0.8, rng=None):
    rng = rng or np.random.default_rng(0)
    n = ns(0.18)
    y = modal(f, [(1.0, 1.0, 0.06), (2.4, 0.4, 0.03), (4.1, 0.2, 0.015)], n, rng, attack=0.0005)
    y += noise_burst(n, f * 2, 3, 0.004, rng) * 0.2
    return lp(y, 6000) * vel * 1.2


def jingle(n, rng, f=None):
    f = f or rng.uniform(3800, 6500)
    return modal(f, [(1.0, 1.0, 0.09), (1.47, 0.6, 0.06), (2.09, 0.4, 0.04), (2.83, 0.2, 0.03)],
                 n, rng, attack=0.0004, maxf=14000)


def inst_bells_sleigh(f=0, dur=0.3, vel=0.7, rng=None, count=7, spread=0.035):
    """Cascabeles: ráfaga de pequeñas sonajas metálicas."""
    rng = rng or np.random.default_rng(0)
    n = ns(dur + 0.25)
    y = np.zeros(n)
    m = ns(0.2)
    for _ in range(count):
        s = ns(abs(rng.normal(0, spread)))
        if s + m < n:
            y[s:s + m] += jingle(m, rng) * rng.uniform(0.4, 1.0)
    return lp(hp(y, 2500), 9000) * vel * 0.7


def inst_shaker(f=0, dur=0.15, vel=0.6, rng=None):
    rng = rng or np.random.default_rng(0)
    n = ns(dur + 0.05)
    e = env_points(n, [(0, 0), (0.012, 1), (dur * 0.6, 0.3), (dur + 0.05, 0)])
    y = bp(rng.standard_normal(n), 5500, 1.2) * e
    return lp(y, 9000) * vel * 0.3


def bubble(f0: float = 400.0, dur: float = 0.12, rng=None, rise: float = 2.5) -> np.ndarray:
    """Burbuja: seno con barrido ascendente y caída rápida (agua, ciénaga, caldero)."""
    rng = rng or np.random.default_rng(0)
    n = ns(dur)
    t = tvec(n)
    f = f0 * (1 + rise * (t / dur) ** 1.3)
    y = np.sin(TAU * phase(f, n, rng.uniform())) * env_exp(n, dur * 0.9, 0.003)
    return y


def inst_bubble(f, dur, vel=0.6, rng=None):
    return lp(bubble(f, 0.09 + 0.1 * (300 / f), rng), 3000) * vel * 0.5


INSTRUMENTS = {
    "celesta": inst_celesta, "musicbox": inst_musicbox, "glock": inst_glock, "xylo": inst_xylo,
    "marimba": inst_marimba, "tubular": inst_tubular, "bell": inst_bell_fm, "pad": inst_pad,
    "strings": inst_strings, "choir": inst_choir, "flute": inst_flute, "ocarina": inst_ocarina,
    "bassoon": inst_bassoon, "pizz": inst_pizz, "harp": inst_harp, "harpsichord": inst_harpsichord,
    "organ": inst_organ, "bass": inst_bass, "crystal": inst_crystal, "atmosphere": inst_atmosphere,
    "goblins": inst_goblins, "drum": inst_drum, "kick": inst_kick, "timpani": inst_timpani,
    "woodblock": inst_woodblock, "sleigh": inst_bells_sleigh, "shaker": inst_shaker,
    "bubble": inst_bubble,
}


# ----------------------------------------------------------------------------
# Secuenciador
# ----------------------------------------------------------------------------

class Track:
    def __init__(self, inst, gain=1.0, pan=0.0, rev=0.3, dly=0.0, chorus=0.0, hp=0.0, lp=0.0,
                 human_t=0.008, human_v=0.06, detune_c=3.0, width=1.0, **params):
        self.inst = INSTRUMENTS[inst] if isinstance(inst, str) else inst
        self.gain, self.pan, self.rev, self.dly = gain, pan, rev, dly
        self.chorus, self.hp, self.lp = chorus, hp, lp
        self.human_t, self.human_v, self.detune_c, self.width = human_t, human_v, detune_c, width
        self.params = params
        self.events = []  # (beat, dur_beats, midi, vel, pan, params)


class Song:
    """Secuenciador sencillo: pistas con notas MIDI en tiempos de pulso (beats)."""

    def __init__(self, bpm: float, bpb: int = 4, seed: int = 0, name: str = "song"):
        self.bpm, self.bpb, self.name = bpm, bpb, name
        self.tracks: dict[str, Track] = {}
        self.rng = rng_for(name, seed)
        self.hits = []  # sonidos ya renderizados: (beat, señal, gain, pan, rev)

    # tiempo
    def sec(self, beats: float) -> float:
        return beats * 60.0 / self.bpm

    def bar(self, b: float) -> float:
        return b * self.bpb

    def track(self, name, inst, **kw) -> Track:
        self.tracks[name] = Track(inst, **kw)
        return self.tracks[name]

    def add(self, tr: str, beat: float, dur: float, midi, vel: float = 0.75, pan=None, **params):
        if isinstance(midi, str):
            midi = note(midi)
        self.tracks[tr].events.append((beat, dur, midi, vel, pan, params))

    def chord(self, tr, beat, dur, midis, vel=0.7, strum=0.0, **params):
        if isinstance(midis, str):
            midis = notes(midis)
        for i, m in enumerate(midis):
            self.add(tr, beat + i * strum, dur, m, vel, **params)

    def seq(self, tr: str, beat: float, text: str, vel: float = 0.75, transpose: int = 0,
            stretch: float = 1.0, legato: float = 1.0, **params) -> float:
        """Melodía en texto: 'A4/0.5 D5/0.5 E5 G#5/1.5 r/1 ...' (dur en pulsos, por defecto 1).
        Sufijo @v para la dinámica: 'E5/2@0.9'. Devuelve el pulso final."""
        b = beat
        for tok in text.split():
            v = vel
            if "@" in tok:
                tok, vs = tok.split("@")
                v = float(vs)
            if "/" in tok:
                nm, ds = tok.split("/")
                d = float(ds)
            else:
                nm, d = tok, 1.0
            d *= stretch
            if nm.lower() not in ("r", "-"):
                self.add(tr, b, d * legato, note(nm) + transpose, v, **params)
            b += d
        return b

    def swing(self, amount: float = 0.08, tracks=None, grid: float = 0.5):
        """Desplaza las notas a contratiempo (de la subdivisión grid) para dar swing."""
        for name, tr in self.tracks.items():
            if tracks and name not in tracks:
                continue
            ev = []
            for e in tr.events:
                b = e[0]
                if abs((b / grid) % 2 - 1) < 1e-6:
                    b += amount
                ev.append((b,) + tuple(e[1:]))
            tr.events = ev

    def hit(self, beat, sig, gain=1.0, pan=0.0, rev=0.3):
        self.hits.append((beat, sig, gain, pan, rev))

    def render(self, length_beats: float, ir=None, loop: bool = True, tail: float = 9.0,
               wow: float = 3.5, master_lp: float = 12500.0, verbose: bool = False,
               rev_gain: float = 1.0, dly_time: float | None = None, warmth: float = 1.0,
               target_rms: float = -19.0):
        """Mezcla todas las pistas. Con loop=True todo es circular (longitud exacta
        length_beats): las colas y la reverb del final entran por el principio."""
        L = ns(self.sec(length_beats))
        N = L if loop else L + ns(tail)
        dry = np.zeros((2, N))
        send = np.zeros((2, N))
        dsend = np.zeros((2, N))
        for tname, tr in self.tracks.items():
            if not tr.events:
                continue
            buf = np.zeros((2, N))
            trng = rng_for(self.name, tname)
            for (beat, dur, midi, vel, pan, params) in tr.events:
                bt = beat + (trng.normal(0, tr.human_t * self.bpm / 60) if tr.human_t else 0)
                s0 = ns(self.sec(max(bt, 0)))
                f = mtof(midi) * cents(trng.uniform(-tr.detune_c, tr.detune_c))
                v = vel * (1 + trng.uniform(-tr.human_v, tr.human_v))
                p = dict(tr.params)
                p.update(params)
                sig = tr.inst(float(f), self.sec(dur), float(np.clip(v, 0.05, 1.2)), trng, **p)
                sig = pan_stereo(sig, tr.pan if pan is None else pan)
                add_at(buf, sig, s0, loop)

            def proc(b, tr=tr, trng=trng):
                if tr.hp:
                    b = hp(b, tr.hp)
                if tr.lp:
                    b = lp(b, tr.lp)
                return b
            if tr.hp or tr.lp:
                buf = circ_apply(proc, buf, 0.5) if loop else proc(buf)
            if tr.chorus:
                buf = chorus(buf, mix=tr.chorus, rng=trng, circular_len=loop)
            if tr.width != 1.0:
                m = buf.mean(0)
                buf = m + (buf - m) * tr.width
            buf *= tr.gain
            if verbose:
                print(f"  {tname:12s} {len(tr.events):4d} notas  rms {rms_db(buf):6.1f} dB")
            dry += buf
            send += buf * tr.rev
            if tr.dly:
                dsend += buf * tr.dly
        for (beat, sig, gain, pan, rev) in self.hits:
            s0 = ns(self.sec(beat))
            sg = pan_stereo(sig, pan) * gain
            add_at(dry, sg, s0, loop)
            add_at(send, sg * rev, s0, loop)
        ir = make_ir(3.8, 0.03, 0.45, seed=11) if ir is None else ir
        if np.any(dsend):
            dt = dly_time or self.sec(0.75)
            send += delay(dsend, dt, 0.45, 6, 3200, circular=loop)[:, :N] * 0.9
            dry += delay(dsend, dt, 0.45, 6, 3200, circular=loop)[:, :N] * 0.5
        wet = convolve(send, ir, circular=loop)[:, :N] * rev_gain
        mix = dry + wet
        return master(mix, circular=loop, wow=wow, lpf=master_lp, warmth=warmth,
                      target_rms=target_rms)


def master(x: np.ndarray, circular: bool = True, wow: float = 3.5, lpf: float = 12500.0,
           warmth: float = 1.0, target_rms: float = -19.0, max_gr: float = 4.0) -> np.ndarray:
    """Cadena de master: color cálido, wow/flutter, saturación suave y limitador."""
    def proc(s):
        s = hp(s, 30)
        s = lp(s, lpf)
        s = shelf(s, 7000, -1.5 * warmth, True)
        return shelf(s, 180, 0.5 * warmth, False)
    y = circ_apply(proc, x, 1.0) if circular else proc(x)
    if wow:
        y = wow_flutter(y, wow_c=wow, flutter_c=wow * 0.18, circular=circular)
    pk = np.max(np.abs(y)) + 1e-12
    r = np.sqrt(np.mean(y ** 2)) + 1e-12
    g = min(dbamp(target_rms) / r, dbamp(-1.0) / pk * dbamp(max_gr))
    y = y * g
    y = np.tanh(0.6 * y) / 0.6  # saturación de cinta muy suave
    y = limiter(y, -1.3, circular=circular)
    return normalize(y, -1.0)
