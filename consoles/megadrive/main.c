/* BAJA CHALLENGE - Mega Drive. Pseudo-3D road using per-line scrolling and palette cycling;
   cars are sprites; the recorded music and engine are played by the Z80 on the
   YM2612 DAC (see z80.s); beeps and effects use the PSG. */
typedef unsigned char u8;
typedef unsigned short u16;
typedef short s16;
typedef unsigned long u32;
typedef long s32;
#include "assets.h"

#define DATA       (*(volatile u16 *)0xC00000)
#define CTRL       (*(volatile u16 *)0xC00004)
#define CTRL32     (*(volatile u32 *)0xC00004)
#define PSG        (*(volatile u8 *)0xC00011)
#define PAD_DATA   (*(volatile u8 *)0xA10003)
#define PAD_CTRL   (*(volatile u8 *)0xA10009)

#define PLANE_A 0xC000
#define PLANE_B 0xE000
#define SPRITES 0xF800
#define HSCROLL 0xFC00

#define SECTIONS 24
#define LAPS 3
#define RIVALS 3
#define SECTION_LEN 16384L

enum { UP = 1, DOWN = 2, LEFT = 4, RIGHT = 8, BTN_B = 16, BTN_C = 32, BTN_A = 64, START = 128 };
enum { ST_SPLASH, ST_TITLE, ST_COUNT, ST_RACE, ST_PAUSE, ST_FINISH };

/* Four camera views, cycled with UP / DOWN during a race: 0 behind, 1 behind and closer
   (rivals and scenery appear larger and sooner), 2 inside the car (car hidden, dashboard of
   text sprites with a wheel that turns), 3 track only (car hidden). The values below glide
   to their targets a little every frame, so the camera never cuts. */
enum { CAM_REAR, CAM_NEAR, CAM_INSIDE, CAM_TRACK, CAM_COUNT };
static int cam_view, cam_zoom, cam_drop, dash_up, splash_t, steer_vis;

volatile u16 vblanks;

static u16 text[11][40];                  /* upper half of plane A */
static u16 sprites[80 * 4];
static s16 road_scroll[112];
static int nsprites;

static int state, track, car, timer, frame, pad, hit;
static int speed, px, curve, place, sect, lap_no, air, air_len, frac, offroad;
static int rcar[RIVALS], rspeed[RIVALS];
static u8 cpal[6];                        /* palette line of each car (set_car_pals) */
static s32 ppos, rpos[RIVALS];
static u32 camz;
static int sky_x;
static int frames, secs, mins, race_frames, lap_start, best_lap, finish_frames;
static int beep_left;
static int spin_want = -1, spin_have = -1;
static int spin, safe, spin_dir, rspin[RIVALS], rsafe[RIVALS], rlane[RIVALS];
static int opt_stereo = 1, opt_sfx = 8, opt_music = 8, pause_row, opt_mph;
#define SPIN 80

static const s16 RIVAL_LANE[RIVALS] = { -900, 800, 0 };
static const u8  SKILL[RIVALS] = { 243, 233, 223 };          /* /256: 95%, 91%, 87% */

static int iabs(int v) { return v < 0 ? -v : v; }
static int mul(int a, int b) { s32 r = (s16)a; __asm__("muls.w %1,%0" : "+d"(r) : "d"((s16)b)); return r; }
static u16 divu(u32 a, u16 b) { u32 r = a; __asm__("divu.w %1,%0" : "+d"(r) : "d"(b)); return (u16)r; }
static u16 modu(u32 a, u16 b) { u32 r = a; __asm__("divu.w %1,%0" : "+d"(r) : "d"(b)); return (u16)(r >> 16); }

/* ------------------------------------------------------------------ video */
static void vdp_reg(int r, int v) { CTRL = 0x8000 | (r << 8) | v; }
static void vram_at(u16 a)  { CTRL32 = 0x40000000UL | ((u32)(a & 0x3FFF) << 16) | (a >> 14); }
static void cram_at(u16 i)  { CTRL32 = 0xC0000000UL | ((u32)(i * 2) << 16); }
static void copy(const u16 *src, int words) { while (words--) DATA = *src++; }

/* Six cars, two palette lines: even cars use colours 1..7, odd cars 8..15, so a line holds one of each.
   The player and the three rivals are 4 consecutive cars (mod 6): 2 even + 2 odd, they always fit. */
static void set_car_pals(int c)
{
    int i, k;
    for (i = 0; i < 4; i++) {
        k = c + i; if (k >= 6) k -= 6;
        cpal[k] = 2 + (i >> 1);
        if (k & 1) { cram_at(16 * cpal[k] + 8); copy(CAR_COL + k * 8, 8); }
        else       { cram_at(16 * cpal[k] + 1); copy(CAR_COL + k * 8, 7); }
    }
}

/* Apocalypse track: lightning flashes the sky gradient (CRAM 24..28) at random */
static const u16 FLASH[5] = { 0x0EEE, 0x0EEC, 0x0ECA, 0x0EA8, 0x0E86 };
static u32 rnd = 0x1234567;
static int bolt;
static void lightning(void)
{
    rnd ^= rnd << 13; rnd ^= rnd >> 17; rnd ^= rnd << 5;
    if (bolt > 0) bolt--;
    else if ((rnd & 0x1FF) == 0) bolt = 7;
    cram_at(24);
    if (bolt > 0 && bolt != 4 && bolt != 2) copy(FLASH, 5);
    else copy(SKY_PAL + track * 16 + 8, 5);
}

