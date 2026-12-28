"""
ui.py  -  Everything drawn on the glass.

  Pic        one picture at whole-pixel scale, hung from a corner of the screen
  text()     the original hand-cut capitals, now with lower case for people who speak quietly
  Hud        light, breath, voice, embers, grain, foes' stance (a dither matrix that fills), bosses
  Talk       dialogue with choices, driven by generator scripts
  Panel      the one list-menu every screen is made from
  Ring       the open hand (Tab)
"""
import math
import random
import re

import numpy as np
from PIL import Image, ImageDraw
from panda3d.core import Point2, Vec3, TransparencyAttrib
from ursina import camera, mouse, window

import pixel_ui as pu
from pixel_ui import BAYER, FONT, _G, bayer, build_keycap, build_panel, build_title, build_vignette, lerp_rgb

from .gfx import pil_to_tex, unit_quad
from .state import CHARMS, ITEMS, WEAPONS

_L = {
    'a': ".....|.....|.###.|....#|.####|#...#|.####", 'b': "#....|#....|####.|#...#|#...#|#...#|####.", 'c': "....|....|.###|#...|#...|#...|.###",
    'd': "....#|....#|.####|#...#|#...#|#...#|.####", 'e': ".....|.....|.###.|#...#|#####|#....|.###.", 'f': ".##|#..|###|#..|#..|#..|#..",
    'g': ".....|.....|.####|#...#|#...#|#...#|.####|....#|.###.", 'h': "#...|#...|###.|#..#|#..#|#..#|#..#", 'i': "#|.|#|#|#|#|#",
    'j': ".#|..|.#|.#|.#|.#|.#|.#|#.", 'k': "#...|#...|#..#|#.#.|##..|#.#.|#..#", 'l': "#.|#.|#.|#.|#.|#.|.#",
    'm': ".....|.....|####.|#.#.#|#.#.#|#.#.#|#.#.#", 'n': "....|....|###.|#..#|#..#|#..#|#..#", 'o': ".....|.....|.###.|#...#|#...#|#...#|.###.",
    'p': ".....|.....|####.|#...#|#...#|#...#|####.|#....|#....", 'q': ".....|.....|.####|#...#|#...#|#...#|.####|....#|....#", 'r': "...|...|#.#|##.|#..|#..|#..",
    's': "....|....|.###|#...|.##.|...#|###.", 't': ".#.|.#.|###|.#.|.#.|.#.|..#", 'u': "....|....|#..#|#..#|#..#|#..#|.###",
    'v': ".....|.....|#...#|#...#|#...#|.#.#.|..#..", 'w': ".....|.....|#...#|#.#.#|#.#.#|#.#.#|.#.#.", 'x': "...|...|#.#|#.#|.#.|#.#|#.#",
    'y': "....|....|#..#|#..#|#..#|#..#|.###|...#|.##.", 'z': "....|....|####|...#|.##.|#...|####", '%': "#...#|#..#.|...#.|..#..|.#...|.#..#|#...#",
    '*': "...|#.#|.#.|#.#|...|...|...", '=': "...|...|###|...|###|...|...", '~': ".....|.....|.#..#|#.##.|.....|.....|.....", '<': "..#|.#.|#..|.#.|..#|...|...", '>': "#..|.#.|..#|.#.|#..|...|...",
}
_SH = {}
for _c, _r in {**_G, **_L}.items():
    _rows = _r.split('|')
    _SH[_c] = (len(_rows[0]), [(x, y) for y, r in enumerate(_rows) for x, c in enumerate(r) if c == '#'])
_G2 = {}
INKS = {'bone': ((240, 235, 224), (176, 170, 160)), 'ember': ((255, 214, 140), (224, 112, 44)), 'dim': ((156, 152, 146), (112, 109, 106)), 'faint': ((96, 93, 92), (70, 68, 68)),
        'wine': ((206, 60, 82), (140, 24, 46)), 'black': ((22, 18, 16), (22, 18, 16)), 'white': ((255, 255, 255), (232, 230, 224))}


def _glyph(ch, style):
    k = (ch, style)
    if k not in _G2:
        w, pts = _SH.get(ch) or _SH.get(ch.upper()) or _SH['?']
        a, b = INKS[style]
        im = Image.new('RGBA', (w + 2, 12), (0, 0, 0, 0))
        px = im.load()
        s = {(x + 1, y + 1) for x, y in pts}
        if style != 'black':
            for x, y in s:
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1)):
                    q = (x + dx, y + dy)
                    if q not in s and 0 <= q[0] < w + 2 and q[1] < 12:
                        px[q] = (0, 0, 0, 225)
        for x, y in s:
            px[x, y] = lerp_rgb(a, b, min(1, y / 7)) + (255,)
        _G2[k] = im
    return _G2[k]


def tw(s):
    return sum(4 if c == ' ' else (_SH.get(c) or _SH.get(c.upper()) or _SH['?'])[0] + 1 for c in s) + 2


def wrap(s, w):
    out = []
    for para in s.split('\n'):
        line = ''
        for word in para.split(' '):
            t = (line + ' ' + word) if line else word
            if tw(t) > w and line:
                out.append(line)
                line = word
            else:
                line = t
        out.append(line)
    return out


def put(img, x, y, s, style='bone', n=None):
    """Draw a line of text onto an image; n = how many letters are out so far."""
    for i, c in enumerate(s):
        if n is not None and i >= n:
            break
        if c == ' ':
            x += 4
            continue
        g = _glyph(c, style)
        img.alpha_composite(g, (int(x), int(y))) if x >= 0 and y >= 0 and x + g.width <= img.width and y + g.height <= img.height else None
        x += g.width - 1
    return x


def text(s, style='bone'):
    im = Image.new('RGBA', (max(3, tw(s)), 12), (0, 0, 0, 0))
    put(im, 0, 0, s, style)
    return im


