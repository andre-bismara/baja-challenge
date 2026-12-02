"""Dashboard seen from inside the car (since 1.3.0): a simplified real instrument panel with a
speedometer, a rev counter, a gear box and a steering wheel. Each car has its own colours, dial
size and wheel (same table as the console version in consoles/ps1/src/game.c).

Layout numbers are in the console's 240-pixel-high screen; PX converts them to camera.ui units."""

import math

from ursina import Entity, Mesh, Text, Vec3, color
from ursina.shaders import unlit_shader

PX = 1 / 240.0

# dash, trim, face, needle, rim, gauge offset, gauge radius, wheel radius, rim width, spokes, rev lights, vents
ESTILOS = {
    "gaviao": dict(dash=(30, 32, 40), trim=(176, 180, 190), face=(14, 16, 22), agulha=(255, 140, 30),
                   aro=(96, 94, 104), gdx=66, gr=26, R=58, W=9, raios=3, luzes=False, grades=False),
    "touro": dict(dash=(56, 36, 22), trim=(214, 108, 30), face=(24, 16, 12), agulha=(255, 200, 60),
                  aro=(128, 88, 58), gdx=70, gr=28, R=62, W=12, raios=2, luzes=False, grades=True),
    "vespa": dict(dash=(30, 46, 34), trim=(236, 188, 62), face=(12, 20, 14), agulha=(236, 188, 62),
                  aro=(92, 104, 92), gdx=56, gr=22, R=54, W=8, raios=4, luzes=False, grades=False),
    "lobo": dict(dash=(22, 22, 26), trim=(218, 28, 30), face=(10, 10, 14), agulha=(255, 70, 50),
                 aro=(70, 70, 78), gdx=62, gr=25, R=52, W=10, raios=3, luzes=True, grades=False),
    # 1.5.0 hybrids: Falcão (Gavião x Lobo) keeps the chrome-ish dials with a rev-light bar,
    # Onça (Touro x Vespa) has the big wheel of the Touro with the close dials of the Vespa
    "falcao": dict(dash=(18, 40, 44), trim=(235, 140, 30), face=(10, 16, 18), agulha=(255, 170, 50),
                   aro=(78, 90, 92), gdx=64, gr=25, R=55, W=10, raios=3, luzes=True, grades=False),
    "onca": dict(dash=(36, 30, 22), trim=(225, 160, 20), face=(16, 14, 10), agulha=(255, 210, 60),
                 aro=(110, 92, 60), gdx=62, gr=24, R=58, W=11, raios=2, luzes=False, grades=True),
}
RAIOS = {2: (0, 180), 3: (0, 180, 270), 4: (0, 90, 180, 270)}     # degrees, 0 = right, counter-clockwise


def _rgb(c):
    return color.rgb32(*c)


