/* BAJA CHALLENGE - Neo Geo. The road is made of sprite strips moved to follow the bends,
   the sky, cars, trees and rocks are sprites, text uses the fix layer and the music
   and effects are played on the FM channels of the YM2610.
   The game rules are the same as in the Mega Drive version. */
typedef unsigned char u8;
typedef unsigned short u16;
typedef short s16;
typedef unsigned long u32;
typedef long s32;
#include "assets.h"

#define V_ADDR     (*(volatile u16 *)0x3C0000)
#define V_DATA     (*(volatile u16 *)0x3C0002)
#define V_MOD      (*(volatile u16 *)0x3C0004)
#define PALETTE    ((volatile u16 *)0x400000)
#define BACKDROP   (*(volatile u16 *)0x401FFE)
#define P1_PAD     (*(volatile u8 *)0x300000)
#define STATUS_B   (*(volatile u8 *)0x380000)
#define WATCHDOG   (*(volatile u8 *)0x300001)
#define SOUND_CMD  (*(volatile u8 *)0x320000)
#define IRQ_ACK    (*(volatile u16 *)0x3C000C)

#define SECTIONS 24
#define LAPS 3
#define RIVALS 3
#define SECTION_LEN 16384L
#define MAX_OBJ 24
#define SKY_FIRST 1
#define ROAD_FIRST 33

enum { UP = 1, DOWN = 2, LEFT = 4, RIGHT = 8, BTN_GAS = 16, BTN_BRAKE = 32, BTN_HAND = 64, START = 128 };
enum { ST_SPLASH, ST_TITLE, ST_COUNT, ST_RACE, ST_PAUSE, ST_FINISH };

/* Four camera views, cycled with UP / DOWN during a race: 0 behind, 1 behind and closer
   (rivals and scenery appear larger and sooner), 2 inside the car (car hidden, dashboard of
   text with a wheel that turns), 3 track only (car hidden). The values glide to their
   targets a little every frame, so the camera never cuts. */
enum { CAM_REAR, CAM_NEAR, CAM_INSIDE, CAM_TRACK, CAM_COUNT };
static int cam_view, cam_zoom, cam_drop, dash_up, splash_t, steer_vis;

volatile u16 vblanks;

static u16 text[28][40], shown[28][40];
static s16 road_x[112];
typedef struct { s16 x, y; u8 w, pal, flip; u16 tile; } Obj;
static Obj objs[MAX_OBJ];
static int nobj, last_sprite;

static int state, track, car, timer, frame, pad, hit;
static int speed, px, curve, place, sect, lap_no, air, air_len, frac, offroad;
static int rcar[RIVALS], rspeed[RIVALS];
static s32 ppos, rpos[RIVALS];
static u32 camz;
static int sky_x;
static int frames, secs, mins, race_frames, lap_start, best_lap, finish_frames;
static int beep_left;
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
static void vram(u16 a, u16 v) { V_ADDR = a; __asm__ volatile("nop"); V_DATA = v; __asm__ volatile("nop"); }
static void colours(int pal, const u16 *c, int n)
{
    int i;
    for (i = 0; i < n; i++) PALETTE[pal * 16 + i] = c[i];
}

static void load_track_colours(void)
{
    int i, t;
    colours(3, SKY_PAL + track * 16, 16);
    colours(8, PROP_PAL + track * 16, 16);
    BACKDROP = ROAD_COL[track * 6];
    for (i = 0; i < 32; i++) {                       /* the sky columns of this track */
        V_ADDR = (SKY_FIRST + i) * 64; V_MOD = 1;
        for (t = 0; t < 7; t++) { V_DATA = SKY_TILES[track] + i * 7 + t; __asm__ volatile("nop;nop"); V_DATA = 3 << 8; }
    }
}

static void animate_road(void)
{
    const u16 *c = ROAD_COL + track * 6;
    int off = (camz >> 9) & 3, p, kind;
    for (kind = 0; kind < 2; kind++)                 /* road, edge */
        for (p = 0; p < 4; p++)
            PALETTE[32 + 1 + kind * 4 + p] = c[1 + kind * 2 + (((p + off) & 3) < 2 ? 0 : 1)];
    PALETTE[32 + 9] = c[5];
}

