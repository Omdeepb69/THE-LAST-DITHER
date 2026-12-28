"""
draw_world.py  -  Textures, props, weapons and icons for everything past the Valley.

    python tools/draw_world.py      # writes assets/world, assets/props, assets/weapons, assets/icons
"""
import math
import os
import sys
from multiprocessing import Pool

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from puppet import *            # noqa: F401,F403,E402
import draw_stage1_sprites as s1   # noqa: E402


def out(img, *parts):
    p = os.path.join(ROOT, *parts)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    img.save(p)


def tnoise(n, cells, seed):
    """Tileable value noise n x n."""
    r = np.random.default_rng(seed)
    g = r.random((cells, cells))
    x = np.arange(n) / n * cells
    i, f = x.astype(int), x % 1
    f = f * f * (3 - 2 * f)
    a, b = g[i][:, i], g[i][:, (i + 1) % cells]
    c, d = g[(i + 1) % cells][:, i], g[(i + 1) % cells][:, (i + 1) % cells]
    F, Fy = f[None], f[:, None]
    return (a * (1 - F) + b * F) * (1 - Fy) + (c * (1 - F) + d * F) * Fy


def tex(name, v, ramp, over=None):
    c = ramp_pick(ramp, v)
    a = np.dstack([c, np.full(v.shape, 255, np.uint8)])
    if over:
        a = over(a) if over(a.copy()) is not None else a
    out(Image.fromarray(a.astype(np.uint8), 'RGBA'), 'world', name + '.png')


