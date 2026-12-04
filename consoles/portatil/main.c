/* BAJA CHALLENGE - Game Gear (5 tracks, 6 cars, championship). Pseudo-3D road bent by changing the horizontal
   scroll every two lines; the stripes move with the palette (per line on Game Boy,
   palette cycling on Game Gear). Cars, trees and rocks are 8x16 sprites. */
#include <gbdk/platform.h>
#include <stdint.h>
#include <string.h>
#include "assets.h"

#define SPR_DX DEVICE_SPRITE_PX_OFFSET_X
#define SPR_DY DEVICE_SPRITE_PX_OFFSET_Y
#define MAX_SPR 64
#define GG_HIDE 224

#define HORIZON 56
#define ROWS 44                   /* road bands of two lines */
#define SECTIONS 24
#define NTRK 5
#define NCAR 6
#define RIVALS 3
#define LAP 24576                 /* lap length in position units */
#define SPIN 40                   /* logic steps (30 per second) */

/* sprite tiles: the four cars of a race use slots 0..3 */
#define T_BIG(c)  ((c) * 16)              /* 0..63 */
#define T_MID(c)  (64 + (c) * 4)          /* 64..79 */
#define T_FAR(c)  (80 + (c) * 2)          /* 80..87 */
#define T_PROP(k) (88 + (k) * 6)          /* 88..99 */
extern const uint8_t CAR_BIG0[], CAR_BIG1[];
static uint8_t slot_car[4] = { 0, 1, 2, 3 };
static uint8_t laps = 3, champ, stage, flash;
static uint8_t points[4], wins;

enum { ST_SPLASH, ST_TITLE, ST_COUNT, ST_RACE, ST_PAUSE, ST_FINISH };

/* Four camera views, cycled with UP during a race: 0 behind, 1 behind and closer (rivals and
   scenery appear larger and sooner), 2 inside the car (car hidden, instrument text with a
   steering wheel marker), 3 track only (car hidden). The values glide to their targets a
   little every step, so the camera never cuts. */
enum { CAM_REAR, CAM_NEAR, CAM_INSIDE, CAM_TRACK, CAM_COUNT };
static uint8_t cam_view, cam_zoom, cam_drop, dash_on;
static uint16_t splash_t;
static int8_t steer_vis;

typedef struct {
    uint16_t pos;                 /* position in the lap */
    uint8_t frac, lap, next;      /* 1/16 units, lap number, next obstacle */
    int16_t speed, x;
    uint8_t spin, safe, car;
} Car;

Car me;
static Car rv[RIVALS];
static int16_t rival_top[RIVALS], rival_goal[RIVALS], rival_want[RIVALS];
static int16_t drift_now;
uint8_t frame, pictures;
static uint8_t state, track, car, pad, hit, prev, hit_now;
static uint16_t timer;
static int16_t curve;
static uint8_t air, air_len, accfrac, offroad, place, spin_dir;
static uint8_t secs, mins, ticks, fin_s, fin_m, fin_t;
static uint16_t camz;
static uint8_t opt_stereo = 1, opt_sfx = 8, opt_music = 8, pause_row, opt_mph;
static uint8_t big_frame[4];
static uint8_t nspr, last_spr;

static char text[7][20], shadow[7][20];
static uint8_t scroll[2][ROWS], shade[2][ROWS];
static volatile uint8_t front, band;

/* Video memory writes with interrupts off: the line interrupt also uses the VDP port. */
static void vram_copy(uint16_t addr, const uint8_t *src, uint8_t n)
{
    __asm__("di");
    VDP_CMD = (uint8_t)addr; VDP_CMD = (addr >> 8) | 0x40;
    while (n--) VDP_DATA = *src++;
    __asm__("ei");
}
static void sprite_tiles(uint8_t first, uint8_t n, const uint8_t *src)
{
    uint16_t addr = 0x2000 + (uint16_t)first * 32u;
    while (n--) { vram_copy(addr, src, 32); addr += 32; src += 32; }
}
static void colour(uint8_t i, uint16_t c)             /* background palette */
{
    __asm__("di");
    VDP_CMD = i << 1; VDP_CMD = 0xC0;
    VDP_DATA = (uint8_t)c; VDP_DATA = c >> 8;
    __asm__("ei");
}

/* ------------------------------------------------------------------ interrupts */
static uint8_t *cur_scroll;
/* Few interrupts: two long counts jump over the sky, then one every 4 lines on the road only.
   (A new reload value counts only after the next interrupt.) */
static void line_isr(void)
{
    uint8_t line = VCOUNTER;
    if (line >= HORIZON + 21 && line < 166) {
        uint8_t v = cur_scroll[((uint8_t)(line - (HORIZON + 21)) >> 1) & 0xFE];
        VDP_CMD = v; VDP_CMD = VDP_RSCX;
        if (line >= 158) { VDP_CMD = 255; VDP_CMD = VDP_R10; }
    } else if (line < HORIZON + 21) { VDP_CMD = 3; VDP_CMD = VDP_R10; }
}
static void frame_isr(void)
{
    VDP_CMD = 0; VDP_CMD = VDP_RSCX;                  /* the sky and the text stay still */
    VDP_CMD = 36; VDP_CMD = VDP_R10;
}

/* ------------------------------------------------------------------ sound */
static uint8_t song = 255, drum_vol, drum_left, beep_left, crash_left;
static uint16_t step_at, step_clock;

