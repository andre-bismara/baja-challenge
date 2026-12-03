#!/usr/bin/env bash
# Builds xdotool from the cached source into tools/cache/xdotool/bin (committed, Linux x86-64).
# Needs apt: libx11-dev libxtst-dev libxi-dev libxinerama-dev libxkbcommon-dev pkg-config
set -euo pipefail
cd "$(dirname "$0")"; H=$PWD; W=$(mktemp -d)
tar xzf xdotool-3.20211022.1.tar.gz -C "$W"
make -C "$W/xdotool-3.20211022.1" xdotool.static
mkdir -p "$H/bin"; cp "$W/xdotool-3.20211022.1/xdotool.static" "$H/bin/xdotool"
strip "$H/bin/xdotool"
rm -rf "$W"; echo "ok: $H/bin/xdotool"
