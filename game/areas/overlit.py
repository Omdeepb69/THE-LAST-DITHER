"""The Overlit.  Where all the light they took was put.  Drawn in black, on white."""
import math
import random

from panda3d.core import Vec2, Vec3, Vec4

from .. import story as S
from ..fx import LIGHTC, SPARK
from ..gfx import MeshBatch, Sprite
from ..level import CS
from ..things import Thing, Use, Veil, give
from .base import Area


class Shadow:
    """A strip of shade across the white.  You can stand on shade."""

    def __init__(self, a, name, i0, j0, i1, j1):
        lv = a.lv
        self.a, self.name = a, name
        lx = (i1 - i0) > (j1 - j0) if name != 'x' else True

        def ground(cs):
            return [c for c in cs if not lv.nofloor[c] and not lv.solid[c]]
        ends = []
        for sgn in (-1, 1):                                  # reach until it lies on something real
            for _ in range(9):
                row = [((i0 if sgn < 0 else i1), j) for j in range(j0, j1 + 1)] if lx else [(i, (j0 if sgn < 0 else j1)) for i in range(i0, i1 + 1)]
                g_ = ground(row)
                if g_:
                    ends.append(g_[0])
                    break
                if lx:
                    i0, i1 = (i0 - 1, i1) if sgn < 0 else (i0, i1 + 1)
                else:
                    j0, j1 = (j0 - 1, j1) if sgn < 0 else (j0, j1 + 1)
        self.ends = ends
        x0, z0, x1, z1 = lv.ox + i0 * CS, lv.oz + j0 * CS, lv.ox + (i1 + 1) * CS, lv.oz + (j1 + 1) * CS
        self.box = lv.collider(x0, -.6, z0, x1, .02, z1)
        self.box.on = False
        cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
        self.np = lv.dynamic(lambda b: b.box('white', x0 - cx, -.5, z0 - cz, x1 - cx, .02, z1 - cz, 2, (.86, .86, .86, 0)))
        self.np.setPos(cx, 0, cz)
        self.np.hide()
        self.c = (cx, cz)
        self.cells = (i0, j0, i1, j1)
        self.k = 0.0
        self.want = False
        self.long_x = lx
        self.setk(0)

    def setk(self, k):
        self.k = k
        self.np.setSx(1 if self.long_x else max(.03, k))
        self.np.setSz(max(.03, k) if self.long_x else 1)

    def force(self, on):
        self.want = on
        self.setk(1.0 if on else 0.0)
        self.box.on = on
        self.np.show() if on else self.np.hide()

    def update(self, dt):
        if self.want and self.k < 1:
            self.np.show()
            self.setk(min(1, self.k + dt * 1.4))
            self.box.on = self.k > .6
        elif not self.want and self.k > 0:
            self.setk(max(0, self.k - dt * 1.4))
            if self.k < .5:
                self.box.on = False
            if self.k <= 0:
                self.np.hide()


class Pole(Thing):
    """A gnomon.  Turn it, and the day moves."""

    def __init__(self, a, key, i, j, stops):
        x, z = a.c(i, j)
        super().__init__(a.g, x, z, 0, 3.2)
        self.a, self.key, self.stops = a, key, stops
        self.k = a.g.st.flags.get('pole_' + key, 0)
        a.lv.batch.cyl('white', x, 0, z, .2, 7, .06, sides=6, scale=2, col=(6, 6, 6, 1))
        a.lv.batch.cyl('whiteblock', x, 0, z, 1.0, .35, sides=8, scale=2, col=(2, 2, 2, 1))
        a.lv.pillar(x, z, .5, -1, 7)
        self.sh = a.lv.dynamic(lambda b: b.box('white', -.12, .02, .4, .12, .05, 9.5, 2, (.9, .9, .9, 0)))
        self.sh.setPos(x, 0, z)
        self.ang = self.stops[self.k][0]
        self.apply()

    def label(self):
        return 'Turn the pole'

    def use(self):
        n = len(self.stops)
        for _ in range(n):
            self.k = (self.k + 1) % n
            nd = self.stops[self.k][2] if len(self.stops[self.k]) > 2 else None
            if nd is None or self.g.st.has(nd):
                break
        self.g.st.set('pole_' + self.key, self.k)
        self.g.snd.play('door_grind', .6, 1.4)
        self.apply()

    def apply(self):
        for q, s in enumerate(self.stops):
            for b in s[1]:
                b.want = q == self.k

    def update(self, dt):
        w = self.stops[self.k][0]
        self.ang += ((w - self.ang + 180) % 360 - 180) * min(1, dt * 3)
        self.sh.setH(-self.ang)


