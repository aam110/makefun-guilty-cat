#!/usr/bin/env python3
"""Caught Red-Handed: The Guilty Cat.

A program that paints one 1024x1024 PNG: a dramatically guilty orange
tabby sitting bolt upright beside a freshly knocked-over coffee mug,
one paw still touching the mug, the other clamped over its mouth,
eyes sliding as far away from the evidence as they can go, wet coffee
paw-prints trailing across the table straight back to the cat.

Pure standard library: a small scanline rasterizer (2x supersampled)
plus a hand-rolled PNG encoder. Deterministic: same bytes every run.
"""

import math
import os
import struct
import zlib

SS = 2                 # supersample factor
W = H = 1024           # final size
CW = W * SS            # canvas size
CH = H * SS

canvas = bytearray(CW * CH * 3)


def _set(x, y, rgb):
    if 0 <= x < CW and 0 <= y < CH:
        i = (y * CW + x) * 3
        canvas[i:i + 3] = bytes(rgb)


def _row(x0, x1, y, rgb):
    if y < 0 or y >= CH:
        return
    x0 = max(0, x0)
    x1 = min(CW - 1, x1)
    if x1 < x0:
        return
    i = (y * CW + x0) * 3
    canvas[i:i + (x1 - x0 + 1) * 3] = bytes(rgb) * (x1 - x0 + 1)


def S(v):
    return v * SS


def rect(x, y, w, h, rgb):
    for yy in range(int(S(y)), int(S(y + h))):
        _row(int(S(x)), int(S(x + w)) - 1, yy, rgb)


def vgrad(x, y, w, h, top, bottom):
    steps = int(S(h))
    for k in range(steps):
        t = k / max(1, steps - 1)
        rgb = tuple(int(top[c] + (bottom[c] - top[c]) * t) for c in range(3))
        _row(int(S(x)), int(S(x + w)) - 1, int(S(y)) + k, rgb)


def ellipse(cx, cy, rx, ry, rgb):
    cx, cy, rx, ry = S(cx), S(cy), S(rx), S(ry)
    y0, y1 = int(cy - ry), int(cy + ry)
    for yy in range(y0, y1 + 1):
        t = (yy - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        _row(int(cx - dx), int(cx + dx), yy, rgb)


def polygon(points, rgb):
    pts = [(S(x), S(y)) for x, y in points]
    ys = [p[1] for p in pts]
    y0, y1 = int(min(ys)), int(max(ys))
    n = len(pts)
    for yy in range(y0, y1 + 1):
        nodes = []
        for i in range(n):
            x1, y1e = pts[i]
            x2, y2e = pts[(i + 1) % n]
            if y1e == y2e:
                continue
            if (y1e <= yy < y2e) or (y2e <= yy < y1e):
                nodes.append(x1 + (yy - y1e) * (x2 - x1) / (y2e - y1e))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            _row(int(nodes[i]), int(nodes[i + 1]), yy, rgb)


def thick_line(x1, y1, x2, y2, width, rgb):
    dist = math.hypot(x2 - x1, y2 - y1)
    steps = max(1, int(dist * SS / 2))
    for k in range(steps + 1):
        t = k / steps
        ellipse(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t,
                width / 2, width / 2, rgb)


def polyline(points, width, rgb):
    for a, b in zip(points, points[1:]):
        thick_line(a[0], a[1], b[0], b[1], width, rgb)


def arc(cx, cy, rx, ry, a0, a1, width, rgb):
    steps = 60
    pts = []
    for k in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * k / steps)
        pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
    polyline(pts, width, rgb)


def rot_ellipse(cx, cy, rx, ry, deg, rgb):
    a = math.radians(deg)
    pts = []
    for k in range(48):
        t = 2 * math.pi * k / 48
        ex, ey = rx * math.cos(t), ry * math.sin(t)
        pts.append((cx + ex * math.cos(a) - ey * math.sin(a),
                    cy + ex * math.sin(a) + ey * math.cos(a)))
    polygon(pts, rgb)


