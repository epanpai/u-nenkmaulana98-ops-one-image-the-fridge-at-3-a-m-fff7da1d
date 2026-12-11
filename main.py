#!/usr/bin/env python3
"""One Image: The Fridge at 3 A.M. — entry program.

Writes one 1024x1024 PNG to /output/entry.png: the fridge door has just
opened at 3:00 and caught the cake mid-bite — fork in hand, a chunk of
itself on the fork, chocolate on its face — while the milk, pickles,
cheese, leftovers and carrot all freeze and stare. One frame, one joke,
no words carrying it.

Pure Python 3 stdlib: a small supersampling rasteriser (2x, box
downsample) plus a hand-rolled PNG encoder. Deterministic, no network,
no randomness, no secrets.
"""

import math
import os
import struct
import zlib

W = H = 1024
SS = 2                      # supersample factor for anti-aliased edges
SW, SH = W * SS, H * SS

INK = (23, 42, 58)          # outline colour used everywhere


def C(hexstr):
    h = hexstr.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


class Canvas:
    def __init__(self):
        self.px = bytearray(SW * SH * 3)

    # -- low level ------------------------------------------------------
    def _span(self, y, x0, x1, col, alpha=255):
        if y < 0 or y >= SH:
            return
        x0 = max(0, int(round(x0 * SS)))
        x1 = min(SW - 1, int(round(x1 * SS)))
        if x1 < x0:
            return
        base = (y * SW + x0) * 3
        n = x1 - x0 + 1
        if alpha >= 255:
            self.px[base:base + n * 3] = bytes(col) * n
        else:
            a = alpha / 255.0
            ia = 1.0 - a
            r, g, b = col
            px = self.px
            for i in range(base, base + n * 3, 3):
                px[i] = int(px[i] * ia + r * a)
                px[i + 1] = int(px[i + 1] * ia + g * a)
                px[i + 2] = int(px[i + 2] * ia + b * a)

    def vgrad(self, x0, y0, x1, y1, top, bottom):
        for yy in range(int(y0 * SS), int(y1 * SS)):
            t = (yy / SS - y0) / max(1.0, (y1 - y0))
            col = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
            self._span(yy, x0, x1, col)

    # -- shapes (logical 1024 coords) -----------------------------------
    def rect(self, x0, y0, x1, y1, col, alpha=255):
        for yy in range(int(y0 * SS), int(y1 * SS) + 1):
            self._span(yy, x0, x1, col, alpha)

    def ellipse(self, cx, cy, rx, ry, col, alpha=255):
        for yy in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
            dy = (yy / SS - cy) / ry
            if abs(dy) > 1:
                continue
            dx = rx * math.sqrt(1 - dy * dy)
            self._span(yy, cx - dx, cx + dx, col, alpha)

    def circle(self, cx, cy, r, col, alpha=255):
        self.ellipse(cx, cy, r, r, col, alpha)

    def rrect(self, x0, y0, x1, y1, r, col, alpha=255):
        self.rect(x0 + r, y0, x1 - r, y1, col, alpha)
        self.rect(x0, y0 + r, x1, y1 - r, col, alpha)
        for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                       (x0 + r, y1 - r), (x1 - r, y1 - r)):
            self.circle(cx, cy, r, col, alpha)

    def poly(self, pts, col, alpha=255):
        ys = [p[1] for p in pts]
        for yy in range(int(min(ys) * SS), int(max(ys) * SS) + 1):
            y = yy / SS
            xs = []
            for i in range(len(pts)):
                x_a, y_a = pts[i]
                x_b, y_b = pts[(i + 1) % len(pts)]
                if (y_a <= y < y_b) or (y_b <= y < y_a):
                    xs.append(x_a + (y - y_a) / (y_b - y_a) * (x_b - x_a))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self._span(yy, xs[i], xs[i + 1], col, alpha)

    def line(self, x0, y0, x1, y1, width, col, alpha=255):
        dist = math.hypot(x1 - x0, y1 - y0)
        steps = max(1, int(dist * SS / max(1.0, width * 0.4)))
        for i in range(steps + 1):
            t = i / steps
            self.circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t,
                        width / 2, col, alpha)

    def curve(self, pts, width, col, alpha=255):
        for i in range(len(pts) - 1):
            self.line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1],
                      width, col, alpha)

    def arc(self, cx, cy, rx, ry, a0, a1, width, col, alpha=255):
        steps = max(8, int(abs(a1 - a0) * max(rx, ry) / 4))
        prev = None
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
            if prev:
                self.line(prev[0], prev[1], p[0], p[1], width, col, alpha)
            prev = p

    # -- outlined variants ----------------------------------------------
    def oellipse(self, cx, cy, rx, ry, col, ow=6):
        self.ellipse(cx, cy, rx + ow / 2, ry + ow / 2, INK)
        self.ellipse(cx, cy, rx - ow / 2, ry - ow / 2, col)

    def ocircle(self, cx, cy, r, col, ow=6):
        self.oellipse(cx, cy, r, r, col, ow)

    def orrect(self, x0, y0, x1, y1, r, col, ow=6):
        self.rrect(x0 - ow / 2, y0 - ow / 2, x1 + ow / 2, y1 + ow / 2,
                   r + ow / 2, INK)
        self.rrect(x0 + ow / 2, y0 + ow / 2, x1 - ow / 2, y1 - ow / 2,
                   max(1, r - ow / 2), col)

    def opoly(self, pts, col, ow=6):
        self.poly(pts, col)
        for i in range(len(pts)):
            a, b = pts[i], pts[(i + 1) % len(pts)]
            self.line(a[0], a[1], b[0], b[1], ow, INK)

    # -- output ----------------------------------------------------------
    def downsample(self):
        out = bytearray(W * H * 3)
        px, ss = self.px, SS
        for y in range(H):
            for x in range(W):
                r = g = b = 0
                for dy in range(ss):
                    base = ((y * ss + dy) * SW + x * ss) * 3
                    for dx in range(ss):
                        i = base + dx * 3
                        r += px[i]; g += px[i + 1]; b += px[i + 2]
                o = (y * W + x) * 3
                n = ss * ss
                out[o] = r // n; out[o + 1] = g // n; out[o + 2] = b // n
        return bytes(out)


