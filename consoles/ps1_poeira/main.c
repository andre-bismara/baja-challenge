/* Poeira e Pulo - original PS1 homebrew, same rules as the SNES version. */
#include <stdint.h>
#include <stddef.h>
#include <psxgpu.h>
#include <psxapi.h>
#include <psxpad.h>
#include <psxspu.h>
#include <hwregs_c.h>
#include "assets.h"

enum { TITLE, PLATFORM, RACE, WIN, BOSS };
#define OT_LEN 4
static DISPENV disp[2]; static DRAWENV draw[2];
static uint32_t ot[2][OT_LEN]; static uint8_t prims[2][40000], *next; static int db;
static uint8_t padbuf[2][34];
static int state, px, py, vy, ground, camx, prog, scroll, bx, bdir, hp, inv;
static int ex[3], edir[3], ealive[3], rx[3], ry[3];
static const int estart[3] = {180, 300, 420};
static uint16_t rng = 0x1234;

static void sprt(int x, int y, int u, int v, int size, int clutY, int tpage, int layer)
{
    if (size == 8) {
        SPRT_8 *s = (SPRT_8 *)next; setSprt8(s); setRGB0(s, 128, 128, 128);
        setXY0(s, x, y + 8); setUV0(s, u, v); s->clut = getClut(640, clutY);
        addPrim(&ot[db][layer], s); next += sizeof(*s);
    } else {
        SPRT_16 *s = (SPRT_16 *)next; setSprt16(s); setRGB0(s, 128, 128, 128);
        setXY0(s, x, y + 8); setUV0(s, u, v); s->clut = getClut(640, clutY);
        addPrim(&ot[db][layer], s); next += sizeof(*s);
    }
    (void)tpage;
}
/* object sheet: 16x16 cell n (0 hero, 1 scorpion, 2 car, 3 rock, 4..7 boss quarters) */
static void obj(int x, int y, int n) { sprt(x, y, (n % 8) * 16, (n / 8) * 16, 16, 481, 0, 1); }
static void tpage(int x, int layer)
{
    DR_TPAGE *t = (DR_TPAGE *)next;
    setDrawTPage(t, 0, 0, getTPage(0, 0, x, 0));
    addPrim(&ot[db][layer], t); next += sizeof(*t);
}
static void tiles(const uint8_t *map, int cam, int sc)
{
    int wide = map == MAP_LEVEL;
    for (int ty = -1; ty < (map == MAP_ROAD ? 33 : 29); ty++)
        for (int tx = 0; tx < 33; tx++) {
            int col = (cam >> 3) + tx, row = map == MAP_ROAD ? ((ty + (sc >> 3)) & 31) : (ty < 0 ? 0 : ty > 27 ? 27 : ty);
            int t = wide ? map[(col >= 32 ? 1024 : 0) + row * 32 + (col & 31)]
                         : (tx < 32 ? map[row * 32 + tx] : 0);
            if (wide && col >= 64) t = 0;
            if (t) sprt(tx * 8 - (cam & 7), ty * 8 - (sc & 7), (t % 16) * 8, (t / 16) * 8, 8, 480, 0, 2);
        }
}

static void respawn(void) { px = 16; py = 150 * 16; vy = 0; camx = 0; }
static void boss_reset(void) { px = 16; py = 177 * 16; vy = 0; bx = 200; bdir = -1; inv = 60; hp = 3; }
static void go(int s)
{
    state = s; camx = 0; scroll = 0;
    if (s == PLATFORM) { respawn(); for (int i = 0; i < 3; i++) { ex[i] = estart[i]; edir[i] = 1; ealive[i] = 1; } }
    if (s == RACE) { prog = 0; px = 120; for (int i = 0; i < 3; i++) { rx[i] = 80 + 40 * i; ry[i] = -16 - 80 * i; } }
    if (s == BOSS) boss_reset();
}
static void walk(int pad, int lo, int hi, int step)
{
    if ((pad & PAD_RIGHT) && px < hi) px += step;
    if ((pad & PAD_LEFT) && px > lo) px -= step;
}
static void gravity(int new)
{
    if ((new & (PAD_CROSS | PAD_CIRCLE)) && ground) vy = -84;
    vy += 4; if (vy > 64) vy = 64;
    py += vy; ground = 0;
}

