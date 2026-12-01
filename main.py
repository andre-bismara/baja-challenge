"""BAJA CHALLENGE - 3D off-road racing game written in Python with Ursina.

Run:  python main.py
"""

import os
import sys

from ursina import Ursina, Entity, window, application

PASTA = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, PASTA)


def main():
    app = Ursina(title="BAJA CHALLENGE - Rali de terra", borderless=False, development_mode=False,
                 size=(1280, 720))
    window.fps_counter.enabled = False
    window.exit_button.visible = False
    from jogo.shader import iluminado
    Entity.default_shader = iluminado

    from jogo.jogo import Jogo
    Jogo(PASTA)
    app.run()


def _registrar_erros():
    """Without a console (pythonw / macOS app), writes messages to log.txt."""
    if not os.path.exists(os.path.join(PASTA, "instalado.txt")):
        return
    from jogo.sons import pasta_dados
    pasta = pasta_dados(PASTA)
    os.makedirs(pasta, exist_ok=True)
    sys.stdout = sys.stderr = open(os.path.join(pasta, "log.txt"), "w",
                                   encoding="utf-8", buffering=1)


if __name__ == "__main__":
    _registrar_erros()
    main()
