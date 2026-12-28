"""sea.py  -  The sea at the end of the valley: swells that roll in, foam that runs up the sand and slides back."""
import math

from panda3d.core import SamplerState, Texture as PTexture, Vec2, Vec3

from PIL import Image

from . import gfx
from .gfx import MeshBatch, pil_to_tex

PERIOD = 4.6                                             # seconds between swells
SWASH0, SHEET = -.5, 4.4                                # where the surf is cut off out at sea; how far one sheet of it reaches
BLANK = Image.new('RGBA', (8, 8))


def frames(folder, n):
    out = []
    for i in range(n):
        t = pil_to_tex(Image.open(f'assets/ocean/{folder}/{i}.png').convert('RGBA'), True)
        out.append(t)
    gfx._tex.setdefault(folder, out[0])                  # so that a MeshBatch knows the name
    return out


class Sea:
    def __init__(self, area, height, water_y, edge=122, z0=-45, z1=-100, box=None, xs=(-150, 151)):
        """box: (x0, z0, x1, z1) of open water, for places with no beach, or only a little (height, xs)."""
        self.area, self.h, self.y, self.edge = area, height, water_y, edge
        r = area.r
        self.root = area.lv.root.attachNewNode('sea')
        self.t, self.i, self.k = 0.0, 0, 0.0
        self.sea_f, self.swash_f = frames('sea', 8), frames('surf', 8) if height else None
        gfx._tex.setdefault('strip', pil_to_tex(BLANK, True))    # the surf brings its own frames
        x0, zz0, x1, zz1 = box or (-280, -55 - 7 * 34, 280, -55)
        mb = MeshBatch(9999)
        nx, nz = max(1, round((x1 - x0) / 40)), max(1, round((zz1 - zz0) / 34))
        dx, dz = (x1 - x0) / nx, (zz1 - zz0) / nz
        for i in range(nx):
            for j in range(nz):
                x, z = x0 + i * dx, zz0 + j * dz
                mb.poly('sea', [(x, water_y, z), (x + dx, water_y, z), (x + dx, water_y, z + dz), (x, water_y, z + dz)],
                        [(x / 4, z / 4), ((x + dx) / 4, z / 4), ((x + dx) / 4, (z + dz) / 4), (x / 4, (z + dz) / 4)])
        self.water = self.node(mb, self.sea_f[0], (.92, .95, 1.0), 0)
        self.swell = self.swash = None
        if not height:
            return
        self.shore = []                                       # the shoreline, walked once
        for x in range(*xs, 2):
            z = z0
            while z > z1 and height(x, z) >= water_y:
                z -= .5
            self.shore.append((float(x), z) if z > z1 and math.hypot(x, z) < edge else None)
        # (the sand is dark where it is wet: see Level.shade)
        self.swell = self.strip(-20, -1.2, 6, .04, lambda d: (d + 20) / 6.0, 5.0, False, 'swell.png', (1, 1, 1), 2)
        self.swash = self.strip(SWASH0, 3.4, 13, .07, lambda d: (d - SWASH0) / SHEET, 10.0, True, self.swash_f[0], (1, 1, 1), 3, clip=1.0, wander=.05)

    def node(self, mb, tex, tint, order, clip=0.0):
        r = self.area.r
        n = self.root.attachNewNode('layer')                 # the batch comes back in pieces: dress all of them at once
        for l in mb.flush(r, self.root).values():
            for q in l:
                q.reparentTo(n)
        if isinstance(tex, str):
            tex = pil_to_tex(Image.open('assets/ocean/' + tex).convert('RGBA'), True)
        n.setShader(r.sh_sea, 10)
        n.setTexture(tex, 20)
        n.setTwoSided(True)
        n.setShaderInputs(off=Vec2(0, 0), tint=Vec3(*tint), clip_v=clip)
        n.setDepthOffset(order)
        return n

    def strip(self, d0, d1, rows, lift, v_of, u_step, on_ground, tex, tint, order, clip=0.0, wander=0.0):
        """A ribbon that follows the real shoreline; d = distance from the waterline."""
        mb = MeshBatch(9999)

        def col(p, u):
            out = []
            for k in range(rows + 1):
                d = d0 + (d1 - d0) * k / rows
                z = p[1] + d
                y = (max(self.h(p[0], z), self.y) if on_ground else self.y) + lift
                out.append(((p[0], y, z), (u, v_of(d) + wander * (math.sin(p[0] * .13) + .6 * math.sin(p[0] * .31 + 1)))))      # no wave arrives all at once
            return out
        prev, u = None, 0.0
        for p in self.shore:
            if p is None:
                prev = None
                continue
            if prev:
                u += math.hypot(p[0] - prev[0], p[1] - prev[1]) / u_step
                b = col(p, u)
                for k in range(rows):
                    q = [a[k], b[k], b[k + 1], a[k + 1]]
                    mb.poly('strip', [c[0] for c in q], [c[1] for c in q])
                a = b
            else:
                a = col(p, u)
            prev = p
        return self.node(mb, tex, tint, order, clip)

    def update(self, dt):
        self.t += dt
        self.k += dt
        if self.k >= 1 / 8:
            self.k = 0.0
            self.i += 1
            self.water.setTexture(self.sea_f[self.i % 8], 20)
            if self.swash:
                self.swash.setTexture(self.swash_f[self.i % 8], 20)
        t = self.t
        self.water.setShaderInput('off', Vec2(0, -t * .012))
        if not self.swash:
            return
        self.swell.setShaderInput('off', Vec2(0, -(t / PERIOD) % 1.0))
        # rush up the beach, hang, slide back down and thin out
        p = (t / PERIOD + .15) % 1.0
        k = 1 - (1 - p / .3) ** 3 if p < .3 else 1.0 if p < .45 else 1 - ((p - .45) / .55) ** 1.5
        self.swash.setShaderInput('off', Vec2(0, 1 - (.25 + 2.2 * k - SWASH0) / SHEET))
        g = .72 + .28 * (1.0 if p < .45 else max(0.0, 1 - (p - .45) / .45))
        self.swash.setShaderInput('tint', Vec3(g, g, g))