static void platform(int pad, int new)
{
    walk(pad, 3, 494, 2); gravity(new);
    int feet = (py >> 4) + 15;
    if (vy >= 0 && (feet & 7) < 6 && feet < 224 && COLMAP[(feet >> 3) * 64 + ((px + 7) >> 3)]) {
        py = ((feet & ~7) - 15) * 16; vy = 0; ground = 1;
    }
    if (py >= 225 * 16) { respawn(); return; }
    int sy = py >> 4;
    camx = px - 120; if (camx < 0) camx = 0; if (camx > 256) camx = 256;
    for (int i = 0; i < 3; i++) {
        if (!ealive[i]) continue;
        ex[i] += edir[i];
        if (ex[i] - estart[i] == 20 || ex[i] - estart[i] == -20) edir[i] = -edir[i];
        int d = ex[i] - px;
        if (d >= -11 && d < 12 && sy >= 164 && sy < 192) {
            if (vy > 0) { ealive[i] = 0; vy = -56; continue; }
            respawn(); return;
        }
        if (ex[i] - camx >= 0 && ex[i] - camx < 256) obj(ex[i] - camx, 177, 1);
    }
    obj(px - camx, sy, 0);
    if (px >= 484) go(RACE);
}
static void race(int pad)
{
    walk(pad, 68, 176, 3);
    scroll = (scroll - 4) & 255;
    if (++prog >= 1200) { go(BOSS); return; }
    for (int i = 0; i < 3; i++) {
        ry[i] += 3;
        if (ry[i] >= 224) {
            rng = (rng >> 1) ^ ((rng & 1) ? 0xB400 : 0);
            rx[i] = (rng & 127) + 64; ry[i] = -32; continue;
        }
        if (ry[i] < 0) continue;
        int d = rx[i] - px;
        if (d >= -12 && d < 13 && ry[i] >= 166 && ry[i] < 194) {
            prog -= 180; if (prog < 0) prog = 0; ry[i] = -64; continue;
        }
        obj(rx[i], ry[i], 3);
    }
    obj(px, 180, 2);
    obj(232, 200 - (prog >> 3), 0);
}
static void boss(int pad, int new)
{
    if (inv) inv--;
    walk(pad, 3, 238, 2); gravity(new);
    if (py >= 177 * 16) { py = 177 * 16; vy = 0; ground = 1; }
    int sy = py >> 4;
    for (int i = 0; i < 4 - hp; i++) {
        bx += bdir;
        if (bx < 9) bdir = 1;
        if (bx >= 216) bdir = -1;
    }
    int d = px - bx;
    if (d >= -13 && d < 29 && sy >= 146 && !inv) {
        if (vy > 0 && sy < 170) {
            vy = -72; inv = 45;
            if (--hp == 0) { go(WIN); return; }
        } else { boss_reset(); return; }
    }
    if (!(inv & 4))
        for (int q = 0; q < 4; q++) obj(bx + (q & 1) * 16, 160 + (q >> 1) * 16, 4 + q);
    for (int i = 0; i < hp; i++) obj(32 + 32 * i, 80, 3);
    obj(px, sy, 0);
}

static void upload(int x, int y, int w, int h, const void *p)
{
    RECT r = {x, y, w, h}; LoadImage(&r, (const uint32_t *)p); DrawSync(0);
}
static void music_start(void)
{
    SpuInit();
    SpuSetTransferMode(SPU_TRANSFER_BY_DMA);
    SpuSetTransferStartAddr(0x1010);
    SpuWrite((const uint32_t *)MUSIC, sizeof(MUSIC));
    SpuIsTransferCompleted(SPU_TRANSFER_WAIT);
    SPU_CH_VOL_L(0) = 0x2800; SPU_CH_VOL_R(0) = 0x2800;
    SPU_CH_FREQ(0) = getSPUSampleRate(8000);
    SPU_CH_ADDR(0) = getSPUAddr(0x1010);
    SPU_CH_LOOP_ADDR(0) = getSPUAddr(0x1010);
    SPU_CH_ADSR1(0) = 0x00ff; SPU_CH_ADSR2(0) = 0x0000;
    SpuSetKey(1, 1);
}

int main(void)
{
    ResetGraph(0);
    for (int i = 0; i < 2; i++) {
        SetDefDrawEnv(&draw[i], 0, i * 256, 256, 240);
        SetDefDispEnv(&disp[i], 0, (i ^ 1) * 256, 256, 240);
        setRGB0(&draw[i], 110, 180, 240); draw[i].isbg = 1;
    }
    upload(320, 0, 32, 64, BG_TEX); upload(384, 0, 32, 64, OB_TEX);
    upload(640, 480, 16, 1, BG_CLUT); upload(640, 481, 16, 1, OB_CLUT);
    music_start();
    InitPAD(padbuf[0], 34, padbuf[1], 34); StartPAD(); ChangeClearPAD(0);
    SetDispMask(1);
    int prev = 0;
    for (;;) {
        PADTYPE *p = (PADTYPE *)padbuf[0];
        int pad = (p->stat == 0 && (p->type == 4 || p->type == 5 || p->type == 7)) ? (~p->btn & 0xffff) : 0;
        int new = pad & ~prev; prev = pad;
        ClearOTagR(ot[db], OT_LEN); next = prims[db];
        /* reverse order table: higher index is drawn first; tpage is added last so it runs first */
        if (state == TITLE) { if (new & PAD_START) go(PLATFORM); }
        else if (state == WIN) { if (new & PAD_START) go(TITLE); }
        else if (state == PLATFORM) platform(pad, new);
        else if (state == RACE) race(pad);
        else boss(pad, new);
        tpage(384, 1);
        tiles(state == TITLE ? MAP_TITLE : state == PLATFORM ? MAP_LEVEL : state == RACE ? MAP_ROAD
              : state == WIN ? MAP_WIN : MAP_ARENA, camx, scroll);
        tpage(320, 2);
        DrawSync(0); VSync(0);
        PutDispEnv(&disp[db]); PutDrawEnv(&draw[db]);
        DrawOTag(&ot[db][OT_LEN - 1]);
        db ^= 1;
    }
}
