"""Cutest Kitten Picture Showdown - entry program.

Draws one big, soft, endearing kitten sitting in a cardboard box, its
front paws draped over the edge, a ball of yarn beside it with a loose
strand running up to its paw. Warm cream and peach palette, gentle light.

Pure standard library, fully deterministic (fixed constants only, no
randomness, no time, no network). Writes the picture to
$MAKEFUN_OUTPUT_DIR/entry.png (default /output).
"""

import math
import os
import struct
import zlib

SS = 2                      # supersampling factor
SIZE = 1024                 # final image size in pixels
W = SIZE * SS
H = SIZE * SS

buf = bytearray(W * H * 3)  # supersampled RGB buffer

# ---------------------------------------------------------------- palette
CREAM = (246, 226, 198)     # kitten fur
CREAM_LIGHT = (251, 235, 210)
FUR_DARK = (223, 178, 130)  # fur shading / stripes
FUR_LINE = (214, 178, 140)
TABBY = (223, 162, 102)
INNER_EAR = (242, 160, 168)
NOSE = (232, 122, 138)
MOUTH = (156, 90, 68)
IRIS = (232, 154, 46)
IRIS_LIGHT = (244, 178, 80)
RIM = (122, 74, 34)
PUPIL = (36, 22, 16)
BLUSH = (242, 160, 160)
WHISKER = (255, 248, 236)
KRAFT = (220, 169, 104)     # cardboard box
KRAFT_DARK = (201, 143, 78)
KRAFT_EDGE = (190, 130, 66)
INTERIOR = (168, 122, 68)
FLAP = (201, 154, 94)
YARN = (226, 96, 79)
YARN_DARK = (178, 58, 46)
HEART = (232, 122, 138)
BG_TOP = (251, 227, 200)
BG_BOTTOM = (243, 195, 154)
FLOOR = (239, 185, 138)
SHADOW = (185, 126, 78)
BEAM = (255, 244, 214)
WHITE = (255, 255, 255)


# ------------------------------------------------------- low level helpers
def _fill_row_ss(y, x0, x1, color):
    """Fill one supersampled row segment with an opaque colour."""
    x0 = max(0, int(x0))
    x1 = min(W, int(x1) + 1)
    if x1 <= x0 or y < 0 or y >= H:
        return
    i = (y * W + x0) * 3
    n = x1 - x0
    buf[i:i + n * 3] = bytes(color) * n


def _blend_row_ss(y, x0, x1, color, a):
    """Blend one supersampled row segment with a colour at alpha a."""
    x0 = max(0, int(x0))
    x1 = min(W, int(x1) + 1)
    if x1 <= x0 or y < 0 or y >= H or a <= 0.0:
        return
    ia = 1.0 - a
    r, g, b = color
    i = (y * W + x0) * 3
    for _ in range(x1 - x0):
        buf[i] = int(r * a + buf[i] * ia + 0.5)
        buf[i + 1] = int(g * a + buf[i + 1] * ia + 0.5)
        buf[i + 2] = int(b * a + buf[i + 2] * ia + 0.5)
        i += 3


def _blend_px_ss(x, y, color, a):
    if 0 <= x < W and 0 <= y < H and a > 0.0:
        i = (y * W + x) * 3
        if a >= 1.0:
            buf[i] = color[0]
            buf[i + 1] = color[1]
            buf[i + 2] = color[2]
        else:
            ia = 1.0 - a
            buf[i] = int(color[0] * a + buf[i] * ia + 0.5)
            buf[i + 1] = int(color[1] * a + buf[i + 1] * ia + 0.5)
            buf[i + 2] = int(color[2] * a + buf[i + 2] * ia + 0.5)


# ------------------------------------------------------- shape primitives
# All coordinates below are in final-image (1024) space; they are scaled
# by SS internally so the design reads at the size the judge sees.


def fill_rect(x0, y0, x1, y1, color):
    for yy in range(int(y0 * SS), int(y1 * SS)):
        _fill_row_ss(yy, int(x0 * SS), int(x1 * SS), color)


def fill_rect_alpha(x0, y0, x1, y1, color, a):
    for yy in range(int(y0 * SS), int(y1 * SS)):
        _blend_row_ss(yy, int(x0 * SS), int(x1 * SS), color, a)


def fill_ellipse(cx, cy, rx, ry, color, alpha=1.0):
    cx *= SS
    cy *= SS
    rx *= SS
    ry *= SS
    y0 = max(0, int(cy - ry))
    y1 = min(H - 1, int(cy + ry))
    for yy in range(y0, y1 + 1):
        t = (yy - cy) / ry
        dx = rx * math.sqrt(max(0.0, 1.0 - t * t))
        if alpha >= 1.0:
            _fill_row_ss(yy, int(cx - dx), int(cx + dx), color)
        else:
            _blend_row_ss(yy, int(cx - dx), int(cx + dx), color, alpha)


