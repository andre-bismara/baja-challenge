#!/usr/bin/env python3
"""Generates src/dados.h (tracks and cars) and src/malhas.h (car meshes) from the game data."""
import pathlib, subprocess, sys, unicodedata, wave
import numpy as np
AQUI = pathlib.Path(__file__).resolve().parent
ESCALA = 90   # game units per metre
RAIZ = AQUI.parent.parent
sys.path.insert(0, str(AQUI.parent)); sys.path.insert(0, str(AQUI.parent / 'comum'))
from dados_console import CARROS, PISTAS, ORDEM, tracado, obstaculos
from modelos_limpos import modelo, CARROS as MODELOS

def malhas(hd=False, tris=0, far=0, smooth=False):
    """Car meshes (consoles/modelos_limpos.py) as C tables, with the lighting
    baked into each face colour. Faces are grouped so that the renderer can paint
    wheels, body, cabin and extras in the right order."""
    luz = np.array((0.35, 0.85, -0.4)); luz /= np.linalg.norm(luz)
    h = ["/* gerado por gen_dados.py */",
         "typedef struct { unsigned short a, b, c, d; unsigned char r, g, bl; } Face;",
         "typedef struct { int nv, halfW, halfL; short first[8]; short side[4]; const short (*v)[3]; const Face *f; const unsigned char (*g)[9]; } Mesh;"]
    meshes, maxv, maxf = [], 0, 0
    todos = [(n, tris, False) for n in ORDEM] + ([(n, far, True) for n in ORDEM] if far else [])
    for k, (nome, t, longe) in enumerate(todos):
        v, grupos = malha_pc.modelo(nome, t, longe) if t else modelo(nome, hd)
        fs, first = [], [0]
        for g in grupos:
            for idx, cor in g:
                p = v[idx]
                n = np.cross(p[1] - p[0], p[2] - p[0]) + np.cross(p[2] - p[0], p[-1] - p[0])
                n = n / (np.linalg.norm(n) + 1e-9)
                sombra = 0.74 + 0.34 * max(0.0, float(n @ luz))
                q = idx if len(idx) == 4 else idx + [idx[-1]]
                fs.append(list(q) + [min(255, int(x * sombra)) for x in cor])
            first.append(len(fs))
        side = [int(round(max(abs(v[i][0]) for idx, _ in grupos[w] for i in idx) * ESCALA)) *
                (-1 if v[grupos[w][0][0][0]][0] < 0 else 1) for w in range(4)]
        gour = "0"
        if smooth:                       # PS1, as in Gran Turismo: smooth shading and a glint on the bodywork
            body = [i for i, _ in grupos[4]]
            fn = []
            for idx in body:
                p = v[idx]; n = np.cross(p[1] - p[0], p[2] - p[0]); fn.append(n / (np.linalg.norm(n) + 1e-9))
            fn = np.array(fn)
            out = np.sign(sum(float(n @ (v[i].mean(0) - v.mean(0))) for n, i in zip(fn, body))); fn *= out
            near = {}
            for j, idx in enumerate(body):
                for i in idx: near.setdefault(i, []).append(j)
            half = luz + np.array((0, 0.45, -0.9)); half /= np.linalg.norm(half)
            rows = []
            for j, (idx, cor) in enumerate(grupos[4]):
                row = []
                for i in idx[:3]:
                    n = fn[[m for m in near[i] if fn[m] @ fn[j] > 0.55]].sum(0); n /= np.linalg.norm(n) + 1e-9
                    s = 0.82 + 0.42 * max(0.0, float(n @ luz)); glint = 110 * max(0.0, float(n @ half)) ** 14
                    row += [min(255, int(x * s + glint)) for x in cor]
                rows.append(row)
            pad = [[0] * 9] * (len(fs) - first[4] - len(rows))
            h.append(f"static const unsigned char G{k}[{len(rows)}][9] = {{" + ",".join(lista(r) for r in rows) + "};")
            gour = f"G{k}"
        vi = np.round(v * ESCALA).astype(int)
        vi, again = np.unique(vi, axis=0, return_inverse=True)   # faces share corners: transform each only once
        again = again.reshape(-1)
        fs = [[int(again[i]) for i in t[:4]] + t[4:] for t in fs]
        h.append(f"static const short V{k}[{len(vi)}][3] = {{" + ",".join(lista(p) for p in vi.tolist()) + "};")
        h.append(f"static const Face F{k}[{len(fs)}] = {{" + ",".join(lista(t) for t in fs) + "};")
        meshes.append(f"{{{len(vi)},{np.abs(vi[:, 0]).max()},{np.abs(vi[:, 2]).max()},{lista(first)},{lista(side)},V{k},F{k},{gour}}}")
        maxv, maxf = max(maxv, len(vi)), max(maxf, len(fs))
    h.append(f"#define MESH_MAX_V {maxv}\n#define MESH_MAX_F {maxf}")
    h.append(f"static const Mesh MESHES[{len(meshes)}] = {{" + ",".join(meshes) + "};")
    return "\n".join(h) + "\n"