# --- palette -------------------------------------------------------------
WALL_TOP = (250, 228, 196)
WALL_BOT = (238, 196, 152)
TABLE_TOP = (166, 106, 64)
TABLE_BOT = (120, 70, 38)
WOOD_LINE = (140, 84, 46)
WINDOW = (178, 216, 232)
WINDOW_DK = (120, 172, 198)
FRAME = (96, 58, 34)
CAT = (240, 140, 52)
CAT_DK = (206, 102, 34)
CAT_LT = (252, 196, 128)
CREAM = (255, 240, 218)
PINK = (244, 150, 150)
DARK = (52, 34, 26)
COFFEE = (74, 42, 24)
COFFEE_LT = (122, 76, 42)
MUG = (38, 128, 150)
MUG_DK = (26, 96, 116)
MUG_LT = (96, 180, 196)
LEAF = (86, 150, 84)
LEAF_DK = (58, 116, 60)
POT = (196, 92, 64)
LAMP = (70, 64, 84)
BULB = (255, 224, 150)
SHADOW = (104, 60, 32)


def paw_print(cx, cy, scale, rgb, deg=0):
    rot_ellipse(cx, cy, 16 * scale, 13 * scale, deg, rgb)
    for dx, dy in ((-20, -14), (-7, -20), (7, -20), (20, -14)):
        a = math.radians(deg)
        px = cx + (dx * math.cos(a) - dy * math.sin(a)) * scale
        py = cy + (dx * math.sin(a) + dy * math.cos(a)) * scale
        ellipse(px, py, 6.5 * scale, 8 * scale, rgb)


