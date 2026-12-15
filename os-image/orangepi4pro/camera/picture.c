/* The Allwinner ISP has no tuning for this sensor. Read the Bayer pixels
 * directly, adjust the shutter and gain on the sensor, then produce the
 * full-range, tightly packed YUV420 expected from a ribbon camera. */
#include "picture.h"
#include <math.h>
#include <stdlib.h>

static double clamp(double n, double low, double high)
{
    return n < low ? low : n > high ? high : n;
}

/* Black level in the 10-bit stream, measured with a short exposure. */
enum { BLACK = 16 };

static uint8_t srgb(double linear)
{
    linear = clamp(linear, 0, 1);
    double value = linear <= 0.0031308 ? 12.92 * linear : 1.055 * pow(linear, 1./2.4) - 0.055;
    return (uint8_t)(255 * value + 0.5);
}

static void curves(struct picture *p)
{
    for (int i = 0; i < 1024; i++) {
        double value = (i - BLACK) / (1023. - BLACK);
        p->r[i] = srgb(value * p->red);
        p->g[i] = srgb(value);
        p->b[i] = srgb(value * p->blue);
    }
}

/* Map pixel centres once, including both colour planes and the flips. */
static void axis(struct sample *map, int src, int dest, bool reverse)
{
    for (int i = 0; i < dest; i++) {
        double pos = clamp((i + 0.5) * src / dest - 0.5, 0, src - 1);
        int lo = (int)pos;
        map[reverse ? dest - 1 - i : i] = (struct sample) {
            lo, lo < src - 1 ? lo + 1 : lo, (int)((pos - lo) * 256 + 0.5)
        };
    }
}

int prepare(struct picture *p)
{
    p->exposure = 236 * 16;
    p->gain = 16;
    p->red = 1.6;
    p->blue = 1.35;
    curves(p);
    int w = p->width, h = p->height;
    p->x = malloc(w * 3/2 * sizeof(*p->x));
    p->y = malloc(h * 3/2 * sizeof(*p->y));
    p->small = malloc(WIDTH/2 * HEIGHT/2 * 3/2);
    p->yuv = malloc(w * h * 3/2);
    if (!p->x || !p->y || !p->small || !p->yuv)
        return -1;
    bool reverse = p->mirror != p->upside_down;
    axis(p->x, WIDTH/2, w, reverse);
    axis(p->y, HEIGHT/2, h, p->upside_down);
    axis(p->x + w, WIDTH/4, w/2, reverse);
    axis(p->y + h, HEIGHT/4, h/2, p->upside_down);
    return 0;
}

void release(struct picture *p)
{
    free(p->x);
    free(p->y);
    free(p->small);
    free(p->yuv);
}

void meter(struct picture *p, const uint16_t *raw)
{
    /* Sample the middle three quarters. Limit the weight of bright windows
     * and keep clipped pixels out of the grey-world colour estimate. */
    int count = 0, light = 0, red = 0, green = 0, blue = 0;
    for (int y = HEIGHT/8; y < 7*HEIGHT/8; y += 16) {
        for (int x = WIDTH/8; x < 7*WIDTH/8; x += 16) {
            const uint16_t *s = raw + y * WIDTH + x;
            int b = s[0], g = (s[1] + s[WIDTH])/2, r = s[WIDTH+1];
            light += clamp(g - BLACK, 0, 600);
            count++;
            if (r > 24 && g > 24 && b > 24 && r < 950 && g < 950 && b < 950) {
                red += r - BLACK;
                green += g - BLACK;
                blue += b - BLACK;
            }
        }
    }
    if (green > count * 8) {
        p->red += 0.15 * (clamp((double)green / red, 1, 2.6) - p->red);
        p->blue += 0.15 * (clamp((double)green / blue, 1, 2.6) - p->blue);
        curves(p);
    }

    /* Both controls are in sixteenths. Aim for an 8 ms or shorter
     * exposure for fast hands. Allow more time once gain reaches 6x. */
    double ratio = 175. * count / (light + 1);
    if (ratio < 0.91 || ratio > 1.10) {
        double product = p->exposure * p->gain * clamp(ratio, 0.4, 2.5);
        int gain = (int)clamp(product / (236 * 16) + 0.5, 16, 96);
        p->exposure = (int)clamp(product / gain + 0.5, 16, (984 - 4) * 16);
        p->gain = (int)clamp(product / p->exposure + 0.5, 16, 192);
    }
}

static void scale_plane(const uint8_t *src, int stride, uint8_t *out, int w, int h,
                        const struct sample *xs, const struct sample *ys)
{
    for (int row = 0; row < h; row++) {
        struct sample y = ys[row];
        const uint8_t *top = src + stride * y.lo, *bottom = src + stride * y.hi;
        for (int col = 0; col < w; col++) {
            struct sample x = xs[col];
            int a = top[x.lo] * (256 - x.fraction) + top[x.hi] * x.fraction;
            int b = bottom[x.lo] * (256 - x.fraction) + bottom[x.hi] * x.fraction;
            *out++ = (a * (256 - y.fraction) + b * y.fraction + 32768) >> 16;
        }
    }
}

void convert(struct picture *p, const uint16_t *raw)
{
    /* Each BG/GR square gives one RGB pixel. Four of those give four
     * brightness samples and one pair of chroma samples (full-range 601). */
    enum { W = WIDTH/2, H = HEIGHT/2, N = W*H };
    uint8_t *u = p->small + N, *v = u + N/4;
    for (int y = 0; y < H; y += 2) {
        for (int x = 0; x < W; x += 2) {
            int cb = 0, cr = 0;
            for (int j = 0; j < 2; j++) {
                for (int i = 0; i < 2; i++) {
                    const uint16_t *s = raw + 2 * ((y + j) * WIDTH + x + i);
                    int r = p->r[s[WIDTH+1] & 1023];
                    int g = p->g[((s[1] & 1023) + (s[WIDTH] & 1023))/2];
                    int b = p->b[s[0] & 1023];
                    int luma = (77*r + 150*g + 29*b + 128) >> 8;
                    p->small[(y + j)*W + x + i] = luma;
                    cb += b - luma;
                    cr += r - luma;
                }
            }
            *u++ = clamp(128 + ((144*cb + 512) >> 10), 0, 255);
            *v++ = clamp(128 + ((183*cr + 512) >> 10), 0, 255);
        }
    }
    int w = p->width, h = p->height, n = w*h;
    scale_plane(p->small, W, p->yuv, w, h, p->x, p->y);
    for (int i = 0; i < 2; i++)
        scale_plane(p->small + N + i*N/4, W/2, p->yuv + n + i*n/4,
                    w/2, h/2, p->x + w, p->y + h);
}
