#!/usr/bin/env bash
# Builds build/PoeiraEPulo.sfc and PoeiraEPulo-SNES.zip. Needs cc65, python3, zip.
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p build
cp gen.py musica.py main.s lorom.cfg build/
cd build
python3 gen.py
ca65 main.s -o main.o
ld65 -C lorom.cfg main.o -o PoeiraEPulo.sfc
python3 - <<'P'
d=bytearray(open('PoeiraEPulo.sfc','rb').read())
d[0x7FDC:0x7FE0]=b'\xff\xff\x00\x00'
s=sum(d)&0xFFFF
d[0x7FDC:0x7FE0]=(s^0xFFFF).to_bytes(2,'little')+s.to_bytes(2,'little')
open('PoeiraEPulo.sfc','wb').write(d)
P
rm -f ../PoeiraEPulo-SNES.zip
zip -q -X ../PoeiraEPulo-SNES.zip PoeiraEPulo.sfc
