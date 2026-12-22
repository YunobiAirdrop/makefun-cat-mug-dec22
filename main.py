#!/usr/bin/env python3
"""The Cat Clearly Did Not Knock Over That Mug.

A deterministic, stdlib-only procedural illustration: one calm orange tabby
sitting on a kitchen table beside a freshly tipped coffee mug, wearing its
most innocent face while a trail of coffee paw prints gives it away.
Rendered at 2x supersampling, downscaled to 1024x1024, PNG-encoded by hand.
"""
import math
import os
import struct
import zlib

SS = 2                      # supersampling factor
OUT = 1024
W = OUT * SS
buf = bytearray(W * W * 3)


def C(hexstr):
    return (int(hexstr[0:2], 16), int(hexstr[2:4], 16), int(hexstr[4:6], 16))


def blend_span(y, x0, x1, col, alpha):
    if y < 0 or y >= W:
        return
    x0 = max(0, x0)
    x1 = min(W - 1, x1)
    if x1 < x0:
        return
    base = (y * W + x0) * 3
    if alpha >= 0.999:
        n = x1 - x0 + 1
        buf[base:base + n * 3] = bytes(col) * n
    else:
        ia = 1.0 - alpha
        r, g, b = col
        for i in range(base, base + (x1 - x0 + 1) * 3, 3):
            buf[i] = int(buf[i] * ia + r * alpha)
            buf[i + 1] = int(buf[i + 1] * ia + g * alpha)
            buf[i + 2] = int(buf[i + 2] * ia + b * alpha)


def P(x, y):
    return (x * SS, y * SS)


def ellipse(cx, cy, rx, ry, col, alpha=1.0, rot=0.0):
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    if rot == 0.0:
        y0, y1 = int(cy - ry), int(cy + ry)
        for y in range(y0, y1 + 1):
            t = (y - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            blend_span(y, int(cx - dx), int(cx + dx), col, alpha)
    else:
        cr, sr = math.cos(rot), math.sin(rot)
        ext = math.sqrt(rx * rx + ry * ry)
        for y in range(int(cy - ext), int(cy + ext) + 1):
            if y < 0 or y >= W:
                continue
            # scan x where rotated ellipse covers this row (sampled bounds)
            spans = []
            x = int(cx - ext)
            inside = False
            start = x
            while x <= int(cx + ext):
                px, py = x - cx, y - cy
                u = (px * cr + py * sr) / rx
                v = (-px * sr + py * cr) / ry
                now = u * u + v * v <= 1.0
                if now and not inside:
                    start = x
                    inside = True
                elif inside and not now:
                    spans.append((start, x - 1))
                    inside = False
                x += 2
            if inside:
                spans.append((start, x))
            for a, b in spans:
                blend_span(y, a, b, col, alpha)


def polygon(points, col, alpha=1.0):
    pts = [(x * SS, y * SS) for x, y in points]
    ys = [p[1] for p in pts]
    n = len(pts)
    for y in range(int(min(ys)), int(max(ys)) + 1):
        xs = []
        for i in range(n):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % n]
            if (y1 <= y < y2) or (y2 <= y < y1):
                xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            blend_span(y, int(xs[i]), int(xs[i + 1]), col, alpha)


def rounded_poly(points, r, col, alpha=1.0):
    """Polygon with rounded corners, approximated by corner arcs."""
    pts = []
    n = len(points)
    for i in range(n):
        px, py = points[i - 1]
        cx, cy = points[i]
        nx, ny = points[(i + 1) % n]
        d1 = math.hypot(cx - px, cy - py) or 1
        d2 = math.hypot(nx - cx, ny - cy) or 1
        a = (cx + (px - cx) / d1 * r, cy + (py - cy) / d1 * r)
        b = (cx + (nx - cx) / d2 * r, cy + (ny - cy) / d2 * r)
        pts.append(a)
        for t in (0.25, 0.5, 0.75):
            mt = 1 - t
            pts.append((mt * mt * a[0] + 2 * mt * t * cx + t * t * b[0],
                        mt * mt * a[1] + 2 * mt * t * cy + t * t * b[1]))
        pts.append(b)
    polygon(pts, col, alpha)


