#!/usr/bin/env bash
# Builds dist/BajaChallenge-1.7.3-Dreamcast.chd (GD-ROM style GDI inside a CHD).
# Needs: KallistiOS 2.2.2 + the sh-elf toolchain (tools/dreamcast/build_toolchain.sh), genisoimage, ffmpeg, chdman.
# Usage: KOS=/path/to/kallistios PREFIX=/opt/toolchains/dc/sh-elf bash build.sh
set -euo pipefail
cd "$(dirname "$0")"
HERE=$PWD
KOS=${KOS:?path to KallistiOS}; PREFIX=${PREFIX:-/opt/toolchains/dc/sh-elf}
(cd ../ps1 && python3 gen_dados.py)
sed "s#^export KOS_BASE=.*#export KOS_BASE=\"$KOS\"#; s#^export KOS_CC_BASE=.*#export KOS_CC_BASE=\"$PREFIX\"#" $KOS/doc/environ.sh.sample > $KOS/environ.sh
set +u; . $KOS/environ.sh; set -u
[ -f $KOS/lib/dreamcast/libkallisti.a ] || make -C $KOS -j2
make clean >/dev/null; make
B=build; rm -rf $B; mkdir -p $B/cd
sh-elf-objcopy -R .stack -O binary baja.elf $B/baja.bin
# flycast (and its HLE boot) runs the unscrambled binary; set SCRAMBLE=1 for a scrambled one (real hardware tools)
if [ "${SCRAMBLE:-0}" = 1 ]; then $KOS/utils/scramble/scramble $B/baja.bin $B/cd/1ST_READ.BIN; else cp $B/baja.bin $B/cd/1ST_READ.BIN; fi
for n in menu dunas mata canion cidade apocalipse; do
  python3 ../comum/enc_adpcm.py ../../jogo/audio_arquivos/musica_$n.ogg $B/cd/musica_$n.adp
done
ffmpeg -v error -y -i ../../jogo/audio_arquivos/motor.wav -ac 1 -ar 22050 -f s16le $B/cd/motor.raw
python3 ../comum/gen_ceu.py dc $B/cd
python3 ../comum/gen_pc.py dc $B/cd
python3 ../comum/enc_adpcm.py ../../jogo/intro/intro.ogg $B/cd/intro.adp
python3 ../comum/gen_intro.py dc $B/cd
# IP.BIN: boot sector with the game title
cat > $B/ip.txt <<'IPT'
Hardware ID   : SEGA SEGAKATANA
Maker ID      : SEGA ENTERPRISES
Device Info   : 0000 GD-ROM1/1
Area Symbols  : JUE
Peripherals   : E000F10
Product No    : T-00000
Version       : V1.000
Release Date  : 20261201
Boot Filename : 1ST_READ.BIN
SW Maker Name : ANDRE BISMARA
Game Title    : BAJA CHALLENGE
IPT
rm -f $B/IP.BIN; $KOS/utils/makeip/makeip $B/ip.txt $B/IP.BIN
# data track at LBA 45000 (GD-ROM high density area), 3-track GDI as emulators expect
genisoimage -C 0,45000 -V BAJA_CHALLENGE -G $B/IP.BIN -r -J -l -o $B/track03.iso $B/cd
python3 - <<'PY'
import struct
B="build/"
iso=open(B+"track03.iso","rb").read()
def sector(d):   # 2048 -> 2352 raw MODE1 (sync, header, data, zeroed EDC/ECC is accepted by emulators)
    return b"\x00"+b"\xff"*10+b"\x00"+b"\x00\x00\x00\x01"+d+bytes(288)
n=len(iso)//2048
with open(B+"track03.bin","wb") as o:
    for i in range(n): o.write(sector(iso[i*2048:(i+1)*2048]))
with open(B+"track01.bin","wb") as o:
    for i in range(4): o.write(sector(bytes(2048)))
open(B+"track02.raw","wb").write(bytes(2352*300))
open(B+"disc.gdi","w").write("3\n1 0 4 2352 track01.bin 0\n2 450 0 2352 track02.raw 0\n3 45000 4 2352 track03.bin 0\n")
PY
mkdir -p ../../dist
chdman createcd -i $B/disc.gdi -o ../../dist/BajaChallenge-1.7.3-Dreamcast.chd -f
chdman verify -i ../../dist/BajaChallenge-1.7.3-Dreamcast.chd
