#!/usr/bin/env python3
"""Assets of the SNES HiROM port, all from the PC game data: Mode 7 maps of the 5 tracks,
car sprites rendered from the car models and per-angle HDMA perspective tables."""
import math, pathlib, sys
import numpy as np
from PIL import Image, ImageDraw
AQUI = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent)); sys.path.insert(0, str(AQUI.parent / "comum"))
from dados_console import PISTAS, CARROS, ORDEM, tracado, obstaculos
from audio16 import ARQUIVOS, brr, decodificar, motor, tabela_motor
from sprites_carros import renderizar_nitido as renderizar, indexar, prop
RAIZ = AQUI.parent.parent
B = AQUI / "build"; B.mkdir(exist_ok=True)
rng = np.random.default_rng(1)

def bgr(c): r, g, b = (int(v) for v in c[:3]); return (r >> 3) | (g >> 3) << 5 | (b >> 3) << 10
def words(v): return np.array(v, "<u2").tobytes()

def kmeans(x, k, passos=8):
    c = x[rng.choice(len(x), k, replace=False)].copy()
    for _ in range(passos):
        d = (x ** 2).sum(1)[:, None] - 2 * x @ c.T + (c ** 2).sum(1)[None]
        a = d.argmin(1)
        for i in range(k):
            m = a == i
            c[i] = x[m].mean(0) if m.any() else x[d.min(1).argmax()]
    return c, a

