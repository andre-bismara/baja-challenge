#!/usr/bin/env python3
"""Generates assets.inc (graphics, tables, music and sound driver) for BAJA CHALLENGE on SNES."""
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / 'comum')); import texturas as TX
import pathlib, random, re, sys, unicodedata
from PIL import Image, ImageDraw
here = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent))
from dados_console import CARROS, ORDEM, PISTAS, curvas, obstaculos
# 1.5.0: the 2D consoles keep the first 3 tracks and 4 cars (ROM/VRAM limits; SNES bank 0 is full)
CARROS, ORDEM, PISTAS = CARROS[:4], ORDEM[:4], PISTAS[:3]
sys.path.insert(0, str(here.parent / "comum"))
from sprites_carros import renderizar, indexar, prop
from audio16 import ARQUIVOS, MUSICAS, brr, decodificar, motor, tabela_motor
game = (here.parent / "font.h").read_text()
out = []
def data(label, vals, word=False):
    out.append(f"{label}:")
    for i in range(0, len(vals), 16):
        out.append(("  .word " if word else "  .byte ") + ",".join(str(v & (0xFFFF if word else 0xFF)) for v in vals[i:i+16]))
def rgb(r, g, b): return (r >> 3) | ((g >> 3) << 5) | ((b >> 3) << 10)

# ---- sprite sheet: 160 tiles, 16 per row, 4bpp
sheet = Image.new("L", (128, 80), 0); px = sheet.load()
chars = re.search(r'FONT_CHARS\[\] = "(.*?)";', game).group(1)
body = game[game.index("FONT[][7] = {") + 13: len(game)]
glyphs = [list(map(int, g.split(","))) for g in re.findall(r"\{([\d,]+)\}", body)]
for ch, g in zip(chars, glyphs):
    t = ord(ch) - 32; ox, oy = t % 16 * 8, t // 16 * 8
    for dx, dy, col in ((2, 1, 1), (1, 0, 6)):
        for y, bits in enumerate(g):
            for x in range(5):
                if bits & (16 >> x): px[ox + x + dx, oy + y + dy] = col
# the cars: rear views rendered from the 3D models, one 15-colour palette per car
#   32x32 at tile $40 + 4*car, 16x16 at $80 + 2*car, 8x8 at $88 + car
car_pals, spins = [], []
for k, nome in enumerate(ORDEM):
    paleta, (g, m, p, *giros) = indexar([renderizar(nome, s) for s in (32, 16, 8)] +
                                        [renderizar(nome, 32, a) for a in (45, 90, 135, 180)], 15)
    spins += giros
    car_pals.append(paleta)
    for arr_, (ox, oy) in ((g, (32 * k, 32)), (m, (16 * k, 64)), (p, (64 + 8 * k, 64))):
        for y, linha in enumerate(arr_):
            for x, v in enumerate(linha):
                px[ox + x, oy + y] = int(v)
def tile4(get):
    """One 8x8 tile in the SNES 4 bits-per-pixel format; get(x, y) -> colour."""
    return [sum(((int(get(x, y)) >> p) & 1) << (7 - x) for x in range(8))
            for planes in ((0, 1), (2, 3)) for y in range(8) for p in planes]
tiles = []
for t in range(160):
    ox, oy = t % 16 * 8, t // 16 * 8
    tiles += tile4(lambda x, y: px[ox + x, oy + y])
data("obj_tiles", tiles)
spin_bytes = []                      # frame = car * 4 + angle: 4 rows of 4 tiles
for im in spins:
    for ty in range(4):
        for tx in range(4):
            spin_bytes += tile4(lambda x, y: im[ty * 8 + y, tx * 8 + x])
data("spin_data", spin_bytes)
props = []                           # per track: 4 rows of 12 tiles (VRAM tiles $A0..)
for pista in range(3):
    area = Image.new("L", (96, 32), 0)
    for tipo in (0, 1):
        for tam, ox, oy in ((32, 32 * tipo, 0), (16, 64 + 16 * tipo, 0), (8, 64 + 8 * tipo, 16)):
            im = prop(tipo, pista, tam)
            for y in range(tam):
                for x in range(tam):
                    if im[y, x]: area.putpixel((ox + x, oy + y), int(im[y, x]) + 6)
    for ty in range(4):
        for tx in range(12):
            props += tile4(lambda x, y: area.getpixel((tx * 8 + x, ty * 8 + y)))
data("prop_data", props)
for i, cores in enumerate((((32,96,32),(64,160,64),(128,80,48),(192,144,96)),
                           ((0,64,0),(32,128,32),(96,80,64),(160,144,128)),
                           ((96,96,32),(160,160,64),(96,32,32),(160,80,48)))):
    data(f"propcol{i}", [rgb(*c) for c in cores], True)
for i in range(3):
    l = obstaculos(i)                # position in 1/16 progress units, x, kind
    v = [len(l) * 6]
    for u, x, k in l: v += [int(u * 24576), round(x * 1536), k]
    data(f"obst{i}", v, True)
objpal = []
def pal(body, sec, text):
    c = [(0,0,0), (24,16,8), body, sec, (120,120,120), (20,20,24), text]
    objpal.extend(rgb(*v) for v in c + [(0,0,0)] * 9)
