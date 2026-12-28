"""The Count.  A machine that has been showing the same minute for a hundred years."""
import math
import random

from panda3d.core import Vec2, Vec3, Vec4

from .. import story as S
from ..fx import LIGHTC, SPARK, Pop
from ..gfx import MeshBatch, Sprite
from ..level import CS
from ..things import Thing, Use, Veil, give
from .base import Area


class Plat(Thing):
    """A tooth of the clock.  Moves on the beat, waits on the beat, carries whatever stands on it."""

    def __init__(self, a, pts, w=3.4, d=3.4, period=6.0, phase=0.0, tex='gears'):
        super().__init__(a.g, *a.c(*pts[0][:2]), 0)
        self.a, self.w, self.d, self.period, self.phase = a, w, d, period, phase
        self.pts = [(*a.c(i, j), y) for i, j, y in pts]
        self.np = a.lv.dynamic(lambda b: (b.box(tex, -w / 2, -.5, -d / 2, w / 2, 0, d / 2, 2), b.cyl('brass', 0, -3.4, 0, .25, 3, sides=6, scale=1.5)))
        lv = a.lv
        x0, x1 = min(p[0] for p in self.pts) - w / 2, max(p[0] for p in self.pts) + w / 2
        z0, z1 = min(p[1] for p in self.pts) - d / 2, max(p[1] for p in self.pts) + d / 2
        self.box = lv.collider(x0, -1, z0, x1, 0, z1)
        self.pos = None
        self.update(0)

    def usable(self):
        return False

    def update(self, dt):
        g = self.g
        n = len(self.pts)
        t = (g.clock / self.period + self.phase) % n
        k, f = int(t), t - int(t)
        f = max(0, min(1, (f - .32) / .5))
        f = f * f * (3 - 2 * f)
        a, b = self.pts[k], self.pts[(k + 1) % n]
        x, z, y = (a[q] + (b[q] - a[q]) * f for q in range(3))
        B = self.box
        if self.pos:
            ox, oz, oy = self.pos
            p = g.p
            if p.grounded and abs(p.x - ox) < self.w / 2 + .1 and abs(p.z - oz) < self.d / 2 + .1 and abs(p.y - oy) < .35 and not p.dead:
                nx, nz = p.x + x - ox, p.z + z - oz
                p.x, p.z, p.y = nx, nz, y
                p.safe = p.safe
        self.pos = (x, z, y)
        B.x0, B.x1, B.z0, B.z1, B.y0, B.y1 = x - self.w / 2, x + self.w / 2, z - self.d / 2, z + self.d / 2, y - .6, y
        self.np.setPos(x, y, z)
        self.x, self.z, self.y = x, z, y

    def remove(self):
        self.np.removeNode()


