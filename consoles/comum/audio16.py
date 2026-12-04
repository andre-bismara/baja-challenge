"""Audio helpers shared by the Mega Drive and SNES asset generators."""
import pathlib, subprocess, tempfile, wave
import numpy as np

AQUI = pathlib.Path(__file__).resolve().parent
ARQUIVOS = AQUI.parent.parent / "jogo" / "audio_arquivos"
MUSICAS = ("menu", "dunas", "mata", "canion")   # menu first, then the track order


def decodificar(caminho, taxa, volume=1.0):
    bruto = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(caminho), "-ac", "1",
                                     "-af", f"volume={volume},aresample={taxa}:filter_size=64:cutoff=0.92",
                                     "-f", "s16le", "-"])
    return np.frombuffer(bruto, "<i2").astype(float)


def motor(taxa, amostras):
    """The engine recording at `taxa` Hz as a seamless loop of exactly `amostras`."""
    s = decodificar(ARQUIVOS / "motor.wav", taxa)
    n = int(0.12 * taxa)
    s = np.resize(s, amostras + n)
    t = np.linspace(0, np.pi / 2, n)
    laco = s[n:].copy()
    laco[-n:] = laco[-n:] * np.cos(t) + s[:n] * np.sin(t)
    return laco / np.max(np.abs(laco))


def brr(sinal, loop=False):
    """Encodes samples (int16 range) to SNES BRR with the C tool next to this file."""
    exe = pathlib.Path(tempfile.gettempdir()) / "baja_brr"
    subprocess.run(["gcc", "-O2", "-w", str(AQUI / "brr.c"), "-o", str(exe)], check=True)
    dados = np.clip(sinal, -32768, 32767).astype("<i2").tobytes()
    return subprocess.run([str(exe)] + (["loop"] if loop else []), input=dados,
                          capture_output=True, check=True).stdout


def tabela_motor(carros, base):
    """Engine playback speed (as `base` = recorded speed) for each car and each
    speed step (speed >> 3, 64 steps), following the car's real gear ratios."""
    tab = []
    for c in carros:
        topo = c["vel_max"] * 2
        marchas = [g * topo for g in c["marchas"]]
        for k in range(64):
            v, lo, g = k * 8, 0, 0
            while g < len(marchas) - 1 and v > marchas[g]:
                lo = marchas[g]; g += 1
            giro = (0.43 if g else 0.0) + (v - lo) / (marchas[g] - lo) * (0.57 if g else 1.0)
            if g and g == len(marchas) - 1:      # top gear: one steady pitch
                giro = 0.43 + 0.57 * 0.62
            giro = max(0.0, min(1.05, giro))
            tab.append(round(base * c["tom"] * (0.6 + 0.95 * giro)))
    return tab
