"""draw_fire.py  -  The hearth: one fire, going round for ever without a seam.

    python tools/draw_fire.py

assets/props/hearth, torch    24 frames each.  Heat rises through a field of noise that wraps on itself, so every
                       picture grows out of the one before it and the last one leads back to the first.
"""
import math
import os
import shutil
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from puppet import BONE, EMBER, ROOT, STONE, WOOD, Fig, bayer   # noqa: E402

N, W, BED = 24, 96, 80


def rising(seed, cx, cy):
    """Smooth noise over the picture that has risen exactly once round when k reaches N."""
    g = np.random.default_rng(seed).random((cy, cx + 2))

    def at(x, y):
        x, y = x / W * cx, y / W * cy
        x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
        u, v = x - x0, y - y0
        u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
        x0 = np.clip(x0, 0, cx)
        a, b = g[y0 % cy, x0], g[y0 % cy, x0 + 1]
        c, d = g[(y0 + 1) % cy, x0], g[(y0 + 1) % cy, x0 + 1]
        return (a + (b - a) * u) * (1 - v) + (c + (d - c) * u) * v
    return at


big, small = rising(5, 6, 5), rising(9, 13, 11)
sparks = [(np.random.default_rng(70 + i).random(5)) for i in range(9)]


CORE = (255, 228, 126)      # paler than this and the sprite shader takes it for something lit, not something burning
TONGUES = ((48, 15, 50, 0.0, 0), (39, 9, 34, .37, 31), (57.5, 9, 37, .71, 57), (45, 7, 42, .55, 13), (52.5, 7, 40, .18, 77))    # x, half width, height, phase, which part of the noise


def flame(f, k, X=48.0, bed=BED, z=1.0, tongues=TONGUES, bits=3):
    """Five tongues with one root.  Each leans, narrows and frays on its own; where they overlap they are hotter."""
    t = k / N
    x, y = (f.X - X) / z + 48.0, (f.Y - bed) / z + BED                  # drawn as if it were the big one
    heat = np.zeros_like(x)
    for cx, half, tall, ph, o in TONGUES:
        h = tall * (1 + .13 * math.sin((t + ph) * math.tau) + .07 * math.sin((t * 2 + ph) * math.tau))
        up = np.clip((BED - y) / h, 0, 1.6)
        lean = (big((x * .3 + o) % W, y * .55 + (t + ph) * W) - .5) * 17 * up ** 1.4 + (cx - 48) * -.35 * up ** 1.5
        fray = (small((x + o) % W, y + (t + ph) * W * 2) - .5) * 7 * up
        wide = half * np.clip(1 - up, 0, 1) ** .62 * (.8 + .2 * np.clip(up * 6, 0, 1))
        side = np.abs(x - cx + lean + fray) / np.maximum(.6, wide)
        one = np.where((side < 1.25) & (up < .97), (1.25 - side) * (1.02 - up * .62), 0)
        heat = np.maximum(heat, one) + np.minimum(heat, one) * .10
    # little pieces that get away
    for i in range(bits):
        q = (t + i / 3) % 1
        px, py = 48 + (i - 1) * 7 + math.sin(q * 5 + i * 2) * 4, 38 - q * 24
        r = 3.4 * (1 - q)
        heat = np.maximum(heat, np.where(np.hypot((x - px) * 1.5, y - py) < r, .42 - q * .16, 0))
    heat[f.Y > bed] = 0
    B = bayer(f.w, f.h)
    for lim, c in ((.10, EMBER[1]), (.28, EMBER[2]), (.62, EMBER[3]), (1.06, CORE)):
        f.a[heat > lim + (B - .5) * .14] = (*c, 255)
    return heat


def hearth(k):
    f = Fig(W, W, 3)
    for q in range(9):
        a = math.pi * q / 8
        f.ell(48 + math.cos(a) * 28, 84 - math.sin(a) * 4, 6, 4, BONE, bright=-.1)
    f.limb((34, 82), (60, 76), 3, 2.4, WOOD)
    f.limb((62, 82), (38, 76), 3, 2.4, WOOD)
    # the air round it: always the same dots, so that only the fire moves
    d = np.hypot(f.X - 48, (f.Y - 62) * .92) / (36 + 1.5 * math.sin(k / N * math.tau))
    m = (bayer(W, W) < (1 - d) * .38) & (f.a[..., 3] == 0) & (f.Y < 84)
    f.a[m] = (*EMBER[0], 255)
    flame(f, k)
    for a, b, c, d_, e in sparks:                                # each one lives a whole number of times
        n = 1 + int(e > .6)
        q = (k / N * n + a) % 1
        x, y = 48 + (b - .5) * 24 + math.sin(q * 6 + c * 6) * (2 + 5 * q), 66 - q * (34 + 28 * d_)
        if q < .92 and 0 <= x < W and y >= 1:
            f.dot(x, y, EMBER[3] if q < .5 else EMBER[2] if q < .75 else EMBER[1])
    # charred ends glowing through
    for x, y, p in ((41, 79, 0), (47, 78, 2), (54, 79, 4), (59, 77, 1)):
        f.dot(x, y, EMBER[2 + int(math.sin(k / N * math.tau * 2 + p) > 0)])
    for q in range(7):
        a = math.pi * q / 6
        f.ell(48 + math.cos(a) * 32, 86 + math.sin(a) * 5, 7, 5, BONE)
    return f.image()


def torch(k):
    f = Fig(48, 72, 18)
    f.limb((24, 68), (24, 46), 2.4, 3.4, WOOD)
    d = np.hypot(f.X - 24, f.Y - 32) / 22
    m = (bayer(48, 72) < (1 - d) * .42) & (f.a[..., 3] == 0)
    f.a[m] = (*EMBER[0], 255)
    flame(f, k, 24.0, 44, .66, ((48, 11, 50, 0.0, 0), (43, 6, 34, .37, 31), (53, 6, 38, .71, 57)), 1)
    f.ell(24, 45, 7, 3, STONE)
    return f.image()


if __name__ == '__main__':
    d = os.path.join(ROOT, 'props', 'hearth')
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    for k in range(N):
        hearth(k).save(os.path.join(d, f'{k:02d}.png'))
    d = os.path.join(ROOT, 'props', 'torch')
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    for k in range(N):
        torch(k).save(os.path.join(d, f'{k:02d}.png'))
    print(f'hearth and torch, {N} frames each')
