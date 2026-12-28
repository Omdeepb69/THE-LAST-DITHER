"""The Drafting House.  Where the Order was drawn.  Some of the drawings are wrong, and those are the ones to trust."""
import math
import random

from panda3d.core import Vec2, Vec3

from pixel_ui import BAYER

from .. import cutscenes as K
from .. import harbour as H
from .. import story as S
from ..cine import convo
from ..fx import INKC, LIGHTC
from ..gfx import MeshBatch, Sprite
from ..level import CS
from ..sea import Sea
from ..things import Thing, Use, Veil, give
from .base import Area


class Plate(Thing):
    """A place at the table.  Four of them have lost their numbers."""

    def __init__(self, a, r, c, x, z, y, val, fixed):
        super().__init__(a.g, x, z, y, 1.9)
        self.a, self.r, self.c_, self.val, self.fixed = a, r, c, val, fixed
        self.nd = None
        self.draw()

    def draw(self):
        from PIL import Image
        from pixel_ui import FONT
        from ..gfx import pil_to_tex, unit_quad
        if self.nd:
            self.nd.removeNode()
        im = Image.new('RGBA', (24, 24), (0, 0, 0, 0))
        px = im.load()
        for y in range(24):
            for x in range(24):
                d = math.hypot(x - 11.5, y - 11.5)
                if d < 11.5:
                    lit = self.val is not None and self.val < 8
                    px[x, y] = ((236, 230, 216, 255) if lit else (40, 38, 44, 255)) if d < 9.6 else (120, 84, 40, 255)
        if self.val is not None:
            t = FONT.render(str(self.val), 'ink' if self.val < 8 else 'bone')
            im.alpha_composite(t, ((25 - t.width) // 2, 8))
        q = unit_quad().copyTo(self.g.r.world)
        q.setPos(self.x, self.y + .02, self.z - .55)
        q.setP(-90)
        q.setScale(1.1)
        q.setShader(self.g.r.sh_sprite, 10)
        q.setTexture(pil_to_tex(im), 10)
        q.setTwoSided(True)
        from panda3d.core import Vec4
        q.setShaderInputs(uvr=Vec4(0, 0, 1, 1), tint=Vec4(1, 1, 1, 1) if self.fixed else Vec4(1.2, 1, .75, 1), local_l=Vec3(.5, .45, .4), flash=Vec4(0), dissolve=0.0, glow=.5, edge_hot=Vec3(1), edge_cold=Vec3(1), cells=Vec2(24, 24))
        q.setDepthOffset(2)
        self.nd = q

    def usable(self):
        return not self.fixed and not self.g.st.has('table')

    def label(self):
        return 'Turn the plate'

    def use(self):
        o = self.a.blank
        self.val = o[0] if self.val is None else o[(o.index(self.val) + 1) % len(o)]
        self.draw()
        self.g.snd.play('inv_tick', .8, .8)
        self.a.table_check()

    def remove(self):
        self.nd.removeNode()


class Area(Area):   # noqa: F811
    id = 'drafting'
    name, subtitle = 'The Drafting House', 'where it was all worked out'
    size = (72, 92)
    music = 'drafting'
    ambience = {'amb_drone': .22, 'amb_wind': .1}
    mood = dict(amb=(.21, .2, .2), sun=(.2, .19, .2), sun_dir=(.2, .8, -.4), fog=(.03, .028, .03), dens=.014)
    note = 'Sheet 40 is included. Sheet 40 is wrong.'

    def plan(self):
        lv = self.lv
        lv.surface = 'wood'
        lv.surf = {'floor': 'stone', 'cobble': 'stone', 'paper_plain': 'paper', 'paper': 'paper', 'marble': 'stone', 'bigstone': 'stone', 'boards': 'wood', 'water': 'water'}
        lv.wall_h = 8
        P, B = 'paper_plain', 'boards'
        # the dock and the front steps
        lv.carve(28, 1, 41, 8, -1.2, None, 'boards', '')
        lv.wt[:, :9] = ''
        dx0, dx1, dz0, dz1 = lv.ox + 28 * CS, lv.ox + 42 * CS, lv.oz + CS, lv.oz + 9 * CS
        H.piles(lv, (dx0, dx1), [dz0 + .1 + 3.9 * k for k in range(5)], -1.2)
        H.piles(lv, [dx0 + 7 * k for k in (1, 2, 3)], (dz0,), -1.2)
        H.beams(lv, dx0, dz0, dx1, dz1, -1.2, 'swe')
        for ax, bx in ((-160, dx0), (dx1, 160)):                             # the house stands straight up out of the sea
            lv.batch.box('bigstone', ax, -6, dz1, bx, -1.1, dz1 + .4, 2.4, (.6, .6, .64, 1), 'st')
        self.water = Sea(self, None, -2.35, box=(-200, dz0 - 190, 200, dz1 + .2))
        lv.carve(22, 9, 47, 9, -1.2, None, 'cobble', 'plaster')
        self.stairs(32, 9, 37, 10, -1.2, 0, 'z', wt='plaster')
        # entrance hall
        lv.carve(33, 11, 36, 11, 0, 3.6, 'floor', 'timber', 'timber')
        lv.carve(26, 12, 43, 25, 0, 8, 'floor', 'paper', 'timber')
        for i in (29, 40):
            for j in (15, 19, 23):
                lv.column('timber', *self.c(i, j), .4, 8, 0)
        self.lamp3(34.5, 14, 6), self.lamp3(30, 21, 5), self.lamp3(39, 21, 5)
        # grand stair, and the gallery over it
        self.stairs(32, 26, 37, 31, 0, 3.6, 'z', c=6, wt='paper', ct='timber')
        lv.carve(26, 32, 43, 35, 3.6, 5, B, 'paper', 'timber')
        self.lamp3(34.5, 33, 7.4)
        # west: the long corridor that is wrong
        lv.carve(4, 17, 25, 18, 0, 3.4, B, 'paper', 'timber')
        for i in range(5, 26, 4):
            self.lamp3(i, 17.5, 2.8, 8, (.75, .52, .3), candle=(i, 18))
        self.loop = (lv.ox + 13 * CS, lv.ox + 9 * CS)
        lv.carve(1, 14, 3, 21, 0, 3.4, P, 'shelf', 'timber')
        lv.solid[4, 14:17] = True
        self.lamp3(2, 19.5, 2.8, 9)
        # east: the stacks, sunk
        self.stairs(44, 17, 47, 18, 0, -1.6, 'x', c=4.6, wt='shelf', ct='timber')
        lv.carve(48, 8, 69, 30, -1.6, 6, B, 'shelf', 'timber')
        rnd = random.Random(4)
        for i in range(50, 68, 4):
            for j in (9, 10, 11, 13, 14, 15, 20, 21, 22, 24, 25, 26, 28, 29):
                if rnd.random() < .84:
                    lv.solid[i, j] = True
                    lv.wt[i, j] = 'shelf'
        for i, j in ((52, 12), (60, 12), (66, 18), (56, 18), (52, 23), (62, 27), (68, 10)):
            self.lamp3(i, j, 3.4, 11)
        # a way up from the stacks to the gallery (opens from above)
        self.stairs(54, 31, 56, 38, -1.6, 3.6, 'z', c=4.4, wt='paper', ct='timber')
        lv.carve(44, 33, 53, 34, 3.6, 3.6, B, 'paper', 'timber')
        lv.carve(54, 33, 53, 33, 3.6)
        lv.carve(50, 39, 56, 40, 3.6, 3.6, B, 'paper', 'timber')
        lv.carve(50, 35, 51, 39, 3.6, 3.6, B, 'paper', 'timber')
        self.lamp3(50.5, 37, 6)
        # north-west: the room with no north door (sheet forty)
        lv.carve(12, 33, 25, 34, 3.6, 3.6, B, 'paper', 'timber')
        lv.carve(10, 29, 19, 39, 3.6, 4.4, P, 'paper', 'timber')
        self.lamp3(14, 31, 6.4, 9)
        lv.carve(14, 40, 14, 40, 3.6, 3, 'timber', 'timber', 'timber')
        lv.carve(8, 41, 20, 50, 3.6, 3.6, 'inkwall', 'inkwall', 'inkwall')
        # the table
        lv.carve(34, 36, 35, 36, 3.6, 3.4, 'timber', 'timber', 'timber')
        lv.carve(27, 37, 42, 48, 3.6, 7, 'marble', 'paper', 'timber')
        self.lamp3(34.5, 42.5, 9, 18, (1.1, .9, .65))
        lv.carve(34, 49, 35, 50, 3.6, 3.4, 'timber', 'timber', 'timber')
        # the hall where Three waits
        lv.carve(25, 51, 44, 67, 3.6, 10, 'floor', 'inkwall', 'timber')
        for i in (27, 42):
            for j in range(53, 67, 4):
                lv.column('marble', *self.c(i, j), .55, 10, 3.6)
        for i, j in ((29, 54), (40, 54), (29, 64), (40, 64), (34.5, 59)):
            self.lamp3(i, j, 8.5, 17, (.85, .78, .7))
        # observatory, off the east side of the hall
        lv.carve(45, 58, 48, 59, 3.6, 3.4, 'timber', 'timber', 'timber')
        lv.disc(55, 58.5, 6.4, 3.6, None, 'sigilfloor', 'marble')
        self.lamp3(55, 55, 7, 13, (.7, .7, .85))
        # last hearth, then the page
        lv.carve(33, 68, 36, 69, 3.6, 3.6, 'timber', 'timber', 'timber')
        lv.carve(29, 70, 40, 73, 3.6, 5, B, 'paper', 'timber')
        lv.carve(33, 74, 36, 74, 3.6, 4.4, 'timber', 'timber', 'timber')
        # the page itself: whiter than anywhere else in the house
        lv.disc(34.5, 82.5, 8.6, 3.6, 14, 'paper_text', 'paper', 'timber')
        for k in range(6):
            a = k / 6 * math.tau
            self.lamp3(34.5 + math.cos(a) * 6, 82.5 + math.sin(a) * 6, 9, 17, (.62, .58, .52))
        # the shaft down, behind it
        lv.carve(42, 81, 47, 84, 3.6, 4, 'bigstone', 'cistern', 'cistern')
        self.lamp3(45, 82.5, 6, 8, (.4, .5, .6))
        self.dressing(rnd)

    def lamp3(self, i, j, y, rad=14, rgb=(1.0, .72, .42), candle=None):
        x, z = self.lv.ox + (i + .5) * CS, self.lv.oz + (j + .5) * CS
        self.lv.lamp(x, y, z, rad, rgb)
        if candle:
            self.candles(candle[0], candle[1], 0, .7, 3)

    def dressing(self, rnd):
        lv = self.lv
        for i, j in ((27, 13), (42, 13), (27, 24), (42, 24), (11, 30), (18, 38), (2, 15), (38, 71)):
            lv.sprite('img:assets/props/desk.png', *self.c(i, j), 1.7, solid=.5)
        for i, j in ((31, 12), (38, 12), (31, 25), (38, 25), (28, 34), (41, 34), (28, 38), (41, 38), (28, 47), (41, 47), (30, 72), (39, 72)):
            self.candles(i, j)
        # pages underfoot
        for k in range(90):
            i, j = rnd.randint(26, 43), rnd.choice((rnd.randint(12, 25), rnd.randint(51, 66)))
            if lv.solid[i, j]:
                continue
            x, z = self.c(i, j)
            lv.decal('paper_plain' if rnd.random() < .5 else 'paper_text', x + rnd.uniform(-.8, .8), float(lv.floor[i, j]) + .02 + k * .0002, z + rnd.uniform(-.8, .8), .5, .7, rot=rnd.uniform(0, 6))

    def furnish(self):
        g, st, lv = self.g, self.g.st, self.lv
        self.spawn('start', 34, 4, 0)
        self.spawn('boat', 34, 4, 0)
        self.spawn('shaft', 44, 82, 270)
        self.hearth('hall', 34, 15, 0)
        self.hearth('stacks', 67, 18, 270)
        self.hearth('end', 38, 71, 0)
        self.npc('The Cartographer', 'dir:assets/cartographer', 31, 2, self.talk_carto, size=3.3)
        H.moor(self, lv.ox + 28 * CS - 1.9, -2.35, lv.oz + 7.4, 0)
        # shortcuts
        self.door('up', 44, 33, 44, 34, 3.6, 'z', h=3.6, tex='timber', side=1, label='Lift the bar')
        # west end of the wrong corridor
        self.notep('d_back', 25, 19, dz=-1.9)
        self.notep('d_dark', 11, 36)
        self.notep('d_method', 28, 23)
        self.notep('d_table', 29, 45)
        self.gift('west', 'charm', 'c_quill', 2, 21) if 'c_quill' not in st.charms else self.gift('west', 'clinker', 4, 2, 21)
        self.gift('west2', 'kindling', 1, 2, 17)
        self.gift('west3', 'clinker', 3, 3, 14)
        self.gift('st1', 'clinker', 3, 69, 9)
        self.gift('st2', 'ember', 1, 49, 29)
        self.gift('st3', 'grain', 320, 65, 29)
        self.gift('gal', 'clinker', 2, 42, 35)
        self.gift('land', 'grain', 260, 56, 40)
        # sheet forty: a door that a light undoes
        self.darkdoor(14, 40, 14, 40, 3.6, 'x', h=3, tex='paper')
        self.gift('s40', 'pocket', 1, 9, 49)
        self.gift('s40b', 'clinker', 5, 19, 49)
        self.gift('s40c', 'grain', 500, 14, 49)
        self.notep('d_seven', 58, 59, prop='desk', size=1.7)
        self.gift('obs', 'charm', 'c_seven', 58, 61)
        # the table: a rule, twelve plates, four gaps
        self.blank = [5, 6, 9, 12]
        self.plates = []
        cx, cz = self.c(34, 42)
        lv2 = lv.dynamic(lambda b: b.box('timber', -4.6, 0, -4.6, 4.6, .16, 4.6, 2))
        lv2.setPos(cx + 1, 3.6, cz + 1)
        for r in range(4):
            for c in range(4):
                v = BAYER[r][c]
                hole = v in self.blank and not st.has('table')
                x, z = cx + 1 - 3.3 + c * 2.2, cz + 1 - 3.3 + r * 2.2
                self.plates.append(Plate(self, r, c, x, z, 3.78, None if hole else v, not hole))
        self.tdoor = self.door('table', 34, 49, 35, 49, 3.6, 'x', h=3.4, tex='door' if False else 'inkwall', need=lambda: st.has('table') or 'Sixteen places are set in front of it. Four of the plates are blank.', label='Push')
        # Three
        v1, v2 = Veil(g, *self.c(34.5, 51), 4.4, 'x', 3.6, 3.6), Veil(g, *self.c(34.5, 67), 8.4, 'x', 3.6, 4)
        self.v3 = v2
        self.arena('three', 34, 59, 17, [v1, v2], (34, 48), self.three_won, enter=(26, 53, 43, 66), intro=S.three_meet, music='boss_three')
        if not st.has('boss_three'):
            v2.close()
        # the Redactor
        v = Veil(g, *self.c(34.5, 74), 8.4, 'x', 3.6, 4.4)
        self.arena('redactor', 34, 85, 16, [v], (34, 72), self.red_won, enter=(27, 77, 42, 90), music='boss_redact')
        self.zero_page()
        self.shaft = self.door('shaft', 42, 82, 42, 83, 3.6, 'z', h=4, tex='paper_text', need=lambda: st.has('boss_redactor') or 'A wall of struck-out lines.', label='Pull the page aside')
        x, z = self.c(46, 82)
        lv.sprite('img:assets/props/grate.png', x, z, 1.8)
        Use(g, x, z, 'Climb down', lambda: g.travel('under', 'grate'), y=3.6, reach=3)
        if st.has('boss_three') and st.has('three_spared'):
            self.npc('Three', 'three', 31, 70, S.three_later, tint=1.4)
        self.crowd()

    def crowd(self):
        st = self.g.st
        self.foes('quillman', (30, 23), (40, 18), (28, 33), (41, 33), (52, 18), (62, 12), (66, 27), (16, 37))
        self.foes('folded', (36, 22), (52, 24), (58, 14), (58, 27), (64, 17), (8, 17), (18, 18), (31, 40), (12, 31), (51, 39))
        self.foes('inkling', (48, 12), (60, 21), (68, 24), (17, 32), (10, 44), (18, 46), (14, 47), (39, 45))
        self.foes('half', (24, 9), (45, 9))
        self.foe('gatepost', 34, 24, yaw=180)
        self.foe('other', 55, 60, hp=170, grain=130)
        self.foe('folded', 2, 18, elite=True)
        self.foes('wickman', (35, 34), (55, 36))
        self.foe('tickman', 34, 34, when=lambda: st.has('boss_shadow'))

    # ── the table ──────────────────────────────────────────────────────────────────────────
    def table_check(self):
        g = self.g
        if all(p.val == BAYER[p.r][p.c_] for p in self.plates):
            g.st.set('table')
            g.ui.say_line('', 'Nobody is sitting beside the person they will follow.')
            for p in self.plates:
                g.parts.burst((p.x, p.y + .2, p.z), 5, LIGHTC, 1, 3, .06, 1, 0, 1)
            g.after(1.0, lambda: self.tdoor.open())

    # ── fights ─────────────────────────────────────────────────────────────────────────────
    def spare(self, b):
        g = self.g
        if b.dying is not None or not b.alive:
            return
        b.alive = False
        b.hp = 0

        def sc():
            yield from convo(g, b, S.three_spared(g))
            yield ('fade', 1, .7)
            if b in g.foes:
                g.foes.remove(b)
            b.remove()
            g.on_foe_dead(b)
            self.npc('Three', 'three', 31, 70, S.three_later, tint=1.4)
            yield ('fade', 0, .7)
        g.run(sc())

    def three_won(self):
        g, st = self.g, self.g.st
        if not st.has('three_spared'):
            give(g, 'weapon', 'needle')
        give(g, 'clinker', 4)
        self.v3.open()

    def red_won(self):
        g, st = self.g, self.g.st
        give(g, 'clinker', 5)
        give(g, 'ember')
        self.zero_page()
        g.ui.say_line('', 'The ink runs off the floor, and off the last page, all the way down to the bottom line.')

    def zero_page(self):
        if self.g.st.has('boss_redactor'):
            self.notep('d_zero', 34, 87, size=1.6, label='Read the clean copy')

    def read(self, key):
        g = self.g
        if key == 'd_zero':
            g.st.set('knows_name')

            def sc():
                yield ('wait', .6)
                yield from K.scene(g, K.named)
            g.run(sc())

    def talk_carto(self, g):
        st = g.st

        def sc():
            if st.has('knows_name') and not st.has('carto_red'):
                st.set('carto_red')
                yield from S.say(S.C, "You were a long time in there.", "Did you find anything?")
                c = yield S.ask('Your handwriting.', 'No.')
                yield from S.say(S.C, '...' if c == 0 else 'Good. ...Good.', 'The wind is off the white place tonight. I can take you there. I would rather not.')
            else:
                yield from S.say(S.C, 'Mind your fingers. The ink is never quite dry.')
            opts, to = ['The Valley', 'Halftone'], [('valley', 'boat'), ('halftone', 'boat')]
            if st.has('boss_redactor'):
                opts.append('The white place')
                to.append(('overlit', 'start'))
            opts.append('Stay')
            c = yield S.ask(*opts)
            if c < len(to):
                yield from S.ferry(g, to[c][0])
                g.after(.1, lambda: g.travel(*to[c]))
        return sc()

    def aim(self):
        st = self.g.st
        if not st.has('table'):
            return 'Lay the table'
        if not st.has('boss_three'):
            return 'Somebody is waiting past the table'
        if not st.has('boss_redactor'):
            return 'Something is striking out the pages'
        if not st.has('knows_name'):
            return 'Read the clean page'
        n = ('lens' in st.items) + ('pupil' in st.items)
        return f'Two lenses fit the Count  {n}/2' if n < 2 else 'The Count is above the works'

    def goal(self):
        st = self.g.st
        if not st.has('table'):
            return self.c(34, 40)
        if not st.has('boss_three'):
            return self.c(34, 55)
        if not st.has('boss_redactor'):
            return self.c(34, 77)
        return self.c(44, 82)

    def tick(self, dt):
        """The corridor.  It goes nowhere if you look where you're going."""
        g, p = self.g, self.g.p
        self.water.update(dt)
        j = (p.z - self.lv.oz) / CS
        if 17 <= j < 19 and p.y < 2:
            a, b = self.loop
            px = getattr(self, '_px', p.x)
            if px > b >= p.x and px - p.x < 3:                 # crossing westward
                fx, _ = p.fwd()
                if fx < .15:                                   # facing where you go: the hall repeats
                    p.x += a - b
                    self.laps = getattr(self, 'laps', 0) + 1
                    if self.laps == 2:
                        g.ui.say_line('', 'You have passed this candle.')
                    elif self.laps == 6:
                        g.ui.say_line('', 'The same candle. It has not burned down at all.')
                else:
                    g.snd.play('hush', .6)
            self._px = p.x
        else:
            self._px = p.x
