"""Procedurally drawn pictures for Picture mode (pure Python, no image files).

Each entry in PICTURES returns a pixel function; `render(name)` gives SIZE*SIZE RGBA bytes
(row 0 at the top) and `rows(name)` yields the same bytes one row at a time. Both take an
optional size for thumbnails.
"""
import colorsys
import math

SIZE = 360  # divisible by 3, 4, 5 and 6 so tiles slice evenly


def _mix(a, b, k):
    return tuple(x + (y - x) * k for x, y in zip(a, b))


def _ramp(stops, t):
    for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
        if t <= t1:
            return _mix(c0, c1, (t - t0) / (t1 - t0))
    return stops[-1][1]


def rows(name, size=SIZE):
    """Yield the picture one RGBA row at a time; a smaller `size` gives a thumbnail."""
    pixel = PICTURES[name]()
    k = SIZE / size  # x/y stay in full-size pixel units, so pixel-based detail keeps its density
    for y in range(size):
        v = y / (size - 1)
        row = bytearray(size * 4)
        for x in range(size):
            r, g, b = pixel(x / (size - 1), v, int(x * k), int(y * k))
            row[x * 4:x * 4 + 4] = (int(min(255, max(0, r))), int(min(255, max(0, g))),
                                    int(min(255, max(0, b))), 255)
        yield bytes(row)


def render(name, size=SIZE):
    return b"".join(rows(name, size))


def sunset():
    sky = [(0.0, (43, 16, 85)), (0.3, (117, 42, 120)), (0.48, (255, 110, 127)), (0.6, (255, 209, 148))]

    def px(u, v, x, y):
        if v < 0.6:
            col = _ramp(sky, v)
            d = math.hypot(u - 0.5, v - 0.46)
            if d < 0.15:
                col = _mix(col, (255, 243, 176), min(1, (0.15 - d) * 40))
            elif d < 0.25:
                col = _mix(col, (255, 220, 160), (0.25 - d) * 2.5)
            if v > 0.5 + 0.05 * math.sin(u * 9 + 1) + 0.025 * math.sin(u * 23):
                col = (92, 42, 110)
            if v > 0.55 + 0.035 * math.sin(u * 13 + 2) + 0.02 * math.sin(u * 31):
                col = (58, 24, 80)
            return col
        col = _mix(_ramp(sky, 1.2 - v), (20, 10, 50), 0.45)
        if math.sin(v * 160 + math.sin(u * 12) * 2) > 0.75:
            col = _mix(col, (255, 220, 170), 0.35 * (1 - abs(u - 0.5) * 2))
        return col
    return px


def rings():
    def px(u, v, x, y):
        dx, dy = u - 0.5, v - 0.5
        d = math.hypot(dx, dy)
        hue = (math.atan2(dy, dx) / (2 * math.pi) + d * 1.4) % 1
        band = 0.5 + 0.5 * math.sin(d * 60)
        r, g, b = colorsys.hsv_to_rgb(hue, 0.55 + 0.25 * band, 1.0 - 0.25 * band)
        fade = max(0.0, 1 - d * 0.9)
        return r * 255 * fade + 20, g * 255 * fade + 15, b * 255 * fade + 40
    return px


def planet():
    def px(u, v, x, y):
        col = _mix((8, 10, 32), (30, 14, 60), v)
        if (x * 73856093 ^ y * 19349663) % 1009 < 4:
            col = (255, 255, 255)
        dx, dy = (u - 0.45) / 0.28, (v - 0.5) / 0.28
        ring = (dx * 0.62) ** 2 + (dy * 3.2) ** 2
        in_ring = 0.9 < ring < 1.35
        if dx * dx + dy * dy < 1:
            light = max(0.15, 1 - math.hypot(dx + 0.45, dy + 0.45) * 0.7)
            band = 0.5 + 0.5 * math.sin(dy * 14 + math.sin(dx * 3) * 1.5)
            base = _mix((70, 150, 255), (150, 90, 230), band)
            col = tuple(c * light for c in base)
            if in_ring and dy > 0:
                col = _mix(col, (255, 210, 150), 0.85)
        elif in_ring:
            col = _mix(col, (255, 210, 150), 0.8)
        return col
    return px


def retro_rainbow():
    bands = [(0.40, (233, 120, 138)), (0.33, (244, 162, 132)), (0.26, (250, 206, 140)),
             (0.19, (178, 206, 160)), (0.12, (160, 190, 225))]
    clouds = [(0.2, 0.8, 0.09), (0.3, 0.83, 0.07), (0.11, 0.84, 0.06),
              (0.8, 0.8, 0.09), (0.7, 0.83, 0.07), (0.89, 0.84, 0.06)]

    def px(u, v, x, y):
        col = _mix((255, 238, 228), (250, 212, 222), v)
        d = math.hypot(u - 0.5, v - 0.78)
        if v < 0.78:
            for r, c in bands:
                if r - 0.064 < d < r:
                    col = c
                    break
        if any(math.hypot(u - cx, v - cy) < cr for cx, cy, cr in clouds):
            col = (255, 255, 255)
        return col
    return px


