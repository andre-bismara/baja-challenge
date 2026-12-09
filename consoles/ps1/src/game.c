/* BAJA CHALLENGE - race logic and 3D renderer (integer only, for the 33 MHz PS1). */
#include "platform.h"
#include "tables.h"
#include "dados.h"
#ifdef PC_CARS
#include "pc/malhas.h"             /* experimental: PC car models, decimated (consoles/comum/gen_pc.py) */
#elif defined(HIDETAIL)
#include "hd/malhas.h"            /* denser car meshes for the Android build */
#else
#ifdef N64_TEX
#include "malhas_n64.h"
#else
#include "malhas.h"
#endif
#endif

#define UI_R        (SCREEN_W - 320)      /* extra width of the 16:9 view: shift right-anchored UI */
#define UI_C        (UI_R / 2)            /* ... and centred UI */
#define K           PIXEL_K
#ifdef HIDETAIL
typedef long long Wide;                   /* the finer vertex grid needs 64-bit products */
#define SUBDIV      2                     /* each road segment is drawn as two */
#define NSTRIP      5                     /* lateral road strips */
#else
typedef int Wide;
#define SUBDIV      1
#define NSTRIP      3
#endif

#ifdef PS2_GS      /* the EE has no 64-bit divide (very slow in software) but a fast single-precision FPU */
#define MULDIV(a, b, c) ((int)((float)(a) * (float)(b) / (float)(c)))
#else
#define MULDIV(a, b, c) ((int)((Wide)(a) * (b) / (c)))
#endif
#define PROJ(v, z)  MULDIV(v, focalNow * K, z)

#ifdef SKY_IMAGE
#define PC_ROAD     1
#else
#define PC_ROAD     0
#endif
#define SEGS        256       /* track segments per lap */
#define SEG_LEN     1000      /* sub-units of progress per segment */
#define TRACK_LEN   (SEGS * SEG_LEN)
#define ROAD_W      (TRACKS[trackNo].half)
#define WALL_X      (ROAD_W * 2)      /* the car cannot go further than this */
#ifdef PS2_GS
#define DRAW_DIST   44
#elif defined(HIDETAIL)
#define DRAW_DIST   52
#elif defined(PS1_HW)          /* PS1: shorter view distance to hold 30 fps */
#define DRAW_DIST   16
#else
#define DRAW_DIST   36
#endif
#define FOCAL       200
static int focalNow = FOCAL;         /* wider view at speed (1.4.1): set every frame in game_render */
#define NEAR_Z      80
#define LAPS        numLaps          /* chosen on the start screen (1.5.0), 1..10 */
#define NTRACKS     5
#define NCARS       6
#define TURBO_CAR(k) ((k) == 3 || (k) == 4)    /* Lobo and Falcao have the turbo */
#define RIVALS      3
#define FPS         30

typedef struct { int x, y, z; } Vec;
typedef struct { unsigned char r, g, b; } Color;

typedef struct {
    const char *name;
    int half;
    Color sky1, sky2, sun, ground1, ground2, road1, road2, edge1, edge2, prop, glow;
} Track;

static const Track TRACKS[NTRACKS] = {
    { "DUNAS DO SERTAO", HALF0, {70,70,170}, {245,185,130}, {255,225,110}, {228,196,140}, {214,180,122},
      {103,62,32}, {94,56,28}, {240,240,240}, {205,35,35}, {60,110,50}, {150,105,65} },
    { "TRILHA DA MATA", HALF1, {60,125,200}, {175,215,190}, {255,255,200}, {72,128,52}, {60,112,44},
      {113,106,97}, {100,93,83}, {240,240,240}, {205,35,35}, {30,92,34}, {80,58,38} },
    { "CANION VERMELHO", HALF2, {90,60,130}, {235,160,105}, {255,195,80}, {166,82,52}, {150,70,42},
      {235,161,108}, {231,157,108}, {240,224,196}, {165,35,20}, {135,55,35}, {110,60,40} },
    /* 1.5.0: night city (lit buildings) and post-apocalyptic ruins (lightning) */
    { "NEON DA CIDADE", HALF3, {6,8,30}, {52,34,86}, {210,220,255}, {30,32,42}, {24,26,36},
      {52,54,62}, {46,48,56}, {235,235,235}, {255,170,40}, {70,84,110}, {255,205,95} },
    { "RUINAS DO APOCALIPSE", HALF4, {26,14,18}, {150,66,38}, {255,110,45}, {72,58,48}, {62,50,42},
      {84,78,72}, {76,70,64}, {205,195,175}, {120,40,28}, {64,54,46}, {255,110,30} },
};

typedef struct {
    int s;        /* distance travelled since the start line (can exceed one lap) */
    int x;        /* lateral offset */
    int speed;    /* sub-units per frame x 1 */
    int finish;   /* race time in frames, 0 = still racing */
    int lane, top, kind;
    int air, vair, rsp;
    int spin, dir, safe;  /* crash: (spin unused since 1.4.1), side the car bounces to, grace frames */
    int slide;            /* sideways distance still to travel after a crash */
    Color col;
} Car;

enum { ST_SPLASH, ST_TITLE, ST_COUNT, ST_RACE, ST_PAUSE, ST_FINISH, ST_CHAMP, ST_INTRO };
#ifdef INTRO_VIDEO
static int introTick;
#endif

/* Four camera views, switched with BTN_CAM: 0 behind, 1 behind and closer, 2 inside the car,
   3 track only (no car in sight). Each view is a row of numbers; the camera glides between
   rows a little every game step instead of cutting. */
enum { CAM_REAR, CAM_NEAR, CAM_INSIDE, CAM_TRACK, CAM_COUNT };
/* distance behind the car (in track units, about 0.4 world units each), height, share of the car's sideways offset (/256), dashboard hide (px) */
static const short VIEWS[CAM_COUNT][4] = { {1500, 330, 192, 90}, {950, 160, 224, 90},
                                           {-40, 92, 256, 0}, {-300, 150, 256, 90} };
static const short VIEW_TITLE[4] = {1500, 220, 192, 90};   /* car selection screen */
static const short VIEW_SPLASH[4] = {1300, 150, 256, 90};  /* spinning car on the start screen */
static int  camView, vBack = 1500, vUp = 220, vLat = 192, vDash = 90;
static int  splashTick, yawExtra, rpmNow, gearNow = 1, optMph;

static Vec  path[SEGS];
static Car  player, rival[RIVALS];
static int  state, trackNo, timer, raceTime, lapStart, bestLap, lastLap, curLap;
static int  boost, boosting, prevButtons, frameCount, place, steerAnim;
static Vec  cam;
static int  carNo, accFrac, offroad;
static int  numLaps = 3, gameMode, champStage;      /* gameMode 0 = free race, 1 = championship */
static unsigned char champPos[RIVALS + 1][NTRACKS];  /* finishing place of each car (0 = player) in every race */
static int  champTime[RIVALS + 1];
static int  flashT, boltT, boltX, boltSeed, lightWait = 90;   /* lightning on the ruins track */
static int  camSin, camCos;
static int  optStereo = 1, optSfx = 8, optMusic = 8, pauseRow;
#define SPIN_FRAMES 40

static int isin(int a) { return SIN_TAB[a & 1023]; }
static int icos(int a) { return SIN_TAB[(a + 256) & 1023]; }
static int iabs(int a) { return a < 0 ? -a : a; }
static int clampi(int v, int lo, int hi) { return v < lo ? lo : v > hi ? hi : v; }

static int ease(int cur, int to)   /* moves 3/16 of the way, at least one unit */
{
    int d = to - cur, st = d * 3 / 16;
    if (!st) st = d > 0 ? 1 : d < 0 ? -1 : 0;
    return cur + st;
}

static void build_track(void)
{
    int i;
    for (i = 0; i < SEGS; i++) {
        path[i].x = TRACK_XYZ[trackNo][i][0] * 4;
        path[i].y = TRACK_XYZ[trackNo][i][1];
        path[i].z = TRACK_XYZ[trackNo][i][2] * 4;
    }
}

static int height_at(int s);

/* Centre of the road and the unit "right" vector at distance s. */
static void track_at(int s, Vec *pos, int *rx, int *rz)
{
    int i, f, j, k, dx, dz, len, ax, az;
    s %= TRACK_LEN; if (s < 0) s += TRACK_LEN;
    i = s / SEG_LEN; f = s % SEG_LEN; j = (i + 1) % SEGS; k = (i + SEGS - 1) % SEGS;
    pos->x = path[i].x + (path[j].x - path[i].x) * f / SEG_LEN;
    pos->y = path[i].y + (path[j].y - path[i].y) * f / SEG_LEN;
    pos->z = path[i].z + (path[j].z - path[i].z) * f / SEG_LEN;
    /* direction, blended between neighbours so the camera turns smoothly */
    ax = path[j].x - path[k].x; az = path[j].z - path[k].z;
    k = (i + 2) % SEGS;
    dx = ax + (path[k].x - path[i].x - ax) * f / SEG_LEN;
    dz = az + (path[k].z - path[i].z - az) * f / SEG_LEN;
    len = iabs(dx) > iabs(dz) ? iabs(dx) + iabs(dz) * 3 / 8 : iabs(dz) + iabs(dx) * 3 / 8;
    if (len == 0) len = 1;
    *rx = dz * 4096 / len;
    *rz = -dx * 4096 / len;
}

static int height_at(int s) { Vec p; int a, b; track_at(s, &p, &a, &b); return p.y; }

/* Heading (0..1023) of the track at segment i, used for curve force. */
static int curve_at(int s)
{
    Vec p; int ax, az, bx, bz;
    track_at(s, &p, &ax, &az);
    track_at(s + SEG_LEN * 3, &p, &bx, &bz);
    return (int)(((long)bx * az - (long)bz * ax) >> 12); /* >0: right-hand bend */
}

/* ------------------------------------------------------------------ projection */

static Vec to_view(int x, int y, int z)
{
    Vec v; int dx = x - cam.x, dz = z - cam.z;
    v.x = (dx * camCos - dz * camSin) >> 12;
    v.z = (dx * camSin + dz * camCos) >> 12;
    v.y = y - cam.y;
    return v;
}

static int clip_edge(const Point *in, int n, Point *out, int axis, int limit, int keepLess)
{
    int i, m = 0;
    for (i = 0; i < n; i++) {
        Point a = in[i], b = in[(i + 1) % n];
        int va = axis ? a.y : a.x, vb = axis ? b.y : b.x;
        int ia = keepLess ? va <= limit : va >= limit;
        int ib = keepLess ? vb <= limit : vb >= limit;
        if (ia) out[m++] = a;
        if (ia != ib) {
            Point c, t;
            if (va > vb) { int k = va; va = vb; vb = k; t = a; a = b; b = t; }
            if (axis) { c.y = limit; c.x = a.x + MULDIV(b.x - a.x, limit - va, vb - va); }
            else      { c.x = limit; c.y = a.y + MULDIV(b.y - a.y, limit - va, vb - va); }
            out[m++] = c;
        }
    }
    return m;
}

/* Polygon in fine units (K per logical pixel), clipped to the screen. */
static void poly2dk(const Point *p, int n, Color c)
{
    Point a[16], b[16];
    int i, all = 0, any = 15;
    for (i = 0; i < n; i++) {                /* most polygons are fully on or fully off the screen */
        int o = (p[i].x < 0) | ((p[i].x > SCREEN_W * K) << 1) | ((p[i].y < 0) << 2) | ((p[i].y > SCREEN_H * K) << 3);
        all |= o; any &= o;
    }
    if (any) return;
    if (!all) { gfx_poly(p, n, c.r, c.g, c.b); return; }
    n = clip_edge(p, n, a, 0, 0, 0);                if (n < 3) return;
    n = clip_edge(a, n, b, 0, SCREEN_W * K, 1);     if (n < 3) return;
    n = clip_edge(b, n, a, 1, 0, 0);                if (n < 3) return;
    n = clip_edge(a, n, b, 1, SCREEN_H * K, 1);     if (n < 3) return;
    gfx_poly(b, n, c.r, c.g, c.b);
}

#ifdef GOURAUD     /* N64: car faces with per-corner light (Gouraud) through the RDP (light ramp texture) */
void gfx_poly_g(const Point *p, int n, int r, int g, int b, const unsigned char *light);
static void poly2dk_g(const Point *p, int n, const Face *f)
{
    int i, all = 0, any = 15, avg = 0;
    for (i = 0; i < n; i++) {
        int o = (p[i].x < 0) | ((p[i].x > SCREEN_W * K) << 1) | ((p[i].y < 0) << 2) | ((p[i].y > SCREEN_H * K) << 3);
        avg += f->s[i]; all |= o; any &= o;
    }
    if (any) return;
    if (!all) { gfx_poly_g(p, n, f->r, f->g, f->bl, f->s); return; }
    {   /* partly off screen: clipped flat with the mean light */
        Color col; avg /= n;
        col.r = (unsigned char)(f->r * avg > 32640 ? 255 : f->r * avg >> 7);
        col.g = (unsigned char)(f->g * avg > 32640 ? 255 : f->g * avg >> 7);
        col.b = (unsigned char)(f->bl * avg > 32640 ? 255 : f->bl * avg >> 7);
        poly2dk(p, n, col);
    }
}
#endif