def disc(cx, cy, r, color, alpha=1.0):
    fill_ellipse(cx, cy, r, r, color, alpha)


def soft_ellipse(cx, cy, rx, ry, color, amax):
    """Ellipse whose alpha fades smoothly to zero at the rim."""
    cx *= SS
    cy *= SS
    rx *= SS
    ry *= SS
    y0 = max(0, int(cy - ry))
    y1 = min(H - 1, int(cy + ry))
    x0 = max(0, int(cx - rx))
    x1 = min(W - 1, int(cx + rx))
    for yy in range(y0, y1 + 1):
        dy = (yy - cy) / ry
        for xx in range(x0, x1 + 1):
            dx = (xx - cx) / rx
            d = dx * dx + dy * dy
            if d < 1.0:
                _blend_px_ss(xx, yy, color, amax * (1.0 - d))


def fill_poly(pts, color, alpha=1.0):
    sp = [(x * SS, y * SS) for x, y in pts]
    ys = [p[1] for p in sp]
    y0 = max(0, int(min(ys)))
    y1 = min(H - 1, int(max(ys)))
    n = len(sp)
    for yy in range(y0, y1 + 1):
        xs = []
        for i in range(n):
            x0, y0p = sp[i]
            x1, y1p = sp[(i + 1) % n]
            if (y0p <= yy < y1p) or (y1p <= yy < y0p):
                xs.append(x0 + (yy - y0p) * (x1 - x0) / (y1p - y0p))
        xs.sort()
        for k in range(0, len(xs) - 1, 2):
            if alpha >= 1.0:
                _fill_row_ss(yy, int(xs[k]), int(xs[k + 1]), color)
            else:
                _blend_row_ss(yy, int(xs[k]), int(xs[k + 1]), color, alpha)


def line(x0, y0, x1, y1, color, width=2.0, alpha=1.0):
    dx = x1 - x0
    dy = y1 - y0
    steps = int(max(abs(dx), abs(dy)) * 2) + 1
    for s in range(steps + 1):
        t = s / steps
        disc(x0 + dx * t, y0 + dy * t, width / 2.0, color, alpha)


def polyline(pts, color, width=2.0, alpha=1.0):
    for i in range(len(pts) - 1):
        line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1],
             color, width, alpha)


def arc(cx, cy, r, a0, a1, color, width=4.0, alpha=1.0, steps=12):
    pts = []
    for k in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * k / steps)
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    polyline(pts, color, width, alpha)


# ------------------------------------------------------------------- scene
def draw_background():
    for yy in range(H):
        t = yy / (H - 1)
        c = (int(BG_TOP[0] + (BG_BOTTOM[0] - BG_TOP[0]) * t + 0.5),
             int(BG_TOP[1] + (BG_BOTTOM[1] - BG_TOP[1]) * t + 0.5),
             int(BG_TOP[2] + (BG_BOTTOM[2] - BG_TOP[2]) * t + 0.5))
        _fill_row_ss(yy, 0, W, c)
    # soft bokeh dots, kept away from the kitten
    for cx, cy, r in ((130, 170, 60), (895, 140, 48), (105, 720, 40),
                      (915, 600, 36), (300, 110, 30), (740, 105, 26)):
        soft_ellipse(cx, cy, r, r, (255, 242, 214), 0.22)
    # floor band
    fill_rect(0, 860, SIZE, SIZE, FLOOR)


def draw_box():
    # dark interior visible behind the kitten's neck
    fill_rect(180, 596, 844, 664, INTERIOR)
    # open flaps peeking out at the sides
    fill_poly([(180, 664), (196, 600), (330, 566), (352, 640)], FLAP)
    fill_poly([(844, 664), (828, 600), (694, 566), (672, 640)], FLAP)
    # front face
    fill_rect(180, 660, 844, SIZE, KRAFT)
    fill_rect(180, 660, 844, 670, KRAFT_DARK)
    # fold lines and side shading
    fill_rect_alpha(318, 672, 322, SIZE, KRAFT_EDGE, 0.5)
    fill_rect_alpha(702, 672, 706, SIZE, KRAFT_EDGE, 0.5)
    fill_rect_alpha(180, 660, 208, SIZE, KRAFT_EDGE, 0.12)
    fill_rect_alpha(816, 660, 844, SIZE, KRAFT_EDGE, 0.18)


