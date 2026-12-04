/* BAJA CHALLENGE - platform interface shared by the desktop test, PlayStation and Android builds. */
#ifndef PLATFORM_H
#define PLATFORM_H

#if defined(HD) || defined(DC_PVR) || defined(PS2_GS)
#define HIDETAIL 1        /* dense meshes, split road, longer view */
#endif
#ifdef HD
/* Android (since 1.3.0): 16:9 view (427x240 logical, 3 device pixels per logical pixel). */
#define SCREEN_W 427
#define SCREEN_H 240
#define PIXEL_K  3        /* gfx_poly() receives vertices in 1/PIXEL_K of a logical pixel */
#elif defined(DC_PVR) || defined(PS2_GS)   /* PS2: same grid, scaled to 640x448 */
#define SCREEN_W 320      /* Dreamcast on the PowerVR chip: 640x480, vertices in half pixels */
#define SCREEN_H 240
#define PIXEL_K  2
#else
#define SCREEN_W 320      /* PS1, N64: 4:3 */
#define SCREEN_H 240
#define PIXEL_K  1
#endif
enum {
    BTN_LEFT = 1, BTN_RIGHT = 2, BTN_UP = 4, BTN_DOWN = 8,
    BTN_ACCEL = 16, BTN_BRAKE = 32, BTN_BOOST = 64,
    BTN_START = 128, BTN_BACK = 256, BTN_CAM = 512
};

typedef struct { int x, y; } Point;

/* Drawing happens in submission order (painter's algorithm). */
void gfx_poly(const Point *p, int n, int r, int g, int b); /* convex, already on screen, in 1/PIXEL_K px */
void gfx_rect(int x, int y, int w, int h, int r, int g, int b);

/* Engine recording: rate is the playback speed (256 = as recorded). */
void snd_engine(int rate, int boosting, int on);
void snd_beep(int high);
void snd_drum(int kind); /* 1 bass drum, 2 snare, 3 gravel */
void snd_hit(void);
/* Options of the pause menu: stereo 0/1, volumes 0..10. */
void snd_options(int stereo, int sfx, int music);
/* Where the next effect comes from: -256 (left) .. 256 (right). */
void snd_pan(int pan);
/* Music: 0 = menu, 1..3 = race track of each scenery, -1 = paused.
   Called every frame; the platform only acts when the value changes. */
void snd_track(int track);

#if defined(__MIPSEL__) && !defined(PS2_GS)   /* the PS2 compiler defines __MIPSEL__ too */
#define PS1_HW 1
#endif
#if defined(PS2_GS) || defined(DC_PVR) || defined(N64_TEX) || defined(PS1_HW)
#define SKY_IMAGE 1
#ifdef PS1_HW
typedef int TexT;          /* the PS1 has no FPU */
#else
typedef float TexT;
#endif
/* Draws the PC sky panorama of a track above the horizon (logical pixels); shift = scroll, pano = full turn.
   Returns 0 when the image is not available, and the caller draws the gradient sky. */
int gfx_sky(int track, int shift, int pano, int horizon);
/* Textured road polygon: n corners of {x, y (as in gfx_poly), u, v (256 = one tile)}. */
void gfx_road(const TexT (*p)[4], int n, int track);
#endif
#if defined(DC_PVR) || defined(PS2_GS) || defined(N64_TEX) || defined(PS1_INTRO)
#define INTRO_VIDEO 1       /* 10 s intro recorded from the PC game; music track 6 is its sound */
void gfx_intro(int frame);  /* frame 0..99 (10 a second), 16:9 in the middle of the screen */
#endif
void game_init(void);
void game_update(int buttons); /* fixed 30 Hz step */
void game_render(void);

#endif
