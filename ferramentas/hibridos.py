"""Builds the two hybrid cars of 1.5.0 from the existing models (jogo/modelos/*.npz), same file format.

  falcao = nose and front wheels of Lobo + cabin, tail and rear wheels of Gavião   (cupê esportivo turbo)
  onca   = round nose and front wheels of Vespa + cabin, tail and rear wheels of Touro (muscle compacto)

How: the FRONT parent keeps its triangles ahead of `corte_a` (by centroid); the REAR parent keeps the ones
behind `corte_b` (both seams sit between the front axle and the windscreen). The rear piece is moved so the
seams meet, and scaled in width and height to the front piece's cross-section at the seam, so there is no
step. Wheels follow the piece they belong to. The whole car is re-centred. Paint: each parent's dominant
colour (and its shading) is replaced by the hybrid's colour; Lobo's red livery becomes the accent colour.
Run from the repo root: python3 ferramentas/hibridos.py
"""
import pathlib
import numpy as np

PASTA = pathlib.Path(__file__).resolve().parent.parent / "jogo" / "modelos"
HIBRIDOS = {
    "falcao": dict(frente="lobo", tras="gaviao", corte_a=0.98, corte_b=0.80, tinta=(20, 110, 120), acento=(235, 140, 30)),
    "onca": dict(frente="vespa", tras="touro", corte_a=0.70, corte_b=0.85, tinta=(225, 160, 20), acento=None),
}


def carregar(nome):
    return dict(np.load(PASTA / f"{nome}.npz"))


def tinta_dominante(d):
    """Most common body colour weighted by triangle area, as an RGB float vector."""
    tri = d["v"][d["f"]]
    area = np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1)
    q = (d["c"][:, 0].astype(int) // 24) * 100 + (d["c"][:, 1].astype(int) // 24) * 10 + (d["c"][:, 2].astype(int) // 24)
    melhor = max(np.unique(q), key=lambda k: area[q == k].sum() * (1 if d["c"][q == k].max() > 40 else 0.2))
    return d["c"][q == melhor].astype(float).mean(0)


def recolorir(c, d, tinta, acento):
    c = c.astype(float)
    lum = np.array([0.3, 0.59, 0.11])
    dom = tinta_dominante(d)
    perto = np.linalg.norm(c - dom, axis=1) < 70
    c[perto] = np.clip(np.array(tinta) * ((c[perto] @ lum) / (dom @ lum + 1e-6))[:, None], 0, 255)
    if acento is not None:                                  # saturated red livery -> accent colour
        verm = (c[:, 0] > 150) & (c[:, 1] < 90) & (c[:, 2] < 90)
        c[verm] = np.clip(np.array(acento) * ((c[verm] @ lum) / 60.0)[:, None], 0, 255)
    return c.astype(np.uint8)


def secao(d, z, banda=0.25):
    """(half width, top height) of the body near z."""
    v = d["v"]
    m = np.abs(v[:, 2] - z) < banda
    return float(np.abs(v[m, 0]).max()), float(v[m, 1].max())


def peca(d, corte, lado):
    """Triangles ahead of (lado=+1) or behind (lado=-1) `corte`; returns (vertices, faces, colours, mask)."""
    cz = d["v"][d["f"]][:, :, 2].mean(1)
    sel = cz >= corte if lado > 0 else cz < corte
    return d["f"][sel], d["c"][sel], sel


def costurar(h):
    a, b = carregar(h["frente"]), carregar(h["tras"])
    wa, ha = secao(a, h["corte_a"])
    wb, hb = secao(b, h["corte_b"])
    sx, sy = wa / wb, ha / hb
    dz = h["corte_a"] - h["corte_b"]
    fa, ca, _ = peca(a, h["corte_a"], +1)
    fb, cb, _ = peca(b, h["corte_b"], -1)
    va = a["v"].copy()
    vb = b["v"].copy()
    vb[:, 0] *= sx
    vb[:, 1] *= sy
    vb[:, 2] += dz
    ca = recolorir(ca, a, h["tinta"], h["acento"])
    cb = recolorir(cb, b, h["tinta"], h["acento"])
    out = dict(v=np.vstack([va, vb]).astype(np.float32), f=np.vstack([fa, fb + len(va)]).astype(np.int32),
               c=np.vstack([ca, cb]))
    eixos, raios, frente = [], [], []
    for i in range(4):
        da = bool(a["frente"][i])
        lado_x = np.sign(a["eixos"][i][0])
        if da:
            pai, j, e = a, i, a["eixos"][i].astype(float)
        else:                                               # rear wheel of the rear parent on the same side
            j = next(k for k in range(4) if not bool(b["frente"][k]) and np.sign(b["eixos"][k][0]) == lado_x)
            pai = b
            e = b["eixos"][j].astype(float) * np.array([sx, sy, 1.0]) + np.array([0, 0, dz])
        eixos.append(e)
        raios.append(float(pai["raios"][j]))
        frente.append(da)
        out[f"r{i}v"], out[f"r{i}f"], out[f"r{i}c"] = pai[f"r{j}v"], pai[f"r{j}f"], pai[f"r{j}c"]
    # centre the car on z = 0
    zc = (out["v"][:, 2].max() + out["v"][:, 2].min()) / 2
    out["v"][:, 2] -= zc
    eixos = np.array(eixos, np.float32)
    eixos[:, 2] -= zc
    out["eixos"], out["raios"], out["frente"] = eixos, np.array(raios, np.float32), np.array(frente)
    return out


def main():
    for nome, h in HIBRIDOS.items():
        r = costurar(h)
        np.savez_compressed(PASTA / f"{nome}.npz", **r)
        print(nome, r["f"].shape[0], "tris, axles", r["eixos"].round(2).tolist())


if __name__ == "__main__":
    main()
