"""Hand-structured low-poly cars for the console and Android versions.

Every car is built from clean cross-sections, so each panel is one flat, solid
colour and the parts can be painted in a fixed order without sorting errors.
Units are metres: x to the right, y up, z forward.

modelo(nome) -> (vertices, groups); groups is a list of 7 lists of faces
(indices, rgb): wheels 0..3, body, cabin, extras.
"""
import numpy as np

GRUPOS = ("roda0", "roda1", "roda2", "roda3", "corpo", "cabine", "extra")

PRETO, PNEU, VIDRO, REFLEXO = (34, 34, 38), (28, 28, 30), (44, 66, 92), (96, 138, 176)
LANTERNA, FAROL, PLACA = (222, 36, 30), (255, 236, 160), (232, 232, 224)

import os
SIMPLES = os.environ.get("BAJA_SIMPLE") == "1"     # N64: no door seams / handles / roundel / hood strips / lamp surrounds
RODA_ESC, RODA_FORA = (float(v) for v in os.environ.get("BAJA_RODA", "0.8,.04").split(","))   # wheel size factor, outer face offset past the body

# corpo: (z, half width, bottom, belt line)     cabine: (z, half width at base, at roof, roof height)
CARROS = {
    "gaviao": dict(
        tinta=(36, 92, 168), faixa=(214, 218, 226), baixo=(22, 48, 92),
        corpo=[(-1.75, .70, .38, .72), (-1.45, .80, .28, .78), (-.75, .82, .26, .80), (.20, .80, .26, .80),
               (.95, .82, .26, .76), (1.50, .78, .28, .68), (1.75, .66, .36, .58)],
        cabine=[(-1.12, .74, .60, .00), (-.66, .74, .60, .46), (.22, .74, .60, .46), (.76, .74, .60, .00)],
        roda=(.32, 1.12, -1.12), asa=None),
    "touro": dict(
        tinta=(214, 108, 30), faixa=(248, 228, 180), baixo=(120, 56, 18),
        corpo=[(-2.20, .76, .40, .80), (-1.85, .86, .28, .84), (-1.10, .88, .26, .84), (.10, .85, .26, .80),
               (1.20, .87, .26, .76), (1.90, .84, .28, .70), (2.20, .74, .36, .60)],
        cabine=[(-1.90, .80, .62, .00), (-.65, .78, .64, .44), (.20, .78, .64, .44), (.82, .78, .62, .00)],
        roda=(.34, 1.42, -1.38), asa=None),
    "vespa": dict(
        tinta=(110, 168, 76), faixa=(236, 188, 62), baixo=(60, 96, 44),
        corpo=[(-1.60, .62, .40, .70), (-1.30, .76, .28, .80), (-.70, .78, .26, .82), (.20, .74, .26, .80),
               (.95, .74, .26, .74), (1.35, .68, .28, .66), (1.60, .52, .36, .54)],
        cabine=[(-1.18, .70, .52, .00), (-.84, .70, .56, .38), (-.30, .70, .58, .54), (.24, .68, .54, .46),
                (.66, .68, .54, .00)],
        roda=(.31, 1.00, -1.02), asa=None),
    "lobo": dict(
        tinta=(238, 238, 242), faixa=(218, 28, 30), baixo=(188, 28, 32),
        corpo=[(-2.00, .74, .40, .82), (-1.70, .85, .28, .86), (-1.00, .88, .26, .86), (.10, .84, .26, .82),
               (1.15, .88, .26, .76), (1.75, .84, .28, .68), (2.00, .72, .36, .56)],
        cabine=[(-1.28, .78, .64, .00), (-.78, .78, .66, .48), (.28, .78, .66, .48), (.90, .78, .64, .00)],
        roda=(.34, 1.28, -1.26), asa=(-1.80, .86, 1.17)),
}


def _mix(a, b, t=.5):
    return tuple(round(x * (1 - t) + y * t, 3) for x, y in zip(a, b))


def _amostra(linhas, n):
    """Resamples a list of cross-sections to n rows (linear)."""
    if len(linhas) == n:
        return [tuple(l) for l in linhas]
    out = []
    for i in range(n):
        f = i * (len(linhas) - 1) / (n - 1); j = min(int(f), len(linhas) - 2)
        out.append(_mix(linhas[j], linhas[j + 1], f - j))
    return out


