# OV5647 on the Orange Pi 4 Pro

Use a single OV5647 ribbon camera in **CAM1** with Orange Pi's Debian
1.1.0 image and kernel `6.6.98-sun60iw2`. For a new card, add `--ov5647`
to [the image build](../README.md#build-it). The default build leaves VIN
alone. The vendor's camera selection applies to all its camera slots, so
this configuration reserves the ribbon interface for this sensor. USB
webcams still use the console's regular USB path.

## On a card already running the console

The camera files can be installed without replacing the card. On the build
machine, run the following from the root of the repository. Set `BASE` to
the downloaded Orange Pi archive and `BOARD` to the board's SSH destination.
Check the first line of `compatible` before copying anything. Other consoles
can share the same host name.

```sh
ssh "$BOARD" 'tr "\000" "\n" </proc/device-tree/compatible | head -1; uname -r'
# xunlong,orangepi-4-pro
# 6.6.98-sun60iw2
os-image/orangepi4pro/build.sh --parts --ov5647 --base="$BASE"
work=$(ssh "$BOARD" 'mktemp -d /tmp/console-camera.XXXXXXXX')
COPYFILE_DISABLE=1 tar -C os-image -cf - orangepi4pro/camera parts/ov5647-sun60iw2 |
    ssh "$BOARD" "tar -C '$work' -xf -"
ssh "$BOARD" "set -e; cd '$work'; mkdir build; cd build
    sh ../orangepi4pro/camera/build.sh ../parts/ov5647-sun60iw2
    sudo sh ../orangepi4pro/camera/install.sh
    sudo systemctl daemon-reload"
```

Reboot when the console is idle. The build uses a temporary copy of the
board's kernel headers in `/tmp`. It leaves the kernel, device tree and
bootloader in place. A kernel change needs a matching driver build.

## Check it

In the menu's camera settings, the ribbon camera should appear as
**Pi camera (OV5647)**. Automatic selects a USB webcam first when one is
present. Select the ribbon camera explicitly to use it in that case.
In Punch Quarry, hold both hands up by your head for a moment and hit PLAY.

From an SSH shell on the board, use the same private tools as the console.

```sh
systemctl status console-camera.service --no-pager
export PATH=/usr/local/lib/console/camera:$PATH
rpicam-hello --list-cameras
python3 ~/console/camera.py list
grep -E '\[tracker\]|\[quarry\]' ~/console/console.log | tail
```

The sensor should report chip ID `0x5647` on I²C bus 8 at address `0x36`.
VIN expects the shifted address `0x6c`. Its probes for other sockets can
report missing devices, including I²C11. Look for the chip ID, the CAM1
entry and a first picture in the game log. The helper finds the sensor
and video device by name, so a webcam may take `/dev/video0`.

To disable the camera integration, move
`/etc/systemd/system/console.service.d/ov5647.conf` out of that directory
and reboot. This removes the console's request for the camera service and
the private search path. The driver and helper remain on disk.

## Implementation and tests

- [The OV5647 driver](https://github.com/robotics-lab-1904/linux-orangepi/blob/4590a2f8f1905931e6ca943d124d9f773df7cb52/bsp/drivers/vin/modules/sensor/ov5647.c)
  and [Orange Pi's VIN headers](https://github.com/orangepi-xunlong/linux-orangepi/tree/8a9be72c9006a87f786736b3aa4e2dfd971c1429/bsp/drivers/vin)
  are pinned in the parent build script and verified against
  `sources.sha256`. The patch binds the sensor only on bus 8, keeps the
  full binned 1280×960 picture, and gives exposure and gain writable
  controls in sixteenths of a line and sixteenths of unity gain.
- The stock ISP gave white frames or stalled on subsequent opens. The
  helper reads the raw 10-bit Bayer stream, adjusts shutter, gain and
  white balance, then supplies full-range planar YUV420. Only the console
  service and its children get the two private command names. They support
  the calls made by the preview and tracker. Frames go directly to the
  requesting process.
- On 14 Dec 2026, the menu preview ran at 320×240 at about 5 fps, and the
  704×528 tracker input at about 31 fps. All 18 consecutive opens succeeded,
  including a check that another reader gets a busy error. On the existing
  card, after a reboot, Punch Quarry started from the TV menu and received
  its first picture in 2.8 seconds.

To check the image processing on a Mac or Linux machine without a camera,
run this from the repository root.

```sh
mkdir -p .build/ov5647
cc -std=c11 -O2 -Wall -Wextra -Werror -fsanitize=address,undefined \
    os-image/orangepi4pro/camera/picture.c os-image/orangepi4pro/camera/test-picture.c \
    -lm -o .build/ov5647/test-picture
.build/ov5647/test-picture
python3 menu/pi/dev/test_camera.py
```
