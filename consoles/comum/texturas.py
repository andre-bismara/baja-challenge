"""Cores da superficie da pista tiradas das texturas em jogo/texturas/ (dunas, mata, canion, cidade, apocalipse).
Usado pelos gen_assets/gen_dados dos consoles. Ordem das pistas: 0 dunas, 1 mata, 2 canion, 3 cidade, 4 apocalipse."""
import pathlib
import numpy as np
from PIL import Image
NOMES = ("dunas", "mata", "canion", "cidade", "apocalipse")
DIR = pathlib.Path(__file__).resolve().parents[2] / "jogo" / "texturas"

def _img(i):
    return np.asarray(Image.open(DIR / f"{NOMES[i]}.png").convert("RGB"), dtype=float)

def cores(i, n):
    """n cores (escuras -> claras) da textura: medias dos n quantis de luminosidade."""
    a = _img(i).reshape(-1, 3)
    a = a[a @ (0.3, 0.59, 0.11) > 12]          # ignora o preto (area sem textura)
    o = a[np.argsort(a @ (0.3, 0.59, 0.11))]
    return [tuple(int(v) for v in g.mean(axis=0)) for g in np.array_split(o, n)]

def grade(i, linhas=16, colunas=3):
    """linhas x colunas de cores (amostra com blocos de 8 px), para faixas de estrada."""
    a = _img(i)[:256, :256]
    b = a.reshape(32, 8, 32, 8, 3).mean(axis=(1, 3))
    b = np.where((b @ (0.3, 0.59, 0.11) > 12)[..., None], b, b[b @ (0.3, 0.59, 0.11) > 12].mean(axis=0))
    rng = np.random.default_rng(5 + i)
    return [[tuple(int(v) for v in b[rng.integers(32), rng.integers(32)]) for _ in range(colunas)] for _ in range(linhas)]