static void video_init(void)
{
    int i, b, k, s;
    static const u16 FIX[2][3] = { { 0x8000, 0x0000, 0x7FFF }, { 0x8000, 0x0000, 0x0FE0 } };
    for (i = 0; i < 0x500; i++) vram(0x7000 + i, 0x0020);
    for (i = 1; i < 381; i++) {                      /* all sprites hidden, full size */
        vram(0x8000 + i, 0x0FFF); vram(0x8200 + i, 0); vram(0x8400 + i, 0);
    }
    colours(0, FIX[0], 3); colours(1, FIX[1], 3);
    colours(4, CAR_PAL, 64);
    for (i = 0; i < 32; i++) {                       /* sky: one chain, 7 tiles tall */
        vram(0x8200 + SKY_FIRST + i, i ? 0x0040 : ((496 & 0x1FF) << 7) | 7);
    }
    s = ROAD_FIRST;
    for (b = 0; b < 14; b++)
        for (k = 0; k < ROAD_W[b]; k++, s++) {
            vram(s * 64, ROAD_TILE[b] + k); vram(s * 64 + 1, 2 << 8);
            vram(0x8200 + s, (((496 - (112 + b * 8)) & 0x1FF) << 7) | 1);
        }
}

/* picture of w x w tiles at (x, y); the first ones listed are drawn in front */
static void object(int x, int y, int w, u16 tile, int pal, int flip)
{
    Obj *o;
    if (nobj >= MAX_OBJ || x <= -w * 16 || x >= 320) return;
    o = &objs[nobj++];
    o->x = x; o->y = y; o->w = w; o->tile = tile; o->pal = pal; o->flip = flip;
}

static void print(int col, int row, const char *s, int yellow)
{
    for (; *s && col < 40; s++, col++)
        if (col >= 0) text[row][col] = (yellow ? 0x1000 : 0) | (u8)*s;
}
static void center(int row, const char *s, int yellow)
{
    int n = 0; while (s[n]) n++;
    print((40 - n) / 2, row, s, yellow);
}
static void sprint(int x, int y, const char *s, int yellow) { print(x >> 3, y >> 3, s, yellow); }

static char *put_num(char *d, int v, int digits)
{
    char t[6]; int n = 0;
    do { t[n++] = '0' + modu(v, 10); v = divu(v, 10); } while (v);
    while (n < digits) t[n++] = '0';
    while (n) *d++ = t[--n];
    *d = 0; return d;
}
static char *put_str(char *d, const char *s) { while (*s) *d++ = *s++; *d = 0; return d; }
static void put_time(char *d, int f)
{
    int s = divu(f, 60), cs = divu(mul(modu(f, 60), 5), 3);
    d = put_num(d, divu(s, 60), 1); d = put_str(d, ":");
    d = put_num(d, modu(s, 60), 2); d = put_str(d, ".");
    put_num(d, cs, 2);
}

/* ------------------------------------------------------------------ input and sound */
static int read_pad(void)
{
    int p = ~P1_PAD & 0xFF, b = p & 0x7F;      /* up down left right A B C */
    if (!(STATUS_B & 1)) b |= START;
    return b;
}

static void send(u8 v) { volatile int i; WATCHDOG = 0; SOUND_CMD = v; for (i = 0; i < 12; i++) { } }
static void ym(int port, int reg, int v)
{
    send(0x10 | (reg >> 4)); send(0x20 | (reg & 15)); send(0x30 | (v >> 4));
    send((port ? 0x50 : 0x40) | (v & 15));
}

/* the four FM channels: port, offset inside the port, key code */
enum { ENGINE, LEAD, BASS, NOISE };
static const u8 CH_PORT[4] = { 0, 0, 1, 1 }, CH_OFF[4] = { 1, 2, 1, 2 }, CH_KEY[4] = { 1, 2, 5, 6 };
typedef struct { u8 alg, mul[4], tl[4], ar, d1, rr; } Voice;
static const Voice VOICES[4] = {
    { 0x32, { 1, 2, 1, 1 }, { 28, 40, 34, 20 }, 31, 0, 8 },     /* engine */
    { 0x04, { 2, 1, 4, 2 }, { 34, 16, 44, 24 }, 31, 7, 7 },     /* lead */
    { 0x3A, { 1, 1, 0, 1 }, { 30, 38, 36, 14 }, 31, 8, 7 },     /* bass */
    { 0x38, { 15, 9, 13, 1 }, { 8, 12, 6, 10 }, 31, 17, 9 },    /* drums and crashes */
};
static u8 key_on[4], pan_now[4];