__sfr __at(0x06) GG_STEREO;
__sfr __at(0x7F) PSG_PORT;
static uint8_t lead_vol, bass_vol, noise_side = 0xFF;
static void tone(uint8_t ch, uint16_t period)
{
    PSG_PORT = 0x80 | (ch << 5) | (period & 15);
    PSG_PORT = (period >> 4) & 63;
}
static void vol(uint8_t ch, uint8_t v, uint8_t level)    /* v 0..15, level 0..10 */
{
    if (level) { int8_t r = v - (8 - level); v = r < 0 ? 0 : r > 15 ? 15 : r; } else v = 0;
    PSG_PORT = 0x90 | (ch << 5) | (15 - v);
}
static void pan(int8_t side)       /* side of the noise channel: -1 left, 1 right */
{
    noise_side = !opt_stereo || !side ? 0x88 : side < 0 ? 0x80 : 0x08;
    GG_STEREO = 0x77 | noise_side;
}
static void sound_init(void) { uint8_t i; GG_STEREO = 0xFF; for (i = 0; i < 4; i++) vol(i, 0, 8); }
static void noise(uint8_t mode, uint8_t v, uint8_t len) { PSG_PORT = 0xE0 | mode; drum_vol = v; drum_left = len; }
static void beep(uint8_t high) { tone(0, high ? 127 : 254); vol(0, 13, opt_sfx); beep_left = high ? 14 : 8; }
static void crash(int8_t side) { pan(side); noise(6, 15, 30); crash_left = 30; }
static void engine(uint16_t period) { if (!beep_left) { tone(0, period); vol(0, period ? 8 : 0, opt_sfx); } }
static void lead(uint16_t p) { if (p) { tone(1, p); lead_vol = 11; } }
static void bass(uint16_t p) { if (p) { tone(2, p); bass_vol = 12; } }
static void sound_tick(void)
{
    if (!(frame & 1)) { if (lead_vol > 4) lead_vol--; if (bass_vol > 4) bass_vol--; }
    vol(1, lead_vol, opt_music); vol(2, bass_vol, opt_music);
    if (drum_left) { vol(3, drum_vol, crash_left ? opt_sfx : opt_music); drum_left--; if (drum_vol > 2 && !(crash_left & 3)) drum_vol -= 1; }
    else vol(3, 0, 8);
    if (crash_left && !--crash_left) pan(0);
}
static void drum(uint8_t d) { if (!crash_left && opt_music) { if (d == 1) noise(6, 12, 5); else noise(4, 10, 4); } }
static void silence_notes(void) { lead_vol = bass_vol = 0; }

static void sequence(uint8_t want, uint8_t elapsed)      /* song 0 = menu, 1..5 = the track songs */
{
    uint8_t b, l, d;
    const uint8_t *p;
    if (want != song) { song = want; step_at = 0; step_clock = 0; silence_notes(); }
    step_clock += (uint16_t)elapsed << 4;
    if (step_clock < SONG_TEMPO[want]) return;
    step_clock -= SONG_TEMPO[want];
    if (step_clock >= SONG_TEMPO[want]) step_clock = 0;
    SWITCH_ROM2(SONG_BANK[want]);
    p = SONG_AT[want] + 0x4000 + step_at * 3;
    b = p[0]; l = p[1]; d = p[2];
    if (b == 255) bass_vol = 0; else if (b) bass(NOTE_REG[b]);
    if (l == 255) lead_vol = 0; else if (l) lead(NOTE_REG[l]);
    if (d) drum(d);
    if (++step_at >= SONG_LEN[want]) step_at = 0;
}

static void sound(uint8_t elapsed)            /* once per picture */
{
    uint16_t k;
    sequence(state <= ST_TITLE ? 0 : track + 1, elapsed);
    if (beep_left) {
        beep_left = beep_left > elapsed ? beep_left - elapsed : 0;
        if (!beep_left) engine(0);
    }
    if (state == ST_COUNT || state == ST_RACE || state == ST_FINISH) {
        k = me.speed >> 3; if (k > 63) k = 63;
        engine(ENGINE[car][k]);
    } else engine(0);
    sound_tick();
}

/* ------------------------------------------------------------------ text */
static void print(uint8_t col, uint8_t row, const char *s)
{
    while (*s && col < 20) text[row][col++] = *s++;
}
static void center(uint8_t row, const char *s) { print((20 - strlen(s)) >> 1, row, s); }
static void number(uint8_t col, uint8_t row, uint16_t v, uint8_t digits)
{
    static const uint16_t P[3] = { 1, 10, 100 };
    while (digits) {
        uint16_t p = P[--digits];
        char d = '0';
        while (v >= p) { v -= p; d++; }
        text[row][col++] = d;
    }
}
static void show_time(uint8_t col, uint8_t row, uint8_t m, uint8_t s, uint8_t t)
{
    number(col, row, m, 1); text[row][col + 1] = ':';
    number(col + 2, row, s, 2); text[row][col + 4] = '.';
    number(col + 5, row, (uint8_t)(t + (t >> 1) + (t >> 3) + (t >> 5)), 2);   /* about t * 5 / 3 */
}

static void flush_text(void)
{
    uint8_t y, x, line[20];
    for (y = 0; y < 7; y++) {
        if (!memcmp(text[y], shadow[y], 20)) continue;
        memcpy(shadow[y], text[y], 20);
        for (x = 0; x < 20; x++) {
            uint8_t c = text[y][x];
            line[x] = c > ' ' ? FONT_TILE[c - 32] : 0;
            if (y == 6 && c <= ' ') line[x] = HILL_TILE[x & 3];
        }
        {
            uint8_t w[40];
            for (x = 0; x < 20; x++) { w[x << 1] = line[x]; w[(x << 1) + 1] = 0; }
            vram_copy(((uint16_t)(shadow_VDP_R2 & 0x0E) << 10) + (uint16_t)(y + 3) * 64u + 12, w, 40);
        }
    }
}

