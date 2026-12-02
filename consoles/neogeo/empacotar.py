"""Pads the ROMs and writes the .neo file and a zip with one file per ROM chip."""
import pathlib, struct, sys, zipfile
w, dist = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
def ler(n, tam):
    d = (w / n).read_bytes() if (w / n).exists() else b""
    assert len(d) <= tam, n
    return d + bytes(tam - len(d))
p = bytearray(ler("p.bin", 0x100000))
p[0::2], p[1::2] = p[1::2], p[0::2]                 # program ROMs are stored byte swapped
roms = {"ba1-p1.p1": bytes(p), "ba1-s1.s1": ler("s1.bin", 0x20000), "ba1-m1.m1": ler("m1.bin", 0x20000),
        "ba1-v1.v1": ler("v1.bin", 0x80000), "ba1-c1.c1": ler("c1.bin", 0x100000), "ba1-c2.c2": ler("c2.bin", 0x100000)}
c = bytearray(0x200000)
c[0::2], c[1::2] = roms["ba1-c1.c1"], roms["ba1-c2.c2"]
cab = struct.pack("<3sB10I", b"NEO", 1, len(p), 0x20000, 0x20000, 0x80000, 0, len(c), 2026, 6, 0, 0x0BA1)
cab += b"BAJA CHALLENGE".ljust(33, b"\0") + b"homebrew".ljust(17, b"\0")
(dist / "BajaChallenge-1.3.0-NeoGeo.neo").write_bytes(cab.ljust(4096, b"\0") + bytes(p) + roms["ba1-s1.s1"] +
                                               roms["ba1-m1.m1"] + roms["ba1-v1.v1"] + bytes(c))
with zipfile.ZipFile(dist / "BajaChallenge-1.3.0-NeoGeo-MAME.zip", "w", zipfile.ZIP_DEFLATED) as z:
    for n, d in roms.items():
        z.writestr("bajachal/" + n, d)
    z.write(pathlib.Path(__file__).parent / "mame-neogeo.xml", "hash/neogeo.xml")