def bezier(p0, p1, p2, p3, steps=40):
    out = []
    for i in range(steps + 1):
        t = i / steps
        mt = 1 - t
        out.append((mt ** 3 * p0[0] + 3 * mt * mt * t * p1[0] +
                    3 * mt * t * t * p2[0] + t ** 3 * p3[0],
                    mt ** 3 * p0[1] + 3 * mt * mt * t * p1[1] +
                    3 * mt * t * t * p2[1] + t ** 3 * p3[1]))
    return out


def stroke(points, width, col, alpha=1.0, taper=False):
    """Thick polyline by stamping discs; optional taper to both ends."""
    total = 0.0
    segs = []
    for i in range(len(points) - 1):
        d = math.hypot(points[i + 1][0] - points[i][0],
                       points[i + 1][1] - points[i][1])
        segs.append(d)
        total += d
    done = 0.0
    for i, d in enumerate(segs):
        steps = max(1, int(d / max(1.5, width * 0.35)))
        for s in range(steps + 1):
            t = s / steps
            x = points[i][0] + (points[i + 1][0] - points[i][0]) * t
            y = points[i][1] + (points[i + 1][1] - points[i][1]) * t
            frac = (done + d * t) / total if total else 0
            w = width
            if taper:
                w = width * (0.25 + 0.75 * math.sin(math.pi * min(1, max(0, frac))) ** 0.6)
            ellipse(x, y, w / 2, w / 2, col, alpha)
        done += d


def line(x1, y1, x2, y2, width, col, alpha=1.0):
    stroke([(x1, y1), (x2, y2)], width, col, alpha)


def arc(cx, cy, rx, ry, a0, a1, width, col, alpha=1.0):
    pts = []
    steps = max(8, int(abs(a1 - a0) * 24))
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
    stroke(pts, width, col, alpha)


def vgrad(y0, y1, top, bottom):
    for y in range(int(y0 * SS), int(y1 * SS)):
        t = (y / SS - y0) / max(1, (y1 - y0))
        col = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        blend_span(y, 0, W - 1, col, 1.0)


def rect(x0, y0, x1, y1, col, alpha=1.0):
    for y in range(int(y0 * SS), int(y1 * SS)):
        blend_span(y, int(x0 * SS), int(x1 * SS) - 1, col, alpha)


# ---------------------------------------------------------------- palette
INK = C("4a2c1a")        # warm dark outline
FUR = C("f09a3e")        # orange tabby
FUR_D = C("d97c26")
FUR_DD = C("b85f16")
CREAM = C("fff1dc")
PINK = C("f2a0a5")
COFFEE = C("3d2113")
COFFEE_L = C("6b3d20")
TEAL = C("1f8a8c")
TEAL_D = C("14686e")
TEAL_L = C("4db8b4")


