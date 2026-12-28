#!/usr/bin/env bash
# Builds PoeiraEPulo.chd. Needs PSn00bSDK 0.24 (PSN00BSDK), mipsel GCC (PS1_GCC), cmake, ninja, chdman.
set -euo pipefail
cd "$(dirname "$0")"
: "${PSN00BSDK:=/opt/tc/PSn00bSDK-0.24-Linux}" "${PS1_GCC:=/opt/tc}"
python3 gen_ps1.py
B=$(mktemp -d)
export PSN00BSDK_LIBS=$PSN00BSDK/lib/libpsn00b PATH=$PSN00BSDK/bin:$PS1_GCC/bin:$PATH
cmake -S . -B "$B" -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_TOOLCHAIN_FILE=$PSN00BSDK_LIBS/cmake/sdk.cmake \
  -DPSN00BSDK_TC=$PS1_GCC -DPSN00BSDK_TARGET=mipsel-none-elf
cmake --build "$B"
chdman createcd -i "$B/poeira.cue" -o PoeiraEPulo.chd -f
chdman verify -i PoeiraEPulo.chd