# 1.5.0 hybrids, same recipe as jogo/modelos (ferramentas/hibridos.py): Falcao = Gaviao + Lobo, Onca = Touro + Vespa
CARROS["falcao"] = dict(
    tinta=(20, 110, 120), faixa=(235, 140, 30), baixo=(10, 62, 68),
    corpo=[_mix(a, b) for a, b in zip(CARROS["gaviao"]["corpo"], CARROS["lobo"]["corpo"])],
    cabine=[_mix(a, b) for a, b in zip(CARROS["gaviao"]["cabine"], CARROS["lobo"]["cabine"])],
    roda=_mix(CARROS["gaviao"]["roda"], CARROS["lobo"]["roda"]), asa=CARROS["lobo"]["asa"])
# 1.7.0: Onca is a conventional SUV (long flat roof, upright tailgate, higher stance)
CARROS["onca"] = dict(
    tinta=(225, 160, 20), faixa=(34, 32, 30), baixo=(44, 42, 40),
    corpo=[(-1.95, .78, .46, .94), (-1.70, .86, .38, .98), (-1.10, .88, .36, .98), (.10, .86, .36, .96),
           (1.10, .87, .36, .92), (1.70, .83, .38, .84), (1.95, .72, .46, .74)],
    cabine=[(-1.94, .80, .74, .00), (-1.78, .80, .70, .60), (-.50, .80, .70, .62), (.35, .80, .70, .60),
            (.92, .80, .70, .00)],
    roda=(.39, 1.24, -1.22), asa=None)


class _Malha:
    def __init__(self):
        self.v, self.g = [], [[] for _ in GRUPOS]

    def face(self, grupo, pontos, cor, fora):
        """Adds a polygon of 3 or 4 corners, wound so that its normal follows `fora`."""
        p = np.array(pontos, float)
        n = np.cross(p[1] - p[0], p[2] - p[0]) + np.cross(p[2] - p[0], p[-1] - p[0])
        if n @ np.array(fora, float) < 0:
            p = p[::-1]
        base = len(self.v)
        for q in p:
            self.v.append(tuple(np.round(q, 3)))
        self.g[grupo].append((list(range(base, base + len(p))), tuple(cor)))

    def caixa(self, grupo, x0, x1, y0, y1, z0, z1, cor):
        c = np.array([(x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2])
        for eixo, lim in ((0, (x0, x1)), (1, (y0, y1)), (2, (z0, z1))):
            for val in lim:
                o = [a for a in range(3) if a != eixo]
                r = [(x0, x1), (y0, y1), (z0, z1)]
                pts = []
                for a, b in ((0, 0), (1, 0), (1, 1), (0, 1)):
                    q = [0, 0, 0]
                    q[eixo], q[o[0]], q[o[1]] = val, r[o[0]][a], r[o[1]][b]
                    pts.append(q)
                f = np.zeros(3); f[eixo] = val - c[eixo]
                self.face(grupo, pts, cor, f)


def _suavizar(linhas, n):
    """Catmull-Rom refinement of a list of cross-sections: n sub-steps between neighbours."""
    L = [np.array(l, float) for l in linhas]
    P = [L[0]] + L + [L[-1]]
    saida = []
    for i in range(len(L) - 1):
        p0, p1, p2, p3 = P[i], P[i + 1], P[i + 2], P[i + 3]
        for j in range(n):
            t = j / n
            saida.append((i, 0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                                    + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3)))
    saida.append((len(L) - 2, L[-1]))
    return saida