static void load_track_colours(void)
{
    int y;
    cram_at(16); copy(SKY_PAL + track * 16, 16);
    for (y = 0; y < 14; y++) { vram_at(PLANE_B + y * 128); copy(SKY_MAP + (track * 14 + y) * 64, 64); }
}

static void animate_road(void)
{
    if (track == 4) lightning();
    const u16 *c = ROAD_COL + track * 7;
    int off = (camz >> 9) & 3, p, kind;
    cram_at(1);
    for (kind = 0; kind < 3; kind++)                 /* ground, road, edge */
        for (p = 0; p < 4; p++)
            DATA = c[kind * 2 + (((p + off) & 3) < 2 ? 0 : 1)];
    DATA = c[6];
}

static void video_init(void)
{
    static const u8 regs[19] = { 0x04, 0x34, PLANE_A >> 10, 0xB000 >> 10, PLANE_B >> 13, SPRITES >> 9, 0, 0,
                                 0, 0, 0xFF, 0x03, 0x81, HSCROLL >> 10, 0, 0x02, 0x01, 0, 0 };
    int i, y, x;
    (void)CTRL;
    for (i = 0; i < 19; i++) vdp_reg(i, regs[i]);
    vram_at(0);
    for (i = 0; i < 0x8000; i++) DATA = 0;
    CTRL32 = 0x40000010UL; DATA = 0; DATA = 0;       /* vertical scroll = 0 */
    cram_at(0);
    for (i = 0; i < 64; i++) DATA = 0;
    vram_at(0); copy(TILES, 1536 * 16);                 /* first tile block */
    vram_at(0xD000); copy(TILES + 1664 * 16, (TILE_COUNT - 1664) * 16);   /* second block (new cars and props) */
    for (y = 0; y < 14; y++) {
        vram_at(PLANE_A + (y + 14) * 128);
        for (x = 0; x < 64; x++) DATA = ROAD_MAP[y * 64 + x];
    }
}

static void sprite(int x, int y, int size, u16 attr)
{
    u16 *s;
    if (nsprites >= 80 || x <= -32 || x >= 320) return;
    s = sprites + nsprites * 4;
    s[0] = y + 128;
    s[1] = (((size - 1) << 2 | (size - 1)) << 8) | (nsprites + 1);
    s[2] = attr | 0x8000;
    s[3] = x + 128;
    nsprites++;
}

/* text on the sky (plane A) */
static void print(int col, int row, const char *s, int yellow)
{
    for (; *s && col < 40; s++, col++)
        text[row][col] = 0x8000 | 0x2000 | ((yellow ? FONT_Y : FONT_W) + *s - 32);
}
static void center(int row, const char *s, int yellow)
{
    int n = 0; while (s[n]) n++;
    print((40 - n) / 2, row, s, yellow);
}
/* text over the road (sprites) */
static void sprint(int x, int y, const char *s, int yellow)
{
    for (; *s; s++, x += 7)
        if (*s != ' ') sprite(x, y, 1, 0x2000 | ((yellow ? FONT_Y : FONT_W) + *s - 32));
}

static char *put_num(char *d, int v, int digits)
{
    char t[6]; int n = 0;
    do { t[n++] = '0' + modu(v, 10); v = divu(v, 10); } while (v);
    while (n < digits) t[n++] = '0';
    while (n) *d++ = t[--n];
    *d = 0; return d;
}
static char *put_str(char *d, const char *s) { while (*s) *d++ = *s++; *d = 0; return d; }
static void put_time(char *d, int f)         /* f = frames at 60 Hz */
{
    int s = divu(f, 60), cs = divu(mul(modu(f, 60), 5), 3);
    d = put_num(d, divu(s, 60), 1); d = put_str(d, ":");
    d = put_num(d, modu(s, 60), 2); d = put_str(d, ".");
    put_num(d, cs, 2);
}

/* ------------------------------------------------------------------ input and sound */
static int read_pad(void)
{
    int hi, lo, b;
    PAD_DATA = 0x40; __asm__ volatile("nop;nop;nop;nop"); hi = PAD_DATA;
    PAD_DATA = 0x00; __asm__ volatile("nop;nop;nop;nop"); lo = PAD_DATA;
    PAD_DATA = 0x40;
    hi = ~hi; lo = ~lo;
    b = hi & 0x3F;                          /* up down left right B C */
    if (lo & 0x10) b |= BTN_A;
    if (lo & 0x20) b |= START;
    return b;
}

static void psg_tone(int ch, int period, int vol)    /* vol 0 (off) .. 15 (loud) */
{
    if (!period) vol = 0;
    if (period > 1023) period = 1023;
    PSG = 0x80 | (ch << 5) | (period & 15);
    PSG = (period >> 4) & 63;
    vol -= (8 - opt_sfx) + (opt_sfx ? 0 : 15);          /* 2 dB steps */
    PSG = 0x90 | (ch << 5) | (15 - (vol < 0 ? 0 : vol > 15 ? 15 : vol));
}

static void beep(int high) { psg_tone(0, high ? 127 : 320, 13); beep_left = high ? 14 : 8; }

static int drum_left, drum_vol;

static void noise(int mode, int vol, int len) { PSG = 0xE0 | mode; drum_vol = vol; drum_left = len; }

/* The Z80 shares its RAM with us only while we hold its bus. */
#define Z80_RAM    ((volatile u8 *)0xA00000)
#define Z80_BUSREQ (*(volatile u16 *)0xA11100)
#define Z80_RESET  (*(volatile u16 *)0xA11200)
#define Z80_VARS   0x0E00                   /* same addresses as in z80.s */

