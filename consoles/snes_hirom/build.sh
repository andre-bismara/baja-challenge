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
d += open("build/musica.bin", "rb").read(); d += bytes(0x400000 - len(d))
d[0xFFDC:0xFFE0] = b"\xff\xff\x00\x00"
s = sum(d) & 0xFFFF
d[0xFFDC:0xFFE0] = (s ^ 0xFFFF).to_bytes(2, "little") + s.to_bytes(2, "little")
open(p, "wb").write(d)
print("ok", p, len(d))
P
