"""
level.py  -  A place: sculpted cells, structures, light, collision and navigation.

A level is a grid of 2 m cells.  Every cell has a floor height, an optional ceiling, and textures;
`terrain` cells follow a smooth height field instead of a flat floor.  Free-form boxes, columns and
billboards sit on top.  Because the walkable world is a grid, tools/check_world.py can prove that
every door, key and boss can actually be reached.
"""
import math
import random
from collections import deque

import numpy as np
from panda3d.core import NodePath, Vec2, Vec3, Vec4

from .gfx import Foliage, MeshBatch, Sheet, Sprite, build_geom, texture

CS = 2.0            # cell size
STEP = 0.72         # how high you can step
TALL = 1.75


def smooth(a, b, x):
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


class Box:
    __slots__ = ('x0', 'y0', 'z0', 'x1', 'y1', 'z1', 'on', 'tag')

    def __init__(self, x0, y0, z0, x1, y1, z1, tag=None):
        self.x0, self.y0, self.z0 = min(x0, x1), min(y0, y1), min(z0, z1)
        self.x1, self.y1, self.z1 = max(x0, x1), max(y0, y1), max(z0, z1)
        self.on, self.tag = True, tag


class Level:
    def __init__(self, r, nx, nz, seed=1, ox=0.0, oz=0.0):
        self.r, self.nx, self.nz = r, nx, nz
        self.ox, self.oz = ox, oz                         # world position of cell (0,0)'s corner
        self.rng = random.Random(seed)
        self.solid = np.ones((nx, nz), bool)
        self.floor = np.zeros((nx, nz), np.float32)
        self.ceil = np.full((nx, nz), 99.0, np.float32)    # 99 = open sky
        self.terrain = np.zeros((nx, nz), bool)
        self.H = np.zeros((nx + 1, nz + 1), np.float32)
        self.slope = {}                                    # (i,j) -> 4 corner heights (ramps)
        self.nofloor = np.zeros((nx, nz), bool)            # holes: you fall
        self.ft = np.full((nx, nz), 'floor', object)
        self.wt = np.full((nx, nz), 'brick', object)
        self.ct = np.full((nx, nz), 'brick', object)
        self.blocked = np.zeros((nx, nz), bool)            # cells enemies path around
        self.wall_h = 7.0                                  # how tall walls stand where there is no ceiling
        self.root = r.world.attachNewNode('level')
        self.batch = MeshBatch()
        self.foliage = Foliage()
        self.boxes, self.cyls = [], []
        self.hash = {}
        self.lamps = []                                    # (x, y, z, radius, rgb)
        self.lit = np.zeros((nx, nz, 3), np.float32)
        self.kill_y = -20.0
        self.sprites = []                                  # animated static sprites
        self.updaters = []
        self.surface = 'stone'
        self.surf = {}                                     # floor texture -> footstep surface
        self.nav = None
        self.nav_key = None
        self.uvs = 2.0
        self.cell_tint = {}
        self.tone = {}                                     # floor texture -> brightness
        self.shade = None                                  # (x, y, z) -> brightness, for wet sand
        self.uvt = {}                                      # texture -> its own tile size

    # ── coordinates ─────────────────────────────────────────────────────────────────────────
    def cell(self, x, z):
        return int((x - self.ox) // CS), int((z - self.oz) // CS)

    def at(self, i, j):
        """World centre of a cell."""
        return self.ox + (i + .5) * CS, self.oz + (j + .5) * CS

    def inside(self, i, j):
        return 0 <= i < self.nx and 0 <= j < self.nz

    # ── sculpting (cell coordinates, inclusive) ─────────────────────────────────────────────
    def carve(self, i0, j0, i1, j1, f=0.0, c=None, ft=None, wt=None, ct=None):
        """Open a room.  c = height of the ceiling above the floor (None: open to the sky)."""
        s = (slice(max(0, i0), i1 + 1), slice(max(0, j0), j1 + 1))
        self.solid[s], self.floor[s], self.terrain[s] = False, f, False
        self.ceil[s] = 99.0 if c is None else f + c
        for a, t in ((self.ft, ft), (self.wt, wt), (self.ct, ct)):
            if t is not None:                                  # '' is an answer too: no wall here
                a[s] = t
        for i in range(max(0, i0), min(self.nx, i1 + 1)):
            for j in range(max(0, j0), min(self.nz, j1 + 1)):
                self.slope.pop((i, j), None)

    def disc(self, ci, cj, rad, f=0.0, c=None, ft=None, wt=None, ct=None, inner=-1):
        for i in range(int(ci - rad), int(ci + rad) + 2):
            for j in range(int(cj - rad), int(cj + rad) + 2):
                d = math.hypot(i - ci, j - cj)
                if self.inside(i, j) and inner < d <= rad:
                    self.carve(i, j, i, j, f, c, ft, wt, ct)

    def fill(self, i0, j0, i1, j1):
        self.solid[max(0, i0):i1 + 1, max(0, j0):j1 + 1] = True

    def hole(self, i0, j0, i1, j1, depth=30.0):
        s = (slice(i0, i1 + 1), slice(j0, j1 + 1))
        self.solid[s] = False
        self.nofloor[s] = True
        self.floor[s] = -depth

    def ramp(self, i0, j0, i1, j1, f0, f1, axis='z', c=None, ft=None, wt=None, ct=None):
        """A slope rising along +axis from f0 to f1."""
        self.carve(i0, j0, i1, j1, min(f0, f1), None, ft, wt, ct)
        n = (j1 - j0 + 1) if axis == 'z' else (i1 - i0 + 1)
        for i in range(i0, i1 + 1):
            for j in range(j0, j1 + 1):
                k = (j - j0) if axis == 'z' else (i - i0)
                a, b = f0 + (f1 - f0) * k / n, f0 + (f1 - f0) * (k + 1) / n
                self.slope[(i, j)] = (a, a, b, b) if axis == 'z' else (a, b, a, b)      # 00,10,01,11
                self.floor[i, j] = (a + b) / 2
                if c is not None:
                    self.ceil[i, j] = max(a, b) + c

    def ground(self, fn, mask=None, ft=None):
        """Smooth terrain from a height function over the whole grid (or where mask(x,z))."""
        for i in range(self.nx + 1):
            for j in range(self.nz + 1):
                self.H[i, j] = fn(self.ox + i * CS, self.oz + j * CS)
        for i in range(self.nx):
            for j in range(self.nz):
                x, z = self.at(i, j)
                if mask is None or mask(x, z):
                    self.solid[i, j] = False
                    self.terrain[i, j] = True
                    self.floor[i, j] = self.H[i:i + 2, j:j + 2].mean()
                    self.ceil[i, j] = 99.0
                    if ft:
                        self.ft[i, j] = ft

    def corners(self, i, j):
        if self.terrain[i, j]:
            H = self.H
            return H[i, j], H[i + 1, j], H[i, j + 1], H[i + 1, j + 1]
        s = self.slope.get((i, j))
        if s:
            return s
        f = self.floor[i, j]
        return f, f, f, f

    # ── structures ──────────────────────────────────────────────────────────────────────────
    def _hash(self, o, x0, z0, x1, z1):
        for a in range(int(x0 // 6), int(x1 // 6) + 1):
            for b in range(int(z0 // 6), int(z1 // 6) + 1):
                self.hash.setdefault((a, b), []).append(o)

    def collider(self, x0, y0, z0, x1, y1, z1, tag=None):
        b = Box(x0, y0, z0, x1, y1, z1, tag)
        self.boxes.append(b)
        self._hash(b, b.x0, b.z0, b.x1, b.z1)
        return b

    def box(self, tex, x0, y0, z0, x1, y1, z1, scale=2.0, col=(1, 1, 1, 1), solid=True, faces='nsewtb', top=None):
        self.batch.box(tex, x0, y0, z0, x1, y1, z1, scale, col, faces, top)
        return self.collider(x0, y0, z0, x1, y1, z1) if solid else None

    def column(self, tex, x, z, rad=.8, h=8.0, y=None, solid=True, plinth=True, broken=False, scale=3.0, col=(1, 1, 1, 1), sides=12):
        y = self.floor_at(x, z, 999) if y is None else y
        if plinth:
            self.batch.cyl(tex, x, y, z, rad * 1.4, .5, sides=sides, scale=scale, col=col)
        self.batch.cyl(tex, x, y, z, rad, h, rad * .92, sides=sides, scale=scale, col=col, jag=self.rng if broken else None)
        if plinth and not broken:
            self.batch.cyl(tex, x, y + h - .6, z, rad * 1.3, .6, sides=sides, scale=scale, col=col)
        if solid:
            self.pillar(x, z, rad * 1.1, y - 1, y + h)

    def pillar(self, x, z, rad, y0=-99, y1=99):
        c = [x, z, rad, y0, y1, True]
        self.cyls.append(c)
        self._hash(c, x - rad, z - rad, x + rad, z + rad)
        return c

    def lamp(self, x, y, z, rad=10.0, rgb=(1.0, .62, .3)):
        self.lamps.append((x, y, z, rad, rgb))

    def sprite(self, sheet, x, z, size, y=None, anim='idle', solid=0.0, glow=0.0, tint=(1, 1, 1), flip=False):
        y = self.floor_at(x, z, 999) if y is None else y
        s = Sprite(self.r, sheet, (x, y, z), size, anim, self.root, glow=glow, tint=tint, flip=flip)
        self.sprites.append(s)
        if solid:
            self.pillar(x, z, solid, y - 1, y + size)
        return s

    def plant(self, sheet, x, z, size, tint=1.0, glow=0.0, y=None, solid=0.0):
        y = self.floor_at(x, z, 999) if y is None else y
        self.foliage.add(sheet, x, y, z, size, tint, glow)
        if solid:
            self.pillar(x, z, solid, y - 1, y + size)

    def root_plant(self, sheet, x, z, size, tint=1.0, solid=0.0, tex='ash'):
        """Something that grows here: set down into the slope, with the earth heaped round its foot."""
        y = self.floor_at(x, z, 999)
        r = size * .17
        ring = [self.floor_at(x + math.cos(a) * r, z + math.sin(a) * r, 999) for a in [k / 8 * math.tau for k in range(8)]]
        y = min(y, sum(ring) / 8) - .35 * max(0.0, y - min(ring)) - .012 * size
        top = y + size * .035
        S = self.uvt.get(tex, self.uvs)
        for k in range(8):                                    # the mound: dark at the rim, where the shadow is
            a0, a1 = k / 8 * math.tau, (k + 1) / 8 * math.tau
            p, q = [(x + math.cos(a) * r, h - .06, z + math.sin(a) * r) for a, h in ((a0, ring[k]), (a1, ring[(k + 1) % 8]))]
            self.batch.poly(tex, [(x, top, z), p, q], [(x / S, z / S), (p[0] / S, p[2] / S), (q[0] / S, q[2] / S)], [(.32, .32, .32, 1), (.8, .8, .8, 1), (.8, .8, .8, 1)])
        self.foliage.add(sheet, x, y, z, size, tint, 0.0)
        if solid:
            self.pillar(x, z, solid, y - 1, y + size)

    def decal(self, tex, x, y, z, w, h, normal='y', col=(1, 1, 1, 1), rot=0.0):
        """A flat picture on the floor ('y') or a wall ('x' / 'z' = facing along that axis)."""
        c, s = math.cos(rot), math.sin(rot)
        P = []
        for (u, v) in ((-.5, -.5), (.5, -.5), (.5, .5), (-.5, .5)):
            a, b = u * w * c - v * h * s, u * w * s + v * h * c
            P.append((x + a, y, z + b) if normal == 'y' else (x + a, y + b, z) if normal == 'z' else (x, y + b, z + a))
        self.batch.poly(tex, P, [(0, 0), (1, 0), (1, 1), (0, 1)], col)

    # ── building ────────────────────────────────────────────────────────────────────────────
    def bake_lamps(self):
        """Light spreads cell by cell from every lamp, stopped by walls."""
        for (lx, ly, lz, rad, rgb) in self.lamps:
            ci, cj = self.cell(lx, lz)
            n = int(rad / CS) + 1
            for i in range(max(0, ci - n), min(self.nx, ci + n + 1)):
                for j in range(max(0, cj - n), min(self.nz, cj + n + 1)):
                    if self.solid[i, j]:
                        continue
                    x, z = self.at(i, j)
                    d = math.sqrt((x - lx) ** 2 + (z - lz) ** 2 + (self.floor[i, j] + 1 - ly) ** 2 * .4) if not self.nofloor[i, j] else math.hypot(x - lx, z - lz)
                    if d >= rad or not self._cell_los(ci, cj, i, j):
                        continue
                    a = (1 - d / rad) ** 1.6
                    self.lit[i, j] += (rgb[0] * a, rgb[1] * a, rgb[2] * a)

    def _cell_los(self, a, b, c, d):
        n = max(abs(c - a), abs(d - b)) * 2
        for k in range(1, n):
            i, j = int(round(a + (c - a) * k / n)), int(round(b + (d - b) * k / n))
            if self.inside(i, j) and self.solid[i, j] and (i, j) not in ((a, b), (c, d)):
                return False
        return True

    def light_at(self, x, z):
        i, j = self.cell(x, z)
        return self.lit[i, j] if self.inside(i, j) else (0, 0, 0)

    def _vertex_light(self, V):
        """Bilinear over cell lights, ignoring solid cells so walls don't darken their own faces."""
        w = (~self.solid).astype(np.float32)
        gx, gz = (V[:, 0] - self.ox) / CS - .5, (V[:, 2] - self.oz) / CS - .5
        i0, j0 = np.floor(gx).astype(int), np.floor(gz).astype(int)
        fx, fz = gx - i0, gz - j0
        out, tot = np.zeros((len(V), 3), np.float32), np.zeros(len(V), np.float32)
        for di, dj, k in ((0, 0, (1 - fx) * (1 - fz)), (1, 0, fx * (1 - fz)), (0, 1, (1 - fx) * fz), (1, 1, fx * fz)):
            i, j = np.clip(i0 + di, 0, self.nx - 1), np.clip(j0 + dj, 0, self.nz - 1)
            m = (k + .02) * w[i, j]
            out += self.lit[i, j] * m[:, None]
            tot += m
        return out / np.maximum(tot, 1e-3)[:, None]

    def build(self):
        """Turn the cells into geometry."""
        self.bake_lamps()
        b, S = self.batch, self.uvs
        for i in range(self.nx):
            for j in range(self.nz):
                if self.solid[i, j]:
                    continue
                x0, z0 = self.ox + i * CS, self.oz + j * CS
                x1, z1 = x0 + CS, z0 + CS
                h = self.corners(i, j)
                shade = .9 + .1 * (((i * 7 + j * 13) % 5) / 4)
                S = self.uvt.get(self.ft[i, j], self.uvs)
                shade *= self.tone.get(self.ft[i, j], 1.0) * self.cell_tint.get((i, j), 1.0)
                if not self.nofloor[i, j]:
                    b.poly(self.ft[i, j], [(x0, h[0], z0), (x1, h[1], z0), (x1, h[3], z1), (x0, h[2], z1)],
                           [(x0 / S, z0 / S), (x1 / S, z0 / S), (x1 / S, z1 / S), (x0 / S, z1 / S)],
                           (shade, shade, shade, 1) if not self.shade else [(q * shade, q * shade, q * shade * 1.03, 1) for q in (self.shade(*v) for v in ((x0, h[0], z0), (x1, h[1], z0), (x1, h[3], z1), (x0, h[2], z1)))])
                c = self.ceil[i, j]
                S = self.uvt.get(self.ct[i, j], self.uvs)
                if c < 90:
                    b.poly(self.ct[i, j], [(x0, c, z0), (x1, c, z0), (x1, c, z1), (x0, c, z1)],
                           [(x0 / S, z0 / S), (x1 / S, z0 / S), (x1 / S, z1 / S), (x0 / S, z1 / S)], (.75, .75, .75, 1))
                # walls toward each neighbour: (di,dj, my two corners, edge points)
                for di, dj, a, c_, pa, pb, m0, m1 in (
                        (-1, 0, h[0], h[2], (x0, z0), (x0, z1), 1, 3), (1, 0, h[1], h[3], (x1, z0), (x1, z1), 0, 2),
                        (0, -1, h[0], h[1], (x0, z0), (x1, z0), 2, 3), (0, 1, h[2], h[3], (x0, z1), (x1, z1), 0, 1)):
                    ii, jj = i + di, j + dj
                    tex = self.wt[i, j]
                    top = c if c < 90 else None
                    if not self.inside(ii, jj) or self.solid[ii, jj]:
                        if self.inside(ii, jj) and self.wt[ii, jj] == '' or tex == '':
                            continue
                        t = top if top is not None else max(a, c_) + self.wall_h
                        self._wall(tex, pa, pb, a, c_, t, t)
                        continue
                    n = self.corners(ii, jj)
                    na, nb = n[m0], n[m1]
                    if na > a + .02 or nb > c_ + .02:                 # neighbour is higher: its riser, seen from here
                        self._wall(self.wt[ii, jj] or tex, pa, pb, a, c_, max(na, a), max(nb, c_))
                    nc = self.ceil[ii, jj]
                    if nc < (c if c < 90 else (max(a, c_) + self.wall_h if nc < 90 else 90)) - .02:   # lintel over a lower opening
                        t = c if c < 90 else max(a, c_) + self.wall_h
                        self._wall(tex or 'brick', pa, pb, nc, nc, t, t)
        self.batch.flush(self.r, self.root, self._vertex_light)
        self.foliage.flush(self.r, self.root)
        # which cells do obstacles fill (for path-finding)
        for o in self.cyls:
            i, j = self.cell(o[0], o[1])
            if self.inside(i, j) and o[2] > .5:
                self.blocked[i, j] = True
        return self

    def _wall(self, tex, pa, pb, ya, yb, ta, tb):
        if not tex:
            return
        S = self.uvt.get(tex, self.uvs)
        u0, u1 = (pa[0] + pa[1]) / S, (pb[0] + pb[1]) / S
        lo, hi = min(ya, yb), max(ta, tb)
        n = max(1, int((hi - lo) / 4))                              # split tall walls so light can grade over them
        for k in range(n):
            a0, a1 = ya + (ta - ya) * k / n, ya + (ta - ya) * (k + 1) / n
            b0, b1 = yb + (tb - yb) * k / n, yb + (tb - yb) * (k + 1) / n
            s0 = .72 if k == 0 and n > 0 else .95
            s1 = max(.35, 1 - .12 * (k + 1)) if n > 1 else .95
            s0 = s0 if k == 0 else max(.35, 1 - .12 * k)
            self.batch.poly(tex, [(pa[0], a0, pa[1]), (pb[0], b0, pb[1]), (pb[0], b1, pb[1]), (pa[0], a1, pa[1])],
                            [(u0, a0 / S), (u1, b0 / S), (u1, b1 / S), (u0, a1 / S)],
                            [(s0, s0, s0, 1), (s0, s0, s0, 1), (s1, s1, s1, 1), (s1, s1, s1, 1)])

    def flush_extra(self):
        """Geometry added after build()."""
        self.batch.flush(self.r, self.root, self._vertex_light)
        self.foliage.flush(self.r, self.root)

    def dynamic(self, fn):
        """Build a movable piece: fn(batch) in local space -> NodePath."""
        mb = MeshBatch(9999)
        fn(mb)
        n = self.root.attachNewNode('dyn')
        mb.flush(self.r, n)
        return n

    # ── questions about the place ───────────────────────────────────────────────────────────
    def cell_floor(self, i, j, x, z):
        h = self.corners(i, j)
        fx = (x - self.ox) / CS - i
        fz = (z - self.oz) / CS - j
        return (h[0] * (1 - fx) + h[1] * fx) * (1 - fz) + (h[2] * (1 - fx) + h[3] * fx) * fz

    def floor_at(self, x, z, y=0.0):
        """Highest standable surface at or below y (+ a step)."""
        i, j = self.cell(x, z)
        f = -99.0
        if self.inside(i, j) and not self.solid[i, j]:
            f = self.cell_floor(i, j, x, z)
        for o in self.hash.get((int(x // 6), int(z // 6)), ()):
            if type(o) is Box and o.on and o.x0 <= x <= o.x1 and o.z0 <= z <= o.z1 and f < o.y1 <= y + STEP:
                f = o.y1
        return float(f)

    def free(self, x, z, y, rad=.42):
        """May a body of this radius stand here, coming from height y?"""
        for dx, dz in ((-rad, -rad), (rad, -rad), (-rad, rad), (rad, rad)):
            i, j = self.cell(x + dx, z + dz)
            if not self.inside(i, j) or self.solid[i, j]:
                if not self._on_box(x + dx, z + dz, y):
                    return False
                continue
            f = self.cell_floor(i, j, x + dx, z + dz)
            if f > y + STEP and not self._on_box(x + dx, z + dz, y):
                return False
            if self.ceil[i, j] - max(f, y) < TALL:
                return False
        for a in {(int((x - rad) // 6), int((z - rad) // 6)), (int((x + rad) // 6), int((z + rad) // 6)),
                  (int((x - rad) // 6), int((z + rad) // 6)), (int((x + rad) // 6), int((z - rad) // 6))}:
            for o in self.hash.get(a, ()):
                if type(o) is Box:
                    if o.on and o.x0 - rad < x < o.x1 + rad and o.z0 - rad < z < o.z1 + rad and o.y1 > y + STEP and o.y0 < y + TALL:
                        return False
                elif o[5] and o[3] < y + 1 < o[4] + 1 and (x - o[0]) ** 2 + (z - o[1]) ** 2 < (o[2] + rad) ** 2:
                    return False
        return True

    def _on_box(self, x, z, y):
        for o in self.hash.get((int(x // 6), int(z // 6)), ()):
            if type(o) is Box and o.on and o.x0 <= x <= o.x1 and o.z0 <= z <= o.z1 and y - 1.2 <= o.y1 <= y + STEP:
                return True
        return False

    def slide(self, x, z, y, dx, dz, rad=.42):
        """Move with sliding along whatever is in the way."""
        n = max(1, int(math.hypot(dx, dz) / .35) + 1)
        dx, dz = dx / n, dz / n
        for _ in range(n):
            if self.free(x + dx, z + dz, y, rad):
                x, z = x + dx, z + dz
            elif self.free(x + dx, z, y, rad):
                x += dx
            elif self.free(x, z + dz, y, rad):
                z += dz
            elif not self.free(x, z, y, rad):                       # stuck inside something: ease out
                for a in range(8):
                    ox, oz = math.cos(a * .785) * .3, math.sin(a * .785) * .3
                    if self.free(x + ox, z + oz, y, rad):
                        return x + ox, z + oz
                break
            else:
                break
        return x, z

    def sees(self, ax, ay, az, bx, by, bz):
        """Is the straight line between two points unobstructed?"""
        d = math.sqrt((bx - ax) ** 2 + (by - ay) ** 2 + (bz - az) ** 2)
        n = max(1, int(d / .8))
        for k in range(1, n):
            t = k / n
            if self.blocks_point(ax + (bx - ax) * t, ay + (by - ay) * t, az + (bz - az) * t):
                return False
        return True

    def blocks_point(self, x, y, z):
        i, j = self.cell(x, z)
        if not self.inside(i, j) or self.solid[i, j]:
            return True
        if y < self.cell_floor(i, j, x, z) or y > self.ceil[i, j]:
            return True
        for o in self.hash.get((int(x // 6), int(z // 6)), ()):
            if type(o) is Box:
                if o.on and o.x0 <= x <= o.x1 and o.z0 <= z <= o.z1 and o.y0 <= y <= o.y1:
                    return True
            elif o[5] and o[2] > .3 and o[3] < y < o[4] and (x - o[0]) ** 2 + (z - o[1]) ** 2 < o[2] ** 2:
                return True
        return False

    # ── path-finding: a distance field flowing out from the player ──────────────────────────
    def passable(self, i, j, ii, jj, drop=1.6):
        if not self.inside(ii, jj) or self.solid[ii, jj] or self.nofloor[ii, jj] or self.blocked[ii, jj]:
            return False
        d = float(self.floor[ii, jj]) - float(self.floor[i, j])
        if d > 1.05 or d < -drop:
            return False
        if self.ceil[ii, jj] - self.floor[ii, jj] < TALL:
            return False
        x, z = self.at(ii, jj)
        y = float(self.floor[ii, jj])
        for o in self.hash.get((int(x // 6), int(z // 6)), ()):
            if type(o) is Box and o.on and o.x0 - .2 < x < o.x1 + .2 and o.z0 - .2 < z < o.z1 + .2 and o.y1 > y + STEP and o.y0 < y + TALL:
                return False
        return True

    def flow(self, x, z, reach=22):
        key = self.cell(x, z)
        if key == self.nav_key:
            return
        self.nav_key = key
        if not self.inside(*key):
            return
        dist = {key: 0}
        q = deque([key])
        while q:
            c = q.popleft()
            d = dist[c]
            if d >= reach:
                continue
            for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                n = (c[0] + di, c[1] + dj)
                if n not in dist and self.passable(n[0], n[1], c[0], c[1]) if self.inside(*n) and not self.solid[n] else False:
                    if self.nofloor[n]:
                        continue
                    dist[n] = d + 1
                    q.append(n)
        self.nav = dist

    def steer(self, x, z):
        """Direction (dx,dz) one step closer to the player along the field, or None."""
        if not self.nav:
            return None
        c = self.cell(x, z)
        d = self.nav.get(c)
        if d is None or d == 0:
            return None
        best, bd = None, d
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                n = (c[0] + di, c[1] + dj)
                v = self.nav.get(n)
                if v is None or v >= bd + (.5 if di and dj else 0):
                    continue
                if di and dj and ((c[0] + di, c[1]) not in self.nav or (c[0], c[1] + dj) not in self.nav):
                    continue
                v2 = v + (.4 if di and dj else 0)
                if v2 < bd:
                    best, bd = n, v2
        if best is None:
            return None
        tx, tz = self.at(*best)
        L = math.hypot(tx - x, tz - z) or 1
        return (tx - x) / L, (tz - z) / L

    # ── life ────────────────────────────────────────────────────────────────────────────────
    def update(self, dt, px, pz):
        for s in self.sprites:
            if s.np and abs(s.pos.x - px) < 60 and abs(s.pos.z - pz) < 60:
                s.tick(dt)
        for u in self.updaters:
            u(dt)

    def destroy(self):
        for s in self.sprites:
            s.remove()
        self.root.removeNode()

    def reach(self, start, doors_open=True, drop=99):
        """Every cell you can walk to from a cell (used by the world checker)."""
        seen = {start}
        q = deque([start])
        while q:
            c = q.popleft()
            for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                n = (c[0] + di, c[1] + dj)
                if n in seen or not self.passable(c[0], c[1], n[0], n[1], drop):
                    continue
                seen.add(n)
                q.append(n)
        return seen