def smiley():
    ink = (70, 40, 55)

    def px(u, v, x, y):
        col = (255, 200, 221) if (int(u * 8) + int(v * 8)) % 2 else (255, 234, 243)
        dx, dy = u - 0.5, v - 0.5
        d = math.hypot(dx, dy)
        if d < 0.3:
            col = (232, 160, 60) if d > 0.285 else (255, 214, 102)
            for bx in (-0.17, 0.17):
                if math.hypot(dx - bx, dy - 0.07) < 0.05:
                    col = _mix(col, (255, 140, 170), 0.55)
            if any(((dx - ex) / 0.035) ** 2 + ((dy + 0.07) / 0.06) ** 2 < 1 for ex in (-0.1, 0.1)):
                col = ink
            if 0.15 < math.hypot(dx, dy + 0.02) < 0.18 and dy > 0.04:
                col = ink
        return col
    return px


def _in_triangle(px, py, a, b, c):
    def side(p1, p2):
        return (px - p2[0]) * (p1[1] - p2[1]) - (p1[0] - p2[0]) * (py - p2[1])
    d1, d2, d3 = side(a, b), side(b, c), side(c, a)
    return not ((d1 < 0 or d2 < 0 or d3 < 0) and (d1 > 0 or d2 > 0 or d3 > 0))


def mountains():
    sky = [(0.0, (255, 214, 196)), (0.35, (255, 186, 200)), (0.7, (214, 178, 232))]
    ridges = [(0.5, 0.16, 7.0, 0.4, (190, 156, 220)), (0.62, 0.13, 9.0, 2.1, (150, 112, 186)),
              (0.76, 0.1, 12.0, 4.0, (104, 70, 140))]

    def px(u, v, x, y):
        col = _ramp(sky, v)
        d = math.hypot(u - 0.68, v - 0.3)
        if d < 0.09:
            col = (255, 246, 218)
        elif d < 0.17:
            col = _mix(col, (255, 236, 205), (0.17 - d) / 0.08 * 0.6)
        for base, amp, freq, phase, c in ridges:
            top = base - amp * (1 - abs(math.sin(u * freq / 2 + phase))) - 0.02 * math.sin(u * freq * 1.7 + phase)
            if v > top:
                col = _mix(c, (60, 36, 90), min(0.5, (v - top) * 0.9))
        return col
    return px


def moon():
    clouds = [(0.12, 0.86, 0.12), (0.3, 0.82, 0.13), (0.5, 0.86, 0.12), (0.7, 0.81, 0.14),
              (0.9, 0.85, 0.12), (0.2, 0.97, 0.14), (0.6, 0.98, 0.15), (1.0, 0.96, 0.12)]

    def px(u, v, x, y):
        col = _mix((24, 20, 66), (98, 64, 140), v)
        if (x * 73856093 ^ y * 19349663) % 997 < 3:
            col = (255, 244, 220)
        glow = math.hypot(u - 0.48, v - 0.38)
        if glow < 0.34:
            col = _mix(col, (255, 220, 190), (0.34 - glow) * 0.6)
        if glow < 0.22 and math.hypot(u - 0.57, v - 0.31) > 0.19:
            col = (255, 230, 160) if glow < 0.205 else (240, 196, 120)
        for cx, cy, r in clouds:
            d = math.hypot(u - cx, (v - cy) * 1.3)
            if d < r:
                col = _mix((255, 214, 232), (214, 186, 240), (v - 0.7) * 2.5)
                if d > r - 0.012:
                    col = _mix(col, (150, 120, 190), 0.35)
        return col
    return px


def hearts():
    colors = [(255, 120, 150), (255, 160, 130), (196, 150, 235)]
    spots = [(0.18 + 0.32 * i + (0.16 if j % 2 else 0), 0.17 + 0.32 * j, colors[(i + j) % 3])
             for j in range(3) for i in range(-1, 3)]

    def heart(dx, dy, s):
        hx, hy = dx / s, -dy / s + 0.1
        return (hx * hx + hy * hy - 1) ** 3 - hx * hx * hy ** 3 <= 0

    def px(u, v, x, y):
        a, b = int(u * 12) % 2, int(v * 12) % 2
        col = [(255, 240, 245), (255, 214, 228), (255, 214, 228), (250, 190, 210)][a + 2 * b]
        for cx, cy, c in spots:
            dx, dy = u - cx, v - cy
            if abs(dx) < 0.14 and abs(dy) < 0.14:
                if heart(dx, dy, 0.085):
                    shine = math.hypot(dx + 0.035, dy + 0.035) < 0.018
                    return (255, 250, 252) if shine else c
                if heart(dx, dy, 0.1):
                    return (255, 255, 255)
        return col
    return px


