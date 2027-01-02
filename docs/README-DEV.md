# Baja Challenge: developer map (read this first)

Compact map for humans and for the AI skill. Read this instead of exploring the repo.
Repo: `andre-bismara/baja-challenge` (formerly `jogo-baja-hd-demo`, game formerly "Baja HD"). Internal ids were renamed too (since 1.2.2): Android package `io.github.andrebismara.bajachallenge`, macOS id `com.andrebismara.bajachallenge`, MAME set `bajachal`, PS1 `BAJA.EXE` (8.3 name) and volume `BAJA_CHALLENGE`. Do not reintroduce `bajahd`.

## Quick reference (read this first, saves tokens)
Console builds, from the repo root:
- PS1: `PSN00BSDK=/opt/tc/PSn00bSDK-0.24-Linux PS1_GCC=/opt/tc bash consoles/ps1/build.sh`
- N64: `LIBDRAGON=$PWD/tools/cache/n64/libdragon bash consoles/n64/build.sh`
- Dreamcast: `KOS=<kallistios dir> bash consoles/dreamcast/build.sh`
- PS2: `bash consoles/ps2/build.sh`; test `PCSX2=<squashfs-root> BIOS=<ps2 bios> bash tools/testar_ps2.sh`
- Tests: `bash tools/testar_todos.sh ps1 n64 dreamcast core`

Where things are: game core `consoles/ps1/src/game.c` (PS1/N64/DC/PS2, so rebuild all four after editing); renderers `ps1/src/main_psx.c`, `n64/gfx_rdp.c`, `dreamcast/gfx_pvr.c`, `ps2/main_ps2.c`; music codec `comum/adpcm.h` + `comum/enc_adpcm.py`.

Music: PC/Android OGG; PS1 CD-XA; PS2/DC/N64 whole songs in IMA ADPCM 22050 Hz mono (none of them has XA playback here); SNES BRR (SPC700, whole songs); Mega Drive PCM (since 1.7.2: original songs, 8-bit 6658 Hz, see below); Game Gear PSG notes.

Traps: N64 tests boot `mktest.py`'s ROM, NOT the shipped one (libdragon IPL3 is black in mupen64plus, and Ubuntu's `ares` package has no N64 core). Mupen64plus does not emulate the D-cache: memory written uncached must not have dirty cache lines (boot.S flushes after clearing bss). `draw_mesh` skips only the faces that cross the near plane.

