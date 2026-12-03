/* Host test: runs simtest and checks that in top gear the engine revs stay fixed (shared core: PS1, N64, Dreamcast).
   game.c is included so its statics are visible; soft.c is built with -Dsnd_engine=soft_snd_engine. */
#include <stdio.h>
#include <stdlib.h>
#include "game.c"
static long topo, errados;
static void relatorio(void) {
    fprintf(stderr, "motor %ld %ld\n", topo, errados);
    if (!topo || errados) _Exit(1);
}
void snd_engine(int rate, int boosting, int on) {
    static int reg;
    if (!reg) { reg = 1; atexit(relatorio); }
    (void)rate; (void)boosting;
    if (on && gearNow == CARS[carNo].ngears) { topo++; if (rpmNow != 110 + 146 * 62 / 100) errados++; }
}
