"""Kon doodle icons v2 - white hand-drawn line icons, animated GIF 128x128.

    python tools/make_doodle_icons.py          -> writes assets/icons/<name>.gif  (+ doodle_pack/ with previews)

Style = the sample pack: thin white strokes, round ends, transparent background.
* every icon STAYS in its place - no shake / drift / rotation of the whole icon
* a slow, smooth hand-drawn "boil" runs through the lines (30 frames, perfect loop) and
  each icon has its own small in-place animation (hands tick, sparks twinkle, flag waves ...)
* the six approved samples (ban, menu, minus, play, plus, signal) are never overwritten.
"""
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "icons"
PACK = ROOT / "doodle_pack"
KEEP = {"ban", "menu", "minus", "play", "plus", "signal"}     # approved samples - untouched

S, K = 512, 5.12                       # canvas 512px, drawing space 0..100
SIZE, FRAMES, MS = 128, 30, 40         # 30 frames x 40 ms = 1.2 s seamless loop
TAU = 2 * math.pi
W = (255, 255, 255, 255)
RED = (255, 88, 96, 255)
BLUE = (88, 152, 255, 255)
GREEN = (84, 214, 124, 255)
YEL = (255, 208, 96, 255)


def al(col, k):
    return col[:3] + (int(255 * max(0.0, min(1.0, k))),)


def pw(t, ph=0.0):
    """smooth 0..1..0 pulse, exactly one cycle per loop"""
    return 0.5 - 0.5 * math.cos(TAU * (t + ph))


# ------------------------------------------------------------------ geometry helpers (0..100 space)
def circ(cx, cy, r, n=48):
    return [(cx + r * math.cos(TAU * i / n), cy + r * math.sin(TAU * i / n)) for i in range(n + 1)]


def ell(cx, cy, rx, ry, a0=0, a1=360, n=40):
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
             cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def arc(cx, cy, r, a0, a1, n=28):
    return ell(cx, cy, r, r, a0, a1, n)


def bez(p0, p1, p2, p3, n=18):
    out = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        out.append((u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0],
                    u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]))
    return out


def chain(*segs):
    out = []
    for s in segs:
        s = list(s)
        if out and s and math.hypot(s[0][0] - out[-1][0], s[0][1] - out[-1][1]) < 0.5:
            s = s[1:]
        out += s
    return out


def rr(x0, y0, x1, y1, r):
    pts = (arc(x1 - r, y0 + r, r, -90, 0, 8) + arc(x1 - r, y1 - r, r, 0, 90, 8)
           + arc(x0 + r, y1 - r, r, 90, 180, 8) + arc(x0 + r, y0 + r, r, 180, 270, 8))
    return pts + [pts[0]]


def rot(pts, cx, cy, deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return [(cx + (x - cx) * c - (y - cy) * s, cy + (x - cx) * s + (y - cy) * c) for x, y in pts]


def star(cx, cy, R, r, n=5, off=-90):
    return [(cx + (R if i % 2 == 0 else r) * math.cos(math.radians(off + i * 180 / n)),
             cy + (R if i % 2 == 0 else r) * math.sin(math.radians(off + i * 180 / n))) for i in range(2 * n)]


def smooth(pts, it=3):
    """Chaikin corner cutting on a closed polygon -> soft hand-drawn blob"""
    for _ in range(it):
        out = []
        for i in range(len(pts)):
            a, b = pts[i], pts[(i + 1) % len(pts)]
            out += [(0.75 * a[0] + 0.25 * b[0], 0.75 * a[1] + 0.25 * b[1]),
                    (0.25 * a[0] + 0.75 * b[0], 0.25 * a[1] + 0.75 * b[1])]
        pts = out
    return pts + [pts[0]]


def mirror(pts):
    return [(100 - x, y) for x, y in pts]


def shift(pts, dx, dy):
    return [(x + dx, y + dy) for x, y in pts]


# ------------------------------------------------------------------ canvas
class Cv:
    def __init__(self, t):
        self.im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.im)
        self.t = t
        self.a = TAU * t
        self.amp = 0.7

    def tp(self, p):
        """hand-drawn boil: a slow travelling ripple in the line positions. Pure wiggle - no global move."""
        x, y = p
        A, a = self.amp, self.a
        dx = A * math.sin(0.10 * y + a) + 0.5 * A * math.sin(0.23 * x - a + 1.3)
        dy = A * math.sin(0.10 * x + a + 2.1) + 0.5 * A * math.sin(0.23 * y - a + 3.4)
        return ((x + dx) * K, (y + dy) * K)

    def s(self, pts, w=3.4, col=W, closed=False):
        P = [self.tp(p) for p in pts]
        if closed:
            P.append(P[0])
        wp = max(2, int(w * K))
        self.d.line(P, fill=col, width=wp, joint="curve")
        rad = wp / 2
        for x, y in ([P[0], P[-1]] if len(P) > 2 else P):
            self.d.ellipse((x - rad, y - rad, x + rad, y + rad), fill=col)

    def f(self, pts, col=W):
        self.d.polygon([self.tp(p) for p in pts], fill=col)

    def dot(self, x, y, r=3.0, col=W):
        self.f(circ(x, y, r, 18), col)

    def spark(self, x, y, size=7, ph=0.0, col=W):
        """4-point twinkle that grows / shrinks on the spot"""
        k = 0.25 + 0.75 * pw(self.t, ph)
        s = size * k
        self.s([(x, y - s), (x, y + s)], 2.6, col)
        self.s([(x - s, y), (x + s, y)], 2.6, col)

    def head(self, tip, d, L=11, spread=38, w=3.4, col=W):
        """arrow head at `tip` pointing along d"""
        ang = math.atan2(d[1], d[0])
        pts = []
        for sg in (1, -1):
            b = ang + math.pi + sg * math.radians(spread)
            pts.append((tip[0] + L * math.cos(b), tip[1] + L * math.sin(b)))
        self.s([pts[0], tip, pts[1]], w, col)