static void z80_hold(void)    { Z80_BUSREQ = 0x100; while (Z80_BUSREQ & 0x100) { } }
static void z80_release(void) { Z80_BUSREQ = 0; }

/* sample -> sample * volume / 8, around the middle value 64 */
static void volume_tables(void)
{
    int i;
    z80_hold();
    for (i = 0; i < 256; i++) {
        int d = (i & 127) - 64;
        int m = 64 + (mul(d, opt_music) >> 3), e = 64 + (mul(d, opt_sfx) >> 3);
        Z80_RAM[0x0C00 + i] = m < 1 ? 1 : m > 126 ? 126 : m;
        Z80_RAM[0x0D00 + i] = e < 1 ? 1 : e > 126 ? 126 : e;
    }
    z80_release();
}

static void crash_sound(int side)          /* side: -1 left, 1 right */
{
    if (!opt_sfx) return;
    z80_hold();
    Z80_RAM[Z80_VARS + 8] = !opt_stereo ? 0xC0 : side < 0 ? 0x80 : 0x40;
    z80_release();
}

/* loads the driver and the engine loop into the Z80 and starts it */
static void sound_init(void)
{
    int i;
    Z80_RESET = 0x100;
    z80_hold();
    for (i = 0; i < (int)sizeof Z80_DRIVER; i++) Z80_RAM[i] = Z80_DRIVER[i];
    for (i = 0; i < 10; i++) Z80_RAM[Z80_VARS + i] = 0;
    for (i = 0; i < 4096; i++) Z80_RAM[0x1000 + i] = ENGINE_LOOP[i];
    z80_release();
    volume_tables();
    z80_hold();
    Z80_RESET = 0;
    for (i = 0; i < 100; i++) __asm__ volatile("nop");
    z80_release();
    Z80_RESET = 0x100;
}

/* ---- music: the six songs as notes (SEQS), on YM2612 channels 2 (bass), 3 (lead) and 4 (chord); drums on the PSG noise.
   The Z80 shares the chip: writes are done holding its bus, never between one of its address/data pairs. */
#define YM(i) (*(volatile u8 *)(0xA04000 + (i)))
static void ym(int part, int reg, int val)
{
    for (;;) {
        z80_hold();
        if (!Z80_RAM[Z80_VARS + 9]) break;
        z80_release();
    }
    while (YM(0) & 0x80) { }
    YM(part * 2) = reg; __asm__ volatile("nop;nop;nop;nop");
    while (YM(0) & 0x80) { }
    YM(part * 2 + 1) = val;
    z80_release();
}
static const u8 VPART[3] = { 0, 0, 1 }, VCH[3] = { 1, 2, 0 }, VKEY[3] = { 1, 2, 4 };
static const u8 VTL[3] = { 18, 24, 34 };
static const u16 FNUM[12] = { 644, 682, 723, 766, 811, 859, 910, 965, 1022, 1083, 1147, 1215 };
static void fm_init(void)
{
    /* per operator (1,3,2,4): multiple, level, attack, decay, sustain rate, sustain/release */
    static const u8 P[3][6] = { { 1, 30, 31, 10, 3, 0x27 }, { 2, 34, 28, 8, 4, 0x36 }, { 1, 40, 20, 6, 3, 0x36 } };
    int v, op;
    ym(0, 0x28, 0x01); ym(0, 0x28, 0x02); ym(0, 0x28, 0x04);
    for (v = 0; v < 3; v++) {
        int p = VPART[v], c = VCH[v];
        for (op = 0; op < 4; op++) {
            int r = op * 4 + c, car = op >= 2;
            ym(p, 0x30 + r, car ? 1 : P[v][0]); ym(p, 0x40 + r, car ? VTL[v] : P[v][1]);
            ym(p, 0x50 + r, P[v][2]); ym(p, 0x60 + r, P[v][3]); ym(p, 0x70 + r, P[v][4]); ym(p, 0x80 + r, P[v][5]); ym(p, 0x90 + r, 0);
        }
        ym(p, 0xB0 + c, 0x24); ym(p, 0xB4 + c, 0xC0);
    }
}
static int seq_song = -1, seq_pos, seq_clk, seq_vol = -1;
static u16 seq_last;
static void music_off(void) { ym(0, 0x28, 0x01); ym(0, 0x28, 0x02); ym(0, 0x28, 0x04); }
static void sequencer(int want)
{
    const u8 *s;
    int v, el = (u16)(vblanks - seq_last);
    seq_last = vblanks;
    if (want != seq_song) { seq_song = want; seq_pos = 0; seq_clk = 0; el = 0; music_off(); }
    if (opt_music != seq_vol) {
        seq_vol = opt_music;
        for (v = 0; v < 3; v++) for (el = 2; el < 4; el++) ym(VPART[v], 0x40 + el * 4 + VCH[v], opt_music ? VTL[v] + (10 - opt_music) * 4 : 127);
        el = 1;
    }
    seq_clk += (el > 8 ? 8 : el) << 8;
    if (seq_clk < SEQS[want].tempo) return;
    seq_clk -= SEQS[want].tempo;
    s = (const u8 *)(SEQS[want].at + ((u32)seq_pos << 2));
    for (v = 0; v < 3; v++) {
        int n = s[v], oct, semi;
        if (!n) continue;
        ym(0, 0x28, VKEY[v]);
        if (n == 255) continue;
        oct = divu(n, 12); semi = modu(n, 12);
        ym(VPART[v], 0xA4 + VCH[v], ((oct - 1) << 3) | (FNUM[semi] >> 8));
        ym(VPART[v], 0xA0 + VCH[v], FNUM[semi] & 255);
        ym(0, 0x28, 0xF0 | VKEY[v]);
    }
    if (s[3] && opt_music && !drum_left && state != ST_PAUSE) noise(s[3] == 1 ? 6 : 4, s[3] == 1 ? 11 : 9, s[3] == 1 ? 5 : 3);
    if (++seq_pos >= SEQS[want].steps) seq_pos = 0;
}

