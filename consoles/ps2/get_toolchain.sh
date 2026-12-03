#!/usr/bin/env bash
# Downloads the prebuilt ps2dev toolchain (gcc, ps2sdk, gsKit) into /opt/ps2 (resumes dropped connections).
set -euo pipefail
U=https://github.com/ps2dev/ps2dev/releases/download/latest/ps2dev-ubuntu-latest.tar.gz
T=$(mktemp -d)
for i in 1 2 3 4 5 6; do curl -sSfL -C - -o "$T/ps2dev.tar.gz" $U && break; sleep 5; done
mkdir -p "$T/x" /opt/ps2 && tar xzf "$T/ps2dev.tar.gz" -C "$T/x" && cp -a "$T"/x/ps2dev/. /opt/ps2/
sha256sum "$T/ps2dev.tar.gz"