def blossom():
    def branch(u):
        return 0.42 + 0.12 * math.sin(u * 3.2 + 0.3)

    flowers = [(t, branch(t) + (0.07 if k % 2 else -0.08), 0.095 - 0.015 * (k % 3))
               for k, t in enumerate((0.14, 0.27, 0.4, 0.52, 0.64, 0.76, 0.88))]
    petals = [(0.15, 0.82), (0.42, 0.9), (0.7, 0.78), (0.86, 0.95), (0.3, 0.68), (0.58, 0.62), (0.92, 0.66)]

    def px(u, v, x, y):
        col = _ramp([(0, (196, 226, 255)), (0.55, (255, 222, 236)), (1, (255, 236, 220))], v)
        if u < 0.95:
            thick = 0.035 * (1 - u) + 0.008
            if abs(v - branch(u)) < thick:
                col = (110, 70, 72)
            twig = branch(0.5) + (u - 0.5) * 0.6
            if 0.5 < u < 0.78 and abs(v - twig) < 0.008 + 0.01 * (0.78 - u):
                col = (110, 70, 72)
        for cx, cy, r in flowers:
            dx, dy = u - cx, v - cy
            d = math.hypot(dx, dy)
            if d < r:
                ang = math.atan2(dy, dx)
                edge = r * (0.62 + 0.38 * abs(math.cos(2.5 * ang)))
                if d < r * 0.22:
                    col = (240, 170, 80)
                elif d < edge:
                    col = _mix((255, 246, 250), (255, 150, 190), d / r)
        for cx, cy in petals:
            if ((u - cx) / 0.022) ** 2 + ((v - cy) / 0.012) ** 2 < 1:
                col = (255, 180, 208)
        return col
    return px


def kitty():
    ink, fur, inner, blush = (110, 70, 84), (255, 238, 222), (255, 182, 200), (255, 170, 190)
    ears = [((0.24, 0.42), (0.3, 0.12), (0.47, 0.34)), ((0.76, 0.42), (0.7, 0.12), (0.53, 0.34))]
    inner_ears = [((0.29, 0.38), (0.31, 0.2), (0.42, 0.34)), ((0.71, 0.38), (0.69, 0.2), (0.58, 0.34))]

    def px(u, v, x, y):
        col = (196, 236, 222)
        if math.hypot((u * 7) % 1 - 0.5, (v * 7) % 1 - 0.5) < 0.16:
            col = (226, 248, 238)
        for a, b, c in ears:
            if _in_triangle(u, v, a, b, c):
                col = ink
        for a, b, c in inner_ears:
            if _in_triangle(u, v, a, b, c):
                col = inner
        ex, ey = (u - 0.5) / 0.32, (v - 0.58) / 0.27
        e = ex * ex + ey * ey
        if e < 1.14:
            col = ink
        if e < 1:
            col = fur
            for bx in (0.31, 0.69):
                if ((u - bx) / 0.055) ** 2 + ((v - 0.66) / 0.03) ** 2 < 1:
                    col = _mix(fur, blush, 0.8)
            for cx in (0.38, 0.62):  # happy closed eyes: upper arcs
                d = math.hypot(u - cx, v - 0.58)
                if 0.04 < d < 0.055 and v < 0.58:
                    col = ink
            if _in_triangle(u, v, (0.47, 0.62), (0.53, 0.62), (0.5, 0.655)):
                col = (240, 130, 150)
            for mx in (0.47, 0.53):  # little "w" mouth
                d = math.hypot(u - mx, v - 0.665)
                if 0.022 < d < 0.032 and v > 0.665:
                    col = ink
            for wy, slope in ((0.64, -0.08), (0.68, 0.0), (0.72, 0.08)):  # whiskers
                for side in (-1, 1):
                    dx = (u - 0.5) * side
                    if 0.13 < dx < 0.3 and abs(v - (wy + slope * (dx - 0.13))) < 0.004:
                        col = ink
        return col
    return px


PICTURES = {"sunset": sunset, "rings": rings, "planet": planet, "rainbow": retro_rainbow, "smiley": smiley,
            "mountains": mountains, "moon": moon, "hearts": hearts, "blossom": blossom, "kitty": kitty}