# ------------------------------------------------------------------ shared shapes
def person(c, cx=50, cy=32, r=13, base=86, sh=26):
    c.s(circ(cx, cy, r))
    c.s(arc(cx, base, sh, 180, 360))


def shield_path():
    return chain([(50, 12)], [(50, 12), (82, 24)], bez((82, 24), (82, 60), (70, 78), (50, 90)),
                 bez((50, 90), (30, 78), (18, 60), (18, 24)), [(18, 24), (50, 12)])


def heart_pts(dx=0, dy=0, s=1.0):
    p = chain(bez((50, 88), (8, 56), (14, 22), (36, 22)), bez((36, 22), (46, 22), (50, 30), (50, 34)),
              bez((50, 34), (50, 30), (54, 22), (64, 22)), bez((64, 22), (86, 22), (92, 56), (50, 88)))
    return [(50 + (x - 50) * s + dx, 50 + (y - 50) * s + dy) for x, y in p]


def sp4(cx, cy, R, k=1.0):
    R *= k
    r = R * 0.26
    return [(cx + (R if i % 2 == 0 else r) * math.cos(math.radians(-90 + i * 45)),
             cy + (R if i % 2 == 0 else r) * math.sin(math.radians(-90 + i * 45))) for i in range(8)]


# ------------------------------------------------------------------ the icons: i_<name>(c, t)
def i_bell_ring(c, t):
    c.s(chain(bez((50, 18), (32, 18), (34, 46), (24, 66)), [(24, 66), (76, 66)],
              bez((76, 66), (66, 46), (68, 18), (50, 18))))
    c.dot(50, 12, 3)
    c.s(arc(50, 74, 7, 15, 165, 10))
    for k, (a0, a1) in enumerate(((-55, -15), (165, 205))):
        for j, r in enumerate((30, 40)):
            c.s(arc(50, 44, r, a0, a1, 10), 3.0, al(W, 0.2 + 0.8 * pw(t, -0.18 * j)))


def i_bolt(c, t):
    c.s([(58, 10), (26, 56), (47, 56), (40, 90), (76, 40), (54, 40)], closed=True)
    c.spark(80, 20, 7, 0.0)
    c.spark(20, 80, 5, 0.5)


def i_check(c, t):
    c.s([(18, 52), (40, 74), (84, 26)], 4.6)
    c.spark(22, 26, 6, 0.0)
    c.spark(84, 70, 5, 0.5)


def i_check_outline(c, t):
    c.s(circ(50, 50, 35))
    c.s([(32, 52), (45, 65), (70, 36)], 4.2)


def i_cross(c, t):
    c.s([(24, 24), (76, 76)], 4.6)
    c.s([(76, 24), (24, 76)], 4.6)
    c.spark(82, 16, 5, 0.2)


def i_cross_filled(c, t):
    c.s(rr(14, 14, 86, 86, 14))
    c.s([(33, 33), (67, 67)], 4.2)
    c.s([(67, 33), (33, 67)], 4.2)


def i_clock(c, t):
    a = TAU * t
    c.s(circ(50, 50, 36))
    for k in range(12):
        an = math.radians(k * 30)
        c.s([(50 + 30 * math.sin(an), 50 - 30 * math.cos(an)), (50 + 33 * math.sin(an), 50 - 33 * math.cos(an))], 2.4)
    c.s([(50, 50), (50 + 25 * math.sin(a), 50 - 25 * math.cos(a))], 3)
    c.s([(50, 50), (50 + 16 * math.sin(a / 12 + 0.8), 50 - 16 * math.cos(a / 12 + 0.8))], 3.6)
    c.dot(50, 50, 3)


def i_coins(c, t):
    c.s(circ(38, 62, 26))
    c.s(circ(38, 62, 17))
    c.s(star(38, 62, 8, 3.4), 2.6, closed=True)
    c.s(arc(62, 38, 24, -140, 30, 18))
    c.s(arc(62, 38, 15, -140, 30, 12), 2.6)
    c.spark(86, 76, 6, 0.3)
    c.spark(20, 22, 5, 0.7)