/* Polygon in logical pixels (backdrop, dashboard). */
static void poly2d(const Point *p, int n, Color c)
{
    Point q[16]; int i;
    for (i = 0; i < n && i < 16; i++) { q[i].x = p[i].x * K; q[i].y = p[i].y * K; }
    poly2dk(q, n, c);
}

/* Draws a view-space convex polygon (up to 4 corners) with near-plane clipping. */
static void poly3d(const Vec *v, int n, Color c)
{
    Vec o[8]; Point p[8]; int i, m = 0, behind = 0;
    for (i = 0; i < n; i++) behind += v[i].z < NEAR_Z;
    if (behind == n) return;
    if (!behind) { for (; m < n; m++) o[m] = v[m]; }
    else for (i = 0; i < n; i++) {
        Vec a = v[i], b = v[(i + 1) % n];
        int ia = a.z >= NEAR_Z, ib = b.z >= NEAR_Z;
        if (ia) o[m++] = a;
        if (ia != ib) {
            Vec q, t; int num, den;
            if (a.z > b.z) { t = a; a = b; b = t; }
            num = NEAR_Z - a.z; den = b.z - a.z;
            q.x = a.x + (b.x - a.x) * num / den;
            q.y = a.y + (b.y - a.y) * num / den;
            q.z = NEAR_Z;
            o[m++] = q;
        }
    }
    if (m < 3) return;
    for (i = 0; i < m; i++) {
        p[i].x = clampi(SCREEN_W * K / 2 + PROJ(o[i].x, o[i].z), -8000 * K, 8000 * K);
        p[i].y = clampi(SCREEN_H * K / 2 - PROJ(o[i].y, o[i].z), -8000 * K, 8000 * K);
    }
    poly2dk(p, m, c);
}

static void quad3d(Vec a, Vec b, Vec c, Vec d, Color col)
{
    Vec v[4]; v[0] = a; v[1] = b; v[2] = c; v[3] = d;
    poly3d(v, 4, col);
}

static Color fade(Color c, Color to, int k) /* k: 0 = c, 256 = to */
{
    Color r;
    r.r = c.r + (to.r - c.r) * k / 256;
    r.g = c.g + (to.g - c.g) * k / 256;
    r.b = c.b + (to.b - c.b) * k / 256;
    return r;
}

/* Anti-shimmer (1.4.0): the alternating stripe colours (and the sampled road texture) are blended with their
   average as they get far away, so thin distant stripes stop flickering between frames. m: 0..256. */
static Color mixc(Color a, Color b, int m)
{
    Color r = {(a.r * (256 - m) + b.r * m) >> 8, (a.g * (256 - m) + b.g * m) >> 8, (a.b * (256 - m) + b.b * m) >> 8};
    return r;
}
static Color avgc(Color a, Color b) { Color r = {(a.r + b.r) >> 1, (a.g + b.g) >> 1, (a.b + b.b) >> 1}; return r; }

/* ------------------------------------------------------------------ font */

static const char FONT_CHARS[] = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789:/.-<>!+'";
static const unsigned char FONT[][7] = {
 {14,17,17,31,17,17,17},{30,17,17,30,17,17,30},{14,17,16,16,16,17,14},{30,17,17,17,17,17,30},
 {31,16,16,30,16,16,31},{31,16,16,30,16,16,16},{14,17,16,23,17,17,15},{17,17,17,31,17,17,17},
 {14,4,4,4,4,4,14},{7,2,2,2,2,18,12},{17,18,20,24,20,18,17},{16,16,16,16,16,16,31},
 {17,27,21,21,17,17,17},{17,25,21,19,17,17,17},{14,17,17,17,17,17,14},{30,17,17,30,16,16,16},
 {14,17,17,17,21,18,13},{30,17,17,30,20,18,17},{15,16,16,14,1,1,30},{31,4,4,4,4,4,4},
 {17,17,17,17,17,17,14},{17,17,17,17,17,10,4},{17,17,17,21,21,27,17},{17,17,10,4,10,17,17},
 {17,17,10,4,4,4,4},{31,1,2,4,8,16,31},
 {14,17,19,21,25,17,14},{4,12,4,4,4,4,14},{14,17,1,6,8,16,31},{30,1,1,14,1,1,30},
 {2,6,10,18,31,2,2},{31,16,30,1,1,17,14},{6,8,16,30,17,17,14},{31,1,2,4,8,8,8},
 {14,17,17,14,17,17,14},{14,17,17,15,1,2,12},
 {0,4,0,0,0,4,0},{1,1,2,4,8,16,16},{0,0,0,0,0,0,4},{0,0,0,31,0,0,0},
 {2,4,8,16,8,4,2},{8,4,2,1,2,4,8},{4,4,4,4,4,0,4},{0,4,4,31,4,4,0},{4,4,0,0,0,0,0}
};

static int str_len(const char *s) { int n = 0; while (s[n]) n++; return n; }

static void text(int x, int y, const char *s, int scale, int r, int g, int b)
{
    for (; *s; s++, x += 6 * scale) {
        int g_i = 0, row, col;
        if (*s == ' ') continue;
        while (FONT_CHARS[g_i] && FONT_CHARS[g_i] != *s) g_i++;
        if (!FONT_CHARS[g_i]) continue;
        for (row = 0; row < 7; row++) {
            int bits = FONT[g_i][row];
            for (col = 0; col < 5; col++) {
                int run = 0;
                while (col + run < 5 && (bits & (16 >> (col + run)))) run++;
                if (run) {
                    gfx_rect(x + col * scale, y + row * scale, run * scale, scale, r, g, b);
                    col += run;
                }
            }
        }
    }
}

static void text_shadow(int x, int y, const char *s, int scale, int r, int g, int b)
{
    text(x + 1, y + 1, s, scale, 0, 0, 0);
    text(x, y, s, scale, r, g, b);
}

static void text_center(int y, const char *s, int scale, int r, int g, int b)
{
    text_shadow((SCREEN_W - (str_len(s) * 6 - 1) * scale) / 2, y, s, scale, r, g, b);
}

static char *put_str(char *d, const char *s) { while (*s) *d++ = *s++; *d = 0; return d; }
static char *put_num(char *d, int v, int digits)
{
    char t[12]; int n = 0;
    do { t[n++] = '0' + v % 10; v /= 10; } while (v);
    while (n < digits) t[n++] = '0';
    while (n) *d++ = t[--n];
    *d = 0; return d;
}
static void put_time(char *d, int frames)
{
    int cs = frames * 100 / FPS;
    d = put_num(d, cs / 6000, 1); d = put_str(d, ":");
    d = put_num(d, cs / 100 % 60, 2); d = put_str(d, ".");
    put_num(d, cs % 100, 2);
}

/* ------------------------------------------------------------------ race logic */

static void set_car(Car *c, int kind)
{
    c->kind = kind;
    c->col.r = CARS[kind].r; c->col.g = CARS[kind].g; c->col.b = CARS[kind].b;
    c->s = 0; c->x = 0; c->speed = 0; c->finish = 0; c->air = 0; c->vair = 0; c->rsp = 0; c->spin = 0; c->safe = 0; c->dir = 1; c->slide = 0;
}

static void start_race(void)
{
    static const int SKILL[RIVALS] = {243, 233, 223};
    int i;
    build_track();
    set_car(&player, carNo);
    for (i = 0; i < RIVALS; i++) {
        set_car(&rival[i], (carNo + 1 + i * 2) % NCARS);
        rival[i].s = 900 + i * 800;
        rival[i].lane = (i & 1) ? ROAD_W / 2 : -ROAD_W / 2;
        rival[i].x = rival[i].lane;
        rival[i].top = CARS[rival[i].kind].top * SKILL[i] / 256;
    }
    state = ST_COUNT; timer = FPS * 3; raceTime = 0; lapStart = 0; bestLap = 0; lastLap = 0;
    curLap = 1; place = RIVALS + 1; accFrac = 0; offroad = 0; boosting = 0;
}

/* Jumps: when the ground drops faster than the car, it takes off. */
static void hop(Car *c, int before)
{
    int h0 = height_at(before), h1 = height_at(c->s);
    int ramp = (h0 - height_at(before - c->speed));        /* climb during the previous frame */
    int drop = (h1 - h0);
    if (!c->air && c->speed > 110 && ramp > 8 && ramp - drop > 14) { c->air = 1; c->vair = ramp; }
    if (c->air) {
        c->air += c->vair - drop;
        c->vair -= 7;
        if (c->air <= 0) {
            if (c == &player && c->vair < -20) { snd_hit(); c->speed -= c->speed / 16; }
            c->air = 0; c->vair = 0;
        }
    }
}

static int obst_s(const Obst *o) { return (int)(((long long)o->pos * TRACK_LEN) >> 16); }
static int obst_x(const Obst *o) { return o->lat * ROAD_W / 256; }
/* half width of the solid part, in game units */
static int obst_r(const Obst *o) { return o->kind ? 85 : 55; }

/* Running into a tree or a rock (front or side) stops the car and spins it. */
static void hit_obstacles(Car *c, int before, int oldX)
{
    int i, a = before % TRACK_LEN, moved = c->s - before;
    if (c->spin || c->safe || c->air > 90) return;
    for (i = 0; i < NOBST[trackNo]; i++) {
        const Obst *o = &OBSTS[trackNo][i];
        int d = obst_s(o) - a, ox = obst_x(o), reach = obst_r(o) + 70;
        if (d < -TRACK_LEN / 2) d += TRACK_LEN; else if (d > TRACK_LEN / 2) d -= TRACK_LEN;   /* lap wrap */
        if (d < -60 || d > moved + 60) continue;       /* only what the car really touches (car half length 60) */
        if (iabs(c->x - ox) >= reach) continue;
        c->dir = (oldX < ox) ? -1 : 1;                 /* which flank was hit */
        /* natural bump (1.4.1): lose most of the speed, slide off to the open side, never spin */
        c->speed = c->speed * 35 / 100; c->air = 0; c->vair = 0;
        c->s = before + (d > 60 ? d - 60 : 0);
        c->slide = ox + c->dir * (reach + 4) - c->x;
        c->safe = FPS * 2 / 3;
        if (c == &player) { snd_pan(-c->dir * 200); snd_hit(); accFrac = 0; boost = 0; }
        return;
    }
}

static void spin_tick(Car *c)
{
    if (c->slide) { int st = clampi(c->slide, -22, 22); c->x += st; c->slide -= st; }
    if (c->spin) { if (!--c->spin) c->safe = FPS * 3 / 2; }
    else if (c->safe) c->safe--;
}

/* Rivals steer around whatever is ahead of them. */
static int dodge(const Car *c, int want)
{
    int i, a = c->s % TRACK_LEN;
    for (i = 0; i < NOBST[trackNo]; i++) {
        const Obst *o = &OBSTS[trackNo][i];
        int d = obst_s(o) - a, ox = obst_x(o), reach = obst_r(o) + 130;
        if (d < 0) d += TRACK_LEN;
        if (d > 6000 || iabs(want - ox) >= reach) continue;
        want = ox > 0 ? ox - reach : ox + reach;
    }
    return want;
}

static void update_rivals(void)
{
    int i;
    for (i = 0; i < RIVALS; i++) {
        Car *c = &rival[i];
        int target = c->top - iabs(curve_at(c->s)) / 40, gap = c->s - player.s, before = c->s;
        if (gap > 12000) target -= 20;
        if (gap < -12000) target += 15;
        spin_tick(c);
        if (c->spin) target = 0;
        if (c->speed < target) c->speed += 2 + (frameCount & 1); else if (c->speed > 0) c->speed -= 2;
        if (c->spin) c->speed = 0;
        c->s += c->speed;
        hop(c, before);
        {
            int want = c->lane + ((100 * isin(c->s / 100 + i * 170)) >> 12);
            int ox = c->x;
            want = dodge(c, want);
            if (!c->spin) c->x += clampi(want - c->x, -14, 14);
            hit_obstacles(c, before, ox);
        }
        if (!c->finish && c->s >= TRACK_LEN * LAPS) c->finish = raceTime;
        if (!player.finish && !player.air && !c->air && !player.spin && !c->spin && iabs(c->s - player.s) < 480 && iabs(c->x - player.x) < 190) {
            int push = player.x < c->x ? -1 : 1;
            player.x += push * 28;
            c->x -= push * 14;
            if (player.s < c->s && player.speed > c->speed - 20) {
                player.speed = c->speed * 3 / 4; c->speed += 12; snd_pan((c->x - player.x) * 2); snd_hit();
            }
        }
    }
}

