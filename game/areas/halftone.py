"""Halftone.  Sixteen plots, laid out by number.  Half of them are lit.  It is prettiest from the water."""
import math
import random

from panda3d.core import Vec2, Vec3

from pixel_ui import BAYER

from .. import story as S
from .. import harbour as H
from ..gfx import MeshBatch, Sprite
from ..sea import Sea
from ..level import CS, smooth
from ..things import Lamp, Use, Veil, give
from .base import Area

P0I, P0J, PS, ST = 5, 14, 9, 3           # plots: first corner, size, street width
SEA_Y, KERB, QUAY = -1.75, -70.0, -.6     # the water, where the town stops, and the height of the landing
QX, QZ = 16.0, -76.0                      # the quay: x from -QX to QX, z from QZ to KERB; the beach lies west of it


def shore(x, z):
    """The beach west of the quay, which goes on along the coast after the town has stopped."""
    d = KERB - z
    if d <= 0:
        return -.02 - .10 * d * smooth(-60, -52, -abs(x)) if x > -58 else -.02 - d * .16 + .5 * math.sin(x * .21) * min(1, -d / 6)
    w = (1.5 * math.sin(x * .17 + .6) + .7 * math.sin(x * .43 + 2)) * min(1, d / 5)
    return -.02 - .235 * max(0, d + w * .8)