/* ------------------------------------------------------------------ sprites */
static void put(int16_t x, int16_t y, uint8_t t, uint8_t attr)     /* 8x16 sprite */
{
    if (nspr >= MAX_SPR || x <= -8 || x >= 160 || y <= 40 || y >= 144) return;
    set_sprite_tile(nspr, t);
    (void)attr;
    move_sprite(nspr, (uint8_t)(x + SPR_DX), (uint8_t)(y + SPR_DY));
    nspr++;
}

/* picture of w columns and h rows of 8x16 sprites, centred on x, resting on `bottom` */
static void picture(int16_t x, int16_t bottom, uint8_t w, uint8_t h, uint8_t t, uint8_t flip, uint8_t pal)
{
    uint8_t r, c;
    int16_t left = x - (w << 2), top = bottom - (h << 4);
    for (r = 0; r < h; r++)
        for (c = 0; c < w; c++) {
            uint8_t src = flip ? w - 1 - c : c;
            put(left + (c << 3), top + (r << 4), t + ((r * w + src) << 1), pal | (flip ? 0x20 : 0));
        }
}

/* c is a slot (0..3); the frames of slot_car[c] are copied from banked ROM mapped at 0x8000 */
static void load_big(uint8_t c, uint8_t f)
{
    uint8_t n = slot_car[c];
    uint16_t off;
    if (big_frame[c] == f) return;
    big_frame[c] = f;
    if (n < 4) { off = (uint16_t)(n * BIG_FRAMES + f) * 512u; SWITCH_ROM2(2); off += (uint16_t)CAR_BIG0 + 0x4000u; }
    else { off = (uint16_t)((n - 4) * BIG_FRAMES + f) * 512u; SWITCH_ROM2(3); off += (uint16_t)CAR_BIG1 + 0x4000u; }
    sprite_tiles(T_BIG(c), 16, (const uint8_t *)((off & 0x3FFF) | 0x8000));
}

/* slot 0 = the player's car, slots 1..3 = the next three cars */
static void set_cars(void)
{
    uint8_t i, n = car;
    for (i = 0; i < 4; i++) {
        slot_car[i] = n; big_frame[i] = 255;
        set_sprite_native_data(T_MID(i), 4, CAR_MID + n * 128u);
        set_sprite_native_data(T_FAR(i), 2, CAR_FAR + n * 64u);
        load_big(i, 0);
        if (++n == NCAR) n = 0;
    }
}

static void draw_car(int16_t x, int16_t bottom, uint8_t n, uint8_t c, uint8_t pal)
{
    if (n >= 60) picture(x, bottom, 4, 2, T_BIG(c), 0, pal);
    else if (n >= 24) picture(x, bottom, 2, 1, T_MID(c), 0, pal);
    else picture(x, bottom, 1, 1, T_FAR(c), 0, pal);
}

/* ------------------------------------------------------------------ track */
static void load_track(void)
{
    uint8_t y;
    static const uint16_t BGP[NTRK][16] = {
        /* hills, ground x4, road x4, edge x4, line, sky, text */
        { 0x58C, 0x7CE, 0x7CE, 0x6BD, 0x6BD, 0x236, 0x236, 0x135, 0x135, 0xFFF, 0xFFF, 0x22C, 0x22C, 0xBDE, 0xFB8, 0x102 },
        { 0x253, 0x285, 0x285, 0x263, 0x263, 0x667, 0x667, 0x556, 0x556, 0xFFF, 0xFFF, 0x22C, 0x22C, 0x142, 0xEC8, 0x120 },
        { 0x236, 0x35A, 0x35A, 0x249, 0x249, 0x6AE, 0x6AE, 0x69E, 0x69E, 0xCEF, 0xCEF, 0x12A, 0x12A, 0x347, 0xBAE, 0x103 },
        { 0x422, 0x322, 0x322, 0x211, 0x211, 0x544, 0x544, 0x433, 0x433, 0xFF4, 0xFF4, 0xC2F, 0xC2F, 0x4DF, 0x521, 0xFFF },
        { 0x223, 0x234, 0x234, 0x223, 0x223, 0x455, 0x455, 0x344, 0x344, 0x89A, 0x89A, 0x15C, 0x15C, 0x29E, 0x446, 0xFFF } };
    for (y = 0; y < 16; y++) colour(y, BGP[track][y]);
    for (y = 0; y < 2; y++) { colour(5 + y, ROAD_COL[track][0]); colour(7 + y, ROAD_COL[track][1]); }
    sprite_tiles(T_PROP(0), 12, PROPS + (uint16_t)track * 384u);
}

static void cycle_road(void)
{
    static const uint16_t C[NTRK][4] = {          /* ground x2, edge x2 */
        { 0x7CE, 0x6BD, 0xFFF, 0x22C }, { 0x285, 0x263, 0xFFF, 0x22C }, { 0x35A, 0x249, 0xCEF, 0x12A },
        { 0x322, 0x211, 0xFF4, 0xC2F }, { 0x234, 0x223, 0x89A, 0x15C } };
    uint8_t off = (camz >> 6) & 3, p, k;
    static uint8_t shown = 255, shown_track = 255;
    if (off == shown && track == shown_track && state > ST_TITLE) return;   /* same colours as on screen */
    shown = off; shown_track = track;
    for (k = 0; k < 3; k++)
        for (p = 0; p < 4; p++)
        {
            uint8_t alt = ((p + off) & 3) < 2 ? 0 : 1;
            colour(1 + (k << 2) + p, k == 1 ? ROAD_COL[track][alt] : C[track][(k & 2) + alt]);
        }
}

