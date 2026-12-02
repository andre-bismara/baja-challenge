/*
 * BAJA CHALLENGE - Android platform layer (compiled to WebAssembly).
 *
 * The race logic and 3D pipeline come unchanged from consoles/ps1/src/game.c.
 * This file implements platform.h: a software rasterizer that draws at SCALE
 * times the logical resolution (427x240, 16:9, with -DHD), a small effects synthesizer, and the
 * functions exported to JavaScript.
 */
#include <stdint.h>
#include "platform.h"

#define SCALE PIXEL_K                 /* output pixels per logical pixel */
#define W (SCREEN_W * SCALE)
#define H (SCREEN_H * SCALE)
#define AUDIO_MAX 4096
#define EXPORT(n) __attribute__((export_name(n)))

static uint32_t fb[W * H];           /* pixels in canvas byte order: R,G,B,A */
static int16_t pcm[AUDIO_MAX * 2];   /* 44100 Hz, left and right interleaved */

static uint32_t rgba(int r, int g, int b)
{
    r = r < 0 ? 0 : r > 255 ? 255 : r;
    g = g < 0 ? 0 : g > 255 ? 255 : g;
    b = b < 0 ? 0 : b > 255 ? 255 : b;
    return 0xFF000000u | ((uint32_t)b << 16) | ((uint32_t)g << 8) | (uint32_t)r;
}

/* Fills the pixels [x0, x1) of output row y, clipped to the screen. */
static void span(int y, int x0, int x1, uint32_t c)
{
    uint32_t *p = fb + y * W;
    if (x0 < 0) x0 = 0;
    if (x1 > W) x1 = W;
    for (; x0 < x1; x0++) p[x0] = c;
}

void gfx_rect(int x, int y, int w, int h, int r, int g, int b)
{
    uint32_t c = rgba(r, g, b);
    int j, y1 = (y + h) * SCALE;
    for (j = y < 0 ? 0 : y * SCALE; j < y1 && j < H; j++)
        span(j, x * SCALE, (x + w) * SCALE, c);
}

/* Scanline fill of a convex polygon. Vertices arrive in device pixels (PIXEL_K per logical
   pixel), so car and road edges keep sub-logical-pixel precision. */
void gfx_poly(const Point *p, int n, int r, int g, int b)
{
    uint32_t c = rgba(r, g, b);
    int y, i, top = H, bot = 0;
    for (i = 0; i < n; i++) { if (p[i].y < top) top = p[i].y; if (p[i].y > bot) bot = p[i].y; }
    for (y = top < 0 ? 0 : top; y < bot && y < H; y++) {
        float fy = y + 0.5f, lo = 1e9f, hi = -1e9f;
        for (i = 0; i < n; i++) {
            Point a = p[i], d = p[(i + 1) % n];
            if ((a.y <= fy) != (d.y <= fy)) {
                float x = a.x + (d.x - a.x) * (fy - a.y) / (float)(d.y - a.y);
                if (x < lo) lo = x;
                if (x > hi) hi = x;
            }
        }
        if (hi >= lo) span(y, (int)(lo + 0.5f), (int)(hi + 0.5f), c);
    }
}

/* ------------------------------------------------------------------ audio */
/* Beeps, gravel and crashes are synthesized here. The engine recording and the
   music are real audio files played by the page (web/template.html), which reads
   the values below every frame. */
static int engRate, engOn, track = -1, beepFreq, beepLeft, drumLeft, drumKind;
static int optStereo = 1, optSfx = 8, optMusic = 8, sfxPan, drumPan;

/* Mixes beeps and noise bursts into pcm[]. */
EXPORT("audio") int16_t *audio(int n)
{
    static uint32_t bph, nz = 1;
    int i;
    if (n > AUDIO_MAX) n = AUDIO_MAX;
    for (i = 0; i < n; i++) {
        int v = 0, w, l, r, p = optStereo ? drumPan : 0;
        if (beepLeft > 0) { bph += (uint32_t)beepFreq * 97391u; v += (bph & 0x80000000u) ? 3500 : -3500; beepLeft--; }
        w = 0;
        if (drumLeft > 0) {
            if (drumKind != 1 || !(drumLeft % 12)) nz = nz * 1103515245u + 12345u;
            w = (int)((nz >> 20) & 2047) * drumLeft / 2000 - drumLeft / 2; drumLeft--;
        }
        p = p > 220 ? 220 : p < -220 ? -220 : p;
        l = (v + w * (p > 0 ? 256 - p : 256) / 256) * optSfx / 10;
        r = (v + w * (p < 0 ? 256 + p : 256) / 256) * optSfx / 10;
        pcm[i * 2] = (int16_t)(l > 32767 ? 32767 : l < -32768 ? -32768 : l);
        pcm[i * 2 + 1] = (int16_t)(r > 32767 ? 32767 : r < -32768 ? -32768 : r);
    }
    return pcm;
}

void snd_engine(int rate, int boosting, int on) { engRate = rate + (boosting ? 24 : 0); engOn = on; }
void snd_beep(int high) { beepFreq = high ? 880 : 330; beepLeft = high ? 5000 : 2600; }
void snd_drum(int k) { drumKind = k; drumLeft = k == 1 ? 3000 : 1800; drumPan = sfxPan; sfxPan = 0; }
void snd_hit(void) { drumKind = 1; drumLeft = 6000; drumPan = sfxPan; sfxPan = 0; }
void snd_pan(int p) { sfxPan = p; }
void snd_options(int st, int sfx, int mus) { optStereo = st; optSfx = sfx; optMusic = mus; }
EXPORT("stereo") int opt_stereo(void) { return optStereo; }
EXPORT("sfxVolume") int opt_sfx(void) { return optSfx; }
EXPORT("musicVolume") int opt_music(void) { return optMusic; }
void snd_track(int t) { track = t; }

/* read by the page */
EXPORT("engineRate") int engine_rate(void) { return engOn ? engRate : 0; }   /* 256 = 1x */
EXPORT("track") int music_track(void) { return track; }                      /* -1 = paused */

/* ------------------------------------------------------------------ exports */
EXPORT("init") void app_init(void) { game_init(); }
EXPORT("update") void app_update(int buttons) { game_update(buttons); }   /* one 30 Hz step */
EXPORT("render") uint32_t *app_render(void) { game_render(); return fb; }
