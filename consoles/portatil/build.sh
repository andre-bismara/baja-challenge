#!/usr/bin/env bash
# Builds the Game Gear ROM (the Game Boy and Neo Geo builds were removed). Needs GBDK-2020 (set GBDK to its folder)
# and python3 with Pillow and numpy.
set -euo pipefail
cd "$(dirname "$0")"
GBDK=${GBDK:-/opt/gbdk}
mkdir -p ../../dist
W=$(mktemp -d)
python3 gen_assets.py gg
"$GBDK/bin/lcc" -mz80:gg ${GGFLAGS:-} -Wm-yoA -Wf--opt-code-speed -Wf--max-allocs-per-node50000 -o "$W/baja.gg" main.c carros0.c carros1.c musica4.c musica5.c intro[0-9].c
cp "$W/baja.gg" ../../dist/BajaChallenge-1.7.1-GameGear.gg
bash ../../tools/zipar_rom.sh ../../dist/BajaChallenge-1.7.1-GameGear.gg
