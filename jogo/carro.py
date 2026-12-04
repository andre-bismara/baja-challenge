"""Cars: 3D models, arcade physics and the AI driver."""

import math
import os
import random
from copy import copy

import numpy as np
from ursina import Entity, Mesh, Vec3, color, destroy
from ursina.shaders import unlit_shader

from .pista import ESPACO
from .shader import iluminado_suave

GRAVIDADE = 22.0
TEMPO_GIRO = 1.35       # (unused since 1.4.1: crashes no longer spin the car)
ESCALA_VISUAL = 1.10    # cars drawn 10% larger; physics and collisions keep the real size (1.4.1)
TEMPO_AVISO_BATIDA = 0.9


# ====================================================================== model
# The cars are real 3D models, already simplified and coloured per triangle by
# ferramentas/converter_carros.py. Here they only become Ursina meshes.
PASTA_MODELOS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "modelos")
_cache = {}


def _malha(dados, prefixo, vinco=40.0, mistura=0.55):
    """Builds a mesh with smoothed normals and colours.

    Triangles keep their own vertices, but the normal of each corner is the average of
    the faces that share the point (unless the surface bends more than `vinco` degrees,
    which keeps panel edges sharp) and the paint is blended with its neighbours, so the
    45000 flat triangles read as a curved, glossy body instead of a faceted one."""
    v, f, c = dados[prefixo + "v"], dados[prefixo + "f"], dados[prefixo + "c"]
    tri = v[f].astype(np.float64)                         # (n, 3, 3)
    n = len(tri)
    fn = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    fn /= np.linalg.norm(fn, axis=1, keepdims=True) + 1e-12
    chave = np.round(tri.reshape(-1, 3) * 400).astype(np.int64)
    _, grupo = np.unique(chave, axis=0, return_inverse=True)
    grupo = grupo.reshape(-1)
    ng = grupo.max() + 1
    soma_n = np.zeros((ng, 3))
    np.add.at(soma_n, grupo, np.repeat(fn, 3, axis=0))
    soma_n /= np.linalg.norm(soma_n, axis=1, keepdims=True) + 1e-12
    por_canto = soma_n[grupo]                               # smooth normal at every corner
    liso = np.einsum("ij,ij->i", por_canto, np.repeat(fn, 3, axis=0)) > np.cos(np.radians(vinco))
    normais = np.where(liso[:, None], por_canto, np.repeat(fn, 3, axis=0))
    cor_f = c.astype(np.float64)
    soma_c = np.zeros((ng, 3))
    cont = np.zeros(ng)
    np.add.at(soma_c, grupo, np.repeat(cor_f, 3, axis=0))
    np.add.at(cont, grupo, 1.0)
    media = (soma_c / cont[:, None])[grupo]
    cores_v = np.repeat(cor_f, 3, axis=0) * (1 - mistura) + media * mistura
    cores = [color.rgb32(*map(int, cor)) for cor in cores_v]
    return Mesh(vertices=[tuple(p) for p in tri.reshape(-1, 3).tolist()], colors=cores,
                normals=[tuple(q) for q in normais.tolist()], mode="triangle", static=True)


def _carregar_modelo(chave):
    """Reads a car file once; later cars reuse the same meshes."""
    if chave not in _cache:
        with np.load(os.path.join(PASTA_MODELOS, chave + ".npz")) as d:
            _cache[chave] = dict(
                corpo=_malha(d, ""), rodas=[_malha(d, f"r{i}") for i in range(4)],
                eixos=d["eixos"].tolist(), raios=d["raios"].tolist(), frente=d["frente"].tolist())
    return _cache[chave]