static void intro(void);
static void sound(void)
{
    /* menu song on the title screen, one song for each track during the race */
    int want = state <= ST_TITLE ? 0 : track + 1;
    int flags = state <= ST_TITLE || state == ST_PAUSE ? 0 : 2;      /* the Z80 only plays the engine now */
    /* engine pitch from the table of the chosen car (speed in steps of 8) */
    int k = speed >> 3, step;
    if (k > 63) k = 63;
    step = ENGINE_TAB[(car << 6) + k];

    z80_hold();
    Z80_RAM[Z80_VARS + 0] = flags;
    Z80_RAM[Z80_VARS + 1] = step & 255;
    Z80_RAM[Z80_VARS + 2] = step >> 8;
    z80_release();
    sequencer(want);

    /* PSG: countdown beeps and noise effects */
        if (beep_left && !--beep_left) psg_tone(0, 0, 0);
    if (state == ST_PAUSE) drum_left = 0;
    if (drum_left && opt_sfx) { int v = drum_vol - (8 - opt_sfx); drum_left--; PSG = 0xF0 | (15 - (v < 0 ? 0 : v > 15 ? 15 : v)); if (drum_vol > 2) drum_vol -= 2; }
    else PSG = 0xFF;
}

/* ------------------------------------------------------------------ game */
static int glide(int cur, int to)         /* a quarter of the way, at least one step */
{
    int d = to - cur, st = d >> 2;
    if (!st) st = d > 0 ? 1 : d < 0 ? -1 : 0;
    return cur + st;
}

static void title_init(void) { set_car_pals(car); state = ST_TITLE; speed = px = curve = air = spin = safe = 0; load_track_colours(); }

static void start_race(void)
{
    int i;
    spin = safe = 0;
    ppos = 0; speed = px = curve = sect = air = frac = offroad = 0; camz = 0; sky_x = 0;
    place = RIVALS + 1; lap_no = 1;
    frames = secs = mins = race_frames = lap_start = best_lap = 0;
    for (i = 0; i < RIVALS; i++) {
        rpos[i] = 2500 + mul(2200, i); rspeed[i] = 0;
        rcar[i] = car + 1 + i; if (rcar[i] >= 6) rcar[i] -= 6;   /* the next three cars (mod 6) */
        rlane[i] = RIVAL_LANE[i]; rspin[i] = rsafe[i] = 0;
    }
    set_car_pals(car);
    timer = 180; state = ST_COUNT; beep(0);
}

static void advance(void)
{
    int s, target;
    camz += speed;
    ppos += speed;
    s = ppos >> 14;
    if (s != sect) {
        sect = s;
        if (state == ST_RACE && modu(s, SECTIONS) == 0) {
            int lap = race_frames - lap_start;
            lap_start = race_frames;
            if (!best_lap || lap < best_lap) best_lap = lap;
            beep(1);
            if (s >= SECTIONS * LAPS) {
                finish_frames = race_frames; state = ST_FINISH; timer = 0;
            } else lap_no++;
        }
    }
    target = CURVES[mul(track, SECTIONS) + modu(sect, SECTIONS)];
    if (curve < target) curve++;
    if (curve > target) curve--;
    if (speed && !(frame & 1)) sky_x -= curve / 8;
}

/* position inside the current lap */
static s32 in_lap(s32 p) { return ((s32)modu(p >> 14, SECTIONS) << 14) | (p & (SECTION_LEN - 1)); }
static int reach_of(const Obst *o) { return o->kind ? 400 : 300; }

/* index of a tree or rock crossed between positions `before` and `after`, or -1 */
static int crossed(s32 before, s32 after, int x)
{
    s32 a = in_lap(before), moved = after - before;
    int i;
    for (i = 0; i < NOBST[track]; i++) {
        const Obst *o = &OBSTS[track][i];
        s32 d = o->pos - a;
        if (d <= 0 || d > moved) continue;
        if (iabs(x - o->x) < reach_of(o)) return i;
    }
    return -1;
}

/* lane a rival should take to pass whatever is ahead */
static int dodge(s32 at, int want)
{
    s32 a = in_lap(at);
    int i;
    for (i = 0; i < NOBST[track]; i++) {
        const Obst *o = &OBSTS[track][i];
        s32 d = o->pos - a;
        int r = reach_of(o) + 150;
        if (d <= 0 || d > 6000 || iabs(want - o->x) >= r) continue;
        want = o->x > 0 ? o->x - r : o->x + r;
    }
    return want;
}

