"""
gen_music.py — Banda sonora de DUERMEVELA (síntesis "dungeon synth / comfy synth").

Uso:
  python3 tools/audio/gen_music.py            # todas las piezas (4 procesos)
  python3 tools/audio/gen_music.py tema_duermevela bosque_anil   # solo esas

Cada pieza es una función que compone con la clase Song de synth.py y devuelve el
audio. Las piezas de bucle se renderizan de forma circular (la cola del final entra
por el principio), así que enlazan sin costura. Salida: assets/audio/music/<id>.ogg
"""
from __future__ import annotations

import os
import sys
import time
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from synth import *  # noqa: E402,F403
from motifs import MOTIVO, MOTIVO_DUR, NANA, NANA_DUR, motivo_text, nana_text  # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
OUT = os.path.join(ROOT, "assets", "audio", "music")

IR_HALL = None


def hall(rt=4.2, seed=11, damp=0.42, predelay=0.035):
    return make_ir(rt, predelay, damp, seed=seed, early=0.4)


# ----------------------------------------------------------------------------
# Utilidades de composición
# ----------------------------------------------------------------------------

def V(s):
    return notes(s) if isinstance(s, str) else list(s)


def arp(s: Song, tr: str, beat: float, chord, pattern, step: float, count: int,
        vel: float = 0.55, dur: float | None = None, accent: int = 4, transpose: int = 0):
    """Arpegio: pattern son índices sobre las notas del acorde ordenadas (se extiende por
    octavas si el índice supera el tamaño)."""
    ch = sorted(V(chord))
    k = len(ch)
    for i in range(count):
        idx = pattern[i % len(pattern)]
        m = ch[idx % k] + 12 * (idx // k) + transpose
        v = vel * (1.0 if accent and i % accent == 0 else 0.82)
        s.add(tr, beat + i * step, dur or step * 2, m, v)


def progression(s: Song, tr: str, beat: float, chords, beats_each: float = 4, vel: float = 0.6,
                overlap: float = 0.0, strum: float = 0.0):
    """Acordes sostenidos. chords: lista de voicings (texto) o (voicing, pulsos)."""
    b = beat
    for c in chords:
        if isinstance(c, tuple):
            c, d = c
        else:
            d = beats_each
        if c:
            s.chord(tr, b, d + overlap, V(c), vel, strum)
        b += d
    return b


def bassline(s: Song, tr: str, beat: float, roots: str, beats_each: float = 4, vel=0.6,
             legato: float = 0.95):
    b = beat
    for tok in roots.split():
        if "/" in tok:
            nm, d = tok.split("/")
            d = float(d)
        else:
            nm, d = tok, beats_each
        if nm != "r":
            s.add(tr, b, d * legato, note(nm), vel)
        b += d
    return b


def render_save(name, s: Song, beats, loop=True, **kw):
    y = s.render(beats, loop=loop, **kw)
    dur = export_ogg(os.path.join(OUT, name + ".ogg"), y)
    return dur


# ----------------------------------------------------------------------------
# TEMA PRINCIPAL — re lidio / fa# eólico, 60 BPM, 52 compases
# ----------------------------------------------------------------------------

C_DMAJ7 = "D3 A3 C#4 E4 F#4"
C_E_D = "D3 B3 E4 G#4"
C_BM7 = "B2 F#3 A3 C#4 D4"
C_CSM7 = "C#3 G#3 B3 E4"
C_ESUS = "E3 B3 E4 A4"
C_E = "E3 B3 E4 G#4"
C_FSM = "F#2 C#3 G#3 A3 C#4"
C_AMAJ7 = "A2 E3 G#3 C#4"
C_EB = "B2 E3 G#3 B3"
C_EGS = "G#2 E3 B3"

MEL_A = ("A4/.5 D5/.5 E5/1 G#5/1.5 F#5/.5 "      # motivo
         "E5/2.5 r/.5 B4/.5 C#5/.5 "
         "D5/.5 E5/.5 F#5/1 A5/1.5 G#5/.5 "
         "F#5/1 E5/1 C#5/2 "
         "D5/1 C#5/.5 B4/.5 F#5/2 "
         "E5/1 C#5/1 G#4/2 "
         "A4/.5 D5/.5 E5/1 G#5/1 F#5/.5 E5/.5 "
         "E5/4")
MEL_A2_END = "A4/.5 D5/.5 E5/1 G#5/1 B5/.5 A5/.5 G#5/2 F#5/1 E5/1"
MEL_B = ("C#5/2 A4/1 B4/1 C#5/1.5 D5/.5 E5/2 F#5/2 E5/1 D5/1 C#5/4 "
         "A4/1 C#5/1 F#5/2 G#5/1.5 F#5/.5 E5/2 F#5/1 E5/1 D5/1 C#5/1 A4/2 B4/2")
MEL_C = "F#5/3 E5/1 G#5/4 F#5/2 D5/1 E5/1 B4/4 C#5/2 E5/2 B5/2 G#5/2 A5/2 F#5/1 E5/1 E5/4"


def tema_duermevela():
    s = Song(60, 4, name="tema_duermevela")
    s.track("pad", "pad", gain=0.6, rev=0.45, bright=0.35, attack=2.0, release=3.0, hp=90)
    s.track("bass", "bass", gain=0.32, rev=0.2)
    s.track("cel", "celesta", gain=1.7, rev=0.5, dly=0.18, pan=0.1)
    s.track("glk", "glock", gain=1.0, rev=0.6, pan=-0.3)
    s.track("harp", "harp", gain=1.6, rev=0.45, pan=-0.25)
    s.track("choir", "choir", gain=1.6, rev=0.65, vowel="o", attack=0.7, release=2.2)
    s.track("aah", "choir", gain=1.1, rev=0.7, vowel="a", attack=1.5, release=3.0, voices=4)
    s.track("crys", "crystal", gain=0.9, rev=0.75, dly=0.3, pan=0.35)
    s.track("mbox", "musicbox", gain=1.4, rev=0.6, dly=0.25, pan=-0.1)
    s.track("bell", "tubular", gain=0.8, rev=0.8, length=8.0)
    bar = s.bar

    # Intro (0-3) y coda (44-51): vaivén lidio Dmaj7 ↔ E/D
    for b0 in (0, 44, 48):
        progression(s, "pad", bar(b0), [C_DMAJ7, C_E_D], 8, 0.55, overlap=0.5)
    bassline(s, "bass", bar(0), "D2/16", vel=0.45)
    bassline(s, "bass", bar(44), "D2/32", vel=0.45)
    for b0, ch in ((0, "D4 A4 C#5 E5 F#5"), (2, "D4 B4 E5 G#5")):
        arp(s, "harp", bar(b0), ch, [0, 1, 2, 3, 4, 3, 2, 1], 0.5, 16, 0.42)
    s.add("crys", bar(1) + 2, 3, "A5", 0.5)
    s.add("crys", bar(3) + 2, 3, "G#5", 0.45)

    # A1 (4-11): la celesta presenta el motivo
    progression(s, "pad", bar(4), [C_DMAJ7, C_E_D, C_DMAJ7, C_E_D, C_BM7, C_CSM7, C_DMAJ7,
                                   (C_ESUS, 2), (C_E, 2)], 4, 0.6, overlap=0.4)
    bassline(s, "bass", bar(4), "D2 D2 D2 D2 B1 C#2 D2 E2")
    s.seq("cel", bar(4), MEL_A, 0.85)
    for i, ch in enumerate(["D5 F#5 A5", "E5 G#5 B5", "D5 F#5 A5", "E5 G#5 B5"]):
        arp(s, "glk", bar(4 + i) + 2, ch, [0, 1, 2], 0.5, 3, 0.35)

    # B1 (12-19): fa# eólico, el coro canta la melancolía, arpa en corcheas
    prog_b = [C_FSM, C_DMAJ7, C_BM7, C_CSM7, C_FSM, C_E, C_DMAJ7, (C_ESUS, 2), (C_E, 2)]
    progression(s, "pad", bar(12), prog_b, 4, 0.6, overlap=0.4)
    bassline(s, "bass", bar(12), "F#2 D2 B1 C#2 F#2 E2 D2 E2")
    s.seq("choir", bar(12), MEL_B, 0.8)
    harp_b = ["F#3 C#4 F#4 A4 C#5", "D3 A3 D4 F#4 A4", "B2 F#3 B3 D4 F#4", "C#3 G#3 C#4 E4 G#4",
              "F#3 C#4 F#4 A4 C#5", "E3 B3 E4 G#4 B4", "D3 A3 D4 F#4 A4", "E3 B3 E4 A4 B4"]
    for i, ch in enumerate(harp_b):
        arp(s, "harp", bar(12 + i), ch, [0, 1, 2, 3, 4, 3, 2, 1], 0.5, 8, 0.45)
    s.seq("cel", bar(15) + 2, "G#5/.5 B5/.5 C#6/1", 0.5)
    s.seq("cel", bar(19) + 2, "E6/.5 D6/.5 C#6/.5 B5/.5", 0.45)

    # A2 (20-27): motivo con coro "aah" de fondo y glockenspiel
    progression(s, "pad", bar(20), [C_DMAJ7, C_E_D, C_DMAJ7, C_E_D, C_BM7, C_CSM7, C_DMAJ7,
                                    (C_ESUS, 2), (C_E, 2)], 4, 0.6, overlap=0.4)
    progression(s, "aah", bar(20), ["A4 C#5 F#5", "G#4 B4 E5", "A4 C#5 F#5", "G#4 B4 E5",
                                    "F#4 A4 D5", "G#4 B4 E5", "A4 C#5 F#5", "B4 E5 G#5"], 4, 0.5)
    bassline(s, "bass", bar(20), "D2 D2 D2 D2 B1 C#2 D2 E2")
    mel = MEL_A.rsplit("A4/.5 D5/.5 E5/1 G#5/1 F#5/.5 E5/.5 E5/4", 1)[0]
    e = s.seq("cel", bar(20), mel, 0.85)
    s.seq("cel", e, MEL_A2_END, 0.85)
    s.seq("glk", bar(20), mel, 0.3, transpose=12)
    for i in range(8):
        arp(s, "harp", bar(20 + i), ["D3 A3 D4", "D3 B3 E4", "D3 A3 D4", "D3 B3 E4", "B2 F#3 B3",
                                     "C#3 G#3 C#4", "D3 A3 D4", "E3 B3 E4"][i], [0, 1, 2, 3, 2, 1], 2 / 3, 6,
            0.38)

    # C (28-35): si dórico — misterio. Coro soprano y celesta en arpegios de caja de música
    prog_c = [C_BM7, C_EB, C_BM7, C_EB, C_AMAJ7, C_EGS, C_FSM, (C_ESUS, 2), (C_E, 2)]
    progression(s, "pad", bar(28), prog_c, 4, 0.62, overlap=0.4)
    bassline(s, "bass", bar(28), "B1 B1 B1 B1 A1 G#1 F#1 E2")
    s.seq("aah", bar(28), MEL_C, 0.7)
    cel_c = ["B4 D5 F#5 A5 C#6", "B4 E5 G#5 B5", "B4 D5 F#5 A5 C#6", "B4 E5 G#5 B5",
             "A4 C#5 E5 G#5", "G#4 B4 E5 G#5", "F#4 A4 C#5 E5", "E4 A4 B4 E5"]
    for i, ch in enumerate(cel_c):
        arp(s, "mbox", bar(28 + i), ch, [0, 2, 1, 3, 2, 4, 3, 1], 0.5, 8, 0.42)
    s.add("crys", bar(29), 3, "G#5", 0.5)
    s.add("crys", bar(31), 3, "F#5", 0.5)
    s.add("crys", bar(33), 3, "E6", 0.45)
    s.add("bell", bar(28), 6, "B3", 0.4)

    # A3 (36-43): clímax suave — el coro canta el motivo, la celesta dobla a la octava
    progression(s, "pad", bar(36), [C_DMAJ7, C_E_D, C_DMAJ7, C_E_D, C_BM7, C_CSM7, C_DMAJ7,
                                    (C_ESUS, 2), (C_E, 2)], 4, 0.7, overlap=0.4)
    bassline(s, "bass", bar(36), "D2 D2 D2 D2 B1 C#2 D2 E2", vel=0.65)
    s.seq("choir", bar(36), MEL_A, 0.85, legato=1.05)
    s.seq("cel", bar(36), MEL_A, 0.7, transpose=12)
    progression(s, "aah", bar(36), ["A3 D4 F#4", "G#3 B3 E4", "A3 D4 F#4", "G#3 B3 E4",
                                    "F#3 B3 D4", "G#3 C#4 E4", "A3 D4 F#4", "B3 E4 G#4"], 4, 0.45)
    for i in range(8):
        arp(s, "harp", bar(36 + i), ["D3 A3 D4 F#4", "D3 B3 E4 G#4", "D3 A3 D4 F#4", "D3 B3 E4 G#4",
                                     "B2 F#3 B3 D4", "C#3 G#3 C#4 E4", "D3 A3 D4 F#4", "E3 B3 E4 G#4"][i],
            [0, 1, 2, 3, 4, 3, 2, 1], 0.5, 8, 0.4)
    s.add("bell", bar(36), 6, "D4", 0.45)
    s.add("bell", bar(40), 6, "B3", 0.4)

    # Coda (44-51): la caja de música recuerda el motivo y todo se disuelve
    s.seq("mbox", bar(44), motivo_text(12, 1.5), 0.6)
    s.seq("mbox", bar(48), "A5/.75 D6/.75 E6/2.5", 0.5)
    s.seq("cel", bar(50), "G#5/1 F#5/1 E5/2", 0.4)
    for b0 in (46, 50):
        arp(s, "harp", bar(b0), "D4 B4 E5 G#5", [0, 1, 2, 3, 2, 1, 2, 3], 0.5, 16, 0.3)
    s.add("crys", bar(47) + 2, 3, "B5", 0.4)

    return s, 52 * 4


# ----------------------------------------------------------------------------
# MUSGOVILLA — sol mayor, 6/8 (corchea = 165), 64 compases. Flauta dulce, arpa y fagot.
# ----------------------------------------------------------------------------

MG = {  # acorde: (pad, arpa, bajos)
    "G": ("G3 B3 D4", "G2 D3 G3 B3 D4", ("G2", "D3")),
    "C/G": ("G3 C4 E4", "G2 C3 G3 C4 E4", ("G2", "C3")),
    "D/F#": ("F#3 A3 D4", "F#2 D3 A3 D4 F#4", ("F#2", "A2")),
    "Em": ("E3 G3 B3", "E2 B2 E3 G3 B3", ("E2", "B2")),
    "C": ("E3 G3 C4", "C3 G3 C4 E4 G4", ("C3", "G2")),
    "Am7": ("G3 A3 C4 E4", "A2 E3 G3 C4 E4", ("A2", "E3")),
    "Am": ("A3 C4 E4", "A2 E3 A3 C4 E4", ("A2", "E3")),
    "D": ("F#3 A3 D4", "D3 A3 D4 F#4 A4", ("D3", "A2")),
    "D7": ("F#3 A3 C4 D4", "D3 A3 C4 D4 F#4", ("D3", "A2")),
    "G/D": ("G3 B3 D4", "D3 G3 B3 D4 G4", ("D3", "D3")),
    "A/G": ("G3 A3 C#4 E4", "G2 E3 A3 C#4 E4", ("G2", "G2")),
    "Em7": ("E3 G3 B3 D4", "E2 B2 D3 G3 B3", ("E2", "B2")),
    "Dsus4": ("G3 A3 D4", "D3 A3 D4 G4 A4", ("D3", "A2")),
}
MG_A = [("G", 1), ("C/G", 1), ("G", 1), ("D/F#", 1), ("Em", 1), ("C", 1), ("G/D", .5), ("D7", .5), ("G", 1)]
MG_A2 = [("G", 1), ("C/G", 1), ("G", 1), ("D/F#", 1), ("Em", 1), ("Am7", 1), ("D7", 1), ("G", 1)]
MG_B = [("Em", 1), ("C", 1), ("Am", 1), ("D", 1), ("G", 1), ("A/G", 1), ("Em7", 1), ("Dsus4", .5), ("D", .5)]
MG_MEL_A = ("D5/2 B4/1 G4/2 B4/1 C5/2 E5/1 G5/3 D5/2 B4/1 D5/2 G5/1 F#5/3 E5/2 D5/1 "
            "E5/2 F#5/1 G5/2 E5/1 C5/2 E5/1 A5/2 G5/1 B4/2 D5/1 A4/2 C5/1 G4/6")
MG_MEL_A2 = ("D5/2 B4/1 G4/2 B4/1 C5/2 E5/1 G5/3 D5/2 B4/1 D5/2 G5/1 F#5/3 E5/2 D5/1 "
             "E5/2 G5/1 B5/3 A5/2 G5/1 E5/2 C5/1 D5/2 E5/1 F#5/2 A5/1 G5/6")
MG_MEL_B = "B4/3 E5/2 D5/1 E5/3 G5/2 E5/1 C5/3 A4/2 B4/1 A4/6 r/12 G5/3 F#5/2 E5/1 D5/3 r/3"
MG_COUNTER = "B4/6 C5/6 B4/3 D5/3 A4/6 G4/3 B4/3 C5/3 E5/3 D5/3 C5/3 B4/6"


def musgovilla():
    s = Song(165, 6, name="musgovilla")
    s.track("pad", "pad", gain=0.45, rev=0.4, bright=0.3, attack=1.0, release=2.0, hp=120)
    s.track("flute", "flute", gain=1.0, rev=0.42, pan=0.15, vib_c=7)
    s.track("oca", "ocarina", gain=0.85, rev=0.45, pan=-0.2)
    s.track("harp", "harp", gain=1.3, rev=0.35, pan=-0.3)
    s.track("bsn", "bassoon", gain=1.1, rev=0.28, pan=0.1)
    s.track("bsnm", "bassoon", gain=1.2, rev=0.35, pan=0.0, vib_c=9)
    s.track("pizz", "pizz", gain=1.0, rev=0.3, pan=0.35)
    s.track("glk", "glock", gain=0.7, rev=0.5, pan=0.3)
    s.track("bells", "sleigh", gain=0.5, rev=0.4, pan=-0.25)
    bar = s.bar

    def acc(b, prog, harp=True, pad=True, bass=True, pizz=False, hv=0.42, bv=0.55):
        t = bar(b)
        for name, nb in prog:
            P, H, B = MG[name]
            L = nb * 6
            if pad:
                s.chord("pad", t, L, V(P), 0.45)
            if harp:
                arp(s, "harp", t, H, [0, 2, 3, 4, 3, 2], 1, int(L), hv, dur=3)
            if bass:
                s.add("bsn", t, 1.3, B[0], bv)
                if L >= 6:
                    s.add("bsn", t + 3, 1.3, B[1], bv * 0.85)
            if pizz:
                s.add("pizz", t, 2, B[0], 0.7)
                ch = sorted(V(P))
                for off in (1.0 + 0, 4.0):
                    if off < L:
                        s.chord("pizz", t + off, 1, ch, 0.4)
            t += L

    # Intro (0-3)
    acc(0, [("G", 1), ("C/G", 1), ("G", 1), ("Dsus4", .5), ("D", .5)], bass=False)
    s.add("bells", bar(0), 3, "C5", 0.4)
    s.seq("glk", bar(1) + 3, "B5/1 D6/1 G6/1", 0.35)
    # A (4-11) y A' (12-19): la flauta dulce canta, el fagot hace el bajo saltarín
    acc(4, MG_A)
    s.seq("flute", bar(4), MG_MEL_A, 0.8)
    acc(12, MG_A2)
    s.seq("flute", bar(12), MG_MEL_A2, 0.82)
    s.seq("glk", bar(12), MG_MEL_A2, 0.25, transpose=12)
    for b in (4, 8, 12, 16):
        s.add("bells", bar(b), 3, "C5", 0.35)
    # B (20-27): ocarina tierna; en el compás 24 el fagot cita el motivo de Duermevela
    acc(20, MG_B[:4] + [("G", 1), ("A/G", 1)], bass=True)
    acc(26, MG_B[6:], bass=True)
    s.seq("oca", bar(20), MG_MEL_B, 0.8)
    s.seq("bsnm", bar(24), motivo_text(-19, 2), 0.85)
    s.seq("glk", bar(25) + 3, "E6/1 C#6/1 A5/1", 0.3)
    # C (28-35): el fagot toca la melodía de la aldea, pizzicato y flauta en notas largas
    acc(28, MG_A, harp=False, bass=False, pizz=True)
    s.seq("bsnm", bar(28), MG_MEL_A, 0.8, transpose=-12, legato=0.7)
    s.seq("flute", bar(28), "B5/6 C6/6 B5/6 A5/6 G5/6 E5/6 F#5/6 G5/6", 0.45)
    for b in range(28, 36, 2):
        s.add("bells", bar(b), 3, "C5", 0.3)
    # B' (36-43): flauta; el motivo pasa a la flauta y al glockenspiel
    acc(36, MG_B[:4] + [("G", 1), ("A/G", 1)])
    acc(42, MG_B[6:])
    s.seq("flute", bar(36), MG_MEL_B.replace("r/12", "D5/1 G5/1 A5/2 C#6/3 B5/1 A5/4"), 0.8)
    s.seq("oca", bar(36), "G4/6 G4/6 E4/6 F#4/6", 0.55)
    s.seq("glk", bar(40), motivo_text(5, 2), 0.28)
    # A (44-51) con contracanto de ocarina, A' (52-59) con todo
    acc(44, MG_A)
    s.seq("flute", bar(44), MG_MEL_A, 0.82)
    s.seq("oca", bar(44), MG_COUNTER, 0.6)
    acc(52, MG_A2, pizz=True)
    s.seq("flute", bar(52), MG_MEL_A2, 0.85)
    s.seq("glk", bar(52), MG_MEL_A2, 0.25, transpose=12)
    s.seq("oca", bar(52), MG_COUNTER, 0.55)
    for b in range(44, 60, 2):
        s.add("bells", bar(b), 3, "C5", 0.3)
    # Coda (60-63): vuelve a la calma de la intro
    acc(60, [("G", 1), ("C/G", 1), ("Em7", 1), ("Dsus4", .5), ("D", .5)], bass=False, hv=0.35)
    s.seq("glk", bar(61) + 3, "D6/1 B5/1 G5/1", 0.3)
    return s, 64 * 6, {"ir": hall(3.2, 21, 0.45)}


# ----------------------------------------------------------------------------
# BOSQUE AÑIL — mi lidio, 64 BPM, 40 compases. Arpegios de cristal y asombro.
# ----------------------------------------------------------------------------

BA = {  # acorde: (pad, arpegio)
    "Emaj7": ("E3 B3 D#4 G#4", "E4 G#4 B4 D#5 F#5"),
    "F#/E": ("E3 A#3 C#4 F#4", "E4 F#4 A#4 C#5 F#5"),
    "G#m7": ("G#2 D#3 B3 F#4", "G#4 B4 D#5 F#5 G#5"),
    "F#": ("F#3 A#3 C#4 F#4", "F#4 A#4 C#5 F#5 A#5"),
    "C#m7": ("C#3 G#3 B3 E4", "C#5 E5 G#5 B5 C#6"),
    "D#m7": ("D#3 A#3 C#4 F#4", "D#5 F#5 A#5 C#6 D#6"),
    "C#m": ("C#3 G#3 C#4 E4", "C#5 E5 G#5 C#6 E6"),
    "A": ("A2 E3 A3 C#4", "A4 C#5 E5 A5 C#6"),
    "E": ("E3 B3 E4 G#4", "E4 G#4 B4 E5 G#5"),
    "B": ("B2 F#3 B3 D#4", "B4 D#5 F#5 B5 D#6"),
    "F#m7": ("F#3 C#4 E4 A4", "F#4 A4 C#5 E5 F#5"),
    "Cmaj7#11": ("C3 G3 B3 E4 F#4", "C5 E5 F#5 G5 B5"),
    "Amaj7": ("A2 E3 G#3 C#4", "A4 C#5 E5 G#5 A5"),
    "Fmaj7#11": ("F2 C3 E3 A3 B3", "F4 A4 B4 C5 E5"),
    "Bsus4": ("B2 F#3 E4", "B4 E5 F#5 B5 E6"),
}
BA_A = ["Emaj7", "F#/E", "G#m7", "F#", "C#m7", "D#m7", "Emaj7", "F#"]
BA_B = ["C#m", "A", "E", "B", "C#m", "A", "F#m7", "B"]
BA_C = ["Emaj7", "Cmaj7#11", "Emaj7", "Cmaj7#11", "Amaj7", "Fmaj7#11", "Bsus4", "B"]
BA_MEL_A = ("B4/1.5 E5/.5 F#5/1 G#5/1 A#5/3 G#5/1 B5/1.5 G#5/.5 D#5/2 F#5/1.5 E5/.5 C#5/2 "
            "E5/1.5 G#5/.5 B5/2 A#5/1 F#5/1 C#5/2 D#5/1 E5/1 G#5/1 B5/1 A#5/4")
BA_MEL_B = ("G#5/3 E5/1 C#5/2 E5/2 B4/3 G#4/1 F#4/4 E5/2 D#5/1 C#5/1 E5/2 A5/2 "
            "G#5/2 F#5/1 E5/1 D#5/4")
BA_MEL_C = ("B4/.5 E5/.5 F#5/1 A#5/1.5 G#5/.5 F#5/3 r/1 B5/.5 E6/.5 F#6/1 A#6/1.5 G#6/.5 F#6/3 r/1 "
            "C#5/1 E5/1 G#5/2 A5/1 B5/1 E5/2 F#5/4 D#5/2 F#5/2")


def bosque_anil():
    s = Song(64, 4, name="bosque_anil")
    s.track("pad", "pad", gain=0.55, rev=0.5, bright=0.45, attack=1.5, release=3.0, hp=110)
    s.track("crys", "crystal", gain=0.75, rev=0.6, dly=0.15, pan=0.3)
    s.track("cel", "celesta", gain=0.9, rev=0.55, pan=-0.3, bright=0.3)
    s.track("glk", "glock", gain=0.8, rev=0.6, dly=0.2, pan=0.2)
    s.track("harp", "harp", gain=1.2, rev=0.45, pan=-0.2)
    s.track("oca", "ocarina", gain=1.0, rev=0.5, pan=0.05)
    s.track("ooh", "choir", gain=1.6, rev=0.7, vowel="u", attack=0.8, release=2.5)
    s.track("aah", "choir", gain=0.9, rev=0.75, vowel="a", attack=1.8, release=3.0)
    s.track("bass", "bass", gain=0.35, rev=0.25)
    s.track("mel", "celesta", gain=1.6, rev=0.55, dly=0.2, pan=0.05)
    bar = s.bar

    def bed(b, prog, crys=True, cel=True, pad=True, harp=False, bass=True, cv=0.4):
        for i, name in enumerate(prog):
            P, A = BA[name]
            t = bar(b + i)
            if pad:
                s.chord("pad", t, 4.3, V(P), 0.5)
            if crys:
                arp(s, "crys", t, A, [0, 1, 2, 3, 4, 3, 2, 1], 0.5, 8, cv, dur=1.0)
            if cel:
                arp(s, "cel", t, A, [2, 4, 3, 5, 4, 6, 5, 3, 2, 4, 3, 5, 4, 6, 5, 3], 0.25, 16, cv * 0.6,
                    dur=0.5, transpose=0)
            if harp:
                arp(s, "harp", t, P, [0, 1, 2, 3, 2, 1, 2, 3], 0.5, 8, 0.4, transpose=12 if V(P)[0] < 48 else 0)
            if bass:
                s.add("bass", t, 4, sorted(V(P))[0] - 12, 0.5)

    # Intro (0-3)
    bed(0, ["Emaj7", "F#/E", "Emaj7", "F#/E"], cel=False, bass=False, cv=0.35)
    s.add("glk", bar(1) + 2, 2, "A#6", 0.3)
    s.add("glk", bar(3) + 2, 2, "G#6", 0.3)
    # A (4-11): la ocarina, bajo cristal
    bed(4, BA_A, cel=False)
    s.seq("oca", bar(4), BA_MEL_A, 0.8)
    # B (12-19): do# eólico, coro "uuh"
    bed(12, BA_B, crys=False, harp=True, cel=False)
    s.seq("ooh", bar(12), BA_MEL_B, 0.8)
    s.seq("glk", bar(15) + 2, "D#6/.5 F#6/.5 B6/1", 0.3)
    # A' (20-27): la melodía pasa a la celesta, arpegios de celesta y cristal, coro de fondo
    bed(20, BA_A, cel=True)
    s.seq("mel", bar(20), BA_MEL_A, 0.8)
    s.seq("oca", bar(20), BA_MEL_A, 0.45, transpose=-12)
    progression(s, "aah", bar(20), ["G#4 B4 D#5", "A#4 C#5 F#5", "G#4 B4 D#5", "A#4 C#5 F#5",
                                    "G#4 B4 E5", "A#4 C#5 F#5", "G#4 B4 D#5", "A#4 C#5 F#5"], 4, 0.5)
    # C (28-35): mediantes cromáticas (mi → do lidio); el motivo en glockenspiel y celesta
    bed(28, BA_C, crys=True, cel=False, harp=True)
    s.seq("mel", bar(28), BA_MEL_C, 0.8)
    s.seq("glk", bar(28), BA_MEL_C, 0.28)
    progression(s, "aah", bar(28), ["G#4 B4 D#5", "G4 B4 E5", "G#4 B4 D#5", "G4 B4 E5", "G#4 C#5 E5",
                                    "A4 C5 E5", "B4 E5 F#5", "B4 D#5 F#5"], 4, 0.55)
    # Coda (36-39)
    bed(36, ["Emaj7", "F#/E", "Emaj7", "F#/E"], cel=False, cv=0.32)
    s.seq("mel", bar(36), "B5/.5 E6/.5 F#6/3", 0.45)
    s.seq("mel", bar(38), "A#5/2 G#5/2", 0.35)
    return s, 40 * 4, {"ir": hall(4.6, 31, 0.5)}


# ----------------------------------------------------------------------------
# CIÉNAGA ESMERALDA — re dórico, 72 BPM, 36 compases. Fagot, pizzicato, pad "Goblins".
# ----------------------------------------------------------------------------

CI = {
    "Dm9": ("D3 A3 C4 E4 F4", "D3 A3 F3 A3 C4 A3 F3 A3"),
    "G/D": ("D3 G3 B3 D4", "D3 B3 G3 B3 D4 B3 G3 B3"),
    "Bbmaj7#11": ("Bb2 F3 A3 D4 E4", "Bb2 F3 D3 F3 A3 F3 D3 F3"),
    "A7b9": ("A2 G3 Bb3 C#4 E4", "A2 E3 C#3 E3 G3 E3 Bb3 E3"),
    "Am7": ("A2 E3 G3 C4", "A2 E3 C3 E3 G3 E3 C3 E3"),
    "Gm7": ("G2 D3 F3 Bb3", "G2 D3 Bb2 D3 F3 D3 Bb2 D3"),
}
CI_A = ["Dm9", "Dm9", "G/D", "G/D", "Bbmaj7#11", "Bbmaj7#11", "A7b9", "A7b9"]
CI_B = ["Bbmaj7#11", "Am7", "Gm7", "A7b9", "Bbmaj7#11", "Am7", "Gm7", "A7b9"]
CI_MEL_A = ("D4/.5 F4/.5 A4/.5 G#4/.5 A4/1 r/.5 C5/.5 B4/.5 A4/.5 G4/.5 F4/.5 E4/1 D4/1 "
            "B3/.5 D4/.5 G4/.5 F#4/.5 G4/1 r/.5 B4/.5 A4/.5 G4/.5 F4/.5 E4/.5 D4/2 "
            "F4/1 E4/.5 F4/.5 A4/1 G4/1 E4/1.5 D4/.5 E4/2 "
            "C#4/.5 E4/.5 G4/.5 Bb4/.5 A4/1 G4/.5 E4/.5 C#4/2 r/1 A3/1")
CI_MEL_B = ("D5/2 E5/1 F5/1 E5/3 C5/1 D5/1.5 Bb4/.5 G4/2 A4/2 C#5/2 "
            "D5/2 E5/1 F5/1 G5/2 A5/2 Bb5/1.5 A5/.5 G5/1 E5/1 C#5/4")


def cienaga():
    s = Song(72, 4, name="cienaga")
    s.track("gob", "goblins", gain=0.9, rev=0.6, release=2.5)
    s.track("pizz", "pizz", gain=1.1, rev=0.35, pan=-0.25)
    s.track("bsn", "bassoon", gain=1.3, rev=0.4, pan=0.15, vib_c=10)
    s.track("bsnb", "bassoon", gain=0.9, rev=0.3, pan=0.0)
    s.track("oca", "ocarina", gain=0.8, rev=0.65, dly=0.25, pan=0.3)
    s.track("glk", "glock", gain=0.5, rev=0.7, dly=0.25, pan=-0.35)
    s.track("blub", "bubble", gain=0.9, rev=0.5, human_t=0.03)
    s.track("bass", "bass", gain=0.35, rev=0.2)
    bar = s.bar
    rng = rng_for("cienaga-bubbles")

    def bed(b, prog, pizz=True, gob=True, bass=True, bubbles=True, pv=0.5):
        for i, name in enumerate(prog):
            P, O = CI[name]
            t = bar(b + i)
            if gob and (i % 2 == 0 or prog[i] != prog[i - 1]):
                nb = 2 if i + 1 < len(prog) and prog[i + 1] == name else 1
                s.chord("gob", t, 4 * nb, V(P), 0.5)
            if pizz:
                ost = V(O)
                for k, m in enumerate(ost):
                    if k in (1, 5) and (b + i) % 2:  # huecos caprichosos
                        continue
                    s.add("pizz", t + k * 0.5, 0.5, m, pv * (1.0 if k % 4 == 0 else 0.75))
            if bass:
                s.add("bass", t, 3.5, sorted(V(P))[0] - 12, 0.45)
            if bubbles:
                for _ in range(rng.integers(1, 4)):
                    s.add("blub", t + rng.integers(0, 8) * 0.5 + 0.25, 0.2, int(rng.integers(55, 72)),
                          rng.uniform(0.3, 0.6))

    bed(0, ["Dm9", "Dm9", "A7b9", "A7b9"], pizz=False)
    s.seq("pizz", bar(2), "D4/.5 r/1.5 A4/.5 r/1.5 C#4/.5 r/1.5 E4/.5 G4/.5 Bb4/.5 r/.5", 0.5)
    bed(4, CI_A)
    s.seq("bsn", bar(4), CI_MEL_A, 0.8, legato=0.85)
    bed(12, CI_B, pv=0.4)
    s.seq("oca", bar(12), CI_MEL_B, 0.7)
    s.seq("bsnb", bar(12), "Bb2/2 r/2 A2/2 r/2 G2/2 r/2 A2/1 C#3/1 E3/1 G3/1 "
                           "Bb2/2 r/2 A2/2 r/2 G2/2 r/2 A2/1 Bb2/1 C#3/1 E3/1", 0.6, legato=0.6)
    bed(20, CI_A)
    s.seq("bsn", bar(20), CI_MEL_A, 0.85, legato=0.85)
    s.seq("oca", bar(20), "A5/8 B5/8 F5/4 E5/4 C#5/8", 0.45)
    s.seq("glk", bar(23) + 2, "B5/.5 G5/.5 D5/1", 0.3)
    s.seq("glk", bar(27) + 2, "Bb5/.5 G5/.5 C#5/1", 0.3)
    bed(28, CI_B[:4], pv=0.4)
    s.seq("oca", bar(28), CI_MEL_B.split(" D5/2 E5/1 F5/1 G5/2")[0], 0.6)
    # el fagot cita el motivo, torcido en dórico (Sol natural en vez de Sol#)
    s.seq("bsn", bar(30), "A3/.5 D4/.5 E4/1 G4/1.5 F4/.5 E4/4", 0.7, legato=0.9)
    bed(32, ["Dm9", "Dm9", "A7b9", "A7b9"], pizz=True, pv=0.35)
    s.seq("bsn", bar(34), "C#4/.5 E4/.5 G4/.5 Bb4/.5 A4/2", 0.55, legato=0.6)
    return s, 36 * 4, {"ir": hall(3.6, 41, 0.4)}


# ----------------------------------------------------------------------------
# MONTE DEL OJO — la eólico/dórico, 54 BPM, 32 compases. Coro y campanas tubulares.
# ----------------------------------------------------------------------------

MO = {
    "Am": "A2 E3 A3 C4", "D/A": "A2 D3 F#3 A3", "F": "F2 C3 F3 A3", "Fmaj7": "F2 C3 E3 A3",
    "C": "C3 G3 C4 E4", "G": "G2 D3 G3 B3", "Dm": "D3 A3 D4 F4", "Esus4": "E2 B2 E3 A3",
    "E": "E2 B2 E3 G#3",
}
MO_A = ["Am", "F", "C", "G", "Am", "Dm", "Esus4", "E"]
MO_B = ["Dm", "Am", "F", "E", "Dm", "Am", "Fmaj7", "E"]
MO_BELLS = "E4/1 A4/1 B4/2 D5/3 C5/1 B4/4 r/4 E4/1 A4/1 B4/2 E5/3 D5/1 A4/4 r/4"
MO_MEL_B = "F5/2 E5/1 D5/1 C5/2 E5/2 A5/3 G5/1 G#5/4 F5/2 A5/1 G5/1 E5/2 C5/2 E5/2 D5/1 C5/1 B4/4"


def monte_ojo():
    s = Song(54, 4, name="monte_ojo")
    s.track("low", "choir", gain=1.5, rev=0.6, vowel="o", vtype="bass", attack=1.5, release=3.0, voices=4)
    s.track("ten", "choir", gain=1.0, rev=0.65, vowel="a", vtype="tenor", attack=1.5, release=3.0)
    s.track("sop", "choir", gain=1.5, rev=0.7, vowel="a", attack=0.8, release=2.5)
    s.track("bell", "tubular", gain=1.4, rev=0.75, length=9.0, pan=0.1)
    s.track("pad", "pad", gain=0.45, rev=0.5, bright=0.25, attack=2.5, release=3.5, hp=80)
    s.track("str", "strings", gain=0.9, rev=0.55, attack=1.5, release=2.0)
    s.track("timp", "timpani", gain=0.9, rev=0.5)
    s.track("bass", "bass", gain=0.4, rev=0.3)
    s.track("harp", "harp", gain=0.9, rev=0.6, pan=-0.35)
    bar = s.bar

    def bed(b, prog, low=True, ten=False, pad=True, strg=False, bass=True):
        for i, name in enumerate(prog):
            t = bar(b + i)
            c = V(MO[name])
            if low:
                s.chord("low", t, 4.2, c[:3], 0.55)
            if ten:
                s.chord("ten", t, 4.2, [m + 12 for m in c[1:]], 0.45)
            if pad:
                s.chord("pad", t, 4.3, c, 0.5)
            if strg:
                s.chord("str", t, 4.2, [m + 12 for m in c], 0.5)
            if bass:
                s.add("bass", t, 4, c[0] - 12 if c[0] >= 40 else c[0], 0.55)

    bed(0, ["Am", "D/A", "Am", "D/A"])
    s.add("bell", bar(0), 6, "A3", 0.6)
    s.add("bell", bar(2), 6, "E3", 0.5)
    for k in range(8):
        s.add("timp", bar(3) + k * 0.5, 0.5, "A2", 0.2 + 0.05 * k)
    bed(4, MO_A)
    s.seq("bell", bar(4), MO_BELLS, 0.7)
    arp(s, "harp", bar(8), "A3 C4 E4 A4", [0, 1, 2, 3], 1.0, 8, 0.3)
    bed(12, MO_B, ten=True)
    s.seq("sop", bar(12), MO_MEL_B, 0.75)
    s.add("timp", bar(15), 2, "E2", 0.5)
    s.add("timp", bar(19), 2, "E2", 0.5)
    bed(20, MO_A, ten=True, strg=True)
    s.seq("bell", bar(20), MO_BELLS, 0.8)
    s.seq("sop", bar(20), "A4/8 G4/8 A4/8 A4/4 G#4/4", 0.5)
    s.add("timp", bar(20), 2, "A2", 0.6)
    for k in range(8):
        s.add("timp", bar(27) + k * 0.5, 0.5, "E2", 0.25 + 0.05 * k)
    bed(28, ["Am", "D/A", "Am", "D/A"])
    s.add("bell", bar(28), 6, "A3", 0.6)
    s.add("bell", bar(30), 6, "E3", 0.45)
    s.seq("harp", bar(30), "A4/1 E4/1 C4/1 A3/1 F#3/4", 0.3)
    return s, 32 * 4, {"ir": hall(5.5, 51, 0.4, 0.05)}


# ----------------------------------------------------------------------------
# JARDINES DEL CABALLERO — vals melancólico en mi menor, 3/4 a 72, 52 compases.
# ----------------------------------------------------------------------------

JA = {
    "Em": ("E2", "G3 B3 E4"), "Am/E": ("E2", "A3 C4 E4"), "B7/D#": ("D#2", "F#3 A3 B3"),
    "Am": ("A2", "A3 C4 E4"), "B7": ("B1", "F#3 A3 D#4"), "C": ("C2", "G3 C4 E4"),
    "F#o": ("F#2", "A3 C4 E4"), "G": ("G2", "G3 B3 D4"), "Em/B": ("B1", "G3 B3 E4"),
    "D/F#": ("F#2", "F#3 A3 D4"), "D": ("D2", "F#3 A3 D4"), "G/B": ("B1", "G3 B3 D4"),
    "Am7": ("A2", "G3 C4 E4"),
}
JA_A = ["Em", "Am", "B7", "Em", "C", "Am", "F#o", "B7", "Em", "G", "C", "Am", "Em/B", "B7", "Em", "Em"]
JA_B = ["G", "D/F#", "Em", "C", "Am", "D", "G", "B7", "C", "G/B", "Am", "D", "G", "Em", "Am7", "B7"]
JA_MEL_A = ("B4/1 E5/1 G5/1 B5/2 A5/1 A5/1 F#5/1 D#5/1 E5/3 E5/1 G5/1 C6/1 B5/2 A5/1 "
            "A5/1 E5/1 C5/1 B4/2 D#5/1 E5/1 G5/1 B5/1 D6/2 B5/1 C6/1 B5/1 A5/1 A5/2 G5/1 "
            "G5/1 F#5/1 E5/1 F#5/1 D#5/1 B4/1 E5/3 r/3")
JA_MEL_B = ("D5/2 B4/1 A4/2 D5/1 G5/2 E5/1 E5/3 C5/2 E5/1 F#5/2 A5/1 G5/2 D5/1 D#5/3 "
            "E5/2 G5/1 D5/2 B4/1 C5/2 E5/1 A5/2 F#5/1 G5/2 B5/1 B5/2 G5/1 E5/1 C5/1 A4/1 B4/3")


def jardines():
    s = Song(72, 3, name="jardines")
    s.track("mbox", "musicbox", gain=1.5, rev=0.55, dly=0.15, pan=0.05)
    s.track("cel", "celesta", gain=0.9, rev=0.55, pan=-0.2)
    s.track("harp", "harp", gain=1.0, rev=0.4, pan=-0.3)
    s.track("pizz", "pizz", gain=1.0, rev=0.35, pan=0.25)
    s.track("str", "strings", gain=0.9, rev=0.55, attack=0.8, release=1.6)
    s.track("flute", "flute", gain=0.9, rev=0.5, pan=0.2, vib_c=11)
    s.track("bass", "bass", gain=0.45, rev=0.25)
    bar = s.bar

    def waltz(b, prog, strg=True, hv=0.4):
        for i, name in enumerate(prog):
            root, ch = JA[name]
            t = bar(b + i)
            s.add("pizz", t, 1, root, 0.65)
            s.add("pizz", t, 1, note(root) + 12, 0.35)
            s.add("bass", t, 2.2, root, 0.55)
            s.chord("harp", t + 1, 1, V(ch), hv * 0.8, strum=0.03)
            s.chord("harp", t + 2, 1, V(ch), hv * 0.7, strum=0.03)
            if strg:
                s.chord("str", t, 3.1, [m + 12 for m in V(ch)], 0.45)

    waltz(0, ["Em", "Am/E", "B7/D#", "Em"], strg=False)
    s.seq("mbox", bar(0), "E6/1 B5/1 G5/1 A5/1 E5/1 C5/1 F#5/1 D#5/1 B4/1 E5/3", 0.45)
    waltz(4, JA_A)
    s.seq("mbox", bar(4), JA_MEL_A, 0.8)
    waltz(20, JA_B, hv=0.35)
    s.seq("flute", bar(20), JA_MEL_B, 0.7)
    for i, name in enumerate(JA_B):
        ch = sorted(V(JA[name][1]))
        s.add("mbox", bar(20 + i) + 1, 1, ch[-1] + 12, 0.35)
        s.add("mbox", bar(20 + i) + 2, 1, ch[-2] + 12, 0.3)
    waltz(36, JA_A)
    s.seq("mbox", bar(36), JA_MEL_A, 0.85)
    s.seq("cel", bar(36), JA_MEL_A, 0.4, transpose=-12)
    s.seq("flute", bar(44), "G5/3 G5/3 E5/3 E5/3 E5/3 D#5/3 E5/6", 0.4)
    return s, 52 * 3, {"ir": hall(3.8, 61, 0.45)}


# ----------------------------------------------------------------------------
# CEMENTERIO RISUEÑO — danza macabra en re menor, 3/4 a 80, 48 compases.
# ----------------------------------------------------------------------------

CE = {
    "Dm": ("D2", "F4 A4 D5"), "A7": ("A1", "E4 G4 C#5"), "Gm": ("G2", "G4 Bb4 D5"),
    "Dm/F": ("F2", "F4 A4 D5"), "E7": ("E2", "E4 G#4 D5"), "Dm/C": ("C2", "F4 A4 D5"),
    "Bb": ("Bb1", "F4 Bb4 D5"), "Dm/A": ("A1", "F4 A4 D5"), "F": ("F2", "F4 A4 C5"),
    "C7": ("C2", "E4 G4 Bb4"), "C7/E": ("E2", "E4 G4 Bb4"), "F/A": ("A1", "F4 A4 C5"),
    "Gm7": ("G2", "F4 Bb4 D5"),
}
CE_A = ["Dm", "A7", "Dm", "A7", "Gm", "Dm/F", "E7", "A7", "Dm", "Dm/C", "Bb", "Gm", "Dm/A", "A7", "Dm", "Dm"]
CE_B = ["F", "C7", "F", "Dm", "Bb", "F/A", "Gm7", "C7", "F", "C7/E", "Dm", "Bb", "Gm", "A7", "Dm", "A7"]
CE_MEL_A = ("A4/1 D5/1 F5/1 E5/1 C#5/.5 D5/.5 E5/1 F5/1 A5/1 F5/1 E5/2 r/1 G5/1 Bb5/1 G5/1 "
            "F5/1 D5/.5 E5/.5 F5/1 D5/1 B4/1 G#4/1 A4/2 r/1 D5/.5 E5/.5 F5/1 D5/1 C5/.5 D5/.5 E5/1 C5/1 "
            "Bb4/.5 C5/.5 D5/1 Bb4/1 G4/1 Bb4/1 D5/1 F5/1 E5/1 D5/1 C#5/1 E5/1 A5/1 D5/1 A4/1 F4/1 D4/2 r/1")
CE_MEL_B = ("C4/1 F4/1 A4/1 G4/1 E4/1 C4/1 F4/2 A4/1 D4/3 Bb3/1 D4/1 F4/1 A4/2 F4/1 G4/1 Bb4/1 A4/1 G4/3 "
            "A4/1 C5/1 A4/1 G4/1 E4/1 C4/1 F4/1 D4/1 A3/1 Bb3/1 D4/1 F4/1 G4/1 Bb4/1 G4/1 E4/1 C#4/1 A3/1 "
            "D4/1 F4/1 A4/1 C#4/2 r/1")


def cementerio():
    s = Song(80, 3, name="cementerio")
    s.track("xylo", "xylo", gain=1.6, rev=0.4, pan=0.15)
    s.track("hpsd", "harpsichord", gain=1.0, rev=0.35, pan=-0.25)
    s.track("organ", "organ", gain=0.35, rev=0.6, attack=0.3, release=0.8, bright=0.3)
    s.track("pizz", "pizz", gain=1.1, rev=0.3, pan=0.0)
    s.track("bsn", "bassoon", gain=1.2, rev=0.35, pan=0.2)
    s.track("wood", "woodblock", gain=0.6, rev=0.35, pan=-0.4, human_t=0.0)
    s.track("bell", "tubular", gain=0.6, rev=0.85, length=7.0, pan=0.4)
    bar = s.bar

    def dance(b, prog, organ=True, bones=True, hv=0.5):
        for i, name in enumerate(prog):
            root, ch = CE[name]
            t = bar(b + i)
            s.add("pizz", t, 1, root, 0.75)
            s.chord("hpsd", t + 1, 0.6, V(ch), hv, strum=0.012)
            s.chord("hpsd", t + 2, 0.6, V(ch), hv * 0.85, strum=0.012)
            if organ:
                s.chord("organ", t, 3.05, [m - 12 for m in V(ch)], 0.5)
            if bones and i % 2 == 1:
                s.add("wood", t + 1.5, 0.2, 79, 0.45)
                s.add("wood", t + 2, 0.2, 84, 0.35)

    # Intro: el tritono de la muerte (La–Mib) afinando el violín
    for k, b in enumerate((0, 1, 2, 3)):
        s.chord("pizz", bar(b) + (2 if k % 2 == 0 else 0), 1, "A4 Eb5", 0.7)
        s.chord("hpsd", bar(b) + (2 if k % 2 == 0 else 0), 1, "A3 Eb4", 0.4)
    s.add("bell", bar(0), 6, "D4", 0.5)
    s.add("wood", bar(3) + 1, 0.2, 79, 0.5)
    s.add("wood", bar(3) + 1.5, 0.2, 82, 0.5)
    s.add("wood", bar(3) + 2, 0.2, 86, 0.5)
    dance(4, CE_A)
    s.seq("xylo", bar(4), CE_MEL_A, 0.85)
    dance(20, CE_B, hv=0.45)
    s.seq("bsn", bar(20), CE_MEL_B, 0.8, legato=0.75)
    for i in range(0, 16, 2):
        s.seq("xylo", bar(20 + i) + 2, "A5/.5 G5/.5", 0.35)
    dance(36, CE_A[:8])
    s.seq("xylo", bar(36), " ".join(CE_MEL_A.split()[:24]), 0.85)
    s.seq("hpsd", bar(36), " ".join(CE_MEL_A.split()[:24]), 0.45, transpose=-12)
    # coda: el tritono de nuevo, que reengancha con la intro
    for k, b in enumerate((44, 45, 46, 47)):
        s.chord("pizz", bar(b) + (2 if k % 2 == 0 else 0), 1, "A4 Eb5", 0.6)
    s.chord("organ", bar(44), 12, "D3 A3 D4", 0.4)
    s.add("bell", bar(46), 6, "A3", 0.35)
    return s, 48 * 3, {"ir": hall(3.4, 71, 0.45)}


# ----------------------------------------------------------------------------
# MAR DE NUBES — fa lidio, 56 BPM, 32 compases. Arpegios lentos y voces.
# ----------------------------------------------------------------------------

MN = {
    "Fmaj7": "F3 C4 E4 A4", "G/F": "F3 B3 D4 G4", "Dm9": "D3 A3 C4 E4 F4", "Am7": "A2 E3 G3 C4",
    "Bbmaj7": "Bb2 F3 A3 D4", "Csus4": "C3 G3 C4 F4", "C": "C3 G3 C4 E4", "G/D": "D3 G3 B3 D4",
    "Gm9": "G2 D3 F3 A3 Bb3",
}
MN_A = [("Fmaj7", 4), ("G/F", 4), ("Fmaj7", 4), ("G/F", 4), ("Dm9", 4), ("Am7", 4), ("Bbmaj7", 4),
        ("Csus4", 2), ("C", 2)]
MN_B = [("Dm9", 4), ("G/D", 4), ("Dm9", 4), ("G/D", 4), ("Bbmaj7", 4), ("Am7", 4), ("Gm9", 4),
        ("Csus4", 2), ("C", 2)]
MN_MEL_A = "C5/1 F5/1 G5/2 B5/3 A5/1 G5/4 r/2 A5/1 B5/1 A5/3 F5/1 E5/2 G5/2 F5/3 D5/1 F5/2 E5/2"
MN_MEL_B = "A5/2 G5/1 F5/1 B5/4 A5/2 F5/1 E5/1 D5/4 F5/2 A5/1 C6/1 E6/2 C6/2 D6/2 Bb5/1 A5/1 G5/4"


def mar_nubes():
    s = Song(56, 4, name="mar_nubes")
    s.track("pad", "pad", gain=0.5, rev=0.6, bright=0.4, attack=2.5, release=4.0, hp=120)
    s.track("aah", "choir", gain=1.6, rev=0.75, vowel="a", attack=1.0, release=3.0)
    s.track("ooh", "choir", gain=1.0, rev=0.8, vowel="u", attack=2.0, release=3.5)
    s.track("harp", "harp", gain=1.2, rev=0.6, pan=-0.3)
    s.track("cel", "celesta", gain=1.5, rev=0.65, dly=0.25, pan=0.2)
    s.track("crys", "crystal", gain=0.7, rev=0.8, dly=0.3, pan=0.4)
    s.track("glk", "glock", gain=0.5, rev=0.8, pan=-0.4)
    s.track("bass", "bass", gain=0.3, rev=0.4)
    bar = s.bar

    def bed(b, prog, harp=True, ooh=False, hv=0.38):
        t = bar(b)
        for name, d in prog:
            c = V(MN[name])
            s.chord("pad", t, d + 0.3, c, 0.5)
            s.add("bass", t, d, c[0] - 12 if c[0] >= 43 else c[0], 0.45)
            if harp:
                arp(s, "harp", t, [m + 12 for m in c], [0, 1, 2, 3, 2, 1, 2, 3], 0.5, int(d * 2), hv)
            if ooh:
                s.chord("ooh", t, d + 0.2, [m + 12 for m in c[1:4]], 0.45)
            t += d

    intro = [("Fmaj7", 4), ("G/F", 4), ("Fmaj7", 4), ("G/F", 4)]
    bed(0, intro, hv=0.32)
    s.add("crys", bar(1) + 2, 3, "B5", 0.45)
    s.add("crys", bar(3) + 2, 3, "E6", 0.4)
    bed(4, MN_A)
    s.seq("aah", bar(4), MN_MEL_A, 0.8)
    bed(12, MN_B, ooh=True, hv=0.3)
    s.seq("cel", bar(12), MN_MEL_B, 0.75)
    s.seq("glk", bar(15) + 2, "D6/.5 G6/.5 B6/1", 0.3)
    bed(20, MN_A, ooh=True)
    s.seq("aah", bar(20), MN_MEL_A, 0.85)
    s.seq("cel", bar(20), MN_MEL_A, 0.5, transpose=12)
    s.seq("glk", bar(23), "C6/1 G6/1 A6/2", 0.25)
    bed(28, intro, hv=0.28)
    s.seq("ooh", bar(28), "A4/8 B4/8", 0.4)
    s.add("crys", bar(29) + 2, 3, "B5", 0.4)
    return s, 32 * 4, {"ir": hall(6.0, 81, 0.5, 0.05), "wow": 4.5}


# ----------------------------------------------------------------------------
# CASTILLO DE LA MANO — mi frigio, 52 BPM, 28 compases. Órgano y coro grave.
# ----------------------------------------------------------------------------

CM = {"Em": "E2 B2 E3 G3 B3", "F/E": "E2 A2 C3 F3", "Am": "A2 E3 A3 C4", "G": "G2 D3 G3 B3",
      "F": "F2 C3 F3 A3", "Dm": "D2 A2 D3 F3", "C": "C2 G2 C3 E3", "E": "E2 B2 E3 G#3"}
CM_A = ["Em", "F/E", "Em", "F/E", "Am", "G", "F", "Em"]
CM_B = ["Dm", "Am", "C", "Dm", "Am", "F", "E", "E"]
CM_MOT = "B3/1 E4/1 F4/2 A4/3 G4/1 F4/4"
CM_MEL_B = "F4/2 E4/1 D4/1 C4/2 E4/2 G4/3 F4/1 E4/4 C4/2 E4/1 A4/1 C5/2 A4/2 G#4/4 B4/2 G#4/2"


def castillo_mano():
    s = Song(52, 4, name="castillo_mano")
    s.track("org", "organ", gain=0.9, rev=0.65, attack=0.25, release=1.2, bright=0.6)
    s.track("solo", "organ", gain=1.2, rev=0.7, attack=0.08, release=0.8, bright=0.7, pan=0.15,
            stops=[(1, 1.0), (2, 0.4), (3, 0.25), (4, 0.15)])
    s.track("bassch", "choir", gain=1.6, rev=0.6, vowel="u", vtype="bass", attack=1.5, release=3.0)
    s.track("ten", "choir", gain=1.5, rev=0.65, vowel="o", vtype="tenor", attack=0.7, release=2.5)
    s.track("bell", "tubular", gain=0.9, rev=0.85, length=9.0, pan=-0.2)
    s.track("timp", "timpani", gain=1.2, rev=0.45)
    s.track("str", "strings", gain=0.7, rev=0.6, attack=2.0, release=2.0)
    s.track("pad", "goblins", gain=0.4, rev=0.6, release=3.0)
    bar = s.bar

    def bed(b, prog, choir=True, strg=False, heart=True, org=True):
        for i, name in enumerate(prog):
            t = bar(b + i)
            c = V(CM[name])
            if org:
                s.chord("org", t, 4.05, c, 0.55)
            if choir:
                s.chord("bassch", t, 4.2, c[:3], 0.5)
            if strg:
                s.chord("str", t, 4.2, [m + 12 for m in c[1:]], 0.45)
            if heart:
                s.add("timp", t, 0.5, "E2", 0.55)
                s.add("timp", t + 0.5, 0.5, "E2", 0.35)

    bed(0, ["Em", "Em", "F/E", "Em"], choir=False)
    s.chord("pad", bar(0), 16, "E3 B3 F4", 0.5)
    s.add("bell", bar(0), 8, "E3", 0.6)
    bed(4, CM_A)
    s.seq("solo", bar(4), CM_MOT, 0.7)
    s.seq("solo", bar(8), "C4/1 E4/1 F4/2 E4/3 D4/1 B3/4", 0.6)
    bed(12, CM_B, strg=True)
    s.seq("ten", bar(12), CM_MEL_B, 0.8)
    s.add("bell", bar(18), 8, "E3", 0.55)
    bed(20, CM_A, strg=True)
    s.seq("ten", bar(20), CM_MOT + " r/4 C4/1 E4/1 F4/2 E4/3 D4/1 B3/4", 0.8, legato=1.05)
    s.seq("solo", bar(20), CM_MOT, 0.5, transpose=12)
    s.add("bell", bar(20), 8, "B3", 0.6)
    s.add("bell", bar(24), 8, "A3", 0.5)
    return s, 28 * 4, {"ir": hall(6.5, 91, 0.4, 0.06), "warmth": 1.0}


# ----------------------------------------------------------------------------
# COMBATE — la menor, 80 BPM, 32 compases. Pizzicato, percusión de cuento, fagot.
# ----------------------------------------------------------------------------

CB = {"Am": "A2 E3 A3 C4", "F": "F2 C3 F3 A3", "G": "G2 D3 G3 B3", "Dm": "D3 A3 D4 F4",
      "E7": "E2 B2 E3 G#3", "E": "E2 B2 E3 G#3", "Bb": "Bb2 F3 Bb3 D4"}
CB_A = ["Am", "Am", "F", "G", "Am", "Am", "Dm", "E7"]
CB_B = ["Dm", "Am", "F", "E", "Dm", "Am", "Bb", "E7"]
CB_BSN = ("A3/.5 r/.5 C4/.5 B3/.5 A3/.5 r/.5 E3/1 A3/.5 B3/.5 C4/.5 D4/.5 E4/1 r/1 "
          "F4/.5 E4/.5 D4/.5 C4/.5 A3/1 r/1 G3/.5 A3/.5 B3/.5 D4/.5 G4/1 r/1 "
          "A3/.5 r/.5 C4/.5 B3/.5 A3/.5 r/.5 E4/1 D4/.5 C4/.5 B3/.5 A3/.5 G#3/1 r/1 "
          "F4/1 D4/.5 F4/.5 A4/1 r/1 G#4/.5 F4/.5 E4/.5 D4/.5 C4/.5 B3/.5 G#3/1")
CB_FL = ("D5/1.5 E5/.5 F5/1 A5/1 E5/2 C5/1 A4/1 F5/1.5 G5/.5 A5/1 C6/1 B5/2 G#5/2 "
         "A5/1.5 G5/.5 F5/1 D5/1 E5/1.5 D5/.5 C5/1 A4/1 Bb4/1 D5/1 F5/1 Bb5/1 G#5/2 B5/2")


def _battle_drums(s, b0, nbars, density=1.0, rng=None):
    rng = rng or rng_for("drums", b0)
    for i in range(nbars):
        t = s.bar(b0 + i)
        s.add("kick", t, 1, "A1", 0.55)
        s.add("drum", t, 0.5, "A2", 0.7)
        s.add("drum", t + 1.5, 0.5, "A3", 0.45)
        s.add("drum", t + 2, 0.5, "A2", 0.55)
        s.add("drum", t + 3, 0.5, "A3", 0.5)
        if density > 0.5 and (i % 2 == 1 or rng.random() < 0.3):
            s.add("drum", t + 3.5, 0.5, "A3", 0.35)
            s.add("drum", t + 3.75, 0.5, "A3", 0.3)
        if density > 0.8:
            s.add("wood", t + 0.5, 0.2, "C6", 0.3)
            s.add("wood", t + 2.5, 0.2, "G5", 0.3)


def combate():
    s = Song(80, 4, name="combate")
    s.track("pizz", "pizz", gain=1.1, rev=0.3, pan=-0.2)
    s.track("bsn", "bassoon", gain=1.3, rev=0.3, pan=0.15)
    s.track("flute", "flute", gain=0.85, rev=0.4, pan=0.25)
    s.track("str", "strings", gain=0.7, rev=0.45, attack=0.4, release=1.0)
    s.track("drum", "drum", gain=0.9, rev=0.25, slap=0.6, human_t=0.004)
    s.track("kick", "kick", gain=0.7, rev=0.2, human_t=0.0)
    s.track("wood", "woodblock", gain=0.6, rev=0.3, pan=0.35)
    s.track("timp", "timpani", gain=1.0, rev=0.4)
    s.track("glk", "glock", gain=0.5, rev=0.5, pan=-0.3)
    s.track("bass", "bass", gain=0.35, rev=0.15)
    bar = s.bar

    def ost(b, prog, pv=0.55, strg=True):
        for i, name in enumerate(prog):
            t = bar(b + i)
            c = V(CB[name])
            arp(s, "pizz", t, c, [0, 1, 2, 1, 3, 1, 2, 1], 0.5, 8, pv, dur=0.5)
            s.add("bass", t, 3.8, c[0] - 12 if c[0] >= 40 else c[0], 0.5)
            if strg:
                s.chord("str", t, 4.1, [m + 12 for m in c[1:]], 0.4)

    ost(0, ["Am", "Am", "F", "E"], strg=False, pv=0.45)
    _battle_drums(s, 2, 2, 0.6)
    for k in range(8):
        s.add("timp", bar(3) + 2 + k * 0.25, 0.25, "E2", 0.25 + 0.06 * k)
    ost(4, CB_A)
    _battle_drums(s, 4, 8)
    s.seq("bsn", bar(4), CB_BSN, 0.85, legato=0.8)
    ost(12, CB_B)
    _battle_drums(s, 12, 8, 0.7)
    s.seq("flute", bar(12), CB_FL, 0.8)
    s.seq("bsn", bar(12), "D3/2 A2/2 A2/2 E3/2 F3/2 C3/2 E3/2 G#2/2 D3/2 F3/2 A2/2 C3/2 Bb2/2 F3/2 E3/2 G#2/2",
          0.6, legato=0.5)
    ost(20, CB_A)
    _battle_drums(s, 20, 8)
    s.seq("bsn", bar(20), CB_BSN, 0.85, legato=0.8)
    s.seq("flute", bar(20), "E5/4 C5/4 C5/4 D5/4 E5/4 A5/4 A5/2 F5/2 G#5/4", 0.55)
    for b in (21, 23, 25, 27):
        s.seq("glk", bar(b) + 3, "E6/.25 A6/.25 C7/.5", 0.3)
    ost(28, ["Dm", "Am", "Bb", "E7"], pv=0.5)
    _battle_drums(s, 28, 4, 1.0)
    s.add("timp", bar(28), 1, "D2", 0.6)
    s.add("timp", bar(30), 1, "Bb1", 0.6)
    for k in range(8):
        s.add("timp", bar(31) + 2 + k * 0.25, 0.25, "E2", 0.3 + 0.06 * k)
    return s, 32 * 4, {"ir": hall(2.6, 101, 0.45), "target_rms": -17.5}


# ----------------------------------------------------------------------------
# COMBATE DE DUENDES — re dórico con swing, 80 BPM, 26 compases. Tambor y cascabeles.
# ----------------------------------------------------------------------------

DU = {"Dm": "D3 A3 D4 F4", "C": "C3 G3 C4 E4", "Bb": "Bb2 F3 Bb3 D4", "A7": "A2 E3 G3 C#4",
      "F": "F2 C3 F3 A3", "Gm": "G2 D3 G3 Bb3"}
DU_A = ["Dm", "C", "Dm", "C", "Bb", "C", "Dm", "A7"]
DU_B = ["Bb", "F", "C", "Dm", "Bb", "F", "Gm", "A7"]
DU_OCA = ("D5/.5 F5/.5 A5/.5 F5/.5 G5/.5 E5/.5 D5/1 E5/.5 G5/.5 C6/.5 G5/.5 E5/1 C5/1 "
          "D5/.5 F5/.5 A5/.5 B5/.5 A5/.5 G5/.5 F5/1 E5/.5 D5/.5 C5/.5 E5/.5 D5/2 "
          "F5/.5 G5/.5 F5/.5 D5/.5 Bb4/1 D5/1 E5/.5 F5/.5 E5/.5 C5/.5 G4/1 C5/1 "
          "D5/.5 E5/.5 F5/.5 G5/.5 A5/1 F5/1 E5/.5 C#5/.5 E5/.5 G5/.5 A5/2")
DU_BSN = ("Bb3/.5 D4/.5 F4/.5 D4/.5 Bb3/1 r/1 A3/.5 C4/.5 F4/.5 C4/.5 A3/1 r/1 "
          "G3/.5 C4/.5 E4/.5 C4/.5 G3/1 r/1 A3/.5 D4/.5 F4/.5 A4/.5 D4/2 "
          "Bb3/.5 D4/.5 F4/.5 Bb4/.5 A4/.5 G4/.5 F4/1 A3/.5 C4/.5 F4/.5 A4/.5 G4/.5 F4/.5 E4/1 "
          "G3/.5 Bb3/.5 D4/.5 G4/.5 F4/.5 E4/.5 D4/1 C#4/.5 E4/.5 A4/.5 G4/.5 E4/1 C#4/1")


def combate_duendes():
    s = Song(80, 4, name="combate_duendes")
    s.track("oca", "ocarina", gain=1.0, rev=0.35, pan=0.15)
    s.track("bsn", "bassoon", gain=1.3, rev=0.3, pan=-0.1)
    s.track("oom", "bassoon", gain=0.9, rev=0.25, pan=0.05)
    s.track("pizz", "pizz", gain=1.0, rev=0.3, pan=-0.3)
    s.track("snare", "drum", gain=0.85, rev=0.3, snare=0.9, slap=0.3, t60=0.18, human_t=0.004)
    s.track("kick", "kick", gain=0.75, rev=0.2, human_t=0.0)
    s.track("sleigh", "sleigh", gain=0.5, rev=0.35, pan=0.4)
    s.track("glk", "glock", gain=0.55, rev=0.45, pan=-0.35)
    s.track("wood", "woodblock", gain=0.6, rev=0.3, pan=0.3)
    bar = s.bar

    def band(b, prog, oom=True, drums=True):
        for i, name in enumerate(prog):
            t = bar(b + i)
            c = V(DU[name])
            if oom:
                s.add("oom", t, 0.6, c[0], 0.6)
                s.add("oom", t + 2, 0.6, c[1] - 12 if c[1] - 12 >= c[0] else c[1], 0.5)
                s.chord("pizz", t + 1, 0.5, c[1:], 0.4)
                s.chord("pizz", t + 3, 0.5, c[1:], 0.35)
            if drums:
                s.add("kick", t, 1, "A1", 0.6)
                s.add("kick", t + 2, 1, "A1", 0.45)
                s.add("snare", t + 1, 0.5, "G3", 0.6)
                s.add("snare", t + 1.5, 0.5, "G3", 0.25)
                s.add("snare", t + 3, 0.5, "G3", 0.6)
                s.add("sleigh", t + 1, 0.3, "C5", 0.45)
                s.add("sleigh", t + 3, 0.3, "C5", 0.45)
                if i % 4 == 3:
                    for k in range(4):
                        s.add("snare", t + 3 + k * 0.25, 0.25, "G3", 0.3 + 0.1 * k)

    # intro: el tamborilero duende
    for k in range(16):
        s.add("snare", bar(0) + k * 0.25, 0.25, "G3", 0.2 + 0.03 * k)
    s.add("kick", bar(1), 1, "A1", 0.7)
    for k in range(4):
        s.add("snare", bar(1) + 2 + k * 0.5, 0.5, "G3", 0.5)
    s.add("wood", bar(1) + 3.5, 0.2, "D6", 0.5)
    band(2, DU_A)
    s.seq("oca", bar(2), DU_OCA, 0.85)
    band(10, DU_B)
    s.seq("bsn", bar(10), DU_BSN, 0.9, legato=0.75)
    s.seq("oca", bar(10), "D5/4 C5/4 C5/4 D5/4 D5/4 C5/4 Bb4/4 C#5/4", 0.45)
    band(18, DU_A)
    s.seq("oca", bar(18), DU_OCA, 0.85)
    s.seq("glk", bar(18), DU_OCA, 0.3, transpose=12)
    for b in (19, 21, 23):
        s.add("wood", bar(b) + 3.5, 0.2, "D6", 0.45)
    s.swing(0.09, tracks=["oca", "bsn", "glk", "sleigh", "snare", "pizz"])
    return s, 26 * 4, {"ir": hall(2.4, 111, 0.45), "target_rms": -17.5}


# ----------------------------------------------------------------------------
# JEFE — re frigio, 76 BPM, 32 compases. Órgano, coro, timbales, pizzicato y campanas.
# ----------------------------------------------------------------------------

JE = {"Dm": "D3 A3 D4 F4", "Eb/D": "D3 G3 Bb3 Eb4", "Bb": "Bb2 F3 Bb3 D4", "C": "C3 G3 C4 E4",
      "A": "A2 E3 A3 C#4", "A7": "A2 E3 G3 C#4", "Gm": "G2 D3 G3 Bb3", "Dm/F": "F2 A3 D4 F4",
      "Eb": "Eb3 G3 Bb3 Eb4"}
JE_A = ["Dm", "Eb/D", "Dm", "Eb/D", "Bb", "C", "A", "A7"]
JE_B = ["Gm", "Dm/F", "Eb", "A", "Gm", "Dm/F", "Eb", "A7"]
JE_MEL_A = ("D4/2 F4/1 E4/1 Eb4/3 D4/1 A4/2 Bb4/1 A4/1 G4/2 F4/1 Eb4/1 D4/1 F4/1 Bb4/2 "
            "C5/2 Bb4/1 A4/1 A4/4 C#4/2 E4/2")
JE_MEL_B = "G5/2 F5/1 D5/1 F5/2 A5/2 G5/1.5 F5/.5 Eb5/2 E5/4 G5/2 Bb5/1 A5/1 F5/2 D5/2 Eb5/2 D5/1 C5/1 C#5/4"


def jefe():
    s = Song(76, 4, name="jefe")
    s.track("org", "organ", gain=0.75, rev=0.55, attack=0.1, release=0.6, bright=0.5)
    s.track("low", "choir", gain=1.6, rev=0.55, vowel="a", vtype="tenor", attack=0.25, release=1.5)
    s.track("high", "choir", gain=1.5, rev=0.6, vowel="a", attack=0.3, release=1.8)
    s.track("pizz", "pizz", gain=1.1, rev=0.3, pan=-0.25)
    s.track("str", "strings", gain=0.8, rev=0.5, attack=0.3, release=1.0)
    s.track("timp", "timpani", gain=1.1, rev=0.4)
    s.track("kick", "kick", gain=0.7, rev=0.25, human_t=0.0)
    s.track("drum", "drum", gain=0.8, rev=0.3, slap=0.5)
    s.track("bell", "tubular", gain=0.9, rev=0.75, length=6.0, pan=0.25)
    s.track("bass", "bass", gain=0.4, rev=0.2)
    bar = s.bar

    def drive(b, prog, org=True, strg=True, drums=True, pv=0.6):
        for i, name in enumerate(prog):
            t = bar(b + i)
            c = V(JE[name])
            arp(s, "pizz", t, c, [0, 1, 2, 1, 3, 1, 2, 1], 0.5, 8, pv, dur=0.5)
            s.add("bass", t, 3.8, c[0] - 12, 0.5)
            if org:
                s.chord("org", t, 4.0, c, 0.5)
            if strg:
                s.chord("str", t, 4.1, [m + 12 for m in c[1:]], 0.4)
            if drums:
                s.add("kick", t, 1, "A1", 0.6)
                s.add("kick", t + 2, 1, "A1", 0.5)
                s.add("drum", t + 1, 0.5, "D3", 0.4)
                s.add("drum", t + 3, 0.5, "D3", 0.45)
                s.add("drum", t + 3.5, 0.5, "D3", 0.3)

    drive(0, ["Dm", "Eb/D", "Dm", "Eb/D"], org=False, strg=False, drums=False, pv=0.5)
    for b in (0, 1, 2, 3):
        s.add("timp", bar(b), 1, "D2", 0.55)
        s.add("timp", bar(b) + 2.5, 1, "D2", 0.35)
    for k in range(8):
        s.add("timp", bar(3) + 2 + k * 0.25, 0.25, "A2", 0.3 + 0.06 * k)
    drive(4, JE_A)
    s.seq("low", bar(4), JE_MEL_A, 0.85)
    s.add("bell", bar(4), 4, "D4", 0.55)
    drive(12, JE_B)
    s.seq("high", bar(12), JE_MEL_B, 0.8)
    s.add("bell", bar(12), 4, "G4", 0.5)
    s.add("bell", bar(16), 4, "G4", 0.45)
    for k in range(8):
        s.add("timp", bar(19) + 2 + k * 0.25, 0.25, "A2", 0.3 + 0.06 * k)
    drive(20, JE_A)
    s.seq("low", bar(20), JE_MEL_A, 0.9)
    s.seq("high", bar(20), JE_MEL_A, 0.6, transpose=12)
    s.add("bell", bar(20), 4, "D4", 0.6)
    s.add("bell", bar(24), 4, "Bb3", 0.55)
    drive(28, ["Eb/D", "Dm", "Eb/D", "A7"], org=False, pv=0.65)
    for b in (28, 29, 30):
        s.add("timp", bar(b), 1, "D2", 0.6)
    for k in range(16):
        s.add("timp", bar(31) + k * 0.25, 0.25, "A2", 0.25 + 0.03 * k)
    return s, 32 * 4, {"ir": hall(3.6, 121, 0.4), "target_rms": -17.5}


# ----------------------------------------------------------------------------
# JEFE FINAL: EL REY INSOMNE — re frigio, 70 BPM. El motivo principal, deformado
# (La Re Mib Sol# Sol Mib), y la Nana Perdida que suena en las cajas de música.
# ----------------------------------------------------------------------------

JR = {"Dm": "D2 A2 D3 F3", "Eb/D": "D2 G2 Bb2 Eb3", "Gm/D": "D2 G2 Bb2 D3", "Ab/D": "D2 Ab2 C3 Eb3",
      "A7": "A1 E2 G2 C#3", "D": "D2 A2 D3 F#3", "G": "G1 D2 G2 B2", "A": "A1 E2 A2 C#3",
      "Dmaj7": "D2 A2 C#3 F#3", "E/D": "D2 B2 E3 G#3", "Bbmaj7#5": "Bb1 D2 F#2 A2"}
MOT_DEF = "A3/1 D4/1 Eb4/2 G#4/3 G4/1 Eb4/4"  # el motivo deformado, aumentado


def jefe_rey():
    s = Song(70, 4, name="jefe_rey")
    s.track("org", "organ", gain=0.9, rev=0.6, attack=0.15, release=1.0, bright=0.45)
    s.track("solo", "organ", gain=1.1, rev=0.65, attack=0.06, release=0.6, bright=0.8, pan=0.1,
            stops=[(0.5, 0.4), (1, 1.0), (2, 0.5), (3, 0.3), (4, 0.2)])
    s.track("bassch", "choir", gain=1.6, rev=0.6, vowel="o", vtype="bass", attack=0.6, release=2.0)
    s.track("high", "choir", gain=1.5, rev=0.65, vowel="a", attack=0.3, release=2.0)
    s.track("mbox", "musicbox", gain=1.6, rev=0.6, dly=0.2, pan=-0.2, detune_c=8.0)
    s.track("cel", "celesta", gain=1.4, rev=0.6, pan=0.2)
    s.track("pizz", "pizz", gain=1.0, rev=0.35, pan=-0.3)
    s.track("timp", "timpani", gain=1.1, rev=0.45)
    s.track("bell", "tubular", gain=0.9, rev=0.8, length=7.0)
    s.track("str", "strings", gain=0.7, rev=0.55, attack=0.8, release=1.5)
    s.track("pad", "pad", gain=0.5, rev=0.6, bright=0.35, attack=1.5, release=2.5, hp=100)
    s.track("kick", "kick", gain=0.6, rev=0.25, human_t=0.0)

    def bed(t, names, beats=4, org=True, choir=True, pizz=True, heart=True, strg=False):
        for i, name in enumerate(names):
            c = V(JR[name])
            tt = t + i * beats
            if org:
                s.chord("org", tt, beats, c, 0.55)
            if choir:
                s.chord("bassch", tt, beats + 0.2, [m + 12 for m in c[:3]], 0.5)
            if pizz:
                arp(s, "pizz", tt, [m + 12 for m in c], [0, 1, 2, 3, 2, 1, 2, 1], 0.5, int(beats * 2), 0.5,
                    dur=0.5)
            if heart:
                s.add("timp", tt, 0.5, "D2", 0.55)
                s.add("timp", tt + 0.5, 0.5, "D2", 0.35)
            if strg:
                s.chord("str", tt, beats + 0.1, [m + 24 for m in c[1:]], 0.4)

    # Intro (0-15): latido y la primera sombra de la nana, desafinada
    bed(0, ["Dm", "Eb/D", "Dm", "Eb/D"], pizz=False, choir=False)
    s.seq("mbox", 9, "A5/1 F#6/2 E6/1", 0.35)
    s.add("bell", 0, 6, "D3", 0.6)
    # A (16-47): el motivo deformado en el órgano, luego en el coro una cuarta arriba
    bed(16, ["Dm", "Eb/D", "Dm", "Gm/D", "Ab/D", "Gm/D", "A7", "A7"], strg=True)
    s.seq("solo", 16, MOT_DEF, 0.75)
    s.seq("high", 28, MOT_DEF, 0.75, transpose=5)
    for k in range(16):
        s.add("timp", 44 + k * 0.25, 0.25, "A2", 0.25 + 0.03 * k)
    s.add("bell", 16, 6, "D4", 0.55)
    # B (48-83): las cajas de música — la Nana Perdida en 3/4 interrumpe al Rey
    t = 48
    nana = nana_text()
    for ph in range(2):
        harm = ["D", "D", "G", "A", "D", "D"] if ph == 0 else ["Dm", "Dm", "Gm/D", "A7", "Dm", "Bbmaj7#5"]
        for i, h in enumerate(harm):
            c = V(JR[h])
            s.chord("pad", t + i * 3, 3.2, [m + 12 for m in c], 0.45)
            s.add("pizz", t + i * 3, 1, c[0] + 12, 0.45)
        s.seq("mbox", t + 2, nana, 0.8)
        s.seq("cel", t + 2, nana, 0.45, transpose=-12)
        if ph == 1:
            s.chord("bassch", t, 18, "D3 A3", 0.4)
        t += 18
    # A' (84-115): el Rey despierta del todo — coro agudo, campanas, órgano
    bed(84, ["Dm", "Eb/D", "Dm", "Gm/D", "Ab/D", "Gm/D", "A7", "A7"], strg=True)
    s.seq("high", 84, MOT_DEF, 0.85, transpose=12)
    s.seq("solo", 84, MOT_DEF, 0.6)
    s.seq("high", 96, MOT_DEF, 0.85, transpose=17)
    for b in (84, 92, 100):
        s.add("bell", b, 6, "D4", 0.55)
        s.add("kick", b, 1, "A1", 0.6)
    for k in range(16):
        s.add("timp", 112 + k * 0.25, 0.25, "A2", 0.25 + 0.035 * k)
    # C (116-131): un instante de calma — el motivo original, sano, en la celesta…
    bed(116, ["Dmaj7", "E/D"], beats=4, org=False, choir=False, pizz=False, heart=False)
    s.chord("pad", 116, 4.2, "D3 A3 C#4 F#4", 0.5)
    s.chord("pad", 120, 4.2, "D3 B3 E4 G#4", 0.5)
    s.seq("cel", 116, motivo_text(), 0.8)
    s.seq("mbox", 116, motivo_text(12), 0.45)
    # …y vuelve la sombra
    bed(124, ["Eb/D", "A7"], beats=4, pizz=True, strg=True)
    s.seq("solo", 124, "Eb4/2 D4/2 C#4/4", 0.6)
    return s, 132, {"ir": hall(5.0, 131, 0.38, 0.05), "target_rms": -18.0}


# ----------------------------------------------------------------------------
# FINAL: DESPERTAR — re mayor, 60 BPM, 40 compases. Amanecer cálido y agridulce.
# ----------------------------------------------------------------------------

FD = {"D": "D3 A3 D4 F#4", "A/C#": "C#3 A3 C#4 E4", "Bm": "B2 F#3 B3 D4", "G": "G2 D3 G3 B3",
      "D/F#": "F#2 A3 D4 F#4", "Em7": "E2 B2 D3 G3", "A": "A2 E3 A3 C#4", "Asus4": "A2 E3 A3 D4",
      "Gmaj7": "G2 D3 F#3 B3", "Dmaj7": "D3 A3 C#4 F#4", "E/D": "D3 B3 E4 G#4"}
FD_A = ["D", "A/C#", "Bm", "G", "D/F#", "G", "Em7", "A"]
FD_B = ["Bm", "G", "D", "A", "Bm", "G", "Em7", "A"]
FD_MEL_A = ("A4/.5 D5/.5 E5/1 G5/1.5 F#5/.5 E5/2 D5/1 C#5/1 D5/1.5 F#5/.5 B5/2 A5/2 G5/1 F#5/1 "
            "F#5/1 E5/1 D5/1 A4/1 B4/1.5 D5/.5 G5/2 F#5/1 E5/1 D5/1 E5/1 E5/4")
FD_MEL_B = "F#5/3 E5/1 D5/2 B4/2 A4/3 D5/1 C#5/4 D5/2 F#5/1 B5/1 A5/2 G5/1 F#5/1 G5/2 E5/1 B4/1 C#5/2 E5/2"


def final_despertar():
    s = Song(60, 4, name="final_despertar")
    s.track("str", "strings", gain=1.0, rev=0.55, attack=1.2, release=2.0, bright=0.5)
    s.track("pad", "pad", gain=0.45, rev=0.5, bright=0.45, attack=1.5, release=3.0, hp=110)
    s.track("flute", "flute", gain=1.0, rev=0.5, pan=0.15, vib_c=11)
    s.track("harp", "harp", gain=1.3, rev=0.45, pan=-0.3)
    s.track("aah", "choir", gain=1.4, rev=0.65, vowel="a", attack=0.9, release=2.5)
    s.track("ooh", "choir", gain=1.0, rev=0.7, vowel="o", attack=1.5, release=3.0)
    s.track("cel", "celesta", gain=1.4, rev=0.55, dly=0.2, pan=0.25)
    s.track("glk", "glock", gain=0.5, rev=0.6, pan=-0.2)
    s.track("bell", "tubular", gain=0.8, rev=0.8, length=8.0, pan=0.1)
    s.track("bass", "bass", gain=0.4, rev=0.25)
    bar = s.bar

    def bed(b, prog, strg=True, harp=True, pad=True, hv=0.4, ooh=False):
        for i, name in enumerate(prog):
            t = bar(b + i)
            c = V(FD[name])
            if pad:
                s.chord("pad", t, 4.3, c, 0.5)
            if strg:
                s.chord("str", t, 4.2, [m + 12 for m in c[1:]], 0.45)
            if harp:
                arp(s, "harp", t, [m + 12 for m in c], [0, 1, 2, 3, 4, 3, 2, 1], 0.5, 8, hv)
            if ooh:
                s.chord("ooh", t, 4.2, [m + 12 for m in c[1:]], 0.4)
            s.add("bass", t, 4, c[0] - 12 if c[0] >= 40 else c[0], 0.5)

    bed(0, ["D", "Gmaj7", "D", "Asus4"], strg=False, hv=0.35)
    s.seq("glk", bar(1) + 2, "F#6/1 A6/1", 0.3)
    bed(4, FD_A)
    s.seq("flute", bar(4), FD_MEL_A, 0.8)
    bed(12, FD_A, ooh=True)
    s.seq("aah", bar(12), FD_MEL_A, 0.8)
    s.seq("flute", bar(12), "F#5/4 E5/4 F#5/4 D5/4 A5/4 B5/4 B5/2 G5/2 A5/4", 0.45)
    bed(20, FD_B, hv=0.35)
    s.seq("cel", bar(20), FD_MEL_B, 0.75)
    s.seq("ooh", bar(20), FD_MEL_B, 0.45, transpose=-12)
    s.add("bell", bar(20), 6, "B3", 0.45)
    bed(28, FD_A, ooh=True)
    s.seq("flute", bar(28), FD_MEL_A, 0.85)
    s.seq("aah", bar(28), FD_MEL_A, 0.6, transpose=-12)
    s.seq("glk", bar(28), FD_MEL_A, 0.25, transpose=12)
    s.add("bell", bar(28), 7, "D4", 0.55)
    s.add("bell", bar(32), 7, "A3", 0.45)
    # coda: el recuerdo del sueño (el motivo lidio original) se despide
    bed(36, ["Dmaj7", "E/D", "Dmaj7", "E/D"], strg=True, hv=0.3)
    s.seq("cel", bar(36), motivo_text(0, 1.5), 0.65)
    s.seq("cel", bar(38) + 2, "A5/.5 D6/.5 E6/4", 0.45)
    return s, 40 * 4, {"ir": hall(4.5, 141, 0.5)}


# ----------------------------------------------------------------------------
# FINAL: QUEDARSE — la nana, en menor y desafinada. 3/4 a 54, 5 frases.
# ----------------------------------------------------------------------------

NANA_MENOR = "A5/1 F6/2 E6/1 D6/2 Bb5/1 C#6/3 D6/3"


def final_quedarse():
    s = Song(54, 3, name="final_quedarse")
    s.track("mbox", "musicbox", gain=1.6, rev=0.65, dly=0.25, detune_c=14.0, pan=0.05)
    s.track("cel", "celesta", gain=1.2, rev=0.7, pan=-0.25, detune_c=10.0)
    s.track("pad", "pad", gain=0.55, rev=0.65, bright=0.25, attack=2.5, release=4.0, hp=90)
    s.track("ooh", "choir", gain=1.5, rev=0.75, vowel="u", attack=0.8, release=2.5)
    s.track("low", "choir", gain=1.0, rev=0.7, vowel="o", vtype="bass", attack=2.0, release=3.0)
    s.track("glk", "glock", gain=0.45, rev=0.85, dly=0.3, pan=0.4, detune_c=20.0)
    s.track("bass", "bass", gain=0.35, rev=0.4)
    HM = [("D3 F3 A3", "D2"), ("C#3 F3 A3", "C#2"), ("Bb2 D3 G3", "Bb1"), ("A2 E3 G3 C#4", "A1"),
          ("D3 F3 A3", "D2"), ("Bb2 D3 F#3 A3", "Bb1")]
    HM_MAJ = [("Bb2 D3 F#3 A3", "Bb1"), ("Bb2 D3 F#3 A3", "Bb1"), ("G2 B2 D3", "G1"), ("A2 C#3 E3", "A1"),
              ("Bb2 D3 F#3 A3", "Bb1"), ("Bb2 D3 F#3 A3", "Bb1")]
    for ph in range(5):
        t = ph * 18
        harm = HM_MAJ if ph == 3 else HM
        if ph in (1, 2, 3):
            for i, (c, b) in enumerate(harm):
                s.chord("pad", t + i * 3, 3.3, c, 0.5)
                s.add("bass", t + i * 3, 3, b, 0.45)
        else:
            s.chord("pad", t, 18, "D3 A3", 0.35)
        if ph == 3:
            s.seq("mbox", t + 2, nana_text(), 0.7)
        elif ph == 2:
            s.seq("ooh", t + 2, NANA_MENOR, 0.6, transpose=-12)
            s.seq("mbox", t + 5, NANA_MENOR, 0.55)
            s.chord("low", t, 18, "D3 A3", 0.4)
        else:
            s.seq("mbox", t + 2, NANA_MENOR, 0.75 if ph < 4 else 0.55)
        if ph == 1:
            s.seq("cel", t + 15, "D5/1 C#5/1 A4/1", 0.45)
        if ph == 3:
            s.seq("glk", t + 14, "A6/.5 G#6/.5 A6/.5 G#6/.5 A6/1", 0.3)
    return s, 90, {"ir": hall(5.5, 151, 0.45, 0.05), "wow": 13.0}


# ----------------------------------------------------------------------------
# NANA PERDIDA — 7 notas en caja de música, 3/4 a 66. Cuatro frases.
# ----------------------------------------------------------------------------

def nana_perdida():
    s = Song(66, 3, name="nana_perdida")
    s.track("mbox", "musicbox", gain=1.6, rev=0.55, dly=0.12, pan=0.0)
    s.track("cel", "celesta", gain=1.1, rev=0.6, pan=-0.2)
    s.track("harp", "harp", gain=1.0, rev=0.5, pan=0.25)
    s.track("pad", "pad", gain=0.45, rev=0.6, bright=0.3, attack=2.0, release=3.5, hp=110)
    s.track("ooh", "choir", gain=0.9, rev=0.75, vowel="u", attack=1.5, release=3.0)
    s.track("glk", "glock", gain=0.5, rev=0.7, pan=0.3)
    harm = ["D3 A3 D4", "D3 A3 F#4", "G2 D3 B3", "A2 E3 C#4", "D3 A3 F#4", "D3 A3 E4"]
    for ph in range(4):
        t = ph * 18
        if ph == 0:
            s.chord("pad", t, 18, "D3 A3", 0.4)
        else:
            for i, c in enumerate(harm):
                s.chord("pad", t + i * 3, 3.3, c, 0.45)
                if ph >= 1:
                    s.chord("harp", t + i * 3, 2, c, 0.4, strum=0.06)
        s.seq("mbox", t + 2, nana_text(), 0.85 if ph != 3 else 0.75)
        if ph == 2:
            s.seq("cel", t + 2, nana_text(-12), 0.5)
            for i, c in enumerate(harm):
                s.chord("ooh", t + i * 3, 3.2, [m + 12 for m in V(c)[1:]], 0.35)
        if ph == 3:
            s.add("glk", t + 12, 3, "D6", 0.3)
    return s, 72, {"ir": hall(4.0, 161, 0.5)}


# ----------------------------------------------------------------------------
# STINGERS (no hacen bucle)
# ----------------------------------------------------------------------------

def _sting(name, bpm=60):
    s = Song(bpm, 4, name=name)
    return s


def sting_vela():
    s = _sting("sting_vela")
    s.track("harp", "harp", gain=1.2, rev=0.5, pan=-0.2, human_t=0.0)
    s.track("aah", "choir", gain=1.3, rev=0.7, vowel="a", attack=0.9, release=2.0)
    s.track("cel", "celesta", gain=1.5, rev=0.6, dly=0.2, pan=0.2)
    s.track("crys", "crystal", gain=0.7, rev=0.75)
    s.track("pad", "pad", gain=0.5, rev=0.6, bright=0.45, attack=0.8, release=2.5)
    for i, m in enumerate(V("D4 E4 F#4 A4 B4 D5 E5 F#5 A5")):
        s.add("harp", i * 0.09, 2, m, 0.45 + 0.03 * i)
    s.chord("aah", 0.3, 2.6, "D4 A4 E5 F#5", 0.65)
    s.chord("pad", 0.0, 2.8, "D3 A3 E4 F#4", 0.5)
    s.seq("cel", 0.9, "A5/.5 D6/.5 E6/2", 0.7)
    s.add("crys", 1.9, 2, "A6", 0.4)
    return s, 4, {"loop": False, "tail": 5.0, "wow": 2.0, "target_rms": -18}


def sting_descubrimiento():
    s = _sting("sting_descubrimiento", 72)
    s.track("cel", "celesta", gain=1.5, rev=0.55, dly=0.2)
    s.track("glk", "glock", gain=0.6, rev=0.6, pan=0.3)
    s.track("pad", "pad", gain=0.55, rev=0.6, bright=0.45, attack=0.5, release=3.0)
    s.track("harp", "harp", gain=1.0, rev=0.5, pan=-0.3, human_t=0.0)
    s.track("crys", "crystal", gain=0.6, rev=0.8)
    s.track("aah", "choir", gain=1.0, rev=0.7, vowel="o", attack=0.8, release=2.5)
    s.chord("pad", 0, 3, "D3 B3 E4 G#4", 0.5)
    s.chord("pad", 3, 4, "D3 A3 C#4 F#4", 0.55)
    s.seq("cel", 0, motivo_text(), 0.8)
    s.seq("glk", 0, motivo_text(12), 0.3)
    arp(s, "harp", 3, "D4 A4 C#5 E5 F#5", [0, 1, 2, 3, 4], 0.12, 5, 0.45, dur=3)
    s.chord("aah", 3, 3, "A4 C#5 F#5", 0.5)
    s.add("crys", 3.5, 3, "E6", 0.4)
    return s, 6, {"loop": False, "tail": 5.0, "wow": 2.0, "target_rms": -18}


def sting_brasa():
    s = _sting("sting_brasa", 66)
    s.track("aah", "choir", gain=1.5, rev=0.65, vowel="a", attack=0.6, release=2.5)
    s.track("low", "choir", gain=1.1, rev=0.6, vowel="o", vtype="tenor", attack=0.6, release=2.5)
    s.track("bell", "tubular", gain=1.0, rev=0.8, length=8.0)
    s.track("harp", "harp", gain=1.2, rev=0.5, pan=-0.3, human_t=0.0)
    s.track("cel", "celesta", gain=1.4, rev=0.6, dly=0.2, pan=0.2)
    s.track("timp", "timpani", gain=1.1, rev=0.4, human_t=0.0)
    s.track("pad", "pad", gain=0.55, rev=0.55, bright=0.55, attack=0.4, release=3.5)
    s.track("crys", "crystal", gain=0.6, rev=0.8, pan=0.4)
    for k in range(10):
        s.add("timp", k * 0.15, 0.2, "A2", 0.2 + 0.05 * k)
    s.add("timp", 1.6, 1, "D2", 0.9)
    for i, m in enumerate(V("A3 D4 E4 F#4 A4 B4 C#5 D5 E5 F#5 A5 B5")):
        s.add("harp", 0.4 + i * 0.07, 2, m, 0.4 + 0.03 * i)
    s.seq("cel", 1.6, "A5/.5 D6/.5 E6/1 G#6/1.5 F#6/.5", 0.75)
    s.chord("aah", 1.6, 5, "D4 A4 C#5 F#5 G#5", 0.7)
    s.chord("low", 1.6, 5, "D3 A3 E4", 0.6)
    s.chord("pad", 1.6, 5, "D3 A3 E4 G#4 C#5", 0.6)
    s.add("bell", 1.6, 7, "D4", 0.7)
    s.add("bell", 2.6, 7, "A4", 0.45)
    s.add("crys", 4.0, 3, "F#6", 0.4)
    return s, 7, {"loop": False, "tail": 6.0, "wow": 2.0, "target_rms": -17}


def sting_muerte():
    s = _sting("sting_muerte", 56)
    s.track("cel", "celesta", gain=1.4, rev=0.7, dly=0.2)
    s.track("mbox", "musicbox", gain=1.0, rev=0.7, detune_c=15.0, pan=-0.2)
    s.track("ooh", "choir", gain=1.3, rev=0.75, vowel="u", attack=0.8, release=3.0)
    s.track("pad", "pad", gain=0.5, rev=0.7, bright=0.2, attack=0.6, release=3.5)
    s.track("bell", "tubular", gain=0.6, rev=0.85, length=7.0)
    s.seq("cel", 0, "E5/1 C#5/1 A4/1 F#4/3", 0.7)
    s.seq("mbox", 0.5, "E6/1 C#6/1 A5/1", 0.35)
    s.chord("ooh", 0.2, 4, "F#3 C#4 A4", 0.6)
    s.chord("pad", 0, 4.5, "F#2 C#3 A3 E4", 0.5)
    s.add("bell", 3, 6, "F#3", 0.5)
    return s, 6, {"loop": False, "tail": 6.0, "wow": 6.0, "target_rms": -19}


def sting_mision():
    s = _sting("sting_mision", 90)
    s.track("harp", "harp", gain=1.2, rev=0.45, pan=-0.2, human_t=0.0)
    s.track("glk", "glock", gain=0.8, rev=0.55, pan=0.25)
    s.track("pizz", "pizz", gain=1.0, rev=0.35)
    s.track("cel", "celesta", gain=1.2, rev=0.55, dly=0.15)
    s.seq("harp", 0, "D5/.5 F#5/.5 A5/2", 0.6)
    s.seq("pizz", 0, "D3/.5 A3/.5 D4/1", 0.6)
    s.seq("cel", 1, "E6/2", 0.6)
    s.add("glk", 1, 2, "A6", 0.35)
    return s, 3, {"loop": False, "tail": 4.0, "wow": 1.5, "target_rms": -18}


def piece(name):
    t0 = time.time()
    fn = PIECES[name]
    res = fn()
    s, beats = res[0], res[1]
    kw = res[2] if len(res) > 2 else {}
    loop = kw.pop("loop", True)
    kw.setdefault("ir", hall())
    y = s.render(beats, loop=loop, verbose=os.environ.get("VERBOSE") == "1", **kw)
    if not loop:
        y = trim(y, -60, -60, 0.5)
    dur = export_ogg(os.path.join(OUT, name + ".ogg"), y)
    print(f"{name:22s} {dur:7.2f}s  ({time.time() - t0:.1f}s de cálculo)", flush=True)
    return name, dur


PIECES = {
    "tema_duermevela": tema_duermevela,
    "musgovilla": musgovilla,
    "bosque_anil": bosque_anil,
    "cienaga": cienaga,
    "monte_ojo": monte_ojo,
    "jardines": jardines,
    "cementerio": cementerio,
    "mar_nubes": mar_nubes,
    "castillo_mano": castillo_mano,
    "combate": combate,
    "combate_duendes": combate_duendes,
    "jefe": jefe,
    "jefe_rey": jefe_rey,
    "final_despertar": final_despertar,
    "final_quedarse": final_quedarse,
    "nana_perdida": nana_perdida,
    "sting_vela": sting_vela,
    "sting_descubrimiento": sting_descubrimiento,
    "sting_brasa": sting_brasa,
    "sting_muerte": sting_muerte,
    "sting_mision": sting_mision,
}


if __name__ == "__main__":
    names = sys.argv[1:] or sorted(PIECES, key=lambda k: -PIECES[k]()[1] if not k.startswith("sting") else 0)
    os.makedirs(OUT, exist_ok=True)
    if len(names) == 1:
        piece(names[0])
    else:
        with Pool(4) as pool:
            for _ in pool.imap_unordered(piece, names):
                pass
