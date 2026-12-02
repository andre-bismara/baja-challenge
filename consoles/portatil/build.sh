#!/usr/bin/env bash
# Builds the Game Boy and Game Gear ROMs. Needs GBDK-2020 (set GBDK to its folder)
# and python3 with Pillow and numpy.
set -euo pipefail
cd "$(dirname "$0")"
GBDK=${GBDK:-/opt/gbdk}
mkdir -p ../../dist
W=$(mktemp -d)
python3 gen_assets.py gb
"$GBDK/bin/lcc" -msm83:gb -Wf--opt-code-speed -Wf--max-allocs-per-node20000 -Wm-yn"BAJA CHALLENGE" -o "$W/baja.gb" main.c
cp "$W/baja.gb" ../../dist/BajaChallenge-1.5.0-GameBoy.gb
python3 gen_assets.py gg
"$GBDK/bin/lcc" -mz80:gg -Wm-yo4 -Wf--opt-code-speed -Wf--max-allocs-per-node20000 -o "$W/baja.gg" main.c
cp "$W/baja.gg" ../../dist/BajaChallenge-1.5.0-GameGear.gg
bash ../../tools/zipar_rom.sh ../../dist/BajaChallenge-1.5.0-GameBoy.gb ../../dist/BajaChallenge-1.5.0-GameGear.gg
