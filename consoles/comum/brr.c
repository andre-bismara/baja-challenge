/* BRR encoder (SNES sound format): raw signed 16-bit mono on stdin, BRR on stdout.
   Each block holds 16 samples in 9 bytes. The end/loop bits are left clear
   unless "loop" is given (sets them on the last block). */
#include <stdio.h>
#include <string.h>
static int predict(int f, int p1, int p2)
{
    switch (f) {
    case 1: return p1 + ((-p1) >> 4);
    case 2: return p1 * 2 + ((-p1 * 3) >> 5) - p2 + (p2 >> 4);
    case 3: return p1 * 2 + ((-p1 * 13) >> 6) - p2 + ((p2 * 3) >> 4);
    }
    return 0;
}
int main(int argc, char **argv)
{
    short in[16], next[16]; int p1 = 0, p2 = 0, first = 1, loop = argc > 1 && !strcmp(argv[1], "loop");
    size_t n = fread(in, 2, 16, stdin);
    while (n == 16) {
        size_t m = fread(next, 2, 16, stdin);
        double best = 1e30; int bf = 0, br = 0, b1 = 0, b2 = 0, f, r, i; unsigned char nb[16];
        for (f = 0; f < (first ? 1 : 4); f++) for (r = 0; r <= 12; r++) {
            int a1 = p1, a2 = p2; double err = 0; unsigned char t[16];
            for (i = 0; i < 16; i++) {
                int want = in[i] >> 1, pr = predict(f, a1, a2), q, v, step = 1 << r;
                q = (2 * (want - pr) + (want >= pr ? step / 2 : -step / 2)) / step;
                if (q > 7) q = 7; if (q < -8) q = -8;
                v = pr + ((q * step) >> 1);
                if (v > 16383) v = 16383; if (v < -16384) v = -16384;
                err += (double)(want - v) * (want - v); t[i] = q & 15; a2 = a1; a1 = v;
            }
            if (err < best) { best = err; bf = f; br = r; b1 = a1; b2 = a2; memcpy(nb, t, 16); }
        }
        p1 = b1; p2 = b2; first = 0;
        putchar((br << 4) | (bf << 2) | (loop && m != 16 ? 3 : 0));
        for (i = 0; i < 16; i += 2) putchar((nb[i] << 4) | nb[i + 1]);
        n = m; memcpy(in, next, sizeof in);
    }
    return 0;
}
