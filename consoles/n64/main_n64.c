/* BAJA CHALLENGE - Nintendo 64 layer. Bare metal (no libdragon code, only its open IPL3 boot loader):
   the shared game core (../ps1/src/game.c) draws with the software renderer (../ps1/src/soft.c) into a
   320x240 32-bit frame buffer shown by the VI. Controller through the PIF, sound through the AI.
   Music is streamed from the cartridge (22050 Hz mono 16-bit), see gen_music.sh. */
#include <stdint.h>
#include "platform.h"
#include "soft.h"
#include "musica.h"

#define UNC(a)  (*(volatile uint32_t *)(0xA0000000u | (a)))
#define VI(o)   UNC(0x04400000u + (o))
#define AI(o)   UNC(0x04500000u + (o))
#define SI(o)   UNC(0x04800000u + (o))
#define FB_PHYS 0x00200000u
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
    VI(0x04) = FB_PHYS;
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

static void show(void)
{
    /* cached writes, then one write-back per 16-byte line: much faster than 76800 uncached stores */
    uint32_t *dst = (uint32_t *)(0x80000000u | FB_PHYS);
    int i, j;
    for (i = 0; i < SCREEN_W * SCREEN_H; i += 4) {
        for (j = 0; j < 4; j++) dst[i + j] = (fb[i + j] << 8) | 0xFF;
        __asm__ volatile(".set push\n.set mips3\ncache 0x19, 0(%0)\n.set pop" : : "r"(dst + i) : "memory");   /* D hit write-back */
    }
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
#define AUDIO_N 736                      /* samples per frame (44100 / 60) */
static int16_t abuf[2][AUDIO_N * 2] __attribute__((aligned(16)));
static int abuf_i, trk = -1, trk_want = -1;
static uint32_t trk_pos;                 /* in samples at 22050 Hz */
static int music_vol = 8;

void snd_track(int t) { trk_want = t; }
void snd_options(int st, int sfx, int mus) { (void)st; (void)sfx; music_vol = mus; }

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
    if (trk_want != trk) { trk = trk_want; trk_pos = 0; }
    audio_render(tmp, AUDIO_N);
    for (i = 0; i < AUDIO_N; i++) {
        int v = tmp[i];
        if (trk >= 0 && trk < MUSIC_TRACKS && music_vol > 0) {
            uint32_t s = (trk_pos + (uint32_t)(i >> 1)) % MUSIC_LEN[trk];
            uint32_t w = ROM(MUSIC_ROM[trk] + (s & ~1u) * 2);
            int m = (int16_t)((s & 1) ? (w & 0xFFFF) : (w >> 16));
            v += m * music_vol / 14;
        }
        if (v > 32767) v = 32767; else if (v < -32768) v = -32768;
        u[i * 2] = (int16_t)v; u[i * 2 + 1] = (int16_t)v;
    }
    if (trk >= 0 && trk < MUSIC_TRACKS) trk_pos = (trk_pos + AUDIO_N / 2) % MUSIC_LEN[trk];
    AI(0x00) = (uint32_t)o & 0x1FFFFFFFu;
    AI(0x04) = AUDIO_N * 4;
    abuf_i ^= 1;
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
        game_render();
        ai_feed();
        show();
    }
}