static void voice_volume(int c, int level)            /* level 0..10 */
{
    const Voice *v = &VOICES[c];
    int op, carriers = (v->alg & 7) == 4 ? 0x0C : 0x08;  /* operator slots 1,3 / 4 */
    static const u8 SLOT[4] = { 0, 8, 4, 12 };
    for (op = 0; op < 4; op++) {
        int tl = v->tl[op];
        if (carriers & (1 << op)) tl = level ? tl + (10 - level) * 4 : 127;
        ym(CH_PORT[c], 0x40 + CH_OFF[c] + SLOT[op], tl > 127 ? 127 : tl);
    }
}
static void voice_pan(int c, int side)              /* -1 left, 1 right, 0 both */
{
    u8 v = !opt_stereo || !side ? 0xC0 : side < 0 ? 0x80 : 0x40;
    if (v != pan_now[c]) { pan_now[c] = v; ym(CH_PORT[c], 0xB4 + CH_OFF[c], v); }
}
static void voice_freq(int c, u16 f) { ym(CH_PORT[c], 0xA4 + CH_OFF[c], f >> 8); ym(CH_PORT[c], 0xA0 + CH_OFF[c], f & 255); }
static void voice_key(int c, int on) { if (on || key_on[c]) { key_on[c] = on; ym(0, 0x28, (on ? 0xF0 : 0) | CH_KEY[c]); } }
static void note(int c, u16 f) { voice_key(c, 0); voice_freq(c, f); voice_key(c, 1); }

static void volume_tables(void)
{
    voice_volume(ENGINE, opt_sfx); voice_volume(LEAD, opt_music); voice_volume(BASS, opt_music);
    if (!opt_stereo) { int c; for (c = 0; c < 4; c++) voice_pan(c, 0); }
}

static int beep_left, crash_left, song = -1, step_at, step_clock;
static void beep(int high) { voice_volume(NOISE, opt_sfx); voice_pan(NOISE, 0); note(NOISE, high ? 0x2C80 : 0x2480); beep_left = high ? 14 : 8; }
static void noise(int mode, int vol, int len)
{
    (void)vol; (void)len;
    if (crash_left || !opt_sfx) return;
    voice_volume(NOISE, opt_sfx > 2 ? opt_sfx - 2 : opt_sfx); note(NOISE, 0x0A00 + (mode << 8)); crash_left = 10;
}
static void crash_sound(int side)
{
    if (!opt_sfx) return;
    voice_volume(NOISE, opt_sfx); voice_pan(NOISE, side); note(NOISE, 0x0940); crash_left = 40;
}
static void drum(int d)
{
    if (crash_left || beep_left || !opt_music) return;
    voice_volume(NOISE, opt_music > 2 ? opt_music - 2 : opt_music); voice_pan(NOISE, 0);
    note(NOISE, d == 1 ? 0x0A80 : 0x2300);
}

static void sound_init(void)
{
    int c, op;
    volatile long i;
    for (i = 0; i < 20000L; i++) WATCHDOG = 0;         /* the Z80 has to be ready */
    ym(0, 0x22, 0); ym(0, 0x27, 0); ym(0, 0x07, 0x3F); ym(0, 0x08, 0); ym(0, 0x09, 0); ym(0, 0x0A, 0);
    ym(0, 0x10, 1); ym(0, 0x10, 0); ym(1, 0x00, 0xBF); ym(1, 0x00, 0);
    for (c = 0; c < 4; c++) {
        const Voice *v = &VOICES[c];
        static const u8 SLOT[4] = { 0, 8, 4, 12 };
        for (op = 0; op < 4; op++) {
            int a = CH_OFF[c] + SLOT[op];
            ym(CH_PORT[c], 0x30 + a, v->mul[op]); ym(CH_PORT[c], 0x50 + a, v->ar);
            ym(CH_PORT[c], 0x60 + a, v->d1); ym(CH_PORT[c], 0x70 + a, 0);
            ym(CH_PORT[c], 0x80 + a, 0x20 | v->rr); ym(CH_PORT[c], 0x90 + a, 0);
        }
        ym(CH_PORT[c], 0xB0 + CH_OFF[c], v->alg);
        pan_now[c] = 0; voice_pan(c, 0); voice_key(c, 0); voice_volume(c, 8);
    }
}

