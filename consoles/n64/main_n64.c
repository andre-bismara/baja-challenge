/* BAJA CHALLENGE - Nintendo 64 layer. Bare metal (no libdragon code, only its open IPL3 boot loader):
   the shared game core (../ps1/src/game.c) draws with the software renderer (../ps1/src/soft.c) into a
   320x240 32-bit frame buffer shown by the VI. Controller through the PIF, sound through the AI.
   Music is streamed from the cartridge (22050 Hz mono IMA ADPCM, whole songs), see gen_music.sh. */
#include <stdint.h>
#include "platform.h"
#include "soft.h"
#include "gfx_rdp.h"
#include "musica.h"
#include "../comum/adpcm.h"

#define UNC(a)  (*(volatile uint32_t *)(0xA0000000u | (a)))
#define VI(o)   UNC(0x04400000u + (o))
#define AI(o)   UNC(0x04500000u + (o))
#define SI(o)   UNC(0x04800000u + (o))
#define ROM(o)  (*(volatile uint32_t *)(0xB0001000u + (o)))

void *memcpy(void *d, const void *s, unsigned n) { uint8_t *a = d; const uint8_t *b = s; while (n--) *a++ = *b++; return d; }
void *memset(void *d, int c, unsigned n) { uint8_t *a = d; while (n--) *a++ = (uint8_t)c; return d; }
void *memmove(void *d, const void *s, unsigned n)
{
    uint8_t *a = d; const uint8_t *b = s;
    if (a < b) while (n--) *a++ = *b++; else { a += n; b += n; while (n--) *--a = *--b; }
    return d;
}

/* ------------------------------------------------------------------ video */
static void vi_init(void)
{
    VI(0x00) = 0x0303;               /* 32-bit colour, no anti-alias or interpolation */
    VI(0x04) = RDP_FB0;
    VI(0x08) = SCREEN_W;
    VI(0x0C) = 0x200;
    VI(0x14) = 0x03E52239;
    VI(0x18) = 0x0000020D;
    VI(0x1C) = 0x00000C15;
    VI(0x20) = 0x0C150C15;
    VI(0x24) = 0x006C02EC;
    VI(0x28) = 0x002501FF;
    VI(0x2C) = 0x000E0204;
    VI(0x30) = 0x00000200;
    VI(0x34) = 0x00000400;
}

static void vsync(void)
{
    while (VI(0x10) >= 0x200) ;      /* leave the current field... */
    while (VI(0x10) < 0x200) ;       /* ...and wait for the next vertical blank */
}

static uint32_t ticks(void) { uint32_t c; __asm__ volatile("mfc0 %0, $9" : "=r"(c)); return c; }
#define TICKS_30HZ 1562500u              /* CP0 count runs at 46.875 MHz */

/* ------------------------------------------------------------------ controller */
static uint32_t pif[16] __attribute__((aligned(16)));

static int pad(void)
{
    volatile uint32_t *p = (volatile uint32_t *)(0xA0000000u | ((uint32_t)pif & 0x1FFFFFFFu));
    uint32_t w, b; int8_t x; int r = 0, i;
    for (i = 0; i < 16; i++) p[i] = 0;
    p[0] = 0xFF010401; p[1] = 0xFFFFFFFF; p[2] = 0xFE000000; p[15] = 1;
    SI(0x00) = (uint32_t)pif & 0x1FFFFFFFu; SI(0x10) = 0x1FC007C0;
    while (SI(0x18) & 3) ;
    SI(0x00) = (uint32_t)pif & 0x1FFFFFFFu; SI(0x04) = 0x1FC007C0;
    while (SI(0x18) & 3) ;
    w = p[1]; b = w >> 16; x = (int8_t)((w >> 8) & 0xFF);
    if (b & 0x0200 || x < -30) r |= BTN_LEFT;
    if (b & 0x0100 || x > 30)  r |= BTN_RIGHT;
    if (b & 0x0800) r |= BTN_UP;
    if (b & 0x0400) r |= BTN_DOWN;
    if (b & 0x8000) r |= BTN_ACCEL;
    if (b & 0x4000) r |= BTN_BRAKE;
    if (b & 0x0030) r |= BTN_BOOST;      /* L or R: handbrake / boost */
    if (b & 0x1000) r |= BTN_START;
    if (b & 0x2000) r |= BTN_BACK;       /* Z */
    if (b & 0x0008) r |= BTN_CAM;        /* C-up */
    return r;
}