static void move_rivals(void)
{
    int i;
    for (i = 0; i < RIVALS; i++) {
        int top = mul(CAR_TOP[rcar[i]], SKILL[i]) >> 8;
        int sharp = iabs(CURVES[mul(track, SECTIONS) + modu(rpos[i] >> 14, SECTIONS)]);
        top -= sharp >> 1;                                  /* eases off in bends */
        if (rspeed[i] < top) rspeed[i] += (frame & 1) + 1;
        else if (rspeed[i] > top) rspeed[i]--;
        {
            s32 before = rpos[i];
            int want = dodge(before, RIVAL_LANE[i]), k;
            if (rspin[i]) { if (!--rspin[i]) rsafe[i] = 90; rspeed[i] = 0; continue; }
            if (rsafe[i]) rsafe[i]--;
            if (rlane[i] < want) rlane[i] += want - rlane[i] > 24 ? 24 : want - rlane[i];
            if (rlane[i] > want) rlane[i] -= rlane[i] - want > 24 ? 24 : rlane[i] - want;
            rpos[i] += rspeed[i];
            if (!rsafe[i] && (k = crossed(before, rpos[i], rlane[i])) >= 0) {
                rpos[i] = before; rspeed[i] = 0; rspin[i] = SPIN;
                rlane[i] = OBSTS[track][k].x > 0 ? OBSTS[track][k].x - reach_of(&OBSTS[track][k])
                                                : OBSTS[track][k].x + reach_of(&OBSTS[track][k]);
            }
        }
    }
}

static void jumps(s32 before)
{
    int i;
    s32 lap = ((s32)modu(before >> 14, SECTIONS) << 14) | (before & (SECTION_LEN - 1));
    for (i = 0; i < 3; i++) {
        s32 at = JUMPS[track][i];
        if (at && lap < at && lap + (ppos - before) >= at && speed > 110) {
            air = air_len = speed >> 3;
        }
    }
}

static void drive(void)
{
    int limit, i, drift, steer, most, fast, braking = (pad & BTN_A) != 0, oldx = px;
    s32 before = ppos;
    if (spin) { if (!--spin) safe = 90; speed = 0; offroad = 0; goto ranking; }
    if (safe) safe--;
    steer = CAR_STEER[car] + ((pad & BTN_C) ? 20 : 0) + (braking ? 6 : 0);
    if (speed && !air) {
        if (pad & LEFT) px -= steer;
        if (pad & RIGHT) px += steer;
    }
    /* outward push of the bend: grows with the square of the speed, always weaker
       than the steering and much weaker while braking */
    fast = divu((u32)mul(speed, 256), CAR_TOP[car]);                 /* 0..256 */
    most = mul(steer, mul(fast >> 1, fast >> 1) >> 7) >> 7;
    most = mul(most, braking ? 38 : (pad & BTN_B) ? 92 : 64) >> 7;
    drift = mul(iabs(curve), speed >> 2) >> 7;
    drift = mul(drift, CAR_SLIDE[car]) >> 7;
    if (drift > most) drift = most;
    if (!air && speed) px += curve > 0 ? -drift : drift;
    if (iabs(px) > 2800) px = px < 0 ? -2800 : 2800;
    offroad = !air && iabs(px) > 1536;
    limit = CAR_TOP[car];
    if (offroad) limit = mul(limit, 184) >> 8;              /* off track: 72% */
    if (!air) {
        if (braking) speed -= 5;
        else if (pad & BTN_B) {
            frac += CAR_ACC[car];
            while (frac >= 16) { frac -= 16; if (speed < limit) speed++; }
        } else speed--;
        if (pad & BTN_C) speed -= 2;
        if (speed > limit) speed -= 3;
        if (offroad && speed > 60 && !(frame & 7)) noise(5, 8, 5);
    } else if (--air == 0) { noise(6, 15, 14); speed -= speed >> 4; }
    if (speed < 0) speed = 0;
    /* running into a tree or a rock stops the car and spins it */
    if (!air && !safe && (i = crossed(before, before + speed, px)) >= 0) {
        const Obst *o = &OBSTS[track][i];
        spin_dir = oldx < o->x ? -1 : 1;
        px = o->x + (spin_dir < 0 ? -reach_of(o) - 10 : reach_of(o) + 10);
        speed = 0; spin = SPIN; frac = 0;
        crash_sound(-spin_dir); noise(6, 15, 18);
    }
ranking:
    place = 1;
    for (i = 0; i < RIVALS; i++) {
        s32 d = rpos[i] - ppos;
        int side = px - rlane[i];
        if (d >= 0) place++;
        if (!air && !spin && !rspin[i] && d > 0 && d < 512 && iabs(side) < 520 && speed > rspeed[i]) {   /* collision */
            speed = rspeed[i] - (rspeed[i] >> 2); px += side < 0 ? -140 : 140; rspeed[i] += 12;
            noise(4, 15, 10); crash_sound(side < 0 ? 1 : -1);
        }
    }
}

enum { P_RESUME, P_OUTPUT, P_SFX, P_MUSIC, P_UNIT, P_QUIT, P_ROWS };

static void pause_menu(void)
{
    int d = (hit & RIGHT) ? 1 : (hit & LEFT) ? -1 : 0, ok = hit & (BTN_B | BTN_C), changed = 0;
    if (hit & UP)   { pause_row = pause_row ? pause_row - 1 : P_ROWS - 1; beep(0); }
    if (hit & DOWN) { pause_row = pause_row == P_ROWS - 1 ? 0 : pause_row + 1; beep(0); }
    if (pause_row == P_OUTPUT && (d || ok)) { opt_stereo ^= 1; changed = 1; crash_sound(d < 0 ? -1 : 1); }
    if (pause_row == P_SFX && d && opt_sfx + d >= 0 && opt_sfx + d <= 10) { opt_sfx += d; changed = 1; }
    if (pause_row == P_MUSIC && d && opt_music + d >= 0 && opt_music + d <= 10) { opt_music += d; changed = 1; }
    if (pause_row == P_UNIT && (d || ok)) opt_mph ^= 1;           /* km/h or mph */
    if (changed) { volume_tables(); beep(1); }
    if ((hit & START) || (pause_row == P_RESUME && ok)) state = ST_RACE;
    else if ((hit & BTN_A) || (pause_row == P_QUIT && ok)) title_init();
}