static void lightning(void)
{
    static uint16_t wait = 150;
    if (track != 4) return;
    if (!--wait) { wait = 120 + (VCOUNTER & 127); flash = 8; crash(0); }
    if (flash) { flash--; colour(14, (flash & 4) ? 0xFFF : 0x446); }
}

/* ------------------------------------------------------------------ game */
static int16_t iabs(int16_t v) { return v < 0 ? -v : v; }

static void next_obstacle(Car *c)
{
    uint8_t i = 0;
    while (i < NOBST[track] && OBSTS[track][i].pos <= c->pos) i++;
    c->next = i;
}

static void crash_into(Car *c, const Obst *o)
{
    int16_t reach = o->kind ? 410 : 310;
    int8_t side = c->x < o->x ? -1 : 1;       /* side of the object where the car ends */
    c->x = o->x + (side < 0 ? -reach : reach);
    c->speed = 0; c->spin = SPIN;
    if (c == &me) { spin_dir = side < 0; accfrac = 0; crash(-side); }
}

static const Obst *obs;                        /* OBSTS[track] */
static uint8_t nobs;

/* moves a car along the lap; trees and rocks passed on the way may stop it */
static void advance(Car *c, uint8_t solid)
{
    uint16_t m = c->frac + ((uint16_t)c->speed << 1);
    const Obst *o;
    c->frac = m & 15;
    c->pos += m >> 4;
    obs = OBSTS[track]; nobs = NOBST[track];
    while (c->next < nobs && (o = &obs[c->next])->pos <= c->pos) {
        c->next++;
        if (solid && !c->safe && !c->spin && iabs(c->x - o->x) < (o->kind ? 400 : 300)) {
            c->pos = o->pos - 1; c->next--;
            crash_into(c, o);
            c->next++;
            c->pos = o->pos;
            break;
        }
    }
    if (c->pos >= LAP) { c->pos -= LAP; c->lap++; c->next = 0; }
}

static void spin_tick(Car *c) { if (!--c->spin) c->safe = 45; c->speed = 0; }

static uint8_t glide(uint8_t cur, uint8_t to)       /* a quarter of the way, at least one step */
{
    if (cur < to) { uint8_t st = (to - cur) >> 2; return cur + (st ? st : 1); }
    if (cur > to) { uint8_t st = (cur - to) >> 2; return cur - (st ? st : 1); }
    return cur;
}

static void glide_camera(void)
{
    uint8_t v = state <= ST_TITLE ? CAM_REAR : cam_view;
    cam_zoom = glide(cam_zoom, v == CAM_NEAR ? 120 : 0);
    cam_drop = glide(cam_drop, (v == CAM_INSIDE || v == CAM_TRACK) ? 60 : 0);
    dash_on = v == CAM_INSIDE;
    steer_vis = (pad & J_RIGHT) ? 1 : (pad & J_LEFT) ? -1 : 0;
}

static void title_init(void)
{
    uint8_t i;
    state = ST_TITLE; curve = 0; air = offroad = 0;
    memset(&me, 0, sizeof me);
    for (i = 0; i < RIVALS; i++) memset(&rv[i], 0, sizeof(Car));
    set_cars();
    load_track();
}

static void start_race(void)
{
    static const int16_t LANE[RIVALS] = { -900, 800, 0 };
    uint8_t i;
    memset(&me, 0, sizeof me);
    me.car = car; next_obstacle(&me);
    for (i = 0; i < RIVALS; i++) {
        memset(&rv[i], 0, sizeof(Car));
        rv[i].pos = 156 + i * 138; rv[i].x = LANE[i];
        rv[i].car = i + 1;                 /* sprite slot */
        rival_top[i] = (CAR_TOP[slot_car[i + 1]] / 10) * (95 - 4 * i) / 10;
        next_obstacle(&rv[i]);
        rival_goal[i] = rival_top[i]; rival_want[i] = LANE[i];
    }
    curve = 0; camz = 0; air = accfrac = offroad = 0; place = RIVALS + 1;
    secs = mins = ticks = 0;
    timer = 90; state = ST_COUNT; beep(0);
}

static void move_rivals(void)
{
    static const int16_t LANE[RIVALS] = { -900, 800, 0 };
    uint8_t i;
    for (i = 0; i < RIVALS; i++) {
        Car *c = &rv[i];
        int16_t top, want;
        if (c->spin) { spin_tick(c); continue; }
        if (c->safe) c->safe--;
        if ((frame & 3) == i) {  /* eases off in bends */
            uint8_t sec = (uint8_t)(c->pos >> 8) >> 2;
            rival_goal[i] = rival_top[i] - (iabs(CURVES[track][sec]) >> 1);
            want = LANE[i];
            if (c->next < NOBST[track]) {                   /* steers around what is ahead */
                const Obst *o = &OBSTS[track][c->next];
                if (o->pos - c->pos < 450 && iabs(want - o->x) < 560)
                    want = o->x > 0 ? o->x - 560 : o->x + 560;
            }
            rival_want[i] = want;
        }
        top = rival_goal[i];
        want = rival_want[i];
        if (c->speed < top) c->speed += 3;
        else if (c->speed > top) c->speed -= 2;
        if (c->x < want) c->x += want - c->x > 48 ? 48 : want - c->x;
        else if (c->x > want) c->x -= c->x - want > 48 ? 48 : c->x - want;
        advance(c, 1);
    }
}

static void jumps(uint16_t before)
{
    uint8_t i;
    for (i = 0; i < 3; i++) {
        uint16_t at = JUMPS[track][i];
        if (at && before < at && me.pos >= at && me.speed > 110) air = air_len = (me.speed >> 3) & ~1;
    }
}

