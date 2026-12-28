"""draw_cartographer.py  -  The Cartographer, after the first drawing ever made of him
(assets/cartographer_silhouette.png): tall, stooped, a wide hat, a long coat, thin legs, a cane.

    python tools/draw_cartographer.py

The cane is his pen.  He leans on the nib until he has to use it.

assets/cartographer                    40 frames of him waiting
assets/sheets/cartographer_fight       everything he does when he stops waiting
"""
import math
import os
import shutil
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from puppet import BASE, BONE, BRASS, DARK, K, P, ROOT, WINE, Fig, dil, frames_std, joints, mix, sheet   # noqa: E402

COAT = [(9, 9, 11), (17, 17, 19), (26, 25, 28), (37, 36, 39), (52, 50, 53), (74, 71, 73)]
RED = [(40, 4, 14), (66, 10, 24), (96, 18, 34), (128, 30, 46), (156, 48, 60), (180, 74, 80)]


def aim(a, L):
    return math.sin(math.radians(a)) * L, -math.cos(math.radians(a)) * L


def pen(f, h, a, L, s, below=.62):
    """Ebony, a brass collar, and a nib as long as a hand."""
    dx, dy = aim(a, 1)
    p = lambda d, o=0: (h[0] + dx * d - dy * o, h[1] + dy * d + dx * o)   # noqa: E731
    top, tip = -L * (1 - below), L * below
    f.limb(p(top), p(tip - 17 * s), 1.5 * s, 1.5 * s, DARK, bright=.35)
    f.ell(*p(top - 1), 2.6 * s, 2.6 * s, BRASS)
    f.limb(p(tip - 20 * s), p(tip - 15 * s), 2.1 * s, 2.1 * s, BRASS)
    f.poly([p(tip - 15 * s, -2.8 * s), p(tip - 15 * s, 2.8 * s), p(tip - 8 * s, 2.6 * s), p(tip), p(tip - 8 * s, -2.6 * s)], BRASS, bright=.15)
    f.line([p(tip - 10 * s), p(tip - 1)], K)


def ribbon(f, pts, r0, r1, ramp):
    for i, (a, b) in enumerate(zip(pts, pts[1:])):
        k = i / (len(pts) - 1)
        f.limb(a, b, r0 + (r1 - r0) * k, r0 + (r1 - r0) * (k + 1 / len(pts)), ramp, ink=False)


