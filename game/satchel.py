"""
satchel.py  -  Tab.  Everything you carry.

Six leaves: weapons, charms, things, pages, the map, you.  On the left what you have; in the middle
the eclipse, with whichever one you are looking at hung in front of it; on the right, what it is.
"""
import math
import os
import random

import numpy as np
from PIL import Image, ImageDraw
from ursina import mouse

import pixel_ui as pu
from pixel_ui import BAYER, FONT, bayer, build_keycap

from .state import CHARMS, ITEMS, WEAPON_KEYS, WEAPONS, level_cost

LEAVES = ['Weapons', 'Charms', 'Things', 'Pages', 'Map', 'You']
BONE, DIM, EMBER, WINE = (238, 232, 220, 255), (120, 115, 108, 255), (224, 112, 44, 255), (150, 30, 54, 255)
_c = {}


def art(path):
    if path not in _c:
        _c[path] = Image.open(path).convert('RGBA')
    return _c[path]


def medal(size, state='on'):
    """A socket.  on: the bone medallion; chosen: warm; empty: the hole where one would go."""
    k = ('medal', size, state)
    if k in _c:
        return _c[k]
    if state == 'empty':
        im = Image.new('RGBA', (size, size), (0, 0, 0, 0))
        d = im.load()
        r = size / 2 - 1
        for y in range(size):
            for x in range(size):
                q = math.hypot(x - size / 2 + .5, y - size / 2 + .5)
                if q < r - 1:
                    d[x, y] = (10, 9, 11, 210)
                elif q < r and (x + y) % 2:
                    d[x, y] = (86, 82, 78, 255)
    else:
        im = art('assets/items/medallion.png').resize((size, size), Image.BOX)
        a = np.array(im)
        a[..., 3] = np.where(a[..., 3] > 127, 255, 0)
        y, x = np.mgrid[0:size, 0:size]
        q = np.hypot(x - size / 2 + .5, y - size / 2 + .5)
        inner = q < size * .375                                  # a dark face, so what lies on it shows
        a[inner, :3] = (24, 20, 22) if state == 'on' else (46, 20, 14)
        if state == 'chosen':
            rim = (q >= size * .375) & (a[..., 3] > 0)
            a[rim, :3] = np.clip(a[rim, :3] * np.array([1.15, .82, .52]), 0, 255)
        im = Image.fromarray(a, 'RGBA').copy()
    _c[k] = im
    return im