def draw_background():
    # warm kitchen wall
    vgrad(0, 640, C("f7dfba"), C("eec9a4"))
    # soft window light, upper left
    ellipse(215, 215, 300, 250, C("fff3d0"), 0.55)
    ellipse(215, 215, 205, 168, C("fff8e2"), 0.6)
    # arched window frame
    arc(215, 300, 150, 190, math.pi, 2 * math.pi, 14, C("c98d54"), 0.85)
    line(65, 300, 65, 612, 14, C("c98d54"), 0.85)
    line(365, 300, 365, 612, 14, C("c98d54"), 0.85)
    line(215, 112, 215, 612, 9, C("c98d54"), 0.7)
    line(70, 310, 360, 310, 9, C("c98d54"), 0.7)
    rect(48, 606, 382, 624, C("b57e49"))          # window sill on the table line
    rect(48, 606, 382, 612, C("d09a5e"))
    # hanging plant, top right
    line(880, 0, 880, 92, 5, C("8a6a44"), 0.9)
    polygon([(828, 92), (932, 92), (912, 158), (848, 158)], C("c96f4a"))
    polygon([(828, 92), (932, 92), (926, 116), (834, 116)], C("b55a38"))
    for dx, dy, ln in [(-38, 30, 120), (-14, 44, 150), (16, 40, 138),
                       (40, 24, 105), (0, 52, 168)]:
        pts = bezier((880, 96), (880 + dx, 96 + dy),
                     (880 + dx * 1.5, 96 + ln * 0.7), (880 + dx * 1.35, 96 + ln))
        stroke(pts, 7, C("5d8a4c"), 0.9)
        for t in (0.35, 0.55, 0.75, 0.95):
            i = int(t * (len(pts) - 1))
            ellipse(pts[i][0] + (10 if dx >= 0 else -10), pts[i][1],
                    15, 8, C("6fa257"), 0.95, rot=0.6 if dx >= 0 else -0.6)
    # crooked picture frame (the room itself looks startled)
    cx, cy, ang = 640, 215, 0.10
    ca, sa = math.cos(ang), math.sin(ang)

    def rotp(x, y):
        return (cx + x * ca - y * sa, cy + x * sa + y * ca)
    polygon([rotp(-105, -78), rotp(105, -78), rotp(105, 78), rotp(-105, 78)],
            C("a9743f"))
    polygon([rotp(-88, -61), rotp(88, -61), rotp(88, 61), rotp(-88, 61)],
            C("fdf3da"))
    fx, fy = rotp(-34, 8)
    ellipse(fx, fy, 26, 30, C("f2b25c"))          # little painted sun
    polygon([rotp(-88, 61), rotp(-30, -6), rotp(18, 61)], C("8fb573"))
    polygon([rotp(-6, 61), rotp(44, 4), rotp(88, 61)], C("74975c"))
    # shelf with jars, right
    rect(742, 392, 1006, 408, C("b57e49"))
    rect(742, 408, 1006, 416, C("96662f"))
    for jx, jw, jh, jc in [(762, 52, 78, "e8b4a0"), (828, 44, 60, "a8c8b8"),
                           (886, 56, 88, "e5cf9e"), (954, 42, 54, "c4a8c8")]:
        rounded_poly([(jx, 392 - jh), (jx + jw, 392 - jh),
                      (jx + jw, 392), (jx, 392)], 10, C(jc), 0.92)
        rect(jx + 4, 392 - jh - 12, jx + jw - 4, 392 - jh, C("8a6a44"), 0.9)
    # table
    vgrad(628, 1024, C("c98a52"), C("9c6335"))
    rect(0, 620, 1024, 636, C("e0aa6e"))
    for i, ty in enumerate((700, 788, 882, 968)):
        line(0, ty, 1024, ty + 6, 4, C("8a5527"), 0.55)
    for gx, gy, gl in [(90, 742, 210), (560, 742, 260), (150, 838, 300),
                       (700, 928, 240), (60, 928, 180), (430, 838, 190)]:
        pts = bezier((gx, gy), (gx + gl * 0.3, gy - 6),
                     (gx + gl * 0.7, gy + 6), (gx + gl, gy))
        stroke(pts, 3, C("a96f3c"), 0.5)
    # warm pool of light on the table
    ellipse(512, 800, 470, 190, C("ffd9a0"), 0.20)