class _Roda:
    """One wheel: an outer node that steers and an inner node that spins."""

    def __init__(self, pai, pos, raio, malha, dianteira):
        self.raio = raio
        self.dianteira = dianteira
        self.angulo = 0.0                      # smoothed steering angle, degrees
        self.giro_dir = Entity(parent=pai, position=pos)
        self.giro = Entity(parent=self.giro_dir)
        roda = Entity(parent=self.giro, model=copy(malha), double_sided=True, shader=iluminado_suave)
        # the tyre sits inside the fender: a depth bias keeps the two surfaces from fighting
        # (z-fighting) when the front wheels turn
        roda.setDepthOffset(2)
        roda.scale = 0.97                      # a hair smaller: no coplanar surfaces left to flicker (1.4.1)


def construir_modelo(chave, pai):
    """Builds car `chave`. Returns (body, wheels)."""
    m = _carregar_modelo(chave)
    corpo = Entity(parent=pai)
    Entity(parent=corpo, model=copy(m["corpo"]), double_sided=True, shader=iluminado_suave)
    rodas = [_Roda(pai, tuple(eixo), raio, malha, frente)
             for eixo, raio, malha, frente in zip(m["eixos"], m["raios"], m["rodas"], m["frente"])]
    # simple shadow, sized from the wheel positions
    bx = max(abs(e[0]) for e in m["eixos"])
    bz = max(abs(e[2]) for e in m["eixos"])
    Entity(parent=pai, model="quad", rotation_x=90, y=0.04, scale=(bx * 2.5, bz * 3.0),
           color=color.rgba32(0, 0, 0, 90), shader=unlit_shader)
    return corpo, rodas


