/* Private to the Orange Pi console. Implements the two rpicam invocations
 * made by menu/pi/camera.py and console-motion's RibbonCamera. */
#include "picture.h"

#include <errno.h>
#include <fcntl.h>
#include <glob.h>
#include <limits.h>
#include <linux/videodev2.h>
#include <poll.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/file.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <unistd.h>

enum { BUFFERS = 4, RAW_BYTES = WIDTH * HEIGHT * 2 };
static enum v4l2_buf_type type = V4L2_BUF_TYPE_VIDEO_CAPTURE_MPLANE;
static volatile sig_atomic_t stopped;

static void stop(int sig)
{
    (void)sig;
    stopped = 1;
}

/* Video numbers can move when a USB webcam is plugged in. */
static bool device(const char *pattern, const char *name, char path[PATH_MAX])
{
    glob_t paths = {0};
    bool found = false;
    if (glob(pattern, 0, NULL, &paths) == 0) {
        for (size_t i = 0; i < paths.gl_pathc; i++) {
            char *dir = paths.gl_pathv[i], file[PATH_MAX], value[64];
            snprintf(file, sizeof(file), "%s/name", dir);
            FILE *f = fopen(file, "r");
            if (!f)
                continue;
            bool match = fscanf(f, "%63s", value) == 1 && strcmp(value, name) == 0;
            fclose(f);
            if (match) {
                snprintf(path, PATH_MAX, "/dev%s", strrchr(dir, '/'));
                found = access(path, F_OK) == 0;
                break;
            }
        }
    }
    globfree(&paths);
    return found;
}

static int control(int sensor, int id, int value)
{
    struct v4l2_control c = {.id = id, .value = value};
    return ioctl(sensor, VIDIOC_S_CTRL, &c);
}

static int send_frame(struct picture *p)
{
    size_t left = p->width * p->height * 3/2;
    uint8_t *data = p->yuv;
    while (left && !stopped) {
        ssize_t n = write(STDOUT_FILENO, data, left);
        if (n < 0)
            return -1;
        left -= n;
        data += n;
    }
    return 0;
}

static struct v4l2_buffer buffer(unsigned i, struct v4l2_plane *plane)
{
    *plane = (struct v4l2_plane){0};
    return (struct v4l2_buffer){.type = type, .index = i, .memory = V4L2_MEMORY_MMAP,
                                .length = 1, .m.planes = plane};
}

static int stream(int fd, int sensor, struct picture *p, int fps)
{
    int input = 0, result = -1;
    struct v4l2_streamparm parm = {.type = type, .parm.capture = {
        .timeperframe = {1, FRAME_RATE}, .capturemode = 2}};
    struct v4l2_format format = {.type = type, .fmt.pix_mp = {
        .width = WIDTH, .height = HEIGHT, .field = V4L2_FIELD_NONE,
        .pixelformat = V4L2_PIX_FMT_SBGGR10}};
    struct v4l2_requestbuffers req = {.type = type, .memory = V4L2_MEMORY_MMAP, .count = BUFFERS};
    struct { void *data; size_t length; } buffers[BUFFERS] = {0};

    if (ioctl(fd, VIDIOC_S_INPUT, &input) < 0 || ioctl(fd, VIDIOC_S_PARM, &parm) < 0 ||
        ioctl(fd, VIDIOC_S_FMT, &format) < 0 || ioctl(fd, VIDIOC_REQBUFS, &req) < 0 ||
        ioctl(fd, VIDIOC_G_FMT, &format) < 0)
        return -1;
    struct v4l2_pix_format_mplane *f = &format.fmt.pix_mp;
    if (f->width != WIDTH || f->height != HEIGHT || f->pixelformat != V4L2_PIX_FMT_SBGGR10 ||
        f->num_planes != 1 || (f->plane_fmt[0].bytesperline && f->plane_fmt[0].bytesperline != WIDTH*2) ||
        req.count < 2 || req.count > BUFFERS) {
        fprintf(stderr, "Unexpected VIN format %ux%u %08x, planes %u, stride %u, buffers %u\n",
                f->width, f->height, f->pixelformat, f->num_planes, f->plane_fmt[0].bytesperline, req.count);
        errno = EINVAL;
        return -1;
    }
    for (unsigned i = 0; i < req.count; i++) {
        struct v4l2_plane plane;
        struct v4l2_buffer b = buffer(i, &plane);
        if (ioctl(fd, VIDIOC_QUERYBUF, &b) < 0)
            goto done;
        if (plane.length < RAW_BYTES) {
            errno = EOVERFLOW;
            goto done;
        }
        void *data = mmap(NULL, plane.length, PROT_READ | PROT_WRITE,
                          MAP_SHARED, fd, plane.m.mem_offset);
        if (data == MAP_FAILED)
            goto done;
        buffers[i].data = data;
        buffers[i].length = plane.length;
        if (ioctl(fd, VIDIOC_QBUF, &b) < 0)
            goto done;
    }
    if (ioctl(fd, VIDIOC_STREAMON, &type) < 0)
        goto done;

    /* Always drain the sensor at 30 fps, even for the 5 fps preview. */
    unsigned sequence = 0;
    int phase = FRAME_RATE - fps;
    while (!stopped) {
        struct pollfd event = {.fd = fd, .events = POLLIN};
        int ready = poll(&event, 1, 2000);
        if (ready <= 0) {
            if (!ready)
                errno = ETIMEDOUT;
            break;
        }
        struct v4l2_plane plane;
        struct v4l2_buffer b = buffer(0, &plane);
        if (ioctl(fd, VIDIOC_DQBUF, &b) < 0) {
            if (errno == EAGAIN)
                continue;
            break;
        }
        if (b.index >= req.count || plane.data_offset > buffers[b.index].length - RAW_BYTES ||
            (plane.bytesused && plane.bytesused < RAW_BYTES + plane.data_offset) ||
            (b.flags & V4L2_BUF_FLAG_ERROR)) {
            errno = EIO;
            break;
        }
        /* The VIN mmap is uncached on this board. Copy sequentially before
         * sampling neighbouring rows, then release the DMA buffer at once. */
        static uint16_t raw[WIDTH * HEIGHT];
        phase += fps;
        if (phase >= FRAME_RATE || sequence % 6 == 0)
            memcpy(raw, (uint8_t *)buffers[b.index].data + plane.data_offset, RAW_BYTES);
        if (ioctl(fd, VIDIOC_QBUF, &b) < 0)
            break;
        /* Leave several frames for the sensor to act on each change. */
        if (sequence++ % 6 == 0) {
            meter(p, raw);
            if (control(sensor, V4L2_CID_EXPOSURE, p->exposure) < 0 ||
                control(sensor, V4L2_CID_GAIN, p->gain) < 0)
                break;
        }
        if (phase >= FRAME_RATE) {
            phase -= FRAME_RATE;
            convert(p, raw);
            if (send_frame(p) < 0)
                break;
        }
    }
    result = stopped || errno == EPIPE ? 0 : -1;
    int error = errno;
    ioctl(fd, VIDIOC_STREAMOFF, &type);
    errno = error;
done:
    error = errno;
    for (int i = 0; i < BUFFERS; i++)
        if (buffers[i].data)
            munmap(buffers[i].data, buffers[i].length);
    errno = error;
    return result;
}