def i_crown(c, t):
    c.s([(14, 68), (10, 32), (32, 50), (50, 20), (68, 50), (90, 32), (86, 68)], closed=False)
    c.s([(14, 68), (86, 68)])
    c.s([(18, 80), (82, 80)])
    for x, y, ph in ((10, 26, 0.0), (50, 14, 0.33), (90, 26, 0.66)):
        c.s(circ(x, y, 3.5, 14), 2.6)
        c.dot(x, y, 1.2 + 1.4 * pw(t, ph), al(W, 0.9))


def i_diamond(c, t):
    c.s([(28, 22), (72, 22), (92, 42), (50, 86), (8, 42)], closed=True)
    c.s([(8, 42), (92, 42)])
    c.s([(28, 22), (38, 42), (50, 86)], 3)
    c.s([(72, 22), (62, 42), (50, 86)], 3)
    c.s([(38, 42), (50, 22), (62, 42)], 3)
    c.spark(90, 14, 6, 0.0)


def i_edit(c, t):
    c.s([(64, 16), (82, 34), (36, 80), (14, 86), (20, 64)], closed=True)
    c.s([(54, 26), (72, 44)])
    c.s([(20, 64), (36, 80)], 2.6)
    c.s(chain(bez((46, 90), (56, 80), (62, 98), (72, 88)), bez((72, 88), (78, 82), (84, 86), (90, 86))), 3)


def i_fast_forward(c, t):
    c.s(chain([(18, 26), (46, 50), (18, 74)]), 3.6)
    c.s(chain([(48, 26), (76, 50), (48, 74)]), 3.6)
    c.s([(86, 26), (86, 74)], 3.6)


def i_rewind(c, t):
    c.s([(82, 26), (54, 50), (82, 74)], 3.6)
    c.s([(52, 26), (24, 50), (52, 74)], 3.6)
    c.s([(14, 26), (14, 74)], 3.6)


def i_fire(c, t):
    k = pw(t, 0.0)
    c.s(chain(bez((50, 8), (70, 30), (86, 46), (78, 68)), bez((78, 68), (74, 86), (58, 92), (50, 92)),
              bez((50, 92), (38, 92), (20, 86), (22, 66)), bez((22, 66), (22, 52), (32, 46), (36, 34)),
              bez((36, 34), (42, 44), (46, 48), (48, 46)), bez((48, 46), (56, 34), (52, 20), (50, 8))))
    top = 60 - 4 * k
    c.s(chain(bez((50, top), (62, 72), (60, 84), (50, 84)), bez((50, 84), (40, 84), (38, 72), (50, top))), 3)
    for i, (x, ph) in enumerate(((82, 0.0), (16, 0.45), (88, 0.7))):
        p = (t + ph) % 1
        c.dot(x, 40 - 26 * p, 2.2, al(W, math.sin(math.pi * p)))


def i_folder(c, t):
    c.s([(10, 80), (10, 22), (38, 22), (46, 32), (90, 32), (90, 80)], closed=True)
    c.s([(10, 48), (90, 48)], 3)
    c.s([(24, 62), (50, 62)], 2.8)
    c.spark(78, 62, 5, 0.1)


def i_gamepad(c, t):
    c.s(chain(bez((26, 28), (8, 30), (6, 60), (10, 72)), bez((10, 72), (16, 82), (26, 78), (30, 68)),
              [(30, 68), (70, 68)], bez((70, 68), (74, 78), (84, 82), (90, 72)),
              bez((90, 72), (94, 60), (92, 30), (74, 28)), [(74, 28), (26, 28)]))
    c.s([(28, 40), (28, 56)], 3.4)
    c.s([(20, 48), (36, 48)], 3.4)
    c.s(circ(68, 42, 4.2, 20), 3)
    c.s(circ(78, 52, 4.2, 20), 3)
    c.dot(68, 42, 1.2 + 2.2 * pw(t, 0.0))
    c.dot(78, 52, 1.2 + 2.2 * pw(t, 0.5))


def i_gift(c, t):
    c.s(rr(18, 46, 82, 86, 4))
    c.s(rr(12, 34, 88, 46, 3))
    c.s([(50, 34), (50, 86)], 3)
    c.s(chain(bez((50, 34), (36, 12), (20, 24), (50, 34))))
    c.s(chain(bez((50, 34), (64, 12), (80, 24), (50, 34))))
    c.spark(88, 18, 6, 0.0)


def i_gift_box(c, t):
    c.s(rr(18, 48, 82, 86, 4))
    c.s([(18, 48), (8, 32), (46, 32), (50, 48)], closed=False)
    c.s([(50, 48), (54, 32), (92, 32), (82, 48)])
    c.s([(40, 60), (60, 60)], 3)
    c.s([(42, 68), (58, 68)], 2.6)
    c.spark(50, 14, 7, 0.0)