def png_bytes(rgb):
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


# ----------------------------------------------------------------------
# Faces: every witness stares at the cake; the cake stares at YOU.
# ----------------------------------------------------------------------
def eyes(cv, cx, cy, gap, r, look_x, look_y, lid=0.0):
    for s in (-1, 1):
        ex = cx + s * gap
        cv.oellipse(ex, cy, r, r * 1.18, (255, 255, 255), ow=5)
        cv.circle(ex + look_x, cy + look_y, r * 0.42, INK)
        cv.circle(ex + look_x - r * 0.14, cy + look_y - r * 0.16,
                  r * 0.13, (255, 255, 255))
        if lid > 0:  # sleepy upper lid
            cv.ellipse(ex, cy - r * 1.18 + lid, r + 3, lid, C("#f4e3c2"))


def brow(cv, cx, cy, w, tilt):
    cv.line(cx - w, cy + tilt, cx + w, cy - tilt, 7, INK)


SEG = {  # seven-segment map for the little clock display
    "3": "abgcd", "0": "abcdef",
}
SEG_RECT = {
    "a": (2, 0, 16, 4), "b": (16, 2, 20, 14), "c": (16, 18, 20, 30),
    "d": (2, 28, 16, 32), "e": (0, 18, 4, 30), "f": (0, 2, 4, 14),
    "g": (2, 14, 16, 18),
}


def digit(cv, x, y, ch, col, scale=1.0):
    for s in SEG[ch]:
        a, b, c, d = SEG_RECT[s]
        cv.rect(x + a * scale, y + b * scale, x + c * scale, y + d * scale, col)


