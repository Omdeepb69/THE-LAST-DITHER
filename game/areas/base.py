"""base.py  -  What every place has in common."""
import heapq
import math
import random

import numpy as np
from PIL import Image, ImageDraw
from panda3d.core import Vec2, Vec3, Vec4

from .. import foes as F
from ..bosses import make_boss
from ..fx import LIGHTC, SPARK
from ..gfx import MeshBatch, Sheet, Sprite, build_geom, pil_to_tex, texture, unit_quad
from ..level import CS, Level
from ..things import (Door, DarkDoor, Exit, Gift, Hearth, Lamp, NPC, Note, Thing, Trigger, Use, Veil)


class Area:
    id = 'base'
    name, subtitle = 'Nowhere', ''
    size = (40, 40)
    origin = None                      # world position of cell (0,0); default centres the grid
    music = None
    ambience = {'amb_drone': .35}
    bright = False                     # the Overlit lights itself
    always_card = False
    death_lines = ('It stays just as it is.', 'Somebody puts a blanket over you.', 'You were so nearly somewhere.', 'The picture holds.')
    mood = dict(amb=(.2, .2, .22), sun=(.25, .24, .25), sun_dir=(.35, .8, .5), fog=(.03, .03, .035), dens=.02)
    note = ''

    def __init__(self, g):
        self.g, self.r = g, g.r
        self.spawns = {}
        self.pop = []
        self.t = 0.0
        self.people = []
        self.once = set()
        self.kn = {}

    # ── making ─────────────────────────────────────────────────────────────────────────────
    def make(self):
        g = self.g
        nx, nz = self.size
        ox, oz = self.origin or (-nx * CS / 2, -nz * CS / 2)
        self.lv = g.lv = Level(g.r, nx, nz, seed=hash(self.id) % 999 if False else len(self.id) * 7 + nx, ox=ox, oz=oz)
        self.set_mood()
        self.sky()
        self.plan()
        self.lv.build()
        self.furnish()
        self.populate()
        self.seen = set(map(tuple, g.st.flags.get('map_' + self.id, [])))
        self._dirty = 0

    def set_mood(self, **kw):
        m = dict(self.mood, **kw)
        self.r.mood(m['amb'], m['sun'], m['sun_dir'], m['fog'], m['dens'])

    def plan(self):
        pass

    def furnish(self):
        pass

    def enter(self, spawn):
        pass

    def leave(self):
        pass

    def on_death(self):
        pass

    def after_death(self):
        pass

    def on_foe_dead(self, f):
        pass

    def read(self, key):
        pass

    def refresh_people(self):
        pass

    def lights_out(self, on):
        pass

    def call(self, name, *a):
        fn = getattr(self, name, None)
        if fn:
            fn(*a)

    def surface_at(self, x, z):
        i, j = self.lv.cell(x, z)
        if self.lv.inside(i, j):
            return self.lv.surf.get(self.lv.ft[i, j], self.lv.surface)
        return self.lv.surface

    # ── helpers for the plans ──────────────────────────────────────────────────────────────
    def c(self, i, j):
        return self.lv.at(i, j)

    def spawn(self, name, i, j, yaw=0, y=None):
        x, z = self.c(i, j)
        self.spawns[name] = (x, z, yaw) if y is None else (x, z, yaw, y)

    def foe(self, kind, i, j, **k):
        x, z = self.c(i, j)
        self.pop.append((kind, x, z, f'{self.id}:{kind}:{i}:{j}', k))

    def foes(self, kind, *cells, **k):
        for i, j in cells:
            self.foe(kind, i, j, **k)

    def patrol(self, kind, *cells, **k):
        self.foe(kind, *cells[0], patrol=[self.c(*q) for q in cells], **k)

    def populate(self):
        g = self.g
        for kind, x, z, uid, k in self.pop:
            if uid in g.downed or uid in g.st.gone:
                continue
            k = dict(k)
            cond = k.pop('when', None)
            if cond and not cond():
                continue
            f = F.make(g, kind, x, z, uid=uid, **k)
            g.foes.append(f)
        self.bosses()

    def bosses(self):
        """Put sleeping bosses back after a rest."""

    def hearth(self, hid, i, j, face=0, spawn_d=1.6, y=None):
        from . import HEARTH_NAMES
        x, z = self.c(i, j)
        full = f'{self.id}:{hid}'
        h = Hearth(self.g, full, HEARTH_NAMES[full][0], x, z, y=y)
        a = math.radians(face)
        self.spawns[full] = (x - math.sin(a) * spawn_d, z - math.cos(a) * spawn_d, face, h.y + .5)
        return h

    def gift(self, uid, kind, val, i, j, **k):
        uid = f'{self.id}:{uid}'
        if uid in self.g.st.gone:
            return None
        x, z = self.c(i, j)
        return Gift(self.g, uid, kind, val, x, z, **k)

    def notep(self, key, i, j, dx=0, dz=0, **k):
        x, z = self.c(i, j)
        return Note(self.g, key, x + dx, z + dz, **k)

    def exit(self, i, j, label, area, spawn, **k):
        x, z = self.c(i, j)
        return Exit(self.g, x, z, label, area, spawn, **k)

    def door(self, uid, i0, j0, i1, j1, y, axis='x', **k):
        """A door filling the cells (i0..i1, j0..j1), thin along the other axis.  axis = the way it is wide."""
        lv = self.lv
        x0, z0 = lv.ox + i0 * CS, lv.oz + j0 * CS
        x1, z1 = lv.ox + (i1 + 1) * CS, lv.oz + (j1 + 1) * CS
        if axis == 'x':
            m = (z0 + z1) / 2
            z0, z1 = m - .2, m + .2
        else:
            m = (x0 + x1) / 2
            x0, x1 = m - .2, m + .2
        return Door(self.g, f'{self.id}:{uid}', x0, z0, x1, z1, y, **k)

    def darkdoor(self, i0, j0, i1, j1, y, axis='x', **k):
        lv = self.lv
        x0, z0 = lv.ox + i0 * CS, lv.oz + j0 * CS
        x1, z1 = lv.ox + (i1 + 1) * CS, lv.oz + (j1 + 1) * CS
        if axis == 'x':
            z1 = z0 + .5
        else:
            x1 = x0 + .5
        return DarkDoor(self.g, x0, z0, x1, z1, y, **k)

    def trigger(self, i0, j0, i1, j1, fn, uid=None, **k):
        lv = self.lv
        return Trigger(self.g, lv.ox + i0 * CS, lv.oz + j0 * CS, lv.ox + (i1 + 1) * CS, lv.oz + (j1 + 1) * CS, fn, f'{self.id}:{uid}' if uid else None, **k)

    def says(self, i0, j0, i1, j1, uid, line, who=''):
        self.trigger(i0, j0, i1, j1, lambda: self.g.ui.say_line(who, line), 'say_' + uid)

    def npc(self, name, sheet, i, j, talk, **k):
        x, z = self.c(i, j)
        n = NPC(self.g, name, sheet, x, z, lambda: talk(self.g), **k)
        self.people.append(n)
        return n

    def kneeler(self, key, i, j, **k):
        """One of the four who never got up to bite anyone."""
        from ..story import kneeler
        x, z = self.c(i, j)
        n = NPC(self.g, 'One Who Kneels', 'img:assets/props/sitter.png', x, z, lambda: kneeler(self.g, key), size=1.9, tint=1.7, **k)
        n.text = 'Sit with it'
        n.label = lambda: 'Kneel beside it'
        n.struck = lambda how: None
        self.kn[key] = n
        self.kneel_look(key)
        return n

    def kneel_look(self, k):
        n = self.kn.get(k)
        if not n:
            return
        q = self.g.st.given.get(k, 0)
        n.s.set(glow=min(.75, q * .1))
        key = ('kneel', k)
        if q:
            self.r.steady[key] = (Vec3(n.x, n.y + 1, n.z), 3 + q, (.16 * q, .11 * q, .06 * q))
        else:
            self.r.steady.pop(key, None)

    def glow(self, x, y, z, rad=10, rgb=(1.0, .62, .3), sheet=None, size=1.0):
        """A lamp you can see, and its light."""
        self.lv.lamp(x, y, z, rad, rgb)
        if sheet:
            return self.lv.sprite(sheet, x, z, size, y=y - size * .5, glow=.6)

    def torch(self, i, j, dx=0, dz=0, y=None, rad=10, rgb=(1.1, .66, .3)):
        x, z = self.c(i, j)
        x, z = x + dx, z + dz
        f = self.lv.floor_at(x, z, 999) if y is None else y
        self.lv.lamp(x, f + 2.6, z, rad, rgb)
        return self.lv.sprite('dir:assets/props/torch', x, z, 2.6, y=f, glow=.35)

    def candles(self, i, j, dx=0, dz=0, rad=6):
        x, z = self.c(i, j)
        x, z = x + dx, z + dz
        f = self.lv.floor_at(x, z, 999)
        self.lv.lamp(x, f + 1.0, z, rad, (.9, .56, .28))
        return self.lv.sprite('dir:assets/props/candles', x, z, 1.0, y=f, glow=.35)

    def stairs(self, i0, j0, i1, j1, f0, f1, axis='z', tex='bigstone', **k):
        self.lv.ramp(i0, j0, i1, j1, f0, f1, axis, ft=tex, **k)

    def arena(self, kind, i, j, rad, gates, outside, win, flag=None, music=None, kinds=None, yaw=180, intro=None, enter=None):
        """A boss waits at cell (i,j).  gates: Veils.  Crossing `enter` (cell box) begins it."""
        g = self.g
        flag = flag or 'boss_' + kind
        x, z = self.c(i, j)
        box = enter
        ox, oz = self.c(*outside)
        self._arena = getattr(self, '_arena', [])
        a = dict(kind=kind, x=x, z=z, rad=rad, gates=gates, flag=flag, kinds=kinds or [(kind, 0, 0)], yaw=yaw, music=music, win=win, outside=(ox, self.lv.floor_at(ox, oz, 999), oz), intro=intro)
        self._arena.append(a)
        lv = self.lv

        def go():
            if g.st.has(flag) or g.boss_on or not a.get('bs') or not all(b.alive for b in a['bs']):
                return

            def begin():
                g.start_boss(a['bs'], a['outside'], a['music'] or a['bs'][0].d['music'], a['win'], a['gates'])
            if not g.st.has(flag + '_met'):
                from ..cutscenes import meet
                g.st.set(flag + '_met')
                g.show(lambda c: meet(c, a), begin)
            elif not g.queue:
                begin()
        a['go'] = go
        if box:
            self.trigger(*box, go, repeat=True)
        return a

    def bosses(self):   # noqa: F811
        g = self.g
        for a in getattr(self, '_arena', []):
            if g.st.has(a['flag']):
                a['bs'] = []
                continue
            bs = []
            for k, dx, dz in a['kinds']:
                b = make_boss(g, k, a['x'] + dx, a['z'] + dz, (a['x'], a['z'], a['rad']), yaw=a['yaw'], flag=a['flag'])
                bs.append(b)
                g.foes.append(b)
            if len(bs) == 2:
                bs[0].link(bs[1])
            for v in a['gates']:
                v.open()
            a['bs'] = bs

    # ── the sky ────────────────────────────────────────────────────────────────────────────
    def dome(self, top, low, glow=(0, 0, 0), gdir=(0, .6, 1), pw=8.0):
        n, m = 24, 10
        v, c, t = [], [], []
        for a in range(m + 1):
            ph = (a / m - .15) * math.pi / 1.7
            for b in range(n + 1):
                th = b / n * math.tau
                d = (math.cos(ph) * math.sin(th), math.sin(ph), math.cos(ph) * math.cos(th))
                v.append([q * 100 for q in d])
                c.append([q * .5 + .5 for q in d] + [1])
        for a in range(m):
            for b in range(n):
                k = a * (n + 1) + b
                t += [(k, k + 1, k + n + 2), (k, k + n + 2, k + n + 1)]
        V = np.array(v, np.float32)
        nd = self.r.sky.attachNewNode(build_geom(V, np.zeros((len(V), 2)), np.array(c, np.float32), np.zeros((len(V), 3)), t, 'dome'))
        nd.setShader(self.r.sh_dome, 5)
        nd.setTexture(self.g.white_tex, 5)
        nd.setShaderInputs(sky_top=Vec3(*top), sky_low=Vec3(*low), sky_glow=Vec3(*glow), glow_dir=Vec3(*gdir), glow_pow=pw)
        nd.setBin('background', 0)
        self.dome_np = nd
        return nd

    def sky_pic(self, sheet, d, size, col=(1, 1, 1), order=5):
        """A picture hung in the sky in direction d; size in degrees."""
        s = Sheet.get(sheet)
        q = unit_quad().copyTo(self.r.sky)
        w = 2 * 90 * math.tan(math.radians(size / 2))
        q.setScale(w * s.fw / s.fh, w, 1)
        d = Vec3(*d).normalized()
        p = d * 90
        q.setPos(p)
        q.lookAt(0, 0, 0)
        # origin is bottom-centre: shift so the picture is centred
        q.setPos(q, 0, -.5, 0)
        q.setTexture(s.tex, 5)
        q.setShaderInput('uvr', s.uvr(0))
        q.setColorScale(*col, 1)
        q.setBin('background', order)
        q.setPythonTag('sheet', s)
        return q

    def stars(self, n=260, seed=4, col=(1, 1, 1), lo=.06):
        rnd = random.Random(seed)
        v, c, t = [], [], []
        for k in range(n):
            y = rnd.uniform(lo, 1)
            a = rnd.uniform(0, math.tau)
            r = math.sqrt(1 - y * y)
            d = Vec3(math.cos(a) * r, y, math.sin(a) * r)
            s = rnd.choice((.12, .16, .16, .24))
            rt = d.cross(Vec3(0, 1, 0)).normalized() * s
            up = rt.cross(d).normalized() * s
            p = d * 95
            b = len(v)
            for u in (-rt - up, rt - up, rt + up, up - rt):
                v.append(tuple(p + u))
                q = rnd.uniform(.3, 1)
                c.append((col[0] * q, col[1] * q, col[2] * q, 1))
            t += [(b, b + 1, b + 2), (b, b + 2, b + 3)]
        nd = self.r.sky.attachNewNode(build_geom(np.array(v, np.float32), np.zeros((len(v), 2)), np.array(c, np.float32), np.zeros((len(v), 3)), t, 'stars'))
        nd.setTexture(self.g.white_tex, 5)
        nd.setBin('background', 2)
        return nd

    ECL = (.18, .62, 1)

    def sky(self):
        self.dome((.012, .012, .02), (.055, .05, .06), (.25, .16, .1), self.ECL, 14)
        self.stars()
        self.ecl = self.sky_pic('dir:assets/eclipse', self.ECL, 24)

    # ── the map ────────────────────────────────────────────────────────────────────────────
    def map_note(self):
        return self.note or self.subtitle

    def map_image(self):
        lv = self.lv
        k = 2 if max(lv.nx, lv.nz) <= 84 else 1
        im = Image.new('RGBA', (lv.nx * k, lv.nz * k), (0, 0, 0, 0))
        d = im.load()
        for i in range(lv.nx):
            for j in range(lv.nz):
                if (i // 3, j // 3) not in self.seen or lv.solid[i, j]:
                    continue
                hole = lv.nofloor[i, j]
                edge = any(not lv.inside(i + a, j + b) or lv.solid[i + a, j + b] for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)))
                f = lv.floor[i, j]
                c = (44, 36, 30, 255) if edge else (120, 110, 96, 90) if hole else (120, 110, 96, max(30, min(150, int(80 + f * 9))))
                for a in range(k):
                    for b in range(k):
                        if edge or (i * k + a + j * k + b) % 2 == 0:
                            d[i * k + a, (lv.nz - 1 - j) * k + b] = c
        dr = ImageDraw.Draw(im)

        def m(x, z):
            return ((x - lv.ox) / CS * k, (lv.nz - (z - lv.oz) / CS) * k)
        for t in self.g.things:
            if isinstance(t, Hearth) and t.lit:
                a, b = m(t.x, t.z)
                dr.ellipse([a - 2, b - 2, a + 2, b + 2], fill=(214, 92, 34, 255))
        p = self.g.p
        a, b = m(p.x, p.z)
        y = math.radians(p.yaw)
        dr.polygon([(a + math.sin(y + o) * q, b - math.cos(y + o) * q) for o, q in ((0, 6), (2.5, 4), (-2.5, 4))], fill=(120, 14, 30, 255))
        bb = im.getbbox()
        im = im.crop(bb) if bb else im
        h = 150
        if im.height > h or im.width > 270:
            im = im.crop((max(0, min(int(a - (bb or (0, 0))[0] - 135), im.width - 270)), max(0, min(int(b - (bb or (0, 0))[1] - h // 2), im.height - h)), min(im.width, max(0, min(int(a - bb[0] - 135), im.width - 270)) + 270), min(im.height, max(0, min(int(b - bb[1] - h // 2), im.height - h)) + h)))
        return im

    # ── the small light ────────────────────────────────────────────────────────────────────
    def aim(self):
        """What you are trying to do, in a few words.  `3/5` at the end becomes diamonds."""
        return None

    def goal(self):
        """(x, z) of what matters next."""
        return None

    def path(self, a, b):
        """A* over the cells, doors ignored."""
        lv = self.lv
        q = [(0, a)]
        came, cost = {a: None}, {a: 0}
        while q:
            _, c = heapq.heappop(q)
            if abs(c[0] - b[0]) + abs(c[1] - b[1]) <= 1:
                out = []
                while c:
                    out.append(c)
                    c = came[c]
                return out[::-1]
            for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                n = (c[0] + di, c[1] + dj)
                if not lv.inside(*n):
                    continue
                k = cost[c] + 1
                if k < cost.get(n, 9e9) and (n in cost or lv.passable(c[0], c[1], n[0], n[1], 6)):
                    cost[n], came[n] = k, c
                    heapq.heappush(q, (k + abs(n[0] - b[0]) + abs(n[1] - b[1]), n))
        return None

    def guide_me(self):
        g = self.g
        if g.st.has('light_gone'):
            g.ui.say_line('', 'Nothing comes. It has gone where it was always going.')
            return
        if g.guide:
            return
        t = self.goal()
        if not t:
            g.ui.say_line('', 'The small light turns around you once, and waits.')
            return
        a, b = self.lv.cell(g.p.x, g.p.z), self.lv.cell(*t[:2])
        p = self.path(a, b)
        pts = [self.c(*q) for q in p[1:]] if p else [(g.p.x + (t[0] - g.p.x) * k / 8, g.p.z + (t[1] - g.p.z) * k / 8) for k in range(1, 9)]
        g.guide = Guide(g, pts or [t[:2]])
        g.add_fx(g.guide)
        g.snd.play('small_light', .6)

    # ── every frame ────────────────────────────────────────────────────────────────────────
    def update(self, dt):
        self.t += dt
        g = self.g
        self._dirty += dt
        if self._dirty > .4 and g.mode == 'play':
            self._dirty = 0
            i, j = self.lv.cell(g.p.x, g.p.z)
            n0 = len(self.seen)
            for a in range(-2, 3):
                for b in range(-2, 3):
                    if a * a + b * b < 6:
                        self.seen.add((i // 3 + a, j // 3 + b))
            if len(self.seen) != n0:
                g.st.flags['map_' + self.id] = [list(q) for q in self.seen]
        e = getattr(self, 'ecl', None)
        if e and not e.isEmpty():
            s = e.getPythonTag('sheet')
            i = int(self.t * 8) % s.n
            if i != getattr(self, '_ei', -1):
                self._ei = i
                e.setShaderInput('uvr', s.uvr(i))
        self.tick(dt)

    def tick(self, dt):
        pass


class Guide:
    """An Onibi no bigger than a thumb.  It has always known the way.  Ask yourself why."""

    def __init__(self, g, pts):
        self.g, self.pts, self.i = g, pts[:60], 0
        self.s = Sprite(g.r, 'dir:assets/onibi', (g.p.x, g.p.y + 1.3, g.p.z), .9, glow=1.0)
        self.x, self.y, self.z = g.p.x, g.p.y + 1.2, g.p.z
        self.life = 9.0

    def update(self, dt):
        g = self.g
        self.life -= dt
        if self.i < len(self.pts) and self.life > 0 and g.guide is self:
            tx, tz = self.pts[self.i]
            d = math.hypot(tx - self.x, tz - self.z)
            pd = math.hypot(self.x - g.p.x, self.z - g.p.z)
            if pd < 11:
                v = min(d, 9 * dt)
                self.x += (tx - self.x) / max(d, .01) * v
                self.z += (tz - self.z) / max(d, .01) * v
                if d < .8:
                    self.i += 1
            if pd < 6:
                self.life = max(self.life, 2.5)
            f = g.lv.floor_at(self.x, self.z, self.y + 2)
            if f > -50:
                self.y += (f + 1.3 + math.sin(g.clock * 3) * .15 - self.y) * min(1, dt * 5)
            self.s.move(self.x, self.y, self.z)
            self.s.tick(dt)
            g.r.steady['guide'] = (Vec3(self.x, self.y + .3, self.z), 5, (.75, .6, .4))
            if random.random() < dt * 14:
                g.parts.emit((self.x, self.y + .4, self.z), (0, .3, 0), (1, .9, .7), .05, .9, 0, 0, 1)
            return True
        self.remove()
        return False

    def remove(self):
        self.g.r.steady.pop('guide', None)
        self.s.remove()
        if self.g.guide is self:
            self.g.guide = None
