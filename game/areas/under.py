"""The Under.  Where the dark ones were put so as not to upset anyone.  It connects to everything."""
import math
import random

from panda3d.core import Vec2, Vec3

from .. import foes as F
from .. import story as S
from ..cine import convo
from ..fx import ICHOR, LIGHTC, SPARK
from ..gfx import MeshBatch, Sprite
from ..level import CS
from ..things import Use, Veil, give
from .base import Area

QUEST = {                               # three seats that want to be called by name
    'n1': ('A small seat. Someone has scratched tally marks down one arm: hundreds, in fives.', ['Jobe', 'Mikori', 'Setsu', 'Haru'], 1, 'Mikori'),
    'n2': ('A seat patched with tarred cord. The knots are beautiful. The patch is not finished.', ['Setsu', 'Basaru', 'Jobe', 'Mikori'], 2, 'Jobe'),
    'n3': ('A seat with a cushion on it, and a street\'s worth of footprints round it.', ['Haru', 'Jobe', 'Nagai', 'Setsu'], 3, 'Setsu'),
}


class Area(Area):   # noqa: F811
    id = 'under'
    name, subtitle = 'The Under', 'they are not dead, we are told'
    size = (76, 92)
    music = 'under'
    ambience = {'amb_drip': .5, 'amb_drone': .3}
    mood = dict(amb=(.34, .37, .47), sun=(.26, .29, .38), sun_dir=(.1, 1, .1), fog=(.03, .038, .06), dens=.017)
    note = 'The Cartographer has written NOT SURVEYED across this one, and then, smaller, sorry.'
    death_lines = ('Somebody counts one more drip.', 'It is not so different down here.', 'They make room for you.')

    def sky(self):
        self.dome((0, 0, 0), (0, 0, 0))
        self.ecl = None

    def room(self, i0, j0, i1, j1, f, c=5.0, ft='cistern_floor', wt='cistern', ct='cistern', lamp=None, rgb=(.5, .62, .8), rad=13):
        self.lv.carve(i0, j0, i1, j1, f, c, ft, wt, ct)
        rgb = tuple(v * 1.9 for v in rgb)
        if lamp:
            x, z = self.c((i0 + i1) // 2, (j0 + j1) // 2)
            self.lv.lamp(x, f + lamp, z, rad, rgb)

    def plan(self):
        lv = self.lv
        lv.surface = 'stone'
        lv.surf = {'water': 'water', 'cistern_floor': 'water', 'boards': 'wood', 'bigstone': 'stone', 'soot': 'ash'}
        lv.uvs = 2.4
        lv.tone = {'cistern_floor': 1.7}
        rnd = random.Random(7)
        R = self.room
        # below the Drafting House shaft
        R(33, 3, 42, 10, 0, 6, lamp=4)
        # the long hall of pillars, waded
        R(22, 11, 53, 32, -1.2, 7.5)
        self.stairs(36, 11, 39, 12, 0, -1.2, 'z', c=6.4, wt='cistern', ct='cistern')
        for i in range(24, 53, 5):
            for j in range(14, 32, 5):
                lv.column('cistern', *self.c(i, j), .7, 7.5, -1.2, sides=8)
        for i, j in ((26, 16), (49, 16), (37, 23), (27, 28), (48, 28)):
            x, z = self.c(i, j)
            lv.lamp(x, 3.5, z, 17, (1.5, 1.9, 2.4))
        # west: the wall of names, long and narrow, climbing to the well
        self.stairs(18, 20, 21, 22, -.2, -1.2, 'x', c=5, wt='cistern', ct='cistern')
        R(8, 14, 17, 36, -.2, 6, 'bigstone', 'names', 'cistern', lamp=3.5)
        lv.lamp(*self._w(12, 17, 3), 12, (1.2, 1.0, .7)), lv.lamp(*self._w(12, 33, 3), 12, (1.2, 1.0, .7))
        self.stairs(10, 37, 13, 44, -.2, 4.4, 'z', c=4.6, wt='names', ct='cistern')
        R(8, 45, 15, 51, 4.4, 5, 'bigstone', 'cistern', 'cistern', lamp=3)
        # east: Kaseko's cistern: a drop shaft with a rim
        self.stairs(54, 20, 57, 22, -1.2, -.2, 'x', c=5, wt='cistern', ct='cistern')
        lv.disc(64, 21, 6.4, -.2, 12, 'bigstone', 'cistern', 'cistern')
        lv.disc(64, 21, 3.2, -1.0, 13, 'cistern_floor', 'cistern', 'cistern')
        lv.lamp(*self._w(64, 21, 5), 15, (1.3, 1.4, 1.5))
        # climbing from there to the temple hatch
        self.stairs(63, 28, 65, 38, -.2, 5.6, 'z', c=4.6, wt='cistern', ct='cistern')
        R(60, 39, 68, 45, 5.6, 4.6, 'bigstone', 'brick', 'brick', lamp=3)
        # north: three doors, three names
        self.stairs(36, 33, 39, 35, -1.2, -.2, 'z', c=5, wt='cistern', ct='cistern')
        R(30, 36, 45, 43, -.2, 6, 'bigstone', 'cistern', 'cistern', lamp=3.6)
        R(37, 44, 38, 45, -.2, 3.4, 'bigstone', 'cistern')
        R(28, 46, 47, 53, -.2, 6, 'cistern_floor', 'names', 'cistern', lamp=3.6)
        R(37, 54, 38, 55, -.2, 3.4, 'bigstone', 'cistern')
        R(26, 56, 49, 63, -.2, 6, 'cistern_floor', 'names', 'cistern', lamp=3.6)
        R(37, 64, 38, 65, -.2, 3.4, 'bigstone', 'cistern')
        # side rooms off the names
        R(22, 48, 27, 51, -.2, 3.6, 'soot', 'cistern'), R(48, 48, 54, 51, -.2, 3.6, 'soot', 'cistern')
        R(18, 58, 25, 62, -.2, 3.6, 'soot', 'cistern'), R(50, 58, 58, 62, -.2, 3.6, 'soot', 'cistern')
        for i, j in ((20, 60), (55, 60), (51, 49)):
            lv.lamp(*self._w(i, j, 2.4), 8, (.5, .45, .35))
        # the last dry step, and then down
        R(32, 66, 43, 69, -.2, 5, 'bigstone', 'cistern', 'cistern', lamp=3)
        self.stairs(35, 70, 40, 73, -.2, -2.6, 'z', c=5.4, wt='cistern', ct='cistern')
        lv.disc(37.5, 82, 8.8, -2.6, 16, 'cistern_floor', 'names', 'cistern')
        for k in range(8):
            a = k / 8 * math.tau + .39
            x, z = self.c(37.5, 82)
            lv.column('cistern', x + math.cos(a) * 14.6, z + math.sin(a) * 14.6, .8, 14, -2.6, sides=8)
        for a in range(4):
            x, z = self.c(37.5 + math.cos(a * 1.57 + .8) * 5, 82 + math.sin(a * 1.57 + .8) * 5)
            lv.lamp(x, 3, z, 19, (1.0, 1.2, 1.6))
        # the seats: rows and rows, and someone in most of them
        def seat(i, j, dx=0.0, dz=0.0):
            x, z = self.c(i, j)
            if lv.floor_at(x + dx, z + dz, 99) < -50:
                return
            t = rnd.random()
            lv.sprite('img:assets/props/' + ('sitter.png' if t < .62 else 'seat.png'), x + dx, z + dz, 1.7, solid=.4, tint=(1.15, 1.15, 1.25))
        for i in range(24, 53, 3):
            for j in (13, 18, 28, 31):
                if rnd.random() < .5 and not 34 < i < 41:
                    seat(i, j, rnd.uniform(-.3, .3), rnd.uniform(-.3, .3))
        for i in range(27, 49, 3):
            for j in (47, 52, 57, 62):
                if rnd.random() < .6 and not 35 < i < 41 and not lv.solid[i, j]:
                    seat(i, j)
        for j in range(15, 36, 3):
            seat(16, j)

    def _w(self, i, j, dy):
        x, z = self.c(i, j)
        return x, self.lv.floor_at(x, z, 99) + dy, z

    def furnish(self):
        g, st, lv = self.g, self.g.st, self.lv
        self.spawn('start', 37, 5, 0)
        self.spawn('grate', 37, 5, 0)
        self.spawn('well', 11, 48, 180)
        self.spawn('crypt', 64, 43, 180)
        self.hearth('grate', 40, 8, 0)
        self.hearth('names', 32, 39, 0)
        self.hearth('deep', 34, 68, 0)
        Use(g, *self.c(37, 3), 'Climb up', lambda: g.travel('drafting', 'shaft'), reach=3)
        # the two ways home, opened from below
        x, z = self.c(9, 50)
        lv.sprite('img:assets/props/grate.png', x, z, 1.8)
        Use(g, x, z, lambda: 'Climb the well' if st.has('well') else 'Tie the rope back', self.well, reach=3)
        x, z = self.c(66, 44)
        lv.sprite('img:assets/props/grate.png', x, z, 1.8)
        Use(g, x, z, lambda: 'Climb to the temple' if st.has('hatch') else 'Draw the bolt', self.hatch, reach=3)
        # Kaseko
        kx, kz = self.c(64, 22)
        self.kas = self.npc('Kaseko', 'kaseko', 64, 21, S.kaseko, bark=None if st.has('met_kaseko') else "Is that someone's FEET? Come round where I can see your feet!", tint=1.3)
        # names
        self.notep('u_names', 9, 25)
        self.notep('u_who1', 30, 15)
        self.notep('u_who2', 51, 49)
        self.notep('u_who3', 21, 50)
        self.notep('u_kaseko', 60, 24)
        self.notep('u_namue', 41, 67)
        self.doors = {}
        for k, j in (('n1', 45), ('n2', 55), ('n3', 65)):
            self.doors[k] = self.door(k, 37, j, 38, j, -.2, 'x', h=3.4, tex='names', label='Speak to the door', need=lambda k=k: self.ask_name(k))
            self.lv.sprite('img:assets/props/seat.png', *self.c(40, j - 2), 1.7, solid=.4)
        # what was put down here with them
        self.gift('u1', 'clinker', 5, 52, 12)
        self.gift('u2', 'grain', 600, 23, 31)
        self.gift('u3', 'ember', 1, 9, 35)
        self.gift('u4', 'clinker', 5, 57, 60)
        self.gift('u5', 'kindling', 1, 19, 59)
        self.gift('u6', 'grain', 700, 53, 49)
        self.gift('u7', 'clinker', 4, 67, 40)
        self.gift('u8', 'grain', 500, 69, 20)
        self.gift('u9', 'clinker', 6, 14, 46)
        self.kneeler('k5', 23, 49)
        v = Veil(g, *self.c(37.5, 73.5), 12.4, 'x', -2.6, 5)
        self.arena('namue', 37, 84, 16.5, [v], (37, 68), self.won, enter=(30, 76, 45, 90), music='boss_namue')
        self.crowd()
        self.says(34, 13, 41, 15, 'sit', 'None of them look up. They are being very patient.')
        self.light = None

    def crowd(self):
        st = self.g.st
        self.foes('inkling', (28, 21), (45, 25), (33, 29), (48, 18), (31, 17), (40, 27), (34, 50), (43, 58), (30, 60))
        self.foes('gloomer', (26, 25), (51, 23), (12, 28), (13, 20), (32, 48), (44, 50), (29, 57), (46, 61), (62, 41))
        self.foes('half', (12, 18), (10, 31), (42, 40), (24, 60), (52, 60), (12, 49))
        self.foes('cantor', (37, 30), (42, 47), (34, 62))
        self.foes('gatepost', (38, 41), (64, 37))
        self.foes('hound', (47, 30), (50, 29), (22, 60), (52, 61))
        self.foes('moth', (37, 38), (38, 38), (36, 24), (38, 24))
        self.foe('other', 11, 47, hp=180, grain=150)
        self.foe('inkling', 65, 31)

    # ── ways home ──────────────────────────────────────────────────────────────────────────
    def well(self):
        g, st = self.g, self.g.st
        if not st.has('well'):
            st.set('well')
            g.snd.play('gift', .7)
            g.toast('A way up into Halftone, from now on.')
            g.save()
            return
        g.travel('halftone', 'well')

    def hatch(self):
        g, st = self.g, self.g.st
        if not st.has('hatch'):
            st.set('hatch')
            g.snd.play('door_grind', .9)
            g.toast('A way up to the temple, from now on.')
            g.save()
            return
        g.travel('valley', 'crypt')

    # ── being called by name ───────────────────────────────────────────────────────────────
    def ask_name(self, k):
        g = self.g
        text, opts, right, name = QUEST[k]

        def sc():
            yield from S.say('', text, 'The door has no handle. It is waiting to be told who sat here.')
            c = yield S.ask(*opts, 'Say nothing')
            if c == right:
                yield from S.say('', f'"{name}."', 'Behind the stone, very quietly, someone says: here.')
                g.after(.1, lambda: self.doors[k].open())
            elif c < 4:
                yield from S.say('', 'Nobody answers. Something that is not anybody hears you calling.')
                for d in (-2, 2):
                    x, z = g.p.x + d, g.p.z - 3
                    f = F.make(g, 'inkling', x, z, small=True)
                    f.uid = None
                    g.foes.append(f)
        g.run(sc())
        return '...'

    # ── her ────────────────────────────────────────────────────────────────────────────────
    def small_light_stirs(self):
        """It has been with you the whole way.  Now it knows where it is."""
        g = self.g
        if g.st.has('light_gone'):
            return
        b = next((f for f in g.foes if f.kind == 'namue'), None)
        s = Sprite(g.r, 'dir:assets/onibi', (g.p.x, g.p.y + 1.4, g.p.z), 1.0, glow=1.0)
        g.st.set('light_gone')
        g.ui.say_line('', 'The small light comes out of your sleeve without being asked.')
        me = self

        class Go:
            def __init__(self):
                self.t = 0

            def update(self, dt):
                self.t += dt
                k = min(1, self.t / 3.2)
                e = k * k * (3 - 2 * k)
                a = Vec3(g.p.x, g.p.y + 1.5, g.p.z)
                c = b.centre() if b else a
                q = a + (c - a) * e
                s.move(q.x, q.y + math.sin(k * math.pi) * 1.5, q.z)
                s.tick(dt)
                g.r.steady['go'] = (Vec3(q.x, q.y + 1, q.z), 12, (1.2, .95, .6))
                if random.random() < .6:
                    g.parts.emit((q.x, q.y + .4, q.z), (0, .3, 0), (1, .9, .7), .06, 1.2, 0, 0, 1)
                if k >= 1:
                    g.r.steady['go'] = (Vec3(c.x, c.y, c.z), 15, (1.0, .8, .5))
                    if b:
                        b.lamp_in = True
                    g.r.flash_light(c, 26, (2.4, 2, 1.4), 1.2)
                    g.snd.play('lullaby_note', 1.0)
                    self.remove()
                    return False
                return True

            def remove(self):
                s.remove()
        g.add_fx(Go())

    def embrace(self, b):
        g = self.g
        if b.end > 900:
            return
        b.end = 999

        def sc():
            yield from convo(g, b, S.namue_embrace(g))
            yield ('fade', 1, 1.4)
            b.alive = False
            b.hp = 0
            if b in g.foes:
                g.foes.remove(b)
            b.remove()
            g.r.steady.pop('go', None)
            g.on_foe_dead(b)
            yield ('fade', 0, 1.6)
        g.run(sc())

    def won(self):
        g, st = self.g, self.g.st
        give(g, 'item', 'pupil')
        give(g, 'clinker', 8)
        g.r.steady.pop('go', None)
        x, z = self.c(37, 86)
        self.way_up()

    def way_up(self):
        g = self.g
        x, z = self.c(37, 88)
        Use(g, x, z, 'The iron stair, up to the works', self.to_count, reach=3.4)
        self.lv.sprite('img:assets/props/door_sixteen.png', x, z, 3.2, glow=.15)

    def to_count(self):
        g = self.g
        if 'lens' in g.st.items and 'pupil' in g.st.items:
            g.travel('count', 'start')
        else:
            g.toast('A brass door with two round hollows, one warm and one cold. You have only the cold half. The other must be where the light is.')

    def after_death(self):
        pass

    def enter(self, spawn):
        if self.g.st.has('boss_namue'):
            self.way_up()

    def aim(self):
        st = self.g.st
        if not st.has('boss_namue'):
            n = sum(f'under:{k}' in st.gone for k in ('n1', 'n2', 'n3'))
            return f'Say their names  {n}/3' if n < 3 else 'She is at the bottom'
        return 'The iron stair goes up to the Count' if 'lens' in st.items else 'The other lens is where the light went'

    def goal(self):
        st = self.g.st
        if not st.has('boss_namue'):
            for k, j in (('n1', 45), ('n2', 55), ('n3', 65)):
                if f'under:{k}' not in st.gone:
                    return self.c(37, j - 1)
            return self.c(37, 76)
        return self.c(37, 87)

    def tick(self, dt):
        g = self.g
        if random.random() < dt * 5:
            x, z = g.p.x + random.uniform(-9, 9), g.p.z + random.uniform(-9, 9)
            f = self.lv.floor_at(x, z, 99)
            if f > -50:
                g.parts.emit((x, f + 6, z), (0, -4, 0), (.5, .6, .75), .035, 1.0, 9, 0, .6)
