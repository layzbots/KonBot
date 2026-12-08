"""Builds assets/panel.gif - the Voice Channel Control Panel image: the Kon banner (blurred, still moving) + glass cards.

Layout + icon shapes are 1:1 with the buttons under it (cogs/interface.py LAYOUT: 4 x 3, same order).
Put your banner at assets/kon_banner.gif (any size / still or animated)  ->  python tools/make_panel.py
Needs: pillow only.
"""
import math
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageSequence

BASE = Path(__file__).resolve().parent.parent
BANNER = BASE / "assets" / "kon_banner.gif"
OUT = BASE / "assets" / "panel.gif"
S = 4                                           # supersampling for the cards / icons / text
W, PAD, GAP, CH = 1000, 36, 18, 160
COLS, ROWS = 4, 3
CW = (W - 2 * PAD - GAP * (COLS - 1)) // COLS
H = 2 * PAD + ROWS * CH + (ROWS - 1) * GAP
R = 24                                          # card corner radius
FRAME_MS = 110

ITEMS = [("lock", "Lock VC"), ("unlock", "Unlock VC"), ("hide", "Hide VC"), ("show", "Unhide VC"),
         ("logout", "Kick User"), ("user_add", "Permit User"), ("ban", "Ban User"), ("crown", "Transfer"),
         ("edit", "Rename VC"), ("signal", "VC Status"), ("volume", "Bitrate"), ("users", "Set Limit")]   # = LAYOUT order


