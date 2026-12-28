"""draw_sopemaru.py  -  Sopemaru, after the first drawing of him (assets/sopemaru): a ragged dark cone that
never touches the ground, a square head, two white eyes and nothing else to go by.

    python tools/draw_sopemaru.py

He keeps a paper parasol over himself, because of the light, and he wears the shop.

assets/sheets/sopemaru         idle, move, back (leading the way), bow, shy
assets/sheets/sopemaru_grey    after somebody gave him half: lighter, and with a hand
"""
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from puppet import BONE, BRASS, K, PAPER, WINE, Fig, noise, sheet   # noqa: E402

W, H = 152, 176
SOOT = [(20, 20, 23), (32, 32, 36), (45, 45, 49), (60, 60, 64), (80, 79, 83), (108, 106, 109)]
DISH = [(70, 70, 72), (96, 96, 97), (124, 123, 122), (152, 150, 147), (180, 177, 171), (208, 204, 196)]
TIP, SHOULDER, HEAD = 164, 74, 47                 # where he ends, where he is widest, where his face is


def draw(ps, back, k):
    f = Fig(W, H, 31)
    t = ps['t'] * math.tau
    s, lean, dip = ps.get('s', 1.0), ps.get('lean', 0.0), ps.get('dip', 0.0)
    ramp = DISH if ps.get('grey') else SOOT
    bob = math.sin(t) * 2.2
    CX = 70 + math.sin(t) * 1.2
    Y = lambda y: TIP - (TIP - y) * s + bob + dip * (TIP - y) / (TIP - HEAD)                       # noqa: E731
    X = lambda x, y: CX + (x + lean * (TIP - y) * .30 + math.sin(t - (TIP - y) * .045) * (y - 60) * .05 * (y > 60)) * s   # noqa: E731
    tilt = ps.get('tilt', .10) + math.sin(t) * .03
    # the parasol, behind his head; nothing holds it either
    px, py = X(9, HEAD), Y(HEAD - 26) + ps.get('low', 0)
    ca, sa = math.cos(tilt), math.sin(tilt)
    P = lambda a, b: (px + a * ca - b * sa, py + a * sa + b * ca)   # noqa: E731

    def parasol():
        f.limb(P(0, 0), P(0, 62), 1.3, 1.1, BONE)
        rim = [P(-46 + 92 * i / 8, 15 + (3.5 if i % 2 else 0) - 3 * math.sin(i / 8 * math.pi)) for i in range(9)]
        top = P(0, -13)
        m = f.poly([top, *[P(a, b) for a, b in ((-20, -5), (-36, 5))], *rim, *[P(a, b) for a, b in ((36, 5), (20, -5))]], PAPER, grain=.10)
        for i in range(1, 8):
            f.line([top, rim[i]], (116, 110, 102) if i != 4 else (90, 86, 80), over=m)
        f.line([P(-34, 9), P(-20, 5), P(0, 3), P(20, 5), P(34, 9)], (150, 60, 66), over=m)
        f.ell(*P(0, -14), 1.6, 2.2, WINE)
    if not ps.get('low'):
        parasol()
    # him: one shape, coming apart at the edges
    y = np.arange(H, dtype=float)
    y0, y1 = Y(SHOULDER), Y(TIP)
    q = np.clip((y - y0) / (y1 - y0), 0, 1)
    half = 33 * s * (1 - q ** 1.12)
    slope = np.clip((y - (y0 - 6 * s)) / (6 * s), 0, 1)
    fr = lambda o: 1.7 * np.sin(y * .62 + t + o) + 1.3 * np.sin(y * 1.31 - t * 2 + o * 2) + .9 * np.sin(y * 2.3 + t * 3 + o)   # noqa: E731
    src = TIP - (y1 - y) / s                                                  # back to the drawing's own rows
    mid = np.array([X(0, v) for v in src])
    inside = (y > y0 - 6 * s) & (y < y1)
    L, R = mid - half * slope - fr(0) * inside, mid + half * slope + fr(2.1) * inside
    XX, YY = f.X, f.Y
    body = (XX > L[:, None]) & (XX < R[:, None]) & inside[:, None] & (half[:, None] > .4)
    for i, (yy, sd, n) in enumerate(((78, -1, 11), (80, 1, 10), (92, -1, 8), (99, 1, 9), (112, -1, 8), (121, 1, 7), (134, -1, 7), (142, 1, 6))):   # burrs
        n = n * (.75 + .35 * math.sin(t + i * 1.9)) * s
        r = int(Y(yy))
        if 0 <= r < H:
            e = L[r] if sd < 0 else R[r]
            body |= f.mask(lambda d: d.line([(e - sd * 5, r), (e + sd * n * .6, r - 1), (e + sd * n, r - 1 - 3 * math.sin(t + i))], fill=1, width=2))
    f.paint(body, ramp, grain=.22, bright=-.12, vgrad=.30)
    n = noise(W, H, 9.0, 5)
    for o in (-.45, -.1, .3, .62):                                             # folds
        m = body & (np.abs(XX - (mid + half * o * .9)[:, None]) < .8) & (YY > y0 + 6) & (YY < y1 - 10) & (n > .36)
        f.a[m, :3] = ramp[0]
    # the head
    hx, hy = X(0, HEAD) + ps.get('nod', 0) * 3, Y(HEAD) + ps.get('nod', 0) * 9
    hw, hh = 14.5 * s, 14 * s
    hd = (np.abs(XX - hx) < hw + .8 * np.sin(YY * .8 + t)) & (YY > hy - hh + 1.4 * np.sin(XX * .7 + t * 2)) & (YY < hy + hh + 7 * s)
    for i in range(4):                                                         # smoke off the top of it
        a, b = hx - 9 * s + i * 6 * s, hy - hh + 1
        h = (5 + 4 * math.sin(t + i * 2.2)) * s
        hd |= f.mask(lambda d: d.line([(a, b + 2), (a + math.sin(t + i) * 2, b - h * .5), (a + math.sin(t + i + .8) * 4, b - h)], fill=1, width=2))
    f.paint(hd, ramp, grain=.18, bright=-.05, vgrad=.1)
    if not back:
        fx, fy = hx + ps.get('look', 0) * 2.5, hy + 1 * s
        f.a[(np.abs(XX - fx) < 9.5 * s) & (np.abs(YY - fy) < 7 * s) & ~((np.abs(XX - fx) > 7.5 * s) & (np.abs(YY - fy) > 5 * s))] = (3, 3, 4, 255)
        ey, lk = fy - .5, ps.get('look', 0) * 1.5
        for sd in (-1, 1):
            ex = fx + sd * 4.3 * s + lk
            e = ps.get('eyes', 'open')
            if e == 'shut':
                f.line([(ex - 1.6, ey + 1), (ex + 1.6, ey + 1)], (170, 168, 164))
            elif e == 'glad':
                f.line([(ex - 2, ey + 1), (ex, ey - 1.4), (ex + 2, ey + 1)], (255, 255, 255))
            else:
                r = 2.3 if e == 'wide' else 1.7
                f.a[(np.abs(XX - ex) <= r) & (np.abs(YY - ey) <= r)] = (255, 255, 255, 255)
    # the shop, on a string from shoulder to shoulder
    a, b = (X(-27, SHOULDER + 3), Y(SHOULDER + 3)), (X(27, SHOULDER + 3), Y(SHOULDER + 3))
    line = [(a[0] + (b[0] - a[0]) * i / 12, a[1] + (b[1] - a[1]) * i / 12 + 15 * s * math.sin(i / 12 * math.pi)) for i in range(13)]
    f.line(line, (150, 48, 58))
    sw = lambda i: math.sin(t - i * .9) * 1.6 + lean * -7   # noqa: E731
    if not back:
        def hang(i, ln):
            x, yy = line[i]
            f.line([(x, yy), (x + sw(i), yy + ln)], (120, 44, 52))
            return x + sw(i), yy + ln
        x, yy = hang(2, 5)                                                     # a door key
        f.ell(x, yy + 2, 2.4, 2.4, BRASS)
        f.dot(x, yy + 2, K)
        f.line([(x, yy + 5), (x, yy + 12), (x + 3, yy + 12)], (186, 140, 70))
        x, yy = hang(5, 6)                                                     # a lamp with nobody in it
        f.poly([(x - 4, yy + 2), (x + 4, yy + 2), (x + 5, yy + 12), (x - 5, yy + 12)], [(28, 26, 24)] * 2 + [(52, 48, 44)] * 4)
        f.poly([(x - 5, yy + 2), (x + 5, yy + 2), (x, yy - 2)], BRASS)
        f.line([(x - 5, yy + 12), (x + 5, yy + 12)], (140, 98, 44))
        x, yy = hang(8, 4)                                                     # a price
        m = f.poly([(x - 3, yy), (x + 4, yy + 1), (x + 3, yy + 11), (x - 4, yy + 10)], PAPER)
        f.line([(x - 2, yy + 4), (x + 2, yy + 5)], (90, 86, 80), over=m)
        f.line([(x - 2, yy + 7), (x + 1, yy + 7)], (90, 86, 80), over=m)
        x, yy = hang(10, 6)                                                    # a spoon
        f.line([(x, yy), (x, yy + 8)], (170, 167, 162))
        f.ell(x, yy + 10, 2, 3, BONE)
    if ps.get('grey') and not back:                                            # look!
        w = ps.get('wave', math.sin(t * 2))
        h = (X(40, 84) + w * 2, Y(70))
        f.limb((X(28, 84), Y(84)), h, 2.4, 1.8, BONE)
        for j in range(4):
            f.limb(h, (h[0] - 3 + j * 2.4 + w, h[1] - 7 + abs(j - 1.5)), .9, .7, BONE)
    if ps.get('low'):
        parasol()
    for i in range(9):                                                         # crumbs of him, going up
        u = (ps['t'] + i * .37) % 1
        x = CX + (-1) ** i * (16 + (i * 13) % 26) + math.sin(t + i) * 2
        yy = Y(110) - u * 70 * s
        if u < .85:
            f.a[(XX == int(x)) & (YY == int(yy)) & (f.a[..., 3] == 0)] = (*ramp[2 if u < .5 else 1], 255)
    return f


