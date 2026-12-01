#!/usr/bin/env python3
"""Converts the high-poly .glb cars into the light meshes used by every platform.

Usage: converter_carros.py PASTA_GLB   (folder holding the four original .glb files)

Output (committed to the repository, so builds do not need the originals):
  jogo/modelos/<car>.npz    PC/Mac: ~50000 triangles, one colour per triangle
  consoles/malhas/<car>.npz PS1 (~420 triangles) and Android (~1500)
Pipeline: load -> drop helper geometry -> sample one colour per triangle ->
turn the nose to +Z and scale to metres -> split wheels -> simplify -> recolour.
Needs: numpy, trimesh, fast-simplification, scipy, scikit-image, Pillow.
"""
import pathlib, sys
import numpy as np
import trimesh, fast_simplification
from scipy.spatial import cKDTree
from scipy import ndimage
from skimage import measure

RAIZ = pathlib.Path(__file__).resolve().parent.parent

# yaw: degrees to turn the nose to +Z; comprimento: length in game metres.
# roda: test (node name, material name) that tells wheel geometry apart.
# fora: node/material name fragments that are not part of the car (ground planes etc.)
CARROS = {
    "gaviao": dict(arquivo="lancia", yaw=90, comprimento=3.5, roda=lambda n, m: "roues" in m,
                   fora=("SOL", "material", "logo_FB", "Plane_logo", "Plane.003_logo")),
    "touro": dict(arquivo="datsun", yaw=0, comprimento=4.4,
                  roda=lambda n, m: n.startswith(("Cylinder.007", "Cylinder.008", "Cylinder.009", "Cylinder.01")),
                  fora=("Plane.035__0",)),
    "vespa": dict(arquivo="fiat", yaw=0, comprimento=3.2,
                  roda=lambda n, m: n.startswith(("WheelF", "WheelR_")), fora=()),
    "lobo": dict(arquivo="evo", yaw=0, comprimento=4.0, roda=lambda n, m: "Wheel." in n, refinar=True,
                 fora=("Plane_0", "Plane.00", "fire")),
}


def cores_das_faces(malha):
    """Average colour of each triangle: base colour factor times the texture."""
    mat = getattr(malha.visual, "material", None)
    n = len(malha.faces)
    fator = getattr(mat, "baseColorFactor", None)
    fator = np.array([255, 255, 255, 255] if fator is None else fator, float)
    if fator.max() <= 1.0:
        fator = fator * 255
    cor = np.tile(fator, (n, 1))
    tex = getattr(mat, "baseColorTexture", None)
    uv = getattr(malha.visual, "uv", None)
    if tex is not None and uv is not None:
        img = np.asarray(tex.convert("RGBA"), float)
        h, w = img.shape[:2]
        soma = 0
        # four samples per triangle (centre and near each corner)
        for pesos in ((1/3, 1/3, 1/3), (.6, .2, .2), (.2, .6, .2), (.2, .2, .6)):
            p = (uv[malha.faces] * np.array(pesos)[None, :, None]).sum(1) % 1.0
            x = np.clip((p[:, 0] * w).astype(int), 0, w - 1)
            y = np.clip(((1 - p[:, 1]) * h).astype(int), 0, h - 1)
            soma = soma + img[y, x]
        cor = soma / 4 * fator / 255
    # metallic parts without texture look black/white without reflections: grey them
    nome = (getattr(mat, "name", "") or "").lower()
    if "chrome" in nome:
        cor[:, :3] = (185, 188, 195)
    if "glass" in nome or "window" in nome or "vitres" in nome:
        if not any(k in nome for k in ("red", "orange", "headl", "flou")):
            cor[:, :3] = (40, 56, 74); cor[:, 3] = 255
    return cor


