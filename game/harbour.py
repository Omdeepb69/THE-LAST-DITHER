"""harbour.py  -  The boat, and the things that stand about where boats come in."""
import math

from panda3d.core import Vec3

from .gfx import MeshBatch

LEN, BEAM = 7.4, 2.5                                      # as it is drawn...
BIG = 1.24                                                # ...and how much larger it is built: over nine metres


def spar(mb, tex, a, b, w=.08, w1=None, scale=2.0, col=(1, 1, 1, 1)):
    """A square timber from a to b."""
    a, b = Vec3(*a), Vec3(*b)
    d = b - a
    L = d.length() or 1e-4
    d /= L
    u = d.cross(Vec3(0, 1, 0) if abs(d.y) < .9 else Vec3(1, 0, 0))
    u.normalize()
    v = d.cross(u)
    w1 = w if w1 is None else w1
    P = [[p + (u * s + v * t) * q for s, t in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for p, q in ((a, w), (b, w1))]
    for k in range(4):
        n = (k + 1) % 4
        q = .8 + .2 * (k % 2)
        mb.poly(tex, [tuple(p) for p in (P[0][k], P[0][n], P[1][n], P[1][k])], [(0, 0), (.25, 0), (.25, L / scale), (0, L / scale)], (col[0] * q, col[1] * q, col[2] * q, col[3]))
    for e in P:
        mb.poly(tex, [tuple(p) for p in e], [(0, 0), (.2, 0), (.2, .2), (0, .2)], col)


def rope(mb, a, b, sag=.35, w=.028, n=7):
    P = [(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n - sag * 4 * (k / n) * (1 - k / n), a[2] + (b[2] - a[2]) * k / n) for k in range(n + 1)]
    for p, q in zip(P, P[1:]):
        spar(mb, 'sand', p, q, w, col=(2.0, 1.8, 1.55, 1))


def lantern(mb, x, y, z, lit=True, s=.17):
    """A small paper lantern in a frame; y is its foot."""
    h = s * 2.3
    mb.box('shoji_lit' if lit else 'shoji_dark', x - s, y, z - s, x + s, y + h, z + s, h, (1, 1, 1, .1 if lit else 1), 'nsew')
    mb.box('timber', x - s * 1.3, y + h, z - s * 1.3, x + s * 1.3, y + h + .06, z + s * 1.3, 2, (.6, .6, .6, 1))
    mb.box('timber', x - s * 1.2, y - .05, z - s * 1.2, x + s * 1.2, y, z + s * 1.2, 2, (.6, .6, .6, 1))


def hull(mb, wreck=False):
    """Built about the waterline: y = 0 is where the water comes to, +z is the bow."""
    N = 14
    S = []
    for k in range(N + 1):
        t = k / N
        z = (t - .5) * LEN
        w = BEAM / 2 * min(1.0, (.62 + .5 * math.sin(min(1, t * 1.7) * math.pi / 2)) if t < .5 else max(.03, 1 - ((t - .5) / .5) ** 2.3))
        top = .66 + .20 * (1 - t) ** 3 + .66 * t ** 4
        low = -.42 + .52 * max(0, t - .72) / .28 + .10 * max(0, .12 - t) / .12
        S.append((z, w, top, low))

    def rib(q, side):
        z, w, top, low = q
        return [(side * w * f, low + (top - low) * g, z + (.35 * g if q is S[-1] else 0)) for f, g in ((.0, .0), (.62, .16), (.90, .56), (1.0, 1.0))]
    for a, b in zip(S, S[1:]):
        for side in (-1, 1):
            p, q = rib(a, side), rib(b, side)
            for m in range(3):
                if wreck and side == 1 and m and .1 < b[0] < 1.6:
                    continue                                                  # stove in
                c = (.55, .8, 1.0)[m]
                sh = [(x[0], x[1], x[2]) for x in (p[m], q[m], q[m + 1], p[m + 1])]
                mb.poly('hull', sh, [(v[2] / 3, (v[1] + .5) / 1.5) for v in sh], (c, c, c, 1))
                if m:                                                        # the inside of the same plank, in shadow
                    inn = [(v[0] - side * .07, v[1], v[2]) for v in sh]
                    mb.poly('hull', inn, [(v[2] / 3, (v[1] + .2) / 1.5) for v in inn], (.42, .4, .4, 1))
            u, v = p[3], q[3]
            rim = [(u[0] + side * .07, u[1], u[2]), (v[0] + side * .07, v[1], v[2]), (v[0] - side * .1, v[1], v[2]), (u[0] - side * .1, u[1], u[2])]
            mb.poly('hull', rim, [(r[2] / 3, .1 + .1 * (n > 1)) for n, r in enumerate(rim)], (1.25, 1.22, 1.18, 1))
            wale = [(u[0] + side * .07, u[1] - .13, u[2]), (v[0] + side * .07, v[1] - .13, v[2]), (v[0] + side * .07, v[1], v[2]), (u[0] + side * .07, u[1], u[2])]
            mb.poly('timber', wale, [(r[2] / 2, r[1]) for r in wale], (1.1, 1.0, .95, 1))
    # the stern board, and a stem that stands up
    z, w, top, low = S[0]
    r = rib(S[0], 1)
    ring = [(-x, y, zz) for x, y, zz in reversed(r)] + r[1:]
    mb.poly('hull', ring, [(v[0] / 3, (v[1] + .5) / 1.5) for v in ring], (.9, .9, .9, 1))
    z, w, top, low = S[-1]
    spar(mb, 'timber', (0, low - .05, z), (0, top + .34, z + .42), .07, .06)
    if wreck:
        return S
    # boards to put your feet on, which are also what keeps the sea out of the picture
    for a, b in zip(S, S[1:]):
        f = lambda q: q[1] * (.62 + .28 * min(1, max(0, (.2 - q[3]) / (q[2] - q[3]) - .16) / .4)) - .02   # noqa: E731
        p = [(-f(a), .2, a[0]), (f(a), .2, a[0]), (f(b), .2, b[0]), (-f(b), .2, b[0])]
        mb.poly('boards', p, [(v[2] / 2, v[0] / 2) for v in p], (.8, .78, .78, 1))
    for t, y in ((.17, .56), (.44, .52), (.70, .58)):                         # three thwarts
        z, w = (t - .5) * LEN, S[round(t * N)][1] * .97
        mb.box('hull', -w, y - .07, z - .2, w, y, z + .2, 3, (.95, .93, .9, 1))
    z = (.44 - .5) * LEN                                                       # a blanket, folded, in the middle
    mb.box('paper_plain', -.42, .52, z - .22, .3, .64, z + .22, 2, (.52, .13, .15, 1))
    mb.box('paper_plain', -.36, .64, z - .19, .26, .71, z + .19, 2, (.42, .10, .12, 1))
    # his oars, shipped
    for s in (-1, 1):
        spar(mb, 'timber', (s * .55, .72, -2.3), (s * 1.02, .98, 1.7), .035, col=(1.5, 1.4, 1.3, 1))
        spar(mb, 'hull', (s * 1.02, .98, 1.7), (s * 1.12, 1.03, 2.5), .05, .10)
        spar(mb, 'timber', (s * 1.17, .66, .1), (s * 1.17, .92, .1), .04)
    # coil of rope in the stern
    for q, y in ((.30, .22), (.25, .29), (.2, .36)):
        mb.cyl('sand', .3, y, -3.0, q, .07, sides=9, scale=1, col=(1.7, 1.55, 1.35, 1))
    # the lamp, on a crooked pole over the bow
    spar(mb, 'timber', (.0, .2, 2.75), (-.10, 3.05, 2.95), .055, .04, col=(1.4, 1.3, 1.2, 1))
    spar(mb, 'timber', (-.10, 3.05, 2.95), (.02, 3.18, 3.75), .035, col=(1.4, 1.3, 1.2, 1))
    spar(mb, 'timber', (.02, 3.18, 3.7), (.02, 2.95, 3.7), .012)
    return S


class Boat:
    """The Cartographer's boat.  It rides the water; place() moves it."""
    LAMP = Vec3(.02, 2.55, 3.7)

    def __init__(self, r, parent, x, y, z, yaw=0.0, light=True):
        self.r, self.y = r, y
        mb = MeshBatch(9999)
        hull(mb)
        lantern(mb, self.LAMP.x, 2.42, self.LAMP.z, light, .19)
        self.np = parent.attachNewNode('boat')
        self.np.setScale(BIG)
        mb.flush(r, self.np)
        self.t = 0.0
        self.key = ('boat', id(self)) if light else None
        self.place(x, z, yaw)

    def place(self, x, z, yaw=None):
        self.x, self.z = x, z
        self.yaw = self.yaw if yaw is None else yaw
        self.set()

    def set(self):
        t = self.t
        self.up = math.sin(t * 1.15) * .055 + math.sin(t * .7 + 1) * .03
        self.np.setPos(self.x, self.y + self.up, self.z)
        self.np.setHpr(-self.yaw, math.sin(t * .9 + .6) * .9, math.sin(t * 1.15 + 2) * 1.7)

    def world(self, x, y, z):
        """A point in the boat, as the world sees it."""
        a = math.radians(self.yaw)
        s, c = math.sin(a) * BIG, math.cos(a) * BIG
        return Vec3(self.x + x * c + z * s, self.y + self.up + y * BIG, self.z - x * s + z * c)

    def update(self, dt):
        self.t += dt
        self.set()
        if self.key:
            self.r.steady[self.key] = (self.world(*self.LAMP), 8.5, (1.15, .70, .34))

    def remove(self):
        self.r.steady.pop(self.key, None)
        if self.np:
            self.np.removeNode()
            self.np = None


def moor(area, x, y, z, yaw=0.0):
    """Put his boat in the water here."""
    b = Boat(area.r, area.lv.root, x, y, z, yaw)
    area.lv.updaters.append(b.update)
    area.boat = b
    return b


# ── what stands about on a quay ─────────────────────────────────────────────────────────────
def piles(lv, xs, zs, y, foot=-7, r=.17, over=.75):
    for x in xs:
        for z in zs:
            lv.batch.cyl('timber', x, foot, z, r, y + over - foot, sides=7, scale=2)


def beams(lv, x0, z0, x1, z1, y, sides='nsew'):
    """The edge of a jetty, so that it has a thickness."""
    for s, q in dict(w=(x0 - .1, z0, x0 + .08, z1), e=(x1 - .08, z0, x1 + .1, z1), s=(x0, z0 - .1, x1, z0 + .08), n=(x0, z1 - .08, x1, z1 + .1)).items():
        if s in sides:
            lv.batch.box('timber', q[0], y - .36, q[1], q[2], y + .05, q[3], 2)


def crate(lv, x, z, s=.8, h=None, y=None):
    y = lv.floor_at(x, z, 99) if y is None else y
    h = h or s
    a = s / 2
    b = lv.box('boards', x - a, y, z - a, x + a, y + h, z + a, 1.6, (1.15, 1.1, 1.05, 1))
    for dx in (-a, a):
        for dz in (-a, a):
            lv.batch.box('timber', x + dx - .05, y, z + dz - .05, x + dx + .05, y + h + .02, z + dz + .05, 2)
    return b


def barrel(lv, x, z, r=.36, h=.95):
    y = lv.floor_at(x, z, 99)
    lv.batch.cyl('timber', x, y, z, r * .86, h * .5, r, sides=10, scale=2)
    lv.batch.cyl('timber', x, y + h * .5, z, r, h * .5, r * .86, sides=10, scale=2)
    for q in (.16, .74):
        lv.batch.cyl('rust', x, y + h * q, z, r * 1.0, .07, sides=10, scale=2, cap=False, col=(.8, .8, .8, 1))
    lv.pillar(x, z, r, y - 1, y + h)


def bollard(lv, x, z, y):
    lv.batch.cyl('bigstone', x, y - .1, z, .24, .55, .19, sides=8, scale=2, col=(.7, .7, .74, 1))
    lv.batch.cyl('bigstone', x, y + .42, z, .29, .16, .24, sides=8, scale=2, col=(.85, .85, .88, 1))
    lv.pillar(x, z, .3, y - 1, y + .9)


def old_hull(lv, x, y, z, yaw, tip=0.0):
    """Somebody else's boat, a long time ago."""
    def f(mb):
        hull(mb, True)
    n = lv.dynamic(f)
    n.setPos(x, y, z)
    n.setHpr(-yaw, 0, tip)
    n.setColorScale(.62, .60, .62, 1)
    return n
