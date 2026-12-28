"""The Valley.  Where you always wake up."""
import math
import random

from panda3d.core import Vec2, Vec3, Vec4

from .. import cutscenes as K
from .. import story as S
from ..fx import LIGHTC, SPARK, Pop
from ..gfx import MeshBatch, Sprite
from ..harbour import moor
from ..level import CS, smooth
from ..peddler import Peddler
from ..things import Gift, Hearth, Thing, Use, Veil, give
from .base import Area

VALLEY_R, EDGE, CLIFF_R, WATER_Y = 118, 121, 128, -1.2
TEMPLE = (0, 92)
TY = 3.5
STONES = [(-72, 22), (78, 38), (34, -40)]
STALL = (10.5, 21)                                      # beside the road up, where nobody can miss him


def land(z):
    return smooth(-80, -55, z)


def height(x, z):
    h = math.sin(x * .05) * 2 + math.cos(z * .05) * 2 + math.sin(x * .2 + z * .1) * .7 + math.sin(x * .5) * math.cos(z * .5) * .4
    if h < 1:
        h = 1 + (h - 1) * .25
    rim = smooth(104, 134, math.hypot(x, z))
    h += rim * rim * 9 * land(z)
    w = 1 - smooth(27, 38, math.hypot(x - TEMPLE[0], z - TEMPLE[1]))
    h = h * (1 - w) + TY * w
    for sx, sz in STONES:                                   # each Stone has made itself a level place to stand
        w = 1 - smooth(6, 13, math.hypot(x - sx, z - sz))
        h = h * (1 - w) + height0(sx, sz) * w
    s = 1 - smooth(-90, -62, z)
    return h * (1 - s) - 8 * s


def height0(x, z):
    h = math.sin(x * .05) * 2 + math.cos(z * .05) * 2
    return max(1.2, h) + .6


def path_x(z):
    return math.sin(z * .055) * 5.5


class Stone(Thing):
    """A Lantern Stone.  It wants to be woken by the voice in the string."""
    strikable = True
    height = 5.0

    def __init__(self, a, i, x, z):
        super().__init__(a.g, x, z, reach=3.2, radius=1.2)
        self.a, self.i = a, i
        self.lit = a.g.st.has(f'stone{i}')
        self.s = None
        a.g.lv.pillar(x, z, 1.0, self.y - 1, self.y + 5)
        self.look()

    def look(self):
        if self.s:
            self.s.remove()
        self.s = Sprite(self.g.r, f"dir:assets/lantern_stone/{self.i}/{'lit' if self.lit else 'dormant'}", (self.x, self.y, self.z), 6.4, glow=.35 if self.lit else 0)
        k = ('stone', self.i)
        if self.lit:
            self.g.r.steady[k] = (Vec3(self.x, self.y + 3.4, self.z), 17, (1.5, .9, .42))

    def usable(self):
        return not self.lit

    def label(self):
        return 'Put your hand on the Stone'

    def use(self):
        st = self.g.st
        if 'doomstring' not in st.weapons:
            self.g.toast('It hums under your palm. It is waiting to be called, by something you have not got. Somebody keeps a lamp at the temple. Ask there.')
        else:
            self.g.toast('It hums under your palm. It is waiting to be called. Draw the bow.')

    def struck(self, how):
        if self.lit:
            return
        if how != 'arrow':
            self.g.snd.play('hit_stone', .6)
            self.g.toast('It does not wake for iron. It wants the string.')
            return
        g = self.g
        if not g.st.has('met_oshemi'):
            g.snd.play('hit_stone', .6)
            g.toast('It heard that. It does not know who is asking. Somebody keeps a lamp at the temple. Go there first.')
            return
        self.lit = True
        g.st.set(f'stone{self.i}')
        self.look()
        g.snd.play('stone_ring', 1.0)
        g.shake(.4)
        g.r.flash_light((self.x, self.y + 3, self.z), 34, (2.4, 1.7, .9), 1.4)
        g.parts.burst((self.x, self.y + 3, self.z), 60, SPARK, 5, 8, .1, 1.6, 4, 1)
        self.a.stone_woken(self)

    def update(self, dt):
        if self.lit:
            self.s.tick(dt)

    def remove(self):
        self.s.remove()


