"""BAJA CHALLENGE game states: start screen, menu, countdown, race and results. HUD, minimap and cameras."""

import math
import os
import random

from ursina import (Entity, Text, Button, Sky, Vec3, Vec2, Mesh, camera, color, held_keys,
                    destroy, window, application, scene, time, lerp)
from ursina.shaders import unlit_shader

from . import VERSAO, audio
from .audio import Efeitos, SomCarro, Musica
from .carro import Carro, PilotoIA, construir_modelo
from .dados import CARROS, ORDEM_CARROS, PISTAS, ORDEM_PISTAS, VOLTAS
from .pista import Pista
from .shader import definir_neblina
from .sons import gerar_todos

PILOTOS_IA = ["Rita Poeira", "Zé Lameiro", "Duda Turbo", "Caio Cascalho", "Bia Barranco"]


def _fmt(t):
    if t is None:
        return "--:--.--"
    m = int(t // 60)
    return f"{m}:{t - 60 * m:05.2f}"


def _txt(texto, **kw):
    kw.setdefault("parent", camera.ui)
    return Text(texto, **kw)


class Jogo(Entity):
    def __init__(self, pasta_base):
        super().__init__()
        self.pasta_sons = gerar_todos(pasta_base)
        self.efeitos = Efeitos(self.pasta_sons)
        self.musica = Musica()
        self.ceu = Sky()
        self.estado = None
        self.ui = []
        self.pista = None
        self.carros = []
        self.pilotos = []
        self.jogador = None
        self.sel_carro = 0
        self.sel_pista = 0
        self.camera_modo = 0
        self.camera_ant = 0            # view we are gliding away from
        self.camera_t = 1.0            # glide progress, 0..1
        self.vitrine = None
        self.ui_pausa = []
        self.painel = None
        self.t_abertura = 0.0
        self.abrir_abertura()

    # ================================================================= cleanup
    def _limpar_ui(self):
        self._fechar_pausa()
        for e in self.ui:
            destroy(e)
        self.ui = []

    def _limpar_corrida(self):
        for c in self.carros:
            c.destruir()
        self.carros, self.pilotos, self.jogador = [], [], None
        if self.pista:
            self.pista.destruir()
            self.pista = None
        if self.vitrine:
            destroy(self.vitrine)
            self.vitrine = None

    # ================================================================= start screen
    def abrir_abertura(self):
        """Start screen: game name, a spinning car, copyright, "press Start"."""
        self._limpar_ui()
        self._limpar_corrida()
        definir_neblina(color.rgba32(0, 0, 0, 0))
        self.estado = "abertura"
        self.t_abertura = 0.0
        self.carro_abertura = -1
        self.musica.tocar("menu")
        camera.parent = scene
        camera.fov = 50
        self.ceu.texture = "sky_sunset"
        self.vitrine = Entity()
        Entity(parent=self.vitrine, model="plane", scale=200, color=color.rgb32(200, 165, 110))
        Entity(parent=self.vitrine, model="cube", y=0.05, scale=(7, 0.1, 7), color=color.rgb32(60, 60, 65))
        self.modelo_vitrine = None
        self._trocar_carro_abertura(0)
        u = self.ui
        u.append(_txt("BAJA CHALLENGE", origin=(0, 0), position=(0, 0.4), scale=4.2, color=color.orange))
        u.append(_txt("Rali de terra 3D", origin=(0, 0), position=(0, 0.31), scale=1.3, color=color.white))
        self.txt_start = _txt("APERTE START  (Enter)", origin=(0, 0), position=(0, -0.3), scale=2.2,
                              color=color.yellow)
        u.append(self.txt_start)
        u.append(_txt(f"Copyright 2026  ·  versão {VERSAO}", origin=(0, 0), position=(0, -0.45), scale=1.0,
                      color=color.light_gray))

    def _trocar_carro_abertura(self, i):
        self.carro_abertura = i % len(ORDEM_CARROS)
        if self.modelo_vitrine:
            destroy(self.modelo_vitrine)
        self.modelo_vitrine = Entity(parent=self.vitrine)
        construir_modelo(ORDEM_CARROS[self.carro_abertura], self.modelo_vitrine)
        self.modelo_vitrine.position = (0, 0.1, 0)

    # ================================================================= menu
    def abrir_menu(self):
        self._limpar_ui()
        self._limpar_corrida()
        definir_neblina(color.rgba32(0, 0, 0, 0))
        self.estado = "menu"
        self.musica.tocar("menu")
        camera.parent = scene
        camera.fov = 50
        self.ceu.texture = "sky_sunset"

        self.vitrine = Entity()
        Entity(parent=self.vitrine, model="plane", scale=200, color=color.rgb32(200, 165, 110))
        Entity(parent=self.vitrine, model="cube", x=1.9, y=0.05,
               scale=(7, 0.1, 7), color=color.rgb32(60, 60, 65))
        self.modelo_vitrine = None

        u = self.ui
        u.append(Entity(parent=camera.ui, model="quad", origin=(-0.5, 0.5), position=(-0.87, 0.48, 0.01),
                        scale=(0.48, 0.88), color=color.rgba32(0, 0, 0, 110), shader=unlit_shader))
        u.append(_txt("BAJA CHALLENGE", position=(-0.84, 0.46), scale=1.95, color=color.orange))
        u.append(_txt(f"Rali de terra 3D  ·  versão {VERSAO}", position=(-0.83, 0.37), scale=1.2, color=color.white))
        u.append(_txt("CARRO  (setas esquerda/direita)", position=(-0.84, 0.29), scale=1.1, color=color.light_gray))
        self.botoes_carro = []
        for i, chave in enumerate(ORDEM_CARROS):
            c = CARROS[chave]
            b = Button(parent=camera.ui, text=f"{c['nome']}  ·  {c['tipo']}", scale=(0.42, 0.055),
                       position=(-0.63, 0.23 - i * 0.065), text_size=0.75,
                       color=color.rgba32(20, 20, 20, 200), highlight_color=color.rgba32(80, 80, 80, 220),
                       shader=unlit_shader)
            b.on_click = lambda i=i: self._escolher_carro(i)
            self.botoes_carro.append(b)
            u.append(b)
        u.append(_txt("PISTA  (setas cima/baixo)", position=(-0.84, -0.04), scale=1.1, color=color.light_gray))
        self.botoes_pista = []
        for i, chave in enumerate(ORDEM_PISTAS):
            p = PISTAS[chave]
            b = Button(parent=camera.ui, text=p["nome"], scale=(0.42, 0.055),
                       position=(-0.63, -0.1 - i * 0.065), text_size=0.75,
                       color=color.rgba32(20, 20, 20, 200), highlight_color=color.rgba32(80, 80, 80, 220),
                       shader=unlit_shader)
            b.on_click = lambda i=i: self._escolher_pista(i)
            self.botoes_pista.append(b)
            u.append(b)
        x_ficha = window.aspect_ratio / 2 - 0.62
        u.append(Entity(parent=camera.ui, model="quad", origin=(-0.5, 0.5), position=(x_ficha - 0.02, 0.46, 0.01),
                        scale=(0.6, 0.36), color=color.rgba32(0, 0, 0, 150), shader=unlit_shader))
        self.txt_ficha = _txt("", position=(x_ficha, 0.44), scale=0.95, color=color.white)
        u.append(self.txt_ficha)
        b = Button(parent=camera.ui, text="CORRER  (Enter)", scale=(0.42, 0.07),
                   position=(-0.63, -0.33), color=color.orange.tint(-0.15),
                   highlight_color=color.orange, text_color=color.black, shader=unlit_shader)
        b.on_click = self.iniciar_corrida
        u.append(b)
        u.append(Entity(parent=camera.ui, model="quad", position=(0, -0.43, 0.01), scale=(window.aspect_ratio, 0.08),
                        color=color.rgba32(0, 0, 0, 150), shader=unlit_shader))
        u.append(_txt("W ou seta cima: acelera    S ou seta baixo: freia e ré    A D ou setas: direção\n"
                      "Espaço: freio de mão    "
                      "C câmera (4 vistas)   R volta à pista   M sem som   Esc ou P: pausa e áudio",
                      position=(-0.84, -0.42), scale=0.8, color=color.light_gray))
        self._escolher_carro(self.sel_carro)
        self._escolher_pista(self.sel_pista)

    def _escolher_carro(self, i):
        self.sel_carro = i % len(ORDEM_CARROS)
        for k, b in enumerate(self.botoes_carro):
            b.color = color.orange.tint(-0.25) if k == self.sel_carro else color.rgba32(20, 20, 20, 200)
        if self.modelo_vitrine:
            destroy(self.modelo_vitrine)
        chave = ORDEM_CARROS[self.sel_carro]
        self.modelo_vitrine = Entity(parent=self.vitrine)
        construir_modelo(chave, self.modelo_vitrine)
        self.modelo_vitrine.position = (1.9, 0.1, 0)
        self._atualizar_ficha()

    def _escolher_pista(self, i):
        self.sel_pista = i % len(ORDEM_PISTAS)
        for k, b in enumerate(self.botoes_pista):
            b.color = color.orange.tint(-0.25) if k == self.sel_pista else color.rgba32(20, 20, 20, 200)
        self._atualizar_ficha()

    def _atualizar_ficha(self):
        c = CARROS[ORDEM_CARROS[self.sel_carro]]
        p = PISTAS[ORDEM_PISTAS[self.sel_pista]]

        def barra(v, a, b):
            n = int(round(10 * (v - a) / (b - a)))
            n = max(1, min(10, n))
            return "[" + "=" * n + " " * (10 - n) + "]"
        self.txt_ficha.text = (
            f"{c['nome']} — {c['tipo']}\n"
            f"Motor: {c['motor']}\n"
            f"Velocidade  {barra(c['vel_max'], 110, 180)}  {c['vel_max']} km/h\n"
            f"Aceleração  {barra(c['acel'], 6.5, 11.5)}\n"
            f"Aderência   {barra(c['aderencia'], 3.5, 6.5)}\n"
            f"Direção     {barra(c['direcao'], 0.7, 1.3)}\n\n"
            f"Pista: {p['nome']}\n{p['descricao']}  {VOLTAS} voltas"
        )

    # ================================================================= race
    def iniciar_corrida(self):
        self._limpar_ui()
        self._limpar_corrida()
        dados_p = PISTAS[ORDEM_PISTAS[self.sel_pista]]
        self.ceu.texture = dados_p["ceu"]
        definir_neblina(dados_p["neblina"], 120, 700)
        self.pista = Pista(dados_p, semente=self.sel_pista + 11)
        self.pista.chave = ORDEM_PISTAS[self.sel_pista]  # picks the music track
        chave_j = ORDEM_CARROS[self.sel_carro]
        outros = [k for k in ORDEM_CARROS if k != chave_j]
        nomes = random.sample(PILOTOS_IA, 3)
        grid = [(-10, -3.5), (-10, 3.5), (-18, -3.5), (-18, 3.5)]  # (samples behind, lateral offset)
        ordem = outros[:3] + [chave_j]
        habilidades = [0.95, 0.91, 0.87]
        n = self.pista.n
        for pos, chave in enumerate(ordem):
            jogador = chave == chave_j
            c = Carro(chave, CARROS[chave], self.pista, jogador=jogador,
                      nome_piloto="Você" if jogador else nomes[pos])
            atras, lat = grid[pos]
            c.posicionar((n + atras) % n, lat)  # grid just before the start line
            c.preparar_corrida()
            c.som = SomCarro(self.pasta_sons, CARROS[chave], jogador=jogador)
            c.som.iniciar()
            c.ao_trocar_marcha = self._ao_trocar_marcha
            c.ao_bater = self._ao_bater
            c.ao_pousar = self._ao_pousar
            c.ao_soltar_turbo = self._ao_soltar_turbo
            self.carros.append(c)
            if jogador:
                self.jogador = c
            else:
                self.pilotos.append(PilotoIA(c, habilidades[pos], lat))
        self.piloto_auto = None
        self.tempo = 0.0
        self.contagem = 3.999
        self.ultimo_bipe = 4
        self.estado = "contagem"
        self.musica.tocar(None)
        camera.parent = scene
        camera.fov = 70
        self.camera_ant = self.camera_modo
        self.camera_t = 1.0
        self._posicionar_camera(instantaneo=True)
        self._criar_hud()

    def _criar_hud(self):
        u = self.ui
        self.h_volta = _txt("", position=(-0.86, 0.47), scale=1.4)
        self.h_pos = _txt("", position=(-0.86, 0.41), scale=1.4)
        self.h_tempo = _txt("", position=(-0.86, 0.35), scale=1.1)
        self.h_melhor = _txt("", position=(-0.86, 0.31), scale=1.0, color=color.light_gray)
        u.append(Entity(parent=camera.ui, model="quad", origin=(-0.5, 0.5), position=(-0.88, 0.49, 0.01),
                        scale=(0.5, 0.21), color=color.rgba32(0, 0, 0, 120), shader=unlit_shader))
        fundo_vel = Entity(parent=camera.ui, model="quad", origin=(-0.5, -0.5), position=(-0.88, -0.46, 0.01),
                           scale=(0.62, 0.17), color=color.rgba32(0, 0, 0, 120), shader=unlit_shader)
        u.append(fundo_vel)
        self.h_vel = _txt("", position=(-0.86, -0.31), scale=3)
        self.h_marcha = _txt("", position=(-0.42, -0.31), scale=3, color=color.orange)
        self.h_centro = _txt("", origin=(0, 0), position=(0, 0.12), scale=6, color=color.orange)
        self.h_aviso = _txt("", origin=(0, 0), position=(0, -0.05), scale=1.4)
        fundo = Entity(parent=camera.ui, model="quad", origin=(-0.5, 0), position=(-0.86, -0.43),
                       scale=(0.42, 0.025), color=color.rgba32(0, 0, 0, 150), shader=unlit_shader)
        self.h_rpm = Entity(parent=camera.ui, model="quad", origin=(-0.5, 0), position=(-0.86, -0.43, -0.01),
                            scale=(0.0, 0.025), color=color.lime, shader=unlit_shader)
        self.h_rpm_txt = _txt("", position=(-0.43, -0.415), scale=0.8, color=color.light_gray)
        u += [self.h_volta, self.h_pos, self.h_tempo, self.h_melhor, self.h_vel, self.h_marcha,
              self.h_centro, self.h_aviso, fundo, self.h_rpm, self.h_rpm_txt]
        marcha_txt = _txt("marcha", position=(-0.42, -0.385), scale=0.7, color=color.light_gray)
        u.append(marcha_txt)
        # pieces of the bottom-left readout, hidden while the dashboard is up
        self.hud_inferior = [fundo_vel, self.h_vel, self.h_marcha, marcha_txt, fundo, self.h_rpm, self.h_rpm_txt]
        self._criar_minimapa()
        self._criar_cockpit()

    def _criar_cockpit(self):
        """Dashboard seen from inside the car: steering wheel, speedometer and rev counter.
        Everything hangs from one entity so it can slide in and out as the camera glides."""
        self.painel = Entity(parent=camera.ui, y=-0.6)
        self.ui.append(self.painel)
        P = self.painel
        Entity(parent=P, model="quad", position=(0, -0.43, 0.02), scale=(window.aspect_ratio + 0.1, 0.34),
               color=color.rgb32(22, 21, 25), shader=unlit_shader)
        Entity(parent=P, model="quad", position=(0, -0.265, 0.015), scale=(window.aspect_ratio + 0.1, 0.012),
               color=color.rgb32(80, 76, 84), shader=unlit_shader)

        def mostrador(x, maximo, passo, vermelho_de, rotulo):
            cx, cy = x, -0.37
            Entity(parent=P, model="circle", position=(cx, cy, 0.01), scale=0.27,
                   color=color.rgb32(110, 108, 116), shader=unlit_shader)
            Entity(parent=P, model="circle", position=(cx, cy, 0.005), scale=0.25,
                   color=color.rgb32(14, 14, 18), shader=unlit_shader)
            n = int(maximo // passo)
            for k in range(n + 1):
                ang = -135 + 270 * k / n
                rad = math.radians(ang)
                Entity(parent=P, model="quad", position=(cx + math.sin(rad) * 0.105, cy + math.cos(rad) * 0.105, 0),
                       rotation_z=ang, scale=(0.004, 0.018), shader=unlit_shader,
                       color=color.red if k * passo >= vermelho_de else color.rgb32(235, 235, 235))
            agulha = Entity(parent=P, model="quad", position=(cx, cy, -0.01), origin=(0, -0.5),
                            scale=(0.007, 0.095), color=color.orange, rotation_z=-135, shader=unlit_shader)
            Entity(parent=P, model="circle", position=(cx, cy, -0.02), scale=0.025,
                   color=color.rgb32(110, 108, 116), shader=unlit_shader)
            _txt(rotulo, parent=P, origin=(0, 0), position=(cx, cy - 0.06, -0.03), scale=0.7,
                 color=color.light_gray)
            return agulha

        self.agulha_vel = mostrador(-0.36, 200, 20, 9999, "km/h")
        self.agulha_rpm = mostrador(0.36, 10, 1, 0, "x1000 rpm")
        self.txt_vel_painel = _txt("", parent=P, origin=(0, 0), position=(-0.36, -0.43, -0.03), scale=1.2)
        self.txt_marcha_painel = _txt("", parent=P, origin=(0, 0), position=(0.36, -0.43, -0.03), scale=1.6,
                                      color=color.orange)
        # steering wheel: a rim made of line segments plus three spokes, rotated by the steering input
        self.volante = Entity(parent=P, position=(0, -0.45, -0.01))
        aro = [Vec3(math.cos(a / 24 * 2 * math.pi) * 0.17, math.sin(a / 24 * 2 * math.pi) * 0.17, 0)
               for a in range(25)]
        Entity(parent=self.volante, model=Mesh(vertices=aro, mode="line", thickness=9),
               color=color.rgb32(40, 38, 42), shader=unlit_shader)
        for ang in (0, 180, 270):
            r = math.radians(ang)
            Entity(parent=self.volante, model=Mesh(vertices=[Vec3(0, 0, 0), Vec3(math.cos(r) * 0.17, math.sin(r) * 0.17, 0)],
                                                   mode="line", thickness=7),
                   color=color.rgb32(40, 38, 42), shader=unlit_shader)
        Entity(parent=self.volante, model="circle", scale=0.06, color=color.rgb32(70, 66, 74), z=-0.01,
               shader=unlit_shader)
        Entity(parent=self.volante, model="quad", position=(0, 0.17, -0.02), scale=(0.015, 0.04),
               color=color.orange, shader=unlit_shader)   # top marker, shows the turn

    def _criar_minimapa(self):
        p = self.pista
        xs, zs = p.p[:, 0], p.p[:, 1]
        cx, cz = (xs.max() + xs.min()) / 2, (zs.max() + zs.min()) / 2
        esc = 0.26 / max(xs.max() - xs.min(), zs.max() - zs.min())
        centro = Vec2(window.aspect_ratio / 2 - 0.2, -0.3)
        self._mm = (cx, cz, esc, centro)
        pts = [Vec3(centro.x + (x - cx) * esc, centro.y + (z - cz) * esc, 0) for x, z in p.p[::2]]
        pts.append(pts[0])
        fundo = Entity(parent=camera.ui, model="quad", position=(centro.x, centro.y, 0.01), scale=0.31,
                       color=color.rgba32(0, 0, 0, 110), shader=unlit_shader)
        linha = Entity(parent=camera.ui, model=Mesh(vertices=pts, mode="line", thickness=3),
                       color=color.white, shader=unlit_shader)
        self.pontos_mm = []
        for c in self.carros:
            e = Entity(parent=camera.ui, model="circle", scale=0.016 if not c.jogador else 0.022,
                       color=c.d["cor"] if not c.jogador else color.white, z=-0.02, shader=unlit_shader)
            self.pontos_mm.append(e)
        self.ui += [fundo, linha] + self.pontos_mm

    # ================================================================= events
    def _ao_trocar_marcha(self, c):
        if c.jogador and c.som:
            c.som.trocar_marcha()
            self.efeitos.tocar("cambio", 0.5)

    def _pan(self, c):
        """Side of the screen where car `c` is: -1 left .. 1 right."""
        rel = c.raiz.position - camera.world_position
        d = max(1.0, rel.length())
        return float(rel.dot(camera.right)) / d

    def _ao_bater(self, c, forca):
        if c.jogador or self._dist_camera(c) < 40:
            self.efeitos.tocar("batida", min(1.0, forca / 14) * (1 if c.jogador else 0.5),
                               random.uniform(0.9, 1.1), self._pan(c))

    def _ao_pousar(self, c, forca):
        if c.jogador:
            self.efeitos.tocar("pouso", min(1.0, forca / 12), random.uniform(0.9, 1.1))

    def _ao_soltar_turbo(self, c, pressao):
        if c.jogador:
            self.efeitos.tocar("blowoff", pressao * 0.6)

    def _dist_camera(self, c):
        return (camera.world_position - c.raiz.position).length()

    # ================================================================= loop
    def update(self):
        dt = time.dt
        if self.ui_pausa:
            return
        if self.estado == "abertura":
            self.t_abertura += dt
            if self.modelo_vitrine:
                self.modelo_vitrine.rotation_y += 55 * dt
            if int(self.t_abertura // 5) != self.carro_abertura:       # next car every five seconds
                self._trocar_carro_abertura(int(self.t_abertura // 5))
            self.txt_start.visible = int(self.t_abertura * 2) % 2 == 0
            camera.position = Vec3(0, 2.6, -8.2)
            camera.lookAt(Vec3(0, 1.0, 0))
            return
        if self.estado == "menu":
            if self.modelo_vitrine:
                self.modelo_vitrine.rotation_y += 30 * dt
            camera.position = Vec3(0, 3.4, -12.5)
            camera.lookAt(Vec3(0, 2.2, 0))
            return
        if not self.jogador:
            return

        pode = self.estado != "contagem"
        if self.estado == "contagem":
            self.contagem -= dt
            n = math.ceil(self.contagem)
            if n < self.ultimo_bipe and n >= 1:
                self.ultimo_bipe = n
                self.efeitos.tocar("bipe", 0.7)
            self.h_centro.text = str(max(1, n))
            if self.contagem <= 0:
                self.estado = "corrida"
                self.efeitos.tocar("largada", 0.8)
                self.musica.tocar(self.pista.chave)
                self.h_centro.text = "JÁ!"
                self.tempo_ja = 1.0
        elif self.estado in ("corrida", "fim"):
            self.tempo += dt
            if getattr(self, "tempo_ja", 0) > 0:
                self.tempo_ja -= dt
                if self.tempo_ja <= 0 and self.estado == "corrida":
                    self.h_centro.text = ""

        self._controles_jogador(dt)
        for piloto in self.pilotos:
            if pode:
                piloto.controlar(dt, self.tempo)
            else:
                piloto.c.acel, piloto.c.freio, piloto.c.dir_in = 0.3 * (random.random() < 0.3), 0, 0
        if self.piloto_auto and pode:
            self.piloto_auto.controlar(dt, self.tempo)

        for c in self.carros:
            c.atualizar(dt, self.tempo, pode)
        self._colisoes()
        self._verificar_chegada()
        self._posicionar_camera()
        self._atualizar_sons(dt)
        self._atualizar_hud()

    def _controles_jogador(self, dt):
        c = self.jogador
        if self.piloto_auto:
            return
        acel = held_keys["w"] or held_keys["up arrow"]
        freio = held_keys["s"] or held_keys["down arrow"]
        alvo = (held_keys["d"] or held_keys["right arrow"]) - (held_keys["a"] or held_keys["left arrow"])
        c.acel = float(min(1, acel))
        c.freio = float(min(1, freio))
        taxa = 5.0 if alvo != 0 else 7.0
        c.dir_in += (alvo - c.dir_in) * min(1.0, dt * taxa)
        c.freio_mao = bool(held_keys["space"])

    def _colisoes(self):
        cs = self.carros
        for i in range(len(cs)):
            for j in range(i + 1, len(cs)):
                a, b = cs[i], cs[j]
                dx, dz = b.x - a.x, b.z - a.z
                d2 = dx * dx + dz * dz
                if 0.0001 < d2 < 2.6 ** 2 and abs(a.y - b.y) < 2:
                    d = math.sqrt(d2)
                    nx, nz = dx / d, dz / d
                    sobre = (2.6 - d) / 2
                    a.x -= nx * sobre
                    a.z -= nz * sobre
                    b.x += nx * sobre
                    b.z += nz * sobre
                    rel = (a.vx - b.vx) * nx + (a.vz - b.vz) * nz
                    if rel > 0:
                        imp = rel * 0.8
                        a.vx -= nx * imp
                        a.vz -= nz * imp
                        b.vx += nx * imp
                        b.vz += nz * imp
                        if rel > 3 and (a.jogador or b.jogador):
                            self.efeitos.tocar("batida", min(1.0, rel / 12) * 0.8, random.uniform(1.0, 1.25))

    def _verificar_chegada(self):
        for c in self.carros:
            if not c.terminou and c.volta > VOLTAS:
                c.terminou = True
                c.tempo_final = self.tempo
                if c.jogador:
                    self._fim_de_corrida()

    def _classificacao(self):
        def chave(c):
            if c.terminou:
                return (0, c.tempo_final)
            return (1, -c.progresso)
        return sorted(self.carros, key=chave)

    def _fim_de_corrida(self):
        self.estado = "fim"
        self.piloto_auto = PilotoIA(self.jogador, 0.8, 0)
        self.jogador.freio_mao = False
        pos = self._classificacao().index(self.jogador) + 1
        self.h_centro.text = f"{pos}º LUGAR!" if pos > 1 else "VITÓRIA!"
        self.h_centro.scale = 4
        self.ui.append(Entity(parent=camera.ui, model="quad", position=(0, -0.13, 0.01), scale=(0.9, 0.36),
                              color=color.rgba32(0, 0, 0, 170), shader=unlit_shader))
        self.ui.append(_txt("RESULTADO", origin=(0, 0), position=(0, 0.02), scale=1.4, color=color.orange))
        self.painel_linhas = []
        colunas = (-0.4, -0.33, -0.08, 0.15)
        for i in range(len(self.carros)):
            linha = [_txt("", position=(x, -0.04 - i * 0.05), scale=1.1) for x in colunas]
            self.painel_linhas.append(linha)
            self.ui += linha
        self.ui.append(_txt("Enter: menu     R: correr de novo", origin=(0, 0), position=(0, -0.28),
                            scale=1.0, color=color.light_gray))

    # ================================================================= camera
    # Four views: 0 behind, 1 behind and closer, 2 inside the car, 3 track only (no car in view).
    FOV = (68, 70, 80, 72)

    def _pose_camera(self, modo, c, fwd):
        """(position, look-at) of view `modo`."""
        alvo = c.raiz.position
        if modo == 0:
            return alvo - fwd * 9.5 + Vec3(0, 3.6, 0), alvo + fwd * 5 + Vec3(0, 1.0, 0)
        if modo == 1:
            return alvo - fwd * 5.0 + Vec3(0, 2.0, 0), alvo + fwd * 4 + Vec3(0, 1.0, 0)
        if modo == 2:                                          # driver's eyes
            return alvo + fwd * 0.3 + Vec3(0, 1.25, 0), alvo + fwd * 20 + Vec3(0, 1.1, 0)
        return alvo + fwd * 3.2 + Vec3(0, 1.5, 0), alvo + fwd * 24 + Vec3(0, 0.9, 0)

    def _posicionar_camera(self, instantaneo=False):
        c = self.jogador
        h = math.radians(c.h)
        fwd = Vec3(math.sin(h), 0, math.cos(h))
        dt = time.dt
        self.camera_t = 1.0 if instantaneo else min(1.0, self.camera_t + dt / 0.9)
        e = self.camera_t * self.camera_t * (3 - 2 * self.camera_t)            # smooth start and end
        pos_a, olhar_a = self._pose_camera(self.camera_ant, c, fwd)
        pos_b, olhar_b = self._pose_camera(self.camera_modo, c, fwd)
        desejada, olhar = lerp(pos_a, pos_b, e), lerp(olhar_a, olhar_b, e)
        # keep the camera above the ground
        chao = self.pista.consultar(desejada.x, desejada.z, c.idx)[2]
        desejada.y = max(desejada.y, chao + 0.7)
        # behind the car the camera trails a little; inside and in the track view it is rigid,
        # and while gliding the blend itself moves it
        seguindo = self.camera_modo in (0, 1) and self.camera_t >= 1.0
        if instantaneo or not seguindo:
            camera.position = desejada
        else:
            k = min(1.0, dt * (6 if self.camera_modo == 0 else 4))
            camera.position = lerp(camera.position, desejada, k)
        camera.lookAt(olhar)
        fov_base = lerp(self.FOV[self.camera_ant], self.FOV[self.camera_modo], e)
        camera.fov = lerp(camera.fov, fov_base + min(14, abs(c.vf) * 0.3), min(1.0, dt * 2))
        # the player's car disappears once the camera is inside or ahead of it
        c.raiz.visible = (camera.position - c.raiz.position).length() > 3.3
        # dashboard slides up as the camera reaches the driver's seat
        dentro = 1.0 if self.camera_modo == 2 else 0.0
        if self.painel:
            alvo_y = 0.0 if dentro else -0.6
            self.painel.y = alvo_y if instantaneo else lerp(self.painel.y, alvo_y, min(1.0, dt * 5))
            mostrar = self.painel.y > -0.25
            for peca in self.hud_inferior:
                peca.visible = not mostrar

    # ================================================================= sound
    def _atualizar_sons(self, dt):
        for c in self.carros:
            if not c.som:
                continue
            if c.jogador:
                derr = abs(c.vl) if not c.no_ar else 0.0
                if c.freio_mao and abs(c.vf) > 4:
                    derr = max(derr, 6.0)
                c.som.atualizar(dt, c.rpm, c.acel, 1.0, abs(c.vf) if not c.no_ar else 0.0,
                                derr, c.fora, c.turbo)
            else:
                dist = self._dist_camera(c)
                vol = max(0.0, 1 - dist / 140.0) ** 2 * 0.7
                c.som.atualizar(dt, c.rpm, c.acel, vol, pan=self._pan(c))

    # ================================================================= HUD
    def _atualizar_hud(self):
        c = self.jogador
        volta = min(VOLTAS, max(1, c.volta))
        self.h_volta.text = f"Volta {volta}/{VOLTAS}"
        cls = self._classificacao()
        self.h_pos.text = f"Posição {cls.index(c) + 1}/{len(cls)}"
        tv = self.tempo - c.inicio_volta if c.volta >= 1 else 0.0
        self.h_tempo.text = f"Tempo {_fmt(self.tempo)}   Volta {_fmt(tv)}"
        melhor = min(c.tempos_volta) if c.tempos_volta else None
        self.h_melhor.text = f"Melhor volta {_fmt(melhor)}"
        self.h_vel.text = f"{abs(c.vf) * 3.6:3.0f} km/h"
        self.h_marcha.text = "R" if c.marcha == 0 else str(c.marcha)
        frac = (c.rpm - 0) / c.d["rpm_max"]
        self.h_rpm.scale_x = 0.42 * max(0.0, min(1.0, frac))
        self.h_rpm.color = color.red if frac > 0.9 else (color.yellow if frac > 0.75 else color.lime)
        self.h_rpm_txt.text = f"{c.rpm:5.0f} rpm"
        if self.painel:
            self.agulha_vel.rotation_z = -135 + 270 * min(1.0, abs(c.vf) * 3.6 / 200)
            self.agulha_rpm.rotation_z = -135 + 270 * min(1.0, c.rpm / 10000)
            self.txt_vel_painel.text = f"{abs(c.vf) * 3.6:3.0f}"
            self.txt_marcha_painel.text = "R" if c.marcha == 0 else str(c.marcha)
            self.volante.rotation_z = -c.dir_in * 100
        if c.giro > 0:
            self.h_aviso.text = "Batida!"
        elif c.fora and not c.no_ar and self.estado == "corrida":
            self.h_aviso.text = "Fora da pista!"
        elif c.no_ar and c.tempo_ar > 0.35:
            self.h_aviso.text = f"No ar! {c.tempo_ar:.1f}s"
        elif c.volta >= 1 and c.volta == VOLTAS and self.estado == "corrida":
            self.h_aviso.text = "Última volta!"
        else:
            self.h_aviso.text = ""

        cx, cz, esc, centro = self._mm
        for e, car in zip(self.pontos_mm, self.carros):
            e.position = (centro.x + (car.x - cx) * esc, centro.y + (car.z - cz) * esc, -0.02)

        if self.estado == "fim":
            for i, car in enumerate(cls):
                t = _fmt(car.tempo_final) if car.terminou else "correndo..."
                cols = self.painel_linhas[i]
                for txt, val in zip(cols, (f"{i + 1}º", car.nome_piloto, car.d["nome"], t)):
                    txt.text = val
                    txt.color = color.yellow if car.jogador else color.white

    # ================================================================= pause
    ITENS_PAUSA = ("continuar", "saida", "efeitos", "musica", "menu")

    def _rotulo_pausa(self, item):
        def barra(n):
            return "[" + "|" * n + "." * (10 - n) + f"] {n}"
        return {"continuar": "Continuar",
                "saida": "Saída de áudio:  " + ("Estéreo" if audio.estereo else "Mono"),
                "efeitos": "Volume dos sons  " + barra(audio.nivel_efeitos),
                "musica": "Volume da música  " + barra(audio.nivel_musica),
                "menu": "Menu principal"}[item]

    def _abrir_pausa(self):
        self.linha_pausa = 0
        for c in self.carros:
            if c.som:
                c.som.silenciar()
        fundo = Entity(parent=camera.ui, model="quad", position=(0, 0, -0.5), scale=(0.9, 0.62),
                       color=color.rgba32(0, 0, 0, 215), shader=unlit_shader)
        titulo = _txt("PAUSA", origin=(0, 0), position=(0, 0.24, -0.6), scale=2.4, color=color.orange)
        ajuda = _txt("Setas: escolher e ajustar    Enter: confirmar    Esc: voltar", origin=(0, 0),
                     position=(0, -0.25, -0.6), scale=0.8, color=color.light_gray)
        self.botoes_pausa = []
        for i, item in enumerate(self.ITENS_PAUSA):
            b = Button(parent=camera.ui, text=self._rotulo_pausa(item), scale=(0.72, 0.065),
                       position=(0, 0.13 - i * 0.075, -0.6), text_size=0.8, shader=unlit_shader,
                       highlight_color=color.rgba32(90, 90, 90, 255))
            b.on_click = lambda i=i: self._clicar_pausa(i)
            self.botoes_pausa.append(b)
        self.ui_pausa = [fundo, titulo, ajuda] + self.botoes_pausa
        self._pintar_pausa()

    def _fechar_pausa(self):
        for e in self.ui_pausa:
            destroy(e)
        self.ui_pausa = []

    def _pintar_pausa(self):
        for i, (item, b) in enumerate(zip(self.ITENS_PAUSA, self.botoes_pausa)):
            b.text = self._rotulo_pausa(item)
            b.color = color.orange.tint(-0.3) if i == self.linha_pausa else color.rgba32(30, 30, 30, 255)

    def _clicar_pausa(self, i):
        self.linha_pausa = i
        item = self.ITENS_PAUSA[i]
        if item == "continuar":
            self._fechar_pausa()
        elif item == "menu":
            self.abrir_menu()
        elif item == "saida":
            self._ajustar_pausa(1)
        else:                                  # clicking a volume raises it, 10 -> 0
            nome = "nivel_" + item
            setattr(audio, nome, (getattr(audio, nome) + 1) % 11)
            self.musica.atualizar()
            self._pintar_pausa()

    def _ajustar_pausa(self, passo):
        item = self.ITENS_PAUSA[self.linha_pausa]
        if item == "saida":
            audio.estereo = not audio.estereo
        elif item in ("efeitos", "musica"):
            nome = "nivel_" + item
            setattr(audio, nome, max(0, min(10, getattr(audio, nome) + passo)))
        else:
            return
        self.musica.atualizar()
        self.efeitos.tocar("bipe", 0.5)
        self._pintar_pausa()

    def _tecla_pausa(self, tecla):
        if tecla in ("escape", "p"):
            self._fechar_pausa()
        elif tecla in ("up arrow", "w", "down arrow", "s"):
            self.linha_pausa = (self.linha_pausa + (1 if tecla in ("down arrow", "s") else -1)) % len(self.ITENS_PAUSA)
            self._pintar_pausa()
        elif tecla in ("left arrow", "a", "right arrow", "d"):
            self._ajustar_pausa(1 if tecla in ("right arrow", "d") else -1)
        elif tecla in ("enter", "space"):
            if self.ITENS_PAUSA[self.linha_pausa] in ("continuar", "menu", "saida"):
                self._clicar_pausa(self.linha_pausa)

    # ================================================================= keyboard
    def input(self, tecla):
        if tecla == "m":
            audio.mudo = not audio.mudo
            self.musica.atualizar()
        if tecla == "n":
            audio.sem_musica = not audio.sem_musica
            self.musica.atualizar()
        if self.ui_pausa:
            self._tecla_pausa(tecla)
            return
        if self.estado == "abertura":
            if tecla in ("enter", "space", "left mouse down"):
                self.abrir_menu()
            return
        if self.estado == "menu":
            if tecla in ("right arrow", "d"):
                self._escolher_carro(self.sel_carro + 1)
            elif tecla in ("left arrow", "a"):
                self._escolher_carro(self.sel_carro - 1)
            elif tecla in ("down arrow", "s"):
                self._escolher_pista(self.sel_pista + 1)
            elif tecla in ("up arrow", "w"):
                self._escolher_pista(self.sel_pista - 1)
            elif tecla in ("enter", "space"):
                self.iniciar_corrida()
            return
        if tecla in ("escape", "p"):
            self._abrir_pausa()
        elif tecla == "c":
            self.camera_ant = self.camera_modo
            self.camera_modo = (self.camera_modo + 1) % 4
            self.camera_t = 0.0                 # glide from the old view to the new one
            self.efeitos.tocar("bipe", 0.25)
        elif tecla == "r":
            if self.estado == "fim":
                self.iniciar_corrida()
            elif self.jogador:
                self.jogador.voltar_para_pista()
        elif tecla == "enter" and self.estado == "fim":
            self.abrir_menu()
