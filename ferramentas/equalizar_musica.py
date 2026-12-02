#!/usr/bin/env python3
"""Mixes the music so it does not fight the engine and the effects (1.5.0).

Usage: equalizar_musica.py PASTA_ORIGINAIS
  PASTA_ORIGINAIS holds the UNPROCESSED songs: musica_menu/dunas/mata/canion.ogg (take them from
  the 1.4.1 tag with `git show v1.4.1:jogo/audio_arquivos/...` or the first commit of 1.5.0) and the two
  new files cidade.mp3, apocalipse.mp3. Never run it on files it already wrote (the EQ would stack).
Writes jogo/audio_arquivos/musica_<nome>.ogg (stereo, q4) and musica_<nome>_mono.ogg (PC mono output option). Needs ffmpeg.

Why these filters (measured with a 4096-point FFT, see README-DEV "Mix"):
 * The engine loop holds its energy at 120 Hz-2 kHz (-5..-9 dB per band) and is empty below
   100 Hz (-24 dB) and above 4 kHz (-25 dB). Dirt/wind noise sits at 1-6 kHz. The songs had the same
   120 Hz-2 kHz weight, so engine and music masked each other.
 * Music gets a "pocket" cut where the engine lives (-3.5 dB at 180 Hz, -3 dB at 800 Hz, -1.5 dB at
   2.5 kHz) and a lift where the engine is empty (+2.5 dB at 70 Hz for the kick, +2 dB shelf above
   6.5 kHz for air), a 35 Hz high-pass (inaudible rumble that only eats headroom) and one common
   loudness (-15 LUFS) so every track plays at the same level.
"""
import pathlib, subprocess, sys

SAIDA = pathlib.Path(__file__).resolve().parent.parent / "jogo" / "audio_arquivos"
FONTES = {"menu": "musica_menu.ogg", "dunas": "musica_dunas.ogg", "mata": "musica_mata.ogg",
          "canion": "musica_canion.ogg", "cidade": "cidade.mp3", "apocalipse": "apocalipse.mp3"}
EQ = ("highpass=f=35,"
      "equalizer=f=70:t=q:w=1:g=2.5,"
      "equalizer=f=180:t=q:w=0.9:g=-3.5,"
      "equalizer=f=800:t=q:w=0.7:g=-3,"
      "equalizer=f=2500:t=q:w=1:g=-1.5,"
      "highshelf=f=6500:g=2,"
      "loudnorm=I=-15:TP=-1.5:LRA=7,alimiter=limit=0.89")


def main():
    pasta = pathlib.Path(sys.argv[1])
    for nome, arq in FONTES.items():
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(pasta / arq), "-map_metadata", "-1", "-vn",
                        "-af", EQ, "-ac", "2", "-ar", "44100", "-c:a", "libvorbis", "-q:a", "4",
                        str(SAIDA / f"musica_{nome}.ogg")], check=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(SAIDA / f"musica_{nome}.ogg"), "-ac", "1",
                        "-c:a", "libvorbis", "-q:a", "3", str(SAIDA / f"musica_{nome}_mono.ogg")], check=True)
        print("ok", nome)


if __name__ == "__main__":
    main()
