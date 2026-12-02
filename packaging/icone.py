"""Writes icone.ico (Windows: exe, installer, MSI) and icone.icns (macOS: DMG app) into the folder given
as argument, from the official Baja Challenge artwork `packaging/icone-baja.png` (1024x1024, rounded
corners). The Android icon (`android/icone.png`, 512x512) comes from the same artwork."""
import pathlib
import sys
from PIL import Image

im = Image.open(pathlib.Path(__file__).resolve().parent / "icone-baja.png").convert("RGBA")
saida = pathlib.Path(sys.argv[1])
im.save(saida / "icone.ico", sizes=[(s, s) for s in (16, 24, 32, 48, 64, 128, 256)])
im.save(saida / "icone.icns")