static void drive_player(int btn)
{
    const CarDef *d = &CARS[carNo];
    int steer = 0, limit, curve, rate, before = player.s, oldX = player.x, hand = (btn & BTN_BOOST) != 0;
    int braking = (btn & BTN_BRAKE) != 0;
    spin_tick(&player);
    if (player.spin) { player.speed = 0; boosting = 0; steerAnim = 0; return; }
    if (braking) btn &= ~BTN_ACCEL;                   /* the brake wins */
    if (btn & BTN_LEFT) steer--;
    if (btn & BTN_RIGHT) steer++;
    steerAnim += clampi(steer * 8 - steerAnim, -2, 2);

    offroad = !player.air && iabs(player.x) > ROAD_W;
    limit = offroad ? d->top * 72 / 100 : d->top;
    if (TURBO_CAR(carNo)) {                           /* Lobo's and Falcao's turbo */
        if ((btn & BTN_ACCEL) && player.speed > 180) { if (boost < 100) boost += 2; }
        else if (boost > 0) boost -= 4;
        if (boost < 0) boost = 0;
        if (!offroad) limit += boost / 5;
    } else boost = 0;
    boosting = TURBO_CAR(carNo) && boost > 90;

    if (!player.air) {
        if (braking) player.speed -= 7;
        else if (btn & BTN_ACCEL) {
            accFrac += d->acc + boost / 10;
            while (accFrac >= 16) { accFrac -= 16; if (player.speed < limit) player.speed++; }
        } else player.speed -= 2;
        if (hand) player.speed -= 3;
        if (player.speed > limit) player.speed -= 4;
        curve = curve_at(player.s);
        rate = d->steer + (hand ? 14 : 0);
        player.x += steer * (rate / 3 + player.speed * rate / 500) * (player.speed > 0);
        /* outward push of the bend: grows with the square of the speed and is
           always weaker than the steering, much weaker while braking */
        {
            int grip = rate / 3 + player.speed * rate / 500;
            int fast = clampi(player.speed * 256 / d->top, 0, 280);
            int most = grip * ((fast * fast) >> 8) / 256 * (braking ? 30 : (btn & BTN_ACCEL) ? 72 : 50) / 100;
            int push = (curve * player.speed / 6400) * d->slide / 128;
            player.x -= clampi(push, -most, most) * (player.speed > 0);
        }
    }
    if (iabs(player.x) > WALL_X) {
        player.x = player.x < 0 ? -WALL_X : WALL_X;
        if (player.speed > 110) player.speed -= 12;
    }
    player.speed = clampi(player.speed, 0, 420);
    player.s += player.speed;
    hop(&player, before);
    hit_obstacles(&player, before, oldX);
    if (offroad && player.speed > 60 && !(frameCount & 7)) { snd_pan(player.x > 0 ? 180 : -180); snd_drum(3); }
}

static void update_place(void)
{
    int i, p = 1;
    for (i = 0; i < RIVALS; i++)
        if (rival[i].finish ? (!player.finish || rival[i].finish < player.finish)
                            : (!player.finish && rival[i].s > player.s)) p++;
    place = p;
}

/* ---- championship (1.5.0): the best average finishing place over the five tracks wins ---- */
static int car_rank(int id)                 /* place of car id (0 = player, 1..3 = rivals) right now */
{
    const Car *c = id ? &rival[id - 1] : &player;
    int i, p = 1;
    for (i = 0; i <= RIVALS; i++) {
        const Car *o = i ? &rival[i - 1] : &player;
        if (o == c) continue;
        if (c->finish ? (o->finish && o->finish < c->finish) : (o->finish || o->s > c->s)) p++;
    }
    return p;
}
static void champ_record(void)
{
    int i;
    for (i = 0; i <= RIVALS; i++) {
        const Car *c = i ? &rival[i - 1] : &player;
        champPos[i][champStage] = (unsigned char)car_rank(i);
        champTime[i] += c->finish ? c->finish : raceTime;
    }
}
static int champ_avg(int id)                /* average place x 100 over the races run so far */
{
    int i, sum = 0, n = champStage + 1;
    for (i = 0; i < n; i++) sum += champPos[id][i];
    return sum * 100 / n;
}
static int champ_wins(int id) { int i, w = 0; for (i = 0; i <= champStage; i++) w += champPos[id][i] == 1; return w; }
static int champ_better(int a, int b)       /* does car a rank above car b? */
{
    int x = champ_avg(a), y = champ_avg(b);
    if (x != y) return x < y;
    if (champ_wins(a) != champ_wins(b)) return champ_wins(a) > champ_wins(b);
    return champTime[a] < champTime[b];
}
static void champ_reset(void)
{
    int i, j;
    champStage = 0;
    for (i = 0; i <= RIVALS; i++) { champTime[i] = 0; for (j = 0; j < NTRACKS; j++) champPos[i][j] = 0; }
}

/* Lightning on the ruins track: a flash that lights the sky and a jagged bolt for a few frames. */
static unsigned bolt_rand(void) { boltSeed = boltSeed * 1103515245 + 12345; return (unsigned)(boltSeed >> 16) & 0x7fff; }
static void lightning_tick(void)
{
    if (trackNo != 4 || state < ST_COUNT || state == ST_CHAMP) { flashT = boltT = 0; return; }
    if (flashT > 0) flashT--;
    if (boltT > 0) boltT--;
    if (--lightWait <= 0) {
        boltSeed = boltSeed * 7 + frameCount + 1;
        boltX = 30 + (int)(bolt_rand() % (SCREEN_W - 60));
        boltT = 7; flashT = 12; lightWait = 100 + (int)(bolt_rand() % 220);
    }
}

/* Chooses the music: menu theme, or the track of the current scenery. */
static void update_music(void)
{
    /* the music keeps playing in the pause menu so its volume can be heard */
    snd_track(state <= ST_TITLE || state == ST_CHAMP ? 0 : trackNo + 1);
}

void game_init(void)
{
    state = ST_SPLASH; trackNo = 0; carNo = 0; set_car(&player, 0); build_track();
    snd_options(optStereo, optSfx, optMusic);
#ifdef INTRO_VIDEO
    state = ST_INTRO; introTick = 0;
#endif
}

enum { P_RESUME, P_OUTPUT, P_SFX, P_MUSIC, P_UNIT, P_QUIT, P_ROWS };

static void pause_menu(int hit)
{
    int d = (hit & BTN_RIGHT) ? 1 : (hit & BTN_LEFT) ? -1 : 0;
    if (hit & BTN_UP)   { pauseRow = (pauseRow + P_ROWS - 1) % P_ROWS; snd_beep(0); }
    if (hit & BTN_DOWN) { pauseRow = (pauseRow + 1) % P_ROWS; snd_beep(0); }
    if (pauseRow == P_OUTPUT && (d || (hit & BTN_ACCEL))) optStereo ^= 1;
    else if (pauseRow == P_SFX && d)   optSfx = clampi(optSfx + d, 0, 10);
    else if (pauseRow == P_MUSIC && d) optMusic = clampi(optMusic + d, 0, 10);
    else if (pauseRow == P_UNIT && (d || (hit & BTN_ACCEL))) { optMph ^= 1; snd_beep(1); d = 0; }
    else d = 0;
    if (d || (pauseRow == P_OUTPUT && (hit & BTN_ACCEL))) { snd_options(optStereo, optSfx, optMusic); snd_beep(1); }
    if ((hit & BTN_START) || (pauseRow == P_RESUME && (hit & BTN_ACCEL))) state = ST_RACE;
    if ((hit & BTN_BACK) || (pauseRow == P_QUIT && (hit & BTN_ACCEL))) { state = ST_TITLE; if (gameMode) { champ_reset(); trackNo = 0; } build_track(); }
}

void game_update(int btn)
{
    int hit = btn & ~prevButtons;
    prevButtons = btn;
    frameCount++;
#ifdef INTRO_VIDEO
    if (state == ST_INTRO) {
        if (++introTick < 300 && !(hit & (BTN_START | BTN_ACCEL))) { snd_track(6); return; }
        state = ST_SPLASH; snd_track(0);        /* the menu song follows at once */
        return;
    }
#endif

    switch (state) {
    case ST_SPLASH:     /* start screen: a car spinning on the first track */
        splashTick++;
        yawExtra = splashTick * 9;
        if (splashTick % 150 == 0) {            /* next car every five seconds */
            int k = (splashTick / 150) % NCARS;
            player.kind = k; player.col.r = CARS[k].r; player.col.g = CARS[k].g; player.col.b = CARS[k].b;
        }
        player.s += 120; player.x = 0;
        if (hit & (BTN_START | BTN_ACCEL)) {
            yawExtra = 0; state = ST_TITLE; set_car(&player, carNo); snd_beep(1);
        }
        break;
    case ST_TITLE:
        if (!gameMode && (hit & BTN_LEFT))  { trackNo = (trackNo + NTRACKS - 1) % NTRACKS; build_track(); snd_beep(1); }
        if (!gameMode && (hit & BTN_RIGHT)) { trackNo = (trackNo + 1) % NTRACKS; build_track(); snd_beep(1); }
        if (hit & (BTN_UP | BTN_DOWN)) { carNo = (carNo + ((hit & BTN_DOWN) ? 1 : NCARS - 1)) % NCARS; set_car(&player, carNo); snd_beep(1); }
        if (hit & BTN_CAM) { gameMode ^= 1; champ_reset(); if (gameMode) trackNo = 0; build_track(); snd_beep(1); }
        if (hit & BTN_BRAKE) { numLaps = numLaps % 10 + 1; snd_beep(1); }
        if (hit & (BTN_START | BTN_ACCEL)) { if (gameMode) { champ_reset(); trackNo = 0; build_track(); } start_race(); snd_beep(1); }
        else if (state == ST_TITLE) { player.s += 120; player.x = 0; }
        break;
    case ST_COUNT:
        if (hit & BTN_CAM) { camView = (camView + 1) % CAM_COUNT; snd_beep(0); }
        if (timer % FPS == 0) snd_beep(0);
        if (--timer <= 0) { state = ST_RACE; snd_beep(1); }
        break;
    case ST_RACE:
        if (hit & BTN_START) { state = ST_PAUSE; pauseRow = P_RESUME; break; }
        if (hit & BTN_CAM) { camView = (camView + 1) % CAM_COUNT; snd_beep(0); }
        raceTime++;
        drive_player(btn);
        update_rivals();
        if (player.s >= curLap * TRACK_LEN) {
            lastLap = raceTime - lapStart; lapStart = raceTime;
            if (!bestLap || lastLap < bestLap) bestLap = lastLap;
            snd_beep(1);
            if (curLap == LAPS) { player.finish = raceTime; update_place(); state = ST_FINISH; timer = 0; break; }
            curLap++;
        }
        update_place();
        break;
    case ST_PAUSE:
        pause_menu(hit);
        break;
    case ST_CHAMP:      /* final table: START returns to the start screen */
        if (hit & (BTN_START | BTN_BACK)) { state = ST_TITLE; champ_reset(); trackNo = 0; build_track(); set_car(&player, carNo); snd_beep(1); }
        break;
    case ST_FINISH:
        timer++;
        player.speed += clampi(120 - player.speed, -4, 4);
        player.s += player.speed;
        player.x -= player.x / 10;
        player.air = 0; player.spin = 0; boosting = 0;
        update_rivals();
        if (gameMode) {
            if (timer > FPS && (hit & BTN_START)) {
                champ_record(); snd_beep(1);
                if (champStage + 1 < NTRACKS) { champStage++; trackNo = champStage; start_race(); }
                else { state = ST_CHAMP; player.speed = 0; }
            }
        } else if (timer > FPS && (hit & (BTN_START | BTN_BACK))) state = ST_TITLE;
        break;
    }
    lightning_tick();
    update_music();
    {   /* glide towards the wanted view */
        const short *v = state == ST_SPLASH ? VIEW_SPLASH : (state == ST_TITLE || state == ST_CHAMP) ? VIEW_TITLE : VIEWS[camView];
        vBack = ease(vBack, v[0]); vUp = ease(vUp, v[1]); vLat = ease(vLat, v[2]); vDash = ease(vDash, v[3]);
    }
    /* engine: revs rise within each gear and drop on shifts. The playback speed goes
       from 0.6x (idle) to 1.55x (rev limit), times the pitch of the chosen car. */
    {
        const CarDef *d = &CARS[carNo];
        int lo = 0, g = 0, revs;     /* revs: 0..256 inside the current gear */
        while (g < d->ngears - 1 && player.speed > d->gears[g]) lo = d->gears[g++];
        /* hysteresis: once in top gear, only leave it below 7/8 of the shift speed */
        if (gearNow == d->ngears && g == d->ngears - 2 && player.speed > d->gears[g] * 7 / 8) lo = d->gears[g++];
        revs = (g ? 110 : 0) + (player.speed - lo) * (g ? 146 : 256) / (d->gears[g] - lo);
        if (g == d->ngears - 1 && g > 0)     /* top gear: fixed revs, whatever the speed does */
            revs = 110 + 146 * 62 / 100;
        revs = clampi(revs, 0, 270);
        rpmNow = revs; gearNow = g + 1;
        snd_engine(d->tone * (154 + revs * 243 / 256) / 256, boosting,
                   state == ST_RACE || state == ST_COUNT || state == ST_FINISH);
    }
}

