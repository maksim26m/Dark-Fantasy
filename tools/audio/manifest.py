"""
manifest.py — Escribe assets/audio/manifest.json con la lista de audio del juego.

Para cada .ogg: ruta, duración, canales, si es bucle, RMS y una ganancia sugerida
(gain_db) para igualar la sonoridad percibida dentro de su grupo (todos los archivos
están normalizados a −1 dBFS de pico, así que un efecto sostenido suena más fuerte que
un clic). También incluye el motivo principal y la Nana Perdida en notas MIDI.

Uso: python3 tools/audio/manifest.py
"""
from __future__ import annotations

import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import numpy as np  # noqa: E402
import soundfile as sf  # noqa: E402

from motifs import MOTIVO, MOTIVO_DUR, NANA, NANA_DUR, NANA_BPM  # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
AUDIO = os.path.join(ROOT, "assets", "audio")

NAMES = ["Do", "Do#", "Re", "Re#", "Mi", "Fa", "Fa#", "Sol", "Sol#", "La", "La#", "Si"]


def nombre(m):
    return f"{NAMES[m % 12]}{m // 12 - 1}"


def target_rms(rel):
    base = os.path.basename(rel)
    if rel.startswith("music/"):
        return None
    if rel.startswith("amb/"):
        return None
    if rel.startswith("voice/"):
        return -18.0
    if base.startswith("ui_"):
        return -25.0
    if base.startswith("paso_"):
        return -26.0
    if "bucle" in base:
        return -22.0
    return -20.0


def main():
    files = []
    for path in sorted(glob.glob(os.path.join(AUDIO, "*", "*.ogg"))):
        rel = os.path.relpath(path, AUDIO).replace(os.sep, "/")
        x, sr = sf.read(path, always_2d=True)
        rms = float(20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-12))
        base = os.path.basename(rel)[:-4]
        loop = (rel.startswith("music/") and not base.startswith("sting_")) or rel.startswith("amb/") \
            or base.endswith("_bucle")
        tr = target_rms(rel)
        gain = 0.0 if tr is None else float(np.clip(tr - rms, -12.0, 0.0))
        files.append({"path": "res://assets/audio/" + rel, "file": rel, "dur": round(x.shape[0] / sr, 3),
                      "channels": x.shape[1], "loop": loop, "rms_db": round(rms, 1),
                      "gain_db": round(gain, 1)})
    data = {
        "formato": "Ogg Vorbis q5, 44.1 kHz, pico -1 dBFS. Música y ambientes en estéreo con bucle "
                   "circular sin costura; efectos y voces en mono.",
        "motivo_principal": {
            "descripcion": "Motivo de DUERMEVELA (re lidio). Reaparece en muchas piezas.",
            "midi": MOTIVO, "notas": [nombre(m) for m in MOTIVO], "duracion_negras": MOTIVO_DUR,
        },
        "nana_perdida": {
            "descripcion": "Las 7 notas de la Nana Perdida (re mayor, 3/4). sfx/nana_nota_N.ogg es la nota N.",
            "midi": NANA, "notas": [nombre(m) for m in NANA], "duracion_negras": NANA_DUR, "bpm": NANA_BPM,
            "archivos": [f"res://assets/audio/sfx/nana_nota_{i + 1}.ogg" for i in range(7)],
        },
        "escala_ui": "Re mayor pentatónico (Re Mi Fa# La Si) con Sol# lidio de adorno.",
        "archivos": files,
    }
    out = os.path.join(AUDIO, "manifest.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1)
    print(f"{len(files)} archivos -> {out}")


if __name__ == "__main__":
    main()
