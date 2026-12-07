#!/usr/bin/env bash
# Builds dist/BajaChallenge-1.7.2-PS1.chd. Needs PSN00BSDK (0.24), PS1_GCC (mipsel-none-elf),
# cmake, ninja, ffmpeg and chdman.
set -euo pipefail
cd "$(dirname "$0")"
: "${PSN00BSDK:?defina a pasta do PSn00bSDK}" "${PS1_GCC:?defina a pasta do GCC mipsel}"
python3 gen_dados.py
python3 ../comum/gen_pc.py header src/pc_tex.h
# music: WAVs -> CD-XA ADPCM (gen_xa.py, psxavenc from tools/cache), interleaved in audio/musica.xa
mkdir -p audio
for n in menu dunas mata canion cidade apocalipse; do
  ffmpeg -v error -y -i ../../jogo/audio_arquivos/musica_$n.ogg -ac 2 -ar 44100 -c:a pcm_s16le audio/musica_$n.wav
done
ffmpeg -v error -y -i ../../jogo/intro/intro.ogg -ac 2 -ar 44100 -c:a pcm_s16le audio/intro.wav
python3 gen_xa.py
python3 ../comum/gen_intro_vq.py ps1 src/intro_vq.h
B=$(mktemp -d)
export PSN00BSDK_LIBS=$PSN00BSDK/lib/libpsn00b PATH=$PSN00BSDK/bin:$PS1_GCC/bin:$PATH
PREFIXO=${PS1_PREFIX:-mipsel-none-elf}
cmake -S . -B "$B" -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_TOOLCHAIN_FILE=$PSN00BSDK_LIBS/cmake/sdk.cmake \
  -DPSN00BSDK_TC=$PS1_GCC -DPSN00BSDK_TARGET=$PREFIXO
cmake --build "$B"
mkdir -p ../../dist
chdman createcd -i "$B/baja.cue" -o ../../dist/BajaChallenge-1.7.2-PS1.chd -f
chdman verify -i ../../dist/BajaChallenge-1.7.2-PS1.chd