/* ------------------------------------------------------------------ rendering */

/* Horizontal pixels of the distant scenery for a heading (0..1023 = one full turn). The
   scenery is far away, so it moves exactly like the view: turning right (heading grows)
   slides it to the left, turning left slides it to the right. PANO is the width of the
   whole circle in pixels (FOCAL * 2 pi). */
#define PANO 1257
static int pano_x(int heading) { return heading * PANO / 1024; }
static int wrap(int v, int m) { v %= m; return v < 0 ? v + m : v; }

static void draw_backdrop(int heading)
{
    const Track *t = &TRACKS[trackNo];
    int i, horizon = SCREEN_H / 2 + 6, sunX, shift = pano_x(heading);
    int fl = trackNo == 4 && flashT > 0 ? (flashT > 10 ? 230 : flashT * 22) : 0;       /* lightning flash */
    const Color white = {235,238,255};
    int image = 0;
#ifdef SKY_IMAGE
    if (!fl) image = gfx_sky(trackNo, wrap(shift, PANO), PANO, horizon);
#endif
    for (i = 0; !image && i < 12; i++) {
        Color c = fade(fade(t->sky1, t->sky2, i * 256 / 11), white, fl);
        gfx_rect(0, i * horizon / 12, SCREEN_W, horizon / 12 + 1, c.r, c.g, c.b);
    }
    sunX = wrap(SCREEN_W / 2 - shift + PANO / 2, PANO) - PANO / 2;      /* straight ahead at heading 0 */
    if (!image && sunX > -60 && sunX < SCREEN_W + 60) { /* striped retro sun */
        for (i = 0; i < 40; i += 2) {
            int dy = i - 20, w = 0;
            Color c = fade(t->sun, t->sky2, i * 3);
            while ((w + 1) * (w + 1) + dy * dy * 4 / 3 <= 28 * 28) w++;
            if (sunX - w >= 0 && sunX + w <= SCREEN_W && w)
                gfx_rect(sunX - w, 58 + i * 3 / 2, w * 2, i > 24 ? 2 : 3, c.r, c.g, c.b);
        }
    }
    if (trackNo == 3)                       /* night: a few stars */
        for (i = 0; i < 36; i++) {
            int x = wrap(i * 37 * (PANO / 36) / 37 + (i * 53) % 29 - shift, PANO) - 100, y = (i * 29) % (horizon - 20);
            if (x >= 0 && x < SCREEN_W - 1) gfx_rect(x, y, 1 + (i & 1), 1, 220, 225, 255);
        }
    for (i = 0; i < 24; i++) {              /* horizon */
        int x = wrap(i * (PANO / 24) - shift + 100, PANO) - 100, h = 10 + (i * 29) % 30, w = 20 + (i * 7) % 24;
        Color c = fade(t->prop, trackNo >= 3 ? t->sky1 : t->sky2, trackNo == 1 ? 40 + (i & 1) * 50 : trackNo >= 3 ? 150 : 110);
        Color d = fade(t->ground1, t->sky2, 90);
        Point p[5];
        if (x >= SCREEN_W + 40 || x + w < -40) continue;
        if (trackNo == 0) {                 /* dunes */
            p[0].x = x - 40; p[0].y = horizon; p[1].x = x + w / 2; p[1].y = horizon - h / 2; p[2].x = x + w + 40; p[2].y = horizon;
            poly2d(p, 3, d);
        } else if (trackNo == 3) {          /* city skyline: lit windows */
            int bh = 24 + (i * 53) % 48, bw = 18 + (i * 11) % 16, wx, wy;
            p[0].x = x; p[0].y = horizon; p[1].x = x; p[1].y = horizon - bh; p[2].x = x + bw; p[2].y = horizon - bh; p[3].x = x + bw; p[3].y = horizon;
            poly2d(p, 4, c);
            for (wy = horizon - bh + 4; wy < horizon - 3; wy += 6)
                for (wx = x + 3; wx < x + bw - 3; wx += 5)
                    if (((wx * 7 + wy * 13 + i * 5) % 5) < 3 && wx >= 0 && wx + 2 <= SCREEN_W) gfx_rect(wx, wy, 2, 3, 255, 205 - (wx & 3) * 20, 95);
            if (i % 6 == 0 && x >= 0 && x + bw <= SCREEN_W) gfx_rect(x + 2, horizon - bh - 4, bw - 4, 2, 255, 60, 190);   /* neon sign */
        } else if (trackNo == 4) {          /* ruined towers with a fire glow at the base */
            int bh = 20 + (i * 53) % 44;
            p[0].x = x - 6; p[0].y = horizon; p[1].x = x; p[1].y = horizon - bh; p[2].x = x + w / 3; p[2].y = horizon - bh + 12;
            p[3].x = x + w * 2 / 3; p[3].y = horizon - bh - 7; p[4].x = x + w + 6; p[4].y = horizon;
            poly2d(p, 5, c);
            if (i % 5 == 0 && x >= 0 && x + 6 < SCREEN_W) gfx_rect(x, horizon - 4, 6, 4, 255, 110 + (frameCount / 3 + i) % 3 * 30, 30);
        } else if (trackNo == 1) {          /* forest */
            p[0].x = x - 8; p[0].y = horizon; p[1].x = x + w / 2; p[1].y = horizon - h - 8; p[2].x = x + w + 8; p[2].y = horizon;
            poly2d(p, 3, c);
        } else {                            /* mesas */
            p[0].x = x - 10; p[0].y = horizon; p[1].x = x; p[1].y = horizon - h; p[2].x = x + w; p[2].y = horizon - h;
            p[3].x = x + w + 12; p[3].y = horizon;
            poly2d(p, 4, c);
        }
    }
    if (trackNo == 4 && boltT > 0) {         /* the bolt: a jagged line from the clouds to the horizon, with a fork */
        int x = boltX, sd = boltX * 31 + 7, k, x2 = 0;
        for (k = 0; k < 6; k++) {
            int y0 = k * horizon / 6, y1 = (k + 1) * horizon / 6, nx;
            Point q[4];
            sd = sd * 1103515245 + 12345;
            nx = x + (int)((sd >> 16) % 23) - 11;
            q[0].x = x - 1; q[0].y = y0; q[1].x = x + 2; q[1].y = y0; q[2].x = nx + 2; q[2].y = y1; q[3].x = nx - 1; q[3].y = y1;
            poly2d(q, 4, white);
            if (k == 2) x2 = nx;
            x = nx;
        }
        { Point q[4]; q[0].x = x2; q[0].y = horizon / 3; q[1].x = x2 + 2; q[1].y = horizon / 3; q[2].x = x2 + 24; q[2].y = horizon * 2 / 3; q[3].x = x2 + 22; q[3].y = horizon * 2 / 3;
          poly2d(q, 4, white); }
    }
    { Color g = fade(t->ground1, white, fl / 3); gfx_rect(0, horizon, SCREEN_W, SCREEN_H - horizon, g.r, g.g, g.b); }
}

/* Car models. cbase/crx.. describe where the current car is and where it points. */
static Vec cbase; static int crx, crz, cfx, cfz, croll;

/* Car coordinates (right, up, forward) to view coordinates. */
#define CAR_ZOOM 282                        /* cars drawn 10% larger (since 1.4.1): 256 = 1.0 */
static Vec cpt(int lr, int up, int fw)
{
    lr = lr * CAR_ZOOM >> 8; up = up * CAR_ZOOM >> 8; fw = fw * CAR_ZOOM >> 8;
    return to_view(cbase.x + ((crx * lr + cfx * fw) >> 12), cbase.y + up - (lr * croll >> 8),
                   cbase.z + ((crz * lr + cfz * fw) >> 12));
}

/* Draws a car mesh: transform every vertex once, then paint group by group (hidden
   wheels, body, cabin, extras, visible wheels), skipping faces that point away
   and ordering the faces of each group from far to near. */
#ifdef HIDETAIL
#define BUCKETS 32
#else
#define BUCKETS 16
#endif
static Point sp[MESH_MAX_V];
static short depth[MESH_MAX_V];

static void draw_group(const Mesh *m, int g, int zmin, int span)
{
    static short head[BUCKETS], link[MESH_MAX_F];
    int i, j;
    for (i = 0; i < BUCKETS; i++) head[i] = -1;
    for (i = m->first[g]; i < m->first[g + 1]; i++) {
        const Face *f = &m->f[i];
        Point a = sp[f->a], b = sp[f->b], c = sp[f->c], d = sp[f->d];
        int k;
        if (depth[f->a] < NEAR_Z || depth[f->b] < NEAR_Z || depth[f->c] < NEAR_Z || depth[f->d] < NEAR_Z) continue;
        /* twice the signed screen area of the whole face */
        if ((c.x - a.x) * (d.y - b.y) - (c.y - a.y) * (d.x - b.x) <= 0) continue;
        k = ((depth[f->a] + depth[f->b] + depth[f->c] + depth[f->d]) / 4 - zmin) * BUCKETS / span;
        link[i] = head[k]; head[k] = (short)i;
    }
    for (i = BUCKETS - 1; i >= 0; i--)
        for (j = head[i]; j >= 0; j = link[j]) {
            const Face *f = &m->f[j];
            Point p[4]; Color col;
            p[0] = sp[f->a]; p[1] = sp[f->b]; p[2] = sp[f->c]; p[3] = sp[f->d];
            col.r = f->r; col.g = f->g; col.b = f->bl;
#ifdef GOURAUD
            poly2dk_g(p, f->c == f->d ? 3 : 4, f); (void)col;
#else
            poly2dk(p, f->c == f->d ? 3 : 4, col);
#endif
        }
}

static signed char wheelSeen[RIVALS + 1][4];       /* per car: wheel painted over the body? */

static void draw_mesh(const Mesh *m, int slot)
{
    int i, zmin = 0x7fff, zmax = -0x7fff, span, side, fwd;
#ifdef PS1_HW      /* PS1: one car-to-view matrix per car instead of two rotations per vertex */
    Vec o = cpt(0, 0, 0), ax = cpt(4096, 0, 0), ay = cpt(0, 4096, 0), az = cpt(0, 0, 4096);
    ax.x -= o.x; ax.y -= o.y; ax.z -= o.z; ay.x -= o.x; ay.y -= o.y; ay.z -= o.z; az.x -= o.x; az.y -= o.y; az.z -= o.z;
#endif
    for (i = 0; i < m->nv; i++) {
#ifdef PS1_HW
        int l = m->v[i][0], u = m->v[i][1], w = m->v[i][2];
        Vec v = {o.x + ((ax.x * l + ay.x * u + az.x * w) >> 12), o.y + ((ax.y * l + ay.y * u + az.y * w) >> 12),
                 o.z + ((ax.z * l + ay.z * u + az.z * w) >> 12)};
#else
        Vec v = cpt(m->v[i][0], m->v[i][1], m->v[i][2]);
#endif
        int z = clampi(v.z, -30000, 30000);
        depth[i] = (short)z;
        if (z < zmin) zmin = z;
        if (z > zmax) zmax = z;
        if (z < NEAR_Z) continue;
        sp[i].x = clampi(SCREEN_W * K / 2 + PROJ(v.x, z), -2000 * K, 2000 * K);
        sp[i].y = clampi(SCREEN_H * K / 2 - PROJ(v.y, z), -2000 * K, 2000 * K);
    }
    if (zmax < NEAR_Z) return;                      /* wholly behind the camera */
    span = zmax - zmin + 1;
    /* camera position in car coordinates */
    {
        int dx = cam.x - cbase.x, dz = cam.z - cbase.z;
        side = (dx * crx + dz * crz) >> 12;
        fwd = (dx * cfx + dz * cfz) >> 12;
    }
    /* A wheel is painted over the body only while the camera is beside it. The switch has a
       margin (hysteresis): with a single threshold the wheel popped in and out of the body on
       alternate frames whenever the camera hovered around it, which showed as flicker in turns. */
    for (i = 0; i < 4; i++) {
        /* wheels 0 and 2 are the front pair. A wheel on the camera's side AND at the end nearest the camera is always in front of
           the body; one at the far end (front wheel seen from behind) needs the camera clearly beside it, or it would show through. */
        int near = (i & 1) ? fwd <= 0 : fwd > 0;
        int out = (m->side[i] < 0 ? -side : side) - (near ? 0 : iabs(m->side[i]));
        wheelSeen[slot][i] = wheelSeen[slot][i] ? out > -45 : out > 45;
    }
#define WHEEL_SEEN(w) (wheelSeen[slot][w])
    for (i = 0; i < 4; i++) if (!WHEEL_SEEN(i)) draw_group(m, i, zmin, span);
    draw_group(m, 4, zmin, span);
    if (fwd > 0) draw_group(m, 6, zmin, span);
    draw_group(m, 5, zmin, span);
    if (fwd <= 0) draw_group(m, 6, zmin, span);
    for (i = 0; i < 4; i++) if (WHEEL_SEEN(i)) draw_group(m, i, zmin, span);
}

