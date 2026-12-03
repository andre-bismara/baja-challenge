#!/usr/bin/env python3
"""Usage: medir_som.py captura.raw [seconds_at_end=10]. s16 data (SDL disk driver). Prints the RMS of the end of
the capture; exit 0 if it is audible (> 100). Detects silence only, not sound quality."""
import os, sys, numpy as np
f, s = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 10
a = np.fromfile(f, np.int16).astype(float)[-96000 * s:] if os.path.exists(f) else np.zeros(0)
r = int(np.sqrt((a * a).mean())) if len(a) else 0
print(r)
sys.exit(0 if r > 100 else 1)
