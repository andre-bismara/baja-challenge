#!/usr/bin/env bash
# PS2 smoke test in PCSX2 (extracted AppImage). Usage: PCSX2=/dir/squashfs-root BIOS=/path/ps2bios.bin bash tools/testar_ps2.sh
# Needs xvfb, pulseaudio, xdotool, imagemagick. The BIOS never goes into the repository.
R=$(cd "$(dirname "$0")/.." && pwd); : "${PCSX2:?}" "${BIOS:?}"; O=$(mktemp -d)
C=${XDG_CONFIG_HOME:-$HOME/.config}/PCSX2; mkdir -p $C/inis $C/bios; cp "$BIOS" $C/bios/ps2.bin
cat > $C/inis/PCSX2.ini <<'INI'
[UI]
SettingsVersion = 1
SetupWizardIncomplete = false
StartFullscreen = false
ConfirmShutdown = false


[AutoUpdater]
CheckAtStartup = false


[Folders]
Bios = bios


[Filenames]
BIOS = ps2.bin


[EmuCore]
EnableFastBoot = true


[EmuCore/GS]
Renderer = 13
OsdShowFPS = true
OsdShowSpeed = true


[SPU2/Output]
Backend = Cubeb


[Logging]
EnableSystemConsole = true
EnableEEConsole = true
EnableIOPConsole = true
EnableFileLogging = true


[InputSources]
Keyboard = true
SDL = false


[Pad1]
Type = DualShock2
Up = Keyboard/Up
Down = Keyboard/Down
Left = Keyboard/Left
Right = Keyboard/Right
Cross = Keyboard/X
Start = Keyboard/Return
Triangle = Keyboard/T
INI
export DISPLAY=:98 LIBGL_ALWAYS_SOFTWARE=1 QT_QPA_PLATFORM=xcb PATH=$R/tools/cache/xdotool/bin:$PATH
Xvfb :98 -screen 0 1024x768x24 >/dev/null 2>&1 & X=$!; sleep 2
pulseaudio --check 2>/dev/null || pulseaudio -D --exit-idle-time=-1 >/dev/null 2>&1; sleep 1
pactl load-module module-null-sink sink_name=cap >/dev/null; pactl set-default-sink cap
"$PCSX2/AppRun" -batch -fastboot -- "$R/dist/BajaChallenge-1.5.2-PS2.chd" >$O/emu.log 2>&1 & P=$!
sleep 25
W=$(xdotool search --onlyvisible --name . | tail -1); xdotool windowfocus $W; sleep 1
xdotool keydown Return; sleep .4; xdotool keyup Return; sleep 1; xdotool keydown x; sleep 15
import -window root $O/race.png
timeout 8 parec -d cap.monitor --raw --rate=48000 --channels=2 --format=s16le > $O/race.raw
xdotool keyup x; kill $P; sleep 1; kill -9 $P 2>/dev/null; kill $X
grep -o "stat fps.*" $O/emu.log | tail -3
python3 -I "$R/tools/medir_som.py" $O/race.raw 5 >/dev/null && echo "PASS  som ps2" || echo "FAIL  som ps2"
grep -q "track=1" $O/emu.log && echo "PASS  ps2 race ($O/race.png)" || echo "FAIL  ps2 race"