static int number(const char *s, int limit)
{
    char *end;
    long n = strtol(s, &end, 10);
    return (*end || n < 1 || n > limit) ? 0 : (int)n;
}

static int options(int argc, char **argv, struct picture *p)
{
    int fps = FRAME_RATE;
    for (int i = 1; i < argc; i++) {
        const char *key = argv[i];
        if (!strcmp(key, "--nopreview") || !strcmp(key, "--flush"))
            continue;
        if (!strcmp(key, "--hflip")) {
            p->mirror = true;
            continue;
        }
        if (++i >= argc)
            return 0;
        const char *value = argv[i];
        if (!strcmp(key, "--width"))
            p->width = number(value, 4096);
        else if (!strcmp(key, "--height"))
            p->height = number(value, 3072);
        else if (!strcmp(key, "--framerate"))
            fps = number(value, FRAME_RATE);
        else if (!strcmp(key, "--rotation") && (!strcmp(value, "0") || !strcmp(value, "180")))
            p->upside_down = !strcmp(value, "180");
        else if (!((!strcmp(key, "--codec") && !strcmp(value, "yuv420")) ||
                   (!strcmp(key, "--output") && !strcmp(value, "-")) ||
                   (!strcmp(key, "--timeout") && !strcmp(value, "0")) ||
                   (!strcmp(key, "--mode") && !strcmp(value, "1296:972")) ||
                   (!strcmp(key, "--exposure") && !strcmp(value, "sport"))))
            return 0;
    }
    return p->width > 0 && p->height > 0 && !(p->width % 2 || p->height % 2) ? fps : 0;
}

int main(int argc, char **argv)
{
    char video[PATH_MAX], subdev[PATH_MAX];
    bool connected = device("/sys/bus/i2c/devices/8-0036/video4linux/v4l-subdev*", "ov5647", subdev) &&
                     device("/sys/class/video4linux/video*", "vin_video0", video);
    if (argc == 2 && !strcmp(argv[1], "--list-cameras")) {
        if (connected)
            printf("0 : OV5647 [%dx%d] (CAM1 %s)\n", WIDTH, HEIGHT, video);
        return 0;
    }
    struct picture p = {0};
    int fps = options(argc, argv, &p);
    if (!fps) {
        fprintf(stderr, "ERROR: invalid Orange Pi camera arguments\n");
        return 2;
    }
    if (!connected) {
        fprintf(stderr, "ERROR: no cameras available on CAM1\n");
        return 1;
    }
    struct sigaction action = {.sa_handler = stop};
    sigemptyset(&action.sa_mask);
    sigaction(SIGINT, &action, NULL);
    sigaction(SIGTERM, &action, NULL);
    signal(SIGPIPE, SIG_IGN);

    int result = -1;
    int fd = open(video, O_RDWR | O_NONBLOCK | O_CLOEXEC);
    int sensor = open(subdev, O_RDWR | O_CLOEXEC);
    if (fd >= 0 && sensor >= 0 && flock(fd, LOCK_EX | LOCK_NB) == 0 && prepare(&p) >= 0)
        result = stream(fd, sensor, &p, fps);
    if (result < 0 && !stopped) {
        const char *problem = errno == EBUSY || errno == EAGAIN ? "failed to acquire camera" :
                              errno == ETIMEDOUT ? "frontend has timed out" : "OV5647 capture";
        fprintf(stderr, "ERROR: %s: %s\n", problem, strerror(errno));
    }
    release(&p);
    if (sensor >= 0)
        close(sensor);
    if (fd >= 0)
        close(fd);
    return result < 0 && !stopped;
}
