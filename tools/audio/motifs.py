"""
motifs.py — Material temático compartido por la música y los efectos.

MOTIVO: el motivo principal de DUERMEVELA (6 notas, re lidio). Sube de la quinta a
la tónica, toca la 9.ª, salta a la 4.ª aumentada (el "asombro" lidio) y se queda
colgado en la 9.ª: algo que estaba a punto de revelarse y nunca lo hizo.

NANA: la Nana Perdida (7 notas, re mayor, compás de 3/4). Es una mecánica de juego:
cada nota existe también suelta en assets/audio/sfx/nana_nota_N.ogg.
"""

# Motivo principal (MIDI, duración en negras). La4 Re5 Mi5 Sol#5 Fa#5 Mi5
MOTIVO = [69, 74, 76, 80, 78, 76]
MOTIVO_DUR = [0.5, 0.5, 1.0, 1.5, 0.5, 2.0]

# Nana Perdida (MIDI en el registro de caja de música, duración en negras, 3/4).
# La5 Fa#6 Mi6 Re6 Si5 Do#6 Re6
NANA = [81, 90, 88, 86, 83, 85, 86]
NANA_DUR = [1, 2, 1, 2, 1, 3, 3]
NANA_BPM = 66


def motivo_text(transpose=0, stretch=1.0):
    from synth import mtof  # noqa: F401  (solo para documentación)
    names = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
    out = []
    for m, d in zip(MOTIVO, MOTIVO_DUR):
        mm = m + transpose
        out.append(f"{names[mm % 12]}{mm // 12 - 1}/{d * stretch:g}")
    return " ".join(out)


def nana_text(transpose=0, stretch=1.0):
    names = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
    out = []
    for m, d in zip(NANA, NANA_DUR):
        mm = m + transpose
        out.append(f"{names[mm % 12]}{mm // 12 - 1}/{d * stretch:g}")
    return " ".join(out)