# ====================================================================== car
class Carro:
    def __init__(self, chave, dados, pista, jogador=False, nome_piloto=""):
        self.chave = chave
        self.d = dados
        self.pista = pista
        self.jogador = jogador
        self.nome_piloto = nome_piloto or dados["nome"]
        self.raiz = Entity(scale=ESCALA_VISUAL)
        self.corpo, self.rodas = construir_modelo(chave, self.raiz)
        self.vmax = dados["vel_max"] / 3.6
        self.som = None
        self.ao_trocar_marcha = None
        self.ao_bater = None
        self.ao_pousar = None
        self.ao_soltar_turbo = None
        self.posicionar(0, 0)

    # ------------------------------------------------------------ state
    def posicionar(self, idx, lateral):
        p = self.pista
        idx %= p.n
        self.idx = idx
        self.x = p.p[idx, 0] + p.dir[idx, 0] * lateral
        self.z = p.p[idx, 1] + p.dir[idx, 1] * lateral
        self.y = p.y[idx]
        self.vy = 0.0
        self.no_ar = False
        self.h = p.direcao_graus(idx)
        self.vx = self.vz = 0.0
        self.vf = 0.0
        self.vl = 0.0
        self.rpm = self.d["rpm_marcha_lenta"]
        self.marcha = 1
        self.turbo = 0.0
        self.fora = False
        self.lateral = lateral
        self.acel = self.freio = self.dir_in = 0.0
        self.freio_mao = False
        self.tempo_ar = 0.0
        self.giro = self.imune = self.aviso_batida = 0.0
        self.inclinacao = self.rolagem = 0.0
        self._atualizar_visual(0.0)

    def preparar_corrida(self):
        self.volta = 0
        self.passou_meio = True
        self.terminou = False
        self.tempo_final = None
        self.tempos_volta = []
        self.inicio_volta = 0.0
        self.parado = 0.0

    @property
    def progresso(self):
        return self.volta + self.idx / self.pista.n

    def voltar_para_pista(self):
        i = self.idx
        self.posicionar(i, 0)

    # ------------------------------------------------------------ physics
    def _torque(self, frac):
        t = 0.72 + 0.6 * frac - 0.45 * frac * frac
        if self.d.get("turbo"):
            t *= 0.72 + 0.4 * self.turbo
        return t

    def atualizar(self, dt, tempo_corrida, pode_andar=True):
        if dt <= 0:
            return
        dt = min(dt, 1 / 30)
        d = self.d
        p = self.pista
        travado = not pode_andar
        freio = 0.0 if travado else self.freio
        if self.giro > 0:
            self._girar(dt, tempo_corrida)
            return
        self.imune = max(0.0, self.imune - dt)
        self.aviso_batida = max(0.0, self.aviso_batida - dt)
        acel = 0.0 if freio > 0.05 else self.acel          # the brake wins
        antes_x, antes_z = self.x, self.z
        h = math.radians(self.h)
        fx, fz = math.sin(h), math.cos(h)
        rx, rz = math.cos(h), -math.sin(h)
        vf = self.vx * fx + self.vz * fz
        vl = self.vx * rx + self.vz * rz

        idx, lateral, chao, _ = p.consultar(self.x, self.z, self.idx)
        self.fora = abs(lateral) > p.meia
        rl, redline = d["rpm_marcha_lenta"], d["rpm_max"]
        marchas = d["marchas"]

        # ------------------------------------------------ engine / gearbox
        if self.marcha == 0:
            faixa = marchas[0] * self.vmax
        else:
            faixa = marchas[self.marcha - 1] * self.vmax
        rpm_rodas = rl + abs(vf) / faixa * (redline - rl)
        alvo_rpm = rpm_rodas
        marcha_final = self.marcha == len(marchas)
        if marcha_final:                      # top gear: the revs settle at a steady value (stable pitch)
            alvo_rpm = rl + 0.72 * (redline - rl)
        if acel > 0 and (abs(vf) < 3 or self.no_ar):
            livre = self.no_ar or travado
            alvo_rpm = max(alvo_rpm, rl + acel * (0.95 if livre else 0.5) * (redline - rl))
        self.rpm += (alvo_rpm - self.rpm) * min(1.0, dt * (9 if alvo_rpm > self.rpm else 6))
        self.rpm = max(rl * 0.95, min(redline * 1.01, self.rpm))
        if self.rpm >= redline and acel > 0 and not marcha_final:  # rev limiter
            self.rpm = redline * (0.97 + 0.03 * random.random())

        if self.marcha >= 1 and not self.no_ar:
            v_rel = abs(vf) / self.vmax
            if self.marcha < len(marchas) and v_rel > 0.95 * marchas[self.marcha - 1] and acel > 0.2:
                self.marcha += 1
                if self.ao_trocar_marcha:
                    self.ao_trocar_marcha(self)
            elif self.marcha > 1 and v_rel < 0.8 * marchas[self.marcha - 2]:
                self.marcha -= 1

        if d.get("turbo"):
            alvo = acel * min(1.0, max(0.0, (self.rpm - rl) / (redline * 0.55)))
            antes = self.turbo
            self.turbo += (alvo - self.turbo) * min(1.0, dt * (1.6 if alvo > self.turbo else 5))
            if antes > 0.55 and acel < 0.1 and self.ao_soltar_turbo:
                self.ao_soltar_turbo(self, antes)
                self.turbo = 0.15

        # ------------------------------------------------ longitudinal forces
        aderencia = d["aderencia"] * (0.7 if self.fora else 1.0)
        if travado:
            vf = vl = 0.0
        elif not self.no_ar:
            topo = self.vmax * (0.72 if self.fora else 1.0)
            if acel > 0 and self.marcha >= 1:
                fator_marcha = (marchas[0] / marchas[self.marcha - 1]) ** 0.55
                frac = (self.rpm - rl) / (redline - rl)
                a = d["acel"] * self._torque(frac) * fator_marcha * max(0.0, 1 - (max(vf, 0) / topo) ** 2)
                if vf > topo:
                    a = -2.0
                vf += a * acel * dt
            if freio > 0:
                if vf > 0.8 and self.marcha >= 1:
                    vf = max(0.0, vf - 20 * freio * dt)
                else:
                    # reverse
                    self.marcha = 0
                    vf = max(-8.0, vf - 6 * freio * dt)
            elif self.marcha == 0:
                if vf < -0.3:
                    vf = min(0.0, vf + (12 * acel + 1.5) * dt)
                else:
                    self.marcha = 1
            # rolling resistance and drag
            arr = 0.5 + (2.2 if self.fora else 0.0) + 0.00035 * vf * vf
            if acel == 0 and freio == 0:
                arr += 1.2  # engine braking
            if self.freio_mao:
                arr += 5.0
            if abs(vf) < arr * dt:
                vf = 0.0
            else:
                vf -= math.copysign(arr * dt, vf)

            # lateral grip (the remainder becomes skidding): strong enough to hold
            # the line, even more while braking or off the throttle
            if self.freio_mao:
                g = aderencia * 0.3
            else:
                g = aderencia * (3.2 if freio > 0.05 else 2.5 if acel == 0 else 2.0)
            vl *= math.exp(-g * dt)

            # steering
            vel = abs(vf)
            taxa = 95 * d["direcao"] * min(1.0, vel / 5.0) / (1 + vel / 38.0)
            if self.freio_mao:
                taxa *= 1.45
            sentido = 1 if vf >= 0 else -1
            if freio > 0.05:
                taxa *= 1.2
            self.h += self.dir_in * taxa * dt * sentido
        else:
            self.h += self.dir_in * 20 * dt
            self.tempo_ar += dt

        h = math.radians(self.h)
        fx, fz = math.sin(h), math.cos(h)
        rx, rz = math.cos(h), -math.sin(h)
        self.vx = fx * vf + rx * vl
        self.vz = fz * vf + rz * vl
        self.vf, self.vl = vf, vl

        # ------------------------------------------------ position
        self.x += self.vx * dt
        self.z += self.vz * dt
        idx, lateral, chao, _ = p.consultar(self.x, self.z, idx)

        # tyre barrier
        lim = p.limite - 1.2
        if abs(lateral) > lim:
            sinal = 1 if lateral > 0 else -1
            excesso = abs(lateral) - lim
            nx, nz = p.dir[idx] * sinal
            self.x -= nx * excesso
            self.z -= nz * excesso
            vn = self.vx * nx + self.vz * nz
            if vn > 0:
                self.vx -= 1.5 * vn * nx
                self.vz -= 1.5 * vn * nz
                self.vx *= 0.75
                self.vz *= 0.75
                if vn > 4 and self.ao_bater:
                    self.ao_bater(self, vn)
            lateral = sinal * lim

        # trees and rocks: the car stops against them and spins
        if self.imune <= 0 and not travado and self.y - chao < 1.2:
            if self._bater_obstaculo(antes_x, antes_z):
                idx, lateral, chao, _ = p.consultar(self.x, self.z, idx)

        # vertical motion (jumps)
        y_prev = self.y
        y_pred = self.y + self.vy * dt
        if self.no_ar:
            self.vy -= GRAVIDADE * dt
            if y_pred <= chao:
                if self.vy < -5 and self.ao_pousar:
                    self.ao_pousar(self, -self.vy)
                self.y = chao
                self.vy = 0.0
                self.no_ar = False
                self.tempo_ar = 0.0
            else:
                self.y = y_pred
        else:
            if y_pred - chao > 0.12 and self.vy > 2.0:
                self.no_ar = True
                self.y = y_pred
                self.vy -= GRAVIDADE * dt
            else:
                self.y = chao
                self.vy = max(-15.0, min(15.0, (chao - y_prev) / dt))

        self.lateral = lateral
        self._contar_volta(idx, tempo_corrida)
        self.idx = idx
        self._atualizar_visual(dt)

    def _bater_obstaculo(self, ax, az):
        """Checks the path travelled this step against every solid object."""
        mx, mz = self.x - ax, self.z - az
        m2 = mx * mx + mz * mz
        for ox, oz, raio, _, _ in self.pista.obstaculos:
            if abs(ox - self.x) > 6 or abs(oz - self.z) > 6:
                continue
            alcance = raio + 1.05
            t = max(0.0, min(1.0, ((ox - ax) * mx + (oz - az) * mz) / m2)) if m2 > 1e-9 else 1.0
            px, pz = ax + mx * t, az + mz * t
            d = math.hypot(px - ox, pz - oz)
            if d >= alcance:
                continue
            forca = math.hypot(self.vx, self.vz)
            # natural bump (1.4.1): push the car out of the object, bounce the part of the
            # speed that points into it, keep most of the sliding part and add a small kick
            # to the open side. The heading never changes, so the screen does not spin.
            h = math.radians(self.h)
            rx, rz = math.cos(h), -math.sin(h)
            if d > 1e-3:
                nx, nz = (px - ox) / d, (pz - oz) / d
            else:
                nx, nz = rx, rz
            self.x, self.z = ox + nx * (alcance + 0.05), oz + nz * (alcance + 0.05)
            vn = self.vx * nx + self.vz * nz
            if vn < 0:
                self.vx -= (1 + 0.25) * vn * nx
                self.vz -= (1 + 0.25) * vn * nz
            lado = nx * rx + nz * rz                    # >0: the object is on the left of the car
            kick = min(3.0, 0.25 * forca) * (1 if lado >= 0 else -1)
            self.vx = self.vx * 0.8 + rx * kick
            self.vz = self.vz * 0.8 + rz * kick
            fx, fz = math.sin(h), math.cos(h)
            self.vf = max(-1.5, (self.vx * fx + self.vz * fz) * 0.7)
            self.vl = self.vx * rx + self.vz * rz
            self.vy = 0.0
            self.imune = 0.3
            if forca >= 3.0:
                self.aviso_batida = TEMPO_AVISO_BATIDA
                if self.ao_bater:
                    self.ao_bater(self, max(10.0, forca))
            return True
        return False

    def _girar(self, dt, tempo):
        self.giro = max(0.0, self.giro - dt)
        f = self.giro / TEMPO_GIRO
        self.h = self.h_final - self.giro_total * f * f      # slows down, ends aligned
        self.rpm += (self.d["rpm_marcha_lenta"] - self.rpm) * min(1.0, dt * 5)
        self.marcha = 1
        self.turbo = 0.0
        idx, lateral, chao, _ = self.pista.consultar(self.x, self.z, self.idx)
        self.y, self.no_ar = chao, False
        self.lateral = lateral
        self._contar_volta(idx, tempo)
        self.idx = idx
        if self.giro == 0:
            self.h = self.h_final
            self.imune = 1.6
        self._atualizar_visual(dt)

    def _contar_volta(self, novo, tempo):
        n = self.pista.n
        if not hasattr(self, "volta"):
            return
        if 0.4 * n < novo < 0.6 * n:
            self.passou_meio = True
        if self.idx > 0.85 * n and novo < 0.15 * n and self.passou_meio:
            self.passou_meio = False
            if self.volta >= 1:
                self.tempos_volta.append(tempo - self.inicio_volta)
            self.inicio_volta = tempo
            self.volta += 1
        elif self.idx < 0.15 * n and novo > 0.85 * n:
            # crossed the line in reverse
            self.volta -= 1
            self.passou_meio = True

    # ------------------------------------------------------------ visual
    def _altura(self, x, z):
        return self.pista.consultar(x, z, self.idx)[2]

    def _atualizar_visual(self, dt):
        self.raiz.position = Vec3(self.x, self.y, self.z)
        h = math.radians(self.h)
        fx, fz = math.sin(h), math.cos(h)
        rx, rz = math.cos(h), -math.sin(h)
        if not self.no_ar:
            yf = self._altura(self.x + fx * 1.4, self.z + fz * 1.4)
            yb = self._altura(self.x - fx * 1.4, self.z - fz * 1.4)
            yr = self._altura(self.x + rx * 0.9, self.z + rz * 0.9)
            yl = self._altura(self.x - rx * 0.9, self.z - rz * 0.9)
            alvo_p = -math.degrees(math.atan2(yf - yb, 2.8))
            alvo_r = -math.degrees(math.atan2(yr - yl, 1.8))
            k = min(1.0, dt * 12) if dt else 1.0
            self.inclinacao += (alvo_p - self.inclinacao) * k
            self.rolagem += (alvo_r - self.rolagem) * k
        else:
            self.inclinacao += (6 - self.inclinacao) * min(1.0, dt * 1.2)
        self.raiz.rotation = Vec3(self.inclinacao, self.h, self.rolagem)

        # the body sways with acceleration and cornering
        self.corpo.rotation_z = max(-6, min(6, -self.dir_in * abs(self.vf) * 0.12))
        self.corpo.rotation_x = -self.acel * 1.5 + self.freio * 2.0 if not self.no_ar else 0
        if self.fora and not self.no_ar and dt:
            self.corpo.y = 0.03 * math.sin(self.x * 3.1 + self.z * 2.7)
        else:
            self.corpo.y = 0
        for r in self.rodas:
            # capped per frame: faster than this the spokes alias and the wheel seems to shake
            passo = max(-17.0, min(17.0, self.vf * dt / r.raio * 57.3))
            r.giro.rotation_x = (r.giro.rotation_x + passo) % 360
            if r.dianteira:
                # the wheels follow the steering with a short delay and a smaller angle at
                # speed; applying the raw input made them jump and flicker in corners
                alvo = self.dir_in * 18 / (1 + abs(self.vf) / 45.0)
                r.angulo += (alvo - r.angulo) * (min(1.0, dt * 4) if dt else 1.0)
                r.giro_dir.rotation_y = r.angulo

    def destruir(self):
        if self.som:
            self.som.parar()
        destroy(self.raiz)


