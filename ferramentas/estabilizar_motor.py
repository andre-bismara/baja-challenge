"""Removes the pitch and volume ramp of jogo/audio_arquivos/motor.wav (the loop was cut from an
acceleration, so at steady revs the pitch rose and jumped back on every repeat). Run once."""
import wave
from pathlib import Path
import numpy as np
P = Path(__file__).resolve().parents[1] / "jogo/audio_arquivos/motor.wav"
w = wave.open(str(P)); par = w.getparams(); sr = par.framerate; ch = par.nchannels
x = np.frombuffer(w.readframes(par.nframes), np.int16).astype(float).reshape(-1, ch); w.close()
m = x.mean(1); N = int(sr * .15); t, f = [], []
for i in range(0, len(m) - N, N // 3):
    s = m[i:i + N] - m[i:i + N].mean()
    a = np.fft.irfft(np.abs(np.fft.rfft(s, 4 * N)) ** 2)
    lo, hi = int(sr / 270), int(sr / 190); k = lo + int(a[lo:hi].argmax())
    d = (a[k - 1] - a[k + 1]) / (2 * (a[k - 1] - 2 * a[k] + a[k + 1]))
    t.append(i + N / 2); f.append(sr / (k + d))
c = np.polyfit(t, f, 2); n = np.arange(len(m)); freq = np.polyval(c, np.clip(n, t[0], t[-1])); alvo = freq.mean()
phase = np.cumsum(freq / alvo); pos = np.interp(np.arange(0, phase[-1]), phase, n)
y = np.stack([np.interp(pos, n, x[:, k]) for k in range(ch)], 1)
W = int(sr * .1); env = np.sqrt(np.convolve((y ** 2).mean(1), np.ones(W) / W, "same")); env[:W] = env[W]; env[-W:] = env[-W]
y *= (np.sqrt((y ** 2).mean()) / env)[:, None]
F = int(sr * .08); r = np.linspace(0, 1, F)[:, None]
y[:F] = y[:F] * np.sqrt(r) + y[-F:] * np.sqrt(1 - r); y = y[:-F]
w = wave.open(str(P), "wb"); w.setnchannels(ch); w.setsampwidth(2); w.setframerate(sr)
w.writeframes(np.clip(y, -32767, 32767).astype(np.int16).tobytes()); w.close()
print("fit before", [round(float(np.polyval(c, v))) for v in (t[0], t[-1])], "target", round(float(alvo)))
