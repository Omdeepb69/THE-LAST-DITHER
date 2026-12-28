"""draw_sword.py  -  The Straightedge, alive.

    python tools/draw_sword.py

assets/weapons/straightedge/idle    a light climbs the marks, from nought to fifteen
                           /charge  frame n: the first n marks are lit (a held blow counts them)
                           /hot     all of them, and the edge is burning
"""
import math
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from puppet import BONE, BRASS, DARK, EMBER, K, WINE, Fig, bayer   # noqa: E402

os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
W, H = 112, 192
TOP, BOT = 10, 140                       # the ruled part of the blade
MARKS = 16                               # nought to fifteen


def mark_y(n):
    return BOT - 9 - n * 7


def sword(lit=(), heat=.45, t=0.0, burn=0.0):
    """lit: {mark: 0..1}; heat: the ember inside; t: 0..1 round the loop; burn: fire along the edge"""
    f = Fig(W, H, 90)
    w = 2 * math.pi * t
    # the cord's loose ends, stirring
    for k, (n, ph) in enumerate(((22, 0), (15, 1.3))):
        pts = [(50 - k * 3 + math.sin(w + ph + i * .5) * i * .32 - i * .35, 170 + i) for i in range(n)]
        f.line(pts, WINE[4 - k], 2)
    # grip and plumb-bob
    f.limb((56, 150), (56, 176), 4, 4, WINE)
    for y in range(150, 177, 5):
        f.line([(52, y + 3), (60, y)], WINE[5])
        f.line([(52, y + 4), (60, y + 1)], WINE[0])
    f.poly([(50, 177), (62, 177), (60, 184), (56, 191), (52, 184)], BRASS)
    f.line([(51, 179), (61, 179)], BRASS[0])
    # a protractor, bent round the knuckles
    arc = [(56 - math.sin(a) * 21, 163 - math.cos(a) * 19) for a in np.linspace(.12, math.pi - .35, 26)]
    for p, q in zip(arc, arc[1:]):
        f.limb(p, q, 2.2, 2.2, BRASS)
    for i in range(2, 25, 3):
        a = np.linspace(.12, math.pi - .35, 26)[i]
        f.line([arc[i], (56 - math.sin(a) * 18, 163 - math.cos(a) * 16)], BRASS[0])
    # the spine: black iron, filed into teeth, one for each mark
    spine = [(44, 142), (44, 24), (41, 19), (44, 15), (47, 4), (51, 12), (51, 142)]
    f.poly(spine, DARK, bright=.18)
    for n in range(MARKS):
        y = mark_y(n)
        f.a[y - 1:y + 1, 43:45] = 0
        f.a[y - 1:y + 1, 45] = (*K, 255)
    f.line([(49, 140), (49, 14)], (52, 52, 54))
    # the gap, and what is in it
    gap = f.mask(lambda d: d.rectangle([52, 16, 54, 141], fill=1))
    yy = f.Y
    e = heat + .28 * np.sin(yy * .16 - w * 2) + .14 * np.sin(yy * .41 + w * 3) + (yy - 70) / 260
    B = bayer(W, H)
    for lv, c in ((-9, EMBER[0]), (.12, EMBER[1]), (.42, EMBER[2]), (.74, EMBER[3]), (1.0, EMBER[4])):
        f.a[gap & (e + (B - .5) * .3 > lv)] = (*c, 255)
    # the ruler: white steel, a bevel, and a tip that was snapped and ground
    rule = f.poly([(55, 142), (66, 142), (68, 136), (68, 34), (64, 28), (67, 24), (55, 7)], BONE, bright=.1)
    bev = f.mask(lambda d: d.polygon([(65, 141), (68, 136), (68, 34), (65, 29)], fill=1)) & rule
    f.a[bev, :3] = (255, 255, 255)
    f.line([(64, 140), (64, 30)], (120, 116, 112), over=rule)
    f.cracks(rule, 3, 9, (150, 146, 140))
    for y in (52, 87, 113):                                   # it has met other blades
        f.a[y:y + 2, 68] = (*K, 255)
        f.a[y, 67] = (*K, 255)
    for n in range(MARKS):
        y, big = mark_y(n), n % 5 == 0
        x0 = 56 if big else 59
        v = lit.get(n, 0) if isinstance(lit, dict) else (1 if n in lit else 0)
        if n == 0 and not v:                                  # nought is almost worn away
            for x in range(57, 64, 3):
                f.dot(x, y, (170, 167, 162))
            continue
        c = EMBER[4] if v > .8 else EMBER[3] if v > .5 else EMBER[2] if v > .2 else (150, 30, 44) if big else K
        f.a[y:y + (2 if big or v > .5 else 1), x0:64] = (*c, 255)
        if v > .5:                                            # it lights the steel round it
            for dy, dx in ((-1, 0), (2, 0)):
                f.a[y + dy, x0 + 1:63:2] = (*EMBER[3], 255)
            f.a[y, 65:69] = (*EMBER[3], 255)
    if burn:                                                  # fire licking off the edge
        for y in range(26, 140):
            n = int(burn * (3.2 + 2.6 * math.sin(y * .33 + w * 2) + 2.2 * math.sin(y * .81 - w * 3)))
            for x in range(n):
                k = x / max(1, n)
                if B[y % H, x] < 1.1 - k * .8:
                    f.a[y, 69 + x] = (*EMBER[3 if k < .35 else 2 if k < .7 else 1], 255)
        f.a[bev, :3] = EMBER[4]
    # the guard: a small eclipse, its corona turning over slowly
    f.poly([(38, 150), (74, 150), (80, 143), (74, 141), (40, 141), (33, 144)], BRASS)
    f.line([(37, 147), (76, 147)], BRASS[1])
    for i in range(12):
        a = i * math.pi / 6 + .2
        r = 13 + 2.4 * math.sin(w + i * 2.1) + (2 if i % 3 == 0 else 0)
        f.line([(56 + math.cos(a) * 9, 144 + math.sin(a) * 9), (56 + math.cos(a) * r, 144 + math.sin(a) * r)], EMBER[2] if heat > .7 else BRASS[5], 2 if i % 3 == 0 else 1)
    f.ell(56, 144, 9.5, 9.5, BRASS)
    f.ell(56, 144, 7, 7, [K] * 6, ink=False)
    f.ring(56, 144, 7, EMBER[4] if heat > .7 else EMBER[3])
    return f.image()


def main():
    def save(im, p):
        os.makedirs(os.path.dirname(p), exist_ok=True)
        im.save(p)
    D = 'assets/weapons/straightedge'
    N = 20
    for i in range(N):                                        # the light climbs, then rests
        lit = {n: max(0, 1 - abs(i * 1.0 - n) * .38) if n <= i else 0 for n in range(MARKS)}
        save(sword(lit, .42 + .12 * math.sin(i / N * math.tau), i / N), f'{D}/idle/{i:02d}.png')
    for i in range(MARKS + 1):
        save(sword({n: 1 for n in range(i)}, .4 + i * .035, i / 17), f'{D}/charge/{i:02d}.png')
    for i in range(8):
        save(sword({n: 1 for n in range(MARKS)}, 1.0, i / 8, 1), f'{D}/hot/{i:02d}.png')
    still = sword({5: .4, 10: .4, 15: .4}, .55, .1)
    save(still, D + '.png')
    c = still.crop(still.getbbox())
    s = max(c.size) + 4
    ic = Image.new('RGBA', (s, s))
    ic.paste(c, ((s - c.width) // 2, (s - c.height) // 2))
    save(ic.rotate(-40, Image.NEAREST), 'assets/icons/straightedge.png')


if __name__ == '__main__':
    main()
