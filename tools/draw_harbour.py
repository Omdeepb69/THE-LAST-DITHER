"""draw_harbour.py  -  Bleached planking for the boat, and the board that says where you are.

    python tools/draw_harbour.py      # writes assets/world/hull.png and assets/world/sign_halftone.png
"""
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
os.chdir(os.path.dirname(HERE))
from draw_world import tex, tnoise   # noqa: E402

GREY = [(20, 17, 17), (58, 52, 50), (96, 88, 84), (134, 125, 118), (168, 158, 148), (200, 190, 178)]


def hull():
    n = 64
    y, x = np.mgrid[0:n, 0:n]
    row = y // 16
    grain = np.sin(y * 1.9 + tnoise(n, 8, 3) * 9 + row * 2) * .09 + (tnoise(n, 32, 5) - .5) * .22
    v = .62 + (np.array([.0, -.10, .05, -.05])[row]) + grain
    v[y % 16 == 1] += .16                                    # the lit lip of each strake
    v[y % 16 == 14] -= .22
    v[y % 16 == 15] = 0
    for r, at in enumerate((11, 43, 27, 59)):                # where one plank meets the next
        v[r * 16:r * 16 + 15, at] = .05
        for d in (-3, 3):
            v[r * 16 + 4, at + d] = v[r * 16 + 10, at + d] = .08
    tex('hull', np.clip(v, 0, .99), GREY)


def sign():
    from game.ui import text
    t = text('HALFTONE', 'bone')
    w, h = 96, 20
    im = Image.new('RGBA', (w, h), (40, 30, 26, 255))
    px = im.load()
    for i in range(w):
        for j in range(h):
            if j in (0, h - 1) or i in (0, w - 1):
                px[i, j] = (12, 10, 10, 255)
            elif j % 6 == 5 or (i * 7 + j * 13) % 29 == 0:
                px[i, j] = (30, 22, 19, 255)
    k = min((w - 8) // t.width, (h - 4) // t.height) or 1
    t = t.resize((t.width * k, t.height * k), 0)
    im.alpha_composite(t, ((w - t.width) // 2, (h - t.height) // 2))
    half = np.array(im)                                      # painted in full, once.  half of it has gone
    yy, xx = np.mgrid[0:h, 0:w]
    worn = (xx > w * .52) & ((xx + yy) % 2 == 0) & (half[..., :3].max(-1) > 120)
    half[worn, :3] = (70, 58, 52)
    Image.fromarray(half).save('assets/world/sign_halftone.png')


if __name__ == '__main__':
    hull()
    sign()