W = (255,255,255)
pal(W, W, W)
for p in car_pals: objpal.extend(rgb(*v) for v in [(0, 0, 0)] + p)
for text in ((255,220,60), (120,255,160), (255,140,60)):
    pal(W, W, text)
data("obj_pal", objpal, True)

# ---- track colours (indices 1..8) and sky gradient per track
#        ground1      ground2      road1       road2       edge1        edge2        line         grid
themes = [
  [(224,192,128),(210,176,112),(190,142,94),(176,128,82),(240,240,240),(208,32,32),(150,104,64),(160,120,70)],
  [(70,130,50),(54,110,38),(128,96,64),(114,82,52),(240,240,240),(208,32,32),(86,60,40),(30,70,20)],
  [(164,82,50),(146,68,38),(196,116,76),(178,100,64),(240,224,192),(160,32,16),(130,70,44),(96,48,32)]]
skies = [((70,70,170),(250,185,120)), ((60,125,200),(185,225,195)), ((90,60,130),(245,170,110))]
for i, th in enumerate(themes):
    _c = TX.cores(i, 4); th[2], th[3] = _c[2], _c[1]   # road colours from the textures (comum/texturas.py)
    data(f"theme{i}", [rgb(*c) for c in th], True)
    a, b = skies[i]; tab = []
    for k in range(10):
        c = rgb(*(a[j] + (b[j] - a[j]) * k // 9 for j in range(3)))
        tab += [8, 0, 0, c & 255, c >> 8]
    g = rgb(*th[0]); tab += [1, 0, 0, g & 255, g >> 8, 0]
    data(f"sky{i}", tab)

# ---- perspective tables for the 144 lines below the horizon (n = 1..144)
data("scale_tab", [min(32000, 36864 // n) for n in range(1, 145)], True)
data("depth_tab", [min(4000, 9216 // n) for n in range(1, 145)], True)
data("bend_tab", [(144 - n) ** 2 * 127 // (143 ** 2) for n in range(0, 145)])
data("line_of_z", [max(1, min(144, 9216 // max(1, z * 8 + 4))) for z in range(256)])

# ---- tracks: curvature and jumps, 24 sections per lap
for i, p in enumerate(PISTAS):
    data(f"curves{i}", curvas(p, 24))
    marcas = [0] * 24
    for s in p["saltos"]: marcas[int(s[0] * 24)] = 1
    data(f"jumps{i}", marcas)

# ---- engine pitch for each car and speed step (DSP pitch $400 = recorded speed at 8 kHz)
data("engine_tab", tabela_motor(CARROS, 0x400), True)

# ---- cars
data("c_top", [c["vel_max"] * 2 for c in CARROS], True)
data("c_off", [c["vel_max"] * 2 * 72 // 100 for c in CARROS], True)
data("c_acc", [round(c["acel"] * 3.2) for c in CARROS], True)
data("c_steer", [round(c["direcao"] * 44) for c in CARROS], True)
data("c_slide", [round(128 * 5.0 / c["aderencia"]) for c in CARROS], True)
rt, ra = [], []
for k in range(4):
    outros = [j for j in range(4) if j != k]
    for j, skill in zip(outros, (0.95, 0.91, 0.87)):
        rt += [round(CARROS[j]["vel_max"] * 2 * skill), 0]
        ra += [0x30 | ((j + 1) << 1), 0]
data("rtop_tab", rt, True)          # 3 rivals x 4 bytes for each selectable car
data("rattr_tab", ra, True)

# ---- texts (no accents)
def txt(s): return unicodedata.normalize("NFD", s).encode("ascii", "ignore").decode().upper()
def texto(label, s): out.append(f'{label}: .byte "{s}",0')
for i, p in enumerate(PISTAS):
    n = txt(p["nome"]); texto(f"s_t{i}", n); out.append(f"X_T{i} = {128 - len(n) * 7 // 2}")
for i, c in enumerate(CARROS):
    texto(f"s_c{i}", txt(c["nome"]))
out.append("name_ptrs: .word s_t0, s_t1, s_t2")
out.append("name_x: .word X_T0, X_T1, X_T2")
out.append("car_ptrs: .word s_c0, s_c1, s_c2, s_c3")

# ---- SPC700 sound program (hand assembled). It obeys one command at a time:
#   port 2 = sequence number; bit 7 set   -> DSP write (port0 register, port1 value);
#                                            register $80 resets the music ring
#                             bit 7 clear -> 3 bytes of music (ports 0, 1 and 3)
#                                            stored in the ring buffer at $1000-$1FFE
#   it answers by echoing the sequence number, and keeps in port 1 a counter that
#   advances every 16 ms (timer 0) so the main CPU knows how much music was played
def spc():
    code, labels, fix = [], {}, []
    def b(*v): code.extend(v)
    def label(n): labels[n] = len(code)
    def rel(op, alvo): b(op, 0); fix.append((len(code) - 1, alvo))
    b(0x8F, 0, 0x00, 0x8F, 0, 0x02, 0x8F, 0x10, 0x03, 0x8F, 0, 0x04)   # variables
    b(0x8F, 128, 0xFA, 0x8F, 0x01, 0xF1)                              # timer 0: 62.5 Hz
    label("loop")
    b(0xE4, 0xFD); rel(0xF0, "poll")                                  # timer ticked?
    b(0x60, 0x84, 0x04, 0xC4, 0x04, 0xC4, 0xF5)                       # count and report
    label("poll")
    b(0xE4, 0xF6, 0x64, 0x00); rel(0xF0, "loop")                      # new command?
    b(0xC4, 0x00, 0xE4, 0x00); rel(0x30, "dsp")     # reload to set the N flag
    b(0x8D, 0, 0xE4, 0xF4, 0xD7, 0x02, 0xFC, 0xE4, 0xF5, 0xD7, 0x02, 0xFC, 0xE4, 0xF7, 0xD7, 0x02)
    b(0x60, 0x98, 3, 0x02, 0x98, 0, 0x03)                             # pointer += 3
    b(0x78, 0x1F, 0x03); rel(0xD0, "ack")                             # end of the ring?
    b(0x78, 0xFF, 0x02); rel(0xD0, "ack")
    b(0x8F, 0, 0x02, 0x8F, 0x10, 0x03); rel(0x2F, "ack")
    label("dsp")
    b(0xE4, 0xF4); rel(0x30, "reset")
    b(0xC4, 0xF2, 0xE4, 0xF5, 0xC4, 0xF3); rel(0x2F, "ack")
    label("reset")
    b(0x8F, 0, 0x02, 0x8F, 0x10, 0x03, 0x8F, 0, 0x04, 0x8F, 0, 0xF5)
    label("ack")
    b(0xE4, 0x00, 0xC4, 0xF6); rel(0x2F, "loop")
    for pos, alvo in fix:
        d = labels[alvo] - (pos + 1)
        assert -128 <= d < 128
        code[pos] = d & 255
    return code

# audio RAM image from $0200: program, sample directory ($0300), square wave and engine
prog = spc()
assert len(prog) <= 0x100
img = prog + [0] * (0x100 - len(prog))
img += [0x10,0x03,0x10,0x03, 0x00,0x04,0x00,0x04, 0x00,0x10,0x00,0x10]   # square, engine, music
img += [0] * (0x110 - len(img))
img += [0xB3] + [0x77]*4 + [0x99]*4                    # $0310 square, loop+end
img += [0] * (0x200 - len(img))
som = brr(motor(8000, 5456) * 11000, loop=True)         # $0400: engine recording
assert len(som) <= 0xC00
img += list(som)
if (len(img) + 1) & 255 == 0:
    img.append(0)
data("spc_image", img)
out.append(f"SPC_LEN = {len(img)}")

# ---- music: BRR at 10 kHz, placed after the program in whole 32 KB banks.
# Each bank holds 32766 bytes (a multiple of 3, the transfer size).
banco, inicio_b, fim_b, fim_a, bloco = 2, [], [], [], bytearray()
for nome in MUSICAS:
    s = decodificar(ARQUIVOS / f"musica_{nome}.ogg", 10000, 0.55)
    s = s[:len(s) // 48 * 48]                           # whole blocks, size multiple of 3
    d = brr(s)
    d = d[:len(d) // 3 * 3]
    inicio_b.append(banco)
    for i in range(0, len(d), 32766):
        parte = d[i:i + 32766]
        bloco += parte + bytes(32768 - len(parte))
    n = (len(d) + 32765) // 32766
    resto = len(d) - (n - 1) * 32766
    fim_b.append(banco + n - 1); fim_a.append(0x8000 + resto)
    banco += n
assert banco * 32768 <= 0x400000, "music does not fit in a 32 Mbit cartridge"
(here / "musica.bin").write_bytes(bytes(bloco))
data("song_bank", [v | 0x80 for v in inicio_b], True)
data("song_lastbank", [v | 0x80 for v in fim_b], True)
data("song_end", fim_a, True)
(here / "assets.inc").write_text("\n".join(out) + "\n")

# ---- Mode 7 plane: low bytes = 128x128 tile map, high bytes = 8bpp tiles
solid = [1, 2, 3, 4, 5, 6, 7, 8]   # tile n is filled with colour solid[n]
tmap = []
for ty in range(128):
    band = (ty // 8) & 1
    for tx in range(128):
        d = tx - 64
        if -12 <= d < 12:
            if d in (-12, -11, 10, 11): t = 4 if band else 5
            elif d in (-6, -5, 4, 5): t = 6                      # ruts
            else: t = 2 if band else 3
        else:
            t = 7 if (tx * 37 + ty * 91 + tx * ty) % 53 == 0 else (0 if band else 1)
        tmap.append(t)
chars7 = []
for c in solid: chars7 += [c] * 64
chars7 += [0] * (16384 - len(chars7))
(here / "mode7.bin").write_bytes(bytes(v for pair in zip(tmap, chars7) for v in pair))
a = [min(32000, 36864 // n) for n in range(1, 145)]
(here / "m7a.bin").write_bytes(b"".join(v.to_bytes(2, "little") for v in a))
