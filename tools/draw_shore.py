"""draw_shore.py  -  The edge of the sea: a sheet of dark water with foam along its front and lace behind it.

    python tools/draw_shore.py        -> assets/ocean/surf/0-7.png   (128x56: 10 m along the beach, 4.4 m up it)

The top of the picture is the front, the side nearest the land.  It tiles sideways and loops over 8 frames.
"""
import math
import os

import numpy as np
from PIL import Image

W, H, N = 128, 56, 8
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'assets', 'ocean', 'surf')
FOAM = [(108, 118, 130), (166, 174, 182), (222, 226, 226)]
DEEP, FILM, GLINT = (9, 14, 22), (15, 21, 31), (54, 66, 84)
X, Y = np.meshgrid(np.arange(W), np.arange(H))


def blobs(cx, cy, seed):
    """Smooth noise that repeats across the picture (and down it)."""
    g = np.random.default_rng(seed).random((cy, cx))
    x, y = X / W * cx, Y / H * cy
    i, j = x.astype(int), y.astype(int)
    fx, fy = x - i, y - j
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    p = lambda a, b: g[(j + b) % cy, (i + a) % cx]   # noqa: E731
    return (p(0, 0) * (1 - fx) + p(1, 0) * fx) * (1 - fy) + (p(0, 1) * (1 - fx) + p(1, 1) * fx) * fy


A, B, C = blobs(16, 9, 3), blobs(16, 9, 8), blobs(30, 14, 5)


def frame(k):
    t = k / N * math.tau
    u = X / W * math.tau
    front = 6 + 2.6 * np.sin(u * 2 + .6) + 1.9 * np.sin(u * 5 + 1 + math.sin(t) * .5) + 1.2 * np.sin(u * 11 + t) + .8 * np.sin(u * 19 - t)
    d = Y - front                                                     # how far behind the front
    a = np.zeros((H, W, 4), np.uint8)
    wet = d >= 0
    a[wet] = (*FILM, 255)
    a[wet & (d > 26 + 8 * A)] = (*DEEP, 255)
    # lace: the thin walls between bubbles, wide open further back
    n = A * (.5 + .5 * math.cos(t)) + B * (.5 - .5 * math.cos(t)) + (C - .5) * .25
    wall = np.abs(n - .5)
    fade = np.clip(1 - d / 30, 0, 1)
    a[wet & (wall < .055 * fade)] = (*FOAM[0], 255)
    a[wet & (wall < .030 * fade) & (d < 17)] = (*FOAM[1], 255)
    # the lip of it
    lip = 2.6 + 2.2 * C
    a[wet & (d < lip + 1.6)] = (*FOAM[1], 255)
    a[wet & (d < lip)] = (*FOAM[2], 255)
    a[wet & (d > lip) & (d < lip + 1.6) & (C > .62)] = (*FOAM[0], 255)
    a[wet & (d > 20) & (C > .86 + .05 * math.sin(t)) & (Y % 3 == 0)] = (*GLINT, 255)
    return Image.fromarray(a)


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    for k in range(N):
        frame(k).save(os.path.join(OUT, f'{k}.png'))
    print('surf', N, 'frames')
