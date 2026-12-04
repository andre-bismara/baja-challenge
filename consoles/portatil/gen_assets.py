"""Builds assets.h for the handheld versions. Usage: gen_assets.py gb|gg"""
import math, pathlib, re, sys, unicodedata
import numpy as np

AQUI = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
from dados_console import CARROS, ORDEM, PISTAS, CORRIDA, MENU, curvas, obstaculos
# Game Gear: every track and car of the PC game (car frames live in banked ROM)
sys.path.insert(0, str(AQUI.parent / "comum"))
from texturas import cores as cores_pista
from sprites_carros import renderizar_nitido as renderizar, indexar, prop

GG = sys.argv[1] == "gg"
LINES, HORIZON = 88, 56
out = []


def arr(tipo, nome, vals, dims=None):
    d = dims or f"[{len(vals)}]"
    def f(v):
        return "{" + ",".join(f(x) for x in v) + "}" if isinstance(v, (list, tuple)) else str(int(v))
    out.append(f"static const {tipo} {nome}{d} = {f(vals)};")


def tile(get):
    """8x8 tile in the native format; get(x, y) -> colour index."""
    b = []
    for y in range(8):
        for p in range(4 if GG else 2):
            b.append(sum(((int(get(x, y)) >> p) & 1) << (7 - x) for x in range(8)))
    return b


