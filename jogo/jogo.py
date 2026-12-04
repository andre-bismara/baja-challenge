"""BAJA CHALLENGE game states: start screen, menu, countdown, race and results. HUD, minimap and cameras."""

from pathlib import Path
from panda3d.core import Filename
import math
import os
import pathlib
import random

from ursina import (Entity, Text, Button, Sky, Vec3, Vec2, Mesh, camera, color, held_keys,
                    destroy, window, application, scene, time, lerp, Texture)
from ursina.shaders import unlit_shader

from . import VERSAO, audio
from .audio import Efeitos, SomCarro, Musica
from .carro import Carro, PilotoIA, construir_modelo
from .dados import CARROS, ORDEM_CARROS, PISTAS, ORDEM_PISTAS, VOLTAS, VOLTAS_MIN, VOLTAS_MAX
from .painel import Painel
from .pista import Pista
from .shader import definir_neblina, ceu_neblina
from .sons import gerar_todos

PILOTOS_IA = ["Rita Poeira", "Zé Lameiro", "Duda Turbo", "Caio Cascalho", "Bia Barranco"]


_CEUS = {}


def _textura_ceu(nome):
    """Sky texture: Ursina's built-in ones by name, ours (jogo/texturas/ceu_*.jpg) loaded from disk."""
    if not nome.startswith("ceu_"):
        return nome
    if nome not in _CEUS:
        from PIL import Image
        arq = pathlib.Path(__file__).resolve().parent / "texturas" / (nome + ".jpg")
        _CEUS[nome] = Texture(Image.open(arq).convert("RGB"))
    return _CEUS[nome]


