"""Low-poly console cars rebuilt from the PC models (jogo/modelos/*.npz).

The PC bodies are many loose patches, which edge collapse alone leaves full of holes. So the body is
first rebuilt as one watertight surface (voxels + marching cubes), then reduced by quadric
simplification; each triangle takes the dominant PC colour around it. The wheels are the clean console
wheels moved to the PC axles. Needs numpy, scipy, scikit-image and fast-simplification."""
from pathlib import Path
import numpy as np
from scipy import ndimage
from scipy.spatial import cKDTree
from skimage import measure
import fast_simplification
from modelos_limpos import modelo as limpo

R = Path(__file__).resolve().parents[2]
CELL = 0.045


def _normais(v, f):
    n = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    a = np.linalg.norm(n, axis=1)
    return n / (a[:, None] + 1e-12), a


def _corpo(v, f, c, tris):
    rng = np.random.default_rng(1)
    n, area = _normais(v, f)
    ok = area < 0.1                                          # (twice the area) a few huge stray sheets would spoil the solid
    f, c, n, area = f[ok], c[ok], n[ok], area[ok]
    k = rng.choice(len(f), 600000, p=area / area.sum())
    r = rng.random((len(k), 2)); flip = r.sum(1) > 1; r[flip] = 1 - r[flip]
    t = v[f[k]]
    p = t[:, 0] + (t[:, 1] - t[:, 0]) * r[:, :1] + (t[:, 2] - t[:, 0]) * r[:, 1:]
    lo = v.min(0) - 6 * CELL
    shape = np.ceil((v.max(0) - lo) / CELL).astype(int) + 7
    occ = np.zeros(shape, bool); occ[tuple(((p - lo) / CELL).astype(int).T)] = True
    occ = ndimage.binary_closing(occ, iterations=2)
    inside = np.ones(shape, bool)                          # solid: enclosed on both sides along every axis
    for ax in range(3):
        a = np.logical_or.accumulate(occ, axis=ax)
        b = np.flip(np.logical_or.accumulate(np.flip(occ, ax), axis=ax), ax)
        inside &= a & b
    occ = ndimage.binary_fill_holes(occ | inside)
    lab, num = ndimage.label(occ)
    if num > 1:                                            # drop crumbs, keep every real part
        size = np.bincount(lab.ravel()); size[0] = 0
        occ = np.isin(lab, np.nonzero(size > size.max() // 50)[0])
    field = ndimage.gaussian_filter(occ.astype(float), 0.8)
    mv, mf, _, _ = measure.marching_cubes(field, 0.4)
    mv = (mv + 0.5) * CELL + lo
    mv, mf = mv.astype(np.float32), mf.astype(np.int32)
    for agg in (3, 4, 5, 5, 6, 6):                       # one pass can stop well above the target
        if len(mf) <= tris * 1.1: break
        mv, mf = fast_simplification.simplify(mv, mf, target_count=tris, agg=agg)
    mv = mv.astype(float)
    if np.einsum("ij,ij->i", mv[mf[:, 0]], np.cross(mv[mf[:, 1]], mv[mf[:, 2]])).sum() < 0:
        mf = mf[:, ::-1]                                     # outward normals
    mn, _ = _normais(mv, mf)
    tree = cKDTree(p)
    pal, ci = np.unique(c[k], axis=0, return_inverse=True)
    cols = []
    for tri, nn in zip(mf, mn):
        q = mv[tri]
        s = np.array([q.mean(0), *(q * .6 + q.mean(0) * .4)])
        _, near = tree.query(s + nn * CELL, k=40)
        near = near.ravel()
        w = np.clip(n[k[near]] @ nn, 0, None) + 0.03            # PC winding is trusted only as a preference
        w = w * np.where(c[k[near]].max(1) < 22, 0.3, 1.0)     # pitch black is mostly hidden interior
        cols.append(np.bincount(ci.ravel()[near], w, len(pal)).argmax())
    cols = np.array(cols)
    edges = {}
    for i, t in enumerate(mf):
        for a in range(3): edges.setdefault(frozenset((t[a], t[(a + 1) % 3])), []).append(i)
    nb = [[] for _ in mf]
    for e in edges.values():
        for i in e: nb[i] += [j for j in e if j != i]
    out = cols.copy()
    for i, l in enumerate(nb):                              # remove single-triangle colour speckles
        if len(l) == 3 and cols[i] not in cols[l]:
            u, cnt = np.unique(cols[l], return_counts=True)
            if cnt.max() >= 2: out[i] = u[cnt.argmax()]
    seen = mn[:, 1] > -0.8                                  # the underside is never on screen
    mf, out = mf[seen], out[seen]
    used, mf = np.unique(mf, return_inverse=True)
    return mv[used], mf.reshape(-1, 3), np.minimum(pal[out].astype(int) * 13 // 10, 255)   # the PC shader lights brighter


def _roda_leve(centre, radius, half, side, tint):
    """Far wheel: hexagonal tread plus the outer cap with its rim colour."""
    a = np.arange(6) * np.pi / 3
    ring = np.stack([np.zeros(6), np.cos(a) * radius, np.sin(a) * radius], 1)
    v = np.concatenate([ring - (half, 0, 0), ring + (half, 0, 0), ring * 0.5 + (side * (half + 0.01), 0, 0)]) + centre
    faces = [([i, (i + 1) % 6, (i + 1) % 6 + 6, i + 6], (28, 28, 30)) for i in range(6)]
    for off, col in ((6 if side > 0 else 0, (28, 28, 30)), (12, tint)):
        faces += [([off, off + 1, off + 2, off + 3], col), ([off, off + 3, off + 4, off + 5], col)]
    out = []
    for idx, col in faces:                                   # turn every face outwards
        p = v[idx]; n = np.cross(p[1] - p[0], p[2] - p[0])
        out.append((idx if n @ (p.mean(0) - centre) > 0 else idx[::-1], col))
    return v, out


def modelo(nome, tris, far=False):
    """Same shape as modelos_limpos.modelo(): vertices and 7 groups of (indices, colour)."""
    d = np.load(R / f"jogo/modelos/{nome}.npz")
    lv, lg = limpo(nome, False)
    zoom = np.ptp(lv[:, 2]) / np.ptp(d["v"][:, 2]) * 0.98        # keep the size the game expects
    bv, bf, bc = _corpo(d["v"].astype(float), d["f"], d["c"], tris)
    bv = bv * zoom
    floor = np.mean(d["eixos"][:, 1]) * zoom                  # keep the tyres visible below the body
    bv[:, 1] = np.maximum(bv[:, 1], floor)
    bv[:, 0] *= 1.08
    verts, groups = [bv], []
    base = len(bv)
    # which winding does the console renderer expect? compare with the clean body
    ref = np.array([(i[0], i[k], i[k + 1]) for i, _ in lg[4] for k in range(1, len(i) - 1)])
    sign = np.sign(np.einsum("ij,ij->i", lv[ref[:, 0]], np.cross(lv[ref[:, 1]], lv[ref[:, 2]])).sum())
    for w in range(4):
        used = sorted({i for idx, _ in lg[w] for i in idx})
        wv = lv[used]; centre = (wv.max(0) + wv.min(0)) / 2
        radius = np.ptp(wv[:, 1]) / 2
        axle = d["eixos"][w] * zoom
        same = [j for j in range(4) if np.sign(d["eixos"][j][0]) == np.sign(centre[0]) and np.sign(d["eixos"][j][2]) == np.sign(centre[2])]
        axle = d["eixos"][same[0]] * zoom
        axle = axle * (1.17, 1, 1)
        nv = (wv - centre) * (d["raios"][same[0]] * zoom / radius) + axle
        remap = {o: base + i for i, o in enumerate(used)}
        faces = [([remap[i] for i in idx], col) for idx, col in lg[w]]
        if far:
            nv, lf = _roda_leve(axle, d["raios"][same[0]] * zoom, np.ptp(wv[:, 0]) / 2, np.sign(centre[0]), (150, 152, 160))
            if sign < 0: lf = [(i[::-1], c) for i, c in lf]
            faces = [([base + i for i in idx], col) for idx, col in lf]
        verts.append(nv); base += len(nv)
        groups.append(faces)
    from modelos_limpos import CARROS as LIMPOS
    tint = np.array(LIMPOS[nome]["tinta"], float)             # the paint: the game's own body colour, as in its menus
    chroma = bc / np.maximum(bc.sum(1), 1)[:, None]
    paint = (np.ptp(bc.astype(int), axis=1) > 40) & (np.abs(chroma - tint / tint.sum()).sum(1) < 0.14)
    bc = np.where(paint[:, None], LIMPOS[nome]["tinta"], bc)
    body = [([int(a), int(b), int(c)] if sign > 0 else [int(c), int(b), int(a)], tuple(int(x) for x in col))
            for (a, b, c), col in zip(bf, bc)]
    return np.concatenate(verts), groups + [body, [], []]