def prop_pc(tipo, pista, t):
    """PC scenery of the two night tracks: lamp post (city), dead trunk (ruins)."""
    if tipo == 1 or pista < 3:
        return prop(tipo, min(pista, 2), t)
    im = np.zeros((t, t), np.uint8); u = t // 8
    im[u:t, 3*u:4*u+u//2] = 1 if pista == 3 else 3
    if pista == 3:
        im[0:2*u, 2*u:7*u] = 1; im[u:2*u, 5*u:7*u] = 2
    else:
        for k in range(3*u):
            im[4*u-k, 3*u-k] = 1; im[5*u-k, 4*u+k] = 2
    return im

# ---------------------------------------------------------------- background tiles
bg, achados = [], {}
def novo(t):
    k = tuple(t)
    if k not in achados:
        achados[k] = len(bg)
        bg.append(t)
    return achados[k]

# colour indices: Mega Drive style palette cycling on Game Gear, per-line shades on Game Boy
CEU, TXT = (14, 15) if GG else (0, 3)
novo(tile(lambda x, y: CEU))
game = (AQUI.parent / "ps1" / "src" / "game.c").read_text()
chars = re.search(r'FONT_CHARS\[\] = "(.*?)";', game).group(1)
body = game[game.index("FONT[][7] = {") + 13:]
glyphs = {c: list(map(int, g.split(","))) for c, g in zip(chars, re.findall(r"\{([\d,]+)\}", body))}
fonte = [0] * 96
for ch, g in glyphs.items():
    if not 32 < ord(ch) < 128: continue
    fonte[ord(ch) - 32] = novo(tile(lambda x, y: TXT if 0 <= y - 0 < 7 and 1 <= x < 6 and g[y] >> (5 - x) & 1 else CEU))
if ">" not in glyphs:
    seta = (".....", "#....", ".#...", "..#..", ".#...", "#....", ".....")
    fonte[ord(">") - 32] = novo(tile(lambda x, y: TXT if y < 7 and 1 <= x < 6 and seta[y][x - 1] == "#" else CEU))
arr("uint8_t", "FONT_TILE", fonte)

# distant hills on the last sky row
morros = []
for i in range(4):
    def h(x, y, i=i):
        alto = 2 + 3 * (1 + math.sin((i * 8 + x) / 32 * math.tau))
        return (0 if GG else 2) if y >= 8 - alto else CEU
    morros.append(novo(tile(h)))
arr("uint8_t", "HILL_TILE", morros)

# the straight road in perspective: 256 x 88, centred at x = 128
fase = [int((600 / (n + 5))) & 3 for n in range(1, LINES + 1)]
img = np.zeros((LINES, 256), np.uint8)
for n in range(1, LINES + 1):
    p = fase[n - 1] if GG else 0
    meia = n * 5 * 96 / 512
    borda = max(1.0, meia * 0.12)
    for x in range(256):
        d = abs(x + 0.5 - 128)
        if d < meia - borda:
            c = 5 + p if GG else 2
            if d < meia * 0.025 and n > 6: c = 13 if GG else 0
            elif GG and abs(d - meia * 0.45) < meia * 0.07: c = 5 + ((p + 2) & 3)
        elif d < meia + 0.5:
            c = 9 + p if GG else 3
        else:
            c = 1 + p if GG else 1
            if not GG and (x * 1103515245 + n * 12345 + x * n * 97) % 61 == 0: c = 2
        img[n - 1, x] = c
mapa = []
for ty in range(LINES // 8):
    mapa.append([novo(tile(lambda x, y: img[ty * 8 + y, tx * 8 + x])) for tx in range(32)])
arr("uint8_t", "ROAD_MAP", mapa, "[11][32]")
print("background tiles:", len(bg), file=sys.stderr)
assert len(bg) <= 256
arr("uint8_t", "BG_TILES", [b for t in bg for b in t])
out.append(f"#define BG_COUNT {len(bg)}")

# ---------------------------------------------------------------- sprites (8x16 mode)
def blocos(im, w, h):
    """Tiles of a w x h picture in 8x16 sprite order."""
    r = []
    for ry in range(0, h, 16):
        for cx in range(0, w, 8):
            for dy in (0, 8):
                r += tile(lambda x, y: im[ry + dy + y, cx + x])
    return r

brutos = []
for nome in ORDEM:
    brutos += [renderizar(nome, 32)] + [renderizar(nome, 32, a) for a in (45, 90, 135, 180)]
    brutos += [renderizar(nome, 16), renderizar(nome, 8)]
if GG:
    soltos = []
    for pista in range(5):
        for tipo in (0, 1):
            for t in (16, 8):
                im = prop_pc(tipo, pista, t)
                cores = [((0,0,0),(32,96,32),(64,160,64),(112,72,40),(192,144,96)),
                         ((0,0,0),(0,68,0),(34,136,34),(96,80,64),(160,144,128)),
                         ((0,0,0),(96,96,32),(160,160,64),(112,40,24),(176,88,56)),
                         ((0,0,0),(80,80,96),(255,224,112),(72,72,88),(128,128,160)),
                         ((0,0,0),(56,40,32),(112,80,56),(80,64,56),(136,112,96))][pista]
                rgba = np.zeros((t, t, 4), np.uint8)
                for k in range(1, 5): rgba[im == k] = (*cores[k], 255)
                soltos.append(rgba)
    paleta, idx = indexar(brutos + soltos, 15)
    carros_i, props_i = idx[:len(brutos)], idx[len(brutos):]
    arr("uint16_t", "SPR_PAL", [0] + [(r >> 4) | (g >> 4) << 4 | (b >> 4) << 8 for r, g, b in paleta])
else:
    carros_i = []
    for im in brutos:
        lum = im[..., :3].astype(float) @ (0.3, 0.55, 0.15)
        c = np.where(lum > 120, 1, np.where(lum > 55, 2, 3))
        carros_i.append(np.where(im[..., 3] > 0, c, 0).astype(np.uint8))
    props_i = []
    for pista in range(5):
        for tipo in (0, 1):
            for t in (16, 8):
                im = prop(tipo, pista, t)
                props_i.append(np.array([0, 3, 2, 3, 2], np.uint8)[im])

def baixo(im, w):                     # picture placed at the bottom of a w x 16 block
    r = np.zeros((16, w), np.uint8)
    r[16 - im.shape[0]:, :im.shape[1]] = im
    return r

grandes, medios, longe = [], [], []
for k in range(6):
    r, a, b, c, d, m, f = carros_i[k * 7:k * 7 + 7]
    quadros = [r, a, b, c, d] + ([a[:, ::-1], b[:, ::-1], c[:, ::-1]] if GG else [])
    grandes += [x for q in quadros for x in blocos(q, 32, 32)]
    medios += blocos(m, 16, 16)
    longe += blocos(baixo(f, 8), 8, 16)
for n, parte in enumerate((grandes[:16384], grandes[16384:])):    # banks 2 and 3
    (AQUI / f"carros{n}.c").write_text(f"#pragma bank {n + 2}\n#include <stdint.h>\nconst uint8_t CAR_BIG{n}[{len(parte)}] = {{" + ",".join(map(str, parte)) + "};\n")
road = []
for i in range(5):
    c = cores_pista(i, 4)
    road.append([(r >> 4) | (g >> 4) << 4 | (b >> 4) << 8 for r, g, b in (c[2], c[1])])
arr("uint16_t", "ROAD_COL", road, "[5][2]")
arr("uint8_t", "CAR_MID", medios)
arr("uint8_t", "CAR_FAR", longe)
out.append(f"#define BIG_FRAMES {8 if GG else 5}")
objs = []
for pista in range(5):
    for tipo in (0, 1):
        g, p = props_i[pista * 4 + tipo * 2], props_i[pista * 4 + tipo * 2 + 1]
        objs += blocos(g, 16, 16) + blocos(baixo(p, 8), 8, 16)      # 4 + 2 tiles
arr("uint8_t", "PROPS", objs)

# ---------------------------------------------------------------- tables
arr("uint8_t", "BEND", [(LINES - n) ** 2 * 127 // ((LINES - 1) ** 2) for n in range(1, LINES + 1, 2)])
arr("uint8_t", "DEPTH", [int(2400 / (n + 5)) & 255 for n in range(1, LINES + 1, 2)])
# screen line (1..88) of an object `d` lap units ahead, in steps of 8
arr("uint8_t", "LINE_OF_Z", [max(1, min(LINES, int(LINES * 74 / (74 + z * 8)))) for z in range(256)])
arr("int8_t", "CURVES", [curvas(p, 24) for p in PISTAS], "[5][24]")
arr("uint16_t", "JUMPS", [([int(s[0] * 24576) for s in p["saltos"]] + [0, 0, 0])[:3] for p in PISTAS], "[5][3]")
listas = [obstaculos(i) for i in range(5)]
n = max(map(len, listas))
out.append(f"#define MAX_OBST {n}")
out.append("typedef struct { uint16_t pos; int16_t x; uint8_t kind; } Obst;")
arr("Obst", "OBSTS", [[(int(u * 24576), round(x * 1536), k) for u, x, k in l] + [(65535, 0, 0)] * (n - len(l)) for l in listas], f"[5][{n}]")
arr("uint8_t", "NOBST", [len(l) for l in listas])
arr("uint16_t", "CAR_TOP", [c["vel_max"] * 2 for c in CARROS])
arr("uint8_t", "CAR_ACC", [round(c["acel"] * 3.2) for c in CARROS])
arr("uint8_t", "CAR_STEER", [round(c["direcao"] * 44) for c in CARROS])
arr("uint8_t", "CAR_SLIDE", [round(128 * 5.0 / c["aderencia"]) for c in CARROS])

def txt(s): return unicodedata.normalize("NFD", s).encode("ascii", "ignore").decode().upper()
out.append("static const char * const NAMES[5] = {" + ",".join(f'"{txt(p["nome"])}"' for p in PISTAS) + "};")
out.append("static const char * const CAR_NAMES[6] = {" + ",".join(f'"{txt(c["nome"])}"' for c in CARROS) + "};")

# ---------------------------------------------------------------- music and engine pitch
def reg(hz):
    if GG: return max(1, min(1023, round(3579545 / (32 * hz))))
    return max(0, min(2047, round(2048 - 131072 / hz)))

def nota(midi, oitava=0):
    return 0 if not midi else reg(440 * 2 ** ((midi + oitava - 69) / 12))

# Songs: whole transcriptions of the PC songs (consoles/comum/notas.py), 3 bytes a step (bass, lead, drum) in banks 4 and 5.
import sys
sys.path.insert(0, str(AQUI.parent / "comum"))
from notas import MUSICAS as NOTAS
def tabela_reg(lo): 
    r = []
    for n in range(128):
        while 0 < n < lo: n += 12
        r.append(reg(440 * 2 ** ((max(n, lo) - 69) / 12)))
    return r
arr("uint16_t", "NOTE_REG", tabela_reg(45))
musicas = []
for banco, nomes in ((4, ("menu", "dunas", "mata")), (5, ("canion", "cidade", "apocalipse"))):
    c = [f"#pragma bank {banco}", "#include <stdint.h>"]
    for nome in nomes:
        m = NOTAS[nome]
        d = [v for t in zip(m["baixo"], m["melodia"], m["bateria"]) for v in t]
        c.append(f"const uint8_t SONG_{nome}[{len(d)}] = {{" + ",".join(map(str, d)) + "};")
        musicas.append((nome, banco, len(m["baixo"]), round(60 * 60 / m["bpm"] / 4 * 16)))
    assert sum(len(NOTAS[n]["baixo"]) * 3 for n in nomes) <= 16384
    (AQUI / f"musica{banco}.c").write_text("\n".join(c) + "\n")
out += [f"extern const uint8_t SONG_{n}[];" for n, *_ in musicas]
out.append("static const uint8_t *const SONG_AT[6] = {%s};" % ",".join(f"SONG_{n}" for n, *_ in musicas))
for k, tipo, nome in ((1, "uint8_t", "SONG_BANK"), (2, "uint16_t", "SONG_LEN"), (3, "uint16_t", "SONG_TEMPO")):
    arr(tipo, nome, [m[k] for m in musicas])
# Intro video: 40 pictures (4 a second) of 112x64, 16 colours each: palette (32 bytes) + 112 tiles, 4 a bank, banks 6..15
from PIL import Image
for g in range(10):
    c = [f"#pragma bank {6 + g}", "#include <stdint.h>"]
    d = []
    for i in range(g * 4, g * 4 + 4):
        im = Image.new("RGB", (112, 64))
        im.paste(Image.open(AQUI.parents[1] / f"jogo/intro/q{i * 5:03d}.jpg").convert("RGB").resize((112, 63), Image.LANCZOS), (0, 0))
        q = im.quantize(15, kmeans=3, dither=Image.Dither.FLOYDSTEINBERG)
        pal = (q.getpalette() + [0] * 45)[:45]
        base = Image.new("P", (1, 1)); base.putpalette([min(15, round(v / 17)) * 17 for v in pal] + [0] * 723)
        q = im.quantize(palette=base, dither=Image.Dither.FLOYDSTEINBERG)
        pal = base.getpalette()[:45]
        px = np.asarray(q, np.uint8); px = np.where(px > 14, 0, px + 1)
        for col in [0] + [pal[k*3] // 17 | (pal[k*3+1] // 17) << 4 | (pal[k*3+2] // 17) << 8 for k in range(15)]:
            d += [col & 255, col >> 8]
        for t in px.reshape(8, 8, 14, 8).transpose(0, 2, 1, 3).reshape(112, 8, 8):
            for row in t:
                d += [int(sum(((int(row[x]) >> p) & 1) << (7 - x) for x in range(8))) for p in range(4)]
    c.append(f"const uint8_t INTRO{g}[{len(d)}] = {{" + ",".join(map(str, d)) + "};")
    (AQUI / f"intro{g}.c").write_text("\n".join(c) + "\n")
    out.append(f"extern const uint8_t INTRO{g}[];")
out.append("static const uint8_t *const INTRO_AT[10] = {%s};" % ",".join(f"INTRO{g}" for g in range(10)))
tons = []
for c in CARROS:
    tons.append([reg((115 if GG else 70) * c["tom"] * (1 + 2.6 * ((k / 64 * 4) % 1 * 0.55 + k / 64 * 0.45))) for k in range(64)])
arr("uint16_t", "ENGINE", tons, "[6][64]")

(AQUI / "assets.h").write_text("\n".join(out) + "\n")
