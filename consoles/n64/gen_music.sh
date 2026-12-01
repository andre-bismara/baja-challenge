#!/usr/bin/env bash
# Converts the four songs to raw 22050 Hz mono 16-bit big-endian and writes musica.h (ROM offsets and lengths).
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p build
off=$((0x200000)); i=0; H=build/musica.h
echo "/* made by gen_music.sh */" > $H
echo "#define MUSIC_TRACKS 4" >> $H
rom=""; len=""
for n in menu dunas mata canion; do
  ffmpeg -v error -y -t 34 -i ../../jogo/audio_arquivos/musica_$n.ogg -ac 1 -ar 22050 -f s16be build/musica_$n.raw
  sz=$(stat -c %s build/musica_$n.raw)
  rom="$rom $off,"; len="$len $((sz/2)),"
  off=$((off + 0x180000)); i=$((i+1))
done
echo "static const uint32_t MUSIC_ROM[4] = {$rom };" >> $H
echo "static const uint32_t MUSIC_LEN[4] = {$len };" >> $H