static void draw_car(const Car *car, int roll, int flame)
{
    Vec c, v[4]; int rx, rz, i, s = car->s;
    const Mesh *m = &MESHES[car->kind];
    Color shadow = {70,50,34};
    int w = m->halfW, len = m->halfL;
    track_at(s, &c, &rx, &rz);
    c.x += (rx * car->x) >> 12; c.z += (rz * car->x) >> 12;
    {   /* two full turns, slowing down, ending straight again */
        int t = car->spin, a = car->dir * (t * t * 2048 / (SPIN_FRAMES * SPIN_FRAMES)) + (car == &player ? yawExtra : 0);
        int co = icos(a), si = isin(a);
        crx = (rx * co + rz * si) >> 12; crz = (rz * co - rx * si) >> 12;
        cfx = -crz; cfz = crx; croll = roll;
    }
    { /* ground shadow */
        static const signed char S[4][2] = {{-1,-1},{1,-1},{1,1},{-1,1}};
        cbase = c; croll = 0;
        for (i = 0; i < 4; i++) v[i] = cpt(S[i][0] * w, 3, S[i][1] * len);
        quad3d(v[0], v[1], v[2], v[3], shadow);
    }
    cbase = c; cbase.y += car->air + ((car->speed > 60) ? ((frameCount + s / 500) & 1) * 4 : 0); croll = roll;
    if (cpt(0, 0, len).z < NEAR_Z && cpt(0, 0, -len).z < NEAR_Z) return;
#ifdef N64_TEX
    if (car != &player && cpt(0, 0, 0).z > 700) m = &MESHES[car->kind + 6];   /* distant rivals: light model */
#endif
    draw_mesh(m, car == &player ? RIVALS : (int)(car - rival));
    (void)flame;                       /* no flame triangle: it looked like a drawing fault */
}

/* One tree or cactus (kind 0) or rock (kind 1) standing at view position p. h gives each one
   its own height and shape, so no two neighbours look alike. Shapes follow the scenery
   models of the PC version: saguaro cacti, a maple tree and weathered boulders. */
static void draw_prop(Vec p, int kind, int h, int fog)
{
    const Track *t = &TRACKS[trackNo];
    Color body = fade(t->prop, t->sky2, fog), rock = fade(t->glow, t->sky2, fog);
    Color dark = {0,0,0}, light = {255,235,200};
    Vec v[7];
    int i, var = (h / 7) % 3;
#define AT(i, dx, dy) (v[i] = p, v[i].x += (dx), v[i].y += (dy))
    if (trackNo == 3 && kind == 0) {                  /* street lamp: pole, glow halo and bright head */
        Color pole = fade((Color){40,42,50}, t->sky2, fog), head = fade(t->glow, t->sky2, fog / 2);
        Color halo = fade(fade(t->glow, t->sky2, fog), (Color){20,20,30}, 190);
        AT(0,-6,0); AT(1,6,0); AT(2,4,h); AT(3,-4,h);
        poly3d(v, 4, pole);
        AT(0,14,h - 36); AT(1,112,h - 36); AT(2,112,h + 30); AT(3,14,h + 30);
        poly3d(v, 4, halo);
        AT(0,-4,h); AT(1,-4,h + 14); AT(2,70,h + 14); AT(3,70,h - 2);
        poly3d(v, 4, pole);
        AT(0,34,h - 12); AT(1,92,h - 12); AT(2,92,h + 6); AT(3,34,h + 6);
        poly3d(v, 4, head);
    } else if (trackNo == 4 && kind == 0) {           /* dead trunk with broken branches and embers */
        Color wood = fade((Color){46,38,32}, t->sky2, fog);
        AT(0,-15,0); AT(1,15,0); AT(2,8,h); AT(3,-9,h * 9 / 10);
        poly3d(v, 4, wood);
        AT(0,-6,h * 2 / 3); AT(1,-74,h * 5 / 6); AT(2,-64,h * 5 / 6 + 16); AT(3,-2,h * 2 / 3 + 24);
        poly3d(v, 4, wood);
        if (var) { AT(0,5,h / 2); AT(1,66,h * 2 / 3); AT(2,58,h * 2 / 3 + 14); AT(3,8,h / 2 + 22); poly3d(v, 4, wood); }
        else { AT(0,-12,0); AT(1,12,0); AT(2,7,26); AT(3,-7,28); poly3d(v, 4, fade(t->glow, t->sky2, fog / 2)); }
    } else if (trackNo == 3) {                        /* building / concrete block with lit windows */
        int w = 110, hh = h + 120, r, cc;
        AT(0,-w,0); AT(1,w,0); AT(2,w,hh); AT(3,-w,hh);
        poly3d(v, 4, fade((Color){34,38,52}, t->sky2, fog));
        if (hh > 400)
            for (r = 0; r < 4; r++)
                for (cc = 0; cc < 2; cc++)
                    if (((r * 5 + cc * 3 + h) % 7) < 4) {
                        int wx = -w + 28 + cc * 100, wy = 50 + r * (hh - 110) / 4;
                        AT(0,wx,wy); AT(1,wx + 62,wy); AT(2,wx + 62,wy + 36); AT(3,wx,wy + 36);
                        poly3d(v, 4, fade(t->glow, t->sky2, fog / 2));
                    }
    } else if (trackNo == 4) {                        /* collapsed slab with a bent rebar */
        int w = 100 + var * 20;
        AT(0,-w,0); AT(1,w,0); AT(2,w * 2 / 3,h * 2 / 3); AT(3,-w / 2,h * 5 / 6);
        poly3d(v, 4, fade((Color){78,74,70}, t->sky2, fog));
        AT(0,-w,0); AT(1,-w / 2,h * 5 / 6); AT(2,-w * 5 / 6,h / 3);
        poly3d(v, 3, fade(fade((Color){78,74,70}, t->sky2, fog), dark, 90));
        AT(0,w / 3,h * 2 / 3); AT(1,w / 3 + 8,h * 2 / 3); AT(2,w / 3 + 30,h + 90); AT(3,w / 3 + 22,h + 90);
        poly3d(v, 4, fade((Color){120,60,30}, t->sky2, fog));
    } else if (kind == 0 && trackNo == 1) {           /* maple: bark, then three rounded crowns */
        Color bark = fade((Color){92,62,40}, t->sky2, fog), mid = fade((Color){46,112,40}, t->sky2, fog);
        Color top = fade((Color){92,150,52}, t->sky2, fog), low = fade((Color){22,74,34}, t->sky2, fog);
        int r = h * 3 / 5, cy = h * 2 / 3;
        AT(0,-16,0); AT(1,16,0); AT(2,11,cy); AT(3,-11,cy);
        poly3d(v, 4, bark);
        AT(0,-r*3/5,cy - r/3); AT(1,r*3/5,cy - r/3); AT(2,r,cy + r/4); AT(3,r*3/5,cy + r*3/4); AT(4,-r*3/5,cy + r*3/4); AT(5,-r,cy + r/4);
        poly3d(v, 6, mid);
        AT(0,-r*3/5,cy - r/3); AT(1,r*3/5,cy - r/3); AT(2,r*4/5,cy); AT(3,0,cy - r/5); AT(4,-r*4/5,cy);
        poly3d(v, 5, low);
        AT(0,-r/2,cy + r/3); AT(1,r/2,cy + r/3); AT(2,r*2/5,cy + r*4/5); AT(3,0,cy + r*9/10); AT(4,-r*2/5,cy + r*4/5);
        poly3d(v, 5, top);
        if (var) {                                    /* a second crown, off to one side */
            int sx = var == 1 ? r * 3 / 4 : -r * 3 / 4;
            AT(0,sx - r/3,cy + r/4); AT(1,sx + r/3,cy + r/4); AT(2,sx + r/2,cy + r*3/5); AT(3,sx,cy + r*5/6); AT(4,sx - r/2,cy + r*3/5);
            poly3d(v, 5, fade(mid, top, 70));
        }
    } else if (kind == 0) {                           /* saguaro cactus */
        Color cac = trackNo == 2 ? fade((Color){70,112,52}, t->sky2, fog) : body;
        Color shade = fade(cac, dark, 55), tip = fade(cac, light, 36);
        int wd = 24 + var * 3, top = h, arm = h * 2 / 5;
        AT(0,-wd,0); AT(1,wd,0); AT(2,wd,top - wd); AT(3,0,top + wd / 2); AT(4,-wd,top - wd);
        poly3d(v, 5, cac);
        AT(0,-wd,0); AT(1,-wd / 3,0); AT(2,-wd / 3,top + wd / 4); AT(3,-wd,top - wd);   /* shaded flank */
        poly3d(v, 4, shade);
        AT(0,wd / 3,wd); AT(1,wd * 2 / 3,wd); AT(2,wd * 2 / 3,top - wd * 2); AT(3,wd / 3,top - wd * 2);   /* rib */
        poly3d(v, 4, tip);
        for (i = -1; i <= 1; i += 2) {
            int a = (i < 0 ? arm : arm + 40 + var * 30), ah = a + 90 + var * 25, aw = 17;
            if (var == 1 && i < 0) continue;          /* this one has a single arm */
            if (var == 2 && i > 0) { a += 55; ah += 45; }
            AT(0,i * wd,a); AT(1,i * (wd + 62),a); AT(2,i * (wd + 62),a + aw * 2); AT(3,i * wd,a + aw * 2);
            poly3d(v, 4, cac);
            AT(0,i * (wd + 62 - aw * 2),a + aw * 2); AT(1,i * (wd + 62 + aw),a + aw); AT(2,i * (wd + 62 + aw),ah - aw);
            AT(3,i * (wd + 62 - aw),ah + aw / 2); AT(4,i * (wd + 62 - aw * 2),ah - aw);
            poly3d(v, 5, cac);
            AT(0,i * (wd + 62 - aw * 2),a + aw * 2); AT(1,i * (wd + 62 - aw),a + aw * 2); AT(2,i * (wd + 62 - aw),ah); AT(3,i * (wd + 62 - aw * 2),ah - aw);
            poly3d(v, 4, shade);
        }
    } else {                                          /* weathered boulder: three facets and a pebble */
        int w = 95 + var * 18, y = h * 2 / 3 + 30 + var * 12;
        AT(0,-w,0); AT(1,w,0); AT(2,w * 4 / 5,y / 2); AT(3,w / 3,y); AT(4,-w / 4,y * 9 / 10); AT(5,-w * 4 / 5,y / 2);
        poly3d(v, 6, fade(rock, dark, 52));
        AT(0,-w * 4 / 5,y / 2); AT(1,-w / 4,y * 9 / 10); AT(2,w / 3,y); AT(3,w / 8,y / 3); AT(4,-w / 2,y / 4);
        poly3d(v, 5, rock);
        AT(0,-w / 4,y * 9 / 10); AT(1,w / 3,y); AT(2,w * 4 / 5,y / 2); AT(3,w / 2,y * 3 / 5); AT(4,w / 10,y * 4 / 5);
        poly3d(v, 5, fade(rock, light, 50));
        AT(0,w + 12,0); AT(1,w + 70,0); AT(2,w + 58,y / 4); AT(3,w + 20,y / 3);
        poly3d(v, 4, fade(rock, dark, 30));
    }
#undef AT
}

/* Ground, kerbs and the road surface between two rows of six view-space points. */
#ifdef SKY_IMAGE
#ifdef PS1_HW
#define TEX_DIST   8               /* segments drawn with the PC road texture; farther ones use its colours */
#define TEX_SPLIT  1
#define TEX_LIMIT  3000            /* keeps the integer clipping products inside 32 bits */
#elif defined(N64_TEX)
#define TEX_DIST   12
#define TEX_SPLIT  1
#define TEX_LIMIT  8000
#else
#define TEX_DIST   26
#define TEX_SPLIT  3
#define TEX_LIMIT  100000
#endif
#define ROAD_U     563             /* 2.2 texture tiles across the road (6 m each on the PC), 256 = one */
static int roadV0, roadV1;         /* texture rows of the near and far edge being drawn */
static int roadTex;

static TexT mix_tex(TexT a, TexT b, TexT num, TexT den) { return a + (b - a) * num / den; }
static TexT lim_tex(TexT v) { return v < -TEX_LIMIT ? -TEX_LIMIT : v > TEX_LIMIT ? TEX_LIMIT : v; }

