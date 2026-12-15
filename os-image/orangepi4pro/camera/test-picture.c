/* Standalone regression test. No camera, Linux headers or test images needed. */
#include "picture.h"
#include <assert.h>
#include <stdio.h>

static uint16_t raw[WIDTH * HEIGHT];

static void test_frame(int w, int h, bool mirror, bool upside_down)
{
    struct picture p = {.width = w, .height = h, .mirror = mirror, .upside_down = upside_down};
    assert(prepare(&p) == 0);
    convert(&p, raw);

    /* Top left to bottom right, in sensor order: red, white, black, blue. */
    const int luma[] = {77, 255, 0, 29};
    const int blue[] = {85, 128, 128, 255};
    const int red[] = {255, 128, 128, 107};
    for (int i = 0; i < 4; i++) {
        int quadrant = i ^ (mirror ? 1 : 0) ^ (upside_down ? 3 : 0);
        int y = (i & 2) ? h - 1 : 0;
        int x = (i & 1) ? w - 1 : 0;
        int colour = y/2 * (w/2) + x/2;
        assert(p.yuv[y*w + x] == luma[quadrant]);
        assert(p.yuv[w*h + colour] == blue[quadrant]);
        assert(p.yuv[w*h*5/4 + colour] == red[quadrant]);
    }
    release(&p);
}

int main(void)
{
    for (int y = 0; y < HEIGHT; y += 2)
        for (int x = 0; x < WIDTH; x += 2) {
            uint16_t *s = raw + y*WIDTH + x;
            s[0] = x >= WIDTH/2 ? 1023 : 16;
            s[1] = s[WIDTH] = x >= WIDTH/2 && y < HEIGHT/2 ? 1023 : 16;
            s[WIDTH+1] = y < HEIGHT/2 ? 1023 : 16;
        }
    test_frame(320, 240, false, false);
    test_frame(704, 528, true, false);
    test_frame(704, 528, false, true);
    test_frame(704, 528, true, true);

    struct picture p = {.width = 320, .height = 240};
    assert(prepare(&p) == 0);
    for (int i = 0; i < WIDTH*HEIGHT; i++)
        raw[i] = 191;
    meter(&p, raw);
    assert(p.exposure == 236*16 && p.gain == 16);
    for (int i = 0; i < WIDTH*HEIGHT; i++)
        raw[i] = 16;
    for (int i = 0; i < 24; i++)
        meter(&p, raw);
    assert(p.exposure == (984 - 4)*16 && p.gain == 192);
    for (int i = 0; i < WIDTH*HEIGHT; i++)
        raw[i] = 1023;
    for (int i = 0; i < 24; i++)
        meter(&p, raw);
    assert(p.exposure == 16 && p.gain == 16);
    release(&p);
    puts("OK: frame layout, range, colour, flips and exposure");
}