starts, skies, palettes, maps = [], [], [], []
grades, rotas, passo, cena = [], [], [], []
for i, p in enumerate(PISTAS):
    pts, _ = tracado(p, 900)
    xz = np.array([(x, z) for x, _, z in pts])
    lo, hi = xz.min(0), xz.max(0)
    esc = 880 / (hi - lo).max()                      # texels per metre
    q = (xz - (lo + hi) / 2) * (esc, -esc) + 512     # north is up
    larg = p["largura"] * esc * 1.45             # wider than the PC: easier on a small screen
    chao = np.array(p["cor_chao"][:3], float)
    ruido = rng.integers(-1, 2, (128, 128)).repeat(8, 0).repeat(8, 1) * 7
    xadrez = (np.indices((1024, 1024)) // 64).sum(0) % 2 * 10
    img = np.clip(chao + (ruido + xadrez - 5)[..., None], 0, 255).astype(np.uint8)
    im = Image.fromarray(img); d = ImageDraw.Draw(im)
    n = len(q)
    def faixa(w, cor, a, b):
        t = q[b % n] - q[a % n]; t /= np.linalg.norm(t); nv = np.array((-t[1], t[0])) * w / 2
        d.polygon([tuple(v) for v in (q[a % n] + nv, q[b % n] + nv, q[b % n] - nv, q[a % n] - nv)], fill=cor)
    for k in range(n):
        faixa(larg + 12, (240, 240, 240) if (k // 6) & 1 else (200, 30, 30), k, k + 2)
    mask = Image.new("L", (1024, 1024), 0); md = ImageDraw.Draw(mask)
    for k in range(n):
        md.line([tuple(q[k]), tuple(q[(k + 1) % n])], fill=255, width=int(larg))
        md.ellipse([*(q[k] - larg / 2), *(q[k] + larg / 2)], fill=255)
    tex = Image.open(RAIZ / p["textura"]).convert("RGB").resize((128, 128), Image.BOX)
    piso = Image.new("RGB", (1024, 1024))
    for y in range(0, 1024, 128):
        for x in range(0, 1024, 128): piso.paste(tex, (x, y))
    im.paste(piso, (0, 0), mask); d = ImageDraw.Draw(im)
    for k in range(0, n, 10): faixa(2.5, (235, 215, 120), k, k + 4)
    t = q[1] - q[0]; t /= np.linalg.norm(t); nv = np.array((-t[1], t[0]))
    for a in range(-int(larg // 2), int(larg // 2), 4):
        for r in (0, 1):
            c = q[0] + nv * (a + 2) + t * r * 4
            d.rectangle([*(c - 2), *(c + 2)], fill=(250, 250, 250) if (a // 4 + r) & 1 else (20, 20, 20))
    grades.append((np.array(mask.resize((128, 128), Image.BOX)) > 100).astype(np.uint8).tobytes())
    w = q[(np.arange(129) % 128) * n // 128]
    tg = np.roll(w[:128], -1, 0) - np.roll(w[:128], 1, 0); tg /= np.linalg.norm(tg, axis=1)[:, None]
    nv = np.stack((-tg[:, 1], tg[:, 0]), 1); nv = np.vstack((nv, nv[:1]))
    rotas.append([np.round(w + nv * larg * f).astype(int) & 1023 for f in (-0.27, 0.27, 0.0)])
    passo.append(float(np.linalg.norm(np.diff(w, axis=0), axis=1).mean()))
    obs = []
    for u, lat, kind in obstaculos(i):
        k = int(u * n); tv = q[(k + 1) % n] - q[k]; tv /= np.linalg.norm(tv)
        o = q[k] + np.array((-tv[1], tv[0])) * lat * larg / 2
        obs.append((int(u * 128), int(o[0]) & 1023, int(o[1]) & 1023, kind))
    cena.append(obs)
    # grain: sandy ground and gravel road instead of flat blocks (its own generator: the rest stays as before)
    a = np.array(im, float); r = np.random.default_rng(20 + i)
    estrada = np.array(mask) > 100
    g = r.normal(0, 1, (512, 512)).repeat(2, 0).repeat(2, 1)
    a += g[..., None] * np.where(estrada, 11, 6)[..., None]
    s = r.random((1024, 1024))
    a[(s < .002) & ~estrada] *= .75; a[(s < .004) & estrada] *= 1.4
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    pal_im = im.quantize(127, method=Image.Quantize.MEDIANCUT)
    pal = np.array(pal_im.getpalette()[:127 * 3]).reshape(-1, 3)
    pix = np.array(pal_im)
    rgb = pal[pix].astype(np.float32)
    tiles = rgb.reshape(128, 8, 128, 8, 3).swapaxes(1, 2).reshape(16384, 192)
    cent, idx = kmeans(tiles, 256)
    cent = cent.reshape(256 * 64, 3)
    chars = ((cent ** 2).sum(1)[:, None] - 2 * cent @ pal.T.astype(np.float32) + (pal ** 2).sum(1)[None]).argmin(1) + 1
    vram = np.empty(32768, np.uint8); vram[0::2] = idx; vram[1::2] = chars
    maps.append(vram.tobytes())
    sky = {0: (240, 170, 110), 1: (130, 190, 240), 2: (230, 140, 90), 3: (16, 20, 52), 4: (96, 56, 48)}[i]
    skies.append(bgr(sky))
    pl = [bgr(sky)] + [bgr(c) for c in pal]
    palettes.append(words(pl + [0] * (128 - len(pl))))
    h = math.atan2(t[0], -t[1]) / math.tau * 65536
    s = q[0] - t * 6
    starts.append((int(s[0]), int(s[1]), int(h) & 0xFFFF))
    im.resize((256, 256)).save(B / f"mapa{i}.png")

# ---- cars: one 128 tile block (8 rows of 16): 64px, 32px, 20px and 12px; 4x4 tiles left free for the font
def tile4(t):
    out = bytearray()
    for par in (0, 2):
        for y in range(8):
            for pl in (par, par + 1):
                out.append(sum(((int(t[y, x]) >> pl) & 1) << (7 - x) for x in range(8)))
    return bytes(out)
carros, cpal = [], []
for nome in ORDEM:
    pal, ims = indexar([renderizar(nome, t) for t in (64, 32, 20, 12)], 15)
    folha = np.zeros((64, 128), np.uint8)
    folha[:, :64] = ims[0]
    folha[:32, 64:96] = ims[1]
    folha[12:32, 102:122] = ims[2]
    folha[52:64, 74:86] = ims[3]
    carros.append(b"".join(tile4(folha[y:y + 8, x:x + 8]) for y in range(0, 64, 8) for x in range(0, 128, 8)))
    cpal.append(words([0] + [bgr(c) for c in pal]))

# ---- HUD font (the 5x7 font of the console core), 32 tiles: two 4x4 holes
game = (AQUI.parent / "ps1" / "src" / "game.c").read_text()
import re
chars = re.search(r'FONT_CHARS\[\] = "(.*?)";', game).group(1)
corpo = game[game.index("FONT[][7] = {") + 13:]
glifos = {c: list(map(int, g.split(","))) for c, g in zip(chars, re.findall(r"\{([\d,]+)\}", corpo))}
HUD = "0123456789/VPFIMKHACELNORSTU>BJG"
assert len(HUD) == 32
fonte = bytearray()
for ch in HUD:
    t = np.zeros((8, 8), np.uint8)
    if ch == "/":
        for y in range(7): t[y, 5 - y * 4 // 6] = 1
    elif ch != " ":
        for y in range(7):
            for x in range(5):
                if glifos[ch][y] >> (4 - x) & 1: t[y, x + 1] = 1
    t[1:][(t[:-1] == 1) & (t[1:] == 0)] = 2          # drop shadow
    fonte += tile4(t)
(B / "fonte.bin").write_bytes(fonte)

# ---- perspective: per angle two HDMA tables (M7A/M7B and M7C/M7D), lines 64..223
N = 128
def tabela(f):
    r = bytearray([64, 0, 0, 0, 0])
    for a, b in ((64, 191), (191, 224)):
        r.append(0x80 | (b - a))
        for y in range(a, b):
            r += np.array(f(y), "<i2").tobytes()
    r.append(0)
    return bytes(r)
persp = []
for k in range(N):
    th = math.tau * k / N; s, c = math.sin(th), math.cos(th)
    lat = lambda y: 28 / (y - 48)
    ver = lambda y: lat(y) * 160 / (256 - y)
    q8 = lambda v: int(round(v * 256))
    persp.append(tabela(lambda y: (q8(c * lat(y)), q8(-s * ver(y)))) + tabela(lambda y: (q8(s * lat(y)), q8(c * ver(y)))))
TAM = len(persp[0]) // 2

# ---- banks: C1..C3 maps (2 per bank), C4 cars, C5..C7 perspective (50 angles per bank)
inc = []
def banco(n, nome, partes):
    dados = b"".join(partes); assert len(dados) <= 65536, nome
    (B / f"{nome}.bin").write_bytes(dados)
    inc.append(f'.segment "B{n}"\n{nome}: .incbin "build/{nome}.bin"')
for j in range(3): banco(j + 1, f"maps{j}", maps[j * 2:j * 2 + 2])
banco(4, "cars", carros)
for j in range(2): banco(8 + j, f"grids{j}", grades[j * 4:j * 4 + 4])
for j in range(3): banco(5 + j, f"persp{j}", persp[j * 50:(j + 1) * 50])
def tab(nome, v, tipo=".word"): inc.append(f"{nome}: {tipo} " + ",".join(map(str, v)))
inc.append('.segment "CODE"')
tab("start_x", [s[0] for s in starts]); tab("start_y", [s[1] for s in starts]); tab("start_h", [s[2] for s in starts])
tab("map_lo", [f".loword(maps{i//2}+{(i%2)*32768})" for i in range(5)])
tab("map_bank", [f"^maps{i//2}" for i in range(5)], ".byte")
tab("car_lo", [f".loword(cars+{i*4096})" for i in range(6)])
tab("persp_lo", [f".loword(persp{k//50}+{(k%50)*TAM*2})" for k in range(N)])
tab("persp_bank", [f"^persp{k//50}" for k in range(N)], ".byte")
inc.append(f"PERSP_HALF = {TAM}")
(B / "pals.bin").write_bytes(b"".join(palettes)); (B / "cpal.bin").write_bytes(b"".join(cpal))
inc.append('pals: .incbin "build/pals.bin"\ncpals: .incbin "build/cpal.bin"')
tab("sine", [int(round(math.sin(math.tau * i / 256) * 256)) & 0xFFFF for i in range(320)])
inc.append('fonte: .incbin "build/fonte.bin"')
tab("grid_lo", [f".loword(grids{i//4}+{(i%4)*16384})" for i in range(5)])
tab("grid_bank", [f"^grids{i//4}" for i in range(5)], ".byte")
for i in range(5):
    for l in range(3):
        tab(f"wx{i}_{l}", rotas[i][l][:, 0]); tab(f"wy{i}_{l}", rotas[i][l][:, 1])
tab("way_x", [f"wx{i}_{l}" for i in range(5) for l in range(3)])
tab("way_y", [f"wy{i}_{l}" for i in range(5) for l in range(3)])
top = [round(c["vel_max"] / 150 * 0x300) for c in CARROS]
tab("car_top", top)
tab("car_acc", [round(c["acel"] * 0.65) for c in CARROS])
tab("car_turn", [round(c["direcao"] * 330) for c in CARROS])
tab("rival_spd", [round(top[c] / passo[i]) for i in range(5) for c in range(6)])
f = [max(1, i) for i in range(512)]
tab("ytab", [min(255, round(48 + 4480 / v)) for v in f], ".byte")
tab("xtab", [min(2047, round(160 * 256 / v)) for v in f])
# ---- scenery sprites (tree/cactus/lamp and rock), 32 and 16 px, one palette per track
def prop_pc(tipo, pista, t):
    if tipo == 1 or pista < 3: return prop(tipo, min(pista, 2), t)
    im = np.zeros((t, t), np.uint8); u = t // 8
    im[u:t, 3*u:4*u+u//2] = 1 if pista == 3 else 3
    if pista == 3:
        im[0:2*u, 2*u:7*u] = 1; im[u:2*u, 5*u:7*u] = 2
    else:
        for k in range(3*u): im[4*u-k, 3*u-k] = 1; im[5*u-k, 4*u+k] = 2
    return im
CORES = [((32,96,32),(64,160,64),(112,72,40),(192,144,96)), ((0,68,0),(34,136,34),(96,80,64),(160,144,128)),
         ((96,96,32),(160,160,64),(112,40,24),(176,88,56)), ((80,80,96),(255,224,112),(72,72,88),(128,128,160)),
         ((56,40,32),(112,80,56),(80,64,56),(136,112,96))]
big, small, ppal = bytearray(), bytearray(), bytearray()
for i in range(5):
    for tipo in (0, 1):
        for t, dest in ((32, big), (16, small)):
            im = prop_pc(tipo, i, t)
            for y in range(0, t, 8):
                for x in range(0, t, 8): dest += tile4(im[y:y + 8, x:x + 8])
    ppal += words([0] + [bgr(c) for c in CORES[i]] + [0] * 11)
(B / "props.bin").write_bytes(big); (B / "props16.bin").write_bytes(small); (B / "ppal.bin").write_bytes(ppal)
inc.append('props: .incbin "build/props.bin"\nprops16: .incbin "build/props16.bin"\nppals: .incbin "build/ppal.bin"')
for i in range(5):
    o = cena[i]
    tab(f"ox{i}", [a[1] for a in o]); tab(f"oy{i}", [a[2] for a in o]); tab(f"ok{i}", [a[3] for a in o])
    tab(f"of{i}", [next((j for j, a in enumerate(o) if a[0] >= w), 0) * 2 for w in range(128)])
for nome in ("ox", "oy", "ok", "of"): tab(nome + "_t", [f"{nome}{i}" for i in range(5)])
tab("onum", [len(o) * 2 for o in cena])
saltos = []
for p_ in PISTAS: saltos += ([int(a[0] * 128) for a in p_["saltos"]] + [999] * 3)[:3]
tab("jump_t", saltos)

# ---- sound: the SPC700 driver of the shipped SNES build, engine recording, whole songs
fonte_snd = (AQUI.parent / "snes" / "gen_assets.py").read_text()
ns = {}
exec(fonte_snd[fonte_snd.index("def spc():"):fonte_snd.index("# audio RAM image")], ns)
pr = ns["spc"]()
img = pr + [0] * (0x100 - len(pr))
img += [0] * (0x140 - len(img)); img += [0xB3] + [0x77]*4 + [0x99]*4         # square at $0340
img += [0] * (0x200 - len(img)); img += list(brr(motor(8000, 5456) * 11000, loop=True))
# instruments for the sequencer, from $2000: lead, bass, chord pad (64-sample loops), kick and snare
def onda(amp): t = np.arange(64) / 64; w = sum(a * np.sin(2 * np.pi * (h + 1) * t) for h, a in enumerate(amp)); return w / np.abs(w).max() * 12000
tk = np.arange(2400) / 16000; rs = np.random.default_rng(3)
kick = np.sin(2 * np.pi * (45 * tk + 4 * (1 - np.exp(-tk * 30)))) * np.exp(-tk * 22) * 15000
snare = (rs.uniform(-1, 1, 2400) * .8 + np.sin(2 * np.pi * 190 * tk) * .5) * np.exp(-tk * 28) * 11000
img += [0] * (0x1E00 - len(img)); dirs = [(0x0340, 0x0340), (0x0400, 0x0400), (0x1000, 0x1000)]
for w, laco in ((onda((1, .5, .33, .25, .2, .12, .1)), True), (onda((1, .6, .15, .1)), True), (onda((1, 0, .3, 0, .1)), True), (kick, False), (snare, False)):
    d = bytearray(brr(w, loop=laco))
    if not laco: d[-9] |= 1
    dirs.append((0x200 + len(img), 0x200 + len(img))); img += list(d)
for k, (a, l) in enumerate(dirs): img[0x100 + k * 4:0x104 + k * 4] = [a & 255, a >> 8, l & 255, l >> 8]
if (len(img) + 1) & 255 == 0: img.append(0)
(B / "spc.bin").write_bytes(bytes(img))
inc.append('.segment "B10"\nspc_image: .incbin "build/spc.bin"\n.segment "CODE"\n' + f"SPC_LEN = {len(img)}")
et = []
for c in CARROS:
    t = tabela_motor([c], 0x400)
    et += [t[min(63, int(k * 16 * 300 / 768 / 8))] for k in range(64)]
tab("engine_tab", et)
# Whole songs: each is cut into pieces of two beats; the pieces that sound closest to an earlier one are not
# stored again, the sequence table just plays the earlier one. Song 5 is the intro sound.
def pedacos(a):
    on = np.maximum(np.diff(np.array([np.abs(a[i:i + 200]).mean() for i in range(0, len(a) - 200, 200)])), 0)
    on -= on.mean()
    lag = max(range(20, 41), key=lambda L: float(on[L:] @ on[:-L]))       # 0.4 .. 0.8 s a beat
    n = max(1, round(lag * 200 * 2 / 48)) * 48
    return n, [np.pad(a[i:i + n], (0, n - len(a[i:i + n]))) for i in range(0, len(a), n)]
def assinatura(c):
    m = np.log1p(np.abs(np.array([np.fft.rfft(p * np.hanning(len(p)), 512 if len(p) < 512 else None)[:len(p) // 2]
                                  for p in np.array_split(c, 16)])) / 200)
    return m.ravel()
musicas, cand, total = [], [], 0
for nome in ("intro",):
    arq = AQUI.parents[1] / "jogo/intro/intro.ogg" if nome == "intro" else ARQUIVOS / f"musica_{nome}.ogg"
    n, ps = pedacos(np.asarray(decodificar(arq, 10000, 0.55), float))
    sig = [assinatura(p) for p in ps]
    k = len(musicas)
    for i in range(1, len(ps)):
        total += n // 16 * 9
        if nome != "intro":
            d, j = min((np.abs(sig[i] - sig[j]).mean() / (np.abs(sig[i]).mean() + 1e-9), j) for j in range(i))
            cand.append((d, k, i, j))
    total += n // 16 * 9
    musicas.append((n, ps))
troca, fontes, pior = {}, set(), 0.0
for d, k, i, j in sorted(cand):
    if total <= 0x300000: break
    if (k, i) in fontes or (k, j) in troca: continue
    troca[(k, i)] = j; fontes.add((k, j)); total -= musicas[k][0] // 16 * 9; pior = d
musica, seq, ini, fim, tam = bytearray(), [], [], [], []
for k, (n, ps) in enumerate(musicas):
    ini.append(len(seq) * 4); onde = {}
    for i, p in enumerate(ps):
        if (k, i) in troca: seq.append(onde[troca[(k, i)]]); continue
        d = bytearray(brr(p))
        assert len(d) == n // 16 * 9
        d[0::9] = bytes(x & 0xFC for x in d[0::9])
        onde[i] = 0xD00000 + len(musica); musica += d; seq.append(onde[i])
    fim.append(len(seq) * 4); tam.append(n // 16 * 9)
    print("song", k, "pieces", len(ps), "reused", sum(1 for t in troca if t[0] == k), "seconds", round(len(ps) * n / 10000, 1))
print("music bytes", len(musica), "worst reuse distance", round(float(pior), 3))
assert len(musica) <= 0x300000
(B / "musica.bin").write_bytes(musica)
ini, fim, tam = ini * 6, fim * 6, tam * 6
# ---- the five race songs as notes (consoles/comum/notas.py): 4 bytes a step (bass, lead, chord, drum), kept in ROM after the intro
import sys
sys.path.insert(0, str(AQUI.parent / "comum"))
from notas import MUSICAS
sq, passos, tempos = [], [], []
for nome in ("dunas", "mata", "canion", "cidade", "apocalipse"):
    m = MUSICAS[nome]
    sq.append(f"${0xD00000 + len(musica):06X}"); passos.append(len(m["baixo"])); tempos.append(round(3600 / m["bpm"] / 4 * 256))
    musica += bytes(v for t in zip(m["baixo"], m["melodia"], m["acorde"], m["bateria"]) for v in t)
(B / "musica.bin").write_bytes(musica)
tab("seq_ini", sq, ".dword"); tab("seq_n", passos); tab("seq_tempo", tempos)
tab("seq_pitch", [min(0x3FFF, round(440 * 2 ** ((n - 69) / 12) * 8.192)) for n in range(128)])
for nome, v in (("song_start", ini), ("song_end", fim), ("song_len", tam)): tab(nome, [f"${x:06X}" for x in v], ".dword")
tab("songseq", [f"${x:06X}" for x in seq], ".dword")
# ---- intro video: 60 frames (6 a second) of 96x56, 8 bit with one palette, drawn by Mode 7 (B11..B15)
from PIL import Image
quadros = []
for i in range(60):
    im = Image.new("RGB", (96, 56))
    im.paste(Image.open(AQUI.parents[1] / f"jogo/intro/q{i * 200 // 60:03d}.jpg").convert("RGB").resize((96, 54), Image.LANCZOS), (0, 1))
    quadros.append(im)
todos = Image.new("RGB", (96, 56 * 60))
for i, im in enumerate(quadros): todos.paste(im, (0, 56 * i))
q = todos.quantize(255, dither=Image.Dither.NONE)
rgb = np.array(q.getpalette()[:765]).reshape(-1, 3)
pal = words([0] + [bgr(c) for c in rgb]); pal += bytes(512 - len(pal))
px = np.asarray(q, np.uint8) + 1
vid = [px[56 * i:56 * i + 56].reshape(7, 8, 12, 8).transpose(0, 2, 1, 3).tobytes() for i in range(60)]
for k in range(5): banco(11 + k, f"intro{k}", vid[k * 12:k * 12 + 12] + ([pal] if k == 0 else []))
inc.append('.segment "CODE"')
tab("intro_lo", [f".loword(intro{i // 12}+{i % 12 * 5376})" for i in range(60)])
tab("intro_bank", [f"^intro{i // 12}" for i in range(60)], ".byte")
inc.append("intro_pal = intro0+64512")
def texto(nome, t):
    tab(nome, [255 if c == " " else HUD.index(c) for c in t] + [254], ".byte")
for nome, t in (("s_title", "BAJA CHALLENGE"), ("s_pista", "PISTA"), ("s_carro", "CARRO"), ("s_voltas", "VOLTAS"),
                ("s_livre", "LIVRE"), ("s_camp", "CAMPEONATO"), ("s_start", "START"), ("s_pausa", "PAUSA"),
                ("s_cont", "CONTINUAR"), ("s_sair", "SAIR"), ("s_musica", "MUSICA"), ("s_efeitos", "EFEITOS"), ("s_kmh", "KMH"), ("s_mph", "MPH"),
                ("s_fim", "FIM"), ("s_final", "FINAL"), ("s_cur", ">")):
    texto(nome, t)
(B / "dados.inc").write_text("\n".join(inc) + "\n")
