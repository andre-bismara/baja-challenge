#!/usr/bin/env python3
"""Builds consoles/ps1/audio/musica.xa: the 6 songs as CD-XA ADPCM streams (file 1, channels 0..5) interleaved
in 8 slots (level B stereo, 18.9 kHz, single speed). Unused slots hold silence (compresses to nothing in the CHD).
Usage: python3 gen_xa.py [psxavenc]   (default tools/cache/psxavenc/bin/psxavenc, else PSXAVENC env or PATH)"""
import os, subprocess, sys, tempfile, wave
AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(os.path.dirname(AQUI))
ENC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("PSXAVENC") or os.path.join(RAIZ, "tools/cache/psxavenc/bin/psxavenc")
NOMES = ["menu", "dunas", "mata", "canion", "cidade", "apocalipse"]
T = []
for i in range(256):
    e = i
    for _ in range(8): e = (e >> 1) ^ (0xD8018001 if e & 1 else 0)
    T.append(e)
def edc(b):
    e = 0
    for x in b: e = (e >> 8) ^ T[(e ^ x) & 255]
    return e
def codificar(wav, canal):
    out = tempfile.mktemp(suffix=".xa")
    subprocess.run([ENC, "-t", "xacd", "-f", "18900", "-c", "2", "-F", "1", "-C", str(canal), "-q", wav, out], check=True)
    d = open(out, "rb").read(); os.remove(out)
    return [bytearray(d[i:i + 2352]) for i in range(0, len(d) - 2351, 2352)]
def limpar(s):                                     # no end-of-file flag inside the interleaved file; fix the EDC
    s[18] &= 0x7F; s[22] &= 0x7F
    s[2348:2352] = edc(bytes(s[16:2348])).to_bytes(4, "little")
    return s
def main():
    musicas = [codificar(os.path.join(AQUI, "audio", f"musica_{n}.wav"), k) for k, n in enumerate(NOMES)]
    musicas.append(codificar(os.path.join(AQUI, "audio", "intro.wav"), len(NOMES)))   # channel 6: intro sound
    sil = tempfile.mktemp(suffix=".wav")
    with wave.open(sil, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(44100); w.writeframes(bytes(44100 * 4))
    vazios = [limpar(codificar(sil, k)[0]) for k in range(len(musicas), 8)]
    os.remove(sil)
    voltas = max(len(m) for m in musicas)
    saida = bytearray()
    for i in range(voltas):
        for k in range(8):
            s = limpar(musicas[k][i]) if k < len(musicas) and i < len(musicas[k]) else vazios[k - len(musicas)] if k >= len(musicas) else vazios[0]
            saida += s[16:]                         # 2336-byte sectors (subheader + data + EDC) for mkpsxiso
    open(os.path.join(AQUI, "audio", "musica.xa"), "wb").write(saida)
    print(f"musica.xa: {len(saida)} bytes, {voltas * 8} sectors")
main()