class Area(Area):   # noqa: F811
    id = 'halftone'
    name, subtitle = 'Halftone', 'an even town'
    size = (60, 92)
    music = 'halftone'
    ambience = {'amb_sea': .16, 'amb_drone': .28, 'amb_wind': .12}
    mood = dict(amb=(.19, .19, .225), sun=(.34, .33, .38), sun_dir=(-.4, .7, .4), fog=(.035, .035, .05), dens=.016)
    ECL = (-.35, .6, 1)
    note = 'Someone has tried to colour this one in and only got through half the squares.'

    def plot(self, r, c):
        return P0I + c * (PS + ST), P0J + r * (PS + ST)

    def lit(self, r, c):
        return BAYER[r][c] < 8

    def plan(self):
        lv = self.lv
        lv.surface = 'stone'
        lv.surf = {'ash': 'ash', 'bigstone': 'stone', 'boards': 'wood', 'floor': 'stone', 'water': 'water', 'soot': 'ash', 'timber': 'wood'}
        lv.wall_h = 5.6
        rnd = random.Random(3)
        # the ground: streets, one step above black water
        lv.carve(2, 11, 57, 88, 0, None, 'cobble', 'plaster')
        for i in (2, 57):
            for j in range(11, 89):
                lv.wt[i, j] = 'plaster'
        self.harbour(rnd)
        self.shape = {}
        for r in range(4):
            for c in range(4):
                if r == 3:
                    continue
                self.house(r, c, rnd)
        # row three: the square, and the court behind it
        self.court()
        self.sea()
        self.street_things(rnd)

    # ── houses ─────────────────────────────────────────────────────────────────────────────
    DOORS = {(0, 0): 'e', (0, 1): 'n', (0, 2): 'n', (0, 3): 'w', (1, 0): 'e', (1, 1): 's', (1, 2): 'w', (1, 3): 'w', (2, 0): 'e', (2, 1): 's', (2, 2): 'n', (2, 3): 'w'}
    YARDS = {(0, 3), (1, 0), (2, 1), (2, 3)}

    def house(self, r, c, rnd):
        lv = self.lv
        i0, j0 = self.plot(r, c)
        i1, j1 = i0 + PS - 1, j0 + PS - 1
        lit, yard = self.lit(r, c), (r, c) in self.YARDS
        lv.fill(i0, j0, i1, j1)
        if yard:
            lv.carve(i0 + 1, j0 + 1, i1 - 1, j1 - 1, 0, None, 'soot' if not lit else 'floor', 'timber')
        else:
            lv.carve(i0 + 1, j0 + 1, i1 - 1, j1 - 1, .3, 3.6, 'boards', 'shoji_lit' if lit else 'shoji_dark', 'timber')
        side = self.DOORS[(r, c)]
        m = PS // 2
        di, dj = {'n': (i0 + m, j1), 's': (i0 + m, j0), 'e': (i1, j0 + m), 'w': (i0, j0 + m)}[side]
        lv.carve(di, dj, di, dj, 0 if yard else .3, 2.7 if not yard else None, 'timber', 'timber', 'timber')
        self.shape[(r, c)] = (i0, j0, i1, j1, di, dj, side)
        # eaves and lit windows on the street sides
        x0, z0 = lv.ox + i0 * CS, lv.oz + j0 * CS
        x1, z1 = lv.ox + (i1 + 1) * CS, lv.oz + (j1 + 1) * CS
        if not yard:
            b = .55
            for q in ((x0 - b, z0 - b, x1 + b, z0 + .2), (x0 - b, z1 - .2, x1 + b, z1 + b), (x0 - b, z0, x0 + .2, z1), (x1 - .2, z0, x1 + b, z1)):
                lv.box('roof', q[0], 3.55, q[1], q[2], 3.95, q[3], 2, solid=False)
            tex = 'shoji_lit' if lit else 'shoji_dark'
            for k in range(1, PS - 1, 3):
                for s, (px, pz, n) in {'s': (x0 + (k + .5) * CS, z0 - .03, 'z'), 'n': (x0 + (k + .5) * CS, z1 + .03, 'z'), 'w': (x0 - .03, z0 + (k + .5) * CS, 'x'), 'e': (x1 + .03, z0 + (k + .5) * CS, 'x')}.items():
                    if s == side and abs(k - m) < 2:
                        continue
                    lv.decal(tex, px, 1.9, pz, 2.2, 1.9, n, (1, 1, 1, .15 if lit else 1))
                    if lit and k == 4:
                        o = {'s': (0, -1.2), 'n': (0, 1.2), 'w': (-1.2, 0), 'e': (1.2, 0)}[s]
                        lv.lamp(px + o[0], 1.8, pz + o[1], 7, (.62, .4, .2))
        cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
        if lit and not yard:
            lv.lamp(cx, 2.6, cz, 13, (1.15, .75, .38))
            lv.sprite('dir:assets/props/candles', cx + 1.5, cz + 2.4, 1.0, y=.3, glow=.35)
        # inside: a partition so that no two are the same room
        if not yard and (r, c) not in ((2, 0),):
            k = i0 + 3 + (r + c) % 3
            for j in range(j0 + 1, j1):
                if j not in (j0 + 2 + (r * 2 + c) % 4, dj):
                    if abs(k - di) > 0 or side in 'ew':
                        lv.solid[k, j] = True

    def court(self):
        lv = self.lv
        j0 = P0J + 3 * (PS + ST) - 1            # 49
        self.j0 = j0
        # corner plots of row three
        for c, i0 in ((0, 5), (3, 41 + 5)):
            pass
        lv.carve(5, j0, 54, j0 + 9, 0, None, 'halftone', 'plaster')
        # side rooms: seat fifteen's old house (dark) on the west, five's (lit) on the east
        lv.fill(2, j0 + 11, 16, 88)
        lv.fill(43, j0 + 11, 57, 88)
        lv.fill(17, j0 + 11, 42, 88)
        lv.carve(4, j0 + 12, 12, j0 + 20, -1.5, 3.2, 'cold', 'cistern', 'timber')
        lv.ramp(7, j0 + 10, 9, j0 + 11, -1.5, 0, 'z', c=3, ft='bigstone', wt='brick') if False else None
        self.stairs(7, j0 + 10, 9, j0 + 11, 0, -1.5, 'z', wt='brick')
        lv.carve(46, j0 + 12, 55, j0 + 20, .3, 3.6, 'boards', 'shoji_lit', 'timber')
        lv.carve(50, j0 + 10, 50, j0 + 11, .3, 2.7, 'timber', 'timber', 'timber')
        lv.lamp(*self._w(50, j0 + 16, 2.8), 14, (1.1, .72, .36))
        # stairs up to the court
        self.stairs(26, j0 + 10, 33, j0 + 14, 0, 3.0, 'z', wt='bigstone')
        lv.carve(24, j0 + 15, 35, j0 + 18, 3.0, None, 'bigstone', 'bigstone')
        lv.carve(28, j0 + 19, 31, j0 + 20, 3.0, 4.4, 'bigstone', 'bigstone', 'bigstone')
        ci, cj = 29.5, j0 + 31
        self.cc = (29, int(cj))
        lv.disc(ci, cj, 10.6, 3.0, 13, 'floor', 'marble', 'timber')
        # one half of the floor is white, one is black
        for i in range(18, 42):
            for j in range(int(cj) - 11, int(cj) + 12):
                if lv.inside(i, j) and not lv.solid[i, j] and lv.floor[i, j] == 3.0 and j > j0 + 20:
                    lv.ft[i, j] = 'marble' if i < 30 else 'soot'
        for k in range(10):
            a = k / 10 * math.tau + .31
            x, z = self.c(29.5, cj)
            x, z = x + math.cos(a) * 17.6, z + math.sin(a) * 17.6
            lv.column('marble' if math.cos(a) < 0 else 'bigstone', x, z, .8, 12, 3.0)
            if math.cos(a) < 0:
                lv.lamp(x * .9 + self.c(29.5, cj)[0] * .1, 5.5, z * .9 + self.c(29.5, cj)[1] * .1, 26, (1.0, .78, .52))
                lv.sprite('dir:assets/props/torch', x + 1.3, z, 2.6, y=3.0, glow=.35)

    def _w(self, i, j, y):
        x, z = self.c(i, j)
        return x, y, z

    def sea(self):
        # the town stands in it on three sides; the surf only comes in where there is a beach for it
        self.water = Sea(self, self.sand, SEA_Y, box=(-240, -270, 240, 120), z0=KERB, z1=-92, edge=999, xs=(-130, -17))

    # ── the harbour ────────────────────────────────────────────────────────────────────────
    def sand(self, x, z):
        lv = self.lv
        i, j = lv.cell(x, z)
        if not (lv.inside(i, j) and i < 22):
            return shore(x, z)
        fx, fz, H_ = (x - lv.ox) / CS - i, (z - lv.oz) / CS - j, lv.H
        return float((H_[i, j] * (1 - fx) + H_[i + 1, j] * fx) * (1 - fz) + (H_[i, j + 1] * (1 - fx) + H_[i + 1, j + 1] * fx) * fz)

    def harbour(self, rnd):
        """Where you come in: a jetty, a quay, a beach.  It was built for sixteen boats."""
        lv, b = self.lv, self.lv.batch
        lv.wt[:, :11] = ''                                                     # nothing between you and the sea
        lv.wt[:, 11] = ''
        lv.shade = lambda x, y, z: 1.0 if z >= KERB or x > -QX else 1 - .6 * (1 - smooth(SEA_Y + .1, SEA_Y + .95, y))
        lv.ground(shore, lambda x, z: -56 < x < -QX and z < KERB and shore(x, z) > SEA_Y - .6, 'ash')
        lv.carve(22, 8, 37, 10, QUAY, None, 'bigstone', '')
        lv.ramp(26, 10, 33, 11, QUAY, 0, 'z', ft='bigstone', wt='')
        lv.carve(29, 1, 30, 7, QUAY, None, 'boards', '')                       # the jetty, and the stage at its end
        lv.carve(27, 1, 30, 3, QUAY, None, 'boards', '')
        x0, x1, ze = -2.0, 2.0, lv.oz + 2                                      # -90
        H.piles(lv, (x0, x1), [ze + 6.2 + 2.5 * k for k in range(4)] + [ze + .1], QUAY)
        H.piles(lv, (x0 - 4,), (ze + .1, ze + 5.9), QUAY)
        H.beams(lv, x0 - 4, ze, x0, ze + 6, QUAY, 'nsw')
        H.beams(lv, x0, ze, x1, QZ, QUAY, 'es')
        H.beams(lv, x0, ze + 6, x1, QZ, QUAY, 'w')
        # the quay wall, with a kerb of paler stone along its lip
        G, P = (.62, .62, .66, 1), (.92, .92, .95, 1)
        for ax, bx in ((-QX, x0), (x1, QX)):
            b.box('bigstone', ax, -4, QZ, bx, QUAY - .02, QZ + .3, 2.4, G, 's')
            b.box('bigstone', ax, QUAY - .3, QZ - .12, bx, QUAY + .10, QZ + .42, 2.4, P)
        for s in (-1, 1):
            b.box('bigstone', s * QX - .15, -4, QZ, s * QX + .15, QUAY - .02, KERB, 2.4, G, 'ew')
            b.box('bigstone', s * QX - .27, QUAY - .3, QZ - .12, s * QX + .27, QUAY + .10, KERB, 2.4, P)
        b.box('bigstone', QX, -4, KERB, 56.4, -.02, KERB + .3, 2.4, G, 's')
        for ax, bx in ((-QX, -8), (8, 56.4)):
            b.box('bigstone', ax, -.62 if ax < 40 and bx < 40 else -.34, KERB - .1, bx, .10, KERB + .42, 2.4, P)
        # sixteen places to tie up, along the east side, lit the way the town is lit
        px = None
        for k in range(16):
            x, z = QX + 1.2 + k * 2.55, KERB + .5
            lit = BAYER[k // 4][k % 4] < 8
            b.cyl('timber', x, -.1, z, .11, 1.25, .09, sides=6, scale=2)
            H.lantern(b, x, 1.2, z, lit, .15)
            lv.pillar(x, z, .14, -1, 1.7)
            if lit:
                lv.lamp(x, 1.4, z + .6, 6.5, (.95, .60, .30))
            if px is not None:
                H.rope(b, (px, .95, z), (x, .95, z), .22)
            px = x
        # the gate at the head of the jetty: one lamp lit, one not
        for s in (-1, 1):
            H.spar(b, 'timber', (s * 2.45, QUAY - .4, QZ + .6), (s * 2.3, 3.75, QZ + .6), .17, .14)
            lv.pillar(s * 2.42, QZ + .6, .22, -2, 4)
            H.spar(b, 'timber', (s * 1.75, 3.0, QZ + .6), (s * 1.75, 2.72, QZ + .6), .015)
            H.lantern(b, s * 1.75, 2.22, QZ + .6, s < 0, .19)
        H.spar(b, 'timber', (-3.3, 3.72, QZ + .6), (3.3, 3.72, QZ + .6), .16)
        H.spar(b, 'timber', (-2.5, 3.05, QZ + .6), (2.5, 3.05, QZ + .6), .08)
        lv.decal('sign_halftone', 0, 3.38, QZ + .42, 2.4, .5, 'z', (1.5, 1.45, 1.4, 1))
        lv.lamp(-1.75, 2.4, QZ + .8, 12, (1.15, .72, .36))
        for x in (-13.6, -7.6, 5.2, 9.4, 13.8):
            H.bollard(lv, x, QZ + .75, QUAY)
        H.bollard(lv, 1.6, ze + 6.6, QUAY)
        H.rope(b, (1.6, QUAY + .42, ze + 6.6), (2.35, SEA_Y + 1.0, ze + 6.4), .12)
        H.rope(b, (5.2, QUAY + .42, QZ + .75), (3.9, SEA_Y + 1.75, QZ - .5), .16)
        # the harbour master's hut.  the window is lit, and nobody has ever seen who lights it
        hx0, hz0, hx1, hz1 = -15.2, -74.6, -10.8, KERB - .5
        lv.box('plaster', hx0, QUAY - .1, hz0, hx1, 2.1, hz1, 3)
        b.box('timber', hx0 - .08, QUAY, hz0 - .08, hx1 + .08, QUAY + .3, hz1 + .08, 2)
        b.box('roof', hx0 - .5, 2.1, hz0 - .5, hx1 + .5, 2.42, hz1 + .5, 2)
        b.box('roof', hx0 + .3, 2.42, hz0 + .4, hx1 - .3, 2.78, hz1 - .4, 2)
        lv.decal('shoji_lit', hx1 + .04, .85, hz0 + 1.2, 1.5, 1.2, 'x', (1, 1, 1, .15))
        lv.decal('shoji_dark', hx0 + 1.4, .85, hz0 - .04, 1.5, 1.2, 'z')
        lv.decal('timber', hx1 + .04, .42, hz1 - 1.1, 1.0, 2.0, 'x')
        lv.lamp(hx1 + 1.2, 1.0, hz0 + 1.2, 9, (1.0, .64, .32))
        # what nobody came back for
        for x, z, s in ((-9.8, -71.0, .95), (-9.0, -70.95, .7), (10.4, -71.0, 1.0), (11.5, -71.1, .8), (10.9, -72.1, .7), (14.9, -74.0, .9)):
            H.crate(lv, x, z, s)
        H.crate(lv, 10.45, -70.98, .62, y=QUAY + 1.0)
        for x, z in ((-9.9, -72.3), (12.6, -71.0), (13.4, -70.9), (13.1, -71.8), (-5.0, QZ + 1.0)):
            H.barrel(lv, x, z)
        # other people's boats
        H.old_hull(lv, -24, shore(-24, -73.5) + .32, -73.5, 62, 13)
        H.old_hull(lv, -35.5, shore(-35.5, -75.5) + .25, -75.5, 118, -19)
        for x, z, r in ((-24, -73.5, 1.5), (-22.2, -72.6, 1.1), (-25.8, -74.4, 1.1), (-35.5, -75.5, 1.5), (-33.7, -76.4, 1.1), (-37.3, -74.6, 1.1)):
            lv.pillar(x, z, r, -4, 1.2)
        H.old_hull(lv, 27.5, SEA_Y - .52, -81, 24, 24)                          # one that went down at its mooring
        # stones where the beach gives out
        for k in range(26):
            x, z = rnd.uniform(-57, -18), KERB - rnd.uniform(3, 11)
            s = rnd.uniform(.5, 1.3)
            lv.plant(f'img:assets/cliff/boulder/{rnd.randrange(3)}.png', x, z, s, .7, y=shore(x, z) - .1)
        # the coast going on without the town
        for ax in range(-136, -56, 4):
            for az in range(-88, -44, 4):
                q = [(ax, az), (ax + 4, az), (ax + 4, az + 4), (ax, az + 4)]
                pts = [(x, shore(x, z), z) for x, z in q]
                b.poly('ash', pts, [(x / 5, z / 5) for x, z in q], [(v, v, v * 1.03, 1) for v in (lv.shade(*p) * .85 for p in pts)])
        for k in range(16):
            x, z = rnd.uniform(-118, -60), rnd.uniform(-66, -48)
            lv.plant(f'img:assets/props/reeds{k % 2}.png', x, z, rnd.uniform(1.6, 3), .8, y=shore(x, z) - .05)
        # the mole, and the light at the end of it.  half its windows
        for k in range(24):
            t = k / 23
            x, z = 57 - 27 * t ** 1.6 + math.sin(k * 2.1) * .5, KERB - 3 - 44 * t
            b.cyl('bigstone', x, -4, z, 2.5 + math.sin(k * 1.7) * .4, 4 - 1.15 + .35 * math.sin(k * 2.7), 1.7, sides=7, scale=2.6, col=(.5, .5, .55, 1))
        x, z = 30, KERB - 49
        b.cyl('bigstone', x, -4, z, 4.4, 3.6, 3.6, sides=10, scale=2.6, col=(.6, .6, .65, 1))
        b.cyl('plaster', x, -.6, z, 2.2, 10.4, 1.45, sides=12, scale=4, cap=False, col=(.8, .8, .84, 1))
        b.cyl('timber', x, 9.7, z, 2.1, .25, sides=12, scale=2)
        for k in range(8):
            a0, a1 = k / 8 * math.tau, (k + 1) / 8 * math.tau
            p = [(x + math.cos(a) * 1.3, y, z + math.sin(a) * 1.3) for a, y in ((a0, 9.95), (a1, 9.95), (a1, 11.7), (a0, 11.7))]
            b.poly('shoji_dark' if k % 2 else 'shoji_lit', p, [(0, 0), (.6, 0), (.6, 1), (0, 1)], (1, 1, 1, 1 if k % 2 else .06))
        b.cyl('roof', x, 11.7, z, 1.9, 1.5, .1, sides=10, scale=2)

    def street_things(self, rnd):
        lv = self.lv
        # lamps stand on the lit corners only
        for r in range(4):
            for c in range(4):
                i0, j0 = self.plot(r, c)
                if r == 3:
                    continue
                x, z = lv.ox + i0 * CS - 1.2, lv.oz + j0 * CS - 1.2
                if self.lit(r, c):
                    self.lv.sprite('dir:assets/props/streetlamp', x, z, 4.4, glow=.35, solid=.22)
                    lv.lamp(x, 3.4, z, 12, (1.15, .74, .38))
                else:
                    self.lv.sprite('img:assets/props/streetlamp_dead.png', x, z, 4.4, solid=.22)
        for k in range(26):
            x, z = rnd.choice((lv.ox + 4.6, lv.ox + 57 * CS - .5)) + rnd.uniform(-.3, .3), lv.oz + rnd.uniform(12, 48) * CS
            self.lv.plant(f'img:assets/props/reeds{k % 2}.png', x, z, rnd.uniform(1.6, 2.6))

    def _xz(self, i, j):
        return self.c(i, j)

    # ── what is in them ────────────────────────────────────────────────────────────────────
    def furnish(self):
        g, st, lv = self.g, self.g.st, self.lv
        sh = self.shape
        self.spawn('start', 29, 5, 0)
        self.spawn('boat', 29, 4, 0)
        self.hearth('landing', 32, 9, 0)
        self.hearth('square', 29, self.j0 + 1, 0)
        self.hearth('court', 25, self.j0 + 16, 0)
        H.moor(self, 3.85, SEA_Y, QZ - 5.4, 0)
        self.carto = self.npc('The Cartographer', 'dir:assets/cartographer', 30, 3, self.talk_carto, size=3.3)
        self.notep('h_welcome', 30, 12, prop='note')

        def mid(r, c, di=0, dj=0):
            i0, j0 = self.plot(r, c)
            return i0 + 4 + di, j0 + 4 + dj
        # 0: the house with the child's knot on its key
        i0, j0, i1, j1, di, dj, _ = sh[(0, 0)]
        self.door('home', di, dj, di, dj, .3, 'z', h=2.7, tex='boards', need='housekey', why='Locked. There is a small number over the door. Nought.', label='Open', on_open=lambda: g.ui.say_line('', 'The third floorboard creaks. You step over it.'))
        self.notep('h_room', *mid(0, 0, -3, 2), size=.9)
        self.gift('home1', 'kindling', 1, *mid(0, 0, -3, -3))
        self.gift('home2', 'charm', 'c_zero', *mid(0, 0, -3, 0), words='A ring for a very small finger. There is nothing set in it. That was the point.')
        # 8, 10, 12, 14: the dark ones
        self.notep('h_dam', *mid(2, 1, -3, -3), prop='note')
        self.gift('d8', 'clinker', 2, *mid(0, 1, 3, -2))
        self.gift('d10', 'grain', 130, *mid(0, 3, 3, 3))
        self.gift('d9', 'ember', 1, *mid(2, 3, 3, 3))
        self.gift('d11', 'clinker', 3, *mid(2, 1, 3, 3), only=None)
        # 14: a room that is only there if you come without a light
        i0, j0, i1, j1, di, dj, _ = sh[(1, 2)]
        self.darkdoor(di, dj, di, dj, .3, 'z', h=2.7, tex='plaster')
        self.gift('even', 'charm', 'c_even', *mid(1, 2, 3, 2), words='Both faces are the same face.')
        self.gift('d14', 'clinker', 2, *mid(1, 2, 3, -2))
        # 2, 4, 6, 1
        self.notep('h_school', *mid(1, 3, 2, 1), prop='desk', size=1.6)
        self.gift('key', 'item', 'housekey', *mid(1, 3, 3, -3)) if 'housekey' not in st.items else None
        self.gift('l4', 'clinker', 1, *mid(1, 1, -3, 3))
        self.gift('l2', 'grain', 90, *mid(0, 2, -3, -3))
        self.gift('l1', 'clinker', 3, *mid(2, 2, 3, -3))
        self.gift('l1b', 'grain', 160, *mid(2, 2, -3, 3))
        x, z = self.c(15, 24)
        self.notep('h_oshemi', 16, 24, prop='note')
        # the forge (three)
        i0, j0, i1, j1, di, dj, _ = sh[(2, 0)]
        self.npc('Tobaru', 'tobaru', i0 + 3, j0 + 4, S.tobaru, bark=None if st.has('met_tobaru') else 'Wipe your feet. I can hear the mud.')
        self.torch(i0 + 1, j0 + 6)
        self.torch(i0 + 1, j0 + 2)
        lv.sprite('img:assets/props/rack.png', *self.c(i0 + 2, j0 + 7), 2.0)
        lv.sprite('img:assets/props/bell.png', *self.c(i0 + 6, j0 + 7), 2.2)
        # the well (twelve): comes up from the Under
        w = self.plot(1, 0)
        wx, wz = self.c(w[0] + 4, w[1] + 4)
        lv.batch.cyl('bigstone', wx, 0, wz, 1.3, .9, sides=10, scale=2, cap=False)
        lv.pillar(wx, wz, 1.3, -1, .9)
        lv.flush_extra()
        self.spawns['well'] = (wx + 2.6, wz, 90)
        Use(g, wx, wz, 'Climb down the well', lambda: g.travel('under', 'well') if st.has('well') else g.toast('The rope has been cut. From below, by the look of it. Something down there is counting drips.'), y=0, reach=3.4)
        # five's front room, fifteen's cellar
        self.notep('h_even', 47, self.j0 + 19, prop='desk', size=1.6)
        self.gift('c5', 'clinker', 3, 54, self.j0 + 13)
        self.gift('c15', 'charm', 'c_tooth', 5, self.j0 + 19) if False else None
        self.kneeler('k3', 5, self.j0 + 18)
        self.gift('c15g', 'grain', 200, 11, self.j0 + 19)
        # the square: as many lit as dark, and no two alike side by side
        self.lamps = []
        start = [1, 1, 0, 1, 1, 0]
        done = st.has('square_even')
        for k in range(6):
            i, j = 20 + k * 3.8, self.j0 + (6.6 if k % 1 == 0 else 0)
            x, z = self.c(i, j)
            L = Lamp(g, f'sq{k}', x, z, lit=(k % 2 == 0) if done else bool(start[k]), on_change=self.lamp_changed, can=lambda: not st.has('square_even'), rad=9)
            self.lamps.append(L)
        self.gate = self.door('court', 26, self.j0 + 10, 33, self.j0 + 10, 0, 'x', h=4.6, tex='whiteblock', need=lambda: 'EVEN, says the door. Six lamps stand in front of it. Nothing about them is even.', label='Push')
        if done and not self.gate.opening:
            self.gate.open(True)
        # the court
        ci, cj = self.cc
        v = Veil(g, *self.c(29.5, self.j0 + 20.6), 8.4, 'x', 3.0, 4.4)
        self.arena('mag', ci, cj, 20, [v], (29, self.j0 + 17), self.mag_won, flag='boss_mag', kinds=[('mag_lit', -5, 5), ('mag_dark', 6, 5)], music='boss_even', enter=(19, self.j0 + 23, 40, self.j0 + 41))
        # the kennel (eleven): something optional with bad hips
        ki, kj = mid(2, 1)
        kd = sh[(2, 1)]
        kv = Veil(g, *self.c(kd[4], kd[5]), 2.4, 'x', 0, 4)
        self.arena('dam', ki, kj, 7.6, [kv], (kd[4], kd[5] - 2), self.dam_won, flag='boss_dam', enter=(kd[0] + 1, kd[1] + 1, kd[2] - 1, kd[3] - 1), intro=self.dam_intro)
        self.crowd(mid)
        self.says(26, 12, 33, 14, 'town', 'From the water it looked whole.')

    def crowd(self, mid):
        st = self.g.st
        self.patrol('wickman', (15, 24), (15, 47), (27, 47), (27, 24))
        self.patrol('wickman', (39, 36), (39, 13), (51, 25))
        self.foes('wickman', mid(0, 2, 2, 0), mid(1, 1, 2, 2), mid(1, 1, -2, -1))
        self.foes('half', mid(0, 1, 2, 2), mid(0, 1, -2, 1), (27, 26), (39, 48), (4, 36), asleep=False)
        self.foes('half', mid(1, 2, 0, 2), mid(1, 2, 2, 0), asleep=True)
        self.foes('hound', mid(0, 3, 0, 2), mid(0, 3, 2, -2), mid(0, 3, -1, 0), asleep=True)
        self.foes('hound', (15, 36), (17, 37))
        self.foe('gatepost', 27, 37, yaw=180)
        self.foe('gatepost', *mid(2, 2, 1, 0), elite=True, yaw=0)
        self.foes('cantor', (51, 37), mid(1, 3, 2, 3), (39, 24))
        self.foes('inkling', mid(2, 3, 0, 0), mid(2, 3, 2, 2), mid(2, 3, 2, -2), (4, 48))
        self.foes('gloomer', mid(1, 0, 3, 3), mid(1, 0, -3, 2), mid(1, 0, 2, -3), mid(0, 3, 3, -3), (55, 47))
        self.foes('moth', (15, 25), (16, 25), (27, 13), (39, 37), (40, 37), (40, 38))
        self.foes('wickman', (12, self.j0 + 5), (47, self.j0 + 4))
        self.foes('half', (9, self.j0 + 15), (6, self.j0 + 14))
        self.foe('cantor', 52, self.j0 + 17)
        self.foe('gatepost', 33, self.j0 + 17, yaw=180)
        self.foe('other', 49, self.j0 + 15, hp=130)
        for i, j in ((15, 13), (51, 48), (4, 24)):
            self.foe('tickman', i, j, when=lambda: st.has('boss_redactor'))

    def lamp_changed(self, L):
        g = self.g
        on = [q.lit for q in self.lamps]
        if sum(on) == 3 and all(on[k] != on[k + 1] for k in range(5)):
            g.st.set('square_even')
            g.ui.say_line('', 'On, off, on, off. Step back far enough and it is one grey light.')
            g.after(1.2, lambda: self.gate.open())
        else:
            n = sum(on)
            if n == 3:
                g.ui.say_line('', 'Three and three. But two of them are standing next to someone like themselves.')

    def dam_intro(self, g):
        yield from S.say('', 'Every bowl in this yard has been licked clean and set in a row.', 'She gets up slowly, the way old dogs do, and does not stop getting up.')

    def dam_won(self):
        g = self.g
        give(g, 'charm', 'c_tooth')
        give(g, 'clinker', 5)
        g.ui.say_line('', 'Across the town, one after another, the strays lie down.')

    def mag_won(self):
        g = self.g
        give(g, 'weapon', 'halfmoon')
        give(g, 'clinker', 4)
        give(g, 'ember')

    def talk_carto(self, g):
        st = g.st

        def sc():
            if st.has('boss_mag') and not st.has('carto_mag'):
                st.set('carto_mag')
                yield from S.say(S.C, 'So he is whole. I would not have thought there was enough of him.', "There is a house further along the shore. You needn't. But the boat goes there.")
            else:
                yield from S.say(S.C, 'Where to?' if st.has('boss_mag') else 'I will wait. I am good at it.')
            opts, to = ['The Valley'], [('valley', 'boat')]
            if st.has('boss_mag'):
                opts.append('The Drafting House')
                to.append(('drafting', 'start'))
            if st.has('boss_redactor'):
                opts.append('The Overlit')
                to.append(('overlit', 'start'))
            opts.append('Stay')
            c = yield S.ask(*opts)
            if c < len(to):
                yield from S.ferry(g, to[c][0])
                g.after(.1, lambda: g.travel(*to[c]))
        return sc()

    def aim(self):
        st = self.g.st
        if not st.has('square_even'):
            return 'Make the square even'
        return 'The court is sitting' if not st.has('boss_mag') else 'The Cartographer is at the landing'

    def goal(self):
        st = self.g.st
        if not st.has('square_even'):
            return self.c(29, self.j0 + 5)
        if not st.has('boss_mag'):
            return self.c(29, self.j0 + 22)
        return self.c(29, 4)

    def surface_at(self, x, z):
        return 'water' if z < KERB and self.g.p.y < SEA_Y + .12 else super().surface_at(x, z)

    def tick(self, dt):
        g, p = self.g, self.g.p
        self.water.update(dt)
        self.wade = 1 - .5 * smooth(0, .9, SEA_Y - p.y) if p.z < KERB else 1.0
        e = 1 - smooth(-74, -34, p.z)
        g.snd.ambience({'amb_sea': .14 + .5 * e, 'amb_drone': .28 - .12 * e, 'amb_wind': .12 + .12 * e})
        for f in g.foes:
            if g.st.has('boss_dam') and f.kind == 'hound' and not f.peace:
                f.peace = True
                f.state = 'idle'