static void update(void)
{
    switch (state) {
    case ST_SPLASH:
        camz += 96; splash_t++;
        if (hit & (START | BTN_B)) { state = ST_TITLE; beep(1); }
        break;
    case ST_TITLE:
        camz += 96;
        if (hit & (LEFT | RIGHT)) {
            track += (hit & RIGHT) ? 1 : 4; if (track >= 5) track -= 5;
            load_track_colours(); beep(1);
        }
        if (hit & (UP | DOWN)) { car += (hit & DOWN) ? 1 : 5; if (car >= 6) car -= 6; set_car_pals(car); beep(1); }
        if (hit & (START | BTN_B)) start_race();
        break;
    case ST_COUNT:
        if (hit & UP)   { cam_view = (cam_view + 1) & 3; beep(0); }
        if (hit & DOWN) { cam_view = (cam_view + 3) & 3; beep(0); }
        if (--timer == 0) { state = ST_RACE; beep(1); }
        else if (timer == 120 || timer == 60) beep(0);
        break;
    case ST_RACE:
        if (hit & START) { state = ST_PAUSE; pause_row = 0; break; }
        if (hit & UP)   { cam_view = (cam_view + 1) & 3; beep(0); }
        if (hit & DOWN) { cam_view = (cam_view + 3) & 3; beep(0); }
        race_frames++;
        { s32 before = ppos; drive(); move_rivals(); advance(); jumps(before); }
        break;
    case ST_PAUSE:
        pause_menu();
        break;
    case ST_FINISH:
        timer++;
        if (speed > 120) speed -= 3;
        px -= px / 16;
        air = 0; spin = 0;
        move_rivals(); advance();
        if (timer > 60 && (hit & START)) title_init();
        break;
    }
}

/* the camera values glide towards the wanted view every frame */
static void glide_camera(void)
{
    int v = state <= ST_TITLE ? CAM_REAR : cam_view;
    cam_zoom = glide(cam_zoom, v == CAM_NEAR ? 14 : 0);
    cam_drop = glide(cam_drop, (v == CAM_INSIDE || v == CAM_TRACK) ? 110 : 0);
    dash_up = glide(dash_up, v == CAM_INSIDE ? 44 : 0);
    steer_vis += (((pad & RIGHT) ? 2 : (pad & LEFT) ? -2 : 0) - steer_vis) >> 1;
    if (steer_vis == 0 && (pad & (LEFT | RIGHT))) steer_vis = (pad & RIGHT) ? 1 : -1;
}

/* ------------------------------------------------------------------ frame */
static int shift_at(int n) { return -(mul(BEND[n], curve) >> 5); }
static int lateral_at(int n) { return -(mul(px >> 4, n) >> 6); }

/* tree or rock sprite, sized by distance */
static void draw_prop(int x, int n, int kind)
{
    static const u8 SIZE[4] = { 4, 3, 2, 1 };
    int k = n >= 56 ? 0 : n >= 34 ? 1 : n >= 15 ? 2 : 3;
    int w = SIZE[k] * 8;
    sprite(x - w / 2, 112 + n - w, SIZE[k], 0x2000 | PROP_TILES[track][kind][k]);
}

/* car sprite: size by distance (n = screen line of the road); two cars per palette */
static void draw_car(int x, int bottom, int n, int c)
{
    static const u8 SIZE[4] = { 4, 3, 2, 1 };
    int k = n >= 62 ? 0 : n >= 40 ? 1 : n >= 18 ? 2 : 3;
    int w = SIZE[k] * 8;
    sprite(x - w / 2, bottom - w, SIZE[k], ((u16)cpal[c] << 13) | CAR_TILES[c][k]);
}

