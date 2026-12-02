"""Procedural synthesis of the ambience and effect sounds.

The engine recording and the music are real audio files (jogo/audio_arquivos/,
see ferramentas/preparar_audio.py). Everything else is computed here with numpy:

* Dirt, skid, wind and turbo: coloured noise built in the frequency domain.
* Crash, landing, gear shift, beeps and blow-off: short synthesized sounds.

All loops use circular convolution (FFT), so they repeat without
clicks.
"""

import os
import sys
import wave

import numpy as np

SR = 44100
VERSAO = 7  # change to force the files to be regenerated


# ---------------------------------------------------------------- utilities
def _salvar(caminho, sinal, pico_alvo=0.9):
    sinal = np.asarray(sinal, dtype=np.float64)
    sinal = sinal - np.mean(sinal)
    pico = float(np.max(np.abs(sinal))) or 1.0
    dados = np.clip(sinal / pico * pico_alvo, -1, 1)
    dados = (dados * 32767).astype("<i2")
    with wave.open(caminho, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(dados.tobytes())


def _freqs(n):
    return np.fft.rfftfreq(n, 1.0 / SR)


def _passa_faixa(f, f0, q):
    """Complex response of a 2nd-order resonator (band-pass)."""
    fs = np.maximum(f, 1e-3)
    return 1.0 / (1.0 + 1j * q * (fs / f0 - f0 / fs))


def _passa_baixa(f, fc, ordem=2):
    return 1.0 / (1.0 + (f / fc) ** 2) ** (ordem / 2.0)


def _passa_alta(f, fc, ordem=2):
    fs = np.maximum(f, 1e-3)
    return 1.0 / (1.0 + (fc / fs) ** 2) ** (ordem / 2.0)


def _filtrar(sinal, resposta):
    """Circular filtering (the result loops seamlessly)."""
    return np.fft.irfft(np.fft.rfft(sinal) * resposta, n=len(sinal))


def _ruido(n, rng, resposta_fn):
    branco = rng.normal(size=n)
    return _filtrar(branco, resposta_fn(_freqs(n)))


def _envoltoria_lenta(n, rng, freq_max):
    """Slow random modulation (also loopable)."""
    env = _ruido(n, rng, lambda f: _passa_baixa(f, freq_max, 4))
    env /= np.max(np.abs(env)) or 1
    return env


# ---------------------------------------------------------------- ambience
def _terra(rng, dur=2.0):
    n = int(SR * dur)
    base = _ruido(n, rng, lambda f: _passa_baixa(f, 450, 2) * _passa_alta(f, 40))
    base /= np.max(np.abs(base))
    # pebbles hitting the floor pan
    pedras = np.zeros(n)
    for i in rng.integers(0, n, size=int(60 * dur)):
        pedras[i] = rng.uniform(-1, 1)
    pedras = _filtrar(pedras, _passa_faixa(_freqs(n), 2600, 2))
    pedras /= np.max(np.abs(pedras)) or 1
    return base + 0.35 * pedras


def _derrapagem(rng, dur=2.0):
    n = int(SR * dur)
    s = _ruido(n, rng, lambda f: _passa_faixa(f, 1400, 0.9) + 0.4 * _passa_faixa(f, 3500, 2))
    s /= np.max(np.abs(s))
    mod = 0.65 + 0.35 * _envoltoria_lenta(n, rng, 9)
    return s * mod


def _vento(rng, dur=3.0):
    n = int(SR * dur)
    s = _ruido(n, rng, lambda f: _passa_faixa(f, 320, 0.5))
    s /= np.max(np.abs(s))
    return s * (0.7 + 0.3 * _envoltoria_lenta(n, rng, 1.5))


def _turbo(rng):
    n = SR  # 1 s: integer frequencies loop perfectly
    t = np.arange(n) / SR
    s = np.sin(2 * np.pi * 3100 * t) + 0.3 * np.sin(2 * np.pi * 6200 * t)
    chiado = _ruido(n, rng, lambda f: _passa_faixa(f, 3100, 6))
    s += 0.8 * chiado / np.max(np.abs(chiado))
    return s


def _blowoff(rng):
    n = int(0.55 * SR)
    t = np.arange(n) / SR
    x = rng.normal(size=n) * np.exp(-t / 0.15) * np.minimum(1, t / 0.01)
    # time-varying band-pass (high to low)
    saida = np.zeros(n)
    y1 = y2 = 0.0
    for i in range(n):
        fc = 4200 - 3300 * (i / n)
        w = 2 * np.pi * fc / SR
        r = 0.97
        y = x[i] + 2 * r * np.cos(w) * y1 - r * r * y2
        saida[i] = y
        y2, y1 = y1, y
    return saida


def _batida(rng):
    n = int(0.9 * SR)
    t = np.arange(n) / SR
    baque = np.sin(2 * np.pi * (55 + 40 * np.exp(-t / 0.03)) * t) * np.exp(-t / 0.12)
    ruido = rng.normal(size=n) * np.exp(-t / 0.03)
    ruido = _filtrar(ruido, _passa_baixa(_freqs(n), 1800, 2))
    metal = sum(a * np.sin(2 * np.pi * fr * t) * np.exp(-t / d)
                for fr, a, d in [(523, .5, .25), (1187, .4, .18), (1873, .3, .12), (2541, .25, .09)])
    return 1.4 * baque + 0.8 * ruido / np.max(np.abs(ruido)) + 0.35 * metal


def _pouso(rng):
    n = int(0.5 * SR)
    t = np.arange(n) / SR
    baque = np.sin(2 * np.pi * (42 + 30 * np.exp(-t / 0.02)) * t) * np.exp(-t / 0.09)
    mola = np.sin(2 * np.pi * 180 * t) * np.exp(-t / 0.05) * 0.2
    ruido = _filtrar(rng.normal(size=n) * np.exp(-t / 0.02), _passa_baixa(_freqs(n), 900))
    return baque + mola + 0.5 * ruido / np.max(np.abs(ruido))


def _cambio(rng):
    n = int(0.09 * SR)
    t = np.arange(n) / SR
    clique = rng.normal(size=n) * np.exp(-t / 0.006)
    clique = _filtrar(clique, _passa_faixa(_freqs(n), 1600, 3))
    return clique + 0.5 * np.sin(2 * np.pi * 240 * t) * np.exp(-t / 0.02)


def _trovao(rng):
    """Thunder (1.5.0): a sharp crack, then a long low rumble that rolls away (3.2 s)."""
    n = int(3.2 * SR)
    t = np.arange(n) / SR
    estalo = _filtrar(rng.normal(size=n) * np.exp(-t / 0.05), _passa_faixa(_freqs(n), 900, 0.7))
    grave = _filtrar(rng.normal(size=n), _passa_baixa(_freqs(n), 140, 3) * _passa_alta(_freqs(n), 25))
    onda = 0.6 + 0.4 * np.sin(2 * np.pi * (1.3 * t + rng.uniform(0, 6)))
    rumor = grave / (np.max(np.abs(grave)) or 1) * onda * np.minimum(1, t / 0.12) * np.exp(-t / 1.1)
    return 0.7 * estalo / (np.max(np.abs(estalo)) or 1) + 1.1 * rumor


def _bipe(freq, dur):
    n = int(dur * SR)
    t = np.arange(n) / SR
    env = np.minimum(1, t / 0.005) * np.minimum(1, (dur - t) / 0.03)
    return (np.sin(2 * np.pi * freq * t) + 0.25 * np.sin(4 * np.pi * freq * t)) * env


# ---------------------------------------------------------------- generation
def pasta_dados(base):
    """Writable folder: the game's own or, when installed, the user's."""
    if not os.path.exists(os.path.join(base, "instalado.txt")):
        return base
    if sys.platform == "win32":
        raiz = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    elif sys.platform == "darwin":
        raiz = os.path.expanduser("~/Library/Application Support")
    else:
        raiz = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    return os.path.join(raiz, "BajaChallenge")


def pasta_sons(base):
    return os.path.join(pasta_dados(base), "sons_gerados", f"v{VERSAO}")


def gerar_todos(base, verbose=True):
    """Generates all .wav files if missing. Returns the folder."""
    pasta = pasta_sons(base)
    marcador = os.path.join(pasta, "ok.txt")
    if os.path.exists(marcador):
        return pasta
    os.makedirs(pasta, exist_ok=True)
    if verbose:
        print("Gerando sons do jogo (só na primeira vez, leva alguns segundos)...")
    rng = np.random.default_rng(7)
    _salvar(os.path.join(pasta, "terra.wav"), _terra(rng))
    _salvar(os.path.join(pasta, "derrapagem.wav"), _derrapagem(rng))
    _salvar(os.path.join(pasta, "vento.wav"), _vento(rng))
    _salvar(os.path.join(pasta, "turbo.wav"), _turbo(rng))
    _salvar(os.path.join(pasta, "blowoff.wav"), _blowoff(rng))
    _salvar(os.path.join(pasta, "batida.wav"), _batida(rng))
    _salvar(os.path.join(pasta, "pouso.wav"), _pouso(rng))
    _salvar(os.path.join(pasta, "cambio.wav"), _cambio(rng))
    _salvar(os.path.join(pasta, "trovao.wav"), _trovao(rng))
    _salvar(os.path.join(pasta, "bipe.wav"), _bipe(880, 0.2), 0.6)
    _salvar(os.path.join(pasta, "largada.wav"), _bipe(1320, 0.7), 0.6)
    with open(marcador, "w") as fh:
        fh.write("ok\n")
    if verbose:
        print("Sons gerados em", pasta)
    return pasta
