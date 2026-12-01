#!/usr/bin/env python3
"""Converts the scenery .glb files (rocks, maple tree, cactus pack) into light meshes.

Usage: converter_props.py PASTA_GLB   (folder with rocks*.glb, maple*.glb, cactus*.glb)

Output (committed, so builds do not need the originals):
  jogo/modelos/props.npz   keys <kind><i>_v / _f / _c  (vertices, faces, one colour per face)
kinds: rocha (rocks), cacto (cacti), arvore (maple). Every model stands on y = 0,
is centred on x/z and has a known height in game metres.
Needs: numpy, trimesh, fast-simplification, scipy, Pillow.
"""
import pathlib, sys
import numpy as np
import trimesh, fast_simplification

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from converter_carros import cores_das_faces

RAIZ = pathlib.Path(__file__).resolve().parent.parent


def partes(caminho, filtro=lambda nome, mat: True):
    """All geometry of a .glb as (vertices, faces, colours), world transform applied."""
    cena = trimesh.load(caminho)
    saida = []
    for no in cena.graph.nodes_geometry:
        T, g = cena.graph[no]
        m = cena.geometry[g]
        mat = getattr(getattr(m.visual, "material", None), "name", "") or ""
        if not filtro(no, mat):
            continue
        cor = cores_das_faces(m)
        v = trimesh.transform_points(m.vertices, T)
        f = np.asarray(m.faces)
        if np.linalg.det(T[:3, :3]) < 0:
            f = f[:, ::-1]
        ok = cor[:, 3] > 90
        saida.append((v, f[ok], cor[ok, :3], mat))
    return saida


def simplificar(v, f, c, alvo):
    """Quadric decimation; every new triangle takes the median colour of its nearest originals."""
    from scipy.spatial import cKDTree
    if len(f) > alvo:
        nv, nf = fast_simplification.simplify(v.astype(np.float32), f.astype(np.int32),
                                              target_count=int(alvo), agg=5)
    else:
        nv, nf = v.astype(np.float32), f.astype(np.int32)
    arv = cKDTree(v[f].mean(1))
    _, viz = arv.query(nv[nf].mean(1), k=min(5, len(f)))
    cor = np.median(c[viz], axis=1) if viz.ndim > 1 else c[viz]
    return nv, nf, cor.astype(np.uint8)


def assentar(v, altura, largura=None):
    """Stands the model on y=0, centred in x/z, scaled to `altura` metres tall."""
    lo, hi = v.min(0), v.max(0)
    esc = altura / (hi[1] - lo[1])
    centro = np.array([(lo[0] + hi[0]) / 2, lo[1], (lo[2] + hi[2]) / 2])
    return (v - centro) * esc, esc


def guardar(dados, nome, v, f, c, altura, alvo):
    v, f, c = simplificar(v, f, c, alvo)
    v, _ = assentar(v, altura)
    # glTF is right-handed, the game left-handed: mirror x and keep triangles facing out
    v = v * (-1, 1, 1)
    f = f[:, ::-1]
    dados.update({nome + "_v": v.astype(np.float32), nome + "_f": f.astype(np.int32), nome + "_c": c})
    print(nome, "tri", len(f), "tamanho", np.round(np.ptp(v, 0), 2))


def main(pasta):
    pasta = pathlib.Path(pasta)
    dados = {}
    # ---- rocks: one big scan holding many stones; split into pieces and keep the best
    rocha = next(pasta.glob("*rock*.glb"))
    # The scan only holds the thin surface of a rocky field, not closed stones, so the
    # stones are faceted boulders (displaced icospheres) painted with the scan's own texture.
    cena_r = trimesh.load(rocha)
    tex = next(g.visual.material.baseColorTexture for g in cena_r.geometry.values()
               if getattr(g.visual.material, "baseColorTexture", None) is not None)
    img = np.asarray(tex.convert("RGB"), float)
    h, w = img.shape[:2]
    rng = np.random.default_rng(7)
    px = img[rng.integers(0, h, 60000), rng.integers(0, w, 60000)]
    px = px[(px.sum(1) > 150) & (px.sum(1) < 620)]            # drop shadow and sky pixels
    px = px[np.argsort(px.sum(1))]                             # dark to light palette
    for n, (sx, sy, sz) in enumerate(((1.0, 0.85, 0.9), (0.85, 0.95, 1.0), (1.0, 0.75, 0.85),
                                      (0.8, 1.0, 0.8), (1.0, 0.9, 1.0), (0.9, 0.8, 1.0))):
        ico = trimesh.creation.icosphere(subdivisions=2, radius=1.0)
        v = np.asarray(ico.vertices).copy()
        f = np.asarray(ico.faces)
        # low-frequency bumps plus a hard random offset per vertex give flat facets
        ang = rng.uniform(0, 6.28, (4, 3))
        ruido = sum(np.sin(v @ rng.normal(size=3) * (1.6 + k) + ang[k, 0]) * 0.5 ** k for k in range(4))
        v = v * (1 + 0.11 * ruido[:, None] + rng.normal(0, 0.035, (len(v), 1)))
        v = v * (sx, sy, sz)
        v[:, 1] = np.maximum(v[:, 1], -0.25 * sy)              # flat bottom, half buried
        cen = v[f].mean(1)
        nrm = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
        nrm /= np.linalg.norm(nrm, axis=1, keepdims=True) + 1e-9
        topo = np.clip(0.5 + 0.5 * nrm[:, 1] + rng.normal(0, 0.22, len(f)), 0, 1)
        cor = px[(topo * (len(px) - 1)).astype(int)]
        guardar(dados, f"rocha{n}", v, f, cor.astype(np.uint8),
                altura=float(np.clip(2.1 * sy / max(sx, sz), 1.2, 1.8)), alvo=10000)
    # ---- cacti: nine separate models in one file
    cena = trimesh.load(next(pasta.glob("*cactus*.glb")))
    for i, no in enumerate(sorted(cena.graph.nodes_geometry)):
        T, g = cena.graph[no]
        m = cena.geometry[g]
        cor = cores_das_faces(m)
        vv = trimesh.transform_points(m.vertices, T)
        ff = np.asarray(m.faces)
        ok = cor[:, 3] > 90
        alt = float(np.ptp(vv[:, 1]))
        if min(np.ptp(vv[:, 0]), np.ptp(vv[:, 2])) < 1.2:      # flat cards look bad from the side
            continue
        guardar(dados, f"cacto{len([k for k in dados if k.startswith('cacto') and k.endswith('_v')])}", vv, ff[ok], cor[ok, :3], altura=alt * 1.25, alvo=700)
    # ---- maple: thousands of small pieces (bark, leaf cards) merged into one mesh
    vs, fs, cs, base = [], [], [], 0
    for v, f, c, mat in partes(next(pasta.glob("*maple*.glb"))):
        if mat == "grass" or mat.startswith("Groundcover"):
            continue
        vs.append(v); fs.append(f + base); cs.append(c); base += len(v)
    v, f, c = np.vstack(vs), np.vstack(fs), np.vstack(cs)
    c = np.clip(c.astype(float) * 1.35, 0, 255).astype(np.uint8)      # the leaf texture is very dark
    guardar(dados, "arvore0", v, f, c, altura=8.0, alvo=3600)
    np.savez_compressed(RAIZ / "jogo" / "modelos" / "props.npz", **dados)
    print("ok", (RAIZ / "jogo" / "modelos" / "props.npz").stat().st_size, "bytes")


if __name__ == "__main__":
    main(sys.argv[1])