def refinar(m):
    """Splits big textured triangles so the paint scheme survives one-colour sampling."""
    v, f = np.asarray(m.vertices, float), np.asarray(m.faces)
    uv = np.asarray(m.visual.uv, float)
    for _ in range(3):
        v2 = np.hstack([v, uv])[f].reshape(-1, 5)
        t = v2.reshape(-1, 3, 5)
        meio = [(t[:, i] + t[:, (i + 1) % 3]) / 2 for i in range(3)]
        novos = np.stack([t[:, 0], meio[0], meio[2], meio[0], t[:, 1], meio[1],
                          meio[2], meio[1], t[:, 2], meio[0], meio[1], meio[2]], 1).reshape(-1, 5)
        v, uv = novos[:, :3], novos[:, 3:]
        f = np.arange(len(v)).reshape(-1, 3)
        if len(f) > 6000:
            break
    return trimesh.Trimesh(v, f, process=False,
                           visual=trimesh.visual.TextureVisuals(uv=uv, material=m.visual.material))


def carregar(caminho, cfg):
    cena = trimesh.load(caminho)
    corpo, rodas = [], []
    for no in cena.graph.nodes_geometry:
        T, g = cena.graph[no]
        m = cena.geometry[g]
        nome_mat = getattr(getattr(m.visual, "material", None), "name", "") or ""
        if any(no.startswith(f) or nome_mat.startswith(f) for f in cfg["fora"]):
            continue
        if cfg.get("refinar") and not cfg["roda"](no, nome_mat) and len(m.faces) < 4000 \
                and getattr(m.visual, "uv", None) is not None and len(m.faces) > 20:
            m = refinar(m)
        cor = cores_das_faces(m)
        v = trimesh.transform_points(m.vertices, T)
        f = np.asarray(m.faces)
        if np.linalg.det(T[:3, :3]) < 0:
            f = f[:, ::-1]
        visivel = cor[:, 3] > 90                      # drop transparent sticker areas
        destino = rodas if cfg["roda"](no, nome_mat) else corpo
        destino.append((v, f[visivel], cor[visivel, :3]))
    return corpo, rodas


def juntar(partes):
    vs, fs, cs, base = [], [], [], 0
    for v, f, c in partes:
        vs.append(v); fs.append(f + base); cs.append(c); base += len(v)
    return np.vstack(vs), np.vstack(fs), np.vstack(cs)


def simplificar(v, f, c, alvo):
    """Quadric decimation to about `alvo` triangles; colours come from the closest
    original triangle. Very fragmented meshes are first snapped to a grid."""
    centros = v[f].mean(1)
    arvore = cKDTree(centros)
    tam = np.ptp(v, axis=0).max()
    passo = tam / 400
    while True:
        chave = np.round(v / passo).astype(np.int64)
        _, inv = np.unique(chave, axis=0, return_inverse=True)
        inv = inv.reshape(-1)
        nv = np.zeros((inv.max() + 1, 3)); np.add.at(nv, inv, v)
        nv /= np.bincount(inv)[:, None]
        nf = inv[f]
        nf = nf[(nf[:, 0] != nf[:, 1]) & (nf[:, 1] != nf[:, 2]) & (nf[:, 0] != nf[:, 2])]
        _, u = np.unique(np.sort(nf, 1), axis=0, return_index=True)
        nf = nf[u]
        if len(nf) <= alvo * 6:
            break
        passo *= 1.15
    if len(nf) > alvo:
        nv, nf = fast_simplification.simplify(nv.astype(np.float32), nf.astype(np.int32),
                                              target_count=int(alvo), agg=3)
    cen = nv[nf].mean(1)
    # several neighbours: median colour avoids speckles from tiny details
    _, viz = arvore.query(cen, k=7)
    cor = np.median(c[viz], axis=1)
    return np.asarray(nv, np.float32), np.asarray(nf, np.int32), cor.astype(np.uint8)