def figure(S):
    w, h, s = S['w'], S['h'], S['s']

    def draw(ps, back, k):
        f = Fig(w, h, 43)
        J = joints(w, h, ps, S)
        t = ps.get('t', 0) * math.tau                               # where the wind is
        blow = ps.get('blow', 1.0)
        cx, cy = J['chest']
        hx, hy = J['head']
        hipx, hipy = J['hip']
        feet = J['feet']
        kneel = ps['kneel']
        wave = lambda q, n=2, o=0.0: math.sin(t * n - q * 3.2 + o) * blow + ps['sway'] * .8   # noqa: E731
        hem = min(hipy + 31 * s, feet - (4 if kneel > .5 else 17) * s)

        smear = ps.get('smear')
        if smear and ps['fore'] <= .5:
            f.smear(cx, cy + 14 * s, 44 * s, 88 * s, 200, -10) if smear == 'side' else f.smear(cx - 6, cy + 4, 42 * s, 88 * s, -110, 70)
        front = not back and ps['fore'] > .5 or not back
        if not front:
            pen(f, J['hR'], ps['wep'], S['pen'] * ps['wlen'], s, ps.get('below', .74))
        # the tails of the coat, behind the legs
        for sg, n in ((-1, 0), (1, 1.4)):
            q = [(hipx + sg * 1 * s, hipy), (hipx + sg * 10 * s, hipy + 2 * s)]
            q += [(hipx + sg * (13 + 1.5 * wave(1, 2, n)) * s + 3 * wave(1, 2, n) * s, hem + 7 * s), (hipx + sg * 8 * s + 4 * wave(1.3, 2, n) * s, hem + 2 * s), (hipx + sg * 4 * s + 4 * wave(1.2, 2, n) * s, hem + 9 * s)]
            f.poly(q, COAT, bright=-.4)
        # thin legs, long shoes
        for sd in 'RL':
            if kneel < .5:
                f.limb(J['p' + sd], J['k' + sd], 3.0 * s, 2.4 * s, DARK, bright=.1)
                f.limb(J['k' + sd], (J['f' + sd][0], J['f' + sd][1] - 2 * s), 2.3 * s, 1.7 * s, DARK, bright=.1)
            fx, fy = J['f' + sd]
            sg = -1 if sd == 'R' else 1
            f.poly([(fx - 2.5 * s, fy - 3 * s), (fx + 2.5 * s, fy - 3 * s), (fx + sg * 3 * s + 3 * s, fy + 1), (fx + sg * 3 * s - 3 * s, fy + 1)], DARK, bright=.3)
        # the far arm goes under the coat's shoulder
        arms = lambda sd: (f.limb(J['s' + sd], J['e' + sd], 4.2 * s, 3.4 * s, COAT, bright=-.02), f.limb(J['e' + sd], J['h' + sd], 3.6 * s, 3.0 * s, COAT, bright=.06),   # noqa: E731
                           f.limb(((J['e' + sd][0] + J['h' + sd][0] * 3) / 4, (J['e' + sd][1] + J['h' + sd][1] * 3) / 4), J['h' + sd], 3.6 * s, 3.8 * s, COAT, bright=.22))
        # the coat: a stoop at the shoulders, narrow, torn at the hem
        n = 9
        L = [(cx - 5 * s, cy - 7 * s), (cx - 12 * s, cy - 2 * s), (cx - 13 * s, cy + 10 * s), (hipx - 9 * s, hipy - 6 * s)]
        R = [(hipx + 9 * s, hipy - 6 * s), (cx + 13 * s, cy + 10 * s), (cx + 12.5 * s, cy - 2 * s), (cx + 5 * s, cy - 8 * s)]
        low = []
        for i in range(n + 1):
            q = i / n
            x = hipx + (-14 + 28 * q) * s + (2.6 * wave(1, 2, q * 2) + 1.6 * wave(1, 3, q * 4)) * s
            low.append((x, hem - (0 if i % 2 else (3 + 2 * math.sin(i * 7.3)) * s)))
        body = f.poly(L + low + R, COAT)
        inner = body & ~dil(~body)
        # its folds
        for i, q in enumerate((.18, .36, .64, .82)):
            x = -14 + 28 * q
            f.line([(hipx + x * .72 * s, hipy + 1 * s), (hipx + x * .86 * s + 1.2 * wave(.6, 2, q * 2) * s, (hipy + hem) / 2), (hipx + x * s + 2.6 * wave(1, 2, q * 2) * s, hem - 3 * s)], COAT[0] if i % 2 else COAT[1], over=inner)
        if not back:
            f.line([(cx, cy - 4 * s), (hipx + .5 * s, hipy), (hipx + 2.6 * wave(1, 2, 1) * s, hem - 2 * s)], K, over=inner)
            for sg in (-1, 1):                                       # lapels
                f.poly([(cx + sg * 1 * s, cy + 13 * s), (cx + sg * 8 * s, cy + 1 * s), (cx + sg * 6 * s, cy - 5 * s), (cx + sg * 1 * s, cy + 2 * s)], COAT, bright=.16)
            for i in range(3):
                f.dot(cx + (hipx - cx) * i / 4 + 3 * s, cy + (17 + i * 8) * s, BRASS[4])
            f.line([(hipx - 10 * s, hipy - 5 * s), (hipx + 10 * s, hipy - 5 * s)], K, over=inner)
            # what is left of his instruments, on the belt
            x, y = hipx + 7 * s, hipy - 4 * s
            o = 1.2 * wave(.5) * s
            f.line([(x, y), (x - 2 * s + o, y + 11 * s)], BRASS[4])
            f.line([(x, y), (x + 2.6 * s + o, y + 11 * s)], BRASS[3])
        else:
            f.line([(cx, cy), (hipx, hipy), (hipx + 2.6 * wave(1, 2, 1) * s, hem - 3 * s)], COAT[0], over=inner)
        arms('L')
        f.ell(*J['hL'], 3.0 * s, 3.2 * s, BONE)
        for o in (-1, 1):
            f.line([(J['hL'][0] + o * s, J['hL'][1] + 1 * s), (J['hL'][0] + o * 1.3 * s, J['hL'][1] + 5 * s)], BONE[4])
        # neck, collar, head
        f.poly([(cx - 5 * s, cy - 3 * s), (cx + 5 * s, cy - 3 * s), (hx + 4 * s, hy + 6 * s), (hx - 4 * s, hy + 6 * s)], [K] * 6)
        f.ell(hx, hy + .5 * s, 5.6 * s, 7.8 * s, [K, K, (14, 14, 15), (20, 20, 21), (28, 28, 29), (38, 38, 39)])
        for sg in (-1, 1):
            f.poly([(cx + sg * 1 * s, cy - 1 * s), (cx + sg * 9 * s, cy - 3 * s), (hx + sg * 8.4 * s, hy + 3 * s), (hx + sg * 4.4 * s, hy + 7 * s)], COAT, bright=.12 if sg < 0 else -.05)
        # the scarf: the only colour he owns
        f.limb((cx - 6 * s, cy - 4 * s), (cx + 6 * s, cy - 3 * s), 2.6 * s, 2.6 * s, RED)
        pts = [(cx + 5 * s, cy - 3 * s)]
        for i in range(1, 9):
            q = i / 8
            pts.append((cx + (5 + 27 * q * (.35 + .65 * min(1, blow))) * s, cy + (-3 + 13 * q * q + 4.6 * q * wave(q * 1.5, 3)) * s + (1 - min(1, blow)) * 14 * q * s))
        ribbon(f, pts, 2.6 * s, 1.5 * s, RED)
        for o in (-1, 1):
            f.line([pts[-1], (pts[-1][0] + 3.5 * s, pts[-1][1] + (o * 1.8 + wave(2, 3)) * s)], RED[3])
        if not back:
            if ps.get('blink'):
                pass
            else:
                gx = ps.get('look', 0) * s
                for sg in (-1, 1):
                    x, y = hx + sg * 2.5 * s + gx, hy - .3 * s
                    f.line([(x - 1.1 * s, y), (x + 1.1 * s, y)], (255, 255, 255))
                    if ps['mouth'] > .5:
                        f.dot(x, y + 1, (255, 255, 255))
        # the hat: a brim you could shelter under
        tl = ps['head'] * .012 + ps.get('tilt', 0)
        rot = lambda x, y: (hx + (x * math.cos(tl) - y * math.sin(tl)) * s, hy - 6 * s + (x * math.sin(tl) + y * math.cos(tl)) * s)   # noqa: E731
        f.poly([rot(*q) for q in ((-8, 0), (-7, -9), (-5, -15), (-2, -17), (3, -16), (6, -14), (7.4, -8), (8, 0))], COAT, bright=.02)
        f.line([rot(-3, -15), rot(1, -12), rot(4, -14)], COAT[0])
        f.poly([rot(*q) for q in ((-8, -1), (-7.7, -5), (7.7, -5), (8, -1))], RED, ink=False, bright=-.1)
        f.poly([rot(*q) for q in ((-23, 2.6), (-20, -.4), (-9, -2), (9, -2), (20, -.6), (24, 2), (18, 3), (0, 1.6), (-17, 3.4))], COAT, bright=.10)
        # the arm with the pen in it
        if front:
            if smear and ps['fore'] > .5:
                f.smear(cx, cy + 14 * s, 44 * s, 88 * s, 200, -10) if smear == 'side' else f.smear(cx - 6, cy + 4, 42 * s, 88 * s, -110, 70)
            pen(f, J['hR'], ps['wep'], S['pen'] * ps['wlen'], s, ps.get('below', .74))
        arms('R')
        f.ell(*J['hR'], 3.2 * s, 3.4 * s, BONE)
        for o in (-1.2, .8):
            f.line([(J['hR'][0] - 2.4 * s, J['hR'][1] + o * s), (J['hR'][0] + 1 * s, J['hR'][1] + o * s)], BONE[1])
        # the light of the corona along one side of him, as in the first drawing
        m = f.a[..., 3] > 0
        dark = m & (f.a[..., :3].max(-1) < 30)
        edge = dark & ~np.roll(m, 1, 1) | dark & ~np.roll(m, 1, 0) & (f.X < hx + 6 * s)
        keep = np.sin(f.X * 1.7 + f.Y * .9) + np.sin(f.Y * .37) > -1.15
        f.a[edge & keep] = (104, 100, 98, 255)
        return f
    return draw