def i_grid(c, t):
    for r in range(3):
        for q in range(3):
            x, y = 12 + q * 28, 12 + r * 28
            col = al(W, 0.35 + 0.65 * pw(t, (r * 3 + q) / 9.0)) if (r, q) == (1, 1) else W
            c.s(rr(x, y, x + 22, y + 22, 4), 3.2, col)


def i_headset(c, t):
    c.s(arc(50, 52, 32, 180, 360))
    c.s(rr(14, 50, 28, 78, 6))
    c.s(rr(72, 50, 86, 78, 6))
    c.s(chain(bez((80, 78), (80, 92), (66, 92), (52, 88))))
    c.s(circ(48, 88, 4, 14), 3)


def i_heart(c, t):
    c.s(heart_pts())
    c.s([(26, 38), (30, 32)], 3)
    c.spark(84, 18, 6, 0.0)


def i_heart_broken(c, t):
    zig = [(50, 34), (44, 46), (55, 56), (45, 68), (50, 88)]
    lobe_l = chain(bez((50, 88), (8, 56), (14, 22), (36, 22)), bez((36, 22), (46, 22), (50, 30), (50, 34)))
    lobe_r = chain(bez((50, 34), (50, 30), (54, 22), (64, 22)), bez((64, 22), (86, 22), (92, 56), (50, 88)))
    c.s(shift(lobe_l + zig[1:], -3, 0))
    c.s(shift(lobe_r + zig[::-1][1:], 3, 0))
    c.spark(86, 14, 5, 0.0)


def i_help(c, t):
    c.s(circ(50, 50, 36))
    c.s(arc(50, 40, 11, 180, 420) + [(50, 60)])
    c.dot(50, 71, 3 + 0.8 * pw(t))


def i_hide(c, t):
    c.s(bez((8, 44), (28, 70), (72, 70), (92, 44)))
    for x, y0, y1 in ((24, 58, 70), (50, 63, 77), (76, 58, 70)):
        c.s([(x, y0), (x, y1)], 3)


def i_home(c, t):
    c.s([(10, 52), (50, 18), (90, 52)])
    c.s([(22, 46), (22, 84), (78, 84), (78, 46)])
    c.s([(66, 34), (66, 20), (76, 20), (76, 42)])
    c.s(chain([(42, 84), (42, 66)], arc(50, 66, 8, 180, 360, 10), [(58, 66), (58, 84)]))
    for i in range(2):
        p = (t + i * 0.5) % 1
        c.dot(71 + 4 * math.sin(6 * p), 14 - 10 * p, 2.0 + p, al(W, math.sin(math.pi * p)))


def i_hourglass(c, t):
    c.s([(26, 14), (74, 14)])
    c.s([(26, 86), (74, 86)])
    c.s([(32, 14), (32, 34), (50, 50), (32, 66), (32, 86)], 3.2)
    c.s([(68, 14), (68, 34), (50, 50), (68, 66), (68, 86)], 3.2)
    c.s([(40, 30), (60, 30)], 2.8)
    c.s([(38, 80), (62, 80)], 2.8)
    c.s([(44, 74), (56, 74)], 2.8)
    for i in range(3):
        p = (t + i / 3.0) % 1
        c.dot(50, 46 + 26 * p, 1.8, al(W, math.sin(math.pi * p)))


def i_image(c, t):
    c.s(rr(10, 18, 90, 82, 8))
    c.s(circ(68, 38, 6))
    for k in range(8):
        a = math.radians(k * 45)
        r0, r1 = 10, 10 + 3 * (0.4 + 0.6 * pw(t, k / 8.0))
        c.s([(68 + r0 * math.cos(a), 38 + r0 * math.sin(a)), (68 + r1 * math.cos(a), 38 + r1 * math.sin(a))], 2.2)
    c.s([(16, 74), (38, 46), (52, 62), (62, 52), (84, 74)])


def i_info(c, t):
    c.s(circ(50, 50, 36))
    c.dot(50, 32, 3 + 0.8 * pw(t))
    c.s([(50, 44), (50, 70)], 4)


def i_leaf(c, t):
    c.s(chain(bez((18, 84), (8, 40), (48, 12), (88, 12)), bez((88, 12), (92, 56), (58, 88), (18, 84))))
    c.s([(18, 84), (64, 36)])
    c.s([(38, 62), (38, 46)], 2.8)
    c.s([(52, 48), (68, 48)], 2.8)
    c.s([(8, 94), (18, 84)])


def _light(c, t, col):
    c.s(circ(50, 50, 28))
    c.f(circ(50, 50, 17, 36), col)
    c.s(circ(50, 50, 38, 44), 2.6, al(col, 0.15 + 0.85 * pw(t)))
    c.dot(43, 43, 3, (255, 255, 255, 200))


def i_light_green(c, t):
    _light(c, t, GREEN)


def i_light_red(c, t):
    _light(c, t, RED)


def i_link(c, t):
    c.s(rot(rr(8, 56, 58, 76, 10), 33, 66, -45))
    c.s(rot(rr(42, 24, 92, 44, 10), 67, 34, -45))
    c.s([(40, 60), (60, 40)], 3)
    c.spark(84, 82, 5, 0.0)


