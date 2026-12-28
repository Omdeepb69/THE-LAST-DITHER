"""
puppet.py  -  A little figure-drawing engine in the hand of the Stage 1 sprites.

Bone-white bodies lit from the left, a grey band down the right side, black ink outlines, flat
tone steps that dither only where they meet.  Figures are posed by joint angles, so one character
description gives idle / walk / wind-up / strike / stagger frames for free.
"""
import json
import math
import os

import numpy as np
from PIL import Image, ImageDraw

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'assets')
K = (0, 0, 0)
BONE = [(95, 95, 95), (138, 138, 138), (170, 167, 162), (194, 194, 194), (224, 220, 212), (255, 255, 255)]
STONE = [(37, 37, 37), (65, 65, 65), (95, 95, 95), (138, 138, 138), (170, 167, 162), (194, 194, 194)]
DARK = [(6, 6, 7), (12, 12, 13), (16, 16, 17), (25, 25, 26), (37, 37, 38), (52, 52, 54)]
SHADE = [(20, 20, 21), (30, 30, 31), (42, 42, 43), (56, 56, 57), (70, 69, 68), (92, 90, 88)]
WINE = [(14, 0, 6), (23, 0, 10), (42, 4, 16), (62, 12, 24), (88, 24, 34), (120, 44, 48)]
RUST = [(23, 0, 10), (40, 18, 18), (62, 32, 28), (84, 48, 40), (120, 72, 56), (150, 100, 78)]
WOOD = [(24, 18, 15), (40, 30, 26), (58, 45, 38), (82, 66, 55), (112, 94, 80), (150, 130, 112)]
BRASS = [(34, 22, 10), (62, 40, 18), (98, 66, 28), (140, 98, 44), (186, 140, 70), (232, 196, 120)]
EMBER = [(70, 10, 6), (150, 40, 12), (232, 112, 40), (255, 190, 90), (255, 238, 190)]
PAPER = [(110, 106, 98), (150, 145, 134), (186, 180, 166), (212, 206, 192), (232, 227, 214), (250, 247, 238)]
SEA = [(3, 5, 9), (9, 13, 20), (22, 28, 38), (52, 60, 74), (88, 96, 110), (120, 128, 140)]
_B = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], np.float32)


