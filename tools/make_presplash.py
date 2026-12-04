"""Draw the loading screen: assets/presplash.png (1080x1920).

    python -m pip install pillow   # dev tool only, not an app dependency
    python tools/make_presplash.py

Android fits the whole image on the screen and fills the rest with android.presplash_color. The art therefore
fades to exactly that color before the edges, so no seam shows on any screen shape.
"""
import math
import os
import random

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
FONTS = os.path.join(ROOT, "assets", "fonts")
BG = "#2a1633"  # android.presplash_color in buildozer.spec, UI["bg"] in main.py
W, H = 1080, 1920
SS = 2  # drawn at twice the size, then scaled down for smooth edges
TILES = [("#e9defc", "#b79cf0"), ("#f8dcfc", "#dfa0f0"), ("#ffdcec", "#f598c8"),
         ("#ffdcdc", "#f4949f"), ("#ffe9d6", "#f3b78d"), ("#fff9d2", "#f1e284"),
         ("#eefbd4", "#bfe58a"), ("#d8fbe0", "#8fe3a8")]


def layer():
    return Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 0))


def glow(cx, cy, r, color, alpha):
    """A soft round light that reaches exactly zero at radius r."""
    n = 256
    mask = Image.new("L", (n, n))
    mask.putdata([round(alpha * max(0.0, 1 - math.hypot(x - n / 2 + .5, y - n / 2 + .5) / (n / 2)) ** 2)
                  for y in range(n) for x in range(n)])
    size = int(2 * r * SS)
    light = Image.new("RGBA", (size, size), color)
    light.putalpha(mask.resize((size, size), Image.BICUBIC))
    out = Image.new("RGBA", (W * SS, H * SS), color)  # same color everywhere, so the light doesn't darken as it fades
    out.putalpha(0)
    out.paste(light, (int((cx - r) * SS), int((cy - r) * SS)))
    return out


def gradient(size, top, bottom):
    strip = Image.new("RGB", (1, 2))
    strip.putpixel((0, 0), tuple(bytes.fromhex(top[1:])))
    strip.putpixel((0, 1), tuple(bytes.fromhex(bottom[1:])))
    return strip.resize((size, size), Image.BILINEAR, box=(0, 0.5, 1, 1.5))


def tile(img, x, y, size, colors, angle=0):
    s, pad = size * SS, 40 * SS
    full = s + 2 * pad
    box, rad = (pad, pad, pad + s, pad + s), int(s * 0.26)
    shape = Image.new("L", (full, full), 0)
    ImageDraw.Draw(shape).rounded_rectangle(box, rad, fill=255)
    out = Image.new("RGBA", (full, full), (0, 0, 0, 0))
    shadow = Image.new("RGBA", (full, full), (20, 6, 30, 0))
    shadow.putalpha(ImageChops.offset(shape, 0, 12 * SS).filter(ImageFilter.GaussianBlur(12 * SS))
                    .point(lambda v: int(v * .6)))
    out.alpha_composite(shadow)
    face = Image.new("RGBA", (full, full))
    face.paste(gradient(s, *colors), (pad, pad))
    face.putalpha(shape)
    out.alpha_composite(face)
    shine = Image.new("L", (full, full), 0)  # a glossy highlight near the top
    ImageDraw.Draw(shine).rounded_rectangle((pad + s * .12, pad + s * .08, pad + s * .88, pad + s * .34),
                                            int(s * .13), fill=110)
    white = Image.new("RGBA", (full, full), (255, 255, 255, 0))
    white.putalpha(shine.filter(ImageFilter.GaussianBlur(5 * SS)))
    out.alpha_composite(white)
    out = out.rotate(angle, Image.BICUBIC)
    img.alpha_composite(out, (int(x * SS) - pad, int(y * SS) - pad))


def sparkle(d, cx, cy, r, color):
    """A four-pointed star with curved sides."""
    pts = []
    for i in range(80):
        a = 2 * math.pi * i / 80
        c, s = math.cos(a), math.sin(a)
        pts.append(((cx + r * abs(c) ** 3 * (1 if c > 0 else -1)) * SS,
                    (cy + r * abs(s) ** 3 * (1 if s > 0 else -1)) * SS))
    d.polygon(pts, fill=color)