static void scenery(void);
static void build(void)
{
    char buf[32], *d;
    int i, j, x, y;
    for (y = 0; y < 11; y++) for (x = 0; x < 40; x++) text[y][x] = 0;
    nsprites = 0;
    for (i = 0; i < 112; i++) road_scroll[i] = -96 + shift_at(i + 1) + lateral_at(i + 1);

    if (state == ST_SPLASH) {                          /* start screen: cars spinning, one after the other */
        int c = (splash_t >> 8) & 255, k = (splash_t >> 3) & 7;
        while (c >= 6) c -= 6;
        if (!k && !(splash_t & 7)) set_car_pals(c);
        center(1, "B A J A   C H A L L E N G E", 1);
        center(3, "CORRIDA OFF-ROAD", 0);
        if (!k) draw_car(160, 188, 112, c);
        else {                                         /* angles 45..180; the other side is mirrored */
            int mirror = k > 4;
            spin_want = (c << 2) + (mirror ? 8 - k : k) - 1;
            sprite(160 - 16, 188 - 32, 4, ((u16)cpal[c] << 13) | (mirror ? 0x0800 : 0) | SPIN_SLOT);
        }
        if (splash_t & 32) sprint(118, 108, "APERTE START", 1);
        sprint(62, 208, "COPYRIGHT 2026 ANDRE BISMARA", 0);
        return;
    }
    if (state == ST_TITLE) {
        center(1, "B A J A   C H A L L E N G E", 1);
        center(3, "CORRIDA OFF-ROAD", 0);
        d = put_str(buf, "<  "); d = put_str(d, NAMES[track]); put_str(d, "  >");
        center(5, buf, 0);
        center(7, CAR_NAMES[car], 1);
        center(9, CAR_DESC[car], 0);
        if (frame & 32) sprint(118, 108, "APERTE START", 1);
        draw_car(160, 188, 112, car);
        sprint(90, 188, "SETAS: PISTA E CARRO", 0);
        sprint(104, 198, "B: GAS  A: FREIO", 1);
        sprint(108, 208, "C: FREIO DE MAO", 0);
        sprint(66, 218, "CIMA/BAIXO NA CORRIDA: CAMERA", 1);
        return;
    }
    if (state != ST_PAUSE) {
    d = put_str(buf, "VOLTA "); d = put_num(d, lap_no, 1); put_str(d, "/3");
    print(1, 1, buf, 0);
    d = put_str(buf, "POS "); d = put_num(d, place, 1); put_str(d, "/4");
    print(1, 2, buf, 1);
    put_time(buf, state == ST_FINISH ? finish_frames : race_frames);
    print(32, 1, buf, 0);
    if (best_lap) { d = put_str(buf, "MELHOR "); put_time(d, best_lap); print(25, 2, buf, 1); }
    }

    if (state == ST_COUNT) { put_num(buf, divu(timer + 59, 60), 1); center(6, buf, 1); }
    else if (state == ST_RACE && race_frames < 60) center(6, "JA!", 1);
    else if (state == ST_PAUSE) {
        int r;
        center(0, "PAUSA", 0);
        for (r = 0; r < P_ROWS; r++) {
            if (r == P_RESUME) put_str(buf, "CONTINUAR");
            else if (r == P_OUTPUT) { d = put_str(buf, "SAIDA: "); put_str(d, opt_stereo ? "ESTEREO" : "MONO"); }
            else if (r == P_SFX) { d = put_str(buf, "EFEITOS: "); put_num(d, opt_sfx, 1); }
            else if (r == P_MUSIC) { d = put_str(buf, "MUSICA: "); put_num(d, opt_music, 1); }
            else if (r == P_UNIT) { d = put_str(buf, "VELOCIDADE: "); put_str(d, opt_mph ? "MPH" : "KM/H"); }
            else put_str(buf, "MENU PRINCIPAL");
            center(2 + r * 2, buf, r == pause_row);
            if (r == pause_row) print(10, 2 + r * 2, ">", 1);
        }
    }
    else if (state == ST_FINISH) {
        center(4, place == 1 ? "VITORIA!" : "CHEGADA!", 1);
        d = put_str(buf, "POSICAO "); put_num(d, place, 1); center(6, buf, 0);
        if (timer > 60) center(9, "APERTE START", 1);
    }

    if (dash_up < 20) {
        put_num(buf, opt_mph ? mul(speed, 159) >> 9 : speed >> 1, 3);
        sprint(256, 208, buf, 0); sprint(282, 208, opt_mph ? "MPH" : "KMH", 1);
        sprint(8, 208, CAR_NAMES[car], 1);
    }
    if (dash_up) {                                     /* dashboard: speed, rev bar and a wheel that turns */
        int base = 224 - dash_up, n = speed >> 3, i;
        char w[8];
        if (n > 24) n = 24;
        put_num(buf, opt_mph ? mul(speed, 159) >> 9 : speed >> 1, 3);
        sprint(20, base + 6, opt_mph ? "MPH" : "KMH", 1); sprint(48, base + 6, buf, 0);
        sprint(244, base + 6, "RPM", 1);
        for (i = 0; i < 7; i++) w[i] = i < (n >> 2) + (speed ? 1 : 0) ? '=' : '.';
        w[7] = 0;
        sprint(244, base + 16, w, 0);
        for (i = 0; i < 5; i++) w[i] = i == 2 + steer_vis ? '^' : ' ';
        w[5] = 0;
        sprint(144, base + 2, w, 1);                   /* marker on the rim moves with the steering */
        sprint(144, base + 12, "(-O-)", 0);
        sprint(144, base + 22, "(___)", 0);
    }
    if (spin) sprint(132, 96, "BATIDA!", 1);
    else if (state == ST_PAUSE) { }
    else if (offroad) sprint(104, 96, "FORA DA PISTA", 1);
    else if (air) sprint(132, 96, "NO AR!", 1);
    else if (state == ST_RACE && lap_no == LAPS && race_frames - lap_start < 120) sprint(111, 96, "ULTIMA VOLTA", 1);

    /* player first (in front), then rivals from nearest to farthest */
    x = 160 + ((pad & LEFT) ? -3 : (pad & RIGHT) ? 3 : 0);
    y = air ? mul(air, air_len - air) >> 3 : (speed > 60 ? (frame >> 1) & 1 : 0);
    if (spin && cam_drop < 100) {         /* two turns, slowing down */
        int k = divu((u32)mul(spin, spin) << 4, SPIN * SPIN);
        if (spin_dir < 0) k = 16 - k;
        k &= 7;
        if (!k) draw_car(x, 214, 112, car);
        else {                      /* angles 45..180; the other side is mirrored */
            int mirror = k > 4;
            spin_want = (car << 2) + (mirror ? 8 - k : k) - 1;
            sprite(x - 16, 214 - 32, 4, ((u16)cpal[car] << 13) | (mirror ? 0x0800 : 0) | SPIN_SLOT);
        }
    } else if (cam_drop < 100) draw_car(x, 214 - y + cam_drop, 112, car);
    {
        u8 order[RIVALS]; int count = 0;
        for (i = 0; i < RIVALS; i++) {
            s32 dist = rpos[i] - ppos;
            if (dist < 0 || dist > 30000L) continue;
            for (j = count; j > 0 && rpos[order[j - 1]] > rpos[i]; j--) order[j] = order[j - 1];
            order[j] = i; count++;
        }
        for (j = 0; j < count; j++) {
            int r = order[j];
            int z = 74 + (int)((rpos[r] - ppos) >> 4) - cam_zoom;
            int n = LINE_OF_Z[z >> 3];
            x = 160 + shift_at(n) + lateral_at(n) + (mul(rlane[r] >> 4, n) >> 6);
            if (rspin[r] & 8) x += 3;                     /* shakes while stuck */
            draw_car(x, 112 + n, n, rcar[r]);
        }
    }
    scenery();
}