static void sound(void)
{
    int want = state <= ST_TITLE ? 0 : 1, k;
    static u16 engine_now;
    if (want != song) { song = want; step_at = step_clock = 0; voice_key(LEAD, 0); voice_key(BASS, 0); }
    step_clock += 16;
    if (step_clock >= (want ? RACE_TEMPO : MENU_TEMPO)) {
        u16 l = want ? RACE_LEAD[step_at] : MENU_LEAD[step_at], b = want ? RACE_BASS[step_at] : MENU_BASS[step_at];
        int d = want ? RACE_DRUM[step_at] : MENU_DRUM[step_at];
        step_clock -= want ? RACE_TEMPO : MENU_TEMPO;
        if (l && opt_music) note(LEAD, l);
        if (b && opt_music) note(BASS, b);
        if (d) drum(d);
        if (++step_at >= (want ? RACE_LEN : MENU_LEN)) step_at = 0;
    }
    if (beep_left && !--beep_left) voice_key(NOISE, 0);
    if (crash_left && !--crash_left) { voice_key(NOISE, 0); voice_pan(NOISE, 0); }
    if ((state == ST_COUNT || state == ST_RACE || state == ST_FINISH) && opt_sfx) {
        u16 f;
        k = speed >> 3; if (k > 63) k = 63;
        f = ENGINE_TAB[(car << 6) + k];
        if (!key_on[ENGINE]) { voice_freq(ENGINE, f); voice_key(ENGINE, 1); engine_now = f; }
        else if (f != engine_now) { voice_freq(ENGINE, f); engine_now = f; }
    } else voice_key(ENGINE, 0);
}

/* ------------------------------------------------------------------ game */
static int glide(int cur, int to)         /* a quarter of the way, at least one step */
{
    int d = to - cur, st = d >> 2;
    if (!st) st = d > 0 ? 1 : d < 0 ? -1 : 0;
    return cur + st;
}

static void glide_camera(void)
{
    int v = state <= ST_TITLE ? CAM_REAR : cam_view;
    cam_zoom = glide(cam_zoom, v == CAM_NEAR ? 14 : 0);
    cam_drop = glide(cam_drop, (v == CAM_INSIDE || v == CAM_TRACK) ? 110 : 0);
    dash_up = glide(dash_up, v == CAM_INSIDE ? 40 : 0);
    steer_vis += (((pad & RIGHT) ? 2 : (pad & LEFT) ? -2 : 0) - steer_vis) >> 1;
    if (steer_vis == 0 && (pad & (LEFT | RIGHT))) steer_vis = (pad & RIGHT) ? 1 : -1;
}

static void title_init(void) { state = ST_TITLE; speed = px = curve = air = spin = safe = 0; load_track_colours(); }

static void start_race(void)
{
    int i;
    spin = safe = 0;
    ppos = 0; speed = px = curve = sect = air = frac = offroad = 0; camz = 0; sky_x = 0;
    place = RIVALS + 1; lap_no = 1;
    frames = secs = mins = race_frames = lap_start = best_lap = 0;
    for (i = 0; i < RIVALS; i++) {
        rpos[i] = 2500 + mul(2200, i); rspeed[i] = 0;
        rcar[i] = i + (i >= car);                          /* the other three cars */
        rlane[i] = RIVAL_LANE[i]; rspin[i] = rsafe[i] = 0;
    }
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
    int limit, i, drift, steer, most, fast, braking = (pad & BTN_BRAKE) != 0, oldx = px;
    s32 before = ppos;
    if (spin) { if (!--spin) safe = 90; speed = 0; offroad = 0; goto ranking; }
    if (safe) safe--;
    steer = CAR_STEER[car] + ((pad & BTN_HAND) ? 20 : 0) + (braking ? 6 : 0);
    if (speed && !air) {
        if (pad & LEFT) px -= steer;
        if (pad & RIGHT) px += steer;
    }
    /* outward push of the bend: grows with the square of the speed, always weaker
       than the steering and much weaker while braking */
    fast = divu((u32)mul(speed, 256), CAR_TOP[car]);                 /* 0..256 */
    most = mul(steer, mul(fast >> 1, fast >> 1) >> 7) >> 7;
    most = mul(most, braking ? 38 : (pad & BTN_GAS) ? 92 : 64) >> 7;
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
        else if (pad & BTN_GAS) {
            frac += CAR_ACC[car];
            while (frac >= 16) { frac -= 16; if (speed < limit) speed++; }
        } else speed--;
        if (pad & BTN_HAND) speed -= 2;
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
    int d = (hit & RIGHT) ? 1 : (hit & LEFT) ? -1 : 0, ok = hit & (BTN_GAS), changed = 0;
    if (hit & UP)   { pause_row = pause_row ? pause_row - 1 : P_ROWS - 1; beep(0); }
    if (hit & DOWN) { pause_row = pause_row == P_ROWS - 1 ? 0 : pause_row + 1; beep(0); }
    if (pause_row == P_OUTPUT && (d || ok)) { opt_stereo ^= 1; changed = 1; crash_sound(d < 0 ? -1 : 1); }
    if (pause_row == P_SFX && d && opt_sfx + d >= 0 && opt_sfx + d <= 10) { opt_sfx += d; changed = 1; }
    if (pause_row == P_MUSIC && d && opt_music + d >= 0 && opt_music + d <= 10) { opt_music += d; changed = 1; }
    if (pause_row == P_UNIT && (d || ok)) opt_mph ^= 1;           /* km/h or mph */
    if (changed) { volume_tables(); beep(1); }
    if ((hit & START) || (pause_row == P_RESUME && ok)) state = ST_RACE;
    else if ((hit & BTN_BRAKE) || (pause_row == P_QUIT && ok)) title_init();
}

