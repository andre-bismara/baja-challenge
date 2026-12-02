#!/bin/bash
# Zips a ROM next to itself (BajaChallenge-<ver>-<Sys>.zip, only the ROM inside) and removes the raw file.
# Used by the Mega Drive, SNES, Game Boy, Game Gear, Neo Geo (.neo) and N64 build.sh: their emulators open .zip.
# PC, Android, PS1 and Dreamcast stay as they are.
set -e
for r in "$@"; do z="${r%.*}.zip"; rm -f "$z"; zip -q -j -9 "$z" "$r"; rm -f "$r"; ls -l "$z"; done
