#!/usr/bin/env python3
"""PC sky panoramas -> 1024x256 raw textures for the PS2 (ABGR1555) and Dreamcast (RGB565).
Usage: gen_ceu.py ps2|dc OUTDIR  (writes SKY0.TEX .. SKY4.TEX, one per track)."""
import sys
from pathlib import Path
import numpy as np
from PIL import Image
R = Path(__file__).resolve().parents[2]
SKIES = ["android/web/ceu/sky_sunset.jpg", "android/web/ceu/sky_default.jpg", "android/web/ceu/sky_sunset.jpg",
         "jogo/texturas/ceu_cidade.jpg", "jogo/texturas/ceu_apocalipse.jpg"]      # same order as the tracks
if __name__ == "__main__":
    for i, f in enumerate(SKIES):
        a = np.asarray(Image.open(R / f).convert("RGB").resize((1024, 256), Image.LANCZOS)).astype(np.uint16) >> 3
        r, g, b = a[..., 0], a[..., 1], a[..., 2]
        t = (0x8000 | (b << 10) | (g << 5) | r) if sys.argv[1] == "ps2" else ((r << 11) | (g << 6) | b)
        (Path(sys.argv[2]) / f"SKY{i}.TEX").write_bytes(t.astype("<u2").tobytes())