class Painel:
    def __init__(self, pai, chave, largura):
        """pai: entity that slides in and out; largura: camera.ui width (aspect ratio)."""
        e = ESTILOS[chave]
        self.e = e
        self.pai = pai
        self.largura = largura
        self.cx = 0.0
        # px (console layout, y down, centre x = 0) -> ui coordinates
        self.u = lambda x, y: (x * PX, (120 - y) * PX)
        W = largura / PX                                         # screen width in console pixels
        # roof edge and mirror
        self._rect(-W / 2, 0, W, 10, (14, 14, 16), 0.03)
        self._rect(-22, 0, 44, 16, (8, 8, 10), 0.025)
        self._rect(-20, 0, 40, 14, (70, 90, 110), 0.024)
        # dash top: trim edge, then the dash colour 3 px lower
        forma = [(-W / 2, 210), (-W / 2 + 40, 192), (W / 2 - 40, 192), (W / 2, 210), (W / 2, 260), (-W / 2, 260)]
        self._poli(forma, e["trim"], 0.02)
        self._poli([(x, y + 3 if y < 240 else y) for x, y in forma], e["dash"], 0.019)
        if e["grades"]:                                          # air vents on both sides
            for i in range(3):
                self._rect(-W / 2 + 18, 206 + i * 5, 40, 2, (6, 6, 8), 0.018)
                self._rect(W / 2 - 58, 206 + i * 5, 40, 2, (6, 6, 8), 0.018)
        # instrument hood
        capo = [(-108, 222), (-100, 172), (-76, 164), (76, 164), (100, 172), (108, 222)]
        self._poli(capo, e["trim"], 0.017)
        self._poli([(-106, 222), (-98, 174), (-76, 166), (76, 166), (98, 174), (106, 222)], e["dash"], 0.016)
        self.agulha_vel = self._mostrador(-e["gdx"], 192, e["gr"], 12, 9999, "km/h")
        self.agulha_rpm = self._mostrador(e["gdx"], 192, e["gr"], 9, 7, "x1000")
        self.txt_vel = self._texto("", 0 - e["gdx"], 192 + e["gr"] * 0.62, 0.9)
        self.unidade = self._texto("km/h", -e["gdx"], 192 + 7, 0.55, (200, 200, 210))
        # gear box
        self._rect(-11, 166, 22, 17, e["trim"], 0.012)
        self._rect(-10, 167, 20, 15, e["face"], 0.011)
        self.txt_marcha = self._texto("", 0, 175, 1.5, e["agulha"])
        self.luzes = []
        if e["luzes"]:                                           # rev lights above the hood
            for i in range(8):
                self.luzes.append(self._rect(-36 + i * 9, 154, 7, 5, (30, 30, 34), 0.012))
        self._volante()

    # ---- helpers -------------------------------------------------------------------------
    def _rect(self, x, y, w, h, cor, z):
        ux, uy = self.u(x + w / 2, y + h / 2)
        return Entity(parent=self.pai, model="quad", position=(ux, uy, z), scale=(w * PX, h * PX),
                      color=_rgb(cor), shader=unlit_shader)

    def _poli(self, pts, cor, z):
        v = [Vec3(*self.u(x, y), 0) for x, y in pts]
        tri = []
        for i in range(1, len(v) - 1):
            tri += [0, i, i + 1]
        return Entity(parent=self.pai, model=Mesh(vertices=v, triangles=tri), z=z, color=_rgb(cor),
                      shader=unlit_shader, double_sided=True)

    def _texto(self, t, x, y, escala, cor=(255, 255, 255)):
        ux, uy = self.u(x, y)
        return Text(t, parent=self.pai, origin=(0, 0), position=(ux, uy, -0.03), scale=escala,
                    color=_rgb(cor))

    def _mostrador(self, x, y, r, n, vermelho_de, rotulo):
        """Dial with ticks and a needle; the label is drawn separately by the caller."""
        e = self.e
        ux, uy = self.u(x, y)
        for raio, cor, z in ((r + 3, e["trim"], 0.010), (r + 1, e["dash"], 0.009), (r, e["face"], 0.008)):
            Entity(parent=self.pai, model="circle", position=(ux, uy, z), scale=2 * raio * PX,
                   color=_rgb(cor), shader=unlit_shader)
        for k in range(n + 1):
            ang = -135 + 270 * k / n
            rad = math.radians(ang)
            d = (r - 3.5) * PX
            Entity(parent=self.pai, model="quad", position=(ux + math.sin(rad) * d, uy + math.cos(rad) * d, 0.0),
                   rotation_z=ang, scale=(1.2 * PX, 5 * PX), shader=unlit_shader,
                   color=color.red if k >= vermelho_de else color.rgb32(235, 235, 235))
        agulha = Entity(parent=self.pai, model="quad", position=(ux, uy, -0.01), origin=(0, -0.5),
                        scale=(2 * PX, (r - 8 + 5) * PX), color=_rgb(e["agulha"]), rotation_z=-135,
                        shader=unlit_shader)
        Entity(parent=self.pai, model="circle", position=(ux, uy, -0.02), scale=6 * PX, color=_rgb(e["trim"]),
               shader=unlit_shader)
        return agulha

    def _volante(self):
        e = self.e
        ux, uy = self.u(0, 240)
        self.volante = Entity(parent=self.pai, position=(ux, uy, -0.005))
        R, W = e["R"] * PX, e["W"] * PX
        n = 24
        for i in range(n):                                       # rim: a ring of segments
            a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
            v = [Vec3(math.cos(a0) * R, math.sin(a0) * R, 0), Vec3(math.cos(a1) * R, math.sin(a1) * R, 0),
                 Vec3(math.cos(a1) * (R - W), math.sin(a1) * (R - W), 0), Vec3(math.cos(a0) * (R - W), math.sin(a0) * (R - W), 0)]
            Entity(parent=self.volante, model=Mesh(vertices=v, triangles=[0, 1, 2, 0, 2, 3]),
                   color=_rgb(e["aro"]), shader=unlit_shader, double_sided=True)
        for ang in RAIOS[e["raios"]]:
            r = math.radians(ang)
            larg = (6 if e["raios"] == 2 else 4) * PX
            Entity(parent=self.volante, model="quad", position=(math.cos(r) * (R - W) / 2, math.sin(r) * (R - W) / 2, -0.002),
                   rotation_z=90 - ang,
                   scale=(larg, (R - W + 3 * PX)), color=_rgb(e["aro"]), shader=unlit_shader)
        # top marker, hub
        Entity(parent=self.volante, model="quad", position=(0, R - W / 2, -0.004), scale=(3 * PX, W + 2 * PX),
               color=_rgb(e["agulha"]), shader=unlit_shader)
        for raio, cor, z in ((14, e["trim"], -0.006), (11, e["aro"], -0.007), (5, e["trim"], -0.008)):
            Entity(parent=self.volante, model="circle", scale=2 * raio * PX, position=(0, 0, z),
                   color=_rgb(cor), shader=unlit_shader)

    # ---- per-frame update --------------------------------------------------------------------
    def atualizar(self, vel_mostrada, unidade_mph, rpm, rpm_max, marcha, dir_in):
        maximo = 150.0 if unidade_mph else 240.0
        self.agulha_vel.rotation_z = -135 + 270 * min(1.0, vel_mostrada / maximo)
        self.agulha_rpm.rotation_z = -135 + 270 * min(1.0, rpm / 10000)
        self.txt_vel.text = f"{vel_mostrada:3.0f}"
        self.unidade.text = "mph" if unidade_mph else "km/h"
        self.txt_marcha.text = "R" if marcha == 0 else str(marcha)
        self.volante.rotation_z = dir_in * 100          # ursina: positive = clockwise, right turn = clockwise
        for i, luz in enumerate(self.luzes):
            acesa = rpm / rpm_max * 9 > i
            luz.color = _rgb(((40, 220, 80) if i < 5 else (250, 210, 40) if i < 7 else (240, 40, 30)) if acesa
                             else (30, 30, 34))