def converter(chave, cfg, origem):
    corpo, rodas = carregar(origem, cfg)
    cv, cf, cc = juntar(corpo)
    rv, rf, rc = juntar(rodas)
    a = np.radians(cfg["yaw"])
    R = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])
    cv, rv = cv @ R.T, rv @ R.T
    # glTF is right-handed and the game is left-handed: mirror X so that stickers and
    # lettering are not reversed (the triangle winding flips with it)
    cv, rv = cv * (-1, 1, 1), rv * (-1, 1, 1)
    cf, rf = cf[:, ::-1], rf[:, ::-1]
    tudo = np.vstack([cv[cf.reshape(-1)], rv[rf.reshape(-1)]])
    lo, hi = tudo.min(0), tudo.max(0)
    escala = cfg["comprimento"] / (hi[2] - lo[2])
    desloc = np.array([(lo[0] + hi[0]) / 2, lo[1], (lo[2] + hi[2]) / 2])
    cv, rv = (cv - desloc) * escala, (rv - desloc) * escala
    # four wheels, told apart by quadrant (works when one mesh holds two wheels)
    cen = rv[rf].mean(1)
    meio_z = (cen[:, 2].min() + cen[:, 2].max()) / 2
    quatro = []
    for sx in (-1, 1):
        for sz in (1, -1):
            sel = (np.sign(cen[:, 0]) == sx) & (np.sign(cen[:, 2] - meio_z) == sz) & (np.abs(cen[:, 0]) > 0.35)
            assert sel.any(), (chave, "wheel missing", sx, sz)
            pts = rv[rf[sel].reshape(-1)]
            eixo = (pts.min(0) + pts.max(0)) / 2
            raio = np.ptp(pts[:, 1]) / 2
            quatro.append((rf[sel], eixo, raio, sz > 0))
    saidas = (("jogo/modelos", {"": (45000, 1600)}),
              ("consoles/malhas", {"ps1_": (320, 0), "and_": (1500, 0)}))
    for pasta, niveis in saidas:
        dados = {}
        for prefixo, (n_corpo, n_roda) in niveis.items():
            console = prefixo != ""
            v, f, c = (casca(cv, cf, cc, n_corpo, 0.07 if prefixo == "ps1_" else 0.04) if console
                       else simplificar(cv, cf, cc, n_corpo))
            dados.update({prefixo + "v": v, prefixo + "f": f, prefixo + "c": c})
            for i, (faces, eixo, raio, frente) in enumerate(quatro):
                usados, nf = np.unique(faces, return_inverse=True)
                cores = rc[_indices(rf, faces)]
                if console:
                    v, f, c = roda_simples(rv[usados] - eixo, cores, raio, 6 if prefixo == "ps1_" else 12,
                                           np.sign(eixo[0]))
                else:
                    v, f, c = simplificar(rv[usados] - eixo, nf.reshape(-1, 3), cores, n_roda)
                dados.update({f"{prefixo}r{i}v": v, f"{prefixo}r{i}f": f, f"{prefixo}r{i}c": c})
        dados["eixos"] = np.array([q[1] for q in quatro], np.float32)
        dados["raios"] = np.array([q[2] for q in quatro], np.float32)
        dados["frente"] = np.array([q[3] for q in quatro])
        destino = RAIZ / pasta
        destino.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(destino / f"{chave}.npz", **dados)
    print(chave, "ok", {k: len(v) for k, v in dados.items() if k.endswith("f") and "r" not in k},
          "size", np.round((hi - lo) * escala, 2))