def i_lock(c, t):
    c.s(rr(24, 44, 76, 86, 8))
    c.s(chain([(34, 44), (34, 32)], arc(50, 32, 16, 180, 360), [(66, 32), (66, 44)]))
    c.s(circ(50, 60, 5, 18), 3)
    c.s([(50, 65), (50, 75)], 3)


def i_unlock(c, t):
    c.s(rr(24, 44, 76, 86, 8))
    c.s(chain([(34, 44), (34, 30)], arc(50, 30, 16, 180, 350, 18)))
    c.s(circ(50, 60, 5, 18), 3)
    c.s([(50, 65), (50, 75)], 3)
    c.spark(84, 22, 5, 0.0)


def i_logout(c, t):
    c.s([(46, 16), (22, 16), (22, 84), (46, 84)])
    c.s([(38, 50), (82, 50)])
    c.head((82, 50), (1, 0), 13)
    c.s([(46, 16), (46, 34)], 3)
    c.s([(46, 66), (46, 84)], 3)


def i_mail(c, t):
    c.s(rr(10, 24, 90, 78, 8))
    c.s([(12, 30), (50, 56), (88, 30)])
    c.s(circ(86, 22, 7, 20), 3, al(W, 0.3 + 0.7 * pw(t)))


def i_member(c, t):
    person(c, 50, 32, 15, 92, 32)


def i_message(c, t):
    p = chain([(30, 16), (70, 16)], arc(70, 28, 12, -90, 0, 6), [(82, 54)], arc(70, 54, 12, 0, 90, 6),
              [(46, 66), (28, 84), (30, 66)], arc(30, 54, 12, 90, 180, 6), [(18, 28)], arc(30, 28, 12, 180, 270, 6))
    c.s(p, closed=True)
    for i in range(3):
        c.dot(36 + 14 * i, 41, 2.6 + 1.8 * pw(t, -i / 3.0))


def i_messages(c, t):
    back = chain([(30, 40), (30, 26)], arc(40, 26, 10, 180, 270, 6), [(78, 16)], arc(78, 26, 10, -90, 0, 6),
                 [(88, 42)], arc(78, 42, 10, 0, 90, 6), [(72, 52)])
    c.s(back)
    c.s(rr(10, 38, 70, 74, 10))
    c.s([(24, 74), (18, 90), (38, 74)])
    for i in range(3):
        c.dot(28 + 12 * i, 56, 2.4 + 1.6 * pw(t, -i / 3.0))


def i_mic(c, t):
    c.s(rr(36, 10, 64, 54, 14))
    c.s(arc(50, 44, 24, 0, 180))
    c.s([(50, 68), (50, 86)])
    c.s([(36, 88), (64, 88)])
    for y in (22, 30, 38):
        c.s([(44, y), (56, y)], 2.4, al(W, 0.35 + 0.65 * pw(t, -(y - 22) / 24.0)))


def i_mute(c, t):
    c.s([(10, 38), (26, 38), (46, 22), (46, 78), (26, 62), (10, 62)], closed=True)
    c.s([(60, 40), (84, 62)], 3.6)
    c.s([(84, 40), (60, 62)], 3.6)


def i_next(c, t):
    c.s([(36, 18), (68, 50), (36, 82)], 4)


def i_prev(c, t):
    c.s([(64, 18), (32, 50), (64, 82)], 4)


def i_left(c, t):
    c.s([(18, 50), (84, 50)], 3.6)
    c.head((18, 50), (-1, 0), 15, 40, 3.6)


def i_right(c, t):
    c.s([(16, 50), (82, 50)], 3.6)
    c.head((82, 50), (1, 0), 15, 40, 3.6)


def i_palette(c, t):
    c.s(chain(bez((50, 12), (12, 12), (4, 62), (34, 82)), bez((34, 82), (48, 90), (52, 74), (60, 70)),
              bez((60, 70), (72, 64), (96, 78), (92, 48)), bez((92, 48), (88, 24), (72, 12), (50, 12))))
    for (x, y, col, ph) in ((32, 40, RED, 0.0), (50, 28, YEL, 0.25), (70, 38, BLUE, 0.5), (30, 60, GREEN, 0.75)):
        c.dot(x, y, 4.2 + 0.8 * pw(t, ph), col)
    c.s(circ(62, 62, 3.4, 14), 2.6)


def i_paper(c, t):
    c.s([(24, 10), (62, 10), (80, 28), (80, 90), (24, 90)], closed=True)
    c.s([(62, 10), (62, 28), (80, 28)])
    for y, x1 in ((46, 66), (58, 66), (70, 54)):
        c.s([(34, y), (x1, y)], 2.8)


def i_refresh(c, t):
    c.s(arc(50, 50, 29, -160, -25, 22))
    c.s(arc(50, 50, 29, 20, 155, 22))
    a = math.radians(-25)
    c.head((50 + 29 * math.cos(a), 50 + 29 * math.sin(a)), (-math.sin(a), math.cos(a)), 11)
    a = math.radians(155)
    c.head((50 + 29 * math.cos(a), 50 + 29 * math.sin(a)), (-math.sin(a), math.cos(a)), 11)


