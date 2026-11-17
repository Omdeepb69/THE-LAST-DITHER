"""
draw_stage1_sprites.py  -  Procedural pixel art for Stage 1 ("The Valley").

Every pixel is placed by code (Pillow only), so the art is reproducible and easy to tweak:
change a palette entry or a seed and re-run.

    python tools/draw_stage1_sprites.py            # writes into assets/
    python tools/draw_stage1_sprites.py --sheet x.png   # also writes a contact sheet

Conventions follow the existing assets: billboard sprites are 144x144 with transparency,
tiling textures are small opaque squares, animation frames are numbered PNGs in a folder.
"""
import math
import os
import random
import sys

from PIL import Image

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'assets')

# ── Palette (pulled from the existing sprites + ember for fire) ──────────────────────────────
K    = (0, 0, 0)
D1   = (16, 16, 16)
D2   = (25, 25, 25)
D3   = (37, 37, 37)
G1   = (52, 52, 52)
G2   = (65, 65, 65)
G3   = (95, 95, 95)
G4   = (138, 138, 138)
L1   = (194, 194, 194)
W    = (255, 255, 255)
WINE = (23, 0, 10)
BLOOD = (52, 31, 31)
MOSS1 = (18, 26, 16)
MOSS2 = (30, 42, 26)
WOOD0 = (24, 18, 15)
WOOD1 = (40, 30, 26)
WOOD2 = (58, 45, 38)
WOOD3 = (82, 66, 55)
EMB0 = (70, 10, 6)
EMB1 = (150, 40, 12)
EMB2 = (232, 112, 40)
EMB3 = (255, 190, 90)
EMB4 = (255, 238, 190)
SEA0 = (3, 5, 9)
SEA1 = (9, 13, 20)
SEA2 = (22, 28, 38)
SEA3 = (52, 60, 74)
SEA4 = (120, 128, 140)
CLEAR = (0, 0, 0, 0)

ROCK = [K, D1, D2, D3, G1, G2, G3]
EMBER = [EMB0, EMB1, EMB2, EMB3, EMB4]

# 4x4 Bayer matrix - the game is called "The Last Dither", so gradients are ordered-dithered.
BAYER = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]


def bayer(x, y):
    return (BAYER[y % 4][x % 4] + 0.5) / 16.0


def dither_pick(ramp, t, x, y):
    """Map t in [0,1] onto a colour ramp using ordered dithering between neighbouring steps."""
    t = max(0.0, min(0.9999, t))
    f = t * (len(ramp) - 1)
    i = int(f)
    frac = f - i
    if i + 1 < len(ramp) and frac > bayer(x, y):
        i += 1
    return ramp[i]


class ValueNoise:
    """Tileable value noise (wraps every `period_x` / `period_y` cells)."""

    def __init__(self, seed, period_x=8, period_y=8):
        r = random.Random(seed)
        self.px, self.py = period_x, period_y
        self.g = [[r.random() for _ in range(period_x)] for _ in range(period_y)]

    def __call__(self, x, y):
        x0, y0 = math.floor(x), math.floor(y)
        fx, fy = x - x0, y - y0
        fx = fx * fx * (3 - 2 * fx)
        fy = fy * fy * (3 - 2 * fy)

        def g(ix, iy):
            return self.g[iy % self.py][ix % self.px]
        a = g(x0, y0) + (g(x0 + 1, y0) - g(x0, y0)) * fx
        b = g(x0, y0 + 1) + (g(x0 + 1, y0 + 1) - g(x0, y0 + 1)) * fx
        return a + (b - a) * fy