def txt(s): return unicodedata.normalize("NFD", s).encode("ascii", "ignore").decode().upper()
def lista(v): return "{" + ",".join(map(str, v)) + "}"
o = ["/* gerado por gen_dados.py */"]
xyz, mini = [], []
for i, p in enumerate(PISTAS):
    o.append(f"#define HALF{i} {p['largura'] * 40}")
    pts, _ = tracado(p, 256)
    xs, zs = [a[0] for a in pts], [a[2] for a in pts]
    cx, cz = (max(xs) + min(xs)) / 2, (max(zs) + min(zs)) / 2
    esc = 70 / max(max(xs) - min(xs), max(zs) - min(zs))
    # x and z are stored divided by 4; scale: 90 units per metre
    xyz.append("{" + ",".join(lista([round((x - cx) * 90 / 4), round(h * 90), round((z - cz) * 90 / 4)]) for x, h, z in pts) + "}")
    mini.append("{" + ",".join(lista([round((x - cx) * esc), round((cz - z) * esc)]) for x, h, z in pts) + "}")
obs = [obstaculos(i) for i in range(len(PISTAS))]
o.append("typedef struct { unsigned short pos; signed short lat; unsigned char kind; } Obst;")
for i, l in enumerate(obs):         # pos: 1/65536 of a lap; lat: 1/256 of the road half-width
    o.append(f"static const Obst OBST{i}[] = {{" + ",".join(lista((int(u * 65536), round(x * 256), k)) for u, x, k in l) + "};")
o.append("static const Obst *const OBSTS[%d] = {%s};" % (len(PISTAS), ", ".join(f"OBST{i}" for i in range(len(PISTAS)))))
o.append("static const int NOBST[%d]" % len(PISTAS) + " = {" + ",".join(str(len(l)) for l in obs) + "};")
o.append("static const short TRACK_XYZ[%d][256][3]" % len(PISTAS) + " = {" + ",\n".join(xyz) + "};")
import texturas as TX   # consoles/comum/texturas.py: road colours sampled from jogo/texturas
o.append("static const unsigned char ROADTEX[%d][16][3][3]" % len(PISTAS) + " = {" + ",".join("{" + ",".join(lista([lista(c) for c in r]) for r in TX.grade(t)) + "}" for t in range(len(PISTAS))) + "};")
o.append("static const signed char MINI[%d][256][2]" % len(PISTAS) + " = {" + ",\n".join(mini) + "};")
o.append("typedef struct { const char *name, *desc; short top, acc, steer, slide, ngears, gears[6]; "
         "unsigned char r, g, b; short tone; } CarDef;")
desc = ["CUPE CLASSICO - EQUILIBRADO", "FASTBACK - MAIS VELOZ", "COMPACTO - MAIS AGIL", "SEDA DE RALI - TURBO",
        "HIBRIDO - RAPIDO E FIRME", "HIBRIDO - FORCA E AGILIDADE"]
