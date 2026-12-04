/* Dreamcast hardware renderer: the game submits convex polygons back to front; each one gets a slightly
   nearer depth than the one before and goes to the PowerVR opaque list, at 640x480. */
#include <kos.h>
#include "platform.h"

static pvr_poly_hdr_t hdr;
static float depth;

void gfx_init(void)
{
    pvr_init_params_t par = { { PVR_BINSIZE_32, PVR_BINSIZE_0,   /* big cars put many polygons in one tile: */ PVR_BINSIZE_0, PVR_BINSIZE_0, PVR_BINSIZE_0 },
                              1024 * 1024, 0, 0, 0, 6 };           /* with 16/3 the tile lists could overflow (flicker) */
    pvr_poly_cxt_t cxt;
    vid_set_mode(DM_640x480, PM_RGB565);
    pvr_init(&par);
    pvr_poly_cxt_col(&cxt, PVR_LIST_OP_POLY);
    cxt.gen.culling = PVR_CULLING_NONE;
    pvr_poly_compile(&hdr, &cxt);
}

static pvr_ptr_t sky_tex[5];
static pvr_poly_hdr_t sky_hdr[5];
void gfx_set_sky(int i, const void *data)
{
    pvr_poly_cxt_t cxt;
    sky_tex[i] = pvr_mem_malloc(1024 * 256 * 2);
    if (!sky_tex[i]) return;
    pvr_txr_load(data, sky_tex[i], 1024 * 256 * 2);
    pvr_poly_cxt_txr(&cxt, PVR_LIST_OP_POLY, PVR_TXRFMT_RGB565 | PVR_TXRFMT_NONTWIDDLED, 1024, 256, sky_tex[i], PVR_FILTER_BILINEAR);
    cxt.gen.culling = PVR_CULLING_NONE;
    pvr_poly_compile(&sky_hdr[i], &cxt);
}

static void tvertex(float x, float y, float u, float v, int last)
{
    pvr_vertex_t p;
    p.flags = last ? PVR_CMD_VERTEX_EOL : PVR_CMD_VERTEX;
    p.x = x; p.y = y; p.z = depth; p.u = u; p.v = v; p.argb = 0xFFFFFFFF; p.oargb = 0;
    pvr_prim(&p, sizeof p);
}

int gfx_sky(int track, int shift, int pano, int horizon)
{
    float u = (float)shift / pano, u1 = u + (float)SCREEN_W / pano, h = horizon * 2.0f;
    if (track < 0 || track > 4 || !sky_tex[track]) return 0;
    depth += 0.001f;
    pvr_prim(&sky_hdr[track], sizeof(pvr_poly_hdr_t));     /* the texture repeats, so the seam needs no split */
    tvertex(0, 0, u, 0, 0); tvertex(640, 0, u1, 0, 0); tvertex(0, h, u, 0.998f, 0); tvertex(640, h, u1, 0.998f, 1);
    pvr_prim(&hdr, sizeof hdr);
    return 1;
}

static pvr_poly_hdr_t road_hdr[5];
static int road_ok[5];
void gfx_set_road(int i, const void *data)
{
    pvr_poly_cxt_t cxt;
    pvr_ptr_t t = pvr_mem_malloc(256 * 256 * 2);
    if (!t) return;
    pvr_txr_load(data, t, 256 * 256 * 2);
    pvr_poly_cxt_txr(&cxt, PVR_LIST_OP_POLY, PVR_TXRFMT_RGB565 | PVR_TXRFMT_NONTWIDDLED, 256, 256, t, PVR_FILTER_BILINEAR);
    cxt.gen.culling = PVR_CULLING_NONE;
    pvr_poly_compile(&road_hdr[i], &cxt);
    road_ok[i] = 1;
}

