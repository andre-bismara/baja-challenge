/* BAJA CHALLENGE - PlayStation 2 layer (ps2sdk + gsKit). The shared core (../ps1/src/game.c) sends its polygons
   to the Graphics Synthesizer at 640x448; sound through audsrv; music and engine are read from the disc to RAM. */
#include <kernel.h>
#include <sifrpc.h>
#include <loadfile.h>
#include <iopcontrol.h>
#include <sbv_patches.h>
#include <libpad.h>
#include <audsrv.h>
#include <libcdvd.h>
#include <gsKit.h>
#include <dmaKit.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <malloc.h>
#include "platform.h"
#include "soft.h"

extern unsigned char audsrv_irx[]; extern unsigned int size_audsrv_irx;

/* ------------------------------------------------------------------ video */
static GSGLOBAL *gs;
static volatile unsigned vblanks;
static int on_vblank(int cause) { (void)cause; vblanks++; ExitHandler(); return 0; }

static void gfx_init(void)
{
    gs = gsKit_init_global_custom(4 * 1024 * 1024, GS_RENDER_QUEUE_PER_POOLSIZE);
    gs->PSM = GS_PSM_CT24; gs->ZBuffering = GS_SETTING_OFF; gs->DoubleBuffering = GS_SETTING_ON;
    gs->PrimAAEnable = GS_SETTING_OFF;
    dmaKit_init(D_CTRL_RELE_OFF, D_CTRL_MFD_OFF, D_CTRL_STS_UNSPEC, D_CTRL_STD_OFF, D_CTRL_RCYC_8, 1 << DMA_CHANNEL_GIF);
    dmaKit_chan_init(DMA_CHANNEL_GIF);
    gsKit_init_screen(gs);
    gsKit_mode_switch(gs, GS_ONESHOT);
    gsKit_add_vsync_handler(on_vblank);
}

#define SX(v) ((float)(v) * gs->Width / (SCREEN_W * PIXEL_K))
#define SY(v) ((float)(v) * gs->Height / (SCREEN_H * PIXEL_K))
static u64 colour(int r, int g, int b)
{
    r = r < 0 ? 0 : r > 255 ? 255 : r; g = g < 0 ? 0 : g > 255 ? 255 : g; b = b < 0 ? 0 : b > 255 ? 255 : b;
    return GS_SETREG_RGBAQ(r, g, b, 0x80, 0);
}

void gfx_poly(const Point *p, int n, int r, int g, int b)
{
    u64 c = colour(r, g, b);
    int k;
    for (k = 2; k < n; k++)
        gsKit_prim_triangle(gs, SX(p[0].x), SY(p[0].y), SX(p[k - 1].x), SY(p[k - 1].y), SX(p[k].x), SY(p[k].y), 1, c);
}

void gfx_rect(int x, int y, int w, int h, int r, int g, int b)
{
    gsKit_prim_sprite(gs, SX(x * PIXEL_K), SY(y * PIXEL_K), SX((x + w) * PIXEL_K), SY((y + h) * PIXEL_K), 1, colour(r, g, b));
}

static GSTEXTURE sky;
static void *sky_data[5];
int gfx_sky(int track, int shift, int pano, int horizon)
{
    static int loaded = -1;
    float u = shift * 1024.0f / pano, du = SCREEN_W * 1024.0f / pano, h = SY(horizon * PIXEL_K), w1;
    u64 white = GS_SETREG_RGBAQ(0x80, 0x80, 0x80, 0x80, 0);
    if (track < 0 || track > 4 || !sky_data[track]) return 0;
    if (loaded != track) { sky.Mem = sky_data[track]; SyncDCache(sky.Mem, (char *)sky.Mem + 1024 * 256 * 2); gsKit_texture_upload(gs, &sky); loaded = track; }
    if (u + du <= 1024) {
        gsKit_prim_sprite_texture(gs, &sky, 0, 0, u, 0, gs->Width, h, u + du, 255, 1, white);
    } else {                            /* the view crosses the seam of the panorama */
        w1 = gs->Width * (1024 - u) / du;
        gsKit_prim_sprite_texture(gs, &sky, 0, 0, u, 0, w1, h, 1024, 255, 1, white);
        gsKit_prim_sprite_texture(gs, &sky, w1, 0, 0, 0, gs->Width, h, u + du - 1024, 255, 1, white);
    }
    return 1;
}

static GSTEXTURE road;
static void *road_data[5];
void gfx_road(const TexT (*p)[4], int n, int track)
{
    static int loaded = -1;
    u64 white = GS_SETREG_RGBAQ(0x78, 0x78, 0x78, 0x80, 0);       /* the PC tints the road about 235/255 */
    int k;
    if (track < 0 || track > 4 || !road_data[track]) return;
    if (loaded != track) { road.Mem = road_data[track]; SyncDCache(road.Mem, (char *)road.Mem + 256 * 256 * 2); gsKit_texture_upload(gs, &road); loaded = track; }
    for (k = 2; k < n; k++)
        gsKit_prim_triangle_texture_3d(gs, &road, SX(p[0][0]), SY(p[0][1]), 1, p[0][2], p[0][3],
                                       SX(p[k-1][0]), SY(p[k-1][1]), 1, p[k-1][2], p[k-1][3],
                                       SX(p[k][0]), SY(p[k][1]), 1, p[k][2], p[k][3], white);
}