def draw_spill_and_mug():
    # contact shadow under mug + spill
    ellipse(748, 842, 235, 52, C("6e421e"), 0.35)
    # ---- coffee puddle: overlapping lobes spreading toward viewer/left
    lobes = [(655, 815, 150, 44), (560, 848, 128, 40), (735, 855, 165, 46),
              (640, 888, 185, 44), (820, 825, 105, 34), (470, 872, 82, 28),
              (905, 862, 70, 24), (575, 918, 120, 30)]
    for x, y, rx, ry in lobes:
        ellipse(x, y, rx, ry, COFFEE)
    for x, y, rx, ry in lobes:      # glossy top layer, slightly inset
        ellipse(x - 6, y - 5, rx * 0.86, ry * 0.78, COFFEE_L, 0.55)
    # swirl highlights in the puddle
    arc(650, 862, 95, 26, 0.15 * math.pi, 0.85 * math.pi, 7, C("9a6535"), 0.8)
    arc(760, 838, 60, 17, 1.1 * math.pi, 1.75 * math.pi, 6, C("9a6535"), 0.7)
    arc(545, 888, 52, 14, 0.1 * math.pi, 0.8 * math.pi, 6, C("9a6535"), 0.65)
    # splash droplets + spikes
    for x, y, r in [(438, 838, 10), (408, 872, 7), (468, 906, 8),
                    (952, 818, 9), (972, 852, 6), (700, 768, 7),
                    (612, 782, 6), (858, 786, 8), (520, 806, 6),
                    (648, 948, 9), (742, 936, 7), (902, 902, 7)]:
        ellipse(x, y, r, r * 0.72, COFFEE)
    for x, y, dx, dy in [(492, 830, -34, -16), (880, 806, 30, -20),
                         (610, 800, -12, -30)]:
        polygon([(x, y), (x + dx, y + dy), (x + 16, y + 8)], COFFEE)
    # (paw-print trail is drawn after the cat, in draw_pawprints)
    # ---- the mug, tipped on its side, mouth toward the spill (left-down)
    mouth = (668, 742)      # opening centre
    base = (852, 700)       # base centre
    # handle first (behind body), arcing high above the tipped mug so the
    # silhouette still reads "mug" at a glance
    hpts = bezier((788, 640), (856, 512), (972, 536), (936, 688), 56)
    stroke(hpts, 40, INK)
    stroke(hpts, 29, TEAL_D)
    stroke(hpts, 12, TEAL_L, 0.6)
    # body: capsule from mouth to base
    line(mouth[0], mouth[1], base[0], base[1], 196, INK)
    line(mouth[0], mouth[1], base[0], base[1], 182, TEAL)
    # shading: darker belly, bright top sheen
    line(mouth[0] + 6, mouth[1] + 44, base[0] - 4, base[1] + 46, 74, TEAL_D, 0.65)
    line(mouth[0] + 16, mouth[1] - 52, base[0] - 16, base[1] - 56, 40, TEAL_L, 0.75)
    line(mouth[0] + 30, mouth[1] - 66, base[0] - 34, base[1] - 68, 13,
         C("d8f4f0"), 0.85)
    # polka dots on the mug (reads as a mug at a glance)
    for dx, dy, r in [(70, -18, 17), (128, 22, 15), (104, -52, 12),
                      (158, -26, 13), (52, 34, 12)]:
        ellipse(mouth[0] + dx, mouth[1] + dy - dx * 0.22, r, r, CREAM, 0.92)
    # base disc (right end)
    ellipse(base[0] + 6, base[1] - 2, 30, 88, INK, rot=-0.22)
    ellipse(base[0] + 4, base[1] - 2, 24, 80, TEAL_D, rot=-0.22)
    ellipse(base[0] + 2, base[1] - 2, 15, 62, TEAL, rot=-0.22)
    # mouth: rim ring + dark coffee inside, tilted toward viewer
    ellipse(mouth[0], mouth[1], 52, 94, INK, rot=-0.22)
    ellipse(mouth[0], mouth[1], 45, 86, CREAM, rot=-0.22)
    ellipse(mouth[0] + 3, mouth[1] + 2, 37, 76, COFFEE, rot=-0.22)
    ellipse(mouth[0] - 4, mouth[1] - 26, 20, 34, COFFEE_L, 0.8, rot=-0.22)
    arc(mouth[0] - 2, mouth[1] - 8, 24, 52, 1.15 * math.pi, 1.8 * math.pi,
        6, C("a9743f"), 0.9)
    # coffee still pouring / dripping from the lower lip into the puddle
    drip = bezier((642, 814), (634, 836), (640, 852), (634, 872))
    stroke(drip, 10, COFFEE)
    ellipse(634, 884, 11, 8, COFFEE)
    ellipse(670, 828, 8, 12, COFFEE)
    # steam curls rising off the fresh spill (soft, wide, faint)
    for sx, sy, sway in [(618, 742, -26), (700, 716, 22), (776, 748, -18)]:
        pts = bezier((sx, sy), (sx + sway, sy - 52),
                     (sx - sway, sy - 104), (sx + sway * 0.5, sy - 152))
        stroke(pts, 17, C("ffffff"), 0.16, taper=True)
        stroke(pts, 8, C("ffffff"), 0.20, taper=True)


