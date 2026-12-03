/* BAJA CHALLENGE - Sega Dreamcast layer (KallistiOS). The shared game core (../ps1/src/game.c) draws with the
   software renderer (../ps1/src/soft.c) into a 320x240 RGB565 frame buffer; controller through maple, sound
   through the AICA stream driver. Music files (22050 Hz mono s16le) are read from the disc, see build.sh. */
#include <kos.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include "platform.h"
#include "soft.h"

KOS_INIT_FLAGS(INIT_DEFAULT);

static const char *TRACK_FILE[6] = { "/cd/musica_menu.raw", "/cd/musica_dunas.raw", "/cd/musica_mata.raw", "/cd/musica_canion.raw", "/cd/musica_cidade.raw", "/cd/musica_apocalipse.raw" };
static int16_t *music;                    /* current track, 22050 Hz mono */
static uint32_t music_len, music_pos;     /* samples */
static int trk = -2, trk_want = -1, music_vol = 8;

void snd_track(int t) { trk_want = t; }
void snd_options(int st, int sfx, int mus) { (void)st; (void)sfx; music_vol = mus; }

static void load_track(int t)
{
    FILE *f; long n;
    free(music); music = NULL; music_len = music_pos = 0;
    if (t < 0 || t > 3) return;
    f = fopen(TRACK_FILE[t], "rb");
    if (!f) return;
    fseek(f, 0, SEEK_END); n = ftell(f); fseek(f, 0, SEEK_SET);
    music = malloc(n);
    if (music && fread(music, 1, n, f) == (size_t)n) music_len = n / 2; else { free(music); music = NULL; }
    fclose(f);
}

#define CHUNK 2048                         /* samples per stream request, 44100 Hz mono */
static int16_t mix[CHUNK] __attribute__((aligned(32)));

static void *stream_cb(snd_stream_hnd_t h, int req, int *got)
{
    int16_t tmp[CHUNK]; int n = req / 2, i;
    (void)h;
    if (n > CHUNK) n = CHUNK;
    audio_render(tmp, n);
    for (i = 0; i < n; i++) {
        int v = tmp[i];
        if (music && music_len && music_vol > 0) v += music[(music_pos + (uint32_t)(i >> 1)) % music_len] * music_vol / 14;
        if (v > 32767) v = 32767; else if (v < -32768) v = -32768;
        mix[i] = (int16_t)v;
    }
    if (music && music_len) music_pos = (music_pos + (uint32_t)(n / 2)) % music_len;
    *got = n * 2;
    return mix;
}

static int pad(void)
{
    maple_device_t *d = maple_enum_type(0, MAPLE_FUNC_CONTROLLER);
    cont_state_t *s; int r = 0;
    if (!d || !(s = (cont_state_t *)maple_dev_status(d))) return 0;
    if ((s->buttons & CONT_DPAD_LEFT) || s->joyx < -40) r |= BTN_LEFT;
    if ((s->buttons & CONT_DPAD_RIGHT) || s->joyx > 40) r |= BTN_RIGHT;
    if (s->buttons & CONT_DPAD_UP) r |= BTN_UP;
    if (s->buttons & CONT_DPAD_DOWN) r |= BTN_DOWN;
    if ((s->buttons & CONT_A) || s->rtrig > 128) r |= BTN_ACCEL;
    if (s->buttons & CONT_X) r |= BTN_BRAKE;
    if (s->buttons & CONT_B) r |= BTN_BOOST;
    if (s->buttons & CONT_START) r |= BTN_START;
    if (s->ltrig > 128) r |= BTN_BACK;
    if (s->buttons & CONT_Y) r |= BTN_CAM;
    return r;
}

/* Temporal anti-aliasing (1.4.0): each 30 Hz frame is averaged with the one before, but only where the two
   differ little in all three channels (green 6 bits, red and blue doubled to the same scale, each within TAA_LIMIAR). That is exactly the texture/edge shimmer;
   real motion (bigger changes) is shown as is, so there is no ghosting. Costs one extra read and write per
   pixel in the loop that already converts the frame. Build with -DNOTAA to switch it off. */
#ifndef TAA_LIMIAR
#define TAA_LIMIAR 10
#endif
static uint16_t prev_frame[SCREEN_W * SCREEN_H];

int main(int argc, char **argv)
{
    snd_stream_hnd_t h;
    int keys, i, steps;
    uint64_t last;
    (void)argc; (void)argv;
    vid_set_mode(DM_320x240, PM_RGB565);
#ifndef NOSND
    snd_stream_init();
    h = snd_stream_alloc(stream_cb, 4096);
    snd_stream_start(h, 44100, 0);
#endif
#ifdef ONLYVID
    for (;;) { for (i = 0; i < SCREEN_W * SCREEN_H; i++) vram_s[i] = (i % 320 < 160) ? 0xF800 : 0x001F; vid_waitvbl(); }
#endif
    game_init();
#ifdef INITONLY
    for (;;) { for (i = 0; i < SCREEN_W * SCREEN_H; i++) vram_s[i] = 0x07E0; vid_waitvbl(); }
#endif
    last = timer_ms_gettime64() * 3;      /* in thirds of a ms: 100 = one 30 Hz step */
    for (;;) {
        vid_waitvbl();
#ifndef NOSND
        snd_stream_poll(h);
#endif
        if (trk_want != trk) { trk = trk_want;
#ifndef NOMUSIC
            load_track(trk);
#endif
        }
        if (timer_ms_gettime64() * 3 + 25 >= last + 100) {   /* 30 Hz; slow frames get extra updates */
            keys = pad();
            for (steps = 0; steps < 4 && timer_ms_gettime64() * 3 + 25 >= last + 100; steps++) { game_update(keys); last += 100; }
            if (steps == 4) last = timer_ms_gettime64() * 3;
            game_render();
            for (i = 0; i < SCREEN_W * SCREEN_H; i++) {
                uint32_t p = fb[i];
                uint16_t n = (uint16_t)(((p >> 8) & 0xF800) | ((p >> 5) & 0x07E0) | ((p >> 3) & 0x1F));
#ifndef NOTAA
                {
                    uint16_t o = prev_frame[i];
                    int dg = (int)((n >> 5) & 63) - (int)((o >> 5) & 63);
                    int dr = (int)(n >> 11) - (int)(o >> 11), db = (int)(n & 31) - (int)(o & 31);
                    if (dg < 0) dg = -dg;
                    if (dr < 0) dr = -dr;
                    if (db < 0) db = -db;
                    if (dg <= TAA_LIMIAR && dr * 2 <= TAA_LIMIAR && db * 2 <= TAA_LIMIAR) n = (uint16_t)((n & o) + (((n ^ o) & 0xF7DE) >> 1));   /* RGB565 average */
                    prev_frame[i] = n;
                }
#endif
                vram_s[i] = n;
            }
        }
    }
    return 0;
}
