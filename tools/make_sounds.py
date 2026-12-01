"""Generate the game's sound effects into assets/sounds/ (standard library only).

Soft, short, synthesized sounds: no recordings, so there is nothing to license.
Run once after changing a sound:  python tools/make_sounds.py
This folder is excluded from the APK (see buildozer.spec).
"""
import math
import os
import random
import struct
import wave

RATE = 22050
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "sounds")

# Note frequencies (Hz)
E4, G4, C5, E5, G5, B5, C6, E6, G6 = 329.6, 392.0, 523.3, 659.3, 784.0, 987.8, 1046.5, 1318.5, 1568.0
BELL = ((1, 1.0), (2, 0.35), (3, 0.12), (4.2, 0.06))
WARM = ((1, 1.0), (2, 0.18), (3, 0.05))


def tone(freq, dur, decay, partials=WARM, attack=0.004):
    out = []
    for i in range(int(RATE * dur)):
        t = i / RATE
        env = min(1.0, t / attack) * math.exp(-t * decay)
        out.append(env * sum(a * math.sin(2 * math.pi * freq * k * t) for k, a in partials))
    return out


def noise(dur, decay, seed=1):
    rnd, prev, out = random.Random(seed), 0.0, []
    for i in range(int(RATE * dur)):
        prev += (rnd.uniform(-1, 1) - prev) * 0.25  # simple low-pass for a soft "tick"
        out.append(prev * math.exp(-i / RATE * decay))
    return out


def mix(*tracks):
    """tracks: (start_seconds, samples, gain)"""
    length = max(int(start * RATE) + len(s) for start, s, _ in tracks)
    out = [0.0] * length
    for start, samples, gain in tracks:
        off = int(start * RATE)
        for i, v in enumerate(samples):
            out[off + i] += v * gain
    return out


def write(name, samples, peak):
    top = max(abs(v) for v in samples) or 1.0
    fade = int(0.01 * RATE)
    frames = bytearray()
    for i, v in enumerate(samples):
        k = min(1.0, (len(samples) - i) / fade)  # short fade-out avoids a click at the end
        frames += struct.pack("<h", int(v / top * peak * k * 32767))
    with wave.open(os.path.join(OUT, name + ".wav"), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(bytes(frames))


def main():
    os.makedirs(OUT, exist_ok=True)
    # A soft wooden "tock" for every slide.
    write("slide", mix((0, tone(440, 0.09, 55, ((1, 1.0), (2.76, 0.3), (5.4, 0.08))), 1.0),
                       (0, noise(0.012, 300), 0.25)), 0.32)
    write("tap", tone(720, 0.06, 70, ((1, 1.0), (2, 0.2))), 0.26)
    for i, f in enumerate((E5, G5, C6), 1):
        write(f"star{i}", tone(f, 0.6, 6, BELL), 0.36)
    write("win", mix(*[(k * 0.09, tone(f, 1.2, 4.5, BELL), 1.0) for k, f in enumerate((C5, E5, G5, C6))]), 0.45)
    write("coin", mix((0, tone(B5, 0.08, 30, BELL), 0.8), (0.07, tone(E6, 0.4, 9, BELL), 1.0)), 0.3)
    write("lose", mix((0, tone(G4, 0.5, 6), 1.0), (0.18, tone(E4, 0.7, 5), 1.0)), 0.32)
    write("hint", mix(*[(k * 0.05, tone(f, 0.3, 14, BELL), 1.0) for k, f in enumerate((C6, E6, G6))]), 0.26)


if __name__ == "__main__":
    main()
