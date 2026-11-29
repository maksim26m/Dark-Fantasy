"""
analyze.py — Control de calidad del audio de DUERMEVELA.

Uso:
  python3 tools/audio/analyze.py [carpeta_o_archivos...] [--png salida.png] [--sheet salida.png]
                                 [--loop] [--json informe.json]

Para cada .ogg/.wav: duración, canales, pico y RMS (dBFS), silencio inicial, DC,
muestras saturadas, clics (picos de agudos muy por encima de su entorno) y, si
--loop, el salto en la costura final→inicio. --png dibuja un espectrograma
(log-frecuencia) por archivo; --sheet hace una hoja de contactos de todos.
"""
from __future__ import annotations

import glob
import json
import os
import sys

import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw
from scipy import signal
from scipy.ndimage import uniform_filter1d

SR = 44100

_CMAP = np.array([[0, 0, 4], [28, 16, 68], [79, 18, 123], [129, 37, 129], [181, 54, 122],
                  [229, 80, 100], [251, 135, 97], [254, 194, 135], [252, 253, 191]], float)


def cmap(v):
    v = np.clip(v, 0, 1) * (len(_CMAP) - 1)
    i = np.floor(v).astype(int)
    i = np.clip(i, 0, len(_CMAP) - 2)
    f = (v - i)[..., None]
    return (_CMAP[i] * (1 - f) + _CMAP[i + 1] * f).astype(np.uint8)


def load(path):
    x, sr = sf.read(path, always_2d=True)
    return x.T, sr


def clicks(x, sr, k=10.0):
    """Cuenta transitorios de agudos aislados (posibles clics)."""
    m = x.mean(0)
    sos = signal.butter(2, 7000, "hp", fs=sr, output="sos")
    h = np.abs(signal.sosfilt(sos, m))
    loc = np.sqrt(np.maximum(uniform_filter1d(h ** 2, int(0.05 * sr)), 0)) + 1e-5
    cand = np.nonzero((h > k * loc) & (h > 0.03))[0]
    if len(cand) == 0:
        return 0, []
    ev = [cand[0]]
    for c in cand[1:]:
        if c - ev[-1] > sr * 0.02:
            ev.append(c)
    return len(ev), [round(e / sr, 3) for e in ev[:8]]


def seam(x, sr):
    """Salto en la costura de un bucle comparado con la variación típica entre muestras."""
    d = np.abs(np.diff(x, axis=1))
    typ = np.percentile(d, 99.5) + 1e-9
    jump = np.max(np.abs(x[:, 0] - x[:, -1]))
    # clics alrededor de la costura: concatenamos fin + inicio
    w = int(0.4 * sr)
    cat = np.concatenate([x[:, -w:], x[:, :w]], axis=1)
    n, _ = clicks(cat, sr)
    return float(jump / typ), n


def stats(path, loop=False):
    x, sr = load(path)
    n = x.shape[1]
    m = np.abs(x).max(0)
    pk = m.max()
    lead = np.nonzero(m > pk * 10 ** (-50 / 20))[0]
    st = {
        "file": os.path.basename(path),
        "dur": round(n / sr, 3),
        "ch": x.shape[0],
        "sr": sr,
        "peak_db": round(20 * np.log10(pk + 1e-12), 2),
        "rms_db": round(20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-12), 2),
        "lead_ms": round((lead[0] if len(lead) else 0) / sr * 1000, 1),
        "dc": round(float(np.abs(x.mean(1)).max()), 5),
        "clip": int(np.sum(np.abs(x) > 0.999)),
    }
    st["clicks"], st["click_t"] = clicks(x, sr)
    # silencios largos internos (posible fallo de render)
    env = uniform_filter1d(m, int(0.1 * sr))
    st["silent_s"] = round(float(np.sum(env < pk * 10 ** (-60 / 20)) / sr), 2)
    if loop:
        st["seam_ratio"], st["seam_clicks"] = seam(x, sr)
    # reparto de energía por bandas (dB relativos al total)
    F = np.abs(np.fft.rfft(x.mean(0)[: sr * 60])) ** 2
    fr = np.fft.rfftfreq(min(n, sr * 60), 1 / sr)
    tot = F.sum() + 1e-12
    st["bands"] = [float(round(10 * np.log10(F[(fr >= lo) & (fr < hi)].sum() / tot + 1e-12), 1))
                   for lo, hi in ((20, 150), (150, 600), (600, 2500), (2500, 8000), (8000, 22050))]
    return st


