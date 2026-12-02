"""Real-time audio mixing (engine, tyres, wind, turbo, effects)."""

import json
import math
import os
import sys
from pathlib import Path

from panda3d.core import Filename
from ursina import application

from .dados import ORDEM_PISTAS


# real audio files shipped with the game (engine recording and music)
ARQUIVOS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "audio_arquivos")
VOLUME_GERAL = 1.0
mudo = False
sem_musica = False
VOLUME_MUSICA = 0.62     # 1.5.0: songs were mastered to -14 LUFS with a pocket for the engine (ferramentas/equalizar_musica.py)
INTRO_MUSICA = 0.5       # the song starts 50% louder than its settled level and eases down over ~12 s
# options of the pause menu
estereo = True
milhas = False          # speed unit chosen in the pause menu: False = km/h, True = mph
nivel_efeitos = 8        # 0..10
nivel_musica = 8


# ------------------------------------------------------------------ settings that persist (1.5.0)
# Volumes, stereo/mono, mute and km/h-mph are written to a small JSON file on every change, so nothing
# has to be saved by hand and they come back when the game is opened again (PC and Mac).
def _arquivo_config():
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return base / "BajaChallenge" / "config.json"


_CHAVES = ("estereo", "milhas", "nivel_efeitos", "nivel_musica", "mudo", "sem_musica")