static void drive(void)
{
    uint8_t braking = pad & J_B, gas = pad & J_A, hand = pad & J_DOWN, steer, i;
    uint16_t fast, most, drift;
    int16_t limit, d;
    if (me.spin) { spin_tick(&me); offroad = 0; goto ranking; }
    if (me.safe) me.safe--;
    steer = CAR_STEER[car] + (hand ? 20 : 0) + (braking ? 6 : 0);
    if (me.speed && !air) {
        if (pad & J_LEFT) me.x -= steer << 1;
        if (pad & J_RIGHT) me.x += steer << 1;
    }
    /* outward push of the bend: grows with the square of the speed, always weaker
       than the steering and much weaker while braking */
    if (!me.speed || air || !curve) drift_now = 0;
    else if (!(frame & 1)) {
        fast = (uint16_t)me.speed >> 2; if (fast > 90) fast = 90;
        fast = (fast * fast) >> 6;                                  /* 0..126 */
        most = (uint16_t)(steer * (uint8_t)fast) >> 7;
        most = (uint16_t)(most * (braking ? 38 : gas ? 92 : 64)) >> 7;
        drift = (uint16_t)((uint8_t)iabs(curve) * (uint8_t)(me.speed >> 2)) >> 7;
        drift = (uint16_t)(drift * CAR_SLIDE[car]) >> 7;
        if (drift > most) drift = most;
        drift_now = curve > 0 ? -(int16_t)drift : (int16_t)drift;
    }
    if (!air && me.speed) me.x += drift_now << 1;
    if (me.x > 2200) me.x = 2200;
    if (me.x < -2200) me.x = -2200;
    offroad = !air && iabs(me.x) > 1536;
    limit = CAR_TOP[car];
    if (offroad) limit = limit - (limit >> 2);
    if (!air) {
        if (braking) me.speed -= 10;
        else if (gas) {
            accfrac += CAR_ACC[car] << 1;
            while (accfrac >= 16) { accfrac -= 16; if (me.speed < limit) me.speed++; }
        } else me.speed -= 2;
        if (hand) me.speed -= 4;
        if (me.speed > limit) me.speed -= 6;
    } else if ((air -= 2) == 0) me.speed -= me.speed >> 4;
    if (me.speed < 0) me.speed = 0;
ranking:
    place = 1;
    for (i = 0; i < RIVALS; i++) {
        Car *c = &rv[i];
        if (c->lap > me.lap || (c->lap == me.lap && c->pos >= me.pos)) place++;
        if (c->lap != me.lap || air || me.spin || c->spin) continue;
        d = c->pos - me.pos;
        if (d > 0 && d < 48 && me.speed > c->speed && iabs(me.x - c->x) < 520) {        /* collision */
            int8_t side = me.x < c->x ? -1 : 1;
            me.speed = c->speed - (c->speed >> 2); me.x += side < 0 ? -140 : 140; c->speed += 12;
            crash(-side);
        }
    }
}

static void score(void)
{
    uint8_t i, j, p;
    if (!champ) return;
    points[0] += place; if (place == 1) wins++;
    for (i = 0; i < RIVALS; i++) {
        p = 1;
        for (j = 0; j < RIVALS; j++)
            if (j != i && (rv[j].lap > rv[i].lap || (rv[j].lap == rv[i].lap && rv[j].pos > rv[i].pos))) p++;
        if (p >= place) p++;
        points[i + 1] += p;
    }
}

static uint8_t champ_place(void)
{
    uint8_t i, p = 1;
    for (i = 1; i < 4; i++) if (points[i] < points[0] || (points[i] == points[0] && wins < 2)) p++;
    return p;
}

static void bend_step(const Car *c)
{
    int8_t target = CURVES[track][c->pos >> 10];
    if (curve < target) curve += target - curve > 1 ? 2 : 1;
    if (curve > target) curve -= curve - target > 1 ? 2 : 1;
}

enum { P_RESUME, P_OUTPUT, P_SFX, P_MUSIC, P_UNIT, P_QUIT, P_ROWS };

static uint8_t menu_changed;
static void pause_menu(void)
{
    if (hit) menu_changed = 1;
    int8_t d = (hit & J_RIGHT) ? 1 : (hit & J_LEFT) ? -1 : 0;
    uint8_t ok = hit & J_A, changed = 0;
    if (hit & J_UP)   { pause_row = pause_row ? pause_row - 1 : P_ROWS - 1; beep(0); }
    if (hit & J_DOWN) { pause_row = pause_row == P_ROWS - 1 ? 0 : pause_row + 1; beep(0); }
    if (pause_row == P_OUTPUT && (d || ok)) { opt_stereo ^= 1; crash(d < 0 ? -1 : 1); }
    if (pause_row == P_SFX && d && (int8_t)opt_sfx + d >= 0 && opt_sfx + d <= 10) { opt_sfx += d; changed = 1; }
    if (pause_row == P_MUSIC && d && (int8_t)opt_music + d >= 0 && opt_music + d <= 10) { opt_music += d; changed = 1; }
    if (pause_row == P_UNIT && (d || ok)) { opt_mph ^= 1; menu_changed = 1; beep(1); }   /* km/h or mph */
    if (changed) { if (!opt_music) silence_notes(); beep(1); }
    if ((hit & J_START) || (pause_row == P_RESUME && ok)) state = ST_RACE;
    else if ((hit & J_B) || (pause_row == P_QUIT && ok)) title_init();
}

