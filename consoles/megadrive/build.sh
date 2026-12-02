#!/usr/bin/env bash
# Builds dist/BajaChallenge-1.2.3-MegaDrive.md. Needs: gcc-m68k-linux-gnu, z80asm, ffmpeg,
# python3 with Pillow and numpy.
set -euo pipefail
cd "$(dirname "$0")"
python3 gen_assets.py
W=$(mktemp -d)
CC=m68k-linux-gnu-gcc
$CC -m68000 -mstrict-align -fno-store-merging -O2 -Wall -ffreestanding -fno-pic -fno-plt -fomit-frame-pointer -fno-tree-loop-distribute-patterns \
  -nostdlib -static -Wl,--build-id=none -Wa,--noexecstack -T md.ld boot.s main.c -o "$W/baja.elf"
mkdir -p ../../dist
m68k-linux-gnu-objcopy -O binary "$W/baja.elf" ../../dist/BajaChallenge-1.2.3-MegaDrive.md
python3 - <<'PY'
p = "../../dist/BajaChallenge-1.2.3-MegaDrive.md"
d = bytearray(open(p, "rb").read())
assert len(d) <= 0x40000
d += bytes(0x40000 - len(d)) + open("musica.bin", "rb").read()   # music at 256 KB
d += b"\0" * ((-len(d)) % 131072)
d[0x1A4:0x1A8] = (len(d) - 1).to_bytes(4, "big")
s = sum(int.from_bytes(d[i:i+2], "big") for i in range(0x200, len(d), 2)) & 0xFFFF
d[0x18E:0x190] = s.to_bytes(2, "big")
open(p, "wb").write(d)
PY
bash ../../tools/zipar_rom.sh ../../dist/BajaChallenge-1.2.3-MegaDrive.md
