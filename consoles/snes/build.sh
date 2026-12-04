#!/usr/bin/env bash
# Builds dist/BajaChallenge-1.6.0-SNES.zip from the HiROM port in ../snes_hirom.
# gen_assets.py stays here: snes_hirom/gen.py takes the SPC700 driver from it.
# Needs: cc65 (ca65/ld65), python3 with Pillow and numpy, ffmpeg and gcc (for the audio).
set -euo pipefail
cd "$(dirname "$0")"
bash ../snes_hirom/build.sh
mkdir -p ../../dist
cp ../snes_hirom/build/baja-hirom.sfc ../../dist/BajaChallenge-1.6.0-SNES.sfc
bash ../../tools/zipar_rom.sh ../../dist/BajaChallenge-1.6.0-SNES.sfc
