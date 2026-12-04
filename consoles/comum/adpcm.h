/* IMA ADPCM music (4 bits per sample, low nibble first), made by enc_adpcm.py. Played sequentially:
   adp_next() returns the next sample; adp_reset() rewinds (track change and loop). */
#ifndef ADPCM_H
#define ADPCM_H
#include <stdint.h>
typedef struct { int pred, idx; uint32_t pos; } Adp;
static void adp_reset(Adp *a) { a->pred = a->idx = 0; a->pos = 0; }
static int adp_decode(Adp *a, int c)
{
    static const int16_t step[89] = {7,8,9,10,11,12,13,14,16,17,19,21,23,25,28,31,34,37,41,45,50,55,60,66,73,80,88,97,107,
        118,130,143,157,173,190,209,230,253,279,307,337,371,408,449,494,544,598,658,724,796,876,963,1060,1166,1282,1411,
        1552,1707,1878,2066,2272,2499,2749,3024,3327,3660,4026,4428,4871,5358,5894,6484,7132,7845,8630,9493,10442,11487,
        12635,13899,15289,16818,18500,20350,22385,24623,27086,29794,32767};
    static const int8_t adj[8] = {-1,-1,-1,-1,2,4,6,8};
    int s = step[a->idx], d = s >> 3;
    if (c & 4) d += s;
    if (c & 2) d += s >> 1;
    if (c & 1) d += s >> 2;
    a->pred += (c & 8) ? -d : d;
    if (a->pred > 32767) a->pred = 32767; else if (a->pred < -32768) a->pred = -32768;
    a->idx += adj[c & 7];
    if (a->idx < 0) a->idx = 0; else if (a->idx > 88) a->idx = 88;
    a->pos++;
    return a->pred;
}
#endif
