#!/usr/bin/env bash
# Quick smoke test of every game in dist/: opens each build in its emulator under Xvfb, presses Start,
# takes a screenshot (docs/screenshots/teste/<sistema>.png) and checks that it is not blank.
# Prints ONE line per system: PASS / FAIL / SKIP (reason). Nothing else, to save tokens.
# Usage: bash tools/testar_todos.sh [sistema ...]   (default: all)  e.g. bash tools/testar_todos.sh snes n64
# Needs apt: xvfb xdotool imagemagick mednafen mupen64plus-ui-console mupen64plus-input-sdl mupen64plus-audio-sdl
#            mupen64plus-rsp-hle (+ angrylion plugin from the Release, see README-DEV), libgl1-mesa-dri
set -u
cd "$(dirname "$0")/.."
R=$PWD; D=$R/dist; OUT=$R/docs/screenshots/teste; mkdir -p "$OUT"
PATH="$PATH:$R/tools/cache/xdotool/bin"
V=$(grep -oP 'VERSAO = "\K[^"]+' jogo/__init__.py)
SOM=$(mktemp -u).raw      # audio of each run, captured by SDL's disk driver
export LIBGL_ALWAYS_SOFTWARE=1 SDL_AUDIODRIVER=disk SDL_DISKAUDIOFILE=$SOM ALSOFT_DRIVERS=wave ALSOFT_CONF=$SOM.conf DISPLAY=:99
printf '[wave]\nfile=%s\n' "$SOM" > "$ALSOFT_CONF"   # PC: OpenAL writes the mix to the same file
pgrep Xvfb >/dev/null || { Xvfb :99 -screen 0 800x600x24 >/dev/null 2>&1 & sleep 2; }

# shot NAME WAIT_BEFORE_KEYS "KEYS" WAIT_AFTER -- command...   (keys held 0.3 s each, space separated)
shot() {
  local n=$1 w1=$2 keys=$3 w2=$4; shift 5
  rm -f "$SOM"
  "$@" >/dev/null 2>&1 & local p=$!
  sleep "$w1"
  for k in $keys; do xdotool keydown "$k"; sleep 0.3; xdotool keyup "$k"; sleep 0.5; done
  sleep "$w2"
  import -window root "$OUT/$n.png" 2>/dev/null
  kill $p 2>/dev/null; sleep 0.5; kill -9 $p 2>/dev/null; pkill -f "mednafen|mupen64plus|flycast" 2>/dev/null
  # PASS when the picture has many distinct colours (a black/blank window has very few)
  local c; c=$(convert "$OUT/$n.png" -format %k info: 2>/dev/null || echo 0)
  if [ "${c:-0}" -gt 3 ]; then echo "PASS  $n ($c colours)"; else echo "FAIL  $n (only ${c:-0} colours: blank screen)"; fi
  local r; if r=$(python3 -I "$R/tools/medir_som.py" "$SOM"); then echo "PASS  som $n (rms $r)"; else echo "FAIL  som $n (rms $r: silence or no capture)"; fi
}
sel() { [ -z "${ONLY:-}" ] || [[ " $ONLY " == *" $1 "* ]]; }
ONLY="$*"
MED="/usr/games/mednafen -video.driver softfb -sound 1 -sound.driver sdl"

sel snes     && shot snes 8 "Return" 6 -- $MED "$D/BajaChallenge-$V-SNES.zip"
sel megadrive && shot megadrive 8 "Return" 6 -- $MED "$D/BajaChallenge-$V-MegaDrive.zip"
sel gamegear && shot gamegear 6 "Return" 5 -- $MED "$D/BajaChallenge-$V-GameGear.zip"

if sel n64; then
  if [ -f /usr/lib/x86_64-linux-gnu/mupen64plus/mupen64plus-video-angrylion-plus.so ] && [ -f consoles/n64/build/baja.elf ]; then
    # the shipped ROM uses the libdragon IPL3, which mupen64plus cannot boot: use the emulator-only ROM (see README-DEV)
    (cd consoles/n64 && python3 mktest.py build/baja.elf build/emu-test.z64 >/dev/null 2>&1)
    shot n64 20 "Return x" 20 -- /usr/games/mupen64plus --gfx mupen64plus-video-angrylion-plus --audio mupen64plus-audio-sdl --rsp mupen64plus-rsp-hle consoles/n64/build/emu-test.z64
  else echo "SKIP  n64 (needs the angrylion plugin and a fresh 'bash consoles/n64/build.sh' that leaves consoles/n64/build/baja.elf)"; fi
fi

if sel dreamcast; then
  F=$R/tools/dreamcast/flycast-x86_64-2.7.AppImage
  if [ -x "$F" ] || chmod +x "$F" 2>/dev/null; then
    shot dreamcast 25 "Return x" 20 -- "$F" --appimage-extract-and-run "$D/BajaChallenge-$V-Dreamcast.chd"
  else echo "SKIP  dreamcast (flycast AppImage missing: tools/dreamcast/fetch_flycast.sh)"; fi