def font(size):
    for p in ("/usr/share/fonts/opentype/inter/Inter-SemiBold.otf", "/usr/share/fonts/truetype/google-fonts/Poppins-Medium.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def bez(p0, p1, p2, n=24):
    return [((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0],
             (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]) for t in [i / n for i in range(n + 1)]]


# ------------------------------------------------------------------ icons (100 x 100 box, outline style = the button emojis)
def draw_icon(name, d, k, ox, oy, bg, col=(255, 255, 255), sw=7.5):
    w = max(2, int(sw * k))

    def P(x, y):
        return (ox + x * k, oy + y * k)

    def line(*pts):
        d.line([P(*p) for p in pts], fill=col, width=w, joint="curve")
        for p in (pts[0], pts[-1]):
            x, y = P(*p)
            d.ellipse([x - w / 2, y - w / 2, x + w / 2, y + w / 2], fill=col)

    def arc(x0, y0, x1, y1, a0, a1):
        d.arc([*P(x0, y0), *P(x1, y1)], a0, a1, fill=col, width=w)

    def circ(cx, cy, r, fill=None):
        x, y = P(cx, cy)
        d.ellipse([x - r * k, y - r * k, x + r * k, y + r * k], fill=fill, outline=col, width=w)

    def dot(cx, cy, r):
        x, y = P(cx, cy)
        d.ellipse([x - r * k, y - r * k, x + r * k, y + r * k], fill=col)

    def poly(pts):
        line(*pts)

    if name in ("lock", "unlock"):
        d.rounded_rectangle([*P(22, 44), *P(78, 88)], 11 * k, outline=col, width=w, fill=bg)
        if name == "lock":
            arc(33, 12, 67, 50, 180, 360)
            line((33, 31), (33, 44))
            line((67, 31), (67, 44))
        else:
            arc(33, 8, 67, 46, 180, 360)
            line((33, 27), (33, 44))
            line((67, 27), (67, 33))
            line((82, 10), (82, 24))
            line((75, 17), (89, 17))
        circ(50, 62, 5.5)
        line((50, 68), (50, 77))
    elif name == "hide":                                   # ghost (same as the button)
        arc(26, 12, 74, 60, 180, 360)
        line((26, 36), (26, 84))
        line((74, 36), (74, 84))
        pts = [(74, 84)]
        for cx, up in [(66, 1), (50, 0), (34, 1)]:
            pts += bez((cx + 8, 84), (cx, 70 if up else 96), (cx - 8, 84), 10)
        pts += [(26, 84)]
        d.line([P(*p) for p in pts], fill=col, width=w, joint="curve")
        dot(41, 43, 4.5)
        dot(59, 43, 4.5)
        circ(50, 58, 4.5)
    elif name == "show":
        d.line([P(*p) for p in bez((10, 56), (50, 14), (90, 56))], fill=col, width=w, joint="curve")
        d.line([P(*p) for p in bez((10, 56), (50, 98), (90, 56))], fill=col, width=w, joint="curve")
        circ(50, 56, 13)
        dot(50, 56, 5)
        line((50, 6), (50, 17))
        line((27, 13), (33, 23))
        line((73, 13), (67, 23))
    elif name == "logout":
        line((48, 16), (24, 16), (24, 84), (48, 84))
        line((38, 50), (86, 50))
        line((72, 35), (87, 50), (72, 65))
    elif name == "user_add":
        circ(38, 32, 14)
        arc(12, 58, 64, 112, 180, 360)
        line((66, 40), (90, 40))
        line((78, 28), (78, 52))
    elif name == "ban":
        circ(50, 50, 36)
        line((25, 25), (75, 75))
    elif name == "crown":
        line((20, 72), (15, 30), (36, 52), (50, 24), (64, 52), (85, 30), (80, 72), (20, 72))
        line((24, 86), (76, 86))
        for x, y in ((15, 28), (50, 22), (85, 28)):
            dot(x, y, 5.5)
    elif name == "edit":
        s, e = (20, 80), (78, 22)
        L = math.hypot(e[0] - s[0], e[1] - s[1])
        u = ((e[0] - s[0]) / L, (e[1] - s[1]) / L)
        n = (-u[1], u[0])
        h = 8.5

        def q(a, b):
            return (s[0] + u[0] * a + n[0] * b, s[1] + u[1] * a + n[1] * b)
        line(s, q(17, h), q(L, h), q(L, -h), q(17, -h), s)
        line(q(17, h), q(17, -h))
        line(q(L - 11, h), q(L - 11, -h))
        d.line([P(44 + i * 1.5, 89 - 4 * math.sin(i / 2.1)) for i in range(31)], fill=col, width=max(2, int(4.5 * k)), joint="curve")
    elif name == "signal":
        for i, x in enumerate((20, 40, 60, 80)):
            y1 = 86 - (16 + i * 17)
            d.line([P(x, 86), P(x, y1)], fill=col, width=int(10 * k))
            for yy in (86, y1):
                cx, cy = P(x, yy)
                d.ellipse([cx - 5 * k, cy - 5 * k, cx + 5 * k, cy + 5 * k], fill=col)
    elif name == "volume":
        poly([(12, 40), (30, 40), (50, 20), (50, 80), (30, 60), (12, 60), (12, 40)])
        arc(40, 34, 70, 66, -52, 52)
        arc(40, 22, 90, 78, -52, 52)
    elif name == "users":
        circ(68, 30, 11)
        arc(48, 48, 92, 92, 200, 340)
        circ(36, 38, 13, fill=bg)
        d.pieslice([*P(8, 62), *P(64, 118)], 180, 360, fill=bg)
        arc(8, 62, 64, 118, 180, 360)


def card_xy(i):
    r, c = divmod(i, COLS)
    return PAD + c * (CW + GAP), PAD + r * (CH + GAP)


def cover(im: Image.Image) -> Image.Image:
    """scale + centre-crop the banner so it fills the whole canvas"""
    im = im.convert("RGB")
    im = im.crop((0, 0, im.width, im.height - 20))          # the source gif has a small watermark line at the very bottom
    k = max(W / im.width, H / im.height)
    im = im.resize((math.ceil(im.width * k), math.ceil(im.height * k)), Image.LANCZOS)
    x, y = (im.width - W) // 2, (im.height - H) // 2
    return im.crop((x, y, x + W, y + H))


def banner_frames():
    src = Image.open(BANNER)
    return [cover(f.copy()) for f in ImageSequence.Iterator(src)]


def layers():
    """static RGBA layers: card shadows, card mask (1x), and the overlay (borders, sheen, icons, texts)"""
    mask = Image.new("L", (W * S, H * S), 0)
    md = ImageDraw.Draw(mask)
    ov = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    tsh = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0))                   # text / icon shadow
    tsd = ImageDraw.Draw(tsh)
    f = font(25 * S)
    sheen = Image.new("L", (CW * S, CH * S), 0)
    for yy in range(CH * S):                                                # soft light from the top edge of every card
        v = max(0.0, 1 - yy / (CH * S * .55)) ** 1.7
        ImageDraw.Draw(sheen).line([(0, yy), (CW * S, yy)], fill=int(46 * v))
    for i, (icon, label) in enumerate(ITEMS):
        x, y = card_xy(i)
        box = [x * S, y * S, (x + CW) * S, (y + CH) * S]
        md.rounded_rectangle(box, R * S, fill=255)
        cm = Image.new("L", (CW * S, CH * S), 0)
        ImageDraw.Draw(cm).rounded_rectangle([0, 0, CW * S - 1, CH * S - 1], R * S, fill=255)
        ov.paste((255, 255, 255, 255), (x * S, y * S), ImageChops.multiply(sheen, cm))
        od.rounded_rectangle(box, R * S, outline=(255, 255, 255, 70), width=int(1.6 * S))
        isz = 60
        ix, iy = (x + CW / 2 - isz / 2) * S, (y + 26) * S
        draw_icon(icon, tsd, S * isz / 100, ix, iy + 3 * S, (0, 0, 0, 0), col=(0, 0, 0, 200), sw=6.4)
        tw = od.textlength(label, font=f)
        tx, ty = x * S + (CW * S - tw) / 2, (y + 108) * S
        tsd.text((tx, ty + 3 * S), label, font=f, fill=(0, 0, 0, 200))
    tsh = tsh.filter(ImageFilter.GaussianBlur(3.5 * S))
    ov = Image.alpha_composite(ov, tsh)
    od = ImageDraw.Draw(ov)
    for i, (icon, label) in enumerate(ITEMS):
        x, y = card_xy(i)
        isz = 60
        draw_icon(icon, od, S * isz / 100, (x + CW / 2 - isz / 2) * S, (y + 26) * S, (0, 0, 0, 0), col=(255, 255, 255, 255), sw=6.4)
        tw = od.textlength(label, font=f)
        od.text((x * S + (CW * S - tw) / 2, (y + 108) * S), label, font=f, fill=(255, 255, 255, 255))
    return mask.resize((W, H), Image.LANCZOS), ov.resize((W, H), Image.LANCZOS)


