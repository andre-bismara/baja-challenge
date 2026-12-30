/* Graphics of the N64 version through the RCP's rasteriser (RDP). The CPU computes the edge and
   texture coefficients and writes an RDP command list in RDRAM; the RSP is not used. Flat polygons
   use the primitive colour; the road is bilinear-textured; the sky is drawn as texture rectangles.
   Painter's order from the shared core, so no Z-buffer. */
#include <stdint.h>
#include "platform.h"
#include "gfx_rdp.h"
#include "n64_tex.h"

#define DPC(o)  (*(volatile uint32_t *)(0xA4100000u + (o)))
#define WORDS   65536
#define SLIVER  0.0f
static inline float fabsf(float v) { return v < 0 ? -v : v; }
#define PHYS(p) ((uint32_t)(p) & 0x1FFFFFFFu)

static uint32_t list[WORDS] __attribute__((aligned(16)));
static volatile uint32_t *cmd;
static int len, back = 1;
static int mode;                  /* 0 none, 1 flat colour, 2 road, 3 sky */
static int loadedRoad = -1;
static uint32_t color;

static void put(uint32_t a, uint32_t b) { if (len < WORDS - 4) { cmd[len++] = a; cmd[len++] = b; } }
static int room(int n) { return len + n < WORDS - 16; }

void rdp_begin(void)
{
    cmd = (volatile uint32_t *)(0xA0000000u | PHYS(list));
    len = 0; mode = 0; loadedRoad = -1; color = 0;
    put(0x3F180000u | (SCREEN_W - 1), back ? RDP_FB1 : RDP_FB0);       /* colour image, 32 bit */
    put(0x2D000000u, (SCREEN_W << 14) | (SCREEN_H << 2));              /* scissor */
}

uint32_t rdp_end(void (*idle)(void))
{
    uint32_t done = back ? RDP_FB1 : RDP_FB0;
    /* put() stops at WORDS - 4, so the tail always has room for sync full;
       dropping it would leave DPC PIPE_BUSY set forever in the wait below. */
    cmd[len++] = 0x29000000u; cmd[len++] = 0;                          /* sync full */
    DPC(0x0C) = 0x15;                                                  /* RDRAM source, no freeze, no flush */
    DPC(0x00) = PHYS(list);
    DPC(0x04) = PHYS(list) + len * 4;
    while (DPC(0x08) != PHYS(list) + (uint32_t)len * 4 || (DPC(0x0C) & 0x160)) idle();
    back ^= 1;
    return done;
}

/* One-cycle pipeline: combiner output = primitive colour (flat) or texel (textured). */
static void set_mode(int m)
{
    if (mode == m) return;
    mode = m;
    put(0x27000000u, 0);                                               /* sync pipe */
    put(0x2F000000u | (m == 2 ? 1u << 13 : 0) | (6u << 9) | (3u << 4), 0);
    if (m == 4) {            /* Gouraud ramp: texel (light ramp) x primitive colour, both cycles */
        put(0x3C000000u | (1u << 20) | (3u << 15) | (7u << 12) | (7u << 9) | (1u << 5) | 3u,
            (15u << 28) | (15u << 24) | (7u << 21) | (7u << 18) | (7u << 15) | (7u << 12) | (6u << 9) | (7u << 6) | (7u << 3) | 6u);
        return;
    }
    {
        uint32_t d = m == 1 ? 3 : 1;
        put(0x3C000000u | (15u << 20) | (31u << 15) | (7u << 12) | (7u << 9) | (15u << 5) | 31u,
            (15u << 28) | (15u << 24) | (7u << 21) | (7u << 18) | (d << 15) | (7u << 12) | (6u << 9) | (d << 6) | (7u << 3) | 6u);
    }
}

static void flat(int r, int g, int b)
{
    uint32_t c = ((uint32_t)r << 24) | ((uint32_t)g << 16) | ((uint32_t)b << 8) | 0xFF;
    set_mode(1);
    if (c != color) { put(0x27000000u, 0); put(0x3A000000u, c); color = c; }
}

static int fx(float v) { return (int)(v * 65536.0f); }
static int quarter(float y) { return (int)(y * 4.0f + (y < 0 ? -0.5f : 0.5f)); }