fi

# PS1: needs the owner's PSX.zip (all PS1 BIOS), kept OUTSIDE the repo (PS1_BIOS_ZIP, default ~/.baja/PSX.zip); never commit it
if sel ps1; then
  Z=${PS1_BIOS_ZIP:-$HOME/.baja/PSX.zip}
  if [ -f "$Z" ]; then
    T=$(mktemp -d); unzip -p "$Z" '*SCPH1001.BIN' > "$T/bios.bin" 2>/dev/null   # NA BIOS: the disc is SCEA
    if [ "$(md5sum < "$T/bios.bin" | cut -c1-32)" = 924e392ed05558ffdb115408c263dccf ]; then
      chdman extractcd -i "$D/BajaChallenge-$V-PS1.chd" -o "$T/disc.cue" >/dev/null 2>&1   # mednafen 1.29 cannot open .chd (apt mame-tools)
      shot ps1 60 "Return" 15 -- env MEDNAFEN_HOME="$T/home" $MED -psx.bios_na "$T/bios.bin" "$T/disc.cue"
    else echo "FAIL  ps1 (SCPH1001.BIN missing or wrong in PSX.zip)"; fi
    rm -rf "$T"
  else echo "SKIP  ps1 (put PSX.zip in ~/.baja/ or set PS1_BIOS_ZIP)"; fi
fi

# PS1 / Android / N64 / Dreamcast share consoles/ps1/src/game.c: run its host simulation (3 races, no window)
if sel core; then
  T=$(mktemp -d); python3 consoles/ps1/gen_dados.py >/dev/null 2>&1
  if gcc -O1 -w -Iconsoles/ps1/src -Iconsoles/ps1 consoles/ps1/simtest.c consoles/ps1/src/game.c consoles/ps1/src/soft.c -o $T/sim 2>/dev/null \
     && (cd $T && timeout 300 ./sim "$T/" >/dev/null 2>&1); then echo "PASS  core (simtest: 3 races finished)"; else echo "FAIL  core (simtest)"; fi
  F="-O1 -w -Iconsoles/ps1/src -Iconsoles/ps1"
  if gcc $F -Dsnd_engine=soft_snd_engine -c consoles/ps1/src/soft.c -o $T/soft.o && gcc $F consoles/ps1/simtest.c tools/teste_motor.c $T/soft.o -o $T/motor && (cd $T && timeout 300 ./motor "$T/" >/dev/null 2>motor.log); then echo "PASS  motor (fixed revs in top gear)"; else echo "FAIL  motor ($(grep ^motor $T/motor.log 2>/dev/null))"; fi
  rm -rf "$T"
fi

# PC: Ursina under Xvfb (software GL); Android: the APK's index.html in Chromium (Playwright)
if sel pc; then
  python3 -c "import ursina" 2>/dev/null && shot pc 25 "Return" 8 -- python3 main.py || echo "SKIP  pc (pip install -r requirements.txt)"
fi
if sel android; then   # since 1.4.0 the APK is a WebGL2 page + assets: serve them over http and play a few seconds in Chrome
  T=$(mktemp -d); unzip -q -o "$D/BajaChallenge-$V-Android.apk" 'assets/*' -d "$T" 2>/dev/null
  CH=$(command -v google-chrome || command -v chromium || true)
  if [ -f "$T/assets/index.html" ] && [ -n "$CH" ]; then
    (cd "$T/assets" && python3 -m http.server 8799 >/dev/null 2>&1 & echo $! > "$T/pid"); sleep 1
    if python3 - "$CH" "$OUT/android.png" <<'PY' 2>/dev/null
import sys
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=sys.argv[1], headless=True, args=["--no-sandbox", "--use-gl=angle",
        "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
    pg = b.new_page(viewport={"width": 1280, "height": 720}); pg.goto("http://localhost:8799/index.html")
    pg.wait_for_function("window.__pronto===true || J.erro", timeout=120000)
    assert not pg.evaluate("J.erro")
    pg.keyboard.press("Enter"); pg.wait_for_timeout(800)      # skips the intro
    pg.keyboard.press("Enter"); pg.wait_for_timeout(1500); pg.keyboard.press("Enter"); pg.wait_for_timeout(6000)
    assert not pg.evaluate("J.erro") and pg.evaluate("J.estado") in ("contagem", "corrida")
    pg.screenshot(path=sys.argv[2]); b.close()
PY
    then c=$(convert "$OUT/android.png" -format %k info:); [ "$c" -gt 3 ] && echo "PASS  android ($c colours, race started)" || echo "FAIL  android (blank)"
    else echo "FAIL  android (page error or no WebGL2)"; fi
    kill "$(cat "$T/pid")" 2>/dev/null
  else echo "SKIP  android (google-chrome/chromium or Playwright missing)"; fi
  rm -rf "$T"
fi
