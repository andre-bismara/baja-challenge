# Baja Challenge: developer map (read this first)

Compact map for humans and for the AI skill. Read this instead of exploring the repo.
Repo: `andre-bismara/baja-challenge` (formerly `jogo-baja-hd-demo`, game formerly "Baja HD").

## Versions and bump rule
| Group | Systems | Current |
|---|---|---|
| A | PC (Win/Mac), Android, PS1 | 1.1.7 |
| B | Mega Drive, SNES, Neo Geo, Game Boy, Game Gear | 1.1.5 |

A bump means changing the version in every place below, then renaming `dist/` files and
regenerating `dist/SHA256SUMS.txt` (`cd dist && sha256sum <files> > SHA256SUMS.txt`).

| Group | Where the version lives |
|---|---|
| PC | `jogo/__init__.py` (`VERSAO`), `packaging/build_desktop.py` (`VER`), `packaging/Info.plist`, `packaging/instalador.nsi` |
| Android | `android/AndroidManifest.xml` (versionName, raise versionCode), `android/build.sh` |
| PS1 | `consoles/ps1/CMakeLists.txt`, `consoles/ps1/build.sh` |
| Consoles | output names in each `consoles/<sys>/build.sh` (`BajaChallenge-<ver>-<Sys>.<ext>`); Neo Geo also `empacotar.py`, `copiar_verificacao.py` |
| Docs | `README.md` (EN and PT sections), `dist/LEIAME-*.txt` |

## Repo map
- `jogo/`, `main.py`: PC game, Python + Ursina (Panda3D). `jogo.py` = game, cameras, HUD; `sons.py`, `partitura.py` = audio.
- `consoles/ps1/src/game.c`: integer-only C core shared by PS1 and Android. `platform.h` = button bits (BTN_CAM = 512), `main_psx.c` = PS1 front end, `simtest.c` = host test.
- `android/`: `src/gfx_wasm.c` + `web/template.html` (WebAssembly front end), `build.sh` (no Gradle).
- `consoles/megadrive`, `neogeo`, `portatil` (Game Boy and Game Gear): C. `consoles/snes/main.s`: 65816 assembly.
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
