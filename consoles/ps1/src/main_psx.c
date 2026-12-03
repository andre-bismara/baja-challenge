/* BAJA CHALLENGE - PlayStation layer (PSn00bSDK). */
#include <stdint.h>
#include <stddef.h>
#include <psxgpu.h>
#include <psxapi.h>
#include <psxetc.h>
#include <psxpad.h>
#include <psxspu.h>
#include <psxcd.h>
#include <hwregs_c.h>
#include "platform.h"
#include "motor.h"      /* engine recording as SPU ADPCM, made by gen_dados.py */
#include "faixas.h"     /* length of each music track on the CD */

#define PRIM_BYTES (128 * 1024)

typedef struct {
    DISPENV disp; DRAWENV draw;
    uint32_t ot[1];
    uint32_t prim[PRIM_BYTES / 4];
} Buffer;

static Buffer  buf[2];
static int     cur;
static uint8_t *next;
static void    *tail;      /* primitives are chained in submission order */
static uint8_t padbuf[2][34];

static void *alloc_prim(int size)
{
    uint8_t *p = next;
    if (p + size > (uint8_t *)buf[cur].prim + PRIM_BYTES) return NULL;
    next += size;
    return p;
}

static void link_prim(void *p) { addPrim(tail, p); tail = p; }

void gfx_rect(int x, int y, int w, int h, int r, int g, int b)
{
    TILE *t = (TILE *)alloc_prim(sizeof(TILE));
    if (!t) return;
    setTile(t); setXY0(t, x, y); setWH(t, w, h); setRGB0(t, r, g, b);
    link_prim(t);
}

/* A convex polygon is sent as a fan of quads (and one final triangle). */
void gfx_poly(const Point *p, int n, int r, int g, int b)
{
    int i = 1;
    while (i + 2 < n) {
        POLY_F4 *q = (POLY_F4 *)alloc_prim(sizeof(POLY_F4));
        if (!q) return;
        setPolyF4(q); setRGB0(q, r, g, b);
        /* GPU quad order is Z-shaped: 0, 1, 3, 2 around the outline */
        setXY4(q, p[0].x, p[0].y, p[i].x, p[i].y,
                  p[i + 2].x, p[i + 2].y, p[i + 1].x, p[i + 1].y);
        link_prim(q);
        i += 2;
    }
    if (i + 1 < n) {
        POLY_F3 *t = (POLY_F3 *)alloc_prim(sizeof(POLY_F3));
        if (!t) return;
        setPolyF3(t); setRGB0(t, r, g, b);
        setXY3(t, p[0].x, p[0].y, p[i].x, p[i].y, p[i + 1].x, p[i + 1].y);
        link_prim(t);
    }
}

/* ------------------------------------------------------------------ audio */
#define ENGINE_ADDR 0x1010
#define BEEP_ADDR   0x1020
static int beepLeft, drumLeft;
static int optStereo = 1, optSfx = 8, optMusic = 8, sfxPan;

/* sets both channels of a voice, applying effect volume and (in stereo) panning */
static void voice_vol(int ch, int vol, int pan)
{
    int l = vol * optSfx / 10, r = l;
    if (!optStereo) pan = 0;
    if (pan > 0) l = l * (256 - (pan > 220 ? 220 : pan)) / 256;
    else r = r * (256 + (pan < -220 ? -220 : pan)) / 256;
    SPU_CH_VOL_L(ch) = l; SPU_CH_VOL_R(ch) = r;
}

void snd_pan(int pan) { sfxPan = pan; }

/* The CD controller mixes the music: in mono both disc channels feed both speakers. */
void snd_options(int stereo, int sfx, int music)
{
    CdlATV mix;
    optStereo = stereo; optSfx = sfx; optMusic = music;
    mix.val0 = mix.val2 = stereo ? 0x80 : 0x40;     /* L->L, R->R */
    mix.val1 = mix.val3 = stereo ? 0 : 0x40;        /* L->R, R->L */
    CdMix(&mix);
    SPU_CD_VOL_L = SPU_CD_VOL_R = 0x3000 * music / 8;
}