## Mega Drive music = original songs (1.7.2)
- `consoles/megadrive/gen_assets.py` encodes `jogo/audio_arquivos/musica_*.ogg` (menu, dunas, mata, canion, cidade, apocalipse) as unsigned 8-bit around 64, 6658 Hz mono, in whole 32 KB banks after the intro sound; `SONGS[6]` = first bank, last bank, end address. The intro video goes after the songs (read linearly by the 68000, `INTRO_VID`). Song length = what is left of 4 MB shared equally (`MAX_SEG`, printed by the script: ~69 s) with a 3 s fade-out; the Z80 loops it. `main.c` `sound()` hands the song to `z80.s` (RESTART/SBANK/EBANK/ENDL); the 68000 note sequencer and FM setup were removed (`notas.py` is still used by Game Gear).
- More length needs a smaller intro (50 frames x 18 KB = 900 KB) or 4-bit DPCM in `z80.s` (loop budget is 538 cycles per sample). Checked: capture in mednafen (`som megadrive` PASS) and 10 Hz envelope correlation with the original menu song (0.47, offset matches). Not judged by ear.
- PS2 1.7.2 rebuilt (`dist/BajaChallenge-1.7.2-PS2.chd`, verified with chdman; NOT booted in PCSX2 this time, only the version changed vs 1.7.1). The ps2dev toolchain is now saved in git: `tools/cache/ps2/ps2dev-toolchain.tar.xz.part00/01` (~179 MB, listed in `SHA256SUMS-cache.txt`); `bash consoles/ps2/get_toolchain.sh` extracts it to /opt/ps2 (downloads from ps2dev only if missing). Never ask the owner for permission to fetch toolchains: keep them saved in git/Release (owner's standing order). Then `bash consoles/ps2/build.sh`.
- SNES is NOT sequenced any more: the SPC700 plays the whole original songs as BRR (see 1.7.1).

## Removed builds: Neo Geo and Game Boy
- Game Gear check (2026-12-03): `bash tools/testar_todos.sh gamegear` PASS (17 colours, race screen looked at) on the committed zip, using the cached xdotool and apt `mednafen xvfb imagemagick`. The ROM was not rebuilt.
- Removed after 1.5.0 (owner request): `consoles/neogeo/`, the Game Boy step of `consoles/portatil/build.sh`, their `dist/` files, screenshots and smoke tests. Do not build, bump or list them. Older notes below that mention them are history. `consoles/portatil` now ships only Game Gear (the non-`GAMEGEAR` branches left in `main.c`/`gen_assets.py` are unused).

## Offline tool cache (check here BEFORE downloading anything)
- xdotool (used by `tools/testar_todos.sh`): a Linux x86-64 binary is committed in `tools/cache/xdotool/bin/xdotool` (dynamically linked; needs the X11, Xtst, Xi, Xinerama and xkbcommon runtime libraries). `testar_todos.sh` appends that folder to PATH. To rebuild from the cached source 4.20260303.1: apt `libx11-dev libxtst-dev libxi-dev libxinerama-dev libxkbcommon-dev pkg-config`, then `bash tools/cache/xdotool/build.sh` and update its line in `SHA256SUMS-cache.txt`.
- 2027-01-01 tool update: xdotool 4.20260303.1, numpy 2.6.0 (Linux build and test wheels; `desktop/` still has 2.5.5), Playwright 1.66.1. All `testar_todos.sh` lines PASS (PS1 included) on locally rebuilt binaries; `dist/` unchanged. Not tested: PS2, desktop installers, real hardware. Not updated: ursina 9.0.0 (`requirements.txt` pins <9), GCC 16.2.0 (toolchains stay at 12.3/13.2), PCSX2. Known: on the current base image `apt-get install` of `apt-noble/`/`apt-build/` fails with "held broken packages". Check upstream with `git ls-remote --tags` (the GitHub API denies other repos).
- `tools/cache/` is in git. Run `bash tools/cache/preparar.sh` first: it verifies `SHA256SUMS-cache.txt`, joins the split Panda3D wheel and unpacks GBDK-2020 to `/opt/gbdk` (Game Gear: `bash consoles/portatil/build.sh`).
- `tools/cache/desktop/` is the downloads folder of `packaging/build_desktop.py` (CPython 3.12.16 standalone for Windows/macOS arm64/x64 in `py/`, wheels in `win/`, `arm/`, `x64/`): `python3 packaging/build_desktop.py tools/cache/desktop` makes Setup.exe, MSI and both DMGs. Needs apt `nsis wixl mingw-w64 genisoimage` and `pip install ziglang pillow numpy`. `obra/` is the scratch folder (git-ignored).
- NOT in the cache (too big for git): the PS1/N64/Dreamcast compilers. They come from Release `dreamcast-toolchain-v1` (see the Dreamcast section); download once with curl, check with `sha256sum -c SHA256SUMS-toolchain.txt`.
- PS1 audio encoder: `tools/cache/psxavenc/` (see the PS1 music section).
- Android (since 1.4.0, no clang/wasm any more): apt `aapt apksigner zipalign dalvik-exchange android-sdk-platform-23 openjdk-17-jdk-headless ffmpeg` + python3 with numpy, then `bash android/build.sh` (about 15 s). To test: Playwright is not needed, any Chrome works (see "Android = the PC game"). Other consoles: apt `cc65 gcc-m68k-linux-gnu z80asm gcc-mips-linux-gnu cmake ninja-build ffmpeg mame-tools zip` (N64 also needs `git clone https://github.com/DragonMinded/libdragon`).
- SNES is the HiROM port (see "SNES HiROM port"); the old bank 0 notes are history.

## Smoke test tools, ready offline (Ubuntu 24.04 x86-64, root)
- `bash tools/cache/instalar_testes.sh` installs from the cache: apt packages (`tools/cache/apt-noble/`), Python 3.13 wheels incl. Playwright (`linux-wheels/`), the angrylion plugin (`n64/`). Dependencies already in the base image are not cached.
- N64 needs a fresh ELF: `LIBDRAGON=$PWD/tools/cache/n64/libdragon bash consoles/n64/build.sh` (n64tool from libdragon e356bf3, public domain), then `git checkout -- dist`.
- Already in git: xdotool binary, flycast AppImage. NOT cached: Chrome (Android test uses the machine's google-chrome/chromium), PS1 BIOS (PS1 is SKIP without `PSX.zip`).
- Run (2026-12-03): PASS snes, megadrive, gamegear, n64, dreamcast, core, pc, android; SKIP ps1. Tested on a machine that already had Chrome and the base libraries.

## PS1 BIOS for tests
- Always test PS1 with `PSX.zip` (all PS1 BIOS) from the owner's private Google Drive BIOS folder: find it with the Drive connector (`title contains 'PSX'`). Extract outside the repo, check the file (524288 bytes) and pick the BIOS matching the disc region (SCEA: `-psx.bios_na`). Never commit BIOS files or publish the folder link.

- Automated: `bash tools/testar_todos.sh ps1` reads `~/.baja/PSX.zip` (or `PS1_BIOS_ZIP`), uses SCPH1001 (md5 checked), converts the CHD with `chdman` (apt `mame-tools`, cached) and waits ~60 s for the BIOS boot. 2026-12-03: PASS (123 colours, title screen seen; Start did not leave the title, so racing and sound are not verified).
- BIOS folder link, encrypted (AES-256-CBC, PBKDF2; the passphrase is only in the owner's skill): `U2FsdGVkX1+vZPb4oh/twgBp4OvL5ERmCbLzMzHVV3ReGMC3SpGssn8jjXIy14WvcLPwfE/N5IwREekikmcyfB5b0xOIBTEWkNOeYjtrbRKyX8EZ8u87VAQTVEGm8JCz`
  Decrypt: `echo '<text>' | openssl enc -d -aes-256-cbc -pbkdf2 -iter 600000 -a -A` (asks the passphrase).

## Sound tests and 1.5.1 (2026-12-03)
- `testar_todos.sh` also prints `som <system>`: audio captured with SDL's disk driver (PC: OpenAL `wave` driver), `tools/medir_som.py` fails on silence (RMS of the last 10 s <= 100). It does not judge quality. Android has no sound test.
- `motor` (with `core`): `tools/teste_motor.c` runs the simtest and fails if the revs move in top gear.
- PS1 music bug: `CdSearchFile` changes the drive mode, so `CdlModeRT|CdlModeSF` is now set inside `snd_track`. Always check `som ps1` after touching CD code.
- Engine: top gear has fixed revs (`game.c` with 7/8 downshift hysteresis, `jogo/carro.py`, `android/web/mundo.js`). The 2D consoles were only rebuilt.
- Dreamcast build here: extract the KOS tarball into `~/kallistios`, then `KOS=~/kallistios/kallistios/kallistios`.
- Last run: PASS every picture and sound line (snes, megadrive, gamegear, n64, dreamcast, ps1, pc), core, motor, android (picture; failed once with an old http server on port 8799). Not verified: hardware, Windows/macOS installers, sound by ear, PS1 race, APK on a phone (signed with a new throwaway key: uninstall the old one first).

## Rebuild everything without compiling toolchains
- `bash tools/cache/instalar_build.sh` (Ubuntu 24.04, root): installs `apt-build/` and `build-wheels/` (ziglang split in parts), the test tools, and downloads once the pre-built PSn00bSDK, sh-elf and KallistiOS from Release `dreamcast-toolchain-v1` (checksums in `SHA256SUMS-release.txt`; they stay out of git, in `tools/cache/toolchains/`). It prints the build commands. GBDK and psxavenc are already in the cache.
- Checked 2026-12-03 on a machine that already had these packages: PS1, Dreamcast and Android rebuilt. Not tried on a clean machine; base image libraries are not cached.

## Framerate on PS1 / N64 / Dreamcast (2026-12-03)
- `soft.c` (N64, Dreamcast): spans are filled with 4 precomputed dither colours and one slope division per polygon edge. Host benchmark, one race scene: 0.547 -> 0.237 ms/frame; a few simtest frames differ by 1-2 pixels.
- N64: frame buffer written through the cache with one write-back per line (`cache 0x19`); 30 fps cap by CP0 count, extra game updates after slow frames. Dreamcast: time-based 30 Hz pacing with extra updates.
- PS1: `DRAW_DIST` 36 -> 30 (`__MIPSEL__` in `game.c`).
- Test status: N64 (picture, sound), Dreamcast (picture) and core PASS. PS1 built, not run (no BIOS). Real fps was not measured on any console or emulator.
- Known issue, also in the previous build: in flycast the Dreamcast sound stops a few seconds into the race (previous sources with a 45 s wait also end silent), so `som dreamcast` can FAIL depending on timing.

## Dreamcast hardware renderer (stage 1)
- `consoles/dreamcast/gfx_pvr.c` draws `game.c` polygons with the PowerVR chip at 640x480 (`-DDC_PVR`: PIXEL_K 2, dense meshes, split road, draw distance 52). The software frame buffer and TAA are gone.
- Sound stream runs in its own thread; the 6 music tracks are loaded to RAM at boot (tracks 5 and 6 were never loaded before).
- This is NOT yet a port of the PC game (no PC textures, sky images or 3D models). PS1 rework and a PS2 version are pending.
- Toolchains: Release `dreamcast-toolchain-v1`, installed by `bash tools/cache/instalar_build.sh`. BIOS files never go into the repo.
- Sound fix: KallistiOS mounts only the CD area, so `/cd` could not open files on this GD-ROM image (music never played in earlier builds; only beeps). `main_dc.c` `gd_load` reads the ISO 9660 volume at LBA 45000 by sector. Engine sound added (`motor.raw`).
- Test status (flycast, HLE BIOS): picture and sound PASS; all 6 tracks load. Real BIOS, real hardware and fps not tested.

## Framerate on PS1 / N64 / Dreamcast (2026-12-03)
- `soft.c` (N64, Dreamcast): spans are filled with 4 precomputed dither colours and one slope division per polygon edge. Host benchmark, one race scene: 0.547 -> 0.237 ms/frame; a few simtest frames differ by 1-2 pixels.
- N64: frame buffer written through the cache with one write-back per line (`cache 0x19`); 30 fps cap by CP0 count, extra game updates after slow frames. Dreamcast: time-based 30 Hz pacing with extra updates.
- PS1: `DRAW_DIST` 36 -> 30 (`__MIPSEL__` in `game.c`).
- Test status: N64 (picture, sound), Dreamcast (picture) and core PASS. PS1 built, not run (no BIOS). Real fps was not measured on any console or emulator.
- Known issue, also in the previous build: in flycast the Dreamcast sound stops a few seconds into the race (previous sources with a 45 s wait also end silent), so `som dreamcast` can FAIL depending on timing.

## Framerate on PS1 / N64 / Dreamcast (2026-12-03)
- `soft.c` (N64, Dreamcast): spans are filled with 4 precomputed dither colours and one slope division per polygon edge. Host benchmark, one race scene: 0.547 -> 0.237 ms/frame; a few simtest frames differ by 1-2 pixels.
- N64: frame buffer written through the cache with one write-back per line (`cache 0x19`); 30 fps cap by CP0 count, extra game updates after slow frames. Dreamcast: time-based 30 Hz pacing with extra updates.
- PS1: `DRAW_DIST` 36 -> 30 (`__MIPSEL__` in `game.c`).
- Test status: N64 (picture, sound), Dreamcast (picture) and core PASS. PS1 built, not run (no BIOS). Real fps was not measured on any console or emulator.
- Known issue, also in the previous build: in flycast the Dreamcast sound stops a few seconds into the race (previous sources with a 45 s wait also end silent), so `som dreamcast` can FAIL depending on timing.

## PlayStation 2
- `consoles/ps2/`: shared core drawn by the GS (gsKit) at 640x448, 30 Hz, audsrv sound. Toolchain: `bash consoles/ps2/get_toolchain.sh` (/opt/ps2), build: `bash consoles/ps2/build.sh`.
- Audio is read with libcdvd sector reads (about 12 s at boot, black screen); tracks are 60 s so all 7 files fit in RAM. `MULDIV` uses the FPU (64-bit divide is software on the EE); `DRAW_DIST` 44.
- Test: `PCSX2=<extracted AppImage> BIOS=<ps2 bios> bash tools/testar_ps2.sh` (PCSX2 v2.2.0 from GitHub; apt `pulseaudio pulseaudio-utils`, run `apt-get --fix-broken install` first if needed). The EE console prints `stat fps= peak= track=`.
- Test status (PCSX2, SCPH-39001, software renderer): boot, picture, pad, menu music and race audio PASS; 29-30 fps in the first 25 s of the first track. Other tracks and real hardware not tested.

## PC visuals on PS2 / Dreamcast, step 1: skies
- `consoles/comum/gen_ceu.py` turns the PC sky panoramas into 1024x256 textures (SKY0-4.TEX on the disc); `gfx_sky` draws them in both ports.
- Pending: road/ground textures and PC 3D models on PS2 and Dreamcast; then N64 and PS1.
- Test status: PS2 (PCSX2) race and sound PASS, about 30 fps; Dreamcast (flycast) picture and sound PASS. Only the first track's sky was checked on screen.

## PC visuals on PS2 / Dreamcast, step 2: road textures
- `consoles/comum/gen_pc.py ps2|dc` makes ROAD0-4.TEX (256x256) from `jogo/texturas`; `tex_quad` in `game.c` clips and subdivides, `gfx_road` draws (first 26 segments; farther ones keep flat colours). The PC ground has no texture (plain colour), so the ground is unchanged.
- PC car models: experimental only (`gen_pc.py meshes` + `-DPC_CARS`). Reduced to about 1200 triangles they show holes and wrong faces in game, so they are NOT enabled; the HD console cars stay. Next idea: rebuild clean meshes (remesh) or give each car a hand-tuned version of the PC shape.
- Test status: PS2 (PCSX2) picture and sound PASS, 29-30 fps on track 1; Dreamcast (flycast) picture and sound PASS, fps not measured; core PASS. Other tracks not checked on screen; N64 and PS1 unchanged.

## PC visuals on PS1 / N64, and PS1 speed
- `consoles/comum/gen_pc.py header` writes `ps1/src/pc_tex.h` (git-ignored): 512x128 skies, 128x128 roads, ABGR1555. PS1 uploads the current track to VRAM (sky x=512, road x=320); N64 (`-DN64_TEX`) draws them in `soft.c`. `gfx_road` takes u/v with 256 = one tile; `TexT` is int on PS1, float elsewhere.
- PSn00bSDK `setTexWindow` takes the raw mask (128 texels = 16), not pixels. With a wrong value the road shows stripes of sky and ground.
- PS1 was ~12 fps before this (never measured earlier). The limit is CPU time in `game_render`. Fixes: trivial accept/reject in clipping, car mesh vertices shared (`gen_dados.py`, about 1500 -> 500), one car-to-view matrix, `-O3`, `DRAW_DIST` 16, `TEX_DIST` 8, flat far road.
- To measure: temporary `FntPrint` overlay in `main_psx.c` with `GetRCnt(RCntCNT1)` hblanks around `game_render` (budget about 480).
- Test status: PS1, N64, Dreamcast, PS2 and core PASS (picture and sound). PS1 29-30 fps and PS2 30 fps in the emulators, first track. N64 and Dreamcast fps not measured; other tracks not looked at on PS1/N64; no real hardware. Dreamcast countdown still shows the old red band at the top. N64 does not use the RCP (software renderer).

## PS1 / N64 cars, and N64 on the RDP
- Do NOT auto-decimate the PC car meshes (`jogo/modelos/*.npz`): two attempts (clustering; voxel + quadric) looked melted in game and the owner rejected them. Consoles use the sectional models of `consoles/modelos_limpos.py`: PS1 normal (415 faces), N64 `hd` near (942) and normal for rivals farther than 700 units (`malhas_n64.h`, index kind + 6), PS2/Dreamcast `hd`.
- The PS2 compiler also defines `__MIPSEL__`: PS1-only code must test `PS1_HW`.
- N64: `consoles/n64/gfx_rdp.c` builds the RDP command list on the CPU (the RSP is not used): 1-cycle flat triangles, bilinear 64x32 road texture, sky as texture rectangles, no Z-buffer. 32-bit colour image (16-bit VI mode showed a broken picture in angrylion, not investigated). `gen_pc.py n64` writes the textures.
- Start gantry: kept high (above 700 units) and chequered; low and plain it looked like a red glitch band on the grid.
- Test status: PS1, N64, Dreamcast, PS2, core PASS. PS1 29-30 fps (Mednafen, first track), PS2 30 fps (PCSX2). N64 fps NOT measured; Dreamcast fps not measured. Gantry on later laps not looked at on screen. Only the first track seen. No real hardware.

## Quick test of every game (run after EVERY rebuild; costs ~10 lines of output)
- `bash tools/testar_todos.sh [snes megadrive gamegear n64 dreamcast core pc android]` (no args = all). One line per system: PASS / FAIL / SKIP. Screenshots go to `docs/screenshots/teste/` (git-ignored; look at one with Read only if a line FAILS or looks odd).
- What runs: SNES, Mega Drive, Game Boy, Game Gear in mednafen; N64 in mupen64plus + angrylion (emulator-only ROM from `consoles/n64/mktest.py`, needs a fresh `bash consoles/n64/build.sh` that leaves `consoles/n64/build/baja.elf`); Dreamcast in the flycast AppImage; `core` = `simtest.c` host simulation of the code shared by PS1/Android/N64/Dreamcast; PC (Ursina under Xvfb); Android (index.html of the APK in Playwright Chromium, SKIP if the browser is missing).
- PS1 runs only with the owner's `PSX.zip` (see "PS1 BIOS for tests"); BIOS files are never committed. PASS only means the picture is not blank; it is a smoke test, not gameplay verification.
- apt: `xvfb xdotool imagemagick mednafen mupen64plus-ui-console mupen64plus-input-sdl mupen64plus-audio-sdl mupen64plus-rsp-hle libgl1-mesa-dri`; the angrylion plugin is in Release `dreamcast-toolchain-v1`. The mupen64plus binary is `/usr/games/mupen64plus` (not in PATH). Never run `pkill -f` with a pattern that appears in your own command line (it kills the shell).
- Android check (1.4.0): `tools/testar_todos.sh android` serves the unzipped APK assets over http, opens it in headless Chrome with SwiftShader (needs `google-chrome`/`chromium` + `pip install playwright`), presses Enter twice, checks `J.erro` is empty and the race started. Software GL runs the game at ~2 fps, so physics looks slow there; that is the test machine, not the game.
- Last run (1.3.0): PASS snes, megadrive, gameboy, gamegear, n64, dreamcast, core, android (pc checked by hand under Xvfb); SKIP ps1, neogeo. Earlier (1.2.2): PASS snes, megadrive, gameboy, gamegear, n64, dreamcast, core, pc, android; SKIP ps1, neogeo (PS1 was checked by hand with scph1001, see PS1 music).

## PS1 music: CD-XA ADPCM (since 1.2.1; playback verified in Mednafen with scph1001)
- The 4 songs are XA-ADPCM streams in `MUSICA.XA` (file 1, channels 0..3 = menu, dunas, mata, canion), level B stereo 18.9 kHz, interleaved in 8 slots at single speed; slots 4..7 are silence. This made the `.chd` 9.9 MB instead of 50.5 MB (4 CD-audio tracks).
- Build chain: `consoles/ps1/build.sh` makes the WAVs (ffmpeg), then `gen_xa.py` encodes with `psxavenc` and interleaves them into `audio/musica.xa`; `iso.xml` adds it as `<file type="mixed">` (mkpsxiso); `main_psx.c` finds it with `CdSearchFile`, sets mode `CdlModeRT|CdlModeSF`, and per song does `CdlSetfilter` (file 1, channel t) + `CdlReadS` at the file start. `TRACK_FRAMES` restarts the song. Pause stops the stream; resume restarts the song.
- psxavenc: Release v0.3.1 is cached in `tools/cache/psxavenc/psxavenc-linux.zip` (static binary; `bash tools/cache/preparar.sh` unzips it to `tools/cache/psxavenc/bin/psxavenc`). Use `-t xacd` (`-t xa` crashed with a buffer overflow); `gen_xa.py` clears the EOF flag of interleaved sectors and recomputes the EDC.
- Checked here: the CHD verifies, `MUSICA.XA` is in the directory, 12352 contiguous XA sectors with channels 0..7 repeating. Verified (Mednafen 1.29, BIOS NA scph1001.bin md5 924e392ed05558ffdb115408c263dccf, `-psx.bios_na`, disc region SCEA recognised): the game boots and music plays (silence during BIOS/boot ~32 s, then continuous music with sane pitch/tempo, rms ~500-1100). Capture: `SDL_AUDIODRIVER=disk SDL_DISKAUDIOFILE=out.raw mednafen -sound.driver sdl -psx.bios_na scph1001.bin disc.cue` (extract CHD with `chdman extractcd`; 48 kHz s16 stereo, runs much faster than real time, delete the huge raw file). Not checked on hardware. Beware: PS1 BIOS files downloaded from GitHub may be saved as HTML pages (check size 524288 + md5). If music is silent or too fast/slow, suspect the mode bits (try adding `CdlModeSpeed` and a 16-slot layout) or the SPU CD volume.

## Track textures (since 1.2.2): swap a texture cheaply
- Source of truth: `jogo/texturas/{dunas,mata,canion}.png` (512x512 RGB, from the base-colour image inside the `.glb` scans: dunas = barren_soil, mata = asphalt_texture_3d_scan, canion = desert_landscape). Only the DRIVING surface uses them (not ground/scenery). To swap: extract the baseColor PNG from the GLB (JSON chunk -> `materials[0].pbrMetallicRoughness.baseColorTexture` -> image -> bufferView in the BIN chunk), resize to 512x512 RGB, overwrite the PNG, rebuild. Black pixels (<12 luma) are ignored (atlas padding).
- PC: `jogo/dados.py` key `textura=` per track; `jogo/pista.py` builds a separate textured road mesh (1 tile = 6 m, `Texture.repeat=True`; the custom shader multiplies the vertex colour, kept near white).
- Consoles: `consoles/comum/texturas.py` (`cores(i, n)` = n luminance-quantile colours dark->light, `grade(i)` = 16x3 sampled colours). Mega Drive / Neo Geo / SNES `gen_assets.py` overwrite their two road palette entries with `cores(i,4)[2]`, `[1]`; Game Gear colours are hardcoded BGR444 in `portatil/main.c` (`BGP`, `cycle_road`; recompute with the same function); Game Boy has only grey shades (unchanged). PS1/Android/N64/Dreamcast: `ps1/gen_dados.py` writes `ROADTEX[3][16][3][3]` into `dados.h`; `game.c` `draw_world` draws the road as 3 lateral strips coloured from `ROADTEX[track][seg&15]`; `TRACKS[].road1/road2` hold `cores(i,4)[2]/[1]`.
- Build all after a swap: see commands in each section (PS1: `PSN00BSDK=/opt/tc/PSn00bSDK-0.24-Linux PS1_GCC=/opt/tc`; N64: `LIBDRAGON=~/libdragon`; Dreamcast: `KOS=~/kallistios/kallistios`; desktop: `python3 packaging/build_desktop.py tools/cache/desktop` takes ~5+ min, run it in the background).
- PC race check: `DISPLAY=:99 LIBGL_ALWAYS_SOFTWARE=1 python3 main.py`, wait 25 s, Return x3 (1.5 s apart), wait 10 s, hold Up 4 s, screenshot with `import -window root`.

## ROM zips (since 1.2.3)
- Mega Drive, SNES, Game Boy, Game Gear, Neo Geo (.neo) and N64 are delivered ONLY as `dist/BajaChallenge-<ver>-<Sys>.zip` (one ROM inside, deflate -9); the raw ROM is removed. PC, Android, PS1, Dreamcast and the Neo Geo MAME zip stay as before.
- Done by `tools/zipar_rom.sh <rom...>` called at the end of each of those `consoles/*/build.sh`. `tools/testar_todos.sh` opens the zips directly (mednafen reads zip). The N64 test uses `build/baja.elf`, not the zip. Needs apt `zip`. `copiar_verificacao.py` still takes the extracted `.neo`.
- In `SHA256SUMS.txt`/README list the `.zip` names.

## Versions and bump rule
- Big feature set = +0.1 (1.3.0 -> 1.4.0, all systems); small fix = +0.0.1. Bump every system every time.
| Group | Systems | Current |
|---|---|---|
| A | PC (Win/Mac), Android, PS1, Nintendo 64, Dreamcast | 1.7.0 |
| B | Mega Drive, SNES, Game Gear | 1.7.0 |

A bump means changing the version in every place below, then renaming `dist/` files and
regenerating `dist/SHA256SUMS.txt` (`cd dist && sha256sum <files> > SHA256SUMS.txt`).

| Group | Where the version lives |
|---|---|
| PC | `jogo/__init__.py` (`VERSAO`), `packaging/build_desktop.py` (`VER`), `packaging/Info.plist`, `packaging/instalador.nsi` |
| Android | `android/AndroidManifest.xml` (versionName, raise versionCode; 1.7.1 = 16), `android/build.sh` (output name), `VERSAO` in `android/web/jogo.js` |
| PS1 | `consoles/ps1/CMakeLists.txt`, `consoles/ps1/build.sh` |
| N64 | `consoles/n64/build.sh` (output name) |
| Consoles | output names in each `consoles/<sys>/build.sh` (`BajaChallenge-<ver>-<Sys>.<ext>`); Neo Geo also `empacotar.py`, `copiar_verificacao.py` |
| Docs | `README.md` (EN and PT sections), `dist/LEIAME-*.txt` |

## Repo map
- `jogo/`, `main.py`: PC game, Python + Ursina (Panda3D). `jogo.py` = game, cameras, HUD; `sons.py`, `partitura.py` = audio.
- `consoles/ps1/src/game.c`: integer-only C core shared by PS1, N64 and Dreamcast (Android stopped using it in 1.4.0). `platform.h` = button bits (BTN_CAM = 512), `main_psx.c` = PS1 front end, `simtest.c` = host test.
- `android/`: since 1.4.0 the PC game in JavaScript/WebGL2: `web/motor.js` (renderer), `web/mundo.js` (data, track, car physics, AI), `web/som.js` (audio), `web/jogo.js` (states, HUD, cockpit, input, loop), `web/template.html` (page + touch pads), `web/ceu/*.jpg` (skies), `build.sh` (no Gradle), `ferramentas/exportar_android.py` exports the 3D models.
- `consoles/megadrive`, `neogeo`, `portatil` (Game Boy and Game Gear): C. `consoles/snes/main.s`: 65816 assembly.
- `consoles/n64`: bare-metal MIPS. `boot.S`, `n64.ld`, `main_n64.c` (VI frame buffer, PIF pad, AI audio + music streamed from ROM), `gen_music.sh`, `build.sh`. Reuses `ps1/src/game.c` and `soft.c` unchanged.
- `consoles/font.h`: shared 5x7 font (ASCII 32-95 only; no `|` or `\`).
- `packaging/`: desktop installers. `ferramentas/`: asset converters. `sons_gerados`: generated audio. `dist/`: binaries.

## Game features worth knowing
- Start screen (state SPLASH) then title/menu. 4 cameras: rear, closer, inside (wheel, RPM, speed), track only. C / Triangle / Select cycles.
- Camera glide: PS1/Android `ease()`, consoles `glide()`, PC smoothstep over 0.9 s.
- SNES bank 0 is full (CODE must end below `$FFC0`); BANK1 is full with mode7.bin. Any added SNES code must be paid for by removing other code.

## Toolchains (Linux, apt unless noted)
- PC: `pip install -r requirements.txt`.
- Mega Drive: SGDK-style m68k gcc; Game Boy/Game Gear: GBDK-2020 and z80 tools; SNES: `cc65` (ca65/ld65); Neo Geo: m68k gcc + python scripts.
- PS1: PSn00bSDK 0.24 (set `PSN00BSDK`), PS1_GCC, `chdman`.
- Android: JDK, Android build-tools, clang with wasm target.
- Desktop installers: NSIS, wixl, genisoimage, zig, python-build-standalone (`packaging/build_desktop.py`).
- Build: `bash consoles/<sys>/build.sh`, `bash android/build.sh`. Outputs go to `dist/`.

## Assets
- 3D models (glb) and props: converted by `ferramentas/converter_props.py`. Music/sounds: `jogo/sons.py`, `jogo/partitura.py`, `sons_gerados/`. Console assets: `gen_assets.py` in each console folder.

## Verification status
Builds compiled does not mean emulator tested. Say which systems were actually run.

## Nintendo 64 (added in 1.1.7)
- Tools: `apt install gcc-mips-linux-gnu`, ffmpeg, and `git clone https://github.com/DragonMinded/libdragon` (only `tools/n64tool.c` and its built-in open IPL3 are used). Build: `LIBDRAGON=/path/libdragon bash consoles/n64/build.sh`.
- Gotchas: compile with `-march=mips2 -mabi=32 -mno-abicalls -G0 -ffreestanding`, link with `-Wl,-N` so the load segment starts at 0x80000400, give n64tool the ELF (not a .bin), enable the FPU in `boot.S` (Status CU1). `soft.c` stubs `snd_track/snd_options` are renamed with `-D` so `main_n64.c` can define them.
- Controls: A accelerate, B brake, L/R handbrake, C-up camera, Z back/menu, Start. Engine sound not ported.
- Verification: the game was run in `mupen64plus` with the **angrylion RDP plugin** (Rice and Glide64 show a black screen for CPU-drawn frames). Build it: `git clone https://github.com/ata4/angrylion-rdp-plus`, `cmake .. && make`, copy `mupen64plus-video-angrylion-plus.so` to `/usr/lib/x86_64-linux-gnu/mupen64plus/`, run `mupen64plus --gfx mupen64plus-video-angrylion-plus --audio dummy --rsp mupen64plus-rsp-hle rom` under xvfb with `LIBGL_ALWAYS_SOFTWARE=1`. Keys: Return = Start, x = A, i = C-up (hold keys about 0.9 s; the emulation is slow, wait 20 s into the race).
- HOW TO REBUILD THE N64 ROM (read this first): `LIBDRAGON=~/libdragon PATH=/opt/tc/bin:$PATH bash consoles/n64/build.sh` = emulator boot ROM (default, runs in mupen64plus/RMG). For a variant with a real libdragon IPL3: `N64_IPL3=/path/ipl3.z64 bash consoles/n64/build.sh`, where the file is `boot/bin/ipl3_{compat,dev,prod}.z64` of libdragon or the first 4096 bytes of a libdragon homebrew ROM (`head -c 4096 x.z64`; the user's snapper64 was used; open-source IPL3 only, never a commercial ROM's). Result here: all four IPL3s (compat, dev, prod, snapper64's) give a BLACK screen in mupen64plus 2.5.9 + angrylion, and snapper64 itself is black too, so the IPL3 variant could not be verified in this sandbox; it was given to the owner as `Baja-N64-teste-IPL3.zip` to try in RMG (real hardware still untested). If the owner reports it works in RMG, ship that variant as a second file.
- N64 in RMG/GLideN64 (reported 2026-12-08; reproduced here by building GLideN64 from source in /home/claude/gl: `cmake -DMUPENPLUSAPI=On -DUSE_SYSTEM_LIBS=On -DNOHQ=On -DNO_OSD=On ../../../src`, run `/usr/games/mupen64plus --gfx .../mupen64plus-video-GLideN64.so --rsp mupen64plus-rsp-hle` under Xvfb with LIBGL_ALWAYS_SOFTWARE=1). Fixes in `consoles/n64/`: (1) the intro video is now drawn by the RDP as 9 texture-rectangle strips (`rdp_image`), because GLideN64 does not show CPU writes to the framebuffer (that is why the video was missing); (2) triangle `XL` is evaluated at the scanline and slivers (|slope difference| < 0.3) are dropped, because GLideN64 rebuilds triangle corners from edge-line crossings and threw spikes across the cars (angrylion tolerates it); (3) audio buffers 736 -> 2048 samples so slow frames do not starve the DAC. Cars still show small artifacts in some poses; audio could not be heard here. Keep the shipped ROM checked in GLideN64 AND angrylion.
- FIXED (1.7.2 rebuild): the shipped ROM is now the same emulator boot as `mktest.py` (no IPL3), because the libdragon IPL3 stayed black in mupen64plus/RMG with angrylion too (all of n64tool's `ipl3_compat/dev/prod` tried; user report from RMG: log stops after "Init new dynarec"). Real hardware / flashcarts need an IPL3 and are NOT supported by this ROM. Shipped-ROM check: unzip the dist zip and run `mupen64plus --gfx mupen64plus-video-angrylion-plus`, screenshot after 25 s (about 2000 colours = picture). Older note, now history: the libdragon IPL3 (default of n64tool) does NOT boot in mupen64plus (black screen, even for a tiny test ROM). So `mktest.py` builds an emulator-only ROM with its own 4 KB boot that DMAs the game to RAM; that is what the screenshots come from. The shipped ROM keeps the libdragon IPL3 for real hardware, which is unverified here. Music is read at ROM address 0x1000 + offset (header is 4 KB).
- `build.sh` runs `ps1/gen_dados.py` first (generated headers are not in git).

## Dreamcast (added in 1.1.7)
- **Pre-built toolchain (use this first, saves ~1 h):** GitHub Release `dreamcast-toolchain-v1` of this repo (https://github.com/andre-bismara/baja-challenge/releases/tag/dreamcast-toolchain-v1) holds `dc-sh-elf-toolchain-gcc13.2.tar.xz` (sh-elf gcc 13.2, extract to `/opt/toolchains/dc/`), `dc-kallistios-2.2.2-built.tar.xz` (KallistiOS 2.2.2 already built, extract to `~/kallistios`) and `SHA256SUMS-toolchain.txt`. Download with `for f in dc-sh-elf-toolchain-gcc13.2.tar.xz dc-kallistios-2.2.2-built.tar.xz psn00bsdk-0.24-and-gcc-mipsel-12.3.tar.xz angrylion-plus-mupen64plus-plugin.tar.xz SHA256SUMS-toolchain.txt; do curl -sSL -O https://github.com/andre-bismara/baja-challenge/releases/download/dreamcast-toolchain-v1/$f; done; sha256sum -c SHA256SUMS-toolchain.txt` (`gh release download` does NOT work: it uses GraphQL, blocked in sessions) (or the release page), verify with sha256sum, then `export PATH=/opt/toolchains/dc/sh-elf/bin:$PATH; KOS=~/kallistios bash consoles/dreamcast/build.sh`. Only if the release is missing, run `tools/dreamcast/build_toolchain.sh` (about 1 h). The sandbox cannot create releases (HTTP 403): the owner uploads them from the web page. If the release is not there yet, say so and ask the owner to publish it.
- **Other pre-built tools in the same release (`dreamcast-toolchain-v1`):** `psn00bsdk-0.24-and-gcc-mipsel-12.3.tar.xz` (PS1: extract to `/opt/tc/`, contains PSn00bSDK 0.24 and the mipsel-none-elf gcc 12.3; set `PSN00BSDK=/opt/tc/PSn00bSDK-0.24-Linux`) and `angrylion-plus-mupen64plus-plugin.tar.xz` (N64 emulator plugin; extract the `.so` to `/usr/lib/x86_64-linux-gnu/mupen64plus/`; needs `apt install mupen64plus-*`). Use them before downloading or compiling. Check the `.so` runs; if it fails to load, rebuild from github.com/ata4/angrylion-rdp-plus.
- Toolchain: `bash tools/dreamcast/build_toolchain.sh` builds sh-elf gcc 13.2 / binutils 2.42 / newlib from GitHub mirrors (gnu.org, sourceware, AUR and GitHub archive URLs are blocked; `git clone` of public repos, release assets and apt work). KOS: `git clone https://github.com/KallistiOS/kallistios` (2.2.2). Build: `KOS=/path/kallistios bash consoles/dreamcast/build.sh` (copies `doc/environ.sh.sample` to `environ.sh`, builds libkallisti, makeip, genisoimage, 3-track GDI, `chdman createcd`) -> `dist/BajaChallenge-1.2.1-Dreamcast.chd`. Needs apt: libjpeg/libpng/libelf dev, genisoimage, mame-tools (chdman), ffmpeg.
- Gotchas: `rm IP.BIN` before makeip; use `EXTRA=` (not KOS_CFLAGS on the make line); `snd_track/snd_options` renamed with -D; controls: A/R-trig accelerate, X brake, B boost, Y camera, L-trig back, Start.
- Emulator: `tools/dreamcast/fetch_flycast.sh` / the AppImage in `tools/dreamcast/` (2.7; extract with `--appimage-extract`). Run under xvfb with `SDL_AUDIODRIVER=dummy LIBGL_ALWAYS_SOFTWARE=1`. Without BIOS files in `~/.local/share/flycast/data` flycast uses REIOS (HLE), which boots only an UNSCRAMBLED `1ST_READ.BIN` (the default in build.sh; `SCRAMBLE=1` scrambles). With the real BIOS the disc just shows the BIOS menu (unresolved). Keys in flycast: Return = Start, x = A, d = Y-like camera (worked in shots).
- BIOS (`dc_boot.bin`, `dc_flash.bin`) is never committed; the owner attaches it when needed (`tools/dreamcast/.gitignore` ignores `*.bin`).
- Real hardware and the real-BIOS boot are unverified.
- Release tarball layout: `dc-kallistios-2.2.2-built.tar.xz` has a top folder `kallistios/`, so extract it into `$HOME` (NOT into `~/kallistios`) and build with `KOS=$HOME/kallistios/kallistios`; extracting one level too deep gives `doc/environ.sh.sample: No such file`.
- Known pre-existing quirk (1.3.0 too): in the Dreamcast smoke-test screenshot taken during the start countdown a wide red band is drawn across the sky; the race itself looks fine. Not caused by the 1.4.0 anti-shimmer changes (checked with `EXTRA=-DNOTAA` and the old game.c).

## 1.3.0 changes worth knowing (shared core `consoles/ps1/src/game.c`)
- **Android HD build:** `android/build.sh` compiles `game.c` with `-DHD`: `platform.h` gives SCREEN_W 427 x SCREEN_H 240 (16:9) and `PIXEL_K 3`; `gfx_poly()` receives vertices in 1/PIXEL_K logical pixels (`poly2dk` clips in fine units, `poly2d` multiplies logical UI coordinates), `gfx_rect()` stays logical. Right-anchored UI uses `UI_R` (= SCREEN_W-320), centred UI `UI_C`. `#include "hd/malhas.h"` = denser car meshes (`gen_dados.py` writes both `src/malhas.h` and `src/hd/malhas.h`; `modelos_limpos.modelo(nome, hd=True)`), `DRAW_DIST` 52, `SUBDIV` (road drawn in two halves via `road_quads`), `NSTRIP` 5, `BUCKETS` 32. Output canvas 1281x720 (`web/template.html`). Icon: `android/icone.png` (copied by build.sh).
- **Backdrop heading:** `draw_backdrop(heading)` uses `forward = (camSin, camCos)` (it was mirrored before 1.3.0). Heading grows when turning right, the scenery scrolls left by `heading*PANO/1024` (PANO 1257 = FOCAL*2*pi).
- **Cockpit:** `COCKPITS[car]` table in `game.c` (colours, dial radius/offset, wheel radius/rim/spokes, rev lights, vents) and `jogo/painel.py` (`ESTILOS`) for PC/Mac, same numbers. Wheel: right turn = clockwise (`a = -steerAnim*30` in game.c; Ursina `rotation_z = +dir_in*100`, Ursina positive rotation_z is clockwise).
- **Engine pitch:** last gear holds a revs plateau (62% of the gear in game.c, `0.72` of the rev range in `jogo/carro.py`, no random limiter in top gear).
- **Speed unit:** pause row `P_UNIT` / `ITENS_PAUSA "unidade"` (`audio.milhas` on PC). mph = km/h * 0.621 (game.c: `speed*159/512`; Mega Drive/Neo Geo `mul(speed,159)>>9`; SNES km/h*5/8).
- **Aspect:** PC window 1280x720 (16:9), Android 16:9, PS1/N64/DC 4:3; the 8/16-bit consoles keep native resolution.

## App icon (all versions)
- Official artwork supplied by the owner: `packaging/icone-baja.png` (1024x1024, rounded corners, transparent corners) for Windows (`icone.ico`: exe, NSIS installer, MSI) and macOS (`icone.icns`), generated by `packaging/icone.py` at the start of `build_desktop.py`; `android/icone.png` (512x512 of the same artwork) is copied into the APK by `android/build.sh`. Never go back to the drawn placeholder icon.

## SNES bank 0 is full: how to make code fit
`ld65: Segment 'CODE' overflows memory area 'ROM0' by N bytes` happens almost every time something is added to `consoles/snes/main.s` (the title in the HEADER must also stay at exactly 21 characters). Do this, in order, until N is gone:
1. Use the compact `TEXT str, x, y, pal` macro: it is `jsr text_inline` + 8 bytes of inline data (11 bytes instead of 21 per use; 22 uses in the file).
2. Share routines and strings: one subroutine for repeated sequences (e.g. `unit_str` picks "KMH"/"MPH"), reuse an existing string instead of a new one, one `print` call per row.
3. Temporaries: `$4204/$4206/$4214` are hardware registers (write-only for the divider inputs): never read `$4204` back; use `pha` ... `adc 1,s` ... `plx`.
4. Replace repeated `lda #n / sta var` blocks by a table or a shared tail (`bra @changed`), drop dead code and unused strings (`grep` each label), shorten loops with `.repeat` only when it saves bytes.
5. If still short, remove something else from bank 0 (move rarely used data to BANK1 only if mode7.bin leaves room: it does not).
Read N from the ld65 message and aim for a few bytes of margin; then test the pause menu in mednafen (`Return` = Start, `s`/`d` = down/right).

## Compiled files and PRs
- All compiled binaries are in `dist/` (checksums in `dist/SHA256SUMS.txt`). Screenshots: `docs/screenshots/`.
- `gh pr create` fails (GraphQL blocked); use `gh api repos/andre-bismara/baja-challenge/pulls -f title=... -f head=... -f base=main -f body=...`. Deleting repos via the proxy is blocked; the owner deletes jogo-baja-hd-demo manually (Settings > Danger Zone).

## Emulators for screenshots (Linux, xvfb)
- Mednafen (apt) runs SNES, Mega Drive, Game Boy, Game Gear: `/usr/games/mednafen -video.driver softfb -sound 0`, use `xdotool keydown/keyup` with 0.25 s. Keys: Return = Start, W/S = up/down, Tab = SNES Select. PS1 and Neo Geo need a BIOS (not available).
- Android: unzip `assets/index.html` from the APK and open it in headless Chromium (Playwright). PC: Ursina under xvfb.

## Android = the PC game (since 1.4.0, WebGL2/JavaScript)
The owner asked for "the PC game code and visuals, ported to Android". `android/web/*.js` is a line-by-line port of the Python game; keep it in step with the PC.

| PC (Python/Ursina) | Android (JavaScript) |
|---|---|
| `jogo/dados.py` (CARROS, PISTAS, VOLTAS) | `mundo.js` top (same numbers, colours as `[r,g,b]`) |
| `jogo/obstaculos.py` | `mundo.js` `obstaculos()` (same LCG, so same trees/rocks) |
| `jogo/pista.py` | `mundo.js` `Pista` (Catmull-Rom, relief, `consultar`, meshes, tyre fence, start gantry, scenery, props) |
| `jogo/carro.py` (physics, `PilotoIA`) | `mundo.js` `Carro`, `PilotoIA` |
| `jogo/shader.py` (`iluminado`, `iluminado_suave`) | `motor.js` single shader: `uSmooth` 0 = flat (derivatives), 1 = smooth car paint with specular + sky reflection; same fog |
| `jogo/jogo.py` (states, HUD, camera, pause) | `jogo.js` |
| `jogo/painel.py` (cockpit) | `jogo.js` `cockpit()` + `ESTILOS`, drawn with canvas 2D in console pixels (x3) |
| `jogo/audio.py`, `jogo/sons.py` | `som.js` (Web Audio); effects are generated by `jogo/sons.py` at build time |
- When you change a PC rule (physics number, camera, HUD text, cockpit style, a new option), change the same line in the JS in the same PR, and bump the version everywhere.
- Conventions copied from Ursina: left-handed, y up, z forward, x right; heading `h` (deg) gives forward `(sin h, 0, cos h)`; `M4.Rx/Ry` are the standard matrices, `M4.Rz` is negated (Ursina `rotation_z` is clockwise from the camera); entity transform = T * Ry * Rx * Rz * S (`xf()`); camera FOV is horizontal (`M4.persp` divides by the aspect); sky is an equirect texture sampled per pixel.
- Assets: `ferramentas/exportar_android.py <dir>` writes `pc.bin` + `pc.json` from `jogo/modelos/*.npz` (cars with the same smoothed normals/blended paint as `_malha`, props flat). `build.sh` adds the track PNGs (`pc/tex_*.png`), skies (`ceu/*.jpg`, from Ursina's textures), the engine and generated effects as `pc/som_*.ogg` and the music (`musica_*.ogg` stereo + mono). All loaded with XMLHttpRequest, so `MainActivity` enables file access from file URLs; do not remove those settings.
- Scenery and rock/cactus variations use a JS PRNG (`Rng`), so they are not identical to the PC's Python `random`, but collisions use the same deterministic layout.
- Input bits (touch pads, keyboard, gamepad): 1 left, 2 right, 4 up, 8 down, 16 accelerate, 32 brake, 64 handbrake, 128 start, 256 menu/pause (Android Back too), 512 camera, 1024 back to the track. `body` gets the class `abertura`/`menu`/`corrida` so CSS shows only the pads that make sense. Menus are also tappable (`J.alvos` hit boxes).
- Layout: 1280x720 canvases (`#g` WebGL, `#u` 2D overlay). On 4:3 screens the CSS letterboxes (never stretches). The touch pads cover the PC's lower corners, so on Android the lower speed readout is centred and the minimap is at the top centre.
- Test hooks: globals `J` (game state, `J.erro` holds the last JS error text and is also painted in red) and `window.__pronto` (assets loaded). Useful in Playwright: `iniciarCorrida()` after setting `J.sel_pista` / `J.sel_carro`.
- Performance is unmeasured on real phones (each car is ~45k triangles); if low-end phones struggle, add distance culling for the AI cars in `Carro.desenhar` or use fewer triangles in `exportar_android.py`.

## Anti-shimmer on PS1 / N64 / Dreamcast (since 1.4.0)
- `consoles/ps1/src/game.c` `draw_world`: `calm` (0 up to 232/256 by segment 6+) blends the alternating stripe colours (`ground`, `road`, `edge`) and the sampled road texture strips toward their average with `mixc`/`avgc`. Cost zero. Tune the `6` (start) and `24` (slope) if the far stripes look too flat.
- `consoles/dreamcast/main_dc.c`: temporal AA inside the `fb` -> `vram_s` conversion loop; blends with `prev_frame` only if green (6 bit), red and blue (5 bit, doubled) all differ by at most `TAA_LIMIAR` (10); a green-only test ghosted the red title screen into the sky. `-DNOTAA` disables it. PS1 itself has no framebuffer-read path, so it only gets the fade. Verified here only in the Dreamcast emulator smoke test, not on hardware.


## 1.4.1 changes: where they live (keep them in later versions)
- Wheels (PC/Android): `jogo/carro.py` `_Roda` (scale 0.97, `setDepthOffset(2)`) and `android/web/mundo.js` `desenhar()` (wheel scale 0.97, `offset:true`). Do not make them bigger again: coplanar tyre/fender surfaces flicker.
- Car size: `ESCALA_VISUAL = 1.10` (carro.py / mundo.js, visual only; physics and collisions unchanged) and `CAR_ZOOM 282` in `cpt()` of `consoles/ps1/src/game.c` (256 = 1.0).
- Crashes: no spin and no heading change. PC/Android `_bater_obstaculo` / `baterObstaculo`: push the car out of the object, reflect the speed into it with 0.25 restitution, keep 80% of the sliding speed, add a sideways kick (max 3 m/s) to the open side, forward speed x0.7 (never below -1.5 m/s), `imune = 0.3`, "Batida!" text from `aviso_batida`. `giro/TEMPO_GIRO/_girar` are now dead code. `game.c`: speed x0.35, `slide` field moves the car sideways 22 units per frame (applied in `spin_tick`), `safe = FPS*2/3`, `spin` never set. The 2D consoles (MD, SNES, NG, GB, GG) still play the sprite spin: their cars are fixed sprites with no camera, and SNES bank 0 is full.
- Sky seam: the far ground is tinted with the track fog colour, so the sky must fade into that same colour at the horizon: `ceu_neblina` shader in `jogo/shader.py` (PC; `jogo.py` sets its `neblina_cor` input on every track change, and 0 alpha on menus) and `FS_SKY` in `android/web/motor.js` (`uF` = current fog). New tracks need nothing extra as long as `neblina` is set in `jogo/dados.py`.
- Camera: closer rear view (mode 1) height 2.0 -> 2.8 m (`_pose_camera`, `poseCamera`), `VIEWS[CAM_NEAR]` 105 -> 160 in game.c.
- Asphalt: `jogo/texturas/mata.png` repaired (pixels with luminance < 56, grown 2 px, refilled with random grey asphalt pixels and desaturated to 35%). `consoles/comum/texturas.py` ignores black, so console colours follow the new texture on rebuild.
- APK touch: `lerToques` in `android/web/jogo.js` must pulse a button only on `touchstart` (`changedTouches`); pulsing on `touchmove` re-fired the menu button and toggled the pause menu back.
- Speed sensation: FOV extra `min(22, |vf| * 0.48)` (PC `_posicionar_camera`, JS `posicionarCamera`); `focalNow = FOCAL - speed * 22 / top` in `game_render` (game.c). Keep it modest: more than ~11% widening distorts the cars.
- Running the PC smoke test needs `pip install -r requirements.txt` (ursina) first; with it `tools/testar_todos.sh pc` works under Xvfb.

## 1.5.0 changes: where they live (keep them in later versions)
- **Camera:** PC `_posicionar_camera` / JS `posicionarCamera`: view 1 is rigid (a 4/s exponential follow lagged v/4 metres at speed and the camera drifted back out to view 0's distance); only view 0 trails, with a velocity lead (`desejada + v/6`, rate 6). The console core derives the camera from the player with a monotonic `ease()`, so it never had the bug.
- **Mix:** `ferramentas/equalizar_musica.py PASTA` takes the ORIGINAL songs (`menu/dunas/mata/canion .ogg`, `cidade.mp3`, `apocalipse.mp3`) and writes `jogo/audio_arquivos/musica_<n>.ogg` (stereo q4) and `_mono.ogg`. NEVER run it on the files already in the repo (the EQ would be applied twice). The engine loop has its energy at 120 Hz-2 kHz and nothing below 100 Hz or above 4 kHz, so the music gets pocket cuts (-3.5 dB at 180 Hz, -3 dB at 800 Hz, -1.5 dB at 2.5 kHz), +2.5 dB at 70 Hz, +2 dB high shelf at 6.5 kHz, 35 Hz high-pass, loudnorm about -15 LUFS. Levels: `VOLUME_MUSICA` 0.62, `INTRO_MUSICA` 0.5 (decays with exp(-t/12 s), `Musica.passo`), player engine 0.62, AI 0.55, wind 0.28 (`jogo/audio.py`, `android/web/som.js`).
- **Persistence:** keys `estereo, milhas, nivel_efeitos, nivel_musica, mudo, sem_musica`, saved on every change. PC `jogo/audio.py` `carregar_config/salvar_config` (JSON in `%APPDATA%/BajaChallenge`, `~/Library/Application Support/BajaChallenge` or `$XDG_CONFIG_HOME|~/.config/BajaChallenge`, file `config.json`). Android: `MainActivity.Config` exposed as `BajaConfig` (SharedPreferences "baja"), localStorage fallback in `som.js`. The 3D-core consoles do not persist (no storage in the emulated builds).
- **Tracks:** `jogo/dados.py` `cidade` (brilho 0.52, 18 control points, 1205 m) and `apocalipse` (brilho 0.72, `relampagos=True`, 20 points, 1493 m); `ORDEM_PISTAS` has 5 entries. Textures and skies are procedural: `ferramentas/gerar_cenarios.py` writes `jogo/texturas/{cidade,apocalipse}.png` (512, tileable) and `ceu_*.jpg` (2048x1024). Scenery: `jogo/pista.py` `_cenario_cidade/_cenario_apocalipse`; glowing quads (windows, neon, fires, lamp heads) are collected and drawn as ONE unlit mesh (thousands of Entities were too slow). Shaders have `brilho` (per-track input) and `relampago` (set on `scene` AND `camera.ui`, via `_definir_relampago`, or Panda asserts "Shader input relampago is not present"). Lightning: `jogo.py` `_disparar_raio/_tick_raios`, thunder is `trovao` in `jogo/sons.py` (`VERSAO = 7`). Android: `mundo.js` `luz/fecharLuzes/predio`, `motor.js` `uBright/uFlash`, `jogo.js` `dispararRaio/tickRaios`.
- **Cars:** `falcao` (Gavião nose by Lobo, rear Gavião) and `onca` (Vespa nose, Touro rear) are made by `ferramentas/hibridos.py` into `jogo/modelos/*.npz` (cut at `corte_a/corte_b`, seam scaling, recentre, recolour); stats and `pais` in `jogo/dados.py`, cockpit styles in `jogo/painel.py` / `ESTILOS` in `jogo.js`. Console meshes: `consoles/modelos_limpos.py` builds them by mixing the parents' cross-sections (`_mix`).
- **Modes:** PC `jogo.py` (`modo`, `voltas`, `camp`; Tab = mode, Q/E = laps; `_registrar_etapa` on Enter, `abrir_resultado_campeonato`), Android `jogo.js` (same names in camelCase), console core `game.c` (`gameMode`, `numLaps`, `champ_*`, state `ST_CHAMP`; on the title screen BTN_CAM = mode and BTN_BRAKE = laps). The winner is the best average finishing place (ties: wins, then total time). The same three rivals run all five races.
- **Console limits:** `consoles/ps1/gen_dados.py` now writes 5 tracks and 6 cars (`TRACKS[NTRACKS]`, `CARS[NCARS]`, `MESHES[6]`, `TRACK_FRAMES[6]`). PS1 XA holds 6 songs in 8 slots (`gen_xa.py`; the CHD went from ~9.9 MB to ~15 MB). N64 music slots are 0x180000 apart from 0x200000, so the ROM is now 12 MB (`n64tool -l 12M`, 8.6 MB zipped); Dreamcast loads `/cd/musica_<n>.raw` (6 files). The Mega Drive, SNES, Neo Geo and Game Boy / Game Gear pipelines slice `PISTAS[:3]` and `CARROS[:4]` right after importing `dados_console` (their sprite sets, VRAM and, on SNES, bank 0 only fit the old content; the SNES linked without overflow and its 21-character title is unchanged). Making them 5/6 would need new sprite sheets and bank space: not done.
- **Night/ruins on the 3D core:** `TRACKS[3..4]` colours are already dark/red; `draw_backdrop` draws stars, a lit skyline (3) or ruined towers with fires (4), and for track 4 the bolt and sky flash (`flashT`, `boltT`, `lightning_tick`). `draw_prop` has the lamp/building/dead trunk/slab shapes. No thunder sound on these consoles.
- `consoles/ps1/simtest.c` now looks at every track and plays a whole championship; it writes PPMs (host test only).

## Previous test status (1.4.1) (kept here, not in the PR text)
Smoke test (`tools/testar_todos.sh`): PASS snes, megadrive, gameboy, gamegear, n64, dreamcast, core, android (the Android result was re-run after the reverse-bounce clamp), pc (13451 colours); SKIP ps1, neogeo (no BIOS).
Not verified:
- Android on a real phone (performance, touch feel); only headless Chrome with software GL. The APK touch fix is reasoned from the code, not reproduced on a device.
- The PC sky fade and the PC crash feel were not looked at on screen (only the smoke test ran); the same logic was checked visually/numerically in the Android port.
- Wheel flicker: the cause (coplanar tyre/fender surfaces) is inferred; the fix could not be seen on hardware, so confirm in the game.
- PS1 and Neo Geo in an emulator (no BIOS); the new PS1/N64/Dreamcast crash slide, zoom and focal change run in the host simulation and in the N64/Dreamcast emulators only.
- 2D consoles: only the asphalt colours changed there.
- Pre-existing: red band at the top of the Dreamcast countdown screenshot.

## Test status of 1.5.0 and what is NOT verified (kept here, not in the PR text)
Smoke test (`tools/testar_todos.sh`): PASS snes, megadrive, gameboy (flaky once, passed on rerun), gamegear, n64, dreamcast, core (simtest: 5 tracks and a full championship), pc, android; SKIP ps1, neogeo (no BIOS).
Also run by hand: PC under Xvfb (menu, both new tracks, view-1 camera distance converges to 5.73 m and stays, lightning code path, `abrir_menu` with the championship mode), Android in headless Chrome (menu, both new tracks, championship flow and result screen, no `J.erro`), host simulation of the 3D core (both new tracks, lightning flash and bolt, championship table), PS1 CHD built with 6 XA songs.
Not verified:
- Real phones, real hardware, PS1 and Neo Geo in an emulator (no BIOS); the new PS1 content (modes, tracks, 6 XA channels) only runs in the host simulation. N64 and Dreamcast boot and show the new menu in the emulators, but the new tracks and the championship were only played in the host simulation.
- Persistence was not exercised across a real restart on a Mac, Windows or Android device (the code path was read and run in the PC smoke test only). The Android `BajaConfig` bridge needs a real WebView.
- The mix was judged from spectra and loudness measurements (about -13.8 LUFS, peaks -0.3 to -0.8 dB), not by ear in a running game; confirm the balance, and the louder intro, by listening.
- Thunder and music playback on the new tracks were not heard (no audio device in the test machine).
- The PC cockpit dash can stay visible in the first frames after a scripted `iniciar_corrida` (the panel slides with `time.dt`, which is tiny when the test steps frames quickly); not seen in normal play, not investigated further.
- The hybrid cars' 3D models were judged from preview renders only.
- Software GL (Xvfb, SwiftShader) is slow, so frame rate of the new night/ruins scenery on real GPUs is unmeasured.

## Mega Drive: 5 tracks and 6 cars (update after 1.5.0, no version bump)
Only `consoles/megadrive/{gen_assets.py,main.c}` changed; the other systems were not rebuilt and the zip keeps the name `...-1.5.0-MegaDrive.zip`. No modes/championship (always 3 laps).
- **Do not confuse the "32 KB" windows:** the SNES "bank 0 is full" problem is the SNES code window. On the Mega Drive the 68000 sees the ROM linearly (max 4 MB without a mapper); the 32 KB bank is only the Z80 window the sound driver uses to read the songs.
- **VRAM tiles:** block 1 is tile 0..1535 (VRAM 0), block 2 starts at tile 1664 (VRAM 0xD000..0xDFFF, 128 tiles); tiles 1536..1663 would be plane A's map (0xC000) and are left empty. Road, fonts, old cars/props, spin slot and all five skies go in block 1 (`assert len(tiles) <= 1536`); the new cars (4, 5) and the new props (city lamp, dead tree) go in block 2 (`assert <= 1792`). `video_init` uploads the two chunks separately. Rocks of tracks 3 and 4 reuse the canyon rock tiles.
- **Car palettes:** 6 cars do not fit 2 fixed palette lines. Even cars use colours 1..7, odd cars 8..15 of a line (`CAR_COL[6][8]`). Player + 3 rivals are 4 consecutive cars mod 6, so there are always 2 even + 2 odd: `set_car_pals(car)` (main.c) puts player and car+1 in line 2, car+2 and car+3 in line 3 and fills `cpal[]`, which the sprite attributes use. It runs at the title, on car change, on the splash cycle and at race start.
- **Skies** (`gen_assets.py`, tile-economical: Bayer dither + decor on an 8/16/24 px grid): city = moon + lit-window buildings, ruins = jagged towers + ember tiles. Lightning (track 4) = `lightning()` in main.c flashes sky CRAM 24..28 with a xorshift timer; no thunder on the MD.
- **Music:** the six songs (menu + 5 tracks) are cut to `MAX_SEG` = 90 s with a 3 s fade-out; `musica.bin` 3.74 MB + 256 KB code < 4 MB (ROM 4,063,232 bytes of 4,194,304). Longer songs or a seventh would need a mapper (SSF2) or lower sample rate.
- **Hand-checked** in mednafen: title and race on both new tracks, the Falcao/Onca cars, rivals' colours. Not checked: sound of the new songs and the lightning timing by ear, the other 3 tracks after the change (only the smoke test and the first track), real hardware.
- **Next time (cheaper):** edit only these two files, `bash consoles/megadrive/build.sh`, then `bash tools/testar_todos.sh megadrive`; screenshots with mednafen use keys Return, a/d (left/right), w/s (up/down).

## Full songs (ADPCM), car vanishing, DC flicker, N64 startup
- PS2/DC/N64 songs were cut at 60/34/34 s; now whole, ADPCM (SNR about 21 dB on one song measured). N64 ROM stays 12 MB.
- A car vanished when any vertex was behind the near plane; now only those faces are skipped.
- Dreamcast: PVR tile lists enlarged (bins 32, overflow 6). Likely cause of the flicker, not reproduced.
- N64 crash reported by the owner (emulator unknown), not reproduced. Fixed likely causes: D-cache not flushed after bss clear, FPU flush-to-zero off.
- Test status: PS1, N64 (test ROM), Dreamcast, PS2, core PASS; PS2 29-30 fps. NOT verified: the shipped N64 ROM boot, the second external camera and flicker on screen, songs by ear or to their end, loop point, N64/DC fps, real hardware.

## 1.5.2: Game Gear with all PC content
- 5 tracks, 6 cars, 1-10 laps (button B on the title) and championship (after 10 laps). Winner = lowest sum of places (ties favour the player with 2+ wins).
- ROM banking: `gen_assets.py` writes `carros0.c`/`carros1.c` (banks 2 and 3, git-ignored); `load_big` maps them in slot 2 (0x8000) so code in slot 1 stays mapped. Sprite slots 0..3 hold the four cars of a race (`set_cars`).
- The engine (pseudo-3D road) was reworked from the previous one, not rewritten. Unused Game Boy branches were removed from `main.c`.
- On Ubuntu, if `instalar_build.sh` fails on `--no-download`, install the same packages with online apt and `apt-get --fix-broken install`.

## Test status of 1.5.2
`testar_todos.sh` PASS (picture and sound): snes, megadrive, gamegear, dreamcast, pc; PASS core, motor, android; SKIP n64 (no plugin). PS1 and PS2 built, not run. Not verified: real hardware, installers, a full Game Gear championship, the ruins lightning on screen, 30 fps on Game Gear (not measured).

## SNES HiROM port (the shipped SNES build since 1.6.0)
- Code in `consoles/snes_hirom/`; `consoles/snes/build.sh` builds it and writes the zip to `dist/`. `consoles/snes` keeps only that script and `gen_assets.py` (the SPC700 driver is read from it). Older notes about SNES bank 0 and `consoles/snes/main.s` are history.
- `gen.py`: Mode 7 maps (road 1.45x the PC width), car sheets, scenery sprites, HUD font and strings, perspective HDMA tables, road grids, waypoints, jumps, SPC700 driver and the 5 songs in BRR (from $D00000).
- 30 pictures a second with two logic steps each (`sub2`). Title menu, laps 1-10, championship, pause (km/h or mph, music and effects volume 0-4; voice 1 is the music, voice 0 the engine, 3 the beep, 4 the crash).
- Lap progress looks at the next six waypoints. `wrapd` must return flags for its result (wrong flags froze the progress on the city track).
- Traps: branches out of range become branch-over-jmp; keep phx/plx balanced; `champ_place` uses `t0` (the text X).
- Missing from the old SNES build: 4 cameras, relief, handbrake, stereo option.

## Test status of 1.6.0 (kept here, not in the PR text)
- SNES pause volumes (update after 1.6.0, no bump): rows and values checked by screenshot in mednafen and `testar_todos.sh snes`; the loudness change was not checked by ear or measured.
- SNES in mednafen: menu, pause and km/h/mph by screenshot; a one-lap championship through the 5 tracks up to the final screen with a temporary autopilot; earlier stages: 30-31 fps, scenery, driving, sound not silent. Not verified: races driven by hand, jumps on screen, scenery crashes, sound by ear, hardware.
- `testar_todos.sh snes megadrive gamegear dreamcast core pc android`: all PASS. All binaries rebuilt. Not tested in this version: PS1, PS2 and N64 in an emulator; installers and DMGs not run.

## 1.7.0: Onca SUV and steady wheels
- PC/Android model: `python3 ferramentas/suv_onca.py` writes `jogo/modelos/onca.npz` (about 82k triangles; wheels from `touro.npz`, centred). `ferramentas/hibridos.py` now builds only the Falcao.
- Consoles: the `onca` entry of `consoles/modelos_limpos.py` (also the source of the 16-bit sprites).
- Wheels (`jogo/carro.py`, `android/web/mundo.js`): steering 18 degrees with slower smoothing; spin capped at 17 degrees a frame. Console wheels are static meshes or sprites, so this does not apply there.
- Intro (PC, Mac, Android): `ferramentas/gravar_intro.py` records `jogo/intro/` (200 JPEG frames at 20 a second + `intro.ogg`, fades baked in); state "intro" in `jogo/jogo.py` and `android/web/jogo.js`; Enter/tap skips. Re-run it after changing cars or the dunes track. Android calls `iniciarAudio()` at start, so the menu song no longer waits for a touch.
- Intro on Dreamcast and PS2: `consoles/comum/gen_intro.py` writes `INTRO.BIN` (100 frames, 256x144, 36 sectors each, read from disc as shown); sound is ADPCM track 6; state `ST_INTRO` in `game.c` under `INTRO_VIDEO`; Start/accelerate skips.
- Intro on PS1 and N64: `consoles/comum/gen_intro_vq.py` (160x90, 10 fps, 2x2 vector quantisation, 5648 bytes a frame). PS1 embeds it in the EXE (about 180 KB of RAM left), expands to VRAM (512,256); sound is XA channel 6. N64 streams it from ROM and the CPU writes it into the frame buffer; sound is ADPCM track 6.
- Songs on SNES, Mega Drive and Game Gear: `consoles/comum/transcrever.py` writes `notas.py` (software transcription of the MP3-based songs: bass, lead, chord, drums per sixteenth; an approximation). SNES: sequencer in `main.s` with instrument samples in audio RAM. Mega Drive: 68000 sequencer on YM2612 channels 2-4 + PSG noise; the Z80 raises BUSY (0x0E09) around its YM writes. Game Gear: PSG, notes in banks 4-5.
- Intros: SNES 60 Mode 7 frames (96x56, banks CB..CF) and recorded sound; Mega Drive 50 frames 256x144 and recorded sound; Game Gear 40 frames 112x64 in banks 6-15 (ROM now 256 KB), sound = start of the dunes transcription. On GG the intro keeps tiles clear of 0x1800-0x1FFF (name table); banked intro/song pointers are read through slot 2 with +0x4000.
- Visual pass: `sprites_carros.renderizar_nitido` (SNES, MD, GG cars), ground grain (SNES, MD). Game Gear speed: cached road tables, road palette written only when it changes, fewer line interrupts (long counts over the sky). The FPS overlay (`GGFLAGS=-DFPS`) must not rewrite the text every picture. Always check that the build exit code is 0 before measuring (a failed build leaves the old zip in dist).

## Test status of 1.7.0 (kept here, not in the PR text)
- SNES/MD/GG intro + sequenced songs: emulator screenshots (mednafen); SNES and MD intro sound match `intro.ogg` by envelope correlation (0.96+). Frame rate in a race (temporary on-screen counter): SNES 30, Mega Drive 30, Game Gear 15. PS2 30 (test log). PS1, N64, Dreamcast, PC and Android fps not re-measured. Music not judged by ear; no real hardware.
- PS1/N64 intro: both run in an emulator (PS1 mednafen + SCPH1001, N64 mupen64plus + angrylion); captured sound matches `intro.ogg` (envelope/waveform correlation 0.9 or better). Dreamcast (flycast) and PS2 (PCSX2) sound captures also match, with menu music after. Not checked by ear or on real hardware.
- Intro update: Dreamcast checked by screenshots in flycast; `testar_todos.sh dreamcast core` PASS. PS2 later booted (see above).
- `testar_todos.sh snes megadrive gamegear dreamcast core pc android`: all PASS; all binaries rebuilt. Intro and the song after it checked by screenshot (PC, Android in Chrome; Android reports the menu song playing). Not verified: sound by ear, the APK on a phone, wheels in curves by eye, installers and DMGs, real devices.
- After the visual pass: snes, megadrive, gamegear PASS (picture, sound). Game Gear 20 fps in one race sample (first track, mednafen), target 30 not reached. SNES/MD fps not re-measured; no GG ground grain; other tracks and hardware not checked.
- SNES and Mega Drive after the visual pass: 30 fps in a race (mednafen, first track; SNES built-in counter with button A, Mega Drive temporary counter, not committed). Not measured: other tracks, several large rivals close to the camera, real hardware. This replaces the "not re-measured" note above.

## 1.7.1

- Wheels: `ferramentas/limpar_rodas.py` rewrites the wheel meshes in `jogo/modelos/*.npz`. Run it again after `hibridos.py` or `suv_onca.py`.
- Engine: `ferramentas/estabilizar_motor.py` flattened the pitch ramp of `motor.wav` (run once only). SNES/MD (`comum/audio16.tabela_motor`) and GG hold one pitch in top gear.
- SNES: songs streamed as BRR at 14000 Hz (voice 1 plus voice 2 delayed about 15 ms and panned). The SPC driver ticks at 62.5 Hz, so the CPU sends 42 x 3 bytes a tick: change both together. 6 MB ExHiROM: `build.sh` copies bank 0 to file 0x408000 and fixes the header; music in D0-FF and 40-5F. The note sequencer was removed. This replaces the 1.7.0 rule about SNES songs.
- Game Gear `build.sh` failed without `GGFLAGS` set (fixed).
- Test status: `testar_todos.sh` PASS on snes, megadrive, gamegear, n64, dreamcast, ps1, pc, core, motor, android. SNES: 30-31 fps, intro and first track song keep correct speed (waveform match), last track plays from the upper 2 MB (mednafen). Not verified: PS2 in an emulator, Snes9x/bsnes/Mesen, flash carts, real hardware, APK on a phone, wheels in motion in curves, engine and music by ear, Game Gear fps again.

## 1.7.3: N64 cars in GLideN64, wheels
- GLideN64 ignores CPU framebuffer writes and makes spikes from flat (0x08) and shaded (0x0C) triangles; the textured 0x0A path is clean. `gfx_rdp.c` draws every polygon as textured triangles. Gouraud: `gfx_poly_g` with a 64-texel RGBA5551 light ramp, combiner TEXEL0 x PRIMITIVE; per-corner light (`Face.s[4]`, only in `malhas_n64.h`) computed by `gen_dados.py` (`gouraud=True`, `-DGOURAUD`). 0x0E with zero texture made wheels vanish.
- Intro on N64 goes through `rdp_image` (texrect strips). Audio buffers 2048.
- `modelos_limpos.py`: `BAJA_SIMPLE=1` (no door seams, handles, strips, lamp surrounds; N64 only), `BAJA_RODA="escala,fora"` (default 0.8,.04), rims recessed. PS1 build runs `gen_dados.py`, which rewrites `malhas_n64.h`: N64 must be built last (`n64/build.sh` sets BAJA_SIMPLE itself).
- Wheel rule (`draw_mesh`, game.c): wheels 0,2 are front; `near = (i&1) ? fwd<=0 : fwd>0`; far-end wheels are hidden from behind.
- Traps: `set -u` in build.sh (use `${N64_IPL3:-}`); a failed N64 build leaves the old zip (check the timestamp); Dreamcast needs `KOS=$HOME/kallistios/kallistios`.
- GLideN64 repro: RMG with the plugin built at `projects/cmake/b/plugin/Release`, Xvfb :99 1280x960x24 (restart if gone). Toolchains stay downloaded/compiled/saved in the repo or Release (standing order, never ask).
- Test status of 1.7.3: `testar_todos.sh` PASS on snes, megadrive, gamegear, n64, dreamcast, pc, core, motor, android (+ sound checks); ps1 SKIPPED (no BIOS). Not verified: N64 audio by ear in RMG, a full race view in GLideN64, PS2 CHD booting in PCSX2, real hardware.

## Cache check 2026-12-15
- Updated in `tools/cache`: `libmysqlclient21` 8.0.46-...04.5 -> .6 (`apt-noble/`; checksum from archive.ubuntu.com). Playwright 1.66.1 came in from main (#61), superseding the 1.66.0 tried here (1.66.0 passed the android test).
- Not checkable from the scheduled session (GitHub upstream repos out of scope, github.com blocked): PSn00bSDK, GBDK-2020, psxavenc, libdragon, KallistiOS, flycast, angrylion, xdotool, GCC mipsel, sh-elf. Unchanged.
- `instalar_testes.sh` fails here with `apt-get install ./apt-noble/*.deb` ("Pathname to install is not absolute"); `dpkg -i apt-noble/*.deb` followed by `apt-get -f install --no-download` works.
- `testar_todos.sh`: PASS snes, megadrive, gamegear, n64, dreamcast, core, motor, pc, android; ps1 SKIPPED (no BIOS). Games not rebuilt (no toolchain changed); dist/ untouched.