o.append("static const CarDef CARS[6] = {")
base = len(o)
for c, d in zip(CARROS, desc):
    top = c["vel_max"] * 2
    o.append('  {"%s","%s",%d,%d,%d,%d,%d,%s,%d,%d,%d,%d},' % (
        txt(c["nome"]), d, top, round(c["acel"] * 6.4), round(c["direcao"] * 34), round(128 * 5 / c["aderencia"]),
        len(c["marchas"]), lista([round(g * top) for g in c["marchas"]]), *MODELOS[ORDEM[len(o) - base]]["tinta"], round(c["tom"] * 256)))
o.append("};")
import malha_pc   # consoles/comum/malha_pc.py: bodies rebuilt from the PC models
(AQUI / "src" / "malhas.h").write_text(malhas(tris=280, far=100, smooth=True))   # PS1
(AQUI / "src" / "malhas_n64.h").write_text(malhas(tris=420, far=140))              # Nintendo 64
(AQUI / "src" / "hd").mkdir(exist_ok=True)
(AQUI / "src" / "hd" / "malhas.h").write_text(malhas(True))   # Android 1.3.0 (-DHD)


def adpcm(x):
    """Encodes 16-bit samples as looping SPU ADPCM (28 samples per 16-byte block)."""
    filtros = ((0, 0), (60, 0), (115, -52), (98, -55), (122, -60))
    saida, h1, h2 = bytearray(), 0, 0
    blocos = len(x) // 28
    for b in range(blocos):
        melhor = None
        for filtro, (f0, f1) in enumerate(filtros):
            if b == 0 and filtro:               # the loop start cannot depend on history
                break
            for desl in range(13):
                a1, a2, erro, nibs = h1, h2, 0, []
                for s in x[b * 28:b * 28 + 28]:
                    prev = (a1 * f0 + a2 * f1 + 32) >> 6
                    n = max(-8, min(7, round((s - prev) / (1 << (12 - desl)))))
                    r = max(-32768, min(32767, prev + (n << (12 - desl))))
                    erro += (s - r) ** 2
                    nibs.append(n & 15); a2, a1 = a1, r
                if melhor is None or erro < melhor[0]:
                    melhor = (erro, filtro, desl, nibs, a1, a2)
        _, filtro, desl, nibs, h1, h2 = melhor
        flag = 4 if b == 0 else 3 if b == blocos - 1 else 2      # loop start / end+repeat
        saida += bytes([desl | (filtro << 4), flag]) + bytes(nibs[i] | (nibs[i + 1] << 4) for i in range(0, 28, 2))
    return saida


# ---- engine recording, resampled to 22050 Hz
with wave.open(str(RAIZ / "jogo" / "audio_arquivos" / "motor.wav")) as w:
    som = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(float)
alvo = len(som) // 2 // 28 * 28
som = np.interp(np.arange(alvo) * len(som) / alvo, np.arange(len(som)), som, period=len(som))
dados = adpcm([int(v * 0.9) for v in som])
dados += bytes(-len(dados) % 64)                   # DMA transfers are 64-byte multiples
palavras = np.frombuffer(bytes(dados), "<u4")
(AQUI / "src" / "motor.h").write_text(
    "/* gerado por gen_dados.py: jogo/audio_arquivos/motor.wav em ADPCM */\n"
    f"static const unsigned long MOTOR_ADPCM[{len(palavras)}] = {{" + ",".join(f"0x{v:08x}u" for v in palavras) + "};\n")

# ---- length of each CD track in game frames (30 per second)
quadros = []
for n in ("menu", "dunas", "mata", "canion", "cidade", "apocalipse"):
    seg = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                         str(RAIZ / "jogo" / "audio_arquivos" / f"musica_{n}.ogg")]))
    quadros.append(int(seg * 30) + 15)
(AQUI / "src" / "faixas.h").write_text(
    "/* gerado por gen_dados.py */\nstatic const int TRACK_FRAMES[6] = {" + ",".join(map(str, quadros)) + "};\n")
(AQUI / "src" / "dados.h").write_text("\n".join(o) + "\n")
