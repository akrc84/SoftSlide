"""Procedurally drawn pictures for Picture mode (pure Python, no image files).

Each entry in PICTURES returns a pixel function; `render(name)` gives SIZE*SIZE RGBA bytes
(row 0 at the top) and `rows(name)` yields the same bytes one row at a time.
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


def rows(name):
    pixel = PICTURES[name]()
    for y in range(SIZE):
        v = y / (SIZE - 1)
        row = bytearray(SIZE * 4)
        for x in range(SIZE):
            r, g, b = pixel(x / (SIZE - 1), v, x, y)
            row[x * 4:x * 4 + 4] = (int(min(255, max(0, r))), int(min(255, max(0, g))),
                                    int(min(255, max(0, b))), 255)
        yield bytes(row)


def render(name):
    return b"".join(rows(name))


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


PICTURES = {"sunset": sunset, "rings": rings, "planet": planet, "rainbow": retro_rainbow, "smiley": smiley}
