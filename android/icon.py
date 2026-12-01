#!/usr/bin/env python3
"""Draws the launcher icon (192x192 PNG, standard library only)."""
import struct, sys, zlib

N = 192

def pixel(x, y):
    # buggy silhouette: two wheels and a body over a dirt hill at sunset
    for cx in (56, 138):
        d = (x - cx) ** 2 + (y - 132) ** 2
        if d < 12 ** 2: return (200, 200, 205)
        if d < 28 ** 2: return (28, 24, 24)
    if 48 <= x <= 150 and 100 <= y <= 126: return (235, 120, 30)
    if 72 <= x <= 126 and 68 <= y < 100 and (x < 80 or x > 118 or y < 76): return (40, 40, 45)
    if y > 150 + (x - 96) ** 2 // 600: return (150, 85, 55)
    if (x - 140) ** 2 + (y - 52) ** 2 < 24 ** 2: return (255, 225, 110)
    return (70 + y, 60 + y * 2 // 3, 150 - y // 3)

raw = b"".join(b"\0" + bytes(c for x in range(N) for c in pixel(x, y)) for y in range(N))
def chunk(t, d): return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
open(sys.argv[1], "wb").write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", N, N, 8, 2, 0, 0, 0))
                              + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))