def rule(im, x0, x1, y, col=DIM, seed=0):
    """The broken double line everything in this place is ruled with."""
    d = im.load()
    for x in range(int(x0), int(x1)):
        if 0 <= x < im.width and (x // 9 + y + seed) % 7:
            d[x, y] = col
            if y + 1 < im.height:
                d[x, y + 1] = (0, 0, 0, 255)


def sigil(im, x, y, r, col=BONE):
    pu._sigil(im.load(), x, y, r, col)


def bar(im, x, y, w, k, col=BONE, h=5):
    d = im.load()
    for i in range(w):
        for j in range(h):
            on = i / w < k - bayer(i, j) * .06
            d[x + i, y + j] = col if on else (34, 31, 34, 255)


def _dots(w, h):
    y, x = np.mgrid[0:h, 0:w]
    return y, x, (np.array(BAYER)[y % 4, x % 4] + .5) / 16


def ground(w, h):
    """The world is put away while you look: a dark sheet, a little warmer in the middle."""
    y, x, B = _dots(w, h)
    d = np.hypot((x - w * .48) / (w * .42), (y - h * .5) / (h * .62))
    a = np.zeros((h, w, 4), np.uint8)
    a[...] = (8, 7, 10, 255)
    a[(1 - d) * .8 > B] = (17, 13, 16, 255)
    a[(1 - d * 1.5) * .7 > B] = (30, 18, 18, 255)
    return Image.fromarray(a, 'RGBA')


def frame(im, x, y, w, h):
    """A leaf to lay things on."""
    im.alpha_composite(Image.new('RGBA', (w, h), (13, 11, 14, 255)), (x, y))
    d = ImageDraw.Draw(im)
    d.rectangle([x, y, x + w - 1, y + h - 1], outline=(58, 53, 52, 255))
    d.rectangle([x + 2, y + 2, x + w - 3, y + h - 3], outline=(27, 24, 27, 255))
    for a, sx in ((x, 1), (x + w - 1, -1)):
        for b, sy in ((y, 1), (y + h - 1, -1)):
            d.line([a, b, a + 7 * sx, b], fill=(206, 200, 188, 255))
            d.line([a, b, a, b + 7 * sy], fill=(206, 200, 188, 255))


def paper(w, h):
    y, x, B = _dots(w, h)
    e = np.minimum(np.minimum(x, w - 1 - x) / 5.0, np.minimum(y, h - 1 - y) / 4.0)
    v = 206 + (B - .5) * 18 - np.maximum(0, 1 - e / 3) * 46
    return Image.fromarray(np.stack([v, v * .955, v * .86, np.where(e > B, 255, 0)], -1).astype(np.uint8), 'RGBA')


SUN, TURNS = 70, 12


def eclipse(i):
    """The one in the sky, close to.  Twelve pictures of its corona going round."""
    if ('sun', i) not in _c:
        n = SUN * 2 + 84
        y, x, B = _dots(n, n)
        dx, dy = x - n / 2 + .5, y - n / 2 + .5
        r, a, w = np.hypot(dx, dy), np.arctan2(dy, dx), i / TURNS * math.tau
        ray = 15 + 5 * np.sin(a * 7 + w) + 5 * np.sin(a * 12 - w * 2 + 1) + 4 * np.sin(a * 5 + w + 2) + 3 * np.sin(a * 23 + w * 3)
        v = np.exp(-np.maximum(0, r - SUN) / np.maximum(3, ray)) * (r >= SUN) * np.clip((n / 2 - r) / 10, 0, 1)
        im = np.zeros((n, n, 4), np.uint8)
        for lim, c in ((.16, (74, 20, 30)), (.42, (150, 44, 34)), (.70, (224, 112, 44)), (.95, (255, 214, 140))):
            im[(v - lim) * 3 + .5 > B] = (*c, 255)
        im[v <= .02] = 0
        im[r < SUN] = (6, 5, 8, 255)
        im[(r >= SUN - 1) & (r < SUN + 1)] = (255, 236, 196, 255)
        _c['sun', i] = Image.fromarray(im, 'RGBA')
    return _c['sun', i]


def shadow(im, col=(33, 29, 34, 255)):
    """Only the shape of something you do not have."""
    a = np.array(im)
    a[a[..., 3] > 100] = col
    a[a[..., 3] <= 100] = 0
    return Image.fromarray(a, 'RGBA')


def moving(k):
    """Every picture of a weapon, all cut to the same edges."""
    if ('mv', k) not in _c:
        d = {'doomstring': 'assets/doomstring/rest', 'straightedge': 'assets/weapons/straightedge/idle'}.get(k)
        if d:
            fs = [art(f'{d}/{q}') for q in sorted((q for q in os.listdir(d) if q.endswith('.png')), key=lambda q: int(''.join(filter(str.isdigit, q)) or 0))]
        else:
            fs = [art(f'assets/weapons/{k}.png')]
        b = [q.getbbox() for q in fs]
        b = (min(q[0] for q in b), min(q[1] for q in b), max(q[2] for q in b), max(q[3] for q in b))
        fs = [q.crop(b) for q in fs]
        z = min(208 / fs[0].height, 172 / fs[0].width, 2)
        z = int(z) if z >= 1 else z
        fs = [q.resize((max(1, int(q.width * z)), max(1, int(q.height * z))), Image.NEAREST) for q in fs]
        if k == 'doomstring':                                    # dark wood: held up to the light
            fs = [Image.merge('RGBA', [*(c.point(lambda v: min(255, int(v * 2.5))) for c in q.split()[:3]), q.split()[3]]) for q in fs]
        _c['mv', k] = fs
    return _c['mv', k]


class Satchel:
    def __init__(self, ui, leaf=0):
        from .ui import Pic, screen
        self.ui, self.g = ui, ui.g
        self.leaf, self.sel, self.top = leaf, 0, 0
        self.t = 0.0
        self.shape = screen()
        self.pic = self
        self.back = Pic(.5, .5, sort=80, img=ground(*self.shape))
        self.sun = [Pic(.5, .5, sort=81, img=eclipse(i)) for i in range(TURNS)]
        self.page = Pic(.5, .5, sort=82)
        self.item = Pic(.5, .5, sort=84)
        self.pics, self.was, self.came, self.cx = [], None, 0.0, 0
        self.motes = []
        for k in range(11):
            m = Image.new('RGBA', (3, 3), (0, 0, 0, 0))
            for q in ((1, 1),) if k % 3 else ((1, 1), (0, 1), (2, 1), (1, 0), (1, 2)):
                m.putpixel(q, random.choice(((255, 214, 140, 255), (236, 120, 48, 255), (180, 52, 22, 255))))
            self.motes.append(Pic(.5, .5, sort=83, img=m))
        self.rects = []
        self.g.snd.play('inv_open', .7)
        self.turn(leaf)

    # the ui treats this like any other panel
    def show(self, on=True):
        for p in [self.back, self.page, self.item] + self.sun + self.motes:
            p.show(on)
        if on:
            self.draw()

    def refresh(self):
        self.draw()

    def close(self):
        for p in [self.back, self.page, self.item] + self.sun + self.motes:
            p.remove()

    # ── what there is ──────────────────────────────────────────────────────────────────────
    def gather(self):
        st = self.g.st
        n = LEAVES[self.leaf]
        if n == 'Weapons':
            return [(w, w in st.weapons) for w in WEAPON_KEYS]
        if n == 'Charms':
            return [(c, c in st.charms) for c in CHARMS]
        if n == 'Things':
            out = [('ember', True)] + ([('lantern', True)] if st.has('lantern') else []) + [('grain', True), ('clinker', True)]
            return out + [(i, True) for i in dict.fromkeys(st.items)]
        if n == 'Pages':
            from .story import LORE
            return [(k, True) for k in st.lore if k in LORE]
        return []

    def turn(self, leaf):
        self.leaf = leaf % len(LEAVES)
        self.sel = self.top = 0
        self.items = self.gather()
        n = LEAVES[self.leaf]
        if n == 'Weapons':
            self.sel = WEAPON_KEYS.index(self.g.p.weapon)
        self.draw()

    @property
    def cur(self):
        return self.items[self.sel] if self.items else (None, False)

    # ── drawing ────────────────────────────────────────────────────────────────────────────
    def draw(self):
        from .ui import put, tw
        W, H = self.shape
        self.items = self.gather()
        self.sel = max(0, min(self.sel, len(self.items) - 1))
        im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        self.rects = []
        st = self.g.st
        # the leaves
        x = 16
        im.alpha_composite(build_keycap('Q'), (x, 11))
        x += 20
        for i, n in enumerate(LEAVES):
            on = i == self.leaf
            t = FONT.render(n, 'ember' if on else 'dim')
            if on:
                b = pu.build_tab(n)
                im.alpha_composite(b, (x, 9))
            else:
                im.alpha_composite(t, (x + 6, 12))
            self.rects.append((x, 8, x + t.width + 12, 26, 'leaf', i))
            x += t.width + 16
        im.alpha_composite(build_keycap('R'), (x + 2, 11))
        s = str(st.grain)
        im.alpha_composite(self.icon('grain', 16), (W - 30, 9))
        put(im, W - 36 - tw(s), 12, s, 'bone')
        rule(im, 12, W - 12, 30)
        rule(im, 12, W - 12, 33, (70, 67, 64, 255), 3)
        rule(im, 12, W - 12, H - 24)
        self.rw = min(222, W // 3 + 8)
        self.top_y, self.ph = 40, H - 70
        self.lw = 192
        self.cx = (14 + self.lw + W - self.rw - 14) // 2 - W // 2
        getattr(self, 'leaf_' + LEAVES[self.leaf].lower())(im, W, H)
        self.page.set(im)
        self.hold()

    def icon(self, name, size):
        from .ui import icon
        if name == 'lantern':
            q = art('assets/items/icon_lantern.png')
            q = q.crop(q.getbbox())
            r = size / max(q.size)
            q = q.resize((max(1, int(q.width * r)), max(1, int(q.height * r))), Image.NEAREST)
            im = Image.new('RGBA', (size, size), (0, 0, 0, 0))
            im.alpha_composite(q, ((size - q.width) // 2, (size - q.height) // 2))
            return im
        return icon(name, size)

    def hints(self, im, H, *pairs):
        x = 16
        from .ui import put, tw
        for k, s in pairs:
            if k == 'TAB':
                x = im.width - 48 - tw(s)
            b = build_keycap(k)
            im.alpha_composite(b, (x, H - 19))
            x = put(im, x + b.width + 4, H - 16, s, 'dim') + 12

    def grid(self, im, x0, y0, cols, cell, marks=None):
        """Medallions, and the sockets where there isn't one yet."""
        ms = cell - 6
        for i, (k, have) in enumerate(self.items):
            x, y = x0 + i % cols * cell, y0 + i // cols * cell
            on = i == self.sel
            im.alpha_composite(medal(ms, 'empty' if not have else 'chosen' if on else 'on'), (x, y))
            if have:
                q = 32 if ms >= 44 else 24 if ms >= 34 else 16
                im.alpha_composite(self.icon(k, q), (x + (ms - q) // 2, y + (ms - q) // 2))
            elif LEAVES[self.leaf] == 'Weapons':
                im.alpha_composite(shadow(self.icon(k, 32), (38, 34, 39, 255)), (x + (ms - 32) // 2, y + (ms - 32) // 2))
            if on:
                d = im.load()
                for a in range(0, 360, 15):
                    px, py = int(x + ms / 2 + math.cos(math.radians(a)) * (ms / 2 + 2)), int(y + ms / 2 + math.sin(math.radians(a)) * (ms / 2 + 2))
                    d[px, py] = (255, 190, 100, 255)
            if marks and marks(k):
                self.badge(im, x + ms - 9, y + ms - 11, marks(k), have)
            self.rects.append((x, y, x + ms, y + ms, 'item', i))

    def badge(self, im, x, y, s, warm=True):
        from .ui import put, tw
        w = tw(s) + 4
        im.alpha_composite(Image.new('RGBA', (w, 11), (120, 40, 16, 255) if warm else (26, 23, 27, 255)), (x, y))
        put(im, x + 2, y, s, 'bone' if warm else 'dim')

    def plate(self, im, W, name, sub=None):
        """The heading on the right-hand side.  Returns (x, width, y)."""
        from .ui import put
        frame(im, W - self.rw - 14, self.top_y, self.rw, self.ph)
        w = self.rw - 18
        x = W - self.rw - 5
        y = self.top_y + 9
        sigil(im, x + 7, y + 6, 5)
        im.alpha_composite(FONT.render(name, 'ember'), (x + 18, y))
        y += 14
        if sub:
            put(im, x + 18, y, sub, 'dim')
            y += 12
        rule(im, x, x + w, y + 2)
        return x, w, y + 9

    def para(self, im, x, y, w, s, style='bone', most=99):
        from .ui import put, wrap
        for ln in wrap(s, w)[:most]:
            if y > im.height - 38:
                break
            put(im, x, y, ln, style)
            y += 11
        return y

    # the six leaves -----------------------------------------------------------------------------
    def leaf_weapons(self, im, W, H):
        from .cutscenes import WEAPON_TALE
        from .ui import put
        g, st = self.g, self.g.st
        self.cols = 3
        cell = 58 if H >= 300 else 50
        frame(im, 14, self.top_y, self.lw, self.ph)
        self.grid(im, 24, self.top_y + 10, 3, cell, lambda k: str(WEAPON_KEYS.index(k) + 1))
        yy = self.top_y + 10 + cell * 3 + 4
        rule(im, 22, 14 + self.lw - 8, yy)
        put(im, 24, yy + 8, 'Now', 'dim')
        put(im, 24, yy + 21, 'X for', 'dim')
        yy += 8
        x = 56
        for i in (st.slot, 1 - st.slot):
            k = st.slots[i]
            put(im, x, yy, WEAPONS[k]['name'] if k else 'nothing', 'ember' if i == st.slot else 'bone')
            yy += 13
        put(im, 24, yy + 3, f'{len(st.weapons)} of {len(WEAPON_KEYS)} found', 'faint')
        k, have = self.cur
        if not have:
            x, w, y = self.plate(im, W, 'An empty place')
            self.para(im, x, y, w, 'Something belongs here. Nobody has left it lying about. Whoever has it still has it.\n\nWhen it is yours, ' + str(self.sel + 1) + ' will be its key.', 'dim')
            self.hints(im, H, ('TAB', 'Close'))
            return
        d = WEAPONS[k]
        n = st.weapons[k]
        x, w, y = self.plate(im, W, d['name'] + (f' +{n}' if n else ''), WEAPON_TALE[k][0])
        L = d['lights']
        sp = 1 / (sum(q['wind'] + q['act'] + q['rec'] for q in L) / len(L))
        for lb, v in (('Cuts', st.power(k) / 90), ('Staggers', d['power'] * sum(q['post'] for q in L) / len(L) / 80), ('Reaches', L[0]['reach'] / 5 if not d.get('thrown') and d.get('kind') != 'bow' else 1), ('Quickness', sp / 3.2 if d.get('kind') != 'bow' else .35)):
            put(im, x, y, lb, 'dim')
            bar(im, x + 52, y + 3, w - 56, min(1, v))
            y += 11
        y = self.para(im, x, y + 4, w, d['trait'], 'bone') + 3
        put(im, x, y, d['art'], 'ember')
        im.alpha_composite(build_keycap('F'), (x + w - 16, y - 1))
        y = self.para(im, x, y + 12, w, d['art_desc'], 'dim') + 2
        rule(im, x, x + w, y)
        self.para(im, x, y + 7, w, ' '.join(WEAPON_TALE[k][1]), 'bone')
        self.hints(im, H, ('1', 'to'), ('9', 'or'), ('E', 'Hold it'), ('F', 'Remember whose it was'), ('TAB', 'Close'))

    def leaf_charms(self, im, W, H):
        from .ui import put
        st = self.g.st
        self.cols = 4
        frame(im, 14, self.top_y, self.lw, self.ph)
        self.grid(im, 20, self.top_y + 10, 4, 45, lambda k: 'worn' if k in st.worn else None)
        y = self.top_y + 10 + 45 * math.ceil(len(self.items) / 4) + 4
        rule(im, 22, 14 + self.lw - 8, y)
        put(im, 24, y + 8, 'The cord', 'dim')
        for i in range(st.charm_slots):                          # its knots, and what is tied into them
            q = st.worn[i] if i < len(st.worn) else None
            im.alpha_composite(medal(30, 'on' if q else 'empty'), (24 + i * 34, y + 22))
            if q:
                im.alpha_composite(self.icon(q, 16), (31 + i * 34, y + 29))
        k, have = self.cur
        if have:
            x, w, y = self.plate(im, W, CHARMS[k][0], 'On the cord' if k in st.worn else 'Not worn')
            self.para(im, x, y, w, CHARMS[k][1])
            self.hints(im, H, ('E', 'Take it off' if k in st.worn else 'Tie it on'), ('TAB', 'Close'))
        else:
            x, w, y = self.plate(im, W, 'A bare knot')
            self.para(im, x, y, w, 'Charms are kept by the dead, the strong, and one shopkeeper.', 'dim')
            self.hints(im, H, ('TAB', 'Close'))

    def leaf_things(self, im, W, H):
        from .ui import put
        st = self.g.st
        self.cols = 4
        n = {'ember': st.flasks, 'clinker': st.clinker, 'grain': st.grain}
        frame(im, 14, self.top_y, self.lw, self.ph)
        self.grid(im, 20, self.top_y + 10, 4, 45, lambda k: str(n[k]) if k in n else None)
        k, _ = self.cur
        name, d = {'ember': ('Embers', f'You carry {st.flasks} of {st.flask_max}. Drink one to put light back in yourself. R'), 'lantern': ('Hanging Lantern', 'Shows what is lit. Hides what is only there in the dark. G'),
                   'grain': ('Grain', f'Light that has been spilled. {level_cost(st.level)} of it, at a hearth, would make you more than you are.'), 'clinker': ('Clinker', 'What is left when a light burns right down. A smith could use it.')}.get(k) or ITEMS[k][:2]
        x, w, y = self.plate(im, W, name)
        self.para(im, x, y, w, d)
        self.hints(im, H, *([('E', 'Raise or lower it')] if k == 'lantern' else []), ('TAB', 'Close'))

    def leaf_pages(self, im, W, H):
        from .story import LORE
        from .ui import put, tw, wrap
        self.cols = 1
        vis = (self.ph - 16) // 14
        self.top = max(0, min(self.top, max(0, len(self.items) - vis)))
        self.top = min(self.sel, max(self.top, self.sel - vis + 1))
        frame(im, 14, self.top_y, self.lw, self.ph)
        x, w = 14 + self.lw + 12, W - self.lw - 40
        if not self.items:
            put(im, 26, self.top_y + 10, 'You have read nothing yet.', 'dim')
        for n, (k, _) in enumerate(self.items[self.top:self.top + vis]):
            i, y = self.top + n, self.top_y + 9 + n * 14
            on = i == self.sel
            if on:
                im.alpha_composite(Image.new('RGBA', (self.lw - 8, 13), (52, 22, 14, 255)), (18, y - 1))
            s = LORE[k][0]
            while tw(s) > self.lw - 20:
                s = s[:-3].rstrip() + '..'
            put(im, 24, y, s, 'ember' if on else 'bone')
            self.rects.append((16, y - 1, 14 + self.lw, y + 13, 'item', i))
        im.alpha_composite(paper(w, self.ph), (x, self.top_y))
        k, have = self.cur
        if have:
            t = FONT.render(LORE[k][0], 'ink')
            im.alpha_composite(t, (x + 24, self.top_y + 18))
            for a in range(x + 24, x + w - 24):
                if (a // 9) % 7:
                    im.putpixel((a, self.top_y + 34), (120, 40, 34, 255))
            y, L = self.top_y + 44, wrap(LORE[k][1], min(w - 48, 330))
            fit = (self.ph - 62) // 12
            for q in L[:fit - 1 if len(L) > fit else fit]:
                put(im, x + 24, y, q, 'black')
                y += 12
            if len(L) > fit:
                put(im, x + 24, y, 'It goes on.  E', 'wine')
            self.hints(im, H, ('E', 'Read it'), ('TAB', 'Close'))
        else:
            self.hints(im, H, ('TAB', 'Close'))

    def leaf_map(self, im, W, H):
        from .ui import put, text
        g = self.g
        m = g.area.map_image()
        pw, ph, x0 = W - 28, self.ph, 14
        im.alpha_composite(paper(pw, ph), (x0, self.top_y))
        t = FONT.render(g.area.name, 'ink')
        im.alpha_composite(t, ((W - t.width) // 2, self.top_y + 12))
        b = m.getbbox()                                          # only as much of it as has been walked
        if b:
            m = m.crop(b)
        k = max(1, min(4, (ph - 62) // max(1, m.height), (pw - 40) // max(1, m.width)))
        m = m.resize((m.width * k, m.height * k), Image.NEAREST)
        m = m.crop((0, 0, min(m.width, pw - 20), min(m.height, ph - 50)))
        im.alpha_composite(m, ((W - m.width) // 2, self.top_y + 30 + (ph - 56 - m.height) // 2))
        n = text(g.area.map_note(), 'black')
        im.alpha_composite(n, ((W - n.width) // 2, self.top_y + ph - 22)) if n.width < W else None
        self.hints(im, H, ('H', 'Ask the small light the way'), ('TAB', 'Close'))
        put(im, W // 2 - 30, H - 16, 'You are the red mark.', 'dim')

    def leaf_you(self, im, W, H):
        from .menus import STATS
        from .ui import put
        st = self.g.st
        frame(im, 14, self.top_y, self.lw, self.ph)
        x, y = 24, self.top_y + 10
        sigil(im, x + 8, y + 7, 6)
        im.alpha_composite(FONT.render('Iri' if st.has('knows_name') else 'Nought', 'bone'), (x + 22, y))
        put(im, x + 22, y + 13, f'level {st.level}', 'ember')
        y += 36
        for k, n, d in STATS:
            put(im, x, y, n, 'bone')
            put(im, x + 160, y, str(st.stats[k]), 'ember')
            bar(im, x + 46, y + 3, 108, min(1, (st.stats[k] + 1) / 26))
            y = self.para(im, x, y + 11, self.lw - 20, d, 'dim') + 7
        x, w, y = self.plate(im, W, 'So far')
        t = int(st.time)
        for a, b in (('Awake for', f'{t // 3600}h {t % 3600 // 60:02d}m'), ('Went out', f'{st.deaths} times'), ('Put out', f'{st.snuffed} of them'), ('Light', str(st.max_hp)), ('Breath', str(st.max_st)), ('Voice', str(st.max_scream)), ('Next', f'{level_cost(st.level)} grain, at a hearth')):
            put(im, x, y, a, 'dim')
            put(im, x + 64, y, b, 'bone')
            y += 13
        if st.names:
            y += 4
            rule(im, x, x + w, y)
            y += 7
            for nm, who in st.names[-5:]:
                if y > H - 40:
                    break
                y = self.para(im, x, y, w, f'{nm}, who {who}.' if not who.startswith('was ') and False else f'{nm}. {who.capitalize()}.', 'faint')
        self.hints(im, H, ('TAB', 'Close'))

    # ── the thing in front of the sun ──────────────────────────────────────────────────────
    def hold(self):
        n = LEAVES[self.leaf]
        k, have = self.cur
        self.sunny = n not in ('Pages', 'Map')
        on = n in ('Weapons', 'Charms', 'Things') and have
        for m in self.motes:
            m.show(on)
        if n == 'Weapons':
            pics = moving(k) if have else [shadow(moving(k)[0])]
        elif on:
            pics = [self.icon(k, 96)]
        elif n == 'You':                                         # your number, where the light should be
            t = FONT.render(str(self.g.st.level), 'bone')
            pics = [t.resize((t.width * 8, t.height * 8), Image.NEAREST)]
        else:
            pics = []
        if (n, k, have) != self.was:
            self.was, self.came = (n, k, have), self.t
        self.pics, self.shown = pics, None
        if not pics:
            self.item.set(None)
        self.hover()

    def hover(self, dt=0.0):
        self.t += dt
        t, cx = self.t, self.cx
        cy = self.shape[1] / 2 - self.top_y - self.ph / 2
        f = int(t * 5) % TURNS
        for i, q in enumerate(self.sun):
            q.show(self.sunny and i == f)
            q.place(cx, cy)
        if self.pics:
            i = int(t * 11) % len(self.pics)
            if i != self.shown:
                self.shown = i
                self.item.set(self.pics[i])
            k = min(1, (t - self.came) / .22)
            k = 1 - (1 - k) ** 3
            self.item.alpha(k)
            self.item.place(cx, cy + math.sin(t * 1.5) * 3 - 14 * (1 - k))
            y0, y1 = cy - SUN - 16, cy + SUN * .7
            for i, m in enumerate(self.motes):
                k = (i / len(self.motes) + t * .22) % 1
                m.alpha(math.sin(k * math.pi))
                m.place(cx + math.sin(i * 2.4) * 46 + math.sin(k * 7 + t + i) * 5, y0 + (y1 - y0) * k)
        if dt and mouse.moving:
            r = self.under()
            if r and r[4] == 'item' and r[5] != self.sel:
                self.sel = r[5]
                self.g.snd.play('inv_tick', .3)
                self.draw()

    def under(self):
        W, H = self.shape
        x, y = mouse.x * H + W / 2, H / 2 - mouse.y * H
        return next((r for r in self.rects if r[0] <= x < r[2] and r[1] <= y < r[3]), None)

    # ── hands on ───────────────────────────────────────────────────────────────────────────
    def input(self, k):
        g = self.g
        if k in ('tab', 'escape', 'right mouse down') or k == 'm' and LEAVES[self.leaf] == 'Map':
            g.snd.play('inv_close', .5)
            self.ui.pop()
            return
        if k == 'm':
            return self.turn(4)
        if k == 'h':
            self.ui.close_all()
            g.area.guide_me()
            return
        if k in ('q', 'r'):
            g.snd.play('map_rustle', .5)
            return self.turn(self.leaf + (1 if k == 'r' else -1))
        if len(k) == 1 and k in '123456789':                      # the same numbers as outside
            if LEAVES[self.leaf] != 'Weapons':
                self.turn(0)
            self.sel = int(k) - 1
            return self.take()
        if k == 'left mouse down':
            r = self.under()
            if r is None:
                return
            if r[4] == 'leaf':
                g.snd.play('map_rustle', .5)
                return self.turn(r[5])
            self.sel = r[5]
            return self.take()
        if k in ('e', 'enter', 'space'):
            return self.take()
        if k == 'f' and LEAVES[self.leaf] == 'Weapons' and self.cur[1]:
            from .cutscenes import tale
            w = self.cur[0]
            self.ui.close_all()
            g.show(lambda c: tale(c, w))
            return
        n = len(self.items)
        if not n:
            return
        c = getattr(self, 'cols', 1)
        d = {'a': -1, 'left arrow': -1, 'd': 1, 'right arrow': 1, 'w': -c, 'up arrow': -c, 's': c, 'down arrow': c, 'scroll up': -1, 'scroll down': 1}.get(k.replace(' hold', ''))
        if d:
            s = self.sel + d
            if 0 <= s < n:
                self.sel = s
                g.snd.play('inv_tick', .35)
                self.draw()

    def take(self):
        g, st, p = self.g, self.g.st, self.g.p
        k, have = self.cur
        n = LEAVES[self.leaf]
        if not have:
            g.snd.play('inv_nope', .4)
            return self.draw()
        if n == 'Weapons':
            if k in st.slots:
                if p.weapon != k:
                    st.slot = st.slots.index(k)
            elif None in st.slots:
                st.slot = st.slots.index(None)
                st.slots[st.slot] = k
            else:                                                 # the bow keeps its place unless it is the one being put down
                i = 1 - st.slots.index('doomstring') if 'doomstring' in st.slots and k != 'doomstring' else st.slot
                st.slots[i] = k
                st.slot = i
            p.swap_t = .34
            p.vmodel.equip()
            g.snd.play('inv_take', .7)
        elif n == 'Charms':
            if k in st.worn:
                st.worn.remove(k)
            elif len(st.worn) < st.charm_slots:
                st.worn.append(k)
            else:
                g.toast('The cord is full. Take one off first.')
                g.snd.play('inv_nope', .4)
                return
            g.snd.play('inv_take', .6)
        elif n == 'Pages':
            from .story import LORE
            self.ui.page(*LORE[k][:2], key=k)
            return
        elif k == 'lantern':
            self.ui.close_all()
            p.input('g')
            return
        self.draw()
