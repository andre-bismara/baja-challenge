"""Replaces the wheel meshes of the cars (decimated, with random triangle colours that seemed to
shake when spinning) by clean round wheels of the same radius and width."""
import sys
from pathlib import Path
import numpy as np
M = Path(__file__).resolve().parents[1] / "jogo/modelos"
def roda(R, meia, lado, aro, cubo):
    v, f, c = [], [], []
    def quad(p, cor):
        b = len(v); v.extend(p); c.extend([cor] * 2); f.extend([[b, b + 1, b + 2], [b, b + 2, b + 3]])
    def pt(x, r, a): return [x * lado, r * np.cos(a), r * np.sin(a)]
    S = 30
    for i in range(S):
        a, b = 2 * np.pi * i / S, 2 * np.pi * (i + 1) / S
        perfil = [(-meia, .90 * R), (-meia * .7, R), (meia * .7, R), (meia, .90 * R)]
        for (x0, r0), (x1, r1) in zip(perfil, perfil[1:]):
            quad([pt(x0, r0, a), pt(x1, r1, a), pt(x1, r1, b), pt(x0, r0, b)], (34, 34, 36))
        for x in (meia, -meia):
            quad([pt(x, .90 * R, a), pt(x, .64 * R, a), pt(x, .64 * R, b), pt(x, .90 * R, b)], (24, 24, 26))
        x = meia * 1.01
        quad([pt(x, .64 * R, a), pt(x, .54 * R, a), pt(x, .54 * R, b), pt(x, .64 * R, b)], aro)
        quad([pt(meia * .8, .54 * R, a), pt(meia * .8, 0, a), pt(meia * .8, 0, b), pt(meia * .8, .54 * R, b)], (62, 62, 66))
        quad([pt(x * 1.03, .17 * R, a), pt(x * 1.03, 0, a), pt(x * 1.03, 0, b), pt(x * 1.03, .17 * R, b)], cubo)
        quad([pt(-meia * .8, .64 * R, a), pt(-meia * .8, 0, a), pt(-meia * .8, 0, b), pt(-meia * .8, .64 * R, b)], (30, 30, 32))
    for k in range(6):
        a = 2 * np.pi * k / 6
        quad([pt(meia, .56 * R, a - .15), pt(meia, .12 * R, a - .5), pt(meia, .12 * R, a + .5), pt(meia, .56 * R, a + .15)], aro)
    return np.array(v), np.array(f), np.array(c)
def aplicar(nome, destino):
    d = dict(np.load(M / f"{nome}.npz"))
    ouro = nome in ("vespa", "gaviao")
    for i in range(4):
        old = d[f"r{i}v"]; lado = float(np.sign(d["eixos"][i][0]))
        R = float(np.hypot(old[:, 1], old[:, 2]).max()); meia = float(min(np.ptp(old[:, 0]) / 2, .45 * R))
        v, f, c = roda(R, meia, lado, (196, 170, 110) if ouro else (190, 192, 198), (225, 225, 230))
        if lado < 0: f = f[:, ::-1]
        if d[f"r{i}f"].ndim == 1: f = f.ravel()
        d[f"r{i}v"] = v.astype(old.dtype); d[f"r{i}f"] = f.astype(d[f"r{i}f"].dtype); d[f"r{i}c"] = c.astype(d[f"r{i}c"].dtype)
    np.savez_compressed(Path(destino) / f"{nome}.npz", **d)
if __name__ == "__main__":
    for n in ("gaviao", "touro", "vespa", "lobo", "falcao", "onca"):
        aplicar(n, sys.argv[1] if len(sys.argv) > 1 else M)