def blocks(n, rows, cols, seed, off=True, lo=.45, hi=.8, wear=.2, joint=.0, bevel=.18):
    """Coursed masonry as a height value 0..1; joints are dark."""
    r = np.random.default_rng(seed)
    v = np.zeros((n, n))
    rh = n // rows
    cw = n // cols
    for a in range(rows):
        o = (cw // 2 if (a % 2 and off) else 0)
        for b in range(cols):
            t = r.uniform(lo, hi)
            for y in range(rh):
                for x in range(cw):
                    xx, yy = (b * cw + x + o) % n, a * rh + y
                    e = 0
                    if x == 0 or y == rh - 1:
                        v[yy, xx] = joint
                        continue
                    if y == 0 or x == 1:
                        e = bevel
                    if x == cw - 1 or y == rh - 2:
                        e = -bevel
                    v[yy, xx] = t + e
    m = v > joint + .001
    v = v + (tnoise(n, 8, seed) - .5) * wear * m
    return v


def cracks(a, n, seed, col=(0, 0, 0)):
    r = np.random.default_rng(seed)
    h, w = a.shape[:2]
    for _ in range(n):
        x, y = int(r.integers(w)), int(r.integers(h))
        for _ in range(int(r.integers(6, 20))):
            a[y % h, x % w, :3] = col
            y += 1
            x += int(r.integers(-1, 2))
    return a


COLD = [(20, 21, 24), (38, 40, 44), (58, 60, 64), (84, 86, 90), (116, 117, 120), (150, 150, 152)]
INKW = [(4, 4, 6), (10, 10, 12), (18, 18, 20), (30, 30, 32), (46, 46, 48), (66, 66, 68)]


def textures():
    N = 64
    n1, n2 = tnoise(N, 8, 1), tnoise(N, 16, 2)
    Y, X = np.mgrid[0:N, 0:N]
    tex('floor', blocks(N, 4, 4, 11, lo=.35, hi=.6), STONE, lambda a: cracks(a, 5, 1))
    tex('brick', blocks(N, 8, 4, 12, lo=.35, hi=.65), STONE, lambda a: cracks(a, 4, 2))
    tex('bigstone', blocks(N, 2, 2, 13, lo=.45, hi=.7, wear=.35), STONE, lambda a: cracks(a, 8, 3))
    tex('cobble', blocks(N, 8, 8, 14, lo=.25, hi=.6, wear=.4), COLD)
    tex('cold', blocks(N, 8, 4, 15, lo=.2, hi=.5, wear=.35), COLD, lambda a: cracks(a, 6, 4))
    tex('plaster', .78 + (n1 - .5) * .3 + (n2 - .5) * .12 - (Y > 58) * .25, BONE, lambda a: cracks(a, 5, 5))
    tex('soot', .3 + (n1 - .5) * .5 + (n2 - .5) * .2, DARK, lambda a: cracks(a, 5, 6, (52, 52, 54)))
    # timber: planks on end
    pl = (X // 11 * 37 % 7) / 7 * .25 + .4 + (tnoise(N, 16, 7).T - .5) * .1 + np.sin(X * 1.7 + n1 * 6) * .08
    tex('timber', np.where(X % 11 == 0, 0, pl), WOOD)
    pl = (Y // 8 * 37 % 7) / 7 * .25 + .4 + np.sin(Y * 2.1 + n1 * 6) * .08
    tex('boards', np.where((Y % 8 == 0) | ((X + (Y // 8) * 23) % 64 == 0), 0, pl), WOOD)
    # roof tiles: overlapping scales
    ry = Y % 8
    rx = (X + (Y // 8 % 2) * 4) % 8
    sc = np.hypot(rx - 3.5, (ry - 1) * .9)
    tex('roof', np.where(sc > 4.4, 0, .75 - ry * .08 + (n1 - .5) * .2), SHADE)
    # shoji: paper panes in a dark lattice, a lit version and a dead one
    gr = (X % 16 < 2) | (Y % 16 < 2)
    tex('shoji', np.where(gr, 0, .78 + (n1 - .5) * .15), PAPER)

    def lit(a):
        m = ~gr
        g = 1 - np.hypot(X - 32, Y - 40) / 60 + (n1 - .5) * .25
        c = ramp_pick(EMBER, np.clip(g, .3, .95), .3)
        a[m, :3] = c[m]
        return a
    tex('shoji_lit', np.where(gr, 0, .5), WOOD, lit)
    tex('shoji_dark', np.where(gr, .5, .05 + n1 * .1), DARK)
    # drafting paper: pale, ruled
    pg = .82 + (n1 - .5) * .1

    def rule(a):
        a[(X % 16 == 0) | (Y % 16 == 0), :3] = (170, 165, 152)
        a[(X % 64 == 0) | (Y % 64 == 0), :3] = (120, 114, 104)
        return a
    tex('paper', pg, PAPER, rule)
    tex('paper_plain', pg, PAPER, lambda a: cracks(a, 2, 8, (170, 165, 152)))

    def script(a):
        r = np.random.default_rng(4)
        for row in range(4, 62, 6):
            x = 4
            while x < 58:
                w = int(r.integers(3, 10))
                if r.random() < .12:
                    a[row - 1:row + 3, x:x + w, :3] = 0
                else:
                    for q in range(w):
                        a[row + int(r.integers(-1, 2)), x + q, :3] = (52, 50, 46)
                x += w + 3
        return a
    tex('paper_text', pg, PAPER, script)
    tex('ink', .12 + (n1 - .5) * .3 + (n2 > .82) * .5, INKW)
    tex('inkwall', blocks(N, 4, 2, 16, lo=.25, hi=.45, wear=.3), INKW, lambda a: cracks(a, 6, 7, (0, 0, 0)))
    # shelves of rolled maps

    def shelf(a):
        a[...] = (12, 10, 9, 255)
        for r0 in range(4):
            a[r0 * 16:r0 * 16 + 2, :, :3] = (82, 66, 55)
            a[r0 * 16 + 2, :, :3] = (40, 30, 26)
            for q in range(8):
                cx, cy = q * 8 + 4, r0 * 16 + 11
                k = (q * 7 + r0 * 5) % 11
                if k in (3, 8):
                    continue
                d = np.hypot(X - cx, Y - cy)
                a[d < 3.7, :3] = (0, 0, 0)
                a[d < 3, :3] = PAPER[2 + k % 3]
                a[d < 1, :3] = (40, 30, 26)
        return a
    tex('shelf', pg, WOOD, shelf)
    # marble for the overlit; near white so it inverts to near black ink-lines
    veins = np.abs(np.sin((X + Y * .5) * .1 + n1 * 9)) < .06
    tex('marble', np.where(veins, .1, .3 + (n1 - .5) * .1), COLD)
    tex('white', .05 + (n2 > .93) * .25, COLD)
    tex('whiteblock', np.where((X % 32 < 1) | (Y % 32 < 1), .75, .05), COLD)
    # brass plates + gears for the Count
    bl = blocks(N, 2, 2, 18, off=False, lo=.4, hi=.6, wear=.3, joint=.0)

    def rivets(a):
        for x in (4, 28, 36, 60):
            for y in (4, 27, 36, 59):
                a[y:y + 2, x:x + 2, :3] = BRASS[5]
                a[y + 2, x:x + 3, :3] = (0, 0, 0)
        return a
    tex('brass', bl, BRASS, rivets)

    def gear(a):
        for cx, cy, r, t in ((20, 22, 17, 12), (50, 48, 13, 9)):
            d, an = np.hypot(X - cx, Y - cy), np.arctan2(Y - cy, X - cx)
            m = d < r + (np.sin(an * t) > 0) * 3
            a[dil(m), :3] = 0
            a[m, :3] = ramp_pick(BRASS, np.clip(.75 - (X - cx) / r * .3, 0, 1))[m]
            a[(d < r * .72) & (d > r * .55), :3] = (34, 22, 10)
            a[d < 2.5, :3] = 0
        return a
    tex('gears', np.full((N, N), .1), INKW, gear)
    # cistern: wet, black, very old
    tex('cistern', blocks(N, 8, 4, 19, lo=.2, hi=.42, wear=.4), SEA, lambda a: cracks(a, 7, 9))
    tex('cistern_floor', blocks(N, 4, 4, 20, lo=.15, hi=.38, wear=.35), SEA)
    # names scratched into every stone

    def names(a):
        r = np.random.default_rng(9)
        for row in range(3, 62, 8):
            x = 2
            while x < 60:
                w = int(r.integers(4, 9))
                for q in range(w):
                    y0 = row + int(r.integers(0, 4))
                    a[y0:y0 + 2, (x + q) % 64, :3] = (120, 128, 140)
                x += w + 4
        return a
    tex('names', blocks(N, 8, 4, 19, lo=.2, hi=.36, wear=.3), SEA, names)
    tex('ash', .28 + (n1 - .5) * .35 + (n2 > .9) * .3, STONE)
    tex('water', .1 + (np.abs(np.sin(Y * .35 + n1 * 7)) < .10) * .5 + n2 * .12, SEA)
    tex('rust', .4 + (n1 - .5) * .5 + (n2 - .5) * .3, RUST)
    tex('sand', .4 + (n1 - .5) * .2 + (np.abs(np.sin(Y * .4 + n1 * 4)) < .15) * .12, WOOD)
    # 50% dither tile: the street plan of Halftone
    ch = ((X // 32 + Y // 32) % 2)
    tex('halftone', np.where(ch == 1, .8, .06) + (n1 - .5) * .12, BONE and [(12, 12, 13), (37, 37, 38), (95, 95, 95), (170, 167, 162), (224, 220, 212), (250, 248, 240)])
    m = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]])
    tex('sigilfloor', np.where((X % 16 < 1) | (Y % 16 < 1), 0, .55 + m[Y // 16, X // 16] / 60), STONE)


# ── props: billboards ───────────────────────────────────────────────────────────────────────
def P(name, fig, **k):
    out(fig.image(), 'props', name + '.png')


def props():
    # hearth: a ring of sixteen stones, some lit; cold and burning
    def hearth():
        f = Fig(96, 96, 3)
        for q in range(9):
            a = math.pi * q / 8
            f.ell(48 + math.cos(a) * 28, 84 - math.sin(a) * 4, 6, 4, BONE, bright=-.1)
        f.limb((34, 82), (60, 76), 3, 2.4, WOOD)
        f.limb((62, 82), (38, 76), 3, 2.4, WOOD)
        for q in range(7):
            a = math.pi * q / 6
            f.ell(48 + math.cos(a) * 32, 86 + math.sin(a) * 5, 7, 5, BONE)
        return f
    P('hearth_cold', hearth())
    # (burning, it is drawn by draw_fire.py)

    def lamp(k):              # paper street lamp on a pole
        f = Fig(64, 144, 5)
        f.limb((32, 140), (32, 40), 2, 1.6, WOOD)
        f.limb((20, 42), (44, 38), 1.6, 1.4, WOOD)
        m = f.poly([(22, 44), (42, 44), (45, 58), (42, 74), (22, 74), (19, 58)], PAPER)
        f.ember(m, 32, 62 + math.sin(k * 1.6), 26)
        for y in (50, 58, 66):
            f.line([(20, y), (44, y)], (150, 40, 12), over=m)
        f.poly([(20, 44), (44, 44), (32, 36)], RUST)
        f.glow(32, 58, 30, .5)
        return f
    for k in range(4):
        out(lamp(k).image(), 'props', 'streetlamp', f'{k}.png')
    f = Fig(64, 144, 5)
    f.limb((32, 140), (32, 40), 2, 1.6, WOOD)
    f.limb((20, 42), (44, 38), 1.6, 1.4, WOOD)
    f.poly([(22, 44), (42, 44), (45, 58), (42, 74), (22, 74), (19, 58)], DARK)
    f.poly([(20, 44), (44, 44), (32, 36)], RUST)
    P('streetlamp_dead', f)

    def candle(k):
        f = Fig(48, 64, 6)
        for x, h in ((14, 18), (24, 30), (33, 12)):
            f.limb((x, 58), (x, 58 - h), 3, 2.6, BONE)
            m = f.mask(lambda d: d.polygon([(x - 2, 55 - h), (x + 2, 55 - h), (x + math.sin(k * 2 + x), 45 - h)], fill=1))
            f.ember(m, x, 55 - h, 10)
        f.ell(24, 59, 17, 3, BONE, bright=-.2)
        f.glow(24, 26, 24, .4)
        return f
    for k in range(4):
        out(candle(k).image(), 'props', 'candles', f'{k}.png')
    # a gloomer that never moved again: a sitter
    f = Fig(96, 96, 7)
    f.poly([(30, 90), (34, 54), (44, 38), (54, 38), (64, 54), (68, 90)], DARK, bright=.2)
    f.ell(49, 40, 11, 12, DARK, bright=.2)
    f.limb((36, 60), (44, 76), 4, 3, DARK, bright=.25)
    f.limb((62, 60), (54, 76), 4, 3, DARK, bright=.25)
    f.line([(44, 42), (47, 42)], (170, 167, 162))
    f.line([(51, 42), (54, 42)], (170, 167, 162))
    P('sitter', f)
    f.glow(49, 74, 20, .8, over=True)
    P('sitter_lit', f)
    # statue of a Keeper, faceless
    f = Fig(96, 160, 8)
    f.poly([(28, 154), (68, 154), (64, 140), (32, 140)], STONE)
    m = f.poly([(34, 140), (38, 70), (48, 58), (58, 70), (62, 140)], STONE, bright=.1)
    for x in (42, 48, 55):
        f.line([(48 + (x - 48) * .5, 76), (x, 138)], over=m)
    f.cracks(m, 5, 4)
    f.ell(48, 48, 10, 12, STONE, bright=.15)
    f.limb((40, 78), (47, 100), 4, 3, STONE)
    f.limb((56, 78), (49, 100), 4, 3, STONE)
    P('statue', f)
    # drying racks of maps
    f = Fig(128, 128, 9)
    f.limb((10, 122), (10, 20), 2, 2, WOOD)
    f.limb((118, 122), (118, 20), 2, 2, WOOD)
    f.limb((8, 22), (120, 22), 2, 2, WOOD)
    for x, h in ((20, 60), (50, 74), (82, 52)):
        m = f.poly([(x, 24), (x + 26, 24), (x + 24, 24 + h), (x + 12, 20 + h), (x + 1, 26 + h)], PAPER)
        for q in range(4):
            f.line([(x + 4, 34 + q * 10), (x + 22, 30 + q * 12)], (95, 95, 95), over=m)
    P('rack', f)
    # desk
    f = Fig(128, 96, 10)
    for x in (18, 108):
        f.limb((x, 92), (x, 50), 3, 3, WOOD)
    f.poly([(8, 50), (120, 50), (112, 40), (16, 40)], WOOD, bright=.2)
    f.poly([(36, 48), (90, 48), (86, 41), (42, 41)], PAPER)
    f.limb((96, 42), (104, 20), 1, .6, WOOD)
    f.poly([(100, 30), (108, 10), (106, 28)], BONE)
    f.ell(26, 39, 6, 5, INKW)
    P('desk', f)
    # reeds / dead weed for the shallows, dead vine tree of the cistern
    for v in range(2):
        f = Fig(96, 96, 11 + v)
        r = np.random.default_rng(v + 5)
        for q in range(14):
            x = 20 + q * 4 + r.uniform(-2, 2)
            h = r.uniform(30, 78)
            b = r.uniform(-9, 9)
            f.line([(x, 92), (x + b * .4, 92 - h * .6), (x + b, 92 - h)], K, 3)
            f.line([(x, 92), (x + b * .4, 92 - h * .6), (x + b, 92 - h)], BONE[int(r.integers(0, 4))], 1)
            if q % 3 == 0:
                f.ell(x + b, 92 - h, 1.6, 5, RUST)
        P(f'reeds{v}', f)
    # a boat
    out(Image.open(os.path.join(ROOT, 'ocean', 'boat.png')), 'props', 'boat.png')
    # paper lilies of the Overlit: umbrellas of light
    f = Fig(96, 144, 13)
    f.limb((48, 140), (48, 40), 1.8, 1.2, BONE)
    f.poly([(6, 46), (48, 16), (90, 46), (76, 42), (62, 47), (48, 42), (34, 47), (20, 42)], BONE)
    for x in (20, 34, 62, 76):
        f.line([(48, 17), (x, 43)])
    P('parasol', f)
    # hanging bell
    f = Fig(96, 112, 14)
    f.limb((48, 0), (48, 26), 2, 2, WOOD)
    m = f.poly([(34, 26), (62, 26), (68, 80), (76, 96), (20, 96), (28, 80)], BRASS)
    f.line([(30, 70), (66, 70)], (34, 22, 10), 2, over=m)
    f.cracks(m, 2, 3)
    f.ell(48, 100, 5, 6, BRASS)
    P('bell', f)
    # sarcophagus-ish lamp seat: one of the sixteen
    for lit in (0, 1):
        f = Fig(96, 128, 15)
        f.poly([(22, 122), (74, 122), (70, 84), (26, 84)], STONE)
        f.poly([(28, 84), (68, 84), (68, 24), (28, 24)], STONE, bright=.1)
        f.poly([(20, 26), (76, 26), (68, 14), (28, 14)], STONE, bright=.2)
        m = f.ell(48, 52, 14, 17, [K] * 6)
        if lit:
            f.ember(m, 48, 60, 22)
            f.glow(48, 54, 36, .5)
        P('seat_lit' if lit else 'seat', f)
    # item glint, grain pile, note
    for k in range(6):
        f = Fig(48, 48, 16)
        a = [1, .75, .5, .3, .5, .75][k]
        for q in range(4):
            d = math.radians(q * 90)
            f.line([(24, 24), (24 + math.cos(d) * 16 * a, 24 + math.sin(d) * 16 * a)], EMBER[3], 1)
            d += math.pi / 4
            f.line([(24, 24), (24 + math.cos(d) * 9 * a, 24 + math.sin(d) * 9 * a)], EMBER[2], 1)
        f.ell(24, 24, 3, 3, [EMBER[4]] * 6, ink=False)
        out(f.image(), 'props', 'glint', f'{k}.png')
    f = Fig(48, 48, 17)
    f.poly([(8, 40), (36, 44), (42, 34), (14, 30)], PAPER)
    for q in range(3):
        f.line([(16 + q, 33 + q * 3), (34 + q, 36 + q * 3)], (95, 95, 95))
    P('note', f)
    # effects
    for k in range(5):             # impact star
        f = Fig(64, 64, 19)
        r = np.random.default_rng(3)
        for q in range(9):
            a = q / 9 * math.tau + r.uniform(-.2, .2)
            r0, r1 = k * 5 + 1, 8 + k * 6 + r.uniform(0, 5)
            if k < 4 or q % 2:
                f.line([(32 + math.cos(a) * r0, 32 + math.sin(a) * r0), (32 + math.cos(a) * r1, 32 + math.sin(a) * r1)], (255, 255, 255) if k < 3 else (170, 167, 162), 3 - min(2, k // 2))
        out(f.image(), 'props', 'impact', f'{k}.png')
    for k in range(6):             # ink splash
        f = Fig(64, 64, 20)
        r = np.random.default_rng(8)
        for q in range(14):
            a, s = r.uniform(0, math.tau), r.uniform(.4, 1)
            d = (k + 1) * 4.4 * s
            f.ell(32 + math.cos(a) * d, 32 + math.sin(a) * d + k * k * .5, max(.6, 4.5 * s - k * .6), None, [(23, 0, 10), (42, 4, 16), (62, 12, 24), (62, 12, 24), (88, 24, 34), (88, 24, 34)], ink=False)
        out(f.image(), 'props', 'splash', f'{k}.png')
    for nm, c in (('orb_lit', (255, 255, 255)), ('orb_dark', (88, 24, 34)), ('orb_ember', (255, 190, 90))):
        for k in range(4):
            f = Fig(40, 40, 21)
            f.ell(20, 20, 9 + math.sin(k * 1.57), None, [(60, 8, 20), (88, 24, 34)] * 3 if 'dark' in nm else EMBER + [EMBER[4]] if 'ember' in nm else BONE)
            f.ell(18, 17, 3.5, None, [c] * 6, ink=False)
            for q in range(6):
                a = q * 1.05 + k * .4
                f.dot(20 + math.cos(a) * 15, 20 + math.sin(a) * 15, c)
            out(f.image(), 'props', nm, f'{k}.png')
    # quill projectile (seen head on)
    f = Fig(40, 40, 22)
    f.poly([(20, 4), (25, 18), (20, 36), (15, 18)], BONE)
    f.line([(20, 6), (20, 34)])
    P('quill', f)
    # ringed telegraph + ink disc decals (flat on the ground)
    for nm, c in (('ring_dark', (120, 20, 40)), ('ring_lit', (255, 255, 255)), ('ring_ember', (232, 112, 40))):
        f = Fig(128, 128, 1)
        for r0, w in ((62, 3), (54, 1)):
            f.ring(64, 64, r0, c, w)
        d = np.hypot(f.X - 64, f.Y - 64)
        m = (d < 54) & (bayer(128, 128) < .12 + d / 54 * .22)
        f.a[m] = (*c, 255)
        P(nm, f)
    f = Fig(128, 128, 1)
    f.ell(64, 64, 52, 52, [K, K, (6, 6, 8), (12, 12, 14), (14, 14, 16), (20, 20, 24)], ink=False)
    for q in range(12):
        a = q * .52
        f.ell(64 + math.cos(a) * 54, 64 + math.sin(a) * 54, 4 + q % 4 * 2, None, [K, K, (6, 6, 8), (12, 12, 14), (14, 14, 16), (20, 20, 24)], ink=False)
    P('inkdisc', f)
    f = Fig(64, 64, 1)
    d = np.hypot(f.X - 32, f.Y - 32) / 30
    f.a[(bayer(64, 64) < (1 - d) * 1.1)] = (0, 0, 0, 255)
    P('blob', f)
    # door leaves
    f = Fig(96, 160, 24)
    m = f.poly([(0, 0), (95, 0), (95, 159), (0, 159)], WOOD, ink=False)
    for x in range(0, 96, 16):
        f.line([(x, 0), (x, 159)], over=m)
    for y in (24, 80, 134):
        f.poly([(0, y), (95, y), (95, y + 8), (0, y + 8)], RUST)
    f.ring(48, 60, 16, K, 3)
    f.ell(48, 60, 9, 9, [K] * 6)
    P('door_wood', f)
    f = Fig(96, 160, 25)
    m = f.poly([(0, 0), (95, 0), (95, 159), (0, 159)], STONE, ink=False)
    f.line([(48, 0), (48, 159)], K, 2)
    f.cracks(m, 8, 2)
    for i in range(16):
        x, y = 24 + (i % 4) * 16, 44 + (i // 4) * 16
        f.ell(x, y, 5, 5, [K] * 6)
    P('door_sixteen', f)
    f = Fig(96, 160, 26)
    for x in range(6, 96, 14):
        f.limb((x, 0), (x, 158), 2.4, 2.4, SHADE)
    for y in (30, 90, 140):
        f.limb((0, y), (95, y), 2, 2, SHADE)
    P('grate', f)
    # mist / fog gate
    for k in range(4):
        f = Fig(96, 160, 27)
        n = noise(96, 160, 11, 80 + k)
        m = bayer(96, 160) < (n - .25) * .8
        f.a[m] = (194, 194, 194, 255)
        f.a[m & (n > .7)] = (255, 255, 255, 255)
        out(f.image(), 'props', 'veil', f'{k}.png')


def bow_icon():
    """The Doomstring, small: a bone bow and the one red line across it."""
    im = Image.new('RGBA', (32, 32), (0, 0, 0, 0))
    d = im.load()
    pts = [(8 + 15 * math.sin(math.pi * k / 60) ** .8, 3 + k * 26 / 60) for k in range(61)]
    for r, c in ((2.3, (0, 0, 0, 255)), (1.3, (226, 220, 206, 255))):
        for x, y in pts:
            for i in range(32):
                for j in range(32):
                    if math.hypot(i - x, j - y) <= r:
                        d[i, j] = c
    for j in range(4, 29):
        d[8, j] = (170, 24, 44, 255)
    for i in range(20, 25):
        for j in range(14, 19):
            d[i, j] = (120, 84, 40, 255)
    out(im.rotate(-40, Image.NEAREST), 'icons', 'doomstring.png')


# ── weapons as you hold them: drawn upright on a 160 px canvas, grip near the bottom ─────────
def weapons():
    def W(name, fn, w=112, h=192):
        f = Fig(w, h, 90)
        fn(f)
        out(f.image(), 'weapons', name + '.png')
        im = f.image()
        bb = im.getbbox()
        c = im.crop(bb)
        s = max(c.size) + 4
        ic = Image.new('RGBA', (s, s))
        ic.paste(c, ((s - c.width) // 2, (s - c.height) // 2))
        ic = ic.rotate(-40, Image.NEAREST)
        out(ic, 'icons', name + '.png')

    def wrap(f, x, y0, y1, r=4):
        f.limb((x, y0), (x, y1), r, r, RUST)
        for y in range(int(min(y0, y1)), int(max(y0, y1)), 5):
            f.line([(x - r, y), (x + r, y + 3)], (23, 0, 10))

    def crook(f):
        f.limb((52, 188), (54, 40), 3.4, 3, WOOD)
        pts = [(54 + math.cos(math.radians(180 + k * 26)) * 17 + 17, 34 + math.sin(math.radians(180 + k * 26)) * 17) for k in range(10)]
        for a, b in zip(pts, pts[1:]):
            f.limb(a, b, 4.4, 3.8, BONE)
        f.poly([(pts[-1][0] - 5, pts[-1][1] - 2), (pts[-1][0] + 7, pts[-1][1]), (pts[-1][0] - 12, pts[-1][1] + 11)], BONE)
        wrap(f, 53, 130, 176)
        f.limb((54, 46), (54, 60), 5, 5, BRASS)
        f.line([(60, 52), (70, 66)], (120, 116, 110))
        f.poly([(66, 66), (76, 66), (75, 78), (67, 78)], STONE)
        f.dot(71, 72, EMBER[3], 1)

    def trimmer(f):
        for s in (-1, 1):
            f.ell(56 + s * 11, 172, 9, 11, BRASS)
            f.a[f.mask(lambda d: d.ellipse([56 + s * 11 - 5, 165, 56 + s * 11 + 5, 179], fill=1))] = 0
            f.limb((56 + s * 7, 162), (56 - s * 2, 132), 3.4, 4, BRASS)
        for s in (-1, 1):
            f.poly([(56, 138), (56 + s * 10, 126), (56 + s * 13, 88), (56 + s * 4, 52), (56 + s * 1, 90)], BONE, bright=.1 if s < 0 else -.1)
        f.ell(56, 132, 5, 5, RUST)

    def clapper(f):
        f.limb((56, 190), (56, 70), 4, 4, WOOD)
        wrap(f, 56, 140, 182, 5)
        m = f.poly([(34, 14), (78, 14), (84, 62), (94, 80), (18, 80), (28, 62)], BRASS)
        f.line([(26, 64), (86, 64)], (34, 22, 10), 3, over=m)
        f.line([(32, 26), (80, 26)], (34, 22, 10), 2, over=m)
        f.ring(56, 45, 10, (34, 22, 10), 2)
        f.cracks(m, 4, 5, (34, 22, 10))
        f.poly([(48, 14), (64, 14), (62, 6), (50, 6)], BRASS)
        f.ell(56, 86, 8, 7, STONE)

    def needle(f):                       # the Cartographer's dividers, straightened
        f.limb((56, 186), (56, 150), 4, 4.6, BRASS)
        f.ell(56, 146, 10, 10, BRASS)
        f.ell(56, 146, 5, 5, [K] * 6)
        f.poly([(51, 140), (61, 140), (58, 60), (56, 6), (54, 60)], BONE)
        f.line([(56, 136), (56, 20)], (138, 138, 138))
        for y in range(60, 136, 8):
            f.line([(53, y), (56, y)], K)

    def halfmoon(f):                     # one edge lit, one edge not
        f.limb((56, 188), (56, 104), 3.6, 3.6, WOOD)
        wrap(f, 56, 132, 178)
        f.poly([(56, 108), (40, 96), (26, 66), (28, 30), (40, 10), (38, 40), (44, 70), (56, 88)], BONE)
        f.poly([(56, 108), (72, 96), (86, 66), (84, 30), (72, 10), (74, 40), (68, 70), (56, 88)], DARK, bright=.2)
        f.ell(56, 98, 7, 7, RUST)

    def corona(f):                       # a ring of light you throw
        cx, cy = 56, 80
        for k in range(16):
            a = k / 16 * math.tau
            r1 = 46 if k % 2 else 38
            f.poly([(cx + math.cos(a - .12) * 26, cy + math.sin(a - .12) * 26), (cx + math.cos(a) * r1, cy + math.sin(a) * r1), (cx + math.cos(a + .12) * 26, cy + math.sin(a + .12) * 26)], BONE)
        f.ell(cx, cy, 28, 28, BONE)
        f.a[f.mask(lambda d: d.ellipse([cx - 19, cy - 19, cx + 19, cy + 19], fill=1))] = 0
        f.ring(cx, cy, 20, K, 1)
        f.ring(cx, cy, 24, (232, 112, 40), 2)

    def minutes(f):                      # Seven Minutes: a clock hand taken off the sky
        f.limb((56, 190), (56, 142), 4, 4, WOOD)
        wrap(f, 56, 148, 184, 5)
        f.poly([(30, 144), (82, 144), (76, 136), (36, 136)], BRASS)
        m = f.poly([(43, 136), (69, 136), (72, 60), (56, 4), (40, 60)], BRASS, bright=.1)
        f.line([(56, 134), (56, 14)], K, 2)
        for k in range(7):
            f.ell(56, 126 - k * 14, 3.6, 3.6, [K] * 6, ink=False)
        f.cracks(m, 3, 6, (34, 22, 10))

    # (the Straightedge moves, so it has its own tool: draw_sword.py)
    for n, fn in (('crook', crook), ('trimmer', trimmer), ('clapper', clapper), ('needle', needle), ('halfmoon', halfmoon), ('corona', corona), ('minutes', minutes)):
        W(n, fn)


def icons():
    bow_icon()
    def I(name, fn):
        f = Fig(48, 48, 95)
        fn(f)
        out(f.image(), 'icons', name + '.png')

    def flask(f):
        f.poly([(16, 40), (32, 40), (36, 28), (30, 18), (18, 18), (12, 28)], STONE)
        f.ember(f.mask(lambda d: d.ellipse([16, 22, 32, 38], fill=1)), 24, 34, 13)
        f.poly([(20, 18), (28, 18), (27, 10), (21, 10)], RUST)
    I('ember', flask)

    def charm(shape, ramp):
        def g(f):
            f.line([(24, 2), (24, 14)], (120, 72, 56), 2)
            f.ell(24, 28, 13, 13, ramp)
            f.ell(24, 28, 9, 9, [K] * 6, ink=False)
            shape(f)
        return g
    W_ = (238, 232, 220)
    E_ = EMBER[3]
    sh = {
        'c_moth': lambda f: [f.poly([(24, 28), (24 + s * 7, 22), (24 + s * 6, 32)], PAPER, ink=False) for s in (-1, 1)],
        'c_bell': lambda f: f.poly([(21, 23), (27, 23), (30, 33), (18, 33)], BRASS, ink=False),
        'c_seven': lambda f: [f.dot(24 + math.cos(k * .9) * 6, 28 + math.sin(k * .9) * 6, E_) for k in range(7)],
        'c_thread': lambda f: f.line([(18, 24), (30, 27), (18, 31), (30, 34)], W_),
        'c_door': lambda f: f.poly([(20, 22), (28, 22), (28, 35), (20, 35)], STONE, ink=False),
        'c_tooth': lambda f: f.poly([(20, 22), (28, 22), (24, 35)], BONE, ink=False),
        'c_even': lambda f: (f.poly([(17, 22), (24, 22), (24, 34), (17, 34)], BONE, ink=False), f.poly([(24, 22), (31, 22), (31, 34), (24, 34)], DARK, ink=False)),
        'c_comb': lambda f: ([f.line([(18 + k * 3, 25), (18 + k * 3, 34)], W_) for k in range(5)], f.line([(17, 24), (31, 24)], W_, 2)),
        'c_quill': lambda f: f.line([(18, 35), (30, 21)], W_, 2),
        'c_sun': lambda f: (f.ring(24, 28, 5, E_, 2), [f.dot(24 + math.cos(k * .785) * 8, 28 + math.sin(k * .785) * 8, E_) for k in range(8)]),
        'c_zero': lambda f: f.ring(24, 28, 6, W_, 2),
        'c_remainder': lambda f: [f.dot(x, y, W_ if (x, y) != (20, 25) else E_, 1) for x, y in ((20, 25), (28, 25), (16, 32), (22, 32), (29, 32))],
    }
    for n, s in sh.items():
        I(n, charm(s, BRASS if n in ('c_sun', 'c_seven', 'c_even') else STONE))

    def clinker(f):
        f.poly([(10, 34), (18, 16), (32, 14), (40, 28), (30, 40), (16, 40)], SHADE)
        for x, y in ((20, 26), (28, 22), (30, 32)):
            f.dot(x, y, EMBER[2], 1)
    I('clinker', clinker)
    I('grain', lambda f: [f.dot(12 + x * 6, 12 + y * 6, W_ if (x * 5 + y * 3) % 4 else (95, 95, 95), 1) for x in range(5) for y in range(5)])
    I('lens', lambda f: (f.ell(24, 24, 16, 16, BRASS), f.ell(24, 24, 12, 12, BONE, bright=.2)))
    I('pupil', lambda f: (f.ell(24, 24, 16, 16, BRASS), f.ell(24, 24, 12, 12, DARK)))
    I('letter', lambda f: (f.poly([(6, 14), (42, 14), (42, 36), (6, 36)], PAPER), f.line([(6, 14), (24, 27), (42, 14)]), f.dot(24, 27, (120, 20, 40), 2)))
    I('key', lambda f: (f.ring(16, 24, 8, W_, 3), f.line([(23, 24), (42, 24)], W_, 3), f.line([(38, 24), (38, 32)], W_, 2), f.line([(32, 24), (32, 30)], W_, 2)))


if __name__ == '__main__':
    with Pool(4) as p:
        rs = [p.apply_async(f) for f in (textures, props, weapons, icons)]
        for r in rs:
            r.get()
    print('world art written')