/* Clips {x,y,u,v} against one screen edge. */
static int clip_tex(TexT (*in)[4], int n, TexT (*out)[4], int axis, int limit, int upper)
{
    int i, j, m = 0;
    for (i = 0; i < n; i++) {
        TexT *a = in[i], *b = in[(i + 1) % n];
        int ia = upper ? a[axis] <= limit : a[axis] >= limit, ib = upper ? b[axis] <= limit : b[axis] >= limit;
        if (ia) { for (j = 0; j < 4; j++) out[m][j] = a[j]; m++; }
        if (ia != ib) { for (j = 0; j < 4; j++) out[m][j] = mix_tex(a[j], b[j], limit - a[axis], b[axis] - a[axis]); out[m++][axis] = limit; }
    }
    return m;
}

/* One textured quad in view space: p0 p1 near edge, q1 q0 far edge. Split in depth so that the
   affine texture mapping of the hardware does not bend close to the camera. */
static void tex_quad(Vec p0, Vec p1, Vec q1, Vec q0, int u0, int u1, int v0, int v1, int depth)
{
    TexT in[4][5] = {{p0.x, p0.y, p0.z, u0, v0}, {p1.x, p1.y, p1.z, u1, v0}, {q1.x, q1.y, q1.z, u1, v1}, {q0.x, q0.y, q0.z, u0, v1}};
    static TexT s[8][4], a[16][4], b[16][4];
    int i, n = 0, zn = p0.z < p1.z ? p0.z : p1.z, zf = q0.z > q1.z ? q0.z : q1.z;
    if (depth < TEX_SPLIT && zf > NEAR_Z && zf * 3 > (zn > NEAR_Z ? zn : NEAR_Z) * 4) {
        Vec m0 = {(p0.x + q0.x) / 2, (p0.y + q0.y) / 2, (p0.z + q0.z) / 2}, m1 = {(p1.x + q1.x) / 2, (p1.y + q1.y) / 2, (p1.z + q1.z) / 2};
        tex_quad(m0, m1, q1, q0, u0, u1, (v0 + v1) / 2, v1, depth + 1);
        tex_quad(p0, p1, m1, m0, u0, u1, v0, (v0 + v1) / 2, depth + 1);
        return;
    }
    for (i = 0; i < 4; i++) {
        TexT *c = in[i], *d = in[(i + 1) % 4], pt[2][5];
        int ic = c[2] >= NEAR_Z, id = d[2] >= NEAR_Z, k = 0, j;
        if (ic) { for (j = 0; j < 5; j++) pt[k][j] = c[j]; k++; }
        if (ic != id) { for (j = 0; j < 5; j++) pt[k][j] = mix_tex(c[j], d[j], NEAR_Z - c[2], d[2] - c[2]); pt[k++][2] = NEAR_Z; }
        for (j = 0; j < k; j++, n++) {
            s[n][0] = lim_tex(SCREEN_W * K / 2 + pt[j][0] * focalNow * K / pt[j][2]);
            s[n][1] = lim_tex(SCREEN_H * K / 2 - pt[j][1] * focalNow * K / pt[j][2]);
            s[n][2] = pt[j][3]; s[n][3] = pt[j][4];
        }
    }
    if (n < 3) return;
    n = clip_tex(s, n, a, 0, 0, 0);             if (n < 3) return;
    n = clip_tex(a, n, b, 0, SCREEN_W * K, 1);  if (n < 3) return;
    n = clip_tex(b, n, a, 1, 0, 0);             if (n < 3) return;
    n = clip_tex(a, n, b, 1, SCREEN_H * K, 1);  if (n < 3) return;
    gfx_road((const TexT (*)[4])b, n, trackNo);
}
#endif

static void road_quads(const Vec *a, const Vec *b, Color ground, Color edge, const Color *rstrip)
{
    int i;
    quad3d(a[0], a[1], b[1], b[0], ground);
    quad3d(a[4], a[5], b[5], b[4], ground);
    quad3d(a[1], a[2], b[2], b[1], edge);
    quad3d(a[3], a[4], b[4], b[3], edge);
#ifdef PS1_HW      /* PS1: every polygon costs CPU, so two textured halves near and one flat quad far */
    if (!roadTex) { quad3d(a[2], a[3], b[3], b[2], rstrip[1]); return; }
#define STRIPS 2
#else
#define STRIPS NSTRIP
#endif
    for (i = 0; i < STRIPS; i++) {           /* lateral strips, each with its own texture colour */
        Vec p0, p1, q0, q1;
        p0.x = a[2].x + (a[3].x - a[2].x) * i / STRIPS;       p0.y = a[2].y + (a[3].y - a[2].y) * i / STRIPS;       p0.z = a[2].z + (a[3].z - a[2].z) * i / STRIPS;
        p1.x = a[2].x + (a[3].x - a[2].x) * (i+1) / STRIPS;   p1.y = a[2].y + (a[3].y - a[2].y) * (i+1) / STRIPS;   p1.z = a[2].z + (a[3].z - a[2].z) * (i+1) / STRIPS;
        q0.x = b[2].x + (b[3].x - b[2].x) * i / STRIPS;       q0.y = b[2].y + (b[3].y - b[2].y) * i / STRIPS;       q0.z = b[2].z + (b[3].z - b[2].z) * i / STRIPS;
        q1.x = b[2].x + (b[3].x - b[2].x) * (i+1) / STRIPS;   q1.y = b[2].y + (b[3].y - b[2].y) * (i+1) / STRIPS;   q1.z = b[2].z + (b[3].z - b[2].z) * (i+1) / STRIPS;
#ifdef SKY_IMAGE
        if (roadTex) { tex_quad(p0, p1, q1, q0, i * ROAD_U / STRIPS, (i + 1) * ROAD_U / STRIPS, roadV0, roadV1, 0); continue; }
#endif
        quad3d(p0, p1, q1, q0, rstrip[i]);
    }
}

static void draw_world(int camS)
{
    const Track *t = &TRACKS[trackNo];
    Vec L[DRAW_DIST + 1][6];
    int base = camS / SEG_LEN, k, i;
    for (k = 0; k <= DRAW_DIST; k++) {
        Vec c; int rx, rz;
        const int OFF[6] = {-2800, -ROAD_W - 90, -ROAD_W, ROAD_W, ROAD_W + 90, 2800};
        track_at((base + k - 1) * SEG_LEN, &c, &rx, &rz);
        for (i = 0; i < 6; i++)
            L[k][i] = to_view(c.x + ((rx * OFF[i]) >> 12), c.y, c.z + ((rz * OFF[i]) >> 12));
    }
    for (k = DRAW_DIST - 1; k >= 0; k--) {   /* far to near */
        int seg = (base + k - 1 + SEGS) % SEGS;
        int fog = k < 14 ? 0 : (k - 14) * 256 / (DRAW_DIST - 13);
        int band = (seg >> 1) & 1;
        Vec *a = L[k], *b = L[k + 1];
        int calm = k < 6 ? 0 : (k - 6) * 24; if (calm > 232) calm = 232;     /* distance anti-shimmer */
        Color ground = fade(mixc(band ? t->ground1 : t->ground2, avgc(t->ground1, t->ground2), calm), t->sky2, fog);
        Color road = fade(mixc(band ? t->road1 : t->road2, avgc(t->road1, t->road2), calm), t->sky2, fog);
        Color rstrip[NSTRIP];
        for (i = 0; i < NSTRIP; i++) {   /* road surface texture: colours sampled from the track texture, blended across the width */
            int f = NSTRIP > 1 ? i * 512 / (NSTRIP - 1) : 0, i0 = f >> 8, fr = f & 255, i1 = i0 < 2 ? i0 + 1 : 2;
            const unsigned char *t0 = ROADTEX[trackNo][seg & 15][i0 > 2 ? 2 : i0], *t1 = ROADTEX[trackNo][seg & 15][i1];
            Color tc = {(t0[0] * (256 - fr) + t1[0] * fr) >> 8, (t0[1] * (256 - fr) + t1[1] * fr) >> 8,
                        (t0[2] * (256 - fr) + t1[2] * fr) >> 8};
            rstrip[i] = fade(mixc(tc, avgc(t->road1, t->road2), calm), t->sky2, fog);
        }
        Color edge = fade(mixc(band ? t->edge1 : t->edge2, avgc(t->edge1, t->edge2), calm), t->sky2, fog);
        if (a[2].z < -600 && b[2].z < -600) continue;
#ifdef HIDETAIL
        {   /* HD: two half segments, the middle row follows the true curve of the road */
            Vec m[6], c; int rx, rz;
            const int OFF[6] = {-2800, -ROAD_W - 90, -ROAD_W, ROAD_W, ROAD_W + 90, 2800};
            track_at((base + k - 1) * SEG_LEN + SEG_LEN / 2, &c, &rx, &rz);
            for (i = 0; i < 6; i++) m[i] = to_view(c.x + ((rx * OFF[i]) >> 12), c.y, c.z + ((rz * OFF[i]) >> 12));
#ifdef SKY_IMAGE
            roadTex = k < TEX_DIST;
            roadV0 = (seg & 1) * 128; roadV1 = roadV0 + 64;
#endif
            road_quads(a, m, ground, edge, rstrip);
#ifdef SKY_IMAGE
            roadV0 += 64; roadV1 += 64;
#endif
            road_quads(m, b, ground, edge, rstrip);
        }
#else
#ifdef SKY_IMAGE
        roadTex = k < TEX_DIST; roadV0 = (seg & 1) * 128; roadV1 = roadV0 + 128;
#endif
        road_quads(a, b, ground, edge, rstrip);
#endif
        if (seg == 0) {                      /* start / finish line */
            for (i = 0; i < 8; i++) {
                Vec p0 = a[2], p1 = a[2], q0 = b[2], q1 = b[2];
                Color c = {235,235,235}, d = {20,20,20};
                p0.x += (a[3].x - a[2].x) * i / 8;     p0.z += (a[3].z - a[2].z) * i / 8;
                p1.x += (a[3].x - a[2].x) * (i+1) / 8; p1.z += (a[3].z - a[2].z) * (i+1) / 8;
                q0.x += (b[3].x - b[2].x) * i / 8;     q0.z += (b[3].z - b[2].z) * i / 8;
                q1.x += (b[3].x - b[2].x) * (i+1) / 8; q1.z += (b[3].z - b[2].z) * (i+1) / 8;
                p0.y = a[2].y + (a[3].y - a[2].y) * i / 8; p1.y = p0.y;
                quad3d(p0, p1, q1, q0, (i & 1) ? c : d);
            }
        } else if (k < 24 && !PC_ROAD) {    /* ruts in the dirt (the PC texture has its own) */
            Vec p0 = a[2], p1 = a[2], q0 = b[2], q1 = b[2];
            Color c = fade(t->glow, road, 150);
            p0.x = (a[2].x * 72 + a[3].x * 28) / 100; p0.z = (a[2].z * 72 + a[3].z * 28) / 100;
            p1.x = (a[2].x * 66 + a[3].x * 34) / 100; p1.z = (a[2].z * 66 + a[3].z * 34) / 100;
            q0.x = (b[2].x * 72 + b[3].x * 28) / 100; q0.z = (b[2].z * 72 + b[3].z * 28) / 100;
            q1.x = (b[2].x * 66 + b[3].x * 34) / 100; q1.z = (b[2].z * 66 + b[3].z * 34) / 100;
            p0.y = p1.y = (a[2].y + a[3].y) / 2; q0.y = q1.y = (b[2].y + b[3].y) / 2;
            quad3d(p0, p1, q1, q0, c);
            { int dx0 = (a[3].x - a[2].x) * 38 / 100, dz0 = (a[3].z - a[2].z) * 38 / 100,
                  dx1 = (b[3].x - b[2].x) * 38 / 100, dz1 = (b[3].z - b[2].z) * 38 / 100;
              p0.x += dx0; p1.x += dx0; p0.z += dz0; p1.z += dz0; q0.x += dx1; q1.x += dx1; q0.z += dz1; q1.z += dz1;
              quad3d(p0, p1, q1, q0, c); }
        }
        /* trees, cacti and rocks: first the far scenery, then the solid objects */
        if (seg % 2 == 0) for (i = 0; i < 2; i++) {
            Vec n = i ? a[4] : a[1], o = i ? a[5] : a[0], p;
            int d = 38 + (seg * 5 + i * 31) % 44, h = 190 + (seg * 97 + i * 211) % 240;
            int kind = trackNo == 1 ? ((seg / 2 + i) % 4 == 3 ? 1 : 0) : ((seg / 2 + i) % 3 == 0) ? 0 : 1;
            p.x = n.x + (o.x - n.x) * d / 100; p.z = n.z + (o.z - n.z) * d / 100; p.y = n.y;
            if (p.z >= NEAR_Z * 3) draw_prop(p, kind, h, fog);
        }
        for (i = 0; i < NOBST[trackNo]; i++) {
            const Obst *ob = &OBSTS[trackNo][i];
            int os = obst_s(ob), f;
            Vec p;
            if (os / SEG_LEN != seg) continue;
            f = os % SEG_LEN;
            {   /* interpolate between the two road edges of this segment */
                int num = obst_x(ob) + ROAD_W, den = ROAD_W * 2;
                Vec l, r;
                l.x = a[2].x + (b[2].x - a[2].x) * f / SEG_LEN; r.x = a[3].x + (b[3].x - a[3].x) * f / SEG_LEN;
                l.y = a[2].y + (b[2].y - a[2].y) * f / SEG_LEN; r.y = a[3].y + (b[3].y - a[3].y) * f / SEG_LEN;
                l.z = a[2].z + (b[2].z - a[2].z) * f / SEG_LEN; r.z = a[3].z + (b[3].z - a[3].z) * f / SEG_LEN;
                p.x = l.x + (r.x - l.x) * num / den;
                p.y = l.y + (r.y - l.y) * num / den;
                p.z = l.z + (r.z - l.z) * num / den;
            }
            if (p.z >= NEAR_Z * 2) draw_prop(p, ob->kind, ob->kind ? 150 : 300 + (i * 53) % 130, fog);
        }
        if (seg == 0) {                      /* start gantry: high, slim and chequered (a solid red beam read as a glitch) */
            Vec p = a[1], q = a[4], p2, p3, in;
            Color c = fade(t->edge2, t->sky2, fog), post = fade((Color){30,30,34}, t->sky2, fog);
            Color white = fade((Color){235,235,235}, t->sky2, fog);
            if (p.z > NEAR_Z * 2 && q.z > NEAR_Z * 2) {
                for (i = 0; i < 24; i++) {   /* two rows of squares and a thin trim underneath */
                    Vec u = p, v = p, w, x;
                    u.x += (q.x - p.x) * (i % 12) / 12;     u.z += (q.z - p.z) * (i % 12) / 12;
                    v.x += (q.x - p.x) * (i % 12 + 1) / 12; v.z += (q.z - p.z) * (i % 12 + 1) / 12;
                    u.y += (q.y - p.y) * (i % 12) / 12;     v.y += (q.y - p.y) * (i % 12 + 1) / 12;
                    u.y += 730 + i / 12 * 35; v.y += 730 + i / 12 * 35; w = v; x = u; w.y += 35; x.y += 35;
                    quad3d(u, v, w, x, ((i + i / 12) & 1) ? white : post);
                }
                p2 = p; p2.y += 715; p3 = q; p3.y += 715;
                { Vec q3 = p3, q2 = p2; q3.y += 15; q2.y += 15; quad3d(p2, p3, q3, q2, c); }
                in = p; in.x += (q.x - p.x) / 28; in.z += (q.z - p.z) / 28; p2 = p; p2.y += 715;
                { Vec t2 = in; t2.y += 715; quad3d(p, in, t2, p2, post); }
                in = q; in.x += (p.x - q.x) / 28; in.z += (p.z - q.z) / 28; p3 = q; p3.y += 715;
                { Vec t2 = in; t2.y += 715; quad3d(in, q, p3, t2, post); }
            }
        }
        /* cars standing on this segment */
        if (state > ST_TITLE) {
            int order[RIVALS], n = 0, j;
            for (i = 0; i < RIVALS; i++) {
                int rel = (rival[i].s - (base + k - 1) * SEG_LEN) % TRACK_LEN;
                if (rel < 0) rel += TRACK_LEN;
                if (rel < SEG_LEN) {
                    for (j = n; j > 0 && (rival[order[j-1]].s % SEG_LEN) < (rival[i].s % SEG_LEN); j--) order[j] = order[j-1];
                    order[j] = i; n++;
                }
            }
            for (j = 0; j < n; j++) draw_car(&rival[order[j]], 0, 0);
        }
    }
}