def carregar_config():
    try:
        dados = json.loads(_arquivo_config().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    g = globals()
    for k in _CHAVES:
        if k in dados:
            v = dados[k]
            g[k] = max(0, min(10, int(v))) if k.startswith("nivel_") else bool(v)


def salvar_config():
    """Writes the current settings; called after every change (never raises)."""
    try:
        arq = _arquivo_config()
        arq.parent.mkdir(parents=True, exist_ok=True)
        g = globals()
        arq.write_text(json.dumps({k: g[k] for k in _CHAVES}), encoding="utf-8")
    except OSError:
        pass


carregar_config()


def posicionar(som, pan):
    """Places a mono effect between the speakers: -1 left, 1 right (centre in mono)."""
    p = max(-1.0, min(1.0, pan)) if estereo else 0.0
    som.set3dAttributes(p, (1.0 - p * p) ** 0.5, 0.0, 0.0, 0.0, 0.0)


def _carregar(pasta, nome, loop=False):
    caminho = Filename.fromOsSpecific(os.path.abspath(os.path.join(pasta, nome)))
    som = application.base.loader.loadSfx(caminho)
    som.setLoop(loop)
    som.setVolume(0)
    return som


def _vol(som, v):
    som.setVolume(0 if mudo else max(0.0, min(1.0, v * nivel_efeitos / 8)) * VOLUME_GERAL)


class Efeitos:
    """Shared short (one-shot) sounds."""

    def __init__(self, pasta):
        self.sons = {n: _carregar(pasta, n + ".wav") for n in
                     ("batida", "pouso", "cambio", "bipe", "largada", "blowoff", "trovao")}

    def tocar(self, nome, volume=1.0, pitch=1.0, pan=0.0):
        s = self.sons[nome]
        s.stop()
        posicionar(s, pan)
        s.setPlayRate(pitch)
        _vol(s, volume)
        s.play()


class Musica:
    """Looping background music: one track for the menu and one per scenery.
    Every song ships as a stereo file and a mono mix."""

    def __init__(self):
        self.faixas = {(n, st): _carregar(ARQUIVOS, f"musica_{n}{'' if st else '_mono'}.ogg", True)
                       for n in ("menu",) + tuple(ORDEM_PISTAS) for st in (True, False)}
        self.atual = None
        self.tocando = None
        self.t = 99.0          # seconds since the song started (drives the louder intro)

    def tocar(self, nome):
        """Starts track `nome` (None = silence)."""
        if self.tocando:
            self.tocando.stop()
        self.atual = nome
        self.t = 0.0
        self.tocando = self.faixas[(nome, estereo)] if nome else None
        if nome:
            self.atualizar()
            self.tocando.play()

    def atualizar(self):
        """Applies volume and mono/stereo changes to the song being played."""
        if not self.tocando:
            return
        novo = self.faixas[(self.atual, estereo)]
        if novo is not self.tocando:
            posicao = self.tocando.getTime()
            self.tocando.stop()
            self.tocando = novo
            novo.setTime(posicao)
            novo.play()
        intro = 1.0 + INTRO_MUSICA * math.exp(-self.t / 12.0) if self.atual != "menu" else 1.0
        v = 0 if (mudo or sem_musica) else VOLUME_MUSICA * intro * nivel_musica / 8
        self.tocando.setVolume(max(0.0, min(1.0, v)))

    def passo(self, dt):
        """Called every frame: eases the opening boost away so the music settles under the engines."""
        if self.tocando and self.t < 40.0:
            self.t += dt
            self.atualizar()


class SomCarro:
    """One car's engine: the recorded loop, played faster or slower with the RPM.

    Each car has its own base pitch ("tom" in dados.py), so the same recording
    sounds deep on the heavy car and high on the small one.
    """

    def __init__(self, pasta, carro, jogador=True):
        self.jogador = jogador
        self.tom = carro["tom"]
        self.lenta, self.maximo = carro["rpm_marcha_lenta"], carro["rpm_max"]
        self.motor = _carregar(ARQUIVOS, "motor.wav", True)
        self.extras = {}
        if jogador:
            for nome in ("terra", "derrapagem", "vento"):
                self.extras[nome] = _carregar(pasta, nome + ".wav", True)
            if carro.get("turbo"):
                self.extras["turbo"] = _carregar(pasta, "turbo.wav", True)
        self.carga = 0.0
        self.corte = 0.0  # ignition cut during gear shifts

    def iniciar(self):
        for s in [self.motor] + list(self.extras.values()):
            s.play()

    def parar(self):
        for s in [self.motor] + list(self.extras.values()):
            s.stop()

    def atualizar(self, dt, rpm, acelerador, volume=1.0, vel=0.0, derrapagem=0.0,
                  fora=False, turbo=0.0, pan=0.0):
        posicionar(self.motor, 0.0 if self.jogador else pan)
        # engine load follows the throttle with a little inertia
        alvo = acelerador
        self.carga += (alvo - self.carga) * min(1.0, dt * 10)
        self.corte = max(0.0, self.corte - dt)
        carga = self.carga * (0.15 if self.corte > 0 else 1.0)

        # pitch: 0.6x at idle up to 1.55x at the rev limit, times the car's own pitch
        giro = max(0.0, min(1.05, (rpm - self.lenta) / (self.maximo - self.lenta)))
        self.motor.setPlayRate(max(0.3, min(3.0, self.tom * (0.6 + 0.95 * giro))))
        if self.jogador:
            _vol(self.motor, (0.35 + 0.65 * carga) * (0.7 + 0.3 * giro) * 0.62 * volume)
        else:
            _vol(self.motor, 0.55 * volume)

        if not self.jogador:
            return
        kmh = vel * 3.6
        e = self.extras
        e["terra"].setPlayRate(0.6 + min(1.2, kmh / 120))
        _vol(e["terra"], min(1.0, kmh / 60) * (0.55 if fora else 0.3))
        e["derrapagem"].setPlayRate(0.8 + min(0.5, derrapagem / 20))
        _vol(e["derrapagem"], min(1.0, max(0.0, derrapagem - 2.0) / 8.0) * 0.6)
        e["vento"].setPlayRate(0.7 + kmh / 300)
        _vol(e["vento"], (kmh / 170) ** 2 * 0.28)
        if "turbo" in e:
            e["turbo"].setPlayRate(0.55 + 0.6 * turbo)
            _vol(e["turbo"], turbo ** 2 * 0.22)

    def silenciar(self):
        for s in [self.motor] + list(self.extras.values()):
            s.setVolume(0)

    def trocar_marcha(self):
        self.corte = 0.09