def cyc(n, **k):
    return [dict(k, t=i / n) for i in range(n)]


def anims(**base):
    idle = cyc(30, **base)
    for i, p in enumerate(idle):
        p['look'] = -1 if 8 <= i < 13 else 1 if 20 <= i < 24 else 0
        if i in (6, 7, 26):
            p['eyes'] = 'shut'
    bow = []
    for i in range(14):
        q = math.sin(min(1, i / 5) * math.pi / 2) if i < 9 else 1 - (i - 9) / 5
        bow.append(dict(base, t=i / 14, nod=q, lean=.25 * q, tilt=.10 + .45 * q, eyes='glad' if q > .4 else 'open'))
    shy = cyc(10, **dict(base, s=.74, low=16, eyes='wide', tilt=-.12))
    return {'idle': (idle, 10, True, False), 'move': (cyc(12, **dict(base, lean=.34, tilt=.24)), 12, True, False), 'back': (cyc(12, **dict(base, lean=.10, tilt=-.10)), 12, True, True),
            'bow': (bow, 12, False, False), 'glad': (cyc(12, **dict(base, eyes='glad')), 10, True, False), 'shy': (shy, 10, True, False)}


if __name__ == '__main__':
    print(sheet('sopemaru', draw, anims(), W, H, base=4))
    print(sheet('sopemaru_grey', draw, anims(grey=1), W, H, base=4))