static void update(void)                                  /* one step, 60 per second */
{
    uint16_t before;
    switch (state) {
    case ST_SPLASH:
        camz += 192; splash_t++;
        if (hit & (J_START | J_A)) { state = ST_TITLE; beep(1); }
        break;
    case ST_TITLE:
        camz += 192;
        if (hit & (J_LEFT | J_RIGHT)) {
            track += (hit & J_RIGHT) ? 1 : NTRK - 1; if (track >= NTRK) track -= NTRK;
            load_track(); beep(1);
        }
        if (hit & (J_UP | J_DOWN)) { car += (hit & J_DOWN) ? 1 : NCAR - 1; if (car >= NCAR) car -= NCAR; set_cars(); beep(1); }
        if (hit & J_B) {                       /* 1..10 laps, then championship */
            if (champ) { champ = 0; laps = 1; }
            else if (laps == 10) { champ = 1; laps = 3; }
            else laps++;
            beep(0);
        }
        if (hit & (J_START | J_A)) {
            if (champ) { stage = 0; wins = 0; memset(points, 0, sizeof points); track = 0; load_track(); }
            start_race();
        }
        break;
    case ST_COUNT:
        if (hit & J_UP) { cam_view = (cam_view + 1) & 3; beep(0); }
        if (--timer == 0) { state = ST_RACE; beep(1); }
        else if (timer == 60 || timer == 30) beep(0);
        break;
    case ST_RACE:
        if (hit & J_START) { state = ST_PAUSE; pause_row = 0; break; }
        if (hit & J_UP) { cam_view = (cam_view + 1) & 3; beep(0); }
        ticks += 2;
        if (ticks >= 60) {
            ticks = 0; secs++;
            if (secs >= 60) { secs = 0; mins++; }
        }
        before = me.pos;
        drive();
        move_rivals();
        camz += me.speed << 1;
        {
            uint8_t lap = me.lap;
            advance(&me, !air);
            if (me.lap != lap) {
                beep(1);
                if (me.lap >= laps) { state = ST_FINISH; timer = 0; fin_m = mins; fin_s = secs; fin_t = ticks; score(); }
            }
        }
        bend_step(&me);
        jumps(before);
        break;
    case ST_PAUSE:
        pause_menu();
        break;
    case ST_FINISH:
        timer++;
        if (me.speed > 120) me.speed -= 6;
        me.x -= me.x >> 3;
        air = 0; me.spin = 0;
        move_rivals();
        camz += me.speed << 1;
        advance(&me, 0); bend_step(&me);
        if (timer > 30 && (hit & J_START)) {
            if (champ && stage < NTRK - 1) { track = ++stage; load_track(); start_race(); }
            else if (champ && stage == NTRK - 1) { stage++; timer = 31; }      /* final table */
            else title_init();
        }
        break;
    }
}

/* ------------------------------------------------------------------ frame */
static int16_t shift_of[ROWS / 2];           /* horizontal position of the road centre */

static void road_tables(void)
{
    static int16_t bend[ROWS / 2];
    static uint8_t limits[ROWS / 2], bend_c = 255;
    uint8_t j, buf = front ^ 1;
    uint8_t c = curve < 0 ? -curve : curve;
    int16_t lat = 0, step = me.x >> 3, off, limit;
    uint8_t *out = scroll[buf];
    if (c != bend_c) {                       /* the multiplications only when the curve changes */
        bend_c = c;
        for (j = 0; j < ROWS / 2; j++) {
            bend[j] = (uint16_t)(BEND[j << 1] * c) >> 6;
            limits[j] = 168 - (((uint16_t)j * 30) >> 3);     /* never shows the wrapped copy */
        }
    }
    if (step > 300) step = 300;
    if (step < -300) step = -300;
    step = (step << 2) + step;               /* lateral shift per band, 8.8 */
    for (j = 0; j < ROWS / 2; j++) {
        off = (int8_t)((uint16_t)lat >> 8);
        lat += step;
        off = (curve < 0 ? bend[j] : -bend[j]) - off;
        limit = limits[j];
        if (off > limit) off = limit;
        else if (off < -limit) off = -limit;
        shift_of[j] = off;
        *out = (uint8_t)off - 48;
        out += 2;
    }
}

/* screen column of lateral position x at road line n (1..88) */
static int16_t screen_x(int16_t x, uint8_t n)
{
    int16_t v = (x >> 6) * n;                  /* x / 16 * n * 5 / 512 */
    v >>= 3;
    return 80 + shift_of[(uint8_t)(n - 1) >> 2] + (((v << 2) + v) >> 4);
}

static void scenery(void)
{
    uint8_t i = me.next, k, shown = 0, total = NOBST[track];
    const Obst *o;
    if (i >= total) i = 0;
    o = &OBSTS[track][i];
    for (k = 0; k < 10 && shown < 4; k++, i++, o++) {
        uint16_t dist;
        uint8_t n, y, t, sx;
        int16_t x;
        if (i >= total) { i = 0; o = &OBSTS[track][0]; }
        dist = o->pos - me.pos;
        if (o->pos < me.pos) dist += LAP;
        if (dist >= 1900) break;
        n = LINE_OF_Z[(uint8_t)((dist > cam_zoom ? dist - cam_zoom : 0) >> 3)];
        x = screen_x(o->x, n);
        if ((uint16_t)(x + 4) > 168) continue;
        shown++;
        if (n >= 22) { picture(x, HORIZON + n, 2, 1, T_PROP(o->kind), 0, 0x10); continue; }
        y = HORIZON + n - 16; sx = (uint8_t)x - 4; t = T_PROP(o->kind) + 4;
        if (nspr >= MAX_SPR || (int16_t)(x - 4) <= -8 || x - 4 >= 160 || y <= 40) continue;
        set_sprite_tile(nspr, t);
        move_sprite(nspr, (uint8_t)(sx + SPR_DX), (uint8_t)(y + SPR_DY));
        nspr++;
    }
}