static void scenery(void)
{
    s32 a = in_lap(ppos);
    int i, k, shown = 0, first = 0;
    while (first < NOBST[track] && OBSTS[track][first].pos <= a) first++;
    for (k = 0; k < NOBST[track] && shown < 12; k++) {
        s32 dist;
        i = first + k; if (i >= NOBST[track]) i -= NOBST[track];
        dist = OBSTS[track][i].pos - a;
        if (dist < 0) dist += (s32)SECTIONS << 14;
        if (dist > 30000L) break;
        {
            int n = LINE_OF_Z[(74 + (int)(dist >> 4) - cam_zoom) >> 3];
            int x = 160 + shift_at(n) + lateral_at(n) + (mul(OBSTS[track][i].x >> 4, n) >> 6);
            if (x > -16 && x < 336) { draw_prop(x, n, OBSTS[track][i].kind); shown++; }
        }
    }
}

static void present(void)
{
    int i, y;
    /* the top text rows go first: the beam reaches them first */
    for (y = 0; y < 11; y++) { vram_at(PLANE_A + y * 128); copy(text[y], 40); }
    if (spin_want != spin_have) {                       /* next frame of the spin */
        spin_have = spin_want;
        vram_at(SPIN_SLOT * 32); copy(SPIN_DATA + spin_have * 256, 256);
    }
    animate_road();
    vram_at(SPRITES);
    if (nsprites) {
        sprites[(nsprites - 1) * 4 + 1] &= 0xFF00;      /* end of the sprite list */
        copy(sprites, nsprites * 4);
    } else { DATA = 0; DATA = 0; DATA = 0; DATA = 0; }
    vdp_reg(15, 4);                                     /* plane A scroll of every line */
    vram_at(HSCROLL + 112 * 4);
    for (i = 0; i < 112; i++) DATA = road_scroll[i];
    vram_at(HSCROLL + 2);                               /* plane B: sky */
    for (i = 0; i < 112; i++) DATA = sky_x & 511;
    vdp_reg(15, 2);
}

/* 10 s intro: 50 pictures of 256x144 on plane A, double buffered; the Z80 plays the recorded sound. Start/A skips. */
static void intro(void)
{
    int f, i, x, y, buf = 0, held = read_pad();
    u16 start;
    vdp_reg(1, 0x74);
    __asm__ volatile("move.w #0x2300,%sr");
    z80_hold();
    Z80_RAM[Z80_VARS + 3] = INTRO_SONG[0]; Z80_RAM[Z80_VARS + 4] = INTRO_SONG[1];
    Z80_RAM[Z80_VARS + 5] = INTRO_SONG[2] & 255; Z80_RAM[Z80_VARS + 6] = INTRO_SONG[2] >> 8;
    Z80_RAM[Z80_VARS + 7] = 1; Z80_RAM[Z80_VARS + 0] = 1;
    z80_release();
    vram_at(PLANE_A); for (i = 0; i < 64 * 32; i++) DATA = 0;
    start = vblanks;
    for (f = 0; f < 50; f++) {
        const u16 *d = (const u16 *)(INTRO_VID + (u32)f * (32 + 576 * 32));
        int base = 1 + buf * 576, pad_now;
        vram_at(base * 32); copy(d + 16, 576 * 16);
        while ((u16)(vblanks - start) < (u16)(f * 12)) { }
        { u16 v = vblanks; while (vblanks == v) { } }
        cram_at(0); copy(d, 16);
        for (y = 0, i = base; y < 18; y++) { vram_at(PLANE_A + (y + 5) * 128 + 8); for (x = 0; x < 32; x++) DATA = i++; }
        buf ^= 1;
        pad_now = read_pad();
        if (pad_now & ~held & (START | BTN_A)) break;
        held = pad_now;
    }
    while (f == 50 && (u16)(vblanks - start) < 600) { }
    __asm__ volatile("move.w #0x2700,%sr");
    z80_hold(); Z80_RAM[Z80_VARS + 0] = 0; z80_release();
}

int main(void)
{
    int prev = 0, i;
    PAD_CTRL = 0x40; PAD_DATA = 0x40;
    for (i = 0; i < 4; i++) PSG = 0x9F | (i << 5);
    video_init();
    sound_init();
    intro();
    video_init();
    fm_init();
    title_init();
    state = ST_SPLASH;
    build();
    vdp_reg(1, 0x74);                                   /* display and vblank interrupt on */
    __asm__ volatile("move.w #0x2300,%sr");
    for (;;) {
        u16 v = vblanks;
        while (vblanks == v) { }
        present();
        pad = read_pad(); hit = pad & ~prev; prev = pad;
        frame++;
        update();
        glide_camera();
        sound();
        build();
    }
}
