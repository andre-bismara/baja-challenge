"""Converts jogo/dados.py and jogo/partitura.py to the console version formats."""
import ast, math, pathlib

RAIZ = pathlib.Path(__file__).resolve().parent.parent


def _carregar():
    ns = {"color": type("C", (), {"rgb32": staticmethod(lambda *a: a), "rgb": staticmethod(lambda *a: a),
                                  "rgba32": staticmethod(lambda *a: a)})}
    src = (RAIZ / "jogo" / "dados.py").read_text()
    arvore = ast.parse(src)
    arvore.body = [n for n in arvore.body if not isinstance(n, (ast.Import, ast.ImportFrom))]
    exec(compile(arvore, "dados", "exec"), ns)
    musica = {}
    exec((RAIZ / "jogo" / "partitura.py").read_text(), musica)
    return ns, musica


NS, MUS = _carregar()
ORDEM = NS["ORDEM_CARROS"]
CARROS = [NS["CARROS"][k] for k in ORDEM]
PISTAS = [NS["PISTAS"][k] for k in NS["ORDEM_PISTAS"]]
CORRIDA, MENU = MUS["CORRIDA"], MUS["MENU"]


def _catmull(p0, p1, p2, p3, t):
    return tuple(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3)
                 for a, b, c, d in zip(p0, p1, p2, p3))


def tracado(pista, n):
    """n evenly spaced points: [(x, height, z)] in metres; also returns the length."""
    pts = pista["pontos"]
    q = len(pts)
    denso = [_catmull(*[pts[(i + k - 1) % q] for k in range(4)], j / 40) for i in range(q) for j in range(40)]
    acum = [0.0]
    for i in range(len(denso)):
        acum.append(acum[-1] + math.dist(denso[i], denso[(i + 1) % len(denso)]))
    total, saida, j = acum[-1], [], 0
    for i in range(n):
        s = total * i / n
        while acum[j + 1] < s:
            j += 1
        t = (s - acum[j]) / (acum[j + 1] - acum[j])
        a, b = denso[j], denso[(j + 1) % len(denso)]
        u = i / n
        h = sum(amp * math.sin(2 * math.pi * ondas * u + fase) for amp, ondas, fase in pista["relevo"])
        h0 = sum(amp * math.sin(fase) for amp, ondas, fase in pista["relevo"])
        h = (h - h0) * min(1.0, min(u, 1 - u) / 0.06) + h0  # flat start area
        for pos, alt, larg in pista["saltos"]:
            d = s - pos * total
            h += alt * math.exp(-(d / (larg if d < 0 else larg * 0.25)) ** 2)
        saida.append((a[0] + (b[0] - a[0]) * t, h, a[1] + (b[1] - a[1]) * t))
    return saida, total


def curvas(pista, secoes, maximo=44):
    """Curvature per section for the pseudo-3D tracks (positive = right-hand bend)."""
    p, _ = tracado(pista, secoes * 8)
    n = len(p)
    rumo = [math.atan2(p[(i + 1) % n][0] - p[i][0], p[(i + 1) % n][2] - p[i][2]) for i in range(n)]
    giro = [sum(math.remainder(rumo[(i + 1) % n] - rumo[i], math.tau) for i in range(s * 8, s * 8 + 8))
            for s in range(secoes)]
    return [max(-maximo, min(maximo, round(g * 40))) for g in giro]


_obs = {}
exec((RAIZ / "jogo" / "obstaculos.py").read_text(), _obs)
ARVORE, PEDRA = _obs["ARVORE"], _obs["PEDRA"]


def obstaculos(indice):
    """Solid trees and rocks of track `indice` (see jogo/obstaculos.py)."""
    return _obs["obstaculos"](indice, [s[0] for s in PISTAS[indice]["saltos"]])