static uint8_t text_state = 255, text_new;

static void build(void)
{
    uint8_t i;
    int16_t x;
    nspr = 0;
    road_tables();
    if (state != text_state || !(pictures & 3) || menu_changed || (hit_now && state == ST_TITLE)) {
    menu_changed = 0; hit_now = 0;
    text_state = state; text_new = 1;
    memset(text, ' ', sizeof text);

    if (state == ST_SPLASH) {
        center(0, "BAJA CHALLENGE");
        center(2, "CORRIDA OFF-ROAD");
        if (pictures & 4) center(4, "APERTE START");
        center(6, "COPYRIGHT 2026");
    } else if (state == ST_TITLE) {
        center(0, "BAJA CHALLENGE");
        print(0, 2, "<"); print(19, 2, ">"); center(2, NAMES[track]);
        center(3, CAR_NAMES[car]);
        if (champ) center(4, "B: CAMPEONATO");
        else { print(4, 4, "B: VOLTAS"); number(14, 4, laps, 2); }
        center(5, "BAIXO: FREIO MAO");
        if (pictures & 4) center(6, "CIMA: CAMERA");
    } else if (state == ST_PAUSE) {
        center(0, "PAUSA");
        center(1, "CONTINUAR");
        print(3, 2, "SOM:"); print(10, 2, opt_stereo ? "ESTEREO" : "MONO");
        print(3, 3, "EFEITOS:"); number(14, 3, opt_sfx, 2);
        print(3, 4, "MUSICA:"); number(14, 4, opt_music, 2);
        print(3, 5, "VELOC.:"); print(11, 5, opt_mph ? "MPH" : "KM/H");
        center(6, "MENU PRINCIPAL");
        print(pause_row == P_RESUME ? 3 : pause_row == P_QUIT ? 1 : 1, 1 + pause_row, ">");
    } else {
        print(0, 0, "VOLTA"); number(6, 0, me.lap >= laps ? laps : me.lap + 1, 2); text[0][8] = '/'; number(9, 0, laps, 2);
        if (state == ST_FINISH) show_time(13, 0, fin_m, fin_s, fin_t);
        else show_time(13, 0, mins, secs, ticks);
        print(0, 1, "POS"); number(4, 1, place, 1); print(5, 1, "/4");
        number(13, 1, opt_mph ? (uint16_t)((uint32_t)me.speed * 159 >> 9) : me.speed >> 1, 3); print(17, 1, opt_mph ? "MPH" : "KMH");
        if (dash_on) {                                  /* inside the car: revs and a wheel that turns */
            uint8_t n = (uint8_t)(me.speed >> 5), q;
            if (n > 7) n = 7;
            print(0, 2, "RPM");
            for (q = 0; q < 7; q++) text[2][4 + q] = q < n + (me.speed ? 1 : 0) ? '=' : '.';
            text[4][9 + steer_vis] = '^';
            print(8, 5, "(-O-)");
        }
        if (state == ST_COUNT) number(10, 3, timer > 60 ? 3 : timer > 30 ? 2 : 1, 1);
        else if (state == ST_FINISH) {
            if (champ && stage == NTRK) {
                center(3, "CAMPEONATO"); print(5, 4, "FINAL: P"); number(13, 4, champ_place(), 1);
            } else center(3, place == 1 ? "VITORIA!" : "CHEGADA!");
            if (timer > 30) center(5, "APERTE START");
        } else if (me.spin) center(3, "BATIDA!");
        else if (offroad) center(3, "FORA DA PISTA");
        else if (air) center(3, "NO AR!");
        else if (!mins && !secs) center(3, "JA!");
        else if (me.lap == laps - 1 && me.pos < 1500) center(3, "ULTIMA VOLTA");
    }
    }
    if (state == ST_SPLASH) {                          /* start screen: cars spinning, one after the other */
        uint8_t c = (splash_t >> 8) & 3, k = (splash_t >> 4) & 7, f = k, flip = 0;
        if (k > 4) f = 12 - k;
        load_big(c, f);
        picture(80, 136, 4, 2, T_BIG(c), flip, 0);
    } else if (state == ST_TITLE) {
        load_big(0, 0);
        draw_car(80, 136, 88, 0, 0);
    }

    if (state > ST_TITLE) {
        /* player first (in front), then the rivals */
        x = 80 + ((pad & J_LEFT) ? -2 : (pad & J_RIGHT) ? 2 : 0);
        if (me.spin) {          /* turns, slowing down, ending straight */
            uint8_t k = (me.spin >> 1) & 7, f, flip = 0;
            if (k && spin_dir) k = 8 - k;
            f = k;
            if (k > 4) f = 12 - k;               /* 5,6,7 -> mirrored 135,90,45 */
            load_big(0, f);
            if (cam_drop < 50) picture(x, 140 + cam_drop, 4, 2, T_BIG(0), flip, 0);
        } else {
            int16_t y = 140;
            if (air) y -= (uint16_t)(air * (uint8_t)(air_len - air)) >> 4;
            else if (me.speed > 60) y -= (frame & 1);
            load_big(0, 0);
            if (cam_drop < 50) draw_car(x, y + cam_drop, 88, 0, 0);
        }
        for (i = 0; i < RIVALS; i++) {
            Car *c = &rv[i];
            int16_t dist;
            uint8_t n;
            if (c->lap == me.lap) { if (c->pos < me.pos) continue; dist = c->pos - me.pos; }
            else if (c->lap == me.lap + 1 && c->pos < me.pos) dist = c->pos + (LAP - me.pos);
            else continue;
            if (dist < 0 || dist >= 1900) continue;
            n = LINE_OF_Z[(dist > cam_zoom ? dist - cam_zoom : 0) >> 3];
            x = screen_x(c->x, n);
            if (c->spin & 4) x += 2;                      /* shakes while stuck */
            if (n >= 60) load_big(c->car, 0);
            draw_car(x, HORIZON + n, n, c->car, 0x10);
        }
        scenery();
    }
    for (i = nspr; i < last_spr; i++) move_sprite(i, 0, GG_HIDE);
    last_spr = nspr;
}