/* ------------------------------------------------------------------ sound */
#define AUDIO_N 2048                     /* samples per buffer (46 ms): long frames must not starve the DAC */
static int16_t abuf[2][AUDIO_N * 2] __attribute__((aligned(16)));
static int abuf_i, trk = -1, trk_want = -1;
static int music_vol = 8;

void snd_track(int t) { trk_want = t; }
void snd_options(int st, int sfx, int mus) { (void)st; (void)sfx; music_vol = mus; }

static Adp adp;
static uint32_t word;                    /* ROM word holding the current 8 samples */

static void ai_init(void)
{
    AI(0x10) = 1103;                     /* 48.68 MHz / 44100 Hz */
    AI(0x14) = 15;
    AI(0x08) = 1;
}

static void ai_feed(void)
{
    int16_t tmp[AUDIO_N]; int16_t *o = abuf[abuf_i]; int i;
    volatile int16_t *u = (volatile int16_t *)(0xA0000000u | ((uint32_t)o & 0x1FFFFFFFu));
    if (AI(0x0C) & 0x80000000u) return;  /* queue is full */
    if (trk_want != trk) { trk = trk_want; adp_reset(&adp); }
    audio_render(tmp, AUDIO_N);
    for (i = 0; i < AUDIO_N; i++) {
        int v = tmp[i];
        if (trk >= 0 && trk < MUSIC_TRACKS && music_vol > 0) {
            if (!(i & 1)) {
                uint32_t byte, w;
                if (adp.pos >= MUSIC_LEN[trk]) adp_reset(&adp);
                byte = adp.pos >> 1;
                if (!(adp.pos & 7) || !adp.pos) word = ROM(MUSIC_ROM[trk] + (byte & ~3u));
                w = word >> (24 - 8 * (byte & 3));
                adp_decode(&adp, w >> ((adp.pos & 1) * 4) & 15);
            }
            v += adp.pred * music_vol / 14;
        }
        if (v > 32767) v = 32767; else if (v < -32768) v = -32768;
        u[i * 2] = (int16_t)v; u[i * 2 + 1] = (int16_t)v;
    }
    AI(0x00) = (uint32_t)o & 0x1FFFFFFFu;
    AI(0x04) = AUDIO_N * 4;
    abuf_i ^= 1;
}

/* ------------------------------------------------------------------ intro video (vector quantised, from ROM) */
static int intro_want = -1;
void gfx_intro(int frame) { intro_want = frame; }

static uint16_t intro_img[160 * 90] __attribute__((aligned(16)));

static void intro_draw(void)
{
    static uint32_t f[1412];
    static int loaded = -1;
    volatile uint16_t *o = (volatile uint16_t *)(0xA0000000u | ((uint32_t)intro_img & 0x1FFFFFFFu));
    const uint16_t *book = (const uint16_t *)f;
    const uint8_t *k = (const uint8_t *)f + 2048;
    int x, y, i;
    if (intro_want != loaded) {
        loaded = intro_want;
        for (i = 0; i < 1412; i++) { f[i] = ROM(INTRO_ROM + loaded * 5648 + i * 4); if (!(i & 127)) ai_feed(); }
        for (y = 0; y < 90; y += 2) {
            for (x = 0; x < 160; x += 2) {
                const uint16_t *c = book + *k++ * 4;
                for (i = 0; i < 4; i++) {
                    uint32_t p = c[i];
                    o[(y + (i >> 1)) * 160 + x + (i & 1)] = (uint16_t)(((p & 31) << 11) | ((p >> 5 & 31) << 6) | ((p >> 10 & 31) << 1) | 1);
                }
            }
            ai_feed();
        }
    }
    rdp_image(intro_img);
    intro_want = -1;
}

/* ------------------------------------------------------------------ main */
int main(void)
{
    uint32_t last;
    vi_init(); ai_init(); game_init();
    last = ticks() - TICKS_30HZ;
    for (;;) {
        int steps = 0, keys;
        while (ticks() - last < TICKS_30HZ) ai_feed();     /* cap at 30 fps */
        vsync();
        ai_feed();
        keys = pad();
        /* the game runs at 30 Hz: a slow frame is followed by extra updates, so speed stays right */
        while (ticks() - last >= TICKS_30HZ && steps < 4) { game_update(keys); last += TICKS_30HZ; steps++; }
        if (!steps) { game_update(keys); last = ticks(); }
        if (steps == 4) last = ticks();
        rdp_begin();
        game_render();
        ai_feed();
        if (intro_want >= 0) intro_draw();
        VI(0x04) = rdp_end(ai_feed);      /* the RDP draws the hidden buffer; shown at the next blank */
    }
}