class Canvas:
    def __init__(self, w, h, bg=CLEAR):
        self.w, self.h = w, h
        self.im = Image.new('RGBA', (w, h), bg if len(bg) == 4 else bg + (255,))
        self.px = self.im.load()

    def set(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            self.px[x, y] = c if len(c) == 4 else c + (255,)

    def get(self, x, y):
        if 0 <= x < self.w and 0 <= y < self.h:
            return self.px[x, y]
        return CLEAR

    def opaque(self, x, y):
        return self.get(x, y)[3] > 0

    def rect(self, x0, y0, x1, y1, c):
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                self.set(x, y, c)

    def line(self, x0, y0, x1, y1, c):
        dx, dy = abs(x1 - x0), -abs(y1 - y0)
        sx, sy = (1 if x0 < x1 else -1), (1 if y0 < y1 else -1)
        err = dx + dy
        while True:
            self.set(x0, y0, c)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x0 += sx
            if e2 <= dx:
                err += dx
                y0 += sy

    def outline(self, c=K):
        """1px outline around every opaque region (classic sprite readability)."""
        pts = []
        for y in range(self.h):
            for x in range(self.w):
                if not self.opaque(x, y):
                    if any(self.opaque(x + dx, y + dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                        pts.append((x, y))
        for x, y in pts:
            self.set(x, y, c)

    def rim_light(self, c, from_dir=(-1, -1), only=None):
        """Light the edge pixels that face the light (the eclipse corona above)."""
        pts = []
        for y in range(self.h):
            for x in range(self.w):
                p = self.get(x, y)
                if p[3] and (only is None or p[:3] in only):
                    if not self.opaque(x + from_dir[0], y + from_dir[1]):
                        pts.append((x, y))
        for x, y in pts:
            self.set(x, y, c)

    def save(self, *parts):
        path = os.path.join(ROOT, *parts)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self.im.save(path)
        return path


WRITTEN = []


def save(cv, *parts):
    WRITTEN.append(cv.save(*parts))



def draw_water(frames=8):
    w = h = 32
    r = random.Random(7)
    ripples = [(r.randrange(w), r.randrange(h), r.randint(2, 6), r.random() * 6.28) for _ in range(16)]
    nA = ValueNoise(3, 4, 4)
    out = []
    for f in range(frames):
        cv = Canvas(w, h)
        ph = f / frames * 2 * math.pi
        for y in range(h):
            for x in range(w):
                v = nA(x / 8.0 + math.sin(ph + y / 5.0) * 0.25, y / 8.0) * 0.45
                cv.set(x, y, dither_pick([SEA0, SEA1, SEA2], v, x, y))
        for (rx, ry, ln, p0) in ripples:
            a = math.sin(ph + p0)            # ripple fades in and out
            if a < -0.2:
                continue
            col = SEA4 if a > 0.85 else (SEA3 if a > 0.3 else SEA2)
            x0 = rx + int(round(math.sin(ph + p0) * 1.5))
            for i in range(ln):
                cv.set((x0 + i) % w, ry, col)
        out.append(cv)
    return out


def draw_foam(frames=6):
    w, h = 64, 16
    out = []
    for f in range(frames):
        cv = Canvas(w, h)
        ph = f / frames * 2 * math.pi
        for x in range(w):
            t = x / w * 2 * math.pi
            crest = 6 + 2 * math.sin(t * 3 + ph) + 1 * math.sin(t * 7 - ph * 2)
            ci = int(round(crest))
            for y in range(ci, h):
                d = (y - ci) / (h - ci)
                v = 1 - d * 1.3 + 0.15 * math.sin(t * 13 + ph * 3)
                if v <= 0.05:
                    continue
                c = dither_pick([SEA2, SEA3, SEA4, L1], v, x, y)
                if v < 0.35 and bayer(x, y) > v * 1.5:
                    continue
                cv.set(x, y, c)
            cv.set(x, ci, W if (x + f) % 5 else L1)
        out.append(cv)
    return out



def draw_eclipse_sigil(cv, cx, cy, rad, ray_col, ring_col):
    for a in range(0, 360, 3):
        t = math.radians(a)
        cv.set(int(round(cx + math.cos(t) * rad)), int(round(cy + math.sin(t) * rad)), ring_col)
    for a in range(0, 360, 30):
        t = math.radians(a)
        cv.line(int(round(cx + math.cos(t) * (rad + 2))), int(round(cy + math.sin(t) * (rad + 2))),
                int(round(cx + math.cos(t) * (rad + 5))), int(round(cy + math.sin(t) * (rad + 5))), ray_col)



def flame(cv, cx, base_y, width, height, f, frames, seed=0):
    """Ember-palette flame, animated by phase-shifted noise."""
    n = ValueNoise(seed + 101, 8, 8)
    ph = f / frames
    for x in range(cx - width, cx + width + 1):
        u = (x - cx) / width
        prof = max(0.0, 1 - u * u)
        hgt = height * prof * (0.6 + 0.5 * n(x / 4.0, ph * 8))
        for y in range(int(base_y - hgt), base_y + 1):
            t = (base_y - y) / max(1, hgt)           # 0 at base -> 1 at tip
            heat = (1 - t) * (0.6 + 0.4 * prof) + 0.15 * n(x / 3.0, y / 3.0 - ph * 8)
            if heat < 0.12 and bayer(x, y) > heat * 6:
                continue
            cv.set(x, y, dither_pick(EMBER, heat, x, y))
    r = random.Random(seed * 31 + f)
    for _ in range(4):                               # sparks
        sx = cx + r.randint(-width, width)
        sy = int(base_y - height - r.randint(2, 18))
        cv.set(sx, sy, EMB3 if r.random() < 0.5 else EMB2)



# ═════════════════════════════════════════════════════════════════════════════════════════
#  LANTERN STONES (the three objectives)
# ═════════════════════════════════════════════════════════════════════════════════════════
GLYPHS = [
    # each glyph is a list of strokes in a 7x9 box
    [((3, 0), (3, 8)), ((0, 2), (6, 2)), ((1, 6), (5, 6))],
    [((0, 0), (6, 8)), ((6, 0), (0, 8)), ((3, 0), (3, 3))],
    [((0, 8), (3, 0)), ((3, 0), (6, 8)), ((1, 5), (5, 5))],
    [((0, 0), (0, 8)), ((0, 4), (6, 0)), ((0, 4), (6, 8))],
    [((3, 0), (0, 4)), ((0, 4), (3, 8)), ((3, 8), (6, 4)), ((6, 4), (3, 0))],
    [((0, 0), (6, 0)), ((3, 0), (3, 8)), ((0, 8), (6, 8))],
    [((0, 2), (6, 2)), ((0, 6), (6, 6)), ((2, 0), (2, 8)), ((4, 0), (4, 8))],
]



def draw_cartographer(f, frames=8):
    cv = Canvas(144, 144)
    cx, feet = 72, 138
    sway = math.sin(f / frames * 2 * math.pi)
    # long coat: trapezoid from shoulders to hem, hem sways
    for y in range(58, feet - 2):
        t = (y - 58) / (feet - 60)
        hw = int(9 + 9 * t)
        shift = int(round(sway * 2 * t * t))
        for x in range(cx - hw + shift, cx + hw + 1 + shift):
            v = 0.25 + (0.25 if x < cx - hw + shift + 3 else 0)
            cv.set(x, y, dither_pick([K, D1, D2, D3], v, x, y))
    # coat split / lapels
    for y in range(64, feet - 2):
        cv.set(cx + int(round(sway * ((y - 58) / 80) ** 2 * 2)), y, K)
    # legs/boots
    cv.rect(cx - 6, feet - 2, cx - 2, feet, D1)
    cv.rect(cx + 2, feet - 2, cx + 6, feet, D1)
    # head + high collar
    for y in range(44, 58):
        for x in range(cx - 6, cx + 7):
            if (x - cx) ** 2 / 36 + (y - 51) ** 2 / 49 <= 1:
                cv.set(x, y, K)
    # wide-brimmed hat with a tall crown
    cv.rect(cx - 17, 43, cx + 17, 44, D2)
    cv.rect(cx - 8, 26, cx + 8, 42, D1)
    cv.rect(cx - 8, 38, cx + 8, 39, WINE)        # hat band in the Doomstring's wine red
    # the two white eyes (as on the original cartographer silhouette)
    blink = (f == frames - 1)
    if not blink:
        cv.set(cx - 3, 50, W); cv.set(cx - 2, 50, W)
        cv.set(cx + 2, 50, W); cv.set(cx + 3, 50, W)
    # arms holding an open map at the chest
    cv.line(cx - 12, 62, cx - 14, 78, D2)
    cv.line(cx + 12, 62, cx + 14, 78, D2)
    mx0, my0 = cx - 15, 74
    for y in range(my0, my0 + 14):
        for x in range(mx0, mx0 + 31):
            curl = 1 if x in (mx0, mx0 + 30) else 0
            cv.set(x, y - curl, L1 if (x + y) % 7 else G4)
    # map ink: coastline + the X where the map ends
    for x in range(mx0 + 2, mx0 + 29):
        cv.set(x, my0 + 7 + int(math.sin(x * 0.6) * 2), G2)
    cv.line(mx0 + 22, my0 + 3, mx0 + 26, my0 + 7, BLOOD)
    cv.line(mx0 + 26, my0 + 3, mx0 + 22, my0 + 7, BLOOD)
    cv.outline(K)
    cv.rim_light(G3, (0, -1), only={D1, D2, D3})
    cv.rim_light(G2, (-1, 0), only={D1, D2, D3})
    return cv



# ═════════════════════════════════════════════════════════════════════════════════════════
#  AGED LINE-ART TOOLKIT
#  Matches the hand-drawn trees: bone-white bodies lit from the left, grey shading on the
#  right, crisp black outlines, wiry black dead vines and twigs, cracks with a pale lip.
# ═════════════════════════════════════════════════════════════════════════════════════════
from PIL import ImageDraw

BONE  = [G3, G4, (170, 167, 162), L1, (224, 220, 212), W]
STONE = [D3, G2, G3, G4, (170, 167, 162), L1]      # darker ramp for big tiling surfaces
DRIFT = [(58, 54, 50), (92, 86, 80), (128, 121, 113), (166, 159, 149), (198, 192, 182)]
RUST  = [K, WINE, BLOOD, (84, 48, 40), (120, 72, 56)]


def flat_pick(ramp, t, x, y, band=0.18):
    """Mostly flat colour steps (like the hand-drawn trees); ordered dither only in a thin
    band where two steps meet, so big sprites don't turn into a checkerboard up close."""
    t = max(0.0, min(0.9999, t))
    f = t * (len(ramp) - 1)
    i = int(f)
    frac = f - i
    if frac > 0.5 + band:
        i += 1
    elif frac > 0.5 - band and i + 1 < len(ramp):
        if (frac - (0.5 - band)) / (2 * band) > bayer(x, y):
            i += 1
    return ramp[min(i, len(ramp) - 1)]


def mask_canvas(w, h):
    m = Image.new('L', (w, h), 0)
    return m, ImageDraw.Draw(m)


def paint_mask(cv, mask, ramp=BONE, seed=0, bright=0.0, grain=0.18, vgrad=0.15):
    """Shade every masked pixel like the trees: bright on the left of each horizontal run,
    a grey band down the right side, a little grain, slightly darker toward the bottom."""
    n = ValueNoise(seed + 77, 9, 9)
    mp = mask.load()
    w, h = mask.size
    for y in range(h):
        x = 0
        while x < w:
            if not mp[x, y]:
                x += 1
                continue
            x0 = x
            while x < w and mp[x, y]:
                x += 1
            x1 = x - 1
            span = max(1, x1 - x0)
            for xx in range(x0, x1 + 1):
                p = (xx - x0) / span
                v = 0.92 - max(0.0, p - 0.58) * 1.7 + bright
                v += (n(xx / 6.0, y / 6.0) - 0.5) * grain * 2
                v -= (y / h) * vgrad
                cv.set(xx, y, flat_pick(ramp, v, xx, y))


def mask_outline(cv, mask, col=K):
    mp = mask.load()
    w, h = mask.size
    for y in range(h):
        for x in range(w):
            if mp[x, y]:
                continue
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                xx, yy = x + dx, y + dy
                if 0 <= xx < w and 0 <= yy < h and mp[xx, yy]:
                    cv.set(x, y, col)
                    break


def chip(mask, rng, n=4, size=(2, 5)):
    """Knock chunks out of the silhouette (old, broken stone)."""
    mp = mask.load()
    w, h = mask.size
    edge = [(x, y) for y in range(1, h - 1) for x in range(1, w - 1)
            if mp[x, y] and (not mp[x - 1, y] or not mp[x + 1, y] or not mp[x, y - 1])]
    d = ImageDraw.Draw(mask)
    for _ in range(n):
        if not edge:
            return
        x, y = rng.choice(edge)
        s = rng.randint(*size)
        d.polygon([(x - s, y - s // 2), (x + s, y), (x, y + s)], fill=0)


def crack(cv, mask, x, y, length, rng, down=True):
    """Black fissure with a pale lip on its left, wandering inside the mask."""
    mp = mask.load()
    w, h = mask.size
    for _ in range(length):
        if not (0 <= x < w and 0 <= y < h) or not mp[x, y]:
            return
        cv.set(x, y, K)
        if 0 <= x - 1 < w and mp[x - 1, y] and rng.random() < 0.7:
            cv.set(x - 1, y, W)
        if rng.random() < 0.12:            # branch
            crack(cv, mask, x + rng.choice((-1, 1)), y + 1, length // 3, rng)
        y += 1 if down else rng.choice((-1, 1))
        x += rng.choice((-1, 0, 0, 1))


def vine(cv, x, y, ang, length, rng, gravity=0.0, leaf=0.1, branch=0.06, depth=0, wrap=None):
    leaf *= 0.35
    branch *= 0.6
    """Wiry dead vine: a 1px black line that meanders, sprouts thorns and dead leaves,
    branches, and finishes in a tight curl - like the twig tips on the existing trees."""
    fx, fy = float(x), float(y)
    bend = 0.0
    for i in range(length):
        bend = bend * 0.8 + rng.uniform(-0.12, 0.12)     # smooth, wiry meander
        ang += bend
        ang += (math.pi / 2 - ang) * gravity            # gravity pulls toward 'down'
        fx += math.cos(ang)
        fy += math.sin(ang)
        px, py = int(round(fx)), int(round(fy))
        if wrap:
            px %= wrap[0]
        if not (0 <= py < cv.h):
            return
        cv.set(px, py, K)
        r = rng.random()
        if r < 0.05:                                    # thorn
            nx, ny = px + int(round(-math.sin(ang) * 1.5)), py + int(round(math.cos(ang) * 1.5))
            cv.set(nx % wrap[0] if wrap else nx, ny, K)
        elif r < 0.05 + leaf:                            # withered leaf: a 2px grey sliver
            lx = px + rng.choice((-1, 1))
            cv.set(lx % wrap[0] if wrap else lx, py, G3)
            cv.set(lx % wrap[0] if wrap else lx, py + 1, K)
        if depth < 2 and rng.random() < branch:
            vine(cv, px, py, ang + rng.choice((-1, 1)) * rng.uniform(0.6, 1.2), int(length * 0.4),
                 rng, gravity, leaf, branch * 0.5, depth + 1, wrap)
    # curl at the tip
    rad = 2.5
    a = ang
    turn = rng.choice((-1, 1))
    for _ in range(10):
        a += 0.7 * turn
        rad *= 0.85
        fx += math.cos(a) * rad * 0.8
        fy += math.sin(a) * rad * 0.8
        px = int(round(fx))
        cv.set(px % wrap[0] if wrap else px, int(round(fy)), K)


def lichen(cv, mask, rng, n=12):
    mp = mask.load()
    w, h = mask.size
    for _ in range(n):
        x, y = rng.randrange(w), rng.randrange(h)
        if not mp[x, y]:
            continue
        for _ in range(rng.randint(2, 5)):
            xx, yy = x + rng.randint(-1, 1), y + rng.randint(-1, 1)
            if 0 <= xx < w and 0 <= yy < h and mp[xx, yy]:
                cv.set(xx, yy, rng.choice((G3, G4)))


def glow_spill(cv, cx, cy, radius, strength=1.0, only_empty=True, ramp=(EMB0, EMB1)):
    for y in range(int(cy - radius), int(cy + radius) + 1):
        for x in range(int(cx - radius), int(cx + radius) + 1):
            d = math.hypot(x - cx, y - cy) / radius
            if d >= 1:
                continue
            if only_empty and cv.opaque(x, y):
                continue
            if bayer(x, y) < (1 - d) * 0.55 * strength:
                cv.set(x, y, ramp[1] if d < 0.45 else ramp[0])


def tint_toward(cv, mask, cx, cy, radius, strength):
    """Warm the stone near a light source (ember light on bone)."""
    mp = mask.load()
    for y in range(int(cy - radius), int(cy + radius) + 1):
        for x in range(int(cx - radius), int(cx + radius) + 1):
            if not (0 <= x < cv.w and 0 <= y < cv.h) or not mp[x, y]:
                continue
            d = math.hypot(x - cx, y - cy) / radius
            if d < 1 and bayer(x, y) < (1 - d) * strength:
                p = cv.get(x, y)
                if p[:3] != K:
                    cv.set(x, y, EMB3 if (1 - d) > 0.7 else EMB2)


# ═════════════════════════════════════════════════════════════════════════════════════════
#  TILING TEXTURES (cliffs, temple, pier)
# ═════════════════════════════════════════════════════════════════════════════════════════
def voronoi_ids(w, h, cells):
    ids = []
    for y in range(h):
        row = []
        for x in range(w):
            best, bi = 1e9, 0
            for i, (cx, cy) in enumerate(cells):
                for ox in (-w, 0, w):
                    for oy in (-h, 0, h):
                        d = (x - cx - ox) ** 2 + ((y - cy - oy) * 1.6) ** 2
                        if d < best:
                            best, bi = d, i
            row.append(bi)
        ids.append(row)
    return ids


def draw_cliff_face(seed):
    """Stratified rock in line-art: horizontal beds with a lit ledge on top and a shadowed
    undercut below, vertical joints offset from bed to bed, a few fissures. Tiles both ways."""
    w, h = 64, 128
    cv = Canvas(w, h)
    r = random.Random(seed)
    n = ValueNoise(seed, 8, 16)
    ramp = [K, D2, D3, G2, G3, G4, (170, 167, 162), L1]
    beds, y = [], 0
    while y < h:
        t = r.randint(13, 30)
        beds.append((y, min(h, y + t), r.uniform(-0.12, 0.12)))
        y += t
    if beds[-1][1] - beds[-1][0] < 5:            # keep the wrap seam clean
        beds[-1] = (beds[-1][0], h, beds[-1][2])
    for bi, (y0, y1, tone) in enumerate(beds):
        k = r.choice((1, 2, 3))                   # integer frequency so the bed edge tiles in x
        ph = r.uniform(0, 6.28)
        joints = sorted(r.sample(range(w), r.randint(0, 2)))
        seam_gap = [(r.randrange(w), r.randint(4, 14)) for _ in range(r.randint(0, 2))]
        for x in range(w):
            wob = int(round(math.sin(x / w * 2 * math.pi * k + ph) * 1.4))
            top = y0 + wob
            for yy in range(top, y1 + (1 if bi + 1 < len(beds) else 0)):
                yw = yy % h
                q = (yy - top) / max(1, y1 - top)
                v = 0.62 + tone - q * 0.38 + (n(x / 6.0, yw / 6.0) - 0.5) * 0.3
                if yy == top and math.sin(x * 0.4 + bi * 2.1) > -0.4:
                    v = 0.95                      # lit ledge (broken in places)
                elif yy == top + 1:
                    v += 0.15
                if q > 0.85:
                    v -= 0.25                     # undercut shadow
                cv.set(x, yw, flat_pick(ramp, v, x, yw))
            if not any((x - gx) % w < gl for gx, gl in seam_gap):
                cv.set(x, (top - 1) % h, K)       # bed seam (beds weld together in places)
        for jx in joints:                         # vertical joints with a pale left lip
            x = jx
            ja = y0 + 2 + r.randint(0, (y1 - y0) // 3)
            jb = y1 - r.randint(0, (y1 - y0) // 3)
            for yy in range(ja, jb):
                cv.set(x % w, yy % h, K)
                if r.random() < 0.7:
                    cv.set((x - 1) % w, yy % h, L1)
                if r.random() < 0.35:
                    x += r.choice((-1, 1))
    for _ in range(6):                            # dark water-stain streaks running down from ledges
        x = r.randrange(w)
        y0 = r.randrange(h)
        for yy in range(y0, y0 + r.randint(10, 30)):
            if bayer(x, yy) < 0.6:
                cv.set(x % w, yy % h, D2)
            if bayer(x + 1, yy) < 0.3:
                cv.set((x + 1) % w, yy % h, D2)
    for _ in range(2):                            # long fissures through several beds
        x, y = r.randrange(w), r.randrange(h)
        for _ in range(r.randint(25, 50)):
            cv.set(x % w, y % h, K)
            cv.set((x - 1) % w, y % h, W if r.random() < 0.4 else L1)
            y += 1
            x += r.choice((-1, 0, 0, 0, 1))
    for _ in range(14):                           # lichen
        x, y = r.randrange(w), r.randrange(h)
        for _ in range(r.randint(2, 4)):
            cv.set((x + r.randint(-1, 1)) % w, (y + r.randint(-1, 1)) % h, G4)
    return cv


def draw_cliff_top(seed):
    """Pale crest with dead brush and twigs bristling against the sky."""
    w, h = 64, 32
    cv = Canvas(w, h)
    r = random.Random(seed)
    m, d = mask_canvas(w, h)
    crest = []
    for x in range(w):
        t = x / w * 2 * math.pi
        crest.append(int(12 + 4 * math.sin(t * 2 + seed) + 3 * math.sin(t * 5 + seed * 2) + 1.5 * math.sin(t * 11)))
    for x in range(w):
        d.line([(x, h - crest[x]), (x, h)], fill=255)
    paint_mask(cv, m, STONE, seed, bright=0.1)
    for x in range(w):
        cv.set(x, h - crest[x], W if r.random() < 0.5 else L1)
        cv.set(x, h - crest[x] - 1, K)
    for _ in range(6):                       # dead brush sticking up
        x = r.randrange(w)
        vine(cv, x, h - crest[x] - 1, -math.pi / 2 + r.uniform(-0.5, 0.5), r.randint(5, 12), r,
             leaf=0.0, branch=0.3, wrap=(w, h))
    return cv


def draw_vine_curtain(seed):
    """Tileable strip of dead vines hanging from the top edge (cliffs, temple walls)."""
    w, h = 64, 64
    cv = Canvas(w, h)
    r = random.Random(seed)
    for _ in range(9):
        vine(cv, r.randrange(w), 0, math.pi / 2 + r.uniform(-0.3, 0.3), r.randint(14, 58), r,
             gravity=0.3, leaf=0.14, branch=0.08, wrap=(w, h))
    for x in range(w):                       # the tangle they hang from
        if r.random() < 0.7:
            cv.set(x, 0, K)
        if r.random() < 0.35:
            cv.set(x, 1, K)
    return cv


def draw_bricks(seed, vines=False):
    w = h = 32
    cv = Canvas(w, h)
    r = random.Random(seed)
    n = ValueNoise(seed, 4, 4)
    for y in range(h):
        row = y // 8
        off = 8 if row % 2 else 0
        for x in range(w):
            bx, by = (x + off) % 16, y % 8
            if bx == 0 or by == 0:
                cv.set(x, y, K)
                continue
            v = 0.55 + (n(x / 6.0, y / 6.0) - 0.5) * 0.35 + (row * 7 + (x + off) // 16 * 3) % 5 * 0.04
            if by == 1 or bx == 1:
                v += 0.35                    # worn bright lip
            if by == 7 or bx == 15:
                v -= 0.3
            cv.set(x, y, dither_pick(STONE, v, x, y))
    for _ in range(4):                       # chipped corners
        x, y = r.randrange(w), r.randrange(h)
        cv.set(x, y, K); cv.set((x + 1) % w, y, K); cv.set(x, (y + 1) % h, D3)
    for _ in range(2):                       # hairline cracks
        x, y = r.randrange(w), r.randrange(h)
        for _ in range(r.randint(4, 9)):
            cv.set(x % w, y % h, K)
            cv.set((x - 1) % w, y % h, L1)
            y += 1
            x += r.choice((-1, 0, 1))
    if vines:
        for _ in range(3):
            vine(cv, r.randrange(w), r.randrange(h), r.uniform(0, 6.28), r.randint(16, 30), r,
                 gravity=0.15, leaf=0.15, wrap=(w, h))
    return cv


def draw_flagstones():
    w = h = 32
    cv = Canvas(w, h)
    r = random.Random(21)
    n = ValueNoise(21, 4, 4)
    cells = [(4, 5), (20, 3), (12, 16), (27, 18), (5, 26), (19, 28)]
    ids = voronoi_ids(w, h, cells)
    for y in range(h):
        for x in range(w):
            i = ids[y][x]
            if ids[(y + 1) % h][x] != i or ids[y][(x + 1) % w] != i:
                cv.set(x, y, K)
                continue
            lip = ids[(y - 1) % h][x] != i or ids[y][(x - 1) % w] != i
            v = 0.35 + (n(x / 7.0, y / 7.0) - 0.5) * 0.3 + (i % 3) * 0.08 + (0.3 if lip else 0)
            cv.set(x, y, dither_pick(STONE, v, x, y))
    for _ in range(4):                       # weeds pushing through the seams
        x, y = r.randrange(w), r.randrange(h)
        vine(cv, x, y, -math.pi / 2 + r.uniform(-0.6, 0.6), r.randint(3, 6), r, leaf=0.3, branch=0.2,
             wrap=(w, h))
    return cv


def draw_wood():
    """Grey, sun-bleached driftwood planks."""
    w = h = 32
    cv = Canvas(w, h)
    r = random.Random(11)
    n = ValueNoise(12, 4, 16)
    for y in range(h):
        plank = y // 8
        for x in range(w):
            v = n(x / 8.0, y / 2.0 + plank * 3) * 0.5 + 0.35 + (plank % 2) * 0.08
            if y % 8 == 1:
                v += 0.3
            if y % 8 == 7:
                v -= 0.25
            cv.set(x, y, dither_pick(DRIFT, v, x, y))
        if y % 8 == 0:
            for x in range(w):
                cv.set(x, y, K)
    for p in range(4):
        jx = (p * 13 + 5) % w
        for y in range(p * 8 + 1, p * 8 + 8):
            cv.set(jx, y, K)
        cv.set((jx + 2) % w, p * 8 + 4, RUST[3])          # rusted nail heads
        cv.set((jx - 3) % w, p * 8 + 4, RUST[3])
        # grain streaks
        for _ in range(2):
            gx, gy = r.randrange(w), p * 8 + r.randint(2, 6)
            for k in range(r.randint(4, 10)):
                cv.set((gx + k) % w, gy, DRIFT[0])
    return cv


# ═════════════════════════════════════════════════════════════════════════════════════════
#  PROPS
# ═════════════════════════════════════════════════════════════════════════════════════════
def tilt(points, cx, base, k):
    return [(x + (base - y) * k, y) for (x, y) in points]


def draw_stone_lantern(lit, f=0, frames=4):
    """Toro lantern, leaning and broken, wound in dead vines."""
    cv = Canvas(144, 144)
    r = random.Random(4)
    m, d = mask_canvas(144, 144)
    cx, base, k = 72, 136, 0.05
    shapes = [
        [(52, 136), (92, 136), (90, 127), (54, 127)],                # plinth
        [(64, 127), (80, 127), (79, 99), (65, 99)],                  # post
        [(56, 99), (88, 99), (86, 93), (58, 93)],                    # platform
        [(60, 93), (84, 93), (84, 76), (60, 76)],                    # firebox
        [(46, 76), (98, 76), (90, 69), (80, 66), (64, 66), (54, 69)],  # roof
        [(66, 66), (78, 66), (77, 61), (67, 61)],                    # cap
        [(69, 61), (75, 61), (74, 55), (70, 55)],                    # finial
    ]
    for s_ in shapes:
        d.polygon(tilt(s_, cx, base, k), fill=255)
    d.polygon(tilt([(92, 76), (99, 76), (96, 71)], cx, base, k), fill=0)   # broken roof corner
    chip(m, r, 5)
    win = tilt([(66, 80), (78, 80), (78, 91), (66, 91)], cx, base, k)
    paint_mask(cv, m, BONE, 4)
    # firebox window
    wm, wd = mask_canvas(144, 144)
    wd.polygon(win, fill=255)
    wp = wm.load()
    for y in range(78, 93):
        for x in range(60, 90):
            if wp[x, y]:
                if lit:
                    fl = 0.7 + 0.3 * math.sin(f / frames * 2 * math.pi + x * 0.8 + y * 0.4)
                    cv.set(x, y, dither_pick(EMBER, fl * (1 - abs(x - 73) / 10) * (0.6 + (y - 80) / 25), x, y))
                else:
                    cv.set(x, y, K)
    mask_outline(cv, m)
    # carved grooves: platform and roof edge lines
    for x in range(56, 90):
        cv.set(int(x + (136 - 96) * k), 96, K)
    crack(cv, m, 70, 102, 20, r)
    crack(cv, m, 60, 128, 7, r)
    crack(cv, m, 80, 69, 6, r)
    lichen(cv, m, r, 14)
    # vines: climbing the post, hanging off the roof eaves
    vine(cv, 64, 134, -math.pi / 2 - 0.3, 34, r, leaf=0.15, branch=0.1)
    vine(cv, 82, 134, -math.pi / 2 + 0.4, 22, r, leaf=0.12)
    for sx in (50, 58, 88):
        vine(cv, sx, 75, math.pi / 2, r.randint(8, 20), r, gravity=0.3, leaf=0.15)
    if lit:
        glow_spill(cv, 73, 85, 22, 1.0)
        tint_toward(cv, m, 73, 86, 13, 0.5)
    return cv


def draw_lantern_stone(variant, glow, f=0, frames=8):
    """Ancient pale monolith: broken crown, carved runes, cracks, vines climbing its flank."""
    cv = Canvas(144, 144)
    r = random.Random(variant * 17 + 3)
    m, d = mask_canvas(144, 144)
    cx, bottom = 72, 138
    top = 24 + variant * 6
    lean = (-0.04, 0.05, -0.02)[variant]
    poly = [(cx - 20, bottom), (cx + 22, bottom), (cx + 18, top + 18), (cx + 12 - variant * 3, top + 4),
            (cx + 2, top + 10 - variant * 2), (cx - 8, top), (cx - 17, top + 14)]
    d.polygon(tilt(poly, cx, bottom, lean), fill=255)
    d.polygon([(cx - 26, bottom), (cx + 28, bottom), (cx + 24, bottom - 6), (cx - 22, bottom - 6)], fill=255)
    chip(m, r, 6, (2, 6))
    paint_mask(cv, m, BONE, variant + 40)
    mask_outline(cv, m)
    # carved runes, recessed: black groove + pale lower lip
    picks = r.sample(range(len(GLYPHS)), 3)
    rune_px = []
    for i, gi in enumerate(picks):
        gx, gy = cx - 3 + int((bottom - (top + 24 + i * 26)) * lean), top + 24 + i * 26
        tmp = Canvas(7, 9)
        for (a, b) in GLYPHS[gi]:
            tmp.line(a[0], a[1], b[0], b[1], W)
        for yy in range(9):
            for xx in range(7):
                if tmp.opaque(xx, yy):
                    rune_px.append((gx + xx, gy + yy))
    rune_set = set(rune_px)
    for i in range(3):                       # ring carved around each rune
        gy = top + 28 + i * 26
        gx = cx + int((bottom - gy) * lean)
        for a in range(0, 360, 8):
            t = math.radians(a)
            cv.set(int(gx + math.cos(t) * 8), int(gy + math.sin(t) * 8), G3)
    crack(cv, m, cx + 8, top + 12, 40, r)
    crack(cv, m, cx - 12, bottom - 30, 14, r)
    lichen(cv, m, r, 22)
    if glow <= 0:
        for (x, y) in rune_px:
            cv.set(x, y, K)
            if (x, y + 1) not in rune_set:
                cv.set(x, y + 1, L1)
    else:
        core = dither_pick(EMBER, 0.55 + glow * 0.45, 0, 0)
        for (x, y) in rune_px:
            cv.set(x, y, core)
        for i in range(3):
            gy = top + 28 + i * 26
            tint_toward(cv, m, cx + int((bottom - gy) * lean), gy, 9 + glow * 6, glow * 0.7)
        for (x, y) in rune_px:
            cv.set(x, y, EMB4 if glow > 0.8 else core)
        glow_spill(cv, cx, top + 54, 30 + glow * 10, glow * 0.6)
    # vines over everything (they grew after the carving)
    vine(cv, cx - 22, bottom - 2, -math.pi / 2 + 0.15, 70 + variant * 10, r, gravity=-0.02, leaf=0.14, branch=0.09)
    vine(cv, cx + 20, bottom - 3, -math.pi / 2 - 0.2, 30, r, leaf=0.12)
    vine(cv, cx - 4, top + 6, math.pi / 2 + 0.6, 18, r, gravity=0.2, leaf=0.2)
    return cv


def draw_brazier(lit, f=0, frames=8):
    """Keepers' brazier: cracked bone-stone bowl on a fluted stem, chained, vine-choked."""
    cv = Canvas(144, 144)
    r = random.Random(9)
    m, d = mask_canvas(144, 144)
    cx = 72
    d.polygon([(54, 136), (90, 136), (84, 128), (60, 128)], fill=255)     # foot
    d.polygon([(65, 128), (79, 128), (77, 104), (67, 104)], fill=255)     # stem
    d.polygon([(60, 104), (84, 104), (82, 100), (62, 100)], fill=255)     # collar
    d.polygon([(44, 88), (100, 88), (94, 96), (82, 101), (62, 101), (50, 96)], fill=255)  # bowl
    d.polygon([(42, 85), (102, 85), (102, 89), (42, 89)], fill=255)       # rim
    chip(m, r, 5)
    paint_mask(cv, m, BONE, 9)
    mask_outline(cv, m)
    for x in range(67, 78, 3):                                           # fluting
        for y in range(106, 127):
            cv.set(x, y, G3)
    for i in (-14, 0, 14):
        draw_eclipse_sigil(cv, cx + i, 93, 2, G3, K)
    crack(cv, m, 88, 89, 12, r)
    crack(cv, m, 70, 129, 6, r)
    lichen(cv, m, r, 10)
    # rusted chains draped from the rim
    for sx in (46, 98):
        for k in range(10):
            cv.set(sx + (1 if sx > 72 else -1) * int(math.sin(k * 0.6) * 2), 90 + k * 2, RUST[2] if k % 2 else RUST[3])
    if lit:
        flame(cv, cx, 84, 22, 48, f, frames, seed=5)
        tint_toward(cv, m, cx, 86, 26, 0.45)
        glow_spill(cv, cx, 70, 40, 0.8)
    else:
        for x in range(cx - 22, cx + 23):
            hh = int(5 * (1 - ((x - cx) / 22) ** 2))
            for y in range(84 - hh, 85):
                cv.set(x, y, dither_pick([G2, G3, G4], 0.3 + 0.4 * ((84 - y) / 6), x, y))
        cv.set(cx - 4, 82, EMB0)
        cv.set(cx + 6, 83, EMB0)
    vine(cv, 56, 135, -math.pi / 2 - 0.2, 46, r, leaf=0.15, branch=0.1)
    vine(cv, 88, 134, -math.pi / 2 + 0.5, 20, r, leaf=0.15)
    return cv


def draw_door(lit_sockets):
    """Sealed slab of the sanctum: pale carved stone, eclipse sigil, three sockets."""
    w, h = 64, 96
    cv = Canvas(w, h)
    r = random.Random(31)
    m, d = mask_canvas(w, h)
    d.rectangle([0, 0, w - 1, h - 1], fill=255)
    paint_mask(cv, m, STONE, 31, bright=0.15, vgrad=0.25)
    for x in range(w):                                 # carved border
        cv.set(x, 3, K); cv.set(x, 4, L1); cv.set(x, h - 4, K)
    for y in range(h):
        cv.set(3, y, K); cv.set(4, y, L1); cv.set(w - 4, y, K)
    for y in range(4, h - 4):
        cv.set(w // 2, y, K)
        cv.set(w // 2 - 1, y, L1 if y % 3 else G4)
    draw_eclipse_sigil(cv, w // 2, 34, 12, K, K)
    for y in range(24, 45):
        for x in range(22, 43):
            dd = (x - 32) ** 2 + (y - 34) ** 2
            if dd < 64:
                cv.set(x, y, K)
            elif dd < 100 and (x + y) % 2 == 0:
                cv.set(x, y, G4)
    for i, sx in enumerate((18, 32, 46)):
        sy = 68
        lit = i < lit_sockets
        for dy in range(-3, 4):
            for dx in range(-3 + abs(dy), 4 - abs(dy)):
                cv.set(sx + dx, sy + dy, (EMB4 if abs(dx) + abs(dy) < 2 else EMB2) if lit else K)
        if lit:
            glow_spill(cv, sx, sy, 8, 1.0, only_empty=False)
            for dy in range(-3, 4):
                for dx in range(-3 + abs(dy), 4 - abs(dy)):
                    cv.set(sx + dx, sy + dy, EMB4 if abs(dx) + abs(dy) < 2 else EMB2)
    crack(cv, m, 12, 6, 30, r)
    crack(cv, m, 50, 50, 22, r)
    for sx in (2, 10, 54, 61):                         # vines spilling over the lintel
        vine(cv, sx, 0, math.pi / 2, r.randint(14, 40), r, gravity=0.3, leaf=0.15)
    return cv


def draw_campfire(f, frames=6):
    cv = Canvas(144, 144)
    cx, cy = 72, 128
    r = random.Random(2)
    m, d = mask_canvas(144, 144)
    for i in range(9):
        a = i / 9 * 2 * math.pi
        sx, sy = cx + int(math.cos(a) * 24), cy + int(math.sin(a) * 6)
        w_ = r.randint(4, 6)
        d.ellipse([sx - w_, sy - 4, sx + w_, sy + 3], fill=255)
    paint_mask(cv, m, BONE, 2)
    mask_outline(cv, m)
    # charred logs: black with grey ash ends
    for (x0, y0, x1, y1) in ((cx - 17, cy + 2, cx + 15, cy - 4), (cx - 13, cy - 5, cx + 17, cy + 2)):
        cv.line(x0, y0, x1, y1, K); cv.line(x0, y0 - 1, x1, y1 - 1, D2); cv.line(x0, y0 + 1, x1, y1 + 1, K)
        cv.set(x0, y0, G4); cv.set(x1, y1, G4)
    for i in range(8):
        ex, ey = cx + r.randint(-12, 12), cy + r.randint(-4, 2)
        on = math.sin(f / frames * 2 * math.pi + i * 1.7)
        if on > 0:
            cv.set(ex, ey, EMB2 if on > 0.7 else EMB1)
    for y in range(cy - 70, cy - 6):                    # smoke wisp
        t = (cy - 6 - y) / 64
        x = cx + int(math.sin(y / 9.0 + f / frames * 2 * math.pi) * (2 + t * 7))
        dens = 0.5 * (1 - t)
        for dx in (-1, 0, 1):
            if bayer(x + dx, y) < dens - abs(dx) * 0.2:
                cv.set(x + dx, y, G4 if t < 0.3 else G3)
    return cv


def draw_boat():
    """Bleached rowboat: driftwood hull, a stove-in plank, rope, weed trailing in the water."""
    cv = Canvas(144, 144)
    r = random.Random(5)
    m, d = mask_canvas(144, 144)
    cx, base, half = 72, 112, 52
    pts_top, pts_bot = [], []
    for x in range(cx - half, cx + half + 1):
        u = (x - cx) / half
        pts_top.append((x, base - 20 - int(9 * u ** 4)))
        pts_bot.append((x, base + int(4 * (1 - u * u))))
    d.polygon(pts_top + pts_bot[::-1], fill=255)
    paint_mask(cv, m, DRIFT, 5, bright=0.05, vgrad=0.4)
    mp = m.load()
    for x in range(cx - half, cx + half + 1):          # plank seams
        u = (x - cx) / half
        top = base - 20 - int(9 * u ** 4)
        for y in range(top + 5, base + 4, 5):
            if mp[x, y]:
                cv.set(x, y, K)
    mask_outline(cv, m)
    for x in range(cx - half + 4, cx + half - 4):       # pale gunwale
        u = (x - cx) / half
        cv.set(x, base - 20 - int(9 * u ** 4), W)
    d2 = [(84, 98), (96, 96), (98, 104), (86, 106)]     # stove-in hole
    hm, hd = mask_canvas(144, 144)
    hd.polygon(d2, fill=255)
    hp = hm.load()
    for y in range(94, 108):
        for x in range(82, 100):
            if hp[x, y]:
                cv.set(x, y, K)
    cv.line(84, 98, 80, 94, DRIFT[3]); cv.line(96, 96, 99, 91, DRIFT[2])   # splintered ends
    # mast pole + rusted lantern (unlit) + rope
    px = cx - half + 10
    for y in range(base - 70, base - 20):
        cv.set(px, y, DRIFT[3]); cv.set(px + 1, y, DRIFT[1]); cv.set(px - 1, y, K); cv.set(px + 2, y, K)
    cv.line(px, base - 70, px + 14, base - 66, DRIFT[2])
    for y in range(base - 66, base - 58):
        cv.set(px + 14, y, RUST[2])
    cv.rect(px + 11, base - 58, px + 17, base - 49, RUST[3])
    cv.rect(px + 12, base - 57, px + 16, base - 50, K)
    for k in range(18):                                # coiled rope over the side
        a = k * 0.7
        cv.set(cx - 10 + int(math.cos(a) * 5), base - 24 + int(math.sin(a) * 2), G4)
    for sx in range(cx - 40, cx + 40, 9):              # weed trailing into the water
        vine(cv, sx, base + 3, math.pi / 2, r.randint(4, 12), r, gravity=0.4, leaf=0.2)
    return cv


# ═════════════════════════════════════════════════════════════════════════════════════════
#  VINE DECALS (placed on walls, pillars and the gate)
# ═════════════════════════════════════════════════════════════════════════════════════════
def draw_vine_hang(seed):
    cv = Canvas(144, 144)
    r = random.Random(seed)
    for x in range(20, 124):                            # matted top
        if r.random() < 0.8:
            cv.set(x, 2 + int(math.sin(x * 0.3) * 1.5), K)
    for _ in range(9):
        vine(cv, r.randint(22, 122), 3, math.pi / 2 + r.uniform(-0.3, 0.3), r.randint(30, 120), r,
             gravity=0.3, leaf=0.16, branch=0.1)
    return cv


def draw_vine_climb(seed):
    cv = Canvas(144, 144)
    r = random.Random(seed)
    for _ in range(5):
        vine(cv, r.randint(30, 114), 142, -math.pi / 2 + r.uniform(-0.4, 0.4), r.randint(50, 130), r,
             gravity=-0.02, leaf=0.16, branch=0.12)
    return cv


# ═════════════════════════════════════════════════════════════════════════════════════════
#  HELD ITEMS & INVENTORY ICONS
# ═════════════════════════════════════════════════════════════════════════════════════════
def draw_lantern_body(cv, cx, top, f, frames, lit=True):
    """Rusted iron lantern with a cracked pane, hung from a ring."""
    m, d = mask_canvas(cv.w, cv.h)
    d.polygon([(cx - 12, top + 14), (cx + 12, top + 14), (cx + 9, top + 8), (cx - 9, top + 8)], fill=255)   # hood
    d.rectangle([cx - 11, top + 14, cx + 11, top + 44], fill=255)                                        # cage
    d.polygon([(cx - 13, top + 44), (cx + 13, top + 44), (cx + 10, top + 50), (cx - 10, top + 50)], fill=255)  # base
    paint_mask(cv, m, RUST, 13, bright=0.1)
    mask_outline(cv, m)
    for y in range(top + 17, top + 42):                 # glass pane
        for x in range(cx - 8, cx + 9):
            if lit:
                fl = 0.55 + 0.45 * math.sin(f / frames * 2 * math.pi + y * 0.3) * 0.5
                dist = math.hypot((x - cx) / 7, (y - (top + 32)) / 9)
                cv.set(x, y, dither_pick(EMBER, max(0.0, fl * (1.15 - dist)), x, y))
            else:
                cv.set(x, y, D2)
    for y in range(top + 14, top + 45):                 # iron bars
        cv.set(cx - 3, y, K); cv.set(cx + 3, y, K)
    cv.line(cx - 7, top + 19, cx + 2, top + 30, L1)     # crack in the glass
    cv.line(cx + 2, top + 30, cx - 1, top + 38, L1)
    for a in range(0, 360, 20):                         # ring
        t = math.radians(a)
        cv.set(cx + int(math.cos(t) * 4), top + 4 + int(math.sin(t) * 4), RUST[4])
    if lit:
        glow_spill(cv, cx, top + 30, 30, 0.9)


def draw_held_lantern(f, frames=6):
    cv = Canvas(144, 144)
    sway = int(round(math.sin(f / frames * 2 * math.pi) * 2))
    draw_lantern_body(cv, 76 + sway, 40, f, frames)
    for k in range(14):                                 # chain up to the (off-screen) hand
        x = 76 + int(sway * (1 - k / 14))
        y = 38 - k * 3
        cv.set(x, y, RUST[4] if k % 2 else RUST[3]); cv.set(x, y - 1, RUST[2])
        cv.set(x + 1, y, K); cv.set(x - 1, y, K)
    return cv


MAP_RECT = (22, 26, 122, 112)          # where the game draws the live map on the parchment


def draw_held_map():
    """Torn, burnt parchment held in two pale hands; the game draws the valley onto it."""
    cv = Canvas(144, 144)
    r = random.Random(77)
    m, d = mask_canvas(144, 144)
    x0, y0, x1, y1 = MAP_RECT
    pts = []
    for x in range(x0 - 6, x1 + 7, 3):
        pts.append((x, y0 - 6 + r.randint(-2, 2)))
    for y in range(y0 - 6, y1 + 7, 3):
        pts.append((x1 + 6 + r.randint(-2, 2), y))
    for x in range(x1 + 6, x0 - 7, -3):
        pts.append((x, y1 + 6 + r.randint(-2, 2)))
    for y in range(y1 + 6, y0 - 7, -3):
        pts.append((x0 - 6 + r.randint(-2, 2), y))
    d.polygon(pts, fill=255)
    d.polygon([(x1 - 10, y0 - 7), (x1 + 7, y0 - 7), (x1 + 7, y0 + 12)], fill=0)       # torn corner
    paint_mask(cv, m, [G4, (170, 164, 150), (196, 190, 176), (214, 208, 194)], 77, grain=0.25, vgrad=0.1)
    mask_outline(cv, m)
    mp = m.load()
    for y in range(144):                                 # burnt edges
        for x in range(144):
            if mp[x, y] and any(not mp[min(143, max(0, x + dx)), min(143, max(0, y + dy))]
                                for dx, dy in ((2, 0), (-2, 0), (0, 2), (0, -2))):
                cv.set(x, y, BLOOD if r.random() < 0.5 else D3)
    for _ in range(5):
        cv.set(r.randint(x0, x1), r.randint(y0, y1), EMB1)                              # stray embers
    # thumbs gripping the bottom corners
    for tx in (x0 + 6, x1 - 6):
        hm, hd = mask_canvas(144, 144)
        hd.ellipse([tx - 5, y1 - 2, tx + 5, y1 + 13], fill=255)
        paint_mask(cv, hm, BONE, 50 + tx)
        mask_outline(cv, hm)
        cv.line(tx - 3, y1 + 1, tx + 3, y1 + 1, G3)          # thumbnail
        cv.line(tx - 3, y1 + 2, tx + 3, y1 + 2, K)
    return cv


def draw_icon_map():
    cv = Canvas(144, 144)
    r = random.Random(81)
    m, d = mask_canvas(144, 144)
    d.polygon([(40, 60), (104, 50), (108, 88), (44, 98)], fill=255)
    d.ellipse([34, 58, 50, 100], fill=255)
    paint_mask(cv, m, [G4, (170, 164, 150), (196, 190, 176), (214, 208, 194)], 81)
    mask_outline(cv, m)
    for k in range(5):
        cv.line(56 + k * 9, 62 - k, 58 + k * 9, 92 - k * 2, G3)
    cv.line(84, 66, 92, 74, BLOOD); cv.line(92, 66, 84, 74, BLOOD)
    cv.line(46, 78, 104, 70, RUST[2])                    # the cord
    return cv


def draw_ember(f, frames=6):
    """Keeper's Ember: a coal of the first flame, caged in bone."""
    cv = Canvas(144, 144)
    pulse = 0.75 + 0.25 * math.sin(f / frames * 2 * math.pi)
    glow_spill(cv, 72, 76, 34 * pulse, 1.0)
    for y in range(58, 96):
        for x in range(56, 90):
            dd = math.hypot((x - 72) / 13, (y - 77) / 17)
            if dd < 1:
                cv.set(x, y, dither_pick(EMBER, (1.1 - dd) * pulse, x, y))
    for a in range(-60, 61, 30):                         # bone cage ribs
        t = math.radians(a)
        for k in range(30):
            yy = 60 + k
            xx = 72 + int(math.sin(t) * 18 * math.sin(k / 29 * math.pi))
            cv.set(xx, yy, L1); cv.set(xx + 1, yy, K)
    return cv


# ═════════════════════════════════════════════════════════════════════════════════════════
#  THE SHRINE (sprite-panel temple) - drawn like the props: outlined bone stone, not bricks
# ═════════════════════════════════════════════════════════════════════════════════════════
WALLSTONE = [D2, D3, G2, G3, G4, (170, 167, 162), L1]


def draw_wall_panel(seed, w=220, h=90, top=20):
    """A ruined length of shrine wall at ~10px per world unit. Irregular ashlar blocks,
    each outlined and lit from the left; the top is broken away block by block."""
    cv = Canvas(w, h)
    r = random.Random(seed)
    n = ValueNoise(seed, 8, 4)
    # lay out block rows from the ground up
    rows, y = [], h
    while y > 0:
        rh = r.randint(12, 18)
        rows.append((max(0, y - rh), y))
        y -= rh
    # how much of each column survives (collapsed sections dip, a few remnants stand proud)
    def survive(x):
        v = n(x / 34.0, 0.5)
        return top + int((v - 0.45) * 46) if v > 0.45 else top - int((0.45 - v) * 26)
    blocks = []
    for ri, (y0, y1) in enumerate(rows):
        x = -r.randint(0, 20)
        while x < w:
            bw = r.randint(16, 44)
            bx0, bx1 = max(0, x), min(w, x + bw)
            if bx1 - bx0 < 3:
                x += bw
                continue
            mid = (bx0 + bx1) // 2
            if y0 >= survive(mid) or (y1 > survive(mid) + 6 and r.random() < 0.5):
                blocks.append((bx0, y0, bx1, y1, r.random()))
            x += bw
    m, d = mask_canvas(w, h)
    for (x0, y0, x1, y1, tone) in blocks:
        d.rectangle([x0, y0, x1 - 1, y1 - 1], fill=255)
    mp = m.load()
    for (x0, y0, x1, y1, tone) in blocks:
        for yy in range(y0, y1):
            for xx in range(x0, x1):
                if not mp[xx, yy]:
                    continue
                p = (xx - x0) / max(1, x1 - x0 - 1)
                q = (yy - y0) / max(1, y1 - y0 - 1)
                v = 0.62 + tone * 0.22 - max(0.0, p - 0.62) * 0.9 - max(0.0, q - 0.75) * 0.6
                v += (n(xx / 5.0, yy / 5.0) - 0.5) * 0.25
                v -= max(0.0, (yy - h * 0.7) / (h * 0.3)) * 0.35          # grime toward the ground
                if yy == y0 or xx == x0:
                    v += 0.35                                               # worn bright lips
                cv.set(xx, yy, flat_pick(WALLSTONE, v, xx, yy))
        for xx in range(x0, x1):                                            # mortar seams
            cv.set(xx, y1 - 1, K)
        for yy in range(y0, y1):
            cv.set(x1 - 1, yy, K)
        for (cx_, cy_) in ((x0, y0), (x1 - 2, y0), (x0, y1 - 2)):          # worn, rounded corners
            if mp[cx_, cy_]:
                cv.set(cx_, cy_, K)
        if r.random() < 0.3:                                                # deep chip
            for k in range(r.randint(2, 4)):
                cv.set(x0 + k, y0, K); cv.set(x0, y0 + k, K)
    mask_outline(cv, m)
    for _ in range(int(w / 30)):
        crack(cv, m, r.randrange(w), r.randrange(top, h - 10), r.randint(8, 22), r)
    lichen(cv, m, r, int(w / 6))
    # vines: hanging off the broken top, creeping up from the ground
    for _ in range(int(w / 26)):
        x = r.randrange(4, w - 4)
        yy = next((y_ for y_ in range(h) if mp[x, y_]), None)
        if yy is not None:
            vine(cv, x, yy, math.pi / 2, r.randint(10, 50), r, gravity=0.3, leaf=0.15)
    for _ in range(int(w / 45)):
        vine(cv, r.randrange(w), h - 1, -math.pi / 2 + r.uniform(-0.4, 0.4), r.randint(15, 45), r, leaf=0.15)
    return cv


def draw_column(seed, height=1.0, broken=False):
    """Round shrine column (a billboard - round things look right from every side)."""
    cv = Canvas(144, 144)
    r = random.Random(seed)
    m, d = mask_canvas(144, 144)
    cx, base = 72, 138
    top = int(base - 126 * height)
    d.polygon([(cx - 15, base), (cx + 15, base), (cx + 13, base - 7), (cx - 13, base - 7)], fill=255)   # plinth
    if broken:
        pts = [(cx - 9, base - 7)]
        for k in range(7):
            pts.append((cx - 9 + k * 3, top + r.randint(-6, 6)))
        pts.append((cx + 9, base - 7))
        d.polygon(pts, fill=255)
    else:
        d.rectangle([cx - 9, top + 9, cx + 9, base - 7], fill=255)
        d.polygon([(cx - 15, top + 9), (cx + 15, top + 9), (cx + 12, top), (cx - 12, top)], fill=255)  # capital
    chip(m, r, 4)
    paint_mask(cv, m, BONE, seed)
    mask_outline(cv, m)
    mp = m.load()
    for by in (base - 30, top + 22):                                    # rusted iron bands
        if not broken or by > top + 10:
            for x in range(cx - 9, cx + 10):
                if mp[x, by]:
                    cv.set(x, by, RUST[3]); cv.set(x, by + 1, RUST[2])
    crack(cv, m, cx + 3, top + 14, 50, r)
    lichen(cv, m, r, 10)
    vine(cv, cx - 10, base - 4, -math.pi / 2 + 0.1, int(60 * height) + 10, r, leaf=0.15, branch=0.1)
    if not broken and r.random() < 0.7:
        vine(cv, cx + 12, top + 2, math.pi / 2, r.randint(10, 30), r, gravity=0.3, leaf=0.15)
    if broken:                                                          # fallen chunks at its foot
        for k in range(3):
            sx = cx + r.choice((-1, 1)) * r.randint(14, 26)
            bm, bd = mask_canvas(144, 144)
            s_ = r.randint(4, 7)
            bd.polygon([(sx - s_, base), (sx + s_, base), (sx + s_ - 2, base - s_), (sx - s_ + 1, base - s_ + 1)], fill=255)
            paint_mask(cv, bm, BONE, seed + k)
            mask_outline(cv, bm)
    return cv


def draw_lintel():
    """Shrine-gate lintel: upswept top beam, tie beam, a plaque carrying the eclipse sigil."""
    w, h = 160, 46
    cv = Canvas(w, h)
    r = random.Random(61)
    m, d = mask_canvas(w, h)
    top = []
    for x in range(w):
        u = (x - w / 2) / (w / 2)
        top.append(int(8 - 7 * u ** 6))                 # ends sweep upward
    for x in range(w):
        d.line([(x, top[x]), (x, top[x] + 7)], fill=255)
    d.rectangle([14, 20, w - 15, 26], fill=255)          # tie beam
    d.rectangle([w // 2 - 10, 14, w // 2 + 10, 38], fill=255)   # plaque
    d.polygon([(w - 24, 20), (w - 15, 20), (w - 15, 26), (w - 20, 27)], fill=0)   # snapped end of the tie beam
    chip(m, r, 4)
    paint_mask(cv, m, BONE, 61)
    mask_outline(cv, m)
    draw_eclipse_sigil(cv, w // 2, 26, 5, K, K)
    for yy in range(23, 30):
        for xx in range(w // 2 - 3, w // 2 + 4):
            if (xx - w // 2) ** 2 + (yy - 26) ** 2 < 9:
                cv.set(xx, yy, K)
    crack(cv, m, 40, top[40] + 1, 8, r)
    crack(cv, m, 118, top[118] + 1, 7, r)
    for sx in (24, 50, 104, 132):
        vine(cv, sx, 27, math.pi / 2, r.randint(6, 18), r, gravity=0.35, leaf=0.15)
    return cv


def draw_rubble(seed):
    cv = Canvas(144, 144)
    r = random.Random(seed)
    for k in range(r.randint(5, 8)):
        m, d = mask_canvas(144, 144)
        cx = 72 + r.randint(-30, 30)
        s_ = r.randint(6, 14)
        by = 138 - r.randint(0, 6) - (s_ // 3 if k > 3 else 0)
        pts = [(cx - s_, by), (cx + s_, by), (cx + s_ - r.randint(0, 4), by - s_ + r.randint(0, 4)),
               (cx + r.randint(-3, 3), by - s_ - r.randint(0, 3)), (cx - s_ + r.randint(0, 4), by - s_ // 2)]
        d.polygon(pts, fill=255)
        paint_mask(cv, m, BONE, seed + k)
        mask_outline(cv, m)
        if r.random() < 0.5:
            crack(cv, m, cx, by - s_ + 2, s_, r)
    for _ in range(3):
        vine(cv, r.randint(40, 104), 138, -math.pi / 2 + r.uniform(-0.6, 0.6), r.randint(6, 16), r, leaf=0.3, branch=0.2)
    return cv


def draw_boulder(seed):
    """Fallen rock for the foot of the cliffs - faceted, outlined, cracked."""
    cv = Canvas(144, 144)
    r = random.Random(seed)
    m, d = mask_canvas(144, 144)
    cx, base = 72, 138
    pts = []
    for k in range(9):
        a = math.pi + k / 8 * math.pi
        rad = r.uniform(26, 44)
        pts.append((cx + math.cos(a) * rad * 1.3, base + min(0, math.sin(a) * rad * 1.1)))
    d.polygon(pts, fill=255)
    paint_mask(cv, m, STONE + [W], seed, bright=0.05)
    mask_outline(cv, m)
    for k in range(3):                                  # facet edges
        a = math.pi + r.uniform(0.3, 2.8)
        cv.line(cx + r.randint(-8, 8), base - r.randint(10, 26), int(cx + math.cos(a) * 40), int(base + math.sin(a) * 30), K)
    crack(cv, m, cx + r.randint(-10, 10), base - 40, 30, r)
    lichen(cv, m, r, 20)
    vine(cv, cx - 30, base - 2, -math.pi / 2 + 0.5, r.randint(15, 35), r, leaf=0.15)
    return cv


def draw_altar():
    cv = Canvas(144, 144)
    r = random.Random(71)
    m, d = mask_canvas(144, 144)
    d.rectangle([40, 112, 104, 138], fill=255)          # body
    d.polygon([(34, 103), (110, 103), (110, 112), (34, 112)], fill=255)   # overhanging slab
    d.rectangle([36, 134, 108, 138], fill=255)          # foot
    chip(m, r, 5)
    paint_mask(cv, m, BONE, 71)
    mask_outline(cv, m)
    for x in range(36, 109):
        cv.set(x, 112, K)
    for x in range(44, 101):                             # carved frieze
        cv.set(x, 117, G3)
        cv.set(x, 131, G3)
    for i, gx in enumerate(range(50, 96, 15)):
        tmp = Canvas(7, 9)
        for (a, b) in GLYPHS[(i * 3 + 1) % len(GLYPHS)]:
            tmp.line(a[0], a[1], b[0], b[1], W)
        for yy in range(9):
            for xx in range(7):
                if tmp.opaque(xx, yy):
                    cv.set(gx + xx, 120 + yy, K)
    crack(cv, m, 90, 104, 20, r)
    vine(cv, 40, 136, -math.pi / 2 + 0.2, 26, r, leaf=0.2)
    vine(cv, 108, 105, math.pi / 2, 14, r, gravity=0.3, leaf=0.2)
    return cv


# ═════════════════════════════════════════════════════════════════════════════════════════
#  SEA: swell, swash foam, wet sand, water
# ═════════════════════════════════════════════════════════════════════════════════════════
def draw_sea_water(frames=8):
    """64x64 tile: long broken swell lines (they scroll toward the shore in game) + glints."""
    w = h = 64
    r = random.Random(17)
    nA = ValueNoise(18, 4, 4)
    lines = [(r.randrange(h), r.random() * 6.28, r.randint(1, 3)) for _ in range(7)]
    out = []
    for f in range(frames):
        cv = Canvas(w, h)
        ph = f / frames * 2 * math.pi
        for y in range(h):
            for x in range(w):
                v = nA(x / 16.0, y / 16.0) * 0.5
                cv.set(x, y, dither_pick([SEA0, SEA1, SEA2], v, x, y))
        for (ly, p0, k) in lines:
            for x in range(w):
                t = x / w * 2 * math.pi
                yy = int(round(ly + math.sin(t * k + p0) * 2.5)) % h
                lit = math.sin(t * (k + 2) + p0 * 3 + ph)
                if lit > 0.1:
                    cv.set(x, yy, SEA3 if lit < 0.75 else SEA4)
                    if lit > 0.6:
                        cv.set(x, (yy + 1) % h, SEA2)
        for _ in range(5):                               # twinkling glints
            gx, gy = r.randrange(w), r.randrange(h)
            if math.sin(ph + gx) > 0.5:
                cv.set(gx, gy, L1)
        out.append(cv)
    return out


def draw_swell():
    """Transparent 64x32 tile with one broken crest line (repeats in v: a set of swells)."""
    w, h = 64, 32
    cv = Canvas(w, h)
    r = random.Random(23)
    for x in range(w):
        t = x / w * 2 * math.pi
        y = int(round(12 + math.sin(t * 2) * 1.5 + math.sin(t * 5 + 1) * 0.8))
        on = math.sin(t * 3 + 0.5) + math.sin(t * 7) * 0.5
        if on > -0.6:
            cv.set(x, y, L1 if on > 0.4 else SEA4)
            cv.set(x, y + 1, SEA3)
            if on > 0.8:
                cv.set(x, y - 1, W)
        if r.random() < 0.18:                            # spray left behind the crest
            cv.set(x, y + r.randint(2, 6), SEA3)
    return cv


def draw_swash(frames=8):
    """128x48 foam that runs up the beach: bright lacy leading edge at the TOP of the image,
    bubbles and dithered froth thinning out behind it; transparent elsewhere."""
    w, h = 128, 48
    out = []
    for f in range(frames):
        cv = Canvas(w, h)
        r = random.Random(100 + f)
        ph = f / frames * 2 * math.pi
        edge = []
        for x in range(w):
            t = x / w * 2 * math.pi
            edge.append(8 + 2.5 * math.sin(t * 3 + ph) + 1.5 * math.sin(t * 7 - ph * 2) + 1.0 * math.sin(t * 13 + ph))
        for x in range(w):
            e = int(round(edge[x]))
            for y in range(e, h):
                d_ = (y - e) / (h - e)
                dens = (1 - d_) ** 1.6
                if bayer(x, y) < dens * 0.85:
                    cv.set(x, y, L1 if d_ < 0.12 else (SEA4 if d_ < 0.4 else SEA3))
            cv.set(x, e, W)
            cv.set(x, e - 1, L1 if (x + f) % 3 else W)
            if x % 2:
                cv.set(x, e + 1, W)
        for _ in range(40):                              # bubbles: little rings
            bx, by = r.randrange(w), r.randrange(12, h - 4)
            rad = r.choice((1, 1, 2))
            for a in range(0, 360, 45 if rad == 1 else 30):
                tt = math.radians(a)
                cv.set((bx + int(round(math.cos(tt) * rad))) % w, by + int(round(math.sin(tt) * rad)), L1)
        out.append(cv)
    return out


def draw_wet_sand():
    """Dark, glossy beach just above the waterline; dithers away toward the dry ground (top)."""
    w = h = 32
    cv = Canvas(w, h)
    r = random.Random(29)
    n = ValueNoise(30, 4, 4)
    for y in range(h):
        t = y / h                     # 0 = top (dry side) ... 1 = waterline
        for x in range(w):
            if bayer(x, y) > t * 1.5:
                continue
            v = n(x / 8.0, y / 8.0) * 0.6
            cv.set(x, y, dither_pick([K, SEA0, SEA1, D3], v, x, y))
    for _ in range(10):
        gx, gy = r.randrange(w), r.randrange(h // 2, h)
        cv.set(gx, gy, SEA4)
    return cv


def draw_medallion(seed=91):
    """Carved bone-stone medallion an inventory item rests on: rune-notched rim,
    a recessed pale face (so dark items like the bow still read), cracks and a vine."""
    cv = Canvas(144, 144)
    r = random.Random(seed)
    m, d = mask_canvas(144, 144)
    c, R = 72, 62
    d.ellipse([c - R, c - R, c + R, c + R], fill=255)
    chip(m, r, 5, (2, 5))
    paint_mask(cv, m, BONE, seed, vgrad=0.2)
    mask_outline(cv, m)
    mp = m.load()
    face = (196, 191, 182)
    for y in range(144):                                   # recessed face
        for x in range(144):
            dd = math.hypot(x - c, y - c)
            if dd < R - 13 and mp[x, y]:
                v = 0.7 - (x - c + y - c) / (4 * R) + (bayer(x, y) - 0.5) * 0.12
                cv.set(x, y, flat_pick([G4, (170, 167, 162), face, (214, 209, 200)], v, x, y))
    for a in range(0, 360, 2):                              # carved rings
        t = math.radians(a)
        for rr, col in ((R - 13, K), (R - 12, G3), (R - 4, G3)):
            cv.set(int(round(c + math.cos(t) * rr)), int(round(c + math.sin(t) * rr)), col)
    for k in range(12):                                     # rune notches on the rim
        t = k / 12 * 2 * math.pi + 0.13
        x0, y0 = c + math.cos(t) * (R - 10), c + math.sin(t) * (R - 10)
        x1, y1 = c + math.cos(t) * (R - 5), c + math.sin(t) * (R - 5)
        cv.line(int(x0), int(y0), int(x1), int(y1), K)
        if k % 3 == 0:
            cv.set(int(x1), int(y1) - 1, EMB1)
    crack(cv, m, c + 30, c - 50, 22, r)
    crack(cv, m, c - 40, c + 20, 12, r)
    lichen(cv, m, r, 10)
    vine(cv, c - 40, c + 48, -math.pi / 4, 26, r, leaf=0.15)
    return cv


HANDSKIN = [G3, G4, (170, 170, 168), L1, (212, 212, 210)]


def draw_right_hand_grip():
    """Right hand seen from behind, fist closed around a lantern's bail handle. The fist sits
    up-left and the forearm runs out of the bottom-right corner (it continues off screen).
    Matches the left (bow) hand: flat pale skin, black outline, a wine wrap at the wrist."""
    cv = Canvas(144, 144)
    m, d = mask_canvas(144, 144)
    d.polygon([(40, 44), (62, 36), (144, 104), (144, 144), (112, 144)], fill=255)      # forearm
    d.rounded_rectangle([16, 16, 58, 50], radius=8, fill=255)                          # back of the hand
    for k in range(4):                                                                 # knuckle bumps
        d.ellipse([16 + k * 10, 10, 28 + k * 10, 22], fill=255)
    for k in range(4):                                                                 # curled fingers
        d.rounded_rectangle([17 + k * 10, 28, 26 + k * 10, 56], radius=4, fill=255)
    d.ellipse([6, 24, 26, 48], fill=255)                                               # thumb across the front
    paint_mask(cv, m, HANDSKIN, 13, grain=0.08, vgrad=0.1)
    mask_outline(cv, m)
    for k in range(4):
        x0 = 17 + k * 10
        for y in range(30, 56):                                                        # gaps between fingers
            cv.set(x0 + 9, y, K)
        cv.line(x0 + 2, 40, x0 + 6, 40, G3)                                            # middle joint crease
        cv.line(x0 + 2, 53, x0 + 6, 53, G3)                                            # fingertip curling under
        cv.set(x0 + 4, 14, W); cv.set(x0 + 5, 14, W)                                   # knuckle highlight
        cv.set(x0 + 4, 21, G3); cv.set(x0 + 6, 21, G3)
    for y in range(28, 46):                                                            # thumb edge + nail
        cv.set(26 - (y - 28) // 6, y, K)
    cv.rect(11, 29, 15, 33, (230, 226, 220)); cv.line(11, 34, 15, 34, G3)
    for k in range(8):                                                                 # wine wrap at the wrist
        cv.line(56 + k, 48 + k, 72 + k, 40 + k, WINE if k % 3 else BLOOD)
    cv.line(62, 62, 72, 74, K)                                                         # old scar
    cv.line(63, 62, 73, 74, BLOOD)
    for a in range(200, 341, 4):                                                       # bail handle over the fist
        t = math.radians(a)
        cv.set(int(37 + math.cos(t) * 22), int(18 + math.sin(t) * 12), RUST[3])
        cv.set(int(37 + math.cos(t) * 22), int(19 + math.sin(t) * 12), K)
    for y in range(52, 60):                                                            # ...and out of the bottom
        cv.set(36, y, RUST[3]); cv.set(37, y, K)
    return cv


def draw_hanging_lantern(f, frames=6):
    """Lantern with a bail handle on top; drawn hanging from the top-centre so it can pivot."""
    cv = Canvas(144, 144)
    for a in range(180, 361, 3):                                                       # bail handle
        t = math.radians(a)
        cv.set(int(72 + math.cos(t) * 13), int(16 + math.sin(t) * 14), RUST[3])
        cv.set(int(72 + math.cos(t) * 13), int(17 + math.sin(t) * 14), K)
    cv.set(72, 2, RUST[4]); cv.set(72, 3, RUST[4])
    draw_lantern_body(cv, 72, 10, f, frames)
    return cv


def draw_column_tex():
    """Wrap-around texture for the round 3D shrine columns: pale, cracked, vine-wound,
    two rusted iron bands. Tiles horizontally; v spans the full column height."""
    w, h = 64, 160
    cv = Canvas(w, h)
    r = random.Random(41)
    n = ValueNoise(41, 8, 10)
    for y in range(h):
        for x in range(w):
            v = 0.72 + (n(x / 6.0, y / 6.0) - 0.5) * 0.3 - (y / h) * 0.12
            cv.set(x, y, flat_pick([G3, G4, (170, 167, 162), L1, (224, 220, 212)], v, x, y))
    for by in (int(h * 0.22), int(h * 0.78)):
        for x in range(w):
            cv.set(x, by, RUST[3]); cv.set(x, by + 1, RUST[2]); cv.set(x, by + 2, K)
    for _ in range(5):
        x, y = r.randrange(w), r.randrange(h)
        for _ in range(r.randint(12, 34)):
            cv.set(x % w, y % h, K)
            cv.set((x - 1) % w, y % h, W)
            y += 1
            x += r.choice((-1, 0, 0, 1))
    for _ in range(3):
        vine(cv, r.randrange(w), h - 1, -math.pi / 2 + r.uniform(-0.7, 0.7), r.randint(60, 140), r,
             gravity=-0.02, leaf=0.2, branch=0.1, wrap=(w, h))
    for _ in range(18):
        x, y = r.randrange(w), r.randrange(h)
        for _ in range(r.randint(2, 4)):
            cv.set((x + r.randint(-1, 1)) % w, min(h - 1, max(0, y + r.randint(-1, 1))), G3)
    return cv


def draw_ash_pile(f, frames=4):
    """What a Gloomer leaves: a low heap of black ash, bone shards, a few dying embers."""
    cv = Canvas(144, 144)
    r = random.Random(7)
    m, d = mask_canvas(144, 144)
    d.ellipse([30, 118, 114, 146], fill=255)
    d.ellipse([46, 108, 98, 138], fill=255)
    mp = m.load()
    for y in range(100, 144):
        for x in range(20, 124):
            if mp[x, y]:
                v = 0.25 + (bayer(x, y) - 0.5) * 0.3 + (138 - y) / 90
                cv.set(x, y, dither_pick([K, D1, D2, D3, G1], v, x, y))
    mask_outline(cv, m)
    for _ in range(6):                                                                  # bone shards
        x, y = r.randint(40, 100), r.randint(114, 130)
        ln = r.randint(4, 9)
        a = r.uniform(-0.6, 0.6)
        cv.line(x, y, int(x + math.cos(a) * ln), int(y + math.sin(a) * ln), L1)
    for k in range(5):                                                                  # its teeth
        cv.set(60 + k * 4, 122, W); cv.set(60 + k * 4, 123, G4)
    rr = random.Random(100 + f)
    for _ in range(9):
        x, y = rr.randint(38, 106), rr.randint(112, 134)
        if mp[x, y]:
            cv.set(x, y, EMB2 if rr.random() < 0.4 else EMB1)
    for y in range(60, 112):                                                            # thin smoke
        t = (112 - y) / 52
        x = 72 + int(math.sin(y / 8.0 + f / frames * 6.28) * (2 + t * 6))
        if bayer(x, y) < 0.45 * (1 - t):
            cv.set(x, y, G2)
    return cv


# ═════════════════════════════════════════════════════════════════════════════════════════
def main():
    for i in range(3):
        save(draw_cliff_face(100 + i), 'cliff', 'face', f'{i}.png')
    for i in range(2):
        save(draw_cliff_top(200 + i), 'cliff', 'top', f'{i}.png')
    save(draw_vine_curtain(250), 'cliff', 'vines', '0.png')

    for i, cv in enumerate(draw_water()):
        save(cv, 'ocean', 'water', f'{i}.png')
    for i, cv in enumerate(draw_foam()):
        save(cv, 'ocean', 'foam', f'{i}.png')
    save(draw_wood(), 'ocean', 'wood.png')
    save(draw_boat(), 'ocean', 'boat.png')

    save(draw_bricks(301), 'temple', 'stone.png')
    save(draw_bricks(302, vines=True), 'temple', 'stone_vine.png')
    save(draw_flagstones(), 'temple', 'floor.png')
    for n in range(4):
        save(draw_door(n), 'temple', 'door', f'{n}.png')
    save(draw_brazier(False), 'temple', 'brazier_cold', '0.png')
    for f in range(8):
        save(draw_brazier(True, f, 8), 'temple', 'brazier_lit', f'{f}.png')
    save(draw_stone_lantern(False), 'path_lantern', 'cold', '0.png')
    for f in range(4):
        save(draw_stone_lantern(True, f, 4), 'path_lantern', 'lit', f'{f}.png')

    for v in range(3):
        save(draw_lantern_stone(v, 0), 'lantern_stone', str(v), 'dormant', '0.png')
        for f in range(8):  # ring burst: bright flash decaying to the idle glow
            save(draw_lantern_stone(v, 1.0 - 0.6 * (f / 7), f, 8), 'lantern_stone', str(v), 'ring', f'{f}.png')
        for f in range(6):  # lit idle pulse
            g = 0.35 + 0.15 * math.sin(f / 6 * 2 * math.pi)
            save(draw_lantern_stone(v, g, f, 6), 'lantern_stone', str(v), 'lit', f'{f}.png')

    for f in range(6):
        save(draw_campfire(f, 6), 'campfire', f'{f}.png')
    for f in range(8):
        save(draw_cartographer(f, 8), 'cartographer', f'{f}.png')

    for i in range(3):
        save(draw_vine_hang(400 + i), 'decal', 'vine_hang', f'{i}.png')
    for i in range(2):
        save(draw_vine_climb(500 + i), 'decal', 'vine_climb', f'{i}.png')

    for f in range(6):
        save(draw_held_lantern(f, 6), 'items', 'held_lantern', f'{f}.png')
    icon = Canvas(144, 144)
    draw_lantern_body(icon, 72, 40, 0, 6)
    save(icon, 'items', 'icon_lantern.png')
    save(draw_held_map(), 'items', 'held_map.png')
    save(draw_icon_map(), 'items', 'icon_map.png')
    for f in range(6):
        save(draw_ember(f, 6), 'items', 'ember', f'{f}.png')

    # shrine
    for i in range(3):
        save(draw_wall_panel(600 + i, 220), 'shrine', 'wall_long', f'{i}.png')
    for i in range(3):
        save(draw_wall_panel(620 + i, 84), 'shrine', 'wall_short', f'{i}.png')
    for i in range(3):
        save(draw_column(640 + i, 1.0), 'shrine', 'column', f'{i}.png')
    for i in range(3):
        save(draw_column(650 + i, 0.4 + i * 0.15, broken=True), 'shrine', 'column_broken', f'{i}.png')
    save(draw_lintel(), 'shrine', 'lintel.png')
    for i in range(3):
        save(draw_rubble(660 + i), 'shrine', 'rubble', f'{i}.png')
    save(draw_altar(), 'shrine', 'altar.png')
    for i in range(3):
        save(draw_boulder(680 + i), 'cliff', 'boulder', f'{i}.png')
    # sea
    for i, cv in enumerate(draw_sea_water()):
        save(cv, 'ocean', 'sea', f'{i}.png')
    save(draw_swell(), 'ocean', 'swell.png')
    for i, cv in enumerate(draw_swash()):
        save(cv, 'ocean', 'swash', f'{i}.png')
    save(draw_wet_sand(), 'ocean', 'wet_sand.png')

    save(draw_medallion(), 'items', 'medallion.png')
    save(draw_right_hand_grip(), 'items', 'right_hand_grip.png')
    for f in range(6):
        save(draw_hanging_lantern(f, 6), 'items', 'hanging_lantern', f'{f}.png')
    save(draw_column_tex(), 'shrine', 'column_tex.png')
    for f in range(4):
        save(draw_ash_pile(f, 4), 'gloomer_ash', f'{f}.png')

    print(f'wrote {len(WRITTEN)} files')
    if '--sheet' in sys.argv:
        contact_sheet(sys.argv[sys.argv.index('--sheet') + 1])


def contact_sheet(path):
    groups = [
        ('cliff/face/0', 'cliff/face/1', 'cliff/top/0', 'cliff/vines/0', 'ocean/wood', 'ocean/boat'),
        ('temple/stone', 'temple/stone_vine', 'temple/floor', 'temple/door/0', 'temple/door/3', 'decal/vine_hang/0'),
        ('temple/brazier_cold/0', 'temple/brazier_lit/0', 'path_lantern/cold/0', 'path_lantern/lit/1', 'campfire/0', 'decal/vine_climb/0'),
        ('lantern_stone/0/dormant/0', 'lantern_stone/1/ring/0', 'lantern_stone/2/lit/2', 'cartographer/0', 'items/held_lantern/0', 'items/held_map'),
        ('items/icon_lantern', 'items/icon_map', 'items/ember/0', 'ocean/water/0', 'ocean/foam/0', 'lantern_stone/1/dormant/0'),
        ('shrine/wall_long/0', 'shrine/wall_short/0', 'shrine/column/0', 'shrine/column_broken/1', 'shrine/lintel', 'shrine/altar'),
        ('shrine/rubble/0', 'cliff/boulder/0', 'ocean/sea/0', 'ocean/swell', 'ocean/swash/0', 'ocean/wet_sand'),
    ]
    cell = 220
    sheet = Image.new('RGBA', (cell * 6, cell * len(groups)), (24, 22, 26, 255))
    for r_, row in enumerate(groups):
        for c_, name in enumerate(row):
            im = Image.open(os.path.join(ROOT, name + '.png')).convert('RGBA')
            if im.width < 100:   # tile small textures 2x2 so seams are visible
                t = Image.new('RGBA', (im.width * 2, im.height * 2))
                for i in range(2):
                    for j in range(2):
                        t.paste(im, (i * im.width, j * im.height))
                im = t
            s = max(1, min((cell - 8) // im.width, (cell - 8) // im.height))
            if im.width >= 144:
                im = im.crop(im.getbbox() or (0, 0, im.width, im.height))
                s = max(1, min((cell - 8) // im.width, (cell - 8) // im.height))
            im = im.resize((im.width * s, im.height * s), Image.NEAREST)
            sheet.alpha_composite(im, (c_ * cell + (cell - im.width) // 2, r_ * cell + (cell - im.height) // 2))
    sheet.save(path)
    print('sheet:', path)


if __name__ == '__main__':
    main()