def heart(d, cx, cy, r, color):
    pts = []
    for i in range(120):
        t = 2 * math.pi * i / 120
        pts.append(((cx + r * math.sin(t) ** 3) * SS,
                    (cy - r * (13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)) / 16)
                    * SS))
    d.polygon(pts, fill=color)


def text(img, s, font, size, cy, color, glow_color=None):
    f = ImageFont.truetype(os.path.join(FONTS, font), size * SS)
    pos = (W * SS / 2, cy * SS)
    if glow_color:
        g = layer()
        ImageDraw.Draw(g).text(pos, s, font=f, fill=glow_color, anchor="mm")
        img.alpha_composite(g.filter(ImageFilter.GaussianBlur(22 * SS)))
    ImageDraw.Draw(img).text(pos, s, font=f, fill=color, anchor="mm")


def make():
    img = Image.new("RGBA", (W * SS, H * SS), BG)
    # all light stays inside the picture: center +- radius never crosses an edge
    img.alpha_composite(glow(540, 900, 540, "#c65f8f", 190))
    img.alpha_composite(glow(380, 700, 370, "#8f6fe0", 110))
    img.alpha_composite(glow(700, 1060, 370, "#f2a07a", 90))
    rnd = random.Random(11)
    for _ in range(26):  # soft bokeh, then tiny stars
        a, dist = rnd.uniform(0, 2 * math.pi), rnd.uniform(300, 470)
        r = rnd.uniform(10, 34)
        img.alpha_composite(glow(540 + dist * math.cos(a) * .95, 900 + dist * math.sin(a) * 1.35, r * 1.6,
                                 rnd.choice(["#ffc2d6", "#cdb4ff", "#ffe0b8"]), rnd.randint(50, 110)))
    stars = layer()
    d = ImageDraw.Draw(stars)
    for _ in range(46):
        a, dist = rnd.uniform(0, 2 * math.pi), rnd.uniform(330, 480)
        x, y, r = 540 + dist * math.cos(a), 900 + dist * math.sin(a) * 1.4, rnd.uniform(1.2, 3)
        d.ellipse([(x - r) * SS, (y - r) * SS, (x + r) * SS, (y + r) * SS], fill=(255, 240, 248, rnd.randint(90, 200)))
    img.alpha_composite(stars)

    size, gap = 158, 20
    x0, y0 = W / 2 - (3 * size + 2 * gap) / 2, 530
    for i, colors in enumerate(TILES):
        r, c = divmod(i, 3)
        tile(img, x0 + c * (size + gap), y0 + r * (size + gap), size, colors)
    hx, hy = x0 + 2 * (size + gap) + size / 2, y0 + 2 * (size + gap) + size / 2
    img.alpha_composite(glow(hx, hy, 130, "#ff9fc0", 170))  # a glowing heart in the empty space
    top = layer()
    d = ImageDraw.Draw(top)
    heart(d, hx, hy + 2, 46, "#ffd9e6")
    for x, y, r, color in ((x0 - 34, y0 - 26, 34, "#fff4f8"), (x0 + 560, y0 + 70, 22, "#ffe0b8"),
                           (x0 - 46, y0 + 400, 20, "#e4d4ff"), (x0 + 572, y0 + 400, 16, "#fff4f8")):
        sparkle(d, x, y, r, color)
    img.alpha_composite(top)
    text(img, "softslide", "Fredoka-SemiBold.ttf", 138, 1190, "#fff4f8", (255, 150, 190, 170))
    text(img, "a cozy little moment for you", "Nunito-Medium.ttf", 40, 1300, "#f3d3e2")

    out = img.convert("RGB").resize((W, H), Image.LANCZOS)
    edge = tuple(bytes.fromhex(BG[1:]))
    border = [out.getpixel((x, y)) for x in range(W) for y in (0, H - 1)]
    border += [out.getpixel((x, y)) for y in range(H) for x in (0, W - 1)]
    assert set(border) == {edge}, "the art touches the edge: a seam would show on other screen shapes"
    path = os.path.join(ROOT, "assets", "presplash.png")
    out.save(path, optimize=True)
    print("wrote", path, os.path.getsize(path) // 1024, "KB")


make()