def spectro_img(x, sr, w=1000, h=260, fmin=40, fmax=16000, title=""):
    m = x.mean(0)
    n = len(m)
    hop = max(64, n // w)
    nper = 4096 if n > sr * 4 else 1024
    f, t, Z = signal.stft(m, sr, nperseg=nper, noverlap=max(0, nper - hop), boundary=None)
    S = 20 * np.log10(np.abs(Z) + 1e-9)
    S -= S.max()
    # eje log-frecuencia
    rows = np.geomspace(fmin, fmax, h)[::-1]
    idx = np.clip(np.searchsorted(f, rows), 0, len(f) - 1)
    S = S[idx]
    cols = np.linspace(0, S.shape[1] - 1, w).astype(int)
    S = S[:, cols]
    img = cmap((S + 90) / 90)
    # forma de onda arriba
    wave_h = 50
    env = np.abs(m)
    seg = np.array_split(env, w)
    pk = np.array([s.max() if len(s) else 0 for s in seg])
    rms = np.array([np.sqrt(np.mean(s ** 2)) if len(s) else 0 for s in seg])
    top = np.full((wave_h, w, 3), 18, np.uint8)
    for i in range(w):
        a = int(pk[i] * (wave_h - 2))
        b = int(rms[i] * (wave_h - 2))
        top[wave_h - 1 - a:, i] = (90, 110, 170)
        top[wave_h - 1 - b:, i] = (170, 200, 255)
    full = np.concatenate([top, img], 0)
    im = Image.fromarray(full)
    d = ImageDraw.Draw(im)
    for fq in (100, 1000, 10000):
        y = wave_h + int(np.argmin(np.abs(rows - fq)))
        d.line([(0, y), (12, y)], fill=(255, 255, 255))
        d.text((14, y - 6), f"{fq}", fill=(220, 220, 220))
    dur = n / sr
    step = 10 if dur > 30 else (1 if dur > 3 else 0.25)
    tt = 0.0
    while tt < dur:
        xx = int(tt / dur * w)
        d.line([(xx, wave_h + h - 6), (xx, wave_h + h)], fill=(255, 255, 255))
        tt += step
    d.text((4, 2), title, fill=(255, 255, 200))
    return im


def main(argv):
    paths, png, sheet, loop, js, seg = [], None, None, False, None, None
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--png":
            png = argv[i + 1]
            i += 1
        elif a == "--sheet":
            sheet = argv[i + 1]
            i += 1
        elif a == "--seg":
            seg = [float(v) for v in argv[i + 1].split(":")]
            i += 1
        elif a == "--loop":
            loop = True
        elif a == "--json":
            js = argv[i + 1]
            i += 1
        else:
            if os.path.isdir(a):
                paths += sorted(glob.glob(os.path.join(a, "*.ogg")) + glob.glob(os.path.join(a, "*.wav")))
            else:
                paths += sorted(glob.glob(a))
        i += 1
    res = []
    tiles = []
    for p in paths:
        is_loop = loop or "bucle" in p or "/amb/" in p or ("/music/" in p and "sting" not in p)
        st = stats(p, is_loop)
        res.append(st)
        flag = ""
        if st["clip"] or st["clicks"] > 3 or st["silent_s"] > 2 or (is_loop and st.get("seam_ratio", 0) > 2):
            flag = "  <-- revisar"
        extra = f" seam={st['seam_ratio']:.2f}/{st['seam_clicks']}" if is_loop else ""
        print(f"{st['file']:34s} {st['dur']:7.2f}s ch{st['ch']} pk{st['peak_db']:6.1f} "
              f"rms{st['rms_db']:6.1f} lead{st['lead_ms']:5.0f}ms clk{st['clicks']:2d} "
              f"sil{st['silent_s']:5.1f} b{st['bands']}{extra}{flag}")
        if png or sheet:
            x, sr = load(p)
            if seg:
                x = x[:, int(seg[0] * sr):int(seg[1] * sr)]
            if png:
                base = os.path.splitext(os.path.basename(p))[0]
                out = png if len(paths) == 1 else os.path.join(png, base + ".png")
                os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
                spectro_img(x, sr, title=f"{base} {st['dur']:.1f}s").save(out)
            if sheet:
                tiles.append(spectro_img(x, sr, w=300, h=110, title=os.path.basename(p)[:-4]))
    if sheet and tiles:
        cols = 4
        tw, th = tiles[0].size
        rows = (len(tiles) + cols - 1) // cols
        im = Image.new("RGB", (cols * tw + (cols - 1) * 4, rows * th + (rows - 1) * 4), (60, 60, 60))
        for k, t in enumerate(tiles):
            im.paste(t, ((k % cols) * (tw + 4), (k // cols) * (th + 4)))
        im.save(sheet)
    if js:
        with open(js, "w") as fh:
            json.dump(res, fh, indent=1)
    return res


if __name__ == "__main__":
    main(sys.argv[1:])