def build():
    mask, ov = layers()
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sm = ImageChops.offset(mask, 0, 8).filter(ImageFilter.GaussianBlur(14))
    shadow.putalpha(sm.point(lambda v: int(v * .55)))
    frames = []
    for bg in banner_frames():
        soft = ImageEnhance.Brightness(bg.filter(ImageFilter.GaussianBlur(2.5))).enhance(.9)          # blurred banner, still recognisable
        glass = bg.filter(ImageFilter.GaussianBlur(9))
        glass = ImageEnhance.Brightness(glass).enhance(.55)
        glass = Image.blend(glass, Image.new("RGB", (W, H), (18, 18, 28)), .30)                       # frosted dark glass
        im = soft.copy()
        im.paste(glass, (0, 0), mask)
        im = Image.alpha_composite(Image.alpha_composite(soft.convert("RGBA"), shadow), Image.new("RGBA", (W, H), (0, 0, 0, 0)))
        im.paste(glass, (0, 0), mask)
        im = Image.alpha_composite(im, ov)
        frames.append(im.convert("RGB"))
    return frames


if __name__ == "__main__":
    fr = build()
    sheet = Image.new("RGB", (W, H * len(fr)))
    for j, f in enumerate(fr):
        sheet.paste(f, (0, j * H))
    pal = sheet.quantize(256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    q = [f.quantize(palette=pal, dither=Image.Dither.FLOYDSTEINBERG) for f in fr]
    q[0].save(OUT, save_all=True, append_images=q[1:], duration=FRAME_MS, loop=0, disposal=1)
    print("saved", OUT, OUT.stat().st_size // 1024, "KB", fr[0].size, len(q), "frames")