def eye(cx, cy):
    disc(cx, cy, 56, RIM)
    disc(cx, cy, 50, IRIS)
    disc(cx - 8, cy - 10, 38, IRIS_LIGHT, 0.55)
    disc(cx, cy, 21, PUPIL)
    disc(cx - 17, cy - 19, 12, WHITE)
    disc(cx + 15, cy + 16, 5, WHITE, 0.85)
    # gentle upper lid line so the gaze looks soft, not staring
    arc(cx, cy, 52, 205, 335, (176, 120, 70), 5.0, 0.8)


def ear_left():
    fill_poly([(352, 338), (486, 306), (372, 128)], CREAM)
    fill_poly([(382, 300), (452, 286), (390, 180)], INNER_EAR)


def ear_right():
    fill_poly([(672, 338), (538, 306), (652, 128)], CREAM)
    fill_poly([(642, 300), (572, 286), (634, 180)], INNER_EAR)


def draw_kitten():
    ear_left()
    ear_right()
    # head and cheek fluff
    fill_ellipse(512, 470, 235, 215, CREAM)
    disc(332, 578, 58, CREAM)
    disc(692, 578, 58, CREAM)
    # forehead tabby stripes
    for sx in (468, 512, 556):
        polyline([(sx - 4, 292), (sx, 312), (sx + 3, 326)],
                 TABBY, 9.0, 0.5)
    polyline([(430, 308), (436, 330)], TABBY, 7.0, 0.45)
    polyline([(594, 308), (588, 330)], TABBY, 7.0, 0.45)
    # blush
    soft_ellipse(388, 548, 46, 28, BLUSH, 0.5)
    soft_ellipse(636, 548, 46, 28, BLUSH, 0.5)
    # eyes
    eye(415, 455)
    eye(609, 455)
    # eyelashes
    line(372, 412, 358, 396, (120, 80, 50), 3.0, 0.8)
    line(398, 402, 390, 384, (120, 80, 50), 3.0, 0.8)
    line(652, 412, 666, 396, (120, 80, 50), 3.0, 0.8)
    line(626, 402, 634, 384, (120, 80, 50), 3.0, 0.8)
    # nose and mouth
    fill_poly([(492, 536), (532, 536), (512, 560)], NOSE)
    disc(512, 556, 8, NOSE)
    polyline([(512, 564), (500, 578), (488, 576)], MOUTH, 4.0, 1.0)
    polyline([(512, 564), (524, 578), (536, 576)], MOUTH, 4.0, 1.0)
    # whiskers
    for pts in ([(452, 535), (415, 522), (378, 510)],
                [(452, 556), (410, 556), (372, 556)],
                [(454, 576), (418, 590), (384, 600)]):
        polyline(pts, WHISKER, 3.0, 0.9)
    for pts in ([(572, 535), (609, 522), (646, 510)],
                [(572, 556), (614, 556), (652, 556)],
                [(570, 576), (606, 590), (640, 600)]):
        polyline(pts, WHISKER, 3.0, 0.9)
    # neck fluff leaning over the box edge
    fill_ellipse(512, 668, 130, 52, CREAM)


def draw_paws():
    for cx in (398, 626):
        soft_ellipse(cx, 712, 70, 16, SHADOW, 0.18)
        fill_ellipse(cx, 672, 64, 44, CREAM)
        fill_ellipse(cx, 684, 52, 26, CREAM_LIGHT, 0.6)
        line(cx - 20, 690, cx - 20, 706, FUR_LINE, 3.0, 0.9)
        line(cx + 20, 690, cx + 20, 706, FUR_LINE, 3.0, 0.9)
        for bx in (cx - 20, cx, cx + 20):
            disc(bx, 702, 7, INNER_EAR)


def draw_yarn():
    # loose strand sagging up to the kitten's right paw
    polyline([(862, 884), (820, 838), (770, 790), (715, 745), (675, 712),
              (650, 700)], YARN, 4.0, 0.85)
    soft_ellipse(905, 972, 62, 14, SHADOW, 0.35)
    disc(905, 915, 55, YARN)
    # wound-yarn arcs, concentric with the ball
    arc(905, 915, 38, 30, 150, YARN_DARK, 4.0, 0.7)
    arc(905, 915, 46, 190, 330, YARN_DARK, 4.0, 0.7)
    arc(905, 915, 28, 110, 260, YARN_DARK, 4.0, 0.6)
    disc(888, 896, 12, WHITE, 0.35)


def draw_heart():
    disc(494, 838, 26, HEART)
    disc(530, 838, 26, HEART)
    fill_poly([(470, 846), (554, 846), (512, 892)], HEART)
    disc(500, 828, 7, WHITE, 0.7)


