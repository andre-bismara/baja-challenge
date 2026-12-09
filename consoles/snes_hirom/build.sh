#!/usr/bin/env bash
# Experimental HiROM SNES port: builds build/baja-hirom.sfc (4 MB). Needs cc65, python3 with Pillow and numpy.
set -euo pipefail
cd "$(dirname "$0")"
python3 gen.py
ca65 -o build/main.o main.s
ld65 -C hirom.cfg -o build/baja-hirom.sfc build/main.o
python3 - <<'P'
p = "build/baja-hirom.sfc"
d = bytearray(open(p, "rb").read()); assert len(d) == 0x100000
d += open("build/musica.bin", "rb").read(); assert len(d) == 0x600000
d[0x408000:0x410000] = d[0x8000:0x10000]            # ExHiROM: bank 0 reads the header and vectors from here
h = 0x40FFC0
d[h + 0x15] = (d[h + 0x15] & 0x10) | 0x25; d[h + 0x17] = 13
d[h + 0x1C:h + 0x20] = b"\xff\xff\x00\x00"
s = (sum(d[:0x400000]) + 2 * sum(d[0x400000:])) & 0xFFFF
d[h + 0x1C:h + 0x20] = (s ^ 0xFFFF).to_bytes(2, "little") + s.to_bytes(2, "little")
open(p, "wb").write(d)
print("ok", p, len(d))
P
mkdir -p ../../dist
cp build/baja-hirom.sfc ../../dist/BajaChallenge-1.7.3-SNES.sfc
bash ../../tools/zipar_rom.sh ../../dist/BajaChallenge-1.7.3-SNES.sfc