/* two single-block looping ADPCM waves: saw (noise source), then square (beep) */
static const uint32_t WAVES[16] = {
    0xBAA90702, 0xFEEDDCCB, 0x3221100F, 0x76655443,
    0x77770702, 0x77777777, 0x99999977, 0x99999999,
};
#define MOTOR_ADDR 0x2000

static void voice_start(int ch, int addr, int pitch, int vol)
{
    SPU_CH_VOL_L(ch) = vol; SPU_CH_VOL_R(ch) = vol;
    SPU_CH_FREQ(ch) = pitch;
    SPU_CH_ADDR(ch) = getSPUAddr(addr);
    SPU_CH_LOOP_ADDR(ch) = getSPUAddr(addr);
    SPU_CH_ADSR1(ch) = 0x00ff;
    SPU_CH_ADSR2(ch) = 0x0000;
    SpuSetKey(1, 1 << ch);
}

static void audio_init(void)
{
    SpuInit();
    SpuSetTransferMode(SPU_TRANSFER_BY_DMA);
    SpuSetTransferStartAddr(ENGINE_ADDR);
    SpuWrite(WAVES, sizeof(WAVES));
    SpuIsTransferCompleted(SPU_TRANSFER_WAIT);
    /* voice 0 plays the engine recording; its loop points are in the ADPCM data */
    SpuSetTransferStartAddr(MOTOR_ADDR);
    SpuWrite((const uint32_t *)MOTOR_ADPCM, sizeof(MOTOR_ADPCM));
    SpuIsTransferCompleted(SPU_TRANSFER_WAIT);
    voice_start(0, MOTOR_ADDR, 0x800, 0);
    /* let the CD (XA) audio reach the speakers */
    SPU_CD_VOL_L = 0x3000; SPU_CD_VOL_R = 0x3000;
    SPU_CTRL |= 0x0001;
    SPU_NOISE_MODE1 = 1 << 4; SPU_NOISE_MODE2 = 0;     /* voice 4 = noise (drums) */
}

/* rate 256 = recorded speed; the sample is stored at 22050 Hz (SPU pitch 0x800) */
void snd_engine(int rate, int boosting, int on)
{
    if (boosting) rate += 24;
    SPU_CH_FREQ(0) = rate * 0x800 / 256;
    voice_vol(0, on ? 0x1c00 : 0, 0);
}

void snd_beep(int high)
{
    voice_start(1, BEEP_ADDR, high ? 2290 : 860, 0);
    voice_vol(1, 0x1000, 0);
    beepLeft = high ? 4 : 2;
}

static void drum(int clock, int vol, int len)
{
    SpuSetKey(0, 1 << 4);
    SPU_CTRL = (SPU_CTRL & ~0x3f00) | (clock << 8);
    voice_start(4, ENGINE_ADDR, 0x1000, 0);
    voice_vol(4, vol, sfxPan);
    sfxPan = 0;
    drumLeft = len;
}
void snd_drum(int k)
{
    if (k == 1) drum(0x18, 0x2000, 3);
    else if (k == 2) drum(0x30, 0x1400, 2);
    else drum(0x24, 0x0800, 2);
}
void snd_hit(void) { drum(0x1c, 0x3000, 7); }

/* ------------------------------------------------------------------ music
   The six songs are CD-XA ADPCM streams in MUSICA.XA (file 1, channels 0..5, interleaved in 8 slots,
   single speed), made by gen_xa.py. They all start at the first sector of the file. */
static int musicWanted = -1, musicLoaded = -1, musicFrames;
static CdlLOC xaPos;
static int xaOk;

static void xa_find(void)
{
    CdlFILE f;
    xaOk = CdSearchFile(&f, "\\MUSICA.XA;1") != 0;
    if (xaOk) xaPos = f.pos;
}

