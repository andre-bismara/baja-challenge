#!/usr/bin/env python3
"""Copies the cartridge check routine from your own Neo Geo BIOS into BAJA CHALLENGE.

    python3 copiar_verificacao.py sp-s2.sp1 BajaChallenge-1.3.0-NeoGeo.neo
    python3 copiar_verificacao.py sp-s2.sp1 BajaChallenge-1.3.0-NeoGeo-MAME.zip

Only needed to run the game on an original system program (BIOS). The file is changed in place.
"""
import struct, sys, zipfile

def swap(d):
    d = bytearray(d); d[0::2], d[1::2] = d[1::2], d[0::2]
    return bytes(d)

def routine(bios):
    for d in (bios, swap(bios)):
        a = d.find(bytes.fromhex("76004a6d0a146600"))
        if a >= 0:
            end = bytes.fromhex("36074e75")
            b = d.find(end, d.find(end, a) + 4)
            if 0 < b - a < 250:
                return d[a:b + 4]
    sys.exit("check routine not found in this BIOS file")

def patch(prog, code):                       # prog: program ROM in .neo / MAME byte order
    p = bytearray(swap(prog))
    at = struct.unpack(">I", p[0x182:0x186])[0]
    p[at:at + len(code)] = code
    return swap(p)

if len(sys.argv) != 3:
    sys.exit(__doc__)
code = routine(open(sys.argv[1], "rb").read())
game = sys.argv[2]
if game.lower().endswith(".neo"):
    d = bytearray(open(game, "rb").read())
    size = struct.unpack("<I", d[4:8])[0]
    d[4096:4096 + size] = patch(d[4096:4096 + size], code)
    open(game, "wb").write(d)
else:
    with zipfile.ZipFile(game) as z:
        files = {n: z.read(n) for n in z.namelist()}
    files["bajachal/ba1-p1.p1"] = patch(files["bajachal/ba1-p1.p1"], code)
    with zipfile.ZipFile(game, "w", zipfile.ZIP_DEFLATED) as z:
        for n, d in files.items():
            z.writestr(n, d)
print("done")