/* ------------------------------------------------------------------ inside the car */

/* Point on a circle (angle in 1/1024 turns, 0 = right, counter-clockwise on screen). */
static Point on_circle(int cx, int cy, int r, int a)
{
    Point p; p.x = cx + ((icos(a) * r) >> 12); p.y = cy - ((isin(a) * r) >> 12); return p;
}

/* A flat disc; twelve corners keep the polygon inside poly2d's clipping buffers. */
static void disc(int cx, int cy, int r, Color c)
{
    Point p[12]; int i;
    for (i = 0; i < 12; i++) p[i] = on_circle(cx, cy, r, i * 85);
    poly2d(p, 12, c);
}

/* A thin bar from radius r0 to r1 at angle a, w pixels wide. */
static void spoke(int cx, int cy, int r0, int r1, int a, int w, Color c)
{
    Point p[4], n = on_circle(0, 0, w, a + 256);
    Point s0 = on_circle(cx, cy, r0, a), s1 = on_circle(cx, cy, r1, a);
    p[0].x = s0.x - n.x; p[0].y = s0.y - n.y; p[1].x = s0.x + n.x; p[1].y = s0.y + n.y;
    p[2].x = s1.x + n.x; p[2].y = s1.y + n.y; p[3].x = s1.x - n.x; p[3].y = s1.y - n.y;
    poly2d(p, 4, c);
}

/* ---- inside the car (since 1.3.0): a simplified real dashboard, slightly different per car ---- */
typedef struct {
    Color dash, trim, face, needle, rim;
    short gdx, gr, rimR, rimW;           /* gauge offset from the centre, gauge radius, wheel radius and rim thickness */
    unsigned char spokes, shift, vents;  /* 2, 3 or 4 spokes; rev-light bar; air vents */
} Cockpit;

static const Cockpit COCKPITS[NCARS] = {
    /* Gaviao: classic coupe, chrome trim, two round dials */
    { {30,32,40}, {176,180,190}, {14,16,22}, {255,140,30}, {96,94,104}, 66, 26, 58, 9, 3, 0, 0 },
    /* Touro: rugged, big wheel with two thick spokes, vents */
    { {56,36,22}, {214,108,30}, {24,16,12}, {255,200,60}, {128,88,58}, 70, 28, 62, 12, 2, 0, 1 },
    /* Vespa: compact, small wheel, closer dials */
    { {30,46,34}, {236,188,62}, {12,20,14}, {236,188,62}, {92,104,92}, 56, 22, 54, 8, 4, 0, 0 },
    /* Lobo: rally, red trim and a rev-light bar */
    { {22,22,26}, {218,28,30}, {10,10,14}, {255,70,50}, {70,70,78}, 62, 25, 52, 10, 3, 1, 0 },
    /* Falcao (1.5.0): Gaviao + Lobo, teal dash, orange trim, rev-light bar */
    { {18,40,44}, {235,140,30}, {10,16,18}, {255,170,50}, {78,90,92}, 64, 25, 55, 10, 3, 1, 0 },
    /* Onca (1.5.0): Touro + Vespa, amber trim, two thick spokes, vents */
    { {36,30,22}, {225,160,20}, {16,14,10}, {255,210,60}, {110,92,60}, 62, 24, 58, 11, 2, 0, 1 },
};

static int speed_shown(void)               /* km/h or mph, as chosen in the pause menu */
{
    return optMph ? player.speed * 159 / 512 : player.speed / 2;
}

/* A round gauge whose needle sweeps 270 degrees; t is 0..256, redFrom the start of the red zone. */
static void gauge(int cx, int cy, int r, int t, int ticks, int redFrom, const char *label, int value, const Cockpit *ck)
{
    Color rim = ck->trim, white = {235,235,235}, red = {230,40,30};
    char buf[8]; int i;
    disc(cx, cy, r + 3, rim);
    disc(cx, cy, r + 1, ck->dash);
    disc(cx, cy, r, ck->face);
    for (i = 0; i <= ticks; i++) {
        int tt = i * 256 / ticks, a = 640 - tt * 3;
        spoke(cx, cy, r - 6, r - 1, a, 1, tt >= redFrom ? red : white);
        if (i < ticks) spoke(cx, cy, r - 3, r - 1, a - 384 / ticks, 0, white);   /* minor tick */
    }
    spoke(cx, cy, -5, r - 8, 640 - clampi(t, 0, 256) * 3, 2, ck->needle);
    disc(cx, cy, 3, rim);
    text(cx - (str_len(label) * 3 - 1), cy + 7, label, 1, 200, 200, 210);
    if (value >= 0) { put_num(buf, value, 3); text(cx - 8, cy + 15, buf, 1, 255, 255, 255); }
}

/* Dashboard, two gauges and a steering wheel that turns with the car. up pushes it off screen. */
static void draw_cockpit(int up)
{
    const Cockpit *ck = &COCKPITS[carNo];
    Color roof = {14,14,16}, black = {8,8,10}, lit = ck->needle;
    Point p[8]; int a = -steerAnim * 30, i, y = up, cx = SCREEN_W / 2, wy = 240 + y, R = ck->rimR, W = ck->rimW;
    int roofH = 10 - up / 4;
    if (roofH > 0) {                                  /* roof edge and rear-view mirror */
        gfx_rect(0, 0, SCREEN_W, roofH, roof.r, roof.g, roof.b);
        gfx_rect(cx - 22, 0, 44, roofH + 6, black.r, black.g, black.b);
        gfx_rect(cx - 20, 0, 40, roofH + 4, 70, 90, 110);
    }
    /* dash top */
    p[0].x = 0;            p[0].y = 210 + y; p[1].x = 40;           p[1].y = 192 + y;
    p[2].x = SCREEN_W - 40; p[2].y = 192 + y; p[3].x = SCREEN_W;    p[3].y = 210 + y;
    p[4].x = SCREEN_W;     p[4].y = 240 + y; p[5].x = 0;            p[5].y = 240 + y;
    poly2d(p, 6, ck->trim);
    p[0].y += 3; p[1].y += 3; p[2].y += 3; p[3].y += 3;
    poly2d(p, 6, ck->dash);
    if (ck->vents)                                     /* air vents on both sides */
        for (i = 0; i < 3; i++) {
            gfx_rect(18, 206 + i * 5 + y, 40, 2, 6, 6, 8);
            gfx_rect(SCREEN_W - 58, 206 + i * 5 + y, 40, 2, 6, 6, 8);
        }
    /* instrument hood above the wheel */
    p[0].x = cx - 108; p[0].y = 222 + y; p[1].x = cx - 100; p[1].y = 172 + y; p[2].x = cx - 76; p[2].y = 164 + y;
    p[3].x = cx + 76;  p[3].y = 164 + y; p[4].x = cx + 100; p[4].y = 172 + y; p[5].x = cx + 108; p[5].y = 222 + y;
    poly2d(p, 6, ck->trim);
    p[0].x += 2; p[1].x += 2; p[1].y += 2; p[2].y += 2; p[3].y += 2; p[4].y += 2; p[4].x -= 2; p[5].x -= 2; p[0].y += 0;
    poly2d(p, 6, ck->dash);
    {   /* dials: speed on the left, revs on the right, gear in the middle */
        int kmax = optMph ? 150 : 240, t = speed_shown() * 256 / kmax;
        char g[4];
        gauge(cx - ck->gdx, 192 + y, ck->gr, t, optMph ? 10 : 12, 9999, optMph ? "MPH" : "KMH", speed_shown(), ck);
        gauge(cx + ck->gdx, 192 + y, ck->gr, rpmNow * 256 / 270, 9, 210, "RPM", -1, ck);
        gfx_rect(cx - 11, 166 + y, 22, 17, ck->trim.r, ck->trim.g, ck->trim.b);
        gfx_rect(cx - 10, 167 + y, 20, 15, ck->face.r, ck->face.g, ck->face.b);
        put_num(g, gearNow, 1);
        text(cx - 5, 169 + y, g, 2, lit.r, lit.g, lit.b);
        if (ck->shift)                                 /* rev lights above the hood */
            for (i = 0; i < 8; i++) {
                int on = rpmNow * 9 / 270 > i;
                Color c = i < 5 ? (Color){40,220,80} : i < 7 ? (Color){250,210,40} : (Color){240,40,30};
                gfx_rect(cx - 36 + i * 9, 154 + y, 7, 5, on ? c.r : 30, on ? c.g : 30, on ? c.b : 34);
            }
    }
    {   /* steering wheel: a ring of sixteen segments, spokes, a hub and a marker at the top */
        static const short SP[3][4] = {{0, 512, 0, 0}, {0, 512, 768, 0}, {0, 256, 512, 768}};
        int n = ck->spokes == 2 ? 2 : ck->spokes == 3 ? 3 : 4, k = n == 2 ? 0 : n == 3 ? 1 : 2;
        for (i = 0; i < 16; i++) {
            Point q[4];
            q[0] = on_circle(cx, wy, R, a + i * 64);     q[1] = on_circle(cx, wy, R, a + i * 64 + 64);
            q[2] = on_circle(cx, wy, R - W, a + i * 64 + 64); q[3] = on_circle(cx, wy, R - W, a + i * 64);
            poly2d(q, 4, ck->rim);
        }
        for (i = 0; i < n; i++) spoke(cx, wy, 0, R - W + 3, a + SP[k][i], n == 2 ? 6 : 4, ck->rim);
        spoke(cx, wy, R - W - 1, R + 1, a + 256, 3, ck->needle);    /* top marker */
        disc(cx, wy, 14, ck->trim);
        disc(cx, wy, 11, ck->rim);
        disc(cx, wy, 5, ck->trim);
    }
}

