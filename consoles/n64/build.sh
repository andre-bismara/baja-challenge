#!/usr/bin/env bash
# Builds dist/BajaChallenge-1.7.3-N64.z64. Needs gcc-mips-linux-gnu, ffmpeg and a libdragon checkout
# (only tools/n64tool.c and its open-source IPL3 are used): LIBDRAGON=/path/to/libdragon
set -euo pipefail
cd "$(dirname "$0")"
: "${LIBDRAGON:?set LIBDRAGON to a git clone of DragonMinded/libdragon}"
(cd ../ps1 && BAJA_SIMPLE=1 python3 gen_dados.py)   # N64: simpler car details (no door seams/roundel/hood strips) + Gouraud light
mkdir -p build
python3 ../comum/gen_pc.py n64 build/n64_tex.h
bash gen_music.sh
S=../ps1/src; B=build; CC=mips-linux-gnu-gcc; mkdir -p $B
gcc -O2 -w -o $B/n64tool $LIBDRAGON/tools/n64tool.c
F="-DN64_TEX -DGOURAUD -march=mips2 -mtune=vr4300 -mabi=32 -mno-abicalls -fno-pic -mno-shared -G0 -ffreestanding -nostdlib -fno-builtin -O2 -I$S -I$B"
# soft.c has silent stand-ins for these two; the N64 layer provides the real ones
$CC $F -Dsnd_track=soft_snd_track -Dsnd_options=soft_snd_options -DNO_SOFT_GFX -c $S/soft.c -o $B/soft.o
$CC $F -c $S/game.c -o $B/game.o
$CC $F -c main_n64.c -o $B/main.o
$CC $F -c gfx_rdp.c -o $B/gfx.o
$CC $F -c boot.S -o $B/boot.o
$CC $F -Wl,-N -T n64.ld -o $B/baja.elf $B/boot.o $B/main.o $B/gfx.o $B/game.o $B/soft.o -lgcc
mips-linux-gnu-objcopy -O binary $B/baja.elf $B/baja.bin
mkdir -p ../../dist
args=""; off=$((0x200000))
for n in menu dunas mata canion cidade apocalipse intro; do args="$args -s $off $B/musica_$n.adp"; off=$((off + ($(stat -c %s $B/musica_$n.adp) + 15) / 16 * 16)); done
args="$args -s $off $B/intro.vq"
# Default: the shipped ROM boots like the emulator test ROM (own 4 KB boot, no IPL3), because the libdragon IPL3 stays black in
# mupen64plus/RMG. Hardware variant (UNVERIFIED): N64_IPL3=<first 4096 bytes of any libdragon .z64, or boot/bin/ipl3_*.z64 of libdragon>
if [ -n "${N64_IPL3:-}" ]; then
  $B/n64tool -h "$N64_IPL3" -t "BAJA CHALLENGE" -l 12M -o ../../dist/BajaChallenge-1.7.3-N64.z64 $B/baja.elf $args
else
  python3 mktest.py $B/baja.elf ../../dist/BajaChallenge-1.7.3-N64.z64
fi
bash ../../tools/zipar_rom.sh ../../dist/BajaChallenge-1.7.3-N64.z64
