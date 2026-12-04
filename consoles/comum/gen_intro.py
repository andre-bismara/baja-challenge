#!/usr/bin/env python3
"""PC intro frames (jogo/intro, 20 a second) -> INTRO.BIN: 100 frames (10 a second) of 256x144 16-bit pixels,
36 sectors each. Usage: gen_intro.py ps2|dc OUTDIR"""
import sys
from pathlib import Path
import numpy as np
from PIL import Image
R = Path(__file__).resolve().parents[2]
with open(Path(sys.argv[2]) / "INTRO.BIN", "wb") as o:
    for i in range(100):
        a = np.asarray(Image.open(R / f"jogo/intro/q{i * 2:03d}.jpg").convert("RGB").resize((256, 144), Image.LANCZOS)).astype(np.uint16) >> 3
        r, g, b = a[..., 0], a[..., 1], a[..., 2]
        t = (0x8000 | (b << 10) | (g << 5) | r) if sys.argv[1] == "ps2" else ((r << 11) | (g << 6) | b)
        o.write(t.astype("<u2").tobytes())