void snd_track(int t)
{
    CdlFILTER fl;
    if (t == musicWanted) return;
    musicWanted = t;
    if (t < 0) { CdControlB(CdlPause, 0, 0); return; }
    if (!xaOk) return;
    musicLoaded = t;
    musicFrames = 0;
    fl.file = 1; fl.chan = (uint8_t)t; fl.pad = 0;
    {   /* set here: CdSearchFile reads the directory with its own drive mode */
        uint8_t mode = CdlModeRT | CdlModeSF;
        CdControlB(CdlSetmode, &mode, 0);
    }
    CdControlB(CdlSetfilter, &fl, 0);
    CdControlB(CdlReadS, &xaPos, 0);     /* streams the song; the game never reads data sectors */
}

/* Called at 30 Hz: starts the song again when it reaches its end. */
static void music_tick(void)
{
    if (musicWanted >= 0 && ++musicFrames >= TRACK_FRAMES[musicWanted]) {
        int t = musicWanted;
        musicLoaded = -1; musicWanted = -1;
        snd_track(t);
    }
}

static int read_buttons(void)
{
    const PADTYPE *pad = (const PADTYPE *)padbuf[0];
    int b = 0;
    uint16_t k;
    if (pad->stat != 0) return 0;
    k = ~pad->btn;
    if (k & PAD_LEFT) b |= BTN_LEFT;
    if (k & PAD_RIGHT) b |= BTN_RIGHT;
    if (k & PAD_UP) b |= BTN_UP;
    if (k & PAD_DOWN) b |= BTN_DOWN;
    if (k & PAD_CROSS) b |= BTN_ACCEL;
    if (k & PAD_SQUARE) b |= BTN_BRAKE;
    if (k & (PAD_CIRCLE | PAD_R1)) b |= BTN_BOOST;
    if (k & PAD_TRIANGLE) b |= BTN_CAM;
    if (k & PAD_START) b |= BTN_START;
    if (k & PAD_SELECT) b |= BTN_BACK;
    if (pad->type == PAD_ID_ANALOG || pad->type == PAD_ID_ANALOG_STICK) {
        if (pad->ls_x < 64) b |= BTN_LEFT;
        if (pad->ls_x > 192) b |= BTN_RIGHT;
    }
    return b;
}

int main(void)
{
    int i, last;
    ResetGraph(0);
    SetVideoMode(MODE_NTSC);
    for (i = 0; i < 2; i++) {
        SetDefDrawEnv(&buf[i].draw, 0, i * SCREEN_H, SCREEN_W, SCREEN_H);
        SetDefDispEnv(&buf[i].disp, 0, (i ^ 1) * SCREEN_H, SCREEN_W, SCREEN_H);
        setRGB0(&buf[i].draw, 0, 0, 0);
        buf[i].draw.isbg = 1;
        buf[i].draw.dtd = 1;
    }
    audio_init();
    CdInit();
    {
        uint8_t mode = CdlModeRT | CdlModeSF;     /* XA-ADPCM to the speakers, filtered by file/channel, 1x */
        CdControl(CdlSetmode, &mode, 0);
        CdSync(0, 0);
        xa_find();
    }
    InitPAD(padbuf[0], 34, padbuf[1], 34);
    padbuf[0][0] = padbuf[1][0] = 0xff;
    StartPAD();
    ChangeClearPAD(0);
    game_init();
    SetDispMask(1);
    last = VSync(-1);

    for (;;) {
        int now = VSync(-1), steps = (now - last) / 2;
        if (steps < 1) steps = 1;
        if (steps > 4) { steps = 4; last = now; } else last += steps * 2;
        while (steps--) {
            game_update(read_buttons());
            if (beepLeft && !--beepLeft) SpuSetKey(0, 1 << 1);
            if (drumLeft && !--drumLeft) SpuSetKey(0, 1 << 4);
            music_tick();
        }
        next = (uint8_t *)buf[cur].prim;
        ClearOTagR(buf[cur].ot, 1);
        tail = &buf[cur].ot[0];
        game_render();

        DrawSync(0);
        while (VSync(-1) - now < 2) VSync(0);   /* cap at 30 fps */
        PutDispEnv(&buf[cur].disp);
        DrawOTagEnv(&buf[cur].ot[0], &buf[cur].draw);
        cur ^= 1;
    }
    return 0;
}
