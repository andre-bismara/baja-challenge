/* Dreamcast hardware renderer: the game submits convex polygons back to front; each one gets a slightly
   nearer depth than the one before and goes to the PowerVR opaque list, at 640x480. */
#include <kos.h>
#include "platform.h"

static pvr_poly_hdr_t hdr;
static float depth;

void gfx_init(void)
{
    pvr_init_params_t par = { { PVR_BINSIZE_16, PVR_BINSIZE_0, PVR_BINSIZE_0, PVR_BINSIZE_0, PVR_BINSIZE_0 },
                              1024 * 1024, 0, 0, 0, 3 };
    pvr_poly_cxt_t cxt;
    vid_set_mode(DM_640x480, PM_RGB565);
    pvr_init(&par);
    pvr_poly_cxt_col(&cxt, PVR_LIST_OP_POLY);
    cxt.gen.culling = PVR_CULLING_NONE;
    pvr_poly_compile(&hdr, &cxt);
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