static void draw_hud(void)
{
    char buf[32], *d;
    int i, kmh = speed_shown();
    d = put_str(buf, "VOLTA "); d = put_num(d, curLap, 1); d = put_str(d, "/"); put_num(d, LAPS, 1);
    text_shadow(8, 8, buf, 1, 255, 255, 255);
    d = put_str(buf, "POS "); d = put_num(d, place, 1); d = put_str(d, "/"); put_num(d, RIVALS + 1, 1);
    text_shadow(8, 20, buf, 2, 255, 220, 60);
    if (gameMode) { d = put_str(buf, "CAMPEONATO "); d = put_num(d, champStage + 1, 1); d = put_str(d, "/"); put_num(d, NTRACKS, 1); text_shadow(8, 38, buf, 1, 255, 160, 60); }
    put_time(buf, raceTime); text_shadow(262 + UI_R, 8, buf, 1, 255, 255, 255);
    if (bestLap) { d = put_str(buf, "MELHOR "); put_time(d, bestLap); text_shadow(220 + UI_R, 20, buf, 1, 120, 255, 200); }
    if (vDash >= 40) {                       /* outside views: speed in the corner */
        put_num(buf, kmh, 3); text_shadow(238 + UI_R, 208, buf, 3, 255, 255, 255);
        text_shadow(294 + UI_R, 222, optMph ? "MPH" : "KMH", 1, 255, 220, 60);
        text_shadow(8, 212, CARS[carNo].name, 1, 255, 220, 60);
    }
    if (TURBO_CAR(carNo)) {
        int ty = vDash >= 40 ? 212 : 34;      /* inside the car the bar moves to the top */
        text_shadow(vDash >= 40 ? 52 : 8, ty, "TURBO", 1, 255, 255, 255);
        gfx_rect(8, ty + 10, 82, 8, 30, 20, 20);
        for (i = 0; i < boost / 5; i++) gfx_rect(9 + i * 4, ty + 11, 3, 6, 255, 140, 30);
    }
    /* minimap */
    {
        static const unsigned char dot[4] = {0, 1, 2, 3};
        for (i = 0; i < SEGS; i += 4) gfx_rect(272 + UI_R + MINI[trackNo][i][0], 62 + MINI[trackNo][i][1], 2, 2, 250, 245, 230);
        for (i = 0; i <= RIVALS; i++) {
            const Car *c = i < RIVALS ? &rival[dot[i]] : &player;
            int k = ((c->s / SEG_LEN) % SEGS + SEGS) % SEGS, z = i < RIVALS ? 3 : 5;
            gfx_rect(272 + UI_R + MINI[trackNo][k][0] - z / 2, 62 + MINI[trackNo][k][1] - z / 2, z + 1, z + 1, c->col.r, c->col.g, c->col.b);
        }
    }
}

void game_render(void)
{
    const Track *t = &TRACKS[trackNo];
    Vec c, at; int rx, rz, camS, yawHeading, camX;
    char buf[40], *d;

#ifdef INTRO_VIDEO
    if (state == ST_INTRO) {
        gfx_rect(0, 0, SCREEN_W, SCREEN_H, 0, 0, 0);
        gfx_intro(introTick / 3 > 99 ? 99 : introTick / 3);
        return;
    }
#endif
    focalNow = FOCAL - (state >= ST_RACE ? player.speed * 22 / CARS[carNo].top : 0);
    camS = player.s - vBack;
    track_at(camS + 750, &c, &rx, &rz);
    camSin = -rz; camCos = rx;               /* forward = (-rz, rx) */
    track_at(camS, &c, &rx, &rz);
    track_at(player.s, &at, &rx, &rz);
    camX = player.x * vLat / 256;
    cam.x = c.x + ((camCos * camX) >> 12);
    cam.z = c.z - ((camSin * camX) >> 12);
    cam.y = (c.y > at.y ? c.y : (c.y + at.y) / 2) + vUp + player.air / 2;

    {
        int best = 0, bestDot = -0x7fffffff, a, lo, hi;
        for (a = 0; a < 1024; a += 8) {                      /* coarse search ... */
            int dot = isin(a) * camSin + icos(a) * camCos;   /* forward = (camSin, camCos) in the world */
            if (dot > bestDot) { bestDot = dot; best = a; }
        }
        lo = best - 8; hi = best + 8; bestDot = -0x7fffffff;
        for (a = lo; a <= hi; a++) {                         /* ... then one step at a time: smooth scroll */
            int dot = isin(a) * camSin + icos(a) * camCos;
            if (dot > bestDot) { bestDot = dot; best = a; }
        }
        yawHeading = best & 1023;
    }
    draw_backdrop(yawHeading);
    draw_world(((camS % TRACK_LEN) + TRACK_LEN) % TRACK_LEN);
    if (vBack > 450) draw_car(&player, state <= ST_TITLE ? 0 : steerAnim, boosting);   /* hidden inside and in the track view */

    if (state == ST_SPLASH) {
        text_center(14, "BAJA CHALLENGE", 3, 255, 140, 40);
        text_center(50, "CORRIDA OFF-ROAD", 1, 255, 255, 255);
        gfx_rect(0, 196, SCREEN_W, 44, 30, 20, 14);
        if ((splashTick / 15) & 1) text_center(204, "APERTE START", 2, 255, 220, 60);
        text_center(226, "COPYRIGHT 2026 ANDRE BISMARA", 1, 220, 180, 140);
        return;
    }
    if (state == ST_CHAMP) {
        int ord[RIVALS + 1], i, j, n = RIVALS + 1;
        for (i = 0; i < n; i++) ord[i] = i;
        for (i = 1; i < n; i++) { int v = ord[i]; for (j = i; j > 0 && champ_better(v, ord[j - 1]); j--) ord[j] = ord[j - 1]; ord[j] = v; }
        gfx_rect(16 + UI_C, 16, 288, 208, 24, 16, 12);
        text_center(22, "CAMPEONATO", 3, 255, 220, 60);
        text_center(54, "POS  CARRO      P1  P2  P3  P4  P5  MEDIA", 1, 200, 200, 200);
        for (i = 0; i < n; i++) {
            int id = ord[i], av = champ_avg(id), you = id == 0;
            const char *nm = CARS[id ? rival[id - 1].kind : carNo].name;
            char row[48], *q = row;
            q = put_num(q, i + 1, 1); q = put_str(q, "    "); q = put_str(q, nm);
            while (q - row < 15) *q++ = ' ';
            for (j = 0; j <= champStage; j++) { q = put_num(q, champPos[id][j], 1); q = put_str(q, "   "); }
            q = put_str(q, " "); q = put_num(q, av / 100, 1); q = put_str(q, "."); put_num(q, av % 100, 2);
            text_center(72 + i * 18, row, 1, 255, you ? 220 : 255, you ? 60 : 255);
        }
        if (ord[0] == 0) text_center(170, "VOCE E O CAMPEAO!", 2, 255, 220, 60);
        else { d = put_str(buf, "VOCE FICOU EM LUGAR "); for (i = 0; ord[i] != 0; i++) ; put_num(d, i + 1, 1); text_center(170, buf, 2, 255, 255, 255); }
        if ((frameCount / 15) & 1) text_center(200, "APERTE START", 1, 255, 160, 60);
        return;
    }
    if (state == ST_TITLE) {
        text_center(18, "BAJA CHALLENGE", 3, 255, 140, 40);
        text_center(60, "CORRIDA OFF-ROAD", 1, 255, 255, 255);
        if (gameMode) text_center(76, "CAMPEONATO: 5 PISTAS", 1, 255, 160, 60);
        else { d = put_str(buf, "<  "); d = put_str(d, t->name); put_str(d, "  >"); text_center(76, buf, 1, 255, 255, 255); }
        text_center(90, CARS[carNo].name, 2, 255, 220, 60);
        text_center(108, CARS[carNo].desc, 1, 255, 255, 255);
        d = put_str(buf, gameMode ? "CAMPEONATO  VOLTAS: " : "CORRIDA LIVRE  VOLTAS: "); put_num(d, numLaps, 1);
        text_center(124, buf, 1, 120, 220, 255);
#ifdef TOUCH_UI
        text_center(136, "CAM: MODO    FREIO: VOLTAS", 1, 200, 200, 200);
#else
        text_center(136, "TRIANGULO: MODO    QUADRADO: VOLTAS", 1, 200, 200, 200);
#endif
        if ((frameCount / 15) & 1) text_center(150, "APERTE START", 1, 255, 220, 60);
        gfx_rect(0, 202, SCREEN_W, 38, 30, 20, 14);
        text_center(205, gameMode ? "CIMA/BAIXO: CARRO" : "ESQ/DIR: PISTA   CIMA/BAIXO: CARRO", 1, 255, 235, 200);
#ifdef TOUCH_UI /* Android: on-screen buttons instead of a PlayStation pad */
        text_center(216, "ACEL: ACELERA  FREIO: FREIA  MAO: DE MAO", 1, 220, 180, 140);
        text_center(227, "CAM: TROCA A CAMERA (4 VISTAS)", 1, 220, 180, 140);
#else
        text_center(216, "X: ACELERA  QUADRADO: FREIA  O: DE MAO", 1, 220, 180, 140);
        text_center(227, "TRIANGULO: TROCA A CAMERA (4 VISTAS)", 1, 220, 180, 140);
#endif
        return;
    }
    if (vDash < 90) draw_cockpit(vDash * 3);
    draw_hud();
    if (state == ST_COUNT) {
        put_num(buf, (timer + FPS - 1) / FPS, 1);
        text_center(70, buf, 6, 255, 220, 60);
    } else if (state == ST_RACE && raceTime < FPS) {
        text_center(70, "JA!", 6, 80, 255, 120);
    } else if (state == ST_RACE && curLap == LAPS && raceTime - lapStart < FPS * 2) {
        text_center(50, "ULTIMA VOLTA", 2, 255, 255, 255);
    } else if (state == ST_RACE && player.air > 60) {
        text_center(50, "NO AR!", 2, 255, 255, 255);
    } else if (state == ST_RACE && offroad) {
        text_center(50, "FORA DA PISTA", 1, 255, 255, 255);
    } else if (state == ST_PAUSE) {
        int row;
        gfx_rect(56 + UI_C, 34, 208, 176, 24, 16, 12);
        text_center(42, "PAUSA", 3, 255, 255, 255);
        for (row = 0; row < P_ROWS; row++) {
            int sel = row == pauseRow;
            if (row == P_RESUME) put_str(buf, "CONTINUAR");
            else if (row == P_OUTPUT) { d = put_str(buf, "SAIDA: "); put_str(d, optStereo ? "ESTEREO" : "MONO"); }
            else if (row == P_SFX) { d = put_str(buf, "EFEITOS: "); put_num(d, optSfx, 1); }
            else if (row == P_MUSIC) { d = put_str(buf, "MUSICA: "); put_num(d, optMusic, 1); }
            else if (row == P_UNIT) { d = put_str(buf, "VELOCIDADE: "); put_str(d, optMph ? "MPH" : "KM/H"); }
            else put_str(buf, "MENU PRINCIPAL");
            if (sel) gfx_rect(62 + UI_C, 74 + row * 17, 196, 15, 120, 60, 20);
            text_center(78 + row * 17, buf, 1, 255, sel ? 220 : 255, sel ? 60 : 255);
        }
        text_center(190, "CIMA/BAIXO E ESQ/DIR", 1, 220, 180, 140);
    } else if (state == ST_FINISH) {
        text_center(40, place == 1 ? "VITORIA!" : "CHEGADA!", 4, 255, 220, 60);
        d = put_str(buf, "POSICAO "); put_num(d, place, 1);
        text_center(84, buf, 2, 255, 255, 255);
        d = put_str(buf, "TEMPO "); put_time(d, player.finish);
        text_center(106, buf, 2, 255, 255, 255);
        d = put_str(buf, "MELHOR VOLTA "); put_time(d, bestLap);
        text_center(128, buf, 1, 120, 255, 200);
        if (gameMode) { d = put_str(buf, "PROVA "); d = put_num(d, champStage + 1, 1); d = put_str(d, "/"); put_num(d, NTRACKS, 1); text_center(66, buf, 1, 255, 160, 60); }
        if (timer > FPS) text_center(150, gameMode ? (champStage + 1 < NTRACKS ? "START: PROXIMA PROVA" : "START: RESULTADO") : "APERTE START", gameMode ? 1 : 2, 255, 140, 40);
    }
}