static void tvertex(float x, float y, float u, float v, int last);
void gfx_road(const TexT (*p)[4], int n, int track)
{
    int k, lo = 1, hi = n - 1;
    if (track < 0 || track > 4 || !road_ok[track] || n < 3) return;
    depth += 0.001f;
    pvr_prim(&road_hdr[track], sizeof(pvr_poly_hdr_t));
    tvertex(p[0][0], p[0][1], p[0][2] / 256, p[0][3] / 256, 0);
    for (k = 1; k < n; k++) {
        const float *q = p[(k & 1) ? lo++ : hi--];
        tvertex(q[0], q[1], q[2] / 256, q[3] / 256, k == n - 1);
    }
    pvr_prim(&hdr, sizeof hdr);
}

/* one intro frame (256x144 in a 256x256 texture), drawn 640x360 in the middle */
static pvr_ptr_t intro_tex;
static pvr_poly_hdr_t intro_hdr;
const void *intro_frame(int frame);
void gfx_intro(int frame)
{
    static int shown = -1;
    if (!intro_tex) {
        pvr_poly_cxt_t cxt;
        if (!(intro_tex = pvr_mem_malloc(256 * 256 * 2))) return;
        pvr_poly_cxt_txr(&cxt, PVR_LIST_OP_POLY, PVR_TXRFMT_RGB565 | PVR_TXRFMT_NONTWIDDLED, 256, 256, intro_tex, PVR_FILTER_BILINEAR);
        cxt.gen.culling = PVR_CULLING_NONE;
        pvr_poly_compile(&intro_hdr, &cxt);
    }
    if (frame != shown) {
        const void *d = intro_frame(frame);
        if (!d) return;
        pvr_txr_load((void *)d, intro_tex, 256 * 144 * 2); shown = frame;
    }
    depth += 0.001f;
    pvr_prim(&intro_hdr, sizeof intro_hdr);
    tvertex(0, 60, 0, 0, 0); tvertex(640, 60, 1, 0, 0); tvertex(0, 420, 0, 0.5605f, 0); tvertex(640, 420, 1, 0.5605f, 1);
    pvr_prim(&hdr, sizeof hdr);
}

void gfx_begin(void)
{
    pvr_wait_ready();
    pvr_scene_begin();
    pvr_list_begin(PVR_LIST_OP_POLY);
    pvr_prim(&hdr, sizeof hdr);
    depth = 1.0f;
}

void gfx_end(void) { pvr_list_finish(); pvr_scene_finish(); }

static void vertex(float x, float y, uint32_t argb, int last)
{
    pvr_vertex_t v;
    v.flags = last ? PVR_CMD_VERTEX_EOL : PVR_CMD_VERTEX;
    v.x = x; v.y = y; v.z = depth; v.u = v.v = 0.0f; v.argb = argb; v.oargb = 0;
    pvr_prim(&v, sizeof v);
}

static uint32_t pack(int r, int g, int b)
{
    r = r < 0 ? 0 : r > 255 ? 255 : r; g = g < 0 ? 0 : g > 255 ? 255 : g; b = b < 0 ? 0 : b > 255 ? 255 : b;
    return 0xFF000000u | (r << 16) | (g << 8) | b;
}

void gfx_poly(const Point *p, int n, int r, int g, int b)
{
    uint32_t c = pack(r, g, b);
    int k, lo = 1, hi = n - 1;
    if (n < 3) return;
    depth += 0.001f;
    vertex(p[0].x, p[0].y, c, 0);       /* PIXEL_K 2: game units are already 640x480 pixels */
    for (k = 1; k < n; k++) {           /* convex polygon as a strip: 0, 1, n-1, 2, n-2 ... */
        const Point *q = &p[(k & 1) ? lo++ : hi--];
        vertex(q->x, q->y, c, k == n - 1);
    }
}

void gfx_rect(int x, int y, int w, int h, int r, int g, int b)
{
    uint32_t c = pack(r, g, b);
    float x0 = x * 2.0f, y0 = y * 2.0f, x1 = (x + w) * 2.0f, y1 = (y + h) * 2.0f;
    depth += 0.001f;
    vertex(x0, y0, c, 0); vertex(x1, y0, c, 0); vertex(x0, y1, c, 0); vertex(x1, y1, c, 1);
}