def i_repeat(c, t):
    c.s(chain([(18, 54), (18, 44)], arc(28, 44, 10, 180, 270, 6), [(78, 34)]))
    c.head((80, 34), (1, 0), 11)
    c.s(chain([(82, 46), (82, 56)], arc(72, 56, 10, 0, 90, 6), [(22, 66)]))
    c.head((20, 66), (-1, 0), 11)


def i_right_stub(c, t):
    pass


def i_rock(c, t):
    c.s(smooth([(14, 80), (10, 54), (28, 28), (54, 18), (78, 30), (90, 56), (86, 80)], 1), closed=False)
    c.s([(14, 80), (86, 80)])
    c.s([(54, 18), (48, 38), (62, 50)], 3)
    c.s([(28, 28), (34, 46)], 3)
    c.s([(40, 80), (44, 66)], 3)
    c.s([(70, 80), (66, 68)], 3)
    c.spark(86, 14, 5, 0.0)


def i_scissors(c, t):
    k = 5 * pw(t)
    c.s(circ(30, 76, 11))
    c.s(circ(70, 76, 11))
    c.s([(38, 68), (64 + k, 14)])
    c.s([(62, 68), (36 - k, 14)])
    c.dot(50, 46, 2.4)


def i_settings(c, t):
    pts = []
    for i in range(8):
        a = i * 45
        for da, r in ((-17, 28), (-9, 38), (9, 38), (17, 28)):
            pts.append((50 + r * math.cos(math.radians(a + da)), 50 + r * math.sin(math.radians(a + da))))
    c.s(pts, closed=True)
    c.s(circ(50, 50, 12 + 1.2 * pw(t)))


def i_shield_check(c, t):
    c.s(shield_path())
    c.s([(34, 50), (46, 62), (68, 36)], 4)


def i_shield_star(c, t):
    c.s(shield_path())
    c.s(star(50, 54, 17, 7), 3, closed=True)
    c.spark(78, 14, 5, 0.0)


def i_show(c, t):
    c.s(chain(bez((8, 52), (28, 24), (72, 24), (92, 52)), bez((92, 52), (72, 78), (28, 78), (8, 52))))
    c.s(circ(50, 52, 13))
    c.dot(50 + 2.2 * math.sin(TAU * t), 52, 5)
    c.s([(26, 16), (30, 24)], 2.8)
    c.s([(50, 10), (50, 20)], 2.8)
    c.s([(74, 16), (70, 24)], 2.8)


def i_skull(c, t):
    c.s(arc(50, 42, 30, 138, 402))
    c.s([(72, 61), (68, 66), (68, 84), (32, 84), (32, 66), (28, 61)])
    c.s(circ(38, 52, 7), 3.2)
    c.s(circ(62, 52, 7), 3.2)
    c.dot(38 + 1.6 * math.sin(TAU * t), 52, 2)
    c.dot(62 + 1.6 * math.sin(TAU * t), 52, 2)
    c.s([(50, 62), (46, 70), (54, 70)], 3, closed=True)
    for x in (42, 50, 58):
        c.s([(x, 84), (x, 77)], 2.6)


def i_sparkles(c, t):
    for (x, y, R, ph) in ((42, 56, 28, 0.0), (78, 22, 15, 0.35), (80, 76, 11, 0.7)):
        k = 0.7 + 0.3 * pw(t, ph)
        c.s(sp4(x, y, R, k), 3, closed=True)


def i_speaker(c, t):
    c.s([(14, 40), (32, 40), (52, 24), (52, 76), (32, 60), (14, 60)], closed=True)
    c.s(arc(54, 50, 16, -40, 40, 10), 3.4, al(W, 0.3 + 0.7 * pw(t)))


def i_volume(c, t):
    c.s([(10, 40), (28, 40), (46, 24), (46, 76), (28, 60), (10, 60)], closed=True)
    c.s(arc(48, 50, 15, -42, 42, 10), 3.4, al(W, 0.3 + 0.7 * pw(t, 0.0)))
    c.s(arc(48, 50, 28, -42, 42, 12), 3.4, al(W, 0.3 + 0.7 * pw(t, -0.2)))
    c.s(arc(48, 50, 41, -40, 40, 14), 3.4, al(W, 0.3 + 0.7 * pw(t, -0.4)))


def i_star_fill(c, t):
    p = star(50, 54, 38, 16)
    c.f(p, (255, 255, 255, 70))
    c.s(p, 3.6, closed=True)
    c.spark(84, 16, 6, 0.0)
    c.spark(16, 22, 4, 0.5)


def i_stop(c, t):
    pts = [(50 + 38 * math.cos(math.radians(22.5 + 45 * i)), 50 + 38 * math.sin(math.radians(22.5 + 45 * i)))
           for i in range(8)]
    c.s(pts, closed=True)
    c.s(rr(34, 34, 66, 66, 5), 3.2)


