#!/usr/bin/env bash
# Builds dist/BajaChallenge-1.4.0-SNES.sfc. Needs: cc65 (ca65/ld65), python3 with Pillow and numpy,
# ffmpeg and gcc (for the audio).
set -euo pipefail
cd "$(dirname "$0")"
python3 gen_assets.py
W=$(mktemp -d)
ca65 -o "$W/main.o" main.s
mkdir -p ../../dist
ld65 -C lorom.cfg -o ../../dist/BajaChallenge-1.4.0-SNES.sfc "$W/main.o"
python3 - <<'PY'
p = "../../dist/BajaChallenge-1.4.0-SNES.sfc"
d = bytearray(open(p, "rb").read())
d += open("musica.bin", "rb").read()          # banks 2 and up: the music
d += bytes(0x400000 - len(d))
d[0x7FDC:0x7FE0] = b"\xff\xff\x00\x00"
s = sum(d) & 0xFFFF
d[0x7FDC:0x7FDE] = (s ^ 0xFFFF).to_bytes(2, "little")
d[0x7FDE:0x7FE0] = s.to_bytes(2, "little")
open(p, "wb").write(d)
PY
bash ../../tools/zipar_rom.sh ../../dist/BajaChallenge-1.4.0-SNES.sfc