def _fmt(t):
    if t is None:
        return "--:--.--"
    m = int(t // 60)
    return f"{m}:{t - 60 * m:05.2f}"


def _txt(texto, **kw):
    kw.setdefault("parent", camera.ui)
    return Text(texto, **kw)



def _definir_relampago(v):
    """Lightning level for every shader that has the uniform; also camera.ui, which is outside `scene`."""
    for no in (scene, camera.ui):
        no.set_shader_input("relampago", v)


class Jogo(Entity):
    def __init__(self, pasta_base):
        super().__init__()
        self.pasta_sons = gerar_todos(pasta_base)
        self.efeitos = Efeitos(self.pasta_sons)
        self.musica = Musica()
        self.ceu = Sky()
        self.ceu.shader = ceu_neblina
        self.estado = None
        self.ui = []
        self.pista = None
        self.carros = []
        self.pilotos = []
        self.jogador = None
        self.sel_carro = 0
        self.sel_pista = 0
        self.modo = "livre"            # "livre" (free race) or "campeonato" (1.5.0)
        self.voltas = VOLTAS
        self.camp = None               # championship state while one is running
        self.raios = []                # lightning bolts on screen: [entity, time left]
        self.rel_espera = 4.0
        self.rel_flash = []            # (start, strength, duration) of the flicker steps
        self.trovoes = []
        self.t_rel = 0.0
        _definir_relampago(0.0)
        self.camera_modo = 0
        self.camera_ant = 0            # view we are gliding away from
        self.camera_t = 1.0            # glide progress, 0..1
        self.vitrine = None
        self.ui_pausa = []
        self.painel = None
        self.t_abertura = 0.0
        self.abrir_intro()

    # ================================================================= cleanup
    def _limpar_ui(self):
        self._fechar_pausa()
        for e in self.ui:
            destroy(e)
        self.ui = []

    def _limpar_corrida(self):
        self._zerar_raios()
        for c in self.carros:
            c.destruir()
        self.carros, self.pilotos, self.jogador = [], [], None
        if self.pista:
            self.pista.destruir()
            self.pista = None
        if self.vitrine:
            destroy(self.vitrine)
            self.vitrine = None

    # ================================================================= intro video (1.7.0)
    def abrir_intro(self):
        """10 s recorded from the game (ferramentas/gravar_intro.py); fades are baked into picture and sound."""
        pasta = Path(__file__).resolve().parent / "intro"
        self.intro_q = [loader.loadTexture(Filename.fromOsSpecific(str(f))) for f in sorted(pasta.glob("q*.jpg"))]
        if not self.intro_q:
            self.abrir_abertura()
            return
        self.estado = "intro"
        self.t_intro = -1.0
        self.intro_som = loader.loadSfx(Filename.fromOsSpecific(str(pasta / "intro.ogg")))
        self.ui.append(Entity(parent=camera.ui, model="quad", color=color.black, scale=(4, 2), z=1, shader=unlit_shader))
        self.intro_tela = Entity(parent=camera.ui, model="quad", scale=(16 / 9, 1), shader=unlit_shader)
        self.intro_tela.texture = Texture(self.intro_q[0])
        self.ui.append(self.intro_tela)

    def _tick_intro(self, dt):
        if self.t_intro < 0:                       # first frame: picture and sound start together
            self.t_intro = 0.0
            nivel = 0 if (audio.mudo or audio.sem_musica) else min(1.0, audio.VOLUME_MUSICA * audio.nivel_musica / 8)
            self.intro_som.setVolume(nivel)
            self.intro_som.play()
            return
        self.t_intro += min(dt, 0.1)
        n = int(self.t_intro * 20)
        if n >= len(self.intro_q):
            self.fechar_intro()
        else:
            self.intro_tela.texture = Texture(self.intro_q[n])

    def fechar_intro(self):
        self.intro_som.stop()
        self.intro_q = []
        self.abrir_abertura()

    # ================================================================= start screen
    def abrir_abertura(self):
        """Start screen: game name, a spinning car, copyright, "press Start"."""
        self._limpar_ui()
        self._limpar_corrida()
        definir_neblina(color.rgba32(0, 0, 0, 0))
        self.ceu.set_shader_input("neblina_cor", color.rgba32(0, 0, 0, 0))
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
        self.ceu.set_shader_input("neblina_cor", color.rgba32(0, 0, 0, 0))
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
        u.append(_txt("BAJA CHALLENGE", position=(-0.84, 0.46), scale=1.7, color=color.orange))
        u.append(_txt(f"Rali de terra 3D  ·  versão {VERSAO}", position=(-0.83, 0.395), scale=1.0, color=color.white))

        def botao(texto, y, acao, h=0.042, cor=None):
            b = Button(parent=camera.ui, text=texto, scale=(0.42, h), position=(-0.63, y), text_size=0.7,
                       color=cor or color.rgba32(20, 20, 20, 200), highlight_color=color.rgba32(80, 80, 80, 220),
                       shader=unlit_shader)
            b.on_click = acao
            u.append(b)
            return b

        u.append(_txt("MODO  (Tab)", position=(-0.84, 0.355), scale=0.9, color=color.light_gray))
        self.botao_modo = botao("", 0.318, self._alternar_modo)
        u.append(_txt("CARRO  (setas esquerda/direita)", position=(-0.84, 0.28), scale=0.9, color=color.light_gray))
        self.botoes_carro = []
        for i, chave in enumerate(ORDEM_CARROS):
            c = CARROS[chave]
            self.botoes_carro.append(botao(f"{c['nome']}  ·  {c['tipo']}", 0.24 - i * 0.046,
                                           lambda i=i: self._escolher_carro(i)))
        u.append(_txt("PISTA  (setas cima/baixo)", position=(-0.84, -0.045), scale=0.9, color=color.light_gray))
        self.botoes_pista = []
        for i, chave in enumerate(ORDEM_PISTAS):
            self.botoes_pista.append(botao(PISTAS[chave]["nome"], -0.085 - i * 0.046,
                                           lambda i=i: self._escolher_pista(i)))
        self.botao_voltas = botao("", -0.325, self._ciclar_voltas)
        x_ficha = window.aspect_ratio / 2 - 0.62
        u.append(Entity(parent=camera.ui, model="quad", origin=(-0.5, 0.5), position=(x_ficha - 0.02, 0.46, 0.01),
                        scale=(0.6, 0.40), color=color.rgba32(0, 0, 0, 150), shader=unlit_shader))
        self.txt_ficha = _txt("", position=(x_ficha, 0.44), scale=0.95, color=color.white)
        u.append(self.txt_ficha)
        b = Button(parent=camera.ui, text="CORRER  (Enter)", scale=(0.42, 0.055),
                   position=(-0.63, -0.385), color=color.orange.tint(-0.15),
                   highlight_color=color.orange, text_color=color.black, shader=unlit_shader)
        b.on_click = self.iniciar_corrida
        u.append(b)
        u.append(Entity(parent=camera.ui, model="quad", position=(0.2, -0.455, 0.01), scale=(window.aspect_ratio, 0.075),
                        color=color.rgba32(0, 0, 0, 150), shader=unlit_shader))
        u.append(_txt("W/S ou setas: acelera, freia e ré    A/D ou setas: direção    Espaço: freio de mão\n"
                      "C câmera (4 vistas)   R volta à pista   M sem som   Esc ou P: pausa e áudio   Q/E: voltas",
                      position=(-0.3, -0.435), scale=0.7, color=color.light_gray))
        self._escolher_carro(self.sel_carro)
        self._escolher_pista(self.sel_pista)
        self._pintar_modo()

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

    def _alternar_modo(self):
        self.modo = "campeonato" if self.modo == "livre" else "livre"
        self.camp = None
        if self.modo == "campeonato":
            self.sel_pista = 0
        self._pintar_modo()

    def _ciclar_voltas(self):
        self.voltas = self.voltas + 1 if self.voltas < VOLTAS_MAX else VOLTAS_MIN
        self._pintar_modo()

    def _mudar_voltas(self, passo):
        self.voltas = max(VOLTAS_MIN, min(VOLTAS_MAX, self.voltas + passo))
        self._pintar_modo()

    def _pintar_modo(self):
        camp = self.modo == "campeonato"
        self.botao_modo.text = "Campeonato  (5 pistas, vence a melhor média)" if camp else "Corrida livre  (uma pista, volta ao menu)"
        self.botao_modo.color = color.orange.tint(-0.25)
        self.botao_voltas.text = f"Voltas: {self.voltas}" + ("  (por prova)" if camp else "") + "   (Q/E ou clique)"
        for k, b in enumerate(self.botoes_pista):
            b.color = (color.orange.tint(-0.25) if k == self.sel_pista and not camp else
                       color.rgba32(60, 60, 60, 200) if camp else color.rgba32(20, 20, 20, 200))
        self._atualizar_ficha()

    def _escolher_pista(self, i):
        if self.modo == "campeonato":                  # the championship runs all five tracks in order
            self._pintar_modo()
            return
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
            f"Velocidade  {barra(c['vel_max'], 110, 180)}  {round(c['vel_max'] * (0.621371 if audio.milhas else 1))} {'mph' if audio.milhas else 'km/h'}\n"
            f"Aceleração  {barra(c['acel'], 6.5, 11.5)}\n"
            f"Aderência   {barra(c['aderencia'], 3.5, 6.5)}\n"
            f"Direção     {barra(c['direcao'], 0.7, 1.3)}\n\n"
            + (f"Campeonato: {len(ORDEM_PISTAS)} provas ({self.voltas} voltas cada)\nVence quem tiver a melhor média de posição."
               if self.modo == "campeonato" else
               f"Pista: {p['nome']}\n{p['descricao']}  {self.voltas} voltas")
        )

    # ================================================================= race
    def iniciar_corrida(self):
        self._limpar_ui()
        self._limpar_corrida()
        if self.modo == "campeonato":
            if self.camp is None:                      # first race: pick the three rivals for the whole championship
                self.camp = dict(etapa=0, pos={}, tempo={}, nomes={})
                self.sel_pista = 0
            self.sel_pista = self.camp["etapa"]
            if "rivais" not in self.camp:
                outros_ = [k for k in ORDEM_CARROS if k != ORDEM_CARROS[self.sel_carro]]
                self.camp["rivais"] = random.sample(outros_, 3)
                self.camp["nomes"] = dict(zip(self.camp["rivais"], random.sample(PILOTOS_IA, 3)))
        dados_p = PISTAS[ORDEM_PISTAS[self.sel_pista]]
        self.ceu.texture = _textura_ceu(dados_p["ceu"])
        definir_neblina(dados_p["neblina"], 120, 700, dados_p.get("brilho", 1.0))
        self._zerar_raios()
        self.ceu.set_shader_input("neblina_cor", dados_p["neblina"])
        self.pista = Pista(dados_p, semente=self.sel_pista + 11)
        self.pista.chave = ORDEM_PISTAS[self.sel_pista]  # picks the music track
        chave_j = ORDEM_CARROS[self.sel_carro]
        if self.camp:
            outros = list(self.camp["rivais"])
            nomes = [self.camp["nomes"][k] for k in outros]
        else:
            outros = random.sample([k for k in ORDEM_CARROS if k != chave_j], 3)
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
        self.h_modo = _txt("", position=(-0.86, 0.275), scale=0.85, color=color.orange)
        u.append(Entity(parent=camera.ui, model="quad", origin=(-0.5, 0.5), position=(-0.88, 0.49, 0.01),
                        scale=(0.5, 0.245), color=color.rgba32(0, 0, 0, 120), shader=unlit_shader))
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
        u += [self.h_volta, self.h_pos, self.h_tempo, self.h_melhor, self.h_modo, self.h_vel, self.h_marcha,
              self.h_centro, self.h_aviso, fundo, self.h_rpm, self.h_rpm_txt]
        marcha_txt = _txt("marcha", position=(-0.42, -0.385), scale=0.7, color=color.light_gray)
        u.append(marcha_txt)
        # pieces of the bottom-left readout, hidden while the dashboard is up
        self.hud_inferior = [fundo_vel, self.h_vel, self.h_marcha, marcha_txt, fundo, self.h_rpm, self.h_rpm_txt]
        self._criar_minimapa()
        self._criar_cockpit()

    def _criar_cockpit(self):
        """Dashboard seen from inside the car (jogo/painel.py), one design per car.
        Everything hangs from one entity so it can slide in and out as the camera glides."""
        self.painel = Entity(parent=camera.ui, y=-0.6)
        self.ui.append(self.painel)
        self.cockpit = Painel(self.painel, ORDEM_CARROS[self.sel_carro], window.aspect_ratio)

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
        if self.estado == "intro":
            self._tick_intro(dt)
            return
        self.musica.passo(dt)
        if self.raios or self.rel_flash or (self.pista and self.pista.dados.get("relampagos")):
            self._tick_raios(dt)
        if self.estado == "camp_fim":
            if self.modelo_vitrine:
                self.modelo_vitrine.rotation_y += 30 * dt
            camera.position = Vec3(0, 3.4, -12.5)
            camera.lookAt(Vec3(0, 2.2, 0))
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
            if not c.terminou and c.volta > self.voltas:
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
        cls0 = self._classificacao()
        pos = cls0.index(self.jogador) + 1
        self.h_centro.text = f"{pos}º LUGAR!" if pos > 1 else "VITÓRIA!"
        self.h_centro.scale = 4
        self.ui.append(Entity(parent=camera.ui, model="quad", position=(0, -0.13, 0.01), scale=(0.9, 0.36),
                              color=color.rgba32(0, 0, 0, 170), shader=unlit_shader))
        self.ui.append(_txt("RESULTADO", origin=(0, 0), position=(0, 0.02), scale=1.4, color=color.orange))
        self.painel_linhas = []
        colunas = (-0.4, -0.33, -0.08, 0.15, 0.31) if self.camp else (-0.4, -0.33, -0.08, 0.15)
        for i in range(len(self.carros)):
            linha = [_txt("", position=(x, -0.04 - i * 0.05), scale=1.1) for x in colunas]
            self.painel_linhas.append(linha)
            self.ui += linha
        if self.camp:
            ultima = self.camp["etapa"] + 1 >= len(ORDEM_PISTAS)
            dica = "Enter: ver o resultado do campeonato" if ultima else "Enter: próxima prova"
        else:
            dica = "Enter: menu     R: correr de novo"
        self.ui.append(_txt(dica, origin=(0, 0), position=(0, -0.28), scale=1.0, color=color.light_gray))


    # ================================================================= championship (1.5.0)
    def _registrar_etapa(self):
        """Stores the finishing order of the race that just ended (taken when the player presses Enter,
        so cars that were still running have been ranked by how far they got)."""
        for i, car in enumerate(self._classificacao()):
            self.camp["pos"].setdefault(car.chave, []).append(i + 1)
            self.camp["tempo"][car.chave] = self.camp["tempo"].get(car.chave, 0.0) + (
                car.tempo_final if car.terminou else self.tempo)

    def _tabela_campeonato(self):
        """[(chave, média, posições, vitórias)] best average first (ties: more wins, then lower total time)."""
        linhas = []
        for chave, hist in self.camp["pos"].items():
            linhas.append((chave, sum(hist) / len(hist), hist, hist.count(1)))
        linhas.sort(key=lambda l: (l[1], -l[3], self.camp["tempo"].get(l[0], 0.0)))
        return linhas

    def abrir_resultado_campeonato(self):
        chave_j = ORDEM_CARROS[self.sel_carro]
        tabela = self._tabela_campeonato()
        self._limpar_ui()
        self._limpar_corrida()
        definir_neblina(color.rgba32(0, 0, 0, 0))
        self.ceu.set_shader_input("neblina_cor", color.rgba32(0, 0, 0, 0))
        self._zerar_raios()
        self.estado = "camp_fim"
        self.musica.tocar("menu")
        camera.parent = scene
        camera.fov = 50
        self.ceu.texture = "sky_sunset"
        self.vitrine = Entity()
        Entity(parent=self.vitrine, model="plane", scale=200, color=color.rgb32(200, 165, 110))
        Entity(parent=self.vitrine, model="cube", x=1.9, y=0.05, scale=(7, 0.1, 7), color=color.rgb32(60, 60, 65))
        self.modelo_vitrine = Entity(parent=self.vitrine)
        construir_modelo(chave_j, self.modelo_vitrine)
        self.modelo_vitrine.position = (1.9, 0.1, 0)
        lugar = next(i for i, l in enumerate(tabela) if l[0] == chave_j) + 1
        u = self.ui
        u.append(Entity(parent=camera.ui, model="quad", origin=(-0.5, 0.5), position=(-0.87, 0.48, 0.01),
                        scale=(1.05, 0.92), color=color.rgba32(0, 0, 0, 150), shader=unlit_shader))
        u.append(_txt("CAMPEONATO" + ("  -  CAMPEÃO!" if lugar == 1 else ""), position=(-0.84, 0.455), scale=2.0,
                      color=color.yellow if lugar == 1 else color.orange))
        u.append(_txt("Vence quem tiver a melhor média de posição nas 5 pistas.", position=(-0.84, 0.37),
                      scale=0.9, color=color.light_gray))
        cab = "Pos  Piloto            Carro      " + "  ".join(f"P{i + 1}" for i in range(len(ORDEM_PISTAS))) + "   Média"
        u.append(_txt(cab, position=(-0.84, 0.31), scale=1.0, color=color.light_gray))
        for i, (chave, media, hist, vit) in enumerate(tabela):
            nome = "Você" if chave == chave_j else self.camp["nomes"].get(chave, chave)
            linha = (f"{i + 1}º   {nome:<16}  {CARROS[chave]['nome']:<9}  " +
                     "  ".join(f"{h}º" for h in hist) + f"   {media:.2f}")
            u.append(_txt(linha, position=(-0.84, 0.25 - i * 0.065), scale=1.1,
                          color=color.yellow if chave == chave_j else color.white))
        u.append(_txt("Você é o campeão! Melhor média nas 5 pistas." if lugar == 1 else
                      f"Você terminou o campeonato em {lugar}º lugar. Tente de novo!", position=(-0.84, -0.06),
                      scale=1.3, color=color.yellow if lugar == 1 else color.white))
        u.append(_txt("Enter: menu principal", position=(-0.84, -0.2), scale=1.0, color=color.light_gray))

    # ================================================================= lightning (1.5.0, Ruínas do Apocalipse)
    def _zerar_raios(self):
        for e, _ in self.raios:
            destroy(e)
        self.raios, self.rel_flash, self.trovoes = [], [], []
        self.t_rel = 0.0
        self.rel_espera = random.uniform(2.0, 5.0)
        _definir_relampago(0.0)

    def _disparar_raio(self):
        cam = camera.world_position
        fr = camera.forward
        yaw = random.uniform(-1.2, 1.2)
        c, s_ = math.cos(yaw), math.sin(yaw)
        dx, dz = fr.x * c - fr.z * s_, fr.x * s_ + fr.z * c
        norma = math.hypot(dx, dz) or 1.0
        dist = random.uniform(170, 520)
        bx, bz = cam.x + dx / norma * dist, cam.z + dz / norma * dist
        pts, x, z = [], bx, bz
        for k in range(15):                                    # jagged path from the cloud to the ground
            y = 240 * (1 - k / 14)
            pts.append(Vec3(x, y, z))
            x += random.uniform(-14, 14)
            z += random.uniform(-14, 14)
        ramos = [pts]
        for _ in range(2):                                     # two forks
            i0 = random.randint(3, 9)
            r_, x2, z2 = [], pts[i0].x, pts[i0].z
            for k in range(6):
                r_.append(Vec3(x2, pts[i0].y - k * 16, z2))
                x2 += random.uniform(8, 22) * random.choice((-1, 1))
                z2 += random.uniform(8, 22) * random.choice((-1, 1))
            ramos.append(r_)
        for ramo in ramos:
            e = Entity(model=Mesh(vertices=ramo, mode="line", thickness=4 if ramo is pts else 2),
                       color=color.rgb32(235, 228, 255), shader=unlit_shader)
            self.raios.append([e, 0.42])
        self.t_rel = 0.0
        self.rel_flash = [(0.0, 0.85, 0.14), (0.15, 0.3, 0.10), (0.24, 1.0, 0.22)]
        self.trovoes.append([dist / 260.0, max(0.25, 1.0 - dist / 650.0)])      # sound arrives later

    def _tick_raios(self, dt):
        dados = self.pista.dados if self.pista else None
        ativo = bool(dados and dados.get("relampagos")) and self.estado in ("contagem", "corrida", "fim")
        if ativo:
            self.rel_espera -= dt
            if self.rel_espera <= 0:
                self._disparar_raio()
                self.rel_espera = random.uniform(3.5, 9.0)
        self.t_rel += dt
        forca = 0.0
        for ts, f, dur in self.rel_flash:
            if self.t_rel >= ts:
                forca = max(forca, f * max(0.0, 1.0 - (self.t_rel - ts) / dur))
        _definir_relampago(forca)
        for par in self.raios[:]:
            par[1] -= dt
            if par[1] <= 0:
                destroy(par[0])
                self.raios.remove(par)
        for t in self.trovoes[:]:
            t[0] -= dt
            if t[0] <= 0:
                self.efeitos.tocar("trovao", t[1], random.uniform(0.85, 1.05))
                self.trovoes.remove(t)

    # ================================================================= camera
    # Four views: 0 behind, 1 behind and closer, 2 inside the car, 3 track only (no car in view).
    FOV = (68, 70, 80, 72)

    def _pose_camera(self, modo, c, fwd):
        """(position, look-at) of view `modo`."""
        alvo = c.raiz.position
        if modo == 0:
            return alvo - fwd * 9.5 + Vec3(0, 3.6, 0), alvo + fwd * 5 + Vec3(0, 1.0, 0)
        if modo == 1:
            return alvo - fwd * 5.0 + Vec3(0, 2.8, 0), alvo + fwd * 4 + Vec3(0, 1.0, 0)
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
        # View 1 (closer) is rigid: a trailing follow lagged v/rate metres behind at speed,
        # so it zoomed in at the glide end and then drifted back out to view 0's distance (1.5.0).
        # View 0 trails softly, but the target is led by the car's velocity so the lag never
        # turns into extra distance (steady-state lag of an exponential follow is v / rate).
        seguindo = self.camera_modo == 0 and self.camera_t >= 1.0
        if instantaneo or not seguindo:
            camera.position = desejada
        else:
            taxa = 6.0
            k = min(1.0, dt * taxa)
            desejada = desejada + Vec3(c.vx, 0, c.vz) * (1.0 / taxa)
            camera.position = lerp(camera.position, desejada, k)
        camera.lookAt(olhar)
        fov_base = lerp(self.FOV[self.camera_ant], self.FOV[self.camera_modo], e)
        camera.fov = lerp(camera.fov, fov_base + min(22, abs(c.vf) * 0.48), min(1.0, dt * 2))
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
        volta = min(self.voltas, max(1, c.volta))
        self.h_volta.text = f"Volta {volta}/{self.voltas}"
        self.h_modo.text = (f"Campeonato: prova {self.camp['etapa'] + 1}/{len(ORDEM_PISTAS)}  ·  "
                            f"{PISTAS[ORDEM_PISTAS[self.sel_pista]]['nome']}" if self.camp else
                            PISTAS[ORDEM_PISTAS[self.sel_pista]]["nome"])
        cls = self._classificacao()
        self.h_pos.text = f"Posição {cls.index(c) + 1}/{len(cls)}"
        tv = self.tempo - c.inicio_volta if c.volta >= 1 else 0.0
        self.h_tempo.text = f"Tempo {_fmt(self.tempo)}   Volta {_fmt(tv)}"
        melhor = min(c.tempos_volta) if c.tempos_volta else None
        self.h_melhor.text = f"Melhor volta {_fmt(melhor)}"
        vel = abs(c.vf) * 3.6 * (0.621371 if audio.milhas else 1.0)
        self.h_vel.text = f"{vel:3.0f} " + ("mph" if audio.milhas else "km/h")
        self.h_marcha.text = "R" if c.marcha == 0 else str(c.marcha)
        frac = (c.rpm - 0) / c.d["rpm_max"]
        self.h_rpm.scale_x = 0.42 * max(0.0, min(1.0, frac))
        self.h_rpm.color = color.red if frac > 0.9 else (color.yellow if frac > 0.75 else color.lime)
        self.h_rpm_txt.text = f"{c.rpm:5.0f} rpm"
        if self.painel:
            self.cockpit.atualizar(vel, audio.milhas, c.rpm, c.d["rpm_max"], c.marcha, c.dir_in)
        if c.aviso_batida > 0:
            self.h_aviso.text = "Batida!"
        elif c.fora and not c.no_ar and self.estado == "corrida":
            self.h_aviso.text = "Fora da pista!"
        elif c.no_ar and c.tempo_ar > 0.35:
            self.h_aviso.text = f"No ar! {c.tempo_ar:.1f}s"
        elif c.volta >= 1 and c.volta == self.voltas and self.estado == "corrida":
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
                vals = [f"{i + 1}º", car.nome_piloto, car.d["nome"], t]
                if self.camp:
                    hist = self.camp["pos"].get(car.chave, [])
                    vals.append(f"média {(sum(hist) + (i + 1)) / (len(hist) + 1):.2f}" if len(hist) == self.camp["etapa"] else "")
                for txt, val in zip(cols, vals):
                    txt.text = val
                    txt.color = color.yellow if car.jogador else color.white

    # ================================================================= pause
    ITENS_PAUSA = ("continuar", "saida", "efeitos", "musica", "unidade", "menu")

    def _rotulo_pausa(self, item):
        def barra(n):
            return "[" + "|" * n + "." * (10 - n) + f"] {n}"
        return {"continuar": "Continuar",
                "saida": "Saída de áudio:  " + ("Estéreo" if audio.estereo else "Mono"),
                "efeitos": "Volume dos sons  " + barra(audio.nivel_efeitos),
                "musica": "Volume da música  " + barra(audio.nivel_musica),
                "unidade": "Velocidade:  " + ("milhas/h (mph)" if audio.milhas else "km/h"),
                "menu": "Menu principal"}[item]

    def _abrir_pausa(self):
        self.linha_pausa = 0
        for c in self.carros:
            if c.som:
                c.som.silenciar()
        fundo = Entity(parent=camera.ui, model="quad", position=(0, -0.02, -0.5), scale=(0.9, 0.72),
                       color=color.rgba32(0, 0, 0, 215), shader=unlit_shader)
        titulo = _txt("PAUSA", origin=(0, 0), position=(0, 0.28, -0.6), scale=2.4, color=color.orange)
        ajuda = _txt("Setas: escolher e ajustar    Enter: confirmar    Esc: voltar", origin=(0, 0),
                     position=(0, -0.31, -0.6), scale=0.8, color=color.light_gray)
        self.botoes_pausa = []
        for i, item in enumerate(self.ITENS_PAUSA):
            b = Button(parent=camera.ui, text=self._rotulo_pausa(item), scale=(0.72, 0.065),
                       position=(0, 0.17 - i * 0.075, -0.6), text_size=0.8, shader=unlit_shader,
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
            self.camp = None
            self.abrir_menu()
        elif item in ("saida", "unidade"):
            self._ajustar_pausa(1)
        else:                                  # clicking a volume raises it, 10 -> 0
            nome = "nivel_" + item
            setattr(audio, nome, (getattr(audio, nome) + 1) % 11)
            self.musica.atualizar()
            audio.salvar_config()
            self._pintar_pausa()

    def _ajustar_pausa(self, passo):
        item = self.ITENS_PAUSA[self.linha_pausa]
        if item == "saida":
            audio.estereo = not audio.estereo
        elif item == "unidade":
            audio.milhas = not audio.milhas
        elif item in ("efeitos", "musica"):
            nome = "nivel_" + item
            setattr(audio, nome, max(0, min(10, getattr(audio, nome) + passo)))
        else:
            return
        self.musica.atualizar()
        audio.salvar_config()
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
            if self.ITENS_PAUSA[self.linha_pausa] in ("continuar", "menu", "saida", "unidade"):
                self._clicar_pausa(self.linha_pausa)

    # ================================================================= keyboard
    def input(self, tecla):
        if tecla == "m":
            audio.mudo = not audio.mudo
            self.musica.atualizar()
            audio.salvar_config()
        if tecla == "n":
            audio.sem_musica = not audio.sem_musica
            self.musica.atualizar()
            audio.salvar_config()
        if self.ui_pausa:
            self._tecla_pausa(tecla)
            return
        if self.estado == "intro":
            if tecla in ("enter", "space", "escape", "left mouse down"):
                self.fechar_intro()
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
            elif tecla == "tab":
                self._alternar_modo()
            elif tecla == "e":
                self._mudar_voltas(1)
            elif tecla == "q":
                self._mudar_voltas(-1)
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
                if not self.camp:                      # no do-overs inside a championship
                    self.iniciar_corrida()
            elif self.jogador:
                self.jogador.voltar_para_pista()
        elif tecla == "enter" and self.estado == "fim":
            if self.camp:
                self._registrar_etapa()
                self.camp["etapa"] += 1
                if self.camp["etapa"] >= len(ORDEM_PISTAS):
                    self.abrir_resultado_campeonato()
                else:
                    self.iniciar_corrida()
            else:
                self.abrir_menu()
        elif tecla == "enter" and self.estado == "camp_fim":
            self.camp = None
            self.abrir_menu()
