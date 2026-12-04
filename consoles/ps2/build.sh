#!/usr/bin/env bash
# Builds dist/BajaChallenge-1.7.0-PS2.chd. Needs ps2dev (see get_toolchain.sh), genisoimage, ffmpeg, chdman.
set -euo pipefail
cd "$(dirname "$0")"
export PS2DEV=${PS2DEV:-/opt/ps2}; export PS2SDK=$PS2DEV/ps2sdk GSKIT=$PS2DEV/gsKit
export PATH=$PS2DEV/bin:$PS2DEV/ee/bin:$PS2DEV/iop/bin:$PS2DEV/dvp/bin:$PS2SDK/bin:$PATH
(cd ../ps1 && python3 gen_dados.py)
rm -rf build; mkdir -p build/cd
make
cp build/BAJA.ELF build/cd/BAJA.ELF; ${PS2DEV}/ee/bin/mips64r5900el-ps2-elf-strip build/cd/BAJA.ELF
printf 'BOOT2 = cdrom0:\\BAJA.ELF;1\r\nVER = 1.00\r\nVMODE = NTSC\r\n' > build/cd/SYSTEM.CNF
A=../../jogo/audio_arquivos
for p in menu:MENU dunas:DUNAS mata:MATA canion:CANION cidade:CIDADE apocalipse:APOCAL; do
  python3 ../comum/enc_adpcm.py $A/musica_${p%:*}.ogg build/cd/${p#*:}.ADP
done
ffmpeg -v error -y -i $A/motor.wav -ac 1 -ar 22050 -f s16le build/cd/MOTOR.RAW
python3 ../comum/gen_ceu.py ps2 build/cd
python3 ../comum/gen_pc.py ps2 build/cd
python3 ../comum/enc_adpcm.py ../../jogo/intro/intro.ogg build/cd/INTRO.ADP
python3 ../comum/gen_intro.py ps2 build/cd
genisoimage -quiet -sysid PLAYSTATION -V BAJA_CHALLENGE -o build/baja.iso build/cd
mkdir -p ../../dist
chdman createcd -i build/baja.iso -o ../../dist/BajaChallenge-1.7.0-PS2.chd -f
chdman verify -i ../../dist/BajaChallenge-1.7.0-PS2.chd
