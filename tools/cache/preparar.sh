#!/usr/bin/env bash
# Prepares every build tool that is cached in this folder, so nothing has to be downloaded.
# Usage: bash tools/cache/preparar.sh   (needs sudo/root for /opt)
set -euo pipefail
cd "$(dirname "$0")"
sha256sum -c SHA256SUMS-cache.txt
# join the Panda3D wheel that was split to stay under GitHub's 100 MB file limit
for p in desktop/arm/*.whl.part00; do b=${p%.part00}; [ -f "$b" ] || cat "$b".part* > "$b"; done
[ -x psxavenc/bin/psxavenc ] || unzip -q -o psxavenc/psxavenc-linux.zip -d psxavenc && chmod +x psxavenc/bin/psxavenc   # PS1 XA encoder
[ -d /opt/gbdk ] || tar xzf gbdk-2020-linux64.tar.gz -C /opt      # Game Boy / Game Gear (/opt/gbdk)
echo "ok. GBDK in /opt/gbdk; desktop downloads folder: tools/cache/desktop"
echo "PC/Mac:  python3 packaging/build_desktop.py tools/cache/desktop"
echo "Compilers for PS1/N64/Dreamcast: see README (Release dreamcast-toolchain-v1)"