def i_stopwatch(c, t):
    a = TAU * t
    c.s(circ(50, 56, 30))
    c.s([(50, 26), (50, 16)])
    c.s([(40, 14), (60, 14)])
    c.s([(76, 32), (84, 24)])
    for k in range(4):
        an = math.radians(k * 90)
        c.s([(50 + 24 * math.sin(an), 56 - 24 * math.cos(an)), (50 + 27 * math.sin(an), 56 - 27 * math.cos(an))], 2.4)
    c.s([(50, 56), (50 + 19 * math.sin(a), 56 - 19 * math.cos(a))], 3)
    c.dot(50, 56, 3)


def i_swap(c, t):
    c.s([(16, 34), (80, 34)])
    c.head((82, 34), (1, 0), 13)
    c.s([(84, 68), (20, 68)])
    c.head((18, 68), (-1, 0), 13)


def _sword():
    return ([(18, 18), (62, 62)], [(54, 70), (70, 54)], [(66, 66), (80, 80)])


def i_swap_small(c, t):
    for mir in (False, True):
        blade, guard, grip = _sword()
        f = mirror if mir else (lambda p: p)
        c.s(f(blade), 3.2)
        c.s(f(guard), 3.2)
        c.s(f(grip), 3.2)
        x, y = f([(84, 84)])[0]
        c.dot(x, y, 3)
    c.spark(50, 16, 5, 0.0)


def i_tag(c, t):
    c.s([(14, 14), (52, 14), (88, 50), (52, 86), (14, 48)], closed=True)
    c.s(circ(32, 32, 5.5, 18), 3)
    c.s(chain(bez((32, 32), (20, 20), (12, 6), (30, 6))), 2.6, al(W, 0.0))
    c.spark(70, 62, 4, 0.0)


def i_tap(c, t):
    hand = chain([(36, 60), (36, 24)], arc(43, 24, 7, 180, 360, 8), [(50, 24), (50, 44)],
                 arc(57, 44, 7, 180, 360, 8), arc(71, 44, 7, 180, 360, 8), [(78, 44), (80, 66)],
                 bez((80, 66), (78, 84), (64, 90), (52, 90)), bez((52, 90), (42, 88), (34, 78), (30, 70)),
                 [(30, 70), (36, 60)])
    c.s([(34 + (x - 34) * 0.84, 36 + (y - 24) * 0.84) for x, y in hand])
    for j, r in enumerate((9, 17, 25)):
        c.s(arc(43, 32, r, 215, 325, 10), 3, al(W, 0.15 + 0.85 * pw(t, -0.2 * j)))


def i_target(c, t):
    c.s(circ(46, 54, 34))
    c.s(circ(46, 54, 21))
    c.s(circ(46, 54, 8))
    c.s([(48, 52), (84, 16)])
    c.s([(84, 16), (84, 6)], 3)
    c.s([(84, 16), (94, 16)], 3)
    c.s([(76, 24), (76, 14)], 3, al(W, 0.0))
    c.dot(46, 54, 1.4 + 1.8 * pw(t))


def i_team_blue(c, t):
    _flag(c, t, BLUE)


def i_team_red(c, t):
    _flag(c, t, RED)


def _flag(c, t, col):
    c.s([(24, 10), (24, 90)], 3.6)
    c.s([(14, 90), (36, 90)], 3.2)
    top = [(24 + i * 6, 16 + 3.2 * math.sin(TAU * t - i * 0.9)) for i in range(0, 11)]
    bot = [(24 + i * 6, 54 + 3.2 * math.sin(TAU * t - i * 0.9)) for i in range(10, -1, -1)]
    poly = top + bot
    c.f(poly, al(col, 0.85))
    c.s(poly, 3, closed=True)


def i_terminal(c, t):
    c.s(rr(8, 18, 92, 82, 8))
    c.s([(8, 34), (92, 34)], 3)
    c.dot(20, 26, 1.8)
    c.dot(28, 26, 1.8)
    c.s([(24, 48), (38, 58), (24, 68)], 3.6)
    c.s([(46, 68), (64, 68)], 3.6, al(W, 0.5 + 0.5 * math.cos(TAU * t)))


def i_thumbs_up(c, t):
    c.s(rr(10, 46, 30, 86, 4))
    c.s(chain([(30, 52), (44, 50), (52, 22)], bez((52, 22), (64, 18), (68, 32), (62, 46)), [(62, 46), (82, 46)],
              bez((82, 46), (92, 48), (90, 60), (84, 62)), bez((84, 62), (92, 68), (88, 78), (80, 80)),
              bez((80, 80), (82, 88), (76, 90), (68, 90)), [(68, 90), (30, 84)]))
    c.spark(84, 16, 5, 0.0)


def i_ticket(c, t):
    c.s(chain([(10, 26), (90, 26), (90, 42)], arc(90, 50, 8, -90, -270, 10), [(90, 74), (10, 74), (10, 58)],
              arc(10, 50, 8, 90, -90, 10), [(10, 26)]))
    for y in (32, 44, 56, 68):
        c.s([(66, y), (66, y + 3)], 2.6)
    c.s(star(38, 50, 14 + 1.4 * pw(t), 6), 3, closed=True)


