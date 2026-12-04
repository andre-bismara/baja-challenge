#!/usr/bin/env python3
"""PC intro frames (jogo/intro) -> heavily compressed video for PS1 and N64: 100 frames (10 a second), 160x90,
2x2 vector quantisation, 5648 bytes a frame (256 x 4 RGB555 pixels, then 80x45 indices, then padding to 8).
Usage: gen_intro_vq.py ps1 OUT.h | n64 OUT.bin"""
import sys
from pathlib import Path
import numpy as np
from PIL import Image
R = Path(__file__).resolve().parents[2]
mode, out = sys.argv[1], Path(sys.argv[2])
rng = np.random.default_rng(1)
data = bytearray()
for i in range(100):
    a = np.asarray(Image.open(R / f"jogo/intro/q{i * 2:03d}.jpg").convert("RGB").resize((160, 90), Image.LANCZOS), np.float32)
    v = a.reshape(45, 2, 80, 2, 3).transpose(0, 2, 1, 3, 4).reshape(3600, 12)
    c = v[rng.choice(3600, 256, replace=False)].copy()
    for _ in range(8):
        d = (v * v).sum(1)[:, None] - 2 * v @ c.T + (c * c).sum(1)[None]
        k = d.argmin(1)
        n = np.bincount(k, minlength=256)
        s = np.zeros_like(c); np.add.at(s, k, v)
        c[n > 0] = s[n > 0] / n[n > 0, None]
        e = np.flatnonzero(n == 0)
        if len(e): c[e] = v[np.argsort(d.min(1))[-len(e):]]
    q = np.clip(c.reshape(256, 4, 3) / 8 + .5, 0, 31).astype(np.uint16)
    p = q[..., 0] | (q[..., 1] << 5) | (q[..., 2] << 10)
    p[p == 0] = 0x8000                       # PS1: 0 would be transparent
    data += p.astype("<u2" if mode == "ps1" else ">u2").tobytes() + k.astype(np.uint8).tobytes()
    data += bytes(-len(data) % 8)
if mode == "ps1":
    w = np.frombuffer(bytes(data), "<u4")
    out.write_text("static const uint32_t INTRO_VQ[%d] = {%s};\n" % (len(w), ",".join(map(str, w))))
else:
    out.write_bytes(data)
