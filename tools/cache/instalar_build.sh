#!/usr/bin/env bash
# Prepares everything needed to rebuild all systems without compiling any toolchain (Ubuntu 24.04 x86-64, root).
# apt packages and wheels come from this cache; the 3 big toolchains come pre-built from Release
# dreamcast-toolchain-v1 (downloaded once into ./toolchains, git-ignored, checksum verified).
set -euo pipefail
cd "$(dirname "$0")"; H=$PWD
bash preparar.sh >/dev/null
bash instalar_testes.sh >/dev/null
DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends --no-download ./apt-build/*.deb >/dev/null
for p in build-wheels/*.whl.part00; do b=${p%.part00}; cat "$b".part* > "$b"; done
pip install -q --break-system-packages --no-index --no-deps build-wheels/*.whl
mkdir -p toolchains; cd toolchains
R=https://github.com/andre-bismara/baja-challenge/releases/download/dreamcast-toolchain-v1
for f in psn00bsdk-0.24-and-gcc-mipsel-12.3.tar.xz dc-sh-elf-toolchain-gcc13.2.tar.xz dc-kallistios-2.2.2-built.tar.xz; do
  grep " $f\$" "$H/SHA256SUMS-release.txt" > sum || { echo "no checksum for $f"; exit 1; }
  sha256sum -c --quiet sum 2>/dev/null || { curl -sSfL -o "$f" "$R/$f"; sha256sum -c --quiet sum; }
done
[ -d /opt/tc/PSn00bSDK-0.24-Linux ] || { mkdir -p /opt/tc; tar xJf psn00b*.xz -C /opt/tc; }
[ -d /opt/toolchains/dc/sh-elf ] || { mkdir -p /opt/toolchains/dc; tar xJf dc-sh-elf*.xz -C /opt/toolchains/dc; }
[ -d "$HOME/kallistios/kallistios" ] || { mkdir -p "$HOME/kallistios"; tar xJf dc-kallistios*.xz -C "$HOME/kallistios"; }
K=$HOME/kallistios/kallistios; [ -f "$K/doc/environ.sh.sample" ] || K=$K/kallistios
cat <<M
ok. Build commands (from the repo root):
 PSN00BSDK=/opt/tc/PSn00bSDK-0.24-Linux PS1_GCC=/opt/tc bash consoles/ps1/build.sh
 LIBDRAGON=$H/n64/libdragon bash consoles/n64/build.sh
 KOS=$K bash consoles/dreamcast/build.sh
 bash consoles/megadrive/build.sh; bash consoles/snes/build.sh; bash consoles/portatil/build.sh; bash android/build.sh
 python3 packaging/build_desktop.py tools/cache/desktop
M
