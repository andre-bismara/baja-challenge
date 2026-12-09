#include <stdint.h>
#define RDP_FB0 0x00300000u
#define RDP_FB1 0x00360000u
void rdp_begin(void);
uint32_t rdp_end(void (*idle)(void));   /* draws the frame and returns the finished buffer */
void rdp_image(const void *img);