class Area(Area):   # noqa: F811
    id = 'overlit'
    name, subtitle = 'The Overlit', 'this is where it goes'
    size = (84, 104)
    music = 'overlit'
    ambience = {'amb_high': .4}
    bright = True
    mood = dict(amb=(.42, .42, .42), sun=(.5, .5, .5), sun_dir=(.3, .6, .4), fog=(.03, .03, .03), dens=.011)
    note = 'The paper is not blank here. It is full.'

    def sky(self):
        self.dome((0, 0, 0), (.03, .03, .03), (.0, .0, .0), (0, 1, 0), 6)
        self.stars(120, 9, (.8, .8, .8), .15)
        self.ecl = None
        self.noon = self.sky_pic('dir:assets/eclipse', (.1, .75, 1), 34, (.9, .9, .9))

    def isle(self, i, j, r, ft='sand'):
        lv = self.lv
        lv.disc(i, j, r, 0, None, ft, '')
        self.isles.append((i, j, r))

    def plan(self):
        lv = self.lv
        self.isles = []
        lv.surface = 'ash'
        lv.surf = {'whiteblock': 'stone'}
        lv.kill_y = -16
        lv.tone = {'sand': .3, 'whiteblock': .42}
        lv.hole(0, 0, lv.nx - 1, lv.nz - 1, 40)
        lv.wt[:, :] = ''
        I = self.isle   # noqa: E741
        I(41, 9, 7.4), I(41, 27, 6.4), I(62, 32, 7.2), I(20, 32, 7.2), I(41, 48, 8.4, 'whiteblock'), I(18, 55, 7), I(65, 55, 8), I(41, 70, 6.4)
        I(74, 40, 3.4), I(13, 45, 3.4), I(24, 67, 3.4), I(60, 70, 3.4)
        lv.disc(41, 90, 11.2, 0, None, 'whiteblock', '')
        self.un_hole()
        # a paved way out onto it
        lv.carve(39, 16, 42, 21, 0, None, 'whiteblock', '')
        lv.carve(39, 77, 42, 79, 0, None, 'whiteblock', '')
        for i0, j0, i1, j1 in ((39, 16, 42, 21), (39, 77, 42, 79)):
            lv.nofloor[i0:i1 + 1, j0:j1 + 1] = False
        for i in range(1, lv.nx - 1):                               # the edge is inked, so you know
            for j in range(1, lv.nz - 1):
                if not lv.nofloor[i, j] and any(lv.nofloor[i + a, j + b] for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                    lv.cell_tint[(i, j)] = 3.2
        rnd = random.Random(12)
        # the undersides, hanging like roots
        for i, j, r in self.isles + [(41, 90, 11.2)]:
            x, z = self.c(i, j)
            lv.batch.cyl('sand', x, -9, z, r * .5, 9, r * CS * 1.02, sides=14, scale=4, col=(1.6, 1.6, 1.6, 1), cap=False)
        # standing stones and things left out in the sun
        for i, j, r in self.isles:
            for k in range(int(r * .8)):
                a, q = rnd.uniform(0, math.tau), rnd.uniform(.55, .9) * r
                x, z = self.c(i + math.cos(a) * q, j + math.sin(a) * q)
                if i == 41 and abs(math.cos(a)) < .5:
                    continue
                if rnd.random() < .5:
                    h = rnd.uniform(1.5, 6)
                    lv.box('whiteblock', x - .5, 0, z - .5, x + .5, h, z + .5, 2, (2.4, 2.4, 2.4, 1))
                else:
                    lv.plant(f'dir:assets/dead_tree_{rnd.randint(1, 4)}', x, z, rnd.uniform(5, 9), 1.6, solid=.35, y=0)
        for k in range(8):
            a = k / 8 * math.tau + .39
            x, z = self.c(41, 90)
            lv.column('whiteblock', x + math.cos(a) * 19.4, z + math.sin(a) * 19.4, .8, rnd.uniform(3, 9), 0, broken=k % 2 == 0, col=(2.4, 2.4, 2.4, 1))

    def un_hole(self):
        for i, j, r in self.isles + [(41, 90, 11.2)]:
            for a in range(self.lv.nx):
                for b in range(self.lv.nz):
                    if math.hypot(a - i, b - j) <= r:
                        self.lv.nofloor[a, b] = False

    def furnish(self):
        g, st, lv = self.g, self.g.st, self.lv
        self.spawn('start', 41, 5, 0)
        self.hearth('edge', 44, 9, 0)
        self.hearth('cup', 41, 45, 0)
        self.hearth('noon', 44, 70, 0)
        self.npc('The Cartographer', 'dir:assets/cartographer', 37, 4, self.talk_carto, size=3.3)
        W = lambda *a: Shadow(self, 'b', *a)   # noqa: E731
        self.b_e, self.b_w, self.b_n = W(47, 28, 55, 29), W(26, 28, 34, 29), W(40, 33, 41, 40)
        self.b_e2, self.b_w2, self.b_n2 = W(49, 51, 57, 52), W(25, 51, 33, 52), W(40, 56, 41, 64)
        self.b_a, self.b_b, self.b_c, self.b_d = W(68, 36, 71, 37), W(13, 38, 14, 41), W(22, 60, 23, 64), W(60, 62, 61, 67)
        self.bridges = [self.b_e, self.b_w, self.b_n, self.b_e2, self.b_w2, self.b_n2, self.b_a, self.b_b, self.b_c, self.b_d]
        self.poles = [Pole(self, 'a', 41, 27, [(90, [self.b_e]), (0, [self.b_n], 'pole_known'), (270, [self.b_w])]),
                      Pole(self, 'b', 41, 50, [(90, [self.b_e2]), (270, [self.b_w2]), (0, [self.b_n2], 'pole_tip')]),
                      Pole(self, 'c', 62, 32, [(200, []), (55, [self.b_a])]), Pole(self, 'd', 20, 32, [(160, []), (320, [self.b_b])]),
                      Pole(self, 'e', 18, 55, [(270, []), (25, [self.b_c])]), Pole(self, 'f', 65, 55, [(90, []), (335, [self.b_d])])]
        lv.flush_extra()
        self.notep('o_first', 38, 12)
        self.notep('o_shadow', 38, 26)
        self.notep('o_after', 23, 36)
        self.notep('o_nagai', 38, 71)
        # both side islands hold half of the pole's mark; seeing both lets it turn north
        for k, (i, j) in enumerate(((65, 36), (17, 28))):
            x, z = self.c(i, j)
            if not st.has(f'mark{k}'):
                Use(g, x, z, 'Lift the sun-weight', lambda k=k: self.weight(k), reach=3, when=lambda k=k: not st.has(f'mark{k}'))
                self.lv.sprite('img:assets/props/orb_lit' if False else 'dir:assets/props/orb_ember', x, z, 1.2, glow=.6)
        self.gift('a1', 'clinker', 4, 13, 45)
        self.gift('a2', 'charm', 'c_sun', 13, 47)
        self.gift('a3', 'ember', 1, 24, 67)
        self.gift('a4', 'clinker', 6, 60, 70)
        self.gift('a5', 'grain', 700, 61, 71)
        self.gift('a6', 'clinker', 3, 23, 27)
        self.gift('a7', 'grain', 420, 60, 27)
        self.gift('a8', 'clinker', 4, 69, 60)
        self.kneeler('k7', 14, 57)
        self.gift('tip', 'grain', 1, 0, 0) if False else None
        x, z = self.c(69, 52)
        if not st.has('pole_tip'):
            Use(g, x, z, 'Take the brass tip', self.take_tip, reach=3, when=lambda: not st.has('pole_tip'))
            self.tip_s = self.lv.sprite('img:assets/icons/lens.png', x, z, .9, glow=.8)
        v = Veil(g, *self.c(40.5, 78), 8.4, 'x', 0, 4.4)
        self.arena('shadow', 41, 92, 19.5, [v], (41, 74), self.won, enter=(32, 81, 50, 101), music='boss_shadow')
        # the cup: a table that is always laid
        x, z = self.c(37, 52)
        lv.sprite('img:assets/props/desk.png', x, z, 1.7, solid=.5)
        self.r.set_fx(invert=1.0, levels=6.0)
        self.foes('afterimage', (60, 34), (64, 29), (18, 34), (23, 31), (37, 45), (45, 52), (20, 58), (15, 52), (62, 58), (41, 73), (38, 68))
        self.foes('sunstruck', (66, 55))
        self.foe('sunstruck', 74, 40, elite=True, name='Ametsu', title='who looked up', sheet='sunstruck')
        self.foe('sunstruck', 20, 29, elite=False, when=lambda: st.has('mark1'))
        self.foes('folded', (44, 29), (61, 36), (22, 27), (46, 46), (64, 51), (18, 52), (44, 68))
        self.foes('wickman', (38, 29), (36, 50), (45, 9))
        self.foe('other', 24, 68, hp=170, grain=150)
        self.foes('cantor', (68, 58), (13, 55))
        self.says(39, 17, 42, 19, 'white', 'Somebody has drawn you in black so that you can be found.')

    def on_foe_dead(self, f):
        if f.name == 'Ametsu':
            give(self.g, 'weapon', 'corona')

    def weight(self, k):
        g, st = self.g, self.g.st
        st.set(f'mark{k}')
        g.snd.play('gift', .8)
        n = st.has('mark0') + st.has('mark1')
        g.toast('A sun-weight. The pole will go a little further round.' if n == 1 else 'The second weight. The first pole can point north now.')
        if n == 2:
            st.set('pole_known')
        g.save()

    def take_tip(self):
        g = self.g
        if any(f.alive and f.kind == 'sunstruck' and f.name != 'Ametsu' and f.dist() < 34 for f in g.foes):
            g.toast('It is too bright to look at while that thing is standing over it.')
            g.snd.play('inv_nope', .4)
            return
        g.st.set('pole_tip')
        self.tip_s.show(False)
        g.snd.play('gift', .9)
        g.toast('A brass tip. The pole at the Cup was too short to reach north.')
        g.save()

    def won(self):
        g = self.g
        give(g, 'item', 'lens')
        give(g, 'clinker', 8)

    def on_death(self):
        pass

    def talk_carto(self, g):
        st = g.st

        def sc():
            if not st.has('carto_over'):
                st.set('carto_over')
                yield from S.say(S.C, 'I do not come past the edge. My hat casts a shadow, and I am fond of it.', 'Do not feel sorry for the light. It does not feel sorry for you.')
            else:
                yield from S.say(S.C, 'Your nose is peeling.')
            opts, to = ['The Valley', 'Halftone', 'The Drafting House'], [('valley', 'boat'), ('halftone', 'boat'), ('drafting', 'boat')]
            opts.append('Stay')
            c = yield S.ask(*opts)
            if c < len(to):
                g.after(.1, lambda: g.travel(*to[c]))
        return sc()

    def links(self):
        out = []
        for b in self.bridges:
            if len(b.ends) == 2:
                q = tuple(b.ends)
                out += [q, q[::-1]]
            else:
                print('bridge with one end', b.cells, b.ends)
        return out

    def aim(self):
        st = self.g.st
        if 'lens' in st.items:
            return 'Go down. The other lens is in the dark' if 'pupil' not in st.items else 'The Count is above the works'
        if not st.has('pole_known'):
            return f"Lift the sun-weights  {int(st.has('mark0')) + int(st.has('mark1'))}/2"
        return 'Turn the poles north' if st.has('pole_tip') else 'The pole at the Cup is too short'

    def goal(self):
        st = self.g.st
        p = self.g.p
        i, j = self.lv.cell(p.x, p.z)
        if not st.has('pole_known'):
            return self.c(65, 36) if not st.has('mark0') else self.c(17, 28)
        if not st.has('pole_tip'):
            return self.c(69, 52)
        return self.c(41, 80)

    def tick(self, dt):
        for b in self.bridges:
            b.update(dt)

    def leave(self):
        self.r.set_fx(invert=0.0, levels=7.0)
