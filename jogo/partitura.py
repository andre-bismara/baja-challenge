"""Original score of the BAJA CHALLENGE music (pure data).

The same score is used on PC/Mac and on the PS1, Mega Drive and SNES versions.
Each position is a sixteenth note; values are MIDI notes (0 = rest).
Drums: 1 = bass drum (zabumba), 2 = snare.
"""


def _compassos(*linhas):
    notas = []
    for linha in linhas:
        valores = [int(v) for v in linha.split()]
        assert len(valores) == 16, linha
        notas += valores
    return notas


def _baixo(raiz):
    r, q, o = raiz, raiz + 7, raiz + 12
    return f"{r} 0 0 {r} 0 0 {q} 0 {r} 0 0 {o} 0 0 {q} 0"


_BATIDA = "1 0 0 1 2 0 1 0 1 0 0 1 2 0 2 0"

# "Poeira no Sertão" - race theme, baião-rock in D mixolydian
CORRIDA = {
    "bpm": 128,
    "baixo": _compassos(*[_baixo(r) for r in (38, 38, 36, 38, 43, 36, 45, 38)]),
    "melodia": _compassos(
        "74 0 74 76 78 0 81 0 79 0 78 0 76 0 74 0",
        "78 0 78 79 81 0 84 0 81 0 79 78 76 0 0 0",
        "76 0 76 79 76 0 72 0 74 0 76 0 79 0 76 0",
        "74 0 0 78 0 0 81 0 78 0 74 0 0 0 0 0",
        "79 0 79 81 83 0 86 0 83 0 81 0 79 0 78 0",
        "79 0 76 0 72 0 76 0 79 0 84 0 79 0 76 0",
        "81 0 81 83 81 0 76 0 79 0 78 0 76 0 73 0",
        "74 0 78 0 81 0 86 0 84 0 81 0 74 0 0 0"),
    "bateria": _compassos(*[_BATIDA] * 8),
}

# "Boxes" - menu theme, calmer
MENU = {
    "bpm": 96,
    "baixo": _compassos(*[_baixo(r) for r in (40, 45, 38, 40)]),
    "melodia": _compassos(
        "71 0 0 0 76 0 0 0 79 0 78 0 76 0 0 0",
        "73 0 0 0 76 0 0 0 81 0 0 0 79 0 76 0",
        "74 0 0 0 78 0 0 0 81 0 79 0 78 0 0 0",
        "76 0 0 0 71 0 0 0 76 0 0 0 0 0 0 0"),
    "bateria": _compassos(*["1 0 0 0 0 0 0 0 1 0 0 0 2 0 0 0"] * 4),
}
