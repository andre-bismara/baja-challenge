#!/usr/bin/env python3
"""Turns the supplied MP3 files into the audio files shipped with the game.

Usage: preparar_audio.py PASTA_MP3   (folder holding the five original .mp3 files)

Output (jogo/audio_arquivos/, committed to the repository):
  motor.wav          seamless engine loop cut from the V8 acceleration recording
  musica_<x>.ogg     one race track per scenery (dunas, mata, canion) plus the menu
Needs: ffmpeg, numpy.
"""
import pathlib, subprocess, sys, wave
import numpy as np

SR = 44100
SAIDA = pathlib.Path(__file__).resolve().parent.parent / "jogo" / "audio_arquivos"
# which supplied file plays where (matched by the end of the file name)
FAIXAS = {"menu": "Turbo_Rally_Loop.mp3", "dunas": "Turbo_Rally.mp3",
          "mata": "Rally_Cue_1___Gravel_Run.mp3", "canion": "Turbo_Circuit.mp3"}
INICIO, DURACAO, EMENDA = 9.6, 1.9, 0.3   # steadiest part of the recording (seconds)


def achar(pasta, fim):
    return next(p for p in pasta.glob("*.mp3") if p.name.endswith(fim))


def ler(caminho):
    bruto = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(caminho),
                                     "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"])
    return np.frombuffer(bruto, "<f4").astype(float)


def nivelar_tom(s):
    """The car keeps accelerating in the recording: estimate how the pitch drifts
    (shift between log-frequency spectra) and resample so that it stays constant."""
    jan, salto = 16384, 4096
    logf = np.geomspace(150, 2500, 1200)
    f = np.fft.rfftfreq(jan, 1 / SR)
    espectros = []
    for i in range(0, len(s) - jan, salto):
        e = np.interp(logf, f, np.log1p(np.abs(np.fft.rfft(s[i:i + jan] * np.hanning(jan)))))
        espectros.append(e - e.mean())
    meio = espectros[len(espectros) // 2]
    desl = []
    for e in espectros:
        c = [np.dot(np.roll(e, k)[60:-60], meio[60:-60]) for k in range(-40, 41)]
        desl.append(-(int(np.argmax(c)) - 40))
    t = np.arange(len(desl)) * salto + jan / 2
    a, b = np.polyfit(t, desl, 1)                       # straight-line drift
    passo_log = np.log(logf[1] / logf[0])
    razao = np.exp((a * np.arange(len(s)) + b) * passo_log)
    pos = np.cumsum(1 / razao)
    return np.interp(np.arange(0, pos[-1]), pos, s)


def laco(s):
    """Cross-fades the tail into the head so the loop has no click."""
    n = int(EMENDA * SR)
    t = np.linspace(0, np.pi / 2, n)
    corpo = s[n:].copy()
    corpo[-n:] = corpo[-n:] * np.cos(t) + s[:n] * np.sin(t)
    return corpo


def main():
    pasta = pathlib.Path(sys.argv[1])
    SAIDA.mkdir(parents=True, exist_ok=True)
    s = ler(achar(pasta, "6067.mp3"))[int(INICIO * SR):int((INICIO + DURACAO) * SR)]
    s = laco(nivelar_tom(s - s.mean()))
    s = np.tanh(1.6 * s / np.max(np.abs(s)))            # a little compression
    s = s / np.max(np.abs(s)) * 0.9
    with wave.open(str(SAIDA / "motor.wav"), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((s * 32767).astype("<i2").tobytes())
    for nome, fim in FAIXAS.items():
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(achar(pasta, fim)), "-map_metadata", "-1",
                        "-vn", "-ac", "2", "-ar", str(SR), "-c:a", "libvorbis", "-q:a", "3",
                        str(SAIDA / f"musica_{nome}.ogg")], check=True)
    print("ok", len(s) / SR, "s engine loop")


if __name__ == "__main__":
    main()
