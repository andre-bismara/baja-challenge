/* BAJA CHALLENGE - Sega Dreamcast layer (KallistiOS). The shared game core (../ps1/src/game.c) draws with the
   PowerVR chip (gfx_pvr.c) at 640x480 (audio synth in ../ps1/src/soft.c); controller through maple, sound
   through the AICA stream driver. Whole songs (22050 Hz mono IMA ADPCM) are read from the disc, see build.sh. */
#include <kos.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <malloc.h>
#include <dc/cdrom.h>
#include "platform.h"
#include "soft.h"
#include "../comum/adpcm.h"
#include <kos/mutex.h>

KOS_INIT_FLAGS(INIT_DEFAULT);

static const char *TRACK_FILE[7] = { "musica_menu.adp", "musica_dunas.adp", "musica_mata.adp", "musica_canion.adp", "musica_cidade.adp", "musica_apocalipse.adp", "intro.adp" };
static const uint8_t *music;              /* current track, ADPCM */
static uint32_t music_len;                /* samples */
static Adp adp;
static int trk = -2, trk_want = -1, music_vol = 8;

void snd_track(int t) { trk_want = t; }
void snd_options(int st, int sfx, int mus) { (void)st; (void)sfx; music_vol = mus; }

/* KallistiOS only mounts the CD area of a disc, and ours is a GD-ROM image with the files in the high density
   area (LBA 45000), so /cd cannot open them: read that ISO 9660 volume by sector instead. */
#define GD_FAD(lba) ((lba) + 150)
static uint8_t sec[2048] __attribute__((aligned(32)));
static uint32_t le32(const uint8_t *p) { return p[0] | (p[1] << 8) | (p[2] << 16) | ((uint32_t)p[3] << 24); }

static int16_t *gd_load(const char *name, uint32_t *samples)
{
    uint32_t dir, left, off, lba, size, n;
    uint8_t *data;
    if (cdrom_read_sectors(sec, GD_FAD(45000 + 16), 1) != ERR_OK) return NULL;
    dir = le32(sec + 156 + 2); left = (le32(sec + 156 + 10) + 2047) / 2048;
    for (; left; left--, dir++) {
        if (cdrom_read_sectors(sec, GD_FAD(dir), 1) != ERR_OK) return NULL;
        for (off = 0; off < 2048 && sec[off]; off += sec[off]) {
            const uint8_t *r = sec + off;
            if (r[32] < strlen(name) || strncasecmp((const char *)r + 33, name, strlen(name))) continue;
            lba = le32(r + 2); size = le32(r + 10); n = (size + 2047) / 2048;
            data = memalign(32, n * 2048);
            if (data && cdrom_read_sectors(data, GD_FAD(lba), n) != ERR_OK) { free(data); data = NULL; }
            if (data) *samples = size / 2;
            return (int16_t *)data;
        }
    }
    return NULL;
}

/* INTRO.BIN: 36 sectors a frame, read as shown (the songs are already in RAM, the drive is free) */
static uint32_t intro_lba;
static void find_intro(void)
{
    uint32_t dir, left, off;
    if (cdrom_read_sectors(sec, GD_FAD(45000 + 16), 1) != ERR_OK) return;
    dir = le32(sec + 156 + 2); left = (le32(sec + 156 + 10) + 2047) / 2048;
    for (; left; left--, dir++) {
        if (cdrom_read_sectors(sec, GD_FAD(dir), 1) != ERR_OK) return;
        for (off = 0; off < 2048 && sec[off]; off += sec[off])
            if (sec[off + 32] >= 9 && !strncasecmp((const char *)sec + off + 33, "INTRO.BIN", 9)) { intro_lba = le32(sec + off + 2); return; }
    }
}
const void *intro_frame(int frame)
{
    static uint8_t buf[36 * 2048] __attribute__((aligned(32)));
    if (!intro_lba || cdrom_read_sectors(buf, GD_FAD(intro_lba + frame * 36), 36) != ERR_OK) return NULL;
    return buf;
}

/* Everything is read once at boot (about 9 MB of the 16 MB of RAM, songs in ADPCM): no disc access while playing. */
static int16_t *track_data[7], *motor;
static uint32_t track_len[7], motor_len;
void gfx_set_sky(int i, const void *data);
static void load_skies(void)
{
    char name[12]; uint32_t n; int i;
    for (i = 0; i < 5; i++) {
        int16_t *p;
        sprintf(name, "SKY%d.TEX", i);
        p = gd_load(name, &n);
        if (p) { gfx_set_sky(i, p); free(p); }
        printf("sky %d: %s\n", i, p ? "ok" : "fail");
    }
}

void gfx_set_road(int i, const void *data);
static void load_roads(void)
{
    char name[12]; uint32_t n; int i;
    for (i = 0; i < 5; i++) {
        int16_t *p;
        sprintf(name, "ROAD%d.TEX", i);
        p = gd_load(name, &n);
        if (p) { gfx_set_road(i, p); free(p); }
        printf("road %d: %s\n", i, p ? "ok" : "fail");
    }
}

static void load_tracks(void)
{
    int t;
    cdrom_reinit();
    for (t = 0; t < 7; t++) {
        track_data[t] = gd_load(TRACK_FILE[t], &track_len[t]);
        track_len[t] *= 4;                  /* gd_load counts 16-bit words: 4 samples each */
        printf("audio %s: %u samples\n", TRACK_FILE[t], (unsigned)track_len[t]);
    }
    motor = gd_load("motor.raw", &motor_len);
    printf("audio motor.raw: %u samples\n", (unsigned)motor_len);
}

/* Engine recording: rate 256 = as recorded (22050 Hz), played at half a source sample per output sample. */
static volatile int eng_rate, eng_on;
static uint32_t eng_pos;                  /* 16.16 */
void snd_engine(int rate, int boosting, int on) { eng_rate = rate + (boosting ? 24 : 0); eng_on = on; }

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
        if (music && music_len) {                       /* one source sample every two output samples */
            if (!(i & 1)) { if (adp.pos >= music_len) adp_reset(&adp); adp_decode(&adp, music[adp.pos >> 1] >> ((adp.pos & 1) * 4) & 15); }
            v += adp.pred * music_vol / 14;
        }
        if (eng_on && motor && motor_len) {
            v += motor[(eng_pos >> 16) % motor_len] / 3;
            eng_pos += (uint32_t)eng_rate << 7;          /* rate/256 * 0.5 in 16.16 */
            if ((eng_pos >> 16) >= motor_len) eng_pos -= motor_len << 16;
        }
        if (v > 32767) v = 32767; else if (v < -32768) v = -32768;
        mix[i] = (int16_t)v;
    }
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
    load_skies();
    load_roads();
    find_intro();
    snd_stream_init();
    h = snd_stream_alloc(stream_cb, 16384);
    snd_stream_start(h, 44100, 0);
    thd_create(1, sound_thread, &h);
    game_init();
    last = timer_ms_gettime64() * 3;      /* in thirds of a ms: 100 = one 30 Hz step */
    for (;;) {
        if (trk_want != trk) {
            int ok;
            trk = trk_want; ok = trk >= 0 && trk < 7 && track_len[trk];
            mutex_lock(&music_lock);
            music = ok ? (const uint8_t *)track_data[trk] : NULL; music_len = ok ? track_len[trk] : 0; adp_reset(&adp);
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
