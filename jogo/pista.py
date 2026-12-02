"""Track generation: layout, terrain, 3D mesh, scenery and queries."""

import math
import random

import numpy as np
from ursina import Entity, Mesh, Vec3, color, Cylinder, Cone, destroy, Texture
from ursina.shaders import unlit_shader

from .dados import ORDEM_PISTAS, PISTAS
from . import props
from .obstaculos import obstaculos, ARVORE

def _textura(caminho):
    """Loads a road texture (jogo/texturas/*.png) with repeat wrapping."""
    from PIL import Image
    import pathlib
    t = Texture(Image.open(pathlib.Path(__file__).resolve().parent.parent / caminho).convert("RGB"))
    t.filtering = "mipmap"
    t.repeat = True
    return t


ESPACO = 2.0        # metres between track samples
BARRANCO = 11.0     # width of the off-track area up to the barrier


def _catmull_rom_fechada(pontos, passos=40):
    p = np.array(pontos, dtype=float)
    n = len(p)
    saida = []
    for i in range(n):
        p0, p1, p2, p3 = p[i - 1], p[i], p[(i + 1) % n], p[(i + 2) % n]
        for t in np.linspace(0, 1, passos, endpoint=False):
            t2, t3 = t * t, t * t * t
            saida.append(0.5 * ((2 * p1) + (-p0 + p2) * t +
                                (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 +
                                (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    return np.array(saida)


def _reamostrar(denso, espaco):
    seg = np.linalg.norm(np.diff(np.vstack([denso, denso[:1]]), axis=0), axis=1)
    acum = np.concatenate([[0], np.cumsum(seg)])
    total = acum[-1]
    n = int(total // espaco)
    alvos = np.linspace(0, total, n, endpoint=False)
    fechado = np.vstack([denso, denso[:1]])
    x = np.interp(alvos, acum, fechado[:, 0])
    z = np.interp(alvos, acum, fechado[:, 1])
    return np.stack([x, z], axis=1), total


class Pista:
    def __init__(self, dados, semente=42):
        self.dados = dados
        self.meia = dados["largura"] / 2.0
        self.limite = self.meia + BARRANCO
        denso = _catmull_rom_fechada(dados["pontos"])
        self.p, self.comprimento = _reamostrar(denso, ESPACO)
        self.n = len(self.p)

        # direction and (right) normal of each sample
        prox = np.roll(self.p, -1, axis=0)
        ant = np.roll(self.p, 1, axis=0)
        t = prox - ant
        t /= np.linalg.norm(t, axis=1)[:, None]
        self.t = t
        self.dir = np.stack([t[:, 1], -t[:, 0]], axis=1)

        # curvature (rad/m) so the AI can choose its cornering speed
        ang = np.arctan2(t[:, 0], t[:, 1])
        d = np.diff(np.concatenate([ang, ang[:1]]))
        d = (d + np.pi) % (2 * np.pi) - np.pi
        self.curvatura = np.abs(d) / ESPACO
        # smooth
        k = np.ones(7) / 7
        self.curvatura = np.convolve(np.concatenate([self.curvatura[-3:], self.curvatura, self.curvatura[:3]]), k, "valid")

        # terrain height
        u = np.arange(self.n) / self.n
        s = u * self.comprimento
        y = np.zeros(self.n)
        for amp, ondas, fase in dados["relevo"]:
            y += amp * np.sin(2 * np.pi * ondas * u + fase)
        for pos, alt, larg in dados["saltos"]:
            dist = (s - pos * self.comprimento + self.comprimento / 2) % self.comprimento - self.comprimento / 2
            # ramp: rises slowly and drops suddenly -> the car takes off
            rampa = np.where(dist < 0, np.exp(-(dist / larg) ** 2), np.exp(-(dist / (larg * 0.25)) ** 2))
            y += alt * rampa
        # flat start area
        dist0 = np.minimum(s, self.comprimento - s)
        plano = np.clip((dist0 - 20) / 40, 0, 1)
        y0 = y[0]
        y = y0 + (y - y0) * plano
        self.y = y - y.min() + 0.05

        self.rng = random.Random(semente)
        self.raiz = Entity()
        self._construir_malha()
        self._construir_cerca()
        self._construir_largada()
        self._construir_cenario()
        self._construir_obstaculos()

    # ------------------------------------------------------------ queries
    def ponto(self, i):
        i %= self.n
        return Vec3(self.p[i, 0], self.y[i], self.p[i, 1])

    def direcao_graus(self, i):
        t = self.t[i % self.n]
        return math.degrees(math.atan2(t[0], t[1]))

    def altura_lateral(self, yc, d):
        ad = abs(d)
        if ad <= self.meia:
            return yc
        f = min(1.0, (ad - self.meia) / BARRANCO)
        return yc * (1 - f)

    def consultar(self, x, z, dica):
        """Returns (index, lateral offset, ground height, fraction within segment)."""
        janela = np.arange(dica - 30, dica + 31) % self.n
        pts = self.p[janela]
        d2 = (pts[:, 0] - x) ** 2 + (pts[:, 1] - z) ** 2
        i = int(janela[int(np.argmin(d2))])
        return self._projetar(i, x, z)

    def consultar_global(self, x, z):
        d2 = (self.p[:, 0] - x) ** 2 + (self.p[:, 1] - z) ** 2
        return self._projetar(int(np.argmin(d2)), x, z)

    def _projetar(self, i, x, z):
        # pick segment (i-1,i) or (i,i+1) containing the projection
        rel = np.array([x - self.p[i, 0], z - self.p[i, 1]])
        ao_longo = float(rel @ self.t[i])
        if ao_longo < 0:
            i = (i - 1) % self.n
            rel = np.array([x - self.p[i, 0], z - self.p[i, 1]])
            ao_longo = float(rel @ self.t[i])
        frac = max(0.0, min(1.0, ao_longo / ESPACO))
        j = (i + 1) % self.n
        lateral = float(rel @ self.dir[i])
        yc = self.y[i] * (1 - frac) + self.y[j] * frac
        return i, lateral, self.altura_lateral(yc, lateral), frac

    # ------------------------------------------------------------ mesh
    def _construir_malha(self):
        d = self.dados
        m = self.meia
        W = self.limite
        cortes = [-W, -m, -m + 0.9, m - 0.9, m, W]
        verts, tris, cores, normais = [], [], [], []
        rng = np.random.default_rng(3)

        rv, rt, rc, rn, ru = [], [], [], [], []      # road surface: textured mesh (jogo/texturas)

        def quad(a, b, c, e, cor, road=False, uv=None):
            if road:
                verts_, tris_, cores_, normais_ = rv, rt, rc, rn
            else:
                verts_, tris_, cores_, normais_ = verts, tris, cores, normais
            base = len(verts_)
            verts_.extend([a, b, c, e])
            n = np.cross(np.array(c) - np.array(a), np.array(b) - np.array(a))
            n = n / (np.linalg.norm(n) or 1)
            if n[1] < 0:
                n = -n
            normais_.extend([tuple(n)] * 4)
            cores_.extend([cor] * 4)
            tris_.extend([base, base + 1, base + 2, base, base + 2, base + 3])
            if road:
                ru.extend(uv)

        def vert(i, off):
            i %= self.n
            x = self.p[i, 0] + self.dir[i, 0] * off
            z = self.p[i, 1] + self.dir[i, 1] * off
            return (float(x), float(self.altura_lateral(self.y[i], off)), float(z))

        for i in range(self.n):
            for k in range(len(cortes) - 1):
                o1, o2 = cortes[k], cortes[k + 1]
                a, b = vert(i, o1), vert(i + 1, o1)
                c, e = vert(i + 1, o2), vert(i, o2)
                var = float(rng.uniform(-0.05, 0.05))
                if k in (0, 4):
                    cor = d["cor_barranco"].tint(var)
                elif k in (1, 3):
                    cor = color.rgb32(200, 40, 35) if (i // 2) % 2 == 0 else color.rgb32(240, 240, 240)
                else:
                    # road: white-ish tint over the texture; 1 texture tile = 6 m across, 6 m along
                    cor = color.rgb32(*[int(235 + 200 * var)] * 3)
                    v0, v1 = i * ESPACO / 6, (i + 1) * ESPACO / 6
                    quad(a, e, c, b, cor, True, [(o1 / 6, v0), (o2 / 6, v0), (o2 / 6, v1), (o1 / 6, v1)])
                    continue
                quad(a, e, c, b, cor)
        malha = Mesh(vertices=verts, triangles=tris, colors=cores, normals=normais)
        self.chao_pista = Entity(parent=self.raiz, model=malha, double_sided=True)
        tex = d.get("textura")
        malha_r = Mesh(vertices=rv, triangles=rt, colors=rc, normals=rn, uvs=ru)
        self.superficie = Entity(parent=self.raiz, model=malha_r, double_sided=True,
                                 texture=_textura(tex) if tex else None)

        self.chao = Entity(parent=self.raiz, model=self._malha_chao(d["cor_chao"]), y=-0.03,
                           double_sided=True)

    def _malha_chao(self, cor, tamanho=1800, ladrilho=30):
        """Tiled ground with slight colour variation (looks like natural terrain)."""
        cx, cz = self.p.mean(axis=0)
        n = int(tamanho // ladrilho)
        rng = np.random.default_rng(9)
        verts, tris, cores = [], [], []
        x0, z0 = cx - tamanho / 2, cz - tamanho / 2
        for i in range(n):
            for j in range(n):
                x, z = x0 + i * ladrilho, z0 + j * ladrilho
                b = len(verts)
                verts += [(x, 0, z), (x, 0, z + ladrilho), (x + ladrilho, 0, z + ladrilho), (x + ladrilho, 0, z)]
                c = cor.tint(float(rng.uniform(-0.06, 0.06)))
                cores += [c] * 4
                tris += [b, b + 1, b + 2, b, b + 2, b + 3]
        return Mesh(vertices=verts, triangles=tris, colors=cores)

    def _construir_cerca(self):
        cerca = Entity(parent=self.raiz)
        pneu = Cylinder(resolution=10, radius=0.45, height=0.35)
        for i in range(0, self.n, 3):
            for lado in (-1, 1):
                off = lado * (self.limite - 0.4)
                x = self.p[i, 0] + self.dir[i, 0] * off
                z = self.p[i, 1] + self.dir[i, 1] * off
                for h in range(2):
                    Entity(parent=cerca, model=pneu, position=(x, h * 0.36, z),
                           color=color.rgb32(25, 25, 25) if h == 0 else color.rgb32(230, 230, 230))
        cerca.combine()
        self.cerca = cerca

    def _construir_largada(self):
        larg = Entity(parent=self.raiz)
        y = self.y[0] + 0.03
        cx, cz = self.p[0]
        dx, dz = self.dir[0]
        tx, tz = self.t[0]
        quad = 1.0
        nq = int(self.dados["largura"] / quad)
        for a in range(nq):
            for b in range(2):
                off = -self.meia + (a + 0.5) * quad
                al = (b - 0.5) * quad
                Entity(parent=larg, model="cube",
                       position=(cx + dx * off + tx * al, y, cz + dz * off + tz * al),
                       rotation_y=self.direcao_graus(0), scale=(quad, 0.02, quad),
                       color=color.white if (a + b) % 2 == 0 else color.black)
        # gantry
        for lado in (-1, 1):
            off = lado * (self.meia + 1.2)
            Entity(parent=larg, model="cube", position=(cx + dx * off, y + 3, cz + dz * off),
                   scale=(0.6, 6, 0.6), color=color.rgb32(40, 40, 40))
        Entity(parent=larg, model="cube", position=(cx, y + 6.2, cz),
               rotation_y=self.direcao_graus(0),
               scale=(self.dados["largura"] + 3, 1.2, 0.3), color=color.rgb32(220, 30, 30))
        larg.combine()

    # ------------------------------------------------------------ scenery
    def _lugar_livre(self, x, z, folga):
        d2 = (self.p[:, 0] - x) ** 2 + (self.p[:, 1] - z) ** 2
        return d2.min() > (self.limite + folga) ** 2

    def _posicoes(self, qtd, folga, alcance):
        pos = []
        tent = 0
        xmin, zmin = self.p.min(axis=0) - alcance
        xmax, zmax = self.p.max(axis=0) + alcance
        while len(pos) < qtd and tent < qtd * 30:
            tent += 1
            x = self.rng.uniform(xmin, xmax)
            z = self.rng.uniform(zmin, zmax)
            if self._lugar_livre(x, z, folga):
                pos.append((x, z))
        return pos

    def _construir_cenario(self):
        tipo = self.dados["decoracao"]
        cen = Entity(parent=self.raiz)
        r = self.rng
        if tipo == "deserto":
            tronco = Cylinder(resolution=8, radius=0.35, height=1)
            for x, z in self._posicoes(140, 3, 90):
                h = r.uniform(2, 4.5)
                verde = color.rgb32(60, 120, 60).tint(r.uniform(-0.1, 0.1))
                Entity(parent=cen, model=tronco, position=(x, 0, z), scale=(1, h, 1), color=verde)
                for lado in (-1, 1):
                    if r.random() < 0.7:
                        ah = r.uniform(0.4, 0.7) * h
                        Entity(parent=cen, model="cube", position=(x + lado * 0.6, ah, z),
                               scale=(0.9, 0.4, 0.4), color=verde)
                        Entity(parent=cen, model=tronco, position=(x + lado * 1.0, ah, z),
                               scale=(0.8, r.uniform(0.8, 1.5), 0.8), color=verde)
            for x, z in self._posicoes(90, 2, 120):
                s = r.uniform(1, 5)
                Entity(parent=cen, model="sphere", position=(x, 0, z),
                       scale=(s * 1.4, s * 0.7, s), rotation_y=r.uniform(0, 360),
                       color=color.rgb32(170, 130, 90).tint(r.uniform(-0.1, 0.05)))
        elif tipo == "floresta":
            tronco = Cylinder(resolution=6, radius=0.3, height=1)
            copa = Cone(resolution=8, radius=1, height=1)
            for x, z in self._posicoes(320, 2, 80):
                h = r.uniform(5, 11)
                Entity(parent=cen, model=tronco, position=(x, 0, z), scale=(1, h * 0.4, 1),
                       color=color.rgb32(90, 60, 35))
                verde = color.rgb32(30, 95, 40).tint(r.uniform(-0.08, 0.1))
                for k in range(3):
                    Entity(parent=cen, model=copa, position=(x, h * (0.3 + 0.2 * k), z),
                           scale=(h * (0.35 - 0.08 * k), h * 0.35, h * (0.35 - 0.08 * k)), color=verde)
            for x, z in self._posicoes(120, 1, 60):
                s = r.uniform(0.8, 2.2)
                Entity(parent=cen, model="sphere", position=(x, 0.2, z), scale=(s * 1.3, s, s * 1.3),
                       color=color.rgb32(50, 110, 45).tint(r.uniform(-0.1, 0.1)))
        elif tipo == "cidade":
            self._cenario_cidade(cen, r)
        elif tipo == "apocalipse":
            self._cenario_apocalipse(cen, r)
        else:  # canyon
            for x, z in self._posicoes(70, 6, 140):
                h = r.uniform(12, 45)
                w = r.uniform(8, 22)
                Entity(parent=cen, model="cube", position=(x, h / 2, z), scale=(w, h, w * r.uniform(0.6, 1.4)),
                       rotation_y=r.uniform(0, 90), color=color.rgb32(165, 75, 45).tint(r.uniform(-0.12, 0.05)))
                Entity(parent=cen, model="cube", position=(x, h + 0.8, z), scale=(w * 1.1, 1.6, w * 1.1),
                       rotation_y=r.uniform(0, 90), color=color.rgb32(190, 110, 70))
            for x, z in self._posicoes(110, 2, 90):
                s = r.uniform(1, 4)
                Entity(parent=cen, model="sphere", position=(x, 0, z), scale=(s * 1.3, s * 0.8, s),
                       color=color.rgb32(140, 70, 45).tint(r.uniform(-0.1, 0.05)))
        cen.combine()
        self.cenario = cen
        self._fechar_luzes(getattr(self, "_lista_luzes", []))


    # ------------------------------------------------------------ night city and ruins (1.5.0)
    # Everything that glows (windows, neon, fires, lamp heads) is collected as quads in a list and drawn
    # as ONE unlit mesh: thousands of Entities would take half a minute to build.
    @staticmethod
    def _luz(luzes, centro, tan, alto, cor):
        """A glowing quad: centre (x,y,z), tangent half-extent (x,z), half height, colour."""
        luzes.append((centro, tan, alto, cor))

    def _fechar_luzes(self, luzes):
        verts, tris, cores = [], [], []
        for (cx, cy, cz), (tx, tz), hh, cor in luzes:
            b = len(verts)
            verts += [(cx - tx, cy - hh, cz - tz), (cx + tx, cy - hh, cz + tz),
                      (cx + tx, cy + hh, cz + tz), (cx - tx, cy + hh, cz - tz)]
            cores += [cor] * 4
            tris += [b, b + 1, b + 2, b, b + 2, b + 3]
        if not verts:
            return
        self.luzes = Entity(parent=self.raiz, model=Mesh(vertices=verts, triangles=tris, colors=cores),
                            double_sided=True, shader=unlit_shader)

    def _predio(self, cen, luzes, r, x, z, w, p, h, cor, ruina=False):
        """One block: a box, a roof cap and a grid of window quads (lit ones go to `luzes`)."""
        giro = r.uniform(-12, 12) if not ruina else r.uniform(0, 90)
        hh = h if not ruina else h * r.uniform(0.35, 1.0)
        Entity(parent=cen, model="cube", position=(x, hh / 2, z), scale=(w, hh, p), rotation_y=giro, color=cor)
        Entity(parent=cen, model="cube", position=(x, hh + 0.6, z), scale=(w * 1.03, 1.2, p * 1.03), rotation_y=giro,
               color=cor.tint(-0.25))
        if ruina:                                               # broken top: leaning slabs
            for _ in range(3):
                Entity(parent=cen, model="cube", position=(x + r.uniform(-w / 3, w / 3), hh + r.uniform(0.4, 2.4),
                                                           z + r.uniform(-p / 3, p / 3)),
                       scale=(r.uniform(2, w / 2), r.uniform(1, 4), r.uniform(2, p / 2)),
                       rotation=(r.uniform(-25, 25), r.uniform(0, 90), r.uniform(-25, 25)), color=cor.tint(-0.1))
        c, s_ = math.cos(math.radians(giro)), math.sin(math.radians(giro))
        for fx, fz, ancho in ((0, 1, w), (0, -1, w), (1, 0, p), (-1, 0, p)):
            colunas = max(1, int(ancho // 3.2))
            andares = max(1, int((hh - 3) // 3.4))
            for a in range(andares):
                for b in range(colunas):
                    if r.random() < (0.45 if not ruina else 0.9):
                        continue
                    u = (b + 0.5) / colunas * ancho - ancho / 2
                    lx = fx * (w / 2 + 0.08) if fx else u
                    lz = fz * (p / 2 + 0.08) if fz else u
                    # model (lx, lz) rotated by the building's yaw (Ursina rotation_y is clockwise seen from above)
                    wx, wz = x + lx * c + lz * s_, z - lx * s_ + lz * c
                    tan = (0.7 * (c if fz else s_), 0.7 * (-s_ if fz else c))
                    q = r.random()
                    cor_j = (color.rgb32(255, 214, 120) if q < 0.6 else
                             color.rgb32(150, 205, 255) if q < 0.85 else color.rgb32(255, 120, 190))
                    if ruina:
                        cor_j = color.rgb32(255, 150, 60)
                    self._luz(luzes, (wx, 2.2 + a * 3.4, wz), tan, 0.7, cor_j)

    def _cenario_cidade(self, cen, r):
        luzes = []
        cores = [color.rgb32(46, 50, 66), color.rgb32(58, 52, 72), color.rgb32(40, 56, 70), color.rgb32(66, 60, 62)]
        for x, z in self._posicoes(150, 5, 120):
            w, p = r.uniform(14, 30), r.uniform(14, 30)
            self._predio(cen, luzes, r, x, z, w, p, r.uniform(18, 70), r.choice(cores).tint(r.uniform(-0.08, 0.1)))
        for x, z in self._posicoes(40, 60, 260):                # far towers: the skyline
            w, p, h = r.uniform(24, 40), r.uniform(24, 40), r.uniform(90, 170)
            self._predio(cen, luzes, r, x, z, w, p, h, r.choice(cores))
        neon = [color.rgb32(255, 60, 160), color.rgb32(60, 220, 255), color.rgb32(255, 200, 60), color.rgb32(120, 255, 120)]
        for i in range(0, self.n, 22):                          # neon signs along the road
            lado = 1 if (i // 22) % 2 else -1
            off = lado * (self.limite + 2.5)
            x, z = self.p[i, 0] + self.dir[i, 0] * off, self.p[i, 1] + self.dir[i, 1] * off
            tx, tz = self.t[i]
            self._luz(luzes, (x, 6.5, z), (tx * 3.2, tz * 3.2), 1.3, r.choice(neon))
            Entity(parent=cen, model="cube", position=(x, 3.2, z), scale=(0.4, 6.4, 0.4), color=color.rgb32(30, 30, 34))
        self._lista_luzes = luzes

    def _cenario_apocalipse(self, cen, r):
        luzes = []
        cores = [color.rgb32(92, 84, 80), color.rgb32(110, 96, 84), color.rgb32(78, 74, 76), color.rgb32(104, 80, 68)]
        for x, z in self._posicoes(120, 5, 120):
            w, p = r.uniform(12, 28), r.uniform(12, 28)
            self._predio(cen, luzes, r, x, z, w, p, r.uniform(14, 60), r.choice(cores).tint(r.uniform(-0.1, 0.05)), True)
        tronco = Cylinder(resolution=5, radius=0.3, height=1)
        for x, z in self._posicoes(90, 2, 100):                 # dead trees
            h = r.uniform(3, 8)
            Entity(parent=cen, model=tronco, position=(x, 0, z), scale=(1, h, 1), color=color.rgb32(40, 32, 28))
            for k in range(3):
                Entity(parent=cen, model=tronco, position=(x, h * (0.5 + 0.15 * k), z),
                       rotation=(r.uniform(35, 70), r.uniform(0, 360), 0), scale=(0.5, h * 0.4, 0.5), color=color.rgb32(44, 36, 30))
        for x, z in self._posicoes(40, 2, 100):                 # wrecked cars
            g = r.uniform(0, 360)
            Entity(parent=cen, model="cube", position=(x, 0.6, z), rotation=(r.uniform(-8, 8), g, r.uniform(-12, 12)),
                   scale=(1.8, 0.9, 4.2), color=color.rgb32(110, 54, 30).tint(r.uniform(-0.15, 0.05)))
            Entity(parent=cen, model="cube", position=(x, 1.2, z), rotation_y=g, scale=(1.6, 0.6, 2.0), color=color.rgb32(60, 50, 46))
        for x, z in self._posicoes(80, 1, 90):                  # rubble
            s_ = r.uniform(1, 4)
            Entity(parent=cen, model="sphere", position=(x, 0, z), scale=(s_ * 1.5, s_ * 0.7, s_),
                   rotation_y=r.uniform(0, 360), color=color.rgb32(96, 84, 76).tint(r.uniform(-0.1, 0.05)))
        for x, z in self._posicoes(14, 40, 230):                # distant fires
            for ang in (0, 1):
                self._luz(luzes, (x, 5, z), (3.5 * math.cos(ang * 1.57), 3.5 * math.sin(ang * 1.57)), 5, color.rgb32(255, 120, 30))
        self._lista_luzes = luzes


    # ------------------------------------------------------------ solid objects
    def _construir_obstaculos(self):
        """Places the trees and rocks that cars can hit; self.obstaculos holds
        (x, z, radius, lap index, lateral position) for the physics."""
        indice = next(i for i, k in enumerate(ORDEM_PISTAS) if PISTAS[k] is self.dados)
        tipo_cen = self.dados["decoracao"]
        grupo = Entity(parent=self.raiz)
        r = random.Random(100 + indice)
        cactos, rochas = props.nomes("cacto"), props.nomes("rocha")
        self.obstaculos = []
        cabeca = []                                             # lamp heads (glowing quads)
        for u, lat, tipo in obstaculos(indice, [s[0] for s in self.dados["saltos"]]):
            i = int(u * self.n) % self.n
            d = lat * self.meia
            if abs(lat) > 1:
                d = (1 if lat > 0 else -1) * min(self.limite - 2.5, abs(d) + 0.8)
            x = float(self.p[i, 0] + self.dir[i, 0] * d)
            z = float(self.p[i, 1] + self.dir[i, 1] * d)
            # never let a roadside object land on another stretch of the road
            if abs(lat) > 1 and ((self.p[:, 0] - x) ** 2 + (self.p[:, 1] - z) ** 2).min() < (self.meia + 0.8) ** 2:
                continue
            y = float(self.altura_lateral(self.y[i], d))
            giro = r.uniform(0, 360)
            if tipo == ARVORE:
                if tipo_cen in ("cidade", "apocalipse"):        # lamp post / dead trunk (cylinder + head)
                    raio = 0.45
                    alto = 5.5 if tipo_cen == "cidade" else r.uniform(2.5, 4.5)
                    Entity(parent=grupo, model="cube", position=(x, alto / 2 + y, z), scale=(0.28, alto, 0.28),
                           color=color.rgb32(34, 34, 38) if tipo_cen == "cidade" else color.rgb32(42, 34, 30))
                    if tipo_cen == "cidade":
                        cabeca.append(((x, y + alto + 0.1, z), (0.5, 0.0), 0.25, color.rgb32(255, 226, 150)))
                elif tipo_cen == "floresta":                    # maple
                    esc = r.uniform(0.8, 1.15)
                    raio = 0.55
                    props.colocar(grupo, "arvore0", (x, y, z), esc, giro)
                else:                                           # cactus
                    esc = r.uniform(0.85, 1.2)
                    raio = 0.65
                    props.colocar(grupo, r.choice(cactos), (x, y, z), esc, giro)
            else:
                esc = r.uniform(0.5, 0.75)
                raio = 0.55 + 1.0 * esc
                if tipo_cen == "cidade":                        # concrete block
                    Entity(parent=grupo, model="cube", position=(x, y + 0.45, z), rotation_y=giro,
                           scale=(1.5 * esc + 0.5, 0.9, 1.5 * esc + 0.5), color=color.rgb32(120, 120, 128))
                else:
                    props.colocar(grupo, r.choice(rochas), (x, y - 0.1, z), esc, giro)
            self.obstaculos.append((x, z, raio, i, d))
        grupo.combine()
        if cabeca:
            self._lista_luzes = cabeca
            self._fechar_luzes(cabeca)

    def destruir(self):
        destroy(self.raiz)
