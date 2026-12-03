#!/usr/bin/env bash
# Installs, from this cache, what tools/testar_todos.sh needs (Ubuntu 24.04 x86-64, run as root).
# Chrome (Android test) is not cached: use the google-chrome/chromium of the machine.
set -euo pipefail
cd "$(dirname "$0")"
sha256sum -c --quiet SHA256SUMS-cache.txt
DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-download ./apt-noble/*.deb >/dev/null
pip install -q --break-system-packages --no-index --find-links linux-wheels -r ../../requirements.txt playwright
tar xJf n64/angrylion-plus-mupen64plus-plugin.tar.xz -C /usr/lib/x86_64-linux-gnu/mupen64plus/
echo "ok. N64: LIBDRAGON=$PWD/n64/libdragon bash consoles/n64/build.sh"