static void update(void)
{
    switch (state) {
    case ST_SPLASH:
        camz += 96; splash_t++;
        if (hit & (START | BTN_GAS)) { state = ST_TITLE; beep(1); }
        break;
    case ST_TITLE:
        camz += 96;
        if (hit & (LEFT | RIGHT)) {
            track += (hit & RIGHT) ? 1 : 2; if (track >= 3) track -= 3;
            load_track_colours(); beep(1);
        }
        if (hit & (UP | DOWN)) { car = (car + ((hit & DOWN) ? 1 : 3)) & 3; beep(1); }
        if (hit & (START | BTN_GAS)) start_race();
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

/* ------------------------------------------------------------------ frame */
static int shift_at(int n) { return -(mul(BEND[n], curve) >> 5); }
static int lateral_at(int n) { return -(mul(px >> 4, n) >> 6); }

/* tree or rock sprite, sized by distance */
static void draw_prop(int x, int n, int kind)
{
    int k = n >= 70 ? 0 : n >= 44 ? 1 : n >= 20 ? 2 : 3, w = 4 - k;
    object(x - w * 8, 112 + n - w * 16, w, PROP_TILES[track][kind][k], 8, 0);
}

/* car sprite: size by distance (n = screen line of the road) */
static void draw_car(int x, int bottom, int n, int c)
{
    int k = n >= 80 ? 0 : n >= 52 ? 1 : n >= 24 ? 2 : 3, w = 4 - k;
    object(x - w * 8, bottom - w * 16, w, CAR_TILES[c][k], 4 + c, 0);
}

static void scenery(void);
static void build(void)
{
    char buf[32], *d;
    int i, j, x, y;
    for (y = 0; y < 28; y++) for (x = 0; x < 40; x++) text[y][x] = 32;
    nobj = 0;
    for (i = 0; i < 112; i++) road_x[i] = 160 + shift_at(i + 1) + lateral_at(i + 1);

    if (state == ST_SPLASH) {                          /* start screen: cars spinning, one after the other */
        int c = (splash_t >> 8) & 3, k = (splash_t >> 3) & 7;
        center(1, "B A J A   C H A L L E N G E", 1);
        center(3, "CORRIDA OFF-ROAD", 0);
        if (!k) draw_car(160, 188, 112, c);
        else {                                         /* angles 45..180; the other side is mirrored */
            int mirror = k > 4;
            object(160 - 32, 188 - 64, 4, SPIN_TILES[c][(mirror ? 8 - k : k) - 1], 4 + c, mirror);
        }
        if (splash_t & 32) sprint(118, 108, "APERTE START", 1);
        sprint(56, 208, "COPYRIGHT 2026 ANDRE BISMARA", 0);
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
        sprint(88, 184, "SETAS: PISTA E CARRO", 0);
        sprint(104, 192, "A: GAS  B: FREIO", 1);
        sprint(104, 200, "C: FREIO DE MAO", 0);
        sprint(64, 208, "CIMA/BAIXO NA CORRIDA: CAMERA", 1);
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
        sprint(24, base + 8, opt_mph ? "MPH" : "KMH", 1); sprint(56, base + 8, buf, 0);
        sprint(240, base + 8, "RPM", 1);
        for (i = 0; i < 7; i++) w[i] = i < (n >> 2) + (speed ? 1 : 0) ? '=' : '.';
        w[7] = 0;
        sprint(240, base + 16, w, 0);
        for (i = 0; i < 5; i++) w[i] = i == 2 + steer_vis ? '^' : ' ';
        w[5] = 0;
        sprint(144, base, w, 1);                       /* marker on the rim moves with the steering */
        sprint(144, base + 8, "(-O-)", 0);
        sprint(144, base + 16, "(___)", 0);
    }
    if (spin) sprint(132, 96, "BATIDA!", 1);
    else if (state == ST_PAUSE) { }
    else if (offroad) sprint(104, 96, "FORA DA PISTA", 1);
    else if (air) sprint(132, 96, "NO AR!", 1);
    else if (state == ST_RACE && lap_no == LAPS && race_frames - lap_start < 120) sprint(111, 96, "ULTIMA VOLTA", 1);

    /* player first (in front), then rivals from nearest to farthest */
    x = 160 + ((pad & LEFT) ? -3 : (pad & RIGHT) ? 3 : 0);
    y = air ? mul(air, air_len - air) >> 3 : (speed > 60 ? (frame >> 1) & 1 : 0);
    if (spin) {         /* two turns, slowing down */
        int k = divu((u32)mul(spin, spin) << 4, SPIN * SPIN);
        if (spin_dir < 0) k = 16 - k;
        k &= 7;
        if (!k) { if (cam_drop < 100) draw_car(x, 214 + cam_drop, 112, car); }
        else {                      /* angles 45..180; the other side is mirrored */
            int mirror = k > 4;
            if (cam_drop < 100) object(x - 32, 214 - 64 + cam_drop, 4, SPIN_TILES[car][(mirror ? 8 - k : k) - 1], 4 + car, mirror);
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
    for (k = 0; k < NOBST[track] && shown < 10; k++) {
        s32 dist;
        i = first + k; if (i >= NOBST[track]) i -= NOBST[track];
        dist = OBSTS[track][i].pos - a;
        if (dist < 0) dist += (s32)SECTIONS << 14;
        if (dist > 30000L) break;
        {
            int n = LINE_OF_Z[(74 + (int)(dist >> 4) - cam_zoom) >> 3];
            int x = 160 + shift_at(n) + lateral_at(n) + (mul(OBSTS[track][i].x >> 4, n) >> 6);
            if (x > -32 && x < 352) { draw_prop(x, n, OBSTS[track][i].kind); shown++; }
        }
    }
}

static void present(void)
{
    int i, b, k, s = ROAD_FIRST, x, y;
    for (y = 0; y < 28; y++)                         /* changed characters only */
        for (x = 0; x < 40; x++)
            if (text[y][x] != shown[y][x]) {
                shown[y][x] = text[y][x];
                vram(0x7000 + x * 32 + y + 2, text[y][x]);
            }
    animate_road();
    vram(0x8400 + SKY_FIRST, (sky_x & 511) << 7);
    for (b = 0; b < 14; b++) {
        int left = road_x[b * 8 + 4] - ROAD_W[b] * 8;
        V_MOD = 1; V_ADDR = 0x8400 + s;
        for (k = 0; k < ROAD_W[b]; k++, s++) {
            int px_ = left + k * 16;
            V_DATA = ((px_ > -16 && px_ < 320 ? px_ : 384) & 511) << 7;
            __asm__ volatile("nop;nop");
        }
    }
    /* objects: the last sprites are drawn on top, so the list is written backwards */
    for (i = nobj - 1; i >= 0; i--) {
        const Obj *o = &objs[i];
        for (k = 0; k < o->w && s < 381; k++, s++) {
            u16 col = o->tile + (o->flip ? o->w - 1 - k : k) * o->w;
            V_MOD = 1; V_ADDR = s * 64;
            for (y = 0; y < o->w; y++) {
                V_DATA = col + y; __asm__ volatile("nop;nop");
                V_DATA = (o->pal << 8) | (o->flip ? 1 : 0); __asm__ volatile("nop;nop");
            }
            if (k) vram(0x8200 + s, 0x0040);
            else {
                vram(0x8200 + s, (((496 - o->y) & 0x1FF) << 7) | o->w);
                vram(0x8400 + s, (o->x & 511) << 7);
            }
        }
    }
    for (i = s; i < last_sprite; i++) vram(0x8200 + i, 0);
    last_sprite = s;
}

int main(void)
{
    int prev = 0;
    video_init();
    sound_init();
    title_init();
    state = ST_SPLASH;
    build();
    IRQ_ACK = 7;
    __asm__ volatile("move.w #0x2000,%sr");
    for (;;) {
        u16 v = vblanks;
        while (vblanks == v) WATCHDOG = 0;
        present();
        pad = read_pad(); hit = pad & ~prev; prev = pad;
        frame++;
        update();
        glide_camera();
        sound();
        build();
    }
}