def draw_cat():
    cx = 372
    # contact shadow
    ellipse(cx + 6, 856, 232, 46, C("6e421e"), 0.38)
    # ---- tail curling around the front, tip pointing at the evidence
    tail = bezier((cx - 168, 806), (cx - 226, 862), (cx - 60, 902),
                   (cx + 118, 884), 56)
    tail += bezier((cx + 118, 884), (cx + 196, 876), (cx + 228, 852),
                   (cx + 222, 826), 32)[1:]
    stroke(tail, 56, INK)
    stroke(tail, 44, FUR)
    stroke(tail, 44, FUR_D, 0.0)
    # tail rings
    for t in (0.16, 0.34, 0.52, 0.70, 0.86):
        i = int(t * (len(tail) - 1))
        x, y = tail[i]
        ellipse(x, y, 13, 23, FUR_DD, 0.85, rot=0.5 - t)
    # coffee-soaked tail tip
    tx, ty = tail[-1]
    ellipse(tx, ty, 25, 25, COFFEE, 0.92)
    ellipse(tx - 6, ty - 7, 10, 8, COFFEE_L, 0.9)
    ellipse(tx + 16, ty + 26, 8, 6, COFFEE)

    # ---- haunches (wide sitting base) + body
    ellipse(cx, 742, 196, 138, INK)
    ellipse(cx, 738, 186, 130, FUR)
    ellipse(cx - 128, 768, 82, 92, INK)
    ellipse(cx - 128, 764, 74, 85, FUR)
    ellipse(cx + 128, 768, 82, 92, INK)
    ellipse(cx + 128, 764, 74, 85, FUR)
    # torso tapering up to the head
    polygon([(cx - 148, 800), (cx - 128, 520), (cx - 84, 452),
             (cx + 84, 452), (cx + 128, 520), (cx + 148, 800)], INK)
    polygon([(cx - 138, 796), (cx - 118, 524), (cx - 76, 462),
             (cx + 76, 462), (cx + 118, 524), (cx + 138, 796)], FUR)
    # soft side shading + top light
    ellipse(cx + 92, 640, 52, 150, FUR_D, 0.55)
    ellipse(cx - 84, 600, 40, 128, C("ffb85e"), 0.55)
    # cream chest bib
    ellipse(cx, 648, 82, 138, CREAM)
    ellipse(cx, 560, 64, 84, CREAM)
    # body tabby stripes (kept inside the silhouette)
    for sx, sy, ln, ang in [(-126, 648, 36, 0.5), (-132, 706, 34, 0.35),
                             (126, 648, 36, -0.5), (132, 706, 34, -0.35),
                             (-168, 748, 30, 0.25), (168, 748, 30, -0.25)]:
        line(cx + sx, sy, cx + sx - math.copysign(ln, sx), sy + ln * 0.42,
             13, FUR_DD, 0.8)

    # ---- front legs: left planted neatly, right raised mid-lick (guilty)
    # left leg
    rounded_poly([(cx - 78, 640), (cx - 26, 640), (cx - 24, 822),
                  (cx - 80, 822)], 24, INK)
    rounded_poly([(cx - 70, 646), (cx - 34, 646), (cx - 32, 816),
                  (cx - 72, 816)], 20, FUR)
    ellipse(cx - 52, 826, 40, 24, INK)
    ellipse(cx - 52, 823, 34, 19, CREAM)
    for tx in (-66, -52, -38):
        line(cx + tx, 812, cx + tx, 830, 4, INK, 0.75)
    # right leg raised, paw hovering with a coffee drip
    leg = bezier((cx + 58, 640), (cx + 96, 700), (cx + 118, 742),
                 (cx + 128, 776))
    stroke(leg, 58, INK)
    stroke(leg, 47, FUR)
    ellipse(cx + 132, 792, 42, 34, INK, rot=-0.35)
    ellipse(cx + 132, 790, 36, 28, CREAM, rot=-0.35)
    # coffee-stained raised paw + toe beans + drip
    ellipse(cx + 140, 802, 26, 18, COFFEE, 0.9, rot=-0.35)
    for tx, ty in [(112, 778), (132, 770), (152, 778)]:
        ellipse(cx + tx, ty, 8, 10, PINK, 0.95)
    ellipse(cx + 140, 834, 7, 12, COFFEE)
    ellipse(cx + 140, 858, 10, 7, COFFEE)
    # hind paws peeking out at the base
    ellipse(cx - 168, 836, 52, 26, INK)
    ellipse(cx - 168, 833, 45, 21, CREAM)
    ellipse(cx + 172, 836, 52, 26, INK)
    ellipse(cx + 172, 833, 45, 21, CREAM)
    for sx in (-1, 1):
        for tx in (-16, 0, 16):
            line(cx + sx * 168 + tx, 822, cx + sx * 168 + tx, 840, 4, INK, 0.7)

    # ---- ears (slightly flattened sideways: caught-red-handed ears)
    for sx in (-1, 1):
        base_x = cx + sx * 96
        tip = (cx + sx * 168, 196)
        polygon([(base_x - sx * 62, 330), tip, (base_x + sx * 66, 318)], INK)
        polygon([(base_x - sx * 50, 326), (tip[0] - sx * 8, tip[1] + 16),
                 (base_x + sx * 54, 316)], FUR)
        polygon([(base_x - sx * 26, 318), (tip[0] - sx * 26, tip[1] + 58),
                 (base_x + sx * 34, 310)], PINK)
        polygon([(base_x - sx * 14, 314), (tip[0] - sx * 34, tip[1] + 84),
                 (base_x + sx * 20, 308)], C("e87f8a"))

    # ---- head: big, round, cheeks
    ellipse(cx, 392, 178, 152, INK)
    ellipse(cx, 388, 169, 144, FUR)
    ellipse(cx - 118, 452, 66, 58, FUR)     # cheek fluff
    ellipse(cx + 118, 452, 66, 58, FUR)
    ellipse(cx - 96, 330, 78, 62, C("ffb85e"), 0.5)   # top light
    ellipse(cx + 118, 420, 44, 86, FUR_D, 0.45)       # side shade
    # forehead tabby 'M' stripes
    for dx, ln in [(-52, 40), (-18, 52), (18, 52), (52, 40)]:
        line(cx + dx, 258, cx + dx * 0.82, 258 + ln, 12, FUR_DD, 0.85)
    # cheek stripes
    for sx in (-1, 1):
        line(cx + sx * 150, 420, cx + sx * 104, 434, 11, FUR_DD, 0.8)
        line(cx + sx * 146, 458, cx + sx * 104, 462, 11, FUR_DD, 0.8)

    # ---- muzzle
    ellipse(cx - 40, 478, 52, 40, CREAM)
    ellipse(cx + 40, 478, 52, 40, CREAM)
    ellipse(cx, 508, 44, 30, CREAM)
    # tiny coffee moustache stain on the muzzle (more evidence)
    ellipse(cx + 58, 498, 12, 7, COFFEE, 0.7, rot=0.4)
    ellipse(cx + 70, 508, 6, 4, COFFEE, 0.65)
    # nose
    rounded_poly([(cx - 20, 458), (cx + 20, 458), (cx, 484)], 9, C("e87f8a"))
    ellipse(cx - 7, 464, 7, 4, C("ffc4c9"))
    # mouth: flat, tight, saying nothing (deadpan innocence)
    line(cx, 484, cx, 494, 5, INK)
    arc(cx - 17, 492, 17, 11, 0.08 * math.pi, 0.92 * math.pi, 5, INK)
    arc(cx + 17, 492, 17, 11, 0.08 * math.pi, 0.92 * math.pi, 5, INK)

    # ---- eyes: huge, wide, looking pointedly AWAY from the mug (up-left)
    for sx in (-1, 1):
        ex = cx + sx * 76
        ey = 392
        ellipse(ex, ey, 47, 54, INK)
        ellipse(ex, ey, 42, 49, C("ffffff"))
        ellipse(ex - 16, ey - 14, 30, 37, C("3f9e57"))     # iris, shifted away
        ellipse(ex - 16, ey - 12, 17, 27, C("1c1410"))     # pupil
        ellipse(ex - 25, ey - 32, 10, 13, C("ffffff"))     # highlights
        ellipse(ex - 5, ey + 6, 5, 7, C("ffffff"), 0.9)
        # upper eyelid line
        arc(ex, ey - 4, 44, 50, 1.08 * math.pi, 1.92 * math.pi, 7, INK)
    # raised innocent brows
    arc(cx - 76, 322, 40, 20, 1.12 * math.pi, 1.88 * math.pi, 8, FUR_DD)
    arc(cx + 76, 322, 40, 20, 1.12 * math.pi, 1.88 * math.pi, 8, FUR_DD)
    # blush of pure innocence
    ellipse(cx - 128, 470, 30, 16, PINK, 0.45, rot=0.25)
    ellipse(cx + 128, 470, 30, 16, PINK, 0.45, rot=-0.25)
    # whiskers
    for sx in (-1, 1):
        for dy, lift in [(-16, -26), (2, -4), (20, 20)]:
            pts = bezier((cx + sx * 58, 472 + dy), (cx + sx * 130, 466 + dy + lift * 0.4),
                         (cx + sx * 196, 462 + dy + lift), (cx + sx * 248, 458 + dy + lift * 1.25))
            stroke(pts, 4.5, C("fff6e8"), 0.95)


