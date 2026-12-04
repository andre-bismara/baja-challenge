#!/usr/bin/env bash
# Converts the six songs to whole-song 22050 Hz mono IMA ADPCM and writes musica.h (ROM offsets and lengths).
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p build
off=$((0x200000)); H=build/musica.h
echo "/* made by gen_music.sh */" > $H
echo "#define MUSIC_TRACKS 6" >> $H
rom=""; len=""
for n in menu dunas mata canion cidade apocalipse; do
  python3 ../comum/enc_adpcm.py ../../jogo/audio_arquivos/musica_$n.ogg build/musica_$n.adp
  sz=$(stat -c %s build/musica_$n.adp)
  rom="$rom $off,"; len="$len $((sz*2)),"
  off=$((off + (sz + 15) / 16 * 16))
done
[ $off -le $((12 * 1024 * 1024)) ] || { echo "music does not fit in 12 MB"; exit 1; }
echo "static const uint32_t MUSIC_ROM[6] = {$rom };" >> $H
echo "static const uint32_t MUSIC_LEN[6] = {$len };" >> $H