def slab(w, h, seed=1, alpha=236, border=True):
    """Ash-stone, torn at the edges."""
    y, x = np.mgrid[0:h, 0:w]
    B = (np.array(BAYER)[y % 4, x % 4] + .5) / 16
    e = np.minimum(np.minimum(x, w - 1 - x) / 7.0, np.minimum(y, h - 1 - y) / 5.0)
    rag = (np.sin(y * 1.7 + seed) + np.sin(x * .9 + seed * 2) + np.sin(y * .6)) * .1
    on = e + rag > B * .9 + .04
    v = 13 + 5 * np.sin(x * .05 + y * .13 + seed) * (B - .5) * 2
    a = np.zeros((h, w, 4), np.uint8)
    a[..., 0], a[..., 1], a[..., 2], a[..., 3] = v, v - 1, v + 1, np.where(on, alpha, 0)
    im = Image.fromarray(a, 'RGBA').copy()
    if border:
        d = im.load()
        r = random.Random(seed)
        for yy in (4, h - 5):
            for xx in range(12, w - 12):
                if (xx // 9 + yy) % 7 and r.random() < .93:
                    d[xx, yy] = (120, 115, 108, 255)
    return im


_ic = {}


def icon(name, size=None):
    if name is None:
        return None
    k = (name, size)
    if k not in _ic:
        try:
            im = Image.open(f'assets/icons/{name}.png').convert('RGBA')
        except OSError:
            im = Image.open('assets/icons/grain.png').convert('RGBA')
        if size:
            im = im.resize((size, size), Image.NEAREST)
        _ic[k] = im
    return _ic[k]


class Pic:
    """ax, ay: which point of the screen (0..1); x, y: offset in UI pixels; ox, oy: which point of the picture."""
    all = []

    def __init__(self, ax=.5, ay=.5, x=0, y=0, ox=.5, oy=.5, sort=50, img=None):
        self.np = camera.ui.attachNewNode('pic')
        self.q = unit_quad().copyTo(self.np)
        self.q.setY(-.5)
        self.np.setTransparency(TransparencyAttrib.MAlpha)
        self.np.setBin('fixed', sort)
        self.np.setDepthTest(False)
        self.np.setDepthWrite(False)
        self.np.setTwoSided(True)
        self.np.setShaderOff(1)
        self.np.setLightOff(1)
        self.ax, self.ay, self.x, self.y, self.ox, self.oy = ax, ay, x, y, ox, oy
        self.w = self.h = 1
        self.mul = 1.0
        self.on = True
        self.a = 1.0
        if img is not None:
            self.set(img)
        else:
            self.np.hide()
        Pic.all.append(self)

    def set(self, img):
        if img is None:
            self.np.hide()
            self.on = False
            return
        self.q.setTexture(pil_to_tex(img), 10)
        self.w, self.h = img.size
        self.show()
        self.place()

    def place(self, x=None, y=None):
        if x is not None:
            self.x = x
        if y is not None:
            self.y = y
        W, H = window.size
        k = pu.ui_scale()
        w, h = self.w * self.mul, self.h * self.mul
        px = round(self.ax * W + (self.x - self.ox * w) * k) + w * k / 2
        py = round(self.ay * H + (self.y - self.oy * h) * k) + h * k / 2
        self.np.setPos((px - W / 2) / H, (py - H / 2) / H, 0)
        self.np.setScale(w * k / H, h * k / H, 1)

    def show(self, on=True):
        self.on = on
        self.np.show() if on else self.np.hide()

    def alpha(self, a):
        if abs(a - self.a) > .01:
            self.a = a
            self.np.setColorScale(1, 1, 1, max(0, min(1, a)))

    def remove(self):
        self.np.removeNode()
        if self in Pic.all:
            Pic.all.remove(self)


def screen():
    k = pu.ui_scale()
    return int(window.size[0] / k), int(window.size[1] / k)


# ── the HUD ─────────────────────────────────────────────────────────────────────────────────
def gauge(w, h, k, ghost, top, bot, low=False, back=(12, 11, 13)):
    """A strip of light.  What has been spent goes out dot by dot, in the Order's own order."""
    im = Image.new('RGBA', (w + 4, h + 4), (0, 0, 0, 0))
    a = np.zeros((h + 4, w + 4, 4), np.uint8)
    a[1:-1, :, 3] = 255
    a[:, 1:-1, 3] = 255
    a[1:-1, 1:-1, :3] = (92, 88, 84)
    a[2:-2, 2:-2, :3] = back
    y, x = np.mgrid[0:h, 0:w]
    B = (np.array(BAYER)[y % 4, x % 4] + .5) / 16
    f = x / w
    on = f < k - (B * .045 if k < 1 else 0)
    gh = (f < ghost) & ~on
    t = (y / max(1, h - 1))[..., None]
    col = np.array(top) * (1 - t) + np.array(bot) * t
    b = a[2:-2, 2:-2]
    b[..., :3] = np.where(on[..., None], col, np.where((gh & (B < .6))[..., None], np.array((120, 16, 38)), b[..., :3]))
    im = Image.fromarray(a, 'RGBA').copy()
    return im


def matrix(k, broken=False, locked=False):
    """The 4x4 threshold matrix: a stance fills in the order dots are lit."""
    im = Image.new('RGBA', (15, 15), (0, 0, 0, 0))
    d = im.load()
    n = 16 if broken else int(k * 16 + .001)
    for j in range(4):
        for i in range(4):
            v = BAYER[j][i] < n
            c = (255, 206, 120, 255) if broken else (238, 232, 220, 255) if v else (24, 22, 24, 200)
            for a in range(3):
                for b in range(3):
                    if a < 2 and b < 2:
                        d[1 + i * 3 + a, 1 + j * 3 + b] = c
    if locked:
        for q in range(4):
            for x, y in ((q, 0), (14 - q, 0), (q, 14), (14 - q, 14), (0, q), (14, q), (0, 14 - q), (14, 14 - q)):
                d[x, y] = (224, 112, 44, 255) if q < 3 else (0, 0, 0, 0)
    return im


def strip(w, h, k, ghost, top, bot):
    """A gauge between two bone caps, ruled above and below with the broken line."""
    g_ = gauge(w, h, k, ghost, top, bot)
    im = Image.new('RGBA', (w + 10, h + 4), (0, 0, 0, 0))
    d = im.load()
    g_ = g_.crop((1, 1, w + 3, h + 3))
    im.alpha_composite(g_, (4, 1))
    c = (h + 3) / 2
    for side in (4, w + 5):
        for y in range(h + 4):
            r = int(3.2 - abs(y - c) * 3.2 / (c + .6))
            for x in range(-r, r + 1):
                if 0 <= side + x < im.width:
                    d[side + x, y] = (214, 206, 192, 255) if abs(x) < r else (60, 56, 54, 255)
    return im


def flame(im, x, y, lit):
    d = im.load()
    for dy in range(-5, 6):
        r = 3 - abs(dy) * .55 if dy > -2 else 2.4 - (abs(dy) - 1) * .5
        for dx in range(-4, 5):
            if abs(dx) <= r and 0 <= y + dy < im.height and 0 <= x + dx < im.width:
                edge = abs(dx) > r - 1
                d[x + dx, y + dy] = ((224, 100, 36, 255) if edge else (255, 214, 140, 255) if dy > -1 else (246, 150, 66, 255)) if lit else ((96, 92, 88, 255) if edge else (18, 16, 18, 255))


def slate(w, h, right=False):
    """Ash-stone that comes apart towards the middle of the screen, ruled along the bottom."""
    y, x = np.mgrid[0:h, 0:w]
    if right:
        x = w - 1 - x
    B = (np.array(BAYER)[y % 4, x % 4] + .5) / 16
    on = np.minimum((w - x) / min(60, w * .4), (y + 2) / 6) > B
    a = np.zeros((h, w, 4), np.uint8)
    a[..., 0], a[..., 1], a[..., 2], a[..., 3] = 10, 9, 11, np.where(on, 208, 0)
    ln = ((x // 5) % 5 > 0) & (x < w - 24) & (y == h - 1)
    a[ln] = (120, 116, 110, 255)
    return Image.fromarray(a, 'RGBA').copy()


class Hud:
    def __init__(self, ui):
        self.ui, self.g = ui, ui.g
        self.redact = set()
        self.plate = Pic(0, 0, 4, 6, 0, 0, sort=48)         # a torn dark slab, so it reads over anything
        self.wp = Pic(0, 0, 8, 10, 0, 0, sort=51)
        self.belt = Pic(.5, 1, 0, -26, .5, 1, sort=52)          # every weapon you have, and its number
        self.belt_t = 0.0
        self.hp = Pic(0, 0, 74, 41, 0, 0)
        self.st = Pic(0, 0, 74, 32, 0, 0)
        self.sc = Pic(0, 0, 74, 23, 0, 0)
        self.fl = Pic(0, 0, 73, 8, 0, 0)
        self.gr = Pic(1, 0, -10, 10, 1, 0)
        self.dot = Pic(.5, .5, 0, 0, sort=40)
        im = Image.new('RGBA', (3, 3), (0, 0, 0, 0))
        im.putpixel((1, 1), (240, 235, 224, 255))
        for q in ((0, 1), (2, 1), (1, 0), (1, 2)):
            im.putpixel(q, (0, 0, 0, 150))
        self.dot.set(im)
        self.arc = Pic(.5, .5, 0, 0, sort=41)
        self.tags = [(Pic(.5, .5, sort=41), Pic(.5, .5, sort=41)) for _ in range(5)]
        self.boss_name = Pic(.5, 1, 0, -10, .5, 1)
        self.boss_bars = [Pic(.5, 1, 0, -29, .5, 1), Pic(.5, 1, 0, -42, .5, 1)]
        self.boss_post = [Pic(.5, 1, 150, -26, .5, 1), Pic(.5, 1, 150, -41, .5, 1)]
        self.keys = {}
        self.ghost = 1.0
        self.bghost = [1.0, 1.0]
        self.grain_shown = 0
        self.pk = {}
        self.vis = 1.0
        self.bosses = []

    def poke(self, k):
        self.pk[k] = .5

    def draw(self, key, val, pic, fn):
        if self.keys.get(key) != val:
            self.keys[key] = val
            pic.set(fn())

    def update(self, dt):
        g, p, st = self.g, self.g.p, self.g.st
        want = g.mode in ('play',) and not g.quiet
        every = [self.plate, self.hp, self.st, self.sc, self.wp, self.fl, self.gr, self.dot]
        if not want:
            for q in every + [self.belt, self.arc, self.boss_name] + self.boss_bars + self.boss_post + [t for a in self.tags for t in a]:
                q.show(False)
            return
        for q in every:
            q.show()
        for k in list(self.pk):
            self.pk[k] -= dt
            if self.pk[k] <= 0:
                del self.pk[k]
        k = max(0, p.hp / st.max_hp)
        self.ghost = k if self.ghost < k else max(k, self.ghost - dt * .35) if p.hurt_t > .6 else self.ghost
        w = min(210, int(96 + st.max_hp * .34))
        self.draw('plate', w, self.plate, lambda: slate(w + 104, 58))
        R = self.redact
        black = lambda w_, h_: gauge(w_, h_, 0, 0, (0, 0, 0), (0, 0, 0), back=(0, 0, 0))   # noqa: E731
        q = int(k * w)
        beat = k < .28 and int(g.clock * 5) % 2
        self.draw('hp', (q, int(self.ghost * w), w, beat, 'hp' in R), self.hp, lambda: black(w, 8) if 'hp' in R else strip(w, 8, k, self.ghost, (255, 250, 238), (226, 120, 66) if beat else (198, 190, 176)))
        w2 = min(180, int(60 + st.max_st * .4))
        k2 = max(0, p.breath / st.max_st)
        self.draw('st', (int(k2 * w2), w2, 'breath' in R), self.st, lambda: black(w2, 4) if 'breath' in R else strip(w2, 5, k2, 0, (236, 150, 70), (170, 74, 26)))
        w3 = min(150, int(40 + st.max_scream * .4))
        k3 = p.scream / st.max_scream
        fl = 'scream' in self.pk and int(g.clock * 14) % 2
        cost = WEAPONS[p.weapon]['art_cost'] / st.max_scream
        ok = k3 >= cost

        def scr():
            if 'scream' in R:
                return black(w3, 3)
            im = strip(w3, 5, k3, 0, (236, 96, 60) if fl else (206, 44, 70) if ok else (110, 26, 42), (120, 16, 38))
            x = 5 + int(cost * w3)                            # how much of it the weapon's art will ask for
            if 5 < x < w3 + 4:
                for y in range(0, 9):
                    im.putpixel((x, y), (238, 232, 220, 255) if ok else (130, 124, 118, 255))
            return im
        self.draw('sc', (int(k3 * w3), w3, fl, ok, p.weapon, 'scream' in R), self.sc, scr)

        def weap():
            """The one in your hand, on its medallion; the other one waiting behind it."""
            from .satchel import medal
            im = Image.new('RGBA', (66, 62), (0, 0, 0, 0))
            o = st.slots[1 - st.slot]
            if o:
                im.alpha_composite(medal(28, 'on'), (38, 34))
                b = icon(o, 16).copy()
                im.alpha_composite(b, (44, 40))
            im.alpha_composite(medal(50, 'on'), (0, 6))
            im.alpha_composite(icon(p.weapon, 32), (9, 15))
            if o:
                t = text('X', 'dim')
                im.alpha_composite(t, (56, 22))
            return im
        self.draw('wp', (p.weapon, st.slots[1 - st.slot]), self.wp, weap)

        def belt():
            from .satchel import medal
            from .state import WEAPON_KEYS
            im = Image.new('RGBA', (len(WEAPON_KEYS) * 32 + 8, 48), (0, 0, 0, 0))
            for i, w in enumerate(WEAPON_KEYS):
                x, own, on = 4 + i * 32, w in st.weapons, w == p.weapon
                im.alpha_composite(medal(28, 'chosen' if on else 'on') if own else medal(28, 'empty'), (x + 1, 2 if on else 6))
                if own:
                    im.alpha_composite(icon(w, 18), (x + 6, 7 if on else 11))
                t = text(str(i + 1), 'ember' if on else 'bone' if own else 'faint')
                im.alpha_composite(t, (x + 15 - t.width // 2, 36))
            return im
        self.belt_t = max(0, self.belt_t - dt)
        if self.belt_t > 0:
            self.draw('belt', (p.weapon, tuple(sorted(st.weapons))), self.belt, belt)
            self.belt.show()
            self.belt.alpha(self.belt_t / .3)
            self.belt.place(0, -62 if self.boss_bars[0].on else -26)
        else:
            self.belt.show(False)

        def flask():
            """One small fire for each."""
            n = st.flask_max
            im = Image.new('RGBA', (max(30, n * 11 + 14), 13), (0, 0, 0, 0))
            if 'flask' in R:
                put(im, 2, 1, '-------', 'faint')
                return im
            for i in range(n):
                flame(im, 5 + i * 11, 6, i < st.flasks)
            im.alpha_composite(text('R', 'dim'), (n * 11 + 3, 0))
            return im
        self.draw('fl', (st.flasks, st.flask_max, 'flask' in R), self.fl, flask)
        d = st.grain - self.grain_shown
        if d:
            self.grain_shown += int(math.copysign(max(1, abs(d) * min(1, dt * 7)), d))
            if abs(st.grain - self.grain_shown) < 2:
                self.grain_shown = st.grain

        def grain():
            s = str(self.grain_shown)
            W = tw(s) + 44
            im = slate(W, 21, True)
            put(im, 20, 5, s, 'bone')
            im.alpha_composite(icon('grain', 14), (tw(s) + 23, 3))
            return im
        self.draw('gr', self.grain_shown, self.gr, grain)
        self.dot.alpha(.0 if p.lowered or p.draw_t > 0 else .9)
        # the voice drawn in the string
        if p.draw_t > 0:
            f = min(1, max(0, (p.draw_t - .1) / .75))

            def arc():
                im = Image.new('RGBA', (13, 13), (0, 0, 0, 0))
                n = int(f * 5)
                for i in range(1, 6):
                    c = (255, 160, 60, 255) if f >= 1 else (238, 232, 220, 255) if i <= n else (150, 146, 140, 255)
                    for q in ((6 + i, 6), (6 - i, 6), (6, 6 + i), (6, 6 - i)):
                        im.putpixel(q, c)
                im.putpixel((6, 6), (255, 100, 100, 255))
                return im
            self.arc.show()
            self.draw('arc', (int(f * 5), f >= 1), self.arc, arc)
        else:
            self.arc.show(False)
            self.keys.pop('arc', None)
        self.foes(dt)
        self.boss(dt)

    def project(self, pos):
        base = self.g.base
        v = base.cam.getRelativePoint(base.render, pos)
        o = Point2()
        if not base.camLens.project(v, o):
            return None
        sw, sh = screen()
        return o.x * sw / 2, o.y * sh / 2

    def foes(self, dt):
        g, p = self.g, self.g.p
        show = []
        for f in g.foes:
            if f.alive and (f is p.lock or (not f.boss and (f.flash_t > -2.5 and f.hp < f.max_hp or f.post > 1 or f.broken > 0) and f.dist() < 24)) and not f.unlockable:
                show.append(f)
        show.sort(key=lambda f: (f is not p.lock, f.dist()))
        for i, (m, b) in enumerate(self.tags):
            f = show[i] if i < len(show) else None
            s = self.project(Vec3(f.x, f.y + (min(f.height, 3.6) * 1.05 + .35 if not f.boss else 1.7), f.z)) if f else None
            if s is None:
                m.show(False)
                b.show(False)
                continue
            m.x, m.y = s[0], s[1] + 10
            self.draw(('m', i), (int(f.post / f.max_post * 16), f.broken > 0, f is p.lock), m, lambda: matrix(f.post / f.max_post, f.broken > 0, f is p.lock))
            m.show()
            m.place()
            if f.boss or ('lock' in self.redact):
                b.show(False)
                continue
            b.x, b.y = s[0], s[1] - 1
            f.ghost = max(f.hp / f.max_hp, getattr(f, 'ghost', 1.0) - dt * (.55 if f.flash_t < -.35 else 0))      # what it just lost, for a moment
            self.draw(('b', i), (int(f.hp / f.max_hp * 38), int(f.ghost * 38)), b, lambda: gauge(38, 3, f.hp / f.max_hp, f.ghost, (238, 232, 220), (180, 174, 164)))
            b.show()
            b.place()

    def boss(self, dt):
        bs = [b for b in self.bosses if b.awake]
        if not bs:                                            # somebody with a name, met on the road
            bs = [f for f in self.g.foes if f.alive and f.d.get('title') and not f.unaware() and f.dist() < 26][:1]
        if not bs or not any(b.alive for b in bs):
            for q in [self.boss_name] + self.boss_bars + self.boss_post:
                q.show(False)
            self.bghost = [1.0, 1.0]
            for k in ('bn', 'bb0', 'bb1', 'bp0', 'bp1'):
                self.keys.pop(k, None)
            return
        nm = bs[0].name if 'boss' not in self.redact else '-----------'

        def plate():
            t = FONT.render(nm, 'bone')
            im = Image.new('RGBA', (t.width + 90, 17), (0, 0, 0, 0))
            c = im.width // 2
            d = im.load()
            for x in range(im.width):
                for y in range(17):
                    if (1 - abs(x - c) / c) * 1.9 > bayer(x, y):
                        d[x, y] = (10, 9, 11, 200)
            im.alpha_composite(t, (c - t.width // 2, 3))
            pu._sigil(d, c - t.width // 2 - 14, 8, 5, (210, 204, 194, 255))
            pu._sigil(d, c + t.width // 2 + 14, 8, 5, (210, 204, 194, 255))
            return im
        self.draw('bn', nm, self.boss_name, plate)
        self.boss_name.show()
        W = 280 if len(bs) == 1 else 220
        for i in range(2):
            if i >= len(bs):
                self.boss_bars[i].show(False)
                self.boss_post[i].show(False)
                continue
            b = bs[i]
            k = max(0, b.hp / b.max_hp)
            self.bghost[i] = max(k, self.bghost[i] - dt * .12) if b.flash_t < -.5 else max(k, self.bghost[i])
            dark = b.kind == 'mag_dark'
            blk = 'boss' in self.redact
            c = ((90, 20, 38), (56, 8, 22)) if dark else ((238, 232, 220), (160, 152, 142))
            self.draw(f'bb{i}', (int(k * W), int(self.bghost[i] * W), blk), self.boss_bars[i], lambda: strip(W, 6, 0 if blk else k, 0 if blk else self.bghost[i], *c))
            self.boss_bars[i].show()
            self.draw(f'bp{i}', (int(b.post / b.max_post * 16), b.broken > 0), self.boss_post[i], lambda: matrix(b.post / b.max_post, b.broken > 0))
            self.boss_post[i].place(W / 2 + 18)
            self.boss_post[i].show()


# ── speech ──────────────────────────────────────────────────────────────────────────────────
_slabs = {}


def torn(w, h, seed):
    """pixel_ui.build_panel, quick enough to do while the camera is moving."""
    rng = random.Random(seed)
    y, x = np.mgrid[0:h, 0:w]
    B = np.array([[bayer(i, j) for i in range(4)] for j in range(4)])[y % 4, x % 4]
    on = np.minimum(x, w - 1 - x) / 26.0 + (np.sin(y * 1.7 + seed) + np.sin(y * .6)) * .12 >= B * .9 + .05
    v = 14 + (6 * np.sin(x * .07 + y * .3) * (B - .5)).astype(int)
    a = np.zeros((h, w, 4), np.uint8)
    a[on] = np.stack([v, v - 1, v + 1, np.full_like(v, 232)], -1)[on]
    im = Image.fromarray(a, 'RGBA').copy()
    px = im.load()
    for yy in (2, h - 3):
        for xx in range(24, w - 24):
            if rng.random() < .9 and (xx // 9 + yy) % 7:
                px[xx, yy] = (150, 145, 138, 255)
                px[xx, yy + 1] = (0, 0, 0, 255)
    for cx, cy, an in ((26, 2, 3.4), (w - 27, 2, -.3), (26, h - 3, 2.8), (w - 27, h - 3, .3)):
        pu._curl(px, w, h, cx, cy, an, 10, rng)
    pu._sigil(px, 34, h // 2, 6, (194, 190, 182, 255))
    return im


def speech(who, ls, n, style='bone', w=None, more=False):
    """The caption slab: torn ends, two ruled lines, the black sun at the left, and whose voice it is."""
    h = max(30, 14 + 12 * len(ls))
    W = max(w or 0, 190)
    top = 11 if who else 0
    k = (who, W, h)
    if k not in _slabs:                                       # it is slow to tear paper: do it once for each line
        if len(_slabs) > 40:
            _slabs.clear()
        q = Image.new('RGBA', (W, h + top), (0, 0, 0, 0))
        q.alpha_composite(torn(W, h, W + len(who)), (0, top))
        if who:
            q.alpha_composite(pu.build_tab(who), (44, 0))
        _slabs[k] = q
    im = _slabs[k].copy()
    y = top + (h - 12 * len(ls)) // 2 + 1
    for ln in ls:
        put(im, 50, y, ln, style, max(0, n))
        n -= len(ln)
        y += 12
    if more:
        put(im, W - 40, top + h - 14, '>', 'ember')
    return im


class Talk:
    """Blocking dialogue at the foot of the screen."""

    def __init__(self, ui):
        self.ui, self.g = ui, ui.g
        self.pic = Pic(.5, 0, 0, 18, .5, 0, sort=70)
        self.ch = Pic(.5, 0, 0, 92, .5, 0, sort=71)
        self.active = False
        self.lines, self.who = [], ''
        self.n = 0.0
        self.total = 0
        self.choices = None
        self.sel = 0
        self.t = 0
        self.voiced, self.rate = 0, 46

    def say(self, who, s):
        self.who = who
        self.W = min(430, screen()[0] - 30)
        self.lines = wrap(s, self.W - 92)
        self.total = sum(len(x) for x in self.lines)
        self.n = 0.0
        self.active = True
        self.choices = None
        self.last = -1
        self.done = False
        self.t = 0
        self.ch.show(False)
        self.voiced = self.g.snd.voice(who, s) if not self.g.skipping else self.g.snd.known(who, s) and 0
        self.rate = self.total / (self.voiced * .85) if self.voiced else 46

    def ask(self, opts):
        self.choices, self.sel = opts, 0
        self.done = False
        self.active = True
        self.draw_choices()

    def draw_choices(self):
        w = max(tw(c) for c in self.choices) + 44
        im = slab(w, 14 * len(self.choices) + 16, 5)
        for i, c in enumerate(self.choices):
            on = i == self.sel
            if on:
                put(im, 12, 8 + i * 14, '>', 'ember')
            put(im, 24, 8 + i * 14, c, 'ember' if on else 'dim')
        self.ch.set(im)
        self.ch.place(0, 22 + self.pic.h if self.pic.on else 60)

    def draw(self):
        n = int(self.n)
        self.pic.set(speech(self.who, self.lines, n, 'bone', self.W, n >= self.total and int(self.t * 2) % 2 == 0 and not self.choices))

    def advance(self):
        if self.choices:
            self.ui.g.snd.play('inv_take', .5)
            self.done = True
        elif self.n < self.total:
            self.n = self.total
        else:
            self.done = True

    def input(self, k):
        if k in ('e', 'space', 'enter', 'left mouse down', 'f'):
            self.advance()
        elif self.choices and k in ('w', 'up arrow', 'scroll up'):
            self.sel = (self.sel - 1) % len(self.choices)
            self.g.snd.play('inv_tick', .4)
            self.draw_choices()
        elif self.choices and k in ('s', 'down arrow', 'scroll down'):
            self.sel = (self.sel + 1) % len(self.choices)
            self.g.snd.play('inv_tick', .4)
            self.draw_choices()

    def update(self, dt):
        if not self.active:
            return
        self.t += dt
        if self.choices is None:
            if self.n < self.total:
                self.n = min(self.total, self.n + dt * self.rate)
                if int(self.n) // 3 != self.last // 3 and self.who and not self.voiced:
                    self.g.snd.play('blip', .16, VOICES.get(self.who, 1.0) * random.uniform(.94, 1.06))
            k = (int(self.n), int(self.t * 2) % 2 if self.n >= self.total else 0)
            if k != self.last:
                self.last = k[0] if self.n < self.total else k
                self.draw()

    def close(self):
        if self.active and self.voiced:
            self.g.snd.hush()
        self.active = False
        self.voiced = 0
        self.pic.show(False)
        self.ch.show(False)


VOICES = {'The Cartographer': .62, 'Sopemaru': 1.18, 'Oshemi': .95, 'Tobaru': .74, 'Three': 1.32, 'Kaseko': 1.5, 'Namue': .88, 'Iri': 1.45}


# ── the one menu ────────────────────────────────────────────────────────────────────────────
class Panel:
    """rows(): list of dicts(label, right, desc, icon, act, left, on) - rebuilt after every action."""

    def __init__(self, ui, title, rows, back=None, foot=None, width=300, detail=True, seed=4, sub=None):
        self.ui, self.g, self.title, self.rows_fn, self.back = ui, ui.g, title, rows, back
        self.foot, self.width, self.detail, self.sub = foot, width, detail, sub
        self.sel, self.top = 0, 0
        self.pic = Pic(.5, .5, 0, 0, sort=80)
        self.seed = seed
        self.refresh()

    def refresh(self):
        self.rows = self.rows_fn()
        self.sel = max(0, min(self.sel, len(self.rows) - 1))
        self.draw()

    def draw(self):
        sw, sh = screen()
        W = min(sw - 24, self.width + (170 if self.detail else 0))
        vis = min(len(self.rows), max(4, (sh - 96) // 15))
        self.top = max(0, min(self.top, len(self.rows) - vis))
        if self.sel < self.top:
            self.top = self.sel
        if self.sel >= self.top + vis:
            self.top = self.sel - vis + 1
        H = max(150 if self.detail else 0, 46 + vis * 15 + (14 if self.foot else 0))
        im = slab(W, H, self.seed)
        t = FONT.render(self.title, 'bone')
        im.alpha_composite(t, (18, 11))
        if self.sub:
            s = self.sub()
            put(im, W - 18 - tw(s), 11, s, 'ember')
        self.y0 = 28
        lw = self.width if self.detail else W
        for n in range(vis):
            i = self.top + n
            r = self.rows[i]
            y = self.y0 + n * 15
            on = i == self.sel
            ok = r.get('on', True)
            st = 'ember' if on and ok else 'bone' if ok else 'faint'
            x = 24
            if on:
                put(im, 13, y, '>', 'ember')
            if r.get('icon'):
                im.alpha_composite(icon(r['icon'], 14), (x, y - 1))
                x += 18
            put(im, x, y, r['label'], st)
            if r.get('right'):
                put(im, lw - 14 - tw(r['right']), y, r['right'], 'dim' if not on else st)
        if len(self.rows) > vis:
            put(im, lw - 14, self.y0 + int((vis - 1) * 15 * self.top / max(1, len(self.rows) - vis)), '*', 'dim')
        if self.detail and self.rows:
            r = self.rows[self.sel]
            x = self.width + 4
            for y in range(26, H - 14):
                if y % 3:
                    im.putpixel((self.width - 4, y), (70, 67, 64, 255))
            y = 28
            if r.get('icon'):
                im.alpha_composite(icon(r['icon']).resize((48, 48), Image.NEAREST), (x + 52, y))
                y += 54
            for ln in wrap(r.get('desc') or '', W - x - 18):
                put(im, x, y, ln, 'dim')
                y += 11
                if y > H - 16:
                    break
        if self.foot:
            put(im, 18, H - 18, self.foot() if callable(self.foot) else self.foot, 'faint')
        self.pic.set(im)

    def input(self, k):
        g = self.g
        if not self.rows:
            if k in ('escape', 'e', 'q', 'right mouse down'):
                self.leave()
            return
        n = len(self.rows)
        if k in ('w', 'up arrow', 'scroll up', 'w hold', 'up arrow hold'):
            self.sel = (self.sel - 1) % n
        elif k in ('s', 'down arrow', 'scroll down', 's hold', 'down arrow hold'):
            self.sel = (self.sel + 1) % n
        elif k in ('e', 'enter', 'space', 'left mouse down'):
            r = self.rows[self.sel]
            if r.get('on', True) and r.get('act'):
                g.snd.play('inv_take', .5)
                r['act']()
                if self.ui.panels and self.ui.panels[-1] is self:
                    self.refresh()
            else:
                g.snd.play('inv_nope', .35)
            return
        elif k in ('a', 'left arrow', 'd', 'right arrow', 'a hold', 'd hold'):
            r = self.rows[self.sel]
            if r.get('adj'):
                r['adj'](-1 if k[0] in 'al' else 1)
                g.snd.play('inv_tick', .4)
                self.refresh()
            return
        elif k in ('escape', 'q', 'right mouse down', 'tab'):
            self.leave()
            return
        else:
            return
        g.snd.play('inv_tick', .35)
        self.draw()

    def leave(self):
        if self.back is False:
            return
        self.g.snd.play('inv_close', .4)
        self.ui.pop()
        if self.back:
            self.back()

    def hover(self, dt=0.0):
        """Mouse picks rows too."""
        if not mouse.moving:
            return
        sw, sh = screen()
        mx, my = mouse.x * sh, mouse.y * sh
        x, y = mx + self.pic.w / 2 - self.pic.x, self.pic.h / 2 - (my - self.pic.y)
        i = int((y - self.y0) // 15)
        if 0 <= x < self.width and 0 <= i < len(self.rows) - self.top and self.y0 <= y and i < (self.pic.h - 40) // 15 and self.top + i != self.sel:
            self.sel = self.top + i
            self.draw()

    def close(self):
        self.pic.remove()


class Page:
    """Something to read."""

    def __init__(self, ui, title, body, paper=True, on_close=None, img=None, key=None):
        self.ui, self.on_close = ui, on_close
        from .story import READS
        self.read = ui.g.snd.voice('page:' + READS.get(key, ''), body) if key else 0        # in the hand of whoever wrote it
        W = min(330, screen()[0] - 30)
        ls = wrap(body, W - 56)
        H = 58 + 12 * len(ls) + (img.height + 8 if img else 0)
        if paper:
            y, x = np.mgrid[0:H, 0:W]
            B = (np.array(BAYER)[y % 4, x % 4] + .5) / 16
            e = np.minimum(np.minimum(x, W - 1 - x) / 5.0, np.minimum(y, H - 1 - y) / 4.0) + (np.sin(y * .9) + np.sin(x * .7)) * .12
            v = 212 + (B - .5) * 18 + np.sin(x * .02) * 8 - np.maximum(0, 1 - e / 3) * 50
            a = np.stack([v, v * .955, v * .86, np.where(e > B, 255, 0)], -1).astype(np.uint8)
            im = Image.fromarray(a, 'RGBA').copy()
        else:
            im = slab(W, H, 9)
        im.alpha_composite(FONT.render(title, 'ink' if paper else 'bone'), (26, 18))
        yy = 36
        if img:
            im.alpha_composite(img, ((W - img.width) // 2, yy))
            yy += img.height + 8
        for i, ln in enumerate(ls):
            put(im, 26, yy + i * 12, ln, 'black' if paper else 'bone')
        self.pic = Pic(.5, .5, 0, 0, sort=85, img=im)
        self.t = 0
        ui.g.snd.play('map_rustle', .6)

    def input(self, k):
        if k in ('e', 'escape', 'space', 'enter', 'left mouse down', 'right mouse down', 'q', 'm', 'tab'):
            if self.read:
                self.ui.g.snd.hush()
            self.ui.pop()
            if self.on_close:
                self.on_close()

    def hover(self, dt=0.0):
        pass

    def close(self):
        self.pic.remove()


# ── all of it together ──────────────────────────────────────────────────────────────────────
class UI:
    def __init__(self, g):
        self.g = g
        g.ui = self
        self.hud = Hud(self)
        self.talk = Talk(self)
        self.panels = []
        self.cap = Pic(.5, 0, 0, 12, .5, 0, sort=72)
        self.scare_p = None
        self.cap_l = None
        self.prompt_p = Pic(.5, .5, 0, -62, sort=55)
        self.prompt_k = None
        self.sub = Pic(.5, 0, 0, 62, .5, 0, sort=56)
        self.sub_q = []
        self.sub_t = 0
        self.toasts = []
        self.card = Pic(.5, .5, 0, 40, sort=66)
        self.card2 = Pic(.5, .5, 0, 6, sort=66)
        self.card_t = 0
        self.card_len = 1
        self.big = Pic(.5, .5, 0, 0, sort=78)
        self.big2 = Pic(.5, .5, 0, -30, sort=78)
        self.size = window.size[1], window.size[0]
        self.obj = Pic(0, 1, 12, -12, 0, 1, sort=52)
        self.obj_t = 0
        self.fps = None

    # prompts ----------------------------------------------------------------------------------
    def prompt(self, key, label=None):
        k = (key, label)
        if k == self.prompt_k:
            return
        self.prompt_k = k
        if not key:
            self.prompt_p.show(False)
            return
        a, b = build_keycap(key), text(label)
        im = Image.new('RGBA', (a.width + 5 + b.width, 16), (0, 0, 0, 0))
        im.alpha_composite(a, (0, 0))
        im.alpha_composite(b, (a.width + 5, 3))
        self.prompt_p.set(im)

    def say_line(self, who, s, t=None):
        """A line spoken over the action."""
        self.sub_q.append((who, s, t or 1.6 + len(s) * .055))

    def toast(self, s, ic=None, t=3.6):
        ls = wrap(s, 200)
        im = slab(max(tw(l) for l in ls) + (46 if ic else 26), 14 + 12 * len(ls) + (6 if ic else 0), 7, 220, False)
        if ic:
            im.alpha_composite(icon(ic, 20), (9, (im.height - 20) // 2))
        for i, l in enumerate(ls):
            put(im, 34 if ic else 12, (im.height - 12 * len(ls)) // 2 + i * 12, l, 'bone')
        p = Pic(1, .5, -12, 0, 1, .5, sort=57, img=im)
        self.toasts.append([p, t, im.height])

    def area_card(self, name, sub, t=4.5):
        self.card.set(build_title(name, 3, len(name)))
        self.card2.set(text(sub, 'dim'))
        self.card_t = self.card_len = t

    def words(self, s, sub='', style='bone'):
        """Big words in the middle (death, victory).  '' clears."""
        if not s:
            self.big.show(False)
            self.big2.show(False)
            return
        self.big.set(build_title(s, 3, 5))
        if sub:
            self.big2.set(text(sub, 'dim'))
        else:
            self.big2.show(False)

    def objective(self, s):
        if getattr(self, 'obj_s', None) == s:
            return
        self.obj_s = s
        if not s:
            self.obj.show(False)
            return
        m = re.match(r'(.*?)\s+(\d)/(\d)$', s)
        im = pu.build_objective(m[1], int(m[2]), int(m[3])) if m else pu.build_objective(s)
        self.obj.set(im)
        self.obj_t = 9

    # panels -----------------------------------------------------------------------------------
    def push(self, p):
        if self.panels:
            self.panels[-1].pic.show(False)
        self.panels.append(p)
        self.g.menu(True)
        return p

    def pop(self):
        if self.panels:
            self.panels.pop().close()
        if self.panels:
            self.panels[-1].pic.show()
            if hasattr(self.panels[-1], 'refresh'):
                self.panels[-1].refresh()
        else:
            self.g.menu(False)

    def close_all(self):
        while self.panels:
            self.panels.pop().close()
        self.g.menu(False)

    def panel(self, *a, **k):
        return self.push(Panel(self, *a, **k))

    def page(self, title, body, **k):
        return self.push(Page(self, title, body, **k))

    def open_ring(self, leaf=0):
        from .satchel import Satchel
        self.push(Satchel(self, leaf))

    def open_map(self):
        self.open_ring(4)

    def open_lore(self):
        self.open_ring(3)

    # the Gloomer has you -----------------------------------------------------------------------
    def scare(self):
        """Its head rushes up out of the dark, and its arms go round everything you can see."""
        self.unscare()
        W, H = screen()
        if not hasattr(self, 'scare_i'):
            fs = [Image.open(f'assets/gloomer/attack/Layer 1_sprite_{i:02d}.png').convert('RGBA') for i in (1, 4, 7, 10)]
            bb = [f.crop((20, 0, 144, 120)).getbbox() for f in fs]                            # (there is a stray dot in the corner)
            box = (20 + min(b[0] for b in bb), min(b[1] for b in bb), 20 + max(b[2] for b in bb), max(b[3] for b in bb))
            self.scare_i = []
            for f in fs:
                a = np.array(f.crop(box)).astype(int)
                a[..., :3] = np.clip(a[..., :3] * 1.25, 0, 255)
                self.scare_i.append(Image.fromarray(a.astype(np.uint8), 'RGBA').resize(((box[2] - box[0]) * 4, (box[3] - box[1]) * 4), Image.NEAREST))
        y, x = np.mgrid[0:H, 0:W]
        B = (np.array(BAYER)[y % 4, x % 4] + .5) / 16
        d = np.hypot((x - W / 2) / (W * .62), (y - H / 2) / (H * .72))
        a = np.zeros((H, W, 4), np.uint8)
        a[...] = (10, 2, 5, 255)
        a[1 - d > B * .9] = (74, 10, 26, 255)
        arms = Image.open('assets/gloomer/gloomer_attack.png').convert('RGBA').resize((W, H), Image.NEAREST)
        self.scare_p = [Pic(.5, .5, sort=94, img=Image.fromarray(a, 'RGBA')), Pic(.5, .5, sort=95, img=self.scare_i[0]), Pic(.5, .5, sort=96, img=arms)]
        self.scare_t, self.scare_f = 0.0, 0
        self.move_scare(0)

    def move_scare(self, dt):
        self.scare_t += dt
        t = self.scare_t
        if t > 2.0:
            self.unscare()
            return
        W, H = screen()
        back, head, arms = self.scare_p
        f = int(t * 14) % len(self.scare_i)
        if f != self.scare_f:
            self.scare_f = f
            head.set(self.scare_i[f])
        k = 1 - (1 - min(1, t / .16)) ** 3
        head.mul = H / head.h * (.3 + 1.0 * k + .14 * t)
        j = 5 * max(.15, 1 - t)
        head.place(random.uniform(-j, j), H * .02 + random.uniform(-j, j))
        arms.mul = 1.04 + .5 * (1 - k)
        arms.place(random.uniform(-2, 2), random.uniform(-2, 2))
        for q in self.scare_p:
            q.alpha((2.0 - t) / .25)

    def unscare(self):
        for q in self.scare_p or ():
            q.remove()
        self.scare_p = None

    # captions --------------------------------------------------------------------------------
    def caption(self, who, s=None, t=0):
        """What is being said, while a scene plays.  The letters arrive with the voice."""
        if who is None:
            self.cap_l = None
            self.cap.show(False)
            return
        ls = wrap(s, 330)
        self.cap_l = [who, ls, sum(len(q) for q in ls), 0.0, max(.4, t * .82), -1]
        self.draw_cap(0)

    def draw_cap(self, n):
        who, ls = self.cap_l[:2]
        self.cap.set(speech(who, ls, n, 'bone', w=max(tw(q) for q in ls) + 96))

    # frame ------------------------------------------------------------------------------------
    def input(self, k):
        """True if the interface took it."""
        if self.panels:
            self.panels[-1].input(k)
            return True
        if self.talk.active:
            self.talk.input(k)
            return True
        return False

    def update(self, dt):
        if self.scare_p:
            self.move_scare(dt)
        s = (window.size[1], window.size[0])
        if s != self.size:
            self.size = s
            for p in Pic.all:
                if p.on:
                    p.place()
        if self.panels:
            self.panels[-1].hover(dt)
        self.hud.update(dt)
        self.talk.update(dt)
        if self.cap_l:
            c = self.cap_l
            c[3] += dt
            n = int(min(1, c[3] / c[4]) * c[2])
            if n // 2 != c[5] // 2 or n == c[2] != c[5]:
                c[5] = n
                self.draw_cap(n)
        # spoken lines
        if self.sub_t > 0:
            self.sub_t -= dt
            self.sub.alpha(min(1, self.sub_t * 3))
            if self.sub_t <= 0:
                self.sub.show(False)
        elif self.sub_q and not self.talk.active and not self.panels and not self.g.cine and self.g.mode in ('play', 'scene', 'dead'):
            who, s_, t = self.sub_q.pop(0)
            ls = wrap(s_, 330)
            self.sub.set(speech(who, ls, 9999, 'bone', w=max(tw(q) for q in ls) + 96))
            self.sub.alpha(1)
            n = self.g.snd.voice(who, s_)
            self.sub_t = n + .7 if n else t
            if who and not n:
                self.g.snd.play('blip', .2, VOICES.get(who, .8))
        # toasts
        y = 50
        for t in list(self.toasts):
            t[1] -= dt
            t[0].alpha(min(1, t[1] * 2))
            t[0].place(None, y - t[2] / 2)
            y -= t[2] + 4
            if t[1] <= 0:
                t[0].remove()
                self.toasts.remove(t)
        if self.card_t > 0:
            self.card_t -= dt
            a = min(1, self.card_t * 1.2, (self.card_len - self.card_t) * 1.2)
            self.card.alpha(a)
            self.card2.alpha(a)
            if self.card_t <= 0:
                self.card.show(False)
                self.card2.show(False)
        a = self.g.area
        if a and self.g.mode == 'play' and int(self.g.real * 3) != int((self.g.real - dt) * 3):
            self.objective(a.aim())
        on = self.g.mode == 'play' and not self.g.quiet and bool(getattr(self, 'obj_s', None))
        if on != self.obj.on:
            self.obj.show(on)
        if on:                                                # always there; bright when it is new
            self.obj_t = max(0, self.obj_t - dt)
            self.obj.alpha(.62 + .38 * min(1, self.obj_t))
