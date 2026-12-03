/* Software renderer (320x240) and synth used by the desktop test build. */
#include <stdint.h>
#include "platform.h"
#include "soft.h"

#ifndef NO_SOFT_GFX                      /* the Dreamcast draws with the PowerVR (gfx_pvr.c) */
uint32_t fb[SCREEN_W * SCREEN_H];

/* 4x4 ordered dither down to 15-bit colour, like the PlayStation output. */
static void put(int x, int y, int r, int g, int b)
{
    static const int D[4][4] = {{-4,0,-3,1},{2,-2,3,-1},{-3,1,-4,0},{3,-1,2,-2}};
    int d = D[y & 3][x & 3];
    r += d; g += d; b += d;
    r = r < 0 ? 0 : r > 255 ? 255 : r; g = g < 0 ? 0 : g > 255 ? 255 : g; b = b < 0 ? 0 : b > 255 ? 255 : b;
    r = (r & 0xF8) | (r >> 5); g = (g & 0xF8) | (g >> 5); b = (b & 0xF8) | (b >> 5);
    fb[y * SCREEN_W + x] = 0xFF000000u | (r << 16) | (g << 8) | b;
}

/* Fills one span: the dither repeats every 4 pixels, so the 4 colours are computed once per span. */
static void span(int x0, int x1, int y, int r, int g, int b)
{
    uint32_t c[4], *row = fb + y * SCREEN_W;
    int x;
    if (x0 < 0) x0 = 0;
    if (x1 > SCREEN_W) x1 = SCREEN_W;
    if (x1 - x0 < 4) { for (x = x0; x < x1; x++) put(x, y, r, g, b); return; }
    for (x = x0; x < x0 + 4; x++) { put(x, y, r, g, b); c[x & 3] = row[x]; }
    for (; x < x1 && (x & 3); x++) row[x] = c[x & 3];
    for (; x + 4 <= x1; x += 4) { row[x] = c[0]; row[x + 1] = c[1]; row[x + 2] = c[2]; row[x + 3] = c[3]; }
    for (; x < x1; x++) row[x] = c[x & 3];
}

void gfx_rect(int x, int y, int w, int h, int r, int g, int b)
{
    int i, j;
    for (j = y < 0 ? 0 : y; j < y + h && j < SCREEN_H; j++) span(x, x + w, j, r, g, b);
}

void gfx_poly(const Point *p, int n, int r, int g, int b)
{
    float slope[16];
    int y, i, top = SCREEN_H, bot = 0;
    for (i = 0; i < n; i++) { if (p[i].y < top) top = p[i].y; if (p[i].y > bot) bot = p[i].y; }
    if (n > 16) n = 16;
    for (i = 0; i < n; i++) {           /* one division per edge instead of one per edge per line */
        int dy = p[(i + 1) % n].y - p[i].y;
        slope[i] = dy ? (p[(i + 1) % n].x - p[i].x) / (float)dy : 0.0f;
    }
    for (y = top < 0 ? 0 : top; y < bot && y < SCREEN_H; y++) {
        float fy = y + 0.5f, lo = 1e9f, hi = -1e9f;
        for (i = 0; i < n; i++) {
            Point a = p[i], c = p[(i + 1) % n];
            if ((a.y <= fy) != (c.y <= fy)) {
                float x = a.x + slope[i] * (fy - a.y);
                if (x < lo) lo = x;
                if (x > hi) hi = x;
            }
        }
        if (hi >= lo) {
            span((int)(lo + 0.5f), (int)(hi + 0.5f), y, r, g, b);
        }
    }
}

#endif

#ifdef N64_TEX                          /* PC skies and road textures in software */
#include "pc_tex.h"
#define RGB32(c) (0xFF000000u | (((c) & 31u) << 19) | (((c) & 0x3E0u) << 6) | (((c) >> 7) & 0xF8u))
int gfx_sky(int track, int shift, int pano, int horizon)
{
    static unsigned short column[SCREEN_W];
    int x, y;
    if (track < 0 || track > 4) return 0;
    for (x = 0; x < SCREEN_W; x++) column[x] = (unsigned short)(((shift + x) * 512 / pano) & 511);
    for (y = 0; y < horizon && y < SCREEN_H; y++) {
        const unsigned short *src = SKY_TEX[track] + (y * 128 / horizon) * 512;
        uint32_t *dst = fb + y * SCREEN_W;
        for (x = 0; x < SCREEN_W; x++) { unsigned c = src[column[x]]; dst[x] = RGB32(c); }
    }
    return 1;
}