/* INTRO.BIN: 36 sectors a frame, read as shown (the songs are already in RAM, the drive is free) */
void gfx_intro(int frame)
{
    static GSTEXTURE tex;
    static uint8_t buf[36 * 2048] __attribute__((aligned(128)));
    static sceCdlFILE f;
    static int found, shown = -1;
    sceCdRMode mode = { 0, SCECdSpinNom, SCECdSecS2048, 0 };
    if (!found) {
        if (!sceCdSearchFile(&f, "\\INTRO.BIN;1")) return;
        tex.Width = 256; tex.Height = 144; tex.PSM = GS_PSM_CT16; tex.Filter = GS_FILTER_LINEAR; tex.Mem = (void *)buf;
        tex.Vram = gsKit_vram_alloc(gs, gsKit_texture_size(256, 144, GS_PSM_CT16), GSKIT_ALLOC_USERBUFFER);
        gsKit_setup_tbw(&tex);
        found = 1;
    }
    if (frame != shown) {
        if (!(sceCdRead(f.lsn + frame * 36, 36, buf, &mode) && !sceCdSync(0))) return;
        SyncDCache(buf, buf + sizeof buf); shown = frame;
    }
    gsKit_texture_upload(gs, &tex);       /* every picture: the VRAM block is ours alone */
    gsKit_prim_sprite_texture(gs, &tex, 0, SY(30 * PIXEL_K), 0, 0, gs->Width, SY(210 * PIXEL_K), 256, 144, 1,
                              GS_SETREG_RGBAQ(0x80, 0x80, 0x80, 0x80, 0));
}

/* ------------------------------------------------------------------ audio */
#include "../comum/adpcm.h"
static const char *FILES[8] = { "MENU", "DUNAS", "MATA", "CANION", "CIDADE", "APOCAL", "MOTOR", "INTRO" };
static int16_t *data[8];
static unsigned len[8];
static int trk = -1, music_vol = 8, eng_rate, eng_on;
static unsigned eng_pos;
static Adp adp;

void snd_track(int t) { if (t != trk) { trk = t; adp_reset(&adp); } }
void snd_options(int st, int sfx, int mus) { (void)st; (void)sfx; music_vol = mus; }
void snd_engine(int rate, int boosting, int on) { eng_rate = rate + (boosting ? 24 : 0); eng_on = on; }

static void load_skies(void)
{
    sceCdRMode mode = { 0, SCECdSpinNom, SCECdSecS2048, 0 };
    int i;
    for (i = 0; i < 5; i++) {
        char path[24]; sceCdlFILE f;
        sprintf(path, "\\SKY%d.TEX;1", i);
        if (!sceCdSearchFile(&f, path)) continue;
        sky_data[i] = memalign(128, f.size);
        if (!(sceCdRead(f.lsn, f.size / 2048, sky_data[i], &mode) && !sceCdSync(0) && sceCdGetError() == SCECdErNO)) { free(sky_data[i]); sky_data[i] = NULL; }
        printf("sky %d: %s\n", i, sky_data[i] ? "ok" : "fail");
    }
    sky.Width = 1024; sky.Height = 256; sky.PSM = GS_PSM_CT16; sky.Filter = GS_FILTER_LINEAR;
    sky.Vram = gsKit_vram_alloc(gs, gsKit_texture_size(1024, 256, GS_PSM_CT16), GSKIT_ALLOC_USERBUFFER);
    gsKit_setup_tbw(&sky);
}

static void load_roads(void)
{
    sceCdRMode mode = { 0, SCECdSpinNom, SCECdSecS2048, 0 };
    int i;
    for (i = 0; i < 5; i++) {
        char path[24]; sceCdlFILE f;
        sprintf(path, "\\ROAD%d.TEX;1", i);
        if (!sceCdSearchFile(&f, path)) continue;
        road_data[i] = memalign(128, f.size);
        if (!(sceCdRead(f.lsn, f.size / 2048, road_data[i], &mode) && !sceCdSync(0) && sceCdGetError() == SCECdErNO)) { free(road_data[i]); road_data[i] = NULL; }
        printf("road %d: %s\n", i, road_data[i] ? "ok" : "fail");
    }
    road.Width = 256; road.Height = 256; road.PSM = GS_PSM_CT16; road.Filter = GS_FILTER_LINEAR;
    road.Vram = gsKit_vram_alloc(gs, gsKit_texture_size(256, 256, GS_PSM_CT16), GSKIT_ALLOC_USERBUFFER);
    gsKit_setup_tbw(&road);
    gsKit_set_clamp(gs, GS_CMODE_REPEAT);
}