def bayer(w, h):
    return (np.tile(_B, (h // 4 + 1, w // 4 + 1))[:h, :w] + .5) / 16


_noise = {}


def noise(w, h, cell=6.0, seed=0):
    k = (w, h, cell, seed)
    if k not in _noise:
        r = np.random.default_rng(seed)
        gw, gh = int(w / cell) + 3, int(h / cell) + 3
        g = r.random((gh, gw))
        x, y = np.arange(w) / cell, np.arange(h) / cell
        x0, y0 = x.astype(int), y.astype(int)
        fx, fy = x - x0, y - y0
        fx, fy = fx * fx * (3 - 2 * fx), (fy * fy * (3 - 2 * fy))[:, None]
        a, b = g[y0][:, x0], g[y0][:, x0 + 1]
        c, d = g[y0 + 1][:, x0], g[y0 + 1][:, x0 + 1]
        _noise[k] = (a + (b - a) * fx) * (1 - fy) + (c + (d - c) * fx) * fy
    return _noise[k]


def ramp_pick(ramp, v, band=.18):
    """v (h,w) in 0..1 -> (h,w,3): flat steps, ordered dither only where two steps meet."""
    h, w = v.shape
    R = np.array(ramp, np.uint8)
    f = np.clip(v, 0, .9999) * (len(ramp) - 1)
    i = f.astype(int)
    fr = f - i
    up = np.where(fr > .5 + band, True, np.where(fr > .5 - band, (fr - (.5 - band)) / (2 * band) > bayer(w, h), False))
    return R[np.minimum(i + up, len(ramp) - 1)]


def dil(m):
    o = m.copy()
    o[1:] |= m[:-1]
    o[:-1] |= m[1:]
    o[:, 1:] |= m[:, :-1]
    o[:, :-1] |= m[:, 1:]
    return o


class Fig:
    """A drawing surface with inked, shaded shapes."""

    def __init__(self, w=128, h=128, seed=0):
        self.w, self.h, self.seed = w, h, seed
        self.a = np.zeros((h, w, 4), np.uint8)
        self.X, self.Y = np.meshgrid(np.arange(w), np.arange(h))
        self.split = None                 # (x, ramp_right): everything right of x uses another ramp

    def mask(self, fn):
        m = Image.new('1', (self.w, self.h), 0)
        fn(ImageDraw.Draw(m))
        return np.array(m)

    def paint(self, m, ramp=BONE, bright=0.0, grain=.16, ink=True, flat=False, vgrad=.12, light=None):
        if not m.any():
            return m
        if ink:
            o = dil(m) & ~m
            self.a[o] = (0, 0, 0, 255)
        ys, xs = np.where(m)
        rows = m.any(1)
        x0 = np.where(rows, m.argmax(1), 0)[:, None]
        x1 = np.where(rows, self.w - 1 - m[:, ::-1].argmax(1), 1)[:, None]
        p = (self.X - x0) / np.maximum(1, x1 - x0)
        v = np.full((self.h, self.w), .8) if flat else .92 - np.maximum(0, p - .55) * 1.6
        v = v + bright + (noise(self.w, self.h, 6.0, self.seed) - .5) * grain * 2 - (self.Y / self.h) * vgrad
        if light is not None:
            v = v + light
        c = ramp_pick(ramp, v)
        if self.split:
            c2 = ramp_pick(self.split[1], v)
            c = np.where((self.X >= self.split[0])[..., None], c2, c)
        self.a[m, :3] = c[m]
        self.a[m, 3] = 255
        return m

    def poly(self, pts, ramp=BONE, **k):
        return self.paint(self.mask(lambda d: d.polygon([tuple(p) for p in pts], fill=1)), ramp, **k)

    def ell(self, x, y, rx, ry=None, ramp=BONE, **k):
        ry = rx if ry is None else ry
        return self.paint(self.mask(lambda d: d.ellipse([x - rx, y - ry, x + rx, y + ry], fill=1)), ramp, **k)

    def limb(self, p, q, r0, r1, ramp=BONE, **k):
        a = math.atan2(q[1] - p[1], q[0] - p[0]) + math.pi / 2
        c, s = math.cos(a), math.sin(a)

        def f(d):
            d.polygon([(p[0] + c * r0, p[1] + s * r0), (q[0] + c * r1, q[1] + s * r1), (q[0] - c * r1, q[1] - s * r1), (p[0] - c * r0, p[1] - s * r0)], fill=1)
            d.ellipse([p[0] - r0, p[1] - r0, p[0] + r0, p[1] + r0], fill=1)
            d.ellipse([q[0] - r1, q[1] - r1, q[0] + r1, q[1] + r1], fill=1)
        return self.paint(self.mask(f), ramp, **k)

    def line(self, pts, col=K, width=1, over=None):
        m = self.mask(lambda d: d.line([tuple(p) for p in pts], fill=1, width=width))
        if over is not None:
            m &= over
        self.a[m, :3] = col
        self.a[m, 3] = 255
        return m

    def dot(self, x, y, col, r=0):
        x, y = int(round(x)), int(round(y))
        self.a[max(0, y - r):y + r + 1, max(0, x - r):x + r + 1] = (*col, 255)

    def ring(self, x, y, r, col, width=1):
        m = self.mask(lambda d: d.ellipse([x - r, y - r, x + r, y + r], outline=1, width=width))
        self.a[m] = (*col, 255)

    def glow(self, x, y, r, strength=.5, ramp=EMBER, over=False):
        d = np.hypot(self.X - x, self.Y - y) / r
        m = (bayer(self.w, self.h) < (1 - d) * strength) & (d < 1)
        if not over:
            m &= self.a[..., 3] == 0
        self.a[m, :3] = np.where((d < .45)[..., None], ramp[1], ramp[0])[m]
        self.a[m, 3] = 255

    def ember(self, m, cx, cy, r):
        """Fill a mask with fire light, hottest at (cx,cy)."""
        d = np.hypot(self.X - cx, self.Y - cy) / r
        c = ramp_pick(EMBER, 1 - d * .8, .3)
        self.a[m, :3] = c[m]
        self.a[m, 3] = 255

    def cracks(self, m, n, seed, col=K, length=14):
        r = np.random.default_rng(seed)
        ys, xs = np.where(m)
        if not len(xs):
            return
        for _ in range(n):
            k = r.integers(len(xs))
            x, y = int(xs[k]), int(ys[k])
            for _ in range(r.integers(4, length)):
                if not (0 <= x < self.w and 0 <= y < self.h) or not m[y, x]:
                    break
                self.a[y, x, :3] = col
                y += 1
                x += int(r.integers(-1, 2))

    def smear(self, cx, cy, r0, r1, a0, a1, cols=((255, 255, 255), (194, 194, 194), (120, 116, 110))):
        """The white crescent a fast blade leaves behind."""
        ang = np.degrees(np.arctan2(self.Y - cy, self.X - cx))
        lo, hi = min(a0, a1), max(a0, a1)
        t = ((ang - lo) % 360) / max(1, hi - lo)
        d = np.hypot(self.X - cx, self.Y - cy)
        k = t if a1 > a0 else 1 - t
        inner = r1 - (r1 - r0) * np.clip(k, 0, 1)
        m = (t <= 1) & (d < r1) & (d > inner) & (bayer(self.w, self.h) < .25 + k)
        e = (d - inner) / np.maximum(1, r1 - inner)
        for th, c in ((0, cols[2]), (.35, cols[1]), (.6, cols[0])):
            self.a[m & (e >= th)] = (*c, 255)

    def image(self):
        return Image.fromarray(self.a, 'RGBA')


# ── poses ───────────────────────────────────────────────────────────────────────────────────
# arms: (upper, lower) degrees from straight down, positive = outward.  R is the weapon arm
# (screen left).  wep: weapon angle in degrees from straight up, positive = toward screen right.
BASE = dict(lean=0, crouch=0, head=0, hy=0, aR=(18, 30), aL=(16, 24), wep=-8, wlen=1.0, lR=(0, 0), lL=(0, 0), sway=0, mouth=0, kneel=0, fore=0)
P = dict(
    idle=BASE,
    over_w=dict(BASE, crouch=-2, lean=-3, aR=(165, 175), aL=(150, 200), wep=-35, head=-3, wlen=1.0, hy=-2),
    over_h=dict(BASE, crouch=9, lean=4, aR=(38, -20), aL=(30, -45), wep=172, wlen=1.25, head=3, hy=5, lR=(-5, 0), lL=(6, 2), fore=1),
    side_w=dict(BASE, crouch=4, lean=-6, aR=(95, 120), aL=(40, -60), wep=-75, head=-3),
    side_h=dict(BASE, crouch=6, lean=7, aR=(-35, -80), aL=(70, 60), wep=98, wlen=1.15, head=3, lR=(-7, 0), lL=(7, 0)),
    thr_w=dict(BASE, crouch=6, lean=-5, aR=(70, 20), aL=(50, -80), wep=-20, wlen=.8, head=-1),
    thr_h=dict(BASE, crouch=9, lean=3, aR=(10, -50), aL=(75, 95), wep=150, wlen=.7, head=1, fore=2, lR=(-4, 3), lL=(8, -1)),
    cast=dict(BASE, crouch=-2, aR=(120, 150), aL=(120, 150), wep=-10, head=-2, mouth=1, hy=-2),
    guard=dict(BASE, crouch=6, aR=(35, -40), aL=(35, -70), wep=35, head=2),
    stag=dict(BASE, crouch=6, lean=9, aR=(70, 40), aL=(80, 70), wep=-60, head=8, hy=2, mouth=1),
    kneel=dict(BASE, crouch=26, kneel=1, lean=2, aR=(25, 10), aL=(25, -20), wep=12, head=5, hy=5),
)


def mix(a, b, t):
    o = {}
    for k in a:
        x, y = a[k], b[k]
        o[k] = tuple(p + (q - p) * t for p, q in zip(x, y)) if isinstance(x, tuple) else x + (y - x) * t
    return o


def frames_std(attacks=('over', 'side', 'thr'), back=True):
    """name -> (list of poses, fps, loop, is_back)"""
    A = {}
    idle = [dict(BASE, hy=[0, 1, 1, 0][k], crouch=[0, 0, 1, 1][k], wep=BASE['wep'] + [0, 1, 2, 1][k], sway=[0, 1, 0, -1][k]) for k in range(4)]
    walk = []
    for k in range(6):
        t = k / 6 * math.tau
        s, c = math.sin(t), math.cos(t)
        walk.append(dict(BASE, lR=(s * 7, -max(0, c) * 5), lL=(-s * 7, -max(0, -c) * 5), hy=abs(s) * 2, lean=s * 2, sway=s * 2,
                         aR=(18 + s * 10, 30 + s * 10), aL=(16 - s * 12, 24 - s * 10), wep=-8 + s * 6))
    A['idle'], A['walk'] = (idle, 5, True, False), (walk, 9, True, False)
    if back:
        A['bidle'], A['bwalk'] = (idle, 5, True, True), (walk, 9, True, True)
    for n, a in enumerate(attacks):
        w, h = P[a + '_w'], P[a + '_h']
        A[f'wind{n + 1}'] = ([mix(BASE, w, .55), mix(BASE, w, 1.0), dict(w, crouch=w['crouch'] + 1, head=w['head'] - 1)], 0, False, False)
        A[f'hit{n + 1}'] = ([dict(mix(w, h, .55), smear=a), dict(h, smear=a), h, mix(h, BASE, .45)], 0, False, False)
    A['cast'] = ([mix(BASE, P['cast'], .5), P['cast'], dict(P['cast'], hy=-3)], 6, False, False)
    A['guard'] = ([P['guard']], 0, False, False)
    A['stag'] = ([mix(BASE, P['stag'], .7), P['stag']], 8, False, False)
    A['kneel'] = ([mix(BASE, P['kneel'], .6), P['kneel']], 6, False, False)
    return A


def joints(w, h, ps, S):
    """Skeleton for a front-facing figure.  S: style with proportions in pixels."""
    cx, feet = w / 2, h - S.get('base', 6)
    leg, torso, sh, arm = S['leg'], S['torso'], S['sh'], S['arm']
    cr = ps['crouch']
    hip = (cx + ps['lean'] * .3, feet - leg + cr)
    chest = (cx + ps['lean'], hip[1] - torso + ps['hy'] + cr * .25)
    neck = (chest[0] + ps['head'] * .3, chest[1] - S.get('neck', 4))
    head = (neck[0] + ps['head'] * .8, neck[1] - S['head'] + abs(ps['head']) * .3)
    J = dict(cx=cx, feet=feet, hip=hip, chest=chest, neck=neck, head=head)
    for side, sg in (('R', -1), ('L', 1)):
        s = (chest[0] + sg * sh, chest[1] + 2)
        u, l = ps['a' + side]
        e = (s[0] + sg * math.sin(math.radians(u)) * arm, s[1] + math.cos(math.radians(u)) * arm)
        hd = (e[0] + sg * math.sin(math.radians(l)) * arm, e[1] + math.cos(math.radians(l)) * arm)
        J['s' + side], J['e' + side], J['h' + side] = s, e, hd
        dx, dy = ps['l' + side]
        k = ps['kneel']
        f = (cx + sg * (S.get('stance', 7) + k * 5) + dx, feet + dy)
        kn = ((hip[0] + sg * S.get('hipw', 5) + f[0]) / 2 + sg * (cr * .35), (hip[1] + f[1]) / 2 - cr * .1)
        J['p' + side], J['k' + side], J['f' + side] = (hip[0] + sg * S.get('hipw', 5), hip[1]), kn, f
    return J


def sheet(name, draw, anims, w=128, h=128, base=6, cols=None):
    """draw(pose, back, index) -> Fig.  Packs everything into one strip + json."""
    ims, meta = [], {}
    n = 0
    for an, (poses, fps, loop, back) in anims.items():
        meta[an] = (n, len(poses), fps, loop)
        for k, ps in enumerate(poses):
            ims.append(draw(ps, back, k).image())
            n += 1
    cols = cols or max(1, min(len(ims), 4096 // w))
    rows = (len(ims) + cols - 1) // cols
    st = Image.new('RGBA', (cols * w, rows * h))
    for i, im in enumerate(ims):
        st.paste(im, ((i % cols) * w, (i // cols) * h))
    d = os.path.join(ROOT, 'sheets')
    os.makedirs(d, exist_ok=True)
    st.save(os.path.join(d, name + '.png'))
    json.dump(dict(fw=w, fh=h, base=base, cols=cols, anims=meta), open(os.path.join(d, name + '.json'), 'w'))
    return name, len(ims)