class Area(Area):   # noqa: F811
    id = 'valley'
    name, subtitle = 'The Valley', 'where you always wake'
    size = (134, 134)
    origin = (-134, -134)
    music = 'valley'
    ambience = {'amb_wind': .42, 'amb_drone': .3}
    mood = dict(amb=(.27, .26, .29), sun=(.62, .55, .52), sun_dir=(.18, .62, 1), fog=(.06, .052, .058), dens=.0105)
    ECL = (.18, .62, 1)
    note = 'The cliffs are inked twice over. Past the pier the paper is blank.'

    def sky(self):
        self.dome((.01, .01, .018), (.07, .06, .068), (.34, .2, .12), self.ECL, 12)
        self.stars(300)
        self.ecl = self.sky_pic('dir:assets/eclipse', self.ECL, 27)

    # ── the land ───────────────────────────────────────────────────────────────────────────
    def plan(self):
        lv, st = self.lv, self.g.st
        lv.uvs = 2.6
        lv.uvt = {'ash': 5.0}
        lv.surface = 'ash'
        lv.surf = {'bigstone': 'stone', 'floor': 'stone', 'boards': 'wood', 'sigilfloor': 'stone', 'crypt': 'stone'}

        def mask(x, z):
            return math.hypot(x, z) < EDGE and height(x, z) > WATER_Y - .6          # down the beach, and a little way in

        def wet(x, y, z):
            return 1.0 if z > -50 else 1 - .62 * (1 - smooth(WATER_Y + .1, WATER_Y + 1.0, y))
        lv.shade = wet
        lv.ground(height, mask, 'ash')
        lv.wt[:, :] = ''
        self.cliffs()
        self.sea()
        self.pier()
        self.temple()
        self.forest()
        # round the campfire
        for x, z, s in ((3.6, 3.2, .9), (-3.4, 2.4, .8)):
            self.lv.plant('dir:assets/skull_flag', x, z, 4 * s)

    def cliffs(self):
        """The ring of rock round the valley, open toward the sea: two walls of it, one behind the other,
        with a broken crest, dead vines over the lip, and what has fallen off lying at the foot."""
        lv, b = self.lv, self.lv.batch
        SEG, ROW, T = 200, 7, math.tau
        light = Vec3(.35, .8, .5).normalized()

        def relief(a, f):                                        # bulges, ledges and gullies
            r = 2.4 * math.sin(a * 29 + f * 4.1) + 1.7 * math.sin(a * 13 - f * 6.3 + 1) + 1.1 * math.sin(a * 61 + f * 9) + .8 * math.sin(a * 97 - f * 3)
            return r * .62 + 1.6 * max(0.0, math.sin(f * math.pi * 3 + a * 5)) ** 6 + f * 3
        for li, (off, tall, lum) in enumerate(((0, 1.0, 1.0), (8, 1.4, .62))):
            cols, u = [], 0.0
            for i in range(SEG + 1):
                a = i / SEG * T
                r0 = CLIFF_R + off + 3 * math.sin(a * 7) + 2 * math.sin(a * 13 + 1)
                x0, z0 = math.cos(a) * r0, math.sin(a) * r0
                L = land(z0)
                if L < .04:
                    cols.append(None)
                    continue
                k = smooth(.04, .5, L)
                base = height(x0, z0) - 3
                if L < .5:
                    base = min(base, WATER_Y - 3)
                H = (26 + 6 * math.sin(a * 5) + 4 * math.sin(a * 11 + 2)) * tall * k + 2
                pts = []
                for j in range(ROW + 1):
                    f = j / ROW
                    r = r0 + relief(a + li, f) * (.4 + .6 * k)
                    pts.append(Vec3(math.cos(a) * r, base + (4 + H) * f, math.sin(a) * r))
                if cols and cols[-1]:
                    u += (pts[0] - cols[-1][1][0]).length() / 6
                cols.append((a, pts, u, base))
            for i in range(SEG):
                A, B = cols[i], cols[i + 1]
                if not A or not B:
                    continue
                tex = f'assets/cliff/face/{(i // 10) % 3}.png'
                for j in range(ROW):
                    q = [(A[1][j], A[2], A[3]), (B[1][j], B[2], B[3]), (B[1][j + 1], B[2], B[3]), (A[1][j + 1], A[2], A[3])]
                    for tri in ((0, 1, 2), (0, 2, 3)):
                        p = [q[n][0] for n in tri]
                        nrm = (p[1] - p[0]).cross(p[2] - p[0])
                        nrm.normalize()
                        if nrm.x * p[0].x + nrm.z * p[0].z > 0:
                            nrm = -nrm
                        sh = (.62 + .95 * max(0.0, nrm.dot(light))) * (.62 + .38 * (j + .5) / ROW) * lum
                        b.poly(tex, [tuple(v) for v in p], [(q[n][1], (q[n][0].y - q[n][2]) / 12) for n in tri], (sh, sh, sh * 1.02, .42))
                # the crest, and the vines
                a0, a1, ta, tb = A[0], B[0], A[1][-1], B[1][-1]
                w = .62 * lum
                b.poly(f'assets/cliff/top/{li}.png', [(ta.x, ta.y - 1.5, ta.z), (tb.x, tb.y - 1.5, tb.z), (tb.x, tb.y + 6, tb.z), (ta.x, ta.y + 6, ta.z)],
                       [(A[2], .02), (B[2], .02), (B[2], .98), (A[2], .98)], (w, w, w, .42))
                if li == 0 and all(math.sin(a * 7) + math.sin(a * 17 + 2) > .2 for a in (a0, a1)):
                    P = [(v.x * .985, v.y - .4 - d, v.z * .985) for v, d in ((ta, 12), (tb, 12), (tb, 0), (ta, 0))]
                    b.poly('assets/cliff/vines/0.png', P, [(A[2] * 1.5, .02), (B[2] * 1.5, .02), (B[2] * 1.5, .98), (A[2] * 1.5, .98)], (1, 1, 1, .42))
        # the ground does not stop where you do: it runs on, and up, and in under the rock
        S = lv.uvt.get('ash', lv.uvs)
        rings = (113, 116, 119, 121, 122.5, 124, 126, 129, 135, 142)

        def earth(a, r):
            x, z = math.cos(a) * r, math.sin(a) * r
            y = height(x, z) - .16 * (1 - smooth(121.6, 123.5, r))
            y += smooth(121.6, 129, r) * (4.2 + 1.3 * math.sin(a * 31) + .8 * math.sin(a * 53 + r)) * land(z)       # scree
            return x, y, z
        for i in range(SEG):
            a0, a1 = i / SEG * T, (i + 1) / SEG * T
            if land(math.sin((a0 + a1) / 2) * 120) <= 0:
                continue
            for r0, r1 in zip(rings, rings[1:]):
                P = [earth(a0, r0), earth(a1, r0), earth(a1, r1), earth(a0, r1)]
                c = [(v,) * 3 + (1,) for v in (1 - .45 * smooth(121, 129, r) for r in (r0, r0, r1, r1))]
                b.poly('ash', P, [(p[0] / S, p[2] / S) for p in P], c)
        rnd, a = random.Random(11), 0.0
        while a < T:
            a += rnd.uniform(.03, .08)
            r = CLIFF_R - rnd.uniform(3, 8)
            x, z = math.cos(a) * r, math.sin(a) * r
            if land(z) < .5:
                continue
            k = rnd.uniform(3.0, 7.0)
            lv.plant(f'img:assets/cliff/boulder/{rnd.randrange(3)}.png', x, z, k, .82, y=earth(a, r)[1] - .3)
            if r < 123:
                lv.pillar(x, z, k * .2, -9, 60)

    def sea(self):
        from ..sea import Sea
        lv = self.lv

        def sand(x, z):                                       # the ground as it was built, not as it was imagined
            i, j = lv.cell(x, z)
            if not (0 <= i < lv.nx and 0 <= j < lv.nz):
                return height(x, z)
            fx, fz, H = (x - lv.ox) / CS - i, (z - lv.oz) / CS - j, lv.H
            return float((H[i, j] * (1 - fx) + H[i + 1, j] * fx) * (1 - fz) + (H[i, j + 1] * (1 - fx) + H[i + 1, j + 1] * fx) * fz)
        self.water = Sea(self, sand, WATER_Y)

    def pier(self):
        lv = self.lv
        y = WATER_Y + 1.15
        self.pier_y = y
        i0, _ = lv.cell(-1.9, 0)
        i1, _ = lv.cell(1.9, 0)
        _, j0 = lv.cell(0, -98)
        _, j1 = lv.cell(0, -67.1)
        lv.ramp(i0, j1 - 1, i1, j1, y, height(0, -66), 'z', ft='boards')
        lv.carve(i0, j0, i1, j1 - 2, y, None, 'boards', '')
        for i in (i0, i1):
            for j in range(j0, j1 + 1, 3):
                x = lv.ox + (i if i == i0 else i + 1) * CS
                z = lv.oz + (j + .5) * CS
                lv.batch.cyl('timber', x, -7, z, .16, 7.9, sides=6, scale=2)
        x0, x1, z0 = lv.ox + i0 * CS, lv.ox + (i1 + 1) * CS, lv.oz + (j1 - 1) * CS
        for x in (x0, x1):                                    # a beam down each side, so that it is a pier and not a plank
            lv.batch.box('timber', x - .09, y - .34, lv.oz + j0 * CS, x + .09, y + .02, z0 + 3.4, 2)
        self.pier_end, self.pier_x = -96, x1

    def temple(self):
        """A walled court of fallen columns.  He keeps the inner half of it."""
        lv, rnd = self.lv, random.Random(11)
        tx, tz = TEMPLE
        ci, cj = lv.cell(tx, tz)
        self.tc = (ci, cj)
        y = TY
        # terrace and court floor
        lv.carve(ci - 12, cj - 13, ci + 11, cj + 11, y, None, 'bigstone', 'bigstone')
        lv.disc(ci - .5, cj + 2.5, 8.6, y, None, 'floor', 'bigstone')
        lv.disc(ci - .5, cj + 2.5, 2.2, y, None, 'sigilfloor', 'bigstone')
        lv.ramp(ci - 2, cj - 16, ci + 1, cj - 14, height(tx, lv.oz + (cj - 16) * CS), y, 'z', ft='bigstone')
        X = lambda i: lv.ox + i * CS   # noqa: E731
        Z = lambda j: lv.oz + j * CS   # noqa: E731
        self.X, self.Z = X, Z
        # outer wall, broken along its top; gate to the south
        z0, z1, x0, x1 = Z(cj - 7), Z(cj + 12), X(ci - 11), X(ci + 11)

        def wall(ax, az, bx, bz):
            n = max(1, int(max(abs(bx - ax), abs(bz - az)) / 3))
            for k in range(n):
                p, q = k / n, (k + 1) / n
                h = rnd.choice((3.0, 4.2, 5.4, 6.2, 6.2, 6.8))
                xa, xb, za, zb = ax + (bx - ax) * p, ax + (bx - ax) * q, az + (bz - az) * p, az + (bz - az) * q
                t = .55
                if abs(bx - ax) > abs(bz - az):
                    lv.box('brick', xa, y - 1, za - t, xb, y + h, za + t, 3)
                else:
                    lv.box('brick', xa - t, y - 1, za, xa + t, y + h, zb, 3)
        wall(x0, z0, X(ci - 2), z0)
        wall(X(ci + 2), z0, x1, z0)
        wall(x0, z0, x0, z1)
        wall(x1, z0, x1, z1)
        wall(x0, z1, x1, z1)
        lv.box('bigstone', X(ci - 2) - .2, y + 5.2, z0 - .9, X(ci + 2) + .2, y + 6.4, z0 + .9, 3, solid=False)
        for i in (-2, 2):
            lv.column('marble', X(ci + i), z0 - 1.2, .75, 6.6, y)
        # columns round the court
        for k in range(12):
            a = k / 12 * math.tau + .26
            x, z = tx + math.cos(a) * 18.6, Z(cj + 3) + math.sin(a) * 17.6
            if math.sin(a) < -.8:
                continue
            br = rnd.random() < .5
            lv.column('marble', x, z, .85, rnd.uniform(2.5, 5) if br else 9.5, y, broken=br)
        # the dais and the brazier
        bz = Z(cj + 10)
        lv.box('bigstone', tx - 5, y, bz - 2, tx + 5, y + .5, bz + 3, 3)
        lv.box('bigstone', tx - 3.6, y + .5, bz - .9, tx + 3.6, y + 1.0, bz + 3, 3)
        self.bz = bz
        for s in (-1, 1):
            self.lv.sprite('dir:assets/props/candles', tx + s * 4.2, bz + .4, 1.0, glow=.3)
            lv.lamp(tx + s * 4.2, y + 1.5, bz + .4, 9, (.8, .5, .26))
        # approach: old lamps, Oshemi's porch
        px = X(ci - 9)
        lv.box('timber', px - 3, y, Z(cj - 12), px - 2.7, y + 3.4, Z(cj - 12) + .3, 2)
        lv.box('timber', px + 3, y, Z(cj - 12), px + 3.3, y + 3.4, Z(cj - 12) + .3, 2)
        lv.box('roof', px - 4, y + 3.4, Z(cj - 13), px + 4, y + 3.8, Z(cj - 8), 2, solid=False)
        lv.box('timber', px - 3.4, y - .2, Z(cj - 9), px + 3.4, y + 3.4, Z(cj - 9) + .3, 2)
        self.lv.sprite('dir:assets/props/streetlamp', px + 2.2, Z(cj - 11), 3.4, glow=.35)
        lv.lamp(px + 1.5, y + 2.6, Z(cj - 11), 12, (1.2, .74, .36))
        self.porch = (px, Z(cj - 10.4))
        # the crypt hatch, on the east side of the court: comes up from the Under
        self.hatch = (X(ci + 8), Z(cj - 9.5))

    def forest(self):
        lv, rnd = self.lv, random.Random(21)
        trees = []

        def clear(x, z, d=0):
            if math.hypot(x - TEMPLE[0], z - TEMPLE[1]) < 33 + d or math.hypot(x, z) < 9 + d or math.hypot(x, z) > VALLEY_R - 3 or z < -58:
                return False
            if any(math.hypot(x - a, z - b) < 9 + d for a, b in STONES):
                return False
            return -58 > z or abs(x - path_x(z)) > 3.4 + d
        while len(trees) < 250:
            a, r = rnd.uniform(0, math.tau), VALLEY_R * math.sqrt(rnd.random())
            x, z = math.cos(a) * r, math.sin(a) * r
            if not clear(x, z, 1) or any((x - t[0]) ** 2 + (z - t[1]) ** 2 < 26 for t in trees):
                continue
            trees.append((x, z))
            s = rnd.uniform(9, 15)
            lv.root_plant(f'dir:assets/dead_tree_{rnd.randint(1, 4)}', x, z, s, rnd.uniform(.85, 1.15), solid=.45)
        self.trees = trees
        n = 0
        while n < 1500:
            a, r = rnd.uniform(0, math.tau), VALLEY_R * math.sqrt(rnd.random())
            x, z = math.cos(a) * r, math.sin(a) * r
            if math.hypot(x - TEMPLE[0], z - TEMPLE[1]) < 32 or z < -60 or abs(x - path_x(z)) < 1.8 and z < 60 or math.hypot(x, z) < 3.5:
                continue
            lv.plant(f'dir:assets/dead_grass_{rnd.randint(1, 3)}', x, z, rnd.uniform(1.0, 2.2), rnd.uniform(.8, 1.2))
            n += 1
        for k in range(24):
            z = -56 + k * 5
            for s in (-1, 1):
                if rnd.random() < .4:
                    lv.plant('dir:assets/skull_flag', path_x(z) + s * rnd.uniform(3, 5), z, rnd.uniform(3, 4))

    # ── who and what is in it ──────────────────────────────────────────────────────────────
    def furnish(self):
        g, st, lv = self.g, self.g.st, self.lv
        X, Z = self.X, self.Z
        ci, cj = self.tc
        self.spawns['start'] = (0, -4, 0)
        h = Hearth(g, 'valley:camp', 'The Dead Campfire', 0, 1.5, cold=('dir:assets/campfire', 2.6))
        h.s.show(True)
        self.spawns['valley:camp'] = (0, -1.2, 0)
        tx, tz = X(ci - 5), Z(cj - 10.5)
        Hearth(g, 'valley:temple', 'Temple Steps', tx, tz)
        self.spawns['valley:temple'] = (tx, tz - 1.7, 0)
        Hearth(g, 'valley:pier', 'Head of the Pier', 5.5, -58)
        self.spawns['valley:pier'] = (5.5, -56, 180)
        self.spawns['boat'] = (0, self.pier_end + 5, 0, self.pier_y + .5)
        self.spawns['crypt'] = (self.hatch[0], self.hatch[1] - 2.4, 200)
        self.stones = [Stone(self, i, x, z) for i, (x, z) in enumerate(STONES)]
        # the sealed way in
        n = self.woken()
        self.gate = self.door('gate', ci - 2, cj - 7, ci + 1, cj - 7, TY, h=5.2, tex='sigilfloor', need=lambda: self.woken() == 3 or 'Three Stones hold it shut.', label='Push')
        self.gate.z = Z(cj - 7)
        if n == 3 and not self.gate.opening:
            self.gate.open(True)
        self.veil = Veil(g, 0, Z(cj - 7), 9, 'x', TY, 5.2)            # in the gateway itself, from post to post
        self.steps = (0, Z(cj - 18))
        self.arena('doorward', ci, cj + 5, 16.5, [self.veil], (ci, cj - 9), self.door_won, enter=(ci - 9, cj - 4, ci + 8, cj + 10))
        # the brazier
        from ..gfx import Sheet
        self.braz = Sprite(g.r, 'dir:assets/temple/brazier_lit' if st.has('brazier') else 'dir:assets/temple/brazier_cold', (0, TY + 1.0, self.bz + 1), 3.4, glow=.3 if st.has('brazier') else 0)
        lv.sprites.append(self.braz)
        Use(g, 0, self.bz - .2, 'Light the brazier', self.light_brazier, y=TY + .5, reach=3.6, when=lambda: st.has('boss_doorward') and not st.has('brazier'))
        self.path_lamps = []
        for k in range(17):
            z = 62 - k * 7.4
            s = 1 if k % 2 else -1
            self.path_lamps.append((path_x(z) + s * 2.9, z))
        self.show_path()
        # people
        self.sope = None
        px, pz = self.porch
        ox, oz = px, pz
        self.os = self.npc_at('Oshemi', 'oshemi_grey' if st.has('pair_ending') else 'oshemi', ox, oz, S.oshemi, bark=None if st.has('met_oshemi') else "Who's there? Is that a light?")
        if st.has('pair_ending'):
            self.npc_at('Sopemaru', 'sopemaru_grey', ox + 1.9, oz - .4, S.sopemaru, size=3.0, tint=1.2)
        else:
            sx, sz = STALL
            self.sope = Peddler(g, self, sx, sz, lambda: S.sopemaru(g))
            self.people.append(self.sope)
            lv.sprite('img:assets/props/rack.png', sx + 1.9, sz + .7, 2.2)
        self.carto = None
        if st.has('brazier'):
            self.put_carto()
        Use(g, 0, self.pier_end + 1.4, 'Look at the water', self.no_boat, y=self.pier_y + .4, reach=3, when=lambda: self.carto is None)
        # things
        self.notep_at('v_camp', 2.2, 2.6)
        self.notep_at('v_shrine', X(ci + 4), Z(cj - 10), prop='desk', size=1.6)
        self.notep_at('v_grave', -48, 58, prop='statue', size=2.2)
        self.notep_at('v_stone', STONES[0][0] + 2.6, STONES[0][1] - 1)
        self.notep_at('v_order', X(ci - 3), self.bz - 1, only=None)
        self.g_at('cl1', 'clinker', 1, 88, 48)
        self.g_at('cl2', 'clinker', 2, -92, -18)
        self.g_at('gr1', 'grain', 60, -58, 70)
        self.g_at('gr2', 'grain', 60, 52, -52)
        self.g_at('gr3', 'grain', 90, 98, -8)
        self.g_at('em1', 'ember', 1, 44, -46)
        self.g_at('bell', 'charm', 'c_bell', -96, 46)
        self.g_at('knd', 'grain', 40, -20, 40)
        # the hatch from the Under
        hx, hz = self.hatch
        lv.sprite('img:assets/props/grate.png', hx, hz, 1.8)
        Use(g, hx, hz, lambda: 'Climb down', lambda: g.travel('under', 'crypt') if st.has('hatch') else g.toast('A grate. It is bolted from underneath. Cold air comes up, and a sound like people being quiet.'))
        # a kneeler: straight down from here you'd find another
        # foes ----------------------------------------------------------------------------
        after = lambda: st.has('saw_eclipse')   # noqa: E731
        before = lambda: not st.has('saw_eclipse')   # noqa: E731
        rnd = random.Random(8)
        for k, (x, z) in enumerate([(-14, 22), (18, 30), (-30, 8), (32, 6), (-52, 30), (-64, 12), (-80, 32), (58, 30), (70, 50), (90, 28), (24, -28), (44, -34), (30, -50), (-40, -44), (-20, 58), (40, 66), (-70, -30), (74, -20), (10, 44), (-90, 60), (62, 78), (-44, 84)]):
            x, z = self.near_free(x, z)
            self.pop.append(('gloomer', x, z, f'valley:gl{k}', dict(when=before if k % 5 == 4 else None)))
        for k, (kind, x, z, kw) in enumerate([('wickman', -66, 26, {}), ('wickman', 72, 32, {}), ('wickman', 84, 43, {}), ('half', 30, -36, {}), ('half', 39, -44, {}), ('wickman', 6, 48, dict(patrol=[(6, 48), (-4, 60), (8, 62)], elite=True, hp=150, grain=70, name='Haro', title='who asked to finish the road first')),
                                              ('wickman', -8, 57, {}), ('gatepost', -5, 72, {}), ('cantor', 9, 70, {}), ('half', -84, -16, {}), ('hound', -100, 40, {}), ('hound', -92, 52, {}), ('half', 94, -4, {}), ('other', -46, 62, dict(elite=False))]):
            x, z = self.near_free(x, z)
            if kind == 'other':
                kw = dict(kw, hp=120, grain=140)
            self.pop.append((kind, x, z, f'valley:f{k}', kw))
        for k, (kind, x, z) in enumerate([('tickman', 2, 30), ('afterimage', -20, 20), ('sunstruck', 4, 60), ('quillman', -12, 44), ('folded', 14, 14), ('tickman', -3, -30), ('gatepost', 4, -44), ('cantor', -8, -48), ('folded', 8, -52)]):
            x, z = self.near_free(x, z)
            self.pop.append((kind, x, z, f'valley:n{k}', dict(when=after)))
        self.wisps = []
        for sx, sz in STONES:
            for k in range(3):
                self.wisps.append([Sprite(g.r, 'dir:assets/onibi', (sx, 0, sz), 1.5, glow=1.0), sx, sz, 5 + k * 1.2, k * 2.1 + sx])

    def near_free(self, x, z):
        for k in range(40):
            a, r = k * 2.4, k * .25
            if self.lv.free(x + math.cos(a) * r, z + math.sin(a) * r, self.lv.floor_at(x + math.cos(a) * r, z + math.sin(a) * r, 99), .6):
                return x + math.cos(a) * r, z + math.sin(a) * r
        return x, z

    def npc_at(self, name, sheet, x, z, talk, **k):
        from ..things import NPC
        n = NPC(self.g, name, sheet, x, z, lambda: talk(self.g), **k)
        self.people.append(n)
        return n

    def notep_at(self, key, x, z, **k):
        from ..things import Note
        return Note(self.g, key, x, z, **k)

    def g_at(self, uid, kind, val, x, z, **k):
        if f'valley:{uid}' not in self.g.st.gone:
            Gift(self.g, f'valley:{uid}', kind, val, x, z, **k)

    def woken(self):
        return sum(self.g.st.has(f'stone{i}') for i in range(3))

    def stone_woken(self, s):
        g, n = self.g, self.woken()
        if n == 3:                                            # the light is back: what you put out here stays out
            g.st.gone += [u for u in g.downed if u.startswith('valley:') and u not in g.st.gone]

        def then():
            if n == 3:
                self.gate.open()
                g.toast('Three lights. Nothing you put out in the Valley will get up again.', 'ember', 7)
            if self.sope:
                g.after(1.2, lambda: self.sope.woken(n))
        g.after(.8, lambda: g.show(lambda c: K.stone(c, self, s, n), then))
        g.save()

    def put_carto(self):
        if self.carto is None:
            self.carto = self.npc_at('The Cartographer', 'dir:assets/cartographer', 0, self.pier_end + 1.6, self.talk_carto, size=3.3, y=self.pier_y, tint=1.3)
            moor(self, self.pier_x + 1.85, WATER_Y, self.pier_end + 4.4, 180)

    def no_boat(self):
        g = self.g
        g.ui.say_line('', 'There is a ring where a boat ties up, and no boat. There is no light for anybody to come to.')
        g.ui.say_line('', 'The big lamp is up at the temple. Light that, and see who comes.')

    def on_foe_dead(self, f):
        if f.uid and self.woken() == 3 and f.uid not in self.g.st.gone:
            self.g.st.gone.append(f.uid)
        if f.name == 'Haro':
            give(self.g, 'weapon', 'crook')

    def door_won(self):
        g = self.g
        give(g, 'weapon', 'clapper')
        give(g, 'pocket')
        give(g, 'clinker', 2)

    def lights_out(self, on):
        self.g.st  # the court goes black but for the bell
        self.set_mood(**(dict(amb=(.035, .035, .045), sun=(.05, .045, .05), dens=.03) if on else {}))
        k = ('braz',)
        if on:
            self.r.steady.pop(k, None)

    def on_death(self):
        self.set_mood()

    def light_brazier(self):
        self.g.st.set('brazier')
        self.g.show(lambda c: K.brazier(c, self))
        self.g.save()

    def flame(self):
        g = self.g
        self.braz.remove()
        self.lv.sprites.remove(self.braz)
        self.braz = Sprite(g.r, 'dir:assets/temple/brazier_lit', (0, TY + 1.0, self.bz + 1), 3.4, glow=.3)
        self.lv.sprites.append(self.braz)
        g.snd.play('brazier_ignite', 1.0)
        g.r.flash_light((0, TY + 3, self.bz), 50, (3, 1.9, .9), 2.2)
        g.shake(.5)
        g.parts.burst((0, TY + 2.5, self.bz + 1), 80, SPARK, 5, 10, .1, 2.0, 2, 1)

    def show_path(self, anim=False):
        g = self.g
        on = g.st.has('brazier')
        if on:
            self.r.steady[('braz',)] = (Vec3(0, TY + 3.2, self.bz + 1), 26, (1.7, 1.0, .46))
        for s in getattr(self, 'pls', []):
            s.remove()
            if s in self.lv.sprites:
                self.lv.sprites.remove(s)
        self.pls = []
        self.pl_lit = [False] * len(self.path_lamps)
        for k, (x, z) in enumerate(self.path_lamps):
            y = self.lv.floor_at(x, z, 99)
            lit = on and not anim
            s = Sprite(g.r, 'dir:assets/path_lantern/' + ('lit' if lit else 'cold'), (x, y, z), 2.1, glow=.4 if lit else 0)
            self.pls.append(s)
            self.lv.sprites.append(s)
            self.pl_lit[k] = lit
            if on and anim:
                g.after(1.0 + k * .28, lambda k=k: self.light_one(k))

    def light_one(self, k):
        x, z = self.path_lamps[k]
        s = self.pls[k]
        y = s.pos.y
        self.lv.sprites.remove(s)
        s.remove()
        s = Sprite(self.g.r, 'dir:assets/path_lantern/lit', (x, y, z), 2.1, glow=.4)
        self.pls[k] = s
        self.lv.sprites.append(s)
        self.pl_lit[k] = True
        self.g.snd.play_at('lantern_ignite', Vec3(x, y + 1, z), .9, 1 + k * .02, 120)

    def talk_carto(self, g):
        st = g.st
        if st.has('saw_eclipse'):
            def last():
                yield from S.say(S.C, 'You came the long way round.', 'Walk with me to the end of it.')
                g.after(.1, lambda: g.travel('pier', 'start'))
            return last()

        def sc():
            if not st.has('met_carto'):
                yield from S.cartographer_pier(g)
                st.set('met_carto')
            else:
                yield from S.say(S.C, 'The boat is where it was.')
            opts, to = ['Halftone'], [('halftone', 'boat')]
            if st.has('boss_mag'):
                opts.append('The Drafting House')
                to.append(('drafting', 'start'))
            opts.append('Not yet')
            c = yield S.ask(*opts)
            if c < len(to):
                yield from S.ferry(g, to[c][0])
                g.after(.1, lambda: g.travel(*to[c]))
        return sc()

    def refresh_people(self):
        self.g.load('valley', 'valley:temple')

    def aim(self):
        st = self.g.st
        if st.has('saw_eclipse'):
            return 'He is on the pier'
        if st.has('brazier'):
            return 'Follow the lamps to the shore' if not st.has('seen_halftone') else 'The boat goes where the light went'
        if st.has('boss_doorward'):
            return 'Light the brazier'
        if self.woken() == 3:
            return 'The temple door is open'
        if not st.has('met_oshemi'):
            return 'Find whoever keeps the lamp at the temple'
        return f'Wake the Lantern Stones  {self.woken()}/3'

    def goal(self):
        st = self.g.st
        p = self.g.p
        if not st.has('met_oshemi'):
            return self.porch[0], self.porch[1] - 3
        if self.woken() < 3:
            q = [(math.hypot(x - p.x, z - p.z), x, z) for i, (x, z) in enumerate(STONES) if not st.has(f'stone{i}')]
            return min(q)[1:]
        if not st.has('brazier'):
            return 0, self.bz - 3
        return 0, self.pier_end + 4

    def enter(self, spawn):
        g, st = self.g, self.g.st
        if not st.has('woke'):
            st.set('woke')
            g.show(K.wake_again if st.waking else K.begin)
        elif st.has('saw_eclipse'):
            if not st.has('home_seen'):
                st.set('home_seen')
                g.show(K.home)

    def after_death(self):
        if self.g.st.deaths == 1:
            self.g.toast('Q: lower your weapon.', None, 8)

    def tick(self, dt):
        g = self.g
        self.water.update(dt)
        p = g.p
        self.wade = 1 - .5 * smooth(0, .9, WATER_Y - p.y) if p.z < -50 else 1.0
        # only the nearest path lamps get real light
        if any(self.pl_lit):
            q = sorted((abs(z - p.z) + abs(x - p.x), k) for k, (x, z) in enumerate(self.path_lamps) if self.pl_lit[k])[:3]
            keep = {k for _, k in q}
            for k in range(len(self.path_lamps)):
                key = ('pl', k)
                if k in keep:
                    x, z = self.path_lamps[k]
                    self.r.steady[key] = (Vec3(x, self.pls[k].pos.y + 1.3, z), 9, (1.1, .66, .32))
                else:
                    self.r.steady.pop(key, None)
        for w in self.wisps:
            a = self.t * .5 + w[4]
            x, z = w[1] + math.cos(a) * w[3], w[2] + math.sin(a) * w[3]
            if abs(x - p.x) + abs(z - p.z) < 70:
                w[0].move(x, self.lv.floor_at(x, z, 99) + 1.6 + math.sin(self.t + w[4]) * .5, z)
                w[0].tick(dt)
        e = max(0, min(1, (-p.z + 10) / 80))
        g.snd.ambience({'amb_wind': .42 - .2 * e, 'amb_drone': .3, 'amb_sea': .55 * e})

    def surface_at(self, x, z):
        return 'water' if z < -50 and self.g.p.y < WATER_Y + .12 else super().surface_at(x, z)

    def leave(self):
        for w in getattr(self, 'wisps', []):
            w[0].remove()
        self.wisps = []