def draw():
    # wall + table
    vgrad(0, 0, W, 660, WALL_TOP, WALL_BOT)
    vgrad(0, 660, W, H - 660, TABLE_TOP, TABLE_BOT)
    rect(0, 652, W, 10, FRAME)
    for y in (730, 810, 895, 975):
        rect(0, y, W, 4, WOOD_LINE)
    for x, y in ((120, 760), (520, 845), (880, 770), (300, 930), (760, 940)):
        ellipse(x, y, 46, 7, WOOD_LINE)

    # window, upper left, morning light
    rect(56, 64, 300, 330, FRAME)
    rect(72, 80, 268, 298, WINDOW)
    ellipse(150, 150, 52, 52, BULB)
    ellipse(268, 150, 62, 30, (240, 248, 250))
    ellipse(310, 132, 44, 26, (240, 248, 250))
    polygon([(72, 378), (190, 268), (300, 378)], WINDOW_DK)
    polygon([(200, 378), (300, 292), (340, 378)], (96, 148, 176))
    rect(196, 80, 14, 298, FRAME)
    rect(72, 218, 268, 14, FRAME)

    # hanging lamp, upper right
    rect(846, 0, 8, 120, LAMP)
    polygon([(762, 210), (938, 210), (884, 116), (816, 116)], LAMP)
    ellipse(850, 214, 88, 16, BULB)

    # shelf with jars, right wall
    rect(640, 420, 330, 16, FRAME)
    for x, h, c in ((676, 86, MUG), (748, 64, POT), (820, 96, LEAF),
                    (900, 70, (220, 170, 80))):
        rect(x, 420 - h, 52, h, c)
        rect(x - 4, 420 - h - 12, 60, 14, FRAME)
    # plant on the table, far left
    polygon([(66, 660), (158, 660), (142, 756), (82, 756)], POT)
    rect(58, 640, 108, 24, (172, 74, 50))
    for dx, dy, deg in ((-34, -70, -38), (0, -96, 0), (36, -72, 38),
                        (-58, -34, -62), (58, -36, 62)):
        rot_ellipse(112 + dx, 640 + dy, 20, 52, deg, LEAF)
        rot_ellipse(112 + dx, 640 + dy, 9, 38, deg, LEAF_DK)

    # soft shadows on the table
    ellipse(430, 938, 300, 46, SHADOW)
    ellipse(800, 922, 220, 40, SHADOW)

    # --- coffee puddle (under everything on the right) -------------------
    ellipse(798, 902, 196, 44, COFFEE)
    ellipse(700, 922, 120, 30, COFFEE)
    ellipse(896, 884, 104, 26, COFFEE)
    ellipse(760, 892, 90, 16, COFFEE_LT)
    ellipse(856, 916, 66, 12, COFFEE_LT)
    # splash droplets flying off the puddle
    for x, y, r in ((622, 856, 10), (660, 826, 7), (946, 838, 9),
                    (978, 876, 7), (724, 838, 6), (906, 812, 6)):
        ellipse(x, y, r, r * 1.35, COFFEE)
    arc(690, 884, 66, 44, 180, 320, 7, COFFEE)
    arc(918, 880, 58, 40, 220, 360, 7, COFFEE)

    # wet paw-print trail: puddle -> cat. The evidence.
    paw_print(648, 968, 1.05, COFFEE, deg=-24)
    paw_print(560, 984, 1.05, COFFEE, deg=-14)
    paw_print(648, 900, 0.95, COFFEE, deg=-32)

    # --- tail, curled right around the mug handle ------------------------
    arc(596, 872, 150, 62, 300, 96, 44, CAT)
    arc(596, 872, 150, 62, 300, 96, 44, CAT)
    for a in (330, 0, 34, 66):
        x = 596 + 150 * math.cos(math.radians(a))
        y = 872 + 62 * math.sin(math.radians(a))
        ellipse(x, y, 15, 15, CAT_DK)
    ellipse(726, 824, 30, 26, CREAM)          # tail tip by the handle

    # --- body: sitting bolt upright, far too innocent --------------------
    ellipse(420, 726, 196, 226, CAT)                       # torso
    ellipse(420, 786, 128, 168, CREAM)                     # belly
    ellipse(268, 886, 104, 62, CAT)                        # haunch L
    ellipse(566, 886, 104, 62, CAT)                        # haunch R
    for x in (300, 352, 488, 540):                         # torso stripes
        arc(x, 640, 26, 74, 200, 340, 13, CAT_DK)
    # front legs planted stiffly
    thick_line(352, 800, 340, 934, 58, CAT)
    thick_line(486, 800, 500, 934, 58, CAT)
    ellipse(336, 946, 48, 26, CREAM)
    ellipse(506, 946, 48, 26, CREAM)
    for x in (318, 340, 362, 488, 510, 532):               # toe beans lines
        thick_line(x, 932, x, 954, 5, CAT_DK)

    # --- the incriminating arm: stretched out, paw ON the mug ------------
    thick_line(548, 700, 688, 788, 62, CAT)
    thick_line(688, 788, 742, 830, 54, CAT)
    for t in (0.3, 0.55, 0.8):                             # arm stripes
        x = 548 + (688 - 548) * t
        y = 700 + (788 - 700) * t
        ellipse(x, y, 13, 13, CAT_DK)
    ellipse(756, 842, 44, 34, CREAM)                       # paw on mug rim
    for dx in (-24, 0, 24):
        ellipse(756 + dx, 818, 11, 14, CREAM)
    ellipse(756, 852, 15, 11, PINK)                        # paw pad
    ellipse(788, 876, 8, 14, COFFEE)                       # drip off the paw
    ellipse(788, 902, 11, 6, COFFEE)

    # --- tipped mug -------------------------------------------------------
    polygon([(724, 768), (884, 812), (858, 916), (706, 868)], MUG)
    polygon([(724, 768), (884, 812), (874, 852), (716, 808)], MUG_LT)
    rot_ellipse(800, 842, 82, 56, 16, MUG_DK)              # mug mouth
    rot_ellipse(800, 842, 63, 40, 16, COFFEE)              # coffee inside
    arc(896, 846, 50, 60, -70, 96, 22, MUG_DK)             # handle
    ellipse(790, 896, 30, 12, COFFEE)                      # spill from mouth
    # steam curls rising off the spill
    for x0 in (716, 806, 884):
        pts = [(x0 + 16 * math.sin(k / 9 * math.pi), 800 - k * 13)
               for k in range(10)]
        polyline(pts, 6, (252, 246, 238))

    # --- head: huge, ears flat, eyes anywhere but the mug ----------------
    polygon([(262, 372), (300, 196), (404, 300)], CAT)     # ear L
    polygon([(578, 372), (540, 196), (436, 300)], CAT)     # ear R
    polygon([(296, 336), (316, 238), (374, 300)], PINK)
    polygon([(544, 336), (524, 238), (466, 300)], PINK)
    ellipse(420, 428, 196, 172, CAT)                       # skull
    ellipse(420, 512, 128, 84, CREAM)                      # muzzle
    for x in (356, 420, 484):                              # forehead stripes
        thick_line(x, 272, x, 330, 16, CAT_DK)
    arc(262, 470, 40, 62, 90, 260, 13, CAT_DK)             # cheek stripes
    arc(578, 470, 40, 62, -80, 90, 13, CAT_DK)
    # coffee paw-print stamped on the forehead
    paw_print(528, 306, 0.95, COFFEE, deg=18)

    # eyes: wide, pupils slid hard up-left, away from the evidence
    for cx in (338, 502):
        ellipse(cx, 428, 56, 64, (255, 255, 255))
        ellipse(cx - 26, 402, 27, 34, (84, 160, 92))
        ellipse(cx - 30, 398, 13, 20, DARK)
        ellipse(cx - 38, 386, 8, 8, (255, 255, 255))
        arc(cx, 428, 58, 66, 180, 360, 9, DARK)            # upper lid line
    # raised guilty eyebrows
    arc(338, 348, 52, 26, 190, 340, 11, CAT_DK)
    arc(502, 348, 52, 26, 200, 350, 11, CAT_DK)

    # nose + tiny "o" mouth
    polygon([(398, 494), (442, 494), (420, 520)], PINK)
    ellipse(420, 548, 17, 21, DARK)
    ellipse(420, 556, 10, 10, (170, 84, 84))
    # whiskers, stiff with alarm
    for sgn in (-1, 1):
        for dy, tilt in ((-16, -26), (4, 0), (24, 26)):
            thick_line(420 + sgn * 84, 510 + dy,
                       420 + sgn * 238, 510 + dy + tilt, 6, (255, 250, 240))

    # --- second paw clamped over the mouth: "wasn't me" ------------------
    thick_line(292, 770, 306, 648, 62, CAT)
    thick_line(306, 648, 366, 578, 58, CAT)
    ellipse(386, 562, 58, 47, CAT_DK)
    ellipse(386, 562, 52, 41, CAT)
    for dx in (-34, -12, 12, 34):
        ellipse(386 + dx, 526, 13, 17, CAT)
        ellipse(386 + dx, 522, 7, 10, CREAM)
    ellipse(386, 576, 19, 13, PINK)

    # sweat drops of pure innocence
    for x, y in ((196, 330), (650, 300), (616, 408)):
        polygon([(x, y - 30), (x + 17, y + 8), (x - 17, y + 8)],
                (140, 200, 232))
        ellipse(x, y + 8, 17, 15, (140, 200, 232))
        ellipse(x - 6, y + 2, 5, 7, (226, 244, 252))


def downsample():
    out = bytearray(W * H * 3)
    for y in range(H):
        for x in range(W):
            r = g = b = 0
            for dy in range(SS):
                base = ((y * SS + dy) * CW + x * SS) * 3
                for dx in range(SS):
                    i = base + dx * 3
                    r += canvas[i]
                    g += canvas[i + 1]
                    b += canvas[i + 2]
            n = SS * SS
            o = (y * W + x) * 3
            out[o] = r // n
            out[o + 1] = g // n
            out[o + 2] = b // n
    return bytes(out)


def write_png(path, pixels):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += pixels[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        c += struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        return c

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)


def main():
    draw()
    pixels = downsample()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    write_png(os.path.join(out_dir, "entry.png"), pixels)


if __name__ == "__main__":
    main()
