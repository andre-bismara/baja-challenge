#!/usr/bin/env bash
# Downloads the flycast AppImage (GitHub releases ARE reachable from the sandbox; gnu.org is not).
# The repo already holds a copy (flycast-x86_64-2.7.AppImage); use this only to get a newer one.
set -euo pipefail
cd "$(dirname "$0")"
V=${1:-2.7}
curl -L -o flycast-x86_64-$V.AppImage https://github.com/flyinghead/flycast/releases/download/v$V/flycast-x86_64-$V.AppImage
chmod +x flycast-x86_64-$V.AppImage