class Area(Area):   # noqa: F811
    id = 'count'
    name, subtitle = 'The Count', 'fourth minute'
    size = (70, 100)
    music = 'count'
    ambience = {'amb_tick': .45, 'amb_drone': .2}
    mood = dict(amb=(.4, .36, .3), sun=(.62, .5, .34), sun_dir=(-.3, .8, .4), fog=(.03, .024, .016), dens=.0125)
    note = 'Not a map. A drawing of gears, with a small arrow and the words YOU ARE WHEN.'
    death_lines = ('FOURTH.', 'It is still the fourth minute.', 'Nothing has moved.')

    def sky(self):
        self.dome((.01, .008, .006), (.05, .035, .02), (.3, .2, .08), (0, .5, 1), 9)
        self.stars(200, 6, (1, .85, .6))
        self.ecl = None

    def plan(self):
        lv = self.lv
        lv.surface = 'stone'
        lv.surf = {'gears': 'stone', 'boards': 'wood', 'brass': 'stone'}
        lv.wall_h = 10
        lv.kill_y = -18
        lv.uvs = 2.2
        G, B, U = 'gears', 'brass', 'rust'
        # the foot
        lv.carve(28, 3, 41, 12, 0, 7, G, U, U)
        lv.carve(33, 13, 36, 14, 0, 4, G, U, U)
        # the pit of teeth
        lv.carve(20, 15, 49, 38, 0, None, G, U)
        lv.hole(20, 19, 49, 35, 40)
        for i0, j0, i1, j1, f in ((33, 19, 36, 19, 0), (22, 24, 25, 27, 1.4), (44, 24, 47, 27, 1.4), (33, 28, 36, 30, 2.8)):
            lv.nofloor[i0:i1 + 1, j0:j1 + 1] = False
            lv.carve(i0, j0, i1, j1, f, None, G, U)
        lv.carve(20, 36, 49, 40, 4.2, None, G, U)
        # turning: the escapement hall (a square spiral, up)
        lv.carve(33, 41, 36, 42, 4.2, 4, G, U, U)
        lv.carve(22, 43, 47, 62, 4.2, 12, G, U, U)
        lv.fill(29, 48, 40, 57)
        self.stairs(41, 46, 46, 49, 4.2, 6.2, 'z', wt=B, c=8)
        lv.carve(41, 50, 47, 56, 6.2, 9, G, U, U)
        self.stairs(41, 57, 46, 60, 6.2, 8.2, 'z', wt=B, c=7)
        lv.carve(22, 61, 47, 64, 8.2, 6, G, U, U)
        lv.carve(22, 58, 28, 60, 8.2, 6, G, U, U)
        # a low way back
        # the lens door and the stair of minutes
        lv.carve(33, 65, 36, 66, 8.2, 4, G, U, U)
        lv.carve(27, 67, 42, 72, 8.2, 6, G, B, U)
        self.stairs(33, 73, 36, 77, 8.2, 11, 'z', c=5, wt=B, ct=U)
        lv.disc(34.5, 87.5, 9.6, 11, None, 'sigilfloor', B)
        for i, j, y, rad, rgb in ((34, 7, 5, 16, (1, .7, .36)), (34, 17, 4, 17, (1.3, .9, .45)), (24, 26, 5, 16, (1.4, .95, .45)), (46, 26, 5, 16, (1.4, .95, .45)), (34, 30, 7, 17, (1.4, .95, .45)), (24, 38, 8, 15, (1, .7, .36)), (45, 38, 8, 15, (1, .7, .36)),
                                  (25, 47, 9, 15, (1, .7, .36)), (44, 53, 11, 14, (1, .7, .36)), (25, 60, 12, 14, (1, .7, .36)), (44, 62, 12, 14, (1, .7, .36)), (34, 70, 12, 17, (1, .75, .42)), (34, 45, 9, 14, (.9, .62, .3))):
            x, z = self.c(i, j)
            lv.lamp(x, y, z, rad * 1.15, tuple(v * 1.45 for v in rgb))
        for k in range(8):
            a = k / 8 * math.tau + .2
            x, z = self.c(34.5, 87.5)
            lv.lamp(x + math.cos(a) * 12, 15, z + math.sin(a) * 12, 16, (.62, .46, .25))
        self.wheels = []
        rnd = random.Random(2)
        for i, j, y, r, ax, sp in ((19.6, 27, 4, 7, 'x', .25), (50.3, 24, 6, 8, 'x', -.2), (50.2, 34, 1, 5, 'x', .4), (19.7, 34, 9, 5, 'x', -.4), (34.5, 40.8, 14, 6, 'z', .3)):
            x, z = self.c(i, j)

            def wheel(b, r=r):
                b.cyl('gears', 0, 0, -.35, r, .7, sides=20, axis='z', scale=2)
                for q in range(14):
                    a = q / 14 * math.tau
                    cx, cy = math.cos(a) * (r + .4), math.sin(a) * (r + .4)
                    b.box('brass', cx - .5, cy - .5, -.3, cx + .5, cy + .5, .3, 1.5)
            n = lv.dynamic(wheel)
            n.setPos(x, y, z)
            if ax == 'x':
                n.setH(90)
            self.wheels.append((n, sp, ax))

    def furnish(self):
        g, st, lv = self.g, self.g.st, self.lv
        self.spawn('start', 34, 5, 0)
        self.hearth('foot', 38, 9, 0)
        self.hearth('gears', 24, 38, 0)
        self.hearth('top', 38, 70, 0)
        Use(g, *self.c(34, 3), 'Back down to the water', lambda: g.travel('under', 'under:deep'), reach=3)
        # the way over
        Plat(self, [(34.5, 20.4, 0), (24, 22.8, 1.4)], period=5.25)
        Plat(self, [(34.5, 20.4, 0), (45, 22.8, 1.4)], period=5.25, phase=1)
        Plat(self, [(24, 28.6, 1.4), (31.6, 29, 2.8)], period=4.5)
        Plat(self, [(45, 28.6, 1.4), (37.9, 29, 2.8)], period=4.5, phase=1)
        Plat(self, [(34.5, 31.7, 2.8), (34.5, 34.6, 4.2)], period=4.5, w=4.4)
        # a bridge that drops from the far side, so you need only do that once
        self.br = None
        x, z = self.c(41, 37)
        Use(g, x, z, 'Release the counterweight', self.bridge, reach=3, when=lambda: not st.has('count_bridge'))
        lv.sprite('img:assets/props/bell.png', x, z, 1.8)
        if st.has('count_bridge'):
            self.make_bridge()
        self.notep('c_minute', 30, 6)
        self.notep('c_brake', 29, 71)
        self.notep('c_letter', 40, 63)
        self.gift('m1', 'clinker', 8, 24, 25)
        self.gift('m2', 'grain', 1200, 46, 25)
        self.gift('m3', 'clinker', 10, 23, 59)
        self.gift('m4', 'ember', 1, 23, 62)
        self.gift('m5', 'pocket', 1, 47, 51)
        self.gift('m6', 'clinker', 8, 28, 44)
        self.gift('m7', 'grain', 1500, 46, 63)
        self.kneeler('k1', 27, 58)
        self.lens = self.door('lens', 33, 66, 36, 66, 8.2, 'x', h=4, tex='brass', label='Set the two lenses', need=self.lenses)
        v = Veil(g, *self.c(34.5, 77.6), 8.4, 'x', 11, 5)
        self.arena('apogee', 34, 87, 17, [v], (34, 71), self.won, enter=(27, 80, 42, 95), music='boss_apogee')
        self.model()
        if st.has('boss_apogee'):
            self.model_use()
        self.crowd()
        if st.has('three_spared'):
            self.npc('Three', 'three', 31, 69, S.three_later, tint=1.4)

    def crowd(self):
        self.foes('tickman', (31, 10), (39, 5), (28, 16), (41, 16), (30, 38), (40, 39), (25, 45), (44, 45), (44, 53), (30, 62), (38, 63))
        self.foes('gatepost', (34, 37), (44, 55))
        self.foes('sunstruck', (25, 54))
        self.foes('cantor', (22, 38), (46, 60), (25, 63))
        self.foes('folded', (36, 45), (34, 59 + 3), (25, 49))
        self.foes('afterimage', (46, 47), (24, 57))
        self.foe('other', 34, 63, hp=190, grain=160)
        self.foe('tickman', 24, 27, elite=True)

    def lenses(self):
        st = self.g.st
        if 'lens' in st.items and 'pupil' in st.items:
            self.g.ui.say_line('', 'One warm, one cold. The door looks at you with both, and lets you by.')
            return True
        return 'Two round hollows. One wants something warm, and one wants something cold.'

    def bridge(self):
        g = self.g
        g.st.set('count_bridge')
        g.snd.play('door_grind', 1.0)
        g.shake(.5)
        self.make_bridge()
        g.toast('The long bridge comes down.')
        g.save()

    def make_bridge(self):
        lv = self.lv
        x0, x1 = lv.ox + 39.5 * CS, lv.ox + 41.5 * CS
        z0, z1 = lv.oz + 18.5 * CS, lv.oz + 36.2 * CS
        n = 26
        for k in range(n):
            a, b = z0 + (z1 - z0) * k / n, z0 + (z1 - z0) * (k + 1) / n
            y = 4.2 * (k + .5) / n
            lv.box('brass', x0, y - .35, a, x1, y, b, 2)
        lv.flush_extra()

    # ── the model ──────────────────────────────────────────────────────────────────────────
    def model(self):
        """The little sun and the little moon."""
        lv, g = self.lv, self.g
        x, z = self.c(34.5, 87.5)
        self.mx, self.my, self.mz = x, 11 + 7.5, z + 14
        self.sun = Sprite(g.r, 'dir:assets/props/orb_ember', (self.mx, self.my, self.mz), 5, glow=1.0)
        self.moon = Sprite(g.r, 'img:assets/props/inkdisc.png', (self.mx, self.my, self.mz - .4), 5.0, glow=0)
        self.minute = 7.6 if g.st.has('saw_eclipse') else 4.0
        self.mt = self.minute
        self.place_moon()

    def place_moon(self):
        d = (self.minute - 3.7) * 2.4
        self.moon.move(self.mx + d, self.my + .1 * d, self.mz - .4)
        k = min(1, abs(d) / 5)
        self.r.steady[('model',)] = (Vec3(self.mx, self.my + 2, self.mz - 2), 8 + 24 * k, (.4 + 1.5 * k, .25 + 1.1 * k, .1 + .6 * k))

    def run_model(self, a, b):
        self.mt = b + (.6 if b == 7 else 0)
        self.g.snd.play('tick', 1.0, .6)

    def model_use(self):
        g = self.g
        x, z = self.c(34, 95)
        Use(g, x, z, lambda: 'Take off the brake' if not g.st.has('saw_eclipse') else 'The way down to the shore', self.brake, reach=3.6)
        self.lv.sprite('img:assets/props/desk.png', x, z + .6, 1.8)

    def brake(self):
        g = self.g
        if g.st.has('saw_eclipse'):
            g.travel('valley', 'valley:pier')
            return

        def sc():
            yield from S.eclipse_model(g)
            give(g, 'weapon', 'minutes')
            give(g, 'kindling')
            g.save()
        g.run(sc())

    def won(self):
        g = self.g
        give(g, 'clinker', 10)
        self.model_use()

    def aim(self):
        st = self.g.st
        if st.has('saw_eclipse'):
            return 'Go and find him'
        if st.has('boss_apogee'):
            return 'Take off the brake'
        return 'Set the two lenses' if 'count:lens' not in st.gone else 'Climb to the little sun'

    def goal(self):
        st = self.g.st
        if st.has('boss_apogee'):
            return self.c(34, 94)
        return self.c(34, 70) if 'count:lens' not in st.gone else self.c(34, 82)

    def links(self):
        """The platforms, for the checker."""
        P = [((34, 19), (24, 24)), ((35, 19), (45, 24)), ((24, 27), (33, 29)), ((45, 27), (36, 29)), ((34, 30), (34, 36))]
        return P + [q[::-1] for q in P]

    def tick(self, dt):
        for n, sp, ax in self.wheels:
            n.setR(n, sp * dt * 40)
        if abs(self.minute - self.mt) > .001:
            self.minute += max(-dt * .4, min(dt * .4, self.mt - self.minute))
            self.place_moon()
        self.sun.tick(dt)

    def leave(self):
        if hasattr(self, 'sun'):
            self.sun.remove()
            self.moon.remove()