def casca(v, f, c, alvo, voxel=0.05):
    """Console body: a closed "shell" around the car (voxels -> marching cubes), then
    decimation. Gives clean, correctly wound triangles even at a few hundred faces."""
    malha = trimesh.Trimesh(v, f, process=False)
    pts, face = trimesh.sample.sample_surface(malha, 400000, seed=1)
    lo = pts.min(0) - 4 * voxel
    idx = np.floor((pts - lo) / voxel).astype(int)
    grade = np.zeros(idx.max(0) + 5, bool)
    grade[tuple(idx.T)] = True
    cheio = ndimage.binary_closing(np.pad(grade, 4), iterations=3)
    cheio = ndimage.binary_fill_holes(cheio)[4:-4, 4:-4, 4:-4]
    campo = ndimage.gaussian_filter(cheio.astype(float), 0.8)
    nv, nf, _, _ = measure.marching_cubes(campo, 0.45)
    nv = lo + (nv + 0.5) * voxel
    nv, nf = fast_simplification.simplify(nv.astype(np.float32), nf.astype(np.int32),
                                          target_count=int(alvo), agg=5)
    # winding: outward normals (positive enclosed volume)
    if np.einsum("ij,ij->i", nv[nf[:, 0]], np.cross(nv[nf[:, 1]], nv[nf[:, 2]])).sum() < 0:
        nf = nf[:, ::-1]
    # colour of each face: the paint found just outside its surface
    arvore = cKDTree(pts)
    cor = []
    for t in nv[nf]:
        n = np.cross(t[1] - t[0], t[2] - t[0]); n /= np.linalg.norm(n) + 1e-9
        amostras = np.array([(.34, .33, .33), (.6, .2, .2), (.2, .6, .2), (.2, .2, .6),
                             (.45, .45, .1), (.1, .45, .45), (.45, .1, .45)]) @ t
        _, viz = arvore.query(amostras + n * voxel * 1.2, k=3)
        cor.append(np.median(c[face[viz.reshape(-1)]], axis=0))
    return np.asarray(nv, np.float32), np.asarray(nf, np.int32), np.array(cor, np.uint8)


def roda_simples(v, c, raio, lados, lado_externo):
    """Console wheel: a prism with a dark tyre and a hub in the original rim colour."""
    meia = np.ptp(v[:, 0]) / 2
    claro = c[c.sum(1) > 150]
    aro = np.median(claro, axis=0) if len(claro) else np.array((120, 120, 125))
    ang = np.linspace(0, 2 * np.pi, lados, endpoint=False)
    anel = lambda x, r: np.stack([np.full(lados, x), r * np.cos(ang), r * np.sin(ang)], 1)
    pts = [anel(-meia, raio), anel(meia, raio), anel(-meia * 1.04, raio * .6), anel(meia * 1.04, raio * .6),
           np.array([(-meia * 1.05, 0, 0), (meia * 1.05, 0, 0)])]
    p = np.vstack(pts)
    f, cor = [], []
    for i in range(lados):
        j = (i + 1) % lados
        f += [(i, j, lados + j), (i, lados + j, lados + i)]; cor += [(24, 24, 26)] * 2
        for lado, (fora, dentro, centro) in enumerate(((0, 2, 4 * lados), (1, 3, 4 * lados + 1))):
            a, b, d, e = fora * lados + i, fora * lados + j, dentro * lados + j, dentro * lados + i
            tris = [(a, e, d), (a, d, b), (e, centro, d)]
            f += [t if lado == 0 else t[::-1] for t in tris]
            cor += [(36, 36, 40), (36, 36, 40), tuple(aro)]
    f = np.array(f)
    meio = p[f].mean(1)
    n = np.cross(p[f[:, 1]] - p[f[:, 0]], p[f[:, 2]] - p[f[:, 0]])
    f = np.where((np.einsum("ij,ij->i", n, meio) < 0)[:, None], f[:, ::-1], f)
    cor = np.array(cor, np.uint8)
    if lados <= 6:      # PS1: drop the inner face of the wheel, hidden by the body
        interno = np.sign(p[f].mean(1)[:, 0]) != lado_externo
        interno &= np.abs(p[f].mean(1)[:, 0]) > meia * 0.9
        f, cor = f[~interno], cor[~interno]
    return p.astype(np.float32), f.astype(np.int32), cor


def _indices(todas, parte):
    """Row numbers, inside `todas`, of the triangles listed in `parte`."""
    pos = {tuple(t): i for i, t in enumerate(todas.tolist())}
    return np.array([pos[tuple(t)] for t in parte.tolist()])


if __name__ == "__main__":
    pasta = pathlib.Path(sys.argv[1])
    for chave, cfg in CARROS.items():
        if len(sys.argv) > 2 and chave not in sys.argv[2:]:
            continue
        converter(chave, cfg, next(p for p in pasta.glob("*.glb") if cfg["arquivo"] in p.name))
