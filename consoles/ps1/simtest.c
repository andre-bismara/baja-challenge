/* Desktop test: runs the game without a window, saves screenshots and finishes races.
   gcc -O2 -Isrc simtest.c src/game.c src/soft.c -o simtest && ./simtest prefix
   Covers the start screen, the car selection, the four camera views (and the glide
   between them) and three complete races. */
#include <stdio.h>
#include "platform.h"
#include "soft.h"
static void shot(const char *p, const char *n)
{
    char f[256]; FILE *o; int i;
    game_render(); snprintf(f, sizeof f, "%s%s.ppm", p, n); o = fopen(f, "wb");
    fprintf(o, "P6 %d %d 255\n", SCREEN_W, SCREEN_H);
    for (i = 0; i < SCREEN_W * SCREEN_H; i++) { fputc(fb[i] >> 16, o); fputc(fb[i] >> 8, o); fputc(fb[i], o); }
    fclose(o);
}
int main(int argc, char **argv)
{
    const char *p = argc > 1 ? argv[1] : "";
    int t, i, v; char n[32];
    game_init();
    for (i = 0; i < 40; i++) game_update(0);
    shot(p, "splash_a");
    for (i = 0; i < 160; i++) game_update(0);
    shot(p, "splash_b");
    game_update(BTN_START); game_update(0);                /* start screen -> car selection */
    for (i = 0; i < 20; i++) game_update(0);
    shot(p, "menu");
    for (t = 0; t < 3; t++) {
        game_update(BTN_START); game_update(0);
        for (i = 0; i < 4000; i++) {
            game_update(BTN_ACCEL);
            if (i == 130 || i == 420) { snprintf(n, sizeof n, "r%d_%d", t, i); shot(p, n); }
            if (t == 0 && i >= 200 && i % 150 == 0) {     /* change view; shots mid-glide and after it */
                game_update(BTN_ACCEL | BTN_CAM); game_update(BTN_ACCEL);
                for (v = 0; v < 3; v++) game_update(BTN_ACCEL);
                snprintf(n, sizeof n, "cam%d_glide", (i - 200) / 150 % 4); shot(p, n);
                for (v = 0; v < 40; v++) game_update(BTN_ACCEL);
                snprintf(n, sizeof n, "cam%d_end", (i - 200) / 150 % 4); shot(p, n);
            }
        }
        snprintf(n, sizeof n, "f%d", t); shot(p, n);
        game_update(BTN_START); game_update(0);          /* back to the menu */
        game_update(BTN_RIGHT); game_update(0); game_update(BTN_DOWN); game_update(0);
    }
    return 0;
}