static void load_audio(void)
{
    sceCdRMode mode = { 0, SCECdSpinNom, SCECdSecS2048, 0 };   /* raw sector reads: fileio takes ~20 s per track */
    int i;
    sceCdInit(SCECdINIT);
    for (i = 0; i < 8; i++) {
        char path[24]; sceCdlFILE f; unsigned n;
        sprintf(path, "\\%s.%s;1", FILES[i], i != 6 ? "ADP" : "RAW");
        if (!sceCdSearchFile(&f, path)) { printf("audio %s: not found\n", path); continue; }
        n = (f.size + 2047) / 2048;
        data[i] = memalign(64, n * 2048);
        if (data[i] && sceCdRead(f.lsn, n, data[i], &mode) && !sceCdSync(0) && sceCdGetError() == SCECdErNO) len[i] = i != 6 ? f.size * 2 : f.size / 2;     /* samples */
        printf("audio %s: %u samples\n", path, len[i]);
    }
}

#define CHUNK 1024                      /* 22050 Hz mono */
static int peak;
static void audio_feed(void)
{
    static int16_t synth[CHUNK * 2], mix[CHUNK] __attribute__((aligned(64)));
    while (audsrv_available() >= (int)sizeof mix) {
        int i;
        audio_render(synth, CHUNK * 2);             /* beeps and drums are made at 44100 Hz */
        for (i = 0; i < CHUNK; i++) {
            int v = synth[i * 2];
            int s = trk == 6 ? 7 : trk;             /* track 6, the intro, is file 7 */
            if (s >= 0 && s < 8 && len[s]) {
                if (adp.pos >= len[s]) adp_reset(&adp);
                v += adp_decode(&adp, ((const uint8_t *)data[s])[adp.pos >> 1] >> ((adp.pos & 1) * 4) & 15) * music_vol / 14;
            }
            if (eng_on && len[6]) {
                v += data[6][eng_pos >> 16] / 3;
                eng_pos += (unsigned)eng_rate << 8;  /* rate 256 = recorded speed */
                while ((eng_pos >> 16) >= len[6]) eng_pos -= len[6] << 16;
            }
            mix[i] = v > 32767 ? 32767 : v < -32768 ? -32768 : v;
        }
        for (i = 0; i < CHUNK; i++) if (abs(mix[i]) > peak) peak = abs(mix[i]);
        audsrv_play_audio((char *)mix, sizeof mix);
    }
}

/* ------------------------------------------------------------------ system */
static char padbuf[256] __attribute__((aligned(64)));
static int pad(void)
{
    struct padButtonStatus s; int r = 0, b, st = padGetState(0, 0);
    if ((st != PAD_STATE_STABLE && st != PAD_STATE_FINDCTP1) || !padRead(0, 0, &s)) return 0;
    b = 0xffff ^ s.btns;
    if (b & PAD_LEFT) r |= BTN_LEFT;
    if (b & PAD_RIGHT) r |= BTN_RIGHT;
    if (b & PAD_UP) r |= BTN_UP;
    if (b & PAD_DOWN) r |= BTN_DOWN;
    if (b & PAD_CROSS) r |= BTN_ACCEL;
    if (b & PAD_SQUARE) r |= BTN_BRAKE;
    if (b & PAD_CIRCLE) r |= BTN_BOOST;
    if (b & PAD_START) r |= BTN_START;
    if (b & PAD_SELECT) r |= BTN_BACK;
    if (b & PAD_TRIANGLE) r |= BTN_CAM;
    return r;
}

int main(void)
{
    struct audsrv_fmt_t fmt = { 22050, 16, 1 };
    unsigned last;
    SifInitRpc(0);
    sbv_patch_enable_lmb();
    SifLoadModule("rom0:SIO2MAN", 0, NULL);
    SifLoadModule("rom0:PADMAN", 0, NULL);
    SifLoadModule("rom0:LIBSD", 0, NULL);
    SifExecModuleBuffer(audsrv_irx, size_audsrv_irx, 0, NULL, NULL);
    gfx_init();
    padInit(0); padPortOpen(0, 0, padbuf);
    load_audio();
    load_skies();
    load_roads();
    audsrv_init(); audsrv_set_format(&fmt); audsrv_set_volume(MAX_VOLUME);
    game_init();
    last = vblanks - 2;
    for (;;) {
        int steps, keys;
        audio_feed();
        if (vblanks - last < 2) continue;           /* 30 Hz on a 60 Hz screen */
        keys = pad();
        for (steps = 0; steps < 4 && vblanks - last >= 2; steps++) { game_update(keys); last += 2; }
        if (steps == 4) last = vblanks;
        game_render();
        audio_feed();
        gsKit_queue_exec(gs);
        gsKit_sync_flip(gs);
        {   /* once every 5 s on the EE console: frames drawn and loudest sample sent */
            static unsigned t0, frames;
            frames++;
            if (vblanks - t0 >= 300) { printf("stat fps=%u peak=%d track=%d\n", frames * 60 / (vblanks - t0), peak, trk); t0 = vblanks; frames = 0; peak = 0; }
        }
    }
    return 0;
}