/* Triangle with corners {x, y, s, t} (s, t in texel * 32). */
static void triangle(const float *a, const float *b, const float *c, int kind)  
{
    const float *t;
    float y1, y2, y3, hx, hy, mx, my, lx, ly, ish, ism, isl, fy, area;
    int i, textured = kind == 1;
    if (b[1] < a[1]) { t = a; a = b; b = t; }
    if (c[1] < b[1]) { t = b; b = c; c = t; }
    if (b[1] < a[1]) { t = a; a = b; b = t; }
    y1 = quarter(a[1]) * 0.25f; y2 = quarter(b[1]) * 0.25f; y3 = quarter(c[1]) * 0.25f;
    hx = c[0] - a[0]; hy = y3 - y1; mx = b[0] - a[0]; my = y2 - y1; lx = c[0] - b[0]; ly = y3 - y2;
    area = hx * my - hy * mx;
    if (hy < 0.5f || (area > -2.0f && area < 2.0f) || !room(40)) return;
    ish = hx / hy; ism = my > 0 ? mx / my : 0; isl = ly > 0 ? lx / ly : 0;
    /* GLideN64 rebuilds the last corner as the crossing of two edge lines (slopes cut to 1/16384): nearly parallel
       edges (thin slivers) throw that corner far away and draw spikes, so such triangles are dropped */
    if ((my > 0 && fabsf(ish - ism) < SLIVER) || (ly > 0 && fabsf(ish - isl) < SLIVER)) return;
    fy = (float)(quarter(y1) >> 2) - y1;
    put(((textured ? 0x0Au : 0x08u) << 24) | (area < 0 ? 1u << 23 : 0) | (quarter(y3) & 0x3FFF),
        ((uint32_t)(quarter(y2) & 0x3FFF) << 16) | (quarter(y1) & 0x3FFF));
    put(fx(ly > 0 ? b[0] + ((float)(quarter(y2) >> 2) - y2) * isl : b[0]), fx(isl));   /* flat bottom: exact x (GLideN64 crosses M with L there) */
    put(fx(a[0] + fy * ish), fx(ish));
    put(fx(a[0] + fy * ism), fx(ism));
    if (textured) {
        float dx[2], dy[2], de[2], v[2]; int V[2], X[2], E[2], Y[2];
        for (i = 0; i < 2; i++) {
            float hs = c[2 + i] - a[2 + i], ms = b[2 + i] - a[2 + i];
            dx[i] = (hs * my - hy * ms) / area;
            dy[i] = (hx * ms - hs * mx) / area;
            de[i] = dy[i] + dx[i] * ish;
            v[i] = a[2 + i] + fy * de[i];
            V[i] = fx(v[i]); X[i] = fx(dx[i]); E[i] = fx(de[i]); Y[i] = fx(dy[i]);
        }
#define HI(q) (((uint32_t)(q)[0] & 0xFFFF0000u) | ((uint32_t)(q)[1] >> 16))
#define LO(q) (((uint32_t)(q)[0] << 16) | ((uint32_t)(q)[1] & 0xFFFFu))
        put(HI(V), 0); put(HI(X), 0); put(LO(V), 0); put(LO(X), 0);
        put(HI(E), 0); put(HI(Y), 0); put(LO(E), 0); put(LO(Y), 0);
    }
}

void gfx_rect(int x, int y, int w, int h, int r, int g, int b)
{
    int x1 = x + w, y1 = y + h;
    if (x < 0) x = 0;
    if (y < 0) y = 0;
    if (x1 > SCREEN_W) x1 = SCREEN_W;
    if (y1 > SCREEN_H) y1 = SCREEN_H;
    if (x >= x1 || y >= y1 || !room(12)) return;
    flat(r, g, b);
    put(0x36000000u | (x1 << 14) | (y1 << 2), (x << 14) | (y << 2));
}

/* Gouraud polygon through the TEXTURED triangle path (GLideN64 rebuilds shaded 0x0C triangles with spikes): the colour is
   primitive x a 64-texel light ramp, and each corner's light (0..138, 128 = 1.0) is its texture coordinate. */
static uint16_t ramp[64] __attribute__((aligned(16)));
static int rampLoaded;
void gfx_poly_g(const Point *p, int n, int r, int g, int b, const unsigned char *light)
{
    float q[3][4]; int k, j;
    uint32_t c;
    if (!rampLoaded) { for (j = 0; j < 64; j++) { int v = (j * 31 + 31) / 63; ramp[j] = (uint16_t)((v << 11) | (v << 6) | (v << 1) | 1); } rampLoaded = 1; }
    if (!room(64)) return;
    r = r * 138 / 128; g = g * 138 / 128; b = b * 138 / 128;
    c = ((uint32_t)(r > 255 ? 255 : r) << 24) | ((uint32_t)(g > 255 ? 255 : g) << 16) | ((uint32_t)(b > 255 ? 255 : b) << 8) | 0xFF;
    if (mode != 4) {
        set_mode(4); loadedRoad = -1;
        put(0x3D100000u | 63, PHYS(ramp));
        put(0x28000000u, 0);
        put(0x35100000u | (16 << 9), 0);
        put(0x26000000u, 0);
        put(0x34000000u, (63u << 14));
        color = 0;
    }
    if (c != color) { put(0x27000000u, 0); put(0x3A000000u, c); color = c; }
    for (k = 2; k < n; k++) {
        int ix[3] = {0, k - 1, k};
        for (j = 0; j < 3; j++) {
            int s = light[ix[j]]; if (s > 138) s = 138;
            q[j][0] = p[ix[j]].x; q[j][1] = p[ix[j]].y; q[j][2] = (float)(s * 63 / 138) * 32.0f; q[j][3] = 0;
        }
        triangle(q[0], q[1], q[2], 1);
    }
}