def i_tools(c, t):
    c.s(rot(chain(arc(50, 24, 14, 305, 595, 20), [(44, 38), (44, 88)], arc(50, 88, 6, 180, 0, 6)[::-1][::-1],
                  [(56, 88), (56, 38)]), 50, 50, 45), 3.2)
    c.s(rot([(50, 8), (50, 20)], 50, 50, -45), 3.2)
    c.s(rot([(50, 20), (50, 54)], 50, 50, -45), 3.2)
    c.s(rot(rr(43, 54, 57, 90, 6), 50, 50, -45), 3.2)


def i_trophy(c, t):
    c.s(chain([(30, 14), (70, 14)], bez((70, 14), (72, 44), (62, 58), (50, 58)), bez((50, 58), (38, 58), (28, 44), (30, 14))))
    c.s(bez((31, 20), (8, 18), (12, 48), (38, 46)))
    c.s(bez((69, 20), (92, 18), (88, 48), (62, 46)))
    c.s([(50, 58), (50, 72)])
    c.s(rr(32, 72, 68, 86, 3))
    c.s(star(50, 34, 8 + 1.2 * pw(t), 3.4), 2.6, closed=True)
    c.spark(84, 10, 5, 0.2)


def i_upload(c, t):
    c.s([(16, 64), (16, 84), (84, 84), (84, 64)])
    c.s([(50, 68), (50, 20)])
    c.s([(32, 38), (50, 20), (68, 38)])
    c.s([(40, 12), (60, 12)], 2.6, al(W, 0.2 + 0.8 * pw(t)))


def i_user_add(c, t):
    person(c, 36, 32, 13, 88, 26)
    c.s([(76, 24), (76, 52)], 3.6)
    c.s([(62, 38), (90, 38)], 3.6)


def i_user_minus(c, t):
    person(c, 36, 32, 13, 88, 26)
    c.s([(62, 38), (90, 38)], 3.6)


def i_user_plus_arrow(c, t):
    person(c, 36, 32, 13, 88, 26)
    c.s([(76, 56), (76, 20)], 3.6)
    c.s([(64, 32), (76, 20), (88, 32)], 3.6)


def i_user_star(c, t):
    person(c, 36, 34, 13, 90, 26)
    c.s(star(76, 30, 13 + 1.8 * pw(t), 5.4), 3, closed=True)


def i_users(c, t):
    c.s(circ(36, 32, 12))
    c.s(arc(36, 84, 24, 180, 360))
    c.s(chain(arc(66, 24, 10, 150, 390, 16)), 3.2)
    c.s(arc(72, 72, 20, 205, 345, 14), 3.2)


def i_wallet(c, t):
    c.s(rr(10, 30, 90, 82, 10))
    c.s(chain([(18, 30), (62, 14), (72, 30)]))
    c.s(rr(60, 48, 90, 66, 8))
    c.dot(70, 57, 2.6 + 0.8 * pw(t))


def i_warning(c, t):
    c.s(smooth([(50, 12), (92, 84), (8, 84)], 3), closed=False)
    c.s([(50, 38), (50, 60)], 4)
    c.dot(50, 72, 3.2 + 0.8 * pw(t))


ICONS = {n[2:]: f for n, f in list(globals().items()) if n.startswith("i_") and callable(f)}
ICONS.pop("right_stub", None)


# ------------------------------------------------------------------ rendering
def frame(fn, i):
    t = i / FRAMES
    c = Cv(t)
    fn(c, t)
    return c.im.resize((SIZE, SIZE), Image.LANCZOS)


def to_p(im: Image.Image) -> Image.Image:
    alpha = im.getchannel("A")
    p = im.convert("RGB").quantize(colors=255, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    p.paste(255, mask=alpha.point(lambda a: 255 if a < 100 else 0))
    return p


def save_gif(name, path):
    frames = [to_p(frame(ICONS[name], i)) for i in range(FRAMES)]
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=MS, loop=0, transparency=255,
                   disposal=2, optimize=False)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    gifs = PACK / "gif_128"
    gifs.mkdir(parents=True, exist_ok=True)
    names = sorted(n for n in ICONS if n not in KEEP)
    for n in names:
        save_gif(n, OUT / f"{n}.gif")
        (gifs / f"{n}.gif").write_bytes((OUT / f"{n}.gif").read_bytes())
    cols = 10
    rows = -(-len(names) // cols)
    sheet = Image.new("RGBA", (cols * 140, rows * 140), (49, 51, 56, 255))
    for k, n in enumerate(names):
        sheet.alpha_composite(frame(ICONS[n], 4), ((k % cols) * 140 + 6, (k // cols) * 140 + 6))
    sheet.convert("RGB").save(PACK / "preview.png")
    print(len(names), "icons ->", OUT)


if __name__ == "__main__":
    main()
