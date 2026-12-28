"""The Pier.  He has drawn himself somewhere to stand."""
import math
import random

from panda3d.core import Vec3

from .. import story as S
from ..cine import convo
from ..fx import LIGHTC, Pop, Shot
from ..gfx import Sprite
from ..level import CS
from ..sea import Sea
from ..things import Use, Veil, give
from .base import Area


class Area(Area):   # noqa: F811
    id = 'pier'
    name, subtitle = 'The Last of the Map', 'forty-second time'
    size = (58, 62)
    music = 'pier'
    ambience = {'amb_sea': .5, 'amb_wind': .3}
    mood = dict(amb=(.3, .29, .33), sun=(.6, .54, .52), sun_dir=(.18, .62, 1), fog=(.055, .05, .058), dens=.0095)
    ECL = (.0, .5, 1)
    note = 'The paper is blank. He is standing on it.'
    death_lines = ('He puts a blanket over you.', '"There. There. You always say that."', 'Forty-two.')

    def sky(self):
        self.dome((.01, .01, .018), (.08, .066, .07), (.4, .24, .14), self.ECL, 11)
        self.stars(320)
        self.ecl = self.sky_pic('dir:assets/eclipse', self.ECL, 34)

    def plan(self):
        lv = self.lv
        lv.surface = 'wood'
        lv.surf = {'paper': 'paper', 'paper_plain': 'paper', 'boards': 'wood'}
        lv.wt[:, :] = ''
        lv.uvs = 2.4
        lv.carve(27, 3, 30, 24, 0, None, 'boards', '')
        lv.carve(25, 8, 32, 11, 0, None, 'boards', '')
        lv.disc(28.5, 37, 12.2, 0, None, 'paper_plain', '')
        lv.disc(28.5, 37, 9, 0, None, 'paper', '')
        for j in range(3, 25, 4):
            for i in (27, 31):
                lv.batch.cyl('timber', lv.ox + i * CS, -6, lv.oz + j * CS, .17, 7, sides=6, scale=2)
        for i in (25, 33):
            for j in (8, 12):
                lv.batch.cyl('timber', lv.ox + i * CS, -6, lv.oz + j * CS, .17, 7, sides=6, scale=2)
        # the rim of the sheet curls
        x, z = self.c(28.5, 37)
        n = 40
        for k in range(n):
            a0, a1 = k / n * math.tau, (k + 1) / n * math.tau
            if abs(math.sin((a0 + a1) / 2) + 1) < .03:
                continue
            r, h = 24.4, .5 + .5 * math.sin(k * 1.3) ** 2
            P = lambda a, q, y: (x + math.cos(a) * q, y, z + math.sin(a) * q)   # noqa: E731
            lv.batch.poly('paper_plain', [P(a0, r, 0), P(a1, r, 0), P(a1, r + .8, h), P(a0, r + .8, h)], [(k / 3, 0), ((k + 1) / 3, 0), ((k + 1) / 3, .4), (k / 3, .4)], (.8, .8, .8, 1))
        self.water = Sea(self, None, -1.6, box=(-240, -220, 300, 330))

    def furnish(self):
        g = self.g
        self.spawn('start', 28, 4, 0)
        self.hearth('end', 31, 10, 0)
        self.notep('z_iri', 26, 10)
        self.lv.sprite('dir:assets/props/streetlamp', *self.c(26, 9), 3.6, glow=.4)
        g.r.steady[('pl',)] = (Vec3(*[self.c(26, 9)[0], 3, self.c(26, 9)[1]]), 11, (1.2, .74, .36))
        v = Veil(g, *self.c(28.5, 24.4), 8.4, 'x', 0, 4)
        self.arena('cartographer', 28, 40, 23, [v], (28, 21), lambda: None, enter=(20, 27, 37, 48), intro=S.carto_before, music='boss_carto')
        self.exit(28, 3, 'Back along the pier', 'valley', 'valley:pier')
        self.ally_t = 6.0
        self.ally = None

    def aim(self):
        st = self.g.st
        return 'Walk to the end of it' if not st.has('boss_cartographer') else None

    def goal(self):
        return self.c(28, 36)

    def tick(self, dt):
        """Look left."""
        g = self.g
        self.water.update(dt)
        bo = g.boss_on
        if not bo or not g.st.has('three_ally') or g.mode != 'play':
            return
        b = bo['bosses'][0]
        if b.phase < 2 or b.phase > 3 or not b.alive:
            return
        self.ally_t -= dt
        if self.ally is None and self.ally_t < 3:
            x, z = self.c(18, 38)
            self.ally = Sprite(g.r, 'three', (x, 0, z), 4.0, tint=(1.5, 1.5, 1.5))
            g.ui.say_line('Three', 'Hey! Zero! LEFT!')
            g.snd.play('dash', .7)
        if self.ally:
            self.ally.tick(dt)
        if self.ally_t <= 0 and self.ally:
            self.ally_t = 5.5
            p = Vec3(self.ally.pos.x, 1.6, self.ally.pos.z)
            d = b.centre() - p
            d.normalize()
            self.ally.play('hit3', True)
            g.after(.8, lambda: self.ally and self.ally.play('idle'))
            s = Shot(g, 'dir:assets/props/orb_lit', p, d * 34, b.max_hp * .022, size=.5, life=3, side='player', post=16, trail=[(1, 1, 1), (.6, .1, .2)])
            g.add_shot(s)
            g.snd.play_at('bow_release', p, .8, 1.1, 70)

    def on_death(self):
        self.drop_ally()

    def leave(self):
        self.drop_ally()

    def drop_ally(self):
        if self.ally:
            self.ally.remove()
            self.ally = None
        self.ally_t = 6.0

    def falls(self, b):
        g = self.g
        for f in list(g.fxs):
            f.remove()
        g.fxs.clear()
        for s in list(g.shots):
            s.remove()
        g.shots.clear()
        g.snd.music(None, 1.5)
        g.shake(.6)
        b.sp.play('kneel', True)
        g.ui.hud.bosses = []

        def sc():
            yield ('wait', 1.6)
            c = yield from convo(g, b, S.carto_after(g))
            from ..finale import Finale
            g.finale = Finale(g, ('pass', 'keep', 'remainder')[c], b)
            yield ('until', lambda: False)
        g.run(sc())