void gfx_poly(const Point *p, int n, int r, int g, int b)
{
    float q[3][4] = {{0}};
    int k;
    if (n < 3 || !room(50)) return;
    flat(r, g, b);
    q[0][0] = p[0].x; q[0][1] = p[0].y;
    for (k = 2; k < n; k++) {
        q[1][0] = p[k - 1].x; q[1][1] = p[k - 1].y; q[2][0] = p[k].x; q[2][1] = p[k].y;
        triangle(q[0], q[1], q[2], 1);
    }
}

int gfx_sky(int track, int shift, int pano, int horizon)
{
    int row, col, u0, u1, dsdx;
    if (track < 0 || track > 4 || horizon <= 0 || !room(400)) return 0;
    set_mode(3); loadedRoad = -1;
    u0 = shift * 512 / pano; u1 = (shift + SCREEN_W) * 512 / pano + 1; dsdx = 512 * 1024 / pano;
    put(0x3D100000u | 511, PHYS(SKY_TEX[track]));
    for (row = 0; row < 4; row++) {
        int y0 = row * horizon / 4, y1 = (row + 1) * horizon / 4, t = row * 32;
        for (col = u0 & ~63; col < u1; col += 64) {
            int s = col & 511;
            int x0 = col * pano / 512 - shift, x1 = (col + 64) * pano / 512 - shift;
            int ss = s << 5;
            if (x0 < 0) { ss += (-x0 * dsdx) >> 5; x0 = 0; }
            if (x1 > SCREEN_W) x1 = SCREEN_W;
            if (x1 <= x0) continue;
            put(0x28000000u, 0);                                       /* sync tile */
            put(0x35100000u | (16 << 9), 0);                           /* tile 0: 64 texels per line */
            put(0x26000000u, 0);                                       /* sync load */
            put(0x34000000u | (s << 14) | (t << 2), ((s + 63) << 14) | ((t + 31) << 2));
            put(0x24000000u | (x1 << 14) | (y1 << 2), (x0 << 14) | (y0 << 2));
            put(((uint32_t)ss << 16) | (t << 5), ((uint32_t)dsdx << 16) | (32 * 1024 / (y1 - y0)));
        }
    }
    return 1;
}

static void load_road(int track)
{
    put(0x27000000u, 0); put(0x28000000u, 0); put(0x26000000u, 0);
    put(0x3D100000u | 63, PHYS(ROAD_TEX[track]));
    put(0x35100000u, 7u << 24);                                        /* load tile */
    put(0x33000000u, (7u << 24) | (2047u << 12) | 128);                /* 64x32 block */
    put(0x28000000u, 0);
    put(0x35100000u | (16 << 9), (5u << 14) | (6u << 4));              /* tile 0 wraps 64 x 32 */
    put(0x32000000u, (63u << 14) | (31u << 2));
    loadedRoad = track;
}

void gfx_road(const TexT (*p)[4], int n, int track)
{
    float q[16][4], bu, bv;
    int i, k;
    if (track < 0 || track > 4 || n > 16 || !room(200)) return;
    set_mode(2);
    if (loadedRoad != track) load_road(track);
    bu = p[0][2]; bv = p[0][3];
    for (i = 1; i < n; i++) { if (p[i][2] < bu) bu = p[i][2]; if (p[i][3] < bv) bv = p[i][3]; }
    bu = (float)(((int)bu) & ~255); bv = (float)(((int)bv) & ~255);   /* s10.5 range */
    for (i = 0; i < n; i++) {                                          /* 256 units = 64 x 32 texels */
        q[i][0] = p[i][0]; q[i][1] = p[i][1]; q[i][2] = (p[i][2] - bu) * 8.0f; q[i][3] = (p[i][3] - bv) * 4.0f;
    }
    for (k = 2; k < n; k++) triangle(q[0], q[k - 1], q[k], 1);
}

/* Intro video frame: 160x90 RGBA5551 in RDRAM, drawn 2x at y = 30 as texture-rectangle strips (a CPU write to the
   framebuffer is not shown by every video plugin, the RDP path is). 10 rows (3200 bytes) fit in the 4 KB TMEM. */
void rdp_image(const void *img)
{
    int r;
    if (!room(200)) return;
    set_mode(3); loadedRoad = -1;
    for (r = 0; r < 9; r++) {
        int y0 = 30 + r * 20, y1 = y0 + 20;
        put(0x3D100000u | 159, PHYS((const uint8_t *)img + r * 10 * 320));
        put(0x28000000u, 0);                                           /* sync tile */
        put(0x35100000u | (40 << 9), 0);                               /* tile 0: 160 texels per line */
        put(0x26000000u, 0);                                           /* sync load */
        put(0x34000000u, (159u << 14) | (9u << 2));
        put(0x24000000u | (320 << 14) | (y1 << 2), (0 << 14) | (y0 << 2));
        put(0, (512u << 16) | 512u);
    }
}
