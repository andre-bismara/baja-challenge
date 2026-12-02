"""Exports the PC game's 3D assets for the Android (WebGL) build.

Usage: python3 ferramentas/exportar_android.py <output folder>

Writes <out>/pc.bin (raw typed arrays) and <out>/pc.json (offsets). Cars get the same smoothed
normals and blended paint as jogo/carro.py `_malha`; the scenery props (jogo/modelos/props.npz)
stay flat-shaded with one colour per triangle, exactly as on the PC.
"""
import json
import os
import sys

import numpy as np

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODELOS = os.path.join(RAIZ, "jogo", "modelos")
CARROS = ["gaviao", "touro", "vespa", "lobo", "falcao", "onca"]


class Pacote:
    """Aligned binary blob plus a JSON index of the arrays inside it."""

    def __init__(self):
        self.dados = bytearray()

    def add(self, arr, tipo):
        arr = np.ascontiguousarray(arr.astype(tipo))
        while len(self.dados) % 4:
            self.dados.append(0)
        o = len(self.dados)
        self.dados += arr.tobytes()
        return {"o": o, "n": int(arr.size), "t": np.dtype(tipo).str}


def malha_suave(d, prefixo, pacote, vinco=40.0, mistura=0.55):
    """Same algorithm as jogo/carro.py `_malha`, returning typed arrays for WebGL."""
    v, f, c = d[prefixo + "v"], d[prefixo + "f"], d[prefixo + "c"]
    tri = v[f].astype(np.float64)
    fn = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    fn /= np.linalg.norm(fn, axis=1, keepdims=True) + 1e-12
    chave = np.round(tri.reshape(-1, 3) * 400).astype(np.int64)
    _, grupo = np.unique(chave, axis=0, return_inverse=True)
    grupo = grupo.reshape(-1)
    ng = grupo.max() + 1
    soma_n = np.zeros((ng, 3))
    np.add.at(soma_n, grupo, np.repeat(fn, 3, axis=0))
    soma_n /= np.linalg.norm(soma_n, axis=1, keepdims=True) + 1e-12
    por_canto = soma_n[grupo]
    liso = np.einsum("ij,ij->i", por_canto, np.repeat(fn, 3, axis=0)) > np.cos(np.radians(vinco))
    normais = np.where(liso[:, None], por_canto, np.repeat(fn, 3, axis=0))
    cor_f = c.astype(np.float64)
    soma_c = np.zeros((ng, 3))
    cont = np.zeros(ng)
    np.add.at(soma_c, grupo, np.repeat(cor_f, 3, axis=0))
    np.add.at(cont, grupo, 1.0)
    media = (soma_c / cont[:, None])[grupo]
    cores = np.repeat(cor_f, 3, axis=0) * (1 - mistura) + media * mistura
    return {"nv": int(len(tri) * 3),
            "p": pacote.add(tri.reshape(-1, 3), "<f4"),
            "n": pacote.add(np.round(normais * 127), "i1"),
            "c": pacote.add(np.round(cores).clip(0, 255), "u1")}


def exportar(saida):
    os.makedirs(saida, exist_ok=True)
    pacote = Pacote()
    idx = {"carros": {}, "props": {}}
    for chave in CARROS:
        with np.load(os.path.join(MODELOS, chave + ".npz")) as d:
            idx["carros"][chave] = dict(
                corpo=malha_suave(d, "", pacote),
                rodas=[malha_suave(d, f"r{i}", pacote) for i in range(4)],
                eixos=d["eixos"].tolist(), raios=d["raios"].tolist(),
                frente=[bool(x) for x in d["frente"]])
    with np.load(os.path.join(MODELOS, "props.npz")) as d:
        for chave in sorted({k[:-2] for k in d.files if k.endswith("_v")}):
            v, f, c = d[chave + "_v"], d[chave + "_f"], d[chave + "_c"]
            idx["props"][chave] = {"nv": int(len(f) * 3), "p": pacote.add(v[f].reshape(-1, 3), "<f4"),
                                   "c": pacote.add(c, "u1")}      # one colour per triangle
    with open(os.path.join(saida, "pc.bin"), "wb") as fh:
        fh.write(pacote.dados)
    with open(os.path.join(saida, "pc.json"), "w") as fh:
        json.dump(idx, fh, separators=(",", ":"))
    print("pc.bin", len(pacote.dados) // 1024, "KB")


if __name__ == "__main__":
    exportar(sys.argv[1])