def draw():
    cv = Canvas()

    # Dark kitchen around the fridge.
    cv.vgrad(0, 0, W, H, C("#0a0f24"), C("#1d2c4e"))
    for sx, sy, sr in ((70, 120, 3), (950, 90, 3), (60, 420, 2),
                       (965, 520, 2), (90, 760, 2), (945, 830, 3)):
        cv.circle(sx, sy, sr, C("#cfe0ff"), alpha=160)
    cv.ellipse(512, 990, 430, 34, C("#060a18"), alpha=170)  # floor shadow

    # Fridge body + open interior.
    cv.orrect(128, 34, 896, 986, 34, C("#d7e5ee"), ow=8)
    cv.vgrad(172, 92, 852, 942, C("#dff3f2"), C("#8fc3d2"))
    cv.rrect(172, 92, 852, 942, 22, C("#dff3f2"), alpha=0)  # keep corners
    # inner wall shading at the sides
    cv.rect(172, 92, 206, 942, C("#6fa8bc"), alpha=110)
    cv.rect(818, 92, 852, 942, C("#6fa8bc"), alpha=110)
    cv.rrect(172, 92, 852, 942, 22, INK, alpha=0)

    # Digital clock on the top frame: 3:00.
    cv.orrect(442, 44, 582, 84, 10, C("#101c2e"), ow=5)
    glow = C("#7df0ff")
    digit(cv, 462, 49, "3", glow, 0.95)
    cv.circle(500, 58, 3.4, glow); cv.circle(500, 72, 3.4, glow)
    digit(cv, 514, 49, "0", glow, 0.95)
    digit(cv, 546, 49, "0", glow, 0.95)

    # Bulb + warm glow + spotlight cone onto the cake.
    for r, a in ((230, 26), (170, 34), (115, 44), (70, 60)):
        cv.circle(512, 128, r, C("#ffe9a8"), alpha=a)
    cv.poly([(512, 132), (268, 668), (756, 668)], C("#ffedb5"), alpha=52)
    cv.orrect(492, 96, 532, 118, 6, C("#9fb6c4"), ow=5)
    cv.ocircle(512, 140, 24, C("#fff3b0"), ow=5)
    for ang in (-2.6, -2.0, -1.2, -0.55, 0.0 + 3.14):
        pass
    for dx, dy in ((-52, 18), (52, 18), (-38, 44), (38, 44)):
        cv.line(512 + dx * 0.72, 140 + dy * 0.72, 512 + dx, 140 + dy,
                6, C("#ffd968"))

    # Shelves.
    for sy in (322, 668, 896):
        cv.rect(186, sy, 838, sy + 12, C("#eaf7f7"))
        cv.line(186, sy + 12, 838, sy + 12, 5, C("#5d93a8"))

    # ---- top shelf witnesses -----------------------------------------
    # Milk carton, nightcap on, caught standing guard.
    cv.opoly([(238, 322), (238, 196), (282, 158), (330, 196), (330, 322)],
             C("#fdfdf8"), ow=6)
    cv.poly([(238, 196), (282, 158), (330, 196)], C("#4d9fd6"))
    cv.line(238, 196, 330, 196, 5, INK)
    cv.rect(238, 262, 330, 300, C("#4d9fd6"))
    cv.circle(284, 281, 13, C("#ffffff"))
    cv.circle(284, 281, 7, C("#4d9fd6"))
    eyes(cv, 284, 232, 24, 15, 6, 7, lid=7)
    cv.line(272, 256, 296, 256, 6, INK)                    # flat mouth
    cv.opoly([(248, 170), (320, 170), (306, 140), (262, 132), (232, 150)],
             C("#7a5fd0"), ow=5)                            # droopy nightcap
    cv.ocircle(228, 154, 13, C("#ffe9a8"), ow=4)           # cap pompom
    cv.line(330, 272, 368, 244, 13, INK)                   # pointing arm
    cv.circle(372, 242, 10, C("#fdfdf8"))

    # Pickle jar, pickles pressed to the glass, pointing too.
    cv.orrect(688, 178, 812, 322, 20, C("#cfe8d8"), ow=6)
    for px_, py_ in ((720, 262), (754, 268), (786, 260)):
        cv.oellipse(px_, py_, 17, 46, C("#4e9b47"), ow=4)
        cv.ellipse(px_ - 5, py_ - 16, 5, 18, C("#79c46d"))
        cv.circle(px_ + 4, py_ + 14, 3, C("#79c46d"))
    cv.orrect(680, 150, 820, 184, 10, C("#d64545"), ow=6)
    for gx in range(700, 812, 22):
        cv.line(gx, 156, gx, 178, 5, C("#a83232"))
    eyes(cv, 750, 222, 27, 16, -7, 8)
    cv.ellipse(750, 252, 10, 13, INK)                      # little "o"
    cv.line(688, 276, 648, 250, 13, INK)
    cv.circle(644, 248, 10, C("#cfe8d8"))

    # One egg in an egg cup, centre top, half asleep.
    cv.oellipse(512, 248, 38, 48, C("#fff6e8"), ow=6)
    cv.poly([(466, 282), (558, 282), (540, 312), (484, 312)], C("#e8834d"))
    cv.line(466, 282, 558, 282, 6, INK)
    cv.line(466, 282, 484, 312, 6, INK); cv.line(558, 282, 540, 312, 6, INK)
    cv.line(512, 312, 512, 322, 8, INK)
    cv.line(488, 322, 536, 322, 7, INK)
    eyes(cv, 512, 250, 17, 12, 0, 6, lid=8)
    cv.ellipse(512, 276, 7, 9, INK)

    # ---- THE CAKE, caught --------------------------------------------
    # Plate.
    cv.oellipse(512, 664, 282, 40, C("#f4f9fb"), ow=6)
    cv.ellipse(512, 658, 238, 30, C("#d9e9ee"))

    # Body layers.
    cv.orrect(304, 448, 720, 652, 26, C("#f6c177"), ow=7)
    cv.rect(312, 560, 712, 596, C("#fff1d6"))              # cream stripe
    cv.rect(312, 596, 712, 644, C("#f2a7bb"))              # pink layer
    cv.line(312, 560, 712, 560, 5, C("#d98a4b"))
    cv.line(312, 596, 712, 596, 5, C("#d98a4b"))

    # Chocolate frosting top + drips.
    cv.oellipse(512, 450, 212, 52, C("#6b3a26"), ow=7)
    cv.ellipse(512, 442, 178, 38, C("#7d4630"))
    for dx, dl in ((330, 44), (386, 66), (452, 40), (522, 62),
                   (592, 42), (652, 58)):
        cv.ellipse(dx, 462 + dl / 2, 26, dl / 2 + 16, C("#6b3a26"))
    cv.rect(308, 448, 716, 486, C("#6b3a26"))
    cv.ellipse(512, 450, 212, 52, C("#6b3a26"))
    cv.ellipse(512, 442, 178, 38, C("#7d4630"))
    # sprinkles
    sprinkles = [(392, 428, "#ffd93d"), (452, 414, "#6ee7c8"),
                 (516, 430, "#ff8fab"), (470, 452, "#8ec5ff"),
                 (556, 414, "#ffd93d"), (420, 456, "#ff8fab"),
                 (596, 448, "#6ee7c8")]
    for sx, sy, sc in sprinkles:
        cv.line(sx - 9, sy + 5, sx + 9, sy - 5, 7, C(sc))

    # The bite: scallops bitten out of the top-right, sponge showing.
    for bx, by, br in ((716, 450, 44), (684, 420, 37), (728, 500, 40)):
        cv.circle(bx, by, br, C("#bcdde3"))                # cut out
        cv.circle(bx, by, br - 5, C("#ffe3ae"))            # sponge rim
        cv.circle(bx + 13, by - 5, br - 14, C("#bcdde3"))  # hollow it
        cv.arc(bx, by, br, br, math.radians(105), math.radians(255), 6, INK)

    # Cherry, knocked sideways by the commotion.
    cv.curve([(404, 402), (418, 372), (442, 360)], 7, C("#4e7a3a"))
    cv.ocircle(398, 414, 27, C("#d92b3a"), ow=6)
    cv.circle(388, 404, 8, C("#ff9aa5"))

    # Guilty face: eyes locked on the viewer, chocolate round the mouth.
    cv.arc(446, 512, 34, 22, math.radians(200), math.radians(340), 8, INK)
    cv.arc(578, 512, 34, 22, math.radians(200), math.radians(340), 8, INK)
    eyes(cv, 512, 540, 66, 34, 13, -6)
    cv.ellipse(512, 612, 34, 24, C("#6b3a26"), alpha=200)  # chocolate smear
    cv.oellipse(512, 608, 17, 21, C("#8a3b2e"), ow=5)      # "o" mouth
    cv.ellipse(512, 618, 10, 8, C("#e2725b"))
    cv.ellipse(398, 596, 26, 15, C("#ff9eb5"), alpha=190)  # cheeks
    cv.ellipse(626, 596, 26, 15, C("#ff9eb5"), alpha=190)
    cv.circle(548, 636, 7, C("#6b3a26"))                   # drip on chin
    cv.circle(476, 640, 5, C("#6b3a26"))

    # Right arm holding the fork — with a chunk of itself on it.
    cv.curve([(712, 592), (772, 556), (796, 506)], 17, INK)
    cv.circle(798, 500, 15, C("#f6c177"))
    cv.line(798, 506, 826, 424, 11, C("#c7d3da"))
    cv.line(798, 506, 826, 424, 5, C("#8fa5b2"))
    for tx in (-16, 0, 16):
        cv.line(826 + tx, 428, 830 + tx, 392, 7, C("#c7d3da"))
    cv.opoly([(792, 402), (868, 402), (868, 344), (792, 376)],
             C("#f6c177"), ow=6)                            # the chunk
    cv.poly([(792, 376), (868, 344), (868, 368), (792, 398)], C("#6b3a26"))
    cv.line(792, 390, 868, 390, 6, C("#f2a7bb"))
    # Left arm shrugging: "who, me?"
    cv.curve([(312, 592), (252, 566), (232, 516)], 17, INK)
    cv.circle(230, 508, 15, C("#f6c177"))

    # Freeze lines + crumbs.
    for lx, ly, ang in ((238, 420, 0.5), (262, 372, 0.9), (786, 330, -0.6)):
        cv.line(lx, ly, lx + 44 * math.cos(ang), ly - 44 * math.sin(ang),
                7, C("#ffffff"), alpha=210)
    for cx_, cy_, cr in ((356, 676, 8), (420, 686, 6), (640, 682, 7),
                         (700, 672, 5), (512, 690, 6)):
        cv.circle(cx_, cy_, cr, C("#6b3a26"))

    # ---- bottom shelf witnesses ---------------------------------------
    # Cheese wedge.
    cv.opoly([(216, 896), (216, 786), (384, 896)], C("#ffcf4d"), ow=6)
    for hx, hy, hr in ((262, 856, 17), (316, 878, 12), (248, 812, 10)):
        cv.circle(hx, hy, hr, C("#e8a93d"))
    eyes(cv, 272, 838, 21, 14, 7, -8)
    cv.line(258, 868, 288, 862, 6, INK)

    # Leftover tub, lid ajar, spaghetti escaping.
    cv.orrect(428, 792, 612, 896, 16, C("#e8f2f0"), ow=6)
    cv.rect(436, 836, 604, 888, C("#f4d35e"))
    for i in range(5):
        cv.arc(470 + i * 26, 846, 20, 13, math.pi, 2 * math.pi, 7,
               C("#e0a83e"))
    cv.opoly([(420, 792), (560, 748), (612, 778), (470, 818)],
             C("#b8d8dc"), ow=6)                            # lid slid open
    eyes(cv, 520, 862, 26, 15, 0, -9)
    cv.ellipse(520, 888, 9, 7, INK)

    # Carrot, greens up like it just woke.
    cv.opoly([(668, 800), (748, 800), (708, 896)], C("#f07f3c"), ow=6)
    for gx, gy in ((682, 800), (708, 792), (734, 800)):
        cv.curve([(gx, gy), (gx - 8, gy - 34), (gx - 20, gy - 52)],
                 10, C("#4e9b47"))
    cv.line(688, 842, 724, 838, 6, C("#c95f24"))
    cv.line(696, 868, 720, 866, 6, C("#c95f24"))
    eyes(cv, 708, 824, 19, 13, -6, -8)
    cv.ellipse(708, 850, 8, 10, INK)

    # A stray pea rolling away from the scene, bottom right.
    cv.ocircle(796, 876, 21, C("#79c46d"), ow=5)
    eyes(cv, 796, 872, 9, 7, -3, -4)
    cv.arc(796, 876, 34, 34, math.radians(200), math.radians(320),
           5, C("#ffffff"), alpha=170)

    # Door frame front edge + handle, so it reads as an open fridge.
    cv.rrect(128, 34, 896, 986, 34, INK, alpha=0)
    cv.line(128, 986, 896, 986, 8, INK)
    cv.orrect(856, 430, 884, 640, 14, C("#9fb6c4"), ow=5)

    # Vignette: dark kitchen corners closing in.
    for r, a in ((760, 40), (700, 40)):
        pass
    cv.rect(0, 0, W, 26, C("#05081a"), alpha=120)
    cv.rect(0, H - 26, W, H, C("#05081a"), alpha=120)

    return cv


def main():
    data = png_bytes(draw().downsample())
    assert len(data) <= 1024 * 1024, f"PNG too big: {len(data)} bytes"
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    with open(path, "wb") as f:
        f.write(data)
    print(f"wrote {path}: {W}x{H} PNG, {len(data)} bytes")


if __name__ == "__main__":
    main()