def modelo(nome, hd=False):
    """hd=True: Android 1.3.0 mesh, 3x more cross-sections, rounder body and 24-sided wheels."""
    d, m = CARROS[nome], _Malha()
    tinta, faixa, baixo = d["tinta"], d["faixa"], d["baixo"]

    def perfil(s):
        z, w, yb, yc = s
        meio = yb + .45 * (yc - yb)
        if hd:
            meia = [(w * .90, yb), (w * .97, yb + .20 * (yc - yb)), (w, meio), (w * .985, meio + .30 * (yc - meio)),
                    (w * .93, yc), (w * .60, yc + .015), (w * .26, yc + .03)]
        else:
            meia = [(w * .90, yb), (w, meio), (w * .93, yc), (w * .26, yc + .03)]
        return [(x, y, z) for x, y in meia] + [(-x, y, z) for x, y in meia[::-1]]

    if hd:
        cores = [baixo, baixo, tinta, tinta, tinta, tinta, faixa, tinta, tinta, tinta, tinta, baixo, baixo]
        cima = (4, 5, 6, 7, 8)
        secs_hd = [tuple(v) for _, v in _suavizar(d["corpo"], 4)]
    else:
        cores = [baixo, tinta, tinta, faixa, tinta, tinta, baixo]
        cima = (2, 3, 4)
        secs_hd = d["corpo"]
    secs = d["corpo"]
    for a, b in zip(secs_hd, secs_hd[1:]):
        pa, pb = perfil(a), perfil(b)
        for i in range(len(cores)):
            q = [pa[i], pa[i + 1], pb[i + 1], pb[i]]
            c = np.mean(q, axis=0)
            fora = (c[0], 1.0 if i in cima else c[1] - .5, 0)
            if i not in cima:
                fora = (c[0], 0, 0)
            m.face(4, q, cores[i], fora)
    for s, sentido, luz in ((secs[0], -1, LANTERNA), (secs[-1], 1, FAROL)):
        z, w, yb, yc = s
        meio = yb + .45 * (yc - yb)
        m.face(4, [(-w * .9, yb, z), (w * .9, yb, z), (w, meio, z), (-w, meio, z)], PRETO, (0, 0, sentido))
        cortes = (-1, -.58, -.30, .30, .58, 1)
        for k, cor in enumerate((luz, tinta, PLACA if sentido < 0 else PRETO, tinta, luz)):
            a, b = cortes[k], cortes[k + 1]
            m.face(4, [(a * w, meio, z), (b * w, meio, z), (b * w * .93, yc, z), (a * w * .93, yc, z)],
                   cor, (0, 0, sentido))
        m.face(4, [(-w * .93, yc, z), (-w * .26, yc + .03, z), (w * .26, yc + .03, z), (w * .93, yc, z)],
               tinta, (0, 0, sentido))

    def cintura(z):
        return float(np.interp(z, [s[0] for s in secs], [s[3] for s in secs])) + .02

    cab = d["cabine"]
    if hd:       # same glass / roof segments, each cut into three smooth steps
        sub = _suavizar(cab, 4)
        sub = [(pai, (z, wb, wt, max(0.0, h) if 0 < pai < len(cab) - 2 or h > 0 else 0.0)) for pai, (z, wb, wt, h) in sub]
        pares = [(sub[i][1], sub[i + 1][1], sub[i][0]) for i in range(len(sub) - 1)]
        # the segment kind follows the original cross-section pair
        pares = [(a, b, (cab[pai][3] == 0 or cab[pai + 1][3] == 0)) for a, b, pai in pares]
    else:
        pares = [(a, b, a[3] == 0 or b[3] == 0) for a, b in zip(cab, cab[1:])]
    for k, (a, b, vidro) in enumerate(pares):
        def anel(s):
            z, wb, wt, h = s
            y0 = cintura(z)
            if h == 0:
                return [(wb * .93, y0, z), (wb * .90, y0, z), (-wb * .90, y0, z), (-wb * .93, y0, z)]
            return [(wb * .96, y0, z), (wt, y0 + h, z), (-wt, y0 + h, z), (-wb * .96, y0, z)]
        pa, pb = anel(a), anel(b)
        for i, cor, fora in ((0, VIDRO, (1, .3, 0)), (2, VIDRO, (-1, .3, 0))):
            m.face(5, [pa[i], pa[i + 1], pb[i + 1], pb[i]], cor, fora)
        teto = [pa[1], pa[2], pb[2], pb[1]]
        sentido = (-1 if a[0] + b[0] < cab[1][0] + cab[-2][0] else 1) if vidro else 0
        if vidro:
            m.face(5, teto, VIDRO, (0, 1, sentido))
        else:                                     # painted roof with the centre stripe
            def corta(p, q, t):
                return tuple(np.array(p) + (np.array(q) - np.array(p)) * t)
            teto_c = (236, 232, 220) if nome == "onca" else None
            for t0, t1, cor in ((0, .34, teto_c or tinta), (.34, .66, teto_c or faixa), (.66, 1, teto_c or tinta)):
                m.face(5, [corta(pa[1], pa[2], t0), corta(pa[1], pa[2], t1),
                           corta(pb[1], pb[2], t1), corta(pb[1], pb[2], t0)], cor, (0, 1, 0))

    r, zf, zt = d["roda"]
    r *= RODA_ESC                                  # smaller wheels (preview/tuning: BAJA_RODA="scale,outer")
    LADOS = 24 if hd else 10
    CROMO, ESCURO = (196, 200, 208), (52, 52, 58)
    for i, (sx, z) in enumerate(((-1, zf), (-1, zt), (1, zf), (1, zt))):
        w = float(np.interp(z, [s[0] for s in secs], [s[1] for s in secs]))
        xi, xo = sx * (w - .24), sx * (w + RODA_FORA)
        ang = (np.arange(LADOS) + .5) * 2 * np.pi / LADOS
        k = r / np.cos(np.pi / LADOS)             # flat side down, touching the ground
        anel = lambda x, f: [(x, r + f * k * np.cos(a), z + f * k * np.sin(a)) for a in ang]
        xr = xo - sx * .035                       # rim recessed inside the tyre wall (hubcap sits within the tyre)
        fo, di = anel(xo, 1), anel(xr, .60)
        ii = anel(xi, 1)
        aro = faixa if nome in ("vespa", "touro") else CROMO
        for j in range(LADOS):
            n = (j + 1) % LADOS
            c = np.mean([fo[j], fo[n]], axis=0)
            m.face(i, [ii[j], ii[n], fo[n], fo[j]], PNEU if j & 1 else PRETO, (0, c[1] - r, c[2] - z))
            m.face(i, [fo[j], fo[n], di[n], di[j]], PNEU, (sx, 0, 0))                 # sidewall sloping into the rim
            centro = (xr, r, z)
            m.face(i, [di[j], di[n], centro], aro if j & 1 else ESCURO, (sx, 0, 0))   # alternating sectors read as spokes
        cubo = [(xr + sx * .02, r + .07 * np.cos(a), z + .07 * np.sin(a)) for a in ang]
        for j in range(LADOS):
            m.face(i, [cubo[j], cubo[(j + 1) % LADOS], (xr + sx * .035, r, z)], CROMO, (sx, 0, 0))

    # fender flares above the wheels, wheel-arch shadows and side skirts
    for sx in (-1, 1):
        for z in (zf, zt):
            w = float(np.interp(z, [s[0] for s in secs], [s[1] for s in secs]))
            m.caixa(4, sx * (w - .02) if sx > 0 else sx * (w + .07), sx * (w + .07) if sx > 0 else sx * (w - .02),
                    2 * r - .05, 2 * r + .05, z - r * .9, z + r * .9, tinta if nome == "onca" else baixo)
        w0 = float(np.interp(0, [s[0] for s in secs], [s[1] for s in secs]))
        m.caixa(4, min(sx * (w0 * .88), sx * (w0 + .04)), max(sx * (w0 * .88), sx * (w0 + .04)),
                secs[0][2] - .02, secs[0][2] + .10, zt + r * 1.1, zf - r * 1.1, PRETO)
        if not SIMPLES:
            # door seams, handle and race roundel
            for zz in (zt + r * 1.2, zf - r * 1.2):
                m.caixa(4, min(sx * w0, sx * (w0 + .015)), max(sx * w0, sx * (w0 + .015)),
                        secs[0][2] + .14, cintura(0) - .03, zz - .01, zz + .01, ESCURO)
            m.caixa(4, min(sx * w0, sx * (w0 + .02)), max(sx * w0, sx * (w0 + .02)),
                    cintura(0) - .14, cintura(0) - .10, zt + r * 1.2 + .08, zt + r * 1.2 + .30, CROMO)
            m.caixa(4, min(sx * w0, sx * (w0 + .02)), max(sx * w0, sx * (w0 + .02)),
                    secs[0][2] + .30, secs[0][2] + .55, (zt + zf) / 2 - .16, (zt + zf) / 2 + .16, PLACA)

    # bumpers, exhaust, grille and hood detail
    zt_, zf_ = secs[0][0], secs[-1][0]
    wt, wf = secs[0][1], secs[-1][1]
    m.caixa(4, -wt * .84, wt * .84, secs[0][2] - .03, secs[0][2] + .13, zt_ - .09, zt_ + .01, CROMO)
    m.caixa(4, -wf * .84, wf * .84, secs[-1][2] - .03, secs[-1][2] + .13, zf_ - .01, zf_ + .09, CROMO)
    for sx in (-1, 1):
        m.caixa(4, sx * .24 - .05, sx * .24 + .05, secs[0][2] + .01, secs[0][2] + .10, zt_ - .22, zt_ - .02, (40, 40, 44))
        if not SIMPLES:
            m.caixa(4, sx * wf * .56 - .07, sx * wf * .56 + .07, secs[-1][2] + .15, secs[-1][2] + .27,
                    zf_ - .01, zf_ + .05, PRETO)                      # lamp surrounds
    m.caixa(4, -wf * .34, wf * .34, secs[-1][2] + .15, secs[-1][2] + .28, zf_ - .01, zf_ + .04, (20, 20, 24))
    hz0, hz1 = secs[-3][0], secs[-1][0] - .10
    hy = lambda z: float(np.interp(z, [s_[0] for s_ in secs], [s_[3] for s_ in secs])) + .035
    for x0, x1, cor in (() if SIMPLES else ((-.34, -.12, PRETO), (.12, .34, PRETO))):
        m.face(4, [(x0 * wf / .8, hy(hz0), hz0), (x1 * wf / .8, hy(hz0), hz0),
                   (x1 * wf / .8, hy(hz1), hz1), (x0 * wf / .8, hy(hz1), hz1)], cor, (0, 1, 0))
    if nome in ("touro", "lobo", "falcao"):                                 # roof lamp bar
        zc = cab[1][0] + .30
        m.caixa(5, -.42, .42, cintura(zc) + cab[1][3] + .02, cintura(zc) + cab[1][3] + .12, zc + .5, zc + .62, PRETO)
        for sx in (-.3, -.1, .1, .3):
            m.caixa(5, sx - .05, sx + .05, cintura(zc) + cab[1][3] + .03, cintura(zc) + cab[1][3] + .11,
                    zc + .62, zc + .66, FAROL)
    if nome == "vespa":                                           # spare wheel and rack on the roof
        zc = (cab[1][0] + cab[-2][0]) / 2
        yr = cintura(zc) + cab[2][3] + .03
        m.caixa(5, -.30, .30, yr, yr + .05, zc - .40, zc + .40, PRETO)
        m.caixa(5, -.22, .22, yr + .05, yr + .20, zc - .22, zc + .22, PNEU)
    if nome == "onca":                                            # SUV: roof rack and spare on the tailgate
        top = cintura(-.5) + .63
        for sx in (-.55, .55):
            m.caixa(5, sx - .03, sx + .03, top, top + .12, -1.55, .15, PRETO)
        for zz in (-1.5, -.7, .1):
            m.caixa(5, -.55, .55, top + .09, top + .13, zz - .03, zz + .03, PRETO)
        m.caixa(6, -.20, .48, .72, 1.30, secs[0][0] - .22, secs[0][0] - .04, PNEU)
        m.caixa(6, .01, .27, .90, 1.12, secs[0][0] - .25, secs[0][0] - .22, CROMO)
    for sx in (-1, 1):                            # mud flaps and mirrors
        m.caixa(6, sx * .80 - .04, sx * .80 + .04, cintura(cab[-1][0]) + .02, cintura(cab[-1][0]) + .14,
                cab[-1][0] - .16, cab[-1][0] - .06, tinta)
    if d["asa"]:
        z, w, y = d["asa"]
        for sx in (-.5, .5):
            m.caixa(6, sx - .04, sx + .04, .86, y - .06, z - .02, z + .08, PRETO)
        m.caixa(6, -w, w, y - .06, y + .02, z - .14, z + .18, faixa)
    return np.array(m.v, float), m.g
