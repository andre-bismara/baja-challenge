# Dreamcast tools (Baja Challenge)

| File | What |
|---|---|
| `build_toolchain.sh` | Builds the KallistiOS `sh-elf` toolchain (gcc 13.2.0, newlib, binutils 2.42) from GitHub mirrors and Ubuntu deb-src, because gnu.org and sourceware.org are blocked in the sandbox. About 1 to 1.5 h on 2 cores. |
| `flycast-x86_64-2.7.AppImage` | Emulator used to test and take screenshots (run with `--appimage-extract-and-run`, under xvfb, `LIBGL_ALWAYS_SOFTWARE=1`). |
| `fetch_flycast.sh` | Gets a newer flycast. |

## Needed each time
1. KallistiOS 2.2.2: `git clone --depth 1 --branch v2.2.2 https://github.com/KallistiOS/kallistios` (anonymous git works; zip/tar archive URLs return 403).
2. Toolchain: `KOS=/path/kallistios bash tools/dreamcast/build_toolchain.sh` (installs into `/opt/toolchains/dc/sh-elf`; not stored in git, it is hundreds of MB and the build is repeatable).
3. BIOS: `dc_boot.bin` (2 MB) and `dc_flash.bin` (128 KB) from the owner's console. They are copyrighted, so they are NOT in this repo: the owner attaches them to the chat each time (or keeps them in Google Drive) and they go in flycast's data folder (`~/.local/share/flycast/` or `$XDG_DATA_HOME/flycast/data/`).
4. Blocked in the sandbox: AUR, gnu.org, sourceware.org, github.com archive/zip URLs. Allowed: git clone of public repos, GitHub release assets, apt.


## Pre-built toolchain (Release)
See the first bullet of the Dreamcast section in `docs/README-DEV.md`: release `dreamcast-toolchain-v1` has the compiled sh-elf toolchain and KallistiOS 2.2.2 (`for f in dc-sh-elf-toolchain-gcc13.2.tar.xz dc-kallistios-2.2.2-built.tar.xz psn00bsdk-0.24-and-gcc-mipsel-12.3.tar.xz angrylion-plus-mupen64plus-plugin.tar.xz SHA256SUMS-toolchain.txt; do curl -sSL -O https://github.com/andre-bismara/baja-challenge/releases/download/dreamcast-toolchain-v1/$f; done; sha256sum -c SHA256SUMS-toolchain.txt` (`gh release download` does NOT work: it uses GraphQL, blocked in sessions)). Use it instead of `build_toolchain.sh`.
The same release also has the PS1 SDK (`psn00bsdk-0.24-and-gcc-mipsel-12.3.tar.xz`) and the N64 angrylion plugin (`angrylion-plus-mupen64plus-plugin.tar.xz`); see `docs/README-DEV.md`.