FIGHT = dict(w=256, h=212, s=1.12, leg=64, torso=37, sh=12.5, arm=23, head=12, neck=5, stance=6, hipw=4.5, pen=104)
WAIT = dict(w=144, h=144, s=.86, base=4, leg=51, torso=29, sh=10.6, arm=16.5, head=10, neck=4, stance=5, hipw=3.6, pen=74)


def waiting():
    """Four seconds of a man who is good at it."""
    n, out = 40, []
    for k in range(n):
        q = k / n
        br = math.sin(q * math.tau)
        tap = max(0.0, math.sin(clip((q - .70) / .14) * math.pi))           # he lifts the cane, and puts it back
        look = clip((q - .22) / .05) - clip((q - .52) / .05)                # he looks out over the water
        out.append(dict(BASE, t=q, lean=-1.0, head=2 + look * 1.6, hy=br * .8, crouch=-br * .25, aR=(26 + br, 40 - tap * 5), aL=(8 + br * 1.5, 5 + br * 2),
                        wep=181 - tap * 2, below=.725 - tap * .04, blink=k in (9, 10, 33), look=look * 1.5, tilt=look * .03, blow=.8 + .2 * math.sin(q * math.tau + 1)))
    return out


def clip(v):
    return max(0.0, min(1.0, v))