def draw_pawprints():
    """Coffee paw prints in the foreground: from the puddle, straight to
    the suspect, fading as they arrive. Drawn last so nothing covers them."""
    prints = [(548, 946, 1.1, -1.15, 0.92), (478, 972, 1.0, -0.95, 0.85),
              (414, 946, 0.92, -1.2, 0.78), (356, 968, 0.85, -1.0, 0.7)]
    for x, y, s, rot, alpha in prints:
        ellipse(x, y, 18 * s, 14 * s, COFFEE, alpha, rot=rot)
        for tx, ty in [(-18, -14), (0, -21), (18, -14)]:
            ca, sa = math.cos(rot), math.sin(rot)
            ellipse(x + (tx * ca - ty * sa) * s, y + (tx * sa + ty * ca) * s,
                    8 * s, 10.5 * s, COFFEE, alpha, rot=rot)


def write_png(path):
    # downscale 2x -> 1024 with a gentle vignette baked in
    rows = []
    for y in range(OUT):
        row = bytearray(OUT * 3)
        sy = y * SS
        dy = (y - OUT / 2) / (OUT / 2)
        for x in range(OUT):
            sx = x * SS
            dx = (x - OUT / 2) / (OUT / 2)
            vig = 1.0 - 0.13 * max(0.0, dx * dx + dy * dy - 0.55)
            o = x * 3
            for ch in range(3):
                s = (buf[(sy * W + sx) * 3 + ch] +
                     buf[(sy * W + sx + 1) * 3 + ch] +
                     buf[((sy + 1) * W + sx) * 3 + ch] +
                     buf[((sy + 1) * W + sx + 1) * 3 + ch])
                row[o + ch] = min(255, int(s * 0.25 * vig + 0.5))
        rows.append(b"\x00" + bytes(row))
    raw = b"".join(rows)

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff)

    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", OUT, OUT, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(raw, 9)) +
           chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    draw_background()
    draw_spill_and_mug()
    draw_cat()
    draw_pawprints()
    if os.path.isdir("/output"):
        target = "/output/entry.png"
    else:
        os.makedirs("output", exist_ok=True)
        target = os.path.join("output", "entry.png")
    size = write_png(target)
    print(f"wrote {target} ({size} bytes)")


if __name__ == "__main__":
    main()
