#!/usr/bin/env bash
# Builds dist/BajaChallenge-1.3.0-Android.apk without Gradle or the NDK.
# Ubuntu packages: clang lld aapt apksigner zipalign dalvik-exchange
#                  android-sdk-platform-23 and a JDK.
# Signing: set KEYSTORE and KS_PASS to keep the same key between releases
# (key alias "bajachallenge"); otherwise a throwaway key is created.
set -euo pipefail
cd "$(dirname "$0")"
ANDROID_JAR=${ANDROID_JAR:-/usr/lib/android-sdk/platforms/android-23/android.jar}
OUT=$PWD/../dist/BajaChallenge-1.3.0-Android.apk
B=$(mktemp -d)
mkdir -p "$B/assets" "$B/classes" "$B/res/drawable" ../dist

# 1. Track/car data and the C game compiled to WebAssembly
python3 ../consoles/ps1/gen_dados.py
clang --target=wasm32 -O3 -ffreestanding -fno-builtin -nostdlib -DTOUCH_UI -DHD \
  -I../consoles/ps1/src -Wl,--no-entry -o "$B/game.wasm" \
  src/gfx_wasm.c ../consoles/ps1/src/game.c

# 2. The page (game module and engine sound embedded as base64) plus the music files
python3 - "$B" <<'PY'
import base64, pathlib, sys
b = pathlib.Path(sys.argv[1])
page = pathlib.Path("web/template.html").read_text()
b64 = lambda p: base64.b64encode(p.read_bytes()).decode()
page = page.replace("@WASM@", b64(b / "game.wasm"))
page = page.replace("@ENGINE@", b64(pathlib.Path("../jogo/audio_arquivos/motor.wav")))
(b / "assets/index.html").write_text(page)
PY
cp ../jogo/audio_arquivos/musica_*.ogg "$B/assets/"
for n in menu dunas mata canion; do
  ffmpeg -v error -y -i ../jogo/audio_arquivos/musica_$n.ogg -ac 1 -c:a libvorbis -q:a 3 "$B/assets/musica_${n}_mono.ogg"
done

# 3. Icon, Java -> DEX, package, align and sign
cp icone.png "$B/res/drawable/icon.png"   # app icon (supplied by the owner, 512x512)
javac -nowarn --release 8 -cp "$ANDROID_JAR" -d "$B/classes" java/io/github/andrebismara/bajachallenge/MainActivity.java
dalvik-exchange --dex --min-sdk-version=24 --output="$B/classes.dex" "$B/classes"
aapt package -f -M AndroidManifest.xml -S "$B/res" -A "$B/assets" -I "$ANDROID_JAR" -0 arsc -0 ogg -F "$B/unsigned.apk"
(cd "$B" && aapt add unsigned.apk classes.dex >/dev/null)
zipalign -f -p 4 "$B/unsigned.apk" "$B/aligned.apk"
if [ -z "${KEYSTORE:-}" ]; then
  KEYSTORE=$B/key.jks KS_PASS=bajachallenge-local
  keytool -genkeypair -keystore "$KEYSTORE" -storepass "$KS_PASS" -keypass "$KS_PASS" -alias bajachallenge \
    -keyalg RSA -keysize 2048 -validity 10000 -dname "CN=BAJA CHALLENGE" 2>/dev/null
fi
apksigner sign --ks "$KEYSTORE" --ks-pass "pass:$KS_PASS" --ks-key-alias bajachallenge --out "$OUT" "$B/aligned.apk"
rm -f "$OUT.idsig"
apksigner verify --verbose "$OUT"
echo "OK: $OUT"
