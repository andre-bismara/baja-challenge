"""Scenery models made from the photogrammetry rocks, maple tree and cactus pack.

The meshes live in modelos/props.npz (built by ferramentas/converter_props.py):
one colour per triangle, standing on y = 0. Three own vertices per triangle.
"""
import os
from copy import copy

import numpy as np
from ursina import Entity, Mesh, color

ARQUIVO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "modelos", "props.npz")
_cache = {}


def _carregar():
    if not _cache:
        with np.load(ARQUIVO) as d:
            for chave in {k[:-2] for k in d.files if k.endswith("_v")}:
                v, f, c = d[chave + "_v"], d[chave + "_f"], d[chave + "_c"]
                vertices = [tuple(p) for p in v[f].reshape(-1, 3).tolist()]
                cores = [color.rgb32(*cor) for cor in c.tolist() for _ in range(3)]
                _cache[chave] = Mesh(vertices=vertices, colors=cores, mode="triangle", static=True)
    return _cache


def nomes(prefixo):
    return sorted(k for k in _carregar() if k.startswith(prefixo))


def colocar(pai, nome, posicao, escala, giro):
    """One scenery object; Pista combines all of them into a single mesh afterwards."""
    return Entity(parent=pai, model=copy(_carregar()[nome]), position=posicao,
                  scale=escala, rotation_y=giro, double_sided=True)