def fighting():
    A = frames_std(('over', 'side', 'thr'), True)
    cane = dict(BASE, aR=(26, 34), wep=184, below=.60, blow=1.0)
    idle = [dict(cane, t=k / 8, hy=math.sin(k / 8 * math.tau) * 1.1, sway=0, blink=k == 6) for k in range(8)]
    walk = []
    for k in range(8):
        a = k / 8 * math.tau
        s, c = math.sin(a), math.cos(a)
        walk.append(dict(cane, t=k / 8, lR=(s * 7, -max(0, c) * 5), lL=(-s * 7, -max(0, -c) * 5), hy=abs(s) * 2, lean=s * 1.5, sway=s * 1.2,
                         aR=(26 + s * 7, 34 + s * 8), aL=(12 - s * 14, 16 - s * 12), wep=184 - s * 12, blow=1.4))
    A['idle'], A['walk'], A['bidle'], A['bwalk'] = (idle, 7, True, False), (walk, 11, True, False), (idle, 7, True, True), (walk, 11, True, True)
    for name, (poses, fps, loop, bk) in list(A.items()):
        if name not in ('idle', 'walk', 'bidle', 'bwalk'):
            A[name] = ([dict(q, t=i / max(1, len(poses)), blow=1.6) for i, q in enumerate(poses)], fps, loop, bk)
    k = P['kneel']                                                        # he sits down at the end, leaning on it
    A['kneel'] = ([dict(mix(BASE, k, .6), t=.3, wep=180, below=.55), dict(k, t=.6, wep=178, below=.5, aR=(30, 20), blow=.5)], 6, False, False)
    return A


if __name__ == '__main__':
    d = os.path.join(ROOT, 'cartographer')
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    fn = figure(WAIT)
    for i, q in enumerate(waiting()):
        fn(q, False, i).image().save(os.path.join(d, f'{i:02d}.png'))
    print(sheet('cartographer_fight', figure(FIGHT), fighting(), 256, 212, 6))
