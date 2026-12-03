/* BAJA CHALLENGE - Sega Dreamcast layer (KallistiOS). The shared game core (../ps1/src/game.c) draws with the
   PowerVR chip (gfx_pvr.c) at 640x480 (audio synth in ../ps1/src/soft.c); controller through maple, sound
   through the AICA stream driver. Music files (22050 Hz mono s16le) are read from the disc, see build.sh. */
#include <kos.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include "platform.h"
#include "soft.h"
#include <kos/mutex.h>

KOS_INIT_FLAGS(INIT_DEFAULT);

static const char *TRACK_FILE[6] = { "/cd/musica_menu.raw", "/cd/musica_dunas.raw", "/cd/musica_mata.raw", "/cd/musica_canion.raw", "/cd/musica_cidade.raw", "/cd/musica_apocalipse.raw" };
static int16_t *music;                    /* current track, 22050 Hz mono */
static uint32_t music_len, music_pos;     /* samples */
static int trk = -2, trk_want = -1, music_vol = 8;

void snd_track(int t) { trk_want = t; }
void snd_options(int st, int sfx, int mus) { (void)st; (void)sfx; music_vol = mus; }

/* All tracks are read once at boot (about 9 MB of the 16 MB of RAM): no disc access while playing. */
static int16_t *track_data[6];
static uint32_t track_len[6];
static void load_tracks(void)
{
    int t;
    for (t = 0; t < 6; t++) {
        FILE *f = fopen(TRACK_FILE[t], "rb"); long n;
        if (!f) continue;
        fseek(f, 0, SEEK_END); n = ftell(f); fseek(f, 0, SEEK_SET);
        track_data[t] = malloc(n);
        if (track_data[t] && fread(track_data[t], 1, n, f) == (size_t)n) track_len[t] = n / 2;
        fclose(f);
    }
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

void gfx_init(void);
void gfx_begin(void);
void gfx_end(void);

/* The sound stream has its own thread, so a long frame or a disc read cannot starve it. */
static mutex_t music_lock = MUTEX_INITIALIZER;
static void *sound_thread(void *arg)
{
    snd_stream_hnd_t h = *(snd_stream_hnd_t *)arg;
    for (;;) { mutex_lock(&music_lock); snd_stream_poll(h); mutex_unlock(&music_lock); thd_sleep(10); }
    return NULL;
}

int main(int argc, char **argv)
{
    static snd_stream_hnd_t h;
    int steps;
    uint64_t last;
    (void)argc; (void)argv;
    gfx_init();
    load_tracks();
    snd_stream_init();
    h = snd_stream_alloc(stream_cb, 16384);
    snd_stream_start(h, 44100, 0);
    thd_create(1, sound_thread, &h);
    game_init();
    last = timer_ms_gettime64() * 3;      /* in thirds of a ms: 100 = one 30 Hz step */
    for (;;) {
        if (trk_want != trk) {
            int ok;
            trk = trk_want; ok = trk >= 0 && trk < 6 && track_len[trk];
            mutex_lock(&music_lock);
            music = ok ? track_data[trk] : NULL; music_len = ok ? track_len[trk] : 0; music_pos = 0;
            mutex_unlock(&music_lock);
        }
        if (timer_ms_gettime64() * 3 + 25 >= last + 100) {   /* 30 Hz; slow frames get extra updates */
            int keys = pad();
            for (steps = 0; steps < 4 && timer_ms_gettime64() * 3 + 25 >= last + 100; steps++) { game_update(keys); last += 100; }
            if (steps == 4) last = timer_ms_gettime64() * 3;
            gfx_begin();
            game_render();
            gfx_end();
        } else
            thd_sleep(2);
    }
    return 0;
}
