"""Art source for Picture mode: every picture is a pixel function, rendered offline into PNG files.

`tools/make_pictures.py` renders each picture at SIZE x SIZE into assets/pictures/<id>.png (plus a
THUMB-sized thumbnail in assets/pictures/thumbs/). The game only loads those PNGs; this module is not
used at runtime, so pictures can be as detailed as you like without slowing phones down.

A pixel function takes (u, v, x, y): u/v run 0..1 left->right and top->bottom; x/y are the integer
pixel position at SIZE (handy for seeded detail). It returns an (r, g, b) tuple of 0..255 floats.
`render()` samples pixel centers and supersamples every pixel that differs from a neighbour, so edges
come out anti-aliased while flat areas stay cheap.
"""
import colorsys
import math

SIZE = 720  # divisible by 3, 4, 5 and 6 so tiles slice evenly
THUMB = 120  # gallery thumbnail size (SIZE / 6)
# Strength of the soft-glow pass per picture (default 0.3); the already-hazy landscapes need less.
DREAM = {"sunset_sea": 0.22, "mountains": 0.22, "planet": 0.26, "moon": 0.26, "northern_lights": 0.24, "rainy_window": 0.26,
         "wolf": 0.24, "owl": 0.24, "full_moon": 0.24, "bookshelf": 0.22, "autumn_tree": 0.24}


# ---------- rendering ----------
def render(name, size=SIZE, aa=4, threshold=18):
    """RGB bytes (row 0 at the top), with adaptive supersampling on edges."""
    pixel = PICTURES[name]()
    k = SIZE / size
    base = [[pixel((x + 0.5) / size, (y + 0.5) / size, int(x * k), int(y * k)) for x in range(size)]
            for y in range(size)]
    out = bytearray(size * size * 3)
    for y in range(size):
        row = base[y]
        for x in range(size):
            c = row[x]
            edge = False
            for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if 0 <= nx < size and 0 <= ny < size:
                    n = base[ny][nx]
                    if abs(n[0] - c[0]) + abs(n[1] - c[1]) + abs(n[2] - c[2]) > threshold:
                        edge = True
                        break
            if edge:
                r = g = b = 0.0
                for j in range(aa):
                    for i in range(aa):
                        s = pixel((x + (i + 0.5) / aa) / size, (y + (j + 0.5) / aa) / size, int(x * k), int(y * k))
                        r, g, b = r + s[0], g + s[1], b + s[2]
                n = aa * aa
                c = (r / n, g / n, b / n)
            o = (y * size + x) * 3
            out[o:o + 3] = (int(min(255, max(0, c[0]))), int(min(255, max(0, c[1]))), int(min(255, max(0, c[2]))))
    return dreamify(bytes(out), size, DREAM.get(name, 0.3))


def _box_blur(ch, w, h, r):
    """Separable box blur of one channel (a flat list), clamping at the edges."""
    tmp = [0.0] * (w * h)
    for y in range(h):
        row = ch[y * w:(y + 1) * w]
        acc = sum(row[min(max(i, 0), w - 1)] for i in range(-r, r + 1))
        for x in range(w):
            tmp[y * w + x] = acc / (2 * r + 1)
            acc += row[min(x + r + 1, w - 1)] - row[max(x - r, 0)]
    out = [0.0] * (w * h)
    for x in range(w):
        col = tmp[x::w]
        acc = sum(col[min(max(i, 0), h - 1)] for i in range(-r, r + 1))
        for y in range(h):
            out[y * w + x] = acc / (2 * r + 1)
            acc += col[min(y + r + 1, h - 1)] - col[max(y - r, 0)]
    return out