/* 10 s intro: 40 pictures of 112x64 on the background, double buffered; sound is the start of the dunes song,
   fading in and out. Start or button 1 skips. */
static void intro(void)
{
    uint8_t f, i, x, y, level = opt_music, w[28], buf = 0, first = 1;
    uint16_t start, last, base, map;
    static const uint8_t zero[32] = { 0 };
    const uint8_t *d;
    map = (uint16_t)(shadow_VDP_R2 & 0x0E) << 10;
    for (y = 0; y < 28; y++) for (x = 0; x < 64; x += 32) vram_copy(map + y * 64u + x, zero, 32);
    vram_copy(0, zero, 32);
    for (i = 0; i < 64; i++) hide_sprite(i);
    shadow_OAM[0] = 0xD0;                 /* end of the sprite list */
    for (i = 0; i < 16; i++) colour(i, 0);
    SHOW_BKG; DISPLAY_ON;
    set_interrupts(VBL_IFLAG); enable_interrupts();
    start = last = sys_time;
    for (f = 0; f < 40; f++) {
        SWITCH_ROM2(6 + (f >> 2));
        d = INTRO_AT[f >> 2] + 0x4000 + (uint16_t)(f & 3) * 3616u;   /* linked at 0x4000, read in slot 2 */
        base = buf ? 256 : 1;      /* the name table may sit at 0x1800: stay clear of it */
        SWITCH_ROM2(6 + (f >> 2));
        set_bkg_native_data(base, 112, d + 32);
        do {
            uint16_t t, now;
            vsync(); now = sys_time; t = now - start;
            opt_music = t < 90 ? t / 9 : t > 510 ? (t >= 600 ? 0 : (600 - t) / 9) : 10;
            sequence(1, now - last); sound_tick(); last = now;
        } while ((uint16_t)(sys_time - start) < (uint16_t)f * 15u);
        SWITCH_ROM2(6 + (f >> 2));
        for (i = 0; i < 16; i++) colour(i, d[i << 1] | (uint16_t)d[(i << 1) + 1] << 8);
        for (y = 0; y < 8; y++) {
            for (x = 0; x < 14; x++) { w[x << 1] = (uint8_t)(base + y * 14 + x); w[(x << 1) + 1] = (base + y * 14 + x) >> 8; }
            vram_copy(map + (y + 8) * 64u + 18, w, 28);
        }
        buf ^= 1;
        i = joypad();
        if (!first && (i & (J_START | J_A))) break;
        first = 0;
    }
    shadow_OAM[0] = 0xC0; opt_music = level; song = 255; silence_notes(); sound_init();
    DISPLAY_OFF;
    for (y = 0; y < 28; y++) for (x = 0; x < 64; x += 32) vram_copy(map + y * 64u + x, zero, 32);
}

void main(void)
{
    uint8_t i;
    DISPLAY_OFF;
    sound_init();
    intro();
    set_sprite_palette(0, 1, SPR_PAL);
    set_bkg_native_data(0, BG_COUNT, BG_TILES);
    set_cars();
    for (i = 0; i < 11; i++) set_bkg_tiles(0, 7 + i, 32, 1, ROAD_MAP[i]);
    memset(shadow, 0, sizeof shadow);
    SPRITES_8x16;
    sound_init();
    title_init();
    state = ST_SPLASH;
    build();
    flush_text();
    CRITICAL { add_VBL(frame_isr); add_LCD(line_isr); __WRITE_VDP_REG(VDP_R10, 36); }
    set_interrupts(VBL_IFLAG | LCD_IFLAG);
    SHOW_BKG; SHOW_SPRITES; DISPLAY_ON;
    for (;;) {
        static uint16_t last;
        uint8_t steps;
        static uint8_t owed, hit_keep;
        do vsync(); while ((uint16_t)(sys_time - last) < 2);  /* up to 30 pictures a second */
        steps = sys_time - last > 6 ? 6 : sys_time - last;
        last = sys_time;
        pictures++;
        front ^= 1;                      /* show the road computed last time */
        cur_scroll = scroll[front];
        if (state != ST_PAUSE) { cycle_road(); lightning(); }
        if (text_new) { flush_text(); text_new = 0; }
        pad = joypad(); hit_keep |= pad & ~prev; hit = hit_keep; prev = pad; if (hit) hit_now = 1;
        owed += steps;
        while (owed >= 2) { owed -= 2; frame++; update(); hit_keep = 0; hit = 0; }
        glide_camera();
        sound(steps);
        build();
#ifdef FPS
        { static uint8_t n, shown; static uint16_t t0; n++; if ((uint16_t)(sys_time - t0) >= 120) { shown = n >> 1; n = 0; t0 = sys_time; } print(2, 4, "FPS"); number(6, 4, shown, 2); { static uint8_t was; if (was != shown || !(pictures & 3)) { was = shown; text_new = 1; } } }
#endif
    }
}
