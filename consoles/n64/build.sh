#!/usr/bin/env bash
# Builds dist/BajaChallenge-1.5.1-N64.z64. Needs gcc-mips-linux-gnu, ffmpeg and a libdragon checkout
# (only tools/n64tool.c and its open-source IPL3 are used): LIBDRAGON=/path/to/libdragon
set -euo pipefail
cd "$(dirname "$0")"
: "${LIBDRAGON:?set LIBDRAGON to a git clone of DragonMinded/libdragon}"
(cd ../ps1 && python3 gen_dados.py)
python3 ../comum/gen_pc.py header ../ps1/src/pc_tex.h
bash gen_music.sh
S=../ps1/src; B=build; CC=mips-linux-gnu-gcc
gcc -O2 -w -o $B/n64tool $LIBDRAGON/tools/n64tool.c
F="-DN64_TEX -march=mips2 -mtune=vr4300 -mabi=32 -mno-abicalls -fno-pic -mno-shared -G0 -ffreestanding -nostdlib -fno-builtin -O2 -I$S -I$B"
# soft.c has silent stand-ins for these two; the N64 layer provides the real ones
$CC $F -Dsnd_track=soft_snd_track -Dsnd_options=soft_snd_options -c $S/soft.c -o $B/soft.o
$CC $F -c $S/game.c -o $B/game.o
$CC $F -c main_n64.c -o $B/main.o
$CC $F -c boot.S -o $B/boot.o
$CC $F -Wl,-N -T n64.ld -o $B/baja.elf $B/boot.o $B/main.o $B/game.o $B/soft.o -lgcc
mips-linux-gnu-objcopy -O binary $B/baja.elf $B/baja.bin
mkdir -p ../../dist
args=""; off=$((0x200000))
for n in menu dunas mata canion cidade apocalipse; do args="$args -s $off $B/musica_$n.raw"; off=$((off + 0x180000)); done
$B/n64tool -t "BAJA CHALLENGE" -l 12M -o ../../dist/BajaChallenge-1.5.1-N64.z64 $B/baja.elf $args
bash ../../tools/zipar_rom.sh ../../dist/BajaChallenge-1.5.1-N64.z64