def dreamify(rgb, size, strength, vignette=0.14):
    """The dreamy look: screen-blend a blurred copy over the image (the photographers' "Orton effect",
    so light blooms softly while edges stay crisp), plus a gentle plum vignette in the corners."""
    if strength <= 0:
        return rgb
    f = next(f for f in (4, 3, 2, 1) if size % f == 0 and size // f >= 40)
    small, n = downsample(rgb, size, f), size // f
    r = max(1, round(n / 45))
    chans = []
    for c in range(3):
        ch = [float(small[i * 3 + c]) for i in range(n * n)]
        for _ in range(3):  # three box passes ~ a gaussian
            ch = _box_blur(ch, n, n, r)
        chans.append(ch)
    tint = (92, 60, 112)
    out = bytearray(len(rgb))
    for y in range(size):
        fy = min(max((y + 0.5) / f - 0.5, 0.0), n - 1.0)
        y0 = int(fy)
        y1, ty = min(y0 + 1, n - 1), fy - y0
        dy = y / size - 0.5
        for x in range(size):
            fx = min(max((x + 0.5) / f - 0.5, 0.0), n - 1.0)
            x0 = int(fx)
            x1, tx = min(x0 + 1, n - 1), fx - x0
            dx = x / size - 0.5
            vg = vignette * ((dx * dx + dy * dy) * 2) ** 2
            o = (y * size + x) * 3
            for c in range(3):
                ch = chans[c]
                top = ch[y0 * n + x0] + (ch[y0 * n + x1] - ch[y0 * n + x0]) * tx
                bot = ch[y1 * n + x0] + (ch[y1 * n + x1] - ch[y1 * n + x0]) * tx
                b = top + (bot - top) * ty
                v = rgb[o + c]
                screen = 255 - (255 - v) * (255 - b) / 255
                v = v + (screen - v) * strength
                v = v + (tint[c] - v) * vg
                out[o + c] = int(min(255, max(0, v)))
    return bytes(out)


def downsample(rgb, size, factor):
    """Box-filter an RGB image (size x size) down by an integer factor."""
    small = size // factor
    out = bytearray(small * small * 3)
    n = factor * factor
    for y in range(small):
        for x in range(small):
            acc = [0, 0, 0]
            for j in range(factor):
                o = ((y * factor + j) * size + x * factor) * 3
                for i in range(factor):
                    acc[0] += rgb[o]
                    acc[1] += rgb[o + 1]
                    acc[2] += rgb[o + 2]
                    o += 3
            p = (y * small + x) * 3
            out[p:p + 3] = (acc[0] // n, acc[1] // n, acc[2] // n)
    return bytes(out)


# ---------- drawing helpers ----------
def _mix(a, b, k):
    k = 0.0 if k < 0 else 1.0 if k > 1 else k
    return (a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k)


def _ramp(stops, t):
    if t <= stops[0][0]:
        return stops[0][1]
    for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
        if t <= t1:
            return _mix(c0, c1, (t - t0) / (t1 - t0))
    return stops[-1][1]


def _ellipse(u, v, cx, cy, rx, ry):
    """< 1 inside the ellipse."""
    return ((u - cx) / rx) ** 2 + ((v - cy) / ry) ** 2


def _seg(u, v, ax, ay, bx, by):
    """Distance from (u, v) to the segment a-b."""
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((u - ax) * dx + (v - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(u - ax - t * dx, v - ay - t * dy)


def _polka(u, v, base, dot, n=7, r=0.14):
    return dot if math.hypot((u * n) % 1 - 0.5, (v * n) % 1 - 0.5) < r else base


def _in_triangle(px, py, a, b, c):
    def side(p1, p2):
        return (px - p2[0]) * (p1[1] - p2[1]) - (p1[0] - p2[0]) * (py - p2[1])
    d1, d2, d3 = side(a, b), side(b, c), side(c, a)
    return not ((d1 < 0 or d2 < 0 or d3 < 0) and (d1 > 0 or d2 > 0 or d3 > 0))


def heart_at(u, v, cx, cy, s):
    hx, hy = (u - cx) / s, -(v - cy) / s + 0.1
    return (hx * hx + hy * hy - 1) ** 3 - hx * hx * hy ** 3 <= 0


def _sparkle(u, v, cx, cy, r):
    """True inside a four-point sparkle (an astroid)."""
    dx, dy = abs(u - cx) / r, abs(v - cy) / r
    return dx <= 1 and dy <= 1 and math.sqrt(dx) + math.sqrt(dy) < 1


def _hash(a, b):
    h = (a * 73856093 ^ b * 19349663 ^ 0x5bd1e995) & 0xFFFFFFFF
    h ^= h >> 13
    return (h * 0x27d4eb2d) & 0xFFFFFFFF


def _stars(u, v, col, tint=(255, 246, 228), cell=0.05, chance=30, seed=0, vmax=1.0):
    """Scatter small round stars over a night sky (deterministic, anti-aliasing friendly)."""
    if v > vmax:
        return col
    cx, cy = int(u / cell), int(v / cell)
    for gx in (cx - 1, cx, cx + 1):
        for gy in (cy - 1, cy, cy + 1):
            h = _hash(gx + seed * 977, gy - seed * 131)
            if h % 100 >= chance:
                continue
            sx = (gx + ((h >> 8) % 1000) / 1000) * cell
            sy = (gy + ((h >> 18) % 1000) / 1000) * cell
            r = cell * (0.05 + ((h >> 4) % 5) * 0.025)
            d = math.hypot(u - sx, v - sy)
            if d < r:
                return _mix(col, tint, 1.0)
            if d < r * 2.6:
                col = _mix(col, tint, 0.25 * (1 - (d - r) / (r * 1.6)))
    return col


def _dream(u, v, stops, glow=(0.5, 0.45), glow_col=(255, 248, 236), glow_r=0.6, glow_k=0.55,
           bokeh=9, bokeh_cols=((255, 255, 255),), seed=1, dusk=(196, 148, 204), depth=0.32):
    """Dreamy background: a pastel gradient, a soft glow of light, and out-of-focus bokeh circles."""
    col = _ramp(stops, v)
    d = math.hypot(u - glow[0], v - glow[1])
    col = _mix(col, dusk, depth * min(1.0, d / 0.75) ** 2)  # deeper, dusky edges away from the light
    if d < glow_r:
        col = _mix(col, glow_col, glow_k * (1 - d / glow_r) ** 2)
    for i in range(bokeh):
        h = _hash(seed * 31 + i, i * 7 + seed)
        bx, by = (h % 1000) / 1000, ((h >> 10) % 1000) / 1000
        br = 0.03 + ((h >> 20) % 60) / 1000
        dd = math.hypot(u - bx, v - by)
        if dd < br:
            alpha = 0.16 + 0.1 * ((h >> 4) % 3) / 2
            col = _mix(col, bokeh_cols[i % len(bokeh_cols)], alpha * min(1.0, (br - dd) / (br * 0.3)))
    return col


def _fairy_lights(u, v, col, top=0.05, sag=0.07, bulbs=9, seed=0):
    """A sagging string of glowing fairy lights across the top."""
    wire = top + sag * (1 - (2 * u - 1) ** 2)
    if abs(v - wire) < 0.0025:
        return (130, 96, 120)
    warm = [(255, 214, 140), (255, 176, 196), (255, 240, 190), (210, 190, 255)]
    for k in range(bulbs):
        bu = (k + 0.5) / bulbs
        bv = top + sag * (1 - (2 * bu - 1) ** 2) + 0.018
        d = math.hypot(u - bu, v - bv)
        c = warm[(k + seed) % len(warm)]
        if d < 0.011:
            return _mix(c, (255, 255, 255), 0.4)
        if d < 0.05:
            col = _mix(col, c, 0.45 * (1 - d / 0.05) ** 2)
    return col


def _wood(u, v, col, top, base=(222, 178, 150)):
    """A wooden tabletop from `top` down, with soft grain and a lit front edge."""
    if v < top:
        return col
    if v < top + 0.006:
        return _shade(base, 0.3)
    grain = 0.5 + 0.5 * math.sin(v * 210 + math.sin(u * 9) * 2.5 + math.sin(u * 31) * 0.4)
    return _mix(_shade(base, -0.06 * (v - top) * 8), _shade(base, -0.12), grain * 0.35)


def _faint_polka(u, v, col, n=7, r=0.14, k=0.16):
    return _mix(col, (255, 255, 255), k) if math.hypot((u * n) % 1 - 0.5, (v * n) % 1 - 0.5) < r else col


def _shade(col, k):
    """k > 0 lightens towards white, k < 0 darkens."""
    return _mix(col, (255, 255, 255), k) if k >= 0 else _mix(col, (0, 0, 0), -k)


# ---------- the original five ----------
def sunset_sea():
    sky = [(0.0, (43, 16, 85)), (0.24, (98, 36, 122)), (0.42, (214, 86, 132)), (0.53, (255, 146, 132)),
           (0.6, (255, 206, 152))]
    birds = [(0.22, 0.2, 0.022), (0.28, 0.24, 0.016), (0.18, 0.26, 0.013), (0.74, 0.16, 0.014)]

    def px(u, v, x, y):
        if v < 0.6:
            col = _ramp(sky, v)
            for cy, w, x0, x1 in ((0.3, 0.012, 0.08, 0.6), (0.355, 0.008, 0.5, 0.95), (0.22, 0.009, 0.55, 0.9)):
                band = abs(v - cy - 0.008 * math.sin(u * 9 + cy * 20))
                if band < w and x0 < u < x1:
                    edge = min(1.0, (u - x0) * 12, (x1 - u) * 12)
                    col = _mix(col, (255, 176, 176), 0.4 * edge * (1 - band / w))
            d = math.hypot(u - 0.5, v - 0.47)
            if d < 0.13:
                col = _mix((255, 246, 190), (255, 196, 140), (v - 0.34) / 0.26)
            elif d < 0.3:
                col = _mix(col, (255, 222, 168), ((0.3 - d) / 0.17) ** 1.5 * 0.6)
            for bx, by, s in birds:
                if min(_seg(u, v, bx - s, by - s * 0.45, bx, by), _seg(u, v, bx, by, bx + s, by - s * 0.45)) < 0.0035:
                    col = (70, 30, 82)
            if v > 0.5 + 0.05 * math.sin(u * 9 + 1) + 0.025 * math.sin(u * 23):
                col = _mix((112, 54, 124), (92, 42, 110), (v - 0.45) * 6)
            if v > 0.55 + 0.035 * math.sin(u * 13 + 2) + 0.02 * math.sin(u * 31):
                col = (58, 24, 80)
            return col
        col = _mix(_ramp(sky, 1.2 - v), (20, 10, 50), 0.45 + (v - 0.6) * 0.6)
        width = 0.13 * (1 - (v - 0.6) * 1.1)
        if abs(u - 0.5) < width and math.sin(v * 170 + math.sin(u * 30) * 2.5) > 0.25:
            col = _mix(col, (255, 222, 170), 0.65 * (1 - abs(u - 0.5) / width))
        elif math.sin(v * 160 + math.sin(u * 12) * 2) > 0.8:
            col = _mix(col, (255, 210, 170), 0.25 * (1 - abs(u - 0.5) * 2))
        # little sailboat
        if _in_triangle(u, v, (0.74, 0.625), (0.74, 0.69), (0.785, 0.69)) or \
                _in_triangle(u, v, (0.735, 0.64), (0.735, 0.69), (0.705, 0.69)):
            col = (52, 22, 74)
        if 0.69 < v < 0.704 and 0.7 - (v - 0.69) * 1.2 < u < 0.795 - (v - 0.69) * 1.6:
            col = (52, 22, 74)
        return col
    return px


def rings():
    sparkles = [(0.18, 0.2, 0.035), (0.84, 0.16, 0.028), (0.88, 0.8, 0.04), (0.12, 0.82, 0.03), (0.66, 0.9, 0.022)]

    def px(u, v, x, y):
        dx, dy = u - 0.5, v - 0.5
        d = math.hypot(dx, dy)
        hue = (math.atan2(dy, dx) / (2 * math.pi) + d * 1.4) % 1
        band = 0.5 + 0.5 * math.sin(d * 60)
        r, g, b = colorsys.hsv_to_rgb(hue, 0.36 + 0.18 * band, 1.0 - 0.16 * band)
        fade = max(0.0, 1 - d * 0.9)
        col = (r * 255 * fade + 24, g * 255 * fade + 18, b * 255 * fade + 44)
        if d < 0.08:
            col = _mix(col, (255, 250, 240), (0.08 - d) / 0.08)
        for sx, sy, sr in sparkles:
            if _sparkle(u, v, sx, sy, sr):
                col = (255, 255, 255)
        return col
    return px


def planet():
    def px(u, v, x, y):
        col = _mix((8, 10, 34), (34, 14, 64), v)
        neb = 0.5 + 0.5 * math.sin(u * 7 + math.sin(v * 5) * 2) * math.sin(v * 6 + 1.3)
        col = _mix(col, (120, 50, 140), 0.22 * neb * (1 - abs(v - 0.5)))
        col = _stars(u, v, col, seed=3)
        for sx, sy, sr in ((0.14, 0.18, 0.03), (0.86, 0.86, 0.025)):
            if _sparkle(u, v, sx, sy, sr):
                col = (255, 255, 255)
        mx, my = u - 0.8, v - 0.2  # small moon
        if math.hypot(mx, my) < 0.065:
            col = _mix((236, 226, 246), (170, 160, 196), (mx + my + 0.09) * 6)
            for cx, cy, cr in ((-0.02, -0.015, 0.014), (0.02, 0.02, 0.01), (0.015, -0.025, 0.008)):
                if math.hypot(mx - cx, my - cy) < cr:
                    col = _shade(col, -0.15)
        dx, dy = (u - 0.45) / 0.28, (v - 0.52) / 0.28
        ring = (dx * 0.62) ** 2 + (dy * 3.2) ** 2
        in_ring = 0.9 < ring < 1.4 and not (1.08 < ring < 1.13)
        ring_col = _mix((255, 214, 160), (230, 160, 200), (ring - 0.9) * 2)
        if dx * dx + dy * dy < 1:
            light = max(0.12, 1 - math.hypot(dx + 0.45, dy + 0.45) * 0.72)
            band = 0.5 + 0.5 * math.sin(dy * 14 + math.sin(dx * 3) * 1.5)
            base = _mix((76, 156, 255), (156, 92, 232), band)
            if (dx - 0.3) ** 2 + ((dy - 0.25) * 2) ** 2 < 0.03:  # storm spot
                base = (255, 170, 200)
            col = tuple(c * light for c in base)
            if abs(dy - 0.09 * dx - 0.05) < 0.05 and dy > -0.1:  # ring shadow on the planet
                col = _shade(col, -0.35)
            if in_ring and dy > 0:
                col = _mix(col, ring_col, 0.9)
        elif in_ring:
            col = _mix(col, ring_col, 0.85)
        return col
    return px


def retro_rainbow():
    bands = [(0.40, (233, 120, 138)), (0.33, (244, 162, 132)), (0.26, (250, 206, 140)),
             (0.19, (178, 206, 160)), (0.12, (160, 190, 225))]
    clouds = [(0.2, 0.8, 0.09), (0.3, 0.83, 0.07), (0.11, 0.84, 0.06), (0.8, 0.8, 0.09), (0.7, 0.83, 0.07),
              (0.89, 0.84, 0.06), (0.75, 0.2, 0.05), (0.83, 0.21, 0.04), (0.69, 0.22, 0.035)]
    sparkles = [(0.15, 0.25, 0.03), (0.88, 0.45, 0.025), (0.5, 0.18, 0.022), (0.32, 0.12, 0.018)]

    def px(u, v, x, y):
        col = _dream(u, v, [(0, (232, 222, 255)), (0.6, (255, 230, 236)), (1, (255, 214, 226))], glow=(0.5, 0.72),
                     glow_col=(255, 246, 226), glow_r=0.7, glow_k=0.6, seed=4)
        d = math.hypot(u - 0.5, v - 0.78)
        if v < 0.78:
            for r, c in bands:
                if r - 0.064 < d < r:
                    t = (r - d) / 0.064
                    col = _shade(c, 0.25) if t < 0.18 else c
                    break
        for sx, sy, sr in sparkles:
            if _sparkle(u, v, sx, sy, sr):
                col = (255, 255, 255)
        for cx, cy, cr in clouds:
            dd = math.hypot(u - cx, v - cy)
            if dd < cr:
                col = _mix((255, 255, 255), (232, 222, 246), max(0.0, (v - cy) / cr) * 0.9)
        return col
    return px


def smiley():
    ink = (78, 44, 58)
    hearts_at = [(0.12, 0.12), (0.88, 0.14), (0.1, 0.86), (0.9, 0.88), (0.5, 0.09)]

    def px(u, v, x, y):
        col = _dream(u, v, [(0, (255, 218, 234)), (1, (255, 228, 210))], glow=(0.5, 0.5), glow_col=(255, 250, 226),
                     glow_r=0.65, glow_k=0.6, bokeh_cols=((255, 255, 255), (255, 214, 120)), seed=5)
        if (int(u * 8) + int(v * 8)) % 2:
            col = _mix(col, (255, 190, 214), 0.18)
        for hx_, hy_ in hearts_at:
            if heart_at(u, v, hx_, hy_, 0.04):
                col = (255, 120, 160)
        dx, dy = u - 0.5, v - 0.5
        d = math.hypot(dx, dy)
        if d < 0.34 and math.hypot(dx - 0.012, dy - 0.018) < 0.34:
            col = _mix(col, (200, 120, 150), 0.35)  # soft drop shadow
        if d < 0.32:
            col = (226, 150, 52) if d > 0.302 else _mix((255, 226, 120), (255, 196, 84), (d / 0.3) ** 2 + dy)
            if _ellipse(u, v, 0.4, 0.33, 0.09, 0.045) < 1:
                col = _shade(col, 0.45)
            for bx in (-0.18, 0.18):
                if math.hypot(dx - bx, dy - 0.07) < 0.055:
                    col = _mix(col, (255, 140, 170), 0.6)
            for ex in (-0.1, 0.1):
                if ((dx - ex) / 0.038) ** 2 + ((dy + 0.07) / 0.065) ** 2 < 1:
                    col = (255, 255, 255) if math.hypot(dx - ex + 0.01, dy + 0.095) < 0.014 else ink
            if 0.15 < math.hypot(dx, dy + 0.02) < 0.185 and dy > 0.04:
                col = ink
        return col
    return px


# ---------- coin pictures ----------
def mountains():
    sky = [(0.0, (255, 214, 196)), (0.35, (255, 186, 200)), (0.7, (214, 178, 232))]
    ridges = [(0.5, 0.16, 7.0, 0.4, (196, 164, 226)), (0.62, 0.13, 9.0, 2.1, (152, 114, 188)),
              (0.76, 0.1, 12.0, 4.0, (104, 70, 140))]
    birds = [(0.24, 0.22, 0.02), (0.3, 0.26, 0.014), (0.36, 0.2, 0.012)]

    def ridge_top(u, base, amp, freq, phase):
        return base - amp * (1 - abs(math.sin(u * freq / 2 + phase))) - 0.02 * math.sin(u * freq * 1.7 + phase)

    def px(u, v, x, y):
        col = _ramp(sky, v)
        d = math.hypot(u - 0.68, v - 0.3)
        if d < 0.09:
            col = (255, 246, 220)
        elif d < 0.2:
            col = _mix(col, (255, 236, 208), ((0.2 - d) / 0.11) ** 1.5 * 0.65)
        for bx, by, s in birds:
            if min(_seg(u, v, bx - s, by - s * 0.45, bx, by), _seg(u, v, bx, by, bx + s, by - s * 0.45)) < 0.003:
                col = (120, 80, 130)
        for i, (base, amp, freq, phase, c) in enumerate(ridges):
            top = ridge_top(u, base, amp, freq, phase)
            if v > top:
                col = _mix(c, (60, 36, 90), min(0.45, (v - top) * 0.8))
                if i == 0 and v < top + 0.03 + 0.01 * math.sin(u * 60):  # snow caps
                    col = _mix((255, 250, 255), c, (v - top) / 0.05)
            if i < 2 and top - 0.035 < v < top + 0.01:  # mist above the next ridge
                nb = ridges[i + 1]
                if v < ridge_top(u, *nb[:4]):
                    col = _mix(col, (255, 230, 240), 0.18)
        front = ridge_top(u, *ridges[2][:4])
        for k in range(26):  # pine trees along the front ridge
            tx = (k + 0.5) / 26 + 0.01 * math.sin(k * 7)
            ty = ridge_top(tx, *ridges[2][:4]) + 0.012
            h = 0.05 + 0.02 * math.sin(k * 3.3) ** 2
            if _in_triangle(u, v, (tx, ty - h), (tx - h * 0.32, ty), (tx + h * 0.32, ty)):
                col = (66, 40, 92) if v > front else (82, 52, 108)
        return col
    return px


def moon():
    clouds = [(0.12, 0.86, 0.12), (0.3, 0.82, 0.13), (0.5, 0.86, 0.12), (0.7, 0.81, 0.14),
              (0.9, 0.85, 0.12), (0.2, 0.97, 0.14), (0.6, 0.98, 0.15), (1.0, 0.96, 0.12)]

    def px(u, v, x, y):
        col = _mix((24, 20, 66), (98, 64, 140), v)
        col = _stars(u, v, col, seed=5, vmax=0.8)
        for sx, sy, sr in ((0.82, 0.14, 0.03), (0.16, 0.3, 0.022), (0.9, 0.5, 0.02)):
            if _sparkle(u, v, sx, sy, sr):
                col = (255, 246, 220)
        t = (u - 0.62) / 0.24  # shooting star streak
        if 0 < t < 1 and abs((v - 0.08) - t * 0.1) < 0.004 * (1 - t) + 0.001:
            col = _mix(col, (255, 246, 220), 1 - t)
        glow = math.hypot(u - 0.48, v - 0.4)
        if glow < 0.36:
            col = _mix(col, (255, 220, 190), (0.36 - glow) * 0.6)
        if glow < 0.22 and math.hypot(u - 0.57, v - 0.33) > 0.19:
            col = _mix((255, 236, 170), (240, 196, 120), (u - 0.3) * 2.5) if glow < 0.207 else (232, 186, 110)
            d = math.hypot(u - 0.355, v - 0.43)  # sleepy closed eye
            if 0.022 < d < 0.03 and v > 0.43:
                col = (150, 104, 80)
            if _ellipse(u, v, 0.37, 0.485, 0.025, 0.014) < 1:
                col = _mix(col, (255, 160, 170), 0.6)
        for cx, cy, r in clouds:
            d = math.hypot(u - cx, (v - cy) * 1.3)
            if d < r:
                col = _mix((255, 222, 238), (206, 180, 238), (v - 0.7) * 2.6)
                if (v - cy) < -r * 0.45:
                    col = _shade(col, 0.25)
                if d > r - 0.012:
                    col = _mix(col, (150, 120, 190), 0.3)
        return col
    return px


def hearts():
    colors = [(255, 120, 150), (255, 160, 130), (196, 150, 235)]
    spots = [(0.18 + 0.32 * i + (0.16 if j % 2 else 0), 0.17 + 0.32 * j, colors[(i + j) % 3])
             for j in range(3) for i in range(-1, 3)]
    sparkles = [(0.34, 0.33, 0.02), (0.66, 0.66, 0.02), (0.02, 0.5, 0.018), (0.5, 0.98, 0.018)]

    def px(u, v, x, y):
        a, b = int(u * 12) % 2, int(v * 12) % 2
        col = _dream(u, v, [(0, (255, 230, 240)), (1, (240, 216, 252))], glow=(0.5, 0.5), glow_r=0.7, bokeh=0)
        col = _mix(col, (255, 176, 204), (0.0, 0.12, 0.12, 0.24)[a + 2 * b])
        for sx, sy, sr in sparkles:
            if _sparkle(u, v, sx, sy, sr):
                return (255, 255, 255)
        for cx, cy, c in spots:
            dx, dy = u - cx, v - cy
            if abs(dx) < 0.14 and abs(dy) < 0.14:
                if heart_at(u, v, cx + 0.008, cy + 0.012, 0.1) and not heart_at(u, v, cx, cy, 0.1):
                    return _mix(col, (200, 120, 150), 0.4)  # soft shadow
                if heart_at(u, v, cx, cy, 0.085):
                    shade = _shade(c, -0.14 * max(0.0, (dx + dy) * 8))
                    if _ellipse(u, v, cx - 0.035, cy - 0.03, 0.022, 0.014) < 1:
                        return (255, 252, 252)
                    return shade
                if heart_at(u, v, cx, cy, 0.1):
                    return (255, 255, 255)
        return col
    return px


def blossom():
    def branch(u):
        return 0.42 + 0.12 * math.sin(u * 3.2 + 0.3)

    flowers = [(t, branch(t) + (0.07 if k % 2 else -0.08), 0.095 - 0.015 * (k % 3), k * 0.7)
               for k, t in enumerate((0.14, 0.27, 0.4, 0.52, 0.64, 0.76, 0.88))]
    buds = [(0.2, branch(0.2) - 0.02), (0.58, branch(0.58) + 0.025), (0.94, branch(0.94) - 0.01)]
    petals = [(0.15, 0.82, 0.4), (0.42, 0.9, 1.2), (0.7, 0.78, 2.0), (0.86, 0.95, 0.7), (0.3, 0.68, 2.6),
              (0.58, 0.62, 1.7), (0.92, 0.66, 0.2), (0.08, 0.6, 1.0)]
    bokeh = [(0.15, 0.15, 0.09), (0.8, 0.12, 0.12), (0.62, 0.85, 0.1), (0.1, 0.9, 0.08), (0.4, 0.08, 0.06)]

    def px(u, v, x, y):
        col = _ramp([(0, (196, 226, 255)), (0.55, (255, 222, 236)), (1, (255, 236, 220))], v)
        for bx, by, br in bokeh:
            if math.hypot(u - bx, v - by) < br:
                col = _mix(col, (255, 255, 255), 0.22)
        if u < 0.97:
            thick = 0.035 * (1 - u) + 0.008
            off = v - branch(u)
            if abs(off) < thick:
                col = (126, 82, 82) if off < -thick * 0.3 else (98, 60, 64)
            twig = branch(0.5) + (u - 0.5) * 0.6
            if 0.5 < u < 0.78 and abs(v - twig) < 0.008 + 0.01 * (0.78 - u):
                col = (106, 66, 70)
        for bx, by in buds:
            if _ellipse(u, v, bx, by, 0.014, 0.02) < 1:
                col = (255, 140, 180)
        for cx, cy, r, rot in flowers:
            dx, dy = u - cx, v - cy
            d = math.hypot(dx, dy)
            if d < r:
                ang = math.atan2(dy, dx) + rot
                petal = abs(math.cos(2.5 * ang))
                edge = r * (0.62 + 0.38 * petal)
                notch = r * (0.96 - 0.12 * max(0.0, 1 - abs(math.sin(2.5 * ang)) * 6))
                if d < r * 0.2:
                    col = (240, 170, 80)
                    for k in range(6):  # stamens
                        sa = k * math.pi / 3 + rot
                        if math.hypot(dx - math.cos(sa) * r * 0.17, dy - math.sin(sa) * r * 0.17) < r * 0.045:
                            col = (190, 90, 70)
                elif d < min(edge, notch):
                    col = _mix((255, 248, 252), (255, 144, 188), (d / r) ** 1.3)
                    if petal < 0.15:
                        col = _shade(col, -0.08)
        for cx, cy, rot in petals:
            ex, ey = u - cx, v - cy
            lx, ly = ex * math.cos(rot) + ey * math.sin(rot), -ex * math.sin(rot) + ey * math.cos(rot)
            if (lx / 0.022) ** 2 + (ly / 0.012) ** 2 < 1:
                col = (255, 176 + 30 * (ly > 0), 206)
        return col
    return px


def kitty():
    ink, fur, inner, blush = (110, 70, 84), (255, 238, 222), (255, 182, 200), (255, 170, 190)
    ears = [((0.24, 0.42), (0.3, 0.12), (0.47, 0.34)), ((0.76, 0.42), (0.7, 0.12), (0.53, 0.34))]
    inner_ears = [((0.29, 0.38), (0.31, 0.2), (0.42, 0.34)), ((0.71, 0.38), (0.69, 0.2), (0.58, 0.34))]

    def px(u, v, x, y):
        col = _faint_polka(u, v, _dream(u, v, [(0, (212, 240, 234)), (1, (228, 216, 250))], glow=(0.5, 0.5),
                                        glow_col=(255, 246, 232), glow_k=0.6, seed=7))
        cushion = _ellipse(u, v, 0.5, 0.95, 0.48, 0.11)
        if cushion < 1:
            col = _mix((236, 190, 222), (206, 160, 206), max(0.0, (v - 0.88) * 8))
            if math.hypot((u * 6) % 1 - 0.5, (v - 0.95) * 6) < 0.08:
                col = _shade(col, -0.12)  # button tufts
        if v > 0.85 and _ellipse(u, v, 0.5, 0.9, 0.36, 0.06) < 1:
            col = _mix(col, (150, 120, 170), 0.35)  # shadow under the head
        yd = math.hypot(u - 0.86, v - 0.78)
        if yd < 0.075:  # ball of yarn
            col = _mix((255, 196, 120), (232, 150, 96), (u - 0.8) * 6)
            if math.sin((u - v) * 90) > 0.6 or math.sin((u + v * 0.6) * 70) > 0.7:
                col = _shade(col, 0.22)
        for t in range(40):  # loose strand
            tu = 0.86 - t * 0.012
            tv = 0.85 + 0.03 * math.sin(t * 0.5)
            if math.hypot(u - tu, v - tv) < 0.004 and t > 4:
                col = (255, 186, 110)
        for a, b, c in ears:
            if _in_triangle(u, v, a, b, c):
                col = ink
        for a, b, c in inner_ears:
            if _in_triangle(u, v, a, b, c):
                col = _mix(inner, (255, 222, 230), (0.38 - v) * 3)
        ex, ey = (u - 0.5) / 0.32, (v - 0.58) / 0.27
        e = ex * ex + ey * ey
        if e < 1.12:
            col = ink
        if e < 1:
            col = _mix(fur, (246, 214, 196), max(0.0, ey) ** 2)
            for k in (-1, 0, 1):  # forehead stripes
                if _seg(u, v, 0.5 + k * 0.045, 0.33, 0.5 + k * 0.035, 0.39 - abs(k) * 0.01) < 0.008:
                    col = (240, 196, 160)
            for bx in (0.31, 0.69):
                if ((u - bx) / 0.055) ** 2 + ((v - 0.66) / 0.03) ** 2 < 1:
                    col = _mix(fur, blush, 0.8)
            for cx in (0.38, 0.62):  # happy closed eyes
                d = math.hypot(u - cx, v - 0.58)
                if 0.04 < d < 0.056 and v < 0.58:
                    col = ink
            if _in_triangle(u, v, (0.47, 0.62), (0.53, 0.62), (0.5, 0.655)):
                col = (240, 130, 150)
            for mx in (0.47, 0.53):  # "w" mouth
                d = math.hypot(u - mx, v - 0.665)
                if 0.022 < d < 0.032 and v > 0.665:
                    col = ink
            for wy, slope in ((0.64, -0.08), (0.68, 0.0), (0.72, 0.08)):  # whiskers
                for side in (-1, 1):
                    dx = (u - 0.5) * side
                    if 0.13 < dx < 0.3 and abs(v - (wy + slope * (dx - 0.13))) < 0.004:
                        col = ink
        # collar and bell under the chin
        collar = 0.845 - 0.9 * (u - 0.5) ** 2  # follows the curve of the chin
        if abs(v - collar) < 0.016 and abs(u - 0.5) < 0.2:
            col = (255, 120, 160) if v > collar - 0.008 else (255, 160, 190)
        if math.hypot(u - 0.5, v - 0.885) < 0.03:
            col = (255, 214, 102) if math.hypot(u - 0.49, v - 0.877) > 0.008 else (255, 250, 220)
            if abs(u - 0.5) < 0.004 and v > 0.89:
                col = (190, 140, 50)
        return col
    return px


# ---------- Softslide Plus: Cozy Café ----------
def teacup():
    cup, cup_dark, tea = (196, 234, 222), (140, 198, 184), (200, 142, 104)

    def px(u, v, x, y):
        col = _faint_polka(u, v, _dream(u, v, [(0, (255, 228, 238)), (1, (255, 216, 210))], glow=(0.5, 0.4),
                                        glow_col=(255, 246, 226), glow_k=0.7, seed=11))
        col = _fairy_lights(u, v, col, seed=1)
        col = _wood(u, v, col, 0.86)
        for k in (-1, 0, 1):  # steam
            if 0.14 < v < 0.42 and abs(u - (0.5 + 0.09 * k + 0.025 * math.sin(v * 26 + k * 2))) < 0.011:
                col = _mix(col, (255, 255, 255), 0.85 * min(1, (v - 0.14) * 8))
        if _ellipse(u, v, 0.5, 0.815, 0.4, 0.08) < 1:  # saucer shadow
            col = _mix(col, (220, 170, 190), 0.4)
        sau = _ellipse(u, v, 0.5, 0.8, 0.38, 0.075)
        if sau < 1:
            col = (226, 214, 244) if sau > 0.72 else _mix((252, 248, 255), (232, 224, 248), (v - 0.76) * 6)
        if _ellipse(u, v, 0.18, 0.8, 0.07, 0.035) < 1:  # cookie on the saucer
            col = (226, 170, 110) if _ellipse(u, v, 0.18, 0.8, 0.07, 0.035) > 0.65 else (240, 192, 130)
            for ccx, ccy in ((0.16, 0.795), (0.2, 0.81), (0.19, 0.79)):
                if math.hypot(u - ccx, (v - ccy) * 1.6) < 0.009:
                    col = (110, 64, 48)
        if 0.82 < u < 0.9 and abs(v - (0.78 + (u - 0.82) * 0.25)) < 0.008:  # spoon handle
            col = (214, 206, 226)
        if _ellipse(u, v, 0.8, 0.775, 0.028, 0.018) < 1:
            col = (230, 224, 240)
        if u > 0.72 and 0.045 < math.hypot(u - 0.76, (v - 0.6) * 0.9) < 0.085:  # handle
            col = _mix(cup_dark, cup, (0.6 - v) * 4)
        if v > 0.5 and _ellipse(u, v, 0.5, 0.5, 0.27, 0.29) < 1:  # bowl
            col = _mix(_shade(cup, 0.15), cup_dark, max(0.0, (u - 0.38) * 2.2))
            if _ellipse(u, v, 0.36, 0.6, 0.03, 0.07) < 1:
                col = _shade(col, 0.4)
            if heart_at(u, v, 0.52, 0.64, 0.055):
                col = (255, 140, 170)
        rim = _ellipse(u, v, 0.5, 0.5, 0.27, 0.055)
        if rim < 1:
            col = (255, 255, 255) if rim > 0.62 else _mix(tea, (226, 176, 138), max(0.0, 0.5 - v) * 18)
            if _ellipse(u, v, 0.44, 0.493, 0.06, 0.012) < 1 and rim <= 0.62:
                col = (236, 196, 160)
        return col
    return px


def boba():
    tea, foam, outline = (238, 204, 166), (248, 232, 214), (168, 116, 96)
    hearts_at = [(0.18, 0.2), (0.82, 0.3), (0.86, 0.72), (0.14, 0.68)]

    def half_width(v):
        return 0.2 - 0.06 * (v - 0.32) / 0.56

    def px(u, v, x, y):
        col = _faint_polka(u, v, _dream(u, v, [(0, (226, 214, 252)), (1, (255, 216, 236))], glow=(0.5, 0.5),
                                        glow_k=0.6, bokeh_cols=((255, 255, 255), (255, 190, 220)), seed=12), 6, 0.1)
        for hx_, hy_ in hearts_at:
            if heart_at(u, v, hx_, hy_, 0.03):
                col = (255, 170, 200)
        if v < 0.11 + 0.028 * abs(math.sin(u * 8 * math.pi)):  # striped café awning
            col = (255, 150, 186) if int(u * 8) % 2 == 0 else (255, 246, 248)
            if v < 0.012:
                col = (214, 110, 150)
        col = _wood(u, v, col, 0.885, (226, 186, 168))
        if _ellipse(u, v, 0.5, 0.9, 0.2, 0.03) < 1:
            col = _mix(col, (180, 160, 220), 0.5)
        if 0.04 < v < 0.36 and abs(u - (0.56 - (v - 0.04) * 0.12)) < 0.022:  # striped straw
            col = (255, 140, 182) if int(v * 40) % 2 else (255, 214, 230)
        if 0.32 < v < 0.88:
            hw = half_width(v)
            if abs(u - 0.5) < hw:
                body = _mix(foam, tea, min(1, (v - 0.36) * 8)) if v < 0.45 else _mix(tea, (220, 176, 136), (v - 0.45) * 2)
                col = outline if (abs(u - 0.5) > hw - 0.012 or v > 0.868) else body
                if col is body and u - 0.5 < -hw + 0.05:
                    col = _shade(body, 0.3)  # glassy highlight
                for px_, py_ in ((0.42, 0.8), (0.5, 0.82), (0.58, 0.8), (0.46, 0.74), (0.55, 0.75), (0.39, 0.73),
                                 (0.61, 0.73), (0.5, 0.69)):
                    d = math.hypot(u - px_, v - py_)
                    if d < 0.033:
                        col = (255, 255, 255) if math.hypot(u - px_ + 0.01, v - py_ + 0.012) < 0.008 else \
                            _mix((96, 58, 58), (60, 34, 38), d / 0.033)
                if 0.5 < v < 0.6 and abs(u - 0.5) < 0.09 and abs(v - 0.55) < 0.032:  # little café label
                    col = (255, 246, 240) if abs(v - 0.55) < 0.026 else (214, 160, 130)
                    if heart_at(u, v, 0.5, 0.552, 0.016):
                        col = (255, 140, 176)
        lid = _ellipse(u, v, 0.5, 0.32, 0.215, 0.06)
        if lid < 1 and v < 0.34:
            col = (214, 198, 240) if lid > 0.75 else _mix((255, 252, 255), (236, 226, 250), (v - 0.26) * 10)
        return col
    return px


def bunny():
    ink, fur, inner = (150, 112, 128), (255, 252, 250), (255, 190, 206)
    flowers = [(0.1, 0.9, (255, 214, 102)), (0.24, 0.94, (255, 160, 190)), (0.78, 0.92, (190, 170, 250)),
               (0.9, 0.88, (255, 214, 102)), (0.62, 0.96, (255, 160, 190)), (0.4, 0.97, (190, 170, 250))]

    def px(u, v, x, y):
        col = _dream(u, v, [(0, (214, 226, 255)), (0.55, (255, 224, 234)), (0.8, (255, 230, 214))], glow=(0.8, 0.2),
                     glow_col=(255, 248, 222), glow_r=0.55, glow_k=0.75, seed=13)
        for cx, cy, cr in ((0.15, 0.15, 0.05), (0.22, 0.14, 0.04), (0.84, 0.22, 0.05), (0.9, 0.21, 0.035)):
            if math.hypot(u - cx, v - cy) < cr:
                col = (255, 255, 255)
        if v > 0.8 + 0.02 * math.sin(u * 30):  # grass
            col = _mix((196, 234, 200), (160, 210, 172), (v - 0.8) * 4)
            if math.sin(u * 140) > 0.6 and v < 0.84 + 0.02 * math.sin(u * 30):
                col = _shade(col, -0.08)
        for fx, fy, fc in flowers:
            for k in range(5):
                a = k * 2 * math.pi / 5
                if math.hypot(u - fx - math.cos(a) * 0.016, v - fy - math.sin(a) * 0.016) < 0.012:
                    col = fc
            if math.hypot(u - fx, v - fy) < 0.009:
                col = (255, 250, 230)
        for ex in (0.39, 0.61):  # ears
            e = _ellipse(u, v, ex, 0.24, 0.075, 0.19)
            if e < 1.12:
                col = ink
            if e < 1:
                col = _mix(inner, (255, 220, 228), max(0.0, (0.3 - v) * 3)) if _ellipse(u, v, ex, 0.26, 0.036, 0.13) < 1 \
                    else _mix(fur, (240, 232, 236), (u - ex + 0.07) * 4)
        for k in range(5):  # flower on the left ear
            a = k * 2 * math.pi / 5
            if math.hypot(u - 0.33 - math.cos(a) * 0.02, v - 0.1 - math.sin(a) * 0.02) < 0.016:
                col = (255, 150, 186)
        if math.hypot(u - 0.33, v - 0.1) < 0.012:
            col = (255, 230, 140)
        e = _ellipse(u, v, 0.5, 0.56, 0.26, 0.21)
        if e < 1.1:
            col = ink
        if e < 1:
            col = _mix(fur, (240, 232, 238), max(0.0, (v - 0.56) * 4))
            for ex in (0.41, 0.59):
                if math.hypot(u - ex, v - 0.54) < 0.024:
                    col = (255, 255, 255) if math.hypot(u - ex + 0.008, v - 0.532) < 0.008 else (70, 46, 60)
                if _ellipse(u, v, ex + (0.06 if ex > 0.5 else -0.06), 0.61, 0.045, 0.024) < 1:
                    col = _mix(fur, (255, 170, 190), 0.75)
            if _in_triangle(u, v, (0.48, 0.595), (0.52, 0.595), (0.5, 0.62)):
                col = (240, 130, 150)
            for mx in (0.483, 0.517):
                d = math.hypot(u - mx, v - 0.625)
                if 0.014 < d < 0.023 and v > 0.625:
                    col = ink
        return col
    return px


def cake():
    sponge, cream, berry = (250, 222, 160), (255, 252, 246), (236, 76, 100)

    def px(u, v, x, y):
        col = _faint_polka(u, v, _dream(u, v, [(0, (212, 242, 232)), (1, (255, 234, 224))], glow=(0.5, 0.4),
                                        glow_col=(255, 248, 230), glow_k=0.65, seed=14))
        col = _wood(u, v, col, 0.88, (230, 196, 176))
        for bu, bv in ((0.1, 0.93), (0.15, 0.96), (0.9, 0.95), (0.06, 0.97)):  # loose berries
            if heart_at(u, v, bu, bv, 0.025):
                col = (230, 70, 96)
        if 0.82 < u < 0.95 and abs((u - 0.82) * -2.4 + 0.92 - v) < 0.012 and v > 0.62:  # fork handle
            col = (226, 222, 236)
        for k in range(4):  # fork tines
            tu = 0.925 + k * 0.012
            if abs(u - tu) < 0.004 and 0.5 < v < 0.6:
                col = (226, 222, 236)
        if 0.915 < u < 0.97 and 0.59 < v < 0.625:
            col = (226, 222, 236)
        if _ellipse(u, v, 0.5, 0.815, 0.41, 0.085) < 1:
            col = _mix(col, (160, 200, 186), 0.45)
        plate = _ellipse(u, v, 0.5, 0.8, 0.39, 0.08)
        if plate < 1:
            col = (226, 230, 246) if plate > 0.72 else _mix((255, 255, 255), (236, 238, 250), (v - 0.76) * 6)
            for cx, cy in ((0.22, 0.81), (0.8, 0.79), (0.76, 0.82)):  # crumbs
                if math.hypot(u - cx, (v - cy) * 1.5) < 0.008:
                    col = (240, 200, 140)
        if 0.24 < u < 0.76 and 0.44 < v < 0.79:
            side = max(0.0, (u - 0.6) * 1.2)
            if v > 0.68:
                col = _shade(sponge, -side * 0.5)
                if _hash(int(u * 120), int(v * 120)) % 7 == 0:
                    col = _shade(col, -0.08)  # sponge texture
            elif v > 0.6:
                col = cream
                for k in range(5):
                    cx = 0.29 + k * 0.105
                    if math.hypot(u - cx, (v - 0.64) * 1.6) < 0.045:
                        col = berry if math.hypot(u - cx, (v - 0.64) * 1.6) > 0.015 else (255, 214, 220)
            elif v > 0.51:
                col = _shade(sponge, -side * 0.5)
                if _hash(int(u * 120), int(v * 120)) % 7 == 0:
                    col = _shade(col, -0.08)
            else:
                col = cream
            drip = 0.51 + 0.025 * max(0.0, math.sin(u * 40))
            if 0.5 < v < drip:
                col = cream
        for k in range(6):  # whipped cream dollops
            cx = 0.28 + k * 0.088
            d = math.hypot(u - cx, v - 0.435)
            if d < 0.045:
                col = (255, 255, 255) if math.hypot(u - cx + 0.012, v - 0.425) < 0.012 else _mix(cream, (236, 228, 220), d / 0.045)
        if heart_at(u, v, 0.5, 0.33, 0.09):  # strawberry
            col = _mix(berry, (200, 50, 80), max(0.0, (u - 0.5) * 6))
            gx, gy = (u - 0.5) * 40, (v - 0.3) * 40
            if abs(gx - round(gx)) < 0.12 and abs(gy - round(gy)) < 0.18 and (round(gx) + round(gy)) % 2 == 0:
                col = (255, 226, 150)
            if _ellipse(u, v, 0.46, 0.3, 0.02, 0.012) < 1:
                col = _shade(berry, 0.5)
        for lx in (-1, 1):
            if _ellipse(u, v, 0.5 + 0.035 * lx, 0.245, 0.04, 0.018) < 1:
                col = (110, 186, 110)
        if _ellipse(u, v, 0.62, 0.43, 0.03, 0.014) < 1:  # mint leaf
            col = (126, 206, 140)
        return col
    return px


def macarons():
    stack = [(0.72, (255, 170, 196)), (0.5, (176, 226, 196)), (0.28, (206, 182, 244))]  # bottom to top

    def px(u, v, x, y):
        col = _faint_polka(u, v, _dream(u, v, [(0, (255, 232, 224)), (1, (255, 214, 232))], glow=(0.5, 0.45),
                                        glow_k=0.6, bokeh_cols=((255, 255, 255), (220, 200, 255)), seed=15))
        doily = _ellipse(u, v, 0.5, 0.84, 0.44, 0.11)
        ang = math.atan2((v - 0.84) / 0.11, (u - 0.5) / 0.44)
        if doily < 1 + 0.08 * math.sin(ang * 24):  # lace doily
            col = (255, 252, 250)
            if math.sin(doily * 40) > 0.6 or math.sin(ang * 48) > 0.85:
                col = (246, 232, 236)
        for k, (pu, pv, rot) in enumerate(((0.12, 0.3, 0.4), (0.86, 0.22, 1.9), (0.9, 0.6, 2.6), (0.1, 0.7, 1.1),
                                           (0.22, 0.12, 2.2), (0.78, 0.92, 0.7))):
            ex, ey = u - pu, v - pv
            lx, ly = ex * math.cos(rot) + ey * math.sin(rot), -ex * math.sin(rot) + ey * math.cos(rot)
            if (lx / 0.03) ** 2 + (ly / 0.016) ** 2 < 1:
                col = (255, 180, 206) if k % 2 else (226, 200, 255)
        if _ellipse(u, v, 0.5, 0.84, 0.34, 0.05) < 1:
            col = _mix(col, (220, 180, 170), 0.4)
        for sx, sy, sr in ((0.14, 0.2, 0.03), (0.86, 0.36, 0.025), (0.88, 0.76, 0.022), (0.12, 0.62, 0.02)):
            if _sparkle(u, v, sx, sy, sr):
                col = (255, 214, 120)
        for cy, shell in stack:
            for dy in (0.05, -0.05):  # bottom shell, then top shell
                e = _ellipse(u, v, 0.5, cy + dy, 0.25, 0.072)
                if e < 1:
                    col = _mix(_shade(shell, 0.12), _shade(shell, -0.1), (u - 0.25) * 2)
                    if dy < 0 and _ellipse(u, v, 0.42, cy + dy - 0.025, 0.09, 0.02) < 1:
                        col = _shade(shell, 0.45)
                    if abs(v - (cy + dy * 0.45)) < 0.013:  # ruffled "feet"
                        col = _mix(shell, (255, 255, 255), 0.22 + 0.18 * math.sin(u * 110))
            if _ellipse(u, v, 0.5, cy, 0.225, 0.03) < 1:
                col = _mix((255, 250, 240), (238, 226, 214), (u - 0.3) * 2)
        return col
    return px


def donut():
    sprinkles = [(a * 0.61 % (2 * math.pi), 0.16 + (a * 0.37 % 1) * 0.11, a * 1.7 % math.pi,
                  [(255, 255, 255), (255, 214, 102), (130, 200, 255), (150, 230, 170)][a % 4]) for a in range(40)]

    def px(u, v, x, y):
        col = _faint_polka(u, v, _dream(u, v, [(0, (224, 214, 255)), (1, (214, 232, 255))], glow=(0.5, 0.48),
                                        glow_k=0.6, bokeh_cols=((255, 255, 255), (255, 200, 226)), seed=16), 6, 0.1)
        if abs(u - 0.5) + abs(v - 0.53) < 0.44:  # gingham napkin, turned 45 degrees
            a, b = int((u + v) * 14) % 2, int((u - v + 1) * 14) % 2
            col = [(255, 250, 252), (255, 214, 228), (255, 214, 228), (250, 180, 206)][a + 2 * b]
        else:
            cx, cy = int(u * 14), int(v * 14)
            h = _hash(cx + 400, cy)
            sx, sy = (cx + 0.2 + (h % 60) / 100) / 14, (cy + 0.2 + ((h >> 8) % 60) / 100) / 14
            rot = (h >> 16) % 314 / 100
            ex, ey = u - sx, v - sy
            if abs(ex * math.cos(rot) + ey * math.sin(rot)) < 0.012 and abs(-ex * math.sin(rot) + ey * math.cos(rot)) < 0.004:
                col = [(255, 255, 255), (255, 214, 102), (130, 200, 255), (150, 230, 170), (255, 150, 190)][h % 5]
        if 0.12 < math.hypot(u - 0.515, v - 0.545) < 0.33:
            col = _mix(col, (170, 150, 210), 0.45)  # drop shadow
        dx, dy = u - 0.5, v - 0.52
        d, ang = math.hypot(dx, dy), math.atan2(dy, dx)
        if 0.11 < d < 0.32:
            col = _mix((246, 204, 146), (204, 146, 92), max(0.0, dy * 2.2 + (d - 0.2) * 1.5))
            if 0.135 + 0.008 * math.sin(ang * 9) < d < 0.285 + 0.02 * math.sin(ang * 7 + 1):
                col = _mix((255, 168, 204), (238, 128, 176), max(0.0, dy * 2 + 0.2))
                if 0.17 < d < 0.24 and -2.6 < ang < -1.4:
                    col = (255, 210, 228)
                for sa, sr, rot, sc in sprinkles:
                    ex, ey = dx - sr * math.cos(sa), dy - sr * math.sin(sa)
                    lx, ly = ex * math.cos(rot) + ey * math.sin(rot), -ex * math.sin(rot) + ey * math.cos(rot)
                    if abs(lx) < 0.018 and abs(ly) < 0.006:
                        col = sc
            if 0.11 < d < 0.125:
                col = _shade(col, -0.18)  # inner edge shadow
        return col
    return px


def plant():
    leaves = [(-62, (98, 178, 120)), (-30, (118, 196, 136)), (0, (98, 178, 120)),
              (30, (118, 196, 136)), (62, (98, 178, 120))]

    def px(u, v, x, y):
        col = _dream(u, v, [(0, (255, 242, 230)), (1, (255, 218, 216))], glow=(0.22, 0.2), glow_col=(255, 252, 238),
                     glow_r=0.75, glow_k=0.55, bokeh=6, seed=17)
        if 0.08 < u < 0.36 and 0.06 < v < 0.34:  # window light
            col = _mix(col, (255, 255, 255), 0.35 if (abs(u - 0.22) > 0.008 and abs(v - 0.2) > 0.008) else 0.05)
        col = _fairy_lights(u, v, col, top=0.03, sag=0.05, seed=2)
        col = _wood(u, v, col, 0.9, (214, 170, 140))
        for k, (bc, h) in enumerate((((176, 150, 226), 0.04), ((255, 170, 186), 0.035), ((150, 206, 186), 0.045))):
            top = 0.9 - sum(x[1] for x in (((0, 0), 0.04), ((0, 0), 0.035), ((0, 0), 0.045))[:k + 1])
            if 0.72 + k * 0.01 < u < 0.94 - k * 0.012 and top < v < top + h:  # stack of books
                col = bc if not (top + h * 0.4 < v < top + h * 0.55) else _shade(bc, 0.35)
        if _ellipse(u, v, 0.5, 0.92, 0.24, 0.035) < 1:
            col = _mix(col, (200, 150, 140), 0.45)
        for deg, leaf in leaves:
            a = math.radians(deg)
            cx, cy = 0.5 + 0.2 * math.sin(a), 0.6 - 0.2 * math.cos(a)
            ex, ey = u - cx, v - cy
            lx, ly = ex * math.cos(a) + ey * math.sin(a), -ex * math.sin(a) + ey * math.cos(a)
            if (lx / 0.09) ** 2 + (ly / 0.17) ** 2 < 1:
                hole = abs(lx) / 0.09 > 0.5 and (ly * 10 + 0.35) % 1 < 0.22 and abs(ly) < 0.13  # monstera splits
                if not hole:
                    col = (70, 140, 96) if abs(lx) < 0.006 else _mix(_shade(leaf, 0.15), _shade(leaf, -0.12), lx * 6 + 0.5)
            sx, sy = u - 0.5, v - 0.6
            t = sx * math.sin(a) - sy * math.cos(a)
            if 0 < t < 0.06 and abs(sx * math.cos(a) + sy * math.sin(a)) < 0.006:
                col = (70, 140, 96)
        if 0.58 < v < 0.9:
            hw = 0.19 - 0.05 * (v - 0.6) / 0.3
            if v < 0.6:
                hw = 0.17
            if abs(u - 0.5) < hw:
                col = (120, 82, 66) if v < 0.6 else _mix((240, 156, 124), (214, 126, 98), (u - 0.38) * 2.5)
                if 0.6 < v < 0.66:
                    col = _shade(col, -0.1)
                if 0.8 < v < 0.815:
                    col = (255, 220, 200)  # stripe on the pot
                if 0.7 < v < 0.76 and math.hypot((u * 30) % 1 - 0.5, (v - 0.73) * 30) < 0.32:
                    col = (255, 232, 214)  # dotted band
        return col
    return px


def happy_cloud():
    puffs = [(0.3, 0.42, 0.13), (0.45, 0.33, 0.17), (0.62, 0.36, 0.15), (0.74, 0.46, 0.11), (0.5, 0.48, 0.16)]
    hearts_at = [(0.3, 0.7), (0.47, 0.8), (0.64, 0.72), (0.38, 0.9), (0.72, 0.88), (0.56, 0.62)]
    bands = [(0.46, (255, 160, 176)), (0.41, (255, 200, 150)), (0.36, (255, 236, 160)), (0.31, (180, 230, 186)),
             (0.26, (176, 206, 255))]

    def px(u, v, x, y):
        col = _dream(u, v, [(0, (192, 222, 255)), (1, (255, 216, 234))], glow=(0.5, 0.42), glow_col=(255, 250, 236),
                     glow_r=0.7, glow_k=0.5, seed=18)
        d = math.hypot(u - 0.52, v - 0.62)  # rainbow behind the cloud
        if v < 0.62:
            for r, c in bands:
                if r - 0.045 < d < r:
                    col = _mix(col, c, 0.85)
                    break
        for sx, sy, sr in ((0.12, 0.14, 0.035), (0.88, 0.18, 0.03), (0.86, 0.62, 0.025), (0.14, 0.56, 0.022)):
            if _sparkle(u, v, sx, sy, sr):
                col = (255, 255, 255)
        inside = any(math.hypot(u - cx, v - cy) < r for cx, cy, r in puffs) and v < 0.6
        if inside:
            col = _mix((255, 255, 255), (226, 222, 248), max(0.0, (v - 0.38) * 4))
            for ex in (0.43, 0.57):  # happy closed eyes
                dd = math.hypot(u - ex, v - 0.44)
                if 0.025 < dd < 0.037 and v < 0.44:
                    col = (96, 72, 110)
                if _ellipse(u, v, ex + (0.05 if ex > 0.5 else -0.05), 0.49, 0.03, 0.016) < 1:
                    col = (255, 186, 206)
            dd = math.hypot(u - 0.5, v - 0.47)
            if 0.03 < dd < 0.041 and v > 0.47:
                col = (96, 72, 110)
        for hx_, hy_ in hearts_at:
            if heart_at(u, v, hx_, hy_, 0.034):
                col = (255, 214, 228) if _ellipse(u, v, hx_ - 0.01, hy_ - 0.01, 0.008, 0.005) < 1 else (255, 128, 170)
        return col
    return px


def rainy_window():
    """A rainy evening seen from a cozy café window: city bokeh, raindrops, a mug and a candle."""
    def px(u, v, x, y):
        col = _mix((96, 62, 92), (70, 44, 72), v)  # warm dark wall
        if u < 0.2 or u > 0.8:  # curtains with soft folds
            fold = 0.5 + 0.5 * math.sin((u if u < 0.2 else 1 - u) * 70)
            col = _mix((236, 170, 196), (196, 128, 160), fold * 0.6 + v * 0.2)
            if 0.5 < v < 0.54:
                col = (255, 214, 140)  # tie-back
        inside = 0.2 < u < 0.8 and 0.08 < v < 0.72
        if inside:
            frame = min(u - 0.2, 0.8 - u, v - 0.08, 0.72 - v) < 0.018 or abs(u - 0.5) < 0.009 or abs(v - 0.4) < 0.009
            if frame:
                col = (150, 104, 92)
            else:
                col = _mix((40, 42, 96), (128, 76, 136), (v - 0.08) / 0.64)
                cx, cy = int(u / 0.045), int(v / 0.045)  # city lights, out of focus
                for gx in (cx - 1, cx, cx + 1):
                    for gy in (cy - 1, cy, cy + 1):
                        h = _hash(gx + 90, gy + 17)
                        if h % 100 < 55 and gy * 0.045 > 0.36:
                            lx, ly = (gx + (h % 100) / 100) * 0.045, (gy + ((h >> 8) % 100) / 100) * 0.045
                            r = 0.012 + (h >> 16) % 20 / 1000
                            d = math.hypot(u - lx, v - ly)
                            if d < r:
                                lc = [(255, 214, 140), (255, 170, 190), (190, 200, 255)][h % 3]
                                col = _mix(col, lc, 0.75 * min(1.0, (r - d) / (r * 0.35)))
                h = _hash(int(u * 60) + 7, int(v * 22))  # rain streaks and drops on the glass
                if h % 9 == 0 and abs((u * 60) % 1 - 0.5) < 0.08:
                    col = _mix(col, (220, 226, 255), 0.35)
                dh = _hash(int(u * 26), int(v * 26) + 3)
                if dh % 4 == 0:  # one drop at a random spot in some cells
                    dx = u - (int(u * 26) + 0.15 + (dh >> 8) % 70 / 100) / 26
                    dy = v - (int(v * 26) + 0.15 + (dh >> 16) % 70 / 100) / 26
                    if math.hypot(dx, dy * 0.8) < 0.007:
                        col = _mix(col, (240, 240, 255), 0.6)
        if 0.72 <= v < 0.79 and 0.16 < u < 0.84:
            col = (170, 118, 100) if v > 0.725 else (206, 156, 132)  # window sill
        if v >= 0.79:
            col = _mix(col, (50, 30, 52), 0.3)
        if 0.3 < u < 0.42 and 0.62 < v < 0.72:  # mug
            col = _mix((255, 236, 226), (226, 200, 206), (u - 0.3) * 8)
            if 0.655 < v < 0.672:
                col = (255, 170, 196)
        if u > 0.415 and 0.016 < math.hypot(u - 0.42, v - 0.665) < 0.03 and u < 0.46:
            col = (240, 220, 216)
        for k in (-1, 1):  # steam
            if 0.5 < v < 0.6 and abs(u - (0.36 + 0.02 * k + 0.012 * math.sin(v * 50 + k))) < 0.006:
                col = _mix(col, (255, 255, 255), 0.5)
        if 0.6 < u < 0.66 and 0.6 < v < 0.72:  # candle
            col = (255, 246, 232)
        fd = math.hypot((u - 0.63) * 1.6, v - 0.575)
        if fd < 0.022:
            col = _mix((255, 250, 210), (255, 170, 80), fd / 0.022)
        elif fd < 0.12:
            col = _mix(col, (255, 200, 130), 0.4 * (1 - fd / 0.12) ** 2)
        return col
    return px


def aurora():
    """Northern lights over a still lake, framed by pines."""
    def lights(u, v):
        total, color = 0.0, (0, 0, 0)
        for k, (base, amp, freq, phase, c) in enumerate(((0.28, 0.07, 5.0, 0.3, (120, 255, 200)),
                                                          (0.36, 0.06, 4.0, 2.0, (230, 140, 255)))):
            line = base + amp * math.sin(u * freq + phase) + 0.02 * math.sin(u * 13 + k)
            if v > line:
                continue
            fall = math.exp(-((line - v) / (0.2 - 0.04 * k)) ** 2)
            streak = 0.6 + 0.4 * math.sin(u * 90 + math.sin(u * 7) * 4)
            a = (1.5 if k == 0 else 0.8) * fall * streak * (1 - abs(u - 0.5) * 0.5)
            color = _mix(color, c, a / max(total + a, 1e-6))
            total += a
        return min(1.0, total), color

    def px(u, v, x, y):
        if v < 0.62:
            col = _mix((14, 24, 58), (60, 44, 110), v / 0.62)
            col = _stars(u, v, col, seed=9)
            a, c = lights(u, v)
            col = _mix(col, c, a * 0.9)
            ridge = 0.56 - 0.05 * (1 - abs(math.sin(u * 4 + 0.6))) - 0.015 * math.sin(u * 17)
            if v > ridge:
                col = (36, 34, 74)
        else:
            mv = 1.24 - v  # mirrored for the reflection
            col = _mix((14, 24, 58), (60, 44, 110), mv / 0.62)
            a, c = lights(u + 0.004 * math.sin(v * 160), mv)
            col = _mix(col, c, a * 0.5)
            if math.sin(v * 220 + math.sin(u * 20) * 2) > 0.92:
                col = _shade(col, 0.08)
            col = _mix(col, (20, 18, 46), (v - 0.62) * 0.5)
        for k in range(18):  # pines on both shores
            side = -1 if k < 9 else 1
            tx = (0.02 + (k % 9) * 0.035) if side < 0 else (0.98 - (k % 9) * 0.035)
            h = 0.16 + 0.07 * math.sin(k * 2.3) ** 2 - (k % 9) * 0.012
            if _in_triangle(u, v, (tx, 0.63 - h), (tx - h * 0.28, 0.63), (tx + h * 0.28, 0.63)):
                col = (18, 22, 44)
        return col
    return px


def seaside():
    """A pastel hillside town by the sea at golden hour."""
    def hill_top(u):
        return 0.3 + 0.5 * (u / 0.7) ** 1.6  # the hill slopes down to the sea on the right

    houses = []
    for k in range(40):
        h = _hash(k + 5, k * 3 + 1)
        hu = 0.03 + (h % 1000) / 1000 * 0.6
        top = hill_top(hu) + 0.04
        hv = top + ((h >> 10) % 100) / 100 * max(0.0, 0.95 - top)
        w, ht = 0.075 + (h >> 18) % 40 / 1000, 0.06 + (h >> 22) % 30 / 1000
        c = [(255, 248, 244), (255, 222, 214), (255, 236, 200), (226, 236, 255), (240, 226, 255)][h % 5]
        houses.append((hv, hu, w, ht, c, h % 4 == 0))
    houses.sort()  # back to front (higher on the hill first)

    def px(u, v, x, y):
        col = _ramp([(0, (186, 200, 255)), (0.35, (255, 214, 226)), (0.5, (255, 228, 206))], v)
        d = math.hypot(u - 0.8, v - 0.22)
        if d < 0.07:
            col = (255, 248, 226)
        elif d < 0.32:
            col = _mix(col, (255, 238, 214), ((0.32 - d) / 0.25) ** 1.6 * 0.6)
        if v > 0.5:  # sea
            col = _mix((126, 186, 230), (78, 128, 196), (v - 0.5) * 2)
            if abs(u - 0.8) < 0.08 * (1 - (v - 0.5)) and math.sin(v * 170 + math.sin(u * 30) * 2) > 0.3:
                col = _mix(col, (255, 236, 210), 0.5)  # sun glitter
            elif math.sin(v * 180 + math.sin(u * 25) * 2) > 0.8:
                col = _shade(col, 0.2)
            for bx, by in ((0.8, 0.66), (0.92, 0.78)):  # little sailboats
                if abs(v - by) < 0.008 and abs(u - bx) < 0.025 - (v - by) * 1.5:
                    col = (255, 252, 250)
                if _in_triangle(u, v, (bx, by - 0.045), (bx, by - 0.006), (bx + 0.022, by - 0.006)):
                    col = (255, 236, 240)
        if v > hill_top(u) and u < 0.72:
            col = _mix((214, 214, 160), (176, 186, 130), (v - hill_top(u)) * 1.5)  # olive hillside
            if _hash(int(u * 40), int(v * 40)) % 4 == 0 and math.hypot((u * 40) % 1 - 0.5, (v * 40) % 1 - 0.5) < 0.4:
                col = (140, 172, 120)  # shrubs
            for hv, hu, w, ht, c, dome in houses:
                if abs(u - hu) < w / 2 and hv - ht < v < hv:
                    col = _shade(c, -0.1) if u > hu + w * 0.22 else c
                    if abs(u - hu) < w * 0.11 and v > hv - ht * 0.5:
                        col = (70, 120, 200)  # door
                    elif abs(abs(u - hu) - w * 0.3) < w * 0.08 and hv - ht * 0.8 < v < hv - ht * 0.58:
                        col = (96, 156, 224)  # windows
                if dome and math.hypot(u - hu, (v - (hv - ht)) * 1.3) < w * 0.3 and v < hv - ht:
                    col = (96, 152, 232)
                if abs(u - hu) < w / 2 + 0.006 and hv - ht - 0.006 < v < hv - ht + 0.004 and not dome:
                    col = (255, 255, 255)  # flat roof edge
            if math.hypot((u * 22) % 1 - 0.5, (v * 22) % 1 - 0.5) < 0.22 and _hash(int(u * 22) + 3, int(v * 22)) % 6 == 0:
                col = (255, 120, 180)  # bougainvillea
        return col
    return px


def mushrooms():
    """Cottagecore: toadstools on a mossy forest floor with fireflies."""
    caps = [(0.32, 0.62, 0.14, 0.09), (0.62, 0.7, 0.1, 0.065), (0.8, 0.76, 0.06, 0.04)]

    def px(u, v, x, y):
        col = _dream(u, v, [(0, (190, 222, 206)), (0.6, (222, 214, 236)), (1, (200, 220, 196))], glow=(0.5, 0.35),
                     glow_col=(255, 248, 226), glow_r=0.7, glow_k=0.5, bokeh=12,
                     bokeh_cols=((255, 236, 150), (255, 255, 255)), seed=21, dusk=(140, 170, 160))
        for bx, by, br in ((0.08, 0.74, 0.16), (0.3, 0.76, 0.12), (0.62, 0.74, 0.15), (0.9, 0.73, 0.17),
                           (0.46, 0.78, 0.1)):  # soft bushes in the back
            if math.hypot(u - bx, (v - by) * 1.3) < br:
                col = _mix(col, (128, 176, 146), 0.55)
        if v > 0.7 and abs(math.sin(u * 160 + math.sin(u * 13) * 3)) < 0.12 and v > 0.8 - 0.06 * abs(math.sin(u * 37)):
            col = _mix(col, (110, 160, 120), 0.6)  # grass blades
        if v > 0.78 + 0.02 * math.sin(u * 24):  # moss
            col = _mix((150, 196, 140), (110, 160, 116), (v - 0.78) * 3)
            if _hash(int(u * 90), int(v * 90)) % 6 == 0:
                col = _shade(col, 0.12)
        for fx, fy, fc in ((0.12, 0.86, (255, 255, 255)), (0.48, 0.9, (255, 214, 102)), (0.9, 0.9, (226, 200, 255)),
                           (0.2, 0.94, (255, 214, 102))):
            for k in range(5):
                a = k * 2 * math.pi / 5
                if math.hypot(u - fx - math.cos(a) * 0.014, v - fy - math.sin(a) * 0.014) < 0.01:
                    col = fc
        for cx, cy, r, stem in caps:
            if abs(u - cx) < r * 0.28 and cy < v < cy + stem + 0.1:  # stem
                col = _mix((255, 248, 236), (226, 210, 196), (u - cx + r * 0.28) / (r * 0.56))
            cap = _ellipse(u, v, cx, cy, r, r * 0.7)
            if cap < 1 and v < cy + r * 0.12:
                col = _mix((240, 96, 100), (196, 60, 80), max(0.0, (u - cx) / r + 0.3))
                for k in range(6):
                    a = k * 1.1 + cx * 10
                    sx, sy = cx + math.cos(a) * r * 0.55, cy - r * 0.3 + math.sin(a) * r * 0.25
                    if math.hypot(u - sx, (v - sy) * 1.2) < r * 0.1:
                        col = (255, 250, 244)
        for gx, gy in ((0.18, 0.4), (0.7, 0.3), (0.86, 0.5), (0.45, 0.22), (0.1, 0.62)):  # fireflies
            d = math.hypot(u - gx, v - gy)
            if d < 0.008:
                col = (255, 250, 200)
            elif d < 0.04:
                col = _mix(col, (255, 236, 150), 0.5 * (1 - d / 0.04) ** 2)
        return col
    return px


# ---------- helpers for the animals and cozy scenes ----------
def _rot(u, v, cx, cy, rx, ry, deg):
    """< 1 inside an ellipse rotated clockwise by deg."""
    a = math.radians(deg)
    dx, dy = u - cx, v - cy
    return ((dx * math.cos(a) + dy * math.sin(a)) / rx) ** 2 + ((dy * math.cos(a) - dx * math.sin(a)) / ry) ** 2


def _curve(points, steps=8):
    """A closed smooth outline (Catmull-Rom) through the points, as a polygon."""
    out, n = [], len(points)
    for i in range(n):
        p0, p1, p2, p3 = (points[(i + k) % n] for k in (-1, 0, 1, 2))
        for s in range(steps):
            t = s / steps
            out.append(tuple(0.5 * (2 * p1[k] + (p2[k] - p0[k]) * t
                                    + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t * t
                                    + (3 * p1[k] - p0[k] - 3 * p2[k] + p3[k]) * t ** 3) for k in (0, 1)))
    return out


def _poly(points):
    """A point-in-polygon test for a fixed outline."""
    x0, x1 = min(p[0] for p in points), max(p[0] for p in points)
    y0, y1 = min(p[1] for p in points), max(p[1] for p in points)
    edges = list(zip(points, points[1:] + points[:1]))

    def inside(u, v):
        if not (x0 <= u <= x1 and y0 <= v <= y1):
            return False
        hit = False
        for (ax, ay), (bx, by) in edges:
            if (ay > v) != (by > v) and u < (bx - ax) * (v - ay) / (by - ay) + ax:
                hit = not hit
        return hit
    return inside


def _grow(points, k):
    """Push an outline outwards by about k (for a border around it)."""
    out, n = [], len(points)
    area = sum(points[i][0] * points[(i + 1) % n][1] - points[(i + 1) % n][0] * points[i][1] for i in range(n))
    sign = 1 if area > 0 else -1
    for i in range(n):
        dx, dy = points[(i + 1) % n][0] - points[i - 1][0], points[(i + 1) % n][1] - points[i - 1][1]
        ln = math.hypot(dx, dy) or 1
        out.append((points[i][0] + sign * dy / ln * k, points[i][1] - sign * dx / ln * k))
    return out


def _leaf(u, v, cx, cy, r, deg):
    """True inside a pointed leaf."""
    dx, dy = u - cx, v - cy
    if dx * dx + dy * dy > r * r:
        return False
    a = math.radians(deg)
    x, y = (dx * math.cos(a) + dy * math.sin(a)) / r, (dy * math.cos(a) - dx * math.sin(a)) / r
    return abs(y) < 0.46 * (1 - x * x)


def _cloud_bank(u, v, col, clouds, light, dark, rim):
    for cx, cy, r in clouds:
        d = math.hypot(u - cx, (v - cy) * 1.3)
        if d < r:
            col = _mix(light, dark, (v - cy + r * 0.8) / (r * 1.9))
            if d > r - 0.01:
                col = _mix(col, rim, 0.3)
    return col


def _eye(u, v, cx, cy, r, ink=(74, 48, 66)):
    """The color of a round shiny eye, or None outside it."""
    if _ellipse(u, v, cx, cy, r * 0.88, r) >= 1:
        return None
    if math.hypot(u - cx + r * 0.28, v - cy + r * 0.36) < r * 0.32:
        return (255, 255, 255)
    if math.hypot(u - cx - r * 0.3, v - cy - r * 0.4) < r * 0.15:
        return _mix(ink, (255, 255, 255), 0.75)
    return _mix(ink, (150, 100, 120), max(0.0, (v - cy) / r) * 0.6)


# ---------- level rewards ----------
def bunny_nap():
    """A caramel bunny asleep on its paws in an evening meadow."""
    ink, fur, deep, light = (128, 84, 82), (244, 208, 176), (222, 172, 142), (255, 242, 228)
    flowers = [(0.07, 0.8, (255, 190, 210)), (0.16, 0.93, (255, 230, 150)), (0.36, 0.95, (226, 200, 255)),
               (0.62, 0.955, (255, 255, 255)), (0.83, 0.93, (255, 190, 210)), (0.94, 0.81, (255, 230, 150))]

    def px(u, v, x, y):
        col = _dream(u, v, [(0, (190, 178, 236)), (0.5, (250, 204, 220)), (1, (255, 226, 200))], glow=(0.5, 0.4),
                     glow_col=(255, 246, 220), glow_k=0.7, bokeh=12, bokeh_cols=((255, 240, 200), (255, 255, 255)),
                     seed=33)
        if math.hypot(u - 0.8, v - 0.2) < 0.085:
            col = _mix((255, 250, 226), (255, 224, 190), (v - 0.11) * 5)
        if v > 0.55 + 0.04 * math.sin(u * 6 + 1):
            col = _mix((198, 190, 220), (176, 200, 190), (v - 0.5) * 4)
        if v > 0.66 + 0.02 * math.sin(u * 9):
            col = _mix((178, 214, 170), (128, 182, 146), (v - 0.66) * 3)
            if abs(math.sin(u * 150 + math.sin(u * 17 + v * 9) * 3)) < 0.1:
                col = _shade(col, 0.1)
        if _ellipse(u, v, 0.5, 0.87, 0.4, 0.05) < 1:
            col = _mix(col, (80, 120, 110), 0.4)
        tail = math.hypot(u - 0.83, v - 0.64)
        if tail < 0.075:
            col = ink if tail > 0.065 else _mix((255, 252, 246), (240, 220, 210), (v - 0.58) * 6)
        body = _ellipse(u, v, 0.53, 0.66, 0.315, 0.21)  # the round back behind the head
        if body < 1.075:
            col = ink if body > 1 else _mix(_shade(fur, 0.1), deep, (v - 0.45) * 2.2)
        hip = _ellipse(u, v, 0.74, 0.74, 0.11, 0.115)
        if hip < 1 and body < 1.0:
            col = _mix(col, _shade(fur, 0.12), 0.6)
        foot = _ellipse(u, v, 0.76, 0.85, 0.09, 0.035)
        if foot < 1.2:
            col = ink if foot > 1 else light
        for s in (-1, 1):  # front paws under the chin
            p = _ellipse(u, v, 0.42 + s * 0.115, 0.86, 0.095, 0.042)
            if p < 1.18:
                col = ink if p > 1 else light
                if p < 1 and any(abs(u - 0.42 - s * 0.115 - k) < 0.004 and v > 0.868 for k in (-0.026, 0.026)):
                    col = ink
        for s in (-1, 1):  # long ears
            e = _rot(u, v, 0.42 + s * 0.115, 0.4, 0.06, 0.175, s * 15)
            if e < 1.17:
                col = ink if e > 0.96 else _mix(_shade(fur, 0.2), fur, (v - 0.25) * 4)
                if _rot(u, v, 0.42 + s * 0.117, 0.41, 0.03, 0.125, s * 15) < 1:
                    col = (250, 190, 192)
        ex, ey = (u - 0.42) / 0.235, (v - 0.665) / 0.195
        head = abs(ex) ** 2.2 + abs(ey) ** 2.2
        if head < 1.1:
            col = ink
        if head < 1:
            col = _mix(_shade(fur, 0.22), fur, (v - 0.5) * 3.2)
            if _ellipse(u, v, 0.42, 0.52, 0.04, 0.09) < 1:
                col = _mix(col, light, 0.6)
            if _ellipse(u, v, 0.42, 0.765, 0.105, 0.07) < 1:
                col = light
            for s in (-1, 1):
                d = math.hypot(u - 0.42 - s * 0.11, v - 0.665)  # closed eyes with a lash
                if 0.036 < d < 0.048 and v > 0.672:
                    col = ink
                if _seg(u, v, 0.42 + s * 0.15, 0.69, 0.42 + s * 0.167, 0.7) < 0.0045:
                    col = ink
                if _ellipse(u, v, 0.42 + s * 0.155, 0.745, 0.042, 0.025) < 1:
                    col = _mix(col, (255, 150, 160), 0.6)
                d = math.hypot(u - 0.42 - s * 0.02, v - 0.763)
                if 0.015 < d < 0.024 and v > 0.763:
                    col = ink
            if _ellipse(u, v, 0.42, 0.745, 0.022, 0.015) < 1:
                col = (236, 130, 146)
        for fx, fy, fc in flowers:
            if abs(u - fx) < 0.003 and fy < v < fy + 0.04:
                col = (110, 160, 120)
            for k in range(5):
                a = k * 2 * math.pi / 5 + 0.3
                if math.hypot(u - fx - math.cos(a) * 0.016, v - fy - math.sin(a) * 0.016) < 0.0125:
                    col = fc
            if math.hypot(u - fx, v - fy) < 0.009:
                col = (255, 206, 110)
        for hx, hy, r in ((0.19, 0.43, 0.02), (0.12, 0.33, 0.03), (0.2, 0.19, 0.042)):  # dreams drifting up
            if heart_at(u, v, hx, hy, r):
                col = _mix((255, 250, 250), (255, 176, 200), (v - hy + r) / (2 * r))
        return col
    return px


def puppy():
    """A happy puppy with one caramel eye patch and a bone on the collar."""
    ink, fur, tan = (112, 74, 72), (255, 243, 228), (222, 166, 120)
    paws = [(0.14, 0.17, 0.03), (0.85, 0.14, 0.034), (0.92, 0.6, 0.026), (0.08, 0.6, 0.026)]

    def px(u, v, x, y):
        col = _dream(u, v, [(0, (200, 224, 250)), (0.6, (236, 222, 248)), (1, (255, 226, 216))], glow=(0.5, 0.46),
                     glow_col=(255, 248, 230), glow_k=0.65, seed=41)
        for cx, cy, r in paws:  # faint paw prints
            if _ellipse(u, v, cx, cy + r * 0.5, r, r * 0.8) < 1 or any(
                    math.hypot(u - cx - k * r * 0.8, v - cy + r * (1.15 - abs(k) * 0.5)) < r * 0.3
                    for k in (-1.2, -0.4, 0.4, 1.2)):
                col = _mix(col, (255, 255, 255), 0.5)
        rug = _ellipse(u, v, 0.5, 1.0, 0.56, 0.14)
        if rug < 1:
            col = (246, 190, 196) if 0.72 < rug < 0.86 else (255, 218, 214)
        chest = _ellipse(u, v, 0.5, 0.96, 0.25, 0.25)
        if chest < 1.07:
            col = ink if chest > 1 else _mix(fur, (236, 210, 190), (v - 0.8) * 3)
        for side in (-1, 1):
            p = _ellipse(u, v, 0.5 + side * 0.14, 0.955, 0.085, 0.05)
            if p < 1.2:
                col = ink if p > 1 else _shade(fur, 0.2)
                if p < 1 and any(abs(u - 0.5 - side * 0.14 - k) < 0.004 and v > 0.957 for k in (-0.028, 0.028)):
                    col = ink
        ex, ey = (u - 0.5) / 0.275, (v - 0.48) / 0.265
        head = abs(ex) ** 2.3 + abs(ey) ** 2.2
        if head < 1.11:
            col = ink
        if head < 1:
            col = _mix(_shade(fur, 0.2), (246, 218, 196), max(0.0, ey) ** 2)
            if _rot(u, v, 0.63, 0.42, 0.115, 0.15, 14) < 1:
                col = _mix(_shade(tan, 0.15), tan, (v - 0.3) * 3)
            if _ellipse(u, v, 0.5, 0.6, 0.15, 0.115) < 1:
                col = _mix((255, 252, 246), (250, 232, 218), (v - 0.5) * 4)
            for cx in (0.31, 0.69):
                if _ellipse(u, v, cx, 0.575, 0.05, 0.032) < 1:
                    col = _mix(col, (255, 150, 160), 0.55)
            for cx in (0.385, 0.615):
                c = _eye(u, v, cx, 0.47, 0.046, (70, 44, 50))
                if c:
                    col = c
                d = math.hypot(u - cx, v - 0.41)
                if 0.032 < d < 0.041 and v < 0.385:
                    col = _mix(col, ink, 0.6)
            if _ellipse(u, v, 0.5, 0.675, 0.042, 0.06) < 1 and v > 0.645:  # tongue
                col = (255, 146, 162) if abs(u - 0.5) > 0.005 or v > 0.71 else (226, 108, 132)
            for mx in (0.458, 0.542):
                d = math.hypot(u - mx, v - 0.615)
                if 0.036 < d < 0.047 and v > 0.612:
                    col = ink
            if abs(u - 0.5) < 0.0055 and 0.56 < v < 0.62:
                col = ink
            if _ellipse(u, v, 0.5, 0.55, 0.052, 0.036) < 1:
                col = (92, 58, 64) if _ellipse(u, v, 0.485, 0.538, 0.018, 0.009) > 1 else (210, 180, 186)
        for side in (-1, 1):  # floppy ears over the sides of the head
            e = _rot(u, v, 0.5 + side * 0.285, 0.42, 0.095, 0.215, -side * 14)
            if e < 1.12:
                col = ink if e > 0.95 else _mix(_shade(tan, 0.1), (182, 122, 92), (v - 0.25) * 2.4)
                if _rot(u, v, 0.5 + side * 0.31, 0.46, 0.04, 0.13, -side * 14) < 1:
                    col = _shade(col, -0.07)
        collar = 0.79 - 0.5 * (u - 0.5) ** 2
        if abs(v - collar) < 0.02 and abs(u - 0.5) < 0.19:
            col = (120, 176, 226) if v > collar - 0.008 else (160, 206, 246)
        bone = _seg(u, v, 0.465, 0.845, 0.535, 0.845) < 0.014 or any(
            math.hypot(u - a, v - b) < 0.017 for a in (0.462, 0.538) for b in (0.834, 0.856))
        if bone:
            col = _mix((255, 232, 150), (236, 180, 90), (v - 0.82) * 18)
        return col
    return px


def pumpkins():
    """A cozy autumn porch with three pastel pumpkins and fallen leaves."""
    fruit = [(0.69, 0.665, 0.2, 0.155, (250, 236, 214), (214, 178, 160)),
             (0.35, 0.69, 0.25, 0.2, (255, 184, 124), (222, 112, 88)),
             (0.6, 0.815, 0.145, 0.105, (196, 214, 176), (134, 164, 138))]
    leaves = [(0.12, 0.93, 0.045, 20, (236, 120, 90)), (0.28, 0.955, 0.04, -30, (246, 178, 96)),
              (0.84, 0.91, 0.05, 160, (226, 104, 104)), (0.92, 0.85, 0.035, 60, (246, 190, 110)),
              (0.46, 0.965, 0.035, 10, (206, 120, 130)), (0.2, 0.3, 0.032, 50, (240, 150, 100)),
              (0.8, 0.28, 0.036, -40, (232, 120, 110)), (0.62, 0.4, 0.026, 30, (246, 190, 110)),
              (0.08, 0.52, 0.03, -20, (226, 120, 120))]

    def px(u, v, x, y):
        col = _dream(u, v, [(0, (232, 190, 220)), (0.5, (255, 214, 196)), (1, (255, 228, 200))], glow=(0.45, 0.45),
                     glow_col=(255, 246, 216), glow_k=0.75, bokeh=16, bokeh_cols=((255, 214, 150), (255, 190, 200)),
                     seed=52, dusk=(180, 120, 160))
        col = _fairy_lights(u, v, col, top=0.06, sag=0.08, seed=1)
        col = _wood(u, v, col, 0.8, (206, 150, 126))
        for cx, cy, rx, ry, a, b in fruit:
            if _ellipse(u, v, cx + 0.015, cy + ry * 0.93, rx * 1.04, ry * 0.16) < 1:
                col = _mix(col, (110, 60, 76), 0.4)
            top = cy - ry * 0.9
            stem = cx + 0.03 * math.sin((top - v) * 30) * (1 if cx < 0.5 else -1)
            if top - ry * 0.42 < v < top + 0.03 and abs(u - stem) < 0.014 + max(0, v - top + 0.02) * 0.5:
                col = _mix((166, 178, 126), (104, 122, 92), (u - stem + 0.02) * 22)
            best = None
            for k in (-3, 3, -2, 2, -1, 1, 0):  # overlapping ribs, the middle one in front
                off = math.sin(k * 0.42)
                w = rx * (0.36 - abs(k) * 0.022)
                e = _ellipse(u, v, cx + off * rx * 0.7, cy, w, ry * (1 - abs(k) * 0.035))
                if e < 1:
                    best = (k, e, (u - cx - off * rx * 0.7) / w)
            if best:
                k, e, t = best
                low = max(0.0, (v - cy + ry) / (2 * ry))
                col = _mix(a, b, 0.1 + 0.42 * low + 0.1 * abs(k) * (1 if k > 0 else 0.6))
                col = _mix(col, b, 0.6 * max(0.0, e - 0.5))
                shine = _ellipse(t, (v - cy) / ry, -0.2, -0.35, 0.5, 0.5)
                if shine < 1:
                    col = _shade(col, 0.2 * (1 - shine))
        for k in range(24):  # a curly vine
            t = k / 23
            if math.hypot(u - (0.36 + 0.13 * t), v - (0.49 - 0.03 * math.sin(t * 9))) < 0.0055:
                col = (134, 156, 112)
        if _leaf(u, v, 0.45, 0.5, 0.055, 25) or _leaf(u, v, 0.27, 0.5, 0.05, 160):
            col = (150, 176, 126)
        for cx, cy, r, deg, c in leaves:
            if _leaf(u, v, cx, cy, r, deg):
                a = math.radians(deg)
                mid = abs((v - cy) * math.cos(a) - (u - cx) * math.sin(a))
                col = _shade(c, 0.25) if mid < 0.0035 else _mix(_shade(c, 0.12), c, (u - cx + r) / (2 * r))
        return col
    return px


def autumn_tree():
    """A golden tree on a hill with a swing and drifting leaves."""
    blobs = [(0.3, 0.36, 0.15, (238, 128, 104)), (0.7, 0.36, 0.15, (232, 112, 120)), (0.5, 0.22, 0.17, (255, 190, 110)),
             (0.22, 0.46, 0.11, (246, 160, 104)), (0.79, 0.46, 0.11, (240, 138, 110)),
             (0.4, 0.29, 0.14, (250, 168, 104)), (0.61, 0.28, 0.14, (255, 178, 120)), (0.5, 0.42, 0.14, (246, 148, 106)),
             (0.36, 0.45, 0.1, (255, 190, 120)), (0.64, 0.46, 0.1, (255, 176, 130))]
    falling = [(0.12, 0.62, 0.02, 30), (0.2, 0.74, 0.018, -40), (0.88, 0.6, 0.02, 70), (0.86, 0.72, 0.016, 10),
               (0.34, 0.66, 0.016, 50), (0.94, 0.78, 0.018, -20), (0.06, 0.8, 0.018, 15), (0.08, 0.3, 0.016, 60),
               (0.92, 0.28, 0.018, -50), (0.63, 0.68, 0.014, 20)]

    def px(u, v, x, y):
        col = _dream(u, v, [(0, (178, 178, 232)), (0.4, (244, 202, 222)), (0.75, (255, 224, 196))], glow=(0.5, 0.52),
                     glow_col=(255, 244, 206), glow_r=0.7, glow_k=0.7, bokeh=10, bokeh_cols=((255, 226, 170),), seed=61)
        if v > 0.64 + 0.05 * math.sin(u * 5 + 2):
            col = _mix((226, 178, 204), (236, 190, 170), (v - 0.6) * 5)
        if v > 0.73 + 0.03 * math.sin(u * 7):
            col = _mix((232, 182, 140), (216, 156, 130), (v - 0.7) * 5)
        hill = 0.8 + 0.35 * (u - 0.5) ** 2
        if v > hill:
            col = _mix((214, 190, 120), (168, 134, 104), (v - hill) * 3.6)
            h = _hash(int(u * 60), int(v * 60))
            if h % 4 == 0 and _leaf(u, v, (int(u * 60) + 0.5) / 60, (int(v * 60) + 0.5) / 60, 0.009, h % 180):
                col = ((240, 128, 96), (255, 190, 110), (226, 108, 120))[h % 3]
            if _ellipse(u, v, 0.5, 0.825, 0.24, 0.025) < 1:
                col = _mix(col, (110, 70, 90), 0.35)
        w = 0.034 + 0.2 * max(0.0, v - 0.7) ** 1.3 + 0.02 * max(0.0, 0.5 - v)
        bark = (0.36 < v < 0.83 and abs(u - 0.5 - 0.012 * math.sin(v * 14)) < w) or any(
            _seg(u, v, 0.5, b0, ex, ey) < 0.014 + 0.012 * max(0.0, 1 - abs(u - 0.5) * 6)
            for b0, ex, ey in ((0.6, 0.33, 0.44), (0.56, 0.67, 0.42), (0.52, 0.44, 0.32)))
        if bark:
            col = _mix((166, 112, 110), (110, 70, 88), (u - 0.45) * 8)
            if math.sin(u * 260 + math.sin(v * 40) * 2) > 0.8:
                col = _shade(col, -0.1)
        for sx in (0.71, 0.785):  # swing
            if abs(u - sx) < 0.0028 and 0.45 < v < 0.71:
                col = (136, 92, 92)
        if 0.695 < u < 0.8 and 0.706 < v < 0.722:
            col = _mix((214, 150, 120), (160, 104, 96), (v - 0.706) * 60)
        for cx, cy, r, c in blobs:
            d = math.hypot(u - cx, v - cy)
            if d < r * (1 + 0.06 * math.sin(math.atan2(v - cy, u - cx) * 9 + cx * 30)):
                lit = ((u - cx) * -0.5 + (v - cy) * 0.9) / r
                col = _mix(_shade(c, 0.28), _mix(c, (176, 70, 110), 0.25), 0.5 + lit * 0.62)
                g = 34
                gx, gy = int(u * g), int(v * g)
                h = _hash(gx + 7, gy + 3)
                if h % 3 and _leaf(u, v, (gx + 0.35 + (h >> 5) % 30 / 100) / g, (gy + 0.35 + (h >> 9) % 30 / 100) / g,
                                   0.012, h % 180):
                    col = _shade(col, 0.22 if h % 2 else -0.08)
        for cx, cy, r, deg in falling:
            if _leaf(u, v, cx, cy, r, deg):
                col = _mix((255, 190, 110), (232, 104, 104), (cx * 7) % 1)
        return col
    return px


def dino():
    """A wooden pull-along dinosaur toy with building blocks."""
    ink = (70, 112, 112)
    shape = _curve([(0.2, 0.36), (0.22, 0.28), (0.3, 0.245), (0.38, 0.27), (0.405, 0.35), (0.4, 0.45), (0.46, 0.5),
                    (0.58, 0.47), (0.7, 0.5), (0.79, 0.58), (0.88, 0.585), (0.945, 0.53), (0.95, 0.56), (0.91, 0.65),
                    (0.8, 0.69), (0.74, 0.7), (0.735, 0.78), (0.62, 0.78), (0.615, 0.72), (0.46, 0.72), (0.455, 0.78),
                    (0.335, 0.78), (0.33, 0.69), (0.285, 0.58), (0.295, 0.45), (0.235, 0.42)])
    inside, outer = _poly(shape), _poly(_grow(shape, 0.011))
    spikes = [((0.39, 0.32), (0.455, 0.36), (0.39, 0.41)), ((0.39, 0.41), (0.472, 0.43), (0.43, 0.51)),
              ((0.48, 0.51), (0.525, 0.415), (0.57, 0.49)), ((0.58, 0.49), (0.635, 0.405), (0.68, 0.51)),
              ((0.69, 0.51), (0.755, 0.46), (0.77, 0.58))]
    spots = [(0.52, 0.56, 0.038), (0.63, 0.6, 0.03), (0.4, 0.6, 0.026), (0.72, 0.58, 0.022), (0.55, 0.66, 0.02),
             (0.34, 0.5, 0.018)]
    blocks = [(0.80, 0.70, 0.13, (255, 190, 176), "s"), (0.84, 0.575, 0.125, (190, 200, 250), "h")]

    def px(u, v, x, y):
        col = _dream(u, v, [(0, (206, 222, 252)), (0.6, (248, 220, 238)), (1, (255, 232, 214))], glow=(0.5, 0.45),
                     glow_col=(255, 250, 232), glow_k=0.6, seed=71)
        for cx, cy, r in ((0.78, 0.2, 0.05), (0.84, 0.19, 0.065), (0.91, 0.21, 0.045)):
            if math.hypot(u - cx, (v - cy) * 1.2) < r and v < 0.235:
                col = _mix(col, (255, 255, 255), 0.75)
        for sx, sy, sr in ((0.12, 0.14, 0.03), (0.56, 0.16, 0.024), (0.7, 0.32, 0.018)):
            if _sparkle(u, v, sx, sy, sr):
                col = (255, 255, 255)
        col = _wood(u, v, col, 0.82, (226, 184, 158))
        for bx, by, s, c, sym in blocks[:1]:
            if bx < u < bx + s and by < v < by + s:
                e = min(u - bx, bx + s - u, v - by, by + s - v)
                col = _mix(_shade(c, 0.3), c, (v - by) / s) if e > 0.014 else _shade(c, -0.1)
                if _sparkle(u, v, bx + s / 2, by + s / 2, 0.05):
                    col = (255, 255, 255)
        if _ellipse(u, v, 0.53, 0.893, 0.33, 0.026) < 1:
            col = _mix(col, (110, 80, 110), 0.35)
        if u < 0.32 and u > 0.04 and abs(v - (0.84 + 0.03 * math.sin(u * 22))) < 0.005:  # pull string
            col = (236, 120, 150)
        if math.hypot(u - 0.05, v - 0.866) < 0.03:
            col = _mix((255, 170, 190), (226, 104, 140), (v - 0.836) * 14)
        for a, b, c in spikes:
            if _in_triangle(u, v, a, b, c):
                col = _mix((255, 220, 150), (255, 170, 130), (v - 0.38) * 6)
        if outer(u, v):
            col = ink
        if inside(u, v):
            col = _mix((186, 236, 208), (116, 190, 176), (v - 0.25) * 1.9)
            if _ellipse(u, v, 0.5, 0.74, 0.2, 0.09) < 1 and v < 0.73:
                col = _mix(col, (255, 246, 216), 0.6)
            for cx, cy, r in spots:
                if math.hypot(u - cx, v - cy) < r:
                    col = _mix((104, 186, 178), (90, 170, 170), (v - cy) / r)
            if _ellipse(u, v, 0.28, 0.275, 0.05, 0.012) < 1:
                col = _shade(col, 0.45)
            c = _eye(u, v, 0.31, 0.325, 0.027)
            if c:
                col = c
            if _ellipse(u, v, 0.35, 0.375, 0.024, 0.015) < 1:
                col = _mix(col, (255, 150, 160), 0.7)
            d = math.hypot(u - 0.262, v - 0.362)
            if 0.028 < d < 0.037 and v > 0.375:
                col = ink
            if math.hypot(u - 0.225, v - 0.335) < 0.006:
                col = ink
        if 0.3 < u < 0.79 and 0.782 < v < 0.822:
            col = _mix((255, 206, 150), (226, 150, 110), (v - 0.782) * 26)
        for cx in (0.385, 0.695):
            d = math.hypot(u - cx, v - 0.84)
            if d < 0.06:
                col = (206, 90, 124) if d > 0.051 else _mix((255, 170, 190), (236, 116, 150), (v - 0.79) * 10)
                if d < 0.022:
                    col = (255, 226, 160)
                elif 0.03 < d < 0.034:
                    col = (255, 206, 216)
        return col
    return px


def wolf():
    """A fluffy wolf cub in front of a big moon."""
    ink, fur, deep, cream = (66, 56, 100), (166, 168, 206), (112, 110, 162), (248, 242, 250)
    # a wide face with two tufts of cheek fur on each side
    half = [(0.0, 0.29), (0.1, 0.285), (0.19, 0.31), (0.245, 0.39), (0.3, 0.475), (0.258, 0.5), (0.285, 0.565),
            (0.225, 0.575), (0.2, 0.625), (0.12, 0.67), (0.0, 0.71)]
    pts = [(0.5 + x, y) for x, y in half] + [(0.5 - x, y) for x, y in half[-2:0:-1]]
    inside, outer = _poly(_curve(pts, 5)), _poly(_grow(_curve(pts, 5), 0.011))
    ruff = [(0.5 + x, y) for x, y in ((0.0, 0.62), (0.15, 0.64), (0.22, 0.7), (0.19, 0.74), (0.215, 0.8), (0.17, 0.82),
                                      (0.19, 0.9), (0.2, 1.05), (-0.2, 1.05), (-0.19, 0.9), (-0.17, 0.82),
                                      (-0.215, 0.8), (-0.19, 0.74), (-0.22, 0.7), (-0.15, 0.64))]
    body, body_rim = _poly(_curve(ruff, 5)), _poly(_grow(_curve(ruff, 5), 0.011))
    bib = _poly([(0.38, 0.66), (0.62, 0.66), (0.605, 0.77), (0.575, 0.76), (0.56, 0.83), (0.53, 0.81), (0.5, 0.88),
                 (0.47, 0.81), (0.44, 0.83), (0.425, 0.76), (0.395, 0.77)])
    trees = [(0.04, 0.95, 0.5), (0.15, 0.97, 0.34), (0.96, 0.95, 0.54), (0.85, 0.97, 0.36)]

    def px(u, v, x, y):
        col = _ramp([(0, (44, 36, 98)), (0.5, (112, 86, 166)), (1, (226, 160, 198))], v)
        col = _stars(u, v, col, seed=9, vmax=0.8)
        for sx, sy, sr in ((0.1, 0.12, 0.03), (0.92, 0.16, 0.026), (0.12, 0.42, 0.018)):
            if _sparkle(u, v, sx, sy, sr):
                col = (255, 246, 226)
        d = math.hypot(u - 0.5, v - 0.4)
        if d < 0.5:
            col = _mix(col, (255, 226, 220), 0.5 * (1 - d / 0.5) ** 2)
        if d < 0.36:
            col = _mix((255, 250, 232), (252, 222, 214), (v - 0.04) * 1.5)
            for cx, cy, r in ((0.3, 0.17, 0.045), (0.5, 0.1, 0.03), (0.71, 0.2, 0.035), (0.2, 0.38, 0.03),
                              (0.82, 0.42, 0.028)):
                if math.hypot(u - cx, v - cy) < r:
                    col = _mix(col, (238, 200, 206), 0.5)
        for tx, ty, h in trees:
            t = (v - (ty - h)) / h
            if 0 < t < 1 and abs(u - tx) < (0.012 + 0.1 * t) * (0.55 + 0.45 * ((t * 5) % 1)):
                col = _mix((92, 80, 146), (62, 52, 110), t)
        if v > 0.9 + 0.012 * math.sin(u * 13):
            col = _mix((238, 226, 246), (200, 182, 226), (v - 0.9) * 8)  # snow
        if body_rim(u, v):
            col = ink
        if body(u, v):
            col = _mix(fur, deep, (v - 0.62) * 2)
            if bib(u, v):
                col = _mix(cream, (224, 212, 236), (v - 0.66) * 3)
        for s in (-1, 1):  # ears
            a, b, c = (0.5 + s * 0.235, 0.4), (0.5 + s * 0.215, 0.135), (0.5 + s * 0.055, 0.31)
            if _in_triangle(u, v, (a[0] + s * 0.015, a[1]), (b[0] + s * 0.005, b[1] - 0.025), (c[0] - s * 0.016, c[1])):
                col = ink
            if _in_triangle(u, v, a, b, c):
                col = _mix(deep, fur, (v - 0.14) * 4)
            if _in_triangle(u, v, (0.5 + s * 0.208, 0.36), (0.5 + s * 0.205, 0.205), (0.5 + s * 0.105, 0.32)):
                col = (238, 190, 210)
        if outer(u, v):
            col = ink
        if inside(u, v):
            col = _mix(_shade(fur, 0.12), deep, max(0.0, (v - 0.3) * 1.1))
            # pale mask: cheeks, muzzle and little brows around a dark forehead stripe
            if any(_rot(u, v, 0.5 + s * 0.14, 0.565, 0.15, 0.085, s * -24) < 1 for s in (-1, 1)) or \
                    _ellipse(u, v, 0.5, 0.62, 0.095, 0.095) < 1:
                col = _mix(cream, (228, 216, 238), (v - 0.5) * 2.6)
            for s in (-1, 1):
                if _rot(u, v, 0.5 + s * 0.11, 0.395, 0.038, 0.022, s * 24) < 1:
                    col = cream
            if v < 0.54 and abs(u - 0.5) < 0.05 - 0.16 * abs(v - 0.36):
                col = _mix(col, (92, 90, 144), 0.6)
            for s in (-1, 1):
                cx = 0.5 + s * 0.115
                c = _eye(u, v, cx, 0.475, 0.042, (58, 46, 84))
                if c:
                    col = c
                if _ellipse(u, v, 0.5 + s * 0.175, 0.56, 0.036, 0.022) < 1:
                    col = _mix(col, (255, 160, 180), 0.6)
                d = math.hypot(u - 0.5 - s * 0.022, v - 0.645)
                if 0.016 < d < 0.025 and v > 0.645:
                    col = ink
            if _ellipse(u, v, 0.5, 0.61, 0.038, 0.027) < 1:
                col = (62, 50, 84) if _ellipse(u, v, 0.49, 0.602, 0.013, 0.007) > 1 else (200, 190, 216)
            if abs(u - 0.5) < 0.0045 and 0.63 < v < 0.65:
                col = ink
        for cx, cy, r in ((0.16, 0.6, 0.008), (0.3, 0.8, 0.007), (0.72, 0.86, 0.008), (0.88, 0.62, 0.007),
                          (0.08, 0.76, 0.007), (0.78, 0.7, 0.006), (0.22, 0.28, 0.006)):  # snowflakes
            if math.hypot(u - cx, v - cy) < r:
                col = (255, 255, 255)
        return col
    return px


# ---------- Softslide Plus: Storybook ----------
def fox():
    """A little fox wrapped in its tail among ferns."""
    ink, fur, deep, cream = (120, 62, 62), (255, 168, 108), (226, 112, 84), (255, 246, 234)
    face = _curve([(0.27, 0.36), (0.36, 0.3), (0.5, 0.315), (0.64, 0.3), (0.73, 0.36), (0.765, 0.47), (0.7, 0.57),
                   (0.59, 0.65), (0.5, 0.69), (0.41, 0.65), (0.3, 0.57), (0.235, 0.47)])
    inside, outer = _poly(face), _poly(_grow(face, 0.011))
    leaves = [(0.08, 0.3, 0.03, 30), (0.9, 0.24, 0.034, -40), (0.88, 0.5, 0.024, 60), (0.12, 0.56, 0.026, 100)]

    def px(u, v, x, y):
        col = _dream(u, v, [(0, (206, 196, 240)), (0.5, (255, 214, 206)), (1, (250, 206, 176))], glow=(0.5, 0.4),
                     glow_col=(255, 248, 222), glow_k=0.7, bokeh=14, bokeh_cols=((255, 230, 170), (255, 255, 255)),
                     seed=83)
        for tx, w in ((0.07, 0.035), (0.2, 0.02), (0.82, 0.024), (0.95, 0.04)):  # hazy birches
            if abs(u - tx - 0.006 * math.sin(v * 9)) < w:
                col = _mix(col, (255, 240, 240), 0.45)
                if math.sin(v * 57 + tx * 90) > 0.93 and u > tx:
                    col = _mix(col, (170, 130, 160), 0.4)
        if v > 0.84 + 0.015 * math.sin(u * 14):
            col = _mix((224, 176, 130), (190, 136, 116), (v - 0.84) * 5)
        for k in range(8):  # ferns
            side, i = (1 if k < 4 else -1), k % 4
            bx, a = 0.5 + side * 0.4, math.radians(-90 + side * (i * 24 - 36))
            t = (u - bx) * math.cos(a) + (v - 0.96) * math.sin(a)
            w = abs((v - 0.96) * math.cos(a) - (u - bx) * math.sin(a))
            if 0 < t < 0.26 and w < (0.04 * (1 - t / 0.26)) * (0.45 + 0.55 * abs(math.sin(t * 90))):
                col = _mix((150, 190, 140), (186, 214, 160), t * 4)
        if _ellipse(u, v, 0.5, 0.94, 0.36, 0.035) < 1:
            col = _mix(col, (120, 70, 80), 0.35)
        body = _ellipse(u, v, 0.5, 0.79, 0.2, 0.17)
        if body < 1.1:
            col = ink if body > 1 else _mix(fur, deep, (v - 0.6) * 2.6)
            if _ellipse(u, v, 0.5, 0.75, 0.1, 0.14) < 1:
                col = cream
        tail = _rot(u, v, 0.58, 0.86, 0.28, 0.09, -8)
        if tail < 1.13:
            col = ink if tail > 0.97 else _mix(_shade(fur, 0.1), deep, (v - 0.76) * 5)
            if tail < 0.97 and u < 0.45 + 0.018 * math.sin(v * 120):
                col = _mix(cream, (240, 214, 200), (v - 0.8) * 6)
        for side in (-1, 1):
            a, b, c = (0.5 + side * 0.25, 0.42), (0.5 + side * 0.235, 0.12), (0.5 + side * 0.06, 0.34)
            if _in_triangle(u, v, (a[0] + side * 0.014, a[1]), (b[0] + side * 0.006, b[1] - 0.025),
                            (c[0] - side * 0.016, c[1])):
                col = ink
            if _in_triangle(u, v, a, b, c):
                col = (104, 60, 66) if v < 0.19 else _mix(fur, deep, (v - 0.18) * 1.5)
            if _in_triangle(u, v, (0.5 + side * 0.225, 0.37), (0.5 + side * 0.222, 0.2), (0.5 + side * 0.11, 0.335)):
                col = (255, 206, 200)
        if outer(u, v):
            col = ink
        if inside(u, v):
            col = _mix(_shade(fur, 0.16), deep, max(0.0, (v - 0.32) * 1.5))
            if any(_rot(u, v, 0.5 + s * 0.155, 0.575, 0.15, 0.085, s * -30) < 1 for s in (-1, 1)) or \
                    _ellipse(u, v, 0.5, 0.63, 0.075, 0.08) < 1:
                col = _mix(cream, (250, 226, 210), (v - 0.5) * 3)
            if _ellipse(u, v, 0.5, 0.4, 0.03, 0.1) < 1:
                col = _mix(col, (255, 210, 160), 0.7)
            for cx in (0.38, 0.62):
                c = _eye(u, v, cx, 0.48, 0.04, (80, 44, 52))
                if c:
                    col = c
            for s in (-1, 1):
                if _ellipse(u, v, 0.5 + s * 0.175, 0.56, 0.036, 0.022) < 1:
                    col = _mix(col, (255, 140, 140), 0.55)
                d = math.hypot(u - 0.5 - s * 0.018, v - 0.648)
                if 0.013 < d < 0.02 and v > 0.65:
                    col = ink
            if _ellipse(u, v, 0.5, 0.62, 0.032, 0.024) < 1:
                col = (90, 52, 62) if _ellipse(u, v, 0.492, 0.613, 0.011, 0.006) > 1 else (214, 180, 186)
        for cx, cy, r, deg in leaves:
            if _leaf(u, v, cx, cy, r, deg):
                col = _mix((255, 190, 120), (236, 120, 100), (cx * 5) % 1)
        return col
    return px


def owl():
    """A sleepy lilac owl on a blossoming branch at night."""
    ink, plum, lilac, cream = (74, 52, 104), (126, 100, 170), (188, 164, 222), (255, 240, 226)

    def px(u, v, x, y):
        col = _ramp([(0, (46, 40, 104)), (0.6, (120, 96, 172)), (1, (214, 164, 206))], v)
        col = _stars(u, v, col, seed=14, vmax=0.85)
        d = math.hypot(u - 0.5, v - 0.46)
        if d < 0.5:
            col = _mix(col, (255, 226, 214), 0.6 * (1 - d / 0.5) ** 1.5)
        if math.hypot(u - 0.86, v - 0.16) < 0.08 and math.hypot(u - 0.89, v - 0.14) > 0.067:
            col = (255, 240, 200)
        for sx, sy, sr in ((0.14, 0.2, 0.032), (0.14, 0.5, 0.02), (0.88, 0.42, 0.024)):
            if _sparkle(u, v, sx, sy, sr):
                col = (255, 248, 226)
        branch = 0.85 + 0.02 * math.sin(u * 5 + 1)
        if abs(v - branch) < 0.028 - 0.006 * u + 0.003 * math.sin(u * 60):
            col = _mix((150, 110, 136), (92, 62, 100), (v - branch + 0.03) * 16)
        for lx, ly, r, deg in ((0.12, 0.8, 0.05, -50), (0.2, 0.91, 0.045, 60), (0.84, 0.79, 0.05, -120),
                               (0.92, 0.89, 0.045, 130), (0.05, 0.89, 0.04, 80)):
            if _leaf(u, v, lx, ly, r, deg):
                col = _mix((150, 190, 176), (110, 150, 160), (u - lx + r) / (2 * r))
        for s in (-1, 1):
            if _in_triangle(u, v, (0.5 + s * 0.23, 0.38), (0.5 + s * 0.235, 0.165), (0.5 + s * 0.06, 0.3)):
                col = ink
            if _in_triangle(u, v, (0.5 + s * 0.213, 0.38), (0.5 + s * 0.222, 0.195), (0.5 + s * 0.085, 0.3)):
                col = plum
        body = abs((u - 0.5) / 0.255) ** 2.35 + abs((v - 0.545) / 0.295) ** 2.35
        if body < 1.1:
            col = ink
        if body < 1:
            col = _mix(lilac, plum, (v - 0.25) * 1.5)
            if _ellipse(u, v, 0.5, 0.7, 0.165, 0.17) < 1:
                col = _mix(cream, (240, 206, 214), (v - 0.55) * 3)
                row = int((v - 0.5) / 0.052)  # scalloped feathers
                half = 0.5 * (row % 2)
                cx = (math.floor(u / 0.062 + half) + 0.5 - half) * 0.062
                dd = math.hypot(u - cx, v - 0.5 - row * 0.052)
                if 0.026 < dd < 0.033 and v - 0.5 - row * 0.052 > 0.004:
                    col = _mix(col, (196, 150, 186), 0.75)
            for s in (-1, 1):  # wings
                w = _rot(u, v, 0.5 + s * 0.225, 0.64, 0.07, 0.17, s * 8)
                if w < 1:
                    col = _mix(plum, (92, 70, 140), (v - 0.5) * 3) if w < 0.86 else ink
                    if w < 0.86 and math.sin(v * 95 + abs(u - 0.5) * 60) > 0.75:
                        col = _shade(col, 0.16)
        for s in (-1, 1):  # face discs and eyes
            cx = 0.5 + s * 0.112
            disc = math.hypot(u - cx, v - 0.445)
            if disc < 0.127:
                col = _mix(cream, (250, 220, 220), disc * 6)
                if disc > 0.118:
                    col = (206, 170, 206)
                elif abs(math.sin(math.atan2(v - 0.445, u - cx) * 14)) < 0.13 and disc > 0.092:
                    col = (228, 196, 214)
            if disc < 0.082:
                col = ink
            if disc < 0.074:
                col = _mix((255, 224, 140), (250, 176, 100), (v - 0.37) * 6)
            c = _eye(u, v, cx, 0.452, 0.05, (54, 34, 70))
            if c:
                col = c
            lid = 0.388 + 3 * (u - cx) ** 2
            if disc < 0.082 and v < lid:  # heavy eyelids
                col = ink if v > lid - 0.008 else _mix(lilac, plum, 0.35)
            if _ellipse(u, v, 0.5 + s * 0.17, 0.565, 0.034, 0.02) < 1:
                col = _mix(col, (255, 150, 180), 0.6)
        if _in_triangle(u, v, (0.463, 0.498), (0.537, 0.498), (0.5, 0.572)):
            col = _mix((255, 206, 120), (240, 150, 90), (u - 0.46) * 12)
        for s in (-1, 1):
            for k in (-1, 0, 1):
                if _ellipse(u, v, 0.5 + s * 0.09 + k * 0.028, 0.838, 0.016, 0.032) < 1:
                    col = _mix((255, 206, 130), (236, 150, 100), (v - 0.8) * 14)
        for fx, fy, r in ((0.3, 0.84, 0.024), (0.74, 0.87, 0.026), (0.08, 0.84, 0.02), (0.66, 0.895, 0.018)):
            for k in range(5):
                a = k * 2 * math.pi / 5
                if math.hypot(u - fx - math.cos(a) * r, v - fy - math.sin(a) * r) < r * 0.78:
                    col = _mix((255, 206, 222), (255, 170, 200), abs(math.cos(a)))
            if math.hypot(u - fx, v - fy) < r * 0.5:
                col = (255, 230, 150)
        return col
    return px


def _noise(x, y, seed=0):
    """Smooth value noise, 0..1."""
    xi, yi = math.floor(x), math.floor(y)
    fx, fy = x - xi, y - yi
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)

    def h(a, b):
        return (_hash(a + seed * 101, b - seed * 57) >> 7) % 1000 / 1000
    top = h(xi, yi) + (h(xi + 1, yi) - h(xi, yi)) * fx
    low = h(xi, yi + 1) + (h(xi + 1, yi + 1) - h(xi, yi + 1)) * fx
    return top + (low - top) * fy


def full_moon():
    """A luminous full moon over a quiet sea."""
    cx, cy, r = 0.5, 0.37, 0.235
    seas = [(0.43, 0.29, 0.075), (0.52, 0.3, 0.06), (0.58, 0.36, 0.06), (0.39, 0.4, 0.07), (0.46, 0.46, 0.05),
            (0.6, 0.27, 0.03)]
    craters = [(0.5, 0.54, 0.016), (0.56, 0.49, 0.011), (0.35, 0.34, 0.01), (0.64, 0.44, 0.012), (0.42, 0.52, 0.009)]
    banks = [(0.02, 0.6, 0.13, 0.03), (0.2, 0.63, 0.17, 0.025), (0.86, 0.58, 0.18, 0.03), (0.98, 0.62, 0.15, 0.03),
             (0.72, 0.645, 0.15, 0.02), (0.36, 0.5, 0.16, 0.012), (0.78, 0.46, 0.14, 0.01)]

    def px(u, v, x, y):
        sky = [(0, (30, 28, 84)), (0.4, (78, 64, 148)), (0.68, (204, 144, 194))]
        if v < 0.68:
            col = _stars(u, v, _ramp(sky, v), seed=31, vmax=0.6)
            for sx, sy, sr in ((0.12, 0.15, 0.03), (0.88, 0.12, 0.026), (0.85, 0.34, 0.018)):
                if _sparkle(u, v, sx, sy, sr):
                    col = (255, 248, 226)
            d = math.hypot(u - cx, v - cy)
            if d < 0.5:
                col = _mix(col, (255, 228, 214), 0.7 * (1 - d / 0.5) ** 2)
            if d < r:
                col = _mix((255, 252, 238), (250, 228, 216), (u - cx + v - cy + r) / (2 * r))
                dark = 0.0  # the moon's "seas": soft patches with ragged edges
                wob = (_noise(u * 22, v * 22, 3) - 0.5) * 0.05 + (_noise(u * 60, v * 60, 5) - 0.5) * 0.015
                for mx, my, mr in seas:
                    dark = max(dark, min(1.0, (mr - math.hypot(u - mx, v - my) + wob) / 0.025))
                col = _mix(col, (206, 186, 208), 0.62 * max(0.0, dark))
                col = _shade(col, (_noise(u * 45, v * 45, 8) - 0.5) * 0.08)
                for mx, my, mr in craters:
                    q = math.hypot(u - mx, v - my)
                    if q < mr:
                        col = _mix(col, (214, 194, 208), 0.5 * (1 - q / mr))
                col = _mix(col, (236, 196, 210), 0.5 * max(0.0, d / r - 0.75) * 4 * 0.6)
            for bx, by, w, h in banks:  # thin veils of cloud
                e = _ellipse(u, v + 0.012 * math.sin(u * 14 + bx * 9), bx, by, w, h)
                if e < 1:
                    col = _mix(col, (255, 222, 234), 0.6 * (1 - e))
            return col
        depth = (v - 0.68) / 0.32
        col = _mix((176, 126, 190), (50, 40, 104), depth ** 0.7)
        ripple = math.sin(v * 190 + math.sin(u * 16 + v * 30) * 2.2)
        width = 0.11 + 0.14 * depth
        near = max(0.0, 1 - abs(u - 0.5 + 0.01 * math.sin(v * 90)) / width)
        if ripple > 0.1 - 0.6 * near:
            col = _mix(col, (255, 240, 222), 0.85 * near)
        if ripple > 0.82:
            col = _mix(col, (214, 180, 226), 0.35)
        if v < 0.686:
            col = _mix(col, (255, 226, 230), 0.5)
        return col
    return px


def bookshelf():
    """A cozy shelf of pastel books with a plant, a candle and fairy lights."""
    tones = [(236, 130, 150), (250, 180, 150), (250, 216, 150), (160, 200, 176), (150, 186, 220), (186, 160, 220),
             (226, 170, 206), (255, 236, 220), (126, 130, 180), (206, 120, 130)]
    floors = [0.345, 0.625, 0.905]
    rows = []
    for r, (a, b) in enumerate(((0.08, 0.64), (0.36, 0.93), (0.08, 0.67))):
        books, pos, k = [], a, 0
        while True:
            h = _hash(r * 17 + k, 5 + r)
            w = 0.034 + (h % 24) / 1000
            if pos + w > b:
                break
            books.append((pos, pos + w, 0.15 + ((h >> 6) % 60) / 1000, tones[(h >> 3) % len(tones)], (h >> 12) % 4))
            pos, k = pos + w + 0.002, k + 1
        rows.append(books)
    stack = [((160, 200, 176), 0.115), ((250, 190, 160), 0.1)]
    wood, dark = (206, 150, 126), (126, 80, 96)

    def px(u, v, x, y):
        col = _mix((240, 206, 206), (222, 180, 196), v)  # wall
        if 0.035 < u < 0.965 and v > 0.06:
            col = _mix((150, 98, 110), (112, 70, 96), abs(u - 0.5) * 2)  # back of the shelf
            for f in floors:
                if f - 0.28 < v < f:
                    glow = math.hypot((u - 0.5) * 0.8, v - f + 0.16)
                    col = _mix(col, (255, 190, 150), 0.5 * max(0.0, 1 - glow / 0.4))
                    if v < f - 0.25:
                        col = _mix(col, (70, 40, 70), 0.35)
        for r, f in enumerate(floors):
            for x0, x1, h, c, deco in rows[r]:
                if x0 < u < x1 and f - h < v < f:
                    t, s = (u - x0) / (x1 - x0), (v - f + h) / h
                    col = _mix(_shade(c, 0.16), _shade(c, -0.22), abs(t - 0.4) * 1.5)
                    if deco == 0 and (0.12 < s < 0.16 or 0.82 < s < 0.86):
                        col = (255, 226, 160)
                    elif deco == 1 and 0.2 < s < 0.45 and 0.22 < t < 0.78:
                        col = _shade(c, 0.6)
                    elif deco == 2 and heart_at(u, v, (x0 + x1) / 2, f - h * 0.75, 0.011):
                        col = (255, 246, 236)
                    elif deco == 3 and (0.1 < s < 0.13 or 0.17 < s < 0.2 or 0.86 < s < 0.89):
                        col = _shade(c, 0.55)
        for a in (-150, -30, -125, -55, -100, -78):  # potted plant
            q = math.radians(a)
            if _leaf(u, v, 0.79 + math.cos(q) * 0.065, 0.25 + math.sin(q) * 0.07, 0.07, a):
                col = _mix((170, 214, 170), (104, 164, 140), (a + 150) / 130)
        if 0.245 < v < 0.345 and abs(u - 0.79) < 0.062 - (v - 0.245) * 0.22:
            col = _mix((255, 214, 196), (226, 150, 140), (u - 0.73) * 8) if v > 0.267 else (240, 180, 166)
        for k, (c, w) in enumerate(stack):  # stacked books with a cat figurine
            y1 = 0.625 - k * 0.032
            if y1 - 0.031 < v < y1 and abs(u - 0.2) < w:
                col = _mix(_shade(c, 0.2), _shade(c, -0.15), (v - y1 + 0.031) * 32)
                if u > 0.2 + w - 0.012 and abs(v - y1 + 0.0155) < 0.01:
                    col = (255, 248, 236)
        cat = _ellipse(u, v, 0.2, 0.522, 0.058, 0.05) < 1 or _ellipse(u, v, 0.2, 0.462, 0.048, 0.04) < 1 or any(
            _in_triangle(u, v, (0.2 + s * 0.046, 0.457), (0.2 + s * 0.042, 0.397), (0.2 + s * 0.008, 0.432))
            for s in (-1, 1))
        if cat and v < 0.562:
            col = _mix((255, 250, 244), (230, 206, 214), (v - 0.42) * 6)
            for s in (-1, 1):
                d = math.hypot(u - 0.2 - s * 0.02, v - 0.46)
                if 0.008 < d < 0.012 and v > 0.46:
                    col = (110, 70, 90)
                if math.hypot(u - 0.2 - s * 0.032, v - 0.477) < 0.007:
                    col = (255, 180, 196)
            if math.hypot(u - 0.2, v - 0.475) < 0.0045:
                col = (236, 120, 146)
        d = math.hypot(u - 0.765, v - 0.765)  # candle
        if d < 0.17:
            col = _mix(col, (255, 214, 140), 0.55 * (1 - d / 0.17) ** 1.4)
        if abs(u - 0.765) < 0.034 and 0.8 < v < 0.905:
            col = _mix((255, 246, 234), (236, 196, 190), (u - 0.73) * 14)
            if 0.84 < v < 0.875:
                col = (236, 150, 170)
        if _ellipse(u, v, 0.765, 0.772, 0.012, 0.024) < 1:
            col = (255, 250, 220) if _ellipse(u, v, 0.765, 0.778, 0.006, 0.013) < 1 else (255, 206, 110)
        ring = math.hypot(u - 0.905, v - 0.865)  # mug
        if 0.016 < ring < 0.026 and u > 0.9:
            col = (150, 190, 220)
        if 0.83 < u < 0.905 and 0.825 < v < 0.905:
            col = _mix((196, 222, 244), (140, 176, 214), (u - 0.83) * 13)
            if heart_at(u, v, 0.867, 0.866, 0.016):
                col = (255, 250, 250)
        for f in floors:  # shelf boards
            if 0.035 < u < 0.965 and f < v < f + 0.03:
                col = _mix(_shade(wood, 0.28), _shade(wood, -0.12), (v - f) * 34)
                if math.sin(u * 40 + math.sin(u * 13 + f * 20) * 3 + v * 200) > 0.85:
                    col = _shade(col, -0.05)
        if v > 0.03 and (0.015 < u < 0.06 or 0.94 < u < 0.985 or (0.015 < u < 0.985 and v < 0.07)):
            col = _mix(_shade(wood, 0.18), dark, 0.18 + 0.12 * u)
        if v > 0.965:
            col = _mix(wood, dark, 0.35)
        return _fairy_lights(u, v, col, top=0.05, sag=0.06, bulbs=10, seed=2)
    return px


PICTURES = {"sunset_sea": sunset_sea, "rings": rings, "planet": planet, "rainbow": retro_rainbow, "smiley": smiley,
            "mountains": mountains, "moon": moon, "hearts": hearts, "blossom": blossom, "kitty": kitty,
            "teacup": teacup, "boba": boba, "bunny": bunny, "cake": cake,
            "macarons": macarons, "donut": donut, "plant": plant, "happy_cloud": happy_cloud,
            "rainy_window": rainy_window, "northern_lights": aurora, "seaside": seaside, "mushrooms": mushrooms,
            "bunny_nap": bunny_nap, "puppy": puppy, "pumpkins": pumpkins, "autumn_tree": autumn_tree, "dino": dino,
            "wolf": wolf, "fox": fox, "owl": owl, "full_moon": full_moon, "bookshelf": bookshelf}