def fur_strokes():
    """Short deterministic strokes around the head rim for fluffy fur."""
    for i in range(420):
        h = ((i * 1103515245 + 12345) >> 16) & 0x7FFF
        j = (h % 100) / 100.0
        ang = (i / 420.0) * 2.0 * math.pi + (j - 0.5) * 0.06
        # the lower rim hides behind the box, so skip it entirely
        if math.sin(ang) > 0.45:
            continue
        rr = 0.98 + (h % 5) * 0.01
        x = 512 + math.cos(ang) * 235 * rr
        y = 470 + math.sin(ang) * 215 * rr
        col = FUR_DARK if (h % 2 == 0) else CREAM_LIGHT
        line(x, y, x + math.cos(ang) * 7, y + math.sin(ang) * 7,
             col, 2.0, 0.5)


# ------------------------------------------------------------ post process
def downsample():
    small = bytearray(SIZE * SIZE * 3)
    for oy in range(SIZE):
        sy = oy * SS
        for ox in range(SIZE):
            sx = ox * SS
            i0 = (sy * W + sx) * 3
            i1 = i0 + 3
            i2 = i0 + W * 3
            i3 = i2 + 3
            o = (oy * SIZE + ox) * 3
            small[o] = (buf[i0] + buf[i1] + buf[i2] + buf[i3] + 2) // 4
            small[o + 1] = (buf[i0 + 1] + buf[i1 + 1] + buf[i2 + 1]
                            + buf[i3 + 1] + 2) // 4
            small[o + 2] = (buf[i0 + 2] + buf[i1 + 2] + buf[i2 + 2]
                            + buf[i3 + 2] + 2) // 4
    return small


def post_process(small):
    """Warm diagonal sunbeam plus a gentle vignette, at final size."""
    dx2 = [((x - 512) / 512.0) ** 2 for x in range(SIZE)]
    dy2 = [((y - 512) / 512.0) ** 2 for y in range(SIZE)]
    for y in range(SIZE):
        cxb = 240 + 0.40 * y
        dy = dy2[y]
        for x in range(SIZE):
            i = (y * SIZE + x) * 3
            d = abs(x - cxb)
            if d < 260:
                a = 0.24 * (1.0 - d / 260.0) ** 2
                ia = 1.0 - a
                small[i] = int(BEAM[0] * a + small[i] * ia + 0.5)
                small[i + 1] = int(BEAM[1] * a + small[i + 1] * ia + 0.5)
                small[i + 2] = int(BEAM[2] * a + small[i + 2] * ia + 0.5)
            r2 = dx2[x] + dy
            if r2 > 0.30:
                f = 1.0 - 0.22 * (r2 - 0.30)
                small[i] = int(small[i] * f + 0.5)
                small[i + 1] = int(small[i + 1] * f + 0.5)
                small[i + 2] = int(small[i + 2] * f + 0.5)


def speckle(small):
    """Subtle fur speckle inside the head, from a fixed integer hash."""
    for y in range(240, 700):
        for x in range(280, 745):
            ex = (x - 512) / 235.0
            ey = (y - 470) / 215.0
            if ex * ex + ey * ey >= 0.85:
                continue
            v = (x * 2654435761 + y * 40503) & 0xFFFFFFFF
            if v % 89 < 9:
                delta = 8 if ((v >> 8) % 2 == 0) else -8
                i = (y * SIZE + x) * 3
                for c in range(3):
                    nv = small[i + c] + delta
                    small[i + c] = 255 if nv > 255 else (0 if nv < 0 else nv)


# ------------------------------------------------------------------- png
def write_png(path, rgb, w, h):
    raw = bytearray()
    stride = w * 3
    for y in range(h):
        raw.append(0)
        raw.extend(rgb[y * stride:(y + 1) * stride])
    comp = zlib.compress(bytes(raw), 9)

    def chunk(tag, data):
        out = struct.pack(">I", len(data)) + tag + data
        out += struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        return out

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", comp)
    png += chunk(b"IEND", b"")
    with open(path, "wb") as fh:
        fh.write(png)


def main():
    draw_background()
    draw_box()
    draw_kitten()
    fur_strokes()
    draw_paws()
    draw_yarn()
    draw_heart()
    small = downsample()
    post_process(small)
    speckle(small)
    outdir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(outdir, exist_ok=True)
    path = os.path.join(outdir, "entry.png")
    write_png(path, small, SIZE, SIZE)
    print("wrote " + path)


if __name__ == "__main__":
    main()
