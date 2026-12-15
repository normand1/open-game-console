/* An OV5647 in the 4 Pro's CAM1 socket, read as unpacked BG10. */
#pragma once

#include <stdbool.h>
#include <stdint.h>


enum { WIDTH = 1280, HEIGHT = 960, FRAME_RATE = 30 };
struct sample {
    int lo, hi, fraction;
};
struct picture {
    int width, height;
    bool mirror, upside_down;
    int exposure, gain;
    double red, blue;
    uint8_t r[1024], g[1024], b[1024];
    struct sample *x, *y;
    uint8_t *small, *yuv;
};

int prepare(struct picture *p);
void meter(struct picture *p, const uint16_t *raw);
void convert(struct picture *p, const uint16_t *raw);
void release(struct picture *p);
