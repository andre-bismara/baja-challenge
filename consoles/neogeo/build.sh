#!/usr/bin/env bash
# Builds the Neo Geo ROMs: dist/BajaChallenge-1.5.0-NeoGeo.neo and the MAME files (zip).
# Needs: gcc-m68k-linux-gnu, z80asm, zip, python3 with Pillow and numpy.
set -euo pipefail
cd "$(dirname "$0")"
W=$(mktemp -d)
python3 gen_assets.py "$W"
CC=m68k-linux-gnu-gcc
$CC -m68000 -mstrict-align -fno-store-merging -O2 -Wall -ffreestanding -fno-pic -fno-plt -fomit-frame-pointer \
  -fno-tree-loop-distribute-patterns -nostdlib -static -Wl,--build-id=none -Wa,--noexecstack -T neo.ld boot.s main.c -o "$W/baja.elf"
m68k-linux-gnu-objcopy -O binary "$W/baja.elf" "$W/p.bin"
z80asm -o "$W/m1.bin" z80.s
mkdir -p ../../dist
python3 empacotar.py "$W" ../../dist
bash ../../tools/zipar_rom.sh ../../dist/BajaChallenge-1.5.0-NeoGeo.neo; ls -l ../../dist/BajaChallenge-1.5.0-NeoGeo*
