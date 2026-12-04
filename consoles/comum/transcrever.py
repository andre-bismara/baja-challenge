#!/usr/bin/env python3
"""Automatic transcription of the game's recorded songs into a sixteenth-note score (bass, lead, chord, drums) for the
sequencers of SNES, Mega Drive and Game Gear. It is an approximation made by software, not the original score.
Usage: transcrever.py  -> writes notas.py next to this file."""
import subprocess
from pathlib import Path
import numpy as np
from scipy.ndimage import median_filter
R = Path(__file__).resolve().parents[2]
SR, HOP, N = 22050, 256, 4096
def musica(nome):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(R / f"jogo/audio_arquivos/musica_{nome}.ogg"), "-ac", "1", "-ar", str(SR),
                          "-f", "f32le", "-"], capture_output=True, check=True).stdout
    x = np.pad(np.frombuffer(raw, "<f4"), (N // 2, N))
    dur = (len(x) - N * 3 // 2) / SR
    S = np.array([np.abs(np.fft.rfft(x[i:i + N] * np.hanning(N))) for i in range(0, len(x) - N, HOP)], np.float32)
    s = np.array([np.abs(np.fft.rfft(x[i + N // 2 - 512:i + N // 2 + 512] * np.hanning(1024))) for i in range(0, len(x) - N, HOP)], np.float32)
    H = median_filter(S, (17, 1)); P = median_filter(S, (1, 17))
    S = S * H ** 2 / (H ** 2 + P ** 2 + 1e-9)                          # keep the held tones
    fluxo = np.maximum(np.diff(np.log1p(s), axis=0, prepend=0), 0)
    f = np.fft.rfftfreq(1024, 1 / SR)
    on, grave, agudo = fluxo.sum(1), fluxo[:, f < 150].sum(1), fluxo[:, f > 3000].mean(1)
    o = on - on.mean(); fps = SR / HOP
    bpms = np.arange(85, 175, .1)
    def forca(b):
        p = 60 * fps / b; t = np.arange(len(o))
        return abs(np.sum(o * np.exp(-2j * np.pi * t / p))) + .5 * abs(np.sum(o * np.exp(-4j * np.pi * t / p)))
    bpm = float(max(bpms, key=forca)); passo = 60 * fps / bpm / 4
    fase = max(np.arange(0, passo, .5), key=lambda a: on[np.round(np.arange(a, len(on) - 1, passo)).astype(int)].sum())
    inicio = np.round(np.arange(fase, len(S) - passo, passo)).astype(int)
    midis = np.arange(28, 89); hz = 440 * 2 ** ((midis - 69) / 12)
    bins = [np.round(hz * h * N / SR).astype(int) for h in (1, 2, 3, 4)]
    sal = sum(w * np.maximum.reduce([S[:, np.minimum(b + d, N // 2)] for d in (-1, 0, 1)]) for w, b in zip((1, .6, .4, .25), bins))
    q = np.array([np.median(sal[i + 1:i + max(3, int(passo))], axis=0) for i in inicio])
    def golpes(v):
        p = np.array([v[max(0, i - 3):i + 4].max() for i in inicio]); return p, np.percentile(p, 70)
    g, lg = golpes(grave); a, la = golpes(agudo); t, lt = golpes(on)
    def voz(lo, hi, limiar, evitar=None):
        faixa = q[:, lo - 28:hi - 28 + 1].copy()
        if evitar is not None:
            for k, n in enumerate(evitar):
                if n: faixa[k, max(0, n - lo - 1):max(0, n - lo + 2)] = 0
        n = faixa.argmax(1) + lo; v = faixa.max(1); piso = np.percentile(v, 90) * limiar
        saida, antes = [], 0
        for k in range(len(n)):
            nota = int(n[k]) if v[k] > piso else 0
            novo = nota and (nota != antes or (t[k] > lt and k % 2 == 0))
            saida.append(nota if novo else 0 if nota else (255 if antes else 0))   # 255 = note off
            antes = nota
        return saida, [int(n[k]) if v[k] > piso else 0 for k in range(len(n))]
    baixo, _ = voz(31, 50, .3)
    melodia, soando = voz(60, 84, .3)
    acorde, _ = voz(52, 71, .35, soando)
    bateria = [1 if g[k] > lg * 1.15 else 2 if a[k] > la * 1.2 else 0 for k in range(len(g))]
    voltas = round(dur * bpm / 15)
    cortar = lambda l: (l + [0] * voltas)[:voltas]
    return dict(bpm=round(bpm, 2), baixo=cortar(baixo), melodia=cortar(melodia), acorde=cortar(acorde), bateria=cortar(bateria))
saida = ['"""Made by transcrever.py from jogo/audio_arquivos (software transcription). Notes are MIDI; 0 = hold, 255 = off."""', "MUSICAS = {"]
for nome in ("menu", "dunas", "mata", "canion", "cidade", "apocalipse"):
    m = musica(nome)
    print(nome, m["bpm"], len(m["baixo"]), "steps", sum(0 < n < 255 for n in m["melodia"]), "lead notes")
    saida.append(f"    {nome!r}: {m!r},")
(Path(__file__).parent / "notas.py").write_text("\n".join(saida + ["}"]) + "\n")