# ====================================================================== AI
class PilotoIA:
    def __init__(self, carro, habilidade, faixa):
        self.c = carro
        self.hab = habilidade
        self.faixa = faixa
        self.fase = random.uniform(0, 6.28)

    def controlar(self, dt, tempo):
        c = self.c
        p = c.pista
        v = max(abs(c.vf), 1.0)
        olhar = 3 + int(v * 0.45 / ESPACO)
        alvo = (c.idx + olhar) % p.n
        faixa = self.faixa + 1.5 * math.sin(tempo * 0.2 + self.fase)
        faixa = max(-p.meia + 2, min(p.meia - 2, faixa))
        # steer around rocks ahead
        for _, _, raio, i, d in p.obstaculos:
            frente = (i - c.idx) % p.n
            if frente < 6 + v * 1.1 / ESPACO and abs(faixa - d) < raio + 2.2:
                faixa = d - math.copysign(raio + 2.4, d)
        tx = p.p[alvo, 0] + p.dir[alvo, 0] * faixa
        tz = p.p[alvo, 1] + p.dir[alvo, 1] * faixa
        ang = math.degrees(math.atan2(tx - c.x, tz - c.z))
        diff = (ang - c.h + 180) % 360 - 180
        c.dir_in = max(-1.0, min(1.0, diff / 22.0))

        # safe speed, looking at the bends ahead
        janela = np.arange(c.idx + 2, c.idx + 2 + int(10 + v * 1.2 / ESPACO)) % p.n
        curv = float(p.curvatura[janela].max())
        a_lat = 6.5 + c.d["aderencia"] * 0.9
        v_seg = math.sqrt(a_lat / max(curv, 1e-4)) * self.hab
        v_seg = min(v_seg, c.vmax * self.hab)
        if abs(diff) > 50:
            v_seg = min(v_seg, 8.0)
        if c.vf > v_seg + 1.5:
            c.acel, c.freio = 0.0, min(1.0, (c.vf - v_seg) / 6)
        else:
            c.acel, c.freio = 1.0 if c.vf < v_seg else 0.4, 0.0
        c.freio_mao = False

        # unstick if trapped
        if c.vf < 1.0:
            c.parado += dt
            if c.parado > 3.0:
                c.voltar_para_pista()
                c.parado = 0.0
        else:
            c.parado = 0.0