void gfx_road(const TexT (*p)[4], int n, int track)
{
    float top = 1e9f, bot = -1e9f;
    int i, y;
    if (track < 0 || track > 4) return;
    for (i = 0; i < n; i++) { if (p[i][1] < top) top = p[i][1]; if (p[i][1] > bot) bot = p[i][1]; }
    for (y = (int)(top + 0.5f); y < (int)(bot + 0.5f) && y < SCREEN_H; y++) {
        float fy = y + 0.5f, lo = 1e9f, hi = -1e9f, ul = 0, vl = 0, uh = 0, vh = 0;
        if (y < 0) continue;
        for (i = 0; i < n; i++) {
            const float *a = p[i], *b = p[(i + 1) % n];
            if ((a[1] <= fy) != (b[1] <= fy)) {
                float t = (fy - a[1]) / (b[1] - a[1]), x = a[0] + (b[0] - a[0]) * t;
                float u = a[2] + (b[2] - a[2]) * t, v = a[3] + (b[3] - a[3]) * t;
                if (x < lo) { lo = x; ul = u; vl = v; }
                if (x > hi) { hi = x; uh = u; vh = v; }
            }
        }
        if (hi > lo) {
            int x0 = (int)(lo + 0.5f), x1 = (int)(hi + 0.5f), x;
            float du = (uh - ul) / (hi - lo), dv = (vh - vl) / (hi - lo);
            int u, v, su = (int)(du * 128), sv = (int)(dv * 128);      /* texel = unit / 2, in 24.8 */
            uint32_t *dst = fb + y * SCREEN_W;
            if (x0 < 0) x0 = 0;
            if (x1 > SCREEN_W) x1 = SCREEN_W;
            u = (int)((ul + du * (x0 + 0.5f - lo)) * 128); v = (int)((vl + dv * (x0 + 0.5f - lo)) * 128);
            for (x = x0; x < x1; x++, u += su, v += sv) {
                unsigned c = ROAD_TEX[track][(((v >> 8) & 127) << 7) | ((u >> 8) & 127)];
                dst[x] = RGB32(c);
            }
        }
    }
}
#endif

/* ------------------------------------------------------------------ audio */
/* Desktop test only: beeps and noise (the engine and music are real recordings
   played by each platform). */
static volatile int beepFreq, beepLeft, drumLeft, drumKind;

void audio_render(int16_t *out, int n)
{
    static uint32_t bph, nz = 1;
    int i;
    for (i = 0; i < n; i++) {
        int v = 0;
        if (beepLeft > 0) { bph += (uint32_t)beepFreq * 97391u; v += (bph & 0x80000000u) ? 3500 : -3500; beepLeft--; }
        if (drumLeft > 0) {
            if (drumKind != 1 || !(drumLeft % 12)) nz = nz * 1103515245u + 12345u;
            v += (int)((nz >> 20) & 2047) * drumLeft / 2000 - drumLeft / 2; drumLeft--;
        }
        out[i] = (int16_t)v;
    }
}

void snd_engine(int rate, int boosting, int on) { (void)rate; (void)boosting; (void)on; }
void snd_beep(int high) { beepFreq = high ? 880 : 330; beepLeft = high ? 5000 : 2600; }

void snd_drum(int k) { drumKind = k; drumLeft = k == 1 ? 3000 : 1800; }
void snd_hit(void) { drumKind = 1; drumLeft = 6000; }

void snd_track(int t) { (void)t; }
void snd_options(int st, int sfx, int mus) { (void)st; (void)sfx; (void)mus; }
void snd_pan(int p) { (void)p; }
